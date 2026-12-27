#!/usr/bin/env python3
"""설립 시기(1908～1909) 대한의원 모형: 4척 등고선 판과 길 테두리를 판마다 SVG 도면 1장으로 저장한다.
Blender의 SVG 불러오기용(1px = 0.0254/90 m). 건물 자리와 앉는 판은 placement_1908.json 에 적는다."""
import json, pathlib, sys
import numpy as np
from matplotlib.path import Path
from shapely import contains_xy
from shapely.geometry import Polygon, LineString, box
from shapely.ops import unary_union
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import contour_grid as g

K = 90.0 / 0.0254
OUT = g.OUT_DIR / "svg"; OUT.mkdir(exist_ok=True)
for f in OUT.glob("*.svg"): f.unlink()
LINE_W = 0.30
IDS = """daehan_main daehan_main_side_ramps_1908 pharm_1908 ward_aux_se_1916 ward_w1 ward_w2 ward_w3 ward_e1 ward_e2 ward_e3
kitchen_1908 iso_1908 corridor_w corridor_e corridor_kitchen_1908 corridor_x_mid_1916 charity_ward_sw_1916 charity_ward_corridor
west_clinic_s1_1916 west_clinic_w1_1916 official_res_1 official_res_2 official_res_3 official_res_4 daehan_main_gate_1908""".split()

g.X_MIN, g.X_MAX, g.Z_MIN, g.Z_MAX = -190.0, 110.0, -160.0, 200.0
BX = box(g.X_MIN, g.Z_MIN, g.X_MAX, g.Z_MAX)
g.X_MIN -= 8; g.X_MAX += 8; g.Z_MIN -= 8; g.Z_MAX += 8
gx, gz, GX, GZ, RAW, SH = g.build_height_grid(with_lab=False, fill=lambda x, z: x < -140 and z > 90)
sm = g.gaussian_smooth_2d(RAW, 3.0)
sm = np.where(SH >= 146.0, np.maximum(sm, np.minimum(SH, 146.4)), sm)
sm = np.where((SH >= 146.0) | (sm < 146.0), sm, 145.9)
sm = g.gaussian_smooth_2d(sm, 1.2)

lo = 146 - 4*int(np.ceil((146 - sm.min())/4)); hi = 146 + 4*int((sm.max()-146)//4)
g.LAYER_SHAKUS = list(range(lo, hi+1, 4))
top = lambda s: g.shaku_to_m(s)
B = {b["id"]: b for b in json.loads((g.ROOT/"viewer/data/buildings.json").read_text())}
M = json.loads((g.ROOT/"viewer/assets/models/manifest.json").read_text())["models"]
place = []; foot = []
for i in IDS:
    b, m = B[i], M[i]
    off = m.get("offset") or [0, 0, 0]
    lv = min(g.LAYER_SHAKUS, key=lambda s: abs(top(s) - b["groundY"]))
    if b["groundY"] > 51: lv = 146                       # 본관·병동 대지는 146척 판 1장
    if i in ("charity_ward_corridor", "west_clinic_s1_1916"): lv = place[[p["id"] for p in place].index("charity_ward_sw_1916")]["layer"]
    poly = Polygon(b["plan"]).buffer(0)
    if i == "charity_ward_sw_1916":                      # 의학교 현관이 앉을 자리까지 같은 판으로
        c, a = b["center"], m.get("rotationY") or 0
        q = [(-8, 0), (8, 0), (8, 11), (-8, 11)]
        poly = poly.union(Polygon([(c[0]+x*np.cos(a)+z*np.sin(a), c[1]-x*np.sin(a)+z*np.cos(a)) for x, z in q]))
    foot.append(poly)
    if i != "daehan_main_side_ramps_1908":
        ins = contains_xy(poly.buffer(2.2, join_style=2), GX, GZ)
        sm = np.where(ins, np.clip(sm, lv + 0.3, lv + 3.7), sm)   # 건물 밑은 판 1장으로 평평하게
    place.append({"id": i, "name": b["name"], "blend": pathlib.Path(m["url"]).stem, "layer": lv, "ground": b["groundY"],
                  "loc": [round(b["center"][0]+off[0], 3), round(-(b["center"][1]+off[2]), 3), round(top(lv), 4)],
                  "rot": m.get("rotationY") or 0, "scale": m.get("scale") or [1, 1, 1]})
(g.OUT_DIR/"placement_1908.json").write_text(json.dumps(place, ensure_ascii=False, indent=1))

_rdp = g.rdp_simplify
g.rdp_simplify = lambda p, eps=0.22: _rdp(p, 0.05)
layers = g.extract_layer_loops(gx, gz, sm)

def ring_smooth(p, sig=2.4):
    c = np.vstack([p, p[:1]]); L = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
    n = max(12, int(L[-1])); t = np.linspace(0, L[-1], n, endpoint=False)
    q = np.column_stack([np.interp(t, L, c[:, 0]), np.interp(t, L, c[:, 1])])
    w = np.arange(-8, 9); k = np.exp(-.5*(w/min(sig, n/12))**2); k /= k.sum()
    return sum(kk*np.roll(q, -int(i), 0) for i, kk in zip(w, k))
parts = lambda r: list(getattr(r, "geoms", [r]))
def region(l):
    r = Polygon()
    for lp in sorted((Polygon(x).buffer(0) for x in l["loops"]), key=lambda p: -p.area): r = r.symmetric_difference(lp)
    r = r.buffer(-0.6).buffer(1.2).buffer(-0.6)
    rnd = lambda ring: ring_smooth(np.array(ring.coords)[:-1])
    r = unary_union([Polygon(rnd(p.exterior), [rnd(h) for h in p.interiors]).buffer(0) for p in parts(r) if not p.is_empty])
    pad = unary_union([f.buffer(1.2, join_style=2) for f, p in zip(foot, place) if p["layer"] >= l["shaku"]])
    cut = unary_union([f.buffer(1.2, join_style=2) for f, p in zip(foot, place) if p["layer"] < l["shaku"]])
    r = r.union(pad).difference(cut).buffer(0.8).buffer(-1.6).buffer(0.8).intersection(BX)
    ps = [p for p in parts(r) if p.area > 25]
    return unary_union([Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area > 12]) for p in ps])
