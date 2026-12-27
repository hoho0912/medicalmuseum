#!/usr/bin/env python3
"""
Task P3 Batch Architectural GLB Builder for ALL Era 6 (1978-2001) & Era 7 (2004-Present) Surrounding & Auxiliary Buildings (~3,409 GLBs):
  - Rebuilds all non-handcrafted Era 6/7 buildings (both 812 OSM buildings and 2,597 newly added Seoul official tl_spbd_buld small buildings)
  - Uses exact roof RGB sampled from the GCP-aligned 2020 Seoul orthophoto (RMS residual 0.161m):
    * Zero gray roof fallback on any building where roofColorStatus == '읽음' (each building gets a quantized sRGB roof material matching its actual orthophoto roof color!)
    * Only buildings with roofColorStatus == '읽지 못함' (deep shadow / tree cover) receive neutral roof_unreadable gray.
  - Ultra-lightweight shared untextured Principled BSDF material palette (~35-65 KB per small house GLB -> fast load for 3,431 Era 7 models in headless Chrome!)
  - Also builds hospital auxiliary structures with photo-verified signs where applicable (e.g., w1214916507 Funeral Parking, w415939739 Funeral Hall, w1214940242 blue-roof annex).

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python blender/build_era45_all.py -- --shard 0 --num-shards 8 --force
  /usr/bin/python3 blender/build_era45_all.py --update-manifest
"""
import argparse
import json
import math
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "viewer", "assets", "models")
MANIFEST_PATH = os.path.join(MODELS_DIR, "manifest.json")
BUILDINGS_PATH = os.path.join(BASE_DIR, "viewer", "data", "buildings.json")

# Handcrafted models that MUST NOT be overwritten by batch builder:
PROTECTED_IDS = {
    "daehan_main", "annex_east", "hamchunmun", "ward1_site",
    "keijo_med_main", "w776794476", "w750371347",
    "w380863258", "w613371838", "w788188054", "w788188055",
    "w613392455", "w613392454", "w788189946", "w788189947", "w788189948", "w788189949",
    "r19282599", "r19282599_1977_const", "r19282599_1978", "dental_college_1970",
    "w415939728", "w380863263", "w1027666925", "w304259111", "w613332355", "w1027666926",
    "w1409124974", "old_dental", "w1556492614",
    "new_pharm_col_u_1958", "new_med_south_wing_1960s", "new_pharm_south_annex_1968",
    "new_med_se_wing_1960s", "new_changgyeong_elem_n_1960s",
    "snu_med_main_1960s", "snu_med_basic_w_1960s",
}


def srgb_to_lin(c255):
    v = max(0.0, min(1.0, c255 / 255.0))
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def hex_to_rgb255(hex_str):
    s = str(hex_str or "#8a857e").lstrip("#")
    if len(s) != 6:
        return (138, 133, 126)
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def raw_aerial_roof_rgb(rr, gg, bb):
    """
    Task P4 Rule: Return the exact roof RGB read from the aligned 2020 Seoul orthophoto WITHOUT
    saturation boost or chromatic shifting (gray roofs stay gray!).
    """
    return (int(max(0, min(255, rr))), int(max(0, min(255, gg))), int(max(0, min(255, bb))))


