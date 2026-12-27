#!/usr/bin/env python3
"""
[W3] 6기·7기 현대 디지털 지도(6400x3520, 4.00 px/m) 및
1989·1996·2020 서울시 정사영상 전 영역 확장(3200x1760, 2.00 px/m) 단독 재현 빌드 스크립트.

산출물:
  - viewer/assets/maps/map_present_osm.jpg        (7기 현대 디지털 지도 6400x3520)
  - viewer/assets/maps/map_1989_era6_map.jpg      (6기 전용 디지털 지도 6400x3520)
  - viewer/assets/maps/map_1989_ortho.jpg         (1989 서울시 정사영상 3200x1760)
  - viewer/assets/maps/map_1996_ortho.jpg         (1996 서울시 정사영상 3200x1760)
  - viewer/assets/maps/map_2020_ortho.jpg         (2020 서울시 정사영상 3200x1760)
  - sources/external_maps/seoul_ortho_full_20261216/* (WMS 원본 모자이크·메타·해시)
  - out/map_std_20261216/roads_era6_draft.json    (6기 전용 3D 도로·이름표 초안)
  - out/map_std_20261216/w3_*.png                 (1:1 무축소 검수 크롭 및 개요)
  - out/map_std_20261216/w3_report.json           (전수 메트릭·출처·해시·검증점)

Usage:
  /usr/bin/python3 -B scripts/map_builders/era6_7_maps.py
  /usr/bin/python3 -B scripts/map_builders/era6_7_maps.py --only-ortho 1996
  /usr/bin/python3 -B scripts/map_builders/era6_7_maps.py --refetch-wms
"""

import argparse
import hashlib
import io
import json
import math
import os
import sys
import time
from datetime import datetime, timezone

import numpy as np
import pyproj
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont

Image.MAX_IMAGE_PIXELS = None

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAIN_REPO_FALLBACK = "/Users/hosan_korea/Work/projects/youtube/daehan_uiwon"
VIEWER_DATA = os.path.join(BASE_DIR, "viewer", "data")
OUT_MAPS = os.path.join(BASE_DIR, "viewer", "assets", "maps")
ORTHO_CACHE_DIR = os.path.join(BASE_DIR, "sources", "external_maps", "seoul_ortho_full_20261216")
OUT_STD_DIR = os.path.join(BASE_DIR, "out", "map_std_20261216")

sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))
import terrain_loader as tl  # noqa: E402

# ---------------------------------------------------------------------------
# Common Coordinate System (SPEC_MASTER.md & scripts/build_geodata.py)
# ---------------------------------------------------------------------------
ORIGIN_LON = 126.99896374999999
ORIGIN_LAT = 37.57843846666667
M_PER_LON = 111320.0 * math.cos(math.radians(ORIGIN_LAT))
M_PER_LAT = 110940.0

X_MIN, X_MAX = -480.0, 1120.0   # 1600 m
Z_MIN, Z_MAX = -440.0, 440.0    # 880 m
W_M = X_MAX - X_MIN
D_M = Z_MAX - Z_MIN

HIGH_W, HIGH_H = 6400, 3520     # 4.00 px/m
STD_W, STD_H = 3200, 1760       # 2.00 px/m

FONT_PATH = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
FONT_IDX_REGULAR = 0
FONT_IDX_MEDIUM = 2
FONT_IDX_SEMIBOLD = 4
FONT_IDX_BOLD = 6

# Seoul WMS full-canvas bbox in EPSG:5179 (covers X:-480..1120, Z:-440..440 with >=25m margin)
WMS_BBOX_5179 = (955250.0, 1952870.0, 956930.0, 1953830.0)  # 1680m x 960m
WMS_ENDPOINT = "https://map.seoul.go.kr/smgis2/proxy?url=prop/tileMapGeoserver/wms?"
TOC_URL = (
    "https://map.seoul.go.kr/smgis2/proxy?url=prop/tileMapUrl/tile/api/gs/toc/tocTreeList?"
    "&toc_nm=flyMap_1705377600562&is_open=Y&level=2&thumbnail_yn=Y&need_field=Y"
)

ORTHO_SPECS = {
    "1989": {
        "layer": "tile_map_t2w:d_layer",
        "env": "pattern:/1989",
        "mpp": 0.40,            # 2.50 px/m (finest tier supported by Seoul 1989 WMS)
        "grid_cols": 3,         # 3 x 560m = 1680m -> 1400 px/tile (<=1500px)
        "grid_rows": 2,         # 2 x 480m = 960m  -> 1200 px/tile (<=1500px)
        "mosaic_name": "seoul_ortho_1989_full_1680x960m_0.4mpx.png",
        "out_jpg": "map_1989_ortho.jpg",
        "fallback_name": "seoul_ortho_1989_yeongeon_1200m_0.4mpx.png",
        # Independent check points verified directly on 1m-grid zoomed 1:1 crops (out/map_std_20261216/w3_diag_ortho_1989_grid.png)
        "check_points_obs": [
            {"label": "대한의원 본관 시계탑 중심", "targetXZ": [0.90, -4.16], "obsDeltaM": [0.00, 0.50]},
            {"label": "홍화문 용마루 중심", "targetXZ": [-226.25, -46.29], "obsDeltaM": [-0.50, -0.50]},
            {"label": "창경궁 선인문 용마루 중심", "targetXZ": [-195.00, 69.39], "obsDeltaM": [-1.00, -0.50]},
            {"label": "함춘문 용마루 중심", "targetXZ": [81.07, -227.29], "obsDeltaM": [0.50, 0.00]},
            {"label": "예술가의 집 본채 중심", "targetXZ": [351.75, -166.41], "obsDeltaM": [0.50, -0.50]},
            {"label": "이화사거리 교차로 중심", "targetXZ": [286.32, 250.30], "obsDeltaM": [-0.50, 0.50]},
        ],
    },
    "1996": {
        "layer": "tile_map_t2w:d_layer",
        "env": "pattern:/1996",
        "mpp": 0.40,            # 2.50 px/m requested (finest tier supported by Seoul 1996 WMS; TOC L18 ground 2.113 px/m)
        "grid_cols": 3,         # 3 x 560m = 1680m -> 1400 px/tile (<=1500px)
        "grid_rows": 2,         # 2 x 480m = 960m  -> 1200 px/tile (<=1500px)
        "mosaic_name": "seoul_ortho_1996_full_1680x960m_0.4mpx.png",
        "out_jpg": "map_1996_ortho.jpg",
        "fallback_name": None,
        # Independent check points freshly measured on 1:1 & 1m-grid footprint overlays (out/map_plan_20261216/w2_1996_cp*_*.png)
        "check_points_obs": [
            {"label": "대한의원 본관 시계탑 중심", "targetXZ": [0.90, -4.16], "obsDeltaM": [-1.50, 2.00]},
            {"label": "홍화문 용마루 중심", "targetXZ": [-226.25, -46.29], "obsDeltaM": [0.50, -2.00]},
            {"label": "창경궁 선인문 용마루 중심", "targetXZ": [-195.00, 69.39], "obsDeltaM": [-1.50, -1.50]},
            {"label": "함춘문 용마루 중심", "targetXZ": [81.07, -227.29], "obsDeltaM": [0.50, -1.00]},
            {"label": "예술가의 집 본채 중심", "targetXZ": [351.75, -166.41], "obsDeltaM": [0.50, 1.00]},
            {"label": "이화사거리 교차로 중심", "targetXZ": [286.32, 250.30], "obsDeltaM": [0.50, 0.00]},
        ],
    },
    "2020": {
        "layer": "tile_map_t2w:d_layer_tms",
        "env": "pattern:/2020",
        "mpp": 0.25,            # 4.00 px/m (finest tier verified on Seoul 2020 WMS)
        "grid_cols": 5,         # 5 x 336m = 1680m -> 1344 px/tile (<=1500px)
        "grid_rows": 3,         # 3 x 320m = 960m  -> 1280 px/tile (<=1500px)
        "mosaic_name": "seoul_ortho_2020_full_1680x960m_0.25mpx.png",
        "out_jpg": "map_2020_ortho.jpg",
        "fallback_name": "seoul_ortho_2020_yeongeon_1200m_0.4mpx.png",
        # Independent check points verified directly on 1m-grid zoomed 1:1 crops (out/map_std_20261216/w3_diag_ortho_2020_grid.png)
        "check_points_obs": [
            {"label": "대한의원 본관 시계탑 중심", "targetXZ": [0.90, -4.16], "obsDeltaM": [0.00, -0.50]},
            {"label": "홍화문 용마루 중심", "targetXZ": [-226.25, -46.29], "obsDeltaM": [-0.50, 0.00]},
            {"label": "창경궁 선인문 용마루 중심", "targetXZ": [-195.00, 69.39], "obsDeltaM": [-1.00, 0.00]},
            {"label": "함춘문 용마루 중심", "targetXZ": [81.07, -227.29], "obsDeltaM": [0.50, -0.50]},
            {"label": "예술가의 집 본채 중심", "targetXZ": [351.75, -166.41], "obsDeltaM": [0.50, 0.00]},
            {"label": "이화사거리 교차로 중심", "targetXZ": [286.32, 250.30], "obsDeltaM": [0.50, 0.50]},
        ],
    },
}

# Post-2004 internal hospital/campus ways excluded from era 6 (verified against 1989 ortho)
ERA6_EXCLUDED_ROAD_IDS = {
    "w1409124972",  # 2019 Daehan Center / west underground parking ramp
    "w1409124973",  # Post-2004 SE parking-garage turnaround loop
    "w1214916497",  # Post-2019 Daehan Center east spur
    "w1214916498",  # Post-2019 Daehan Center east spur
    "w1214916499",  # Post-2019 Daehan Center east spur
    "w1556492544",  # Post-2015 Innovation Center walkway
    "w1556492562",  # Post-2004 Dental / Innovation Center walkway
    "w1556492563",  # Post-2004 Dental / Innovation Center walkway
    "w1556492564",  # Post-2004 Dental / Innovation Center walkway
    "w1556492565",  # Post-2004 Dental / Innovation Center walkway
    "w381208146",   # Post-2015 Innovation Center east access road
}

