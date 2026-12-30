#!/usr/bin/env python3
"""1908년 한성 동부 광역 건축모형(종로·창덕궁·창경궁·종묘·대한의원·영희전·성균관·낙산·혜화문)의
2m 등고선 적층 판, 1907년 옛길·종로 전차선·1907년 옛 물길·성곽·궁장, 주요 역사 건축물 매스,
1907/1913 실측 시가지 블록 매스 데이터를 생성하고 1907 원도 겹침 검수 그림을 저장한다.

입력 자료(100% 1907~1908년 1차 원도·실측 자료 — 현대 1:5,000 지형도 및 현대 OSM 시가지 건물 미사용):
  1) 1907년 「實測詳密 最新京城全圖」(1:10,000, commons_1907_keijo_10k.jpg, 갈색 10m 등고선)
     6개 타일 정합·추출·검수본(blender/arch_model_1908_wide/data/topo_1907_merged.json):
     60개 등고선 + 201개 표고/보조점 + 390개 1907 옛길(종로 전차선 포함) + 11개 1907 물길 + 207개 1907 시가지 블록
  2) 대한의원 구내 1906~1908 1:600 2척 실측 등고선 원도(scripts/terrain_sources/contour_1600_hires.json)
  3) 대한의원·영희전 구내 1908년 원지형 보정 구역(viewer/data/terrain_periods.json, 2023 대비 보정 셀만)
  4) 1913년 연건·원남·동숭 지적원도 민가(viewer/data/houses_1913.json 351동) 및 1기 구내 도로(vectors.json)
  5) 역사 궁궐·종묘·성균관·성문·한양도성 실측 윤곽(out/arch_model_1908_wide/osm_wide_raw.json의 역사 전각·성곽만)
     + 기존 1기 GLB(viewer/data/buildings.json, viewer/assets/models/manifest.json)
"""
import json
import math
import pathlib
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.tri import Triangulation, LinearTriInterpolator
from matplotlib.path import Path as MplPath
from PIL import Image
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString, Point, box
from shapely.ops import unary_union
from shapely.affinity import rotate as shp_rotate

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
DATA_OUT = SCRIPT_DIR / "data"
DATA_OUT.mkdir(parents=True, exist_ok=True)
OUT_DIR = ROOT / "out/arch_model_1908_wide"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TOPO1907_DIR = OUT_DIR / "topo1907"
TOPO1907_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "blender/arch_model_1908"))
import terrain_loader as tl
import contour_grid as cg

# ── 기준 좌표계 (대한의원 본관 중심 = (0, 0), X=동+, Z=남+, 뷰어 표고 = 해발 + 13.50m)
ORIGIN_LON = 126.99896374999999
ORIGIN_LAT = 37.57843846666667
M_PER_LON = 111320.0 * math.cos(math.radians(ORIGIN_LAT))
M_PER_LAT = 110940.0
DATUM_OFFSET_M = 13.50
DAEHAN_PLATEAU_M = 52.25

# 광역 모형 베이스 영역 (1,960m × 2,220m: 서=창덕궁, 동=낙산·흥인지문, 북=혜화문·성균관, 남=종로·청계천)
X_MIN, X_MAX = -960.0, 1000.0
Z_MIN, Z_MAX = -1180.0, 1040.0
BX = box(X_MIN, Z_MIN, X_MAX, Z_MAX)
GRID_STEP = 4.0
STEP_M = 2.0  # 2.0m 간격 적층 (대한의원 52.25m 대지에 정합되도록 52.25 + 2k 배치)


def ll_to_xz(lat, lon):
    return (lon - ORIGIN_LON) * M_PER_LON, -(lat - ORIGIN_LAT) * M_PER_LAT


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def densify_polyline(pts, step=5.0):
    arr = np.asarray(pts, dtype=float)
    out = []
    for i in range(len(arr) - 1):
        p0, p1 = arr[i], arr[i + 1]
        d = float(math.hypot(p1[0] - p0[0], p1[1] - p0[1]))
        n = max(1, int(math.ceil(d / step)))
        for k in range(n):
            t = k / n
            out.append((p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1])))
    if len(arr) >= 1:
        out.append((float(arr[-1][0]), float(arr[-1][1])))
    return out


def nearest_fill_2d(arr):
    """Fill tiny border NaNs iteratively from 4-neighbors so tile corners have zero NaNs."""
    out = arr.copy()
    for _ in range(40):
        nan_mask = np.isnan(out)
        if not nan_mask.any():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros_like(out)
        for sl_dst, sl_src in [
            ((slice(1, None), slice(None)), (slice(None, -1), slice(None))),
            ((slice(None, -1), slice(None)), (slice(1, None), slice(None))),
            ((slice(None), slice(1, None)), (slice(None), slice(None, -1))),
            ((slice(None), slice(None, -1)), (slice(None), slice(1, None))),
        ]:
            src = out[sl_src]
            ok = ~np.isnan(src)
            acc[sl_dst] += np.where(ok, src, 0.0)
            cnt[sl_dst] += ok.astype(float)
        fill = nan_mask & (cnt > 0)
        out[fill] = acc[fill] / cnt[fill]
    if np.isnan(out).any():
        out = np.where(np.isnan(out), float(np.nanmedian(out)), out)
    return out


def build_tile_surface(tile_data, gx, gz, GX, GZ):
    """단일 1907 타일의 갈색 등고선+보조 표고점으로 Delaunay 선형보간 + 등고선 고정 라플라시안 평활 표면을 생성한다."""
    x0, x1, z0, z1 = tile_data["bounds"]
    pad = 24.0
    ix_mask = (gx >= x0 - pad) & (gx <= x1 + pad)
    iz_mask = (gz >= z0 - pad) & (gz <= z1 + pad)
    ix_idx = np.where(ix_mask)[0]
    iz_idx = np.where(iz_mask)[0]
    sub_gx = gx[ix_idx]
    sub_gz = gz[iz_idx]
    SGX, SGZ = np.meshgrid(sub_gx, sub_gz)

    dedup = {}
    # 1) Spot heights first (highest priority on deduplication)
    for s in tile_data["spot_heights"]:
        px, pz, hv = float(s["x"]), float(s["z"]), float(s["elev"]) + DATUM_OFFSET_M
        key = (round(px / 1.5), round(pz / 1.5))
        dedup[key] = (px, pz, hv)
    # 2) Densified contour vertices
    for c in tile_data["contours"]:
        hv = float(c["elev"]) + DATUM_OFFSET_M
        for px, pz in densify_polyline(c["pts"], step=5.0):
            key = (round(px / 1.5), round(pz / 1.5))
            if key not in dedup:
                dedup[key] = (px, pz, hv)

    arr = np.array(list(dedup.values()), dtype=float)
    rng = np.random.default_rng(1907)
    tri = Triangulation(
        arr[:, 0] + rng.uniform(-1e-3, 1e-3, len(arr)),
        arr[:, 1] + rng.uniform(-1e-3, 1e-3, len(arr)),
    )
    interp = LinearTriInterpolator(tri, arr[:, 2])
    H_sub = np.array(interp(SGX, SGZ), dtype=float)
    H_sub = nearest_fill_2d(H_sub)

    # Constrained Laplacian smoothing (6 iters, anchored to grid cells hitting digitized contours/spots)
    anchor = np.zeros(H_sub.shape, dtype=bool)
    ax = np.round((arr[:, 0] - sub_gx[0]) / GRID_STEP).astype(int)
    az = np.round((arr[:, 1] - sub_gz[0]) / GRID_STEP).astype(int)
    ok = (ax >= 0) & (ax < len(sub_gx)) & (az >= 0) & (az < len(sub_gz))
    anchor[az[ok], ax[ok]] = True
    for _ in range(6):
        avg = 0.25 * (H_sub[:-2, 1:-1] + H_sub[2:, 1:-1] + H_sub[1:-1, :-2] + H_sub[1:-1, 2:])
        upd = ~anchor[1:-1, 1:-1]
        H_sub[1:-1, 1:-1] = np.where(upd, 0.55 * H_sub[1:-1, 1:-1] + 0.45 * avg, H_sub[1:-1, 1:-1])

    H_full = np.full(GX.shape, np.nan, dtype=float)
    H_full[np.ix_(iz_idx, ix_idx)] = H_sub
    return H_full


