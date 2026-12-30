"""1903년 지도에 인쇄된 등고선만으로 땅 높이를 만든다.

- 줄 사이는 수직 벽이 아니라 비탈이다. 줄과 줄 사이에 새 등고선이나 새 판은 넣지 않는다.
- 청계천은 가장 낮은 곳(0단), 대학천은 인쇄된 물길을 따라 첫째 줄 아래에 둔다.
- 첫째 줄로만 둘러싸인 넓은 곳은 줄의 안쪽(산줄기)이면 줄보다 조금 높고 바깥쪽(골·들)이면 조금 낮다.
  어느 쪽이 높은지는 줄의 모양과 다음 줄의 자리로 정했고, 줄에서 멀어져도 반 단을 넘지 않는다. 이 값이 없으면 병원과 궁궐 터가 판판해진다.
- 단 사이 간격은 50척(15.15 m). 지도에 숫자가 없어 앞 조사(1줄 15～18 m)를 따른 값이다.
"""
import json, pathlib
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.ndimage import gaussian_filter
HERE = pathlib.Path(__file__).parent
STEP = 50 * .3030303
C = 4.0
X0, X1, Y0, Y1 = -1080, 1130, -1190, 1300
M = 40                                    # 가장자리 바깥 여유
nx, ny = int((X1 - X0 + 2 * M) / C) + 1, int((Y1 - Y0 + 2 * M) / C) + 1
gx, gy = X0 - M + np.arange(nx) * C, Y0 - M + np.arange(ny) * C
# 물길 (지도에 인쇄된 자리, 높이는 단 단위)
STREAMS = [
 [(-1120,-1118,.02),(-1000,-1138,.02),(-850,-1150,.02),(-700,-1135,.01),(-560,-1125,.0),(-380,-1112,.0),(-200,-1098,.0),(-50,-1080,.0),(100,-1030,.0),(300,-985,-.02),(500,-985,-.04),(700,-985,-.06),(900,-965,-.08),(1050,-945,-.1),(1170,-950,-.12)],   # 청계천
 [(132,-835,.09),(100,-770,.1),(70,-690,.13),(0,-610,.17),(-70,-520,.22)],
 [(430,-640,.13),(425,-520,.17),(372,-430,.22),(345,-330,.27),(318,-200,.33),(300,-50,.4),(280,100,.47),(262,240,.53),(245,400,.6),(225,520,.65),(195,600,.69),(178,665,.72),(140,710,.75),(130,850,.82),(95,960,.88),(80,1070,.92),(60,1200,.96)],  # 대학천
 [(-250,960,.86),(-190,880,.8),(-150,740,.75),(-100,620,.72),(-20,520,.68),(90,540,.67)],   # 성균관 쪽 물길(비각교)
 [(380,1330,-.05),(500,1230,-.12),(570,1130,-.18),(700,1080,-.22),(850,1110,-.28),(1000,1180,-.34),(1170,1235,-.4)],   # 성북천
]

HIGH = [(0,60),(170,-600),(-70,1060),(-540,-140),(-950,350),(-700,700)]   # 첫째 줄 안쪽
LOW = [(200,-200)]                                                       # 첫째 줄 바깥쪽

def prior(h, L):
    from PIL import Image, ImageDraw
    from scipy.ndimage import distance_transform_edt, label
    im = Image.new('L', (nx * 2, ny * 2)); d = ImageDraw.Draw(im)
    px = lambda p: ((p[0] - gx[0]) / C * 2, (p[1] - gy[0]) / C * 2)
    for o in L:
        P = [tuple(p) for p in o['pts']]
        if o['closed']: P.append(P[0])
        else:                                   # 모형 가장자리에서 끝난 줄은 밖까지 늘인다
            for a, b, at in ((P[1], P[0], 0), (P[-2], P[-1], len(P) + 1)):
                if min(b[0] - gx[0], gx[-1] - b[0], b[1] - gy[0], gy[-1] - b[1]) < 70:
                    n = np.hypot(b[0] - a[0], b[1] - a[1]) or 1
                    P.insert(at, (b[0] + (b[0] - a[0]) / n * 120, b[1] + (b[1] - a[1]) / n * 120))
        d.line([px(p) for p in P], fill=255, width=2)
    a = np.asarray(im) > 0
    lab, _ = label(~a); dist = distance_transform_edt(~a)[::2, ::2] * C / 2; lab = lab[::2, ::2]
    at = lambda p: lab[int((p[1] - gy[0]) / C), int((p[0] - gx[0]) / C)]
    hi, lo = [np.isin(lab, [at(p) for p in S]) for S in (HIGH, LOW)]
    print('구역', [(p, int(at(p))) for p in HIGH + LOW])
    assert not (hi & lo).any(), '첫째 줄이 끊겨 안팎이 섞였다'
    v = np.full(h.shape, np.nan)
    v[hi] = np.maximum(h, 1 + .5 * (1 - np.exp(-dist / 50)))[hi]
    v[lo] = np.minimum(h, 1 - .5 * (1 - np.exp(-dist / 85)))[lo]
    v[dist < 10] = np.nan
    return v

