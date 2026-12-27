#!/usr/bin/env python3
"""
Precision Architectural 3D Models for Yeongeon-dong Historic Landmarks:
  1. keijo_med_main (의과대학행정관 / 1926 경성제대 의학부 본관) — from snu_med_main.jpg
  2. w776794476 (구 공업전습소 본관, 1908, 사적 제279호) — from gongup_1908.jpg
  3. hamchunmun (함춘문, 사적 제237호, 구 경모궁 정문) — from hamchunmun.jpg
"""
import math
import os
import sys
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arch_lib import (
    ArchMeshBuilder,
    add_window,
    build_shared_materials,
    clear_scene,
    ensure_collection,
    save_export_render,
    setup_studio,
)


def build_keijo_med_main(include_modern_extension=True):
    """
    1926 Keijo Imperial Univ. Medical Hall (의과대학행정관):
      center in buildings.json = [178.02, -234.78], groundY = 49.15, minY = 41.08
      OSM footprint local offsets: X in [-12.94 .. +6.67] (center -3.14, W=19.61),
                                   Y in [-39.52 .. +39.22] (center -0.15, L=78.74)
      Main monumental Romanesque-Revival facade faces EAST (+X, Daehak-ro)!
      Deep hillside skirt down to Z = -9.8m to ground cleanly across the 8.1m DEM drop!
      - include_modern_extension=True  -> keijo_med_main.glb (Era 6 & 7: 1990s 4F-5F blind-arcade extension + SNU Medicine sign)
      - include_modern_extension=False -> keijo_med_main_1926.glb (Era 3: 1926 original 3-story parapet + subtle central stair/penthouse turret)
    """
    clear_scene()
    mats = build_shared_materials()
    col_name = "Keijo_Med_Main_1926" if include_modern_extension else "Keijo_Med_Main_1926_Orig"
    col_root = ensure_collection(col_name)
    col_studio = ensure_collection("Studio")

    root_name = "KeijoMedMain_Root" if include_modern_extension else "KeijoMedMain1926_Root"
    root = bpy.data.objects.new(root_name, None)
    root.empty_display_type = "ARROWS"
    root.location = (-3.14, -0.15, 0.0)
    col_root.objects.link(root)

    mesh_name = "KeijoMed_01_MainHall" if include_modern_extension else "KeijoMed1926_01_MainHall"
    b = ArchMeshBuilder(mesh_name, mats)

    # Local symmetric dims: X in [-9.60 .. +9.60] (19.2m), Y in [-39.10 .. +39.10] (78.2m), H = 14.10m
    hx, hy = 9.60, 39.10
    top_z = 14.10

    # 1. Deep hillside foundation skirt (-9.80 .. 0.0) & granite plinth (0.0 .. +1.05m)
    b.add_box(-hx - 0.25, hx + 0.25, -hy - 0.25, hy + 0.25, -9.80, -0.02, "granite_dark", 2.4)
    b.add_box(-hx - 0.14, hx + 0.14, -hy - 0.14, hy + 0.14, -0.04, 1.05, "granite", 2.0)

    # 2. Main 3-Story Warm Ochre-Brown Scratch-Tile Corpus (+1.02 .. +14.10m)
    b.add_box(-hx, hx, -hy, hy, 1.02, top_z, "ochre_tile", 1.5)
    # Central projecting East pavilion (Y in [-12.8 .. +12.8], projecting +1.15m East to X = +10.75!)
    cy_p = 12.80
    px_e = hx + 1.15
    b.add_box(hx - 0.2, px_e, -cy_p, cy_p, -9.80, -0.02, "granite_dark", 2.2)
    b.add_box(hx - 0.2, px_e + 0.12, -cy_p - 0.12, cy_p + 0.12, -0.04, 1.05, "granite", 2.0)
    b.add_box(hx - 0.2, px_e, -cy_p, cy_p, 1.02, top_z + 0.55, "ochre_tile", 1.5)

    # Slight end-wing projections (North & South corners, Y in [±31.5 .. ±39.1])
    for sy in (-1, 1):
        ya, yb = sorted((sy * 31.5, sy * hy))
        b.add_box(hx - 0.2, hx + 0.55, ya, yb, 1.02, top_z + 0.30, "ochre_tile", 1.5)

    # Continuous horizontal granite stringcourses + Lombard miniature-arch corbel-table frieze under 3F parapet (snu_med_main.jpg!)
    for z0, z1, ex in ((4.25, 4.52, 0.16), (7.65, 7.92, 0.16), (13.68, 13.94, 0.24)):
        b.add_box(-hx - ex, hx + ex, -hy - ex, hy + ex, z0, z1, "granite", 2.0)
        b.add_box(hx - 0.2, px_e + ex, -cy_p - ex, cy_p + ex, z0, z1, "granite", 2.0)

    # Signature Lombard corbel-table miniature-arch band directly beneath 3F East cornice (Z = 13.02 .. 13.68m, snu_med_main.jpg!)
    def add_lombard_corbel_band_east(x_face, y0, y1, z_bot=13.02, z_top=13.68, pitch=0.68):
        n_a = max(4, int(round((y1 - y0) / pitch)))
        step = (y1 - y0) / n_a
        # Recessed dark brick shadow backing & top projecting corbel brick band
        b.add_box(x_face - 0.04, x_face + 0.08, y0, y1, z_bot, z_top, "ochre_tile", 1.2)
        b.add_box(x_face, x_face + 0.20, y0 - 0.06, y1 + 0.06, z_top - 0.14, z_top, "ochre_tile", 1.2)
        for ai in range(n_a):
            ya = y0 + (ai + 0.5) * step
            # Small dark recessed semicircular lunette under each corbel arch
            b.add_box(x_face + 0.04, x_face + 0.10, ya - step * 0.34, ya + step * 0.34, z_bot + 0.06, z_top - 0.18, "shadow_void", 1.0)
            b.add_arch_frame(x_face + 0.11, ya, z_bot + 0.24, step * 0.26, step * 0.44, 0.16, axis="X", mat_key="ochre_tile", segs=8)
        for ai in range(n_a + 1):
            yp = y0 + ai * step
            # Vertical hanging brick corbel drop between mini-arches
            b.add_box(x_face + 0.04, x_face + 0.18, yp - 0.09, yp + 0.09, z_bot - 0.04, z_top - 0.12, "ochre_tile", 1.0)

    add_lombard_corbel_band_east(px_e, -cy_p + 0.3, cy_p - 0.3, z_bot=13.05, z_top=13.70, pitch=0.72)
    add_lombard_corbel_band_east(hx, -31.4, -cy_p - 0.1, z_bot=13.00, z_top=13.66, pitch=0.72)
    add_lombard_corbel_band_east(hx, cy_p + 0.1, 31.4, z_bot=13.00, z_top=13.66, pitch=0.72)
    add_lombard_corbel_band_east(hx + 0.55, -hy + 0.2, -31.5, z_bot=13.00, z_top=13.66, pitch=0.72)
    add_lombard_corbel_band_east(hx + 0.55, 31.5, hy - 0.2, z_bot=13.00, z_top=13.66, pitch=0.72)

    # 3F Parapet coping & dark flat roof terrace
    b.add_box(-hx - 0.18, hx + 0.18, -hy - 0.18, hy + 0.18, top_z, top_z + 0.55, "ochre_tile", 1.5)
    b.add_box(-hx - 0.26, hx + 0.26, -hy - 0.26, hy + 0.26, top_z + 0.55, top_z + 0.78, "granite", 2.0)
    b.add_box(hx - 0.2, px_e + 0.26, -cy_p - 0.26, cy_p + 0.26, top_z + 0.55, top_z + 0.80, "granite", 2.0)
    b.add_box(-hx + 0.5, hx - 0.5, -hy + 0.5, hy - 0.5, top_z - 0.10, top_z + 0.10, "granite_dark", 3.0)

    if include_modern_extension:
        # 2B. Authentic Upper 2-Story Single-Tier Arched Blind-Arcade Extension (4F-5F) + Dark Louvered Crown Band (snu_med_main.jpg!)
        # Set back behind 3F East parapet across full central & flanking wings: X in [-7.60 .. +8.40], Y in [-31.0 .. +31.0]
        # Exact photo count: ONE single tall blind-arch arcade tier (19 semicircular arches spanning 4F+5F, 9 aligned above the 5 central 3F bays + 5 on each wing),
        # with TWO flat rectangular ribbon window rows (4F & 5F, white sash) recessed inside each tall blind arch, topped by dark horizontal louver band & fascia sign!
        from arch_lib import make_pbr_mat
        mats["kmm_ext_wall"] = make_pbr_mat("Mat_KMM_ExtBrown", base_color=(0.35, 0.28, 0.25, 1.0), metallic=0.0, roughness=0.82)
        mats["kmm_glass_light"] = make_pbr_mat("Mat_KMM_LightGlass", base_color=(0.68, 0.74, 0.77, 1.0), metallic=0.10, roughness=0.18)
        sign_mat = make_pbr_mat("Mat_KMM_FasciaSign", base_color=(0.35, 0.28, 0.25, 1.0), metallic=0.0, roughness=0.72)
        sign_png = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "improve_e", "textures", "snu_med_sign.png")
        if os.path.exists(sign_png):
            nt = sign_mat.node_tree
            bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            tex = nt.nodes.new("ShaderNodeTexImage")
            img = bpy.data.images.load(sign_png, check_existing=True)
            img.colorspace_settings.name = "sRGB"
            try:
                img.pack()
            except Exception:
                pass
            tex.image = img
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        mats["kmm_sign"] = sign_mat

        ex_x0, ex_x1 = -7.60, 8.40
        ex_y0, ex_y1 = -31.00, 31.00
        ex_z0, ex_z1 = top_z + 0.55, top_z + 6.55  # 14.65 .. 20.65m (2 stories under 1 single blind-arch tier!)
        b.add_box(ex_x0, ex_x1, ex_y0, ex_y1, ex_z0, ex_z1, "kmm_ext_wall", 1.8)
        # 19 continuous tall blind-arch bays across Y in [-24.0 .. +24.0] (step = 2.40m -> 9 bays spanning [-10.8..+10.8] match the 5 central 3F arches at [-9.6,-4.8,0,+4.8,+9.6]!)
        n_arc = 19
        arc_pitch = 2.40
        arc_y_start = -0.5 * n_arc * arc_pitch  # -22.80 .. +22.80 (plus end piers to ±31.0)
        for ai in range(n_arc + 1):
            yp = arc_y_start + ai * arc_pitch
            b.add_box(ex_x1 - 0.06, ex_x1 + 0.34, yp - 0.23, yp + 0.23, ex_z0, ex_z1 - 0.55, "kmm_ext_wall", 1.4)
        # Vertical dark downspouts on upper arcade matching snu_med_main.jpg
        for dy_sp in (-6.0, 1.2, 8.4):
            b.add_cylinder(ex_x1 + 0.36, dy_sp, ex_z0, ex_z1 + 1.55, 0.055, 0.055, 8, "sash_dark")
        for ai in range(n_arc):
            yc = arc_y_start + (ai + 0.5) * arc_pitch
            w_bay = arc_pitch - 0.46  # 1.94m clear width inside each blind arch
            # 4F & 5F BOTH have FLAT RECTANGULAR horizontal windows (asymmetric narrow left casement + wide right pane, light reflective glass!)
            for (wz0, wz1) in ((ex_z0 + 0.15, ex_z0 + 1.42), (ex_z0 + 2.55, ex_z0 + 3.82)):
                # Recessed window glass plane
                b.add_box(ex_x1 - 0.08, ex_x1 + 0.02, yc - w_bay * 0.48, yc + w_bay * 0.48, wz0, wz1, "kmm_glass_light", 1.0)
                # Dark thin outer & asymmetric casement mullion bars (left narrow 2-pane casement + wide main pane, exact snu_med_main.jpg!)
                y_l = yc - w_bay * 0.48
                y_r = yc + w_bay * 0.48
                y_m = y_l + (y_r - y_l) * 0.26
                for ym_bar in (y_l + 0.03, y_m, y_r - 0.03):
                    b.add_box(ex_x1 + 0.01, ex_x1 + 0.06, ym_bar - 0.03, ym_bar + 0.03, wz0, wz1, "sash_dark", 1.0)
                for zm_bar in (wz0 + 0.03, wz1 - 0.03):
                    b.add_box(ex_x1 + 0.01, ex_x1 + 0.06, y_l, y_r, zm_bar - 0.03, zm_bar + 0.03, "sash_dark", 1.0)
                # Horizontal mid bar only in the narrow left casement section!
                b.add_box(ex_x1 + 0.01, ex_x1 + 0.06, y_l, y_m, 0.5 * (wz0 + wz1) - 0.025, 0.5 * (wz0 + wz1) + 0.025, "sash_dark", 1.0)
            # Solid flat spandrel panel between 4F and 5F windows AND recessed flat lunette tympanum above 5F window!
            b.add_box(ex_x1 - 0.04, ex_x1 + 0.14, yc - w_bay * 0.50, yc + w_bay * 0.50, ex_z0 + 1.42, ex_z0 + 2.55, "kmm_ext_wall", 1.4)
            b.add_box(ex_x1 - 0.04, ex_x1 + 0.08, yc - w_bay * 0.50, yc + w_bay * 0.50, ex_z0 + 3.82, ex_z1 - 0.10, "kmm_ext_wall", 1.4)
            # ONE SINGLE semicircular brick blind-arch ring crowning the top of each 2-story bay (Z center = ex_z0 + 4.22, peak ~ 20.07m)!
            b.add_arch_frame(ex_x1 + 0.18, yc, ex_z0 + 4.18, w_bay * 0.48, w_bay * 0.50 + 0.24, 0.34, axis="X", mat_key="kmm_ext_wall", segs=14)
        # Continuous upper spandrel wall above blind arches (Z = 20.05 .. 20.75m)
        b.add_box(ex_x1 - 0.05, ex_x1 + 0.34, ex_y0, ex_y1, ex_z1 - 0.60, ex_z1 + 0.10, "kmm_ext_wall", 1.6)

        # Dark horizontal open louvered band (Z = 20.75 .. 21.85m) + Top brown fascia beam w/ '서울대학교 의과대학' sign (Z = 21.85 .. 22.75m)!
        cr_z0, cr_z1 = ex_z1 + 0.10, ex_z1 + 1.20
        b.add_box(ex_x0 + 0.35, ex_x1 - 0.12, ex_y0 + 0.30, ex_y1 - 0.30, cr_z0, cr_z1, "shadow_void", 1.8)
        # Vertical posts & horizontal dark louver slats along the open penthouse gallery band
        for ai in range(n_arc + 1):
            yp = arc_y_start + ai * arc_pitch
            b.add_box(ex_x1 - 0.10, ex_x1 + 0.24, yp - 0.10, yp + 0.10, cr_z0, cr_z1, "sash_dark", 1.0)
        for lz in (cr_z0 + 0.18, cr_z0 + 0.38, cr_z0 + 0.58, cr_z0 + 0.78, cr_z0 + 0.98):
            b.add_box(ex_x1 + 0.12, ex_x1 + 0.26, ex_y0 + 0.20, ex_y1 - 0.20, lz, lz + 0.055, "sash_dark", 1.2)
        # Top solid fascia beam (Z = 21.85 .. 22.75m) carrying '서 울 대 학 교 의 과 대 학' across Y in [-13.2 .. +9.6]
        fa_z0, fa_z1 = cr_z1, cr_z1 + 0.92
        b.add_box(ex_x0 + 0.15, ex_x1 + 0.34, ex_y0, ex_y1, fa_z0, fa_z1, "kmm_ext_wall", 1.8)
        b.add_quad_uv(
            (ex_x1 + 0.355, -13.2, fa_z0 + 0.04),
            (ex_x1 + 0.355, 10.4, fa_z0 + 0.04),
            (ex_x1 + 0.355, 10.4, fa_z1 - 0.04),
            (ex_x1 + 0.355, -13.2, fa_z1 - 0.04),
            "kmm_sign", (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0),
        )
    else:
        # 2B-1926. Original 1926 3-Story Rooftop Parapet, Raised Central Attic Crest & Compact Stair Turrets (photo_1934_keijo_univ.jpg & photo_1930s_med_main.jpg):
        # No 1990s 4F-5F box extension! Clean flat roof behind 3F parapet, stepped central East attic parapet crest, and low stair access penthouses.
        b.add_box(hx - 0.2, px_e + 0.18, -5.80, 5.80, top_z + 0.55, top_z + 1.35, "ochre_tile", 1.4)
        b.add_box(hx - 0.24, px_e + 0.28, -5.92, 5.92, top_z + 1.35, top_z + 1.56, "granite", 1.8)
        # Central stair/elevator penthouse turret set back behind central pavilion parapet
        b.add_box(-3.60, 4.20, -4.80, 4.80, top_z + 0.10, top_z + 2.55, "ochre_tile", 1.5)
        b.add_box(-3.76, 4.36, -4.96, 4.96, top_z + 2.55, top_z + 2.76, "granite", 1.8)
        # North & South end stair turrets matching photo_1934_keijo_univ.jpg left/right roofline steps
        for sy_t in (-1, 1):
            yt0, yt1 = sorted((sy_t * 32.20, sy_t * 38.40))
            b.add_box(-2.80, hx + 0.35, yt0, yt1, top_z + 0.30, top_z + 2.15, "ochre_tile", 1.5)
            b.add_box(-2.96, hx + 0.50, yt0 - 0.16, yt1 + 0.16, top_z + 2.15, top_z + 2.35, "granite", 1.8)

    # 3. Grand East Front Romanesque Arched Entrance Portico (Y in [-5.6 .. +5.6], X: +10.75 .. +13.0, Z: 0..5.65m)
    port_x = px_e + 2.15
    b.add_box(px_e - 0.2, port_x + 0.2, -5.8, 5.8, -9.80, 0.0, "granite_dark", 2.0)
    b.add_box(px_e - 0.1, port_x, -5.6, 5.6, 0.0, 0.95, "granite", 1.8)
    # Front arched portico piers & stepped recessed Romanesque tile archivolts (snu_med_main.jpg!)
    for sy in (-4.1, 4.1):
        b.add_box(port_x - 1.05, port_x, sy - 1.50, sy + 1.50, 0.92, 4.85, "ochre_tile", 1.4)
        # Subtle stone impost molding at arch springing
        b.add_box(port_x - 1.12, port_x + 0.10, sy - 1.56, sy + 1.56, 2.26, 2.48, "granite", 1.5)
    b.add_arch_frame(port_x - 0.52, 0.0, 2.35, 2.02, 2.65, 1.06, axis="X", mat_key="ochre_tile", segs=18)
    b.add_arch_frame(port_x - 0.42, 0.0, 2.35, 2.12, 2.36, 1.18, axis="X", mat_key="ochre_tile", segs=18)
    b.add_arch_frame(port_x - 0.36, 0.0, 2.35, 2.52, 2.68, 1.16, axis="X", mat_key="granite", segs=18)
    # Side walls & spandrel fill up to portico cornice
    b.add_box(px_e - 0.1, port_x, -5.6, -4.6, 0.92, 4.85, "ochre_tile", 1.4)
    b.add_box(px_e - 0.1, port_x, 4.6, 5.6, 0.92, 4.85, "ochre_tile", 1.4)
    b.add_box(px_e - 0.1, port_x, -5.6, 5.6, 4.35, 4.85, "ochre_tile", 1.4)
    # Molded portico cornice + authentic brick & stone balcony balustrade parapet with corner pedestals (snu_med_main.jpg!)
    b.add_box(px_e - 0.1, port_x + 0.24, -5.84, 5.84, 4.82, 5.08, "granite", 1.8)
    b.add_box(port_x - 0.32, port_x + 0.06, -5.60, 5.60, 5.06, 5.68, "ochre_tile", 1.4)
    b.add_box(px_e - 0.1, port_x + 0.06, -5.60, -5.24, 5.06, 5.68, "ochre_tile", 1.4)
    b.add_box(px_e - 0.1, port_x + 0.06, 5.24, 5.60, 5.06, 5.68, "ochre_tile", 1.4)
    # Corner & mid balustrade stone piers + recessed balustrade panels + stone coping rail
    for py_b in (-5.42, -2.55, 2.55, 5.42):
        b.add_box(port_x - 0.38, port_x + 0.16, py_b - 0.34, py_b + 0.34, 5.04, 5.82, "granite", 1.5)
    b.add_box(px_e - 0.1, port_x + 0.18, -5.80, 5.80, 5.66, 5.86, "granite", 1.6)
    # Recessed decorative stone slots along portico parapet front
    for bi in range(7):
        by_s = -2.0 + bi * (4.0 / 6.0)
        b.add_box(port_x + 0.02, port_x + 0.10, by_s - 0.14, by_s + 0.14, 5.18, 5.56, "shadow_void", 1.0)
    # Dark shadowed recessed entrance vestibule & doors
    b.add_box(px_e - 0.10, px_e + 0.20, -2.2, 2.2, 0.92, 4.10, "shadow_void", 1.0)
    # Wide granite entrance steps
    for s in range(4):
        b.add_box(port_x + s * 0.36, port_x + (s + 1) * 0.36, -3.2 - s * 0.15, 3.2 + s * 0.15, -0.30, 0.85 - s * 0.22, "granite", 1.8)

    def _kmm_win(face, wall_coord, u_center, z0, z1, width, round_arch_top=False, panes_x=2, panes_z=3, trim_mk="granite"):
        if include_modern_extension:
            add_window(
                b, face, wall_coord, u_center, z0, z1, width,
                arched=False, round_arch_top=round_arch_top, keystone=False,
                panes_x=panes_x, panes_z=panes_z, surround_mk="ochre_tile", trim_mk=trim_mk, sash_mk="sash_dark",
            )
            return
        # Coplanar-clean (>=10.2cm glass/sash offset) window helper for keijo_med_main_1926
        hw = width * 0.5
        u0, u1 = u_center - hw, u_center + hw

        def box_loc(ua, ub, na, nb, za, zb, mk, tm=1.4):
            if face == "S":
                b.add_box(ua, ub, wall_coord - nb, wall_coord - na, za, zb, mk, tm)
            elif face == "N":
                b.add_box(ua, ub, wall_coord + na, wall_coord + nb, za, zb, mk, tm)
            elif face == "W":
                b.add_box(wall_coord - nb, wall_coord - na, ua, ub, za, zb, mk, tm)
            elif face == "E":
                b.add_box(wall_coord + na, wall_coord + nb, ua, ub, za, zb, mk, tm)

        box_loc(u0 - 0.13, u0, 0.005, 0.115, z0, z1, "ochre_tile", 1.3)
        box_loc(u1, u1 + 0.13, 0.005, 0.115, z0, z1, "ochre_tile", 1.3)
        box_loc(u0, u1, 0.104, 0.116, z0 + 0.04, z1 - 0.04, "glass", 1.0)
        ft = 0.075
        box_loc(u0, u0 + ft, 0.220, 0.240, z0 + 0.02, z1 - 0.02, "sash_dark", 1.0)
        box_loc(u1 - ft, u1, 0.220, 0.240, z0 + 0.02, z1 - 0.02, "sash_dark", 1.0)
        box_loc(u0 + ft, u1 - ft, 0.220, 0.240, z0 + 0.02, z0 + 0.02 + ft, "sash_dark", 1.0)
        if not round_arch_top:
            box_loc(u0 + ft, u1 - ft, 0.220, 0.240, z1 - 0.02 - ft, z1 - 0.02, "sash_dark", 1.0)
        for iz in range(1, panes_z):
            zm = z0 + (z1 - z0) * (iz / panes_z)
            th = 0.052 if iz == panes_z // 2 else 0.026
            box_loc(u0 + ft, u1 - ft, 0.220, 0.238, zm - th * 0.5, zm + th * 0.5, "sash_dark", 1.0)
        for ix in range(1, panes_x):
            um = u0 + width * (ix / panes_x)
            box_loc(um - 0.014, um + 0.014, 0.220, 0.238, z0 + ft, z1 - ft, "sash_dark", 1.0)
        box_loc(u0 - 0.14, u1 + 0.14, 0.115, 0.245, z0 - 0.15, z0 + 0.02, trim_mk, 1.8)
        if round_arch_top:
            z_sp = z1 - hw * 0.35
            off_n = -0.16 if face in ("S", "W") else 0.16
            if face in ("S", "N"):
                b.add_arch_frame(u_center, wall_coord + off_n, z_sp, hw - 0.04, hw + 0.24, 0.12, axis="Y", mat_key=trim_mk, segs=12)
            else:
                b.add_arch_frame(wall_coord + off_n, u_center, z_sp, hw - 0.04, hw + 0.24, 0.12, axis="X", mat_key=trim_mk, segs=12)
            box_loc(u0 + 0.06, u1 - 0.06, 0.104, 0.116, z1 - 0.04, z_sp + hw * 0.88, "glass", 1.0)
        else:
            box_loc(u0 - 0.15, u1 + 0.15, 0.115, 0.245, z1 - 0.02, z1 + 0.25, trim_mk, 1.8)

    # 4. Central Pavilion Iconic 5-Bay Romanesque Facade (East +X, matching snu_med_main.jpg!)
    ctr_ys = [-9.6, -4.8, 0.0, 4.8, 9.6]
    # Vertical brick piers rising continuously between bays
    for py in (-12.2, -7.2, -2.4, 2.4, 7.2, 12.2):
        b.add_box(px_e - 0.04, px_e + 0.28, py - 0.42, py + 0.42, 1.05, top_z + 0.45, "ochre_tile", 1.4)
    for wy in ctr_ys:
        # 2F paired rectangular windows (above portico/1F)
        _kmm_win("E", px_e, wy, 5.05, 7.25, 2.05, round_arch_top=False, panes_x=3, panes_z=3, trim_mk="granite")
        # 3F SIGNATURE tall double-height semicircular Romanesque arched windows! (snu_med_main.jpg!)
        _kmm_win("E", px_e, wy, 8.35, 12.55, 2.05, round_arch_top=True, panes_x=3, panes_z=5, trim_mk="ochre_tile")
        # 1F windows outside portico
        if abs(wy) > 6.0:
            _kmm_win("E", px_e, wy, 1.50, 3.85, 2.05, round_arch_top=False, panes_x=3, panes_z=3, trim_mk="granite")

    # 5. North & South Flanking Wings (8 bays each side on East +X AND West -X!)
    wing_ys = [-36.2, -33.0, -29.2, -26.0, -22.8, -19.6, -16.4, 16.4, 19.6, 22.8, 26.0, 29.2, 33.0, 36.2]
    for wy in wing_ys:
        xw_e = hx + 0.55 if abs(wy) > 31.5 else hx
        # East facade
        _kmm_win("E", xw_e, wy, 1.50, 3.80, 1.65, round_arch_top=False, panes_x=2, panes_z=3, trim_mk="granite")
        _kmm_win("E", xw_e, wy, 5.05, 7.25, 1.65, round_arch_top=False, panes_x=2, panes_z=3, trim_mk="granite")
        _kmm_win("E", xw_e, wy, 8.45, 11.85, 1.65, round_arch_top=(abs(wy) > 31.5), panes_x=2, panes_z=4, trim_mk="ochre_tile")
        # West campus facade
        _kmm_win("W", -hx, wy, 1.50, 3.80, 1.65, round_arch_top=False, panes_x=2, panes_z=3, trim_mk="granite")
        _kmm_win("W", -hx, wy, 5.05, 7.25, 1.65, round_arch_top=False, panes_x=2, panes_z=3, trim_mk="granite")
        _kmm_win("W", -hx, wy, 8.45, 11.85, 1.65, round_arch_top=False, panes_x=2, panes_z=4, trim_mk="granite")
    # West center bays
    for wy in ctr_ys:
        _kmm_win("W", -hx, wy, 1.50, 3.80, 1.85, round_arch_top=False, panes_x=2, panes_z=3, trim_mk="granite")
        _kmm_win("W", -hx, wy, 5.05, 7.25, 1.85, round_arch_top=False, panes_x=2, panes_z=3, trim_mk="granite")
        _kmm_win("W", -hx, wy, 8.45, 12.10, 1.85, round_arch_top=True, panes_x=2, panes_z=4, trim_mk="ochre_tile")
    # North & South end facades (4 bays each)
    for face, yw in (("N", hy), ("S", -hy)):
        for ex in (-6.4, -2.2, 2.2, 6.4):
            _kmm_win(face, yw, ex, 1.50, 3.80, 1.65, round_arch_top=False, panes_x=2, panes_z=3, trim_mk="granite")
            _kmm_win(face, yw, ex, 5.05, 7.25, 1.65, round_arch_top=False, panes_x=2, panes_z=3, trim_mk="granite")
            _kmm_win(face, yw, ex, 8.45, 11.85, 1.65, round_arch_top=False, panes_x=2, panes_z=4, trim_mk="granite")

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(56.0, -34.0, 18.0), cam_target=(0.0, 0.0, 7.5), lens=34.0, sun_rot=(48, 12, 50), ground_size=160.0)
    out_id = "keijo_med_main" if include_modern_extension else "keijo_med_main_1926"
    render_nm = "keijo_med_main_hero" if include_modern_extension else "keijo_med_main_1926_hero"
    return save_export_render(out_id, root, [obj], render_name=render_nm)


