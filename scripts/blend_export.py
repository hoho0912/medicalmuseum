#!/usr/bin/env python3
"""블렌더 원본 파일(blender/<id>.blend)에서 후보 GLB를 뷰어 밖 폴더로 내보내고 최적화(Draco·공용 외부 텍스처)한다.

뷰어 폴더(viewer/assets/models/)에는 쓰지 않으며, blender/master_models.json 의 glbSha256 도 바꾸지 않는다.
합격 판정(judge.mjs)을 통과한 후보만 `scripts/model_swap.py install` 로 뷰어에 넣고 glbSha256 을 갱신한다.

쓰는 법:
  python3 scripts/blend_export.py <모델 id> [<모델 id> ...]              # out/candidates/<시각>/ 에 내보내기(최적화 포함)
  python3 scripts/blend_export.py <모델 id> --out-dir /tmp/test_export   # 지정한 뷰어 밖 폴더로 내보내기
  python3 scripts/blend_export.py --sync-gitignore                       # blender/master_models.json 기준으로 .gitignore 표식 사이 줄만 동기화
  python3 scripts/blend_export.py --register <모델 id> [<모델 id> ...]   # 새 원본 모델을 master_models.json 에 등록하고 .gitignore 표식 사이 줄 동기화

동작:
  1. blender/master_models.json 에서 대상 모델의 원본(.blend)과 GLB 파일명을 읽는다.
  2. /Applications/Blender.app/Contents/MacOS/Blender --background 로 원본 파일을 열어
     스튜디오 보조 오브젝트(StudioGround·CAMERA·LIGHT)를 제외한 모델만 임시 스테이징에 GLB로 내보낸다.
  3. scripts/optimize_non_context_glbs.py 로 대상 GLB에 Draco 압축과 공용 외부 텍스처 분리를 적용한다.
     (SKIP_DRACO_FILES 인 r19282599.glb·r19282599_1978.glb 는 Draco를 건너뛰고 텍스처 분리만 적용.)
  4. 최종 후보 GLB를 --out-dir(미지정 시 out/candidates/<시각>/)에 복사하고 다음 할 일(판정 요청 파일 → judge.mjs → model_swap.py install)을 출력한다.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.dirname(SCRIPTS_DIR)
DEFAULT_BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
GITIGNORE_START_MARKER = "# master blends — scripts/blend_export.py가 고침"
GITIGNORE_END_MARKER = "# end master blends"

BLENDER_EXPORT_HELPER = r"""
import bpy
import json
import os
import sys

cfg_path = sys.argv[sys.argv.index("--") + 1]
cfg = json.load(open(cfg_path, encoding="utf-8"))
skip_names = {"StudioGround", "Cam_Preview", "KeySun"}
results = {}

for item in cfg["items"]:
    mid = item["id"]
    blend_path = item["blend"]
    dst_glb = item["dst_glb"]
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    bpy.ops.object.select_all(action="DESELECT")
    mesh_objs = []
    selected_names = []
    for o in bpy.data.objects:
        if o.type in ("CAMERA", "LIGHT") or o.name in skip_names or o.name.startswith("Studio"):
            continue
        o.select_set(True)
        selected_names.append(o.name)
        if o.type == "MESH":
            mesh_objs.append(o)
    if not mesh_objs:
        raise RuntimeError(f"No MESH objects found in {blend_path}")
    bpy.context.view_layer.objects.active = mesh_objs[0]
    os.makedirs(os.path.dirname(dst_glb), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=dst_glb,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_texcoords=True,
        export_normals=True,
    )
    results[mid] = {
        "blend": blend_path,
        "rawGlb": dst_glb,
        "rawBytes": os.path.getsize(dst_glb),
        "meshes": len(mesh_objs),
        "blenderVerts": sum(len(o.data.vertices) for o in mesh_objs),
        "selectedObjects": selected_names,
    }

