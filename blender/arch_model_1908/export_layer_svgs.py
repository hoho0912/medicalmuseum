#!/usr/bin/env python3
"""설립 시기(1908～1909) 대한의원 모형: 1:600 지형도 원도 간격(2척 = 0.606m) 등고선 판과 길 테두리를
판마다 SVG 도면 1장으로 저장한다.
Blender의 SVG 불러오기용(1px = 0.0254/90 m). 건물 자리와 앉는 판은 placement_1908.json 에 적는다.
또한 첫 페이지 보행자 경로(viewer/intro/walkers.js)의 판 윗면 높이를 board_heights_1908.json 으로 저장한다."""
import json, pathlib, sys
import numpy as np
from shapely import contains_xy
from shapely.geometry import Polygon, Point, LineString, box
from shapely.ops import unary_union
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import contour_grid as g

K = 90.0 / 0.0254
OUT = g.OUT_DIR / "svg"; OUT.mkdir(exist_ok=True)
for f in OUT.glob("*.svg"): f.unlink()
LINE_W = 0.28
IDS = """daehan_main daehan_main_side_ramps_1908 pharm_1908 ward_aux_se_1916 ward_w1 ward_w2 ward_w3 ward_e1 ward_e2 ward_e3
kitchen_1908 iso_1908 corridor_w corridor_e corridor_kitchen_1908 corridor_x_mid_1916 charity_ward_sw_1916 charity_ward_corridor
west_clinic_s1_1916 west_clinic_w1_1916 official_res_1 official_res_2 official_res_3 official_res_4 daehan_main_gate_1908""".split()

g.X_MIN, g.X_MAX, g.Z_MIN, g.Z_MAX = -190.0, 110.0, -160.0, 200.0
BX = box(g.X_MIN, g.Z_MIN, g.X_MAX, g.Z_MAX)
g.X_MIN -= 8; g.X_MAX += 8; g.Z_MIN -= 8; g.Z_MAX += 8
# 원도 1:600 등고선(2척 간격)에 밀착하는 유계 Cubic 보간 + 약한 스무딩(sigma=0.75)
gx, gz, GX, GZ, RAW, sm = g.build_height_grid(
    with_lab=False,
    fill=lambda x, z: x < -140 and z > 90,
    cubic_bound=0.45,
    smooth_sigma=0.75,
)

