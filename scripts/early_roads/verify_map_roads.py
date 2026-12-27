#!/usr/bin/env python3
"""Verify road JSON alignment on its target map + 3D building collision count.

Usage:
  python3 scripts/early_roads/verify_map_roads.py \
      --json scripts/early_roads/roads_1922.json \
      --map viewer/assets/maps/map_1922_topo.jpg \
      --era 2 \
      --out /path/to/overlay.jpg \
      [--bounds -480,1120,-440,440]
"""
import argparse
import json
import math
import os
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KINDS = {"primary", "secondary", "tertiary", "residential", "service", "path", "footway"}


def pt_in_poly(x, z, poly):
    ins = False
    n = len(poly)
    for i in range(n):
        x1, z1 = poly[i]
        x2, z2 = poly[(i + 1) % n]
        if ((z1 > z) != (z2 > z)) and (x < (x2 - x1) * (z - z1) / (z2 - z1 + 1e-12) + x1):
            ins = not ins
    return ins


def seg_dist_to_poly(p0, p1, poly):
    # sample along segment every 1.5m
    x0, z0 = p0
    x1, z1 = p1
    L = math.hypot(x1 - x0, z1 - z0)
    steps = max(1, int(math.ceil(L / 1.5)))
    md = 1e9
    n = len(poly)
    for s in range(steps + 1):
        t = s / steps
        x = x0 + (x1 - x0) * t
        z = z0 + (z1 - z0) * t
        if pt_in_poly(x, z, poly):
            return 0.0
        for i in range(n):
            ax, az = poly[i]
            bx, bz = poly[(i + 1) % n]
            dx, dz = bx - ax, bz - az
            l2 = dx * dx + dz * dz
            u = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / l2))
            d = math.hypot(x - (ax + u * dx), z - (az + u * dz))
            if d < md:
                md = d
    return md


def check_collisions(data, era, exclude_context=True):
    blds = json.load(open(os.path.join(ROOT, "viewer/data/buildings.json"), encoding="utf-8"))
    era_blds = [
        b for b in blds
        if era in b.get("eras", [])
        and b.get("plan")
        and len(b["plan"]) >= 3
        and (not exclude_context or b.get("category") not in ("context", "village", "surrounding"))
    ]
    hits = []
    items = list(data.get("roads", [])) + list(data.get("streams", []))
    for r in items:
        pts = r.get("pts", [])
        hw = max(0.8, float(r.get("width", 4.0)) * 0.5 - 0.5)  # allow 0.5m curb grazing
        rxs = [p[0] for p in pts]
        rzs = [p[1] for p in pts]
        rx0, rx1, rz0, rz1 = min(rxs) - hw - 1, max(rxs) + hw + 1, min(rzs) - hw - 1, max(rzs) + hw + 1
        for b in era_blds:
            pl = b["plan"]
            bxs = [p[0] for p in pl]
            bzs = [p[1] for p in pl]
            if max(bxs) < rx0 or min(bxs) > rx1 or max(bzs) < rz0 or min(bzs) > rz1:
                continue
            for i in range(len(pts) - 1):
                d = seg_dist_to_poly(pts[i], pts[i + 1], pl)
                if d < hw:
                    hits.append((r.get("id"), b["id"], b.get("name", "")[:26], round(hw - d, 2)))
                    break
    return len(era_blds), hits


