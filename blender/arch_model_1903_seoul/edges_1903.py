"""1903년 지도에 인쇄돼 있는데 새김(linework_1903.png)에서 빠진 구획의 테두리를 찾아 data/edges_1903.png 로 적는다.
길 면의 가장자리에 있는 선 가운데 궁·종묘·하천·성벽·등고선·글자를 뺀 것이다. 지도에 없는 선은 더하지 않는다. linework_1903.py 가 이 그림을 더해 새긴다.
차례: linework_1903.py → roads_1903.py → edges_1903.py → linework_1903.py → roads_1903.py"""
import json, pathlib
import numpy as np, cv2
from PIL import Image, ImageDraw
from skimage.morphology import skeletonize
from terrain_1903 import X0, X1, Y0, Y1
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parents[1]; R = .5
r = np.load(HERE / 'data/roads_1903.npz'); U = lambda k: np.unpackbits(r[k])[:np.prod(r['shape'])].reshape(r['shape']); road, line = U('road'), U('line'); H, W = road.shape
px = lambda x, y: ((x - X0) / R, (Y1 - y) / R)
def layer(f): i = Image.new('L', (W, H)); f(ImageDraw.Draw(i)); return (np.asarray(i) > 0).astype(np.uint8)
g = cv2.imread(str(ROOT / 'out/intro_1903/map1903.png'), 0).astype(np.float32); T = np.float32([[.8 / R, 0, (-1300 - X0) / R], [0, .8 / R, (Y1 - 1500) / R]])
gm = cv2.warpAffine(g, T, (W, H), flags=cv2.INTER_LINEAR, borderValue=225); dark = cv2.GaussianBlur(gm, (0, 0), 29) - gm; ink = (dark > 38).astype(np.uint8)
F = json.load(open(HERE / 'data/features_1903.json')); C = json.load(open(HERE / 'data/contours_1903.json')); P = json.load(open(HERE / 'palace_1908.json'))['담']
PAL = [(-850, -70), (-770, -95), (-640, -28), (-600, 5), (-560, -110), (-420, -138), (-330, -185), (-285, -255), (-196, -203), (-196, -80), (-220, 60), (-222, 250), (-205, 310), (-158, 380), (-122, 430), (-122, 480), (-205, 515), (-300, 640), (-400, 780), (-520, 960), (-700, 1000), (-880, 930), (-868, 560), (-840, 330), (-835, 180), (-845, 60)]
JM = [(-560, -112), (-420, -138), (-330, -185), (-285, -265), (-255, -410), (-215, -560), (-196, -620), (-215, -662), (-290, -708), (-430, -696), (-540, -602), (-600, -465), (-640, -360), (-670, -275), (-655, -230), (-628, -180)]
HOSP = [(-196, -60), (-182, -205), (-60, -200), (-28, -172), (-10, -120), (60, -30), (75, 60), (60, 175), (165, 190), (165, 330), (-105, 318), (-150, 130), (-190, 60)]
GL = [(-946, 873), (439, 794), (-605, -1015), (-377, -1023), (-920, -1012), (-45, 615), (-187, 988), (-970, -904), (846, -805), (431, 1038), (950, -815)]   # 획이 길어 선처럼 읽히는 글자와 성문 기호(지도를 열어 확인)
no = layer(lambda q: ([q.ellipse([*px(x - 13, y + 13), *px(x + 13, y - 13)], fill=1) for x, y in GL], [q.polygon([px(*p) for p in w], fill=1) for w in (PAL, JM, HOSP)], [q.polygon([px(*p) for p in w], fill=1, outline=1, width=14) for w in F['water']], [q.line([px(*p) for p in w], fill=1, width=64) for w in F['wall']], [q.line([px(*p) for p in w], fill=1, width=16) for w in F['garden'] + F['tram']], [q.line([px(*p) for p in o['pts']], fill=1, width=9) for o in C]))
near = cv2.dilate(line, np.ones((9, 9), np.uint8)); e = ink & (near == 0) & cv2.dilate(road, np.ones((9, 9), np.uint8)) & (no == 0)
k, l, s, c = cv2.connectedComponentsWithStats(cv2.morphologyEx(e, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)), connectivity=8); keep = np.zeros(k, bool); den = cv2.GaussianBlur(ink.astype(np.float32), (0, 0), 4 / R); TR = np.array([t[:2] for t in json.load(open(HERE / 'data/trees_1903.json'))]); TX = np.c_[(TR[:, 0] - X0) / R, (Y1 - TR[:, 1]) / R]; road2 = cv2.dilate(road, np.ones((3, 3), np.uint8))
def straight(m):                               # 가장 긴 곧은 선(m)
    q = cv2.HoughLinesP(np.pad(m.astype(np.uint8) * 255, 4), 1, np.pi / 180, 18, minLineLength=int(8 / R), maxLineGap=int(1.6 / R)); return 0 if q is None or len(q) == 0 else float(np.hypot(*(q.reshape(-1, 4)[:, 2:] - q.reshape(-1, 4)[:, :2]).T).max()) * R