def build_early20c_height_grid(topo1907):
    """100% 1907년 지형도(commons_1907_keijo_10k.jpg 6타일 + 1908 대한의원 구내 보정 + 1908 1:600 2척 원도)로 지형을 생성한다."""
    gx = np.arange(X_MIN - 16.0, X_MAX + 16.0 + 1e-9, GRID_STEP)
    gz = np.arange(Z_MIN - 16.0, Z_MAX + 16.0 + 1e-9, GRID_STEP)
    GX, GZ = np.meshgrid(gx, gz)

    # ── Layer A: 1907년 「실측 최신경성전도」 1:10,000 6타일 연속 합성
    tile_grids = {}
    for tid in ("NW", "NE", "MW", "ME", "SW", "SE"):
        tile_grids[tid] = build_tile_surface(topo1907["tiles"][tid], gx, gz, GX, GZ)

    # Seam diagnostics on the 100m overlap bands
    seam_pairs = [
        ("NW-NE", "NW", "NE"), ("MW-ME", "MW", "ME"), ("SW-SE", "SW", "SE"),
        ("NW-MW", "NW", "MW"), ("NE-ME", "NE", "ME"), ("MW-SW", "MW", "SW"), ("ME-SE", "ME", "SE"),
    ]
    print("1907 6-tile overlap seam check:")
    for label, a, b in seam_pairs:
        ov = (~np.isnan(tile_grids[a])) & (~np.isnan(tile_grids[b]))
        if ov.any():
            d = np.abs(tile_grids[a][ov] - tile_grids[b][ov])
            print(f"  {label}: overlap={int(ov.sum())} cells, median={np.median(d):.2f}m, p90={np.percentile(d, 90):.2f}m, max={np.max(d):.2f}m")

    # Partition-of-unity smooth weights across the exact 100m overlaps:
    # X overlap: [-40, +60], Z_NM overlap: [-460, -360], Z_MS overlap: [260, 360]
    w_E = smoothstep(-40.0, 60.0, GX)
    w_W = 1.0 - w_E
    w_M_from_N = smoothstep(-460.0, -360.0, GZ)
    w_N = 1.0 - w_M_from_N
    w_S = smoothstep(260.0, 360.0, GZ)
    w_M = np.clip(w_M_from_N * (1.0 - w_S), 0.0, 1.0)

    tile_weights = {
        "NW": w_W * w_N,
        "NE": w_E * w_N,
        "MW": w_W * w_M,
        "ME": w_E * w_M,
        "SW": w_W * w_S,
        "SE": w_E * w_S,
    }
    num = np.zeros_like(GX)
    den = np.zeros_like(GX)
    for tid, H_t in tile_grids.items():
        valid = ~np.isnan(H_t)
        wt = np.where(valid, tile_weights[tid], 0.0)
        num += np.where(valid, H_t * wt, 0.0)
        den += wt
    H_1922 = np.where(den > 1e-6, num / np.maximum(den, 1e-6), np.nan)
    H_1922 = nearest_fill_2d(H_1922)
    H = H_1922.copy()

    # ── Layer B: 대한의원·영희전 구내 1908년 보정 구역(terrain_periods.json 중 1908 보정 셀만!)
    # 현대 2023 지형 셀은 0%도 들어오지 않도록 |H_1908 - H_2023| > 0.20m 인 병원 구내 셀만 마스크로 제한한다.
    now23 = json.loads((ROOT / "viewer/data/terrain_now_2023.json").read_text(encoding="utf-8"))
    dem1908 = tl.load_dem(year=1908)
    b = dem1908["bounds_m"]
    bx0, bz0, step_d = b["x_min"], b["z_min"], dem1908["step_m"]
    nx_d, nz_d = dem1908["nx"], dem1908["nz"]
    H_23_d = np.array(now23["heights"], dtype=float).reshape(nz_d, nx_d)
    H_08_d = np.array(dem1908["heights"], dtype=float).reshape(nz_d, nx_d)
    changed_08 = (np.abs(H_08_d - H_23_d) > 0.20).astype(float)

    def sample_dgrid(G_d, X_arr, Z_arr):
        fx = np.clip((X_arr - bx0) / step_d, 0.0, nx_d - 1.0001)
        fz = np.clip((Z_arr - bz0) / step_d, 0.0, nz_d - 1.0001)
        ix = fx.astype(int); iz = fz.astype(int)
        tx = fx - ix; tz = fz - iz
        return (
            (G_d[iz, ix] * (1 - tx) + G_d[iz, ix + 1] * tx) * (1 - tz)
            + (G_d[iz + 1, ix] * (1 - tx) + G_d[iz + 1, ix + 1] * tx) * tz
        )

    def box_weight(X_arr, Z_arr, x0, x1, z0, z1, feather):
        wx = np.minimum(np.clip((X_arr - x0) / feather, 0.0, 1.0), np.clip((x1 - X_arr) / feather, 0.0, 1.0))
        wz = np.minimum(np.clip((Z_arr - z0) / feather, 0.0, 1.0), np.clip((z1 - Z_arr) / feather, 0.0, 1.0))
        w = wx * wz
        return 0.5 - 0.5 * np.cos(np.pi * w)

    H_b = sample_dgrid(H_08_d, GX, GZ)
    ch_mask = sample_dgrid(changed_08, GX, GZ)
    ch_mask = cg.gaussian_smooth_2d(ch_mask, sigma=2.5)
    w_b = ch_mask * box_weight(GX, GZ, -210.0, 210.0, -350.0, 240.0, 40.0)
    H = H * (1.0 - w_b) + H_b * w_b

    # ── Layer C: 1906~1908 대한의원 구내 1:600 2척 실측 등고선 원도 (-180..105, -150..195)
    c16 = json.loads((ROOT / "scripts/terrain_sources/contour_1600_hires.json").read_text(encoding="utf-8"))
    cxs, czs, chs = [], [], []
    for k, pts in c16["points"].items():
        hm = cg.shaku_to_m(float(k))
        for x, z in pts:
            if -230 <= x <= 160 and -210 <= z <= 240:
                cxs.append(x); czs.append(z); chs.append(hm)
    plat_poly = np.array(c16["plateau"]["polygon"], dtype=float)
    ppath = MplPath(plat_poly)
    px = np.arange(-80.0, 90.0, 4.0)
    pz = np.arange(-145.0, 32.0, 4.0)
    PXX, PZZ = np.meshgrid(px, pz)
    pgrid = np.column_stack([PXX.ravel(), PZZ.ravel()])
    inside = ppath.contains_points(pgrid)
    raw_xy = np.column_stack([cxs, czs])
    for gx_p, gz_p in pgrid[inside]:
        if np.min((raw_xy[:, 0] - gx_p) ** 2 + (raw_xy[:, 1] - gz_p) ** 2) > 9.0:
            cxs.append(float(gx_p)); czs.append(float(gz_p)); chs.append(DAEHAN_PLATEAU_M)

    tri_c = Triangulation(cxs, czs)
    in_c = (GX >= -210) & (GX <= 135) & (GZ >= -185) & (GZ <= 220)
    H_c = H.copy()
    sub_h = np.array(LinearTriInterpolator(tri_c, chs)(GX[in_c], GZ[in_c]), dtype=float)
    valid = ~np.isnan(sub_h)
    idx_in = np.where(in_c)
    H_c[idx_in[0][valid], idx_in[1][valid]] = sub_h[valid]
    w_c = box_weight(GX, GZ, -180.0, 105.0, -150.0, 195.0, 32.0)
    w_c = np.where((GX < -140.0) & (GZ > 90.0), 0.0, w_c)
    H = H * (1.0 - w_c) + H_c * w_c

    # Light final smooth to keep 2m contour loops crisp and paper-cut friendly
    H = cg.gaussian_smooth_2d(H, sigma=0.75)
    in_plat = ppath.contains_points(np.column_stack([GX.ravel(), GZ.ravel()])).reshape(GX.shape)
    H = np.where(in_plat & (H >= 51.0), np.clip(H, 52.28, 53.1), H)

    # Global spot-height accuracy check against all 1907 anchor heights (outside Daehan 1908 core)
    errs = []
    for tid, td in topo1907["tiles"].items():
        for s in td["spot_heights"]:
            sx, sz, se = float(s["x"]), float(s["z"]), float(s["elev"])
            if -190 <= sx <= 120 and -160 <= sz <= 200:
                continue  # 1908 1:600 core
            ix = max(0, min(len(gx) - 1, int(round((sx - gx[0]) / GRID_STEP))))
            iz = max(0, min(len(gz) - 1, int(round((sz - gz[0]) / GRID_STEP))))
            hv_asl = float(H[iz, ix]) - DATUM_OFFSET_M
            errs.append((tid, s["label"], sx, sz, se, hv_asl, hv_asl - se))
    err_vals = np.array([e[6] for e in errs], dtype=float)
    print(f"Global 1907 anchor check ({len(errs)} pts outside 1908 core): RMS={np.sqrt(np.mean(err_vals**2)):.2f}m, median|e|={np.median(np.abs(err_vals)):.2f}m, p95|e|={np.percentile(np.abs(err_vals), 95):.2f}m, max|e|={np.max(np.abs(err_vals)):.2f}m")
    worst = sorted(errs, key=lambda e: abs(e[6]), reverse=True)[:8]
    for tid, lbl, sx, sz, se, hv, de in worst:
        print(f"  worst: [{tid}] {lbl[:30]} ({sx:.0f},{sz:.0f}) 1907={se:.2f} -> grid={hv:.2f} ({de:+.2f}m)")

    print(f"100% 1907-Based Wide Terrain Grid: {H.shape}, H_min={H.min():.2f}m ({H.min()-DATUM_OFFSET_M:.2f} ASL), H_max={H.max():.2f}m ({H.max()-DATUM_OFFSET_M:.2f} ASL), H(0,0)={H[np.argmin(np.abs(gz)), np.argmin(np.abs(gx))]:.2f}m")
    return gx, gz, GX, GZ, H


