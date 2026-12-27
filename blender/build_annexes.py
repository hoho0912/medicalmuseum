#!/usr/bin/env python3
"""
Precision Architectural 3D Models for Daehan Uiwon 1911 Flanking Annexes:
  1. annex_east (동쪽 날개채 / 현 의학박물관 별관) — from commons_gov_hosp_main.jpg & commons_gov_hosp_1921.jpg
  2. annex_west (서쪽 날개채, 1911~1980 철거) — from commons_gov_hosp_1921.jpg
"""
import math
import sys
import os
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


def _chamfer_rect_pts(x0, x1, y0, y1, c_sw, c_se, c_ne, c_nw):
    """Return CCW 2D polygon vertices of a rectangle with per-corner 45 deg chamfers."""
    pts = []
    pts.append((x0 + c_sw, y0) if c_sw > 1e-4 else (x0, y0))
    if c_se > 1e-4:
        pts.append((x1 - c_se, y0))
        pts.append((x1, y0 + c_se))
    else:
        pts.append((x1, y0))
    if c_ne > 1e-4:
        pts.append((x1, y1 - c_ne))
        pts.append((x1 - c_ne, y1))
    else:
        pts.append((x1, y1))
    if c_nw > 1e-4:
        pts.append((x0 + c_nw, y1))
        pts.append((x0, y1 - c_nw))
    else:
        pts.append((x0, y1))
    if c_sw > 1e-4:
        pts.append((x0, y0 + c_sw))
    return pts


def _add_poly_prism(builder, pts_xy, z0, z1, mat_key, tile_m=1.5):
    """Extrude a CCW 2D polygon from z0 to z1 with box-projected world-meter UVs."""
    import bmesh
    mi = builder._get_mat_index(mat_key)
    bot = [builder.bm.verts.new((x, y, z0)) for (x, y) in pts_xy]
    top = [builder.bm.verts.new((x, y, z1)) for (x, y) in pts_xy]
    n = len(pts_xy)
    faces = []
    for loop_v in (list(reversed(bot)), top):
        try:
            f = builder.bm.faces.new(loop_v)
            f.material_index = mi
            faces.append(f)
        except ValueError:
            pass
    for i in range(n):
        j = (i + 1) % n
        try:
            fs = builder.bm.faces.new((bot[i], bot[j], top[j], top[i]))
            fs.material_index = mi
            faces.append(fs)
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(builder.bm, faces=faces)
    builder._apply_box_uv(faces, tile_m=tile_m)


def _add_curved_console_bracket(b, cx, cy, z0, z1, ang, w=0.22, depth_bot=0.14, depth_top=0.34, mat_key="granite"):
    """Sculpted convex curved Baroque stone bracket console facing outward along angle `ang` (matching HS248 turret close-up!)."""
    nx, ny = math.cos(ang), math.sin(ang)
    h = z1 - z0
    # 7-tier smooth convex S-console profile: round belly bulging near top, pinched neck, small scroll foot at base
    tiers = [
        (0.00, 0.14, depth_bot * 1.12),
        (0.14, 0.28, depth_bot * 0.86),
        (0.28, 0.44, depth_top * 0.68),
        (0.44, 0.62, depth_top * 0.90),
        (0.62, 0.80, depth_top * 1.04),
        (0.80, 0.92, depth_top * 0.96),
        (0.92, 1.00, depth_top * 0.86),
    ]
    for f0, f1, d in tiers:
        zm = z0 + h * 0.5 * (f0 + f1)
        dz = h * (f1 - f0) + 0.008
        b.add_oriented_box(cx + nx * (d * 0.5), cy + ny * (d * 0.5), zm, d, w, dz, ang, mat_key, 1.2)


def _add_tri_roof_dormer(b, cx, cy, z_base, w=1.45, h=0.88, depth=1.15, facing="S"):
    """Small triangular copper-hooded roof dormer vent matching HS248 East Annex roof (3 on South, 1 on East)."""
    hw = w * 0.5
    if facing == "S":
        # Dark recessed triangular louver vent facing -Y, copper pitched hood extending +Y into slope
        b.add_prism_xz([(cx - hw + 0.10, z_base), (cx + hw - 0.10, z_base), (cx, z_base + h - 0.12)], cy - 0.02, cy + 0.18, "shadow_void", 1.0)
        b.add_prism_xz([(cx - hw - 0.08, z_base - 0.04), (cx - hw - 0.08, z_base + 0.08), (cx, z_base + h + 0.06), (cx, z_base + h - 0.06)], cy - 0.12, cy + depth, "copper_trim", 1.2)
        b.add_prism_xz([(cx, z_base + h - 0.06), (cx, z_base + h + 0.06), (cx + hw + 0.08, z_base + 0.08), (cx + hw + 0.08, z_base - 0.04)], cy - 0.12, cy + depth, "copper_trim", 1.2)
        b.add_box(cx - hw, cx + hw, cy - 0.08, cy + 0.12, z_base - 0.05, z_base + 0.04, "copper_trim", 1.0)
    elif facing == "E":
        b.add_prism_yz([(cy - hw + 0.10, z_base), (cy + hw - 0.10, z_base), (cy, z_base + h - 0.12)], cx - 0.18, cx + 0.02, "shadow_void", 1.0)
        b.add_prism_yz([(cy - hw - 0.08, z_base - 0.04), (cy - hw - 0.08, z_base + 0.08), (cy, z_base + h + 0.06), (cy, z_base + h - 0.06)], cx - depth, cx + 0.12, "copper_trim", 1.2)
        b.add_prism_yz([(cy, z_base + h - 0.06), (cy, z_base + h + 0.06), (cy + hw + 0.08, z_base + 0.08), (cy + hw + 0.08, z_base - 0.04)], cx - depth, cx + 0.12, "copper_trim", 1.2)
        b.add_box(cx - 0.12, cx + 0.08, cy - hw, cy + hw, z_base - 0.05, z_base + 0.04, "copper_trim", 1.0)


def _add_hs248_brick_window(b, face, coord, u, z0, z1, w, panes_x=2, panes_z=3):
    """Brick window with flush granite sill, side stone impost blocks & keystone (exact HS248 East Annex detail).
    Glass outer plane sits 10.5cm proud of the backing brick wall (within 16cm brick reveals) so no coplanar overlap occurs."""
    def box_loc(u0, u1, n0, n1, zz0, zz1, mk, tm=1.4):
        if face == "S":
            b.add_box(u0, u1, coord - n1, coord - n0, zz0, zz1, mk, tile_m=tm)
        elif face == "N":
            b.add_box(u0, u1, coord + n0, coord + n1, zz0, zz1, mk, tile_m=tm)
        elif face == "E":
            b.add_box(coord + n0, coord + n1, u0, u1, zz0, zz1, mk, tile_m=tm)
        elif face == "W":
            b.add_box(coord - n1, coord - n0, u0, u1, zz0, zz1, mk, tile_m=tm)

    hw = w * 0.5
    u0, u1 = u - hw, u + hw
    # Side brick reveals embedded into wall (-0.02 .. +0.16)
    box_loc(u0 - 0.13, u0 + 0.04, -0.02, 0.16, z0, z1, "red_brick", 1.3)
    box_loc(u1 - 0.04, u1 + 0.13, -0.02, 0.16, z0, z1, "red_brick", 1.3)
    # Top brick lintel & bottom sill apron
    box_loc(u0 - 0.13, u1 + 0.13, -0.02, 0.16, z1 - 0.04, z1 + 0.16, "red_brick", 1.3)
    # Glass core (outer face at +0.105m >= 0.10m from wall_coord -> zero coplanar overlap with red_brick wall)
    box_loc(u0 + 0.04, u1 - 0.04, 0.055, 0.105, z0 + 0.04, z1 - 0.04, "glass", 1.0)
    # White sash perimeter frame & muntin grid (+0.105 .. +0.135)
    for uz0, uz1 in ((u0 + 0.02, u0 + 0.07), (u1 - 0.07, u1 - 0.02)):
        box_loc(uz0, uz1, 0.105, 0.135, z0 + 0.02, z1 - 0.02, "sash_white", 1.0)
    for zz0, zz1 in ((z0 + 0.02, z0 + 0.07), (z1 - 0.07, z1 - 0.02)):
        box_loc(u0 + 0.02, u1 - 0.02, 0.105, 0.135, zz0, zz1, "sash_white", 1.0)
    for ix in range(1, panes_x):
        um = u0 + (u1 - u0) * (ix / panes_x)
        box_loc(um - 0.022, um + 0.022, 0.105, 0.135, z0 + 0.05, z1 - 0.05, "sash_white", 1.0)
    for iz in range(1, panes_z):
        zm = z0 + (z1 - z0) * (iz / panes_z)
        box_loc(u0 + 0.05, u1 - 0.05, 0.105, 0.135, zm - 0.022, zm + 0.022, "sash_white", 1.0)
    # Crisp granite sill + paired corner impost blocks + center keystone (matching hs248_ae_south.png!)
    box_loc(u - hw - 0.12, u + hw + 0.12, -0.04, 0.18, z0 - 0.14, z0 + 0.02, "granite", 1.4)
    for du in (-hw - 0.10, hw + 0.10):
        box_loc(u + du - 0.11, u + du + 0.11, -0.03, 0.175, z1 - 0.24, z1 + 0.18, "granite", 1.2)
    box_loc(u - 0.13, u + 0.13, -0.03, 0.185, z1 - 0.04, z1 + 0.30, "granite", 1.2)


