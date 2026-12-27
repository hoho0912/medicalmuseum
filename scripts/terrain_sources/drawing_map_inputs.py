#!/usr/bin/env python3
"""건축·토목 설계도면(1906~1930) 및 고지도 등고선(1907~1957) 수치 입력·격자 구속 모듈."""
import json
import math
import os
import numpy as np
from matplotlib.path import Path
from .grid_solver import (
    blend_poly,
    densify_poly,
    gauss2d,
    sample_grid,
    taper_to_site_boundary,
    triangulate_on_grid,
)
from .map_1957_inputs import apply_1957_contours_and_culverts

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
SHAKU_2_M = 20.0 / 33.0  # 1:600 도면 2척 등고선 간격 = 0.60606m
# 1:600 고해상도 등고선에서 가장 긴 변이 이 길이(m)를 넘는 삼각형은 쓰지 않는다(None 이면 가리지 않음).
# 그 안의 칸에는 줄을 세어 매긴 앞 등고선 면을 두고, 두 면의 차이를 가까운 칸에서 구해 HIRES_EDGE_BLEND_M 까지 줄여 가며 더한다.
HIRES_MAX_EDGE_M = 150.0
HIRES_EDGE_BLEND_M = 60.0


def load_drawing_and_map_specs():
    with open(os.path.join(SRC_DIR, "contour_1600_3sheets.json"), "r", encoding="utf-8") as f:
        c1600 = json.load(f)
    with open(os.path.join(SRC_DIR, "drawings_1910_1930.json"), "r", encoding="utf-8") as f:
        drawings = json.load(f)
    with open(os.path.join(SRC_DIR, "maps_contours_1907_1957.json"), "r", encoding="utf-8") as f:
        maps = json.load(f)
    with open(os.path.join(SRC_DIR, "outpatient_1923_37726.json"), "r", encoding="utf-8") as f:
        outp = json.load(f)
    return c1600, drawings, maps, outp