def render_overlay(data, map_path, out_path, bounds, era=None):
    im = Image.open(map_path).convert("RGB")
    x0, x1, z0, z1 = bounds
    u0, u1 = int((x0 + 480) * 2), int((x1 + 480) * 2)
    v0, v1 = int((z0 + 440) * 2), int((z1 + 440) * 2)
    crop = im.crop((u0, v0, u1, v1))
    dr = ImageDraw.Draw(crop, "RGBA")

    def tc(x, z):
        return ((x - x0) * 2, (z - z0) * 2)

    # Light 100m grid
    for gx in range(int(x0 // 100) * 100, int(x1) + 1, 100):
        px = (gx - x0) * 2
        dr.line([(px, 0), (px, crop.height)], fill=(0, 80, 220, 70), width=1)
        dr.text((px + 3, 4), str(gx), fill=(0, 40, 200, 200))
    for gz in range(int(z0 // 100) * 100, int(z1) + 1, 100):
        py = (gz - z0) * 2
        dr.line([(0, py), (crop.width, py)], fill=(0, 80, 220, 70), width=1)
        dr.text((4, py + 3), str(gz), fill=(0, 40, 200, 200))

    # Draw era buildings if requested
    if era is not None:
        blds = json.load(open(os.path.join(ROOT, "viewer/data/buildings.json"), encoding="utf-8"))
        for b in blds:
            if era in b.get("eras", []) and b.get("category") not in ("context", "village", "surrounding") and b.get("plan"):
                pts = [tc(p[0], p[1]) for p in b["plan"]]
                if len(pts) >= 3:
                    dr.polygon(pts, fill=(40, 180, 80, 45), outline=(20, 140, 60, 160), width=1)

    for r in data.get("roads", []):
        pts = [tc(p[0], p[1]) for p in r.get("pts", [])]
        if len(pts) < 2:
            continue
        wpx = max(2, int(round(float(r.get("width", 5.0)) * 2)))
        dr.line(pts, fill=(230, 30, 30, 125), width=wpx)
        dr.line(pts, fill=(255, 255, 0, 240), width=2)
    for s in data.get("streams", []):
        pts = [tc(p[0], p[1]) for p in s.get("pts", [])]
        if len(pts) >= 2:
            dr.line(pts, fill=(0, 165, 255, 190), width=max(4, int(round(float(s.get("width", 6.0)) * 2))))
    for t in data.get("trams", []):
        pts = [tc(p[0], p[1]) for p in t.get("pts", [])]
        if len(pts) >= 2:
            dr.line(pts, fill=(255, 0, 255, 230), width=3)

    if crop.width > 1600:
        nh = int(round(crop.height * 1600 / crop.width))
        crop = crop.resize((1600, nh), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    crop.save(out_path, quality=88)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--era", type=int, default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--bounds", default="-460,720,-440,440")
    args = ap.parse_args()

    data = json.load(open(args.json, encoding="utf-8"))
    # Basic schema validation
    ids = set()
    for r in data.get("roads", []):
        assert r["id"] not in ids, f"dup id {r['id']}"
        ids.add(r["id"])
        assert r["kind"] in KINDS, f"bad kind {r['kind']} on {r['id']}"
        assert len(r["pts"]) >= 2, f"<2 pts on {r['id']}"
        for x, z in r["pts"]:
            assert -480.0 <= x <= 1120.0 and -440.0 <= z <= 440.0, f"OOB {r['id']} {(x, z)}"
    for s in data.get("streams", []):
        for x, z in s["pts"]:
            assert -480.0 <= x <= 1120.0 and -440.0 <= z <= 440.0, f"OOB stream {(x, z)}"
    for t in data.get("trams", []):
        for x, z in t["pts"]:
            assert -480.0 <= x <= 1120.0 and -440.0 <= z <= 440.0, f"OOB tram {(x, z)}"

    bounds = tuple(float(v) for v in args.bounds.split(","))
    render_overlay(data, args.map, args.out, bounds, era=args.era)

    summary = {
        "roads": len(data.get("roads", [])),
        "streams": len(data.get("streams", [])),
        "trams": len(data.get("trams", [])),
        "labels": len(data.get("labels", [])),
        "overlay": args.out,
    }
    if args.era is not None:
        nb, hits = check_collisions(data, args.era)
        summary["eraBuildingsChecked"] = nb
        summary["collisionCount"] = len(hits)
        summary["collisions"] = hits[:25]
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
