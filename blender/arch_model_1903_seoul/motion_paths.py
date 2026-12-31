"""첫 페이지 광역 화면에서 사람·인력거가 다니는 길과 굴뚝 연기의 자리를 뽑아 viewer/intro/walkers.js 의 WIDE 줄에 적는다.
길은 1903년 지도에서 읽은 길(data/roads_1903.npz) 안으로만 지난다. 건물이 선 땅과 화면에서 건물 뒤에 가려지는 땅은 빼고, 지점마다 좌우로 다닐 수 있는 폭을 함께 적는다. 연기는 놓은 집(data/houses_1912.json) 가운데서 고른다.
사용법: <venv>/bin/python blender/arch_model_1903_seoul/motion_paths.py [겹친 그림.png]"""
import json, pathlib, re, sys
import cv2, numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter1d, minimum_filter1d
from skimage.graph import route_through_array
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
X0, Y1, R = -1080, 1300, .5
r = np.load(HERE / 'data/roads_1903.npz'); sh = r['shape'].tolist()[:2]
U = lambda k: np.unpackbits(r[k])[:sh[0] * sh[1]].reshape(sh)
road, line = U('road'), U('line')
G = np.load(HERE / 'data/ground_grid.npz'); gz, gx, gy = G['z'], G['gx'], G['gy']
def Z(x, y): return float(gz[int(np.clip(np.searchsorted(gy, y), 0, len(gy) - 1)), int(np.clip(np.searchsorted(gx, x), 0, len(gx) - 1))])
VIEW = np.array([.309, .951])   # 화면에서 멀어지는 방향. 건물 뒤로 큰 건물은 9 m, 집은 5 m 가 가려진다
def bld(hide=1):
    m = np.zeros((sh[0] // S, sh[1] // S), np.uint8); q = lambda P: np.round(np.c_[(P[:, 0] - X0) / R / S, (Y1 - P[:, 1]) / R / S]).astype(np.int32)
    polys = [(9, np.array(f if not isinstance(f, dict) else f['p'], float)) for f in json.load(open(HERE / 'data/scene_1903.json'))['foot']]
    for h in json.load(open(HERE / 'data/houses_1912.json'))['houses']:
        a = np.array(h[1:3]); polys.append((5, a + np.array([[-4, -4], [4, -4], [4, 4], [-4, 4]])))
    for k, P in polys:
        P = P.reshape(-1, 2)
        if np.ptp(P, axis=0).max() > 150 and cv2.contourArea(P.astype('f4')) > 9000: continue   # 구역 테두리
        cv2.fillConvexPoly(m, cv2.convexHull(np.r_[q(P), q(P + VIEW * k * hide)]), 1)
    return m
S = 4; free = cv2.resize(((road > 0) & (line == 0)).astype(np.uint8), (sh[1] // S, sh[0] // S), interpolation=cv2.INTER_AREA) > 0
water = np.zeros(free.shape, np.uint8)
for w in json.load(open(HERE / 'data/features_1903.json'))['water']: cv2.fillPoly(water, [np.round([((x - X0) / R / S, (Y1 - y) / R / S) for x, y in w]).astype(np.int32)], 1)
water = cv2.dilate(water, np.ones((3, 3), np.uint8)) > 0; free = free & ~water
road_ = free & (bld(0) == 0); free = free & (bld() == 0)   # road_: 건물이 서지 않은 길, free: 그 가운데 화면에서 가려지지 않는 곳
d = distance_transform_edt(road_) * R * S; cost = np.where(road_, 1 + 12 / (1 + d) ** 1.5 + 3 * ~free, 400.) + water * 4000.
px = lambda x, y: (int(np.clip((Y1 - y) / R / S, 0, free.shape[0] - 1)), int(np.clip((x - X0) / R / S, 0, free.shape[1] - 1)))
ROUTES = {   # 이름: (지나는 점들, 길 옆으로 벌어지는 폭 m, 사람 수, 인력거 수)
    '종로': ([(-932, -876), (-840, -874), (-300, -858), (330, -812), (900, -805)], 7, 46, 9),
    '돈화문 앞길': ([(-792, -100), (-700, -500), (-640, -870)], 6, 20, 4),
    '창경궁 앞길': ([(-105, -830), (-112, -600), (-165, -220), (-216, 300), (200, 590), (435, 1010)], 4, 34, 6),
    '종묘 앞길': ([(-371, -715), (-341, -856)], 4, 7, 1),
    '대학천 길': ([(210, 580), (264, 340), (318, 240), (364, -30), (400, -310), (424, -500), (436, -800)], 4, 26, 4),
    '성균관 동쪽 길': ([(172, 790), (75, 1080)], 2.5, 7, 0),
    '청계천 가는 길': ([(-100, -880), (-84, -1050)], 3, 7, 1),
    '동대문 안 남쪽 길': ([(644, -830), (676, -935)], 3, 4, 0),
    '동소문 밖': ([(440, 1035), (620, 1172), (800, 1262)], 2.5, 8, 1)}
if __name__ == '__main__':
    out, vis = [], cv2.cvtColor(np.where(free, 255, np.where(bld() > 0, 110, 170)).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    for n, (pts, half, folk, cart) in ROUTES.items():
        path = []
        for a, b in zip(pts, pts[1:]): path += route_through_array(cost, px(*a), px(*b), fully_connected=True, geometric=True)[0]
        q = np.array(path, float); off = 1 - np.mean([road_[int(v), int(u)] for v, u in q])
        xy = np.c_[X0 + (q[:, 1] + .5) * R * S, Y1 - (q[:, 0] + .5) * R * S]; xy = np.c_[gaussian_filter1d(xy[:, 0], 5, mode='nearest'), gaussian_filter1d(xy[:, 1], 5, mode='nearest')]
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]; t = np.linspace(0, s[-1], max(3, int(s[-1] / 9))); P = np.c_[np.interp(t, s, xy[:, 0]), np.interp(t, s, xy[:, 1])]
        u = np.gradient(P, axis=0); u /= np.hypot(*u.T)[:, None] + 1e-9; side = np.c_[-u[:, 1], u[:, 0]]
        def room(sg):
            o = np.zeros(len(P))
            for i, (a, b) in enumerate(zip(P, side)):
                k = 0
                while k < half and free[px(*(a + b * sg * (k + 2.5)))]: k += .5
                o[i] = k
            return np.where([free[px(*a)] for a in P], minimum_filter1d(o, 3), -9)   # -9: 건물에 가려 보이지 않는 지점
        L_, R_ = room(1), room(-1); bad = sum(not free[px(*a)] for a in P)
        out.append(dict(p=[[round(x), round(y), round(Z(x, y), 1), round(a, 1), round(b, 1)] for (x, y), a, b in zip(P, L_, R_)], f=folk, c=cart)); print('   지점', len(P), '가려지는 지점', bad, '폭 가운데값', np.median(L_ + R_))
        cv2.polylines(vis, [np.array([px(*p)[::-1] for p in P])], False, (0, 0, 230), 3); print(n, round(s[-1]), 'm, 길 밖', f'{off:.1%}')
    # 화면과 같은 계산으로 사람이 놓일 수 있는 모든 곳을 1 m 마다 확인한다. 1곳이라도 물이나 지붕에 걸리면 적지 않고 멈춘다
    B0, BH = bld(0) > 0, bld() > 0
    for turn in range(8):      # 걸린 곳은 그 지점의 폭을 줄이고, 길 가운데가 걸리면 그 지점에서는 보이지 않게 한 뒤 다시 확인한다
        wet = top = hid = n_ = 0
        for o in out:
            Q = o['p']; A = np.array(Q); D_ = np.r_[0, np.cumsum(np.hypot(*np.diff(A[:, :2], axis=0).T))]
            for t in np.arange(0, D_[-1], 1.):
                i = min(max(np.searchsorted(D_, t), 1), len(Q) - 1); f_ = (t - D_[i - 1]) / (D_[i] - D_[i - 1]); a, b = A[i - 1], A[i]; x, y, _, l, r_ = a + (b - a) * f_; u = (b - a)[:2] / np.hypot(*(b - a)[:2])
                if min(l, r_) <= -.2: continue
                for sd in np.linspace(-1, 1, 9):
                    k = sd * max(0, l if sd > 0 else r_); v, c = px(x - u[1] * k, y + u[0] * k); n_ += 1; w_, t_ = water[v, c], B0[v, c]; wet += w_; top += t_; hid += BH[v, c]
                    if w_ or t_:
                        for j in (i - 1, i):
                            e = 3 if sd > 0 else 4
                            if abs(k) < .3: Q[j][3] = Q[j][4] = -9
                            elif Q[j][e] > 0: Q[j][e] = max(0, Q[j][e] - 1)
        print('확인', turn + 1, '번째', n_, '곳: 물 위', wet, '지붕 위', top, '건물 뒤에 가려질 땅', hid)
        if not wet and not top: break
    else: sys.exit('걸린 곳이 있어 적지 않는다')
    H = json.load(open(HERE / 'data/houses_1912.json'))['houses']; rng = np.random.default_rng(8); k = rng.permutation(len(H)); sm = []
    for j in k:
        x, y = H[j][1:3]
        if y < -1120 or any((x - a) ** 2 + (y - b) ** 2 < 105 ** 2 for a, b, _ in sm): continue
        sm.append([round(x), round(y), round(Z(x, y) + 5, 1)]); cv2.circle(vis, px(x, y)[::-1], 5, (220, 120, 0), -1)
    print('연기 나는 집', len(sm)); J = json.dumps(dict(roads=out, smoke=sm), separators=(',', ':'))
    f = ROOT / 'viewer/intro/walkers.js'; js = f.read_text(); ln = '  const WIDE = ' + J + ';   // motion_paths.py 가 적는다'
    js = re.sub(r'(?m)^  const WIDE = .*$', lambda _: ln, js) if '  const WIDE = ' in js else js.replace("  const clamp = (v, a = 0, b = 1)", ln + "\n\n  const clamp = (v, a = 0, b = 1)", 1)
    f.write_text(js); print('적음', len(J), '글자')
    if len(sys.argv) > 1: cv2.imwrite(sys.argv[1], vis)
