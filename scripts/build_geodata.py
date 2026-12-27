#!/usr/bin/env python3
"""
Georeference Terrarium z=15 DEM, archival maps (1908-1968), 1913 1:600 cadastral mosaic,
modern OSM overlay, contour lines, and hillshade into viewer/data and viewer/assets/maps.
"""

import argparse
import json
import math
import os
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFilter

Image.MAX_IMAGE_PIXELS = None

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.join(BASE, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(BASE, "scripts"))
import map_standards as ms
EXT = f"{BASE}/sources/external_maps/files"  # 옛 경로(2026-12-10 자료정리_20261210으로 옮김)
ORG = f"{BASE}/자료정리_20261210"
MAIN_REPO_FALLBACK = "/Users/hosan_korea/Work/projects/youtube/daehan_uiwon"


def src(name):
    """자료정리_20261210 및 sources/external_maps/files에서 원본 자료 파일을 이름으로 찾는다."""
    import glob as _glob
    for direct in (os.path.join(EXT, name), os.path.join(MAIN_REPO_FALLBACK, "sources/external_maps/files", name)):
        if os.path.exists(direct):
            return direct
    for org_root in (ORG, f"{MAIN_REPO_FALLBACK}/자료정리_20261210"):
        hits = _glob.glob(f"{org_root}/*/{name}")
        if hits:
            return hits[0]
    import originals
    if p := originals.locate(name):
        return p
    raise FileNotFoundError(f"드라이브 원본 목록, 자료정리_20261210 또는 sources/external_maps/files에 없음: {name}")
SCRATCH = f"{BASE}/out/map_verify"
OUT_MAPS = f"{BASE}/viewer/assets/maps"
OUT_DATA = f"{BASE}/viewer/data"
os.makedirs(OUT_MAPS, exist_ok=True)
os.makedirs(OUT_DATA, exist_ok=True)
os.makedirs(SCRATCH, exist_ok=True)

ORIGIN_LON = 126.99896374999999
ORIGIN_LAT = 37.57843846666667
M_PER_LON = 111320.0 * math.cos(math.radians(ORIGIN_LAT))
M_PER_LAT = 110940.0

X_MIN, X_MAX = -480.0, 1120.0   # 1600 m (Changgyeonggung -> Naksan)
Z_MIN, Z_MAX = -440.0, 440.0    # 880 m  (Sungkyunkwan edge -> Jongno 4-5ga/Wonnam)
W_M = X_MAX - X_MIN             # 1600.0
D_M = Z_MAX - Z_MIN             # 880.0

TEX_W, TEX_H = 3200, 1760       # 0.50 m/px (2.0 px/m)
DEM_NX, DEM_NZ = 321, 177       # 5.0 m vertex spacing


def lonlat_to_xz(lon, lat):
    return (lon - ORIGIN_LON) * M_PER_LON, -(lat - ORIGIN_LAT) * M_PER_LAT


def xz_to_lonlat(x, z):
    return ORIGIN_LON + x / M_PER_LON, ORIGIN_LAT - z / M_PER_LAT


def xz_to_tex(x, z, w=TEX_W, h=TEX_H):
    return (x - X_MIN) / W_M * w, (z - Z_MIN) / D_M * h


def find_perspective_coeffs(dst_pts, src_pts):
    """Least-squares projective transform mapping (dx, dy) -> (sx, sy)."""
    matrix = []
    rhs = []
    for (x, y), (u, v) in zip(dst_pts, src_pts):
        matrix.append([x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y])
        rhs.append(u)
        matrix.append([0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y])
        rhs.append(v)
    n = len(matrix)
    A = [[sum(matrix[r][i] * matrix[r][j] for r in range(n)) for j in range(8)] for i in range(8)]
    B = [sum(matrix[r][i] * rhs[r] for r in range(n)) for i in range(8)]
    M = [A[i] + [B[i]] for i in range(8)]
    for i in range(8):
        piv = max(range(i, 8), key=lambda r: abs(M[r][i]))
        M[i], M[piv] = M[piv], M[i]
        for r in range(i + 1, 8):
            f = M[r][i] / M[i][i]
            for c in range(i, 9):
                M[r][c] -= f * M[i][c]
    res = [0.0] * 8
    for i in range(7, -1, -1):
        res[i] = (M[i][8] - sum(M[i][j] * res[j] for j in range(i + 1, 8))) / M[i][i]
    return res


def find_similarity_coeffs(dst_pts, src_pts):
    """Conformal 2D similarity (dx, dy) -> (sx, sy): zero shear distortion!"""
    # sx = a*x - b*y + tx, sy = b*x + a*y + ty
    M = [[0.0] * 5 for _ in range(4)]
    for (x, y), (u, v) in zip(dst_pts, src_pts):
        rows = [
            ([x, -y, 1.0, 0.0], u),
            ([y, x, 0.0, 1.0], v),
        ]
        for rvec, val in rows:
            for i in range(4):
                M[i][4] += rvec[i] * val
                for j in range(4):
                    M[i][j] += rvec[i] * rvec[j]
    for i in range(4):
        piv = max(range(i, 4), key=lambda r: abs(M[r][i]))
        M[i], M[piv] = M[piv], M[i]
        for r in range(i + 1, 4):
            f = M[r][i] / M[i][i]
            for c in range(i, 5):
                M[r][c] -= f * M[i][c]
    sol = [0.0] * 4
    for i in range(3, -1, -1):
        sol[i] = (M[i][4] - sum(M[i][j] * sol[j] for j in range(i + 1, 4))) / M[i][i]
    a, b, tx, ty = sol
    return (a, -b, tx, b, a, ty)


def find_affine_coeffs(dst_pts, src_pts):
    S = [[0.0] * 3 for _ in range(3)]
    Bu = [0.0] * 3
    Bv = [0.0] * 3
    for (x, y), (u, v) in zip(dst_pts, src_pts):
        vec = [x, y, 1.0]
        for i in range(3):
            Bu[i] += vec[i] * u
            Bv[i] += vec[i] * v
            for j in range(3):
                S[i][j] += vec[i] * vec[j]

    def solve3(A, b):
        M = [row[:] + [val] for row, val in zip(A, b)]
        for i in range(3):
            piv = max(range(i, 3), key=lambda r: abs(M[r][i]))
            M[i], M[piv] = M[piv], M[i]
            for r in range(i + 1, 3):
                f = M[r][i] / M[i][i]
                for c in range(i, 4):
                    M[r][c] -= f * M[i][c]
        out = [0.0] * 3
        for i in range(2, -1, -1):
            out[i] = (M[i][3] - sum(M[i][j] * out[j] for j in range(i + 1, 3))) / M[i][i]
        return out

    cu = solve3(S, Bu)
    cv = solve3(S, Bv)
    return (cu[0], cu[1], cu[2], cv[0], cv[1], cv[2])


def apply_proj(coeffs, x, y):
    a, b, c, d, e, f, g, h = coeffs
    den = g * x + h * y + 1.0
    return (a * x + b * y + c) / den, (d * x + e * y + f) / den


