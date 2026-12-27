#!/usr/bin/env python3
"""격자 보간·블렌딩·경계 테이퍼·웅덩이 제거 공용 솔버 모듈."""
import heapq
import math
import numpy as np
from matplotlib.path import Path
from matplotlib.tri import Triangulation, LinearTriInterpolator
from .source_tracker import CRITERIA, ZONES, SourceTracker

SITE_BOUNDS = (-225.0, 280.0, -405.0, 348.0)


def build_zone_masks(XX, ZZ):
    x0, x1, z0, z1 = SITE_BOUNDS
    in_site = (XX >= x0) & (XX <= x1) & (ZZ >= z0) & (ZZ <= z1)
    m_main = in_site & (XX >= -32.0) & (XX <= 32.0) & (ZZ >= -24.0) & (ZZ <= 36.0)
    m_ward = in_site & (~m_main) & (XX >= -48.0) & (XX <= 48.0) & (ZZ >= -162.0) & (ZZ <= -24.0)
    m_knol = in_site & (XX >= -72.0) & (XX <= -34.0) & (ZZ >= 100.0) & (ZZ <= 140.0)
    m_outp = in_site & (~m_main) & (~m_knol) & (XX >= -100.0) & (XX <= -18.0) & (ZZ >= 12.0) & (ZZ <= 99.0)
    m_fore = in_site & (~m_main) & (~m_outp) & (~m_knol) & (XX >= -36.0) & (XX <= 70.0) & (ZZ >= 34.0) & (ZZ <= 200.0)
    m_nhil = in_site & (~m_ward) & (XX >= -140.0) & (XX <= 80.0) & (ZZ >= -300.0) & (ZZ <= -162.0)
    m_othr = in_site & (~(m_main | m_ward | m_outp | m_fore | m_knol | m_nhil))
    return in_site, {
        "본관 터": m_main,
        "북쪽 병동 터": m_ward,
        "남서쪽 외래본관 터": m_outp,
        "남쪽 앞마당·진입로·둑": m_fore,
        "남서쪽 둔덕": m_knol,
        "북쪽 언덕": m_nhil,
        "그 밖의 병원 터": m_othr,
    }


def sample_grid(G, x, z, x_min, z_min, step):
    nz, nx = G.shape
    fx = (x - x_min) / step
    fz = (z - z_min) / step
    ix = int(np.clip(np.floor(fx), 0, nx - 2))
    iz = int(np.clip(np.floor(fz), 0, nz - 2))
    dx, dz = fx - ix, fz - iz
    return float(
        (1.0 - dx) * (1.0 - dz) * G[iz, ix]
        + dx * (1.0 - dz) * G[iz, ix + 1]
        + (1.0 - dx) * dz * G[iz + 1, ix]
        + dx * dz * G[iz + 1, ix + 1]
    )


def densify_poly(pts_xyz, spacing=4.0):
    out = []
    for i in range(len(pts_xyz) - 1):
        p0 = np.array(pts_xyz[i], dtype=float)
        p1 = np.array(pts_xyz[i + 1], dtype=float)
        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        n = max(1, int(math.ceil(dist / spacing)))
        for k in range(n):
            out.append(p0 + (k / n) * (p1 - p0))
    out.append(np.array(pts_xyz[-1], dtype=float))
    return out


def gauss2d(arr, sigma=0.75):
    rad = max(1, int(math.ceil(3.0 * sigma)))
    kx = np.arange(-rad, rad + 1, dtype=float)
    kern = np.exp(-0.5 * (kx / sigma) ** 2)
    kern /= kern.sum()
    tmp = np.apply_along_axis(lambda v: np.convolve(np.pad(v, rad, mode="edge"), kern, mode="valid"), 1, arr)
    return np.apply_along_axis(lambda v: np.convolve(np.pad(v, rad, mode="edge"), kern, mode="valid"), 0, tmp)