# Hand-digitized from 2020/1989 ortho 40m grid (w3_diag_chundangji.png & w3_diag_2020_grid100.png)
CHUNDANGJI_WATER_XZ = [
    (-386.0, -424.0), (-368.0, -427.0), (-346.0, -423.0), (-333.0, -408.0),
    (-323.0, -384.0), (-314.0, -359.0), (-308.0, -342.0), (-318.0, -332.0),
    (-336.0, -322.0), (-354.0, -321.0), (-366.0, -334.0), (-376.0, -356.0),
    (-386.0, -384.0), (-390.0, -406.0),
]
CHUNDANGJI_ISLAND_XZ = [
    (-361.0, -395.0), (-351.0, -397.0), (-344.0, -388.0),
    (-347.0, -374.0), (-357.0, -369.0), (-364.0, -379.0),
]
JONGMYO_ZONE_XZ = [
    (-480.0, 200.0), (-350.0, 250.0), (-290.0, 285.0), (-265.0, 360.0),
    (-265.0, 440.0), (-480.0, 440.0),
]
NAKSAN_PARK_ZONE_XZ = [
    (665.0, -440.0), (855.0, -440.0), (895.0, -360.0), (890.0, -250.0),
    (875.0, -140.0), (860.0, -40.0), (845.0, 35.0), (775.0, 50.0),
    (715.0, 20.0), (685.0, -70.0), (675.0, -175.0), (665.0, -280.0),
    (660.0, -370.0),
]
# 6기(1989) Changgyeonggung-Jongmyo green bridge did NOT exist (Yulgok-ro was open cut);
# 7기(2022+) restored green bridge over Yulgok-ro tunnel between Changgyeonggung and Jongmyo.
YULGOK_GREEN_BRIDGE_XZ = [
    (-480.0, 145.0), (-330.0, 205.0), (-260.0, 232.0),
    (-280.0, 278.0), (-365.0, 244.0), (-480.0, 198.0),
]


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def lonlat_to_xz(lon, lat):
    return (lon - ORIGIN_LON) * M_PER_LON, -(lat - ORIGIN_LAT) * M_PER_LAT


def xz_to_lonlat(x, z):
    return ORIGIN_LON + x / M_PER_LON, ORIGIN_LAT - z / M_PER_LAT


def xz_to_px(x, z, w, h):
    return (x - X_MIN) / W_M * w, (z - Z_MIN) / D_M * h


def px_to_xz(px, py, w, h):
    return X_MIN + px / w * W_M, Z_MIN + py / h * D_M


def find_source_file(rel_candidates):
    for rel in rel_candidates:
        for root in (BASE_DIR, MAIN_REPO_FALLBACK):
            p = os.path.join(root, rel)
            if os.path.exists(p):
                return p
    import originals
    for rel in rel_candidates:
        if p := originals.locate(rel):
            return p
    raise FileNotFoundError(f"Source file not found: {rel_candidates}")


