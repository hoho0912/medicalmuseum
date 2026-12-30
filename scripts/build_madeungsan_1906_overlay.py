#!/usr/bin/env python3
"""1906 마등산실형도(장서각 RD04549) 땅 쓰임새 색칠·붉은 파선 경계·기호(記註·주기) 생성기.

땅마다의 둘레와 붉은 파선 경계(官·民地全部)는 뷰어에 깔리는 지도 그림(map_1906_madeungsan.jpg)에 그려진 선 위의 점을
월드 좌표로 읽어 INK_LINES·INK_RINGS·INK_BOUNDARY에 적는다. 맞닿은 두 땅은 같은 선을 함께 쓴다.
이름표와 송림·초지 기호는 원도 스캔본(3843×2611 px · 1:1,200)의 픽셀 좌표 (u, v)를
build_geodata.py의 유사변환으로 월드 좌표 (x, z)에 투영한다.
길과 개천은 scripts/early_roads/roads_1906.json(trace_roads.py가 만든 것)을 읽기만 하고 고치지 않는다.
"""
import argparse
import json
import math
import os
import sys
from shapely.geometry import Polygon

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_geodata as bg  # noqa: E402

SRC_NOTE = "1906 마등산실형도(장서각 RD04549 · 광무 10년 7월 · 1:1,200) 원도 픽셀 1:1 추출"
YH_SRC_NOTE = "1906 마등산실형도(永禧殿 표기) + 1916 총독부의원 배치도 외담장 1:1 실측"

# 10종 기주(記註) 원도 항목(우→좌, 상→하 배열 순) + 원도 북측 기재 구역 영희전(永禧殿)
LEGEND_CATEGORIES = [
    {
        "key": "gov_wild",
        "nameKo": "관유원야",
        "nameHanja": "官有原野",
        "meaningKo": "국유 들판·임야",
        "kind": "polygon",
        "group": "legend",
        "color": "#5d9658",
        "stroke": "#2f5f2e",
        "opacity": 0.30,
        "note": "함춘원·마등산·남측 길 동변·남서 녹지·동북 사면 및 능선의 관유 임야·원야",
    },
    {
        "key": "gov_lot",
        "nameKo": "관유택지",
        "nameHanja": "官有宅地",
        "meaningKo": "국유 건물터",
        "kind": "polygon",
        "group": "legend",
        "color": "#5b7aa3",
        "stroke": "#263d5c",
        "opacity": 0.54,
        "note": "원도 회색 건물 평면으로 표기된 책응소(策應所) 전각 4동 및 동측 방형단 1동",
    },
    {
        "key": "priv_field",
        "nameKo": "민유경지",
        "nameHanja": "民有耕地",
        "meaningKo": "사유 농지·밭",
        "kind": "polygon",
        "group": "legend",
        "color": "#e07989",
        "stroke": "#b53f52",
        "opacity": 0.32,
        "note": "영희전 남측·마등산 동남·남측·책응소 남동·통내대로 서변 및 중서부 사유 전답 8필지",
    },
    {
        "key": "priv_lot",
        "nameKo": "민유택지",
        "nameHanja": "民有宅地",
        "meaningKo": "사유 집터",
        "kind": "polygon",
        "group": "legend",
        "color": "#e38b32",
        "stroke": "#9c510f",
        "opacity": 0.46,
        "note": "통내대로 동변 대지 및 동북·남측 민가 집터 14개소",
    },
    {
        "key": "road",
        "nameKo": "도로",
        "nameHanja": "道路",
        "meaningKo": "큰길·소로",
        "kind": "line",
        "group": "legend",
        "color": "#b49664",
        "stroke": "#6e5635",
        "opacity": 0.90,
        "note": "통내대로·신작로 및 함춘원·마등산·동북 사면 내부 도로망",
    },
    {
        "key": "stream",
        "nameKo": "천수",
        "nameHanja": "川水",
        "meaningKo": "개울·하천",
        "kind": "line",
        "group": "legend",
        "color": "#2f98db",
        "stroke": "#166296",
        "opacity": 0.92,
        "note": "통내대로 동변 개울 및 동측 하천(대학천)",
    },
    {
        "key": "slope",
        "nameKo": "경사지",
        "nameHanja": "傾斜地",
        "meaningKo": "비탈면",
        "kind": "polygon",
        "group": "legend",
        "color": "#7b7a76",
        "stroke": "#474643",
        "opacity": 0.44,
        "note": "동북 능선 북·동·남 사면 연속 경사지 및 마등산 남단 급경사지",
    },
    {
        "key": "pine",
        "nameKo": "송림",
        "nameHanja": "松林",
        "meaningKo": "소나무 숲",
        "kind": "point",
        "group": "legend",
        "color": "#256634",
        "stroke": "#143b1d",
        "opacity": 0.92,
        "note": "원도에 소나무 기호로 표기된 함춘원·동북 능선 송림 19그루",
    },
    {
        "key": "grass",
        "nameKo": "초지",
        "nameHanja": "草地",
        "meaningKo": "풀밭",
        "kind": "point",
        "group": "legend",
        "color": "#84be42",
        "stroke": "#426d1c",
        "opacity": 0.88,
        "note": "원도에 풀잎 기호로 표기된 책응소 동측·함춘원·마등산·동북 사면 등 초지 기호 전수",
    },
    {
        "key": "boundary",
        "nameKo": "관·민지 전부",
        "nameHanja": "官·民地全部",
        "meaningKo": "측량 전체 경계",
        "kind": "dashed",
        "group": "legend",
        "color": "#dc2638",
        "stroke": "#dc2638",
        "opacity": 0.96,
        "note": "1906년 대한의원 예정지 측량 대상 관·민지 전체 외곽 붉은 파선 경계",
    },
    {
        "key": "yeonghuijeon",
        "nameKo": "영희전",
        "nameHanja": "永禧殿",
        "meaningKo": "어진 봉안 전각 일곽",
        "kind": "polygon",
        "group": "place",
        "color": "#7e62ad",
        "stroke": "#4c3475",
        "opacity": 0.34,
        "note": "원도 북측에 표기된 영희전(永禧殿 · 옛 경모궁 터) 외담장 구역 — 1916 실측 배치도 외담장 기준",
    },
]


