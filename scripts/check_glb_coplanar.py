#!/usr/bin/env python3
"""GLB 모델 내부에서 서로 다른 재질의 평행 면이 너무 가깝게 겹치거나 역전된 곳(Z-fighting 원인)을 검출한다.

무엇을 막는가:
  - 한 재질의 옥상·벽·표식 면이 다른 재질의 상자 면과 동일 평면에 놓이거나 기준 간격(기본 10cm) 미만으로 겹친 상태
  - 옥상 방수층 등이 상단 슬래브 아래 몇 cm에 파묻혀 원거리 원근 시점에서 뚫고 나오는 면 역전

쓰는 법:
  python3 scripts/check_glb_coplanar.py viewer/assets/models/r19282599_1978.glb viewer/assets/models/r19282599.glb
  python3 scripts/check_glb_coplanar.py --min-gap 0.10 --min-area 0.50 <glb ...>
"""
import argparse
import json
import math
import os
import struct
import sys
from collections import defaultdict


def read_glb_triangles(path):
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError(f"Invalid GLB: {path}")
    c0_len, _c0_type = struct.unpack_from("<II", data, 12)
    gltf = json.loads(data[20:20 + c0_len].decode("utf-8"))
    c1_off = 20 + c0_len
    c1_len, _c1_type = struct.unpack_from("<II", data, c1_off)
    bin_buf = data[c1_off + 8:c1_off + 8 + c1_len]

    mats = [m.get("name", f"mat_{i}") for i, m in enumerate(gltf.get("materials", []))]
    bvs = gltf.get("bufferViews", [])
    accs = gltf.get("accessors", [])

    comp_fmt = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
    type_cnt = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def read_acc(idx):
        acc = accs[idx]
        bv = bvs[acc["bufferView"]]
        fmt_c, sz = comp_fmt[acc["componentType"]]
        cnt = type_cnt[acc["type"]]
        stride = bv.get("byteStride") or (sz * cnt)
        base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        n = acc["count"]
        s = struct.Struct("<" + fmt_c * cnt)
        out = []
        for i in range(n):
            v = s.unpack_from(bin_buf, base + i * stride)
            out.append(v[0] if cnt == 1 else v)
        return out

    # Build node world matrices (supports translation/rotation/scale or matrix)
    nodes = gltf.get("nodes", [])
    parent_of = {}
    for ni, nd in enumerate(nodes):
        for ch in nd.get("children", []):
            parent_of[ch] = ni

    def mat_mul(A, B):
        return [
            [sum(A[r][k] * B[k][c] for k in range(4)) for c in range(4)]
            for r in range(4)
        ]

    def node_local_mat(nd):
        if "matrix" in nd:
            m = nd["matrix"]  # column-major
            return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
        tx, ty, tz = nd.get("translation", [0.0, 0.0, 0.0])
        sx, sy, sz = nd.get("scale", [1.0, 1.0, 1.0])
        qx, qy, qz, qw = nd.get("rotation", [0.0, 0.0, 0.0, 1.0])
        xx, yy, zz = qx * qx, qy * qy, qz * qz
        xy, xz, yz = qx * qy, qx * qz, qy * qz
        wx, wy, wz = qw * qx, qw * qy, qw * qz
        return [
            [(1 - 2 * (yy + zz)) * sx, 2 * (xy - wz) * sy, 2 * (xz + wy) * sz, tx],
            [2 * (xy + wz) * sx, (1 - 2 * (xx + zz)) * sy, 2 * (yz - wx) * sz, ty],
            [2 * (xz - wy) * sx, 2 * (yz + wx) * sy, (1 - 2 * (xx + yy)) * sz, tz],
            [0.0, 0.0, 0.0, 1.0],
        ]

    world_mats = {}

    def get_world_mat(ni):
        if ni in world_mats:
            return world_mats[ni]
        lm = node_local_mat(nodes[ni])
        if ni in parent_of:
            wm = mat_mul(get_world_mat(parent_of[ni]), lm)
        else:
            wm = lm
        world_mats[ni] = wm
        return wm

    def xform(m, p):
        x, y, z = p
        return (
            m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
            m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
            m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3],
        )

    mesh_nodes = []
    for ni, nd in enumerate(nodes):
        if "mesh" in nd:
            mesh_nodes.append((nd["mesh"], get_world_mat(ni)))
    if not mesh_nodes:
        ident = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
        mesh_nodes = [(mi, ident) for mi in range(len(gltf.get("meshes", [])))]

    tris = []
    for mi, wm in mesh_nodes:
        mesh = gltf["meshes"][mi]
        for prim in mesh.get("primitives", []):
            if prim.get("mode", 4) != 4:
                continue
            mname = mats[prim["material"]] if "material" in prim else "NONE"
            pos = [xform(wm, p) for p in read_acc(prim["attributes"]["POSITION"])]
            if "indices" in prim:
                idxs = read_acc(prim["indices"])
            else:
                idxs = list(range(len(pos)))
            for i in range(0, len(idxs) - 2, 3):
                a, b, c = pos[idxs[i]], pos[idxs[i + 1]], pos[idxs[i + 2]]
                ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
                vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
                nx = uy * vz - uz * vy
                ny = uz * vx - ux * vz
                nz = ux * vy - uy * vx
                nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
                if nlen < 1e-6:
                    continue
                nx, ny, nz = nx / nlen, ny / nlen, nz / nlen
                area = 0.5 * nlen
                d = nx * a[0] + ny * a[1] + nz * a[2]
                tris.append((mname, (nx, ny, nz), d, area, (a, b, c)))
    return tris


