#!/usr/bin/env python3
"""
Automatic 2D-3D Feature Matcher & Zero-Manual Shift-Lens PnP Engine.
Pure NumPy + Pillow (zero external CV dependencies).

Pipeline:
  1) Parse real 3D Blender GLB triangle meshes in exact Three.js world coordinates.
  2) Build a compact index of calibrated reference photos (viewer/data/photo_presets.json):
     - Multi-scale DoG + Upright 128-D RootSIFT keypoints/descriptors
     - Exact ray-triangle intersection against era-matched 3D GLB buildings -> 3D world coords
  3) Given a new archival photo:
     - Stage 1: Extract Upright RootSIFT + match against all indexed reference photos
     - Stage 2: Multi-reference Cauchy-IRLS Shift-Lens PnP (no planar Homography bottleneck)
     - Stage 3: 3D-scale-aware Guided Patch ZNCC Refinement across wide 3D building volume
     - Stage 4: Self-verification (inliers, 3D spread, RMS, physical AGL) + 3D landmark overlay
"""
import json
import math
import os
import struct
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import terrain_loader as _tl
VIEWER_DIR = os.path.join(BASE_DIR, "viewer")
BUILDINGS_PATH = os.path.join(VIEWER_DIR, "data", "buildings.json")
MANIFEST_PATH = os.path.join(VIEWER_DIR, "assets", "models", "manifest.json")
PRESETS_PATH = os.path.join(VIEWER_DIR, "data", "photo_presets.json")
DEM_PATH = os.path.join(VIEWER_DIR, "data", "dem_grid.json")
LANDMARKS_PATH = os.path.join(VIEWER_DIR, "data", "landmarks_3d.json")
DEFAULT_INDEX_PATH = os.path.join(BASE_DIR, "scripts", "photo_match_index.npz")

CORE_GLB_PRIORITY = {
    "daehan_main",
    "annex_east",
    "annex_west",
    "keijo_med_east_quad",
    "keijo_med_main",
    "keijo_med_west_basic",
    "keijo_med_north_lab",
    "outpatient_1924",
    "outpatient_rc_1932",
    "nurses_dorm_1911",
    "ward_w1",
    "ward_w2",
    "ward_e1",
    "ward_e2",
    "pharm_1908",
    "kitchen_1908",
    "keijo_hosp_surg_1930",
    "keijo_univ_law_lit",
    "keijo_univ_science_hall",
    "keijo_univ_east_lib",
    "keijo_univ_south_hall",
    "kth_main_h_west",
    "w750371347",
    "w776794476",
    "r19282599",
    "w415939728",
    "w380863263",
    "hamchunmun",
}


# ---------------------------------------------------------------------------
# 1. Camera Projection / Unprojection & DEM
# ---------------------------------------------------------------------------
def load_dem(era=None, year=None, shot_from=None, shot_to=None, year_published=None):
    return _tl.load_dem(
        era=era,
        year=year,
        shot_from=shot_from,
        shot_to=shot_to,
        year_published=year_published,
        dem_path=DEM_PATH,
    )


def sample_dem(dem, x, z):
    return _tl.sample_dem(dem, x, z)


def camera_basis_from_preset(preset):
    cam = np.array(preset["camPos"], dtype=np.float64)
    tgt = np.array(preset["target"], dtype=np.float64)
    fwd = tgt - cam
    fn = np.linalg.norm(fwd)
    fwd = fwd / fn if fn > 1e-8 else np.array([0.0, 0.0, -1.0])
    az = (math.degrees(math.atan2(fwd[0], -fwd[2])) + 360.0) % 360.0
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, float(fwd[1])))))
    right = np.array([-fwd[2], 0.0, fwd[0]], dtype=np.float64)
    rn = np.linalg.norm(right)
    right = right / rn if rn > 1e-8 else np.array([1.0, 0.0, 0.0])
    up = np.cross(right, fwd)
    return cam, fwd, right, up, az, pitch


def unproject_rays(uvs, preset):
    cam, fwd, right, up, _, _ = camera_basis_from_preset(preset)
    hfov = float(preset["hfov"])
    aspect = float(preset["aspect"])
    cxn, cyn = float(preset["principalPoint"][0]), float(preset["principalPoint"][1])
    f_u = 1.0 / (2.0 * math.tan(math.radians(hfov) * 0.5))
    f_v = f_u * aspect
    xc = (uvs[:, 0] - cxn) / f_u
    yc = (cyn - uvs[:, 1]) / f_v
    dirs = fwd[None, :] + xc[:, None] * right[None, :] + yc[:, None] * up[None, :]
    dirs = dirs / np.maximum(np.linalg.norm(dirs, axis=1, keepdims=True), 1e-12)
    return cam, dirs


def project_points_vec(pts3, cam_pos, az_deg, pitch_deg, hfov_deg, cx_norm, cy_norm, aspect):
    az = math.radians(az_deg)
    el = math.radians(pitch_deg)
    cp = math.cos(el)
    fx, fy, fz = math.sin(az) * cp, math.sin(el), -math.cos(az) * cp
    rl = math.hypot(-fz, fx)
    if rl < 1e-8:
        return np.full((len(pts3), 2), -1.0), np.zeros(len(pts3), dtype=bool), np.zeros(len(pts3))
    rx, ry, rz = -fz / rl, 0.0, fx / rl
    ux = ry * fz - rz * fy
    uy = rz * fx - rx * fz
    uz = rx * fy - ry * fx

    dxyz = pts3 - np.asarray(cam_pos, dtype=np.float64)[None, :]
    x_cam = dxyz[:, 0] * rx + dxyz[:, 1] * ry + dxyz[:, 2] * rz
    y_cam = dxyz[:, 0] * ux + dxyz[:, 1] * uy + dxyz[:, 2] * uz
    d = dxyz[:, 0] * fx + dxyz[:, 1] * fy + dxyz[:, 2] * fz
    valid = d > 0.4
    safe_d = np.where(valid, d, 1.0)
    f_u = 1.0 / (2.0 * math.tan(math.radians(hfov_deg) * 0.5))
    f_v = f_u * aspect
    u = cx_norm + f_u * (x_cam / safe_d)
    v = cy_norm - f_v * (y_cam / safe_d)
    return np.stack([u, v], axis=1), valid, d


