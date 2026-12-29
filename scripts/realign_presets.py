#!/usr/bin/env python3
"""사진 프리셋 정합점(사진 위 좌표 ↔ 3D 점)을 한 파일에서 읽어 점검하고 카메라를 다시 구한다.

정합점 파일: scripts/photo_points/preset_points.json (프리셋 60종)

  점검        python3 scripts/realign_presets.py check            # 전 프리셋, 저장 때보다 어긋난 것만 표시
              python3 scripts/realign_presets.py check --id preset_1936_keijo_yiran
  다시 구하기  python3 scripts/realign_presets.py solve --id <프리셋>           # 결과만 출력
              python3 scripts/realign_presets.py solve --id <프리셋> --apply   # photo_presets.json 에 적음
  재현 시험    python3 scripts/realign_presets.py selftest          # 지금 카메라에서 다시 풀어 같은 값이 나오는지
  정합 검사    python3 scripts/realign_presets.py gate [--id ...] [--json 파일]
              # 풀이 오차·한 점씩 뺀 어긋남·사방에서 다시 풀기·주점·화각·발판 위 사진기 높이. 불통과면 끝 코드 1.
              # 「정합 끝」은 이 검사 통과 + match_photo.py qa --outline 겹친 그림을 사람이 연 뒤에만 쓴다.
  정합 기록    python3 scripts/realign_presets.py record [--id ...]
              # 입력(정합점·특징점·땅·카메라)이 바뀐 프리셋만 gate 로 다시 검사해 scripts/photo_points/gate_record.json 에 적는다.
              python3 scripts/realign_presets.py seen --id <프리셋> --image <겹친 그림> --building <건물id>=맞음|어긋남|"안 보임" --note "<무엇이 겹치는지>"
              # 겹친 그림을 연 쪽이 본 것을 적는다. --result 맞음|어긋남 을 붙인다. 검사 통과 여부와 상관없이 받는다.
              python3 scripts/realign_presets.py table [--id ...]   # 보고에 그대로 붙이는 표
              python3 scripts/realign_presets.py close --id <프리셋> --tried "<해 본 방법과 남은 차이>"
              # 통과하던 사진이 9-3을 다 밟아도 맞지 않을 때 검사 불통과로 닫는다. 그 사진은 판정에 쓰지 않는다.
              # 커밋 전 검사가 이 기록이 없거나 옛것이거나 통과하던 것이 불통과가 되면 커밋을 막는다(2026-12-18).
  premise     python3 scripts/realign_presets.py premise --id <프리셋> --range   # 촬영점을 새로 구할 때 가장 먼저 돌린다
              # 그 시기의 땅에서 거리마다, 사진에 보이는 점이 땅에 가리지 않는지·사람 키·그때 렌즈를 보고 놓일 수 있는 거리를 출력한다.
              # solve --apply 와 seen 맞음은 전제에 맞지 않는 카메라를 받지 않는다(2026-12-29).

화면 확인은 기존 명령을 쓴다: python3 scripts/match_photo.py qa --preset-id <프리셋> --tag <이름>
"""
import re
import argparse
import datetime
import hashlib
import json
import math
import os
import sys

import numpy as np
from PIL import Image

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(BASE, "scripts"))

import match_photo as mp  # noqa: E402
import terrain_loader as tl  # noqa: E402

POINTS_PATH = os.path.join(BASE, "scripts/photo_points/preset_points.json")
GATE_RECORD_PATH = os.path.join(BASE, "scripts/photo_points/gate_record.json")
PRESETS_PATH = os.path.join(BASE, "viewer/data/photo_presets.json")
BUILDINGS_PATH = os.path.join(BASE, "viewer/data/buildings.json")
MANIFEST_PATH = os.path.join(BASE, "viewer/assets/models/manifest.json")
WINDS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]

STALE_RMS_PX = 1.0     # 저장 때보다 재투영 오차가 이만큼 늘면 「어긋남」
REPRO_POS_M = 0.30     # 재현 시험: 카메라 위치가 이 안에서 다시 나오면 「재현됨」


def _jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


class Context:
    """땅·건물·특징점을 한 번만 읽어 둔다."""

    def __init__(self):
        self.presets = _jload(PRESETS_PATH)
        self.by_id = {p["id"]: p for p in self.presets}
        self.points = _jload(POINTS_PATH) if os.path.exists(POINTS_PATH) else {"presets": {}}
        self.lm = mp.load_landmarks_dict()
        self.bldg = {b["id"]: b for b in _jload(BUILDINGS_PATH)}
        self.mf = _jload(MANIFEST_PATH)["models"]
        _, self.era_bounds = tl.load_era_config()
        self._dem = {}

    def dem_for(self, p):
        yr = tl.resolve_preset_shot_year(p)
        era = tl.resolve_preset_era(p, era_bounds=self.era_bounds) or p.get("era")
        key = (era, yr)
        if key not in self._dem:
            self._dem[key] = tl.load_dem(era=era, year=yr)
        return self._dem[key]

    def photo_size(self, p):
        return Image.open(os.path.join(BASE, "viewer", p["photoUrl"])).size


class MissingRefs(Exception):
    """정합점이 가리키는 특징점이 사전에서 지워졌다. 그 프리셋은 검사할 수 없다(다른 프리셋 검사는 이어 간다)."""

    def __init__(self, names):
        super().__init__("사전에 없는 점: " + ", ".join(names))
        self.names = names


def follow_ref(ctx, dem, yf):
    """높이가 땅이나 건물을 따라 움직이는 점의 지금 기준 높이."""
    if "bldgBase" in yf:
        b = ctx.bldg[yf["bldgBase"]]
        off = float((ctx.mf.get(yf["bldgBase"], {}).get("offset") or [0, 0, 0])[1])
        return tl.sample_dem(dem, b["center"][0], b["center"][1]) + off
    if "bldgGround" in yf:
        b = ctx.bldg[yf["bldgGround"]]
        return tl.sample_dem(dem, b["center"][0], b["center"][1])
    if "groundXZ" in yf:
        return tl.sample_dem(dem, yf["groundXZ"][0], yf["groundXZ"][1])
    raise KeyError(f"모르는 yFollow: {yf}")


def missing_refs(ctx, entry):
    """정합점이 가리키는 특징점·건물 가운데 지금 자료에 없는 것."""
    bad = []
    for it in entry["points"]:
        if "landmark" in it and it["landmark"] not in ctx.lm:
            bad.append(it["landmark"])
        yf = it.get("yFollow") or {}
        for k in ("bldgBase", "bldgGround"):
            if k in yf and yf[k] not in ctx.bldg:
                bad.append(yf[k])
    return bad


def resolve_points(ctx, entry, dem):
    """저장된 점을 지금 데이터(특징점·땅·건물 높이)로 3D 좌표로 바꾼다."""
    gone = missing_refs(ctx, entry)
    if gone:
        raise MissingRefs(gone)
    out = []
    for it in entry["points"]:
        if "line" in it:
            # 사진에서 끝점을 짚을 수 없는 선(월대 앞끝, 길 경계). 도면의 두 점을 이은 선과 사진 점 사이의 수직 거리만 본다.
            pa, pb = (tuple(float(v) for v in q) for q in it["line"])
            out.append({"name": it["name"], "pos": pa, "pos2": pb, "constraint": "line",
                        "uv": (float(it["uv"][0]), float(it["uv"][1])), "weight": float(it.get("weight", 1.0))})
            continue
        if "landmark" in it:
            pos = tuple(float(v) for v in ctx.lm[it["landmark"]]["pos"])
        elif "ground" in it:
            x, z = it["ground"]
            pos = (float(x), tl.sample_dem(dem, x, z) + float(it.get("dy", 0.0)), float(z))
        else:
            x, y, z = (float(v) for v in it["pos"])
            yf = it.get("yFollow")
            if yf:
                y = round(y + (follow_ref(ctx, dem, yf) - float(yf["y0"])), 3)
            pos = (x, y, z)
        c = {"name": it["name"], "pos": pos, "uv": (float(it["uv"][0]), float(it["uv"][1])), "weight": float(it.get("weight", 1.0))}
        if it.get("constraint"):
            c["constraint"] = it["constraint"]
        out.append(c)
    if entry.get("rollDeg"):
        # 사진기가 옆으로 기운 사진(프리셋의 rollDeg). 점을 사진 가운데로 그만큼 되돌려 놓아 나머지 계산은 기울지 않은 사진과 같게 한다.
        r, (w, h) = math.radians(entry["rollDeg"]), entry["photoSize"]
        for c in out:
            dx, dy = (c["uv"][0] - .5) * w, (c["uv"][1] - .5) * h
            c["uv"] = (.5 + (dx * math.cos(r) + dy * math.sin(r)) / w, .5 + (dy * math.cos(r) - dx * math.sin(r)) / h)
    return out