def solve(pr=None):
    L = json.load(open(HERE / 'data/contours_1903.json'))
    rows, cols, vals, rhs, r = [], [], [], [], 0
    N = nx * ny
    def pin(x, y, v, w):
        nonlocal r
        i, j = (x - gx[0]) / C, (y - gy[0]) / C
        i0, j0 = int(np.floor(i)), int(np.floor(j))
        if not (0 <= i0 < nx - 1 and 0 <= j0 < ny - 1): return
        a, b = i - i0, j - j0
        for di, dj, q in ((0, 0, (1 - a) * (1 - b)), (1, 0, a * (1 - b)), (0, 1, (1 - a) * b), (1, 1, a * b)):
            rows.append(r); cols.append((j0 + dj) * nx + i0 + di); vals.append(q * w)
        rhs.append(v * w); r += 1
    for o in L:
        for x, y in o['pts']: pin(x, y, o['k'], 6.)
    for s in STREAMS:
        s = np.array(s); t = np.r_[0, np.cumsum(np.hypot(*np.diff(s[:, :2], axis=0).T))]
        for u in np.arange(0, t[-1], 6): pin(*[np.interp(u, t, s[:, k]) for k in range(3)], 2.)
    if pr is not None:
        for j, i in zip(*np.nonzero(~np.isnan(pr[::2, ::2]))): pin(gx[2 * i], gy[2 * j], pr[2 * j, 2 * i], .28)
    A = sparse.csr_matrix((vals, (rows, cols)), (r, N)); b = np.array(rhs)
    # 휨(부드러운 봉우리와 골) + 당김(줄 사이에서 부풀지 않음)
    I = lambda n: sparse.identity(n, format='csr')
    D1 = lambda n: sparse.diags([-np.ones(n - 1), np.ones(n - 1)], [0, 1], (n - 1, n), format='csr')
    D2 = lambda n: sparse.diags([np.ones(n - 2), -2 * np.ones(n - 2), np.ones(n - 2)], [0, 1, 2], (n - 2, n), format='csr')
    K = lambda P, Q: sparse.kron(P, Q, format='csr')
    gxx, gyy, gxy = K(I(ny), D2(nx)), K(D2(ny), I(nx)), K(D1(ny), D1(nx))
    dx, dy = K(I(ny), D1(nx)), K(D1(ny), I(nx))
    S = gxx.T @ gxx + gyy.T @ gyy + 2 * gxy.T @ gxy + .012 * (dx.T @ dx + dy.T @ dy)
    H = (A.T @ A + .5 * S).tocsc()
    return splu(H).solve(A.T @ b).reshape(ny, nx)

if __name__ == '__main__':
    L = json.load(open(HERE / 'data/contours_1903.json'))
    h = solve(prior(solve(), L))
    from scipy.ndimage import map_coordinates
    P = np.array([(x, y, o['k']) for o in L for x, y in o['pts'] if X0 < x < X1 and Y0 < y < Y1])
    e = map_coordinates(h, [(P[:, 1] - gy[0]) / C, (P[:, 0] - gx[0]) / C], order=1) - P[:, 2]
    print('등고선 위 높이 차 평균 %.2f m, 최대 %.2f m' % (abs(e).mean() * STEP, abs(e).max() * STEP), '범위 %.2f～%.2f 단' % (h.min(), h.max()))
    np.savez_compressed(HERE / 'data/terrain_raw.npz', h=h.astype('f4'), gx=gx, gy=gy)
    from PIL import Image
    z = h * STEP; gyv, gxv = np.gradient(gaussian_filter(z, .5), C)
    sh = (1 + (.6 * -gxv * -1 + .6 * gyv * -1) * 1.0) / np.sqrt(1 + gxv ** 2 + gyv ** 2)
    im = np.clip(sh * 150, 0, 255)
    fr = np.abs(h * 1 - np.round(h)); im[(fr < .03)] *= .55
    Image.fromarray(im[::-1].astype('uint8')).resize((nx * 2, ny * 2)).save(HERE.parents[1] / 'out/intro_1903/terrain.png')
    for n, x, y in (('본관', 0, 0), ('종묘 정전', -440, -391), ('영녕전', -540, -290), ('인정전', -725, 60), ('영희전', 36, 220), ('혜화문', 430, 1045), ('흥인지문', 960, -815), ('낙산 꼭대기', 860, 290), ('성균관', -270, 850), ('종로 3가', -650, -885), ('홍화문', -226, 46), ('농포동', -640, -60)):
        print(n, '%.1f m' % (h[int((y - gy[0]) / C), int((x - gx[0]) / C)] * STEP))
