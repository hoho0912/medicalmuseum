#!/usr/bin/python3
"""지도에 그려진 길을 따라 부드러운 선과 자리마다의 폭을 만든다.

사람(또는 작업자)이 지도를 보고 읽은 대략의 점(via)을 seeds/<지도키>.json에 적으면,
이 도구가 지도 그림에서 길의 선을 찾아 가운데와 폭을 맞추고, 각진 곳을 둥글게 다듬어 roads_<꼬리표>.json에 쓴다.

  trace  : /usr/bin/python3 scripts/early_roads/trace_roads.py trace <지도키>
  sheet  : /usr/bin/python3 scripts/early_roads/trace_roads.py sheet <지도키> <x0> <z0> <x1> <z1> <출력.jpg> [px/m=5] [--raw] [--ids] [--seeds]
           --raw 지도만(눈금 포함) · --ids 길 이름표 붙임 · --seeds 읽은 점도 찍음
  import : /usr/bin/python3 scripts/early_roads/trace_roads.py import <지도키>   (지금 roads 파일을 seeds로 옮김)

seeds의 길 1개:
  {"id","name","kind","via":[[x,z],…],"mode":"two|one|fill|keep","line":"solid|dashed","w":[최소,최대],"width":폭,"r":찾는 반경(m)}
  two  = 두 줄로 그린 길(점선 두 줄도 같음). 두 줄 사이가 폭이 된다. w로 폭의 범위를 준다.
  one  = 한 줄로 그린 길. 폭은 width 값 그대로.
  fill = 색을 채우거나 바탕색으로 비워 둔 길. rgb(길의 색)와 tol(허용 차이)을 준다.
  keep = 읽은 점을 그대로 쓴다. 폭은 width, 자리마다 다르면 ws(점마다 폭)를 준다.
  line = 지도에 실선으로 그렸으면 solid, 점선으로 그렸으면 dashed.
파일 머리의 "defaults"에 gain(선의 진하기 기준, 흐린 지도는 작게)·ch(읽을 색판)·round(다듬는 정도 m)를 둘 수 있다.
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fit_to_map import MapImage, box_mean, X0, Z0, SPAN  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
TAG = {"1906_madeungsan": "1906", "1908_blueprint": "1908", "1908_changgyeong": "1908cg", "1913_cadastral": "1913",
       "1916_site": "1916", "1922_topo": "1922", "1937_topo": "1937", "1936_parcel": "1936", "1946_ams": "1946",
       "1951_ams_l952": "1951", "1968_seoul": "1968", "1970_ams_l952": "1970",
       "1989_era6_map": "era6", "1989_ortho": "ortho1989", "1996_ortho": "ortho1996", "2020_ortho": "ortho2020", "present_osm": "osm"}
ALONG, STEP = 1.5, 0.25


class HiRes(MapImage):
    def __init__(self, path):
        im = Image.open(path).convert("RGB")
        self.rgb = np.asarray(im, dtype=np.float32)
        self.k = im.width / SPAN
        self.cache = {}

    def dark_of(self, ch, gain):
        if (ch, gain) not in self.cache:
            a = self.rgb.min(2) if ch == "min" else self.rgb.mean(2) if ch == "gray" else self.rgb[:, :, int(ch)]
            a = a.astype(np.float64)
            a = box_mean(a, 1)
            self.cache[(ch, gain)] = np.clip((box_mean(a, int(7 * self.k)) - a) / gain, 0, 1)
        return self.cache[(ch, gain)]


def gauss(a, sigma_n, ends="extend"):
    """끝점을 지키며 고르게 다듬는다."""
    a = np.asarray(a, float)
    if sigma_n < 0.3 or len(a) < 3:
        return a.copy()
    r = int(math.ceil(3 * sigma_n))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma_n) ** 2)
    k /= k.sum()
    one = a.ndim == 1
    if one:
        a = a[:, None]
    n = len(a)
    idx = np.arange(1, r + 1)
    if ends == "extend":   # 끝점을 중심으로 뒤집어 이어 붙여 끝점이 움직이지 않는다
        L = 2 * a[0] - a[np.minimum(idx[::-1], n - 1)]
        R = 2 * a[-1] - a[np.maximum(n - 1 - idx, 0)]
    else:
        L, R = np.repeat(a[:1], r, 0), np.repeat(a[-1:], r, 0)
    p = np.concatenate([L, a, R])
    out = np.stack([np.convolve(p[:, c], k, "valid") for c in range(a.shape[1])], 1)
    return out[:, 0] if one else out


def smooth_closed(a, sigma_n):
    r = min(len(a) - 1, int(math.ceil(3 * sigma_n)))
    p = np.concatenate([a[-r - 1:-1], a, a[1:r + 1]])
    out = gauss(p, sigma_n, "hold")[r:r + len(a)]
    out[-1] = out[0]
    return out


def resample(pts, step):
    p = np.asarray(pts, float)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    n = max(2, int(round(d[-1] / step)) + 1)
    t = np.linspace(0, d[-1], n)
    return np.stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])], 1), t


def normals(s):
    d = np.gradient(s, axis=0)
    d /= np.maximum(np.hypot(d[:, 0], d[:, 1])[:, None], 1e-9)
    return np.stack([-d[:, 1], d[:, 0]], 1)


def along_mean(D, n):
    if n <= 1 or len(D) < 3:
        return D
    k = np.ones(n) / n
    q = np.pad(D, ((n // 2, n // 2), (0, 0)), mode="edge")
    c = np.cumsum(np.vstack([np.zeros(q.shape[1]), q]), 0)
    return (c[n:] - c[:-n]) / n


def dp(S, moves, step_cost):
    """S: 표본×상태(여러 축). 이웃 상태로만 옮기며 점수가 가장 큰 길을 고른다."""
    shp = S.shape[1:]
    best, back = S[0].copy(), []
    for t in range(1, len(S)):
        cands = []
        for mv, c in zip(moves, step_cost):
            q = np.full(shp, -1e9)
            src, dst = [], []
            for m, L in zip(mv, shp):
                src.append(slice(max(0, -m), L - max(0, m)))
                dst.append(slice(max(0, m), L + min(0, m)))
            q[tuple(dst)] = best[tuple(src)] - c
            cands.append(q)
        cands = np.stack(cands)
        a = cands.argmax(0)
        back.append(a)
        best = np.take_along_axis(cands, a[None], 0)[0] + S[t]
    st = np.unravel_index(int(best.argmax()), shp)
    path = [st]
    for a in reversed(back):
        mv = moves[a[st]]
        st = tuple(i - m for i, m in zip(st, mv))
        path.append(st)
    return np.array(path[::-1])


def fit(m, r, dft):
    o = dict(dft); o.update({k: v for k, v in r.items() if v is not None})
    mode, via = o.get("mode", "two"), [tuple(p) for p in r["via"]]
    closed = len(via) > 3 and math.dist(via[0], via[-1]) < 0.6
    rnd = float(o.get("round", 2.5))
    s, t = resample(via, ALONG)
    sm = (lambda a, sg: smooth_closed(a, sg / ALONG)) if closed else (lambda a, sg: gauss(a, sg / ALONG))
    if mode == "keep":
        w = np.full(len(s), float(o.get("width", 4)))
        if r.get("ws"):
            p = np.asarray(via); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
            w = gauss(np.interp(t, d, r["ws"]), 4 / ALONG, "hold")
        return sm(s, rnd), w, None
    s = sm(s, max(rnd, 2.0))
    nrm = normals(s)
    R = float(o.get("r", 4.0))
    dashed = o.get("line") == "dashed"
    win = int(o.get("along", 7 if dashed else 3))
    if mode == "one":
        off = np.arange(-R, R + 1e-6, STEP)
        P = s[:, None] + nrm[:, None] * off[None, :, None]
        D = along_mean(m.sample(m.dark_of(o.get("ch", "gray"), float(o.get("gain", 70))), P[..., 0], P[..., 1]), win)
        S = D - 0.15 * (np.abs(off) / R)[None]
        path = dp(S, [(-1,), (0,), (1,)], [0.06, 0, 0.06])[:, 0]
        sup = float(np.mean(D[np.arange(len(s)), path] > 0.15))
        c = s + nrm * gauss(off[path], 3 / ALONG, "hold")[:, None]
        return sm(c, rnd), np.full(len(s), float(o.get("width", 2.0))), sup
    w0 = float(o.get("width", 5))
    wmin, wmax = o.get("w") or (max(1.5, w0 * 0.6), w0 * 1.7 + 1)
    ws = np.arange(wmin, wmax + 1e-6, STEP)
    cs = np.arange(-R, R + 1e-6, STEP)
    half = R + wmax / 2 + 1
    off = np.arange(-half, half + 1e-6, STEP)
    P = s[:, None] + nrm[:, None] * off[None, :, None]
    ci = np.round((cs[:, None] - ws[None] / 2 + half) / STEP).astype(int)
    cj = np.round((cs[:, None] + ws[None] / 2 + half) / STEP).astype(int)
    if mode == "fill":
        col = m.sample(m.rgb, P[..., 0], P[..., 1])
        ins = np.clip(1 - np.abs(col - np.array(o["rgb"], float)).sum(-1) / float(o.get("tol", 120)), 0, 1) * 2 - 1
        cum = np.cumsum(along_mean(ins, win), 1) * STEP
        S = (cum[:, cj] - cum[:, ci]) / 5.0
    else:
        D = along_mean(m.sample(m.dark_of(o.get("ch", "gray"), float(o.get("gain", 70))), P[..., 0], P[..., 1]), win)
        E = np.maximum(D, 0.7 * np.maximum(np.roll(D, 1, 1), np.roll(D, -1, 1)))
        cum = np.cumsum(D, 1)
        gap = max(1, int(0.6 / STEP))
        n = np.maximum(cj - ci - 2 * gap, 1)
        inner = np.maximum(cum[:, np.maximum(cj - gap, 0)] - cum[:, ci + gap], 0) / n
        S = np.minimum(E[:, ci], 0.8) + np.minimum(E[:, cj], 0.8) - float(o.get("inner", 1.2)) * inner
    S = S - 0.22 * (np.abs(cs) / R)[None, :, None] - 0.10 * (ws / wmax)[None, None, :]
    moves = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    path = dp(S, moves, [0.05 * abs(a) + 0.05 * abs(b) for a, b in moves])
    idx = np.arange(len(s))
    i, j = ci[path[:, 0], path[:, 1]], cj[path[:, 0], path[:, 1]]
    ok = (S[idx, path[:, 0], path[:, 1]] > 0.1) if mode == "fill" else ((E[idx, i] > 0.12) & (E[idx, j] > 0.12))
    c, w = cs[path[:, 0]], ws[path[:, 1]]
    if ok.sum() >= 2:     # 선이 잡히지 않은 자리(갈림길 안쪽 등)는 앞뒤 값으로 잇는다
        c, w = np.interp(idx, idx[ok], c[ok]), np.interp(idx, idx[ok], w[ok])
    k = 4
    w = np.array([np.median(w[max(0, q - k):q + k + 1]) for q in idx])
    w = gauss(w, 4 / ALONG, "hold")
    c = s + nrm * gauss(c, 3 / ALONG, "hold")[:, None]
    return sm(c, rnd), w, float(np.mean(ok))


def thin(c, w, eps=0.10, weps=0.25):
    """모양과 폭이 눈에 띄게 달라지지 않는 점을 뺀다."""
    keep = {0, len(c) - 1}
    st = [(0, len(c) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2:
            continue
        t = np.arange(a + 1, b)
        f = (t - a) / (b - a)
        lin = c[a] + (c[b] - c[a]) * f[:, None]
        d = np.hypot(*(c[t] - lin).T) / eps
        e = np.abs(w[t] - (w[a] + (w[b] - w[a]) * f)) / weps
        q = np.maximum(d, e)
        i = int(q.argmax())
        if q[i] > 1:
            keep.add(int(t[i])); st += [(a, int(t[i])), (int(t[i]), b)]
    return sorted(keep)


def paths(key):
    return os.path.join(HERE, "seeds", f"{key}.json"), os.path.join(HERE, f"roads_{TAG[key]}.json")


def map_path(key):
    return os.path.join(ROOT, "viewer", "assets", "maps", f"map_{key}.jpg")


def cmd_trace(key):
    import hashlib
    sp, op = paths(key)
    d = json.load(open(sp, encoding="utf-8"))
    m = HiRes(map_path(key))
    out, low, seen = [], [], set()
    for r in d["roads"]:
        if r["id"] in seen:
            raise SystemExit(f"id가 겹친다: {r['id']}")
        seen.add(r["id"])
        c, w, sup = fit(m, r, d.get("defaults", {}))
        k = thin(c, w)
        e = {"id": r["id"], "name": r.get("name", ""), "kind": r.get("kind", "residential"),
             "width": round(float(np.median(w)), 1), "line": r.get("line", "solid"),
             "pts": [[round(float(min(max(x, -480), 1120)), 2), round(float(min(max(z, -440), 440)), 2)] for x, z in c[k]],
             "fitted": r.get("mode", d.get("defaults", {}).get("mode", "two")),
             "source": r.get("source", "")}
        if float(np.ptp(w)) > 0.2:   # 폭이 달라지는 길만 점마다의 폭을 적는다
            e["ws"] = [round(float(x), 1) for x in w[k]]
        if sup is not None:
            e["edgeSupport"] = round(sup, 2)
            if sup < 0.6:
                low.append((round(sup, 2), r["id"]))
        out.append(e)
    old = json.load(open(op, encoding="utf-8")) if os.path.exists(op) else {}
    old = {k: v for k, v in old.items() if k in ("era", "baseMap", "note")}
    old.update({"roads": out, "streams": d.get("streams", []), "trams": d.get("trams", []), "labels": d.get("labels", []),
                "fittedMap": os.path.basename(map_path(key)), "fittedMapSha256": hashlib.sha256(open(map_path(key), "rb").read()).hexdigest()})
    json.dump(old, open(op, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{key}: 길 {len(out)}개 → {os.path.relpath(op, ROOT)}")
    print("선이 잡힌 비율 0.6 미만(그림으로 확인할 길):", sorted(low))


def cmd_import(key):
    sp, op = paths(key)
    d = json.load(open(op, encoding="utf-8"))
    roads = [{"id": r["id"], "name": r.get("name", ""), "kind": r.get("kind", "residential"), "mode": "two", "line": "solid",
              "width": r.get("width", 4), "via": r["pts"], "source": r.get("source", "")} for r in d["roads"]]
    os.makedirs(os.path.dirname(sp), exist_ok=True)
    save_seeds(sp, {"map": key, "defaults": {}, "roads": roads, "streams": d.get("streams", []), "trams": d.get("trams", []), "labels": d.get("labels", [])})
    print(sp, len(roads))


def save_seeds(sp, d):
    with open(sp, "w", encoding="utf-8") as f:
        f.write("{\n")
        items = [(k, v) for k, v in d.items()]
        for n, (k, v) in enumerate(items):
            tail = ",\n" if n < len(items) - 1 else "\n"
            if isinstance(v, list) and v:
                f.write(f"{json.dumps(k)}: [\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in v) + "\n]" + tail)
            else:
                f.write(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" + tail)
        f.write("}\n")


def cmd_sheet(key, a, flags):
    x0, z0, x1, z1 = map(float, a[:4]); out = a[4]; s = float(a[5]) if len(a) > 5 else 5.0
    im = Image.open(map_path(key)).convert("RGB"); q = im.width / SPAN
    c = im.crop(tuple(int(round(v)) for v in ((x0 - X0) * q, (z0 - Z0) * q, (x1 - X0) * q, (z1 - Z0) * q))).resize((int((x1 - x0) * s), int((z1 - z0) * s)), Image.LANCZOS)
    f = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 15)
    T = lambda x, z: ((x - x0) * s, (z - z0) * s)
    names = []
    if "--raw" not in flags:
        d = json.load(open(paths(key)[1], encoding="utf-8"))
        o = Image.new("RGBA", c.size, (0, 0, 0, 0)); g = ImageDraw.Draw(o)
        for n, r in enumerate(d["roads"]):
            col = (235, 60, 30, 110) if r.get("line") == "dashed" else (40, 60, 230, 110)
            W = r.get("ws") or [r["width"]] * len(r["pts"])
            P, _ = resample(r["pts"], 0.8)
            pd = np.asarray(r["pts"]); dd = np.r_[0, np.cumsum(np.hypot(*np.diff(pd, axis=0).T))]
            w = np.interp(np.linspace(0, dd[-1], len(P)), dd, W); nr = normals(P)
            L = [T(*p) for p in P + nr * (w / 2)[:, None]]; Rr = [T(*p) for p in P - nr * (w / 2)[:, None]]
            lay = Image.new("L", c.size, 0); ImageDraw.Draw(lay).polygon(L + Rr[::-1], fill=255)
            o.paste(col, (0, 0), lay)
            mid = T(*P[len(P) // 2])
            if 0 < mid[0] < c.width and 0 < mid[1] < c.height:
                names.append((mid, r["id"]))
        c = c.convert("RGBA"); c.alpha_composite(o); c = c.convert("RGB")
    g = ImageDraw.Draw(c)
    if "--seeds" in flags:
        for r in json.load(open(paths(key)[0], encoding="utf-8"))["roads"]:
            for p in r["via"]:
                u, v = T(*p); g.ellipse([u - 3, v - 3, u + 3, v + 3], outline=(255, 0, 200), width=2)
    if "--ids" in flags:
        for (u, v), n in names:
            b = g.textbbox((u, v), n, font=f); g.rectangle(b, fill=(255, 255, 200)); g.text((u, v), n, fill=(160, 0, 0), font=f)
    st = 20 if s >= 3 else 50
    for x in range(int(math.ceil(x0 / st) * st), int(x1) + 1, st):
        u = (x - x0) * s; g.line([(u, 0), (u, 9)], fill=(255, 0, 0), width=2); g.text((u + 3, 8), str(x), fill=(200, 0, 0), font=f)
        if "--raw" in flags or "--grid" in flags:
            for z in range(int(math.ceil(z0 / st) * st), int(z1) + 1, st):
                v = (z - z0) * s; g.line([(u - 4, v), (u + 4, v)], fill=(255, 0, 0)); g.line([(u, v - 4), (u, v + 4)], fill=(255, 0, 0))
    for z in range(int(math.ceil(z0 / st) * st), int(z1) + 1, st):
        v = (z - z0) * s; g.line([(0, v), (9, v)], fill=(255, 0, 0), width=2); g.text((11, v - 8), str(z), fill=(200, 0, 0), font=f)
    c.save(out, quality=90)


if __name__ == "__main__":
    cmd, key, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
    fl = {x for x in rest if x.startswith("--")}; a = [x for x in rest if not x.startswith("--")]
    {"trace": lambda: cmd_trace(key), "import": lambda: cmd_import(key), "sheet": lambda: cmd_sheet(key, a, fl)}[cmd]()
