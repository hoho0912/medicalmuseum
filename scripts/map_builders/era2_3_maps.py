#!/usr/bin/env python3
"""
W2 Map Builder — Era 2 (1913 12-sheet cadastral mosaic + 1916 site plan) & Era 3 (1936 Sheet 5+4 mosaic)
plus auxiliary density/accuracy measurements for 1927_daehakro and 1914_sigagye.

Standalone reproducible entrypoint:
    /usr/bin/python3 -B scripts/map_builders/era2_3_maps.py
"""

import argparse
import glob
import json
import math
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

Image.MAX_IMAGE_PIXELS = None

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_ROOT = os.path.dirname(SCRIPT_DIR)
BASE = os.path.dirname(SCRIPTS_ROOT)
if SCRIPTS_ROOT not in sys.path:
    sys.path.insert(0, SCRIPTS_ROOT)

from build_geodata import (
    ORIGIN_LON,
    ORIGIN_LAT,
    X_MIN,
    X_MAX,
    Z_MIN,
    Z_MAX,
    W_M,
    D_M,
    xz_to_tex,
    find_perspective_coeffs,
    find_similarity_coeffs,
    find_affine_coeffs,
    compute_warp_metrics,
    _fit_eval_fn,
    build_warp,
    warp_tps_mesh,
    get_map_gcp_specs,
    src as geodata_src,
)
from terrain_loader import load_dem

OUT_MAPS = os.path.join(BASE, "viewer", "assets", "maps")
OUT_STD = os.path.join(BASE, "out", "map_std_20261216")
MAIN_REPO = "/Users/hosan_korea/Work/projects/youtube/daehan_uiwon"

TEX_HIGH = (6400, 3520)       # 4.00 px/m (0.25 m/px)
TEX_STD = (3200, 1760)        # 2.00 px/m (0.50 m/px)
CORE_BOUNDS_M = (-240.0, -260.0, 420.0, 260.0)


def find_source(filename):
    """Find source archival map across workspace and main repository."""
    candidates = [
        os.path.join(BASE, "sources", "external_maps", "daegyeongseong_1936_s2_20261216", "files", filename),
        os.path.join(BASE, "sources", "external_maps", "nak_1913_yeonghuijeon", "files", filename),
        os.path.join(BASE, "sources", "external_maps", "files", filename),
        os.path.join(MAIN_REPO, "자료정리_20261210", "02_도면", filename),
        os.path.join(MAIN_REPO, "자료정리_20261210", "03_지도_항공사진", filename),
        os.path.join(MAIN_REPO, "sources", "external_maps", "files", filename),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return geodata_src(filename)


def render_neutral_hillshade(year, out_size=TEX_HIGH):
    """Render neutral period-matched terrain hillshade from terrain_periods.json without baked contours."""
    dem = load_dem(year=year)
    nx, nz = int(dem["nx"]), int(dem["nz"])
    heights = np.asarray(dem["heights"], dtype=np.float32).reshape((nz, nx))

    # Upsample 321x177 (5m) smoothly to 1600x880 (1m) via bicubic PIL before shading
    h_img = Image.fromarray(heights, mode="F")
    hs_w, hs_h = 1600, 880
    ebuf = np.asarray(h_img.resize((hs_w, hs_h), Image.Resampling.BICUBIC), dtype=np.float32)

    sx, sy, sz = -0.5, 0.72, -0.48
    norm_s = math.sqrt(sx * sx + sy * sy + sz * sz)
    sx, sy, sz = sx / norm_s, sy / norm_s, sz / norm_s

    dx = np.zeros_like(ebuf)
    dz = np.zeros_like(ebuf)
    dx[:, 1:-1] = (ebuf[:, 2:] - ebuf[:, :-2]) * 0.5
    dz[1:-1, :] = (ebuf[2:, :] - ebuf[:-2, :]) * 0.5
    dx[:, 0] = ebuf[:, 1] - ebuf[:, 0]
    dx[:, -1] = ebuf[:, -1] - ebuf[:, -2]
    dz[0, :] = ebuf[1, :] - ebuf[0, :]
    dz[-1, :] = ebuf[-1, :] - ebuf[-2, :]

    inv_n = 1.0 / np.sqrt(dx * dx + 1.0 + dz * dz)
    ndotl = np.clip((-dx * sx + sy - dz * sz) * inv_n, 0.0, 1.0)
    t_elev = np.clip((ebuf - 24.0) / 95.0, 0.0, 1.0)
    shade = 0.84 + 0.20 * ndotl

    r = np.clip((236.0 - 20.0 * t_elev) * shade, 0, 255).astype(np.uint8)
    g = np.clip((229.0 - 17.0 * t_elev) * shade, 0, 255).astype(np.uint8)
    b = np.clip((214.0 - 30.0 * t_elev) * shade, 0, 255).astype(np.uint8)
    hs_rgb = Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB")
    if out_size != (hs_w, hs_h):
        hs_rgb = hs_rgb.resize(out_size, Image.Resampling.BICUBIC)
    return hs_rgb


def build_outer_background_1913(mode="neutral_hillshade", out_size=TEX_HIGH):
    """Build outer margin backdrop for 1913_cadastral.

    mode="neutral_hillshade": uses period-matched 1913 terrain_periods.json neutral hillshade (default, 0% 1922 markings).
    mode="1922_faded": legacy blend of base_hillshade.jpg + map_1922_topo.jpg.
    """
    if mode == "1922_topo":
        # 그 시기 지형도: 1922 경성 지형도(1:10,000, 2기 1910-1923) 그대로 (2026-12-17 사용자 말씀)
        im22 = Image.open(os.path.join(OUT_MAPS, "map_1922_topo.jpg")).convert("RGBA")
        return im22.resize(out_size, Image.Resampling.BICUBIC) if im22.size != out_size else im22
    if mode == "neutral_hillshade":
        return render_neutral_hillshade(year=1913, out_size=out_size).convert("RGBA")
    base_p = Image.open(os.path.join(OUT_MAPS, "base_hillshade.jpg")).convert("RGB")
    comp_22 = Image.open(os.path.join(OUT_MAPS, "map_1922_topo.jpg")).convert("RGB")
    faded = Image.blend(base_p, comp_22, 0.45).convert("RGBA")
    if faded.size != out_size:
        faded = faded.resize(out_size, Image.Resampling.BICUBIC)
    return faded


def classify_tier(native_ppm):
    if native_ppm >= 4.0:
        return "T1"
    if native_ppm >= 2.0:
        return "T2"
    if native_ppm >= 1.0:
        return "T3"
    return "BELOW_MIN"


def save_jpeg_under_limit(img, out_path, max_bytes, preferred_qualities=(92, 91, 90)):
    for q in preferred_qualities:
        img.save(out_path, quality=q, optimize=True)
        sz = os.path.getsize(out_path)
        if sz <= max_bytes:
            return q, sz
    return preferred_qualities[-1], os.path.getsize(out_path)


# =============================================================================
# 1. 1913 Cadastral 12-Sheet Expansion Mosaic (Bessel-1841 conformal similarity)
# =============================================================================

MOSAIC_1913_PPM = 8.0
E_MIN_1913, E_MAX_1913 = 199500.0, 200250.0
N_MIN_1913, N_MAX_1913 = 452600.0, 453400.0

# 10 base Yeongeon-dong sheets (7 original + 3 north N453200..453400 verified via 1:1 corner crops)
YEONGEON_1913_SHEETS = [
    # North row (N 453200..453400)
    ("nak_1913_cad_yeongeon_13.jpg", 199500, 199750, 453200, 453400, (473, 494), (4545, 471), (492, 3777), (4563, 3755)),
    ("nak_1913_cad_yeongeon_08.jpg", 199750, 200000, 453200, 453400, (460, 486), (4540, 460), (475, 3771), (4556, 3749)),
    ("nak_1913_cad_yeongeon_02.jpg", 200000, 200250, 453200, 453400, (438, 450), (4279, 447), (443, 3547), (4284, 3549)),
    # Original 7 sheets (N 452600..453200)
    ("nak_1913_cad_yeongeon_14.jpg", 199500, 199750, 453000, 453200, (451, 361), (4524, 352), (460, 3643), (4533, 3633)),
    ("nak_1913_cad_yeongeon_15.jpg", 199500, 199750, 452800, 453000, (451, 460), (4530, 449), (462, 3741), (4542, 3730)),
    ("nak_1913_cad_yeongeon_09.jpg", 199750, 200000, 453000, 453200, (490, 471), (4566, 469), (486, 3754), (4560, 3752)),
    ("nak_1913_cad_yeongeon_10.jpg", 199750, 200000, 452800, 453000, (490, 461), (4567, 468), (484, 3746), (4562, 3753)),
    ("nak_1913_cad_yeongeon_11.jpg", 199750, 200000, 452600, 452800, (476, 485), (4552, 497), (460, 3769), (4542, 3777)),
    ("nak_1913_cad_yeongeon_03.jpg", 200000, 200250, 453000, 453200, (428, 445), (4263, 445), (428, 3535), (4263, 3535)),
    ("nak_1913_cad_yeongeon_04.jpg", 200000, 200250, 452800, 453000, (462, 431), (4312, 453), (448, 3533), (4295, 3550)),
]

# Complementary east-half Dongsung-dong sheets sharing exact Bessel cells (E 200000..200250) with yeongeon_03 & 04.
# Split along Daehakcheon (川) dashed Dong boundary so west=Yeongeon-dong, east=Dongsung-dong with zero overlap text.
DONGSUNG_1913_COMPLEMENTS = {
    (200000, 200250, 453000, 453200): {
        "file": "nak_1913_cad_dongsung_12.jpg",
        "corners": ((556, 472), (4553, 498), (542, 3693), (4537, 3714)),
        "seam_polyline_8ppm": [(962, 0), (985, 300), (1008, 600), (1025, 900), (1036, 1200), (1048, 1450), (1006, 1600)],
        "note": "동숭동 12호(E200000..200250, N453000..453200) — 연건동 03호와 동일 베셀 도곽, 대학천 동측 공백 필지 결합",
    },
    (200000, 200250, 452800, 453000): {
        "file": "nak_1913_cad_dongsung_13.jpg",
        "corners": ((562, 456), (4552, 507), (536, 3692), (4527, 3726)),
        "seam_polyline_8ppm": [(996, 0), (954, 220), (1004, 510), (1058, 850), (1048, 1200), (1035, 1600)],
        # South of Dongsung-dong boundary road (이화장길 방면) is empty grid paper outside Dongsung-dong
        "south_empty_mask_8ppm": [(1455, 1600), (1640, 1572), (1760, 1546), (2000, 1546), (2000, 1600)],
        "note": "동숭동 13호(E200000..200250, N452800..453000) — 연건동 04호와 동일 베셀 도곽, 대학천 동측 공백 필지 결합(남단 동숭동 경계 이남 빈 모눈종이 여백 마스킹)",
    },
}


def _attenuate_fine_grid(patch_l):
    """Attenuate dark 1px printed millimeter grid lines (and their 1px '+' crossings) on Dongsung-dong scans while keeping parcel borders & kanji crisp."""
    a = np.asarray(patch_l, dtype=np.float32)
    b2 = np.asarray(patch_l.filter(ImageFilter.BoxBlur(2)), dtype=np.float32)
    m3 = np.asarray(patch_l.filter(ImageFilter.MaxFilter(3)), dtype=np.float32)
    w_b = np.clip((b2 - 125.0) / 30.0, 0.0, 1.0)
    w_m = np.clip((m3 - 195.0) / 25.0, 0.0, 1.0)
    w = w_b * w_m
    lifted = np.clip(236.0 + (a / 255.0) * 19.0, 236.0, 255.0)
    out = a * (1.0 - w) + lifted * w
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="L")


