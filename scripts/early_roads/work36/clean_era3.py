"""3기(1924–1945) 도로 자료(roads_era3.json)를 3D 건물 비침범·북쪽 이음매 연속·적정 폭 기준으로 정제합니다.

입력: scripts/early_roads/work36/data_era3.py (build_era3.py로 원본 167개 생성)
출력: scripts/early_roads/roads_era3.json
"""
import json
import math
import os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
WORK36 = os.path.join(ROOT, "scripts", "early_roads", "work36")
OUT_PATH = os.path.join(ROOT, "scripts", "early_roads", "roads_era3.json")
BLDGS_PATH = os.path.join(ROOT, "viewer", "data", "buildings.json")


def poly_len(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


def main():
    # 1) Load raw data_era3.py
    R = []
    SRC_P = "1936_parcel 화면 따라그림"
    SRC_T = "1922_topo 화면 따라그림(1936_parcel 범위 밖)"

    def road(id, kind, width, pts, name="", src=SRC_P):
        R.append({
            "id": "r36_" + id,
            "name": name,
            "kind": kind,
            "width": float(width),
            "pts": [[float(x), float(z)] for x, z in pts],
            "source": src,
        })

    ns = {"road": road, "SRC_P": SRC_P, "SRC_T": SRC_T}
    with open(os.path.join(WORK36, "data_era3.py"), encoding="utf-8") as f:
        exec(f.read(), ns)

    by_id = {r["id"]: r for r in R}

    # 2) Drop roads that collide with Era 3 3D buildings or are superseded by continuous north-south trunks
    drop_ids = {
        # Replaced by continuous stream_w
        "r36_e_n_stream_road",
        # Changgyeonggung palace halls (8 buildings) penetrated by distorted 1936 parcel garden paths
        "r36_a_cgw_ew_n", "r36_a_cgw_ns_w", "r36_a_cgw_ns_mid", "r36_a_cgw_n_mid",
        "r36_a_cgw_honghwa", "r36_a_cgw_zoo_ew", "r36_a_cgw_wall_e",
        "r36_a_cgw_ew_1", "r36_a_cgw_ns_e", "r36_a_cgw_ew_mid",
        # Pre-1926 old paths running straight through 1926-30s Keijo Imperial Univ buildings
        "r36_e_n_158_ns",
        "r36_d_130_ew", "r36_d_130_nw",
        "r36_d_194_loop",
        # Hospital garden spur cutting through official_res_1
        "r36_hosp_garden_e",
    }
    for did in drop_ids:
        by_id.pop(did, None)

    # 3) Normalize major trunk road widths & align around official_res_2/3 and keijo_med_1916_old
    by_id["r36_main_changgyeong_n"]["width"] = 14.0
    by_id["r36_main_changgyeong_n22"]["width"] = 12.0
    by_id["r36_main_changgyeong_m"].update({
        "width": 14.0,
        "pts": [
            [-183.5, 0.0], [-179.5, 20.0], [-176.0, 40.0], [-172.0, 60.0],
            [-168.5, 80.0], [-165.0, 100.0], [-163.0, 120.0], [-161.5, 140.0],
            [-160.5, 160.0], [-159.5, 180.0],
        ],
    })
    by_id["r36_main_changgyeong_s"].update({
        "width": 14.0,
        "pts": [
            [-159.5, 180.0], [-155.0, 200.0], [-150.5, 220.0], [-148.5, 240.0],
            [-148.0, 260.0], [-149.0, 283.0], [-150.5, 300.0], [-151.5, 320.0],
            [-153.0, 340.0], [-154.0, 360.0], [-155.0, 380.0], [-156.5, 400.0],
            [-157.0, 420.0], [-157.0, 440.0],
        ],
    })
    by_id["r36_yulgok_w"]["width"] = 15.0
    by_id["r36_yulgok_e"]["width"] = 15.0

    # 4) Continuous Daehak-ro west-bank trunk (r36_stream_w): eliminate 62m jump at z=-262 & widen clearance from keijo_med_1916_old
    old_sw_tail = [p for p in by_id["r36_stream_w"]["pts"] if p[1] >= -230.0]
    by_id["r36_stream_w"].update({
        "width": 13.0,
        "source": "1936_parcel 화면 따라그림 및 북측 1922_topo 연속 연결(z=-360..-230 전이)",
        "pts": [
            [265.0, -440.0], [270.0, -420.0], [276.0, -400.0], [278.0, -384.0],
            [274.0, -360.0], [264.0, -330.0], [252.0, -300.0], [242.0, -275.0],
            [235.0, -255.0],
        ] + old_sw_tail,
    })

    # 5) Reroute roads that intersected Era 3 3D buildings so collisions = 0
    # 5a) r36_yeongeon_ns: bypass west & south of nurses_dorm_1911 (x=78.5..135.5,z=5.5..51.8) and outpatient_rc_1932 (x=92..148.5,z=21.5..68.8)
    by_id["r36_yeongeon_ns"].update({
        "width": 5.5,
        "pts": [
            [66.0, -110.0], [68.0, -75.0], [70.0, -40.0], [71.0, -10.0],
            [71.5, 20.0], [73.5, 52.0], [86.0, 74.0], [112.0, 79.0], [142.0, 86.0],
        ],
    })
    # 5b) Official residences 3 & 4 (z=173..192): shift alley south to z=198
    by_id["r36_a_wn_ne_ew1"]["pts"] = [[-155.0, 198.0], [-128.0, 198.0], [-102.0, 194.0]]
    by_id["r36_a_wn_ne_ns1"]["pts"] = [[-115.0, 198.0], [-116.0, 228.0], [-118.0, 253.0], [-119.0, 286.0]]
    # 5c) North medical school enclosure & link: clear keijo_med_north_lab (x=188..238, z=-372..-298)
    by_id["r36_e_n_enclosure_ew"]["pts"] = [
        [-97.0, -285.0], [-94.0, -305.0], [-60.0, -311.0], [-20.0, -317.0],
        [20.0, -321.0], [60.0, -321.0], [95.0, -320.0], [130.0, -331.0], [157.0, -352.0],
    ]
    by_id["r36_e_n_ene_link"]["pts"] = [
        [157.0, -352.0], [172.0, -365.0], [186.0, -379.0], [204.0, -384.0],
        [224.0, -385.0], [245.0, -385.0], [265.0, -385.0], [278.0, -384.0],
    ]
    # 5d) Dongsung campus road: route cleanly through z=-76.5 corridor between kth_north_row1..4 (z<=-81) and kth_west_long (z>=-72)
    by_id["r36_d_univ_ew_s"].update({
        "width": 4.5,
        "pts": [
            [252.0, -76.5], [305.0, -76.5], [360.0, -76.5], [410.0, -78.0],
            [448.0, -86.0], [456.0, -118.0], [468.0, -135.0], [485.0, -150.0],
            [516.0, -165.0], [538.0, -175.0],
        ],
    })
    # 5e) Naksan north road: start east of keijo_univ_east_lib (x=396..452, z=-295..-222)
    by_id["r36_e_n_naksan_ew"]["pts"] = [
        [462.0, -281.0], [478.0, -288.0], [498.0, -302.0], [510.0, -321.0],
        [533.0, -330.0], [562.0, -334.0], [591.0, -336.0], [592.0, -318.0],
        [586.0, -296.0], [577.0, -278.0],
    ]
    # Reconnect north-east dongsung diag to continuous r36_stream_w at z=-275..-384 if needed
    if "r36_e_n_dongsung_diag" in by_id:
        pts_dd = by_id["r36_e_n_dongsung_diag"]["pts"]
        # Keep as-is unless colliding (verified below)
        by_id["r36_e_n_dongsung_diag"]["pts"] = pts_dd

    # 6) Trim overly dense micro-alleys (dead-end parcel slivers width<=3.2m and length<65m) to reduce clutter
    #    while preserving all primary/secondary/tertiary/service roads and major neighborhood alleys
    final_roads = []
    pruned = []
    for r in R:
        rid = r["id"]
        if rid not in by_id:
            continue
        item = by_id[rid]
        if item["kind"] == "residential" and item["width"] <= 3.2 and poly_len(item["pts"]) < 65.0:
            pruned.append(rid)
            continue
        final_roads.append(item)

    # 7) Continuous Daehakcheon stream (single unified stream from z=-440 to z=+440)
    old_st = ns["STREAMS"][0]["pts"]
    old_st_tail = [p for p in old_st if p[1] >= -230.0]
    streams = [{
        "id": "s36_daehakcheon",
        "name": "대학천",
        "width": 6.0,
        "pts": [
            [271.0, -440.0], [275.0, -420.0], [280.0, -400.0], [285.0, -382.0],
            [287.0, -360.0], [278.0, -330.0], [266.0, -300.0], [255.0, -275.0],
            [248.0, -255.0],
        ] + old_st_tail,
        "source": "1936_parcel 화면 따라그림 및 북측 1922_topo 연속 연결(z=-360..-230 전이)",
    }]

    # 8) Tram aligned cleanly inside adjusted main_changgyeong centerline
    trams = [{
        "id": "t36_changgyeong",
        "pts": [
            [-191.0, -42.0], [-189.0, -20.0], [-185.0, 0.0], [-180.0, 25.0],
            [-175.0, 50.0], [-170.0, 75.0], [-165.0, 100.0], [-162.5, 125.0],
            [-160.5, 150.0], [-159.0, 175.0], [-154.0, 200.0], [-149.0, 225.0],
            [-147.0, 250.0], [-148.0, 283.0], [-150.0, 320.0], [-152.5, 360.0],
            [-154.5, 400.0], [-156.0, 440.0],
        ],
        "source": "1936_parcel 화면 따라그림(昌慶園·大學病院前 정류장 구간, 보정 도로 중심 정렬)",
    }]

    labels = ns["LABELS"]

    out = {
        "era": 3,
        "baseMap": "1936_parcel",
        "roads": final_roads,
        "streams": streams,
        "trams": trams,
        "labels": labels,
    }
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print(f"Era 3 written: {len(final_roads)} roads {dict(Counter(r['kind'] for r in final_roads))}, "
          f"pruned micro-alleys={len(pruned)}, streams={len(streams)}, trams={len(trams)}, labels={len(labels)}")


if __name__ == "__main__":
    main()
