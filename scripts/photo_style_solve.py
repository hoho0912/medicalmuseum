#!/usr/bin/env python3
"""사진 1장을 촬영 방식별로 풀어 견준다. 공용 파일(photo_presets.json·preset_points.json)은 고치지 않는다.

쓰는 법: /usr/bin/python3 -B scripts/photo_style_solve.py <spec.json> [--out 결과.json]
spec: {"id", "photo": 사진 경로, "year": 땅을 고를 연도(땅이 없는 물체는 null), "seed": [X, 높이, Z] 또는 [[..],[..]],
       "unit": "m"(기본) 또는 "mm"(유물), "points": [점...]}
점: {"name", "uv": [가로 0～1, 세로 0～1], 그리고 자리 1가지: "landmark": 이름 / "pos": [X,높이,Z] / "ground": [X,Z], "dy": 땅 위 높이 /
     "line": [[X,높이,Z],[X,높이,Z]](끝점을 짚을 수 없는 선), "source": 자리 근거, "holdout": true(풀이에서 빼고 확인에만 씀)}
초점 거리는 사진 긴 변을 164mm(유리건판 소판)로 놓은 환산값이다. 렌즈 올림은 사진 높이의 %, +가 올린 것.
"""
import argparse, json, math, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import match_photo as mp
import terrain_loader as tl

LONG = 164.0
# 기준문서/사진정합_기준.md 10절의 초점 거리 세 갈래. 첫 가정으로만 쓴다.
ANCHOR_MM = {"초점 125mm": 125.0, "초점 175mm": 175.0, "초점 235mm": 235.0}