def _basis(az_deg, pitch_deg):
    az, el = math.radians(az_deg), math.radians(pitch_deg)
    f = (math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el))
    r = (math.cos(az), 0.0, math.sin(az))
    u = (r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0])
    return f, r, u


def project_xz_planar(xz, uv_obs, cam_pos, az_deg, pitch_deg, hfov_deg, cx_norm, cy_norm, aspect):
    """평면 위치(X,Z)만 아는 점: 관측한 세로 좌표에 맞는 높이를 풀고 가로 좌표 예측값을 돌려준다."""
    (fx, fy, fz), (rx, _ry, rz), (ux, uy, uz) = _basis(az_deg, pitch_deg)
    dx, dz = xz[0] - cam_pos[0], xz[1] - cam_pos[2]
    f_u = 1.0 / (2.0 * math.tan(math.radians(hfov_deg) * 0.5))
    f_v = f_u * aspect
    k_v = (cy_norm - uv_obs[1]) / f_v
    denom = uy - k_v * fy
    if abs(denom) < 1e-6:
        return None
    dy = (k_v * (dx * fx + dz * fz) - (dx * ux + dz * uz)) / denom
    d = dx * fx + dy * fy + dz * fz
    if d <= 0.4:
        return None
    return (cx_norm + f_u * ((dx * rx + dz * rz) / d), cam_pos[1] + dy, d)


def line_offset_px(c, cam_pos, az, pitch, hfov, cxn, cyn, aspect, w, h):
    """도면의 선을 화면에 놓고 사진 점까지의 수직 거리(픽셀)를 돌려준다. 선이 카메라 뒤로 가면 None."""
    a = mp.project_point(c["pos"], cam_pos, az, pitch, hfov, cxn, cyn, aspect)
    b = mp.project_point(c["pos2"], cam_pos, az, pitch, hfov, cxn, cyn, aspect)
    if a is None or b is None:
        return None
    ax, ay, bx, by = a[0] * w, a[1] * h, b[0] * w, b[1] * h
    d = math.hypot(bx - ax, by - ay)
    if d < 1e-6:
        return None
    return ((bx - ax) * (c["uv"][1] * h - ay) - (by - ay) * (c["uv"][0] * w - ax)) / d


def pose_of(p):
    cx, cy, cz = p["camPos"]
    tx, ty, tz = p["target"]
    dx, dy, dz = tx - cx, ty - cy, tz - cz
    dist = max(1e-6, math.hypot(dx, math.hypot(dy, dz)))
    az = (math.degrees(math.atan2(dx, -dz)) + 360.0) % 360.0
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, dy / dist))))
    pp = p.get("principalPoint") or [0.5, 0.5]
    return [float(cx), float(cy), float(cz), az, pitch, float(p["hfov"]), float(pp[0]), float(pp[1])]


def _sq_errors(params, corrs, w, h):
    Cx, Cy, Cz, az, pitch, hfov, cxn, cyn = params
    asp = w / h
    sq = []
    for c in corrs:
        if c.get("constraint") == "line":
            v = line_offset_px(c, (Cx, Cy, Cz), az, pitch, hfov, cxn, cyn, asp, w, h)
            sq.append(999.0 ** 2 if v is None else v ** 2)
        elif c.get("constraint") == "xz":
            pr = project_xz_planar((c["pos"][0], c["pos"][2]), c["uv"], (Cx, Cy, Cz), az, pitch, hfov, cxn, cyn, asp)
            sq.append(999.0 ** 2 if pr is None else ((pr[0] - c["uv"][0]) * w) ** 2)
        else:
            pr = mp.project_point(c["pos"], (Cx, Cy, Cz), az, pitch, hfov, cxn, cyn, asp)
            sq.append(999.0 ** 2 if pr is None else ((pr[0] - c["uv"][0]) * w) ** 2 + ((pr[1] - c["uv"][1]) * h) ** 2)
    return sq


def eval_pose_rms(p, corrs, w, h):
    sq = _sq_errors(pose_of(p), corrs, w, h)
    return round(math.sqrt(sum(sq) / len(sq)), 2)


def target_dist_before_ground(dem, cam, az_r, el_r, dist):
    """바라보는 점(target)까지의 거리를, 사진기의 주축이 땅에 닿기 전까지로 줄인다.
    정합점들의 가운데 자리까지의 거리에 놓으면 먼 산·먼 건물의 점 때문에 target 이 땅속에 놓이고
    시선 가림 검사가 그 땅을 가림으로 잡는다(2026-12-26 1908 정문·1934 경성제대·1930년대 항공사진)."""
    cx, cy, cz = cam
    d = 2.0
    while d <= dist:
        x = cx + math.sin(az_r) * math.cos(el_r) * d
        y = cy + math.sin(el_r) * d
        z = cz - math.cos(az_r) * math.cos(el_r) * d
        try:
            g = tl.sample_dem(dem, x, z)
        except Exception:
            break
        if g is not None and g >= y:
            return max(5.0, d * 0.95)
        d += 1.0
    return dist


