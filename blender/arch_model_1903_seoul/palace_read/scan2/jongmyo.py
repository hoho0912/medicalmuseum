"""종묘 정전(w170403802)과 전사청(w170403820)을 창경궁 전각과 같은 부재·기와로 그린다.
정전: 국가유산청 「2014년 문화유산 디지털세트 3차원 DB구축」의 정면도(A-04)·측면도(A-05)·지붕평면도(A-03)에 적힌 치수(m)를 쓴다. 높이 0은 월대면이다.
전사청: 치수가 적힌 도면을 찾지 못했다. 평면은 뷰어의 평면 자료(ㄷ자), 남쪽 채의 칸 수(6칸, 넷째 칸이 대문)와 1채로 이어진 지붕와 벽·문의 모양은 국가유산청 사진이다. 나머지 칸 수와 높이는 추정이다.
놓인 곳과 방향은 뷰어의 평면 자료 그대로다. 돌려주는 것: 건물 가운데가 원점인 세모(geometry.bin, meta.json)"""
import json, math, pathlib, sys
import numpy as np
sys.path[:0] = ['blender/arch_model_1903_seoul', 'scripts']
import palace_build as B, terrain_loader as tl
from palace_build import STONE, WALL, WOOD, GIWA, RIDGE, SOFFIT, PLANK, prof
RED, PINK, GREEN, LIME, BRICK = 9, 10, 11, 12, 13                 # 석간주를 칠한 벽, 분홍 벽, 초록 창호, 양성(흰 회)을 바른 마루, 벽돌
src = open('blender/arch_model_1903_seoul/palace_pack.py').read(); ns = {'np': np, 'B': B}; i = src.index('TILE = {'); exec(src[i:src.index('\n', i)], ns); i = src.index('def uv(t, c):'); exec(src[i:src.index('\n\n\n', i)], ns)
for k in (RED, PINK, GREEN, LIME): ns['TILE'][k] = 1.
ns['TILE'][BRICK] = ns['TILE'][STONE] * .3
D = tl.load_dem(era=0); GR = lambda x, z: float(tl.sample_dem(D, x, z)); BL = {b['id']: b for b in json.load(open('viewer/data/buildings.json'))}


def cyl(m, x, y, r, z0, z1, mat, n=12):                             # 둥근 기둥: 가운데가 조금 볼록하다(배흘림)
    zs = [z0, z0 + (z1 - z0) * .35, z1]; rs = [r * .97, r, r * .86]; a = [2 * math.pi * i / n for i in range(n + 1)]
    for (za, ra), (zb, rb) in zip(zip(zs, rs), zip(zs[1:], rs[1:])):
        for p, q in zip(a, a[1:]): m.quad((x + ra * math.cos(p), y + ra * math.sin(p), za), (x + ra * math.cos(q), y + ra * math.sin(q), za), (x + rb * math.cos(q), y + rb * math.sin(q), zb), (x + rb * math.cos(p), y + rb * math.sin(p), zb), mat)


def base_stone(m, x, y, r, z): m.box(x - r, x + r, y - r, y + r, z, z + .16, STONE)


def ridge_end(m, x, zr, sg):                                         # 취두
    m.box(min(x, x - sg * .75), max(x, x - sg * .75), -.17, .17, zr + .8, zr + 1.15, GIWA); m.box(min(x, x - sg * .32), max(x, x - sg * .32), -.17, .17, zr + 1.15, zr + 1.5, GIWA)


def figures(m, x, full, hw, z_e, rise, sy, n):                       # 내림마루의 잡상
    for i in range(n):
        y = hw - .55 - .55 * i; z = z_e + rise * prof(1 - y / full) + .16; m.box(x - .1, x + .1, sy * y - .1, sy * y + .1, z, z + .34, GIWA)


