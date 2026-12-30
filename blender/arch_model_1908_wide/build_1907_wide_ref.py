#!/usr/bin/env python3
"""1907년 실측 최신경성전도(commons_1907_keijo_10k.jpg)를 build_geodata.py 계산기로
광역 건축모형 영역(1960×2220m)에 정합하고, 6개 검수 타일과 등고선 간격 판독 그림을 생성한다."""
import json
import math
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_geodata as bg

OUT = os.path.join(ROOT, "out/arch_model_1908_wide/topo1907")
os.makedirs(OUT, exist_ok=True)

X_MIN, X_MAX = -960.0, 1000.0
Z_MIN, Z_MAX = -1180.0, 1040.0
W_M, D_M = int(X_MAX - X_MIN), int(Z_MAX - Z_MIN)

SRC_1907 = "/Volumes/T31/daehan_uiwon_보관_20261217/Work/projects/youtube/daehan_uiwon/자료정리_20261210/03_지도_항공사진/commons_1907_keijo_10k.jpg"

# 1907 원판(반시계 90도 회전 2667x3750) 전역 기준점 (base_and_early.py 검증점 + 사방 랜드마크)
GCPS_1907 = [
    (-792.0,    72.0, 1310.0, 1842.0, "돈화문"),
    (-695.0,  -115.0, 1358.0, 1796.0, "인정전"),
    (-358.22,  -36.46, 1548.0, 1831.0, "명정전"),
    (-226.25,  -46.29, 1610.0, 1831.0, "홍화문"),
    (-213.10, -335.10, 1625.0, 1697.0, "월근문"),
    (-436.0,   394.0, 1476.0, 2034.0, "종묘 정전"),
    (-275.0,  -815.0, 1617.0, 1425.0, "성균관 대성전"),
    ( 163.0,  -226.8, 1796.0, 1756.0, "영희전 동남문 앞"),
    ( 290.2,  -110.0, 1854.0, 1818.5, "장경교"),
    ( 342.8,   267.0, 1859.0, 2000.5, "신교"),
    ( 433.0, -1056.0, 1993.0, 1370.0, "혜화문"),
    ( 948.0,   813.0, 2144.0, 2300.0, "흥인지문"),
    (-572.0,   868.0, 1385.0, 2248.0, "종로3가"),
    (-118.0,   854.0, 1603.0, 2262.0, "종로4가"),
]