def extract_2m_boards(gx, gz, H, daehan_cuts):
    """2.0m 간격 적층 판 폴리곤(외곽+홀)을 추출한다."""
    in_box = (gx >= X_MIN) & (gx <= X_MAX)
    in_z = (gz >= Z_MIN) & (gz <= Z_MAX)
    H_in = H[np.ix_(in_z, in_box)]
    hmin, hmax = float(H_in.min()), float(H_in.max())

    k_lo = int(math.floor((hmin - DAEHAN_PLATEAU_M) / STEP_M))
    k_hi = int(math.floor((hmax - DAEHAN_PLATEAU_M) / STEP_M))
    levels = [round(DAEHAN_PLATEAU_M + STEP_M * k, 2) for k in range(k_lo, k_hi + 1)]
    base_lv = round(levels[0] - STEP_M, 2)
    levels = [base_lv] + levels
    print(f"2.0m Boards: {len(levels)} layers, z_top from {levels[0]:.2f}m to {levels[-1]:.2f}m (Daehan plateau={DAEHAN_PLATEAU_M}m)")

    nz, nx = H.shape
    eps_b = 1e-2
    px = np.concatenate([[gx[0] - eps_b], gx, [gx[-1] + eps_b]])
    pz = np.concatenate([[gz[0] - eps_b], gz, [gz[-1] + eps_b]])
    PX, PZ = np.meshgrid(px, pz)

    parts = lambda r: list(getattr(r, "geoms", [r]))
    raw_regs = []
    fig, ax = plt.subplots()
    for idx, lv in enumerate(levels):
        if idx == 0:
            raw_regs.append(BX)
            continue
        padded = np.full((nz + 2, nx + 2), lv - 20.0, dtype=float)
        padded[1:-1, 1:-1] = H
        cs = ax.contour(PX, PZ, padded, levels=[lv])
        segs = cs.allsegs[0] if len(cs.allsegs) > 0 else []
        polys = []
        for seg in segs:
            if len(seg) < 4:
                continue
            seg = np.array(seg, dtype=float)
            if not np.allclose(seg[0], seg[-1], atol=1e-3):
                seg = np.vstack([seg, seg[0:1]])
            p = Polygon(seg).simplify(0.75, preserve_topology=True).buffer(0)
            if not p.is_empty and p.area >= 45.0:
                for sub in parts(p):
                    if sub.geom_type == "Polygon" and sub.area >= 45.0:
                        polys.append(sub)
        outers, holes_all = [], []
        for p in polys:
            rp = p.representative_point()
            depth = 0
            for q in polys:
                if q is not p and q.area > p.area and q.contains(rp):
                    depth += 1
            if depth % 2 == 0:
                outers.append(p)
            else:
                holes_all.append(p)
        if outers:
            r = unary_union(outers)
            if holes_all:
                r = r.difference(unary_union(holes_all))
            r = r.intersection(BX).buffer(0)
        else:
            r = Polygon()
        cuts = [poly for poly, cap_z in daehan_cuts if lv > cap_z + 0.1]
        if cuts and not r.is_empty:
            r = r.difference(unary_union(cuts)).buffer(0)
        kept = []
        for p in parts(r):
            if p.geom_type == "Polygon" and p.area >= 65.0:
                holes = [h for h in p.interiors if Polygon(h).area >= 65.0]
                kept.append(Polygon(p.exterior, holes))
        raw_regs.append(unary_union(kept) if kept else Polygon())
    plt.close(fig)
    print(f"Extracted {len(raw_regs)} contour board polygons.", flush=True)

    boards_json = []
    for i, (lv, reg) in enumerate(zip(levels, raw_regs)):
        if reg.is_empty:
            continue
        polys_out = []
        for p in parts(reg):
            if p.geom_type != "Polygon" or p.area < 65.0:
                continue
            ps = p.simplify(0.95, preserve_topology=True)
            for sub in parts(ps):
                if sub.geom_type != "Polygon" or sub.area < 65.0:
                    continue
                ext = [[round(x, 2), round(-z, 2)] for x, z in list(sub.exterior.coords)[:-1]]
                if len(ext) < 3:
                    continue
                holes = []
                for h in sub.interiors:
                    if Polygon(h).area < 65.0:
                        continue
                    hl = [[round(x, 2), round(-z, 2)] for x, z in list(h.coords)[:-1]]
                    if len(hl) >= 3:
                        holes.append(hl)
                polys_out.append({"ext": ext, "holes": holes})
        if polys_out:
            boards_json.append({
                "index": i,
                "z_top": round(lv, 3),
                "z_mid": round(lv - STEP_M / 2.0, 3),
                "extrude": round(STEP_M / 2.0, 3),
                "polys": polys_out,
            })
    print(f"Serialized {len(boards_json)} boards.", flush=True)
    return levels, raw_regs, boards_json


def make_board_sampler(gx, gz, H, levels):
    lo_lv, hi_lv = levels[0], levels[-1]

    def sample(x, z_three):
        ix = max(0, min(len(gx) - 1, int(round((x - gx[0]) / GRID_STEP))))
        iz = max(0, min(len(gz) - 1, int(round((z_three - gz[0]) / GRID_STEP))))
        hv = float(H[iz, ix])
        k = math.floor((hv - DAEHAN_PLATEAU_M) / STEP_M)
        lv = round(DAEHAN_PLATEAU_M + STEP_M * k, 2)
        return max(lo_lv, min(hi_lv, lv))

    return sample


