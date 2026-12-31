"""지적원도의 집터 필지마다 초가나 기와집을 앉히고, 1903년 지도의 나무 기호 자리에 나무를 놓을 자리를 정한다.

- 자리: 1912～13년 지적원도에 지목이 「垈」로 적힌 필지에만 놓는다(data/lots_1912.json). 「垈」를 읽지 못한 곳에는 놓지 않는다. 연건동·원남동·동숭동은 앞서 놓은 집(viewer/data/houses_1913.json)을 쓴다. 지목이 「田」인 필지는 밭이므로 집을 놓지 않는다(data/fields_1912.npz).
- 1903년 지도에 인쇄된 길(roads_1903.py)·담·하천·궁궐·종묘·병원에는 처마 끝도 닿지 않게 한다. 다 놓은 뒤 집마다 다시 견주어 1채라도 걸리면 파일을 쓰지 않고 멈춘다.
- 기와집 비율: 1903·1906년 한성부 호적으로 센 값(김현진 2019·2022, 2025년 논문의 주 18·19에 다시 실림)을 구역에 나눠 썼다.
  평민 24.0 % · 상인 40.4 % · 관직 41.4 % · 농민 3.4 %. 구역 안에서는 넓은 필지부터 기와집으로 두었다(가정).
"""
import json, math, pathlib, sys
import numpy as np, cv2
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, Point
from shapely import contains_xy
from PIL import Image, ImageDraw
from terrain_1903 import X0, X1, Y0, Y1
_a, sys.argv = sys.argv, ['x', '.']
from parcels_1912 import world
sys.argv = _a
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parents[1]; rng = np.random.default_rng(1903)
F = json.load(open(HERE / 'data/features_1903.json')); SC = json.load(open(HERE / 'data/scene_1903.json')); G = np.load(HERE / 'data/ground_grid.npz')
Zg, gx, gy = G['z'], G['gx'], G['gy']; Z = lambda x, y: map_coordinates(Zg, [(np.atleast_1d(y) - gy[0]) / 2.5, (np.atleast_1d(x) - gx[0]) / 2.5], order=1, mode='nearest')
R = .5; W, H = int((X1 - X0) / R), int((Y1 - Y0) / R); px = lambda x, y: ((x - X0) / R, (Y1 - y) / R)

