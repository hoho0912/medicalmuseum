#!/usr/bin/env python3
"""고친 쪽이 고친 직후에 돌리는 검사. 판 올림(build_version_manifest.py)은 이 검사를 돌리지 않는다.

  python3 scripts/check_after_change.py            # 시대 + 지붕 겹침 + 기단 접지 + 프리셋 정합/드리프트/시선 + 지형 코드 원장(실측 차분) + 병원 터 경계 단차 + 암거 배수 검사
  python3 scripts/check_after_change.py --glb viewer/assets/models/<파일>.glb   # 방금 만든 모델의 겹침 검사를 더함
  python3 scripts/check_after_change.py --terrain-table   # 땅 대장의 시기 × 기준 표, 셀 단위 변화·출처 실측 표와 걸린 칸
  python3 scripts/check_after_change.py --preset-drift    # 현재 지형 대비 프리셋 카메라 지면고 편차(>0.30m) 점검

돌리는 때: 건물 자료(buildings.json)를 만들거나 손으로 고친 직후, 모델(.glb)을 만든 직후,
작업자가 끝났다고 보고하기 전, 조정 세션이 모델 시도를 합격으로 닫기 전(model_swap.py accept 가 부른다).
걸리면 그 일을 한 쪽이 그 자리에서 고친다. 뒤 단계(판 올림)로 넘기지 않는다.
새 검사를 더할 때도 여기에 더한다 — 판 스크립트에 붙이지 않는다."""
import argparse
import ast
import hashlib
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DEFAULT_GLBS = ("viewer/assets/models/r19282599_1978.glb", "viewer/assets/models/r19282599.glb")

TERRAIN_CRITERIA = ("지형도", "도면", "사진", "촬영 위치")
TERRAIN_KINDS = {
    "A": "빈 칸 — 대장에 쓴 자료도 쓰지 않은 까닭도 없음",
    "B": "까닭 없는 「쓰지 않음」",
    "C": "세션이 정해 쓰지 않음 — 사용자가 받아들인 기록(reported) 없음",
    "D": "다른 시기의 자료를 가정(assumption) 없이 씀",
    "E": "쓰지 않은 까닭을 누가 정했는지(set_by)·어디에 있는지(where) 없음",
    "F": "쓴 자료가 그 구역의 땅에 어떻게 쓰였는지(how: 높이·모양·있음) 없음",
}
TERRAIN_HOW = ("높이", "모양", "있음")
PHOTO_HEIGHT_KINDS = ("사람 높이", "높은 땅", "건물", "장비", "설명되지 않음", "하한에 걸림")

CELL_TRUTH_YEARS = (
    (1908, "1기 (1908)"),
    (1916, "2기 전기 (1916)"),
    (1925, "2기 후기 (1925)"),
    (1928, "3기 전기 (1928)"),
    (1936, "3기 중·후기 (1936)"),
    (1967, "4기 (1967)"),
    (1977, "5기 (1977)"),
    (2001, "6기 (2001)"),
    (2023, "7기 (2023)"),
)


class _TerrainCache:
    """terrain_periods.json 과 dem_grid.json 을 1회만 읽어 연도별 합성 DEM 을 캐시한다."""

    def __init__(self, terrain_file=None):
        import terrain_loader as _tl

        self._tl = _tl
        self.terrain_file = terrain_file or _tl.PERIODS_PATH
        data_dir = os.path.dirname(os.path.abspath(self.terrain_file))
        dem_p = os.path.join(data_dir, "dem_grid.json")
        if not os.path.exists(dem_p):
            dem_p = _tl.DEM_PATH
        self.dem_path = dem_p
        with open(dem_p, "r", encoding="utf-8") as f:
            self.base_dem = json.load(f)
        self.bundle = _tl.load_terrain_periods(self.terrain_file, dem=self.base_dem) if os.path.exists(self.terrain_file) else None
        self.era_default_year, self.era_bounds = _tl.load_era_config(self.terrain_file)
        self._cache = {}

    def get_dem(self, year=None, era=None):
        y_norm = self._tl.normalize_terrain_year(
            year=year, era=era, era_default_year=self.era_default_year
        )
        key = (y_norm, None if y_norm is not None else era)
        if key not in self._cache:
            if self.bundle is not None:
                heights = self._tl.compose_heights_for_year(self.bundle, y_norm)
                dem = {
                    "nx": self.base_dem["nx"],
                    "nz": self.base_dem["nz"],
                    "bounds_m": self.base_dem["bounds_m"],
                    "heights": heights,
                    "resolved_year": y_norm,
                }
            else:
                dem = self._tl.load_dem(
                    era=era, year=y_norm, dem_path=self.dem_path, periods_path=self.terrain_file
                )
            self._cache[key] = dem
        return self._cache[key], y_norm

    def sample(self, dem, x, z):
        return self._tl.sample_dem(dem, x, z)


def _norm_period_str(s):
    if s is None:
        return ""
    txt = str(s).strip()
    txt = txt.replace("～", "~").replace("–", "~").replace("—", "~").replace("-", "~")
    txt = re.sub(r"\s+", "", txt)
    return txt


def _period_from_row(r):
    return "%s～%s" % (r.get("year_from"), r.get("year_to"))


def _get_glb_y_bounds(path):
    """GLB JSON 청크의 POSITION accessor min/max 와 노드 월드 행렬로 로컬 Y 범위를 계산한다."""
    with open(path, "rb") as f:
        header = f.read(20)
        if len(header) < 20 or header[:4] != b"glTF":
            raise ValueError(f"Invalid GLB header: {path}")
        c0_len, _c0_type = struct.unpack_from("<II", header, 12)
        gltf = json.loads(f.read(c0_len).decode("utf-8"))

    accs = gltf.get("accessors", [])
    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])
    parent_of = {}
    for ni, nd in enumerate(nodes):
        for ch in nd.get("children", []):
            parent_of[ch] = ni

    def mat_mul(A, B):
        return [[sum(A[r][k] * B[k][c] for k in range(4)) for c in range(4)] for r in range(4)]

    def node_local_mat(nd):
        if "matrix" in nd:
            m = nd["matrix"]
            return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
        tx, ty, tz = nd.get("translation", [0.0, 0.0, 0.0])
        sx, sy, sz = nd.get("scale", [1.0, 1.0, 1.0])
        qx, qy, qz, qw = nd.get("rotation", [0.0, 0.0, 0.0, 1.0])
        xx, yy, zz = qx * qx, qy * qy, qz * qz
        xy, xz, yz = qx * qy, qx * qz, qy * qz
        wx, wy, wz = qw * qx, qw * qy, qw * qz
        return [
            [(1 - 2 * (yy + zz)) * sx, 2 * (xy - wz) * sy, 2 * (xz + wy) * sz, tx],
            [2 * (xy + wz) * sx, (1 - 2 * (xx + zz)) * sy, 2 * (yz - wx) * sz, ty],
            [2 * (xz - wy) * sx, 2 * (yz + wx) * sy, (1 - 2 * (xx + yy)) * sz, tz],
            [0.0, 0.0, 0.0, 1.0],
        ]

    wm_cache = {}

    def get_wm(ni):
        if ni not in wm_cache:
            lm = node_local_mat(nodes[ni])
            wm_cache[ni] = mat_mul(get_wm(parent_of[ni]), lm) if ni in parent_of else lm
        return wm_cache[ni]

    mesh_nodes = [(nd["mesh"], get_wm(ni)) for ni, nd in enumerate(nodes) if "mesh" in nd]
    if not mesh_nodes:
        ident = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
        mesh_nodes = [(mi, ident) for mi in range(len(meshes))]

    ymin, ymax = 1e9, -1e9
    found = False
    for mi, wm in mesh_nodes:
        for prim in meshes[mi].get("primitives", []):
            pidx = (prim.get("attributes") or {}).get("POSITION")
            if pidx is None:
                continue
            acc = accs[pidx]
            mn, mx = acc.get("min"), acc.get("max")
            if not mn or not mx or len(mn) < 3 or len(mx) < 3:
                continue
            found = True
            for x in (mn[0], mx[0]):
                for y in (mn[1], mx[1]):
                    for z in (mn[2], mx[2]):
                        wy = wm[1][0] * x + wm[1][1] * y + wm[1][2] * z + wm[1][3]
                        if wy < ymin:
                            ymin = wy
                        if wy > ymax:
                            ymax = wy
    return (ymin, ymax) if found else (0.0, 0.0)


def _is_building_active_in_era_year(b, era_num, active_year=None):
    """viewer/js/buildings.js 의 isBuildingActiveInEra 와 동일한 세부 연도 판정."""
    eras = b.get("eras") or []
    if era_num not in eras:
        return False
    if active_year is None:
        return True

    era_key = str(era_num)
    eyr = b.get("eraYearRange")
    if isinstance(eyr, dict):
        rng = eyr.get(era_key, eyr.get(era_num))
        if isinstance(rng, list) and len(rng) >= 2:
            y0, y1 = rng[0], rng[1]
            if isinstance(y0, (int, float)) and active_year < y0:
                return False
            if isinstance(y1, (int, float)) and active_year > y1:
                return False
        elif isinstance(rng, dict):
            y0 = rng.get("from", rng.get("yearFrom"))
            y1 = rng.get("to", rng.get("yearTo"))
            if isinstance(y0, (int, float)) and active_year < y0:
                return False
            if isinstance(y1, (int, float)) and active_year > y1:
                return False

    sub_years = b.get("subEraYears")
    if sub_years is not None:
        if isinstance(sub_years, list):
            lst = sub_years if era_num == 3 else None
        elif isinstance(sub_years, dict):
            lst = sub_years.get(era_key, sub_years.get(era_num))
        else:
            lst = None
        if isinstance(lst, list) and lst:
            bucket = (1928 if active_year <= 1934 else (1936 if active_year <= 1938 else 1945)) if era_num == 3 else active_year
            if active_year not in lst and bucket not in lst:
                return False

    yf = b.get("yearFrom")
    yt = b.get("yearTo")
    if isinstance(yf, (int, float)) and active_year < yf:
        return False
    if isinstance(yt, (int, float)) and active_year > yt:
        return False
    return True


def _load_plinth_baselines(path=None):
    """viewer/data/glb_plinth_baselines.json 을 읽어 건물 ID / GLB 경로별 기준선 사전으로 정규화한다."""
    p = path or os.path.join(BASE, "viewer/data/glb_plinth_baselines.json")
    if not p or not os.path.exists(p):
        return None
    with open(p, "r", encoding="utf-8") as f:
        raw = json.load(f)

    by_bldg = {}
    by_model = {}

    def _index_model(key, rec):
        if not key or not isinstance(rec, dict):
            return
        k_norm = str(key).lstrip("./")
        by_model[str(key)] = rec
        by_model[k_norm] = rec
        by_model[os.path.basename(k_norm)] = rec

    if isinstance(raw, dict):
        b_sec = raw.get("buildings")
        if isinstance(b_sec, dict):
            for k, v in b_sec.items():
                if isinstance(v, dict):
                    by_bldg[k] = v
        elif isinstance(b_sec, list):
            for rec in b_sec:
                if isinstance(rec, dict):
                    bid = rec.get("id") or rec.get("buildingId")
                    if bid:
                        by_bldg[bid] = rec

        for mkey in ("models", "glbs", "files"):
            m_sec = raw.get(mkey)
            if isinstance(m_sec, dict):
                for k, v in m_sec.items():
                    _index_model(k, v)
            elif isinstance(m_sec, list):
                for rec in m_sec:
                    if isinstance(rec, dict):
                        mk = rec.get("url") or rec.get("file") or rec.get("glb") or rec.get("path")
                        _index_model(mk, rec)

        # Top-level flat mapping fallback
        if not by_bldg and not by_model:
            for k, v in raw.items():
                if isinstance(v, dict) and any(
                    fld in v for fld in ("y_plinth_base", "ymin", "structural_origin_offset", "recommended_offset_y")
                ):
                    if k.endswith(".glb") or "/" in k:
                        _index_model(k, v)
                    else:
                        by_bldg[k] = v
    elif isinstance(raw, list):
        for rec in raw:
            if not isinstance(rec, dict):
                continue
            bid = rec.get("id") or rec.get("buildingId")
            if bid:
                by_bldg[bid] = rec
            mk = rec.get("url") or rec.get("file") or rec.get("glb")
            if mk:
                _index_model(mk, rec)

    return {"path": p, "by_bldg": by_bldg, "by_model": by_model}


def _resolve_plinth_record(baselines, bid, url):
    if not baselines:
        return {}
    rec = {}
    if url:
        u_norm = str(url).lstrip("./")
        for k in (url, u_norm, os.path.basename(u_norm)):
            if k in baselines["by_model"]:
                rec.update(baselines["by_model"][k])
                break
    if bid in baselines["by_bldg"]:
        rec.update(baselines["by_bldg"][bid])
    return rec


