#!/usr/bin/env python3
"""연도별 땅 대장(viewer/data/terrain_periods.json) 단일 합성·조회 모듈.

scripts/match_photo.py, scripts/apply_pre1978_ground.py, scripts/auto_matcher.py 가 모두 이 모듈을 통해 동일한 연도·시대 해석과
땅 높이 합성을 수행합니다.
"""
import json
import os
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIEWER_DIR = os.path.join(BASE_DIR, "viewer")
DATA_DIR = os.path.join(VIEWER_DIR, "data")
DEM_PATH = os.path.join(DATA_DIR, "dem_grid.json")
PERIODS_PATH = os.path.join(DATA_DIR, "terrain_periods.json")

DEFAULT_ERA_YEAR = {0: 1906, 1: 1908, 2: 1925, 3: 1945, 4: 1967, 5: 1977, 6: 2001, 7: 2023}
DEFAULT_ERA_BOUNDS = [
    {"era": 0, "max_year": 1907},
    {"era": 1, "max_year": 1910},
    {"era": 2, "max_year": 1925},
    {"era": 3, "max_year": 1945},
    {"era": 4, "max_year": 1967},
    {"era": 5, "max_year": 1977},
    {"era": 6, "max_year": 2001},
    {"era": 7, "max_year": None},
]


def parse_year(val):
    if val is None:
        return None
    if isinstance(val, int):
        return val
    m = re.search(r"\d{4}", str(val))
    return int(m.group(0)) if m else None


def load_era_config(periods_path=None):
    """terrain_periods.json 에서 era_default_year 와 era_bounds 를 읽고 없으면 기본값을 돌려준다."""
    p = periods_path or PERIODS_PATH
    era_default_year = dict(DEFAULT_ERA_YEAR)
    era_bounds = [dict(x) for x in DEFAULT_ERA_BOUNDS]
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                tp = json.load(f)
            if isinstance(tp.get("era_default_year"), dict):
                parsed = {int(k): int(v) for k, v in tp["era_default_year"].items()}
                if parsed:
                    era_default_year = {**DEFAULT_ERA_YEAR, **parsed}
            if isinstance(tp.get("era_bounds"), list) and tp["era_bounds"]:
                era_bounds = [
                    {"era": int(x["era"]), "max_year": (None if x.get("max_year") is None else int(x["max_year"]))}
                    for x in tp["era_bounds"]
                    if "era" in x
                ]
                if not any(b["era"] == 0 for b in era_bounds):
                    era_bounds = [{"era": 0, "max_year": 1907}] + era_bounds
        except Exception:
            pass
    return era_default_year, era_bounds


def resolve_preset_shot_year(meta):
    """프리셋의 명시적 terrainYear, 촬영 시기(shotFrom·shotTo), 수록 연도(yearPublished), year 순으로 연도를 고른다."""
    if not isinstance(meta, dict):
        return parse_year(meta)
    ty = meta.get("terrainYear")
    if isinstance(ty, int):
        return ty
    f = meta.get("shotFrom") if isinstance(meta.get("shotFrom"), int) else None
    t = meta.get("shotTo") if isinstance(meta.get("shotTo"), int) else None
    if f is not None and t is not None:
        mid = (f + t) // 2
        return 1908 if (t >= 1908 and mid < 1908) else mid
    if t is not None:
        return t
    if f is not None:
        return f
    pub = meta.get("yearPublished") if isinstance(meta.get("yearPublished"), int) else None
    if pub is not None:
        return pub
    return parse_year(meta.get("year"))


def resolve_preset_era(meta, era_bounds=None):
    """촬영 시기 연도로 시대 번호를 고른다. 연도를 알 수 없으면 meta['era'] 를 유지한다."""
    y = resolve_preset_shot_year(meta)
    if y is None:
        return meta.get("era") if isinstance(meta, dict) else None
    bounds = era_bounds
    if bounds is None:
        _, bounds = load_era_config()
    for entry in bounds:
        max_y = entry.get("max_year")
        if max_y is None or y <= max_y:
            return int(entry["era"])
    return 7


