"""draft2.json을 보완·정밀 보정하여 roads_era2.json 및 roads_era1.json을 생성하고 검증합니다."""
import copy
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EARLY = os.path.join(ROOT, "scripts", "early_roads")
DRAFT2 = os.path.join(EARLY, "work", "draft2.json")
OUT_ERA2 = os.path.join(EARLY, "roads_era2.json")
OUT_ERA1 = os.path.join(EARLY, "roads_era1.json")

KINDS = {"primary", "secondary", "tertiary", "residential", "service", "path", "footway"}


def check_data(d, label):
    assert d["era"] in (1, 2), f"{label}: bad era"
    ids = set()
    for r in d["roads"]:
        assert r["id"] not in ids, f"{label}: duplicate id {r['id']}"
        ids.add(r["id"])
        assert r["kind"] in KINDS, f"{label}: bad kind {r['kind']} on {r['id']}"
        assert r.get("source"), f"{label}: missing source on {r['id']}"
        assert len(r["pts"]) >= 2, f"{label}: <2 pts on {r['id']}"
        for x, z in r["pts"]:
            assert -480.0 <= x <= 1120.0 and -440.0 <= z <= 440.0, f"{label}: OOB {r['id']} {(x, z)}"
    for s in d["streams"]:
        assert len(s["pts"]) >= 2
        for x, z in s["pts"]:
            assert -480.0 <= x <= 1120.0 and -440.0 <= z <= 440.0, f"{label}: OOB stream {(x, z)}"
    for t in d["trams"]:
        assert len(t["pts"]) >= 2
        assert t.get("source")
        for x, z in t["pts"]:
            assert -480.0 <= x <= 1120.0 and -440.0 <= z <= 440.0, f"{label}: OOB tram {(x, z)}"
    for l in d["labels"]:
        x, z = l["pos"]
        assert -480.0 <= x <= 1120.0 and -440.0 <= z <= 440.0, f"{label}: OOB label {l['id']}"
        assert l.get("source")


