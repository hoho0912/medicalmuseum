#!/usr/bin/env python3
"""
Build multi-era 3D building catalog (merging report3, daehan_timelapse historical structures,
and 172 OSM + GBA buildings), historical road/wall vectors, and archival photo crops + camera presets.
"""

import json
import math
import os
import re
import shutil
from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FALLBACK_BASE = "/Users/hosan_korea/Work/projects/youtube/daehan_uiwon"


def resolve_input_path(rel_path):
    """현재 BASE에 파일·폴더가 없으면 본 저장소(FALLBACK_BASE) 경로를 돌려준다(읽기 전용 입력용)."""
    cand = os.path.join(BASE, rel_path)
    if os.path.exists(cand):
        return cand
    fb = os.path.join(FALLBACK_BASE, rel_path)
    if os.path.exists(fb):
        return fb
    import originals  # 작업 폴더에 없으면 드라이브 원본 목록에서 찾는다
    return (originals.locate(rel_path) if os.path.splitext(rel_path)[1] else None) or cand


EXT = resolve_input_path("sources/external_maps/files")  # 옛 경로(2026-12-10 자료정리_20261210으로 옮김)
ORG = resolve_input_path("자료정리_20261210")


def src(name):
    """자료정리_20261210 아래 종류별 폴더에서 원본 자료 파일을 이름으로 찾는다."""
    import glob as _glob
    hits = _glob.glob(f"{ORG}/*/{name}")
    if not hits:
        import originals
        p = originals.locate(name)
        if not p:
            raise FileNotFoundError(f"자료정리_20261210과 드라이브 원본 목록에 없음: {name}")
        return p
    return hits[0]
COMM = resolve_input_path("sources/commons")
OUT_DATA = f"{BASE}/viewer/data"
OUT_PHOTOS = f"{BASE}/viewer/assets/photos"
os.makedirs(OUT_DATA, exist_ok=True)
os.makedirs(OUT_PHOTOS, exist_ok=True)

ORIGIN_LON = 126.99896374999999
ORIGIN_LAT = 37.57843846666667
M_PER_LON = 111320.0 * math.cos(math.radians(ORIGIN_LAT))
M_PER_LAT = 110940.0

with open(f"{OUT_DATA}/dem_grid.json") as f:
    DEM = json.load(f)

X_MIN = DEM["bounds_m"]["x_min"]
X_MAX = DEM["bounds_m"]["x_max"]
Z_MIN = DEM["bounds_m"]["z_min"]
Z_MAX = DEM["bounds_m"]["z_max"]
NX = DEM["nx"]
NZ = DEM["nz"]
HEIGHTS = DEM["heights"]


def lonlat_to_xz(lon, lat):
    return round((lon - ORIGIN_LON) * M_PER_LON, 2), round(-(lat - ORIGIN_LAT) * M_PER_LAT, 2)


def sample_dem(x, z):
    fx = max(0.0, min(NX - 1.0001, (x - X_MIN) / (X_MAX - X_MIN) * (NX - 1)))
    fz = max(0.0, min(NZ - 1.0001, (z - Z_MIN) / (Z_MAX - Z_MIN) * (NZ - 1)))
    ix = int(fx)
    iz = int(fz)
    tx = fx - ix
    tz = fz - iz
    h00 = HEIGHTS[iz * NX + ix]
    h10 = HEIGHTS[iz * NX + ix + 1]
    h01 = HEIGHTS[(iz + 1) * NX + ix]
    h11 = HEIGHTS[(iz + 1) * NX + ix + 1]
    return round((h00 * (1 - tx) + h10 * tx) * (1 - tz) + (h01 * (1 - tx) + h11 * tx) * tz, 2)


def poly_area_and_center(pts):
    if len(pts) < 3:
        return 0.0, (0.0, 0.0)
    a = 0.0
    for i in range(len(pts)):
        x1, z1 = pts[i]
        x2, z2 = pts[(i + 1) % len(pts)]
        a += x1 * z2 - x2 * z1
    cx = sum(p[0] for p in pts) / len(pts)
    cz = sum(p[1] for p in pts) / len(pts)
    return round(abs(a) * 0.5, 1), (round(cx, 2), round(cz, 2))


def rect_to_poly(x0, x1, zN, zS):
    return [[x0, zN], [x1, zN], [x1, zS], [x0, zS]]


def shift_poly(pts, dx, dz):
    """Rigidly translate footprint vertices by (dx, dz) so (plan - center) stays invariant for GLB meshes."""
    return [[round(p[0] + dx, 2), round(p[1] + dz, 2)] for p in pts]


