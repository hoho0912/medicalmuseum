#!/usr/bin/env python3
"""
Fast & Exact Shift-Lens / Tilted PnP Photo Matcher, Auto-Matcher & One-Step Registrar.

Subcommands:
  1) auto   : Zero-manual 2D-3D RootSIFT + 3D GLB raycast + Guided Patch ZNCC auto-calibration,
              optional raw archival backup, auto/manual border crop, incremental preset registration,
              manifest/index sync, and GPU-accelerated 3-second WebGL QA in a single command.
              Automatically falls back to generating a measurement grid + visual landmark atlas if needed.
  2) grid   : Copy archival photo intact (optional) & render fine 0.05/0.01 normalized coordinate grid
  3) solve  : Solve exact Shift-Lens / Tilted / Modern PnP from JSON spec (< 0.3s),
              output diagnostic overlay + worst-4 zoomed residual montage, register, sync manifest, & run QA
  4) qa     : Run GPU-accelerated (~3-5s) single-preset Playwright WebGL 1600x1000 verification
              (auto-starts temporary local HTTP server if port is not running)
  5) index  : Rebuild 3D reference photo match index (scripts/photo_match_index.npz)
  6) atlas  : Generate 2x2 visual landmark reference atlas (blender/renders/landmarks_reference_atlas.jpg)
"""
import argparse
import functools
import hashlib
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


def _reexec_with_system_python():
    sys_py = "/usr/bin/python3"
    if (
        os.path.exists(sys_py)
        and os.path.realpath(sys.executable) != os.path.realpath(sys_py)
        and not os.environ.get("MATCH_PHOTO_REEXEC")
    ):
        env = os.environ.copy()
        env["MATCH_PHOTO_REEXEC"] = "1"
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

import terrain_loader as _tl

DEM_PATH = os.path.join(BASE_DIR, "viewer/data/dem_grid.json")
LANDMARKS_PATH = os.path.join(BASE_DIR, "viewer/data/landmarks_3d.json")
PRESETS_JSON_PATH = os.path.join(BASE_DIR, "viewer/data/photo_presets.json")
VERSION_JSON_PATH = os.path.join(BASE_DIR, "viewer/data/archive_version.json")
ATLAS_DEFAULT_PATH = os.path.join(BASE_DIR, "blender/renders/landmarks_reference_atlas.jpg")

WINDS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


ERA_DEFAULT_YEAR, _ERA_BOUNDS = _tl.load_era_config()


def _parse_year(val):
    return _tl.parse_year(val)


def resolve_preset_shot_year(meta):
    """촬영 시기(shotFrom·shotTo)가 적힌 사진은 그 시기로, 비어 있으면 수록 연도(yearPublished) 또는 year 로 고른다."""
    return _tl.resolve_preset_shot_year(meta)


def resolve_preset_era(meta):
    """촬영 시기 연도로 시대를 고른다. 연도를 알 수 없으면 meta['era'] 를 그대로 쓴다."""
    return _tl.resolve_preset_era(meta, era_bounds=_ERA_BOUNDS)


def load_dem(era=None, year=None, shot_from=None, shot_to=None, year_published=None):
    """촬영 시기(또는 연도·시대 대표 연도)에 맞는 땅 높이를 공용 terrain_loader 로 합성해 돌려준다."""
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


def xz_to_lonlat(dem, x, z):
    ox, oy = dem["origin_lonlat"]
    m_per_lon = 111320.0 * math.cos(math.radians(oy))
    m_per_lat = 110940.0
    return ox + x / m_per_lon, oy - z / m_per_lat