def solve_pnp_seeded(corrs, w, h, dem, seed_cam, mode="shift", agl_floor=1.10, agl_target_band=None, cam_bounds=None):
    """seed_cam 근처에서 카메라 8변수를 LM으로 푼다(out/struct_fix_20261214/w4a_align/pnp_realign_lib.py 에서 옮김)."""
    # 선이 카메라 뒤로 가면 오차를 구할 수 없어 풀이가 멈춘다. 점만으로 먼저 자리를 잡고 그 답에서 선을 함께 푼다.
    if any(c.get("constraint") == "line" for c in corrs):
        only_pts = [c for c in corrs if c.get("constraint") != "line"]
        if len(only_pts) >= 5:
            first = solve_pnp_seeded(only_pts, w, h, dem, seed_cam, mode, agl_floor, agl_target_band, cam_bounds)
            (fx, fy, fz), (gx, gy_, gz) = first["camPos"], first["target"]
            dd = max(1e-6, math.dist(first["camPos"], first["target"]))
            seed_cam = [fx, fy, fz, (math.degrees(math.atan2(gx - fx, -(gz - fz))) + 360.0) % 360.0,
                        math.degrees(math.asin(max(-1.0, min(1.0, (gy_ - fy) / dd)))), first["hfov"], *first["principalPoint"]]
    aspect = w / h
    pts3 = np.array([c["pos"] for c in corrs if c.get("constraint", "xyz") == "xyz"], float)
    cx_subj, _, cz_subj = pts3.mean(axis=0)

    def residuals(params):
        Cx, Cy, Cz, az, pitch, hfov, cxn, cyn = params
        res = []
        for c in corrs:
            wt = c.get("weight", 1.0)
            if c.get("constraint") == "line":
                v = line_offset_px(c, (Cx, Cy, Cz), az, pitch, hfov, cxn, cyn, aspect, w, h)
                res.append(1200.0 * wt if v is None else v * wt)
            elif c.get("constraint") == "xz":
                pr = project_xz_planar((c["pos"][0], c["pos"][2]), c["uv"], (Cx, Cy, Cz), az, pitch, hfov, cxn, cyn, aspect)
                res.append(1200.0 * wt if pr is None else (pr[0] - c["uv"][0]) * w * wt)
            else:
                pr = mp.project_point(c["pos"], (Cx, Cy, Cz), az, pitch, hfov, cxn, cyn, aspect)
                if pr is None:
                    res.extend([1200.0 * wt, 1200.0 * wt])
                else:
                    res.extend([(pr[0] - c["uv"][0]) * w * wt, (pr[1] - c["uv"][1]) * h * wt])
        agl = Cy - tl.sample_dem(dem, Cx, Cz)
        if agl_floor is not None and agl < agl_floor:
            res.append((agl_floor - agl) * 180.0)
        elif agl_target_band is not None:
            lo_a, hi_a, wt_a = agl_target_band
            res.append((lo_a - agl) * wt_a if agl < lo_a else (agl - hi_a) * wt_a if agl > hi_a else 0.0)
        else:
            res.append(0.0)
        if mode == "shift":
            res.extend([pitch * 5.5, (cxn - 0.50) * 18.0, (cyn - 0.62) * 4.0])
        elif mode == "modern":
            res.extend([(cxn - 0.50) * 160.0, (cyn - 0.50) * 160.0, 0.0])
        else:
            res.extend([(cxn - 0.50) * 20.0, (cyn - 0.55) * 14.0, pitch * 0.8])
        return np.array(res, float)

    pl = (12.0 if any(c.get("constraint") == "line" for c in corrs) else 2.5) if mode == "shift" else 38.0
    # 주점 가로 값: 유리건판·필름 사진기는 가로 이동을 거의 쓰지 않는다. 0.18～0.82 로 풀어 두었던 범위가
    # 모델 오차를 주점으로 흡수해 1925 유리건판 7363 이 0.18 까지 밀렸다(2026-12-15 사용자 지적).
    c_lo, c_hi = (0.40, 0.60) if mode in ("modern", "shift") else (0.18, 0.82)
    lo = np.array([-520.0, 25.0, -450.0, -180.0, -pl, 16.0, c_lo, 0.40 if mode == "modern" else 0.22])
    hi = np.array([1080.0, 220.0, 450.0, 540.0, pl, 96.0, c_hi, 0.60 if mode == "modern" else 0.92])
    for k, i in (("x", 0), ("y", 1), ("z", 2)):
        if cam_bounds and cam_bounds.get(k):
            lo[i], hi[i] = max(lo[i], cam_bounds[k][0]), min(hi[i], cam_bounds[k][1])

    x = np.clip(np.array(seed_cam, float), lo, hi)
    lam = 1e-2
    steps = np.array([1e-3] * 6 + [1e-4, 1e-4])
    r = residuals(x)
    cost = float(r @ r)
    for _ in range(260):
        J = np.zeros((len(r), len(x)))
        for j in range(len(x)):
            xp = x.copy()
            xp[j] += steps[j]
            J[:, j] = (residuals(xp) - r) / steps[j]
        with np.errstate(all="ignore"):
            JTJ = J.T @ J
            A = JTJ + lam * np.diag(np.maximum(1.0, np.diag(JTJ)))
            g = J.T @ r
        try:
            dxv = -np.linalg.solve(A, g)
        except np.linalg.LinAlgError:
            break
        if not np.all(np.isfinite(dxv)):
            lam = min(1e7, lam * 10.0)
            continue
        xn = np.clip(x + dxv, lo, hi)
        rn = residuals(xn)
        cn = float(rn @ rn)
        if cn < cost:
            done = abs(cost - cn) < 1e-6
            x, r, cost = xn, rn, cn
            if done:
                break
            lam = max(1e-7, lam * 0.45)
        else:
            lam = min(1e7, lam * 5.0)

    Cx, Cy, Cz, az, pitch, hfov, cxn, cyn = x
    az = (float(az) + 360.0) % 360.0
    gy = tl.sample_dem(dem, Cx, Cz)
    f_u = 1.0 / (2.0 * math.tan(math.radians(hfov) * 0.5))
    vfov = math.degrees(2.0 * math.atan(0.5 / (f_u * aspect)))
    dist_subj = max(25.0, math.hypot(Cx - cx_subj, Cz - cz_subj))
    az_r, el_r = math.radians(az), math.radians(pitch)
    dist_subj = target_dist_before_ground(dem, (Cx, Cy, Cz), az_r, el_r, dist_subj)
    sq = _sq_errors([Cx, Cy, Cz, az, pitch, hfov, cxn, cyn], corrs, w, h)
    rms_px = math.sqrt(sum(sq) / len(sq))
    return {
        "camPos": [round(float(Cx), 2), round(float(Cy), 2), round(float(Cz), 2)],
        "target": [round(float(Cx + math.sin(az_r) * math.cos(el_r) * dist_subj), 2),
                   round(float(Cy + math.sin(el_r) * dist_subj), 2),
                   round(float(Cz - math.cos(az_r) * math.cos(el_r) * dist_subj), 2)],
        "fov": round(float(vfov), 2),
        "hfov": round(float(hfov), 2),
        "principalPoint": [round(float(cxn), 4), round(float(cyn), 4)],
        "aspect": round(float(aspect), 4),
        "groundY": round(float(gy), 2),
        "aglM": round(float(Cy - gy), 2),
        "rmsPx": round(float(rms_px), 2),
        "rmsPct": round(float(rms_px / math.hypot(w, h) * 100.0), 2),
    }


STYLE_TABLE = os.path.join(BASE, "기준문서/사진정합_기준.md")


def style_note(ctx, pid, hfov=None):
    """당시 렌즈를 추정해 둔 앵커표를 풀이·검사·판정 때마다 함께 보인다. 한도가 아니어서 통과 여부는 바꾸지 않는다."""
    p, e = ctx.by_id[pid], ctx.points["presets"].get(pid) or {}
    w, h = ctx.photo_size(p)
    mm = 82.0 * (1 if w >= h else w / h) / math.tan(math.radians((hfov or p["hfov"]) / 2))
    t = f"[촬영 방식] {pid}: 이번 초점 {mm:.0f}mm(긴 변 164mm 환산)"
    if not os.path.exists(STYLE_TABLE):
        return t + f" · 앵커표가 없다({os.path.basename(STYLE_TABLE)})"
    tail = pid.replace("preset_", "").replace("1925_nmk_gp", "건판")
    row = next((l for l in open(STYLE_TABLE, encoding="utf-8") if l.startswith("|") and f"`{tail}`" in l), None)
    if row:
        c = [v.strip() for v in row.strip().strip("|").split("|")]
        r = [float(v) for v in re.findall(r"\d+", c[3])[:2]]
        t += f" · 앵커표 {c[2]}, 흔들리는 폭 {c[3]}, 가까운 점까지 {c[4]}, 사진기 높이 {c[5]}"
        if len(r) == 2 and not r[0] <= mm <= r[1]:
            t += " → 폭을 벗어남. 점을 다시 읽거나 까닭을 적는다"
    elif e.get("frame") == "full":
        t += " · 앵커표에 이 사진 없음, 유리건판 첫 가정 175mm"
    else:
        t += " · 앵커표에 이 사진 없음, 엽서·책 후보 125·175·235mm"
    return t + " | 차례는 기준문서/사진정합_기준.md 0절, 촬영 방식 견주기는 scripts/photo_style_solve.py"


