"""실측 자료가 없는 문 3채(명정문·선인문·월근문)의 지붕을 이번에 만든 행각과 같은 방법·같은 기와로 그린다.
기둥·문·기단·계단과 자리는 옛 모델 그대로 두고 지붕만 바꾼다. 돌려주는 것: 건물 가운데가 원점인 세모(geometry.bin, meta.json)"""
import json, pathlib, sys, types
import numpy as np
sys.path[:0] = ['blender/arch_model_1903_seoul']
import palace_build as B
OUT = pathlib.Path('out/palace_kan/scan2/gates'); OUT.mkdir(exist_ok=True)
src = open('blender/arch_model_1903_seoul/palace_pack.py').read(); ns = {'np': np, 'B': B}; i = src.index('TILE = {'); exec(src[i:src.index('\n', i)], ns); i = src.index('def uv(t, c):'); exec(src[i:src.index('\n\n\n', i)], ns)
# 이름: [종류, 지붕 가운데(x,z), 축의 방향(x,z), 벽 길이, 벽 폭, 처마 내밀기, 처마 높이, 지붕 높이, 옆으로 내민 길이]
G = {'w788188056': [('hip', (-.43, -1.56), (.063, .998), 12.55, 6.75, 3.05, 6.30, 3.75, 0)],
     'w613371838': [('gable', (-1.1, -2.30), (.178, .984), 6.75, 2.2, 2.55, 3.95, 1.75, 1.35)],
     'w613392455': [('gable', (1.7, -1.0), (.707, -.707), 3.45, 1.6, 2.0, 4.12, 1.30, 1.0), ('gable', (-1.1, 1.7), (.707, -.707), 2.9, 1.6, 1.75, 3.45, 1.15, .75)]}
META, BIN, pos = [], [], 0
for k, L_ in G.items():
    T, C, U, N = [], [], [], []
    for kind, c, ax, L, w, ov, ze, rise, ex in L_:
        m = B.Mesh()
        if kind == 'hip': B.roof_hip(m, L, w, ov, ze, rise, '팔작', True)
        else: B.roof_gable(m, -L / 2 - ex, L / 2 + ex, w, ov, ze, rise, (True, True), hall=True)
        t, mat = m.done(); wuv, n = ns['uv'](t, mat); u = np.array([ax[0], -ax[1]]) / np.hypot(*ax); v = np.array([-u[1], u[0]])
        p = t.reshape(-1, 3); xy = np.array([c[0], -c[1]]) + p[:, :1] * u + p[:, 1:2] * v
        T.append(np.c_[xy[:, 0], p[:, 2], -xy[:, 1]].reshape(-1, 3, 3)); C.append(mat); U.append(wuv)
    T, C, U = np.concatenate(T), np.concatenate(C), np.concatenate(U); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(n, axis=1); ok = a > 1e-7; T, C, U, n = T[ok], C[ok], U[ok], n[ok] / a[ok][:, None]; pr = []
    for m in range(9):
        q = C == m
        if q.any(): P = np.concatenate([T[q].reshape(-1, 3), np.repeat(n[q], 3, 0), U[q].reshape(-1, 2)], 1).astype('<f4'); BIN.append(P.tobytes()); pr.append(dict(mat=m, offset=pos, count=len(P))); pos += P.nbytes
    META.append(dict(id=k, prims=pr)); print(k, '세모', len(T), '범위', T.reshape(-1, 3).min(0).round(1), T.reshape(-1, 3).max(0).round(1))
(OUT / 'geometry.bin').write_bytes(b''.join(BIN)); json.dump(META, open(OUT / 'meta.json', 'w'))
