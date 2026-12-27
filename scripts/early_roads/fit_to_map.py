#!/usr/bin/python3
"""도로 중심선과 폭을 지도에 그려진 길의 양쪽 선에 맞춘다.

씨앗 선(기존 도로 JSON 또는 사람이 지도에서 읽은 대략의 선)마다 직각 방향으로 지도의 어두운 선을 읽어,
길의 왼쪽 선과 오른쪽 선을 한꺼번에 찾고(동적 계획법) 그 가운데를 중심선으로, 두 선 사이를 폭으로 적는다.
갈림길과 모퉁이에서는 앞뒤 구간의 직선을 이어 만난 점을 쓰고, 다른 길에 닿아 있던 끝점은 맞춘 길 위로 옮긴다.

사용: /usr/bin/python3 scripts/early_roads/fit_to_map.py <지도키> <씨앗 JSON> <출력 JSON>
길마다 줄 수 있는 칸(JSON): "fit": {"mode": "edges"|"fill"|"keep", "ch": 0|1, "w": [최소, 최대], "r": 찾는 반경}
  edges = 두 줄로 그린 길, fill = 색을 채운 길("rgb" 색), keep = 손으로 읽은 선을 그대로 씀
"""
import json, math, os, sys
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
X0, Z0, SPAN = -480.0, -440.0, 1600.0
STEP = 0.5     # 직각 방향으로 읽는 간격(m)
ALONG = 2.5    # 길을 따라 읽는 간격(m)


def box_mean(a, r):
    p = np.pad(a, ((r + 1, r), (r + 1, r)), mode="edge").cumsum(0).cumsum(1)
    n = 2 * r + 1
    return (p[n:, n:] - p[:-n, n:] - p[n:, :-n] + p[:-n, :-n]) / (n * n)


class MapImage:
    def __init__(self, path):
        im = Image.open(path).convert("RGB")
        if im.width > 3200:
            im = im.resize((3200, 1760), Image.LANCZOS)
        self.rgb = np.asarray(im, dtype=np.float64)
        self.k = im.width / SPAN
        self.dark = {}

    def darkness(self, ch):
        if ch not in self.dark:
            a = self.rgb[:, :, ch]
            self.dark[ch] = np.clip((box_mean(a, int(9 * self.k)) - a) / 70.0, 0, 1)
        return self.dark[ch]

    def sample(self, arr, x, z):
        u = np.clip((x - X0) * self.k - 0.5, 0, arr.shape[1] - 1.001)
        v = np.clip((z - Z0) * self.k - 0.5, 0, arr.shape[0] - 1.001)
        i, j = v.astype(int), u.astype(int)
        fv, fu = v - i, u - j
        if arr.ndim == 3:
            fv, fu = fv[..., None], fu[..., None]
        return (arr[i, j] * (1 - fv) * (1 - fu) + arr[i, j + 1] * (1 - fv) * fu
                + arr[i + 1, j] * fv * (1 - fu) + arr[i + 1, j + 1] * fv * fu)


def resample(pts, step):
    out = []
    for i in range(len(pts) - 1):
        (x1, z1), (x2, z2) = pts[i], pts[i + 1]
        n = max(1, int(round(math.hypot(x2 - x1, z2 - z1) / step)))
        out += [(x1 + (x2 - x1) * t / n, z1 + (z2 - z1) * t / n) for t in range(n)]
    return np.array(out + [tuple(pts[-1])], dtype=float)


def split_legs(pts, deg=32):
    legs, cur = [], [pts[0]]
    for i in range(1, len(pts)):
        cur.append(pts[i])
        if i < len(pts) - 1:
            a = math.atan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0])
            b = math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0])
            if abs((b - a + math.pi) % (2 * math.pi) - math.pi) > math.radians(deg):
                legs.append(cur)
                cur = [pts[i]]
    legs.append(cur)
    return legs


