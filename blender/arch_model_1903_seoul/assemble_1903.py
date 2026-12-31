"""땅·물·성벽·담·건물을 한 벌로 맞춰 블렌더가 불러올 PLY 로 적는다(1 = 1 m, x 동쪽, y 북쪽, z 위).

땅  : 인쇄된 등고선에서만 낮은 단(LIP)을 두고 그 사이는 비탈로 둔다. 건물 터는 건물마다 제 땅높이로 고르고 둘레로 풀어, 묻히거나 뜨지 않게 한다.
"""
import json, math, pathlib, sys
import numpy as np
from scipy.ndimage import map_coordinates, distance_transform_edt, gaussian_filter
from PIL import Image, ImageDraw
from terrain_1903 import X0, X1, Y0, Y1, STEP
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parents[1]; OUT = HERE / 'data/ply'; OUT.mkdir(exist_ok=True)
VEX = 1.0                                      # 땅 높이의 배율. 1.0 은 실제 비율이다(2026-12-31 사용자 말씀으로 1.6 에서 되돌림). 건물은 실제 크기 그대로다
STEP *= VEX
LIP, C = 2.4, 2.5
F = json.load(open(HERE / 'data/features_1903.json')); P = json.load(open(HERE / 'placement_1903.json'))
from shapely.geometry import Polygon as _Pg
F['water'] = [list(_Pg(w).buffer(0).buffer(5).buffer(-10).buffer(5).simplify(.6).exterior.coords) for w in F['water']]   # 물결무늬가 물린 가장자리를 고른다
M = json.load(open(HERE / 'data/models/meta.json')); T = np.load(HERE / 'data/terrain_raw.npz')
gx = np.arange(X0, X1 + .1, C); gy = np.arange(Y0, Y1 + .1, C); nx, ny = len(gx), len(gy)
def samp(a, x, y, o=1):
    r = map_coordinates(a, [(np.atleast_1d(y) - Y0) / C, (np.atleast_1d(x) - X0) / C], order=o, mode='nearest')
    return r if np.ndim(x) else r[0]
Tc = T['gx'][1] - T['gx'][0]
h = map_coordinates(T['h'], np.meshgrid((gy - T['gy'][0]) / Tc, (gx - T['gx'][0]) / Tc, indexing='ij'), order=3).astype('f8')

def zmap(h):                                   # 단 → 높이. 등고선에서 LIP 만큼 올라선다
    k = np.floor(h + 1e-9); return k * STEP + (h - k) * (STEP - LIP)

def ply(name, V, Fc):
    V = np.asarray(V, '<f4'); Fc = np.asarray(Fc, '<i4')
    with open(OUT / f'{name}.ply', 'wb') as f:
        f.write(f'ply\nformat binary_little_endian 1.0\nelement vertex {len(V)}\nproperty float x\nproperty float y\nproperty float z\nelement face {len(Fc)}\nproperty list uchar int vertex_indices\nend_header\n'.encode())
        f.write(V.tobytes()); r = np.empty(len(Fc), [('n', 'u1'), ('i', '<i4', 3)]); r['n'] = 3; r['i'] = Fc; f.write(r.tobytes())
    print(name, len(V), len(Fc))

# ── 건물 자리와 바닥
def model(i):
    t = np.fromfile(HERE / f'data/models/{i}.f32', '<f4').reshape(-1, 3); return t, np.fromfile(HERE / f'data/models/{i}.i8', 'i1')