def update_manifest_for_era67():
    with open(BUILDINGS_PATH, "r", encoding="utf-8") as f:
        bldgs = json.load(f)
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest_doc = json.load(f)
    models = manifest_doc.setdefault("models", {})

    added_or_updated = 0
    missing_files = []
    for b in bldgs:
        eras = b.get("eras", [])
        if not any(e in eras for e in (4, 5, 6, 7)):
            continue
        if any(e in eras for e in (1, 2, 3)):
            continue
        bid = b["id"]
        if bid in PROTECTED_IDS:
            continue
        glb_file = os.path.join(MODELS_DIR, f"{bid}.glb")
        if not os.path.exists(glb_file):
            missing_files.append(bid)
            continue

        ers = [e for e in eras if e >= 4]
        if len(ers) == 1:
            era_share = f" ({ers[0]}기 전용 모델)"
        else:
            era_share = " (" + "·".join(f"{e}기" for e in ers) + " 공용 모델)"

        cat = b.get("category", "context")
        raw_src = b.get("source", f"OSM {bid}")
        if raw_src.startswith("고지도·OSM 평면 기반 추정 매스") or raw_src.startswith("서울시 스마트서울맵"):
            src_str = raw_src + era_share
        elif cat == "hospital":
            src_str = f"정사영상·평면 기반 — {raw_src}{era_share}"
        else:
            src_str = f"고지도·OSM 평면 기반 추정 매스 — ({raw_src}){era_share}"
        src_str = src_str.replace("정밀", "").replace("일치", "")

        is_p6_hist = bid.endswith(("_e45", "_e4", "_e5", "_e6"))
        prev_entry = models.get(bid)
        if prev_entry and not is_p6_hist:
            # Preserve existing Era 7 / Era 6-7 manifest entry metadata (version/offset/pinHeight) intact when untouched!
            models[bid] = {
                **prev_entry,
                "source": src_str,
            }
        else:
            models[bid] = {
                "url": f"./assets/models/{bid}.glb",
                "version": "2026-12-11-p6" if is_p6_hist else "2026-12-11-p5",
                "offset": [0, 0, 0],
                "rotationY": 0,
                "pinHeight": round(float(b["height"]) + 2.2, 1),
                "source": src_str,
            }
        added_or_updated += 1

    # Prune manifest entries and unreferenced GLB files on disk whose building IDs were replaced
    valid_bids = {b["id"] for b in bldgs}
    stale_bids = [k for k in list(models.keys()) if k not in valid_bids]
    for k in stale_bids:
        del models[k]
        stale_glb = os.path.join(MODELS_DIR, f"{k}.glb")
        if os.path.exists(stale_glb):
            os.remove(stale_glb)
    if stale_bids:
        print(f"Removed {len(stale_bids)} replaced entries from manifest.json and disk.")

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest_doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Updated manifest.json: updated/added={added_or_updated}, total={len(models)}, missing_on_disk={len(missing_files)}")
    if missing_files:
        print("Missing sample:", missing_files[:15])
    return len(missing_files) == 0