def _solve_linear(A, b):
    n = len(b)
    M = [A[i][:] + [b[i]] for i in range(n)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(M[r][i]))
        M[i], M[piv] = M[piv], M[i]
        for r in range(i + 1, n):
            f = M[r][i] / M[i][i]
            for c in range(i, n + 1):
                M[r][c] -= f * M[i][c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    return x


def _tps_u(r2):
    return 0.0 if r2 <= 1e-18 else r2 * math.log(r2)


def fit_tps(dst_pts, src_pts, reg=0.015, norm_scale=600.0):
    """Regularized Thin-Plate Spline mapping (dx, dy) -> (sx, sy)."""
    n = len(dst_pts)
    cx = sum(p[0] for p in dst_pts) / n
    cy = sum(p[1] for p in dst_pts) / n
    nd = [((p[0] - cx) / norm_scale, (p[1] - cy) / norm_scale) for p in dst_pts]
    m = n + 3
    A = [[0.0] * m for _ in range(m)]
    for i in range(n):
        xi, yi = nd[i]
        A[i][i] = reg
        for j in range(i + 1, n):
            xj, yj = nd[j]
            k = _tps_u((xi - xj) ** 2 + (yi - yj) ** 2)
            A[i][j] = A[j][i] = k
        A[i][n] = A[n][i] = 1.0
        A[i][n + 1] = A[n + 1][i] = xi
        A[i][n + 2] = A[n + 2][i] = yi
    bu = [p[0] for p in src_pts] + [0.0, 0.0, 0.0]
    bv = [p[1] for p in src_pts] + [0.0, 0.0, 0.0]
    return {
        "nd": nd, "cx": cx, "cy": cy, "s": norm_scale,
        "wu": _solve_linear(A, bu), "wv": _solve_linear(A, bv),
    }


def eval_tps(model, x, y):
    nx = (x - model["cx"]) / model["s"]
    ny = (y - model["cy"]) / model["s"]
    nd = model["nd"]
    wu, wv = model["wu"], model["wv"]
    n = len(nd)
    u = wu[n] + wu[n + 1] * nx + wu[n + 2] * ny
    v = wv[n] + wv[n + 1] * nx + wv[n + 2] * ny
    for i in range(n):
        xi, yi = nd[i]
        k = _tps_u((nx - xi) ** 2 + (ny - yi) ** 2)
        u += wu[i] * k
        v += wv[i] * k
    return u, v


def warp_tps_mesh(im, model, out_w=TEX_W, out_h=TEX_H, gx=80, gy=44):
    """C-accelerated piecewise-quad TPS warp via Pillow Image.Transform.MESH."""
    grid = [
        [eval_tps(model, i * out_w / gx, j * out_h / gy) for i in range(gx + 1)]
        for j in range(gy + 1)
    ]
    mesh = []
    for j in range(gy):
        y0 = int(round(j * out_h / gy))
        y1 = int(round((j + 1) * out_h / gy))
        for i in range(gx):
            x0 = int(round(i * out_w / gx))
            x1 = int(round((i + 1) * out_w / gx))
            tl, tr = grid[j][i], grid[j][i + 1]
            br, bl = grid[j + 1][i + 1], grid[j + 1][i]
            # PIL MESH quad order: (NW, SW, SE, NE)
            mesh.append(((x0, y0, x1, y1), (tl[0], tl[1], bl[0], bl[1], br[0], br[1], tr[0], tr[1])))
    return im.transform((out_w, out_h), Image.Transform.MESH, mesh, resample=Image.Resampling.BICUBIC)


def load_terrarium_512():
    grid = [[0.0] * 512 for _ in range(512)]
    for ty_i, ty in enumerate([12687, 12688]):
        for tx_i, tx in enumerate([27943, 27944]):
            p = src(f"terrarium_z15_{tx}_{ty}.png")
            im = Image.open(p).convert("RGB")
            px = im.load()
            for y in range(256):
                for x in range(256):
                    r, g, b = px[x, y]
                    grid[ty_i * 256 + y][tx_i * 256 + x] = (r * 256.0 + g + b / 256.0) - 32768.0
    return grid


def sample_terrarium(grid, lon, lat):
    n = 32768.0
    gx = ((lon + 180.0) / 360.0 * n - 27943.0) * 256.0 - 0.5
    lat_rad = math.radians(lat)
    gy = ((1.0 - math.log(math.tan(lat_rad) + 1.0 / math.cos(lat_rad)) / math.pi) / 2.0 * n - 12687.0) * 256.0 - 0.5
    x0 = max(0, min(510, int(math.floor(gx))))
    y0 = max(0, min(510, int(math.floor(gy))))
    fx = max(0.0, min(1.0, gx - x0))
    fy = max(0.0, min(1.0, gy - y0))
    e00, e10 = grid[y0][x0], grid[y0][x0 + 1]
    e01, e11 = grid[y0 + 1][x0], grid[y0 + 1][x0 + 1]
    return (e00 * (1 - fx) + e10 * fx) * (1 - fy) + (e01 * (1 - fx) + e11 * fx) * fy


def build_dem_and_contours():
    print("Building 5m DEM grid, hillshade, contours, and modern OSM map...")
    raw_grid = load_terrarium_512()
    raw_h = []
    for iz in range(DEM_NZ):
        z = Z_MIN + iz * (D_M / (DEM_NZ - 1))
        row = []
        for ix in range(DEM_NX):
            x = X_MIN + ix * (W_M / (DEM_NX - 1))
            lon, lat = xz_to_lonlat(x, z)
            row.append(sample_terrarium(raw_grid, lon, lat))
        raw_h.append(row)

    kern = [[1, 2, 1], [2, 4, 2], [1, 2, 1]]
    dem = [[0.0] * DEM_NX for _ in range(DEM_NZ)]
    for iz in range(DEM_NZ):
        for ix in range(DEM_NX):
            s = w = 0.0
            for dz in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    nz = max(0, min(DEM_NZ - 1, iz + dz))
                    nx = max(0, min(DEM_NX - 1, ix + dx))
                    kw = kern[dz + 1][dx + 1]
                    s += raw_h[nz][nx] * kw
                    w += kw
            dem[iz][ix] = round(s / w, 2)

    flat = [v for row in dem for v in row]
    elev_min, elev_max = min(flat), max(flat)
    daehan_iz = int(round((0.0 - Z_MIN) / 5.0))
    daehan_ix = int(round((0.0 - X_MIN) / 5.0))
    print(f"  DEM {DEM_NX}x{DEM_NZ}: min={elev_min:.2f}m, max={elev_max:.2f}m, Daehan={dem[daehan_iz][daehan_ix]:.2f}m")

    with open(f"{OUT_DATA}/dem_grid.json", "w") as f:
        json.dump({
            "origin_lonlat": [ORIGIN_LON, ORIGIN_LAT],
            "bounds_m": {"x_min": X_MIN, "x_max": X_MAX, "z_min": Z_MIN, "z_max": Z_MAX},
            "nx": DEM_NX,
            "nz": DEM_NZ,
            "step_m": 5.0,
            "elev_min_m": elev_min,
            "elev_max_m": elev_max,
            "daehan_elev_m": dem[daehan_iz][daehan_ix],
            "heights": flat,
        }, f, separators=(",", ":"))

    hs_w, hs_h = 1600, 880
    hs_img = Image.new("RGB", (hs_w, hs_h), (242, 236, 224))
    cont_img = Image.new("RGBA", (hs_w, hs_h), (0, 0, 0, 0))
    hs_px, ct_px = hs_img.load(), cont_img.load()

    ebuf = [[0.0] * hs_w for _ in range(hs_h)]
    for y in range(hs_h):
        fz = y / (hs_h - 1) * (DEM_NZ - 1)
        z0 = min(DEM_NZ - 2, int(fz))
        tz = fz - z0
        r0, r1 = dem[z0], dem[z0 + 1]
        erow = ebuf[y]
        for x in range(hs_w):
            fx = x / (hs_w - 1) * (DEM_NX - 1)
            x0 = min(DEM_NX - 2, int(fx))
            tx = fx - x0
            erow[x] = (r0[x0] * (1 - tx) + r0[x0 + 1] * tx) * (1 - tz) + (r1[x0] * (1 - tx) + r1[x0 + 1] * tx) * tz

    sx, sy, sz = -0.5, 0.72, -0.48
    norm_s = math.sqrt(sx*sx + sy*sy + sz*sz)
    sx, sy, sz = sx/norm_s, sy/norm_s, sz/norm_s

    for y in range(1, hs_h - 1):
        er, er_u, er_d = ebuf[y], ebuf[y - 1], ebuf[y + 1]
        for x in range(1, hs_w - 1):
            e = er[x]
            dx = (er[x + 1] - er[x - 1]) * 0.5
            dz = (er_d[x] - er_u[x]) * 0.5
            inv_n = 1.0 / math.sqrt(dx*dx + 1.0 + dz*dz)
            ndotl = max(0.0, (-dx*sx + sy - dz*sz) * inv_n)
            t_elev = max(0.0, min(1.0, (e - 24.0) / 95.0))
            shade = 0.78 + 0.28 * ndotl
            hs_px[x, y] = (
                int(max(0, min(255, (238 - 30 * t_elev) * shade))),
                int(max(0, min(255, (231 - 24 * t_elev) * shade))),
                int(max(0, min(255, (214 - 46 * t_elev) * shade))),
            )
            e_right, e_down = er[x + 1], er_d[x]
            b10 = math.floor(e / 10.0)
            if math.floor(e_right / 10.0) != b10 or math.floor(e_down / 10.0) != b10:
                ct_px[x, y] = (88, 52, 24, 235)
            else:
                b2 = math.floor(e / 2.5)
                if math.floor(e_right / 2.5) != b2 or math.floor(e_down / 2.5) != b2:
                    ct_px[x, y] = (128, 92, 58, 125)

    hs_up = hs_img.resize((TEX_W, TEX_H), Image.Resampling.BILINEAR)
    cont_up = cont_img.resize((TEX_W, TEX_H), Image.Resampling.BILINEAR)
    hs_up.save(f"{OUT_MAPS}/base_hillshade.jpg", quality=88)
    cont_up.save(f"{OUT_MAPS}/overlay_contours.png")

    with open(f"{BASE}/sources/osm_yeongeon.json") as f:
        osm = json.load(f)
    nodes = {e["id"]: (e["lon"], e["lat"]) for e in osm["elements"] if e["type"] == "node"}

    osm_img = hs_up.copy()
    dr = ImageDraw.Draw(osm_img, "RGBA")

    for w in osm["elements"]:
        if w["type"] != "way":
            continue
        t = w.get("tags", {})
        pts = [xz_to_tex(*lonlat_to_xz(*nodes[nid])) for nid in w["nodes"] if nid in nodes]
        if len(pts) < 3:
            continue
        if t.get("natural") == "water":
            dr.polygon(pts, fill=(138, 178, 198, 210), outline=(85, 130, 155, 255))
        elif t.get("leisure") == "park" or t.get("landuse") in ("forest", "grass", "meadow"):
            dr.polygon(pts, fill=(176, 196, 152, 85))

    for w in osm["elements"]:
        if w["type"] != "way":
            continue
        t = w.get("tags", {})
        hw = t.get("highway")
        if not hw:
            continue
        pts = [xz_to_tex(*lonlat_to_xz(*nodes[nid])) for nid in w["nodes"] if nid in nodes]
        if len(pts) < 2:
            continue
        if hw in ("primary", "trunk"):
            dr.line(pts, fill=(224, 194, 138, 235), width=22)
            dr.line(pts, fill=(170, 138, 86, 190), width=2)
        elif hw in ("primary_link", "secondary", "tertiary"):
            dr.line(pts, fill=(235, 216, 178, 220), width=13)
        elif hw in ("residential", "unclassified", "service"):
            dr.line(pts, fill=(248, 244, 234, 200), width=6)
        elif hw in ("footway", "path", "steps"):
            dr.line(pts, fill=(185, 165, 135, 130), width=3)

    osm_img = Image.alpha_composite(osm_img.convert("RGBA"), cont_up).convert("RGB")
    osm_img.save(f"{OUT_MAPS}/map_present_osm.jpg", quality=88)
    print("  Saved hillshade, contours overlay, and modern OSM map.")
    return dem, osm, nodes


def _convex_hull_indices(pts):
    """Return set of indices on the 2D convex hull of pts (excludes strictly interior points)."""
    n = len(pts)
    if n <= 3:
        return set(range(n))
    indexed = sorted(enumerate(pts), key=lambda t: (t[1][0], t[1][1]))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for idx, p in indexed:
        while len(lower) >= 2 and cross(lower[-2][1], lower[-1][1], p) <= 1e-6:
            lower.pop()
        lower.append((idx, p))
    upper = []
    for idx, p in reversed(indexed):
        while len(upper) >= 2 and cross(upper[-2][1], upper[-1][1], p) <= 1e-6:
            upper.pop()
        upper.append((idx, p))
    return {idx for idx, _ in (lower[:-1] + upper[:-1])}


def _inverse_tps_eval(dst_pts, src_pts):
    """원도 화소 -> 그림 화소의 박막 스플라인을 뉴턴법으로 되풀어 그림 화소 -> 원도 화소 식을 돌려준다."""
    fwd = fit_tps(src_pts, dst_pts, reg=0.0, norm_scale=600.0)
    start = fit_tps(dst_pts, src_pts, reg=0.0, norm_scale=600.0)

    def eval_fn(dx, dy):
        u, v = eval_tps(start, dx, dy)
        for _ in range(12):
            fx, fy = eval_tps(fwd, u, v)
            ex, ey = dx - fx, dy - fy
            if abs(ex) < 1e-7 and abs(ey) < 1e-7:
                break
            ux, uy = eval_tps(fwd, u + 0.5, v)
            vx, vy = eval_tps(fwd, u, v + 0.5)
            a, c, b, d = (ux - fx) * 2, (uy - fy) * 2, (vx - fx) * 2, (vy - fy) * 2
            det = a * d - b * c
            u, v = u + (d * ex - b * ey) / det, v + (a * ey - c * ex) / det
        return u, v

    return eval_fn


def warp_fn_mesh(im, eval_fn, out_w=TEX_W, out_h=TEX_H, gx=160, gy=88):
    """그림 화소 -> 원도 화소 식으로 그림을 편다(칸마다 네 모서리)."""
    grid = [[eval_fn(round(i * out_w / gx), round(j * out_h / gy)) for i in range(gx + 1)] for j in range(gy + 1)]
    mesh = []
    for j in range(gy):
        for i in range(gx):
            tl, tr, br, bl = grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]
            box = (round(i * out_w / gx), round(j * out_h / gy), round((i + 1) * out_w / gx), round((j + 1) * out_h / gy))
            mesh.append((box, (*tl, *bl, *br, *tr)))
    return im.transform((out_w, out_h), Image.Transform.MESH, mesh, resample=Image.Resampling.BICUBIC)


def _fit_eval_fn(dst_pts, src_pts, mode="perspective", tps_reg=0.0):
    tps_model = None
    pil_mode, pil_data = None, None
    if mode == "tps":
        tps_model = fit_tps(dst_pts, src_pts, reg=tps_reg, norm_scale=600.0)
        eval_fn = lambda dx, dy: eval_tps(tps_model, dx, dy)
        coeffs = tps_model
    elif mode == "tps_qgis":
        # QGIS 지리참조자·gdalwarp의 박막 스플라인과 같은 식: 원도 화소 -> 좌표로 스플라인을 만들고 그 식을 되푼다. 평활 값은 넣지 않는다
        eval_fn = _inverse_tps_eval(dst_pts, src_pts)
        coeffs = None
    elif mode == "similarity":
        coeffs6 = find_similarity_coeffs(dst_pts, src_pts)
        coeffs = (*coeffs6, 0.0, 0.0)
        pil_mode, pil_data = Image.Transform.AFFINE, coeffs6
        eval_fn = lambda dx, dy: apply_proj(coeffs, dx, dy)
    elif mode == "affine":
        coeffs6 = find_affine_coeffs(dst_pts, src_pts)
        coeffs = (*coeffs6, 0.0, 0.0)
        pil_mode, pil_data = Image.Transform.AFFINE, coeffs6
        eval_fn = lambda dx, dy: apply_proj(coeffs, dx, dy)
    else:
        coeffs = find_perspective_coeffs(dst_pts, src_pts)
        pil_mode, pil_data = Image.Transform.PERSPECTIVE, coeffs
        eval_fn = lambda dx, dy: apply_proj(coeffs, dx, dy)
    return eval_fn, coeffs, tps_model, pil_mode, pil_data