# 영희전 담은 1903년 지도의 선(F['garden'][4]) 대신 1916년 무렵 복원(main, 2026-12-30)의 외벽·내부 담장을 쓴다. 긴 담은 터를 고르지 않고 땅을 따라 놓는다
F['garden'] = [w for w in F['garden'] if not (min(p[0] for p in w) > -120 and max(p[0] for p in w) < 180 and min(p[1] for p in w) > 160 and max(p[1] for p in w) < 335)]
DRAPE = {'yonghuijeon_outer_wall', 'yonghuijeon_inner_walls', 'yonghuijeon_east_gate:담'}
items = []
def add(mid, x, y, rot, sc, name, recenter, sx=1.):
    t, c = model(mid.split(':')[0])
    if mid.startswith('yonghuijeon_east_gate'):    # 문은 터를 골라 놓고, 이어진 담은 땅을 따라 놓는다
        k = (np.hypot(*t.reshape(-1, 3, 3).mean(1)[:, [0, 2]].T) < 13); k = ~k if mid.endswith('담') else k; t, c = t.reshape(-1, 3, 3)[k].reshape(-1, 3), c[k]
    if recenter:                                   # 모양의 가운데를 인쇄된 건물 자리에 놓는다
        lo, hi = t[:, [0, 2]].min(0), t[:, [0, 2]].max(0); t = t - [(lo[0] + hi[0]) / 2, 0, (lo[1] + hi[1]) / 2]
    t = t * [sc, sc, sc * sx]; a = math.radians(rot)
    px = x + math.cos(a) * t[:, 0] + math.sin(a) * t[:, 2]; py = y + math.sin(a) * t[:, 0] - math.cos(a) * t[:, 2]
    items.append(dict(name=name, id=mid, xy=np.c_[px, py], z=t[:, 1], c=c, recenter=recenter))
for i in P['own']:
    m = M[i]; add(i, m['center'][0] + m['offset'][0], -m['center'][1] - m['offset'][2], math.degrees(m['rot']), 1, m['name'], False)
m = M['yonghuijeon_east_gate']; add('yonghuijeon_east_gate:담', m['center'][0] + m['offset'][0], -m['center'][1] - m['offset'][2], math.degrees(m['rot']), 1, '영희전 외벽 동쪽·북쪽', False)
def drape(it):                                    # 담 밑면을 0 으로 맞춘다(둘레 3 m 의 가장 낮은 점)
    from scipy.ndimage import minimum_filter, uniform_filter
    x, y = it['xy'].T; ox, oy = x.min() - 4, y.min() - 4; i, j = (y - oy).astype(int), (x - ox).astype(int); g = np.full((i.max() + 6, j.max() + 6), 1e3); np.minimum.at(g, (i, j), it['z'])
    e = minimum_filter(g, 7); return it['z'] - e[i, j] - .5
for i, x, y, r, s, n in P['put']: add(i, x, y, r, s, n, True)
for a, b, *o in P['corridor']:
    q, nm = (o + [.75, '행각'][len(o):])[:2]
    a, b = np.array(a, float), np.array(b, float); L = np.hypot(*(b - a)); n = 1; d = (b - a) / L
    for j in range(n):
        p = a + d * (j + .5) * L / n; add('hall', *p, math.degrees(math.atan2(d[1], d[0])) + 90, q, nm, True, L / 128.3 / q)