def make_uv_to_world_1906_transform():
    """원도 스캔본(jsg_1906_madeungsan_RD04549.jpg, 3843×2611) 픽셀 (u, v) -> 월드 (x, z) 정밀 역변환."""
    gcps = bg.get_map_gcp_specs()["1906_madeungsan"]["gcps"]
    c = bg.find_similarity_coeffs(
        [bg.xz_to_tex(x, z) for x, z, _, _, _ in gcps],
        [(u, v) for _, _, u, v, _ in gcps],
    )
    a, b, tx, d, e, ty = c
    det = a * e - b * d

    def uv_to_world(pt):
        u, v = pt
        dx = (e * (u - tx) - b * (v - ty)) / det
        dy = (-d * (u - tx) + a * (v - ty)) / det
        wx = bg.X_MIN + dx / bg.TEX_W * bg.W_M
        wz = bg.Z_MIN + dy / bg.TEX_H * bg.D_M
        return [round(wx, 2), round(wz, 2)]

    return uv_to_world


def point_to_segment_dist(px, pz, ax, az, bx, bz):
    vx, vz = bx - ax, bz - az
    wx, wz = px - ax, pz - az
    l2 = vx * vx + vz * vz
    if l2 < 1e-9:
        return math.hypot(px - ax, pz - az)
    t = max(0.0, min(1.0, (wx * vx + wz * vz) / l2))
    return math.hypot(px - (ax + t * vx), pz - (az + t * vz))


