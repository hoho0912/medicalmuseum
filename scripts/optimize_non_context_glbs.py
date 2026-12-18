#!/usr/bin/env python3
"""Optimize non-context GLBs: Draco mesh compression + external texture deduplication.

1. Identifies non-context (`category != "context"`) GLBs from `viewer/data/buildings.json`
   and `viewer/assets/models/manifest.json`, plus extra non-context scene GLBs
   (`daehan_front_plaza_early.glb`, `daehan_front_plaza_now.glb`, and optional legacy
   `daehan_front_plaza.glb`). Supports `--files <glb...>` for selective optimization.
   Aborts if any file overlaps with `category == "context"` GLBs.
2. Applies `KHR_draco_mesh_compression` (`setRequired(true)`, `quantizePosition: 14`,
   `quantizeNormal: 10`, `quantizeTexcoord: 12`, `method: 'edgebreaker'`) via `@gltf-transform`
   to all non-context GLBs except `SKIP_DRACO_FILES` (`r19282599_1978.glb` and `r19282599.glb`,
   kept uncompressed so `check_glb_coplanar.py` can inspect raw geometry buffers).
   Compares externalized-texture Draco size against externalized-texture raw size so GLBs whose
   textures were already externalized still receive Draco compression properly.
3. Deduplicates embedded images by SHA-256 into `viewer/assets/textures/<sanitized_name>_<sha8>.<png|jpg>`
   (pre-indexing existing textures in `viewer/assets/textures/` to prevent duplicates),
   replaces `images[i].bufferView` with `"uri": "../textures/<filename>"` (preserving `mimeType` and `name`),
   removes unreferenced image `bufferViews`, remaps all remaining `bufferView` indices across
   `accessors`, `accessors[*].sparse`, `images`, and `KHR_draco_mesh_compression`, and repacks
   the GLB JSON + 4-byte aligned BIN chunk.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_GLTF_TOOLS_NODE_MODULES = (
    "/Users/hosan_korea/Library/Application Support/orca/agy-sessions/"
    "c2cf262ee9889abce494598de4549ccc/brain/cacd68e4-8386-4921-947c-71ee58692390/"
    "scratch/gltf-tools/node_modules"
)

SKIP_DRACO_FILES = {"r19282599_1978.glb", "r19282599.glb"}
EXTRA_NON_CONTEXT_FILES = (
    "daehan_front_plaza_early.glb",
    "daehan_front_plaza_now.glb",
    "daehan_front_plaza.glb",
)
OPTIONAL_EXTRA_NON_CONTEXT_FILES = {"daehan_front_plaza.glb"}

NODE_DRACO_HELPER = r"""
const fs = require("fs");
const path = require("path");
const { NodeIO } = require("@gltf-transform/core");
const { ALL_EXTENSIONS, KHRDracoMeshCompression } = require("@gltf-transform/extensions");
const draco3d = require("draco3dgltf");