def build_annex_east():
    """
    1911 East Annex (동쪽 날개채 / 현 서울대병원 의학박물관 별관):
      Primary reference: HS248 3D photogrammetry scan (sources/scan_HS248/HS248_Daehan_Hospital,_Seoul_low.obj)
      aligned via out/scan_check/scan_alignment.json into annex_east local Blender coords
      (center [37.14, -5.15], gY = 51.24m; local terrace Z_g = 0.65m matching Daehan Uiwon yard 51.89m ASL):
        - West link gallery: X [-13.20 .. -8.93], Y [-0.89 .. +7.19], eave 5.80m, hip/gable ridge 7.35m
        - South stepped 4-pinnacle Baroque Dutch gable wing: X [-8.93 .. -3.08], Y [-8.41 .. +7.75], peak 9.55m
        - Mid 3-window recessed wing: X [-3.08 .. +3.55], Y [-6.31 .. +7.79], main hip ridge 9.95m + 3 triangular dormers
        - Recessed flat-roofed entry vestibule: X [+3.55 .. +5.95], Y [-6.70 .. -2.50], curved copper awning + scrolled parapet
        - East & rear wings: X [+9.50 .. +17.45], Y [-4.15 .. +8.03], 1 east triangular dormer + rear hip roof
        - SE Chamfered-Square Octagonal Turret (AnnexEast_02_OctagonalTurret) centered at exact HS248 scan center (+9.75, -8.26):
            6.44x6.44m chamfered-square brick shaft (t_ch=1.02m), flush clinker plinth & water-table (6.76m), pedimented S & E
            windows, 3-window brick clerestory with curved white stone S-brackets, 7.44x7.44m dark copper eave cornice (Z=9.96m),
            sloped 2-tier copper attic drum collar (6.48->5.20m), curved octagonal dome (Z=10.76..13.24m, base 5.16m) with 4
            bull's-eye oculus medallions (Z=11.96m), square-chamfered louvered cupola (0.88m neck, 1.28m eave, cap Z=15.05m),
            and 1913-1928 archival lightning-rod spire to Z = 16.75m!
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Annex_East_1911")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new("AnnexEast_Root", None)
    root.empty_display_type = "ARROWS"
    col_root.objects.link(root)

    # ------------------------------------------------------------------
    # 1. Main 1-Story Brick Wings, West Link, 4-Pinnacle South Gable, Entry & Roofs
    # ------------------------------------------------------------------
    b_wing = ArchMeshBuilder("AnnexEast_01_MainWings", mats)
    z_g = 0.65
    z_wt0, z_wt1 = 1.82, 2.02
    eave_z = 5.92
    ridge_z = 9.92

    def add_wing_base(x0, x1, y0, y1, ez=eave_z):
        b_wing.add_box(x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, -3.80, z_g + 0.02, "granite_dark", 2.0)
        b_wing.add_box(x0 - 0.07, x1 + 0.07, y0 - 0.07, y1 + 0.07, z_g - 0.04, z_wt0 + 0.02, "plinth_brick", 1.25)
        b_wing.add_box(x0 - 0.14, x1 + 0.14, y0 - 0.14, y1 + 0.14, z_wt0, z_wt1, "granite", 1.8)
        b_wing.add_box(x0, x1, y0, y1, z_wt1 - 0.02, ez - 0.18, "red_brick", 1.35)
        b_wing.add_box(x0 - 0.14, x1 + 0.14, y0 - 0.14, y1 + 0.14, ez - 0.22, ez, "granite", 1.8)
        b_wing.add_box(x0 - 0.22, x1 + 0.22, y0 - 0.22, y1 + 0.22, ez, ez + 0.14, "copper_trim", 1.6)

    # 1A. West Link Gallery (X: -13.20 .. -8.93, Y: -0.89 .. +7.19, recessed courtyard in front!)
    add_wing_base(-13.20, -8.93, -0.89, 7.19, ez=5.72)
    for wx in (-12.05, -10.15):
        _add_hs248_brick_window(b_wing, "S", -0.89, wx, 2.04, 4.62, 1.05, panes_x=2, panes_z=3)
        _add_hs248_brick_window(b_wing, "N", 7.19, wx, 2.04, 4.62, 1.05, panes_x=2, panes_z=3)
    b_wing.add_prism_yz([(-1.20, 5.72), (-1.20, 5.84), (3.15, 7.36), (3.15, 7.22)], -13.20, -8.50, "copper_roof", 2.0)
    b_wing.add_prism_yz([(3.15, 7.22), (3.15, 7.36), (7.50, 5.84), (7.50, 5.72)], -13.20, -8.50, "copper_roof", 2.0)
    b_wing.add_box(-13.20, -8.45, 3.03, 3.27, 7.28, 7.46, "copper_trim", 1.4)

    # 1B. Main Central Brick Mass (X: -8.93 .. +13.15, Y: -6.31 .. +7.79)
    add_wing_base(-8.93, 13.15, -6.31, 7.79, ez=eave_z)
    # 3 tall windows on recessed Mid South wall (X = -1.75, +0.25, +2.25) + basement vents + downpipes
    for wx in (-1.75, 0.25, 2.25):
        _add_hs248_brick_window(b_wing, "S", -6.31, wx, 2.04, 4.66, 1.05, panes_x=2, panes_z=3)
        b_wing.add_box(wx - 0.30, wx + 0.30, -6.42, -6.28, z_g + 0.14, z_g + 0.56, "shadow_void", 1.0)
    for dx_p in (-2.96, 3.46):
        b_wing.add_cylinder(dx_p, -6.42, z_g, eave_z, 0.06, 0.06, 8, "copper_trim")

    # 1C. South Projecting 4-Pinnacle Stepped Baroque Dutch-Gable Bay (X: -8.93 .. -3.08, Y: -8.41 .. -6.10)
    gx0, gx1, gy0 = -8.93, -3.08, -8.41
    gcx = 0.5 * (gx0 + gx1)  # -6.005
    add_wing_base(gx0, gx1, gy0, -6.10, ez=eave_z)
    # Flush white granite notched corner quoins on the plinth ONLY (matching hs248_ae_south.png!)
    for sx in (gx0, gx1):
        b_wing.add_box(sx - 0.09, sx + 0.09, gy0 - 0.09, gy0 + 0.52, z_g, z_wt0, "granite", 1.4)
        b_wing.add_box(sx - 0.38, sx + 0.38, gy0 - 0.09, gy0 + 0.10, z_g + 0.55, z_wt0, "granite", 1.4)
    # Central wide bipartite rectangular window + authentic stepped 7-voussoir radiating stone flat-arch crown (exact ae_gable_close.png!)
    add_window(b_wing, "S", gy0, gcx, 2.04, 4.78, 1.98, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_white")
    # Recessed segmental stone tympanum above window lintel (Z = 4.78 .. 5.25)
    b_wing.add_box(gcx - 1.04, gcx + 1.04, gy0 - 0.09, gy0 + 0.05, 4.76, 5.24, "granite", 1.4)
    # 7 stepped rectangular-topped radiating stone voussoirs (stair-stepped top outline + tall central keystone!)
    voussoirs = [
        (-1.02, -0.72, 4.78, 5.44),
        (-0.72, -0.44, 5.10, 5.80),
        (-0.44, -0.18, 5.18, 6.08),
        (-0.18,  0.18, 5.20, 6.46),  # tall central keystone rising to Z=6.46m under gable slit!
        ( 0.18,  0.44, 5.18, 6.08),
        ( 0.44,  0.72, 5.10, 5.80),
        ( 0.72,  1.02, 4.78, 5.44),
    ]
    for vx_a, vx_b, vz_a, vz_b in voussoirs:
        b_wing.add_box(gcx + vx_a, gcx + vx_b, gy0 - 0.17, gy0 + 0.04, vz_a, vz_b, "granite", 1.3)
    # Molded stone cap above tall central keystone + dark recessed vertical attic slit directly above it (Z = 6.62 .. 7.36m, exact ae_gable_close.png!)
    b_wing.add_box(gcx - 0.34, gcx + 0.34, gy0 - 0.22, gy0 + 0.04, 6.46, 6.62, "granite", 1.2)
    b_wing.add_box(gcx - 0.12, gcx + 0.12, gy0 - 0.14, gy0 + 0.04, 6.64, 7.38, "shadow_void", 1.0)
    b_wing.add_box(gcx - 0.11, gcx + 0.11, gy0 - 0.18, gy0 + 0.04, 6.64, 7.12, "granite", 1.2)
    # Narrow vertical flanking slit windows + TWIN paired vertical stone drop brackets on inner piers (exact ae_gable_close.png!)
    for sx_s in (-1, 1):
        ux_slit = gcx + sx_s * 2.20
        add_window(b_wing, "S", gy0, ux_slit, 2.04, 3.88, 0.42, arched=False, keystone=False, panes_x=1, panes_z=2, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_white")
        # Twin vertical stone console bars + horizontal stone cap on inner piers (Z = 3.42 .. 4.18m)
        px_in = gcx + sx_s * 1.44
        b_wing.add_box(px_in - 0.25, px_in + 0.25, gy0 - 0.20, gy0 + 0.04, 4.02, 4.20, "granite", 1.2)
        for db_p in (-0.14, 0.14):
            b_wing.add_box(px_in + db_p - 0.065, px_in + db_p + 0.065, gy0 - 0.18, gy0 + 0.04, 3.38, 4.04, "granite", 1.2)
    # 4-Pinnacle Stepped Red-Brick Baroque Dutch Gable (Z = 5.75 .. 9.64m, exact HS248 meter grid!)
    # Outer corner piers with twin stone under-brackets, molded granite cornice & DARK COPPER pyramidal/bell caps (exact ae_gable_close.png!)
    for sx_s in (-1, 1):
        px_out = gx0 + 0.48 if sx_s < 0 else gx1 - 0.48
        b_wing.add_box(px_out - 0.46, px_out + 0.46, gy0 - 0.12, gy0 + 0.56, eave_z - 0.10, 7.64, "red_brick", 1.3)
        b_wing.add_box(px_out - 0.60, px_out + 0.60, gy0 - 0.24, gy0 + 0.64, 5.68, 6.04, "granite", 1.5)
        # Twin stone drop brackets beneath outer pier cornice (Z = 5.05 .. 5.68m, exact ae_gable_close.png!)
        for db_o in (-0.20, 0.20):
            b_wing.add_box(px_out + db_o - 0.08, px_out + db_o + 0.08, gy0 - 0.20, gy0 + 0.04, 5.06, 5.70, "granite", 1.2)
        b_wing.add_box(px_out - 0.58, px_out + 0.58, gy0 - 0.22, gy0 + 0.62, 7.58, 7.80, "granite", 1.4)
        # Dark copper bell-shaped pinnacle cap atop outer piers (Z = 7.80 .. 8.32m!)
        b_wing.add_lathe(px_out, gy0 + 0.20, 7.80, [(0.36, 0.0), (0.31, 0.18), (0.18, 0.36), (0.04, 0.50)], 8, "copper_roof", True)
        # Inner tall stepped piers framing central triangular Dutch gable (with circular stone medallion band at Z=7.25..7.62 & flat stone cap at Z=8.58!)
        px_mid = gcx + sx_s * 1.40
        b_wing.add_box(px_mid - 0.34, px_mid + 0.34, gy0 - 0.16, gy0 + 0.56, eave_z - 0.10, 8.42, "red_brick", 1.3)
        b_wing.add_box(px_mid - 0.40, px_mid + 0.40, gy0 - 0.22, gy0 + 0.60, 7.22, 7.64, "granite", 1.4)
        b_wing.add_oriented_cylinder((px_mid, gy0 - 0.26, 7.43), (px_mid, gy0 - 0.18, 7.43), 0.13, 0.13, 12, "granite", True)
        b_wing.add_box(px_mid - 0.40, px_mid + 0.40, gy0 - 0.22, gy0 + 0.60, 8.38, 8.62, "granite", 1.4)
        # Stepped brick shoulder wall connecting outer & inner piers + 3 small dentils + stone scroll volute
        xa_s, xb_s = sorted((px_out, px_mid))
        b_wing.add_box(xa_s, xb_s, gy0 - 0.08, gy0 + 0.48, eave_z - 0.05, 7.26, "red_brick", 1.3)
        b_wing.add_box(xa_s - 0.04, xb_s + 0.04, gy0 - 0.185, gy0 + 0.52, 7.22, 7.44, "granite", 1.4)
        for fd in (0.25, 0.50, 0.75):
            xd = xa_s + (xb_s - xa_s) * fd
            b_wing.add_box(xd - 0.05, xd + 0.05, gy0 - 0.15, gy0 + 0.02, 6.96, 7.22, "granite", 1.0)
        # Small carved stone scroll resting on shoulder against inner pier
        x_sc = px_mid - sx_s * 0.48
        b_wing.add_box(x_sc - 0.20, x_sc + 0.20, gy0 - 0.14, gy0 + 0.28, 7.44, 7.76, "granite", 1.2)
        # Stepped brick side parapet along West & East flanks of projecting gable bay (hs248_ae_se.png!)
        fx_side = gx0 if sx_s < 0 else gx1
        b_wing.add_box(fx_side - 0.24, fx_side + 0.24, gy0 + 0.45, -7.20, eave_z - 0.05, 7.10, "red_brick", 1.3)
        b_wing.add_box(fx_side - 0.24, fx_side + 0.24, -7.20, -6.28, eave_z - 0.05, 6.50, "red_brick", 1.3)
    # Central red-brick stepped gable triangle + curved white stone coping + Classical Aedicule Pedestal Finial w/ Carved Niche & Dome Cap (peak Z = 9.64m, exact ae_gable_close.png!)
    b_wing.add_prism_xz([(gcx - 1.12, 6.20), (gcx + 1.12, 6.20), (gcx + 1.12, 7.82), (gcx, 9.02), (gcx - 1.12, 7.82)], gy0 - 0.10, gy0 + 0.48, "red_brick", 1.3)
    b_wing.add_oriented_cylinder((gcx - 1.14, gy0 + 0.16, 7.84), (gcx - 0.36, gy0 + 0.16, 8.76), 0.12, 0.12, 6, "granite", False)
    b_wing.add_oriented_cylinder((gcx + 1.14, gy0 + 0.16, 7.84), (gcx + 0.36, gy0 + 0.16, 8.76), 0.12, 0.12, 6, "granite", False)
    # Ornate stone crown pedestal (aedicule): molded corbel base (Z=7.84..8.16) + recessed arched niche block w/ tiny flanking pilasters (Z=8.16..8.96) + flaring cornice table (Z=8.96..9.22) + rounded stone dome cap (Z=9.22..9.64m)!
    b_wing.add_box(gcx - 0.44, gcx + 0.44, gy0 - 0.26, gy0 + 0.45, 7.94, 8.16, "granite", 1.3)
    b_wing.add_box(gcx - 0.34, gcx + 0.34, gy0 - 0.20, gy0 + 0.44, 7.78, 7.96, "granite", 1.3)
    b_wing.add_box(gcx - 0.38, gcx + 0.38, gy0 - 0.22, gy0 + 0.50, 8.16, 8.98, "granite", 1.3)
    for dx_pil in (-0.30, 0.30):
        b_wing.add_box(gcx + dx_pil - 0.08, gcx + dx_pil + 0.08, gy0 - 0.27, gy0 - 0.16, 8.16, 8.96, "granite", 1.0)
    # Shallow arched relief niche in center of crown pedestal
    b_wing.add_box(gcx - 0.15, gcx + 0.15, gy0 - 0.25, gy0 - 0.18, 8.26, 8.78, "granite_dark", 1.0)
    b_wing.add_arch_frame(gcx, gy0 - 0.23, 8.68, 0.12, 0.20, 0.08, axis="Y", mat_key="granite", segs=10)
    # Flaring overhanging stone cornice cap + smooth hemispherical stone dome crown (Z = 8.98 .. 9.64m!)
    b_wing.add_box(gcx - 0.52, gcx + 0.52, gy0 - 0.32, gy0 + 0.56, 8.98, 9.18, "granite", 1.3)
    b_wing.add_lathe(gcx, gy0 + 0.10, 9.18, [(0.36, 0.0), (0.34, 0.16), (0.25, 0.32), (0.10, 0.44)], 12, "granite", True)
    # Transverse standing-seam copper gable roof behind the 4-pinnacle Dutch gable
    b_wing.add_prism_xz([(gx0 - 0.245, eave_z + 0.02), (gx0 - 0.245, eave_z + 0.16), (gcx, 8.55), (gcx, 8.40)], gy0 + 0.38, 0.80, "copper_roof", 2.0)
    b_wing.add_prism_xz([(gcx, 8.40), (gcx, 8.55), (gx1 + 0.245, eave_z + 0.16), (gx1 + 0.245, eave_z + 0.02)], gy0 + 0.38, 0.80, "copper_roof", 2.0)

    # 1D. Recessed Flat-Roofed South Entry Vestibule (X: +3.55 .. +5.95, Y: -6.70 .. -2.50, right beside SE Turret!)
    vx0, vx1, vy0 = 3.55, 5.95, -6.70
    vcx = 0.5 * (vx0 + vx1)  # +4.75
    b_wing.add_box(vx0 - 0.10, vx1 + 0.10, vy0 - 0.10, -2.50, -3.80, z_g + 0.02, "granite_dark", 2.0)
    b_wing.add_box(vx0, vx1, vy0, -2.50, z_g, 6.26, "red_brick", 1.35)
    b_wing.add_box(vx0 - 0.12, vx1 + 0.12, vy0 - 0.12, -2.46, 5.72, 5.94, "granite", 1.6)
    b_wing.add_box(vx0 - 0.12, vx1 + 0.12, vy0 - 0.12, -2.46, 6.22, 6.40, "granite", 1.6)
    # Curved white stone parapet scroll rising toward SE turret (hs248_ae_south.png!)
    b_wing.add_prism_xz([(vx0, 6.38), (vx1, 6.38), (vx1, 6.82), (vx0 + 1.25, 6.56)], vy0 - 0.10, vy0 + 0.35, "granite", 1.4)
    # Double entrance doors + curved dark copper awning hood (hs248_ae_south.png!)
    add_window(b_wing, "S", vy0, vcx, z_g + 0.10, 3.68, 1.56, arched=False, keystone=False, panes_x=2, panes_z=3, is_door=True, surround_mk="granite", trim_mk="granite", sash_mk="clapboard_trim")
    b_wing.add_arch_frame(vcx, vy0 - 0.45, 3.45, 0.82, 1.15, 0.95, axis="Y", mat_key="copper_trim", segs=12)

    # 1E. East & Rear Projecting Brick Wing (X: +13.15 .. +17.45, Y: -0.81 .. +8.03, hs248_ae_east.png!)
    add_wing_base(13.15, 17.45, -0.81, 8.03, ez=5.42)
    _add_hs248_brick_window(b_wing, "E", 17.45, 4.35, 2.04, 4.48, 1.10, panes_x=2, panes_z=3)
    # East flank windows between SE turret & East rear wing (hs248_ae_east.png!)
    add_window(b_wing, "E", 13.15, -3.55, 2.04, 3.92, 0.62, arched=False, keystone=False, panes_x=1, panes_z=2, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_white")
    _add_hs248_brick_window(b_wing, "E", 13.15, -2.15, 2.04, 4.55, 1.02, panes_x=2, panes_z=3)
    # North rear facade windows (unseen in HS248 close-up; standard brick windows kept along N wall)
    for wx in (-7.2, -4.6, -2.0, 0.6, 3.2, 5.8, 8.4, 11.0, 14.8):
        _add_hs248_brick_window(b_wing, "N", 7.79 if wx < 13.15 else 8.03, wx, 2.04, 4.62, 1.08, panes_x=2, panes_z=3)

    # 1F. Main Standing-Seam Copper Hipped Roof + 3 South Triangular Dormers + 1 East Dormer + Ridge Finials + Chimney
    b_wing.add_hip_roof(-8.93, 13.15, -6.31, 7.79, eave_z + 0.12, ridge_z, "copper_roof", "copper_trim", overhang=0.45)
    b_wing.add_hip_roof(12.20, 17.45, -0.81, 8.03, 5.54, 7.25, "copper_roof", "copper_trim", overhang=0.40)
    # 2 characteristic curved ridge-end copper finials on main hip ridge (hs248_ae_south.png!)
    for rx_fin in (-4.45, 8.65):
        b_wing.add_cylinder(rx_fin, 0.74, ridge_z + 0.08, ridge_z + 0.56, 0.14, 0.05, 6, "copper_trim")
    # 3 triangular dormers on main South roof slope (hs248_ae_south.png & hs248_ae_top.png!)
    for dx_d in (-1.75, 0.25, 2.25):
        _add_tri_roof_dormer(b_wing, dx_d, -4.95, 6.72, w=1.45, h=0.86, depth=1.25, facing="S")
    # 1 triangular dormer on East roof slope (hs248_ae_east.png!)
    _add_tri_roof_dormer(b_wing, 11.75, -2.20, 6.72, w=1.35, h=0.80, depth=1.15, facing="E")
    # Small brick chimney stack behind South gable valley (hs248_ae_south.png!)
    b_wing.add_box(-3.65, -2.85, -3.40, -2.60, 7.20, 9.65, "red_brick", 1.2)
    b_wing.add_box(-3.76, -2.74, -3.50, -2.50, 9.52, 9.74, "granite", 1.4)
    b_wing.add_cylinder(-3.25, -3.00, 9.74, 10.18, 0.12, 0.09, 8, "copper_trim")

    obj_wings = b_wing.build_object(col_root, parent=root)

    # ------------------------------------------------------------------
    # 2. Signature SE Chamfered-Square Octagonal Turret (AnnexEast_02_OctagonalTurret)
    #    Calibrated to HS248 3D scan slices & 1913-1925 archival photos:
    #    Center (tx=9.75, ty=-8.26), shaft 6.44x6.44m (thx=thy=3.22m, t_ch=1.02m),
    #    cornice 7.44x7.44m (Z=9.96m), dome base 5.16m (Z=10.76..13.24m),
    #    square-chamfered cupola (neck 0.88m, eave 1.28m, Z=13.20..15.05m), spire to Z=16.75m!
    # ------------------------------------------------------------------
    b_tur = ArchMeshBuilder("AnnexEast_02_OctagonalTurret", mats)
    tx, ty = 9.75, -8.26
    thx, thy = 3.22, 3.22
    t_ch = 1.02  # 45-deg chamfer matching HS248 scan (cardinal faces 4.40m + 45-deg chamfers 1.44m)
    k_ch = 2.0 - math.sqrt(2.0)  # exact parallel-offset chamfer increment (~0.5858)

    def tur_ring(outset=0.0):
        c = max(0.05, t_ch + outset * k_ch)
        return _chamfer_rect_pts(tx - thx - outset, tx + thx + outset, ty - thy - outset, ty + thy + outset, c, c, c, c)

    def sq_chamfer_ring(hw, ch_ratio=0.32):
        c = max(0.03, hw * ch_ratio)
        return _chamfer_rect_pts(tx - hw, tx + hw, ty - hw, ty + hw, c, c, c, c)

    def add_loft_rings(rings_specs, mat_key, smooth=True, close_top=False, uv_v_step=0.4):
        mi = b_tur._get_mat_index(mat_key)
        r_verts = []
        r_coords = []
        for rz, hw, ch in rings_specs:
            pts2 = _chamfer_rect_pts(tx - hw, tx + hw, ty - hw, ty + hw, ch, ch, ch, ch)
            r_coords.append([(x, y, rz) for (x, y) in pts2])
            r_verts.append([b_tur.bm.verts.new((x, y, rz)) for (x, y) in pts2])
        for ri in range(len(r_verts) - 1):
            rv0, rv1 = r_verts[ri], r_verts[ri + 1]
            for s in range(8):
                sn = (s + 1) % 8
                f = b_tur.bm.faces.new((rv0[s], rv0[sn], rv1[sn], rv1[s]))
                f.material_index = mi
                f.smooth = smooth
                for lp, uv in zip(f.loops, [(0, ri * uv_v_step), (1, ri * uv_v_step), (1, (ri + 1) * uv_v_step), (0, (ri + 1) * uv_v_step)]):
                    lp[b_tur.uv_layer].uv = uv
        if close_top and r_verts:
            try:
                ft = b_tur.bm.faces.new(r_verts[-1])
                ft.material_index = mi
                b_tur._apply_box_uv([ft], 1.6)
            except ValueError:
                pass
        return r_coords

    # 2A. Foundation + Flush Clinker Plinth + Flush Notched Granite Corner Quoins + Granite Water-Table (Z = -3.84..2.04m)
    #     Tiny Z offsets (+/-0.02..0.04m) prevent coplanar face overlap with unchanged obj_wings (1B) where footprints meet.
    _add_poly_prism(b_tur, tur_ring(0.16), -3.84, z_g + 0.05, "granite_dark", 2.0)
    _add_poly_prism(b_tur, tur_ring(0.11), z_g - 0.01, z_wt0 + 0.05, "plinth_brick", 1.25)
    # Flush notched white granite corner strips at the 4 chamfered corners
    pl_pts = tur_ring(0.125)
    for ci in (1, 3, 5, 7):  # 4 diagonal chamfer edges
        pa, pb = pl_pts[ci], pl_pts[(ci + 1) % 8]
        mx, my = 0.5 * (pa[0] + pb[0]), 0.5 * (pa[1] + pb[1])
        ang = math.atan2(pb[1] - pa[1], pb[0] - pa[0]) - math.pi * 0.5
        seg_l = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        b_tur.add_oriented_box(mx, my, z_g + 0.58, 0.06, seg_l + 0.08, z_wt0 - z_g, ang, "granite", 1.4)
        for du in (-seg_l * 0.52, seg_l * 0.52):
            tx_u, ty_u = -math.sin(ang), math.cos(ang)
            b_tur.add_oriented_box(mx + tx_u * du, my + ty_u * du, z_g + 0.25, 0.07, 0.38, 0.40, ang, "granite", 1.4)
            b_tur.add_oriented_box(mx + tx_u * du, my + ty_u * du, z_g + 0.92, 0.07, 0.38, 0.40, ang, "granite", 1.4)
    # Continuous granite water-table ledge & recessed basement vents on South & East (HS248 W=6.75m)
    _add_poly_prism(b_tur, tur_ring(0.16), z_wt0 + 0.025, z_wt1 + 0.025, "granite", 1.8)
    b_tur.add_box(tx - 0.40, tx + 0.40, ty - thy - 0.16, ty - thy + 0.02, z_g + 0.16, z_g + 0.62, "shadow_void", 1.0)
    b_tur.add_box(tx + thx - 0.02, tx + thx + 0.16, ty - 0.40, ty + 0.40, z_g + 0.16, z_g + 0.62, "shadow_void", 1.0)

    # 2B. Main Flush Red-Brick Shaft (6.44x6.44m, Z = 2.02..8.32m) + Pedimented South & East Windows
    _add_poly_prism(b_tur, tur_ring(0.0), z_wt1 + 0.005, 8.32, "red_brick", 1.35)
    for face, f_ang, fx, fy in (
        ("S", -math.pi * 0.5, tx, ty - thy),
        ("E", 0.0, tx + thx, ty),
    ):
        nx, ny = math.cos(f_ang), math.sin(f_ang)
        tx_u, ty_u = -ny, nx
        # Bipartite tall window w/ upper transom bar (W=2.02m, Z=2.05..4.92m)
        b_tur.add_oriented_box(fx + nx * 0.02, fy + ny * 0.02, 3.485, 0.10, 2.02, 2.87, f_ang, "glass", 1.0)
        for du in (-0.96, 0.96):
            b_tur.add_oriented_box(fx + tx_u * du + nx * 0.06, fy + ty_u * du + ny * 0.06, 3.485, 0.07, 0.07, 2.85, f_ang, "sash_white")
        b_tur.add_oriented_box(fx + nx * 0.06, fy + ny * 0.06, 3.12, 0.07, 0.075, 2.12, f_ang, "sash_white")
        for dz in (2.09, 4.18, 4.88):
            b_tur.add_oriented_box(fx + nx * 0.06, fy + ny * 0.06, dz, 0.07, 1.98, 0.075, f_ang, "sash_white")
        # Slender flanking granite pilasters w/ wider plinth base blocks & carved top console brackets (Z = 2.04 .. 5.06m)
        for du in (-1.15, 1.15):
            b_tur.add_oriented_box(fx + tx_u * du + nx * 0.09, fy + ty_u * du + ny * 0.09, 2.27, 0.24, 0.34, 0.45, f_ang, "granite", 1.4)
            b_tur.add_oriented_box(fx + tx_u * du + nx * 0.08, fy + ty_u * du + ny * 0.08, 3.62, 0.22, 0.26, 2.38, f_ang, "granite", 1.4)
            b_tur.add_oriented_box(fx + tx_u * du + nx * 0.14, fy + ty_u * du + ny * 0.14, 4.76, 0.30, 0.30, 0.26, f_ang, "granite", 1.4)
            b_tur.add_oriented_box(fx + tx_u * du + nx * 0.19, fy + ty_u * du + ny * 0.19, 5.00, 0.38, 0.34, 0.24, f_ang, "granite", 1.4)
        # Molded granite architrave + dentil frieze + overhanging horizontal pediment cornice bed (Z = 4.94 .. 5.66m)
        b_tur.add_oriented_box(fx + nx * 0.13, fy + ny * 0.13, 5.10, 0.30, 2.68, 0.32, f_ang, "granite", 1.5)
        b_tur.add_oriented_box(fx + nx * 0.15, fy + ny * 0.15, 5.38, 0.34, 2.78, 0.24, f_ang, "granite", 1.5)
        for di in range(9):
            du_d = -1.10 + 2.20 * (di / 8.0)
            b_tur.add_oriented_box(fx + tx_u * du_d + nx * 0.20, fy + ty_u * du_d + ny * 0.20, 5.48, 0.42, 0.11, 0.10, f_ang, "granite", 1.0)
        b_tur.add_oriented_box(fx + nx * 0.25, fy + ny * 0.25, 5.60, 0.52, 3.18, 0.14, f_ang, "granite", 1.5)
        # Classical triangular pediment w/ recessed tympanum, central relief boss, projecting raking sima & corner acroteria (Z = 5.65 .. 6.24m)
        if face == "S":
            b_tur.add_prism_xz([(fx - 1.34, 5.65), (fx + 1.34, 5.65), (fx, 6.16)], fy - 0.28, fy + 0.04, "granite", 1.5)
            b_tur.add_prism_xz([(fx - 1.56, 5.63), (fx - 1.36, 5.63), (fx, 6.15), (fx, 6.25)], fy - 0.44, fy + 0.04, "granite", 1.4)
            b_tur.add_prism_xz([(fx, 6.25), (fx, 6.15), (fx + 1.36, 5.63), (fx + 1.56, 5.63)], fy - 0.44, fy + 0.04, "granite", 1.4)
            b_tur.add_oriented_cylinder((fx, fy - 0.33, 5.83), (fx, fy - 0.26, 5.83), 0.14, 0.16, 12, "granite", True)
            for du in (-1.12, 1.12):
                b_tur.add_box(fx + du - 0.15, fx + du + 0.15, fy - 0.35, fy - 0.02, 5.67, 5.90, "granite", 1.2)
        else:
            b_tur.add_prism_yz([(fy - 1.34, 5.65), (fy + 1.34, 5.65), (fy, 6.16)], fx - 0.04, fx + 0.28, "granite", 1.5)
            b_tur.add_prism_yz([(fy - 1.56, 5.63), (fy - 1.36, 5.63), (fy, 6.15), (fy, 6.25)], fx - 0.04, fx + 0.44, "granite", 1.4)
            b_tur.add_prism_yz([(fy, 6.25), (fy, 6.15), (fy + 1.36, 5.63), (fy + 1.56, 5.63)], fx - 0.04, fx + 0.44, "granite", 1.4)
            b_tur.add_oriented_cylinder((fx + 0.26, fy, 5.83), (fx + 0.33, fy, 5.83), 0.16, 0.14, 12, "granite", True)
            for du in (-1.12, 1.12):
                b_tur.add_box(fx + 0.02, fx + 0.35, fy + du - 0.15, fy + du + 0.15, 5.67, 5.90, "granite", 1.2)
    # Dark copper rainwater downspout along SE chamfer edge
    b_tur.add_cylinder(tx + thx - 0.04, ty - thy + t_ch + 0.04, z_g, 9.56, 0.06, 0.06, 8, "copper_trim")

    # 2C. Recessed 3-Window Brick Clerestory + Paired Sculpted Curved Stone Brackets (Z = 8.28 .. 9.56m)
    _add_poly_prism(b_tur, tur_ring(0.14), 8.28, 8.50, "granite", 1.6)
    _add_poly_prism(b_tur, tur_ring(-0.05), 8.48, 9.56, "red_brick", 1.3)
    cl_pts = tur_ring(0.0)
    for ei in range(8):
        pa, pb = cl_pts[ei], cl_pts[(ei + 1) % 8]
        dx_e, dy_e = pb[0] - pa[0], pb[1] - pa[1]
        elen = math.hypot(dx_e, dy_e)
        tx_u, ty_u = dx_e / elen, dy_e / elen
        nx, ny = ty_u, -tx_u
        ang = math.atan2(ny, nx)
        mx, my = 0.5 * (pa[0] + pb[0]), 0.5 * (pa[1] + pb[1])
        if elen > 2.8:
            # Broad cardinal face (4.40m): 3 recessed attic windows in center + pairs of curved S-brackets on both flanks
            for du_w in (-0.58, 0.0, 0.58):
                wx, wy = mx + tx_u * du_w - nx * 0.03, my + ty_u * du_w - ny * 0.03
                b_tur.add_oriented_box(wx, wy, 9.00, 0.10, 0.38, 0.84, ang, "sash_white", 1.0)
                b_tur.add_oriented_box(wx - nx * 0.015, wy - ny * 0.015, 9.00, 0.11, 0.30, 0.76, ang, "glass", 1.0)
                b_tur.add_oriented_box(wx + nx * 0.04, wy + ny * 0.04, 9.45, 0.14, 0.44, 0.12, ang, "red_brick", 1.0)
            for du_b in (-1.66, -1.14, 1.14, 1.66):
                bx, by = mx + tx_u * du_b - nx * 0.04, my + ty_u * du_b - ny * 0.04
                _add_curved_console_bracket(b_tur, bx, by, 8.48, 9.54, ang, w=0.25, depth_bot=0.18, depth_top=0.36, mat_key="granite")
                b_tur.add_oriented_box(bx + nx * 0.13, by + ny * 0.13, 8.17, 0.22, 0.23, 0.22, ang, "granite", 1.2)
        else:
            # Narrow 45-deg chamfer face (1.44m): 2 curved stone S-brackets flanking narrow center recess
            b_tur.add_oriented_box(mx - nx * 0.03, my - ny * 0.03, 9.00, 0.10, 0.30, 0.80, ang, "shadow_void", 1.0)
            for du_b in (-0.38, 0.38):
                bx, by = mx + tx_u * du_b - nx * 0.04, my + ty_u * du_b - ny * 0.04
                _add_curved_console_bracket(b_tur, bx, by, 8.48, 9.54, ang, w=0.24, depth_bot=0.18, depth_top=0.35, mat_key="granite")
                b_tur.add_oriented_box(bx + nx * 0.13, by + ny * 0.13, 8.17, 0.22, 0.22, 0.22, ang, "granite", 1.2)

    # 2D. Overhanging Multi-Tier Dark Copper Cornice (7.44x7.44m, Z = 9.52..9.96m) + Sloped Stepped Drum Collar (Z = 9.94..10.76m)
    _add_poly_prism(b_tur, tur_ring(0.18), 9.52, 9.66, "copper_trim", 1.6)
    _add_poly_prism(b_tur, tur_ring(0.34), 9.64, 9.80, "copper_trim", 1.6)
    _add_poly_prism(b_tur, tur_ring(0.50), 9.78, 9.96, "copper_trim", 1.6)
    # Sloped 2-step copper attic drum collar tapering strongly inward to dome base (HS248: 6.48m -> 5.56m -> 5.16m)
    collar_rings = [
        (9.94,  3.24, 1.03),
        (10.22, 3.24, 1.03),
        (10.25, 3.14, 1.00),
        (10.46, 2.86, 0.91),
        (10.50, 2.78, 0.89),
        (10.66, 2.62, 0.84),
        (10.76, 2.58, 0.83),
    ]
    add_loft_rings(collar_rings, "copper_roof", smooth=False, close_top=False, uv_v_step=0.25)
    # Crisp horizontal copper bead moldings at drum mid-step & dome base
    _add_poly_prism(b_tur, _chamfer_rect_pts(tx - 2.90, tx + 2.90, ty - 2.90, ty + 2.90, 0.92, 0.92, 0.92, 0.92), 10.43, 10.50, "copper_trim", 1.6)
    _add_poly_prism(b_tur, _chamfer_rect_pts(tx - 2.63, tx + 2.63, ty - 2.63, ty + 2.63, 0.84, 0.84, 0.84, 0.84), 10.71, 10.78, "copper_trim", 1.6)

    # Loft smooth curved chamfered-square octagonal copper dome (HS248 pure shell: Z = 10.76 .. 13.24m, base 5.16m)
    dome_rings = [
        (10.76, 2.58, 0.83),
        (11.08, 2.42, 0.78),
        (11.42, 2.30, 0.74),
        (11.78, 2.16, 0.69),
        (12.14, 1.97, 0.63),
        (12.46, 1.71, 0.55),
        (12.74, 1.36, 0.44),
        (12.96, 0.96, 0.31),
        (13.14, 0.62, 0.20),
        (13.24, 0.48, 0.14),
    ]
    r_coords = add_loft_rings(dome_rings, "copper_roof", smooth=True, close_top=True, uv_v_step=0.35)
    # 8 standing-seam hip ribs + 2 subtle intermediate ribs per broad cardinal face (hs248_ae_top.png)
    for s in range(8):
        for ri in range(len(r_coords) - 1):
            b_tur.add_oriented_cylinder(r_coords[ri][s], r_coords[ri + 1][s], 0.050, 0.044, 5, "copper_trim", smooth=False)
    for s in (0, 2, 4, 6):
        sn = (s + 1) % 8
        for frac in (0.33, 0.67):
            for ri in range(len(r_coords) - 1):
                a0, b0 = r_coords[ri][s], r_coords[ri][sn]
                a1, b1 = r_coords[ri + 1][s], r_coords[ri + 1][sn]
                p0 = (a0[0] + (b0[0] - a0[0]) * frac, a0[1] + (b0[1] - a0[1]) * frac, a0[2] + 0.015)
                p1 = (a1[0] + (b1[0] - a1[0]) * frac, a1[1] + (b1[1] - a1[1]) * frac, a1[2] + 0.015)
                b_tur.add_oriented_cylinder(p0, p1, 0.024, 0.022, 5, "copper_trim", smooth=False)

    # 2E. 4 Circular Bull's-Eye Oculus Medallions on Cardinal Dome Slopes (centered at Z = 11.96m, rad_d = 2.08m)
    for ang in (-math.pi * 0.5, 0.0, math.pi * 0.5, math.pi):
        nx, ny = math.cos(ang), math.sin(ang)
        tx_u, ty_u = -ny, nx
        rad_d = 2.08
        ox, oy, oz = tx + nx * rad_d, ty + ny * rad_d, 11.96
        b_tur.add_oriented_cylinder((ox - nx * 0.22, oy - ny * 0.22, oz), (ox + nx * 0.14, oy + ny * 0.14, oz), 0.42, 0.39, 16, "copper_trim", smooth=True)
        b_tur.add_oriented_cylinder((ox + nx * 0.06, oy + ny * 0.06, oz), (ox + nx * 0.18, oy + ny * 0.18, oz), 0.31, 0.31, 16, "granite", smooth=True)
        b_tur.add_oriented_cylinder((ox + nx * 0.14, oy + ny * 0.14, oz), (ox + nx * 0.21, oy + ny * 0.21, oz), 0.24, 0.24, 14, "glass", smooth=True)
        b_tur.add_oriented_box(ox + nx * 0.20, oy + ny * 0.20, oz, 0.045, 0.46, 0.04, ang, "sash_white")
        b_tur.add_oriented_box(ox + nx * 0.20, oy + ny * 0.20, oz, 0.045, 0.04, 0.46, ang, "sash_white")
        # Small top teardrop finial & side cheek scrolls (visible in 1913/1915/1916 photos & HS248)
        b_tur.add_cylinder(ox + nx * 0.08, oy + ny * 0.08, oz + 0.38, oz + 0.60, 0.055, 0.018, 8, "copper_trim")
        b_tur.add_sphere(ox + nx * 0.08, oy + ny * 0.08, oz + 0.48, 0.070, "copper_trim")
        for du in (-0.43, 0.43):
            b_tur.add_sphere(ox + tx_u * du + nx * 0.04, oy + ty_u * du + ny * 0.04, oz, 0.065, "copper_trim")

    # 2F. Top Square-Chamfered Louvered Copper Lantern Cupola (Z = 13.20..15.05m, HS248 0.88m neck / 1.28m eave)
    #     & 1913-1928 Archival Lightning-Rod Spire (Z = 15.02..16.75m, ASL 67.99m)
    _add_poly_prism(b_tur, sq_chamfer_ring(0.49, 0.22), 13.20, 13.40, "copper_trim", 1.4)
    _add_poly_prism(b_tur, sq_chamfer_ring(0.40, 0.22), 13.38, 14.20, "shadow_void", 1.2)
    # 4 corner pilasters framing dark louvered cardinal faces (outer width 0.88m matching HS248 0.87m)
    for sx_c in (-1.0, 1.0):
        for sy_c in (-1.0, 1.0):
            b_tur.add_box(tx + sx_c * 0.36 - 0.08, tx + sx_c * 0.36 + 0.08, ty + sy_c * 0.36 - 0.08, ty + sy_c * 0.36 + 0.08, 13.38, 14.20, "copper_trim", 1.2)
    # 2-tier overhanging molded cupola cornice (outer width 1.28m matching HS248 1.29x1.27m)
    _add_poly_prism(b_tur, sq_chamfer_ring(0.54, 0.22), 14.18, 14.31, "copper_trim", 1.4)
    _add_poly_prism(b_tur, sq_chamfer_ring(0.64, 0.22), 14.29, 14.44, "copper_trim", 1.4)
    # Low pyramidal square-chamfered copper cap & acorn finial pedestal (Z = 14.43..15.05m)
    cup_cap_rings = [
        (14.43, 0.60, 0.13),
        (14.60, 0.37, 0.08),
        (14.78, 0.12, 0.03),
    ]
    add_loft_rings(cup_cap_rings, "copper_roof", smooth=False, close_top=True, uv_v_step=0.4)
    b_tur.add_lathe(tx, ty, 14.77, [(0.14, 0.0), (0.12, 0.09), (0.075, 0.18), (0.042, 0.28)], 8, "copper_trim", True)
    # Slender 1913-1928 lightning-rod spire w/ mid-height ornamental crossbar & tip sphere (Z = 15.02..16.75m)
    b_tur.add_cylinder(tx, ty, 15.02, 16.75, 0.032, 0.014, 8, "copper_trim")
    b_tur.add_sphere(tx, ty, 15.72, 0.055, "copper_trim")
    b_tur.add_oriented_cylinder((tx - 0.18, ty, 15.72), (tx + 0.18, ty, 15.72), 0.016, 0.016, 6, "copper_trim")
    b_tur.add_oriented_cylinder((tx, ty - 0.18, 15.72), (tx, ty + 0.18, 15.72), 0.016, 0.016, 6, "copper_trim")
    b_tur.add_sphere(tx, ty, 16.72, 0.042, "copper_trim")

    obj_turret = b_tur.build_object(col_root, parent=root)
    obj_turret.location = (0.0, 0.0, 0.0)

    setup_studio(col_studio, cam_loc=(28.5, -33.0, 11.4), cam_target=(2.0, -3.5, 6.2), lens=34.0)
    return save_export_render("annex_east", root, [obj_wings, obj_turret], render_name="annex_east_hero")


def build_annex_west():
    """
    1911 West Annex (서쪽 날개채, 1911~1980 철거) — Round 2 calibrated to 4-view triangulation:
      World center = [-40.30, -3.25] (X: -53.3 .. -27.3m, Z: -10.5 .. +4.0m), base Y = 51.20 m ASL.
      Local Blender space (+X East, +Y North = -Z Three.js, +Z Up):
        - Deep foundation skirt down to Z_local = -10.00m (41.20m ASL, zero floating on west DEM slope).
        - West Main 2-Story Domed Pavilion: X [-12.50 .. -0.50] (W=12.0m), Y [-5.55 .. +6.05] (D=11.6m)
          (center X_local = -6.50 -> world X = -46.80; Y_local = +0.25 -> world Z = -3.50)
          with 45 deg chamfered corners (2.00m), rusticated granite pilasters, upper frieze band,
          eave Z_local = 7.30m (58.50m ASL), tall curved 8-sided French-mansard copper dome
          (Z = 7.32 -> 11.40m = 62.60m ASL), classical arched dormers, crown cresting railing, and
          top louvered lantern cupola (cap top Z_local = 13.10m -> 64.30m ASL; finial tip Z_local =
          13.85m -> 65.05m ASL).
        - East 1-Story Connecting Wing (X -0.50 .. +12.50, Y -3.40 .. +6.05) with South Projecting
          Domed Baroque Entrance Bay (X +0.80 .. +6.40, Y -5.80 .. -2.50, low dome + mini cupola)
          and North Link Corridor Bridge (X +12.00 .. +18.60, Y +2.00 .. +5.80) meeting Daehan Uiwon
          west facade cleanly at world X = -21.70m.
      Primary references: photo_1915_gov_hosp.jpg, photo_1921_gov_hosp.jpg,
      photo_1930s_hosp_postcard.jpg, photo_1936_keijo_univ_hosp.jpg, map_1916_site.jpg.
    """
    import bmesh

    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Annex_West_1911")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new("AnnexWest_Root", None)
    root.empty_display_type = "ARROWS"
    col_root.objects.link(root)

    def chamfer_rect_pts(x0, x1, y0, y1, c_sw, c_se, c_ne, c_nw):
        """Return CCW 2D polygon vertices of a rectangle with per-corner 45 deg chamfers."""
        pts = []
        if c_sw > 1e-4:
            pts.append((x0 + c_sw, y0))
        else:
            pts.append((x0, y0))
        if c_se > 1e-4:
            pts.append((x1 - c_se, y0))
            pts.append((x1, y0 + c_se))
        else:
            pts.append((x1, y0))
        if c_ne > 1e-4:
            pts.append((x1, y1 - c_ne))
            pts.append((x1 - c_ne, y1))
        else:
            pts.append((x1, y1))
        if c_nw > 1e-4:
            pts.append((x0 + c_nw, y1))
            pts.append((x0, y1 - c_nw))
        else:
            pts.append((x0, y1))
        if c_sw > 1e-4:
            pts.append((x0, y0 + c_sw))
        return pts

    def add_poly_prism(builder, pts_xy, z0, z1, mat_key, tile_m=1.5):
        """Extrude a CCW 2D polygon from z0 to z1 with box-projected world-meter UVs."""
        mi = builder._get_mat_index(mat_key)
        bot = [builder.bm.verts.new((x, y, z0)) for (x, y) in pts_xy]
        top = [builder.bm.verts.new((x, y, z1)) for (x, y) in pts_xy]
        n = len(pts_xy)
        faces = []
        for loop_v in (list(reversed(bot)), top):
            try:
                f = builder.bm.faces.new(loop_v)
                f.material_index = mi
                faces.append(f)
            except ValueError:
                pass
        for i in range(n):
            j = (i + 1) % n
            try:
                fs = builder.bm.faces.new((bot[i], bot[j], top[j], top[i]))
                fs.material_index = mi
                faces.append(fs)
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(builder.bm, faces=faces)
        builder._apply_box_uv(faces, tile_m=tile_m)

    def add_canted_window(builder, p0_xy, p1_xy, z0, z1, width, arched=True, panes_x=2, panes_z=3):
        """Place a 3D recessed framed window centered on an arbitrary CCW wall segment p0->p1."""
        dx = p1_xy[0] - p0_xy[0]
        dy = p1_xy[1] - p0_xy[1]
        seg_len = math.hypot(dx, dy)
        if seg_len < 1e-4:
            return
        tx, ty = dx / seg_len, dy / seg_len
        nx, ny = ty, -tx
        ang = math.atan2(ny, nx)
        mx = 0.5 * (p0_xy[0] + p1_xy[0])
        my = 0.5 * (p0_xy[1] + p1_xy[1])
        cz = 0.5 * (z0 + z1)
        h = z1 - z0
        hw = width * 0.5

        builder.add_oriented_box(mx + nx * 0.02, my + ny * 0.02, cz, 0.06, width - 0.08, h - 0.08, ang, "glass", 1.0)
        for du in (-hw - 0.06, hw + 0.06):
            builder.add_oriented_box(mx + tx * du + nx * 0.06, my + ty * du + ny * 0.06, cz, 0.14, 0.14, h + 0.06, ang, "red_brick", 1.3)
        for du in (-hw + 0.05, hw - 0.05):
            builder.add_oriented_box(mx + tx * du + nx * 0.05, my + ty * du + ny * 0.05, cz, 0.07, 0.07, h - 0.04, ang, "sash_white")
        for iz in range(panes_z + 1):
            zm = z0 + 0.04 + (h - 0.08) * (iz / panes_z)
            th = 0.065 if iz in (0, panes_z) else (0.05 if iz == panes_z // 2 else 0.028)
            builder.add_oriented_box(mx + nx * 0.05, my + ny * 0.05, zm, 0.07, width - 0.06, th, ang, "sash_white")
        for ix in range(1, panes_x):
            um = -hw + width * (ix / panes_x)
            builder.add_oriented_box(mx + tx * um + nx * 0.05, my + ty * um + ny * 0.05, cz, 0.06, 0.03, h - 0.08, ang, "sash_white")
        builder.add_oriented_box(mx + nx * 0.10, my + ny * 0.10, z0 - 0.06, 0.24, width + 0.26, 0.16, ang, "granite", 1.6)
        builder.add_oriented_box(mx + nx * 0.09, my + ny * 0.09, z1 + 0.10, 0.22, width + 0.28, 0.24, ang, "granite", 1.6)
        if arched:
            builder.add_oriented_box(mx + nx * 0.13, my + ny * 0.13, z1 + 0.14, 0.26, 0.24, 0.34, ang, "granite", 1.6)

    def add_mansard_dormer(builder, cx, cy, z_base, ang, w=2.15, h=1.35, depth=1.10):
        """Sculpted curved-pediment Baroque mansard dormer recessed cleanly into dome slope (annex_west_1936.png)."""
        nx, ny = math.cos(ang), math.sin(ang)
        tx, ty = -ny, nx
        bx = cx - nx * (depth * 0.48)
        by = cy - ny * (depth * 0.48)
        builder.add_oriented_box(bx, by, z_base + h * 0.42, depth, w * 0.86, h * 0.78, ang, "copper_roof", 1.5)
        fx, fy = cx + nx * 0.08, cy + ny * 0.08
        # Continuous curved stone sill & slender scroll cheek pilasters
        builder.add_oriented_box(fx, fy, z_base + 0.06, 0.22, w + 0.24, 0.14, ang, "granite", 1.6)
        for du in (-w * 0.40, w * 0.40):
            builder.add_oriented_box(fx + tx * du, fy + ty * du, z_base + h * 0.44, 0.18, 0.18, h * 0.74, ang, "granite", 1.5)
            # Soft Baroque cheek scroll volutes flanking dormer
            s_dir = -1.0 if du < 0 else 1.0
            builder.add_oriented_box(fx + tx * (du + s_dir * 0.18) - nx * 0.04, fy + ty * (du + s_dir * 0.18) - ny * 0.04, z_base + h * 0.26, 0.16, 0.22, h * 0.36, ang, "granite", 1.4)
        # Oval/arched dark glazed dormer window + fine white muntins
        builder.add_oriented_box(fx + nx * 0.02, fy + ny * 0.02, z_base + h * 0.44, 0.08, w * 0.62, h * 0.58, ang, "glass", 1.0)
        builder.add_oriented_box(fx + nx * 0.05, fy + ny * 0.05, z_base + h * 0.44, 0.05, 0.04, h * 0.56, ang, "sash_white")
        builder.add_oriented_box(fx + nx * 0.05, fy + ny * 0.05, z_base + h * 0.48, 0.05, w * 0.60, 0.04, ang, "sash_white")
        # Graceful shallow curved segmental stone hood arch (12 smooth segments!) + small top keystone bead
        segs = 12
        r_arch = w * 0.54
        z_spring = z_base + h * 0.62
        for i in range(segs):
            a0 = math.radians(18.0 + (144.0 * i) / segs)
            a1 = math.radians(18.0 + (144.0 * (i + 1)) / segs)
            u0, dz0 = math.cos(a0) * r_arch, math.sin(a0) * (r_arch * 0.44)
            u1, dz1 = math.cos(a1) * r_arch, math.sin(a1) * (r_arch * 0.44)
            p_f0 = (fx + nx * 0.12 + tx * u0, fy + ny * 0.12 + ty * u0, z_spring + dz0)
            p_f1 = (fx + nx * 0.12 + tx * u1, fy + ny * 0.12 + ty * u1, z_spring + dz1)
            p_b0 = (bx - nx * 0.24 + tx * u0, by - ny * 0.24 + ty * u0, z_spring + dz0)
            p_b1 = (bx - nx * 0.24 + tx * u1, by - ny * 0.24 + ty * u1, z_spring + dz1)
            builder.add_oriented_cylinder(p_f0, p_f1, 0.095, 0.095, 8, "granite", smooth=True)
            builder.add_quad_uv(p_f0, p_f1, p_b1, p_b0, "copper_roof")
            builder.add_quad_uv(p_b0, p_b1, p_f1, p_f0, "copper_roof")
        builder.add_sphere(fx + nx * 0.10, fy + ny * 0.10, z_spring + r_arch * 0.50, 0.10, "granite")

    # ==================================================================
    # 1. WEST MAIN 2-STORY DOMED PAVILION (X: -12.50 .. -0.50, Y: -5.55 .. +6.05)
    #    Center: X_local = -6.50 (world X = -46.80), Y_local = +0.25 (world Z = -3.50)
    # ==================================================================
    b_pav = ArchMeshBuilder("AnnexWest_01_MainPavilion", mats)
    px0, px1 = -12.50, -0.50
    py0, py1 = -5.55, 6.05
    cx_p = 0.5 * (px0 + px1)   # -6.50
    cy_p = 0.5 * (py0 + py1)   # +0.25
    hx_p = 0.5 * (px1 - px0)   # 6.00 (12.0m wide matching 1921 frontal width!)
    hy_p = 0.5 * (py1 - py0)   # 5.80 (11.6m deep)
    chamf = 2.00               # 45 deg chamfer matching 1916 plan & octagonal dome sweep
    eave_p = 7.30              # 58.50 m ASL

    def pav_ring(outset=0.0, ch_add=0.0):
        c = chamf + ch_add
        return chamfer_rect_pts(px0 - outset, px1 + outset, py0 - outset, py1 + outset, c, c, c, c)

    # Deep DEM slope foundation skirt (-10.00 .. 0.00m) + clinker plinth + white granite water-table
    add_poly_prism(b_pav, pav_ring(0.22, 0.06), -10.00, 0.00, "granite_dark", 2.0)
    add_poly_prism(b_pav, pav_ring(0.12, 0.04), -0.05, 0.82, "plinth_brick", 1.25)
    add_poly_prism(b_pav, pav_ring(0.20, 0.06), 0.78, 1.00, "granite", 1.8)

    # Main 2-story red brick octagonal/chamfered body (0.98 .. 6.98m)
    wall_pts = pav_ring(0.0, 0.0)
    add_poly_prism(b_pav, wall_pts, 0.98, 6.98, "red_brick", 1.35)

    # Continuous refined horizontal granite stringcourses (1F sill, mid floor belt, 2F sill, lower frieze & eave cornice — 1921 photo!)
    add_poly_prism(b_pav, pav_ring(0.08, 0.02), 1.24, 1.38, "granite", 1.8)
    add_poly_prism(b_pav, pav_ring(0.14, 0.04), 3.68, 4.02, "granite", 1.8)
    add_poly_prism(b_pav, pav_ring(0.09, 0.03), 4.24, 4.38, "granite", 1.8)
    add_poly_prism(b_pav, pav_ring(0.14, 0.04), 6.26, 6.44, "granite", 1.8)

    # Strong projecting white granite cornice (6.96 .. 7.26m) & dark copper eave/gutter rim (7.26 .. 7.42m)
    add_poly_prism(b_pav, pav_ring(0.32, 0.09), 6.96, 7.26, "granite", 1.8)
    add_poly_prism(b_pav, pav_ring(0.42, 0.11), 7.26, 7.42, "copper_trim", 1.6)

    # Slender vertical red-brick corner & bay pilasters with crisp upper frieze twin stone brackets (NO chunky checkerboard corner blocks!)
    n_w = len(wall_pts)
    for i in range(n_w):
        vx, vy = wall_pts[i]
        dx_c, dy_c = vx - cx_p, vy - cy_p
        ang_c = math.atan2(dy_c, dx_c)
        b_pav.add_oriented_box(vx, vy, 3.98, 0.34, 0.34, 6.00, ang_c, "red_brick", 1.3)
        # Subtle white granite necking & upper frieze capital block ONLY (matches 1921 & 1936 photos!)
        b_pav.add_oriented_box(vx, vy, 6.70, 0.42, 0.42, 0.48, ang_c, "granite", 1.4)

    # 4 Tall Window Bays on South Facade separated by slender smooth vertical pilasters + twin upper stone brackets (exact 1921 photo!)
    for ux in (-10.22, -8.36, -6.50, -4.64, -2.78):
        b_pav.add_box(ux - 0.18, ux + 0.18, py0 - 0.14, py0 + 0.04, 0.98, 6.96, "red_brick", 1.3)
        # Paired slender white stone capital strips in upper frieze zone (6.44 .. 6.96m, clearly seen in 1921 photo!)
        b_pav.add_box(ux - 0.20, ux - 0.04, py0 - 0.18, py0 + 0.04, 6.44, 6.96, "granite", 1.4)
        b_pav.add_box(ux + 0.04, ux + 0.20, py0 - 0.18, py0 + 0.04, 6.44, 6.96, "granite", 1.4)

    # Matching upper frieze brackets along East, West, and North upper faces (seen in 1915/1936 photos!)
    for uy in (-2.25, 0.25, 2.75):
        for ex_s, off_x in ((px1, 0.16), (px0, -0.16)):
            b_pav.add_box(ex_s + min(0.0, off_x), ex_s + max(0.0, off_x), uy - 0.22, uy - 0.05, 6.44, 6.96, "granite", 1.4)
            b_pav.add_box(ex_s + min(0.0, off_x), ex_s + max(0.0, off_x), uy + 0.05, uy + 0.22, 6.44, 6.96, "granite", 1.4)
    for ux in (-8.95, -6.50, -4.05):
        b_pav.add_box(ux - 0.20, ux + 0.20, py1 - 0.04, py1 + 0.16, 6.44, 6.96, "granite", 1.4)

    # 4 Tall Window Bays on South Facade (exact 1921 front photo!) & 3 Rear Bays on North (unseen -> kept symmetric)
    for wx in (-9.29, -7.43, -5.57, -3.71):
        add_window(b_pav, "S", py0, wx, 1.38, 3.52, 1.24, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite")
        add_window(b_pav, "S", py0, wx, 4.38, 6.12, 1.24, arched=True, keystone=True, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite")
    for wx in (-8.98, -6.50, -4.02):
        add_window(b_pav, "N", py1, wx, 1.38, 3.52, 1.42, arched=False, keystone=False, panes_x=2, panes_z=3)
        add_window(b_pav, "N", py1, wx, 4.38, 6.12, 1.42, arched=True, keystone=True, panes_x=2, panes_z=3)

    # 2 Grand 2-Story Window Bays on West facade + upper 2F windows on East facade
    for wy in (-1.45, 1.95):
        add_window(b_pav, "W", px0, wy, 1.38, 3.52, 1.48, arched=False, keystone=False, panes_x=2, panes_z=3)
        add_window(b_pav, "W", px0, wy, 4.38, 6.12, 1.48, arched=True, keystone=True, panes_x=2, panes_z=3)
        add_window(b_pav, "E", px1, wy, 4.78, 6.12, 1.38, arched=True, keystone=True, panes_x=2, panes_z=2)

    # 2-Story Windows on the 4 Canted 45 deg Corner Faces (SW, SE, NE, NW)
    for idx_a, idx_b, low_floor in ((7, 0, True), (5, 6, True), (1, 2, True), (3, 4, False)):
        pa, pb = wall_pts[idx_a], wall_pts[idx_b]
        if low_floor:
            add_canted_window(b_pav, pa, pb, 1.38, 3.52, 1.20, arched=False, panes_x=2, panes_z=3)
        add_canted_window(b_pav, pa, pb, 4.38, 6.12, 1.20, arched=True, panes_x=2, panes_z=3)

    # Sculpted Curved Baroque Double-Scroll Attic Pediment Crest on South Eave (exact 1921 photo!)
    # Central arched cartouche hood flanked by smooth curved S-scroll volutes & delicate corner stone finials!
    b_pav.add_arch_frame(cx_p, py0 - 0.10, eave_p + 0.16, 0.04, 0.96, 0.34, axis="Y", mat_key="granite", segs=16)
    b_pav.add_arch_frame(cx_p, py0 - 0.14, eave_p + 0.16, 0.72, 1.06, 0.42, axis="Y", mat_key="granite", segs=16)
    b_pav.add_box(cx_p - 0.24, cx_p + 0.24, py0 - 0.32, py0 + 0.08, eave_p + 0.10, eave_p + 1.22, "granite", 1.3)
    b_pav.add_sphere(cx_p, py0 - 0.14, eave_p + 1.32, 0.15, "granite")
    # Symmetrical curved Baroque cheek volutes tapering gracefully down to the cornice
    for sx_v in (-1, 1):
        scroll_pts = [
            (cx_p + sx_v * 0.92, eave_p + 0.92),
            (cx_p + sx_v * 1.48, eave_p + 0.76),
            (cx_p + sx_v * 1.98, eave_p + 0.44),
            (cx_p + sx_v * 2.42, eave_p + 0.12),
        ]
        for si in range(len(scroll_pts) - 1):
            p0 = (scroll_pts[si][0], py0 - 0.12, scroll_pts[si][1])
            p1 = (scroll_pts[si + 1][0], py0 - 0.12, scroll_pts[si + 1][1])
            b_pav.add_oriented_cylinder(p0, p1, 0.13, 0.12, 8, "granite", smooth=True)
        # Tapered cheek fill behind scroll curve
        b_pav.add_prism_xz(
            [(cx_p + sx_v * 0.90, eave_p - 0.02), (cx_p + sx_v * 2.40, eave_p - 0.02), (cx_p + sx_v * 1.92, eave_p + 0.44), (cx_p + sx_v * 0.90, eave_p + 0.88)],
            py0 - 0.24, py0 + 0.10, "granite", 1.5,
        )
        # Slender curved scroll end pedestal & outer eave finial
        b_pav.add_sphere(cx_p + sx_v * 2.44, py0 - 0.12, eave_p + 0.22, 0.13, "granite")
        b_pav.add_box(cx_p + sx_v * 3.72 - 0.16, cx_p + sx_v * 3.72 + 0.16, py0 - 0.28, py0 + 0.04, eave_p + 0.02, eave_p + 0.52, "granite", 1.3)
        b_pav.add_sphere(cx_p + sx_v * 3.72, py0 - 0.12, eave_p + 0.62, 0.12, "granite")

    obj_pav = b_pav.build_object(col_root, parent=root)

    # ==================================================================
    # 2. TALL CURVED 8-SIDED FRENCH-MANSARD COPPER DOME + DORMERS + CUPOLA
    #    Mansard: Z_local = 7.32m -> 11.40m (58.52 -> 62.60 m ASL)
    #    Cupola drum & cap: Z_local = 11.40m -> 13.10m (64.30 m ASL EXACT target!)
    #    Finial spike tip:  Z_local = 13.85m (65.05 m ASL EXACT target!)
    # ==================================================================
    b_dome = ArchMeshBuilder("AnnexWest_02_MansardDomeCupola", mats)

    dome_hx0 = hx_p + 0.44   # 6.44m eave half-width
    dome_hy0 = hy_p + 0.44   # 6.24m eave half-depth
    dome_ch0 = chamf + 0.22  # 2.22m eave corner chamfer
    mansard_rings_spec = [
        (7.32, 1.000, 1.000),
        (7.86, 0.948, 0.955),
        (8.46, 0.878, 0.892),
        (9.12, 0.794, 0.818),
        (9.80, 0.698, 0.728),
        (10.48, 0.594, 0.630),
        (11.14, 0.490, 0.525),
        (11.34, 0.470, 0.505),
    ]

    mi_roof = b_dome._get_mat_index("copper_roof")
    ring_verts = []
    ring_coords = []
    for (rz, sc, csc) in mansard_rings_spec:
        rx = dome_hx0 * sc
        ry = dome_hy0 * sc
        rc = dome_ch0 * csc
        pts2d = chamfer_rect_pts(cx_p - rx, cx_p + rx, cy_p - ry, cy_p + ry, rc, rc, rc, rc)
        ring_coords.append([(x, y, rz) for (x, y) in pts2d])
        ring_verts.append([b_dome.bm.verts.new((x, y, rz)) for (x, y) in pts2d])

    # Build 8-sided curved mansard roof panels with distortion-free standing-seam UVs
    for ri in range(len(ring_verts) - 1):
        rv0, rv1 = ring_verts[ri], ring_verts[ri + 1]
        z0_r = mansard_rings_spec[ri][0]
        z1_r = mansard_rings_spec[ri + 1][0]
        for s in range(8):
            sn = (s + 1) % 8
            f = b_dome.bm.faces.new((rv0[s], rv0[sn], rv1[sn], rv1[s]))
            f.material_index = mi_roof
            f.smooth = False
            w_bot = math.hypot(
                ring_coords[ri][sn][0] - ring_coords[ri][s][0],
                ring_coords[ri][sn][1] - ring_coords[ri][s][1],
            )
            w_top = math.hypot(
                ring_coords[ri + 1][sn][0] - ring_coords[ri + 1][s][0],
                ring_coords[ri + 1][sn][1] - ring_coords[ri + 1][s][1],
            )
            hu0 = 0.5 * (w_bot / 2.1)
            hu1 = 0.5 * (w_top / 2.1)
            v0 = (z0_r - 7.32) / 2.2
            v1 = (z1_r - 7.32) / 2.2
            for lp, uv in zip(f.loops, [(-hu0, v0), (hu0, v0), (hu1, v1), (-hu1, v1)]):
                lp[b_dome.uv_layer].uv = uv

    # Top deck cap closing the mansard at Z = 11.44m (62.64 m ASL) + overhanging crown cornice
    top_rx = dome_hx0 * 0.470
    top_ry = dome_hy0 * 0.470
    top_rc = dome_ch0 * 0.505
    top_pts_2d = chamfer_rect_pts(cx_p - top_rx, cx_p + top_rx, cy_p - top_ry, cy_p + top_ry, top_rc, top_rc, top_rc, top_rc)
    add_poly_prism(b_dome, top_pts_2d, 11.24, 11.44, "copper_trim", 1.6)
    crown_pts_2d = chamfer_rect_pts(
        cx_p - (top_rx + 0.22), cx_p + (top_rx + 0.22),
        cy_p - (top_ry + 0.22), cy_p + (top_ry + 0.22),
        top_rc + 0.07, top_rc + 0.07, top_rc + 0.07, top_rc + 0.07,
    )
    add_poly_prism(b_dome, crown_pts_2d, 11.18, 11.40, "copper_trim", 1.6)

    # 8 Raised Standing-Seam Copper Corner Hip Ribs along the mansard ridges
    for s in range(8):
        for ri in range(len(ring_coords) - 2):
            p0 = ring_coords[ri][s]
            p1 = ring_coords[ri + 1][s]
            v0 = (p0[0] + (p0[0] - cx_p) * 0.012, p0[1] + (p0[1] - cy_p) * 0.012, p0[2] + 0.02)
            v1 = (p1[0] + (p1[0] - cx_p) * 0.012, p1[1] + (p1[1] - cy_p) * 0.012, p1[2] + 0.02)
            b_dome.add_oriented_cylinder(v0, v1, 0.085, 0.075, 6, "copper_trim", smooth=False)

    # Subtle vertical standing-seam ribs across the 4 broad cardinal faces (S, E, N, W)
    for face_idx in (0, 2, 4, 6):
        sn = (face_idx + 1) % 8
        for frac in (0.25, 0.50, 0.75):
            for ri in range(len(ring_coords) - 2):
                a0, b0 = ring_coords[ri][face_idx], ring_coords[ri][sn]
                a1, b1 = ring_coords[ri + 1][face_idx], ring_coords[ri + 1][sn]
                p0 = (a0[0] + (b0[0] - a0[0]) * frac, a0[1] + (b0[1] - a0[1]) * frac, a0[2] + 0.025)
                p1 = (a1[0] + (b1[0] - a1[0]) * frac, a1[1] + (b1[1] - a1[1]) * frac, a1[2] + 0.025)
                b_dome.add_oriented_cylinder(p0, p1, 0.040, 0.036, 5, "copper_trim", smooth=False)

    # Ornamental Crown Cresting Railing & 8 Corner Post Finials on Top Deck (Z = 11.42 .. 11.96m)
    rail_z0, rail_z1 = 11.42, 11.84
    for s in range(8):
        sn = (s + 1) % 8
        p_a = top_pts_2d[s]
        p_b = top_pts_2d[sn]
        b_dome.add_cylinder(p_a[0], p_a[1], rail_z0, rail_z1 + 0.12, 0.075, 0.058, 6, "copper_trim")
        b_dome.add_sphere(p_a[0], p_a[1], rail_z1 + 0.19, 0.08, "copper_trim")
        b_dome.add_oriented_cylinder((p_a[0], p_a[1], rail_z1), (p_b[0], p_b[1], rail_z1), 0.040, 0.040, 6, "copper_trim", smooth=False)
        b_dome.add_oriented_cylinder((p_a[0], p_a[1], rail_z0 + 0.16), (p_b[0], p_b[1], rail_z0 + 0.16), 0.032, 0.032, 6, "copper_trim", smooth=False)
        seg_l = math.hypot(p_b[0] - p_a[0], p_b[1] - p_a[1])
        n_bal = max(2, int(seg_l / 0.45))
        for bi in range(1, n_bal):
            f = bi / n_bal
            bx_r = p_a[0] + (p_b[0] - p_a[0]) * f
            by_r = p_a[1] + (p_b[1] - p_a[1]) * f
            b_dome.add_cylinder(bx_r, by_r, rail_z0, rail_z1, 0.025, 0.025, 5, "copper_trim")

    # 4 Prominent Classical Arched Dormer Windows on Cardinal Mansard Slopes (East, South, West, North)
    add_mansard_dormer(b_dome, cx_p + dome_hx0 * 0.87, cy_p, 7.88, 0.0, w=2.05, h=1.50, depth=1.55)                 # East slope
    add_mansard_dormer(b_dome, cx_p, cy_p - dome_hy0 * 0.87, 7.88, -math.pi * 0.5, w=2.05, h=1.50, depth=1.55)      # South slope
    add_mansard_dormer(b_dome, cx_p - dome_hx0 * 0.87, cy_p, 7.88, math.pi, w=1.95, h=1.45, depth=1.50)             # West slope
    add_mansard_dormer(b_dome, cx_p, cy_p + dome_hy0 * 0.87, 7.88, math.pi * 0.5, w=1.95, h=1.45, depth=1.50)       # North slope

    # Prominent Top Octagonal Louvered Lantern Cupola + Finial
    # Exact target: cupola cap top = Z_local 13.10m (64.30 m ASL), finial tip = Z_local 13.85m (65.05 m ASL)
    rot8 = math.pi / 8.0
    # Cupola plinth (11.40 .. 11.64m)
    b_dome.add_cylinder(cx_p, cy_p, 11.40, 11.64, 1.32, 1.22, 8, "copper_trim", rot_z=rot8)
    # Recessed dark louvered drum core (11.64 .. 12.40m)
    b_dome.add_cylinder(cx_p, cy_p, 11.64, 12.40, 0.98, 0.98, 8, "shadow_void", rot_z=rot8)
    # 8 crisp vertical corner mullions & horizontal louver bands around the cupola drum
    for ci in range(8):
        ang = rot8 + (2.0 * math.pi * ci) / 8.0
        mx = cx_p + math.cos(ang) * 1.07
        my = cy_p + math.sin(ang) * 1.07
        b_dome.add_cylinder(mx, my, 11.62, 12.42, 0.080, 0.080, 6, "copper_trim")
    for lz in (11.80, 11.98, 12.16, 12.32):
        b_dome.add_cylinder(cx_p, cy_p, lz, lz + 0.055, 1.06, 1.06, 8, "copper_trim", rot_z=rot8)
    # Wide flaring overhanging cupola cornice eave (12.40 .. 12.62m)
    b_dome.add_cylinder(cx_p, cy_p, 12.40, 12.53, 1.22, 1.54, 8, "copper_trim", rot_z=rot8)
    b_dome.add_cylinder(cx_p, cy_p, 12.53, 12.62, 1.54, 1.44, 8, "copper_trim", rot_z=rot8)
    # Pyramidal/hipped copper cupola cap rising cleanly to EXACT Z_local = 13.10m (64.30 m ASL!)
    b_dome.add_lathe(
        cx_p, cy_p, 12.60,
        [(1.38, 0.00), (1.04, 0.16), (0.58, 0.34), (0.16, 0.50)],
        segs=8, mat_key="copper_roof", smooth=False, tile_m=1.4, rot_z=rot8,
    )
    b_dome.add_cylinder(cx_p, cy_p, 13.02, 13.10, 0.20, 0.13, 8, "copper_trim", rot_z=rot8)
    # Slender vertical finial spire & orb rising from 13.10m to EXACT Z_local = 13.85m (65.05 m ASL!)
    b_dome.add_sphere(cx_p, cy_p, 13.21, 0.11, "copper_trim")
    b_dome.add_cylinder(cx_p, cy_p, 13.10, 13.85, 0.044, 0.013, 6, "copper_trim")

    obj_dome = b_dome.build_object(col_root, parent=root)

    # ==================================================================
    # 3. EAST 1-STORY CONNECTING WING, SOUTH DOMED ENTRANCE BAY & LINK BRIDGE
    #    Main East Wing: X -0.50 .. +12.50, Y -3.40 .. +6.05 (eave 4.75m, ridge 6.75m)
    #    South Domed Baroque Entrance Bay: X +0.80 .. +6.40, Y -5.80 .. -2.50
    #    North Link Corridor Bridge: X +12.00 .. +18.60, Y +2.00 .. +5.80 (meets Daehan Uiwon at world X=-21.70m!)
    # ==================================================================
    b_east = ArchMeshBuilder("AnnexWest_03_EastWingAndBridge", mats)

    # 3A. Main East 1-Story Wing (X: -0.50 .. +12.50, Y: -3.40 .. +6.05)
    gx0, gx1, gy0, gy1 = -0.50, 12.50, -3.40, 6.05
    eave_e = 4.75
    ridge_e = 6.75
    b_east.add_box(gx0 - 0.18, gx1 + 0.18, gy0 - 0.18, gy1 + 0.18, -10.00, 0.00, "granite_dark", 2.0)
    b_east.add_box(gx0 - 0.12, gx1 + 0.12, gy0 - 0.12, gy1 + 0.12, -0.04, 0.82, "plinth_brick", 1.25)
    b_east.add_box(gx0 - 0.18, gx1 + 0.18, gy0 - 0.18, gy1 + 0.18, 0.78, 0.98, "granite", 1.8)
    b_east.add_box(gx0, gx1, gy0, gy1, 0.96, eave_e, "red_brick", 1.35)
    b_east.add_box(gx0 - 0.22, gx1 + 0.22, gy0 - 0.22, gy1 + 0.22, eave_e - 0.26, eave_e, "granite", 1.8)
    b_east.add_box(gx0 - 0.28, gx1 + 0.28, gy0 - 0.28, gy1 + 0.28, eave_e, eave_e + 0.16, "copper_trim", 1.6)
    b_east.add_hip_roof(gx0 - 0.45, gx1, gy0, gy1, eave_e + 0.12, ridge_e, "copper_roof", "copper_trim", overhang=0.42)

    # Windows on East wing (South right of entrance bay, North, East)
    for wx in (8.60, 10.80):
        add_window(b_east, "S", gy0, wx, 1.32, 3.88, 1.24, arched=True, keystone=True, panes_x=2, panes_z=3)
    for wx in (2.00, 4.65, 7.30, 9.95):
        add_window(b_east, "N", gy1, wx, 1.32, 3.88, 1.24, arched=True, keystone=True, panes_x=2, panes_z=3)
    for wy in (-1.40, 0.65):
        add_window(b_east, "E", gx1, wy, 1.32, 3.88, 1.20, arched=True, keystone=True, panes_x=2, panes_z=3)

    # 3B. South Projecting Domed Baroque Entrance Pavilion (X: +0.80 .. +6.40, Y: -5.80 .. -2.50)
    bx0, bx1, by0, by1 = 0.80, 6.40, -5.80, -2.50
    bcx, bcy = 0.5 * (bx0 + bx1), -3.30  # (+3.60, -3.30) tucked cleanly behind the Baroque south gable
    eave_b = 4.90
    b_ch = 1.00

    def bay_ring(outset=0.0):
        return chamfer_rect_pts(bx0 - outset, bx1 + outset, by0 - outset, by1 + outset, b_ch, b_ch, 0.0, 0.0)

    add_poly_prism(b_east, bay_ring(0.18), -10.00, 0.00, "granite_dark", 2.0)
    add_poly_prism(b_east, bay_ring(0.11), -0.04, 0.82, "plinth_brick", 1.25)
    add_poly_prism(b_east, bay_ring(0.17), 0.78, 0.98, "granite", 1.8)
    add_poly_prism(b_east, bay_ring(0.0), 0.96, eave_b, "red_brick", 1.35)
    add_poly_prism(b_east, bay_ring(0.22), eave_b - 0.26, eave_b, "granite", 1.8)
    add_poly_prism(b_east, bay_ring(0.28), eave_b, eave_b + 0.16, "copper_trim", 1.6)

    # Baroque South Portal + Arched White Granite Entrance Gable (seen in 1921 photo!)
    add_window(b_east, "S", by0, bcx, 1.12, 3.98, 1.54, arched=True, keystone=True, panes_x=2, panes_z=3, is_door=True)
    for dx_b in (-1.55, 1.55):
        b_east.add_box(bcx + dx_b - 0.24, bcx + dx_b + 0.24, by0 - 0.26, by0 + 0.05, 0.96, eave_b + 0.82, "granite", 1.5)
        b_east.add_sphere(bcx + dx_b, by0 - 0.11, eave_b + 1.00, 0.15, "granite")
    b_east.add_box(bcx - 1.75, bcx + 1.75, by0 - 0.22, by0 + 0.12, eave_b - 0.05, eave_b + 0.76, "red_brick", 1.3)
    b_east.add_arch_frame(bcx, by0 - 0.13, eave_b + 0.36, 0.04, 1.28, 0.34, axis="Y", mat_key="granite", segs=12)
    b_east.add_sphere(bcx, by0 - 0.13, eave_b + 1.74, 0.15, "copper_trim")

    # Low Curved Octagonal/Saucer Copper Dome + Miniature Lantern Cupola atop the South Entrance Pavilion
    sub_dome_prof = [
        (2.60, 0.00),
        (2.44, 0.45),
        (2.08, 0.96),
        (1.54, 1.44),
        (0.94, 1.82),
        (0.48, 2.04),
    ]
    b_east.add_lathe(bcx, bcy, eave_b + 0.10, sub_dome_prof, segs=8, mat_key="copper_roof", smooth=False, tile_m=1.8, rot_z=rot8)
    for ci in range(8):
        ang = rot8 + (2.0 * math.pi * ci) / 8.0
        ca, sa = math.cos(ang), math.sin(ang)
        for pi in range(len(sub_dome_prof) - 1):
            r0, z0 = sub_dome_prof[pi]
            r1, z1 = sub_dome_prof[pi + 1]
            p0 = (bcx + ca * (r0 + 0.03), bcy + sa * (r0 + 0.03), eave_b + 0.10 + z0)
            p1 = (bcx + ca * (r1 + 0.03), bcy + sa * (r1 + 0.03), eave_b + 0.10 + z1)
            b_east.add_oriented_cylinder(p0, p1, 0.050, 0.045, 5, "copper_trim", smooth=False)
    # Miniature lantern cupola & finial on the south entrance dome (Z = 7.02 .. 8.45m)
    b_east.add_cylinder(bcx, bcy, 7.02, 7.18, 0.58, 0.54, 8, "copper_trim", rot_z=rot8)
    b_east.add_cylinder(bcx, bcy, 7.18, 7.68, 0.44, 0.44, 8, "copper_roof", rot_z=rot8)
    b_east.add_cylinder(bcx, bcy, 7.68, 7.82, 0.64, 0.56, 8, "copper_trim", rot_z=rot8)
    b_east.add_lathe(bcx, bcy, 7.80, [(0.50, 0.0), (0.31, 0.16), (0.09, 0.30)], 8, "copper_trim", False, rot_z=rot8)
    b_east.add_cylinder(bcx, bcy, 8.08, 8.45, 0.030, 0.011, 6, "copper_trim")

    # 3C. North Link Corridor Bridge to Daehan Uiwon (X: +12.00 .. +18.60, Y: +2.00 .. +5.80)
    # Meets Daehan Uiwon west brick facade cleanly at world X = -21.70m, world Z = -9.05 .. -5.25m!
    cx0, cx1, cy0_b, cy1_b = 12.00, 18.60, 2.00, 5.80
    eave_c = 4.45
    ridge_c = 5.85
    b_east.add_box(cx0 - 0.14, cx1 + 0.14, cy0_b - 0.14, cy1_b + 0.14, -10.00, 0.00, "granite_dark", 2.0)
    b_east.add_box(cx0 - 0.10, cx1 + 0.10, cy0_b - 0.10, cy1_b + 0.10, -0.04, 0.80, "plinth_brick", 1.25)
    b_east.add_box(cx0 - 0.15, cx1 + 0.15, cy0_b - 0.15, cy1_b + 0.15, 0.76, 0.94, "granite", 1.8)
    b_east.add_box(cx0, cx1, cy0_b, cy1_b, 0.92, eave_c, "red_brick", 1.35)
    b_east.add_box(cx0 - 0.18, cx1 + 0.18, cy0_b - 0.18, cy1_b + 0.18, eave_c - 0.22, eave_c, "granite", 1.8)
    b_east.add_box(cx0 - 0.24, cx1 + 0.24, cy0_b - 0.24, cy1_b + 0.24, eave_c, eave_c + 0.15, "copper_trim", 1.6)
    for wx in (13.65, 15.45, 17.25):
        add_window(b_east, "S", cy0_b, wx, 1.30, 3.72, 1.10, arched=True, keystone=True, panes_x=2, panes_z=3)
        add_window(b_east, "N", cy1_b, wx, 1.30, 3.72, 1.10, arched=True, keystone=True, panes_x=2, panes_z=3)
    b_east.add_hip_roof(cx0 - 0.30, cx1 + 0.20, cy0_b, cy1_b, eave_c + 0.10, ridge_c, "copper_roof", "copper_trim", overhang=0.32)

    obj_east = b_east.build_object(col_root, parent=root)

    # Studio hero camera from SE oblique angle matching archival 1915/1936 perspective!
    setup_studio(col_studio, cam_loc=(20.0, -27.5, 10.2), cam_target=(-3.0, 0.0, 5.8), lens=34.0)
    return save_export_render("annex_west", root, [obj_pav, obj_dome, obj_east], render_name="annex_west_hero")


def build_all():
    r1 = build_annex_east()
    r2 = build_annex_west()
    return {"annex_east": r1, "annex_west": r2}


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--only" in argv:
        target = argv[argv.index("--only") + 1]
        if target == "west":
            print({"annex_west": build_annex_west()})
        elif target == "east":
            print({"annex_east": build_annex_east()})
        else:
            raise ValueError(f"Unknown --only target: {target}")
    else:
        print(build_all())
