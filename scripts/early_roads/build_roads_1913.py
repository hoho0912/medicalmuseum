#!/usr/bin/env python3
"""Build scripts/early_roads/roads_1913.json from the distortion-free 1913 1:600 cadastral 7-sheet mosaic.

Inside the 7-sheet cadastral footprint (E 199,500~200,250m, N 452,600~453,200m):
  - Only roads explicitly drawn as '道' parcels and the '川' parcel (Daehakcheon) are included.
  - No post-1913 alleys or arbitrary internal roads inside Yeongeon-dong 28 (hospital compound).
Outside the 7-sheet footprint:
  - Contemporary outer arterial roads from roads_1908.json are clipped cleanly at the 7-sheet boundary
    and connected continuously at the boundary crossings.
"""
import json
import math
import os
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC_1908 = os.path.join(HERE, "roads_1908.json")
OUT_JSON = os.path.join(HERE, "roads_1913.json")
MAP_1913 = os.path.join(ROOT, "viewer", "assets", "maps", "map_1913_cadastral.jpg")
VERIFY_DIR = os.path.join(ROOT, "out", "map_1906_madeungsan")
VERIFY_FULL = os.path.join(VERIFY_DIR, "verify_v1043_roads1913_1to1.jpg")
VERIFY_ZOOM_DIR = os.path.join(ROOT, "out", "map_verify", "cad1913_verify")

# Exact 7-sheet Bessel-1841 similarity bounds in viewer (x, z) meters:
# Top 6 sheets (14, 15, 09, 10, 03, 04): x in [-341.49, 407.60], z in [-288.21, 111.64]
# Bottom sheet (11):                     x in [-91.78, 157.92],  z in [111.64, 311.52]
B_TOP = (-341.5, 407.6, -288.2, 111.65)
B_BOT = (-91.8, 157.95, 111.65, 311.55)


def in_7sheets(x, z, pad=0.0):
    if (B_TOP[0] - pad) <= x <= (B_TOP[1] + pad) and (B_TOP[2] - pad) <= z <= (B_TOP[3] + pad):
        return True
    if (B_BOT[0] - pad) <= x <= (B_BOT[1] + pad) and (B_BOT[2] - pad) <= z <= (B_BOT[3] + pad):
        return True
    return False


def clip_polyline_outside_7sheets(pts):
    """Split a polyline into sub-polylines strictly outside the 7-sheet footprint."""
    if len(pts) < 2:
        return []
    # Subdivide long segments at 1m steps to find clean boundary crossings
    dense = [pts[0]]
    for i in range(len(pts) - 1):
        ax, az = pts[i]
        bx, bz = pts[i + 1]
        dist = math.hypot(bx - ax, bz - az)
        steps = max(1, int(math.ceil(dist / 1.0)))
        for s in range(1, steps + 1):
            t = s / steps
            dense.append([ax + (bx - ax) * t, az + (bz - az) * t])

    chunks = []
    cur = []
    for p in dense:
        if not in_7sheets(p[0], p[1], pad=0.2):
            cur.append(p)
        else:
            if len(cur) >= 2:
                chunks.append(cur)
            cur = []
    if len(cur) >= 2:
        chunks.append(cur)

    # Simplify each chunk back down (Douglas-Peucker tolerance 0.35m)
    def simplify(seq, tol=0.35):
        if len(seq) <= 2:
            return seq
        ax, az = seq[0]
        bx, bz = seq[-1]
        dx, dz = bx - ax, bz - az
        l2 = dx * dx + dz * dz
        max_d, idx = -1.0, 0
        for i in range(1, len(seq) - 1):
            px, pz = seq[i]
            if l2 < 1e-9:
                d = math.hypot(px - ax, pz - az)
            else:
                t = max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / l2))
                d = math.hypot(px - (ax + t * dx), pz - (az + t * dz))
            if d > max_d:
                max_d, idx = d, i
        if max_d > tol:
            left = simplify(seq[: idx + 1], tol)
            right = simplify(seq[idx:], tol)
            return left[:-1] + right
        return [seq[0], seq[-1]]

    out = []
    for ch in chunks:
        s = [[round(p[0], 2), round(p[1], 2)] for p in simplify(ch)]
        # Keep only segments with meaningful length >= 4m
        total_len = sum(math.hypot(s[i + 1][0] - s[i][0], s[i + 1][1] - s[i][1]) for i in range(len(s) - 1))
        if len(s) >= 2 and total_len >= 4.0:
            out.append(s)
    return out


