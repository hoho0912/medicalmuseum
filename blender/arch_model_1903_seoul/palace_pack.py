"""동궐도형의 칸대로 그린 창경궁 건물을 3D 지도(뷰어)용 자료로 내보낸다. 첫 페이지 모형과 같은 건물(palace_kan.json · palace_build.py)이다.

시기: 0기는 동궐도형의 건물 모두, 1기～5기는 1908년 4월 「창경궁급비원평면도」에 남아 있는 건물과 그 도면에만 있는 건물(EXTRA_1908).
사용법: python palace_pack.py <저장 폴더>   → geometry.bin, meta.json (scripts/pack_palace_kan.mjs 가 GLB 로 묶는다)
"""
import json, math, pathlib, sys
import numpy as np
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]; sys.path[:0] = [str(HERE), str(ROOT / 'scripts')]
import palace_build as B, palace_set as S, terrain_loader as tl
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
DEM = {e: tl.load_dem(era=e) for e in range(8)}; g = lambda e, x, y: float(tl.sample_dem(DEM[e], x, -y))
TILE = {B.STONE: 1.5, B.WALL: 1.4, B.WOOD: 1., B.DOOR: 1., B.OPEN: 1., B.GIWA: 5.918, B.RIDGE: 5.918, B.SOFFIT: 1., B.PLANK: 1.}
# 1908년 평면도(뷰어 지도 1908_changgyeong)에 빗금(「建物」)으로 남아 있는 채: 도면의 가운데 화소로 찾는다. (x, y, 남은 칸을 자르는 자리)
IN_1908 = dict(남행각=(-313.6, 2.6), 명정문북=(-289, 89), 명정문남=(-282, 15), 북행각=(-322, 78), 문정전동=(-344, -7), 문정전동북=(-346, 15), 문정전=(-361, 14), 문정전남=(-360, -4), 문정전남월랑=(-360, -14), 문정전앞복도=(-360.6, 6.8), 월랑=(-329, -20), 복도=(-335.4, -12.8), 명정전남문=(-361, 23), 연희당=(-419, 122), 통화문=(-230, 148), 숭문당=(-381.5, 22.7), 수강재=(-447.4, 8.4))
EXTRA_1908 = [  # 1908년 평면도에만 있는 남쪽의 건물. 남쪽 끝의 2채는 뒤에 난 율곡로에 걸려 2기까지만 둔다 [한쪽 끝 x, y, 다른 끝 x, y, 폭 m]. 칸 수는 9척으로 나눈 추정이다
    ('남쪽 건물', [-340.6, -77.7, -315.0, -74.6, 4.8]), ('남쪽 건물', [-337.0, -80.6, -333.6, -101.0, 5.4]), ('남쪽 건물', [-359.2, -109.0, -338.6, -108.3, 4.0]), ('남쪽 건물', [-334.1, -102.6, -336.9, -107.0, 4.2]), ('남쪽 건물', [-316.5, -77.4, -316.0, -81.8, 4.4]),
    ('남쪽 끝 건물', [-281.4, -207.9, -270.9, -233.0, 7.7]), ('남쪽 끝 건물', [-254.0, -235.0, -241.0, -234.0, 6.6]), ('북쪽 건물', [-399.2, 232.8, -388.3, 234.5, 7.4])]


def uv(t, c):
    """면마다 가로는 수평 방향, 세로는 비탈 방향으로 무늬를 편다."""
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
    h = np.stack([-n[:, 1], n[:, 0], np.zeros(len(n))], 1); k = np.linalg.norm(h, axis=1) < .05; h[k] = [1, 0, 0]; h /= np.linalg.norm(h, axis=1)[:, None]; v = np.cross(n, h)
    s = np.array([TILE[int(m)] for m in c])[:, None]; r = np.where((c == B.GIWA) | (c == B.RIDGE), 6.251 / 5.918, 1.)[:, None]      # 기와 무늬 1장은 5.918 × 6.251 m
    U, V = (t * h[:, None]).sum(2) / s, -(t * v[:, None]).sum(2) / s / r; k = (c == B.RIDGE)[:, None]      # 지붕마루는 기와를 가로로 눕혀 쌓은 켜가 보이게 무늬를 돌린다
    return np.stack([np.where(k, V, U), np.where(k, U, V)], 2), n