def _box1d_mean(arr, k, axis):
    r = k // 2
    if axis == 1:
        p = np.pad(arr, ((0, 0), (r, r)), mode="edge")
        cs = np.cumsum(np.pad(p, ((0, 0), (1, 0))), axis=1)
        return (cs[:, k:] - cs[:, :-k]) / float(k)
    p = np.pad(arr, ((r, r), (0, 0)), mode="edge")
    cs = np.cumsum(np.pad(p, ((1, 0), (0, 0))), axis=0)
    return (cs[k:, :] - cs[:-k, :]) / float(k)


def _max3_1d(arr, axis):
    if axis == 0:
        p = np.pad(arr, ((1, 1), (0, 0)), mode="edge")
        return np.maximum(np.maximum(p[:-2, :], p[1:-1, :]), p[2:, :])
    p = np.pad(arr, ((0, 0), (1, 1)), mode="edge")
    return np.maximum(np.maximum(p[:, :-2], p[:, 1:-1]), p[:, 2:])


def _attenuate_directional_fine_grid(patch_l):
    """Attenuate dark printed H/V millimeter grid on Yeongeon 09 while preserving thin kanji strokes & 3px parcel borders."""
    a = np.asarray(patch_l, dtype=np.float32)
    h, w = a.shape
    ap = np.pad(a, 3, mode="edge")
    above2 = np.maximum(ap[0:h, 3:w + 3], ap[1:h + 1, 3:w + 3])
    below2 = np.maximum(ap[5:h + 5, 3:w + 3], ap[6:h + 6, 3:w + 3])
    flank_v = np.minimum(above2, below2)

    left2 = np.maximum(ap[3:h + 3, 0:w], ap[3:h + 3, 1:w + 1])
    right2 = np.maximum(ap[3:h + 3, 5:w + 5], ap[3:h + 3, 6:w + 6])
    flank_h = np.minimum(left2, right2)

    # Protect 3px-thick hand-drawn parcel borders perpendicular to the line direction
    v_thick = (a < 120.0) & (ap[2:h + 2, 3:w + 3] < 150.0) & (ap[4:h + 4, 3:w + 3] < 150.0)
    h_thick = (a < 120.0) & (ap[3:h + 3, 2:w + 2] < 150.0) & (ap[3:h + 3, 4:w + 4] < 150.0)
    v_thick_prot = _max3_1d(v_thick.astype(np.float32), axis=0) > 0.5
    h_thick_prot = _max3_1d(h_thick.astype(np.float32), axis=1) > 0.5

    cand_h = ((a < 238.0) & (flank_v > 210.0) & (~v_thick_prot)).astype(np.float32)
    cand_v = ((a < 238.0) & (flank_h > 210.0) & (~h_thick_prot)).astype(np.float32)
    h_run = _box1d_mean(_max3_1d(cand_h, axis=0), 121, axis=1)
    v_run = _box1d_mean(_max3_1d(cand_v, axis=1), 121, axis=0)

    is_h_grid = (h_run > 0.18) & (flank_v > 195.0) & (~v_thick_prot)
    is_v_grid = (v_run > 0.18) & (flank_h > 195.0) & (~h_thick_prot)
    diag_min = np.minimum(
        np.minimum(ap[1:h + 1, 1:w + 1], ap[1:h + 1, 5:w + 5]),
        np.minimum(ap[5:h + 5, 1:w + 1], ap[5:h + 5, 5:w + 5]),
    )
    is_cross = (h_run > 0.18) & (v_run > 0.18) & (diag_min > 175.0) & (~(v_thick_prot & h_thick_prot))

    b7 = np.asarray(patch_l.filter(ImageFilter.BoxBlur(3)), dtype=np.float32)
    grid_mask = (is_h_grid | is_v_grid | is_cross) & (b7 > 165.0)
    lifted = np.clip(240.0 + (a / 255.0) * 15.0, 240.0, 255.0)
    out = np.where(grid_mask, lifted, a)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="L")


def _ink_to_hanji_rgba(patch_l):
    """High-contrast ink preservation (MinFilter(3)) + warm opaque hanji paper background."""
    patch_min = patch_l.filter(ImageFilter.MinFilter(3))
    v_raw = np.asarray(patch_l, dtype=np.float32)
    v_min = np.asarray(patch_min, dtype=np.float32)
    v = np.where(v_raw < 236.0, 0.72 * v_raw + 0.28 * v_min, v_raw)

    ph, pw = v.shape
    rgba = np.empty((ph, pw, 4), dtype=np.uint8)
    ink_mask = v < 205.0
    t_ink = np.clip(v / 205.0, 0.0, 1.0)
    c_ink = np.clip(16.0 + (t_ink ** 1.55) * 142.0, 16.0, 158.0)

    t_pap = np.clip((v - 205.0) / 30.0, 0.0, 1.0)
    r_pap = 166.0 + (244.0 - 166.0) * t_pap
    g_pap = 161.0 + (237.0 - 161.0) * t_pap
    b_pap = 152.0 + (219.0 - 152.0) * t_pap
    a_pap = 255.0 + (236.0 - 255.0) * t_pap

    rgba[..., 0] = np.where(ink_mask, np.clip(c_ink + 8.0, 0, 255), r_pap).astype(np.uint8)
    rgba[..., 1] = np.where(ink_mask, np.clip(c_ink + 3.0, 0, 255), g_pap).astype(np.uint8)
    rgba[..., 2] = np.where(ink_mask, np.clip(c_ink - 4.0, 0, 255), b_pap).astype(np.uint8)
    rgba[..., 3] = np.where(ink_mask, 255, a_pap).astype(np.uint8)
    return rgba


def _warp_cadastral_sheet_gray(fn, corners, pw, ph):
    im = Image.open(find_source(fn)).convert("L")
    local_dst = [(0.0, 0.0), (float(pw), 0.0), (0.0, float(ph)), (float(pw), float(ph))]
    coeffs = find_perspective_coeffs(local_dst, list(corners))
    return im.transform((pw, ph), Image.Transform.PERSPECTIVE, coeffs, resample=Image.Resampling.BICUBIC)


