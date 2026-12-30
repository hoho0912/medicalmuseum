#!/usr/bin/env python3
"""배경지도 17종 및 바깥 지형도(outer:<바깥 바탕 이름>)의 기준 건물(앵커) 검수 시트 생성 및 판정 기록 도구.

사용법:
  python3 scripts/map_anchor_check.py sheet <지도키|outer:바깥바탕> [--map-file <경로>] [--out-dir <폴더>]
  python3 scripts/map_anchor_check.py set <지도키|outer:바깥바탕> <앵커키> <u> <v> --on 원도|"바깥 지형도" [--note "..."]
  python3 scripts/map_anchor_check.py absent <지도키|outer:바깥바탕> <앵커키> --kind "시대에 없음"|"그려지지 않음" [--reason "..."]
  python3 scripts/map_anchor_check.py show [<지도키|outer:바깥바탕>]
  python3 scripts/map_anchor_check.py points <맞춤점.csv> --new      맞춤점 목록을 새로 만든다(앵커 줄이 먼저 들어 있음)
  python3 scripts/map_anchor_check.py points <맞춤점.csv> [--final]  맞춤을 계산하기 전에 목록을 검사하고, 통과하면 QGIS용 .points 파일을 쓴다
"""

import argparse
import csv
import json
import math
import os
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import map_standards as ms

DEFAULT_RECORDS_FILE = os.path.join(BASE_DIR, "viewer", "data", "map_anchor_checks.json")
DEFAULT_OUT_ROOT = os.path.join(BASE_DIR, "out", "anchor_checks")
DEFAULT_VECTORS_FILE = os.path.join(BASE_DIR, "viewer", "data", "vectors.json")
DEFAULT_APP_JS = os.path.join(BASE_DIR, "viewer", "js", "app.js")

OVERVIEW_W = 1600
OVERVIEW_H = 880
CROP_RADIUS_M = 120.0

ROAD_VECTOR_KEY_MAP = {
    "modern": "roads",
    "era0": "roadsEra0",
    "era1": "roadsEra1",
    "era2": "roadsEra2",
    "era3": "roadsEra3",
    "era6": "roadsEra6",
    "ortho1996": "roadsOrtho1996",
    "map1908cg": "roads1908cg",
    "map1913": "roads1913",
    "map1922": "roads1922",
    "map1936": "roads1936",
    "map1946": "roads1946",
    "map1951": "roads1951",
    "map1968": "roads1968",
    "map1970": "roads1970",
    "ortho1989": "roadsOrtho1989",
    "ortho2020": "roadsOrtho2020",
}

FONT_CANDIDATES = (
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
)


def _load_font(size):
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _target_info(target_key):
    """지도 키 또는 outer:<바깥 바탕 이름>의 메타정보(era, title, default_map_path, default_out_dir, road_key, is_outer)를 돌려준다."""
    outer_name = ms.parse_outer_backdrop_key(target_key)
    if outer_name is not None:
        if outer_name not in ms.OUTER_BACKDROP_FILES:
            raise SystemExit(
                f"알 수 없는 바깥 바탕 이름: {outer_name} (허용: {', '.join(ms.OUTER_BACKDROP_FILES.keys())})"
            )
        rel = ms.OUTER_BACKDROP_FILES[outer_name]
        map_path = rel if os.path.isabs(rel) else os.path.join(BASE_DIR, rel)
        era = ms.outer_backdrop_era(outer_name)
        road_key = None
        for k in ms.ORDERED_MAP_LAYERS:
            std = ms.MAP_LAYER_STANDARDS[k]
            if std.get("outerBackdrop") == outer_name:
                road_key = std.get("roadKey")
                break
        return {
            "key": target_key,
            "isOuter": True,
            "outerName": outer_name,
            "era": era,
            "titleKo": f"바깥 지형도 ({outer_name})",
            "defaultMapPath": map_path,
            "defaultOutDir": os.path.join(DEFAULT_OUT_ROOT, f"outer_{outer_name}"),
            "defaultRoadKey": road_key or "era0",
        }
    if target_key not in ms.MAP_LAYER_STANDARDS:
        raise SystemExit(f"알 수 없는 지도 키: {target_key}")
    std = ms.MAP_LAYER_STANDARDS[target_key]
    return {
        "key": target_key,
        "isOuter": False,
        "outerName": None,
        "era": int(std["assignedEra"]),
        "titleKo": std["titleKo"],
        "defaultMapPath": os.path.join(BASE_DIR, "viewer", "assets", "maps", std["fileName"]),
        "defaultOutDir": os.path.join(DEFAULT_OUT_ROOT, target_key),
        "defaultRoadKey": std.get("roadKey"),
    }


