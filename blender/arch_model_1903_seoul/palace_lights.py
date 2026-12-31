"""창덕궁 전각의 전등 불빛 면(data/ply/palacelight.ply)과, 전등 기록이 없으나 쓰던 건물의 등잔 불빛 면(data/ply/oillight.ply)을 PLY 로 적는다.
창덕궁은 1908년 9월부터 궁 안 발전기로 전등을 켰다. 어느 전각에 몇 등이 있었는지는 모른다. 기록에 이름이 있는 돈화문·인정전과,
순종이 지내던 대조전·희정당·선정전 둘레에 켠 것은 추정이다. 후원과 낙선재 쪽, 창경궁·종묘·성균관에는 전등 기록을 찾지 못했다.
창경궁은 1908년에 박물관·동물원·식물원으로 고치는 공사를 하고 있었고, 명정전·함인정·환경전·경춘전·통명전·양화당을 전시실로 썼다(한국민족문화대백과사전 「이왕가박물관」, 경향신문 2020-11-25).
전시실로 고치던 전각과 제사 음식을 준비하던 종묘 전사청, 강당인 명륜당에는 밤에 머문 사람이 없어 불을 두지 않는다.
등잔 불빛은 밤에 지키거나 살던 곳에만 둔다: 창경궁의 문과 행각·영춘헌, 성균관 재실, 운현궁, 연지동 선교부 집. 켜진 자리와 수는 추정이다.
빛 면은 모델의 남쪽·서쪽 벽(카메라에서 보이는 쪽)에 붙인다."""
import json, math, pathlib
import numpy as np
from shapely.geometry import MultiPoint
HERE = pathlib.Path(__file__).parent; S = json.load(open(HERE / 'data/scene_1903.json'))
WANT = {'돈화문': 5, '인정문': 5, '인정전': 3.2, '선정전': 3.4, '대조전': 3.4}   # 이름: 불빛 사이 거리(m)
HALL = {True: (-760, -535, -25, 225, 9), False: (-385, -215, -15, 100, 11)}   # 동궐도형의 전각 가운데 불을 켜는 곳: 전등은 인정전·선정전·대조전·희정당 둘레, 등잔은 창경궁 명정전 앞 행각 (서, 동, 남, 북, 간격)
OIL = {'홍화문': 6, '명정문': 6, '선인문': 5, '영춘헌': 5, '성균관': 6, '운현궁': 6, '북장로회 선교부': 5, '연지동 1번지 집': 5}
def read(p):
    f = open(p, 'rb'); h = b''
    while not h.endswith(b'end_header\n'): h += f.readline()
    n, m = (int(l.split()[-1]) for l in h.decode().split('\n') if l.startswith('element'))
    V = np.frombuffer(f.read(n * 12), '<f4').reshape(-1, 3); return V, np.frombuffer(f.read(m * 13), np.dtype([('n', 'u1'), ('i', '<i4', 3)]))['i']
DRAPE = {'yonghuijeon_outer_wall', 'yonghuijeon_inner_walls', 'yonghuijeon_east_gate:담'}                          # assemble_1903.py 와 같다
V, F = read(HERE / 'data/ply/b_white.ply'); T = V[F]; C = T.mean(1); N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); A = np.linalg.norm(N, axis=1) / 2; N = N / np.maximum(A * 2, 1e-9)[:, None]
def faces(want, hall):
  v, f, log = [], [], []
  for it, q in zip([i for i in S['items'] if i[1] not in DRAPE], S['foot']):                 # 땅을 따라 놓은 담은 foot 에 없다
      name, (x, y), z = it[0], it[2], it[3]
      pitch = want.get(name) or (HALL[hall][4] if name == '궁궐 전각' and HALL[hall][0] < x < HALL[hall][1] and HALL[hall][2] < y < HALL[hall][3] else 0)
      if not pitch: continue
      P = MultiPoint(q); near = P.convex_hull.buffer(.5); x0, y0, x1, y1 = near.bounds
      R = np.array(P.minimum_rotated_rectangle.exterior.coords)[:4]; cen = R.mean(0); k = 0
      s = (C[:, 0] > x0) & (C[:, 0] < x1) & (C[:, 1] > y0) & (C[:, 1] < y1) & (abs(N[:, 2]) < .25) & (C[:, 2] > z + .8) & (C[:, 2] < z + 6.5)
      c, n, a, t = C[s], N[s], A[s], T[s]
      for i in range(4):
          e = R[(i + 1) % 4] - R[i]; L = np.linalg.norm(e); u = e / L; o = np.array([u[1], -u[0]])
          if np.dot((R[i] + R[(i + 1) % 4]) / 2 - cen, o) < 0: o = -o
          if o @ np.array([-.31, -.95]) < .25: continue                                     # 카메라에서 보이는 남쪽·서쪽 면만
          if name == '궁궐 전각' and L < 15: continue
          w = abs(n[:, :2] @ o) > .95; d = c[w][:, :2] @ o
          if not w.any(): continue
          H, b = np.histogram(d, np.arange(d.min() - .2, d.max() + .6, .4), weights=a[w]); ok = np.nonzero(H > .35 * H.max())[0]; j = ok[-1]   # 넓은 벽 가운데 가장 바깥
          g = w.copy(); g[w] = (d >= b[j] - .2) & (d < b[j + 1] + .2); tt = t[g].reshape(-1, 3); p = tt[:, :2] @ u
          dist = (tt[:, :2] @ o).max() + .12; lo, hi = np.percentile(p, 1), np.percentile(p, 99); zb = np.percentile(tt[:, 2], 2); zt = min(zb + 2.7, tt[:, 2].max() - .1)
          for s_ in np.arange(lo + min(1.6, (hi - lo) / 2), hi - 1, pitch):
              m = u * s_ + o * dist; h = u * .95; r = len(v); v += [(*(m - h), zb + .5), (*(m + h), zb + .5), (*(m + h), zt), (*(m - h), zt)]; k += 1
              up = np.cross([*(2 * h), 0], [0, 0, 1])[:2] @ o; f += [(r, r + 1, r + 2), (r, r + 2, r + 3)] if up > 0 else [(r, r + 2, r + 1), (r, r + 3, r + 2)]
      log.append((name, [round(x), round(y)], k, round(z, 1)))
  return v, f, log
for fn, want, hall in (('palacelight', WANT, True), ('oillight', OIL, False)):
    v, f, log = faces(want, hall)
    v, f = np.asarray(v, '<f4'), np.asarray(f, '<i4'); r = np.empty(len(f), [('n', 'u1'), ('i', '<i4', 3)]); r['n'] = 3; r['i'] = f
    with open(HERE / f'data/ply/{fn}.ply', 'wb') as g:
        g.write(f'ply\nformat binary_little_endian 1.0\nelement vertex {len(v)}\nproperty float x\nproperty float y\nproperty float z\nelement face {len(f)}\nproperty list uchar int vertex_indices\nend_header\n'.encode()); g.write(v.tobytes()); g.write(r.tobytes())
    print(fn, '불빛 면', len(f) // 2); [print('  ', *l) for l in log]