def chaikin(pts, n=1):
    p = np.array(pts, float)
    if len(p) < 3:
        return p
    for _ in range(n):
        a, b = p[:-1], p[1:]
        m = np.empty((2 * len(a), 2))
        m[0::2] = 0.75 * a + 0.25 * b
        m[1::2] = 0.25 * a + 0.75 * b
        p = np.vstack([p[:1], m, p[-1:]])
    return p


def extract_early20c_features(topo1907, gx, gz, H, board_at, levels, regs):
    """1907 원도 6타일 실측 도로·종로 전차선·1907 물길·1907 시가지 + 역사 건축물·성곽을 추출한다."""
    osm = json.loads((OUT_DIR / "osm_wide_raw.json").read_text(encoding="utf-8"))
    nodes = {e["id"]: ll_to_xz(e["lat"], e["lon"]) for e in osm["elements"] if e["type"] == "node"}
    ways = {e["id"]: e for e in osm["elements"] if e["type"] == "way"}

    vec_all = json.loads((ROOT / "viewer/data/vectors.json").read_text(encoding="utf-8"))
    blds_all = {b["id"]: b for b in json.loads((ROOT / "viewer/data/buildings.json").read_text(encoding="utf-8"))}
    manifest = json.loads((ROOT / "viewer/assets/models/manifest.json").read_text(encoding="utf-8"))["models"]
    h1913 = json.loads((ROOT / "viewer/data/houses_1913.json").read_text(encoding="utf-8"))

    def way_pts(w):
        return [nodes[nid] for nid in w.get("nodes", []) if nid in nodes]

    def way_poly(w):
        pts = way_pts(w)
        if len(pts) < 4:
            return None
        if pts[0] != pts[-1]:
            pts = pts + [pts[0]]
        p = Polygon(pts).buffer(0)
        return p if (not p.is_empty and p.geom_type == "Polygon") else None

    # ── 1) 주요 역사 권역 폴리곤 (창덕궁·창경궁·종묘·성균관·대한의원·영희전)
    cdg_poly = way_poly(ways[789965985]) if 789965985 in ways else box(-900, -900, -470, 95)
    cdg_poly = cdg_poly.intersection(Polygon([(-870, -950), (-390, -950), (-390, 100), (-860, 100), (-890, -200), (-905, -520)])).buffer(0)
    cgg_poly = way_poly(ways[380863257]) if 380863257 in ways else box(-480, -450, -180, 130)
    skk_poly = way_poly(ways[430182901]) if 430182901 in ways else box(-335, -880, -205, -700)
    jm_poly = Polygon([
        (-535, 180), (-340, 185), (-298, 285), (-278, 415), (-250, 545),
        (-285, 695), (-405, 708), (-490, 660), (-548, 545), (-585, 420), (-612, 300),
    ]).buffer(0)
    daehan_poly = box(-185, -162, 110, 200)
    yh_poly = box(15, -315, 195, -185)
    ind_poly = box(295, -45, 380, 45)
    palace_grounds = unary_union([cdg_poly, cgg_poly, jm_poly, skk_poly]).buffer(0)

    # ── 2) 1907 원도 6타일 실측 옛길 + 1908 대한의원 구내길 (현대 직선 도로 및 1922 신작로 0%)
    vec1 = {r["id"]: r for r in vec_all["roadsEra1"]}
    vec13 = {r["id"]: r for r in vec_all["roads1913"]}
    road_polys = []
    jongno_pts_raw = []
    lamp_lines = []

    for tid, td in topo1907["tiles"].items():
        for r in td["roads"]:
            pts = r["pts"]
            if len(pts) < 2:
                continue
            ls = LineString(pts).intersection(BX)
            if ls.is_empty or ls.length < 4.0:
                continue
            # Skip internal garden paths inside hospital core (hospital uses 1908 paths below)
            if r["cls"] == "path" and (palace_grounds.contains(ls.centroid) or daehan_poly.contains(ls.centroid)):
                continue
            if daehan_poly.buffer(-8.0).contains(ls.centroid) and r["cls"] not in ("main", "primary", "arterial", "tram_avenue", "tram_arterial"):
                continue
            w = float(r["width"])
            w_half = max(1.8, min(10.5, w * 0.48))
            road_polys.append(ls.buffer(w_half, cap_style=2))

            if r["cls"] == "tram_avenue":
                # 1907 map has red electric tramway ONLY along Jongno (SW + SE)
                for px, pz in pts:
                    jongno_pts_raw.append((float(px), float(pz)))
            if r["cls"] in ("tram_avenue", "tram_arterial", "main", "primary", "arterial"):
                lamp_lines.append((ls, w_half))

    # 1908 대한의원 구내길 (1기 원도: 정문~본관 진입로, 현관 회차로, 서남 관사길)
    hosp_front = LineString(chaikin(list(vec1["r10_hosp_front"]["pts"][:-1]) + [[1.0, 10.6]], 2))
    hosp_porch = LineString(chaikin([[x, max(z, 9.6)] for x, z in vec1["r08_hosp_porch"]["pts"]], 2))
    hosp_res = LineString(chaikin(vec13["r13_site_hosp_sw_res"]["pts"], 2))
    road_polys.extend([
        hosp_front.buffer(3.4, cap_style=2),
        hosp_porch.buffer(2.3, cap_style=1),
        hosp_res.buffer(2.3, cap_style=2),
    ])

    # Build clean continuous West->East Jongno 1907 tramway centerline
    if len(jongno_pts_raw) >= 6:
        jongno_pts_raw.sort(key=lambda p: p[0])
        binned = []
        bx_c = X_MIN
        while bx_c <= X_MAX:
            grp = [p for p in jongno_pts_raw if bx_c <= p[0] < bx_c + 45.0]
            if grp:
                binned.append((float(np.mean([p[0] for p in grp])), float(np.median([p[1] for p in grp]))))
            bx_c += 40.0
        jongno_ls = LineString(chaikin(binned, 1)).intersection(BX)
    else:
        jongno_ls = LineString([(-960, 965), (-572, 916), (-118, 862), (255, 818), (645, 804), (913, 785), (1000, 725)]).intersection(BX)

    road_union = unary_union(road_polys).intersection(BX).buffer(0)
    parts = lambda r: list(getattr(r, "geoms", [r]))
    porch_cut = box(-24.0, -15.0, 25.0, 8.2)
    road_clean = road_union.difference(porch_cut).buffer(0)
    road_border = road_clean.boundary.buffer(0.68).intersection(BX)

    road_board_layers = []
    for i, (lv, reg) in enumerate(zip(levels, regs)):
        if reg.is_empty or not road_clean.intersects(reg):
            continue
        nxt = regs[i + 1] if i + 1 < len(regs) else Polygon()
        rf = road_clean.intersection(reg)
        if not nxt.is_empty and not rf.is_empty:
            rf = rf.difference(nxt)
        rb = road_border.intersection(reg)
        if not nxt.is_empty and not rb.is_empty:
            rb = rb.difference(nxt)
        if rf.area < 4.0 and rb.area < 2.0:
            continue

        def poly_objs(geom, min_a=2.0):
            out = []
            for p in parts(geom):
                if p.geom_type != "Polygon" or p.area < min_a:
                    continue
                ps = p.simplify(0.45, preserve_topology=True)
                for sub in parts(ps):
                    if sub.geom_type != "Polygon" or sub.area < min_a:
                        continue
                    ext = [[round(x, 2), round(-z, 2)] for x, z in list(sub.exterior.coords)[:-1]]
                    if len(ext) < 3:
                        continue
                    holes = []
                    for h in sub.interiors:
                        if Polygon(h).area >= min_a:
                            hl = [[round(x, 2), round(-z, 2)] for x, z in list(h.coords)[:-1]]
                            if len(hl) >= 3:
                                holes.append(hl)
                    out.append({"ext": ext, "holes": holes})
            return out

        road_board_layers.append({
            "z_top": round(lv, 3),
            "fill_polys": poly_objs(rf, 4.0),
            "edge_polys": poly_objs(rb, 1.5),
        })

    # Jongno tramway path sampled along exact 1922 2m board tops
    tram_samples = []
    total_len = jongno_ls.length
    n_samp = max(20, int(total_len / 12.0))
    for k in range(n_samp + 1):
        pt = jongno_ls.interpolate(total_len * k / n_samp)
        zt = board_at(pt.x, pt.y)
        tram_samples.append([round(pt.x, 1), round(-pt.y, 1), round(zt, 2)])

    # ── 3) 1907 원도 6타일 실측 청록색 하천 + 궁궐 연못
    water_polys = []
    for tid, td in topo1907["tiles"].items():
        for s in td["streams"]:
            pts = s["pts"]
            if s["pond"] and len(pts) >= 3:
                p = Polygon(pts).buffer(0)
                if not p.is_empty and p.area >= 12.0:
                    water_polys.append(p)
            elif len(pts) >= 2:
                ls = LineString(pts).intersection(BX)
                if not ls.is_empty and ls.length >= 4.0:
                    w = max(2.2, min(32.0, float(s["width"] or 5.0)))
                    water_polys.append(ls.buffer(w * 0.5, cap_style=2))
    # Palace garden ponds (애련지·관람지 등 소연못 보완)
    for wid in (614403297, 788178726, 614403295):
        if wid in ways:
            p = way_poly(ways[wid])
            if p is not None:
                water_polys.append(p)
    water_union = unary_union(water_polys).intersection(BX).buffer(0)

    water_board_layers = []
    for i, (lv, reg) in enumerate(zip(levels, regs)):
        if reg.is_empty or not water_union.intersects(reg):
            continue
        nxt = regs[i + 1] if i + 1 < len(regs) else Polygon()
        wf = water_union.intersection(reg)
        if not nxt.is_empty and not wf.is_empty:
            wf = wf.difference(nxt)
        if wf.area < 8.0:
            continue
        wpolys = []
        for p in parts(wf):
            if p.geom_type != "Polygon" or p.area < 8.0:
                continue
            ps = p.simplify(0.5, preserve_topology=True)
            for sub in parts(ps):
                if sub.geom_type != "Polygon" or sub.area < 8.0:
                    continue
                ext = [[round(x, 2), round(-z, 2)] for x, z in list(sub.exterior.coords)[:-1]]
                if len(ext) >= 3:
                    holes = [[[round(x, 2), round(-z, 2)] for x, z in list(h.coords)[:-1]] for h in sub.interiors if Polygon(h).area >= 8.0]
                    wpolys.append({"ext": ext, "holes": [hl for hl in holes if len(hl) >= 3]})
        if wpolys:
            water_board_layers.append({"z_top": round(lv, 3), "polys": wpolys})

    # ── 4) 한양도성 성곽 & 궁장
    def sample_wall_3d(pts_xz, step=8.0, thickness=3.4, height=6.5, kind="fortress"):
        ls = LineString(pts_xz).intersection(BX)
        if ls.is_empty:
            return []
        segs_out = []
        for sub in (ls.geoms if hasattr(ls, "geoms") else [ls]):
            if sub.geom_type != "LineString" or sub.length < 4.0:
                continue
            n = max(2, int(round(sub.length / step)))
            spts = []
            for k in range(n + 1):
                pt = sub.interpolate(sub.length * k / n)
                zt = board_at(pt.x, pt.y)
                spts.append([round(pt.x, 2), round(-pt.y, 2), round(zt, 2)])
            segs_out.append({"kind": kind, "width": thickness, "height": height, "pts": spts})
        return segs_out

    walls_out = []
    for wid in (348874724, 348885647, 382251766, 348885648, 607913404, 771695716):
        if wid in ways:
            walls_out.extend(sample_wall_3d(way_pts(ways[wid]), step=7.0, thickness=3.6, height=6.8, kind="fortress"))
    walls_out.extend(sample_wall_3d([(871.0, -203.7), (871.6, -237.6)], step=6.0, thickness=3.6, height=6.8, kind="fortress"))
    walls_out.extend(sample_wall_3d([(456.1, -997.6), (441.2, -1044.6)], step=6.0, thickness=3.6, height=6.8, kind="fortress"))
    walls_out.extend(sample_wall_3d([(943.6, 752.6), (948.0, 788.0)], step=6.0, thickness=3.6, height=6.8, kind="fortress"))

    for wid in (301282735, 777541669, 1488534059, 788842856, 788842857, 788842858, 788842860, 788842861, 788901981, 788901982, 986149361):
        if wid in ways:
            walls_out.extend(sample_wall_3d(way_pts(ways[wid]), step=8.0, thickness=1.8, height=3.6, kind="palace_wall"))
    if skk_poly is not None:
        walls_out.extend(sample_wall_3d(list(skk_poly.exterior.coords), step=8.0, thickness=1.6, height=3.2, kind="palace_wall"))

    # ── 5) TIER 1 & TIER 2 역사 건축물 배치 (기존 1기 GLB + 창덕궁/종묘/성균관/성문 전각)
    daehan_ids = set("""daehan_main daehan_main_side_ramps_1908 pharm_1908 ward_aux_se_1916 ward_w1 ward_w2 ward_w3 ward_e1 ward_e2 ward_e3
    kitchen_1908 iso_1908 corridor_w corridor_e corridor_kitchen_1908 corridor_x_mid_1916 charity_ward_sw_1916 charity_ward_corridor
    west_clinic_s1_1916 west_clinic_w1_1916 official_res_1 official_res_2 official_res_3 official_res_4 daehan_main_gate_1908""".split())

    existing_glbs = []
    existing_footprints = []
    for bid, b in blds_all.items():
        if 1 not in (b.get("eras") or []) or bid in daehan_ids:
            continue
        m = manifest.get(bid)
        if not m or not m.get("url"):
            continue
        cx, cz = b["center"]
        off = m.get("offset") or [0, 0, 0]
        zt = board_at(cx, cz)
        group = "yeonghuijeon" if "yonghuijeon" in bid or bid == "hamchunmun" else (
            "industrial" if bid == "w776794476" else (
                "jongmyo" if bid in ("w170403802", "w170403820") else "changgyeonggung"
            )
        )
        existing_glbs.append({
            "id": bid, "name": b["name"], "group": group,
            "glb": str((ROOT / "viewer" / m["url"].lstrip("./")).resolve()),
            "loc": [round(cx + off[0], 3), round(-(cz + off[2]), 3), round(zt, 3)],
            "rot": m.get("rotationY") or 0.0,
            "scale": m.get("scale") or [1, 1, 1],
        })
        if b.get("plan"):
            existing_footprints.append(Polygon(b["plan"]).buffer(1.5))
    existing_fp_union = unary_union(existing_footprints) if existing_footprints else Polygon()

    EXCLUDE_NAME_KW = ("매표소", "화장실", "관리소", "전시관", "시민센터", "주차장", "안내", "카페", "기념품", "매점", "교육관", "대학교", "노천극장", "기숙사", "하우스")
    HIGH_HALL_KW = ("인정전", "돈화문", "대조전", "희정당", "선정전", "주합루", "영녕전", "대성전", "명륜당", "비천당", "구선원전")
    palace_masses = []
    for wid, w in ways.items():
        tags = w.get("tags") or {}
        if "building" not in tags and tags.get("historic") not in ("city_gate", "shrine", "palace"):
            continue
        nm = tags.get("name") or tags.get("name:ko") or ""
        if any(k in nm for k in EXCLUDE_NAME_KW):
            continue
        p = way_poly(w)
        if p is None or p.area < 14.0 or p.area > 4500.0 or not BX.contains(p.centroid):
            continue
        if not existing_fp_union.is_empty and p.intersection(existing_fp_union).area > 0.35 * p.area:
            continue
        c = p.centroid
        zone = None
        if cdg_poly.contains(c) and c.x < -472:
            zone = "changdeokgung"
        elif jm_poly.contains(c):
            zone = "jongmyo"
        elif skk_poly.buffer(35).contains(c) and ("대성전" in nm or "명륜당" in nm or "동무" in nm or "서무" in nm or "동재" in nm or "서재" in nm or "진사" in nm or "비천당" in nm or skk_poly.contains(c)):
            zone = "sungkyunkwan"
        elif wid in (348885649,) or "혜화문" in nm:
            zone = "hyehwamun"
        elif wid in (320783808, 765957003) or "흥인지문" in nm:
            zone = "heunginjimun"
        if zone is None or (zone == "heunginjimun" and wid == 765957003):
            continue
        zt = board_at(c.x, c.y)
        is_major = any(k in nm for k in HIGH_HALL_KW) or zone in ("hyehwamun", "heunginjimun")
        coords = list(p.minimum_rotated_rectangle.exterior.coords)[:4]
        span = min(math.hypot(coords[1][0] - coords[0][0], coords[1][1] - coords[0][1]),
                   math.hypot(coords[2][0] - coords[1][0], coords[2][1] - coords[1][1]))
        if zone == "heunginjimun":
            wall_h, roof_h = 9.0, 7.5
        elif zone == "hyehwamun":
            wall_h, roof_h = 6.2, 4.8
        elif is_major:
            wall_h = 6.0 if ("인정전" in nm or "돈화문" in nm) else 4.8
            roof_h = min(6.2, max(3.2, span * 0.28))
        else:
            wall_h = 3.4 if p.area > 120 else 2.8
            roof_h = min(3.8, max(1.6, span * 0.24))
        ps = p.simplify(0.4, preserve_topology=True)
        if ps.geom_type != "Polygon" or len(list(ps.exterior.coords)) < 4:
            continue
        palace_masses.append({
            "id": f"osm_w{wid}", "name": nm or zone, "zone": zone, "major": is_major,
            "z_base": round(zt, 3), "wall_h": round(wall_h, 2), "roof_h": round(roof_h, 2),
            "ring": [[round(x, 2), round(-z, 2)] for x, z in list(ps.exterior.coords)[:-1]],
        })

    if not any(m["zone"] == "hyehwamun" for m in palace_masses):
        hx, hz = 433.1, -1055.6
        zt = board_at(hx, hz)
        ang = math.radians(-35.0)
        ca, sa = math.cos(ang), math.sin(ang)
        hw, hd = 7.5, 5.0
        ring = [[round(hx + dx * ca - dz * sa, 2), round(-(hz + dx * sa + dz * ca), 2)] for dx, dz in [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]]
        palace_masses.append({
            "id": "hyehwamun_gate", "name": "혜화문", "zone": "hyehwamun", "major": True,
            "z_base": round(zt, 3), "wall_h": 6.4, "roof_h": 5.0, "ring": ring,
        })
    print(f"Historic landmarks: {len(existing_glbs)} existing GLBs + {len(palace_masses)} palace/shrine/gate masses")

    # ── 6) TIER 3: 100% 20세기 초 실측 시가지 백색 블록 (1913 지적도 민가 351동 + 1922 원도 사선 빗금 블록 198개만!)
    # 현대 OSM 2020년대 시가지 건물은 일절 사용하지 않는다.
    fortress_buf = unary_union([
        LineString([(p[0], -p[1]) for p in w["pts"]]).buffer(12.0 if w["kind"] == "fortress" else 5.0)
        for w in walls_out
    ])
    excl_union = unary_union([
        cdg_poly.buffer(8.0), cgg_poly.buffer(8.0), jm_poly.buffer(10.0), skk_poly.buffer(12.0),
        daehan_poly.buffer(6.0), yh_poly.buffer(6.0), ind_poly.buffer(8.0),
        road_clean.buffer(3.2), water_union.buffer(4.5), fortress_buf, existing_fp_union,
    ]).buffer(0)

    # 6a) 1913 지적도 실측 민가 (houses_1913.json)
    raw_1913 = []
    h_list = h1913.get("houses", h1913) if isinstance(h1913, dict) else h1913
    for h in h_list:
        pts = h.get("plan") or h.get("pts")
        if pts and len(pts) >= 3:
            p = Polygon(pts).buffer(0)
            if not p.is_empty and p.area >= 20.0:
                raw_1913.append(p)
    h1913_excl = unary_union([p.buffer(6.0, quad_segs=1) for p in raw_1913]).buffer(0) if raw_1913 else Polygon()

    # 6b) 1907 지형도 6타일 도로 구획 시가지 폴리곤 (207개)
    urban_1907_polys = []
    for tid, td in topo1907["tiles"].items():
        for u in td["urban_zones"]:
            p = Polygon(u["ring"]).buffer(0)
            if not p.is_empty and p.area >= 60.0:
                urban_1907_polys.append(p)
    urban_1907_union = unary_union(urban_1907_polys).intersection(BX.buffer(-12.0)).difference(excl_union).buffer(0)
    urban_1907_net = urban_1907_union.difference(h1913_excl).buffer(0) if not h1913_excl.is_empty else urban_1907_union

    # Subdivide each 1907 urban zone strictly inside its footprint into 1908 courtyard-scale architectural blocks
    rng_u = np.random.default_rng(1908)
    raw_urban = list(raw_1913)
    for zone_p in parts(urban_1907_net):
        if zone_p.geom_type != "Polygon" or zone_p.area < 80.0:
            continue
        if zone_p.area <= 620.0:
            raw_urban.append(zone_p)
            continue
        # Orient subdivision grid to the block's dominant edge angle
        mrr = list(zone_p.minimum_rotated_rectangle.exterior.coords)[:4]
        e0 = (mrr[1][0] - mrr[0][0], mrr[1][1] - mrr[0][1])
        e1 = (mrr[2][0] - mrr[1][0], mrr[2][1] - mrr[1][1])
        dom = e0 if math.hypot(*e0) >= math.hypot(*e1) else e1
        ang_deg = math.degrees(math.atan2(dom[1], dom[0]))
        cx, cy = zone_p.centroid.x, zone_p.centroid.y
        rot_p = shp_rotate(zone_p, -ang_deg, origin=(cx, cy))
        rx0, ry0, rx1, ry1 = rot_p.bounds
        x = rx0
        while x < rx1 - 6.0:
            w_blk = float(rng_u.uniform(17.0, 25.0))
            y = ry0 + float(rng_u.uniform(0.0, 6.0))
            while y < ry1 - 6.0:
                h_blk = float(rng_u.uniform(14.0, 22.0))
                gap = float(rng_u.uniform(3.2, 5.2))
                tile = box(x + gap * 0.5, y + gap * 0.5, x + w_blk - gap * 0.5, y + h_blk - gap * 0.5)
                if rng_u.random() < 0.45 and w_blk > 16 and h_blk > 15:
                    cw, ch = (w_blk - gap) * float(rng_u.uniform(0.42, 0.55)), (h_blk - gap) * float(rng_u.uniform(0.42, 0.55))
                    qx = (x + w_blk - gap * 0.5 - cw) if rng_u.random() < 0.5 else (x + gap * 0.5)
                    qy = (y + h_blk - gap * 0.5 - ch) if rng_u.random() < 0.5 else (y + gap * 0.5)
                    tile = tile.difference(box(qx, qy, qx + cw, qy + ch)).buffer(0)
                clipped = rot_p.intersection(tile).buffer(0)
                for sub in parts(clipped):
                    if sub.geom_type == "Polygon" and sub.area >= 65.0:
                        raw_urban.append(shp_rotate(sub, ang_deg, origin=(cx, cy)))
                y += h_blk
            x += w_blk

    print(f"Building {len(raw_urban)} 1907/1913 urban blocks (351 from 1913 cadastral + subdivided 1907 road-bounded zones)...", flush=True)
    urban_blocks = []
    rng_h = np.random.default_rng(1909)
    for p in raw_urban:
        p = p.difference(excl_union).buffer(0)
        for sub in parts(p):
            if sub.geom_type != "Polygon" or sub.area < 55.0 or sub.area > 2600.0:
                continue
            ps = sub.simplify(0.85, preserve_topology=True)
            if ps.geom_type != "Polygon" or ps.area < 55.0:
                continue
            c = ps.centroid
            zt = board_at(c.x, c.y)
            near_jongno = abs(c.y - 835.0) < 110.0
            h_block = float(rng_h.uniform(4.6, 5.6) if near_jongno else rng_h.uniform(3.6, 4.7))
            ring = [[round(x, 2), round(-z, 2)] for x, z in list(ps.exterior.coords)[:-1]]
            if len(ring) >= 3:
                urban_blocks.append({
                    "z_base": round(zt, 3), "height": round(h_block, 2),
                    "near_jongno": near_jongno, "ring": ring,
                })
    print(f"Final early-20th-c white urban mass blocks: {len(urban_blocks)}")

    # ── 7) 종로 및 주요 1922 간선 가로 야간 미세 등불 포인트
    street_lamps = []
    seen_lamp = set()
    # Jongno dense both sides
    n_j = max(2, int(jongno_ls.length / 52.0))
    for k in range(1, n_j):
        d0 = jongno_ls.length * k / n_j
        p0 = jongno_ls.interpolate(d0)
        p1 = jongno_ls.interpolate(min(jongno_ls.length, d0 + 2.0))
        dx, dz = p1.x - p0.x, p1.y - p0.y
        ll = math.hypot(dx, dz) or 1.0
        nx_v, nz_v = -dz / ll, dx / ll
        side = 1.0 if (k % 2 == 0) else -1.0
        lx, lz = p0.x + nx_v * 11.5 * side, p0.y + nz_v * 11.5 * side
        if X_MIN + 20 <= lx <= X_MAX - 20 and Z_MIN + 20 <= lz <= Z_MAX - 20:
            street_lamps.append([round(lx, 1), round(-lz, 1), round(board_at(lx, lz) + 4.5, 2), 1.0])
            seen_lamp.add((round(lx / 35), round(lz / 35)))
    # Other main arteries
    for ls, wh in lamp_lines:
        if ls.length < 100.0:
            continue
        n = max(2, int(ls.length / 82.0))
        for k in range(1, n):
            d0 = ls.length * k / n
            p0 = ls.interpolate(d0)
            p1 = ls.interpolate(min(ls.length, d0 + 2.0))
            dx, dz = p1.x - p0.x, p1.y - p0.y
            ll = math.hypot(dx, dz) or 1.0
            nx_v, nz_v = -dz / ll, dx / ll
            side = 1.0 if (k % 2 == 0) else -1.0
            lx, lz = p0.x + nx_v * (wh + 1.5) * side, p0.y + nz_v * (wh + 1.5) * side
            key = (round(lx / 35), round(lz / 35))
            if key not in seen_lamp and X_MIN + 20 <= lx <= X_MAX - 20 and Z_MIN + 20 <= lz <= Z_MAX - 20:
                seen_lamp.add(key)
                street_lamps.append([round(lx, 1), round(-lz, 1), round(board_at(lx, lz) + 4.5, 2), 0.68])

    landmark_glows = []
    for gx_l, gz_l, dz_l, gr_l in [
        (-795.0,  64.8, 9.0, 3.2),   # 돈화문
        (-693.3, -113.7, 10.0, 3.8), # 인정전
        (-226.2, -46.3, 9.0, 2.8),   # 홍화문
        (-358.2, -36.5, 9.0, 3.2),   # 명정전
        (-436.0, 393.7, 8.0, 3.2),   # 종묘 정전
        (  82.4, -227.8, 7.0, 2.5),  # 영희전 함춘문
        (-267.4, -781.7, 9.0, 3.0),  # 성균관 대성전
        ( 433.1, -1055.6, 10.0, 3.4),# 혜화문
        ( 948.0,  813.0, 11.0, 3.8), # 흥인지문
    ]:
        landmark_glows.append([round(gx_l, 1), round(-gz_l, 1), round(board_at(gx_l, gz_l) + dz_l, 2), gr_l])

    return {
        "road_boards": road_board_layers,
        "tram_path": tram_samples,
        "water_boards": water_board_layers,
        "walls": walls_out,
        "existing_glbs": existing_glbs,
        "palace_masses": palace_masses,
        "urban_blocks": urban_blocks,
        "street_lamps": street_lamps,
        "landmark_glows": landmark_glows,
        "road_union": road_clean,
        "water_union": water_union,
        "urban_1907_union": urban_1907_union,
    }


