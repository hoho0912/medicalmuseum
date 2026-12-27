#!/usr/bin/env python3
"""Combine 1916_site inner roads (roads_1916_inner.json) with outer 1922_topo roads (roads_1922.json)
using the exact pixel mask where map_1916_site.jpg differs from map_1922_topo.jpg.

Outputs: scripts/early_roads/roads_1916.json
"""
import json
import math
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EARLY = os.path.join(ROOT, "scripts", "early_roads")


def build_1916_mask():
    # Exact tilted quadrilateral of the 1916_site inset pasted over faded 1922_topo in map_1916_site.jpg:
    # Measured edges: left x = -242.0 + 0.165*z, right x = 326.0 + 0.135*z, z in [-415, 395]
    def in_1916(x, z, pad_m=2.0):
        # 1916_site inset spans full north-south height z=[-440, 440] between tilted west/east edges
        xl = -242.0 + 0.165 * z
        xr = 326.0 + 0.135 * z
        return (xl - pad_m) <= x <= (xr + pad_m)

    return in_1916


def clip_polyline_outside(pts, in_mask_fn, step_m=2.0):
    """Return list of sub-polylines strictly outside the 1916 mask."""
    # Densify polyline every step_m, keep runs outside mask, then simplify collinear/close points
    dense = []
    for i in range(len(pts) - 1):
        x0, z0 = pts[i]
        x1, z1 = pts[i + 1]
        L = math.hypot(x1 - x0, z1 - z0)
        n = max(1, int(math.ceil(L / step_m)))
        for k in range(n):
            t = k / n
            dense.append((x0 + (x1 - x0) * t, z0 + (z1 - z0) * t))
    dense.append((pts[-1][0], pts[-1][1]))

    runs = []
    cur = []
    for p in dense:
        if not in_mask_fn(p[0], p[1]):
            cur.append(p)
        else:
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
    if len(cur) >= 2:
        runs.append(cur)

    # Simplify runs (Douglas-Peucker eps=0.6m) & drop tiny stubs < 4m
    def dp(arr, eps=0.6):
        if len(arr) <= 2:
            return arr
        ax, az = arr[0]
        bx, bz = arr[-1]
        dx, dz = bx - ax, bz - az
        l2 = dx * dx + dz * dz
        best_d, best_i = -1.0, 0
        for i in range(1, len(arr) - 1):
            px, pz = arr[i]
            if l2 < 1e-12:
                d = math.hypot(px - ax, pz - az)
            else:
                t = max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / l2))
                d = math.hypot(px - (ax + t * dx), pz - (az + t * dz))
            if d > best_d:
                best_d, best_i = d, i
        if best_d > eps:
            return dp(arr[:best_i + 1], eps)[:-1] + dp(arr[best_i:], eps)
        return [arr[0], arr[-1]]

    out = []
    for r in runs:
        tot = sum(math.hypot(r[i + 1][0] - r[i][0], r[i + 1][1] - r[i][1]) for i in range(len(r) - 1))
        if tot < 4.0:
            continue
        s = dp(r, 0.55)
        out.append([[round(p[0], 2), round(p[1], 2)] for p in s])
    return out


def main():
    in_1916 = build_1916_mask()
    d16 = json.load(open(os.path.join(EARLY, "roads_1916_inner.json"), encoding="utf-8"))
    d22 = json.load(open(os.path.join(EARLY, "roads_1922.json"), encoding="utf-8"))

    roads = list(d16["roads"])
    seen_ids = {r["id"] for r in roads}

    # Add 1922 outer roads clipped strictly outside the 1916_site inset
    # Skip r22_west_main & r22_stream_w inside 1916 inset (already covered by r16_west_main & r16_stream_w),
    # keeping only their north/south extensions strictly outside the 1916 inset.
    for r in d22["roads"]:
        sub_runs = clip_polyline_outside(r["pts"], lambda x, z: in_1916(x, z, pad_m=1.5))
        for idx, spts in enumerate(sub_runs):
            rid = f"{r['id']}_out" if len(sub_runs) == 1 else f"{r['id']}_out{idx + 1}"
            while rid in seen_ids:
                rid += "x"
            seen_ids.add(rid)
            roads.append({
                "id": rid,
                "name": r.get("name", ""),
                "kind": r["kind"],
                "width": r["width"],
                "source": "1922_topo 화면 실측 (1916 부지평면도 외곽)",
                "pts": spts,
            })

    # Stream: merge 1916 inner stream (z=-235..305) with 1922 stream outside z<-235 and z>305 seamlessly!
    s16_pts = d16["streams"][0]["pts"]
    s22_pts = d22["streams"][0]["pts"]
    s_north = [p for p in s22_pts if p[1] < s16_pts[0][1] - 4.0]
    s_south = [p for p in s22_pts if p[1] > s16_pts[-1][1] + 4.0]
    streams = [{
        "id": "s16_daehakcheon",
        "name": "대학천 (1916 부지평면도 · 1922 경성도)",
        "width": 6.5,
        "pts": s_north + s16_pts + s_south,
    }]

    # Tram: 1916 inner tram runs z=-30..400, append 1922 south tail z>400
    t16_pts = d16["trams"][0]["pts"]
    t22_pts = d22["trams"][0]["pts"]
    t_south = [p for p in t22_pts if p[1] > t16_pts[-1][1] + 2.0]
    trams = [{
        "id": "t16_changgyeongwon",
        "source": "1916_site·1922_topo 전차선 실측",
        "pts": t16_pts + t_south,
    }]

    # Labels: 1916 inner + 1922 outer labels
    labels = list(d16.get("labels", []))
    lbl_names = {l["name"] for l in labels}
    for l in d22.get("labels", []):
        if l["name"] not in lbl_names and not in_1916(l["pos"][0], l["pos"][1], pad_m=-5.0):
            labels.append(l)
            lbl_names.add(l["name"])

    out_obj = {
        "era": 2,
        "mapLayer": "1916_site",
        "roads": roads,
        "streams": streams,
        "trams": trams,
        "labels": labels,
    }
    out_path = os.path.join(EARLY, "roads_1916.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out_obj, f, ensure_ascii=False, indent=2)
    print(f"Wrote {out_path}: roads={len(roads)}, streams={len(streams)}, trams={len(trams)}, labels={len(labels)}")


if __name__ == "__main__":
    main()