def triangulate_on_grid(ctrl_pts, XX, ZZ, fallback_grid, max_edge_m=None, blend_m=0.0):
    """점을 삼각형으로 이어 격자 칸의 높이를 구하고, 삼각형 밖인 칸에는 fallback_grid 값을 둔다.

    max_edge_m 을 넘기면 가장 긴 변이 그보다 긴 삼각형은 쓰지 않고, 그 안의 칸에도 fallback_grid 값을 둔다.
    blend_m 을 함께 넘기면 그 칸들의 fallback_grid 값에, 남은 삼각형의 가장 가까운 칸에서 구한 높이와
    fallback_grid 의 차이를 더한다(더하는 양은 blend_m 거리까지 서서히 0 으로 줄인다). max_edge_m 을 넘기지 않으면 삼각형의 크기를 가리지 않는다.
    """
    arr = np.array(ctrl_pts, dtype=float)
    keep = []
    for i in range(len(arr)):
        if not keep or np.min(np.sum((arr[keep, :2] - arr[i, :2]) ** 2, axis=1)) >= 0.4:
            keep.append(i)
    arr = arr[keep]
    rng = np.random.default_rng(42)
    tri = Triangulation(
        arr[:, 0] + rng.uniform(-1e-3, 1e-3, len(arr)),
        arr[:, 1] + rng.uniform(-1e-3, 1e-3, len(arr)),
    )
    in_long = None
    if max_edge_m is not None:
        tx, tz = tri.x[tri.triangles], tri.y[tri.triangles]
        longest = np.max(np.hypot(tx - np.roll(tx, -1, axis=1), tz - np.roll(tz, -1, axis=1)), axis=1)
        too_long = longest > float(max_edge_m)
        if np.any(too_long):
            cell_tri = tri.get_trifinder()(XX, ZZ)
            in_long = (cell_tri >= 0) & too_long[cell_tri]
            tri.set_mask(too_long)
    interp = LinearTriInterpolator(tri, arr[:, 2])
    ma = interp(XX, ZZ)
    empty = np.ma.getmaskarray(ma)
    out = np.where(empty, fallback_grid, np.asarray(ma, dtype=float))
    if in_long is not None and blend_m > 0.0 and np.any(~empty):
        fx, fz, gap = XX[~empty], ZZ[~empty], (out - fallback_grid)[~empty]
        for iz, ix in zip(*np.where(in_long & empty)):
            d2 = (fx - XX[iz, ix]) ** 2 + (fz - ZZ[iz, ix]) ** 2
            k = int(np.argmin(d2))
            dist = math.sqrt(float(d2[k]))
            if dist < blend_m:
                out[iz, ix] += (0.5 + 0.5 * math.cos(math.pi * dist / blend_m)) * gap[k]
    return out


def poly_blend_weights(poly_pts, XX, ZZ, x_min, z_min, step, skirt_m):
    nz, nx = XX.shape
    arr = np.array(poly_pts, dtype=float)
    x0, x1 = arr[:, 0].min() - skirt_m - 5.0, arr[:, 0].max() + skirt_m + 5.0
    z0, z1 = arr[:, 1].min() - skirt_m - 5.0, arr[:, 1].max() + skirt_m + 5.0
    ix0 = max(0, int(np.floor((x0 - x_min) / step)))
    ix1 = min(nx - 1, int(np.ceil((x1 - x_min) / step)))
    iz0 = max(0, int(np.floor((z0 - z_min) / step)))
    iz1 = min(nz - 1, int(np.ceil((z1 - z_min) / step)))
    subX, subZ = XX[iz0:iz1 + 1, ix0:ix1 + 1], ZZ[iz0:iz1 + 1, ix0:ix1 + 1]
    pts = np.column_stack([subX.ravel(), subZ.ravel()])
    inside = Path(arr).contains_points(pts).reshape(subX.shape)
    if skirt_m <= 0.0:
        w_sub = inside.astype(float)
    else:
        eb = []
        for i in range(len(arr)):
            a, b = arr[i], arr[(i + 1) % len(arr)]
            n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / 2.0)))
            for t in np.linspace(0.0, 1.0, n, endpoint=False):
                eb.append(a + t * (b - a))
        eb = np.array(eb)
        dist = np.sqrt(np.min((pts[:, 0:1] - eb[None, :, 0]) ** 2 + (pts[:, 1:2] - eb[None, :, 1]) ** 2, axis=1)).reshape(subX.shape)
        dist = np.where(inside, 0.0, dist)
        w_sub = np.where(dist >= skirt_m, 0.0, 0.5 + 0.5 * np.cos(np.pi * dist / skirt_m))
    W = np.zeros((nz, nx), dtype=float)
    W[iz0:iz1 + 1, ix0:ix1 + 1] = w_sub
    return W


