"""1903년 지도에 인쇄된 길의 면을 뽑는다. 집을 놓는 코드와 검사가 함께 쓴다.

길은 두 줄로 그려져 있다. 선으로 막히지 않고 서로 이어진 흰 곳 가운데 폭 24 m 보다 좁은 곳이 길이고,
사방이 선으로 막힌 칸은 좁아도 구획(집터)이다."""
import json, pathlib
import numpy as np, cv2
from PIL import Image, ImageDraw
from terrain_1903 import X0, X1, Y0, Y1
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parents[1]; R = .5; W, H = int((X1 - X0) / R), int((Y1 - Y0) / R)
px = lambda x, y: ((x - X0) / R, (Y1 - y) / R)
def disk(m): k = int(m / R); return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1))
def layer(f): i = Image.new('L', (W, H)); f(ImageDraw.Draw(i)); return (np.asarray(i) > 0).astype(np.uint8)

SPOT = [(-613, -784, 20), (-852, -793, 20), (-861, -747, 21), (-1015, -786, 21), (-762, -226, 20), (-738, -165, 23), (284, -1068, 18), (664, -886, 21), (-949, -684, 19), (74, 537, 26),
        (592, -366, 22), (-993, -362, 26), (-797, -797, 18), (174, 549, 19), (-676, -88, 17), (-830, -1150, 20), (-646, -686, 11), (-208, -1127, 20), (-1037, -1094, 17)]

# 돈화문 앞 큰길: 1903년 지도에 그려진 폭(문 앞 약 45 m, 아래로 가며 좁아진다)
DHM = [(-832, -72), (-827, -87), (-821, -94), (-814.6, -121), (-807, -121), (-800.4, -152), (-791.4, -161), (-784.6, -191.6), (-783, -200), (-773, -241), (-767, -254), (-757, -294),
       (-738, -294), (-740, -278), (-746, -243), (-755, -196), (-763.6, -157), (-766, -148), (-770.6, -124), (-783, -78), (-775, -68)]