def solve_entry(ctx, pid, seed=None):
    p, e = ctx.by_id[pid], ctx.points["presets"][pid]
    dem = ctx.dem_for(p)
    w, h = ctx.photo_size(p)
    corrs = resolve_points(ctx, e, dem)
    s = e.get("solve", {})
    band = tuple(s["aglBand"]) if s.get("aglBand") else None
    sol = solve_pnp_seeded(corrs, w, h, dem, seed or pose_of(p), mode=s.get("mode", "shift"),
                           agl_floor=s.get("aglFloor"), agl_target_band=band, cam_bounds=s.get("camBounds"))
    lo_agl = max([v for v in (s.get("aglFloor"), band[0] if band else None) if v is not None], default=None)
    if lo_agl is not None and sol.get("aglM") is not None and sol["aglM"] <= lo_agl + 0.02:
        print(f"[높이 하한] {pid}: 땅 위 {sol['aglM']}m 가 하한 {lo_agl}m 에 걸렸다 — 이 사진의 하한을 풀고 다시 맞춘다"
              "(기준문서/사진정합_기준.md 4절 2번)", file=sys.stderr)
    if band and band[1] < 90.0 and sol.get("aglM") is not None and sol["aglM"] >= band[1] - 0.02:
        print(f"[높이 한도] {pid}: 땅 위 {sol['aglM']}m 가 위 한도 {band[1]}m 에 걸렸다 — 이 사진의 위 한도를 풀고 다시 맞춘다"
              "(기준문서/사진정합_기준.md 4절 2번)", file=sys.stderr)
    print(style_note(ctx, pid, sol["hfov"]), file=sys.stderr)
    return p, e, dem, corrs, (w, h), sol


def status_row(ctx, pid):
    p, e = ctx.by_id[pid], ctx.points["presets"][pid]
    dem = ctx.dem_for(p)
    w, h = ctx.photo_size(p)
    gone = missing_refs(ctx, e)
    if gone:
        return {"id": pid, "points": len(e["points"]), "rmsPx": None, "baselineRmsPx": e.get("baselineRmsPx"), "deltaPx": None,
                "aglM": None, "recordedAglM": (p.get("heightBasis") or {}).get("aglM"), "stale": True, "missingRefs": gone}
    rms = eval_pose_rms(p, resolve_points(ctx, e, dem), w, h)
    gy = tl.sample_dem(dem, p["camPos"][0], p["camPos"][2])
    base = e.get("baselineRmsPx")
    return {"id": pid, "points": len(e["points"]), "rmsPx": rms, "baselineRmsPx": base,
            "deltaPx": None if base is None else round(rms - base, 2),
            "aglM": round(p["camPos"][1] - gy, 2), "recordedAglM": (p.get("heightBasis") or {}).get("aglM"),
            "stale": base is not None and rms - base > STALE_RMS_PX}


def cmd_check(args):
    ctx = Context()
    ids = args.id or [p["id"] for p in ctx.presets]
    missing = [i for i in ids if i not in ctx.points["presets"]]
    rows = [status_row(ctx, i) for i in ids if i in ctx.points["presets"]]
    stale = [r for r in rows if r["stale"]]
    if args.json:
        print(json.dumps({"checked": len(rows), "stale": stale, "missingPoints": missing, "rows": rows if args.id else None}, ensure_ascii=False, indent=1))
    else:
        for r in (rows if args.id or args.all else stale):
            if r.get("missingRefs"):
                print(f"검사 못함 {r['id']:<44} 사전에 없는 점 {', '.join(r['missingRefs'])}")
                continue
            print(f"{'어긋남' if r['stale'] else '같음  '} {r['id']:<44} 점 {r['points']:>2}  RMS {r['rmsPx']:>7.2f}px (저장 때 {r['baselineRmsPx']})  땅 위 {r['aglM']:+.2f}m")
        print(f"점검 {len(rows)}종 · 어긋남 {len(stale)}종 · 정합점 없음 {len(missing)}종")
    sys.exit(1 if stale or missing else 0)


def cmd_solve(args):
    ctx = Context()
    changed = False
    for pid in args.id:
        p, e, dem, corrs, (w, h), sol = solve_entry(ctx, pid)
        before = {"camPos": p["camPos"], "hfov": p["hfov"], "rmsPx": eval_pose_rms(p, corrs, w, h)}
        move = round(math.dist(before["camPos"], sol["camPos"]), 2)
        print(json.dumps({"id": pid, "before": before, "after": sol, "camMoveM": move, "reproduces": e.get("reproduces"), "strategy": e.get("solve", {}).get("strategy")}, ensure_ascii=False))
        q = premise_row(ctx, pid, sol_pose(sol))
        print(premise_text(q))
        if not args.apply:
            continue
        if not q["pass"]:
            print(f"  적용하지 않음: {pid} 는 전제에 맞지 않는다. realign_presets.py premise --id {pid} --range 로 놓일 수 있는 거리를 먼저 찾고 solve.camBounds 에 적는다.")
            continue
        if not e.get("reproduces") and not args.force:
            print(f"  적용하지 않음: {pid} 는 재현 시험에서 같은 카메라가 나오지 않은 프리셋이다(원래 풀이: {e.get('solve', {}).get('strategy')}, 출처 {e.get('source')}). 결과를 보고 쓰려면 --force.")
            continue
        for k in ("camPos", "target", "fov", "hfov", "principalPoint"):
            p[k] = sol[k]
        az = pose_of(p)[3]
        p["direction"] = f"{WINDS[int((az + 11.25) // 22.5) % 16]} {az:.1f}° (수평화각 {p['hfov']:.1f}°)"
        hb = p.setdefault("heightBasis", {})
        hb["aglM"], hb["groundM"] = sol["aglM"], sol["groundY"]
        if "reprojRmsPx" in p:
            p["reprojRmsPx"], p["reprojRmsPct"] = sol["rmsPx"], sol["rmsPct"]
        e["baselineRmsPx"] = sol["rmsPx"]
        changed = True
        print(f"  적용함: {pid} (heightBasis 의 글은 고치지 않았다 — 높이 종류가 바뀌면 글을 따로 고친다)")
    if changed:
        with open(PRESETS_PATH, "w", encoding="utf-8") as f:
            json.dump(ctx.presets, f, ensure_ascii=False, indent=2)
            f.write("\n")
        save_points(ctx.points)


def save_points(points):
    os.makedirs(os.path.dirname(POINTS_PATH), exist_ok=True)
    with open(POINTS_PATH, "w", encoding="utf-8") as f:
        json.dump(points, f, ensure_ascii=False, indent=1)
        f.write("\n")


def cmd_selftest(args):
    """지금 카메라를 출발점으로 다시 풀어 같은 카메라가 나오는지 본다. --write 면 결과를 정합점 파일에 적는다."""
    ctx = Context()
    ok = 0
    for pid, e in ctx.points["presets"].items():
        if missing_refs(ctx, e):
            print(f"검사 못함 {pid:<44} 사전에 없는 점 {', '.join(missing_refs(ctx, e))}")
            continue
        p, e, dem, corrs, (w, h), sol = solve_entry(ctx, pid)
        base = eval_pose_rms(p, corrs, w, h)
        move = round(math.dist(p["camPos"], sol["camPos"]), 2)
        rep = move <= REPRO_POS_M and abs(sol["hfov"] - float(p["hfov"])) <= 0.5
        ok += rep
        if args.write:
            e["baselineRmsPx"], e["reproduces"], e["selftestMoveM"] = base, bool(rep), move
        if not rep or args.all:
            print(f"{'재현됨' if rep else '안 됨 '} {pid:<44} 이동 {move:>7.2f}m  RMS {base:>7.2f} → {sol['rmsPx']:>7.2f}px  풀이 {e.get('solve', {}).get('strategy')}")
    print(f"재현됨 {ok} / {len(ctx.points['presets'])}")
    if args.write:
        save_points(ctx.points)


# ── 정합 검사(2026-12-15 사용자 지적: 1925 유리건판 6종이 사진과 하나도 맞지 않는데 「같다」로 통과) ──
# 판정은 네 가지만 본다. 기준값은 이 파일에만 둔다.
GATE = {
    "rmsPctW": 0.80,        # 풀이 오차(RMS)가 사진 가로의 0.8% 이하 (3000px 사진이면 24px)
    "looMedPctW": 1.20,     # 한 점씩 빼고 다시 풀었을 때 뺀 점의 어긋남 가운데 값이 가로의 1.2% 이하
    "looMaxPctW": 3.00,     # 그 최댓값이 가로의 3% 이하
    "reseedMoveM": 2.0,     # 카메라를 사방 6m 옮겨 놓고 다시 풀어도 2m 안으로 돌아온다
    "cxRange": (0.42, 0.58),  # 주점 가로 값
    "cyRange": (0.25, 0.85),  # 주점 세로 값(앞판 올림 렌즈)
    "hfovRange": (20.0, 80.0),
    "handHeightM": (0.9, 2.3),  # 발판 위 사진기 높이(손에 들거나 삼각대)
    "minPoints": 6,
}