# 창덕궁·창경궁의 전각과 행각(동궐도형): 곧은 행각 모델을 길이와 폭에 맞춰 놓는다. 모델이 있는 전각과 겹치는 것은 뺀다
from shapely.geometry import MultiPoint, Polygon
_big = [MultiPoint(it['xy'][::97]).convex_hull for it in items if -870 < it['xy'][:, 0].mean() < -220 and -130 < it['xy'][:, 1].mean() < 640]; _n = 0; _t, _c = model('hall'); _wd = np.ptp(_t[:, 0]); _hh = np.percentile(_t[:, 1], 99.5)
for x0, y0, x1, y1, w in json.load(open(HERE / 'palace_1908.json'))['전각']:
    p, q = np.array([x0, y0]), np.array([x1, y1]); L = np.hypot(*(q - p)); u = (q - p) / L; nr = np.array([-u[1], u[0]]) * w / 2; R4 = Polygon([p + nr, q + nr, q - nr, p - nr])
    if any(b.intersection(R4).area > .3 * R4.area for b in _big): _n += 1; continue
    if L < w: L, w, u = w, L, np.array([-u[1], u[0]])
    zz = zmap(samp(h, *np.array([(p + q) / 2 + u * k for k in np.linspace(-L / 2, L / 2, 9)]).T)); k_ = int(min(np.ceil(np.ptp(zz) / .7), L // max(7, w)) or 1); mid_ = (p + q) / 2; tot, L = L, L / k_   # 비탈에 걸친 긴 행각은 높이 차 0.7 m 마다 나눠 층지게 놓는다
    for m in [mid_ + u * ((j + .5) * L - tot / 2) for j in range(k_)]:
      t = _t * [(w + 1.5) / _wd, (3.6 + .32 * min(w, 11)) / _hh, (L + .6) / 128.3]; a = math.atan2(u[1], u[0]) + math.pi / 2
      items.append(dict(name='궁궐 전각', id='hall', xy=np.c_[m[0] + math.cos(a) * t[:, 0] + math.sin(a) * t[:, 2], m[1] + math.sin(a) * t[:, 0] - math.cos(a) * t[:, 2]], z=t[:, 1], c=_c, recenter=True))
print('궁궐 전각', sum(i['name'] == '궁궐 전각' for i in items), '모델과 겹쳐 뺀 것', _n, '행각 모델 폭·높이', round(float(_wd), 1), round(float(_hh), 1))
from shapely import contains_xy
hosp = Polygon([(-66, -14), (52, -14), (52, 150), (-30, 150), (-66, 110)])
HOSP = {'본관·병동': hosp}
for n, b in {'Main_Gate_1908': (-163.6, -155.5, -126.3, -107.5), 'Med_School_1909': (-155.2, -92.2, -96.9, -64.3), 'Med_School_Dissection': (-179.5, -165.9, 4.2, 13.4), 'Med_School_Toilet': (-137.3, -116, -62.7, -53.8), 'Residence_1': (-51.3, -32.4, -159.1, -137.2), 'Residence_2': (-101.8, -88.2, -167.6, -150), 'Residence_3': (-96.6, -83.8, -187.3, -170.2), 'Residence_4': (-74.2, -56.4, -192.3, -178.1)}.items():
    HOSP[n] = Polygon([(b[0], b[2]), (b[1], b[2]), (b[1], b[3]), (b[0], b[3])])
GX, GY = np.meshgrid(gx, gy)
W = np.zeros_like(h); A = np.zeros_like(h); near = np.zeros_like(h)
base = {}
def pad(poly, blend):
    x0, y0, x1, y1 = poly.buffer(blend + 8).bounds; s = np.s_[max(0, int((y0 - Y0) / C)):int((y1 - Y0) / C) + 2, max(0, int((x0 - X0) / C)):int((x1 - X0) / C) + 2]
    q = poly.buffer(2.5); inn = contains_xy(q, GX[s], GY[s]) if GX[s].size else None
    if inn is None or not inn.any(): return None
    v = np.median(h[s][inn]); d = distance_transform_edt(~inn) * C; w = np.clip(1 - d / blend, 0, 1); w = w * w * (3 - 2 * w)
    W[s] += w ** 3 * 50 * inn + w ** 3; A[s] += (w ** 3 * 50 * inn + w ** 3) * v; near[s] = np.maximum(near[s], w); return v
for n, q in HOSP.items(): base[n] = pad(q, 26 if n == '본관·병동' else 14)
for it in items: it['v'] = 0. if it['id'] in DRAPE else pad(MultiPoint(it['xy'][::max(1, len(it['xy']) // 4000)]).convex_hull, 16)
g = W > 0; h2 = h.copy(); h2[g] = h[g] * (1 - near[g]) + near[g] * A[g] / W[g]; h = h2

# ── 하천: 푸르게 칠한 곳을 둑에서 부드럽게 낮춘다
im = Image.new('L', (nx * 3, ny * 3)); d = ImageDraw.Draw(im)
for w in F['water']: d.polygon([((x - X0) / C * 3, (y - Y0) / C * 3) for x, y in w], fill=255)
a = np.asarray(im) > 0; sd = ((distance_transform_edt(a) - distance_transform_edt(~a)) * C / 3)[1::3, 1::3]
sd = gaussian_filter(sd, 1.6); u = np.clip((sd + 2) / 8, 0, 1); dig = 4.2 * u * u * (3 - 2 * u)
_z = zmap(h) - dig; Z = lambda x, y: samp(_z, x, y)

# ── 땅 윗면: 세모칸을 등고선에서 잘라 단을 세운다
z0 = zmap(h) - dig; hh = h
idx = np.arange(nx * ny).reshape(ny, nx); a, b, c, dd = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
tri = np.r_[np.c_[a, b, c], np.c_[a, c, dd]]
vx, vy, vh, vd = GX.ravel(), GY.ravel(), hh.ravel(), dig.ravel(); k = np.floor(vh + 1e-9).astype(int)
tk = k[tri]; same = tk.min(1) == tk.max(1)
V = [np.c_[vx, vy, z0.ravel()]]; Fc = [tri[same]]; nv = nx * ny
ev, ef = [], []
def lerp(i, j, L):
    t = (L - vh[i]) / (vh[j] - vh[i]); return vx[i] + t * (vx[j] - vx[i]), vy[i] + t * (vy[j] - vy[i]), vd[i] + t * (vd[j] - vd[i])
for t in tri[~same]:
    poly = [(vx[i], vy[i], vh[i], vd[i]) for i in t]; lo, hi = int(k[t].min()), int(k[t].max())
    for L in range(lo, hi + 1):                # 단마다 잘라 낸 조각
        q = poly
        for lev, sg in ((L, 1), (L + 1, -1)):
            r = []
            for m in range(len(q)):
                p, n = q[m], q[(m + 1) % len(q)]; dp, dn = sg * (p[2] - lev), sg * (n[2] - lev)
                if dp >= 0: r.append(p)
                if dp * dn < 0: s = dp / (dp - dn); r.append(tuple(p[e] + s * (n[e] - p[e]) if e != 2 else lev for e in range(4)))
            q = r
            if len(q) < 3: break
        if len(q) < 3: continue
        o = nv + len(ev); ev += [(p[0], p[1], L * STEP + (p[2] - L) * (STEP - LIP) - p[3]) for p in q]; ef += [(o, o + m, o + m + 1) for m in range(1, len(q) - 1)]
        if L > lo:                             # 등고선 위의 단
            e = [m for m in range(len(q)) if abs(q[m][2] - L) < 1e-9]
            if len(e) == 2:
                p, n = (q[e[0]], q[e[1]]) if e[1] - e[0] == 1 else (q[e[1]], q[e[0]])
                o = nv + len(ev); zt = L * STEP; ev += [(p[0], p[1], zt - p[3]), (n[0], n[1], zt - n[3]), (n[0], n[1], zt - LIP - n[3]), (p[0], p[1], zt - LIP - p[3])]; ef += [(o, o + 2, o + 1), (o, o + 3, o + 2)]
V.append(np.array(ev)); Fc.append(np.array(ef)); nv += len(ev)
FLOOR = float(z0.min()) - 9
ring = np.r_[idx[0, :], idx[1:, -1], idx[-1, -2::-1], idx[-2:0:-1, 0]]; R = len(ring); r1 = np.roll(np.arange(R), -1)   # 옆면
S = np.c_[vx[ring], vy[ring], z0.ravel()[ring]]; V += [S, np.c_[S[:, :2], np.full(R, FLOOR)]]; q = np.arange(R)
Fc += [np.c_[nv + q, nv + R + q, nv + R + r1], np.c_[nv + q, nv + R + r1, nv + r1]]
ply('ground', np.concatenate(V), np.concatenate(Fc))

# ── 물 (둑보다 2.6 m 낮은 면)
from shapely.geometry import box
import shapely
wv, wf = [], []; soft = gaussian_filter(zmap(h), 4)
for w in F['water']:
    for q in shapely.get_parts(shapely.intersection(Polygon(w).buffer(1.5), box(X0, Y0, X1, Y1))):
        for t in shapely.get_parts(shapely.delaunay_triangles(shapely.segmentize(q, 12))):
            if not q.contains(t.representative_point()): continue
            c3 = np.array(t.exterior.coords)[:3]; o = len(wv)
            if (c3[1, 0] - c3[0, 0]) * (c3[2, 1] - c3[0, 1]) - (c3[1, 1] - c3[0, 1]) * (c3[2, 0] - c3[0, 0]) < 0: c3 = c3[::-1]
            wv += [(x, y, float(samp(soft, x, y)) - 2.4) for x, y in c3]; wf.append((o, o + 1, o + 2))
ply('water', wv, wf)

# ── 성벽과 담
def strip(P2, width, height, sink, merlon=None, clip=True):
    v, f = [], []; P2 = np.array(P2)
    if clip: P2 = P2[(P2[:, 0] > X0 + 1) & (P2[:, 0] < X1 - 1) & (P2[:, 1] > Y0 + 1) & (P2[:, 1] < Y1 - 1)]
    if len(P2) < 2: return v, f
    d = np.gradient(P2, axis=0); d /= np.hypot(*d.T)[:, None]; n = np.c_[-d[:, 1], d[:, 0]]
    z = gaussian_filter(Z(P2[:, 0], P2[:, 1]), 1.2) + height; zb = np.minimum(Z(*(P2 + n * width / 2).T), Z(*(P2 - n * width / 2).T)) - sink
    for (p, q, zz, bb) in zip(P2, n, z, zb):
        l, r = p + q * width / 2, p - q * width / 2; v += [(*l, bb), (*l, zz), (*r, zz), (*r, bb)]
    for i in range(len(P2) - 1):
        a = 4 * i
        for s in range(3): f += [(a + s, a + s + 1, a + s + 5), (a + s, a + s + 5, a + s + 4)]
    for a, fl in ((0, 1), (4 * (len(P2) - 1), 0)): f += [(a, a + 2, a + 1), (a, a + 3, a + 2)] if fl else [(a, a + 1, a + 2), (a, a + 2, a + 3)]
    if merlon:                                 # 지도에 톱니로 인쇄된 바깥쪽 여장
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P2, axis=0).T))]
        for t in np.arange(4, s[-1] - 4, 8.):
            c = [np.interp(t, s, P2[:, e]) for e in (0, 1)]; i = min(np.searchsorted(s, t), len(P2) - 1); c = np.array(c) - n[i] * merlon * (width / 2 - .7); zz = np.interp(t, s, z)
            o = len(v); u, w = d[i] * 2.4, n[i] * .7
            for e in (-.3, 1.9): v += [(*(c - u - w), zz + e), (*(c + u - w), zz + e), (*(c + u + w), zz + e), (*(c - u + w), zz + e)]
            f += [(o + 4, o + 5, o + 6), (o + 4, o + 6, o + 7)] + [g for m in range(4) for g in ((o + m, o + (m + 1) % 4, o + 4 + (m + 1) % 4), (o + m, o + 4 + (m + 1) % 4, o + 4 + m))]
    return v, f
def join(L, name):
    v, f = [], []
    for a, b in L: o = len(v); v += a; f += [tuple(i + o for i in t) for t in b]
    ply(name, v, f)
gate = [strip(p, w, 6.4, 4, clip=False) for p, w in (([(424, 1034), (446, 1048)], 11), ([(948, -826), (954, -800)], 14))]   # 혜화문·흥인지문의 돌 받침
join([strip(w, 4.6, 6.2, 3, m) for w, m in zip(F['wall'], (-1, -1, -1))] + gate, 'citywall')
dense = lambda w: [(float(np.interp(t, c, [p[0] for p in w])), float(np.interp(t, c, [p[1] for p in w]))) for c in [np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(w), axis=0).T))]] for t in np.arange(0, c[-1] + .01, 2.)]
# 창덕궁·창경궁·종묘의 바깥담과 두 궁 사이의 담: 영희전 외벽처럼 흰 담에 기와지붕을 얹는다. 문 모델이 선 곳은 비운다
PW = json.load(open(HERE / 'palace_1908.json'))['담']; _t, _c = model('yonghuijeon_outer_wall'); print('영희전 외벽 높이', np.percentile(_t[:, 1], [1, 50, 99]).round(1))
_gate = [MultiPoint(it['xy'][::97]).convex_hull.buffer(.3) for it in items if it['name'] in ('돈화문', '홍화문', '선인문', '월근문', '종묘 정문', '남십자각', '북십자각', '창경궁 남십자각', '창경궁 북십자각')]
def parts(w):                                  # 문에서 끊는다
    out, cur = [], []
    for p in dense(w):
        if any(contains_xy(g, *p) for g in _gate):
            if len(cur) > 1: out.append(cur)
            cur = []
        else: cur.append(p)
    return out + ([cur] if len(cur) > 1 else [])