for i in range(1, k):
    x, y, w, h, a = s[i]; m = l[y:y + h, x:x + w] == i; L = np.hypot(w, h) * R; sk = skeletonize(m).sum() * R
    thick = a * R * R / max(sk, .1); wind = sk / max(L, 1)
    if L < 15 or thick > 2.6: continue
    p = np.s_[max(0, y - 8):y + h + 8, max(0, x - 8):x + w + 8]; mm = l[p] == i; ring = (cv2.dilate(mm.astype(np.uint8), np.ones((13, 13), np.uint8)) > 0) & (cv2.dilate(mm.astype(np.uint8), np.ones((5, 5), np.uint8)) == 0)
    hole = cv2.connectedComponentsWithStats((np.pad(m, 1) == 0).astype(np.uint8), connectivity=4)[2]; big = sorted(hole[1:, 4])[-2] * R * R if len(hole) > 2 else 0      # 테두리 안의 넓이
    dn = float(den[y:y + h, x:x + w][m].mean()); rf = float(road2[p][ring].mean()); st_ = straight(m)
    if np.hypot(TX[:, 0] - x - w / 2, TX[:, 1] - y - h / 2).min() * R < 14 and L < 34: continue        # 나무 기호와 그림자
    if big > 110 and dn < .33: keep[i] = True; continue
    keep[i] = st_ > 13 and dn < .285 and rf < .8                                     # 글자는 획이 짧고 촘촘하며, 행정 경계선은 양쪽이 모두 길이다
out = (keep[l] & (ink > 0)).astype(np.uint8); cv2.imwrite(str(HERE / 'data/edges_1903.png'), out * 255)
# 길 이름 글자: 둘레 3 m 의 절반 넘게 길인 글자 묶음은 길 위에 인쇄된 것이다
gl = ((ink > 0) & ~keep[l] & (near == 0)).astype(np.uint8); gl = cv2.morphologyEx(gl, cv2.MORPH_CLOSE, np.ones((13, 13), np.uint8)); k, l, s, c = cv2.connectedComponentsWithStats(gl & (no == 0).astype(np.uint8), connectivity=8); on = []
wall = cv2.dilate(line | out, np.ones((3, 3), np.uint8))
for i in range(1, k):
    x, y, w, h, a = s[i]
    if not (8 < max(w, h) * R < 34 and min(w, h) * R > 5): continue
    p = np.s_[max(0, y - 9):y + h + 9, max(0, x - 9):x + w + 9]; m = cv2.morphologyEx((l[p] == i).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((21, 21), np.uint8)); ring = (cv2.dilate(m, np.ones((13, 13), np.uint8)) > 0) & (m == 0); f = float(road[p][ring].mean())
    if f > .5 and i > 0: on.append([round(X0 + c[i][0] * R, 1), round(Y1 - c[i][1] * R, 1), round(max(w, h) * R / 2 + 1, 1), round(f, 2)])
on += [[-646, -96, 11, 1], [353, -1121, 12, 1], [-605, -1012, 10, 1], [-378, -1021, 10, 1], [-132, -485, 11, 1], [-132, -513, 11, 1], [200, 586, 10, 1]]                  # 琶·板, 黃橋 두 글자와 土橋 아래의 다리: 둘레가 구획과 붙어 있어 따로 적는다
f = HERE / 'blocks_1903.json'; d = json.load(open(f)); d['길 위의 글자_설명'] = '길 위에 인쇄된 글자의 가운데 x, y, 반지름(m), 둘레가 길인 비율. 글자의 획에 둘러싸인 곳을 구획으로 읽지 않게 한다(edges_1903.py 가 찾음)'; d['길 위의 글자'] = on; json.dump(d, open(f, 'w'), ensure_ascii=False)
print('더한 테두리', int(keep.sum()), '토막', round(float(skeletonize(out > 0).sum() * R)), 'm · 길 위의 글자', len(on))
v = cv2.cvtColor(gm.clip(0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR); v[road > 0] = (v[road > 0] * [1, .85, .7]).astype(np.uint8); v[line > 0] = (0, 160, 0); v[out > 0] = (230, 0, 230)
for x, y, q, _ in on: cv2.circle(v, tuple(int(t) for t in px(x, y)), int(q / R), (0, 0, 230), 4)
cv2.imwrite(str(ROOT / 'out/intro_1903/ov_e.png'), cv2.resize(v, None, fx=.42, fy=.42, interpolation=cv2.INTER_AREA))