regs = [region(l) for l in layers]; regs[0] = BX
for i in range(len(regs)-1, 0, -1): regs[i-1] = regs[i-1].union(regs[i])

def chaikin(p, n=3):
    p = np.array(p, float)
    for _ in range(n):
        a, b = p[:-1], p[1:]; m = np.empty((2*len(a), 2)); m[0::2] = .75*a+.25*b; m[1::2] = .25*a+.75*b
        p = np.vstack([p[:1], m, p[-1:]])
    return p
vec = {r["id"]: r for r in json.loads((g.ROOT/"viewer/data/vectors.json").read_text())["roadsEra1"]}
specs = [(vec[i]["pts"], vec[i]["width"]) for i in ("r10_hosp_front", "r08_hosp_porch", "r07_changgyeonggungro")]
specs[0] = (specs[0][0][:-1] + [[1.0, 8.4]], specs[0][1])
road = unary_union([LineString(chaikin(p)).buffer(w/2, cap_style=2) for p, w in specs]).buffer(1.5).buffer(-2.5).buffer(1.0)
road = road.difference(unary_union([f for f, i in zip(foot, IDS) if i != "daehan_main_gate_1908"]).buffer(0.8, join_style=2))
road = unary_union([p for p in parts(road) if p.area > 30])
line = road.boundary.buffer(LINE_W/2).intersection(BX)

def d(geom):
    s = []
    for p in parts(geom):
        if p.geom_type != "Polygon": continue
        for r in [p.exterior, *p.interiors]:
            s.append("M" + " L".join(f"{x*K:.1f},{y*K:.1f}" for x, y in list(r.coords)[:-1]) + " Z")
    return " ".join(s)
def save(name, geom):
    (OUT/f"{name}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg"><path id="{name}" fill="#000" fill-rule="evenodd" d="{d(geom)}"/></svg>')
print("min/max", sm.min(), sm.max())
for i, (l, r) in enumerate(zip(layers, regs)):
    if r.is_empty: print("empty", l["shaku"]); continue
    save(f"board_{l['shaku']:03d}", r)
    vis = r.difference(regs[i+1]) if i+1 < len(regs) else r
    ln = line.intersection(vis)
    if ln.area > 0.5: save(f"road_{l['shaku']:03d}", ln.simplify(0.02))
    print(l["shaku"], round(r.area), len(parts(r)), "mid", round(top(l["shaku"])-g.STEP_M/2, 4), "top", round(top(l["shaku"]), 4), "road", round(ln.area, 1))
for p in place: print(p["id"], p["blend"], p["layer"], round(p["ground"]-p["loc"][2], 2), p["loc"], p["rot"], p["scale"])

import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(11.5, 13), dpi=110)
n = len(regs)
for i, r in enumerate(regs):
    for p in parts(r):
        if p.is_empty: continue
        x, y = p.exterior.xy; ax.fill(x, y, fc=str(.5+.48*i/n), ec="#444", lw=.6)
        for h in p.interiors: x, y = h.xy; ax.fill(x, y, fc=str(.5+.48*(i-1)/n), ec="#444", lw=.6)
for p in parts(line):
    for h in [p.exterior, *p.interiors]: x, y = h.xy; ax.plot(x, y, "k", lw=.7)
for f, i in zip(foot, IDS):
    for p in parts(f): x, y = p.exterior.xy; ax.fill(x, y, fc="#a65" if i == "daehan_main" else "#79a", ec="k", lw=.5)
ax.set_ylim(202, -162); ax.set_aspect("equal"); fig.tight_layout(); P = g.ROOT/"out/arch_model_1908"; P.mkdir(parents=True, exist_ok=True); fig.savefig(P/"preview_svg_plan.png")
