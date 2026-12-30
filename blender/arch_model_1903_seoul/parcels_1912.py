"""지적원도 도엽에서 필지를 뽑는다. 도곽 네 모서리를 찾아 좌표에 얹고, 필지 선으로 막힌 칸을 필지로 읽는다.
사용법: parcels_1912.py <도엽 폴더> → data/parcels_1912.json"""
import json, pathlib, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, cv2
from cadastre_sheets import S
HERE = pathlib.Path(__file__).parent; DIR = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
P = 12                                    # 바로 편 그림의 1 m당 화소
# 옛 중부원점 → 뷰어 좌표. 앞서 맞춘 1913년 지적원도 지도의 식(viewer/data/houses_1913.json 의 placement)
K = json.load(open(HERE.parents[1] / 'viewer/data/houses_1913.json'))['placement']
DEBUG = len(sys.argv) > 2; SEED = {}
def world(E, N):
    u, v = (E - 199500) * 20, (453400 - N) * 20; a, b, tx, ty = K
    return a * u - b * v + tx, -(b * u + a * v + ty)

def frame(g, dpi):
    """도곽 모서리 4점. 가로 세로로 길게 이어진 가는 선 가운데 간격이 250:200 인 것을 고른다."""
    h, w = g.shape; ink = (g < 128).astype(np.uint8)
    def lines(a, n, lo, hi):              # a: (선 방향으로 긴 축이 0) → 위치·기울기마다 먹 비율
        H, Wd = a.shape; best = []
        for sh in range(-36, 37, 3):      # 끝에서 끝까지 기울어진 화소
            M = np.float32([[1, sh / H, 0], [0, 1, 0]]); r = cv2.warpAffine(a, M, (Wd, H), flags=cv2.INTER_NEAREST)
            s = r[int(H * .1):int(H * .9)].mean(0); s = np.maximum(s, np.r_[s[1:], 0]); best.append(s)
        B = np.array(best); return B
    small = cv2.resize(ink * 255, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); small = (small > 60).astype(np.uint8)
    V = lines(small, 0, 0, 0); Hh = lines(small.T, 0, 0, 0); shs = list(range(-36, 37, 3))
    v, hz = V.max(0), Hh.max(0); hs, ws = small.shape
    best = None
    for name, s, L, lim in (('v', v, 250, ws), ('h', hz, 200, hs)):
        lo_, hi_ = (9.72, 9.98) if dpi == 300 else ((6.58, 6.75) if name == 'v' else (6.48, 6.68))   # 도엽을 모두 찾아 본 뒤 정한 종이의 늘고 준 범위(반으로 줄인 화소/m)
        c = np.arange(int(lim * .03), int(lim * .28)); sc = []
        for d in range(int(L * lo_), int(L * hi_) + 1):
            j = c + d; ok = j < len(s)
            if ok.any(): sc.append((np.minimum(s[c[ok]], s[j[ok]]) + .25 * (s[c[ok]] + s[j[ok]]), c[ok], d))
        q = max(((a.max(), int(cc[a.argmax()]), d) for a, cc, d in sc), key=lambda t: t[0]); best = (best or []) + [q]
    (qv, x0, dx), (qh, y0, dy) = best; x1, y1 = x0 + dx, y0 + dy
    tv = [shs[int(V[:, x].argmax())] / hs for x in (x0, x1)]; th = [shs[int(Hh[:, y].argmax())] / ws for y in (y0, y1)]
    # warp 의 식: 원래 x = 자리 - 기울기*y
    pts = []
    for y, t in ((y0, th[0]), (y1, th[1])):
        for x, q in ((x0, tv[0]), (x1, tv[1])):
            X, Y = float(x), float(y)
            for _ in range(4): X, Y = x - q * Y, y - t * X
            pts.append((X * 2, Y * 2))
    return pts, (round(float(qv), 2), round(float(qh), 2))