R = S.joints(S.load()); META, BIN, pos = [], [], 0
def emit(key, r, parts, eras, name, note, plan, **kw):
    """parts: [(q, 세모, 재질, 바닥 높이의 차)]. 좌표는 채의 가운데가 원점, x 동쪽 · y 위 · z 남쪽"""
    global pos
    mid = r['mid']; T, C, U, N = [], [], [], []
    for q, t, c, dz in parts:
        w, n = uv(t, c); p = t.reshape(-1, 3); xy = q['mid'] - mid + p[:, :1] * q['u'] + p[:, 1:2] * q['n']; P = np.c_[xy[:, 0], p[:, 2] + dz, -xy[:, 1]].reshape(-1, 3, 3)
        T.append(P); C.append(c); U.append(w)
    T, C, U = np.concatenate(T), np.concatenate(C), np.concatenate(U); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(n, axis=1); ok = a > 1e-7; T, C, U, n = T[ok], C[ok], U[ok], n[ok] / a[ok][:, None]
    pr = []
    for m in range(9):
        k = C == m
        if not k.any(): continue
        P = np.concatenate([T[k].reshape(-1, 3), np.repeat(n[k], 3, 0), U[k].reshape(-1, 2)], 1).astype('<f4'); BIN.append(P.tobytes()); pr.append(dict(mat=m, offset=pos, count=len(P))); pos += P.nbytes
    META.append(dict(id=key, name=name, eras=eras, note=note, prims=pr, center=[round(float(mid[0]), 2), round(-float(mid[1]), 2)], plan=[[round(float(x), 2), round(-float(y), 2)] for x, y in plan], top=round(float(T[:, :, 1].max()), 2), **kw))


ERA0 = False                                              # 0기에만 있는 채를 놓는 동안 참. 0기의 땅만 본다
GR = lambda x, y: g(0, x, y) if ERA0 else max(g(0, x, y), g(1, x, y), g(7, x, y))
def make(r, a=None, b=None):
    """칸 a～b 만. 땅 높이 차가 크면 칸의 경계에서 층지게 나눈다. 바닥은 그 칸들의 가장 높은 땅, 기단은 가장 낮은 땅까지."""
    n = len(r['bx']) - 1; a = 0 if a is None else a; b = n if b is None else b; x0, x1 = r['bx'][a], r['bx'][b]
    s = dict(r); s['bx'] = [v - x0 for v in r['bx'][a:b + 1]]; s['L'] = x1 - x0; s['mid'] = r['mid'] + r['u'] * ((x0 + x1) / 2 - r['L'] / 2); s['칸'] = {k: v[a:b] for k, v in (r.get('칸') or {}).items()} or None
    s['ends'] = [r['ends'][0] if a == 0 else 'free', r['ends'][1] if b == n else 'free']; s['ext'] = [r['ext'][0] if a == 0 else 0., r['ext'][1] if b == n else 0.]
    G = GR; gc = G(*s['mid']); out = []; s['좁은 줄'] = S.narrow(s, [o for o in R if o['id'] != r['id']])
    if s['좁은 줄']:
        z = [G(*(s['mid'] + s['u'] * v)) for v in np.linspace(-s['L'] / 2, s['L'] / 2, 5)]; out.append((s, *S.lean(s, R), max(z) - gc)); lo = min(z); hi = max(z)
    else:
        pc = S.pieces(s, G)
        while len(pc) > 1:                                # 폭보다 짧은 토막은 이웃 토막에 붙인다
            k = next((k for k, (i, j) in enumerate(pc) if s['bx'][j] - s['bx'][i] < s['w'] * 1.02), None)
            if k is None: break
            h = k - 1 if k else 0; pc[h:h + 2] = [(pc[h][0], pc[h + 1][1])]
        for i, j in pc:
            q = dict(s); u0, u1 = s['bx'][i], s['bx'][j]; q['bx'] = [v - u0 for v in s['bx'][i:j + 1]]; q['L'] = u1 - u0; q['mid'] = s['mid'] + s['u'] * ((u0 + u1) / 2 - s['L'] / 2); q['칸'] = {k: v[i:j] for k, v in (s['칸'] or {}).items()} or None
            z = [G(*(q['mid'] + q['u'] * e * q['L'] / 2 + q['n'] * f * q['w'] / 2)) for e in (-1, -.5, 0, .5, 1) for f in (-1, 0, 1)]; m = len(s['bx']) - 1
            en = [s['ends'][0] if i == 0 else 'free', s['ends'][1] if j == m else 'free']; ex = [s['ext'][0] if i == 0 else 0., s['ext'][1] if j == m else 0.]
            t, c = B.build(q, en, ex, s['side'], q['칸'], skirt=max(z) - min(z) + .7); out.append((q, t, c, max(z) - gc))
    return s, out