with open(cfg["out_json"], "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)
"""


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_master(root_dir: Path) -> tuple[Path, dict]:
    mp = root_dir / "blender" / "master_models.json"
    if not mp.is_file():
        raise FileNotFoundError(f"Master models file not found: {mp}")
    with open(mp, "r", encoding="utf-8") as f:
        return mp, json.load(f)


def expected_gitignore_lines(master_doc: dict) -> list[str]:
    models = master_doc.get("models") or {}
    lines: list[str] = []
    seen: set[str] = set()
    for mid in sorted(models):
        entry = models[mid] if isinstance(models[mid], dict) else {}
        blend_rel = (entry.get("blend") or f"blender/{mid}.blend").replace("\\", "/")
        line = f"!{blend_rel}"
        if line not in seen:
            seen.add(line)
            lines.append(line)
    return lines


def sync_master_blends_gitignore(
    root_dir: Path,
    master_doc: dict | None = None,
    gitignore_path: Path | None = None,
) -> dict:
    if master_doc is None:
        _, master_doc = load_master(root_dir)
    gi_path = gitignore_path or (root_dir / ".gitignore")
    if not gi_path.is_file():
        raise FileNotFoundError(f".gitignore file not found: {gi_path}")

    old_text = gi_path.read_text(encoding="utf-8")
    old_lines = old_text.splitlines()
    entries = expected_gitignore_lines(master_doc)
    block_lines = [GITIGNORE_START_MARKER, *entries, GITIGNORE_END_MARKER]

    start_idxs = [i for i, ln in enumerate(old_lines) if ln.strip() == GITIGNORE_START_MARKER]
    end_idxs = [i for i, ln in enumerate(old_lines) if ln.strip() == GITIGNORE_END_MARKER]

    if len(start_idxs) == 1 and len(end_idxs) == 1 and start_idxs[0] < end_idxs[0]:
        new_lines = old_lines[: start_idxs[0]] + block_lines + old_lines[end_idxs[0] + 1 :]
    elif not start_idxs and not end_idxs:
        base_idxs = [i for i, ln in enumerate(old_lines) if ln.strip() == "blender/*.blend"]
        if not base_idxs:
            raise ValueError(".gitignore 에 'blender/*.blend' 줄이 없어 표식 블록을 삽입할 수 없습니다.")
        insert_at = base_idxs[0] + 1
        new_lines = old_lines[:insert_at] + block_lines + old_lines[insert_at:]
    else:
        raise ValueError(
            f".gitignore 의 표식 주석 짝이 맞지 않습니다 (start={start_idxs}, end={end_idxs})."
        )

    new_text = "\n".join(new_lines) + "\n"
    changed = new_text != old_text
    if changed:
        tmp_gi = gi_path.with_name(gi_path.name + ".tmp")
        tmp_gi.write_text(new_text, encoding="utf-8")
        os.replace(tmp_gi, gi_path)

    rel_gi = str(gi_path.relative_to(root_dir)) if gi_path.is_relative_to(root_dir) else str(gi_path)
    return {
        "gitignore": rel_gi,
        "entryCount": len(entries),
        "changed": changed,
    }


def register_models(
    ids: list[str],
    root_dir: Path,
    origin_script: str | None = None,
    protected_in_batch: bool = False,
) -> dict:
    master_path, master_doc = load_master(root_dir)
    models = master_doc.setdefault("models", {})
    added: list[str] = []
    updated: list[str] = []
    for mid in ids:
        blend_rel = f"blender/{mid}.blend"
        glb_rel = f"viewer/assets/models/{mid}.glb"
        bp = root_dir / blend_rel
        if not bp.is_file() or bp.stat().st_size == 0:
            raise SystemExit(f"블렌더 원본 파일이 없습니다: {bp}")
        gp = root_dir / glb_rel
        is_new = mid not in models
        entry = dict(models.get(mid) or {})
        entry["blend"] = blend_rel
        entry["glb"] = glb_rel
        if origin_script is not None:
            entry["originScript"] = origin_script
        elif "originScript" not in entry:
            entry["originScript"] = ""
        entry["protectedInBatch"] = bool(protected_in_batch or entry.get("protectedInBatch", False))
        if gp.is_file():
            entry["glbSha256"] = sha256_file(gp)
        models[mid] = entry
        (added if is_new else updated).append(mid)

    master_doc["models"] = {k: models[k] for k in sorted(models)}
    master_doc["modelCount"] = len(master_doc["models"])
    tmp_master = master_path.with_suffix(".json.tmp")
    tmp_master.write_text(json.dumps(master_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp_master, master_path)
    gi_sync = sync_master_blends_gitignore(root_dir, master_doc=master_doc)
    return {
        "ok": True,
        "added": added,
        "updated": updated,
        "modelCount": master_doc["modelCount"],
        "gitignoreSync": gi_sync,
    }


def export_models(
    ids: list[str],
    root_dir: Path,
    blender_bin: str = DEFAULT_BLENDER,
    out_dir: Path | None = None,
    skip_optimize: bool = False,
) -> dict:
    _, master_doc = load_master(root_dir)
    models = master_doc.get("models") or {}

    unknown = [mid for mid in ids if mid not in models]
    if unknown:
        raise SystemExit(f"master_models.json 에 없는 모델 id: {unknown}")

    missing_blends = []
    for mid in ids:
        bp = root_dir / models[mid]["blend"]
        if not bp.is_file():
            missing_blends.append(str(bp))
    if missing_blends:
        raise SystemExit(f"블렌더 원본 파일이 없습니다: {missing_blends}")

    if not os.path.isfile(blender_bin):
        raise SystemExit(f"Blender 실행 파일을 찾을 수 없습니다: {blender_bin}")

    if out_dir is None:
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        target_out_dir = (root_dir / "out" / "candidates" / stamp).resolve()
    else:
        target_out_dir = out_dir.resolve()

    viewer_dir = (root_dir / "viewer").resolve()
    if target_out_dir == viewer_dir or viewer_dir in target_out_dir.parents:
        raise SystemExit(
            f"뷰어 폴더(viewer/) 아래에는 내보낼 수 없습니다: {target_out_dir}\n"
            "후보 폴더(기본 out/candidates/<시각>/)로 내보낸 뒤 judge.mjs 판정을 거쳐 model_swap.py install 로 넣으십시오."
        )

    opt_script = os.path.join(SCRIPTS_DIR, "optimize_non_context_glbs.py")

    with tempfile.TemporaryDirectory(prefix="blend_export_") as td:
        td_path = Path(td)
        # Always run in an isolated staging root so viewer/assets/models/, viewer/assets/textures/,
        # blender/master_models.json, and .gitignore are never modified by blend_export.py.
        stage_root = td_path / "stage_root"
        stage_models = stage_root / "viewer" / "assets" / "models"
        stage_textures = stage_root / "viewer" / "assets" / "textures"
        stage_data = stage_root / "viewer" / "data"
        stage_models.mkdir(parents=True)
        stage_textures.mkdir(parents=True)
        stage_data.mkdir(parents=True)
        shutil.copy2(root_dir / "viewer" / "data" / "buildings.json", stage_data / "buildings.json")
        shutil.copy2(
            root_dir / "viewer" / "assets" / "models" / "manifest.json",
            stage_models / "manifest.json",
        )
        existing_tex_names: set[str] = set()
        real_tex_dir = root_dir / "viewer" / "assets" / "textures"
        if real_tex_dir.is_dir():
            for tf in real_tex_dir.iterdir():
                if tf.is_file() and not tf.name.startswith("."):
                    shutil.copy2(tf, stage_textures / tf.name)
                    existing_tex_names.add(tf.name)

        export_root = stage_root
        target_models_dir = stage_models

        items = []
        glb_filenames = []
        for mid in ids:
            glb_fname = os.path.basename(models[mid]["glb"])
            glb_filenames.append(glb_fname)
            items.append({
                "id": mid,
                "blend": str((root_dir / models[mid]["blend"]).resolve()),
                "dst_glb": str((target_models_dir / glb_fname).resolve()),
            })

        cfg_path = td_path / "export_cfg.json"
        b_out_json = td_path / "blender_out.json"
        helper_py = td_path / "export_helper.py"
        cfg_path.write_text(json.dumps({"items": items, "out_json": str(b_out_json)}, indent=2), encoding="utf-8")
        helper_py.write_text(BLENDER_EXPORT_HELPER, encoding="utf-8")

        subprocess.run(
            [blender_bin, "--background", "--python", str(helper_py), "--", str(cfg_path)],
            check=True,
        )
        b_results = json.loads(b_out_json.read_text(encoding="utf-8"))

        opt_report = None
        if not skip_optimize:
            opt_report_path = td_path / "opt_report.json"
            subprocess.run(
                [
                    sys.executable,
                    opt_script,
                    "--root",
                    str(export_root),
                    "--files",
                    *glb_filenames,
                    "--report-out",
                    str(opt_report_path),
                ],
                check=True,
            )
            opt_report = json.loads(opt_report_path.read_text(encoding="utf-8"))

        target_out_dir.mkdir(parents=True, exist_ok=True)
        new_textures: list[str] = []
        for tf in sorted(stage_textures.iterdir()):
            if tf.is_file() and not tf.name.startswith(".") and tf.name not in existing_tex_names:
                tex_out_dir = target_out_dir / "textures"
                tex_out_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(tf, tex_out_dir / tf.name)
                new_textures.append(tf.name)

        exported_summary = {}
        for mid in ids:
            glb_fname = os.path.basename(models[mid]["glb"])
            staged_glb = target_models_dir / glb_fname
            final_dst = target_out_dir / glb_fname
            shutil.copy2(staged_glb, final_dst)
            digest = sha256_file(final_dst)
            per_opt = (opt_report or {}).get("perFile", {}).get(glb_fname, {})
            out_glb_display = (
                str(final_dst.relative_to(root_dir))
                if final_dst.is_relative_to(root_dir)
                else str(final_dst)
            )
            exported_summary[mid] = {
                "outGlb": out_glb_display,
                "rawBytes": b_results[mid]["rawBytes"],
                "finalBytes": final_dst.stat().st_size,
                "dracoStatus": per_opt.get("dracoStatus"),
                "embeddedImagesExtracted": per_opt.get("embeddedImagesExtracted"),
                "sha256": digest,
                "masterUpdated": False,
            }

    out_dir_display = (
        str(target_out_dir.relative_to(root_dir))
        if target_out_dir.is_relative_to(root_dir)
        else str(target_out_dir)
    )
    cand_args = " ".join(f"--candidate {mid}={exported_summary[mid]['outGlb']}" for mid in ids)
    next_steps = [
        "1) 판정 요청 파일 작성 (보기: out/blend_master_20261217/판정요청_보기.json)",
        "2) 판정 프로그램 실행: node ~/.claude/hooks/inspection-gate/judge.mjs <판정 요청 파일.json>",
        f"3) 합격 후보 뷰어 설치: python3 scripts/model_swap.py install <시도 폴더> {cand_args}",
        "4) 시도 닫기: python3 scripts/model_swap.py accept <시도 폴더>",
    ]

    return {
        "ok": True,
        "outDir": out_dir_display,
        "blender": blender_bin,
        "count": len(ids),
        "exported": exported_summary,
        "newTextures": new_textures,
        "masterUpdated": False,
        "nextSteps": next_steps,
    }


def main():
    ap = argparse.ArgumentParser(description="블렌더 원본(.blend)에서 후보 GLB 내보내기·최적화(뷰어·master_models.json 무변경)")
    ap.add_argument("ids", nargs="*", help="blender/master_models.json 에 등록된 모델 id")
    ap.add_argument("--root", default=DEFAULT_ROOT, help="작업 폴더 루트 경로")
    ap.add_argument("--blender", default=DEFAULT_BLENDER, help="Blender 실행 파일 경로")
    ap.add_argument("--out-dir", default=None, help="후보 출력 폴더 (기본: out/candidates/<시각>/, viewer/ 아래는 금지)")
    ap.add_argument("--skip-optimize", action="store_true", help="Draco·외부 텍스처 최적화를 건너뜀")
    ap.add_argument("--sync-gitignore", action="store_true", help="blender/master_models.json 기준으로 .gitignore 의 표식 사이 줄을 동기화")
    ap.add_argument("--register", action="store_true", help="지정한 모델 id 를 blender/master_models.json 에 등록하고 .gitignore 표식 사이 줄을 동기화")
    ap.add_argument("--origin-script", default=None, help="--register 시 originScript 값")
    ap.add_argument("--protected-in-batch", action="store_true", help="--register 시 protectedInBatch=true 로 기록")
    args = ap.parse_args()

    root_dir = Path(args.root).resolve()

    if args.register:
        if not args.ids:
            ap.error("--register 사용 시 하나 이상의 모델 id가 필요합니다.")
        res = register_models(
            ids=args.ids,
            root_dir=root_dir,
            origin_script=args.origin_script,
            protected_in_batch=args.protected_in_batch,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    if args.sync_gitignore:
        gi_sync = sync_master_blends_gitignore(root_dir)
        print(json.dumps({"ok": True, "gitignoreSync": gi_sync}, indent=2, ensure_ascii=False))
        return

    if not args.ids:
        ap.error("내보낼 모델 id를 하나 이상 지정하거나 --sync-gitignore / --register 를 사용하십시오.")

    res = export_models(
        ids=args.ids,
        root_dir=root_dir,
        blender_bin=args.blender,
        out_dir=Path(args.out_dir).resolve() if args.out_dir else None,
        skip_optimize=args.skip_optimize,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    print("\n다음 할 일:")
    for step in res["nextSteps"]:
        print(" ", step)


if __name__ == "__main__":
    main()