# 최하단 98척을 직사각형 베이스 판으로 두고, 원도 100척부터 최고 높이까지 2척 간격으로 적층
lo = 98
hi = 146 + 2 * int((sm.max() - 146) // 2)
g.STEP_SHAKU = 2.0
g.STEP_M = g.STEP_SHAKU * g.SHAKU_M
g.LAYER_SHAKUS = list(range(lo, hi + 1, 2))
top = lambda s: g.shaku_to_m(s)

B = {b["id"]: b for b in json.loads((g.ROOT / "viewer/data/buildings.json").read_text())}
M = json.loads((g.ROOT / "viewer/assets/models/manifest.json").read_text())["models"]
place = []; foot = []
for i in IDS:
    b, m = B[i], M[i]
    off = m.get("offset") or [0, 0, 0]
    lv = min(g.LAYER_SHAKUS[1:], key=lambda s: abs(top(s) - b["groundY"]))
    if b["groundY"] > 51.0:
        lv = 146  # 본관·병동 146.4척 평탄 대지는 146척 판 1장에 나란히 배치
    if i in ("charity_ward_corridor", "west_clinic_s1_1916"):
        lv = place[[p["id"] for p in place].index("charity_ward_sw_1916")]["layer"]
    poly = Polygon(b["plan"]).buffer(0)
    if i == "charity_ward_sw_1916":
        c, a = b["center"], m.get("rotationY") or 0
        q = [(-7, 0), (7, 0), (7, 9), (-7, 9)]
        poly = poly.union(Polygon([(c[0] + x * np.cos(a) + z * np.sin(a), c[1] - x * np.sin(a) + z * np.cos(a)) for x, z in q]))
    foot.append(poly)
    place.append({
        "id": i,
        "name": b["name"],
        "blend": pathlib.Path(m["url"]).stem,
        "layer": lv,
        "ground": b["groundY"],
        "loc": [round(b["center"][0] + off[0], 3), round(-(b["center"][1] + off[2]), 3), round(top(lv), 4)],
        "rot": m.get("rotationY") or 0,
        "scale": m.get("scale") or [1, 1, 1],
    })
(g.OUT_DIR / "placement_1908.json").write_text(json.dumps(place, ensure_ascii=False, indent=1))

_rdp = g.rdp_simplify
g.rdp_simplify = lambda p, eps=0.22: _rdp(p, 0.05)
layers = g.extract_layer_loops(gx, gz, sm)

parts = lambda r: list(getattr(r, "geoms", [r]))

def region(l):
    r = Polygon()
    for lp in sorted((Polygon(x).buffer(0) for x in l["loops"]), key=lambda p: -p.area):
        r = r.symmetric_difference(lp)
    # 원도 등고선 윤곽을 뭉개지 않는 최소 보정(0.15m)
    r = r.buffer(-0.15).buffer(0.30).buffer(-0.15)
    # 건물 발자국 바깥으로 인위 돌출 패드를 덧붙이지 않고, 건물보다 높은 판이 건물 안을 파고드는 경우에만 컷
    # 정문(daehan_main_gate_1908)은 원도 106척 등고선이 남북 사이를 가로지르므로 등고선을 그대로 보존
    cut_polys = [
        f.buffer(0.65, join_style=2)
        for f, p in zip(foot, place)
        if p["id"] not in ("daehan_main_gate_1908", "daehan_main_side_ramps_1908") and p["layer"] < l["shaku"]
    ]
    if cut_polys:
        r = r.difference(unary_union(cut_polys))
    r = r.intersection(BX).buffer(0)
    ps = [p for p in parts(r) if p.geom_type == "Polygon" and p.area >= 4.0]
    return unary_union([Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area >= 4.0]) for p in ps])

regs = [region(l) for l in layers]
regs[0] = BX
for i in range(len(regs) - 1, 0, -1):
    regs[i - 1] = regs[i - 1].union(regs[i])

# 판별 실제 높이를 조회하는 헬퍼 (보행자 경로 높이 자동 추출용)
def board_top_at(x, z_three):
    pt = Point(x, z_three)
    for l, r in zip(reversed(layers), reversed(regs)):
        if not r.is_empty and r.contains(pt):
            return round(top(l["shaku"]), 3)
    return round(top(layers[0]["shaku"]), 3)

def chaikin(p, n=3):
    p = np.array(p, float)
    for _ in range(n):
        a, b = p[:-1], p[1:]; m = np.empty((2 * len(a), 2)); m[0::2] = .75 * a + .25 * b; m[1::2] = .25 * a + .75 * b
        p = np.vstack([p[:1], m, p[-1:]])
    return p

vec_all = json.loads((g.ROOT / "viewer/data/vectors.json").read_text())
vec1 = {r["id"]: r for r in vec_all["roadsEra1"]}
vec13 = {r["id"]: r for r in vec_all["roads1913"]}

# 1기 주 도로 3선 + 1916 부지평면도 기반 병원 서남 관사 구내길(r13_site_hosp_sw_res)
# 본관 현관 앞 회차로(r08_hosp_porch)는 현관 계단(z≈9.1m) 앞에서 매끈한 타원형 회차 마당으로 연결
front_pts = list(vec1["r10_hosp_front"]["pts"][:-1]) + [[1.0, 10.6]]
porch_pts = [[x, max(z, 9.6)] for x, z in vec1["r08_hosp_porch"]["pts"]]
road_parts = [
    LineString(chaikin(front_pts)).buffer(vec1["r10_hosp_front"]["width"] / 2, cap_style=2),
    LineString(chaikin(porch_pts)).buffer(2.2, cap_style=1),
    LineString(chaikin(vec1["r07_changgyeonggungro"]["pts"])).buffer(vec1["r07_changgyeonggungro"]["width"] / 2, cap_style=2),
    LineString(chaikin(vec13["r13_site_hosp_sw_res"]["pts"])).buffer(vec13["r13_site_hosp_sw_res"]["width"] / 2, cap_style=2),
]
road = unary_union(road_parts).buffer(1.2).buffer(-2.0).buffer(0.8)
# 본관 본채·포치(z <= 8.2) 안쪽은 잘라내어 계단 모서리 충돌 및 둥근 귀 루프 방지
porch_cut = box(-24.0, -15.0, 25.0, 8.2)
bldg_cut = unary_union([f for f, i in zip(foot, IDS) if i != "daehan_main_gate_1908"]).buffer(0.8, join_style=2).union(porch_cut)
road = road.difference(bldg_cut)
road = unary_union([p for p in parts(road) if p.geom_type == "Polygon" and p.area > 20])
line = road.boundary.buffer(LINE_W / 2).intersection(BX)

