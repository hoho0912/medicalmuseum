#!/usr/bin/env python3
"""2기 첫 시점(1910～16)의 도로 roads_1913.json을 짜고, 1916 부지평면도 바깥의 길도 같은 방법으로 잇는다.

1913 지적원도는 도로 필지만 그려 병원 터 안의 길이 비어 있고, 도엽 바깥에는 1922 경성도가 깔린다.
그래서 자료 3가지를 이어 길이 도엽 가장자리나 병원 터에서 끊기지 않게 한다.
  1) 지적원도의 도로 필지(roads_1913_cadastral.json)
  2) 병원 터 안: 1916 총독부의원 부지평면도(roads_1916.json)
  3) 도엽 바깥과 창경궁·동숭동: 1922 경성도(roads_1922.json). 필지로 그려진 길과 나란한 곳만 도엽 가장자리에서 자른다.
roads_1916.json(병원 터)이나 roads_1922.json을 고치면 이 스크립트를 다시 돌리고 merge_into_vectors.py --only 1913,1916 을 돌린다.
"""
import json, math, os
H = os.path.dirname(os.path.abspath(__file__))
# 도엽 범위(m). 2026-12-26 재정합으로 지적원도가 동 3.0 m, 북 7.7 m 옮겨져 함께 옮김
SHEETS = [(-262, -300, 293, 102.3), (-147, -440, 293, -298), (293, -300, 408, -99.7), (-89, 100.3, 160, 304.3)]
SITE = ["hosp_front", "hosp_porch", "hosp_sw_res", "nurse_causeway", "nurse_se_path", "nurse_east_loop",
        "west_slope_main", "west_slope_loop", "west_pond_path", "west_autopsy_branch", "west_ward_spur", "west_service_ew",
        "west_ped_path", "west_clinic_ns", "iso_east_path", "valley_road", "yonghui_inner"]
WHOLE = ("cgw_", "dongsung_", "cs_north_wall", "ne_east", "north_ew", "gyeongsin_w_path")
SKIP = {"west_main", "stream_w", "west_main_n_branch", "395_west_branch", "395_sw_loop"}
# 1916 부지평면도가 지도에서 덮는 곳(m)
SITE_SHEET = [(-160, -440), (-114, -440), (-110, -329), (72, -347), (83, -324), (163, -326), (209, -277), (272, -246), (293, -96), 
              (332, 38), (349, 248), (309, 328), (199, 340), (89, 357), (-114, 399), (-171, 150), (-245, -68), (-267, -291), (-185, -400)]


def load(n):
    with open(os.path.join(H, n), encoding="utf-8") as f:
        return json.load(f)


def inside(x, z):
    return any(a < x < c and b < z < d for a, b, c, d in SHEETS)


def inside_site(x, z):
    hit = False
    for (a, b), (c, d) in zip(SITE_SHEET, SITE_SHEET[1:] + SITE_SHEET[:1]):
        if (b > z) != (d > z) and x < (c - a) * (z - b) / (d - b) + a:
            hit = not hit
    return hit


def compose_site(site, topo):
    """1916 부지평면도 바깥(1922 경성도)의 길을 지금 roads_1922.json에서 다시 가져온다."""
    roads = [r for r in site["roads"] if r["id"].startswith("r16_")]
    for r in topo["roads"]:
        nm = r["id"][4:]
        if nm.startswith("hosp_") or nm in ("west_main_n_branch", "395_west_branch", "395_sw_loop"):
            continue
        parts = [r["pts"]] if nm.startswith(("cgw_", "gyeongsin_w_path", "ihwa_n_ew", "ihwa_mid_w")) else outside_parts(r["pts"], inside_site)
        for j, p in enumerate(parts):
            roads.append({**r, "id": f"r22_{nm}_out" + (str(j + 1) if len(parts) > 1 else ""), "pts": p, "source": "1922 조선총독부 경성도(1:10,000)의 길 — 1916 부지평면도 바깥"})
    # 부지평면도 가장자리에서 끝난 길은 바깥의 같은 길 끝까지 잇는다
    ends = [e for r in roads if r["id"].startswith("r22_") for e in (r["pts"][0], r["pts"][-1])]
    for r in roads:
        if r["id"] in ("r16_daehakcheon_w",):
            r["pts"] = [list(p) for p in r["pts"]]
            for i, k in ((0, 1), (-1, -2)):
                p, q = r["pts"][i], r["pts"][k]
                ahead = [e for e in ends if 3 < math.dist(e, p) < 50 and ((e[0] - p[0]) * (p[0] - q[0]) + (e[1] - p[1]) * (p[1] - q[1])) > 0.85 * math.dist(e, p) * math.dist(p, q)]
                if ahead:
                    e = list(min(ahead, key=lambda a: math.dist(a, p)))
                    r["pts"].insert(0, e) if i == 0 else r["pts"].append(e)
    site["roads"] = roads
    with open(os.path.join(H, "roads_1916.json"), "w", encoding="utf-8") as f:
        json.dump(site, f, ensure_ascii=False, indent=1)
    print("1916", len(roads), "길")


