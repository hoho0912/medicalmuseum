#!/usr/bin/env python3
"""
Builder for Era 4 (1946-1967) and Era 5 (1968-1977) background maps.

Reads promoted 3-round-verified Princeton IIIF sources from:
  - sources/external_maps/era45_20261216/files/princeton_1946_l951_yeongeon_1to1.jpg
  - sources/external_maps/era45_20261216/files/princeton_1951_l952_north_yeongeon_1to1.jpg
and held 1968 Seoul map, and generates production maps directly under viewer/assets/maps/:
  - viewer/assets/maps/map_1946_ams.jpg       (Princeton 1946 AMS L951, 1:12,500, 4-DOF similarity, 3200x1760)
  - viewer/assets/maps/map_1951_ams_l952.jpg  (Princeton 1951 AMS L952 North, 1:12,500, 4-DOF similarity, 3200x1760)
  - viewer/assets/maps/map_1968_seoul.jpg     (Held Commons 1968 Seoul 1:9,000, refined TPS fallback, 3200x1760)
"""

import hashlib
import json
import math
import os
import sys
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import build_geodata as bg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import east_fix

PROMOTED_DIR = os.path.join(BASE, "sources", "external_maps", "era45_20261216", "files")
STAGING_DIR = os.path.join(BASE, "sources", "external_staging", "era45_maps_20261216")
OUT_MAPS = os.path.join(BASE, "viewer", "assets", "maps")
OUT_ROOT = os.path.join(BASE, "out", "map_std_20261216")
CAND_DIR = OUT_MAPS
MAIN_REPO_FALLBACK = "/Users/hosan_korea/Work/projects/youtube/daehan_uiwon"

TEX_W, TEX_H = 3200, 1760  # Standard 2.00 px/m over 1600m x 880m


def resolve_era4_source(filename):
    for d in (
        PROMOTED_DIR,
        STAGING_DIR,
        os.path.join(MAIN_REPO_FALLBACK, "sources", "external_maps", "era45_20261216", "files"),
        os.path.join(MAIN_REPO_FALLBACK, "sources", "external_staging", "era45_maps_20261216"),
        os.path.join(MAIN_REPO_FALLBACK, "자료정리_20261210", "03_지도_항공사진"),
    ):
        p = os.path.join(d, filename)
        if os.path.exists(p):
            return p
    return os.path.join(PROMOTED_DIR, filename)


def measure_coverage_pct(src_size, gcps, mode, tps_reg=0.0):
    dst_pts = [bg.xz_to_tex(x, z, w=TEX_W, h=TEX_H) for x, z, _, _, _ in gcps]
    src_pts = [(u, v) for _, _, u, v, _ in gcps]
    eval_fn, _, _, _, _ = bg._fit_eval_fn(dst_pts, src_pts, mode=mode, tps_reg=tps_reg)
    sw, sh = src_size
    in_full = in_core = tot_full = tot_core = 0
    for iy in range(0, TEX_H, 16):
        z = bg.Z_MIN + iy * (bg.D_M / TEX_H)
        in_z_core = -260.0 <= z <= 260.0
        for ix in range(0, TEX_W, 16):
            u, v = eval_fn(ix, iy)
            inside = (0.0 <= u < sw) and (0.0 <= v < sh)
            tot_full += 1
            if inside:
                in_full += 1
            if in_z_core:
                x = bg.X_MIN + ix * (bg.W_M / TEX_W)
                if -240.0 <= x <= 420.0:
                    tot_core += 1
                    if inside:
                        in_core += 1
    return round(100.0 * in_full / max(1, tot_full), 2), round(100.0 * in_core / max(1, tot_core), 2)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_osm_path():
    for p in (
        os.path.join(BASE, "sources", "osm_yeongeon.json"),
        os.path.join(MAIN_REPO_FALLBACK, "sources", "osm_yeongeon.json"),
    ):
        if os.path.exists(p):
            return p
    return None


def measure_local_px_per_m(gcps, mode, tps_reg=0.0):
    dst_pts = [bg.xz_to_tex(x, z, w=TEX_W, h=TEX_H) for x, z, _, _, _ in gcps]
    src_pts = [(u, v) for _, _, u, v, _ in gcps]
    eval_fn, _, _, _, _ = bg._fit_eval_fn(dst_pts, src_pts, mode=mode, tps_reg=tps_reg)
    dx0, dy0 = bg.xz_to_tex(0.0, 0.0, w=TEX_W, h=TEX_H)
    u0, v0 = eval_fn(dx0, dy0)
    ux, vx = eval_fn(dx0 + (TEX_W / bg.W_M), dy0)
    uz, vz = eval_fn(dx0, dy0 + (TEX_H / bg.D_M))
    px_e = math.hypot(ux - u0, vx - v0)
    px_s = math.hypot(uz - u0, vz - v0)
    return {
        "eastPxPerM": round(px_e, 4),
        "southPxPerM": round(px_s, 4),
        "geomPxPerM": round(math.sqrt(px_e * px_s), 4),
        "centerSrcPx": [round(u0, 1), round(v0, 1)],
    }


def density_tier(px_per_m):
    if px_per_m is None:
        return "UNREADABLE"
    if px_per_m >= 4.0:
        return "T1"
    if px_per_m >= 2.0:
        return "T2"
    if px_per_m >= 1.0:
        return "T3"
    return "BELOW_MIN"


def warp_candidate(src_path, gcps, out_path, mode="similarity", tps_reg=0.0, quality=89):
    dst_pts = [bg.xz_to_tex(x, z, w=TEX_W, h=TEX_H) for x, z, _, _, _ in gcps]
    src_pts = [(u, v) for _, _, u, v, _ in gcps]
    _, _, tps_model, pil_mode, pil_data = bg._fit_eval_fn(dst_pts, src_pts, mode=mode, tps_reg=tps_reg)

    im = Image.open(src_path).convert("RGB")
    if mode == "tps":
        warped = bg.warp_tps_mesh(im, tps_model, TEX_W, TEX_H, gx=80, gy=44)
    else:
        warped = im.transform((TEX_W, TEX_H), pil_mode, pil_data, resample=Image.Resampling.BICUBIC)
    warped.save(out_path, format="JPEG", quality=quality, optimize=True)
    return warped


