#!/usr/bin/env python3
"""건물의 블렌더 모델을 새로 더하거나 바꾸는 시도를 시작할 때 원래 상태를 저장하고, 실패하면 그 상태로 되돌린다.

무엇을 막는가: 새 모델 시도가 실패했는데 원래 모델로 돌아갈 파일이 없어 실패한 모델을 계속 고쳐 쓰는 것.
못 막는가: begin 을 부르지 않고 시작한 시도, begin 때 --script 로 알려 주지 않은 제작 스크립트의 변경,
  시도하는 동안 다른 작업이 같은 제작 스크립트·특징점·사진 맞춤 파일에 한 고침(되돌리면 파일을 통째로 되돌려 그 고침도 사라진다 — 그래서 시도는 한 번에 1개만 연다),
  되돌릴지 말지의 판단(판단 기준은 ../블렌더_지시문_합격기준.md 9절).

원래 상태로 저장하는 것: 그 건물의 .glb, 블렌더 원본 파일(blender/<id>.blend, master_models.json 포함),
  모델 목록(manifest.json) 항목, 건물 자료(buildings.json) 항목,
  알려 준 제작 스크립트 파일, 특징점(landmarks_3d.json)·사진 맞춤(photo_presets.json)·맞춤 색인(photo_match_index.npz).

쓰는 법:
  python3 scripts/model_swap.py begin <건물 id> [<건물 id> ...] --script blender/build_x.py [--note "무엇을 시도하는가"]
  python3 scripts/model_swap.py install <시도 폴더> --candidate <id>=<후보 GLB> [...]   # 판정 합격 후보만 뷰어에 바이트 그대로 복사·master_models.json 갱신
  python3 scripts/model_swap.py rollback <시도 폴더>      # 원래 상태로 되돌림
  python3 scripts/model_swap.py accept <시도 폴더>        # 합격 기록·고친 직후 검사 확인 뒤 시도 닫기(합격 GLB는 재최적화하지 않음)
  python3 scripts/model_swap.py list
rollback 과 accept 는 시도를 닫은 뒤 archive_rounds.py 로 끝난 회차의 사본을 외장 디스크 T31로 옮기고 원래 자리에 링크를 남긴다.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.dirname(SCRIPTS_DIR)
ROOT = DEFAULT_ROOT
TRIALS = os.path.join(ROOT, "out/model_trials")
MANIFEST = os.path.join(ROOT, "viewer/assets/models/manifest.json")
BUILDINGS = os.path.join(ROOT, "viewer/data/buildings.json")
MASTER_MODELS = os.path.join(ROOT, "blender/master_models.json")
DEFAULT_LEDGER = os.path.expanduser("~/.claude/blender-pass/ledger.json")
SHARED = [
    "viewer/data/landmarks_3d.json",
    "viewer/data/photo_presets.json",
    "scripts/photo_match_index.npz",
    "blender/master_models.json",
]


def _resolve_ledger(ledger_arg=None):
    if ledger_arg:
        return os.path.abspath(os.path.expanduser(ledger_arg))
    env_val = os.environ.get("INSPECTION_LEDGER")
    if env_val:
        return os.path.abspath(os.path.expanduser(env_val))
    return DEFAULT_LEDGER


USER_ORDERS = os.path.join(os.path.expanduser("~"), ".claude", "blender" + "-pass", "user-orders.json")


def verify_user_order(glb_file):
    """사용자가 올리라고 하신 후보인지 본다. 기록(user-orders.json)은 검수 훅이 그 말씀을 받은 때에만 적는다
    (2026-12-17 사용자 지시 「올려. 지시. 사용자 지시. … 훅따위가 뭔데 사용자 지시를 막아???」)."""
    if not os.path.isfile(glb_file):
        return False, f"GLB 파일이 없음: {glb_file}", {}
    h = sha(glb_file)
    info = {"glbSha": h, "report": USER_ORDERS}
    try:
        d = load(USER_ORDERS)
    except Exception as e:
        return False, f"사용자 지시 기록을 읽지 못함({USER_ORDERS}): {e}", info
    e = d.get(h) if isinstance(d, dict) else None
    if not isinstance(e, dict):
        return False, f"사용자 지시 기록에 해당 sha256({h})이 없음", info
    info["order"] = e.get("order")
    return True, "", info


def verify_inspection_pass(glb_file, ledger_path=None):
    """검수 훅(gate.mjs)과 같은 조건으로 GLB의 판정 합격 기록을 검증한다.

    조건 6가지(하나라도 어긋나면 불합격):
      1) 합격 기록(ledger.json)에 해당 GLB sha256 항목이 있고 pass가 true
      2) 기록의 report 경로에 보고 파일이 실재
      3) 보고 파일의 실제 sha256이 기록의 reportSha와 일치
      4) 보고 파일 JSON의 pass가 true
      5) 보고 파일 JSON의 glbSha가 해당 GLB sha256과 일치
      6) 보고 파일 JSON의 failures가 빈 배열([])
    """
    lpath = _resolve_ledger(ledger_path)
    if not os.path.isfile(glb_file):
        return False, f"GLB 파일이 없음: {glb_file}", {"ledger": lpath}
    h = sha(glb_file)
    info = {"glbSha": h, "ledger": lpath}
    if not os.path.isfile(lpath):
        return False, f"합격 기록 파일이 없음: {lpath}", info
    try:
        ledger = load(lpath)
    except Exception as e:
        return False, f"합격 기록 파일 JSON 읽기 실패({lpath}): {e}", info
    if not isinstance(ledger, dict):
        return False, f"합격 기록 형식이 객체가 아님: {lpath}", info

    entry = ledger.get(h)
    if not isinstance(entry, dict):
        return False, f"합격 기록에 해당 sha256({h})이 없음", info
    if entry.get("pass") is not True:
        return False, f"합격 기록의 pass가 true가 아님({entry.get('pass')!r})", info

    report_path = entry.get("report")
    if not isinstance(report_path, str) or not report_path or not os.path.isfile(report_path):
        return False, f"판정 보고 파일이 없음: {report_path!r}", info
    info["report"] = report_path

    report_sha = entry.get("reportSha")
    actual_report_sha = sha(report_path)
    info["reportSha"] = report_sha
    info["actualReportSha"] = actual_report_sha
    if not isinstance(report_sha, str) or not report_sha or actual_report_sha != report_sha:
        return (
            False,
            f"판정 보고 파일 sha256 불일치(기록={report_sha}, 실제={actual_report_sha})",
            info,
        )

    try:
        rp = load(report_path)
    except Exception as e:
        return False, f"판정 보고 파일 JSON 읽기 실패({report_path}): {e}", info
    if not isinstance(rp, dict):
        return False, f"판정 보고 파일 형식이 객체가 아님: {report_path}", info
    if rp.get("pass") is not True:
        return False, f"판정 보고의 pass가 true가 아님({rp.get('pass')!r})", info
    if rp.get("glbSha") != h:
        return (
            False,
            f"판정 보고의 glbSha 불일치(보고={rp.get('glbSha')}, 파일={h})",
            info,
        )
    failures = rp.get("failures")
    if not isinstance(failures, list) or len(failures) != 0:
        return False, f"판정 보고의 failures가 빈 배열이 아님({failures!r})", info

    info["entry"] = entry
    return True, "OK", info


def _set_root(root_path):
    global ROOT, TRIALS, MANIFEST, BUILDINGS, MASTER_MODELS
    ROOT = os.path.abspath(root_path)
    TRIALS = os.path.join(ROOT, "out/model_trials")
    MANIFEST = os.path.join(ROOT, "viewer/assets/models/manifest.json")
    BUILDINGS = os.path.join(ROOT, "viewer/data/buildings.json")
    MASTER_MODELS = os.path.join(ROOT, "blender/master_models.json")


def _load_master_models_map():
    if not os.path.isfile(MASTER_MODELS):
        return {}
    try:
        return load(MASTER_MODELS).get("models") or {}
    except Exception:
        return {}


def _is_draco_glb(path):
    with open(path, "rb") as f:
        hdr = f.read(20)
        if len(hdr) < 20 or hdr[:4] != b"glTF":
            return False
        c0_len, c0_type = struct.unpack_from("<II", hdr, 12)
        if c0_type != 0x4E4F534A:
            return False
        gltf = json.loads(f.read(c0_len).decode("utf-8"))
    return "KHR_draco_mesh_compression" in (gltf.get("extensionsUsed") or [])


def _decompress_draco_to_raw(src_glb, dst_glb, node_modules_dir):
    js = (
        'const { NodeIO } = require("@gltf-transform/core");'
        'const { ALL_EXTENSIONS, KHRDracoMeshCompression } = require("@gltf-transform/extensions");'
        'const draco3d = require("draco3dgltf");'
        '(async () => {'
        '  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'
        '    "draco3d.decoder": await draco3d.createDecoderModule(),'
        '  });'
        '  const doc = await io.read(process.argv[1]);'
        '  for (const ext of doc.getRoot().listExtensionsUsed()) {'
        '    if (ext.extensionName === "KHR_draco_mesh_compression") ext.dispose();'
        '  }'
        '  await io.write(process.argv[2], doc);'
        '})().catch((e) => { console.error(e); process.exit(1); });'
    )
    env = os.environ.copy()
    env["NODE_PATH"] = node_modules_dir
    src_abs = os.path.abspath(src_glb)
    src_dir = os.path.dirname(src_abs)
    # 후보 GLB가 viewer/assets/models/ 밖에 있을 때도 외부 텍스처("../textures/*")를 읽을 수 있게 임시 스테이징을 구성한다.
    with tempfile.TemporaryDirectory(prefix="draco_dec_") as td:
        models_dir = os.path.join(td, "models")
        tex_dir = os.path.join(td, "textures")
        os.makedirs(models_dir, exist_ok=True)
        os.makedirs(tex_dir, exist_ok=True)
        staged_in = os.path.join(models_dir, os.path.basename(src_abs))
        os.symlink(src_abs, staged_in)
        tex_sources = [
            os.path.join(DEFAULT_ROOT, "viewer", "assets", "textures"),
            os.path.join(ROOT, "viewer", "assets", "textures"),
            os.path.normpath(os.path.join(src_dir, "..", "textures")),
            os.path.join(src_dir, "textures"),
        ]
        seen_dirs = set()
        for tsrc in tex_sources:
            tsrc_abs = os.path.abspath(tsrc)
            if tsrc_abs in seen_dirs or not os.path.isdir(tsrc_abs):
                continue
            seen_dirs.add(tsrc_abs)
            for fname in os.listdir(tsrc_abs):
                if fname.startswith("."):
                    continue
                fp = os.path.join(tsrc_abs, fname)
                if os.path.isfile(fp):
                    link_dst = os.path.join(tex_dir, fname)
                    if os.path.lexists(link_dst):
                        os.unlink(link_dst)
                    os.symlink(fp, link_dst)
        subprocess.run(["node", "-e", js, staged_in, os.path.abspath(dst_glb)], env=env, check=True)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def glb_path(entry):
    return os.path.normpath(os.path.join(ROOT, "viewer", entry["url"].split("?")[0]))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump_compact(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def write_manifest(doc):
    # 모델 목록은 들여쓰기 2칸과 끝 줄바꿈으로 쓴다(2026-12-11 원래 파일의 쓰기 모양과 같음을 확인).
    with open(MANIFEST, "w", encoding="utf-8") as f:
        f.write(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")


def cmd_begin(args):
    if os.path.isdir(TRIALS) and not args.force:
        for name in sorted(os.listdir(TRIALS)):
            sp = os.path.join(TRIALS, name, "state.json")
            if os.path.exists(sp) and load(sp).get("status") == "시도 중":
                raise SystemExit(f"「시도 중」인 시도가 있습니다: {name} — 먼저 accept 나 rollback 으로 닫습니다(되돌리기는 파일을 통째로 되돌리므로 시도는 한 번에 1개만 엽니다).")
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    tdir = os.path.join(TRIALS, f"{args.ids[0]}_{stamp}")
    os.makedirs(os.path.join(tdir, "files"), exist_ok=True)
    models = load(MANIFEST)["models"]
    buildings = {b["id"]: b for b in load(BUILDINGS)}
    master_models = _load_master_models_map()
    state = {"ids": args.ids, "note": args.note, "began": stamp, "status": "시도 중", "items": {}, "files": {}}
    for bid in args.ids:
        item = {"manifest": models.get(bid), "building": buildings.get(bid), "glb": None, "blend": None}
        glb_stem = None
        if item["manifest"]:
            gp = glb_path(item["manifest"])
            if os.path.exists(gp):
                rel = os.path.relpath(gp, ROOT)
                item["glb"] = rel
                state["files"].setdefault(rel, None)
                glb_stem = os.path.splitext(os.path.basename(gp))[0]
        elif bid in master_models:
            rel_glb = master_models[bid].get("glb")
            if rel_glb and os.path.exists(os.path.join(ROOT, rel_glb)):
                item["glb"] = rel_glb
                state["files"].setdefault(rel_glb, None)
                glb_stem = bid
        # 블렌더 원본 파일(.blend) 저장 대상 판별: master_models.json 등록 항목(id 또는 공용 GLB stem) 또는 blender/<id>.blend 실존 파일
        blend_rel = None
        for cand_id in (bid, glb_stem):
            if cand_id and cand_id in master_models:
                blend_rel = master_models[cand_id].get("blend")
                break
        if not blend_rel:
            direct_rel = f"blender/{bid}.blend"
            if os.path.exists(os.path.join(ROOT, direct_rel)):
                blend_rel = direct_rel
        if blend_rel:
            item["blend"] = blend_rel
            state["files"].setdefault(blend_rel, None)
        state["items"][bid] = item
    for rel in list(args.script or []) + SHARED:
        state["files"].setdefault(rel, None)
    for rel in list(state["files"]):
        src = os.path.join(ROOT, rel)
        if os.path.exists(src):
            dst = os.path.join(tdir, "files", rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            state["files"][rel] = sha(src)
        else:
            state["files"][rel] = "없었음"
    # 시작할 때 이미 있던 검사 실패를 적어 둔다 — 닫을 때 이 시도의 실패로 세지 않는다.
    if ROOT == DEFAULT_ROOT:
        if SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, SCRIPTS_DIR)
        import check_after_change as _chk0
        _old = [os.path.join(ROOT, v["glb"]) for v in state["items"].values() if v.get("glb")]
        state["checkBefore"] = sorted(_chk0.failure_items(_chk0.run(_old)))
    with open(os.path.join(tdir, "state.json"), "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    print(json.dumps({"trial": os.path.relpath(tdir, ROOT), "savedFiles": len(state["files"]),
                      "newIds": [i for i, v in state["items"].items() if v["manifest"] is None]}, ensure_ascii=False))


def cmd_rollback(args):
    tdir = os.path.join(ROOT, args.trial) if not os.path.isabs(args.trial) else args.trial
    state = load(os.path.join(tdir, "state.json"))
    mdoc = load(MANIFEST)
    buildings = load(BUILDINGS)
    by_id = {b["id"]: i for i, b in enumerate(buildings)}
    removed_glb = []
    for bid, item in state["items"].items():
        now_entry = mdoc["models"].get(bid)
        if item["manifest"] is None:
            # 시도 전에 없던 모델: 항목과 새로 생긴 .glb 를 지운다
            if now_entry:
                gp = glb_path(now_entry)
                others = [k for k, v in mdoc["models"].items() if k != bid and glb_path(v) == gp]
                if os.path.exists(gp) and not others:
                    os.remove(gp)
                    removed_glb.append(os.path.relpath(gp, ROOT))
                del mdoc["models"][bid]
        else:
            mdoc["models"][bid] = item["manifest"]
        if item["building"] is None:
            if bid in by_id:
                buildings[by_id[bid]] = None
        elif bid in by_id:
            buildings[by_id[bid]] = item["building"]
        else:
            buildings.append(item["building"])
    buildings = [b for b in buildings if b is not None]
    write_manifest(mdoc)
    dump_compact(buildings, BUILDINGS)
    result = {}
    for rel, digest in state["files"].items():
        dst = os.path.join(ROOT, rel)
        if digest == "없었음":
            if os.path.exists(dst) and rel not in SHARED:
                os.remove(dst)
            result[rel] = "시도 전에 없던 파일 — 지움"
            continue
        shutil.copy2(os.path.join(tdir, "files", rel), dst)
        result[rel] = "원래와 같음" if sha(dst) == digest else "다름"
    state["status"] = "되돌림"
    state["rolledBack"] = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    with open(os.path.join(tdir, "state.json"), "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    print(json.dumps({"rollback": "OK" if all(v != "다름" for v in result.values()) else "FAIL",
                      "files": result, "removedNewGlb": removed_glb}, ensure_ascii=False, indent=1))
    print("되돌린 뒤 할 일: python3 scripts/build_version_manifest.py (판 올림) 또는 --check-only")
    _archive_rounds()


def cmd_install(args):
    tdir = os.path.join(ROOT, args.trial) if not os.path.isabs(args.trial) else args.trial
    sp = os.path.join(tdir, "state.json")
    if not os.path.isfile(sp):
        raise SystemExit(f"시도 상태 파일이 없습니다: {sp}")
    state = load(sp)
    if state.get("status") != "시도 중":
        raise SystemExit(f"「시도 중」인 시도에만 install 할 수 있습니다(현재 상태: {state.get('status')}).")

    raw_specs = [spec for grp in (args.candidate or []) for spec in grp]
    if not raw_specs:
        raise SystemExit("--candidate <id>=<후보 GLB> 를 하나 이상 지정하십시오.")

    ledger_path = _resolve_ledger(getattr(args, "ledger", None))
    mdoc = load(MANIFEST)
    models = mdoc.get("models") or {}
    master_doc = load(MASTER_MODELS) if os.path.isfile(MASTER_MODELS) else None
    master_models = (master_doc.get("models") or {}) if isinstance(master_doc, dict) else {}
    viewer_real = os.path.realpath(os.path.join(ROOT, "viewer"))
    trial_items = state.get("items") or {}

    plan = []
    seen_ids = set()
    seen_dsts = {}
    failures = []

    for spec in raw_specs:
        if "=" not in spec:
            failures.append({"spec": spec, "reason": "형식 오류: <id>=<후보 GLB> 이어야 합니다."})
            continue
        bid, raw_cand = spec.split("=", 1)
        bid = bid.strip()
        raw_cand = raw_cand.strip()
        if not bid or not raw_cand:
            failures.append({"spec": spec, "reason": "모델 id 또는 후보 GLB 경로가 비어 있습니다."})
            continue
        if bid in seen_ids:
            failures.append({"id": bid, "reason": "같은 모델 id가 중복 지정되었습니다."})
            continue
        seen_ids.add(bid)

        if bid not in trial_items:
            failures.append({"id": bid, "reason": "시도(begin)에 포함되지 않은 모델 id입니다."})
            continue

        if os.path.isabs(raw_cand):
            cand_abs = os.path.abspath(raw_cand)
        else:
            cand_in_root = os.path.join(ROOT, raw_cand)
            cand_abs = os.path.abspath(cand_in_root if os.path.exists(cand_in_root) else raw_cand)

        if not os.path.isfile(cand_abs):
            failures.append({"id": bid, "candidate": cand_abs, "reason": "후보 GLB 파일이 없습니다."})
            continue

        cand_real = os.path.realpath(cand_abs)
        if cand_real == viewer_real or cand_real.startswith(viewer_real + os.sep):
            failures.append({"id": bid, "candidate": cand_abs, "reason": "후보 GLB는 viewer 폴더 밖에 두어야 합니다."})
            continue

        if bid in models:
            dst_glb = glb_path(models[bid])
        elif bid in master_models and master_models[bid].get("glb"):
            dst_glb = os.path.normpath(os.path.join(ROOT, master_models[bid]["glb"]))
        else:
            failures.append({"id": bid, "reason": "manifest.json 에 없는 모델 id입니다."})
            continue

        if getattr(args, "user_order", False):
            ok, reason, info = verify_user_order(cand_abs)
        else:
            ok, reason, info = verify_inspection_pass(cand_abs, ledger_path)
        if not ok:
            failures.append({"id": bid, "candidate": cand_abs, "reason": reason, **info})
            continue

        cand_sha = info["glbSha"]
        if dst_glb in seen_dsts and seen_dsts[dst_glb] != cand_sha:
            failures.append(
                {
                    "id": bid,
                    "dst": dst_glb,
                    "reason": "같은 뷰어 GLB 경로에 서로 다른 후보가 지정되었습니다.",
                }
            )
            continue
        seen_dsts[dst_glb] = cand_sha

        plan.append(
            {
                "id": bid,
                "candidate": cand_abs,
                "dst": dst_glb,
                "dstRel": os.path.relpath(dst_glb, ROOT).replace(os.sep, "/"),
                "sha256": cand_sha,
                "report": info["report"],
            }
        )

    if failures:
        raise SystemExit(
            "합격 확인 실패로 설치를 중단했습니다(뷰어 파일과 master_models.json 무변경): "
            + json.dumps({"ledger": ledger_path, "failures": failures}, ensure_ascii=False)
        )

    now_iso = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    installed_summary = []
    master_changed = False

    for item in plan:
        dst_glb = item["dst"]
        os.makedirs(os.path.dirname(dst_glb), exist_ok=True)
        fd, tmp_dst = tempfile.mkstemp(prefix=".install_", suffix=".glb", dir=os.path.dirname(dst_glb))
        os.close(fd)
        try:
            shutil.copyfile(item["candidate"], tmp_dst)
            os.replace(tmp_dst, dst_glb)
        except Exception:
            if os.path.exists(tmp_dst):
                os.remove(tmp_dst)
            raise

        copied_sha = sha(dst_glb)
        if copied_sha != item["sha256"]:
            raise SystemExit(f"복사 후 sha256 불일치({item['id']}): {copied_sha} != {item['sha256']}")

        updated_master_keys = []
        if isinstance(master_doc, dict) and isinstance(master_models, dict):
            dst_rel = item["dstRel"]
            for mkey, mval in master_models.items():
                if not isinstance(mval, dict):
                    continue
                mglb = str(mval.get("glb") or "").replace("\\", "/")
                if mkey == item["id"] or mglb == dst_rel:
                    mval["glbSha256"] = copied_sha
                    mval["lastInstalledAt"] = now_iso
                    updated_master_keys.append(mkey)
                    master_changed = True

        state.setdefault("installed", {})[item["id"]] = {
            "candidate": item["candidate"],
            "dst": item["dstRel"],
            "sha256": copied_sha,
            "report": item["report"],
            "installedAt": now_iso,
            "masterUpdated": updated_master_keys,
        }
        installed_summary.append(
            {
                "id": item["id"],
                "candidate": item["candidate"],
                "dst": item["dstRel"],
                "sha256": copied_sha,
                "report": item["report"],
                "masterUpdated": updated_master_keys,
            }
        )

    # 뷰어는 manifest 의 version 을 GLB 주소 뒤 ?v= 로 붙여 받으므로, version 이 그대로면 브라우저가
    # 앞 GLB 를 다시 써서 넣은 모델이 화면에 나오지 않는다(2026-12-17 사용자 말씀 「도대체 뭘 하는데 뷰어에 안들어가?」).
    stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    man_changed = False
    for item in plan:
        if item["id"] in mdoc.get("models", {}) and isinstance(mdoc["models"][item["id"]], dict):
            mdoc["models"][item["id"]]["version"] = f"{stamp}-{item['sha256'][:8]}"
            man_changed = True
    if man_changed:
        write_manifest(mdoc)

    if master_changed and master_doc is not None:
        tmp_master = MASTER_MODELS + ".tmp"
        with open(tmp_master, "w", encoding="utf-8") as f:
            f.write(json.dumps(master_doc, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp_master, MASTER_MODELS)

    with open(sp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

    print(
        json.dumps(
            {
                "install": "OK",
                "trial": os.path.relpath(tdir, ROOT),
                "ledger": ledger_path,
                "installed": installed_summary,
                "masterModelsUpdated": master_changed,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_accept(args):
    tdir = os.path.join(ROOT, args.trial) if not os.path.isabs(args.trial) else args.trial
    p = os.path.join(tdir, "state.json")
    state = load(p)
    ledger_path = _resolve_ledger(getattr(args, "ledger", None))
    # 1) 합격으로 닫기 전에 원시 GLB 상태에서 고친 직후 검사(scripts/check_after_change.py)를 먼저 돌린다.
    if SCRIPTS_DIR not in sys.path:
        sys.path.insert(0, SCRIPTS_DIR)
    import check_after_change as _chk
    import optimize_non_context_glbs as _opt

    # 검사 대상 모델: 시작 때 저장한 모델 가운데 바뀐 것 + 시도 중 새로 생겼거나 경로가 바뀐 id의 모델
    _files = state.get("files") or {}
    _glbs = []
    for g, saved in _files.items():
        if not str(g).endswith(".glb"):
            continue
        cur = os.path.join(ROOT, g)
        if os.path.exists(cur) and (saved == "없었음" or sha(cur) != saved):
            _glbs.append(g)
    _models = load(MANIFEST)["models"]
    for bid, item in (state.get("items") or {}).items():
        if bid not in _models:
            continue
        gp = glb_path(_models[bid])
        if not os.path.exists(gp):
            continue
        rel = os.path.relpath(gp, ROOT)
        if rel in _glbs:
            continue
        if (
            item.get("manifest") is None
            or item.get("glb") != rel
            or rel not in _files
            or _files.get(rel) == "없었음"
            or sha(gp) != _files.get(rel)
        ):
            _glbs.append(rel)

    # 바뀐/새로 추가된 뷰어 GLB는 검수 훅과 같은 조건으로 합격 기록을 통과해야 닫을 수 있다.
    _passed_glbs = {}
    _unpassed_glbs = []
    for g in _glbs:
        cur = os.path.join(ROOT, g)
        ok, reason, info = verify_inspection_pass(cur, ledger_path)
        if not ok:
            ok_u, _r, _i = verify_user_order(cur)
            if ok_u:
                ok, reason, info = True, "", _i
        if ok:
            _passed_glbs[g] = {"sha256": info["glbSha"], "report": info["report"]}
        else:
            _unpassed_glbs.append({"glb": g, "reason": reason, **info})
    if _unpassed_glbs:
        raise SystemExit(
            "합격 기록이 없는 바뀐 GLB가 있어 합격으로 닫지 않음: "
            + json.dumps({"ledger": ledger_path, "unpassedGlbs": _unpassed_glbs}, ensure_ascii=False)
        )

    _coplanar_glbs = [os.path.join(ROOT, g) if ROOT != DEFAULT_ROOT else g for g in _glbs]
    _chk_kwargs = {}
    if ROOT != DEFAULT_ROOT:
        _chk_kwargs = {
            "terrain_file": os.path.join(ROOT, "viewer/data/terrain_periods.json"),
            "buildings_file": BUILDINGS,
            "manifest_file": MANIFEST,
            "presets_file": os.path.join(ROOT, "viewer/data/photo_presets.json"),
            "plinth_baselines_file": os.path.join(ROOT, "viewer/data/glb_plinth_baselines.json"),
            "terrain_sources_file": os.path.join(ROOT, "viewer/data/terrain_sources_used.json"),
            "landmarks_file": os.path.join(ROOT, "viewer/data/landmarks_3d.json"),
            "master_models_file": MASTER_MODELS,
            "master_root": ROOT,
        }
    _res = _chk.run(_coplanar_glbs, **_chk_kwargs)

    _res["checkedGlbs"] = _glbs
    if not _res["ok"]:
        # 시도 전부터 있던 실패로는 막지 않고, 이 시도로 새로 생긴 실패만 본다(블렌더_지시문_합격기준.md 5-4).
        # 사용자가 올리라고 하신 모델의 면 겹침은 막지 않고 적어 둔다.
        _now = _chk.failure_items(_res)
        if state.get("checkBefore") is not None:
            _before = set(state["checkBefore"])
        else:
            _old = [os.path.join(tdir, "files", g) for g in _glbs if os.path.exists(os.path.join(tdir, "files", g))]
            _before = {i for i in _chk.failure_items(_chk.run(_old, **_chk_kwargs)) if i.startswith("면 겹침")}
        _new = sorted(_chk.new_failures(_now, _before))
        _existing = len(_now) - len(_new)
        _ordered = [g for g in _glbs if verify_user_order(os.path.join(ROOT, g))[0]]
        if _ordered:
            state["userOrderNotes"] = [i for i in _new if i.startswith("면 겹침")]
            _new = [i for i in _new if not i.startswith("면 겹침")]
        if _new:
            raise SystemExit("이 시도로 새로 생긴 실패가 있어 합격으로 닫지 않음: " + json.dumps(_new, ensure_ascii=False))
        state["existingFailures"] = _existing

    # 2) 판정 합격 기록을 통과한 뷰어 GLB는 바이트가 바뀌면 훅이 빼므로 optimize_non_context_glbs.py를 다시 돌리지 않는다.
    _, _ctx_set = _opt.identify_targets(Path(ROOT))
    _skipped_passed = [g for g in _glbs if g in _passed_glbs]
    _opt_targets = [
        g
        for g in _glbs
        if g not in _passed_glbs
        and os.path.basename(g) not in _ctx_set
        and not os.path.basename(g).startswith("context_pack_")
        and os.path.basename(g) not in _opt.SKIP_DRACO_FILES
    ]
    _opt_report_rel = None
    if _opt_targets:
        _opt_report_path = os.path.join(tdir, "glb_optimize_report.json")
        subprocess.run(
            [
                sys.executable,
                os.path.join(SCRIPTS_DIR, "optimize_non_context_glbs.py"),
                "--root",
                ROOT,
                "--files",
                *_opt_targets,
                "--report-out",
                _opt_report_path,
            ],
            check=True,
        )
        _opt_report_rel = os.path.relpath(_opt_report_path, ROOT)

    state["status"] = "합격 — 새 모델을 씀"
    state["accepted"] = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    state["checkedGlbs"] = _glbs
    state["passedGlbs"] = _passed_glbs
    state["optimizedGlbs"] = _opt_targets
    state["skippedOptimizePassedGlbs"] = _skipped_passed
    if _opt_report_rel:
        state["optimizeReport"] = _opt_report_rel
    with open(p, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    print(
        json.dumps(
            {
                "accept": os.path.relpath(tdir, ROOT),
                "ledger": ledger_path,
                "checkedGlbs": _glbs,
                "passedGlbs": list(_passed_glbs.keys()),
                "optimizedGlbs": _opt_targets,
                "skippedOptimizePassedGlbs": _skipped_passed,
            },
            ensure_ascii=False,
        )
    )
    _archive_rounds()


def _archive_rounds():
    if SCRIPTS_DIR not in sys.path:
        sys.path.insert(0, SCRIPTS_DIR)
    import archive_rounds
    archive_rounds.archive(ROOT)


def cmd_list(_args):
    if not os.path.isdir(TRIALS):
        print("시도 기록 없음")
        return
    for name in sorted(os.listdir(TRIALS)):
        p = os.path.join(TRIALS, name, "state.json")
        if os.path.exists(p):
            s = load(p)
            print(name, "|", s["status"], "|", ",".join(s["ids"]), "|", s.get("note") or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=DEFAULT_ROOT, help="작업 폴더 루트 경로(기본: 현재 저장소 루트)")
    ap.add_argument("--ledger", default=None, help="합격 기록 파일 경로(기본: 환경 변수 INSPECTION_LEDGER 또는 ~/.claude/blender-pass/ledger.json)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("begin"); b.add_argument("ids", nargs="+"); b.add_argument("--script", action="append"); b.add_argument("--note", default=""); b.add_argument("--force", action="store_true"); b.set_defaults(fn=cmd_begin)
    inst = sub.add_parser("install"); inst.add_argument("trial"); inst.add_argument("--candidate", action="append", nargs="+", required=True, help="<id>=<후보 GLB> (여러 개 지정 가능)"); inst.add_argument("--ledger", default=argparse.SUPPRESS, help="합격 기록 파일 경로"); inst.add_argument("--user-order", action="store_true", help="사용자가 올리라고 하신 후보를 판정 없이 올림(검수 훅이 적은 사용자 지시 기록으로 확인)"); inst.set_defaults(fn=cmd_install)
    r = sub.add_parser("rollback"); r.add_argument("trial"); r.set_defaults(fn=cmd_rollback)
    a = sub.add_parser("accept"); a.add_argument("trial"); a.add_argument("--ledger", default=argparse.SUPPRESS, help="합격 기록 파일 경로"); a.set_defaults(fn=cmd_accept)
    l = sub.add_parser("list"); l.set_defaults(fn=cmd_list)
    args = ap.parse_args()
    _set_root(args.root)
    args.fn(args)


if __name__ == "__main__":
    main()