(async () => {
  const cfgPath = process.argv[2];
  const cfg = JSON.parse(fs.readFileSync(cfgPath, "utf8"));
  const io = new NodeIO()
    .registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({
      "draco3d.decoder": await draco3d.createDecoderModule(),
      "draco3d.encoder": await draco3d.createEncoderModule(),
    });

  const results = {};
  for (const item of cfg.items) {
    const { name, src, dst } = item;
    try {
      const srcStat = fs.statSync(src);
      const raw = fs.readFileSync(src);
      const c0Len = raw.readUInt32LE(12);
      const origJson = JSON.parse(raw.subarray(20, 20 + c0Len).toString("utf8"));
      const alreadyDraco =
        Array.isArray(origJson.extensionsUsed) &&
        origJson.extensionsUsed.includes("KHR_draco_mesh_compression");

      if (alreadyDraco) {
        fs.copyFileSync(src, dst);
        results[name] = {
          status: "already_draco",
          beforeBytes: srcStat.size,
          afterBytes: srcStat.size,
        };
        continue;
      }

      const doc = await io.read(src);
      doc
        .createExtension(KHRDracoMeshCompression)
        .setRequired(true)
        .setEncoderOptions({
          method: KHRDracoMeshCompression.EncoderMethod.EDGEBREAKER,
          quantizePosition: 14,
          quantizeNormal: 10,
          quantizeTexcoord: 12,
        });

      const outBytes = await io.writeBinary(doc);
      const outBuf = Buffer.from(outBytes.buffer, outBytes.byteOffset, outBytes.byteLength);
      fs.writeFileSync(dst, outBuf);
      results[name] = {
        status: "encoded",
        beforeBytes: srcStat.size,
        afterBytes: outBuf.length,
      };
    } catch (err) {
      fs.copyFileSync(src, dst);
      const sz = fs.statSync(src).size;
      results[name] = {
        status: "fallback_error",
        error: String(err && err.message ? err.message : err),
        beforeBytes: sz,
        afterBytes: sz,
      };
    }
  }
  fs.writeFileSync(cfg.outReport, JSON.stringify(results, null, 2), "utf8");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""


def resolve_gltf_node_modules(root_dir: Path, requested: str = "") -> str:
    candidates: list[str] = []
    if requested:
        for part in requested.split(os.pathsep):
            if part.strip():
                candidates.append(part.strip())
    env_np = os.environ.get("NODE_PATH", "")
    if env_np:
        for part in env_np.split(os.pathsep):
            if part.strip() and part.strip() not in candidates:
                candidates.append(part.strip())
    for local_nm in (root_dir / "node_modules", root_dir / "viewer" / "node_modules"):
        s = str(local_nm)
        if s not in candidates:
            candidates.append(s)
    if DEFAULT_GLTF_TOOLS_NODE_MODULES not in candidates:
        candidates.append(DEFAULT_GLTF_TOOLS_NODE_MODULES)

    sessions_glob = os.path.expanduser(
        "~/Library/Application Support/orca/agy-sessions/*/brain/*/scratch/gltf-tools/node_modules"
    )
    for found in sorted(glob.glob(sessions_glob), reverse=True):
        if found not in candidates:
            candidates.append(found)

    try:
        npm_root = subprocess.check_output(
            ["npm", "root", "-g"], stderr=subprocess.DEVNULL, text=True, timeout=5
        ).strip()
        if npm_root and npm_root not in candidates:
            candidates.append(npm_root)
    except Exception:
        pass

    for cand in candidates:
        p = Path(cand)
        if (p / "@gltf-transform" / "core").is_dir() and (p / "draco3dgltf").is_dir():
            return str(p)

    raise FileNotFoundError(
        "Could not locate node_modules containing @gltf-transform/core and draco3dgltf. "
        f"Checked: {candidates}"
    )


def parse_glb(data: bytes):
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError("Invalid GLB magic/header")
    version, total_len = struct.unpack_from("<II", data, 4)
    if version != 2:
        raise ValueError(f"Unsupported GLB version: {version}")
    if total_len != len(data):
        raise ValueError(f"GLB header length {total_len} != actual {len(data)}")

    c0_len, c0_type = struct.unpack_from("<II", data, 12)
    if c0_type != 0x4E4F534A:  # JSON
        raise ValueError(f"First chunk is not JSON: 0x{c0_type:08x}")
    json_bytes = data[20 : 20 + c0_len]
    gltf = json.loads(json_bytes.decode("utf-8"))

    c1_off = 20 + c0_len
    bin_buf = b""
    if c1_off < len(data):
        c1_len, c1_type = struct.unpack_from("<II", data, c1_off)
        if c1_type != 0x004E4942:  # BIN\0
            raise ValueError(f"Second chunk is not BIN: 0x{c1_type:08x}")
        if c1_off + 8 + c1_len != len(data):
            raise ValueError("Unexpected trailing bytes after BIN chunk")
        bin_buf = data[c1_off + 8 : c1_off + 8 + c1_len]

    return gltf, bin_buf


def build_glb(gltf: dict, bin_payload: bytes) -> bytes:
    # Ensure 4-byte alignment on BIN chunk (zero padded)
    bin_pad = (4 - (len(bin_payload) % 4)) % 4
    bin_aligned = bin_payload + (b"\x00" * bin_pad)

    if len(bin_aligned) > 0:
        gltf["buffers"] = [{"byteLength": len(bin_aligned)}]
    else:
        gltf.pop("buffers", None)

    json_raw = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    json_pad = (4 - (len(json_raw) % 4)) % 4
    json_aligned = json_raw + (b" " * json_pad)

    total_len = 12 + 8 + len(json_aligned) + (8 + len(bin_aligned) if len(bin_aligned) > 0 else 0)
    out = bytearray()
    out += struct.pack("<4sII", b"glTF", 2, total_len)
    out += struct.pack("<II", len(json_aligned), 0x4E4F534A)
    out += json_aligned
    if len(bin_aligned) > 0:
        out += struct.pack("<II", len(bin_aligned), 0x004E4942)
        out += bin_aligned
    return bytes(out)


def sanitize_image_name(raw_name: str, fallback_idx: int) -> str:
    base = (raw_name or "").strip()
    base = re.sub(r"\.(png|jpg|jpeg|webp)$", "", base, flags=re.IGNORECASE)
    base = re.sub(r"[^A-Za-z0-9_.-]+", "_", base).strip("_.-")
    if not base:
        base = f"tex_{fallback_idx}"
    return base


def ext_for_image(mime_type: str, raw_bytes: bytes) -> tuple[str, str]:
    mt = (mime_type or "").lower().strip()
    if mt == "image/png" or raw_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return "png", "image/png"
    if mt in ("image/jpeg", "image/jpg") or raw_bytes[:3] == b"\xff\xd8\xff":
        return "jpg", "image/jpeg"
    raise ValueError(f"Unsupported image mimeType={mime_type!r}")


def identify_targets(
    root_dir: Path, selected_files: list[str] | None = None
) -> tuple[list[str], set[str]]:
    buildings_path = root_dir / "viewer" / "data" / "buildings.json"
    manifest_path = root_dir / "viewer" / "assets" / "models" / "manifest.json"
    models_dir = root_dir / "viewer" / "assets" / "models"

    with open(buildings_path, "r", encoding="utf-8") as f:
        buildings = json.load(f)
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)["models"]

    non_ctx: set[str] = set()
    for fn in EXTRA_NON_CONTEXT_FILES:
        if fn in OPTIONAL_EXTRA_NON_CONTEXT_FILES and not (models_dir / fn).is_file():
            continue
        non_ctx.add(fn)

    ctx: set[str] = set()
    buildings_by_id = {b["id"]: b for b in buildings}

    for b in buildings:
        bid = b["id"]
        m = manifest.get(bid)
        if not m or not m.get("url"):
            continue
        fname = os.path.basename(m["url"].split("?")[0])
        if b.get("category") == "context":
            ctx.add(fname)
        else:
            non_ctx.add(fname)

    for bid, m in manifest.items():
        if bid in buildings_by_id or not m or not m.get("url"):
            continue
        fname = os.path.basename(m["url"].split("?")[0])
        if fname.startswith("context_pack_"):
            ctx.add(fname)
        else:
            non_ctx.add(fname)

    overlap = non_ctx & ctx
    if overlap:
        raise RuntimeError(f"Target collision with context GLBs detected: {sorted(overlap)}")

    if selected_files:
        chosen: set[str] = set()
        for raw_f in selected_files:
            fn = os.path.basename(str(raw_f).split("?")[0]).strip()
            if not fn or not fn.endswith(".glb"):
                raise ValueError(f"Invalid GLB file argument in --files: {raw_f!r}")
            if fn in ctx or fn.startswith("context_pack_"):
                raise RuntimeError(f"Refusing to optimize context GLB via --files: {fn}")
            chosen.add(fn)
        missing = [fn for fn in sorted(chosen) if not (models_dir / fn).is_file()]
        if missing:
            raise FileNotFoundError(f"Missing requested GLB files in {models_dir}: {missing}")
        return sorted(chosen), ctx

    missing = [fn for fn in sorted(non_ctx) if not (models_dir / fn).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing non-context GLB files: {missing}")

    return sorted(non_ctx), ctx


def preseed_existing_textures(textures_dir: Path) -> dict[str, dict]:
    sha_to_texfile: dict[str, dict] = {}
    if not textures_dir.is_dir():
        return sha_to_texfile
    for p in sorted(textures_dir.iterdir()):
        if not p.is_file() or p.name.startswith("."):
            continue
        raw = p.read_bytes()
        try:
            _, norm_mime = ext_for_image("", raw)
        except ValueError:
            continue
        sha = hashlib.sha256(raw).hexdigest()
        if sha not in sha_to_texfile:
            sha_to_texfile[sha] = {
                "filename": p.name,
                "sha256": sha,
                "byteLength": len(raw),
                "mimeType": norm_mime,
                "name": p.stem,
                "occurrences": 0,
                "preExisting": True,
            }
    return sha_to_texfile


def externalize_textures_and_repack(
    glb_bytes: bytes,
    textures_dir: Path,
    sha_to_texfile: dict[str, dict],
    record_occurrences: bool = True,
) -> tuple[bytes, dict]:
    gltf, bin_buf = parse_glb(glb_bytes)
    images = gltf.get("images", [])
    bvs = gltf.get("bufferViews", [])

    embedded_extracted = 0
    already_external = 0
    for idx, im in enumerate(images):
        if "bufferView" not in im:
            if "uri" in im:
                already_external += 1
            continue

        bv_idx = im["bufferView"]
        bv = bvs[bv_idx]
        off = bv.get("byteOffset", 0)
        ln = bv["byteLength"]
        img_bytes = bin_buf[off : off + ln]
        if len(img_bytes) != ln:
            raise ValueError(f"Image bufferView {bv_idx} truncated ({len(img_bytes)} != {ln})")

        sha = hashlib.sha256(img_bytes).hexdigest()
        sha8 = sha[:8]
        ext, norm_mime = ext_for_image(im.get("mimeType", ""), img_bytes)

        if sha not in sha_to_texfile:
            sname = sanitize_image_name(im.get("name", ""), idx)
            tex_fname = f"{sname}_{sha8}.{ext}"
            tex_path = textures_dir / tex_fname
            tex_path.write_bytes(img_bytes)
            sha_to_texfile[sha] = {
                "filename": tex_fname,
                "sha256": sha,
                "byteLength": len(img_bytes),
                "mimeType": norm_mime,
                "name": im.get("name", sname),
                "occurrences": 0,
                "preExisting": False,
            }

        if record_occurrences:
            sha_to_texfile[sha]["occurrences"] += 1
        tex_fname = sha_to_texfile[sha]["filename"]

        new_im = {}
        if "name" in im:
            new_im["name"] = im["name"]
        new_im["mimeType"] = im.get("mimeType") or norm_mime
        new_im["uri"] = f"../textures/{tex_fname}"
        if "extensions" in im:
            new_im["extensions"] = im["extensions"]
        if "extras" in im:
            new_im["extras"] = im["extras"]
        images[idx] = new_im
        embedded_extracted += 1

    if embedded_extracted == 0:
        return glb_bytes, {
            "embeddedImagesExtracted": 0,
            "alreadyExternalImages": already_external,
            "removedBufferViews": 0,
        }

    # Collect all still-referenced bufferView indices
    referenced_bvs: set[int] = set()
    for acc in gltf.get("accessors", []):
        if "bufferView" in acc:
            referenced_bvs.add(acc["bufferView"])
        sparse = acc.get("sparse")
        if sparse:
            if "indices" in sparse and "bufferView" in sparse["indices"]:
                referenced_bvs.add(sparse["indices"]["bufferView"])
            if "values" in sparse and "bufferView" in sparse["values"]:
                referenced_bvs.add(sparse["values"]["bufferView"])

    for im in gltf.get("images", []):
        if "bufferView" in im:
            referenced_bvs.add(im["bufferView"])

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            exts = prim.get("extensions", {})
            draco_ext = exts.get("KHR_draco_mesh_compression")
            if draco_ext and "bufferView" in draco_ext:
                referenced_bvs.add(draco_ext["bufferView"])

    old_to_new: dict[int, int] = {}
    new_bvs = []
    new_bin = bytearray()

    for old_idx in sorted(referenced_bvs):
        bv = dict(bvs[old_idx])
        off = bv.get("byteOffset", 0)
        ln = bv["byteLength"]
        chunk = bin_buf[off : off + ln]
        if len(chunk) != ln:
            raise ValueError(f"Referenced bufferView {old_idx} truncated ({len(chunk)} != {ln})")

        # 4-byte align every bufferView start offset
        pad = (4 - (len(new_bin) % 4)) % 4
        if pad:
            new_bin += b"\x00" * pad

        new_offset = len(new_bin)
        new_bin += chunk

        bv["buffer"] = 0
        bv["byteOffset"] = new_offset
        bv["byteLength"] = ln
        old_to_new[old_idx] = len(new_bvs)
        new_bvs.append(bv)

    # Remap all bufferView references
    for acc in gltf.get("accessors", []):
        if "bufferView" in acc:
            acc["bufferView"] = old_to_new[acc["bufferView"]]
        sparse = acc.get("sparse")
        if sparse:
            if "indices" in sparse and "bufferView" in sparse["indices"]:
                sparse["indices"]["bufferView"] = old_to_new[sparse["indices"]["bufferView"]]
            if "values" in sparse and "bufferView" in sparse["values"]:
                sparse["values"]["bufferView"] = old_to_new[sparse["values"]["bufferView"]]

    for im in gltf.get("images", []):
        if "bufferView" in im:
            im["bufferView"] = old_to_new[im["bufferView"]]

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            exts = prim.get("extensions", {})
            draco_ext = exts.get("KHR_draco_mesh_compression")
            if draco_ext and "bufferView" in draco_ext:
                draco_ext["bufferView"] = old_to_new[draco_ext["bufferView"]]

    if new_bvs:
        gltf["bufferViews"] = new_bvs
    else:
        gltf.pop("bufferViews", None)

    repacked = build_glb(gltf, bytes(new_bin))
    return repacked, {
        "embeddedImagesExtracted": embedded_extracted,
        "alreadyExternalImages": already_external,
        "removedBufferViews": len(bvs) - len(new_bvs),
    }


def verify_all_targets(root_dir: Path, targets: list[str]) -> dict:
    models_dir = root_dir / "viewer" / "assets" / "models"
    valid_count = 0
    remaining_embedded_images = 0
    external_uri_refs = 0
    missing_external_textures = []
    draco_files = 0
    non_draco_files = []
    annex_turret_found = "annex_east.glb" not in targets
    plaza_pine_nodes_preserved = True

    for fn in targets:
        p = models_dir / fn
        data = p.read_bytes()
        gltf, bin_buf = parse_glb(data)

        # Verify bufferViews lie within BIN chunk
        bvs = gltf.get("bufferViews", [])
        if bvs:
            buf0_len = gltf["buffers"][0]["byteLength"]
            if buf0_len > len(bin_buf):
                raise ValueError(f"{fn}: buffers[0].byteLength ({buf0_len}) > BIN chunk ({len(bin_buf)})")
            for bi, bv in enumerate(bvs):
                off = bv.get("byteOffset", 0)
                ln = bv["byteLength"]
                if off + ln > buf0_len:
                    raise ValueError(f"{fn}: bufferView[{bi}] out of bounds ({off}+{ln} > {buf0_len})")

        # Verify all bufferView indices in accessors and draco primitives
        for ai, acc in enumerate(gltf.get("accessors", [])):
            if "bufferView" in acc and not (0 <= acc["bufferView"] < len(bvs)):
                raise ValueError(f"{fn}: accessor[{ai}].bufferView out of range")
            sp = acc.get("sparse")
            if sp:
                for sk in ("indices", "values"):
                    if sk in sp and "bufferView" in sp[sk]:
                        if not (0 <= sp[sk]["bufferView"] < len(bvs)):
                            raise ValueError(f"{fn}: accessor[{ai}].sparse.{sk}.bufferView out of range")

        uses_draco = "KHR_draco_mesh_compression" in gltf.get("extensionsUsed", [])
        if uses_draco:
            draco_files += 1
        else:
            non_draco_files.append(fn)

        for mi, mesh in enumerate(gltf.get("meshes", [])):
            for pi, prim in enumerate(mesh.get("primitives", [])):
                dext = prim.get("extensions", {}).get("KHR_draco_mesh_compression")
                if dext:
                    if not (0 <= dext["bufferView"] < len(bvs)):
                        raise ValueError(f"{fn}: mesh[{mi}].prim[{pi}] draco bufferView out of range")

        # Verify images
        for ii, im in enumerate(gltf.get("images", [])):
            if "bufferView" in im:
                remaining_embedded_images += 1
            uri = im.get("uri")
            if not uri:
                raise ValueError(f"{fn}: images[{ii}] missing uri")
            external_uri_refs += 1
            resolved = (models_dir / uri).resolve()
            if not resolved.is_file():
                missing_external_textures.append(f"{fn}:{uri}")

        if fn == "annex_east.glb":
            node_names = [n.get("name") for n in gltf.get("nodes", [])]
            annex_turret_found = "AnnexEast_02_OctagonalTurret" in node_names

        if fn in ("daehan_front_plaza_early.glb", "daehan_front_plaza_now.glb", "daehan_front_plaza.glb"):
            node_names = [n.get("name") or "" for n in gltf.get("nodes", [])]
            if not any("PineGrove" in nm for nm in node_names):
                plaza_pine_nodes_preserved = False

        valid_count += 1

    return {
        "verifiedGlbCount": valid_count,
        "dracoGlbCount": draco_files,
        "nonDracoGlbs": non_draco_files,
        "remainingEmbeddedImages": remaining_embedded_images,
        "externalTextureUriRefsChecked": external_uri_refs,
        "missingExternalTextures": missing_external_textures,
        "annexEastTurretNodePreserved": annex_turret_found,
        "plazaPineGroveNodesPreserved": plaza_pine_nodes_preserved,
    }


def main():
    ap = argparse.ArgumentParser(description="Optimize non-context GLBs (Draco + external textures)")
    ap.add_argument("--root", default=".", help="Workspace root directory")
    ap.add_argument(
        "--node-modules",
        default="",
        help="Optional explicit path to node_modules containing @gltf-transform/* and draco3dgltf",
    )
    ap.add_argument(
        "--files",
        nargs="+",
        default=None,
        help="Optional subset of non-context GLB filenames or paths to optimize",
    )
    ap.add_argument("--report-out", default="", help="Optional JSON report path")
    args = ap.parse_args()

    root_dir = Path(args.root).resolve()
    models_dir = root_dir / "viewer" / "assets" / "models"
    textures_dir = root_dir / "viewer" / "assets" / "textures"
    textures_dir.mkdir(parents=True, exist_ok=True)

    node_modules_dir = resolve_gltf_node_modules(root_dir, args.node_modules)
    targets, ctx_set = identify_targets(root_dir, selected_files=args.files)
    mode_label = "selected" if args.files else "all"
    print(
        f"[1/4] Identified {len(targets)} ({mode_label}) non-context GLBs "
        f"(context GLBs untouched: {len(ctx_set)}, node_modules: {node_modules_dir})"
    )

    before_sizes = {fn: (models_dir / fn).stat().st_size for fn in targets}
    total_before_bytes = sum(before_sizes.values())

    with tempfile.TemporaryDirectory(prefix="w1_glb_opt_") as tmpdir:
        tmp_path = Path(tmpdir)
        draco_out_dir = tmp_path / "draco_stage"
        draco_out_dir.mkdir()

        draco_items = []
        for fn in targets:
            if fn in SKIP_DRACO_FILES:
                continue
            draco_items.append(
                {
                    "name": fn,
                    "src": str(models_dir / fn),
                    "dst": str(draco_out_dir / fn),
                }
            )

        draco_results = {}
        if draco_items:
            helper_js = tmp_path / "run_draco.js"
            cfg_json = tmp_path / "draco_cfg.json"
            rep_json = tmp_path / "draco_report.json"

            helper_js.write_text(NODE_DRACO_HELPER, encoding="utf-8")
            cfg_json.write_text(
                json.dumps({"items": draco_items, "outReport": str(rep_json)}, indent=2),
                encoding="utf-8",
            )

            print(
                f"[2/4] Running Draco mesh compression on {len(draco_items)} GLBs "
                f"(skipping {[fn for fn in targets if fn in SKIP_DRACO_FILES]})..."
            )
            env = os.environ.copy()
            env["NODE_PATH"] = node_modules_dir
            subprocess.run(["node", str(helper_js), str(cfg_json)], env=env, check=True)
            draco_results = json.loads(rep_json.read_text(encoding="utf-8"))
        else:
            print("[2/4] No Draco-eligible GLBs in target list (all in SKIP_DRACO_FILES).")

        # Stage 2: Externalize textures & compare pure externalized sizes (Draco vs raw)
        final_stage_dir = tmp_path / "final_stage"
        final_stage_dir.mkdir()

        sha_to_texfile = preseed_existing_textures(textures_dir)
        per_file_stats = {}
        textured_glb_count = 0
        total_embedded_images_extracted = 0
        total_raw_externalized_bytes = 0
        changed_files: list[str] = []

        print("[3/4] Externalizing textures & repacking BIN chunks...")
        for fn in targets:
            orig_bytes = (models_dir / fn).read_bytes()
            raw_ext_bytes, tex_info = externalize_textures_and_repack(
                orig_bytes, textures_dir, sha_to_texfile, record_occurrences=True
            )
            total_raw_externalized_bytes += len(raw_ext_bytes)

            if fn in SKIP_DRACO_FILES:
                final_bytes = raw_ext_bytes
                draco_status = "skipped_coplanar_raw"
            else:
                draco_info = draco_results[fn]
                if draco_info["status"] == "already_draco":
                    final_bytes = raw_ext_bytes
                    draco_status = "already_draco"
                elif draco_info["status"] == "encoded":
                    stage1_bytes = (draco_out_dir / fn).read_bytes()
                    draco_ext_bytes, _ = externalize_textures_and_repack(
                        stage1_bytes, textures_dir, sha_to_texfile, record_occurrences=False
                    )
                    if len(draco_ext_bytes) >= len(raw_ext_bytes):
                        final_bytes = raw_ext_bytes
                        draco_status = "skipped_larger"
                    else:
                        final_bytes = draco_ext_bytes
                        draco_status = "compressed"
                else:
                    final_bytes = raw_ext_bytes
                    draco_status = draco_info["status"]

            if tex_info["embeddedImagesExtracted"] > 0 or tex_info["alreadyExternalImages"] > 0:
                textured_glb_count += 1
            total_embedded_images_extracted += tex_info["embeddedImagesExtracted"]

            if final_bytes != orig_bytes:
                out_file = final_stage_dir / fn
                out_file.write_bytes(final_bytes)
                changed_files.append(fn)

            per_file_stats[fn] = {
                "beforeBytes": before_sizes[fn],
                "afterTextureExternalizeBytes": len(raw_ext_bytes),
                "afterFinalBytes": len(final_bytes),
                "dracoStatus": draco_status,
                "embeddedImagesExtracted": tex_info["embeddedImagesExtracted"],
                "alreadyExternalImages": tex_info["alreadyExternalImages"],
                "removedBufferViews": tex_info["removedBufferViews"],
                "updatedOnDisk": final_bytes != orig_bytes,
            }

        # Atomically move modified final files into viewer/assets/models/
        for fn in changed_files:
            shutil.move(str(final_stage_dir / fn), str(models_dir / fn))

    print(f"[4/4] Verifying {len(targets)} optimized GLBs and external textures (updated on disk: {len(changed_files)})...")
    verification = verify_all_targets(root_dir, targets)
    if verification["remainingEmbeddedImages"] != 0:
        raise RuntimeError(f"Remaining embedded images: {verification['remainingEmbeddedImages']}")
    if verification["missingExternalTextures"]:
        raise RuntimeError(f"Missing external textures: {verification['missingExternalTextures']}")
    if not verification["annexEastTurretNodePreserved"]:
        raise RuntimeError("AnnexEast_02_OctagonalTurret node name lost in annex_east.glb!")
    if not verification["plazaPineGroveNodesPreserved"]:
        raise RuntimeError("PineGrove node name lost in daehan_front_plaza GLB!")

    after_sizes = {fn: (models_dir / fn).stat().st_size for fn in targets}
    total_after_bytes = sum(after_sizes.values())

    texture_files = sorted(f for f in textures_dir.iterdir() if f.is_file() and not f.name.startswith("."))
    total_textures_bytes = sum(f.stat().st_size for f in texture_files)

    draco_applied_files = [
        fn for fn, st in per_file_stats.items() if st["dracoStatus"] in ("compressed", "already_draco")
    ]
    draco_skipped_larger = [
        fn for fn, st in per_file_stats.items() if st["dracoStatus"] == "skipped_larger"
    ]
    draco_fallback_errors = [
        fn for fn, st in per_file_stats.items() if st["dracoStatus"] == "fallback_error"
    ]
    if draco_fallback_errors:
        raise RuntimeError(f"Draco fallback errors encountered: {draco_fallback_errors}")

    texture_extraction_glb_savings_bytes = total_before_bytes - total_raw_externalized_bytes
    draco_savings_bytes = total_raw_externalized_bytes - total_after_bytes
    newly_created_textures = [v for v in sha_to_texfile.values() if not v.get("preExisting")]

    summary = {
        "targetNonContextGlbCount": len(targets),
        "updatedGlbCount": len(changed_files),
        "untouchedContextGlbCount": len(ctx_set),
        "contextOverlapCount": 0,
        "glbTotalBeforeBytes": total_before_bytes,
        "glbTotalBeforeMiB": round(total_before_bytes / (1024 * 1024), 4),
        "glbAfterTextureExternalizeBytes": total_raw_externalized_bytes,
        "glbAfterTextureExternalizeMiB": round(total_raw_externalized_bytes / (1024 * 1024), 4),
        "glbTotalAfterBytes": total_after_bytes,
        "glbTotalAfterMiB": round(total_after_bytes / (1024 * 1024), 4),
        "texturesDirFileCount": len(texture_files),
        "texturesDirTotalBytes": total_textures_bytes,
        "texturesDirTotalMiB": round(total_textures_bytes / (1024 * 1024), 4),
        "newlyExtractedTextureFileCount": len(newly_created_textures),
        "combinedAfterBytes": total_after_bytes + total_textures_bytes,
        "combinedAfterMiB": round((total_after_bytes + total_textures_bytes) / (1024 * 1024), 4),
        "netCombinedSavingsBytes": total_before_bytes - (total_after_bytes + total_textures_bytes),
        "netCombinedSavingsMiB": round(
            (total_before_bytes - (total_after_bytes + total_textures_bytes)) / (1024 * 1024), 4
        ),
        "dracoCandidateCount": len([fn for fn in targets if fn not in SKIP_DRACO_FILES]),
        "dracoAppliedCount": len(draco_applied_files),
        "dracoSkippedCoplanarRaw": sorted(fn for fn in targets if fn in SKIP_DRACO_FILES),
        "dracoSkippedLarger": draco_skipped_larger,
        "dracoFallbackErrors": draco_fallback_errors,
        "dracoSavingsBytes": draco_savings_bytes,
        "dracoSavingsMiB": round(draco_savings_bytes / (1024 * 1024), 4),
        "texturedGlbCount": textured_glb_count,
        "embeddedImagesBeforeCount": total_embedded_images_extracted,
        "uniqueTexturesIndexedCount": len(sha_to_texfile),
        "textureExtractionGlbReductionBytes": texture_extraction_glb_savings_bytes,
        "textureExtractionGlbReductionMiB": round(
            texture_extraction_glb_savings_bytes / (1024 * 1024), 4
        ),
        "verification": verification,
        "uniqueTextures": sorted(sha_to_texfile.values(), key=lambda x: x["filename"]),
        "perFile": per_file_stats,
    }

    print(
        f"Done: {len(targets)} GLBs {summary['glbTotalBeforeMiB']:.2f} MiB -> {summary['glbTotalAfterMiB']:.2f} MiB "
        f"(updated {len(changed_files)} files; + {summary['texturesDirFileCount']} shared textures = "
        f"{summary['texturesDirTotalMiB']:.2f} MiB, new textures: {len(newly_created_textures)}; "
        f"Draco applied: {summary['dracoAppliedCount']}/{summary['dracoCandidateCount']}, "
        f"texture savings: {summary['textureExtractionGlbReductionMiB']:.2f} MiB, "
        f"Draco savings: {summary['dracoSavingsMiB']:.2f} MiB)"
    )

    if args.report_out:
        rep_path = Path(args.report_out)
        rep_path.parent.mkdir(parents=True, exist_ok=True)
        rep_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote report to {rep_path}")


if __name__ == "__main__":
    main()