def save_verification_overlays(gx, gz, H, levels, regs, feat):
    """1907 원도 위 최종 10m/20m 등고선·도로·물길·시가지 겹침 검수 그림과 평면도를 저장한다."""
    plt.rcParams["font.family"] = ["AppleGothic", "Apple SD Gothic Neo", "sans-serif"]
    plt.rcParams["axes.unicode_minus"] = False
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MPath

    def draw_poly_with_holes(ax_, poly, **kw):
        verts, codes = [], []
        for ring in [poly.exterior, *poly.interiors]:
            coords = list(ring.coords)
            verts.extend(coords)
            codes.extend([MPath.MOVETO] + [MPath.LINETO] * (len(coords) - 2) + [MPath.CLOSEPOLY])
        ax_.add_patch(PathPatch(MPath(verts, codes), **kw))

    parts = lambda r: list(getattr(r, "geoms", [r]))

    # 1) Direct overlay of reconstructed 10m ASL contours on warped 1907 1:10,000 map!
    m07_path = TOPO1907_DIR / "map1907_wide_1p0.jpg"
    if m07_path.exists():
        m07 = np.array(Image.open(m07_path).convert("RGB"))
        H_asl = H - DATUM_OFFSET_M
        fig, ax = plt.subplots(figsize=(14, 15.8), dpi=130)
        ax.imshow(m07, extent=[X_MIN, X_MAX, Z_MAX, Z_MIN], alpha=0.88)
        lv_10 = np.arange(20.0, 125.0, 10.0)
        lv_20 = np.arange(20.0, 125.0, 20.0)
        ax.contour(gx, gz, H_asl, levels=lv_10, colors="#00b4ff", linewidths=1.0, alpha=0.92)
        cs20 = ax.contour(gx, gz, H_asl, levels=lv_20, colors="#e60026", linewidths=1.7, alpha=0.95)
        ax.clabel(cs20, inline=True, fontsize=9, fmt="%.0fm")
        ax.set_xlim(X_MIN, X_MAX)
        ax.set_ylim(Z_MAX, Z_MIN)
        ax.set_aspect("equal")
        ax.set_title("Reconstructed 1907 Contours (Cyan=10m, Red=20m ASL) Overlaid Directly on 1907 1:10,000 Map", fontsize=12)
        fig.tight_layout()
        fig.savefig(TOPO1907_DIR / "verify_final_contours_on_1907.jpg", dpi=130)
        plt.close(fig)

        # 2) Direct overlay of 1907 roads, streams, and urban blocks on 1907 map!
        fig, ax = plt.subplots(figsize=(14, 15.8), dpi=130)
        ax.imshow(m07, extent=[X_MIN, X_MAX, Z_MAX, Z_MIN], alpha=0.72)
        for p in parts(feat["urban_1907_union"]):
            if p.geom_type == "Polygon":
                draw_poly_with_holes(ax, p, fc="#ffe14d", ec="#b38f00", lw=0.5, alpha=0.45)
        for p in parts(feat["road_union"]):
            if p.geom_type == "Polygon":
                draw_poly_with_holes(ax, p, fc="#ff3b5c", ec="#8c001a", lw=0.4, alpha=0.55)
        for p in parts(feat["water_union"]):
            if p.geom_type == "Polygon":
                draw_poly_with_holes(ax, p, fc="#0095ff", ec="#004d99", lw=0.5, alpha=0.78)
        ax.set_xlim(X_MIN, X_MAX)
        ax.set_ylim(Z_MAX, Z_MIN)
        ax.set_aspect("equal")
        ax.set_title("Final 1907 Roads (Red), 1907 Streams (Blue), 1907 Urban Blocks (Yellow) on 1907 Map", fontsize=12)
        fig.tight_layout()
        fig.savefig(TOPO1907_DIR / "verify_final_features_on_1907.jpg", dpi=130)
        plt.close(fig)
        print("Saved 1907 direct verification overlays in:", TOPO1907_DIR)

    # 3) Clean architectural model plan preview
    fig, ax = plt.subplots(figsize=(14, 15.5), dpi=130)
    n = len(regs)
    for i, r in enumerate(regs):
        if r.is_empty:
            continue
        col = str(0.95 - 0.36 * (i / max(1, n - 1)))
        for p in parts(r):
            if p.geom_type == "Polygon":
                draw_poly_with_holes(ax, p, fc=col, ec="#999999", lw=0.22)
    for p in parts(feat["water_union"]):
        if p.geom_type == "Polygon":
            draw_poly_with_holes(ax, p, fc="#8eb4cc", ec="#4f7c96", lw=0.45, alpha=0.88)
    for p in parts(feat["road_union"]):
        if p.geom_type == "Polygon":
            draw_poly_with_holes(ax, p, fc="#d6d2c8", ec="#303030", lw=0.45, alpha=0.90)
    for ub in feat["urban_blocks"]:
        xs = [pt[0] for pt in ub["ring"]] + [ub["ring"][0][0]]
        zs = [-pt[1] for pt in ub["ring"]] + [-ub["ring"][0][1]]
        ax.fill(xs, zs, fc="#ffffff", ec="#7a7a7a", lw=0.3, alpha=0.92)
    for pm in feat["palace_masses"]:
        xs = [pt[0] for pt in pm["ring"]] + [pm["ring"][0][0]]
        zs = [-pt[1] for pt in pm["ring"]] + [-pm["ring"][0][1]]
        ax.fill(xs, zs, fc="#596068" if pm["major"] else "#767d85", ec="#222", lw=0.45)
    for g_item in feat["existing_glbs"]:
        x, z = g_item["loc"][0], -g_item["loc"][1]
        ax.plot(x, z, "s", color="#4a6b5d" if g_item["group"] == "yeonghuijeon" else "#505963", ms=4.5)
    daehan_place = json.loads((ROOT / "blender/arch_model_1908/placement_1908.json").read_text())
    for p in daehan_place:
        ax.plot(p["loc"][0], -p["loc"][1], "s", color="#b83b24", ms=5.5)
    for w in feat["walls"]:
        xs = [pt[0] for pt in w["pts"]]
        zs = [-pt[1] for pt in w["pts"]]
        ax.plot(xs, zs, color="#7a3e28" if w["kind"] == "fortress" else "#444444", lw=2.2 if w["kind"] == "fortress" else 1.0)
    tx = [pt[0] for pt in feat["tram_path"]]
    tz = [-pt[1] for pt in feat["tram_path"]]
    ax.plot(tx, tz, color="#c87a19", lw=1.4, ls="--")
    for txt, lx, lz, col in [
        ("대한의원", 0, 0, "#a82914"), ("영희전", 85, -240, "#2f5241"),
        ("창경궁", -340, -60, "#222"), ("창덕궁", -680, -130, "#222"),
        ("종묘", -440, 410, "#222"), ("종로 (전차선)", -20, 845, "#8f4f08"),
        ("청계천", 40, 995, "#2b5e7a"), ("성균관", -275, -815, "#222"),
        ("혜화문", 433, -1056, "#7a2c14"), ("낙산·한양도성", 820, -240, "#7a2c14"),
        ("흥인지문", 948, 800, "#7a2c14"), ("공업전습소", 328, -5, "#2f5241"),
    ]:
        ax.text(lx, lz, txt, fontsize=10, fontweight="bold", color=col, ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.22", fc="white", ec=col, alpha=0.86, lw=0.8))
    ax.set_xlim(X_MIN - 20, X_MAX + 20)
    ax.set_ylim(Z_MAX + 20, Z_MIN - 20)
    ax.set_aspect("equal")
    ax.set_title("1908 Wide Architectural Model Plan — 1907 Topography (1907 1:10k + 1908 1:600)", fontsize=12)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "preview_wide_plan.png")
    plt.close(fig)
    print("Saved preview plan:", OUT_DIR / "preview_wide_plan.png")