def compute_warp_metrics(name, gcps, mode="perspective", tps_reg=0.0, check_pts=None):
    dst_pts = [xz_to_tex(x, z) for x, z, _, _, _ in gcps]
    src_pts = [(u, v) for _, _, u, v, _ in gcps]
    eval_fn, _, _, _, _ = _fit_eval_fn(dst_pts, src_pts, mode=mode, tps_reg=tps_reg)

    errs_m = []
    px_scales = []
    for (x, z, u, v, lbl), (dx, dy) in zip(gcps, dst_pts):
        pu, pv = eval_fn(dx, dy)
        pu_x, pv_x = eval_fn(dx + 2.0, dy)
        px_per_m = max(0.05, math.hypot(pu_x - pu, pv_x - pv))
        px_scales.append(px_per_m)
        err_px = math.hypot(pu - u, pv - v)
        errs_m.append((lbl, round(err_px, 1), round(err_px / px_per_m, 2)))

    max_em = round(max(e[2] for e in errs_m), 2)
    rms_em = round(math.sqrt(sum(e[2] ** 2 for e in errs_m) / len(errs_m)), 2)

    hull_idx = _convex_hull_indices(dst_pts) if mode in ("tps", "tps_qgis") else set()
    loo_interior = []
    loo_all = []
    min_pts_needed = 4 if mode == "perspective" else (3 if mode in ("tps", "tps_qgis", "affine") else 2)
    if len(gcps) - 1 >= min_pts_needed:
        for i, ((x, z, u, v, lbl), (dx, dy)) in enumerate(zip(gcps, dst_pts)):
            sub_dst = dst_pts[:i] + dst_pts[i + 1:]
            sub_src = src_pts[:i] + src_pts[i + 1:]
            sub_eval, _, _, _, _ = _fit_eval_fn(sub_dst, sub_src, mode=mode, tps_reg=tps_reg)
            pu, pv = sub_eval(dx, dy)
            em = round(math.hypot(pu - u, pv - v) / px_scales[i], 2)
            on_hull = i in hull_idx
            loo_all.append({"label": lbl, "errM": em, "isHullBoundary": on_hull})
            if not on_hull:
                loo_interior.append({"label": lbl, "errM": em})

    int_rms = round(math.sqrt(sum(d["errM"] ** 2 for d in loo_interior) / len(loo_interior)), 2) if loo_interior else None
    int_max = round(max(d["errM"] for d in loo_interior), 2) if loo_interior else None
    all_rms = round(math.sqrt(sum(d["errM"] ** 2 for d in loo_all) / len(loo_all)), 2) if loo_all else None

    chk_details = []
    for (cx, cz, cu, cv, clbl) in (check_pts or []):
        cdx, cdy = xz_to_tex(cx, cz)
        pu, pv = eval_fn(cdx, cdy)
        pu_x, pv_x = eval_fn(cdx + 2.0, cdy)
        px_per_m = max(0.05, math.hypot(pu_x - pu, pv_x - pv))
        chk_details.append({"label": clbl, "errM": round(math.hypot(pu - cu, pv - cv) / px_per_m, 2)})
    chk_rms = round(math.sqrt(sum(d["errM"] ** 2 for d in chk_details) / len(chk_details)), 2) if chk_details else None

    return {
        "layerKey": name,
        "mode": mode,
        "gcpCount": len(gcps),
        "gcpResidualRmsM": rms_em,
        "gcpResidualMaxM": max_em,
        "interiorLooCount": len(loo_interior),
        "interiorLooRmsM": int_rms,
        "interiorLooMaxM": int_max,
        "interiorLooPoints": loo_interior,
        "allLooRmsM": all_rms,
        "checkPointCount": len(chk_details),
        "checkPointRmsM": chk_rms,
        "checkPoints": chk_details,
    }


def build_warp(name, src_path, gcps, out_filename, valid_src_rect=None, base_parchment=None, mode="perspective", tps_reg=0.0, check_pts=None, feather_px=0, out_size=(TEX_W, TEX_H), quality=88):
    out_w, out_h = out_size
    dst_pts = [xz_to_tex(x, z, w=out_w, h=out_h) for x, z, _, _, _ in gcps]
    src_pts = [(u, v) for _, _, u, v, _ in gcps]
    eval_fn, coeffs, tps_model, pil_mode, pil_data = _fit_eval_fn(dst_pts, src_pts, mode=mode, tps_reg=tps_reg)

    dst_px_per_m = out_w / W_M
    errs_m = []
    for (x, z, u, v, lbl), (dx, dy) in zip(gcps, dst_pts):
        pu, pv = eval_fn(dx, dy)
        pu_x, pv_x = eval_fn(dx + dst_px_per_m, dy)
        px_per_m = max(0.05, math.hypot(pu_x - pu, pv_x - pv))
        err_px = math.hypot(pu - u, pv - v)
        errs_m.append((lbl, round(err_px, 1), round(err_px / px_per_m, 2)))

    im = Image.open(src_path).convert("RGBA")
    if valid_src_rect:
        x0, y0, x1, y1 = valid_src_rect
        mask = Image.new("L", im.size, 0)
        pad = int(feather_px) if feather_px > 0 else 0
        ImageDraw.Draw(mask).rectangle([(x0 + pad, y0 + pad), (x1 - pad, y1 - pad)], fill=255)
        if pad > 0:
            mask = mask.filter(ImageFilter.GaussianBlur(radius=pad * 0.65))
        im.putalpha(mask)

    if mode == "tps":
        warped = warp_tps_mesh(im, tps_model, out_w, out_h, gx=80, gy=44)
    else:
        warped = im.transform((out_w, out_h), pil_mode, pil_data, resample=Image.Resampling.BICUBIC)
    if base_parchment is not None:
        bg_rgba = base_parchment.convert("RGBA")
        if bg_rgba.size != (out_w, out_h):
            bg_rgba = bg_rgba.resize((out_w, out_h), Image.Resampling.BICUBIC)
        comp = Image.alpha_composite(bg_rgba, warped).convert("RGB")
    else:
        comp = warped.convert("RGB")

    comp.save(f"{OUT_MAPS}/{out_filename}", quality=quality)
    metrics = compute_warp_metrics(name, gcps, mode=mode, tps_reg=tps_reg, check_pts=check_pts)
    print(
        f"  [{name}] ({mode}, {out_w}x{out_h}) 기준점 잔차 RMS={metrics['gcpResidualRmsM']:.2f}m max={metrics['gcpResidualMaxM']:.2f}m | "
        f"독립 검증점({metrics['checkPointCount']}점) RMS={metrics['checkPointRmsM']}m | "
        f"내부 LOO({metrics['interiorLooCount']}점) RMS={metrics['interiorLooRmsM']}m"
    )
    return comp, coeffs, errs_m, metrics


def verify_overlay(img, osm, nodes, out_name):
    vis = img.copy().convert("RGB")
    vw, vh = vis.size
    dr = ImageDraw.Draw(vis)
    for w in osm["elements"]:
        if w["type"] == "way":
            t = w.get("tags", {})
            pts = [xz_to_tex(*lonlat_to_xz(*nodes[nid]), w=vw, h=vh) for nid in w["nodes"] if nid in nodes]
            if t.get("highway") in ("primary", "primary_link") and len(pts) >= 2:
                dr.line(pts, fill=(0, 225, 255), width=3)
            elif t.get("name") in ("대한의원", "의학박물관", "홍화문", "창경궁 선인문", "함춘문", "의과대학행정관", "예술가의 집", "서울대학교 치과병원"):
                if len(pts) >= 3:
                    dr.polygon(pts, outline=(255, 30, 30), width=4)
    vis.thumbnail((1600, 900))
    vis.save(f"{SCRATCH}/{out_name}", quality=88)


MOSAIC_1913_PPM = 8.0
TEX_1913_SIZE = (6400, 3520)


def mosaic_1913(ppm=MOSAIC_1913_PPM):
    import numpy as np
    print(f"  Building 1913 1:600 cadastral mosaic from 7 NAK sheets (ppm={ppm})...")
    sheet_defs = [
        ("nak_1913_cad_yeongeon_14.jpg", 199500, 199750, 453000, 453200, (451, 361), (4524, 352), (460, 3643), (4533, 3633)),
        ("nak_1913_cad_yeongeon_15.jpg", 199500, 199750, 452800, 453000, (451, 460), (4530, 449), (462, 3741), (4542, 3730)),
        ("nak_1913_cad_yeongeon_09.jpg", 199750, 200000, 453000, 453200, (490, 471), (4566, 469), (486, 3754), (4560, 3752)),
        ("nak_1913_cad_yeongeon_10.jpg", 199750, 200000, 452800, 453000, (490, 461), (4567, 468), (484, 3746), (4562, 3753)),
        ("nak_1913_cad_yeongeon_11.jpg", 199750, 200000, 452600, 452800, (476, 485), (4552, 497), (460, 3769), (4542, 3777)),
        ("nak_1913_cad_yeongeon_03.jpg", 200000, 200250, 453000, 453200, (428, 445), (4263, 445), (428, 3535), (4263, 3535)),
        ("nak_1913_cad_yeongeon_04.jpg", 200000, 200250, 452800, 453000, (462, 431), (4312, 453), (448, 3533), (4295, 3550)),
    ]
    mw, mh = int(round(750 * ppm)), int(round(600 * ppm))
    mosaic = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
    for fn, E0, E1, N0, N1, tl, tr, bl, br in sheet_defs:
        im = Image.open(src(f"{fn}")).convert("L")
        x0 = int(round((E0 - 199500.0) * ppm))
        y0 = int(round((453200.0 - N1) * ppm))
        x1 = int(round((E1 - 199500.0) * ppm))
        y1 = int(round((453200.0 - N0) * ppm))
        pw, ph = x1 - x0, y1 - y0
        local_dst = [(0.0, 0.0), (float(pw), 0.0), (0.0, float(ph)), (float(pw), float(ph))]
        coeffs = find_perspective_coeffs(local_dst, [tl, tr, bl, br])
        patch_l = im.transform((pw, ph), Image.Transform.PERSPECTIVE, coeffs, resample=Image.Resampling.BICUBIC)
        # Preserve thin cadastral ink lines and Hanja parcel labels across downsampling
        patch_min = patch_l.filter(ImageFilter.MinFilter(3))
        v_raw = np.asarray(patch_l, dtype=np.float32)
        v_min = np.asarray(patch_min, dtype=np.float32)
        v = np.where(v_raw < 236.0, 0.72 * v_raw + 0.28 * v_min, v_raw)

        rgba = np.empty((ph, pw, 4), dtype=np.uint8)
        ink_mask = v < 205.0
        # Ink (< 205): high-contrast warm charcoal ink, fully opaque (alpha=255)
        t_ink = np.clip(v / 205.0, 0.0, 1.0)
        c_ink = np.clip(16.0 + (t_ink ** 1.55) * 142.0, 16.0, 158.0)
        # Paper (>= 205): smooth transition into warm opaque hanji paper (alpha=236) to suppress 1922 contours
        t_pap = np.clip((v - 205.0) / 30.0, 0.0, 1.0)
        r_pap = 166.0 + (244.0 - 166.0) * t_pap
        g_pap = 161.0 + (237.0 - 161.0) * t_pap
        b_pap = 152.0 + (219.0 - 152.0) * t_pap
        a_pap = 255.0 + (236.0 - 255.0) * t_pap

        rgba[..., 0] = np.where(ink_mask, np.clip(c_ink + 8.0, 0, 255), r_pap).astype(np.uint8)
        rgba[..., 1] = np.where(ink_mask, np.clip(c_ink + 3.0, 0, 255), g_pap).astype(np.uint8)
        rgba[..., 2] = np.where(ink_mask, np.clip(c_ink - 4.0, 0, 255), b_pap).astype(np.uint8)
        rgba[..., 3] = np.where(ink_mask, 255, a_pap).astype(np.uint8)
        mosaic.paste(Image.fromarray(rgba, mode="RGBA"), (x0, y0))
    out_p = f"{SCRATCH}/1913_bessel_mosaic.png"
    mosaic.save(out_p)
    return out_p