TILED = [q for w in [*F['garden'][:4], *PW.values()] for q in parts(w)]; BODY, EAVE, RIDGE = 3.3, .75, .6   # 담의 높이, 처마의 반폭, 지붕의 높이(m)
CAP = []
for w in TILED:
    w = np.array(w); d = np.gradient(w, axis=0); d /= np.hypot(*d.T)[:, None] + 1e-9; n = np.c_[-d[:, 1], d[:, 0]]; z = gaussian_filter(Z(w[:, 0], w[:, 1]), 1.2) + BODY - .1
    l, m, e = np.c_[w + n * EAVE, z - .25], np.c_[w, z + RIDGE], np.c_[w - n * EAVE, z - .25]
    for a, b in ((l, m), (m, e), (e, l)): CAP += [np.stack([a[:-1], b[:-1], b[1:]], 1), np.stack([a[:-1], b[1:], a[1:]], 1)]
join([strip(w, 1.5, 3.2, 2) for w in F['garden'][4:]] + [strip(w, 1.1, BODY, 2) for w in TILED] + [strip(dense(w), 1.0, 3.2, 2) for w in P.get('walls', [])], 'gardenwall'); print('기와 얹은 담', len(TILED), '토막', round(sum(np.hypot(*np.diff(np.array(w), axis=0).T).sum() for w in TILED)), 'm')