def lsq(f, x0, lo, hi, n=250):
    x = np.clip(np.array(x0, float), lo, hi); F = lambda v: np.clip(np.array(f(v), float), -4e3, 4e3)
    r = F(x); c = r @ r; lam = 1e-2
    for _ in range(n):
        J = np.empty((len(r), len(x)))
        for i in range(len(x)):
            h = 1e-5 * max(1, abs(x[i])); h = h if x[i] + h <= hi[i] else -h
            y = x.copy(); y[i] += h; J[:, i] = (F(y) - r) / h
        A, g = J.T @ J, J.T @ r; free = ~(((x <= lo) & (g > 0)) | ((x >= hi) & (g < 0))); ok = False
        for _ in range(12):
            d = np.zeros(len(x)); M = A[np.ix_(free, free)]
            d[free] = np.linalg.lstsq(M + lam * np.diag(np.diag(M) + 1e-9), -g[free], rcond=None)[0]
            y = np.clip(x + d, lo, hi); s = F(y); k = s @ s
            if k < c: ok = True; break
            lam *= 4
        if not ok: break
        dc = c - k; x, r, c = y, s, k; lam = max(lam / 5, 1e-12)
        if dc < 1e-9 * c: break
    return x, c


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("spec"); ap.add_argument("--out"); a = ap.parse_args()
    S = json.load(open(a.spec, encoding="utf-8")); W, H = Image.open(S["photo"]).size; asp = W / H
    dem = tl.load_dem(year=S["year"]) if S.get("year") else None; lm = mp.load_landmarks_dict(); P = []
    # rollDeg: 사진기가 옆으로 기운 각도(항공사진). 점을 사진 가운데로 그만큼 되돌려 놓고 푼다. 주점이 가운데인 방식의 결과만 쓴다.
    ra = math.radians(S.get("rollDeg", 0.0))
    for p in S["points"]:
        q = dict(p)
        if ra:
            dx, dy = (p["uv"][0] - .5) * W, (p["uv"][1] - .5) * H
            q["uv"] = [.5 + (dx * math.cos(ra) + dy * math.sin(ra)) / W, .5 + (dy * math.cos(ra) - dx * math.sin(ra)) / H]
        if "landmark" in p: q["A"] = [float(v) for v in lm[p["landmark"]]["pos"]]
        elif "ground" in p: q["A"] = [p["ground"][0], tl.sample_dem(dem, *p["ground"]) + p.get("dy", 0), p["ground"][1]]
        elif "line" in p: q["A"], q["B"] = p["line"]
        else: q["A"] = p["pos"]
        P.append(q)
    use = [p for p in P if not p.get("holdout")]; hold = [p for p in P if p.get("holdout")]
    pr = lambda v, x: mp.project_point(tuple(v), tuple(x[:3]), x[3], x[4], x[5], x[6], x[7], asp)

    def err(p, x):
        t = pr(p["A"], x); u, v = p["uv"][0] * W, p["uv"][1] * H
        if t is None: return [3e3] if "line" in p else [3e3, 3e3]
        if "line" not in p: return [t[0] * W - u, t[1] * H - v]
        b = pr(p["B"], x)
        if b is None: return [3e3]
        dx, dy = (b[0] - t[0]) * W, (b[1] - t[1]) * H; d = math.hypot(dx, dy) or 1
        return [(dx * (v - t[1] * H) - dy * (u - t[0] * W)) / d]
    mag = lambda p, x: math.hypot(*(err(p, x) + [0])[:2])
    C = np.array([p["A"] for p in use], float).mean(0); seeds = S["seed"] if isinstance(S["seed"][0], list) else [S["seed"]]
    R = max(20 if S.get("unit", "m") == "m" else 300, 0.35 * max(math.dist(C, s) for s in seeds))
    fov = lambda mm: 2 * math.degrees(math.atan((LONG if W >= H else LONG * asp) / 2 / mm))
    big = 60 * R; lo0 = np.array([C[0] - big, C[1] - big, C[2] - big, -360, 0, 8, .5, .5]); hi0 = np.array([C[0] + big, C[1] + big, C[2] + big, 720, 0, 110, .5, .5])

    def case(b, pts, starts):
        lo, hi = lo0.copy(), hi0.copy()
        for i, (u, v) in b.items(): lo[i], hi[i] = u, v
        lo, hi = lo - 1e-9, hi + 1e-9; sols = []
        for s in starts:
            az = math.degrees(math.atan2(C[0] - s[0], -(C[2] - s[2]))) % 360
            for f in ((lo[5] + hi[5]) / 2,) if hi[5] - lo[5] < 2 else (35, 60):
                near = [q for q in pts if "line" not in q]
                x = [*s, az, 0, f, .5, .5]
                if len(near) >= 5: x, _ = lsq(lambda v: sum((err(q, v) for q in near), []), x, lo, hi)
                sols.append(lsq(lambda v: sum((err(q, v) for q in pts), []), x, lo, hi))
        sols.sort(key=lambda t: t[1]); return sols

    star = [s for s in seeds] + [[s[0] + dx, s[1], s[2] + dz] for s in seeds for dx, dz in ((R, 0), (-R, 0), (0, R), (0, -R))]
    tilt, rise, side = (-35, 35), (.1, .95), (.35, .65); ways = {
        "수평·렌즈 가운데": {}, "수평·렌즈 올림": {7: rise}, "수평·렌즈 올림과 좌우": {6: side, 7: rise},
        "사진기 기울임": {4: tilt}, "기울임과 렌즈 올림": {4: tilt, 7: rise}}
    for k, mm in ANCHOR_MM.items(): ways[f"{k}·수평·렌즈 올림"] = {5: (fov(mm) - .3, fov(mm) + .3), 7: rise}; ways[f"{k}·기울임"] = {5: (fov(mm) - .3, fov(mm) + .3), 4: tilt}
    out = []
    for nm, b in ways.items():
        sols = case(b, use, star); x, c = sols[0]
        rms = lambda ps: round(100 * math.sqrt(np.mean([mag(p, x) ** 2 for p in ps])) / W, 2) if ps else None
        same = [s for s in sols if s[1] < c * 1.1 + 1]; spread = max(math.dist(x[:3], s[0][:3]) for s in same)
        loo = []; foc = []
        if len(use) >= 6:
            for i in range(len(use)):
                y = case(b, use[:i] + use[i + 1:], [list(x[:3])])[0][0]; loo.append((round(100 * mag(use[i], y) / W, 2), use[i]["name"])); foc.append(round((LONG if W >= H else LONG * asp) / 2 / math.tan(math.radians(y[5] / 2))))
        loo.sort(reverse=True); g = tl.sample_dem(dem, x[0], x[2]) if dem and -480 < x[0] < 1120 and -440 < x[2] < 440 else None
        out.append({"way": nm, "rmsPct": rms(use), "holdoutPct": rms(hold), "looMaxPct": loo[0] if loo else None, "looMedPct": loo[len(loo) // 2][0] if loo else None, "focalWhenOnePointRemoved": [min(foc), max(foc)] if foc else None,
                    "sameAnswer": f"{len(same)}/{len(sols)}", "spread": round(spread, 2), "cam": [round(float(v), 2) for v in x[:3]], "azimuth": round(x[3] % 360, 1), "tiltDeg": round(x[4], 1),
                    "hfov": round(x[5], 1), "focalMm164": round((LONG if W >= H else LONG * asp) / 2 / math.tan(math.radians(x[5] / 2))), "risePct": round((x[7] - .5) * 100, 1), "sidePct": round((.5 - x[6]) * 100, 1),
                    "aboveGround": None if g is None else round(float(x[1] - g), 2), "principalPoint": [round(float(x[6]), 4), round(float(x[7]), 4)],
                    "pointErrPx": {p["name"]: round(mag(p, x), 1) for p in P}})
    res = {"id": S["id"], "photo": S["photo"], "size": [W, H], "points": len(use), "holdout": len(hold), "ways": out}
    for o in out: print(f"{o['way']:<20} 오차 {o['rmsPct']}% 확인점 {o['holdoutPct']}% 뺀 점 최대 {o['looMaxPct']} 가운데 {o['looMedPct']} | 같은 답 {o['sameAnswer']} 벌어짐 {o['spread']} | 자리 {o['cam']} 땅 위 {o['aboveGround']} | 화각 {o['hfov']} 초점 {o['focalMm164']}mm 올림 {o['risePct']}% 좌우 {o['sidePct']}% 기울기 {o['tiltDeg']}")
    if a.out: json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
