"""1903년 지도에 인쇄된 나무(樹木) 기호의 자리를 찾는다. 기호 3개를 본보기로 삼아 같은 모양을 찾는다."""
import json, pathlib
import numpy as np, cv2
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parents[1]
g = cv2.imread(str(ROOT / 'out/intro_1903/map1903.png'), 0)
px = lambda x, y: (int((x + 1300) / .8), int((1500 - y) / .8))
T = []
for x, y in ((-744, 838), (-506, 696), (420, 398), (784, -40), (-560, -80)):     # 지도에서 고른 나무 기호의 가운데
    u, v = px(x, y); w = g[v - 26:v + 27, u - 20:u + 21]; m = cv2.matchTemplate(w, w[13:40, 8:33], cv2.TM_CCOEFF_NORMED); T.append(w[10:42, 6:36])
R = np.full(g.shape, -1., np.float32)
for t in T:
    r = cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED); h, w = t.shape; R[h // 2:h // 2 + r.shape[0], w // 2:w // 2 + r.shape[1]] = np.maximum(R[h // 2:h // 2 + r.shape[0], w // 2:w // 2 + r.shape[1]], r)
P = []; Q = R.copy()
while True:
    v, u = np.unravel_index(Q.argmax(), Q.shape)
    if Q[v, u] < .5: break
    P.append((round(u * .8 - 1300, 1), round(1500 - v * .8, 1), round(float(Q[v, u]), 2))); Q[max(0, v - 14):v + 15, max(0, u - 14):u + 15] = -1
P = [p for p in P if -1080 < p[0] < 1130 and -1190 < p[1] < 1300]
json.dump(P, open(HERE / 'data/trees_1903.json', 'w')); print(len(P), '개')
o = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
for x, y, s in P: cv2.circle(o, px(x, y), 18, (0, 0, 255) if s > .6 else (0, 160, 255), 4)
cv2.imwrite(str(ROOT / 'out/intro_1903/ov_t.png'), cv2.resize(o[230:3370, 250:3080], None, fx=.45, fy=.45, interpolation=cv2.INTER_AREA))