# 정문 좌우 벽돌담(창경궁 앞 큰길 동쪽 경계선을 따라 북·남으로 연장, 판 높이별 계단식 적층)
r7_ls = LineString(chaikin(vec1["r07_changgyeonggungro"]["pts"]))
w_off_l = r7_ls.parallel_offset(vec1["r07_changgyeonggungro"]["width"] / 2 + 0.36, "left")
w_off_r = r7_ls.parallel_offset(vec1["r07_changgyeonggungro"]["width"] / 2 + 0.36, "right")
w_edge = w_off_r if w_off_r.centroid.x > w_off_l.centroid.x else w_off_l
wc = list(w_edge.coords)
if wc[0][1] > wc[-1][1]: wc.reverse()
wall_ls = LineString(wc)

# 기존 정문 곡선 벽돌담 끝점(WallN: -163.47, 112.69 / WallS: -160.15, 125.95)에서 코너를 둥글게 감아 길 경계로 연결
wn_end = (-163.36, 112.68)
ws_end = (-160.10, 125.88)
d_n = wall_ls.project(Point(wn_end))
d_s = wall_ls.project(Point(ws_end))
pn = wall_ls.interpolate(d_n)
ps = wall_ls.interpolate(d_s)
north_raw = [wn_end, (pn.x, pn.y)] + [(wall_ls.interpolate(s).x, wall_ls.interpolate(s).y) for s in np.linspace(max(0.0, d_n - 1.8), 0.0, 90)]
south_raw = [ws_end, (ps.x, ps.y)] + [(wall_ls.interpolate(s).x, wall_ls.interpolate(s).y) for s in np.linspace(min(wall_ls.length, d_s + 1.8), wall_ls.length, 60)]
north_pts = chaikin(north_raw, 2)
south_pts = chaikin(south_raw, 2)
WALL_BX = box(g.X_MIN + 8.3, g.Z_MIN + 8.3, g.X_MAX - 8.3, g.Z_MAX - 8.3)
wall_geom = unary_union([
    LineString(north_pts).buffer(0.19, cap_style=2, join_style=1),
    LineString(south_pts).buffer(0.19, cap_style=2, join_style=1),
]).intersection(WALL_BX)

def d(geom):
    s = []
    for p in parts(geom):
        if p.geom_type != "Polygon": continue
        for r in [p.exterior, *p.interiors]:
            s.append("M" + " L".join(f"{x * K:.1f},{y * K:.1f}" for x, y in list(r.coords)[:-1]) + " Z")
    return " ".join(s)

def save(name, geom):
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg"><path id="{name}" fill="#000" fill-rule="evenodd" d="{d(geom)}"/></svg>'
    )

board_meta = []
print(f"2-shaku boards: {lo}..{hi} ({len(layers)} boards), sm min/max={sm.min():.2f}/{sm.max():.2f}")
for i, (l, r) in enumerate(zip(layers, regs)):
    if r.is_empty:
        continue
    save(f"board_{l['shaku']:03d}", r)
    vis = r.difference(regs[i + 1]) if i + 1 < len(regs) else r
    ln = line.intersection(vis)
    has_road = ln.area > 0.3
    if has_road:
        save(f"road_{l['shaku']:03d}", ln.simplify(0.02))
    wl = wall_geom.intersection(vis)
    has_wall = wl.area > 0.15
    if has_wall:
        save(f"wall_{l['shaku']:03d}", wl.simplify(0.02))
    board_meta.append({
        "shaku": l["shaku"],
        "z_mid": round(top(l["shaku"]) - g.STEP_M / 2.0, 4),
        "z_top": round(top(l["shaku"]), 4),
        "extrude": round(g.STEP_M / 2.0, 4),
        "has_road": has_road,
        "has_wall": has_wall,
    })