# 1913 지적원도(도엽을 도곽 좌표대로 이어 붙인 8화소/m 그림: u=(E-199500)*8, v=(453400-N)*8)를 뷰어에 놓는 식.
# 정합 실무기준 1절 후보 1(눈금 식): 도곽 좌표를 베셀-1841 중부원점(동경 127°00′10.405″)에서 국내 7변수
# (-115.80, 474.99, 674.11, 1.16, -2.31, -1.63, 6.43)로 바꾼 뒤, 아래 맞춤점 16곳의 평균 차(동 0.00 m, 북 0.71 m)만큼 평행이동했다.
# 앞 판의 3변수(-146.43, 507.89, 681.46)로 놓은 자리보다 동쪽 3.0 m, 북쪽 7.7 m다(2026-12-26, out/refit_1913_20261226/보고.md).
# 이 표를 쓰는 곳: 아래 get_map_gcp_specs·get_standard_map_gcp_specs, map_builders/era2_3_maps.py, build_houses_1913.py
CADASTRAL_1913_SHEET_PTS = [
    ( -338.57,  -495.64,     0.0,     0.0, "13호 북서 도곽점(E199500·N453400)"),
    (  410.75,  -495.64,  6000.0,     0.0, "02호 북동 도곽점(E200250·N453400)"),
    ( -338.57,  -295.83,     0.0,  1600.0, "14호 북서 도곽점(E199500·N453200)"),
    (  410.75,  -295.82,  6000.0,  1600.0, "03호 북동 도곽점(E200250·N453200)"),
    ( -338.57,   103.81,     0.0,  4800.0, "15호 남서 도곽점(E199500·N452800)"),
    (  410.75,   103.82,  6000.0,  4800.0, "04호 남동 도곽점(E200250·N452800)"),
    (  -88.80,   -96.00,  2000.0,  3200.0, "09·10·14·15호 중앙 교차 도곽점(E199750·N453000)"),
    (  160.97,   303.64,  4000.0,  6400.0, "11호 남동 도곽점(E200000·N452600)"),
]
# 평행이동 양을 정한 맞춤점: 지금의 지적도(네이버 지적편집도)에 그대로 남아 있는 경계 모서리. (x, z, u, v, 설명)
CADASTRAL_1913_SHIFT_PTS = [
    ( -106.70,  -415.15,  1857.7,   641.0, "창경궁로 북쪽 동 경계선(점선)의 꺾임"),
    ( -126.20,  -397.15,  1698.3,   783.9, "창경궁로와 북쪽 갈림길의 동 경계선 접속부(월근문 북동쪽)"),
    (  -93.65,  -308.50,  1952.6,  1502.5, "병원 터 북쪽 경계선의 서쪽 모서리"),
    (   67.65,  -311.55,  3246.1,  1484.9, "영희전 북쪽 경계선의 꺾임"),
    (  152.85,  -328.65,  3931.5,  1339.6, "영희전 북동쪽 길 모서리의 필지 모서리"),
    ( -211.85,   -13.30,  1016.5,  3863.9, "창경궁 앞 길 서쪽 선의 꺾임(홍화문 남쪽 행각 끝)"),
    (  198.10,  -117.35,  4302.7,  3031.9, "연건동 51번지 북쪽 모서리(병원 터 동쪽 경계)"),
    (  125.75,   -66.60,  3724.1,  3436.7, "연건동 111번지 북쪽 모서리(본관 동쪽 병원 터 경계)"),
    (  115.95,   -27.95,  3642.9,  3747.0, "연건동 113번지 남서쪽 돌출부 모서리(본관 동쪽 병원 터 경계)"),
    (  190.85,    42.25,  4238.2,  4300.7, "연건동 122번지 남쪽 모서리(병원 터 경계)"),
    (  173.60,    89.70,  4102.1,  4683.4, "병원 터 남동쪽 경계의 꺾임"),
    (    7.45,   224.40,  2768.9,  5760.0, "원남동·연건동 경계의 꺾임"),
    (   87.90,   295.05,  3414.6,  6325.7, "연건동 남쪽 끝 경계의 꺾임"),
    (  151.40,   265.05,  3921.9,  6082.7, "연건동 남동쪽 경계의 꺾임"),
    (  -84.50,   192.45,  2034.6,  5513.8, "원남동 북쪽 경계의 꺾임"),
    (  293.05,     5.45,  5063.7,  4020.8, "대학천 동 경계선의 꺾임(공업전습소 서쪽)"),
]
# 맞춤에 넣지 않은 검증점(같은 자료에서 읽음)
CADASTRAL_1913_CHECK_PTS = [
    ( -114.70,  -483.30,  1788.8,    99.3, "숭사동 196번지 북서 모서리"),
    (  -84.20,  -481.05,  2035.0,   119.7, "숭사동 196번지 북쪽 경계의 꺾임"),
    (  -16.80,  -316.55,  2573.1,  1442.5, "병원 터 북쪽 경계선 가운데 꺾임(영희전 북서쪽)"),
    (   80.00,  -300.45,  3341.8,  1571.8, "영희전 북쪽 경계선의 남쪽 꺾임"),
    (  141.85,  -336.50,  3843.5,  1279.2, "숭사동 129번지 동쪽 모서리"),
    ( -224.30,  -296.15,   908.8,  1601.4, "창경궁로 동 경계선의 꺾임(월근문 남쪽)"),
    (  153.75,   -75.95,  3950.7,  3359.4, "연건동 58번지 북쪽 모서리(병원 터 동쪽 경계)"),
    (  126.10,   -26.55,  3723.3,  3759.4, "연건동 113·114번지 경계(본관 동쪽 병원 터 경계)"),
    (  129.75,   -17.35,  3752.6,  3833.1, "연건동 114번지 남서쪽 꺾임(병원 터 경계)"),
    (  168.05,    10.70,  4058.8,  4053.7, "연건동 118번지 남서쪽 꺾임(병원 터 경계)"),
    (  201.30,    67.70,  4323.1,  4505.7, "병원 터 남동쪽 경계의 꺾임"),
    (  192.45,    67.95,  4252.6,  4507.3, "병원 터 남동쪽 경계의 안쪽 꺾임"),
    (   16.15,   254.45,  2839.7,  5999.0, "원남동·연건동 경계의 꺾임"),
    (  128.40,   266.90,  3733.7,  6107.1, "연건동 남쪽 경계의 꺾임"),
    (  152.35,   278.05,  3933.9,  6186.0, "연건동 남동쪽 경계의 남쪽 꺾임"),
    (  -77.35,   207.15,  2089.4,  5629.5, "원남동 북쪽 경계의 꺾임"),
    (  -37.55,   194.10,  2407.3,  5523.0, "원남동 21번지 북동 모서리"),
    (  -12.95,   193.15,  2599.9,  5515.4, "원남동·연건동 경계의 꺾임"),
    (  290.15,  -111.50,  5053.3,  3059.2, "대학천 동 경계선의 꺾임(다리 남쪽)"),
]