def build_buildings():
    with open(resolve_input_path("sources/osm_yeongeon_full_20261210.json")) as f:
        osm = json.load(f)
    with open(resolve_input_path("sources/osm_yeongeon.json")) as f:
        osm_orig = json.load(f)
    orig_way_ids = {
        f"w{e['id']}" for e in osm_orig["elements"]
        if e["type"] == "way" and "building" in e.get("tags", {})
    }
    with open(resolve_input_path("sources/gba_heights_yeongeon.json")) as f:
        gba_found = dict(json.load(f).get("found", {}))
    gba_full_path = resolve_input_path("sources/gba_heights_yeongeon_full_20261210.json")
    if os.path.exists(gba_full_path):
        with open(gba_full_path) as f:
            gba_found.update(json.load(f).get("found", {}))
    with open(resolve_input_path("sources/site_data_multi.json")) as f:
        sdm = json.load(f)

    sdm_by_id = {b.get("osm_id"): b for b in sdm.get("buildings", []) if b.get("osm_id")}
    nodes = {e["id"]: (e["lon"], e["lat"]) for e in osm["elements"] if e["type"] == "node"}

    buildings = []

    # 1. Core historical & Daehan Uiwon / SNUH buildings (with rich era naming + citations)
    def make_bldg(
        bid, name, poly, h, wall="#da9276", roof_type="flat", roof_color="#4a4c50",
        eras=(1, 2, 3, 4, 5), era_names=None, category="hospital", levels=None,
        source="", osm_id=None, tower=None, flat=False, turret=None, note="", wings=None,
        is_era_variant=False
    ):
        area, (cx, cz) = poly_area_and_center(poly)
        gy = sample_dem(cx, cz)
        # Check footprint min ground so downhill wall never hangs in air
        min_gy = min(sample_dem(p[0], p[1]) for p in poly)
        max_gy = max(sample_dem(p[0], p[1]) for p in poly)
        rec = {
            "id": bid,
            "name": name,
            "category": category,
            "eras": list(eras),
            "eraNames": era_names or {f"era{e}": name for e in eras},
            "plan": poly,
            "center": [cx, cz],
            "groundY": gy,
            "minGroundY": min_gy,
            "maxGroundY": max_gy,
            "height": round(h, 2),
            "levels": levels,
            "area": area,
            "wall": wall,
            "roof": roof_type,
            "roofColor": roof_color,
            "tower": tower,
            "turret": turret,
            "flat": flat,
            "source": source,
            "osm_id": osm_id,
            "note": note,
        }
        if wings:
            rec["wings"] = wings
        if is_era_variant:
            rec["isEraVariant"] = True
        return rec

    # Daehan Uiwon Main Hall (OSM w614138825 + report3 exact dimensions 14.13m ridge, 29.72m clock cupola)
    daehan_osm = None
    museum_osm = None
    hamchun_osm = None
    honghwa_osm = None
    seonin_osm = None
    med_admin_osm = None
    gongup_osm = None
    artist_house_osm = None
    for w in osm["elements"]:
        if w["type"] != "way":
            continue
        wid = w["id"]
        pts = [list(lonlat_to_xz(*nodes[nid])) for nid in w["nodes"][:-1] if nid in nodes] if len(w["nodes"]) > 3 else []
        if wid == 614138825:
            daehan_osm = pts
        elif wid == 614144854:
            museum_osm = pts
        elif wid == 1145147486:
            hamchun_osm = pts
        elif wid == 380863258:
            honghwa_osm = pts
        elif wid == 613371838:
            seonin_osm = pts
        elif wid == 415939734:
            med_admin_osm = pts
        elif wid == 776794475:  # 모임지붕 건물이 실제 본관이다(776794476은 바로 뒤의 평지붕 건물, 2026-12-22)
            gongup_osm = pts
        elif wid == 750371347:
            artist_house_osm = pts

    buildings.append(make_bldg(
        "daehan_main", "대한의원 본관 (현 서울대병원 의학박물관)",
        daehan_osm or rect_to_poly(-22.8, 22.8, -12.2, 2.8),
        h=14.13, wall="#c66b52", roof_type="hip", roof_color="#3c3d40",
        eras=(1, 2, 3, 4, 5, 6, 7),
        era_names={
            "era1": "대한의원 본관 (1908 창건)",
            "era2": "조선총독부의원 본관 (1910–1923)",
            "era3": "경성제국대학 의학부 부속의원 본관 (1928–1945)",
            "era4": "서울대학교 의과대학 부속병원 본관 (1946–1967)",
            "era5": "서울대학교 의과대학 부속병원 구 본관 (1968–1977)",
            "era6": "서울대학교병원 구 본관",
            "era7": "의학박물관 · 사적 제248호 서울 대한의원",
        },
        category="heritage", levels=2, osm_id="w614138825",
        source="문화재청 《대한의원본관 실측조사보고서》(2002), OSM w614138825",
        tower={"w": 5.91, "d": 5.91, "h": 29.72, "x": 0.0, "z": -1.5, "dome": True, "clock": True},
        note="용마루 GL+14.13m, 중앙 시계탑 피뢰침 GL+29.72m, 45.56m × 14.99m"
    ))

    # 1911 East Annex (동쪽 날개채 / 현 의학박물관 별관):
    #   NGII 1:1,000 DWG (사적_서울_대한의원_배치도.dwg B0014111#4BE2, shifted by -1.73m E / -0.35m N to match viewer daehan_main OSM origin)
    #   captures the full current footprint including the East rear wing and SE octagonal turret bay (29.47m × 19.48m vs truncated OSM 25.60m × 13.17m).
    #   2026-12-25: 국가유산청 3차원 실측 자료(HS248)에서 본관을 맞추고 벽 6곳을 견줘 z를 0.49m 북쪽으로 옮김(배치도의 본관 윤곽은 처마 끝선이어서 처마가 없는 날개채 앞면이 남쪽으로 치우쳤음)
    annex_east_dwg_plan = [
        [53.54, -13.70], [53.51, -4.89], [48.94, -4.78], [48.88, -1.15],
        [49.97, 0.00], [50.01, 4.60], [48.84, 5.81], [44.12, 5.68],
        [43.04, 4.75], [42.96, 1.16], [40.49, 1.11], [40.44, 0.50],
        [34.09, 0.66], [34.05, 2.69], [28.02, 2.72], [27.88, -5.01],
        [24.12, -5.00], [24.07, -12.85], [28.00, -12.78], [27.99, -13.47],
    ]
    buildings.append(make_bldg(
        "annex_east", "동쪽 날개채 (현 의학박물관 별관)",
        annex_east_dwg_plan,
        h=7.32, wall="#c66b52", roof_type="hip", roof_color="#3c3d40",
        eras=(2, 3, 4, 5, 6, 7),
        era_names={
            "era2": "조선총독부의원 동쪽 날개채 (1911 증축)",
            "era3": "경성제대 부속의원 연구실 · 동쪽 날개채",
            "era4": "서울대 의대 부속병원 동쪽 날개채 (1946–1967)",
            "era5": "서울대 의대 부속병원 동쪽 날개채 (1968–1977)",
            "era6": "서울대병원 구 본관 동별관",
            "era7": "의학박물관 별관",
        },
        category="heritage", levels=2, osm_id="w614144854",
        source="사적_서울_대한의원_배치도.dwg(B0014111#4BE2, 본관 기준 평행보정), OSM w614144854, GBA LoD1 (7.32m), commons_gov_hosp_main.jpg · 남북 자리는 국가유산청 3차원 실측 자료(HS248)에 맞춤(2026-12-25, 배치도에서 0.49m 북쪽)",
        turret={"x": 46.86, "z": 2.28, "r": 3.8, "h": 15.18},  # 탑은 지금까지 있음(1958～2007년 사진, 2021년 수리보고서 도면). 끝 해가 생기면 yearTo 를 넣음
        note="1911년 3월 본관 좌우 날개를 증축할 때 지었다. 남동 모서리에 팔각 포탑이 있다. 바닥 윤곽은 배치도 DWG를 따랐다."
    ))

    buildings.append(make_bldg(
        "hamchunmun", "함춘문 (경모궁지 정문)",
        hamchun_osm or rect_to_poly(76.2, 86.4, -233.1, -220.5),
        h=4.63, wall="#b79d6b", roof_type="gable", roof_color="#323336",
        eras=(1, 2, 3, 4, 5, 6, 7),
        era_names={
            "era1": "경모궁 정문 (함춘문)",
            "era2": "영희전 중문 · 함춘문",
            "era3": "함춘문",
            "era4": "함춘문",
            "era5": "함춘문 (사적 제237호 서울 경모궁지)",
            "era6": "함춘문 (사적 제237호 서울 경모궁지)",
            "era7": "함춘문 (사적 제237호 서울 경모궁지)",
        },
        category="palace", levels=1, osm_id="w1145147486",
        source="국가유산청 OpenAPI, OSM w1145147486, GBA 4.63m",
    ))

    # Era 1 original 1908 structures measured directly from report3 p-194 (1:300 blueprint) & NAK original drawings (병1·병17·잡1·제19호)
    # Kept through Era 2 (1916 plan) and Era 3 (1936 Daegyeongseong Sheet 5), except 1908-only structures and kitchen_1908 (rebuilt in Era 3)
    era1_orig = [
        ("pharm_1908", "대한의원 약국 (28×35척)", [[-2.99, -20.54], [5.28, -20.47], [5.22, -12.48], [-3.05, -12.55]], 5.6, (1, 2, 3), None, None),
        ("ward_w1", "서 제1호 병실", [[-35.95, -29.25], [-11.83, -29.27], [-11.83, -38.80], [-27.72, -38.79], [-27.72, -41.47], [-29.02, -41.47], [-29.02, -38.79], [-39.57, -38.79], [-39.57, -41.39], [-45.13, -41.38], [-45.13, -31.49], [-39.56, -31.49], [-39.57, -35.75], [-35.95, -35.75]], 6.2, (1, 2, 3), [-28.48, -35.36], None),
        ("ward_w2", "서 제2호 병실", [[-36.24, -49.32], [-11.98, -49.33], [-11.99, -58.87], [-27.88, -58.86], [-27.88, -61.55], [-29.18, -61.54], [-29.18, -58.86], [-39.94, -58.85], [-39.94, -59.66], [-43.63, -59.66], [-43.62, -56.05], [-36.24, -56.05]], 6.2, (1, 2, 3), [-27.80, -55.44], None),
        ("ward_w3", "서 제3호 병실 (1등병실)", [[-36.13, -90.23], [-12.15, -90.25], [-12.16, -99.90], [-25.02, -99.89], [-25.02, -102.57], [-26.32, -102.57], [-26.32, -99.89], [-39.90, -99.88], [-39.90, -102.49], [-47.12, -102.49], [-47.12, -92.64], [-39.89, -92.64], [-39.89, -96.86], [-36.14, -96.86]], 6.2, (1, 2, 3), [-29.63, -96.40], None),
        ("ward_e1", "동 제1호 병실", [[13.76, -29.56], [37.58, -29.58], [37.57, -36.09], [41.47, -36.09], [41.48, -31.83], [46.68, -31.84], [46.67, -41.51], [41.47, -41.51], [41.47, -38.97], [29.63, -38.96], [29.63, -41.65], [28.33, -41.65], [28.33, -38.96], [13.75, -38.95]], 6.2, (1, 2, 3), [30.21, -35.60], None),
        ("ward_e2", "동 제2호 병실", [[13.74, -49.80], [37.42, -49.81], [37.42, -56.53], [45.51, -56.54], [45.50, -60.15], [41.31, -60.15], [41.32, -59.35], [29.47, -59.34], [29.47, -62.02], [28.17, -62.02], [28.17, -59.34], [13.74, -59.33]], 6.2, (1, 2, 3), [29.62, -55.91], None),
        ("ward_e3", "동 제3호 병실", [[13.73, -70.02], [37.41, -70.04], [37.40, -76.54], [41.32, -76.54], [41.32, -72.43], [48.53, -72.43], [48.52, -82.18], [41.31, -82.18], [41.32, -79.59], [33.00, -79.58], [32.99, -82.24], [31.69, -82.24], [31.70, -79.58], [13.72, -79.57]], 6.2, (1, 2, 3), [31.12, -76.13], None),
        ("kitchen_1908", "취사장 · 회실", [[-63.30, -37.18], [-52.41, -37.18], [-52.41, -71.71], [-63.30, -71.71]], 5.8, (1, 2), [-57.855, -54.445], None),
        ("iso_1908", "북측 전염병실 (격리병실)", [[-16.36, -131.98], [10.93, -131.99], [10.93, -130.84], [13.55, -130.84], [13.55, -132.00], [17.30, -132.00], [17.30, -140.83], [-20.12, -140.80], [-20.12, -143.66], [-25.31, -143.66], [-25.30, -133.70], [-20.11, -133.71], [-20.12, -139.04], [-19.26, -139.04], [-19.26, -134.00], [-17.53, -134.00], [-17.53, -139.04], [-16.36, -139.04]], 6.2, (1, 2, 3), [-4.005, -137.25], None),
        ("corridor_w", "서쪽 연결복도", [[-11.87, -12.27], [-9.20, -12.27], [-9.20, -43.43], [-6.63, -43.43], [-6.63, -44.81], [-9.20, -44.81], [-9.20, -99.90], [-11.87, -99.90]], 4.2, (1, 2, 3), [-10.535, -56.085], None),
        ("corridor_e", "동쪽 연결복도", [[10.82, -12.27], [13.77, -12.27], [13.77, -79.43], [10.82, -79.43], [10.82, -44.81], [8.24, -44.81], [8.24, -43.43], [10.82, -43.43]], 4.2, (1, 2, 3), [12.295, -45.85], None),
        ("corridor_kitchen_1908", "취사장 연결복도 (1908 원위치)", [[-52.45, -69.95], [-11.85, -69.95], [-11.85, -71.74], [-52.45, -71.74]], 4.0, (1,), [-32.15, -70.845], None),
        ("daehan_main_side_ramps_1908", "대한의원 본관 좌우 측면 부출입구 경사로", [[-26.11, -4.41], [-21.78, -4.41], [-21.78, -6.46], [-26.11, -6.46]], 1.5, (1,), [1.01, -5.435], [[[-26.11, -4.41], [-21.78, -4.41], [-21.78, -6.46], [-26.11, -6.46]], [[23.85, -4.41], [28.13, -4.41], [28.13, -6.46], [23.85, -6.46]]]),
    ]
    daehan_main_gy = sample_dem(0.0, 0.0)
    for bid, nm, poly, h, ers, m1_center, wgs in era1_orig:
        enames = {"era1": nm}
        if bid == "corridor_w":
            enames["era1"] = "서쪽 연결복도 (당시 표기: 장랑하 · 2002 보고서: 회랑)"
        elif bid == "corridor_e":
            enames["era1"] = "동쪽 연결복도 (당시 표기: 장랑하 · 2002 보고서: 회랑)"
        elif bid == "corridor_kitchen_1908":
            enames["era1"] = "취사장 연결복도 (1908 원위치 · 당시 표기: 도랑하)"
        if 2 in ers:
            enames["era2"] = f"{nm} (총독부의원기)"
        if 3 in ers:
            enames["era3"] = f"{nm} (경성제대 부속의원기)"
        rec_e1 = make_bldg(
            bid, nm, poly, h=h, wall="#c98068", roof_type="hip", roof_color="#4b4d52",
            eras=ers, category="demolished", levels=1, wings=wgs,
            source="report3 p-188·p-190·p-191·p-193·p-194 1908 배치도·개원사진첩, 국가기록원 제19호·병1·병17·잡1·本53, 1916 부지평면도 54-3, 1936 대경성정도 제5호",
            era_names=enames,
            note=("1908년 대한의원 창건 때의 복도를 실측 자료에 맞추어 만든 모형이다. 당시 도면은 도랑하[渡廊下], 2002 실측조사보고서는 회랑으로 적었다." if bid == "corridor_kitchen_1908" else ("1908년 창건 뒤 총독부의원·부속의원 시기에도 쓰였고 병원 현대화 전후에 철거되었다. (당시 사진첩·도면 표기: 장랑하[長廊下], 2002 실측조사보고서 표기: 회랑)" if bid in ("corridor_w", "corridor_e") else ("1908년 대한의원 창건 때의 모습을 실측 자료에 맞추었다." if ers == (1,) else "1908년 창건 뒤 총독부의원·부속의원 시기에도 쓰였고 병원 현대화 전후에 철거되었다.")))
        )
        if m1_center is not None:
            rec_e1["center"] = [m1_center[0], m1_center[1]]
            rec_e1["groundY"] = daehan_main_gy if bid == "daehan_main_side_ramps_1908" else sample_dem(m1_center[0], m1_center[1])
        if bid == "daehan_main_side_ramps_1908":
            all_ramp_pts = [pt for wing in wgs for pt in wing]
            rec_e1["area"] = 17.7
            rec_e1["minGroundY"] = min(sample_dem(p[0], p[1]) for p in all_ramp_pts)
            rec_e1["maxGroundY"] = max(sample_dem(p[0], p[1]) for p in all_ramp_pts)
        buildings.append(rec_e1)

    # Yonghuijeon Shrine compound (Era 1-2: 1900~late 1920s, demolished for Keijo Imperial Univ. Medical Faculty)
    buildings.append(make_bldg(
        "yonghuijeon_main", "영희전 정전 (永禧殿, 구 경모궁 북측 능선)", shift_poly(rect_to_poly(-18.0, 32.0, -256.0, -226.0), 29.0, 15.0),
        h=8.0, wall="#b8986c", roof_type="gable", roof_color="#343638",
        eras=(1, 2), category="palace", levels=1,
        era_names={"era1": "영희전 정전 (1900 이건)", "era2": "영희전 일곽 (1920년대 후반 철거 전)"},
        source="1916 총독부의원부지평면도 54-3, 1922 경성도 (표고 47.7m 대지)",
        note="1916년 및 1922년 지형도에 확인되는 북측 어진 봉안 사당 정전"
    ))
    yonghuijeon_sub = [
        ("yonghuijeon_annex_n1", "영희전 북측 재실 서채", [[52.0, -271.0], [67.0, -275.0], [70.0, -265.0], [55.0, -261.0]], 5.2, None),
        ("yonghuijeon_annex_n2", "영희전 북측 재실 동채", [[74.0, -277.0], [89.0, -281.0], [92.0, -270.0], [77.0, -266.0]], 5.2, None),
        ("yonghuijeon_guard_ne", "영희전 동북측 수직사", [[121.0, -269.0], [139.0, -271.0], [140.0, -254.0], [131.0, -253.0], [130.0, -262.0], [122.0, -261.0]], 4.8,
         [[[121.0, -269.0], [139.0, -271.0], [139.5, -262.0], [121.5, -260.5]], [[130.0, -269.5], [139.0, -270.5], [140.0, -254.0], [131.0, -253.0]]]),
        ("yonghuijeon_guard_s", "함춘문 남측 수직사", [[94.0, -210.0], [108.0, -212.0], [111.0, -190.0], [98.0, -188.0]], 4.8, None),
        ("yonghuijeon_east_gate", "영희전 동측 외대문 (大門)", [[151.0, -239.0], [158.0, -239.0], [158.0, -225.0], [151.0, -225.0]], 4.6, None),
    ]
    for bid, nm, poly, h, wgs in yonghuijeon_sub:
        buildings.append(make_bldg(
            bid, nm, poly, h=h, wall="#b8986c", roof_type="gable", roof_color="#343638",
            eras=(1, 2), category="palace", levels=1, wings=wgs,
            era_names={"era1": nm, "era2": f"{nm} (1920년대 후반 철거)"},
            source="1916 총독부의원부지평면도 54-3 실측",
        ))

    # ── Era 2: 1910–1923 조선총독부의원 확장기 (1916 총독부의원부지평면도 54-3 & 1922 경성도 실측) ──
    buildings.append(make_bldg(
        "annex_west", "서쪽 날개채 (1911~1980 철거)",
        # 2026-12-25: 임상강의실·수술실 신축 설계도(nak_0000039437, 1/100)의 평면. 앞의 네모는 강의실이 4.4m 북쪽에 있었음
        [[-54.58, 4.27], [-52.44, 6.05], [-43.89, 6.05], [-41.75, 4.27], [-41.75, 2.67], [-38.37, 2.67], [-38.37, 5.55], [-36.6, 7.26], [-34.0, 7.26], [-32.23, 5.55], [-32.23, 2.67], [-29.79, 2.67], [-29.79, -4.19], [-22.1, -4.19], [-22.1, -7.12], [-29.63, -7.12], [-29.63, -20.13], [-36.99, -20.13], [-36.99, -7.12], [-43.85, -7.12], [-43.85, -4.25], [-52.44, -4.25], [-54.58, -2.47]],
        h=7.3, wall="#c66b52", roof_type="hip", roof_color="#3c3d40",
        eras=(2, 3), category="demolished", levels=2,
        era_names={
            "era2": "조선총독부의원 서쪽 날개채 (1911 증축)",
            "era3": "경성제대 부속의원 서쪽 날개채",
        },
        source="국가기록원 임상강의실·수술실 신축 설계도(nak_0000039437·0000039761·0000038113·0000040066·0000037714), 조선총독부의원 부지급부근평면도 1:600(nak_0000039947), 1913·1916·1921·1923년 사진. 평면 윤곽은 설계도 nak_0000039437의 벽선",
    ))

    # 1910–1912 Expanded Rear Wards (filling the 5+5 ward grid on 1916 Site Plan 54-3 & 1936 Sheet 5)
    era2_expanded_wards = [
        ("ward_w_1911_3", "서 제4호 증축병실 (서3열, 1910.11 신축)", [[-44.8, -79.4], [-12.8, -79.6], [-12.7, -69.8], [-44.7, -69.6]], 6.2, (2, 3), None, None),
        ("ward_w_1911_5", "서 제5호 증축병실 (서5열, 1910.11 신축)", [[-43.5, -118.8], [-13.0, -119.0], [-12.9, -109.2], [-43.4, -109.0]], 6.2, (2, 3), None, None),
        ("ward_e_1911_4", "동 제4호 증축병실 (동4열, 1911.3 준공)", [[11.2, -99.5], [40.6, -99.7], [40.7, -89.9], [11.3, -89.7]], 6.2, (2, 3), None, None),
        ("ward_e_1912_5", "동 제5호 증축병실 (동5열, 1912 증축)", [[10.8, -119.4], [40.4, -119.6], [40.5, -109.8], [10.9, -109.6]], 6.2, (2, 3), None, None),
        ("corridor_w_ext_1916", "서쪽 북단 연결복도", [[-12.53, -131.98], [-9.86, -131.98], [-9.20, -99.90], [-11.87, -99.90]], 4.2, (2, 3), None, {
            "era2": "서쪽 북단 연결복도 (총독부의원기 · 당시 표기: 장랑하 연장)",
            "era3": "서쪽 북단 연결복도 (경성제대 부속의원기)",
        }),
        ("corridor_e_ext_1916", "동쪽 북단 연결복도", [[9.82, -132.00], [12.77, -132.00], [13.77, -79.43], [10.82, -79.43]], 4.2, (2, 3), None, {
            "era2": "동쪽 북단 연결복도 (총독부의원기 · 당시 표기: 장랑하 연장)",
            "era3": "동쪽 북단 연결복도 (경성제대 부속의원기)",
        }),
        ("corridor_x_mid_1916", "병동 중앙 동서 횡단복도", [[-9.24, -76.81], [0.13, -76.81], [0.13, -74.20], [1.42, -74.20], [1.42, -76.81], [10.82, -76.81], [10.82, -79.43], [1.42, -79.43], [1.42, -82.01], [0.13, -82.01], [0.13, -79.43], [-9.24, -79.43]], 4.2, (1, 2, 3), [0.79, -78.12], {
            "era1": "병동 중앙 동서 횡단복도 (당시 표기: 랑하 · 2002 보고서: 회랑)",
            "era2": "병동 중앙 동서 횡단복도 (총독부의원기)",
            "era3": "병동 중앙 동서 횡단복도 (경성제대 부속의원기)",
        }),
        ("corridor_x_north_1916", "병동 북쪽 동서 횡단복도", [[-10.5, -119.0], [9.5, -119.1], [9.5, -116.0], [-10.5, -115.9]], 4.2, (2, 3), None, {
            "era2": "병동 북쪽 동서 횡단복도 (총독부의원기)",
            "era3": "병동 북쪽 동서 횡단복도 (경성제대 부속의원기)",
        }),
        ("corridor_kitchen_1916", "취사장 연결복도 (1910 이설)", [[-52.6, -64.4], [-12.8, -64.6], [-12.8, -61.6], [-52.6, -61.4]], 4.0, (2,), None, {
            "era2": "취사장 연결복도 (1910 남쪽 이설 · 당시 표기: 도랑하)",
        }),
        ("ward_aux_se_1916", "본관 동북측 소사실 · 탕비소 · 공중변소", [[13.75, -15.98], [21.86, -15.99], [21.85, -19.61], [24.58, -19.61], [24.59, -17.75], [23.88, -17.75], [23.88, -15.15], [30.80, -15.15], [30.80, -17.75], [26.33, -17.75], [26.33, -21.36], [13.75, -21.36]], 4.6, (1, 2, 3), [22.275, -18.255], {
            "era1": "소사실 · 탕비소 · 변소 (본관 동북측 부속가)",
            "era2": "본관 동북측 소사실 · 공중변소 (총독부의원기)",
            "era3": "본관 동북측 부속사 · 공중변소 (경성제대 부속의원기)",
        }),
        ("ward_aux_ne_1916", "북측 격리병실 동편 소독실", [[26.0, -136.5], [35.5, -136.5], [35.5, -129.0], [26.0, -129.0]], 5.2, (2,), None, None),
        ("kitchen_coal_1916", "취사장 서측 석탄·보일러고", [[-77.2, -63.0], [-72.0, -63.0], [-72.0, -55.0], [-77.2, -55.0]], 5.0, (2,), None, None),
    ]
    for bid, nm, poly, h, ers, m1_center, custom_enames in era2_expanded_wards:
        rec_e2 = make_bldg(
            bid, nm, poly, h=h, wall="#c98068", roof_type="hip", roof_color="#4b4d52",
            eras=ers, category="demolished", levels=1, era_names=custom_enames,
            source="report3 p-188·p-194 1908 배치도, 국가기록원 제19호·병17·本53, 1916 총독부의원부지평면도 54-3, report3 p.62 표2.2 건축일지" if 1 in ers else "1916 총독부의원부지평면도 54-3, report3 p.62 표2.2 건축일지",
        )
        if m1_center is not None:
            rec_e2["center"] = [m1_center[0], m1_center[1]]
            rec_e2["groundY"] = sample_dem(m1_center[0], m1_center[1])
        buildings.append(rec_e2)

    # Major 1911–1916 Independent Hospital Complexes on 1916 Site Plan 54-3
    buildings.append(make_bldg(
        "nurses_dorm_1911", "조선총독부의원 간호부기숙사 (看護婦寄宿舎, 1911.12 신축)",
        [[78.5, 42.5], [128.5, 5.5], [135.5, 14.8], [85.5, 51.8]],
        h=7.8, wall="#c66b52", roof_type="hip", roof_color="#46494f",
        eras=(2, 3), category="demolished", levels=2,
        era_names={
            "era2": "조선총독부의원 간호부기숙사 (1911.12 신축)",
            "era3": "경성제대 부속의원 간호부기숙사 구관 (1911~해방 후 존치)",
        },
        source="1916 총독부의원부지평면도 54-3 ('看護婦寄宿舎'), report3 그림 3.2 및 1946 AMS L951",
        note="본관 동남측 축대 위에 건립된 간호부기숙사 본채로 1930년대 동남편 신관 증축 후에도 함께 존치"
    ))
    buildings.append(make_bldg(
        "inf_ward_ne_1911", "동북측 제7호 전염병동 (1911.3 준공)",
        [[64.5, -154.0], [111.5, -165.0], [114.0, -155.0], [67.0, -144.0]],
        h=6.2, wall="#c98068", roof_type="hip", roof_color="#4b4d52",
        eras=(2,), category="demolished", levels=1,
        source="1916 총독부의원부지평면도 54-3, report3 p.62 표2.2 (1911.3 동측 제7호 전염병동 준공)",
    ))
    buildings.append(make_bldg(
        "psych_ward_1913", "제생원 정신병실 · 동 제8호 병실 (精神病室, 1913~1926)",
        [[176.0, -232.0], [217.0, -227.0], [214.0, -206.0], [173.0, -211.0]],
        h=7.2, wall="#c66b52", roof_type="hip", roof_color="#46494f",
        eras=(2,), category="demolished", levels=1,
        era_names={"era2": "제생원 정신병실 → 총독부의원 동 제8호 병실 (1913~1926)"},
        source="1916 총독부의원부지평면도 54-3 ('精神病室'), report3 p.58·62",
        note="1913년 부설 정신병동, 1926년 경성제대 의학부 본관 착공으로 철거 후 1927년 서북측 신축 이전"
    ))
    era2_east_west_aux = [
        ("psych_aux_n_1913", "정신병실 북서 부속사", [[164.5, -258.0], [177.5, -257.5], [177.2, -250.5], [164.2, -251.0]], 5.2, (2,)),
        ("psych_aux_e1_1913", "정신병실 동측 도로변 부속사 1", [[239.0, -250.0], [255.0, -249.0], [254.5, -239.5], [238.5, -240.5]], 5.4, (2,)),
        ("psych_aux_e2_1913", "정신병실 동측 도로변 부속사 2", [[240.0, -191.0], [259.0, -190.5], [258.8, -179.0], [239.8, -179.5]], 5.4, (2,)),
        ("psych_aux_e3_1913", "정신병실 동측 도로변 작업실", [[238.0, -148.0], [259.0, -147.5], [258.8, -128.0], [237.8, -128.5]], 5.6, (2,)),
        ("morgue_1916", "시실 (屍室 · 영안실)", [[-198.5, -142.0], [-189.0, -143.5], [-187.5, -132.5], [-197.0, -131.0]], 5.0, (2, 3)),
        ("autopsy_1916", "해부실 (解剖室)", [[-195.5, -78.0], [-177.5, -80.5], [-174.0, -55.5], [-192.0, -53.0]], 5.8, (2,)),
        ("west_ward_aux1_1916", "서측 담장변 소독실", [[-190.0, -34.0], [-179.0, -35.5], [-177.5, -26.5], [-188.5, -25.0]], 4.8, (2,)),
        ("west_ward_aux2_1916", "서측 사면 격리처치실", [[-157.0, -31.0], [-144.5, -34.0], [-142.0, -23.0], [-154.5, -20.0]], 5.2, (2, 3)),
        ("west_ward_aux3_1916", "서측 중턱 부속실", [[-115.0, -25.0], [-107.5, -26.0], [-106.0, -13.5], [-113.5, -12.5]], 5.0, (2, 3)),
        ("west_boiler_main_1916", "서측 기관실 · 보일러동", [[-166.0, -11.0], [-139.0, -16.0], [-136.5, -3.5], [-163.5, 1.5]], 6.4, (2,)),
        ("west_clinic_spine_1916", "서측 시료진찰 · 처치동", [[-138.83, 22.73], [-129.51, 55.43], [-142.97, 59.27], [-152.29, 26.57]], 6.0, (2,)),
        ("west_clinic_w1_1916", "서측 분병실 1호", [[-182.0, -9.14], [-168.57, -10.71], [-167.0, -4.29], [-179.64, -0.86]], 5.4, (2,)),
        ("west_clinic_w2_1916", "서측 분병실 2호", [[-182.0, 14.43], [-165.57, 10.36], [-163.57, 18.21], [-179.86, 22.5]], 5.4, (2,)),
        ("west_clinic_w3_1916", "서측 분병실 3호", [[-178.0, 25.36], [-160.86, 20.86], [-159.29, 28.93], [-175.86, 33.57]], 5.4, (2,)),
        ("west_clinic_e1_1916", "서측 내측 진찰실", [[-127.5, 37.14], [-132.29, 12.14], [-136.07, 11.07], [-131.07, 37.71]], 5.5, (2,)),
        ("west_clinic_s1_1916", "서측 남단 부속병실", [[-138.6, 60.2], [-133, 59], [-131.5, 62], [-126, 60.8], [-125.5, 59], [-117.6, 57], [-116.5, 61], [-119.5, 62], [-119.6, 64], [-124.5, 65.3], [-125, 63.8], [-130, 65.3], [-136.8, 67.2]], 5.6, (2,)),
        ("official_res_1", "총독부의원 원장·의관 관사 1호", [[-82.0, 152.0], [-64.0, 151.0], [-63.0, 171.0], [-81.0, 172.0]], 6.4, (2, 3)),
        ("official_res_2", "총독부의원 관사 2호", [[-151.0, 158.0], [-139.0, 157.0], [-138.0, 171.0], [-150.0, 172.0]], 5.6, (2, 3)),
        ("official_res_3", "총독부의원 관사 3호", [[-149.0, 174.0], [-136.0, 173.0], [-135.0, 185.0], [-148.0, 186.0]], 5.6, (2, 3)),
        ("official_res_4", "총독부의원 관사 4호", [[-124.0, 182.0], [-110.0, 181.0], [-109.0, 191.0], [-123.0, 192.0]], 5.6, (2, 3)),
    ]
    for bid, nm, poly, h, ers in era2_east_west_aux:
        buildings.append(make_bldg(
            bid, nm, poly, h=h, wall="#c98068", roof_type="hip", roof_color="#4b4d52",
            eras=ers, category="demolished", levels=1,
            source="1916 총독부의원부지평면도 54-3 실측",
        ))

    buildings.append(make_bldg(
        "charity_ward_sw_1916", "남서측 시료병실 · 분병실 본동 (病室)",
        [[-154.4, 85.2], [-146.7, 83.2], [-146.4, 84.8], [-105, 72.8], [-105, 71.1], [-98, 69.1], [-94.6, 81.9], [-101.2, 84.0], [-102, 82.6], [-143.3, 94.2], [-143.3, 95.6], [-150.4, 97.8]],
        h=6.8, wall="#c66b52", roof_type="hip", roof_color="#46494f",
        eras=(2,), category="demolished", levels=1,
        source="1916 총독부의원부지평면도 54-3 ('病室')",
        note="남서측 창경원 경계 연접 H자형 대형 분병실·시료병실"
    ))

    # Keijo Medical College (경성의학전문학교 연건동 남동교사, 1916~1946: Era 2 & Era 3)
    keijo_med_h_poly = shift_poly([
        [152.0, 76.0], [170.0, 76.0], [170.0, 108.0], [202.0, 108.0],
        [202.0, 76.0], [220.0, 76.0], [220.0, 152.0], [202.0, 152.0],
        [202.0, 122.0], [170.0, 122.0], [170.0, 152.0], [152.0, 152.0]
    ], 30.0, 20.0)
    buildings.append(make_bldg(
        "keijo_med_1916_old", "경성의학전문학교 본교사 (연건동 28 남동교사)", keijo_med_h_poly,
        h=10.8, wall="#b88469", roof_type="hip", roof_color="#46494f",
        eras=(2, 3), category="demolished", levels=2,
        era_names={
            "era2": "경성의학전문학교 본교사 (1916 승격)",
            "era3": "경성의학전문학교 연건정 본교사 (1916~1946)",
        },
        source="1916 부지평면도 54-3, 1936 대경성정도 제5호, 1946 AMS L951",
    ))
    buildings.append(make_bldg(
        "keijo_med_1916_annex_n", "경성의학전문학교 북측 실습동",
        [[206.0, 80.0], [234.0, 78.5], [234.8, 91.5], [206.8, 93.0]],
        h=7.2, wall="#b88469", roof_type="hip", roof_color="#46494f",
        eras=(2, 3), category="demolished", levels=1,
        source="1916 부지평면도 54-3 및 1936 대경성정도 제5호",
    ))
    buildings.append(make_bldg(
        "keijo_med_1916_south", "경성의학전문학교 남관 · 강의동",
        [[193.0, 167.0], [235.0, 165.0], [235.6, 178.5], [193.6, 180.5]],
        h=8.4, wall="#b88469", roof_type="hip", roof_color="#46494f",
        eras=(2, 3), category="demolished", levels=2,
        source="1916 부지평면도 54-3, 1936 대경성정도 제5호, 1946 AMS L951",
    ))
    buildings.append(make_bldg(
        "keijo_med_1916_sw", "경성의학전문학교 남서 부속실",
        [[176.5, 187.0], [189.0, 186.5], [189.5, 200.5], [177.0, 201.0]],
        h=6.0, wall="#b88469", roof_type="hip", roof_color="#46494f",
        eras=(2, 3), category="demolished", levels=1,
        source="1936 대경성정도 제5호 실측",
    ))

    # Keijo Higher Technical School & Central Testing Laboratory (경성고등공업학교·중앙시험소, 1912~1945: Era 2 & Era 3)
    kth_buildings = [
        ("kth_north_row1", "경성고등공업학교 북측 실습실 1", [[284.0, -90.0], [299.0, -91.0], [300.0, -82.0], [285.0, -81.0]], 6.4, None),
        ("kth_north_row2", "경성고등공업학교 북측 실습실 2", [[309.0, -91.0], [324.0, -92.0], [325.0, -83.0], [310.0, -82.0]], 6.4, None),
        ("kth_north_row3", "경성고등공업학교 북측 실습실 3", [[336.0, -92.0], [349.0, -93.0], [350.0, -84.0], [337.0, -83.0]], 6.4, None),
        ("kth_north_row4", "경성고등공업학교 북측 실습실 4", [[363.0, -94.0], [381.0, -95.0], [382.0, -86.0], [364.0, -85.0]], 6.4, None),
        ("kth_mid_lab1", "경성고등공업학교 중앙 분석실", [[352.0, -67.0], [364.0, -68.0], [365.0, -59.0], [353.0, -58.0]], 6.8, None),
        ("kth_mid_lab2", "경성고등공업학교 동북 실습실", [[388.0, -62.0], [404.0, -63.0], [405.0, -54.0], [389.0, -53.0]], 6.8, None),
        ("kth_west_long", "경성고등공업학교 서측 본실습동", [[285.0, -70.0], [296.0, -72.0], [303.0, -29.0], [292.0, -27.0]], 8.2, None),
        ("kth_north_hall", "경성고등공업학교 북측 강의동", [[302.0, -66.0], [331.0, -69.0], [332.0, -58.0], [303.0, -55.0]], 8.4, None),
        ("kth_main_h_west", "경성고등공업학교 서측 H자 본교사",
         [[296.0, -7.0], [313.0, -9.0], [316.0, 12.0], [329.0, 10.0], [324.0, -25.0], [337.0, -27.0], [338.0, 36.0], [326.0, 38.0], [324.0, 21.0], [317.0, 22.0], [319.0, 32.0], [302.0, 34.0]],
         9.6,
         [[[296.0, -7.0], [313.0, -9.0], [319.0, 32.0], [302.0, 34.0]],
          [[324.0, -25.0], [337.0, -27.0], [338.0, 36.0], [326.0, 38.0]],
          [[313.0, 12.0], [329.0, 10.0], [330.0, 21.0], [314.0, 23.0]]]),
        ("kth_north_east_wing", "경성고등공업학교 동북 실험동",
         [[351.0, -46.0], [374.0, -49.0], [376.0, -38.0], [364.0, -36.0], [367.0, -8.0], [354.0, -7.0]],
         8.8,
         [[[351.0, -46.0], [374.0, -49.0], [376.0, -38.0], [352.5, -35.0]],
          [[351.5, -45.0], [364.0, -46.5], [367.0, -8.0], [354.0, -7.0]]]),
        ("kth_south_east_wing", "경성고등공업학교 동남 기계공장동", [[365.0, 18.0], [394.0, 15.0], [397.0, 34.0], [367.0, 37.0]], 8.6, None),
        ("kth_east_workshop1", "경성고등공업학교 동측 제1실습장", [[378.0, -55.0], [388.0, -57.0], [392.0, -35.0], [382.0, -33.0]], 7.8, None),
        ("kth_east_workshop2", "경성고등공업학교 동측 제2실습장", [[394.0, -33.0], [405.0, -35.0], [412.0, 13.0], [398.0, 15.0]], 8.0, None),
        ("central_lab_w", "총독부 중앙시험소 서관 (中央試驗所)",
         [[302.0, 57.0], [311.0, 57.0], [311.0, 76.0], [320.0, 76.0], [320.0, 85.0], [302.0, 85.0]],
         8.8,
         [[[302.0, 57.0], [311.0, 57.0], [311.0, 85.0], [302.0, 85.0]],
          [[302.0, 76.0], [320.0, 76.0], [320.0, 85.0], [302.0, 85.0]]]),
        ("central_lab_e", "총독부 중앙시험소 본관 (中央試驗所)",
         [[354.0, 54.0], [370.0, 53.0], [370.0, 61.0], [363.0, 61.0], [364.0, 69.0], [371.0, 69.0], [371.0, 76.0], [355.0, 77.0]],
         9.0,
         [[[354.0, 54.0], [363.5, 53.5], [364.5, 76.5], [355.0, 77.0]],
          [[354.0, 54.0], [370.0, 53.0], [370.0, 61.0], [354.5, 61.5]],
          [[355.0, 69.0], [371.0, 69.0], [371.0, 76.0], [355.0, 77.0]]]),
    ]
    for bid, nm, poly, h, wgs in kth_buildings:
        buildings.append(make_bldg(
            bid, nm, poly, h=h, wall="#b88469", roof_type="hip", roof_color="#46494f",
            eras=(2, 3), category="demolished", levels=2, wings=wgs,
            source="1922 경성도 ('工業傳習所·工業專門學校·中央試驗所'), 1936 대경성정도 제5호",
        ))

    # ── Era 3: 1924–1945 경성제국대학 의학부 · 부속의원 및 동숭동 대학본부 (1936 대경성정도 제5호 & report3 그림 2.3·3.2) ──
    outpatient_e_poly = shift_poly([
        [-94.0, -24.0], [-58.0, -24.0], [-58.0, -14.0], [-78.0, -14.0],
        [-78.0, -5.0], [-56.0, -5.0], [-56.0, 5.0], [-78.0, 5.0],
        [-78.0, 14.0], [-58.0, 14.0], [-58.0, 24.0], [-94.0, 24.0]
    ], 24.0, 35.0)
    buildings.append(make_bldg(
        "outpatient_1924", "구 외래진료소 (外來本館, 1924 완공)", outpatient_e_poly,
        h=11.0, wall="#b8987e", roof_type="hip", roof_color="#46494f",
        eras=(3,), category="demolished", levels=3,
        era_names={"era3": "총독부의원·경성제대 부속의원 외래본관 (1924 완공, E자형)"},
        source="1936 대경성정도 제5호, report3 p.62 표2.2 (1924.2 보통 외래진료소 완공) 및 그림 3.2",
        note="1921년 착공·1924년 2월 완공된 본관 남서측 대형 E자형 적벽돌 외래진료소"
    ))
    buildings.append(make_bldg(
        "keijo_hosp_surg_1930", "경성제대 부속의원 수술실 · 외과처치병동 (手術室)",
        [[-75.5, -45.5], [-45.5, -45.5], [-45.5, -31.5], [-60.5, -31.5], [-60.5, -24.5], [-45.5, -24.5], [-45.5, -13.5], [-60.5, -13.5], [-60.5, 9.5], [-75.5, 9.5]],
        h=10.4, wall="#b88469", roof_type="hip", roof_color="#46494f",
        eras=(3,), category="demolished", levels=2,
        source="1936 대경성정도 제5호 ('大學病院'), report3 p.72 그림 3.2 ('手術室') 및 p.66 사진 2.4",
        note="외래본관 북측과 본관 서측을 잇는 2층 병동으로, 가운데에 안마당이 있고 외과와 수술실이 함께 들어 있었다."
    ))
    buildings.append(make_bldg(
        "keijo_kitchen_1930", "경성제대 부속의원 개축 취사장 · 식당",
        [[-51.5, -67.5], [-37.0, -67.5], [-37.0, -52.5], [-51.5, -52.5]],
        h=7.8, wall="#b88469", roof_type="hip", roof_color="#46494f",
        eras=(3,), category="demolished", levels=2,
        source="1936 대경성정도 제5호, report3 그림 3.2 ('炊事場·食堂')",
    ))
    buildings.append(make_bldg(
        "outpatient_rc_1932", "부속의원 동남 신관 · 경성의전 외래진료동 (1932 완공)",
        [[92.0, 57.5], [140.0, 21.5], [148.5, 32.8], [100.5, 68.8]],
        h=11.4, wall="#c8bfa8", roof_type="flat", roof_color="#3f4246",
        eras=(3,), category="demolished", levels=3,
        era_names={"era3": "부속의원 동남 신관 · 경성의전 철근 3층 외래진료소 (1932.12 완공)"},
        source="report3 p.62 표2.2 (1932.12.15 완공), p.72 그림 3.2 (동남 축대 신축동)",
        note="구 간호부기숙사 본채 동남편에 평행 배치된 1932년 철근콘크리트 3층 신축동"
    ))
    buildings.append(make_bldg(
        "keijo_psych_1927", "경성제대 부속의원 신축 정신병동 (1927.4 준공)",
        [[-109.0, -172.0], [-78.0, -182.0], [-74.5, -171.5], [-86.0, -167.5], [-79.0, -147.0], [-69.0, -150.5], [-65.0, -139.0], [-109.0, -124.5], [-113.0, -136.0], [-93.5, -142.5], [-100.5, -163.0], [-105.5, -161.5]],
        h=8.4, wall="#b88469", roof_type="hip", roof_color="#46494f",
        eras=(3,), category="demolished", levels=2,
        source="1936 대경성정도 제5호, report3 p.62 표2.2 (1927.4 새 정신병동 신축) 및 그림 3.2",
        note="의학부 본관 신축으로 철거된 구 제생원 정신병실을 대체해 서북측 구릉에 신축한 병동이다."
    ))
    buildings.append(make_bldg(
        "charity_ward_1930s", "경성제대 부속의원 남서 시료병실 · 분병실",
        [[-146.91, 84.01], [-104.99, 72.05], [-101.81, 83.21], [-143.73, 95.17]],
        h=7.2, wall="#c66b52", roof_type="hip", roof_color="#46494f",
        eras=(3,), category="demolished", levels=1,
        source="1936 대경성정도 제5호 및 report3 그림 3.2 ('病室·施療外來')",
    ))
    era3_hosp_aux = [
        ("keijo_res_e1_1929", "부속의원 동측 임상연구동 (研究室, 1929 준공)", [[79.0, -61.5], [102.5, -77.0], [108.5, -68.0], [85.0, -52.5]], 8.6, 2, "#8c765c", "hip"),
        ("keijo_animal_1930", "부속의원 동물실 (動物室)", [[89.23, -10.83], [104.74, -10.85], [104.44, -13.84], [109.79, -16.44], [112.01, -14.39], [121.57, -26.51], [124.58, -24.14], [122.51, -21.83], [123.16, -20.49], [120.7, -19.29], [121.31, -18.05], [118.82, -16.84], [119.39, -15.67], [116.95, -14.48], [117.52, -13.31], [115.09, -12.12], [114.48, -11.39], [115.17, -9.98], [112.29, -8.58], [111.07, -6.91], [109.05, -7.0], [106.14, -5.59], [105.46, -6.99], [104.48, -7.04], [101.97, -5.82], [101.38, -7.04], [98.91, -5.84], [98.34, -7.01], [95.88, -5.81], [95.22, -7.17], [92.83, -6.0], [92.21, -7.27], [89.14, -7.25]], 4.2, 1, "#c66b52", "flat"),
        ("pathology_lab_1919", "총독부의원 병리연구실 (病理硏究室)", [[56.46, -15.87], [78.46, -15.87], [78.46, 1.57], [56.46, 1.57]], 15.1, 2, "#c66b52", "hip"),
        ("keijo_inf_ne_1931", "부속의원 북동 전염병실 (1931.12 준공)", [[59.0, -166.0], [90.5, -169.0], [91.8, -157.0], [60.3, -154.0]], 6.4, 1, "#c98068", "hip"),
        ("keijo_inf_w_1931", "부속의원 서북 전염병실 (傳染病室)", [[-166.0, -155.0], [-124.0, -151.0], [-125.0, -141.0], [-167.0, -145.0]], 6.4, 1, "#c98068", "hip"),
        ("west_aux1_1936", "부속의원 서측 부속처치실 1", [[-115.0, -40.0], [-106.0, -41.0], [-105.0, -32.0], [-114.0, -31.0]], 5.2, 1, "#c98068", "hip"),
        ("west_aux2_1936", "부속의원 서측 부속병실 2", [[-165.0, -13.0], [-150.0, -16.0], [-148.0, -6.0], [-163.0, -3.0]], 5.6, 1, "#c98068", "hip"),
        ("west_aux3_1936", "부속의원 서측 부속병실 3", [[-140.0, -17.0], [-125.0, -20.0], [-123.0, -10.0], [-138.0, -7.0]], 5.6, 1, "#c98068", "hip"),
        ("west_boiler_1936", "부속의원 서측 기관실 · 보일러동", [[-119.0, -2.0], [-107.0, -4.0], [-103.0, 21.0], [-115.0, 23.0]], 6.8, 1, "#b88469", "hip"),
    ]
    for bid, nm, poly, h, lv, wl, rf in era3_hosp_aux:
        buildings.append(make_bldg(
            bid, nm, poly, h=h, wall=wl, roof_type=rf, roof_color="#4b4d52",
            eras=(3,), category="demolished", levels=lv,
            source={"pathology_lab_1919": "국가기록원 「總督府醫院病理硏究室新築設計圖」(1919.7, nak_0000040420·38070·38071·38072), 자리는 같은 설계도의 배치도(nak_0000039423, 1/600)를 동쪽 날개채 실측 모서리에 맞춤, report3 72쪽 그림3.2 「硏究室」. 평면 윤곽은 설계도의 벽선", "keijo_animal_1930": "국가기록원 「京城帝國大學醫學部附屬醫院動物室新築其他工事設計圖」(1930, nak_0000022150), 자리는 report3 72쪽 그림3.2 「動物舎」. 평면 윤곽은 설계도 평면도의 바깥 벽선"}.get(bid, "1936 대경성정도 제5호 및 report3 그림 3.2"),
        ))

    # Keijo Imperial University Medical Faculty (경성제국대학 의학부 본관 및 배후 기초교실 일곽, 1926~)
    buildings.append(make_bldg(
        "keijo_med_main", "의과대학행정관 (1926 경성제대 의학부 본관)",
        med_admin_osm or [[184.5, -272.7], [184.2, -194.6], [165.1, -195.3], [165.4, -273.1]],
        h=14.09, wall="#786650", roof_type="flat", roof_color="#4f4d48",
        eras=(3, 4, 5, 6, 7), category="heritage", levels=3, osm_id="w415939734",
        era_names={
            "era3": "경성제국대학 의학부 본관 (1926 착공)",
            "era4": "서울대학교 의과대학 본관 (1946–1967)",
            "era5": "서울대학교 의과대학 본관 (1968–1977)",
            "era6": "서울대학교 의과대학 본관",
            "era7": "서울대학교 의과대학 행정관",
        },
        source="OSM w415939734, GBA LoD1 (14.09m), commons/snu_med_main.jpg",
    ))
    buildings.append(make_bldg(
        "keijo_med_west_basic", "경성제대 의학부 기초의학교실 · 합동강의동 (병리·해부·의화학)",
        [[122.0, -271.0], [148.0, -271.0], [148.0, -259.0], [145.0, -259.0], [145.0, -241.0], [164.2, -241.0], [164.2, -229.0], [145.0, -229.0], [145.0, -215.0], [148.0, -215.0], [148.0, -203.0], [123.0, -203.0], [123.0, -215.0], [132.0, -215.0], [132.0, -259.0], [122.0, -259.0]],
        h=12.4, wall="#786650", roof_type="flat", roof_color="#4f4d48",
        eras=(3,), category="demolished", levels=3,
        source="1936 대경성정도 제5호 ('醫科'), report3 p.63·64 그림 2.3",
    ))
    buildings.append(make_bldg(
        "keijo_med_east_quad", "경성제대 의학부 본관 동측 중정익부",
        [[185.2, -271.0], [202.5, -271.0], [202.5, -191.0], [185.2, -191.0], [185.2, -201.0], [193.0, -201.0], [193.0, -226.0], [185.2, -226.0], [185.2, -237.0], [193.0, -237.0], [193.0, -260.0], [185.2, -260.0]],
        h=12.8, wall="#786650", roof_type="flat", roof_color="#4f4d48",
        eras=(3,), category="demolished", levels=3,
        source="1936 대경성정도 제5호 ('醫科' 본관 중정)",
    ))
    buildings.append(make_bldg(
        "keijo_med_north_lab", "경성제대 의학부 북관 (병리·법의·세균학교실 3익동)",
        [[188.0, -372.0], [238.0, -372.0], [238.0, -298.0], [190.0, -298.0], [190.0, -311.0], [224.0, -311.0], [224.0, -329.0], [194.0, -329.0], [194.0, -342.0], [224.0, -342.0], [224.0, -359.0], [188.0, -359.0]],
        h=12.4, wall="#786650", roof_type="flat", roof_color="#3f4246",
        eras=(3,), category="demolished", levels=3,
        source="report3 p.64 그림 2.3 ('京城帝國大學建物配置圖'), 1946 AMS L951 ('Medical College')",
        note="의학부 본관 북편 대학로변에 신축된 ∃자형 3익 3층 기초의학 연구교실"
    ))
    buildings.append(make_bldg(
        "keijo_univ_science_hall", "경성제국대학 동숭동 자연과학관 · 심리학교실",
        [[368.0, -135.0], [435.0, -148.0], [439.0, -132.0], [385.0, -120.0], [389.0, -96.0], [373.0, -93.0]],
        h=12.2, wall="#98826a", roof_type="flat", roof_color="#3f4246",
        eras=(3,), category="demolished", levels=3,
        source="report3 p.64 그림 2.3, 1946 AMS L951, 1968 서울지도 및 1935 항공엽서",
        note="대학본부 남동측에 자리한 L자형 3층 자연과학·심리학 강의연구동"
    ))
    buildings.append(make_bldg(
        "keijo_univ_south_hall", "경성제국대학 동숭동 대강당 · 학생집회소",
        [[312.0, -148.0], [362.0, -143.0], [359.0, -121.0], [309.0, -126.0]],
        h=10.2, wall="#a86852", roof_type="gable", roof_color="#3d4147",
        eras=(3,), category="demolished", levels=2,
        source="report3 p.64 그림 2.3, 1946 AMS L951, 1968 서울지도 및 1935 항공엽서",
        note="1935년 경성제국대학 전경 항공사진 중앙 전경에 확인되는 박공지붕 대강당"
    ))
    buildings.append(make_bldg(
        "keijo_univ_boiler", "경성제국대학 동숭동 기관실 · 중앙보일러 연돌",
        [[322.0, -112.0], [348.0, -110.0], [346.0, -88.0], [320.0, -90.0]],
        h=7.8, wall="#a86852", roof_type="hip", roof_color="#3d4147",
        eras=(3,), category="demolished", levels=1,
        source="1935 경성제국대학 전경 항공엽서, 1946 AMS L951, 1968 서울지도",
        note="동숭동 캠퍼스 중앙 난방 보일러동 및 고층 연돌"
    ))
    buildings.append(make_bldg(
        "keijo_univ_east_lib", "경성제국대학 중앙도서관 본관 · 동북교사",
        [[398.0, -295.0], [452.0, -290.0], [446.0, -222.0], [426.0, -224.0], [430.0, -274.0], [396.0, -277.0]],
        h=13.0, wall="#98826a", roof_type="flat", roof_color="#3f4246",
        eras=(3,), category="demolished", levels=3,
        source="report3 p.64 그림 2.3, 1946 AMS L951, 1968 서울지도 ('서울文理大')",
    ))
    era3_med_univ_extra = [
        ("keijo_med_north_west", "의학부 북서 해부·위생실습동", [[146.0, -334.0], [178.0, -334.0], [178.0, -319.0], [146.0, -319.0]], 8.6, 2, "#8c765c", "hip"),
        ("keijo_med_annex_nw", "의학부 서측 부속연구실 1", [[47.0, -257.0], [69.0, -256.5], [68.5, -246.0], [46.5, -246.5]], 8.2, 2, "#8c765c", "hip"),
        ("keijo_med_annex_w", "의학부 서측 부속연구실 2", [[23.0, -237.0], [39.5, -236.5], [39.0, -226.5], [22.5, -227.0]], 7.6, 2, "#8c765c", "hip"),
        ("keijo_med_annex_sw", "의학부 남서 부속실험동", [[65.5, -238.0], [72.5, -238.0], [73.5, -214.0], [66.5, -214.0]], 7.4, 2, "#8c765c", "hip"),
        ("keijo_univ_lib_east", "경성제국대학 부속도서관 동측 서고", [[380.0, -211.0], [390.0, -211.0], [390.0, -190.0], [380.0, -190.0]], 10.6, 3, "#8c765c", "flat"),
        ("keijo_univ_north_inst", "경성제국대학 동숭동 북측 연구관", [[381.0, -258.0], [392.0, -258.0], [392.0, -242.0], [381.0, -242.0]], 9.6, 2, "#8c765c", "hip"),
        ("dongsung_south_1", "동숭정 남측 관사·부속동 1", [[304.0, 117.0], [313.0, 117.0], [313.0, 126.0], [304.0, 126.0]], 6.6, 1, "#b88469", "hip"),
        ("dongsung_south_2", "동숭정 남측 관사·부속동 2", [[328.0, 123.0], [344.0, 123.0], [344.0, 136.0], [328.0, 136.0]], 7.4, 2, "#b88469", "hip"),
    ]
    for bid, nm, poly, h, lv, wl, rf in era3_med_univ_extra:
        buildings.append(make_bldg(
            bid, nm, poly, h=h, wall=wl, roof_type=rf, roof_color="#4f4d48",
            eras=(3,), category="demolished", levels=lv,
            source="1936 대경성정도 제5호 및 report3 p.64 그림 2.3",
        ))
    buildings.append(make_bldg(
        "keijo_univ_law_lit", "경성제국대학 법문학부 · 중앙도서관 (帝國大學, 1928~1931)",
        [[335.0, -230.0], [372.0, -230.0], [372.0, -216.0], [349.0, -216.0], [349.0, -175.5], [335.0, -175.5]],
        h=13.2, wall="#98826a", roof_type="flat", roof_color="#55524d",
        eras=(3,), category="demolished", levels=3,
        source="1936 대경성정도 제5호 ('帝國大學'), report3 p.64 그림 2.3",
        note="동숭정 대학본부(현 예술가의 집) 북편에 연접한 ㄱ자형 3층 법문학부·도서관 본교사"
    ))
    buildings.append(make_bldg(
        "dongsung_south_u", "동숭정 남측 시험소 부속 ㄷ자 교사",
        [[355.0, 139.0], [363.0, 139.0], [363.0, 148.0], [395.0, 148.0], [395.0, 137.0], [402.0, 137.0], [402.0, 155.0], [355.0, 155.0]],
        h=8.2, wall="#b88469", roof_type="hip", roof_color="#46494f",
        eras=(3,), category="demolished", levels=2,
        wings=[[[355.0, 139.0], [363.0, 139.0], [363.0, 155.0], [355.0, 155.0]],
               [[355.0, 148.0], [402.0, 148.0], [402.0, 155.0], [355.0, 155.0]],
               [[395.0, 137.0], [402.0, 137.0], [402.0, 155.0], [395.0, 155.0]]],
        source="1936 대경성정도 제5호",
    ))

    # ── Era 4 (1946–1967 서울대 의대 부속병원) & Era 5 (1968–1977 새 본관 공사) 신축 건물 5종 (1968 시가도 바닥 윤곽 재정합 기준) ──
    new_1946_1968_buildings = [
        (
            "new_pharm_col_u_1958",
            "서울대학교 약학대학 본관·제2·3호관 및 생약연구소 일곽",
            [[55.6, -276.0], [70.6, -276.0], [70.6, -262.0], [88.6, -262.0], [88.6, -272.0], [106.6, -272.0], [106.6, -228.0], [88.6, -228.0], [88.6, -251.0], [74.6, -251.0], [74.6, -220.0], [55.6, -220.0]],
            14.2, 4, "#dcdad3", "flat", "#66696d", (4, 5), "demolished",
            {
                "era4": "서울대학교 약학대학 본관·제2·3호관·생약연구소 (1950년대 후반–1967 신축)",
                "era5": "서울대학교 약학대학 교사군 (1975 관악 이전 후 간호대 전환)",
            },
            "commons_1968_seoul_9000.jpg (「藥大」 해칭 윤곽), 경향신문 1974-04-09 4면 한구동 회고(「건평6백여평의 4층콘크리트 본관」), webzine201709_menu6-5.jpg(우상단 4층 백색 건물)",
            "1950년대 후반~1967년경 함춘원 구역에 차례로 신축한 약학대학 건물들로, 4층 콘크리트 본관과 제2·3호관, 생약연구소로 이루어져 있다. 1975년 관악으로 이전한 뒤 개편되었다. 1968 시가도의 이 구역은 실제보다 동쪽으로 20～23m, 남쪽으로 8～10m 어긋나 있다. 이 차이는 위치를 아는 의과대학 본관과 기초의학교실의 윤곽을 견주어 계산했다. 그래서 지도에서 딴 건물 윤곽을 서쪽으로 21.4m, 북쪽으로 9m 옮겼다.",
        ),
        (
            "new_med_south_wing_1960s",
            "의과대학 기초교실 남서 증축동",
            [[137.5, -201.5], [159.5, -201.5], [159.5, -210.0], [164.2, -210.0], [164.2, -187.5], [164.0, -187.5], [164.0, -169.0], [155.5, -169.0], [155.5, -187.5], [137.5, -187.5]],
            7.2, 2, "#c8c4bc", "flat", "#787a7c", (4,), "demolished",
            {
                "era4": "서울대학교 의과대학 기초교실 남서 증축동 (1954–1967경 신축)",
                "era5": "서울대학교 의과대학 기초교실 남서 증축동 (1974–1975 도서관·실습동 인접)",
            },
            "commons_1968_seoul_9000.jpg (의학부 본관 남서측 교차 해칭 윤곽; webzine201709_menu6-5.jpg 수목에 가려 지붕·벽 재질 읽지 못함)",
            "의대 본관 남서측에 증축한 2층 건물이다. 1936·1946 지도에는 없고 1968 시가도에 나온다. 사진에서는 나무에 가려 지붕과 벽의 재료를 알 수 없으므로 세부가 없는 단순한 모형으로 나타냈다.",
        ),
        (
            "new_pharm_south_annex_1968",
            "약학대학·의과대학 남측 별관동",
            [[131.5, -186.5], [142.5, -186.5], [142.5, -163.5], [131.5, -163.5]],
            7.2, 2, "#c8c4bc", "flat", "#787a7c", (4,), "demolished",
            {
                "era4": "약학대학·의과대학 남측 별관동 (1968 지도 「藥大」 동남측)",
                "era5": "약학대학·의과대학 남측 별관동",
            },
            "commons_1968_seoul_9000.jpg (「藥大」 동남측 남북 장방형 해칭 윤곽; 사진에서 수목에 가려 층수·지붕·벽 재질 읽지 못함)",
            "남북으로 긴 직사각형 별관이다. 1936·1946 지도에는 없고 1968 시가도에 처음 나온다. 사진으로는 층수와 지붕, 벽의 재료를 알 수 없어 세부가 없는 단순한 모형으로 나타냈다.",
        ),
        (
            "new_med_se_wing_1960s",
            "의과대학 본관 남동 연장 익동",
            [[186.0, -191.0], [200.5, -191.0], [200.5, -181.5], [213.5, -181.5], [213.5, -191.0], [226.5, -191.0], [226.5, -162.5], [213.5, -162.5], [213.5, -176.5], [200.5, -176.5], [200.5, -171.5], [186.0, -171.5]],
            7.2, 2, "#c8c4bc", "flat", "#787a7c", (4, 5), "demolished",
            {
                "era4": "서울대학교 의과대학 본관 남동 연장 익동 (1950–1960년대)",
                "era5": "서울대학교 의과대학 본관 남동 연장 익동",
            },
            "commons_1968_seoul_9000.jpg (의대 동측 중정 남단 두 덩이를 가는 날개로 이은 해칭 윤곽; webzine201709_menu6-5.jpg 수목에 가려 지붕·벽 재질 읽지 못함)",
            "의대 동측 안마당의 남쪽 끝에 있던 2층 교사이다. 1968 시가도에는 서쪽 건물과 동쪽 건물이 가는 연결 날개로 이어져 있다. 지붕과 벽의 재료를 알 수 없어 세부가 없는 단순한 모형으로 나타냈다.",
        ),
        (
            "new_changgyeong_elem_n_1960s",
            "창경국민학교 본관 (T자 교사)",
            [[15.0, 59.5], [57.5, 59.5], [57.5, 72.5], [33.0, 72.5], [33.0, 78.5], [20.0, 78.5], [20.0, 72.5], [15.0, 72.5]],
            10.5, 3, "#c8c4bc", "flat", "#787a7c", (4, 5), "demolished",
            {
                "era4": "창경국민학교 본관 (연건동 274 T자 교사)",
                "era5": "창경국민학교 본관 (1989 폐교 후 서울대병원 부지 편입)",
            },
            "commons_1968_seoul_9000.jpg (「274 昌慶國民」 북서편 T자형 해칭 윤곽), 조선일보 1989-09-16 13면·한겨레 1989-07-16 9면 (사진 경계 밖이라 층수·지붕·벽 재질 읽지 못함)",
            "창경국민학교의 T자 본관이다. 1936·1946 지도에는 없고 1968 시가도에 나온다. 층수와 지붕, 벽의 재료를 알 수 없어 세부가 없는 단순한 모형으로 나타냈다.",
        ),
        (
            "snu_med_main_1960s",
            "서울대학교 의과대학 본관 (1946–1977, 현 의과대학 행정관 옥상 증축 전)",
            [
                [165.4, -273.6], [222.5, -273.6], [222.5, -195.3], [165.1, -195.3],
            ],
            14.2, 3, "#d5d1c7", "hip", "#888a8c", (4, 5), "heritage",
            {
                "era4": "서울대학교 의과대학 본관 (1946–1967, 현 의과대학 행정관 옥상 증축 전)",
                "era5": "서울대학교 의과대학 본관 (1968–1977, 현 의과대학 행정관 옥상 증축 전)",
            },
            "webzine201709_menu6-5.jpg (하단 중앙 3층 밝은 석조·타일 외벽 ㅁ자 중정 본관, 현 의과대학 행정관의 1990년대 옥상 증축 전 원형), commons_1968_seoul_9000.jpg (「醫科大學」 ㅁ자 해칭 윤곽), 서울시 정사영상(1989)",
            "지금도 남아 있는 서울대학교 의과대학 행정관이다. 옥상을 증축하기 전인 1946–1977년의 모습을 4·5기 전용 모형으로 나타냈으며, 1~3기에는 다른 모형을 쓴다.",
        ),
        (
            "snu_med_basic_w_1960s",
            "서울대학교 의과대학 기초의학교실·합동강의동 (1946–1977)",
            [[122.0, -271.0], [148.0, -271.0], [148.0, -259.0], [145.0, -259.0], [145.0, -241.0], [164.2, -241.0], [164.2, -229.0], [145.0, -229.0], [145.0, -215.0], [148.0, -215.0], [148.0, -203.0], [123.0, -203.0], [123.0, -215.0], [132.0, -215.0], [132.0, -259.0], [122.0, -259.0]],
            12.0, 2, "#cfc9be", "hip", "#6a6d70", (4,), "demolished",
            {
                "era4": "서울대학교 의과대학 기초의학교실·합동강의동",
                "era5": "서울대학교 의과대학 기초의학교실·합동강의동",
            },
            "webzine201709_menu6-5.jpg (의대 본관 서측 연결 박공/모임지붕 기초의학교실 동), commons_1968_seoul_9000.jpg (「醫科大學」 서측 연결 해칭), 서울시 정사영상(1989)",
            "기초의학교실 건물이다. 4·5기 화면에는 전용 모형을 쓰고, 1~3기에는 다른 모형을 쓴다.",
        ),
    ]
    for bid, nm, poly, h, lv, wl, rf, rcol, ers, cat, enms, src_s, nt in new_1946_1968_buildings:
        buildings.append(make_bldg(
            bid, nm, poly, h=h, wall=wl, roof_type=rf, roof_color=rcol,
            eras=ers, era_names=enms, category=cat, levels=lv,
            source=src_s, note=nt,
            is_era_variant=(bid == "snu_med_main_1960s"),
        ))

    # ── Era 5 (1970.1 개원 치과대학 및 부속병원) vs Era 6 후반 (1993.5 구 창경국민학교 부지 8층 치과병원) 분리 ──
    # 1) 1970.1 개원 치과대학·부속병원: 1969.12.28 소공동에서 연건동 본관 서남측(창경궁로변, 현 치의학대학원 w380863262 자리)으로 신축 이전·1970.1.8 개원.
    #    1989 정사영상에서 w380863262 자리 건물이 뚜렷이 확인되며 report3 그림3.3 #V(치대 본관)·그림3.4(남서측 「치과부」)와 일치(경향신문 1970-01-06 4면 7층, 2001 그림3.3 #V 5층).
    dental_1970_poly = (
        sdm_by_id["w380863262"]["plan"]
        if "w380863262" in sdm_by_id
        else [[-124.72, 61.11], [-101.47, 59.78], [-102.67, 39.05], [-163.13, 42.49], [-161.94, 63.23], [-144.58, 62.24], [-144.28, 67.5], [-153.8, 68.04], [-152.13, 97.07], [-112.02, 94.78], [-113.7, 65.77], [-124.41, 66.37]]
    )
    buildings.append(make_bldg(
        "dental_college_1970", "서울대학교 치과대학 및 부속병원 (1970.1 개원, 서남측 본관)", dental_1970_poly,
        h=22.4, wall="#c8ccc8", roof_type="flat", roof_color="#7a7c78",
        eras=(5,), category="hospital", levels=7, is_era_variant=True,
        era_names={
            "era5": "서울대학교 치과대학 및 부속병원 (1969.12 이전·1970.1 개원, 7층)",
        },
        source="경향신문 1970-01-06 4면(「종로구연건동 서울의대구내에새로세워진 7층현대식건물로 이전,8일개원」), 조선일보 1970-01-06 7면, 서울시 정사영상(1989·1996 서남측 w380863262 윤곽), report3 73쪽 그림3.3 #V(치대 본관)·그림3.4(남서측 치과부)",
        note="1969년 12월 28일 소공동의 옛 교사에서 연건동 서남측(창경궁로변, 현 치의학대학원 본관 자리)에 새로 지은 이 건물로 옮겨 1970년 1월 8일 개원했다. 1~2층은 치과진료부, 3~7층은 치과대학으로 썼다. 1993년 치과병원이 동남측의 옛 창경국민학교 부지에 새 건물을 지어 옮긴 뒤에는 치과대학 본관(6·7기)으로 남았다.",
    ))

    # 2) 1993.5 준공 8층 서울대학교병원 치과병원(old_dental): 1989 정사영상에는 이 자리에 창경국민학교 교사·운동장만 있고 8층 건물이 없음!
    #    1989.8 창경국민학교 쌍문동 이전 → 1989.12.22 치과병원 기공 → 1993.5 준공·이전 → 1996 정사영상과 report3 그림3.3 #5(치과병원 8층)에서 확인. 따라서 6기(1978–2001, 1993년 신축 후 모습)에만 배치!
    old_dental_ortho_poly = [
        [38.5, 57.5], [82.5, 57.8], [82.5, 76.5], [91.5, 76.8],
        [91.2, 99.0], [72.5, 98.8], [72.5, 96.5], [34.2, 96.2],
        [34.5, 76.0], [38.5, 76.0],
    ]
    buildings.append(make_bldg(
        "old_dental", "서울대학교병원 치과병원 (1993.5 구 창경국민학교 부지 신축, 8층)", old_dental_ortho_poly,
        h=26.4, wall="#d2d4cf", roof_type="flat", roof_color="#8a8e90",
        eras=(6,), category="demolished", levels=8,
        era_names={
            "era6": "서울대학교병원 치과병원 (1993.5 구 창경국민학교 부지 신축 8층, 1996 정사영상 확인)",
        },
        source="서울시 정사영상(1996 지붕 윤곽 실측; 1989 정사영상 미존재 확인), report3 p.73 그림 3.3 #5(치과병원 8층), 서울대학교병원·치과병원 연혁(1989.8 창경국민학교 쌍문동 이전 후 1989.12 기공·1993.5 신축 이전)",
        note="창경국민학교 자리에 지은 8층 치과병원 건물이다. 1989년 정사영상에는 이 자리에 창경국민학교의 교사와 운동장이 있다. 1989년 8월 학교가 옮겨 간 뒤 1989년 12월 22일 기공해 1993년 5월 준공했다(1996년 정사영상과 《대한의원본관 실측조사보고서》 그림3.3 #5로 확인). 서남측의 1970년 개원 건물과는 다른 건물이므로 6기 전용 모형으로 따로 나타냈다.",
    ))
    buildings.append(make_bldg(
        "ward1_site", "대한의원 제1병동 터 (보존 유구)", shift_poly(rect_to_poly(-43.0, -14.0, -56.0, -40.0), -1.5, -5.0),
        h=0.4, wall="#928e88", roof_type="flat", roof_color="#928e88", flat=True,
        eras=(6, 7), category="heritage",
        source="서울대병원 의학박물관 아카이브, OSM node 13779005501",
    ))

    # Core Era 5-7 campus buildings from daehan_timelapse / report3 그림3.3
    # Per Task P5 Item 4: Split SNUH Main Hospital into 3 distinct era models:
    #   - r19282599_1977_const (Era 5 only: under construction, 1973 concrete skeleton / 1977 70% progress, NO ER sign / NO glass lobby)
    #   - r19282599_1978       (Era 6 only: 1978 completed appearance matching 1983 photo H-TRNS-97132-770, NO ER sign / NO glass lobby)
    #   - r19282599            (Era 7 only: current appearance matching 2012 South Plaza, 2014 SE Emergency & snuh_children.jpg)
    if "r19282599" in sdm_by_id:
        snuh_main_poly = sdm_by_id["r19282599"]["plan"]
        # 5기(1968–1977 공사 중) 저층 기단 평면:
        # - 남측 중앙(v14..v21): 2012 증축 원호 유리 로비 돌출(z=-81.73) 제거 -> 1989 정사영상 1978 원형 남벽(z=-97.50)
        # - 동측(v27..v44): 2020 후대 응급실·주차장 증축 제거 -> 1989 정사영상 1978 원형 동벽(x=57.5/74.0/80.0)
        # - 서측(v65..v5): 2020 서측 확장(x=-91.1) 및 북서 빈터 제거 -> 5기 공사 중 서측 기단(x=-58.5, 1979 철거 전 정신과 병동 실제 GLB 처마 x=-61.66과 3.16m 이격)
        snuh_const_poly = (
            [[-58.5, -166.43], [-58.5, -97.30]]
            + [list(p) for p in snuh_main_poly[6:14]]
            + [[-25.94, -97.50], [30.04, -97.50]]
            + [list(p) for p in snuh_main_poly[22:27]]
            + [[57.50, -90.00], [57.50, -108.00], [74.00, -108.00], [74.00, -140.00], [80.00, -140.00], [80.00, -186.74]]
            + [list(p) for p in snuh_main_poly[45:65]]
        )
        ref_const_bldg = make_bldg(
            "r19282599_1977_const",
            "서울대학교병원 새 본관 (1968–1977 공사 중, 공정 70%)",
            snuh_const_poly, h=42.9, wall="#b8bab7", roof_type="flat", roof_color="#949694",
            eras=(5,), category="hospital", levels=13, osm_id="r19282599", is_era_variant=True,
            era_names={
                "era5": "서울대학교병원 새 본관 (1968.3 기공–1977 공사 중, 공정 70%)",
            },
            source="webzine201709_menu6-24.jpg(1973년 13층 쌍Y자 콘크리트 골조·옥상 타워크레인), 동아일보 1977-06-16 6면(공정 70%), 조선일보 1968-03-17 7면(1968.3.16 기공), 매일경제 1969-08-05 5면(기초공사), 서울시 정사영상(1989 1978 원형 남·동측 기단) 및 OSM r19282599 평면",
            note="1968년 3월 16일 기공한 본관의 공사 중 모습이다. 1973년에 외관의 콘크리트 골조가 올라갔고, 1977년 6월에는 공정 70%로 내부 공사와 설비 공사를 하고 있었다(《동아일보》 1977.6.16 6면 「지난74년에 완공할예정이던 서울대의대부속병원신축건물리 당초계획에서 3년이 지난 현재까지 70%전도밖에 진척되지않아 환자들에게 큰불편을주고있다.」). 5기 전용 모형에는 간판, 1996년 이후의 남측 원호 유리 로비, 동측 증축부, 뒷날 확장한 서측 부분을 넣지 않았다. 건물의 경계는 1989년 정사영상에 나오는 1978년 준공 당시의 기단과, 남아 있던 구 정신병동에 맞추었다.",
        )
        # 5→6→7기 전환 시 13층 타워의 중심 좌표와 기준 지반고가 r19282599 원형과 1mm도 흔들리지 않도록 동일 기준 유지
        _, (ref_cx, ref_cz) = poly_area_and_center(snuh_main_poly)
        ref_const_bldg["center"] = [ref_cx, ref_cz]
        ref_const_bldg["groundY"] = sample_dem(ref_cx, ref_cz)
        ref_const_bldg["minGroundY"] = min(sample_dem(p[0], p[1]) for p in snuh_main_poly)
        ref_const_bldg["maxGroundY"] = max(sample_dem(p[0], p[1]) for p in snuh_main_poly)
        buildings.append(ref_const_bldg)
        buildings.append(make_bldg(
            "r19282599_1978",
            "서울대학교병원 본관 (1978 준공 모습, 13층)",
            snuh_main_poly, h=42.9, wall="#cfd8d9", roof_type="flat", roof_color="#7d8480",
            eras=(6,), category="hospital", levels=13, osm_id="r19282599", is_era_variant=True,
            era_names={
                "era6": "서울대학교병원 본관 (1978.7 완공 · 1979.2 이전 개원, 13층)",
            },
            source="seoularchive_H-TRNS-97132-770.jpg(1983.02.10 남→북 실물 사진), 서울시 정사영상(1989·1996), report3 58·73쪽 그림3.3 #1, OSM r19282599 평면",
            note="1978년 7월 완공(《대한의원본관 실측조사보고서》 2002, 58쪽)되어 1979년 2월 5일 이전에 개원한 13층 본관이다. Y자 두 개를 이은 쌍Y자 평면이다. 6기 전용 모형은 개원 당시의 모습을 나타내므로 2000년대 이후에 증축한 남측 원호 유리 로비, 응급의료센터의 청록 유리 입구, 「응급의료센터」 간판, 옥상의 「서울대학교병원」 간판은 넣지 않았다.",
        ))

    known_campus = {
        "r19282599": ("서울대학교병원 본관 (현재 모습, 13층)", (7,), 42.9, 13, "#cfd8d9", "hospital"),
        "w415939728": ("어린이병원 (1985, 8층)", (6, 7), 26.4, 8, "#aeb1b3", "hospital"),
        "w304259111": ("의생명연구원 (1998, 11층)", (6, 7), 36.3, 11, "#cfe0d6", "hospital"),
        "w415939732": ("의학도서관 (3층)", (5, 6, 7), 10.5, 3, "#aeb1b3", "campus"),
        "w415939731": ("종합실습동 (3층, 2020년 전후 개축 전 구 실습동)", (5, 6), 10.5, 3, "#c4cdd0", "campus"),
        "w1214916487": ("간호대학", (6, 7), 8.47, 2, "#b57d6a", "campus"),
        "w380863263": ("서울대학교병원 암병원 (2011, 6층)", (7,), 22.0, 6, "#78867c", "hospital"),
        "w1027666925": ("서울대학교 치과병원 (2004, 8층)", (7,), 26.4, 8, "#6a7072", "hospital"),
        "w380863262": ("치의학대학원 (4층)", (6, 7), 13.95, 4, "#c6d0d2", "campus"),
        "w613332355": ("의학연구혁신센터 (2015, 5층)", (7,), 26.31, 5, "#c5cfd1", "hospital"),
        "w1027666926": ("중앙장애인 구강진료센터", (6, 7), 26.08, 8, "#7e898e", "hospital"),
        "w415940188": ("간호학박물관 (구 간호대 본관)", (6, 7), 11.2, 3, "#a88d77", "campus"),
        "w415939739": ("서울대학교병원 장례식장", (6, 7), 9.39, 2, "#c2c7c8", "hospital"),
    }

    handled_ids = {
        "w614138825", "w614144854", "w1145147486", "w415939734",
        # Exclude duplicate OSM ways overlapping extra_modern entries
        "w1214940243", "w1214916496", "w1214916488", "w1556492548",
        # Exclude relation 19282599 outer way so SNUH Main is not duplicated, and spbd_20692 which is the north porch of Daehan Center (w1409124974)
        "w1409124975", "spbd_20692",
        # 창경궁 남서쪽 2채: 1989·1996·2020 정사영상과 지금 위성 화면에 건물이 없다(2027-01-01)
        "spbd_23549", "spbd_20392",
    }
    for key, (cname, ceras, ch, clv, cwall, ccat) in known_campus.items():
        if key in sdm_by_id:
            b = sdm_by_id[key]
            poly = b["plan"]
            era_nms = None
            b_note = ""
            if key == "r19282599":
                era_nms = {
                    "era7": "서울대학교병원 본관 (현재 모습 · 남측 유리 로비·응급의료센터, 13층)",
                }
                b_note = (
                    "1978년 완공된 지하 1층·지상 13층 쌍Y자 본관의 현재(7기 전용) 모습. "
                    "남측 곡면 녹색 유리 로비·출입 캐노피(2012 사진), 중앙 13층 상단 「서울대학교병원」 간판, "
                    "남동 청록 유리 응급의료센터 입구·붉은 「응급의료센터」·EMERGENCY 차양(2014 사진), 동측 흰 외벽 세로 「응급의료센터」 입체 글자(snuh_children.jpg)를 7기 전용 모델에만 반영하였다."
                )
            elif key == "w415939732":
                era_nms = {
                    "era5": "서울대학교 의학도서관 (1974.2.16 개관, 부채꼴 본관)",
                    "era6": "서울대학교 의학도서관 (3층, report3 그림3.3 #J)",
                    "era7": "의학도서관 (3층)",
                }
                b_note = "1971년 12월 착공·1974년 2월 16일 개관한 부채꼴 의학도서관이다(《경향신문》 1974.2.20 5면 「16일 개관되었다… 부채꼴 모양의 새로운 건축양식을띠고있다」, 《대한의원본관 실측조사보고서》 73쪽 그림3.3 #J)."
            elif key == "w415939731":
                era_nms = {
                    "era5": "서울대학교 의과대학 종합실습실 (1975.3 준공, 3층)",
                    "era6": "의대 종합실습동 (3층, report3 그림3.3 #K)",
                }
                b_note = "1975년 3월 신축 준공된 의과대학 종합실습실 3층 건물이다(연건평 1,314평, 《대한의원본관 실측조사보고서》 73쪽 그림3.3 #K, 2020년 전후 개축 전 구 실습동)."
            elif key == "w1027666926":
                era_nms = {
                    "era6": "치과병원 임상교육연구동 (8층)",
                    "era7": "중앙장애인 구강진료센터 (구 치과병원 임상교육연구동)",
                }
            elif key == "w380863262":
                era_nms = {
                    "era6": "치과대학 본관 (구 치대 본관)",
                    "era7": "서울대학교 치의학대학원 본관",
                }
            buildings.append(make_bldg(
                key, cname, poly, h=ch, wall=cwall,
                roof_type="flat",
                roof_color=(
                    "#4b7d67" if key == "r19282599"
                    else (
                        f"#{max(35,min(220,rgb_kc[0])):02x}{max(35,min(220,rgb_kc[1])):02x}{max(35,min(220,rgb_kc[2])):02x}"
                        if (rgb_kc := (None if "ortho_px" not in locals() else None)) else "#5c6064"
                    )
                ),
                eras=ceras, era_names=era_nms, category=ccat, levels=clv, osm_id=key,
                source=f"OSM {key}, report3 p.73 그림 3.3 / GBA LoD1",
                note=b_note,
            ))
            handled_ids.add(key)

    # Also copy remaining Era 6-7 campus buildings from daehan_timelapse if not yet added
    extra_modern = [
        ("snuh_service", "서비스빌딩 (설비동)", [[-172.6, -118.7], [-172.7, -115.6], [-178.8, -115.3], [-179.2, -97.0], [-177.0, -96.9], [-177.2, -93.1], [-171.9, -93.0], [-171.9, -84.2], [-153.1, -84.3], [-153.2, -89.6], [-115.1, -89.4], [-115.4, -119.1]], 8.97, 3, "#bdcacb", (6, 7)),
        ("med_dorm", "전공의·인턴기숙사 (연건기숙사)", [[97.8, 21.7], [108.8, 36.0], [94.9, 47.4], [94.6, 49.1], [100.9, 57.0], [150.1, 16.3], [149.7, 13.3], [132.9, -8.0], [123.5, -0.1], [135.4, 13.6], [117.7, 28.5], [104.5, 12.8], [97.8, 17.9], [98.7, 20.1]], 10.57, 3, "#b97f6a", (6, 7)),
        ("nursing_main", "의학연구원 · 구 간호대 구관", [[-78.9, -209.5], [-76.1, -193.0], [-34.4, -198.8], [-37.3, -215.9]], 6.5, 2, "#b97f6a", (6, 7)),
        ("med_dorm_e", "함춘기숙사 동측동 (청운기숙사)", [[151.3, 23.3], [164.0, 38.6], [145.9, 53.4], [153.0, 61.9], [180.1, 39.8], [162.8, 18.9], [160.0, 21.2], [157.5, 18.2]], 9.9, 3, "#b97f6a", (6, 7)),
    ]
    for bid, nm, poly, h, lv, wl, ers in extra_modern:
        buildings.append(make_bldg(
            bid, nm, poly, h=h, wall=wl, roof_type="flat", roof_color="#5e6266",
            eras=ers, category="campus", levels=lv,
            source="daehan_timelapse.js / OSM 실측 평면, report3 p.73 그림 3.3"
        ))

    # Post-2001 buildings verified from OSM start_date, SNUH/university records, and 1989/1996 vs 2006/2020 orthophotos (excluded from Era 4)
    post_2001_ids = {
        "w1214916507",  # 장례식장 주차타워 (1996 정사영상 미존재, 2006 확인)
        "w1214916489",  # 의과학관 (2002 이후 신축, 1996 정사영상 미존재)
        "w1214916506",  # 융합의학기술원 (2006 이후 신축, 1996·2006 정사영상 미존재)
        "w1556492545",  # 치과병원 서측 증축부 (2004 이후)
        "w1556492613",  # 삼성암연구동 후면 별관 (2006 이후)
        "w1511791056",  # 넥슨어린이통합케어지원센터 도토리하우스 (2023 개소)
        "w1409124974",  # 대한외래 지상출입동 (Daehan Center, 2019 개원 — snuh_history03_pop01.jpg 주황색 테라코타 건물)
        "w415971814",   # 홍익대학교 대학로캠퍼스 (2012 준공)
        "w135131190",   # 한국방송통신대학교 열린관 (2006 이후 개축)
        "w135131195",   # 한국방송통신대학교 창조관 (2006 이후 신축)
        "w135131187",   # 한국방송통신대학교 나눔관 (2006 이후 신축)
        "w776794471",   # 한국방송통신대학교 대학본부 본관 (2010 개축)
    }
    campus_named_overrides = {
        "w1409124974": ("대한외래 지상출입동 (Daehan Center, 2019)", "hospital", 2),
        "w415939736": ("한전변전소 (병원 변전동)", "hospital", 2),
        "w1214940239": ("부속창고 · 구 간호학과", "hospital", 2),
        "w1214940241": ("의약연구동 (천연물과학연구소)", "campus", 4),
        "w1214916484": ("간호대학 제2연구동 (보건대학원)", "campus", 4),
        "w1214916486": ("간호대학 부속연구동", "campus", 2),
        "w1214916489": ("서울대학교 의과대학 의과학관", "campus", 4),
        "w1214916506": ("서울대학교 의과대학 융합의학기술원", "campus", 3),
        "w1214916504": ("의과대학 제2연구동", "campus", 3),
        "w1214916503": ("의과대학 학생생활관 (함춘생활관)", "campus", 4),
        "w1214916500": ("의과대학 제1연구동 (행정관 동익부)", "campus", 3),
        "w1214916505": ("의과대학 연구별관", "campus", 3),
        "w1214916507": ("장례식장 주차동", "hospital", 3),
        "w1214940242": ("의생명연구원 남측 부속동", "hospital", 2),
        "w1214940244": ("암병원 북측 연결설비동", "hospital", 2),
        "w380863264": ("철골주차장 (서측 주차동)", "hospital", 3),
        "w1214940245": ("구 의대 별관 (서남측 부속동)", "campus", 2),
        "w1556492543": ("왕룡기숙사", "campus", 3),
        "w1556492614": ("삼성암연구동", "campus", 10),
        "w1556492613": ("특수생명자원연구동", "campus", 4),
        "w1556492545": ("서울대학교 치과병원 증축동", "hospital", 4),
        "w1511791056": ("넥슨어린이통합케어지원센터 도토리하우스 (2023)", "hospital", 4),
    }

    # Load 2020 full-bounds orthophoto for roof/wall color sampling
    ortho_2020_path = resolve_input_path("sources/external_staging/ortho_east/seoul_ortho_2020_full_2040x1200m_0.4mpx.png")
    ortho_im = Image.open(ortho_2020_path).convert("RGB") if os.path.exists(ortho_2020_path) else None
    ortho_px = ortho_im.load() if ortho_im else None
    ortho_w, ortho_h = ortho_im.size if ortho_im else (0, 0)

    def wgs84_to_5179(lon_deg, lat_deg):
        a = 6378137.0
        f_ell = 1.0 / 298.257222101
        e2 = 2 * f_ell - f_ell * f_ell
        ep2 = e2 / (1.0 - e2)
        k0 = 0.9996
        lon0 = math.radians(127.5)
        lat0 = math.radians(38.0)
        e4 = e2 * e2
        e6 = e4 * e2
        def m_arc(phi):
            return a * (
                (1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi
                - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
                + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi)
                - (35 * e6 / 3072) * math.sin(6 * phi)
            )
        phi = math.radians(lat_deg)
        lam = math.radians(lon_deg)
        sinp, cosp, tanp = math.sin(phi), math.cos(phi), math.tan(phi)
        N_v = a / math.sqrt(1 - e2 * sinp * sinp)
        T_v = tanp * tanp
        C_v = ep2 * cosp * cosp
        A_v = (lam - lon0) * cosp
        E_v = 1000000.0 + k0 * N_v * (A_v + (1 - T_v + C_v) * (A_v ** 3) / 6 + (5 - 18 * T_v + T_v * T_v + 72 * C_v - 58 * ep2) * (A_v ** 5) / 120)
        N_out = 2000000.0 + k0 * (m_arc(phi) - m_arc(lat0) + N_v * tanp * (A_v * A_v / 2 + (5 - T_v + 9 * C_v + 4 * C_v * C_v) * (A_v ** 4) / 24))
        return E_v, N_out

    def sample_ortho_roof_rgb_and_status(pts_xz):
        if not ortho_px:
            return "읽지 못함", None
        pts_px = []
        for px_m, pz_m in pts_xz:
            lon = ORIGIN_LON + px_m / M_PER_LON
            lat = ORIGIN_LAT - pz_m / M_PER_LAT
            E_v, N_v = wgs84_to_5179(lon, lat)
            pts_px.append(((E_v - 955163.5) / 0.4, (1954086.5 - N_v) / 0.4))
        xs = [p[0] for p in pts_px]
        ys = [p[1] for p in pts_px]
        cx_p = sum(xs) / len(xs)
        cy_p = sum(ys) / len(ys)
        # Shrink toward roof center (78%) to read actual roof interior away from street shadow / overhang
        inner_px = [(cx_p + (x - cx_p) * 0.78, cy_p + (y - cy_p) * 0.78) for x, y in pts_px]
        ixs = [p[0] for p in inner_px]
        iys = [p[1] for p in inner_px]
        x0, x1 = max(0, int(min(ixs))), min(ortho_w - 1, int(max(ixs)))
        y0, y1 = max(0, int(min(iys))), min(ortho_h - 1, int(max(iys)))
        if x1 < x0 or y1 < y0:
            return "읽지 못함", None
        samples = []
        step = max(1, max(x1 - x0, y1 - y0) // 10)
        n_p = len(inner_px)
        for yy in range(y0, y1 + 1, step):
            for xx in range(x0, x1 + 1, step):
                inside = False
                for ii in range(n_p):
                    ax, ay = inner_px[ii]
                    bx, by = inner_px[(ii + 1) % n_p]
                    if ((ay > yy) != (by > yy)) and (xx < (bx - ax) * (yy - ay) / (by - ay + 1e-9) + ax):
                        inside = not inside
                if inside:
                    samples.append(ortho_px[xx, yy])
        if not samples:
            ix_c, iy_c = int(round(cx_p)), int(round(cy_p))
            if 0 <= ix_c < ortho_w and 0 <= iy_c < ortho_h:
                samples.append(ortho_px[ix_c, iy_c])
        if not samples:
            return "읽지 못함", None
        # Exclude deep black cast shadows (luma < 38); if entire roof is in deep shadow, mark '읽지 못함'
        lit = [s for s in samples if (s[0] + s[1] + s[2]) / 3.0 >= 38.0]
        if not lit:
            return "읽지 못함", None
        rs = sorted(s[0] for s in lit)
        gs = sorted(s[1] for s in lit)
        bs = sorted(s[2] for s in lit)
        mid = len(lit) // 2
        return "읽음", (rs[mid], gs[mid], bs[mid])

    def sample_ortho_roof_rgb(pts_xz):
        _, rgb = sample_ortho_roof_rgb_and_status(pts_xz)
        return rgb

    # Build ways_by_id for multipolygon relation support (e.g. Yeongchunheon r2264939)
    ways_by_id = {e["id"]: e for e in osm["elements"] if e["type"] == "way"}
    candidate_elements = []
    for e in osm["elements"]:
        if e["type"] == "way" and "building" in e.get("tags", {}):
            pts = [list(lonlat_to_xz(*nodes[nid])) for nid in e["nodes"][:-1] if nid in nodes]
            if len(pts) >= 3:
                candidate_elements.append((f"w{e['id']}", str(e["id"]), e.get("tags", {}), pts))
        elif e["type"] == "relation" and "building" in e.get("tags", {}) and e["id"] not in (19282599, 19285668):
            for m in e.get("members", []):
                if m["type"] == "way" and m.get("role") in ("outer", ""):
                    w_m = ways_by_id.get(m["ref"])
                    if w_m and "building" not in w_m.get("tags", {}):
                        pts = [list(lonlat_to_xz(*nodes[nid])) for nid in w_m["nodes"][:-1] if nid in nodes]
                        if len(pts) >= 3:
                            sub_id = f"r{e['id']}" if len([x for x in e.get("members", []) if x.get("role") in ("outer", "")]) == 1 else f"w{m['ref']}"
                            candidate_elements.append((sub_id, str(m["ref"]), e.get("tags", {}), pts))

    # Surrounding OSM Context & Campus Buildings inside full terrain box (Changgyeonggung, Jongmyo N, Daehak-ro, Dongsung-dong, Ihwa-dong, Naksan)
    for wid_str, raw_num_id, tags, pts in candidate_elements:
        if wid_str in handled_ids:
            continue
        area, (cx, cz) = poly_area_and_center(pts)
        if not (X_MIN + 4.0 <= cx <= X_MAX - 4.0 and Z_MIN + 4.0 <= cz <= Z_MAX - 4.0):
            continue
        handled_ids.add(wid_str)

        nm = tags.get("name", "")
        gba_entry = gba_found.get(raw_num_id, {})
        gba_h = gba_entry.get("val", {}).get("height") if isinstance(gba_entry, dict) else None
        lv_str = tags.get("building:levels")
        try:
            lv = int(float(lv_str)) if lv_str else None
        except Exception:
            lv = None
        h_tag_str = tags.get("height")
        try:
            h_tag = float(re.sub(r"[^0-9.]", "", str(h_tag_str))) if h_tag_str else None
        except Exception:
            h_tag = None
        start_str = tags.get("start_date", "")
        start_yr = None
        m_yr = re.match(r"^(\d{4})", str(start_str))
        if m_yr:
            start_yr = int(m_yr.group(1))

        if wid_str == "w750371347":  # 예술가의 집 (구 경성제국대학 본관, 1931)
            buildings.append(make_bldg(
                wid_str, "예술가의 집 (구 경성제대 본관, 1931)", pts,
                h=round(gba_h or 14.5, 2), wall="#98826a", roof_type="flat", roof_color="#55524d",
                eras=(3, 4, 5, 6, 7), category="heritage", levels=3, osm_id=wid_str,
                era_names={
                    "era3": "경성제국대학 대학본부 · 문리대 본관 (1931)",
                    "era4": "국립서울대학교 대학본부 본관 (1946–1967)",
                    "era5": "서울대학교 대학본부 (1975 관악 이전) · 문예진흥원",
                    "era6": "한국문화예술위원회 (구 서울대 대학본부 본관)",
                    "era7": "예술가의 집 (구 경성제대 본관)",
                },
                source="OSM w750371347, GBA LoD1, 1936 대경성정도 / 1946 AMS",
            ))
            continue
        if wid_str == "w776794476":  # 구 공업전습소 본관 (1908, 사적 제279호)
            buildings.append(make_bldg(
                wid_str, "구 공업전습소 본관 (1908, 사적 제279호)", pts,
                h=round(gba_h or 11.5, 2), wall="#d2d5d8", roof_type="hip", roof_color="#495056",
                eras=(1, 2, 3, 4, 5, 6, 7), category="heritage", levels=2, osm_id=wid_str,
                era_names={
                    "era1": "농상공부 공업전습소 본관 (1908)",
                    "era2": "총독부 공업전습소 · 경성고등공업학교 본관",
                    "era3": "경성고등공업학교 · 중앙시험소 본관",
                    "era4": "중앙공업연구소 본관 (구 공업전습소 본관)",
                    "era5": "국립공업표준시험소 본관 (구 공업전습소 본관)",
                    "era6": "한국방송통신대학교 역사관 (구 공업전습소 본관)",
                    "era7": "사적 제279호 서울 구 공업전습소 본관",
                },
                source="OSM w776794476, commons/gongup_1908.jpg, 1922 경성도",
            ))
            continue

        # Keep Era 1-3 untouched: ONLY original 10 Changgyeonggung buildings from osm_yeongeon.json get eras=(1,2,3,4,5,6,7)
        is_orig_palace = (wid_str in orig_way_ids) and (
            (cx < -200 and -360 <= cz <= 200) or nm in ("홍화문", "창경궁 선인문", "월근문", "관리소")
        )
        is_new_traditional = (not is_orig_palace) and (
            tags.get("building:architecture") == "joseon"
            or tags.get("historic:period") == "joseon"
            or tags.get("building") in ("shrine", "gate")
            or (cx < -220 and -360 <= cz <= 200)
            or (cx < -320 and cz >= 360)
        )

        if is_orig_palace:
            h = round(max(4.5, gba_h or 8.0), 2)
            p_name = nm or ("창경궁 명정전 · 문정전 일곽" if raw_num_id in ("788188054", "788188055") else "창경궁 전각")
            is_unverified_mgmt = wid_str == "w613392454" or p_name == "관리소"
            p_era_names = (
                {
                    "era1": f"{p_name} (대한제국기 창경궁 · [1~3기 존치 여부 미확인])",
                    "era2": f"{p_name} (일제강점기 창경원 · [1~3기 존치 여부 미확인])",
                    "era3": f"{p_name} (일제강점기 창경원 · [1~3기 존치 여부 미확인])",
                    "era4": f"{p_name} (창경원 · [존속 확인하지 못함])",
                    "era5": f"{p_name} (창경원 · [존속 확인하지 못함])",
                    "era6": p_name,
                    "era7": p_name,
                }
                if is_unverified_mgmt
                else {
                    "era1": f"{p_name} (대한제국기 창경궁)",
                    "era2": f"{p_name} (일제강점기 창경원)",
                    "era3": f"{p_name} (일제강점기 창경원)",
                    "era4": f"{p_name} (창경원)",
                    "era5": f"{p_name} (창경원)",
                    "era6": p_name,
                    "era7": p_name,
                }
            )
            p_note = "[미확인] 1908~1945년(1~3기) 동일 건물 존치 여부는 창경궁 배치 사료 확인 전까지 미확인 상태입니다 (현대 OSM 기준)." if is_unverified_mgmt else ""
            buildings.append(make_bldg(
                wid_str, p_name, pts, h=h, wall="#b8986b", roof_type="gable", roof_color="#34373a",
                eras=(1, 2, 3, 4, 5, 6, 7), category="palace", levels=lv or 1, osm_id=wid_str,
                era_names=p_era_names,
                source=f"OSM {wid_str}, GBA LoD1 ({h}m)",
                note=p_note,
            ))
            continue

        if is_new_traditional:
            h = round(max(4.8, gba_h or (11.5 if nm in ("명정전", "정전", "통명전") else 7.2)), 2)
            p_name = nm or ("종묘 전각" if cz >= 350 else "창경궁 전각")
            buildings.append(make_bldg(
                wid_str, p_name, pts, h=h, wall="#b8986b", roof_type="hip", roof_color="#34373a",
                eras=(6, 7), category="palace", levels=lv or 1, osm_id=wid_str,
                source=f"고지도·OSM 평면 기반 추정 매스 — (OSM {wid_str}" + (f", GBA {gba_h:.1f}m)" if gba_h else ")"),
            ))
            continue

        # Determine era presence (6 & 7, or 7 only if constructed after 2001)
        if wid_str in post_2001_ids or (start_yr is not None and start_yr > 2001):
            b_eras = (7,)
        else:
            b_eras = (6, 7)

        # Override known campus/hospital structures
        if wid_str in campus_named_overrides:
            ov_nm, ov_cat, ov_lv = campus_named_overrides[wid_str]
            nm = nm or ov_nm
            cat = ov_cat
            lv = lv or ov_lv
        else:
            in_snuh_core = (-205 <= cx <= 240 and -330 <= cz <= 165)
            if tags.get("building") == "hospital":
                cat = "hospital" if in_snuh_core else "context"
            elif tags.get("building") == "university" or in_snuh_core:
                cat = "campus" if (in_snuh_core or "서울대학교" in nm or "방송통신대학교" in nm or "홍익대학교" in nm) else "context"
            else:
                cat = "context"

        # Height & levels calculation
        if h_tag and h_tag >= 3.0:
            h = round(h_tag, 2)
            if not lv:
                lv = max(1, int(round(h / 3.3)))
        elif lv:
            if wid_str == "w1556492614":
                h = 47.0
            else:
                h = round(max(lv * 3.3, gba_h or lv * 3.3), 2)
        elif gba_h:
            h = round(max(3.8, gba_h), 2)
            lv = max(1, int(round(h / 3.3)))
        else:
            h = 10.2 if area > 450 else (6.8 if area > 110 else 4.5)
            lv = max(1, int(round(h / 3.3)))

        # Sample roof & facade color tone from aligned 2020 Seoul orthophoto (residual RMS 0.161m)
        roof_status, rgb = sample_ortho_roof_rgb_and_status(pts)
        roof_type = "flat"
        if tags.get("roof:shape") in ("gabled", "gable"):
            roof_type = "gable"
        elif tags.get("roof:shape") in ("hipped", "hip", "hipped-and-gabled"):
            roof_type = "hip"
        elif lv <= 2 and area < 165 and cat == "context":
            if rgb and ((rgb[0] > rgb[1] + 14 and rgb[1] >= rgb[2] - 8) or (rgb[2] > rgb[0] + 14)):
                roof_type = "gable" if area < 95 else "hip"

        if roof_status == "읽음" and rgb:
            rr, gg, bb = rgb
            roof_color = f"#{rr:02x}{gg:02x}{bb:02x}"
            if rr > gg + 18 and gg > bb:
                wall = "#b57a64"
            elif cat in ("hospital", "campus") and h >= 14.0:
                wall = "#cfd5d6"
            elif cat == "campus":
                wall = "#b8846e" if rr > bb + 8 else "#c6cbc9"
            elif abs(rr - bb) < 16 and (rr + gg + bb) / 3 > 145:
                wall = "#d4d2cc"
            elif rr > bb + 10:
                wall = "#c2ab96"
            else:
                wall = "#c6c4be"
        else:
            roof_color = "#7a7d80"
            wall = "#9ea2a6"

        src_parts = [f"OSM {wid_str} (osm_yeongeon_full_20261210.json)"]
        if gba_h:
            src_parts.append(f"GBA LoD1 {gba_h:.1f}m")
        if roof_status == "읽음":
            src_parts.append("서울시 정사영상(2020) 지붕 색 읽음")
        else:
            src_parts.append("서울시 정사영상(2020) 지붕 색 읽지 못함(그림자/수목)")
        if cat == "hospital":
            src_txt = ", ".join(src_parts)
        else:
            src_txt = f"고지도·OSM 평면 기반 추정 매스 — ({', '.join(src_parts)})"

        rec_osm = make_bldg(
            wid_str, nm or f"주변 건물 ({wid_str})", pts, h=h, wall=wall,
            roof_type=roof_type, roof_color=roof_color,
            eras=b_eras, category=cat, levels=lv, osm_id=wid_str,
            source=src_txt,
        )
        rec_osm["roofColorStatus"] = roof_status
        buildings.append(rec_osm)

    # Refresh roofColor on known_campus & extra_modern Era 6-7 buildings from aligned 2020 orthophoto too!
    for b_ex in buildings:
        if b_ex["id"] in ("daehan_main", "annex_east", "hamchunmun", "ward1_site", "r19282599") or b_ex["category"] == "palace":
            if b_ex["id"] == "r19282599":
                b_ex["roofColor"] = "#4b7d67"
                b_ex["roofColorStatus"] = "읽음"
            continue
        if (6 in b_ex["eras"] or 7 in b_ex["eras"]) and "roofColorStatus" not in b_ex:
            st_ex, rgb_ex = sample_ortho_roof_rgb_and_status(b_ex["plan"])
            b_ex["roofColorStatus"] = st_ex
            if st_ex == "읽음" and rgb_ex:
                b_ex["roofColor"] = f"#{rgb_ex[0]:02x}{rgb_ex[1]:02x}{rgb_ex[2]:02x}"

    # ── Replace Multi-Building Coarse OSM Polygons with Individual Seoul Official Footprints (tile_map:tl_spbd_buld) & Add Missing Houses ──
    spbd_path = resolve_input_path("sources/external_staging/seoul_spbd/seoul_tl_spbd_buld_20261210.json")
    if os.path.exists(spbd_path):
        with open(spbd_path, encoding="utf-8") as sf:
            spbd_fc = json.load(sf)

        def _pt_in_poly(px_m, pz_m, poly_m):
            ins = False
            np_m = len(poly_m)
            for ii in range(np_m):
                ax, az = poly_m[ii]
                bx, bz = poly_m[(ii + 1) % np_m]
                if ((az > pz_m) != (bz > pz_m)) and (px_m < (bx - ax) * (pz_m - az) / (bz - az + 1e-12) + ax):
                    ins = not ins
            return ins

        def _bbox_m(poly_m):
            xs_m = [p[0] for p in poly_m]
            zs_m = [p[1] for p in poly_m]
            return (min(xs_m), max(xs_m), min(zs_m), max(zs_m))

        def _sp_covered_frac(sp_poly, sp_bb, sp_center, mod_poly, mod_bb):
            if mod_bb[1] < sp_bb[0] or sp_bb[1] < mod_bb[0] or mod_bb[3] < sp_bb[2] or sp_bb[3] < mod_bb[2]:
                return 0.0
            pts_in = []
            for ix in range(8):
                qx = sp_bb[0] + (sp_bb[1] - sp_bb[0]) * (ix + 0.5) / 8.0
                for iz in range(8):
                    qz = sp_bb[2] + (sp_bb[3] - sp_bb[2]) * (iz + 0.5) / 8.0
                    if _pt_in_poly(qx, qz, sp_poly):
                        pts_in.append((qx, qz))
            if not pts_in:
                pts_in = [sp_center]
            hits = sum(1 for qx, qz in pts_in if _pt_in_poly(qx, qz, mod_poly))
            return hits / len(pts_in)

        # Pre-parse all valid Seoul official building footprints inside the DEM domain
        parsed_spbd = []
        for ft in spbd_fc.get("features", []):
            geom = ft.get("geometry")
            if not geom:
                continue
            props = ft.get("properties") or {}
            fid_num = props.get("fid") or str(ft.get("id", "")).split(".")[-1]
            rings = [geom["coordinates"][0]] if geom["type"] == "Polygon" else [poly[0] for poly in geom["coordinates"] if poly]
            for r_idx, ring in enumerate(rings):
                raw_pts = [list(lonlat_to_xz(lon, lat)) for lon, lat in ring[:-1]]
                pts = []
                for p in raw_pts:
                    if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) >= 0.25:
                        pts.append(p)
                if len(pts) >= 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 0.25:
                    pts.pop()
                if len(pts) < 3:
                    continue
                area, (cx, cz) = poly_area_and_center(pts)
                if area < 8.5:
                    continue
                if not (X_MIN + 4.0 <= cx <= X_MAX - 4.0 and Z_MIN + 4.0 <= cz <= Z_MAX - 4.0):
                    continue
                bid_sp = f"spbd_{fid_num}" if r_idx == 0 else f"spbd_{fid_num}_{r_idx}"
                parsed_spbd.append((bid_sp, fid_num, pts, _bbox_m(pts), area, (cx, cz), props))

        # Step 1: Identify non-protected OSM Era 7 polygons that cover >= 2 official buildings (>=22%) or coarse block polygons
        # verified on 2020 orthophoto to span multiple separate roofs/courtyards (e.g. w776794471 3,463m2, w776794474 1,103m2).
        protect_single_osm = {
            "daehan_main", "annex_east", "hamchunmun", "ward1_site",
            "keijo_med_main", "w776794476", "w750371347",
            "r19282599", "w415939728", "w380863263", "w1027666925", "w304259111", "w613332355", "w1027666926",
            "w1214916507", "w1214916500", "w1214916487", "w415939732", "w380863262", "w415940188", "w415939739",
            "snuh_service", "med_dorm", "nursing_main", "med_dorm_e", "w1409124974",
        }
        multi_cover_osm_ids = set()
        for b_chk in buildings:
            if 7 not in b_chk["eras"]:
                continue
            bid_c = b_chk["id"]
            if bid_c in protect_single_osm or b_chk["category"] == "palace" or any(e in b_chk["eras"] for e in (1, 2, 3)):
                continue
            bbb_c = _bbox_m(b_chk["plan"])
            cov_cnt = sum(
                1 for _, _, sp_pts, sp_bb, _, sp_c, _ in parsed_spbd
                if _sp_covered_frac(sp_pts, sp_bb, sp_c, b_chk["plan"], bbb_c) >= 0.22
            )
            if cov_cnt >= 2 or bid_c in ("w776794471", "w776794474"):
                multi_cover_osm_ids.add(bid_c)

        # Remove Era 7 (and drop record if Era 7-only; or if Era 6-7 context block, replace in Era 7 and drop if unverified block)
        filtered_buildings = []
        replaced_osm_cnt = 0
        for b_chk in buildings:
            if b_chk["id"] in multi_cover_osm_ids:
                rem_eras = [e for e in b_chk["eras"] if e not in (6, 7)]
                replaced_osm_cnt += 1
                if rem_eras:
                    b_chk["eras"] = rem_eras
                    filtered_buildings.append(b_chk)
                else:
                    handled_ids.discard(b_chk["id"])
            else:
                filtered_buildings.append(b_chk)
        buildings = filtered_buildings
        print(f"Replaced {replaced_osm_cnt} multi-building coarse OSM polygons with individual Seoul official footprints.")

        # Step 2: Insert Seoul official footprints wherever no kept Era 7 building already covers >= 50% of the official footprint!
        # (Replacing the old 22% rejection threshold, which falsely dropped adjacent row-houses whenever a neighbor's OSM outline shifted by 1.5m!)
        existing_e7 = [
            (b["plan"], _bbox_m(b["plan"]), max(1.0, float(b["area"])))
            for b in buildings if 7 in b["eras"]
        ]
        spbd_added = 0
        for bid_sp, fid_num, pts, bb, area, (cx, cz), props in parsed_spbd:
            if bid_sp in handled_ids:
                continue
            if any(_sp_covered_frac(pts, bb, (cx, cz), ep, ebb) >= 0.50 for ep, ebb, _ in existing_e7):
                continue
            handled_ids.add(bid_sp)
            existing_e7.append((pts, bb, area))

            gro_lv = props.get("gro_flo_co")
            try:
                lv_sp = int(float(gro_lv)) if gro_lv and float(gro_lv) > 0 else None
            except Exception:
                lv_sp = None
            if lv_sp:
                h_sp = round(max(3.4, min(48.0, lv_sp * 3.2)), 2)
            else:
                lv_sp = 3 if area > 260 else (2 if area > 75 else 1)
                h_sp = round(lv_sp * 3.2, 2)

            buld_nm = str(props.get("buld_nm") or "").strip()
            pos_nm = str(props.get("pos_bul_nm") or "").strip()
            disp_nm = buld_nm or pos_nm or f"주변 건물 ({bid_sp})"

            roof_st, rgb = sample_ortho_roof_rgb_and_status(pts)
            roof_tp = "flat"
            if lv_sp <= 2 and area < 155:
                if rgb and ((rgb[0] > rgb[1] + 14 and rgb[1] >= rgb[2] - 8) or (rgb[2] > rgb[0] + 14)):
                    roof_tp = "gable" if area < 90 else "hip"

            if roof_st == "읽음" and rgb:
                rr, gg, bb_c = rgb
                # Exact raw sRGB read from aligned 2020 orthophoto (NO boost or clamping!)
                r_col = f"#{rr:02x}{gg:02x}{bb_c:02x}"
                if rr > gg + 18 and gg > bb_c:
                    w_col = "#b57a64"
                elif abs(rr - bb_c) < 16 and (rr + gg + bb_c) / 3 > 145:
                    w_col = "#d8d5ce"
                elif rr > bb_c + 10:
                    w_col = "#c8b69e"
                else:
                    w_col = "#c6c4be"
            else:
                r_col = "#7a7d80"
                w_col = "#9ea2a6"

            compet_de = str(props.get("compet_de") or "").strip()
            sp_eras = (6, 7) if (len(compet_de) >= 4 and compet_de[:4].isdigit() and int(compet_de[:4]) <= 2001) else (7,)

            fl_note = f"지상 {lv_sp}층(gro_flo_co)" if (gro_lv and float(gro_lv) > 0) else f"층수 미수록({lv_sp}층 추정)"
            col_note = "서울시 정사영상(2020) 지붕 색 읽음(무보정 원색)" if roof_st == "읽음" else "서울시 정사영상(2020) 지붕 색 읽지 못함(그림자/수목)"
            src_sp = f"서울시 스마트서울맵 도로명주소 건축물 공간자료(tile_map:tl_spbd_buld #{fid_num}, {fl_note}), {col_note}"

            rec_sp = make_bldg(
                bid_sp, disp_nm, pts, h=h_sp, wall=w_col,
                roof_type=roof_tp, roof_color=r_col,
                eras=sp_eras, category="context", levels=lv_sp, osm_id=None,
                source=src_sp,
                note="사용승인일(compet_de) 미수록 — 7기(현재) 배치",
            )
            rec_sp["roofColorStatus"] = roof_st
            buildings.append(rec_sp)
            spbd_added += 1
        print(f"Added {spbd_added} buildings from Seoul official tl_spbd_buld (>=50% overlap rule).")

        # Step 2b (Task P5 Item 10): Supplement buildings verified on 2020 orthophoto + OSM that are MISSING from Seoul tl_spbd_buld
        # in Zones 1~4 without covering any existing spbd footprint (keeps '덮였지만 따로 없음' = 0 in Zones 1~3!):
        #   1. knou_main_sw_2020: 구역 1 한국방송통신대 남쪽 큰 건물(x 308~389, z -123~-61) 중 tl_spbd_buld에 빠진 서남쪽 본체
        #   2. knou_auditorium_e_2020: 구역 1 한국방송통신대 남측 대강당 동부(x 373~427, z 18~47) 중 tl_spbd_buld에 빠진 아치 지붕동
        #   3. ihwa_missing_e_2020: 구역 2 w1553152406(x 542~551, z 278~290) 동측 누락부
        ortho_supplement_specs = [
            (
                "knou_main_sw_2020",
                "한국방송통신대학교 대학본부 본관 서남부 (OSM·2020 정사영상 보완)",
                [[311.5, -94.0], [326.5, -94.5], [327.5, -104.2], [372.0, -104.5], [371.5, -76.5], [344.5, -70.7], [339.2, -69.5], [339.6, -64.9], [312.3, -59.9]],
                18.5, 5, (7,), "campus",
                "OSM w776794471 서남부 본체 + 서울시 정사영상(2020) 지붕 윤곽 실측(tl_spbd_buld 누락 보완)",
            ),
            (
                "knou_auditorium_e_2020",
                "한국방송통신대학교 대강당 동부 (OSM·2020 정사영상 보완)",
                [[372.8, 33.8], [385.0, 32.0], [384.6, 26.2], [423.1, 18.7], [426.7, 36.3], [374.0, 46.7]],
                14.5, 4, (7,), "campus",
                "OSM w776794474 동부 아치 지붕동 + 서울시 정사영상(2020) 지붕 윤곽 실측(tl_spbd_buld 누락 보완)",
            ),
            (
                "ihwa_missing_e_2020",
                "이화동·충신동 주변 건물 (OSM·2020 정사영상 보완)",
                [[544.5, 279.0], [550.5, 279.0], [550.5, 290.2], [544.5, 290.2]],
                9.6, 3, (6, 7), "context",
                "OSM w1553152406 동측부 + 서울시 정사영상(2020) 지붕 윤곽 실측(tl_spbd_buld 누락 보완)",
            ),
        ]
        for sup_id, sup_nm, sup_poly, sup_h, sup_lv, sup_eras, sup_cat, sup_src in ortho_supplement_specs:
            sup_st, sup_rgb = sample_ortho_roof_rgb_and_status(sup_poly)
            if sup_st == "읽음" and sup_rgb:
                sr, sg, sb = sup_rgb
                sup_rcol = f"#{sr:02x}{sg:02x}{sb:02x}"
                sup_wcol = "#cfd5d6" if sup_cat == "campus" else "#c6c4be"
            else:
                sup_rcol, sup_wcol = "#7a7d80", "#9ea2a6"
            rec_sup = make_bldg(
                sup_id, sup_nm, sup_poly, h=sup_h, wall=sup_wcol, roof_type="flat", roof_color=sup_rcol,
                eras=sup_eras, category=sup_cat, levels=sup_lv, source=sup_src,
                note="서울시 공식 건물 자료(tl_spbd_buld)에 윤곽이 빠져 있어 OSM과 2020 정사영상으로 윤곽을 그렸다.",
            )
            rec_sup["roofColorStatus"] = sup_st
            buildings.append(rec_sup)
            handled_ids.add(sup_id)
        print(f"Added {len(ortho_supplement_specs)} OSM+2020 orthophoto missing buildings not present in tl_spbd_buld.")

    # ── Apply Task R (table_era3_survival.csv) survival rules to all 93 Era 3 buildings for new Era 4 (1946–1967) & Era 5 (1968–1977) ──
    import csv as _csv
    r_csv_path = resolve_input_path("out/era_fix_20261210/research/table_era3_survival.csv")
    r_verdicts = {}
    with open(r_csv_path, encoding="utf-8-sig") as rf:
        for row in _csv.DictReader(rf):
            r_verdicts[row["id"]] = row["판정"]

    demolished_1946_1968_ids = {
        "keijo_med_north_lab", "keijo_med_north_west", "keijo_med_annex_w",
        "keijo_med_annex_sw", "keijo_med_1916_annex_n", "kth_north_row1",
        "kth_mid_lab2", "kth_east_workshop1", "kth_east_workshop2",
        "nurses_dorm_1911",
    }
    north_ward_7_ids = {
        "iso_1908", "ward_w_1911_5", "ward_e_1912_5", "ward_e_1911_4",
        "ward_w3", "keijo_inf_ne_1931",  # 신축 본관(r19282599_1977_const) 남서익·북동익 부지와 직접 중첩(98.8%·100.0%) → 5기 제외
        "corridor_w",  # 5기에는 신관 남측(z=-79.55 이남)까지만 남긴 전용 변형 corridor_w_era5가 대체
        "corridor_w_ext_1916", "corridor_e_ext_1916", "corridor_x_north_1916",
    }
    west_aux_4_ids = {
        "west_ward_aux2_1916", "west_ward_aux3_1916", "west_aux1_1936", "west_aux3_1936",
        "charity_ward_1930s",  # 1969년 말~1970.1 치과대학·부속병원(dental_college_1970, w380863262 자리) 신축으로 대체
    }
    demolished_after_1968_ids = north_ward_7_ids | west_aux_4_ids

    annex_west_3step_note = (
        "서쪽 날개채(1911 증축)는 해방 뒤에도 의대 임상강의실·수술실 등으로 쓰이다가 철거되었다. "
        "철거 시점은 《대한의원본관 실측조사보고서》(2002, 문화재청) 67쪽을 따른다: 「1979년 8월 24일 구대한의원 본관의 서측 부속건물(56평)의 철거공사(현상변경-문일 1775-5049, 내역 : 공사비 284,821원, 시공자 공영토건 변강우, 기간 1980. 5. 8-5. 28)를 시작으로」. "
        "다른 자료의 기록: 《경향신문》 1978.9.6 7면 「6일 병원당국에 따르면 이날부터 현재 사용중인병동을 철거하게돼」 · 《동아일보》 1979.4.13 6면 「서울대병원은 지난2월5일 신축병동으로 이사하면서 구병동의 시계탑건물만 남기고 모두 철거하기로 결정,2월중순부터 입원실 일부와 부속건물을 철거해왔는데 공사도중 진동으로 시계탑바로 아래벽에 폭2~5㎝ 길이3m가량 금이가」 · "
        "함춘인사이드 제110호[2018.01] 김상태 「1979년 2~3월경, ‘시계탑’은 비운을 맞게 되었다. 임상강의실(당시 주로 3학년 임상강의)을 중심으로 한 서쪽 날개채 부분이 해체되기에 이른 것이다.」"
    )

    # Complete post-liberation (1946–1977) renaming for ALL Era 3 buildings surviving into Era 4 & Era 5:
    # ZERO Japanese colonial era labels ('경성제국대학', '경성제대', '조선총독부의원', '총독부의원', '경성의학전문학교', '경성고등공업학교', '총독부 중앙시험소', '부속의원', '동숭정') left in era4 / era5!
    era4_snu_rename = {
        # A. 서울대학교 의과대학 부속병원 (1946《國立서울大學 第1病院 配置圖》 nak_0000040139 및 1968 시가도 「大學病院」 기준)
        "annex_west": ("서울대학교 의과대학 부속병원 서쪽 날개채 · 임상강의실", "서울대학교 의과대학 부속병원 서쪽 날개채 · 임상강의실"),
        "pharm_1908": ("서울대학교 의과대학 부속병원 본관 북측 연결부 (구 약국)", "서울대학교 의과대학 부속병원 본관 북측 연결부 (구 약국)"),
        "ward_w1": ("서울대학교 의과대학 부속병원 서 제1병동", "서울대학교 의과대학 부속병원 서 제1병동"),
        "ward_w2": ("서울대학교 의과대학 부속병원 서 제2병동", "서울대학교 의과대학 부속병원 서 제2병동"),
        "ward_w3": ("서울대학교 의과대학 부속병원 서 제4병동", "서울대학교 의과대학 부속병원 서 제4병동"),
        "ward_w_1911_3": ("서울대학교 의과대학 부속병원 서 제3병동", "서울대학교 의과대학 부속병원 서 제3병동"),
        "ward_w_1911_5": ("서울대학교 의과대학 부속병원 서 제5병동", "서울대학교 의과대학 부속병원 서 제5병동"),
        "ward_e1": ("서울대학교 의과대학 부속병원 동 제1병동 (이비과·정형외과)", "서울대학교 의과대학 부속병원 동 제1병동"),
        "ward_e2": ("서울대학교 의과대학 부속병원 동 제2병동 (내과·피부과)", "서울대학교 의과대학 부속병원 동 제2병동"),
        "ward_e3": ("서울대학교 의과대학 부속병원 동 제3병동", "서울대학교 의과대학 부속병원 동 제3병동"),
        "ward_e_1911_4": ("서울대학교 의과대학 부속병원 동 제4병동", "서울대학교 의과대학 부속병원 동 제4병동"),
        "ward_e_1912_5": ("서울대학교 의과대학 부속병원 동 제5병동", "서울대학교 의과대학 부속병원 동 제5병동"),
        "iso_1908": ("서울대학교 의과대학 부속병원 북측 격리병동", "서울대학교 의과대학 부속병원 북측 격리병동"),
        "corridor_w": ("서울대학교 의과대학 부속병원 서쪽 연결복도", "서울대학교 의과대학 부속병원 서쪽 연결복도"),
        "corridor_e": ("서울대학교 의과대학 부속병원 동쪽 연결복도", "서울대학교 의과대학 부속병원 동쪽 연결복도"),
        "corridor_w_ext_1916": ("서울대학교 의과대학 부속병원 서쪽 북단 연결복도", "서울대학교 의과대학 부속병원 서쪽 북단 연결복도"),
        "corridor_e_ext_1916": ("서울대학교 의과대학 부속병원 동쪽 북단 연결복도", "서울대학교 의과대학 부속병원 동쪽 북단 연결복도"),
        "corridor_x_mid_1916": ("서울대학교 의과대학 부속병원 중앙 동서 횡단복도", "서울대학교 의과대학 부속병원 중앙 동서 횡단복도"),
        "corridor_x_north_1916": ("서울대학교 의과대학 부속병원 북쪽 동서 횡단복도", "서울대학교 의과대학 부속병원 북쪽 동서 횡단복도"),
        "outpatient_1924": ("서울대학교 의과대학 부속병원 외래진료소·약국", "서울대학교 의과대학 부속병원 외래진료소 (1973.1 화재 반소 후 복구)"),
        "keijo_hosp_surg_1930": ("서울대학교 의과대학 부속병원 중앙수술장·안과부인과병동", "서울대학교 의과대학 부속병원 중앙수술장·외과병동"),
        "keijo_kitchen_1930": ("서울대학교 의과대학 부속병원 취사장·식당", "서울대학교 의과대학 부속병원 취사장·식당"),
        "nurses_dorm_1911": ("서울대학교 의과대학 부속병원 간호부기숙사 (제1병원배치도 ⑩ 寄宿舍)", "서울대학교 의과대학 부속병원 간호부기숙사"),
        "outpatient_rc_1932": ("서울대학교 의과대학 부속병원 간호부양성소 (제1병원배치도 ⑫ 養成所)", "서울대학교 의과대학 부속병원 동남 부속동 (1946～1977 이름 확인하지 못함)"),
        "keijo_psych_1927": ("서울대학교 의과대학 부속병원 정신과·신경과 병동", "서울대학교 의과대학 부속병원 정신과·신경과 병동"),
        "charity_ward_1930s": ("서울대학교 의과대학 부속병원 남서 제1·2분병동·외래", "서울대학교 의과대학 부속병원 남서 분병동"),
        "keijo_res_e1_1929": ("서울대학교 의과대학 부속병원 동측 연구실 (제1병원배치도 ⑬ 硏究室)", "서울대학교 의과대학 부속병원 동측 연구실"),
        "pathology_lab_1919": ("서울대학교 의과대학 부속병원 연구실", "서울대학교 의과대학 부속병원 연구실"),
        "keijo_animal_1930": ("서울대학교 의과대학 부속병원 동물실 (제1병원배치도 ⑮ 動物室)", "서울대학교 의과대학 부속병원 동물실"),
        "keijo_inf_ne_1931": ("서울대학교 의과대학 부속병원 북동 노병동·학생처 (제1병원배치도 ⑯ 老病棟)", "서울대학교 의과대학 부속병원 북동 부속동 (1946～1977 이름 확인하지 못함)"),
        "keijo_inf_w_1931": ("서울대학교 의과대학 부속병원 서북 전염병동 (제1병원배치도 38 傳染病棟)", "서울대학교 의과대학 부속병원 서북 부속동 (1946～1977 이름 확인하지 못함)"),
        "morgue_1916": ("서울대학교 의과대학 부속병원 시실·영안실 (제1병원배치도 34 屍室)", "서울대학교 의과대학 부속병원 서북 영안실 (1946～1977 이름 확인하지 못함)"),
        "west_boiler_1936": ("서울대학교 의과대학 부속병원 서측 기관실·보일러동", "서울대학교 의과대학 부속병원 서측 기관실·보일러동"),
        "west_ward_aux2_1916": ("서울대학교 의과대학 부속병원 서측 사면 부속실 (1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 부속병원 서측 사면 부속실 (1946～1977 이름 확인하지 못함)"),
        "west_ward_aux3_1916": ("서울대학교 의과대학 부속병원 서측 중턱 부속실 (1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 부속병원 서측 중턱 부속실 (1946～1977 이름 확인하지 못함)"),
        "west_aux1_1936": ("서울대학교 의과대학 부속병원 서측 처치실 1 (1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 부속병원 서측 처치실 1 (1946～1977 이름 확인하지 못함)"),
        "west_aux2_1936": ("서울대학교 의과대학 부속병원 서측 부속병실 2 (1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 부속병원 서측 부속병실 2 (1946～1977 이름 확인하지 못함)"),
        "west_aux3_1936": ("서울대학교 의과대학 부속병원 서측 부속병실 3 (1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 부속병원 서측 부속병실 3 (1946～1977 이름 확인하지 못함)"),
        "official_res_1": ("서울대학교 의과대학 부속병원 남서 관사 1호 (1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 부속병원 남서 관사 1호 (1946～1977 이름 확인하지 못함)"),
        "official_res_2": ("서울대학교 의과대학 부속병원 남서 관사 2호 (1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 부속병원 남서 관사 2호 (1946～1977 이름 확인하지 못함)"),
        "official_res_3": ("서울대학교 의과대학 부속병원 남서 관사 3호 (1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 부속병원 남서 관사 3호 (1946～1977 이름 확인하지 못함)"),
        "official_res_4": ("서울대학교 의과대학 부속병원 남서 관사 4호 (1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 부속병원 남서 관사 4호 (1946～1977 이름 확인하지 못함)"),
        # B. 연건 의과대학·미술대학 구역 (1968 시가도 「醫科大學」·「美大」 기준)
        "keijo_med_main": ("서울대학교 의과대학 본관 (1968 시가도 「醫科大學」)", "서울대학교 의과대학 본관 (행정관)"),
        "keijo_med_west_basic": ("서울대학교 의과대학 기초의학교실·합동강의동", "서울대학교 의과대학 기초의학교실·합동강의동"),
        "keijo_med_east_quad": ("서울대학교 의과대학 본관 동측 중정익부", "서울대학교 의과대학 본관 동측 중정익부"),
        "keijo_med_north_lab": ("서울대학교 의과대학 북측 구 실험동 (1946～1968 사이 철거 · 1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 북측 구 실험동 (1946～1977 이름 확인하지 못함)"),
        "keijo_med_north_west": ("서울대학교 의과대학 북서 구 실습동 (1946～1968 사이 철거 · 1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 북서 구 실습동 (1946～1977 이름 확인하지 못함)"),
        "keijo_med_annex_nw": ("서울대학교 의과대학 서측 부속연구실 (1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 서측 부속연구실 (1946～1977 이름 확인하지 못함)"),
        "keijo_med_annex_w": ("서울대학교 의과대학 서측 구 부속실 (1946～1968 약대 신축 전 철거 · 1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 서측 구 부속실 (1946～1977 이름 확인하지 못함)"),
        "keijo_med_annex_sw": ("서울대학교 의과대학 남서 구 실험동 (1946～1968 약대 신축 전 철거 · 1946～1977 이름 확인하지 못함)", "서울대학교 의과대학 남서 구 실험동 (1946～1977 이름 확인하지 못함)"),
        "keijo_med_1916_old": ("서울대학교 미술대학 본교사 (1968 시가도 「美大」)", "서울대학교 미술대학 본교사 (1975 관악 이전)"),
        "keijo_med_1916_annex_n": ("연건동 미술대학 북측 구 부속동 (1946～1968 사이 철거 · 1946～1977 이름 확인하지 못함)", "연건동 미술대학 북측 구 부속동 (1946～1977 이름 확인하지 못함)"),
        "keijo_med_1916_south": ("서울대학교 미술대학 남관 (1968 시가도 「美大」 남관)", "서울대학교 미술대학 남관 (1975 관악 이전)"),
        "keijo_med_1916_sw": ("서울대학교 미술대학 남서 별관 (1968 시가도 「美大」 부속동)", "서울대학교 미술대학 남서 별관 (1975 관악 이전)"),
        # C. 대학로 동편 동숭동 서울대학교 대학본부·문리대·법대 및 중앙공업연구소 구역 (1968 시가도 「大學本部」·「中央工業硏究所」 기준)
        "keijo_univ_law_lit": ("서울대학교 문리과대학·중앙도서관 교사 (동숭동 「大學本部」 북관)", "서울대학교 문리과대학·중앙도서관 교사 (1975 관악 이전)"),
        "keijo_univ_east_lib": ("서울대학교 문리과대학 동북교사 (동숭동 캠퍼스)", "서울대학교 문리과대학 동북교사 (1975 관악 이전)"),
        "keijo_univ_lib_east": ("서울대학교 중앙도서관 동측 서고 (동숭동 캠퍼스)", "서울대학교 중앙도서관 동측 서고 (1975 관악 이전)"),
        "keijo_univ_science_hall": ("서울대학교 문리과대학 이학부·자연과학관 (동숭동 캠퍼스)", "서울대학교 문리과대학 이학부·자연과학관 (1975 관악 이전)"),
        "keijo_univ_north_inst": ("서울대학교 문리과대학 북측 연구관 (1946～1977 이름 확인하지 못함)", "서울대학교 문리과대학 북측 연구관 (1946～1977 이름 확인하지 못함)"),
        "keijo_univ_south_hall": ("서울대학교 대학본부 대강당·학생회관 (동숭동 「大學本部」 남관)", "서울대학교 대학본부 대강당·학생회관 (1975 관악 이전)"),
        "keijo_univ_boiler": ("서울대학교 동숭동 캠퍼스 기관실·보일러동 (1946～1977 이름 확인하지 못함)", "서울대학교 동숭동 캠퍼스 기관실·보일러동 (1946～1977 이름 확인하지 못함)"),
        "dongsung_south_u": ("서울대학교 법과대학 교사 (동숭동 남측 ㄷ자 교사)", "서울대학교 법과대학 교사 (1975 관악 이전)"),
        "dongsung_south_1": ("동숭동 남측 부속동 1 (1946～1977 이름 확인하지 못함)", "동숭동 남측 부속동 1 (1946～1977 이름 확인하지 못함)"),
        "dongsung_south_2": ("동숭동 남측 부속동 2 (1946～1977 이름 확인하지 못함)", "동숭동 남측 부속동 2 (1946～1977 이름 확인하지 못함)"),
        "kth_north_row1": ("중앙공업연구소 북측 제1동 (1946～1968 사이 철거 · 1946～1977 이름 확인하지 못함)", "중앙공업연구소 북측 제1동 (1946～1977 이름 확인하지 못함)"),
        "kth_north_row2": ("중앙공업연구소 북측 실험동 2 (1968 시가도 「中央工業硏究所」 · 세부 동명 1946～1977 이름 확인하지 못함)", "국립공업표준시험소 북측 실험동 2 (1946～1977 이름 확인하지 못함)"),
        "kth_north_row3": ("중앙공업연구소 북측 실험동 3 (1968 시가도 「中央工業硏究所」 · 세부 동명 1946～1977 이름 확인하지 못함)", "국립공업표준시험소 북측 실험동 3 (1946～1977 이름 확인하지 못함)"),
        "kth_north_row4": ("중앙공업연구소 북동 실험동 4 (1968 시가도 「中央工業硏究所」 · 세부 동명 1946～1977 이름 확인하지 못함)", "국립공업표준시험소 북동 실험동 4 (1946～1977 이름 확인하지 못함)"),
        "kth_mid_lab1": ("중앙공업연구소 중앙 분석시험동 (1968 시가도 「中央工業硏究所」 · 세부 동명 1946～1977 이름 확인하지 못함)", "국립공업표준시험소 중앙 분석시험동 (1946～1977 이름 확인하지 못함)"),
        "kth_mid_lab2": ("중앙공업연구소 동북 구 부속동 (1946～1968 사이 철거 · 1946～1977 이름 확인하지 못함)", "중앙공업연구소 동북 구 부속동 (1946～1977 이름 확인하지 못함)"),
        "kth_west_long": ("중앙공업연구소 서측 시험동 (1968 시가도 「中央工業硏究所」 · 세부 동명 1946～1977 이름 확인하지 못함)", "국립공업표준시험소 서측 시험동 (1946～1977 이름 확인하지 못함)"),
        "kth_north_hall": ("중앙공업연구소 북측 본관동 (1968 시가도 「中央工業硏究所」 · 세부 동명 1946～1977 이름 확인하지 못함)", "국립공업표준시험소 북측 본관동 (1946～1977 이름 확인하지 못함)"),
        "kth_main_h_west": ("중앙공업연구소 중앙 시험본관 (1968 시가도 「中央工業硏究所」)", "국립공업표준시험소 중앙 시험본관"),
        "kth_north_east_wing": ("중앙공업연구소 동북 ㄱ자 실험동 (1968 시가도 「中央工業硏究所」 · 세부 동명 1946～1977 이름 확인하지 못함)", "국립공업표준시험소 동북 ㄱ자 실험동 (1946～1977 이름 확인하지 못함)"),
        "kth_south_east_wing": ("중앙공업연구소 동남 기계시험동 (1968 시가도 「中央工業硏究所」 · 세부 동명 1946～1977 이름 확인하지 못함)", "국립공업표준시험소 동남 기계시험동 (1946～1977 이름 확인하지 못함)"),
        "kth_east_workshop1": ("중앙공업연구소 동측 구 실습장 1 (1946～1968 사이 철거 · 1946～1977 이름 확인하지 못함)", "중앙공업연구소 동측 구 실습장 1 (1946～1977 이름 확인하지 못함)"),
        "kth_east_workshop2": ("중앙공업연구소 동측 구 실습장 2 (1946～1968 사이 철거 · 1946～1977 이름 확인하지 못함)", "중앙공업연구소 동측 구 실습장 2 (1946～1977 이름 확인하지 못함)"),
        "central_lab_w": ("중앙공업연구소 남서 시험관 (1968 시가도 「中央工業硏究所」 · 세부 동명 1946～1977 이름 확인하지 못함)", "국립공업표준시험소 남서 시험관 (1946～1977 이름 확인하지 못함)"),
        "central_lab_e": ("중앙공업연구소 남동 시험본관 (1968 시가도 「中央工業硏究所」)", "국립공업표준시험소 남동 시험본관"),
    }

    for b in buildings:
        bid = b["id"]
        if 3 not in b["eras"] or bid not in r_verdicts:
            continue
        # Per Task P4 Item 8: keep Era 3 Medical College models (keijo_med_main, keijo_med_east_quad, keijo_med_west_basic)
        # untouched for Era 3 (and Era 6-7 for keijo_med_main), while Era 4 & 5 use dedicated 1960s stone courtyard models (snu_med_main_1960s, snu_med_basic_w_1960s)!
        if bid in ("keijo_med_main", "keijo_med_east_quad", "keijo_med_west_basic"):
            cur_eras = set(b["eras"])
            cur_eras.discard(4)
            cur_eras.discard(5)
            b["eras"] = sorted(cur_eras)
            en = b.get("eraNames") or {}
            en.pop("era4", None)
            en.pop("era5", None)
            continue
        verdict = r_verdicts[bid]
        cur_eras = set(b["eras"])

        if bid in demolished_1946_1968_ids:
            cur_eras.add(4)
            cur_eras.discard(5)
            add_note = f"작업 R 판정: {verdict}"
        elif bid in demolished_after_1968_ids:
            cur_eras.add(4)
            cur_eras.discard(5)
            add_note = f"작업 R 판정: {verdict}"
        elif "확인하지 못함" in verdict:
            cur_eras.add(4)
            cur_eras.add(5)
            add_note = "1946～1967년의 존속은 확인하지 못했다."
        else:
            # 1946～1977 내내 있음 (59동)
            cur_eras.add(4)
            cur_eras.add(5)
            add_note = ""

        b["eras"] = sorted(cur_eras)
        en = b.setdefault("eraNames", {})
        if 4 in b["eras"]:
            if bid in era4_snu_rename:
                en["era4"] = era4_snu_rename[bid][0]
            elif "era4" not in en:
                en["era4"] = f"{b['name']} (1946～1977 이름 확인하지 못함)"
        if 5 in b["eras"]:
            if bid in era4_snu_rename:
                en["era5"] = era4_snu_rename[bid][1]
            elif "era5" not in en:
                en["era5"] = en.get("era4", f"{b['name']} (1946～1977 이름 확인하지 못함)")
        elif "era5" in en:
            del en["era5"]

        if bid == "annex_west":
            b["note"] = annex_west_3step_note
        elif bid == "ward_w3":
            b["note"] = "1908년에 창건한 뒤 총독부의원·부속의원 시기에도 쓰였다. 이 건물의 위치(모형 좌표 z=-98.6~-86.9m)는 1968~1973년에 신축한 본관의 남서익 부지와 겹친다. 그래서 대칭 위치에 있는 동 제4호 증축병실과 함께 5기 화면에는 표시하지 않았다."
        elif bid == "keijo_inf_ne_1931":
            b["note"] = "1931년에 준공한 북동 전염병실이다(1946 배치도의 ⑯ 노병동). 1968 시가도에 없고, 건물의 위치(모형 좌표 x=59.0~91.8m, z=-169.0~-154.0m)가 신축 본관의 북동익 부지와 100% 겹쳐 5기 화면에는 표시하지 않았다."
        elif bid == "corridor_w":
            b["note"] = "1908년에 창건한 뒤 총독부의원·부속의원 시기에도 쓰였다. 5기(1968–1977) 화면에는 신관 남측(모형 좌표 z=-79.55m 이남)에 남아 있던 구간만 표시한다."
        elif add_note:
            prev = (b.get("note") or "").strip()
            if add_note not in prev:
                b["note"] = f"{prev} · {add_note}" if prev else add_note

    # 5기(1968–1977) 전용 서측 연결복도: 북쪽 4열(ward_w3) 철거 후 남쪽 3열(ward_w_1911_3 · corridor_x_mid_1916, z=-79.55m)까지만 잔존
    buildings.append(make_bldg(
        "corridor_w_era5", "서쪽 연결복도 (5기 남쪽 잔존 구간)",
        [[-12.64, -79.55], [-10.07, -79.57], [-9.56, -12.44], [-12.13, -12.42]],
        h=4.2, wall="#c98068", roof_type="hip", roof_color="#4b4d52",
        eras=(5,), category="demolished", levels=1, is_era_variant=True,
        era_names={"era5": "서울대학교 의과대학 부속병원 서쪽 연결복도"},
        source="report3 p-194 1908 배치도, 1968 시가도, 5기 신관 공사 경계(z=-79.55m 이남 동측 연결복도 대칭 잔존 구간)",
        note="1968~1977년 새 본관 공사로 북쪽 4열과 북단 연결부가 철거된 뒤 남쪽 1~3병동(z=-79.55m 이남)까지 남았다가 1978~1979년 구병동을 철거할 때 해체된 서측 연결복도 구간이다(5기 전용 모델).",
    ))

    # ── Task P5 Items 2 & 3: Populate Surrounding Neighborhood Buildings for Era 4–5 (1968 map tinted urban zone + 1989 ortho)
    #    and Era 6 (1989 & 1996 Seoul orthophotos roof visibility) WITHOUT touching Era 1–3! ──
    map68_path = resolve_input_path("viewer/assets/maps/map_1968_seoul.jpg")
    ortho89_path = resolve_input_path("sources/external_staging/ortho_east/seoul_ortho_1989_full_2040x1200m_0.4mpx.png")
    ortho96_path = resolve_input_path("sources/external_staging/ortho_east/seoul_ortho_1996_full_2040x1200m_0.4mpx.png")
    if os.path.exists(map68_path) and os.path.exists(ortho89_path) and os.path.exists(ortho96_path):
        im68_rgb = Image.open(map68_path).convert("RGB")
        px68 = im68_rgb.load()
        im89_l = Image.open(ortho89_path).convert("L")
        px89 = im89_l.load()
        im96_l = Image.open(ortho96_path).convert("L")
        px96 = im96_l.load()
        ow_h, oh_h = im89_l.size

        def _is_in_1968_orange(x, z):
            u0, v0 = int((x + 480.0) * 2.0), int((z + 440.0) * 2.0)
            ohits = 0
            tot_c = 0
            for du in range(-10, 11, 4):
                for dv in range(-10, 11, 4):
                    uu = max(0, min(3199, u0 + du))
                    vv = max(0, min(1759, v0 + dv))
                    r_v, g_v, b_v = px68[uu, vv]
                    if (r_v + g_v + b_v) / 3.0 < 120.0:
                        continue
                    tot_c += 1
                    if r_v >= 195 and (r_v - b_v) >= 102 and 135 <= g_v <= 205 and 30 <= (r_v - g_v) <= 85:
                        ohits += 1
            return tot_c > 0 and (ohits / tot_c) >= 0.35

        def _ortho_roof_p75(pts_xz, px_gray):
            pts_o = []
            for px_m, pz_m in pts_xz:
                lon = ORIGIN_LON + px_m / M_PER_LON
                lat = ORIGIN_LAT - pz_m / M_PER_LAT
                ev, nv = wgs84_to_5179(lon, lat)
                pts_o.append(((ev - 955163.5) / 0.4, (1954086.5 - nv) / 0.4))
            ox_c = sum(p[0] for p in pts_o) / len(pts_o)
            oy_c = sum(p[1] for p in pts_o) / len(pts_o)
            vals = []
            for f in (0.0, 0.35, 0.65):
                for px_o, py_o in pts_o:
                    sx = int(max(0, min(ow_h - 1, ox_c + (px_o - ox_c) * f)))
                    sy = int(max(0, min(oh_h - 1, oy_c + (py_o - oy_c) * f)))
                    vals.append(px_gray[sx, sy])
            if not vals:
                return 0
            vals.sort()
            return vals[int(len(vals) * 0.72)]

        # Collect non-context Era 4, Era 5, and Era 6 footprints to prevent ANY overlap with institutional/campus/demolished buildings
        def _poly_bb(poly):
            xs_p = [p[0] for p in poly]
            zs_p = [p[1] for p in poly]
            return (min(xs_p), max(xs_p), min(zs_p), max(zs_p))

        def _pt_in(px_m, pz_m, poly):
            ins = False
            np_l = len(poly)
            for ii in range(np_l):
                ax, az = poly[ii]
                bx, bz = poly[(ii + 1) % np_l]
                if ((az > pz_m) != (bz > pz_m)) and (px_m < (bx - ax) * (pz_m - az) / (bz - az + 1e-12) + ax):
                    ins = not ins
            return ins

        def _overlaps_any(b_poly, b_bb, b_c, blockers):
            pts_chk = [b_c] + b_poly
            for bp, bbb in blockers:
                if bbb[1] < b_bb[0] or b_bb[1] < bbb[0] or bbb[3] < b_bb[2] or b_bb[3] < bbb[2]:
                    continue
                if any(_pt_in(qx, qz, bp) for qx, qz in pts_chk):
                    return True
            return False

        blockers_45 = [(b["plan"], _poly_bb(b["plan"])) for b in buildings if b["category"] != "context" and (4 in b["eras"] or 5 in b["eras"])]
        blockers_6 = [(b["plan"], _poly_bb(b["plan"])) for b in buildings if b["category"] != "context" and (6 in b["eras"])]

        # Known post-2001 redevelopment footprints where 2020 official buildings should NOT be back-projected into Era 6:
        # (Hongik Univ Daehakro 2012, KNOU rebuilt campus post-2006, Cancer Hospital 2011, CMI 2015, Daehan Center 2019, Dotori House 2023)
        post_2001_excl_boxes = [
            (295, 445, -135, 55),     # KNOU Dongsung redevelopment zone (post-2006)
            (180, 275, 110, 235),     # Hongik Univ Daehakro Campus (2012) & modern corner towers
            (-168, -95, -78, -5),     # SNUH Cancer Hospital (2011)
            (205, 265, 25, 105),      # CMI (2015)
        ]

        added_e45_village = 0
        added_e6_village = 0
        for b in buildings:
            if b["category"] != "context" or any(e in b["eras"] for e in (1, 2, 3)):
                continue
            bid_v = b["id"]
            if bid_v in post_2001_ids:
                continue
            cx_v, cz_v = b["center"]
            b_poly = b["plan"]
            b_bb = _poly_bb(b_poly)

            p75_89 = _ortho_roof_p75(b_poly, px89)
            p75_96 = _ortho_roof_p75(b_poly, px96)

            # A. Era 6 (1978–2001) village inclusion: roof confirmed on 1996 or 1989 orthophoto, outside post-2001 redevelopment & Era-6 campus blockers
            in_post2001_box = any(x0 <= cx_v <= x1 and z0 <= cz_v <= z1 for x0, x1, z0, z1 in post_2001_excl_boxes)
            if 6 not in b["eras"] and not in_post2001_box and (p75_96 >= 80 or p75_89 >= 84):
                if not _overlaps_any(b_poly, b_bb, (cx_v, cz_v), blockers_6):
                    b["eras"] = sorted(set(b["eras"]) | {6})
                    b.setdefault("eraNames", {})["era6"] = b["name"]
                    src_cur = b.get("source", "")
                    if "1996" not in src_cur:
                        b["source"] = f"{src_cur}; 1989·1996 서울시 정사영상(seoul_ortho_1989/1996) 지붕 확인"
                    b["note"] = "1989·1996 서울시 정사영상 지붕 확인으로 6기·7기 배치 (층수·윤곽은 서울시 공식 자료·2020 정사영상 기준)"
                    added_e6_village += 1

            # B. Era 4 & 5 (1946–1977) village inclusion: inside 1968 map orange tinted residential area + roof confirmed on 1989 orthophoto
            #    Exclude Changgyeong Elementary schoolyard [0..145, 50..140], Changgyeongwon west of Changgyeong-ro (cx < -175), and campus core blockers
            in_schoolyard = (-5 <= cx_v <= 145 and 50 <= cz_v <= 140)
            in_palace_west = (cx_v < -170 and cz_v < 160)
            if (not in_schoolyard) and (not in_palace_west) and (not in_post2001_box) and _is_in_1968_orange(cx_v, cz_v) and p75_89 >= 82:
                if not _overlaps_any(b_poly, b_bb, (cx_v, cz_v), blockers_45):
                    b["eras"] = sorted(set(b["eras"]) | {4, 5, 6})
                    en_v = b.setdefault("eraNames", {})
                    en_v["era4"] = "1968 시가지 구역 주변 건물 (1989 정사영상 윤곽)"
                    en_v["era5"] = "1968 시가지 구역 주변 건물 (1989 정사영상 윤곽)"
                    en_v.setdefault("era6", b["name"])
                    src_cur = b.get("source", "")
                    if "1968 서울특별시가도" not in src_cur:
                        b["source"] = f"1968 서울특별시가도(map_1968_seoul.jpg) 시가지 칠 구역 + 1989 서울시 정사영상(seoul_ortho_1989_full_2040x1200m_0.4mpx.png) 지붕 확인; {src_cur}"
                    added_e45_village += 1

        print(f"Village buildings populated (pre-P6 split): Era 4-5 added={added_e45_village}, Era 6 newly added={added_e6_village}")

    # ── Task P6 Items 1, 2, 3: Separate Era 4, 5, and 6 surrounding village heights & models from Era 7! ──
    #    - Era 7 records keep their EXACT original 2020 height, levels, roofColor, plan, and .glb UNTOUCHED.
    #    - Era 4 (1946–1967): 1~2F (3m/F), low gable/giwa/flat roofs matching menu6-5.jpg, NO 2020 levels, NO post-2001 hotels/towers.
    #    - Era 5 (1968–1977): 1~3F (3m/F), low gable/giwa/flat roofs, NO 2020 levels, NO post-2001 hotels/towers.
    #    - Era 6 (1978–2001): All 237 >=5F buildings individually verified against 1996 orthophoto (roof+shadow);
    #      non-matching ones replaced with low 1996 buildings (_e6.glb) or removed (including all 3 post-2001 hotels).
    p6_dec_path = resolve_input_path("out/era_fix_20261210/p6/scratch/village_decisions_p6.json")
    if os.path.exists(p6_dec_path):
        with open(p6_dec_path, "r", encoding="utf-8") as df:
            p6_decs = json.load(df)

        split_variants = []
        giwa_palette = ("#4b4e52", "#55585c", "#504e4b", "#5c5954")
        flat60_palette = ("#74726d", "#6d6b66", "#7a756c", "#696763")
        flat70_palette = ("#7c7d7f", "#737577", "#807c75", "#6e7072")

        for b in buildings:
            bid = b["id"]
            dec = p6_decs.get(bid)
            if not dec:
                continue

            # 1) Strip Era 4 and Era 5 from the original Era 7 record (Era 4/5 always get separate historical models!)
            orig_eras = [e for e in b["eras"] if e not in (4, 5)]
            en_orig = b.get("eraNames") or {}
            en_orig.pop("era4", None)
            en_orig.pop("era5", None)

            # 2) For Era 6: if removed or replaced with low_e6, strip Era 6 from original Era 7 record too!
            e6_mode = dec.get("e6_mode", "none")
            if e6_mode in ("remove", "low_e6"):
                orig_eras = [e for e in orig_eras if e != 6]
                en_orig.pop("era6", None)
            b["eras"] = sorted(orig_eras)

            h_seed = sum(ord(c) for c in bid)

            def _make_variant(new_id, v_eras, v_lv, v_roof, v_rcol, v_name, v_era_names, v_src, v_note):
                v_h = round(float(v_lv) * 3.0, 2)
                w_col = ("#c8b69e", "#d4cfc4", "#c2ab96", "#b8967c")[h_seed % 4]
                rec_v = {
                    "id": new_id,
                    "name": v_name,
                    "eraNames": v_era_names,
                    "category": "context",
                    "eras": sorted(v_eras),
                    "plan": b["plan"],
                    "center": b["center"],
                    "area": b["area"],
                    "groundY": b["groundY"],
                    "minGroundY": b["minGroundY"],
                    "height": v_h,
                    "levels": int(v_lv),
                    "wall": w_col,
                    "roof": v_roof,
                    "roofColor": v_rcol,
                    "roofColorStatus": "읽음",
                    "osmId": None,
                    "source": v_src,
                    "note": v_note,
                    "isEraVariant": True,
                }
                return rec_v

            e4_lv = dec.get("e4_lv")
            e5_lv = dec.get("e5_lv")
            e45_roof = dec.get("e45_roof", "gable")

            if e4_lv is not None and e5_lv is not None:
                is_fadae = (bid == "w489457302")
                if e4_lv == e5_lv:
                    r_col = giwa_palette[h_seed % len(giwa_palette)] if e45_roof in ("gable", "hip") else flat60_palette[h_seed % len(flat60_palette)]
                    v_nm = "서울대학교 법과대학 부지 교사 (1968 시가도 「法大」 · 3층 추정)" if is_fadae else f"1968 시가지 구역 주변 주택 ({e4_lv}층 추정)"
                    v_en = {"era4": v_nm, "era5": v_nm}
                    v_src = f"1968 서울특별시가도(map_1968_seoul.jpg) 시가지 칠 구역 + menu6-5.jpg 마을 높이 기준(층고 3m·2020 층수 미사용; 바닥 윤곽 {bid})"
                    split_variants.append(_make_variant(
                        f"{bid}_e45", [4, 5], e4_lv, e45_roof, r_col, v_nm, v_en, v_src, dec["e4_reason"]
                    ))
                else:
                    r_col4 = giwa_palette[h_seed % len(giwa_palette)] if e45_roof in ("gable", "hip") else flat60_palette[h_seed % len(flat60_palette)]
                    v_nm4 = f"1968 시가지 구역 주변 주택 (4기 {e4_lv}층 추정)"
                    v_src4 = f"1968 서울특별시가도(map_1968_seoul.jpg) 시가지 칠 구역 + menu6-5.jpg 4기 높이 기준(1~2층·층고 3m·2020 층수 미사용; 바닥 윤곽 {bid})"
                    split_variants.append(_make_variant(
                        f"{bid}_e4", [4], e4_lv, e45_roof, r_col4, v_nm4, {"era4": v_nm4}, v_src4, dec["e4_reason"]
                    ))
                    r5_roof = "flat" if e5_lv >= 3 else e45_roof
                    r_col5 = giwa_palette[h_seed % len(giwa_palette)] if r5_roof in ("gable", "hip") else flat70_palette[h_seed % len(flat70_palette)]
                    v_nm5 = f"1968–1977 시가지 구역 주변 건물 (5기 {e5_lv}층 추정)"
                    v_src5 = f"1968 서울특별시가도(map_1968_seoul.jpg) 시가지 칠 구역 + 5기 높이 기준(1~3층·층고 3m·2020 층수 미사용; 바닥 윤곽 {bid})"
                    split_variants.append(_make_variant(
                        f"{bid}_e5", [5], e5_lv, r5_roof, r_col5, v_nm5, {"era5": v_nm5}, v_src5, dec["e5_reason"]
                    ))

            if e6_mode == "low_e6":
                e6_lv = int(dec["e6_lv"])
                r6_roof = "flat" if e6_lv >= 3 else ("gable" if h_seed % 3 == 0 else "flat")
                r_col6 = giwa_palette[h_seed % len(giwa_palette)] if r6_roof == "gable" else flat70_palette[h_seed % len(flat70_palette)]
                v_nm6 = f"1996 정사영상 확인 저층 주변 건물 (6기 {e6_lv}층 추정)"
                v_src6 = f"1996 서울시 정사영상(seoul_ortho_1996_full_2040x1200m_0.4mpx.png) 개별 대조(2020 {dec['lv20']}층 미존재 → {e6_lv}층 교체; 바닥 윤곽 {bid})"
                split_variants.append(_make_variant(
                    f"{bid}_e6", [6], e6_lv, r6_roof, r_col6, v_nm6, {"era6": v_nm6}, v_src6, dec["e6_reason"]
                ))

        buildings.extend(split_variants)
        print(f"[P6] Added {len(split_variants)} era-separated village building records (4/5/6기 분리, 7기 무변경).")

    # ── Task P7: Era 6 non-context campus/hospital/palace year audit & w415939728 NW footprint fix ──
    # Applied AFTER P5/P6 village logic so Era 1–3, daehan_main, and Era 4–7 surrounding village (context) remain 100% invariant!
    p7_csv_path = resolve_input_path("out/era_fix_20261210/p7/campus_era6_years.csv")
    if os.path.exists(p7_csv_path):
        import csv as _csv_p7
        p7_remove_e6 = set()
        p7_source_map = {}
        with open(p7_csv_path, encoding="utf-8-sig") as f_p7:
            for row in _csv_p7.DictReader(f_p7):
                bid_7 = row["id"].strip()
                keep_7 = row["6기 유지/뺌"].strip()
                yr_7 = row["준공 연도"].strip()
                ev_7 = row["근거(파일·주소·쪽 또는 1989/1996 지붕 대조 결과)"].strip()
                if keep_7 == "뺌":
                    p7_remove_e6.add(bid_7)
                else:
                    p7_source_map[bid_7] = (yr_7, ev_7)
        n_rm_e6 = 0
        n_src_e6 = 0
        for b in buildings:
            bid_7 = b["id"]
            if b.get("category") == "context":
                continue
            if bid_7 in p7_remove_e6 and 6 in b.get("eras", []):
                b["eras"] = [e for e in b["eras"] if e != 6]
                if "eraNames" in b and "era6" in b["eraNames"]:
                    del b["eraNames"]["era6"]
                n_rm_e6 += 1
            elif bid_7 in p7_source_map and 6 in b.get("eras", []):
                yr_7, ev_7 = p7_source_map[bid_7]
                # Preserve Era 1–3 buildings' original records verbatim!
                if not any(e in b["eras"] for e in (1, 2, 3)):
                    cur_src = b.get("source", "")
                    if "2020" in cur_src and "1996" not in cur_src and "그림3.3" not in cur_src:
                        b["source"] = f"준공 {yr_7} ({ev_7}); {cur_src}"
                        n_src_e6 += 1
                    elif bid_7 in ("med_dorm", "med_dorm_e", "nursing_main", "snuh_service", "w380863262", "w1214916487", "w415939739", "w415940188"):
                        b["source"] = f"준공 {yr_7} ({ev_7}); {cur_src}"
                        n_src_e6 += 1
                if bid_7 == "med_dorm_e" and "eraNames" in b:
                    b["eraNames"]["era6"] = "정영기숙사 (report3 그림3.3 #R, 3층)"
                elif bid_7 == "w415940188" and "eraNames" in b:
                    b["eraNames"]["era6"] = "간호대학 신관 (2000.10 준공, report3 그림3.3 #Z)"
                elif bid_7 == "w1214916504" and "eraNames" in b:
                    b["eraNames"]["era6"] = "보건대학원 (1970.3 준공, report3 그림3.3 #b)"
                elif bid_7 == "nursing_main" and "eraNames" in b:
                    b["eraNames"]["era6"] = "의과대학 부설 간연구소 (1986.10 준공, report3 그림3.3 #O)"
        print(f"[P7] Era 6 non-context audit applied: removed_from_era6={n_rm_e6}, sources_enriched={n_src_e6}")

    # Task P7 Item 3: Correct Children's Hospital (w415939728) NW/SW footprint against 2020 & 1996 orthophotos
    # and official Seoul tl_spbd_buld (#20686 SW curved rotunda + #20983 8F ward NW edge), removing the phantom OSM NW triangle!
    for b in buildings:
        if b["id"] == "w415939728":
            old_plan = b["plan"]
            # Combine SPBD #20983 NW edge (108.60,-95.31)->(154.00,-133.80) + OSM NE annex v01..v15 + SPBD #20686 SW rotunda curve
            w415_plan = [
                [154.00, -133.80],
            ] + old_plan[1:16] + [
                [132.78, -65.41],
                [131.01, -67.47],
                [128.30, -63.29],
                [107.35, -45.88],
                [ 96.99, -58.61],
                [ 94.66, -63.20],
                [ 92.83, -67.30],
                [ 91.85, -71.77],
                [ 91.79, -75.75],
                [ 91.85, -79.73],
                [ 92.40, -83.04],
                [ 93.20, -86.65],
                [ 94.41, -90.59],
                [ 95.82, -93.31],
                [ 97.84, -95.98],
                [102.61, -101.80],
                [108.60, -95.31],
            ]
            area_c, (cx_c, cz_c) = poly_area_and_center(w415_plan)
            b["plan"] = w415_plan
            b["area"] = area_c
            b["center"] = [cx_c, cz_c]
            b["groundY"] = sample_dem(cx_c, cz_c)
            b["minGroundY"] = min(sample_dem(p[0], p[1]) for p in w415_plan)
            b["maxGroundY"] = max(sample_dem(p[0], p[1]) for p in w415_plan)
            b["source"] = (
                "준공 1985 (report3 59쪽 1985.10 개원·73쪽 그림3.3 #2·#3), "
                "서울시 공식 tl_spbd_buld #20686·#20983 및 2020·1996 서울시 정사영상 북서 윤곽 실측 보정, OSM w415939728"
            )
            print(f"[P7] Updated w415939728 NW/SW footprint: npts={len(w415_plan)}, area={area_c}, center=({cx_c},{cz_c}), gY={b['groundY']}")

    # 6·7기 의과대학 행정관(keijo_med_main)과 제1연구동(w1214916500)의 자리를 맞바꾼다(2026-12-17 사용자 말씀 — 두 건물의 위치가 바뀌어 배치됨).
    # OSM은 「의과대학행정관」 이름을 서쪽 동(w415939734)에 붙였으나, 행정관 모델의 동쪽 면(아치 현관·간판, manifest source 「동측 … 1층 아치 포치」)을
    # 동쪽으로 38.2m 옮기면 현관 끝이 동쪽 돌출부 w1214916501의 동쪽 끝(x 227.44)과 2cm 안에서 맞는다. 제1연구동은 원본 blender/w1214916500.blend에서
    # 동서로 뒤집어 서쪽 동 + 남·북 날개(동쪽으로 트인 ㄷ자)로 만들었고, 그 모델에 맞춰 평면을 x' = 388.4 - x 로 뒤집고 날개 끝을 x 203.0에서 자른다.
    # 동쪽 돌출부 w1214916501은 행정관 모델의 아치 현관과 같은 것이어서 6·7기에 따로 보이지 않게 한다.
    # 3기 keijo_med_main_1926은 같은 1926년 건물의 옥탑 증축 전 모습이어서 같이 옮긴다(옮기기 전에는 그 현관이 동측 중정익부 안으로 들어가 있었다).
    for b in buildings:
        if b["id"] in ("keijo_med_main", "keijo_med_main_1926"):
            b["plan"] = shift_poly(b["plan"], 38.2, 0.0)
            b["center"] = [round(b["center"][0] + 38.2, 2), b["center"][1]]
        elif b["id"] == "w1214916500":
            b["plan"] = [[round(min(388.4 - p[0], 203.0), 2), p[1]] for p in reversed(b["plan"])]
            b["center"] = [round(388.4 - b["center"][0], 2), b["center"][1]]
        elif b["id"] == "w1214916501":
            b["eras"] = []
            b["eraNames"] = {}
        if b["id"] in ("keijo_med_main", "keijo_med_main_1926", "w1214916500"):
            b["groundY"] = sample_dem(b["center"][0], b["center"][1])
            b["minGroundY"] = min(sample_dem(p[0], p[1]) for p in b["plan"])
            b["maxGroundY"] = max(sample_dem(p[0], p[1]) for p in b["plan"])
    # 도면에서 읽어 고친 건물은 그 값으로 덮는다(scripts/buildings_from_drawings.json, 2026-12-22). 덮지 않으면 이 스크립트를 다시 돌릴 때 옛 네모 좌표로 돌아간다.
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "buildings_from_drawings.json"), encoding="utf-8") as _df:
        for _row in json.load(_df)["rows"]:
            _i = next((k for k, x in enumerate(buildings) if x["id"] == _row["building"]["id"]), None)
            if _i is not None:
                buildings[_i] = _row["building"]
            else:
                _a = next((k for k, x in enumerate(buildings) if x["id"] == _row["after"]), len(buildings) - 1)
                buildings.insert(_a + 1, _row["building"])
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "buildings_from_drawings.json"), encoding="utf-8") as _df:
        _gone = set(json.load(_df).get("removed") or [])  # 도면을 보고 없앤 옛 건물
    buildings = [b for b in buildings if b["id"] not in _gone]
    print(f"Total 3D building records written: {len(buildings)}")
    # 연도·자료 등급 칸은 후처리(scripts/apply_years_and_grades.py)가 넣는다. 여기서 부르지 않으면
    # 이 스크립트를 다시 돌릴 때 그 칸과 연도에서 계산한 시대 칸이 지워진다(2026-12-11).
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    import apply_years_and_grades as _ay
    with open(_ay.MANIFEST, encoding="utf-8") as _mf:
        _models = json.load(_mf)["models"]
    buildings, _era_changes = _ay.apply(buildings, _models, _ay.read_years(), _ay.read_eras())
    print(f"[years/grades] 연도 대장 적용: 시대 칸 바뀐 건물 {len(_era_changes)}동")
    # 설명 글을 기준문서/설명글_작성기준.md 대로 고친 것(scripts/reader_text_fixes.json 의 buildings)을 덮는다
    import reader_text as _rt
    for _b in buildings:
        if _b["id"] in _rt.FIXES["buildings"]:
            _rt.apply_fixes("buildings", _b["id"], _b, ("note",))
        if _b.get("note"):
            _b["note"] = _rt.note(_b["note"])
    with open(f"{OUT_DATA}/buildings.json", "w") as f:
        json.dump(buildings, f, ensure_ascii=False, separators=(",", ":"))
    return buildings