def _resolve_map_path(info, map_file=None):
    if map_file:
        return os.path.abspath(map_file)
    return info["defaultMapPath"]


def _resolve_out_dir(info, out_dir=None):
    if out_dir:
        return os.path.abspath(out_dir)
    return info["defaultOutDir"]


def _to_repo_rel(path):
    abs_p = os.path.abspath(path)
    try:
        rel = os.path.relpath(abs_p, BASE_DIR)
        if not rel.startswith(".."):
            return rel.replace(os.sep, "/")
    except ValueError:
        pass
    return abs_p


def _draw_text_halo(draw, pos, text, font, fill=(255, 255, 255, 255), halo=(0, 0, 0, 220)):
    x, y = pos
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            draw.text((x + dx, y + dy), text, font=font, fill=halo)
    draw.text((x, y), text, font=font, fill=fill)


def _draw_open_crosshair(draw, x, y, arm=22, gap=6, color=(235, 30, 30, 230), width=2):
    draw.line([(x - arm, y), (x - gap, y)], fill=color, width=width)
    draw.line([(x + gap, y), (x + arm, y)], fill=color, width=width)
    draw.line([(x, y - arm), (x, y - gap)], fill=color, width=width)
    draw.line([(x, y + gap), (x, y + arm)], fill=color, width=width)


