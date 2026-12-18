#!/usr/bin/env python3
"""남아 있는 건물의 실측 점으로 카메라를 풀고, 같은 사진에 찍힌 다른 건물의 높이를 구한다.

무엇을 하는가: spec(scripts/photo_style_solve.py 와 같은 형식)의 점으로 촬영 방식 3가지(렌즈 가운데·렌즈 올림·기울임)의 카메라를 풀고,
  구하려는 선(용마루·처마)이 놓인 평면 위 선분(--line, 세계 좌표 X,Z 두 점)과 사진 위 점(--uv)을 이은 시선이 만나는 높이를 출력한다.
못 막는가: 구하려는 선의 평면 자리가 틀린 것(배치도의 자리 오차가 그대로 높이 오차가 된다), 짚은 점이 다른 곳인 것. 공용 파일은 고치지 않는다.

쓰는 법:
  /usr/bin/python3 -B scripts/photo_height_from_camera.py <spec.json> --line X0,Z0,X1,Z1 --uv 0.72,0.4185 --uv 0.80,0.419
"""
import argparse
import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _find(o, key):
    if isinstance(o, dict):
        if o.get("id") == key or o.get("name") == key:
            return o
        if key in o:
            return o[key]
    for v in (o.values() if isinstance(o, dict) else o if isinstance(o, list) else ()):
        r = _find(v, key)
        if r is not None:
            return r
    return None


def _xyz(p, lm):
    if "pos" in p:
        return p["pos"]
    r = _find(lm, p["landmark"])
    if isinstance(r, list):
        return r
    for k in ("pos", "position", "xyz", "world"):
        if k in r:
            return r[k]
    return [r["x"], r["y"], r["z"]]


def basis(q):
    az, t = q[3], q[4]
    f = np.array([np.sin(az) * np.cos(t), np.sin(t), -np.cos(az) * np.cos(t)])
    r = np.array([np.cos(az), 0, np.sin(az)])
    return f, r, np.cross(r, f)


# q = [x, y, z, 방위, 기울임, 초점(px), 주점 세로 비율]; 주점 가로는 가운데
def project(q, X, W, H):
    f, r, u = basis(q)
    d = X - q[:3]
    z = d @ f
    return np.c_[W / 2 + q[5] * (d @ r) / z, q[6] * H - q[5] * (d @ u) / z]


def fit(q0, free, P, U, W, H):
    q = np.array(q0, float)
    step = np.array([.01, .01, .01, 1e-5, 1e-5, .5, 1e-5])

    def res(v):
        return (project(v, P, W, H) - U).ravel()
    r, lam = res(q), 1e-3
    for _ in range(400):
        J = np.array([(res(q + np.eye(7)[i] * step[i]) - r) / step[i] for i in free]).T
        A = J.T @ J
        n = q.copy()
        n[free] += np.linalg.solve(A + lam * np.diag(np.diag(A)), -J.T @ r)
        rn = res(n)
        if rn @ rn < r @ r:
            q, r, lam = n, rn, lam / 3
        else:
            lam = min(lam * 4, 1e8)
    return q, float(np.sqrt(r @ r / len(P)))


def height_on_line(q, line, uv, W, H):
    f, r, u = basis(q)
    d = f + r * (uv[0] * W - W / 2) / q[5] - u * (uv[1] * H - q[6] * H) / q[5]
    a, b = np.array([line[0], 0, line[1]]), np.array([line[2], 0, line[3]])
    n = np.array([-(b - a)[2], 0, (b - a)[0]])
    X = q[:3] + d * (((a - q[:3]) @ n) / (d @ n))
    return X


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--line", required=True)
    ap.add_argument("--uv", action="append", required=True)
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    lm = json.load(open(os.path.join(ROOT, "viewer/data/landmarks_3d.json"), encoding="utf-8"))
    out = json.load(open(a.spec.replace(".json", "_out.json"), encoding="utf-8"))
    W, H = out["size"]
    P = np.array([_xyz(p, lm) for p in spec["points"]], float)
    U = np.array([[p["uv"][0] * W, p["uv"][1] * H] for p in spec["points"]])
    line = [float(v) for v in a.line.split(",")]
    modes = {"수평·렌즈 가운데": [0, 1, 2, 3, 5], "수평·렌즈 올림": [0, 1, 2, 3, 5, 6], "사진기 기울임": [0, 1, 2, 3, 4, 5]}
    for w in out["ways"]:
        if w["way"] not in modes:
            continue
        q0 = [*w["cam"], np.radians(w["azimuth"]), np.radians(w["tiltDeg"]), w["focalMm164"] / 164 * W, w["principalPoint"][1]]
        q, e = fit(q0, modes[w["way"]], P, U, W, H)
        print(f"{w['way']}: 오차 {e:.1f}px ({100 * e / W:.2f}%), 카메라 {q[:3].round(2).tolist()}")
        for s in a.uv:
            uv = [float(v) for v in s.split(",")]
            X = height_on_line(q, line, uv, W, H)
            print(f"   사진 {s} → 높이 {X[1]:.2f}m (X {X[0]:.2f}, Z {X[2]:.2f})")


if __name__ == "__main__":
    main()
