#!/usr/bin/env python3
"""1:600 총독부의원 지형도의 등고선으로 땅 높이 격자와 판의 테두리를 만드는 함수. export_layer_svgs.py 가 불러 쓴다."""
import json
import math
import pathlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.tri import Triangulation, LinearTriInterpolator, CubicTriInterpolator
from matplotlib.path import Path

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT_DIR = pathlib.Path(__file__).resolve().parent

# 모형 베이스 영역 (뷰어 좌표: X=동+, Z=남+, 본관 중심=(0,0))
X_MIN, X_MAX = -102.0, 102.0   # 204 m
Z_MIN, Z_MAX = -27.0, 139.0    # 166 m
GRID_STEP = 0.5                # 0.5 m 고밀도 격자

DATUM_SHAKU = 146.4
DATUM_VIEWER_M = 52.25
SHAKU_M = 10.0 / 33.0          # 1척 = 0.303030... m
STEP_SHAKU = 2.0               # 1:600 원도 등고선 간격: 2척 = 0.606060... m
STEP_M = STEP_SHAKU * SHAKU_M

# 2척 간격 기본 층 목록 (원도 짝수 척 기준)
LAYER_SHAKUS = list(range(98, 175, 2))
BASE_BOTTOM_SHAKU = 96


def shaku_to_m(sh):
    return DATUM_VIEWER_M + (float(sh) - DATUM_SHAKU) * SHAKU_M


def gaussian_smooth_2d(arr, sigma=1.6):
    """순수 numpy 분리형 2D 가우시안 스무딩 (scipy 불필요)."""
    radius = int(math.ceil(3.0 * sigma))
    x = np.arange(-radius, radius + 1, dtype=float)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    k /= k.sum()
    # pad reflect
    tmp = np.pad(arr, ((0, 0), (radius, radius)), mode="edge")
    out = np.zeros_like(arr)
    for i, w in enumerate(k):
        out += w * tmp[:, i:i + arr.shape[1]]
    tmp2 = np.pad(out, ((radius, radius), (0, 0)), mode="edge")
    out2 = np.zeros_like(arr)
    for i, w in enumerate(k):
        out2 += w * tmp2[i:i + arr.shape[0], :]
    return out2


def rdp_simplify(pts, eps=0.22):
    """Ramer-Douglas-Peucker 폴리라인 단순화 (닫힌 루프 보존)."""
    if len(pts) <= 4:
        return pts
    closed = np.allclose(pts[0], pts[-1], atol=1e-6)
    work = pts[:-1] if closed else pts

    def _rdp(arr):
        if len(arr) <= 2:
            return arr
        a, b = arr[0], arr[-1]
        ab = b - a
        ab_len2 = float(ab[0] ** 2 + ab[1] ** 2)
        if ab_len2 < 1e-12:
            dists = np.hypot(arr[:, 0] - a[0], arr[:, 1] - a[1])
        else:
            t = np.clip(((arr[:, 0] - a[0]) * ab[0] + (arr[:, 1] - a[1]) * ab[1]) / ab_len2, 0.0, 1.0)
            proj_x = a[0] + t * ab[0]
            proj_y = a[1] + t * ab[1]
            dists = np.hypot(arr[:, 0] - proj_x, arr[:, 1] - proj_y)
        idx = int(np.argmax(dists))
        if dists[idx] > eps:
            left = _rdp(arr[:idx + 1])
            right = _rdp(arr[idx:])
            return np.vstack([left[:-1], right])
        return np.vstack([a, b])

    if closed:
        # 가장 먼 두 점으로 나눠 양쪽 모두 단순화
        d0 = np.hypot(work[:, 0] - work[0, 0], work[:, 1] - work[0, 1])
        far = int(np.argmax(d0))
        if far == 0 or far == len(work) - 1:
            res = _rdp(work)
        else:
            p1 = _rdp(work[:far + 1])
            p2 = _rdp(np.vstack([work[far:], work[0:1]]))
            res = np.vstack([p1[:-1], p2[:-1]])
        return np.vstack([res, res[0:1]])
    return _rdp(work)


def poly_area(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]))


