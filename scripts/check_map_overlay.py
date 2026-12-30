#!/usr/bin/env python3
"""병원 그림이 그려진 배경지도마다 모델 건물 윤곽·도로 선의 겹침 그림과 어긋난 거리를 계산한다.

사용법:
  python3 scripts/check_map_overlay.py
  python3 scripts/check_map_overlay.py --layer 1936_parcel
  python3 scripts/check_map_overlay.py --layer 1936_parcel --map-file <경로> --out /tmp/test.json
"""

import argparse
import csv
import json
import math
import os
import sys
import time


def _reexec_with_system_python():
    sys_py = "/usr/bin/python3"
    if (
        os.path.exists(sys_py)
        and os.path.realpath(sys.executable) != os.path.realpath(sys_py)
        and not os.environ.get("CHECK_MAP_OVERLAY_REEXEC")
    ):
        env = os.environ.copy()
        env["CHECK_MAP_OVERLAY_REEXEC"] = "1"
        os.execve(sys_py, [sys_py, *sys.argv], env)


try:
    import numpy as np
    from PIL import Image, ImageDraw
except ModuleNotFoundError:
    _reexec_with_system_python()
    raise

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (BASE_DIR, SCRIPTS_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import map_standards as ms

# 캔버스 좌표계 (build_geodata.py xz_to_tex 및 viewer/js/app.js 와 동일: 왼쪽 위가 X 최소·Z 최소)
X_MIN = float(ms.CANVAS_BOUNDS_M["xMin"])  # -480.0
X_MAX = float(ms.CANVAS_BOUNDS_M["xMax"])  # +1120.0
Z_MIN = float(ms.CANVAS_BOUNDS_M["zMin"])  # -440.0
Z_MAX = float(ms.CANVAS_BOUNDS_M["zMax"])  # +440.0
W_M = float(ms.CANVAS_W_M)                 # 1600.0
D_M = float(ms.CANVAS_D_M)                 # 880.0

# 병원 둘레 범위
ROI_X0, ROI_X1 = -200.0, 250.0
ROI_Z0, ROI_Z1 = -250.0, 200.0

# 탐색·거리변환 매개변수
WORK_PX_PER_M = 2.0      # 0.5 m/px
GROUP_SHIFT_MAX_M = 40.0
LOCAL_SHIFT_MAX_M = 6.0
ROAD_SHIFT_MAX_M = 40.0
STEP_M = 0.5
PAD_M = 48.0             # GROUP_SHIFT_MAX_M + LOCAL_SHIFT_MAX_M + 여유
BLDG_MAX_DT_M = 3.0      # 건물 정합용 절단 거리 상한 (미기재 건물·잡음 영향 억제)
ROAD_MAX_DT_M = 10.0     # 도로 정합용 거리 상한
MAX_BLDG_GROUP_WEIGHT = 160.0
N_ORIENT_BINS = 4
OVERLAY_SIZE_PX = 1600

# vectors.json 도로 키 대응표 (viewer/js/app.js registerLayer 기준)
ROAD_KEY_TO_VECTOR_FIELD = {
    "modern": "roads",
    "map1968": "roads1968",
    "map1970": "roads1970",
    "map1951": "roads1951",
    "era6": "roadsEra6",
    "ortho1996": "roadsOrtho1996",
    "map1908cg": "roads1908cg",
    "ortho1989": "roadsOrtho1989",
    "ortho2020": "roadsOrtho2020",
    "map1946": "roads1946",
    "map1922": "roads1922",
    "map1913": "roads1913",
    "era0": "roadsEra0",
    "era1": "roadsEra1",
    "era2": "roadsEra2",
    "era3": "roadsEra3",
}

# 현대·근대 병원 건물 추가 판별 키워드 (map_standards.HOSPITAL_POINT_KEYWORDS 보완)
EXTRA_HOSPITAL_KEYWORDS = (
    "서울대학교병원",
    "서울대병원",
    "부속의원",
    "부속병원",
    "어린이병원",
    "치과병원",
    "암병원",
    "의생명연구원",
    "총독부의원",
    "구강진료",
    "의학연구혁신",
)

# 건물이 아닌 유구·복도·부속시설·주변 건물 제외어
NON_BUILDING_EXCLUSIONS = (
    "터 (보존",
    "경사로",
    "주차장",
    "주차동",
    "변전소",
    "연결복도",
    "횡단복도",
    "관사",
    "장례식장",
    "연결설비동",
    "부속동",
    "주변 건물",
)


def load_building_years(csv_path):
    rows = {}
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            bid = (row.get("id") or "").strip()
            if bid:
                rows[bid] = row
    return rows


def is_hospital_building(b):
    cat = b.get("category", "")
    if cat in ("context", "palace"):
        return False
    name = (b.get("name") or "").strip()
    if not name:
        return False
    if any(ex in name for ex in NON_BUILDING_EXCLUSIONS):
        return False
    has_attached_hosp = any(hk in name for hk in ("부속병원", "부속의원"))
    if any(ex in name for ex in ms.NON_HOSPITAL_POINT_EXCLUSIONS) and not has_attached_hosp:
        return False
    if ms.is_hospital_point_label(name):
        return True
    era_names = b.get("eraNames") or {}
    if any(ms.is_hospital_point_label(str(v)) for v in era_names.values()):
        return True
    if any(kw in name for kw in EXTRA_HOSPITAL_KEYWORDS):
        return True
    if cat == "hospital":
        return True
    return False


def is_standing_in_year(b, year, era, years_map):
    eras = b.get("eras") or []
    if era not in eras:
        return False
    bid = b.get("id") or ""
    row = years_map.get(bid)
    built = None
    demolished = None
    if row:
        bs = (row.get("built") or "").strip()
        ds = (row.get("demolished") or "").strip()
        if bs:
            built = int(bs)
        if ds:
            demolished = int(ds)
    if built is None and b.get("built") is not None:
        built = int(b["built"])
    if demolished is None and b.get("demolished") is not None:
        demolished = int(b["demolished"])
    if built is not None and year < built:
        return False
    if demolished is not None and year >= demolished:
        return False
    yf = b.get("yearFrom")
    yt = b.get("yearTo")
    if yf is not None and year < int(yf):
        return False
    if yt is not None and year > int(yt):
        return False
    eyr = (b.get("eraYearRange") or {}).get(str(era))
    if isinstance(eyr, list) and len(eyr) == 2:
        if year < int(eyr[0]) or year > int(eyr[1]):
            return False
    return True


def select_hospital_buildings(buildings, years_map, year, era):
    selected = []
    for b in buildings:
        plan = b.get("plan")
        if not plan or len(plan) < 3:
            continue
        center = b.get("center")
        if not center or len(center) < 2:
            cx = sum(p[0] for p in plan) / len(plan)
            cz = sum(p[1] for p in plan) / len(plan)
        else:
            cx, cz = float(center[0]), float(center[1])
        if not (ROI_X0 <= cx <= ROI_X1 and ROI_Z0 <= cz <= ROI_Z1):
            continue
        if is_hospital_building(b) and is_standing_in_year(b, year, era, years_map):
            selected.append(b)
    return selected


def gauss_blur_2d(arr, sigma):
    r = max(1, int(math.ceil(3.0 * sigma)))
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    k /= k.sum()
    p = np.pad(arr, ((r, r), (0, 0)), mode="edge")
    v = np.zeros_like(arr, dtype=np.float32)
    for i, w in enumerate(k):
        v += w * p[i : i + arr.shape[0], :]
    p2 = np.pad(v, ((0, 0), (r, r)), mode="edge")
    out = np.zeros_like(arr, dtype=np.float32)
    for i, w in enumerate(k):
        out += w * p2[:, i : i + arr.shape[1]]
    return out


def sobel_xy(img):
    gx = np.zeros_like(img, dtype=np.float32)
    gy = np.zeros_like(img, dtype=np.float32)
    gx[1:-1, 1:-1] = (
        -img[:-2, :-2] + img[:-2, 2:]
        - 2.0 * img[1:-1, :-2] + 2.0 * img[1:-1, 2:]
        - img[2:, :-2] + img[2:, 2:]
    )
    gy[1:-1, 1:-1] = (
        -img[:-2, :-2] - 2.0 * img[:-2, 1:-1] - img[:-2, 2:]
        + img[2:, :-2] + 2.0 * img[2:, 1:-1] + img[2:, 2:]
    )
    return gx, gy


def nms_edges(mag, gx, gy):
    ang = (np.arctan2(gy, gx) * (180.0 / math.pi)) % 180.0
    m = mag
    out = np.zeros_like(m, dtype=np.float32)
    d0 = (ang < 22.5) | (ang >= 157.5)
    d45 = (ang >= 22.5) & (ang < 67.5)
    d90 = (ang >= 67.5) & (ang < 112.5)
    d135 = (ang >= 112.5) & (ang < 157.5)
    c = m[1:-1, 1:-1]
    keep = (
        (d0[1:-1, 1:-1] & (c >= m[1:-1, :-2]) & (c >= m[1:-1, 2:]))
        | (d90[1:-1, 1:-1] & (c >= m[:-2, 1:-1]) & (c >= m[2:, 1:-1]))
        | (d45[1:-1, 1:-1] & (c >= m[:-2, :-2]) & (c >= m[2:, 2:]))
        | (d135[1:-1, 1:-1] & (c >= m[:-2, 2:]) & (c >= m[2:, :-2]))
    )
    out[1:-1, 1:-1] = np.where(keep, c, 0.0)
    return out


def edt_2d_exact_capped(edge_mask, px_per_m, max_dist_m=ROAD_MAX_DT_M):
    """정확한 2D 유클리드 거리 변환(미터 단위, 상한 max_dist_m)."""
    H, W = edge_mask.shape
    max_r = int(math.ceil(max_dist_m * px_per_m))
    xs = np.arange(W, dtype=np.int32)[None, :]
    BIG = np.int32(10**7)
    left = np.maximum.accumulate(np.where(edge_mask, xs, -BIG), axis=1)
    right = np.minimum.accumulate(np.where(edge_mask, xs, BIG)[:, ::-1], axis=1)[:, ::-1]
    dx = np.minimum(xs - left, right - xs)
    g = np.minimum(dx, max_r + 1).astype(np.float32) ** 2
    INF = np.float32(max_r * max_r)
    h = np.minimum(g, INF)
    for d in range(1, max_r + 1):
        d2 = np.float32(d * d)
        np.minimum(h[d:, :], g[:-d, :] + d2, out=h[d:, :])
        np.minimum(h[:-d, :], g[d:, :] + d2, out=h[:-d, :])
    return np.sqrt(h) / np.float32(px_per_m)


def build_oriented_dt(rgb, px_per_m, is_ortho=False, n_bins=N_ORIENT_BINS, max_dist_m=ROAD_MAX_DT_M):
    """먹선·가장자리 그림에서 방향별 거리 변환(DT)을 만든다."""
    gray = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    sigma = 1.0
    sm = gauss_blur_2d(gray, sigma)
    gx, gy = sobel_xy(sm)
    mag = np.hypot(gx, gy)
    if is_ortho:
        for ch in range(3):
            csm = gauss_blur_2d(rgb[:, :, ch], sigma)
            cgx, cgy = sobel_xy(csm)
            cmag = np.hypot(cgx, cgy)
            better = cmag > mag
            mag = np.where(better, cmag, mag)
            gx = np.where(better, cgx, gx)
            gy = np.where(better, cgy, gy)
    thin = nms_edges(mag, gx, gy)
    # 단색 중립 음영 배경 픽셀(약한 기울기)은 문턱 계산에서 제외
    nonzero = thin[thin > 12.0]
    if nonzero.size == 0:
        return [np.full(gray.shape, max_dist_m, dtype=np.float32) for _ in range(n_bins)]
    pct = 75 if is_ortho else 55
    thr = max(float(np.percentile(nonzero, pct)), 30.0)
    edge_mask = thin >= thr

    # 접선 각도(0..pi): 기울기 (gx, gy)에 수직인 접선 (-gy, gx)
    tang = np.arctan2(gx, -gy) % math.pi
    bin_w = math.pi / n_bins
    dts = []
    for b in range(n_bins):
        center = b * bin_w
        diff = np.abs(((tang - center + math.pi / 2.0) % math.pi) - math.pi / 2.0)
        bmask = edge_mask & (diff <= (bin_w * 0.60))
        dts.append(edt_2d_exact_capped(bmask, px_per_m, max_dist_m=max_dist_m))
    return dts


def sample_polygon_oriented(plan, step_m=1.0, n_bins=N_ORIENT_BINS):
    pts = []
    n = len(plan)
    bin_w = math.pi / n_bins
    for i in range(n):
        x0, z0 = float(plan[i][0]), float(plan[i][1])
        x1, z1 = float(plan[(i + 1) % n][0]), float(plan[(i + 1) % n][1])
        dx, dz = x1 - x0, z1 - z0
        seg_len = math.hypot(dx, dz)
        if seg_len < 1e-6:
            continue
        ang = math.atan2(dz, dx) % math.pi
        b = int(round(ang / bin_w)) % n_bins
        k = max(1, int(round(seg_len / step_m)))
        for j in range(k):
            t = (j + 0.5) / k
            pts.append((x0 + dx * t, z0 + dz * t, b))
    return pts


def sample_roads_oriented(roads, step_m=2.0, n_bins=N_ORIENT_BINS):
    pts = []
    bin_w = math.pi / n_bins
    for r in roads:
        rpts = r.get("pts") or []
        width = float(r.get("width") or 0.0)
        for i in range(len(rpts) - 1):
            x0, z0 = float(rpts[i][0]), float(rpts[i][1])
            x1, z1 = float(rpts[i + 1][0]), float(rpts[i + 1][1])
            if max(x0, x1) < ROI_X0 or min(x0, x1) > ROI_X1 or max(z0, z1) < ROI_Z0 or min(z0, z1) > ROI_Z1:
                continue
            dx, dz = x1 - x0, z1 - z0
            seg_len = math.hypot(dx, dz)
            if seg_len < 1e-6:
                continue
            ang = math.atan2(dz, dx) % math.pi
            b = int(round(ang / bin_w)) % n_bins
            nx, nz = -dz / seg_len, dx / seg_len
            k = max(1, int(round(seg_len / step_m)))
            for j in range(k):
                t = (j + 0.5) / k
                mx, mz = x0 + dx * t, z0 + dz * t
                if not (ROI_X0 <= mx <= ROI_X1 and ROI_Z0 <= mz <= ROI_Z1):
                    continue
                if width >= 5.0:
                    pts.append((mx + nx * width * 0.5, mz + nz * width * 0.5, b))
                    pts.append((mx - nx * width * 0.5, mz - nz * width * 0.5, b))
                else:
                    pts.append((mx, mz, b))
    return pts


def eval_zero_score(dts, pts_xzb, crop_x0, crop_z0, px_per_m, max_dt_m):
    H, W = dts[0].shape
    total = 0.0
    valid = 0
    for x, z, b in pts_xzb:
        px = int(round((x - crop_x0) * px_per_m))
        py = int(round((z - crop_z0) * px_per_m))
        if 0 <= px < W and 0 <= py < H:
            total += float(dts[b][py, px])
            valid += 1
    return (total / valid) if valid > 0 else max_dt_m


def _is_low_confidence(off_m, best_score, zero_score, med_score, max_dt_m):
    score_gain = zero_score - best_score
    contrast = med_score - best_score
    if best_score >= max_dt_m * 0.85:
        return True
    if contrast < max_dt_m * 0.11:
        return True
    if off_m > 1.5 and score_gain < max_dt_m * 0.04:
        return True
    return False


def search_group_shift(dts, bldg_pts_list, crop_x0, crop_z0, px_per_m, radius_m=GROUP_SHIFT_MAX_M, step_m=STEP_M, max_dt_m=BLDG_MAX_DT_M):
    """병원 건물 윤곽 전체를 한 덩어리로 ±radius_m 옮겨 가장 잘 겹치는 옮김 G를 찾는다."""
    step_px = max(1, int(round(step_m * px_per_m)))
    n_steps = int(round(radius_m / step_m))
    R = n_steps * step_px
    H, W = dts[0].shape
    grid_n = 2 * n_steps + 1
    total_acc = np.zeros((grid_n, grid_n), dtype=np.float32)
    wsum = 0.0
    for pts in bldg_pts_list:
        acc = np.zeros((grid_n, grid_n), dtype=np.float32)
        valid = 0
        for x, z, b in pts:
            px = int(round((x - crop_x0) * px_per_m))
            py = int(round((z - crop_z0) * px_per_m))
            if px - R < 0 or px + R >= W or py - R < 0 or py + R >= H:
                continue
            acc += dts[b][py - R : py + R + 1 : step_px, px - R : px + R + 1 : step_px]
            valid += 1
        if valid > 0:
            wt = min(float(valid), MAX_BLDG_GROUP_WEIGHT)
            total_acc += (acc / float(valid)) * wt
            wsum += wt
    if wsum <= 0.0:
        return {
            "dxM": 0.0,
            "dzM": 0.0,
            "offsetM": 0.0,
            "bestScore": max_dt_m,
            "zeroScore": max_dt_m,
            "medianScore": max_dt_m,
            "lowConfidence": True,
        }
    total_acc /= wsum
    idx = int(np.argmin(total_acc))
    iy, ix = divmod(idx, grid_n)
    dx_m = (ix - n_steps) * step_m
    dz_m = (iy - n_steps) * step_m
    off_m = math.hypot(dx_m, dz_m)
    best_score = float(total_acc[iy, ix])
    zero_score = float(total_acc[n_steps, n_steps])
    med_score = float(np.median(total_acc))
    return {
        "dxM": round(dx_m, 2),
        "dzM": round(dz_m, 2),
        "offsetM": round(off_m, 2),
        "bestScore": round(best_score, 3),
        "zeroScore": round(zero_score, 3),
        "medianScore": round(med_score, 3),
        "lowConfidence": _is_low_confidence(off_m, best_score, zero_score, med_score, max_dt_m),
    }


def search_shift_window(dts, pts_xzb, crop_x0, crop_z0, px_per_m, center_dx=0.0, center_dz=0.0, radius_m=40.0, step_m=STEP_M, max_dt_m=BLDG_MAX_DT_M):
    """(center_dx, center_dz) 중심으로 ±radius_m 안을 step_m 간격으로 옮겨 평균 거리가 가장 작은 옮김을 찾는다."""
    step_px = max(1, int(round(step_m * px_per_m)))
    n_steps = int(round(radius_m / step_m))
    R = n_steps * step_px
    H, W = dts[0].shape
    grid_n = 2 * n_steps + 1
    acc = np.zeros((grid_n, grid_n), dtype=np.float32)
    valid = 0
    cdx_px = int(round(center_dx * px_per_m))
    cdz_px = int(round(center_dz * px_per_m))
    for x, z, b in pts_xzb:
        px = int(round((x - crop_x0) * px_per_m)) + cdx_px
        py = int(round((z - crop_z0) * px_per_m)) + cdz_px
        if px - R < 0 or px + R >= W or py - R < 0 or py + R >= H:
            continue
        acc += dts[b][py - R : py + R + 1 : step_px, px - R : px + R + 1 : step_px]
        valid += 1
    if valid == 0:
        return {
            "dxM": round(center_dx, 2),
            "dzM": round(center_dz, 2),
            "offsetM": round(math.hypot(center_dx, center_dz), 2),
            "bestScore": max_dt_m,
            "zeroScore": max_dt_m,
            "medianScore": max_dt_m,
            "lowConfidence": True,
        }
    acc /= float(valid)
    idx = int(np.argmin(acc))
    iy, ix = divmod(idx, grid_n)
    dx_m = center_dx + (ix - n_steps) * step_m
    dz_m = center_dz + (iy - n_steps) * step_m
    off_m = math.hypot(dx_m, dz_m)
    best_score = float(acc[iy, ix])
    zero_score = eval_zero_score(dts, pts_xzb, crop_x0, crop_z0, px_per_m, max_dt_m)
    med_score = float(np.median(acc))
    low_conf = _is_low_confidence(off_m, best_score, zero_score, med_score, max_dt_m)

    return {
        "dxM": round(dx_m, 2),
        "dzM": round(dz_m, 2),
        "offsetM": round(off_m, 2),
        "bestScore": round(best_score, 3),
        "zeroScore": round(zero_score, 3),
        "medianScore": round(med_score, 3),
        "lowConfidence": low_conf,
    }


def draw_overlay(im, selected_buildings, roads, out_path, summary_text):
    w, h = im.size
    px0 = int(round((ROI_X0 - X_MIN) / W_M * w))
    px1 = int(round((ROI_X1 - X_MIN) / W_M * w))
    py0 = int(round((ROI_Z0 - Z_MIN) / D_M * h))
    py1 = int(round((ROI_Z1 - Z_MIN) / D_M * h))
    crop = im.crop((px0, py0, px1, py1)).resize((OVERLAY_SIZE_PX, OVERLAY_SIZE_PX), Image.Resampling.BILINEAR)
    dr = ImageDraw.Draw(crop)

    def xz_to_ov(x, z):
        ox = (x - ROI_X0) / (ROI_X1 - ROI_X0) * OVERLAY_SIZE_PX
        oy = (z - ROI_Z0) / (ROI_Z1 - ROI_Z0) * OVERLAY_SIZE_PX
        return (ox, oy)

    # 도로: 파랑
    for r in roads:
        rpts = r.get("pts") or []
        if len(rpts) < 2:
            continue
        for i in range(len(rpts) - 1):
            x0, z0 = float(rpts[i][0]), float(rpts[i][1])
            x1, z1 = float(rpts[i + 1][0]), float(rpts[i + 1][1])
            if max(x0, x1) < ROI_X0 or min(x0, x1) > ROI_X1 or max(z0, z1) < ROI_Z0 or min(z0, z1) > ROI_Z1:
                continue
            dr.line([xz_to_ov(x0, z0), xz_to_ov(x1, z1)], fill=(30, 100, 255), width=2)

    # 병원 건물 윤곽: 빨강
    for b in selected_buildings:
        plan = b.get("plan") or []
        if len(plan) < 3:
            continue
        poly = [xz_to_ov(float(x), float(z)) for x, z in plan]
        dr.polygon(poly, outline=(255, 25, 25), width=3)

    # 상단 범례 막대
    dr.rectangle([0, 0, OVERLAY_SIZE_PX, 28], fill=(15, 18, 24))
    dr.text((10, 8), summary_text, fill=(245, 245, 245))

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    crop.save(out_path)


def analyze_layer(layer_key, std, buildings, years_map, vectors, map_file=None, overlay_out=None):
    img_path = map_file or os.path.join(BASE_DIR, "viewer", "assets", "maps", std["fileName"])
    if not os.path.exists(img_path):
        raise FileNotFoundError(f"지도 그림 없음: {img_path}")

    year = int(layer_key[:4])
    era = int(std["assignedEra"])
    grade = std["accuracyGrade"]
    limit_m = float(std["maxCheckPointRmsM"])
    is_ortho = bool(std.get("isOrtho", False))
    road_key = std["roadKey"]
    roads = vectors.get(ROAD_KEY_TO_VECTOR_FIELD.get(road_key, "roads"), [])

    map_sha256 = ms.sha256_file(img_path)
    im = Image.open(img_path).convert("RGB")
    w, h = im.size

    # DT 계산용 ROI+여유 자르기 -> 2.0 px/m (0.5 m/px)
    cx0, cx1 = ROI_X0 - PAD_M, ROI_X1 + PAD_M
    cz0, cz1 = ROI_Z0 - PAD_M, ROI_Z1 + PAD_M
    px0 = int(round((cx0 - X_MIN) / W_M * w))
    px1 = int(round((cx1 - X_MIN) / W_M * w))
    py0 = int(round((cz0 - Z_MIN) / D_M * h))
    py1 = int(round((cz1 - Z_MIN) / D_M * h))
    crop = im.crop((px0, py0, px1, py1))
    tw = int(round((cx1 - cx0) * WORK_PX_PER_M))
    th = int(round((cz1 - cz0) * WORK_PX_PER_M))
    if crop.size != (tw, th):
        crop = crop.resize((tw, th), Image.Resampling.BILINEAR)
    rgb = np.asarray(crop, dtype=np.float32)

    dts_road = build_oriented_dt(rgb, WORK_PX_PER_M, is_ortho=is_ortho, n_bins=N_ORIENT_BINS, max_dist_m=ROAD_MAX_DT_M)
    dts_bldg = [np.minimum(d, np.float32(BLDG_MAX_DT_M)) for d in dts_road]

    # 1) 병원 건물 선정 및 전체 한 덩어리 ±40m 옮김 G 탐색
    selected = select_hospital_buildings(buildings, years_map, year, era)
    bldg_pts_map = {}
    bldg_pts_list = []
    for b in selected:
        pts = sample_polygon_oriented(b["plan"], step_m=1.0, n_bins=N_ORIENT_BINS)
        bldg_pts_map[b["id"]] = pts
        bldg_pts_list.append(pts)

    group_res = search_group_shift(
        dts_bldg, bldg_pts_list, cx0, cz0, WORK_PX_PER_M,
        radius_m=GROUP_SHIFT_MAX_M, step_m=STEP_M, max_dt_m=BLDG_MAX_DT_M,
    )
    gdx, gdz = group_res["dxM"], group_res["dzM"]

    # 2) 건물마다 G 중심으로 ±6m 안에서 다시 탐색 (어긋난 거리는 원위치에서 G 포함 전체 길이)
    bldg_results = []
    for b in selected:
        bid = b["id"]
        pts = bldg_pts_map[bid]
        loc = search_shift_window(
            dts_bldg, pts, cx0, cz0, WORK_PX_PER_M,
            center_dx=gdx, center_dz=gdz, radius_m=LOCAL_SHIFT_MAX_M, step_m=STEP_M, max_dt_m=BLDG_MAX_DT_M,
        )
        bldg_results.append({
            "id": bid,
            "nameKo": b.get("name") or bid,
            "dxM": loc["dxM"],
            "dzM": loc["dzM"],
            "offsetM": loc["offsetM"],
            "lowConfidence": loc["lowConfidence"],
        })

    # RMS / Max (신뢰 가능한 건물 우선, 없으면 전체)
    reliable = [r["offsetM"] for r in bldg_results if not r["lowConfidence"]]
    offs_for_stat = reliable if reliable else [r["offsetM"] for r in bldg_results]
    if offs_for_stat:
        hosp_rms = round(math.sqrt(sum(v * v for v in offs_for_stat) / len(offs_for_stat)), 2)
        hosp_max = round(max(offs_for_stat), 2)
    else:
        hosp_rms = None
        hosp_max = None

    # 3) 도로 선 전체 ±40m 탐색
    road_pts = sample_roads_oriented(roads, step_m=2.0, n_bins=N_ORIENT_BINS)
    road_res = search_shift_window(
        dts_road, road_pts, cx0, cz0, WORK_PX_PER_M,
        center_dx=0.0, center_dz=0.0, radius_m=ROAD_SHIFT_MAX_M, step_m=STEP_M, max_dt_m=ROAD_MAX_DT_M,
    )

    # 4) 겹침 그림 저장
    if overlay_out is not None:
        ov_abs = overlay_out
        ov_rel = os.path.relpath(ov_abs, BASE_DIR) if os.path.abspath(ov_abs).startswith(BASE_DIR) else ov_abs
    elif map_file is not None:
        ov_abs = None
        ov_rel = None
    else:
        ov_rel = os.path.join("out", "map_overlay", f"{layer_key}.png")
        ov_abs = os.path.join(BASE_DIR, ov_rel)

    if ov_abs is not None:
        summary_text = (
            f"{layer_key} ({year}, Grade {grade}, limit {limit_m:.1f}m) | "
            f"G=({gdx:+.1f},{gdz:+.1f}) {group_res['offsetM']:.2f}m | "
            f"hospRMS={hosp_rms}m max={hosp_max}m ({len(reliable)}/{len(bldg_results)}) | "
            f"road={road_res['offsetM']:.2f}m (lowConf={road_res['lowConfidence']}) | Red=Model Blue=Road"
        )
        draw_overlay(im, selected, roads, ov_abs, summary_text)

    return {
        "mapSha256": map_sha256,
        "year": year,
        "grade": grade,
        "limitM": limit_m,
        "selectedBuildingIds": [b["id"] for b in selected],
        "groupShiftM": {
            "dxM": group_res["dxM"],
            "dzM": group_res["dzM"],
            "offsetM": group_res["offsetM"],
            "lowConfidence": group_res["lowConfidence"],
        },
        "buildings": bldg_results,
        "hospitalRmsM": hosp_rms,
        "hospitalMaxM": hosp_max,
        "roadDxM": road_res["dxM"],
        "roadDzM": road_res["dzM"],
        "roadOffsetM": road_res["offsetM"],
        "roadLowConfidence": road_res["lowConfidence"],
        "overlayImage": ov_rel,
    }


def main():
    t0 = time.time()
    ap = argparse.ArgumentParser(description="배경지도 병원 건물·도로 겹침 그림 및 어긋난 거리 측정")
    ap.add_argument("--layer", help="특정 지도 키만 실행 (예: 1936_parcel)")
    ap.add_argument("--map-file", help="대체 지도 그림 경로로 시험 (--layer와 함께 사용)")
    ap.add_argument("--overlay-out", help="겹침 그림 저장 경로 직접 지정")
    ap.add_argument(
        "--out",
        default=os.path.join(BASE_DIR, "viewer", "data", "map_hospital_offsets.json"),
        help="결과 JSON 저장 경로",
    )
    args = ap.parse_args()

    if args.map_file and not args.layer:
        ap.error("--map-file 은 --layer 와 함께 지정해야 합니다.")

    if args.layer:
        if args.layer not in ms.MAP_LAYER_STANDARDS:
            ap.error(f"알 수 없는 지도 키: {args.layer}")
        target_layers = [args.layer]
    else:
        target_layers = [
            k for k in ms.ORDERED_MAP_LAYERS
            if ms.MAP_LAYER_STANDARDS[k].get("hasHospitalDrawn")
        ]

    with open(os.path.join(BASE_DIR, "viewer", "data", "buildings.json"), "r", encoding="utf-8") as f:
        buildings = json.load(f)
    years_map = load_building_years(os.path.join(BASE_DIR, "viewer", "data", "building_years.csv"))
    with open(os.path.join(BASE_DIR, "viewer", "data", "vectors.json"), "r", encoding="utf-8") as f:
        vectors = json.load(f)

    layers_out = {}
    for key in target_layers:
        std = ms.MAP_LAYER_STANDARDS[key]
        t_layer = time.time()
        res = analyze_layer(
            key,
            std,
            buildings,
            years_map,
            vectors,
            map_file=args.map_file,
            overlay_out=args.overlay_out,
        )
        layers_out[key] = res
        dt_s = time.time() - t_layer
        g = res["groupShiftM"]
        print(
            f"[{key:14s}] year={res['year']} grade={res['grade']}(<={res['limitM']:.1f}m) "
            f"G=({g['dxM']:+5.1f},{g['dzM']:+5.1f})={g['offsetM']:5.2f}m "
            f"hospRMS={res['hospitalRmsM']}m hospMax={res['hospitalMaxM']}m "
            f"(n={len(res['buildings'])}, lowConf={sum(1 for b in res['buildings'] if b['lowConfidence'])}) "
            f"road={res['roadOffsetM']:5.2f}m(lowConf={res['roadLowConfidence']}) [{dt_s:.2f}s]"
        )

    doc = {
        "generatedBy": "scripts/check_map_overlay.py",
        "layers": layers_out,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    elapsed = time.time() - t0
    print(f"저장 완료: {args.out} ({len(layers_out)}종, 총 {elapsed:.2f}s)")


if __name__ == "__main__":
    main()
