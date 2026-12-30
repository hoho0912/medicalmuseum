"""나무 모양과 종로 가게 불빛을 PLY 로 적는다. 나무는 솔(뭉친 잎 3～4덩이)과 넓은잎나무(1덩이) 두 가지."""
import json, math, pathlib
import numpy as np
HERE = pathlib.Path(__file__).parent; OUT = HERE / 'data/ply'; rng = np.random.default_rng(7)
def ply(name, V, Fc):
    V = np.asarray(V, '<f4'); Fc = np.asarray(Fc, '<i4')
    with open(OUT / f'{name}.ply', 'wb') as f:
        f.write(f'ply\nformat binary_little_endian 1.0\nelement vertex {len(V)}\nproperty float x\nproperty float y\nproperty float z\nelement face {len(Fc)}\nproperty list uchar int vertex_indices\nend_header\n'.encode())
        f.write(V.tobytes()); r = np.empty(len(Fc), [('n', 'u1'), ('i', '<i4', 3)]); r['n'] = 3; r['i'] = Fc; f.write(r.tobytes())
    print(name, len(V), len(Fc))
t = (1 + 5 ** .5) / 2
IV = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]) / math.hypot(1, t)
IF = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
E = {}; SV = list(IV); SF = []
def mid(a, b):
    k = (min(a, b), max(a, b))
    if k not in E: m = SV[a] + SV[b]; SV.append(m / np.linalg.norm(m)); E[k] = len(SV) - 1
    return E[k]
for a, b, c in IF: x, y, z = mid(a, b), mid(b, c), mid(c, a); SF += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
SV, SF = np.array(SV), np.array(SF)
B = {'tree_pine': ([], []), 'tree_leaf': ([], []), 'tree_trunk': ([], [])}
def add(k, v, f): V, Fc = B[k]; o = sum(len(q) for q in V); V.append(v); Fc.append(np.asarray(f) + o)
def blob(k, c, r): a = rng.uniform(0, 6.28); R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]); add(k, (SV * r * rng.uniform(.88, 1.1, (len(SV), 1))) @ R.T + c, SF)
for x, y, z, kind, s in json.load(open(HERE / 'data/houses_1912.json'))['trees']:
    h = (9.5 if kind == 0 else 7.2) * s; lean = rng.normal(0, .5, 2) * s; q = np.array([(x + dx * .28 * s, y + dy * .28 * s, z + e) for e in (-.6, h * .7) for dx, dy in ((1, 0), (-.5, .87), (-.5, -.87))]); q[3:, :2] += lean
    add('tree_trunk', q, [(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)])
    if kind == 0:
        for e, r, w in ((.52, 2.5, .3), (.7, 2.2, .3), (.88, 1.5, .36))[:3 if s > .85 else 2]: o = rng.normal(0, .75, 2) * s; blob('tree_pine', np.array([x + lean[0] * e + o[0], y + lean[1] * e + o[1], z + h * e]), np.array([r, r * .9, r * w * 1.7]) * s)
    else: blob('tree_leaf', np.array([x + lean[0] * .7, y + lean[1] * .7, z + h * .68]), np.array([2.5, 2.4, 2.3]) * s)
for k, (V, Fc) in B.items(): ply(k, np.concatenate(V), np.concatenate(Fc))
# 종로 가게 줄의 앞(길 쪽) 불빛: 3.4 m 마다 문 하나 크기
P = json.load(open(HERE / 'placement_1903.json')); G = np.load(HERE / 'data/ground_grid.npz'); v, f = [], []
SC = {tuple(i[2]): i[3] for i in json.load(open(HERE / 'data/scene_1903.json'))['items'] if i[0] == '종로 가게 줄'}
for a, b, q, n in [c for c in P['corridor'] if len(c) > 3 and c[3] == '종로 가게 줄']:
    a, b = np.array(a, float), np.array(b, float); L = np.hypot(*(b - a)); u = (b - a) / L; nrm = np.array([u[1], -u[0]]); m = (a + b) / 2
    if m[1] < -882: nrm = -nrm                                  # 길 남쪽 줄은 북쪽을 본다
    z = min(SC.items(), key=lambda t: np.hypot(*(np.array(t[0]) - m)))[1]
    for s in np.arange(2.5, L - 2, 3.4):
        c = a + u * s + nrm * (5.24 * q + .12); o = len(v); w = u * 1.15
        v += [(*(c - w), z + .7), (*(c + w), z + .7), (*(c + w), z + 2.9), (*(c - w), z + 2.9)]; f += [(o, o + 1, o + 2), (o, o + 2, o + 3)] if nrm[1] < 0 else [(o, o + 2, o + 1), (o, o + 3, o + 2)]
ply('shoplight', v, f)
