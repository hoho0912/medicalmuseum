"""동궐도형의 칸대로 그린 두 궁의 건물(palace_kan.json)을 모형 자리에 놓는다. 건물끼리 만나는 곳의 지붕을 잇고, 비탈에서는 칸의 경계에서 층지게 나눈다."""
import json, math, pathlib
import numpy as np
from shapely.geometry import Point, Polygon
from shapely.strtree import STRtree
import palace_build as B
HERE = pathlib.Path(__file__).parent
STEP_M = .7                                              # 이보다 높이 차가 크면 칸의 경계에서 나눠 놓는다


def load(own=False):
    R = [r for r in json.load(open(HERE / 'palace_kan.json')) if not r.get('뺌')]      # 건물이 아닌 것으로 가려진 칸은 뺀다
    for r in R:
        a, b = np.array(r['a']), np.array(r['b']); L = float(np.hypot(*(b - a))); u = (b - a) / L
        r.setdefault('지붕', '팔작')                      # 뷰어에 모델이 있는 전각(own)
        if r.get('이름') or r['지붕'] != '맞배': L = r['L']                                      # 전각은 척수대로
        k = L / r['L']; r['bx'] = [v * k for v in r['bx']]; r['L'] = L; r['mid'] = (a + b) / 2; r['u'] = u; r['n'] = np.array([-u[1], u[0]])
        r['poly'] = Polygon([r['mid'] + r['u'] * x * L / 2 + r['n'] * y * r['w'] / 2 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    return R


def joints(R):
    P = [r['poly'] for r in R]; T = STRtree(P)
    for i, r in enumerate(R):
        r['ends'], r['ext'], r['side'] = ['free', 'free'], [.0, .0], [1, 1]
        for e, sg in ((0, -1), (1, 1)):
            q = r['mid'] + r['u'] * sg * (r['L'] / 2 + .55); hit = [j for j in T.query(Point(q).buffer(.55)) if j != i and P[j].distance(Point(q)) < .5]
            if not hit: continue
            j = max(hit, key=lambda j: P[j].area); o = R[j]; c = abs(o['u'] @ r['u'])
            if c > .9:                                    # 이어진 채
                if o['w'] * 1.12 >= r['w'] and (o['지붕'] == '맞배'): r['ends'][e], r['ext'][e] = 'cont', .1
                elif o['지붕'] != '맞배': r['ends'][e], r['ext'][e] = 'cont', .7
            elif o['w'] * 1.12 >= r['w'] or o['지붕'] != '맞배':
                d = abs((o['mid'] - r['mid'] - r['u'] * sg * r['L'] / 2) @ o['n'] / max(.5, abs(r['u'] @ o['n']))); r['ends'][e], r['ext'][e] = 'join', float(min(d if o['지붕'] == '맞배' else 1.0, o['w'] / 2 + .6))
        for s, sg in ((0, 1), (1, -1)):                   # 나란히 붙은 채
            k = [any(j != i and abs(R[j]['u'] @ r['u']) > .9 and P[j].contains(p) for j in T.query(p)) for t in np.linspace(-.46, .46, 13) for p in [Point(r['mid'] + r['u'] * r['L'] * t + r['n'] * sg * (r['w'] / 2 + .6))]]
            if np.mean(k) > .5: r['side'][s] = .06
    return R


def narrow(r, R):
    """본채에 붙은 좁은 툇간 줄인가. 기댈 본채가 없으면 외쪽 지붕을 얹지 않고 1채로 그린다."""
    return r['w'] < 1.95 and not r.get('이름') and any(o is not r and o['w'] > r['w'] and o['poly'].contains(Point(r['mid'] + r['n'] * s * (r['w'] / 2 + .8))) for s in (1, -1) for o in R)


def lean(r, R):
    """퇴칸만 따로 남은 좁은 줄: 붙은 본채 처마 밑으로 들어가는 외쪽 지붕"""
    m = B.Mesh(); L, w = r['L'], r['w']; sg = 1
    for s in (1, -1):
        q = Point(r['mid'] + r['n'] * s * (w / 2 + .8))
        if any(o is not r and o['w'] > w and o['poly'].contains(q) for o in R): sg = s
    hi, lo = 2.75, 2.25; y = lambda v: v * sg
    m.box(-L / 2 - .2, L / 2 + .2, -w / 2 - .2, w / 2 + .2, -.3, .35, B.STONE)
    for x in r['bx']: m.box(x - L / 2 - .1, x - L / 2 + .1, *sorted((y(-w / 2) - .1, y(-w / 2) + .1)), .35, lo, B.WOOD)
    a, b = (-L / 2 - .15, y(-w / 2 - .5)), (L / 2 + .15, y(w / 2 + .1)); f = [(a[0], a[1], lo - .05), (b[0], a[1], lo - .05), (b[0], b[1], hi), (a[0], b[1], hi)]; f = f if sg > 0 else f[::-1]
    m.quad(*f, B.GIWA); m.quad(*[(x, yy, z - .16) for x, yy, z in f][::-1], B.SOFFIT); return m.done()


def pieces(r, ground):
    """땅 높이 차가 STEP_M 을 넘지 않게 칸의 경계에서 나눈다."""
    if r['지붕'] != '맞배' or r.get('이름'): return [(0, len(r['bx']) - 1)]
    x = [(a + b) / 2 - r['L'] / 2 for a, b in zip(r['bx'], r['bx'][1:])]; z = [float(ground(*(r['mid'] + r['u'] * v))) for v in x]; out, s = [], 0
    for i in range(1, len(z) + 1):
        if i == len(z) or max(z[s:i + 1]) - min(z[s:i + 1]) > STEP_M: out.append((s, i)); s = i
    return out


def place(ground, skip=()):
    R = joints(load()); out = []
    for r in R:
        if r.get('own') or r['id'] in skip: continue
        if narrow(r, R): parts = [(r, lean(r, R))]
        else:
            parts = []; pc = pieces(r, ground); n = len(r['bx']) - 1
            for a, b in pc:
                q = dict(r); x0, x1 = r['bx'][a], r['bx'][b]; q['bx'] = [v - x0 for v in r['bx'][a:b + 1]]; q['L'] = x1 - x0; q['mid'] = r['mid'] + r['u'] * ((x0 + x1) / 2 - r['L'] / 2); q['칸'] = {k: v[a:b] for k, v in (r.get('칸') or {}).items()} or None
                q['칸 번호'] = (a, b); en = [r['ends'][0] if a == 0 else 'free', r['ends'][1] if b == n else 'free']; ex = [r['ext'][0] if a == 0 else 0., r['ext'][1] if b == n else 0.]
                parts.append((q, B.build(q, en, ex, r['side'], q['칸'])))
        for q, (t, c) in parts: out.append((r, q, t, c))
    return out


def world(q, t):
    p = t.reshape(-1, 3); return q['mid'] + p[:, :1] * q['u'] + p[:, 1:2] * q['n'], p[:, 2]