def _pct(px, w):
    return round(px / w * 100.0, 2)


def gate_row(ctx, pid, reseed=True):
    p, e = ctx.by_id[pid], ctx.points["presets"][pid]
    dem = ctx.dem_for(p)
    w, h = ctx.photo_size(p)
    gone = missing_refs(ctx, e)
    if gone:
        return {"id": pid, "points": len(e["points"]), "rmsPx": None, "missingRefs": gone, "pass": False,
                "fails": ["정합점이 가리키는 특징점이 사전에 없음: " + ", ".join(gone)], "warns": []}
    corrs = resolve_points(ctx, e, dem)
    s = e.get("solve", {})
    band = tuple(s["aglBand"]) if s.get("aglBand") else None
    kw = dict(mode=s.get("mode", "shift"), agl_floor=s.get("aglFloor"), agl_target_band=band, cam_bounds=s.get("camBounds"))
    pose = pose_of(p)
    fails = []
    rms = eval_pose_rms(p, corrs, w, h)
    if len(corrs) < GATE["minPoints"]:
        fails.append(f"점 {len(corrs)}개(최소 {GATE['minPoints']})")
    if _pct(rms, w) > GATE["rmsPctW"]:
        fails.append(f"풀이 오차 {rms:.0f}px({_pct(rms, w)}%)")
    # 한 점씩 빼고 다시 풀기
    loo = []
    if len(corrs) >= 5:
        for i in range(len(corrs)):
            sub = corrs[:i] + corrs[i + 1:]
            sol = solve_pnp_seeded(sub, w, h, dem, pose, **kw)
            prm = [*sol["camPos"], 0, 0, sol["hfov"], *sol["principalPoint"]]
            tx, ty, tz = sol["target"]
            cx_, cy_, cz_ = sol["camPos"]
            d = max(1e-6, math.dist(sol["camPos"], sol["target"]))
            prm[3] = (math.degrees(math.atan2(tx - cx_, -(tz - cz_))) + 360) % 360
            prm[4] = math.degrees(math.asin(max(-1, min(1, (ty - cy_) / d))))
            loo.append(math.sqrt(_sq_errors(prm, [corrs[i]], w, h)[0]))
    loo_med = float(np.median(loo)) if loo else None
    loo_max = float(max(loo)) if loo else None
    if loo and _pct(loo_med, w) > GATE["looMedPctW"]:
        fails.append(f"뺀 점 어긋남 가운데 값 {loo_med:.0f}px({_pct(loo_med, w)}%)")
    if loo and _pct(loo_max, w) > GATE["looMaxPctW"]:
        worst = corrs[int(np.argmax(loo))]["name"]
        fails.append(f"뺀 점 어긋남 최대 {loo_max:.0f}px({_pct(loo_max, w)}%, {worst})")
    # 사방에서 다시 풀기
    moves = []
    if reseed:
        for dx, dz in ((6, 0), (-6, 0), (0, 6), (0, -6)):
            sd = list(pose)
            sd[0] += dx
            sd[2] += dz
            sol = solve_pnp_seeded(corrs, w, h, dem, sd, **kw)
            moves.append(math.dist(sol["camPos"], p["camPos"]))
        if max(moves) > GATE["reseedMoveM"]:
            fails.append(f"다시 풀면 카메라가 {max(moves):.1f}m 옮겨 감")
    cxn, cyn = pose[6], pose[7]
    warns = []
    # 원판 전체가 찍힌 사진(frame: full — 유리건판 원판처럼 판 가장자리가 보이는 것)만 주점을 가운데로 묶는다.
    # 책·엽서에 실린 사진은 잘려 실렸을 수 있어 주점이 밀린 것은 알림으로만 적는다.
    full = e.get("frame") == "full"
    if not (GATE["cxRange"][0] <= cxn <= GATE["cxRange"][1]):
        (fails if full else warns).append(f"주점 가로 {cxn:.3f}")
    if not (GATE["cyRange"][0] <= cyn <= GATE["cyRange"][1]):
        (fails if full else warns).append(f"주점 세로 {cyn:.3f}")
    if not (GATE["hfovRange"][0] <= pose[5] <= GATE["hfovRange"][1]):
        (fails if full else warns).append(f"가로화각 {pose[5]:.1f}°")
    hb = p.get("heightBasis") or {}
    agl = round(p["camPos"][1] - tl.sample_dem(dem, p["camPos"][0], p["camPos"][2]), 2)
    plat = hb.get("platformM")
    hand = agl - (float(plat) if plat is not None else 0.0)
    kind = hb.get("kind") or ""
    if kind == "장비" and agl > 30:
        pass  # 항공기·높은 장비: 손 높이 검사를 하지 않는다
    elif not (GATE["handHeightM"][0] <= hand <= GATE["handHeightM"][1]):
        msg = (f"땅 위 {agl:+.2f}m, 발판 높이(heightBasis.platformM) 없음" if plat is None
               else f"발판 {float(plat):+.2f}m 위 사진기 {hand:+.2f}m")
        # 유리건판 원판은 삼각대 사진이어서 발판으로 설명되지 않으면 불통과. 나머지는 「설명되지 않음」 전제 표기 대상(알림).
        (fails if full else warns).append(msg + f" ({kind or '종류 없음'})")
    return {"id": pid, "points": len(corrs), "rmsPx": rms, "rmsPctW": _pct(rms, w),
            "looMedPx": None if loo_med is None else round(loo_med, 1), "looMaxPx": None if loo_max is None else round(loo_max, 1),
            "reseedMaxMoveM": round(max(moves), 2) if moves else None, "principalPoint": [round(cxn, 3), round(cyn, 3)],
            "hfov": round(pose[5], 1), "aglM": agl, "platformM": plat, "frame": e.get("frame"), "pass": not fails, "fails": fails, "warns": warns}


# ── 촬영점의 전제(2026-12-29) ──
# 건물의 점만으로 풀면 가까운 자리와 먼 자리가 거의 같은 오차로 나온다. 점으로 풀기 전에, 그때의 땅·사진기·사람 키로 그 자리에서 찍을 수 있는지를 먼저 본다.
#   땅: 사진에서 짚은 점은 사진에 보이는 점이다. 사진기에서 그 점으로 가는 시선을 그 시기의 땅이 가리면 그 자리에서 찍은 사진이 아니다.
#   사진기: 1945년까지의 초점 거리(긴 변 164mm 환산)는 앵커표에서 읽은 가장 짧은 후보와 가장 긴 값 사이다. 책·신문은 가장자리가 잘려 길게 나올 수 있어 알림으로만 적는다.
#   사람: 정합점 파일의 people 에 적은, 땅을 딛고 서 있는 사람의 발과 머리로 키를 계산한다(모자를 쓴 채).
PREMISE = {
    "sightM": 0.30,              # 땅이 시선보다 이만큼 넘게 높으면 가림(땅 격자의 오차)
    "sightSkipM": 5.0,           # 점 바로 앞 이 거리 안의 땅은 보지 않는다
    "lensMm": (125.0, 331.0),    # 기준문서/사진정합_기준.md 10절
    "personM": (1.45, 1.90),
}


def sight_block(dem, cam, pos):
    """cam 에서 pos 로 가는 시선보다 땅이 가장 많이 높은 만큼(m)과 그 자리. 가리지 않으면 음수."""
    d = math.hypot(pos[0] - cam[0], pos[2] - cam[2])
    worst = (-99.0, None)
    n = max(20, int(d * 2))
    for i in range(1, n):
        t = i / n
        if t * d < 1.0 or (1 - t) * d < PREMISE["sightSkipM"]:
            continue
        x, y, z = (cam[k] + (pos[k] - cam[k]) * t for k in range(3))
        g = tl.sample_dem(dem, x, z)
        if g is not None and g - y > worst[0]:
            worst = (g - y, (round(x, 1), round(z, 1)))
    return worst


