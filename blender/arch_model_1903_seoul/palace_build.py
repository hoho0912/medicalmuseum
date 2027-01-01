"""동궐도형의 칸대로 궁궐 건물 1채를 그린다.

palace_kan.json 의 채마다 칸을 나눈 자리에 기둥을 놓고, 기둥 사이에 벽·문·살림칸을 넣고, 폭 하나에 지붕 단면 하나를 얹는다.
있는 모델을 늘이거나 줄이지 않는다. 기둥·문틀·지붕마루의 굵기는 칸의 크기가 달라도 같다.
돌려주는 것: 세모 배열 (n,3,3) 과 재질 번호. 좌표는 채의 가운데가 원점이고 x 는 길이, y 는 폭, z 는 위(m).
"""
import math
import numpy as np
STONE, WALL, WOOD, DOOR, OPEN, GIWA, RIDGE, SOFFIT, PLANK = range(9)   # 돌, 회벽, 나무, 창호지 문, 트인 칸, 기와, 양성 바른 마루, 처마 밑, 판문·판벽
CHEOK = .303


class Mesh:
    def __init__(s): s.v, s.m = [], []
    def tri(s, a, b, c, m): s.v.append((a, b, c)); s.m.append(m)
    def quad(s, a, b, c, d, m): s.tri(a, b, c, m); s.tri(a, c, d, m)
    def box(s, x0, x1, y0, y1, z0, z1, m, bottom=False):
        p = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)): s.quad(p[a], p[b], p[b + 4], p[a + 4], m)
        s.quad(*p[4:], m)
        if bottom: s.quad(p[3], p[2], p[1], p[0], m)
    def done(s): return np.array(s.v, 'f8').reshape(-1, 3, 3), np.array(s.m, 'i1')


def prof(t, k=.36):                                      # 처마(0)에서 마루(1)까지의 물매. 마루 쪽이 가파른 오목한 선
    return (1 - k) * t + k * t * t


def spec(r):
    """채의 폭과 종류에서 정하는 치수"""
    w = r['w']; hall = r['지붕'] != '맞배' or bool(r.get('이름')); H = r['기둥척'] * CHEOK
    # 팔작지붕 전각의 처마·물매는 국가유산청 3차원 실측 전각(환경전·경춘전·양화당·통명전·함인정·숭문당)의 값을 따른다: 처마 내밀기 2.2～2.9 m, 지붕 높이 = 처마 폭 절반의 0.47～0.67
    big = r['지붕'].startswith('팔작') and w > 5.4
    ov = r.get('처마') or (min(2.9, 2.2 + max(0, w - 7.5) * .25) if big and w > 6.4 else 1.7 if big else 1.45 if hall and w > 7.5 else 1.15 if hall and w > 4.5 else .95 if w > 4.4 else .8)     # 처마 내밀기
    hb = r.get('기단', 1.0 if hall and w > 9 else .6 if hall else .35); beam = .55 if hall and w > 7.5 else .32
    rise = (w / 2 + ov) * (r.get('물매') or (.6 if big else .72 if hall else .66)); post = .42 if hall and w > 9 else .32 if hall else .22
    return dict(w=w, hall=hall, H=H, ov=ov, hb=hb, beam=beam, rise=rise, post=post, top=hb + H + beam)