def palace_south_walls(pts):
    """창경궁 남쪽 담을 시대로 나눈다. OSM 의 way 301282735 는 지금의 담이다(선인문 남쪽 동쪽 담 + 율곡로 북쪽 담).
    1922년 지형도에는 종묘와 창경궁 사이에 길이 없고 두 곳이 담 1줄을 함께 쓴다. 1936년 지도에는 길이 있다.
    그래서 0기～2기는 1908년 4월 창경궁급비원평면도(장서각 RD04548)에 그려진 남쪽 경계를, 3기부터는 지금의 담을 놓는다."""
    k = min(range(len(pts)), key=lambda i: math.hypot(pts[i][0] + 172.73, pts[i][1] - 156.58))
    return [
        {"id": "w301282735_e", "name": "창경궁 동쪽 궁장", "pts": pts[k:]},
        {"id": "w301282735", "name": "성곽/궁장", "pts": pts[: k + 1], "eras": [3, 4, 5, 6, 7]},
        {"id": "cg_south_1908", "name": "창경궁 남쪽 궁장(1908년 평면도)", "eras": [0, 1, 2],
         "pts": [[-295.2, 251.4], [-242.0, 242.0], [-165.5, 213.5], [-191.0, 161.5], pts[k]]},
    ]


def jongmyo_shared_wall(way, pts):
    """종묘와 창경궁이 함께 쓰던 담. 1937년 지형도에 율곡로가 이 담을 끊고 지나가므로(동서 -405～-308, 남북 186～232 사이), 길에 걸린 부분은 0기～2기와 지금(7기)에만 놓는다.
    1937년 지도의 길(3기)은 뒤 시기의 길보다 넓게 그려져 있어 담 끝이 길 위에 걸린다. 그 부분(`_edge`)은 3기에만 뺀다."""
    if way == 777541669:                                  # 동쪽 끝에서 서쪽으로 적힌 줄
        k = next(i for i, p in enumerate(pts) if p[0] < -404.5)
        a, b = pts[k - 1], pts[k]
        t = (a[0] + 404.5) / (a[0] - b[0])
        cut = [-404.5, round(a[1] + (b[1] - a[1]) * t, 2)]
        road, rest = pts[:k] + [cut], [cut] + pts[k:]
        axis, at = 0, -425.0
    else:                                                 # 남쪽 끝에서 북쪽으로 적힌 줄
        k = next(i for i, p in enumerate(pts) if p[1] < 232.0)
        a, b = pts[k - 1], pts[k]
        t = (a[1] - 232.0) / (a[1] - b[1])
        cut = [round(a[0] + (b[0] - a[0]) * t, 2), 232.0]
        rest, road = pts[:k] + [cut], [cut] + pts[k:]
        axis, at = 1, 238.5
    j = next(i for i in range(1, len(rest)) if (rest[i - 1][axis] - at) * (rest[i][axis] - at) <= 0)
    a, b = rest[j - 1], rest[j]
    t = (at - a[axis]) / (b[axis] - a[axis])
    end = [round(a[0] + (b[0] - a[0]) * t, 2), round(a[1] + (b[1] - a[1]) * t, 2)]
    first, second = rest[:j] + [end], [end] + rest[j:]
    edge, rest = (first, second) if way == 777541669 else (second, first)
    return [
        {"id": f"w{way}", "name": "성곽/궁장", "pts": rest},
        {"id": f"w{way}_edge", "name": "종묘와 창경궁 사이의 담(1937년 지도의 길에 걸린 부분)", "pts": edge, "eras": [0, 1, 2, 4, 5, 6, 7]},
        {"id": f"w{way}_road", "name": "종묘와 창경궁 사이의 담(율곡로에 걸린 부분)", "pts": road, "eras": [0, 1, 2, 7]},
    ]