def boards(m, x, sg, ya, yb, zlo, full, z_e, rise, zlo2=None):       # 풍판: 옆면의 붉은 널. 세로 띠를 둔다
    ys = np.linspace(ya, yb, 25)
    for p, q in zip(ys, ys[1:]):
        zp, zq = (z_e + rise * prof(1 - abs(v) / full) - .04 for v in (p, q))
        if min(zp, zq) <= zlo: continue
        f = [(x, p, zlo), (x, q, zlo), (x, q, zq), (x, p, zp)]; m.quad(*(f if sg > 0 else f[::-1]), RED); w = .035; m.box(min(x, x + sg * .03), max(x, x + sg * .03), p - w, p + w, zlo, zp, WOOD)


def eaves(m, a, b, yw, ye, full, z_e, rise, thick, zb, mat=RED, fill=None):
    """벽선 yw 위를 지붕 밑까지 막고, 벽선에서 처마 끝 ye 까지 서까래를 건다"""
    s = 1 if ye > 0 else -1; und = lambda y: z_e + rise * prof(1 - abs(y) / full) - thick; o = yw - s * .12; lo, hi = sorted((yw, o)); m.box(*(fill or (a, b)), lo, hi, zb, und(o) + .02, mat)
    k = int((b - a) / .38); e = ye - s * .1
    for i in range(k + 1):
        x = a + .1 + (b - a - .2) * i / k; Q = [(yw, min(und(yw), z_e + rise * prof(1 - (abs(yw) - .1) / full) - thick) - .07), (e, und(e) - .03)]
        for w in (.055,):
            (y0, z0), (y1, z1) = Q; A = [(x - w, y0, z0 - .13), (x + w, y0, z0 - .13), (x + w, y1, z1 - .11), (x - w, y1, z1 - .11)]; Bq = [(x - w, y0, z0), (x + w, y0, z0), (x + w, y1, z1), (x - w, y1, z1)]; f = lambda *q: m.quad(*(q if s > 0 else q[::-1]), WOOD)
            f(A[3], A[2], A[1], A[0]); f(A[0], Bq[0], Bq[3], A[3]); f(A[1], A[2], Bq[2], Bq[1]); f(A[2], A[3], Bq[3], Bq[2])


def verge(m, xa, xb, ys, yn, full, z_e, rise, d=.06):
    """옆으로 내민 지붕의 밑면. xa～xb 사이를 아래에서 보이게 막는다"""
    a, b = sorted((xa, xb)); Y = np.linspace(-ys, yn, 15); z = lambda y: z_e + rise * prof(1 - abs(y) / full) - d
    for p, q in zip(Y, Y[1:]): m.quad((a, q, z(q)), (b, q, z(q)), (b, p, z(p)), (a, p, z(p)), RED)


def recolor(m, i0, a, b):
    for i in range(i0, len(m.m)):
        if m.m[i] == a: m.m[i] = b


def door(m, a, b, y, z0, z1):                                        # 신실의 두 짝 판문과 그 위의 벽
    c = (a + b) / 2; w = min(2.55, (b - a) - .7); h = 2.75
    m.box(a, b, y, y + .12, z0, z1, RED); m.box(c - w / 2 - .14, c + w / 2 + .14, y - .07, y, z0, z0 + h + .16, WOOD)
    for s in (-1, 1): m.box(min(c, c + s * w / 2) + .015, max(c, c + s * w / 2) - .015, y - .11, y - .07, z0 + .12, z0 + h, WOOD)
    m.box(c - .012, c + .012, y - .115, y - .108, z0 + .12, z0 + h, B.OPEN); m.box(c - w / 2 - .2, c + w / 2 + .2, y - .16, y - .04, z0 + h + .1, z0 + h + .3, WALL)       # 말아 올린 발


def stairs(m, x0, x1, y, z1, n=8):
    d = .32; h = z1 / n
    for i in range(n): m.box(x0 + .28, x1 - .28, y - d * (n - i), y, 0, h * (i + 1) - .02, STONE)
    for a in (x0, x1 - .28):                                          # 소맷돌
        p = [(y - d * n - .1, 0), (y, 0), (y, z1), (y - .25, z1), (y - d * n - .1, .35)]
        for x, rev in ((a, 0), (a + .28, 1)):
            for i in range(1, 4): t = [(x, *p[0]), (x, *p[i]), (x, *p[i + 1])]; m.tri(*(t if rev else t[::-1]), STONE)
        for (ya, za), (yb, zb) in zip(p[2:], p[3:]): m.quad((a, yb, zb), (a + .28, yb, zb), (a + .28, ya, za), (a, ya, za), STONE)