def normalize_terrain_year(year=None, era=None, shot_from=None, shot_to=None, year_published=None, era_default_year=None):
    """연도·시대·촬영 범위를 지형 합성용 단일 연도로 정규화한다."""
    era_years = era_default_year if era_default_year is not None else DEFAULT_ERA_YEAR
    if shot_from is not None or shot_to is not None or year_published is not None:
        resolved = resolve_preset_shot_year({
            "shotFrom": shot_from,
            "shotTo": shot_to,
            "yearPublished": year_published,
            "year": year,
        })
    elif isinstance(year, dict):
        resolved = resolve_preset_shot_year(year)
    else:
        resolved = parse_year(year)
    if resolved is not None and 1900 <= resolved < 1908:
        resolved = 1908
    if resolved is None and era is not None:
        era_int = int(era)
        if era_int >= 1000:
            resolved = era_int
        else:
            resolved = era_years.get(era_int)
    return resolved


def load_terrain_periods(periods_path=None, dem=None):
    """terrain_periods.json 과 참조 격자 파일을 읽어 합성 가능한 번들 dict 를 반환한다."""
    p = periods_path or PERIODS_PATH
    if not os.path.exists(p):
        return None
    data_dir = os.path.dirname(os.path.abspath(p))
    viewer_dir = os.path.dirname(data_dir)
    if dem is None:
        dem_p = os.path.join(data_dir, "dem_grid.json")
        with open(dem_p, "r", encoding="utf-8") as f:
            dem = json.load(f)
    with open(p, "r", encoding="utf-8") as f:
        tp = json.load(f)
    rows = tp.get("rows") or []
    if not rows:
        return None
    if tp.get("nx", dem["nx"]) != dem["nx"] or tp.get("nz", dem["nz"]) != dem["nz"]:
        return None

    base_heights = None
    base_row_index = None
    patch_rows = []
    n_cells = len(dem["heights"])
    for idx, row in enumerate(rows):
        r_heights = None
        r_cells = None
        cells_spec = row.get("cells")
        if isinstance(cells_spec, str):
            fpath = os.path.join(viewer_dir, cells_spec.lstrip("./"))
            with open(fpath, "r", encoding="utf-8") as rf:
                rdata = json.load(rf)
            if (
                isinstance(rdata.get("heights"), list)
                and len(rdata["heights"]) == n_cells
                and rdata.get("nx", dem["nx"]) == dem["nx"]
                and rdata.get("nz", dem["nz"]) == dem["nz"]
            ):
                r_heights = rdata["heights"]
            elif isinstance(rdata.get("cells"), list):
                r_cells = rdata["cells"]
        elif isinstance(cells_spec, list):
            r_cells = cells_spec

        is_base = row.get("role") == "base" or (
            row.get("year_from") is None and row.get("year_to") is None and r_heights is not None
        )
        if is_base and r_heights is not None and base_heights is None:
            base_heights = r_heights
            base_row_index = idx
        elif r_heights is not None or r_cells is not None:
            patch_rows.append({
                "row_index": idx,
                "zone": row.get("zone", ""),
                "scope": row.get("scope"),
                "year_from": row.get("year_from"),
                "year_to": row.get("year_to"),
                "heights": r_heights,
                "cells": r_cells,
            })
    if base_heights is None:
        return None

    era_default_year = dict(DEFAULT_ERA_YEAR)
    if isinstance(tp.get("era_default_year"), dict):
        era_default_year.update({int(k): int(v) for k, v in tp["era_default_year"].items()})
    era_bounds = [dict(x) for x in DEFAULT_ERA_BOUNDS]
    if isinstance(tp.get("era_bounds"), list) and tp["era_bounds"]:
        era_bounds = [
            {"era": int(x["era"]), "max_year": (None if x.get("max_year") is None else int(x["max_year"]))}
            for x in tp["era_bounds"]
            if "era" in x
        ]
        if not any(b["era"] == 0 for b in era_bounds):
            era_bounds = [{"era": 0, "max_year": 1907}] + era_bounds

    return {
        "nx": dem["nx"],
        "nz": dem["nz"],
        "base_row_index": base_row_index,
        "base_heights": base_heights,
        "patch_rows": patch_rows,
        "era_default_year": era_default_year,
        "era_bounds": era_bounds,
        "raw": tp,
    }