def bay(m, x0, x1, y, sg, z0, z1, kind, p, axis='x'):
    """기둥 사이 1칸의 벽면. sg 는 바깥쪽 방향."""
    d = lambda a0, a1, off, b0, b1, mat: (m.box(a0, a1, min(y + sg * (off - .06), y + sg * off), max(y + sg * (off - .06), y + sg * off), b0, b1, mat) if axis == 'x'
                                          else m.box(min(y + sg * (off - .06), y + sg * off), max(y + sg * (off - .06), y + sg * off), a0, a1, b0, b1, mat))
    a, b = x0 + p / 2, x1 - p / 2; h = z1 - z0; w = b - a; f = .11
    lin = z0 + min(h * .8, 2.25)                          # 문 위 인방
    d(a, b, .02, z1 - .16, z1, WOOD)                      # 창방
    if kind == 'open':                                    # 廳·月廊: 앞이 트인 칸
        d(a, b, -w * .02 - .9, z0, z1 - .16, OPEN); return
    if kind == 'gate':                                    # 門: 두 짝 판문
        d(a, b, -.02, lin, z1 - .16, WALL); d(a, b, .02, lin - .14, lin, WOOD); c = (a + b) / 2
        d(a + f, c - .012, -.06, z0 + .1, lin - .14, PLANK); d(c + .012, b - f, -.06, z0 + .1, lin - .14, PLANK); d(a, a + f, .02, z0, lin, WOOD); d(b - f, b, .02, z0, lin, WOOD); d(a, b, .02, z0, z0 + .1, WOOD); return
    if kind == 'store':                                   # 庫: 판벽과 널문
        d(a, b, -.02, z0, z1 - .16, PLANK); d(a, b, .02, z0 + h * .45, z0 + h * .45 + .12, WOOD); d(a, b, .02, z0, z0 + .14, WOOD); return
    if kind == 'wall':                                    # 막힌 벽: 아래는 사괴석, 위는 회벽
        d(a, b, 0, z0, z0 + h * .42, STONE); d(a, b, -.02, z0 + h * .42, z1 - .16, WALL); d(a, b, .02, z0 + h * .42, z0 + h * .42 + .1, WOOD); return
    n = 4 if w > 2.9 else 2; s0 = z0 + (.42 if kind == 'room' else .12)      # 房: 머름 위 띠살문 / 廚 등
    d(a, b, -.02, lin, z1 - .16, WALL); d(a, b, .02, lin - .1, lin, WOOD); d(a, b, .02, z0, s0, WOOD)
    q = (w - .1) / n
    for i in range(n):
        u0 = a + .05 + q * i; d(u0 + .05, u0 + q - .05, -.03, s0 + .28, lin - .14, DOOR); d(u0, u0 + q, -.05, s0, lin - .1, WOOD)


def gable(m, x, hw, z_e, rise, sg, t_w, hall):            # 맞배지붕 옆면: 회벽 세모와 박공
    n = 8; ys = np.linspace(-hw, hw, 2 * n + 1); zs = [z_e + rise * prof(1 - abs(y) / hw) for y in ys]
    lim = t_w / 2
    P = [(y, z) for y, z in zip(ys, zs) if abs(y) <= lim + 1e-6] or [(0, z_e + rise)]
    if P[0][0] > -lim: P = [(-lim, z_e + rise * prof(1 - lim / hw))] + P + [(lim, z_e + rise * prof(1 - lim / hw))]
    return P


def roof_gable(m, L0, L1, w, ov, z_e, rise, ends, thick=.2, side=(1, 1), hall=False, seg=5):
    """맞배지붕. ends 는 양 끝이 드러난 옆면인지(True) 다른 지붕으로 들어가는지(False)."""
    hw = [w / 2 + ov * side[0], w / 2 + ov * side[1]]; full = w / 2 + ov
    for s, sg in ((0, 1), (1, -1)):
        ys = np.linspace(1, 0, seg + 1) * hw[s]; zs = [z_e + rise * prof(1 - y / full) for y in ys]
        for i in range(seg):
            a, b, c, d = (L0, sg * ys[i], zs[i]), (L1, sg * ys[i], zs[i]), (L1, sg * ys[i + 1], zs[i + 1]), (L0, sg * ys[i + 1], zs[i + 1])
            m.quad(a, b, c, d, GIWA) if sg < 0 else m.quad(d, c, b, a, GIWA)
        a, b = (L0, sg * hw[s], zs[0]), (L1, sg * hw[s], zs[0]); lo = lambda p: (p[0], p[1], p[2] - thick); iy = w / 2 - .1; iz = z_e + rise * prof(1 - iy / full) - thick
        if side[s] > .3:
            q = [lo(a), lo(b), b, a]; m.quad(*(q if sg < 0 else q[::-1]), GIWA)
            q = [(L0, sg * iy, iz), (L1, sg * iy, iz), lo(b), lo(a)]; m.quad(*(q if sg < 0 else q[::-1]), SOFFIT)
    zr = z_e + rise; rh = .5 if hall else .3; rw = .34 if hall else .24; mat = RIDGE if hall else GIWA
    m.box(L0 + (.1 if ends[0] else 0), L1 - (.1 if ends[1] else 0), -rw / 2, rw / 2, zr - .12, zr + rh, mat)
    for x, on, sg in ((L0, ends[0], -1), (L1, ends[1], 1)):
        if not on: continue
        for s, ss in ((0, 1), (1, -1)):                   # 박공널과 내림마루
            ys = np.linspace(1, 0, seg + 1) * hw[s]; zs = [z_e + rise * prof(1 - y / full) for y in ys]
            for i in range(seg):
                p, q = (x, ss * ys[i], zs[i]), (x, ss * ys[i + 1], zs[i + 1]); dn = lambda p, h: (p[0], p[1], p[2] - h)
                f = [dn(p, .42), dn(q, .42), q, p]; m.quad(*(f if (sg > 0) == (ss < 0) else f[::-1]), WOOD)
                x2 = x - sg * .26; up = lambda p, h: (p[0], p[1], p[2] + h); P, Q = up(p, .16), up(q, .16); P2, Q2 = (x2, P[1], P[2]), (x2, Q[1], Q[2])
                f = [P, Q, Q2, P2]; m.quad(*(f if (sg > 0) == (ss < 0) else f[::-1]), mat); f = [p, q, Q, P]; m.quad(*(f if (sg > 0) == (ss < 0) else f[::-1]), mat)
                f = [(x2, q[1], q[2]), (x2, p[1], p[2]), P2, Q2]; m.quad(*(f if (sg > 0) == (ss < 0) else f[::-1]), mat)