def jeongjeon():
    m = B.Mesh(); F = 2.0; YF, YD, YB = -7.0, -3.91, 7.06; YBw = 4.04; low = -2.4      # 기단 윗면, 앞기둥 줄, 문이 있는 줄, 본채 뒷벽, 옆방 뒷벽
    X = [-35.21 + 3.7063 * i for i in range(20)]; E = [35.21, 38.26, 41.96, 45.66]; Wt = [-45.47, -41.75, -38.06, -35.21]
    # 기단. 앞은 기둥에서 1.9 m, 뒤는 1.63 m 나온다
    m.box(-37.2, 37.2, YF - 1.9, YB + 1.63, low, F, STONE); m.box(-37.26, 37.26, YF - 1.96, YF - 1.5, F - .22, F + .004, STONE)
    for a, b in ((37.2, 46.9), (-46.7, -37.2)): m.box(a, b, YF - 1.7, YBw + 1.4, low, F - .03, STONE)
    for k in (2, 9, 16): stairs(m, X[k], X[k + 1], YF - 1.9, F)
    # 본채와 옆방: (칸 나눈 자리, 기둥 꼭대기, 뒷벽)
    for V, zt, yb, ends in ((X, 6.45, YB, (0, 0)), (E, 5.75, YBw, (0, 1)), (Wt, 5.75, YBw, (1, 0))):
        for j, x in enumerate(V):
            if V is not X and abs(abs(x) - 35.21) < .01: continue
            base_stone(m, x, YF, .42, F - .02); cyl(m, x, YF, .27, F + .1, zt, WOOD); cyl(m, x, YD, .25, F, zt + .5, WOOD, 10)
            m.box(x - .11, x + .11, YF, YD, zt - .5, zt - .12, WOOD)                       # 툇보
            m.box(x - .09, x + .09, YF - .75, YF - .2, zt - .28, zt - .05, WOOD); m.box(x - .095, x + .095, YF - .86, YF - .75, zt - .24, zt - .07, SOFFIT)     # 익공
        for a, b in zip(V, V[1:]):
            m.box(a, b, YF - .11, YF + .11, zt - .42, zt + .01, WOOD); door(m, a + .2, b - .2, YD, F, zt + .5)
            m.box(a, b, yb - .3, yb, F - .02, zt + .15, BRICK); m.box(a, b, yb - .2, yb - .06, zt + .15, zt + .75, WOOD)
        m.box(V[0], V[-1], YF - .16, YF + .16, zt, zt + .42, WOOD); m.box(V[0], V[-1], YF + .16, YD, zt + .16, zt + .24, SOFFIT, True)                           # 도리와 퇴칸 천장
        for x, on, sg in ((V[0], ends[0], -1), (V[-1], ends[1], 1)):
            if on:
                a, b = sorted((x, x + sg * .3)); m.box(a, b, YD, yb, F - .02, 6.75, BRICK)                  # 옆방 바깥 벽: 벽돌을 끝까지 쌓았다
    # 본채가 옆방보다 뒤로 나온 부분의 옆벽
    for sg in (-1, 1): a, b = sorted((sg * 35.21, sg * 35.51)); m.box(a, b, YBw - .3, YB, F, 6.6, BRICK)
    # 지붕. 앞 처마는 용마루에서 9.67 m, 뒤 처마는 9.20 m(옆방은 5.6 m)
    ze, rise, full = 7.25, 5.55, 9.67; i0 = len(m.m); B.roof_gable(m, -37.55, 37.55, 14.06, 2.64, ze, rise, (True, True), thick=.26, side=(.822, 1), hall=True, seg=7); recolor(m, i0, SOFFIT, RED); eaves(m, -36.9, 36.9, YF, -9.67, full, ze, rise, .26, 6.85); eaves(m, -36.9, 36.9, YB, 9.2, full, ze, rise, .26, 7.1); zr = ze + rise; m.box(-37.4, 37.4, -.19, .19, zr + .4, zr + .85, RIDGE)
    for sg in (-1, 1): ridge_end(m, sg * 37.45, zr, sg); figures(m, sg * 37.42, full, 9.67, ze, rise, -1, 7); figures(m, sg * 37.42, full, 9.2, ze, rise, 1, 3); boards(m, sg * 36.9, sg, -7.6, 7.4, 8.3, full, ze, rise); verge(m, sg * 36.9, sg * 37.5, 9.67, 9.2, full, ze, rise)
    zw, rw, fw = 6.25, 5.05, 9.33
    for a, b, en, sg in ((36.4, 47.95, (False, True), 1), (-47.6, -36.4, (True, False), -1)):
        i0 = len(m.m); lo, hi = (37.0, 47.2) if sg > 0 else (-46.85, -37.0); fl = (37., 45.8) if sg > 0 else (-45.6, -37.); eaves(m, lo, hi, YF, -9.33, fw, zw, rw, .24, 6.15, fill=fl); eaves(m, lo, hi, YBw, 5.6, fw, zw, rw, .24, 6.4, fill=fl)
        B.roof_gable(m, a, b, 14.06, 2.3, zw, rw, en, thick=.24, side=(-.62, 1), hall=True, seg=6); recolor(m, i0, SOFFIT, RED); z = zw + rw; m.box(a + (1.2 if sg > 0 else .1), b - (.1 if sg > 0 else 1.2), -.18, .18, z + .4, z + .8, RIDGE); o = b if sg > 0 else a
        ridge_end(m, o - sg * .1, z, sg); figures(m, o - sg * .13, fw, 9.33, zw, rw, -1, 5); figures(m, o - sg * .13, fw, 5.6, zw, rw, 1, 2); boards(m, o - sg * .75, sg, -6.9, 4.9, 6.75, fw, zw, rw); verge(m, o - sg * .75, o - sg * .05, 9.33, 5.6, fw, zw, rw)
    # 동월랑: 벽이 없는 기둥 5칸. 남북으로 길다. 서월랑은 뷰어의 땅 밖이어서 그리지 않는다
    n = B.Mesh(); f = 1.54; xs = (46.40, 50.77); xc = 48.585; ys = [-18.10, -15.31, -12.54, -9.77, -6.99, -3.91]
    m.box(xs[0] - .55, xs[1] + .55, ys[0] - .34 - .3, YF - 1.6, low, f, STONE); m.box(46.9, xs[1] + .55, YF - 1.6, ys[-1] + .4, low, f, STONE)
    for i, y in enumerate(ys):
        for x in xs: base_stone(m, x, y, .36, f - .02); cyl(m, x, y, .23, f + .1, 4.35, WOOD); 
        m.box(xs[0], xs[1], y - .12, y + .12, 4.0, 4.4, WOOD)
    for x in xs:
        m.box(x - .12, x + .12, ys[0], ys[-1], 4.05, 4.42, WOOD)
        for y in ys: s = 1 if x > xc else -1; m.box(min(x, x + s * .7), max(x, x + s * .7), y - .08, y + .08, 4.12, 4.34, SOFFIT)
    m.box(xs[0], xs[1], ys[-1] - .1, ys[-1] + .1, f, 4.4, RED); L = 17.43
    B.roof_gable(n, -L / 2, L / 2, 4.37, 1.87, 4.5, 2.85, (True, False), thick=.2, hall=True, seg=5); recolor(n, 0, SOFFIT, RED); [eaves(n, -L / 2 + .2, L / 2 - .3, s * 2.185, s * 4.055, 4.055, 4.5, 2.85, .2, 4.4, fill=(-L / 2 + 2.0, L / 2 - 1.1)) for s in (-1, 1)]; n.box(-L / 2 + .1, L / 2, -.16, .16, 7.75, 8.0, RIDGE); ridge_end(n, -L / 2 + .1, 7.35 - .35, -1); boards(n, -L / 2 + 1.95, -1, -2.18, 2.18, 4.41, 4.055, 4.5, 2.85); verge(n, -L / 2 + .05, -L / 2 + 2.0, 4.055, 4.055, 4.055, 4.5, 2.85)
    yc = -20.18 + L / 2
    for t, k in zip(n.v, n.m): m.tri(*[(xc - p[1], yc + p[0], p[2]) for p in t], k)      # 길이 방향(x)을 북쪽(y)으로 돌린다
    t, c = m.done(); c[c == RIDGE] = LIME; return t, c