def get_map_gcp_specs():
    return {
        "1922_topo": {
            "mode": "similarity",
            "tps_reg": 0.0,
            "gcps": [
                (  38.80,   -3.46, 6775.61, 3262.98, "동쪽 날개채"),
                ( -40.30,   -3.25, 6682.21, 3266.04, "서쪽 날개채"),
                (   0.79,  -78.11, 6729.47, 3179.66, "병동 중앙 횡단복도"),
                (  59.80, -267.80, 6805.71, 2953.07, "영희전 어재실"),
                (  81.80, -272.40, 6832.85, 2948.82, "영희전 예재실"),
            ],
            "west_gcps": [
                (-213.10, -335.10, 6481.70, 2874.70, "월근문 (앵커)"),
                (-228.00, -153.00, 6463.05, 3083.20, "통화문(지금 없는 문)"),
                (-226.80,  -68.84, 6469.58, 3179.05, "홍화문 북익랑"),
                (-222.82,  -24.03, 6471.77, 3230.94, "홍화문 남익랑"),
                (-215.78,   -7.63, 6476.12, 3250.02, "홍화문 남동각"),
            ],
            "cut_line_xz": [
                (-440.0,  -85.0),
                (-340.0, -182.0),
                (-245.0, -224.0),
                (-160.0, -214.0),
                ( -86.0, -205.0),
                (   0.0, -192.0),
                (  70.0, -180.0),
                ( 145.0, -170.0),
                ( 190.0, -164.0),
                ( 280.0, -150.0),
                ( 440.0, -132.0),
            ],
            "check_pts": [
                (   0.00,    0.00, 6731.44, 3268.72, "대한의원 본관"),
                (  82.42, -227.82, 6829.50, 2999.40, "영희전 신문·함춘문"),
                (  -6.22, -136.31, 6722.49, 3106.56, "북측 전염병실"),
            ],
            "west_check_pts": [
                (-226.25,  -46.29, 6470.10, 3205.28, "홍화문"),
                (-195.00,   69.39, 6504.57, 3341.45, "창경궁 선인문"),
                (-222.80,  -86.48, 6469.63, 3154.56, "창경궁 홍화문 북동각"),
            ],
        },
        "1936_parcel": {
            "mode": "tps",
            "tps_reg": 0.015,
            "src_file": "commons_1936_daegyeongseong_s5.jpg",
            "valid_src_rect": (120, 505, 14328, 9550),
            "out_size": (TEX_W, TEX_H),
            "base_parchment": "faded_bg(base_hillshade+map_1922_topo*0.45)",
            "gcps": [
                (-225.64,  -46.58, 10504.0, 1213.0, "홍화문"),
                (-195.34,   69.45, 10583.0, 1513.0, "선인문"),
                (-144.79,  282.08, 10790.0, 2320.0, "원남동사거리"),
                (   0.90,   -4.16, 11175.0, 1350.0, "대한의원 본관"),
                (  37.66,   -5.61, 11292.0, 1350.0, "동쪽 날개채"),
                ( 174.88, -234.63, 11880.0,  608.0, "의과대학행정관"),
                ( 351.14, -164.74, 12585.0,  798.0, "예술가의 집"),
                ( 357.51,    5.47, 12475.0, 1455.0, "구 공업전습소 본관"),
                ( 286.32,  250.30, 12315.0, 2235.0, "이화사거리"),
                ( 484.18, -168.02, 12985.0,  865.0, "동숭길x이화장길"),
                ( 484.90,  281.60, 12990.0, 2320.0, "율곡로 충신정"),
            ],
            "check_pts": [
                ( -40.30,   -3.25, 11043.0, 1344.5, "서쪽 날개채"),
                ( -53.34,   47.53, 11030.0, 1489.0, "구 외래진료소"),
                ( 216.00,  134.00, 11992.0, 1852.0, "경성의학전문학교 본교사"),
                ( 362.50,   65.00, 12494.0, 1657.0, "중앙시험소 본관"),
            ],
        },
        "1946_ams": {
            "mode": "tps",
            "tps_reg": 0.015,
            "gcps": [
                (-225.64,  -46.58, 7575.0, 1488.0, "홍화문"),
                (-195.34,   69.45, 7604.0, 1596.0, "선인문"),
                (-144.79,  282.08, 7652.0, 1770.0, "원남동사거리"),
                (   0.90,   -4.16, 7767.0, 1520.0, "대한의원 본관"),
                (  37.66,   -5.61, 7800.0, 1519.0, "동쪽 날개채"),
                ( 178.02, -234.78, 7935.0, 1322.0, "의과대학행정관"),
                ( 351.14, -164.74, 8094.0, 1374.0, "예술가의 집"),
                ( 357.51,    5.47, 8098.0, 1524.0, "구 공업전습소 본관"),
                ( 286.32,  250.30, 8036.0, 1770.0, "이화사거리"),
            ],
            "check_pts": [
                ( -40.30,   -3.25, 7730.0, 1522.5, "서쪽 날개채"),
                ( -51.00,   35.00, 7722.5, 1558.5, "구 외래진료소"),
                ( 216.00,  134.00, 7968.5, 1658.0, "구 경성의전 본교사"),
                ( 362.50,   65.00, 8103.0, 1584.0, "중앙시험소 본관"),
            ],
        },
        "1968_seoul": {
            "mode": "tps",
            "tps_reg": 0.015,
            "gcps": [
                (-225.64,  -46.58, 3416.0, 1323.0, "홍화문"),
                (-195.34,   69.45, 3430.0, 1396.0, "선인문"),
                (-144.79,  282.08, 3460.0, 1506.0, "원남동사거리"),
                (   0.90,   -4.16, 3538.0, 1338.0, "대한의원 본관"),
                (  37.66,   -5.61, 3560.0, 1339.0, "동쪽 날개채"),
                ( 178.02, -234.78, 3653.0, 1222.0, "의과대학행정관"),
                ( 351.14, -164.74, 3766.0, 1249.0, "예술가의 집"),
                ( 357.51,    5.47, 3753.0, 1358.0, "구 공업전습소 본관"),
                ( 286.32,  250.30, 3692.0, 1498.0, "이화사거리"),
            ],
            "check_pts": [
                ( -40.30,   -3.25, 3514.5, 1340.0, "서쪽 날개채"),
                ( -51.00,   35.00, 3508.0, 1362.5, "구 외래진료소"),
                ( 216.00,  134.00, 3659.5, 1433.5, "구 경성의전 본교사"),
                ( 362.50,   65.00, 3746.0, 1387.5, "구 중앙시험소 본관"),
            ],
        },
        "1916_site": {
            # 2026-12-27 QGIS 3.44 지리참조자의 박막 스플라인으로 다시 맞춤. 헬메르트는 앵커 한도를 넘고, 다항식 1·2·3은 앵커와 검증점은 한도 안이나 병동의 겹침이 앞 판보다 나빠져 쓰지 않음.
            # 앵커 = 맞춤점(정합 실무기준 2절). 정전 기단·본관은 네 모서리, 경계와 길은 지금의 지적도와 1913년 지적원도에 함께 그려진 꺾임, 병동은 1:600 부지평면도로 위치를 확인한 건물의 모서리.
            # 병원 터 경계는 맞춤점·검증점으로 쓰지 않는다(사용자 말씀). 화소는 원도를 -90도 돌린 1034x1500 그림. 점과 근거 out/refit_1916_20261227/보고.md, QGIS 파일 out/qgis_georef_20261227/
            "mode": "tps_qgis",
            "tps_reg": 0.0,
            "gcps": [
                (   32.50,  -234.32,  527.88,  439.15, "영희전 정전 기단 북서 모서리"),
                (   44.33,  -236.33,  545.45,  439.12, "영희전 정전 기단 북동 모서리"),
                (   48.77,  -207.46,  545.55,  480.86, "영희전 정전 기단 남동 모서리"),
                (   37.41,  -205.39,  527.88,  481.35, "영희전 정전 기단 남서 모서리"),
                (  -21.77,   -11.91,  406.51,  732.45, "대한의원 본관 북서 모서리"),
                (   23.52,   -12.27,  468.65,  742.63, "대한의원 본관 북동 모서리"),
                (   23.64,     2.98,  465.15,  764.49, "대한의원 본관 남동 모서리"),
                (  -21.72,     2.61,  402.60,  754.27, "대한의원 본관 남서 모서리"),
                ( -226.25,   -46.29,  136.27,  638.61, "홍화문 가운데(들어간 담 선 위)"),
                ( -218.06,   -82.51,  152.72,  587.86, "홍화문 북동각 남동 모서리(담이 꺾이는 바깥 모서리)"),
                ( -213.10,  -335.10,  217.50,  241.00, "월근문 가운데"),
                (   82.42,  -227.82,  595.48,  460.04, "영희전 신문 가운데"),
                (  -93.65,  -308.50,  371.88,  309.23, "영희전 권역 경계 북서 모서리"),
                (   67.60,  -311.60,  594.05,  341.32, "영희전 권역 북쪽 경계의 가운데 꺾임"),
                (  146.30,  -320.75,  704.03,  346.74, "영희전 권역 경계 북동 끝"),
                (  163.10,  -198.00,  699.22,  517.81, "영희전 권역 경계 남동 모서리"),
                ( -211.85,   -13.30,  145.04,  688.18, "창경궁로 서쪽 담 선의 꺾임(홍화문 남쪽 행각 끝)"),
                ( -158.50,   167.55,  178.45,  950.35, "창경궁로 위 동 경계선이 동쪽으로 꺾이는 모서리"),
                (    7.50,   224.45,  389.28, 1065.59, "원남동·연건동 경계의 북쪽 꺾임"),
                (   87.90,   295.00,  486.09, 1179.47, "연건동 남쪽 끝 경계의 꺾임"),
                (  204.50,   262.10,  650.04, 1159.55, "연건동 남쪽 동네 경계의 꺾임(x 204)"),
                (  263.10,  -231.70,  842.54,  491.93, "영희전 외삼문 앞길 북쪽 선과 대학천 서쪽 길의 서쪽 선이 만나는 모서리"),
                (  323.70,   145.40,  839.52, 1029.90, "대학천 동 경계선의 꺾임(x 324)"),
                (   37.58,   -29.58,  490.86,  722.44, "동 제1호 병실 본동 남동"),
                (   13.77,   -39.00,  461.40,  702.82, "동 제1호 병실 본동 북쪽 변과 동쪽 복도"),
                (   37.41,   -70.02,  499.89,  665.72, "동 제3호 병실 본동 남동"),
                (   13.77,   -79.60,  470.08,  645.70, "동 제3호 병실 본동 북쪽 변과 동쪽 복도"),
                (  -36.24,   -49.32,  396.48,  677.64, "서 제2호 병실 본동 남서"),
                (  -11.87,   -58.86,  430.64,  668.81, "서 제2호 병실 본동 북쪽 변과 서쪽 복도"),
                (  -16.36,  -131.98,  439.37,  567.85, "북측 전염병실 본동 남서"),
                (   17.30,  -140.80,  487.32,  561.48, "북측 전염병실 본동 북동"),
                (  -54.58,     6.05,  358.01,  751.33, "서쪽 날개채 서쪽 변과 남쪽 변을 이은 모서리"),
                ( -106.50,   233.70,  233.74, 1051.52, "원남동 골목 서쪽 굽이의 가운데"),
                ( -101.80,   312.10,  222.37, 1161.54, "원남동 95번지 북동 모서리(두 길이 만나는 곳)"),
                (  -44.90,   304.00,  299.83, 1162.04, "원남동 막힌 골목의 북쪽 끝 가운데"),
                (  -15.50,   236.70,  357.38, 1076.96, "원남동 골목 동쪽 끝의 북동 모서리"),
                (  -88.00,   366.00,  228.31, 1238.39, "원남동 86번지 남동 모서리(두 길이 만나는 곳)"),
                (  -40.50,   344.68,  298.65, 1219.79, "원남동 막힌 골목 어귀의 가운데"),
                ( -228.10,  -299.40,  189.30,  288.40, "창경궁로 서쪽 선의 북쪽 꺾임(월근문 남쪽)"),
                ( -246.50,  -306.00,  164.85,  270.80, "창경궁 궁장 북동 꺾임(담 바깥 면)"),
            ],
            "check_pts": [
                (   79.80,  -300.50,  607.33,  358.95, "영희전 권역 북쪽 경계의 남쪽 꺾임"),
                (   16.15,   254.50,  396.72, 1107.10, "원남동·연건동 경계의 남쪽 꺾임"),
                (   51.00,   256.30,  443.65, 1119.60, "원남동·연건동 경계의 동쪽 꺾임"),
                (  128.20,   266.90,  544.71, 1152.24, "연건동 남쪽 경계의 꺾임"),
                (  151.40,   265.00,  577.43, 1151.45, "연건동 남동쪽 경계의 꺾임"),
                (  152.30,   278.05,  574.92, 1169.43, "연건동 남동쪽 경계의 남쪽 꺾임"),
                (  179.20,   259.50,  616.17, 1149.84, "연건동 남쪽 동네 경계의 꺾임(x 179)"),
                (  176.10,   284.30,  606.92, 1182.44, "연건동 남쪽 동네 경계의 꺾임(x 176)"),
                (  101.20,   187.50,  527.39, 1035.92, "연건동 마을 길 갈림의 서쪽 모서리"),
                (  108.60,   179.40,  538.74, 1026.47, "연건동 마을 길 갈림의 북쪽 모서리"),
                (  297.70,   129.00,  806.06,  996.50, "대학천 동 경계선의 꺾임(x 298)"),
                (  291.90,   118.60,  800.87,  984.56, "대학천 동 경계선의 꺾임(x 292)"),
                (   46.45,     5.77,  493.10,  775.90, "동쪽 날개채 남쪽 둥근 돌출부 남쪽 끝의 가운데"),
                (   27.99,     2.70,  468.57,  766.01, "동쪽 날개채 남서 모서리"),
                (   37.42,   -49.81,  495.48,  694.11, "동 제2호 병실 본동 남동"),
                (   13.77,   -59.30,  465.63,  674.71, "동 제2호 병실 본동 북쪽 변과 동쪽 복도"),
                (  -35.95,   -29.25,  391.77,  706.04, "서 제1호 병실 본동 남서"),
                (  -11.87,   -38.80,  426.20,  697.26, "서 제1호 병실 본동 북쪽 변과 서쪽 복도"),
                (  -36.13,   -90.23,  404.91,  620.52, "서 제3호 병실 본동 남서"),
                (  -11.87,   -99.90,  439.77,  611.18, "서 제3호 병실 본동 북쪽 변과 서쪽 복도"),
                (   -9.20,   -76.81,  439.67,  646.24, "병동 중앙 횡단복도 남쪽 변과 서쪽 복도 동쪽 변"),
                (   10.82,   -79.40,  464.62,  644.70, "병동 중앙 횡단복도 북쪽 변과 동쪽 복도 서쪽 변"),
                (  -52.41,   -71.71,  380.59,  642.17, "취사장 북동"),
                (  -63.30,   -37.18,  356.51,  687.61, "취사장 남서"),
                ( -101.00,   232.80,  242.29, 1051.58, "원남동 골목 동쪽 굽이의 가운데"),
                ( -110.30,   249.05,  226.14, 1073.63, "원남동 골목 남서 굽이의 가운데"),
                (  -94.10,   242.90,  249.15, 1066.71, "원남동 옛 길 북쪽 선의 남동 모서리(지금 지적도의 점선 경계)"),
                (  -39.40,   232.70,  324.58, 1065.21, "원남동 101번지 북동 모서리(두 길이 만나는 곳)"),
                (  -35.35,   242.50,  328.42, 1080.20, "원남동 21번지 남서 모서리(골목 어귀 북쪽)"),
                (  -35.35,   244.85,  327.87, 1082.50, "원남동 25번지 북서 모서리(골목 어귀 남쪽)"),
                (  -86.00,   363.40,  234.28, 1236.83, "원남동 29번지 남서 모서리(두 길이 만나는 곳)"),
                (  -72.95,   363.28,  251.27, 1239.91, "원남동 남쪽 골목 어귀의 가운데"),
                (  255.40,    93.40,  756.86,  942.80, "연건동 마을 길이 꺾이는 모서리(1913년 144번지 남서)"),
                (  249.90,    64.50,  755.54,  901.69, "연건동 마을 길 갈림의 모서리(1913년 147번지 북동)"),
                (  271.25,  -144.60,  834.70,  613.40, "정신병실 남쪽 골목이 대학천 서쪽 길과 만나는 어귀의 가운데"),
                (  -29.80,    -4.20,  396.43,  743.70, "서쪽 날개채 동쪽 변과 연결복도 남쪽 변"),
                ( -161.75,   150.60,  176.50,  924.90, "창경궁로 위 동 경계선이 서쪽 궁장으로 갈라지는 곳"),
            ],
        },
        "1913_cadastral": {
            "mode": "similarity",
            "tps_reg": 0.0,
            # 북쪽 줄 3도엽을 뺀 7도엽 그림(mosaic_1913)은 북쪽 끝이 N453200이어서 v가 1600화소 작다
            "gcps": [(x, z, u, v - 1600.0, lbl) for x, z, u, v, lbl in CADASTRAL_1913_SHEET_PTS[2:]],
            "check_pts": [(x, z, u, v - 1600.0, lbl) for x, z, u, v, lbl in CADASTRAL_1913_CHECK_PTS if v >= 1600.0],
        },
        "1906_madeungsan": {
            "mode": "similarity",
            "tps_reg": 0.0,
            "gcps": [
                (-211.20,   -8.50,  680.0, 1363.0, "홍화문 광장 남쪽 궁장 꺾임"),
                (-172.73,  156.58,  680.0, 2029.0, "창경궁 동남각 궁장 모서리"),
                (-213.50, -118.00,  800.0,  945.0, "서북 측량시점(창경궁로 동변)"),
                (-161.00,  121.00,  772.0, 1900.0, "서남 측량종점(창경궁로 동변)"),
                ( 100.00, -163.00, 2016.0, 1089.0, "영희전 동남 도로 진입 꼭짓점"),
                ( 103.50,  -42.50, 1956.0, 1520.0, "연건동 112번지 서단(동북 능선 남서목)"),
                ( 267.00, -141.00, 2690.0, 1326.0, "동북 능선 동단(연건동 28번지 동끝·대학천변)"),
            ],
            "check_pts": [
                (-187.50,   38.50,  776.0, 1580.0, "책응소 서변 창경궁로 동변 중부"),
                ( 133.50,  -59.50, 2060.0, 1505.0, "동북 능선 남변 110번지 집터 북서각"),
                ( 195.50, -107.50, 2365.0, 1387.0, "동북 능선 남사면 중부 33·108번지 접경"),
            ],
        },
        "1908_blueprint": {
            "mode": "perspective",
            "tps_reg": 0.0,
            "gcps": [
                (-21.83,  -11.91,  614.0, 1618.0, "본관 좌후각"),
                ( 23.52,  -12.27,  968.0, 1618.0, "본관 우후각"),
                ( 23.64,    2.98,  968.0, 1733.0, "본관 우전각"),
                (-21.72,    2.61,  614.0, 1733.0, "본관 좌전각"),
                (-16.36, -140.83,  655.0,  591.0, "북측 전염병실 북서각"),
                ( 17.30, -140.83,  917.0,  591.0, "북측 전염병실 북동각"),
                (-63.30,  -71.71,  293.0, 1140.0, "취사장 북서각"),
                (-52.41,  -37.18,  377.0, 1412.0, "취사장 남동각"),
            ],
            "check_pts": [
                (  1.12,  -15.43,  791.5, 1586.0, "대한의원 약국"),
                ( 25.67,  -34.27,  983.5, 1438.5, "동 제1호 병실"),
                (-23.90,  -34.03,  597.0, 1437.5, "서 제1호 병실"),
                ( 25.56,  -74.80,  982.5, 1116.0, "동 제3호 병실"),
            ],
        },
        "1908_changgyeong": {
            "mode": "tps",
            "tps_reg": 0.030,
            "src_file": "jsg_1908_changgyeong_RD04548_north.jpg",
            "gcps": [
                (-282.39,  -41.09, 1326.0, 2725.5, "명정문 (w788188056)"),
                (-360.73,  -14.20, 1140.5, 2770.5, "문정전 (w613371843)"),
                (-381.67,  -23.53, 1095.0, 2750.0, "숭문당 (w380863266)"),
                (-409.19,  -51.34, 1038.0, 2677.5, "함인정 (w613392451)"),
                (-441.27,  -79.55,  976.5, 2610.5, "경춘전 (w613392452)"),
                (-412.57,  -89.50, 1040.0, 2588.0, "환경전 (w170199411)"),
                (-463.12, -140.13,  936.0, 2476.5, "통명전 (w170199436)"),
                (-433.25, -142.34, 1010.0, 2479.0, "양화당 (w170199402)"),
                (-380.50, -138.41, 1121.5, 2486.0, "영춘헌 (r2264939)"),
                (-215.78,   -7.63, 1457.5, 2806.0, "창경궁 남십자각 (w788189949)"),
                (-213.10, -335.10, 1547.5, 2142.2, "월근문 (앵커)"),
                (-228.00, -153.00, 1461.7, 2500.3, "통화문(지금 없는 문, 가로는 문이 붙은 담 선)"),
            ],
            "check_pts": [
                (-358.22,  -36.46, 1150.0, 2724.0, "창경궁 명정전 (앵커)"),
                (-226.25,  -46.29, 1442.5, 2727.0, "홍화문 (앵커)"),
                (-195.00,   69.39, 1480.5, 2981.0, "창경궁 선인문 (앵커)"),
                (-222.80,  -86.48, 1454.5, 2636.0, "창경궁 홍화문 북동각 (앵커)"),
            ],
        },
        "1937_topo": {
            "mode": "tps",
            "tps_reg": 0.200,  # 내부 하나씩 뺀 오차가 후보(0.005～0.8) 가운데 가장 작은 값(2026-12-26 외래진료소 점을 고친 뒤 다시 고름)
            "mosaic_tie_du": 1650.40,
            "mosaic_tie_dv": -0.40,
            "mosaic_seam_u": 1847,
            "gcps": [
                # 병원 구역 (비앵커 3점: 대한의원 본관 앵커 제외)
                (  38.80,   -3.46, 1556.0, 1304.0, "동쪽 날개채"),
                ( -40.30,   -3.25, 1434.0, 1304.0, "서쪽 날개채"),
                ( -53.34,   47.53, 1436.6, 1392.8, "구 외래진료소"),
                # 창경궁 구역 (비앵커 5점과 앵커 월근문, 지금 없는 통화문: 명정전·홍화문·선인문·북동각은 제외)
                (-463.12, -140.13,  790.5, 1093.5, "통명전"),
                (-433.25, -142.34,  837.0, 1090.5, "양화당"),
                (-412.57,  -89.50,  870.0, 1172.0, "환경전"),
                (-409.19,  -51.34,  874.0, 1230.0, "창경궁 함인정"),
                (-213.10, -335.10, 1184.1,  783.1, "월근문 (앵커)"),
                (-228.00, -153.00, 1159.2, 1065.6, "통화문(지금 없는 문)"),
                (-215.78,   -7.63, 1176.0, 1296.0, "창경궁 남십자각"),
                # 원남·영희전·의학부 (비앵커 4점: 함춘문 앵커 제외)
                (-146.50,  280.50, 1291.0, 1740.0, "원남동사거리"),
                (  34.53, -219.82, 1576.0,  949.0, "영희전 정전"),
                (  71.00, -270.10, 1635.0,  881.0, "영희전 어재실·예재실"),
                ( 193.80, -234.45, 1813.0,  942.5, "의과대학 1926 본관"),
                # 동측·남측·낙산 외곽 보강 (비앵커 5점: 구 공업전습소 본관 앵커 제외)
                ( 351.75, -166.41, 2024.4, 1059.6, "예술가의 집"),
                ( 484.18, -168.02, 2215.4, 1057.6, "동숭길×이화장길"),
                ( 497.00,  177.00, 2238.9, 1589.1, "이화장길×이화동길"),
                ( 748.50, -380.00, 2629.4,  726.6, "낙산 한양도성 북측 꺾임각"),
                ( 834.00,  285.00, 2760.9, 1747.6, "낙산 한양도성 남서 꼭짓점"),
            ],
            "check_pts": [
                # 월근문을 뺀 MAP_ANCHORS와 신문 독립 검증점 (원도 모자이크 1:1 실측 중심)
                (   0.00,    0.00, 1495.0, 1311.0, "대한의원 본관 (앵커)"),
                (  82.42, -227.82, 1655.7,  949.3, "영희전 신문·함춘문 (앵커)"),
                (-226.25,  -46.29, 1164.0, 1239.0, "홍화문 (앵커)"),
                (-195.00,   69.39, 1207.0, 1413.0, "창경궁 선인문 (앵커)"),
                (-222.80,  -86.48, 1162.0, 1176.0, "창경궁 홍화문 북동각 (앵커)"),
                (-358.22,  -36.46,  950.0, 1252.0, "창경궁 명정전 (앵커)"),
                ( 357.51,    5.47, 2031.0, 1326.0, "구 공업전습소 본관 (앵커)"),
            ],
        },
    }