def blend_poly(H, poly_pts, target_val, XX, ZZ, x_min, z_min, step, skirt_m=20.0, protect_mask=None):
    W = poly_blend_weights(poly_pts, XX, ZZ, x_min, z_min, step, skirt_m)
    if protect_mask is not None:
        W = np.where(protect_mask, 0.0, W)
    T = target_val if isinstance(target_val, np.ndarray) else np.full_like(H, float(target_val))
    H_new = W * T + (1.0 - W) * H
    affected = W > 0.02
    H[:] = H_new
    return affected


def taper_to_site_boundary(H, H_now, XX, ZZ, margin_m=28.0, north_margin_m=62.0):
    """in_site 안쪽 경계 링에서 H가 H_now로 코사인 수렴하도록 테이퍼하고 북쪽 경계 안쪽 급비탈을 완화한다."""
    x0, x1, z0, z1 = SITE_BOUNDS
    # 북쪽 능선(x <= 115)에서는 1:600 60m 능선과 2023 48.3m 바탕의 11.5m 차이를 완만히 수렴시키기 위해 62m 폭 적용
    # 동북 경모궁지(x >= 165)는 기존 28m 폭을 유지해 발굴 유구(ex2014a) 보존
    t_nx = np.clip((XX - 115.0) / 50.0, 0.0, 1.0)
    north_w_m = north_margin_m * (1.0 - t_nx) + float(margin_m) * t_nx

    t_w = np.clip((XX - x0) / float(margin_m), 0.0, 1.0)
    t_e = np.clip((x1 - XX) / float(margin_m), 0.0, 1.0)
    t_s = np.clip((z1 - ZZ) / float(margin_m), 0.0, 1.0)
    t_n = np.clip((ZZ - z0) / north_w_m, 0.0, 1.0)
    t = np.minimum(np.minimum(t_w, t_e), np.minimum(t_n, t_s))
    w = 0.5 - 0.5 * np.cos(np.pi * t)
    in_site = (XX >= x0) & (XX <= x1) & (ZZ >= z0) & (ZZ <= z1)
    w = np.where((~in_site) | (t <= 0.0), 0.0, w)
    H[:] = w * H + (1.0 - w) * H_now

    # 테이퍼 링 안쪽(특히 북쪽 경계 z <= -340) 5m 인접 단차가 2.35m를 넘지 않도록 반복 완화
    ring_relax = in_site & (t < 1.0)
    if np.any(ring_relax):
        nz, nx = H.shape
        for _ in range(16):
            changed = False
            # z 방향(남북) 이웃 단차 상한 완화
            dz_now = np.abs(H_now[1:, :] - H_now[:-1, :])
            dz_lim = np.maximum(2.30, dz_now + 1.80)
            dz_cur = H[1:, :] - H[:-1, :]
            active_z = ring_relax[1:, :] | ring_relax[:-1, :]
            over_z = active_z & (np.abs(dz_cur) > dz_lim)
            if np.any(over_z):
                changed = True
                excess = np.sign(dz_cur) * (np.abs(dz_cur) - dz_lim)
                # 바깥(고정) 셀이 아닌 쪽만 당겨 경계 고정을 유지
                m_top = over_z & ring_relax[:-1, :]
                m_bot = over_z & ring_relax[1:, :]
                both = m_top & m_bot
                H[:-1, :][both] += 0.5 * excess[both]
                H[1:, :][both] -= 0.5 * excess[both]
                only_top = m_top & (~m_bot)
                H[:-1, :][only_top] += excess[only_top]
                only_bot = m_bot & (~m_top)
                H[1:, :][only_bot] -= excess[only_bot]

            # x 방향(동서) 이웃 단차 상한 완화
            dx_now = np.abs(H_now[:, 1:] - H_now[:, :-1])
            dx_lim = np.maximum(2.30, dx_now + 1.80)
            dx_cur = H[:, 1:] - H[:, :-1]
            active_x = ring_relax[:, 1:] | ring_relax[:, :-1]
            over_x = active_x & (np.abs(dx_cur) > dx_lim)
            if np.any(over_x):
                changed = True
                excess = np.sign(dx_cur) * (np.abs(dx_cur) - dx_lim)
                m_l = over_x & ring_relax[:, :-1]
                m_r = over_x & ring_relax[:, 1:]
                both = m_l & m_r
                H[:, :-1][both] += 0.5 * excess[both]
                H[:, 1:][both] -= 0.5 * excess[both]
                only_l = m_l & (~m_r)
                H[:, :-1][only_l] += excess[only_l]
                only_r = m_r & (~m_l)
                H[:, 1:][only_r] -= excess[only_r]

            if not changed:
                break
        H[:] = np.where(in_site, H, H_now)
    return H