def build_roads_1913():
    with open(SRC_1908, encoding="utf-8") as f:
        d08 = json.load(f)

    r08_by_id = {r["id"]: r for r in d08["roads"]}
    src_cad = "1913 연건동·원남동 지적원도 7도엽(1:600 무왜곡 유사변환) 道 필지 실측"
    src_ext = "1913 지적원도 7도엽 외곽 동시대 간선(roads_1908.json 외곽 구간 연결)"

    # 1. Changgyeonggung-ro continuous (outer N + exact 1913 sheet 14/15 outer left/right curb midpoint every 10m + smooth outer S)
    wm_pts = r08_by_id["r08_west_main"]["pts"]
    wm_north = [p for p in wm_pts if p[1] <= -300.0]
    wm_south = [p for p in wm_pts if p[1] >= 160.0]
    changgyeonggungro_pts = (
        wm_north
        + [
            [-227.4, -288.2],
            [-231.5, -280.0],
            [-234.5, -270.0],
            [-235.8, -260.0],
            [-236.5, -245.0],
            [-236.5, -235.0],
            [-236.0, -225.0],
            [-234.0, -215.0],
            [-232.0, -205.0],
            [-230.6, -195.0],
            [-229.35, -185.0],
            [-227.95, -175.0],
            [-226.67, -165.0],
            [-225.46, -155.0],
            [-224.25, -145.0],
            [-223.04, -135.0],
            [-221.76, -125.0],
            [-220.41, -115.0],
            [-219.1, -105.0],
            [-217.81, -95.0],
            [-216.25, -85.0],
            [-214.71, -75.0],
            [-213.29, -65.0],
            [-211.86, -55.0],
            [-210.31, -45.0],
            [-208.96, -35.0],
            [-207.44, -25.0],
            [-206.04, -15.0],
            [-204.51, -5.0],
            [-202.61, 5.0],
            [-200.71, 15.0],
            [-198.56, 25.0],
            [-196.16, 35.0],
            [-193.74, 45.0],
            [-191.41, 55.0],
            [-188.84, 65.0],
            [-186.26, 75.0],
            [-183.8, 85.0],
            [-181.44, 95.0],
            [-178.84, 105.0],
            [-177.2, 111.65],
            [-174.6, 122.0],
            [-170.0, 140.0],
        ]
        + wm_south
    )

    # 2. Daehakcheon west-bank road continuous (outer N + exact 1913 sheet 03/04 midpoint between parcel east edge and river west bank every 10m + smooth outer S)
    sw_pts = r08_by_id["r08_stream_w"]["pts"]
    sw_north = [p for p in sw_pts if p[1] <= -300.0]
    sw_south = [p for p in sw_pts if p[1] >= 128.0]
    daehakcheon_w_pts = (
        sw_north
        + [
            [274.5, -294.0],
            [265.8, -288.2],
            [266.8, -278.0],
            [267.5, -268.0],
            [268.3, -258.0],
            [269.4, -248.0],
            [270.4, -238.0],
            [269.8, -228.0],
            [269.5, -218.0],
            [268.2, -208.0],
            [268.0, -198.0],
            [270.8, -188.0],
            [272.2, -178.0],
            [273.8, -168.0],
            [274.8, -158.0],
            [275.4, -148.0],
            [275.6, -138.0],
            [275.0, -128.0],
            [274.2, -118.0],
            [273.5, -110.0],
            [271.4, -100.0],
            [269.5, -90.0],
            [267.7, -80.0],
            [266.2, -70.0],
            [265.0, -60.0],
            [265.8, -50.0],
            [267.8, -40.0],
            [271.2, -30.0],
            [274.2, -20.0],
            [275.5, -10.0],
            [277.0, 0.0],
            [278.3, 10.0],
            [279.5, 20.0],
            [279.6, 30.0],
            [279.4, 40.0],
            [278.0, 50.0],
            [277.2, 60.0],
            [276.6, 70.0],
            [275.0, 80.0],
            [275.2, 90.0],
            [276.2, 100.0],
            [275.8, 111.65],
            [280.5, 120.0],
        ]
        + sw_south
    )

    # 3. Yeonghuijeon east N-S road continuous with outer north r08_yh_east_n
    yh_n_pts = [p for p in r08_by_id["r08_yh_east_n"]["pts"] if p[1] <= -300.0]
    yh_east_ns_pts = yh_n_pts + [
        [155.2, -288.2],
        [156.2, -281.0],
        [162.2, -276.5],
        [162.8, -264.0],
        [163.0, -250.0],
        [163.0, -238.0],
        [163.0, -226.8],
    ]

    # 4. Wonnam-dong / Yeongeon-dong south SW-NE main diagonal road (densified curve + smooth south boundary exit)
    sw_diag_outer = [p for p in r08_by_id["r08_sw_diag"]["pts"] if p[1] >= 362.0]
    med_s_outer = [p for p in r08_by_id["r08_medschool_s"]["pts"] if p[0] >= 166.0]
    wonnam_yg_diag_pts = (
        sw_diag_outer
        + [
            [21.0, 348.0],
            [25.5, 333.0],
            [28.5, 321.0],
            [31.5, 311.5],
            [34.2, 303.5],
            [36.8, 295.5],
            [39.8, 287.5],
            [43.2, 281.8],
            [47.5, 277.8],
            [53.5, 275.5],
            [60.5, 274.2],
            [67.5, 273.5],
            [74.5, 273.5],
            [81.5, 274.0],
            [88.5, 274.2],
            [95.5, 272.2],
            [101.8, 268.8],
            [107.8, 263.0],
            [113.5, 256.8],
            [118.2, 251.5],
            [122.5, 247.8],
            [128.5, 244.8],
            [135.2, 242.8],
            [141.0, 243.8],
            [146.5, 245.5],
            [152.2, 247.8],
            [157.95, 250.2],
        ]
        + med_s_outer
    )

    roads = [
        # --- Primary & Secondary arteries inside 7 sheets (with outer continuations) ---
        {
            "id": "r13_changgyeonggungro",
            "name": "창경궁로",
            "kind": "primary",
            "width": 13.0,
            "source": src_cad,
            "pts": changgyeonggungro_pts,
        },
        {
            "id": "r13_daehakcheon_w",
            "name": "대학천 서안 도로",
            "kind": "secondary",
            "width": 7.5,
            "source": src_cad,
            "pts": daehakcheon_w_pts,
        },
        {
            "id": "r13_yh_se_avenue",
            "name": "영희전 동남 진입 도로",
            "kind": "secondary",
            "width": 14.0,
            "source": src_cad,
            "pts": [
                [163.0, -226.8],
                [172.0, -225.3],
                [180.0, -224.0],
                [195.0, -221.6],
                [210.0, -219.25],
                [225.0, -217.0],
                [240.0, -214.5],
                [252.0, -212.5],
                [269.8, -209.6],
            ],
        },
        {
            "id": "r13_yh_east_ns",
            "name": "영희전 동변 도로",
            "kind": "residential",
            "width": 4.0,
            "source": src_cad,
            "pts": yh_east_ns_pts,
        },
        {
            "id": "r13_yh_n_lane",
            "name": "연건동 북단 소로",
            "kind": "path",
            "width": 2.4,
            "source": src_cad,
            "pts": [[236.0, -261.2], [248.0, -261.4], [258.0, -261.5], [268.0, -261.5]],
        },
        {
            "id": "r13_daehakcheon_bridge",
            "name": "대학천 교량",
            "kind": "residential",
            "width": 4.0,
            "source": src_cad,
            "pts": [[273.5, -110.0], [285.0, -110.0], [297.0, -110.0]],
        },
        {
            "id": "r13_daehakcheon_e_spur",
            "name": "대학천 동안 소로",
            "kind": "path",
            "width": 2.6,
            "source": src_cad,
            "pts": [[288.5, -253.8], [297.5, -251.8]],
        },
        # --- Yeongeon-dong NE & SE village internal alleys (Sheets 03, 04, 10) ---
        {
            "id": "r13_yg_north_rim",
            "name": "연건동 동북단 골목",
            "kind": "residential",
            "width": 2.6,
            "source": src_cad,
            "pts": [[275.6, -138.0], [264.0, -136.0], [250.0, -133.2], [238.0, -130.0], [225.0, -124.5]],
        },
        {
            "id": "r13_yg_nw_rim",
            "name": "연건동 북서 경계 골목",
            "kind": "residential",
            "width": 2.8,
            "source": src_cad,
            "pts": [
                [176.0, -82.0],
                [169.5, -76.5],
                [163.5, -77.2],
                [157.8, -68.2],
                [152.8, -61.0],
                [148.8, -53.5],
                [141.5, -45.0],
                [133.0, -35.5],
                [127.5, -29.5],
            ],
        },
        {
            "id": "r13_yg_upper_diag",
            "name": "연건동 북측 대각선 골목",
            "kind": "residential",
            "width": 3.2,
            "source": src_cad,
            "pts": [
                [176.0, -82.0],
                [186.5, -73.5],
                [198.5, -67.5],
                [210.0, -61.0],
                [221.5, -55.0],
                [231.0, -54.0],
                [242.0, -50.8],
                [252.0, -47.0],
                [256.5, -45.0],
                [266.8, -44.5],
            ],
        },
        {
            "id": "r13_yg_n_spur_47",
            "name": "연건동 47번지 동측 소로",
            "kind": "path",
            "width": 2.4,
            "source": src_cad,
            "pts": [
                [221.5, -55.0],
                [224.2, -62.5],
                [226.0, -71.0],
                [227.3, -80.0],
                [228.5, -88.2],
                [221.5, -90.5],
            ],
        },
        {
            "id": "r13_yg_mid_ew_upper",
            "name": "연건동 중앙 상단 동서 골목",
            "kind": "residential",
            "width": 2.6,
            "source": src_cad,
            "pts": [
                [191.5, -42.0],
                [198.0, -39.5],
                [206.0, -35.8],
                [214.0, -31.8],
                [224.0, -27.2],
                [236.5, -26.8],
                [250.0, -25.5],
            ],
        },
        {
            "id": "r13_yg_mid_ns_64",
            "name": "연건동 64번지 남북 연결 소로",
            "kind": "path",
            "width": 2.4,
            "source": src_cad,
            "pts": [[231.5, -54.0], [229.2, -42.5], [225.5, -27.2]],
        },
        {
            "id": "r13_yg_spur_101",
            "name": "연건동 101번지 소로",
            "kind": "path",
            "width": 2.0,
            "source": src_cad,
            "pts": [[200.0, -38.5], [196.5, -31.0], [193.5, -22.0], [189.0, -14.0], [182.0, -8.5]],
        },
        {
            "id": "r13_yg_main_spine",
            "name": "연건동 남북 주 골목",
            "kind": "residential",
            "width": 3.5,
            "source": src_cad,
            "pts": [
                [256.5, -45.0],
                [252.5, -36.0],
                [250.0, -25.5],
                [248.2, -14.0],
                [248.2, -4.0],
                [248.2, 6.0],
                [248.2, 18.0],
                [248.5, 32.0],
                [248.6, 50.0],
                [249.5, 71.0],
                [250.8, 86.0],
                [251.8, 102.0],
                [251.8, 111.65],
            ],
        },
        {
            "id": "r13_yg_west_curve",
            "name": "연건동 서측 곡선 골목",
            "kind": "residential",
            "width": 3.0,
            "source": src_cad,
            "pts": [
                [127.5, -29.5],
                [135.2, -25.0],
                [143.5, -21.5],
                [151.5, -19.2],
                [158.0, -16.2],
                [164.5, -11.5],
                [172.0, -8.8],
                [179.5, -8.5],
                [186.5, -6.0],
                [192.5, -1.8],
                [197.5, 4.0],
                [202.0, 11.2],
                [206.8, 18.2],
                [213.0, 22.0],
                [224.0, 23.2],
                [235.5, 25.0],
                [242.5, 25.8],
                [248.2, 25.8],
            ],
        },
        {
            "id": "r13_yg_east_link_20",
            "name": "연건동 중앙 동측 연결 골목",
            "kind": "residential",
            "width": 2.8,
            "source": src_cad,
            "pts": [[248.2, 25.0], [256.5, 22.0], [266.0, 19.5], [279.5, 19.5]],
        },
        {
            "id": "r13_yg_sw_spur_122",
            "name": "연건동 122번지 남서 골목",
            "kind": "path",
            "width": 2.6,
            "source": src_cad,
            "pts": [[213.0, 22.0], [206.0, 25.5], [198.0, 30.8], [189.5, 35.8]],
        },
        {
            "id": "r13_yg_south_ew_70",
            "name": "연건동 남부 동서 골목",
            "kind": "residential",
            "width": 2.5,
            "source": src_cad,
            "pts": [
                [198.0, 75.0],
                [216.0, 74.2],
                [228.0, 72.8],
                [240.0, 72.0],
                [249.5, 71.0],
                [264.0, 69.5],
                [276.6, 69.5],
            ],
        },
        {
            "id": "r13_yg_se_100",
            "name": "연건동 동남단 골목",
            "kind": "residential",
            "width": 2.6,
            "source": src_cad,
            "pts": [[230.0, 111.65], [241.0, 108.0], [251.8, 102.0], [262.0, 100.2], [275.5, 99.8]],
        },
        # --- South Yeongeon-dong 274~319 & Wonnam-dong north (Sheets 10, 11) ---
        {
            "id": "r13_yg_s_west_rim",
            "name": "연건동 274~319번지 서변 소로",
            "kind": "residential",
            "width": 3.2,
            "source": src_cad,
            "pts": [
                [25.0, 58.0],
                [20.5, 67.0],
                [17.2, 80.0],
                [15.2, 94.0],
                [14.2, 105.0],
                [15.0, 111.5],
                [21.0, 128.0],
                [27.0, 144.0],
                [34.5, 161.0],
                [41.2, 176.0],
                [47.2, 189.0],
                [56.0, 200.5],
                [66.5, 210.5],
                [77.5, 220.5],
                [88.5, 228.0],
                [100.5, 237.5],
                [112.5, 247.5],
                [122.0, 256.5],
                [130.0, 267.5],
                [144.0, 270.0],
                [157.95, 272.0],
            ],
        },
        {
            "id": "r13_yg_s_branch_320",
            "name": "연건동 320번지 북측 소로",
            "kind": "path",
            "width": 2.2,
            "source": src_cad,
            "pts": [[14.6, 108.0], [26.0, 102.5], [37.5, 98.5], [38.2, 94.2], [30.2, 88.2], [27.0, 83.0]],
        },
        {
            "id": "r13_yg_s_branch_314",
            "name": "연건동 314번지 동서 골목",
            "kind": "residential",
            "width": 2.8,
            "source": src_cad,
            "pts": [
                [31.5, 155.8],
                [44.0, 154.0],
                [55.0, 154.5],
                [68.0, 158.0],
                [80.0, 165.5],
                [92.0, 170.0],
                [102.0, 174.0],
                [103.5, 187.5],
                [120.0, 191.0],
                [139.0, 194.0],
                [157.95, 199.0],
            ],
        },
        {
            "id": "r13_yg_s_diag_102",
            "name": "연건동 293번지 남북 연결 골목",
            "kind": "residential",
            "width": 2.6,
            "source": src_cad,
            "pts": [[103.5, 187.5], [98.5, 200.5], [93.2, 214.5], [88.5, 228.0]],
        },
        {
            "id": "r13_yg_s_spur_113",
            "name": "연건동 293번지 서측 소로",
            "kind": "path",
            "width": 2.0,
            "source": src_cad,
            "pts": [[103.5, 187.5], [92.5, 192.0], [82.0, 190.5]],
        },
        {
            "id": "r13_yg_se_ns_140",
            "name": "연건동 동남 남북 골목",
            "kind": "residential",
            "width": 2.6,
            "source": src_cad,
            "pts": [[139.5, 194.5], [139.5, 210.0], [139.0, 226.0], [137.0, 242.8]],
        },
        {
            "id": "r13_yg_se_ew_235",
            "name": "연건동 동남 235번지 골목",
            "kind": "path",
            "width": 2.4,
            "source": src_cad,
            "pts": [[137.5, 237.5], [148.0, 237.5], [157.95, 238.5]],
        },
        {
            "id": "r13_wonnam_yg_diag",
            "name": "원남동~연건동 남동 큰길",
            "kind": "secondary",
            "width": 5.0,
            "source": src_cad,
            "pts": wonnam_yg_diag_pts,
        },
        {
            "id": "r13_yg_s_inner_loop",
            "name": "연건동 남부 내부 소로",
            "kind": "path",
            "width": 2.2,
            "source": src_cad,
            "pts": [
                [88.5, 228.0],
                [80.8, 235.2],
                [74.2, 243.2],
                [68.5, 253.2],
                [75.5, 263.5],
                [85.5, 269.5],
                [94.0, 272.5],
            ],
        },
        # --- Wonnam-dong north (Sheet 11 west) ---
        {
            "id": "r13_wonnam_sw_diag",
            "name": "원남동 북단 대각선 골목",
            "kind": "residential",
            "width": 3.5,
            "source": src_cad,
            "pts": [
                [-134.0, 284.0],
                [-114.0, 293.5],
                [-91.8, 303.0],
                [-80.0, 297.0],
                [-68.0, 290.0],
                [-58.0, 281.0],
                [-49.5, 276.5],
                [-38.5, 272.8],
            ],
        },
        {
            "id": "r13_wonnam_ns",
            "name": "원남동 중앙 남북 골목",
            "kind": "residential",
            "width": 2.8,
            "source": src_cad,
            "pts": [
                [-48.5, 214.0],
                [-47.0, 224.0],
                [-45.5, 234.0],
                [-43.2, 242.5],
                [-41.5, 251.0],
                [-39.8, 260.0],
                [-38.5, 272.8],
            ],
        },
        {
            "id": "r13_wonnam_mid_ew_w",
            "name": "원남동 북단 서측 동서 골목",
            "kind": "residential",
            "width": 2.8,
            "source": src_cad,
            "pts": [
                [-140.0, 252.0],
                [-118.0, 251.0],
                [-91.8, 250.0],
                [-78.0, 249.0],
                [-64.0, 247.0],
                [-52.0, 244.5],
                [-43.2, 242.5],
            ],
        },
        {
            "id": "r13_wonnam_mid_ew_e",
            "name": "원남동 북단 동측 동서 골목",
            "kind": "residential",
            "width": 2.5,
            "source": src_cad,
            "pts": [[-41.5, 251.0], [-33.0, 249.5], [-23.5, 247.0], [-18.2, 244.5], [-15.5, 237.5]],
        },
        {
            "id": "r13_wonnam_n_spur",
            "name": "원남동 북측 소로",
            "kind": "path",
            "width": 2.0,
            "source": src_cad,
            "pts": [[-49.0, 219.5], [-58.5, 219.0], [-67.0, 216.5]],
        },
        {
            "id": "r13_wonnam_s_diag",
            "name": "원남동 남서 연결 소로",
            "kind": "residential",
            "width": 2.6,
            "source": src_cad,
            "pts": [[-95.0, 336.0], [-86.0, 324.0], [-76.0, 311.5], [-65.0, 306.5]],
        },
    ]

    # Append outer arterial/village roads from roads_1908.json strictly OUTSIDE the 7-sheet boundary
    skip_ids = {
        "r08_west_main",
        "r08_stream_w",
        "r08_yh_east_n",
        "r08_yh_east_branch",
        "r08_pibyeongsa_ew",
        "r08_hosp_main_approach",
        "r08_hosp_porch",
        "r08_395_west_branch",
        "r08_395_east_road",
        "r08_yeongeon_s_ew",
        "r08_yeongeon_s_link",
        "r08_sw_diag",
        "r08_medschool_s",
        "r08_wonnam_loop",
        "r08_wonnam_e_spur",
        "r08_yg_ne_alley",
        "r08_yg_mid_ew",
        "r08_yg_mid_ne",
        "r08_yg_e_ns",
    }
    for r in d08["roads"]:
        rid = r["id"]
        if rid in skip_ids:
            continue
        chunks = clip_polyline_outside_7sheets(r["pts"])
        for ci, ch in enumerate(chunks):
            new_id = rid.replace("r08_", "r13_ext_") + (f"_{ci}" if len(chunks) > 1 else "")
            roads.append({
                "id": new_id,
                "name": r.get("name", ""),
                "kind": r["kind"],
                "width": r["width"],
                "source": src_ext,
                "pts": ch,
            })

    # Stream: Daehakcheon (川) exact 1913 centerline inside 7 sheets + outer 1908 continuation
    s08_pts = d08["streams"][0]["pts"]
    s08_north = [p for p in s08_pts if p[1] <= -320.0]
    s08_south = [p for p in s08_pts if p[1] >= 128.0]
    daehakcheon_stream_pts = (
        s08_north
        + [
            [287.0, -304.0],
            [278.5, -288.2],
            [281.0, -260.0],
            [283.0, -240.0],
            [284.0, -220.0],
            [285.0, -200.0],
            [286.2, -180.0],
            [287.5, -160.0],
            [289.0, -140.0],
            [290.2, -110.0],
            [289.5, -101.0],
            [282.5, -88.0],
            [278.0, -75.0],
            [278.5, -60.0],
            [282.5, -40.0],
            [286.5, -20.0],
            [289.5, 0.0],
            [291.2, 20.0],
            [291.5, 40.0],
            [291.0, 60.0],
            [290.0, 80.0],
            [288.5, 100.0],
            [287.8, 111.65],
            [293.0, 120.0],
        ]
        + s08_south
    )
    streams = [
        {
            "id": "s13_daehakcheon",
            "name": "대학천",
            "width": 6.5,
            "source": "1913 지적원도 03·04호 川 필지 중심선 실측 + 외곽 연결",
            "pts": daehakcheon_stream_pts,
        }
    ]

    # Labels from 1913 cadastral index and 7 sheets (non-overlapping positions)
    labels = [
        {
            "id": "lbl13_yeongeon",
            "name": "연건동",
            "name_ko": "연건동",
            "name_print": "蓮建洞",
            "pos": [205.0, 22.0],
            "kind": "major",
            "source": "1913 연건동 지적원도 03·04·09·10·14·15호 인쇄 표기",
        },
        {
            "id": "lbl13_wonnam",
            "name": "원남동",
            "name_ko": "원남동",
            "name_print": "苑南洞",
            "pos": [-30.0, 260.0],
            "kind": "major",
            "source": "1913 연건동 지적원도 11호 남서 인쇄 표기",
        },
        {
            "id": "lbl13_sungsa",
            "name": "숭사동",
            "name_ko": "숭사동",
            "name_print": "崇四洞",
            "pos": [110.0, -355.0],
            "kind": "major",
            "source": "1913 지적원도 일람도 연건동 북접 구역",
        },
        {
            "id": "lbl13_dongsung",
            "name": "동숭동",
            "name_ko": "동숭동",
            "name_print": "東崇洞",
            "pos": [336.0, -165.0],
            "kind": "major",
            "source": "1913 연건동 지적원도 03·04호 동변 인쇄 표기",
        },
        {
            "id": "lbl13_ihwa",
            "name": "이화동",
            "name_ko": "이화동",
            "name_print": "梨花洞",
            "pos": [375.0, 230.0],
            "kind": "major",
            "source": "1913 지적원도 일람도 연건동 동남 구역",
        },
        {
            "id": "lbl13_waryong",
            "name": "와룡동",
            "name_ko": "와룡동",
            "name_print": "臥龍洞",
            "pos": [-262.0, -10.0],
            "kind": "major",
            "source": "1913 연건동 지적원도 14·15호 서변(中部 臥龍洞) 인쇄 표기",
        },
        {
            "id": "lbl13_changgyeongwon",
            "name": "창경원",
            "name_ko": "창경원",
            "name_print": "昌慶苑",
            "pos": [-368.0, -185.0],
            "kind": "major",
            "source": "1913 일람도·당대 창경궁 서측 원지 표기",
        },
        {
            "id": "lbl13_gov_hosp",
            "name": "총독부의원",
            "name_ko": "총독부의원",
            "name_print": "總督府醫院 · 연건동 28번지",
            "pos": [-70.0, -85.0],
            "kind": "major",
            "note": "1913 지적원도 연건동 28번지(垈 醫院)",
            "source": "1913 연건동 지적원도 09·10·14·15호 28번지(醫院) 인쇄 표기",
        },
        {
            "id": "lbl13_daehakcheon",
            "name": "대학천",
            "name_ko": "대학천",
            "name_print": "大學川",
            "pos": [288.0, -68.0],
            "kind": "minor",
            "source": "1913 연건동 지적원도 03·04호 川 필지",
        },
    ]

    doc = {
        "era": 2,
        "mapLayer": "1913_cadastral",
        "source": "1913 연건동·원남동 지적원도 7도엽(1:600 베셀-1841 무왜곡 유사변환) 道·川 필지 실측 + 외곽 동시대 간선",
        "roads": roads,
        "streams": streams,
        "trams": [],
        "labels": labels,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"Wrote {OUT_JSON}: roads={len(roads)}, streams={len(streams)}, trams=0, labels={len(labels)}")
    return doc