def _measure_gcp_native_px_per_m(gcps, mode, tps_reg=0.0, ref_size=(TEX_W, TEX_H), world_x=0.0, world_z=0.0):
    rw, rh = ref_size
    dst_pts = [xz_to_tex(x, z, w=rw, h=rh) for x, z, _, _, _ in gcps]
    src_pts = [(u, v) for _, _, u, v, _ in gcps]
    eval_fn, _, _, _, _ = _fit_eval_fn(dst_pts, src_pts, mode=mode, tps_reg=tps_reg)
    dx0, dy0 = xz_to_tex(world_x, world_z, w=rw, h=rh)
    u0, v0 = eval_fn(dx0, dy0)
    ux, vx = eval_fn(dx0 + (rw / W_M), dy0)
    uz, vz = eval_fn(dx0, dy0 + (rh / D_M))
    px_e = math.hypot(ux - u0, vx - v0)
    px_s = math.hypot(uz - u0, vz - v0)
    return round(math.sqrt(px_e * px_s), 4)


def _measure_valid_rect_coverage(gcps, mode, tps_reg=0.0, valid_src_rect=None, out_size=(TEX_W, TEX_H), gx=80, gy=44):
    """valid_src_rect가 지정된 워프 지도의 전체·핵심 구역 피복률(%)을 메쉬 평가로 산출한다."""
    import numpy as np

    w, h = out_size
    dst_pts = [xz_to_tex(x, z, w=w, h=h) for x, z, _, _, _ in gcps]
    src_pts = [(u, v) for _, _, u, v, _ in gcps]
    eval_fn, _, _, _, _ = _fit_eval_fn(dst_pts, src_pts, mode=mode, tps_reg=tps_reg)

    gu = np.array([[eval_fn(i * w / gx, j * h / gy)[0] for i in range(gx + 1)] for j in range(gy + 1)], dtype=np.float64)
    gv = np.array([[eval_fn(i * w / gx, j * h / gy)[1] for i in range(gx + 1)] for j in range(gy + 1)], dtype=np.float64)

    px = np.arange(w, dtype=np.float64) + 0.5
    py = np.arange(h, dtype=np.float64) + 0.5
    fx = px / (w / gx)
    fy = py / (h / gy)
    ix = np.clip(fx.astype(int), 0, gx - 1)
    iy = np.clip(fy.astype(int), 0, gy - 1)
    tx = (fx - ix)[None, :]
    ty = (fy - iy)[:, None]

    u_map = (
        (gu[iy[:, None], ix[None, :]] * (1.0 - tx) + gu[iy[:, None], ix[None, :] + 1] * tx) * (1.0 - ty)
        + (gu[iy[:, None] + 1, ix[None, :]] * (1.0 - tx) + gu[iy[:, None] + 1, ix[None, :] + 1] * tx) * ty
    )
    v_map = (
        (gv[iy[:, None], ix[None, :]] * (1.0 - tx) + gv[iy[:, None], ix[None, :] + 1] * tx) * (1.0 - ty)
        + (gv[iy[:, None] + 1, ix[None, :]] * (1.0 - tx) + gv[iy[:, None] + 1, ix[None, :] + 1] * tx) * ty
    )
    x0, y0, x1, y1 = valid_src_rect
    inside = (u_map >= x0) & (u_map <= x1) & (v_map >= y0) & (v_map <= y1)
    cx0, cy0 = [int(round(v)) for v in xz_to_tex(ms.CORE_BOUNDS_M["xMin"], ms.CORE_BOUNDS_M["zMin"], w=w, h=h)]
    cx1, cy1 = [int(round(v)) for v in xz_to_tex(ms.CORE_BOUNDS_M["xMax"], ms.CORE_BOUNDS_M["zMax"], w=w, h=h)]
    cov_full = round(float(inside.mean() * 100.0), 2)
    cov_core = round(float(inside[cy0:cy1, cx0:cx1].mean() * 100.0), 2)
    return cov_full, cov_core