def build_height_grid(with_lab=True, fill=None, cubic_bound=0.45, smooth_sigma=0.75):
    c = json.loads((ROOT / "scripts/terrain_sources/contour_1600_hires.json").read_text(encoding="utf-8"))
    xs, zs, hs = [], [], []
    # 박스 바깥 충분한 마진에서 점 수집
    for k, arr in c["points"].items():
        sh = float(k)
        for x, z in arr:
            if X_MIN - 80 <= x <= X_MAX + 80 and Z_MIN - 80 <= z <= Z_MAX + 80:
                xs.append(x)
                zs.append(z)
                hs.append(sh)

    # 146.4척 본관 대지 평탄부(plateau) 및 병리연구실(pathology_lab_1919) 대지 패드 반영
    poly = np.array(c["plateau"]["polygon"], dtype=float)
    ppath = Path(poly)
    pads_data = json.loads((ROOT / "scripts/terrain_sources/building_pads_1600.json").read_text(encoding="utf-8"))
    path_pad_poly = None
    for p in pads_data.get("pads", []):
        if with_lab and p.get("id") == "pathology_lab_1919":
            path_pad_poly = np.array(p["polygon"], dtype=float)
            break
    path_pad_path = Path(path_pad_poly) if path_pad_poly is not None else None

    px = np.arange(-80.0, 90.0, 3.5)
    pz = np.arange(-145.0, 32.0, 3.5)
    PXX, PZZ = np.meshgrid(px, pz)
    pgrid = np.column_stack([PXX.ravel(), PZZ.ravel()])
    inside = ppath.contains_points(pgrid)
    if path_pad_path is not None:
        inside = inside | path_pad_path.contains_points(pgrid)
    raw_xy = np.column_stack([xs, zs])
    for gx, gz in pgrid[inside]:
        d2 = np.min((raw_xy[:, 0] - gx) ** 2 + (raw_xy[:, 1] - gz) ** 2)
        if d2 > 6.25:  # 기존 등고선 점에서 2.5m 이상 떨어진 평지 내부만 보강
            xs.append(float(gx))
            zs.append(float(gz))
            hs.append(float(c["plateau"]["shaku"]))

    # 1:600 지형도에 등고선이 없는 곳(fill 이 참인 곳)은 뷰어의 1908년 땅으로 채운다
    if fill is not None:
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import terrain_loader as tl
        dem = tl.load_dem(year=1908)
        base = np.column_stack([xs, zs])
        for fx in np.arange(X_MIN - 16, X_MAX + 17, 8.0):
            for fz in np.arange(Z_MIN - 16, Z_MAX + 17, 8.0):
                if fill(fx, fz) and np.min(np.hypot(base[:, 0] - fx, base[:, 1] - fz)) > 14:
                    xs.append(float(fx)); zs.append(float(fz))
                    hs.append(DATUM_SHAKU + (float(tl.sample_dem(dem, fx, fz)) - DATUM_VIEWER_M) / SHAKU_M)

    tri = Triangulation(xs, zs)
    gx = np.arange(X_MIN, X_MAX + 1e-9, GRID_STEP)
    gz = np.arange(Z_MIN, Z_MAX + 1e-9, GRID_STEP)
    GX, GZ = np.meshgrid(gx, gz)

    SH_lin = np.array(LinearTriInterpolator(tri, hs)(GX, GZ), dtype=float)
    assert not np.isnan(SH_lin).any(), "NaN found in interpolated grid"
    if cubic_bound and cubic_bound > 0:
        SH_cub = np.array(CubicTriInterpolator(tri, hs, kind="geom")(GX, GZ), dtype=float)
        SH_raw = np.where(np.isnan(SH_cub), SH_lin, np.clip(SH_cub, SH_lin - cubic_bound, SH_lin + cubic_bound))
    else:
        SH_raw = SH_lin

    # 병리연구실 대지 패드(1:600 도면 대지 평지 52.25m = 146.4척) 평탄화
    if path_pad_path is not None:
        in_path_pad = path_pad_path.contains_points(np.column_stack([GX.ravel(), GZ.ravel()])).reshape(GX.shape)
        SH_raw = np.where(in_path_pad, float(c["plateau"]["shaku"]), SH_raw)

    # 원도 등고선 곡선을 살리면서 격자 계단만 줄이는 약한 스무딩
    SH = gaussian_smooth_2d(SH_raw, sigma=smooth_sigma) if smooth_sigma > 0 else SH_raw.copy()
    # 본관 대지 평탄부(146.4척)가 스무딩으로 146척 아래로 꺼지거나 148척 위로 튀지 않도록 유지
    in_plat = ppath.contains_points(np.column_stack([GX.ravel(), GZ.ravel()])).reshape(GX.shape)
    if path_pad_path is not None:
        in_plat = in_plat | in_path_pad
    SH = np.where(in_plat & (SH_lin >= 145.5), np.clip(SH, 146.2, 147.6), SH)
    return gx, gz, GX, GZ, SH_raw, SH