def _sample_dark(dark, px, py):
    H, W = dark.shape
    if px < 0 or py < 0 or px >= W - 1 or py >= H - 1:
        return 0.0
    x0, y0 = int(px), int(py)
    fx, fy = px - x0, py - y0
    return (
        (dark[y0, x0] * (1.0 - fx) + dark[y0, x0 + 1] * fx) * (1.0 - fy)
        + (dark[y0 + 1, x0] * (1.0 - fx) + dark[y0 + 1, x0 + 1] * fx) * fy
    )


def _road_wall_params(rid, w_decl):
    if rid == "r13_changgyeonggungro":
        return 11.5, 21.0, 16.5, 4.5, 105.0
    if rid == "r13_daehakcheon_w":
        return 9.5, 20.5, 14.0, 3.0, 100.0
    if rid == "r13_yh_se_avenue":
        return 18.0, 26.5, 22.0, 7.0, 100.0
    if rid == "r13_wonnam_yg_diag":
        return 3.2, 7.2, 5.0, 1.0, 130.0
    if rid in ("r13_yh_east_ns", "r13_daehakcheon_bridge"):
        return 2.5, 7.0, 4.2, 0.7, 105.0
    if rid == "r13_daehakcheon_e_spur":
        return 1.3, 6.0, 2.8, 0.35, 75.0
    if rid in ("r13_yg_s_branch_320", "r13_wonnam_s_diag"):
        return 1.3, 6.0, w_decl, 0.4, 95.0
    return 1.3, max(5.5, w_decl + 2.2), w_decl, 0.45, 115.0