def main():
    topo1907 = json.loads((DATA_OUT / "topo_1907_merged.json").read_text(encoding="utf-8"))
    blds_all = {b["id"]: b for b in json.loads((ROOT / "viewer/data/buildings.json").read_text(encoding="utf-8"))}
    daehan_place = json.loads((ROOT / "blender/arch_model_1908/placement_1908.json").read_text(encoding="utf-8"))
    daehan_cuts = []
    for p in daehan_place:
        if p["id"] in ("daehan_main_gate_1908", "daehan_main_side_ramps_1908"):
            continue
        b = blds_all[p["id"]]
        poly = Polygon(b["plan"]).buffer(1.2, join_style=2)
        cap_z = DAEHAN_PLATEAU_M if b["groundY"] > 50.5 else round(b["groundY"] + 0.8, 2)
        daehan_cuts.append((poly, cap_z))

    gx, gz, GX, GZ, H = build_early20c_height_grid(topo1907)
    levels, regs, boards_json = extract_2m_boards(gx, gz, H, daehan_cuts)
    board_at = make_board_sampler(gx, gz, H, levels)
    feat = extract_early20c_features(topo1907, gx, gz, H, board_at, levels, regs)

    daehan_wide = []
    for p in daehan_place:
        cx, cz_three = p["loc"][0], -p["loc"][1]
        b = blds_all[p["id"]]
        if b["groundY"] > 50.5:
            zt = DAEHAN_PLATEAU_M
        elif p["id"] in ("charity_ward_sw_1916", "charity_ward_corridor", "west_clinic_s1_1916"):
            zt = board_at(-123.9, 79.8)
        else:
            zt = board_at(cx, cz_three)
        daehan_wide.append({
            **p,
            "wide_z": round(zt, 3),
            "dz_from_closeup": round(zt - p["loc"][2], 4),
        })

    (DATA_OUT / "boards_wide_1908.json").write_text(json.dumps({
        "bounds": {"x_min": X_MIN, "x_max": X_MAX, "z_min": Z_MIN, "z_max": Z_MAX},
        "step_m": STEP_M,
        "daehan_plateau_m": DAEHAN_PLATEAU_M,
        "source": "1907 1:10,000 Latest Map of Keijo (6 tiles) + 1908 1:600 Daehan Contour + 1908 Hospital Site DEM",
        "boards": boards_json,
    }, ensure_ascii=False))
    (DATA_OUT / "roads_wide_1908.json").write_text(json.dumps(feat["road_boards"], ensure_ascii=False))
    (DATA_OUT / "water_wide_1908.json").write_text(json.dumps(feat["water_boards"], ensure_ascii=False))
    (DATA_OUT / "walls_wide_1908.json").write_text(json.dumps(feat["walls"], ensure_ascii=False))
    (DATA_OUT / "landmarks_wide_1908.json").write_text(json.dumps({
        "daehan": daehan_wide,
        "existing_glbs": feat["existing_glbs"],
        "palace_masses": feat["palace_masses"],
    }, ensure_ascii=False, indent=1))
    (DATA_OUT / "urban_blocks_wide_1908.json").write_text(json.dumps(feat["urban_blocks"], ensure_ascii=False))
    (DATA_OUT / "tram_and_lamps_wide_1908.json").write_text(json.dumps({
        "tram_path": feat["tram_path"],
        "street_lamps": feat["street_lamps"],
        "landmark_glows": feat["landmark_glows"],
    }, ensure_ascii=False))

    save_verification_overlays(gx, gz, H, levels, regs, feat)
    print("DONE! All 1907-based wide model datasets written to:", DATA_OUT)


if __name__ == "__main__":
    main()