def roof_hip(m, L, w, ov, z_e, rise, kind, hall=True, seg=6):
    """팔작·우진각·모임지붕. 처마 끝은 모서리로 갈수록 들린다. 팔작의 합각은 벽선 위에 놓인다(실측 전각은 용마루 길이가 벽 길이와 같다)."""
    hx, hy = L / 2 + ov, w / 2 + ov; cut = {'팔작': min(.52, (ov - .1) / (w / 2 + ov)), '우진각': 1., '모임': 1.}[kind]; lift = .12 * min(hx, hy) ** .5 + .12
    if kind == '모임' and abs(hx - hy) < .6: hx2 = 0
    run = hy                                                                                   # 경사면이 안으로 들어가는 길이
    def ring(t):                                          # t: 처마에서 안으로 들어간 비율(0～cut)
        return hx - run * t, hy * (1 - t), z_e + rise * prof(t)
    N = 8
    def edge(t, sx):                                      # 한 바퀴의 점. 모서리가 들린다
        X, Y, Z = ring(t); k = lift * (1 - t) ** 2; out = []
        for u in np.linspace(-1, 1, N + 1): out.append((u * X, -Y, Z + k * abs(u) ** 4))
        for u in np.linspace(-1, 1, N + 1)[1:]: out.append((X, u * Y, Z + k * abs(u) ** 4))
        for u in np.linspace(1, -1, N + 1)[1:]: out.append((u * X, Y, Z + k * abs(u) ** 4))
        for u in np.linspace(1, -1, N + 1)[1:-1]: out.append((-X, u * Y, Z + k * abs(u) ** 4))
        return out
    T = np.linspace(0, cut, seg + 1); R = [edge(t, 1) for t in T]
    for a, b in zip(R, R[1:]):
        for i in range(len(a)): j = (i + 1) % len(a); m.quad(a[i], a[j], b[j], b[i], GIWA)
    e = R[0]; lo = [(x, y, z - .24) for x, y, z in e]; inn = [(x * (L / 2) / hx, y * (w / 2) / hy, z_e - .05) for x, y, z in e]
    for i in range(len(e)): j = (i + 1) % len(e); m.quad(lo[i], lo[j], e[j], e[i], GIWA); m.quad(inn[i], inn[j], lo[j], lo[i], SOFFIT)
    zr = z_e + rise; mr = RIDGE if hall else GIWA
    def bar(p, q, h=.34, wd=.3):                          # 추녀마루·내림마루
        p, q = np.array(p), np.array(q); d = (q - p)[:2]; d = d / (np.hypot(*d) + 1e-9); n = np.array([-d[1], d[0], 0]) * wd / 2; u = np.array([0, 0, h]); A, B = [p - n - [0, 0, .1], q - n - [0, 0, .1], q + n - [0, 0, .1], p + n - [0, 0, .1]], [p - n + u, q - n + u, q + n + u, p + n + u]
        for i in range(4): j = (i + 1) % 4; m.quad(tuple(A[i]), tuple(A[j]), tuple(B[j]), tuple(B[i]), mr)
        m.quad(*(tuple(v) for v in B), mr)
    for c in (0, N, 2 * N, 3 * N):
        for a, b in zip(R, R[1:]): bar(a[c], b[c])
    if kind == '모임':
        X = ring(1)[0]
        if X > .3: m.box(-X, X, -.17, .17, zr - .1, zr + .42, mr)
        else: m.box(-.3, .3, -.3, .3, zr - .1, zr + .55, mr)
        return
    if kind == '우진각': X = ring(1)[0]; m.box(-X, X, -.18, .18, zr - .12, zr + .62, mr); return
    X, Y, Z = ring(cut); g = X - .15; seg2 = 4            # 합각 위의 맞배 부분
    ys = np.linspace(1, 0, seg2 + 1) * Y; zs = [z_e + rise * prof(1 - y / hy) for y in ys]; Xo = X + .35
    for sg in (1, -1):
        for i in range(seg2):
            a, b, c, d = (-Xo, sg * ys[i], zs[i]), (Xo, sg * ys[i], zs[i]), (Xo, sg * ys[i + 1], zs[i + 1]), (-Xo, sg * ys[i + 1], zs[i + 1]); m.quad(a, b, c, d, GIWA) if sg < 0 else m.quad(d, c, b, a, GIWA)
            for sx in (-1, 1): bar((sx * (Xo - .18), sg * ys[i], zs[i]), (sx * (Xo - .18), sg * ys[i + 1], zs[i + 1]), .3, .3)
    for sx in (-1, 1):
        for i in range(seg2):
            for sg in (1, -1):
                q = [(sx * g, sg * ys[i], Z), (sx * g, sg * ys[i + 1], Z), (sx * g, sg * ys[i + 1], zs[i + 1]), (sx * g, sg * ys[i], zs[i])]; m.quad(*(q if (sx > 0) == (sg < 0) else q[::-1]), WALL)
                q = [(sx * Xo, sg * ys[i], zs[i] - .4), (sx * Xo, sg * ys[i + 1], zs[i + 1] - .4), (sx * Xo, sg * ys[i + 1], zs[i + 1]), (sx * Xo, sg * ys[i], zs[i])]; m.quad(*(q if (sx > 0) == (sg < 0) else q[::-1]), WOOD)
    if hall != 'no_ridge': m.box(-Xo, Xo, -.2, .2, zr - .12, zr + .6, mr)