def build_era2():
    with open(DRAFT2, encoding="utf-8") as f:
        d = json.load(f)

    by_id = {r["id"]: copy.deepcopy(r) for r in d["roads"]}

    # Remove superseded / erroneous roads from draft2:
    # - r22_stream_w2: merged into continuous r22_stream_w
    # - r22_e_curve: actually traced the curving Daehakcheon stream bed (z=135..250)
    # - r22_e_ns360: actually traced Daehakcheon stream bed south of z=368
    # - r22_ewha_s: duplicate overlapping north part of r22_ewha_main
    for rm in ("r22_stream_w2", "r22_e_curve", "r22_e_ns360", "r22_ewha_s"):
        by_id.pop(rm, None)

    # Default source for kept draft2 roads
    for r in by_id.values():
        r["source"] = "1922_topo 화면 따라그림"
        if "name" not in r:
            r["name"] = ""

    # 1) Tighten r22_west_main centerline along actual roadway between Changgyeonggung east wall/gates and hospital west wall
    #    (verified against 1916_site roadway edges, 1922_topo tram/east edge, and OSM gate/wall footprints)
    by_id["r22_west_main"].update({
        "name": "창경원 앞 큰길",
        "kind": "primary",
        "width": 11.0,
        "source": "1916_site·1922_topo 화면 따라그림 (창경궁 동측 담장~병원 서측 담장 차도 중심)",
        "pts": [
            [-110, -440], [-125, -420], [-142, -400], [-159, -380],
            [-175, -360], [-192, -340], [-208, -320], [-221, -300],
            [-231, -280], [-235, -260], [-233, -240], [-228, -210],
            [-224, -180], [-219, -150], [-215, -120], [-211, -90],
            [-209, -60], [-206, -30], [-201, 0], [-195, 25],
            [-188.5, 50], [-183.5, 65], [-181.5, 75], [-176.5, 100],
            [-170.0, 125], [-163.5, 150], [-158.5, 175], [-150.5, 200],
            [-144.5, 225], [-140.5, 250], [-136.5, 275], [-132.5, 300],
            [-128.5, 325], [-124.5, 350], [-120.5, 375], [-116.5, 400],
            [-114, 420], [-112, 440],
        ],
    })

    # Connect west-side branch roads cleanly to corrected r22_west_main centerline
    by_id["r22_north_ew"]["pts"][0] = [-149, -392]
    by_id["r22_wonnam_n"]["pts"][0] = [-132.5, 300]
    by_id["r22_jm_n1"]["pts"][-1] = [-140.5, 250]
    by_id["r22_jm_n2"]["pts"][-1] = [-132.5, 300]

    # 2) Continuous Daehakcheon west-bank road (z=-385 to z=440), shifted slightly west around z=-100..40 so stream clears KTH buildings
    by_id["r22_stream_w"].update({
        "name": "대학천 서변길",
        "kind": "residential",
        "width": 5.0,
        "source": "1922_topo 화면 따라그림",
        "pts": [
            [280, -385], [280, -360], [283, -330], [287, -300],
            [287, -280], [286, -260], [284, -230], [282, -200],
            [280, -180], [278, -150], [274, -120], [270, -100],
            [268, -80], [268, -60], [270, -40], [274, -20],
            [276, 0], [278, 25], [282, 50], [284, 75],
            [283, 100], [282, 125], [284, 150], [286, 175],
            [289, 195], [291, 225], [294, 262], [291, 290],
            [288, 320], [289, 350], [293, 382], [296, 405],
            [305, 440],
        ],
    })

    # Trim Changgyeongwon north-south paths north of Myeongjeongjeon/Sungmundang (z <= -98) so they do not cut through palace halls
    by_id["r22_cgw_ns1"]["pts"] = [[-281, -186], [-280, -140], [-280, -98]]
    by_id["r22_cgw_ns2"]["pts"] = [[-375, -112], [-375, -98]]

    # Connect r22_ewha_ew west across bridge at (340, 193) to r22_stream_w at (289, 195)
    by_id["r22_ewha_ew"]["pts"] = [
        [289, 195], [315, 194], [340, 192], [372, 189],
        [397, 188], [432, 188], [468, 187],
    ]
    # Connect r22_e_ew370 cleanly to r22_stream_w at (293, 382)
    by_id["r22_e_ew370"]["pts"][0] = [293, 382]
    # Connect r22_yeongeon_curve east to r22_stream_w at (286, 24)
    by_id["r22_yeongeon_curve"]["pts"].append([286, 24])

    # 3) 1916_site Hospital grounds roads (a: precise tracing on 1916_site)
    # 3a) Main front entrance road: West Gate -> curve up hill -> forecourt -> east causeway to Nursing Dormitory
    by_id["r22_hosp_front"] = {
        "id": "r22_hosp_front",
        "name": "총독부의원 정문~본관 진입로",
        "kind": "service",
        "width": 5.5,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [-169.2, 128], [-162, 124], [-138, 118], [-108, 109],
            [-84, 98], [-55, 84], [-35, 69], [-18, 52],
            [-12, 44], [-6, 36], [6, 24], [18, 22], [32, 28],
            [46, 30], [62, 29], [78, 28], [94, 27],
        ],
    }

    # 3b) Main Building front porch rotary / carriage loop
    by_id["r22_hosp_porch"] = {
        "id": "r22_hosp_porch",
        "name": "본관 현관 앞 진입곡선·회차로",
        "kind": "service",
        "width": 4.0,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [-12, 44], [-14, 26], [-10, 15], [0, 12],
            [10, 15], [18, 22],
        ],
    }

    # 3c) Road descending south from main forecourt along hill ridge on 1916_site
    by_id["r22_hosp_hill_w"] = {
        "id": "r22_hosp_hill_w",
        "name": "병원 남측 언덕 연결로",
        "kind": "service",
        "width": 4.0,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [32, 28], [26, 48], [18, 68], [14, 90],
            [16, 114], [24, 138], [36, 160], [48, 182],
            [56, 200], [70, 216], [90, 232], [112, 250],
        ],
    }

    # 3d) SW residences courtyard road (1916_site, centered between double curb lines)
    by_id["r22_hosp_sw_res"] = {
        "id": "r22_hosp_sw_res",
        "name": "병원 서남 관사 구내길",
        "kind": "service",
        "width": 3.5,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [-108, 109], [-98, 128], [-90, 150], [-84, 176],
            [-90, 190], [-104, 184],
        ],
    }

    # 3e) West auxiliary buildings & pediatric ward courtyard road (1916_site, clear of west boiler & clinic buildings)
    by_id["r22_hosp_w_front"] = {
        "id": "r22_hosp_w_front",
        "name": "병원 서측 부속동 구내길",
        "kind": "service",
        "width": 3.5,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [-127, 4], [-112, 8],
            [-92, 3], [-76, 2], [-86, 24], [-98, 50],
            [-90, 74], [-84, 98],
        ],
    }

    # 3f) West slope north-south internal path (1916_site)
    by_id["r22_hosp_w_north"] = {
        "id": "r22_hosp_w_north",
        "name": "병원 서측 사면 구내길",
        "kind": "path",
        "width": 3.0,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [-188, -6], [-174, -24], [-164, -46], [-153, -70],
            [-140, -90], [-152, -110], [-158, -140], [-164, -180],
            [-170, -220], [-178, -265], [-186, -302],
        ],
    }

    # 3g) West-to-ward terrace path (1916_site)
    by_id["r22_hosp_nw_dashed"] = {
        "id": "r22_hosp_nw_dashed",
        "name": "서측 사면~병동 연결길",
        "kind": "path",
        "width": 3.0,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [-140, -90], [-130, -75], [-115, -54], [-100, -47],
            [-84, -62], [-66, -78], [-60, -102], [-58, -130],
            [-54, -162],
        ],
    }

    # 3h) North hospital / Yeonghuijeon south wall road (1916_site)
    by_id["r22_hosp_n_ew"] = {
        "id": "r22_hosp_n_ew",
        "name": "영희전 남측·병동 북측 길",
        "kind": "residential",
        "width": 4.0,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [-54, -162], [-20, -165], [20, -165], [52, -162],
            [84, -172], [118, -182], [156, -194], [205, -197],
            [255, -200], [286, -198],
        ],
    }

    # 3i) East side of hospital wards path (1916_site)
    by_id["r22_hosp_e_dashed"] = {
        "id": "r22_hosp_e_dashed",
        "name": "병동 동측 구내길",
        "kind": "path",
        "width": 3.0,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [52, -162], [58, -135], [64, -100], [68, -62],
            [66, -30], [64, 0], [62, 29],
        ],
    }

    # 3j) Isolation-ward valley road east to Daehakcheon (1916_site, passing north of psych_aux_e3_1913)
    by_id["r22_h3_ene"] = {
        "id": "r22_h3_ene",
        "name": "피병사 남측 계곡길",
        "kind": "residential",
        "width": 4.0,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [68, -62], [92, -68], [118, -82], [146, -100],
            [172, -120], [196, -136], [218, -150], [245, -154],
            [274, -152],
        ],
    }

    # 3k) Yeonghuijeon east-gate front approach & perimeter roads (1916_site, clear of yonghuijeon_east_gate and psych_aux buildings)
    by_id["r22_yeonghui_front"] = {
        "id": "r22_yeonghui_front",
        "name": "영희전 정문 앞 길",
        "kind": "service",
        "width": 4.0,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [110, -238], [135, -237], [148, -237],
        ],
    }
    by_id["r22_d_south"].update({
        "source": "1916_site 화면 따라그림",
        "pts": [
            [158, -347], [158, -315], [159, -280], [161.5, -252],
            [161.5, -236], [161.0, -194],
        ],
    })
    by_id["r22_d_east"].update({
        "source": "1916_site 화면 따라그림",
        "pts": [
            [161.5, -262], [200, -260], [248, -256], [285, -256],
        ],
    })

    # 3l) Gyeongseong Medical College (경성의학전문학교) approach road & branch (1916_site, clear of keijo_med_1916_old west wall x=182)
    by_id["r22_medschool_w"] = {
        "id": "r22_medschool_w",
        "name": "경성의학전문학교 진입로",
        "kind": "service",
        "width": 4.5,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [112, 250], [126, 242], [142, 240], [154, 222],
            [162, 198], [170, 174], [174, 152], [176, 128],
            [175, 106], [166, 110], [146, 106], [136, 94],
            [144, 80], [156, 68], [146, 48],
        ],
    }
    by_id["r22_hill_e_branch"] = {
        "id": "r22_hill_e_branch",
        "name": "병원 남측~의학전문학교 연결길",
        "kind": "service",
        "width": 4.0,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [48, 182], [72, 174], [96, 186], [122, 196],
            [144, 200], [164, 198],
        ],
    }

    # 3m) South diagonal & SW diagonal joining cleanly at [112, 250] on 1916_site / 1922_topo
    by_id["r22_south_diag"].update({
        "name": "의학전문학교 남측 큰길",
        "kind": "secondary",
        "width": 6.0,
        "source": "1916_site 화면 따라그림",
        "pts": [
            [112, 250], [142, 252], [174, 258], [208, 266],
            [246, 266], [278, 263], [294, 262],
        ],
    })
    by_id["r22_sw_diag"].update({
        "name": "원남동~연건동 남서 큰길",
        "kind": "secondary",
        "width": 6.0,
        "source": "1922_topo 화면 따라그림",
        "pts": [
            [112, 250], [92, 266], [72, 278], [55, 294],
            [47, 322], [40, 348], [18, 362], [-12, 376],
            [-42, 390], [-74, 404], [-106, 419], [-113.6, 424],
        ],
    })

    # Connect r22_e_ew270 cleanly along 1922_topo street (verified on t_stream_far_s.jpg)
    by_id["r22_e_ew270"]["pts"] = [
        [294, 262], [322, 268], [356, 275], [398, 280],
        [445, 275], [500, 272], [560, 270],
    ]

    # 4) Accurate Daehakcheon stream (clear of KTH west buildings x>=284 at z=-91..38)
    streams = [
        {
            "id": "s22_daehakcheon",
            "name": "대학천",
            "width": 6.0,
            "pts": [
                [307, -440], [305, -400], [301, -360], [300, -320],
                [300, -280], [301, -250], [298, -190], [295, -160],
                [288, -130], [280, -100], [279, -70], [280, -40],
                [286, -10], [289, 20], [292, 50], [295, 80],
                [296, 110], [297, 132], [306, 150], [325, 160],
                [336, 174], [340, 193], [342, 220], [343, 250],
                [344, 272], [348, 300], [352, 330], [358, 360],
                [362, 372], [368, 400], [376, 430], [379, 440],
            ],
        }
    ]

    # 5) Tramway line with verified cross-ticks on 1922_topo (aligned directly onto ticked black line via check_tram_overlay.jpg)
    trams = [
        {
            "id": "t22_changgyeongwon",
            "pts": [
                [-208, -34], [-206, -12], [-204, 0], [-200, 20],
                [-195, 40], [-189, 60], [-183, 80], [-177, 100],
                [-171, 120], [-166, 138], [-161, 155], [-153, 180],
                [-147, 200], [-142, 225], [-138, 250], [-134, 275],
                [-130, 300], [-126, 325], [-122, 350], [-119, 375],
                [-115, 400], [-113, 420], [-111, 440],
            ],
            "source": "1922_topo 화면 따라그림 (창경원 앞 종점 z=-34 ~ 원남동 남쪽 z=440 궤도 눈금 구간)",
        }
    ]

    # 6) Printed district / neighborhood labels on 1922_topo (8 labels: 한글 읽음 + 원판 한자 인쇄 표기)
    labels = [
        {"id": "lbl22_changgyeongwon", "name": "창경원(昌慶苑)", "name_ko": "창경원", "name_print": "昌慶苑", "pos": [-362, -255], "kind": "major", "source": "1922_topo 인쇄 지명"},
        {"id": "lbl22_wonnam", "name": "원남동(苑南洞)", "name_ko": "원남동", "name_print": "苑南洞", "pos": [-100, 342], "kind": "major", "source": "1922_topo 인쇄 지명"},
        {"id": "lbl22_yeongeon", "name": "연건동(蓮建洞)", "name_ko": "연건동", "name_print": "蓮建洞", "pos": [178, 25], "kind": "major", "source": "1922_topo 인쇄 지명"},
        {"id": "lbl22_dongsung", "name": "동숭동(東崇洞)", "name_ko": "동숭동", "name_print": "東崇洞", "pos": [400, -355], "kind": "major", "source": "1922_topo 인쇄 지명"},
        {"id": "lbl22_ihwa", "name": "이화동(梨花洞)", "name_ko": "이화동", "name_print": "梨花洞", "pos": [496, 200], "kind": "major", "source": "1922_topo 인쇄 지명"},
        {"id": "lbl22_hongsu", "name": "홍수동(紅樹洞)", "name_ko": "홍수동", "name_print": "紅樹洞", "pos": [1005, 45], "kind": "major", "source": "1922_topo 인쇄 지명"},
        {"id": "lbl22_jongmyo", "name": "종묘(宗廟)", "name_ko": "종묘", "name_print": "宗廟", "pos": [-452, 372], "kind": "major", "source": "1922_topo 인쇄 지명"},
        {"id": "lbl22_sungsa", "name": "숭사동(崇四洞)", "name_ko": "숭사동", "name_print": "崇四洞", "pos": [128, -425], "kind": "major", "source": "1922_topo 인쇄 지명"},
    ]

    era2 = {
        "era": 2,
        "baseMap": "1922_topo",
        "roads": list(by_id.values()),
        "streams": streams,
        "trams": trams,
        "labels": labels,
    }
    check_data(era2, "era2")
    return era2