def build_1913_cadastral(outer_bg_mode="1922_topo"):
    ppm = MOSAIC_1913_PPM
    mw = int(round((E_MAX_1913 - E_MIN_1913) * ppm))
    mh = int(round((N_MAX_1913 - N_MIN_1913) * ppm))
    mosaic = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
    cov_mask = Image.new("L", (mw, mh), 0)

    sheet_records = []
    for fn, E0, E1, N0, N1, tl, tr, bl, br in YEONGEON_1913_SHEETS:
        x0 = int(round((E0 - E_MIN_1913) * ppm))
        y0 = int(round((N_MAX_1913 - N1) * ppm))
        x1 = int(round((E1 - E_MIN_1913) * ppm))
        y1 = int(round((N_MAX_1913 - N0) * ppm))
        pw, ph = x1 - x0, y1 - y0
        patch_l = _warp_cadastral_sheet_gray(fn, (tl, tr, bl, br), pw, ph)
        if fn == "nak_1913_cad_yeongeon_09.jpg":
            patch_l = _attenuate_directional_fine_grid(patch_l)
        dx_raw = ((tr[0] - tl[0]) + (br[0] - bl[0])) * 0.5
        sheet_records.append({
            "file": fn,
            "besselBounds": [E0, E1, N0, N1],
            "cornersPx": [list(tl), list(tr), list(bl), list(br)],
            "rawScanPxPerM": round(dx_raw / 250.0, 2),
        })

        key = (E0, E1, N0, N1)
        south_empty_poly = None
        if key in DONGSUNG_1913_COMPLEMENTS:
            ds = DONGSUNG_1913_COMPLEMENTS[key]
            ds_l = _attenuate_fine_grid(_warp_cadastral_sheet_gray(ds["file"], ds["corners"], pw, ph))
            scale_s = ppm / 8.0
            seam_pts = [(p[0] * scale_s, p[1] * scale_s) for p in ds["seam_polyline_8ppm"]]
            m = Image.new("L", (pw, ph), 0)
            ImageDraw.Draw(m).polygon(seam_pts + [(pw, ph), (pw, 0)], fill=255)
            patch_l = Image.fromarray(np.where(np.asarray(m) > 127, np.asarray(ds_l), np.asarray(patch_l)))
            if "south_empty_mask_8ppm" in ds:
                south_empty_poly = [(x0 + p[0] * scale_s, y0 + p[1] * scale_s) for p in ds["south_empty_mask_8ppm"]]
            ds_tl, ds_tr, ds_bl, ds_br = ds["corners"]
            ds_dx = ((ds_tr[0] - ds_tl[0]) + (ds_br[0] - ds_bl[0])) * 0.5
            sheet_records.append({
                "file": ds["file"],
                "besselBounds": [E0, E1, N0, N1],
                "cornersPx": [list(c) for c in ds["corners"]],
                "rawScanPxPerM": round(ds_dx / 250.0, 2),
                "mergeMode": "east_of_daehakcheon_complement",
                "note": ds["note"],
            })

        rgba = _ink_to_hanji_rgba(patch_l)
        mosaic.paste(Image.fromarray(rgba, mode="RGBA"), (x0, y0))
        cov_mask.paste(255, (x0, y0, x1, y1))
        if south_empty_poly:
            ImageDraw.Draw(cov_mask).polygon(south_empty_poly, fill=0)

    for poly in OUTSIDE_POLYS_1913_WORLD:
        ImageDraw.Draw(cov_mask).polygon([((x + 341.5) * ppm, (z + 488.09) * ppm) for x, z in poly], fill=0)
    for poly in KEEP_BOXES_1913_WORLD:
        ImageDraw.Draw(cov_mask).polygon([((x + 341.5) * ppm, (z + 488.09) * ppm) for x, z in poly], fill=255)

    # Trim 6px outer black neatline frame bar & smoothly feather exterior perimeter into neutral hillshade
    # (interior sheet seams remain solid 255)
    cov_eroded = cov_mask.filter(ImageFilter.MinFilter(13))
    outer_feather = cov_eroded.filter(ImageFilter.GaussianBlur(8))
    m_arr = np.asarray(mosaic).copy()
    f_arr = np.asarray(outer_feather, dtype=np.float32) / 255.0
    m_arr[..., 3] = np.clip(m_arr[..., 3].astype(np.float32) * f_arr, 0, 255).astype(np.uint8)
    mosaic = Image.fromarray(m_arr, mode="RGBA")

    dv = 200.0 * ppm  # North extension (+200m from N453200 to N453400)
    gcps_13 = [
        (-341.50, -488.09,    0.0,          0.0, "13호 북서 도곽점(E199500·N453400)"),
        ( 407.61, -488.12, 6000.0,          0.0, "02호 북동 도곽점(E200250·N453400)"),
        (-341.49, -288.18,    0.0,     0.0 + dv, "14호 북서 도곽점(E199500·N453200)"),
        ( 407.60, -288.21, 6000.0,     0.0 + dv, "03호 북동 도곽점(E200250·N453200)"),
        (-341.45,  111.64,    0.0,  3200.0 + dv, "15호 남서 도곽점(E199500·N452800)"),
        ( 407.60,  111.61, 6000.0,  3200.0 + dv, "04호 남동 도곽점(E200250·N452800)"),
        ( -91.78,  -88.29, 2000.0,  1600.0 + dv, "09·10·14·15호 중앙 교차 도곽점(E199750·N453000)"),
        ( 157.92,  311.52, 4000.0,  4800.0 + dv, "11호 남동 도곽점(E200000·N452600)"),
    ]
    chk_13 = [
        (-220.04,  -46.20,  964.0,  1936.0 + dv, "홍화문 동면 궁장"),
        (-194.99,   69.39, 1166.0,  2862.0 + dv, "선인문 중심 궁장"),
        ( 180.13,  -88.29, 4188.0,  1608.0 + dv, "대학로5길×대학로7길 골목 분기"),
        ( 252.94,  -31.91, 4740.0,  2058.0 + dv, "대학로5가길 동단 골목 접속부"),
    ]

    metrics = compute_warp_metrics("1913_cadastral", gcps_13, mode="similarity", tps_reg=0.0, check_pts=chk_13)

    out_w, out_h = TEX_HIGH
    dst_pts = [xz_to_tex(x, z, w=out_w, h=out_h) for x, z, _, _, _ in gcps_13]
    src_pts = [(u, v) for _, _, u, v, _ in gcps_13]
    c6 = find_similarity_coeffs(dst_pts, src_pts)

    warped = mosaic.transform((out_w, out_h), Image.Transform.AFFINE, c6, resample=Image.Resampling.BICUBIC)
    cov_w = cov_eroded.transform((out_w, out_h), Image.Transform.AFFINE, c6, resample=Image.Resampling.NEAREST)
    cov_arr = np.asarray(cov_w) > 127

    cx0, cy0 = [int(round(v)) for v in xz_to_tex(CORE_BOUNDS_M[0], CORE_BOUNDS_M[1], w=out_w, h=out_h)]
    cx1, cy1 = [int(round(v)) for v in xz_to_tex(CORE_BOUNDS_M[2], CORE_BOUNDS_M[3], w=out_w, h=out_h)]
    canvas_cov = round(float(cov_arr.mean() * 100.0), 2)
    core_cov = round(float(cov_arr[cy0:cy1, cx0:cx1].mean() * 100.0), 2)

    outer_bg = build_outer_background_1913(mode=outer_bg_mode, out_size=TEX_HIGH)
    comp = Image.alpha_composite(outer_bg, warped).convert("RGB")
    out_path = os.path.join(OUT_MAPS, "map_1913_cadastral.jpg")
    used_q, file_bytes = save_jpeg_under_limit(comp, out_path, max_bytes=6_000_000, preferred_qualities=(92, 91, 90))

    # Save 1:1 verification crops from final 6400x3520 output
    crops_saved = []
    crop_specs = [
        ("w2_1913_north_seam_1to1.png", 75.0, -288.0, "영희전 북측 08호↔09호 이음매(N453200)"),
        ("w2_1913_east_seam_1to1.png", 280.0, -180.0, "동측 대학천 03호+동숭12호 이음매"),
        ("w2_1913_ne_seam_1to1.png", 280.0, -288.0, "동북측 02호↔03호+동숭12호 3도엽 교차점"),
        ("w2_1913_se_boundary_1to1.png", 350.0, 100.0, "동남측 동숭13호 남단 경계·빈 모눈종이 마스킹↔1913 중립 음영 접합부"),
    ]
    for cname, tx_m, tz_m, desc in crop_specs:
        px, py = [int(round(v)) for v in xz_to_tex(tx_m, tz_m, w=out_w, h=out_h)]
        x0 = max(0, min(out_w - 600, px - 300))
        y0 = max(0, min(out_h - 600, py - 300))
        cpath = os.path.join(OUT_STD, cname)
        comp.crop((x0, y0, x0 + 600, y0 + 600)).save(cpath)
        crops_saved.append({"file": f"out/map_std_20261216/{cname}", "centerXZ": [tx_m, tz_m], "description": desc})

    # Native scan density at Daehan Uiwon (0,0) on yeongeon_09/10: ~16.30 px/m (4076px / 250m)
    native_ppm = 16.30
    out_ppm = out_w / W_M
    report = {
        "layerKey": "1913_cadastral",
        "outputFile": "viewer/assets/maps/map_1913_cadastral.jpg",
        "outputSize": [out_w, out_h],
        "jpegQuality": used_q,
        "fileBytes": file_bytes,
        "sheetCount": len(sheet_records),
        "sheets": sheet_records,
        "outerBgMode": outer_bg_mode,
        "outerBgYear": 1913 if outer_bg_mode == "neutral_hillshade" else 1922,
        "legacy1922MarkingsPct": 0.0 if outer_bg_mode == "neutral_hillshade" else 45.0,
        "dongsung13SouthMaskNote": "동숭동 12·13호 1px 모눈종이 격자 감쇠(필지선·한자 보존) 및 동숭동 13호 남단 동숭동 경계 도로(이화장길 방면) 이남 빈 격자 여백 제거 + 외곽 도곽선 6px 절단 및 부드러운 페더링 적용",
        "nativePxPerM": native_ppm,
        "intermediateMosaicPxPerM": ppm,
        "outputPxPerM": round(out_ppm, 2),
        "upscaleRatio": round(out_ppm / native_ppm, 3),
        "resolutionTier": classify_tier(native_ppm),
        "canvasCoveragePct": canvas_cov,
        "coreCoveragePct": core_cov,
        "previousCanvasCoverageNote": "기존 7도엽(E199500..200250, N452600..453200) 실면적 24.86%(외접영역 31.96%) -> 북측 3도엽(02·08·13) 결합으로 실면적 32.89%(+8.03%p, +32.3% 증가), 동숭동 12·13호 결합으로 03·04호 동측 대학천 이남·이동 공백 약 50,000m² 필지 복원",
        "mode": "similarity",
        "gcps": [{"x": g[0], "z": g[1], "u": g[2], "v": g[3], "label": g[4]} for g in gcps_13],
        "check_pts": [{"x": g[0], "z": g[1], "u": g[2], "v": g[3], "label": g[4]} for g in chk_13],
        "gcpResidualRmsM": metrics["gcpResidualRmsM"],
        "gcpResidualMaxM": metrics["gcpResidualMaxM"],
        "checkPointRmsM": metrics["checkPointRmsM"],
        "checkPoints": metrics["checkPoints"],
        "interiorLooRmsM": metrics["interiorLooRmsM"],
        "interiorLooMaxM": metrics["interiorLooMaxM"],
        "interiorLooPoints": metrics["interiorLooPoints"],
        "verificationCrops": crops_saved,
    }
    print(
        f"[1913_cadastral] {out_w}x{out_h} q={used_q} {file_bytes/1e6:.2f}MB | "
        f"12 sheets | bg={outer_bg_mode} | cov={canvas_cov}% (core {core_cov}%) | "
        f"chkRMS={metrics['checkPointRmsM']}m | intLOO={metrics['interiorLooRmsM']}m"
    )
    return report