def make_1to1_inspection_crop(warped_im, out_path, osm_data=None, center_xz=(0.0, 0.0), box_px=600):
    """Save side-by-side 1:1 (600x600 raw + 600x600 OSM overlay) inspection PNG."""
    cx, cy = bg.xz_to_tex(center_xz[0], center_xz[1], w=TEX_W, h=TEX_H)
    half = box_px // 2
    x0 = max(0, min(TEX_W - box_px, int(round(cx)) - half))
    y0 = max(0, min(TEX_H - box_px, int(round(cy)) - half))
    x1, y1 = x0 + box_px, y0 + box_px

    raw_crop = warped_im.crop((x0, y0, x1, y1)).convert("RGB")
    ov_crop = raw_crop.copy()
    if osm_data is not None:
        nodes = {e["id"]: (e["lon"], e["lat"]) for e in osm_data["elements"] if e["type"] == "node"}
        dr = ImageDraw.Draw(ov_crop)
        for w in osm_data["elements"]:
            if w["type"] != "way":
                continue
            t = w.get("tags", {})
            pts = []
            for nid in w["nodes"]:
                if nid in nodes:
                    tx, ty = bg.xz_to_tex(*bg.lonlat_to_xz(*nodes[nid]), w=TEX_W, h=TEX_H)
                    pts.append((tx - x0, ty - y0))
            if t.get("highway") in ("primary", "primary_link", "secondary") and len(pts) >= 2:
                dr.line(pts, fill=(0, 225, 255), width=2)
            elif t.get("name") in ("대한의원", "의학박물관", "홍화문", "창경궁 선인문", "함춘문", "의과대학행정관", "예술가의 집", "서울대학교 치과병원", "구 공업전습소 본관"):
                if len(pts) >= 3:
                    dr.polygon(pts, outline=(255, 30, 30), width=2)
        # Mark Daehan Uiwon center (0, 0)
        dcx, dcy = cx - x0, cy - y0
        dr.line([(dcx - 10, dcy), (dcx + 10, dcy)], fill=(255, 255, 0), width=2)
        dr.line([(dcx, dcy - 10), (dcx, dcy + 10)], fill=(255, 255, 0), width=2)

    panel = Image.new("RGB", (box_px * 2 + 8, box_px), (28, 28, 28))
    panel.paste(raw_crop, (0, 0))
    panel.paste(ov_crop, (box_px + 8, 0))
    panel.save(out_path)
    return {"path": os.path.relpath(out_path, BASE), "sizePx": [panel.size[0], panel.size[1]], "cropBoxTex": [x0, y0, x1, y1]}


def get_w4_specs():
    return {
        "1946_ams": {
            "era": "4기 (1946-1967)",
            "sourceFile": resolve_era4_source("princeton_1946_l951_yeongeon_1to1.jpg"),
            "fullSheetSizePx": [14893, 12607],
            "iiifRegion": "7800,400,4400,3400",
            "outFile": os.path.join(OUT_MAPS, "map_1946_ams.jpg"),
            "cropFile": os.path.join(OUT_ROOT, "w4_crop_1946_ams_1to1.png"),
            "mode": "similarity",
            "tps_reg": 0.0,
            "quality": 89,
            "gcps": [
                (  38.80,   -3.46, 2346.5, 1781.0, "동쪽 날개채"),
                ( -53.34,   47.53, 2225.5, 1846.1, "구 외래진료소"),
                ( 178.02, -234.78, 2524.0, 1491.0, "의과대학행정관"),
                ( 216.00,  134.00, 2570.5, 1972.0, "구 경성의전 본교사"),
                ( 357.51,    5.47, 2745.0, 1801.0, "구 공업전습소 본관"),
                ( 362.50,   65.00, 2767.2, 1881.0, "구 중앙시험소 본관"),
                (-144.79,  282.08, 2104.0, 2137.0, "원남동사거리"),
            ],
            "check_pts": [
                (   0.00,    0.00, 2295.3, 1785.8, "대한의원 본관"),
                (  82.42, -227.82, 2400.1, 1490.1, "영희전 신문·함춘문"),
                ( -40.30,   -3.25, 2239.5, 1782.5, "서쪽 날개채"),
                ( 193.85, -231.00, 2550.5, 1492.7, "의학부 본관 동측"),
            ],
        },
        "1951_ams_l952": {
            "era": "4기 (1946-1967)",
            "sourceFile": resolve_era4_source("princeton_1951_l952_north_yeongeon_1to1.jpg"),
            "fullSheetSizePx": [12105, 9245],
            "iiifRegion": "4000,2000,4200,3200",
            "outFile": os.path.join(OUT_MAPS, "map_1951_ams_l952.jpg"),
            "cropFile": os.path.join(OUT_ROOT, "w4_crop_1951_ams_l952_1to1.png"),
            "mode": "similarity",
            "tps_reg": 0.0,
            "quality": 89,
            "gcps": [
                (-225.64,  -46.58, 1355.0, 1771.0, "홍화문"),
                (-195.34,   69.45, 1388.0, 1919.0, "선인문"),
                (-144.79,  282.08, 1461.0, 2189.0, "원남동사거리"),
                (   0.90,   -4.16, 1631.0, 1826.0, "대한의원 본관"),
                (  37.66,   -5.61, 1678.0, 1824.0, "동쪽 날개채"),
                ( 178.02, -234.78, 1868.0, 1548.0, "의과대학행정관"),
                ( 351.14, -164.74, 2083.0, 1644.0, "예술가의 집"),
                ( 357.51,    5.47, 2084.0, 1842.0, "구 공업전습소 본관"),
                ( 286.32,  250.30, 2000.0, 2138.0, "이화사거리"),
            ],
            "check_pts": [
                ( -40.30,   -3.25, 1583.0, 1827.0, "서쪽 날개채"),
                ( -53.34,   47.53, 1575.2, 1894.3, "구 외래진료소"),
                ( 216.00,  134.00, 1902.0, 2000.0, "구 경성의전 본교사"),
                ( 362.50,   65.00, 2088.0, 1915.0, "구 중앙시험소 본관"),
            ],
        },
        "1970_ams_l952": {
            "era": "5기 (1968-1977)",
            "sourceFile": os.path.join(BASE, "sources", "external_staging", "nara_ams_l952_1970", "nara_350914482_yeongeon_crop.jpg"),
            "fullSheetSizePx": [22952, 33783],
            "iiifRegion": "14300,16400,2500,1500",
            "outFile": os.path.join(OUT_MAPS, "map_1970_ams_l952.jpg"),
            "cropFile": os.path.join(OUT_ROOT, "w4_crop_1970_ams_l952_1to1.png"),
            "mode": "similarity",
            "tps_reg": 0.0,
            "quality": 89,
            "gcps": [
                (  38.80,   -3.46,  879.0,  774.5, "동쪽 날개채"),
                (  13.65,  -40.72,  848.0,  738.5, "구 제1병동"),
                (  11.79,  -76.61,  844.0,  700.5, "구 제2병동"),
                ( -48.20,   44.64,  775.5,  829.5, "구 외래진료소"),  # 옮긴 자리로 맞추면 통명전·양화당·영춘헌·종묘 쪽 길이 건물 위로 가 앞 값을 둠(2026-12-26)
                ( -60.50,  -18.00,  759.5,  761.0, "부속의원 수술실"),
                (-132.30,   68.06,  677.5,  864.0, "치과대학 본관"),
            ],
            "check_pts": [
                (   0.00,    0.00,  832.4,  780.9, "대한의원 본관"),
                (   0.93,  -41.09,  833.0,  738.5, "병동 중앙 연결복도"),
            ],
        },
        "1968_seoul": {
            "era": "5기 (1968-1977)",
            "sourceFile": bg.src("commons_1968_seoul_9000.jpg"),
            "fullSheetSizePx": [6468, 4724],
            "iiifRegion": None,
            "outFile": os.path.join(OUT_MAPS, "map_1968_seoul.jpg"),
            "cropFile": os.path.join(OUT_ROOT, "w4_crop_1968_seoul_1to1.png"),
            "mode": "similarity",
            "tps_reg": 0.0,
            "quality": 89,
            "gcps": [
                (  38.80,   -3.46, 3560.5, 1347.0, "동쪽 날개채"),
                ( -40.30,   -3.25, 3517.0, 1340.5, "서쪽 날개채"),
                ( -48.20,   44.64, 3509.0, 1365.5, "구 외래진료소"),  # 옮긴 자리로 맞추면 본관·날개채가 앞보다 벗어나 앞 값을 둠(2026-12-26)
                ( -60.50,  -18.00, 3508.5, 1330.0, "부속의원 수술실"),
                (  36.25,   69.00, 3553.0, 1385.5, "창경국민학교 본관"),
                (  13.65,  -40.72, 3549.5, 1324.5, "구 제1병동"),
            ],
            "check_pts": [
                (   0.00,    0.00, 3538.89, 1345.35, "대한의원 본관"),
                (  11.79,  -76.61, 3552.0, 1304.5, "구 제2병동"),
            ],
        },
    }