def build_roads_and_walls():
    with open(resolve_input_path("sources/osm_yeongeon_full_20261210.json")) as f:
        osm = json.load(f)
    nodes = {e["id"]: (e["lon"], e["lat"]) for e in osm["elements"] if e["type"] == "node"}

    def clip_polyline_to_box(pts, xmin, xmax, zmin, zmax):
        """Clip a 2D polyline to [xmin, xmax] x [zmin, zmax] with exact boundary intersections."""
        def clip_seg(p0, p1):
            x0, z0 = p0
            x1, z1 = p1
            dx, dz = x1 - x0, z1 - z0
            t0, t1 = 0.0, 1.0
            for p_val, q_val in (
                (-dx, x0 - xmin),
                (dx, xmax - x0),
                (-dz, z0 - zmin),
                (dz, zmax - z0),
            ):
                if abs(p_val) < 1e-12:
                    if q_val < 0:
                        return None
                else:
                    r = q_val / p_val
                    if p_val < 0:
                        if r > t1:
                            return None
                        if r > t0:
                            t0 = r
                    else:
                        if r < t0:
                            return None
                        if r < t1:
                            t1 = r
            if t0 > t1:
                return None
            a = [round(x0 + t0 * dx, 2), round(z0 + t0 * dz, 2)]
            b = [round(x0 + t1 * dx, 2), round(z0 + t1 * dz, 2)]
            if math.hypot(b[0] - a[0], b[1] - a[1]) < 0.35:
                return None
            return a, b

        runs = []
        cur = []
        for i in range(len(pts) - 1):
            seg = clip_seg(pts[i], pts[i + 1])
            if seg is None:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = []
            else:
                a, b = seg
                if not cur:
                    cur = [a, b]
                elif math.hypot(cur[-1][0] - a[0], cur[-1][1] - a[1]) < 0.25:
                    cur.append(b)
                else:
                    if len(cur) >= 2:
                        runs.append(cur)
                    cur = [a, b]
        if len(cur) >= 2:
            runs.append(cur)
        return runs

    road_widths = {
        "trunk": 22.0,
        "primary": 18.0,
        "primary_link": 9.5,
        "secondary": 14.0,
        "tertiary": 11.0,
        "busway": 7.5,
        "residential": 7.2,
        "unclassified": 6.8,
        "living_street": 6.0,
        "service": 5.2,
        "pedestrian": 6.5,
        "footway": 2.6,
        "path": 2.2,
        "steps": 2.4,
    }

    roads = []
    walls = []
    for w in osm["elements"]:
        if w["type"] != "way":
            continue
        t = w.get("tags", {})
        raw_pts = [list(lonlat_to_xz(*nodes[nid])) for nid in w["nodes"] if nid in nodes]
        if len(raw_pts) < 2:
            continue
        if t.get("barrier") == "city_wall" or t.get("historic") == "citywalls":
            pts = [p for p in raw_pts if X_MIN - 80 <= p[0] <= X_MAX + 80 and Z_MIN - 80 <= p[1] <= Z_MAX + 80]
            # OSM의 창경궁 북동쪽 궁장은 위성·항공 영상보다 서쪽 약 3m에 있어 월근문과 함께 고친다(2026-12-27, out/refit_1916_20261227/보고.md)
            for _i, _p in {788842857: {2: [-247.7, -307.2], 3: [-240.5, -313.0], 4: [-216.2, -332.1]}, 788901981: {0: [-210.0, -338.1]}}.get(w["id"], {}).items():
                pts[_i] = _p
            # OSM의 창경궁 북동쪽 궁장은 위성·항공 영상보다 서쪽 약 3m에 있어 월근문과 함께 고친다(2026-12-27, out/refit_1916_20261227/보고.md)
            for _i, _p in {788842857: {2: [-247.7, -307.2], 3: [-240.5, -313.0], 4: [-216.2, -332.1]}, 788901981: {0: [-210.0, -338.1]}}.get(w["id"], {}).items():
                pts[_i] = _p
            # OSM의 창경궁 북동쪽 궁장은 위성·항공 영상보다 서쪽 약 3m에 있어 월근문과 함께 고친다(2026-12-27, out/refit_1916_20261227/보고.md)
            for _i, _p in {788842857: {2: [-247.7, -307.2], 3: [-240.5, -313.0], 4: [-216.2, -332.1]}, 788901981: {0: [-210.0, -338.1]}}.get(w["id"], {}).items():
                pts[_i] = _p
            # OSM의 창경궁 북동쪽 궁장은 위성·항공 영상보다 서쪽 약 3m에 있어 월근문과 함께 고친다(2026-12-27, out/refit_1916_20261227/보고.md)
            for _i, _p in {788842857: {2: [-247.7, -307.2], 3: [-240.5, -313.0], 4: [-216.2, -332.1]}, 788901981: {0: [-210.0, -338.1]}}.get(w["id"], {}).items():
                pts[_i] = _p
            if w["id"] == 301282735 and len(pts) >= 2:
                walls.extend(palace_south_walls(pts))
            elif w["id"] in (777541669, 1488534059) and len(pts) >= 2:
                walls.extend(jongmyo_shared_wall(w["id"], pts))
            elif len(pts) >= 2:
                walls.append({"id": f"w{w['id']}", "name": t.get("name", "성곽/궁장"), "pts": pts})
        elif t.get("highway") in road_widths:
            if t.get("tunnel") == "yes" or str(t.get("layer", "0")).startswith("-"):
                continue
            hw = t["highway"]
            base_w = road_widths[hw]
            lanes_str = t.get("lanes")
            try:
                lanes = int(float(lanes_str)) if lanes_str else None
            except Exception:
                lanes = None
            if lanes and hw in ("primary", "secondary", "tertiary"):
                width_m = round(max(8.0, min(28.0, lanes * 3.35 + 3.2)), 1)
            else:
                width_m = base_w
            has_sidewalk = hw in ("trunk", "primary", "secondary", "tertiary")
            clipped_runs = clip_polyline_to_box(raw_pts, X_MIN + 1.0, X_MAX - 1.0, Z_MIN + 1.0, Z_MAX - 1.0)
            for r_idx, c_pts in enumerate(clipped_runs):
                rid = f"w{w['id']}" if r_idx == 0 else f"w{w['id']}_{r_idx}"
                roads.append({
                    "id": rid,
                    "name": t.get("name", ""),
                    "kind": hw,
                    "width": width_m,
                    "sidewalk": has_sidewalk,
                    "pts": c_pts,
                })

    # Supplement missing residential alleys from Seoul Official Road Segments (tile_map:tl_sprd_manage_set_v2_tms)
    sprd_path = resolve_input_path("sources/external_staging/seoul_spbd/seoul_tl_sprd_roads_20261210.json")
    if os.path.exists(sprd_path):
        with open(sprd_path, encoding="utf-8") as rf:
            sprd_fc = json.load(rf)
        osm_road_samples = []
        for r in roads:
            rpts = r["pts"]
            for i in range(len(rpts) - 1):
                x0, z0 = rpts[i]
                x1, z1 = rpts[i + 1]
                st = max(1, int(math.hypot(x1 - x0, z1 - z0) / 3.0))
                for s in range(st + 1):
                    osm_road_samples.append((x0 + (x1 - x0) * s / st, z0 + (z1 - z0) * s / st))
        sprd_added = 0
        for ft in sprd_fc.get("features", []):
            geom = ft.get("geometry")
            if not geom:
                continue
            props = ft.get("properties") or {}
            gid = props.get("gid") or props.get("rds_man_no") or sprd_added
            rn = str(props.get("rn") or "").strip()
            bt = props.get("road_bt")
            try:
                w_m = max(3.6, min(14.0, float(bt))) if bt else 4.8
            except Exception:
                w_m = 4.8
            lines = [geom["coordinates"]] if geom["type"] == "LineString" else geom["coordinates"]
            for l_idx, ln in enumerate(lines):
                raw_pts = [list(lonlat_to_xz(lon, lat)) for lon, lat in ln]
                clipped = clip_polyline_to_box(raw_pts, X_MIN + 1.0, X_MAX - 1.0, Z_MIN + 1.0, Z_MAX - 1.0)
                for c_idx, c_pts in enumerate(clipped):
                    # Check if majority of this road segment is absent from OSM (>6.5m away)
                    sample_chk = []
                    for i in range(len(c_pts) - 1):
                        x0, z0 = c_pts[i]
                        x1, z1 = c_pts[i + 1]
                        st = max(1, int(math.hypot(x1 - x0, z1 - z0) / 4.0))
                        for s in range(st + 1):
                            sample_chk.append((x0 + (x1 - x0) * s / st, z0 + (z1 - z0) * s / st))
                    if not sample_chk:
                        continue
                    far_cnt = sum(
                        1 for sx, sz in sample_chk
                        if min(math.hypot(sx - ox, sz - oz) for ox, oz in osm_road_samples) > 6.0
                    )
                    if far_cnt / len(sample_chk) < 0.5:
                        continue
                    roads.append({
                        "id": f"sprd_{gid}_{l_idx}_{c_idx}",
                        "name": rn,
                        "kind": "residential",
                        "width": round(w_m, 1),
                        "sidewalk": False,
                        "pts": c_pts,
                    })
                    sprd_added += 1
        print(f"Added {sprd_added} missing alley/road segments from Seoul official tl_sprd_manage.")

    # 낙산 구간 한양도성은 OSM 성곽 선(w348874724)을 쓴다. 손으로 그린 선은 실제 성곽보다 서쪽을 지나 사진을 가려 2026-12-25에 뺐다.

    road_labels = [
        {"id": "lbl_daehakro_n", "name": "대학로", "name_ko": "대학로", "name_print": "대학로", "note": "Daehak-ro", "pos": [287.0, -210.0], "kind": "major", "source": "현대 OSM · 도로명주소"},
        {"id": "lbl_daehakro_s", "name": "대학로", "name_ko": "대학로", "name_print": "대학로", "note": "Daehak-ro", "pos": [287.0, 95.0], "kind": "major", "source": "현대 OSM · 도로명주소"},
        {"id": "lbl_changgyeong_n", "name": "창경궁로", "name_ko": "창경궁로", "name_print": "창경궁로", "note": "Changgyeonggung-ro", "pos": [-208.0, -140.0], "kind": "major", "source": "현대 OSM · 도로명주소"},
        {"id": "lbl_changgyeong_s", "name": "창경궁로", "name_ko": "창경궁로", "name_print": "창경궁로", "note": "Changgyeonggung-ro", "pos": [-156.0, 215.0], "kind": "major", "source": "현대 OSM · 도로명주소"},
        {"id": "lbl_yulgokro_w", "name": "율곡로", "name_ko": "율곡로", "name_print": "율곡로", "note": "Yulgok-ro · 원남사거리", "pos": [-45.0, 248.0], "kind": "major", "source": "현대 OSM · 도로명주소"},
        {"id": "lbl_yulgokro_e", "name": "율곡로", "name_ko": "율곡로", "name_print": "율곡로", "note": "Yulgok-ro · 이화사거리", "pos": [345.0, 252.0], "kind": "major", "source": "현대 OSM · 도로명주소"},
        {"id": "lbl_jongno_dir_w", "name": "종로4가 방면 ↓", "name_ko": "종로4가 방면 ↓", "name_print": "", "note": "종로 (Jongno 4-ga 연결 · 남측 400m)", "pos": [-138.0, 415.0], "kind": "direction", "source": "현대 OSM · 도로명주소"},
        {"id": "lbl_jongno_dir_e", "name": "종로5가 방면 ↓", "name_ko": "종로5가 방면 ↓", "name_print": "", "note": "종로 (Jongno 5-ga 연결 · 남측 385m)", "pos": [287.0, 415.0], "kind": "direction", "source": "현대 OSM · 도로명주소"},
    ]

    # ── Task P5 Item 1: 1968 서울특별시가도(map_1968_seoul.jpg) 기반 4·5기 3D 도로·미복개 대학천·전차선·1960년대 도로 이름표 ──
    roads1968 = [
        # 대학로 (대학천 복개 전 서변 본 도로 + 동변 제방 길 + 교량 7개소)
        {"id": "r68_daehakro_west", "name": "대학로", "kind": "primary", "width": 13.5, "sidewalk": True, "pts": [
            [253.0, -439.0], [260.0, -340.0], [265.0, -240.0], [269.0, -140.0], [273.0, -40.0],
            [277.0, 75.0], [278.0, 175.0], [276.0, 246.0], [268.0, 340.0], [260.0, 439.0]
        ]},
        {"id": "r68_daehakro_east_bank", "name": "대학로 (대학천 동변)", "kind": "tertiary", "width": 6.5, "sidewalk": False, "pts": [
            [275.0, -439.0], [282.0, -340.0], [287.0, -240.0], [291.0, -140.0], [295.0, -40.0], [299.0, 75.0]
        ]},
        # 창경로 (1966.11.26 서울특별시고시 제1093호 제정, 중앙 전차 궤도 부설 구간)
        {"id": "r68_changgyeongro", "name": "창경로", "kind": "primary", "width": 15.0, "sidewalk": True, "pts": [
            [-18.0, -439.0], [-102.0, -352.0], [-174.0, -280.0], [-194.0, -230.0], [-186.0, -150.0],
            [-173.0, -50.0], [-161.0, 50.0], [-154.0, 150.0], [-150.0, 244.0], [-148.0, 340.0], [-147.0, 439.0]
        ]},
        # 율곡로 (1966.11.26 서울특별시고시 제1093호 제정: 중앙청옆~창경원·종묘 사이 지상 절개도로~원남동~연건동·이화동)
        {"id": "r68_yulgokro_jongmyo", "name": "율곡로", "kind": "secondary", "width": 11.0, "sidewalk": True, "pts": [
            [-479.0, 45.0], [-375.0, 110.0], [-275.0, 175.0], [-190.0, 228.0], [-150.0, 244.0]
        ]},
        {"id": "r68_yulgokro_main", "name": "율곡로", "kind": "primary", "width": 13.5, "sidewalk": True, "pts": [
            [-150.0, 244.0], [-95.0, 258.0], [-20.0, 264.0], [80.0, 262.0], [180.0, 253.0], [276.0, 244.0]
        ]},
        # 이화동·충신동 1968년 동측 연결 길 (현대 율곡로 4차선 대곡선 확장 전)
        {"id": "r68_ihwa_east_1968", "name": "", "kind": "tertiary", "width": 8.0, "sidewalk": False, "pts": [
            [276.0, 244.0], [326.0, 244.0], [415.0, 240.0], [505.0, 248.0], [600.0, 230.0], [678.0, 212.0]
        ]},
        {"id": "r68_chungsin_se_1968", "name": "", "kind": "tertiary", "width": 8.5, "sidewalk": False, "pts": [
            [274.0, 325.0], [335.0, 315.0], [430.0, 290.0], [535.0, 272.0], [630.0, 280.0], [692.0, 270.0]
        ]},
    ]
    for b_idx, (bz, bx0, bx1, bw) in enumerate([
        (-358.0, 258.0, 285.0, 7.5),
        (-175.0, 267.0, 293.0, 8.0),
        (-112.0, 270.0, 296.0, 7.5),
        (-22.0,  273.0, 298.0, 6.5),
        (75.0,   276.0, 302.0, 7.5),
        (244.0,  275.0, 342.0, 11.0),
        (360.0,  265.0, 355.0, 7.5),
    ]):
        roads1968.append({"id": f"r68_bridge_{b_idx}", "name": "", "kind": "tertiary", "width": bw, "sidewalk": False, "pts": [[bx0, bz], [bx1, bz]]})

    campus_roads_68 = [
        [[-164.0, 32.0], [-135.0, 34.0], [-108.0, 92.0], [-35.0, 88.0], [12.0, 42.0], [62.0, 20.0], [60.0, -45.0], [48.0, -145.0], [44.0, -210.0], [40.0, -278.0]],
        [[62.0, 20.0], [115.0, 72.0], [158.0, 100.0], [268.0, 96.0]],
        [[48.0, -145.0], [132.0, -148.0], [185.0, -150.0], [268.0, -152.0]],
        [[118.0, -280.0], [120.0, -190.0], [115.0, -148.0]],
        [[18.0, 48.0], [12.0, 120.0], [38.0, 175.0], [82.0, 212.0], [115.0, 258.0]],
        [[292.0, -112.0], [426.0, -116.0], [442.0, 82.0], [299.0, 78.0]],
        [[299.0, 84.0], [444.0, 88.0], [452.0, 155.0], [320.0, 150.0]],
        [[426.0, -116.0], [455.0, -145.0], [525.0, -210.0], [610.0, -285.0]],
        [[375.0, -439.0], [420.0, -390.0], [465.0, -370.0], [472.0, -439.0]],
        [[862.0, -439.0], [866.0, -238.0], [1052.0, -236.0], [1048.0, -439.0]],
        [[922.0, -439.0], [925.0, -238.0]],
        [[984.0, -439.0], [986.0, -237.0]],
        [[864.0, -370.0], [1050.0, -368.0]],
        [[865.0, -304.0], [1051.0, -302.0]],
    ]
    for idx, cpts in enumerate(campus_roads_68):
        roads1968.append({"id": f"r68_inst_{idx}", "name": "", "kind": "service", "width": 5.8, "sidewalk": False, "pts": cpts})

    # Add residential alleys inside 1968 map orange tinted neighborhood blocks
    map68_p_r = f"{BASE}/viewer/assets/maps/map_1968_seoul.jpg"
    if os.path.exists(map68_p_r):
        im68_r = Image.open(map68_p_r).convert("RGB")
        px68_r = im68_r.load()
        def _in_68_orange_r(x, z):
            u0, v0 = int((x + 480.0) * 2.0), int((z + 440.0) * 2.0)
            oh = 0; tc = 0
            for du in range(-10, 11, 4):
                for dv in range(-10, 11, 4):
                    uu = max(0, min(3199, u0 + du)); vv = max(0, min(1759, v0 + dv))
                    rv, gv, bv = px68_r[uu, vv]
                    if (rv + gv + bv) / 3.0 < 120.0:
                        continue
                    tc += 1
                    if rv >= 195 and (rv - bv) >= 102 and 135 <= gv <= 205 and 30 <= (rv - gv) <= 85:
                        oh += 1
            return tc > 0 and (oh / tc) >= 0.32
        a_cnt = 0
        for r in roads:
            if r["kind"] in ("primary", "primary_link", "secondary", "secondary_link", "trunk", "busway", "footway", "path", "steps", "pedestrian", "cycleway"):
                continue
            rpts = r["pts"]
            if sum(1 for px_r, pz_r in rpts if _in_68_orange_r(px_r, pz_r)) / len(rpts) >= 0.50:
                roads1968.append({
                    "id": f"r68_alley_{a_cnt}",
                    "name": "",
                    "kind": "residential",
                    "width": min(5.4, float(r.get("width", 4.8))),
                    "sidewalk": False,
                    "pts": rpts,
                })
                a_cnt += 1

    streams1968 = [{
        "id": "s68_daehakcheon",
        "name": "대학천 (복개 전)",
        "width": 6.8,
        "pts": [
            [265.0, -439.0], [272.0, -340.0], [277.0, -240.0], [281.0, -140.0], [285.0, -40.0],
            [289.0, 78.0], [314.0, 132.0], [322.0, 178.0], [326.0, 245.0], [335.0, 325.0], [352.0, 405.0], [360.0, 439.0]
        ],
    }]
    tram1968 = [{
        "id": "t68_changgyeong_tram",
        "pts": [
            [-18.0, -439.0], [-102.0, -352.0], [-174.0, -280.0], [-194.0, -230.0], [-186.0, -150.0],
            [-173.0, -50.0], [-161.0, 50.0], [-154.0, 150.0], [-150.0, 244.0], [-148.0, 340.0], [-147.0, 439.0]
        ],
    }]
    # 1960s Road Labels strictly limited to officially attested 1960s names (서울특별시고시 제1093호 1966.11.26 & 1968 시가도 원판 인쇄 지명)
    road_labels_1968 = [
        {"id": "lbl68_daehakro_n", "name": "대학로", "name_ko": "대학로", "name_print": "", "note": "1966 고시 · 복개 전", "pos": [266.0, -210.0], "kind": "major", "source": "서울특별시고시 제1093호(1966.11.26) 제정; commons_1968_seoul_9000.jpg 미복개 대학천 확인"},
        {"id": "lbl68_daehakro_s", "name": "대학로", "name_ko": "대학로", "name_print": "", "note": "대학천 복개 전", "pos": [277.0, 95.0], "kind": "major", "source": "서울특별시고시 제1093호(1966.11.26) 제정; commons_1968_seoul_9000.jpg"},
        {"id": "lbl68_changgyeong_n", "name": "창경로", "name_ko": "창경로", "name_print": "", "note": "1966 고시 · 전차선", "pos": [-184.0, -135.0], "kind": "major", "source": "서울특별시고시 제1093호(1966.11.26) 창경로 제정(1984 창경궁로 개칭); commons_1968_seoul_9000.jpg 전차선 표기"},
        {"id": "lbl68_changgyeong_s", "name": "창경로", "name_ko": "창경로", "name_print": "", "note": "원남동 전차선", "pos": [-153.0, 185.0], "kind": "major", "source": "서울특별시고시 제1093호(1966.11.26); commons_1968_seoul_9000.jpg 「苑南洞」"},
        {"id": "lbl68_yulgokro_w", "name": "율곡로", "name_ko": "율곡로", "name_print": "", "note": "1966 고시 · 지상 절개", "pos": [-290.0, 165.0], "kind": "major", "source": "서울특별시고시 제1093호(1966.11.26) 율곡로 제정(중앙청옆~수의대/연건동)"},
        {"id": "lbl68_yulgokro_e", "name": "율곡로", "name_ko": "율곡로", "name_print": "", "note": "1966 고시 · 확장 전", "pos": [55.0, 263.0], "kind": "major", "source": "서울특별시고시 제1093호(1966.11.26) 율곡로 제정; commons_1968_seoul_9000.jpg"},
        {"id": "lbl68_jongno4_dir", "name": "종로4가 방면 ↓", "name_ko": "종로4가 방면 ↓", "name_print": "", "note": "1968 시가도 「鍾路四街」", "pos": [-147.0, 415.0], "kind": "direction", "source": "commons_1968_seoul_9000.jpg 「鍾路四街」 인쇄"},
        {"id": "lbl68_jongno5_dir", "name": "종로5가 방면 ↓", "name_ko": "종로5가 방면 ↓", "name_print": "", "note": "1968 시가도 「鍾路五街」", "pos": [262.0, 415.0], "kind": "direction", "source": "commons_1968_seoul_9000.jpg 「鍾路五街」 인쇄"},
    ]

    # 1~3기 도로: scripts/early_roads/roads_era{1,2,3}.json (각 시대 기본 고지도 따라그림)
    import importlib.util as _ilu
    _er_spec = _ilu.spec_from_file_location(
        "early_roads_merge", os.path.join(os.path.dirname(os.path.abspath(__file__)), "early_roads", "merge_into_vectors.py"))
    _er_mod = _ilu.module_from_spec(_er_spec)
    _er_spec.loader.exec_module(_er_mod)
    early_road_keys = _er_mod.load_early_road_keys()

    # 담도 길처럼 땅의 끝에서 자른다. 땅 밖으로 이어 두면 허공에 뜬다(2027-01-01)
    walls = [{**w, "id": w["id"] if i == 0 else f"{w['id']}_{i}", "pts": c} for w in walls
             for i, c in enumerate(clip_polyline_to_box(w["pts"], X_MIN + 1.0, X_MAX - 1.0, Z_MIN + 1.0, Z_MAX - 1.0))]
    with open(f"{OUT_DATA}/vectors.json", "w") as f:
        json.dump({
            "roads": roads,
            "walls": walls,
            "roadLabels": road_labels,
            "roads1968": roads1968,
            "streams1968": streams1968,
            "tram1968": tram1968,
            "roadLabels1968": road_labels_1968,
            **early_road_keys,
        }, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Saved {len(roads)} modern roads, {len(roads1968)} 1968 roads, {len(road_labels_1968)} 1968 road labels, and {len(walls)} walls.")


def prepare_clean_photos_and_presets():
    """Crop clean frame-only JPEGs into viewer/assets/photos and export calibrated camera presets."""
    crops = [
        ("photo_1910_daehan.jpg", src(f"commons_1910_daehan_photo.jpg"), (1410, 1080, 4990, 3580)),
        ("photo_1908_rutgers.jpg", src(f"commons_seoul_hosp_rutgers.png"), (710, 415, 3860, 2975)),
        ("photo_1915_gov_hosp.jpg", src(f"commons_gov_hosp_main.jpg"), None),
        ("photo_1920s_hinode_gov_hosp.jpg", src(f"gov_hosp_hinode_postcard_raw.jpg"), (46, 55, 948, 631)),
        ("photo_1921_gov_hosp.jpg", src(f"commons_gov_hosp_1921.jpg"), None),
        ("photo_1928_gov_hosp_20yr.jpg", src(f"gov_hosp_1928_20yr.jpg"), None),
        ("photo_1930s_hosp_postcard.jpg", src(f"seoul_museum_postcard_hosp.jpg"), (865, 765, 3365, 2245)),
        ("photo_1930s_univ_aerial.jpg", src(f"seoul_museum_postcard_univ.jpg"), (750, 740, 2110, 1615)),
        ("photo_1930s_med_main.jpg", src(f"keijo_med_1930s.jpg"), None),
        ("photo_1936_keijo_univ_hosp.jpg", src(f"keijo_univ_1936_hosp.jpg"), None),
        ("photo_2025_daehan_front.jpg", src(f"daehan_2025.jpg"), None),
        ("photo_modern_gongup.jpg", src(f"gongup_1908.jpg"), None),
    ]
    for out_nm, src_p, box in crops:
        im = Image.open(src_p).convert("RGB")
        if box:
            im = im.crop(box)
        im.thumbnail((1600, 1200), Image.Resampling.LANCZOS)
        im.save(f"{OUT_PHOTOS}/{out_nm}", quality=90)

    # Single canonical JSON source for all calibrated camera presets: viewer/data/photo_presets.json
    presets_path = f"{OUT_DATA}/photo_presets.json"
    if not os.path.exists(presets_path):
        raise FileNotFoundError(f"Canonical preset source missing: {presets_path}")

    with open(presets_path, "r", encoding="utf-8") as f:
        loaded_presets = json.load(f)

    final_presets = sorted(
        loaded_presets,
        key=lambda p: (int(re.sub(r"[^0-9]", "", str(p.get("year", "0"))) or 0), p.get("id", "")),
    )
    missing_photos = [
        p["photoUrl"]
        for p in final_presets
        if not os.path.exists(os.path.join(BASE, "viewer", p["photoUrl"]))
    ]
    if missing_photos:
        raise FileNotFoundError(f"Preset photoUrl missing on disk: {missing_photos}")

    with open(presets_path, "w", encoding="utf-8") as f:
        json.dump(final_presets, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Saved {len(crops)} cropped archival photos and verified {len(final_presets)} canonical presets in {presets_path}.")


if __name__ == "__main__":
    build_buildings()
    build_roads_and_walls()
    prepare_clean_photos_and_presets()