def wall_bay(m, a, b, y, sg, z0, z1, kind, p=.2):
    """전사청의 1칸. 사진: 아래는 흰 벽, 위는 분홍 벽, 가운데 초록 두 짝 창. sg 는 바깥쪽"""
    x0, x1 = a + p / 2, b - p / 2; d = lambda u, v, o0, o1, s, t, k: m.box(u, v, min(y + sg * o0, y + sg * o1), max(y + sg * o0, y + sg * o1), s, t, k); c = (x0 + x1) / 2
    d(x0, x1, 0, .06, z1 - .2, z1, WOOD)
    if kind == 'gate':
        d(x0, x1, -.05, .0, z0 + 2.15, z1 - .2, PINK); d(x0, x1, 0, .06, z0 + 2.05, z0 + 2.2, WOOD); d(x0, x1, -.1, -.05, z0, z0 + 2.05, B.OPEN)
        for s in (-1, 1): d(min(c + s * .75, c + s * (x1 - c)), max(c + s * .75, c + s * (x1 - c)), -.05, .03, z0, z0 + 2.05, WOOD)
        for k in range(9): v = c - .72 + .18 * k; d(v - .025, v + .025, -.04, .0, z0, z0 + 1.0, WOOD)
        return
    if kind == 'fire': d(x0, x1, -.06, .04, z0, z0 + 1.25, STONE); d(x0, x1, -.05, 0, z0 + 1.25, z1 - .2, PINK); d(x0, x1, 0, .05, z0 + 1.22, z0 + 1.34, WOOD); return      # 화방벽
    if kind == 'store':
        d(x0, x1, -.06, .04, z0, z0 + 1.15, STONE); d(x0, x1, -.12, -.06, z0 + 1.15, z1 - .2, B.OPEN); d(x0, x1, 0, .05, z0 + 1.12, z0 + 1.26, WOOD); d(x0, x1, -.05, 0, z0 + 1.95, z1 - .2, PINK); d(x0, x1, 0, .05, z0 + 1.9, z0 + 2.0, WOOD)
        for k in range(int((x1 - x0) / .16)): v = x0 + .08 + .16 * k; d(v - .025, v + .025, -.03, .02, z0 + 1.2, z0 + 1.95, WOOD)
        return
    d(x0, x1, -.05, .0, z0, z0 + .5, WALL); d(x0, x1, -.05, .0, z0 + .5, z1 - .2, PINK); d(x0, x1, 0, .06, z0 + .48, z0 + .62, WOOD); h = min(z0 + 2.3, z1 - .36); d(x0, x1, 0, .06, h, h + .12, WOOD); w = min(.62, (x1 - x0) * .24)
    d(c - w - .08, c + w + .08, .0, .045, z0 + .62, h, WOOD)
    for s in (-1, 1): a0, b0 = sorted((c + s * .015, c + s * w)); d(a0, b0, .045, .07, z0 + .66, h - .04, GREEN); d(a0 + .1, b0 - .1, .07, .075, z0 + 1.05, h - .14, B.DOOR)