# ---------------------------------------------------------------------------
# 2. Pure-NumPy glTF 2.0 Loader & Vectorized Ray-Triangle Intersector
# ---------------------------------------------------------------------------
def load_glb_triangles(glb_path, pos=(0, 0, 0), rot_y=0.0, scale=(1, 1, 1), skip_nodes=()):
    with open(glb_path, "rb") as f:
        data = f.read()
    magic, _, _ = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        return np.zeros((0, 3, 3), dtype=np.float64)
    off = 12
    jlen, _ = struct.unpack_from("<II", data, off)
    off += 8
    gltf = json.loads(data[off : off + jlen].decode("utf-8"))
    off += jlen
    blen, _ = struct.unpack_from("<II", data, off)
    off += 8
    blob = data[off : off + blen]

    DTYPE = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

    def read_acc(idx):
        acc = gltf["accessors"][idx]
        bv = gltf["bufferViews"][acc["bufferView"]]
        dt = np.dtype(DTYPE[acc["componentType"]])
        nc = NCOMP[acc["type"]]
        byte_off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = bv.get("byteStride", dt.itemsize * nc)
        cnt = acc["count"]
        if stride == dt.itemsize * nc:
            arr = np.frombuffer(blob, dtype=dt, count=cnt * nc, offset=byte_off)
            return arr.reshape((cnt, nc)) if nc > 1 else arr
        out = np.empty((cnt, nc), dtype=dt)
        for i in range(cnt):
            out[i] = np.frombuffer(blob, dtype=dt, count=nc, offset=byte_off + i * stride)
        return out if nc > 1 else out[:, 0]

    def node_mat(node):
        if "matrix" in node:
            return np.array(node["matrix"], dtype=np.float64).reshape((4, 4)).T
        M = np.eye(4, dtype=np.float64)
        if "translation" in node:
            M[:3, 3] = node["translation"]
        if "rotation" in node:
            x, y, z, w = node["rotation"]
            M[:3, :3] = np.array(
                [
                    [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                    [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                    [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
                ],
                dtype=np.float64,
            )
        if "scale" in node:
            M[:3, :3] = M[:3, :3] * np.array(node["scale"], dtype=np.float64)[None, :]
        return M

    cy, sy = math.cos(rot_y), math.sin(rot_y)
    W = np.array(
        [
            [cy * scale[0], 0.0, sy * scale[2], pos[0]],
            [0.0, scale[1], 0.0, pos[1]],
            [-sy * scale[0], 0.0, cy * scale[2], pos[2]],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )

    tris = []
    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])

    def visit(nidx, parent_M):
        nd = nodes[nidx]
        if nd.get("name") in skip_nodes:
            return
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            cur_M = parent_M @ node_mat(nd)
        if "mesh" in nd:
            R3 = np.ascontiguousarray(cur_M[:3, :3].T)
            t3 = cur_M[:3, 3]
            for prim in meshes[nd["mesh"]].get("primitives", []):
                if prim.get("mode", 4) != 4:
                    continue
                P = np.nan_to_num(read_acc(prim["attributes"]["POSITION"]).astype(np.float64))
                with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
                    Pw = P @ R3 + t3
                idx = read_acc(prim["indices"]).astype(np.int64) if "indices" in prim else np.arange(len(Pw), dtype=np.int64)
                idx = idx[: (len(idx) // 3) * 3].reshape(-1, 3)
                tris.append(Pw[idx])
        for ch in nd.get("children", []):
            visit(ch, cur_M)

    scene_idx = gltf.get("scene", 0)
    for root_n in gltf["scenes"][scene_idx].get("nodes", []):
        visit(root_n, W)
    return np.concatenate(tris, axis=0) if tris else np.zeros((0, 3, 3), dtype=np.float64)


class EraMeshScene:
    def __init__(self, buildings_dict, manifest_models, dem=None):
        self.buildings = buildings_dict
        self.manifest = manifest_models
        self.dem = dem
        self._dem_by_year = {}
        self._mesh_cache = {}

    def _get_dem_for(self, era, year=None):
        y_key = _tl.normalize_terrain_year(year=year, era=era)
        if y_key is None:
            if self.dem is None:
                self.dem = load_dem(era=era)
            return self.dem
        if y_key not in self._dem_by_year:
            self._dem_by_year[y_key] = load_dem(era=era, year=y_key)
        return self._dem_by_year[y_key]

    def _get_building_mesh(self, bid, era, year=None):
        y_key = _tl.normalize_terrain_year(year=year, era=era)
        turret_to = ((self.buildings.get(bid) or {}).get("turret") or {}).get("yearTo")
        skip_turret = bid == "annex_east" and turret_to is not None and y_key is not None and y_key > turret_to
        key = (bid, skip_turret, y_key)
        if key not in self._mesh_cache:
            b = self.buildings.get(bid)
            m = self.manifest.get(bid)
            if not b or not m:
                self._mesh_cache[key] = None
                return None
            dem_use = self._get_dem_for(era, year=y_key)
            gy = sample_dem(dem_use, b["center"][0], b["center"][1])
            off = m.get("offset", [0.0, 0.0, 0.0])
            sc = m.get("scale", [1.0, 1.0, 1.0])
            pos = (b["center"][0] + off[0], gy + off[1], b["center"][1] + off[2])
            glb_path = os.path.join(VIEWER_DIR, m["url"].split("?")[0].lstrip("./"))
            if not os.path.exists(glb_path):
                self._mesh_cache[key] = None
                return None
            skip_nodes = ("AnnexEast_02_OctagonalTurret",) if skip_turret else ()
            tris = load_glb_triangles(glb_path, pos=pos, rot_y=float(m.get("rotationY", 0.0)), scale=sc, skip_nodes=skip_nodes)
            if len(tris) == 0:
                self._mesh_cache[key] = None
                return None
            v0 = np.ascontiguousarray(tris[:, 0, :])
            e1 = np.ascontiguousarray(tris[:, 1, :] - v0)
            e2 = np.ascontiguousarray(tris[:, 2, :] - v0)
            flat = tris.reshape(-1, 3)
            self._mesh_cache[key] = (v0, e1, e2, flat.min(axis=0) - 0.05, flat.max(axis=0) + 0.05)
        return self._mesh_cache[key]

    def raycast_batch(self, origin, dirs, era, max_dist=1500.0, year=None):
        n_rays = len(dirs)
        best_t = np.full(n_rays, max_dist, dtype=np.float64)
        hit_mask = np.zeros(n_rays, dtype=bool)
        hit_bids = [""] * n_rays
        inv_dirs = np.where(np.abs(dirs) > 1e-12, 1.0 / np.where(np.abs(dirs) > 1e-12, dirs, 1.0), 1e12)

        for bid in CORE_GLB_PRIORITY:
            b = self.buildings.get(bid)
            if not b or era not in b.get("eras", []):
                continue
            item = self._get_building_mesh(bid, era, year=year)
            if item is None:
                continue
            v0, e1, e2, bmin, bmax = item
            t1 = (bmin[None, :] - origin[None, :]) * inv_dirs
            t2 = (bmax[None, :] - origin[None, :]) * inv_dirs
            tmin = np.maximum(np.minimum(t1, t2).max(axis=1), 0.5)
            tmax = np.minimum(np.maximum(t1, t2).min(axis=1), best_t)
            cand_idx = np.flatnonzero(tmax >= tmin)
            if len(cand_idx) == 0:
                continue

            tvec = origin[None, :] - v0
            qvec_shared = np.cross(tvec, e1)
            e2_dot_q = np.einsum("ij,ij->i", e2, qvec_shared)

            for ri in cand_idx:
                d = dirs[ri]
                h0 = d[1] * e2[:, 2] - d[2] * e2[:, 1]
                h1 = d[2] * e2[:, 0] - d[0] * e2[:, 2]
                h2 = d[0] * e2[:, 1] - d[1] * e2[:, 0]
                det = e1[:, 0] * h0 + e1[:, 1] * h1 + e1[:, 2] * h2
                valid = np.abs(det) > 1e-10
                if not np.any(valid):
                    continue
                inv_det = np.zeros_like(det)
                inv_det[valid] = 1.0 / det[valid]
                u = (tvec[:, 0] * h0 + tvec[:, 1] * h1 + tvec[:, 2] * h2) * inv_det
                m1 = valid & (u >= 0.0) & (u <= 1.0)
                if not np.any(m1):
                    continue
                idx1 = np.flatnonzero(m1)
                v = (d[0] * qvec_shared[idx1, 0] + d[1] * qvec_shared[idx1, 1] + d[2] * qvec_shared[idx1, 2]) * inv_det[idx1]
                m2 = (v >= 0.0) & ((u[idx1] + v) <= 1.0)
                if not np.any(m2):
                    continue
                idx2 = idx1[m2]
                t = e2_dot_q[idx2] * inv_det[idx2]
                m3 = (t > 0.5) & (t < best_t[ri])
                if np.any(m3):
                    best_t[ri] = float(t[m3].min())
                    hit_mask[ri] = True
                    hit_bids[ri] = bid

        return origin[None, :] + best_t[:, None] * dirs, best_t, hit_mask, hit_bids


# ---------------------------------------------------------------------------
# 3. High-Density Multi-Scale DoG + Upright 128-D RootSIFT
# ---------------------------------------------------------------------------
def _gaussian_kernel1d(sigma):
    radius = max(1, int(math.ceil(2.6 * sigma)))
    x = np.arange(-radius, radius + 1, dtype=np.float32)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    return k / k.sum()


def _gaussian_blur(img, sigma):
    if sigma < 0.25:
        return img.copy()
    k = _gaussian_kernel1d(sigma)
    r = len(k) // 2
    padded = np.pad(img, ((0, 0), (r, r)), mode="edge")
    tmp = np.zeros_like(img, dtype=np.float32)
    for i, w in enumerate(k):
        tmp += w * padded[:, i : i + img.shape[1]]
    padded2 = np.pad(tmp, ((r, r), (0, 0)), mode="edge")
    out = np.zeros_like(img, dtype=np.float32)
    for i, w in enumerate(k):
        out += w * padded2[i : i + img.shape[0], :]
    return out


def _local_contrast_normalize(gray):
    p2, p98 = np.percentile(gray, [2.0, 98.0])
    return np.clip((gray - p2) / (p98 - p2), 0.0, 1.0).astype(np.float32) if (p98 - p2) > 1e-4 else gray.astype(np.float32)


def _load_work_gray(photo_path, max_dim=960):
    im = Image.open(photo_path).convert("L")
    orig_w, orig_h = im.size
    sf = min(1.0, max_dim / max(orig_w, orig_h))
    work_w, work_h = max(64, int(round(orig_w * sf))), max(64, int(round(orig_h * sf)))
    if sf < 0.999:
        im = im.resize((work_w, work_h), Image.Resampling.LANCZOS)
    g = _local_contrast_normalize(np.asarray(im, dtype=np.float32) / 255.0)
    return g, (orig_w, orig_h), (work_w, work_h)


def extract_rootsift(image_path, max_dim=960, max_kpts=1800, dog_thresh=0.0085):
    base, (orig_w, orig_h), (work_w, work_h) = _load_work_gray(image_path, max_dim=max_dim)
    base = _gaussian_blur(base, 0.85)

    n_octaves = 5
    s_per_oct = 3
    k_mul = 2.0 ** (1.0 / s_per_oct)
    sigma0 = 1.4

    all_uv, all_desc, all_scale, all_score = [], [], [], []
    oct_img = base
    oct_scale = 1.0

    for _ in range(n_octaves):
        oh, ow = oct_img.shape
        if min(oh, ow) < 32:
            break
        gauss = [oct_img]
        prev_sig = sigma0
        for si in range(1, s_per_oct + 3):
            sig_total = sigma0 * (k_mul ** si)
            sig_inc = math.sqrt(max(0.01, sig_total * sig_total - prev_sig * prev_sig))
            gauss.append(_gaussian_blur(gauss[-1], sig_inc))
            prev_sig = sig_total
        dogs = [gauss[i + 1] - gauss[i] for i in range(len(gauss) - 1)]

        for si in range(1, s_per_oct + 1):
            d_prev, d_cur, d_next = dogs[si - 1], dogs[si], dogs[si + 1]
            c = d_cur[1:-1, 1:-1]
            cand = np.abs(c) > dog_thresh
            if not np.any(cand):
                continue
            is_max = cand & (c > 0)
            is_min = cand & (c < 0)
            for layer in (d_prev, d_cur, d_next):
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if layer is d_cur and dy == 0 and dx == 0:
                            continue
                        nb = layer[1 + dy : oh - 1 + dy, 1 + dx : ow - 1 + dx]
                        is_max &= c >= nb
                        is_min &= c <= nb
            ys, xs = np.nonzero(is_max | is_min)
            if len(ys) == 0:
                continue
            ys, xs = ys + 1, xs + 1

            sig_local = sigma0 * (k_mul ** si)
            hp = max(5, int(math.ceil(sig_local * 4.5)))
            ok = (xs >= hp) & (xs < ow - hp) & (ys >= hp) & (ys < oh - hp)
            xs, ys = xs[ok], ys[ok]
            if len(xs) == 0:
                continue

            dxx = d_cur[ys, xs + 1] + d_cur[ys, xs - 1] - 2.0 * d_cur[ys, xs]
            dyy = d_cur[ys + 1, xs] + d_cur[ys - 1, xs] - 2.0 * d_cur[ys, xs]
            dxy = 0.25 * (
                d_cur[ys + 1, xs + 1] - d_cur[ys + 1, xs - 1] - d_cur[ys - 1, xs + 1] + d_cur[ys - 1, xs - 1]
            )
            tr = dxx + dyy
            det = dxx * dyy - dxy * dxy
            good = (det > 1e-8) & ((tr * tr) < 12.1 * det)
            xs, ys = xs[good], ys[good]
            if len(xs) == 0:
                continue

            dx_g = 0.5 * (d_cur[ys, xs + 1] - d_cur[ys, xs - 1])
            dy_g = 0.5 * (d_cur[ys + 1, xs] - d_cur[ys - 1, xs])
            dxx = d_cur[ys, xs + 1] + d_cur[ys, xs - 1] - 2.0 * d_cur[ys, xs]
            dyy = d_cur[ys + 1, xs] + d_cur[ys - 1, xs] - 2.0 * d_cur[ys, xs]
            dxy = 0.25 * (
                d_cur[ys + 1, xs + 1] - d_cur[ys + 1, xs - 1] - d_cur[ys - 1, xs + 1] + d_cur[ys - 1, xs - 1]
            )
            det2 = dxx * dyy - dxy * dxy
            ox = np.clip(-(dyy * dx_g - dxy * dy_g) / np.where(np.abs(det2) > 1e-8, det2, 1.0), -0.5, 0.5)
            oy = np.clip(-(-dxy * dx_g + dxx * dy_g) / np.where(np.abs(det2) > 1e-8, det2, 1.0), -0.5, 0.5)
            xf = xs.astype(np.float32) + ox
            yf = ys.astype(np.float32) + oy
            scores = np.abs(d_cur[ys, xs]).astype(np.float32)

            if len(xf) > 550:
                top_i = np.argpartition(scores, -550)[-550:]
                xf, yf, scores = xf[top_i], yf[top_i], scores[top_i]

            g_img = gauss[si]
            gx = np.zeros_like(g_img)
            gy = np.zeros_like(g_img)
            gx[:, 1:-1] = 0.5 * (g_img[:, 2:] - g_img[:, :-2])
            gy[1:-1, :] = 0.5 * (g_img[2:, :] - g_img[:-2, :])
            mag = np.hypot(gx, gy)
            ang = np.mod((np.arctan2(gy, gx) + math.pi) * (8.0 / (2.0 * math.pi)), 8.0)

            descs = _compute_upright_sift_descriptors(mag, ang, xf, yf, sig_local)
            u = ((xf + 0.5) * oct_scale) / work_w
            v = ((yf + 0.5) * oct_scale) / work_h
            all_uv.append(np.stack([u, v], axis=1))
            all_desc.append(descs)
            all_scale.append(np.full(len(xf), (sig_local * oct_scale) / work_w, dtype=np.float32))
            all_score.append(scores)

        oct_img = gauss[s_per_oct][::2, ::2]
        oct_scale *= 2.0

    if not all_uv:
        return np.zeros((0, 2), np.float32), np.zeros((0, 128), np.float32), np.zeros((0,), np.float32), (orig_w, orig_h)

    uvs = np.concatenate(all_uv, axis=0)
    descs = np.concatenate(all_desc, axis=0)
    scales = np.concatenate(all_scale, axis=0)
    scores = np.concatenate(all_score, axis=0)

    if len(uvs) > max_kpts:
        order = np.argsort(-scores)
        gx_bin = np.clip((uvs[:, 0] * 10).astype(np.int32), 0, 9)
        gy_bin = np.clip((uvs[:, 1] * 8).astype(np.int32), 0, 7)
        cell_cap = max(25, max_kpts // 40)
        counts = np.zeros((8, 10), dtype=np.int32)
        keep, overflow = [], []
        for idx in order:
            cy_b, cx_b = gy_bin[idx], gx_bin[idx]
            if counts[cy_b, cx_b] < cell_cap:
                counts[cy_b, cx_b] += 1
                keep.append(idx)
                if len(keep) >= max_kpts:
                    break
            else:
                overflow.append(idx)
        if len(keep) < max_kpts and overflow:
            keep.extend(overflow[: max_kpts - len(keep)])
        keep = np.array(keep, dtype=np.int64)
        uvs, descs, scales = uvs[keep], descs[keep], scales[keep]

    return uvs.astype(np.float32), descs.astype(np.float32), scales.astype(np.float32), (orig_w, orig_h)


def _compute_upright_sift_descriptors(mag, ang, xf, yf, sigma):
    n = len(xf)
    oh, ow = mag.shape
    step = max(0.75, 0.72 * sigma)
    grid_1d = np.arange(16, dtype=np.float32) - 7.5
    gy_off, gx_off = np.meshgrid(grid_1d, grid_1d, indexing="ij")
    g_weight = np.exp(-(gx_off * gx_off + gy_off * gy_off) / (2.0 * 64.0)).astype(np.float32)

    ix = np.clip(np.rint(xf[:, None, None] + gx_off[None, :, :] * step).astype(np.int32), 0, ow - 1)
    iy = np.clip(np.rint(yf[:, None, None] + gy_off[None, :, :] * step).astype(np.int32), 0, oh - 1)

    m_patch = mag[iy, ix] * g_weight[None, :, :]
    a_patch = ang[iy, ix]
    b0 = np.floor(a_patch).astype(np.int32) % 8
    b1 = (b0 + 1) % 8
    frac = a_patch - np.floor(a_patch)
    w0 = m_patch * (1.0 - frac)
    w1 = m_patch * frac

    descs = np.zeros((n, 16, 8), dtype=np.float32)
    cell_idx = 0
    for cy in range(4):
        y0, y1 = cy * 4, (cy + 1) * 4
        for cx in range(4):
            x0, x1 = cx * 4, (cx + 1) * 4
            cb0 = b0[:, y0:y1, x0:x1].reshape(n, 16)
            cb1 = b1[:, y0:y1, x0:x1].reshape(n, 16)
            cw0 = w0[:, y0:y1, x0:x1].reshape(n, 16)
            cw1 = w1[:, y0:y1, x0:x1].reshape(n, 16)
            for ob in range(8):
                descs[:, cell_idx, ob] = (
                    np.where(cb0 == ob, cw0, 0.0).sum(axis=1)
                    + np.where(cb1 == ob, cw1, 0.0).sum(axis=1)
                )
            cell_idx += 1

    descs = descs.reshape(n, 128)
    descs = descs / np.maximum(np.linalg.norm(descs, axis=1, keepdims=True), 1e-7)
    descs = np.minimum(descs, 0.22)
    descs = np.sqrt(np.maximum(descs / np.maximum(np.sum(np.abs(descs), axis=1, keepdims=True), 1e-7), 0.0))
    descs = descs / np.maximum(np.linalg.norm(descs, axis=1, keepdims=True), 1e-7)
    return descs


# ---------------------------------------------------------------------------
# 4. Reference Index Builder & Loader
# ---------------------------------------------------------------------------
def build_reference_index(out_path=DEFAULT_INDEX_PATH, verbose=True):
    t0 = time.perf_counter()
    with open(PRESETS_PATH, "r", encoding="utf-8") as f:
        presets = json.load(f)
    with open(BUILDINGS_PATH, "r", encoding="utf-8") as f:
        bldgs = {b["id"]: b for b in json.load(f)}
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        mf_models = json.load(f)["models"]
    dem = load_dem()
    scene = EraMeshScene(bldgs, mf_models, dem)

    meta_list = []
    arrays = {}
    for idx, p in enumerate(presets):
        photo_full = os.path.join(VIEWER_DIR, p["photoUrl"].split("?")[0])
        if not os.path.exists(photo_full):
            continue
        uvs, descs, scales, orig_sz = extract_rootsift(photo_full, max_dim=960, max_kpts=1800)
        cam, dirs = unproject_rays(uvs.astype(np.float64), p)
        p_era = int(_tl.resolve_preset_era(p) or p["era"])
        p_year = _tl.resolve_preset_shot_year(p)
        hit_pts, hit_t, hit_mask, hit_bids = scene.raycast_batch(cam, dirs, era=p_era, year=p_year)

        keep = np.flatnonzero(hit_mask)
        arrays[f"uv_{idx}"] = uvs[keep]
        arrays[f"desc_{idx}"] = descs[keep].astype(np.float16)
        arrays[f"pts3_{idx}"] = hit_pts[keep].astype(np.float32)
        arrays[f"scale_{idx}"] = scales[keep]
        arrays[f"depth_{idx}"] = hit_t[keep].astype(np.float32)

        _, _, _, _, az, pitch = camera_basis_from_preset(p)
        bids_k = [hit_bids[i] for i in keep]
        meta_list.append(
            {
                "idx": idx,
                "id": p["id"],
                "year": p["year"],
                "era": int(p["era"]),
                "mapLayer": p["mapLayer"],
                "photoUrl": p["photoUrl"],
                "camPos": p["camPos"],
                "target": p["target"],
                "az": round(az, 3),
                "pitch": round(pitch, 3),
                "hfov": float(p["hfov"]),
                "principalPoint": p["principalPoint"],
                "aspect": float(p["aspect"]),
                "origSize": list(orig_sz),
                "totalKpts": int(len(uvs)),
                "hit3dKpts": int(len(keep)),
                "topBuildings": sorted(list(set(bids_k)))[:6],
            }
        )
        if verbose:
            print(f"  [{idx:02d}] {p['id']:28s} total={len(uvs):4d} -> 3D_hits={len(keep):4d} ({', '.join(sorted(set(bids_k))[:3])})")

    arrays["meta_json"] = np.array([json.dumps(meta_list, ensure_ascii=False)])
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    np.savez_compressed(out_path, **arrays)
    elapsed = time.perf_counter() - t0
    if verbose:
        print(f"Index saved: {out_path} ({os.path.getsize(out_path)/1024.0:.1f} KB, {len(meta_list)} presets, {elapsed:.2f}s)")
    return out_path, meta_list, elapsed


def load_reference_index(index_path=DEFAULT_INDEX_PATH):
    if not os.path.exists(index_path):
        build_reference_index(index_path, verbose=False)
    z = np.load(index_path, allow_pickle=False)
    meta = json.loads(str(z["meta_json"][0]))
    refs = []
    for m in meta:
        i = m["idx"]
        refs.append(
            {
                "meta": m,
                "uv": z[f"uv_{i}"].astype(np.float64),
                "desc": z[f"desc_{i}"].astype(np.float32),
                "pts3": z[f"pts3_{i}"].astype(np.float64),
                "scale": z[f"scale_{i}"].astype(np.float32),
                "depth": z[f"depth_{i}"].astype(np.float64) if f"depth_{i}" in z else None,
            }
        )
    return refs


# ---------------------------------------------------------------------------
# 5. Matching, Robust Cauchy-IRLS PnP & 3D-Scale-Aware Guided Patch Refinement
# ---------------------------------------------------------------------------
def _fit_homography_4pt(src, dst):
    A = np.zeros((2 * len(src), 9), dtype=np.float64)
    for i in range(len(src)):
        x, y = src[i]
        u, v = dst[i]
        A[2 * i] = [-x, -y, -1, 0, 0, 0, u * x, u * y, u]
        A[2 * i + 1] = [0, 0, 0, -x, -y, -1, v * x, v * y, v]
    try:
        _, _, vt = np.linalg.svd(A)
        H = vt[-1].reshape(3, 3)
        return H / H[2, 2] if abs(H[2, 2]) > 1e-10 else None
    except np.linalg.LinAlgError:
        return None


def ransac_homography(src_uv, dst_uv, thresh=0.065, n_iter=350, seed=42):
    n = len(src_uv)
    if n < 5:
        return None, np.zeros(n, dtype=bool)
    rng = np.random.default_rng(seed)
    src_h = np.concatenate([src_uv, np.ones((n, 1))], axis=1)
    best_inliers = np.zeros(n, dtype=bool)
    best_cnt = 0
    best_H = None
    for _ in range(n_iter):
        idx = rng.choice(n, size=4, replace=False)
        H = _fit_homography_4pt(src_uv[idx], dst_uv[idx])
        if H is None:
            continue
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            proj = src_h @ H.T
        w = proj[:, 2]
        ok = np.abs(w) > 1e-7
        errs = np.full(n, 99.0)
        if np.any(ok):
            errs[ok] = np.hypot(proj[ok, 0] / w[ok] - dst_uv[ok, 0], proj[ok, 1] / w[ok] - dst_uv[ok, 1])
        inl = errs < thresh
        cnt = int(inl.sum())
        if cnt > best_cnt:
            best_cnt = cnt
            best_inliers = inl
            best_H = H
            if cnt > 0.78 * n and cnt >= 30:
                break
    return best_H, best_inliers


def match_descriptors(q_desc, r_desc, ratio=0.86, min_sim=0.54):
    if len(q_desc) < 4 or len(r_desc) < 4:
        return np.zeros((0, 2), dtype=np.int64), np.zeros((0,), dtype=np.float32)
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        sim = q_desc @ r_desc.T
    part = np.argpartition(-sim, kth=min(2, sim.shape[1] - 1), axis=1)[:, :2]
    rows = np.arange(len(q_desc))
    s0 = sim[rows, part[:, 0]]
    s1 = sim[rows, part[:, 1]]
    swap = s1 > s0
    best_j = np.where(swap, part[:, 1], part[:, 0])
    best_s = np.where(swap, s1, s0)
    sec_s = np.where(swap, s0, s1)

    d1 = np.sqrt(np.maximum(0.0, 2.0 - 2.0 * best_s))
    d2 = np.sqrt(np.maximum(1e-8, 2.0 - 2.0 * sec_s))
    ok = (best_s >= min_sim) & ((d1 / d2) < ratio)

    q_idx = np.flatnonzero(ok)
    r_idx = best_j[q_idx]
    if len(q_idx) == 0:
        return np.zeros((0, 2), dtype=np.int64), np.zeros((0,), dtype=np.float32)

    # Keep unique best query per ref keypoint to prevent burst duplicates while keeping recall high
    best_for_r = {}
    for qi, ri in zip(q_idx, r_idx):
        sc = float(sim[qi, ri])
        if ri not in best_for_r or sc > best_for_r[ri][0]:
            best_for_r[ri] = (sc, qi)
    pairs = [(v[1], k) for k, v in best_for_r.items()]
    q_idx = np.array([p[0] for p in pairs], dtype=np.int64)
    r_idx = np.array([p[1] for p in pairs], dtype=np.int64)
    return np.stack([q_idx, r_idx], axis=1), sim[q_idx, r_idx]


def solve_robust_pnp(pts3, uvs, img_w, img_h, dem, init_seeds, mode="shift", no_agl_penalty=False, weights=None):
    aspect = img_w / img_h
    w_arr = np.ones(len(pts3), dtype=np.float64) if weights is None else np.asarray(weights, dtype=np.float64)
    bounds = [
        (-520.0, 1080.0),
        (25.0, 1400.0) if no_agl_penalty else (25.0, 220.0),
        (-450.0, 450.0),
        (-180.0, 540.0),
        (-2.2, 2.2) if mode == "shift" else (-38.0, 38.0),
        (16.0, 78.0),
        (0.16, 0.84) if mode != "modern" else (0.40, 0.60),
        (0.20, 0.92) if mode != "modern" else (0.40, 0.60),
    ]
    lo = np.array([b[0] for b in bounds], dtype=np.float64)
    hi = np.array([b[1] for b in bounds], dtype=np.float64)

    def eval_raw_errors(params, p3, uv):
        Cx, Cy, Cz, az, pitch, hfov, cxn, cyn = params
        pred, valid, _ = project_points_vec(p3, (Cx, Cy, Cz), az, pitch, hfov, cxn, cyn, aspect)
        du = np.where(valid, (pred[:, 0] - uv[:, 0]) * img_w, 1200.0)
        dv = np.where(valid, (pred[:, 1] - uv[:, 1]) * img_h, 1200.0)
        return du, dv

    def reg_terms(params):
        Cx, Cy, Cz, az, pitch, hfov, cxn, cyn = params
        gy = sample_dem(dem, Cx, Cz)
        agl = Cy - gy
        r_agl = (1.1 - agl) * 160.0 if agl < 1.1 else ((agl - 45.0) * 40.0 if (not no_agl_penalty and agl > 45.0) else 0.0)
        if mode == "shift":
            return np.array([r_agl, pitch * 5.5, (cxn - 0.50) * 18.0, (cyn - 0.62) * 4.0], dtype=np.float64)
        if mode == "modern":
            return np.array([r_agl, (cxn - 0.50) * 160.0, (cyn - 0.50) * 160.0, 0.0], dtype=np.float64)
        return np.array([r_agl, (cxn - 0.50) * 20.0, (cyn - 0.55) * 16.0, pitch * 0.8], dtype=np.float64)

    def lm_optimize(x0, p3, uv, pw, cauchy_c=None, n_iter=80):
        x = np.clip(np.array(x0, dtype=np.float64), lo, hi)
        lam = 1e-2
        eps = 1e-5

        def res_vec(xv):
            du, dv = eval_raw_errors(xv, p3, uv)
            if cauchy_c is not None:
                e2 = du * du + dv * dv
                s = e2 / (cauchy_c * cauchy_c)
                w = np.where(s > 1e-9, np.sqrt(np.log1p(s) / np.maximum(s, 1e-9)), 1.0)
                du = du * w * pw
                dv = dv * w * pw
            else:
                du = du * pw
                dv = dv * pw
            return np.concatenate([du, dv, reg_terms(xv)])

        r = res_vec(x)
        cost = float(r @ r)
        J = np.empty((len(r), 8), dtype=np.float64)
        I8 = np.eye(8, dtype=np.float64)

        for _ in range(n_iter):
            for j in range(8):
                xp = x.copy()
                xp[j] += eps
                J[:, j] = (res_vec(xp) - r) / eps
            with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
                A = J.T @ J + lam * I8
                g = J.T @ r
            try:
                dx = -np.linalg.solve(A, g)
            except np.linalg.LinAlgError:
                break
            xn = np.clip(x + dx, lo, hi)
            rn = res_vec(xn)
            cn = float(rn @ rn)
            if cn < cost:
                if abs(cost - cn) < 1e-5:
                    x, r, cost = xn, rn, cn
                    break
                x, r, cost = xn, rn, cn
                lam = max(1e-6, lam * 0.45)
            else:
                lam = min(1e6, lam * 5.0)
        return x, cost

    stage1 = []
    for s in init_seeds:
        xs, cs = lm_optimize(s, pts3, uvs, w_arr, cauchy_c=32.0, n_iter=45)
        stage1.append((cs, xs))
    stage1.sort(key=lambda t: t[0])

    best_x, best_c = None, 1e30
    for _, xs in stage1[:3]:
        xf, cf = lm_optimize(xs, pts3, uvs, w_arr, cauchy_c=9.0, n_iter=90)
        if cf < best_c:
            best_x, best_c = xf, cf

    du, dv = eval_raw_errors(best_x, pts3, uvs)
    errs = np.hypot(du, dv)
    inlier_thresh = max(12.0, 0.0115 * math.hypot(img_w, img_h))
    inl = errs <= inlier_thresh
    if inl.sum() >= 7:
        best_x, _ = lm_optimize(best_x, pts3[inl], uvs[inl], w_arr[inl], cauchy_c=None, n_iter=120)
        du, dv = eval_raw_errors(best_x, pts3, uvs)
        errs = np.hypot(du, dv)
        tight_thresh = max(8.5, 0.0085 * math.hypot(img_w, img_h))
        inl2 = errs <= tight_thresh
        if inl2.sum() >= 9:
            best_x, _ = lm_optimize(best_x, pts3[inl2], uvs[inl2], w_arr[inl2], cauchy_c=None, n_iter=120)
            du, dv = eval_raw_errors(best_x, pts3, uvs)
            errs = np.hypot(du, dv)
            inl = errs <= tight_thresh

    return best_x, inl, errs


def _compute_grad_mag_img(gray):
    g = _gaussian_blur(gray, 0.8)
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:-1] = 0.5 * (g[:, 2:] - g[:, :-2])
    gy[1:-1, :] = 0.5 * (g[2:, :] - g[:-2, :])
    return np.hypot(gx, gy)


def guided_patch_refinement(photo_path, x_init, ref_candidates, img_w, img_h, max_anchors_per_ref=75):
    """
    3D-scale-aware Guided Patch ZNCC Refinement:
    Projects wide-volume 3D points from top reference photo(s) into the new photo using x_init,
    resamples reference gradient-magnitude + intensity patches at exact 3D depth/focal scale ratio,
    and locates subpixel peak correlation inside a local search window.
    """
    q_gray, _, (qw, qh) = _load_work_gray(photo_path, max_dim=960)
    q_grad = _compute_grad_mag_img(q_gray)
    q_aspect = img_w / img_h
    q_fu = 1.0 / (2.0 * math.tan(math.radians(float(x_init[5])) * 0.5))

    new_pts3, new_uvs, new_weights = [], [], []
    patch_r = 7  # 15x15 template
    search_r = 14  # +-14 work pixels search window
    p_grid = np.arange(-patch_r, patch_r + 1, dtype=np.float32)
    py_off, px_off = np.meshgrid(p_grid, p_grid, indexing="ij")  # (15, 15)

    for cand in ref_candidates[:2]:
        ref = cand["ref"]
        rm = ref["meta"]
        ref_photo = os.path.join(VIEWER_DIR, rm["photoUrl"].split("?")[0])
        if not os.path.exists(ref_photo):
            continue
        r_gray, _, (rw, rh) = _load_work_gray(ref_photo, max_dim=960)
        r_grad = _compute_grad_mag_img(r_gray)
        r_fu = 1.0 / (2.0 * math.tan(math.radians(float(rm["hfov"])) * 0.5))

        # Project all 3D points of reference into new photo with x_init
        pred_uv, val, d_new = project_points_vec(
            ref["pts3"], x_init[:3], x_init[3], x_init[4], x_init[5], x_init[6], x_init[7], q_aspect
        )
        in_view = val & (pred_uv[:, 0] > 0.04) & (pred_uv[:, 0] < 0.96) & (pred_uv[:, 1] > 0.04) & (pred_uv[:, 1] < 0.96)
        idx_v = np.flatnonzero(in_view)
        if len(idx_v) < 10:
            continue

        # Select spatially well-distributed anchors across 3D building volume (not just one facade!)
        sel = []
        occupied = set()
        # Sort by gradient strength in ref image
        rx_all = np.clip((ref["uv"][idx_v, 0] * rw).astype(np.int32), 0, rw - 1)
        ry_all = np.clip((ref["uv"][idx_v, 1] * rh).astype(np.int32), 0, rh - 1)
        g_strength = r_grad[ry_all, rx_all]
        order = np.argsort(-g_strength)
        for oi in order:
            ii = idx_v[oi]
            p3 = ref["pts3"][ii]
            voxel = (int(round(p3[0] / 3.0)), int(round(p3[1] / 2.5)), int(round(p3[2] / 3.0)))
            if voxel in occupied:
                continue
            occupied.add(voxel)
            sel.append(ii)
            if len(sel) >= max_anchors_per_ref:
                break

        d_ref_all = ref["depth"] if ref["depth"] is not None else np.linalg.norm(ref["pts3"] - np.array(rm["camPos"])[None, :], axis=1)

        for ii in sel:
            # Local pixel-size ratio: 1 work-pixel in query corresponds to step_r work-pixels in ref
            scale_q_per_r = (q_fu * qw / max(5.0, float(d_new[ii]))) / (r_fu * rw / max(5.0, float(d_ref_all[ii])))
            if scale_q_per_r < 0.35 or scale_q_per_r > 2.85:
                continue
            step_r = 1.0 / scale_q_per_r

            rcx = float(ref["uv"][ii, 0]) * rw
            rcy = float(ref["uv"][ii, 1]) * rh
            r_xs = rcx + px_off * step_r
            r_ys = rcy + py_off * step_r
            if r_xs.min() < 2 or r_xs.max() >= rw - 2 or r_ys.min() < 2 or r_ys.max() >= rh - 2:
                continue

            # Bilinear sample ref template on gradient magnitude + intensity
            x0 = np.floor(r_xs).astype(np.int32)
            y0 = np.floor(r_ys).astype(np.int32)
            fx = r_xs - x0
            fy = r_ys - y0
            t_gr = (
                r_grad[y0, x0] * (1 - fx) * (1 - fy)
                + r_grad[y0, x0 + 1] * fx * (1 - fy)
                + r_grad[y0 + 1, x0] * (1 - fx) * fy
                + r_grad[y0 + 1, x0 + 1] * fx * fy
            )
            t_in = (
                r_gray[y0, x0] * (1 - fx) * (1 - fy)
                + r_gray[y0, x0 + 1] * fx * (1 - fy)
                + r_gray[y0 + 1, x0] * (1 - fx) * fy
                + r_gray[y0 + 1, x0 + 1] * fx * fy
            )
            t_gr = t_gr - t_gr.mean()
            t_in = t_in - t_in.mean()
            n_gr = float(np.linalg.norm(t_gr))
            n_in = float(np.linalg.norm(t_in))
            if n_gr < 0.12 or n_in < 0.15:
                continue
            t_gr /= n_gr
            t_in /= n_in

            qcx = int(round(float(pred_uv[ii, 0]) * qw))
            qcy = int(round(float(pred_uv[ii, 1]) * qh))
            m_pad = patch_r + search_r
            if qcx < m_pad + 1 or qcx >= qw - m_pad - 1 or qcy < m_pad + 1 or qcy >= qh - m_pad - 1:
                continue

            win_gr = q_grad[qcy - m_pad : qcy + m_pad + 1, qcx - m_pad : qcx + m_pad + 1]
            win_in = q_gray[qcy - m_pad : qcy + m_pad + 1, qcx - m_pad : qcx + m_pad + 1]
            # Vectorized sliding window via stride_tricks
            sw_shape = (2 * search_r + 1, 2 * search_r + 1, 2 * patch_r + 1, 2 * patch_r + 1)
            sw_strides_gr = win_gr.strides + win_gr.strides
            sw_strides_in = win_in.strides + win_in.strides
            p_gr = np.lib.stride_tricks.as_strided(win_gr, shape=sw_shape, strides=sw_strides_gr)
            p_in = np.lib.stride_tricks.as_strided(win_in, shape=sw_shape, strides=sw_strides_in)

            p_gr_c = p_gr - p_gr.mean(axis=(2, 3), keepdims=True)
            p_in_c = p_in - p_in.mean(axis=(2, 3), keepdims=True)
            zncc_gr = np.einsum("ijkl,kl->ij", p_gr_c, t_gr) / np.maximum(np.linalg.norm(p_gr_c, axis=(2, 3)), 1e-6)
            zncc_in = np.einsum("ijkl,kl->ij", p_in_c, t_in) / np.maximum(np.linalg.norm(p_in_c, axis=(2, 3)), 1e-6)
            score_map = 0.62 * zncc_gr + 0.38 * zncc_in

            flat_best = int(np.argmax(score_map))
            by, bx = divmod(flat_best, score_map.shape[1])
            best_sc = float(score_map[by, bx])
            if best_sc < 0.62:
                continue
            # Reject ambiguous repetitive patterns (e.g. uniform brick grid) by checking peak sharpness
            mask_far = np.ones_like(score_map, dtype=bool)
            mask_far[max(0, by - 3) : by + 4, max(0, bx - 3) : bx + 4] = False
            second_sc = float(score_map[mask_far].max()) if np.any(mask_far) else 0.0
            if best_sc - second_sc < 0.08:
                continue

            # Subpixel parabolic peak
            dx_sub, dy_sub = 0.0, 0.0
            if 0 < bx < score_map.shape[1] - 1:
                denom = score_map[by, bx - 1] - 2.0 * best_sc + score_map[by, bx + 1]
                if abs(denom) > 1e-6:
                    dx_sub = float(np.clip(0.5 * (score_map[by, bx - 1] - score_map[by, bx + 1]) / denom, -0.5, 0.5))
            if 0 < by < score_map.shape[0] - 1:
                denom = score_map[by - 1, bx] - 2.0 * best_sc + score_map[by + 1, bx]
                if abs(denom) > 1e-6:
                    dy_sub = float(np.clip(0.5 * (score_map[by - 1, bx] - score_map[by + 1, bx]) / denom, -0.5, 0.5))

            u_refd = (qcx + (bx - search_r) + dx_sub) / qw
            v_refd = (qcy + (by - search_r) + dy_sub) / qh
            new_pts3.append(ref["pts3"][ii])
            new_uvs.append([u_refd, v_refd])
            new_weights.append(min(1.5, best_sc))

    if len(new_pts3) == 0:
        return np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0,))
    return np.array(new_pts3, dtype=np.float64), np.array(new_uvs, dtype=np.float64), np.array(new_weights, dtype=np.float64)


def auto_match_photo(
    photo_path,
    index_path=DEFAULT_INDEX_PATH,
    exclude_ids=(),
    mode="shift",
    no_agl_penalty=False,
    diag_out=None,
    era=None,
    year=None,
):
    t0 = time.perf_counter()
    refs = load_reference_index(index_path)
    dem = load_dem(era=era, year=year)

    t_feat0 = time.perf_counter()
    q_uv, q_desc, _, (img_w, img_h) = extract_rootsift(photo_path, max_dim=960, max_kpts=1800)
    t_feat = time.perf_counter() - t_feat0

    t_match0 = time.perf_counter()
    candidates = []
    for ref in refs:
        pid = ref["meta"]["id"]
        if pid in exclude_ids or len(ref["desc"]) < 8:
            continue
        pairs, sims = match_descriptors(q_desc, ref["desc"], ratio=0.86, min_sim=0.54)
        if len(pairs) < 6:
            continue
        src_uv = ref["uv"][pairs[:, 1]]
        dst_uv = q_uv[pairs[:, 0]]
        _, inl_h = ransac_homography(src_uv, dst_uv, thresh=0.068, n_iter=350)
        n_h = int(inl_h.sum())
        candidates.append(
            {
                "ref": ref,
                "pairs": pairs,
                "sims": sims,
                "inl_h": inl_h,
                "n_h": n_h,
                "score": n_h + 0.20 * len(pairs),
            }
        )
    candidates.sort(key=lambda c: -c["score"])
    t_match = time.perf_counter() - t_match0

    if not candidates or (candidates[0]["n_h"] < 6 and len(candidates[0]["pairs"]) < 14):
        return {
            "status": "NEEDS_MANUAL",
            "reason": f"유사 시점 기준 사진 매칭 부족 (최대 inliers={candidates[0]['n_h'] if candidates else 0})",
            "timingSec": {"feat": round(t_feat, 3), "match": round(t_match, 3), "total": round(time.perf_counter() - t0, 3)},
            "topRefs": [{"id": c["ref"]["meta"]["id"], "rawMatches": len(c["pairs"]), "hInliers": c["n_h"]} for c in candidates[:3]],
        }

    t_pnp0 = time.perf_counter()

    def make_seeds_for(ref_meta, pts3_pool):
        c0 = np.array(ref_meta["camPos"], dtype=np.float64)
        az0, pt0, hf0, pp0 = ref_meta["az"], ref_meta["pitch"], ref_meta["hfov"], ref_meta["principalPoint"]
        ctr = pts3_pool.mean(axis=0)
        vec = c0 - ctr
        tan_h0 = math.tan(math.radians(hf0) * 0.5)

        seeds = [[float(c0[0]), float(c0[1]), float(c0[2]), az0, pt0, hf0, pp0[0], pp0[1]]]
        # Dolly-zoom iso-scale trajectory seeds: vary distance AND matching hfov so tan(hfov/2)*dist ~ const!
        # Resolves wide-angle (64 deg) <-> telephoto (28 deg) local minima cleanly.
        for mul in (0.58, 0.78, 1.28, 1.68):
            nc = ctr + vec * mul
            gy = sample_dem(dem, float(nc[0]), float(nc[2]))
            hf_m = max(18.0, min(74.0, math.degrees(2.0 * math.atan(tan_h0 / mul))))
            cy_m = max(gy + 2.0, min(gy + 22.0, float(c0[1])))
            seeds.append([float(nc[0]), cy_m, float(nc[2]), az0, 0.0, hf_m, 0.50, 0.68])
        # Also include wider/narrower focal variants at ref distance (for cropped postcards / shifted aspect)
        for hf_mul in (0.72, 1.38):
            hf_v = max(18.0, min(74.0, hf0 * hf_mul))
            seeds.append([float(c0[0]), float(c0[1]), float(c0[2]), az0, 0.0, hf_v, 0.50, 0.68])
        return seeds

    # Evaluate top-3 reference candidates independently using Dolly-zoom seeds; pick by best inliers & low RMS
    best_stage1 = None
    for cand in candidates[:3]:
        p3_c = cand["ref"]["pts3"][cand["pairs"][:, 1]]
        uv_c = q_uv[cand["pairs"][:, 0]].astype(np.float64)
        xc, inlc, errc = solve_robust_pnp(
            p3_c, uv_c, img_w, img_h, dem, make_seeds_for(cand["ref"]["meta"], p3_c), mode=mode, no_agl_penalty=no_agl_penalty
        )
        n_ic = int(inlc.sum())
        rms_c = float(math.sqrt(float(np.mean(errc[inlc] ** 2)))) if n_ic >= 6 else 999.0
        # Penalize solutions hitting focal bounds or tiny depth span
        hf_pen = 8.0 if (xc[5] <= 17.0 or xc[5] >= 76.0) else 0.0
        score_c = n_ic - 0.8 * rms_c - hf_pen
        if best_stage1 is None or score_c > best_stage1[0]:
            best_stage1 = (score_c, cand, xc, p3_c, uv_c, inlc, errc)

    _, c0, x1, p3_top1, uv_top1, inl1, err1 = best_stage1
    if era is None and year is None:
        ref_meta0 = c0["ref"]["meta"]
        dem = load_dem(era=ref_meta0.get("era"), year=ref_meta0.get("year"))

    # Merge strictly consistent matches (<=16px against x1) from other top references to avoid offset pollution
    top_refs = [c0] + [c for c in candidates[:3] if c is not c0 and c["n_h"] >= 8]
    p3_list = [p3_top1]
    uv_list = [uv_top1]
    ref_tags = [c0["ref"]["meta"]["id"]] * len(p3_top1)
    comb_seeds = [x1.tolist()]
    strict_merge_px = max(14.0, 0.013 * math.hypot(img_w, img_h))
    for ck in top_refs[1:]:
        p3_k = ck["ref"]["pts3"][ck["pairs"][:, 1]]
        uv_k = q_uv[ck["pairs"][:, 0]].astype(np.float64)
        pred_k, val_k, _ = project_points_vec(p3_k, x1[:3], x1[3], x1[4], x1[5], x1[6], x1[7], img_w / img_h)
        dk = np.where(val_k, np.hypot((pred_k[:, 0] - uv_k[:, 0]) * img_w, (pred_k[:, 1] - uv_k[:, 1]) * img_h), 999.0)
        ok_k = dk < strict_merge_px
        if ok_k.sum() >= 6:
            p3_list.append(p3_k[ok_k])
            uv_list.append(uv_k[ok_k])
            ref_tags.extend([ck["ref"]["meta"]["id"]] * int(ok_k.sum()))

    p3_all = np.concatenate(p3_list, axis=0)
    uv_all = np.concatenate(uv_list, axis=0)
    if len(p3_list) > 1:
        x_mid, inl_mid, err_mid = solve_robust_pnp(p3_all, uv_all, img_w, img_h, dem, comb_seeds, mode=mode, no_agl_penalty=no_agl_penalty)
    else:
        x_mid, inl_mid, err_mid = x1, inl1, err1
    t_pnp = time.perf_counter() - t_pnp0

    # Stage 3: 3D-scale-aware Guided Patch ZNCC Refinement using only strictly compatible reference(s)
    t_ref0 = time.perf_counter()
    n_guided = 0
    used_ref_ids_mid = set([ref_tags[i] for i in np.flatnonzero(inl_mid)])
    compat_refs = [c for c in top_refs if c["ref"]["meta"]["id"] in used_ref_ids_mid] or [c0]
    if int(inl_mid.sum()) >= 6:
        gp3, guv, gw = guided_patch_refinement(photo_path, x_mid, compat_refs, img_w, img_h)
        n_guided = len(gp3)
        if n_guided >= 6:
            p3_comb = np.concatenate([p3_all[inl_mid], gp3], axis=0)
            uv_comb = np.concatenate([uv_all[inl_mid], guv], axis=0)
            w_comb = np.concatenate([np.full(int(inl_mid.sum()), 1.15), gw], axis=0)
            ref_tags_comb = [ref_tags[i] for i in np.flatnonzero(inl_mid)] + ["guided_zncc"] * n_guided
            x_ctr = p3_comb.mean(axis=0)
            x_vec = x_mid[:3] - x_ctr
            th_mid = math.tan(math.radians(float(x_mid[5])) * 0.5)
            ref_seeds = [x_mid.tolist(), x1.tolist()]
            for mul in (0.76, 0.88, 1.14, 1.32):
                nc = x_ctr + x_vec * mul
                gy = sample_dem(dem, float(nc[0]), float(nc[2]))
                hf_m = max(18.0, min(74.0, math.degrees(2.0 * math.atan(th_mid / mul))))
                ref_seeds.append([float(nc[0]), max(gy + 2.0, float(x_mid[1])), float(nc[2]), float(x_mid[3]), 0.0, hf_m, float(x_mid[6]), float(x_mid[7])])
            x_fin, inl_fin, err_fin = solve_robust_pnp(
                p3_comb, uv_comb, img_w, img_h, dem, ref_seeds, mode=mode, no_agl_penalty=no_agl_penalty, weights=w_comb
            )
            p3_all, uv_all, ref_tags = p3_comb, uv_comb, ref_tags_comb
        else:
            x_fin, inl_fin, err_fin = x_mid, inl_mid, err_mid
    else:
        x_fin, inl_fin, err_fin = x_mid, inl_mid, err_mid
    t_ref = time.perf_counter() - t_ref0

    n_inl = int(inl_fin.sum())
    if n_inl < 6:
        return {
            "status": "NEEDS_MANUAL",
            "reason": f"3D PnP inlier 부족 ({n_inl}점 < 6점)",
            "timingSec": {
                "feat": round(t_feat, 3),
                "match": round(t_match, 3),
                "pnp": round(t_pnp, 3),
                "refine": round(t_ref, 3),
                "total": round(time.perf_counter() - t0, 3),
            },
            "topRefs": [{"id": c["ref"]["meta"]["id"], "rawMatches": len(c["pairs"]), "hInliers": c["n_h"]} for c in candidates[:3]],
        }

    p3_in = p3_all[inl_fin]
    uv_in = uv_all[inl_fin]
    err_in = err_fin[inl_fin]
    rms_px = float(math.sqrt(float(np.mean(err_in * err_in))))
    diag_px = math.hypot(img_w, img_h)
    rms_pct = (rms_px / diag_px) * 100.0

    p_min, p_max = p3_in.min(axis=0), p3_in.max(axis=0)
    horiz_span = float(math.hypot(p_max[0] - p_min[0], p_max[2] - p_min[2]))
    vert_span = float(p_max[1] - p_min[1])
    uv_span_w = float(uv_in[:, 0].max() - uv_in[:, 0].min())
    uv_span_h = float(uv_in[:, 1].max() - uv_in[:, 1].min())

    Cx, Cy, Cz, az, pitch, hfov, cxn, cyn = [float(v) for v in x_fin]
    az = (az + 360.0) % 360.0
    ground_y = sample_dem(dem, Cx, Cz)
    agl = Cy - ground_y
    aspect = img_w / img_h
    f_u = 1.0 / (2.0 * math.tan(math.radians(hfov) * 0.5))
    f_v = f_u * aspect
    vfov = math.degrees(2.0 * math.atan(0.5 / f_v))

    cx_s, cy_s, cz_s = p3_in.mean(axis=0)
    dist_subj = max(25.0, math.hypot(Cx - cx_s, Cz - cz_s))
    az_r, el_r = math.radians(az), math.radians(pitch)
    fwd_vec = np.array([math.sin(az_r) * math.cos(el_r), math.sin(el_r), -math.cos(az_r) * math.cos(el_r)])
    depths_in = (p3_in - np.array([Cx, Cy, Cz])[None, :]) @ fwd_vec
    depth_span = float(depths_in.max() - depths_in.min())
    tx = Cx + fwd_vec[0] * dist_subj
    ty = Cy + fwd_vec[1] * dist_subj
    tz = Cz + fwd_vec[2] * dist_subj

    ox, oy = dem["origin_lonlat"]
    lon = ox + Cx / (111320.0 * math.cos(math.radians(oy)))
    lat = oy - Cz / 110940.0
    WINDS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    wind = WINDS[int(round(az / 22.5)) % 16]

    confident = (
        n_inl >= 14
        and rms_pct <= 0.80
        and horiz_span >= 18.0
        and vert_span >= 5.0
        and depth_span >= 10.0
        and 17.5 <= hfov <= 75.0
        and agl >= 0.5
        and (no_agl_penalty or agl <= 55.0)
    )

    if diag_out:
        _save_auto_diagnostic(photo_path, diag_out, p3_in, uv_in, x_fin, img_w, img_h)

    used_refs = sorted(set([ref_tags[i] for i in np.flatnonzero(inl_fin) if ref_tags[i] != "guided_zncc"]))
    return {
        "status": "AUTO_OK" if confident else "LOW_CONFIDENCE",
        "inliers": n_inl,
        "guidedAdded": n_guided,
        "totalCandidates": int(len(p3_all)),
        "usedRefs": used_refs,
        "topRefs": [{"id": c["ref"]["meta"]["id"], "rawMatches": len(c["pairs"]), "hInliers": c["n_h"]} for c in candidates[:3]],
        "camPos": [round(Cx, 2), round(Cy, 2), round(Cz, 2)],
        "target": [round(tx, 2), round(ty, 2), round(tz, 2)],
        "fov": round(vfov, 2),
        "hfov": round(hfov, 2),
        "principalPoint": [round(cxn, 4), round(cyn, 4)],
        "aspect": round(aspect, 4),
        "azimuthDeg": round(az, 2),
        "wind": wind,
        "pitchDeg": round(pitch, 2),
        "groundY": round(ground_y, 2),
        "aglM": round(agl, 2),
        "subjectDistM": round(dist_subj, 1),
        "lonLat": [round(lon, 6), round(lat, 6)],
        "rmsPx": round(rms_px, 2),
        "rmsPct": round(rms_pct, 2),
        "pointSpreadM": [round(horiz_span, 1), round(vert_span, 1)],
        "depthSpanM": round(depth_span, 1),
        "uvSpan": [round(uv_span_w, 3), round(uv_span_h, 3)],
        "timingSec": {
            "feat": round(t_feat, 3),
            "match": round(t_match, 3),
            "pnp": round(t_pnp, 3),
            "refine": round(t_ref, 3),
            "total": round(time.perf_counter() - t0, 3),
        },
        "diagnosticImage": diag_out,
    }


def detect_scan_crop_box(photo_path, margin_pad=2):
    """
    Safely detect uniform scanner border around a postcard/plate scan.
    Returns (x0, y0, x1, y1) if clear border (>=10px on >=2 sides) exists, else None.
    """
    im = Image.open(photo_path).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    h, w, _ = arr.shape
    if min(h, w) < 120:
        return None
    c = 14
    corners = np.concatenate(
        [
            arr[:c, :c].reshape(-1, 3),
            arr[:c, -c:].reshape(-1, 3),
            arr[-c:, :c].reshape(-1, 3),
            arr[-c:, -c:].reshape(-1, 3),
        ],
        axis=0,
    )
    if float(corners.std()) > 22.0:
        return None
    bg = np.median(corners, axis=0)
    dist = np.max(np.abs(arr - bg[None, None, :]), axis=2)
    non_bg = dist > 24.0
    row_frac = non_bg.mean(axis=1)
    col_frac = non_bg.mean(axis=0)
    ys = np.flatnonzero(row_frac > 0.03)
    xs = np.flatnonzero(col_frac > 0.03)
    if len(ys) < 40 or len(xs) < 40:
        return None
    x0 = max(0, int(xs[0]) - margin_pad)
    y0 = max(0, int(ys[0]) - margin_pad)
    x1 = min(w, int(xs[-1]) + 1 + margin_pad)
    y1 = min(h, int(ys[-1]) + 1 + margin_pad)
    bw, bh = x1 - x0, y1 - y0
    if (bw * bh) < 0.50 * (w * h):
        return None
    trimmed_sides = sum([x0 >= 10, y0 >= 10, (w - x1) >= 10, (h - y1) >= 10])
    if trimmed_sides < 2:
        return None
    return (x0, y0, x1, y1)


def suggest_visible_landmarks(solved, era):
    """Auto-suggest photo callout landmarks visible inside the solved camera frustum."""
    with open(BUILDINGS_PATH, "r", encoding="utf-8") as f:
        bldgs = {b["id"]: b for b in json.load(f)}
    dem = load_dem(era=era)
    cam = np.array(solved["camPos"], dtype=np.float64)
    az = float(solved["azimuthDeg"])
    pitch = float(solved["pitchDeg"])
    hfov = float(solved["hfov"])
    cxn, cyn = solved["principalPoint"]
    aspect = float(solved["aspect"])

    candidates = [
        ("daehan_main", "대한의원 본관 · 시계탑" if era == 1 else ("조선총독부의원 본관 · 시계탑" if era == 2 else "본관 · 시계탑"), [0.94, 68.0, -0.11]),
        ("annex_east", "동쪽 날개채 (1911 증축)", [36.49, 58.0, 0.68]),
        ("annex_west", "서쪽 날개채 (1911~1980)", [-46.80, 60.0, -3.50]),
        ("keijo_med_main", "경성제대 의학부 본관", [180.0, 62.0, -234.0]),
        ("keijo_med_east_quad", "의학부 동측교사 · 합동강의실", [196.0, 56.0, -205.0]),
        ("ward_w1", "서 제1호 병실", [-44.2, 57.0, -30.2]),
    ]
    visible_names = []
    callouts = []
    circ = ["①", "②", "③", "④", "⑤", "⑥"]
    for bid, label, pos in candidates:
        if bid == "ward_w1" and cam[0] > -5.0:
            continue
        b = bldgs.get(bid)
        if not b or era not in b.get("eras", []):
            continue
        pr, val, dist = project_points_vec(np.array([pos]), cam, az, pitch, hfov, cxn, cyn, aspect)
        u, v = float(pr[0, 0]), float(pr[0, 1])
        if bool(val[0]) and 0.04 <= u <= 0.96 and 0.06 <= v <= 0.92 and 15.0 <= float(dist[0]) <= 650.0:
            idx = len(callouts)
            if idx < len(circ):
                visible_names.append(label)
                callouts.append({"id": bid, "label": f"{circ[idx]} {label}"})
    if not callouts:
        visible_names = ["대한의원 본관"]
        callouts = [{"id": "daehan_main", "label": "① 대한의원 본관"}]
    return visible_names, callouts


def generate_landmarks_atlas(out_path=None):
    """
    Render a 2x2 visual landmark reference atlas projecting landmarks_3d.json onto 4 canonical angles
    (SE, SW, Front, Med East) so any manual fallback never misidentifies landmark keys.
    """
    if out_path is None:
        out_path = os.path.join(BASE_DIR, "blender", "renders", "landmarks_reference_atlas.jpg")
    with open(PRESETS_PATH, "r", encoding="utf-8") as f:
        presets = {p["id"]: p for p in json.load(f)}
    with open(LANDMARKS_PATH, "r", encoding="utf-8") as f:
        lm_data = json.load(f)

    lm_list = []
    for grp in lm_data.get("groups", []):
        for k, item in grp.get("points", {}).items():
            lm_list.append((k, item["pos"], item.get("eras", grp.get("eras", [1, 2, 3, 4, 5])), grp["id"]))

    panels_spec = [
        ("preset_1920s_hinode", "SE Angle | Clock Tower / East Wing / Porte-Cochere / Annex West"),
        ("preset_1910_daehan", "SW Angle | West Wing / Clock Tower / West Ward 1"),
        ("preset_2025_front", "Front Angle | South Facade / East & West Pavilions / Porte-Cochere"),
        ("preset_1930s_med_main", "Med East Angle | Keijo Univ Med East Quad / Lecture Hall / Chimney"),
    ]
    tw, th = 900, 580
    atlas = Image.new("RGB", (tw * 2, th * 2), (18, 20, 22))
    adraw = ImageDraw.Draw(atlas)

    for idx, (pid, subtitle) in enumerate(panels_spec):
        p = presets.get(pid)
        if not p:
            continue
        im_src = Image.open(os.path.join(VIEWER_DIR, p["photoUrl"].split("?")[0])).convert("RGB")
        im_tile = im_src.resize((tw, th), Image.Resampling.LANCZOS)
        tdraw = ImageDraw.Draw(im_tile, "RGBA")
        _, _, _, _, az, pit = camera_basis_from_preset(p)
        era = int(p["era"])

        # Filter relevant landmarks for this angle & project
        pts, names = [], []
        for k, pos, eras, gid in lm_list:
            if era not in eras:
                continue
            if pid == "preset_1930s_med_main" and gid != "keijo_campus_mountains":
                continue
            if pid != "preset_1930s_med_main" and gid == "keijo_campus_mountains":
                continue
            pts.append(pos)
            names.append(k)
        if pts:
            pr, val, _ = project_points_vec(
                np.array(pts, dtype=np.float64), p["camPos"], az, pit, p["hfov"], p["principalPoint"][0], p["principalPoint"][1], p["aspect"]
            )
            placed = []
            for (u, v), ok, name in zip(pr, val, names):
                if not (ok and 0.02 <= u <= 0.98 and 0.03 <= v <= 0.96):
                    continue
                x, y = int(round(u * tw)), int(round(v * th))
                # Nudge label slightly to reduce collisions
                lx, ly = x + 7, y - 7
                for px, py in placed:
                    if abs(lx - px) < 95 and abs(ly - py) < 13:
                        ly += 13
                placed.append((lx, ly))
                tdraw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(255, 65, 55, 235), outline=(255, 255, 190, 255), width=2)
                tdraw.line((x, y, lx, ly + 5), fill=(255, 230, 90, 200), width=1)
                tw_box = len(name) * 6 + 6
                tdraw.rectangle((lx - 2, ly - 1, lx + tw_box, ly + 12), fill=(12, 16, 20, 205))
                tdraw.text((lx + 1, ly), name, fill=(130, 245, 255, 255))

        tdraw.rectangle((0, 0, tw, 24), fill=(15, 18, 22, 220))
        tdraw.text((10, 6), f"[{pid}] {subtitle}", fill=(255, 230, 140, 255))
        gx, gy = (idx % 2) * tw, (idx // 2) * th
        atlas.paste(im_tile, (gx, gy))
        adraw.rectangle((gx, gy, gx + tw - 1, gy + th - 1), outline=(90, 95, 100), width=2)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    atlas.save(out_path, quality=92)
    return out_path


def _save_auto_diagnostic(photo_path, out_path, p3_in, uv_in, x_fin, img_w, img_h):
    im = Image.open(photo_path).convert("RGB")
    draw = ImageDraw.Draw(im)
    aspect = img_w / img_h
    pred, valid, _ = project_points_vec(p3_in, x_fin[:3], x_fin[3], x_fin[4], x_fin[5], x_fin[6], x_fin[7], aspect)

    if os.path.exists(LANDMARKS_PATH):
        with open(LANDMARKS_PATH, "r", encoding="utf-8") as f:
            lm_data = json.load(f)
        lm_pts, lm_names = [], []
        for grp in lm_data.get("groups", []):
            for k, item in grp.get("points", {}).items():
                lm_pts.append(item["pos"])
                lm_names.append(k)
        if lm_pts:
            lm_pred, lm_val, _ = project_points_vec(
                np.array(lm_pts, dtype=np.float64), x_fin[:3], x_fin[3], x_fin[4], x_fin[5], x_fin[6], x_fin[7], aspect
            )
            for (u, v), ok, name in zip(lm_pred, lm_val, lm_names):
                if ok and 0.01 <= u <= 0.99 and 0.01 <= v <= 0.99:
                    x, y = u * img_w, v * img_h
                    draw.rectangle((x - 4, y - 4, x + 4, y + 4), outline=(70, 235, 255), width=2)
                    draw.text((x + 6, y - 6), name, fill=(140, 245, 255))

    for (uo, vo), (up, vp), ok in zip(uv_in, pred, valid):
        if not ok:
            continue
        xo, yo = uo * img_w, vo * img_h
        xp, yp = up * img_w, vp * img_h
        draw.ellipse((xo - 4, yo - 4, xo + 4, yo + 4), outline=(0, 255, 130), width=2)
        draw.line((xo, yo, xp, yp), fill=(255, 220, 40), width=2)
        draw.ellipse((xp - 3, yp - 3, xp + 3, yp + 3), fill=(255, 65, 55))

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    im.save(out_path, quality=92)


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 2 and sys.argv[1] == "build":
        build_reference_index()
    elif len(sys.argv) >= 2 and sys.argv[1] == "bench-loo":
        build_reference_index(verbose=True)
        with open(PRESETS_PATH, "r", encoding="utf-8") as f:
            presets = json.load(f)
        print("\n=== LEAVE-ONE-OUT AUTO-MATCH BENCHMARK (v2: High-Density + Guided Patch ZNCC) ===")
        for p in presets:
            photo_full = os.path.join(VIEWER_DIR, p["photoUrl"].split("?")[0])
            res = auto_match_photo(photo_full, exclude_ids=(p["id"],))
            if res["status"] in ("AUTO_OK", "LOW_CONFIDENCE"):
                dc = np.linalg.norm(np.array(res["camPos"]) - np.array(p["camPos"]))
                dh = abs(res["hfov"] - float(p["hfov"]))
                print(
                    f"{p['id']:28s} | {res['status']:14s} | t={res['timingSec']['total']:4.2f}s | "
                    f"inl={res['inliers']:3d} (+g{res['guidedAdded']:2d}) | rms={res['rmsPx']:4.2f}px ({res['rmsPct']:.2f}%) | "
                    f"dCam={dc:5.2f}m dHfov={dh:4.2f}° | refs={res['usedRefs']}"
                )
            else:
                print(
                    f"{p['id']:28s} | {res['status']:14s} | t={res['timingSec']['total']:4.2f}s | {res['reason']}"
                )