def get_standard_map_gcp_specs():
    """15종 확정 배경지도 파이프라인의 공식 GCP/검증점 명세를 반환한다."""
    base_specs = get_map_gcp_specs()
    from map_builders import era4_5_maps as e45
    w4_specs = e45.get_w4_specs()

    spec_1913 = {
        "mode": "similarity",
        "tps_reg": 0.0,
        "gcps": list(CADASTRAL_1913_SHEET_PTS),
        "check_pts": list(CADASTRAL_1913_CHECK_PTS),
    }

    specs = {
        "1906_madeungsan": base_specs["1906_madeungsan"],
        "1908_blueprint": base_specs["1908_blueprint"],
        "1908_changgyeong": base_specs["1908_changgyeong"],
        "1913_cadastral": spec_1913,
        "1916_site": base_specs["1916_site"],
        "1922_topo": base_specs["1922_topo"],
        "1937_topo": base_specs["1937_topo"],
        "1936_parcel": base_specs["1936_parcel"],
        "1946_ams": {
            "mode": w4_specs["1946_ams"]["mode"],
            "tps_reg": w4_specs["1946_ams"]["tps_reg"],
            "gcps": w4_specs["1946_ams"]["gcps"],
            "check_pts": w4_specs["1946_ams"]["check_pts"],
        },
        "1951_ams_l952": {
            "mode": w4_specs["1951_ams_l952"]["mode"],
            "tps_reg": w4_specs["1951_ams_l952"]["tps_reg"],
            "gcps": w4_specs["1951_ams_l952"]["gcps"],
            "check_pts": w4_specs["1951_ams_l952"]["check_pts"],
        },
        "1968_seoul": {
            "mode": w4_specs["1968_seoul"]["mode"],
            "tps_reg": w4_specs["1968_seoul"]["tps_reg"],
            "gcps": w4_specs["1968_seoul"]["gcps"],
            "check_pts": w4_specs["1968_seoul"]["check_pts"],
        },
    }
    if "1970_ams_l952" in w4_specs:
        sp72 = w4_specs["1970_ams_l952"]
        specs["1970_ams_l952"] = {
            "mode": sp72["mode"],
            "tps_reg": sp72.get("tps_reg", 0.0),
            "gcps": sp72["gcps"],
            "check_pts": sp72.get("check_pts"),
            **({"valid_src_rect": sp72["valid_src_rect"]} if sp72.get("valid_src_rect") else {}),
        }
    return specs


ORTHO_CHECK_POINTS_OBS = {
    "1989_ortho": [
        {"label": "대한의원 본관 시계탑 중심", "obsDeltaM": [0.00, 0.50]},
        {"label": "홍화문 용마루 중심", "obsDeltaM": [-0.50, -0.50]},
        {"label": "창경궁 선인문 용마루 중심", "obsDeltaM": [-1.00, -0.50]},
        {"label": "함춘문 용마루 중심", "obsDeltaM": [0.50, 0.00]},
        {"label": "예술가의 집 본채 중심", "obsDeltaM": [0.50, -0.50]},
        {"label": "이화사거리 교차로 중심", "obsDeltaM": [-0.50, 0.50]},
    ],
    # 작업자 2가 map_1996_ortho.jpg 1:1 및 1m 격자 확대본에서 새로 실측한 독립 검증점 6곳 (out/map_plan_20261216/w2_report.json)
    "1996_ortho": [
        {"label": "대한의원 본관 시계탑 중심", "obsDeltaM": [-1.50, 2.00]},
        {"label": "홍화문 용마루 중심", "obsDeltaM": [0.50, -2.00]},
        {"label": "창경궁 선인문 용마루 중심", "obsDeltaM": [-1.50, -1.50]},
        {"label": "함춘문 용마루 중심", "obsDeltaM": [0.50, -1.00]},
        {"label": "예술가의 집 본채 중심", "obsDeltaM": [0.50, 1.00]},
        {"label": "이화사거리 교차로 중심", "obsDeltaM": [0.50, 0.00]},
    ],
    "2020_ortho": [
        {"label": "대한의원 본관 시계탑 중심", "obsDeltaM": [0.00, -0.50]},
        {"label": "홍화문 용마루 중심", "obsDeltaM": [-0.50, 0.00]},
        {"label": "창경궁 선인문 용마루 중심", "obsDeltaM": [-1.00, 0.00]},
        {"label": "함춘문 용마루 중심", "obsDeltaM": [0.50, -0.50]},
        {"label": "예술가의 집 본채 중심", "obsDeltaM": [0.50, 0.00]},
        {"label": "이화사거리 교차로 중심", "obsDeltaM": [0.50, 0.50]},
    ],
}