def make_plane_basis(n):
    nx, ny, nz = n
    if abs(ny) < 0.9:
        rx, ry, rz = 0.0, 1.0, 0.0
    else:
        rx, ry, rz = 1.0, 0.0, 0.0
    ux = ry * nz - rz * ny
    uy = rz * nx - rx * nz
    uz = rx * ny - ry * nx
    ul = math.sqrt(ux * ux + uy * uy + uz * uz)
    ux, uy, uz = ux / ul, uy / ul, uz / ul
    vx = ny * uz - nz * uy
    vy = nz * ux - nx * uz
    vz = nx * uy - ny * ux
    return (ux, uy, uz), (vx, vy, vz)


def proj2d(pts3, u, v):
    return [(p[0] * u[0] + p[1] * u[1] + p[2] * u[2], p[0] * v[0] + p[1] * v[1] + p[2] * v[2]) for p in pts3]


def poly_area_2d(poly):
    n = len(poly)
    if n < 3:
        return 0.0
    s = 0.0
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return 0.5 * abs(s)


def ensure_ccw(poly):
    s = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return list(poly) if s >= 0 else list(reversed(poly))


def clip_convex_2d(subj, clip):
    out = list(subj)
    cn = len(clip)
    for i in range(cn):
        if not out:
            return []
        ax, ay = clip[i]
        bx, by = clip[(i + 1) % cn]
        ex, ey = bx - ax, by - ay
        inp = out
        out = []
        s = inp[-1]
        s_in = (ex * (s[1] - ay) - ey * (s[0] - ax)) >= -1e-9
        for e in inp:
            e_in = (ex * (e[1] - ay) - ey * (e[0] - ax)) >= -1e-9
            if e_in:
                if not s_in:
                    out.append(_seg_line_isect(s, e, (ax, ay), (bx, by)))
                out.append(e)
            elif s_in:
                out.append(_seg_line_isect(s, e, (ax, ay), (bx, by)))
            s, s_in = e, e_in
    return out


def _seg_line_isect(p1, p2, a, b):
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = a
    x4, y4 = b
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(den) < 1e-12:
        return p2
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
    return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))


def canonical_normal(n):
    nx, ny, nz = n
    # Flip so first significant component is positive (groups parallel & antiparallel planes)
    if (nx < -1e-3) or (abs(nx) <= 1e-3 and ny < -1e-3) or (abs(nx) <= 1e-3 and abs(ny) <= 1e-3 and nz < 0):
        return (-nx, -ny, -nz), -1.0
    return (nx, ny, nz), 1.0