def _draw_anchor_crop(img, info, anchor, out_path):
    w, h = img.size
    ppm_x = w / ms.CANVAS_W_M
    ppm_y = h / ms.CANVAS_D_M
    u0, v0 = ms.world_to_tex_px(anchor["center"][0], anchor["center"][1], w, h)

    rx = int(round(CROP_RADIUS_M * ppm_x))
    ry = int(round(CROP_RADIUS_M * ppm_y))
    u_min = max(0, int(round(u0)) - rx)
    u_max = min(w, int(round(u0)) + rx)
    v_min = max(0, int(round(v0)) - ry)
    v_max = min(h, int(round(v0)) + ry)

    crop = img.crop((u_min, v_min, u_max, v_max)).convert("RGBA")
    cw, ch = crop.size

    pad_l, pad_r, pad_t, pad_b = 58, 26, 44, 34
    canvas = Image.new("RGBA", (cw + pad_l + pad_r, ch + pad_t + pad_b), (245, 245, 242, 255))
    canvas.paste(crop, (pad_l, pad_t))

    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    draw = ImageDraw.Draw(canvas)
    font_sm = _load_font(12)
    font_hd = _load_font(14)

    step = 40 if ppm_x >= 3.0 else 20
    minor = step // 2

    u_start = ((u_min + minor - 1) // minor) * minor
    for u in range(u_start, u_max + 1, minor):
        cx = pad_l + (u - u_min)
        is_major = (u % step == 0)
        if is_major:
            odraw.line([(cx, pad_t), (cx, pad_t + ch)], fill=(0, 120, 215, 70), width=1)
            draw.line([(cx, pad_t - 6), (cx, pad_t)], fill=(40, 40, 40, 255), width=1)
            draw.line([(cx, pad_t + ch), (cx, pad_t + ch + 6)], fill=(40, 40, 40, 255), width=1)
            draw.text((cx - 14, pad_t + ch + 8), str(u), font=font_sm, fill=(30, 30, 30, 255))
        else:
            draw.line([(cx, pad_t + ch), (cx, pad_t + ch + 3)], fill=(120, 120, 120, 255), width=1)

    v_start = ((v_min + minor - 1) // minor) * minor
    for v in range(v_start, v_max + 1, minor):
        cy = pad_t + (v - v_min)
        is_major = (v % step == 0)
        if is_major:
            odraw.line([(pad_l, cy), (pad_l + cw, cy)], fill=(0, 120, 215, 70), width=1)
            draw.line([(pad_l - 6, cy), (pad_l, cy)], fill=(40, 40, 40, 255), width=1)
            draw.line([(pad_l + cw, cy), (pad_l + cw + 6, cy)], fill=(40, 40, 40, 255), width=1)
            draw.text((6, cy - 7), str(v), font=font_sm, fill=(30, 30, 30, 255))
        else:
            draw.line([(pad_l - 3, cy), (pad_l, cy)], fill=(120, 120, 120, 255), width=1)

    plan = anchor.get("plan") or []
    if len(plan) >= 3:
        poly = []
        for pt in plan:
            pu, pv = ms.world_to_tex_px(pt[0], pt[1], w, h)
            poly.append((pad_l + (pu - u_min), pad_t + (pv - v_min)))
        poly.append(poly[0])
        odraw.line(poly, fill=(235, 30, 30, 130), width=1)

    ex = pad_l + (u0 - u_min)
    ey = pad_t + (v0 - v_min)
    _draw_open_crosshair(odraw, ex, ey, arm=24, gap=6, color=(235, 25, 25, 230), width=2)

    canvas = Image.alpha_composite(canvas, overlay)
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([(pad_l, pad_t), (pad_l + cw - 1, pad_t + ch - 1)], outline=(50, 50, 50, 255), width=1)

    era = info["era"]
    active = era in anchor["eras"]
    status_tag = f"{era}기 앵커" if active else f"{era}기 미존재"
    header = (
        f"{info['key']} | {anchor['key']} ({anchor['nameKo']}) | {status_tag} | "
        f"예상 texPx=({u0:.1f}, {v0:.1f}) | 1:1 ({ppm_x:.1f} px/m, 격자 {step}px)"
    )
    draw.text((10, 12), header, font=font_hd, fill=(20, 20, 20, 255))

    canvas.convert("RGB").save(out_path, format="PNG")
    return {
        "cropFile": _to_repo_rel(out_path),
        "expectedTexPx": [round(u0, 2), round(v0, 2)],
        "cropBoundsPx": [u_min, v_min, u_max, v_max],
        "activeInEra": active,
    }


def _draw_overview_overlay(img, info, anchors, out_path):
    era = info["era"]
    w, h = img.size

    ov = img.resize((OVERVIEW_W, OVERVIEW_H), Image.Resampling.LANCZOS).convert("RGBA")
    road_layer = Image.new("RGBA", (OVERVIEW_W, OVERVIEW_H), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(road_layer)

    tables = ms.parse_app_js_map_tables(DEFAULT_APP_JS)
    road_key_by_map = tables.get("ROAD_KEY_BY_MAP") or {}
    road_key = info["defaultRoadKey"] if info["isOuter"] else (road_key_by_map.get(info["key"]) or info["defaultRoadKey"])
    vec_key = ROAD_VECTOR_KEY_MAP.get(road_key)

    road_count = 0
    if vec_key and os.path.exists(DEFAULT_VECTORS_FILE):
        with open(DEFAULT_VECTORS_FILE, "r", encoding="utf-8") as f:
            vectors = json.load(f)
        roads = vectors.get(vec_key) or []
        road_count = len(roads)
        for rd in roads:
            pts = rd.get("pts") if isinstance(rd, dict) else None
            if not isinstance(pts, list) or len(pts) < 2:
                continue
            px_pts = [ms.world_to_tex_px(p[0], p[1], OVERVIEW_W, OVERVIEW_H) for p in pts]
            kind = str(rd.get("kind") or "")
            rw = 2 if kind in ("primary", "secondary", "trunk", "primary_link") else 1
            rdraw.line(px_pts, fill=(0, 175, 255, 175), width=rw)

    ov = Image.alpha_composite(ov, road_layer)

    mark_layer = Image.new("RGBA", (OVERVIEW_W, OVERVIEW_H), (0, 0, 0, 0))
    mdraw = ImageDraw.Draw(mark_layer)
    font_lbl = _load_font(15)
    font_hd = _load_font(16)

    for a in anchors:
        ax, ay = ms.world_to_tex_px(a["center"][0], a["center"][1], OVERVIEW_W, OVERVIEW_H)
        active = era in a["eras"]
        col = (240, 25, 25, 255) if active else (130, 130, 130, 230)
        halo = (255, 255, 255, 230)
        arm = 16
        mdraw.line([(ax - arm, ay), (ax + arm, ay)], fill=halo, width=5)
        mdraw.line([(ax, ay - arm), (ax, ay + arm)], fill=halo, width=5)
        mdraw.line([(ax - arm, ay), (ax + arm, ay)], fill=col, width=3)
        mdraw.line([(ax, ay - arm), (ax, ay + arm)], fill=col, width=3)

        lbl = f"{a['nameKo']} ({a['key']})" if active else f"{a['nameKo']} ({era}기 미존재)"
        lx = min(max(8, ax + 12), OVERVIEW_W - 240)
        ly = min(max(36, ay - 22), OVERVIEW_H - 26)
        _draw_text_halo(mdraw, (lx, ly), lbl, font_lbl, fill=col, halo=(255, 255, 255, 240))

    banner = f"{info['key']} ({info['titleKo']}) | {era}기 | 도로 {road_key}({vec_key}, {road_count}줄) | 원본 {w}x{h}"
    mdraw.rectangle([(0, 0), (OVERVIEW_W, 30)], fill=(18, 22, 28, 200))
    mdraw.text((10, 6), banner, font=font_hd, fill=(255, 255, 255, 255))

    ov = Image.alpha_composite(ov, mark_layer)
    ov.convert("RGB").save(out_path, format="PNG")
    return {
        "overlayImage": _to_repo_rel(out_path),
        "overlaySha256": ms.sha256_file(out_path),
        "roadKey": road_key,
        "vectorRoadKey": vec_key,
        "roadCount": road_count,
    }


def _load_anchors():
    """앵커 좌표는 3D 특징점 사전(landmarks_3d.json)의 점에서만 읽는다. 사전에 없는 점을 가리키면 멈춘다."""
    anchors = ms.load_map_anchors()
    bad = [a for a in anchors if a.get("missingLandmarkIds")]
    if bad:
        raise SystemExit(
            "3D 특징점 사전에 없는 앵커 점: "
            + "; ".join(f"{a['key']}={','.join(a['missingLandmarkIds'])}" for a in bad)
            + " — viewer/data/landmarks_3d.json에 점을 더한 뒤 다시 돌린다"
        )
    return anchors


def cmd_sheet(args):
    info = _target_info(args.map_key)
    map_path = _resolve_map_path(info, args.map_file)
    if not os.path.exists(map_path):
        raise SystemExit(f"지도/바깥 그림 파일 없음: {map_path}")

    out_dir = _resolve_out_dir(info, args.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    anchors = _load_anchors()
    img = Image.open(map_path).convert("RGB")
    w, h = img.size

    crops = {}
    for a in anchors:
        crop_p = os.path.join(out_dir, f"crop_{a['key']}.png")
        crops[a["key"]] = _draw_anchor_crop(img, info, a, crop_p)

    ov_p = os.path.join(out_dir, "overlay.png")
    ov_meta = _draw_overview_overlay(img, info, anchors, ov_p)

    meta = {
        "mapKey": info["key"],
        "isOuter": info["isOuter"],
        "mapFile": _to_repo_rel(map_path),
        "mapSha256": ms.sha256_file(map_path),
        "imageSizePx": [w, h],
        **ov_meta,
        "anchors": crops,
    }
    meta_p = os.path.join(out_dir, "sheet_meta.json")
    with open(meta_p, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(json.dumps(meta, ensure_ascii=False, indent=2))


def _load_records(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            doc = json.load(f)
        if isinstance(doc, dict) and isinstance(doc.get("layers"), dict):
            return doc
    return {"schemaVersion": 1, "layers": {}}


def _save_records_atomic(path, doc):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    layers = doc.get("layers") or {}
    ordered = {}
    for k in ms.ORDERED_MAP_LAYERS:
        if k in layers:
            ordered[k] = layers[k]
    for oname in ms.OUTER_BACKDROP_FILES:
        ok = ms.outer_backdrop_key(oname)
        if ok in layers:
            ordered[ok] = layers[ok]
    for k in sorted(layers.keys()):
        if k not in ordered:
            ordered[k] = layers[k]
    out_doc = {"schemaVersion": 1, "layers": ordered}
    fd, tmp_p = tempfile.mkstemp(prefix=".anchor_checks_", suffix=".tmp", dir=os.path.dirname(os.path.abspath(path)))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(out_doc, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp_p, path)
    except Exception:
        if os.path.exists(tmp_p):
            os.unlink(tmp_p)
        raise


def _prepare_layer_entry(doc, info, map_path, overlay_path):
    if not os.path.exists(map_path):
        raise SystemExit(f"지도/바깥 그림 파일 없음: {map_path}")
    if not os.path.exists(overlay_path):
        raise SystemExit(f"겹친 그림 없음(먼저 sheet 실행 필요): {overlay_path}")
    img_size = ms.read_jpeg_size(map_path)
    if img_size is None:
        with Image.open(map_path) as im:
            img_size = im.size
    map_sha = ms.sha256_file(map_path)
    ov_sha = ms.sha256_file(overlay_path)

    layers = doc.setdefault("layers", {})
    rec = layers.setdefault(info["key"], {})
    rec["mapFile"] = _to_repo_rel(map_path)
    rec["mapSha256"] = map_sha
    rec["imageSizePx"] = [int(img_size[0]), int(img_size[1])]
    rec["overlayImage"] = _to_repo_rel(overlay_path)
    rec["overlaySha256"] = ov_sha
    rec.setdefault("anchors", {})
    return rec, img_size


def cmd_set(args):
    info = _target_info(args.map_key)
    anchors = {a["key"]: a for a in _load_anchors()}
    if args.anchor_key not in anchors:
        raise SystemExit(f"알 수 없는 앵커 키: {args.anchor_key} (허용: {', '.join(anchors.keys())})")
    adef = anchors[args.anchor_key]

    on_val = args.on
    if info["isOuter"]:
        if on_val is None:
            on_val = "바깥 지형도"
        elif on_val != "바깥 지형도":
            raise SystemExit("outer:* 바깥 그림은 --on '바깥 지형도'만 허용됩니다.")
    elif on_val not in ms.ANCHOR_ON_VALUES:
        raise SystemExit("--on은 '원도' 또는 '바깥 지형도'여야 합니다.")

    map_path = _resolve_map_path(info, args.map_file)
    overlay_path = os.path.abspath(args.overlay_file) if args.overlay_file else os.path.join(_resolve_out_dir(info), "overlay.png")
    rec_path = os.path.abspath(args.records_file)

    doc = _load_records(rec_path)
    layer_rec, img_size = _prepare_layer_entry(doc, info, map_path, overlay_path)

    tex_px = [round(float(args.u), 2), round(float(args.v), 2)]
    calc = ms.compute_anchor_offset_m(tex_px, img_size, adef["center"])
    read_kind = args.read_kind

    if read_kind in ms.ANCHOR_REFERENCE_READ_KINDS:
        # 글자·선 위의 점은 판정에서 그려지지 않음으로 보고 거리는 참고로만 적는다(한도 판정·실패 제외)
        reason = (args.note or "").strip() or f"{read_kind} 기준 참고 읽기(건물·문 기호·모서리·접속부 없음)"
        entry = {
            "buildingId": adef["buildingId"],
            "nameKo": adef["nameKo"],
            "status": "지도에 없음",
            "absentKind": "그려지지 않음",
            "readKind": read_kind,
            "reason": reason,
            "on": on_val,
            "texPx": tex_px,
            "worldPos": calc["worldPos"],
            "expectedWorldPos": [round(adef["center"][0], 3), round(adef["center"][1], 3)],
            "dxM": calc["dxM"],
            "dzM": calc["dzM"],
            "offsetM": calc["offsetM"],
        }
        if args.note:
            entry["note"] = args.note.strip()
    else:
        lim = ms.anchor_limit_m(info["key"], on_val, anchor_key=args.anchor_key)
        status = "맞음" if calc["rawOffsetM"] <= lim + 1e-9 else "어긋남"
        entry = {
            "buildingId": adef["buildingId"],
            "nameKo": adef["nameKo"],
            "status": status,
            "readKind": read_kind,
            "on": on_val,
            "texPx": tex_px,
            "worldPos": calc["worldPos"],
            "expectedWorldPos": [round(adef["center"][0], 3), round(adef["center"][1], 3)],
            "dxM": calc["dxM"],
            "dzM": calc["dzM"],
            "offsetM": calc["offsetM"],
            "limitM": lim,
        }
        if args.note:
            entry["note"] = args.note.strip()
    layer_rec["anchors"][args.anchor_key] = entry
    _save_records_atomic(rec_path, doc)
    print(json.dumps({"mapKey": info["key"], "anchorKey": args.anchor_key, **entry}, ensure_ascii=False, indent=2))


def cmd_absent(args):
    info = _target_info(args.map_key)
    anchors = {a["key"]: a for a in _load_anchors()}
    if args.anchor_key not in anchors:
        raise SystemExit(f"알 수 없는 앵커 키: {args.anchor_key} (허용: {', '.join(anchors.keys())})")
    adef = anchors[args.anchor_key]

    kind = args.kind
    reason = (args.reason or "").strip()
    era = info["era"]
    if kind == "시대에 없음":
        if era in adef["eras"]:
            raise SystemExit(f"{adef['nameKo']}({args.anchor_key})는 {era}기 buildings.json에 존재하므로 '시대에 없음'을 쓸 수 없습니다.")
        if not reason:
            reason = f"{era}기 buildings.json에 아직 존재하지 않음"
    elif kind == "그려지지 않음":
        if not reason:
            raise SystemExit("--kind '그려지지 않음'일 때는 --reason이 비어 있으면 안 됩니다.")

    map_path = _resolve_map_path(info, args.map_file)
    overlay_path = os.path.abspath(args.overlay_file) if args.overlay_file else os.path.join(_resolve_out_dir(info), "overlay.png")
    rec_path = os.path.abspath(args.records_file)

    doc = _load_records(rec_path)
    layer_rec, _ = _prepare_layer_entry(doc, info, map_path, overlay_path)

    entry = {
        "buildingId": adef["buildingId"],
        "nameKo": adef["nameKo"],
        "status": "지도에 없음",
        "absentKind": kind,
        "reason": reason,
    }
    layer_rec["anchors"][args.anchor_key] = entry
    _save_records_atomic(rec_path, doc)
    print(json.dumps({"mapKey": info["key"], "anchorKey": args.anchor_key, **entry}, ensure_ascii=False, indent=2))


def cmd_show(args):
    doc = _load_records(os.path.abspath(args.records_file))
    layers = doc.get("layers") or {}
    if args.map_key:
        targets = [args.map_key]
    else:
        targets = list(ms.ORDERED_MAP_LAYERS) + [ms.outer_backdrop_key(k) for k in ms.OUTER_BACKDROP_FILES]
    anchor_keys = [a["key"] for a in ms.MAP_ANCHORS]
    print("| 지도/바깥 그림 | " + " | ".join(anchor_keys) + " |")
    print("|---|" + "---|" * len(anchor_keys))
    for mk in targets:
        rec = layers.get(mk)
        if not isinstance(rec, dict):
            print(f"| {mk} | " + " | ".join(["기록 없음"] * len(anchor_keys)) + " |")
            continue
        amap = rec.get("anchors") or {}
        cells = []
        for ak in anchor_keys:
            e = amap.get(ak)
            if not isinstance(e, dict):
                cells.append("없음")
            elif e.get("status") == "지도에 없음":
                akind = e.get("absentKind") or "미분류"
                rk = e.get("readKind")
                if rk:
                    cells.append(f"없음[{akind}·{rk} 참고 {e.get('offsetM')}m]")
                else:
                    cells.append(f"없음[{akind}]")
            else:
                rk = e.get("readKind") or "미지정"
                cells.append(f"{e.get('status')} {e.get('offsetM')}m [{e.get('on')}·{rk}]")
        print(f"| {mk} | " + " | ".join(cells) + " |")


POINT_COLUMNS = ("이름", "쓰임", "원본 화소 x", "원본 화소 y", "좌표 동", "좌표 북", "읽은 차례", "사전 점 id", "비고")
POINT_LEFT_OUT = ms.ANCHOR_ABSENT_KINDS + ("사용자 말씀으로 뺌",)
POINT_USES = ("맞춤", "확인") + POINT_LEFT_OUT
POINT_READ_ORDERS = ("원도 먼저", "겹쳐 찾음")


def check_points(rows, landmark_ids, anchor_defs, final=False):
    """맞춤점 목록을 정합 실무기준 2절 1·4·7번으로 검사한다. (걸린 것, 사전에 없는 점 이름)을 돌려준다."""
    bad, not_in_dict, by_id = [], [], {}
    for i, r in enumerate(rows, 2):
        name, use, order = r["이름"] or f"{i}번째 줄", r["쓰임"], r["읽은 차례"]
        if r["사전 점 id"]:
            by_id[r["사전 점 id"]] = r
        if use not in POINT_USES:
            bad.append(f"{name}: 쓰임 칸이 「{use}」이다(허용 {', '.join(POINT_USES)})")
            continue
        if use in POINT_LEFT_OUT:
            if not r["비고"]:
                bad.append(f"{name}: 「{use}」의 까닭이 비고 칸에 없다")
            continue
        for col in ("원본 화소 x", "원본 화소 y", "좌표 동", "좌표 북"):
            try:
                ok = math.isfinite(float(r[col]))
            except ValueError:
                ok = False
            if not ok:
                bad.append(f"{name}: {col} 칸이 숫자가 아니다")
        if order not in POINT_READ_ORDERS:
            bad.append(f"{name}: 읽은 차례 칸이 비었다(허용 {', '.join(POINT_READ_ORDERS)})")
        elif order == "겹쳐 찾음" and use == "확인":
            bad.append(f"{name}: 두 지도를 겹쳐 찾은 점은 확인용으로 쓰지 않는다(2절 4번)")
        if r["사전 점 id"] not in landmark_ids:
            not_in_dict.append(name)
    for a in anchor_defs:
        found = [by_id[k] for k in a["landmarkIds"] if k in by_id]
        if not found:
            bad.append(f"앵커 {a['nameKo']}: 목록에 줄이 없다(2절 1번)")
        elif any(r["쓰임"] == "확인" for r in found):
            bad.append(f"앵커 {a['nameKo']}: 확인용으로만 들어 있다. 맞춤으로 바꾼다(2절 1번)")
    if final:
        bad += [f"{n}: 특징점 사전에 없다(2절 7번)" for n in not_in_dict]
    return bad, not_in_dict


def cmd_points(args):
    path = os.path.abspath(args.csv_file)
    if args.new:
        if os.path.exists(path):
            raise SystemExit(f"이미 있는 파일이다: {path}")
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(POINT_COLUMNS)
            for a in ms.MAP_ANCHORS:
                w.writerow([f"{a['nameKo']}(앵커)", "", "", "", "", "", "", a["landmarkIds"][0], ""])
        print(f"만듦: {path} (앵커 {len(ms.MAP_ANCHORS)}줄)")
        return
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        missing = [c for c in POINT_COLUMNS if c not in (rd.fieldnames or [])]
        if missing:
            raise SystemExit(f"걸린 것: 칸이 없다 — {', '.join(missing)}. points --new로 만든 목록에 적는다.")
        rows = [{c: (r.get(c) or "").strip() for c in POINT_COLUMNS} for r in rd]
    bad, not_in_dict = check_points(rows, set(ms.load_landmark_points()), ms.MAP_ANCHORS, final=args.final)
    fit = [r for r in rows if r["쓰임"] == "맞춤"]
    print(f"맞춤 {len(fit)} · 확인 {sum(r['쓰임'] == '확인' for r in rows)} · 특징점 사전에 없는 점 {len(not_in_dict)}")
    if bad:
        print(f"걸린 것 {len(bad)}")
        for b in bad:
            print(f"- {b}")
        raise SystemExit(1)
    out = os.path.splitext(path)[0] + ".points"
    with open(out, "w", encoding="utf-8") as f:
        f.write("mapX,mapY,sourceX,sourceY,enable,dX,dY,residual\n")
        for r in fit:
            f.write(f"{r['좌표 동']},{r['좌표 북']},{r['원본 화소 x']},{-float(r['원본 화소 y'])},1,0,0,0\n")
    print(f"걸린 것 0 · QGIS용 맞춤점 파일: {out}")


def main():
    ap = argparse.ArgumentParser(description="배경지도 및 바깥 지형도 기준 건물(앵커) 검수 시트 생성 및 판정 기록 도구")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_sh = sub.add_parser("sheet", help="앵커별 1:1 크롭과 전체 도로+앵커 겹친 그림 생성")
    p_sh.add_argument("map_key", help="지도 키 또는 outer:<바깥 바탕 이름>")
    p_sh.add_argument("--map-file", default=None, help="대체 지도/바깥 그림 jpg 경로")
    p_sh.add_argument("--out-dir", default=None, help="출력 폴더")
    p_sh.set_defaults(func=cmd_sheet)

    p_set = sub.add_parser("set", help="앵커 위치(지도 화소) 기록")
    p_set.add_argument("map_key", help="지도 키 또는 outer:<바깥 바탕 이름>")
    p_set.add_argument("anchor_key", help="앵커 키")
    p_set.add_argument("u", type=float, help="지도 jpg 가로 화소 u")
    p_set.add_argument("v", type=float, help="지도 jpg 세로 화소 v")
    p_set.add_argument("--on", default=None, choices=ms.ANCHOR_ON_VALUES, help="원도 또는 바깥 지형도(outer:*는 기본 바깥 지형도)")
    p_set.add_argument("--read-kind", required=True, choices=ms.ANCHOR_READ_KINDS, help="읽은 것 종류(건물·문 기호, 모서리·접속부, 글자, 선 위의 점)")
    p_set.add_argument("--note", default=None, help="판독 메모(선택)")
    p_set.add_argument("--records-file", default=DEFAULT_RECORDS_FILE, help="기록 JSON 경로")
    p_set.add_argument("--map-file", default=None, help="대체 지도/바깥 그림 jpg 경로")
    p_set.add_argument("--overlay-file", default=None, help="대체 겹친 그림 경로")
    p_set.set_defaults(func=cmd_set)

    p_ab = sub.add_parser("absent", help="지도에 없는 앵커 기록")
    p_ab.add_argument("map_key", help="지도 키 또는 outer:<바깥 바탕 이름>")
    p_ab.add_argument("anchor_key", help="앵커 키")
    p_ab.add_argument("--kind", required=True, choices=ms.ANCHOR_ABSENT_KINDS, help="시대에 없음 또는 그려지지 않음")
    p_ab.add_argument("--reason", default="", help="지도에 없는 까닭('그려지지 않음'은 필수)")
    p_ab.add_argument("--records-file", default=DEFAULT_RECORDS_FILE, help="기록 JSON 경로")
    p_ab.add_argument("--map-file", default=None, help="대체 지도/바깥 그림 jpg 경로")
    p_ab.add_argument("--overlay-file", default=None, help="대체 겹친 그림 경로")
    p_ab.set_defaults(func=cmd_absent)

    p_show = sub.add_parser("show", help="현재 기록 요약 표 출력")
    p_show.add_argument("map_key", nargs="?", default=None, help="특정 지도 키 (생략 시 17종 + 바깥 3종 전체)")
    p_show.add_argument("--records-file", default=DEFAULT_RECORDS_FILE, help="기록 JSON 경로")
    p_show.set_defaults(func=cmd_show)

    p_pt = sub.add_parser("points", help="맞춤을 계산하기 전에 맞춤점 목록 검사(정합 실무기준 2절 1·4·7번)")
    p_pt.add_argument("csv_file", help="맞춤점 목록 csv 경로")
    p_pt.add_argument("--new", action="store_true", help="앵커 줄이 들어 있는 빈 목록을 만든다")
    p_pt.add_argument("--final", action="store_true", help="뷰어에 넣을 때: 특징점 사전에 없는 점도 걸린 것으로 센다")
    p_pt.set_defaults(func=cmd_points)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