def sheet(n):
    g = cv2.imread(str(DIR / f'BJCA{n:06d}.jpg'), 0)
    if g is None: return n, None, [], None
    dpi = 300 if g.shape[1] > 5400 else 200                              # 파일에 적힌 값이 틀린 도엽이 있어 크기로 가른다
    c, q = frame(g, float(dpi)); M = 12                # 도곽 밖으로 이어 그린 필지도 받는다(m)
    W_, H_ = (250 + 2 * M) * P, (200 + 2 * M) * P
    dst = np.float32([(M * P, M * P), ((250 + M) * P, M * P), (M * P, (200 + M) * P), ((250 + M) * P, (200 + M) * P)])
    T = cv2.getPerspectiveTransform(np.float32(c), dst)
    ink = ((g < 128) * 255).astype(np.uint8)
    A_ = cv2.warpPerspective(ink, T, (W_, H_), flags=cv2.INTER_AREA)
    dens = cv2.GaussianBlur(A_, (0, 0), .42 * P)                         # 글자는 먹이 뭉친 곳
    seg = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(255 - cv2.GaussianBlur(A_, (0, 0), .8))[0]
    seg = np.asarray(seg, float).reshape(-1, 4) if seg is not None else np.zeros((0, 4)); d = seg[:, 2:] - seg[:, :2]; L = np.hypot(*d.T)
    ang = np.degrees(np.arctan2(d[:, 1], d[:, 0])) % 180; mid = (seg[:, :2] + seg[:, 2:]) / 2
    G = 1.81818 * P; drop = np.zeros(len(seg), bool)                     # 모눈(1간)과 도곽: 곧고 제 간격에 놓인 선
    for hor, axis, lim in ((True, 1, 200), (False, 0, 250)):
        f = (np.minimum(ang, 180 - ang) < .9) if hor else (abs(ang - 90) < .9)
        if f.sum() > 30:
            m = mid[f, axis]; ph = np.arange(0, G, .5); w = np.minimum(L[f], 200)
            sc = [(w * (np.abs((m - f0 + G / 2) % G - G / 2) < 1.6)).sum() for f0 in ph]; f0 = ph[int(np.argmax(sc))]
            drop |= f & (np.abs((mid[:, axis] - f0 + G / 2) % G - G / 2) < np.where(np.minimum(ang % 90, 90 - ang % 90) < .6, 4.2, 2.4))
        for e in (M * P, (lim + M) * P): drop |= f & (abs(mid[:, axis] - e) < 4)
    # 모눈 도막은 다른 선과 이어지지 않는다: 곧은 선 가운데 어느 끝도 기운 선에 닿지 않으면 뺀다
    ax = np.minimum(ang % 90, 90 - ang % 90) < .9; free = seg[~ax & (L > 1.5 * P)]
    can = np.zeros((H_, W_), np.uint8)
    for q4 in free: cv2.line(can, tuple(int(v) for v in q4[:2]), tuple(int(v) for v in q4[2:]), 255, 2)
    can = cv2.dilate(can, np.ones((2 * P + 1, 2 * P + 1), np.uint8)); hit = lambda x, y: can[np.clip(y.astype(int), 0, H_ - 1), np.clip(x.astype(int), 0, W_ - 1)] > 0
    if len(seg): drop |= ax & ~(hit(seg[:, 0], seg[:, 1]) & hit(seg[:, 2], seg[:, 3])) & (L < 16 * P)
    seg, L, d = seg[~drop & (L > 1.5 * P)], L[~drop & (L > 1.5 * P)], d[~drop & (L > 1.5 * P)]
    wall = np.zeros((H_, W_), np.uint8); u = d / L[:, None] * 1.0 * P
    for (x0, y0, x1, y1), (ux, uy) in zip(seg, u): cv2.line(wall, (round(float(x0 - ux)), round(float(y0 - uy))), (round(float(x1 + ux)), round(float(y1 + uy))), 255, 2)
    # 선 끝이 덜 닿은 모서리: 끝점에서 2 m 안의 다른 선에 잇는다
    e = np.r_[seg[:, :2], seg[:, 2:]]; v = np.r_[-d, d] / np.r_[L, L][:, None]
    for (x, y), (vx, vy) in zip(e, v):
        for t in np.arange(1.2, 2.6, .15) * P:
            X, Y = int(x + vx * t), int(y + vy * t)
            if 0 <= X < W_ and 0 <= Y < H_ and wall[Y, X]: cv2.line(wall, (int(x), int(y)), (X, Y), 255, 2); break
    wall = cv2.morphologyEx(wall, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    if DEBUG: cv2.imwrite(f'/private/tmp/claude-502/cad/dbg{n}.png', cv2.resize(np.dstack([255 - A_, 255 - wall, 255 - A_]), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)); np.save(f'/private/tmp/claude-502/cad/dens{n}.npy', dens)
    k, lab, st, cen = cv2.connectedComponentsWithStats((wall == 0).astype(np.uint8), connectivity=4)
    E, N0 = S[n]; out = []
    for i in range(1, k):
        x, y, w, h, a = st[i]; m2 = a / P / P
        if m2 < 14 or m2 > 12000: continue
        cx, cy = cen[i]; e, no = E + cx / P - M, N0 + 200 + M - cy / P
        if not (E - 2 <= e < E + 252 and N0 - 2 <= no < N0 + 202): continue
        m = (lab[y:y + h, x:x + w] == i).astype(np.uint8); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cs: continue
        cc = max(cs, key=cv2.contourArea); ar = cv2.contourArea(cc) / P / P
        if ar < 12: continue
        cc = cv2.approxPolyDP(cc, 5, True)[:, 0]
        txt = round(float((dens[y:y + h, x:x + w][m > 0] > 95).sum()) / P / P, 2)
        out.append({'a': round(ar, 1), 't': txt, 'p': [[round(E + (px + x) / P - M, 2), round(N0 + 200 + M - (py + y) / P, 2)] for px, py in cc.tolist()]})
    # 칸이 닫히지 않은 곳에는 글자(지목과 지번)가 놓인 자리만 적어 둔다
    bl = cv2.morphologyEx(((dens > 100) * 255).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((P * 2, P * 2), np.uint8)); k2, l2, s2, c2 = cv2.connectedComponentsWithStats(bl)
    seeds = [[round(E + cx / P - M, 1), round(N0 + 200 + M - cy / P, 1)] for (x, y, w, h, a), (cx, cy) in zip(s2[1:], c2[1:]) if 2.5 < a / P / P < 40 and max(w, h) < 9 * P and M * P <= cx < (250 + M) * P and M * P <= cy < (200 + M) * P]
    SEED[n] = seeds; out.append({'seeds': seeds})
    return n, q, out, [[round(float(v)) for v in p] for p in c]

if __name__ == '__main__':
    if DEBUG:
        for n in map(int, sys.argv[2:]): r = sheet(n); print(n, r[1], r[3], len(r[2]), sorted((o['a'], o['t']) for o in r[2] if 'a' in o)[::max(1, len(r[2]) // 25)])
        sys.exit()
    with ProcessPoolExecutor(8) as ex: R = list(ex.map(sheet, sorted(S)))
    json.dump({str(n): {'q': [float(v) for v in q], 'corners': c, 'parcels': [z for z in o if 'a' in z], 'seeds': [z['seeds'] for z in o if 'seeds' in z][0]} for n, q, o, c in R}, open(HERE / 'data/parcels_1912.json', 'w'))
    for n, q, o, c in R:
        if q is None or min(q) < .5: print('도곽이 흐린 도엽', n, q)
    print(len(R), '도엽', sum(len(o) for _, _, o, _ in R), '칸')
