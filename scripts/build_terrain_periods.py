#!/usr/bin/env python3
"""1~7기 단일 결정론적 지형 빌드 파이프라인 (scripts/build_terrain_periods.py).

실행:
    /usr/bin/python3 scripts/build_terrain_periods.py

산출물:
    - viewer/data/terrain_periods.json
    - viewer/data/terrain_sources_used.json

특징:
    1. out/ 백업이나 기존 출력 파일에 의존하지 않고 scripts/terrain_sources/*.json 정적 입력만으로
       바이트 단위 100% 결정론적 재현이 가능합니다.
    2. in_site 경계 안쪽 테이퍼(북쪽 능선 62m·그 외 28m + 링 내부 경사 완화)와 닫힌 웅덩이 배수 보정으로
       전 시기 경계 단차 악화(>2.0m) 0쌍·패치 기인 닫힌 웅덩이(>1.0m) 0개를 유지합니다.
    3. terrain_sources_used.json 은 실제 이전 단계 대비 표고 차분(|ΔH|>0.01m)이 발생한 사료만 how='높이'로,
       사진 프러스텀 광선·카메라 발치·암거 배수 검증·6기 바탕 참조는 how='모양'으로 분리 기록하고,
       단계별 셀 차분 해시(step_delta_sha256) 및 전체 무결성 해시(build_provenance_sha256)를 기록합니다.
"""
import hashlib
import json
import os
import sys
import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

from terrain_sources.grid_solver import (
    ZONES,
    SourceTracker,
    _priority_flood_filled,
    blend_poly,
    breach_sinks_in_patch,
    build_zone_masks,
    sample_grid,
    taper_to_site_boundary,
)
from terrain_sources.source_tracker import compute_build_provenance_digest
from terrain_sources.drawing_map_inputs import (
    apply_period_drawings_and_maps,
    build_1600_and_early_contour_base,
    load_drawing_and_map_specs,
)
from terrain_sources.excavation_inputs import (
    apply_building_pads,
    apply_northeast_excavations,
    apply_ward_yard_and_1908_sightline,
    build_era6_1978_2001_surface,
    load_era6_south_pre2004,
    load_excavation_specs,
)
from terrain_sources.photo_verify import register_verified_photo_and_camera_checks

PERIOD_DEFS = [
    ("1908～1910", 1908, 1910, 1909, "병원 터 전체 — 1기 창건기 (1908~1910, 외래본관·양 날개채 착공 전)"),
    ("1911～1923", 1911, 1923, 1916, "병원 터 전체 — 2기 총독부의원 확장기 (1911~1923, 해부실·병동 증축 및 외래본관 완공 전 자연사면·격리실 동남 절개 비탈 유지)"),
    ("1924～1925", 1924, 1925, 1925, "병원 터 전체 — 2기 외래본관 완공기 (1924~1925, 외래본관 계획 대지 반영·1928~1930 지균·석축 절토 미혼입)"),
    ("1926～1934", 1926, 1934, 1928, "병원 터 전체 — 3기 초기 경성제대 의학부·1928~1931 지균·석축 조성기 (1926~1934)"),
    ("1935～1945", 1935, 1945, 1936, "병원 터 전체 — 3기 중·후기 철근 병동 개축·창경국교 정지기 (1935~1945)"),
    ("1946～1967", 1946, 1967, 1960, "병원 터 전체 — 4기 서울대 의대 부속병원·1957 지형도·영희전 1차 성토·약학대학 조성기 (1946~1967)"),
    ("1968～1977", 1968, 1977, 1973, "병원 터 전체 — 5기 새 본관(13층) 공사·북측 대절토기 (1968~1977)"),
    ("1978～2001", 1978, 2001, 1990, "병원 터 전체 — 6기 새 본관 준공·현대화기 (1978~2001, 2001 이후 공사 역투사 분리)"),
]


def _finalize_surface(H_p, H_now, XX, ZZ, in_site, depth_now_cache):
    taper_to_site_boundary(H_p, H_now, XX, ZZ, margin_m=28.0, north_margin_m=62.0)
    H_p = np.where(in_site, H_p, H_now)
    breach_sinks_in_patch(H_p, H_now, in_site, max_depth_m=0.80, depth_now_cache=depth_now_cache)
    H_p = np.round(H_p, 2)
    breach_sinks_in_patch(H_p, H_now, in_site, max_depth_m=0.85, depth_now_cache=depth_now_cache)
    return np.round(H_p, 2)