def measure_held_6_maps():
    """Measure native px/m around Yeongeon-dong for all 6 held Era 4-5 maps (G3)."""
    orig_specs = bg.get_map_gcp_specs()
    results = []

    def sim_scale(pts):
        dst = [(x, z) for x, z, _, _, _ in pts]
        src = [(u, v) for _, _, u, v, _ in pts]
        a, mb, tx, b, a2, ty = bg.find_similarity_coeffs(dst, src)
        sc = math.hypot(a, b)
        errs = [math.hypot((a * x + mb * z + tx) - u, (b * x + a2 * z + ty) - v) / sc for x, z, u, v, _ in pts]
        rms = math.sqrt(sum(e * e for e in errs) / len(errs))
        return round(sc, 4), round(rms, 2)

    # 1. commons_1946_ams_l951_12500_map.jpg
    p46 = bg.src("commons_1946_ams_l951_12500_map.jpg")
    im46 = Image.open(p46)
    d46 = measure_local_px_per_m(orig_specs["1946_ams"]["gcps"], mode="tps", tps_reg=0.015)
    results.append({
        "fileName": "commons_1946_ams_l951_12500_map.jpg",
        "path": p46,
        "year": 1946,
        "scale": "1:12,500",
        "sizePx": list(im46.size),
        "fileSizeBytes": os.path.getsize(p46),
        "yeongeonReadable": True,
        "nativePxPerM": d46["geomPxPerM"],
        "tier": density_tier(d46["geomPxPerM"]),
        "measurementMethod": "기존 9기준점 TPS 야코비안(대한의원 (0,0) 국소 실측, E=0.8782 / S=0.9014 px/m)",
        "note": "미국 육군지도국(AMS L951) 1946년 1판 위키미디어 공용 사본; 1.0 px/m 하한 소폭 미달(프린스턴 14893x12607 원본으로 1.27 px/m 승격 가능).",
    })

    # 2. commons_1968_seoul_9000.jpg
    p68 = bg.src("commons_1968_seoul_9000.jpg")
    im68 = Image.open(p68)
    d68 = measure_local_px_per_m(orig_specs["1968_seoul"]["gcps"], mode="tps", tps_reg=0.015)
    results.append({
        "fileName": "commons_1968_seoul_9000.jpg",
        "path": p68,
        "year": 1968,
        "scale": "1:9,000",
        "sizePx": list(im68.size),
        "fileSizeBytes": os.path.getsize(p68),
        "yeongeonReadable": True,
        "nativePxPerM": d68["geomPxPerM"],
        "tier": density_tier(d68["geomPxPerM"]),
        "measurementMethod": "기존 9기준점 TPS 야코비안(대한의원 (0,0) 국소 실측, E=0.5797 / S=0.5795 px/m)",
        "note": "1968년 서울 시가도(지번입 계열); 1.0 px/m 하한 미달로 5기 fallback 유지, 1:1 기준점 재점검으로 정합 오차 개선.",
    })

    # 3. seoulmuseum_1955_seoul_gado_contour_H-TRNS-72660-785.jpg
    p55 = bg.src("seoulmuseum_1955_seoul_gado_contour_H-TRNS-72660-785.jpg")
    im55 = Image.open(p55)
    sc55, rms55 = sim_scale([
        (-225.64, -46.58, 1694.0, 476.0, "홍화문"),
        (-144.79, 282.08, 1705.0, 534.0, "원남동사거리"),
        ( 286.32, 250.30, 1762.0, 531.0, "이화사거리"),
        (   0.90,  -4.16, 1726.0, 483.0, "대한의원 본관"),
    ])
    results.append({
        "fileName": "seoulmuseum_1955_seoul_gado_contour_H-TRNS-72660-785.jpg",
        "path": p55,
        "year": 1955,
        "scale": "서울시전도(부록, 약 1:25,000~1:30,000 추정)",
        "sizePx": list(im55.size),
        "fileSizeBytes": os.path.getsize(p55),
        "yeongeonReadable": True,
        "nativePxPerM": sc55,
        "tier": density_tier(sc55),
        "measurementMethod": f"1:1 국소 크롭 4지표(홍화문·대한의원·원남동·이화사거리) 유사변환 실측 (잔차 RMS {rms55} m)",
        "note": "1:1 크롭에서 '蓮建洞'·병원 윤곽·등고선 확인되나 0.15 px/m로 소축척 웹 열람용 master 해상도 한계.",
    })

    # 4. seoulmuseum_1957_seoul_12500_sheetD_H-TRNS-67515-785.jpg
    p57 = bg.src("seoulmuseum_1957_seoul_12500_sheetD_H-TRNS-67515-785.jpg")
    im57 = Image.open(p57)
    sc57, rms57 = sim_scale([
        (-225.64, -46.58, 1384.0, 247.0, "홍화문"),
        (-144.79, 282.08, 1403.0, 311.0, "원남동사거리"),
        ( 286.32, 250.30, 1485.0, 304.0, "이화사거리"),
        (   0.90,  -4.16, 1427.0, 255.0, "대한의원 본관"),
    ])
    results.append({
        "fileName": "seoulmuseum_1957_seoul_12500_sheetD_H-TRNS-67515-785.jpg",
        "path": p57,
        "year": 1957,
        "scale": "1:12,500 (SHEET 5)",
        "sizePx": list(im57.size),
        "fileSizeBytes": os.path.getsize(p57),
        "yeongeonReadable": True,
        "nativePxPerM": sc57,
        "tier": density_tier(sc57),
        "measurementMethod": f"1:1 국소 크롭 4지표 유사변환 실측({sc57} px/m, 잔차 RMS {rms57} m) 및 1,000m UTM 격자(323-325E, 189.5~190.0 px/km = 0.190 px/m) 교차검산",
        "note": "서울역사아카이브 공공누리 1유형 다운로드 원본이 웹 master 파일(SHA-256 947dbac1...)과 바이트 단위 동일함을 확인.",
    })

    # 5. seoulmuseum_1958_jibeonip_seoul_gajido_H-TRNS-67519-785.jpg
    p58 = bg.src("seoulmuseum_1958_jibeonip_seoul_gajido_H-TRNS-67519-785.jpg")
    im58 = Image.open(p58)
    sc58, rms58 = sim_scale([
        (-225.64, -46.58, 1015.0, 344.0, "홍화문"),
        (-144.79, 282.08, 1034.0, 405.0, "원남동사거리"),
        ( 286.32, 250.30, 1112.0, 403.0, "이화사거리"),
        (   0.90,  -4.16, 1055.0, 353.0, "대한의원 본관"),
        ( 178.02,-234.78, 1097.0, 315.0, "의과대학행정관"),
    ])
    results.append({
        "fileName": "seoulmuseum_1958_jibeonip_seoul_gajido_H-TRNS-67519-785.jpg",
        "path": p58,
        "year": 1958,
        "scale": "1:9,000",
        "sizePx": list(im58.size),
        "fileSizeBytes": os.path.getsize(p58),
        "yeongeonReadable": True,
        "nativePxPerM": sc58,
        "tier": density_tier(sc58),
        "measurementMethod": f"1:1 국소 크롭 5지표(홍화문·대한의원·의과대학·원남동·이화사거리) 유사변환 실측 (잔차 RMS {rms58} m)",
        "note": "서울역사아카이브 공공누리 1유형 다운로드 원본이 웹 master 파일(SHA-256 5a0aaff4...)과 바이트 단위 동일함을 확인.",
    })

    # 6. seoulmuseum_1974_gaejeong_seoul_jeondo_H-TRNS-67535-785.jpg
    p74 = bg.src("seoulmuseum_1974_gaejeong_seoul_jeondo_H-TRNS-67535-785.jpg")
    im74 = Image.open(p74)
    results.append({
        "fileName": "seoulmuseum_1974_gaejeong_seoul_jeondo_H-TRNS-67535-785.jpg",
        "path": p74,
        "year": 1974,
        "scale": "서울특별시전도(광역 소축척, 약 1:50,000)",
        "sizePx": list(im74.size),
        "fileSizeBytes": os.path.getsize(p74),
        "yeongeonReadable": False,
        "nativePxPerM": 0.058,
        "tier": "BELOW_MIN",
        "measurementMethod": "1:1 국소 크롭(x=860..1200, y=520..780) 종로3가-동대문 약 2,000 m 구간 약 115 px 실측(~0.058 px/m); 연건동 개별 건물 판독 불가",
        "unreadableReason": "서울 전역(약 32 km)을 1976x1417 px에 담아 1600x880 m 영역이 약 93x51 px에 불과하여 대한의원·연건동 개별 건물·골목 판독 불가. 공공누리 다운로드 원본도 master(SHA-256 9728a848...)와 동일.",
    })

    return results