def body(m, bx, by, z0, H, p, kinds, hall, ends, L, w, round_=False):
    """기둥과 벽면. kinds['s'|'n'] 은 앞뒤 긴 면의 칸마다, 옆면은 막힌 벽."""
    X = [v - L / 2 for v in bx]; Y = [v - w / 2 for v in by]; z1 = z0 + H
    for x in X:
        for y in (Y[0], Y[-1]): m.box(x - p / 2, x + p / 2, y - p / 2, y + p / 2, z0, z1, WOOD)
    for y in Y[1:-1]:
        for x in (X[0], X[-1]): m.box(x - p / 2, x + p / 2, y - p / 2, y + p / 2, z0, z1, WOOD)
    for i, (a, b) in enumerate(zip(X, X[1:])):
        for key, y, sg in (('s', Y[0], -1), ('n', Y[-1], 1)): bay(m, a, b, y, sg, z0, z1, kinds[key][i], p)
    for x, sg, on in ((X[0], -1, ends[0]), (X[-1], 1, ends[1])):
        if on:
            for a, b in zip(Y, Y[1:]): bay(m, a, b, x, sg, z0, z1, 'wall' if not hall else 'room', p, 'y')


def build(r, ends=('free', 'free'), ext=(0., 0.), side=(1, 1), kinds=None, skirt=0.):
    """r: palace_kan.json 의 채. ends: 'free'(드러난 옆면) | 'join'(다른 채로 들어감). ext: 지붕을 더 내는 길이. skirt: 기단을 땅으로 더 내리는 깊이."""
    if r['지붕'] == '육모': return hexa(r, skirt)
    m = Mesh(); s = spec(r); L, w = r['L'], r['w']; bx, by = r['bx'], r['by']; n = len(bx) - 1; hw = w / 2
    kinds = kinds or r.get('칸') or {}; dflt = 'room' if s['hall'] else 'room'
    K = {k: (kinds.get(k) or [dflt] * n) for k in ('s', 'n')}; fr = [e == 'free' for e in ends]
    e = (.5 if s['hall'] else .4) if skirt < 1.0 else .25; ex = [e if f else 0 for f in fr]
    lo = -.45 if skirt > 1.2 else -skirt - .3              # 비탈에 높이 쌓은 밑은 벽선에 맞춘 축대로 둔다
    m.box(-L / 2 - ex[0], L / 2 + ex[1], -hw - e * (side[1] > .3), hw + e * (side[0] > .3), lo, s['hb'], STONE)
    if skirt > 1.2: m.box(-L / 2 - .06 * fr[0], L / 2 + .06 * fr[1], -hw - .06, hw + .06, -skirt - .3, lo, STONE)
    if s['hall'] and w > 9: m.box(-L / 2 - 2.2, L / 2 + 2.2, -hw - 2.2, hw + 2.2, -skirt - .3, s['hb'] * .5, STONE)
    kind = r['지붕'].split('·')[0]; two = r.get('층', 1) == 2; z0 = s['hb']
    if two and r.get('이름') in ('인정전', '돈화문'):            # 중층: 아래층 지붕 위에 안으로 들인 위층
        body(m, bx, by, z0, s['H'], s['post'], K, True, fr, L, w); z_e = s['top'] - .1; hx, hy = L / 2 + s['ov'], hw + s['ov']; inx = 1.9 if r['이름'] == '인정전' else 1.3; rr = (s['ov'] + inx) * .62
        a = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]; b = [(-L / 2 + inx, -hw + inx), (L / 2 - inx, -hw + inx), (L / 2 - inx, hw - inx), (-L / 2 + inx, hw - inx)]; lf = .4
        for i in range(4):
            j = (i + 1) % 4; q = 8; P = [np.array(a[i]) + (np.array(a[j]) - a[i]) * t for t in np.linspace(0, 1, q + 1)]; Q = [np.array(b[i]) + (np.array(b[j]) - b[i]) * t for t in np.linspace(0, 1, q + 1)]; up = [lf * abs(2 * t - 1) ** 4 for t in np.linspace(0, 1, q + 1)]
            for k in range(q):
                A, B, C, D = (*P[k], z_e + up[k]), (*P[k + 1], z_e + up[k + 1]), (*Q[k + 1], z_e + rr), (*Q[k], z_e + rr); m.quad(A, B, C, D, GIWA); lo = lambda v: (v[0], v[1], v[2] - .24); m.quad(lo(A), lo(B), B, A, GIWA)
                I = [(p_[0] * (L / 2) / hx, p_[1] * hw / hy, z_e) for p_ in (A, B)]; m.quad(I[0], I[1], lo(B), lo(A), SOFFIT)
        H2 = s['H'] * (.42 if r['이름'] == '인정전' else .5); z1 = z_e + rr - .2; L2, w2 = L - 2 * inx, w - 2 * inx
        body(m, [0] + [v - inx for v in bx[1:-1]] + [L2], [0, w2], z1, H2 + .3, s['post'] * .85, dict(s=['room'] * n, n=['room'] * n), True, (True, True), L2, w2)
        roof_hip(m, L2, w2, s['ov'], z1 + H2 + .3 + s['beam'] - .1, (w2 / 2 + s['ov']) * .74, kind); return m.done()
    body(m, bx, by, z0, s['H'], s['post'], K, s['hall'], fr, L, w); z = z0 + s['H']
    if two: m.box(-L / 2 - .5, L / 2 + .5, -hw - .5, hw + .5, z, z + .22, WOOD, True); body(m, bx, by, z + .22, s['H'] * .85, s['post'] * .9, dict(s=['open' if i % 2 else 'room' for i in range(n)], n=['room'] * n), True, fr, L, w); z += .22 + s['H'] * .85
    m.box(-L / 2, L / 2, -hw, hw, z, z + s['beam'], WOOD, True)                             # 도리와 공포가 놓이는 띠
    z_e = z + s['beam'] - .1 - s['rise'] * prof(s['ov'] / (hw + s['ov'])) * .55
    if r.get('끝팔작') is not None:                        # 전각 옆에 붙은 낮은 채: 바깥 끝만 팔작이고, 안쪽 끝은 전각의 옆벽에서 끊는다
        h = Mesh(); Lx = 2 * L + 8; roof_hip(h, Lx, w, s['ov'], z_e, s['rise'], '팔작'); sg = -1 if r['끝팔작'] == 0 else 1; cx = sg * (L - Lx) / 2; lim = L / 2 + .15
        for t, k in zip(h.v, h.m):                        # 안쪽 끝을 넘는 면은 자른다
            P = [(x + cx, y, zz) for x, y, zz in t]; f = lambda p: lim + sg * p[0]; Q = []
            for p, q in zip(P, P[1:] + P[:1]):
                if f(p) >= 0: Q.append(p)
                if (f(p) >= 0) != (f(q) >= 0): v = f(p) / (f(p) - f(q)); Q.append(tuple(p[i] + (q[i] - p[i]) * v for i in range(3)))
            for i in range(1, len(Q) - 1): m.tri(Q[0], Q[i], Q[i + 1], k)
    elif kind == '맞배':
        ov2 = .9 if s['hall'] else .7; oe = r.get('끝처마') or (ov2, ov2); L0, L1 = -L / 2 - (oe[0] if fr[0] else ext[0]), L / 2 + (oe[1] if fr[1] else ext[1])
        roof_gable(m, L0, L1, w, s['ov'], z_e, s['rise'], fr, side=side, hall=s['hall'])
        full = hw + s['ov']; zt = z + s['beam'] - .02
        for x, sg, on in ((-L / 2 + .03, -1, fr[0]), (L / 2 - .03, 1, fr[1])):                # 옆면 세모벽. 도리 끝 면보다 3cm 안쪽(같은 면에 겹치면 깜박인다)
            if on:
                ys = np.linspace(-hw, hw, 9); q = [z_e + s['rise'] * prof(1 - abs(y) / full) - .06 for y in ys]
                for i in range(8):
                    f = [(x, ys[i], zt - .1), (x, ys[i + 1], zt - .1), (x, ys[i + 1], max(q[i + 1], zt - .1)), (x, ys[i], max(q[i], zt - .1))]; m.quad(*(f if sg > 0 else f[::-1]), WALL)
    else: roof_hip(m, L, w, s['ov'], z_e, s['rise'], kind, 'no_ridge' if '무량각' in r['지붕'] else s['hall'] or kind == '모임')
    return m.done()