def geongeukdang_yard_row(H_now, XX, ZZ, nx):
    """0기(1907년까지) 창경궁 건극당의 마당. 동궐도(1826～1830년 무렵)에 건극당은 평평한 마당에 낮은 기단(장대석 2단) 위에 그려져 있다.
    지금 땅은 그 자리에서 3 m 기울어 있어, 건물 둘레를 한 높이로 고르고 바깥 6 m 에 걸쳐 지금 땅으로 잇는다. 높이는 도면에 없어 건물 가운데의 지금 땅 높이로 둔 가정이다."""
    c, L, W, th, level, edge = (-380.0, -232.5), 33.0, 16.0, np.radians(-7.3), 54.2, 6.0
    u = np.array([np.cos(th), np.sin(th)])
    a, b = (XX - c[0]) * u[0] + (ZZ - c[1]) * u[1], -(XX - c[0]) * u[1] + (ZZ - c[1]) * u[0]
    d = np.hypot(np.maximum(np.abs(a) - L / 2, 0), np.maximum(np.abs(b) - W / 2, 0))
    k = np.clip(1 - d / edge, 0, 1)
    H = np.round(H_now + (level - H_now) * k, 2)
    cells = [[int(iz * nx + ix), float(H[iz, ix])] for iz, ix in zip(*np.where((k > 0) & (np.abs(H - H_now) > 0.01)))]
    return {
        "zone": "창경궁 건극당 마당 — 0기(1907년까지)",
        "role": "patch",
        "year_from": None,
        "year_to": 1907,
        "cells": cells,
        "basis": "동궐도(1826～1830년 무렵)에 건극당(그림의 글자는 建禮堂)이 평평한 마당과 낮은 기단 위에 그려진 것",
        "assumptions": "마당의 높이 54.2m 와 넓이 33 × 16m 는 도면에 없어 건물 가운데의 지금 땅 높이와 건물 크기로 둔 가정이다.",
        "confidence": "그림으로 본 모양, 높이는 가정",
    }