def wing(m, L, w, ov, H, fl, rise, bays, kinds, ends, low, ext=(0, 0), big=False, out=0):
    """맞배지붕 채 1개. bays: 칸 나눈 자리(0～L), kinds: {'s','n','e','w'}. ends: 드러난 옆면인지"""
    X = [v - L / 2 for v in bays]; h = w / 2; p = .24 if big else .2; z1 = fl + H; e = .45
    m.box(-L / 2 - e * ends[0], L / 2 + e * ends[1], -h - e, h + e, low, fl, STONE)
    for x in X:
        for y in (-h, h): m.box(x - p / 2, x + p / 2, y - p / 2, y + p / 2, fl, z1, WOOD); m.box(x - .2, x + .2, y - .2, y + .2, fl, fl + .12, STONE)
    for a, b, ks, kn in zip(X, X[1:], kinds['s'], kinds['n']):
        for k, y, sg in ((ks, -h, -1), (kn, h, 1)):
            if k: wall_bay(m, a, b, y, sg, fl, z1, k, p)
    for x, on, sg in ((X[0], ends[0], -1), (X[-1], ends[1], 1)):
        if on: a, b = sorted((x - .05, x + sg * .05)); m.box(a, b, -h, h, fl, fl + 1.4, STONE); m.box(a + .02, b - .02, -h, h, fl + 1.4, z1 + .3, PINK); m.box(a - .02, b + .02, -h, h, fl + 1.36, fl + 1.5, WOOD)
    m.box(X[0], X[-1], -h - .02, h + .02, z1, z1 + .26, WOOD); ze = z1 + .2 - rise * prof(ov / (h + ov)) * .55; L0, L1 = X[0] - (.75 if ends[0] else ext[0]), X[-1] + (.75 if ends[1] else ext[1])
    if out:
        for e, sel in ((.05, lambda y: y * out > 1e-6), (ext[1], lambda y: y * out < -1e-6)):
            q = B.Mesh(); B.roof_gable(q, L0, X[-1] + e, w, ov, ze, rise, ends, thick=.18, hall=False, seg=5)
            for t, k in zip(q.v, q.m):
                y = sum(p[1] for p in t) / 3; top = min(p[2] for p in t) > ze + rise - .2 and max(abs(p[1]) for p in t) < .2
                if (sel(y) and not top) or (top and e > 1): m.tri(*t, k)
    else: B.roof_gable(m, L0, L1, w, ov, ze, rise, ends, thick=.18, hall=False, seg=5)
    for s in (-1, 1): eaves(m, L0 + .15, (X[-1] if out else L1 - .15), s * h, s * (h + ov), h + ov, ze, rise, .18, z1 + .24)
    for x, on, sg in ((X[0], ends[0], -1), (X[-1], ends[1], 1)):
        if on: boards(m, x + sg * .06, sg, -h, h, z1 + .2, h + ov, ze, rise); verge(m, x, x + sg * .7, h + ov, h + ov, h + ov, ze, rise)