def run_blender_batch(shard_idx: int, num_shards: int, force: bool = False, only_ids=None):
    import bpy
    from mathutils import Vector
    from mathutils.geometry import tessellate_polygon

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from arch_lib import ArchMeshBuilder, clear_scene, ensure_collection, make_pbr_mat

    clear_scene()

    # Shared lightweight procedural Principled BSDF materials (NO heavy embedded PNGs -> ~30-55 KB per GLB!)
    mats = {
        "granite_dark": make_pbr_mat("Mat_GraniteDark", base_color=(srgb_to_lin(76), srgb_to_lin(75), srgb_to_lin(73), 1.0), roughness=0.90),
        "granite": make_pbr_mat("Mat_GranitePlinth", base_color=(srgb_to_lin(154), srgb_to_lin(150), srgb_to_lin(143), 1.0), roughness=0.84),
        "alum_frame": make_pbr_mat("Mat_AlumDark", base_color=(srgb_to_lin(58), srgb_to_lin(64), srgb_to_lin(70), 1.0), metallic=0.40, roughness=0.38),
        "alum_silver": make_pbr_mat("Mat_AlumSilver", base_color=(srgb_to_lin(176), srgb_to_lin(181), srgb_to_lin(185), 1.0), metallic=0.45, roughness=0.36),
        "glass_dark": make_pbr_mat("Mat_WinGlassDark", base_color=(srgb_to_lin(40), srgb_to_lin(54), srgb_to_lin(64), 1.0), metallic=0.25, roughness=0.18),
        "glass_slate": make_pbr_mat("Mat_WinGlassSlate", base_color=(srgb_to_lin(52), srgb_to_lin(72), srgb_to_lin(82), 1.0), metallic=0.28, roughness=0.16),
        "louver_metal": make_pbr_mat("Mat_Louver", base_color=(srgb_to_lin(116), srgb_to_lin(122), srgb_to_lin(126), 1.0), metallic=0.35, roughness=0.50),
        "wall_red_brick": make_pbr_mat("Mat_WallRedBrick", base_color=(srgb_to_lin(162), srgb_to_lin(96), srgb_to_lin(76), 1.0), roughness=0.84),
        "wall_ochre_brick": make_pbr_mat("Mat_WallOchreBrick", base_color=(srgb_to_lin(176), srgb_to_lin(136), srgb_to_lin(104), 1.0), roughness=0.82),
        "wall_warm_beige": make_pbr_mat("Mat_WallWarmBeige", base_color=(srgb_to_lin(202), srgb_to_lin(186), srgb_to_lin(164), 1.0), roughness=0.80),
        "wall_light_stucco": make_pbr_mat("Mat_WallLightStucco", base_color=(srgb_to_lin(214), srgb_to_lin(210), srgb_to_lin(202), 1.0), roughness=0.80),
        "wall_stone_inst": make_pbr_mat("Mat_WallStoneInst", base_color=(srgb_to_lin(204), srgb_to_lin(207), srgb_to_lin(205), 1.0), roughness=0.76),
        "roof_unreadable": make_pbr_mat("Mat_RoofUnreadableGray", base_color=(srgb_to_lin(118), srgb_to_lin(121), srgb_to_lin(124), 1.0), roughness=0.88),
        # Traditional palace materials for new_traditional pavilions
        "hanok_plaster": make_pbr_mat("Mat_HanokPlaster", base_color=(srgb_to_lin(222), srgb_to_lin(216), srgb_to_lin(202), 1.0), roughness=0.85),
        "wood_crimson": make_pbr_mat("Mat_WoodCrimson", base_color=(srgb_to_lin(124), srgb_to_lin(48), srgb_to_lin(40), 1.0), roughness=0.78),
        "dancheong_green": make_pbr_mat("Mat_DancheongGreen", base_color=(srgb_to_lin(58), srgb_to_lin(112), srgb_to_lin(92), 1.0), roughness=0.78),
        "giwa_dark": make_pbr_mat("Mat_GiwaDark", base_color=(srgb_to_lin(54), srgb_to_lin(58), srgb_to_lin(64), 1.0), roughness=0.82),
    }

    def get_roof_mat_key(bldg_rec):
        if bldg_rec.get("roofColorStatus") == "읽지 못함":
            return "roof_unreadable"
        rr, gg, bb = hex_to_rgb255(bldg_rec.get("roofColor", "#888a8c"))
        r2, g2, b2 = raw_aerial_roof_rgb(rr, gg, bb)
        # Quantize to 6-step RGB buckets without saturation boost so read colors (including gray roofs) are preserved as-is!
        qr, qg, qb = int(round(r2 / 6.0)) * 6, int(round(g2 / 6.0)) * 6, int(round(b2 / 6.0)) * 6
        qr, qg, qb = max(0, min(255, qr)), max(0, min(255, qg)), max(0, min(255, qb))
        mk = f"roof_{qr:02x}{qg:02x}{qb:02x}"
        if mk not in mats:
            mats[mk] = make_pbr_mat(
                f"Mat_Roof_{qr:02x}{qg:02x}{qb:02x}",
                base_color=(srgb_to_lin(qr), srgb_to_lin(qg), srgb_to_lin(qb), 1.0),
                metallic=0.06 if qb > qr + 18 else 0.0,
                roughness=0.72 if qb > qr + 18 else 0.86,
            )
        return mk

    def choose_wall_and_glass(bldg_rec):
        cat = bldg_rec.get("category", "context")
        wall_hex = str(bldg_rec.get("wall", "#c6c4be")).lower()
        H = float(bldg_rec.get("height", 6.8))
        if cat == "hospital":
            w_mk = "wall_stone_inst"
            g_mk = "glass_slate"
        elif cat == "campus":
            if wall_hex in ("#b57d6a", "#b97f6a", "#a88d77", "#b8846e", "#b57a64"):
                w_mk = "wall_red_brick"
            else:
                w_mk = "wall_stone_inst"
            g_mk = "glass_slate"
        else:
            if wall_hex in ("#b57a64", "#c66b52", "#c98068"):
                w_mk = "wall_red_brick"
            elif wall_hex in ("#c8b69e", "#c2ab96"):
                w_mk = "wall_warm_beige"
            elif wall_hex in ("#d8d5ce", "#d4d2cc", "#cfd5d6"):
                w_mk = "wall_light_stucco"
            else:
                # Alternate warm beige / ochre brick / light stucco deterministically from building id so neighborhoods look authentic
                h_val = sum(ord(ch) for ch in bldg_rec["id"]) % 4
                w_mk = ("wall_warm_beige", "wall_light_stucco", "wall_ochre_brick", "wall_red_brick")[h_val]
            g_mk = "glass_slate" if H >= 12.0 else "glass_dark"
        return w_mk, g_mk

    col_work = ensure_collection("BatchWork")

    def clean_polygon_ccw(raw_plan, center):
        cx, cz = center
        pts = [(float(p[0] - cx), float(-(p[1] - cz))) for p in raw_plan]
        if len(pts) >= 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-4:
            pts.pop()
        dedup = []
        for p in pts:
            if not dedup or math.hypot(p[0] - dedup[-1][0], p[1] - dedup[-1][1]) > 0.08:
                dedup.append(p)
        if len(dedup) >= 2 and math.hypot(dedup[0][0] - dedup[-1][0], dedup[0][1] - dedup[-1][1]) < 0.08:
            dedup.pop()
        area2 = sum(dedup[i][0] * dedup[(i + 1) % len(dedup)][1] - dedup[(i + 1) % len(dedup)][0] * dedup[i][1] for i in range(len(dedup)))
        if area2 < 0.0:
            dedup.reverse()
        return dedup

    def compute_obb(pts):
        best_area = 1e18
        best = None
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if math.hypot(x1 - x0, y1 - y0) < 0.2:
                continue
            th = math.atan2(y1 - y0, x1 - x0)
            c, s = math.cos(-th), math.sin(-th)
            us = [px * c - py * s for px, py in pts]
            vs = [px * s + py * c for px, py in pts]
            min_u, max_u = min(us), max(us)
            min_v, max_v = min(vs), max(vs)
            ar = (max_u - min_u) * (max_v - min_v)
            if ar < best_area:
                best_area = ar
                best = (th, (min_u + max_u) * 0.5, (min_v + max_v) * 0.5, (max_u - min_u) * 0.5, (max_v - min_v) * 0.5)
        if best is None:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            return (0.0, (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5, (max(xs) - min(xs)) * 0.5, (max(ys) - min(ys)) * 0.5)
        return best

    def add_poly_prism(b: ArchMeshBuilder, pts, z0, z1, side_mk, top_mk=None, bot_mk=None):
        n = len(pts)
        if n < 3 or z1 <= z0 + 1e-4:
            return
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if math.hypot(x1 - x0, y1 - y0) < 1e-4:
                continue
            b.add_quad_uv((x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1), side_mk, (0, 0), (1, 0), (1, 1), (0, 1))
        tris = tessellate_polygon([[Vector((p[0], p[1], 0.0)) for p in pts]])
        if top_mk is not None:
            for i0, i1, i2 in tris:
                p0, p1, p2 = pts[i0], pts[i1], pts[i2]
                if (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]) < 0:
                    p1, p2 = p2, p1
                b.add_tri_uv((p0[0], p0[1], z1), (p1[0], p1[1], z1), (p2[0], p2[1], z1), top_mk, (0, 0), (1, 0), (0, 1))
        if bot_mk is not None:
            for i0, i1, i2 in tris:
                p0, p1, p2 = pts[i0], pts[i1], pts[i2]
                if (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]) > 0:
                    p1, p2 = p2, p1
                b.add_tri_uv((p0[0], p0[1], z0), (p1[0], p1[1], z0), (p2[0], p2[1], z0), bot_mk, (0, 0), (1, 0), (0, 1))

    def add_edge_strip(b: ArchMeshBuilder, x0, y0, x1, y1, z0, z1, d_in, d_out, mat_key, ext_ends=0.0):
        dx, dy = x1 - x0, y1 - y0
        elen = math.hypot(dx, dy)
        if elen < 1e-4 or z1 <= z0 + 1e-4:
            return
        tx, ty = dx / elen, dy / elen
        nx, ny = ty, -tx
        cx = (x0 + x1) * 0.5 + nx * ((d_out - d_in) * 0.5)
        cy = (y0 + y1) * 0.5 + ny * ((d_out - d_in) * 0.5)
        cz = (z0 + z1) * 0.5
        rot_z = math.atan2(dy, dx)
        b.add_oriented_box(cx, cy, cz, elen + ext_ends * 2.0, d_in + d_out, z1 - z0, rot_z, mat_key, tile_m=2.8)

    def add_oriented_pitched_roof(b: ArchMeshBuilder, pts, z_eave, ridge_h, roof_mk, trim_mk, is_gable=False, overhang=0.38):
        th, cu, cv, hw, hd = compute_obb(pts)
        ct, st = math.cos(th), math.sin(th)
        def loc_to_w(u, v, z):
            return ((cu + u) * ct - (cv + v) * st, (cu + u) * st + (cv + v) * ct, z)
        uh = hw + overhang
        vh = hd + overhang
        z_top = z_eave + ridge_h
        b.add_oriented_box(cu * ct - cv * st, cu * st + cv * ct, z_eave - 0.08, uh * 2.0, vh * 2.0, 0.20, th, trim_mk, 2.4)
        SW, SE, NE, NW = loc_to_w(-uh, -vh, z_eave), loc_to_w(uh, -vh, z_eave), loc_to_w(uh, vh, z_eave), loc_to_w(-uh, vh, z_eave)
        if uh >= vh:
            inset = 0.0 if is_gable else min(vh * 0.85, uh * 0.55)
            RL, RR = loc_to_w(-uh + inset, 0.0, z_top), loc_to_w(uh - inset, 0.0, z_top)
            b.add_quad_uv(SW, SE, RR, RL, roof_mk, (0, 0), (1, 0), (1, 1), (0, 1))
            b.add_quad_uv(NE, NW, RL, RR, roof_mk, (0, 0), (1, 0), (1, 1), (0, 1))
            b.add_tri_uv(NW, SW, RL, trim_mk if is_gable else roof_mk, (0, 0), (1, 0), (0.5, 1))
            b.add_tri_uv(SE, NE, RR, trim_mk if is_gable else roof_mk, (0, 0), (1, 0), (0.5, 1))
        else:
            inset = 0.0 if is_gable else min(uh * 0.85, vh * 0.55)
            RS, RN = loc_to_w(0.0, -vh + inset, z_top), loc_to_w(0.0, vh - inset, z_top)
            b.add_quad_uv(SE, NE, RN, RS, roof_mk, (0, 0), (1, 0), (1, 1), (0, 1))
            b.add_quad_uv(NW, SW, RS, RN, roof_mk, (0, 0), (1, 0), (1, 1), (0, 1))
            b.add_tri_uv(SW, SE, RS, trim_mk if is_gable else roof_mk, (0, 0), (1, 0), (0.5, 1))
            b.add_tri_uv(NE, NW, RN, trim_mk if is_gable else roof_mk, (0, 0), (1, 0), (0.5, 1))

    def point_in_poly(px, py, pts):
        inside = False
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if ((y1 > py) != (y2 > py)) and (px < (x2 - x1) * (py - y1) / (y2 - y1 + 1e-12) + x1):
                inside = not inside
        return inside

    def min_dist_to_edges(px, py, pts):
        best = 1e9
        n = len(pts)
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
            d = math.hypot(px - (ax + t * dx), py - (ay + t * dy))
            if d < best:
                best = d
        return best

    def export_single_glb(bid, root, objs):
        from arch_lib import guard_master_model_write
        glb_path = os.path.join(MODELS_DIR, f"{bid}.glb")
        guard_master_model_write(model_id=bid, target_path=glb_path)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        root.select_set(True)
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = root
        bpy.ops.export_scene.gltf(
            filepath=glb_path,
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_materials="EXPORT",
            export_texcoords=True,
            export_normals=True,
        )
        meshes_to_del = [o.data for o in objs if o.data is not None]
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.objects.remove(root, do_unlink=True)
        for m in meshes_to_del:
            if m.users == 0:
                bpy.data.meshes.remove(m)

    def build_palace_glb(bid, bldg_rec):
        pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
        if len(pts) < 3:
            return False
        H = max(4.5, float(bldg_rec["height"]))
        gY = float(bldg_rec["groundY"])
        minY = float(bldg_rec.get("minGroundY", gY))
        skirt_z = round(min(-2.2, (minY - gY) - 1.8), 2)
        root = bpy.data.objects.new(f"{bid}_Root", None)
        col_work.objects.link(root)
        b = ArchMeshBuilder(f"{bid}_Palace", mats)
        add_poly_prism(b, pts, skirt_z, 0.65, "granite", top_mk="granite", bot_mk="granite_dark")
        ridge_h = min(3.5, max(1.7, H * 0.42))
        eave_z = max(2.8, H - ridge_h)
        add_poly_prism(b, pts, 0.65, eave_z, "hanok_plaster")
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            add_edge_strip(b, x0, y0, x1, y1, eave_z - 0.35, eave_z, 0.10, 0.18, "dancheong_green")
            b.add_cylinder(x0, y0, 0.65, eave_z, 0.16, 0.15, 8, "wood_crimson")
        add_oriented_pitched_roof(b, pts, eave_z, ridge_h, "giwa_dark", "wood_crimson", is_gable=False, overhang=0.75)
        obj = b.build_object(col_work, parent=root)
        export_single_glb(bid, root, [obj])
        return True

    def build_architectural_glb(bid, bldg_rec):
        if bldg_rec.get("category") == "palace":
            return build_palace_glb(bid, bldg_rec)
        pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
        if len(pts) < 3:
            return False

        is_hist_village = bid.endswith(("_e45", "_e4", "_e5", "_e6"))
        H = max(3.0 if is_hist_village else 3.2, float(bldg_rec["height"]))
        levels = max(1, int(bldg_rec.get("levels") or max(1, round(H / (3.0 if is_hist_village else 3.2)))))
        roof_type = bldg_rec.get("roof", "flat")
        is_pitched = roof_type in ("hip", "gable")
        if is_hist_village:
            ridge_h = (0.85 if levels == 1 else 1.15) if is_pitched else 0.0
            wall_h = max(2.15, H - ridge_h)
        else:
            ridge_h = min(2.4, max(1.1, H * 0.24)) if is_pitched else 0.0
            wall_h = max(2.6, H - ridge_h)
        floor_h = wall_h / max(1, levels)

        gY = float(bldg_rec["groundY"])
        minY = float(bldg_rec.get("minGroundY", gY))
        skirt_z = round(min(-2.2, (minY - gY) - 1.8), 2)
        area = float(bldg_rec.get("area", 80.0))

        cladding_mk, glass_mk = choose_wall_and_glass(bldg_rec)
        if is_hist_village:
            roof_mk = "giwa_dark" if is_pitched else get_roof_mat_key(bldg_rec)
        else:
            roof_mk = get_roof_mat_key(bldg_rec)

        root = bpy.data.objects.new(f"{bid}_Root", None)
        col_work.objects.link(root)
        b = ArchMeshBuilder(f"{bid}_Arch", mats)

        plinth_top = min(0.45 if is_hist_village else 0.50, wall_h * 0.15)
        add_poly_prism(b, pts, skirt_z, plinth_top, "granite", bot_mk="granite_dark")
        add_poly_prism(b, pts, plinth_top, wall_h, glass_mk, top_mk=(None if is_pitched else roof_mk))

        is_large = (not is_hist_village) and (area >= 220.0 or H >= 11.5)
        spandrel_d = 0.28 if is_large else 0.14
        spandrel_h = max(0.30, floor_h * (0.48 if is_hist_village else 0.42))
        mullion_step = 4.2 if is_large else (2.8 if is_hist_village else 3.4)
        mullion_w = 0.36 if is_large else 0.26
        parapet_h = 0.0 if is_pitched else (0.32 if is_hist_village else (0.95 if H >= 14.0 else (0.65 if H >= 7.5 else 0.45)))

        n = len(pts)
        best_entry = None
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            elen = math.hypot(x1 - x0, y1 - y0)
            if elen < 0.22:
                continue
            tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
            nx, ny = ty, -tx
            rot_z = math.atan2(ty, tx)
            if elen >= 3.2 and (best_entry is None or elen > best_entry[0]):
                best_entry = (elen, x0, y0, x1, y1, nx, ny, rot_z)

            for fl in range(1, levels + 1):
                zf = fl * floor_h
                z_bot = max(plinth_top + 0.12, zf - spandrel_h * 0.55)
                z_top = min(wall_h + 0.05, zf + spandrel_h * 0.45)
                if z_top > z_bot + 0.05:
                    add_edge_strip(b, x0, y0, x1, y1, z_bot, z_top, 0.08, spandrel_d, cladding_mk, ext_ends=0.08)

            if not is_pitched:
                # Thin perimeter parapet (0.24m inward so the colored roof deck dominates from top-down aerial view!)
                add_edge_strip(b, x0, y0, x1, y1, wall_h - 0.05, wall_h + parapet_h, 0.20, spandrel_d + 0.05, cladding_mk, ext_ends=0.10)

            h_pier = wall_h + parapet_h - plinth_top
            if h_pier > 0.2:
                b.add_oriented_box(x0, y0, plinth_top + h_pier * 0.5, mullion_w * 1.35, mullion_w * 1.35, h_pier, rot_z, cladding_mk, 2.8)
            if elen >= mullion_step * 1.4:
                n_bays = max(2, min(20, int(round(elen / mullion_step))))
                for k in range(1, n_bays):
                    frac = k / n_bays
                    px = x0 + (x1 - x0) * frac + nx * (spandrel_d * 0.45)
                    py = y0 + (y1 - y0) * frac + ny * (spandrel_d * 0.45)
                    b.add_oriented_box(px, py, plinth_top + h_pier * 0.5, mullion_w, spandrel_d * 0.9, h_pier, rot_z, cladding_mk, 2.8)

        if best_entry is not None and area >= 45.0:
            elen, x0, y0, x1, y1, nx, ny, rot_z = best_entry
            mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
            dw = min(3.6 if is_large else 1.9, elen * 0.38)
            dh = min(2.9 if is_large else 2.25, wall_h * 0.75)
            cd = 1.8 if is_large else 0.95
            b.add_oriented_box(mx + nx * (cd * 0.5 + 0.1), my + ny * (cd * 0.5 + 0.1), dh + 0.18, dw + 0.7, cd, 0.22, rot_z, "alum_silver" if is_large else cladding_mk, 2.0)

        if is_pitched:
            add_oriented_pitched_roof(b, pts, wall_h, ridge_h, roof_mk, "granite", is_gable=(roof_type == "gable"), overhang=(0.30 if is_hist_village else 0.36))
        elif (not is_hist_village) and area >= 180.0 and H >= 8.5:
            # Compact stair penthouse tinted with roof/wall material so roof color stays primary
            cx_p = sum(p[0] for p in pts) / len(pts)
            cy_p = sum(p[1] for p in pts) / len(pts)
            if point_in_poly(cx_p, cy_p, pts) and min_dist_to_edges(cx_p, cy_p, pts) >= 2.2:
                th_obb, _, _, _, _ = compute_obb(pts)
                ph_h = 2.4 if H >= 12.0 else 1.8
                b.add_oriented_box(cx_p, cy_p, wall_h + ph_h * 0.5, 4.2, 3.2, ph_h, th_obb, cladding_mk, 2.5)
                b.add_oriented_box(cx_p, cy_p, wall_h + ph_h + 0.08, 4.4, 3.4, 0.16, th_obb, roof_mk, 2.5)

        obj = b.build_object(col_work, parent=root)
        export_single_glb(bid, root, [obj])
        return True

    with open(BUILDINGS_PATH, "r", encoding="utf-8") as f:
        bldgs = json.load(f)

    targets = []
    for b in bldgs:
        eras = b.get("eras", [])
        if not any(e in eras for e in (4, 5, 6, 7)) or any(e in eras for e in (1, 2, 3)):
            continue
        bid = b["id"]
        if bid in PROTECTED_IDS:
            continue
        if only_ids and bid not in only_ids:
            continue
        glb_path = os.path.join(MODELS_DIR, f"{bid}.glb")
        if not force and os.path.exists(glb_path) and os.path.getsize(glb_path) > 500:
            continue
        targets.append(b)

    my_targets = [b for idx, b in enumerate(targets) if idx % num_shards == shard_idx]
    print(f"[Shard {shard_idx}/{num_shards}] Building {len(my_targets)} / {len(targets)} Era 6/7 GLBs...")
    built = 0
    for k, b in enumerate(my_targets, 1):
        if build_architectural_glb(b["id"], b):
            built += 1
        if k % 80 == 0 or k == len(my_targets):
            print(f"[Shard {shard_idx}] Progress: {k}/{len(my_targets)} (built={built}, last={b['id']})")
    print(f"[Shard {shard_idx}] DONE: built {built} GLBs.")


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only-id", action="append", default=[])
    ap.add_argument("--update-manifest", action="store_true")
    args = ap.parse_args(argv)

    if args.update_manifest:
        sys.exit(0 if update_manifest_for_era67() else 1)
    else:
        run_blender_batch(args.shard, args.num_shards, force=args.force, only_ids=set(args.only_id) if args.only_id else None)


if __name__ == "__main__":
    main()