def load_landmarks_dict():
    with open(LANDMARKS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    flat = {}
    for grp in data.get("groups", []):
        for key, item in grp.get("points", {}).items():
            flat[key] = {
                "pos": tuple(float(v) for v in item["pos"]),
                "label": item.get("label", key),
                "group": grp["id"],
                "buildingId": grp.get("buildingId"),
            }
    return flat


def project_point(pt3d, cam_pos, az_deg, pitch_deg, hfov_deg, cx_norm, cy_norm, aspect):
    """Exact match to Three.js camera.lookAt(target) + applyCalibratedPhotoProjection()."""
    az = math.radians(az_deg)
    el = math.radians(pitch_deg)
    cp = math.cos(el)
    fx = math.sin(az) * cp
    fy = math.sin(el)
    fz = -math.cos(az) * cp

    rl = math.hypot(-fz, fx)
    if rl < 1e-8:
        return None
    rx, ry, rz = -fz / rl, 0.0, fx / rl
    ux = ry * fz - rz * fy
    uy = rz * fx - rx * fz
    uz = rx * fy - ry * fx

    dx = pt3d[0] - cam_pos[0]
    dy = pt3d[1] - cam_pos[1]
    dz = pt3d[2] - cam_pos[2]

    x_cam = dx * rx + dy * ry + dz * rz
    y_cam = dx * ux + dy * uy + dz * uz
    d = dx * fx + dy * fy + dz * fz
    if d <= 0.4:
        return None

    f_u = 1.0 / (2.0 * math.tan(math.radians(hfov_deg) * 0.5))
    f_v = f_u * aspect
    u = cx_norm + f_u * (x_cam / d)
    v = cy_norm - f_v * (y_cam / d)
    return (u, v)


def render_measurement_grid(photo_path, out_grid_path, copy_to=None):
    if copy_to:
        os.makedirs(os.path.dirname(os.path.abspath(copy_to)), exist_ok=True)
        shutil.copy2(photo_path, copy_to)
    im = Image.open(photo_path).convert("RGB")
    w, h = im.size
    if max(w, h) < 1200:
        scale = 1400.0 / max(w, h)
        im = im.resize((int(round(w * scale)), int(round(h * scale))), Image.Resampling.LANCZOS)
    gw, gh = im.size
    draw = ImageDraw.Draw(im, "RGBA")

    for i in range(1, 100):
        u = i / 100.0
        x = int(round(u * gw))
        y = int(round(u * gh))
        if i % 10 == 0:
            col = (255, 215, 70, 185)
            lw = 2
        elif i % 5 == 0:
            col = (90, 235, 255, 145)
            lw = 1
        else:
            col = (255, 255, 255, 42)
            lw = 1
        draw.line([(x, 0), (x, gh)], fill=col, width=lw)
        draw.line([(0, y), (gw, y)], fill=col, width=lw)

    for i in range(5, 100, 5):
        val = f".{i:02d}"
        x = int(round((i / 100.0) * gw))
        y = int(round((i / 100.0) * gh))
        draw.rectangle([x - 15, 3, x + 15, 17], fill=(12, 15, 14, 210))
        draw.text((x - 12, 4), val, fill=(255, 235, 130, 255))
        draw.rectangle([x - 15, gh - 18, x + 15, gh - 4], fill=(12, 15, 14, 210))
        draw.text((x - 12, gh - 17), val, fill=(255, 235, 130, 255))
        draw.rectangle([3, y - 7, 31, y + 7], fill=(12, 15, 14, 210))
        draw.text((5, y - 6), val, fill=(130, 240, 255, 255))
        draw.rectangle([gw - 32, y - 7, gw - 4, y + 7], fill=(12, 15, 14, 210))
        draw.text((gw - 30, y - 6), val, fill=(130, 240, 255, 255))

    os.makedirs(os.path.dirname(os.path.abspath(out_grid_path)), exist_ok=True)
    im.save(out_grid_path, quality=93)
    return w, h, w / h


def solve_pnp_multistart(correspondences, img_w, img_h, dem, mode="shift", no_agl_penalty=False):
    t0 = time.perf_counter()
    aspect = img_w / img_h
    n_pts = len(correspondences)
    pts3 = np.array([c["pos"] for c in correspondences], dtype=float)
    uvs = np.array([c["uv"] for c in correspondences], dtype=float)
    cx_subj, cy_subj, cz_subj = pts3.mean(axis=0)
    p_min, p_max = pts3.min(axis=0), pts3.max(axis=0)
    uv_min, uv_max = uvs.min(axis=0), uvs.max(axis=0)
    horiz_span = float(math.hypot(p_max[0] - p_min[0], p_max[2] - p_min[2]))
    vert_span = float(p_max[1] - p_min[1])
    uv_span_w = max(0.0, float(uv_max[0] - uv_min[0]))
    uv_span_h = max(0.0, float(uv_max[1] - uv_min[1]))
    span_subj = max(25.0, float(np.linalg.norm(p_max - p_min)))

    def residuals(params):
        Cx, Cy, Cz, az, pitch, hfov, cxn, cyn = params
        res = []
        for c in correspondences:
            pr = project_point(c["pos"], (Cx, Cy, Cz), az, pitch, hfov, cxn, cyn, aspect)
            w = c.get("weight", 1.0)
            if pr is None:
                res.extend([1200.0 * w, 1200.0 * w])
            else:
                res.extend([(pr[0] - c["uv"][0]) * img_w * w, (pr[1] - c["uv"][1]) * img_h * w])

        gy = sample_dem(dem, Cx, Cz)
        agl = Cy - gy
        if agl < 1.1:
            res.append((1.1 - agl) * 160.0)
        elif not no_agl_penalty and agl > 45.0:
            res.append((agl - 45.0) * 40.0)
        else:
            res.append(0.0)

        if mode == "shift":
            res.append(pitch * 5.5)
            res.append((cxn - 0.50) * 18.0)
            res.append((cyn - 0.62) * 4.0)
        elif mode == "modern":
            res.append((cxn - 0.50) * 160.0)
            res.append((cyn - 0.50) * 160.0)
            res.append(0.0)
        else:
            res.append((cxn - 0.50) * 20.0)
            res.append((cyn - 0.55) * 16.0)
            res.append(pitch * 0.8)
        return np.array(res, dtype=float)

    bounds = [
        (-520.0, 1080.0),
        (25.0, 1400.0) if no_agl_penalty else (25.0, 220.0),
        (-450.0, 450.0),
        (-180.0, 540.0),
        (-2.2, 2.2) if mode == "shift" else (-38.0, 38.0),
        (16.0, 96.0),
        (0.18, 0.82) if mode != "modern" else (0.40, 0.60),
        (0.22, 0.92) if mode != "modern" else (0.40, 0.60),
    ]
    lo = np.array([b[0] for b in bounds], dtype=float)
    hi = np.array([b[1] for b in bounds], dtype=float)

    def lm_run(x0, n_iter=180):
        x = np.clip(np.array(x0, dtype=float), lo, hi)
        lam = 1e-2
        steps = np.array([1e-3, 1e-3, 1e-3, 1e-3, 1e-3, 1e-3, 1e-4, 1e-4], dtype=float)
        r = residuals(x)
        cost = float(r @ r)
        for _ in range(n_iter):
            J = np.zeros((len(r), len(x)))
            for j in range(len(x)):
                xp = x.copy()
                xp[j] += steps[j]
                J[:, j] = (residuals(xp) - r) / steps[j]
            with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
                JTJ = J.T @ J
                diag_s = np.maximum(1.0, np.diag(JTJ))
                A = JTJ + lam * np.diag(diag_s)
                g = J.T @ r
            try:
                dx = -np.linalg.solve(A, g)
            except np.linalg.LinAlgError:
                break
            if not np.all(np.isfinite(dx)):
                lam = min(1e7, lam * 10.0)
                continue
            xn = np.clip(x + dx, lo, hi)
            rn = residuals(xn)
            cn = float(rn @ rn)
            if cn < cost:
                if abs(cost - cn) < 1e-6:
                    x, r, cost = xn, rn, cn
                    break
                x, r, cost = xn, rn, cn
                lam = max(1e-7, lam * 0.45)
            else:
                lam = min(1e7, lam * 5.0)
        return x, cost

    seeds = []
    seed_cfg = [
        (0.35, 76.0, 2.6),
        (0.65, 62.0, 14.0),
        (0.85, 58.0, 2.6),
        (1.55, 42.0, 2.6),
        (2.80, 32.0, 2.6),
    ]
    for deg in range(0, 360, 45):
        rad = math.radians(deg)
        for dist_mul, hf0, agl0 in seed_cfg:
            d = max(28.0, span_subj * dist_mul)
            sx = cx_subj + math.sin(rad) * d
            sz = cz_subj + math.cos(rad) * d
            sgy = sample_dem(dem, sx, sz)
            az_to_subj = (math.degrees(math.atan2(cx_subj - sx, -(cz_subj - sz))) + 360.0) % 360.0
            seeds.append([sx, sgy + agl0, sz, az_to_subj, 0.0, hf0, 0.50, 0.65 if mode != "modern" else 0.50])

    quick = []
    for s in seeds:
        x_q, c_q = lm_run(s, n_iter=40)
        quick.append((c_q, x_q))
    quick.sort(key=lambda t: t[0])

    best_x, best_c = None, 1e30
    for _, x_q in quick[:5]:
        x_f, c_f = lm_run(x_q, n_iter=260)
        if c_f < best_c:
            best_x, best_c = x_f, c_f

    Cx, Cy, Cz, az, pitch, hfov, cxn, cyn = best_x
    az = (float(az) + 360.0) % 360.0
    ground_y = sample_dem(dem, Cx, Cz)
    agl = Cy - ground_y
    lon, lat = xz_to_lonlat(dem, Cx, Cz)

    f_u = 1.0 / (2.0 * math.tan(math.radians(hfov) * 0.5))
    f_v = f_u * aspect
    vfov = math.degrees(2.0 * math.atan(0.5 / f_v))

    dist_subj = max(25.0, math.hypot(Cx - cx_subj, Cz - cz_subj))
    az_r, el_r = math.radians(az), math.radians(pitch)
    fx = math.sin(az_r) * math.cos(el_r)
    fy = math.sin(el_r)
    fz = -math.cos(az_r) * math.cos(el_r)
    tx = Cx + fx * dist_subj
    ty = Cy + fy * dist_subj
    tz = Cz + fz * dist_subj

    point_errors = []
    sq_errs = []
    for c in correspondences:
        pr = project_point(c["pos"], (Cx, Cy, Cz), az, pitch, hfov, cxn, cyn, aspect)
        if pr is None:
            du_px, dv_px, err_px = 999.0, 999.0, 999.0
            up, vp = -1.0, -1.0
        else:
            up, vp = pr
            du_px = (up - c["uv"][0]) * img_w
            dv_px = (vp - c["uv"][1]) * img_h
            err_px = math.hypot(du_px, dv_px)
        sq_errs.append(du_px ** 2 + dv_px ** 2)
        point_errors.append({
            "name": c["name"],
            "obs": [round(c["uv"][0], 4), round(c["uv"][1], 4)],
            "pred": [round(up, 4), round(vp, 4)],
            "dPx": [round(du_px, 1), round(dv_px, 1)],
            "errPx": round(err_px, 2),
        })

    rms_px = math.sqrt(sum(sq_errs) / max(1, len(sq_errs)))
    diag_px = math.hypot(img_w, img_h)
    rms_pct = (rms_px / diag_px) * 100.0
    wind = WINDS[int(round(az / 22.5)) % 16]
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    warnings = []
    if n_pts < 6:
        warnings.append(f"대응점이 {n_pts}쌍(6쌍 미만)으로 적어 오차(RMS) 표시를 그대로 믿기 어렵습니다 (6쌍 이상 권장).")
    if horiz_span < 14.0 or vert_span < 3.5 or (uv_span_w * uv_span_h) < 0.025:
        warnings.append(f"대응점이 좁은 범위(수평 {horiz_span:.1f}m · 높이 {vert_span:.1f}m)에 몰려 있어 촬영 위치·화각 오차가 커질 수 있습니다.")

    return {
        "camPos": [round(float(Cx), 2), round(float(Cy), 2), round(float(Cz), 2)],
        "target": [round(float(tx), 2), round(float(ty), 2), round(float(tz), 2)],
        "fov": round(float(vfov), 2),
        "hfov": round(float(hfov), 2),
        "principalPoint": [round(float(cxn), 4), round(float(cyn), 4)],
        "aspect": round(float(aspect), 4),
        "azimuthDeg": round(float(az), 2),
        "wind": wind,
        "pitchDeg": round(float(pitch), 2),
        "groundY": round(float(ground_y), 2),
        "aglM": round(float(agl), 2),
        "subjectDistM": round(float(dist_subj), 1),
        "lonLat": [round(float(lon), 6), round(float(lat), 6)],
        "rmsPx": round(float(rms_px), 2),
        "rmsPct": round(float(rms_pct), 2),
        "solveTimeMs": round(elapsed_ms, 1),
        "pointErrors": point_errors,
        "pointSpreadM": [round(horiz_span, 1), round(vert_span, 1)],
        "warnings": warnings,
    }


def save_reproj_diagnostic(photo_path, out_path, correspondences, solved, save_worst_montage=True):
    im_orig = Image.open(photo_path).convert("RGB")
    w, h = im_orig.size
    im = im_orig.copy()
    draw = ImageDraw.Draw(im)
    for c, pe in zip(correspondences, solved["pointErrors"]):
        xo, yo = c["uv"][0] * w, c["uv"][1] * h
        xp, yp = pe["pred"][0] * w, pe["pred"][1] * h
        draw.ellipse((xo - 6, yo - 6, xo + 6, yo + 6), outline=(0, 255, 130), width=2)
        if xp >= 0 and yp >= 0:
            draw.line((xo, yo, xp, yp), fill=(255, 220, 40), width=2)
            draw.ellipse((xp - 4, yp - 4, xp + 4, yp + 4), fill=(255, 65, 55))
        draw.text((xo + 8, yo - 7), f"{c['name']} ({pe['errPx']:.1f}px)", fill=(255, 248, 190))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    im.save(out_path, quality=92)

    worst_path = None
    if save_worst_montage and solved["pointErrors"]:
        worst = sorted(solved["pointErrors"], key=lambda e: -e["errPx"])[:4]
        tile_sz = 360
        montage = Image.new("RGB", (tile_sz * 2, tile_sz * 2), (16, 18, 20))
        half_crop = max(48, int(round(min(w, h) * 0.085)))
        for idx, pe in enumerate(worst):
            xo, yo = pe["obs"][0] * w, pe["obs"][1] * h
            xp, yp = pe["pred"][0] * w, pe["pred"][1] * h
            cx = int(round((xo + (xp if xp >= 0 else xo)) * 0.5))
            cy = int(round((yo + (yp if yp >= 0 else yo)) * 0.5))
            x0, y0 = max(0, cx - half_crop), max(0, cy - half_crop)
            x1, y1 = min(w, x0 + 2 * half_crop), min(h, y0 + 2 * half_crop)
            x0, y0 = max(0, x1 - 2 * half_crop), max(0, y1 - 2 * half_crop)
            crop = im_orig.crop((x0, y0, x1, y1)).resize((tile_sz, tile_sz), Image.Resampling.LANCZOS)
            cdraw = ImageDraw.Draw(crop, "RGBA")
            cw, ch = max(1, x1 - x0), max(1, y1 - y0)
            # Fine 0.01 normalized grid inside zoomed crop
            for gi in range(1, 100):
                gu = gi / 100.0
                if x0 <= gu * w <= x1:
                    gx = int(round((gu * w - x0) / cw * tile_sz))
                    cdraw.line([(gx, 0), (gx, tile_sz)], fill=(255, 215, 70, 120) if gi % 5 == 0 else (255, 255, 255, 50))
                    if gi % 2 == 0:
                        cdraw.text((gx + 2, tile_sz - 14), f".{gi:02d}", fill=(255, 235, 130, 230))
                if y0 <= gu * h <= y1:
                    gy = int(round((gu * h - y0) / ch * tile_sz))
                    cdraw.line([(0, gy), (tile_sz, gy)], fill=(90, 235, 255, 120) if gi % 5 == 0 else (255, 255, 255, 50))
                    if gi % 2 == 0:
                        cdraw.text((3, gy + 2), f".{gi:02d}", fill=(130, 240, 255, 230))
            txo, tyo = (xo - x0) / cw * tile_sz, (yo - y0) / ch * tile_sz
            txp, typ = (xp - x0) / cw * tile_sz, (yp - y0) / ch * tile_sz
            cdraw.ellipse((txo - 7, tyo - 7, txo + 7, tyo + 7), outline=(0, 255, 130, 255), width=2)
            if xp >= 0 and yp >= 0:
                cdraw.line((txo, tyo, txp, typ), fill=(255, 220, 40, 255), width=2)
                cdraw.ellipse((txp - 5, typ - 5, txp + 5, typ + 5), fill=(255, 65, 55, 255))
            cdraw.rectangle((0, 0, tile_sz, 22), fill=(12, 16, 20, 220))
            cdraw.text((6, 5), f"#{idx+1} {pe['name']} err={pe['errPx']:.1f}px obs={pe['obs']} pred={pe['pred']}", fill=(255, 240, 170, 255))
            montage.paste(crop, ((idx % 2) * tile_sz, (idx // 2) * tile_sz))
        root, ext = os.path.splitext(out_path)
        worst_path = f"{root}_worst{ext or '.jpg'}"
        montage.save(worst_path, quality=92)
    return worst_path


def _upsert_json_preset_list(json_path, preset_entry):
    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            presets = json.load(f)
    else:
        presets = []
    replaced = False
    for idx, p in enumerate(presets):
        if p.get("id") == preset_entry["id"]:
            presets[idx] = preset_entry
            replaced = True
            break
    if not replaced:
        presets.append(preset_entry)
    presets.sort(key=lambda p: (int(re.sub(r"[^0-9]", "", str(p.get("year", "0"))) or 0), p.get("id", "")))
    os.makedirs(os.path.dirname(os.path.abspath(json_path)), exist_ok=True)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(presets, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return len(presets), replaced


def upsert_preset_files(preset_entry):
    return _upsert_json_preset_list(PRESETS_JSON_PATH, preset_entry)


def sync_index_and_manifest():
    """Rebuild 3D photo match index and synchronize archive_version.json, index.html, and SHA-256 manifest."""
    from scripts.auto_matcher import build_reference_index

    idx_path, _, idx_sec = build_reference_index(verbose=False)
    ver = "1.0.2"
    ed_kr = "제1.0.2판"
    if os.path.exists(VERSION_JSON_PATH):
        with open(VERSION_JSON_PATH, "r", encoding="utf-8") as f:
            vdoc = json.load(f)
        ver = str(vdoc.get("version", ver))
        ed_full = str(vdoc.get("edition", ed_kr))
        ed_kr = ed_full.split(" ")[0] if ed_full else ed_kr

    script_p = os.path.join(BASE_DIR, "scripts", "build_version_manifest.py")
    r1 = subprocess.run([sys.executable, script_p, "--version", ver, "--edition-kr", ed_kr], capture_output=True, text=True, check=True)
    r2 = subprocess.run([sys.executable, script_p, "--check-only"], capture_output=True, text=True, check=True)
    return {
        "indexPath": idx_path,
        "indexBuildSec": round(idx_sec, 2),
        "manifestUpdated": json.loads(r1.stdout),
        "manifestCheck": json.loads(r2.stdout),
    }


def _is_port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):
            return True
    except OSError:
        return False


def _edge_map(img, keep=0.12):
    """사진·3D 그림의 외곽선(밝기 기울기 상위 keep 비율)을 0/1 배열로."""
    from PIL import ImageFilter
    g = np.asarray(img.convert("L").filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32)
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]
    gy[1:-1, :] = g[2:, :] - g[:-2, :]
    m = np.hypot(gx, gy)
    thr = np.quantile(m, 1.0 - keep)
    return m > max(thr, 6.0)


def _near_fraction(src, dst, radius):
    """src 외곽선 점 가운데 radius px 안에 dst 외곽선이 있는 비율."""
    # 한 변 2*radius+1 인 네모 창 안에 dst 점이 하나라도 있는가. 가로·세로로 나눠 누적합으로 구한다
    # (PIL MaxFilter 와 결과가 같고, 사진의 원래 화소 크기로 만든 큰 그림에서도 몇 초 안에 끝난다).
    d = np.asarray(dst, dtype=bool)
    for axis in (1, 0):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (radius, radius)
        c = np.cumsum(np.pad(d, pad).astype(np.int32), axis=axis)
        c = np.concatenate([np.zeros_like(c.take([0], axis=axis)), c], axis=axis)
        n = d.shape[axis]
        d = (c.take(range(2 * radius + 1, 2 * radius + 1 + n), axis=axis) - c.take(range(n), axis=axis)) > 0
    n = src.sum()
    return float((src & d).sum() / n) if n else 0.0


def outline_compare(photo_png, render_png, out_png):
    """3D만 찍은 그림의 외곽선(빨강)을 사진 위에 겹친 그림과, 외곽선이 사진 외곽선 가까이에 있는 비율을 낸다.
    비율은 같은 외곽선을 화면 가로 6%만큼 옮겨 놓았을 때의 비율과 함께 적는다(어긋난 정합은 두 값이 비슷하다)."""
    ph = Image.open(photo_png).convert("RGB")
    rd = Image.open(render_png).convert("RGB").resize(ph.size)
    e_ph, e_rd = _edge_map(ph, 0.14), _edge_map(rd, 0.10)
    w = ph.size[0]
    rad = max(3, int(round(w * 0.008)))
    near = _near_fraction(e_rd, e_ph, rad)
    sh = max(8, int(w * 0.06))
    base = []
    for dx, dy in ((sh, 0), (-sh, 0), (0, sh), (0, -sh)):
        base.append(_near_fraction(np.roll(np.roll(e_rd, dx, axis=1), dy, axis=0), e_ph, rad))
    gray = np.asarray(ph.convert("L"), dtype=np.float32) * 0.8
    rgb = np.stack([gray, gray, gray], axis=-1)
    rgb[e_rd] = [255, 30, 30]
    Image.fromarray(rgb.astype(np.uint8)).save(out_png)
    return {"outlinePng": out_png, "nearRadiusPx": rad, "nearFraction": round(near, 3),
            "shiftedNearFraction": round(float(np.mean(base)), 3)}


def run_qa_capture(preset_id, tag, port=8765, out_dir=None, software_gl=False, outline=False):
    try:
        from playwright.sync_api import sync_playwright
    except ModuleNotFoundError:
        _reexec_with_system_python()
        raise

    out_dir = out_dir or os.path.join(BASE_DIR, "blender/renders")
    os.makedirs(out_dir, exist_ok=True)
    errors, bad_responses = [], []
    t0 = time.perf_counter()

    temp_srv = None
    active_port = port
    if not _is_port_open(port):
        class QuietHandler(SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

        class WideThreadingServer(ThreadingHTTPServer):
            request_queue_size = 256
            daemon_threads = True

        handler = functools.partial(QuietHandler, directory=BASE_DIR)
        temp_srv = WideThreadingServer(("127.0.0.1", 0), handler)
        active_port = temp_srv.server_address[1]
        threading.Thread(target=temp_srv.serve_forever, daemon=True).start()

    backend_used = "software_swiftshader" if software_gl else "hardware_gpu"
    try:
        with sync_playwright() as p:
            chrome_exe = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
            arg_sets = (
                [["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"]]
                if software_gl
                else [
                    ["--enable-webgl", "--ignore-gpu-blocklist"],
                    ["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"],
                ]
            )
            browser = None
            page = None
            gl_renderer = ""

            def _listen(pg):
                pg.on("console", lambda m: errors.append(f"CONSOLE_{m.type}: {m.text}") if m.type == "error" else None)
                pg.on("pageerror", lambda e: errors.append(f"PAGEERROR: {e}"))
                pg.on("response", lambda r: bad_responses.append(f"{r.status} {r.url}") if r.status >= 400 else None)

            for idx_try, args_gl in enumerate(arg_sets):
                launch_kw = dict(headless=True, args=args_gl)
                if os.path.exists(chrome_exe):
                    launch_kw["executable_path"] = chrome_exe
                browser = p.chromium.launch(**launch_kw)
                ctx = browser.new_context(viewport={"width": 1600, "height": 1000}, device_scale_factor=1)
                page = ctx.new_page()
                errors.clear()
                bad_responses.clear()
                _listen(page)

                page.goto(f"http://127.0.0.1:{active_port}/viewer/", wait_until="domcontentloaded", timeout=60000)
                gl_renderer = page.evaluate(
                    """() => {
                        const c = document.createElement('canvas');
                        const gl = c.getContext('webgl2') || c.getContext('webgl');
                        if (!gl) return 'NO_WEBGL';
                        const ext = gl.getExtension('WEBGL_debug_renderer_info');
                        return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
                    }"""
                )
                if gl_renderer != "NO_WEBGL" or idx_try == len(arg_sets) - 1:
                    backend_used = "software_swiftshader" if ("SwiftShader" in gl_renderer or software_gl or idx_try > 0) else "hardware_gpu"
                    break
                browser.close()

            def _open_preset(page):
                page.wait_for_function("() => { const o = document.getElementById('loading-overlay'); return Boolean(window.__APP__ && window.__APP__.buildingsSys && o && o.classList.contains('hidden')); }", timeout=300000)

                page.evaluate(
                    """(pid) => {
                        window.__APP__.activatePhotoPreset(pid);
                        const s = window.__APP__.state;
                        if (s.presetAnchorPos && s.presetAnchorTgt) {
                            window.__APP__.flyCamera(s.presetAnchorPos, s.presetAnchorTgt, s.presetAnchorFov, 1);
                        }
                        const rng = document.getElementById('rng-photo-alpha');
                        rng.value = '0.50';
                        rng.dispatchEvent(new Event('input'));
                    }""",
                    preset_id,
                )
                page.wait_for_function(
                    """() => {
                        const img = document.getElementById('photo-overlay-img');
                        return img && img.complete && img.naturalWidth > 0;
                    }""",
                    timeout=15000,
                )
                # 이 시대 화면에 보일 건물의 모델이 모두 불린 뒤에 찍는다(판정 프로그램이 뷰어 사본 화면에서 쓰는 조건과 같다).
                # 다 불리지 않으면 건물이 빠진 그림을 만들지 않고 시간 초과로 멈춘다.
                page.wait_for_function(
                    "() => { const it = window.__APP__.buildingsSys.meshItems; return !it.some(x => x.group.visible && x.group.userData.glbPending); }",
                    timeout=180000,
                )
                page.evaluate(
                    """() => new Promise((resolve) => {
                        requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(() => {
                            window.__APP__.drawLocatorMinimap();
                            resolve(true);
                        })));
                    })"""
                )
                page.wait_for_timeout(120)

            _open_preset(page)
            shot_scale = 1.0
            if outline:
                # 겹친 그림은 사진의 원래 화소 크기 이상으로 만든다. 화면의 사진 틀이 사진보다 작으면 그 비율만큼 화면 배율을 올려 다시 연다.
                need = page.evaluate(
                    """() => {
                        const img = document.getElementById('photo-overlay-img');
                        const r = document.getElementById('photo-stage-box').getBoundingClientRect();
                        return Math.max(img.naturalWidth / r.width, img.naturalHeight / r.height);
                    }"""
                )
                if need > 1.0:
                    shot_scale = math.ceil(float(need) * 100.0) / 100.0
                    ctx.close()
                    ctx = browser.new_context(viewport={"width": 1600, "height": 1000}, device_scale_factor=shot_scale)
                    page = ctx.new_page()
                    errors.clear()
                    bad_responses.clear()
                    _listen(page)
                    page.goto(f"http://127.0.0.1:{active_port}/viewer/", wait_until="domcontentloaded", timeout=60000)
                    _open_preset(page)
            visible_models = page.evaluate(
                "() => { const it = window.__APP__.buildingsSys.meshItems.filter(x => x.group.visible); return {loaded: it.filter(x => x.group.userData.glbLoaded).length, pending: it.filter(x => x.group.userData.glbPending).length}; }"
            )
            out_alpha = os.path.join(out_dir, f"qa_pnp_{tag}.png")
            page.screenshot(path=out_alpha)
            outline_res = None
            if outline:
                # 사진 틀 안을 3D만 / 사진만 따로 찍어 외곽선을 겹친다(이름표·패널·안내선은 숨김).
                rect = page.evaluate(
                    """() => {
                        const st = document.createElement('style');
                        st.id = 'qa-outline-hide';
                        st.textContent = `.topbar,.era-sub-bar,#photo-compare-bar,#photo-locator-card,.dock,#pnp-calibrator-card,#toast{visibility:hidden!important}`;
                        document.head.appendChild(st);
                        const stage = document.getElementById('stage');
                        const canvas = stage.querySelector('canvas');
                        for (const el of stage.querySelectorAll('*')) {
                            if (el === canvas || el.contains(canvas)) continue;
                            if (el.id === 'photo-overlay-layer' || el.id === 'photo-stage-box' || el.id === 'photo-overlay-img') continue;
                            if (el.closest('#photo-stage-box') || !el.closest('#photo-overlay-layer')) el.style.visibility = 'hidden';
                        }
                        const lay = document.getElementById('photo-overlay-layer');
                        lay.style.visibility = 'visible';
                        document.getElementById('photo-stage-box').style.visibility = 'visible';
                        const box = document.getElementById('photo-stage-box');
                        box.style.outline = 'none'; box.style.border = '0'; box.style.boxShadow = 'none';
                        const r = box.getBoundingClientRect();
                        return {x: r.left, y: r.top, width: r.width, height: r.height};
                    }"""
                )
                clip = {k: float(v) for k, v in rect.items()}
                nat = page.evaluate("() => { const i = document.getElementById('photo-overlay-img'); return [i.naturalWidth, i.naturalHeight]; }")
                def _alpha(v):
                    page.evaluate("(v) => { const img = document.getElementById('photo-overlay-img'); img.style.visibility = 'visible'; const rng = document.getElementById('rng-photo-alpha'); rng.value = v; rng.dispatchEvent(new Event('input')); }", v)
                    page.evaluate("() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(true))))")
                    page.wait_for_timeout(150)
                _alpha("0")
                out_3d = os.path.join(out_dir, f"qa_3donly_{tag}.png")
                page.screenshot(path=out_3d, clip=clip)
                _alpha("1")
                out_ph = os.path.join(out_dir, f"qa_photoonly_{tag}.png")
                page.screenshot(path=out_ph, clip=clip)
                outline_res = outline_compare(out_ph, out_3d, os.path.join(out_dir, f"qa_outline_{tag}.png"))
                outline_res.update({"render3dPng": out_3d, "photoPng": out_ph, "photoNaturalSize": nat, "outlineSize": list(Image.open(outline_res["outlinePng"]).size), "screenScale": shot_scale})
                if outline_res["outlineSize"][0] < nat[0] - 2 or outline_res["outlineSize"][1] < nat[1] - 2:  # 화면을 찍을 때 반올림으로 1～2화소 작아질 수 있다
                    raise RuntimeError(f"겹친 그림이 사진보다 작음: {outline_res['outlineSize']} < {nat}")
                page.evaluate("() => { document.getElementById('qa-outline-hide')?.remove(); }")

            page.click("#btn-pcb-bird")
            page.wait_for_timeout(720)
            page.evaluate("() => window.__APP__.drawLocatorMinimap()")
            page.wait_for_timeout(80)
            out_bird = os.path.join(out_dir, f"qa_locator_bird_{tag}.png")
            page.screenshot(path=out_bird)
            browser.close()
    finally:
        if temp_srv is not None:
            temp_srv.shutdown()
            temp_srv.server_close()

    return {
        "presetId": preset_id,
        "alphaPng": out_alpha,
        "birdPng": out_bird,
        "backend": backend_used,
        "glRenderer": gl_renderer,
        "usedTempServer": temp_srv is not None,
        "badResponses": bad_responses,
        "errors": errors,
        "elapsedSec": round(time.perf_counter() - t0, 2),
        "outline": outline_res,
        "visibleModels": visible_models,
    }


def cmd_grid(args):
    w, h, aspect = render_measurement_grid(args.photo, args.out, copy_to=args.copy_to)
    print(json.dumps({"width": w, "height": h, "aspect": round(aspect, 4), "gridPath": args.out, "copiedTo": args.copy_to}, ensure_ascii=False))


def cmd_solve(args):
    lm_dict = load_landmarks_dict()
    with open(args.spec, "r", encoding="utf-8") as f:
        spec = json.load(f)
    meta = spec.get("presetMeta", {})
    dem = load_dem(era=resolve_preset_era(meta), year=resolve_preset_shot_year(meta))

    photo_path = spec["photoPath"]
    if not os.path.isabs(photo_path):
        photo_path = os.path.join(BASE_DIR, "viewer", photo_path)
    im = Image.open(photo_path)
    w, h = im.size

    correspondences = []
    for item in spec["points"]:
        if "landmark" in item:
            key = item["landmark"]
            if key not in lm_dict:
                raise KeyError(f"Unknown landmark '{key}' in landmarks_3d.json. Available keys: {len(lm_dict)}")
            pos = lm_dict[key]["pos"]
            name = key
        else:
            pos = tuple(float(v) for v in item["pos"])
            name = item.get("name", "custom_pt")
        correspondences.append({
            "name": name,
            "pos": pos,
            "uv": (float(item["uv"][0]), float(item["uv"][1])),
            "weight": float(item.get("weight", 1.0)),
        })

    if len(correspondences) < 4:
        raise ValueError("At least 4 2D-3D correspondences are required for PnP.")

    mode = spec.get("mode", args.mode or "shift")
    no_agl_penalty = bool(args.no_agl_penalty or spec.get("noAglPenalty", False))
    solved = solve_pnp_multistart(correspondences, w, h, dem, mode=mode, no_agl_penalty=no_agl_penalty)

    if args.diag:
        worst_p = save_reproj_diagnostic(photo_path, args.diag, correspondences, solved, save_worst_montage=not args.no_zoom_worst)
        solved["diagnosticImage"] = args.diag
        if worst_p:
            solved["worstZoomMontage"] = worst_p

    preset_id = None
    if args.register or spec.get("register"):
        meta = spec.get("presetMeta", {})
        preset_id = meta["id"]
        rel_url = spec.get("photoUrl")
        if not rel_url:
            rel_url = os.path.relpath(photo_path, os.path.join(BASE_DIR, "viewer")).replace("\\", "/")
        preset_entry = {
            "id": preset_id,
            "title": meta["title"],
            "year": str(meta["year"]),
            "era": int(meta["era"]),
            "mapLayer": meta["mapLayer"],
            "photoUrl": rel_url,
            "camPos": solved["camPos"],
            "target": solved["target"],
            "fov": solved["fov"],
            "hfov": solved["hfov"],
            "principalPoint": solved["principalPoint"],
            "aspect": solved["aspect"],
            "spotName": meta.get("spotName", f"역산 촬영지점 ({solved['wind']} {solved['azimuthDeg']:.0f}°)"),
            "direction": meta.get("direction", f"{solved['wind']} {solved['azimuthDeg']:.1f}° (수평화각 {solved['hfov']:.1f}°)"),
            "source": meta.get("source", "외부 아카이브 정합 사진"),
            "visibleLandmarks": meta.get("visibleLandmarks", ["대한의원 본관"]),
            "landmarks": meta.get("landmarks", [{"id": "daehan_main", "label": "① 대한의원 본관"}]),
        }
        for opt_k in ("yearKind", "yearPublished", "shotFrom", "shotTo", "shotBasis"):
            if opt_k in meta:
                preset_entry[opt_k] = meta[opt_k]
        total_cnt, was_replaced = upsert_preset_files(preset_entry)
        solved["registeredPreset"] = {
            "id": preset_id,
            "totalPresets": total_cnt,
            "updatedExisting": was_replaced,
            "presetsPath": PRESETS_JSON_PATH,
        }

    if args.sync_manifest:
        solved["manifestSync"] = sync_index_and_manifest()

    if args.qa and preset_id:
        tag = args.tag or re.sub(r"^preset_", "", preset_id)
        solved["qa"] = run_qa_capture(preset_id, tag, port=args.port, software_gl=args.software_gl)

    print(json.dumps(solved, ensure_ascii=False, indent=2))


def cmd_auto(args):
    from scripts.auto_matcher import (
        auto_match_photo,
        detect_scan_crop_box,
        generate_landmarks_atlas,
        suggest_visible_landmarks,
    )

    t_wall0 = time.perf_counter()
    src_path = os.path.abspath(args.photo)
    tag = args.tag or (re.sub(r"^preset_", "", args.id) if args.id else re.sub(r"[^a-zA-Z0-9_-]+", "_", os.path.splitext(os.path.basename(src_path))[0]))

    ingest_info = {"sourcePhoto": src_path}
    if args.save_raw:
        raw_dest = args.save_raw if os.path.isabs(args.save_raw) else os.path.join(BASE_DIR, args.save_raw)
        os.makedirs(os.path.dirname(raw_dest), exist_ok=True)
        shutil.copy2(src_path, raw_dest)
        raw_im = Image.open(raw_dest)
        ingest_info["rawSaved"] = {"path": raw_dest, "size": list(raw_im.size), "sha256": sha256_file(raw_dest)}

    work_photo = src_path
    crop_box = None
    if args.crop:
        crop_box = tuple(int(v.strip()) for v in args.crop.split(","))
    elif args.auto_crop:
        crop_box = detect_scan_crop_box(src_path)

    if args.save_photo or crop_box is not None:
        dest_photo = (
            (args.save_photo if os.path.isabs(args.save_photo) else os.path.join(BASE_DIR, args.save_photo))
            if args.save_photo
            else os.path.join(BASE_DIR, "blender/renders", f"cropped_{tag}.jpg")
        )
        os.makedirs(os.path.dirname(dest_photo), exist_ok=True)
        im = Image.open(src_path).convert("RGB")
        if crop_box is not None:
            im = im.crop(crop_box)
        im.thumbnail((1600, 1200), Image.Resampling.LANCZOS)
        im.save(dest_photo, quality=90)
        work_photo = dest_photo
        ingest_info["viewerPhoto"] = {
            "path": dest_photo,
            "cropBox": list(crop_box) if crop_box else None,
            "size": list(im.size),
            "aspect": round(im.size[0] / im.size[1], 4),
            "sha256": sha256_file(dest_photo),
        }

    diag_path = args.diag or os.path.join(BASE_DIR, "blender/renders", f"diag_auto_{tag}.jpg")
    exclude_ids = tuple(args.exclude_id) if args.exclude_id else ()
    res = auto_match_photo(
        work_photo,
        exclude_ids=exclude_ids,
        mode=args.mode,
        no_agl_penalty=args.no_agl_penalty,
        diag_out=diag_path,
    )
    res["ingest"] = ingest_info

    can_register = res["status"] == "AUTO_OK" or (args.allow_low_confidence and res["status"] == "LOW_CONFIDENCE")
    if not can_register:
        grid_out = os.path.join(BASE_DIR, "blender/renders", f"grid_{tag}.jpg")
        w, h, asp = render_measurement_grid(work_photo, grid_out)
        if not os.path.exists(ATLAS_DEFAULT_PATH):
            generate_landmarks_atlas(ATLAS_DEFAULT_PATH)
        res["fallbackPrepared"] = {
            "gridPath": grid_out,
            "atlasPath": ATLAS_DEFAULT_PATH,
            "imageSize": [w, h],
            "aspect": round(asp, 4),
        }
    elif args.register:
        if not (args.id and args.title and args.year and args.era and args.map_layer):
            raise ValueError("--register requires --id, --title, --year, --era, and --map-layer")
        rel_url = os.path.relpath(work_photo, os.path.join(BASE_DIR, "viewer")).replace("\\", "/")
        vis_names, callouts = suggest_visible_landmarks(res, int(args.era))
        preset_entry = {
            "id": args.id,
            "title": args.title,
            "year": str(args.year),
            "era": int(args.era),
            "mapLayer": args.map_layer,
            "photoUrl": rel_url,
            "camPos": res["camPos"],
            "target": res["target"],
            "fov": res["fov"],
            "hfov": res["hfov"],
            "principalPoint": res["principalPoint"],
            "aspect": res["aspect"],
            "spotName": args.spot_name or f"역산 촬영지점 ({res['wind']} {res['azimuthDeg']:.0f}°)",
            "direction": args.direction or f"{res['wind']} {res['azimuthDeg']:.1f}° (수평화각 {res['hfov']:.1f}°)",
            "source": args.source or "외부 아카이브 정합 사진",
            "visibleLandmarks": vis_names,
            "landmarks": callouts,
        }
        total_cnt, was_replaced = upsert_preset_files(preset_entry)
        res["registeredPreset"] = {
            "id": args.id,
            "totalPresets": total_cnt,
            "updatedExisting": was_replaced,
            "presetsPath": PRESETS_JSON_PATH,
        }
        if args.sync_manifest:
            res["manifestSync"] = sync_index_and_manifest()
        if args.qa:
            res["qa"] = run_qa_capture(args.id, tag, port=args.port, software_gl=args.software_gl)

    res["totalWallSec"] = round(time.perf_counter() - t_wall0, 2)
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_qa(args):
    res = run_qa_capture(args.preset_id, args.tag, port=args.port, out_dir=args.out_dir, software_gl=args.software_gl, outline=args.outline)
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_index(args):
    from scripts.auto_matcher import build_reference_index

    path, meta, elapsed = build_reference_index(verbose=not args.quiet)
    print(json.dumps({"indexPath": path, "presetsIndexed": len(meta), "elapsedSec": round(elapsed, 2)}, ensure_ascii=False))


def cmd_atlas(args):
    from scripts.auto_matcher import generate_landmarks_atlas

    t0 = time.perf_counter()
    out = generate_landmarks_atlas(args.out or ATLAS_DEFAULT_PATH)
    print(json.dumps({"atlasPath": out, "elapsedSec": round(time.perf_counter() - t0, 2)}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description="Fast Shift-Lens PnP Auto-Matcher, Registrar & GPU QA")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_auto = sub.add_parser("auto", help="One-step zero-manual auto calibration, crop, registration, manifest sync & QA")
    p_auto.add_argument("--photo", required=True, help="Input photo path")
    p_auto.add_argument("--save-raw", default=None, help="Save intact archival raw copy to path")
    p_auto.add_argument("--save-photo", default=None, help="Save cropped/viewer-ready photo to path")
    p_auto.add_argument("--auto-crop", action="store_true", help="Auto-detect & trim uniform scanner border")
    p_auto.add_argument("--crop", default=None, help="Explicit crop box x0,y0,x1,y1")
    p_auto.add_argument("--mode", choices=["shift", "free", "modern"], default="shift")
    p_auto.add_argument("--no-agl-penalty", action="store_true")
    p_auto.add_argument("--exclude-id", action="append", default=[], help="Exclude reference preset id(s) (for LOO verification)")
    p_auto.add_argument("--diag", default=None)
    p_auto.add_argument("--tag", default=None)
    p_auto.add_argument("--register", action="store_true")
    p_auto.add_argument("--allow-low-confidence", action="store_true")
    p_auto.add_argument("--id", default=None)
    p_auto.add_argument("--title", default=None)
    p_auto.add_argument("--year", default=None)
    p_auto.add_argument("--era", type=int, default=None)
    p_auto.add_argument("--map-layer", default=None)
    p_auto.add_argument("--source", default=None)
    p_auto.add_argument("--spot-name", default=None)
    p_auto.add_argument("--direction", default=None)
    p_auto.add_argument("--sync-manifest", action="store_true", help="Rebuild index + run build_version_manifest.py + --check-only")
    p_auto.add_argument("--qa", action="store_true", help="Run GPU-accelerated 2-shot WebGL QA immediately")
    p_auto.add_argument("--port", type=int, default=8765)
    p_auto.add_argument("--software-gl", action="store_true")
    p_auto.set_defaults(func=cmd_auto)

    p_grid = sub.add_parser("grid", help="Generate fine normalized [0..1] measurement grid overlay")
    p_grid.add_argument("--photo", required=True)
    p_grid.add_argument("--out", required=True)
    p_grid.add_argument("--copy-to", default=None)
    p_grid.set_defaults(func=cmd_grid)

    p_solve = sub.add_parser("solve", help="Solve Shift-Lens PnP from JSON spec against landmarks_3d.json")
    p_solve.add_argument("--spec", required=True)
    p_solve.add_argument("--mode", choices=["shift", "free", "modern"], default=None)
    p_solve.add_argument("--no-agl-penalty", action="store_true")
    p_solve.add_argument("--diag", default=None)
    p_solve.add_argument("--no-zoom-worst", action="store_true")
    p_solve.add_argument("--register", action="store_true")
    p_solve.add_argument("--sync-manifest", action="store_true")
    p_solve.add_argument("--qa", action="store_true")
    p_solve.add_argument("--tag", default=None)
    p_solve.add_argument("--port", type=int, default=8765)
    p_solve.add_argument("--software-gl", action="store_true")
    p_solve.set_defaults(func=cmd_solve)

    p_qa = sub.add_parser("qa", help="Capture 50%% alpha & bird's-eye WebGL QA screenshots for a single preset")
    p_qa.add_argument("--preset-id", required=True)
    p_qa.add_argument("--tag", required=True)
    p_qa.add_argument("--port", type=int, default=8765)
    p_qa.add_argument("--out-dir", default=None)
    p_qa.add_argument("--software-gl", action="store_true")
    p_qa.add_argument("--outline", action="store_true", help="3D만·사진만 따로 찍어 3D 외곽선(빨강)을 사진에 겹친 qa_outline_<tag>.png 를 만든다")
    p_qa.set_defaults(func=cmd_qa)

    p_idx = sub.add_parser("index", help="Build or refresh 3D reference photo match index")
    p_idx.add_argument("--quiet", action="store_true")
    p_idx.set_defaults(func=cmd_index)

    p_atlas = sub.add_parser("atlas", help="Render 2x2 visual landmark reference atlas")
    p_atlas.add_argument("--out", default=None)
    p_atlas.set_defaults(func=cmd_atlas)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