def person_height(dem, pose, uv_foot, uv_head, w, h):
    """발이 땅에 닿은 자리까지의 거리와 키(m). 발의 시선이 땅에 닿지 않으면 None."""
    f, r, u = _basis(pose[3], pose[4])
    fu = 1.0 / (2.0 * math.tan(math.radians(pose[5]) * 0.5))
    fv = fu * w / h

    def ray(uv):
        a, b = (uv[0] - pose[6]) / fu, (pose[7] - uv[1]) / fv
        return [f[k] + a * r[k] + b * u[k] for k in range(3)]
    lo, hi = ray(uv_foot), ray(uv_head)
    t = 1.0
    while t < 150.0:
        x, y, z = (pose[k] + lo[k] * t for k in range(3))
        g = tl.sample_dem(dem, x, z)
        if g is not None and y <= g:
            k = t * math.hypot(lo[0], lo[2]) / max(1e-6, math.hypot(hi[0], hi[2]))
            return round(math.hypot(x - pose[0], z - pose[2]), 1), round(pose[1] + hi[1] * k - y, 2)
        t += 0.02
    return None


def premise_row(ctx, pid, pose=None):
    """전제에 맞는지. fails 가 비어 있지 않으면 그 자리에서 찍은 사진으로 볼 수 없다."""
    p, e = ctx.by_id[pid], ctx.points["presets"].get(pid) or {}
    dem, (w, h) = ctx.dem_for(p), ctx.photo_size(p)
    pose = pose or pose_of(p)
    fails, warns, info = [], [], []
    if e.get("points") and not missing_refs(ctx, e):
        worst = (-99.0, None, None)
        for c in resolve_points(ctx, e, dem):
            if c.get("constraint"):
                continue  # 선과, 높이를 모르는 점은 시선을 정할 수 없다
            b, at = sight_block(dem, pose, c["pos"])
            if b > worst[0]:
                worst = (b, at, c["name"])
        if worst[2]:
            info.append(f"시선보다 땅이 {worst[0]:+.2f}m({worst[2]})")
            if worst[0] > PREMISE["sightM"]:
                fails.append(f"사진에 보이는 점이 땅에 {worst[0]:.2f}m 가림({worst[2]}, 가리는 곳 {worst[1]})")
        touch = [c["name"] for c in resolve_points(ctx, e, dem) if not c.get("constraint") and (g := tl.sample_dem(dem, c["pos"][0], c["pos"][2])) is not None and c["pos"][1] - g < 1.5]
        if not touch and not e.get("people"):
            warns.append("땅에 닿은 점도 사람도 없어 땅과 높이를 가르지 못함")
    for q in e.get("people") or []:
        r = person_height(dem, pose, q["foot"], q["head"], w, h)
        if r is None:
            fails.append(f"{q['name']}: 발이 땅에 닿지 않음")
            continue
        info.append(f"{q['name']} {r[0]}m 앞, 키 {r[1]}m")
        if not PREMISE["personM"][0] <= r[1] <= PREMISE["personM"][1]:
            fails.append(f"{q['name']}의 키가 {r[1]}m로 나옴")
    yr = tl.resolve_preset_shot_year(p)
    if yr and yr <= 1945:
        mm = 82.0 * (1 if w >= h else w / h) / math.tan(math.radians(pose[5] / 2))
        info.append(f"초점 {mm:.0f}mm")
        if not PREMISE["lensMm"][0] <= mm <= PREMISE["lensMm"][1]:
            warns.append(f"초점 {mm:.0f}mm가 그때 렌즈의 범위 {PREMISE['lensMm'][0]:.0f}～{PREMISE['lensMm'][1]:.0f}mm 밖")
    return {"id": pid, "pass": not fails, "fails": fails, "warns": warns, "info": info}


def premise_text(r):
    return f"[전제] {r['id']}: {'맞음' if r['pass'] else '맞지 않음 ← ' + ' · '.join(r['fails'])} | " + " · ".join(r["info"]) + ("" if not r["warns"] else " [알림: " + " · ".join(r["warns"]) + "]")


def sol_pose(sol):
    return pose_of({"camPos": sol["camPos"], "target": sol["target"], "hfov": sol["hfov"], "principalPoint": sol["principalPoint"]})


def cmd_premise(args):
    """지금 카메라가 전제에 맞는지 보고, --range 면 거리마다 풀어 전제와 풀이 오차가 함께 맞는 거리를 출력한다."""
    ctx = Context()
    ids = args.id or [p["id"] for p in ctx.presets if p["id"] in ctx.points["presets"]]
    bad = 0
    for pid in ids:
        r = premise_row(ctx, pid)
        bad += not r["pass"]
        if args.id or not r["pass"]:
            print(premise_text(r))
        if not args.range:
            continue
        p, e = ctx.by_id[pid], ctx.points["presets"][pid]
        dem, (w, h) = ctx.dem_for(p), ctx.photo_size(p)
        corrs, pose, s = resolve_points(ctx, e, dem), pose_of(p), e.get("solve", {})
        pts = [c["pos"] for c in corrs]
        mx, mz = (sum(q[k] for q in pts) / len(pts) for k in (0, 2))
        d0 = math.hypot(pose[0] - mx, pose[2] - mz)
        ok = []
        for hh in args.height or [0.9, 1.2, 1.5]:
            for k in (0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.45):
                x, z = mx + (pose[0] - mx) * k, mz + (pose[2] - mz) * k
                y = tl.sample_dem(dem, x, z) + hh
                near = max(1.0, d0 * 0.03)
                sd = [x, y, z] + pose[3:]
                sol = solve_pnp_seeded(corrs, w, h, dem, sd, mode=s.get("mode", "shift"), agl_floor=None, agl_target_band=None,
                                       cam_bounds={"x": [x - near, x + near], "y": [y - 0.05, y + 0.05], "z": [z - near, z + near]})
                q = premise_row(ctx, pid, sol_pose(sol))
                pct = _pct(sol["rmsPx"], w)
                good = q["pass"] and not q["warns"] and pct <= GATE["rmsPctW"]
                if good:
                    ok.append((d0 * k, hh))
                print(f"  {'○' if good else '×'} 거리 {d0 * k:6.1f}m 땅 위 {hh}m 오차 {pct:.2f}% | " + " · ".join(q["fails"] + q["warns"] or q["info"]))
        print("  놓일 수 있는 거리: " + (f"{min(a for a, _ in ok):.0f}～{max(a for a, _ in ok):.0f}m, 땅 위 {min(b for _, b in ok)}～{max(b for _, b in ok)}m" if ok else "없음 — 점, 땅, 높은 발판을 다시 본다"))
    print(f"전제 {len(ids)}종 · 맞지 않음 {bad}종")
    sys.exit(1 if bad else 0)


def cmd_gate(args):
    ctx = Context()
    ids = args.id or [p["id"] for p in ctx.presets]
    rows, missing = [], []
    for i in ids:
        if i not in ctx.points["presets"]:
            missing.append(i)
            continue
        rows.append(gate_row(ctx, i, reseed=not args.fast))
    bad = [r for r in rows if not r["pass"]]
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"gate": GATE, "rows": rows, "missingPoints": missing}, f, ensure_ascii=False, indent=1)
    for r in rows:
        if r["pass"] and not args.all:
            continue
        if r.get("missingRefs"):
            print(f"검사 못함 {r['id']:<40} ← {r['fails'][0]}")
            continue
        if args.id:
            print(premise_text(premise_row(ctx, r["id"])))
        print(f"{'통과  ' if r['pass'] else '불통과'} {r['id']:<40} RMS {r['rmsPx']:>6.1f}px  뺀점 {r['looMedPx']}/{r['looMaxPx']}px  "
              f"주점 {r['principalPoint']}  화각 {r['hfov']}°  땅위 {r['aglM']:+.2f}m" + ("" if r["pass"] else "  ← " + " · ".join(r["fails"])) + ("" if not r["warns"] else "  [알림: " + " · ".join(r["warns"]) + "]"))
    print(f"검사 {len(rows)}종 · 통과 {len(rows) - len(bad)}종 · 불통과 {len(bad)}종 · 정합점 없음 {len(missing)}종")
    sys.exit(1 if bad or missing else 0)


