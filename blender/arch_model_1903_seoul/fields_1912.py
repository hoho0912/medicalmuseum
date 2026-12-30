"""밭이랑 그림(data/fields_1912.png)을 만든다. 0 = 밭이 아님, 128 = 흙, 255 = 두둑.
밭의 자리는 1912～13년 지적원도에서 지목이 「田」인 필지(houses_1912.py 가 정한다). 이랑의 간격(7 m)은 멀리서 보이도록 실제보다 넓게 둔 것이다."""
import pathlib
import numpy as np, cv2
HERE = pathlib.Path(__file__).parent; L = np.load(HERE / 'data/fields_1912.npz')['label']; H, W = L.shape; R = .5
edge = cv2.erode((L > 0).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
for dy, dx in ((0, 1), (1, 0), (0, 2), (2, 0)): edge &= (np.roll(L, (dy, dx), (0, 1)) == L) & (np.roll(L, (-dy, -dx), (0, 1)) == L)   # 필지 사이의 밭둑
v, u = np.nonzero(edge); k = L[v, u]; n = int(L.max()) + 1; c = np.maximum(np.bincount(k, minlength=n), 1)
mu, mv = np.bincount(k, u, n) / c, np.bincount(k, v, n) / c; du, dv = u - mu[k], v - mv[k]
a = .5 * np.arctan2(2 * np.bincount(k, du * dv, n) / c, np.bincount(k, du * du, n) / c - np.bincount(k, dv * dv, n) / c)   # 필지의 긴 쪽
t = (-np.sin(a)[k] * du + np.cos(a)[k] * dv) * R / 7; w = np.clip((np.cos(2 * np.pi * t) + .25) * 2.2, 0, 1)
g = np.zeros((H, W), np.float32); g[v, u] = 128 + 127 * w; cv2.imwrite(str(HERE / 'data/fields_1912.png'), cv2.GaussianBlur(g, (0, 0), .8).astype(np.uint8)); print('밭', int(edge.sum() * R * R), 'm2, 필지', len(np.unique(k)))