def frame(P, a, b):                                                  # 평면의 두 점에서 채의 축(뷰어 x, 북쪽 y)
    a, b = (np.array([P[k][0], -P[k][1]]) for k in (a, b)); u = (b - a) / np.hypot(*(b - a)); return a, u, float(np.hypot(*(b - a)))


META, BIN, pos = [], [], 0
def emit(key, parts):
    """parts: [(세모, 재질, 원점(뷰어 x, 북쪽 y), 축 u, 바닥 높이(해발))]"""
    global pos
    b = BL[key]; cx, cz = b['center']; g0 = GR(cx, cz); T, C, U = [], [], []
    for t, c, o, u, z in parts:
        n = np.array([-u[1], u[0]]); w, _ = ns['uv'](t, c); p = t.reshape(-1, 3); xy = np.asarray(o) + p[:, :1] * u + p[:, 1:2] * n; T.append(np.c_[xy[:, 0] - cx, p[:, 2] + z - g0, -xy[:, 1] - cz].reshape(-1, 3, 3)); C.append(c); U.append(w)
    T, C, U = np.concatenate(T), np.concatenate(C), np.concatenate(U); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(n, axis=1); ok = a > 1e-7; T, C, U, n = T[ok], C[ok], U[ok], n[ok] / a[ok][:, None]; pr = []
    for k in range(14):
        q = C == k
        if q.any(): P = np.concatenate([T[q].reshape(-1, 3), np.repeat(n[q], 3, 0), U[q].reshape(-1, 2)], 1).astype('<f4'); BIN.append(P.tobytes()); pr.append(dict(mat=int(k), offset=pos, count=len(P))); pos += P.nbytes
    OUT = pathlib.Path('out/palace_kan/scan2/jongmyo') / key; OUT.mkdir(parents=True, exist_ok=True); (OUT / 'geometry.bin').write_bytes(b''.join(BIN)); json.dump([dict(id=key, prims=pr)], open(OUT / 'meta.json', 'w')); BIN.clear(); pos = 0
    print(key, b['name'], '세모', len(T), '범위', T.reshape(-1, 3).min(0).round(1), T.reshape(-1, 3).max(0).round(1))