# ── 집을 앉히지 않는 곳
def layer(f): i = Image.new('L', (W, H)); f(ImageDraw.Draw(i)); return np.asarray(i) > 0
from roads_1903 import build as build_roads
road, line = build_roads()                                        # 1903년 지도에 인쇄된 길의 면과 선
hard = cv2.dilate((road | line).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0   # 길·선에서 0.5 m 안쪽까지 비운다
Dr = distance_transform_edt(~road) * R; _g = cv2.GaussianBlur(Dr.astype(np.float32), (0, 0), 5); GY_, GX_ = np.gradient(_g)
PAL = [(-850, -70), (-770, -95), (-640, -28), (-600, 5), (-560, -110), (-420, -138), (-330, -185), (-285, -255), (-196, -203), (-196, -80), (-220, 60), (-222, 250), (-205, 310), (-158, 380), (-122, 430), (-122, 480), (-205, 515), (-300, 640), (-400, 780), (-520, 960), (-700, 1000), (-880, 930), (-868, 560), (-840, 330), (-835, 180), (-845, 60)]
JM = [(-560, -112), (-420, -138), (-330, -185), (-285, -265), (-255, -410), (-215, -560), (-196, -620), (-215, -662), (-290, -708), (-430, -696), (-540, -602), (-600, -465), (-640, -360), (-670, -275), (-655, -230), (-628, -180)]
HOSP = [(-196, -60), (-182, -205), (-60, -200), (-28, -172), (-10, -120), (60, -30), (75, 60), (60, 175), (165, 190), (165, 330), (-105, 318), (-150, 130), (-190, 60)]
SGK = [(-355, 960), (-215, 960), (-190, 745), (-300, 700), (-380, 860)]     # 성균관
PAG = [(-1003, -745), (-985, -700), (-955, -697), (-920, -730), (-902, -775), (-915, -830), (-945, -850), (-1000, -790)]   # 탑골공원
JSJ = [(515, -143), (579, -131), (577, -174), (571, -196), (528, -200), (529, -188)]    # 장생전(1903년 지도에 이름과 담장이 있음). 건물은 placement_1903.json
KJS = [(303, 45), (350, 45), (352, -27), (305, -32)]                                    # 공업전습소 본관(1908)과 마당
park = layer(lambda q: [q.polygon([px(*p) for p in P], fill=1) for P in (PAL, JM, HOSP, SGK, PAG, JSJ, KJS)])
ban = layer(lambda q: [q.polygon([px(*p) for p in w], fill=1) for w in F['water']])
ban |= layer(lambda q: [q.line([px(*p) for p in w], fill=1, width=int(18 / R)) for w in F['wall']] + [q.line([px(*p) for p in w], fill=1, width=int(5 / R)) for w in F['garden']] + [q.line([px(*p) for p in w], fill=1, width=int(17 / R)) for w in F['tram']])
for n, i, (x, y), z in SC['items']: ban |= layer(lambda q: q.ellipse([*px(x - 9, y + 9), *px(x + 9, y - 9)], fill=1))
# 담으로 둘러싸인 두 궁과 종묘, 대보단의 안: 민가와 밭을 넣지 않는다
from shapely.geometry import LineString; from shapely.ops import unary_union
_w = [LineString(w).buffer(9) for w in [[(-812, -70), (-776, -67)], *F['garden'][:4], *json.load(open(HERE / 'palace_1908.json'))['담'].values()]]; _u = unary_union(_w)
RING = [Polygon(i) for g in getattr(_u, 'geoms', [_u]) for i in g.interiors if Polygon(i).area > 1500]; print('담으로 닫힌 터(m²)', [round(g.area) for g in RING])
park |= layer(lambda q: [q.polygon([px(*p) for p in g.buffer(9).exterior.coords], fill=1) for g in RING])
PWALL = list(json.load(open(HERE / 'palace_1908.json'))['담'].values()); ban |= layer(lambda q: [q.line([px(*p) for p in w], fill=1, width=int(6 / R)) for w in PWALL])   # 궁의 담
ban |= layer(lambda q: [q.ellipse([*px(x - 13, y + 13), *px(x + 13, y - 13)], fill=1) for x, y in ((-645, -685), (372, -415), (-734, -124), (757, -780))])   # 길 이름 글자와 다리의 획에 둘러싸여 구획처럼 읽히는 길
BLD = [np.array(q) for q in SC.get('foot', [])]                 # 이미 놓인 건물의 바닥
ban |= layer(lambda q: [q.polygon([px(*p) for p in P], fill=1) for P in BLD])
occ = ban | hard | park
inside = lambda P, x, y: bool(contains_xy(Polygon(P), x, y))

# ── 필지
DAT = json.load(open(HERE / 'data/parcels_1912.json')); lots, big = [], []
# 연건동·원남동·동숭동 도엽 12장은 scripts/build_houses_1913.py 가 「垈」 필지마다 놓아 둔 집을 그대로 쓴다(viewer/data/houses_1913.json)
OLD = json.load(open(ROOT / 'viewer/data/houses_1913.json'))['houses']; CELL = [(199500, 452800, 453400), (199750, 452600, 453400), (200000, 452800, 453400)]
COV = [Polygon([world(e, a), world(e + 250, a), world(e + 250, b), world(e, b)]) for e, a, b in CELL]; incov = lambda x, y: any(P.contains(Point(x, y)) for P in COV)
LP = np.array([q[:2] for q in json.load(open(HERE / 'data/lots_1912.json'))['집터']]); LT = cKDTree(LP); done_lp = np.zeros(len(LP), bool)   # 지목이 「垈」인 글자의 자리
def lot_in(P):
    b = P.bounds; Q = P.buffer(1.2); return [i for i in LT.query_ball_point(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), math.hypot(b[2] - b[0], b[3] - b[1]) / 2 + 2) if Q.contains(Point(*LP[i]))]
FP = np.array([q[:2] for q in json.load(open(HERE / 'data/fields_1912.json'))['밭']]); FT = cKDTree(FP); infield = np.zeros(len(FP), bool); fpoly = []   # 지목이 「田」인 글자의 자리
def field_in(P):                                                  # 이 칸에 든 「田」 글자
    b = P.bounds; c = [i for i in FT.query_ball_point(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), math.hypot(b[2] - b[0], b[3] - b[1]) / 2 + 1) if P.contains(Point(*FP[i]))]; return c
for s in DAT.values():
    for q in s['parcels']:
        P = Polygon([world(*p) for p in q['p']]).buffer(0)
        if P.is_empty or P.geom_type != 'Polygon': continue
        x, y = P.representative_point().coords[0]
        if not (X0 + 6 < x < X1 - 6 and Y0 + 6 < y < Y1 - 6): continue
        f_ = field_in(P)
        if f_: infield[f_] = True; fpoly.append(P); continue       # 밭에는 집을 놓지 않는다
        thin = P.buffer(-1.7).is_empty
        l_ = lot_in(P)
        if q['a'] >= 700: big.append((P, q['t']))
        if not l_ or thin or incov(x, y) or q['a'] >= 6000: continue   # 「垈」가 적혀 있지 않으면 집을 놓지 않는다
        if len(l_) > 1 and q['a'] >= 400: continue                 # 필지 선이 이어지지 않아 여러 필지가 한 칸이 된 곳은 글자마다 따로 놓는다
        done_lp[l_] = True; lots.append((P, q['a'], False))