def build():
    F = json.load(open(HERE / 'data/features_1903.json'))
    line = (np.asarray(Image.open(HERE / 'data/linework_1903.png').resize((W, H), Image.BOX)) > 50).astype(np.uint8)
    # 막는 선은 지우기 전의 원도 먹선(글자에 걸려 끊긴 곳까지 이어진다)에 떠 놓은 선을 더한 것
    m = cv2.imread(str(ROOT / 'out/intro_1903/map1903.png'), 0).astype(np.float32); base = cv2.GaussianBlur(m, (0, 0), 18); ink = ((base - m) > 38).astype(np.uint8)
    c0, r0 = (X0 + 1300) / .8, (1500 - Y1) / .8; T = np.float32([[.8 / R, 0, -c0 * .8 / R], [0, .8 / R, -r0 * .8 / R]])
    ink = cv2.warpAffine(ink * 255, T, (W, H), flags=cv2.INTER_LINEAR) > 110
    k, lab, st, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8); big = np.maximum(st[:, 2], st[:, 3]) > 24 / R; big[0] = False; ink = big[lab]
    wall = cv2.morphologyEx((ink | (line > 0)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    k, lab, st, _ = cv2.connectedComponentsWithStats((wall == 0).astype(np.uint8), connectivity=4)
    D = cv2.distanceTransform((wall == 0).astype(np.uint8), cv2.DIST_L2, 5) * R
    # 길 그물: 지도에서 읽은 길 위의 점이 든 칸들
    SEED = [(-105, -760), (-165, -220), (-212, 150), (100, 552), (445, 860), (262, 240), (330, -260), (700, -808), (-690, -880), (-950, -640), (-735, -300), (-60, -505), (130, -560), (250, -500), (560, -420), (-860, 200), (-230, 700), (90, 1000), (60, -250)]
    ids = set()
    for x, y in SEED:
        u, v = (int(t) for t in px(x, y)); s = lab[v - 14:v + 15, u - 14:u + 15]; q = np.bincount(s.ravel(), minlength=k); q[0] = 0; ids.add(int(q.argmax()))
    # 폭 24 m 까지의 좁은 곳
    free = (wall == 0).astype(np.uint8); wide = cv2.dilate((D > 12).astype(np.uint8), disk(12)); narrow = (free > 0) & (wide == 0)
    big_c = st[:, 4] * R * R > 9000                      # 닫힌 구획은 대개 이보다 작거나 넓은 곳이 있다
    net = np.isin(lab, list(ids)); ratio = np.bincount(lab.ravel(), weights=narrow.ravel(), minlength=k) / np.maximum(np.bincount(lab.ravel(), minlength=k), 1)
    # 도막 난 길: 대부분이 좁고 길쭉하며 7 m 보다 넓지 않은 칸
    mx = np.zeros(k); np.maximum.at(mx, lab.ravel(), D.ravel()); L = np.maximum(st[:, 2], st[:, 3]) * R
    strip = (ratio > .97) & (mx < 4.2) & (L > 26) & (st[:, 4] * R * R / np.maximum(L, 1) < 9)
    road = narrow & (net | strip[lab]); road &= lab > 0
    tram = layer(lambda q: [q.line([px(*p) for p in w], fill=1, width=int(17 / R)) for w in F['tram']]) > 0
    # 폭이 24 m 를 넘어 위에서 빠진 길: 종로의 가게 줄 둘레(전차선에서 북 42 m, 남 27 m)와, 지도를 1곳씩 열어 길로 확인한 네거리·다리목
    yy, xx = np.mgrid[0:H, 0:W]; mid = np.full(W, np.nan)
    for w in F['tram']:
        for (ax, ay, *_), (bx, by, *_) in zip(w, w[1:]):
            for t in np.linspace(0, 1, 60):
                u, v = px(ax + (bx - ax) * t, ay + (by - ay) * t)
                if 0 <= int(u) < W: mid[int(u)] = v
    ok = ~np.isnan(mid); mid = np.interp(np.arange(W), np.nonzero(ok)[0], mid[ok])
    road |= (yy > mid[None] - 42 / R) & (yy < mid[None] + 27 / R) & (xx < px(60, 0)[0]) & net & (wall == 0)
    road |= (layer(lambda q: q.polygon([px(*p) for p in DHM], fill=1)) > 0) & (wall == 0)
    for x, y, r in SPOT: u, v = px(x, y); road |= ((xx - u) ** 2 + (yy - v) ** 2 < (r / R) ** 2) & net & (wall == 0)
    # 지도를 확대해 구획으로 확인한 곳(blocks_1903.json)은 길에서 뺀다. 그 안의 폭 6.4 m 보다 좁은 골목은 길로 남긴다
    B = json.load(open(HERE / 'blocks_1903.json'))['구획']; blk = layer(lambda q: [q.polygon([px(*p) for p in b], fill=1) for b in B]) > 0
    lot = cv2.morphologyEx((line == 0).astype(np.uint8), cv2.MORPH_OPEN, disk(3.2)) > 0; road &= ~(blk & lot)
    gl = layer(lambda q: [q.ellipse([*px(x - a, y + a), *px(x + a, y - a)], fill=1) for x, y, a, _ in json.load(open(HERE / 'blocks_1903.json')).get('길 위의 글자', [])]) > 0; road |= gl & (line == 0)   # 길 위에 인쇄된 글자
    road |= tram; road = cv2.morphologyEx(road.astype(np.uint8), cv2.MORPH_OPEN, disk(.8)) > 0
    return road, line > 0

if __name__ == '__main__':
    road, line = build(); np.savez_compressed(HERE / 'data/roads_1903.npz', road=np.packbits(road), line=np.packbits(line), shape=road.shape)
    g = np.dstack([np.full(road.shape, 245, np.uint8)] * 3); g[road] = (150, 190, 240); g[line] = (40, 40, 40)
    try:
        KIND = {'ci': (9.0, 5.4), 'cL': (8.3, 9.9), 'cL2': (11., 9.9), 'gi': (9.0, 6.6), 'gL': (8.9, 11.4), 'gU': (11.4, 11.4)}; n = 0; i = Image.fromarray(g); d = ImageDraw.Draw(i)
        for h in json.load(open(HERE / 'data/houses_1912.json'))['houses']:
            w, e = KIND[h[7]]; c, s = np.cos(h[4]), np.sin(h[4]); w *= h[5]; e *= h[6]; P = [(h[1] + c * a - s * b, h[2] + s * a + c * b) for a, b in ((-w / 2, -e / 2), (w / 2, -e / 2), (w / 2, e / 2), (-w / 2, e / 2))]
            q = [px(*p) for p in P]; x0, y0 = int(min(p[0] for p in q)), int(min(p[1] for p in q)); x1, y1 = int(max(p[0] for p in q)) + 2, int(max(p[1] for p in q)) + 2; m = Image.new('L', (x1 - x0, y1 - y0)); ImageDraw.Draw(m).polygon([(a - x0, b - y0) for a, b in q], fill=1); m = np.asarray(m) > 0
            hit = ((road | line)[y0:y1, x0:x1] & m[:road[y0:y1, x0:x1].shape[0], :road[y0:y1, x0:x1].shape[1]]).any(); n += hit; d.polygon(q, fill=(230, 40, 40) if hit else (190, 170, 120))
        print('길이나 선에 걸린 집', n); g = np.asarray(i)
    except FileNotFoundError: pass
    Image.fromarray(g).resize((W * 2 // 5, H * 2 // 5), Image.LANCZOS).save(ROOT / 'out/intro_1903/ov_r.png'); print('길 면적', int(road.sum() * R * R), 'm2')