def outside_parts(pts, inside=inside):
    dense = []
    for (x, z), (u, v) in zip(pts, pts[1:]):
        n = max(1, int(math.dist((x, z), (u, v)) / 2))
        dense += [(x + (u - x) * t / n, z + (v - z) * t / n) for t in range(n)]
    dense.append(tuple(pts[-1]))
    parts, cur = [], []
    for p in dense:
        if inside(*p):
            parts.append(cur); cur = []
        else:
            cur.append(p)
    parts.append(cur)
    out = []
    for c in parts:
        if len(c) > 7:
            keep = [c[0]] + [q for a, q, b in zip(c, c[1:], c[2:]) if abs((q[0] - a[0]) * (b[1] - q[1]) - (q[1] - a[1]) * (b[0] - q[0])) > 1e-3] + [c[-1]]
            out.append([[round(x, 2), round(z, 2)] for x, z in keep])
    return out


def main():
    base, site, topo = load("roads_1913_cadastral.json"), load("roads_1916.json"), load("roads_1922.json")
    compose_site(site, topo)
    roads = [dict(r) for r in base["roads"]]
    for r in site["roads"]:
        if r["id"][4:] in SITE:
            roads.append({**r, "id": "r13_site_" + r["id"][4:], "source": "1916 총독부의원 부지평면도(1:1,200)의 길 — 지적원도에는 병원 터 안의 길이 그려져 있지 않음"})
    cut_ends = []
    for r in topo["roads"]:
        nm = r["id"][4:]
        if nm in SKIP or nm.startswith("hosp_"):
            continue
        parts = [r["pts"]] if nm.startswith(WHOLE) else outside_parts(r["pts"])
        if nm == "north_ew":   # 숭사동 안쪽은 필지로 그려진 길(r13_sungsa_ne)이 이어 받는다
            parts = [[p for p in r["pts"] if p[0] < 55] + [[66.03, -384.69]]]
        for j, p in enumerate(parts):
            if len(p) < 2:
                continue
            roads.append({**r, "id": f"r13_{nm}_out" + (str(j + 1) if len(parts) > 1 else ""), "pts": p, "source": "1922 조선총독부 경성도(1:10,000)의 길 — 지적원도 도엽 바깥"})
            for e, o in ((p[0], r["pts"][0]), (p[-1], r["pts"][-1])):
                if math.dist(e, o) > 3:
                    cut_ends.append(e)
    # 도엽 가장자리에서 자른 끝은 지적원도 쪽 같은 길의 끝에 붙인다
    own = {r["id"] for r in base["roads"]}
    for r in roads:
        if r["id"] in own:
            r["pts"] = [list(p) for p in r["pts"]]
            for i in (0, -1):
                near = min(cut_ends, key=lambda e: math.dist(e, r["pts"][i]), default=None)
                if near and math.dist(near, r["pts"][i]) < 16:
                    r["pts"].insert(0, list(near)) if i == 0 else r["pts"].append(list(near))
    base["roads"] = roads
    with open(os.path.join(H, "roads_1913.json"), "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False, indent=1)
    print(len(roads), "길")


if __name__ == "__main__":
    main()
