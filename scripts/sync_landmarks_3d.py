#!/usr/bin/env python3
"""
scripts/sync_landmarks_3d.py
Dynamically bind and synchronize all 112 3D landmarks in viewer/data/landmarks_3d.json
to finalized terrain_periods.json + normalized manifest.json offset[1] + actual GLB
mesh corner/surface coordinates within <= 0.05m.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(BASE, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import terrain_loader as _tl

LANDMARKS_PATH = os.path.join(BASE, "viewer/data/landmarks_3d.json")
BUILDINGS_PATH = os.path.join(BASE, "viewer/data/buildings.json")
MANIFEST_PATH = os.path.join(BASE, "viewer/assets/models/manifest.json")
HELPER_JS = os.path.join(SCRIPTS_DIR, "glb_mesh_snap_helper.cjs")
BEFORE_DIR = os.path.join(BASE, "out/struct_fix_20261214/before")

GLTF_NODE_MODULES = [
    os.path.join(BASE, "node_modules"),
    os.path.join(BASE, "viewer/node_modules"),
    "/Users/hosan_korea/Library/Application Support/orca/agy-sessions/"
    "c2cf262ee9889abce494598de4549ccc/brain/cacd68e4-8386-4921-947c-71ee58692390/"
    "scratch/gltf-tools/node_modules",
]


def find_gltf_node_modules():
    for cand in GLTF_NODE_MODULES:
        if os.path.isdir(os.path.join(cand, "@gltf-transform")):
            return cand
    raise RuntimeError("Cannot find @gltf-transform/core in node_modules candidates")


def resolve_building_id(grp, key, item):
    if "buildingId" in item:
        return item["buildingId"]
    if key.endswith("_peak") or key.startswith("naksan_ridge_"):
        return None
    prefix_map = (
        (("annex_west_",), "annex_west"),
        (("ward_w1_",), "ward_w1"),
        (("med_east_", "lec_", "wing2F_"), "keijo_med_east_quad"),
        (("south_hall_",), "keijo_univ_south_hall"),
        (("sci_hall_",), "keijo_univ_science_hall"),
        (("east_lib_",), "keijo_univ_east_lib"),
        (("kth_main_",), "kth_main_h_west"),
        (("yhj_sinmun_",), "hamchunmun"),
        (("yhj_eojaesil_",), "yonghuijeon_annex_n1"),
        (("yhj_hyangdae_",), "yonghuijeon_guard_s"),
        (("yhj_oesammun_", "yhj_eastwall_"), "yonghuijeon_east_gate"),
    )
    for prefixes, bid in prefix_map:
        if any(key.startswith(p) for p in prefixes):
            return bid
    return grp.get("buildingId")


def world_to_local(wx, wy_rel, wz, center, off, sc, rot):
    dx = wx - (center[0] + off[0])
    dy = wy_rel - off[1]
    dz = wz - (center[1] + off[2])
    c, s = math.cos(rot), math.sin(rot)
    return [(c * dx - s * dz) / sc[0], dy / sc[1], (s * dx + c * dz) / sc[2]]


def local_to_world(lx, ly, lz, center, gc, off, sc, rot):
    sx, sy, sz = lx * sc[0], ly * sc[1], lz * sc[2]
    c, s = math.cos(rot), math.sin(rot)
    wx = center[0] + off[0] + (c * sx + s * sz)
    wy = gc + off[1] + sy
    wz = center[1] + off[2] + (-s * sx + c * sz)
    return [round(wx, 3), round(wy, 3), round(wz, 3)]


def get_ref_era_year(grp, item, b, era_default_year):
    eras = item.get("eras") or grp.get("eras") or b.get("eras") or [7]
    en = int(sorted(eras)[0])
    if grp.get("id") == "yeonghuijeon_precinct":
        return 3, 1925
    return en, era_default_year.get(en, 2023)


def run_mesh_query(glbs, queries, node_mod):
    with tempfile.TemporaryDirectory() as td:
        cp = os.path.join(td, "cfg.json")
        op = os.path.join(td, "out.json")
        with open(cp, "w", encoding="utf-8") as f:
            json.dump({"glbs": glbs, "queries": queries, "outPath": op}, f)
        env = os.environ.copy()
        env["NODE_PATH"] = node_mod
        subprocess.run(["node", HELPER_JS, cp], env=env, check=True)
        with open(op, encoding="utf-8") as f:
            return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--use-before-baseline", action="store_true")
    ap.add_argument("--report-out", default=os.path.join(BASE, "out/struct_fix_20261214/w4a_align/landmarks_sync_summary.json"))
    args = ap.parse_args()

    node_mod = find_gltf_node_modules()
    era_default_year, _ = _tl.load_era_config()
    with open(BUILDINGS_PATH, encoding="utf-8") as f:
        b_by_id = {b["id"]: b for b in json.load(f)}
    with open(MANIFEST_PATH, encoding="utf-8") as f:
        models = json.load(f)["models"]
    with open(LANDMARKS_PATH, encoding="utf-8") as f:
        lms_doc = json.load(f)

    before_lms, before_models, before_bundle = {}, None, None
    b_lm_p = os.path.join(BEFORE_DIR, "viewer_data/landmarks_3d.json")
    b_mf_p = os.path.join(BEFORE_DIR, "models/manifest.json")
    b_tp_p = os.path.join(BEFORE_DIR, "viewer_data/terrain_periods.json")
    if args.use_before_baseline and all(os.path.exists(p) for p in (b_lm_p, b_mf_p, b_tp_p)):
        with open(b_lm_p, encoding="utf-8") as f:
            for g in json.load(f).get("groups", []):
                for k, pt in g.get("points", {}).items():
                    before_lms[k] = pt["pos"]
        with open(b_mf_p, encoding="utf-8") as f:
            before_models = json.load(f)["models"]
        with open(os.path.join(BASE, "viewer/data/dem_grid.json"), encoding="utf-8") as f:
            dem_meta = json.load(f)
        with tempfile.TemporaryDirectory() as btd:
            os.makedirs(os.path.join(btd, "data"), exist_ok=True)
            with open(b_tp_p, encoding="utf-8") as f_tp, open(os.path.join(btd, "data/terrain_periods.json"), "w", encoding="utf-8") as f_out:
                f_out.write(f_tp.read())
            os.symlink(os.path.join(BEFORE_DIR, "viewer_data/terrain_now_2023.json"), os.path.join(btd, "data/terrain_now_2023.json"))
            before_bundle = _tl.load_terrain_periods(os.path.join(btd, "data/terrain_periods.json"), dem=dem_meta)
            before_bundle["dem_meta"] = dem_meta

    cur_dems, old_dems = {}, {}

    def sample_cur(en, yr, x, z):
        if (en, yr) not in cur_dems:
            cur_dems[(en, yr)] = _tl.load_dem(era=en, year=yr)
        return _tl.sample_dem(cur_dems[(en, yr)], x, z)

    def sample_old(yr, x, z):
        if yr not in old_dems:
            h = _tl.compose_heights_for_year(before_bundle, yr)
            if isinstance(h, tuple):
                h = h[0]
            dm = before_bundle["dem_meta"]
            old_dems[yr] = {"bounds_m": dm["bounds_m"], "nx": dm["nx"], "nz": dm["nz"], "heights": h}
        return _tl.sample_dem(old_dems[yr], x, z)

    glbs, queries, meta_by_key = {}, [], {}
    for grp in lms_doc["groups"]:
        for key, pt in grp["points"].items():
            bid = resolve_building_id(grp, key, pt)
            if not bid:
                continue
            b = b_by_id[bid]
            m = models[bid]
            rel = m["url"].split("?")[0]
            glbs[rel] = os.path.normpath(os.path.join(BASE, "viewer", rel))
            en, yr = get_ref_era_year(grp, pt, b, era_default_year)
            gc_new = sample_cur(en, yr, b["center"][0], b["center"][1])
            off_new = m.get("offset") or [0.0, 0.0, 0.0]
            sc_new = m.get("scale") or [1.0, 1.0, 1.0]
            rot_new = float(m.get("rotationY") or 0.0)

            if not args.check_only and before_bundle and key in before_lms and bid in before_models:
                rp = before_lms[key]
                bm = before_models[bid]
                gc_old = sample_old(yr, b["center"][0], b["center"][1])
                if grp.get("id") == "yeonghuijeon_precinct":
                    # F1 computed Yeonghuijeon landmarks using pre-W1 1925 groundY (e.g. n1=45.71m), not W1 47.73m!
                    f1_old_gy = {"yonghuijeon_main": 46.07, "hamchunmun": 44.71, "yonghuijeon_annex_n1": 45.71, "yonghuijeon_guard_s": 44.13, "yonghuijeon_east_gate": 42.32}
                    gc_old = f1_old_gy.get(bid, gc_old)
                lp = world_to_local(
                    rp[0], rp[1] - gc_old, rp[2],
                    b["center"], bm.get("offset") or [0.0, 0.0, 0.0],
                    bm.get("scale") or [1.0, 1.0, 1.0], float(bm.get("rotationY") or 0.0),
                )
            else:
                rp = pt["pos"]
                gc_stored = float(pt["refGroundY"]) if isinstance(pt.get("refGroundY"), (int, float)) else gc_new
                lp = world_to_local(rp[0], rp[1] - gc_stored, rp[2], b["center"], off_new, sc_new, rot_new)

            queries.append({"key": key, "rel": rel, "local": lp})
            meta_by_key[key] = (b, gc_new, off_new, sc_new, rot_new, lp)

    snapped = run_mesh_query(glbs, queries, node_mod)
    changes = []

    if not args.check_only:
        for grp in lms_doc["groups"]:
            grp_bid = grp.get("buildingId")
            for key, pt in grp["points"].items():
                old_pos = list(pt["pos"])
                bid = resolve_building_id(grp, key, pt)
                if not bid:
                    if key.startswith("naksan_ridge_"):
                        pt["buildingId"] = None
                        gy = round(sample_cur(3, 1925, old_pos[0], old_pos[2]), 3)
                        pt["pos"] = [old_pos[0], gy, old_pos[2]]
                        if abs(old_pos[1] - gy) > 1e-4:
                            changes.append({"key": key, "buildingId": None, "oldPos": old_pos, "newPos": pt["pos"], "shiftM": round(abs(old_pos[1] - gy), 4)})
                    continue

                if bid != grp_bid:
                    pt["buildingId"] = bid
                b, gc_new, off_new, sc_new, rot_new, lp = meta_by_key[key]
                sn = snapped[key]
                # Preserve exact intended point on mesh when already on mesh surface (surfDist <= 0.03m),
                # else snap to nearest mesh vertex if close to vertex, else nearest mesh surface edge/corner!
                if float(sn["vertDist"]) <= 0.05:
                    tgt = sn["nearestVert"]
                elif float(sn["surfDist"]) <= 0.03:
                    tgt = sn["nearestSurf"]
                elif float(sn["vertDist"]) <= float(sn["surfDist"]) + 0.08:
                    tgt = sn["nearestVert"]
                else:
                    tgt = sn["nearestSurf"]

                new_pos = local_to_world(tgt[0], tgt[1], tgt[2], b["center"], gc_new, off_new, sc_new, rot_new)
                pt["pos"] = new_pos
                pt["refGroundY"] = round(float(gc_new), 4)
                sh = math.sqrt(sum((a - c) ** 2 for a, c in zip(new_pos, old_pos)))
                if sh > 1e-4:
                    changes.append({
                        "key": key,
                        "buildingId": bid,
                        "oldPos": old_pos,
                        "newPos": new_pos,
                        "shiftM": round(sh, 4),
                        "preSnapVertDistM": round(float(sn["vertDist"]), 4),
                        "preSnapSurfDistM": round(float(sn["surfDist"]), 4),
                    })

        lms_doc["version"] = "2026-12-15-v1034-synced"
        with open(LANDMARKS_PATH, "w", encoding="utf-8") as f:
            json.dump(lms_doc, f, ensure_ascii=False, indent=2)

        v_queries = []
        for grp in lms_doc["groups"]:
            for key, pt in grp["points"].items():
                bid = resolve_building_id(grp, key, pt)
                if not bid:
                    continue
                b, gc_new, off_new, sc_new, rot_new, _ = meta_by_key[key]
                rel = models[bid]["url"].split("?")[0]
                lp = world_to_local(pt["pos"][0], pt["pos"][1] - gc_new, pt["pos"][2], b["center"], off_new, sc_new, rot_new)
                v_queries.append({"key": key, "rel": rel, "local": lp})
        snapped = run_mesh_query(glbs, v_queries, node_mod)

    max_surf = max(float(v["surfDist"]) for v in snapped.values())
    over_005 = [k for k, v in snapped.items() if float(v["surfDist"]) > 0.05]
    dem_over = []
    for grp in lms_doc["groups"]:
        for key, pt in grp["points"].items():
            if key.startswith("naksan_ridge_"):
                gy = sample_cur(3, 1925, pt["pos"][0], pt["pos"][2])
                if abs(pt["pos"][1] - gy) > 0.05:
                    dem_over.append(key)

    summary = {
        "totalLandmarks": sum(len(g["points"]) for g in lms_doc["groups"]),
        "buildingLinkedCount": len(queries),
        "updatedCount": len(changes),
        "maxMeshSurfDistM": round(max_surf, 5),
        "over005mMeshKeys": over_005,
        "over005mDemKeys": dem_over,
        "changes": changes,
    }
    if args.report_out and not args.check_only:
        os.makedirs(os.path.dirname(args.report_out), exist_ok=True)
        with open(args.report_out, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

    print(json.dumps({k: v for k, v in summary.items() if k != "changes"}, ensure_ascii=False))
    if over_005 or dem_over:
        sys.exit(1)


if __name__ == "__main__":
    main()