def check_building_grounding(
    buildings_file=None,
    manifest_file=None,
    terrain_file=None,
    plinth_baselines_file=None,
    terrain_cache=None,
):
    """비맥락(category != context) 전 건물의 활동 시대별 기단 기준선(y_plinth_base) 접지,
    GLB 최하단 공중 부양, 무근거 offset[1](|offset[1]| > 0.05m & offsetNote 없음)을 검사한다."""
    b_path = buildings_file or os.path.join(BASE, "viewer/data/buildings.json")
    m_path = manifest_file or os.path.join(BASE, "viewer/assets/models/manifest.json")
    if not os.path.exists(b_path) or not os.path.exists(m_path):
        return {"count": 0, "uniqueBuildings": 0, "byReason": {}, "usedPlinthBaselinesFile": False, "items": []}

    with open(b_path, "r", encoding="utf-8") as f:
        buildings = json.load(f)
    with open(m_path, "r", encoding="utf-8") as f:
        m_raw = json.load(f)
    models = m_raw.get("models", m_raw) if isinstance(m_raw, dict) else {}

    pb_path = plinth_baselines_file
    if pb_path is None and buildings_file is not None:
        cand = os.path.join(os.path.dirname(os.path.abspath(buildings_file)), "glb_plinth_baselines.json")
        if os.path.exists(cand):
            pb_path = cand
    baselines = _load_plinth_baselines(pb_path)
    tc = terrain_cache or _TerrainCache(terrain_file)

    viewer_dir = os.path.dirname(os.path.dirname(os.path.abspath(b_path)))
    if not os.path.isdir(os.path.join(viewer_dir, "assets")):
        viewer_dir = os.path.join(BASE, "viewer")

    glb_bounds_cache = {}
    items = []
    by_reason = {}

    def _add(entry):
        items.append(entry)
        r = entry["reason"]
        by_reason[r] = by_reason.get(r, 0) + 1

    for b in buildings:
        if b.get("category") == "context":
            continue
        # 다른 건물의 벽에 붙는 부속 모델(창유리 등)은 땅에 닿지 않는다. 붙는 건물이 건물 자료에 있을 때만 뺀다.
        if b.get("attachedTo") and any(x.get("id") == b["attachedTo"] for x in buildings):
            continue
        bid = b.get("id", "?")
        meta = models.get(bid)
        if not isinstance(meta, dict):
            continue
        off = meta.get("offset") or [0.0, 0.0, 0.0]
        off_y = float(off[1]) if len(off) > 1 and isinstance(off[1], (int, float)) else 0.0
        sc = meta.get("scale") or [1.0, 1.0, 1.0]
        sc_y = float(sc[1]) if len(sc) > 1 and isinstance(sc[1], (int, float)) else 1.0
        offset_note = str(meta.get("offsetNote") or meta.get("offset_note") or "").strip()
        url = meta.get("url") or ""

        pb_rec = _resolve_plinth_record(baselines, bid, url)
        structural_origin = bool(
            pb_rec.get("structural_origin_offset")
            or meta.get("structuralOriginOffset")
            or meta.get("structural_origin_offset")
        )
        target_world_y = pb_rec.get("target_world_y")
        if target_world_y is None:
            target_world_y = meta.get("targetWorldY", meta.get("target_world_y"))

        # 1) 무근거 비영 offset[1] 검사
        if abs(off_y) > 0.05 and not offset_note:
            _add({
                "id": bid,
                "reason": "unjustified_offset",
                "offsetY": round(off_y, 4),
                "detail": f"|offset[1]|={abs(off_y):.4f}m > 0.05m 이나 manifest.json 에 offsetNote 근거가 비어 있음",
            })

        # GLB ymin 및 y_plinth_base 확인
        ymin = pb_rec.get("ymin")
        if not isinstance(ymin, (int, float)):
            rel_u = str(url).lstrip("./")
            gp = os.path.join(viewer_dir, rel_u)
            if not os.path.exists(gp):
                gp = os.path.join(BASE, "viewer", rel_u)
            if rel_u and os.path.exists(gp):
                if gp not in glb_bounds_cache:
                    try:
                        glb_bounds_cache[gp] = _get_glb_y_bounds(gp)
                    except Exception:
                        glb_bounds_cache[gp] = (0.0, 0.0)
                ymin = glb_bounds_cache[gp][0]
            else:
                ymin = 0.0
        ymin = float(ymin)

        y_plinth_raw = pb_rec.get("y_plinth_base")
        y_plinth_base = float(y_plinth_raw) * sc_y if isinstance(y_plinth_raw, (int, float)) else 0.0

        center = b.get("center") or [0.0, 0.0]
        cx, cz = float(center[0]), float(center[1])
        pts = list(b.get("plan") or [])
        for w in b.get("wings") or []:
            if isinstance(w, list):
                pts.extend(w)

        # 활동 시대별 (2기는 1916/1923/1925, 3기는 1928/1936/1945 세부 연도 구분) 검사
        eval_targets = []
        for era_num in b.get("eras") or []:
            if era_num in (2, 3):
                sub_cands = (1916, 1923, 1925) if era_num == 2 else (1928, 1936, 1945)
                matched_sub = False
                for sy in sub_cands:
                    if _is_building_active_in_era_year(b, era_num, sy):
                        eval_targets.append((era_num, sy))
                        matched_sub = True
                if not matched_sub:
                    eyr_e = (b.get("eraYearRange") or {}).get(str(era_num)) or (b.get("eraYearRange") or {}).get(era_num)
                    if isinstance(eyr_e, list) and len(eyr_e) >= 2:
                        eval_targets.append((era_num, int((eyr_e[0] + eyr_e[1]) // 2)))
                    else:
                        eval_targets.append((era_num, tc.era_default_year.get(int(era_num), 1925 if era_num == 2 else 1945)))
            else:
                yr = tc.era_default_year.get(int(era_num), 2023)
                eval_targets.append((int(era_num), yr))

        for era_num, yr in eval_targets:
            dem, _ = tc.get_dem(year=yr, era=era_num)
            g_center = tc.sample(dem, cx, cz)
            world_plinth_y = g_center + off_y + y_plinth_base

            # 2) 기단 기준선 수직 정합 검사
            if structural_origin and isinstance(target_world_y, (int, float)):
                delta_t = world_plinth_y - float(target_world_y)
                if abs(delta_t) > 0.65:
                    _add({
                        "id": bid,
                        "era": era_num,
                        "year": yr,
                        "reason": "structural_target_mismatch",
                        "worldPlinthY": round(world_plinth_y, 3),
                        "targetWorldY": round(float(target_world_y), 3),
                        "deltaM": round(delta_t, 3),
                        "detail": f"structural_origin_offset 건물 기단 {world_plinth_y:.2f}m != target_world_y {float(target_world_y):.2f}m",
                    })
            else:
                limit = 1.20 if offset_note else 0.65
                delta_g = world_plinth_y - g_center
                if abs(delta_g) > limit:
                    _add({
                        "id": bid,
                        "era": era_num,
                        "year": yr,
                        "reason": "plinth_elevation_mismatch",
                        "gCenter": round(g_center, 3),
                        "offsetY": round(off_y, 4),
                        "yPlinthBase": round(y_plinth_base, 3),
                        "worldPlinthY": round(world_plinth_y, 3),
                        "deltaM": round(delta_g, 3),
                        "limitM": limit,
                        "detail": f"기단 기준선 편차 {delta_g:+.2f}m (허용 ±{limit:.2f}m)",
                    })

            # 3) GLB 최하단 공중 부양 검사
            min_g = g_center
            for pt in pts:
                if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                    gv = tc.sample(dem, float(pt[0]), float(pt[1]))
                    if gv < min_g:
                        min_g = gv
            world_bottom = g_center + off_y + ymin * sc_y
            if world_bottom > min_g + 0.05:
                _add({
                    "id": bid,
                    "era": era_num,
                    "year": yr,
                    "reason": "floating_above_terrain",
                    "worldBottom": round(world_bottom, 3),
                    "minPlanGround": round(min_g, 3),
                    "gapM": round(world_bottom - min_g, 3),
                    "detail": f"GLB 최하단 {world_bottom:.2f}m > 평면 최저 지형 {min_g:.2f}m (+{world_bottom - min_g:.2f}m 공중 부양)",
                })

    return {
        "count": len(items),
        "uniqueBuildings": len({x["id"] for x in items}),
        "byReason": by_reason,
        "usedPlinthBaselinesFile": baselines is not None,
        "items": items,
    }


def _check_balanced_parens(text):
    for op, cl in (("(", ")"), ("（", "）")):
        depth = 0
        for ch in text:
            if ch == op:
                depth += 1
            elif ch == cl:
                depth -= 1
                if depth < 0:
                    return False
        if depth != 0:
            return False
    return True


def check_photo_years(presets_file=None):
    """사진의 연도는 실린 책이 나온 해(수록 연도)이지 촬영한 해가 아니다(2026-12-13 사용자 지적).
    프리셋에 수록 연도(yearPublished)와 촬영 시기 범위(shotFrom·shotTo)를 따로 적는다.
    촬영 시기를 모르면 비워 둔다(null 이거나 칸이 없어도 된다) — 모른다고 등록을 막지 않는다.
    걸리는 것은 적힌 값이 서로 어긋날 때뿐이다: 촬영 시기의 끝이 수록 연도보다 늦거나, 범위의 앞뒤가 뒤집힌 것."""
    p = presets_file or os.path.join(BASE, "viewer/data/photo_presets.json")
    if not os.path.exists(p):
        return []
    bad = []
    for x in json.load(open(p, encoding="utf-8")):
        pid = x.get("id", "?")
        f, t, pub = x.get("shotFrom"), x.get("shotTo"), x.get("yearPublished")
        if isinstance(f, int) and isinstance(t, int) and f > t:
            bad.append(pid + ": 촬영 시기 범위의 앞뒤가 뒤집힘")
        if isinstance(t, int) and isinstance(pub, int) and t > pub:
            bad.append(pid + ": 촬영 시기의 끝이 수록 연도보다 늦음")
    return bad


def check_photo_height_basis(presets_file=None, terrain_file=None, terrain_cache=None):
    """전 프리셋의 촬영 높이 가름(heightBasis) 기재 여부, kind-aglM 물리 정합, 지중 매몰,
    note-anchorReview 상호 모순 및 reasonNote 괄호 불균형을 검사한다."""
    import terrain_loader as _tl

    p = presets_file or os.path.join(BASE, "viewer/data/photo_presets.json")
    if not os.path.exists(p):
        return []
    tc = terrain_cache or _TerrainCache(terrain_file)
    bad = []
    for x in json.load(open(p, encoding="utf-8")):
        pid = x.get("id", "?")
        hb = x.get("heightBasis")
        if not isinstance(hb, dict):
            bad.append(pid + ": heightBasis 가 없음")
            continue
        kind = hb.get("kind")
        if kind not in PHOTO_HEIGHT_KINDS:
            bad.append(pid + ": heightBasis.kind 가 올바르지 않음(" + str(kind) + ")")
        rec_agl = hb.get("aglM")
        if not isinstance(rec_agl, (int, float)):
            bad.append(pid + ": heightBasis.aglM 이 숫자가 아님")
        note = hb.get("note")
        if not isinstance(note, str) or not note.strip():
            bad.append(pid + ": heightBasis.note 가 비어 있음")
            note = ""

        # 실제 합성 지형 기준 actual_agl 산출
        act_agl = None
        cam_pos = x.get("camPos")
        if isinstance(cam_pos, (list, tuple)) and len(cam_pos) >= 3:
            yr = _tl.resolve_preset_shot_year(x)
            era = _tl.resolve_preset_era(x, era_bounds=tc.era_bounds) or x.get("era")
            dem, _ = tc.get_dem(year=yr, era=era)
            g = tc.sample(dem, float(cam_pos[0]), float(cam_pos[2]))
            act_agl = float(cam_pos[1]) - g
            if act_agl < -0.10:
                bad.append(f"{pid}: 카메라 지중 매몰(실제 AGL={act_agl:+.2f}m < -0.10m)")

        # kind vs aglM 물리 정합 검사 (실제 AGL 우선, 기록 aglM 동시 확인)
        check_vals = []
        if act_agl is not None:
            check_vals.append(("실제", act_agl))
        if isinstance(rec_agl, (int, float)):
            check_vals.append(("기록", float(rec_agl)))

        kind_err = None
        for tag, val in check_vals:
            if kind == "사람 높이" and (val < 0.80 or val > 2.60):
                kind_err = f"{pid}: kind-aglM 물리 모순(kind=사람 높이, {tag} AGL={val:+.2f}m, 허용 0.80~2.60m)"
                break
            if kind == "하한에 걸림" and (val < 0.50 or val > 2.00):
                kind_err = f"{pid}: kind-aglM 물리 모순(kind=하한에 걸림, {tag} AGL={val:+.2f}m, 허용 0.50~2.00m)"
                break
            if kind == "높은 땅" and (val < -0.20 or val > 15.00):
                kind_err = f"{pid}: kind-aglM 물리 모순(kind=높은 땅, {tag} AGL={val:+.2f}m, 허용 -0.20~15.00m)"
                break
        if kind_err:
            bad.append(kind_err)

        # note vs anchorReview 상호 모순
        anchor_rev = str(hb.get("anchorReview") or "")
        if "대응점 명세 없음" in note and "견줄 점이 있음" in anchor_rev:
            bad.append(f"{pid}: note('대응점 명세 없음')와 anchorReview('견줄 점이 있음') 상호 모순")

        # reasonNote 괄호 불균형
        reason_note = hb.get("reasonNote")
        if isinstance(reason_note, str) and reason_note and not _check_balanced_parens(reason_note):
            bad.append(f"{pid}: heightBasis.reasonNote 괄호 불균형")
    return bad


def check_preset_terrain_drift(path=None, threshold_m=0.30, presets_file=None, terrain_cache=None):
    """현재 terrain_periods.json 기준으로 등록된 전 프리셋의 카메라 지면고(AGL)가
    heightBasis.aglM 과 어긋나거나(|실제 AGL - 기록 aglM| > threshold_m) 지면 아래(-0.10m 미만)로 내려갔는지 점검한다."""
    import terrain_loader as _tl

    presets_p = presets_file or os.path.join(BASE, "viewer/data/photo_presets.json")
    if not os.path.exists(presets_p):
        return []
    with open(presets_p, encoding="utf-8") as f:
        presets = json.load(f)
    tc = terrain_cache or _TerrainCache(path)
    findings = []
    for p in presets:
        yr = _tl.resolve_preset_shot_year(p)
        era = _tl.resolve_preset_era(p, era_bounds=tc.era_bounds) or p.get("era")
        dem, y_norm = tc.get_dem(year=yr, era=era)
        cx, cy, cz = p["camPos"]
        g = tc.sample(dem, cx, cz)
        cur_agl = round(cy - g, 2)
        hb_agl = (p.get("heightBasis") or {}).get("aglM")
        diff = round(cur_agl - float(hb_agl), 2) if isinstance(hb_agl, (int, float)) else None
        if cur_agl < -0.10 or (diff is not None and abs(diff) > threshold_m):
            findings.append({
                "id": p["id"],
                "year": y_norm,
                "camY": cy,
                "terrainY": round(g, 2),
                "currentAglM": cur_agl,
                "heightBasisAglM": hb_agl,
                "deltaM": diff,
                "belowGround": cur_agl < -0.10,
            })
    return findings


def _shift_lens_image_center_target(cam_pos, target, hfov, aspect, pp):
    """시프트 렌즈 카메라의 실제 프레임 중심(u=0.5, v=0.5) 조준점을 계산한다."""
    cx, cy, cz = cam_pos
    tx, ty, tz = target
    dx, dy, dz = tx - cx, ty - cy, tz - cz
    dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    if dist < 1e-6:
        return target
    fx, fy, fz = dx / dist, dy / dist, dz / dist
    rl = math.hypot(-fz, fx)
    if rl < 1e-6:
        return target
    rx, rz = -fz / rl, fx / rl
    ux, uy, uz = -rz * fy, rz * fx - rx * fz, rx * fy
    cxn = float(pp[0]) if isinstance(pp, (list, tuple)) and len(pp) >= 2 else 0.5
    cyn = float(pp[1]) if isinstance(pp, (list, tuple)) and len(pp) >= 2 else 0.5
    asp = float(aspect) if isinstance(aspect, (int, float)) and aspect > 0 else 1.4
    hf = float(hfov) if isinstance(hfov, (int, float)) and hfov > 0 else 45.0
    th = 2.0 * math.tan(math.radians(hf) * 0.5)
    x_over_d = (0.5 - cxn) * th
    y_over_d = (cyn - 0.5) * th / asp
    return (
        cx + (fx + rx * x_over_d + ux * y_over_d) * dist,
        cy + (fy + uy * y_over_d) * dist,
        cz + (fz + rz * x_over_d + uz * y_over_d) * dist,
    )


def _ray_terrain_occlusion(tc, dem, cam_pos, aim_pos, t_min=0.04, t_max=0.85, steps=500, margin_m=0.15):
    cx, cy, cz = cam_pos
    ax, ay, az = aim_pos
    horiz_dist = math.hypot(ax - cx, az - cz)
    n_steps = max(int(steps), int(math.ceil(horiz_dist / 0.5)))
    max_excess = 0.0
    worst = None
    for i in range(n_steps + 1):
        t = t_min + (t_max - t_min) * (i / float(n_steps))
        px = cx + (ax - cx) * t
        py = cy + (ay - cy) * t
        pz = cz + (az - cz) * t
        ty = tc.sample(dem, px, pz)
        excess = ty - (py + margin_m)
        if excess > max_excess:
            max_excess = excess
            worst = {
                "t": round(t, 4),
                "x": round(px, 2),
                "z": round(pz, 2),
                "terrainY": round(ty, 2),
                "rayY": round(py, 2),
                "occlusionM": round(ty - py, 3),
                "steps": n_steps,
            }
    return worst


def _turret_year_to(b):
    """동쪽 날개채 팔각 탑이 보이는 끝 해. buildings.json 의 turret.yearTo 에만 있고, 값이 없으면 끝 해가 없다."""
    v = ((b or {}).get("turret") or {}).get("yearTo")
    return v if isinstance(v, (int, float)) else float("inf")


def check_preset_sightlines(
    presets_file=None,
    buildings_file=None,
    terrain_file=None,
    terrain_cache=None,
    margin_m=0.15,
    manifest_file=None,
):
    """전 프리셋에 대해 촬영 시기 합성 지형에서 camPos -> target 광선 및 camPos -> 등록 landmarks 건물
    목표점(상부 g_bldg + max(2.5, height * 0.65) 및 기단 상부 g_bldg + max(0, offset[1]) + 1.2m) 광선을
    최소 500등분(또는 수평 <= 0.5m 간격)으로 샘플링해 지형(terrain_y > ray_y + 0.15m)에 차폐되는지 검사한다."""
    import terrain_loader as _tl

    presets_p = presets_file or os.path.join(BASE, "viewer/data/photo_presets.json")
    b_path = buildings_file or os.path.join(BASE, "viewer/data/buildings.json")
    if manifest_file is not None:
        m_path = manifest_file
    elif buildings_file is not None:
        cand_m = os.path.join(os.path.dirname(os.path.abspath(buildings_file)), "manifest.json")
        m_path = cand_m if os.path.exists(cand_m) else os.path.join(BASE, "viewer/assets/models/manifest.json")
    else:
        m_path = os.path.join(BASE, "viewer/assets/models/manifest.json")
    if not os.path.exists(presets_p):
        return []

    with open(presets_p, "r", encoding="utf-8") as f:
        presets = json.load(f)
    bldg_by_id = {}
    if os.path.exists(b_path):
        with open(b_path, "r", encoding="utf-8") as f:
            bldg_by_id = {b["id"]: b for b in json.load(f) if isinstance(b, dict) and "id" in b}
    models = {}
    if m_path and os.path.exists(m_path):
        with open(m_path, "r", encoding="utf-8") as f:
            m_raw = json.load(f)
            models = m_raw.get("models", m_raw) if isinstance(m_raw, dict) else {}

    tc = terrain_cache or _TerrainCache(terrain_file)
    bm = tc.base_dem.get("bounds_m") or {"x_min": -480.0, "x_max": 1120.0, "z_min": -440.0, "z_max": 440.0}
    occlusions = []

    for p in presets:
        pid = p.get("id", "?")
        cam_pos = p.get("camPos")
        target = p.get("target")
        if not (isinstance(cam_pos, (list, tuple)) and len(cam_pos) >= 3):
            continue
        yr = _tl.resolve_preset_shot_year(p)
        era = _tl.resolve_preset_era(p, era_bounds=tc.era_bounds) or p.get("era")
        dem, y_norm = tc.get_dem(year=yr, era=era)
        cx, cy, cz = float(cam_pos[0]), float(cam_pos[1]), float(cam_pos[2])
        cam_g = tc.sample(dem, cx, cz)

        # 1) camPos -> target 광선 검사 (500등분 이상 또는 <= 0.5m 간격)
        if isinstance(target, (list, tuple)) and len(target) >= 3:
            tx, ty, tz = float(target[0]), float(target[1]), float(target[2])
            gt = tc.sample(dem, tx, tz)
            pp = p.get("principalPoint") or [0.5, 0.5]
            cyn = float(pp[1]) if len(pp) >= 2 else 0.5

            if ty < gt - margin_m and (cy - cam_g) > 25.0 and (cy - ty) > 25.0:
                t_hit = max(0.05, min(1.0, (cy - gt) / max(1e-6, cy - ty)))
                hit = _ray_terrain_occlusion(
                    tc, dem, (cx, cy, cz), (tx, ty, tz),
                    t_min=0.04 * t_hit, t_max=0.85 * t_hit, steps=500, margin_m=margin_m,
                )
                ray_label = "target_aerial_clamped"
            elif ty <= gt + 0.05 and cyn > 0.55:
                hfov = p.get("hfov") or (float(p.get("fov") or 40.0) * float(p.get("aspect") or 1.4))
                aim_pt = _shift_lens_image_center_target((cx, cy, cz), (tx, ty, tz), hfov, p.get("aspect"), pp)
                hit = _ray_terrain_occlusion(
                    tc, dem, (cx, cy, cz), aim_pt, t_min=0.04, t_max=0.85, steps=500, margin_m=margin_m
                )
                ray_label = "target_shift_center"
            else:
                hit = _ray_terrain_occlusion(
                    tc, dem, (cx, cy, cz), (tx, ty, tz), t_min=0.04, t_max=0.85, steps=500, margin_m=margin_m
                )
                ray_label = "target"

            if hit is not None:
                occlusions.append({"id": pid, "year": y_norm, "ray": ray_label, **hit})

        # 2) camPos -> 등록 landmarks 건물(상부 + 기단 상부 +1.2m) 및 3D worldPos 광선 검사
        for lm in p.get("landmarks") or []:
            if not isinstance(lm, dict):
                continue
            bid = lm.get("id")
            if bid and bid in bldg_by_id:
                b = bldg_by_id[bid]
                bx, bz = float(b["center"][0]), float(b["center"][1])
                gb = tc.sample(dem, bx, bz)
                bh = float(b.get("height") or 0.0)
                meta = models.get(bid) if isinstance(models, dict) else None
                off = (meta.get("offset") if isinstance(meta, dict) else None) or [0.0, 0.0, 0.0]
                off_y = float(off[1]) if len(off) > 1 and isinstance(off[1], (int, float)) else 0.0
                aim_upper_y = gb + max(0.0, off_y) + max(2.5, bh * 0.65)
                hit = _ray_terrain_occlusion(
                    tc, dem, (cx, cy, cz), (bx, aim_upper_y, bz), t_min=0.04, t_max=0.85, steps=500, margin_m=margin_m
                )
                if hit is not None:
                    occlusions.append({"id": pid, "year": y_norm, "ray": f"landmark:{bid}", **hit})
                aim_plinth_y = gb + max(0.0, off_y) + 1.2
                hit_plinth = _ray_terrain_occlusion(
                    tc, dem, (cx, cy, cz), (bx, aim_plinth_y, bz), t_min=0.04, t_max=0.85, steps=500, margin_m=margin_m
                )
                if hit_plinth is not None:
                    occlusions.append({"id": pid, "year": y_norm, "ray": f"landmark_plinth:{bid}", **hit_plinth})
            elif isinstance(lm.get("worldPos"), (list, tuple)) and len(lm["worldPos"]) >= 3:
                wx, wy, wz = float(lm["worldPos"][0]), float(lm["worldPos"][1]), float(lm["worldPos"][2])
                if bm["x_min"] <= wx <= bm["x_max"] and bm["z_min"] <= wz <= bm["z_max"]:
                    gw = tc.sample(dem, wx, wz)
                    if wy >= gw + margin_m:
                        hit = _ray_terrain_occlusion(
                            tc, dem, (cx, cy, cz), (wx, wy, wz), t_min=0.04, t_max=0.85, steps=500, margin_m=margin_m
                        )
                        if hit is not None:
                            occlusions.append({"id": pid, "year": y_norm, "ray": f"worldPos:{lm.get('label', '?')}", **hit})

    return occlusions


_GLTF_NODE_MODULES_CANDIDATES = (
    os.path.join(BASE, "node_modules"),
    os.path.join(BASE, "viewer/node_modules"),
    "/Users/hosan_korea/Library/Application Support/orca/agy-sessions/"
    "c2cf262ee9889abce494598de4549ccc/brain/cacd68e4-8386-4921-947c-71ee58692390/"
    "scratch/gltf-tools/node_modules",
)

_PRESET_YEAR_FROM_MAP = {
    "daehan_outpatient_2019": 2019,
    "snu_hospital_cmh_2022": 2022,
    "charity_ward_sw_1916": 1909,
    "west_clinic_s1_1916": 1909,
    "charity_ward_corridor": 1909,
    "west_clinic_w1_1916": 1909,
}


def _find_gltf_node_modules():
    for cand in _GLTF_NODE_MODULES_CANDIDATES:
        if os.path.isdir(os.path.join(cand, "@gltf-transform")):
            return cand
    return None


def _smooth01(t):
    c = max(0.0, min(1.0, float(t)))
    return c * c * (3.0 - 2.0 * c)


def _upper_plaza_weight(wx, wz, era=7, active_year=2023):
    """viewer/js/app.js era7MainPlazaGroup(7기) 및 era6LobbyPodiumGroup(6기)의 상부 로비 데크 가중치."""
    is_era6_podium = (active_year < 2004) if isinstance(active_year, (int, float)) else (era == 6)
    if is_era6_podium:
        w_n = _smooth01((wz - (-95.5)) / 2.0)
        w_s = _smooth01((-82.5 - wz) / 3.5)
        w_w = _smooth01((wx - (-66.0)) / 6.0)
        w_e = _smooth01((64.0 - wx) / 6.0)
        return w_n * w_s * w_w * w_e
    s_park = _smooth01((-20.0 - wx) / 14.0)
    z_south_core = -50.0 + s_park * 60.0
    z_south_fade = -42.5 + s_park * 60.5
    w_n = _smooth01((wz - (-95.5)) / 2.5)
    w_s = _smooth01((z_south_fade - wz) / (z_south_fade - z_south_core))
    w_w = _smooth01((wx - (-77.0)) / 6.0)
    east_allow = _smooth01((-44.0 - wz) / 10.0)
    x_east_core = -28.0 + east_allow * 86.5
    x_east_fade = -20.0 + east_allow * 87.5
    w_e = _smooth01((x_east_fade - wx) / (x_east_fade - x_east_core))
    return w_n * w_s * w_w * w_e


def _upper_plaza_y_at(tc, dem, wx, wz, era=7, active_year=2023):
    g = tc.sample(dem, wx, wz)
    w = _upper_plaza_weight(wx, wz, era=era, active_year=active_year)
    if w <= 0.001:
        return g, 0.0
    is_era6_podium = (active_year < 2004) if isinstance(active_year, (int, float)) else (era == 6)
    target_y = 55.85 if is_era6_podium else (55.85 - max(0.0, (wz + 30.0) * 0.01))
    blended = g + (max(g + 0.42, target_y) - g) * w
    return blended, w


def _point_in_polygon_2d(px, pz, poly):
    if not isinstance(poly, list) or len(poly) < 3:
        return False
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, zi = float(poly[i][0]), float(poly[i][1])
        xj, zj = float(poly[j][0]), float(poly[j][1])
        if ((zi > pz) != (zj > pz)) and (px < (xj - xi) * (pz - zi) / ((zj - zi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _ray_intersects_polygon_prism(cam, aim, poly, y_lo, y_hi, max_t_m=18.0):
    cx, cy, cz = cam
    dx, dy, dz = aim[0] - cx, aim[1] - cy, aim[2] - cz
    dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    if dist < 1e-6:
        return None
    ux, uy, uz = dx / dist, dy / dist, dz / dist
    limit = min(dist * 0.85, max_t_m)
    steps = max(40, int(math.ceil(limit / 0.25)))
    for i in range(1, steps + 1):
        d = limit * (i / float(steps))
        px, py, pz = cx + ux * d, cy + uy * d, cz + uz * d
        if y_lo <= py <= y_hi and _point_in_polygon_2d(px, pz, poly):
            return round(d, 3)
    return None


_NODE_MESH_RAYCAST_JS = r"""
const fs = require("fs");
const { NodeIO } = require("@gltf-transform/core");
const { ALL_EXTENSIONS } = require("@gltf-transform/extensions");
const draco3d = require("draco3dgltf");

function matMul(A, B) {
  const R = [[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]];
  for (let r=0; r<4; r++) for (let c=0; c<4; c++) for (let k=0; k<4; k++) R[r][c] += A[r][k]*B[k][c];
  return R;
}
function nodeLocalMat(nd) {
  const m = nd.getMatrix();
  return [[m[0],m[4],m[8],m[12]],[m[1],m[5],m[9],m[13]],[m[2],m[6],m[10],m[14]],[m[3],m[7],m[11],m[15]]];
}
function rayTri(ox,oy,oz, dx,dy,dz, ax,ay,az, bx,by,bz, cx,cy,cz) {
  const e1x=bx-ax, e1y=by-ay, e1z=bz-az;
  const e2x=cx-ax, e2y=cy-ay, e2z=cz-az;
  const hx=dy*e2z-dz*e2y, hy=dz*e2x-dx*e2z, hz=dx*e2y-dy*e2x;
  const a = e1x*hx + e1y*hy + e1z*hz;
  if (Math.abs(a) < 1e-8) return -1;
  const f = 1.0/a;
  const sx=ox-ax, sy=oy-ay, sz=oz-az;
  const u = f*(sx*hx + sy*hy + sz*hz);
  if (u < 0 || u > 1) return -1;
  const qx=sy*e1z-sz*e1y, qy=sz*e1x-sx*e1z, qz=sx*e1y-sy*e1x;
  const v = f*(dx*qx + dy*qy + dz*qz);
  if (v < 0 || u+v > 1) return -1;
  const t = f*(e2x*qx + e2y*qy + e2z*qz);
  return t > 0.05 ? t : -1;
}

(async () => {
  const payload = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
    "draco3d.decoder": await draco3d.createDecoderModule(),
  });
  const glbTris = new Map();
  for (const gp of payload.glbs) {
    const doc = await io.read(gp);
    const parts = [];
    function walk(nd, parentM) {
      const wm = matMul(parentM, nodeLocalMat(nd));
      const nm = nd.getName() || "";
      const mesh = nd.getMesh();
      if (mesh) {
        const tris = [];
        const bmin = [1e9,1e9,1e9], bmax = [-1e9,-1e9,-1e9];
        for (const prim of mesh.listPrimitives()) {
          if (prim.getMode() !== 4) continue;
          const pos = prim.getAttribute("POSITION");
          if (!pos) continue;
          const arr = pos.getArray();
          const cnt = pos.getCount();
          const wv = new Float32Array(cnt * 3);
          for (let i=0; i<cnt; i++) {
            const x=arr[i*3], y=arr[i*3+1], z=arr[i*3+2];
            const wx = wm[0][0]*x + wm[0][1]*y + wm[0][2]*z + wm[0][3];
            const wy = wm[1][0]*x + wm[1][1]*y + wm[1][2]*z + wm[1][3];
            const wz = wm[2][0]*x + wm[2][1]*y + wm[2][2]*z + wm[2][3];
            wv[i*3]=wx; wv[i*3+1]=wy; wv[i*3+2]=wz;
            if (wx<bmin[0]) bmin[0]=wx; if (wx>bmax[0]) bmax[0]=wx;
            if (wy<bmin[1]) bmin[1]=wy; if (wy>bmax[1]) bmax[1]=wy;
            if (wz<bmin[2]) bmin[2]=wz; if (wz>bmax[2]) bmax[2]=wz;
          }
          const idx = prim.getIndices();
          if (idx) {
            const ia = idx.getArray();
            for (let k=0; k+2<ia.length; k+=3) tris.push([wv, ia[k], ia[k+1], ia[k+2]]);
          } else {
            for (let k=0; k+2<cnt; k+=3) tris.push([wv, k, k+1, k+2]);
          }
        }
        if (tris.length) parts.push({ name: nm, bmin, bmax, tris });
      }
      for (const ch of nd.listChildren()) walk(ch, wm);
    }
    const I = [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]];
    for (const sc of doc.getRoot().listScenes()) for (const nd of sc.listChildren()) walk(nd, I);
    glbTris.set(gp, parts);
  }

  const hits = [];
  for (const t of payload.tasks) {
    for (const nb of t.near) {
      const parts = glbTris.get(nb.glb) || [];
      const c = Math.cos(nb.rot), s = Math.sin(nb.rot);
      const dx = t.cam[0] - nb.pos[0], dy = t.cam[1] - nb.pos[1], dz = t.cam[2] - nb.pos[2];
      const ox = (c*dx - s*dz)/nb.scale[0], oy = dy/nb.scale[1], oz = (s*dx + c*dz)/nb.scale[2];
      const rdx = (c*t.dir[0] - s*t.dir[2])/nb.scale[0], rdy = t.dir[1]/nb.scale[1], rdz = (s*t.dir[0] + c*t.dir[2])/nb.scale[2];
      const maxT = nb.isSubject ? 4.0 : t.maxDist;
      for (const pt of parts) {
        if (nb.hideTurret && pt.name.includes("OctagonalTurret")) continue;
        let tmin = 0.0, tmax = maxT;
        const orig = [ox, oy, oz], dir = [rdx, rdy, rdz];
        let ok = true;
        for (let a=0; a<3; a++) {
          if (Math.abs(dir[a]) < 1e-8) {
            if (orig[a] < pt.bmin[a] - 0.05 || orig[a] > pt.bmax[a] + 0.05) { ok = false; break; }
          } else {
            let t1 = (pt.bmin[a] - 0.05 - orig[a]) / dir[a];
            let t2 = (pt.bmax[a] + 0.05 - orig[a]) / dir[a];
            if (t1 > t2) { const tmp = t1; t1 = t2; t2 = tmp; }
            if (t1 > tmin) tmin = t1;
            if (t2 < tmax) tmax = t2;
            if (tmin > tmax) { ok = false; break; }
          }
        }
        if (!ok) continue;
        for (const [wv, i0, i1, i2] of pt.tris) {
          const th = rayTri(ox,oy,oz, rdx,rdy,rdz, wv[i0*3],wv[i0*3+1],wv[i0*3+2], wv[i1*3],wv[i1*3+1],wv[i1*3+2], wv[i2*3],wv[i2*3+1],wv[i2*3+2]);
          if (th > 0 && th <= maxT) {
            hits.push({
              id: t.id,
              year: t.year,
              reason: "camera_inside_mesh_or_under_deck",
              kind: th <= 3.0 ? "camera_inside_or_against_mesh" : "foreground_mesh_occlusion",
              buildingId: nb.id,
              part: pt.name,
              hitDistM: Number(th.toFixed(3)),
            });
            break;
          }
        }
      }
    }
  }
  console.log(JSON.stringify(hits));
})();
"""


def check_preset_mesh_and_deck_occlusion(
    presets_file=None,
    buildings_file=None,
    manifest_file=None,
    terrain_file=None,
    terrain_cache=None,
):
    """카메라(camPos)가 6·7기 상부 로비 데크(55.85m 슬래브 평면 영역 아래 y < 56.0m) 하부에 들어가 시야가 막히거나,
    해당 시대 활성 건물 GLB(서브 파트 메쉬/평면) 내부·직전면에 매몰되어 차폐되는 경우(camera_inside_mesh_or_under_deck)를 검출한다."""
    import terrain_loader as _tl

    presets_p = presets_file or os.path.join(BASE, "viewer/data/photo_presets.json")
    b_path = buildings_file or os.path.join(BASE, "viewer/data/buildings.json")
    if manifest_file is not None:
        m_path = manifest_file
    elif buildings_file is not None:
        cand_m = os.path.join(os.path.dirname(os.path.abspath(buildings_file)), "manifest.json")
        m_path = cand_m if os.path.exists(cand_m) else os.path.join(BASE, "viewer/assets/models/manifest.json")
    else:
        m_path = os.path.join(BASE, "viewer/assets/models/manifest.json")
    if not os.path.exists(presets_p):
        return []

    with open(presets_p, "r", encoding="utf-8") as f:
        presets = json.load(f)
    buildings = []
    if os.path.exists(b_path):
        with open(b_path, "r", encoding="utf-8") as f:
            buildings = [b for b in json.load(f) if isinstance(b, dict) and "id" in b]
    models = {}
    if m_path and os.path.exists(m_path):
        with open(m_path, "r", encoding="utf-8") as f:
            m_raw = json.load(f)
            models = m_raw.get("models", m_raw) if isinstance(m_raw, dict) else {}

    viewer_dir = os.path.dirname(os.path.dirname(os.path.abspath(b_path)))
    if not os.path.isdir(os.path.join(viewer_dir, "assets")):
        viewer_dir = os.path.join(BASE, "viewer")

    tc = terrain_cache or _TerrainCache(terrain_file)
    findings = []
    cand_glbs = set()
    node_tasks = []

    for p in presets:
        pid = p.get("id", "?")
        cam_pos = p.get("camPos")
        target = p.get("target")
        if not (isinstance(cam_pos, (list, tuple)) and len(cam_pos) >= 3 and isinstance(target, (list, tuple)) and len(target) >= 3):
            continue
        yr = _tl.resolve_preset_shot_year(p)
        era = _tl.resolve_preset_era(p, era_bounds=tc.era_bounds) or p.get("era")
        dem, y_norm = tc.get_dem(year=yr, era=era)
        cx, cy, cz = float(cam_pos[0]), float(cam_pos[1]), float(cam_pos[2])
        tx, ty, tz = float(target[0]), float(target[1]), float(target[2])
        hfov = float(p.get("hfov") or (float(p.get("fov") or 40.0) * float(p.get("aspect") or 1.4)))
        asp = float(p.get("aspect") or 1.4)
        pp = p.get("principalPoint") or [0.5, 0.5]
        img_center = _shift_lens_image_center_target((cx, cy, cz), (tx, ty, tz), hfov, asp, pp)

        # 1) 6·7기 상부 로비 광장 데크(55.85m 슬래브 평면 영역 아래 y < 56.0m, DoubleSide 메쉬) 하부 매몰·천장 차폐 검사
        in_modern_deck_era = (era in (6, 7)) or (isinstance(y_norm, (int, float)) and y_norm >= 1978)
        if in_modern_deck_era and cy < 56.0:
            deck_cam, w_cam = _upper_plaza_y_at(tc, dem, cx, cz, era=era, active_year=y_norm)
            if w_cam >= 0.25 and cy < min(56.0, deck_cam + 0.10):
                findings.append({
                    "id": pid,
                    "year": y_norm,
                    "reason": "camera_inside_mesh_or_under_deck",
                    "kind": "under_upper_plaza_deck",
                    "deckWeight": round(w_cam, 3),
                    "deckY": round(deck_cam, 2),
                    "camY": round(cy, 2),
                })

        # 2) 해당 시대 활성 건물 내부 매몰 및 근접 메쉬 차폐 검사
        dx, dy, dz = img_center[0] - cx, img_center[1] - cy, img_center[2] - cz
        rl = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
        rdir = [dx / rl, dy / rl, dz / rl]
        subj_ids = {lm.get("id") for lm in (p.get("landmarks") or []) if isinstance(lm, dict) and lm.get("id")}
        near_glbs = []

        for b in buildings:
            bid = b["id"]
            if not _is_building_active_in_era_year(b, era, y_norm):
                continue
            shown_before = _PRESET_YEAR_FROM_MAP.get(bid)
            if shown_before and isinstance(yr, (int, float)) and yr < shown_before:
                continue
            center = b.get("center")
            if not (isinstance(center, (list, tuple)) and len(center) >= 2):
                continue
            bx, bz = float(center[0]), float(center[1])
            if math.hypot(bx - cx, bz - cz) > 85.0:
                continue
            gb = tc.sample(dem, bx, bz)
            bh = float(b.get("height") or 0.0)
            meta = models.get(bid) if isinstance(models, dict) else None
            off = (meta.get("offset") if isinstance(meta, dict) else None) or [0.0, 0.0, 0.0]
            off_y = float(off[1]) if len(off) > 1 and isinstance(off[1], (int, float)) else 0.0
            sc = (meta.get("scale") if isinstance(meta, dict) else None) or [1.0, 1.0, 1.0]
            rot = float((meta.get("rotationY") if isinstance(meta, dict) else 0.0) or 0.0)
            url = str((meta.get("url") if isinstance(meta, dict) else "") or "").split("?")[0].lstrip("./")
            gp = os.path.join(viewer_dir, url) if url else ""

            if b.get("category") != "context" and gp and os.path.exists(gp):
                cand_glbs.add(gp)
                near_glbs.append({
                    "id": bid,
                    "glb": gp,
                    "isSubject": bid in subj_ids,
                    "pos": [
                        bx + (float(off[0]) if len(off) > 0 else 0.0),
                        gb + off_y,
                        bz + (float(off[2]) if len(off) > 2 else 0.0),
                    ],
                    "scale": [
                        float(sc[0]) if len(sc) > 0 else 1.0,
                        float(sc[1]) if len(sc) > 1 else 1.0,
                        float(sc[2]) if len(sc) > 2 else 1.0,
                    ],
                    "rot": rot,
                    "hideTurret": bool(bid == "annex_east" and isinstance(y_norm, (int, float)) and y_norm > _turret_year_to(b)),
                })
            else:
                # 맥락 건물(context) 또는 모의 단위 테스트(GLB 파일 미존재)에서는 2D 평면 다각형 + 높이 기둥으로 판정
                poly = b.get("plan")
                y_lo = gb + off_y - 0.10
                y_hi = gb + off_y + max(2.0, bh)
                if y_lo <= cy <= y_hi and _point_in_polygon_2d(cx, cz, poly):
                    findings.append({
                        "id": pid,
                        "year": y_norm,
                        "reason": "camera_inside_mesh_or_under_deck",
                        "kind": "camera_inside_building_footprint",
                        "buildingId": bid,
                    })
                elif b.get("category") != "context" and bid not in subj_ids:
                    hit_d = _ray_intersects_polygon_prism((cx, cy, cz), img_center, poly, y_lo, y_hi, max_t_m=18.0)
                    if hit_d is not None:
                        findings.append({
                            "id": pid,
                            "year": y_norm,
                            "reason": "camera_inside_mesh_or_under_deck",
                            "kind": "foreground_footprint_occlusion",
                            "buildingId": bid,
                            "hitDistM": hit_d,
                        })

        if near_glbs:
            node_tasks.append({
                "id": pid,
                "year": y_norm,
                "cam": [cx, cy, cz],
                "dir": rdir,
                "maxDist": min(rl * 0.85, 18.0),
                "near": near_glbs,
            })

    if cand_glbs and node_tasks:
        node_mod = _find_gltf_node_modules()
        if node_mod:
            with tempfile.TemporaryDirectory() as td:
                inp_p = os.path.join(td, "in.json")
                js_p = os.path.join(td, "ray.cjs")
                with open(inp_p, "w", encoding="utf-8") as f:
                    json.dump({"glbs": sorted(cand_glbs), "tasks": node_tasks}, f)
                with open(js_p, "w", encoding="utf-8") as f:
                    f.write(_NODE_MESH_RAYCAST_JS)
                env = os.environ.copy()
                env["NODE_PATH"] = node_mod
                raw_out = subprocess.check_output(["node", js_p, inp_p], env=env, text=True)
                findings.extend(json.loads(raw_out))

    return findings


def _resolve_landmark_building_id(grp, key, item):
    if "buildingId" in item:
        return item["buildingId"]
    if key.endswith("_peak") or key.startswith("naksan_ridge_"):
        return None
    prefix_map = (
        (("annex_west_",), "annex_west"),
        (("ward_w1_",), "ward_w1"),
        (("med_east_", "lec_", "wing2F_"), "keijo_med_east_quad"),
        (("south_hall_",), "keijo_univ_south_hall"),
        (("sci_hall_",), "keijo_univ_science_hall"),
        (("east_lib_",), "keijo_univ_east_lib"),
        (("kth_main_",), "kth_main_h_west"),
        (("yhj_sinmun_",), "hamchunmun"),
        (("yhj_eojaesil_",), "yonghuijeon_annex_n1"),
        (("yhj_hyangdae_",), "yonghuijeon_guard_s"),
        (("yhj_oesammun_", "yhj_eastwall_"), "yonghuijeon_east_gate"),
    )
    for prefixes, bid in prefix_map:
        if any(key.startswith(p) for p in prefixes):
            return bid
    return grp.get("buildingId")


def check_landmarks_multi_era(
    landmarks_file=None,
    buildings_file=None,
    manifest_file=None,
    terrain_file=None,
    terrain_cache=None,
    threshold_m=0.08,
):
    """landmarks_3d.json 의 다중 시대 특징점에 대해:
    1) 건물 귀속 특징점의 refGroundY 기재 및 기준 지반고 정합,
    2) 동쪽 날개채 팔각 탑(turret_*) 특징점의 yearTo 가 buildings.json 의 turret.yearTo 를 넘지 않는지,
    3) 8개 시대 상태(1908~2023) 전 구간에서 동적 지반 보정 후 GLB 메쉬 표면과의 이탈(> 0.08m) 여부를 검사한다."""
    if landmarks_file is not None:
        lm_path = landmarks_file
    elif buildings_file is not None:
        cand_lm = os.path.join(os.path.dirname(os.path.abspath(buildings_file)), "landmarks_3d.json")
        lm_path = cand_lm if os.path.exists(cand_lm) else None
    else:
        lm_path = os.path.join(BASE, "viewer/data/landmarks_3d.json")
    if not lm_path or not os.path.exists(lm_path):
        return {"count": 0, "thresholdM": threshold_m, "items": []}

    b_path = buildings_file or os.path.join(BASE, "viewer/data/buildings.json")
    if manifest_file is not None:
        m_path = manifest_file
    elif buildings_file is not None:
        cand_m = os.path.join(os.path.dirname(os.path.abspath(buildings_file)), "manifest.json")
        m_path = cand_m if os.path.exists(cand_m) else os.path.join(BASE, "viewer/assets/models/manifest.json")
    else:
        m_path = os.path.join(BASE, "viewer/assets/models/manifest.json")
    if not os.path.exists(b_path) or not os.path.exists(m_path):
        return {"count": 0, "thresholdM": threshold_m, "items": []}

    with open(lm_path, "r", encoding="utf-8") as f:
        lm_doc = json.load(f)
    with open(b_path, "r", encoding="utf-8") as f:
        b_by_id = {b["id"]: b for b in json.load(f) if isinstance(b, dict) and "id" in b}
    with open(m_path, "r", encoding="utf-8") as f:
        m_raw = json.load(f)
        models = m_raw.get("models", m_raw) if isinstance(m_raw, dict) else {}

    viewer_dir = os.path.dirname(os.path.dirname(os.path.abspath(b_path)))
    if not os.path.isdir(os.path.join(viewer_dir, "assets")):
        viewer_dir = os.path.join(BASE, "viewer")

    tc = terrain_cache or _TerrainCache(terrain_file)
    states = (
        (1, 1908),
        (2, 1916),
        (3, 1928),
        (3, 1936),
        (4, 1960),
        (5, 1973),
        (6, 1990),
        (7, 2023),
    )

    items = []
    glbs = {}
    queries = []
    q_meta = {}

    for grp in lm_doc.get("groups") or []:
        for key, pt in (grp.get("points") or {}).items():
            bid = _resolve_landmark_building_id(grp, key, pt)
            if not bid:
                continue
            if bid not in b_by_id:
                items.append({"key": key, "buildingId": bid, "reason": "missing_building"})
                continue
            b = b_by_id[bid]
            meta = models.get(bid)
            if not isinstance(meta, dict):
                items.append({"key": key, "buildingId": bid, "reason": "missing_manifest_model"})
                continue

            eras = pt.get("eras") or grp.get("eras") or b.get("eras") or []
            b_eras = set(b.get("eras") or [])
            if any(e not in b_eras for e in eras):
                items.append({
                    "key": key,
                    "buildingId": bid,
                    "reason": "landmark_era_outside_building_eras",
                    "landmarkEras": eras,
                    "buildingEras": sorted(b_eras),
                })

            ref_gy = pt.get("refGroundY")
            if not isinstance(ref_gy, (int, float)):
                items.append({"key": key, "buildingId": bid, "reason": "missing_refGroundY"})
                continue

            # 동쪽 날개채 팔각 탑 특징점의 끝 해는 건물 자료의 끝 해(turret.yearTo)를 넘지 않아야 함
            if bid == "annex_east" and key.startswith("turret_") and _turret_year_to(b) != float("inf"):
                yt = pt.get("yearTo")
                if not isinstance(yt, (int, float)) or yt > _turret_year_to(b):
                    items.append({
                        "key": key,
                        "buildingId": bid,
                        "reason": "turret_missing_yearTo",
                        "yearTo": yt,
                    })

            # 기준 시대 지반고 대비 refGroundY 편차 검사 (동적 보정 기준점 무결성)
            ref_en = int(sorted(eras)[0]) if eras else 7
            ref_yr = 1925 if grp.get("id") == "yeonghuijeon_precinct" else tc.era_default_year.get(ref_en, 2023)
            ref_dem, _ = tc.get_dem(year=ref_yr, era=ref_en)
            bx, bz = float(b["center"][0]), float(b["center"][1])
            expected_ref_gy = tc.sample(ref_dem, bx, bz)
            if abs(float(ref_gy) - expected_ref_gy) > threshold_m:
                items.append({
                    "key": key,
                    "buildingId": bid,
                    "reason": "stale_refGroundY",
                    "refGroundY": round(float(ref_gy), 4),
                    "expectedRefGroundY": round(expected_ref_gy, 4),
                    "deltaM": round(abs(float(ref_gy) - expected_ref_gy), 4),
                })

            url = str(meta.get("url") or "").split("?")[0]
            rel_key = url.lstrip("./")
            gp = os.path.join(viewer_dir, rel_key) if rel_key else ""
            if not gp or not os.path.exists(gp):
                continue

            off = meta.get("offset") or [0.0, 0.0, 0.0]
            sc = meta.get("scale") or [1.0, 1.0, 1.0]
            rot = float(meta.get("rotationY", 0.0) or 0.0)
            c_r, s_r = math.cos(rot), math.sin(rot)
            pos = pt["pos"]
            yf_pt = pt.get("yearFrom")
            yt_pt = pt.get("yearTo")

            for en, yr_s in states:
                if en not in eras:
                    continue
                if isinstance(yf_pt, (int, float)) and yr_s < yf_pt:
                    continue
                if isinstance(yt_pt, (int, float)) and yr_s > yt_pt:
                    continue
                if not _is_building_active_in_era_year(b, en, yr_s):
                    continue
                dem_s, _ = tc.get_dem(year=yr_s, era=en)
                g_cur = tc.sample(dem_s, bx, bz)
                # viewer/js/app.js getWorldAnchorPoint(exag=1.0) 와 동일한 동적 지반 추종 월드 좌표
                wy_adj = float(pos[1]) + (g_cur - float(ref_gy))
                dx = float(pos[0]) - (bx + float(off[0]))
                dy = wy_adj - (g_cur + float(off[1]))
                dz = float(pos[2]) - (bz + float(off[2]))
                lx = (c_r * dx - s_r * dz) / max(1e-6, float(sc[0]))
                ly = dy / max(1e-6, float(sc[1]))
                lz = (s_r * dx + c_r * dz) / max(1e-6, float(sc[2]))
                qid = f"{key}@{en}_{yr_s}"
                glbs[url] = gp
                hide_turret = bool(bid == "annex_east" and yr_s > _turret_year_to(b))
                queries.append({"key": qid, "rel": url, "local": [lx, ly, lz], "hideTurret": hide_turret})
                q_meta[qid] = (key, bid, en, yr_s, sc)

    helper_js = os.path.join(BASE, "scripts/glb_mesh_snap_helper.cjs")
    node_mod = _find_gltf_node_modules()
    if glbs and queries and os.path.exists(helper_js) and node_mod:
        with tempfile.TemporaryDirectory() as td:
            cp = os.path.join(td, "cfg.json")
            op = os.path.join(td, "out.json")
            with open(cp, "w", encoding="utf-8") as f:
                json.dump({"glbs": glbs, "queries": queries, "outPath": op}, f)
            env = os.environ.copy()
            env["NODE_PATH"] = node_mod
            subprocess.run(["node", helper_js, cp], env=env, check=True)
            with open(op, "r", encoding="utf-8") as f:
                snapped = json.load(f)
        for q in queries:
            qid = q["key"]
            res = snapped.get(qid)
            if not res:
                continue
            key, bid, en, yr_s, sc = q_meta[qid]
            lp = q["local"]
            sp = res["nearestSurf"]
            dist_w = math.sqrt(
                ((lp[0] - sp[0]) * float(sc[0])) ** 2
                + ((lp[1] - sp[1]) * float(sc[1])) ** 2
                + ((lp[2] - sp[2]) * float(sc[2])) ** 2
            )
            if dist_w > threshold_m:
                items.append({
                    "key": key,
                    "buildingId": bid,
                    "era": en,
                    "year": yr_s,
                    "reason": "landmark_mesh_detachment",
                    "surfDistM": round(dist_w, 4),
                })

    return {"count": len(items), "thresholdM": threshold_m, "items": items}


def _load_terrain_sources_ledger(sources_file=None, terrain_file=None):
    """viewer/data/terrain_sources_used.json 코드 실행 원장을 읽어 레코드 목록과 메타 정보를 반환한다."""
    p = sources_file
    if p is None:
        if terrain_file is not None:
            p = os.path.join(os.path.dirname(os.path.abspath(terrain_file)), "terrain_sources_used.json")
        else:
            p = os.path.join(BASE, "viewer/data/terrain_sources_used.json")
    if not os.path.exists(p):
        return None, p

    with open(p, "r", encoding="utf-8") as f:
        raw = json.load(f)

    records = []
    period_stats = {}
    if isinstance(raw, list):
        records = [r for r in raw if isinstance(r, dict)]
    elif isinstance(raw, dict):
        for key in ("executed_sources", "records", "sources", "entries", "items"):
            if isinstance(raw.get(key), list):
                records.extend(r for r in raw[key] if isinstance(r, dict))
                break
        p_sec = raw.get("periods")
        if isinstance(p_sec, dict):
            for per_k, val in p_sec.items():
                if isinstance(val, list):
                    for r in val:
                        if isinstance(r, dict):
                            rec = dict(r)
                            rec.setdefault("period", per_k)
                            records.append(rec)
                elif isinstance(val, dict):
                    period_stats[_norm_period_str(per_k)] = val
                    for sk in ("records", "sources", "entries", "items"):
                        if isinstance(val.get(sk), list):
                            for r in val[sk]:
                                if isinstance(r, dict):
                                    rec = dict(r)
                                    rec.setdefault("period", per_k)
                                    records.append(rec)
        if isinstance(raw.get("period_cell_stats"), dict):
            for per_k, val in raw["period_cell_stats"].items():
                if isinstance(val, dict):
                    period_stats[_norm_period_str(per_k)] = val

    return {"path": p, "raw": raw, "records": records, "period_stats": period_stats}, p


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _record_cells_affected(rec):
    """원장 레코드가 건드린 칸 수. how=높이 는 높이를 바꾼 칸 수, 모양·있음 검증 기록은 검증한 칸 수(verified_cells)도 센다."""
    vals = []
    keys = ["cells_affected", "cellsAffected", "cell_count", "cellCount", "cells_affected_height"]
    if rec.get("how") != "높이":
        keys += ["verified_cells", "verifiedCells"]
    for k in keys:
        v = rec.get(k)
        if _is_num(v):
            vals.append(int(v))
    if vals:
        return max(vals)
    c = rec.get("cells") or rec.get("cell_indices")
    if isinstance(c, list):
        return len(c)
    if _is_num(c):
        return int(c)
    return 0


# 병원 터 상자와 구역 7개 — scripts/terrain_sources/grid_solver.py build_zone_masks 와 같은 사각형 규칙(numpy 없이 계산).
# 원장(terrain_sources_used.json)의 zone_cell_counts 와 칸 수가 다르면 zone_definition_mismatch 로 실패시켜 두 정의가 갈라지지 않게 한다.
SITE_BOX = {"x_min": -225.0, "x_max": 280.0, "z_min": -405.0, "z_max": 348.0}
SITE_ZONES = ("본관 터", "북쪽 병동 터", "남서쪽 외래본관 터", "남쪽 앞마당·진입로·둑", "남서쪽 둔덕", "북쪽 언덕", "그 밖의 병원 터")
PATCH_EPS_M = 0.01


def _in_site_xz(x, z):
    return SITE_BOX["x_min"] <= x <= SITE_BOX["x_max"] and SITE_BOX["z_min"] <= z <= SITE_BOX["z_max"]


def _zone_of_xz(x, z):
    if not _in_site_xz(x, z):
        return None
    m_main = -32.0 <= x <= 32.0 and -24.0 <= z <= 36.0
    if m_main:
        return "본관 터"
    m_ward = -48.0 <= x <= 48.0 and -162.0 <= z <= -24.0
    if m_ward:
        return "북쪽 병동 터"
    m_knol = -72.0 <= x <= -34.0 and 100.0 <= z <= 140.0
    m_outp = (not m_knol) and -100.0 <= x <= -18.0 and 12.0 <= z <= 99.0
    if m_outp:
        return "남서쪽 외래본관 터"
    m_fore = (not m_knol) and -36.0 <= x <= 70.0 and 34.0 <= z <= 200.0
    if m_fore:
        return "남쪽 앞마당·진입로·둑"
    if m_knol:
        return "남서쪽 둔덕"
    if -140.0 <= x <= 80.0 and -300.0 <= z <= -162.0:
        return "북쪽 언덕"
    return "그 밖의 병원 터"


def _load_site_grid(terrain_file=None):
    """terrain_periods.json 을 읽어 바탕(2023) 높이·칸 좌표·칸마다의 구역을 돌려준다(numpy 없음)."""
    import terrain_loader as _tl

    tp_path = terrain_file or _tl.PERIODS_PATH
    if not os.path.exists(tp_path):
        return None
    data_dir = os.path.dirname(os.path.abspath(tp_path))
    dem_p = os.path.join(data_dir, "dem_grid.json")
    if not os.path.exists(dem_p):
        dem_p = _tl.DEM_PATH
    with open(dem_p, "r", encoding="utf-8") as f:
        dem = json.load(f)
    bundle = _tl.load_terrain_periods(tp_path, dem=dem)
    if bundle is None:
        return None
    nx, nz = int(dem["nx"]), int(dem["nz"])
    b = dem["bounds_m"]
    sx = (b["x_max"] - b["x_min"]) / (nx - 1)
    sz = (b["z_max"] - b["z_min"]) / (nz - 1)
    xs = [round(b["x_min"] + i * sx, 6) for i in range(nx)]
    zs = [round(b["z_min"] + j * sz, 6) for j in range(nz)]
    zone = [None] * (nx * nz)
    for j in range(nz):
        for i in range(nx):
            zone[j * nx + i] = _zone_of_xz(xs[i], zs[j])
    zone_counts = {z: 0 for z in SITE_ZONES}
    for zn in zone:
        if zn is not None:
            zone_counts[zn] += 1
    return {
        "tl": _tl,
        "tp_path": tp_path,
        "bundle": bundle,
        "nx": nx,
        "nz": nz,
        "xs": xs,
        "zs": zs,
        "base": bundle["base_heights"],
        "zone": zone,
        "zone_counts": zone_counts,
    }


def _row_patched_zone_counts(grid, row):
    """한 행이 바탕(2023)과 0.01m 넘게 다른 칸을 구역마다 센다."""
    base = grid["base"]
    zone = grid["zone"]
    out = {z: 0 for z in SITE_ZONES}
    out_of_site = 0
    cells = row.get("cells")
    items = []
    if isinstance(cells, list):
        items = [(int(ci), float(v)) for ci, v in cells]
    for ci, v in items:
        if ci < 0 or ci >= len(base):
            continue
        if abs(v - base[ci]) <= PATCH_EPS_M:
            continue
        zn = zone[ci]
        if zn is None:
            out_of_site += 1
        else:
            out[zn] += 1
    return out, out_of_site


def _record_height_zone_cells(rec):
    """how=높이 레코드가 주장하는 구역별 칸 수. zone_cells 가 숫자면 그 레코드 zone 의 칸 수, 사전이면 구역별 칸 수,
    없으면 cells_affected_height · cells_affected 로 대신한다."""
    zc = rec.get("zone_cells")
    zone = str(rec.get("zone") or "")
    if isinstance(zc, dict):
        return {str(k): int(v) for k, v in zc.items() if _is_num(v)}, "zone_cells(dict)"
    if _is_num(zc):
        return ({zone: int(zc)} if zone else {}), "zone_cells"
    for k in ("cells_affected_height", "cells_affected", "cellsAffected"):
        v = rec.get(k)
        if _is_num(v):
            return ({zone: int(v)} if zone else {}), k
    return {}, None


_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def _compute_build_provenance_digest(records, period_cells_sha256):
    """source_tracker.compute_build_provenance_digest 와 동일한 결정론적 무결성 SHA-256."""
    compact_recs = [
        [
            str(r.get("source_id") or ""),
            str(r.get("period") or ""),
            str(r.get("zone") or ""),
            str(r.get("criterion") or ""),
            str(r.get("how") or ""),
            str(r.get("role") or ""),
            int(r.get("cells_affected") or 0),
            round(float(r.get("mean_abs_delta_m") or 0.0), 4),
            round(float(r.get("max_abs_delta_m") or 0.0), 4),
            str(r.get("step_delta_sha256") or ""),
            bool(r.get("revert_to_now", False)),
        ]
        for r in records
    ]
    payload = {
        "period_cells_sha256": {str(k): str(v) for k, v in sorted((period_cells_sha256 or {}).items())},
        "records": compact_recs,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _scan_terrain_code_source_registry():
    """scripts/build_terrain_periods.py 및 scripts/terrain_sources/*.py AST를 스캔해
    실제 빌드 코드에 등록된 source_id 와 허용 (criterion, how, period_scope) 규격을 추출한다."""
    exact = {}
    prefixes = {}
    src_files = [os.path.join(BASE, "scripts", "build_terrain_periods.py")]
    ts_dir = os.path.join(BASE, "scripts", "terrain_sources")
    if os.path.isdir(ts_dir):
        for fn in sorted(os.listdir(ts_dir)):
            if fn.endswith(".py"):
                src_files.append(os.path.join(ts_dir, fn))

    def _add(target_map, key, crit, how, scope):
        ent = target_map.setdefault(key, {"criteria": set(), "hows": set(), "scopes": set()})
        if crit:
            ent["criteria"].add(crit)
        if how:
            ent["hows"].add(how)
        if scope:
            ent["scopes"].add(scope)

    for fp in src_files:
        if not os.path.exists(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=fp)

        def _visit_func(fn_node, scope):
            # 함수 내 단순 문자열 변수 대입 수집 (예: sid = "photos_...")
            var_strs = {}
            for node in ast.walk(fn_node):
                if isinstance(node, ast.Assign):
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                        for tgt in node.targets:
                            if isinstance(tgt, ast.Name):
                                var_strs.setdefault(tgt.id, set()).add(node.value.value)
            for node in ast.walk(fn_node):
                if not isinstance(node, ast.Call):
                    continue
                if not isinstance(node.func, ast.Attribute):
                    continue
                if node.func.attr not in ("record_height", "record_verification"):
                    continue
                how = "높이" if node.func.attr == "record_height" else "모양"
                sid_node = node.args[0] if len(node.args) >= 1 else None
                crit_node = node.args[2] if len(node.args) >= 3 else None
                for kw in node.keywords:
                    if kw.arg == "source_id":
                        sid_node = kw.value
                    elif kw.arg == "criterion":
                        crit_node = kw.value
                crit = crit_node.value if (isinstance(crit_node, ast.Constant) and isinstance(crit_node.value, str)) else None
                if isinstance(sid_node, ast.Constant) and isinstance(sid_node.value, str):
                    _add(exact, sid_node.value, crit, how, scope)
                elif isinstance(sid_node, ast.Name):
                    for s in var_strs.get(sid_node.id, ()):
                        _add(exact, s, crit, how, scope)
                elif isinstance(sid_node, ast.JoinedStr):
                    vals = sid_node.values
                    if vals and isinstance(vals[0], ast.Constant) and isinstance(vals[0].value, str) and vals[0].value:
                        _add(prefixes, vals[0].value, crit, how, scope)
                    elif (
                        len(vals) == 2
                        and isinstance(vals[0], ast.FormattedValue)
                        and isinstance(vals[0].value, ast.Name)
                        and isinstance(vals[1], ast.Constant)
                        and isinstance(vals[1].value, str)
                    ):
                        suf = vals[1].value
                        for s in var_strs.get(vals[0].value.id, ()):
                            _add(exact, s + suf, crit, how, scope)

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                if node.name == "build_era6_1978_2001_surface":
                    sc = "era6_only"
                elif node.name in (
                    "apply_period_drawings_and_maps",
                    "apply_ward_yard_and_1908_sightline",
                    "apply_northeast_excavations",
                    "apply_1957_contours_and_culverts",
                ):
                    sc = "pre_era6_only"
                else:
                    sc = "any"
                _visit_func(node, sc)

    return {"exact": exact, "prefixes": prefixes}


def _lookup_code_source_spec(sid, registry):
    sid = str(sid or "").strip()
    if not sid:
        return None
    if sid in registry["exact"]:
        return registry["exact"][sid]
    for pref, spec in registry["prefixes"].items():
        if sid.startswith(pref):
            return spec
    return None


def _height_delta_problem(rec):
    """how=높이 레코드에 숫자형 변화량 기록이 없거나 0 이면 그 까닭을 돌려준다."""
    if rec.get("role") == "verification":
        return "role=verification(검증 기록)인데 how=높이로 적힘"
    if rec.get("role") in ("base_dem", "base_reference") or rec.get("delta_basis") == "datum_0m":
        return "바탕 DEM(base_dem/datum_0m)은 이전 단계 차분이 아니므로 how=높이로 적을 수 없음"
    mx = rec.get("max_abs_delta_m")
    mn = rec.get("mean_abs_delta_m")
    has_mx, has_mn = _is_num(mx), _is_num(mn)
    if not has_mx and not has_mn:
        return "변화량 기록(max_abs_delta_m·mean_abs_delta_m) 없음 — 격자 차분 계산 없이 적힌 기록"
    if has_mx and mx <= PATCH_EPS_M:
        return "max_abs_delta_m=%s (0.01m 이하) — 높이를 바꾸지 않은 기록" % mx
    if has_mn and mn <= 0.0:
        return "mean_abs_delta_m=%s (0 이하) — 높이를 바꾸지 않은 기록" % mn
    return None


def _measured_provenance_items(tp, records, ledger_raw, grid, code_registry=None):
    """원장의 how=높이 기록을 코드 AST·셀 차분 해시·격자 실측 차분과 맞댄다."""
    items = []
    stats = {"heightRecords": 0, "allowedRevertRecords": 0, "zoneCellsSource": {}}
    reg = code_registry if code_registry is not None else _scan_terrain_code_source_registry()

    # 0) AST 코드 레지스트리 대조: 빌드 파이프라인 코드에 실재하지 않는 source_id 및 허용 (criterion, how, period) 이탈 차단
    seen_height_keys = set()
    for rec in records:
        sid = str(rec.get("source_id") or rec.get("id") or "").strip()
        per = str(rec.get("period") or "")
        crit = str(rec.get("criterion") or "")
        zone = str(rec.get("zone") or "")
        how = str(rec.get("how") or "")
        spec = _lookup_code_source_spec(sid, reg)
        if spec is None:
            items.append({
                "period": per, "criterion": crit, "zone": zone, "source": sid[:120],
                "reason": "unregistered_code_source_id",
                "detail": f"빌드 파이프라인 코드(scripts/terrain_sources/*.py·build_terrain_periods.py)에 존재하지 않는 source_id({sid})",
            })
        else:
            if (crit and spec["criteria"] and crit not in spec["criteria"]) or (how and spec["hows"] and how not in spec["hows"]):
                items.append({
                    "period": per, "criterion": crit, "zone": zone, "source": sid[:120],
                    "reason": "disallowed_source_signature",
                    "detail": f"코드 등록 source_id({sid})의 허용 (criterion={sorted(spec['criteria'])}, how={sorted(spec['hows'])})를 벗어난 ({crit}, {how})",
                })
            per_norm = _norm_period_str(per)
            is_era6 = per_norm == "1978~2001"
            if "era6_only" in spec["scopes"] and "any" not in spec["scopes"] and "pre_era6_only" not in spec["scopes"] and not is_era6:
                items.append({
                    "period": per, "criterion": crit, "zone": zone, "source": sid[:120],
                    "reason": "disallowed_source_period",
                    "detail": f"6기 전용 source_id({sid})가 6기 외 시기({per})에 기재됨",
                })
            if "pre_era6_only" in spec["scopes"] and "any" not in spec["scopes"] and "era6_only" not in spec["scopes"] and is_era6:
                items.append({
                    "period": per, "criterion": crit, "zone": zone, "source": sid[:120],
                    "reason": "disallowed_source_period",
                    "detail": f"1~5기 전용 source_id({sid})가 6기({per})에 기재됨",
                })

        if how == "높이":
            hk = (sid, _norm_period_str(per), zone, crit)
            if hk in seen_height_keys:
                items.append({
                    "period": per, "criterion": crit, "zone": zone, "source": sid[:120],
                    "reason": "duplicate_ledger_record",
                    "detail": f"동일 (source_id={sid}, period={per}, zone={zone}, criterion={crit}) how=높이 레코드 중복",
                })
            seen_height_keys.add(hk)
            sd_sha = str(rec.get("step_delta_sha256") or "")
            if not _HEX64_RE.match(sd_sha):
                items.append({
                    "period": per, "criterion": crit, "zone": zone, "source": sid[:120],
                    "reason": "missing_step_delta_digest",
                    "detail": f"how=높이 레코드({sid})에 결정론적 셀 차분 해시(step_delta_sha256)가 없거나 형식이 잘못됨",
                })

    # terrain_periods.json 의 criteria source_ids / basis_source_ids 도 AST 코드 레지스트리 대조
    for r in tp.get("rows", []):
        if r.get("scope") != "site":
            continue
        per_disp = _period_from_row(r)
        for sid in (r.get("basis_source_ids") or r.get("source_ids") or []):
            if _lookup_code_source_spec(sid, reg) is None:
                items.append({
                    "period": per_disp, "criterion": "basis", "zone": "*", "source": str(sid)[:120],
                    "reason": "unregistered_code_source_id",
                    "detail": f"terrain_periods.json basis_source_ids 에 코드 미등록 source_id({sid})가 포함됨",
                })
        cr = r.get("criteria") or {}
        for crit in TERRAIN_CRITERIA:
            for u in (cr.get(crit) or {}).get("used") or []:
                for sid in (u.get("source_ids") or ([u.get("source_id")] if u.get("source_id") else [])):
                    if _lookup_code_source_spec(sid, reg) is None:
                        items.append({
                            "period": per_disp, "criterion": crit, "zone": str(u.get("zone") or ""), "source": str(sid)[:120],
                            "reason": "unregistered_code_source_id",
                            "detail": f"terrain_periods.json criteria 에 코드 미등록 source_id({sid})가 포함됨",
                        })

    # 0-b) 원장 최상단 무결성 다이제스트(build_provenance_sha256 · period_cells_sha256) 검증
    if isinstance(ledger_raw, dict):
        if "records" in ledger_raw and "executed_sources" in ledger_raw and ledger_raw["records"] != ledger_raw["executed_sources"]:
            items.append({
                "period": "*", "criterion": "*", "zone": "*", "source": "",
                "reason": "ledger_step_digest_mismatch",
                "detail": "원장의 records 와 executed_sources 배열이 서로 다름",
            })
        recomputed_pcells = {}
        for r in tp.get("rows", []):
            if r.get("scope") != "site":
                continue
            per_disp = _period_from_row(r)
            cells = r.get("cells")
            if isinstance(cells, list):
                recomputed_pcells[per_disp] = hashlib.sha256(
                    json.dumps(cells, separators=(",", ":")).encode("utf-8")
                ).hexdigest()
        declared_pcells = ledger_raw.get("period_cells_sha256")
        declared_prov = str(ledger_raw.get("build_provenance_sha256") or "")
        if not isinstance(declared_pcells, dict) or not _HEX64_RE.match(declared_prov):
            items.append({
                "period": "*", "criterion": "*", "zone": "*", "source": "",
                "reason": "ledger_step_digest_mismatch",
                "detail": "원장에 build_provenance_sha256 또는 period_cells_sha256 무결성 해시가 없음",
            })
        else:
            for per_k, digest in recomputed_pcells.items():
                if declared_pcells.get(per_k) != digest:
                    items.append({
                        "period": per_k, "criterion": "*", "zone": "*", "source": "",
                        "reason": "ledger_step_digest_mismatch",
                        "detail": f"시기({per_k}) terrain_periods.json cells 해시가 원장 period_cells_sha256 과 불일치",
                    })
            expected_prov = _compute_build_provenance_digest(records, recomputed_pcells)
            if declared_prov != expected_prov:
                items.append({
                    "period": "*", "criterion": "*", "zone": "*", "source": "",
                    "reason": "ledger_step_digest_mismatch",
                    "detail": f"원장 build_provenance_sha256({declared_prov[:12]}) != 재계산값({expected_prov[:12]}) — 레코드 또는 격자 임의 변조 검출",
                })

    # 1) how=높이 인데 변화량 기록이 없거나 0, 바탕 DEM, 또는 검증 기록
    for rec in records:
        if rec.get("how") != "높이":
            continue
        stats["heightRecords"] += 1
        why = _height_delta_problem(rec)
        if why:
            items.append({
                "period": str(rec.get("period") or ""),
                "criterion": str(rec.get("criterion") or ""),
                "zone": str(rec.get("zone") or ""),
                "source": str(rec.get("source_id") or rec.get("id") or "")[:120],
                "reason": "fake_height_without_delta",
                "detail": why,
            })

    # 2) 촬영 위치로 땅 높이를 바꾼 기록(원장 + 시기 행 criteria)
    for rec in records:
        if rec.get("criterion") == "촬영 위치" and rec.get("how") == "높이":
            items.append({
                "period": str(rec.get("period") or ""),
                "criterion": "촬영 위치",
                "zone": str(rec.get("zone") or ""),
                "source": str(rec.get("source_id") or rec.get("id") or "")[:120],
                "reason": "camera_pos_used_as_height",
                "detail": "원장: 촬영 위치(카메라 높이 계산)로 땅 높이를 올리거나 내린 기록(how=높이) — 폴더 원칙 위반",
            })
    for r in tp.get("rows", []):
        cr = r.get("criteria") or {}
        for u in (cr.get("촬영 위치") or {}).get("used") or []:
            if u.get("how") == "높이":
                items.append({
                    "period": _period_from_row(r),
                    "criterion": "촬영 위치",
                    "zone": str(u.get("zone") or ""),
                    "source": str(u.get("source") or u.get("source_id") or "")[:120],
                    "reason": "camera_pos_used_as_height",
                    "detail": "terrain_periods.json criteria: 촬영 위치 칸이 how=높이로 적힘 — 폴더 원칙 위반",
                })

    if grid is None:
        return items, stats

    # 3) 구역 정의가 원장과 같은지
    ledger_zc = ledger_raw.get("zone_cell_counts") if isinstance(ledger_raw, dict) else None
    if isinstance(ledger_zc, dict):
        for zn, n in ledger_zc.items():
            mine = grid["zone_counts"].get(zn)
            if _is_num(n) and mine is not None and int(n) != mine:
                items.append({
                    "period": "*",
                    "criterion": "*",
                    "zone": zn,
                    "source": "",
                    "reason": "zone_definition_mismatch",
                    "detail": "원장 zone_cell_counts=%d, 검사기 구역 계산=%d — grid_solver.build_zone_masks 와 check_after_change 구역 정의가 갈라짐" % (int(n), mine),
                })

    # 4) 시기 행마다 실제 패치 칸(|H_period - H_now| > 0.01m) 대 원장 how=높이 기록의 구역별 칸 수
    union_summary = (ledger_raw.get("union_patched_cells_by_period_zone") if isinstance(ledger_raw, dict) else None) or {}
    for r in tp.get("rows", []):
        if r.get("scope") != "site":
            continue
        yf, yt = r.get("year_from"), r.get("year_to")
        per_disp = _period_from_row(r)
        per_norm = _norm_period_str(per_disp)
        actual, _out = _row_patched_zone_counts(grid, r)
        h_recs = [rec for rec in records if rec.get("how") == "높이" and _record_matches_period(rec, yf, yt, per_norm)]
        # 구역별 비복원(선행) 비영 변화 레코드 및 명시적 revert_to_now 복원 레코드 존재 여부
        non_revert_by_zone = {}
        revert_by_zone = {}
        for rec in h_recs:
            zcs_tmp, _ = _record_height_zone_cells(rec)
            for zn_t, nt in zcs_tmp.items():
                if nt > 0:
                    if rec.get("revert_to_now") is True:
                        revert_by_zone[zn_t] = revert_by_zone.get(zn_t, 0) + 1
                    else:
                        non_revert_by_zone[zn_t] = non_revert_by_zone.get(zn_t, 0) + 1

        claimed_zones = set()
        for rec in h_recs:
            zcs, src_key = _record_height_zone_cells(rec)
            if src_key:
                stats["zoneCellsSource"][src_key] = stats["zoneCellsSource"].get(src_key, 0) + 1
            mx = rec.get("max_abs_delta_m")
            has_delta = _is_num(mx) and mx > PATCH_EPS_M
            sid = str(rec.get("source_id") or rec.get("id") or "")[:120]
            for zn, n in zcs.items():
                if zn not in actual:
                    continue
                if n > 0:
                    claimed_zones.add(zn)
                total = grid["zone_counts"].get(zn, 0)
                a = actual[zn]
                if n > total:
                    items.append({
                        "period": per_disp, "criterion": str(rec.get("criterion") or ""), "zone": zn, "source": sid,
                        "reason": "zone_patch_cell_contradiction",
                        "detail": "구역 전체 칸 수(%d)보다 많은 %d칸을 바꿨다고 적음" % (total, n),
                    })
                elif n > 0 and a == 0:
                    # 실제 최종 패치가 0칸인 구역에서는, 같은 시기·구역에 선행 비영 변화와 명시적 revert_to_now=True 복원 쌍이 모두 실재할 때만 허용
                    if has_delta and revert_by_zone.get(zn, 0) > 0 and non_revert_by_zone.get(zn, 0) > 0:
                        stats["allowedRevertRecords"] += 1
                    else:
                        items.append({
                            "period": per_disp, "criterion": str(rec.get("criterion") or ""), "zone": zn, "source": sid,
                            "reason": "impossible_revert_without_prior_delta",
                            "detail": "이 시기 이 구역의 실제 패치 칸은 0칸인데 선행 비영 변화 및 revert_to_now 쌍 없이 %d칸 변화를 주장함" % n,
                        })
                elif n > a and not has_delta:
                    items.append({
                        "period": per_disp, "criterion": str(rec.get("criterion") or ""), "zone": zn, "source": sid,
                        "reason": "zone_patch_cell_contradiction",
                        "detail": "실제 패치 칸 %d칸보다 많은 %d칸을 바꿨다고 적음(구역 전체 %d칸, max_abs_delta_m > 0.01 없음)" % (a, n, total),
                    })
        for zn in SITE_ZONES:
            if actual[zn] > 0 and zn not in claimed_zones:
                items.append({
                    "period": per_disp, "criterion": "*", "zone": zn, "source": "",
                    "reason": "zone_patch_cell_contradiction",
                    "detail": "실제 패치 칸 %d칸이 있는 구역인데 원장에 how=높이 기록(칸 수 > 0)이 없음" % actual[zn],
                })
            if actual[zn] > 0 and isinstance(union_summary.get(per_disp), dict):
                u_cnt = int((union_summary[per_disp].get(zn) or {}).get("count") or 0)
                if u_cnt < actual[zn]:
                    items.append({
                        "period": per_disp, "criterion": "*", "zone": zn, "source": "",
                        "reason": "zone_patch_cell_contradiction",
                        "detail": "원장 구역 변경 셀 합집합(%d칸)이 실제 최종 패치 칸(%d칸)을 덮지 못함" % (u_cnt, actual[zn]),
                    })
    return items, stats


def _record_matches_period(rec, row_yf, row_yt, row_per_norm):
    rp = _norm_period_str(rec.get("period"))
    if rp and (rp == row_per_norm or rp in ("*", "all", "전체")):
        return True
    ryf, ryt = rec.get("year_from"), rec.get("year_to")
    if isinstance(ryf, int) and isinstance(ryt, int) and isinstance(row_yf, int) and isinstance(row_yt, int):
        return ryf == row_yf and ryt == row_yt
    return False


def _source_text_matches_record(u, rec):
    u_sid = str(u.get("source_id") or "").strip()
    r_sid = str(rec.get("source_id") or rec.get("id") or "").strip()
    u_src = str(u.get("source") or "").strip()
    r_src = str(rec.get("source") or rec.get("label") or "").strip()

    if u_sid and r_sid:
        return u_sid == r_sid
    if r_sid and r_sid in u_src:
        return True
    if u_sid and u_sid in r_src:
        return True
    if u_src and r_src and (r_src in u_src or u_src in r_src):
        return True
    return False


def check_terrain_code_provenance(terrain_file=None, sources_file=None):
    """지형 빌드 코드 실행 원장(terrain_sources_used.json)과 terrain_periods.json 의
    scope=site 행 criteria(how=높이|모양)·basis 일치 여부를 대조해 코드 미실행 허위 사료 기재를 검출한다."""
    tp_path = terrain_file or os.path.join(BASE, "viewer/data/terrain_periods.json")
    if not os.path.exists(tp_path):
        return {"ok": True, "missingLedger": False, "ledgerPath": None, "count": 0, "items": []}

    ledger, ledger_path = _load_terrain_sources_ledger(sources_file=sources_file, terrain_file=tp_path)
    if ledger is None:
        return {
            "ok": False,
            "missingLedger": True,
            "ledgerPath": os.path.relpath(ledger_path, BASE) if ledger_path.startswith(BASE) else ledger_path,
            "count": 1,
            "items": [{
                "period": "*",
                "criterion": "*",
                "zone": "*",
                "source": "",
                "reason": "missing_ledger",
                "detail": "terrain_sources_used.json 코드 실행 원장 파일이 없어 사료 반영 여부를 검증할 수 없음",
            }],
        }

    with open(tp_path, "r", encoding="utf-8") as f:
        tp = json.load(f)

    records = ledger["records"]
    items = []

    for r in tp.get("rows", []):
        if r.get("scope") != "site":
            continue
        yf, yt = r.get("year_from"), r.get("year_to")
        per_disp = _period_from_row(r)
        per_norm = _norm_period_str(per_disp)
        per_recs = [rec for rec in records if _record_matches_period(rec, yf, yt, per_norm)]

        # 1) basis 및 basis_source_ids 검사
        basis_txt = str(r.get("basis") or "").strip()
        if not basis_txt:
            items.append({
                "period": per_disp,
                "criterion": "basis",
                "zone": "*",
                "source": "",
                "reason": "empty_basis",
                "detail": "scope=site 행의 basis 문자열이 비어 있음",
            })

        basis_sids = r.get("basis_source_ids") or r.get("source_ids")
        if isinstance(basis_sids, list):
            for sid in basis_sids:
                matched = [rec for rec in per_recs if str(rec.get("source_id") or rec.get("id") or "") == str(sid)]
                if not matched or max(_record_cells_affected(rec) for rec in matched) <= 0:
                    items.append({
                        "period": per_disp,
                        "criterion": "basis",
                        "zone": "*",
                        "source": str(sid),
                        "reason": "unexecuted_basis_source",
                        "detail": f"basis 에 적힌 source_id({sid})의 해당 시기 cells_affected 가 0 이거나 원장에 없음",
                    })

        # 패치 셀이 있는데 해당 시기 cells_affected > 0 레코드가 전혀 없는 경우
        cells_spec = r.get("cells")
        has_cells = (isinstance(cells_spec, list) and len(cells_spec) > 0) or isinstance(cells_spec, str)
        if has_cells and not any(_record_cells_affected(rec) > 0 for rec in per_recs):
            items.append({
                "period": per_disp,
                "criterion": "*",
                "zone": "*",
                "source": "",
                "reason": "period_no_executed_sources",
                "detail": "격자 셀이 있는 시기 행이나 원장에 cells_affected > 0 레코드가 없음",
            })

        # 2) criteria used(how=높이|모양) 대 원장 대조
        cr = r.get("criteria") or {}
        for crit in TERRAIN_CRITERIA:
            used = (cr.get(crit) or {}).get("used") or []
            for u in used:
                how = u.get("how")
                if how not in ("높이", "모양"):
                    continue
                zone = str(u.get("zone") or "")
                u_sids = u.get("source_ids")
                if isinstance(u_sids, list) and u_sids:
                    for sid in u_sids:
                        cand = [
                            rec for rec in per_recs
                            if str(rec.get("source_id") or rec.get("id") or "") == str(sid)
                            and (not rec.get("criterion") or rec.get("criterion") == crit)
                            and (not rec.get("zone") or rec.get("zone") in (zone, "*", "전체"))
                        ]
                        if not cand or max(_record_cells_affected(rec) for rec in cand) <= 0:
                            items.append({
                                "period": per_disp,
                                "criterion": crit,
                                "zone": zone,
                                "source": str(sid),
                                "reason": "unexecuted_criteria_source",
                                "detail": f"criteria used source_id({sid})의 cells_affected 가 0 이거나 원장에 없음",
                            })
                    continue

                cand = [
                    rec for rec in per_recs
                    if (not rec.get("criterion") or rec.get("criterion") == crit)
                    and (not rec.get("zone") or rec.get("zone") in (zone, "*", "전체"))
                    and _source_text_matches_record(u, rec)
                ]
                if not cand:
                    items.append({
                        "period": per_disp,
                        "criterion": crit,
                        "zone": zone,
                        "source": str(u.get("source") or u.get("source_id") or "")[:120],
                        "reason": "citation_not_in_ledger",
                        "detail": "criteria used(how=" + str(how) + ") 항목이 terrain_sources_used.json 원장에 없음",
                    })
                elif max(_record_cells_affected(rec) for rec in cand) <= 0:
                    items.append({
                        "period": per_disp,
                        "criterion": crit,
                        "zone": zone,
                        "source": str(u.get("source") or u.get("source_id") or "")[:120],
                        "reason": "zero_cells_affected",
                        "detail": "원장에 등재됐으나 해당 시기 cells_affected == 0 인 텍스트 전용 사료임",
                    })

    # 3) 문자열 대조만으로는 원장과 시기 행 양쪽에 함께 넣은 가짜 기록을 잡지 못한다(오류사항 6번) —
    #    격자 실측 차분(|H_period - H_now| > 0.01m)과 원장 변화량 기록을 맞댄다.
    grid = _load_site_grid(tp_path)
    m_items, m_stats = _measured_provenance_items(tp, records, ledger.get("raw"), grid)
    items.extend(m_items)

    by_reason = {}
    for it in items:
        by_reason[it["reason"]] = by_reason.get(it["reason"], 0) + 1

    return {
        "ok": len(items) == 0,
        "missingLedger": False,
        "ledgerPath": os.path.relpath(ledger_path, BASE) if ledger_path.startswith(BASE) else ledger_path,
        "count": len(items),
        "byReason": by_reason,
        "measured": dict(m_stats, gridLoaded=grid is not None),
        "items": items,
    }


def _site_boundary_pairs(grid):
    """병원 터 상자 안 칸과 상하좌우로 붙은 바깥 칸의 쌍. 실제 격자(321×177)에서는 506쌍이다."""
    nx, nz, xs, zs = grid["nx"], grid["nz"], grid["xs"], grid["zs"]
    inside = [[_in_site_xz(xs[i], zs[j]) for i in range(nx)] for j in range(nz)]
    pairs = []
    for j in range(nz):
        for i in range(nx):
            if not inside[j][i]:
                continue
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ii, jj = i + di, j + dj
                if 0 <= ii < nx and 0 <= jj < nz and not inside[jj][ii]:
                    pairs.append((j * nx + i, jj * nx + ii))
    return pairs


def check_terrain_site_boundary(terrain_file=None, threshold_m=2.0, top_n=5):
    """병원 터 상자(x -225～280, z -405～348) 경계 안팎 이웃 칸 쌍에서 시기 합성 땅의 단차가 2023 바탕보다
    threshold_m 넘게 커진 쌍을 센다: |H_p(in) - H_p(out)| - |H_now(in) - H_now(out)| > threshold_m 이면 실패."""
    grid = _load_site_grid(terrain_file)
    if grid is None:
        return {"ok": True, "skipped": "terrain_periods.json 이 없거나 읽지 못함", "years": []}
    tl = grid["tl"]
    bundle = grid["bundle"]
    base = grid["base"]
    pairs = _site_boundary_pairs(grid)
    site_rows = [pr for pr in bundle["patch_rows"] if pr.get("scope") == "site"]
    cand = set()
    for pr in bundle["patch_rows"]:
        if isinstance(pr.get("year_from"), int):
            cand.add(pr["year_from"])
        if isinstance(pr.get("year_to"), int):
            cand.add(pr["year_to"] + 1)
    years_out = []
    total_bad = 0
    worst = 0.0
    for y in sorted(cand):
        matched_site = [pr["row_index"] for pr in site_rows
                        if (pr["year_from"] is None or y >= pr["year_from"]) and (pr["year_to"] is None or y <= pr["year_to"])]
        if not matched_site:
            continue
        h, _w, matched = tl.compose_heights_for_year(bundle, y, return_winners=True)
        bad = []
        mx = 0.0
        for ci, co in pairs:
            excess = abs(h[ci] - h[co]) - abs(base[ci] - base[co])
            if excess > mx:
                mx = excess
            if excess > threshold_m:
                bad.append((excess, ci, co))
        bad.sort(reverse=True)
        nx = grid["nx"]
        top = []
        for excess, ci, co in bad[:top_n]:
            top.append({
                "in_xz": [grid["xs"][ci % nx], grid["zs"][ci // nx]],
                "out_xz": [grid["xs"][co % nx], grid["zs"][co // nx]],
                "H_in": round(h[ci], 2), "H_out": round(h[co], 2),
                "Hnow_in": round(base[ci], 2), "Hnow_out": round(base[co], 2),
                "excessM": round(excess, 2),
            })
        years_out.append({
            "year": y,
            "rows": matched,
            "badPairs": len(bad),
            "maxExcessM": round(mx, 3),
            "worst": top,
        })
        total_bad += len(bad)
        worst = max(worst, mx)
    return {
        "ok": total_bad == 0,
        "thresholdM": threshold_m,
        "pairCount": len(pairs),
        "badPairsTotal": total_bad,
        "maxExcessM": round(worst, 3),
        "years": years_out,
    }


CULVERT_DEFAULT_FILE = os.path.join(BASE, "scripts/terrain_sources/maps_contours_1907_1957.json")
CULVERT_YEARS = ((1960, "4기 1946～1967"), (1973, "5기 1968～1977"))
CULVERT_KEYS = ("culverts_1948_1949", "culvert_drainage_checks_1948_49")


def _find_culvert_vectors(obj):
    """암거 배수선 목록을 찾는다: 최상위 또는 하위 사전의 culverts_1948_1949 · culvert_drainage_checks_1948_49
    (목록이거나 vectors 목록을 가진 사전). 찾은 키 경로와 목록을 돌려준다."""
    stack = [("", obj)]
    while stack:
        path, cur = stack.pop(0)
        if isinstance(cur, dict):
            for k in CULVERT_KEYS:
                if k in cur:
                    v = cur[k]
                    vec = v.get("vectors") if isinstance(v, dict) else v
                    if isinstance(vec, list) and vec:
                        return (path + "." + k).lstrip("."), vec
            for k, v in cur.items():
                if isinstance(v, (dict, list)):
                    stack.append(((path + "." + str(k)).lstrip("."), v))
        elif isinstance(cur, list):
            for i, v in enumerate(cur):
                if isinstance(v, (dict, list)):
                    stack.append(("%s[%d]" % (path, i), v))
    return None, None


def _culvert_endpoints(vec):
    for a, b in (("from_xz", "to_xz"), ("start_xz", "end_xz"), ("from", "to"), ("start", "end")):
        p0, p1 = vec.get(a), vec.get(b)
        if isinstance(p0, (list, tuple)) and isinstance(p1, (list, tuple)) and len(p0) >= 2 and len(p1) >= 2:
            if len(p0) >= 3 and len(p1) >= 3:
                return (float(p0[0]), float(p0[2])), (float(p1[0]), float(p1[2]))
            return (float(p0[0]), float(p0[1])), (float(p1[0]), float(p1[1]))
    return None, None


def check_terrain_culvert_drainage(terrain_file=None, culverts_file=None, min_drop_m=0.05, terrain_cache=None):
    """1948～49 암거 배수선(1957 1:12,500 시트 입력 JSON)마다 4기(1960)·5기(1973) 합성 땅에서
    시점 표고 - 종점 표고 >= min_drop_m(하향 배수, 역류 없음)인지 본다."""
    cf = culverts_file or CULVERT_DEFAULT_FILE
    if not os.path.exists(cf):
        return {"ok": False, "culvertsFile": cf, "reason": "culverts_file_missing", "items": []}
    with open(cf, "r", encoding="utf-8") as f:
        raw = json.load(f)
    key_path, vectors = _find_culvert_vectors(raw)
    rel_cf = os.path.relpath(cf, BASE) if os.path.abspath(cf).startswith(BASE) else cf
    if not vectors:
        return {"ok": False, "culvertsFile": rel_cf, "reason": "culverts_not_found",
                "detail": "culverts_1948_1949 · culvert_drainage_checks_1948_49 키를 찾지 못함", "items": []}
    tc = terrain_cache or _TerrainCache(terrain_file)
    bundle = tc.bundle
    items = []
    skipped = []
    bad = 0
    for year, label in CULVERT_YEARS:
        site_match = []
        if bundle is not None:
            site_match = [pr["row_index"] for pr in bundle["patch_rows"] if pr.get("scope") == "site"
                          and (pr["year_from"] is None or year >= pr["year_from"])
                          and (pr["year_to"] is None or year <= pr["year_to"])]
        if not site_match:
            skipped.append({"year": year, "label": label, "why": "이 해에 맞는 scope=site 시기 행이 땅 파일에 없음"})
            continue
        dem, _ = tc.get_dem(year=year)
        for vec in vectors:
            p0, p1 = _culvert_endpoints(vec)
            name = str(vec.get("name") or vec.get("id") or "")
            if p0 is None:
                items.append({"year": year, "name": name, "ok": False, "reason": "endpoint_missing"})
                bad += 1
                continue
            h0 = tc.sample(dem, p0[0], p0[1])
            h1 = tc.sample(dem, p1[0], p1[1])
            drop = h0 - h1
            ok = drop >= min_drop_m
            if not ok:
                bad += 1
            items.append({
                "year": year,
                "label": label,
                "name": name,
                "from_xz": list(p0),
                "to_xz": list(p1),
                "h_from_m": round(h0, 2),
                "h_to_m": round(h1, 2),
                "drop_m": round(drop, 3),
                "ok": ok,
                "reason": None if ok else "reverse_or_flat_flow",
            })
    return {
        "ok": bad == 0,
        "culvertsFile": rel_cf,
        "culvertsKey": key_path,
        "minDropM": min_drop_m,
        "vectorCount": len(vectors),
        "failCount": bad,
        "skippedYears": skipped,
        "items": items,
    }


_UNSET = object()


def check_map_standards(
    metrics_file=None,
    maps_dir=None,
    app_js_file=_UNSET,
    verify_sha256=True,
    hospital_offsets_file=None,
    anchor_checks_file=None,
    buildings_file=None,
    outer_files=None,
):
    """배경지도 기준(실재·실제 JPEG 크기·용량·원도 밀도/확대 배율·피복률·fallback 사유·등고선 분리·정합 오차·앵커 위치·app.js 매핑)을 검사한다."""
    import map_standards as ms

    m_path = metrics_file or os.path.join(BASE, "viewer/data/map_calibration_metrics.json")
    d_path = maps_dir or os.path.join(BASE, "viewer/assets/maps")
    js_path = os.path.join(BASE, "viewer/js/app.js") if app_js_file is _UNSET else app_js_file
    h_path = hospital_offsets_file or os.path.join(BASE, "viewer/data/map_hospital_offsets.json")
    a_path = anchor_checks_file or os.path.join(BASE, "viewer/data/map_anchor_checks.json")
    return ms.validate_map_standards(
        metrics_file=m_path,
        maps_dir=d_path,
        app_js_file=js_path,
        verify_sha256=verify_sha256,
        hospital_offsets_file=h_path,
        anchor_checks_file=a_path,
        buildings_file=buildings_file,
        outer_files=outer_files,
    )


MASTER_GITIGNORE_START = "# master blends — scripts/blend_export.py가 고침"
MASTER_GITIGNORE_END = "# end master blends"


def check_photo_alignment():
    """사진 정합 기록이 지금 입력과 같은지 본다. 검사 명령이 오류로 멈추면 통과가 아니라 실패로 적는다."""
    import subprocess

    code = ("import sys, json; sys.path.insert(0, 'scripts'); import realign_presets as r; "
            "print(json.dumps(r.check_record(), ensure_ascii=False))")
    # realign_presets.py 는 numpy 가 있는 /usr/bin/python3 로 돌린다.
    py = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable
    r = subprocess.run([py, "-B", "-c", code], cwd=BASE, capture_output=True, text=True, timeout=300)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"ok": False, "issues": [{"reason": "check_crashed", "detail": r.stderr[-600:]}]}


def check_criteria_crosscheck_record(criteria_file=None, record_file=None):
    """블렌더 작업 공통 기준의 지금 판이 기록 파일 판 이력에 「다른 줄과 부딪치는지 본 것」 대조 기록을 갖는지 본다(기준 12절).
    판을 올린 쪽이 같은 것을 정한 절들을 대조하지 않으면 그 판의 이력 행에 이 기록이 없고, 이 검사가 실패한다."""
    import re as _re
    crit = criteria_file or os.path.join(BASE, "블렌더_지시문_합격기준.md")
    rec = record_file or os.path.join(BASE, "블렌더_지시문_합격기준-기록.md")
    out = {"ok": True, "items": []}
    if not (os.path.exists(crit) and os.path.exists(rec)):
        return out
    with open(crit, encoding="utf-8") as f:
        first = f.readline()
    m = _re.search(r"v(\d+\.\d+\.\d+)", first)
    if not m:
        out["ok"] = False
        out["items"].append({"detail": "기준 문서 첫 줄에서 판 번호를 읽지 못함"})
        return out
    ver = m.group(1)
    out["version"] = ver
    row = None
    with open(rec, encoding="utf-8") as f:
        for line in f:
            if line.lstrip().startswith(f"- v{ver} ("):
                row = line
                break
    if row is None:
        out["ok"] = False
        out["items"].append({"version": ver, "detail": "기록 파일 판 이력에 지금 판의 행이 없음(기준 12절)"})
    elif "부딪치는지 본" not in row:
        out["ok"] = False
        out["items"].append({"version": ver, "detail": "판 이력 행에 「다른 줄과 부딪치는지 본 것」 대조 기록이 없음(기준 12절)"})
    elif tuple(int(x) for x in ver.split(".")) >= (6, 0, 0) and "시험 묶음에 돌린" not in row:
        # 기준 12절 「고치는 차례」 2·6번(v6.0.0부터): 고친 기준을 지난 판정에 돌려 본 기록
        out["ok"] = False
        out["items"].append({"version": ver, "detail": "판 이력 행에 「시험 묶음에 돌린 것」 기록이 없음(기준 12절 고치는 차례)"})
    return out


def check_master_blend(master_file=None, root_dir=None, gitignore_file=None):
    """blender/master_models.json 의 각 모델에 원본(.blend) 파일이 존재하고,
    뷰어 GLB의 sha256이 목록에 기록된 마지막 내보내기 값과 일치하며,
    각 원본 파일이 git ls-files 에 등록되어 있고 .gitignore 의 표식 사이 줄이
    목록과 일치하는지 검사한다."""
    rdir = os.path.abspath(root_dir or BASE)
    m_path = master_file or os.path.join(rdir, "blender", "master_models.json")
    rel_mp = os.path.relpath(m_path, rdir) if os.path.commonpath([os.path.abspath(m_path), rdir]) == rdir else m_path
    gi_path = gitignore_file or os.path.join(rdir, ".gitignore")
    rel_gi = os.path.relpath(gi_path, rdir) if os.path.commonpath([os.path.abspath(gi_path), rdir]) == rdir else gi_path

    issues = []
    by_reason = {}

    def add_issue(mid, reason, detail):
        issues.append({"id": mid, "reason": reason, "detail": detail})
        by_reason[reason] = by_reason.get(reason, 0) + 1

    if not os.path.isfile(m_path):
        add_issue("*", "missing_master_list", f"목록 파일 없음: {rel_mp}")
        return {
            "ok": False,
            "masterFile": rel_mp,
            "gitignoreFile": rel_gi,
            "checkedModels": 0,
            "gitTrackedBlends": 0,
            "gitignoreEntries": 0,
            "issueCount": len(issues),
            "byReason": by_reason,
            "issues": issues,
        }

    try:
        with open(m_path, "r", encoding="utf-8") as f:
            doc = json.load(f)
    except Exception as e:
        add_issue("*", "invalid_master_json", f"JSON 읽기 실패: {e}")
        return {
            "ok": False,
            "masterFile": rel_mp,
            "gitignoreFile": rel_gi,
            "checkedModels": 0,
            "gitTrackedBlends": 0,
            "gitignoreEntries": 0,
            "issueCount": len(issues),
            "byReason": by_reason,
            "issues": issues,
        }

    models = doc.get("models")
    if not isinstance(models, dict) or not models:
        add_issue("*", "empty_master_list", "models 항목이 비어 있음")
        return {
            "ok": False,
            "masterFile": rel_mp,
            "gitignoreFile": rel_gi,
            "checkedModels": 0,
            "gitTrackedBlends": 0,
            "gitignoreEntries": 0,
            "issueCount": len(issues),
            "byReason": by_reason,
            "issues": issues,
        }

    def _file_sha256(path):
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    expected_blend_by_id = {}
    for mid in sorted(models):
        entry = models[mid] if isinstance(models[mid], dict) else {}
        blend_rel = entry.get("blend")
        glb_rel = entry.get("glb")
        expected_sha = entry.get("glbSha256")

        if not blend_rel:
            add_issue(mid, "missing_blend_path", "blend 경로 미기재")
        else:
            norm_blend = blend_rel.replace("\\", "/")
            expected_blend_by_id[mid] = norm_blend
            bp = blend_rel if os.path.isabs(blend_rel) else os.path.join(rdir, blend_rel)
            if not os.path.isfile(bp) or os.path.getsize(bp) == 0:
                add_issue(mid, "missing_blend", f"원본 파일 없음: {blend_rel}")

        if not glb_rel:
            add_issue(mid, "missing_glb_path", "glb 경로 미기재")
        else:
            gp = glb_rel if os.path.isabs(glb_rel) else os.path.join(rdir, glb_rel)
            if not os.path.isfile(gp):
                add_issue(mid, "missing_glb", f"뷰어 GLB 없음: {glb_rel}")
            elif not expected_sha or not isinstance(expected_sha, str):
                add_issue(mid, "missing_sha256", "glbSha256 미기재")
            else:
                actual_sha = _file_sha256(gp)
                if actual_sha != expected_sha:
                    add_issue(
                        mid,
                        "glb_sha256_mismatch",
                        f"{glb_rel} sha256 불일치 (목록={expected_sha[:12]}, 실제={actual_sha[:12]})",
                    )

    # 1) git ls-files 추적 여부 검사
    git_tracked_master = 0
    if expected_blend_by_id:
        dirs = sorted({os.path.dirname(p) or "." for p in expected_blend_by_id.values() if not os.path.isabs(p)})
        git_cmd = ["git", "-C", rdir, "ls-files", "-z"] + (["--", *dirs] if dirs else [])
        proc = subprocess.run(git_cmd, capture_output=True, check=False)
        if proc.returncode != 0:
            err_txt = proc.stderr.decode("utf-8", "replace").strip()
            add_issue("*", "git_ls_files_failed", f"git ls-files 실행 실패: {err_txt}")
        else:
            tracked = {p for p in proc.stdout.decode("utf-8", "replace").split("\0") if p}
            for mid, norm_blend in expected_blend_by_id.items():
                if norm_blend not in tracked:
                    add_issue(mid, "untracked_blend", f"git ls-files에 없음: {norm_blend}")
                else:
                    git_tracked_master += 1

    # 2) .gitignore 표식 사이 줄 일치 검사
    gitignore_entry_count = 0
    if not os.path.isfile(gi_path):
        add_issue("*", "missing_gitignore", f".gitignore 없음: {rel_gi}")
    else:
        with open(gi_path, "r", encoding="utf-8") as gf:
            gi_lines = gf.read().splitlines()
        base_idxs = [i for i, ln in enumerate(gi_lines) if ln.strip() == "blender/*.blend"]
        start_idxs = [i for i, ln in enumerate(gi_lines) if ln.strip() == MASTER_GITIGNORE_START]
        end_idxs = [i for i, ln in enumerate(gi_lines) if ln.strip() == MASTER_GITIGNORE_END]

        if not base_idxs:
            add_issue("*", "missing_gitignore_base_rule", ".gitignore 에 'blender/*.blend' 줄이 없음")

        if len(start_idxs) != 1 or len(end_idxs) != 1 or start_idxs[0] >= end_idxs[0]:
            add_issue(
                "*",
                "invalid_gitignore_markers",
                f".gitignore 표식 주석이 없거나 짝이 맞지 않음 (start={start_idxs}, end={end_idxs})",
            )
        else:
            if base_idxs and base_idxs[0] > start_idxs[0]:
                add_issue("*", "gitignore_base_rule_order", "'blender/*.blend' 줄이 표식 주석보다 뒤에 있음")
            raw_block = gi_lines[start_idxs[0] + 1 : end_idxs[0]]
            actual_entries = []
            seen_entries = set()
            for ln in raw_block:
                s = ln.strip()
                if not s:
                    add_issue("*", "blank_gitignore_entry", ".gitignore 표식 사이에 빈 줄이 있음")
                    continue
                if s in seen_entries:
                    add_issue("*", "duplicate_gitignore_entry", f".gitignore 표식 사이에 중복 줄 있음: {s}")
                seen_entries.add(s)
                actual_entries.append(s)
            gitignore_entry_count = len(actual_entries)

            expected_line_set = {f"!{p}" for p in expected_blend_by_id.values()}
            for mid, norm_blend in expected_blend_by_id.items():
                exp_line = f"!{norm_blend}"
                if exp_line not in seen_entries:
                    add_issue(mid, "missing_gitignore_entry", f".gitignore 표식 사이에 없음: {exp_line}")
            for s in actual_entries:
                if s not in expected_line_set:
                    add_issue("*", "extra_gitignore_entry", f".gitignore 표식 사이에 목록 밖 줄 있음: {s}")

    return {
        "ok": len(issues) == 0,
        "masterFile": rel_mp,
        "gitignoreFile": rel_gi,
        "checkedModels": len(models),
        "gitTrackedBlends": git_tracked_master,
        "gitignoreEntries": gitignore_entry_count,
        "issueCount": len(issues),
        "byReason": by_reason,
        "issues": issues,
    }


# 시대 번호 → 뷰어가 그 시대 화면에 그리는 3D 길(viewer/js/app.js 의 시대별 기본 길과 같다)
ROAD_KEY_BY_ERA = {0: "roadsEra0", 1: "roadsEra1", 2: "roadsEra2", 3: "roadsEra3", 4: "roads1951", 5: "roads1970", 6: "roadsEra6", 7: "roads"}
# 세부 시점마다 다른 지도를 까는 시대의 길(viewer/js/app.js 의 ERA_SUB_DEFAULT_MAP 과 같다)
ROAD_KEYS_BY_SUB_YEAR = {2: {1916: "roads1913", 1923: "roads1922", 1925: "roads1922"}}
ROAD_OVERLAP_FAIL = 0.5   # 기준선에 적힌 건물은 이 값 이상이면서 적힌 값보다 0.1 넘게 늘면 실패
ROAD_OVERLAP_LIST = 0.2   # 이 값부터 목록에 적고, 기준선에 없는 건물은 이 값부터 실패
BUILDING_OVERLAP_LIST = 0.2   # 같은 시대·같은 해에 보이는 두 건물 평면이 작은 쪽 평면의 이 비율부터 겹치면 목록에 적고, 기준선에 없으면 실패


def _plan_on_road_fraction(plan, roads, step=0.5):
    """건물 평면 안의 점(0.5 m 격자) 가운데 길 띠(가운데 선에서 폭의 절반) 안에 든 점의 비율."""
    import math
    xs = [q[0] for q in plan]; zs = [q[1] for q in plan]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    near = []
    for r in roads or []:
        pts = r.get("pts") or []
        hw = max(float(r.get("width") or 3.0), 0.5) / 2.0
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            if max(a[0], b[0]) < x0 - hw or min(a[0], b[0]) > x1 + hw or max(a[1], b[1]) < z0 - hw or min(a[1], b[1]) > z1 + hw:
                continue
            near.append((a, b, hw, r.get("id")))
    if not near:
        return 0.0, 0, None
    n = hit = 0
    who = {}
    x = x0 + step / 2
    while x < x1:
        z = z0 + step / 2
        while z < z1:
            inside = False
            m = len(plan)
            for i in range(m):
                ax, az = plan[i]; bx, bz = plan[(i + 1) % m]
                if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
                    inside = not inside
            if inside:
                n += 1
                for a, b, hw, rid in near:
                    dx, dz = b[0] - a[0], b[1] - a[1]
                    L = dx * dx + dz * dz
                    t = 0.0 if L == 0 else max(0.0, min(1.0, ((x - a[0]) * dx + (z - a[1]) * dz) / L))
                    if math.hypot(x - a[0] - t * dx, z - a[1] - t * dz) <= hw:
                        hit += 1
                        who[rid] = who.get(rid, 0) + 1
                        break
            z += step
        x += step
    return (hit / n if n else 0.0), n, (max(who, key=who.get) if who else None)


def check_building_on_road(buildings_file=None, vectors_file=None, baseline_file=None):
    """배경(context)이 아닌 건물의 평면이 그 시대 3D 길 위에 놓였는지 본다
    (2026-12-19 사용자 말씀 — 1908 정문이 큰길 한가운데에 놓인 채 판정까지 간 일).
    지금 있는 겹침은 viewer/data/road_overlap_baseline.json 에 적혀 있고, 거기 없는 건물이
    평면의 20% 넘게 길 위에 놓이거나 적힌 건물이 적힌 값보다 0.1 넘게 늘면 실패다(2026-12-19 사용자 지적 —
    폭이 좁은 정문·담은 길 한가운데를 가로질러도 평면의 절반을 넘지 않아 3기 정문이 36%로 통과한 일).
    기준선은 사용자 말씀으로만 고친다."""
    b_file = buildings_file or os.path.join(BASE, "viewer/data/buildings.json")
    v_file = vectors_file or os.path.join(os.path.dirname(os.path.abspath(b_file)), "vectors.json")
    bl_file = baseline_file or os.path.join(os.path.dirname(os.path.abspath(b_file)), "road_overlap_baseline.json")
    try:
        with open(b_file, encoding="utf-8") as f:
            bs = json.load(f)
        with open(v_file, encoding="utf-8") as f:
            vec = json.load(f)
    except (OSError, ValueError):
        return {"count": 0, "skipped": "건물 자료나 길 자료를 읽지 못함", "items": [], "listed": []}
    try:
        with open(bl_file, encoding="utf-8") as f:
            base = {(r["id"], int(r["era"])): float(r["fraction"]) for r in json.load(f).get("items", [])}
    except (OSError, ValueError, KeyError):
        base = {}
    listed, items = [], []
    for b in bs:
        plan = b.get("plan") or []
        if b.get("category") == "context" or len(plan) < 3:
            continue
        # 문은 자기 진입로가 가운데를 지나간다. 건물 자료의 ownRoads 에 적힌 길만 빼고 본다(2026-12-22 사용자 말씀)
        own = set(b.get("ownRoads") or [])
        for e in b.get("eras") or []:
            # 세부 시점마다 까는 지도가 다르면(ROAD_KEYS_BY_SUB_YEAR) 그 건물이 보이는 시점의 길로 보고, 가장 많이 겹친 값을 쓴다
            rng = (b.get("eraYearRange") or {}).get(str(e)) or [float("-inf"), float("inf")]
            keys = [k for y, k in ROAD_KEYS_BY_SUB_YEAR.get(e, {}).items() if rng[0] <= y <= rng[1]] or [ROAD_KEY_BY_ERA.get(e, "")]
            frac, n, rid = max((_plan_on_road_fraction(plan, [r for r in vec.get(k, []) if r.get("id") not in own]) for k in dict.fromkeys(keys)), key=lambda t: t[0])
            if n < 8 or frac < ROAD_OVERLAP_LIST:
                continue
            row = {"id": b["id"], "era": e, "fraction": round(frac, 2), "road": rid}
            listed.append(row)
            was = base.get((b["id"], e))
            if (was is None and frac >= ROAD_OVERLAP_LIST) or (was is not None and frac > was + 0.1 and frac >= ROAD_OVERLAP_FAIL):
                items.append(dict(row, reason="plan_on_road", was=was,
                                  detail=f"평면의 {frac:.0%}가 {e}기 길({rid}) 위에 놓임"))
    return {"count": len(items), "items": items, "listed": listed, "baselineFile": os.path.relpath(bl_file, BASE) if os.path.exists(bl_file) else None}


def check_roads_continue(vectors_file=None):
    """부분만 그린 지도(도엽 바깥에 다른 지도를 깐 것)에서 길이 도엽 가장자리나 빈 터에서 끊겼는지 본다
    (2026-12-22 사용자 지적 — 2기 1913 지적원도의 길이 병원 터에서 없어진 일. 도엽 안의 길을 잘라 내기만 하고,
    단위 검사가 병원 터 안에 길이 없을 것을 요구하고 있었다).
    길의 끝점에 다른 길이 닿지 않는데, 같은 시대의 다른 지도에는 그 끝을 지나 앞으로 이어지는 길이 있으면 실패다."""
    import math
    v_file = vectors_file or os.path.join(BASE, "viewer/data/vectors.json")
    with open(v_file, encoding="utf-8") as f:
        vec = json.load(f)
    def dense(rs):
        out = []
        for r in rs:
            for (x, z), (u, v) in zip(r["pts"], r["pts"][1:]):
                n = max(1, int(math.dist((x, z), (u, v)) / 3))
                out += [(x + (u - x) * t / n, z + (v - z) * t / n, r["id"]) for t in range(n + 1)]
        return out
    items = []
    for key, others in {"roads1913": ["roads1922", "roadsEra2"], "roadsEra2": ["roads1922"]}.items():
        mine = dense(vec.get(key) or [])
        for okey in others:
            by = {}
            for x, z, i in dense(vec.get(okey) or []):
                by.setdefault(i, []).append((x, z))
            for r in vec.get(key) or []:
                for p, q in ((r["pts"][0], r["pts"][1]), (r["pts"][-1], r["pts"][-2])):
                    if abs(p[0]) > 430 or abs(p[1]) > 400 or any(i != r["id"] and math.dist(p, (x, z)) < 12 for x, z, i in mine):
                        continue
                    L = math.dist(p, q) or 1.0
                    for oid, pts in by.items():
                        if min(math.dist(p, c) for c in pts) > 7:
                            continue
                        ahead = [c for c in pts if 22 < math.dist(p, c) < 34 and ((c[0] - p[0]) * (p[0] - q[0]) + (c[1] - p[1]) * (p[1] - q[1])) > 0.7 * math.dist(p, c) * L]
                        if ahead and all(min(math.dist(c, (x, z)) for x, z, _ in mine) > 12 for c in ahead):
                            items.append({"roads": key, "road": r["id"], "end": [round(p[0]), round(p[1])], "continuesIn": f"{okey}:{oid}",
                                          "reason": "road_cut", "detail": f"{r['id']} 이 {[round(p[0]), round(p[1])]} 에서 끊김 — {oid} 는 더 이어짐"})
                            break
    return {"count": len(items), "items": items}


def check_roads_fit_map(js_file=None, roads_dir=None, maps_dir=None):
    """시대별 기본 지도에 얹는 3D 도로가 지금 깔린 그 지도 그림에 맞춘 것인지 본다(2026-12-22 사용자 지적 —
    5기가 1970 지도 위에 1968 지도의 길을 쓰던 일). 길이 지도 선과 겹치는지는 이 검사가 아니라 겹친 그림을 열어 본다.
    도로 JSON의 fittedMap 이 그 시대 기본 지도와 다르거나, 지도 그림이 도로를 맞춘 뒤에 바뀌었으면 실패다.
    6·7기 지도는 도로 자료(vectors.json)로 그린 것이어서 보지 않는다. 비교 지도는 적기만 한다."""
    import hashlib
    js = js_file or os.path.join(BASE, "viewer/js/app.js")
    rd = roads_dir or os.path.join(BASE, "scripts/early_roads")
    md = maps_dir or os.path.join(BASE, "viewer/assets/maps")
    with open(js, encoding="utf-8") as f:
        src = f.read()
    def table(name):
        m = re.search(r"const %s = \{(.*?)\};" % name, src, re.S)
        return dict(re.findall(r"'?([\w]+)'?\s*:\s*'([^']+)'", m.group(1))) if m else {}
    era_map, key_by_map = table("ERA_DEFAULT_MAP"), table("ROAD_KEY_BY_MAP")
    m = re.search(r"const ERA_SUB_DEFAULT_MAP = \{(.*?)\n\};", src, re.S)
    sub_maps = set(re.findall(r"'([^']+)'", m.group(1))) if m else set()
    file_by_key = {"era0": "1906", "era1": "1908", "map1913": "1913", "era2": "1916", "map1922": "1922", "era3": "1937",
                   "map1936": "1936", "map1946": "1946", "map1951": "1951", "map1968": "1968", "map1970": "1970"}
    items, listed = [], []
    for layer, key in key_by_map.items():
        eras = [e for e, m in era_map.items() if m == layer] + ([2] if layer in sub_maps else [])
        tag = file_by_key.get(key)
        if tag is None:
            if eras and key not in ("era6", "modern"):
                items.append({"map": layer, "eras": eras, "reason": "road_key_unknown", "detail": f"도로 키 {key} 의 도로 JSON을 모름"})
            continue
        try:
            with open(os.path.join(rd, f"roads_{tag}.json"), encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        reason = None
        if d.get("fittedMap") != f"map_{layer}.jpg":
            reason, detail = "road_from_other_map", f"도로 roads_{tag}.json 은 {d.get('fittedMap') or '맞춘 기록 없음'} 에 맞춘 것"
        else:
            with open(os.path.join(md, f"map_{layer}.jpg"), "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() != d.get("fittedMapSha256"):
                    reason, detail = "map_changed_after_fit", f"map_{layer}.jpg 가 도로를 맞춘 뒤에 바뀜 — fit_to_map.py 로 다시 맞춘다"
        if reason:
            (items if eras else listed).append({"map": layer, "eras": eras, "reason": reason, "detail": detail})
    return {"count": len(items), "items": items, "listed": listed}


def _era_years(b, era):
    """그 시대 화면에서 건물이 보이는 해의 범위. eraYearRange 가 없으면 시대 전체로 본다."""
    rng = (b.get("eraYearRange") or {}).get(str(era))
    if rng and len(rng) == 2:
        return float(rng[0]), float(rng[1])
    return float("-inf"), float("inf")


def _point_in_plan(x, z, plan):
    inside = False
    m = len(plan)
    for i in range(m):
        ax, az = plan[i]; bx, bz = plan[(i + 1) % m]
        if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
            inside = not inside
    return inside


def _plan_overlap_fraction(small, large):
    """작은 평면 안의 점(가로세로 30칸 격자, 최소 0.25 m) 가운데 큰 평면 안에도 든 점의 비율."""
    sx = [q[0] for q in small]; sz = [q[1] for q in small]
    step = max(0.25, min(max(sx) - min(sx), max(sz) - min(sz)) / 30.0)
    n = hit = 0
    x = min(sx) + step / 2
    while x < max(sx):
        z = min(sz) + step / 2
        while z < max(sz):
            if _point_in_plan(x, z, small):
                n += 1
                if _point_in_plan(x, z, large):
                    hit += 1
            z += step
        x += step
    return (hit / n) if n else 0.0


def list_loosened_anchor_limits(checks_file=None):
    """기준 건물의 거리 한도를 지도별로 늘려 둔 곳과 지금 거리를 적는다(실패로 치지 않고 알리기만 한다)
    (2026-12-22 사용자 지적 — 구 공업전습소 본관을 바로 뒤의 다른 건물 자리에 둔 채, 지도마다 난 16～18m 어긋남을 한도를 늘려 통과시킨 일.
    그 자리를 믿고 지도와 이웃 건물까지 어긋나게 맞췄다). 한 건물의 한도를 지도 3장 넘게 늘려 두었으면
    지도를 고치기 전에 그 건물의 좌표부터 정사영상의 지붕 모양과 배치도에 겹쳐 본다."""
    try:
        import map_standards as ms
        with open(checks_file or os.path.join(BASE, "viewer/data/map_anchor_checks.json"), encoding="utf-8") as f:
            layers = json.load(f)["layers"]
    except (ImportError, OSError, ValueError, KeyError):
        return {}
    out = {}
    for (layer, key), o in ms.ANCHOR_OFFSET_LIMIT_OVERRIDES.items():
        now = ((layers.get(layer) or {}).get("anchors") or {}).get(key) or {}
        out.setdefault(key, []).append({"map": layer, "limitM": o["limitM"], "offsetM": now.get("offsetM")})
    return {k: v for k, v in out.items() if len(v) >= 3}


def check_building_overlap(buildings_file=None, baseline_file=None):
    """배경(context)이 아닌 두 건물이 같은 시대·같은 해의 화면에서 평면이 겹치는지 본다
    (2026-12-19 사용자 지적 — 2기 정문이 남서측 시료병실 안에 95% 묻혀 화면에 안 보였는데 검사가 통과한 일.
    기준 문서 5-1의 10번 「이웃」을 이 검사가 본다고 적혀 있었지만 건물끼리의 겹침은 보지 않았다).
    지금 있는 겹침은 viewer/data/building_overlap_baseline.json 에 적혀 있고, 거기 없는 짝이
    작은 쪽 평면의 20% 넘게 겹치거나 적힌 짝이 적힌 값보다 0.1 넘게 늘면 실패다. 기준선은 사용자 말씀으로만 고친다."""
    b_file = buildings_file or os.path.join(BASE, "viewer/data/buildings.json")
    bl_file = baseline_file or os.path.join(os.path.dirname(os.path.abspath(b_file)), "building_overlap_baseline.json")
    try:
        with open(b_file, encoding="utf-8") as f:
            bs = json.load(f)
    except (OSError, ValueError):
        return {"count": 0, "skipped": "건물 자료를 읽지 못함", "items": [], "listed": []}
    try:
        with open(bl_file, encoding="utf-8") as f:
            base = {(r["a"], r["b"], int(r["era"])): float(r["fraction"]) for r in json.load(f).get("items", [])}
    except (OSError, ValueError, KeyError):
        base = {}
    rows = []
    for b in bs:
        plan = b.get("plan") or []
        if b.get("category") == "context" or len(plan) < 3:
            continue
        xs = [q[0] for q in plan]; zs = [q[1] for q in plan]
        rows.append((b, plan, (min(xs), max(xs), min(zs), max(zs)), (max(xs) - min(xs)) * (max(zs) - min(zs))))
    listed, items = [], []
    for i, (a, pa, ba, aa) in enumerate(rows):
        for (c, pc, bc, ac) in rows[i + 1:]:
            if ba[0] >= bc[1] or bc[0] >= ba[1] or ba[2] >= bc[3] or bc[2] >= ba[3]:
                continue
            eras = sorted(set(a.get("eras") or []) & set(c.get("eras") or []))
            eras = [e for e in eras if _era_years(a, e)[0] <= _era_years(c, e)[1] and _era_years(c, e)[0] <= _era_years(a, e)[1]]
            if not eras:
                continue
            small, large = (pa, pc) if aa <= ac else (pc, pa)
            frac = _plan_overlap_fraction(small, large)
            if frac < BUILDING_OVERLAP_LIST:
                continue
            ida, idc = sorted([a["id"], c["id"]])
            for e in eras:
                row = {"a": ida, "b": idc, "era": e, "fraction": round(frac, 2)}
                listed.append(row)
                was = base.get((ida, idc, e))
                if was is None or frac > was + 0.1:
                    items.append(dict(row, reason="plan_overlap", was=was,
                                      detail=f"{e}기 화면에서 작은 쪽 평면의 {frac:.0%}가 다른 건물 평면과 겹침"))
    return {"count": len(items), "items": items, "listed": listed, "baselineFile": os.path.relpath(bl_file, BASE) if os.path.exists(bl_file) else None}


def _label_core(name):
    """이름표 글자에서 괄호 안 한자·설명, 띄어쓰기, 앞의 궁 이름을 뺀 것. 같은 곳을 가리키는 이름표를 견주는 데 쓴다."""
    import re
    t = re.sub(r"\(.*?\)", "", str(name or ""))
    t = re.sub(r"\s+", "", t)
    return re.sub(r"^(창경궁|창경원)", "", t)


def check_duplicate_labels(buildings_file=None, vectors_file=None, radius_m=120.0):
    """같은 이름표가 같은 곳에 두 번 뜨는지 본다(2026-12-19 사용자 지적 — 홍화문 건물 이름표와
    지명 이름표 「홍화문(弘化門)」이 한 화면에 함께 뜬 일).
    ① 지명 이름표(vectors.json 의 roadLabels*)와 건물 이름표(배경 아닌 건물, noLabel 아님)가 같은 이름으로 radius_m 안에 있으면 실패,
    ② 같은 시대에 보이는 두 건물이 같은 이름표로 radius_m 안에 있으면 실패."""
    import math
    b_file = buildings_file or os.path.join(BASE, "viewer/data/buildings.json")
    v_file = vectors_file or os.path.join(os.path.dirname(os.path.abspath(b_file)), "vectors.json")
    try:
        with open(b_file, encoding="utf-8") as f:
            bs = json.load(f)
        with open(v_file, encoding="utf-8") as f:
            vec = json.load(f)
    except (OSError, ValueError):
        return {"count": 0, "skipped": "건물 자료나 길 자료를 읽지 못함", "items": []}
    lab = [b for b in bs if b.get("category") != "context" and not b.get("noLabel")
           and not str(b.get("name", "")).startswith("주변 건물") and b.get("center")]
    items = []
    for key, arr in vec.items():
        if "abel" not in key or not isinstance(arr, list):
            continue
        for r in arr:
            core = _label_core(r.get("name"))
            if not core or not r.get("pos"):
                continue
            for b in lab:
                if _label_core(str(b["name"]).split(" (")[0]) == core and math.dist(r["pos"], b["center"]) < radius_m:
                    items.append({"reason": "place_label_duplicates_building", "layer": key, "label": r.get("id"),
                                  "text": r.get("name"), "building": b["id"], "detail": f"{key} 의 「{r.get('name')}」와 건물 「{b['name']}」 이름표가 {math.dist(r['pos'], b['center']):.0f} m 안에 함께 뜸"})
    for i, a in enumerate(lab):
        ca = _label_core(str(a["name"]).split(" (")[0])
        for c in lab[i + 1:]:
            if ca != _label_core(str(c["name"]).split(" (")[0]):
                continue
            eras = sorted(set(a.get("eras") or []) & set(c.get("eras") or []))
            if eras and math.dist(a["center"], c["center"]) < radius_m:
                items.append({"reason": "building_label_duplicate", "a": a["id"], "b": c["id"], "text": a["name"], "eras": eras,
                              "detail": f"「{a['name']}」 이름표가 {eras}기 화면에 두 번 뜸({a['id']}, {c['id']})"})
    return {"count": len(items), "items": items}



def run(
    extra_glbs=(),
    terrain_file=None,
    buildings_file=None,
    manifest_file=None,
    presets_file=None,
    plinth_baselines_file=None,
    terrain_sources_file=None,
    allow_missing_provenance=False,
    landmarks_file=None,
    culverts_file=None,
    map_metrics_file=None,
    maps_dir=None,
    app_js_file=_UNSET,
    hospital_offsets_file=None,
    anchor_checks_file=None,
    outer_files=None,
    master_models_file=None,
    master_root=None,
    master_gitignore_file=None,
):
    import check_era_consistency as era
    import apply_years_and_grades as ay
    import check_glb_coplanar as cg

    b_file = buildings_file or ay.BUILDINGS
    m_file = manifest_file or ay.MANIFEST

    out = {"era": {k: len(v) for k, v in era.run(b_file, m_file).items() if v}, "coplanar": {}}
    import model_swap as _mswap
    from pathlib import Path as _Path

    _node_mod = None
    with tempfile.TemporaryDirectory(prefix="check_after_draco_") as _draco_tmp:
        for idx, rel in enumerate(list(DEFAULT_GLBS) + list(extra_glbs)):
            p = rel if os.path.isabs(rel) else os.path.join(BASE, rel)
            if os.path.exists(p):
                check_path = p
                if _mswap._is_draco_glb(p):
                    if _node_mod is None:
                        import optimize_non_context_glbs as _opt
                        _node_mod = _opt.resolve_gltf_node_modules(_Path(master_root or BASE))
                    raw_p = os.path.join(_draco_tmp, f"{idx}_{os.path.basename(p)}")
                    _mswap._decompress_draco_to_raw(p, raw_p, _node_mod)
                    check_path = raw_p
                r = cg.check_gate(check_path)
                if not r["ok"]:
                    key = os.path.relpath(p, BASE) if os.path.commonpath([os.path.abspath(p), BASE]) == BASE else p
                    out["coplanar"][key] = {"major": len(r["major"]), "upperRoof": len(r["upperRoof"])}
    out["ok"] = not out["era"] and not out["coplanar"]

    tc_cache = _TerrainCache(terrain_file)

    bad = check_photo_years(presets_file=presets_file)
    if bad:
        out["photoYears"] = bad
        out["ok"] = False

    bad_hb = check_photo_height_basis(presets_file=presets_file, terrain_file=terrain_file, terrain_cache=tc_cache)
    if bad_hb:
        out["photoHeightBasis"] = bad_hb
        out["ok"] = False

    drifts = check_preset_terrain_drift(
        path=terrain_file, threshold_m=0.30, presets_file=presets_file, terrain_cache=tc_cache
    )
    if drifts:
        out["presetTerrainDrift"] = {"count": len(drifts), "thresholdM": 0.30, "items": drifts}
        out["ok"] = False

    occ = check_preset_sightlines(
        presets_file=presets_file,
        buildings_file=b_file,
        terrain_file=terrain_file,
        terrain_cache=tc_cache,
        manifest_file=m_file,
    )
    if occ:
        out["presetSightlineOcclusion"] = {"count": len(occ), "items": occ}
        out["ok"] = False

    mesh_occ = check_preset_mesh_and_deck_occlusion(
        presets_file=presets_file,
        buildings_file=b_file,
        manifest_file=m_file,
        terrain_file=terrain_file,
        terrain_cache=tc_cache,
    )
    if mesh_occ:
        out["presetMeshOrDeckOcclusion"] = {"count": len(mesh_occ), "items": mesh_occ}
        out["ok"] = False

    lm_chk = check_landmarks_multi_era(
        landmarks_file=landmarks_file,
        buildings_file=b_file,
        manifest_file=m_file,
        terrain_file=terrain_file,
        terrain_cache=tc_cache,
        threshold_m=0.08,
    )
    if lm_chk["count"] > 0:
        out["landmarksMultiEra"] = lm_chk
        out["ok"] = False

    bg = check_building_grounding(
        buildings_file=b_file,
        manifest_file=m_file,
        terrain_file=terrain_file,
        plinth_baselines_file=plinth_baselines_file,
        terrain_cache=tc_cache,
    )
    if bg["count"] > 0:
        out["buildingGrounding"] = bg
        out["ok"] = False

    br = check_building_on_road(buildings_file=b_file)
    if br["count"] > 0:
        out["buildingOnRoad"] = {"count": br["count"], "items": br["items"]}
        out["ok"] = False

    la = list_loosened_anchor_limits()
    if la:
        out["loosenedAnchorLimits"] = la

    # 커밋하지 않아 다른 작업 폴더에 적용되지 않은 공통 규칙·기준 문서. 적기만 하고 실패로 세지 않는다(기준문서/목록.md 1절).
    sp = list_shared_pending()
    if sp:
        out["sharedPending"] = {"infoOnly": True, "detail": "커밋 전이어서 다른 작업 폴더에는 아직 없는 공통 파일", "folders": sp}

    rc = check_roads_continue()
    if rc["count"] > 0:
        out["roadsContinue"] = {"count": rc["count"], "items": rc["items"]}
        out["ok"] = False

    rf = check_roads_fit_map()
    if rf["count"] > 0:
        out["roadsFitMap"] = {"count": rf["count"], "items": rf["items"]}
        out["ok"] = False

    bo = check_building_overlap(buildings_file=b_file)
    if bo["count"] > 0:
        out["buildingOverlap"] = {"count": bo["count"], "items": bo["items"]}
        out["ok"] = False

    dl = check_duplicate_labels(buildings_file=b_file)
    if dl["count"] > 0:
        out["duplicateLabels"] = {"count": dl["count"], "items": dl["items"]}
        out["ok"] = False

    tc = check_terrain_criteria(terrain_file)
    if tc["flagged"]:
        out["terrainCriteria"] = {
            "flagged": len(tc["flagged"]),
            "byKind": tc["byKind"],
            "table": "python3 scripts/check_after_change.py --terrain-table",
        }
        out["ok"] = False

    bad_ns = check_terrain_non_site_rows(terrain_file)
    if bad_ns:
        out["terrainPatchRows"] = bad_ns
        out["ok"] = False

    prov = check_terrain_code_provenance(terrain_file=terrain_file, sources_file=terrain_sources_file)
    if not prov["ok"]:
        if prov["missingLedger"] and allow_missing_provenance:
            out["terrainProvenanceWarning"] = prov["items"][0]["detail"]
        else:
            out["terrainFakeCitations"] = prov
            out["ok"] = False

    # 병원 터 상자 경계 안팎 이웃 칸 단차(오류사항 8번) — 2023 바탕보다 2.0m 넘게 커진 쌍이 있으면 실패
    sb = check_terrain_site_boundary(terrain_file=terrain_file, threshold_m=2.0)
    out["terrainSiteBoundary"] = sb
    if not sb["ok"]:
        out["ok"] = False

    # 1948～49 암거 배수선 4기(1960)·5기(1973) 하향 배수(오류사항 4번) — 시점 - 종점 < 0.05m 이면 실패
    cd = check_terrain_culvert_drainage(terrain_file=terrain_file, culverts_file=culverts_file, min_drop_m=0.05, terrain_cache=tc_cache)
    out["terrainCulvertDrainage"] = cd
    if not cd["ok"]:
        out["ok"] = False

    # 0~7기 배경지도 선정·해상도·피복률·정합·앵커 위치·app.js 매핑 상시 검사
    ms_res = check_map_standards(
        metrics_file=map_metrics_file,
        maps_dir=maps_dir,
        app_js_file=app_js_file,
        hospital_offsets_file=hospital_offsets_file,
        anchor_checks_file=anchor_checks_file,
        outer_files=outer_files,
    )
    out["mapStandards"] = ms_res
    if not ms_res["ok"]:
        out["ok"] = False

    # 배경지도 기준 문서의 원칙마다 검사가 짝지어져 있고 실제로 걸리는지(2026-12-17 사용자 지시)
    import map_standards as _ms
    pb = _ms.check_principle_bindings(
        metrics_file=map_metrics_file,
        maps_dir=maps_dir,
        app_js_file=None if app_js_file is _UNSET else app_js_file,
        hospital_offsets_file=hospital_offsets_file,
        anchor_checks_file=anchor_checks_file,
        outer_files=outer_files,
    )
    out["mapPrinciples"] = pb
    if not pb["ok"]:
        out["ok"] = False

    # 손으로 만든 모델의 블렌더 원본(.blend) 실재·git 추적·.gitignore·뷰어 GLB sha256 일치 검사(2026-12-17 사용자 지시)
    mb = check_master_blend(
        master_file=master_models_file,
        root_dir=master_root,
        gitignore_file=master_gitignore_file,
    )
    out["masterBlend"] = mb
    if not mb["ok"]:
        out["ok"] = False

    # 공통 기준의 지금 판에 12절의 대조 기록(「다른 줄과 부딪치는지 본 것」)이 있는지(2026-12-20 사용자 말씀 「대조 의무 넣어」)
    cc = check_criteria_crosscheck_record()
    out["criteriaCrosscheck"] = cc
    if not cc["ok"]:
        out["ok"] = False

    # 사진 정합 기록(scripts/photo_points/gate_record.json) — 정합점·특징점·땅·카메라를 고치고 정합 검사를 돌리지 않았거나
    # 통과하던 사진이 불통과가 되면 실패한다. 맞지 않는 사진은 수와 이름을 적는다(2026-12-18 사용자 지시).
    # 다른 파일로 바꿔 넣어 돌리는 시험에서는 저장소의 정합 기록과 견줄 수 없으므로 건너뛴다.
    if not any((terrain_file, buildings_file, manifest_file, presets_file, landmarks_file)):
        pa = check_photo_alignment()
        out["photoAlignment"] = pa
        # 모델을 지정해 부른 검사(판정 프로그램의 --glb, model_swap.py accept)에서는 적기만 한다.
        # 카메라가 맞지 않는 사진은 모델의 불합격 까닭이 아니다(블렌더_지시문_합격기준.md 5-2).
        if extra_glbs:
            pa["infoOnly"] = True
        elif not pa["ok"]:
            out["ok"] = False

    return out


def check_terrain_criteria(path=None):
    """시기마다 땅을 무엇으로 정했는지를 기준 4가지(지형도·도면·사진·촬영 위치)로 가른 칸을 본다."""
    p = path or os.path.join(BASE, "viewer/data/terrain_periods.json")
    res = {"flagged": [], "byKind": {}, "cells": []}
    if not os.path.exists(p):
        return res
    d = json.load(open(p, encoding="utf-8"))
    zones = d.get("zones") or []
    site = [r for r in d.get("rows", []) if r.get("scope") == "site"]

    def flag(kind, r, crit, zone, note=""):
        res["flagged"].append({
            "kind": kind,
            "period": _period_from_row(r),
            "criterion": crit,
            "zone": zone,
            "note": note,
        })
        res["byKind"][kind] = res["byKind"].get(kind, 0) + 1

    if not zones:
        res["flagged"].append({"kind": "A", "period": "-", "criterion": "-", "zone": "-", "note": "대장 맨 위에 zones 가 없음"})
        res["byKind"]["A"] = 1
    for era, y in sorted((d.get("era_default_year") or {}).items()):
        if y <= 2001 and not any((r.get("year_from") or 0) <= y <= (r.get("year_to") or 0) for r in site):
            res["flagged"].append({
                "kind": "A",
                "period": str(y),
                "criterion": "-",
                "zone": "-",
                "note": "%s기(%s년)를 덮는 병원 터 전체 행(scope=site)이 없음" % (era, y),
            })
            res["byKind"]["A"] = res["byKind"].get("A", 0) + 1
    for r in site:
        cr = r.get("criteria") or {}
        for crit in TERRAIN_CRITERIA:
            c = cr.get(crit) or {}
            used, unused = c.get("used") or [], c.get("unused") or []
            seen, n_used, n_assume, n_height, n_flag0 = set(), 0, 0, 0, len(res["flagged"])
            for u in used:
                z = u.get("zone", "")
                seen.add(z)
                if not z or not u.get("source"):
                    flag("A", r, crit, z or "?", "used 항목에 zone 이나 source 가 없음")
                elif u.get("how") not in TERRAIN_HOW:
                    flag("F", r, crit, z)
                elif u.get("of_period") is False and not u.get("assumption"):
                    flag("D", r, crit, z, u.get("source", ""))
                elif u.get("of_period") is False:
                    n_assume += 1
                else:
                    n_used += 1
                if u.get("how") == "높이" and z:
                    n_height += 1
            for u in unused:
                z = u.get("zone", "")
                seen.add(z)
                if not u.get("why"):
                    flag("B", r, crit, z or "?")
                elif u.get("set_by") not in ("말씀", "세션", "자료") or not u.get("where"):
                    flag("E", r, crit, z, u.get("why", ""))
                elif u.get("set_by") == "세션" and not u.get("reported"):
                    flag("C", r, crit, z, u.get("why", ""))
            for z in zones:
                if z not in seen:
                    flag("A", r, crit, z)
            res["cells"].append({
                "period": _period_from_row(r),
                "criterion": crit,
                "used": n_used,
                "assumed": n_assume,
                "height": n_height,
                "flagged": len(res["flagged"]) - n_flag0,
            })
    return res


def terrain_height_sources(path=None):
    """시기마다, 구역의 땅 높이가 어디서 왔는지를 대장의 zone_cell_counts 구역 단위로 센다."""
    p = path or os.path.join(BASE, "viewer/data/terrain_periods.json")
    d = json.load(open(p, encoding="utf-8"))
    zc = d.get("zone_cell_counts") or {}
    out = []
    for r in d.get("rows", []):
        if r.get("scope") != "site" or not isinstance(r.get("criteria"), dict):
            continue
        per = _period_from_row(r)
        row = {
            "period": per,
            "year_from": r.get("year_from"),
            "year_to": r.get("year_to"),
            "own": 0,
            "back": 0,
            "none": 0,
            "byCriterion": {c: 0 for c in TERRAIN_CRITERIA},
            "zones": {},
        }
        for z in d.get("zones", []):
            n = int(zc.get(z, 0))
            own = []
            back = False
            for crit in TERRAIN_CRITERIA:
                for u in (r["criteria"].get(crit) or {}).get("used", []) or []:
                    if u.get("zone") != z or u.get("how") != "높이":
                        continue
                    if u.get("of_period") is True:
                        if crit not in own:
                            own.append(crit)
                    else:
                        back = True
            kind = "own" if own else ("back" if back else "none")
            row[kind] += n
            for crit in own:
                row["byCriterion"][crit] += n
            row["zones"][z] = {"cells": n, "kind": kind, "ownCriteria": own}
        out.append(row)
    return out


def print_terrain_height_sources(path=None):
    rows = terrain_height_sources(path)
    print("\n높이가 어디서 왔는가 (구역 단위 명목 칸 수 — 그 시기 자료로 정함 / 다른 시기 자료를 거슬러 씀 / 높이를 준 자료 없음 · 기준별 칸 수)")
    print("| 시기 | 그 시기 자료 | 거슬러 씀 | 자료 없음 | " + " | ".join(TERRAIN_CRITERIA) + " |")
    print("|---|---|---|---|" + "---|" * len(TERRAIN_CRITERIA))
    for r in rows:
        print(
            "| %s | %d | %d | %d | %s |"
            % (r["period"], r["own"], r["back"], r["none"], " | ".join(str(r["byCriterion"][c]) for c in TERRAIN_CRITERIA))
        )
    for r in rows:
        nz = [z for z, v in r["zones"].items() if v["kind"] != "own"]
        if nz:
            print(
                "  %s — 그 시기 자료로 높이를 정하지 못한 구역: %s"
                % (
                    r["period"],
                    ", ".join(
                        "%s(%s, %d칸)" % (z, "거슬러 씀" if r["zones"][z]["kind"] == "back" else "자료 없음", r["zones"][z]["cells"])
                        for z in nz
                    ),
                )
            )
    return rows


def check_terrain_non_site_rows(path=None):
    """scope=site 가 아닌 패치 행의 최소 근거·기간·칸 목록 유효성을 검사한다."""
    p = path or os.path.join(BASE, "viewer/data/terrain_periods.json")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    viewer_dir = os.path.join(BASE, "viewer")
    bad = []
    for idx, r in enumerate(d.get("rows", [])):
        if r.get("role") == "base" or r.get("scope") == "site":
            continue
        yf, yt = r.get("year_from"), r.get("year_to")
        if isinstance(yf, int) and isinstance(yt, int) and yf > yt:
            bad.append(f"row {idx}: year_from({yf}) > year_to({yt})")
        if not str(r.get("zone") or "").strip():
            bad.append(f"row {idx}: zone 비어 있음")
        if not str(r.get("basis") or "").strip():
            bad.append(f"row {idx}: basis(근거) 비어 있음")
        cells = r.get("cells")
        if isinstance(cells, str):
            fp = os.path.join(viewer_dir, cells.lstrip("./"))
            if not os.path.exists(fp):
                bad.append(f"row {idx}: cells 파일 없음({cells})")
        elif not isinstance(cells, list) or len(cells) == 0:
            bad.append(f"row {idx}: cells 비어 있음")
    return bad


def terrain_winning_rows(path=None):
    """시대 대표 연도별로 실제 화면에 최종 반영되는(이긴) 행별 칸 수를 계산한다."""
    import terrain_loader as _tl

    p = path or os.path.join(BASE, "viewer/data/terrain_periods.json")
    bundle = _tl.load_terrain_periods(p)
    if bundle is None:
        return []
    rows_meta = bundle["raw"].get("rows", [])
    out = []
    for era, yr in sorted(bundle["era_default_year"].items()):
        _, winners, matched = _tl.compose_heights_for_year(bundle, yr, return_winners=True)
        counts = {}
        for r_idx in winners:
            counts[r_idx] = counts.get(r_idx, 0) + 1
        out.append({
            "era": era,
            "year": yr,
            "matchedRows": matched,
            "winners": [
                {
                    "row": r_idx,
                    "scope": rows_meta[r_idx].get("scope") or rows_meta[r_idx].get("role") or "patch",
                    "zone": rows_meta[r_idx].get("zone", ""),
                    "cells": cnt,
                }
                for r_idx, cnt in sorted(counts.items())
            ],
        })
    return out


def print_terrain_winning_rows(path=None):
    rows = terrain_winning_rows(path)
    if not rows:
        return rows
    print("\n최종 반영(이긴) 행별 칸 수 (실제 합성 결과 — 나중 행이 앞 행을 덮음)")
    print("| 시대(대표 연도) | 최종 반영 행별 칸 수 |")
    print("|---|---|")
    for r in rows:
        parts = []
        for w in r["winners"]:
            tag = "바탕" if w["row"] == 0 else ("전체" if w["scope"] == "site" else "덧덮음")
            parts.append("행%d(%s) %d" % (w["row"], tag, w["cells"]))
        print("| %d기(%d) | %s |" % (r["era"], r["year"], ", ".join(parts)))
    return rows


def terrain_cell_truth_stats(path=None, sources_file=None):
    """각 시대 대표 연도별로 실제 격자 합성값을 계산해 2023 바탕(행 0) 대비 변화 칸 수,
    승리 행 분포, 명목 구역 합산 대 원장(terrain_sources_used.json) 기준 당대·소급·바탕 유지 칸 수를 집계한다."""
    import terrain_loader as _tl

    p = path or os.path.join(BASE, "viewer/data/terrain_periods.json")
    bundle = _tl.load_terrain_periods(p)
    if bundle is None:
        return {"totalCells": 0, "siteCells": 0, "hasLedger": False, "rows": []}

    nx, nz = bundle["nx"], bundle["nz"]
    base = bundle["base_heights"]
    base_idx = bundle.get("base_row_index", 0)
    total_cells = len(base)
    rows_meta = bundle["raw"].get("rows", [])
    nominal_hs = terrain_height_sources(p)
    ledger, _ = _load_terrain_sources_ledger(sources_file=sources_file, terrain_file=p)

    dem_p = os.path.join(os.path.dirname(os.path.abspath(p)), "dem_grid.json")
    if not os.path.exists(dem_p):
        dem_p = _tl.DEM_PATH
    bounds = {"x_min": -480.0, "x_max": 1120.0, "z_min": -440.0, "z_max": 440.0}
    if os.path.exists(dem_p):
        try:
            with open(dem_p, "r", encoding="utf-8") as df:
                bounds = json.load(df).get("bounds_m") or bounds
        except Exception:
            pass

    in_site = [False] * total_cells
    site_cells = 0
    for iz in range(nz):
        wz = bounds["z_min"] + (bounds["z_max"] - bounds["z_min"]) * iz / max(1, nz - 1)
        in_z = -405.0 <= wz <= 348.0
        row_off = iz * nx
        for ix in range(nx):
            wx = bounds["x_min"] + (bounds["x_max"] - bounds["x_min"]) * ix / max(1, nx - 1)
            if in_z and (-225.0 <= wx <= 280.0):
                in_site[row_off + ix] = True
                site_cells += 1

    out_rows = []
    for yr, label in CELL_TRUTH_YEARS:
        h, winners, matched = _tl.compose_heights_for_year(bundle, yr, return_winners=True)
        gt_001 = 0
        site_gt_001 = 0
        out_gt_001 = 0
        gt_050 = 0
        gt_200 = 0
        patch_won = 0
        site_row_won = 0
        overlay_row_won = 0
        patch_unchanged = 0
        site_row_unchanged = 0
        overlay_row_unchanged = 0
        abs_sum_changed = 0.0

        for ci in range(total_cells):
            dy = abs(h[ci] - base[ci])
            w = winners[ci]
            changed = dy > 0.01
            if changed:
                gt_001 += 1
                abs_sum_changed += dy
                if in_site[ci]:
                    site_gt_001 += 1
                else:
                    out_gt_001 += 1
            if dy > 0.50:
                gt_050 += 1
            if dy > 2.00:
                gt_200 += 1
            if w != base_idx:
                patch_won += 1
                if rows_meta[w].get("scope") == "site":
                    site_row_won += 1
                else:
                    overlay_row_won += 1
                if not changed:
                    patch_unchanged += 1
                    if rows_meta[w].get("scope") == "site":
                        site_row_unchanged += 1
                    else:
                        overlay_row_unchanged += 1

        # 해당 연도의 scope=site 명목 구역합 및 원장 당대/소급 칸 수 대조
        nom_row = None
        for nr in nominal_hs:
            yf, yt = nr.get("year_from"), nr.get("year_to")
            if (yf is None or yr >= yf) and (yt is None or yr <= yt):
                nom_row = nr
                break

        nominal_own = nom_row["own"] if nom_row else 0
        nominal_other_zone = nom_row["zones"].get("그 밖의 병원 터", {}) if nom_row else {}
        site_base_kept = max(0, site_cells - site_gt_001)

        ledger_own = None
        ledger_retro = None
        ledger_own_recs = 0
        ledger_retro_recs = 0
        if ledger is not None and nom_row is not None:
            per_norm = _norm_period_str(nom_row["period"])
            ps = ledger["period_stats"].get(per_norm)
            if isinstance(ps, dict) and ("own_cells" in ps or "own_period_cells" in ps):
                ledger_own = int(ps.get("own_cells", ps.get("own_period_cells", 0)))
                ledger_retro = int(ps.get("retro_cells", ps.get("retro_period_cells", 0)))
            else:
                per_recs = [
                    rec for rec in ledger["records"]
                    if _record_matches_period(rec, nom_row.get("year_from"), nom_row.get("year_to"), per_norm)
                    and rec.get("how") in ("높이", "모양", None)
                ]
                own_recs = [rec for rec in per_recs if rec.get("of_period") is True and _record_cells_affected(rec) > 0]
                retro_recs = [rec for rec in per_recs if rec.get("of_period") is False and _record_cells_affected(rec) > 0]
                ledger_own_recs = len(own_recs)
                ledger_retro_recs = len(retro_recs)
                has_indices = any(isinstance(rec.get("cell_indices"), list) for rec in per_recs)
                if has_indices:
                    own_set, retro_set = set(), set()
                    for rec in own_recs:
                        own_set.update(rec.get("cell_indices") or [])
                    for rec in retro_recs:
                        retro_set.update(rec.get("cell_indices") or [])
                    ledger_own = len(own_set)
                    ledger_retro = len(retro_set - own_set)
                else:
                    # 구역별 최대 적용 칸을 합산하되 실제 2023 바탕 대비 변화 칸 수(gt_001)를 상한으로 산출
                    own_by_zone = {}
                    retro_by_zone = {}
                    for rec in own_recs:
                        zk = str(rec.get("zone") or "*")
                        own_by_zone[zk] = max(own_by_zone.get(zk, 0), _record_cells_affected(rec))
                    for rec in retro_recs:
                        zk = str(rec.get("zone") or "*")
                        retro_by_zone[zk] = max(retro_by_zone.get(zk, 0), _record_cells_affected(rec))
                    ledger_own = min(gt_001, sum(own_by_zone.values()))
                    ledger_retro = min(gt_001, sum(retro_by_zone.values()))
        elif ledger is not None and yr >= 2023:
            ledger_own = 0
            ledger_retro = 0

        out_rows.append({
            "year": yr,
            "label": label,
            "matchedRows": matched,
            "gt001": gt_001,
            "siteGt001": site_gt_001,
            "outsideSiteGt001": out_gt_001,
            "siteBaseKept": site_base_kept,
            "totalBaseKept": total_cells - gt_001,
            "gt050": gt_050,
            "gt200": gt_200,
            "patchWon": patch_won,
            "siteRowWon": site_row_won,
            "overlayRowWon": overlay_row_won,
            "patchUnchanged": patch_unchanged,
            "siteRowUnchanged": site_row_unchanged,
            "overlayRowUnchanged": overlay_row_unchanged,
            "meanAbsChangedM": round(abs_sum_changed / gt_001, 3) if gt_001 else 0.0,
            "nominalOwn": nominal_own,
            "nominalOtherZoneKind": nominal_other_zone.get("kind"),
            "nominalOtherZoneCells": nominal_other_zone.get("cells", 0),
            "ledgerOwnCells": ledger_own,
            "ledgerRetroCells": ledger_retro,
            "ledgerOwnRecs": ledger_own_recs,
            "ledgerRetroRecs": ledger_retro_recs,
        })

    return {
        "totalCells": total_cells,
        "siteCells": site_cells,
        "hasLedger": ledger is not None,
        "rows": out_rows,
    }


def print_terrain_cell_truth_table(path=None, sources_file=None):
    stats = terrain_cell_truth_stats(path, sources_file=sources_file)
    if not stats["rows"]:
        return stats
    tot = stats["totalCells"]
    site_tot = stats["siteCells"]
    print(f"\n[셀 단위 실측 1] 2023 바탕(행 0) 대비 실제 변화 칸 수 (전체 {tot:,}칸 · 병원 터 {site_tot:,}칸 기준)")
    print("| 시대 (대표 연도) | 전체 `|Δy|>0.01m` | 병원 터 `|Δy|>0.01m` (외곽) | `|Δy|>0.50m` | `|Δy|>2.00m` | 패치 승리 칸 | 승리 행 내 무변화 복사(`<=0.01m`) | 변화 칸 평균 `|Δy|` |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in stats["rows"]:
        pct_tot = (100.0 * r["gt001"] / tot) if tot else 0.0
        pct_site = (100.0 * r["siteGt001"] / site_tot) if site_tot else 0.0
        unch_detail = f"{r['patchUnchanged']:,}칸"
        if r["patchUnchanged"] > 0:
            unch_detail += f" (전체행 {r['siteRowUnchanged']:,} · 덧덮음 {r['overlayRowUnchanged']:,})"
        print(
            f"| {r['label']} | {r['gt001']:,}칸 ({pct_tot:.2f}%) | {r['siteGt001']:,}칸 ({pct_site:.1f}% · 외곽 {r['outsideSiteGt001']:,}) "
            f"| {r['gt050']:,}칸 | {r['gt200']:,}칸 | {r['patchWon']:,}칸 | {unch_detail} | {r['meanAbsChangedM']:.3f}m |"
        )

    ledger_tag = "terrain_sources_used.json 반영" if stats["hasLedger"] else "terrain_sources_used.json 없음(미확인)"
    print(f"\n[셀 단위 실측 2] 구역 합산 착시 비교 — 최종 승리 행 및 사료 출처별 칸 수 ({ledger_tag})")
    print("| 시대 (대표 연도) | 구역 명목 「그 시기 자료」 (그 밖의 병원 터 포함) | 셀 승리 (전체행 / 덧덮음) | 원장 당대 사료 적용 | 원장 소급 적용 | 병원 터 2023 바탕 유지 | 전체 2023 바탕 유지 |")
    print("|---|---:|---|---:|---:|---:|---:|")
    for r in stats["rows"]:
        other_note = ""
        if r["nominalOtherZoneKind"] == "own" and r["nominalOtherZoneCells"]:
            other_note = f" (그 밖 {r['nominalOtherZoneCells']:,} 일괄합산)"
        nom_txt = f"{r['nominalOwn']:,}칸{other_note}" if r["year"] < 2023 else "바탕 기준"
        own_txt = (
            f"{r['ledgerOwnCells']:,}칸 ({r['ledgerOwnRecs']}건)" if r["ledgerOwnRecs"] else f"{r['ledgerOwnCells']:,}칸"
        ) if r["ledgerOwnCells"] is not None else "원장 없음"
        retro_txt = (
            f"{r['ledgerRetroCells']:,}칸 ({r['ledgerRetroRecs']}건)" if r["ledgerRetroRecs"] else f"{r['ledgerRetroCells']:,}칸"
        ) if r["ledgerRetroCells"] is not None else "원장 없음"
        print(
            f"| {r['label']} | {nom_txt} | 전체 {r['siteRowWon']:,} · 덧덮음 {r['overlayRowWon']:,} "
            f"| {own_txt} | {retro_txt} | {r['siteBaseKept']:,}칸 | {r['totalBaseKept']:,}칸 |"
        )
    return stats


def print_terrain_table(path=None, sources_file=None):
    tc = check_terrain_criteria(path)
    periods = []
    for c in tc["cells"]:
        if c["period"] not in periods:
            periods.append(c["period"])
    print("시기 × 기준 (그 시기 자료를 쓴 항목 수 / 다른 시기 자료를 가정을 적고 쓴 항목 수 / 걸린 수 · 높이 값을 구해 넣은 항목 수)")
    print("| 시기 | " + " | ".join(TERRAIN_CRITERIA) + " |")
    print("|---|" + "---|" * len(TERRAIN_CRITERIA))
    for per in periods:
        row = []
        for crit in TERRAIN_CRITERIA:
            c = [x for x in tc["cells"] if x["period"] == per and x["criterion"] == crit][0]
            row.append("%d / %d / %d · 높이 %d" % (c["used"], c["assumed"], c["flagged"], c["height"]))
        print("| " + per + " | " + " | ".join(row) + " |")
    print("걸린 칸 %d개" % len(tc["flagged"]))
    print_terrain_height_sources(path)
    print_terrain_winning_rows(path)
    print_terrain_cell_truth_table(path, sources_file=sources_file)
    prov = check_terrain_code_provenance(terrain_file=path, sources_file=sources_file)
    if prov["ok"]:
        print(f"\n[지형 코드 원장 대조] 통과 ({prov['ledgerPath']} — 미실행 사료 0건)")
    else:
        print(f"\n[지형 코드 원장 대조] 실패 ({prov['count']}건, missingLedger={prov['missingLedger']})")
        for it in prov["items"][:10]:
            print(f"  - {it['period']} · {it['criterion']} · {it['zone']} [{it['reason']}]: {it['detail']}")
    for k in sorted(tc["byKind"]):
        print("\n[%s] %s — %d개" % (k, TERRAIN_KINDS[k], tc["byKind"][k]))
        for f in tc["flagged"]:
            if f["kind"] == k:
                print("  %s · %s · %s%s" % (f["period"], f["criterion"], f["zone"], (" — " + f["note"]) if f["note"] else ""))
    return tc


def list_shared_pending():
    """커밋하지 않은 공통 파일을 작업 폴더마다 돌려준다. git 이나 shared_files.py 를 쓸 수 없으면 빈 목록."""
    try:
        import shared_files as sf
        return sf.pending(sf.git(BASE, "rev-parse", "--show-toplevel"))
    except Exception:
        return []


def failure_items(res):
    """검사 결과에서 걸린 것을 건 단위 글자로 뽑는다. 앞뒤 두 번의 결과를 견줘 새로 생긴 실패만 가릴 때 쓴다."""
    items = set()
    for k, n in (res.get("era") or {}).items():
        items.update(f"era {k} {i + 1}번째" for i in range(n))
    cop = {"major": 0, "upperRoof": 0}
    for v in (res.get("coplanar") or {}).values():
        for c in cop:
            cop[c] += v.get(c, 0)
    items.update(f"면 겹침 {c} {i + 1}번째" for c, n in cop.items() for i in range(n))
    for k, v in res.items():
        if k in ("ok", "era", "coplanar", "checkedGlbs") or not v or (isinstance(v, dict) and (v.get("ok") is True or v.get("infoOnly"))):
            continue
        if isinstance(v, dict) and "ok" not in v and not (v.get("items") or v.get("issues") or v.get("flagged") or v.get("count")):
            continue
        if k == "terrainProvenanceWarning":
            continue
        rows = v if isinstance(v, list) else (v.get("issues") or v.get("items") or [])
        items.update(f"{k} {json.dumps(r, ensure_ascii=False, sort_keys=True)}" for r in rows)
        if not rows:
            items.add(f"{k} {json.dumps(v, ensure_ascii=False, sort_keys=True)[:300]}")
    return items


# 앞뒤 결과를 견줄 때 같은 실패로 보는 거리의 차이(2026-12-27 사용자 말씀). 실패로 잡는 한도가 아니다.
SAME_FAILURE_M = 0.01


def new_failures(now, before):
    """시도 전에 없던 실패만 돌려준다. 거리(이름이 M으로 끝나는 소수 칸)만 1cm 안쪽으로 달라진 것은
    전부터 있던 같은 실패로 본다. 압축한 모델은 꼭짓점이 몇 mm씩 달라져 같은 곳의 거리도 달라진다."""
    def split(item):
        name, _, body = item.partition(" ")
        try:
            row = json.loads(body)
        except ValueError:
            return item, {}
        if not isinstance(row, dict):
            return item, {}
        dist = {k: v for k, v in row.items() if k.endswith("M") and isinstance(v, float)}
        rest = {k: v for k, v in row.items() if k not in dist}
        return f"{name} {json.dumps(rest, ensure_ascii=False, sort_keys=True)}", dist

    old = {}
    for item in before:
        key, dist = split(item)
        old.setdefault(key, []).append(dist)
    new = set()
    for item in set(now) - set(before):
        key, dist = split(item)
        if not dist or not any(
            d.keys() == dist.keys() and all(abs(d[k] - dist[k]) < SAME_FAILURE_M for k in dist) for d in old.get(key, [])
        ):
            new.add(item)
    return new


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-glb", action="append", default=[], help="--new-only 와 함께: 고치기 전 모델. 이 모델에도 있던 실패는 세지 않는다")
    ap.add_argument("--new-only", action="store_true", help="후보 때문에 새로 생긴 실패만 세어 1줄로 출력(판정 프로그램이 씀)")
    ap.add_argument("--glb", action="append", default=[])
    ap.add_argument("--terrain-file", default=None, help="땅 대장 사본으로 기준 칸 검사를 돌려 볼 때")
    ap.add_argument("--sources-file", default=None, help="지형 빌드 코드 실행 원장(terrain_sources_used.json) 경로")
    ap.add_argument("--plinth-file", default=None, help="기단 기준선 실측 파일(glb_plinth_baselines.json) 경로")
    ap.add_argument("--terrain-table", action="store_true", help="시기 × 기준 표, 셀 단위 변화·출처 실측 표와 걸린 칸 목록을 출력")
    ap.add_argument("--preset-drift", action="store_true", help="현재 지형 대비 프리셋 카메라 지면고 편차(>0.30m) 점검")
    ap.add_argument("--allow-missing-provenance", action="store_true", help="terrain_sources_used.json 부재를 경고로만 처리할 때")
    ap.add_argument("--culverts-file", default=None, help="1948～49 암거 배수선이 든 JSON 경로(기본 scripts/terrain_sources/maps_contours_1907_1957.json)")
    ap.add_argument("--map-standards", action="store_true", help="배경지도 기준 검사만 실행")
    ap.add_argument("--master-blend", action="store_true", help="블렌더 원본(.blend)·git 추적·.gitignore·GLB sha256 검사(masterBlend)만 실행")
    ap.add_argument("--master-models-file", default=None, help="master_models.json 사본 경로(시험용)")
    ap.add_argument("--master-root", default=None, help="masterBlend 검사 기준 루트 폴더(시험용)")
    ap.add_argument("--master-gitignore-file", default=None, help=".gitignore 사본 경로(시험용)")
    a = ap.parse_args()
    if a.master_blend:
        mb_res = check_master_blend(
            master_file=a.master_models_file,
            root_dir=a.master_root,
            gitignore_file=a.master_gitignore_file,
        )
        print(json.dumps(mb_res, ensure_ascii=False, indent=2))
        sys.exit(0 if mb_res["ok"] else 1)
    if a.map_standards:
        ms_res = check_map_standards()
        print(json.dumps(ms_res, ensure_ascii=False, indent=2))
        sys.exit(0 if ms_res["ok"] else 1)
    if a.terrain_table:
        tc = print_terrain_table(a.terrain_file, sources_file=a.sources_file)
        sys.exit(0 if not tc["flagged"] else 1)
    if a.preset_drift:
        drifts = check_preset_terrain_drift(a.terrain_file, threshold_m=0.30)
        print(json.dumps({"count": len(drifts), "thresholdM": 0.30, "drifts": drifts}, ensure_ascii=False, indent=2))
        sys.exit(0 if not drifts else 1)
    if a.new_only:
        # 모델을 지정하지 않은 검사와 같은 실패, 고치기 전 모델에도 있던 실패는 이번 후보의 것이 아니다.
        before = failure_items(run(a.base_glb or []))
        after = failure_items(run(a.glb))
        new = sorted(new_failures(after, before))
        print(json.dumps({"ok": not new, "newFailures": new[:40], "existingFailures": len(after) - len(new)}, ensure_ascii=False))
        sys.exit(0 if not new else 1)
    res = run(
        a.glb,
        terrain_file=a.terrain_file,
        plinth_baselines_file=a.plinth_file,
        terrain_sources_file=a.sources_file,
        allow_missing_provenance=a.allow_missing_provenance,
        culverts_file=a.culverts_file,
        master_models_file=a.master_models_file,
        master_root=a.master_root,
        master_gitignore_file=a.master_gitignore_file,
    )
    print(json.dumps(res, ensure_ascii=False))
    sys.exit(0 if res["ok"] else 1)
