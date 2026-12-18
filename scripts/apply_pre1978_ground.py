#!/usr/bin/env python3
"""연도별 땅 대장(terrain_periods.json)에 적힌 옛 땅 구역에 놓인 건물의
groundY·minGroundY·maxGroundY 를 옛 땅 높이로 다시 적는다. buildings.json 을 새로 만든 뒤에 돌린다.
--report 를 주면 고치지 않고, 옛 땅에서 바닥이 드러나거나 묻히는 건물만 출력한다."""
import json
import os
import struct
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import terrain_loader as _tl

VIEWER = os.path.join(BASE, "viewer")
D = os.path.join(VIEWER, "data")
ERA_DEFAULT_YEAR, _ = _tl.load_era_config()

_dem_meta = None


def _get_dem_meta():
    global _dem_meta
    if _dem_meta is None:
        with open(os.path.join(D, "dem_grid.json"), encoding="utf-8") as f:
            _dem_meta = json.load(f)
    return _dem_meta


def load_periods():
    dem = _get_dem_meta()
    tp_path = os.path.join(D, "terrain_periods.json")
    bundle = _tl.load_terrain_periods(tp_path, dem=dem)
    if bundle is not None:
        base_h = list(bundle["base_heights"])
        era_heights = {}
        era_patched = set()
        for era, yr in bundle["era_default_year"].items():
            h, _, matched = _tl.compose_heights_for_year(bundle, yr, return_winners=True)
            era_heights[era] = h
            if matched:
                era_patched.add(era)
        return base_h, era_heights, era_patched

    # Fallback: legacy dem_pre1978_patch.json
    with open(os.path.join(D, "dem_pre1978_patch.json"), encoding="utf-8") as f:
        patch = json.load(f)
    base_h = list(dem["heights"])
    old = list(base_h)
    for i, val in patch["cells"]:
        old[i] = val
    era_heights = {}
    era_patched = set(patch.get("eras", []))
    for era in ERA_DEFAULT_YEAR:
        if era in era_patched:
            era_heights[era] = old
        elif str(era) in patch.get("extraEras", {}):
            only = set(patch["extraEras"][str(era)])
            h = list(base_h)
            for i, val in patch["cells"]:
                if i in only:
                    h[i] = val
            era_heights[era] = h
            era_patched.add(era)
        else:
            era_heights[era] = base_h
    return base_h, era_heights, era_patched


def sample(A, x, z):
    dem = _get_dem_meta()
    return _tl.sample_dem({"bounds_m": dem["bounds_m"], "nx": dem["nx"], "nz": dem["nz"], "heights": A}, x, z)


def glb_min_y(path):
    try:
        with open(path, "rb") as f:
            raw = f.read()
        jl = struct.unpack("<I", raw[12:16])[0]
        j = json.loads(raw[20 : 20 + jl])
        ys = [
            a["min"][1]
            for a in j["accessors"]
            if a.get("type") == "VEC3" and "min" in a and a.get("componentType") == 5126
        ]
        return min(ys) if ys else None
    except Exception:
        return None


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    base_heights, era_heights, eras_patched = load_periods()
    bp = os.path.join(D, "buildings.json")
    with open(bp, encoding="utf-8") as f:
        bl = json.load(f)
    with open(os.path.join(VIEWER, "assets", "models", "manifest.json"), encoding="utf-8") as f:
        models = json.load(f).get("models", {})
    report = "--report" in args
    changed = 0
    rows = []

    for r in bl:
        eras = sorted(set(r.get("eras") or []))
        patched_eras = [e for e in eras if e in eras_patched]
        if not patched_eras:
            continue
        cx, cz = r["center"]
        ref_era = patched_eras[0]
        h_arr = era_heights[ref_era]
        g = sample(h_arr, cx, cz)
        cs = [sample(h_arr, p[0], p[1]) for p in r["plan"]]
        if abs(g - sample(base_heights, cx, cz)) < 0.05 and all(
            abs(c - sample(base_heights, p[0], p[1])) < 0.05 for c, p in zip(cs, r["plan"])
        ):
            continue
        m = models.get(r["id"]) or {}
        off = (m.get("offset") or [0, 0, 0])[1]
        my = glb_min_y(os.path.join(VIEWER, (m.get("url") or "").replace("./", ""))) if m.get("url") else None
        drop = g + off - min(cs)
        bury = max(cs) - (g + off)
        rows.append((r["id"], r["name"][:18], eras, round(g, 2), round(drop, 2), round(bury, 2), None if my is None else round(my, 2)))
        if not report and set(eras) <= eras_patched:
            same_g = all(abs(sample(era_heights[e], cx, cz) - g) < 0.05 for e in eras)
            if same_g:
                r["groundY"] = round(g, 2)
                r["minGroundY"] = round(min(cs), 2)
                r["maxGroundY"] = round(max(cs), 2)
                changed += 1

    if report:
        for row in rows:
            flag = ("바닥 드러남" if (row[6] is not None and row[4] > -row[6] - 0.2) else "") + (" 묻힘" if row[5] > 1.2 else "")
            print(*row, flag)
        print("대상", len(rows))
        return 0

    with open(bp, "w", encoding="utf-8") as f:
        json.dump(bl, f, ensure_ascii=False, separators=(",", ":"))
    print("groundY 고친 건물", changed, "/ 옛 땅에 걸린 건물", len(rows))
    import check_after_change as _chk

    _res = _chk.run()
    print("고친 직후 검사:", "OK" if _res["ok"] else _res)
    if not _res["ok"]:
        sys.exit(1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