def write_map_calibration_metrics():
    specs = get_standard_map_gcp_specs()
    layers = {}
    res_list = []
    int_loo_list = []
    chk_list = []

    for key in ms.ORDERED_MAP_LAYERS:
        std = ms.MAP_LAYER_STANDARDS[key]
        img_path = os.path.join(OUT_MAPS, std["fileName"])
        actual_size = list(ms.read_jpeg_size(img_path)) if os.path.exists(img_path) else list(std["outputSizePx"])
        file_bytes = os.path.getsize(img_path) if os.path.exists(img_path) else 0
        file_sha = ms.sha256_file(img_path) if os.path.exists(img_path) else None
        out_ppm = round(actual_size[0] / W_M, 4)

        if key in specs:
            sp = specs[key]
            m = compute_warp_metrics(key, sp["gcps"], mode=sp["mode"], tps_reg=sp["tps_reg"], check_pts=sp.get("check_pts"))
            if key == "1913_cadastral":
                native_ppm = std["defaultNativePxPerM"]
            elif key == "1908_changgyeong":
                # 정규화 TPS(reg=0.030) · 창경궁 명정전 중심(-358.22, -36.46) 기준 야코비안 밀도
                native_ppm = _measure_gcp_native_px_per_m(
                    sp["gcps"], mode=sp["mode"], tps_reg=sp["tps_reg"], ref_size=tuple(actual_size),
                    world_x=-358.22, world_z=-36.46,
                )
            else:
                native_ppm = _measure_gcp_native_px_per_m(sp["gcps"], mode=sp["mode"], tps_reg=sp["tps_reg"], ref_size=tuple(actual_size))
        elif key in ORTHO_CHECK_POINTS_OBS:
            chk_details = []
            for cp in ORTHO_CHECK_POINTS_OBS[key]:
                dx_m, dz_m = cp["obsDeltaM"]
                chk_details.append({"label": cp["label"], "errM": round(math.hypot(dx_m, dz_m), 2)})
            chk_rms = round(math.sqrt(sum(c["errM"] ** 2 for c in chk_details) / len(chk_details)), 2) if chk_details else None
            if not chk_details:
                note_suffix = " (독립 검증점 실측 대기)"
            elif key == "1996_ortho":
                note_suffix = " · TOC L18 실측 밀도 2.113 px/m(WMS 요청 2.50 px/m) · 지붕 3곳 기복 변위 2.06~2.50 m 포함"
            else:
                note_suffix = ""
            m = {
                "layerKey": key,
                "mode": "geodetic_direct",
                "gcpCount": 0,
                "gcpResidualRmsM": None,
                "gcpResidualMaxM": None,
                "interiorLooCount": 0,
                "interiorLooRmsM": None,
                "interiorLooMaxM": None,
                "interiorLooPoints": [],
                "allLooRmsM": None,
                "checkPointCount": len(chk_details),
                "checkPointRmsM": chk_rms,
                "checkPoints": chk_details,
                "note": f"서울시 {key[:4]} 정사영상 EPSG:5179 측지 직투영(아핀 선형화 최대 오차 0.048 m){note_suffix}",
            }
            native_ppm = std["defaultNativePxPerM"]
        elif key == "1989_era6_map":
            m = {
                "layerKey": key,
                "mode": "vector_direct",
                "gcpCount": 0,
                "gcpResidualRmsM": None,
                "gcpResidualMaxM": None,
                "interiorLooCount": 0,
                "interiorLooRmsM": None,
                "interiorLooMaxM": None,
                "interiorLooPoints": [],
                "allLooRmsM": None,
                "checkPointCount": 0,
                "checkPointRmsM": None,
                "checkPoints": [],
                "note": "1990년 지형·6기(1978~2001) 건물·도로 벡터 6400x3520 직접 렌더링 (등고선 분리)",
            }
            native_ppm = std["defaultNativePxPerM"]
        elif key == "1970_ams_l952":
            m = {
                "layerKey": key,
                "mode": "aerial_warp",
                "gcpCount": 0,
                "gcpResidualRmsM": None,
                "gcpResidualMaxM": None,
                "interiorLooCount": 0,
                "interiorLooRmsM": None,
                "interiorLooMaxM": None,
                "interiorLooPoints": [],
                "allLooRmsM": None,
                "checkPointCount": 0,
                "checkPointRmsM": None,
                "checkPoints": [],
                "note": "1972 항공사진(서울시 1차) 정합·파일 제작 중",
            }
            native_ppm = std["defaultNativePxPerM"]
        elif key == "present_osm":
            m = {
                "layerKey": "present_osm",
                "mode": "osm_direct",
                "gcpCount": 0,
                "gcpResidualRmsM": None,
                "gcpResidualMaxM": None,
                "interiorLooCount": 0,
                "interiorLooRmsM": None,
                "interiorLooMaxM": None,
                "interiorLooPoints": [],
                "allLooRmsM": None,
                "checkPointCount": 0,
                "checkPointRmsM": None,
                "checkPoints": [],
                "note": "2023년 국토지리정보원 1:5,000 수치지형도·OSM 도로·7기 건물 벡터 6400x3520 직접 렌더링 (등고선 분리)",
            }
            native_ppm = std["defaultNativePxPerM"]
        else:
            raise ValueError(f"Unsupported map layer in write_map_calibration_metrics: {key}")

        upscale_ratio = round(out_ppm / native_ppm, 4) if native_ppm > 0 else None
        if std.get("coverageFromBuilder"):
            # 종이 여백·빈 도엽 칸을 잘라 낸 지도는 빌더가 남긴 곳으로 구한 값을 쓴다(2026-12-17 사용자 지시)
            cov_full, cov_core = std["defaultCoveragePct"]
        elif key in specs and specs[key].get("valid_src_rect"):
            sp_cov = specs[key]
            cov_full, cov_core = _measure_valid_rect_coverage(
                sp_cov["gcps"],
                mode=sp_cov["mode"],
                tps_reg=sp_cov["tps_reg"],
                valid_src_rect=sp_cov["valid_src_rect"],
                out_size=tuple(actual_size),
            )
        else:
            cov_full, cov_core = std["defaultCoveragePct"]

        # 병원이 그려진 지도와 아닌 지도 모두 병원 점 오차와 길·기타 점 오차를 분리 산출
        chk_all = m.get("checkPoints") or []
        hosp_chk = [pt for pt in chk_all if ms.is_hospital_point_label(pt.get("label"))]
        road_chk = [pt for pt in chk_all if not ms.is_hospital_point_label(pt.get("label"))]
        hosp_chk_rms = (
            round(math.sqrt(sum(c["errM"] ** 2 for c in hosp_chk) / len(hosp_chk)), 2)
            if hosp_chk else None
        )
        road_chk_rms = (
            round(math.sqrt(sum(c["errM"] ** 2 for c in road_chk) / len(road_chk)), 2)
            if road_chk else None
        )
        loo_all_int = m.get("interiorLooPoints") or []
        hosp_loo = [pt for pt in loo_all_int if ms.is_hospital_point_label(pt.get("label"))]
        hosp_loo_rms = (
            round(math.sqrt(sum(c["errM"] ** 2 for c in hosp_loo) / len(hosp_loo)), 2)
            if hosp_loo else None
        )

        m.update({
            "assignedEra": std["assignedEra"],
            "eraRole": std["eraRole"],
            "status": std["status"],
            "fallbackReason": std["fallbackReason"],
            "accuracyGrade": std["accuracyGrade"],
            "hasHospitalDrawn": bool(std.get("hasHospitalDrawn", False)),
            "hospitalCheckPointCount": len(hosp_chk),
            "hospitalCheckPointRmsM": hosp_chk_rms,
            "hospitalCheckPoints": hosp_chk,
            "hospitalInteriorLooCount": len(hosp_loo),
            "hospitalInteriorLooRmsM": hosp_loo_rms,
            "roadOrOtherCheckPointCount": len(road_chk),
            "roadOrOtherCheckPointRmsM": road_chk_rms,
            "roadOrOtherCheckPoints": road_chk,
            "nativePxPerM": native_ppm,
            "outputPxPerM": out_ppm,
            "outputSizePx": actual_size,
            "upscaleRatio": upscale_ratio,
            "resolutionTier": ms.classify_resolution_tier(native_ppm),
            "outputTier": std["outputTier"],
            "outerBackdrop": std["outerBackdrop"],
            "embeddedContours": std["embeddedContours"],
            "canvasCoveragePct": cov_full,
            "coreCoveragePct": cov_core,
            "fileBytes": file_bytes,
            "sha256": file_sha,
        })
        layers[key] = m

        if m["gcpResidualRmsM"] is not None:
            res_list.append(m["gcpResidualRmsM"])
        if m["interiorLooRmsM"] is not None:
            int_loo_list.append(m["interiorLooRmsM"])
        if m["checkPointRmsM"] is not None:
            chk_list.append(m["checkPointRmsM"])

    methods_summary = {}
    for m in layers.values():
        md = m["mode"]
        methods_summary[md] = methods_summary.get(md, 0) + 1

    payload = {
        "metricTerminology": (
            "gcpResidualRmsM은 변환식을 맞춘 기준점 재대입 잔차이고, "
            "checkPointRmsM은 맞춤에 쓰지 않은 별도 독립 검증점 실측 오차이며, "
            "interiorLooRmsM은 볼록껍질 외곽 외삽점을 제외한 내부 기준점 1개 제외 교차검증(Leave-One-Out) 오차입니다."
        ),
        "layerCount": len(layers),
        "orderedLayers": list(ms.ORDERED_MAP_LAYERS),
        "eraDefaultMap": {str(k): v for k, v in ms.EXPECTED_ERA_DEFAULT_MAP.items()},
        "methodsSummary": methods_summary,
        "gcpResidualRmsRangeM": [min(res_list), max(res_list)] if res_list else None,
        "checkPointRmsRangeM": [min(chk_list), max(chk_list)] if chk_list else None,
        "interiorLooRmsRangeM": [min(int_loo_list), max(int_loo_list)] if int_loo_list else None,
        "layers": layers,
    }
    out_p = f"{OUT_DATA}/map_calibration_metrics.json"
    with open(out_p, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(
        f"Saved {out_p} ({len(layers)} layers): 기준점 잔차 범위={payload['gcpResidualRmsRangeM']}m, "
        f"독립 검증점 범위={payload['checkPointRmsRangeM']}m, "
        f"내부 LOO 범위={payload['interiorLooRmsRangeM']}m"
    )
    spec_table_script = os.path.join(BASE, "scripts", "build_map_spec_table.py")
    if os.path.exists(spec_table_script):
        subprocess.run([sys.executable, "-B", spec_table_script], check=True, cwd=BASE)
    return payload


def _run_map_builder_script(rel_script, extra_args=()):
    script_path = os.path.join(BASE, rel_script)
    cmd = [sys.executable, script_path, *extra_args]
    print(f"Running map builder: {' '.join(cmd)}")
    subprocess.run(cmd, check=True, cwd=BASE)


def main(
    metrics_only=False,
    only_1908=False,
    only_1906=False,
    only_1913=False,
    only_early=False,
    only_era23=False,
    only_era45=False,
    only_era67=False,
    only_1922=False,
):
    if metrics_only:
        write_map_calibration_metrics()
        return

    any_only = any((only_1906, only_1908, only_1913, only_early, only_era23, only_era45, only_era67, only_1922))
    if any_only:
        if only_early or only_1906 or only_1908:
            _run_map_builder_script("scripts/map_builders/base_and_early.py")
        if only_era23 or only_1913:
            _run_map_builder_script("scripts/map_builders/era2_3_maps.py")
        if only_1922:
            sp22 = get_map_gcp_specs()["1922_topo"]
            comp_e, _, _, _ = build_warp(
                "1922_topo", src("commons_1922_keijo_10k.jpg"), sp22["gcps"], "map_1922_topo.jpg",
                mode=sp22["mode"], tps_reg=sp22["tps_reg"], check_pts=sp22.get("check_pts"),
            )
            if sp22.get("west_gcps") and sp22.get("cut_line_xz"):
                im22_src = Image.open(src("commons_1922_keijo_10k.jpg")).convert("RGB")
                dst_w = [xz_to_tex(x, z, w=TEX_W, h=TEX_H) for x, z, _, _, _ in sp22["west_gcps"]]
                src_w = [(u, v) for _, _, u, v, _ in sp22["west_gcps"]]
                _, _, _, pm_w, pd_w = _fit_eval_fn(dst_w, src_w, mode="similarity", tps_reg=0.0)
                warped_w = im22_src.transform((TEX_W, TEX_H), pm_w, pd_w, resample=Image.Resampling.BICUBIC)
                mask_w = Image.new("L", (TEX_W, TEX_H), 0)
                poly_w = [(0.0, 0.0)] + [xz_to_tex(xv, zv, w=TEX_W, h=TEX_H) for zv, xv in sp22["cut_line_xz"]] + [(0.0, float(TEX_H))]
                ImageDraw.Draw(mask_w).polygon(poly_w, fill=255)
                Image.composite(warped_w, comp_e, mask_w).save(f"{OUT_MAPS}/map_1922_topo.jpg", quality=88)
        if only_era45:
            from map_builders import era4_5_maps as e45
            e45.build_viewer_maps()
        if only_era67:
            _run_map_builder_script("scripts/map_builders/era6_7_maps.py")
        write_map_calibration_metrics()
        return

    # Full 15-layer standardized pipeline
    _run_map_builder_script("scripts/map_builders/base_and_early.py")
    _run_map_builder_script("scripts/map_builders/era2_3_maps.py")
    sp22 = get_map_gcp_specs()["1922_topo"]
    comp_e, _, _, _ = build_warp(
        "1922_topo", src("commons_1922_keijo_10k.jpg"), sp22["gcps"], "map_1922_topo.jpg",
        mode=sp22["mode"], tps_reg=sp22["tps_reg"], check_pts=sp22.get("check_pts"),
    )
    if sp22.get("west_gcps") and sp22.get("cut_line_xz"):
        im22_src = Image.open(src("commons_1922_keijo_10k.jpg")).convert("RGB")
        dst_w = [xz_to_tex(x, z, w=TEX_W, h=TEX_H) for x, z, _, _, _ in sp22["west_gcps"]]
        src_w = [(u, v) for _, _, u, v, _ in sp22["west_gcps"]]
        _, _, _, pm_w, pd_w = _fit_eval_fn(dst_w, src_w, mode="similarity", tps_reg=0.0)
        warped_w = im22_src.transform((TEX_W, TEX_H), pm_w, pd_w, resample=Image.Resampling.BICUBIC)
        mask_w = Image.new("L", (TEX_W, TEX_H), 0)
        poly_w = [(0.0, 0.0)] + [xz_to_tex(xv, zv, w=TEX_W, h=TEX_H) for zv, xv in sp22["cut_line_xz"]] + [(0.0, float(TEX_H))]
        ImageDraw.Draw(mask_w).polygon(poly_w, fill=255)
        Image.composite(warped_w, comp_e, mask_w).save(f"{OUT_MAPS}/map_1922_topo.jpg", quality=88)
    from map_builders import era4_5_maps as e45
    e45.build_viewer_maps()
    _run_map_builder_script("scripts/map_builders/era6_7_maps.py")
    write_map_calibration_metrics()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics-only", action="store_true", help="Compute and export 15-layer map_calibration_metrics.json only")
    ap.add_argument("--only-early", action="store_true", help="Run base_and_early.py (hillshade, contours, 1906, 1908) and update metrics")
    ap.add_argument("--only-era23", action="store_true", help="Run era2_3_maps.py (1913, 1916, 1936) and update metrics")
    ap.add_argument("--only-era45", action="store_true", help="Run era4_5_maps.py (1946, 1951, 1968, 1970_ams_l952) and update metrics")
    ap.add_argument("--only-era67", action="store_true", help="Run era6_7_maps.py (1989_era6_map, 1989_ortho, 1996_ortho, present_osm, 2020_ortho) and update metrics")
    ap.add_argument("--only-1922", action="store_true", help="Regenerate map_1922_topo.jpg and update metrics")
    ap.add_argument("--only-1906", action="store_true", help="Alias for --only-early (regenerates 1906/1908 + metrics)")
    ap.add_argument("--only-1908", action="store_true", help="Alias for --only-early (regenerates 1906/1908 + metrics)")
    ap.add_argument("--only-1913", action="store_true", help="Alias for --only-era23 (regenerates 1913/1916/1936 + metrics)")
    args = ap.parse_args()
    main(
        metrics_only=args.metrics_only,
        only_1908=args.only_1908,
        only_1906=args.only_1906,
        only_1913=args.only_1913,
        only_early=args.only_early,
        only_era23=args.only_era23,
        only_era45=args.only_era45,
        only_era67=args.only_era67,
        only_1922=args.only_1922,
    )