# ── 건물
N = {0: 'white', 1: 'roof', 2: 'dark', 3: 'pane'}; B = {k: [] for k in N}; rep = []
for it in items:
    if it['v'] is None: print('모형 밖', it['name']); continue
    z = float(zmap(np.array(it['v']))); up = 6.0 if it['name'] in ('혜화문', '흥인지문') else 0
    if it['id'] in DRAPE: z = 0.; zz = drape(it) + Z(*it['xy'].T)
    else: zz = it['z'] + z + up
    if it['id'] == 'yonghuijeon_inner_walls':     # 담에 붙은 수라간(5칸)은 건물이므로 한 높이로 놓는다
        q = it['xy']; k = (q[:, 0] > 46.8) & (q[:, 0] < 53.4) & (q[:, 1] > 249.4) & (q[:, 1] < 263.4); k = np.repeat(k.reshape(-1, 3).all(1), 3); zz[k] = it['z'][k] - it['z'][k].min() - .5 + float(np.median(Z(*q[k].T))); print('수라간 면', k.sum() // 3)
    if it['id'] not in DRAPE:                  # 둘레 터에 밀려 바닥 전체가 땅보다 낮아진 건물은 땅 위로 올린다
        q = it['xy'][::97]; lo = float((Z(*q.T) - z).min())
        if lo > .1: z += lo; zz = zz + lo; print('올린 건물', it['name'], round(lo, 2))
    if it['name'] == '궁궐 전각':                # 등고선의 단에 걸친 전각은 높은 쪽 땅에 맞춰 올리고, 낮은 쪽은 기단을 땅까지 내린다
        g_ = Z(*it['xy'][::7].T) - z; up_ = max(0., float(g_.max()) - .15); dn_ = max(0., up_ - float(g_.min()))
        if up_ > .3 or dn_ > .3: base_ = it['z'] < np.percentile(it['z'], 1) + .4; zz = zz + up_; zz[base_] -= dn_ + .3; z += up_; it['dn'] = dn_
    p = np.c_[it['xy'], zz].reshape(-1, 3, 3); c = it['c'].copy()
    nn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); nn /= np.linalg.norm(nn, axis=1)[:, None] + 1e-9
    m = c < 0; zc = p[:, :, 2].mean(1) - z; top = np.percentile(zc, 99); c[m] = np.where((np.abs(nn[m, 2]) > .28) & (zc[m] > .42 * top), 1, 0)
    for k in N: B[k].append(p[c == k])
    x0, y0 = it['xy'].min(0); x1, y1 = it['xy'].max(0); q = np.array([[x, y] for x in np.linspace(x0, x1, 6) for y in np.linspace(y0, y1, 6)]); q = q[contains_xy(MultiPoint(it['xy'][::97]).convex_hull, q)]
    if len(q) and it['id'] not in DRAPE: t = Z(*q.T) - z; t = np.where((t < 0) & (t > -it.get('dn', 0) - .3), 0, t); rep.append((round(float(t.max()), 2), round(float(t.min()), 2), it['name'], [round(float(v)) for v in it['xy'].mean(0)], round(float(np.hypot(x1 - x0, y1 - y0)))))