# 정전: 평면 자료의 앞줄(9→0)이 남쪽 선이다. 본채의 가운데와 지붕의 앞뒤 가운데를 평면 자료의 가운데에 놓는다
P = BL['w170403802']['plan']; a, u, L = frame(P, 9, 0); n = np.array([-u[1], u[0]]); pr = lambda k: ((np.array([P[k][0], -P[k][1]]) - a) @ u, (np.array([P[k][0], -P[k][1]]) - a) @ n)
s0, s1 = pr(5)[0], pr(4)[0]; dep = pr(4)[1]; print('평면 자료: 본채', round(s1 - s0, 1), '×', round(dep, 1), '전체', round(L, 1)); t, c = jeongjeon()
o = a + u * (s0 + s1) / 2 + n * (dep / 2 + .235); emit('w170403802', [(t, c, o, u, 42.1)])           # 지붕의 가운데(앞 9.67, 뒤 9.20)는 용마루에서 앞으로 0.235 m

# 전사청: 동쪽 채(남북으로 긴 채)와 남쪽·북쪽 채
P = BL['w170403820']['plan']; fl = 43.35; low = -1.6; parts = []; v = lambda k: np.array([P[k][0], -P[k][1]])
def piece(mk, o, u): m = B.Mesh(); mk(m); t, c = m.done(); parts.append((t, c, o, u, fl))
def even(L, n, wide=None):
    w = np.ones(n)
    if wide is not None: w[wide] = 1.25
    return [0, *np.cumsum(w / w.sum() * L)]
u = (v(1) - v(0)) / np.hypot(*(v(1) - v(0))); nn = np.array([-u[1], u[0]]); d7 = abs((v(7) - v(0)) @ nn); Lw = float((v(1) - v(0)) @ u); dE = abs((v(1) - v(6)) @ u) if abs((v(1) - v(6)) @ u) > 3 else 6.8     # 남쪽 채의 폭, 길이, 동쪽 채의 폭
print('전사청: 남쪽 채', round(Lw, 1), '×', round(d7, 1), '동쪽 채 폭', round(dE, 1), '길이', round(float(np.hypot(*(v(2) - v(1)))), 1))
w = d7 - 1.7; LS = Lw - dE + .3
# 남쪽 채: 사진에서 지붕 1채가 오른쪽 끝까지 이어지고 6칸이며 넷째 칸이 대문이다
piece(lambda m: wing(m, Lw - 1.5, w, .85, 2.35, 0, 1.55, even(Lw - 1.5, 6, 3), dict(s=['store', 'room', 'room', 'gate', 'room', 'room'], n=['room', 'store', 'room', 'gate', 'fire', 'fire']), (True, True), low), v(0) + u * Lw / 2 + nn * d7 / 2, u)
piece(lambda m: wing(m, LS - .75, w, .85, 2.35, 0, 1.55, even(LS - .75, 5), dict(s=['room', 'room', 'store', 'gate', 'room'], n=['fire', 'store', 'fire', 'fire', 'fire']), (True, False), low, (0, 3.2), out=1), v(3) + u * (.75 + (LS - .75) / 2) - nn * d7 / 2, u)
uE = (v(2) - v(1)) / np.hypot(*(v(2) - v(1))); LE = float(np.hypot(*(v(2) - v(1)))); s0 = d7 - .85; L2 = LE - .75 - s0        # 동쪽 채: 남쪽 채의 북쪽 벽에서 북쪽 끝까지
piece(lambda m: wing(m, L2, dE - 2.1, 1.05, 2.85, .12, 2.05, even(L2, 7), dict(s=['fire', 'room', 'room', 'store', 'room', 'fire', 'fire'], n=['room', 'room', 'room', 'gate', 'room', 'room', None]), (True, True), low, big=True), v(1) + uE * (s0 + L2 / 2) - u * dE / 2, uE)
emit('w170403820', parts)