def main():
    im07 = Image.open(SRC_1907).convert("RGB").rotate(90, expand=True)

    # Check global similarity vs QGIS exact TPS using build_geodata.py
    dst_pts = [(x - X_MIN, z - Z_MIN) for x, z, _, _, _ in GCPS_1907]
    src_pts = [(u, v) for _, _, u, v, _ in GCPS_1907]
    fn_sim, *_ = bg._fit_eval_fn(dst_pts, src_pts, mode="similarity")
    # Evaluate similarity residuals
    sim_errs = []
    for (dx, dz), (su, sv), (_, _, _, _, lbl) in zip(dst_pts, src_pts, GCPS_1907):
        pu, pv = fn_sim(dx, dz)
        err_px = math.hypot(pu - su, pv - sv)
        sim_errs.append((lbl, err_px, err_px / 0.48))
    print("1907 global similarity residuals (~0.48 px/m):")
    for lbl, epx, em in sim_errs:
        print(f"  {lbl:16s}: {epx:5.1f}px (~{em:5.1f}m)")

    fn_tps, *_ = bg._fit_eval_fn(dst_pts, src_pts, mode="tps_qgis")
    warped = bg.warp_fn_mesh(im07, fn_tps, out_w=W_M, out_h=D_M, gx=98, gy=111)
    warped.save(os.path.join(OUT, "map1907_wide_1p0.jpg"), quality=93)
    print("Saved map1907_wide_1p0.jpg", warped.size)

    # Verification image with 200m grid + Hanyangdoseong wall + benchmark heights
    vis = warped.copy()
    dr = ImageDraw.Draw(vis)
    for xg in range(-800, 1001, 200):
        px = int(xg - X_MIN)
        dr.line([(px, 0), (px, D_M)], fill=(0, 130, 220), width=1)
        dr.text((px + 4, 6), f"X={xg}", fill=(0, 70, 180))
    for zg in range(-1000, 1001, 200):
        py = int(zg - Z_MIN)
        dr.line([(0, py), (W_M, py)], fill=(0, 130, 220), width=1)
        dr.text((6, py + 4), f"Z={zg}", fill=(0, 70, 180))

    osm = json.load(open(os.path.join(ROOT, "out/arch_model_1908_wide/osm_wide_raw.json")))
    ORIGIN_LON, ORIGIN_LAT = 126.99896374999999, 37.57843846666667
    M_LON = 111320.0 * math.cos(math.radians(ORIGIN_LAT))
    M_LAT = 110940.0
    nodes = {e["id"]: ((e["lon"] - ORIGIN_LON) * M_LON, -(e["lat"] - ORIGIN_LAT) * M_LAT) for e in osm["elements"] if e["type"] == "node"}
    ways = {e["id"]: e for e in osm["elements"] if e["type"] == "way"}
    for wid in (348874724, 348885647, 382251766, 348885648, 607913404, 771695716):
        if wid in ways:
            pts = [(nodes[n][0] - X_MIN, nodes[n][1] - Z_MIN) for n in ways[wid]["nodes"] if n in nodes]
            if len(pts) >= 2:
                dr.line(pts, fill=(0, 180, 0), width=3)

    benchmarks = [
        ("Daehan 38.8", 0, 0), ("YH 47.7", -83, -304), ("HospS 39.5", -38, 113),
        ("Jongmyo 47.1", -418, 301), ("JM_SW 35.1", -596, 406), ("Biwon 90.1", -761, -721),
        ("SKKU 36.5", -266, -682), ("Naksan_N 80.9", 668, -803), ("Naksan_M 101.8", 698, -435),
        ("Naksan_P 125", 830, -180), ("Naksan_S 86.4", 834, 208), ("Dongdaemun 20.4", 913, 768),
        ("Jongno3 24.6", -572, 868), ("Jongno4 23.2", -118, 854), ("Donhwamun 33.6", -790, 92),
    ]
    for lbl, bx, bz in benchmarks:
        px, py = bx - X_MIN, bz - Z_MIN
        dr.ellipse((px - 6, py - 6, px + 6, py + 6), fill=(220, 0, 180), outline=(255, 255, 255), width=2)
        dr.text((px + 8, py - 6), lbl, fill=(190, 0, 150))

    vis.save(os.path.join(OUT, "verify_1907_wide_grid.jpg"), quality=92)
    print("Saved verify_1907_wide_grid.jpg")

    # Also build 6 overlapping gridded tiles of map1907_wide_1p0.jpg (at 1.0 px/m, upscaled 1.4x for crisp labels)
    TILES = {
        "NW": (-960,   60, -1180, -360),
        "NE": ( -40, 1000, -1180, -360),
        "MW": (-960,   60,  -460,  360),
        "ME": ( -40, 1000,  -460,  360),
        "SW": (-960,   60,   260, 1040),
        "SE": ( -40, 1000,   260, 1040),
    }
    try:
        font_sm = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 12)
    except Exception:
        font_sm = ImageFont.load_default()
    scale_t = 1.4
    for tid, (x0, x1, z0, z1) in TILES.items():
        crop = warped.crop((int(x0 - X_MIN), int(z0 - Z_MIN), int(x1 - X_MIN), int(z1 - Z_MIN)))
        cw, ch = int(round(crop.width * scale_t)), int(round(crop.height * scale_t))
        crop = crop.resize((cw, ch), Image.Resampling.BICUBIC)
        tdr = ImageDraw.Draw(crop, "RGBA")
        for xg in range(int(math.ceil(x0 / 50.0) * 50), int(x1) + 1, 50):
            px = int(round((xg - x0) * scale_t))
            bold = (xg % 100 == 0)
            tdr.line([(px, 0), (px, ch)], fill=(0, 110, 220, 125) if bold else (0, 160, 220, 55), width=2 if bold else 1)
            if bold:
                tdr.rectangle([(px + 2, 2), (px + 54, 18)], fill=(255, 255, 255, 210))
                tdr.text((px + 4, 3), f"X={xg}", fill=(0, 60, 180, 255), font=font_sm)
                tdr.rectangle([(px + 2, ch - 19), (px + 54, ch - 3)], fill=(255, 255, 255, 210))
                tdr.text((px + 4, ch - 18), f"X={xg}", fill=(0, 60, 180, 255), font=font_sm)
        for zg in range(int(math.ceil(z0 / 50.0) * 50), int(z1) + 1, 50):
            py = int(round((zg - z0) * scale_t))
            bold = (zg % 100 == 0)
            tdr.line([(0, py), (cw, py)], fill=(0, 110, 220, 125) if bold else (0, 160, 220, 55), width=2 if bold else 1)
            if bold:
                tdr.rectangle([(2, py + 2), (56, py + 18)], fill=(255, 255, 255, 210))
                tdr.text((4, py + 3), f"Z={zg}", fill=(0, 60, 180, 255), font=font_sm)
                tdr.rectangle([(cw - 58, py + 2), (cw - 2, py + 18)], fill=(255, 255, 255, 210))
                tdr.text((cw - 56, py + 3), f"Z={zg}", fill=(0, 60, 180, 255), font=font_sm)
        for xg in range(int(math.ceil(x0 / 200.0) * 200), int(x1), 200):
            for zg in range(int(math.ceil(z0 / 200.0) * 200), int(z1), 200):
                px = int(round((xg - x0) * scale_t))
                py = int(round((zg - z0) * scale_t))
                if 70 < px < cw - 90 and 30 < py < ch - 30:
                    tdr.rectangle([(px + 3, py + 2), (px + 72, py + 16)], fill=(255, 255, 255, 190))
                    tdr.text((px + 5, py + 3), f"{xg},{zg}", fill=(180, 20, 20, 230), font=font_sm)
        crop.save(os.path.join(OUT, f"tile1907_{tid}.jpg"), quality=92)
    print("Saved 6 1907 gridded tiles in", OUT)


if __name__ == "__main__":
    main()