def _detect_corridor_center(dark, W, H, x, z, ux, uz, w_lo, w_hi, w_target, min_s, d_thresh, half_span=2.4):
    nx, nz = -uz, ux
    # Raise darkness threshold slightly on dense millimeter graph-paper sheets (09/10/11: x < 158)
    eff_thresh = max(d_thresh, 130.0) if (x < 156.0 and w_target <= 6.0 and d_thresh > 100.0) else d_thresh
    max_s = min(15.5, max(5.5, w_hi * 0.72))
    offs = np.arange(-max_s, max_s + 1e-6, 0.25)
    dts = np.linspace(-half_span, half_span, 11)
    X_MIN, Z_MIN, W_M, D_M = -480.0, -440.0, 1600.0, 880.0
    sx_k, sz_k = W / W_M, H / D_M
    pers = np.zeros(len(offs), dtype=np.float32)
    md = np.zeros(len(offs), dtype=np.float32)
    for k, s in enumerate(offs):
        hits = 0
        ds = 0.0
        for dt in dts:
            bx = x + ux * dt + nx * s
            bz = z + uz * dt + nz * s
            v0 = _sample_dark(dark, (bx - X_MIN) * sx_k, (bz - Z_MIN) * sz_k)
            v1 = _sample_dark(dark, (bx - nx * 0.25 - X_MIN) * sx_k, (bz - nz * 0.25 - Z_MIN) * sz_k)
            v2 = _sample_dark(dark, (bx + nx * 0.25 - X_MIN) * sx_k, (bz + nz * 0.25 - Z_MIN) * sz_k)
            v = max(v0, v1, v2)
            if v >= eff_thresh:
                hits += 1
            ds += v
        pers[k] = hits / len(dts)
        md[k] = ds / len(dts)
    walls = []
    in_run = False
    bk = 0
    for k in range(len(offs)):
        if pers[k] >= 0.54:
            if not in_run:
                in_run = True
                bk = k
            elif (pers[k], md[k]) > (pers[bk], md[bk]):
                bk = k
        else:
            if in_run:
                walls.append((float(offs[bk]), float(pers[bk]), float(md[bk])))
                in_run = False
    if in_run:
        walls.append((float(offs[bk]), float(pers[bk]), float(md[bk])))
    best = None
    for a in range(len(walls)):
        for b in range(a + 1, len(walls)):
            l, pl, _ = walls[a]
            r, pr, _ = walls[b]
            if not (l <= -min_s and r >= min_s):
                continue
            w = r - l
            if not (w_lo <= w <= w_hi):
                continue
            mid = (l + r) / 2.0
            if abs(mid) > 3.5:
                continue
            if w_target <= 6.0:
                in_idx = [k for k in range(len(offs)) if l + 0.6 <= offs[k] <= r - 0.6]
                if in_idx and float(np.max(pers[in_idx])) >= 0.72:
                    continue
            score = abs(mid) + 0.18 * abs(w - w_target)
            if best is None or score < best[0]:
                best = (score, l, r, w, mid)
    return best