def out_run(key, s, o, eras, name, note, **kw):
    """땅 높이 차가 커서 층지게 나눈 채는 층마다 따로 적는다. 좁은 툇간 줄은 지붕선을 평면으로 적는다."""
    dz = [q[3] for q in o]
    if len(o) > 1 and max(dz) - min(dz) > .45:
        gc = GR(*s['mid'])
        for i, (q, t, c, d) in enumerate(o): emit(f'{key}_{i}', q, [(q, t, c, d + gc - GR(*q['mid']))], eras, name, note + f' 비탈이어서 {len(o)}단으로 나눠 놓았다.', P4(q), **(kw if i == len(o) // 2 else {k: v for k, v in kw.items() if k != 'label'}))
    elif s.get('좁은 줄'):
        t = o[0][1].reshape(-1, 3); k = t[:, 2] > 1.9; x0, x1, y0, y1 = t[k, 0].min(), t[k, 0].max(), t[k, 1].min(), t[k, 1].max(); emit(key, s, o, eras, name, note, [s['mid'] + s['u'] * x + s['n'] * y for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], roofline=1, **kw)
    else: emit(key, s, o, eras, name, note, P4(s), **kw)


P4 = lambda s: [s['mid'] + s['u'] * x * s['L'] / 2 + s['n'] * y * s['w'] / 2 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
from shapely.geometry import Point
where = lambda x, y: next((r['id'] for r in R if r['poly'].buffer(1.2).contains(Point(x, y)) and r['w'] > 1.95), None)
for r in R:                                              # 숭문당과 수강재: 0기～5기는 도면의 칸대로 그린 것을 쓴다. 6·7기의 지금 건물은 뷰어에 있는 모델을 그대로 둔다
    if r.get('이름') == '숭문당': r.pop('own', None); r.pop('모델', None); r.update(지붕='팔작', 층=1, 기둥척=9, 칸=dict(s=['hall'] * (len(r['bx']) - 1), n=['room'] * (len(r['bx']) - 1)))
R[next(i for i, r in enumerate(R) if r['poly'].contains(Point(-447.4, 8.4)))]['이름표'] = '수강재'
# 실측 모델: 가운데(뷰어 x, z), 처마 네 모서리(가운데에서), 높이, 설명. 자리는 지금 있는 건물의 자리다
SCAN = {201: ((-381.67, -23.53), [(-8.25, -6.77), (5.06, -7.17), (5.53, 8.04), (-7.78, 8.45)], 8.75, '1830년에 다시 지은 건물이 지금도 있다. 모양은 국가유산청 3차원 실측 자료이고, 동궐도에 그려진 숭문당과 같다.'),
        205: ((-360.73, -14.2), [(-12.32, -9.32), (8.58, -10.56), (9.64, 7.44), (-11.26, 8.68)], 13.53, '1986년에 복원한 건물의 국가유산청 3차원 실측 자료를 쓴다. 칸 수는 동궐도형과 같고 크기는 4～5% 크다(1척을 0.303 m로 볼 때). 모양은 동궐도에 그려진 문정전과 같다.')}
# 전각의 지붕을 뚫던 행각 10채(out/palace_kan/pierce.py 로 찾고 unpierce.py 로 가장 적게 옮기는 값을 구함). 옆으로 옮기거나(동쪽·북쪽 m), 닿은 쪽 끝을 줄인다(끝, m, 나눠 줄이는 칸 수)
MOVE = {80: (-2.53, -.6), 59: (-.05, .8), 248: (3., 0.), 249: (3., 0.)}
TRIM = {157: ('b', 2.2, 3), 59: ('b', 1.5, 2), 173: ('b', 1.1, 4), 175: ('a', .8, 1), 194: ('a', 1., 2), 204: ('a', 2.8, 2), 208: ('a', .8, 4), 651: ('a', .6, 2), 195: ('a', 3.2, 3), 189: ('a', 2.6, 3), 213: ('a', 2.4, 3)}; TRIM_B = {204: ('b', .4, 2)}
INSIDE = {197, 3}                                        # 명정전 모델에 이미 든 뒤쪽 복도, 모델이 있는 월근문
SHORT = {173: (.7, .1), 208: (.1, .7)}                   # 명정문의 옆 벽에 붙는 끝은 지붕을 더 내밀지 않는다
def trim(r, end, e, k, i):
    """끝 칸 k 개에 나눠 e 만큼 줄인다. i: 끝이 되는 칸 선의 번호"""
    r['bx'] = list(r['bx']); sg = 1 if end == 'a' else -1
    for j in range(k): r['bx'][i + sg * j] += sg * e * (1 - j / k)
for r in R:
    if r['id'] in SHORT: r['끝처마'] = SHORT[r['id']]
    if r['id'] in MOVE: d = np.array(MOVE[r['id']]); r['mid'] = r['mid'] + d; r['poly'] = __import__('shapely.affinity', fromlist=['x']).translate(r['poly'], *d)
    if r['id'] in TRIM and r['id'] != 175: e_, m_, k_ = TRIM[r['id']]; trim(r, e_, m_, min(k_, len(r['bx']) - 1), 0 if e_ == 'a' else len(r['bx']) - 1)
    if r['id'] in TRIM_B: e_, m_, k_ = TRIM_B[r['id']]; trim(r, e_, m_, k_, len(r['bx']) - 1)
KEEP = {where(*p): k for k, p in IN_1908.items()}; print('1908년에 남은 채', KEEP)
SRC0 = '「동궐도형」(규장각 奎貴9980, 1907～1910년 무렵)에 그려진 칸 수와 폭'
for r in R:
    x, y = r['mid']
    if r.get('own') or '끝팔작' in r or r['id'] in INSIDE or not (-492 < x < -168 and -240 < y < 372): continue
    n = len(r['bx']) - 1; key = f"cgk_{r['id']:03d}"; nm = r.get('이름') or r.get('이름표'); kan = f"{n}칸 × {len(r['by']) - 1}칸"; k = KEEP.get(r['id'])
    lab = {'연희당': {0: '연희당', 1: '여휘당'}}.get(nm); area = '창경궁' if r['궁'] == '창경궁' else '창덕궁'
    gl = (r.get('글자') or {}).get('s', ''); cheuk = bool(gl) and set(gl) == {'厠'}; name = nm or f"{area} {'뒷간' if cheuk else '행각'}"; text = lambda: f"동궐도형에 {kan}으로 그려져 있다." + (f" 도면에 적힌 글자: {r['글자']['s'] if r.get('글자') else ''}" if 0 else '')
    if k in ('명정문북', '북행각'):                       # 1908년에는 일부만 남아 있다
        cut = [(r['mid'] + r['u'] * (v - r['L'] / 2)) for v in r['bx']]; f = (lambda p: p[1] < 86.5) if k == '명정문북' else (lambda p: p[0] > -329.5)
        j = [f(p) for p in cut]; i0 = j.index(True) if not j[0] else 0; i1 = len(j) - 1 - j[::-1].index(True)
        for suf, a, b, er in (('a', 0, i0, [0]), ('b', i0, i1, [0, 1, 2, 3, 4, 5]), ('c', i1, n, [0])):
            if b - a < 1: continue
            s, o = make(r, a, b); out_run(key + suf, s, o, er, name, f"동궐도형에 {kan}으로 그려진 행각의 {b - a}칸이다." + (' 1908년 4월 평면도에도 남아 있다.' if len(er) > 1 else ' 1908년 4월 평면도에는 없다.'), kan=kan)
        continue
    ERA0 = not k
    first = last = None
    if r['poly'].contains(Point(-223.5, 86.3)):          # 동쪽 끝의 북십자각은 뷰어에 모델이 있다. 그 자리의 칸은 뺀다
        x = [(r['mid'] + r['u'] * (v - r['L'] / 2))[0] for v in r['bx']]; k_ = [i for i, v in enumerate(x) if v < -227.4]; first, last = (k_[0], None) if x[0] > x[-1] else (None, k_[-1])
    if r['id'] == 175: trim(r, 'a', TRIM[175][1], 1, first or 0)
    P = np.array(P4(r))                                  # 뷰어의 땅은 x -480 에서 끝난다. 처마까지 땅 위에 놓이는 칸만 넣는다
    if P[:, 0].min() < -477.5:
        x = [min((r['mid'] + r['u'] * (v - r['L'] / 2) + r['n'] * f * r['w'] / 2)[0] for f in (-1, 1)) for v in r['bx']]; k_ = [i for i, v in enumerate(x) if v > -477.5]
        if len(k_) < 2 or r['bx'][k_[-1]] - r['bx'][k_[0]] < r['w'] * 1.1: continue        # 폭보다 짧게 남는 토막은 넣지 않는다
        first, last = k_[0], k_[-1]
    if r['id'] in SCAN:                                  # 국가유산청 3차원 실측으로 만든 모델을 쓰는 전각(out/palace_kan/scan_hall.mjs). 여기서는 자리만 적는다
        c_, wall, top, src = SCAN[r['id']]; META.append(dict(id=key, name=name, eras=[0, 1, 2, 3, 4, 5], note=src, prims=[], center=list(c_), plan=[[round(c_[0] + x, 2), round(c_[1] + z, 2)] for x, z in wall], top=top, kan=kan, label=1, roofline=1, glb=f'{key}.glb')); continue
    s, o = make(r, first, last); er = [0, 1, 2, 3, 4, 5] if k else [0]
    if nm == '건극당':                                    # 동쪽 끝의 좁은 1칸은 낮은 지붕으로 따로 그려 한 건물로 묶는다
        w = next(v for v in R if '끝팔작' in v); sw, ow = make(w); A, C_ = P4(s), P4(sw); kan = f"{n + 1}칸 × {len(r['by']) - 1}칸"
        emit(key, s, o + [(q, t, c, d + GR(*sw['mid']) - GR(*s['mid'])) for q, t, c, d in ow], er, name, f'동궐도형에 {kan}으로 그려져 있고, 동쪽 끝 1칸은 폭이 좁다. 그 칸의 낮은 지붕은 동궐도에 그려진 모습을 따랐다.', [A[1], A[2], C_[3], C_[0], C_[1], A[0]], kan=kan, quad=[[round(float(x), 2), round(-float(y), 2)] for x, y in (A[1], A[2], C_[3], C_[3] + A[1] - A[2])], label=1); continue
    out_run(key, s, o, er, name, f"동궐도형에 {kan}으로 그려져 있다." + (' 칸마다 「厠」(뒷간)으로 적혀 있다.' if cheuk else '') + (' 1908년 4월 평면도에도 남아 있다.' if k and k != '수강재' else ' 1848년에 고쳐 지은 뒤 지금까지 있는 건물이다.' if k else ''), kan=kan, **({'label': 1} if nm else {}), **({'names': lab} if lab else {}))
ERA0 = False
for i, (nm, (x0, y0, x1, y1, w)) in enumerate(EXTRA_1908):
    a, b = np.array([x0, y0], float), np.array([x1, y1], float); L = float(np.hypot(*(b - a))); n = max(1, round(L / 2.73)); r = dict(id=900 + i, w=w, L=L, bx=[L * j / n for j in range(n + 1)], by=[0, w / 2, w], 지붕='맞배', 층=1, 기둥척=9, mid=(a + b) / 2, u=(b - a) / L, ends=['free', 'free'], ext=[0, 0], side=[1, 1], 칸=dict(s=['room'] * n, n=['room'] * n)); r['n'] = np.array([-r['u'][1], r['u'][0]])
    s, o = make(r); out_run(f'cgk_s{i}', s, o, [1, 2] if y0 < -200 else [1, 2, 3, 4, 5], f'창경궁 {nm}', f'1908년 4월 창경궁급비원평면도에 그려진 건물이다. 칸 수({n}칸)는 9척으로 나눈 추정이다.', kan='', plan1908=1)
EXTRA_NOW = [  # 지금 있는 행각 가운데 실측 자료가 없는 것(6·7기). 자리와 폭은 지금 평면(viewer/data/buildings.json 의 명정전 일곽·문정전 일곽 윤곽)이고 칸 수는 9척으로 나눈 추정이다
    ('명정문 북쪽 행각', [-287.45, 91.2, -284.4, 49.8, 9.6]), ('명정문 남쪽 행각', [-282.95, 32.1, -280.1, -6.2, 9.6]), ('명정전 북쪽 행각', [-378.07, 44.0, -378.9, 57.3, 3.9]), ('명정전 북쪽 행각', [-378.6, 57.4, -348.4, 59.4, 3.2]), ('명정전 북쪽 행각', [-351.0, 58.4, -352.0, 73.2, 5.0]),
    ('석복헌·수강재 남쪽 행각', [-476.5, 5.7, -442.5, -6.5, 3.1]), ('수강재 남쪽 행각', [-443.0, -20.95, -437.6, -5.35, 4.7]), ('수강재 남동쪽 행각', [-437.75, -32.3, -429.65, -10.2, 4.8]), ('낙선재 뒤쪽 행각', [-476.5, 74.7, -466.6, 65.05, 5.0]),
    ('한정당', [-461.9, 53.6, -454.6, 51.0, 4.6]), ('북행각 뒤 전각', [-267.9, 101.8, -266.7, 91.2, 5.4])]
for i, (nm, (x0, y0, x1, y1, w)) in enumerate(EXTRA_NOW):
    a, b = np.array([x0, y0], float), np.array([x1, y1], float); L = float(np.hypot(*(b - a))); n = max(1, round(L / 2.73)); r = dict(id=950 + i, w=w, L=L, bx=[L * j / n for j in range(n + 1)], by=[0, w / 2, w] if w > 4.5 else [0, w], 지붕='맞배', 층=1, 기둥척=9, mid=(a + b) / 2, u=(b - a) / L, ends=['free', 'free'], ext=[0, 0], side=[1, 1], 칸=dict(s=['room'] * n, n=['room'] * n)); r['n'] = np.array([-r['u'][1], r['u'][0]])
    if nm == '한정당': r.update(지붕='팔작', 이름=nm)
    er = {'한정당': [2, 3, 4, 5, 6, 7], '북행각 뒤 전각': [7]}.get(nm, [6, 7]); pre = '창덕궁' if x0 < -429 else '창경궁'
    s, o = make(r); out_run(f'cgk_n{i}', s, o, er, nm if nm == '한정당' else f'{pre} {nm}', f'지금 있는 건물이다. 실측 자료가 없어 지금 평면의 윤곽에 맞춰 그렸고, 칸 수({n}칸)는 추정이다.', kan='', **({'label': 1} if nm == '한정당' else {}))
GONE_1972 = {'cgk_205', 'cgk_207', 'cgk_209', 'cgk_210', 'cgk_211', 'cgk_215'}   # 문정전과 둘레 행각. 국토지리정보원 1972년 2월 항공사진에 없어 5기에서 뺀다(헐린 해는 찾지 못함)
for m in META:
    if '_'.join(m['id'].split('_')[:2]) in GONE_1972: m['eras'] = [e for e in m['eras'] if e != 5]
open(OUT / 'geometry.bin', 'wb').write(b''.join(BIN)); json.dump(META, open(OUT / 'meta.json', 'w'), ensure_ascii=False); print('채', len(META), '세모', pos // 32 // 3, 'MB', round(pos / 1e6))
