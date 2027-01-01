"""동궐도형 고해상도 그림에서 먹선으로 닫힌 칸을 찾아 1칸마다 네 모서리(그림 화소)를 적는다.
먹선이 옅거나 글자가 선에 닿은 칸도 찾게 먹의 기준과 끊긴 선을 잇는 크기를 바꿔 가며 거듭 찾고, 겹치는 것은 네모에 가까운 것 1개만 남긴다."""
import numpy as np, cv2, json
from PIL import Image
from shapely.geometry import Polygon
from shapely.strtree import STRtree
Image.MAX_IMAGE_PIXELS = None
SRC = '/Users/hosan_korea/Downloads/GK09980_00_IL_0001_9999.jpg'
IM = Image.open(SRC).convert('RGB'); W, H = IM.size
S, M = 3000, 300
PASS = [(48, 3, 0), (34, 3, 0), (66, 3, 0), (26, 3, 0), (48, 5, 0), (30, 7, 0), (34, 3, 1), (48, 3, 1), (26, 5, 1)]
def tile(t):
    x0, y0 = t; out = []; im = Image.open(SRC) if 0 else IM
    ox, oy = max(0, x0 - M), max(0, y0 - M)
    a = np.asarray(im.crop((ox, oy, min(W, x0 + S + M), min(H, y0 + S + M)))); R, G = a[:, :, 0].astype(np.float32), a[:, :, 1].astype(np.float32)
    dr = lambda V: cv2.GaussianBlur(cv2.dilate(V, np.ones((15, 15))), (0, 0), 20) - V
    D = dr(R); D = D - 2 * np.maximum(0, dr(G) - D - 3)      # 붉은 모눈은 먹으로 세지 않는다
    near = cv2.dilate((D > 32).astype(np.uint8), np.ones((5, 5), np.uint8))
    # 긴 선만 남긴 그림: 글자가 선에 닿아 칸이 갈라진 곳에 쓴다(가로·세로 24화소 이상 이어진 먹)
    for t, k, line in PASS:
        ink = (D > t).astype(np.uint8)
        if line:
            e = cv2.dilate(ink, np.ones((2, 2), np.uint8))
            ink = cv2.morphologyEx(e, cv2.MORPH_OPEN, np.ones((1, 27), np.uint8)) | cv2.morphologyEx(e, cv2.MORPH_OPEN, np.ones((27, 1), np.uint8)); ink = cv2.dilate(ink, np.ones((3, 3), np.uint8))
        if k > 1: ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(1 - ink, connectivity=4)
        for i in range(1, n):
            x, y, w, h, ar = st[i]
            if not (20 <= w <= 300 and 20 <= h <= 300 and ar > 500): continue
            m = (lab[y:y + h, x:x + w] == i).astype(np.uint8)
            c = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea); ca = cv2.contourArea(c)
            (cx, cy), (rw, rh), an = cv2.minAreaRect(c); lo, hi = sorted((rw, rh))
            if lo < 20 or lo > 128 or hi > 245 or hi > 4.2 * lo: continue
            f = ca / (rw * rh)
            if f < .82: continue
            gx, gy = cx + x + ox, cy + y + oy
            if not (x0 <= gx < x0 + S and y0 <= gy < y0 + S): continue
            g = 5 if line else 3
            b = cv2.boxPoints(((gx, gy), (rw + g, rh + g), an)); q = b - [ox, oy]
            # 네 변이 모두 먹선 위에 있는지 본다
            side = [np.mean([near[min(near.shape[0] - 1, max(0, int(round(v)))), min(near.shape[1] - 1, max(0, int(round(u))))] for u, v in np.linspace(q[e], q[(e + 1) % 4], 26)[2:-2]]) for e in range(4)]
            if min(side) < .78: continue
            f = f * .5 + .5 * np.mean(side); out.append((f - .02 * line - (.05 if lo < 34 else 0), [[round(float(v), 1) for v in p] for p in b], float(lo), float(hi)))
    return out
from concurrent.futures import ThreadPoolExecutor
cv2.setNumThreads(1)
with ThreadPoolExecutor(5) as ex: out = [o for r in ex.map(tile, [(x, y) for y in range(0, H, S) for x in range(0, W, S)]) for o in r]
out.sort(key=lambda t: -t[0]); P = [Polygon(o[1]) for o in out]; T = STRtree(P); keep = [None] * len(P)
for i in range(len(P)):
    ok = True
    for j in T.query(P[i]):
        if j != i and keep[j] and P[i].intersection(P[j]).area > .22 * min(P[i].area, P[j].area): ok = False; break
    keep[i] = ok
r = [dict(q=o[1], lo=round(o[2], 1), hi=round(o[3], 1), f=round(o[0], 3)) for o, k in zip(out, keep) if k]
json.dump(r, open('out/palace_kan/cells_raw.json', 'w')); print('칸 후보', len(r))