def _priority_flood_filled(G):
    nz, nx = G.shape
    h = G.ravel().tolist()
    filled = [None] * (nx * nz)
    vis = [False] * (nx * nz)
    pq = []
    for iz in range(nz):
        for ix in range(nx):
            if iz in (0, nz - 1) or ix in (0, nx - 1):
                ci = iz * nx + ix
                filled[ci] = h[ci]
                vis[ci] = True
                heapq.heappush(pq, (h[ci], ci))
    while pq:
        v, ci = heapq.heappop(pq)
        iz, ix = divmod(ci, nx)
        for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nix, niz = ix + dx, iz + dz
            if 0 <= nix < nx and 0 <= niz < nz and not vis[niz * nx + nix]:
                nci = niz * nx + nix
                vis[nci] = True
                filled[nci] = max(v, h[nci])
                heapq.heappush(pq, (filled[nci], nci))
    return np.array(filled, dtype=float).reshape(nz, nx)


def breach_sinks_in_patch(H, H_now, in_site, max_depth_m=0.85, depth_now_cache=None):
    """Priority-Flood로 in_site 내부 패치 기인 닫힌 웅덩이(변경 칸 + 이웃 상승으로 깊이가 커진 미변경 칸 포함)를 메운다."""
    depth_now = depth_now_cache if depth_now_cache is not None else (_priority_flood_filled(H_now) - H_now)
    filled_arr = _priority_flood_filled(H)
    depth = filled_arr - H
    changed_cell = np.abs(H - H_now) > 0.01
    induced_sink = (~changed_cell) & (depth_now <= 1.0) & (depth > max_depth_m) & (depth > depth_now + 0.05)
    lift_mask = in_site & ((changed_cell & (depth > max_depth_m)) | induced_sink)
    if np.any(lift_mask):
        H[lift_mask] = filled_arr[lift_mask] - max_depth_m
    return lift_mask


__all__ = [
    "CRITERIA",
    "SITE_BOUNDS",
    "SourceTracker",
    "ZONES",
    "blend_poly",
    "breach_sinks_in_patch",
    "build_zone_masks",
    "densify_poly",
    "gauss2d",
    "poly_blend_weights",
    "sample_grid",
    "taper_to_site_boundary",
    "triangulate_on_grid",
]