def fit_leg(m, leg, opt, w0, trim0, trim1):
    """한 구간을 맞춰 (중심선 점, 폭 배열, 두 선이 잡힌 비율)을 돌려준다."""
    s = resample(leg, ALONG)
    L = float(np.hypot(*np.diff(s, axis=0).T).sum())
    d = np.gradient(s, axis=0) if len(s) > 1 else np.zeros_like(s)
    if len(s) > 4:   # 꺾인 곳에서 직각 방향이 튀지 않게 고른다
        k = np.ones(3) / 3
        d = np.stack([np.convolve(np.pad(d[:, c], 1, mode="edge"), k, "valid") for c in (0, 1)], 1)
    d /= np.maximum(np.hypot(d[:, 0], d[:, 1])[:, None], 1e-9)
    nrm = np.stack([-d[:, 1], d[:, 0]], 1)
    R = float(opt.get("r", 9.0))
    wmin, wmax = opt.get("w") or (max(3.0, w0 * 0.6), max(11.0, w0 * 1.9))
    half = R + wmax / 2
    off = np.arange(-half, half + 1e-6, STEP)
    P = s[:, None, :] + nrm[:, None, :] * off[None, :, None]
    if opt.get("mode") == "fill":
        c = np.array(opt["rgb"], float)
        col = m.sample(m.rgb, P[..., 0], P[..., 1])
        ins = np.clip(1 - np.abs(col - c).sum(-1) / float(opt.get("tol", 120)), 0, 1) * 2 - 1
        cum = np.cumsum(ins, 1) * STEP
        score = lambda i, j: (cum[:, j] - cum[:, i]) / 6.0
        edge = None
    else:
        D = m.sample(m.darkness(int(opt.get("ch", 0))), P[..., 0], P[..., 1])
        edge = np.maximum(D, 0.6 * np.maximum(np.roll(D, 1, 1), np.roll(D, -1, 1)))
        cum = np.cumsum(D, 1)
        inner = float(opt.get("inner", 1.4))
        def score(i, j):
            e = np.maximum(j - i - 3, 1)
            return edge[:, i] + edge[:, j] - inner * (cum[:, np.maximum(j - 2, 0)] - cum[:, i + 1]) / e
    n = len(off)
    I, J = [], []
    for i in range(n):
        for j in range(i + int(wmin / STEP), min(n, i + int(wmax / STEP) + 1)):
            if abs((off[i] + off[j]) / 2) <= R:
                I.append(i); J.append(j)
    I, J = np.array(I), np.array(J)
    prior = np.abs((off[I] + off[J]) / 2) / R * float(opt.get("prior", 0.25)) + (off[J] - off[I]) / wmax * 0.12
    S = score(I, J) - prior[None, :]
    idx = -np.ones((n, n), int)
    idx[I, J] = np.arange(len(I))
    moves = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    best, back = S[0].copy(), []
    for t in range(1, len(s)):
        cand = np.full((len(moves), len(I)), -1e9)
        src = np.zeros((len(moves), len(I)), int)
        for q, (a, b) in enumerate(moves):
            pi, pj = I - a, J - b
            ok = (pi >= 0) & (pj >= 0) & (pi < n) & (pj < n)
            k = np.where(ok, idx[np.clip(pi, 0, n - 1), np.clip(pj, 0, n - 1)], -1)
            g = k >= 0
            cand[q, g] = best[k[g]] - 0.10 * (abs(a) + abs(b)) - (0.12 if a * b < 0 else 0)
            src[q] = k
        q = cand.argmax(0)
        back.append(src[q, np.arange(len(I))])
        best = cand[q, np.arange(len(I))] + S[t]
    k = int(best.argmax())
    path = [k]
    for b in reversed(back):
        k = int(b[k]); path.append(k)
    path = np.array(path[::-1])
    lo, hi = off[I[path]], off[J[path]]
    if edge is not None:
        r = np.arange(len(s))
        sup = float(np.mean((edge[r, I[path]] > 0.22) & (edge[r, J[path]] > 0.22)))
    else:
        sup = float(np.mean(S[np.arange(len(s)), path] > 0.2))
    if len(s) >= 5:
        k = np.ones(5) / 5
        lo, hi = (np.convolve(np.pad(a, 2, mode="edge"), k, "valid") for a in (lo, hi))
    c = s + nrm * ((lo + hi) / 2)[:, None]
    # 모퉁이 둘레는 옆길 선이 섞이므로 빼고, 남은 가운데만 믿는다
    pos = np.r_[0, np.cumsum(np.hypot(*np.diff(s, axis=0).T))]
    use = (pos >= trim0) & (pos <= L - trim1)
    if use.sum() < 2:
        mid = np.argsort(np.abs(pos - L / 2))[:2]
        use = np.zeros(len(s), bool); use[mid] = True
    return c[use], (hi - lo)[use], sup


def rdp(p, eps):
    if len(p) < 3:
        return list(p)
    a, b = np.array(p[0]), np.array(p[-1])
    q = np.array(p)
    ab = b - a
    l = math.hypot(*ab)
    d = np.abs(ab[0] * (q[:, 1] - a[1]) - ab[1] * (q[:, 0] - a[0])) / l if l > 1e-6 else np.hypot(*(q - a).T)
    i = int(d.argmax())
    if d[i] < eps:
        return [p[0], p[-1]]
    return rdp(p[:i + 1], eps)[:-1] + rdp(p[i:], eps)