def refine_and_audit_corridors(doc):
    im = Image.open(MAP_1913).convert("RGB")
    W, H = im.size
    dark = (255.0 - np.asarray(im).min(axis=2)).astype(np.float32)

    # 1) Gentle bounded continuous-wall snapping on interior vertices of all r13_* cadastral roads
    fixed_ids = {"r13_yh_se_avenue", "r13_daehakcheon_bridge", "r13_daehakcheon_e_spur"}
    for r in doc["roads"]:
        rid = r["id"]
        if rid.startswith("r13_ext_") or rid in fixed_ids:
            continue
        w_lo, w_hi, w_t, min_s, d_th = _road_wall_params(rid, r["width"])
        pts = [list(p) for p in r["pts"]]
        n = len(pts)
        # 2 gentle passes on strictly interior points inside 7 sheets (preserve boundary/junction endpoints)
        max_total = 1.6 if r["width"] >= 7.0 else 2.2
        orig = [list(p) for p in pts]
        for _ in range(2):
            new_pts = [list(p) for p in pts]
            for i in range(1, n - 1):
                x, z = pts[i]
                if not in_7sheets(x, z, pad=-2.0):
                    continue
                tx = pts[i + 1][0] - pts[i - 1][0]
                tz = pts[i + 1][1] - pts[i - 1][1]
                L = math.hypot(tx, tz)
                if L < 1.5:
                    continue
                ux, uz = tx / L, tz / L
                nx, nz = -uz, ux
                res = _detect_corridor_center(dark, W, H, x, z, ux, uz, w_lo, w_hi, w_t, min_s, d_th, half_span=min(2.4, L * 0.25))
                if res is not None:
                    mid = res[4]
                    if 0.2 <= abs(mid) <= 2.4:
                        cx = x + nx * mid * 0.85
                        cz = z + nz * mid * 0.85
                        if math.hypot(cx - orig[i][0], cz - orig[i][1]) <= max_total:
                            new_pts[i] = [round(cx, 2), round(cz, 2)]
            pts = new_pts
        r["pts"] = pts

    # Re-write refined roads_1913.json
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")

    # 2) Continuous-wall persistence 5m audit across all 35 interior r13_* roads
    all_offs = []
    over_rows = []
    unmatched = []
    per_summary = []
    for r in doc["roads"]:
        rid = r["id"]
        if rid.startswith("r13_ext_"):
            continue
        w_lo, w_hi, w_t, min_s, d_th = _road_wall_params(rid, r["width"])
        pts = r["pts"]
        r_offs = []
        for i in range(len(pts) - 1):
            ax, az = pts[i]
            bx, bz = pts[i + 1]
            L = math.hypot(bx - ax, bz - az)
            if L < 1.0:
                continue
            ux, uz = (bx - ax) / L, (bz - az) / L
            steps = max(1, int(round(L / 5.0)))
            for k in range(steps):
                t = (k + 0.5) / steps
                x, z = ax + (bx - ax) * t, az + (bz - az) * t
                if not in_7sheets(x, z):
                    continue
                res = _detect_corridor_center(dark, W, H, x, z, ux, uz, w_lo, w_hi, w_t, min_s, d_th, half_span=min(2.4, L * 0.35))
                if res is not None:
                    ao = round(abs(res[4]), 2)
                    r_offs.append(ao)
                    all_offs.append(ao)
                    if ao > 1.5:
                        over_rows.append((rid, round(x, 1), round(z, 1), ao, round(res[3], 2)))
        if not r_offs:
            unmatched.append(rid)
        else:
            per_summary.append((rid, len(r_offs), round(float(np.median(r_offs)), 2), round(float(max(r_offs)), 2), sum(1 for v in r_offs if v > 1.5)))
    print(f"=== Continuous-wall 5m audit: {len(per_summary)}/35 roads matched, {len(all_offs)} samples, med={np.median(all_offs):.2f}m, max={max(all_offs):.2f}m, >1.5m={len(over_rows)}, unmatched={unmatched} ===")
    for row in per_summary:
        if row[4] > 0 or row[0] in ("r13_changgyeonggungro", "r13_daehakcheon_w", "r13_yh_se_avenue", "r13_wonnam_yg_diag", "r13_yg_mid_ew_upper", "r13_yg_n_spur_47", "r13_yg_west_curve"):
            print(f"  {row[0]:24s} n={row[1]:3d} med={row[2]:.2f}m max={row[3]:.2f}m over1.5={row[4]}")
    for ov in over_rows[:15]:
        print("  OVER:", ov)
    return doc


