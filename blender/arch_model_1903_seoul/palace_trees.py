"""새로 놓은 궁궐 건물에 걸린 나무를 빼고, 터를 고른 만큼 나무의 높이를 맞춘다(assemble_1903.py 뒤에 1번 돌린다)."""
import json, pathlib, sys
import numpy as np
from shapely import contains_xy
from shapely.ops import unary_union
from scipy.ndimage import map_coordinates
import palace_set
HERE = pathlib.Path(__file__).parent; G = HERE / 'data'
old = np.load(sys.argv[1]); new = np.load(G / 'ground_grid.npz')          # 앞 땅(ground_grid.npz 의 사본)과 지금 땅
U = unary_union([r['poly'].buffer(2.0) for r in palace_set.load()])
def z(g, x, y): c = g['gx'][1] - g['gx'][0]; return map_coordinates(g['z'], [(y - g['gy'][0]) / c, (x - g['gx'][0]) / c], order=1, mode='nearest')
def read(p):
    f = open(p, 'rb'); h = b''
    while not h.endswith(b'end_header\n'): h += f.readline()
    n, m = (int(l.split()[-1]) for l in h.decode().split('\n') if l.startswith('element')); V = np.frombuffer(f.read(n * 12), '<f4').reshape(-1, 3).copy(); F = np.frombuffer(f.read(m * 13), np.dtype([('n', 'u1'), ('i', '<i4', 3)]))['i']; return h, V, F
for k, nv, nf in (('tree_pine', 42, 80), ('tree_leaf', 42, 80), ('tree_trunk', 6, 6)):
    h, V, F = read(G / f'ply/{k}.ply'); B = V.reshape(-1, nv, 3); c = B.mean(1); ok = ~contains_xy(U, c[:, 0], c[:, 1]); B = B[ok] + np.stack([np.zeros((ok.sum(),)), np.zeros((ok.sum(),)), z(new, *c[ok, :2].T) - z(old, *c[ok, :2].T)], 1)[:, None]
    Q = (F.reshape(-1, nf, 3) - (np.arange(len(V) // nv) * nv)[:, None, None])[ok] + (np.arange(ok.sum()) * nv)[:, None, None]; V, F = B.reshape(-1, 3).astype('<f4'), Q.reshape(-1, 3).astype('<i4')
    with open(G / f'ply/{k}.ply', 'wb') as f:
        f.write(f'ply\nformat binary_little_endian 1.0\nelement vertex {len(V)}\nproperty float x\nproperty float y\nproperty float z\nelement face {len(F)}\nproperty list uchar int vertex_indices\nend_header\n'.encode()); f.write(V.tobytes()); r = np.empty(len(F), [('n', 'u1'), ('i', '<i4', 3)]); r['n'] = 3; r['i'] = F; f.write(r.tobytes())
    print(k, len(ok), '→', int(ok.sum()))
p = G / 'houses_1912.json'; J = json.load(open(p)); T = J['trees']; keep = [t for t in T if not contains_xy(U, t[0], t[1])]; print('나무 자리', len(T), '→', len(keep))
if len(keep) < len(T):
    for t in keep: t[2] = round(float(t[2] + z(new, np.array([t[0]]), np.array([t[1]]))[0] - z(old, np.array([t[0]]), np.array([t[1]]))[0]), 2)
    s = open(p).read(); J['trees'] = keep; json.dump(J, open(p, 'w'), ensure_ascii=False, separators=(',', ':') if ', ' not in s[:200] else None)
H = [h for h in J['houses'] if contains_xy(U, h[1], h[2])]; print('궁궐 건물에 걸린 민가', len(H))