def build_keijo_med_main_1926():
    return build_keijo_med_main(include_modern_extension=False)


def build_gongup_1908():
    """
    1908 Former Industrial Training Institute Main Hall (구 공업전습소 본관, 사적 제279호):
      center in buildings.json = [357.51, 5.47], 34.0m × 15.5m, oriented rot_z = +0.196 rad (+11.24°)!
      Exact pale cool-white horizontal wooden clapboard architecture from gongup_1908.jpg:
        - U-fronted 2-story symmetric wooden corpus with projecting end pavilions
        - Central arched porch + 2F open carved white timber balustrade + stepped gable pediment
        - Dark slate hipped roof + iconic white wooden square louvered cupola & mini-dome spire!
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Gongup_1908")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new("Gongup1908_Root", None)
    root.empty_display_type = "ARROWS"
    root.rotation_euler = (0.0, 0.0, 0.196)
    col_root.objects.link(root)

    b = ArchMeshBuilder("Gongup1908_01_TimberHall", mats)

    # Local dims matching OSM 34.0m x 15.5m footprint (X in [-17.0..+17.0], Y in [-7.76..+7.76]):
    #   End towers front at Y=-7.76, recessed central body at Y=-3.90 -> 3.86m deep courtyard flank (matching gongup_1908.jpg!)
    eave_z = 8.10
    ridge_z = 10.65

    # 1. Granite Foundation Skirt (-3.2 .. +0.72m) & Main 2-story White Clapboard Volumes
    sections = [
        (-17.00, -10.35, -7.76, 7.75),  # West projecting pavilion (3.86m proud of central wing!)
        (-10.35, 10.35, -3.90, 7.75),   # Central recessed body
        (10.35, 17.00, -7.76, 7.75),    # East projecting pavilion (3.86m proud of central wing!)
    ]
    for (x0, x1, y0, y1) in sections:
        b.add_box(x0 - 0.18, x1 + 0.18, y0 - 0.18, y1 + 0.18, -3.20, -0.02, "granite_dark", 2.0)
        b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, -0.04, 0.72, "granite", 1.8)
        b.add_box(x0, x1, y0, y1, 0.70, eave_z, "clapboard", 1.35)
        # Mid timber belt course & classical bracketed wooden cornice!
        b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, 4.18, 4.44, "clapboard_trim", 1.6)
        # Main wing eave cornice ONLY on main recessed body (end pavilions rise seamlessly to their own thick tower cornice at Z=9.65m!)
        if x0 > -11.0 and x1 < 11.0:
            b.add_box(x0 - 0.24, x1 + 0.24, y0 - 0.24, y1 + 0.24, eave_z - 0.36, eave_z, "clapboard_trim", 1.6)
            b.add_box(x0 - 0.42, x1 + 0.42, y0 - 0.42, y1 + 0.42, eave_z - 0.14, eave_z + 0.12, "clapboard_trim", 1.6)

    # Corner vertical timber pilasters on end pavilions & central bay + paired eave scroll brackets (까치발, exact gongup_1908.jpg!)
    for px in (-16.75, -10.60, 10.60, 16.75):
        b.add_box(px - 0.34, px + 0.34, -7.90, -7.72, 0.72, 9.60, "clapboard_trim", 1.5)
    # Recessed wing pilaster strips (Y=-3.90) between single & double bays + paired brackets
    y_w = -3.90
    for px_w in (-10.05, -7.70, -4.15, -2.55, 2.55, 4.15, 7.70, 10.05):
        b.add_box(px_w - 0.24, px_w + 0.24, y_w - 0.10, y_w + 0.04, 0.72, eave_z - 0.36, "clapboard_trim", 1.4)
        for db in (-0.11, 0.11):
            b.add_box(px_w + db - 0.05, px_w + db + 0.05, y_w - 0.34, y_w - 0.02, eave_z - 0.56, eave_z - 0.12, "clapboard_trim", 1.0)

    # 2. Central Projecting Arched Wooden Entrance Porch + 2F Carved Balustrade + Stepped Gable!
    pw = 2.65
    py_f = -6.25
    b.add_box(-pw - 0.18, pw + 0.18, py_f - 0.25, y_w + 0.10, -3.20, 0.68, "granite", 1.8)
    for s in range(4):
        b.add_box(-1.85 - s * 0.08, 1.85 + s * 0.08, py_f - 0.25 - (s + 1) * 0.28, py_f - 0.25 - s * 0.28, -0.2, 0.64 - s * 0.16, "granite", 1.8)
    for sx in (-2.00, 2.00):
        b.add_box(sx - 0.65, sx + 0.65, py_f, y_w + 0.05, 0.66, 4.30, "clapboard", 1.3)
        b.add_box(sx - 0.72, sx + 0.72, py_f - 0.06, y_w + 0.08, 2.40, 2.54, "clapboard_trim", 1.3)
    b.add_arch_frame(0.0, py_f + 0.40, 2.45, 1.35, 1.92, 0.80, axis="Y", mat_key="clapboard_trim", segs=16)
    b.add_box(-pw, pw, py_f, y_w + 0.05, 3.80, 4.32, "clapboard_trim", 1.5)
    b.add_box(-pw - 0.26, pw + 0.26, py_f - 0.24, y_w + 0.10, 4.26, 4.52, "clapboard_trim", 1.6)
    add_window(b, "S", y_w, 0.0, 0.68, 3.72, 1.80, arched=False, keystone=False, panes_x=2, panes_z=3, is_door=True, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
    # 2F Open Carved Wooden Balustrade over Porch (3 panels + 4 pedestals)
    for sx in (-2.48, -0.88, 0.88, 2.48):
        b.add_box(sx - 0.18, sx + 0.18, py_f + 0.04, py_f + 0.42, 4.50, 5.42, "clapboard_trim", 1.2)
        b.add_box(sx - 0.23, sx + 0.23, py_f, py_f + 0.46, 5.34, 5.48, "clapboard_trim", 1.2)
    b.add_box(-2.48, 2.48, py_f + 0.08, py_f + 0.38, 5.18, 5.34, "clapboard_trim", 1.2)
    b.add_box(-2.48, 2.48, py_f + 0.10, py_f + 0.36, 4.52, 4.66, "clapboard_trim", 1.2)
    for sx in (-2.48, 2.48):
        b.add_box(sx - 0.14, sx + 0.14, py_f + 0.32, y_w + 0.02, 5.18, 5.34, "clapboard_trim", 1.2)
        for by_r in (py_f + 0.65, py_f + 1.35, py_f + 1.95):
            b.add_box(sx - 0.05, sx + 0.05, by_r - 0.05, by_r + 0.05, 4.52, 5.20, "clapboard_trim", 1.0)
    for (xa_p, xb_p) in ((-2.28, -1.08), (-0.68, 0.68), (1.08, 2.28)):
        n_b = 3
        span_b = (xb_p - xa_p) / n_b
        for bi in range(n_b):
            bx0 = xa_p + bi * span_b
            bx1 = bx0 + span_b
            b.add_oriented_cylinder((bx0 + 0.04, py_f + 0.23, 4.64), (bx1 - 0.04, py_f + 0.23, 5.20), 0.032, 0.032, 5, "clapboard_trim", False)
            b.add_oriented_cylinder((bx1 - 0.04, py_f + 0.23, 4.64), (bx0 + 0.04, py_f + 0.23, 5.20), 0.032, 0.032, 5, "clapboard_trim", False)
            b.add_box(0.5 * (bx0 + bx1) - 0.035, 0.5 * (bx0 + bx1) + 0.035, py_f + 0.18, py_f + 0.28, 4.64, 5.20, "clapboard_trim", 1.0)
    # Central 2F tripartite window + Stepped Classical Gable Pediment at Roofline (exact gongup_1908.jpg!)
    add_window(b, "S", y_w, 0.0, 4.78, 7.15, 1.95, arched=False, keystone=True, panes_x=3, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
    b.add_box(-1.25, 1.25, y_w - 0.28, y_w + 0.04, 7.18, 7.36, "clapboard_trim", 1.2)
    b.add_box(-2.35, 2.35, y_w - 0.22, y_w + 0.30, eave_z, eave_z + 1.15, "clapboard", 1.3)
    b.add_prism_xz([(-1.75, eave_z + 1.05), (1.75, eave_z + 1.05), (0.0, eave_z + 2.05)], y_w - 0.28, y_w + 0.32, "clapboard_trim", 1.4)
    for sx in (-2.05, 2.05):
        b.add_box(sx - 0.42, sx + 0.42, y_w - 0.32, y_w + 0.32, eave_z, eave_z + 1.56, "clapboard_trim", 1.3)
    for ax in (-0.34, 0.34):
        b.add_box(ax - 0.14, ax + 0.14, y_w - 0.32, y_w - 0.18, eave_z + 0.42, eave_z + 1.12, "glass", 1.0)
        b.add_box(ax - 0.19, ax + 0.19, y_w - 0.34, y_w - 0.20, eave_z + 1.10, eave_z + 1.20, "clapboard_trim", 1.0)

    # 3. South Wing Windows (exact gongup_1908.jpg rhythm: 1 single inner window + 1 closely-paired double window + narrow corner window!)
    for sign in (-1, 1):
        for wx, ww, px_w in ((sign * 3.35, 0.92, 1), (sign * 5.42, 1.18, 2), (sign * 6.82, 1.18, 2), (sign * 9.05, 0.96, 1)):
            add_window(b, "S", y_w, wx, 1.15, 3.85, ww, arched=False, keystone=False, panes_x=px_w, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
            add_window(b, "S", y_w, wx, 4.78, 7.25, ww, arched=False, keystone=False, panes_x=px_w, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
            b.add_box(wx - ww * 0.5 - 0.12, wx + ww * 0.5 + 0.12, y_w - 0.22, y_w + 0.02, 7.25, 7.38, "clapboard_trim", 1.2)
            b.add_box(wx - ww * 0.5 - 0.12, wx + ww * 0.5 + 0.12, y_w - 0.22, y_w + 0.02, 3.86, 3.98, "clapboard_trim", 1.2)

    for sign in (-1, 1):
        cx = sign * 13.68
        px0_e, px1_e = (cx - 3.32, cx + 3.32)
        side_x = px0_e if sign < 0 else px1_e
        in_x = px1_e if sign < 0 else px0_e
        face_out = "W" if sign < 0 else "E"
        face_in = "E" if sign < 0 else "W"
        y_front = -7.76
        y_tw_back = -2.20

        # End pavilion South Front Facade (Y = -7.76):
        # Note: in gongup_1908.jpg the outer corner bay (towards center courtyard!) is actually the South Front's outer bay!
        # Let's check exact gongup_1908.jpg geometry:
        #   - The tall narrow 1F/2F window + twin attic slits is ON THE SAME SOUTH-FACING PLANE (as an angled/recessed return OR projecting corner bay!),
        #   - Look at the right foreground of gongup_1908.jpg: the twin attic slits and tall narrow window face SOUTH-WEST (45-deg? No, same plane as the wing? No, they are on the WEST return wall of the East tower, which is projecting ~4m forward AND viewed from X=+2.5, Y=-18.5? Wait: on the WEST tower at left, the tall narrow window faces EAST toward the courtyard AND sits to the RIGHT of the 3 X-lattice windows — which confirms it IS on the inward flank wall! Wait: on the WEST tower at left, the tall narrow window faces SOUTH? NO! Look at its perspective vanishing point in crop_03_west_tower_full.png!)
        #   - AHA!! Look at crop_03_west_tower_full.png!!
        #     On the LEFT (West) tower, the tall narrow window has horizontal clapboard lines going UP-RIGHT (parallel to the SOUTH front wall!), NOT down-right!
        #     And immediately to its right, the wall steps BACK (inward flank) with a REGULAR 2F/1F window!
        #     WAIT A SECOND! That means BOTH the tall narrow window (+ twin attic slits) AND the 3-window X-lattice group are ON THE SAME SOUTH FRONT FACE!
        #     NO! Look at the corner crease between the tall narrow window and the X-lattice window in crop_02_east_tower_top_xwin.png!
        #     In crop_02_east_tower_top_xwin.png, the clapboard lines on BOTH sides of that vertical pilaster are PARALLEL (exact same slope UP-RIGHT)!
        #     THE TALL NARROW WINDOW + TWIN ATTIC SLITS IS ON THE SOUTH FRONT FACE OF THE END TOWER (left outer bay of the East tower, right outer bay of the West tower — i.e., the inner corner of the South face!), AND the 3 X-lattice windows are in the CENTER of the South face!
        #     That explains EVERYTHING: why the camera sees the twin attic slits AND the X-lattice window from X~+15m, Y~-19m (SE looking WNW), why both faces have the EXACT same horizontal vanishing point, and why the end pavilion is wider!
        add_window(b, "S", y_front, cx, 1.15, 3.72, 1.64, round_arch_top=True, keystone=True, panes_x=3, panes_z=2, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
        b.add_arch_frame(cx, y_front - 0.10, 2.90, 0.76, 0.96, 0.18, axis="Y", mat_key="clapboard_trim", segs=14)
        # Inner & outer flanking tall narrow 1F+2F vertical windows WITH scrolled lintel & twin attic slits ON THE SOUTH FRONT FACE!
        # Wait: let's place the tall narrow 1F/2F window + twin attic slits on the INNER side of the South front face (cx - sign*2.32),
        # AND the 3 X-lattice windows across cx - sign*0.2..cx + sign*2.4 (or symmetric: tall narrow 1F/2F + twin slits at BOTH inner & outer corners of the South front face, framing the center X-lattice 3-window group — check left tower in crop_03_west_tower_full.png: YES! Left tower has a tall narrow window on BOTH left & right of its South front face!!)!
        # Let's check width: end pavilion is X in [10.35..17.00] (6.65m wide) ->
        #   Inner bay (at cx - sign*2.55, width 1.55m): 1F narrow window (0.64m) + 2F narrow window (0.68m, Z=5.15..8.15) + scrolled lintel + twin attic slits (Z=8.70..9.45)!
        #   Center 3-window bay (at cx + sign*0.20, width 3.4m): 1F semicircular arch + 2F tripartite X-lattice windows (3x3 white X transoms, sill brackets)!
        #   Outer bay (at cx + sign*2.65): narrow 1F/2F window matching left tower!
        for du_side in (-2.55, 2.55):
            ux_s = cx + du_side
            add_window(b, "S", y_front, ux_s, 1.15, 3.78, 0.64, arched=False, keystone=False, panes_x=1, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim", sash_mk="sash_dark")
            add_window(b, "S", y_front, ux_s, 5.10, 8.15, 0.68, arched=False, keystone=False, panes_x=1, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim", sash_mk="sash_dark")
            # Scrolled lintel hood & spandrel panel + twin attic slits directly above on SOUTH FRONT FACE!
            b.add_box(ux_s - 0.52, ux_s + 0.52, y_front - 0.16, y_front + 0.04, 8.18, 8.48, "clapboard_trim", 1.0)
            b.add_box(ux_s - 0.42, ux_s + 0.42, y_front - 0.12, y_front + 0.04, 4.48, 5.02, "clapboard_trim", 1.0)
            for dx_sl in (-0.22, 0.22):
                b.add_box(ux_s + dx_sl - 0.12, ux_s + dx_sl + 0.12, y_front - 0.10, y_front + 0.04, 8.75, 9.48, "glass", 1.0)
                b.add_box(ux_s + dx_sl - 0.16, ux_s + dx_sl + 0.16, y_front - 0.14, y_front + 0.04, 8.66, 8.76, "clapboard_trim", 1.0)
            b.add_box(ux_s - 0.56, ux_s + 0.56, y_front - 0.16, y_front + 0.04, 8.54, 8.66, "clapboard_trim", 1.0)
        # Vertical dividing pilasters between the flanking narrow bays and the center X-lattice 3-window bay!
        for du_pil in (-1.78, 1.78):
            b.add_box(cx + du_pil - 0.18, cx + du_pil + 0.18, y_front - 0.14, y_front + 0.04, 0.72, 9.60, "clapboard_trim", 1.3)
        # Center 2F Tripartite X-lattice group (cx - 1.18, cx, cx + 1.18) with tall 3x3 white X-diamond lattice transoms & sill brackets!
        for du, ww, px_n in ((-1.15, 0.78, 1), (0.0, 1.18, 2), (1.15, 0.78, 1)):
            wx_c = cx + du
            add_window(b, "S", y_front, wx_c, 5.10, 9.25, ww, arched=False, keystone=False, panes_x=px_n, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
            b.add_box(wx_c - ww * 0.5 - 0.10, wx_c + ww * 0.5 + 0.10, y_front - 0.22, y_front + 0.04, 9.25, 9.40, "clapboard_trim", 1.2)
            b.add_box(wx_c - ww * 0.5 - 0.10, wx_c + ww * 0.5 + 0.10, y_front - 0.18, y_front + 0.04, 4.94, 5.10, "clapboard_trim", 1.2)
            for db_s in (-ww * 0.34, 0.0, ww * 0.34):
                b.add_box(wx_c + db_s - 0.07, wx_c + db_s + 0.07, y_front - 0.22, y_front + 0.04, 4.58, 4.96, "clapboard_trim", 1.0)
            z_tr0, z_tr1 = 8.05, 9.22
            hw_c = ww * 0.47
            b.add_box(wx_c - hw_c, wx_c + hw_c, y_front - 0.10, y_front - 0.02, z_tr0 - 0.035, z_tr0 + 0.035, "sash_white", 1.0)
            n_cx = 3
            n_cz = 3
            for ci in range(n_cx):
                cell_x0 = (wx_c - hw_c) + (2.0 * hw_c) * (ci / n_cx)
                cell_x1 = (wx_c - hw_c) + (2.0 * hw_c) * ((ci + 1) / n_cx)
                for cj in range(n_cz):
                    cz0 = z_tr0 + (z_tr1 - z_tr0) * (cj / n_cz)
                    cz1 = z_tr0 + (z_tr1 - z_tr0) * ((cj + 1) / n_cz)
                    b.add_oriented_cylinder((cell_x0, y_front - 0.06, cz0), (cell_x1, y_front - 0.06, cz1), 0.020, 0.020, 5, "sash_white", False)
                    b.add_oriented_cylinder((cell_x1, y_front - 0.06, cz0), (cell_x0, y_front - 0.06, cz1), 0.020, 0.020, 5, "sash_white", False)
                if ci > 0:
                    b.add_box(cell_x0 - 0.016, cell_x0 + 0.016, y_front - 0.08, y_front - 0.03, z_tr0, z_tr1, "sash_white", 1.0)
            for cj in range(1, n_cz):
                czh = z_tr0 + (z_tr1 - z_tr0) * (cj / n_cz)
                b.add_box(wx_c - hw_c, wx_c + hw_c, y_front - 0.08, y_front - 0.03, czh - 0.016, czh + 0.016, "sash_white", 1.0)

        # End pavilion Return Flank Wall (facing courtyard at X = ±10.35, Y in [-7.76 .. -3.90], standard 1F & 2F double-hung window visible on left tower in crop_03_west_tower_full.png!)
        y_flank = -5.85
        s_in = 1.0 if sign < 0 else -1.0
        add_window(b, face_in, in_x, y_flank, 1.18, 3.85, 0.96, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
        add_window(b, face_in, in_x, y_flank, 4.82, 7.35, 0.96, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
        for yp_fl in (-7.46, -4.18):
            b.add_box(min(in_x, in_x + s_in * 0.14), max(in_x, in_x + s_in * 0.14), yp_fl - 0.24, yp_fl + 0.24, 0.72, 9.62, "clapboard_trim", 1.4)

        # Corner Tower Attic Story (Z = 8.10 .. 9.65m) + THICK Overhanging Cornice (9.58..10.12m) + Flat Parapet Roof (10.10..11.02m)
        tw_z0, tw_z1 = eave_z - 0.04, 9.65
        b.add_box(px0_e, px1_e, y_front, y_tw_back, tw_z0, tw_z1, "clapboard", 1.35)

        # Thick multi-tier overhanging classical tower cornice (Z = 9.58 .. 10.12m, projecting 0.58m!)
        b.add_box(px0_e - 0.22, px1_e + 0.22, y_front - 0.22, y_tw_back + 0.22, 9.58, 9.76, "clapboard_trim", 1.4)
        b.add_box(px0_e - 0.40, px1_e + 0.40, y_front - 0.40, y_tw_back + 0.40, 9.74, 9.94, "clapboard_trim", 1.4)
        b.add_box(px0_e - 0.58, px1_e + 0.58, y_front - 0.58, y_tw_back + 0.58, 9.92, 10.12, "clapboard_trim", 1.4)

        # Horizontal clapboard attic parapet box above the thick cornice (Z = 10.10 .. 11.02m) + nearly flat deck roof tucked inside!
        b.add_box(px0_e - 0.06, px1_e + 0.06, y_front - 0.06, y_tw_back + 0.06, 10.10, 10.90, "clapboard", 1.35)
        b.add_box(px0_e - 0.18, px1_e + 0.18, y_front - 0.18, y_tw_back + 0.18, 10.86, 11.02, "clapboard_trim", 1.4)
        b.add_hip_roof(px0_e + 0.10, px1_e - 0.10, y_front + 0.10, y_tw_back - 0.10, 10.84, 11.04, "slate_roof", "clapboard_trim", overhang=0.0)

        # Front South Stepped Pediment & Semicircular Fanlight Lunette sitting ABOVE the thick cornice inside the flat parapet!
        b.add_box(cx - 1.58, cx + 1.58, y_front - 0.22, y_front + 0.42, 10.10, 11.32, "clapboard", 1.3)
        b.add_prism_xz([(cx - 1.68, 11.26), (cx + 1.68, 11.26), (cx, 11.90)], y_front - 0.28, y_front + 0.46, "clapboard_trim", 1.3)
        b.add_box(cx - 1.72, cx + 1.72, y_front - 0.30, y_front + 0.48, 11.18, 11.32, "clapboard_trim", 1.3)
        b.add_arch_frame(cx, y_front - 0.24, 10.22, 0.04, 0.78, 0.16, axis="Y", mat_key="glass", segs=14)
        b.add_arch_frame(cx, y_front - 0.28, 10.22, 0.70, 0.92, 0.22, axis="Y", mat_key="clapboard_trim", segs=14)
        b.add_box(cx - 0.94, cx + 0.94, y_front - 0.30, y_front - 0.12, 10.12, 10.24, "clapboard_trim", 1.0)
        for ang_m in (36, 72, 108, 144):
            rad_m = math.radians(ang_m)
            b.add_oriented_cylinder((cx, y_front - 0.29, 10.24), (cx + math.cos(rad_m) * 0.74, y_front - 0.29, 10.24 + math.sin(rad_m) * 0.74), 0.025, 0.025, 5, "sash_white", False)

    # Rear North & East/West Side Windows
    for rx in (-14.5, -11.5, -8.5, -5.5, -2.5, 0.5, 3.5, 6.5, 9.5, 12.5, 15.0):
        add_window(b, "N", 7.75, rx, 1.15, 3.85, 1.30, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
        add_window(b, "N", 7.75, rx, 4.78, 7.25, 1.30, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
    for face, wx in (("W", -17.00), ("E", 17.00)):
        for wy in (-4.8, -1.6, 1.6, 4.8):
            add_window(b, face, wx, wy, 1.15, 3.85, 1.30, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")
            add_window(b, face, wx, wy, 4.78, 7.25, 1.30, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")

    # 4. Dark Slate Hipped Roof + Iconic Central White Louvered Cupola & Mini-Dome Spire (gongup_1908.jpg!)
    b.add_hip_roof(-17.00, 17.00, y_w, 7.75, eave_z + 0.10, ridge_z, "slate_roof", "copper_trim", overhang=0.45)

    # Central White Wooden Cupola Tower (X=0, Y=+1.6, Z = 10.4 .. 15.8m!)
    cy_c = 1.6
    b.add_box(-1.32, 1.32, cy_c - 1.32, cy_c + 1.32, ridge_z - 0.50, ridge_z + 0.55, "clapboard_trim", 1.2)
    b.add_box(-1.05, 1.05, cy_c - 1.05, cy_c + 1.05, ridge_z + 0.55, ridge_z + 2.15, "clapboard_trim", 1.2)
    # Arched louver vents on 4 sides of cupola
    for sx in (-1.08, 1.08):
        b.add_box(sx - 0.04, sx + 0.04, cy_c - 0.44, cy_c + 0.44, ridge_z + 0.78, ridge_z + 1.72, "shadow_void", 1.0)
    for sy in (cy_c - 1.08, cy_c + 1.08):
        b.add_box(-0.44, 0.44, sy - 0.04, sy + 0.04, ridge_z + 0.78, ridge_z + 1.72, "shadow_void", 1.0)
    b.add_box(-1.42, 1.42, cy_c - 1.42, cy_c + 1.42, ridge_z + 2.12, ridge_z + 2.42, "clapboard_trim", 1.2)
    # White miniature bell dome & tall slender lightning spire (clearly rises to Z~15.8m in gongup_1908.jpg!)
    b.add_lathe(
        0.0, cy_c, ridge_z + 2.40,
        [(0.96, 0.0), (1.02, 0.30), (0.86, 0.68), (0.48, 1.02), (0.14, 1.22)],
        segs=16, mat_key="white_plaster", smooth=True,
    )
    b.add_cylinder(0.0, cy_c, ridge_z + 3.60, ridge_z + 5.15, 0.042, 0.012, 8, "clapboard_trim")

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-22.0, -34.0, 9.0), cam_target=(0.0, 0.0, 5.8), lens=34.0)
    return save_export_render("w776794476", root, [obj], render_name="gongup_1908_hero")


def build_hamchunmun():
    """
    Hamchunmun Gate / Yeonghuijeon Sinmun (영희전 신문 · 현 함춘문, 사적 서울 경모궁지):
      center in buildings.json = [81.07, -227.29], manifest rotationY = +0.1606 rad, offset = [0, -0.0716, 0]
      Measured 2023 KHIS repair report (p.37-41) & 2024 KHIS repair report (p.74, 80) & 1925 glass plates 7359/7363/7364:
        - Front (N-S, Y axis, X1..X4): 3 bays = 2.800 + 3.120 + 2.800 = 8.720 m
        - Side (E-W, X axis, Y1..Y3): 2 bays = 1.580 + 1.580 = 3.160 m
        - Granite single-tier stylobate: 5.160 m (E-W) x 10.460 m (N-S, 870+8720+870), top GL +0.080 m
        - 8 outer round columns (D350, base top +0.250 m) + 4 middle square columns (260x260 on Y2 X=0)
        - 3 pairs of double wooden doors on centerline Y2 (X=0) with lower X-braces & upper 2-tier 7-slat salchang
        - Transom frieze + Hong-sal vertical spears + Taegeuk medallion above all 3 door bays on Y2
        - Exposed 3-ryang-ga gable framing (no hanging pungpan), cho-ikgong brackets, 41 rafters/slope (D150)
        - Eave overhang 1.460 m E/W (total 6.080 m), gable overhang 0.890 m N/S (ridge 10.500 m, outer eave 11.300 m)
        - Elevations from GL=0: stylobate +0.080, plinth +0.250, changbang bot +3.035, eave +3.280..3.420,
          jusimdori bot +3.657, jongdori bot +4.457, ridge top +5.860(center)..+6.100(ends)
    """
    clear_scene()
    mats = build_shared_materials()
    # Keep existing authentic Joseon mineral Dancheong & weathered pine timber materials unchanged
    from arch_lib import make_pbr_mat
    mats["hc_pungpan"] = make_pbr_mat("Mat_HC_PungpanWood", base_color=(0.14, 0.082, 0.058, 1.0), metallic=0.0, roughness=0.80)
    mats["hc_door_dark"] = make_pbr_mat("Mat_HC_GateDoorDark", base_color=(0.065, 0.017, 0.013, 1.0), metallic=0.0, roughness=0.78)
    mats["hc_door_frame"] = make_pbr_mat("Mat_HC_GateDoorFrame", base_color=(0.092, 0.024, 0.018, 1.0), metallic=0.0, roughness=0.72)
    mats["hc_col_dark"] = make_pbr_mat("Mat_HC_ColumnCrimson", base_color=(0.155, 0.040, 0.032, 1.0), metallic=0.0, roughness=0.68)
    mats["hc_rafter"] = make_pbr_mat("Mat_HC_RafterWood", base_color=(0.20, 0.065, 0.048, 1.0), metallic=0.0, roughness=0.68)
    mats["hc_teal"] = make_pbr_mat("Mat_HC_DancheongTeal", base_color=(0.10, 0.25, 0.20, 1.0), metallic=0.0, roughness=0.72)
    mats["hc_red"] = make_pbr_mat("Mat_HC_DancheongRed", base_color=(0.44, 0.095, 0.070, 1.0), metallic=0.0, roughness=0.70)
    mats["hc_ochre"] = make_pbr_mat("Mat_HC_DancheongOchre", base_color=(0.62, 0.45, 0.17, 1.0), metallic=0.0, roughness=0.68)
    mats["hc_cap"] = make_pbr_mat("Mat_HC_MaguriWhite", base_color=(0.82, 0.79, 0.72, 1.0), metallic=0.0, roughness=0.74)

    col_root = ensure_collection("Hamchunmun_Gate")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new("Hamchunmun_Root", None)
    root.empty_display_type = "ARROWS"
    root.rotation_euler = (0.0, 0.0, 0.0)  # Clean CAD-aligned axes; manifest.json rotationY = +0.1606 rad
    col_root.objects.link(root)

    b = ArchMeshBuilder("Hamchunmun_01_Gate", mats)

    # Measured CAD axes (Blender +X=East, -X=West, +Y=North/X1, -Y=South/X4, +Z=Up from GL=0)
    col_ys = (-4.360, -1.560, 1.560, 4.360)  # X4, X3, X2, X1: bays 2.800 / 3.120 / 2.800 = 8.720 m
    col_xs = (-1.580, 1.580)                 # Y1 (West), Y3 (East): 1.580 + 1.580 = 3.160 m
    z_stylo = 0.080      # 기단 상 +80 mm
    z_plinth = 0.250     # 초석 상 +250 mm
    z_changbang = 3.035  # 창방 하단 +3,035 mm
    z_jusimdori = 3.657  # 주심도리 하단 +3,657 mm
    z_jongdori = 4.457   # 종도리 하단 +4,457 mm

    # 1. Granite Single-Tier Stylobate (화강석 외벌대기단: 5.160 m x 10.460 m, GL +0.080 m) + Underground Skirt
    gx, gy = 2.580, 5.230
    b.add_box(-gx - 0.04, gx + 0.04, -gy - 0.04, gy + 0.04, -1.800, -0.140, "granite_dark", 1.8)
    # Single clean granite stylobate deck (외벌대기단) with subtle recessed dark brick paving (포방전) in open bays only
    b.add_box(-gx, gx, -gy, gy, -0.140, z_stylo, "granite", 1.5)

    # 2. Columns (8 outer round D350 on granite bases + 4 middle square 260x260 on Y2 X=0)
    for cx in col_xs:
        for cy in col_ys:
            # Square/chamfered granite column base stone (화강석 초석, z = +0.080 .. +0.250 m)
            b.add_box(cx - 0.255, cx + 0.255, cy - 0.255, cy + 0.255, z_stylo, z_stylo + 0.085, "granite", 1.0)
            b.add_box(cx - 0.220, cx + 0.220, cy - 0.220, cy + 0.220, z_stylo + 0.085, z_plinth, "granite", 1.0)
            # Round column D350 (r=0.175 -> 0.168 m)
            b.add_cylinder(cx, cy, z_plinth - 0.004, z_changbang + 0.140, 0.175, 0.168, 16, "hc_col_dark", smooth=True)
    for cy in col_ys:
        # Low flat granite base pad + square center column 260x260 (각기둥) on Y2 (X=0), meeting bottom of 대량 (3.160)
        b.add_box(-0.175, 0.175, cy - 0.175, cy + 0.175, z_stylo, z_stylo + 0.040, "granite", 1.0)
        b.add_box(-0.130, 0.130, cy - 0.130, cy + 0.130, z_stylo + 0.040, 3.160, "hc_col_dark", 1.2)

    # 3. Three Pairs of Double Wooden Doors (삼문) on Centerline Y2 (X=0) + Upper Hong-sal (홍살) & Taegeuk
    door_bays = ((-4.230, -1.690), (-1.430, 1.430), (1.690, 4.230))
    for (y0, y1) in door_bays:
        ym = 0.5 * (y0 + y1)
        # Bottom threshold sill (문지방, height 10.5cm > 10cm coplanar threshold) & upper door lintel (상인방)
        b.add_box(-0.115, 0.115, y0, y1, z_stylo, 0.185, "hc_door_frame", 1.0)
        b.add_box(-0.110, 0.110, y0, y1, 2.740, 2.915, "hc_door_frame", 1.0)
        # 4 vertical door stiles for the 2 door leaves (z = 0.185 .. 2.740 m)
        for st_y in (y0 + 0.055, ym - 0.055, ym + 0.055, y1 - 0.055):
            b.add_box(-0.062, 0.062, st_y - 0.055, st_y + 0.055, 0.185, 2.740, "hc_door_frame", 1.0)
        # Horizontal rails between stiles (no overlapping coplanar faces with panels)
        for (la, lb) in ((y0 + 0.110, ym - 0.110), (ym + 0.110, y1 - 0.110)):
            lm = 0.5 * (la + lb)
            for rz_a, rz_b in ((0.185, 0.285), (1.325, 1.435), (1.645, 1.755), (2.203, 2.287), (2.642, 2.740)):
                b.add_box(-0.062, 0.062, la, lb, rz_a, rz_b, "hc_door_frame", 1.0)
            # Lower solid dark crimson door panels strictly inside rails/stiles (no overlap behind rails)
            b.add_box(-0.036, 0.036, la, lb, 0.285, 1.325, "hc_door_dark", 1.2)
            # Small mid-band panels split by center muntin
            b.add_box(-0.058, 0.058, lm - 0.036, lm + 0.036, 1.435, 1.645, "hc_door_frame", 1.0)
            b.add_box(-0.036, 0.036, la, lm - 0.036, 1.435, 1.645, "hc_door_dark", 1.2)
            b.add_box(-0.036, 0.036, lm + 0.036, lb, 1.435, 1.645, "hc_door_dark", 1.2)
            # Diagonal X-brace timber bars on both East (+X) and West (-X) faces of lower panel (same dark wood as panel)
            for sx_f in (-0.050, 0.050):
                b.add_oriented_cylinder((sx_f, la + 0.02, 0.30), (sx_f, lb - 0.02, 1.31), 0.036, 0.036, 8, "hc_door_dark", False)
                b.add_oriented_cylinder((sx_f, lb - 0.02, 0.30), (sx_f, la + 0.02, 1.31), 0.036, 0.036, 8, "hc_door_dark", False)
            # 7 vertical lattice slats per leaf (14 per bay, 2-tier salchang, split around mid rail)
            for li in range(1, 8):
                ly = la + (lb - la) * (li / 8.0)
                b.add_box(-0.026, 0.026, ly - 0.020, ly + 0.020, 1.755, 2.203, "hc_door_frame", 1.0)
                b.add_box(-0.026, 0.026, ly - 0.020, ly + 0.020, 2.287, 2.642, "hc_door_frame", 1.0)

        # Transom frieze band (z = 2.95 .. 3.44 m) + Hong-sal vertical red spears & Taegeuk (z = 3.44 .. 3.88 m)
        b.add_box(-0.085, 0.085, y0, y1, 2.950, 3.035, "hc_teal", 1.0)
        b.add_box(-0.085, 0.085, y0, y1, 3.165, 3.240, "hc_teal", 1.0)
        b.add_box(-0.065, 0.065, y0, y1, 3.360, 3.435, "hc_red", 1.0)
        b.add_box(-0.065, 0.065, y0, y1, 3.635, 3.690, "hc_red", 1.0)
        # Decorative frieze stiles between 3.035 and 3.165
        n_frieze = 7
        for fi in range(n_frieze):
            fy = y0 + 0.14 + (y1 - y0 - 0.28) * (fi / (n_frieze - 1))
            b.add_box(-0.055, 0.055, fy - 0.035, fy + 0.035, 3.035, 3.165, "hc_ochre", 1.0)
        # Short vertical lattice bars between 3.240 and 3.360
        n_short = 15
        for si in range(n_short):
            sy_b = y0 + 0.08 + (y1 - y0 - 0.16) * (si / (n_short - 1))
            b.add_box(-0.028, 0.028, sy_b - 0.018, sy_b + 0.018, 3.240, 3.360, "hc_red", 1.0)
        # Hong-sal vertical red spear pickets (홍살) + central Taegeuk medallion (태극문양)
        n_spears = 17
        for spi in range(n_spears):
            sy_p = y0 + 0.10 + (y1 - y0 - 0.20) * (spi / (n_spears - 1))
            if abs(sy_p - ym) < 0.16:
                continue
            b.add_box(-0.026, 0.026, sy_p - 0.022, sy_p + 0.022, 3.435, 3.815, "hc_red", 1.0)
            b.add_prism_yz(
                [(sy_p - 0.026, 3.815), (sy_p + 0.026, 3.815), (sy_p, 3.900)],
                -0.024, 0.024, "hc_red", 1.0,
            )
        # Centered Taegeuk medallion ring & core
        b.add_oriented_cylinder((-0.042, ym, 3.670), (0.042, ym, 3.670), 0.135, 0.135, 14, "hc_ochre", smooth=True)
        b.add_oriented_cylinder((-0.048, ym, 3.670), (0.048, ym, 3.670), 0.095, 0.095, 14, "hc_red", smooth=True)

    # 4. North & South Side Walls (X1=+4.360, X4=-4.360: 2 bays x 2 tiers plastered ochre-yellow panels, NO hanging pungpan)
    for sy in (-4.360, 4.360):
        # Bottom sill (하인방), mid rail (중인방), & top wall cap meeting underside of 대량 (z=3.160)
        b.add_box(-1.420, -0.130, sy - 0.095, sy + 0.095, 0.180, 0.310, "hc_col_dark", 1.2)
        b.add_box(0.130, 1.420, sy - 0.095, sy + 0.095, 0.180, 0.310, "hc_col_dark", 1.2)
        b.add_box(-1.420, -0.130, sy - 0.095, sy + 0.095, 1.480, 1.610, "hc_col_dark", 1.2)
        b.add_box(0.130, 1.420, sy - 0.095, sy + 0.095, 1.480, 1.610, "hc_col_dark", 1.2)
        # 2x2 warm ochre plaster panels (filling cleanly up to underside of 대량 z=3.160, no air gap)
        for (xa, xb) in ((-1.410, -0.132), (0.132, 1.410)):
            b.add_box(xa, xb, sy - 0.068, sy + 0.068, 0.310, 1.480, "hanok_plaster", 1.4)
            b.add_box(xa, xb, sy - 0.068, sy + 0.068, 1.610, 3.160, "hanok_plaster", 1.4)

    # 5. Entablature, Cho-ikgong Bracket Sets (초익공), Cross Tie-Beams (대량), & 3-Ryang-Ga Frame
    # 5A. Outer Eave Changbang (240x300, bot +3.035), Soro blocks, Jangyeo (90x240), Jusimdori (D300, bot +3.657)
    for cx in col_xs:
        for (yb0, yb1) in ((-4.360, -1.560), (-1.560, 1.560), (1.560, 4.360)):
            # Center teal changbang (240x300, z = 3.035 .. 3.335 m) with clean >=14cm meoricho collar bands (zero coplanar overlaps)
            b.add_box(cx - 0.118, cx + 0.118, yb0 + 0.44, yb1 - 0.44, z_changbang, z_changbang + 0.295, "hc_teal", 1.0)
            for end_y, s_dir in ((yb0, 1.0), (yb1, -1.0)):
                ya_r, yb_r = end_y + s_dir * 0.16, end_y + s_dir * 0.30
                ya_o, yb_o = end_y + s_dir * 0.30, end_y + s_dir * 0.44
                b.add_box(cx - 0.122, cx + 0.122, min(ya_r, yb_r), max(ya_r, yb_r), z_changbang, z_changbang + 0.295, "hc_red", 1.0)
                b.add_box(cx - 0.122, cx + 0.122, min(ya_o, yb_o), max(ya_o, yb_o), z_changbang, z_changbang + 0.295, "hc_ochre", 1.0)
            # Two soro bearing blocks per bay between changbang and jangyeo (per p.41 CAD)
            for frac in (1.0 / 3.0, 2.0 / 3.0):
                sy_s = yb0 + (yb1 - yb0) * frac
                b.add_box(cx - 0.110, cx + 0.110, sy_s - 0.095, sy_s + 0.095, z_changbang + 0.295, z_jusimdori - 0.240, "hc_ochre", 1.0)
        # Continuous eave jangyeo (90x240, z = 3.417 .. 3.657) & round jusimdori (D300, bot +3.657, center +3.807)
        # Tucked cleanly inside gable overhang (+/-4.92 m) with circular dancheong maguri end caps
        b.add_box(cx - 0.055, cx + 0.055, -4.880, 4.880, z_jusimdori - 0.240, z_jusimdori, "hc_teal", 1.0)
        b.add_oriented_cylinder((cx, -4.920, z_jusimdori + 0.150), (cx, 4.920, z_jusimdori + 0.150), 0.150, 0.150, 12, "hc_teal", smooth=True)
        for sy_cap in (-1, 1):
            b.add_oriented_cylinder((cx, sy_cap * 4.920, z_jusimdori + 0.150), (cx, sy_cap * 4.950, z_jusimdori + 0.150), 0.145, 0.145, 12, "hc_cap", smooth=False)

    # 5B. Cho-ikgong Bracket Sets (초익공 공포) at all 8 outer column heads
    for cx in col_xs:
        sx = 1.0 if cx > 0 else -1.0
        for cy in col_ys:
            # Square capital block (주두, green-teal painted matching 2023 photos & avoiding coplanar diff-mat with 대량)
            b.add_box(cx - 0.210, cx + 0.210, cy - 0.210, cy + 0.210, z_changbang + 0.140, z_changbang + 0.260, "hc_teal", 1.0)
            b.add_box(cx - 0.245, cx + 0.245, cy - 0.245, cy + 0.245, z_changbang + 0.260, z_changbang + 0.365, "hc_teal", 1.0)
            # Single-wing projecting carved ikgong tongue (초익공 쇠서)
            b.add_prism_xz(
                [
                    (cx, z_changbang + 0.150),
                    (cx + sx * 0.520, z_changbang + 0.220),
                    (cx + sx * 0.640, z_changbang + 0.320),
                    (cx + sx * 0.440, z_changbang + 0.400),
                    (cx, z_changbang + 0.380),
                ],
                cy - 0.070, cy + 0.070, "hc_red", 1.0,
            )
            # Upper haenggong bracket & lateral arms with soro blocks
            b.add_box(cx - 0.145, cx + 0.145, cy - 0.440, cy + 0.440, z_changbang + 0.365, z_changbang + 0.500, "hc_teal", 1.0)
            for dy_s in (-0.340, 0.340):
                b.add_box(cx - 0.135, cx + 0.135, cy + dy_s - 0.090, cy + dy_s + 0.090, z_changbang + 0.500, z_jusimdori - 0.005, "hc_ochre", 1.0)

    # 5C. Cross Tie-Beams (대량 360x450), King Post Struts (종대공), & Ridge Purlin Assembly (종도리 D300 bot +4.457)
    for cy in col_ys:
        # Cross tie beam (대량 360x450, z = 3.160 .. 3.610 m)
        b.add_box(-1.860, 1.860, cy - 0.175, cy + 0.175, 3.160, 3.610, "hc_teal", 1.2)
        # Carved corbels (보아지) beneath beam at outer & middle columns (Y thickness <= 0.065m so gap >= 11cm from beam faces)
        for cx_c in (-1.340, 1.340):
            b.add_box(cx_c - 0.180, cx_c + 0.180, cy - 0.065, cy + 0.065, z_changbang + 0.010, 3.160, "hc_red", 1.0)
        b.add_box(-0.360, 0.360, cy - 0.065, cy + 0.065, z_changbang + 0.010, 3.160, "hc_red", 1.0)
        # Sculpted central king post strut (종대공) with flanking scroll wings (운공/초각)
        b.add_box(-0.145, 0.145, cy - 0.145, cy + 0.145, 3.610, 4.180, "hc_teal", 1.0)
        b.add_box(-0.340, -0.145, cy - 0.060, cy + 0.060, 3.620, 4.020, "hc_red", 1.0)
        b.add_box(0.145, 0.340, cy - 0.060, cy + 0.060, 3.620, 4.020, "hc_red", 1.0)
        b.add_box(-0.210, 0.210, cy - 0.210, cy + 0.210, 4.180, 4.290, "hc_ochre", 1.0)

    # Center ridge changbang (200x240), jangyeo (90x180), & round jongdori (D300, bot +4.457, center +4.607)
    b.add_box(-0.100, 0.100, -4.400, 4.400, 4.040, 4.277, "hc_teal", 1.0)
    b.add_box(-0.050, 0.050, -4.880, 4.880, z_jongdori - 0.180, z_jongdori, "hc_teal", 1.0)
    b.add_oriented_cylinder((0.0, -4.920, z_jongdori + 0.150), (0.0, 4.920, z_jongdori + 0.150), 0.150, 0.150, 12, "hc_teal", smooth=True)
    for sy_cap in (-1, 1):
        b.add_oriented_cylinder((0.0, sy_cap * 4.920, z_jongdori + 0.150), (0.0, sy_cap * 4.950, z_jongdori + 0.150), 0.145, 0.145, 12, "hc_cap", smooth=False)

    # 6. Concave Curved Matbae Roof (맞배지붕) — Exact CAD plan (6.080 x 10.500/11.300 m) & 1925 ridge/eave curves
    ridge_y_half = 5.250   # 890 + 8,720 + 890 = 10,500 mm
    eave_x_half = 3.040    # 1,460 + 3,160 + 1,460 = 6,080 mm
    eave_y_half = 5.650    # Outer gable tile corner span = 11,300 mm (p.37 CAD & gp7364)

    def y_half_at_x(ax):
        u = min(1.0, max(0.0, ax / eave_x_half))
        return ridge_y_half + (eave_y_half - ridge_y_half) * (u ** 1.35)

    def end_lift(y, ax=0.0):
        yh = y_half_at_x(ax)
        t = min(1.0, abs(y) / yh)
        # Smooth concave lift: +0.240 m along ridge (5.860 -> 6.100 m), +0.140 m along eave (3.280 -> 3.420 m)
        u = min(1.0, max(0.0, ax / eave_x_half))
        amp = 0.240 * (1.0 - u) + 0.140 * u
        return amp * (t ** 2.0)

    # 6A. 41 Round Rafters (연목 D150 -> 말구 D135) per slope + Eave boards (평고대 70x90 & 연함 75x75)
    n_rafters = 41
    for ri in range(n_rafters):
        ry = -5.120 + 10.240 * (ri / (n_rafters - 1))
        l_in = end_lift(ry, 0.10)
        l_out = end_lift(ry, 2.94)
        for side in (-1, 1):
            p_in = (side * 0.12, ry, 4.820 + l_in * 0.55)
            p_out = (side * 2.940, ry, 3.215 + l_out)
            b.add_oriented_cylinder(p_in, p_out, 0.075, 0.068, 10, "hc_rafter", smooth=True)
            p_cap = (side * 2.968, ry, 3.204 + l_out)
            b.add_oriented_cylinder(p_out, p_cap, 0.069, 0.069, 10, "hc_cap", smooth=False)

    # Continuous eave fascia board (평고대/연함) tucked right above rafter tips
    ny_eave = 16
    for side in (-1, 1):
        for j in range(ny_eave):
            ya = -5.200 + 10.400 * (j / ny_eave)
            yb = -5.200 + 10.400 * ((j + 1) / ny_eave)
            za = 3.265 + end_lift(ya, 2.94)
            zb = 3.265 + end_lift(yb, 2.94)
            b.add_oriented_cylinder((side * 2.91, ya, za), (side * 2.91, yb, zb), 0.052, 0.052, 6, "hc_rafter", smooth=False)

    # 6B. Concave Roof Deck (East +X & West -X slopes) + Solid Roof Underside (개판 soffit)
    slope_pts = [
        (0.000, 5.260),
        (0.760, 4.655),
        (1.580, 4.095),
        (2.320, 3.645),
        (3.040, 3.280),
    ]
    ny_segs = 16
    for side in (-1, 1):
        for k in range(len(slope_pts) - 1):
            xa, za = slope_pts[k]
            xb, zb = slope_pts[k + 1]
            yha, yhb = y_half_at_x(xa), y_half_at_x(xb)
            va, vb = k * 0.55, (k + 1) * 0.55
            for j in range(ny_segs):
                f0, f1 = -1.0 + 2.0 * (j / ny_segs), -1.0 + 2.0 * ((j + 1) / ny_segs)
                ya0, ya1 = f0 * yha, f1 * yha
                yb0, yb1 = f0 * yhb, f1 * yhb
                la0, la1 = end_lift(ya0, xa), end_lift(ya1, xa)
                lb0, lb1 = end_lift(yb0, xb), end_lift(yb1, xb)
                ua0, ua1 = (f0 + 1.0) * 3.0, (f1 + 1.0) * 3.0
                # Top tiled roof surface
                p0 = (side * xa, ya0, za + la0)
                p1 = (side * xa, ya1, za + la1)
                p2 = (side * xb, yb1, zb + lb1)
                p3 = (side * xb, yb0, zb + lb0)
                if side == 1:
                    b.add_quad_uv(p0, p1, p2, p3, "giwa_roof", (ua0, va), (ua1, va), (ua1, vb), (ua0, vb))
                else:
                    b.add_quad_uv(p1, p0, p3, p2, "giwa_roof", (ua1, va), (ua0, va), (ua0, vb), (ua1, vb))
                # Solid underside sheathing (개판 soffit) 0.18 m below top surface (perpendicular gap > 0.12 m)
                s_off = 0.180
                q0 = (side * xa, ya0 * 0.992, za + la0 - s_off)
                q1 = (side * xa, ya1 * 0.992, za + la1 - s_off)
                q2 = (side * xb, yb1 * 0.992, zb + lb1 - s_off)
                q3 = (side * xb, yb0 * 0.992, zb + lb0 - s_off)
                if side == 1:
                    b.add_quad_uv(q1, q0, q3, q2, "hc_rafter", (ua1, va), (ua0, va), (ua0, vb), (ua1, vb))
                else:
                    b.add_quad_uv(q0, q1, q2, q3, "hc_rafter", (ua0, va), (ua1, va), (ua1, vb), (ua0, vb))

        # 34 Barrel-Tile Rows (수키와) + Round Eave-End Tiles (수막새) between North & South gable copings
        n_ribs = 34
        for ri in range(n_ribs):
            u_rib = -1.0 + 2.0 * (ri / (n_ribs - 1))
            for k in range(len(slope_pts) - 1):
                xa, za = slope_pts[k]
                xb, zb = slope_pts[k + 1]
                ya = u_rib * (y_half_at_x(xa) - 0.24)
                yb = u_rib * (y_half_at_x(xb) - 0.24)
                p0 = (side * xa, ya, za + end_lift(ya, xa) + 0.055)
                p1 = (side * xb, yb, zb + end_lift(yb, xb) + 0.055)
                b.add_oriented_cylinder(p0, p1, 0.058, 0.058, 6, "giwa_dark", smooth=False, tile_m=0.85)
            y_end = u_rib * (eave_y_half - 0.24)
            z_end = 3.280 + end_lift(y_end, eave_x_half)
            b.add_cylinder(side * (eave_x_half - 0.068), y_end, z_end, z_end + 0.125, 0.068, 0.068, 8, "giwa_dark", smooth=False)

    # 7. White Lime-Plastered Main Ridge (용마루 양성바름, exact top 5.860 center -> 6.100 ends) & Gable Copings (내림마루)
    ys_ridge = [-ridge_y_half + (2.0 * ridge_y_half) * (j / ny_segs) for j in range(ny_segs + 1)]
    for j in range(ny_segs):
        ya, yb = ys_ridge[j], ys_ridge[j + 1]
        z_top_a = 5.860 + end_lift(ya, 0.0)
        z_top_b = 5.860 + end_lift(yb, 0.0)
        z_bot_a = 5.240 + end_lift(ya, 0.0)
        z_bot_b = 5.240 + end_lift(yb, 0.0)
        # Lime-plastered ridge body (양성바름)
        zm_a, zm_b = z_top_a - 0.215, z_top_b - 0.215
        for side in (-1, 1):
            p0 = (side * 0.165, ya, z_bot_a)
            p1 = (side * 0.165, yb, z_bot_b)
            p2 = (side * 0.155, yb, zm_b)
            p3 = (side * 0.155, ya, zm_a)
            if side == 1:
                b.add_quad_uv(p0, p1, p2, p3, "lime_ridge")
            else:
                b.add_quad_uv(p1, p0, p3, p2, "lime_ridge")
        # Dark stacked clay cap courses (적새/부고) with upper surface flush at exact z_top (5.860 center .. 6.100 ends)
        b.add_oriented_cylinder((0.0, ya, z_top_a - 0.195), (0.0, yb, z_top_b - 0.195), 0.165, 0.165, 6, "giwa_dark", smooth=False)
        b.add_oriented_cylinder((0.0, ya, z_top_a - 0.105), (0.0, yb, z_top_b - 0.105), 0.105, 0.105, 6, "giwa_dark", smooth=False)

    # North & South Gables: Crimson Bargeboards (박공판 THK60), 7 Protruding Mokgiyeon/slope, & White Lime Naerim-maru
    for sy in (-1, 1):
        # End cap of main ridge lime wall + compact ridge-end finial (망와) flush at exact +6.100 m
        z_rend = 6.100
        b.add_box(-0.155, 0.155, sy * ridge_y_half - 0.04, sy * ridge_y_half + 0.04, 5.480, z_rend - 0.200, "lime_ridge", 1.0)
        b.add_cylinder(0.0, sy * (ridge_y_half - 0.04), z_rend - 0.200, z_rend, 0.115, 0.072, 8, "giwa_dark", smooth=True)

        for side in (-1, 1):
            # 7 protruding mokgiyeon gable rafters (목기연 75x90) under bargeboard per slope (p.41 CAD)
            for mi in range(7):
                u_m = (mi + 0.5) / 7.0
                xm = u_m * (eave_x_half - 0.18)
                # Interpolate slope height at xm
                zm = 5.260 - (5.260 - 3.280) * (xm / eave_x_half) ** 0.88 + end_lift(sy * y_half_at_x(xm), xm) - 0.170
                y_in = sy * (ridge_y_half - 0.150)
                y_out = sy * (y_half_at_x(xm) - 0.040)
                b.add_box(side * xm - 0.042, side * xm + 0.042, min(y_in, y_out), max(y_in, y_out), zm - 0.045, zm + 0.045, "hc_rafter", 1.0)

            # Crimson timber bargeboard (박공판 THK60), white lime gable coping (내림마루), & outer barge-tile edge
            for k in range(len(slope_pts) - 1):
                xa, za = slope_pts[k]
                xb, zb = slope_pts[k + 1]
                ya_b = sy * (ridge_y_half - 0.06 + 0.12 * (xa / eave_x_half))
                yb_b = sy * (ridge_y_half - 0.06 + 0.12 * (xb / eave_x_half))
                ya_n = sy * (ridge_y_half + 0.20 * (xa / eave_x_half) ** 1.2)
                yb_n = sy * (ridge_y_half + 0.20 * (xb / eave_x_half) ** 1.2)
                ya_o = sy * y_half_at_x(xa)
                yb_o = sy * y_half_at_x(xb)
                la, lb = end_lift(ya_n, xa), end_lift(yb_n, xb)
                # Crimson bargeboard (박공판)
                b.add_oriented_cylinder((side * xa, ya_b, za + la - 0.115), (side * xb, yb_b, zb + lb - 0.115), 0.095, 0.095, 6, "hc_col_dark", smooth=False)
                # White lime gable coping (내림마루 양성바름) + dark clay cap tile
                b.add_oriented_cylinder((side * xa, ya_n, za + la + 0.155), (side * xb, yb_n, zb + lb + 0.155), 0.125, 0.125, 6, "lime_ridge", smooth=False)
                b.add_oriented_cylinder((side * xa, ya_n, za + la + 0.290), (side * xb, yb_n, zb + lb + 0.290), 0.095, 0.095, 6, "giwa_dark", smooth=False)
                # Outer dark gable-edge roof tile row (방풍기왓골 extending to +/-5.650 m at eave)
                b.add_oriented_cylinder((side * xa, ya_o - sy * 0.05, za + la + 0.045), (side * xb, yb_o - sy * 0.05, zb + lb + 0.045), 0.062, 0.062, 6, "giwa_dark", smooth=False)

            # Lower gable corner collar & dark rounded mangwa cap tile (내림마루 끝 망와)
            y_nc = sy * (ridge_y_half + 0.20)
            z_ec = 3.280 + end_lift(sy * eave_y_half, eave_x_half)
            b.add_cylinder(side * (eave_x_half - 0.04), y_nc, z_ec + 0.030, z_ec + 0.285, 0.105, 0.098, 10, "lime_ridge", smooth=True)
            b.add_cylinder(side * (eave_x_half - 0.04), y_nc + sy * 0.02, z_ec + 0.280, z_ec + 0.415, 0.108, 0.072, 10, "giwa_dark", smooth=True)
            # Outer corner eave-end tile tucked flush inside exact (+/-3.040, +/-5.650, +3.420)
            b.add_cylinder(side * (eave_x_half - 0.068), sy * (eave_y_half - 0.068), z_ec, z_ec + 0.125, 0.068, 0.068, 8, "giwa_dark", smooth=False)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(11.2, -9.8, 3.8), cam_target=(0.0, 0.0, 2.8), lens=38.0, sun_rot=(46, 12, 42))
    return save_export_render("hamchunmun", root, [obj], render_name="hamchunmun_hero")


def build_all():
    r1 = build_keijo_med_main(include_modern_extension=True)
    r1_1926 = build_keijo_med_main_1926()
    r2 = build_gongup_1908()
    r3 = build_hamchunmun()
    return {"keijo_med_main": r1, "keijo_med_main_1926": r1_1926, "w776794476": r2, "hamchunmun": r3}


if __name__ == "__main__":
    if "--only-1926" in sys.argv:
        print(build_keijo_med_main_1926())
    elif "--only-hamchunmun" in sys.argv:
        print(build_hamchunmun())
    else:
        print(build_all())