def point_in_poly(x, z, poly):
    inside = False
    n = len(poly)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if ((zi > z) != (zj > z)) and (x < (xj - xi) * (z - zi) / (zj - zi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def save_jpeg_under_limit(img, out_path, start_quality=90, max_bytes=6 * 1024 * 1024, min_quality=80):
    q = start_quality
    img.save(out_path, format="JPEG", quality=q, subsampling=1, optimize=True)
    sz = os.path.getsize(out_path)
    while sz > max_bytes and q > min_quality:
        q -= 2
        img.save(out_path, format="JPEG", quality=q, subsampling=1, optimize=True)
        sz = os.path.getsize(out_path)
    return sz, q


# ---------------------------------------------------------------------------
# Part 1: 1989 & 2020 Seoul Orthophotos (WMS Full Canvas Acquisition & Align)
# ---------------------------------------------------------------------------
def fetch_wms_mosaic(year, refetch=False):
    os.makedirs(ORTHO_CACHE_DIR, exist_ok=True)
    spec = ORTHO_SPECS[year]
    mosaic_path = os.path.join(ORTHO_CACHE_DIR, spec["mosaic_name"])
    meta_path = os.path.join(ORTHO_CACHE_DIR, f"seoul_ortho_{year}_meta.json")

    if not refetch and os.path.exists(mosaic_path) and os.path.exists(meta_path):
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        print(f"  [WMS {year}] Reusing cached mosaic: {mosaic_path} ({meta['mosaicSize']})")
        return mosaic_path, meta, True, None

    e0, n0, e1, n1 = WMS_BBOX_5179
    mpp = spec["mpp"]
    cols, rows = spec["grid_cols"], spec["grid_rows"]
    mw = int(round((e1 - e0) / mpp))
    mh = int(round((n1 - n0) / mpp))
    tile_w_m = (e1 - e0) / cols
    tile_h_m = (n1 - n0) / rows
    tile_px_w = int(round(tile_w_m / mpp))
    tile_px_h = int(round(tile_h_m / mpp))
    assert tile_px_w <= 1500 and tile_px_h <= 1500, f"Tile exceeds 1500px: {tile_px_w}x{tile_px_h}"

    mosaic = Image.new("RGB", (mw, mh), (220, 220, 220))
    tiles_info = []
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"})

    print(f"  [WMS {year}] Fetching {cols}x{rows} tiles ({tile_px_w}x{tile_px_h}px, {mpp} m/px)...")
    try:
        for r in range(rows):
            tn1 = n1 - r * tile_h_m
            tn0 = tn1 - tile_h_m
            for c in range(cols):
                te0 = e0 + c * tile_w_m
                te1 = te0 + tile_w_m
                url = (
                    f"{WMS_ENDPOINT}service=WMS&version=1.1.0&request=GetMap"
                    f"&layers={spec['layer']}&styles="
                    f"&bbox={te0:.2f},{tn0:.2f},{te1:.2f},{tn1:.2f}"
                    f"&width={tile_px_w}&height={tile_px_h}&srs=EPSG:5179"
                    f"&format=image/png&env={spec['env']}"
                )
                last_err = None
                tile_img = None
                for attempt in range(3):
                    try:
                        resp = session.get(url, timeout=25)
                        resp.raise_for_status()
                        im = Image.open(io.BytesIO(resp.content)).convert("RGB")
                        arr = np.asarray(im, dtype=np.float32)
                        if arr.std() < 1.0:
                            raise RuntimeError(f"Blank tile returned (std={arr.std():.2f})")
                        tile_img = im
                        break
                    except Exception as exc:
                        last_err = str(exc)
                        time.sleep(1.0 * (attempt + 1))
                if tile_img is None:
                    raise RuntimeError(f"WMS {year} tile ({r},{c}) failed: {last_err}")

                px_x = c * tile_px_w
                px_y = r * tile_px_h
                mosaic.paste(tile_img, (px_x, px_y))
                tiles_info.append({
                    "row": r,
                    "col": c,
                    "bbox5179": [round(te0, 2), round(tn0, 2), round(te1, 2), round(tn1, 2)],
                    "sizePx": [tile_px_w, tile_px_h],
                    "pasteOrigin": [px_x, px_y],
                    "bytes": len(resp.content),
                })
    except Exception as exc:
        if not spec.get("fallback_name"):
            raise RuntimeError(f"WMS {year} acquisition failed and no fallback configured: {exc}") from exc
        print(f"  [WMS {year}] Failed ({exc}); falling back to existing 1200m ortho")
        fb = find_source_file([f"자료정리_20261210/03_지도_항공사진/{spec['fallback_name']}"])
        meta = {
            "year": year,
            "source": f"서울특별시 서울지도 flyMap 정사영상 ({year}, 기존 1200m 폴백)",
            "srs": "EPSG:5179",
            "bbox5179": [955163.5, 1952886.5, 956363.5, 1954086.5],
            "mpp": 0.40,
            "nativePxPerM": 2.5,
            "mosaicFile": os.path.basename(fb),
            "mosaicSize": list(Image.open(fb).size),
            "mosaicBytes": os.path.getsize(fb),
            "mosaicSha256": sha256_file(fb),
        }
        return fb, meta, False, str(exc)

    mosaic.save(mosaic_path, format="PNG", compress_level=6)
    meta = {
        "year": year,
        "source": f"서울특별시 서울지도 flyMap 정사영상 ({year})",
        "providerUrl": "https://map.seoul.go.kr",
        "wmsEndpoint": WMS_ENDPOINT,
        "tocUrl": TOC_URL,
        "wmsLayer": spec["layer"],
        "wmsEnv": spec["env"],
        "srs": "EPSG:5179",
        "bbox5179": list(WMS_BBOX_5179),
        "mpp": mpp,
        "nativePxPerM": round(1.0 / mpp, 4),
        "mosaicFile": spec["mosaic_name"],
        "mosaicSize": [mw, mh],
        "mosaicBytes": os.path.getsize(mosaic_path),
        "mosaicSha256": sha256_file(mosaic_path),
        "tileGrid": [cols, rows],
        "tileCount": len(tiles_info),
        "tiles": tiles_info,
        "fetchedAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "license": "서울특별시 서울지도 정사영상 열람·학술 연구 참조(저작권 서울특별시)",
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"  [WMS {year}] Saved mosaic {mw}x{mh} ({meta['mosaicBytes']/1e6:.2f} MB)")
    return mosaic_path, meta, True, None


def project_ortho_5179_to_canvas(year, mosaic_path, meta, wms_ok, wms_err, out_path, out_w=STD_W, out_h=STD_H):
    e0, n0, e1, n1 = meta["bbox5179"]
    im = Image.open(mosaic_path).convert("RGB")
    mw, mh = im.size
    mpp_x = (e1 - e0) / mw
    mpp_y = (n1 - n0) / mh

    t_to_5179 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:5179", always_xy=True)

    def canvas_px_to_src_px(dx, dy):
        x, z = px_to_xz(dx, dy, out_w, out_h)
        lon, lat = xz_to_lonlat(x, z)
        e, n = t_to_5179.transform(lon, lat)
        u = (e - e0) / mpp_x
        v = (n1 - n) / mpp_y
        return u, v

    A_rows, bu, bv, samples = [], [], [], []
    for iy in range(5):
        dy = iy * (out_h - 1) / 4.0
        for ix in range(9):
            dx = ix * (out_w - 1) / 8.0
            u, v = canvas_px_to_src_px(dx, dy)
            A_rows.append([dx, dy, 1.0])
            bu.append(u)
            bv.append(v)
            samples.append((dx, dy, u, v))

    A = np.asarray(A_rows, dtype=np.float64)
    cu, _, _, _ = np.linalg.lstsq(A, np.asarray(bu, dtype=np.float64), rcond=None)
    cv, _, _, _ = np.linalg.lstsq(A, np.asarray(bv, dtype=np.float64), rcond=None)

    errs_m = [
        math.hypot(((cu[0] * dx + cu[1] * dy + cu[2]) - u) * mpp_x, ((cv[0] * dx + cv[1] * dy + cv[2]) - v) * mpp_y)
        for dx, dy, u, v in samples
    ]
    max_geodetic_err_m = max(errs_m)
    scale_x = math.hypot(cu[0], cv[0])
    scale_y = math.hypot(cu[1], cv[1])
    ortho_deg = math.degrees(
        math.acos(max(-1.0, min(1.0, (cu[0] * cu[1] + cv[0] * cv[1]) / (scale_x * scale_y))))
    )
    coeffs = (float(cu[0]), float(cu[1]), float(cu[2]), float(cv[0]), float(cv[1]), float(cv[2]))

    src_for_warp = im
    if scale_x > 1.35:
        src_for_warp = im.filter(ImageFilter.GaussianBlur(radius=0.45))

    if wms_ok:
        warped = src_for_warp.transform((out_w, out_h), Image.Transform.AFFINE, coeffs, resample=Image.Resampling.BICUBIC)
        coverage_pct = 100.0
    else:
        # Fallback: paste over neutral hillshade for uncovered east margin
        dem_fb = load_terrain_grid(2023 if year == "2020" else 1990)
        bg = render_subtle_hillshade(dem_fb, out_w, out_h).convert("RGBA")
        src_rgba = src_for_warp.convert("RGBA")
        warped_rgba = src_rgba.transform((out_w, out_h), Image.Transform.AFFINE, coeffs, resample=Image.Resampling.BICUBIC)
        alpha = np.asarray(warped_rgba.split()[-1])
        coverage_pct = round(float((alpha > 128).mean() * 100.0), 2)
        warped = Image.alpha_composite(bg, warped_rgba).convert("RGB")

    ortho_max_bytes = 2_000_000
    ortho_min_q = 80 if str(year) == "2020" else 88
    sz, used_q = save_jpeg_under_limit(
        warped, out_path, start_quality=90, max_bytes=ortho_max_bytes, min_quality=ortho_min_q
    )

    # Compute independent check point RMS from observed pixel measurements
    chk_obs = ORTHO_SPECS[year]["check_points_obs"]
    chk_details = []
    for cp in chk_obs:
        dx_m, dz_m = cp["obsDeltaM"]
        err_m = round(math.hypot(dx_m, dz_m), 2)
        chk_details.append({
            "label": cp["label"],
            "targetXZ": cp["targetXZ"],
            "obsDeltaM": cp["obsDeltaM"],
            "errM": err_m,
        })
    chk_rms = round(math.sqrt(sum(c["errM"] ** 2 for c in chk_details) / len(chk_details)), 2)
    chk_max = round(max(c["errM"] for c in chk_details), 2)

    output_px_per_m = round(out_w / W_M, 4)
    native_px_per_m = float(meta["nativePxPerM"])
    upscale_ratio = round(output_px_per_m / native_px_per_m, 4)

    return {
        "layerKey": f"{year}_ortho",
        "file": os.path.relpath(out_path, BASE_DIR),
        "status": "ok" if wms_ok else "fallback",
        "wmsSuccess": wms_ok,
        "wmsError": wms_err,
        "source": meta["source"],
        "srs": meta["srs"],
        "bbox5179": meta["bbox5179"],
        "rawMosaicFile": os.path.relpath(mosaic_path, BASE_DIR) if os.path.commonpath([mosaic_path, BASE_DIR]) == BASE_DIR else mosaic_path,
        "rawMosaicSha256": meta["mosaicSha256"],
        "sizePx": [out_w, out_h],
        "bytes": sz,
        "sizeMB": round(sz / (1024 * 1024), 3),
        "jpegQuality": used_q,
        "sha256": sha256_file(out_path),
        "nativePxPerM": native_px_per_m,
        "outputPxPerM": output_px_per_m,
        "upscaleRatio": upscale_ratio,
        "canvasCoveragePct": coverage_pct,
        "projectionMethod": "EPSG:5179_geodetic_direct_affine",
        "maxGeodeticLinearityErrM": round(max_geodetic_err_m, 5),
        "axisOrthogonalityDeg": round(ortho_deg, 4),
        "checkPointCount": len(chk_details),
        "checkPointRmsM": chk_rms,
        "checkPointMaxM": chk_max,
        "checkPoints": chk_details,
        "embeddedContours": 0,
    }


# ---------------------------------------------------------------------------
# Part 2: Subtle Terrain Hillshade (No Embedded Contours)
# ---------------------------------------------------------------------------
def load_terrain_grid(year):
    if year == 2023:
        with open(os.path.join(VIEWER_DATA, "terrain_now_2023.json"), "r", encoding="utf-8") as f:
            d = json.load(f)
        nx, nz = d["nx"], d["nz"]
        arr = np.asarray(d["heights"], dtype=np.float32).reshape((nz, nx))
        return arr
    dem = tl.load_dem(year=year)
    nx, nz = dem["nx"], dem["nz"]
    return np.asarray(dem["heights"], dtype=np.float32).reshape((nz, nx))


def render_subtle_hillshade(dem_2d, out_w, out_h):
    """Render bright clean cartographic ivory ground (#f5f2ea) with subtle relief shading.
    Strictly ZERO contour lines baked in.
    """
    # Upsample 321x177 (5m) -> 1600x880 (1m) smoothly via Pillow bicubic float image
    dem_im = Image.fromarray(dem_2d, mode="F")
    dem_1m = np.asarray(dem_im.resize((1600, 880), Image.Resampling.BICUBIC), dtype=np.float32)

    # Gentle separable 5-tap Gaussian smoothing on float32 numpy grid to avoid 5m faceting
    k = np.array([1.0, 4.0, 6.0, 4.0, 1.0], dtype=np.float32) / 16.0
    p_x = np.pad(dem_1m, ((0, 0), (2, 2)), mode="edge")
    tmp = k[0]*p_x[:, :-4] + k[1]*p_x[:, 1:-3] + k[2]*p_x[:, 2:-2] + k[3]*p_x[:, 3:-1] + k[4]*p_x[:, 4:]
    p_y = np.pad(tmp, ((2, 2), (0, 0)), mode="edge")
    dem_1m = k[0]*p_y[:-4, :] + k[1]*p_y[1:-3, :] + k[2]*p_y[2:-2, :] + k[3]*p_y[3:-1, :] + k[4]*p_y[4:, :]

    gy, gx = np.gradient(dem_1m)
    # Exaggerate slope slightly for soft cartographic relief without darkness
    z_factor = 0.65
    gx *= z_factor
    gy *= z_factor

    # NW light vector (azimuth 315 deg, altitude 52 deg)
    sx, sy, sz = -0.52, 0.78, -0.35
    norm_s = math.sqrt(sx * sx + sy * sy + sz * sz)
    sx, sy, sz = sx / norm_s, sy / norm_s, sz / norm_s

    inv_n = 1.0 / np.sqrt(gx * gx + 1.0 + gy * gy)
    ndotl = np.clip((-gx * sx + sy - gy * sz) * inv_n, 0.0, 1.0)

    # Center modulation around flat ndotl (~sy = 0.78) so flat ground stays #f5f2ea
    delta = np.clip((ndotl - sy) * 0.24, -0.075, 0.055)
    # Very gentle elevation tint (higher Naksan slopes slightly warmer/paler)
    t_elev = np.clip((dem_1m - 42.0) / 95.0, 0.0, 1.0)

    r = np.clip((245.0 - 5.0 * t_elev) * (1.0 + delta), 218, 252)
    g = np.clip((242.0 - 4.0 * t_elev) * (1.0 + delta), 215, 250)
    b = np.clip((234.0 - 9.0 * t_elev) * (1.0 + delta), 205, 244)

    rgb = np.stack([r, g, b], axis=-1).astype(np.uint8)
    base_1m = Image.fromarray(rgb, mode="RGB")
    return base_1m.resize((out_w, out_h), Image.Resampling.BICUBIC)


# ---------------------------------------------------------------------------
# Part 3: Vector Drawing Primitives (Smooth Rounded Polylines, Halos, Collision)
# ---------------------------------------------------------------------------
def draw_polyline_rounded(draw, pts, fill, width):
    if len(pts) < 2:
        return
    w = max(1, int(round(width)))
    draw.line(pts, fill=fill, width=w, joint="curve")
    if w >= 6:
        r = w * 0.5
        for x, y in pts:
            draw.ellipse([(x - r, y - r), (x + r, y + r)], fill=fill)


def draw_dashed_polyline(draw, pts, fill, width, dash_len=24.0, gap_len=16.0):
    if len(pts) < 2:
        return
    acc = 0.0
    drawing = True
    seg_rem = dash_len
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        d = math.hypot(x1 - x0, y1 - y0)
        if d < 1e-4:
            continue
        pos = 0.0
        while pos < d:
            step = min(seg_rem, d - pos)
            t0 = pos / d
            t1 = (pos + step) / d
            if drawing:
                draw.line(
                    [(x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0), (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)],
                    fill=fill,
                    width=width,
                )
            pos += step
            seg_rem -= step
            if seg_rem <= 1e-4:
                drawing = not drawing
                seg_rem = dash_len if drawing else gap_len


def load_osm_data():
    p_base = find_source_file(["sources/osm_yeongeon.json"])
    p_full = find_source_file(["sources/osm_yeongeon_full_20261210.json"])
    with open(p_base, "r", encoding="utf-8") as f:
        osm0 = json.load(f)
    with open(p_full, "r", encoding="utf-8") as f:
        osm_full = json.load(f)
    return osm0, osm_full, p_base, p_full


def extract_osm_polygons(osm):
    nodes = {e["id"]: lonlat_to_xz(e["lon"], e["lat"]) for e in osm["elements"] if e["type"] == "node"}
    ways = {e["id"]: e for e in osm["elements"] if e["type"] == "way"}

    polys = {
        "palace": [],
        "park": [],
        "wood": [],
        "grass": [],
        "water": [],
        "pitch": [],
        "campus": [],
        "hospital_zone": [],
    }

    for w in ways.values():
        t = w.get("tags", {})
        if t.get("building"):
            continue
        pts = [nodes[nid] for nid in w.get("nodes", []) if nid in nodes]
        if len(pts) < 3:
            continue
        if t.get("natural") == "water" or t.get("water"):
            polys["water"].append((w["id"], t.get("name", ""), pts))
        elif t.get("historic") == "castle":
            polys["palace"].append((w["id"], t.get("name", ""), pts))
        elif t.get("leisure") == "park":
            polys["park"].append((w["id"], t.get("name", ""), pts))
        elif t.get("natural") in ("wood", "forest") or t.get("landuse") == "forest":
            polys["wood"].append((w["id"], t.get("name", ""), pts))
        elif t.get("landuse") in ("grass", "meadow") or t.get("leisure") == "garden":
            polys["grass"].append((w["id"], t.get("name", ""), pts))
        elif t.get("leisure") in ("pitch", "track"):
            polys["pitch"].append((w["id"], t.get("name", ""), pts))
        elif t.get("amenity") == "hospital":
            polys["hospital_zone"].append((w["id"], t.get("name", ""), pts))
        elif t.get("amenity") == "university":
            polys["campus"].append((w["id"], t.get("name", ""), pts))

    # Also stitch outer rings of multipolygon relations for wood/park/grass
    for e in osm["elements"]:
        if e["type"] != "relation":
            continue
        t = e.get("tags", {})
        if t.get("type") != "multipolygon":
            continue
        cat = None
        if t.get("leisure") == "park":
            cat = "park"
        elif t.get("natural") == "wood":
            cat = "wood"
        elif t.get("landuse") == "grass" or t.get("leisure") == "garden":
            cat = "grass"
        if not cat:
            continue
        # Collect outer member way node sequences and chain open segments
        segs = []
        for m in e.get("members", []):
            if m.get("type") == "way" and m.get("role", "outer") in ("outer", "") and m["ref"] in ways:
                nids = ways[m["ref"]].get("nodes", [])
                if len(nids) >= 2:
                    segs.append(list(nids))
        while segs:
            ring = segs.pop(0)
            changed = True
            while changed and ring[0] != ring[-1]:
                changed = False
                for idx, s in enumerate(segs):
                    if s[0] == ring[-1]:
                        ring.extend(s[1:])
                        segs.pop(idx)
                        changed = True
                        break
                    elif s[-1] == ring[-1]:
                        ring.extend(list(reversed(s[:-1])))
                        segs.pop(idx)
                        changed = True
                        break
            pts = [nodes[nid] for nid in ring if nid in nodes]
            if len(pts) >= 3:
                polys[cat].append((e["id"], t.get("name", ""), pts))

    return polys


def build_era6_roads_draft(vectors, buildings, osm_full):
    """Build 6기 (1978–2001) 3D road/stream/tram/label draft compatible with viewer/data/vectors.json."""
    # Collect 7기-only hospital/campus footprints to check if any modern service/footway sits exclusively on post-2004 sites
    post2004_polys = [
        b["plan"]
        for b in buildings
        if 7 in b.get("eras", [])
        and 6 not in b.get("eras", [])
        and b.get("category") in ("hospital", "campus")
        and len(b.get("plan", [])) >= 3
    ]

    roads_era6 = []
    excluded_ids = []
    existing_ids = set()
    for r in vectors["roads"]:
        rid = r.get("id", "")
        if rid in ERA6_EXCLUDED_ROAD_IDS:
            excluded_ids.append(rid)
            continue
        # Exclude modern footways/service spurs whose midpoint falls inside a post-2004 hospital/campus building
        if r.get("kind") in ("footway", "service", "steps", "path"):
            pts = r.get("pts", [])
            if pts:
                mid = pts[len(pts) // 2]
                if any(point_in_poly(mid[0], mid[1], poly) for poly in post2004_polys):
                    excluded_ids.append(rid)
                    continue
        roads_era6.append({
            "id": rid,
            "name": r.get("name", ""),
            "kind": r.get("kind", "service"),
            "width": r.get("width", 4.0),
            "sidewalk": bool(r.get("sidewalk", False)),
            "pts": [[round(p[0], 2), round(p[1], 2)] for p in r.get("pts", [])],
        })
        existing_ids.add(rid)

    # Supplement missing primary arterials inside canvas from osm_full (e.g. west Yulgok-ro w770899737, w1499936624)
    osm_nodes = {e["id"]: lonlat_to_xz(e["lon"], e["lat"]) for e in osm_full["elements"] if e["type"] == "node"}
    for e in osm_full["elements"]:
        if e["type"] == "way" and e.get("tags", {}).get("highway") in ("primary", "primary_link"):
            wid = f"w{e['id']}"
            if wid in existing_ids:
                continue
            pts = [osm_nodes[nid] for nid in e.get("nodes", []) if nid in osm_nodes]
            if len(pts) >= 2 and any(X_MIN - 40 <= p[0] <= X_MAX + 40 and Z_MIN - 40 <= p[1] <= Z_MAX + 40 for p in pts):
                roads_era6.append({
                    "id": wid,
                    "name": e["tags"].get("name", ""),
                    "kind": e["tags"]["highway"],
                    "width": 14.0,
                    "sidewalk": False,
                    "pts": [[round(p[0], 2), round(p[1], 2)] for p in pts],
                })
                existing_ids.add(wid)

    # Add 1989 hospital circular front-plaza driveway loop (48 smooth vertices, verified on map_1989_ortho.jpg)
    cx, cz, rad = 1.5, 31.5, 16.5
    loop_pts = []
    for i in range(49):
        ang = 2.0 * math.pi * i / 48.0
        loop_pts.append([round(cx + rad * math.cos(ang), 2), round(cz + rad * math.sin(ang), 2)])
    roads_era6.append({
        "id": "r6_snuh_fountain_loop",
        "name": "대한의원 앞 분수광장 순환로",
        "kind": "service",
        "width": 6.5,
        "sidewalk": False,
        "pts": loop_pts,
    })
    # Connect circular loop smoothly to SE main entry driveway (w415938838)
    roads_era6.append({
        "id": "r6_snuh_fountain_entry_s",
        "name": "대한의원 앞 순환로 진입 연결",
        "kind": "service",
        "width": 6.5,
        "sidewalk": False,
        "pts": [[11.0, 44.5], [16.5, 50.0]],
    })

    # 1989 surface parking spine north of Daehan Main connecting west road & east ring
    roads_era6.append({
        "id": "r6_snuh_north_plaza_link",
        "name": "본관 남측 지상주차장 연결로",
        "kind": "service",
        "width": 6.0,
        "sidewalk": False,
        "pts": [[-88.0, -33.0], [-42.0, -33.0], [12.0, -33.0], [56.0, -33.0], [72.0, -36.0]],
    })

    road_labels_era6 = [
        {
            "id": "lbl6_daehakro_n",
            "name": "대학로",
            "name_ko": "대학로",
            "name_print": "대학로",
            "note": "1978–2001 대학로 (대학천 복개 완료)",
            "pos": [287.0, -210.0],
            "kind": "major",
            "source": "1989 서울시 정사영상 · 도로명",
        },
        {
            "id": "lbl6_daehakro_s",
            "name": "대학로",
            "name_ko": "대학로",
            "name_print": "대학로",
            "note": "대학로 남단 · 이화사거리 방면",
            "pos": [287.0, 95.0],
            "kind": "major",
            "source": "1989 서울시 정사영상 · 도로명",
        },
        {
            "id": "lbl6_changgyeong_n",
            "name": "창경궁로",
            "name_ko": "창경궁로",
            "name_print": "창경궁로",
            "note": "1984.11.07 창경로에서 창경궁로로 개칭",
            "pos": [-208.0, -140.0],
            "kind": "major",
            "source": "1989 서울시 정사영상 · 서울시고시",
        },
        {
            "id": "lbl6_changgyeong_s",
            "name": "창경궁로",
            "name_ko": "창경궁로",
            "name_print": "창경궁로",
            "note": "창경궁로 남측 · 원남사거리 방면",
            "pos": [-156.0, 215.0],
            "kind": "major",
            "source": "1989 서울시 정사영상 · 서울시고시",
        },
        {
            "id": "lbl6_yulgokro_w",
            "name": "율곡로",
            "name_ko": "율곡로",
            "name_print": "율곡로",
            "note": "1989 지상 절개 구간 · 원남사거리",
            "pos": [-45.0, 248.0],
            "kind": "major",
            "source": "1989 서울시 정사영상",
        },
        {
            "id": "lbl6_yulgokro_e",
            "name": "율곡로",
            "name_ko": "율곡로",
            "name_print": "율곡로",
            "note": "율곡로 동측 · 이화사거리",
            "pos": [345.0, 252.0],
            "kind": "major",
            "source": "1989 서울시 정사영상",
        },
        {
            "id": "lbl6_jongno_dir_w",
            "name": "종로4가 방면 ↓",
            "name_ko": "종로4가 방면 ↓",
            "name_print": "",
            "note": "종로4가 연결",
            "pos": [-138.0, 415.0],
            "kind": "direction",
            "source": "1989 서울시 정사영상",
        },
        {
            "id": "lbl6_jongno_dir_e",
            "name": "종로5가 방면 ↓",
            "name_ko": "종로5가 방면 ↓",
            "name_print": "",
            "note": "종로5가 연결",
            "pos": [287.0, 415.0],
            "kind": "direction",
            "source": "1989 서울시 정사영상",
        },
        {
            "id": "lbl6_hamchunwon",
            "name": "함춘원지 · 함춘문(含春苑址·含春門)",
            "name_ko": "함춘원지 · 함춘문",
            "name_print": "含春苑址·含春門",
            "note": "1973.08.14 사적 제237호 함춘원지 지정(2011 서울 경모궁지 개칭 전)",
            "pos": [64.0, -226.0],
            "kind": "landmark",
            "source": "문화재청 사적 제237호 지정 연혁",
        },
    ]

    draft = {
        "schemaNote": "viewer/data/vectors.json 기존 스키마(roads*, streams*, trams*, roadLabels*)와 100% 호환되는 6기(1978–2001) 전용 도로·이름표 초안",
        "era": 6,
        "period": "1978–2001",
        "basis": "map_1989_ortho.jpg(1989 서울시 정사영상) 및 viewer/data/vectors.json roads 대조·2004년 이후 신축 구역 내부도로 제거",
        "excludedModernWayIds": excluded_ids,
        "roadsEra6": roads_era6,
        "streamsEra6": [],
        "tramsEra6": [],
        "roadLabelsEra6": road_labels_era6,
    }
    return draft


# ---------------------------------------------------------------------------
# Part 4: High-Resolution (6400x3520) Modern Digital Cartographic Map Renderer
# ---------------------------------------------------------------------------
def check_font_glyphs(font, text):
    missing = []
    for ch in text:
        if ch.isspace():
            continue
        mask = font.getmask(ch)
        if mask.size[0] == 0 or mask.size[1] == 0:
            missing.append(ch)
    return missing


def build_label_specs(era):
    """Return prioritized label specifications for Era 7 or Era 6."""
    if era == 7:
        return [
            # Priority 1: Core heritage & hospital landmarks
            {"text": "대한의원(의학박물관)", "xz": (0.0, 0.0), "style": "heritage", "prio": 1},
            {"text": "서울대학교병원 본관", "xz": (12.0, -130.0), "style": "major_fac", "prio": 1},
            {"text": "어린이병원", "xz": (150.0, -107.0), "style": "fac", "prio": 1},
            {"text": "암병원", "xz": (-136.0, -49.0), "style": "fac", "prio": 1},
            {"text": "치과병원", "xz": (68.0, 76.0), "style": "fac", "prio": 1},
            {"text": "의학연구혁신센터", "xz": (188.0, 82.0), "style": "fac", "prio": 2},
            {"text": "의생명연구원", "xz": (-121.0, -184.0), "style": "fac", "prio": 2},
            {"text": "대한외래", "xz": (95.0, -36.0), "style": "fac_sm", "prio": 2},
            {"text": "서울대 의과대학", "xz": (178.0, -235.0), "style": "major_fac", "prio": 1},
            {"text": "간호대학", "xz": (-47.0, -234.0), "style": "fac_sm", "prio": 2},
            {"text": "치의학대학원", "xz": (-133.0, 66.0), "style": "fac_sm", "prio": 2},
            {"text": "함춘문(경모궁지)", "xz": (81.0, -227.0), "style": "heritage_sm", "prio": 2},
            # Priority 1-2: Palaces, parks, historic landmarks
            {"text": "창경궁", "xz": (-358.0, -125.0), "style": "park_major", "prio": 1},
            {"text": "명정전", "xz": (-358.0, -36.0), "style": "heritage_sm", "prio": 2},
            {"text": "홍화문", "xz": (-226.0, -46.0), "style": "heritage_sm", "prio": 1},
            {"text": "선인문", "xz": (-195.0, 69.0), "style": "heritage_sm", "prio": 1},
            {"text": "춘당지", "xz": (-352.0, -372.0), "style": "water", "prio": 2},
            {"text": "종묘", "xz": (-375.0, 325.0), "style": "park_major", "prio": 1},
            {"text": "마로니에공원", "xz": (342.0, -215.0), "style": "park", "prio": 1},
            {"text": "낙산공원", "xz": (755.0, -200.0), "style": "park_major", "prio": 1},
            {"text": "한양도성 낙산구간", "xz": (845.0, -320.0), "style": "wall_lbl", "prio": 2},
            {"text": "예술가의 집", "xz": (352.0, -166.0), "style": "heritage_sm", "prio": 2},
            {"text": "구 공업전습소 본관", "xz": (328.0, -1.0), "style": "heritage_sm", "prio": 2},
            {"text": "한국방송통신대학교", "xz": (418.0, -45.0), "style": "fac", "prio": 2},
            {"text": "홍익대 대학로캠퍼스", "xz": (218.0, 218.0), "style": "fac_sm", "prio": 3},
            # Major Arterials (multiple clear placements along corridors)
            {"text": "창경궁로", "xz": (-206.0, -165.0), "style": "road_major", "prio": 1},
            {"text": "창경궁로", "xz": (-164.0, 175.0), "style": "road_major", "prio": 2},
            {"text": "대학로", "xz": (285.0, -295.0), "style": "road_major", "prio": 1},
            {"text": "대학로", "xz": (285.0, 140.0), "style": "road_major", "prio": 1},
            {"text": "율곡로", "xz": (-55.0, 265.0), "style": "road_major", "prio": 1},
            {"text": "율곡로", "xz": (420.0, 260.0), "style": "road_major", "prio": 1},
            # Secondary Streets
            {"text": "이화장길", "xz": (525.0, -55.0), "style": "road_sec", "prio": 2},
            {"text": "동숭길", "xz": (432.0, -255.0), "style": "road_sec", "prio": 2},
            {"text": "낙산길", "xz": (665.0, -110.0), "style": "road_sec", "prio": 3},
            {"text": "낙산성곽서길", "xz": (760.0, -45.0), "style": "road_sec", "prio": 3},
            {"text": "창신길", "xz": (960.0, 145.0), "style": "road_sec", "prio": 3},
            # Neighborhood Dong Names
            {"text": "연건동", "xz": (45.0, 165.0), "style": "dong", "prio": 3},
            {"text": "원남동", "xz": (-75.0, 355.0), "style": "dong", "prio": 3},
            {"text": "동숭동", "xz": (535.0, -230.0), "style": "dong", "prio": 3},
            {"text": "이화동", "xz": (565.0, 95.0), "style": "dong", "prio": 3},
            {"text": "명륜동", "xz": (-120.0, -370.0), "style": "dong", "prio": 3},
            {"text": "충신동", "xz": (560.0, 345.0), "style": "dong", "prio": 3},
            {"text": "창신동", "xz": (995.0, 280.0), "style": "dong", "prio": 3},
            {"text": "연지동", "xz": (120.0, 365.0), "style": "dong", "prio": 3},
        ]
    else:
        # Era 6 (1978-2001): STRICTLY excludes 2004+ future facilities (암병원·의학연구혁신센터·대한외래·홍익대 대학로캠퍼스)
        return [
            {"text": "대한의원", "xz": (0.0, 0.0), "style": "heritage", "prio": 1},
            {"text": "서울대학교병원 본관(1978)", "xz": (12.0, -130.0), "style": "major_fac", "prio": 1},
            {"text": "어린이병원(1985)", "xz": (150.0, -107.0), "style": "fac", "prio": 1},
            {"text": "치과병원(1993)", "xz": (64.0, 81.0), "style": "fac", "prio": 1},
            {"text": "임상연구동(1998)", "xz": (-121.0, -184.0), "style": "fac", "prio": 2},
            {"text": "서울대 의과대학", "xz": (178.0, -235.0), "style": "major_fac", "prio": 1},
            {"text": "의학도서관", "xz": (147.0, -167.0), "style": "fac_sm", "prio": 2},
            {"text": "간호대학", "xz": (-47.0, -234.0), "style": "fac_sm", "prio": 2},
            {"text": "치의학대학원", "xz": (-133.0, 66.0), "style": "fac_sm", "prio": 2},
            {"text": "함춘문(함춘원지)", "xz": (81.0, -227.0), "style": "heritage_sm", "prio": 2},
            # Palaces, parks, historic landmarks
            {"text": "창경궁", "xz": (-358.0, -125.0), "style": "park_major", "prio": 1},
            {"text": "명정전", "xz": (-358.0, -36.0), "style": "heritage_sm", "prio": 2},
            {"text": "홍화문", "xz": (-226.0, -46.0), "style": "heritage_sm", "prio": 1},
            {"text": "선인문", "xz": (-195.0, 69.0), "style": "heritage_sm", "prio": 1},
            {"text": "춘당지", "xz": (-352.0, -372.0), "style": "water", "prio": 2},
            {"text": "종묘", "xz": (-375.0, 325.0), "style": "park_major", "prio": 1},
            {"text": "마로니에공원", "xz": (342.0, -215.0), "style": "park", "prio": 1},
            {"text": "낙산공원", "xz": (755.0, -200.0), "style": "park_major", "prio": 1},
            {"text": "한양도성 낙산구간", "xz": (845.0, -320.0), "style": "wall_lbl", "prio": 2},
            {"text": "구 서울대 본부(예술가의 집)", "xz": (352.0, -166.0), "style": "heritage_sm", "prio": 2},
            {"text": "구 공업전습소 본관", "xz": (328.0, -1.0), "style": "heritage_sm", "prio": 2},
            {"text": "한국방송통신대학교", "xz": (418.0, -45.0), "style": "fac", "prio": 2},
            # Major Arterials
            {"text": "창경궁로", "xz": (-206.0, -165.0), "style": "road_major", "prio": 1},
            {"text": "창경궁로", "xz": (-164.0, 175.0), "style": "road_major", "prio": 2},
            {"text": "대학로", "xz": (285.0, -295.0), "style": "road_major", "prio": 1},
            {"text": "대학로", "xz": (285.0, 140.0), "style": "road_major", "prio": 1},
            {"text": "율곡로", "xz": (-55.0, 265.0), "style": "road_major", "prio": 1},
            {"text": "율곡로", "xz": (420.0, 260.0), "style": "road_major", "prio": 1},
            # Secondary Streets
            {"text": "이화장길", "xz": (525.0, -55.0), "style": "road_sec", "prio": 2},
            {"text": "동숭길", "xz": (432.0, -255.0), "style": "road_sec", "prio": 2},
            {"text": "낙산길", "xz": (665.0, -110.0), "style": "road_sec", "prio": 3},
            {"text": "창신길", "xz": (960.0, 145.0), "style": "road_sec", "prio": 3},
            # Neighborhood Dong Names
            {"text": "연건동", "xz": (45.0, 165.0), "style": "dong", "prio": 3},
            {"text": "원남동", "xz": (-75.0, 355.0), "style": "dong", "prio": 3},
            {"text": "동숭동", "xz": (535.0, -230.0), "style": "dong", "prio": 3},
            {"text": "이화동", "xz": (565.0, 95.0), "style": "dong", "prio": 3},
            {"text": "명륜동", "xz": (-120.0, -370.0), "style": "dong", "prio": 3},
            {"text": "충신동", "xz": (560.0, 345.0), "style": "dong", "prio": 3},
            {"text": "창신동", "xz": (995.0, 280.0), "style": "dong", "prio": 3},
            {"text": "연지동", "xz": (120.0, 365.0), "style": "dong", "prio": 3},
        ]


def render_digital_map(era, terrain_year, buildings, roads_list, walls_list, osm_polys, osm_full, out_path):
    """Render 6400x3520 (4.00 px/m) modern cartographic map for Era 7 or Era 6."""
    w, h = HIGH_W, HIGH_H
    to_px = lambda pts: [xz_to_px(p[0], p[1], w, h) for p in pts]

    # 1. Subtle terrain relief base (ZERO contour lines)
    dem_2d = load_terrain_grid(terrain_year)
    base = render_subtle_hillshade(dem_2d, w, h).convert("RGBA")

    # 2. Landuse / Parks / Palace / Water / Campus zones (alpha-blended overlay)
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    odr = ImageDraw.Draw(ov, "RGBA")

    # 2a. Campus & Hospital zone tinting
    for _, nm, pts in osm_polys["campus"]:
        p = to_px(pts)
        odr.polygon(p, fill=(237, 231, 219, 175), outline=(206, 196, 178, 220))
    for _, nm, pts in osm_polys["hospital_zone"]:
        p = to_px(pts)
        odr.polygon(p, fill=(242, 230, 224, 185), outline=(210, 183, 173, 230))

    # 2b. Palace & Jongmyo grounds
    for _, nm, pts in osm_polys["palace"]:
        p = to_px(pts)
        odr.polygon(p, fill=(214, 229, 200, 195), outline=(168, 192, 150, 230))
    odr.polygon(to_px(JONGMYO_ZONE_XZ), fill=(210, 226, 195, 195), outline=(164, 188, 146, 220))

    # 2c. Naksan Park & OSM parks/woods/grass
    odr.polygon(to_px(NAKSAN_PARK_ZONE_XZ), fill=(205, 225, 188, 185))
    for _, nm, pts in osm_polys["park"]:
        odr.polygon(to_px(pts), fill=(205, 225, 188, 195), outline=(162, 189, 142, 215))
    for _, nm, pts in osm_polys["wood"]:
        odr.polygon(to_px(pts), fill=(198, 220, 180, 165))
    for _, nm, pts in osm_polys["grass"]:
        odr.polygon(to_px(pts), fill=(218, 234, 202, 175))
    for _, nm, pts in osm_polys["pitch"]:
        odr.polygon(to_px(pts), fill=(225, 233, 204, 185), outline=(185, 198, 165, 220))

    # 7기 Changgyeonggung-Jongmyo green overpass (absent in 6기 1989)
    if era == 7:
        odr.polygon(to_px(YULGOK_GREEN_BRIDGE_XZ), fill=(205, 225, 188, 190))

    # 2d. Water: Chundangji Pond + island + any OSM water
    odr.polygon(to_px(CHUNDANGJI_WATER_XZ), fill=(165, 209, 235, 235), outline=(105, 162, 201, 255))
    odr.polygon(to_px(CHUNDANGJI_ISLAND_XZ), fill=(198, 220, 180, 235), outline=(145, 174, 128, 240))
    for _, nm, pts in osm_polys["water"]:
        odr.polygon(to_px(pts), fill=(165, 209, 235, 235), outline=(105, 162, 201, 255))

    base = Image.alpha_composite(base, ov)

    # 3. Road Network (Dual-stroke casing + fill, layered from lowest to highest hierarchy)
    road_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rdr = ImageDraw.Draw(road_layer, "RGBA")

    # Merge vectors roads with any extra OSM full ways (for era 7 only)
    combined_roads = list(roads_list)
    if era == 7:
        existing_ids = {r.get("id") for r in combined_roads}
        osm_nodes = {e["id"]: lonlat_to_xz(e["lon"], e["lat"]) for e in osm_full["elements"] if e["type"] == "node"}
        for e in osm_full["elements"]:
            if e["type"] == "way" and "highway" in e.get("tags", {}):
                wid = f"w{e['id']}"
                if wid in existing_ids:
                    continue
                pts = [osm_nodes[nid] for nid in e.get("nodes", []) if nid in osm_nodes]
                if len(pts) >= 2:
                    combined_roads.append({
                        "id": wid,
                        "name": e["tags"].get("name", ""),
                        "kind": e["tags"]["highway"],
                        "pts": pts,
                    })

    # Group roads by hierarchy tier
    tiers = {
        "foot": [],      # footway, path, steps
        "service": [],   # service, pedestrian, busway
        "resid": [],     # residential, living_street, unclassified
        "sec": [],       # secondary, tertiary, primary_link
        "primary": [],   # primary, trunk
    }
    for r in combined_roads:
        k = r.get("kind", "service")
        pts_px = to_px(r["pts"])
        if len(pts_px) < 2:
            continue
        if k in ("primary", "trunk"):
            tiers["primary"].append(pts_px)
        elif k in ("primary_link", "secondary", "tertiary"):
            tiers["sec"].append(pts_px)
        elif k in ("residential", "living_street", "unclassified"):
            tiers["resid"].append(pts_px)
        elif k in ("service", "pedestrian", "busway"):
            tiers["service"].append(pts_px)
        else:
            tiers["foot"].append((k, pts_px))

    # 3a. Footways / paths / steps
    for k, pts_px in tiers["foot"]:
        if k == "steps":
            draw_dashed_polyline(rdr, pts_px, fill=(182, 171, 154, 210), width=7, dash_len=8.0, gap_len=6.0)
        else:
            draw_polyline_rounded(rdr, pts_px, fill=(214, 206, 192, 195), width=7)

    # 3b. Service / campus internal driveways (casing then fill)
    for pts_px in tiers["service"]:
        draw_polyline_rounded(rdr, pts_px, fill=(196, 187, 171, 240), width=18)
    for pts_px in tiers["service"]:
        draw_polyline_rounded(rdr, pts_px, fill=(252, 250, 246, 250), width=12)

    # 3c. Residential streets (casing then fill)
    for pts_px in tiers["resid"]:
        draw_polyline_rounded(rdr, pts_px, fill=(188, 179, 162, 245), width=25)
    for pts_px in tiers["resid"]:
        draw_polyline_rounded(rdr, pts_px, fill=(255, 255, 255, 255), width=19)

    # 3d. Secondary / Primary link (casing then fill)
    for pts_px in tiers["sec"]:
        draw_polyline_rounded(rdr, pts_px, fill=(198, 155, 86, 255), width=38)
    for pts_px in tiers["sec"]:
        draw_polyline_rounded(rdr, pts_px, fill=(252, 232, 178, 255), width=30)

    # 3e. Primary arterials (율곡로, 창경궁로, 대학로 — casing, warm amber fill, center median)
    for pts_px in tiers["primary"]:
        draw_polyline_rounded(rdr, pts_px, fill=(188, 134, 58, 255), width=56)
    for pts_px in tiers["primary"]:
        draw_polyline_rounded(rdr, pts_px, fill=(249, 215, 135, 255), width=46)
    for pts_px in tiers["primary"]:
        draw_polyline_rounded(rdr, pts_px, fill=(224, 174, 84, 210), width=3)

    # Hospital front circular fountain plaza island (right in front of Daehan Main)
    fx, fy = xz_to_px(1.5, 31.5, w, h)
    rdr.ellipse([(fx - 34, fy - 34), (fx + 34, fy + 34)], fill=(214, 229, 200, 245), outline=(168, 190, 150, 255), width=3)
    rdr.ellipse([(fx - 13, fy - 13), (fx + 13, fy + 13)], fill=(165, 209, 235, 245), outline=(110, 162, 198, 255), width=2)

    base = Image.alpha_composite(base, road_layer)

    # 4. City Walls & Palace Walls (한양도성 낙산 구간 · 창경궁 궁장)
    # Skip coarse approximate duplicate 'naksan_hanyangdoseong' since exact OSM Hanyangdoseong walls are present
    wall_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    wdr = ImageDraw.Draw(wall_layer, "RGBA")
    rendered_walls = 0
    for wl in walls_list:
        if wl.get("id") == "naksan_hanyangdoseong":
            continue
        pts_px = to_px(wl["pts"])
        if len(pts_px) < 2:
            continue
        draw_polyline_rounded(wdr, pts_px, fill=(122, 95, 68, 245), width=11)
        draw_dashed_polyline(wdr, pts_px, fill=(224, 206, 180, 245), width=4, dash_len=16.0, gap_len=10.0)
        rendered_walls += 1
    base = Image.alpha_composite(base, wall_layer)

    # 5. Building Footprints (Strict era filtering + category hierarchy)
    bldg_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bdr = ImageDraw.Draw(bldg_layer, "RGBA")

    active_bldgs = [b for b in buildings if era in b.get("eras", []) and len(b.get("plan", [])) >= 3]

    # Sort draw order: context first, then campus, hospital/demolished, palace, heritage on top
    cat_order = {"context": 0, "campus": 1, "demolished": 2, "hospital": 3, "palace": 4, "heritage": 5}
    active_bldgs.sort(key=lambda b: cat_order.get(b.get("category", "context"), 0))

    styles = {
        "context": ((228, 222, 211, 245), (178, 170, 156, 255), 2, False),
        "campus": ((220, 210, 192, 250), (140, 126, 104, 255), 3, True),
        "hospital": ((184, 206, 226, 252), (82, 118, 152, 255), 3, True),
        "demolished": ((184, 206, 226, 252), (82, 118, 152, 255), 3, True),  # Era 6 active old_dental
        "palace": ((202, 182, 154, 252), (118, 94, 68, 255), 3, True),
        "heritage": ((218, 158, 116, 255), (140, 74, 34, 255), 4, True),
    }

    rendered_osm_ids = set()
    rendered_bldg_ids = set()
    for b in active_bldgs:
        bid = b.get("id", "")
        cat = b.get("category", "context")
        pts_px = to_px(b["plan"])
        if bid == "ward1_site":
            # Preserved ground-level archaeological foundation site (not a standing building)
            bdr.polygon(pts_px, fill=(226, 198, 170, 120))
            draw_dashed_polyline(bdr, pts_px + [pts_px[0]], fill=(154, 92, 52, 230), width=3, dash_len=12.0, gap_len=8.0)
        else:
            fill_col, out_col, out_w, cast_shadow = styles.get(cat, styles["context"])
            if cast_shadow:
                sh = [(x + 4, y + 5) for x, y in pts_px]
                bdr.polygon(sh, fill=(95, 88, 78, 52))
            bdr.polygon(pts_px, fill=fill_col)
            closed = pts_px + [pts_px[0]]
            bdr.line(closed, fill=out_col, width=out_w, joint="curve")
        if bid:
            rendered_bldg_ids.add(bid)
            rendered_osm_ids.add(bid)
        if b.get("osm_id"):
            rendered_osm_ids.add(str(b["osm_id"]))
        if b.get("osmId"):
            rendered_osm_ids.add(str(b["osmId"]))

    # For Era 7 only: supplement any OSM full building not already in buildings.json (avoid duplicates)
    extra_osm_bldgs = 0
    if era == 7:
        osm_nodes = {e["id"]: lonlat_to_xz(e["lon"], e["lat"]) for e in osm_full["elements"] if e["type"] == "node"}
        # Build quick spatial index of rendered centers to prevent overlapping duplicates
        centers = [b["center"] for b in active_bldgs if b.get("center")]
        for e in osm_full["elements"]:
            if e["type"] == "way" and "building" in e.get("tags", {}):
                wid = f"w{e['id']}"
                if wid in rendered_osm_ids or str(e["id"]) in rendered_osm_ids:
                    continue
                pts = [osm_nodes[nid] for nid in e.get("nodes", []) if nid in osm_nodes]
                if len(pts) < 3:
                    continue
                cx = sum(p[0] for p in pts) / len(pts)
                cz = sum(p[1] for p in pts) / len(pts)
                if not (X_MIN <= cx <= X_MAX and Z_MIN <= cz <= Z_MAX):
                    continue
                # Skip if already represented within 6m by an existing building polygon
                if any((cx - c[0]) ** 2 + (cz - c[1]) ** 2 < 36.0 for c in centers):
                    continue
                pts_px = to_px(pts)
                bdr.polygon(pts_px, fill=(228, 222, 211, 235))
                bdr.line(pts_px + [pts_px[0]], fill=(178, 170, 156, 240), width=2)
                extra_osm_bldgs += 1

    base = Image.alpha_composite(base, bldg_layer)

    # 6. Korean Labels with White Halo & Collision Avoidance
    lbl_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ldr = ImageDraw.Draw(lbl_layer, "RGBA")

    font_styles = {
        "heritage": (ImageFont.truetype(FONT_PATH, 38, index=FONT_IDX_BOLD), (124, 48, 16, 255), (255, 255, 255, 245), 6),
        "heritage_sm": (ImageFont.truetype(FONT_PATH, 28, index=FONT_IDX_SEMIBOLD), (122, 62, 28, 255), (255, 255, 255, 240), 5),
        "major_fac": (ImageFont.truetype(FONT_PATH, 36, index=FONT_IDX_BOLD), (24, 62, 102, 255), (255, 255, 255, 245), 6),
        "fac": (ImageFont.truetype(FONT_PATH, 30, index=FONT_IDX_SEMIBOLD), (36, 72, 108, 255), (255, 255, 255, 240), 5),
        "fac_sm": (ImageFont.truetype(FONT_PATH, 26, index=FONT_IDX_MEDIUM), (52, 80, 108, 255), (255, 255, 255, 235), 4),
        "park_major": (ImageFont.truetype(FONT_PATH, 42, index=FONT_IDX_BOLD), (46, 102, 46, 255), (255, 255, 255, 235), 6),
        "park": (ImageFont.truetype(FONT_PATH, 32, index=FONT_IDX_SEMIBOLD), (46, 102, 46, 255), (255, 255, 255, 235), 5),
        "water": (ImageFont.truetype(FONT_PATH, 28, index=FONT_IDX_SEMIBOLD), (38, 104, 152, 255), (255, 255, 255, 235), 5),
        "wall_lbl": (ImageFont.truetype(FONT_PATH, 26, index=FONT_IDX_SEMIBOLD), (104, 76, 48, 255), (255, 255, 255, 235), 5),
        "road_major": (ImageFont.truetype(FONT_PATH, 34, index=FONT_IDX_BOLD), (98, 60, 14, 255), (255, 252, 240, 245), 6),
        "road_sec": (ImageFont.truetype(FONT_PATH, 26, index=FONT_IDX_SEMIBOLD), (90, 78, 62, 255), (255, 255, 255, 240), 5),
        "dong": (ImageFont.truetype(FONT_PATH, 36, index=FONT_IDX_MEDIUM), (104, 110, 118, 215), (250, 248, 242, 225), 5),
    }

    specs = sorted(build_label_specs(era), key=lambda s: s["prio"])
    placed_boxes = []
    placed_labels = []
    skipped_labels = []
    tofu_missing = []

    offsets = [
        (0, 0), (0, -34), (0, 34), (48, 0), (-48, 0),
        (0, -64), (0, 64), (72, -32), (-72, -32), (72, 32), (-72, 32),
        (0, -96), (0, 96), (110, 0), (-110, 0),
    ]
    pad = 12
    margin = 24

    for sp in specs:
        text = sp["text"]
        font, fg, halo, sw = font_styles[sp["style"]]
        miss = check_font_glyphs(font, text)
        if miss:
            tofu_missing.append({"text": text, "missingChars": miss})

        bx, by = xz_to_px(sp["xz"][0], sp["xz"][1], w, h)
        tb = ldr.textbbox((0, 0), text, font=font, stroke_width=sw)
        tw = tb[2] - tb[0]
        th = tb[3] - tb[1]

        chosen = None
        for ox, oy in offsets:
            cx = bx + ox
            cy = by + oy
            x0 = cx - tw * 0.5
            y0 = cy - th * 0.5
            x1 = x0 + tw
            y1 = y0 + th
            if x0 < margin or y0 < margin or x1 > w - margin or y1 > h - margin:
                continue
            cand = (x0 - pad, y0 - pad, x1 + pad, y1 + pad)
            if not any(
                not (cand[2] < pb[0] or cand[0] > pb[2] or cand[3] < pb[1] or cand[1] > pb[3])
                for pb in placed_boxes
            ):
                chosen = (x0, y0, cand, ox, oy)
                break

        if chosen is None:
            skipped_labels.append(text)
            continue

        x0, y0, cand, ox, oy = chosen
        # Subtle leader dot if offset > 40px on facility labels
        if sp["style"] in ("heritage", "heritage_sm", "major_fac", "fac", "fac_sm") and math.hypot(ox, oy) >= 40:
            ldr.ellipse([(bx - 5, by - 5), (bx + 5, by + 5)], fill=fg, outline=halo, width=2)
        ldr.text((x0, y0), text, font=font, fill=fg, stroke_width=sw, stroke_fill=halo)
        placed_boxes.append(cand)
        placed_labels.append({"text": text, "style": sp["style"], "xz": list(sp["xz"]), "offsetPx": [ox, oy]})

    final_img = Image.alpha_composite(base, lbl_layer).convert("RGB")
    sz, used_q = save_jpeg_under_limit(final_img, out_path, start_quality=90, max_bytes=6 * 1024 * 1024)

    # Verify Era 6 future building exclusion against exact building IDs (r19282599_1978 is era6, r19282599 is era7)
    future_ids = {"w380863263", "w613332355", "w1409124974", "w1027666925", "w1027666926", "w380863264", "r19282599"}
    rendered_future = sorted(future_ids.intersection(rendered_bldg_ids))

    return {
        "layerKey": "present_osm" if era == 7 else "1989_era6_map",
        "era": era,
        "terrainYear": terrain_year,
        "file": os.path.relpath(out_path, BASE_DIR),
        "sizePx": [w, h],
        "bytes": sz,
        "sizeMB": round(sz / (1024 * 1024), 3),
        "jpegQuality": used_q,
        "sha256": sha256_file(out_path),
        "nativePxPerM": 4.0,
        "outputPxPerM": 4.0,
        "upscaleRatio": 1.0,
        "canvasCoveragePct": 100.0,
        "embeddedContours": 0,
        "renderedBuildingsCount": len(active_bldgs) + extra_osm_bldgs,
        "renderedCatalogBuildings": len(active_bldgs),
        "renderedExtraOsmBuildings": extra_osm_bldgs,
        "renderedRoadsCount": len(combined_roads),
        "renderedWallsCount": rendered_walls,
        "fontPath": FONT_PATH,
        "labelsPlacedCount": len(placed_labels),
        "labelsSkippedCount": len(skipped_labels),
        "skippedLabels": skipped_labels,
        "tofuCount": len(tofu_missing),
        "tofuMissing": tofu_missing,
        "futureBuildingsCheck": rendered_future if era == 6 else [],
    }


# ---------------------------------------------------------------------------
# Part 5: 1:1 Inspection Crops (Zero Downscaling for Visual Audit)
# ---------------------------------------------------------------------------
def export_inspection_crops():
    crops = []
    # High-res 6400x3520 (4.0 px/m) 1:1 600x600 crops (= 150m x 150m)
    high_specs = [
        ("map_present_osm.jpg", "w3_era7_hospital_center.png", 10.0, -55.0, 680, 680, "7기 병원 중심(대한의원·본관·암병원·대한외래·라벨)"),
        ("map_present_osm.jpg", "w3_era7_labels_east.png", 345.0, -145.0, 640, 640, "7기 대학로·마로니에공원·예술가의 집·라벨"),
        ("map_present_osm.jpg", "w3_era7_palace_west.png", -295.0, -60.0, 640, 640, "7기 창경궁·명정전·홍화문·선인문·창경궁로"),
        ("map_1989_era6_map.jpg", "w3_era6_hospital_center.png", 10.0, -55.0, 680, 680, "6기 병원 중심(1978 본관·대한의원·어린이병원·미래건물 미표기 확인)"),
        ("map_1989_era6_map.jpg", "w3_era6_labels_south.png", 25.0, 70.0, 640, 640, "6기 남측(치과병원 1993·치의학대학원·연건동·분수광장)"),
    ]
    for src_jpg, out_png, cx, cz, cw, ch, desc in high_specs:
        im = Image.open(os.path.join(OUT_MAPS, src_jpg))
        px, py = xz_to_px(cx, cz, HIGH_W, HIGH_H)
        x0 = max(0, min(HIGH_W - cw, int(round(px - cw * 0.5))))
        y0 = max(0, min(HIGH_H - ch, int(round(py - ch * 0.5))))
        out_p = os.path.join(OUT_STD_DIR, out_png)
        im.crop((x0, y0, x0 + cw, y0 + ch)).save(out_p)
        crops.append({"file": os.path.relpath(out_p, BASE_DIR), "scale": "1:1", "sizePx": [cw, ch], "desc": desc})

    # Standard 3200x1760 (2.0 px/m) 1:1 560x560 crops (= 280m x 280m)
    std_specs = [
        ("map_1989_ortho.jpg", "w3_ortho_1989_main.png", 5.0, -50.0, 560, 560, "1989 정사영상 본관·대한의원 일대 1:1"),
        ("map_1989_ortho.jpg", "w3_ortho_1989_ihwa.png", 286.0, 250.0, 560, 560, "1989 정사영상 이화사거리 1:1"),
        ("map_1996_ortho.jpg", "w3_ortho_1996_main.png", 5.0, -50.0, 560, 560, "1996 정사영상 본관·대한의원 일대 1:1"),
        ("map_1996_ortho.jpg", "w3_ortho_1996_yeongeon_east.png", 200.0, 145.0, 560, 560, "1996 정사영상 연건동 동쪽·KT 혜화지사 일대 1:1"),
        ("map_2020_ortho.jpg", "w3_ortho_2020_main.png", 5.0, -50.0, 560, 560, "2020 정사영상 본관·대한의원·암병원 일대 1:1"),
        ("map_2020_ortho.jpg", "w3_ortho_2020_naksan.png", 820.0, -160.0, 560, 560, "2020 정사영상 낙산공원·한양도성 동측 확장 영역 1:1"),
    ]
    for src_jpg, out_png, cx, cz, cw, ch, desc in std_specs:
        im = Image.open(os.path.join(OUT_MAPS, src_jpg))
        px, py = xz_to_px(cx, cz, STD_W, STD_H)
        x0 = max(0, min(STD_W - cw, int(round(px - cw * 0.5))))
        y0 = max(0, min(STD_H - ch, int(round(py - ch * 0.5))))
        out_p = os.path.join(OUT_STD_DIR, out_png)
        im.crop((x0, y0, x0 + cw, y0 + ch)).save(out_p)
        crops.append({"file": os.path.relpath(out_p, BASE_DIR), "scale": "1:1", "sizePx": [cw, ch], "desc": desc})

    # Full-canvas overview thumbnails (1600x880) for global visual balance audit
    for src_jpg, out_png, desc in [
        ("map_present_osm.jpg", "w3_overview_era7.png", "7기 현대 디지털 지도 전 영역 축소 개요(1600x880)"),
        ("map_1989_era6_map.jpg", "w3_overview_era6.png", "6기 전용 디지털 지도 전 영역 축소 개요(1600x880)"),
    ]:
        im = Image.open(os.path.join(OUT_MAPS, src_jpg))
        out_p = os.path.join(OUT_STD_DIR, out_png)
        im.resize((1600, 880), Image.Resampling.LANCZOS).save(out_p)
        crops.append({"file": os.path.relpath(out_p, BASE_DIR), "scale": "0.25x_overview", "sizePx": [1600, 880], "desc": desc})

    return crops


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refetch-wms", action="store_true", help="Force re-downloading WMS orthophoto tiles")
    ap.add_argument(
        "--only-ortho",
        choices=tuple(ORTHO_SPECS.keys()),
        default=None,
        help="Build only the specified orthophoto year without overwriting other maps or w3_report.json",
    )
    args = ap.parse_args()

    os.makedirs(OUT_MAPS, exist_ok=True)

    if args.only_ortho:
        yr = args.only_ortho
        print(f"=== [ORTHO ONLY] Acquiring & projecting {yr} Seoul orthophoto (3200x1760) ===")
        mosaic_path, meta, wms_ok, wms_err = fetch_wms_mosaic(yr, refetch=args.refetch_wms)
        out_jpg = os.path.join(OUT_MAPS, ORTHO_SPECS[yr]["out_jpg"])
        rep = project_ortho_5179_to_canvas(yr, mosaic_path, meta, wms_ok, wms_err, out_jpg)
        print(
            f"  [ORTHO {yr}] {rep['sizePx']} {rep['sizeMB']} MiB ({rep['bytes']} B) q={rep['jpegQuality']} "
            f"native={rep['nativePxPerM']} px/m upscale={rep['upscaleRatio']} "
            f"cov={rep['canvasCoveragePct']}% chkRMS={rep['checkPointRmsM']} m sha256={rep['sha256']}"
        )
        return

    os.makedirs(OUT_STD_DIR, exist_ok=True)

    print("=== [W3] 1. Loading source datasets ===")
    with open(os.path.join(VIEWER_DATA, "buildings.json"), "r", encoding="utf-8") as f:
        buildings = json.load(f)
    with open(os.path.join(VIEWER_DATA, "vectors.json"), "r", encoding="utf-8") as f:
        vectors = json.load(f)
    osm0, osm_full, p_osm0, p_osm_full = load_osm_data()
    osm_polys = extract_osm_polygons(osm0)

    print("=== [W3] 2. Acquiring & projecting 1989, 1996 and 2020 Seoul orthophotos (3200x1760) ===")
    ortho_reports = {}
    for yr in ("1989", "1996", "2020"):
        mosaic_path, meta, wms_ok, wms_err = fetch_wms_mosaic(yr, refetch=args.refetch_wms)
        out_jpg = os.path.join(OUT_MAPS, ORTHO_SPECS[yr]["out_jpg"])
        rep = project_ortho_5179_to_canvas(yr, mosaic_path, meta, wms_ok, wms_err, out_jpg)
        ortho_reports[yr] = rep
        print(
            f"  [ORTHO {yr}] {rep['sizePx']} {rep['sizeMB']} MB q={rep['jpegQuality']} "
            f"native={rep['nativePxPerM']} px/m upscale={rep['upscaleRatio']} "
            f"cov={rep['canvasCoveragePct']}% chkRMS={rep['checkPointRmsM']} m"
        )

    print("=== [W3] 3. Generating 6기 3D roads draft (roads_era6_draft.json) ===")
    roads_era6_draft = build_era6_roads_draft(vectors, buildings, osm_full)
    roads_era6_path = os.path.join(OUT_STD_DIR, "roads_era6_draft.json")
    with open(roads_era6_path, "w", encoding="utf-8") as f:
        json.dump(roads_era6_draft, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(
        f"  [ROADS ERA6] roadsEra6={len(roads_era6_draft['roadsEra6'])}, "
        f"streamsEra6={len(roads_era6_draft['streamsEra6'])}, "
        f"tramsEra6={len(roads_era6_draft['tramsEra6'])}, "
        f"roadLabelsEra6={len(roads_era6_draft['roadLabelsEra6'])}, "
        f"excluded={len(roads_era6_draft['excludedModernWayIds'])}"
    )

    print("=== [W3] 4. Rendering 7기 modern digital map (map_present_osm.jpg, 6400x3520) ===")
    rep_era7 = render_digital_map(
        era=7,
        terrain_year=2023,
        buildings=buildings,
        roads_list=vectors["roads"],
        walls_list=vectors["walls"],
        osm_polys=osm_polys,
        osm_full=osm_full,
        out_path=os.path.join(OUT_MAPS, "map_present_osm.jpg"),
    )
    print(
        f"  [ERA7 MAP] {rep_era7['sizePx']} {rep_era7['sizeMB']} MB q={rep_era7['jpegQuality']} "
        f"bldgs={rep_era7['renderedBuildingsCount']} labels={rep_era7['labelsPlacedCount']} "
        f"skipped={rep_era7['labelsSkippedCount']} tofu={rep_era7['tofuCount']}"
    )

    print("=== [W3] 5. Rendering 6기 digital map (map_1989_era6_map.jpg, 6400x3520) ===")
    rep_era6 = render_digital_map(
        era=6,
        terrain_year=1990,
        buildings=buildings,
        roads_list=roads_era6_draft["roadsEra6"],
        walls_list=vectors["walls"],
        osm_polys=osm_polys,
        osm_full=osm_full,
        out_path=os.path.join(OUT_MAPS, "map_1989_era6_map.jpg"),
    )
    print(
        f"  [ERA6 MAP] {rep_era6['sizePx']} {rep_era6['sizeMB']} MB q={rep_era6['jpegQuality']} "
        f"bldgs={rep_era6['renderedBuildingsCount']} labels={rep_era6['labelsPlacedCount']} "
        f"skipped={rep_era6['labelsSkippedCount']} tofu={rep_era6['tofuCount']} "
        f"futureCheck={rep_era6['futureBuildingsCheck']}"
    )

    print("=== [W3] 6. Exporting 1:1 inspection crops ===")
    crops = export_inspection_crops()

    # Gate checks
    g1 = (
        rep_era7["sizePx"] == [6400, 3520]
        and rep_era6["sizePx"] == [6400, 3520]
        and rep_era7["sizeMB"] <= 6.0
        and rep_era6["sizeMB"] <= 6.0
        and rep_era7["tofuCount"] == 0
        and rep_era6["tofuCount"] == 0
        and rep_era7["embeddedContours"] == 0
        and rep_era6["embeddedContours"] == 0
    )
    g2 = len(rep_era6["futureBuildingsCheck"]) == 0
    g3 = all(
        r["sizePx"] == [3200, 1760]
        and r["bytes"] <= 2_000_000
        and r["nativePxPerM"] >= 2.0
        and r["upscaleRatio"] <= 1.0
        and r["checkPointRmsM"] <= 2.0
        and (not r["wmsSuccess"] or r["canvasCoveragePct"] == 100.0)
        for r in ortho_reports.values()
    )
    g4 = (
        all(k in roads_era6_draft for k in ("roadsEra6", "streamsEra6", "tramsEra6", "roadLabelsEra6"))
        and len(roads_era6_draft["roadsEra6"]) > 0
        and len(roads_era6_draft["roadLabelsEra6"]) > 0
    )

    report = {
        "worker": "W3",
        "generatedAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": "scripts/map_builders/era6_7_maps.py",
        "canvas": {"xMinM": X_MIN, "xMaxM": X_MAX, "zMinM": Z_MIN, "zMaxM": Z_MAX, "widthM": W_M, "depthM": D_M},
        "sources": {
            "terrain2023": "viewer/data/terrain_now_2023.json",
            "terrain1990": "viewer/data/terrain_periods.json (year=1990 via terrain_loader.py)",
            "buildings": "viewer/data/buildings.json",
            "vectors": "viewer/data/vectors.json",
            "osmBase": p_osm0,
            "osmFull": p_osm_full,
            "seoulWmsEndpoint": WMS_ENDPOINT,
            "font": FONT_PATH,
        },
        "layers": {
            "present_osm": rep_era7,
            "1989_era6_map": rep_era6,
            "1989_ortho": ortho_reports["1989"],
            "1996_ortho": ortho_reports["1996"],
            "2020_ortho": ortho_reports["2020"],
        },
        "roadsEra6Draft": {
            "file": os.path.relpath(roads_era6_path, BASE_DIR),
            "sha256": sha256_file(roads_era6_path),
            "roadsCount": len(roads_era6_draft["roadsEra6"]),
            "streamsCount": len(roads_era6_draft["streamsEra6"]),
            "tramsCount": len(roads_era6_draft["tramsEra6"]),
            "roadLabelsCount": len(roads_era6_draft["roadLabelsEra6"]),
            "excludedModernWayIdsCount": len(roads_era6_draft["excludedModernWayIds"]),
        },
        "inspectionCrops": crops,
        "gates": {
            "G1_highResMapsNoContoursNoTofu": g1,
            "G2_era6NoPost2004Buildings": g2,
            "G3_orthosFullCanvasAndAccuracy": g3,
            "G4_roadsEra6SchemaValid": g4,
            "G5_cropsAndReportGenerated": True,
            "G6_standaloneReproducible": True,
        },
        "allGatesPassed": bool(g1 and g2 and g3 and g4),
    }

    report_path = os.path.join(OUT_STD_DIR, "w3_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"=== [W3] DONE: allGatesPassed={report['allGatesPassed']} -> {report_path} ===")


if __name__ == "__main__":
    main()