lots.sort(key=lambda t: t[1]); C = np.array([P.centroid.coords[0] for P, *_ in lots]); T = cKDTree(C); keep = np.ones(len(lots), bool)
for a, b in sorted(T.query_pairs(6.)):                      # 이웃 도엽에 거듭 그려진 필지
    if keep[a] and keep[b] and lots[a][0].intersection(lots[b][0]).area > .4 * min(lots[a][0].area, lots[b][0].area): keep[b] = False
lots = [l for l, k in zip(lots, keep) if k]; n_lot = len(lots)
from shapely.strtree import STRtree
tr = STRtree([l[0] for l in lots]); used = np.zeros(len(LP), bool)
# 연지동 1번지(경신학교)와 136번지(미국 북장로회 선교부)의 큰 필지: 건물은 placement_1903.json 에 1922년 지도의 자리대로 놓았다
BIG = {(-819, -547): 2, (558, -73): 2, (601, -198): 2, (674, -417): 1, (627, -436): 2, (714, -370): 2, (722, -441): 2, (684, -254): 1, (686, -111): 1}   # 원도에서 확인한 큰 집터(뷰어 좌표): 저택의 수
MISSION = Polygon([(99, -232), (229, -263), (223, -387), (224, -488), (260, -622), (233, -720), (127, -720), (102, -586), (45, -542), (29, -450), (48, -337)]); lone = cKDTree(np.r_[LP, FP]).query(LP, 2)[0][:, 1]
for i in np.nonzero(~done_lp)[0]:                                  # 닫히지 않은 필지: 「垈」 글자의 자리에 1채
    x, y = LP[i]
    if not (X0 + 8 < x < X1 - 8 and Y0 + 8 < y < Y1 - 8) or incov(x, y) or (lone[i] > 18 and MISSION.contains(Point(x, y))) or len(tr.query(Point(x, y).buffer(2), predicate='intersects')) or FT.query(LP[i])[0] < 5 or any(used[k] for k in LT.query_ball_point(LP[i], 6)): continue
    used[i] = True; d = min(6., LT.query(LP[i], 2)[0][1] * .5 + 1); lots.append((Point(x, y).buffer(max(4.2, d), quad_segs=1), 70 + 60 * rng.random(), True))