def render_verification(doc):
    os.makedirs(VERIFY_DIR, exist_ok=True)
    os.makedirs(VERIFY_ZOOM_DIR, exist_ok=True)
    im = Image.open(MAP_1913).convert("RGBA")
    W, H = im.size
    X_MIN, Z_MIN = -480.0, -440.0
    W_M, D_M = 1600.0, 880.0

    def xz_to_px(x, z):
        return (x - X_MIN) / W_M * W, (z - Z_MIN) / D_M * H

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)

    # Draw 7-sheet boundary box in subtle purple dashed outline
    b_poly = [
        (-341.5, -288.2), (407.6, -288.2), (407.6, 111.65),
        (157.95, 111.65), (157.95, 311.55), (-91.8, 311.55),
        (-91.8, 111.65), (-341.5, 111.65), (-341.5, -288.2),
    ]
    dr.line([xz_to_px(x, z) for x, z in b_poly], fill=(130, 40, 180, 180), width=4)

    # Draw streams in bright blue
    for s in doc["streams"]:
        pxs = [xz_to_px(x, z) for x, z in s["pts"]]
        dr.line(pxs, fill=(0, 140, 255, 175), width=max(4, int(s["width"] * 1.4)))
        dr.line(pxs, fill=(0, 60, 220, 255), width=2)

    # Draw roads: 1913 cadastral in vivid red (width band + crisp centerline), outer in orange
    for r in doc["roads"]:
        pxs = [xz_to_px(x, z) for x, z in r["pts"]]
        is_ext = r["id"].startswith("r13_ext_")
        band_col = (230, 130, 0, 120) if is_ext else (235, 35, 35, 110)
        line_col = (200, 90, 0, 235) if is_ext else (210, 0, 0, 245)
        w_px = max(4, int(round(r["width"] * (W / W_M) * 0.65)))
        dr.line(pxs, fill=band_col, width=w_px)
        dr.line(pxs, fill=line_col, width=2)

    comp = Image.alpha_composite(im, ov).convert("RGB")
    # Crop 7-sheet + slight margin for full 1:1 verify image (x=-360..430, z=-310..330)
    x0, y0 = map(int, xz_to_px(-360, -310))
    x1, y1 = map(int, xz_to_px(430, 330))
    comp.crop((x0, y0, x1, y1)).save(VERIFY_FULL, quality=92)
    print(f"Saved full 1:1 verification: {VERIFY_FULL} ({x1-x0}x{y1-y0})")

    # Save 4 zoomed verification crops
    zooms = [
        ("v1_yh_north", 130, -290, 305, -100),
        ("v2_yeongeon_village", 115, -145, 300, 115),
        ("v3_south_yg", 0, 50, 165, 315),
        ("v4_wonnam_w", -95, 200, 10, 315),
    ]
    for nm, zx0, zz0, zx1, zz1 in zooms:
        px0, py0 = map(int, xz_to_px(zx0, zz0))
        px1, py1 = map(int, xz_to_px(zx1, zz1))
        comp.crop((px0, py0, px1, py1)).save(os.path.join(VERIFY_ZOOM_DIR, f"{nm}.jpg"), quality=92)
    # Save 6 exact 1:1 spot-check tiles (matching Grok tile2 audit centers)
    spot_tiles = [
        ("spot_yh_se_avenue", 210, -219, 40),
        ("spot_cg_south", -177, 112, 40),
        ("spot_wonnam_diag", 52, 278, 40),
        ("spot_mid_ew_upper", 212, -34, 38),
        ("spot_n_spur_47", 224, -74, 38),
        ("spot_west_curve", 182, -6, 40),
    ]
    for nm, cx, cz, hm in spot_tiles:
        px0, py0 = map(int, xz_to_px(cx - hm, cz - hm))
        px1, py1 = map(int, xz_to_px(cx + hm, cz + hm))
        comp.crop((px0, py0, px1, py1)).save(os.path.join(VERIFY_ZOOM_DIR, f"{nm}.jpg"), quality=95)
    print(f"Saved 4 zoomed verification crops + 6 spot tiles in {VERIFY_ZOOM_DIR}")


if __name__ == "__main__":
    doc = build_roads_1913()
    doc = refine_and_audit_corridors(doc)
    render_verification(doc)