# =============================================================================
# 1B. 1916 Government Hospital Site Plan (3200x1760, TPS + 1916 Neutral Hillshade)
# =============================================================================

VALID_SRC_RECT_1916 = (106, 108, 916, 1378)
FEATHER_PX_1916 = 14
# 1916 부지도에서 남길 곳(원본을 -90도 돌린 1034x1500 화소): 그려진 부지 둘레.
# 도곽 안의 빈 종이·방위표·제목(總督府醫院敷地平面圖)·축척 글은 남기지 않는다(2026-12-17 사용자 지시, 세션 622797c9가 원본 눈금 그림에서 읽음).
KEEP_POLY_SRC_1916 = [
    (320, 100), (375, 100), (375, 290), (610, 292), (640, 340), (720, 345), (735, 395),
    (860, 470), (870, 700), (880, 860), (875, 1185), (790, 1188), (770, 1280),
    (165, 1280), (134, 940), (123, 688), (123, 575), (125, 300), (138, 245), (240, 165), (320, 120),
]
# 1913 지적원도에서 지도 밖으로 보는 곳(월드 X,Z m): 창경궁 동쪽 궁장 서쪽의 그린 것이 없는 도엽 칸.
# 궁장 선과 그 동쪽 땅 이름 글자는 남긴다(2026-12-17 사용자 지시, 세션 622797c9가 지도 그림에 월드 눈금을 겹쳐 읽음).
OUTSIDE_POLYS_1913_WORLD = [
    [(-360, -500), (-125, -500), (-118, -445), (-153, -390), (-183, -360),
     (-209, -334), (-223, -320), (-240, -300), (-268, -280), (-268, 130), (-360, 130)],
    # 동숭동 경계선 동쪽, 그린 것이 없는 북쪽 칸(東崇洞 글자는 경계선 쪽에 있어 남는다)
    [(284, -500), (430, -500), (430, -293), (284, -293)],
    # 동숭동 경계선 동쪽, 보충 도엽의 필지 선 아래 남쪽 칸
    [(293, -88), (430, -88), (430, 120), (293, 120)],
]
# 지도 밖으로 잘라도 남길 글자 칸(월드 X,Z m). 남쪽 칸의 東崇洞 글자 줄은 남기면 흰 띠가 1922년 지형도를 가려 남기지 않았다.
KEEP_BOXES_1913_WORLD = []


def build_1916_site():
    src_file = "nak_1916_gov_hosp_site_54_3.jpg"
    src_path = find_source(src_file)
    im_base = Image.open(src_path).rotate(-90, expand=True).convert("RGBA")
    rw, rh = im_base.size

    sp16 = get_map_gcp_specs()["1916_site"]
    gcps_16 = sp16["gcps"]
    chk_16 = sp16.get("check_pts")
    mode_16 = sp16["mode"]
    tps_reg_16 = sp16["tps_reg"]

    # Worker G v2 3-piece 4-DOF similarity:
    # Piece 1: Hospital + Yeonghuijeon (sp16["gcps"], 10 GCPs)
    # Piece 2: Changgyeonggung NE wall (wolgeunmun ~ honghwamun_ne, 6 GCPs)
    # Piece 3: Changgyeonggung Honghwamun ~ SE wall (5 GCPs)
    piece1_poly = [
        (375, 100), (375, 290), (610, 292), (640, 340), (720, 345), (735, 395),
        (860, 470), (870, 700), (880, 860), (875, 1185), (790, 1188), (770, 1280),
        (189, 1280), (174, 1050), (166, 926), (159, 795), (153, 687), (153, 636),
        (155, 605), (158, 577), (163, 503), (175, 280), (222, 251), (349, 153), (369, 100),
    ]
    wall_north_poly = [
        (320, 100), (375, 100), (355, 153), (228, 251), (181, 280), (169, 503),
        (164, 577), (161, 605), (123, 605), (123, 575), (125, 300), (138, 245),
        (240, 165), (320, 120),
    ]
    wall_north_gcps = [
        (-221.44, -326.76, 208.5, 245.2, "창경궁 북동 사선 궁장 상부"),
        (-241.52, -312.49, 177.2, 263.4, "창경궁 북동 사선 궁장 중부"),
        (-250.98, -305.41, 162.5, 272.0, "창경궁 북동 꺾임각"),
        (-243.43, -255.25, 160.5, 342.5, "창경궁 동측 궁장 상부"),
        (-231.08, -173.27, 154.5, 457.5, "창경궁 동측 궁장 중부"),
        (-226.80,  -68.84, 137.0, 603.0, "홍화문 북측 행각 중심"),
    ]
    wall_south_poly = [
        (123, 605), (161, 605), (159, 636), (159, 687), (165, 795), (172, 926),
        (180, 1050), (195, 1280), (165, 1280), (134, 940), (123, 688),
    ]
    wall_south_gcps = [
        (-222.82,  -24.03, 134.5, 669.5, "홍화문 남측 행각 중심"),
        (-220.62,  -10.70, 134.0, 688.5, "홍화문 남쪽 궁장 내각"),
        (-211.49,  -11.83, 145.0, 689.0, "홍화문 남쪽 궁장 외각"),
        (-192.11,   72.38, 152.5, 807.5, "창경궁 동측 남부 궁장 중부"),
        (-172.73,  156.58, 160.5, 925.5, "창경궁 동남각"),
    ]

    out_w, out_h = TEX_STD
    dst_pts = [xz_to_tex(x, z, w=out_w, h=out_h) for x, z, _, _, _ in gcps_16]
    src_pts = [(u, v) for _, _, u, v, _ in gcps_16]
    eval_fn, _, tps_model, pil_mode, pil_data = _fit_eval_fn(dst_pts, src_pts, mode=mode_16, tps_reg=tps_reg_16)

    wn_c6 = find_similarity_coeffs(
        [xz_to_tex(x, z, w=out_w, h=out_h) for x, z, _, _, _ in wall_north_gcps],
        [(u, v) for _, _, u, v, _ in wall_north_gcps],
    )
    ws_c6 = find_similarity_coeffs(
        [xz_to_tex(x, z, w=out_w, h=out_h) for x, z, _, _, _ in wall_south_gcps],
        [(u, v) for _, _, u, v, _ in wall_south_gcps],
    )

    # Native density at Daehan Uiwon (0,0)
    dx0, dy0 = xz_to_tex(0.0, 0.0, w=out_w, h=out_h)
    dpm = out_w / W_M
    u0, v0 = eval_fn(dx0, dy0)
    ux, vx = eval_fn(dx0 + dpm, dy0)
    uz, vz = eval_fn(dx0, dy0 + dpm)
    native_ppm = round(0.5 * (math.hypot(ux - u0, vx - v0) + math.hypot(uz - u0, vz - v0)), 4)
    out_ppm = out_w / W_M

    # Outer keep mask with gentle 3.5px feather (MinFilter 3) so west palace wall stays opaque over 1922_topo
    outer_keep = Image.new("L", (rw, rh), 0)
    ImageDraw.Draw(outer_keep).polygon(KEEP_POLY_SRC_1916, fill=255)
    outer_soft = outer_keep.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(radius=3.5))
    outer_arr = np.asarray(outer_soft, dtype=np.float32) / 255.0

    def _warp_piece(poly_src, p_mode, p_data, blur_r=1.5):
        reg = Image.new("L", (rw, rh), 0)
        ImageDraw.Draw(reg).polygon(poly_src, fill=255)
        reg_soft = reg.filter(ImageFilter.GaussianBlur(radius=blur_r)) if blur_r > 0 else reg
        alpha = Image.fromarray(np.clip(outer_arr * np.asarray(reg_soft, dtype=np.float32), 0, 255).astype(np.uint8), mode="L")
        im_p = im_base.copy()
        im_p.putalpha(alpha)
        warped_p = im_p.transform((out_w, out_h), p_mode, p_data, resample=Image.Resampling.BICUBIC)
        hard_p = Image.fromarray(np.minimum(np.asarray(outer_keep), np.asarray(reg)), mode="L")
        cov_p = np.asarray(hard_p.transform((out_w, out_h), p_mode, p_data, resample=Image.Resampling.NEAREST)) > 127
        return warped_p, cov_p

    warped_p1, cov_p1 = _warp_piece(piece1_poly, pil_mode, pil_data, blur_r=1.5)
    warped_wn, cov_wn = _warp_piece(wall_north_poly, Image.Transform.AFFINE, wn_c6, blur_r=1.5)
    warped_ws, cov_ws = _warp_piece(wall_south_poly, Image.Transform.AFFINE, ws_c6, blur_r=1.5)
    cov_arr = cov_p1 | cov_wn | cov_ws

    cx0, cy0 = [int(round(v)) for v in xz_to_tex(CORE_BOUNDS_M[0], CORE_BOUNDS_M[1], w=out_w, h=out_h)]
    cx1, cy1 = [int(round(v)) for v in xz_to_tex(CORE_BOUNDS_M[2], CORE_BOUNDS_M[3], w=out_w, h=out_h)]
    canvas_cov = round(float(cov_arr.mean() * 100.0), 2)
    core_cov = round(float(cov_arr[cy0:cy1, cx0:cx1].mean() * 100.0), 2)

    bg_1916 = build_outer_background_1913(mode="1922_topo", out_size=TEX_STD)
    comp = Image.alpha_composite(
        Image.alpha_composite(Image.alpha_composite(bg_1916, warped_p1), warped_wn),
        warped_ws,
    ).convert("RGB")

    out_path = os.path.join(OUT_MAPS, "map_1916_site.jpg")
    used_q, file_bytes = save_jpeg_under_limit(comp, out_path, max_bytes=2_000_000, preferred_qualities=(90, 89, 88))
    metrics = compute_warp_metrics("1916_site", gcps_16, mode=mode_16, tps_reg=tps_reg_16, check_pts=chk_16)

    # 1:1 verification crop (600x600) at eastern outer seam into 1922_topo
    crops_saved = []
    crop_specs = [
        ("w2_1916_outer_seam_1to1.png", 340.0, 0.0, "1916 배치도 동측 외곽 경계↔1922 지형도 접합부"),
    ]
    for cname, tx_m, tz_m, desc in crop_specs:
        px, py = [int(round(v)) for v in xz_to_tex(tx_m, tz_m, w=out_w, h=out_h)]
        cx = max(0, min(out_w - 600, px - 300))
        cy = max(0, min(out_h - 600, py - 300))
        cpath = os.path.join(OUT_STD, cname)
        comp.crop((cx, cy, cx + 600, cy + 600)).save(cpath)
        crops_saved.append({"file": f"out/map_std_20261216/{cname}", "centerXZ": [tx_m, tz_m], "description": desc})

    report = {
        "layerKey": "1916_site",
        "outputFile": "viewer/assets/maps/map_1916_site.jpg",
        "outputSize": [out_w, out_h],
        "jpegQuality": used_q,
        "fileBytes": file_bytes,
        "sourceFile": src_file,
        "sourceSizeRotated": [rw, rh],
        "validSrcRect": list(VALID_SRC_RECT_1916),
        "featherPx": 3.5,
        "outerBgMode": "1922_topo",
        "outerBgYear": 1922,
        "legacy1922MarkingsPct": 0.0,
        "nativePxPerM": round(native_ppm, 3),
        "outputPxPerM": round(out_ppm, 2),
        "upscaleRatio": round(out_ppm / native_ppm, 3),
        "resolutionTier": classify_tier(native_ppm),
        "canvasCoveragePct": canvas_cov,
        "coreCoveragePct": core_cov,
        "mode": mode_16,
        "tpsReg": tps_reg_16,
        "gcps": [{"x": g[0], "z": g[1], "u": g[2], "v": g[3], "label": g[4]} for g in gcps_16],
        "wallNorthGcps": [{"x": g[0], "z": g[1], "u": g[2], "v": g[3], "label": g[4]} for g in wall_north_gcps],
        "wallSouthGcps": [{"x": g[0], "z": g[1], "u": g[2], "v": g[3], "label": g[4]} for g in wall_south_gcps],
        "check_pts": [{"x": g[0], "z": g[1], "u": g[2], "v": g[3], "label": g[4]} for g in chk_16],
        "gcpResidualRmsM": metrics["gcpResidualRmsM"],
        "gcpResidualMaxM": metrics["gcpResidualMaxM"],
        "checkPointRmsM": metrics["checkPointRmsM"],
        "checkPoints": metrics["checkPoints"],
        "interiorLooRmsM": metrics["interiorLooRmsM"],
        "interiorLooMaxM": metrics["interiorLooMaxM"],
        "interiorLooPoints": metrics["interiorLooPoints"],
        "verificationCrops": crops_saved,
    }
    print(
        f"[1916_site]      {out_w}x{out_h} q={used_q} {file_bytes/1e6:.2f}MB | "
        f"bg=1922_topo | mode={mode_16}_3piece | native={native_ppm:.3f}px/m cov={canvas_cov}% (core {core_cov}%) | "
        f"chkRMS={metrics['checkPointRmsM']}m | intLOO={metrics['interiorLooRmsM']}m"
    )
    return report