n_seed = len(lots) - n_lot
# 밭: 닫힌 필지는 그 모양대로, 닫히지 않은 필지는 이웃 필지와의 가운데까지(등고선을 따라 긴 사각형, 크기는 추정)
field = layer(lambda q: [q.polygon([px(*p) for p in P.exterior.coords], fill=1) for P in fpoly])
houselot = layer(lambda q: [q.polygon([px(x, -z) for x, z in h['plan']], fill=1) for h in OLD] + [q.polygon([px(*p) for p in l[0].exterior.coords], fill=1) for l in lots[:n_lot]] + [q.polygon([px(*p) for p in l[0].buffer(2).exterior.coords], fill=1) for l in lots[n_lot:]])
yy, xx = np.mgrid[0:H:2, 0:W:2]; w_ = np.c_[X0 + xx.ravel() * R, Y1 - yy.ravel() * R]; rest = FP[~infield]
oth = np.array([l[0].centroid.coords[0] for l in lots] + [P.centroid.coords[0] for P in fpoly]); RT_ = cKDTree(rest); d1, i1 = RT_.query(w_, distance_upper_bound=46); d2 = cKDTree(oth).query(w_)[0]
Zs = cv2.GaussianBlur(Zg.astype(np.float32), (0, 0), 6); gr = np.array([[float(map_coordinates(q, [[(y - gy[0]) / 2.5], [(x - gx[0]) / 2.5]], order=1)[0]) for q in np.gradient(Zs)[::-1]] for x, y in rest]); gr /= np.maximum(np.hypot(*gr.T), 1e-6)[:, None]
gap = np.clip(cKDTree(np.r_[LP, FP]).query(rest, 2)[0][:, 1] * .62, 20, 46)                  # 둘레에 다른 필지의 글자가 멀리 있으면 그만큼 큰 밭이다
hu, hv = np.maximum(rng.uniform(20, 34, len(rest)), gap), np.maximum(rng.uniform(13, 21, len(rest)), gap * .8); ok_ = d1 < 46; q_ = np.zeros(len(w_), bool); v_ = w_[ok_] - rest[i1[ok_]]; g_ = gr[i1[ok_]]
q_[ok_] = (abs((v_ * g_).sum(1)) < hv[i1[ok_]]) & (abs(v_[:, 0] * -g_[:, 1] + v_[:, 1] * g_[:, 0]) < hu[i1[ok_]]) & (d1[ok_] < d2[ok_])
field |= cv2.resize(q_.reshape(yy.shape).astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0
wood = layer(lambda q: [q.ellipse([*px(x - 34, y + 34), *px(x + 34, y - 34)], fill=1) for x, y, t in json.load(open(HERE / 'data/trees_1903.json')) if t >= .6]); field &= ~wood   # 1903년 지도에 나무 기호가 있는 곳은 숲
field &= ~(ban | hard | park | houselot | layer(lambda q: [q.ellipse([*px(x - 9, y + 9), *px(x + 9, y - 9)], fill=1) for x, y in LP])); field = cv2.morphologyEx(field.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
k_, lb_, st_, _ = cv2.connectedComponentsWithStats(field, connectivity=4); field = (st_[:, 4] * R * R > 60)[lb_] & (lb_ > 0)
lab_ = np.zeros((H, W), np.uint16); near_ = np.zeros(len(w_), np.uint16); near_[ok_] = i1[ok_] + 1; lab_[:] = cv2.resize(near_.reshape(yy.shape), (W, H), interpolation=cv2.INTER_NEAREST)
im = Image.new('I', (W, H)); dr = ImageDraw.Draw(im); [dr.polygon([px(*p) for p in P.exterior.coords], fill=len(rest) + 1 + i, outline=0) for i, P in enumerate(fpoly)]; a_ = np.asarray(im); lab_[a_ > 0] = a_[a_ > 0]
np.savez_compressed(HERE / 'data/fields_1912.npz', label=lab_ * field); occ |= field      # 필지마다 번호를 붙여 둔다(밭이랑의 방향을 필지마다 정한다)
print('「田」 글자', len(FP), '닫힌 필지', len(fpoly), '밭 넓이', int(field.sum() * R * R), 'm2')
print('「垈」 글자', len(LP), '닫힌 필지', n_lot, '글자 자리', n_seed)

# ── 구역마다 기와집 비율
CAL = json.load(open(HERE / 'data/tile_cal.json')) if (HERE / 'data/tile_cal.json').exists() else {}   # 길에 걸려 빠지는 집을 감안한 보정
def zone(x, y):
    if x > 905 or (x > 700 and y > 900): return '성 밖', .034
    if y < -775: return '종로·청계천(상인)', .404
    if x < -560 and y > -775: return '북촌·종로 북쪽(관직)', .414
    return '동부(평민)', .240
Zn = [zone(*l[0].centroid.coords[0]) for l in lots]; ar = np.array([l[1] for l in lots]); tile = np.zeros(len(lots), bool)
for z in {q[0] for q in Zn}:
    I = np.array([i for i, q in enumerate(Zn) if q[0] == z]); k = round(len(I) * Zn[I[0]][1] * CAL.get(z, 1)); sc = np.log(ar[I]) + rng.normal(0, .55, len(I)); tile[I[np.argsort(-sc)[:k]]] = True

# ── 집 모양은 갖고 있는 초가·기와집 모델. (모델 번호, 앞면 폭, 깊이, 앞이 +z 인가)
KIND = {'ci': (0, 9.0, 5.4), 'cL': (1, 8.3, 9.9), 'cL2': (5, 11., 9.9), 'gi': (3, 9.0, 6.6), 'gL': (4, 8.9, 11.4), 'gU': (8, 11.4, 11.4)}
LD = [np.array(w) for w in (json.loads(json.dumps(F['tram'])))]
out, stat = [], {}; occ2 = occ.copy(); hs = np.zeros_like(occ)
def rect(x, y, w, d, a):
    c, s = math.cos(a), math.sin(a); return [(x + c * u - s * v, y + s * u + c * v) for u, v in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
def free(P, m, lim):
    q = [px(*p) for p in P]; x0, y0 = int(min(p[0] for p in q)) - 1, int(min(p[1] for p in q)) - 1; x1, y1 = int(max(p[0] for p in q)) + 2, int(max(p[1] for p in q)) + 2
    if x0 < 0 or y0 < 0 or x1 >= W or y1 >= H: return None
    i = Image.new('L', (x1 - x0, y1 - y0)); ImageDraw.Draw(i).polygon([(a - x0, b - y0) for a, b in q], fill=1); k = np.asarray(i) > 0; s = np.s_[y0:y1, x0:x1]
    return (s, k) if (m[s] & k).sum() <= lim * k.sum() else None
def put(kind, x, y, a, sx, sz, zn):
    i, w, d = KIND[kind]; P = rect(x, y, w * sx, d * sz, a); h = free(P, occ2, 0)
    if h is None: return False
    s, k = h; occ2[s] |= k; hs[s] |= k; q = np.array(P); z = Z(*q.T); out.append([i, round(x, 2), round(y, 2), round(float(.35 * z.max() + .65 * z.mean()) - .1, 2), round(a, 4), round(sx, 3), round(sz, 3), kind])
    v = stat.setdefault(zn, [0, 0]); v[kind[0] == 'g'] += 1; return True
n13 = 0
for h in OLD:                                                      # 지난번에 놓은 집
    P = Polygon([(x, -z) for x, z in h['plan']]); q = np.array(P.minimum_rotated_rectangle.exterior.coords)[:4]; e = [q[1] - q[0], q[2] - q[1]]; L = [np.hypot(*v) for v in e]; k = int(L[1] > L[0]); th = math.atan2(*(e[k][::-1]))
    while th > math.pi / 2: th -= math.pi
    while th <= -math.pi / 2: th += math.pi
    g = h['kind'] != 'choga'; t = {'ilja': 'gi' if g else 'ci', 'digeut': 'gU' if g else 'cL2'}.get(h['planKind'], 'gL' if g else 'cL'); _, w, d = KIND[t]; sx, sz = float(np.clip(L[k] / w, .55, 1.3)), float(np.clip(L[1 - k] / d, .55, 1.3)); x, y = P.centroid.coords[0]
    if not (X0 + 8 < x < X1 - 8 and Y0 + 8 < y < Y1 - 8): continue
    for c in [(x, y)] + [(x + m * math.cos(a), y + m * math.sin(a)) for m in (1.5, 3, 4.5, 6) for a in np.arange(0, 6.28, .785)]:
        if put(t, *c, th, sx, sz, zone(x, y)[0]): n13 += 1; break
print('지난번에 놓은 집', len(OLD), '가운데 넣은 집', n13)
order = np.argsort(-ar)
# ── 큰 한옥 저택: 지목이 「垈」뿐인 넓은 필지. 안채·사랑채·행랑채를 마당 둘레에 놓는다. 채의 수와 배치는 추정이다
CPT = [('gU', 0, 13, 1.12, 1.1, 0), ('gL', -17, -1, 1.1, 1., 0), ('gi', 16, 0, 1.15, 1., 1), ('gi', -8, -16, 1.18, .9, 0), ('gi', 5, -16, 1.18, .9, 0), ('ci', 18, 14, .9, .9, 0)]
mans = []
def mansion(x, y, reach):
    u, v = (int(t) for t in px(x, y)); a = 0.
    if Dr[v, u] < 90: a = math.atan2(-GY_[v, u], GX_[v, u]) + math.pi / 2; a = (a + math.pi / 4) % (math.pi / 2) - math.pi / 4
    best = None
    for q in np.arange(0, reach, 4.):
        for t in np.arange(0, 6.28, .52 if q else 7):
            cx, cy = x + q * math.cos(t), y + q * math.sin(t); c, s = math.cos(a), math.sin(a)
            if any(math.hypot(cx - m[0], cy - m[1]) < 48 for m in mans): continue
            H_ = rect(cx, cy, 46, 44, a); z = Z(*np.array(H_).T); w = free(H_, occ2, .06)
            if w is None: continue
            k = np.ptp(z) * 3 + q * .35 + Dr[int(px(cx, cy)[1]), int(px(cx, cy)[0])] * .12     # 평평하고 길에 가까운 쪽
            if best is None or k < best[0]: best = (k, cx, cy)
    if best is None: return False
    _, cx, cy = best; c, s = math.cos(a), math.sin(a); n = 0
    for k, dx, dy, sx, sz, tn in CPT:
        n += put(k, cx + c * dx - s * dy, cy + s * dx + c * dy, a + tn * math.pi / 2, sx, sz, zone(cx, cy)[0])
    mans.append((cx, cy, a, n)); return True
for (x, y), k in BIG.items():
    for _ in range(k): mansion(x, y, 52)
for i in range(len(lots)):                                         # 닫힌 필지 가운데 700 m² 가 넘는 것
    if lots[i][1] >= 700 and not lots[i][2]: c_ = lots[i][0].representative_point(); mansion(c_.x, c_.y, 12)
print('저택', len(mans), '채의 수', sum(m[3] for m in mans))
for x, y, a_ in json.load(open(HERE / 'placement_1903.json'))['estimated_houses']: put('gL', x, y, math.radians(a_), 1.05, 1., zone(x, y)[0]) or put('gi', x, y, math.radians(a_), 1., 1., zone(x, y)[0])   # 연지동
moved = 0; left = []
for i in order:
    P, a, seed = lots[i]; g_ = tile[i]; zn = Zn[i][0]; x, y = P.centroid.coords[0]
    if seed:
        nb = tr.nearest(Point(x, y)); q = lots[nb][0]
    else: q = P
    r = np.array(q.minimum_rotated_rectangle.exterior.coords)[:4]; e = [r[1] - r[0], r[2] - r[1]]; L = [np.hypot(*v) for v in e]; k = int(L[1] > L[0]); u = e[k] / L[k]; long, wide = (L[k], L[1 - k]) if not seed else (10.5, 9.)
    th = math.atan2(u[1], u[0])
    while th > math.pi / 2: th -= math.pi                   # 앞(마당 쪽)이 남쪽을 보게
    while th <= -math.pi / 2: th += math.pi
    if abs(th) > math.radians(62) and rng.random() < .6: th += -math.pi / 2 if th > 0 else math.pi / 2; long, wide = wide, long
    u_, v_ = (int(t) for t in px(x, y)); u_, v_ = min(max(u_, 0), W - 1), min(max(v_, 0), H - 1)
    if Dr[v_, u_] < 17:                                      # 길에서 17 m 안의 집은 그 길에 나란히 놓는다
        q = math.atan2(-GY_[v_, u_], GX_[v_, u_]) + math.pi / 2; q = (q - th + math.pi / 4) % (math.pi / 2) - math.pi / 4 + th; th = q
        while th > math.pi / 2: th -= math.pi
        while th <= -math.pi / 2: th += math.pi
    th += rng.normal(0, .02); jit = lambda m: rng.uniform(1 - m, 1 + m)
    if a < 48: t = 'gi' if g_ else 'ci'
    elif a < 105: t = ('gL' if rng.random() < .5 else 'gi') if g_ else ('cL' if rng.random() < .4 else 'ci')
    elif a < 220: t = ('gU' if rng.random() < .45 else 'gL') if g_ else ('cL2' if rng.random() < .5 else 'cL')
    else: t = 'gU' if g_ else 'cL2'
    if any(math.hypot(x - m[0], y - m[1]) < 26 for m in mans): continue   # 저택이 들어선 필지
    done = False
    for tt in (t, 'gi' if g_ else 'ci', 'gi' if g_ else 'ci'):
        _, w, d = KIND[tt]; sx = np.clip(.88 * long / w, .55, 1.18) * jit(.05); sz = np.clip(.8 * wide / d, .62, 1.12) * jit(.05)
        if done is None: sx, sz = max(.5, sx * .75), max(.58, sz * .8)
        n = np.array([-math.sin(th), math.cos(th)]); s = max(0, (wide - d * sz) / 2 - .4) * .8
        w_, d_ = w * sx, d * sz; cand = [(x + n[0] * s, y + n[1] * s), (x, y)] + [(x + q * math.cos(t), y + q * math.sin(t)) for q in ((1.5, 3, 4.5, 6, 7.5) if not seed or LT.query((x, y), 2)[0][1] < 20 else (2, 4, 6, 8, 10, 12, 14)) for t in np.arange(0, 6.28, .785)]
        for c in cand:                                       # 길에 걸리면 7.5 m 안에서 비켜 앉힌다
            if put(tt, *c, th, float(sx), float(sz), zn): done = True; break
        if done: break
        done = None if tt != t else False
    if not done: left.append((i, x, y, th, g_, zn, a))
    if done and a > 300:                                     # 넓은 집터에는 딸린 채를 더 둔다
        for _ in range(int(min(3, a // 220) if a < 700 else min(9, a // 330))):
            for _ in range(6):
                b = P.bounds; p = (rng.uniform(b[0], b[2]), rng.uniform(b[1], b[3]))
                if P.buffer(-3).contains(Point(*p)) and put('gi' if g_ else 'ci', *p, th + rng.choice([0, math.pi / 2]), .8 * jit(.1), .85, zn): break

# ── 지적원도와 1903년 지도는 길의 자리가 10～20 m 다르다. 1903년 지도의 길에 걸린 「垈」 필지는 26 m 안의 가장 가까운 구획 안으로 옮겨 놓는다
for i, x, y, th, g_, zn, a in left:
    done = False
    for q in np.arange(5, 27, 1.5):
        for t in rng.permutation(np.arange(0, 6.28, min(.5, 2.2 / q))):
            cx, cy = x + q * math.cos(t), y + q * math.sin(t); u, v = (int(k) for k in px(cx, cy))
            if not (4 < u < W - 5 and 4 < v < H - 5) or occ2[v, u]: continue
            b = th
            if Dr[v, u] < 17: b = math.atan2(-GY_[v, u], GX_[v, u]) + math.pi / 2; b = (b + math.pi / 2) % math.pi - math.pi / 2
            for sx, sz in ((.86, .95), (.62, .85)) if a > 60 else ((.62, .85),):
                if put('gi' if g_ else 'ci', cx, cy, b + rng.normal(0, .02), sx * rng.uniform(.95, 1.05), sz * rng.uniform(.95, 1.05), zn): done = True; break
            if done: break
        if done: break
    moved += done
print('길에 걸려 가까운 구획으로 옮겨 놓은 집', moved, '/', len(left))
# ── 까닭 없이 남은 빈 곳: 성 안의 평평한 구획에서 집·밭·길·건물과 멀리 떨어진 곳은 집으로 추정해 채운다
HILL = [(585, 260), (590, 60), (560, 20), (610, -40), (655, -100), (640, -170), (700, -260), (740, -380), (790, -470), (800, -600), (850, -700), (930, -760), (1130, -800), (1130, 1300), (440, 1300), (440, 1000), (560, 900), (600, 500)]   # 낙산 비탈
ARMY = [[(-965, -75), (-855, -80), (-850, -215), (-960, -215)], [(-1080, 130), (-1000, 130), (-965, -40), (-1080, -45)], [(-110, -570), (-5, -570), (60, -800), (-110, -810)]]   # 병영
# 지적원도에 아주 큰 필지 1개로만 적힌 비탈과 나라 땅: 집을 지어 넣지 않고 나무만 드문드문 둔다
GREEN = {'함춘원 쪽 병원 땅': [(-185, 330), (-185, -60), (60, -70), (110, -60), (185, 20), (190, 215), (165, 215), (165, 330)], '혜화동 비탈': [(262, 640), (240, 790), (330, 900), (400, 985), (640, 1000), (640, 480), (470, 480), (400, 560)],
         '성균관 서쪽 언덕': [(-600, 1300), (-600, 760), (-330, 560), (-250, 640), (-420, 880), (-180, 1080), (-130, 1300)], '응봉 자락': [(-1080, 1300), (-1080, 790), (-600, 790), (-600, 1300)], '계동·원서동 사이 언덕': [(-1010, 800), (-1015, 130), (-900, 130), (-895, 800)]}
CAMP = [[(570, -985), (800, -985), (800, -1190), (570, -1190)], [(800, -870), (1130, -870), (1130, -1190), (800, -1190)], [(-1080, -130), (-985, -118), (-985, -225), (-1010, -240), (-1000, -340), (-1080, -355)]]   # 훈련원 터, 성 밖, 운현궁
ASK = [[(345, -22), (520, -22), (560, 0), (560, 75), (450, 80), (345, 70)], [(314, -563), (373, -563), (373, -657), (314, -657)]]   # 동숭동 199번지(본관 둘레 빼고)와 효제동 290번지: 1908년에 있던 건물을 확인하지 못해 집으로 추정한다
ask = layer(lambda q: [q.polygon([px(*p) for p in P], fill=1) for P in ASK]); green = layer(lambda q: [q.polygon([px(*p) for p in P], fill=1) for P in [*GREEN.values(), [tuple(p) for p in np.array(MISSION.exterior.coords)]]])
far_ = np.ones((H // 4, W // 4), np.uint8)
for x, y in LP:
    u, v = px(x, y)
    if 0 <= u < W and 0 <= v < H: far_[min(int(v) // 4, H // 4 - 1), min(int(u) // 4, W // 4 - 1)] = 0
far_ = cv2.resize((distance_transform_edt(far_) * 2 > 48).astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0   # 「垈」 글자에서 48 m 넘게 떨어진 곳에는 채우지 않는다
why = green | (far_ & ~ask) | layer(lambda q: [q.polygon([px(*p) for p in P], fill=1) for P in CAMP]) | ban | park | wood | layer(lambda q: [q.polygon([px(*p) for p in P], fill=1) for P in [HILL, [tuple(p) for p in np.array(MISSION.exterior.coords)]] + ARMY])
gz = np.gradient(cv2.GaussianBlur(Zg.astype(np.float32), (0, 0), 4), 2.5); slope = cv2.resize(np.hypot(*gz)[::-1].copy(), (W, H)); out0 = len(out); fill_n = 0
for _ in range(6):
    used_ = field | hs | ban | park; dist = distance_transform_edt(~used_) * R; ok_f = (dist > 11) & (Dr > 6) & ~why & (slope < .16)
    vv, uu = np.nonzero(ok_f[::6, ::6]); k = rng.permutation(len(vv)); sel = []
    for j in k:
        x, y = X0 + uu[j] * 6 * R, Y1 - vv[j] * 6 * R
        if y < -1150 or any((x - a) ** 2 + (y - b) ** 2 < 19 ** 2 for a, b in sel): continue
        sel.append((x, y))
    for x, y in sel:
        u, v = (int(t) for t in px(x, y)); b = math.atan2(-GY_[v, u], GX_[v, u]) + math.pi / 2; b = (b + math.pi / 2) % math.pi - math.pi / 2 if Dr[v, u] < 45 else rng.normal(0, .15)
        zn, p_ = zone(x, y); t = ('gL' if rng.random() < .4 else 'gi') if rng.random() < p_ else ('cL' if rng.random() < .45 else 'ci'); fill_n += put(t, x, y, b, rng.uniform(.85, 1.1), rng.uniform(.85, 1.05), zn)
print('빈 곳을 추정으로 채운 집', fill_n)

# ── 나무: 1903년 지도의 나무 기호 둘레 숲, 집 뒤뜰, 필지가 넓은 밭의 가장자리
T3 = np.array(json.load(open(HERE / 'data/trees_1903.json'))); kd = cKDTree(T3[:, :2]); trees = []
sym = [p for p in T3 if p[2] >= .6 and len(kd.query_ball_point(p[:2], 21)) == 1]
nogo = ban | hard | hs | layer(lambda q: [q.line([px(*p) for p in w], fill=1, width=int(12 / R)) for w in F['wall']])
near = distance_transform_edt(~nogo) * R
def tree(x, y, kind, s, room=2.2):
    u, v = (int(t) for t in px(x, y))
    if 2 < u < W - 3 and 2 < v < H - 3 and near[v, u] > room: trees.append([round(x, 1), round(y, 1), round(float(Z(x, y)[0]), 2), kind, round(s, 2)]); return True
bare = {'hosp': Polygon([(-72, -45), (75, -45), (75, 165), (-72, 165)])}
for x, y, _ in sym:
    if bare['hosp'].buffer(10).contains(Point(x, y)): continue
    m = rng.integers(20, 32)
    for _ in range(m):
        r_, t = 46 * math.sqrt(rng.random()), rng.uniform(0, 2 * math.pi); tree(x + r_ * math.cos(t), y + r_ * math.sin(t), 0 if rng.random() < .8 else 1, rng.uniform(.75, 1.35))
n_sym = len(trees)
for _ in range(60):                                          # 탑골공원
    x, y = rng.uniform(-1003, -902), rng.uniform(-850, -697)
    if Polygon(PAG).contains(Point(x, y)): tree(x, y, 1, rng.uniform(.8, 1.2))
for h in out:
    if rng.random() < .16:
        n = 7.5 * h[6]; tree(h[1] - math.sin(h[4]) * n + rng.uniform(-4, 4), h[2] + math.cos(h[4]) * n, 1, rng.uniform(.6, 1.05), 1.2)
for P, t in big:
    if t < .3: continue
    L = P.exterior.length
    for s in np.arange(rng.uniform(0, 30), L, 46):
        if rng.random() < .5: p = P.exterior.interpolate(s); tree(p.x + rng.uniform(-3, 3), p.y + rng.uniform(-3, 3), 1, rng.uniform(.6, 1.1))
bad = 0
for h in out:                                                # 놓은 집을 처마 크기로 다시 견준다
    k, w, d = KIND[h[7]]; q = [px(*p) for p in rect(h[1], h[2], w * h[5], d * h[6], h[4])]; x0, y0 = int(min(p[0] for p in q)) - 1, int(min(p[1] for p in q)) - 1; x1, y1 = int(max(p[0] for p in q)) + 2, int(max(p[1] for p in q)) + 2
    i = Image.new('L', (x1 - x0, y1 - y0)); ImageDraw.Draw(i).polygon([(a - x0, b - y0) for a, b in q], fill=1); bad += bool(((road | line)[y0:y1, x0:x1] & (np.asarray(i) > 0)).any())
if bad: sys.exit(f'길이나 구획 선에 걸린 집이 {bad}채다. 파일을 쓰지 않았다')
print('길이나 구획 선에 걸린 집 0 /', len(out))
gy_, gx_ = np.nonzero(green[::8, ::8])
for j in rng.permutation(len(gy_))[:len(gy_) * 16 // 420]: tree(X0 + gx_[j] * 8 * R + rng.uniform(-2, 2), Y1 - gy_[j] * 8 * R + rng.uniform(-2, 2), 0 if rng.random() < .7 else 1, rng.uniform(.7, 1.25), 3)   # 비탈과 넓은 뜰의 나무: 420 m² 에 1그루
for x, y, a, n in mans:                                        # 저택의 뒤뜰
    for _ in range(9): t, q = rng.uniform(0, 6.28), rng.uniform(22, 36); tree(x + q * math.cos(t), y + q * math.sin(t), 1, rng.uniform(.8, 1.2))
json.dump({'추정': {'저택': [[round(float(v), 1) for v in m[:3]] for m in mans], '빈 곳을 채운 집': [out0, out0 + fill_n]}, 'houses': out, 'trees': trees}, open(HERE / 'data/houses_1912.json', 'w'))
RT = {'성 밖': .034, '종로·청계천(상인)': .404, '북촌·종로 북쪽(관직)': .414, '동부(평민)': .240}
json.dump({k: CAL.get(k, 1) * RT[k] / max(v[1] / sum(v), .01) for k, v in stat.items()}, open(HERE / 'data/tile_cal.json', 'w'))
tot = sum(sum(v) for v in stat.values()); print('집', len(out), {k: (sum(v), '기와 %.1f%%' % (100 * v[1] / sum(v))) for k, v in stat.items()}, '전체 기와 %.1f%%' % (100 * sum(v[1] for v in stat.values()) / tot))
print('나무 기호', len(sym), '숲 나무', n_sym, '나무 모두', len(trees))
i = Image.open(ROOT / 'out/intro_1903/map1903.png').convert('RGB'); m_ = Image.fromarray((field * 130).astype(np.uint8)).resize((int(W * R / .8), int(H * R / .8))); i.paste((90, 170, 60), (int((X0 + 1300) / .8), int((1500 - Y1) / .8)), m_); d = ImageDraw.Draw(i); q = lambda x, y: ((x + 1300) / .8, (1500 - y) / .8)
for h in out: k, w, dd = KIND[h[7]]; d.polygon([q(*p) for p in rect(h[1], h[2], w * h[5] * .9, dd * h[6] * .9, h[4])], fill=(60, 60, 70) if h[7][0] == 'g' else (205, 150, 60))
for x, y, z, k, s in trees: u, v = q(x, y); d.ellipse((u - 3, v - 3, u + 3, v + 3), fill=(30, 130, 50) if k == 0 else (120, 180, 60))
i.crop((250, 230, 3080, 3370)).resize((1700, 1886), Image.LANCZOS).save(ROOT / 'out/intro_1903/ov_h.png')