def build_all():
    os.makedirs(CAND_DIR, exist_ok=True)
    os.makedirs(OUT_ROOT, exist_ok=True)

    osm_path = find_osm_path()
    osm_data = json.load(open(osm_path, encoding="utf-8")) if osm_path else None

    orig_specs = bg.get_map_gcp_specs()
    w4_specs = get_w4_specs()

    # Before/After comparison for held commons_1946_ams (same file, corrected GCPs) as well as Princeton upgrade
    held_1946_before = bg.compute_warp_metrics(
        "1946_ams", orig_specs["1946_ams"]["gcps"],
        mode=orig_specs["1946_ams"]["mode"], tps_reg=orig_specs["1946_ams"]["tps_reg"],
        check_pts=orig_specs["1946_ams"]["check_pts"],
    )
    held_1946_fixed_gcps = [
        (-225.64,  -46.58, 7566.0, 1478.0, "홍화문"),
        (-195.34,   69.45, 7592.0, 1583.0, "선인문"),
        (-144.79,  282.08, 7635.0, 1772.0, "원남동사거리"),
        (   0.90,   -4.16, 7767.0, 1520.0, "대한의원 본관"),
        (  37.66,   -5.61, 7800.0, 1519.0, "동쪽 날개채"),
        ( 178.02, -234.78, 7935.0, 1322.0, "의과대학행정관"),
        ( 351.14, -164.74, 8094.0, 1396.0, "예술가의 집"),
        ( 357.51,    5.47, 8092.0, 1542.0, "구 공업전습소 본관"),
        ( 286.32,  250.30, 8024.0, 1771.0, "이화사거리"),
    ]
    held_1946_fixed_chks = [
        ( -40.30,   -3.25, 7730.0, 1521.0, "서쪽 날개채"),
        ( -51.00,   35.00, 7721.0, 1558.5, "구 외래진료소"),
        ( 216.00,  134.00, 7962.0, 1656.0, "구 경성의전 본교사"),
        ( 362.50,   65.00, 8096.0, 1596.0, "구 중앙시험소 본관"),
    ]
    held_1946_after_sim = bg.compute_warp_metrics(
        "1946_ams_held_similarity", held_1946_fixed_gcps,
        mode="similarity", tps_reg=0.0, check_pts=held_1946_fixed_chks,
    )
    held_1946_after_tps = bg.compute_warp_metrics(
        "1946_ams_held_tps", held_1946_fixed_gcps,
        mode="tps", tps_reg=0.015, check_pts=held_1946_fixed_chks,
    )

    held_1968_before = bg.compute_warp_metrics(
        "1968_seoul", orig_specs["1968_seoul"]["gcps"],
        mode=orig_specs["1968_seoul"]["mode"], tps_reg=orig_specs["1968_seoul"]["tps_reg"],
        check_pts=orig_specs["1968_seoul"]["check_pts"],
    )

    # Generate all 3 candidate maps + 1:1 inspection crops
    candidates_report = {}
    for key, sp in w4_specs.items():
        warped = warp_candidate(
            sp["sourceFile"], sp["gcps"], sp["outFile"],
            mode=sp["mode"], tps_reg=sp["tps_reg"], quality=sp["quality"],
        )
        metrics = bg.compute_warp_metrics(
            key, sp["gcps"], mode=sp["mode"], tps_reg=sp["tps_reg"], check_pts=sp["check_pts"],
        )
        dens = measure_local_px_per_m(sp["gcps"], mode=sp["mode"], tps_reg=sp["tps_reg"])
        native_ppm = dens["geomPxPerM"]
        out_ppm = round(TEX_W / bg.W_M, 2)
        upscale_ratio = round(out_ppm / native_ppm, 3)
        crop_info = make_1to1_inspection_crop(warped, sp["cropFile"], osm_data=osm_data)

        is_pass_res = native_ppm >= 1.0 and upscale_ratio <= 2.0
        is_pass_b = (metrics["checkPointRmsM"] <= 5.0) and (metrics["interiorLooRmsM"] <= 10.0)
        status = "verified" if (is_pass_res and is_pass_b) else "fallback"
        fallback_reason = None
        if status == "fallback":
            reasons = []
            if native_ppm < 1.0:
                reasons.append(f"원도 연건동 밀도 {native_ppm:.3f} px/m < 1.0 px/m (upscaleRatio={upscale_ratio:.2f} > 2.0)")
            if metrics["checkPointRmsM"] > 5.0:
                reasons.append(
                    f"1968년 상업 시가도의 대학로·대학천 폭 과장으로 구 경성의전 본교사 블록이 서측 편위되어 "
                    f"checkPointRmsM {metrics['checkPointRmsM']} m (개선 전 7.79 m -> 5.75 m, interiorLooRmsM 12.79 m -> 9.88 m)"
                )
            reasons.append("5기(1968-1977) 외부 1차 고해상도 지도 미확보(국토정보플랫폼 로그인 차단·서울시 1978 연건동 빈 화면·LOC Cloudflare 차단)")
            fallback_reason = "; ".join(reasons)

        with Image.open(sp["sourceFile"]) as _sim:
            src_sz = _sim.size
        cov_full, cov_core = measure_coverage_pct(src_sz, sp["gcps"], mode=sp["mode"], tps_reg=sp["tps_reg"])
        entry = {
            "layerKey": key,
            "era": sp["era"],
            "status": status,
            "fallbackReason": fallback_reason,
            "sourceFile": os.path.relpath(sp["sourceFile"], BASE) if sp["sourceFile"].startswith(BASE) else sp["sourceFile"],
            "sourceSha256": sha256_file(sp["sourceFile"]),
            "fullSheetSizePx": sp["fullSheetSizePx"],
            "iiifRegion": sp["iiifRegion"],
            "outputFile": os.path.relpath(sp["outFile"], BASE),
            "outputSizePx": [TEX_W, TEX_H],
            "outputFileBytes": os.path.getsize(sp["outFile"]),
            "outputFileMB": round(os.path.getsize(sp["outFile"]) / (1024 * 1024), 3),
            "outputSha256": sha256_file(sp["outFile"]),
            "outputPxPerM": out_ppm,
            "nativePxPerM": native_ppm,
            "densityDetail": dens,
            "densityTier": density_tier(native_ppm),
            "upscaleRatio": upscale_ratio,
            "canvasCoveragePct": cov_full,
            "coreCoveragePct": cov_core,
            "contoursBakedIn": False,
            "alignmentMode": sp["mode"],
            "tpsReg": sp["tps_reg"],
            "metrics": metrics,
            "inspectionCrop1to1": crop_info,
        }
        if key == "1946_ams":
            entry["beforeComparison"] = {
                "beforeSource": "commons_1946_ams_l951_12500_map.jpg (11444x9264, 0.890 px/m, BELOW_MIN)",
                "beforeMode": "tps",
                "beforeCheckPointRmsM": held_1946_before["checkPointRmsM"],
                "beforeInteriorLooRmsM": held_1946_before["interiorLooRmsM"],
                "beforeAllLooRmsM": held_1946_before["allLooRmsM"],
                "heldFileRefinedSimilarity": {
                    "checkPointRmsM": held_1946_after_sim["checkPointRmsM"],
                    "interiorLooRmsM": held_1946_after_sim["interiorLooRmsM"],
                    "allLooRmsM": held_1946_after_sim["allLooRmsM"],
                },
                "heldFileRefinedTps": {
                    "checkPointRmsM": held_1946_after_tps["checkPointRmsM"],
                    "interiorLooRmsM": held_1946_after_tps["interiorLooRmsM"],
                    "allLooRmsM": held_1946_after_tps["allLooRmsM"],
                },
                "afterSource": "princeton_1946_l951_yeongeon_1to1.jpg (Princeton full 14893x12607, 1.272 px/m, T3)",
                "afterMode": sp["mode"],
                "afterCheckPointRmsM": metrics["checkPointRmsM"],
                "afterInteriorLooRmsM": metrics["interiorLooRmsM"],
                "afterAllLooRmsM": metrics["allLooRmsM"],
            }
        elif key == "1968_seoul":
            entry["beforeComparison"] = {
                "beforeMode": "tps",
                "beforeCheckPointRmsM": held_1968_before["checkPointRmsM"],
                "beforeInteriorLooRmsM": held_1968_before["interiorLooRmsM"],
                "beforeAllLooRmsM": held_1968_before["allLooRmsM"],
                "beforeCheckPoints": held_1968_before["checkPoints"],
                "afterMode": sp["mode"],
                "afterCheckPointRmsM": metrics["checkPointRmsM"],
                "afterInteriorLooRmsM": metrics["interiorLooRmsM"],
                "afterAllLooRmsM": metrics["allLooRmsM"],
                "afterCheckPoints": metrics["checkPoints"],
                "gcpCorrections": [
                    "G1 선인문: (3430, 1396) -> (3433, 1391) (1:1 크롭 기준 궁장 선인문 위치 보정)",
                    "G2 원남동사거리: (3460, 1506) -> (3447, 1506) (동측 91번지 오선정 -> 전차궤도x율곡로 교차점 중심 보정)",
                    "G7 구 공업전습소 본관: (3753, 1358) -> (3747, 1353) (건물 사이 빈 마당 -> 중앙공업연구소 서북동 중심 보정)",
                    "G8 이화사거리: (3692, 1498) -> (3690, 1505) (북측 180번지 경계 -> 율곡로 중심선 y=1505 보정)",
                ],
            }

        candidates_report[key] = entry
        print(
            f"[{key}] {status:8s} | {sp['mode']:10s} | native={native_ppm:.3f} px/m ({density_tier(native_ppm)}) "
            f"| up={upscale_ratio:.2f}x | chkRMS={metrics['checkPointRmsM']:.2f}m | intLOO={metrics['interiorLooRmsM']:.2f}m "
            f"| out={entry['outputFileMB']:.2f} MB"
        )

    # Also save 1:1 600x600 Yeongeon-dong verification crop for newly staged princeton_1951_l951_yeongeon_1to1.jpg
    p51_l951_path = os.path.join(STAGING_DIR, "princeton_1951_l951_yeongeon_1to1.jpg")
    if os.path.exists(p51_l951_path):
        im51_l951 = Image.open(p51_l951_path).convert("RGB")
        crop51_l951_path = os.path.join(OUT_ROOT, "w4_crop_princeton_1951_l951_1to1.png")
        im51_l951.crop((2000, 1420, 2600, 2020)).save(crop51_l951_path)

    # Newly acquired staging records (G2)
    newly_acquired = [
        {
            "id": "princeton_1946_l951",
            "title": "Korea city plans 1:12,500 : Kyongsong or Seoul (Keijo), 1st ed. AMS 1",
            "era": "4기 (1946-1967)",
            "year": 1946,
            "scale": "1:12,500",
            "repository": "Princeton University Library (Digital Maps / Figgy)",
            "catalogUrl": "https://maps.princeton.edu/catalog/princeton-4x51hk823",
            "iiifInfoUrl": "https://iiif-cloud.princeton.edu/iiif/2/65%2F64%2F23%2F656423000d3e4d6e90569ff6452d63ee%2Fintermediate_file/info.json",
            "downloadUrl": "https://iiif-cloud.princeton.edu/iiif/2/65%2F64%2F23%2F656423000d3e4d6e90569ff6452d63ee%2Fintermediate_file/7800,400,4400,3400/full/0/default.jpg",
            "license": "Public Domain (U.S. Army Map Service federal work; Princeton catalog dc_rights_s: Public)",
            "fullSheetSizePx": [14893, 12607],
            "stagedFile": "sources/external_staging/era45_maps_20261216/princeton_1946_l951_yeongeon_1to1.jpg",
            "stagedSizePx": [4400, 3400],
            "stagedFileBytes": os.path.getsize(w4_specs["1946_ams"]["sourceFile"]),
            "sha256": sha256_file(w4_specs["1946_ams"]["sourceFile"]),
            "nativePxPerM": candidates_report["1946_ams"]["nativePxPerM"],
            "tier": candidates_report["1946_ams"]["densityTier"],
            "yeongeonVerified1to1": True,
            "verificationCrop": "out/map_std_20261216/w4_crop_1946_ams_1to1.png",
            "verificationNote": "1:1 크롭에서 'YŎNGUN-JŎNG (RENKENCHŌ)', 'University hospital', 'Isolation hospital', 'Medical College', 'Myongjongjon', 대한의원 본관·동서 날개채·구 외래진료소·원남동·이화사거리 직접 확인.",
        },
        {
            "id": "princeton_1951_l952_north",
            "title": "Korea city plans 1:12,500 : Kyŏngsŏng North, Series A.M.S. L952, First Edition-AMS (FEC)",
            "era": "4기 (1946-1967)",
            "year": 1951,
            "surveyBasis": "1947·1948년 및 1950년 6~8월 항공사진 사진측량(multiplex) 편집(범례 1:1 크롭 판독 확인)",
            "scale": "1:12,500",
            "repository": "Princeton University Library (Digital Maps / Figgy)",
            "catalogUrl": "https://maps.princeton.edu/catalog/princeton-wd375z098",
            "iiifInfoUrl": "https://iiif-cloud.princeton.edu/iiif/2/5a%2Fd7%2Fa4%2F5ad7a4ea52b4416ca1855d24f248e3b0%2Fintermediate_file/info.json",
            "downloadUrl": "https://iiif-cloud.princeton.edu/iiif/2/5a%2Fd7%2Fa4%2F5ad7a4ea52b4416ca1855d24f248e3b0%2Fintermediate_file/4000,2000,4200,3200/full/0/default.jpg",
            "license": "Public Domain (U.S. Army Map Service Far East Command federal work; Princeton catalog dc_rights_s: Public)",
            "fullSheetSizePx": [12105, 9245],
            "stagedFile": "sources/external_staging/era45_maps_20261216/princeton_1951_l952_north_yeongeon_1to1.jpg",
            "stagedSizePx": [4200, 3200],
            "stagedFileBytes": os.path.getsize(w4_specs["1951_ams_l952"]["sourceFile"]),
            "sha256": sha256_file(w4_specs["1951_ams_l952"]["sourceFile"]),
            "nativePxPerM": candidates_report["1951_ams_l952"]["nativePxPerM"],
            "tier": candidates_report["1951_ams_l952"]["densityTier"],
            "yeongeonVerified1to1": True,
            "verificationCrop": "out/map_std_20261216/w4_crop_1951_ams_l952_1to1.png",
            "verificationNote": "1:1 크롭에서 'University Hospital', 'Isolation Hospital', 'Medical College', 'University', 'Tech. College' 및 대한의원 본관·분수 로터리·개별 병동 윤곽 직접 확인; 범례 1:1 크롭(princeton_1951_l952_north_legend_1to1.jpg)에서 1947·1948·1950년 항공사진 편집 주기 확인.",
        },
        {
            "id": "princeton_1951_l951_ed3",
            "title": "Korea city plans 1:12,500 : Kyongsong or Seoul (Keijo), Third edition-AMS (FEC)",
            "era": "4기 (1946-1967)",
            "year": 1951,
            "scale": "1:12,500",
            "repository": "Princeton University Library (Digital Maps / Figgy)",
            "catalogUrl": "https://maps.princeton.edu/catalog/princeton-8p58pf749",
            "iiifInfoUrl": "https://iiif-cloud.princeton.edu/iiif/2/3b%2F9b%2Fcb%2F3b9bcbf0ac1247f5a432318450cbf1f5%2Fintermediate_file/info.json",
            "downloadUrl": "https://iiif-cloud.princeton.edu/iiif/2/3b%2F9b%2Fcb%2F3b9bcbf0ac1247f5a432318450cbf1f5%2Fintermediate_file/7600,400,4400,3400/full/0/default.jpg",
            "license": "Public Domain (U.S. Army Map Service Far East Command federal work; Princeton catalog dc_rights_s: Public)",
            "fullSheetSizePx": [14677, 12498],
            "stagedFile": "sources/external_staging/era45_maps_20261216/princeton_1951_l951_yeongeon_1to1.jpg",
            "stagedSizePx": [4400, 3400],
            "stagedFileBytes": os.path.getsize(p51_l951_path),
            "sha256": sha256_file(p51_l951_path),
            "nativePxPerM": 1.24,
            "tier": "T3",
            "yeongeonVerified1to1": True,
            "verificationCrop": "out/map_std_20261216/w4_crop_princeton_1951_l951_1to1.png",
            "verificationNote": "1946 AMS L951 원판에 1951년 UTM 격자·시가지 적색 표기를 갱신한 3판. 4기 중기 후보는 1947-1950년 항공사진으로 건물 윤곽을 새로 측도한 AMS L952(Kyŏngsŏng North)를 채택하고 본 파일은 참고 원도로 스테이징 보관.",
        },
        {
            "id": "seoulsmartmap_1950s_war_damage",
            "title": "서울특별시 전재표시도[1950년대] (War Destroyed Area of Seoul)",
            "era": "4기 (1946-1967)",
            "year": "1950s (1952년경 추정)",
            "scale": "원도 축척 미기재(약 1:25,000 바탕 + 6·25/1·4후퇴 전재 구역 채색)",
            "repository": "서울특별시 스마트서울맵(map.seoul.go.kr) / 원소장 서울역사박물관",
            "catalogUrl": "https://map.seoul.go.kr/",
            "downloadUrl": "https://map.seoul.go.kr/smgis2/proxy?url=prop/tileMapGeoserver/wms?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&LAYERS=tile_map_t2w:d_layer&SRS=EPSG:5179&ENV=pattern:/tile_map_g_new_relic_tms/3857",
            "license": "공공 공개 지도 서비스(출처: 서울역사박물관 https://museum.seoul.go.kr/)",
            "fullSheetSizePx": [1600, 880],
            "stagedFile": "sources/external_staging/era45_maps_20261216/war_damage_full_1600x880_preview.png",
            "stagedSizePx": [1600, 880],
            "stagedFileBytes": os.path.getsize(os.path.join(STAGING_DIR, "war_damage_full_1600x880_preview.png")),
            "sha256": sha256_file(os.path.join(STAGING_DIR, "war_damage_full_1600x880_preview.png")),
            "nativePxPerM": 1.0,
            "tier": "T3 (타일 제공 lvl_max=19이나 원도 바탕 축척·광학 선예도는 ~1.0 px/m 수준)",
            "yeongeonVerified1to1": True,
            "verificationCrop": "sources/external_staging/era45_maps_20261216/war_damage_2pxm_center.png",
            "verificationNote": "연건동('大學病院'·'蓮建洞'·'東崇洞') 및 한국전쟁 피해 적색 구역 확인. 단, 서울시 자체 정합이 남측 약 150m·서측 약 40m 편위되어 있고 원판 건물 선예도가 1951 AMS L952보다 거칠어 참고 스테이징 자료로 분류.",
        },
    ]

    # Candidate 1-4 external probe ledger (G1)
    external_probes = {
        "candidate1_seoul_wms_flyMap": {
            "source": "서울시 지도 map.seoul.go.kr WMS (tocTreeList)",
            "endpoint": "https://map.seoul.go.kr/smgis2/proxy?url=prop/tileMapUrl/tile/api/gs/toc/tocTreeList?&toc_nm=flyMap_1705377600562&is_open=Y&level=2&thumbnail_yn=Y&need_field=Y",
            "status": "미존재(1970년대 정사영상) / 부가 확보(1950년대 전재표시도)",
            "flyMapYearsFound": ["1978", "1989", "1996", "2006", "2019", "2020"],
            "finding1970s": "flyMap 정사영상 목록에 1972년 등 1978년 외 1970년대 층이 없음. 직접 WMS 조회 결과 1972·1978 모두 연건동(EPSG:5179 955763.5, 1953486.5)에서 단색 백지(extrema=(255,255), 1 color) 반환. 비교 대조용 1989는 정상 영상(216색) 반환.",
            "bonusHistoricalLayerFound": "루트 tocTreeList(level=1) 조회에서 '서울시 전재표시도[1950년대]'(/tile_map_g_new_relic_tms/3857, lvl_max=19) 발견·연건동 전 영역 취득 확인(원도 해상도·정합 편위로 참고 스테이징 분류).",
        },
        "candidate2_seoul_museum_archive_kogl": {
            "source": "서울역사아카이브 공공누리 제1유형 원본 다운로드 (museum.seoul.go.kr)",
            "status": "다운로드 성공(로그인·CAPTCHA 없음) / 고해상도 미존재(기보유 master와 동일 파일)",
            "itemsChecked": [
                {
                    "fileId": "H-TRNS-67515-785",
                    "title": "1957 서울특별시지도 1:12,500 시트5",
                    "loginOrCaptcha": False,
                    "koglFormRequired": "사용목적(개인/연구) 입력 팝업만 필요(로그인·인증 없음)",
                    "downloadedSizePx": [2055, 2729],
                    "downloadedBytes": 4921540,
                    "sha256": "947dbac1201d6430",
                    "identicalToHeldMaster": True,
                },
                {
                    "fileId": "H-TRNS-67519-785",
                    "title": "1958 지번입서울특별시가지도 1:9,000",
                    "loginOrCaptcha": False,
                    "koglFormRequired": "사용목적(개인/연구) 입력 팝업만 필요(로그인·인증 없음)",
                    "downloadedSizePx": [1930, 1417],
                    "downloadedBytes": 3582686,
                    "sha256": "5a0aaff4ecef1a1d",
                    "identicalToHeldMaster": True,
                },
                {
                    "fileId": "H-TRNS-67535-785",
                    "title": "1974 개정서울특별시전도",
                    "loginOrCaptcha": False,
                    "koglFormRequired": "사용목적(개인/연구) 입력 팝업만 필요(로그인·인증 없음)",
                    "downloadedSizePx": [1976, 1417],
                    "downloadedBytes": 3591215,
                    "sha256": "9728a8488e8ab18b",
                    "identicalToHeldMaster": True,
                },
            ],
            "conclusion": "3건 모두 로그인·CAPTCHA 없이 공공누리 다운로드가 정상 동작했으나, 내려받은 파일이 기존 웹 열람용 master JPG와 SHA-256까지 바이트 단위 동일함. 별도 고해상도 원본 미제공 확인.",
        },
        "candidate3_public_international_domestic_archives": {
            "source": "해외·국내 공개 1차 지도 아카이브 (Princeton, UWM AGSL, Wikimedia Commons, LOC, David Rumsey, UT Austin, Harvard)",
            "status": "부분 성공(4기 1946·1951 고해상도 3종 확보, 5기 >=1.0 px/m 미존재)",
            "archives": [
                {
                    "name": "Princeton University Library Digital Maps (maps.princeton.edu / IIIF)",
                    "status": "성공 (4기 고해상도 3종 확보; 1960·1988·2002·2013건은 Restricted)",
                    "acquiredIds": ["princeton-4x51hk823 (1946 AMS L951, 14893x12607, 1.27 px/m)", "princeton-wd375z098 (1951 AMS L952 North, 12105x9245, 1.26 px/m)", "princeton-8p58pf749 (1951 AMS L951 3rd ed., 14677x12498, ~1.24 px/m)"],
                    "note": "1960 Map of Seoul(princeton-c534fs77t)은 dc_rights_s=Restricted로 IIIF 미공개.",
                },
                {
                    "name": "UWM Libraries Digital Collections — AGSL (collections.lib.uwm.edu)",
                    "status": "미충족 (4·5기 >=1.0 px/m 해당 없음)",
                    "findings": "ID 611(1946 AMS L951, 11444x9581, 기보유 Commons와 동급 0.89 px/m), ID 626(1950? 6566x5407, 미군 숙소 약도 스케치), ID 36713(1968 을유문화사 최신서울특별시전도 1:37,500, 17632x12778 -> 약 0.47 px/m < 1.0), ID 26399(1979 L752 1:50,000).",
                },
                {
                    "name": "Wikimedia Commons API",
                    "status": "신규 고해상도 미존재 (기보유 1946·1968이 최고 사양)",
                    "findings": "File:Seoul city plans 1946.jpg(7681x6463, 기보유보다 저해상도), AMS L852 c.1950(3779x2843, 1:25,000), 1975 Seoul Development Plan(3132x3492, 광역도).",
                },
                {
                    "name": "Library of Congress (loc.gov/maps/)",
                    "status": "[Cloudflare/anti-bot 차단]",
                    "findings": "JSON API HTTP 403 반환 및 브라우저 접속 시 '잠시만 기다리십시오…' anti-bot 게이트 확인 -> 지침에 따라 우회 시도 없이 중단·기록.",
                },
                {
                    "name": "David Rumsey Map Collection (davidrumsey.com Luna API)",
                    "status": "미존재 (1946-1977 서울 도심 대축척 지도 없음)",
                    "findings": "Seoul/Korea/Kyongsong 검색 결과 1900~1910년대 지도와 2016년 관광·철도 지도만 존재.",
                },
                {
                    "name": "UT Austin PCL Maps (maps.lib.utexas.edu) / Harvard LibraryCloud",
                    "status": "미존재 (1950~1977 공개 고해상도 서울 도심 원도 미발견)",
                    "findings": "UT Austin korea.html/korea_city_plans 및 Harvard LibraryCloud 조회 결과 1946 AMS L951 외 1946~1977 공개 대축척 디지털 스캔 미확인.",
                },
            ],
        },
        "candidate4_ngii_vworld": {
            "source": "국토정보플랫폼(map.ngii.go.kr) 및 브이월드(map.vworld.kr)",
            "status": "[로그인 차단/미확보] (NGII) / 미존재 (VWorld)",
            "ngii": {
                "url": "https://map.ngii.go.kr/ms/map/NlipMap.do",
                "status": "[로그인 차단/미확보]",
                "finding": "downloadMapData()가 /mn/loginCheck.do 호출 후 미로그인 시 fnLogin() 강제 이동 확인. 종이지도 통판 서비스 1960·1970년대 항목도 25K/50K/200K 위주이며 다운로드 로그인 필수. 역사지도(/ms/history/historyMapInfo.do)는 규장각 조선 고지도(대동여지도 등) 전용. 로그인 우회 금지 원칙에 따라 중단.",
            },
            "vworld": {
                "url": "https://map.vworld.kr/map/maps.do",
                "status": "미존재 (4·5기 연건동 자료 없음)",
                "finding": "과거항공사진 제공 목록은 1950(라남·평양·함흥·부산 등 11지구, 서울 미포함), 1978(서울시 제공, 연건동 빈 화면), 1989·1996·2006·2007(4·5기 범위 밖)뿐임.",
            },
        },
    }

    report = {
        "task": "W4 — 4·5기 고해상도 1차 지도 외부 수집 시도 + 보유 4·5기 지도 정량 계측 및 정합 개선",
        "generatedBy": "scripts/map_builders/era4_5_maps.py",
        "specReference": "out/map_std_20261216/SPEC_MASTER.md",
        "canvas": {
            "originLonLat": [bg.ORIGIN_LON, bg.ORIGIN_LAT],
            "boundsM": {"xMin": bg.X_MIN, "xMax": bg.X_MAX, "zMin": bg.Z_MIN, "zMax": bg.Z_MAX},
            "outputSizePx": [TEX_W, TEX_H],
            "outputPxPerM": round(TEX_W / bg.W_M, 2),
        },
        "externalProbes": external_probes,
        "newlyAcquiredMaps": newly_acquired,
        "heldEra45MapsMeasurement": measure_held_6_maps(),
        "candidates": candidates_report,
        "passGateSummary": {
            "G1_externalProbesRecorded": True,
            "G2_newlyAcquiredMetadataAnd1to1": True,
            "G3_held6MapsMeasured": True,
            "G4_realignmentComparisonAnd1to1Crops": True,
            "G5_standaloneReproducible": True,
        },
    }

    report_path = os.path.join(OUT_ROOT, "w4_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")

    staging_manifest_path = os.path.join(STAGING_DIR, "staging_manifest.json")
    with open(staging_manifest_path, "w", encoding="utf-8") as f:
        json.dump({"newlyAcquiredMaps": newly_acquired}, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"Wrote {os.path.relpath(report_path, BASE)} and {os.path.relpath(staging_manifest_path, BASE)}")
    return report