def extract_layer_loops(gx, gz, SH):
    """각 4척 층마다 SH >= level 인 영역의 닫힌 경계 루프(외곽+홀)를 추출한다.

    모형 박스 경계 바깥 1셀을 0으로 패딩해 contour를 돌리면,
    경계에 잘리는 모든 등고선이 직사각형 베이스 테두리를 따라 정확히 닫힌 루프로 생성된다.
    """
    nz, nx = SH.shape
    # 바깥 1셀 패딩 (좌표는 경계선 바깥 아주 미세한 1e-4m 로 두어 테두리에 정확히 밀착)
    eps_b = 1e-3
    px = np.concatenate([[gx[0] - eps_b], gx, [gx[-1] + eps_b]])
    pz = np.concatenate([[gz[0] - eps_b], gz, [gz[-1] + eps_b]])
    PX, PZ = np.meshgrid(px, pz)

    layers = []
    fig, ax = plt.subplots()
    for idx, lv in enumerate(LAYER_SHAKUS):
        # 106척은 모형 전체 바닥판 (최소 높이가 108척 이상이므로 전체 직사각형 1장)
        if lv == LAYER_SHAKUS[0] and float(SH.min()) >= lv:
            loop = [
                [round(X_MIN, 3), round(Z_MIN, 3)],
                [round(X_MAX, 3), round(Z_MIN, 3)],
                [round(X_MAX, 3), round(Z_MAX, 3)],
                [round(X_MIN, 3), round(Z_MAX, 3)],
            ]
            layers.append({
                "index": idx,
                "shaku": lv,
                "z_bottom_m": round(shaku_to_m(lv - STEP_SHAKU), 4),
                "z_top_m": round(shaku_to_m(lv), 4),
                "thickness_m": round(STEP_M, 4),
                "loops": [loop],
                "total_area_m2": round((X_MAX - X_MIN) * (Z_MAX - Z_MIN), 1),
            })
            continue

        padded = np.full((nz + 2, nx + 2), lv - 10.0, dtype=float)
        padded[1:-1, 1:-1] = SH
        cs = ax.contour(PX, PZ, padded, levels=[float(lv)])
        raw_segs = cs.allsegs[0] if len(cs.allsegs) > 0 else []
        loops = []
        total_area = 0.0
        for seg in raw_segs:
            if len(seg) < 4:
                continue
            # 경계 클램핑
            seg = np.array(seg, dtype=float)
            seg[:, 0] = np.clip(seg[:, 0], X_MIN, X_MAX)
            seg[:, 1] = np.clip(seg[:, 1], Z_MIN, Z_MAX)
            if not np.allclose(seg[0], seg[-1], atol=1e-4):
                seg = np.vstack([seg, seg[0:1]])
            simp = rdp_simplify(seg, eps=0.22)
            if len(simp) < 4:
                continue
            area = abs(poly_area(simp))
            # 모형에서 너무 작은 점(면적 4 m^2 미만, 축척 1:500 기준 4mm 미만 잡음) 제거
            if area < 4.0:
                continue
            # 마지막 닫힘 중복점 제거 (Blender cyclic spline용)
            pts_list = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in simp[:-1]]
            if len(pts_list) >= 3:
                loops.append(pts_list)
                total_area += area
        layers.append({
            "index": idx,
            "shaku": lv,
            "z_bottom_m": round(shaku_to_m(lv - STEP_SHAKU), 4),
            "z_top_m": round(shaku_to_m(lv), 4),
            "thickness_m": round(STEP_M, 4),
            "loops": loops,
            "total_area_m2": round(total_area, 1),
        })
    plt.close(fig)
    return layers