def load_contour_1600_hires():
    with open(os.path.join(SRC_DIR, "contour_1600_hires.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def hires_contour_surface(XX, ZZ, fallback):
    """1:600 3매 고해상도판에 적힌 숫자(척)로 만든 땅 면과 그 면을 쓸 정도(0~1)를 돌려준다.

    등고선 점에서 38m 안은 도면 면을 그대로 쓰고 62m까지 서서히 fallback 으로 넘긴다.
    가장 긴 변이 HIRES_MAX_EDGE_M 을 넘는 삼각형 안의 칸은 등고선이 없는 곳이므로 fallback 으로 넘긴다.
    """
    d = load_contour_1600_hires()
    datum_s, datum_m = float(d["datum_shaku"]), float(d["datum_viewer_m"])
    pts = np.array(
        [[x, z, datum_m + (float(v) - datum_s) * 10.0 / 33.0] for v, arr in d["points"].items() for x, z in arr],
        dtype=float,
    )
    pl = d["plateau"]
    inside = Path(np.array(pl["polygon"], dtype=float))
    gx, gz = np.meshgrid(np.arange(-80.0, 90.0, 7.0), np.arange(-145.0, 30.0, 7.0))
    gp = np.column_stack([gx.ravel(), gz.ravel()])
    gp = gp[inside.contains_points(gp)]
    near = np.array([np.min(np.hypot(pts[:, 0] - a, pts[:, 1] - b)) for a, b in gp])
    gp = gp[near > 3.0]
    pts = np.vstack([pts, np.column_stack([gp, np.full(len(gp), datum_m + (float(pl["shaku"]) - datum_s) * 10.0 / 33.0)])])
    # 같은 자리의 점을 솎아 넓은 평지의 삼각형이 길어지지 않게 하고, 같은 칸의 다른 숫자는 모두 남긴다
    key = np.round(np.column_stack([pts[:, 0] / 2.4, pts[:, 1] / 2.4, pts[:, 2] / 0.3])).astype(int)
    _, idx = np.unique(key, axis=0, return_index=True)
    pts = pts[np.sort(idx)]
    H = triangulate_on_grid(list(pts), XX, ZZ, fallback, max_edge_m=HIRES_MAX_EDGE_M, blend_m=HIRES_EDGE_BLEND_M)
    dist = np.full(XX.shape, 1e9)
    for i in range(0, len(pts), 400):
        q = pts[i:i + 400]
        d2 = (XX[..., None] - q[:, 0]) ** 2 + (ZZ[..., None] - q[:, 1]) ** 2
        dist = np.minimum(dist, np.sqrt(d2.min(axis=-1)))
    w = np.clip((62.0 - dist) / 24.0, 0.0, 1.0)
    w = 0.5 - 0.5 * np.cos(np.pi * w)
    return H, w


def _outer_boundary_ring(H_now, x_min, z_min, step):
    ring = []
    for x in np.linspace(-235.0, 290.0, 60):
        ring.append(np.array([x, -412.0, sample_grid(H_now, x, -412.0, x_min, z_min, step)]))
        ring.append(np.array([x, 355.0, sample_grid(H_now, x, 355.0, x_min, z_min, step)]))
    for z in np.linspace(-412.0, 355.0, 60):
        ring.append(np.array([-235.0, z, sample_grid(H_now, -235.0, z, x_min, z_min, step)]))
        ring.append(np.array([290.0, z, sample_grid(H_now, 290.0, z, x_min, z_min, step)]))
    return ring


def _collect_1600_and_drawing_contours(c1600, maps):
    """1:600 3매 등고선(북동 단절선 x>12, z<-190 안쪽 구간만 선별 접합 보정) + 1910 54-1 + 18030 등고선 제어점 수집."""
    ctrl = []
    ne_corrected_pts = 0
    ne_polylines_corrected = 0
    for item in c1600:
        base_idx = float(item["index"])
        ne_shift = float(item.get("ne_index_shift", 0.0))
        pts = item["pts"]
        if ne_shift != 0.0:
            ne_polylines_corrected += 1
        for p0, p1 in zip(pts[:-1], pts[1:]):
            in0 = (p0[0] > 12.0 and p0[1] < -190.0)
            in1 = (p1[0] > 12.0 and p1[1] < -190.0)
            # 축대 단절선(x>12, z<-190) 바깥 점에는 보정이 번지지 않도록 경계 가로지르는 선분은 양 끝점만 분리 투입
            e0 = 52.25 + (base_idx + (ne_shift if in0 else 0.0)) * SHAKU_2_M
            e1 = 52.25 + (base_idx + (ne_shift if in1 else 0.0)) * SHAKU_2_M
            if in0 != in1 and ne_shift != 0.0:
                ctrl.append(np.array([p0[0], p0[1], e0], dtype=float))
                ctrl.append(np.array([p1[0], p1[1], e1], dtype=float))
                ne_corrected_pts += 1
            else:
                seg_pts = densify_poly([[p0[0], p0[1], e0], [p1[0], p1[1], e1]], spacing=5.0)
                ctrl.extend(seg_pts)
                if in0 and ne_shift != 0.0:
                    ne_corrected_pts += len(seg_pts)

    for c in maps["plan_1910_54_1_contours"]["contours"]:
        elev = float(c["elev_m"])
        ctrl.extend(densify_poly([[p[0], p[1], elev] for p in c["pts"]], spacing=5.0))
    for c in maps["plan_18030_nw_contours"]["contours"]:
        elev = float(c["elev_m"])
        ctrl.extend(densify_poly([[p[0], p[1], elev] for p in c["pts"]], spacing=5.0))
    return ctrl, {"ne_polylines_corrected": ne_polylines_corrected, "ne_corrected_pts": ne_corrected_pts}


def build_1600_and_early_contour_base(H_now, XX, ZZ, x_min, z_min, step, c1600, maps):
    """단계 1(도면 등고선 기반면 H_stage_draw)과 단계 2(고지도·표고점·앞마당 합성면 H_hist_base)를 순차 생성한다."""
    ring = _outer_boundary_ring(H_now, x_min, z_min, step)
    ctrl_draw, ne_meta = _collect_1600_and_drawing_contours(c1600, maps)

    # 단계 1: 1:600 3매(북동 -5/-6선 보정) + 1910 54-1 + 18030 순수 도면 기반면
    H_draw_tri = gauss2d(triangulate_on_grid(ctrl_draw + ring, XX, ZZ, H_now), sigma=0.80)
    H_stage_draw = H_draw_tri.copy()
    # 고해상도판(2026-12-25)에 적힌 숫자로 만든 면이 덮는 곳은 줄을 세어 매긴 앞 등고선 대신 그 면을 쓴다
    H_hi, w_hi = hires_contour_surface(XX, ZZ, H_draw_tri)
    H_hi = gauss2d(H_hi, sigma=0.45)
    H_stage_draw = w_hi * H_hi + (1.0 - w_hi) * H_stage_draw
    taper_to_site_boundary(H_stage_draw, H_now, XX, ZZ, margin_m=28.0)

    # 단계 2: 1907·1914 사면 벡터 추가 삼각보간 + 남쪽 앞마당/둔덕 + 1922·1937·1946 표고점 구속
    ctrl_maps = list(ctrl_draw) + list(ring)
    for vec in maps["early_maps_1907_1914_slope_guides"]["ridge_and_slope_vectors"]:
        ctrl_maps.extend(densify_poly(vec["pts_xyz"], spacing=8.0))
    H_base = gauss2d(triangulate_on_grid(ctrl_maps, XX, ZZ, H_now), sigma=0.80)
    taper_to_site_boundary(H_base, H_now, XX, ZZ, margin_m=28.0)

    # 남쪽 앞마당·진입로·남동 둑·낮은 밭·남서 둔덕·원형화단 다중 사료 정밀 표면
    fc_pts = []
    fc_pts += densify_poly([[-30, 12, 52.10], [-10, 12, 52.22], [0, 12, 52.22], [15, 12, 52.15], [35, 12, 51.80], [55, 12, 51.20], [75, 12, 50.20]], 4.0)
    fc_pts += densify_poly([[-22, 26, 51.50], [-10, 26, 51.52], [0, 28, 51.50], [15, 28, 51.45], [35, 28, 51.10], [56, 26, 50.55], [72, 26, 49.70]], 4.0)
    fc_pts += densify_poly([
        [-110, 113, 44.80], [-95, 108, 45.85], [-80, 102, 47.20], [-63, 94, 48.75], [-45, 86, 49.45],
        [-32, 78, 49.75], [-20, 70, 50.10], [-8, 53, 50.55], [2, 41, 51.10], [18, 36, 51.00],
        [35, 42, 50.55], [44, 38, 50.45], [65, 32, 49.85], [78, 36, 49.00], [92, 40, 47.70]
    ], 3.5)
    fc_pts += densify_poly([
        [-46, 98, 48.35], [-32, 91, 47.90], [-14, 78, 45.80], [-10, 66, 45.85], [-2, 63, 45.70],
        [11, 49, 45.80], [22, 47, 45.95], [36, 52, 46.60], [54, 48, 47.55], [78, 50, 48.55], [88, 56, 47.90]
    ], 3.5)
    fc_pts += densify_poly([
        [-34, 108, 51.00], [-30, 120, 50.30], [-25, 132, 49.40], [-24, 148, 48.60], [-22, 165, 48.00], [-18, 185, 46.90], [-15, 205, 45.60]
    ], 4.0)
    fc_pts += densify_poly([
        [-22, 106, 45.45], [-16, 120, 45.00], [-12, 132, 44.60], [-11, 148, 44.15], [-10, 165, 43.75], [-6, 185, 43.45], [-4, 205, 43.20]
    ], 4.0)
    for p in [
        [-4, 72, 45.45], [14, 90, 44.95], [6, 115, 44.50], [20, 132, 43.75], [8, 150, 43.60], [20, 150, 43.40],
        [12, 170, 43.30], [18, 195, 42.95], [62, 58, 48.05], [72, 69, 47.80], [72, 95, 46.25], [75, 125, 45.00], [80, 160, 43.90]
    ]:
        fc_pts.append(np.array(p, dtype=float))
    fc_ring = [[-118, 105], [-92, 80], [-60, 45], [-32, 18], [0, 14], [45, 14], [82, 18], [112, 40], [112, 155], [92, 215], [40, 225], [-25, 222], [-82, 195], [-118, 140]]
    for i in range(len(fc_ring)):
        a, b = np.array(fc_ring[i], float), np.array(fc_ring[(i + 1) % len(fc_ring)], float)
        for t in np.linspace(0.0, 1.0, 5, endpoint=False):
            p = a + t * (b - a)
            fc_pts.append(np.array([p[0], p[1], sample_grid(H_base, p[0], p[1], x_min, z_min, step)]))
    H_fc = gauss2d(triangulate_on_grid(fc_pts, XX, ZZ, H_base), sigma=0.65)
    blend_poly(H_base, [[-108, 112], [-82, 92], [-46, 76], [-22, 52], [-10, 32], [22, 30], [65, 28], [102, 46], [105, 105], [96, 175], [65, 205], [5, 208], [-42, 200], [-74, 155]], H_fc, XX, ZZ, x_min, z_min, step, skirt_m=14.0)

    # 남서 둔덕 (1922 39,5 = 52.94m, 1946 △40 = 52.86m, 북측 어깨 52.05m)
    d_pk = np.hypot((XX - (-48.0)) / 14.0, (ZZ - 120.0) / 13.0)
    knoll_t = 53.00 - 0.55 * np.clip(d_pk ** 2, 0.0, 1.5)
    w_d10 = np.exp(-0.5 * (((XX - (-44.5)) / 7.5) ** 2 + ((ZZ - 108.5) / 6.5) ** 2))
    knoll_t = (1.0 - w_d10) * knoll_t + w_d10 * 52.05
    w_22 = np.exp(-0.5 * (((XX - (-39.5)) / 7.0) ** 2 + ((ZZ - 125.0) / 7.0) ** 2))
    knoll_t = (1.0 - w_22) * knoll_t + w_22 * 52.94
    w_46 = np.exp(-0.5 * (((XX - (-52.8)) / 6.5) ** 2 + ((ZZ - 111.2) / 6.5) ** 2))
    knoll_t = (1.0 - w_46) * knoll_t + w_46 * 52.86
    blend_poly(H_base, [[-63, 106], [-40, 105], [-36, 125], [-46, 132], [-63, 130]], knoll_t, XX, ZZ, x_min, z_min, step, skirt_m=10.0)

    # 위의 어림 면(1907·1914 사면, 앞마당·둔덕·북쪽 언덕 어림)은 고해상도 등고선이 덮지 않는 곳에만 남긴다
    H_base[:] = w_hi * H_hi + (1.0 - w_hi) * H_base

    # 창경궁 앞길 남쪽 구간(길 동쪽 끝선 서쪽)은 도면에 등고선이 없어 길 높이가 이어지는 지금 땅을 둔다
    blend_poly(H_base, [[-225, 92], [-171, 92], [-163, 130], [-158, 162], [-153, 200], [-225, 200]], H_now, XX, ZZ, x_min, z_min, step, skirt_m=5.0)
    # 대한의원 정문 앞 길: 1:600 도면에서 길 동쪽 끝선에 닿는 등고선(112·110·108·106·104척)의 서쪽 끝 점을 차례로 이어 길 높이로 쓴다.
    # 도면은 길 위에 등고선을 그리지 않았으므로 길을 가로지르는 쪽으로는 같은 높이로 둔다(가정). 사진의 계산 높이는 쓰지 않는다.
    hc = load_contour_1600_hires()
    hc_s, hc_m = float(hc["datum_shaku"]), float(hc["datum_viewer_m"])
    gate_ends = []
    for v in (112, 110, 108, 106, 104, 102, 100):
        ends = [q for q in hc["points"].get(str(v), []) if -185.0 <= q[0] <= -140.0 and 60.0 <= q[1] <= 230.0]
        if ends:
            w_end = min(ends, key=lambda q: q[0])
            gate_ends.append((float(w_end[1]), hc_m + (v - hc_s) * 10.0 / 33.0))
    gate_ends.sort()
    if len(gate_ends) >= 2:
        road_gate = np.interp(ZZ, [g[0] for g in gate_ends], [g[1] for g in gate_ends])
        blend_poly(H_base, [[-184, 86], [-166, 86], [-159, 104], [-155, 124], [-158, 132], [-184, 132]], road_gate, XX, ZZ, x_min, z_min, step, skirt_m=8.0)

    # 원형화단 (0, 28) = 51.50m 및 본관 (0, 0) = 52.25m
    blend_poly(H_base, [[-14, 22], [14, 22], [14, 34], [-14, 34]], 51.50, XX, ZZ, x_min, z_min, step, skirt_m=6.0)
    blend_poly(H_base, [[-25, -14], [26, -14], [26, 8], [-25, 8]], 52.25, XX, ZZ, x_min, z_min, step, skirt_m=6.0)
    taper_to_site_boundary(H_base, H_now, XX, ZZ, margin_m=28.0)
    return H_stage_draw, H_base, ne_meta


def apply_period_drawings_and_maps(
    H, period, year_mid, H_now, H_stage_draw, H_hist_base, ne_meta, XX, ZZ, x_min, z_min, step, tracker, drawings, maps, outp,
    apply_1957=True,
):
    """시기별 실측 건축·토목 도면 및 고지도 구속을 실행하고 실측 격자 차분으로 원장에 기록한다."""
    nz, nx = H.shape
    in_site = (XX >= -225.0) & (XX <= 280.0) & (ZZ >= -405.0) & (ZZ <= 348.0)

    # 기반 등고선(도면) 및 초기 고지도(지형도) 실측 차분 기록
    if tracker is not None:
        tracker.record_height(
            "plan_1600_3sheets_and_1910_54_1",
            period,
            "도면",
            (
                f"nak_0000037715·39947·39316 고해상도판에 적힌 숫자 98~182척(2척 간격, 뷰어 높이 = 52.25 + (숫자-146.4)×10/33, 발굴보고서 높이 4곳과 1918년 땅의 차이: 의학도서관 터 2구역 근대층 윗면 해발 28.5~28.95m에 29.04m·정신병실 줄기초 26.8~27.5m에 27.38m·영희전 신문 기단 31.18m에 31.08m로 3곳은 0.5m 안쪽이고, 의대 본관 중정은 26.8m 아래에 28.02m로 1.2m 넘게 높음) + 덮지 않는 곳만 앞 판독 등고선(북동 시트 접합·축대 단절선 x>12·z<-190 안쪽 "
                f"{ne_meta['ne_polylines_corrected']}개 선 선별 편차 +1.23~+5.92m·영희전 마당 +3.45m·구 평균 +3.73m을 "
                f"1910 54-1·2024 CAD 기준으로 선별 보정 {ne_meta['ne_corrected_pts']}점 투입, 54-1 대비 평균잔차 0.10m) "
                "+ nak_0000037710(1910 54-1) + nak_0000018030"
            ),
            (1910 <= year_mid <= 1934),
            H_now,
            H_stage_draw,
            in_site,
            assumption=(
                "북동 시트 접합·축대 너머 선별 편차(+1.23~+5.92m, 영희전 마당 +3.45m, 구 전체 평균 +3.73m) 확인 및 1910 54-1·2024 CAD 기준 선별 정합 적용"
                if (1910 <= year_mid <= 1934)
                else "1910·1916~1923년 부지 등고선 도면의 원지형 기복(북동 시트 접합·축대 너머 +1.23~+5.92m·+3.73m 선별 보정 포함)이 토목 개변 구역 외에서 연속 유지됨"
            ),
        )
        tracker.record_height(
            "maps_1907_1914_1922_1937_1946",
            period,
            "지형도",
            "commons_1907_keijo_10k·1914 시가강계도/명세신지도 사면 구속 + commons_1922_keijo_10k(39,5=52.94m·37,1=50.57m·45=59.50m)·commons_1937_keijo3_10k(47,7=60.45m)·ams_1946_seoul(△40=52.86m)",
            (1908 <= year_mid <= 1967),
            H_stage_draw,
            H_hist_base,
            in_site,
            assumption="초기 지도 능선·곡저 경사 벡터와 육지측량부·AMS 실측 표고점(+13.50m 환산)으로 구릉·앞마당·둔덕 기준 표고를 고정함",
        )

    # (A) 1911~1923 해부실 (37716 施工面五尺 44.95m & 40068 토류석원)
    if 1911 <= year_mid <= 1923:
        H_b = H.copy()
        aspec = drawings["nak_37716_40068_1916_anatomy_and_dorm_wall"]
        blend_poly(H, aspec["autopsy_1916_spec"]["pad_polygon"], aspec["autopsy_1916_spec"]["autopsy_pad_m"], XX, ZZ, x_min, z_min, step, skirt_m=12.0)
        blend_poly(H, [[78.0, 42.0], [128.5, 5.0], [135.5, 14.8], [85.5, 51.8]], 46.50, XX, ZZ, x_min, z_min, step, skirt_m=14.0)
        if tracker is not None:
            tracker.record_height(
                "nak_37716_40068_anatomy_dorm_1916", period, "도면",
                "자료정리_20261210/02_도면/nak_0000037716.jpg(해부실 施工面五尺 44.95m) · nak_0000040068.jpg(간호부숙사 토류석원 46.50/44.95m)",
                True, H_b, H, in_site,
            )

    # (B) 1923 외래본관 공사 전 자연사면(1908~1923) 대 공사 후 계획 대지(1924~1977)
    H_b = H.copy()
    pts_outp = outp["pre_1923_natural_slope"]["points"] if year_mid <= 1923 else outp["post_1924_graded_terrace"]["points"]
    m_outp = np.zeros((nz, nx), dtype=bool)
    H_outp_tgt = H.copy()
    for pt in pts_outp:
        iz, ix = divmod(int(pt["cell_index"]), nx)
        H_outp_tgt[iz, ix] = float(pt["y_m"])
        m_outp[iz, ix] = True
    blend_poly(H, [[-98.0, 18.0], [-18.0, 18.0], [-18.0, 92.0], [-98.0, 92.0]], np.where(m_outp, H_outp_tgt, H), XX, ZZ, x_min, z_min, step, skirt_m=12.0)
    H[m_outp] = H_outp_tgt[m_outp]
    if tracker is not None:
        tracker.record_height(
            "nak_37726_37739_outpatient_1923", period, "도면",
            "자료정리_20261210/02_도면/nak_0000037726.jpg·37739.jpg·40294.jpg (1923 외래본관 종단면 No.1~4 공사 전 자연사면 대 공사 뒤 49.10m/45.83m)",
            (1911 <= year_mid <= 1934), H_b, H, in_site,
            assumption="" if (1911 <= year_mid <= 1934) else ("1923년 착공 직전 실측 자연지반선을 1908~1910년 원지반으로 적용함" if year_mid <= 1910 else "1924년 준공 외래본관 정지 대지가 1979년 철거 전까지 유지됨"),
        )

    # (C) 1928~1930 경성제대 부속의원 실측 지균·석축 도면 5종 + 18030 북서 전염병실 완사면 (1926~1977 전용 · 1924~1925 행 미혼입)
    if year_mid >= 1926:
        H_b = H.copy()
        w44 = drawings["nak_18044_1928_west_research"]
        pts44 = [[s["x"], s["z"], s["y_m"]] for s in w44["spot_heights"]]
        for z_u in np.linspace(-65.0, 10.0, 16):
            pts44.append([-43.5, z_u, 51.90 if z_u < -15 else 52.10])
        for z_l in np.linspace(-45.0, 9.0, 12):
            pts44.extend([[-49.0, z_l, 48.85], [-62.0, z_l, 48.81], [-74.0, z_l, 48.81]])
        for z_r in np.linspace(-70.0, 50.0, 16):
            pts44.append([-205.0, z_r, sample_grid(H_now, -205.0, z_r, x_min, z_min, step)])
        H_w44 = triangulate_on_grid(pts44, XX, ZZ, H)
        blend_poly(H, [[-198.0, -68.0], [-46.5, -68.0], [-46.5, 12.0], [-82.0, 26.0], [-110.0, 48.0], [-198.0, 48.0]], H_w44, XX, ZZ, x_min, z_min, step, skirt_m=12.0, protect_mask=(XX >= -45.5) & (ZZ >= -150.0) & (ZZ <= 12.0))

        e02 = drawings["nak_10302_1929_east_research"]
        pts02 = [[s["x"], s["z"], s["y_m"]] for s in e02["spot_heights"]]
        pts02.extend([[79.0, -61.5, 48.85], [102.5, -77.0, 48.85], [108.5, -68.0, 48.85], [85.0, -52.5, 48.85], [128.0, -73.0, 50.57]])
        for ang in np.linspace(0, 2 * math.pi, 24, endpoint=False):
            rx, rz = 96.0 + 42.0 * math.cos(ang), -68.0 + 38.0 * math.sin(ang)
            pts02.append([rx, rz, sample_grid(H, rx, rz, x_min, z_min, step)])
        H_e02 = triangulate_on_grid(pts02, XX, ZZ, H)
        blend_poly(H, [[76.0, -98.0], [118.0, -98.0], [118.0, -46.0], [76.0, -46.0]], H_e02, XX, ZZ, x_min, z_min, step, skirt_m=12.0, protect_mask=((XX - 128.0) ** 2 + (ZZ - (-73.0)) ** 2) <= 10.0 ** 2)

        a19 = drawings["nak_22119_1930_animal_lab"]
        blend_poly(H, a19["pad_polygon"], a19["animal_pad_m"], XX, ZZ, x_min, z_min, step, skirt_m=8.0)

        nd = drawings["nak_17960_17961_1930_nurses_dorm"]
        blend_poly(H, nd["upper_pad_polygon"], nd["upper_pad_m"], XX, ZZ, x_min, z_min, step, skirt_m=8.0)
        nd_upper_side = ((XX - 136.0) * 37.7 + (ZZ - 14.8) * 50.5) <= 0.0
        blend_poly(H, [[136.0, 14.8], [154.0, 27.0], [102.0, 66.0], [85.5, 52.5]], nd["lower_east_toe_m"], XX, ZZ, x_min, z_min, step, skirt_m=8.0, protect_mask=nd_upper_side)
        if year_mid >= 1932:
            tx_nd_e = np.clip((XX - 144.0) / 40.0, 0.0, 1.0)
            nd_east_surf = float(nd["lower_east_toe_m"]) * (1.0 - tx_nd_e) + (H_now + 0.12) * tx_nd_e
            blend_poly(H, [[138.0, 18.0], [184.0, 22.0], [184.0, 56.0], [132.0, 56.0]], nd_east_surf, XX, ZZ, x_min, z_min, step, skirt_m=10.0, protect_mask=nd_upper_side)

        blend_poly(H, [[-167.0, -155.0], [-124.0, -155.0], [-124.0, -141.0], [-167.0, -141.0]], 50.40, XX, ZZ, x_min, z_min, step, skirt_m=26.0)
        if tracker is not None:
            tracker.record_height(
                "nak_18044_18378_10302_22119_17960_18030", period, "도면",
                "nak_18044_014_01(서측 연구실 26점)·nak_0000018378(석축 x=-46.5m)·nak_0000010302(동측 연구실 16점)·nak_0000022119(동물실 49.40m)·nak_0000017960·17961(간호부기숙사 석축 2.12m)·nak_0000018030",
                (1926 <= year_mid <= 1934), H_b, H, in_site,
                assumption="" if (1926 <= year_mid <= 1934) else "1928~1931년 조성된 연구실·수술동·동물실·간호부기숙사·서북 전염병실 정지 대지와 석축이 1970년대 개축 전까지 유지됨",
            )

    # (D) 1937 창경국민학교 운동장 평탄 정지
    if year_mid >= 1935:
        H_b = H.copy()
        blend_poly(H, [[36.0, 82.0], [76.0, 82.0], [76.0, 122.0], [36.0, 122.0]], 45.20, XX, ZZ, x_min, z_min, step, skirt_m=14.0)
        if tracker is not None:
            tracker.record_height(
                "map_1937_changgyeong_elem_ground", period, "지형도",
                "자료정리_20261210/03_지도_항공사진/commons_1937_keijo3_10k.jpg (창경국민학교 운동장 45.20m 및 북쪽 언덕 47,7=60.45m)",
                (1935 <= year_mid <= 1945), H_b, H, in_site,
                assumption="" if (1935 <= year_mid <= 1945) else "1937년 지형도에 확인되는 창경국민학교 부지 정지면이 1989년 이전 전까지 유지됨",
            )

    # (E) 4기: 1957 서울특별시지도 1:12,500 등고선 사면 보간 + 1948~49 암거 4선 검증
    if year_mid >= 1946:
        apply_1957_contours_and_culverts(
            H, period, year_mid, H_now, XX, ZZ, x_min, z_min, step, tracker, maps, in_site,
            apply_1957=apply_1957,
        )

    # (F) 5기(1968~1977): 새 본관 북측 대절토 + 북서 봉우리(-70,-252) 완경사 전이
    if year_mid >= 1968:
        H_b = H.copy()
        cut_poly = [[-68.0, -206.0], [-48.0, -234.0], [18.0, -238.0], [115.0, -238.0], [115.0, -88.0], [-68.0, -88.0]]
        protect_371 = ((XX - 128.0) ** 2 + (ZZ - (-73.0)) ** 2) <= 14.0 ** 2
        blend_poly(H, cut_poly, H_now, XX, ZZ, x_min, z_min, step, skirt_m=32.0, protect_mask=protect_371)
        blend_poly(H, [[110.0, -330.0], [225.0, -330.0], [225.0, -155.0], [110.0, -155.0]], H_now, XX, ZZ, x_min, z_min, step, skirt_m=20.0, protect_mask=protect_371)
        blend_poly(H, [[-76.0, 96.0], [-28.0, 96.0], [-28.0, 146.0], [-76.0, 146.0]], H_now, XX, ZZ, x_min, z_min, step, skirt_m=16.0)
        w_nw_pk = np.exp(-0.5 * (((XX - (-70.0)) / 11.0) ** 2 + ((ZZ - (-252.0)) / 11.0) ** 2))
        H[:] = (1.0 - w_nw_pk) * H + w_nw_pk * 60.42
        if tracker is not None:
            tracker.record_height(
                "era5_new_main_excavation_and_nw_slope", period, "사진",
                "preset_1973_ward3·preset_1973_main_front·preset_1968_main_gate + 1968 시가도(새 본관 대절토, 정문 우측 완사면 정지 및 북서 봉우리 -70,-252 완경사 전이)",
                True, H_b, H, in_site,
                assumption="1968~1977년 새 본관(13층) 북측 절토 및 남서 정문 진입로 우측 사면은 1968 시가도·공사기 사진 경관에 맞춰 완공 지반고로 정지하되 미절토 북서 봉우리(-70,-252)는 28m 절토 사면으로 전이함",
                revert_to_now=True,
            )