B[1] += CAP
for k, n in N.items(): q = np.concatenate(B[k]).reshape(-1, 3); ply('b_' + n, q, np.arange(len(q)).reshape(-1, 3))
rep.sort(); print('건물 바닥보다 땅이 가장 높은 곳', rep[-5:]); print('가장 낮은 곳', sorted(rep, key=lambda r: r[1])[:5])
foot = [[[round(float(v), 1) for v in q] for q in MultiPoint(it['xy'][::max(1, len(it['xy']) // 3000)]).convex_hull.buffer(1.5).exterior.coords] for it in items if it['v'] is not None and it['id'] not in DRAPE] + [[[round(float(v), 1) for v in q] for q in P_.exterior.coords] for P_ in HOSP.values()]
json.dump({'foot': foot, 'floor': FLOOR, 'hosp': {n: float(zmap(np.array(v))) for n, v in base.items()}, 'tram': [[(x, y, round(float(Z(x, y)), 2)) for x, y in w[::3]] for w in F['tram']], 'items': [(it['name'], it['id'], [round(float(q), 1) for q in it['xy'].mean(0)], round(float(zmap(np.array(it['v']))), 2)) for it in items if it['v'] is not None]}, open(HERE / 'data/scene_1903.json', 'w'), ensure_ascii=False)
np.savez_compressed(HERE / 'data/ground_grid.npz', z=(zmap(h) - dig).astype('f4'), gx=gx, gy=gy)
B2 = 9000; ply('table', [(-B2, -B2, FLOOR), (B2, -B2, FLOOR), (B2, B2 * 1.6, FLOOR), (-B2, B2 * 1.6, FLOOR)], [(0, 1, 2), (0, 2, 3)])   # 모형을 올려놓은 바닥
