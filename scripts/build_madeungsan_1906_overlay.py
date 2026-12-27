#!/usr/bin/env python3
"""1906 마등산실형도(장서각 RD04549) 원도 픽셀 1:1 정밀 추출 기반 도로·천수·지명 및 기주(記註·주기) 생성기.

원도 스캔본(jsg_1906_madeungsan_RD04549.jpg · 3843×2611 px · 1:1,200)의 원본 픽셀 좌표 (u, v)에서
직접 추출한 모든 먹선·채색 구획과 기호(官有原野·官有宅地·民有耕地·民有宅地·道路·川水·傾斜地·松林·草地·官民地全部)를
build_geodata.py의 현행 7기준점 4자유도 유사변환(T_new)으로 월드 좌표 (x, z)에 직접 투영한다.
원도에 없는 임의 구획은 생성하지 않으며, 모든 폴리곤의 위상 무결성(자기교차 0, 홀 포함)과
송림·초지 기호의 도로·천수 비침범 여부를 자동 검증한다.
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


def catmull_rom_chain(pts, step=8.0, alpha=0.5):
    """Centripetal Catmull-Rom spline resampling for smooth natural curves without overshoot."""
    if len(pts) < 3:
        return [[round(float(p[0]), 2), round(float(p[1]), 2)] for p in pts]

    p_start = [2.0 * pts[0][0] - pts[1][0], 2.0 * pts[0][1] - pts[1][1]]
    p_end = [2.0 * pts[-1][0] - pts[-2][0], 2.0 * pts[-1][1] - pts[-2][1]]
    ext = [p_start] + list(pts) + [p_end]

    out = [[round(float(pts[0][0]), 2), round(float(pts[0][1]), 2)]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        if seg_len < 1e-4:
            continue
        n_sub = max(1, int(math.ceil(seg_len / step)))

        def knot(ti, a, b):
            return ti + max(math.hypot(b[0] - a[0], b[1] - a[1]), 1e-4) ** alpha

        t0 = 0.0
        t1 = knot(t0, p0, p1)
        t2 = knot(t1, p1, p2)
        t3 = knot(t2, p2, p3)

        for s in range(1, n_sub + 1):
            t = t1 + (t2 - t1) * (s / n_sub)

            def lerp(a, b, ta, tb):
                denom = tb - ta
                if abs(denom) < 1e-9:
                    return a
                w = (t - ta) / denom
                return [a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w]

            a1 = lerp(p0, p1, t0, t1)
            a2 = lerp(p1, p2, t1, t2)
            a3 = lerp(p2, p3, t2, t3)
            b1 = lerp(a1, a2, t0, t2)
            b2 = lerp(a2, a3, t1, t3)
            c = lerp(b1, b2, t1, t2)
            out.append([round(c[0], 2), round(c[1], 2)])
    return out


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


def build_madeungsan_data():
    uv2w = make_uv_to_world_1906_transform()
    uv_chain = lambda pts: [uv2w(p) for p in pts]

    # ------------------------------------------------------------------
    # 1) 관·민지 전부 경계선 (원도 붉은 파선 외곽 1:1 픽셀 추출)
    # ------------------------------------------------------------------
    boundary_uv = [
        [799, 945], [880, 938], [1040, 886], [1200, 835], [1381, 767],
        [1560, 835], [1740, 905], [1916, 976], [1964, 1094], [2024, 1090],
        [1998, 1138], [1996, 1188], [2068, 1208], [2202, 1254], [2330, 1222],
        [2444, 1244], [2456, 1272], [2520, 1270], [2588, 1236], [2648, 1236],
        [2686, 1280], [2690, 1326], [2684, 1344], [2602, 1362], [2550, 1384],
        [2428, 1392], [2334, 1402], [2246, 1432], [2194, 1474], [2122, 1498],
        [2044, 1514], [1956, 1520], [1902, 1732], [1738, 1745],
        [1734, 1762], [1710, 1770], [1655, 1762], [1600, 1742], [1560, 1734],
        [1492, 1852], [1452, 1938], [1446, 1966], [1274, 1965],
        [1234, 1974], [1135, 1948], [1040, 1933], [968, 1919],
        [882, 1912], [772, 1900], [776, 1700], [780, 1450],
        [786, 1250], [796, 1054], [799, 945],
    ]
    boundary_ring = uv_chain(boundary_uv)

    # ------------------------------------------------------------------
    # 2) 원도 도로망 및 천수 (원도 픽셀 1:1 중심선)
    # ------------------------------------------------------------------
    tongnaedaero_mid_uv = [
        [752, 910], [742, 1200], [730, 1500], [722, 1800], [716, 2060],
    ]
    hamchun_loop_uv = catmull_rom_chain([
        [1266, 745], [1280, 775], [1284, 800], [1276, 825], [1250, 845],
        [1198, 868], [1138, 895], [1085, 922], [1055, 948], [1052, 974],
        [1078, 994], [1120, 996], [1180, 982], [1248, 960], [1310, 938],
        [1358, 916], [1375, 906], [1392, 926], [1412, 940],
    ], step=8.0)
    madeung_ns_uv = (
        catmull_rom_chain([[1405, 765], [1414, 880], [1422, 1020], [1430, 1140], [1436, 1218]], step=10.0)
        + catmull_rom_chain([[1436, 1218], [1385, 1246], [1340, 1278], [1302, 1320], [1270, 1368], [1248, 1418], [1237, 1465], [1234, 1488]], step=8.0)[1:]
        + catmull_rom_chain([[1234, 1488], [1230, 1560], [1226, 1650], [1222, 1740], [1220, 1820], [1223, 1875], [1237, 1945], [1246, 2020], [1250, 2120], [1254, 2245]], step=10.0)[1:]
    )
    madeung_n_ew_uv = catmull_rom_chain([
        [1436, 1218], [1510, 1248], [1585, 1278], [1665, 1310], [1716, 1338], [1770, 1384],
    ], step=8.0)
    madeung_s_curve_uv = catmull_rom_chain([
        [1234, 1488], [1285, 1510], [1345, 1538], [1405, 1575], [1465, 1612],
        [1515, 1650], [1546, 1682], [1558, 1712],
    ], step=8.0)
    madeung_east_s_uv = catmull_rom_chain([
        [1770, 1384], [1745, 1435], [1721, 1495], [1705, 1545],
        [1705, 1605], [1701, 1665], [1708, 1705], [1720, 1736],
    ], step=8.0)
    yh_se_lane_uv = (
        catmull_rom_chain([[1770, 1384], [1835, 1320], [1905, 1248], [1960, 1185], [2014, 1100], [2035, 1082]], step=8.0)
        + catmull_rom_chain([[2035, 1082], [2115, 1068], [2190, 1052], [2248, 1038], [2330, 1040], [2405, 1044]], step=10.0)[1:]
    )
    yh_south_branch_uv = [[1918, 976], [2040, 996], [2160, 1012], [2280, 1028], [2408, 1030]]
    ne_ridge_lane_uv = catmull_rom_chain([
        [1770, 1384], [1845, 1425], [1904, 1456], [1940, 1445],
        [1992, 1425], [2025, 1378], [2068, 1358], [2120, 1338], [2164, 1300], [2196, 1255],
    ], step=8.0)
    chaekeung_sw_uv = catmull_rom_chain([
        [1034, 1762], [1025, 1796], [990, 1828], [964, 1858], [960, 1898], [959, 1924],
    ], step=8.0)
    south_edge_lane_uv = catmull_rom_chain([
        [959, 1924], [972, 1934], [1040, 1945], [1110, 1957], [1168, 1969], [1204, 1982], [1234, 1978],
    ], step=8.0)
    se_farm_path_uv = [
        [1558, 1712], [1522, 1775], [1488, 1840], [1461, 1905],
        [1444, 1958], [1443, 1984], [1431, 1996], [1438, 2035],
        [1450, 2070], [1455, 2088], [1446, 2106],
    ]
    tongnaedaero_stream_uv = [
        [800, 910], [795, 1054], [786, 1244], [778, 1450],
        [773, 1650], [769, 1850], [768, 2020], [766, 2080], [752, 2145],
    ]

    # ------------------------------------------------------------------
    # 3) 공유 곡선 경계선 (인접 필지 간 틈새·겹침 0)
    # ------------------------------------------------------------------
    s_strip_east_uv = catmull_rom_chain([
        [1342, 1546], [1331, 1595], [1317, 1650], [1311, 1705], [1301, 1755],
        [1292, 1805], [1286, 1860], [1280, 1894], [1254, 1934],
    ], step=8.0)
    s_strip_west_uv = catmull_rom_chain([
        [1254, 1934], [1250, 1890], [1247, 1845], [1244, 1805], [1248, 1755],
        [1253, 1690], [1256, 1630], [1266, 1575], [1279, 1518],
    ], step=8.0)
    ne_ridge_inner_uv = catmull_rom_chain([
        [2174, 1316], [2226, 1298], [2310, 1286], [2410, 1280], [2505, 1278],
        [2562, 1284], [2575, 1296], [2566, 1308], [2510, 1322], [2420, 1338],
        [2340, 1364], [2272, 1402], [2216, 1442], [2162, 1480],
        [2104, 1498], [2036, 1508], [1954, 1512],
    ], step=8.0)
    madeung_cliff_north_uv = catmull_rom_chain([
        [1560, 1734], [1600, 1742], [1655, 1762], [1710, 1770], [1734, 1762], [1740, 1742],
    ], step=6.0)

    # ------------------------------------------------------------------
    # 4) 지목별 구획 폴리곤 (원도 채색·먹선 1:1 추출, 임의 구획 없음)
    # ------------------------------------------------------------------
    # 영희전 외담장 남측 경계를 새 1906 북측 경계에 정확히 맞춤
    nw_peak = uv2w([1381, 767])
    ne_yh_corner = uv2w([1916, 976])
    yh_south_mid1 = uv2w([1560, 835])
    yh_south_mid2 = uv2w([1740, 905])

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
                [round(ne_yh_corner[0], 2), round(ne_yh_corner[1] - 1.2, 2)],
                [round(yh_south_mid2[0], 2), round(yh_south_mid2[1] - 1.2, 2)],
                [round(yh_south_mid1[0], 2), round(yh_south_mid1[1] - 1.2, 2)],
                [round(nw_peak[0], 2), round(nw_peak[1] - 1.2, 2)],
                [-82.0, -225.0], [-108.0, -267.0],
            ],
            "source": YH_SRC_NOTE,
        },
    ]

    uv_polygons = [
        # ---- 관유원야 (官有原野, 원도 녹색 채색 6개 구획) ----
        {
            "id": "z06_gov_wild_hamchun",
            "category": "gov_wild",
            "name": "관유원야 · 송림 (함춘원)",
            "label": "관유원야(官有原野, 국유 들판·임야)",
            "labelPos": [1120, 1210],
            "pts": [
                [879, 938], [1040, 886], [1200, 835], [1378, 768],
                [1390, 905], [1402, 1040], [1416, 1205],
                [1370, 1236], [1325, 1272], [1285, 1320], [1252, 1376], [1232, 1428], [1224, 1480],
                [1055, 1475], [1067, 1331], [876, 1313], [876, 1292], [860, 1291],
                [868, 1185], [879, 1063],
            ],
        },
        {
            "id": "z06_gov_wild_madeung",
            "category": "gov_wild",
            "name": "관유원야 · 초지 (마등산)",
            "label": "관유원야(官有原野, 국유 들판·임야)",
            "labelPos": [1545, 1485],
            "pts": (
                [[1442, 1230], [1510, 1255], [1585, 1285], [1665, 1317], [1710, 1344], [1762, 1396]]
                + [[1742, 1435], [1714, 1495], [1695, 1545], [1695, 1605], [1692, 1665], [1698, 1712], [1714, 1752], [1730, 1764]]
                + list(reversed(madeung_cliff_north_uv))[1:]
                + [[1560, 1702], [1545, 1662], [1502, 1624], [1448, 1586], [1392, 1554], [1334, 1520], [1278, 1494], [1246, 1476]]
                + [[1262, 1418], [1284, 1368], [1316, 1322], [1356, 1280], [1400, 1248]]
            ),
        },
        {
            "id": "z06_gov_wild_s_strip",
            "category": "gov_wild",
            "name": "관유원야 · 초지 (남측 길 동변 방추형 녹지)",
            "label": "",
            "pts": (
                catmull_rom_chain([[1279, 1518], [1285, 1517], [1295, 1522], [1342, 1546]], step=6.0)
                + s_strip_east_uv[1:]
                + s_strip_west_uv[1:-1]
            ),
        },
        {
            "id": "z06_gov_wild_sw_wedge",
            "category": "gov_wild",
            "name": "관유원야 · 초지 (남서 녹지)",
            "label": "",
            "pts": [
                [892, 1776], [960, 1768], [1024, 1762],
                [1020, 1788], [984, 1820], [954, 1852], [951, 1898], [950, 1918],
                [882, 1912], [883, 1850],
            ],
        },
        {
            "id": "z06_gov_wild_ne_west",
            "category": "gov_wild",
            "name": "관유원야 · 초지 (동북 사면 서측)",
            "label": "관유원야(官有原野, 국유 들판·임야)",
            "labelPos": [2005, 1295],
            "pts": (
                [[1784, 1384], [1846, 1322], [1914, 1252], [1966, 1196], [1996, 1188], [2068, 1208], [2202, 1254]]
                + catmull_rom_chain([
                    [2202, 1254], [2166, 1296], [2122, 1332], [2068, 1352],
                    [2024, 1372], [1990, 1418], [1940, 1438], [1904, 1448],
                    [1846, 1416], [1784, 1384],
                ], step=8.0)[1:-1]
            ),
        },
        {
            "id": "z06_gov_wild_ne_ridge",
            "category": "gov_wild",
            "name": "관유원야 · 송림 (동북 능선)",
            "label": "송림(松林, 소나무 숲)",
            "labelPos": [2280, 1340],
            "pts": (
                catmull_rom_chain([
                    [1786, 1404], [1845, 1434], [1904, 1464], [1942, 1453], [1998, 1432],
                    [2032, 1386], [2076, 1366], [2128, 1344], [2174, 1316],
                ], step=8.0)[:-1]
                + ne_ridge_inner_uv
                + [[1876, 1468]]
            ),
        },

        # ---- 관유택지 (官有宅地, 원도 회색 건물 평면 5동 1:1 추출) ----
        {
            "id": "z06_gov_lot_chaekeung_main",
            "category": "gov_lot",
            "name": "관유택지 (책응소 서측 주건물)",
            "label": "관유택지(官有宅地, 국유 건물터)",
            "labelPos": [885, 1695],
            "pts": [
                [779, 1463], [936, 1469], [935, 1495], [797, 1490],
                [795, 1642], [846, 1645], [846, 1662], [795, 1659],
                [795, 1679], [873, 1682], [872, 1705], [775, 1701],
            ],
        },
        {
            "id": "z06_gov_lot_chaekeung_nw",
            "category": "gov_lot",
            "name": "관유택지 (책응소 북서 ㄱ자 전각)",
            "label": "",
            "pts": [
                [827, 1518], [924, 1521], [924, 1536], [932, 1536],
                [932, 1551], [845, 1548], [843, 1575], [825, 1574],
            ],
        },
        {
            "id": "z06_gov_lot_chaekeung_se",
            "category": "gov_lot",
            "name": "관유택지 (책응소 동남 ㄴ자 전각)",
            "label": "",
            "pts": [
                [941, 1560], [968, 1561], [964, 1689], [883, 1688],
                [884, 1665], [938, 1667],
            ],
        },
        {
            "id": "z06_gov_lot_chaekeung_ne",
            "category": "gov_lot",
            "name": "관유택지 (책응소 북동 부속건물)",
            "label": "",
            "pts": [[955, 1519], [1012, 1521], [1011, 1536], [954, 1534]],
        },
        {
            "id": "z06_gov_lot_shrine",
            "category": "gov_lot",
            "name": "관유택지 (동측 방형단 건물)",
            "label": "",
            "pts": [[1072, 1545], [1095, 1546], [1095, 1568], [1072, 1567]],
        },

        # ---- 민유경지 (民有耕地, 원도 분홍+가로점선 8필지 1:1 추출) ----
        {
            "id": "z06_priv_field_ne",
            "category": "priv_field",
            "name": "민유경지 (영희전 남측 대경지)",
            "label": "민유경지(民有耕地, 사유 농지·밭)",
            "labelPos": [1685, 1085],
            "pts": [
                [1430, 818], [1518, 829], [1605, 858], [1740, 908], [1915, 978],
                [1962, 1094], [2020, 1090], [1952, 1184], [1895, 1246], [1828, 1314], [1770, 1368],
                [1724, 1326], [1665, 1300], [1585, 1268], [1510, 1238], [1446, 1212],
                [1440, 1040], [1434, 880],
            ],
        },
        {
            "id": "z06_priv_field_se",
            "category": "priv_field",
            "name": "민유경지 (마등산 동남측)",
            "label": "민유경지(民有耕地, 사유 농지·밭)",
            "labelPos": [1825, 1605],
            "pts": [
                [1776, 1408], [1866, 1466], [1952, 1518], [1902, 1732], [1738, 1745],
                [1728, 1718], [1718, 1665], [1720, 1605], [1720, 1545], [1734, 1495], [1758, 1445],
            ],
        },
        {
            "id": "z06_priv_field_sc",
            "category": "priv_field",
            "name": "민유경지 (마등산 남측)",
            "label": "민유경지(民有耕地, 사유 농지·밭)",
            "labelPos": [1385, 1765],
            "pts": (
                [[1342, 1546], [1402, 1582], [1460, 1620], [1508, 1658], [1538, 1694], [1550, 1722]]
                + [[1514, 1775], [1480, 1840], [1452, 1905], [1442, 1966], [1274, 1965], [1254, 1934]]
                + list(reversed(s_strip_east_uv[1:-1]))
            ),
        },
        {
            "id": "z06_priv_field_sw",
            "category": "priv_field",
            "name": "민유경지 (책응소 남동측)",
            "label": "민유경지(民有耕地, 사유 농지·밭)",
            "labelPos": [1115, 1845],
            "pts": [
                [1218, 1652], [1211, 1740], [1206, 1820], [1208, 1882], [1220, 1966],
                [1135, 1946], [1040, 1931], [972, 1916], [972, 1862], [998, 1834], [1034, 1802], [1042, 1756],
            ],
        },
        {
            "id": "z06_priv_field_w1",
            "category": "priv_field",
            "name": "민유경지 (통내대로 북서변 상단)",
            "label": "",
            "pts": [[798, 1054], [879, 1063], [868, 1185], [864, 1228], [840, 1230], [788, 1244], [792, 1160]],
        },
        {
            "id": "z06_priv_field_w1b",
            "category": "priv_field",
            "name": "민유경지 (통내대로 서변 좁은 필지)",
            "label": "",
            "pts": [[787, 1255], [823, 1248], [826, 1353], [784, 1352]],
        },
        {
            "id": "z06_priv_field_w2",
            "category": "priv_field",
            "name": "민유경지 (책응소 북동 ㄴ자 경지)",
            "label": "",
            "pts": [[1017, 1455], [1055, 1456], [1054, 1521], [961, 1517], [961, 1466], [1016, 1468]],
        },
        {
            "id": "z06_priv_field_w3",
            "category": "priv_field",
            "name": "민유경지 (중서 민유택지 안마당 경지)",
            "label": "",
            "pts": [[849, 1368], [866, 1372], [884, 1372], [910, 1368], [912, 1441], [848, 1441]],
        },

        # ---- 민유택지 (民有宅地, 원도 주황 채색 14개소 1:1 추출) ----
        {
            "id": "z06_priv_lot_nw",
            "category": "priv_lot",
            "name": "민유택지 (통내대로 북서단)",
            "label": "민유택지(民有宅地, 사유 집터)",
            "labelPos": [838, 1000],
            "pts": [[799, 945], [879, 938], [879, 1063], [798, 1054]],
        },
        {
            "id": "z06_priv_lot_w_front",
            "category": "priv_lot",
            "name": "민유택지 (책응소 북측 서변 집터)",
            "label": "",
            "pts": [[784, 1366], [837, 1369], [836, 1411], [819, 1412], [818, 1450], [781, 1449]],
        },
        {
            "id": "z06_priv_lot_w_mid",
            "category": "priv_lot",
            "name": "민유택지 (책응소 북측 계단형 대지)",
            "label": "민유택지(民有宅地, 사유 집터)",
            "labelPos": [982, 1395],
            "pts": [
                [842, 1239], [864, 1241], [860, 1291], [876, 1292], [876, 1313],
                [1067, 1331], [1055, 1456], [1017, 1455], [1016, 1465], [923, 1462],
                [923, 1451], [818, 1450], [819, 1412], [836, 1411], [837, 1369],
                [836, 1358], [843, 1269], [839, 1269],
            ],
            "holes": [
                [
                    [849, 1368], [866, 1372], [884, 1372], [910, 1368],
                    [912, 1367], [1009, 1370], [1009, 1379], [923, 1376],
                    [922, 1413], [952, 1411], [952, 1421], [922, 1425],
                    [922, 1446], [912, 1445], [912, 1441], [848, 1441],
                ],
            ],
        },
        {
            "id": "z06_priv_lot_sw",
            "category": "priv_lot",
            "name": "민유택지 (책응소 남측)",
            "label": "민유택지(民有宅地, 사유 집터)",
            "labelPos": [832, 1855],
            "pts": [
                [772, 1751], [892, 1776], [883, 1850], [882, 1912],
                [811, 1912], [811, 1903], [772, 1903],
                [772, 1825], [822, 1825], [822, 1814], [772, 1814],
            ],
        },
        {"id": "z06_priv_lot_ne1", "category": "priv_lot", "name": "민유택지 (동북 민가 1)", "label": "민유택지(民有宅地, 사유 집터)", "labelPos": [2275, 1082], "pts": [[2204, 1114], [2242, 1116], [2241, 1135], [2203, 1133]]},
        {"id": "z06_priv_lot_ne2", "category": "priv_lot", "name": "민유택지 (동북 민가 2)", "label": "", "pts": [[2284, 1097], [2307, 1102], [2305, 1113], [2282, 1108]]},
        {"id": "z06_priv_lot_ne3", "category": "priv_lot", "name": "민유택지 (동북 민가 3)", "label": "", "pts": [[2278, 1126], [2298, 1125], [2302, 1166], [2282, 1167]]},
        {"id": "z06_priv_lot_ne4", "category": "priv_lot", "name": "민유택지 (동북 민가 4)", "label": "", "pts": [[2338, 1088], [2360, 1089], [2358, 1116], [2336, 1115]]},
        {"id": "z06_priv_lot_se1", "category": "priv_lot", "name": "민유택지 (동북 능선 남변 ㄱ자 민가 1)", "label": "", "pts": [[1986, 1528], [2011, 1520], [2020, 1545], [2007, 1549], [2003, 1538], [1990, 1542]]},
        {"id": "z06_priv_lot_se2", "category": "priv_lot", "name": "민유택지 (동북 능선 남변 민가 2)", "label": "", "pts": [[2056, 1520], [2086, 1528], [2081, 1546], [2052, 1538]]},
        {"id": "z06_priv_lot_se3", "category": "priv_lot", "name": "민유택지 (동북 능선 남변 ㄱ자 민가 3)", "label": "", "pts": [[2246, 1437], [2256, 1434], [2266, 1474], [2241, 1481], [2245, 1495], [2232, 1498], [2226, 1471], [2253, 1464]]},
        {"id": "z06_priv_lot_s1", "category": "priv_lot", "name": "민유택지 (남서단 민가)", "label": "", "pts": [[884, 2069], [906, 2064], [910, 2086], [888, 2092]]},
        {"id": "z06_priv_lot_s2", "category": "priv_lot", "name": "민유택지 (남동 하단 민가)", "label": "", "pts": [[1427, 2072], [1449, 2083], [1439, 2111], [1415, 2099]]},
        {"id": "z06_priv_lot_s3", "category": "priv_lot", "name": "민유택지 (남동 상단 ㄴ자 민가)", "label": "", "pts": [[1554, 1898], [1572, 1894], [1582, 1924], [1592, 1921], [1599, 1945], [1570, 1953]]},

        # ---- 경사지 (傾斜地, 원도 회색 비탈면 2개소 1:1 추출) ----
        {
            "id": "z06_slope_ne_north",
            "category": "slope",
            "name": "경사지 (동북 능선 북·동·남 사면)",
            "label": "경사지(傾斜地, 비탈면)",
            "labelPos": [2540, 1256],
            "pts": (
                [
                    [2202, 1254], [2330, 1222], [2444, 1244], [2456, 1272], [2520, 1270],
                    [2588, 1236], [2648, 1236], [2686, 1280], [2690, 1326], [2684, 1344],
                    [2602, 1362], [2550, 1384], [2428, 1392], [2334, 1402], [2246, 1432],
                    [2194, 1474], [2122, 1498], [2044, 1514], [1956, 1520],
                ]
                + list(reversed(ne_ridge_inner_uv))
            ),
        },
        {
            "id": "z06_slope_madeung_south",
            "category": "slope",
            "name": "경사지 (마등산 남단 급경사)",
            "label": "경사지(傾斜地, 비탈면)",
            "labelPos": [1665, 1795],
            "pts": (
                madeung_cliff_north_uv
                + catmull_rom_chain([
                    [1740, 1742], [1740, 1785], [1720, 1802], [1675, 1814],
                    [1632, 1804], [1595, 1776], [1560, 1734],
                ], step=6.0)[1:-1]
            ),
        },
    ]

    for up in uv_polygons:
        item = {
            "id": up["id"],
            "category": up["category"],
            "name": up["name"],
            "label": up.get("label", ""),
            "pts": uv_chain(up["pts"]),
            "source": SRC_NOTE,
        }
        if up.get("labelPos"):
            item["labelPos"] = uv2w(up["labelPos"])
        if up.get("holes"):
            item["holes"] = [uv_chain(h) for h in up["holes"]]
        validate_polygon_topology(item["id"], item["pts"], item.get("holes"))
        polygons.append(item)

    validate_polygon_topology(polygons[0]["id"], polygons[0]["pts"])

    # ------------------------------------------------------------------
    # 5) 1906 도로망 및 천수 구성 (외곽 간선은 roads_1908의 1907 원도 추출 도로 유지, 내부 11선 + 통내대로 1:1 정합)
    # ------------------------------------------------------------------
    r08 = json.load(open(os.path.join(ROOT, "scripts/early_roads/roads_1908.json"), encoding="utf-8"))
    exclude_ids = {
        "r07_changgyeonggungro",
        "r08_west_main",
        "r08_hosp_main_approach",
        "r08_hosp_porch",
        "r08_pibyeongsa_ew",
        "r08_395_west_branch",
        "r08_395_east_road",
        "r08_yg_ne_alley",
        "r08_yg_mid_ew",
        "r08_yg_mid_ne",
        "r08_yg_e_ns",
    }
    roads_06 = [r for r in r08["roads"] if r["id"] not in exclude_ids]

    tongnaedaero_mid = uv_chain(tongnaedaero_mid_uv)
    west_base = next(
        (r for r in r08["roads"] if r["id"] in ("r07_changgyeonggungro", "r08_west_main")),
        None,
    )
    if west_base is None:
        raise ValueError("roads_1908.json에 창경궁 앞 큰길(r07_changgyeonggungro)이 없습니다.")
    west_north = [p for p in west_base["pts"] if p[1] < tongnaedaero_mid[0][1] - 4.0]
    west_south = [p for p in west_base["pts"] if p[1] > tongnaedaero_mid[-1][1] + 4.0]
    roads_06.insert(0, {
        "id": "r06_tongnaedaero",
        "name": "통내대로(창경궁 앞 큰길)",
        "kind": "primary",
        "width": 10.0,
        "sidewalk": False,
        "pts": west_north + tongnaedaero_mid + west_south,
        "source": f"{SRC_NOTE} + 외곽 1907 최신경성전도",
    })

    internal_roads = [
        {"id": "r06_hamchun_loop", "name": "함춘원 북측 곡선길", "kind": "path", "width": 4.0, "sidewalk": False, "pts": uv_chain(hamchun_loop_uv), "source": SRC_NOTE},
        {"id": "r06_madeung_ns", "name": "함춘원·마등산 중앙 남북길", "kind": "service", "width": 5.6, "sidewalk": False, "pts": uv_chain(madeung_ns_uv), "source": SRC_NOTE},
        {"id": "r06_madeung_n_ew", "name": "마등산 북측 사잇길", "kind": "path", "width": 3.4, "sidewalk": False, "pts": uv_chain(madeung_n_ew_uv), "source": SRC_NOTE},
        {"id": "r06_madeung_s_curve", "name": "마등산 남측 곡선길", "kind": "path", "width": 3.4, "sidewalk": False, "pts": uv_chain(madeung_s_curve_uv), "source": SRC_NOTE},
        {"id": "r06_madeung_east_s", "name": "마등산 동측 길", "kind": "path", "width": 3.2, "sidewalk": False, "pts": uv_chain(madeung_east_s_uv), "source": SRC_NOTE},
        {"id": "r06_yh_se_lane", "name": "마등산~영희전 남동 길", "kind": "path", "width": 3.8, "sidewalk": False, "pts": uv_chain(yh_se_lane_uv), "source": SRC_NOTE},
        {"id": "r06_yh_south_branch", "name": "영희전 남측 직선 소로", "kind": "path", "width": 2.2, "sidewalk": False, "pts": uv_chain(yh_south_branch_uv), "source": SRC_NOTE},
        {"id": "r06_ne_ridge_lane", "name": "동북 능선 사잇길", "kind": "path", "width": 3.4, "sidewalk": False, "pts": uv_chain(ne_ridge_lane_uv), "source": SRC_NOTE},
        {"id": "r06_chaekeung_sw", "name": "책응소 남서 곡선길", "kind": "path", "width": 3.2, "sidewalk": False, "pts": uv_chain(chaekeung_sw_uv), "source": SRC_NOTE},
        {"id": "r06_south_edge_lane", "name": "남측 경계 길", "kind": "path", "width": 3.0, "sidewalk": False, "pts": uv_chain(south_edge_lane_uv), "source": SRC_NOTE},
        {"id": "r06_se_farm_path", "name": "남동 민유지 사잇길", "kind": "path", "width": 1.4, "sidewalk": False, "pts": uv_chain(se_farm_path_uv), "source": SRC_NOTE},
    ]
    roads_06.extend(internal_roads)

    streams_06 = list(r08.get("streams", []))
    streams_06.append({
        "id": "s06_tongnaedaero_ditch",
        "name": "통내대로 동변 천수(川水, 개울)",
        "width": 2.2,
        "pts": uv_chain(tongnaedaero_stream_uv),
        "source": SRC_NOTE,
    })

    # ------------------------------------------------------------------
    # 6) 원도 송림(松林)·초지(草地) 기호 1:1 원도 픽셀 추출 + 도로/천수 비침범 검증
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

    symbols = []
    for kind, coords, pad in [("pine", pine_coords, 2.2), ("grass", grass_coords, 1.5)]:
        for idx, (px, pz) in enumerate(coords):
            for r in roads_06:
                d = min_dist_to_polyline(px, pz, r["pts"])
                req = r["width"] * 0.5 + pad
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

    # ------------------------------------------------------------------
    # 7) 지명·도로 이름표 (당시 용어는 (한자, 한글의미) 병기)
    # ------------------------------------------------------------------
    lbl_src = "1906 마등산실형도(장서각 RD04549 · 광무 10년 7월) 원도 표기"
    lbl_src_1907 = "1907 최신경성전도(1:10,000 · 병원 둘레 실측 7점 재정합) 원도 추출"
    labels_06 = [
        {"id": "lbl06_changgyeonggung", "name": "창경궁(昌慶宮)", "name_ko": "창경궁", "name_print": "昌慶宮", "pos": uv2w([630, 1520]), "kind": "major", "source": lbl_src},
        {"id": "lbl06_honghwamun", "name": "홍화문(弘化門, 창경궁 정문)", "name_ko": "홍화문", "name_print": "弘化門", "meaning_ko": "창경궁 정문", "pos": uv2w([655, 1180]), "kind": "landmark", "source": lbl_src},
        {"id": "lbl06_tongnaedaero", "name": "통내대로(統內大路, 창경궁 앞 큰길)", "name_ko": "통내대로", "name_print": "統內大路", "meaning_ko": "창경궁 앞 큰길", "pos": uv2w([730, 1790]), "kind": "road", "source": lbl_src},
        {"id": "lbl06_chaekeungso", "name": "책응소(策應所, 왕실 제향 실무관청)", "name_ko": "책응소", "name_print": "策應所", "meaning_ko": "왕실 제향 실무관청", "pos": uv2w([895, 1600]), "kind": "landmark", "source": lbl_src},
        {"id": "lbl06_hamchunwon", "name": "함춘원(含春苑, 창경궁 동쪽 후원)", "name_ko": "함춘원", "name_print": "含春苑", "meaning_ko": "창경궁 동쪽 후원", "pos": uv2w([1166, 1135]), "kind": "major", "source": lbl_src},
        {"id": "lbl06_madeungsan", "name": "마등산(馬登山)", "name_ko": "마등산", "name_print": "馬登山", "pos": uv2w([1572, 1395]), "kind": "major", "source": lbl_src},
        {"id": "lbl06_sinjangno", "name": "신작로(新作路, 새로 낸 큰길)", "name_ko": "신작로", "name_print": "新作路", "meaning_ko": "새로 낸 큰길", "pos": uv2w([2820, 1300]), "kind": "road", "source": lbl_src},
        {"id": "lbl06_minyujeon", "name": "민유지(民有地, 개인 소유 토지)", "name_ko": "민유지", "name_print": "民有地", "meaning_ko": "개인 소유 토지", "pos": uv2w([1775, 1870]), "kind": "major", "source": lbl_src},
        {"id": "lbl06_taemyo", "name": "태묘(太廟, 종묘)", "name_ko": "태묘(종묘)", "name_print": "太廟", "pos": [-456, 392], "kind": "major", "source": lbl_src_1907},
        {"id": "lbl06_gyeongmogung", "name": "영희전·경모궁(永禧殿·景慕宮)", "name_ko": "영희전·경모궁", "name_print": "永禧殿·景慕宮", "pos": [44, -268], "kind": "major", "source": lbl_src_1907},
        {"id": "lbl06_janggyeonggyo", "name": "장경교(長慶橋)", "name_ko": "장경교", "name_print": "長慶橋", "pos": [326, -82], "kind": "minor", "source": lbl_src_1907},
        {"id": "lbl06_singyo", "name": "신교(新橋)", "name_ko": "신교", "name_print": "新橋", "pos": [332, 304], "kind": "minor", "source": lbl_src_1907},
        {"id": "lbl06_yeonhwa", "name": "연화방(蓮花坊)", "name_ko": "연화방", "name_print": "蓮花坊", "pos": [204, 344], "kind": "major", "source": lbl_src_1907},
        {"id": "lbl06_geondeok", "name": "건덕방(建德坊)", "name_ko": "건덕방", "name_print": "建德坊", "pos": [152, 16], "kind": "major", "source": lbl_src_1907},
        {"id": "lbl06_sungsin", "name": "숭신방(崇信坊)", "name_ko": "숭신방", "name_print": "崇信坊", "pos": [454, -366], "kind": "major", "source": lbl_src_1907},
        {"id": "lbl06_ihwajeong", "name": "이화정동(梨花亭洞)", "name_ko": "이화정동", "name_print": "梨花亭洞", "pos": [526, 354], "kind": "minor", "source": lbl_src_1907},
    ]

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
    roads_payload = {
        "era": 0,
        "mapLayer": "1906_madeungsan",
        "roads": roads_06,
        "streams": streams_06,
        "trams": [],
        "labels": labels_06,
    }
    return legend_payload, roads_payload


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
    r06_path = os.path.join(ROOT, "scripts/early_roads/roads_1906.json")
    with open(r06_path, "w", encoding="utf-8") as f:
        json.dump(roads_payload, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # Preserve all existing Era1..1968 and modern keys in vectors.json while updating Era0 keys only
    vec_path = os.path.join(ROOT, "viewer/data/vectors.json")
    with open(vec_path, encoding="utf-8") as f:
        old_v = json.load(f)
    old_v["roadsEra0"] = roads_payload["roads"]
    old_v["streamsEra0"] = roads_payload["streams"]
    old_v["tramsEra0"] = []
    old_v["roadLabelsEra0"] = roads_payload["labels"]
    with open(vec_path, "w", encoding="utf-8") as f:
        json.dump(old_v, f, ensure_ascii=False, separators=(",", ":"))

    print(
        f"Wrote madeungsan_1906_legend.json ({len(legend_payload['categories'])} categories, "
        f"{len(legend_payload['polygons'])} polygons, {len(legend_payload['symbols'])} symbols) & "
        f"roads_1906.json ({len(roads_payload['roads'])} roads, {len(roads_payload['streams'])} streams, "
        f"{len(roads_payload['labels'])} labels)"
    )


if __name__ == "__main__":
    main()