# =============================================================================
# 2. 1936 Parcel Sheet 5 + Sheet 4 + Sheet 2 Mosaic (6400x3520, 4-DOF Similarity
#    + old-map-overlay contoured 4-DOF Similarity Hospital Piece)
# =============================================================================

# Sheet 5 (west) + Sheet 4 (east) + Sheet 2 (north) neatline equations (verified via 1:1 corner & seam crops)
S5_TOP_SLOPE = 0.001795
S5_TOP_INTERCEPT = 474.32
S5_TR_PT = (14334.19, 499.92)
S5_RIGHT_SLOPE = 0.003064
S5_RIGHT_INTERCEPT = 14332.66

S4_LEFT_SLOPE = -0.000204
S4_LEFT_INTERCEPT = 631.76
# 1:1 seam alignment verified on Changsin-dong parcels 608/604, 598/599, 629 road, 639/638/640/647:
# dy = 108.0 px (s4_y = 392.0 aligns with s5_y = 499.92 at 1.000 rigid scale)
S4_TOP_ALIGN_Y = 392.0

S2_BOTTOM_SLOPE = 0.000978
S2_BOTTOM_INTERCEPT = 9704.83
S2_RIGHT_SLOPE = 0.000375
S2_RIGHT_INTERCEPT = 14290.44
# 3 1:1-verified tie points along the shared s2 bottom / s5 top neatline (< 0.9 px residual):
S2_S5_TIE_POINTS = (
    (10501.0, 10450.0, "창경궁 동측 주도로 중심"),
    (12171.0, 12126.0, "대학천 중심 파선"),
    (14334.2, 14294.1, "제5호 북동·제2호 남동 내도곽 모서리"),
)

# 6 freshly picked 1:1 hospital spine points on s5 (spanning 80m E-W x 140m N-S; scale 3.433 px/m vs street 3.466 px/m, -0.97%)
HOSP_1936_SPINE_GCPS = [
    (  0.91,   -4.16, 11176.5, 1349.5, "대한의원 본관 중심"),
    ( 38.80,   -3.46, 11310.0, 1350.0, "동쪽 날개채 중심"),
    (-40.30,   -3.25, 11044.0, 1349.0, "서쪽 날개채 중심"),
    (  0.79,  -78.11, 11176.5, 1100.0, "병동 중앙 횡단복도"),
    ( -0.50, -117.50, 11176.5,  955.0, "병동 북쪽 횡단복도"),
    ( -4.00, -137.25, 11163.0,  889.0, "북측 격리병실 중심"),
]
# Independent hospital check points (schematic outpatient, surgery, east/west wards)
HOSP_1936_CHECK_PTS = [
    (-48.20,   44.64, 11028.0, 1454.0, "구 외래진료소 중심"),
    (-60.50,  -18.00, 11028.0, 1290.0, "수술실·외과처치병동 중심"),
    ( 30.21,  -35.60, 11251.0, 1252.5, "동1병동 중심"),
    ( 29.62,  -55.91, 11251.0, 1176.5, "동2병동 중심"),
    ( 31.12,  -76.13, 11251.0, 1101.0, "동3병동 중심"),
    ( 25.95,  -94.70, 11250.0, 1030.0, "동4병동 중심"),
    ( 25.65, -114.60, 11249.0,  955.5, "동5병동 중심"),
]
# Contoured hospital cutout polygon in s5 global pixel coords (hugs building ink closely to preserve 蓮建町, parcels, and west campus road)
HOSP_1936_CUTOUT_POLY_S5 = [
    (11005,  825),
    (11230,  865),
    (11230,  928),
    (11286,  934),
    (11288, 1278),
    (11228, 1278),
    (11228, 1321),
    (11400, 1321),
    (11400, 1377),
    (11116, 1377),
    (11116, 1540),
    (10943, 1540),
    (10943, 1220),
    (11014, 1212),
    (11014, 1152),
    (11060, 1146),
    (11060, 1054),
    (11005, 1054),
]
# Medical College (醫科) measurement points on s5 north edge (kept in place to avoid covering Myeongnyun-dong parcels 121/122/125/126 & s2 north U-shaped lab building)
MED_1936_CHECK_PTS = [
    (183.75, -232.55, 11915.0, 615.0, "의학부 본관+동측 중정(日자) 중심"),
    (143.10, -237.00, 11708.0, 608.0, "의학부 서측 기초의학교실 중심"),
    (168.20, -195.40, 11835.0, 728.0, "의학부 본관 남서모서리"),
    (199.30, -191.00, 11988.0, 735.0, "의학부 동측 중정 남동모서리"),
]