def check_glb(path, min_gap=0.10, min_area=0.50, check_same_facing_only=True):
    """Detect pairs of different-material faces that are nearly parallel, overlap in 2D, and sit within min_gap meters."""
    tris = read_glb_triangles(path)
    # Bucket triangles by quantized normal direction (2 deg bins)
    buckets = defaultdict(list)
    for mname, n, d, area, pts in tris:
        if area < 0.02:
            continue
        cn, sign = canonical_normal(n)
        key = (round(cn[0] * 25), round(cn[1] * 25), round(cn[2] * 25))
        buckets[key].append((mname, n, cn, sign * d, sign, area, pts))

    # Aggregate overlaps by (matA, matB, normal_summary, gap_cm)
    pair_hits = defaultdict(lambda: {"area": 0.0, "min_gap": 999.0, "max_gap": 0.0, "y_range": [999.0, -999.0], "count": 0, "sample_d": None})

    for key, items in buckets.items():
        if len(items) < 2:
            continue
        # Only buckets with at least 2 distinct materials can conflict
        if len({it[0] for it in items}) < 2:
            continue
        # Representative normal for projection
        ref_n = items[0][2]
        u, v = make_plane_basis(ref_n)

        # Precompute 2D triangles & 2D bounding boxes
        pre = []
        for mname, n, cn, cd, sign, area, pts in items:
            p2 = ensure_ccw(proj2d(pts, u, v))
            xs = [p[0] for p in p2]
            ys = [p[1] for p in p2]
            ys3 = [p[1] for p in pts]
            pre.append((cd, mname, n, sign, p2, min(xs), max(xs), min(ys), max(ys), min(ys3), max(ys3)))

        # Sort by signed plane coordinate cd for fast sweep within min_gap
        pre.sort(key=lambda r: r[0])
        n_items = len(pre)
        for i in range(n_items):
            cd_i, m_i, n_i, s_i, p2_i, x0_i, x1_i, y0_i, y1_i, wy0_i, wy1_i = pre[i]
            for j in range(i + 1, n_items):
                cd_j = pre[j][0]
                gap = cd_j - cd_i
                if gap >= min_gap:
                    break
                m_j = pre[j][1]
                if m_i == m_j:
                    continue
                n_j, s_j, p2_j, x0_j, x1_j, y0_j, y1_j, wy0_j, wy1_j = pre[j][2:]
                dot = n_i[0] * n_j[0] + n_i[1] * n_j[1] + n_i[2] * n_j[2]
                if check_same_facing_only:
                    if dot < 0.995:
                        continue
                else:
                    if abs(dot) < 0.995:
                        continue
                if x1_i <= x0_j + 1e-4 or x1_j <= x0_i + 1e-4 or y1_i <= y0_j + 1e-4 or y1_j <= y0_i + 1e-4:
                    continue
                inter = clip_convex_2d(p2_i, p2_j)
                if len(inter) < 3:
                    continue
                oa = poly_area_2d(inter)
                if oa < 0.01:
                    continue
                pair_m = tuple(sorted((m_i, m_j)))
                # Distinguish horizontal roof/floor vs vertical wall
                orient = "roof_top" if n_i[1] > 0.9 else ("underside" if n_i[1] < -0.9 else "wall_face")
                if orient == "underside":
                    continue
                gap_bucket = round(gap, 3)
                gkey = (pair_m[0], pair_m[1], orient, round(gap_bucket * 100, 1))
                rec = pair_hits[gkey]
                rec["area"] += oa
                rec["min_gap"] = min(rec["min_gap"], gap)
                rec["max_gap"] = max(rec["max_gap"], gap)
                rec["y_range"][0] = min(rec["y_range"][0], wy0_i, wy0_j)
                rec["y_range"][1] = max(rec["y_range"][1], wy1_i, wy1_j)
                rec["count"] += 1
                rec["sample_d"] = (round(cd_i, 3), round(cd_j, 3))

    violations = []
    for (m0, m1, orient, gap_cm), rec in sorted(pair_hits.items(), key=lambda kv: -kv[1]["area"]):
        if rec["area"] < min_area:
            continue
        violations.append({
            "matA": m0,
            "matB": m1,
            "orient": orient,
            "gapCm": round(rec["min_gap"] * 100.0, 2),
            "overlapAreaM2": round(rec["area"], 2),
            "yRangeM": [round(rec["y_range"][0], 2), round(rec["y_range"][1], 2)],
            "triPairs": rec["count"],
        })
    return {"file": path, "triCount": len(tris), "violations": violations}


def check_gate(path, min_gap=0.10, major_area=50.0, upper_roof_area=5.0, upper_roof_min_y=10.0):
    """빌드·판 올림 단계에서 대면적 벽체 겹침과 상부 옥상 면 역전을 판정한다."""
    res = check_glb(path, min_gap=min_gap, min_area=min(major_area, upper_roof_area))
    major = [v for v in res["violations"] if v["overlapAreaM2"] >= major_area]
    upper_roof = [
        v for v in res["violations"]
        if v["orient"] == "roof_top" and v["overlapAreaM2"] >= upper_roof_area and v["yRangeM"][1] > upper_roof_min_y
    ]
    return {
        "file": path,
        "ok": len(major) == 0 and len(upper_roof) == 0,
        "major": major,
        "upperRoof": upper_roof,
    }


def main():
    ap = argparse.ArgumentParser(description="GLB 내부 서로 다른 재질 평행면 초근접/겹침(Z-fighting) 검사")
    ap.add_argument("glbs", nargs="+", help="검사할 GLB 파일 경로")
    ap.add_argument("--min-gap", type=float, default=0.10, help="허용 최소 면 간격(m, 기본 0.10m=10cm)")
    ap.add_argument("--min-area", type=float, default=0.50, help="보고할 최소 겹침 면적(m², 기본 0.50m²)")
    ap.add_argument("--gate", action="store_true", help="빌드 게이트 기준(대면적>=50m² 또는 상부 옥상>=5m²)으로 합불 판정")
    ap.add_argument("--ignore-mat", action="append", default=[], help="무시할 재질 이름 접두어")
    args = ap.parse_args()

    if args.gate:
        gates = [check_gate(gp, min_gap=args.min_gap) for gp in args.glbs]
        all_ok = all(g["ok"] for g in gates)
        print(json.dumps({"coplanarGate": "OK" if all_ok else "FAIL", "minGapM": args.min_gap, "files": gates}, ensure_ascii=False, indent=2))
        sys.exit(0 if all_ok else 1)

    results = []
    total_v = 0
    for gp in args.glbs:
        res = check_glb(gp, min_gap=args.min_gap, min_area=args.min_area)
        if args.ignore_mat:
            res["violations"] = [
                v for v in res["violations"]
                if not any(v["matA"].startswith(p) or v["matB"].startswith(p) for p in args.ignore_mat)
            ]
        total_v += len(res["violations"])
        results.append(res)

    out = {
        "coplanarCheck": "OK" if total_v == 0 else "FAIL",
        "minGapM": args.min_gap,
        "minAreaM2": args.min_area,
        "totalViolations": total_v,
        "files": results,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    sys.exit(0 if total_v == 0 else 1)


if __name__ == "__main__":
    main()