def hexa(r, skirt=0.):
    """육모정: 여섯 기둥과 여섯 면의 지붕"""
    m = Mesh(); R = r['육각']; H = r['기둥척'] * CHEOK; th = [math.radians(r['돌림'] + 60 * i) for i in range(6)]; P = lambda k, z: [(k * math.cos(t), k * math.sin(t), z) for t in th]
    b0, b1 = P(R + .7, -skirt - .3), P(R + .7, .5); e = P(R + 1.15, .5 + H + .1); lo = P(R + 1.15, .5 + H - .1); inn = P(R, .5 + H + .15); rise = (R + 1.15) * .78
    for i in range(6):
        j = (i + 1) % 6; m.quad(b0[i], b0[j], b1[j], b1[i], STONE); m.tri(b1[i], b1[j], (0, 0, .5), STONE); m.quad(lo[i], lo[j], e[j], e[i], GIWA); m.quad(inn[i], inn[j], lo[j], lo[i], SOFFIT)
        x, y = R * math.cos(th[i]), R * math.sin(th[i]); m.box(x - .13, x + .13, y - .13, y + .13, .5, .5 + H + .15, WOOD)
        a, b = (R * math.cos(th[i]), R * math.sin(th[i])), (R * math.cos(th[j]), R * math.sin(th[j])); m.quad((*a, .5), (*b, .5), (*b, 1.0), (*a, 1.0), WOOD); m.quad((*a, .2 + H), (*b, .2 + H), (*b, .65 + H), (*a, .65 + H), WOOD)
        T = np.linspace(0, 1, 6); pt = lambda q, t: ((1 - t) * q[0], (1 - t) * q[1], q[2] + rise * prof(t))
        for s, t in zip(T, T[1:]): m.quad(pt(e[i], s), pt(e[j], s), pt(e[j], t), pt(e[i], t), GIWA)
    z = .5 + H + .1 + rise; m.box(-.28, .28, -.28, .28, z - .15, z + .6, RIDGE); return m.done()


def height(r): s = spec(r); return s['top'] + s['rise']