def _eval_points_world_errors(c6_w2s5, pts):
    a, b, tx, c, d, ty = c6_w2s5
    minv = np.linalg.inv(np.array([[a, b], [c, d]], dtype=np.float64))
    out = []
    for x, z, u, v, lbl in pts:
        r = minv @ np.array([u - tx, v - ty], dtype=np.float64)
        dx, dz = float(r[0]) - x, float(r[1]) - z
        out.append({
            "label": lbl,
            "worldXZ": [round(x, 2), round(z, 2)],
            "srcUV": [round(u, 1), round(v, 1)],
            "mappedXZ": [round(float(r[0]), 2), round(float(r[1]), 2)],
            "dXM": round(dx, 2),
            "dZM": round(dz, 2),
            "errM": round(math.hypot(dx, dz), 2),
        })
    rms = round(math.sqrt(sum(p["errM"] ** 2 for p in out) / max(1, len(out))), 2)
    mx = round(max((p["errM"] for p in out), default=0.0), 2)
    return {"rmsM": rms, "maxM": mx, "points": out}


PATCH_PIECES_1936 = [
    {
        "pieceId": "honghwamun_piece",
        "nameKo": "홍화문 둘레 조각",
        "mode": "similarity",
        "tps_reg": 0.0,
        "featherPx": 4,
        "polygon_src_px": [
            (10360, 1060),
            (10530, 1060),
            (10552, 1212),
            (10572, 1345),
            (10360, 1345),
        ],
        "gcps": [
            (-412.57,  -89.50,  9954.4, 1099.1, "환경전"),
            (-409.19,  -51.34,  9982.7, 1202.5, "창경궁 함인정"),
            (-441.27,  -79.55,  9866.8, 1130.7, "경춘전"),
            ( -90.17, -154.75, 10924.4,  888.7, "경성제대 정신병동"),
            (-110.00,  -36.00, 10841.1, 1229.9, "서측 부속처치실 1"),
        ],
        "check_pts": [
            (-226.25,  -46.29, 10520.3, 1212.0, "홍화문"),
        ],
    },
    {
        "pieceId": "hamchunmun_piece",
        "nameKo": "함춘문·영희전 둘레 조각",
        "mode": "similarity",
        "tps_reg": 0.0,
        "featherPx": 4,
        "polygon_src_px": [
            (11280, 505),
            (11575, 505),
            (11575, 760),
            (11340, 760),
            (11280, 680),
        ],
        "gcps": [
            (  38.14, -231.62, 11342.5,  645.1, "영희전 정전 북측"),
            (  75.40, -161.50, 11474.4,  846.7, "부속의원 북동 전염병실"),
            ( -90.17, -154.75, 10924.4,  888.7, "경성제대 정신병동"),
            (-156.50,   -9.50, 10699.5, 1314.7, "서측 부속병실 2"),
            (  39.65,   -1.71, 11319.9, 1349.6, "동쪽 날개채"),
        ],
        "check_pts": [
            (  81.07, -227.29, 11475.9,  660.8, "영희전 신문·함춘문"),
        ],
    },
]

OUTER_1927_PATH = os.path.join(BASE, "viewer", "data", "outer_maps", "outer_1927_6400.jpg")

OUTER_1927_PIECES = [
    {
        "id": "east",
        "drawOrder": 1,
        "polygonSrcPx": [
            (832.9, 545.4), (887.4, 694.1), (898.5, 947.0), (917.6, 1104.6),
            (977.6, 1253.1), (1532.0, 1255.0), (1532.0, 515.0),
        ],
        "gcps": [
            ( 357.50,    5.50,  967.50,  897.60, "구 공업전습소 본관"),
            ( 363.50,  -28.00,  974.40,  871.00, "경성고등공업학교 동북 실험동"),
            ( 317.00,  -87.00,  937.90,  829.70, "경성고등공업학교 북측 실습실 2"),
            ( 362.50,   65.00,  977.60,  952.00, "총독부 중앙시험소 본관"),
            ( 484.18, -168.02, 1067.00,  763.00, "동숭길×이화장길"),
            ( 286.32,  250.30,  925.00, 1098.00, "이화사거리"),
            ( 484.90,  281.60, 1076.00, 1118.00, "율곡로 충신정"),
        ],
    },
    {
        "id": "west_center",
        "drawOrder": 2,
        "polygonSrcPx": [
            (288.3, 547.8), (835.2, 547.6), (884.8, 697.1), (888.0, 948.9),
            (902.2, 1106.3), (957.4, 1255.8), (288.5, 1256.0),
        ],
        "gcps": [
            (-250.98, -305.41, 479.00,  663.00, "창경궁 북동 꺾임각"),
            (-211.24,   -8.50, 508.00,  894.50, "홍화문 남쪽 궁장 외각"),
            (-172.73,  156.58, 539.50, 1028.00, "창경궁 동남각"),
            (  38.80,   -3.46, 703.50,  901.00, "동쪽 날개채"),
            ( -40.30,   -3.25, 641.00,  901.50, "서쪽 날개채"),
            ( -48.20,   44.64, 635.61,  938.50, "구 외래진료소"),
            ( -28.48,  -35.36, 651.43,  872.50, "서 제1호 병실"),
            ( -29.63,  -96.40, 651.27,  823.91, "서 제3호 병실"),
            (  29.62,  -55.91, 698.90,  854.39, "동 제2호 병실"),
            (  -4.00, -137.25, 668.94,  791.14, "북측 전염병실"),
            ( -57.85,  -54.44, 625.65,  857.50, "취사장"),
            (  59.80, -267.80, 720.99,  691.93, "영희전 어재실"),
            (  81.80, -272.40, 739.53,  687.91, "영희전 예재실"),
        ],
    },
    {
        "id": "cg_wall_north",
        "drawOrder": 3,
        "featherPx": 3,
        "polygonSrcPx": [
            (462.0, 595.0), (545.0, 595.0), (516.0, 640.0), (494.0, 667.0),
            (496.0, 701.0), (502.0, 764.0), (509.0, 830.0), (510.0, 845.5),
            (468.0, 845.5), (462.0, 730.0),
        ],
        "gcps": [
            (-221.44, -326.76, 500.50, 645.00, "창경궁 북동 사선 궁장 상부"),
            (-241.52, -312.49, 487.00, 657.00, "창경궁 북동 사선 궁장 중부"),
            (-250.98, -305.41, 480.00, 667.00, "창경궁 북동 꺾임각"),
            (-243.43, -255.25, 484.50, 701.50, "창경궁 동측 궁장 상부"),
            (-231.08, -173.27, 491.50, 764.00, "창경궁 동측 궁장 중부"),
            (-226.80,  -68.84, 497.00, 845.00, "홍화문 북측 행각 중심"),
        ],
    },
    {
        "id": "cg_wall_south",
        "drawOrder": 4,
        "featherPx": 3,
        "polygonSrcPx": [
            (468.0, 845.5), (510.0, 845.5), (511.0, 864.0), (517.0, 892.0),
            (531.0, 956.0), (548.0, 1024.5), (556.0, 1060.0), (502.0, 1060.0),
            (485.0, 956.0), (470.0, 892.0),
        ],
        "gcps": [
            (-226.80,  -68.84, 498.50,  845.50, "홍화문 북측 행각 중심"),
            (-222.82,  -24.03, 501.00,  880.50, "홍화문 남측 행각 중심"),
            (-220.62,  -10.70, 502.50,  891.50, "홍화문 남쪽 궁장 내각"),
            (-211.49,  -11.83, 508.50,  892.00, "홍화문 남쪽 궁장 외각"),
            (-172.73,  156.58, 540.00, 1024.50, "창경궁 동남각"),
        ],
    },
]


def build_outer_1927(out_size=TEX_HIGH, save_outer_copy=True):
    """바깥 1927 지형도(commons_1927_daehakro_7500.jpg)를 대학천·창경궁 동쪽 담 경계 4조각 4자유도 닮음 변환으로 생성한다."""
    out_w, out_h = out_size
    src_path = find_source("commons_1927_daehakro_7500.jpg")
    im_src = Image.open(src_path).convert("RGBA")
    sw, sh = im_src.size

    # Parchment base for right-margin area beyond u=1532
    canvas = Image.new("RGBA", (out_w, out_h), (236, 228, 210, 255))
    for pc in sorted(OUTER_1927_PIECES, key=lambda p: p["drawOrder"]):
        dst_pts = [xz_to_tex(x, z, w=out_w, h=out_h) for x, z, _, _, _ in pc["gcps"]]
        src_pts = [(u, v) for _, _, u, v, _ in pc["gcps"]]
        _, _, _, pil_mode, pil_data = _fit_eval_fn(dst_pts, src_pts, mode="similarity", tps_reg=0.0)
        mask = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(mask).polygon(pc["polygonSrcPx"], fill=255)
        fpx = int(pc.get("featherPx", 0))
        if fpx > 0:
            mask = mask.filter(ImageFilter.GaussianBlur(radius=fpx * 0.65))
        im_p = im_src.copy()
        im_p.putalpha(mask)
        warped_p = im_p.transform((out_w, out_h), pil_mode, pil_data, resample=Image.Resampling.BICUBIC)
        canvas = Image.alpha_composite(canvas, warped_p)

    out_rgb = canvas.convert("RGB")
    if save_outer_copy:
        os.makedirs(os.path.dirname(OUTER_1927_PATH), exist_ok=True)
        out_rgb.save(OUTER_1927_PATH, quality=90, optimize=True)
        print(f"[outer_1927]     {out_w}x{out_h} q=90 {os.path.getsize(OUTER_1927_PATH)/1e6:.2f}MB | {len(OUTER_1927_PIECES)}-piece similarity -> {OUTER_1927_PATH}")
    return out_rgb