# ── 정합 기록(2026-12-18) ──
# 무엇을 막는가: 정합점·특징점·땅·카메라를 고친 뒤 정합 검사를 돌리지 않은 채 커밋하는 것,
#   통과하던 사진이 불통과가 된 것. 2026-12-16～17에 특징점 11개가 지워져 gate 가 오류로 멈췄다.
# 못 막는가: 정합점 자체를 잘못 짚은 것(겹친 그림을 열어야 나온다), 겹친 그림을 열지 않고 seen 을 적는 것.
# 상태는 겹친 그림을 열어 본 결과로만 적는다. 검사(gate)의 불통과는 카메라 답이 흔들린다는 뜻이고, 사진과 안 맞는다는 뜻이 아니다.
STATES = ("맞음", "어긋남", "그림 확인 전", "정합점 없음")


def load_record():
    return _jload(GATE_RECORD_PATH) if os.path.exists(GATE_RECORD_PATH) else {"schemaVersion": 1, "rows": {}}


def save_record(rec):
    with open(GATE_RECORD_PATH, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def input_key(ctx, pid):
    """gate 결과를 바꾸는 입력 전부의 해시. 이 값이 기록과 다르면 다시 검사해야 한다."""
    p, e = ctx.by_id[pid], ctx.points["presets"].get(pid)
    if e is None:
        return None
    gone = missing_refs(ctx, e)
    dem = ctx.dem_for(p)
    hb = p.get("heightBasis") or {}
    if gone:
        pts = {"missing": gone}
    else:
        pts = [[c["name"], [round(v, 2) for v in c["pos"]], [round(v, 2) for v in c.get("pos2", ())], c["uv"], c["weight"], c.get("constraint")]
               for c in resolve_points(ctx, e, dem)]
    body = {"pts": pts, "pose": [p["camPos"], p["target"], p["hfov"], p.get("principalPoint")], "size": ctx.photo_size(p),
            "ground": round(tl.sample_dem(dem, p["camPos"][0], p["camPos"][2]), 2), "solve": e.get("solve"), "frame": e.get("frame"),
            "platformM": hb.get("platformM"), "kind": hb.get("kind"), "gate": GATE}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def head_rows():
    """커밋된 기록. 기록 파일을 지우고 새로 만들어도 통과하던 사진이 남게 한다."""
    import subprocess
    r = subprocess.run(["git", "-C", BASE, "show", "HEAD:scripts/photo_points/gate_record.json"], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)["rows"] if r.returncode == 0 else {}
    except (ValueError, KeyError):
        return {}


def anchor_buildings_in_view(ctx, pid):
    """특징점 사전에 점이 있는 건물 가운데 이 사진의 화면 안에 들어오는 것. 나무·다른 건물에 가린 것은 가르지 못한다."""
    p = ctx.by_id[pid]
    w, h = ctx.photo_size(p)
    era, yr = tl.resolve_preset_era(p), tl.resolve_preset_shot_year(p)
    found = {}
    with open(os.path.join(BASE, "viewer/data/landmarks_3d.json"), encoding="utf-8") as f:
        groups = json.load(f)["groups"]
    for g in groups:
        for name, it in g["points"].items():
            bid = it.get("buildingId") or g.get("buildingId")
            b = ctx.bldg.get(bid)
            if not b or (era is not None and era not in (it.get("eras") or b.get("eras") or [])):
                continue
            if it.get("yearTo") and yr and yr > it["yearTo"]:
                continue
            q = mp.project_point(tuple(it["pos"]), tuple(p["camPos"]), *pose_of(p)[3:8], w / h)
            if q is not None and 0.0 <= q[0] <= 1.0 and 0.0 <= q[1] <= 1.0:
                found[bid] = b.get("name", bid)
    return found


def off_buildings(row):
    return [k for k, v in (((row or {}).get("seen") or {}).get("buildings") or {}).items() if v == "어긋남"]


def state_of(row, key):
    """기록 한 줄을 보고에 쓰는 낱말로 바꾼다. 그림을 열어 적은 기록이 없거나 그 뒤 입력이 바뀌었으면 「그림 확인 전」이다."""
    seen = (row or {}).get("seen") or {}
    if seen and seen.get("key") == (key or "no-points"):
        return seen.get("result", "맞음")
    return "그림 확인 전" if key is not None and not (row or {}).get("missingRefs") else "정합점 없음"


def check_record(ctx=None):
    """커밋 전 검사(scripts/git_hooks/pre-commit)가 부른다. 걸리는 것은 셋(기록 없음·옛 기록·통과하던 것이 불통과)이고, 맞지 않는 사진은 수와 이름만 적는다."""
    ctx = ctx or Context()
    rows, head = load_record()["rows"], head_rows()
    issues, states = [], {s: [] for s in STATES}
    for p in ctx.presets:
        pid = p["id"]
        key, row = input_key(ctx, pid), rows.get(pid)
        if row is None:
            issues.append({"id": pid, "reason": "record_missing"})
        elif row.get("key") != key:
            issues.append({"id": pid, "reason": "record_stale"})
        elif (head.get(pid) or {}).get("key") != key and not (row.get("seen") or {}).get("premiseReason") and not (pr := premise_row(ctx, pid))["pass"]:
            issues.append({"id": pid, "reason": "premise_fail", "detail": pr["fails"]})
        elif not row.get("pass") and not row.get("closed") and (row.get("regressed") or (head.get(pid) or {}).get("pass")):
            issues.append({"id": pid, "reason": "pass_to_fail", "detail": row.get("fails")})
        states[state_of(row, key)].append(pid)
    return {"ok": not issues, "checked": len(ctx.presets), "counts": {k: len(v) for k, v in states.items()},
            "mismatched": states["어긋남"], "notOpened": states["그림 확인 전"], "noPoints": states["정합점 없음"], "issues": issues,
            "fix": "python3 scripts/realign_presets.py record" if issues else None}


def cmd_record(args):
    ctx, rec = Context(), load_record()
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    ids = args.id or [p["id"] for p in ctx.presets]
    done = []
    for pid in ids:
        key, old = input_key(ctx, pid), rec["rows"].get(pid) or {}
        if old and old.get("key") == key and not args.force:
            continue
        if key is None:
            r = {"pass": False, "fails": ["정합점 없음"], "warns": []}
        else:
            r = gate_row(ctx, pid)
        new = {"key": key, "checkedAt": now, "pass": r["pass"], "rmsPx": r.get("rmsPx"), "rmsPctW": r.get("rmsPctW"),
               "fails": r["fails"], "warns": r["warns"]}
        if r.get("missingRefs"):
            new["missingRefs"] = r["missingRefs"]
        # 통과하던 것이 불통과가 됐거나, 검사되던 것이 특징점이 지워져 검사할 수 없게 되면 고칠 때까지 걸어 둔다.
        if not r["pass"] and (old.get("pass") or old.get("regressed") or (old.get("key") and r.get("missingRefs") and not old.get("missingRefs"))):
            new["regressed"] = True
        if old.get("closed") and not r["pass"]:
            new["closed"] = old["closed"]
            new.pop("regressed", None)
        if old.get("seen") and old["seen"].get("key") == (key or "no-points"):
            new["seen"] = old["seen"]
        rec["rows"][pid] = new
        done.append(pid)
        if len(ids) < 10 or old:
            print(style_note(ctx, pid), file=sys.stderr)
    for gone in set(rec["rows"]) - {p["id"] for p in ctx.presets}:
        del rec["rows"][gone]
    save_record(rec)
    print(f"다시 검사 {len(done)}종 · 그대로 {len(ids) - len(done)}종")
    _print_table(ctx, rec, done if args.id or len(done) < len(ids) else None)
    sys.exit(1 if any(rec["rows"][i].get("regressed") for i in ids) else 0)


def cmd_seen(args):
    ctx, rec = Context(), load_record()
    key, row = input_key(ctx, args.id), rec["rows"].get(args.id)
    if not row or row.get("key") != key:
        sys.exit("적지 않음: 기록이 옛것이다. record 를 먼저 돌린다.")
    q = premise_row(ctx, args.id)
    if args.result == "맞음" and not q["pass"] and not args.premise:
        sys.exit("적지 않음: 외곽선이 겹쳐도 그 자리에서 찍을 수 없는 카메라다. " + " · ".join(q["fails"]) + ". 촬영점을 다시 정하거나, 까닭(높은 발판 등)을 자료로 확인했으면 --premise 에 적는다.")
    if os.path.getmtime(args.image) < os.path.getmtime(PRESETS_PATH):
        sys.exit("적지 않음: 겹친 그림이 photo_presets.json 보다 오래됐다. match_photo.py qa --outline 으로 다시 만든다.")
    with open(args.image, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    need = anchor_buildings_in_view(ctx, args.id)
    got = {}
    for t in args.building or []:
        b, _, v = t.partition("=")
        if v not in ("맞음", "어긋남", "안 보임") or b not in ctx.bldg:
            sys.exit(f"적지 않음: --building 은 건물id=맞음|어긋남|안 보임 으로 적는다: {t}")
        got[b] = v
    miss = [b for b in need if b not in got]
    if miss:
        sys.exit("적지 않음: 화면 안에 드는 건물마다 본 것을 적는다. 빠진 건물: " + ", ".join(f"{b}({need[b]})" for b in miss))
    row["seen"] = {"buildings": got, "result": args.result, "key": key or "no-points", "image": os.path.relpath(os.path.abspath(args.image), BASE), "sha256": digest, "note": args.note}
    row["seen"]["premise"] = premise_text(q).split(": ", 1)[1]
    if args.premise:
        row["seen"]["premiseReason"] = args.premise
    save_record(rec)
    bad = off_buildings(row)
    print(f"{args.result} {args.id}" + (" · 어긋난 건물: " + ", ".join(ctx.bldg[b].get("name", b) for b in bad) if bad else ""))
    print(style_note(ctx, args.id), file=sys.stderr)


def cmd_close(args):
    ctx, rec = Context(), load_record()
    key, row = input_key(ctx, args.id), rec["rows"].get(args.id)
    if not row or row.get("key") != key:
        sys.exit("적지 않음: 기록이 옛것이다. record 를 먼저 돌린다.")
    if row["pass"]:
        sys.exit("적지 않음: 검사를 통과한 사진이다.")
    row["closed"] = args.tried
    row.pop("regressed", None)
    save_record(rec)
    print(f"검사 불통과로 닫음 {args.id} — 완료 보고 첫 줄에 적는다")


def _print_table(ctx, rec, ids=None):
    n = {s: 0 for s in STATES}
    print("| 사진 | 겹친 그림 | 본 것 | 카메라 검사 | 검사에서 걸린 것 |\n|---|---|---|---|---|")
    for p in ctx.presets:
        row = rec["rows"].get(p["id"])
        st = state_of(row, input_key(ctx, p["id"]))
        n[st] += 1
        if ids is not None and p["id"] not in ids:
            continue
        row = row or {}
        bad = off_buildings(row) if st in ("맞음", "어긋남") else []
        if bad:
            st += " · 어긋난 건물 " + ", ".join(bad)
        elif st in ("맞음", "어긋남") and "buildings" not in (row.get("seen") or {}):
            st += " · 건물별 확인 없음"
        print(f"| {p['id']} | {st} | {(row.get('seen') or {}).get('note', '-') if (row.get('seen') and not st.startswith(('그림', '정합점'))) else '-'} | {'통과' if row.get('pass') else '불통과'} | {' · '.join(row.get('fails') or []) or '-'} |")
    print(f"\n전체 {len(ctx.presets)}종 · " + " · ".join(f"{k} {v}" for k, v in n.items()))
    ok = [r for r in rec["rows"].values() if (r.get("seen") or {}).get("result") == "맞음"]
    by = {}
    for r in ok:
        for b in off_buildings(r):
            by[b] = by.get(b, 0) + 1
    print(f"「맞음」 가운데 어긋난 건물이 있는 사진 {sum(bool(off_buildings(r)) for r in ok)}장" + (" (" + ", ".join(f"{b} {k}장" for b, k in by.items()) + ")" if by else "")
          + f" · 건물별로 보지 않은 사진 {sum('buildings' not in r['seen'] for r in ok)}장")


def cmd_table(args):
    _print_table(Context(), load_record(), args.id)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--id", action="append")
    c.add_argument("--all", action="store_true")
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=cmd_check)
    s = sub.add_parser("solve")
    s.add_argument("--id", action="append", required=True)
    s.add_argument("--apply", action="store_true")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_solve)
    t = sub.add_parser("selftest")
    t.add_argument("--write", action="store_true")
    t.add_argument("--all", action="store_true")
    t.set_defaults(func=cmd_selftest)
    g = sub.add_parser("gate", help="정합 검사: 풀이 오차·뺀 점 어긋남·다시 풀기·주점·화각·촬영 높이")
    g.add_argument("--id", action="append")
    g.add_argument("--all", action="store_true", help="통과한 것도 출력")
    g.add_argument("--fast", action="store_true", help="사방 다시 풀기를 건너뜀")
    g.add_argument("--json", default=None, help="결과를 이 파일에 적음")
    g.set_defaults(func=cmd_gate)
    r = sub.add_parser("record", help="입력이 바뀐 프리셋만 다시 검사해 정합 기록에 적음")
    r.add_argument("--id", action="append")
    r.add_argument("--force", action="store_true", help="입력이 같아도 다시 검사")
    r.set_defaults(func=cmd_record)
    v = sub.add_parser("seen", help="겹친 그림을 연 쪽이 확인을 적음")
    v.add_argument("--id", required=True)
    v.add_argument("--image", required=True)
    v.add_argument("--note", required=True)
    v.add_argument("--building", action="append", help="건물id=맞음|어긋남|안 보임. 화면 안에 드는 특징점 건물마다 1개씩")
    v.add_argument("--result", choices=["맞음", "어긋남"], required=True, help="겹친 그림에서 건물 외곽선이 사진의 건물과 겹치는가")
    v.add_argument("--premise", help="전제에 맞지 않는데 맞음으로 적는 까닭(자료로 확인한 발판·장비 등)")
    v.set_defaults(func=cmd_seen)
    m = sub.add_parser("premise", help="촬영점의 전제: 땅에 가리는지·사람 키·그때 렌즈. 점으로 풀기 전에 먼저 돌린다")
    m.add_argument("--id", action="append")
    m.add_argument("--range", action="store_true", help="거리마다 풀어 놓일 수 있는 거리를 출력")
    m.add_argument("--height", action="append", type=float, help="땅 위 사진기 높이(m). 적지 않으면 0.9·1.2·1.5")
    m.set_defaults(func=cmd_premise)
    z = sub.add_parser("close", help="통과하던 사진이 끝내 맞지 않을 때 해 본 방법을 적고 닫음")
    z.add_argument("--id", required=True)
    z.add_argument("--tried", required=True)
    z.set_defaults(func=cmd_close)
    b = sub.add_parser("table", help="보고에 붙이는 표")
    b.add_argument("--id", action="append")
    b.set_defaults(func=cmd_table)
    args = ap.parse_args()
    try:
        args.func(args)
    except MissingRefs as ex:
        sys.exit(f"검사 못함: {ex}. 특징점 사전(viewer/data/landmarks_3d.json)에 점을 되살리거나 정합점 파일의 점을 바꾼다.")


if __name__ == "__main__":
    main()