def _flat_terrace_cells(H_now, XX, ZZ, nx, poly, level, edge_of):
    """다각형 안을 한 높이로 두고, 변마다 정한 폭으로 둘레 땅에 잇는다. 바뀐 칸만 [번호, 높이]로 돌려준다."""
    inside = np.zeros(XX.shape, bool)
    dist = np.full(XX.shape, 1e9)
    for p, q in zip(poly, poly[1:] + poly[:1]):
        (x0, z0), (x1, z1) = p, q
        inside ^= ((z0 > ZZ) != (z1 > ZZ)) & (XX < (x1 - x0) * (ZZ - z0) / ((z1 - z0) or 1e-9) + x0)
        t = np.clip(((XX - x0) * (x1 - x0) + (ZZ - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2), 0, 1)
        dist = np.minimum(dist, np.hypot(XX - x0 - t * (x1 - x0), ZZ - z0 - t * (z1 - z0)) / edge_of(p, q))
    k = np.where(inside, 1.0, np.clip(1 - dist, 0, 1))
    H = np.round(H_now + (level - H_now) * k, 2)
    return [[int(iz * nx + ix), float(H[iz, ix])] for iz, ix in zip(*np.where((k > 0) & (np.abs(H - H_now) > 0.01)))]


RD04555_NOTE = "표고점 옆의 작은 글자를 간(1.818m)으로 읽었고, 기준 높이는 서울시 1:5,000 등고선과 견줘 정했다(뷰어 높이 = 1.818 × 간 - 57.42). "


def changgyeongwon_terrace_rows(H_now, XX, ZZ, nx):
    """창경원 때의 평평한 터 9곳. 장서각 RD04555 「昌德宮平面圖」(1/1200)의 표고점과 등고선을 따른다.
    동물 온실 터: 안에 등고선이 없고 동쪽은 곰실과 범실 뒤의 석축으로, 남쪽은 등고선 1줄로 끝난다. 표고점 57.2간(46.6m).
    도서고 터: 굵은 등고선(60간, 51.7m)이 건물을 한 바퀴 두른다.
    큰물새장 터: 안이 못이라 평평하다. 물이 땅 위에 보이도록 둘레 땅(39.9m)보다 0.7m 낮게 판다.
    맹금사와 공작사 터: 기단이 한 높이여서 평평하다.
    제실박물관 터: 석축 윗면(58.23m)보다 높은 서쪽과 북쪽의 땅을 깎는다. 낮은 동쪽과 남쪽은 그대로 둔다.
    배양실 터: 온실 7채가 서로 붙은 한 건물이어서 평평하다. z -440 북쪽은 terrain_north_changgyeong.json에서 같은 높이로 둔다.
    맹수사 터와 사자사·푸마사 터: 우리 바닥이 한 높이다. 맹수사 서쪽은 동물 온실 터의 비탈과 맞닿아, 온실 터가 있던 1967년까지와 그 뒤로 나눈다."""
    museum = [(-445, -215), (-386, -215), (-386, -170), (-445, -170)]
    nursery = [(-306, -440), (-270, -440), (-268, -408), (-303, -405)]
    bird = [(round(-246.75 + 27.5 * np.cos(a * np.pi / 12), 2), round(158.46 + 27.5 * np.sin(a * np.pi / 12), 2)) for a in range(24)]
    raptor, peafowl = [(-217, 20.5), (-207.5, 18.5), (-198, 62.5), (-207, 65.5)], [(-206, 79.5), (-195.5, 77.5), (-186, 114.5), (-196, 118.5)]
    beast, cats = [(-321.5, 30.5), (-308.5, 29.5), (-302, 91.5), (-317, 92.5)], [(-315, 11), (-283, 7), (-257, 4), (-256, 18), (-283, 25), (-314, 27)]
    zoo = [(-412, 50), (-400, 45), (-375, 44), (-345, 46), (-328, 50), (-322, 56), (-321, 66), (-317, 72), (-318, 84), (-328, 89), (-336, 99),
           (-342, 106), (-362, 106), (-378, 102), (-386, 109), (-404, 108), (-414, 96)]
    lib = [(-422, -7), (-416, -12), (-398, -12), (-389, -10), (-385, -5), (-386, 20), (-387, 28), (-392, 33), (-404, 31), (-416, 28), (-430, 21), (-424, 4)]
    H_zoo = H_now.copy()
    for c, v in _flat_terrace_cells(H_now, XX, ZZ, nx, zoo, 46.6, lambda p, q: 2.5 if min(p[0], q[0]) >= -328 else 10.0):
        H_zoo.flat[c] = v
    return [{
        "zone": "창경원 동물 온실 터 — 1912～1967년",
        "role": "patch",
        "year_from": 1912,
        "year_to": 1967,
        "cells": _flat_terrace_cells(H_now, XX, ZZ, nx, zoo, 46.6, lambda p, q: 2.5 if min(p[0], q[0]) >= -328 else 10.0),
        "basis": "장서각 RD04555 「昌德宮平面圖」(1/1200)의 표고점 57.2간과 등고선, 동쪽 석축. 지은 해와 헐린 해는 『한국동물원80년사 창경원 편』(서울특별시, 1993) 평면도의 글",
        "assumptions": RD04555_NOTE + "터의 가장자리 10m 는 둘레 땅으로 잇는 폭으로 둔 가정이다.",
        "confidence": "도면의 표고점과 등고선",
    }, {
        "zone": "창경원 도서고 터 — 1915～1992년",
        "role": "patch",
        "year_from": 1915,
        "year_to": 1992,
        "cells": _flat_terrace_cells(H_now, XX, ZZ, nx, lib, 51.7, lambda p, q: 4.0 if max(p[1], q[1]) <= -5 else 13.0),
        "basis": "장서각 RD04555 「昌德宮平面圖」(1/1200)에서 도서고(「舊藏書閣」)를 두른 굵은 등고선",
        "assumptions": RD04555_NOTE + "굵은 등고선에는 숫자가 없어, 동쪽 아래의 등고선 수와 표고점 57.2간에서 세어 60간으로 읽었다. 터의 가장자리 폭은 도면의 등고선 간격으로 정했다.",
        "confidence": "도면의 등고선, 숫자는 세어서 읽음",
    }, {
        "zone": "창경원 큰물새장 터 — 1918～1974년",
        "role": "patch",
        "year_from": 1918,
        "year_to": 1974,
        "cells": _flat_terrace_cells(H_now, XX, ZZ, nx, bird, 39.2, lambda p, q: 2.0),
        "basis": "장서각 RD04555 「昌德宮平面圖」(1/1200)의 「大水禽室」 윤곽과 못. 지은 해와 옮긴 해는 『한국동물원80년사 창경원 편』(서울특별시, 1993) 627쪽, 639쪽",
        "assumptions": "높이는 지금 땅(2023년 등고선)의 그 둘레 평균 39.9m에서 정했다. 바로 옆 표고점 53.7간(40.2m)과 0.3m 다르다. 못 바닥은 그보다 0.7m 낮게, 가장자리 2m 는 둘레 땅으로 잇는 폭으로 둔 가정이다.",
        "confidence": "도면의 윤곽, 높이는 가정",
    }, {
        "zone": "창경원 맹금사 터 — 1926～1975년",
        "role": "patch",
        "year_from": 1926,
        "year_to": 1975,
        "cells": _flat_terrace_cells(H_now, XX, ZZ, nx, raptor, 42.1, lambda p, q: 5.0),
        "basis": "장서각 RD04555 「昌德宮平面圖」(1/1200)의 윤곽과 『한국동물원80년사 창경원 편』(서울특별시, 1993) 112쪽 측면도(기단이 한 높이)",
        "assumptions": "높이는 지금 땅(2023년 등고선)에서 그 자리의 평균이다. 지은 해는 찾지 못해 RD04555가 그려진 3기부터로 두었다.",
        "confidence": "도면의 윤곽, 높이는 가정",
    }, {
        "zone": "창경원 공작사 터 — 1926～1975년",
        "role": "patch",
        "year_from": 1926,
        "year_to": 1975,
        "cells": _flat_terrace_cells(H_now, XX, ZZ, nx, peafowl, 41.1, lambda p, q: 5.0),
        "basis": "장서각 RD04555 「昌德宮平面圖」(1/1200)의 윤곽과 『한국동물원80년사 창경원 편』(서울특별시, 1993) 112쪽 측면도(기단이 한 높이)",
        "assumptions": "높이는 지금 땅(2023년 등고선)에서 그 자리의 평균이다. 지은 해는 찾지 못해 RD04555가 그려진 3기부터로 두었다.",
        "confidence": "도면의 윤곽, 높이는 가정",
    }, {
        "zone": "창경원 제실박물관 터 — 1908～1992년",
        "role": "patch",
        "year_from": 1908,
        "year_to": 1992,
        "cells": [c for c in _flat_terrace_cells(H_now, XX, ZZ, nx, museum, 58.0, lambda p, q: 7.0) if c[1] < H_now.flat[c[0]]],
        "basis": "제실박물관 본관 사진엽서의 석축과 마당, 장서각 RD04554·RD04555 「昌德宮平面圖」의 석축 선. 헐린 해는 『한국동물원80년사 창경원 편』(서울특별시, 1993) 643쪽",
        "assumptions": "석축 윗면을 본관 땅 높이 58.23m로 보고, 그보다 높은 지금 땅(최대 3m)을 깎았다. 비탈의 폭 7m 는 가정이다. 본관은 1911년에 지었지만 1기 화면에도 보이므로 1908년부터로 두었다.",
        "confidence": "사진과 도면의 윤곽, 높이는 가정",
    }, {
        "zone": "창경원 배양실 터 — 1908～1925년",
        "role": "patch",
        "year_from": 1908,
        "year_to": 1925,
        "cells": _flat_terrace_cells(H_now, XX, ZZ, nx, nursery, 51.5, lambda p, q: 6.0),
        "basis": "장서각 RD04554 「昌德宮平面圖」의 윤곽과 서울역사아카이브 창경원 사진첩의 배양실 사진(온실의 처마와 벽이 한 높이로 이어짐)",
        "assumptions": "높이는 지금 땅에서 그 자리의 평균이다. 가장자리 6m 는 둘레 땅으로 잇는 폭으로 둔 가정이다.",
        "confidence": "사진과 도면의 윤곽, 높이는 가정",
    }, {
        "zone": "창경원 맹수사 터 — 1923～1967년",
        "role": "patch",
        "year_from": 1923,
        "year_to": 1967,
        "cells": _flat_terrace_cells(H_zoo, XX, ZZ, nx, beast, 43.16, lambda p, q: 2.5),
        "basis": "장서각 RD04555 「昌德宮平面圖」(1/1200)의 「熊室」·「虎室」 윤곽, 옆의 표고점 55.3간(43.1m)과 『한국동물원80년사 창경원 편』(서울특별시, 1993) 106쪽, 110쪽 평면도",
        "assumptions": "높이는 지금 땅에서 그 자리의 평균이다. 가장자리 2.5m 는 둘레 땅으로 잇는 폭으로 둔 가정이다.",
        "confidence": "도면의 윤곽, 높이는 가정",
    }, {
        "zone": "창경원 맹수사 터 — 1968～1984년",
        "role": "patch",
        "year_from": 1968,
        "year_to": 1984,
        "cells": _flat_terrace_cells(H_now, XX, ZZ, nx, beast, 43.16, lambda p, q: 2.5),
        "basis": "장서각 RD04555 「昌德宮平面圖」(1/1200)의 「熊室」·「虎室」 윤곽, 옆의 표고점 55.3간(43.1m)과 『한국동물원80년사 창경원 편』(서울특별시, 1993) 106쪽, 110쪽 평면도",
        "assumptions": "높이는 지금 땅에서 그 자리의 평균이다. 가장자리 2.5m 는 둘레 땅으로 잇는 폭으로 둔 가정이다.",
        "confidence": "도면의 윤곽, 높이는 가정",
    }, {
        "zone": "창경원 사자사·푸마사 터 — 1927～1976년",
        "role": "patch",
        "year_from": 1927,
        "year_to": 1976,
        "cells": _flat_terrace_cells(H_now, XX, ZZ, nx, cats, 43.5, lambda p, q: 3.0),
        "basis": "장서각 RD04555 「昌德宮平面圖」(1/1200)의 「獅子室」 윤곽과 『한국동물원80년사 창경원 편』(서울특별시, 1993) 106쪽, 110쪽 평면도",
        "assumptions": "높이는 지금 땅에서 그 자리의 평균이다. 가장자리 3.0m 는 둘레 땅으로 잇는 폭으로 둔 가정이다.",
        "confidence": "도면의 윤곽, 높이는 가정",
    }]


def main():
    now_path = os.path.join(BASE_DIR, "viewer", "data", "terrain_now_2023.json")
    presets_path = os.path.join(BASE_DIR, "viewer", "data", "photo_presets.json")

    with open(now_path, "r", encoding="utf-8") as f:
        now23 = json.load(f)
    with open(presets_path, "r", encoding="utf-8") as f:
        presets = json.load(f)

    nx, nz = int(now23["nx"]), int(now23["nz"])
    bb = now23["bounds_m"]
    x_min, z_min, step = float(bb["x_min"]), float(bb["z_min"]), float(now23["step_m"])
    off_m = float(now23["offset_added_m"])
    H_now = np.array(now23["heights"], dtype=float).reshape((nz, nx))
    xs = x_min + np.arange(nx) * step
    zs = z_min + np.arange(nz) * step
    XX, ZZ = np.meshgrid(xs, zs)

    in_site, zone_masks = build_zone_masks(XX, ZZ)
    zone_cell_counts = {z: int(np.sum(zm)) for z, zm in zone_masks.items()}
    depth_now_cache = _priority_flood_filled(H_now) - H_now
    tracker = SourceTracker(zone_masks)

    c1600, drawings, maps, outp = load_drawing_and_map_specs()
    ex_spec = load_excavation_specs()
    south_pre2004 = load_era6_south_pre2004()

    # 1. 초기 등고선·고지도 공통 원지형 기준면 합성
    H_stage_draw, H_hist_base, ne_meta = build_1600_and_early_contour_base(
        H_now, XX, ZZ, x_min, z_min, step, c1600, maps
    )

    rows_out = [
        {
            "zone": "격자 전체(바탕 · 2023년 수치지형도)",
            "role": "base",
            "year_from": None,
            "year_to": None,
            "cells": "data/terrain_now_2023.json",
            "basis": f"국토지리정보원 2023년 1:5,000 수치지형도(37705068s) 등고선·표고점 최소곡률 장력 스플라인(T=0.75) + {off_m:.2f}m (본관 (0,0)=52.25m 고정).",
            "confidence": "실측 수치지형도",
        }
    ]

    yh_spec = ex_spec["ex2010_khis2024_yeonghuijeon"]
    m57 = maps["map_1957_seoul_12500_sheetD"]
    raw_57_pts = [(float(p[0]), float(p[1]), float(c["viewer_m"])) for c in m57["contours"] for p in c["pts"]]

    period_grids = {}
    period_raw_grids = {}
    period_cells_sha256 = {}

    for period_lbl, yf, yt, y_mid, zone_title in PERIOD_DEFS:
        if yf == 1978:
            H_p = build_era6_1978_2001_surface(H_now, XX, ZZ, x_min, z_min, step, tracker, ex_spec, south_pre2004)
        else:
            H_p = H_hist_base.copy()
            apply_period_drawings_and_maps(
                H_p, period_lbl, y_mid, H_now, H_stage_draw, H_hist_base, ne_meta,
                XX, ZZ, x_min, z_min, step, tracker, drawings, maps, outp, apply_1957=True,
            )
            apply_ward_yard_and_1908_sightline(H_p, period_lbl, y_mid, H_now, XX, ZZ, x_min, z_min, step, tracker, ex_spec)
            apply_northeast_excavations(H_p, period_lbl, y_mid, H_now, XX, ZZ, x_min, z_min, step, tracker, ex_spec)
            apply_building_pads(H_p, period_lbl, y_mid, H_now, XX, ZZ, x_min, z_min, step, tracker)

        if period_lbl == "1911～1923":
            period_raw_grids[period_lbl] = H_p.copy()
        H_p = _finalize_surface(H_p, H_now, XX, ZZ, in_site, depth_now_cache)

        # 최종 후처리 완료 격자 H_p 에서 영희전·함춘문·1957 등고선·1948~49 암거 수치를 직접 실측해 원장 문구를 100% 일치시킴
        if yf < 1978:
            g_court = sample_grid(H_p, 36.0, -226.0, x_min, z_min, step)
            g_ian = sample_grid(H_p, 22.0, -227.0, x_min, z_min, step)
            g_sin = sample_grid(H_p, 81.07, -227.29, x_min, z_min, step)
            if y_mid <= 1945:
                yh_lbl = (
                    f"{yh_spec['source_pdf']} · 2016 한울 p.52(ex2010 공식요약) "
                    f"(1~3기 원지반 최종격자 정전 마당 {g_court:.2f}m·이안청 단상 {g_ian:.2f}m·함춘문 {g_sin:.2f}m)"
                )
            else:
                yh_lbl = (
                    f"{yh_spec['source_pdf']} · 2016 한울 p.52(ex2010 공식요약) "
                    f"(4~5기 해방 후 1차 성토 선형 가정 최종격자 정전 마당 {g_court:.2f}m·이안청 단상 {g_ian:.2f}m·함춘문 {g_sin:.2f}m)"
                )
            tracker.update_source_label("ex2010_2024cad_yeonghuijeon", period_lbl, yh_lbl)

        if y_mid >= 1946 and yf < 1978:
            # 1957 등고선 비적용 동반 격자를 최종 후처리까지 동일 실행해 실제 움직인 점 수·잔차를 시기별 실측
            H_no57 = H_hist_base.copy()
            apply_period_drawings_and_maps(
                H_no57, period_lbl, y_mid, H_now, H_stage_draw, H_hist_base, ne_meta,
                XX, ZZ, x_min, z_min, step, None, drawings, maps, outp, apply_1957=False,
            )
            apply_ward_yard_and_1908_sightline(H_no57, period_lbl, y_mid, H_now, XX, ZZ, x_min, z_min, step, None, ex_spec)
            apply_northeast_excavations(H_no57, period_lbl, y_mid, H_now, XX, ZZ, x_min, z_min, step, None, ex_spec)
            apply_building_pads(H_no57, period_lbl, y_mid, H_now, XX, ZZ, x_min, z_min, step, None)
            H_no57 = _finalize_surface(H_no57, H_now, XX, ZZ, in_site, depth_now_cache)

            moved_resids = []
            all_resids = []
            for px, pz, elev in raw_57_pts:
                gp = sample_grid(H_p, px, pz, x_min, z_min, step)
                g0 = sample_grid(H_no57, px, pz, x_min, z_min, step)
                all_resids.append(abs(gp - elev))
                if abs(gp - g0) > 0.05:
                    moved_resids.append(abs(gp - elev))
            n_moved = len(moved_resids)
            n_excl = len(raw_57_pts) - n_moved
            m_err_moved = float(np.mean(moved_resids)) if moved_resids else 0.0
            m_err_all = float(np.mean(all_resids)) if all_resids else 0.0
            tracker.update_source_label(
                "map_1957_seoul_12500_contours",
                period_lbl,
                (
                    f"seoulmuseum_1957_seoul_12500_sheetD.jpg (최종격자 기준 총 {len(raw_57_pts)}점 중 실제 반영 {n_moved}점, "
                    f"미반영 {n_excl}점, 최대 가중치 0.78, 반영점 평균 잔차 {m_err_moved:.2f}m·전체 평균 {m_err_all:.2f}m) + 1958 약학대학 부지"
                ),
            )

            culv_desc = []
            for vec in m57["culvert_drainage_checks_1948_49"]["vectors"]:
                fx, fz = vec["from_xz"]
                tx, tz = vec["to_xz"]
                hf = sample_grid(H_p, fx, fz, x_min, z_min, step)
                ht = sample_grid(H_p, tx, tz, x_min, z_min, step)
                culv_desc.append(f"{vec['name']}({hf:.2f}->{ht:.2f}m, Δ{hf - ht:+.2f}m)")
            tracker.update_source_label(
                "culverts_1948_49_drainage_check",
                period_lbl,
                "1948~49 암거도(nak_0000022599·37892·39370) 4선 최종격자 하향 배수 검증: " + ", ".join(culv_desc),
            )

        register_verified_photo_and_camera_checks(
            H_p, period_lbl, yf, yt, XX, ZZ, x_min, z_min, step, presets, tracker, zone_masks, in_site
        )
        # 바탕과 2cm 안쪽인 칸은 바탕으로 되돌려 원장과 패치 칸이 어긋나지 않게 한다
        H_p = np.where(np.abs(H_p - H_now) <= 0.021, H_now, H_p)
        period_grids[period_lbl] = H_p
        if yf <= 1945:
            used = {(r.get("zone"), z) for r in tracker.records if r.get("period") == period_lbl and r.get("source_id") == "maps_1907_1914_1922_1937_1946" for z in (r.get("zone_cells") or {})}
            for z in ("북쪽 병동 터", "남서쪽 외래본관 터", "남쪽 앞마당·진입로·둑", "남서쪽 둔덕", "북쪽 언덕"):
                if not any(z == u[1] for u in used):
                    tracker.record_unused(
                        period_lbl, "지형도", z,
                        "1:10,000 옛 지도(1907·1914·1922·1937)의 사면·표고 어림보다 1:600 고해상도 도면에 적힌 등고선 숫자(2척 간격)가 자세해 그 숫자를 따름. 남서쪽 둔덕의 줄에는 도면에 숫자가 없어 136척 줄부터 차례로 세어 정했고(가정), 가장 안쪽 줄이 148척(해발 39.2m)임. 1922년 지도의 둔덕 표고 39.5m는 그 줄과 다음 줄 150척(39.8m) 사이에 듦",
                        "scripts/terrain_sources/contour_1600_hires.json", set_by="자료",
                    )

        diff_mask = in_site & (np.abs(H_p - H_now) > 0.01)
        izs, ixs = np.where(diff_mask)
        cells = [[int(iz * nx + ix), round(float(H_p[iz, ix]), 2)] for iz, ix in zip(izs, ixs)]
        period_cells_sha256[period_lbl] = hashlib.sha256(
            json.dumps(cells, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

        rows_out.append({
            "zone": zone_title,
            "role": "patch",
            "scope": "site",
            "year_from": yf,
            "year_to": yt,
            "cells": cells,
            "basis": tracker.compile_period_basis(period_lbl),
            "assumptions": "실행 사료 원장(viewer/data/terrain_sources_used.json)의 각 사료별 assumption 기록에서 자동 집계됨.",
            "confidence": "다중 1차 사료(발굴·설계도·고지도·사진) 단일 합성",
            "criteria": tracker.compile_period_criteria(period_lbl),
        })

    # 세부 연도 보조 행(행 8): 1921~1923년(2기 후기) — 2기 지형(1911~1923, 1928년 석축 미혼입·격리실 동남 절개 비탈 유지) 위에서
    # 외래본관 완공 전 자연사면(nak_37726 가는 선 217점) 확정 및 북동 대지(ex2021 1921~1923 전이층 -0.85m)·동남 진입로 초입 정비 반영
    H_p2 = period_grids["1911～1923"]
    H_1922 = period_raw_grids["1911～1923"].copy()
    pts_pre = outp["pre_1923_natural_slope"]["points"]
    pre_idx_set = set()
    for pt in pts_pre:
        ci = int(pt["cell_index"])
        iz, ix = divmod(ci, nx)
        H_1922[iz, ix] = round(float(pt["y_m"]), 2)
        pre_idx_set.add(ci)
    # 북동 대지는 1911~1923년 행의 1:600 고해상도 등고선을 그대로 쓴다(발굴 층 높이와의 차이: 의학도서관 터 2구역과 정신병실은 0.5m 안쪽, 의대 본관 중정은 1.2m 넘게 높음, 2026-12-26)
    H_1922 = _finalize_surface(H_1922, H_now, XX, ZZ, in_site, depth_now_cache)

    aux_cells_map = {}
    for pt in pts_pre:
        ci = int(pt["cell_index"])
        iz, ix = divmod(ci, nx)
        aux_cells_map[ci] = round(float(H_1922[iz, ix]), 2)
    diff_22 = in_site & (np.abs(H_1922 - H_p2) > 0.01)
    for iz, ix in zip(*np.where(diff_22)):
        ci = int(iz * nx + ix)
        aux_cells_map[ci] = round(float(H_1922[iz, ix]), 2)
    pre_cells = [[ci, aux_cells_map[ci]] for ci in sorted(aux_cells_map)]
    if pre_cells:
        rows_out.append({
            "zone": "남서쪽 외래본관 터 — 1921~1923년 외래본관 완공 전 자연사면 유지",
            "role": "patch",
            "year_from": 1921,
            "year_to": 1923,
            "cells": pre_cells,
            "basis": "실행 사료 원장 자동 생성: nak_37726_37739_outpatient_1923 (1923 종단면 No.1~4 가는 선 공사 전 자연사면), 1928년 석축 절토 미혼입",
            "confidence": "1923 실측 설계도면",
        })

    rows_out.append(geongeukdang_yard_row(H_now, XX, ZZ, nx))
    rows_out.extend(changgyeongwon_terrace_rows(H_now, XX, ZZ, nx))

    build_prov_sha = compute_build_provenance_digest(tracker.records, period_cells_sha256)

    tp_out = {
        "description": (
            f"대한의원 연건동 일대 1~7기 연도별 지형 대장 (scripts/build_terrain_periods.py 단일 재현형 파이프라인 생성본). "
            f"바탕(행 0, 2023 수치지형도 +{off_m:.2f}m) 위에 시기별 단일 합성 표면(행 1~8: 1908~1910 · 1911~1923 · 1924~1925 · 1926~1934 · 1935~1945 · 1946~1967 · 1968~1977 · 1978~2001)과 "
            "1921~1923 외래본관 완공 전 자연사면 세부 행(행 9)만 두며, "
            "모든 criteria·basis 는 실측 격자 차분(|ΔH|>0.01m)과 광선/배수 검증으로 작성된 viewer/data/terrain_sources_used.json 에서 자동 생성된다."
        ),
        "generator": "scripts/build_terrain_periods.py",
        "sources_ledger": "data/terrain_sources_used.json",
        "nx": nx,
        "nz": nz,
        "era_default_year": {"1": 1908, "2": 1925, "3": 1945, "4": 1967, "5": 1977, "6": 2001, "7": 2023},
        "era_bounds": [
            {"era": 0, "max_year": 1907},
            {"era": 1, "max_year": 1910},
            {"era": 2, "max_year": 1925},
            {"era": 3, "max_year": 1945},
            {"era": 4, "max_year": 1967},
            {"era": 5, "max_year": 1977},
            {"era": 6, "max_year": 2001},
            {"era": 7, "max_year": None},
        ],
        "zones": list(ZONES),
        "zone_cell_counts": zone_cell_counts,
        "zone_cell_counts_note": "병원 터(x: -225~280m, z: -405~348m, 총 15,402칸) 내 상호배타 7개 구역별 5m 격자 칸 수.",
        "criteria_note": "각 시기 행의 criteria 와 basis 는 scripts/build_terrain_periods.py 실행 중 실측 격자 차분(|ΔH|>0.01m) 또는 광선·위치 검증을 수행한 사료 레코드(viewer/data/terrain_sources_used.json)에서만 자동 생성된다.",
        "rows": rows_out,
    }

    ledger_out = {
        "generator": "scripts/build_terrain_periods.py",
        "build_provenance_sha256": build_prov_sha,
        "period_cells_sha256": period_cells_sha256,
        "union_patched_cells_by_period_zone": tracker.union_patched_cells_summary(),
        "total_executed_records": len(tracker.records),
        "total_height_records": sum(1 for r in tracker.records if r.get("how") == "높이"),
        "total_verification_records": sum(1 for r in tracker.records if r.get("role") in ("verification", "base_reference")),
        "total_unused_records": len(tracker.unused_records),
        "zone_cell_counts": zone_cell_counts,
        "input_vector_files": [
            "scripts/terrain_sources/contour_1600_3sheets.json",
            "scripts/terrain_sources/contour_1600_hires.json",
            "scripts/terrain_sources/building_pads_1600.json",
            "scripts/terrain_sources/drawings_1910_1930.json",
            "scripts/terrain_sources/maps_contours_1907_1957.json",
            "scripts/terrain_sources/outpatient_1923_37726.json",
            "scripts/terrain_sources/excavations_22.json",
            "scripts/terrain_sources/era6_south_pre2004.json",
        ],
        "records": tracker.records,
        "executed_sources": tracker.records,
        "unused_declarations": tracker.unused_records,
    }

    out_tp_path = os.path.join(BASE_DIR, "viewer", "data", "terrain_periods.json")
    out_ledger_path = os.path.join(BASE_DIR, "viewer", "data", "terrain_sources_used.json")
    with open(out_tp_path, "w", encoding="utf-8") as f:
        json.dump(tp_out, f, ensure_ascii=False, separators=(",", ":"))
    with open(out_ledger_path, "w", encoding="utf-8") as f:
        json.dump(ledger_out, f, ensure_ascii=False, indent=2)

    print(f"Built {out_tp_path} (rows={len(rows_out)}) and {out_ledger_path} (records={len(tracker.records)}, prov={build_prov_sha[:12]}).")


if __name__ == "__main__":
    main()