def build_1937_topo():
    """3기 기본 지도 map_1937_topo.jpg (3200x1760): 스탠퍼드 외방도 1937 京城其三(NW)+京城其一(NE) 강체 접합 + 2단계 정규화 TPS."""
    out_w, out_h = TEX_STD
    sp37 = get_map_gcp_specs()["1937_topo"]
    du = float(sp37.get("mosaic_tie_du", 1650.40))
    dv = float(sp37.get("mosaic_tie_dv", -0.40))
    seam_u = int(sp37.get("mosaic_seam_u", 1847))

    nw_path = find_source("stanford_1937_keijo3_nw_yeongeon_1to1.jpg")
    ne_path = find_source("stanford_1937_keijo1_ne_yeongeon_1to1.jpg")
    im_nw = Image.open(nw_path).convert("RGB")
    im_ne = Image.open(ne_path).convert("RGB")

    # 1단계: 물리 중복대 5점 강체 접합 (tie RMS = 0.74m, 절단선 seam_u=1847에서 6px 선형 블렌딩)
    mw = int(math.ceil(im_ne.width + du)) + 2
    mh = max(im_nw.height, im_ne.height) + 4
    nw_arr = np.asarray(im_nw, dtype=np.float32)
    ne_arr = np.asarray(im_ne, dtype=np.float32)

    # Subpixel shift NE by (du, dv) via Pillow AFFINE onto full mosaic canvas
    ne_shifted = im_ne.transform(
        (mw, mh),
        Image.Transform.AFFINE,
        (1.0, 0.0, -du, 0.0, 1.0, -dv),
        resample=Image.Resampling.BICUBIC,
    )
    mos = np.asarray(ne_shifted, dtype=np.float32).copy()
    nw_pad = np.zeros_like(mos)
    nw_pad[:im_nw.height, :im_nw.width, :] = nw_arr

    # Left of seam_u - 3: 100% NW; Right of seam_u + 3: 100% NE; smooth 6px feather across physical overlap band
    blend_half = 3
    x_idx = np.arange(mw, dtype=np.float32)
    w_nw = np.clip((seam_u + blend_half - x_idx) / float(2 * blend_half), 0.0, 1.0)[None, :, None]
    valid_nw = (x_idx < im_nw.width)[None, :, None]
    w_nw = np.where(valid_nw, w_nw, 0.0)
    mos[:im_nw.height, :, :] = nw_pad[:im_nw.height, :, :] * w_nw + mos[:im_nw.height, :, :] * (1.0 - w_nw)
    im_mosaic = Image.fromarray(np.clip(mos, 0, 255).astype(np.uint8), mode="RGB")

    # 2단계: 8개 MAP_ANCHORS 전량 제외 비앵커 18점 정규화 TPS (reg=0.030)
    gcps = sp37["gcps"]
    chk = sp37.get("check_pts")
    mode = sp37["mode"]
    tps_reg = float(sp37["tps_reg"])
    dst_pts = [xz_to_tex(x, z, w=out_w, h=out_h) for x, z, _, _, _ in gcps]
    src_pts = [(u, v) for _, _, u, v, _ in gcps]
    eval_fn, _, tps_model, _, _ = _fit_eval_fn(dst_pts, src_pts, mode=mode, tps_reg=tps_reg)

    warped = warp_tps_mesh(im_mosaic, tps_model, out_w, out_h, gx=80, gy=44).convert("RGB")
    out_path = os.path.join(OUT_MAPS, "map_1937_topo.jpg")
    used_q, file_bytes = save_jpeg_under_limit(warped, out_path, max_bytes=2_000_000, preferred_qualities=(90, 89, 88))

    metrics = compute_warp_metrics("1937_topo", gcps, mode=mode, tps_reg=tps_reg, check_pts=chk)
    dx0, dy0 = xz_to_tex(0.0, 0.0, w=out_w, h=out_h)
    dpm = out_w / W_M
    u0, v0 = eval_fn(dx0, dy0)
    ux, vx = eval_fn(dx0 + dpm, dy0)
    uz, vz = eval_fn(dx0, dy0 + dpm)
    native_ppm = round(math.sqrt(math.hypot(ux - u0, vx - v0) * math.hypot(uz - u0, vz - v0)), 4)

    print(
        f"[1937_topo]      {out_w}x{out_h} q={used_q} {file_bytes/1e6:.2f}MB | "
        f"2-sheet rigid(du={du},dv={dv},seam={seam_u}) + TPS(reg={tps_reg}, {len(gcps)} non-anchor GCPs) | "
        f"native={native_ppm}px/m | gcpRMS={metrics['gcpResidualRmsM']}m | "
        f"intLOO={metrics['interiorLooRmsM']}m (max {metrics['interiorLooMaxM']}m) | "
        f"8-anchor chkRMS={metrics['checkPointRmsM']}m"
    )
    for cp in metrics["checkPoints"]:
        print(f"    CHK {cp['label']:24s}: {cp['errM']}m")
    return {
        "layerKey": "1937_topo",
        "outputFile": "viewer/assets/maps/map_1937_topo.jpg",
        "outputSize": [out_w, out_h],
        "jpegQuality": used_q,
        "fileBytes": file_bytes,
        "nativePxPerM": native_ppm,
        "mode": mode,
        "tpsReg": tps_reg,
        "gcpResidualRmsM": metrics["gcpResidualRmsM"],
        "interiorLooRmsM": metrics["interiorLooRmsM"],
        "interiorLooMaxM": metrics["interiorLooMaxM"],
        "checkPointRmsM": metrics["checkPointRmsM"],
        "checkPoints": metrics["checkPoints"],
    }


def build_1936_parcel(outer_1927_img=None):
    """37e40ce 안쪽 맞춤(build_warp) 위에 홍화문·함춘문 닮음 변환 조각 2개를 합성하고 바깥 1927 지형도를 깐다."""
    out_w, out_h = TEX_HIGH
    sp36 = get_map_gcp_specs()["1936_parcel"]
    src_path = find_source(sp36.get("src_file", "commons_1936_daegyeongseong_s5.jpg"))
    outer_bg = outer_1927_img if outer_1927_img is not None else build_outer_1927(out_size=(out_w, out_h))

    base_comp, _, _, metrics = build_warp(
        "1936_parcel",
        src_path,
        sp36["gcps"],
        "map_1936_parcel.jpg",
        valid_src_rect=sp36.get("valid_src_rect", (120, 505, 14328, 9550)),
        base_parchment=outer_bg,
        mode=sp36["mode"],
        tps_reg=sp36["tps_reg"],
        check_pts=sp36.get("check_pts"),
        out_size=(out_w, out_h),
        quality=90,
    )

    s5_rgba = Image.open(src_path).convert("RGBA")
    sw, sh = s5_rgba.size
    comp_rgba = base_comp.convert("RGBA")

    piece_reports = []
    for pc in PATCH_PIECES_1936:
        dst_pts = [xz_to_tex(x, z, w=out_w, h=out_h) for x, z, _, _, _ in pc["gcps"]]
        src_pts = [(u, v) for _, _, u, v, _ in pc["gcps"]]
        _, _, _, pil_mode, pil_data = _fit_eval_fn(dst_pts, src_pts, mode=pc["mode"], tps_reg=pc["tps_reg"])

        mask = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(mask).polygon(pc["polygon_src_px"], fill=255)
        fpx = int(pc.get("featherPx", 0))
        if fpx > 0:
            mask = mask.filter(ImageFilter.GaussianBlur(radius=fpx * 0.65))

        patch_src = s5_rgba.copy()
        patch_src.putalpha(mask)
        warped_patch = patch_src.transform((out_w, out_h), pil_mode, pil_data, resample=Image.Resampling.BICUBIC)
        comp_rgba = Image.alpha_composite(comp_rgba, warped_patch)

        pm = compute_warp_metrics(
            f"1936_parcel_{pc['pieceId']}",
            pc["gcps"],
            mode=pc["mode"],
            tps_reg=pc["tps_reg"],
            check_pts=pc.get("check_pts"),
        )
        piece_reports.append({
            "pieceId": pc["pieceId"],
            "nameKo": pc["nameKo"],
            "mode": pc["mode"],
            "checkPointRmsM": pm["checkPointRmsM"],
            "interiorLooRmsM": pm["interiorLooRmsM"],
            "checkPoints": pm["checkPoints"],
        })

    final_rgb = comp_rgba.convert("RGB")
    out_path = os.path.join(OUT_MAPS, "map_1936_parcel.jpg")
    used_q, file_bytes = save_jpeg_under_limit(final_rgb, out_path, max_bytes=6_000_000, preferred_qualities=(90, 89, 88))
    print(
        f"[1936_parcel]    {out_w}x{out_h} q={used_q} {file_bytes/1e6:.2f}MB | "
        f"base=37e40ce_tps + 2 similarity pieces ({', '.join(p['pieceId'] for p in piece_reports)}) + outer_1927"
    )
    return {
        "layerKey": "1936_parcel",
        "outputFile": "viewer/assets/maps/map_1936_parcel.jpg",
        "outputSize": [out_w, out_h],
        "jpegQuality": used_q,
        "fileBytes": file_bytes,
        "mode": sp36["mode"],
        "checkPointRmsM": metrics["checkPointRmsM"],
        "interiorLooRmsM": metrics["interiorLooRmsM"],
        "pieces": piece_reports,
    }


# =============================================================================
# 3. Auxiliary Candidate Measurements (1927_daehakro, 1914_sigagye, 1933/1937 notes)
# =============================================================================