def compose_heights_for_year(bundle, year, return_winners=False, raw_year=None):
    """단일 합성 규칙: 바탕(행 0) 위에 연도 조건을 만족하는 행을 순서대로 덮어쓴다."""
    h = list(bundle["base_heights"])
    base_idx = bundle.get("base_row_index", 0)
    winners = [base_idx] * len(h) if return_winners else None
    y = normalize_terrain_year(year=year, era_default_year=bundle.get("era_default_year"))
    if raw_year is None and not isinstance(year, dict):
        raw_year = parse_year(year)
    matched_rows = []
    if y is not None:
        for pr in bundle["patch_rows"]:
            yf, yt = pr["year_from"], pr["year_to"]
            # 1907년까지만 해당하는 행(0기의 건극당 마당)은 1908년으로 앞당기기 전의 연도로 고른다
            t = (raw_year if raw_year is not None else y) if (yt is not None and yt < 1908) else y
            if (yf is None or t >= yf) and (yt is None or t <= yt):
                matched_rows.append(pr["row_index"])
                if pr["heights"] is not None:
                    h = list(pr["heights"])
                    if return_winners:
                        winners = [pr["row_index"]] * len(h)
                elif pr["cells"] is not None:
                    r_idx = pr["row_index"]
                    for ci, val in pr["cells"]:
                        h[ci] = val
                        if return_winners:
                            winners[ci] = r_idx
    if return_winners:
        return h, winners, matched_rows
    return h


def load_dem(era=None, year=None, shot_from=None, shot_to=None, year_published=None, dem_path=None, periods_path=None):
    """촬영 시기(또는 연도·시대 대표 연도)에 맞는 땅 높이를 대장(terrain_periods.json)에서 합성해 돌려준다.
    대장을 읽지 못하면 이전 방식(terrain_now_2023.json · dem_pre1978_patch.json · dem_grid.json)으로 돌아간다."""
    dp = dem_path or DEM_PATH
    with open(dp, "r", encoding="utf-8") as f:
        dem = json.load(f)
    data_dir = os.path.dirname(os.path.abspath(dp))
    pp = periods_path or os.path.join(data_dir, "terrain_periods.json")

    era_default_year, _ = load_era_config(pp)
    resolved_year = normalize_terrain_year(
        year=year,
        era=era,
        shot_from=shot_from,
        shot_to=shot_to,
        year_published=year_published,
        era_default_year=era_default_year,
    )

    if os.path.exists(pp):
        try:
            bundle = load_terrain_periods(pp, dem=dem)
            if bundle is not None:
                raw = parse_year(year) if not isinstance(year, dict) else None
                if raw is None and era is not None and int(era) < 1000 and shot_from is None and shot_to is None:
                    raw = era_default_year.get(int(era))
                dem["heights"] = compose_heights_for_year(bundle, resolved_year, raw_year=raw)
                dem["resolved_year"] = resolved_year
                return dem
        except Exception:
            pass

    patch_path = os.path.join(data_dir, "dem_pre1978_patch.json")
    now_path = os.path.join(data_dir, "terrain_now_2023.json")
    if era is not None and int(era) < 1000 and os.path.exists(now_path):
        with open(now_path, "r", encoding="utf-8") as f:
            now = json.load(f)
        if int(era) in now.get("eras", []) and now.get("nx") == dem["nx"] and now.get("nz") == dem["nz"] and len(now["heights"]) == len(dem["heights"]):
            dem["heights"] = list(now["heights"])
            return dem
    if era is not None and int(era) < 1000 and os.path.exists(patch_path):
        with open(patch_path, "r", encoding="utf-8") as f:
            patch = json.load(f)
        if int(era) in patch.get("eras", []) and patch.get("nx") == dem["nx"] and patch.get("nz") == dem["nz"]:
            h = list(dem["heights"])
            for idx, val in patch["cells"]:
                h[idx] = val
            dem["heights"] = h
        elif str(int(era)) in patch.get("extraEras", {}) and patch.get("nx") == dem["nx"] and patch.get("nz") == dem["nz"]:
            only = set(patch["extraEras"][str(int(era))])
            h = list(dem["heights"])
            for idx, val in patch["cells"]:
                if idx in only:
                    h[idx] = val
            dem["heights"] = h
    return dem


def sample_dem(dem, x, z):
    """뷰어 sampleDem(x, z) 와 동일한 쌍선형 보간."""
    b = dem["bounds_m"]
    nx, nz, h = dem["nx"], dem["nz"], dem["heights"]
    fx = max(0.0, min(nx - 1.0001, (x - b["x_min"]) / (b["x_max"] - b["x_min"]) * (nx - 1)))
    fz = max(0.0, min(nz - 1.0001, (z - b["z_min"]) / (b["z_max"] - b["z_min"]) * (nz - 1)))
    ix, iz = int(fx), int(fz)
    tx, tz = fx - ix, fz - iz
    return (h[iz * nx + ix] * (1.0 - tx) + h[iz * nx + ix + 1] * tx) * (1.0 - tz) + (
        h[(iz + 1) * nx + ix] * (1.0 - tx) + h[(iz + 1) * nx + ix + 1] * tx
    ) * tz