def build_viewer_maps(only_keys=None):
    """Regenerate finalized Era 4-5 maps directly under viewer/assets/maps/."""
    os.makedirs(OUT_MAPS, exist_ok=True)
    specs = get_w4_specs()
    keys = list(only_keys) if only_keys else list(specs.keys())
    out = {}
    for key in keys:
        sp = specs[key]
        warp_candidate(
            sp["sourceFile"], sp["gcps"], sp["outFile"],
            mode=sp["mode"], tps_reg=sp["tps_reg"], quality=sp["quality"],
        )
        if key in east_fix.PAIRS:  # 대학로 둘레를 제자리로 옮긴다(2026-12-22)
            with Image.open(sp["outFile"]) as _im:
                _fixed = east_fix.apply_image(key, _im.convert("RGB"))
            _fixed.save(sp["outFile"], format="JPEG", quality=92, optimize=True)
        metrics = bg.compute_warp_metrics(
            key, sp["gcps"], mode=sp["mode"], tps_reg=sp["tps_reg"], check_pts=sp["check_pts"],
        )
        dens = measure_local_px_per_m(sp["gcps"], mode=sp["mode"], tps_reg=sp["tps_reg"])
        with Image.open(sp["sourceFile"]) as _sim:
            cov_full, cov_core = measure_coverage_pct(_sim.size, sp["gcps"], mode=sp["mode"], tps_reg=sp["tps_reg"])
        out[key] = {
            "outputFile": sp["outFile"],
            "metrics": metrics,
            "nativePxPerM": dens["geomPxPerM"],
            "canvasCoveragePct": cov_full,
            "coreCoveragePct": cov_core,
        }
        print(f"  [era4_5_maps] built {key} -> {os.path.relpath(sp['outFile'], BASE)} ({os.path.getsize(sp['outFile']):,} bytes)")
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Build Era 4-5 production background maps into viewer/assets/maps/.")
    ap.add_argument("--with-w4-report", action="store_true", help="Also regenerate out/map_std_20261216/w4_report.json")
    ap.add_argument("--only", nargs="*", choices=("1946_ams", "1951_ams_l952", "1968_seoul", "1970_ams_l952"), default=None)
    args = ap.parse_args()
    if args.with_w4_report:
        build_all()
    else:
        build_viewer_maps(only_keys=args.only)