def measure_candidate_map(layer_key, filename, gcps, check_pts, valid_box_px=None):
    fpath = find_source(filename)
    im = Image.open(fpath)
    w, h = im.size
    file_bytes = os.path.getsize(fpath)

    c6 = find_similarity_coeffs([(g[0], g[1]) for g in gcps], [(g[2], g[3]) for g in gcps])
    a, b, tx, c, d, ty = c6
    native_ppm = math.hypot(a, c)

    metrics = compute_warp_metrics(layer_key, gcps, mode="similarity", check_pts=check_pts)

    # Coverage within valid_box_px (or full image) over canvas and core box
    x0, y0, x1, y1 = valid_box_px if valid_box_px else (0, 0, w, h)
    xs = np.linspace(X_MIN, X_MAX, 320)
    zs = np.linspace(Z_MIN, Z_MAX, 176)
    XX, ZZ = np.meshgrid(xs, zs)
    UU = a * XX + b * ZZ + tx
    VV = c * XX + d * ZZ + ty
    inside = (UU >= x0) & (UU <= x1) & (VV >= y0) & (VV <= y1)
    in_core = (XX >= CORE_BOUNDS_M[0]) & (XX <= CORE_BOUNDS_M[2]) & (ZZ >= CORE_BOUNDS_M[1]) & (ZZ <= CORE_BOUNDS_M[3])
    canvas_cov = round(float(inside.mean() * 100.0), 2)
    core_cov = round(float((inside & in_core).sum() / in_core.sum() * 100.0), 2)

    target_out_ppm = 2.00  # Standard 3200x1760 candidate
    passed_gate = (
        native_ppm >= 1.0
        and metrics["checkPointRmsM"] is not None
        and metrics["checkPointRmsM"] <= 5.0
        and core_cov >= 80.0
    )

    rep = {
        "layerKey": layer_key,
        "sourceFile": filename,
        "sourceSize": [w, h],
        "sourceFileBytes": file_bytes,
        "generated": False,
        "outputFile": None,
        "fileBytes": 0,
        "nativePxPerM": round(native_ppm, 4),
        "outputPxPerM": target_out_ppm,
        "upscaleRatio": round(target_out_ppm / native_ppm, 3),
        "resolutionTier": classify_tier(native_ppm),
        "canvasCoveragePct": canvas_cov,
        "coreCoveragePct": core_cov,
        "mode": "similarity",
        "gcps": [{"x": g[0], "z": g[1], "u": g[2], "v": g[3], "label": g[4]} for g in gcps],
        "check_pts": [{"x": g[0], "z": g[1], "u": g[2], "v": g[3], "label": g[4]} for g in check_pts],
        "gcpResidualRmsM": metrics["gcpResidualRmsM"],
        "gcpResidualMaxM": metrics["gcpResidualMaxM"],
        "checkPointRmsM": metrics["checkPointRmsM"],
        "checkPoints": metrics["checkPoints"],
        "interiorLooRmsM": metrics["interiorLooRmsM"],
        "interiorLooMaxM": metrics["interiorLooMaxM"],
        "interiorLooPoints": metrics["interiorLooPoints"],
        "passedAdoptionGate": passed_gate,
    }
    print(
        f"[{layer_key:14s}] native={native_ppm:.4f}px/m ({rep['resolutionTier']}) | "
        f"cov={canvas_cov}% (core {core_cov}%) | chkRMS={metrics['checkPointRmsM']}m | "
        f"intLOO={metrics['interiorLooRmsM']}m | adopted={passed_gate}"
    )
    return rep


def measure_auxiliary_candidates():
    # 1927_daehakro (commons_1927_daehakro_7500.jpg, 1670x2167)
    gcps_27 = [
        (-226.69,  -46.99,  490.0,  862.0, "홍화문"),
        (-172.73,  156.58,  525.0, 1039.0, "창경궁 동남각"),
        (-144.79,  282.08,  559.0, 1126.0, "원남동사거리"),
        (   0.90,   -4.16,  680.0,  913.0, "대한의원 본관"),
        ( 176.22, -240.39,  833.0,  680.0, "의과대학행정관"),
        ( 286.32,  250.30,  930.0, 1107.0, "이화사거리"),
        ( 484.90,  281.60, 1117.0, 1116.0, "율곡로 충신정"),
    ]
    chk_27 = [
        (  80.53, -227.89,  743.0,  706.0, "함춘문"),
        ( 216.00,  134.00,  842.0, 1018.0, "경성의학전문학교 본교사"),
        ( 287.57,  184.54,  915.0, 1045.0, "대학로×이화장길 교량"),
        ( 357.51,    5.47,  980.0,  902.0, "구 공업전습소 본관"),
    ]
    rep_27 = measure_candidate_map(
        "1927_daehakro", "commons_1927_daehakro_7500.jpg", gcps_27, chk_27, valid_box_px=(0, 140, 1540, 2167)
    )
    rep_27["rejectionReason"] = (
        f"nativePxPerM={rep_27['nativePxPerM']} px/m (< 1.0 px/m BELOW_MIN) 및 "
        f"checkPointRmsM={rep_27['checkPointRmsM']} m (> 5.0 m) 미달로 map_1927_daehakro.jpg 미생성"
    )

    # 1914_sigagye (seoul_museum_1914_sigagye.jpg, 6671x5000)
    gcps_14 = [
        (-226.69,  -46.99, 3955.0, 1685.0, "홍화문"),
        (-172.73,  156.58, 3976.0, 1765.0, "창경궁 동남각"),
        (-144.79,  282.08, 3996.0, 1812.0, "원남동사거리"),
        ( 286.32,  250.30, 4175.0, 1815.0, "이화사거리"),
        ( 484.90,  281.60, 4254.0, 1802.0, "율곡로 충신정"),
        (   0.90,   -4.16, 4038.0, 1695.0, "대한의원 본관"),
    ]
    chk_14 = [
        ( 357.51,    5.47, 4198.0, 1705.0, "구 공업전습소 본관"),
        (  80.53, -227.89, 4076.0, 1605.0, "함춘문/영희전 남문"),
    ]
    rep_14 = measure_candidate_map(
        "1914_sigagye", "seoul_museum_1914_sigagye.jpg", gcps_14, chk_14, valid_box_px=(1990, 620, 4690, 4440)
    )
    rep_14["rejectionReason"] = (
        f"nativePxPerM={rep_14['nativePxPerM']} px/m (< 1.0 px/m BELOW_MIN) 및 "
        f"checkPointRmsM={rep_14['checkPointRmsM']} m (> 5.0 m) 미달"
    )
    return rep_27, rep_14


def main():
    ap = argparse.ArgumentParser(description="Build W2 Era 2 (1913, 1916) and Era 3 (1936) maps and audit report.")
    ap.add_argument(
        "--outer-bg-1913",
        choices=("1922_topo", "neutral_hillshade", "1922_faded"),
        default="1922_topo",
        help="Outer margin backdrop mode for map_1913_cadastral.jpg (default: neutral_hillshade, 0% 1922 markings).",
    )
    ap.add_argument(
        "--only",
        default=None,
        help="Comma-separated subset to build (e.g. 1913,1936). Omit to build all (1913, 1916, 1936) and write w2_report.json.",
    )
    args = ap.parse_args()

    os.makedirs(OUT_MAPS, exist_ok=True)
    os.makedirs(OUT_STD, exist_ok=True)

    if args.only:
        targets = {t.strip() for t in args.only.split(",") if t.strip()}
        if "1913" in targets:
            build_1913_cadastral(outer_bg_mode=args.outer_bg_1913)
        if "1916" in targets:
            build_1916_site()
        if "1937" in targets:
            build_1937_topo()
        if "1936" in targets:
            build_1936_parcel()
        return

    rep_1913 = build_1913_cadastral(outer_bg_mode=args.outer_bg_1913)
    rep_1916 = build_1916_site()
    rep_1937 = build_1937_topo()
    rep_1936 = build_1936_parcel()
    rep_1927, rep_1914 = measure_auxiliary_candidates()

    report_payload = {
        "worker": "W2",
        "generatedBy": "scripts/map_builders/era2_3_maps.py",
        "canvasBoundsM": {"xMin": X_MIN, "xMax": X_MAX, "zMin": Z_MIN, "zMax": Z_MAX},
        "coreBoundsM": {
            "xMin": CORE_BOUNDS_M[0],
            "zMin": CORE_BOUNDS_M[1],
            "xMax": CORE_BOUNDS_M[2],
            "zMax": CORE_BOUNDS_M[3],
        },
        "maps": {
            "1913_cadastral": rep_1913,
            "1916_site": rep_1916,
            "1936_parcel": rep_1936,
            "1927_daehakro": rep_1927,
            "1914_sigagye": rep_1914,
        },
        "rejectedNorthMarginCandidatesFor1936": {
            "commons_1933_daehakro_7500.jpg": {
                "size": [1543, 2158],
                "approxNativePxPerM": 0.93,
                "resolutionTier": "BELOW_MIN",
                "reason": "원도 밀도 0.93 px/m(< 1.0 px/m)로 4.0 px/m 출력 시 4.30배 확대되어 상한(2.0배) 초과; 기각",
            },
            "commons_1937_keijo3_10k.jpg": {
                "size": [2500, 2383],
                "approxNativePxPerM": 0.36,
                "resolutionTier": "BELOW_MIN",
                "reason": "원도 밀도 0.36 px/m(< 1.0 px/m) 및 동단 대학로(X~+280m) 절단으로 동북측 미피복; 기각",
            },
        },
    }

    report_path = os.path.join(OUT_STD, "w2_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report_payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Saved report -> {report_path}")


if __name__ == "__main__":
    main()