def build_era1(era2):
    # Roads excluded from Era 1 (post-1908 facilities):
    EXCLUDED = {
        # 1909 개원 창경원 동물원·박물관 산책로 (4건)
        "r22_cgw_ew1", "r22_cgw_ns1", "r22_cgw_ns2", "r22_cgw_s",
        # 1916 경성의학전문학교 부지 구내길 (2건)
        "r22_medschool_w", "r22_hill_e_branch",
        # 1912 중앙시험소·공업전습소 신축 확장 구역 구내·외곽 구획길 (7건)
        "r22_cs_w", "r22_cs_e", "r22_cs_ne", "r22_ewha_ns",
        "r22_e_row1", "r22_e_row_e", "r22_e_row2",
        # 1910~1922 총독부의원 확장 병동·부속시설 구내길 (5건)
        "r22_hosp_w_north", "r22_hosp_nw_dashed", "r22_hosp_w_front",
        "r22_hosp_sw_res", "r22_h3_ene",
    }

    # Roads confirmed on 1907 최신경성전도 (commons_1907_keijo_10k.jpg, 90° CCW)
    CONFIRMED_1907 = {
        "r22_west_main", "r22_north_ew", "r22_north_se", "r22_north_ene",
        "r22_ne_road", "r22_ne_east", "r22_stream_w",
        "r22_dongsung_n", "r22_dongsung_e", "r22_dongsung_diag",
        "r22_dongsung_ene", "r22_dongsung_mid",
        "r22_south_diag", "r22_sw_diag", "r22_e_ew270", "r22_e_ew270b",
        "r22_ewha_ew", "r22_ewha_main", "r22_e_diag2",
        "r22_jm_n1", "r22_jm_n2", "r22_wonnam_n",
        "r22_d_south", "r22_yeonghui_front", "r22_hosp_n_ew",
    }

    roads1 = []
    for r in era2["roads"]:
        rid = r["id"]
        if rid in EXCLUDED:
            continue
        r1 = copy.deepcopy(r)
        r1["id"] = rid.replace("r22_", "r08_", 1)

        # Hospital core (x -100..80, z -200..40) refined to 1908_blueprint:
        if rid == "r22_hosp_front":
            # 1908 Daehan Uiwon front approach from west gate up to 1908_blueprint porch curve (z=+3),
            # trimming the post-1910 Nursing Dormitory eastern causeway (x>36)
            r1["name"] = "대한의원 정면 진입로"
            r1["width"] = 5.0
            r1["source"] = "1908_blueprint 화면 따라그림 및 1916_site 대조"
            r1["pts"] = [
                [-169.2, 128], [-162, 124], [-138, 118], [-110, 109],
                [-80, 97], [-55, 84], [-35, 69], [-18, 52],
                [-12, 32], [-16, 12], [-10, 8], [0, 7.5],
                [10, 8], [16, 12], [26, 26], [32, 34],
            ]
        elif rid == "r22_hosp_porch":
            # Lower arc of 1908_blueprint semi-circular carriage turning circle directly south of porch
            r1["name"] = "대한의원 본관 정면 회차로"
            r1["width"] = 4.0
            r1["source"] = "1908_blueprint 화면 따라그림"
            r1["pts"] = [
                [-16, 12], [-8, 16], [0, 17], [8, 16], [16, 12],
            ]
        elif rid == "r22_hosp_hill_w":
            r1["name"] = "대한의원 남측 언덕 연결길"
            r1["source"] = "1908년 존재 미확인, 1916_site·1922_topo 기준"
            r1["pts"][0] = [32, 34]
        elif rid == "r22_hosp_n_ew":
            # Outside the 1908_blueprint rectangle, follow 1922_topo south of Yeonghuijeon wall cleanly
            r1["name"] = "영희전 남측 외곽길"
            r1["source"] = "1907 경성전도 대조 확인, 1922_topo 좌표"
            r1["pts"] = [
                [-54, -164], [-15, -165], [25, -165], [52, -166],
                [85, -174], [130, -178], [180, -178], [235, -177],
                [286, -178],
            ]
        elif rid == "r22_d_south":
            r1["source"] = "1907 경성전도 대조 확인, 1922_topo 좌표"
            r1["pts"] = [
                [158, -347], [158, -315], [159, -280], [161.5, -252],
                [161.5, -236], [161.0, -178],
            ]
        elif rid == "r22_hosp_e_dashed":
            # Fits cleanly east of 1908 east ward ends (x=49) connecting forecourt to Yeonghuijeon south wall
            r1["name"] = "대한의원 병동 동측 외곽길"
            r1["source"] = "1908_blueprint 외곽 대조, 1922_topo 기준"
            r1["pts"] = [
                [52, -166], [57, -130], [58, -90], [58, -45],
                [56, 0], [42, 18], [26, 26],
            ]
        elif rid in CONFIRMED_1907:
            r1["source"] = "1907 경성전도 대조 확인, 1922_topo 좌표"
        else:
            r1["source"] = "1908년 존재 미확인, 1922_topo 기준"

        roads1.append(r1)

    streams1 = [copy.deepcopy(s) for s in era2["streams"]]
    for s in streams1:
        s["id"] = s["id"].replace("s22_", "s08_", 1)

    # 1907 경성전도 범례(電気鉄道=적색 실선) 확인: 종로선만 존재, 창경궁 앞~원남동 전차선 미개통(1912 개통)
    trams1 = []

    # 1908년 시점에 맞는 지명만 (1907 최신경성전도 인쇄 지명; 1909 창경원, 1910 총독부의원, 1914 신설 동명 제외)
    labels1 = [
        {"id": "lbl08_changgyeonggung", "name": "창경궁(昌慶宮)", "name_ko": "창경궁", "name_print": "昌慶宮", "pos": [-350, -180], "kind": "major", "source": "1907 최신경성전도 인쇄 지명"},
        {"id": "lbl08_taemyo", "name": "태묘(太廟)", "name_ko": "태묘", "name_print": "太廟", "pos": [-445, 365], "kind": "major", "source": "1907 최신경성전도 인쇄 지명"},
        {"id": "lbl08_gyeongmogung", "name": "경모궁(景慕宮)", "name_ko": "경모궁", "name_print": "景慕宮", "pos": [76, -265], "kind": "major", "source": "1907 최신경성전도 인쇄 지명"},
        {"id": "lbl08_yeonhwa", "name": "연화방(蓮花坊)", "name_ko": "연화방", "name_print": "蓮花坊", "pos": [-95, 335], "kind": "major", "source": "1907 최신경성전도 인쇄 지명"},
        {"id": "lbl08_geondeok", "name": "건덕방(建德坊)", "name_ko": "건덕방", "name_print": "建德坊", "pos": [175, 40], "kind": "major", "source": "1907 최신경성전도 인쇄 지명"},
        {"id": "lbl08_sungsin", "name": "숭신방(崇信坊)", "name_ko": "숭신방", "name_print": "崇信坊", "pos": [410, -340], "kind": "major", "source": "1907 최신경성전도 인쇄 지명"},
        {"id": "lbl08_jonggyo", "name": "종교방(宗敎坊)", "name_ko": "종교방", "name_print": "宗敎坊", "pos": [120, -415], "kind": "major", "source": "1907 최신경성전도 인쇄 지명"},
        {"id": "lbl08_madusan", "name": "마두산(馬頭山)", "name_ko": "마두산", "name_print": "馬頭山", "pos": [105, 115], "kind": "major", "source": "1907 최신경성전도 인쇄 지명"},
    ]

    era1 = {
        "era": 1,
        "baseMap": "1908_blueprint",
        "roads": roads1,
        "streams": streams1,
        "trams": trams1,
        "labels": labels1,
    }
    check_data(era1, "era1")
    return era1


def main():
    era2 = build_era2()
    era1 = build_era1(era2)
    with open(OUT_ERA2, "w", encoding="utf-8") as f:
        json.dump(era2, f, ensure_ascii=False, indent=1)
    with open(OUT_ERA1, "w", encoding="utf-8") as f:
        json.dump(era1, f, ensure_ascii=False, indent=1)
    for tag, d in (("Era 2", era2), ("Era 1", era1)):
        from collections import Counter
        c = Counter(r["kind"] for r in d["roads"])
        print(f"{tag}: roads={len(d['roads'])} {dict(c)}, streams={len(d['streams'])}, trams={len(d['trams'])}, labels={len(d['labels'])}")


if __name__ == "__main__":
    main()