def min_dist_to_polyline(px, pz, pts):
    best = 1e9
    for i in range(len(pts) - 1):
        d = point_to_segment_dist(px, pz, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
        if d < best:
            best = d
    return best


def min_dist_to_road(px, pz, r):
    """가장 가까운 자리까지의 거리와 그 자리의 길 폭(ws)."""
    pts, ws = r["pts"], r.get("ws") or [r["width"]] * len(r["pts"])
    best = (1e9, r["width"])
    for i in range(len(pts) - 1):
        (ax, az), (bx, bz) = pts[i], pts[i + 1]
        d = point_to_segment_dist(px, pz, ax, az, bx, bz)
        if d < best[0]:
            t = ((px - ax) * (bx - ax) + (pz - az) * (bz - az)) / max((bx - ax) ** 2 + (bz - az) ** 2, 1e-9)
            best = (d, ws[i] + (ws[i + 1] - ws[i]) * max(0.0, min(1.0, t)))
    return best


def validate_polygon_topology(poly_id, pts, holes=None):
    poly = Polygon(pts, holes or [])
    if not poly.is_valid:
        raise ValueError(f"Invalid polygon geometry for {poly_id}")
    if poly.area <= 0.1:
        raise ValueError(f"Degenerate polygon area for {poly_id}: {poly.area}")
    outer = Polygon(pts)
    for idx, h in enumerate(holes or []):
        hp = Polygon(h)
        if not hp.is_valid:
            raise ValueError(f"Invalid hole #{idx} for {poly_id}")
        if not hp.within(outer):
            raise ValueError(f"Hole #{idx} not strictly inside outer ring for {poly_id}")


# ------------------------------------------------------------------
# 지도에 그려진 선 (월드 X,Z m) — viewer/assets/maps/map_1906_madeungsan.jpg 를 11～17px/m로 열어 먹선과 붉은 파선 위의 점을 읽었다.
# 맞닿은 두 땅은 같은 선을 함께 쓴다. 이름 앞에 "-"를 붙이면 거꾸로 따라간다.
# ------------------------------------------------------------------
INK_LINES = {
    # 함춘원 둘레
    "nw_lot_n": [[-210.4, -118.6], [-192.5, -124.5]],
    "hamchun_n_w": [[-192.5, -124.5], [-184, -129.8], [-165, -141.8], [-153.3, -149.4], [-137.9, -159], [-119.2, -170.4], [-101.7, -181.5]],
    "hamchun_n_e": [[-99.2, -182.1], [-97.5, -184.2], [-87.5, -190.3], [-78.3, -195.4]],
    "hamchun_e_n": [[-78.3, -195.4], [-75.8, -189.2], [-70, -171.7], [-64.6, -155.4]],
    "hamchun_e_s": [[-63.3, -152.1], [-50.4, -115], [-40.4, -86.4], [-46.2, -80.5], [-55.4, -72.8], [-56.9, -70.1], [-58.5, -65.8], [-59.8, -60.8],
                    [-62.3, -54.3], [-66.2, -46.2], [-68.7, -39.7], [-69, -35.1], [-70.4, -26.6], [-71.8, -16.2], [-72.2, -12]],
    "hamchun_s": [[-72.2, -12], [-91.3, -7.8], [-114.7, -4]],
    "lot_mid_e": [[-114.7, -4], [-115.7, -6], [-118.7, -25.7], [-121, -38.3]],
    "lot_mid_n": [[-121, -38.3], [-148.3, -34.2], [-169.3, -31], [-171, -35.9], [-175, -35.5], [-176, -40.3], [-177.6, -48.3]],
    "w1_e": [[-178, -51.4], [-180.2, -66.3], [-183, -80], [-184.9, -93.4]],
    "nw_lot_e": [[-184.9, -93.4], [-188.6, -108.8], [-191.4, -120.6], [-192.5, -124.5]],
    # 함춘원 안 굽은 길의 두 선
    "loop_in": [[-99.2, -182.1], [-98.2, -179.2], [-98.2, -175], [-99.6, -170.8], [-105, -166.7], [-111.7, -162.3], [-112.5, -160.7], [-122.1, -155.2],
                [-127.8, -151.3], [-132.5, -145], [-136.7, -141.7], [-142.9, -137.1], [-145, -132.5], [-143.3, -129.2], [-140, -128.1], [-133.3, -130.2],
                [-120, -135], [-111.7, -139], [-103.3, -143.8], [-97.5, -147.5], [-90.8, -150], [-85, -153.5], [-80, -157.3], [-75.4, -162.1],
                [-73.8, -162.8], [-70.8, -160.8], [-66.7, -156], [-64.6, -155.4]],
    "loop_out": [[-101.7, -181.5], [-100.8, -177.5], [-103.3, -173.3], [-107.9, -169.8], [-112.5, -165.4], [-119.2, -160.8], [-125, -158.3], [-132.5, -152.9],
                 [-140.8, -148.8], [-147.5, -142.9], [-152.9, -138.5], [-153.8, -134.6], [-152.3, -129.2], [-151.3, -124.6], [-146.7, -121.9], [-135.8, -119],
                 [-123.3, -123.8], [-114.2, -127.5], [-109.2, -132.5], [-100.8, -139.6], [-95, -142.7], [-85.4, -147.9], [-80, -153.8], [-75.8, -157.3],
                 [-72.9, -157.7], [-67.5, -153.3], [-63.3, -152.1]],
    # 마등산 둘레
    "madeung_n": [[-32.3, -85.7], [-26.2, -84.9], [-10.8, -82.8], [4.6, -81], [24.6, -79], [36.5, -77.8], [38.8, -77.1], [47.2, -70.9], [52.2, -67.3]],
    "madeung_e": [[58.6, -61.2], [56.5, -56.9], [54.2, -49.2], [50.3, -36.9], [49.5, -30.8], [47.7, -22.7], [48.8, -18.5], [51.1, -11.5], [51.8, -6.2],
                  [52.2, 1.5], [55.7, 9.6], [59.2, 15.8], [62.2, 20], [64.5, 23.1], [64.5, 25.8]],
    "cliff_n": [[64.5, 25.8], [61.8, 26.5], [55.7, 27.3], [51.1, 27.7], [41.8, 26.5], [38.8, 24.8], [31.5, 24.4], [25.7, 25.4], [23.8, 28.1]],
    "madeung_s": [[22.7, 22.6], [22.3, 20.3], [19.2, 15.3], [14.6, 10.3], [6.9, 6.2], [0, 3.4], [-4.6, 1.2], [-9.2, 0.5], [-14.6, -1.6], [-21.5, -3.5],
                  [-30.8, -6], [-41.5, -8.9], [-51.9, -9.9], [-56.9, -8.9], [-63.1, -10.3], [-67.7, -12], [-68.8, -13.2]],
    "madeung_w": [[-68.8, -13.2], [-67.8, -21.2], [-66.2, -32.8], [-65.9, -39.7], [-63.8, -46.2], [-59.6, -54.3], [-56.9, -59.3], [-49.6, -69.7],
                  [-43.8, -75.5], [-39.2, -80.1], [-32.3, -85.7]],
    "cliff_s": [[66.8, 19.2], [67.2, 22.3], [68, 27.7], [67.2, 29.6], [64.2, 32.7], [59.5, 36.9], [54.9, 39.4], [44.2, 39.1], [36.5, 35.8], [27.2, 30], [23.8, 28.1]],
    # 남쪽 길 동쪽의 긴 풀밭
    "strip_n": [[-57.5, -5.4], [-57.2, -5.9], [-55.8, -6.3], [-54.6, -6.1], [-50.4, -5], [-44.2, -3.6], [-39.9, -2.7]],
    "strip_e": [[-39.9, -2.7], [-40, 5], [-40.5, 17.3], [-40.9, 25.8], [-39.2, 35], [-38.7, 40.4], [-38.7, 49.6], [-38.8, 60.4], [-37.3, 68.8], [-35.9, 77.3],
                [-35.5, 84.2], [-36.5, 90.4], [-38, 96.7]],
    "strip_w": [[-38, 96.7], [-41.2, 91.2], [-44.2, 81.2], [-48.5, 68.5], [-50.4, 58.8], [-52.3, 46.5], [-54.2, 35.8], [-55.9, 28.8], [-56.2, 21.9],
                [-56.9, 8.8], [-57.3, -1.9], [-57.5, -5.4]],
    # 마등산 남쪽 밭
    "field_sc_n": [[-39.9, -2.7], [-30, -0.1], [-21.5, 2.8], [-10.8, 5.8], [-4.6, 6.8], [1.5, 9.5], [8.5, 13], [13.8, 16.1], [17.7, 20.7], [21.4, 26.5]],
    "field_sc_e": [[21.4, 26.5], [18.8, 38.2], [15.5, 51.4], [11.4, 65], [10.9, 73.2], [9.3, 84.1], [9.3, 93.9]],
    "field_sc_s": [[9.3, 93.9], [-5.2, 97.2], [-20, 100.8], [-34.4, 103.7]],
    # 책응소 남동쪽 밭과 남서쪽 풀밭
    "field_sw_nw": [[-103.7, 67.4], [-75, 39.8], [-65, 30.8]],
    "field_sw_e": [[-65, 30.8], [-64.2, 34.2], [-62.7, 43.5], [-61.2, 52.7], [-60, 60.4], [-58.5, 70.4], [-56.5, 78.8], [-56.2, 83.5], [-54.8, 87.7],
                   [-49.6, 95.8], [-46.9, 101.5], [-41.9, 108.1]],
    "field_sw_s": [[-41.9, 108.1], [-44.2, 108.8], [-47.7, 109.4], [-54.6, 108.3], [-63.8, 107.7], [-78.5, 108.7], [-93.1, 110.2], [-106.9, 111.7], [-108.5, 111.4]],
    "field_sw_w": [[-108.5, 111.4], [-110, 109.1], [-110.9, 103.2], [-111.8, 99.6], [-113.4, 96.6], [-112.6, 93.8], [-110, 88.8], [-104.7, 82.6], [-103.2, 80.2],
                   [-102.9, 76.7], [-103.5, 69.6], [-103.7, 67.4]],
    "wedge_n": [[-136.4, 81.1], [-131.2, 79.4], [-125.9, 77], [-117.6, 73.9], [-107.1, 69.6], [-106, 70.2]],
    "wedge_e": [[-106, 70.2], [-105.2, 73.8], [-105.8, 78.2], [-110, 83.2], [-114.1, 88.2], [-116.2, 92], [-116.9, 94.4], [-116.2, 99.1], [-114.4, 104.9], [-113.2, 110.8]],
    "wedge_s": [[-113.2, 110.8], [-116.5, 112], [-128.2, 113.5], [-130.3, 114.2]],
    "lot_sw_e": [[-130.3, 114.2], [-134.4, 102], [-134.7, 97.3], [-135.6, 90.2], [-136.4, 81.1]],
    # 영희전 남쪽 큰 밭
    "field_ne_n": [[-63.1, -186.5], [-41.7, -189.3], [-33.6, -189], [0, -184.9], [28.8, -181.6], [45, -180], [57.5, -177.9], [66, -177], [73.8, -164.4], [81.9, -152.6], [94.6, -156.3]],
    "field_ne_e": [[94.6, -156.3], [92.3, -146.2], [88.5, -134.6], [86.2, -126.2], [80, -115], [71.7, -100], [62.5, -84.6], [53.2, -69.8]],
    "field_ne_s": [[53.2, -69.8], [43.4, -76.5], [40.9, -78.5], [35.7, -79.6], [25, -81.1], [8.5, -82.8], [-6.9, -84.5], [-18.5, -85.5], [-33.1, -87]],
    "field_ne_w": [[-33.1, -87], [-34.6, -92], [-41.7, -115], [-50, -144.2], [-57.5, -168.3], [-63.1, -186.5]],
    # 동북 사면
    "ne_west_w": [[57, -69], [66.7, -85], [74.2, -100], [82.3, -115.4], [88.6, -126.2]],
    "ne_west_n": [[88.6, -126.2], [95.4, -131.3], [100, -132.1], [118.5, -130.8], [133.8, -129.6], [149.4, -128.4]],
    "ne_west_e": [[149.4, -128.4], [148.6, -122.4], [144.3, -114.6], [142.5, -112], [139.8, -107.2]],
    "ne_west_s": [[139.8, -107.2], [136.5, -103.9], [134.2, -101.2], [128.8, -97], [124.6, -92.8], [121.2, -90.1], [116.2, -88.5], [113.7, -85.5], [112.3, -82], [109.6, -78.2],
                  [108.5, -74.3], [106.5, -71.6], [102.7, -68.9], [95, -63.7], [90.3, -59.8], [87.6, -59.5], [84.9, -60.2], [79.5, -61.9], [68, -65.4], [57, -69]],
    "ridge_lane": [[52.2, -67.3], [58, -65.6], [71.8, -61.2], [83.4, -57.7], [91.1, -55.8], [95, -57.2], [99.6, -61.2], [103.8, -64.3], [106.9, -67.2], [110, -68.5],
                   [111.9, -72], [113.5, -75.8], [115.4, -78.9], [116.5, -82], [118.8, -83.5], [121.9, -84.9], [128.1, -90.5], [136.5, -98.2], [143.5, -105.5]],
    "ridge_out": [[143.5, -105.5], [149.3, -110.8], [151.8, -112.5], [160.9, -115.7], [167.3, -118.7], [174.5, -121.6], [180, -124.6], [187.3, -126.7], [198.2, -129.4],
                  [207.3, -132.1], [212.7, -134.2], [227.3, -137.4], [234.5, -139.2], [240.9, -139.9], [243.2, -138.3], [243.6, -136], [241.8, -133.5], [237.3, -131.5],
                  [230.9, -128.9], [224.5, -126], [220, -124.6], [212.7, -121.5], [205.5, -118], [199.1, -114.6], [195.5, -113.3], [190.2, -109.1], [188.1, -106.3],
                  [178.9, -100.2], [175.4, -97], [171.2, -93.2], [168.5, -90.1], [166.9, -87.4], [165.8, -84.7], [163.5, -82.4], [156.5, -77.4], [148.8, -70.5],
                  [143.1, -65.8], [140, -63.5], [137.7, -59.7], [134.2, -58.3], [128.8, -57.4], [117.3, -56.8], [114.6, -55.5], [110.8, -52.4], [104.3, -47.6]],
    "ridge_s": [[104.3, -47.6], [98.8, -49.4], [91.8, -50.9], [79.5, -54.6], [68, -57.7], [59.9, -60.2]],
    "slope_n": [[149.4, -128.4], [161.8, -135.5], [172.9, -141], [178.2, -143.9], [209.1, -146.5], [210.6, -143.7], [212.7, -141], [219.1, -141.6], [225.5, -143.7],
                [230.9, -146.7], [236.4, -150.5], [245.5, -158], [250.9, -159.8], [256.4, -161.2], [260.9, -159.2], [265.5, -154.6], [269.5, -147.8], [271.5, -139.6]],
    "slope_s": [[271.5, -139.6], [265.5, -136.9], [255, -131.5], [249.5, -128.3], [244.5, -121.5], [241.8, -118.7], [236.4, -116.5], [226.4, -113.3], [218.2, -111],
                [209.1, -108], [198.7, -104.5], [191.2, -99.8], [185, -96.6], [180.4, -93.5], [172.7, -88.5], [170, -86.6], [167.9, -83.2], [168.1, -81.6], [166.9, -78.5],
                [164.6, -76.4], [155, -69.9], [149.6, -66.6], [145, -62], [139.6, -57.8], [135.4, -55.6], [127.3, -54.9], [119.6, -53.5], [112.7, -50.3], [104.3, -47.6]],
    # 마등산 동남쪽 밭
    "field_se_e": [[104.3, -47.6], [104.3, -30.8], [104.8, -13.8], [105.2, 5.4]],
    "field_se_s": [[105.2, 5.4], [94.9, 9.6], [84.2, 13.2], [74.9, 16.5], [66.8, 19.2]],
    "field_se_w": [[66.8, 19.2], [65.8, 17.1], [61.1, 11.9], [58.8, 8.5], [57.2, 3.1], [56.1, -3.1], [54.2, -10.8], [52.2, -18.5], [51.1, -23.1], [52.6, -31.5],
                   [53.8, -37.7], [55.7, -46.2], [57.6, -55.4], [58.4, -58.8], [59.9, -60.2]],
    # 통내대로 동쪽 개울가(붉은 파선)
    "w1_w": [[-194.9, -43.9], [-195.8, -47.2], [-198, -60], [-199.9, -71.3], [-202.7, -83.1], [-203.8, -91.3]],
    "nw_lot_w": [[-203.8, -91.3], [-204.9, -97.5], [-208.6, -114.4], [-210.4, -118.6]],
    "w1b_w": [[-189.3, -15.5], [-192.7, -33.7], [-194.3, -41]],
    "lot_front_w": [[-184, 8.2], [-187, -3], [-188.5, -12.2]],
    "chaekeung_w": [[-170.6, 70.1], [-174.7, 51.9], [-177.2, 42.5], [-180, 28.5], [-182.6, 11.6]],
    "lot_sw_w1": [[-163.2, 100.2], [-159.4, 118.5]],
    "lot_sw_w2": [[-167.9, 82.5], [-164.2, 97.7]],
}

# 땅마다의 둘레: 선 이름을 차례로 잇고, 건물처럼 모난 곳은 점을 그대로 적는다.
INK_RINGS = {
    "z06_gov_wild_hamchun": ["hamchun_n_w", "loop_out", "hamchun_e_s", "hamchun_s", "lot_mid_e", "lot_mid_n", "w1_e", "nw_lot_e"],
    "z06_gov_wild_hamchun_n": ["hamchun_n_e", "hamchun_e_n", "-loop_in"],
    "z06_gov_wild_madeung": ["madeung_n", "madeung_e", "cliff_n", "madeung_s", "madeung_w"],
    "z06_gov_wild_s_strip": ["strip_n", "strip_e", "strip_w"],
    "z06_gov_wild_sw_wedge": ["wedge_n", "wedge_e", "wedge_s", "lot_sw_e"],
    "z06_gov_wild_ne_west": ["ne_west_w", "ne_west_n", "ne_west_e", "ne_west_s"],
    "z06_gov_wild_ne_ridge": ["ridge_lane", "ridge_out", "ridge_s", [58.6, -61.2]],
    "z06_gov_lot_chaekeung_main": [[-182.6, 11.6], [-150, 4.4], [-146.2, 3.8], [-145.3, 9.9], [-150, 10.6], [-160, 13], [-177.3, 16.9], [-171.9, 40], [-168.6, 55.3], [-156.2, 52.7],
                                   [-155.3, 56.4], [-168.4, 59.2], [-167.4, 64.4], [-147.8, 60], [-146.9, 64.9], "chaekeung_w"],
    "z06_gov_lot_chaekeung_nw": [[-169.4, 21.9], [-147.2, 16.9], [-146.1, 19.7], [-143.4, 19.2], [-142.8, 22.7], [-162.9, 27.5], [-161.9, 34.2], [-166.6, 35.3]],
    "z06_gov_lot_chaekeung_se": [[-139.7, 25], [-133.2, 23.2], [-126.4, 55.3], [-145.3, 59.4], [-146.2, 54.9], [-133.9, 52.2]],
    "z06_gov_lot_chaekeung_ne": [[-137.8, 13.9], [-123.6, 11.2], [-123.1, 14.4], [-137, 17.2]],
    "z06_gov_lot_shrine": [[-108.2, 12.6], [-103.1, 11.4], [-102.2, 16.2], [-107.2, 17.3]],
    "z06_priv_field_ne": ["field_ne_n", "field_ne_e", "field_ne_s", "field_ne_w"],
    "z06_priv_field_se": ["-ridge_s", "field_se_e", "field_se_s", "field_se_w"],
    "z06_priv_field_sc": ["field_sc_n", "field_sc_e", "field_sc_s", [-38, 96.7], "-strip_e"],
    "z06_priv_field_sw": ["field_sw_nw", "field_sw_e", "field_sw_s", "field_sw_w"],
    "z06_priv_field_w1": [[-203.8, -91.3], "-w1_e", [-184.3, -49.5], "w1_w"],
    "z06_priv_field_w1b": [[-194.3, -41], [-186.9, -44.2], [-179.7, -17.9], "w1b_w"],
    "z06_priv_field_w2": [[-125.3, -4.2], [-115.7, -6], [-113.1, 8.7], [-136.9, 13.4], [-139, 1.9], [-124.7, -1]],
    "z06_priv_field_w3": [[-173.5, -16], [-169, -15.7], [-163, -17.3], [-158.5, -19.5], [-153.2, -1], [-169, 2.7]],
    "z06_priv_lot_nw": ["nw_lot_n", "-nw_lot_e", "nw_lot_w"],
    "z06_priv_lot_w_front": [[-188.5, -12.2], [-175.9, -14.7], [-173, -4.3], [-177.5, -2.7], [-175, 6.3], "lot_front_w"],
    "z06_priv_lot_w_mid": [[-183.5, -47.5], "-lot_mid_n", [-118.7, -25.7], [-115.7, -6], [-125.3, -4.2], [-124.7, -1], [-139, 1.9], [-150, 4.3], [-150.7, 2], [-175, 6.3], [-177.5, -2.7],
                           [-173, -4.3], [-170.8, -4.8], [-169, 2.7], [-153.2, -1], [-151.6, -1.2], [-152.5, -6.1], [-144, -9.5], [-144.5, -11.8], [-152.5, -8.8], [-154.8, -19.7],
                           [-133, -23.7], [-133.3, -26.1], [-158.5, -20.8], [-158.5, -19.5], [-163, -17.3], [-169, -15.7], [-173.5, -16], [-177.3, -16.7], [-178.1, -28.3], [-179, -28.3],
                           [-180.9, -40], [-182.5, -40.1]],
    "z06_priv_lot_sw": [[-167.9, 82.5], [-155.3, 82.4], [-142.4, 81.6], "-lot_sw_e", [-148.5, 119.2], [-149.4, 116.7], [-159.4, 119.8], "-lot_sw_w1", [-151.2, 96.6], [-151.4, 94.2], "-lot_sw_w2"],
    "z06_priv_lot_ne1": [[141.4, -162.1], [150.8, -163.8], [151.5, -159], [142.5, -156.9]],
    "z06_priv_lot_ne2": [[160.1, -170.5], [165.5, -170.8], [165.9, -168.2], [160.4, -167.8]],
    "z06_priv_lot_ne3": [[160.2, -162.5], [164.8, -164.2], [168, -155.2], [163.3, -153.5]],
    "z06_priv_lot_ne4": [[172.5, -175.6], [177.9, -176.7], [179.5, -170.6], [174.1, -168.8]],
    "z06_priv_lot_se1": [[114.1, -46.8], [120, -50.7], [122.9, -46.1], [119.8, -44.2], [118.5, -46], [115.8, -44.3]],
    "z06_priv_lot_se2": [[130.9, -54], [138.3, -54], [138.3, -49.2], [131, -49.3]],
    "z06_priv_lot_se3": [[170.9, -86.4], [172.7, -87.9], [177.5, -78.5], [172.8, -76], [173.8, -73.5], [170.8, -72], [169, -77], [174.7, -80.5]],
    "z06_priv_lot_s1": [[-121.3, 153.5], [-116.4, 151.3], [-114.4, 155.6], [-119.4, 158.4]],
    "z06_priv_lot_s2": [[11.2, 119.5], [17.4, 121], [16.6, 128.4], [10, 126.8]],
    "z06_priv_lot_s3": [[32.3, 69.5], [36.4, 67.5], [40.2, 73.6], [42.7, 72.7], [45, 77.7], [39.1, 81.5]],
    "z06_slope_ne_north": ["slope_n", "slope_s", "-ridge_out", "-ne_west_e"],
    "z06_slope_madeung_south": ["-cliff_n", [64.5, 23.1], "cliff_s"],
}

# 관·민지 전부의 붉은 파선 둘레
INK_BOUNDARY = [
    "nw_lot_n", "hamchun_n_w", "hamchun_n_e", [-60, -191.8], [-33.6, -189], [0, -184.9], [28.8, -181.6], [45, -180], [57.5, -177.9], [66, -177], [73.8, -164.4], [81.9, -152.6],
    [94.6, -156.3], [93.5, -145.8], [94.5, -140.8], [94.6, -132.3], [100, -132.1], [118.5, -130.8], [133.8, -129.6], "slope_n", "slope_s", "field_se_e", "field_se_s",
    [64.5, 23.1], "cliff_n", [23.6, 30], [22.3, 35], [20.5, 39.5], [17.3, 51.4], [15.5, 57.7], [13.2, 66.8], [11.8, 74.1], [10.5, 85], [10, 92.3], "field_sc_s", "field_sw_s", "wedge_s",
    [-133.8, 114.4], [-140, 115.5], [-145.3, 116.1], [-151.2, 116.7], [-159, 117.8], "-lot_sw_w1", "-lot_sw_w2", "chaekeung_w", "lot_front_w", "w1b_w", "w1_w", "nw_lot_w",
]


def ink_ring(parts):
    """INK_LINES의 선 이름과 점을 이어 둘레 하나를 만든다(겹치는 점은 뺀다)."""
    out = []
    for part in parts:
        seg = [part] if not isinstance(part, str) else (list(reversed(INK_LINES[part[1:]])) if part[0] == "-" else INK_LINES[part])
        for p in seg:
            q = [round(float(p[0]), 2), round(float(p[1]), 2)]
            if not out or out[-1] != q:
                out.append(q)
    if len(out) > 1 and out[0] == out[-1]:
        out.pop()
    return out


def build_madeungsan_data():
    uv2w = make_uv_to_world_1906_transform()
    uv_chain = lambda pts: [uv2w(p) for p in pts]

    # ------------------------------------------------------------------
    # 1) 관·민지 전부 경계선 (지도의 붉은 파선)
    # ------------------------------------------------------------------
    boundary_ring = ink_ring(INK_BOUNDARY)
    boundary_ring.append(list(boundary_ring[0]))

    # ------------------------------------------------------------------
    # 2) 지목별 구획 폴리곤 (지도의 먹선)
    # ------------------------------------------------------------------
    polygons = [
        # ---- 영희전 (永禧殿, 원도 북측 기재 구역 · 1916 실측 배치도 외담장 기준) ----
        {
            "id": "z06_yeonghuijeon_compound",
            "category": "yeonghuijeon",
            "name": "영희전(永禧殿 · 옛 경모궁 터) 외담장 일곽",
            "label": "영희전(永禧殿, 어진 봉안 전각 일곽)",
            "labelPos": [-52.0, -230.0],
            "pts": [
                [-98.0, -308.0], [-58.0, -313.0], [-25.0, -318.0], [25.0, -315.0],
                [60.0, -315.0], [72.0, -304.0], [110.0, -315.0], [138.0, -327.0],
                [147.0, -287.0], [156.0, -287.0], [156.0, -189.4], [149.58, -187.5],
                [122.27, -185.2], [92.86, -183.2],
                # 남쪽 담(마등산실형도에 두 줄로 그린 선의 북쪽 줄)
                [66.0, -178.4], [0.0, -186.4], [-41.7, -191.4], [-78.3, -196.4],
                [-82.0, -225.0], [-108.0, -267.0],
            ],
            "source": YH_SRC_NOTE,
        },
    ]

    uv_polygons = [
        {"id": "z06_gov_wild_hamchun", "category": "gov_wild", "name": "관유원야 · 송림 (함춘원)", "label": "관유원야(官有原野, 국유 들판·임야)", "labelPos": [1120, 1210]},
        # 함춘원 안 굽은 길이 북쪽 경계와 동쪽 길에 닿아 땅이 둘로 나뉜다
        {"id": "z06_gov_wild_hamchun_n", "category": "gov_wild", "name": "관유원야 · 송림 (함춘원)", "label": ""},
        {"id": "z06_gov_wild_madeung", "category": "gov_wild", "name": "관유원야 · 초지 (마등산)", "label": "관유원야(官有原野, 국유 들판·임야)", "labelPos": [1545, 1485]},
        {"id": "z06_gov_wild_s_strip", "category": "gov_wild", "name": "관유원야 · 초지 (남측 길 동변 방추형 녹지)", "label": ""},
        {"id": "z06_gov_wild_sw_wedge", "category": "gov_wild", "name": "관유원야 · 초지 (남서 녹지)", "label": ""},
        {"id": "z06_gov_wild_ne_west", "category": "gov_wild", "name": "관유원야 · 초지 (동북 사면 서측)", "label": "관유원야(官有原野, 국유 들판·임야)", "labelPos": [2005, 1295]},
        {"id": "z06_gov_wild_ne_ridge", "category": "gov_wild", "name": "관유원야 · 송림 (동북 능선)", "label": "송림(松林, 소나무 숲)", "labelPos": [2280, 1340]},
        {"id": "z06_gov_lot_chaekeung_main", "category": "gov_lot", "name": "관유택지 (책응소 서측 주건물)", "label": "관유택지(官有宅地, 국유 건물터)", "labelPos": [885, 1695]},
        {"id": "z06_gov_lot_chaekeung_nw", "category": "gov_lot", "name": "관유택지 (책응소 북서 ㄱ자 전각)", "label": ""},
        {"id": "z06_gov_lot_chaekeung_se", "category": "gov_lot", "name": "관유택지 (책응소 동남 ㄴ자 전각)", "label": ""},
        {"id": "z06_gov_lot_chaekeung_ne", "category": "gov_lot", "name": "관유택지 (책응소 북동 부속건물)", "label": ""},
        {"id": "z06_gov_lot_shrine", "category": "gov_lot", "name": "관유택지 (동측 방형단 건물)", "label": ""},
        {"id": "z06_priv_field_ne", "category": "priv_field", "name": "민유경지 (영희전 남측 대경지)", "label": "민유경지(民有耕地, 사유 농지·밭)", "labelPos": [1685, 1085]},
        {"id": "z06_priv_field_se", "category": "priv_field", "name": "민유경지 (마등산 동남측)", "label": "민유경지(民有耕地, 사유 농지·밭)", "labelPos": [1825, 1605]},
        {"id": "z06_priv_field_sc", "category": "priv_field", "name": "민유경지 (마등산 남측)", "label": "민유경지(民有耕地, 사유 농지·밭)", "labelPos": [1385, 1765]},
        {"id": "z06_priv_field_sw", "category": "priv_field", "name": "민유경지 (책응소 남동측)", "label": "민유경지(民有耕地, 사유 농지·밭)", "labelPos": [1115, 1845]},
        {"id": "z06_priv_field_w1", "category": "priv_field", "name": "민유경지 (통내대로 북서변 상단)", "label": ""},
        {"id": "z06_priv_field_w1b", "category": "priv_field", "name": "민유경지 (통내대로 서변 좁은 필지)", "label": ""},
        {"id": "z06_priv_field_w2", "category": "priv_field", "name": "민유경지 (책응소 북동 ㄴ자 경지)", "label": ""},
        {"id": "z06_priv_field_w3", "category": "priv_field", "name": "민유경지 (중서 민유택지 안마당 경지)", "label": ""},
        {"id": "z06_priv_lot_nw", "category": "priv_lot", "name": "민유택지 (통내대로 북서단)", "label": "민유택지(民有宅地, 사유 집터)", "labelPos": [838, 1000]},
        {"id": "z06_priv_lot_w_front", "category": "priv_lot", "name": "민유택지 (책응소 북측 서변 집터)", "label": ""},
        {"id": "z06_priv_lot_w_mid", "category": "priv_lot", "name": "민유택지 (책응소 북측 계단형 대지)", "label": "민유택지(民有宅地, 사유 집터)", "labelPos": [982, 1395]},
        {"id": "z06_priv_lot_sw", "category": "priv_lot", "name": "민유택지 (책응소 남측)", "label": "민유택지(民有宅地, 사유 집터)", "labelPos": [832, 1855]},
        {"id": "z06_priv_lot_ne1", "category": "priv_lot", "name": "민유택지 (동북 민가 1)", "label": "민유택지(民有宅地, 사유 집터)", "labelPos": [2275, 1082]},
        {"id": "z06_priv_lot_ne2", "category": "priv_lot", "name": "민유택지 (동북 민가 2)", "label": ""},
        {"id": "z06_priv_lot_ne3", "category": "priv_lot", "name": "민유택지 (동북 민가 3)", "label": ""},
        {"id": "z06_priv_lot_ne4", "category": "priv_lot", "name": "민유택지 (동북 민가 4)", "label": ""},
        {"id": "z06_priv_lot_se1", "category": "priv_lot", "name": "민유택지 (동북 능선 남변 ㄱ자 민가 1)", "label": ""},
        {"id": "z06_priv_lot_se2", "category": "priv_lot", "name": "민유택지 (동북 능선 남변 민가 2)", "label": ""},
        {"id": "z06_priv_lot_se3", "category": "priv_lot", "name": "민유택지 (동북 능선 남변 ㄱ자 민가 3)", "label": ""},
        {"id": "z06_priv_lot_s1", "category": "priv_lot", "name": "민유택지 (남서단 민가)", "label": ""},
        {"id": "z06_priv_lot_s2", "category": "priv_lot", "name": "민유택지 (남동 하단 민가)", "label": ""},
        {"id": "z06_priv_lot_s3", "category": "priv_lot", "name": "민유택지 (남동 상단 ㄴ자 민가)", "label": ""},
        {"id": "z06_slope_ne_north", "category": "slope", "name": "경사지 (동북 능선 북·동·남 사면)", "label": "경사지(傾斜地, 비탈면)", "labelPos": [2540, 1256]},
        {"id": "z06_slope_madeung_south", "category": "slope", "name": "경사지 (마등산 남단 급경사)", "label": "경사지(傾斜地, 비탈면)", "labelPos": [1665, 1795]},
    ]

    for up in uv_polygons:
        item = {
            "id": up["id"],
            "category": up["category"],
            "name": up["name"],
            "label": up.get("label", ""),
            "pts": ink_ring(INK_RINGS[up["id"]]),
            "source": SRC_NOTE,
        }
        if up.get("labelPos"):
            item["labelPos"] = uv2w(up["labelPos"])
        validate_polygon_topology(item["id"], item["pts"])
        polygons.append(item)

    validate_polygon_topology(polygons[0]["id"], polygons[0]["pts"])

    # ------------------------------------------------------------------
    # 3) 길·개천: roads_1906.json 을 읽는다
    # ------------------------------------------------------------------
    r06 = json.load(open(os.path.join(ROOT, "scripts/early_roads/roads_1906.json"), encoding="utf-8"))
    roads_06 = r06["roads"]
    streams_06 = r06["streams"]

    # ------------------------------------------------------------------
    # 4) 원도 송림(松林)·초지(草地) 기호 1:1 원도 픽셀 추출 + 도로/천수 비침범 검증
    # ------------------------------------------------------------------
    pine_uv = [
        # 함춘원 북측 외곽 3그루 + 내부 12그루
        [1001, 868], [1083, 825], [1198, 800],
        [978, 954], [1154, 916], [1298, 868],
        [1043, 1034], [1179, 1004], [1274, 991],
        [1360, 1054], [1276, 1112], [1038, 1168],
        [955, 1235], [1254, 1233], [1156, 1309],
        # 동북 능선 송림 4그루
        [2196, 1344], [2067, 1409], [2168, 1435], [2367, 1316],
    ]
    grass_uv = [
        # 함춘원 내부 초지 기호 (12개)
        [940, 916], [949, 1084], [1113, 1068], [1342, 968], [1368, 1185],
        [1061, 1265], [1333, 1255], [1253, 1323], [1388, 1319],
        [1109, 1412], [1184, 1406], [1202, 1462],
        # 책응소 동측 흰 바탕 초지 기호 (7개 — 원도상 무채색 바탕에 풀 기호만 표기)
        [1131, 1495], [1194, 1524], [1147, 1564], [1198, 1605],
        [1101, 1633], [1156, 1664], [1062, 1716],
        # 남서 녹지 초지 기호 (4개)
        [917, 1803], [973, 1782], [904, 1868], [918, 1906],
        # 남측 길 동변 방추형 녹지 초지 기호 (9개)
        [1311, 1554], [1283, 1572], [1308, 1601], [1274, 1621],
        [1282, 1664], [1293, 1707], [1266, 1728], [1266, 1793], [1263, 1877],
        # 마등산 중앙 초지 기호 (17개)
        [1463, 1291], [1371, 1309], [1307, 1372], [1429, 1378], [1640, 1353], [1722, 1413],
        [1348, 1455], [1466, 1445], [1633, 1471], [1700, 1475], [1477, 1545], [1574, 1532],
        [1637, 1581], [1553, 1602], [1649, 1638], [1611, 1689], [1668, 1711],
        # 동북 사면 서측(14개) 및 동북 능선 남서부(3개) 초지 기호
        [1960, 1216], [2018, 1213], [2100, 1228], [1918, 1272], [1984, 1261],
        [2045, 1252], [2122, 1275], [1940, 1309], [2028, 1299], [1860, 1327],
        [1907, 1350], [1992, 1344], [2086, 1317], [1830, 1384],
        [1932, 1423], [1980, 1480], [2070, 1487],
    ]

    pine_coords = uv_chain(pine_uv)
    grass_coords = uv_chain(grass_uv)
    # 원도에서 읽은 자리가 지도의 길 위에 놓이는 기호는 지도에 그려진 기호의 자리를 쓴다
    pine_coords[pine_uv.index([1179, 1004])] = [-114.2, -123.6]
    grass_coords[grass_uv.index([1960, 1216])] = [90.4, -119.0]

    symbols = []
    for kind, coords, pad in [("pine", pine_coords, 2.2), ("grass", grass_coords, 1.5)]:
        for idx, (px, pz) in enumerate(coords):
            for r in roads_06:
                d, w = min_dist_to_road(px, pz, r)
                req = w * 0.5 + pad
                if d < req:
                    raise ValueError(
                        f"Symbol {kind}#{idx} at [{px}, {pz}] too close to road {r['id']}: dist={d:.2f}m < {req:.2f}m"
                    )
            for st in streams_06:
                d = min_dist_to_polyline(px, pz, st["pts"])
                req = st["width"] * 0.5 + 1.5
                if d < req:
                    raise ValueError(
                        f"Symbol {kind}#{idx} at [{px}, {pz}] too close to stream {st['id']}: dist={d:.2f}m < {req:.2f}m"
                    )
            symbols.append({"kind": kind, "pos": [px, pz]})

    legend_payload = {
        "title": "마등산실형도 기주(記註 · 1906.7) 및 영희전 구역",
        "source": "한국학중앙연구원 장서각 RD04549 · 광무 10년(1906) 7월 한성부 기수 김한표 측도 · 1:1,200",
        "categories": LEGEND_CATEGORIES,
        "boundary": boundary_ring,
        "polygons": polygons,
        "streams": streams_06,
        "streamLabel": {"text": "천수(川水, 개울·하천)", "pos": uv2w([773, 1620])},
        "grassLabel": {"text": "초지(草地, 풀밭)", "pos": uv2w([1145, 1605])},
        "boundaryLabel": {"text": "관·민지 전부(官·民地全部, 측량 전체 경계)", "pos": uv2w([2110, 1525])},
        "govLotPlanLines": [],
        "symbols": symbols,
    }
    return legend_payload, r06


def render_verification(legend_payload, roads_payload):
    from PIL import Image, ImageDraw
    Image.MAX_IMAGE_PIXELS = None

    im = Image.open(os.path.join(ROOT, "viewer/assets/maps/map_1906_madeungsan.jpg")).convert("RGBA")
    iw, ih = im.size
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, "RGBA")

    cat_rgba = {
        "gov_wild": (93, 150, 88, 65),
        "gov_lot": (91, 122, 163, 125),
        "priv_field": (224, 121, 137, 70),
        "priv_lot": (227, 139, 50, 110),
        "slope": (123, 122, 118, 105),
        "yeonghuijeon": (126, 98, 173, 80),
    }
    cat_stroke = {
        "gov_wild": (40, 100, 42, 220),
        "gov_lot": (38, 61, 92, 250),
        "priv_field": (180, 55, 75, 220),
        "priv_lot": (165, 82, 10, 240),
        "slope": (65, 65, 65, 230),
        "yeonghuijeon": (76, 52, 117, 240),
    }
    for poly in legend_payload["polygons"]:
        pts = [bg.xz_to_tex(x, z, w=iw, h=ih) for x, z in poly["pts"]]
        dr.polygon(pts, fill=cat_rgba[poly["category"]], outline=cat_stroke[poly["category"]])
        for h in poly.get("holes", []):
            hpts = [bg.xz_to_tex(x, z, w=iw, h=ih) for x, z in h]
            dr.polygon(hpts, fill=(0, 0, 0, 0), outline=cat_stroke[poly["category"]])

    bpts = [bg.xz_to_tex(x, z, w=iw, h=ih) for x, z in legend_payload["boundary"]]
    dr.line(bpts, fill=(220, 30, 45, 245), width=3)

    for s in roads_payload["streams"]:
        pts = [bg.xz_to_tex(x, z, w=iw, h=ih) for x, z in s["pts"]]
        dr.line(pts, fill=(25, 145, 230, 235), width=max(3, int(s["width"] * 1.8)))

    for r in roads_payload["roads"]:
        if not r["id"].startswith("r06_"):
            continue
        pts = [bg.xz_to_tex(x, z, w=iw, h=ih) for x, z in r["pts"]]
        dr.line(pts, fill=(255, 210, 40, 140), width=max(4, int(r["width"] * 1.6)))
        dr.line(pts, fill=(20, 20, 20, 220), width=1)

    for sym in legend_payload["symbols"]:
        px, py = bg.xz_to_tex(*sym["pos"], w=iw, h=ih)
        if sym["kind"] == "pine":
            dr.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(35, 115, 48, 235), outline=(15, 55, 22, 255))
        else:
            dr.polygon([(px, py - 4), (px + 4, py), (px, py + 4), (px - 4, py)], fill=(125, 190, 55, 230), outline=(45, 85, 18, 255))

    comp = Image.alpha_composite(im, ov).convert("RGB")
    out_dir = os.path.join(ROOT, "out/map_1906_madeungsan")
    os.makedirs(out_dir, exist_ok=True)
    tx0, ty0 = bg.xz_to_tex(-245, -335, w=iw, h=ih)
    tx1, ty1 = bg.xz_to_tex(315, 185, w=iw, h=ih)
    comp.crop((int(tx0), int(ty0), int(tx1), int(ty1))).save(os.path.join(out_dir, "verify_trace_1906_full.jpg"), quality=92)
    print("Saved verification overlay in out/map_1906_madeungsan/verify_trace_1906_full.jpg")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-only", action="store_true")
    args = ap.parse_args()
    legend_payload, roads_payload = build_madeungsan_data()
    render_verification(legend_payload, roads_payload)
    if args.verify_only:
        return

    leg_path = os.path.join(ROOT, "viewer/data/madeungsan_1906_legend.json")
    with open(leg_path, "w", encoding="utf-8") as f:
        json.dump(legend_payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(
        f"Wrote madeungsan_1906_legend.json ({len(legend_payload['categories'])} categories, "
        f"{len(legend_payload['polygons'])} polygons, {len(legend_payload['symbols'])} symbols)"
    )


if __name__ == "__main__":
    main()
