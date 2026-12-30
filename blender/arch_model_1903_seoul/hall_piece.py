"""창경궁 명정전 일곽 모델(w788188054)에서 곧은 행각 1채만 떼어 놓는다. 인쇄된 행각과 종묘의 긴 전각 자리에 쓴다."""
import json, pathlib
import numpy as np
D = pathlib.Path(__file__).parent / 'data/models'
t = np.fromfile(D / 'w788188054.f32', '<f4').reshape(-1, 3, 3); c = np.fromfile(D / 'w788188054.i8', 'i1')
a, b = np.array([-55.8, -7.2]), np.array([72.3, -15.6]); L = np.hypot(*(b - a)); u = (b - a) / L; n = np.array([-u[1], u[0]])
P = t[:, :, [0, 2]] - (a + b) / 2; s, w = P @ u, P @ n
k = (np.abs(w).max(1) < 6.2) & (np.abs(s).max(1) < L / 2 + 2)
q = np.stack([w[k], t[k][:, :, 1], -s[k]], 2)
yy = q[:, :, 1]; print('세모칸', k.sum(), '길이', np.ptp(q[:, :, 2]), '폭', np.ptp(q[:, :, 0]), '높이 분포', np.percentile(yy, [0, 5, 25, 50, 75, 95, 100]).round(1))
# 바닥(기단 윗면)을 0 으로
lo = [round(float(np.median(yy[(q[:, :, 2].mean(1) > z) & (q[:, :, 2].mean(1) < z + 16)].max(1))), 1) for z in range(-64, 64, 16)]; print('구간별', lo)
import sys
g = float(sys.argv[1]) if len(sys.argv) > 1 else 0
q[:, :, 1] -= g; q[:, :, 1] = np.maximum(q[:, :, 1], -3)
q.reshape(-1, 3).astype('<f4').tofile(D / 'hall.f32'); c[k].astype('i1').tofile(D / 'hall.i8')
for v in (0, 1): print(v, np.percentile(yy[c[k] == v], [1, 50, 99]).round(1))