(g.OUT_DIR / "boards_1908.json").write_text(json.dumps(board_meta, ensure_ascii=False, indent=1))
print(f"Saved {len(board_meta)} boards, {sum(1 for b in board_meta if b['has_road'])} road layers, {sum(1 for b in board_meta if b['has_wall'])} wall layers.")

# 보행자 경로(walkers.js)의 판 윗면 높이 자동 추출 (모형 베이스 경계 내부로 클리핑!)
def sample_polyline(pts, step=4.2):
    out = []
    for a, b in zip(pts, pts[1:]):
        dist = float(np.hypot(b[0] - a[0], b[1] - a[1]))
        n = max(1, int(round(dist / step)))
        for k in range(n):
            t = k / n
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    out.append(tuple(pts[-1]))
    return out

def to_walker_pts(pts_three, step=4.2, clip_margin=4.0):
    res = []
    for x, z_three in sample_polyline(pts_three, step):
        # 모형 박스 안쪽 + Cam_Intro 가시 영역 안쪽으로 클리핑 (y_blender = -z_three >= -184)
        if not (g.X_MIN + 8 + clip_margin <= x <= g.X_MAX - 8 - clip_margin):
            continue
        if not (-152.0 <= z_three <= 184.0):
            continue
        z_top = board_top_at(x, z_three)
        res.append([round(x, 1), round(-z_three, 1), round(z_top, 2)])
    return res

# walkers.js 6개 동선 (road, street, res_lane, school, ward, yard)
walker_paths = {
    "road": to_walker_pts(list(vec1["r10_hosp_front"]["pts"][:-1]) + [[1.0, 12.7]], step=4.2),
    "street": to_walker_pts([[x, z] for x, z in vec1["r07_changgyeonggungro"]["pts"] if 10 <= z <= 190], step=4.2),
    "res": to_walker_pts(vec13["r13_site_hosp_sw_res"]["pts"], step=4.5),
    "school": to_walker_pts([[-108.0, 102.7], [-114.2, 101.4], [-118.7, 97.1], [-121.2, 91.3]], step=4.5),
    "ward": to_walker_pts([[-24.0, 2.0], [-33.9, -8.6], [-44.2, -18.8], [-52.0, -31.0]], step=4.5),
    "yard": to_walker_pts([[-18.0, 16.0], [-4.7, 13.6], [8.7, 14.1], [21.9, 17.0]], step=4.5),
}
(g.OUT_DIR / "walker_paths_1908.json").write_text(json.dumps(walker_paths, ensure_ascii=False))
print("Walker path point counts:", {k: len(v) for k, v in walker_paths.items()})

# 미리보기 그림 저장
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(11.5, 13), dpi=110)
n = len(regs)
for i, r in enumerate(regs):
    for p in parts(r):
        if p.is_empty or p.geom_type != "Polygon": continue
        x, y = p.exterior.xy; ax.fill(x, y, fc=str(.48 + .50 * i / n), ec="#444", lw=.35)
        for h in p.interiors: x, y = h.xy; ax.fill(x, y, fc=str(.48 + .50 * max(0, i - 1) / n), ec="#444", lw=.35)
for p in parts(line):
    if p.geom_type != "Polygon": continue
    for h in [p.exterior, *p.interiors]: x, y = h.xy; ax.plot(x, y, "k", lw=.7)
for f, i in zip(foot, IDS):
    for p in parts(f):
        if p.geom_type != "Polygon": continue
        x, y = p.exterior.xy; ax.fill(x, y, fc="#a65" if i == "daehan_main" else "#79a", ec="k", lw=.5)
ax.set_ylim(202, -162); ax.set_aspect("equal"); fig.tight_layout()
P = g.ROOT / "out/arch_model_1908"; P.mkdir(parents=True, exist_ok=True)
fig.savefig(P / "preview_svg_plan.png")
plt.close(fig)