def meet(p, q):
    """앞 구간 끝 직선과 뒤 구간 첫 직선이 만나는 점."""
    a, b = np.array(p[max(0, len(p) - 4)]), np.array(p[-1])
    c, d = np.array(q[min(len(q) - 1, 3)]), np.array(q[0])
    u, v = b - a, d - c
    den = u[0] * v[1] - u[1] * v[0]
    if abs(den) > 1e-6 * (np.hypot(*u) * np.hypot(*v) + 1e-9):
        t = ((c[0] - a[0]) * v[1] - (c[1] - a[1]) * v[0]) / den
        x = a + u * t
        if np.hypot(*(x - (b + d) / 2)) < 18:
            return tuple(x)
    return tuple((b + d) / 2)


def nearest_on(line, p):
    best = (1e9, None)
    for i in range(len(line) - 1):
        a, b = np.array(line[i]), np.array(line[i + 1])
        ab = b - a
        t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
        q = a + ab * t
        d = float(np.hypot(*(q - p)))
        if d < best[0]:
            best = (d, tuple(q))
    return best


def opt_mode(r, data):
    o = dict(data.get("fitDefault") or {})
    o.update(r.get("fit") or {})
    return o.get("mode", "edges")


def fit_all(map_path, data, verbose=True):
    m = MapImage(map_path)
    roads = data["roads"]
    fitted = {}
    for r in roads:
        opt = dict(data.get("fitDefault") or {})
        opt.update(r.get("fit") or {})
        pts = [tuple(p) for p in r["pts"]]
        if opt.get("mode") == "keep":
            fitted[r["id"]] = dict(pts=pts, w=float(r["width"]), sup=None)
            continue
        legs = split_legs(pts)
        res = []
        for i, leg in enumerate(legs):
            L = sum(math.dist(leg[a], leg[a + 1]) for a in range(len(leg) - 1))
            t = min(9.0, L * 0.3)
            res.append(fit_leg(m, leg, opt, float(r["width"]), t if i or L > 25 else 0, t if i < len(legs) - 1 or L > 25 else 0) + (L,))
        line = []
        for i, (c, w, sup, L) in enumerate(res):
            c = [tuple(x) for x in c]
            head = meet([tuple(x) for x in res[i - 1][0]], c) if i else None
            if head is None:   # 첫 끝점: 씨앗 끝까지 곧게 잇는다
                a, b = np.array(c[0]), np.array(c[min(3, len(c) - 1)])
                u = (a - b) / max(np.hypot(*(a - b)), 1e-9)
                head = tuple(a + u * max(0.0, float((np.array(legs[0][0]) - a) @ u)))
            line += [head] + c
        a, b = np.array(line[-1]), np.array(line[max(-4, -len(line))])
        u = (a - b) / max(np.hypot(*(a - b)), 1e-9)
        line.append(tuple(a + u * max(0.0, float((np.array(legs[-1][-1]) - a) @ u))))
        w = float(np.median(np.concatenate([x[1] for x in res])))
        sup = sum(x[2] * x[3] for x in res) / sum(x[3] for x in res)
        fitted[r["id"]] = dict(pts=rdp(line, 0.35), w=w, sup=sup)
    seeds = {r["id"]: r["pts"] for r in roads}
    for r in roads:   # 다른 길에 닿아 있던 끝점은 맞춘 그 길 위로
        f = fitted[r["id"]]
        if f["sup"] is None:
            continue
        for e in (0, -1):
            p = np.array(r["pts"][e], float)
            hit = min(((nearest_on(o, p)[0], k) for k, o in seeds.items() if k != r["id"]), default=(1e9, None))
            if hit[0] < 6.0 + 0.5 * fitted[hit[1]]["w"]:
                d, q = nearest_on(fitted[hit[1]]["pts"], np.array(f["pts"][e]))
                if d < 16:
                    f["pts"][e] = q
    out = json.loads(json.dumps(data))
    for r in out["roads"]:
        f = fitted[r["id"]]
        r["pts"] = [[round(min(max(x, -480), 1120), 2), round(min(max(z, -440), 440), 2)] for x, z in f["pts"]]
        r["width"] = round(f["w"], 1)
        r["fitted"] = opt_mode(r, data)
        if f["sup"] is not None:
            r["edgeSupport"] = round(f["sup"], 2)
    out["fittedMap"] = os.path.basename(map_path)
    if verbose:
        v = [(f["sup"], k, round(f["w"], 1)) for k, f in fitted.items() if f["sup"] is not None]
        print(len(v), "길, 두 선이 잡힌 비율 0.6 미만:", [(k, round(s, 2), w) for s, k, w in sorted(v) if s < 0.6])
    return out


if __name__ == "__main__":
    key, src, dst = sys.argv[1:4]
    d = json.load(open(src, encoding="utf-8"))
    o = fit_all(os.path.join(ROOT, "viewer", "assets", "maps", f"map_{key}.jpg"), d)
    json.dump(o, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
