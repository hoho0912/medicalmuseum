#!/usr/bin/env python3
"""
Precision Architectural 3D Models for Historic Hospital Wards, 1924 Outpatient Hall & 1931 Univ. HQ:
  1. ward_1908 (1908 창건기 병실 표준동 — ward_w1/w2/w3/e1/e2/e3 공유, report3 p-190/p-191 청사진 기준)
  2. iso_1908 (1908 북측 전염병실 / 격리병실, 40.0m × 10.5m)
  3. kitchen_1908 (1908 취사장·회실, 11.5m × 33.0m)
  4. outpatient_1924 (1924 구 외래진료소 E자형 2층 적벽돌 병원, 38.0m × 48.0m)
  5. w750371347 (1931 구 경성제대 본관 / 현 예술가의 집, 50.1m × 19.5m)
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


def _build_ward_body(model_id, w, d, h_ridge, n_bays_long, n_vents, has_chimney=True, long_axis="X", monitor_roof=False):
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection(f"Ward_{model_id}")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new(f"{model_id}_Root", None)
    root.empty_display_type = "ARROWS"
    col_root.objects.link(root)

    b = ArchMeshBuilder(f"{model_id}_01_Ward", mats)
    hx, hy = w * 0.5, d * 0.5
    eave_z = h_ridge - 2.25

    # Deep slope foundation skirt + clinker plinth + white granite water-table belt
    b.add_box(-hx - 0.16, hx + 0.16, -hy - 0.16, hy + 0.16, -4.40, -0.02, "granite_dark", 2.0)
    b.add_box(-hx - 0.10, hx + 0.10, -hy - 0.10, hy + 0.10, -0.04, 0.72, "plinth_brick", 1.25)
    b.add_box(-hx - 0.15, hx + 0.15, -hy - 0.15, hy + 0.15, 0.68, 0.88, "granite", 1.8)
    # Main 1-story colonial hospital red-brick corpus
    b.add_box(-hx, hx, -hy, hy, 0.86, eave_z, "red_brick", 1.35)
    # Crisp white wooden/granite eave cornice & dark gutter rim
    b.add_box(-hx - 0.18, hx + 0.18, -hy - 0.18, hy + 0.18, eave_z - 0.24, eave_z, "granite", 1.8)
    b.add_box(-hx - 0.26, hx + 0.26, -hy - 0.26, hy + 0.26, eave_z, eave_z + 0.14, "copper_trim", 1.6)

    # Corner brick pilasters with granite quoins
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = sx * (hx - 0.18), sy * (hy - 0.18)
            for qz in (1.10, 2.05, 3.00):
                b.add_box(px - 0.30, px + 0.30, py - 0.30, py + 0.30, qz, qz + 0.36, "granite", 1.4)

    # Rhythmic colonial hospital ward tall windows (report3 p-190/p-191 blueprint!)
    if long_axis == "X":
        span = w - 3.0
        for i in range(n_bays_long):
            wx = -span * 0.5 + span * (i / max(1, n_bays_long - 1))
            add_window(b, "S", -hy, wx, 1.25, eave_z - 0.52, 1.18, arched=True, keystone=True, panes_x=2, panes_z=3)
            add_window(b, "N", hy, wx, 1.25, eave_z - 0.52, 1.18, arched=True, keystone=True, panes_x=2, panes_z=3)
        # End doors & windows
        for face, ex in (("W", -hx), ("E", hx)):
            add_window(b, face, ex, 0.0, 0.88, eave_z - 0.60, 1.35, arched=True, keystone=True, panes_x=2, panes_z=3, is_door=True)
            for wy in (-2.7, 2.7):
                add_window(b, face, ex, wy, 1.25, eave_z - 0.52, 1.05, arched=True, keystone=True, panes_x=2, panes_z=3)
    else:
        span = d - 3.4
        for i in range(n_bays_long):
            wy = -span * 0.5 + span * (i / max(1, n_bays_long - 1))
            add_window(b, "W", -hx, wy, 1.25, eave_z - 0.52, 1.18, arched=True, keystone=True, panes_x=2, panes_z=3)
            add_window(b, "E", hx, wy, 1.25, eave_z - 0.52, 1.18, arched=True, keystone=True, panes_x=2, panes_z=3)
        for face, ey in (("S", -hy), ("N", hy)):
            add_window(b, face, ey, 0.0, 0.88, eave_z - 0.60, 1.45, arched=True, keystone=True, panes_x=2, panes_z=3, is_door=True)
            for wx in (-3.2, 3.2):
                add_window(b, face, ey, wx, 1.25, eave_z - 0.52, 1.05, arched=True, keystone=True, panes_x=2, panes_z=3)

    # Standing-seam dark slate hipped roof
    b.add_hip_roof(-hx, hx, -hy, hy, eave_z + 0.12, h_ridge, "slate_roof", "copper_trim", overhang=0.52)

    # Iconic 1908 Blueprint Roof Ridge Ventilator Spires (p-190 / p-191!)
    if monitor_roof:
        # Raised clerestory kitchen vent monitor along ridge + tall brick boiler stack
        b.add_box(-1.6, 1.6, -9.5, 9.5, h_ridge - 0.35, h_ridge + 0.72, "copper_trim", 1.4)
        b.add_hip_roof(-1.7, 1.7, -9.6, 9.6, h_ridge + 0.70, h_ridge + 1.35, "slate_roof", "copper_trim", overhang=0.25)
        b.add_box(-2.4, -0.8, 10.0, 11.6, eave_z, h_ridge + 3.6, "red_brick", 1.2)
        b.add_box(-2.55, -0.65, 9.85, 11.75, h_ridge + 3.4, h_ridge + 3.72, "granite", 1.4)
    else:
        if n_vents == 2:
            v_xs = [-hx + 4.8, hx - 4.8]
        elif n_vents == 3:
            v_xs = [-hx + 5.2, 0.0, hx - 5.2]
        else:
            v_xs = [0.0]
        for vx in v_xs:
            b.add_box(vx - 0.48, vx + 0.48, -0.48, 0.48, h_ridge - 0.30, h_ridge + 0.32, "copper_trim", 1.2)
            b.add_cylinder(vx, 0.0, h_ridge + 0.32, h_ridge + 0.92, 0.38, 0.38, 8, "slate_roof", rot_z=math.pi / 8)
            b.add_lathe(vx, 0.0, h_ridge + 0.90, [(0.44, 0.0), (0.34, 0.24), (0.16, 0.46), (0.04, 0.62)], 8, "copper_trim", False, rot_z=math.pi / 8)
            b.add_cylinder(vx, 0.0, h_ridge + 1.50, h_ridge + 2.05, 0.035, 0.012, 6, "copper_trim")
        if has_chimney:
            cx_ch = hx * 0.28
            b.add_box(cx_ch - 0.45, cx_ch + 0.45, 1.2, 2.1, eave_z + 0.5, h_ridge + 1.35, "red_brick", 1.2)
            b.add_box(cx_ch - 0.56, cx_ch + 0.56, 1.08, 2.22, h_ridge + 1.25, h_ridge + 1.48, "granite", 1.4)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-22.0, -24.0, 9.0), cam_target=(0.0, 0.0, 3.2), lens=34.0)
    return save_export_render(model_id, root, [obj], render_name=f"{model_id}_hero" if model_id == "ward_1908" else None)


def _add_giwa_hip_roof(b, x0, x1, y0, y1, z_eave, z_ridge, overhang=0.52, add_ribs=True, rib_spacing=0.46):
    """Matte dark clay Korean/Japanese giwa hipped roof with 3D sukiwa barrel ribs and white lime ridges (daehan_1910.jpg)."""
    lx0, lx1 = x0 - overhang, x1 + overhang
    ly0, ly1 = y0 - overhang, y1 + overhang
    w, d = lx1 - lx0, ly1 - ly0
    cx, cy = (lx0 + lx1) * 0.5, (ly0 + ly1) * 0.5
    inset = min(min(w, d) * 0.48, max(0.85, (z_ridge - z_eave) * 1.18))

    SW, SE, NE, NW = (lx0, ly0, z_eave), (lx1, ly0, z_eave), (lx1, ly1, z_eave), (lx0, ly1, z_eave)
    RL, RR = (lx0 + inset, cy, z_ridge), (lx1 - inset, cy, z_ridge)
    u_scale = 2.6
    # Matte giwa roof base planes
    b.add_quad_uv(SW, SE, RR, RL, "giwa_roof", (0, 0), (w / u_scale, 0), ((w - inset) / u_scale, 2.2), (inset / u_scale, 2.2))
    b.add_quad_uv(NE, NW, RL, RR, "giwa_roof", (0, 0), (w / u_scale, 0), ((w - inset) / u_scale, 2.2), (inset / u_scale, 2.2))
    b.add_tri_uv(NW, SW, RL, "giwa_roof", (0, 0), (d / u_scale, 0), (d / u_scale * 0.5, 2.2))
    b.add_tri_uv(SE, NE, RR, "giwa_roof", (0, 0), (d / u_scale, 0), (d / u_scale * 0.5, 2.2))

    # 3D faceted matte clay sukiwa barrel tile ribs running from ridge/hip down to eaves
    if add_ribs:
        n_x = max(12, int(round(w / rib_spacing)))
        for i in range(1, n_x):
            rx = lx0 + w * (i / n_x)
            # Determine top point along ridge or hip line
            if rx < RL[0]:
                frac = (rx - lx0) / max(1e-4, RL[0] - lx0)
                zs_top = z_eave + (z_ridge - z_eave) * frac
                ys_top_s = ly0 + (cy - ly0) * frac
                ys_top_n = ly1 - (ly1 - cy) * frac
            elif rx > RR[0]:
                frac = (lx1 - rx) / max(1e-4, lx1 - RR[0])
                zs_top = z_eave + (z_ridge - z_eave) * frac
                ys_top_s = ly0 + (cy - ly0) * frac
                ys_top_n = ly1 - (ly1 - cy) * frac
            else:
                zs_top = z_ridge
                ys_top_s = cy
                ys_top_n = cy
            b.add_oriented_cylinder((rx, ys_top_s, zs_top + 0.04), (rx, ly0, z_eave + 0.04), 0.046, 0.046, 5, "giwa_dark", smooth=False, tile_m=0.8)
            b.add_oriented_cylinder((rx, ys_top_n, zs_top + 0.04), (rx, ly1, z_eave + 0.04), 0.046, 0.046, 5, "giwa_dark", smooth=False, tile_m=0.8)
        n_y = max(6, int(round(d / rib_spacing)))
        for j in range(1, n_y):
            ry = ly0 + d * (j / n_y)
            frac = 1.0 - abs(ry - cy) / max(1e-4, d * 0.5)
            zs_top = z_eave + (z_ridge - z_eave) * frac
            xl_top = lx0 + inset * frac
            xr_top = lx1 - inset * frac
            b.add_oriented_cylinder((xl_top, ry, zs_top + 0.04), (lx0, ry, z_eave + 0.04), 0.046, 0.046, 5, "giwa_dark", smooth=False, tile_m=0.8)
            b.add_oriented_cylinder((xr_top, ry, zs_top + 0.04), (lx1, ry, z_eave + 0.04), 0.046, 0.046, 5, "giwa_dark", smooth=False, tile_m=0.8)

    # Prominent white lime-plastered main ridge (용마루) & 4 diagonal hip ridges (내림마루) + end finials (daehan_1910.jpg!)
    b.add_oriented_cylinder((RL[0] - 0.10, cy, z_ridge + 0.16), (RR[0] + 0.10, cy, z_ridge + 0.16), 0.14, 0.14, 6, "lime_ridge", smooth=False)
    b.add_oriented_cylinder((RL[0] - 0.12, cy, z_ridge + 0.30), (RR[0] + 0.12, cy, z_ridge + 0.30), 0.11, 0.11, 6, "giwa_dark", smooth=False)
    for ex_r in (RL[0] - 0.08, RR[0] + 0.08):
        b.add_cylinder(ex_r, cy, z_ridge + 0.24, z_ridge + 0.62, 0.13, 0.07, 6, "giwa_dark")
        b.add_box(ex_r - 0.10, ex_r + 0.10, cy - 0.11, cy + 0.11, z_ridge + 0.18, z_ridge + 0.42, "lime_ridge", 1.0)
    for (p_top, p_bot) in ((RL, SW), (RL, NW), (RR, SE), (RR, NE)):
        b.add_oriented_cylinder(
            (p_top[0], p_top[1], p_top[2] + 0.10),
            (p_bot[0], p_bot[1], p_bot[2] + 0.10),
            0.105, 0.105, 6, "lime_ridge", smooth=False,
        )
        b.add_oriented_cylinder(
            (p_top[0], p_top[1], p_top[2] + 0.21),
            (p_bot[0], p_bot[1], p_bot[2] + 0.21),
            0.085, 0.085, 6, "giwa_dark", smooth=False,
        )


def _add_giwa_gable_roof_ns(b, x0, x1, y0, y1, z_eave, z_ridge, overhang=0.42, rib_spacing=0.46):
    """Transverse North-South ridge clay giwa gable roof with triangular South/North brick gable pediments (p-190/p-191)."""
    lx0, lx1 = x0 - overhang, x1 + overhang
    ly0, ly1 = y0 - overhang, y1 + overhang
    cx = (x0 + x1) * 0.5
    # Triangular gable brick walls at South (y0) & North (y1)
    b.add_prism_xz([(x0, z_eave - 0.06), (x1, z_eave - 0.06), (cx, z_ridge - 0.02)], y0, y0 + 0.36, "red_brick", 1.35)
    b.add_prism_xz([(x0, z_eave - 0.06), (x1, z_eave - 0.06), (cx, z_ridge - 0.02)], y1 - 0.36, y1, "red_brick", 1.35)
    # Matte clay roof slabs
    b.add_prism_xz([(lx0, z_eave - 0.04), (lx0, z_eave + 0.10), (cx, z_ridge + 0.12), (cx, z_ridge - 0.02)], ly0, ly1, "giwa_roof", 2.0)
    b.add_prism_xz([(cx, z_ridge - 0.02), (cx, z_ridge + 0.12), (lx1, z_eave + 0.10), (lx1, z_eave - 0.04)], ly0, ly1, "giwa_roof", 2.0)
    # Sukiwa barrel ribs along both East/West slopes
    d = ly1 - ly0
    n_y = max(8, int(round(d / rib_spacing)))
    for j in range(1, n_y):
        ry = ly0 + d * (j / n_y)
        b.add_oriented_cylinder((cx, ry, z_ridge + 0.14), (lx0, ry, z_eave + 0.12), 0.044, 0.044, 5, "giwa_dark", smooth=False)
        b.add_oriented_cylinder((cx, ry, z_ridge + 0.14), (lx1, ry, z_eave + 0.12), 0.044, 0.044, 5, "giwa_dark", smooth=False)
    # White lime ridge & gable rake bargeboards
    b.add_oriented_cylinder((cx, ly0, z_ridge + 0.22), (cx, ly1, z_ridge + 0.22), 0.12, 0.12, 6, "lime_ridge", smooth=False)
    b.add_oriented_cylinder((cx, ly0, z_ridge + 0.34), (cx, ly1, z_ridge + 0.34), 0.095, 0.095, 6, "giwa_dark", smooth=False)
    for gy in (ly0, ly1):
        b.add_cylinder(cx, gy, z_ridge + 0.26, z_ridge + 0.58, 0.11, 0.06, 6, "giwa_dark")
        for sx in (lx0, lx1):
            b.add_oriented_cylinder((cx, gy, z_ridge + 0.16), (sx, gy, z_eave + 0.14), 0.095, 0.095, 6, "lime_ridge", smooth=False)
            b.add_oriented_cylinder((cx, gy, z_ridge + 0.26), (sx, gy, z_eave + 0.24), 0.075, 0.075, 6, "giwa_dark", smooth=False)


def build_ward_1908(export_files=True):
    """
    1908 Daehan Uiwon Standard Brick Ward (대한의원 창건기 병실 표준동):
      Direct pixel-verified match to report3 p-190 / p-191 blueprints (大韓醫院病室設計圖 建圖·平面圖·小屋伏圖)
      and 1910 archival photograph (daehan_1910.jpg):
        - Main 1-story flush red-brick ward corpus: EXACT 11 tall rectangular multi-pane windows on South
          grouped in 6 unequal structural bays (1 + 2 + 2 + 2 + 2 + 2 = 11 windows, measured directly on p-191 建圖·平面圖!),
          continuous granite plinth + sill/lintel bands, collector-hopper rainwater downpipes, NO chunky corner quoins
        - West-end open timber-posted veranda porch w/ 3-panel low railing & mono-pitch giwa roof meeting main N-S corridor
        - Full-length North rear glazed veranda corridor + North-center open covered entry stair/ramp
        - East glazed wooden connecting gallery w/ upper clerestory/transom band & brick/stone piers (p-191 建圖!)
        - Projecting transverse gable-roofed annex wing (便所·浴室동, South gable w/ 2 wide 4-column multi-pane windows & white-lined giwa bargeboards)
        - Matte dark clay Korean/Japanese giwa hipped roof with 3D sukiwa barrel ribs, crisp eave sumaksae drip line,
          white lime-lined ridges & upturned end mangwa finials, 2 slender louvered ventilator spires, and brick chimney!
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Ward_ward_1908")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new("ward_1908_Root", None)
    root.empty_display_type = "ARROWS"
    col_root.objects.link(root)

    b = ArchMeshBuilder("ward_1908_01_Ward", mats)
    eave_z = 3.96
    ridge_z = 6.18

    # 1. Main 1-Story Brick Ward Body (X: -13.10 .. +7.30 [20.40m = 67.3 shaku], Y: -4.85 .. +2.45 [7.30m])
    #    + Full-length North Rear Corridor Veranda (X: -13.10 .. +7.30, Y: +2.45 .. +4.80 [2.35m])
    #    Total X span including West porch (-15.30..-13.10), East link (+7.30..+10.05), East annex (+10.05..+14.65) = 29.95m (centered at -0.32m)!
    wx0, wx1 = -13.10, 7.30
    wy0, wy_mid, wy1 = -4.85, 2.45, 4.80

    # Deep slope foundation skirt + clinker plinth + continuous granite water-table belt (flush, no giant quoins!)
    b.add_box(wx0 - 0.16, wx1 + 0.16, wy0 - 0.16, wy1 + 0.16, -4.40, -0.02, "granite_dark", 2.0)
    b.add_box(wx0 - 0.08, wx1 + 0.08, wy0 - 0.08, wy1 + 0.08, -0.04, 0.68, "plinth_brick", 1.25)
    b.add_box(wx0 - 0.12, wx1 + 0.12, wy0 - 0.12, wy1 + 0.12, 0.66, 0.84, "granite", 1.8)

    # Flush red-brick main ward walls (0.82 .. eave_z)
    b.add_box(wx0, wx1, wy0, wy_mid, 0.82, eave_z, "red_brick", 1.35)
    # Subtle continuous granite sill band (1.16..1.28) and upper brick/stone lintel frieze band (3.36..3.48) per p-191 建圖 & daehan_1910.jpg!
    b.add_box(wx0 - 0.06, wx1 + 0.06, wy0 - 0.06, wy_mid + 0.06, 1.14, 1.26, "granite", 1.8)
    b.add_box(wx0 - 0.05, wx1 + 0.05, wy0 - 0.05, wy_mid + 0.05, 3.36, 3.48, "granite", 1.8)
    # Molded eave cornice & dark metal gutter
    b.add_box(wx0 - 0.14, wx1 + 0.14, wy0 - 0.14, wy1 + 0.14, eave_z - 0.18, eave_z, "granite", 1.8)
    b.add_box(wx0 - 0.24, wx1 + 0.24, wy0 - 0.24, wy1 + 0.24, eave_z - 0.02, eave_z + 0.10, "copper_trim", 1.6)

    # North Rear Glazed Corridor Veranda (p-191 平面圖 & 小屋伏圖: timber posts + brick dado + continuous windows)
    b.add_box(wx0, wx1, wy_mid, wy1, 0.82, 1.32, "red_brick", 1.35)
    b.add_box(wx0, wx1, wy_mid, wy1, 1.32, eave_z - 0.18, "clapboard_trim", 1.5)
    for i in range(11):
        vx = wx0 + 1.10 + (wx1 - wx0 - 2.20) * (i / 10.0)
        add_window(b, "N", wy1, vx, 1.32, eave_z - 0.45, 1.32, arched=False, keystone=False, panes_x=3, panes_z=3, surround_mk="clapboard_trim", trim_mk="clapboard_trim")

    # EXACT 11 Tall Rectangular Multi-Pane Windows on South Facade, grouped in 1 + 2 + 2 + 2 + 2 + 2 bays (pixel-measured from p-191_elev_grid.png & p-191_plan_upright.png!)
    # Measured pixel centers on p191_elev_grid (wall 230..1152 px -> wx0=-13.10..wx1=+7.30, scale 0.022126 m/px):
    #   Bay 1 (1-win nurse/duty room): W1=-11.88
    #   Bay 2 (2-win ward):            W2=-9.82,  W3=-8.16   (partition pier gap 2.06m between W1 & W2)
    #   Bay 3 (2-win ward):            W4=-6.15,  W5=-4.49   (partition pier gap 2.01m between W3 & W4)
    #   Bay 4 (2-win ward):            W6=-2.48,  W7=-0.82   (partition pier gap 2.01m between W5 & W6)
    #   Bay 5 (2-win rooms):           W8=+1.19,  W9=+2.85   (partition pier gap 2.01m between W7 & W8)
    #   Bay 6 (2-win rooms):           W10=+4.86, W11=+6.32  (partition pier gap 2.01m between W9 & W10)
    win_xs = [-11.88, -9.82, -8.16, -6.15, -4.49, -2.48, -0.82, 1.19, 2.85, 4.86, 6.32]
    for vx in win_xs:
        add_window(b, "S", wy0, vx, 1.26, 3.36, 0.96, arched=False, keystone=False, panes_x=2, panes_z=4, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_white")

    # Vertical dark rainwater downspouts WITH upper collector hoppers at the partition piers (clearly visible in ward_1910_zoom.png!)
    for dx_p in (-12.78, -10.85, -7.15, -3.48, 0.18, 3.85, 7.02):
        b.add_cylinder(dx_p, wy0 - 0.10, 0.10, eave_z - 0.08, 0.050, 0.050, 8, "copper_trim")
        # Small rectangular rainwater hopper box below eave (ward_1910_zoom.png!)
        b.add_box(dx_p - 0.11, dx_p + 0.11, wy0 - 0.18, wy0 - 0.02, eave_z - 0.42, eave_z - 0.18, "copper_trim", 1.0)
        for bz in (1.2, 2.3):
            b.add_box(dx_p - 0.07, dx_p + 0.07, wy0 - 0.14, wy0 + 0.02, bz, bz + 0.05, "copper_trim", 1.0)

    # West end door + windows (connecting to main N-S corridor)
    add_window(b, "W", wx0, 3.60, 0.84, 3.36, 1.32, arched=False, keystone=False, panes_x=2, panes_z=3, is_door=True, surround_mk="red_brick", trim_mk="granite")
    add_window(b, "W", wx0, -2.80, 1.26, 3.36, 0.96, arched=False, keystone=False, panes_x=2, panes_z=4, surround_mk="red_brick", trim_mk="granite")
    add_window(b, "W", wx0, 0.40, 1.26, 3.36, 0.96, arched=False, keystone=False, panes_x=2, panes_z=4, surround_mk="red_brick", trim_mk="granite")

    # 1B. West-End Open Covered Corridor Veranda Porch (far left of p-191 建圖, X: -15.30 .. -13.10 [2.20m wide]!):
    #     Exact p-191_elev_grid.png (px 104..230): slender wooden posts, raised deck floor at Z=0.82m,
    #     3-bay open timber balustrade/under-deck framing on South elevation, and gentle mono-pitch giwa roof with overhanging eave!
    px_w0 = wx0 - 2.20  # -15.30
    b.add_box(px_w0, wx0, wy0 + 0.10, wy1 - 0.05, -4.40, 0.02, "granite_dark", 2.0)
    # Open under-deck piers + deck floor slab (Z = 0.72 .. 0.84m) + 3-panel open front railing/skirt matching p-191 建圖!
    b.add_box(px_w0 - 0.06, wx0, wy0 + 0.06, wy1, 0.70, 0.84, "granite", 1.6)
    for p_fx in (px_w0 + 0.08, px_w0 + 0.80, px_w0 + 1.52, wx0 - 0.06):
        b.add_box(p_fx - 0.08, p_fx + 0.08, wy0 + 0.08, wy0 + 0.24, 0.0, 0.72, "granite", 1.2)
    b.add_box(px_w0, wx0, wy0 + 0.08, wy0 + 0.20, 0.0, 0.14, "granite", 1.2)
    # Slender square wooden veranda posts + top eave beam
    for py in (wy0 + 0.16, -2.40, 0.05, 2.45, wy1 - 0.14):
        b.add_box(px_w0 + 0.04, px_w0 + 0.20, py - 0.08, py + 0.08, 0.84, 3.16, "clapboard_trim", 1.2)
    b.add_box(px_w0, px_w0 + 0.24, wy0 + 0.04, wy1 + 0.04, 3.04, 3.20, "clapboard_trim", 1.2)
    b.add_box(px_w0, wx0, wy0 + 0.10, wy0 + 0.22, 3.04, 3.18, "clapboard_trim", 1.2)
    # Mono-pitch giwa canopy roof sloping down from Z=3.68m at main brick wall to Z=3.14m at outer eave X = px_w0 - 0.32 (-15.62)!
    b.add_prism_xz([(px_w0 - 0.32, 3.12), (px_w0 - 0.32, 3.24), (wx0 + 0.05, 3.74), (wx0 + 0.05, 3.60)], wy0 - 0.05, wy1 + 0.10, "giwa_roof", 1.8)
    b.add_oriented_cylinder((px_w0 - 0.30, wy0 - 0.05, 3.24), (wx0 + 0.02, wy0 - 0.05, 3.74), 0.08, 0.08, 6, "lime_ridge", False)

    # 2. North-Center Open Covered Entry Steps/Porch (p-191 平面圖 & 床伏圖: twin parallel walls/steps projecting North from corridor!)
    nx0, nx1, ny0, ny1 = -4.20, -2.30, wy1 - 0.05, wy1 + 1.85
    b.add_box(nx0 - 0.08, nx1 + 0.08, ny0, ny1, -4.40, 0.45, "granite_dark", 2.0)
    for s_st in range(3):
        b.add_box(nx0, nx1, ny0 + s_st * 0.58, ny1, 0.0, 0.78 - s_st * 0.22, "granite", 1.6)
    for sx_n in (nx0 + 0.10, nx1 - 0.10):
        b.add_box(sx_n - 0.08, sx_n + 0.08, ny1 - 0.25, ny1 - 0.08, 0.35, 3.15, "clapboard_trim", 1.0)
    _add_giwa_gable_roof_ns(b, nx0 - 0.10, nx1 + 0.10, ny0 - 0.2, ny1 + 0.10, 3.15, 3.95, overhang=0.25, rib_spacing=0.45)

    # 3. East Glazed Wooden Connecting Neck w/ Upper Clerestory Band & Open Under-Pier (exact p-191_elev_grid.png px 1152..1296!)
    #    X: +7.30 .. +10.05 (2.75m wide), Y: +1.45 .. +4.80 (aligned with rear corridor, recessed behind South facades!)
    lx0, lx1, ly0, ly1 = 7.30, 10.05, 1.45, 4.80
    lmx = 0.5 * (lx0 + lx1)
    # Under-floor foundation & center masonry support pier (clearly visible under link floor in p-191 建圖!)
    b.add_box(lx0, lx1, ly0 + 0.15, ly1 - 0.10, -4.40, 0.02, "granite_dark", 2.0)
    b.add_box(lmx - 0.18, lmx + 0.18, ly0 + 0.05, ly1 - 0.05, 0.0, 0.72, "granite", 1.4)
    b.add_box(lx0 - 0.05, lx1 + 0.05, ly0 - 0.06, ly1 + 0.06, 0.70, 0.86, "granite", 1.6)
    # Timber wainscot dado (0.86..1.52m) + 4-bay glazed corridor casements (1.52..2.84m) + solid rail + upper 6-light clerestory frieze (3.12..3.64m)!
    b.add_box(lx0, lx1, ly0, ly1, 0.84, 1.54, "clapboard_trim", 1.4)
    b.add_box(lx0, lx1, ly0, ly1, 1.54, 3.68, "clapboard_trim", 1.4)
    for k_lw in range(2):
        wx_l = lx0 + 0.72 + k_lw * 1.30
        add_window(b, "S", ly0, wx_l, 1.56, 2.82, 1.08, arched=False, keystone=False, panes_x=3, panes_z=2, surround_mk="clapboard_trim", trim_mk="clapboard_trim", sash_mk="sash_white")
        add_window(b, "N", ly1, wx_l, 1.56, 2.82, 1.08, arched=False, keystone=False, panes_x=3, panes_z=2, surround_mk="clapboard_trim", trim_mk="clapboard_trim", sash_mk="sash_white")
    # Upper clerestory / ventilation louver band right below link eave (6 small vertical lights visible at Y_px=415..438 on p-191 建圖!)
    for k_cl in range(6):
        cx_cl = lx0 + 0.28 + k_cl * ((lx1 - lx0 - 0.56) / 5.0)
        b.add_box(cx_cl - 0.13, cx_cl + 0.13, ly0 - 0.04, ly0 + 0.08, 3.16, 3.56, "glass", 1.0)
        b.add_box(cx_cl - 0.13, cx_cl + 0.13, ly1 - 0.08, ly1 + 0.04, 3.16, 3.56, "glass", 1.0)
    b.add_box(lx0 - 0.05, lx1 + 0.05, ly0 - 0.12, ly1 + 0.12, 3.64, 3.78, "granite", 1.6)
    # Low transverse giwa roof over link neck (tucked behind upper clerestory cornice, matching flat roof-line in p-191 建圖!)
    b.add_prism_yz([(ly0 - 0.15, 3.74), (ly0 - 0.15, 3.84), (0.5 * (ly0 + ly1), 4.18), (0.5 * (ly0 + ly1), 4.08)], lx0 - 0.10, lx1 + 0.10, "giwa_roof", 1.8)
    b.add_prism_yz([(0.5 * (ly0 + ly1), 4.08), (0.5 * (ly0 + ly1), 4.18), (ly1 + 0.15, 3.84), (ly1 + 0.15, 3.74)], lx0 - 0.10, lx1 + 0.10, "giwa_roof", 1.8)

    # 4. Projecting Transverse Gable Annex Wing (便所·浴室·부속실동, exact p-191_elev_grid.png px 1296..1505 & plan!)
    #    X: +10.05 .. +14.65 (W=4.60m = 15.2 shaku), Y: -3.25 .. +6.35 (D=9.60m: recessed ~1.6m from main South wall & projecting ~1.55m past North corridor, exact p-191 平面圖!)
    ax0, ax1, ay0, ay1 = 10.05, 14.65, -3.25, 6.35
    aeave_z = 3.62
    aridge_z = 5.12
    b.add_box(ax0 - 0.14, ax1 + 0.14, ay0 - 0.14, ay1 + 0.14, -4.40, -0.02, "granite_dark", 2.0)
    b.add_box(ax0 - 0.08, ax1 + 0.08, ay0 - 0.08, ay1 + 0.08, -0.04, 0.56, "plinth_brick", 1.25)
    b.add_box(ax0 - 0.12, ax1 + 0.12, ay0 - 0.12, ay1 + 0.12, 0.54, 0.72, "granite", 1.8)
    b.add_box(ax0, ax1, ay0, ay1, 0.70, aeave_z, "red_brick", 1.35)
    b.add_box(ax0 - 0.06, ax1 + 0.06, ay0 - 0.06, ay1 + 0.06, 1.08, 1.20, "granite", 1.8)
    b.add_box(ax0 - 0.16, ax1 + 0.16, ay0 - 0.16, ay1 + 0.16, aeave_z - 0.18, aeave_z, "granite", 1.8)
    # 2 wide 4-column multi-pane windows on South gable front (panes_x=4, panes_z=3 matching exact grid in p-191 建圖 right wing!)
    for awx in (ax0 + 1.24, ax1 - 1.24):
        add_window(b, "S", ay0, awx, 1.20, 3.04, 1.46, arched=False, keystone=False, panes_x=4, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_white")
        add_window(b, "N", ay1, awx, 1.80, 3.04, 1.24, arched=False, keystone=False, panes_x=3, panes_z=2, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_white")
    for awy in (-1.4, 1.5, 4.4):
        add_window(b, "E", ax1, awy, 1.35, 3.04, 1.04, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_white")
    # Transverse giwa pitched-gable roof facing South & North (with horizontal cornice band across gable base as drawn on p-191 建圖)!
    _add_giwa_gable_roof_ns(b, ax0, ax1, ay0, ay1, aeave_z, aridge_z, overhang=0.42, rib_spacing=0.44)

    # 5. Main Matte Clay Giwa Hipped Roof covering main ward + rear corridor (daehan_1910.jpg & p-191 小屋伏圖!)
    _add_giwa_hip_roof(b, wx0, wx1, wy0, wy1, eave_z + 0.06, ridge_z, overhang=0.52, add_ribs=True, rib_spacing=0.44)
    # Crisp row of circular eave-end tile caps (수막새) along South & West/East eaves matching serrated white/gray eave line in ward_1910_zoom.png!
    n_eave_tiles = int(round((wx1 - wx0 + 1.04) / 0.44))
    for ti in range(n_eave_tiles + 1):
        tx_e = (wx0 - 0.52) + ti * 0.44
        b.add_oriented_cylinder((tx_e, wy0 - 0.54, eave_z + 0.09), (tx_e, wy0 - 0.46, eave_z + 0.09), 0.065, 0.065, 8, "lime_ridge", False)

    # 6. Two Slender Roof Ridge Louvered Ventilator Spires + Upturned Ridge End Mangwa + Brick Chimney (exact p-191_elev_grid.png & ward_1910_zoom.png!)
    cy_main = 0.5 * (wy0 + wy1)
    # Exact spire X positions on p-191_elev_grid.png: px 438 & px 932 inside wall 230..1152 -> wx0 + 4.60m (-8.50) and wx0 + 15.53m (+2.43)!
    for vx in (-8.50, 2.43):
        # Straddling white-trimmed base collar + slender open/louvered square turret + steep pyramidal cap & tall needle finial!
        b.add_box(vx - 0.34, vx + 0.34, cy_main - 0.34, cy_main + 0.34, ridge_z - 0.05, ridge_z + 0.42, "copper_trim", 1.2)
        b.add_box(vx - 0.24, vx + 0.24, cy_main - 0.24, cy_main + 0.24, ridge_z + 0.42, ridge_z + 1.02, "sash_white", 1.0)
        b.add_box(vx - 0.18, vx + 0.18, cy_main - 0.26, cy_main + 0.26, ridge_z + 0.52, ridge_z + 0.92, "shadow_void", 1.0)
        b.add_box(vx - 0.26, vx + 0.26, cy_main - 0.18, cy_main + 0.18, ridge_z + 0.52, ridge_z + 0.92, "shadow_void", 1.0)
        b.add_box(vx - 0.32, vx + 0.32, cy_main - 0.32, cy_main + 0.32, ridge_z + 1.00, ridge_z + 1.10, "copper_trim", 1.0)
        b.add_lathe(vx, cy_main, ridge_z + 1.08, [(0.28, 0.0), (0.18, 0.28), (0.08, 0.58), (0.025, 0.82)], 8, "copper_trim", False, rot_z=math.pi / 8)
        b.add_cylinder(vx, cy_main, ridge_z + 1.88, ridge_z + 2.55, 0.025, 0.008, 6, "copper_trim")
    # Brick stove chimney with stepped white stone/mortar cap bands (exact position right of left spire in ward_1910_zoom.png!)
    cx_ch = -6.15
    b.add_box(cx_ch - 0.38, cx_ch + 0.38, cy_main + 0.45, cy_main + 1.20, eave_z + 0.6, ridge_z + 1.34, "red_brick", 1.2)
    b.add_box(cx_ch - 0.46, cx_ch + 0.46, cy_main + 0.38, cy_main + 1.28, ridge_z + 1.06, ridge_z + 1.16, "lime_ridge", 1.2)
    b.add_box(cx_ch - 0.48, cx_ch + 0.48, cy_main + 0.36, cy_main + 1.30, ridge_z + 1.26, ridge_z + 1.40, "lime_ridge", 1.2)

    obj = b.build_object(col_root, parent=root)
    if not export_files:
        return root, obj
    setup_studio(col_studio, cam_loc=(-22.0, -25.0, 8.8), cam_target=(0.0, 0.0, 3.0), lens=35.0)
    return save_export_render("ward_1908", root, [obj], render_name="ward_1908_hero")


def build_ward_1908_west():
    """
    X-mirrored twin of ward_1908 for West-side wards (ward_w1, ward_w2, ward_w3, ward_w_1911_3, ward_w_1911_5):
    places the projecting transverse gable annex wing on the outer West (-X) side and the
    corridor-linking covered veranda porch on the inner East (+X) side facing the central N-S corridor.
    """
    root, obj = build_ward_1908(export_files=False)
    obj.name = "ward_1908_w_01_Ward"
    root.name = "ward_1908_w_Root"
    # Mirror all mesh vertices cleanly across X=0 and reverse winding + recalculate outward normals
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for v in bm.verts:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return save_export_render("ward_1908_w", root, [obj], render_name=None)


def build_outpatient_1924():
    """
    1924 Former Outpatient Clinic (구 외래진료소 / 外來本館, South-facing Ш-plan 2-story red-brick building):
      Verified from:
        - NMK Glass Plate 20012 (kr_media_nmk_20012_outpatient_glass.jpg, frontal close-up)
        - NDL Shisei 1924 plate (jp_media_plate_ndl_shisei_1924_west_annex.jpg, full South facade + Main Bldg)
        - SNUH History Photo (snuh_org_history02_pop10.jpg, 1930s oblique front w/ cars)
        - 1926 Annual Report & 1928 Yoran SE panoramas (East flank wing + connecting corridor + ASL elevation)
        - 1924 GGC Hospital Plan (コ 外來診察所) & 1936 Daegyeongseong Jeongdo Sheet 5
      Placed in Three.js at center=[-48.20, 44.00], offset=[0, 8.49, 0] (datum 48.80m ASL), rotationY=+0.025:
        - South Front Main Bar:     X [-27.00 .. +27.00] (54.0m), Y [-15.00 .. -1.50] (13.5m)
        - West & East End Pavs:     X [-27.00..-20.50] & [+20.50..+27.00], subtle step to Y=-15.22 (3 arched 2F windows each)
        - Center Front Pavilion:    X [-6.10 .. +6.10] (12.2m), Y [-16.80 .. -1.50], 2-stage mansard-hip roof + large eyebrow dormer,
                                    2F 1+[3 arched]+1 windows, 1F projecting side piers (paired slit windows) + flat ribbed canopy
        - West & East Rear Wings:   X [-27.00..-15.50] & [+15.50..+27.00], Y [-1.50 .. +15.00] (total depth 30.0m)
        - Center Rear Wing:         X [-7.20 .. +7.20] (14.4m), Y [-1.50 .. +11.00]
        - East Connecting Corridor: X [+18.50 .. +23.20] (4.7m), Y [+14.80 .. +38.50] (low 1F brick link toward annex_west)
      Colors/materials kept unchanged from existing model (black-and-white photo guideline v1.0.8).
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Outpatient_1924")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new("Outpatient1924_Root", None)
    root.empty_display_type = "ARROWS"
    col_root.objects.link(root)

    b = ArchMeshBuilder("Outpatient1924_01_Main", mats)

    # Local Z = 0.00 is entry terrace datum (48.80m ASL on pre-1978 patched terrain via dem_pre1978_patch.json, offset.y=0).
    # Compact foundation skirt (-2.80m = 46.00m ASL) anchors cleanly into both pre-1978 terrace slope and Era 5 DEM.
    z_found = -2.80
    z_plinth0 = -1.15
    z_plinth1 = 1.25
    z_belt1 = 1.45
    z_brick_top = 9.15
    z_corn_top = 9.42
    z_eave = 9.60       # 58.40m ASL (matches 1926/1928 calibrated cameras 58.0~59.0m ASL)
    z_ridge = 13.65     # 62.45m ASL

    z_pav_brick = 10.05
    z_pav_corn = 10.30
    z_pav_eave = 10.48  # +0.88m higher than main wings (measured on glass plate 20012)
    z_pav_curb = 12.15
    z_pav_top = 15.95   # 64.75m ASL

    def _add_op_window(
        face, wall_coord, u_center, z0, z1, width,
        round_arch=False, panes_x=3, panes_z=4, is_door=False,
        sill_mk="granite", surround_mk="red_brick", sash_mk="sash_white",
    ):
        """
        Recessed-reveal architectural window with >= 0.11m separation between glass and backing brick,
        and non-overlapping sash perimeter frame around glass, to prevent coplanar Z-fighting.
        """
        def bl(u0, u1, n0, n1, zz0, zz1, mk, tm=1.4):
            if face == "S":
                b.add_box(u0, u1, wall_coord - n1, wall_coord - n0, zz0, zz1, mk, tile_m=tm)
            elif face == "N":
                b.add_box(u0, u1, wall_coord + n0, wall_coord + n1, zz0, zz1, mk, tile_m=tm)
            elif face == "W":
                b.add_box(wall_coord - n1, wall_coord - n0, u0, u1, zz0, zz1, mk, tile_m=tm)
            elif face == "E":
                b.add_box(wall_coord + n0, wall_coord + n1, u0, u1, zz0, zz1, mk, tile_m=tm)

        hw = width * 0.5
        u0, u1 = u_center - hw, u_center + hw
        z_rect_top = (z1 - hw) if round_arch else z1
        ft = 0.065

        # Deep brick side reveals sitting in front of sash depth (n = 0.165 .. 0.245, disjoint from sash 0.075..0.165!)
        bl(u0 - 0.14, u0 + 0.02, 0.165, 0.245, z0, z_rect_top, surround_mk, 1.35)
        bl(u1 - 0.02, u1 + 0.14, 0.165, 0.245, z0, z_rect_top, surround_mk, 1.35)

        # Glass / door plane strictly INSIDE outer sash frame (no 2D overlap with outer sash!)
        # Outer glass face at n=0.115 (>= 10cm clean gap from wall_coord=0.00!)
        gu0, gu1 = u0 + 0.02 + ft, u1 - 0.02 - ft
        gz0, gz1 = z0 + 0.02 + ft, z_rect_top - ft
        if is_door:
            z_sp = gz0 + (gz1 - gz0) * 0.42
            bl(gu0, gu1, 0.075, 0.115, gz0, z_sp, "wood_door", 1.2)
            bl(gu0, gu1, 0.075, 0.115, z_sp, gz1, "glass", 1.0)
        else:
            bl(gu0, gu1, 0.075, 0.115, gz0, gz1, "glass", 1.0)

        # Outer sash frame around glass perimeter (n = 0.075 .. 0.165)
        fmk = "wood_door" if is_door else sash_mk
        bl(u0 + 0.02, gu0, 0.075, 0.165, z0 + 0.02, z_rect_top, fmk)
        bl(gu1, u1 - 0.02, 0.075, 0.165, z0 + 0.02, z_rect_top, fmk)
        bl(gu0, gu1, 0.075, 0.165, z0 + 0.02, gz0, fmk)
        bl(gu0, gu1, 0.075, 0.165, gz1, z_rect_top, fmk)

        # Slender interior muntin bars (total overlap area well below gate threshold)
        if panes_z >= 2:
            for iz in range(1, panes_z):
                zm = gz0 + (gz1 - gz0) * (iz / panes_z)
                th = 0.044 if iz == panes_z // 2 else 0.020
                bl(gu0, gu1, 0.120, 0.158, zm - th * 0.5, zm + th * 0.5, fmk)
        if panes_x >= 2:
            for ix in range(1, panes_x):
                um = gu0 + (gu1 - gu0) * (ix / panes_x)
                th = 0.042 if (is_door and ix == 1) else 0.020
                bl(um - th * 0.5, um + th * 0.5, 0.120, 0.158, gz0, gz1, fmk)

        # Sill
        if not is_door:
            bl(u0 - 0.15, u1 + 0.15, -0.02, 0.25, z0 - 0.14, z0 + 0.02, sill_mk, 1.8)

        # Arch head or flat brick soldier lintel
        if round_arch:
            segs = 12
            r_in = max(0.15, hw - 0.02 - ft)
            r_out = hw + 0.22
            fan_pts = [(u_center + math.cos(math.pi * k / segs) * r_in,
                        z_rect_top + math.sin(math.pi * k / segs) * r_in) for k in range(segs + 1)]
            if face == "S":
                b.add_prism_xz(fan_pts, wall_coord - 0.115, wall_coord - 0.075, "glass", 1.0)
                b.add_arch_frame(u_center, wall_coord - 0.11, z_rect_top, hw - 0.02, r_out, 0.24, axis="Y", mat_key=surround_mk, segs=segs)
                b.add_arch_frame(u_center, wall_coord - 0.12, z_rect_top, r_in, hw - 0.02, 0.09, axis="Y", mat_key=fmk, segs=segs)
            elif face == "N":
                b.add_prism_xz(fan_pts, wall_coord + 0.075, wall_coord + 0.115, "glass", 1.0)
                b.add_arch_frame(u_center, wall_coord + 0.11, z_rect_top, hw - 0.02, r_out, 0.24, axis="Y", mat_key=surround_mk, segs=segs)
                b.add_arch_frame(u_center, wall_coord + 0.12, z_rect_top, r_in, hw - 0.02, 0.09, axis="Y", mat_key=fmk, segs=segs)
            elif face == "E":
                b.add_prism_yz(fan_pts, wall_coord + 0.075, wall_coord + 0.115, "glass", 1.0)
                b.add_arch_frame(wall_coord + 0.11, u_center, z_rect_top, hw - 0.02, r_out, 0.24, axis="X", mat_key=surround_mk, segs=segs)
                b.add_arch_frame(wall_coord + 0.12, u_center, z_rect_top, r_in, hw - 0.02, 0.09, axis="X", mat_key=fmk, segs=segs)
            elif face == "W":
                b.add_prism_yz(fan_pts, wall_coord - 0.115, wall_coord - 0.075, "glass", 1.0)
                b.add_arch_frame(wall_coord - 0.11, u_center, z_rect_top, hw - 0.02, r_out, 0.24, axis="X", mat_key=surround_mk, segs=segs)
                b.add_arch_frame(wall_coord - 0.12, u_center, z_rect_top, r_in, hw - 0.02, 0.09, axis="X", mat_key=fmk, segs=segs)
            # Radial fanlight muntin spokes
            for ang_deg in (60.0, 120.0):
                ang = math.radians(ang_deg)
                du, dz_s = math.cos(ang) * (r_in - 0.02), math.sin(ang) * (r_in - 0.02)
                if face == "S":
                    b.add_oriented_cylinder((u_center, wall_coord - 0.14, z_rect_top), (u_center + du, wall_coord - 0.14, z_rect_top + dz_s), 0.018, 0.018, 6, fmk)
                elif face == "E":
                    b.add_oriented_cylinder((wall_coord + 0.14, u_center, z_rect_top), (wall_coord + 0.14, u_center + du, z_rect_top + dz_s), 0.018, 0.018, 6, fmk)
        else:
            bl(u0 - 0.15, u1 + 0.15, -0.02, 0.24, z_rect_top - 0.02, z_rect_top + 0.24, surround_mk, 1.35)

    def _add_eyebrow_dormer(face, u_center, z_base, width, height, roof_y_at_z, depth_back=2.1, n_panes=3):
        """
        Smooth cosine-wave eyebrow dormer (눈썹 지붕창) penetrating the hipped roof slope cleanly.
        face='S': faces -Y, u along X, roof_y_at_z(z) returns Y of roof slope.
        face='E': faces +X, u along Y, roof_y_at_z(z) returns X of roof slope.
        """
        segs = 14
        hw = width * 0.5
        ts = [-1.0 + 2.0 * (i / segs) for i in range(segs + 1)]

        def curve_z(t):
            return z_base + height * (0.5 * (1.0 + math.cos(math.pi * t))) ** 0.85

        out_dir = -1.0 if face == "S" else 1.0
        n_front = roof_y_at_z(z_base) + out_dir * 0.12
        n_lip = n_front + out_dir * 0.20

        def pt(u, n, z):
            return (u, n, z) if face == "S" else (n, u, z)

        # Curved eyebrow roof hood shell sweeping back into roof slope
        for i in range(segs):
            ta, tb = ts[i], ts[i + 1]
            ua, ub = u_center + ta * hw, u_center + tb * hw
            za, zb = curve_z(ta), curve_z(tb)
            na_b = roof_y_at_z(za) - out_dir * depth_back
            nb_b = roof_y_at_z(zb) - out_dir * depth_back
            # Top roof shell quad
            p0, p1 = pt(ua, n_lip, za + 0.11), pt(ub, n_lip, zb + 0.11)
            p2, p3 = pt(ub, nb_b, zb + 0.05), pt(ua, na_b, za + 0.05)
            if face == "S":
                b.add_quad_uv(p0, p1, p2, p3, "slate_roof", (i * 0.25, 0), ((i + 1) * 0.25, 0), ((i + 1) * 0.25, 0.8), (i * 0.25, 0.8))
            else:
                b.add_quad_uv(p1, p0, p3, p2, "slate_roof", ((i + 1) * 0.25, 0), (i * 0.25, 0), (i * 0.25, 0.8), ((i + 1) * 0.25, 0.8))
            # Front eyebrow fascia lip (copper_trim)
            q0, q1 = pt(ua, n_lip, za), pt(ub, n_lip, zb)
            q2, q3 = pt(ub, n_lip, zb + 0.12), pt(ua, n_lip, za + 0.12)
            if face == "S":
                b.add_quad_uv(q0, q1, q2, q3, "copper_trim")
            else:
                b.add_quad_uv(q1, q0, q3, q2, "copper_trim")
            # Underside soffit of hood lip
            s0, s1 = pt(ua, n_front, za), pt(ub, n_front, zb)
            s2, s3 = pt(ub, n_lip, zb), pt(ua, n_lip, za)
            if face == "S":
                b.add_quad_uv(s0, s1, s2, s3, "copper_trim")
            else:
                b.add_quad_uv(s1, s0, s3, s2, "copper_trim")

        # Recessed arched glass window + white sash + mullions (occupies central 74% of eyebrow span)
        win_ts = [-0.74 + 1.48 * (i / 10.0) for i in range(11)]
        w_pts = [(u_center + t * hw, max(z_base + 0.08, curve_z(t) - 0.08)) for t in win_ts]
        w_pts_closed = [(u_center - 0.74 * hw, z_base + 0.08)] + w_pts + [(u_center + 0.74 * hw, z_base + 0.08)]
        if face == "S":
            b.add_prism_xz(w_pts_closed, n_front - 0.02, n_front + 0.18, "glass", 1.0)
            # Bottom sill & outer sash sill bar
            b.add_box(u_center - 0.78 * hw, u_center + 0.78 * hw, n_lip, n_front + 0.35, z_base - 0.02, z_base + 0.10, "copper_trim", 1.2)
            b.add_box(u_center - 0.72 * hw, u_center + 0.72 * hw, n_front - 0.05, n_front + 0.02, z_base + 0.08, z_base + 0.15, "sash_white", 1.0)
            for k in range(1, n_panes):
                tm = -0.72 + 1.44 * (k / n_panes)
                um = u_center + tm * hw
                zm_top = curve_z(tm) - 0.06
                b.add_box(um - 0.032, um + 0.032, n_front - 0.05, n_front + 0.02, z_base + 0.08, zm_top, "sash_white", 1.0)
        else:
            b.add_prism_yz(w_pts_closed, n_front - 0.18, n_front + 0.02, "glass", 1.0)
            b.add_box(n_front - 0.35, n_lip, u_center - 0.78 * hw, u_center + 0.78 * hw, z_base - 0.02, z_base + 0.10, "copper_trim", 1.2)
            b.add_box(n_front - 0.02, n_front + 0.05, u_center - 0.72 * hw, u_center + 0.72 * hw, z_base + 0.08, z_base + 0.15, "sash_white", 1.0)
            for k in range(1, n_panes):
                tm = -0.72 + 1.44 * (k / n_panes)
                um = u_center + tm * hw
                zm_top = curve_z(tm) - 0.06
                b.add_box(n_front - 0.02, n_front + 0.05, um - 0.032, um + 0.032, z_base + 0.08, zm_top, "sash_white", 1.0)

    # ── 1. Main Ш-Plan Masonry Massing (Foundation + Plinth + 2F Red Brick + Cornices) ──
    # Non-overlapping wing boxes to avoid internal coplanar overlaps!
    main_blocks = [
        (-27.00, 27.00, -15.00, -1.50),  # South Front Main Bar (54.0m x 13.5m)
        (-27.00, -15.50, -1.50, 15.00),  # West Rear Wing (11.5m x 16.5m, total depth 30.0m)
        (15.50, 27.00, -1.50, 15.00),    # East Rear Wing (11.5m x 16.5m, total depth 30.0m)
        (-7.20, 7.20, -1.50, 11.00),     # Center Rear Wing (14.4m x 12.5m)
    ]
    for (x0, x1, y0, y1) in main_blocks:
        b.add_box(x0 - 0.18, x1 + 0.18, y0 - 0.18, y1 + 0.18, z_found, z_plinth0, "granite_dark", 2.2)
        b.add_box(x0 - 0.08, x1 + 0.08, y0 - 0.08, y1 + 0.08, z_plinth0, z_plinth1, "plinth_brick", 1.25)
        b.add_box(x0 - 0.14, x1 + 0.14, y0 - 0.14, y1 + 0.14, z_plinth1, z_belt1, "granite", 1.8)
        b.add_box(x0, x1, y0, y1, z_belt1, z_brick_top, "red_brick", 1.35)
        b.add_box(x0 - 0.20, x1 + 0.20, y0 - 0.20, y1 + 0.20, z_brick_top, z_corn_top, "granite", 1.8)
        b.add_box(x0 - 0.28, x1 + 0.28, y0 - 0.28, y1 + 0.28, z_corn_top, z_eave, "copper_trim", 1.6)

    # Subtle 0.22m forward step at West & East 3-arch End Pavilions (matching 20012_left & shisei)
    for (ex0, ex1) in ((-27.00, -20.50), (20.50, 27.00)):
        b.add_box(ex0 - 0.18, ex1 + 0.18, -15.40, -14.98, z_found, z_plinth0, "granite_dark", 2.2)
        b.add_box(ex0 - 0.08, ex1 + 0.08, -15.30, -14.98, z_plinth0, z_plinth1, "plinth_brick", 1.25)
        b.add_box(ex0 - 0.14, ex1 + 0.14, -15.36, -14.98, z_plinth1, z_belt1, "granite", 1.8)
        b.add_box(ex0, ex1, -15.22, -14.98, z_belt1, z_brick_top, "red_brick", 1.35)
        b.add_box(ex0 - 0.20, ex1 + 0.20, -15.42, -14.98, z_brick_top, z_corn_top, "granite", 1.8)
        b.add_box(ex0 - 0.28, ex1 + 0.28, -15.50, -14.98, z_corn_top, z_eave, "copper_trim", 1.6)

    # ── 2. Center Front Projecting Pavilion (X [-6.10..+6.10], Y [-16.80..-14.98], taller eave Z=10.48m) ──
    b.add_box(-6.28, 6.28, -16.98, -14.98, z_found, z_plinth0, "granite_dark", 2.2)
    b.add_box(-6.18, 6.18, -16.88, -14.98, z_plinth0, z_plinth1, "plinth_brick", 1.25)
    b.add_box(-6.24, 6.24, -16.94, -14.98, z_plinth1, z_belt1, "granite", 1.8)
    b.add_box(-6.10, 6.10, -16.80, -6.50, z_belt1, z_pav_brick, "red_brick", 1.35)
    # Central 3-arch risalit (+0.22m subtle step out at X [-3.25..+3.25], 2F)
    b.add_box(-3.25, 3.25, -17.02, -16.78, 5.18, z_pav_brick, "red_brick", 1.35)
    # Pavilion cornice & gutter (spaced >= 0.18m vertically for clean coplanar gate)
    b.add_box(-6.32, 6.32, -17.16, -6.50, z_pav_brick, z_pav_corn, "granite", 1.8)
    b.add_box(-6.42, 6.42, -17.26, -6.50, z_pav_corn, z_pav_eave, "copper_trim", 1.6)
    # Subtle brick frieze band under pavilion cornice
    b.add_box(-6.22, 6.22, -17.12, -16.78, z_pav_brick - 0.42, z_pav_brick - 0.12, "red_brick", 1.35)

    # Center Pavilion 2F Windows: 1 narrow rect + [3 tall semicircular arched] + 1 narrow rect (exact 20012_center!)
    for wx in (-1.90, 0.00, 1.90):
        _add_op_window("S", -17.02, wx, 5.55, 8.95, 1.32, round_arch=True, panes_x=3, panes_z=4)
    for wx in (-4.68, 4.68):
        _add_op_window("S", -16.80, wx, 5.55, 8.10, 0.86, round_arch=False, panes_x=2, panes_z=4)

    # ── 3. 1F Projecting Side Vestibule Piers + Flat Ribbed Entrance Canopy + Porch & Steps ──
    for (px0, px1, slit_xs) in ((-6.25, -3.75, (-5.38, -4.58)), (3.75, 6.25, (4.58, 5.38))):
        b.add_box(px0 - 0.14, px1 + 0.14, -19.14, -16.78, z_found, z_plinth0, "granite_dark", 2.2)
        b.add_box(px0 - 0.06, px1 + 0.06, -19.06, -16.78, z_plinth0, z_plinth1, "plinth_brick", 1.25)
        b.add_box(px0 - 0.10, px1 + 0.10, -19.10, -16.78, z_plinth1, z_belt1, "granite", 1.8)
        b.add_box(px0, px1, -19.00, -16.78, z_belt1, 4.78, "red_brick", 1.35)
        b.add_box(px0 - 0.12, px1 + 0.12, -19.12, -16.78, 4.78, 4.96, "granite", 1.8)
        b.add_box(px0 - 0.16, px1 + 0.16, -19.16, -16.78, 4.96, 5.08, "copper_trim", 1.6)
        # Iconic pair of tall narrow vertical slit windows on each 1F side pier (20012_center!)
        for sx in slit_xs:
            _add_op_window("S", -19.00, sx, 1.25, 4.05, 0.36, round_arch=False, panes_x=1, panes_z=6)

    # Flat projecting entrance canopy spanning between the two 1F piers (X [-4.30..+4.30], Y [-19.48..-16.78])
    b.add_box(-4.25, 4.25, -19.48, -16.78, 4.18, 4.96, "copper_trim", 1.4)
    # Rhythmic vertical fascia ribs along canopy front & sides (clearly visible in 20012_center!)
    for i in range(31):
        rx = -4.16 + i * (8.32 / 30.0)
        b.add_box(rx - 0.045, rx + 0.045, -19.56, -19.46, 4.22, 4.92, "copper_trim", 1.0)
    # Thin cantilevered canopy top cornice slab
    b.add_box(-4.42, 4.42, -19.65, -16.78, 4.96, 5.18, "copper_trim", 1.4)

    # Deep recessed shadowed entrance porch & double entrance door + flanking porch doors/windows
    b.add_box(-3.75, 3.75, -19.00, -16.78, z_found, 0.00, "granite_dark", 2.0)
    b.add_box(-3.75, 3.75, -19.00, -16.78, 0.00, 0.28, "granite", 1.8)
    _add_op_window("S", -16.80, 0.00, 0.28, 3.75, 2.30, round_arch=False, panes_x=2, panes_z=3, is_door=True)
    for dx_s in (-2.35, 2.35):
        _add_op_window("S", -16.80, dx_s, 1.25, 3.60, 1.05, round_arch=False, panes_x=2, panes_z=3)

    # Wide 4-step white granite entry stairs + flanking granite planter curbs + left retaining terrace (20012!)
    b.add_box(-4.80, 4.80, -21.20, -19.00, z_found, -0.58, "granite_dark", 2.2)
    for st in range(4):
        sy0 = -19.00 - (st + 1) * 0.48
        sz1 = 0.24 - st * 0.16
        b.add_box(-4.35, 4.35, sy0, -19.00, -0.58, sz1, "granite", 1.8)
    for pl_x in (-4.85, 4.85):
        b.add_box(pl_x - 0.55, pl_x + 0.55, -20.85, -19.35, -0.58, 0.44, "granite", 1.6)
    # Left (West) retaining terrace wall & slotted brick/stone parapet railing (20012_left & pop10!)
    b.add_box(-14.20, -5.20, -19.40, -15.00, z_found, -1.80, "granite_dark", 2.2)
    b.add_box(-14.20, -5.20, -19.40, -15.00, -1.80, 0.05, "granite", 1.8)
    # Slotted brick-pier parapet wall along front & west edge of left terrace
    for k_bal in range(18):
        bx_bal = -14.08 + k_bal * 0.48
        b.add_box(bx_bal, bx_bal + 0.28, -19.40, -19.00, 0.05, 0.78, "plinth_brick", 1.25)
    b.add_box(-14.26, -5.14, -19.46, -18.92, 0.78, 0.94, "granite", 1.8)
    for k_bal in range(9):
        by_bal = -19.00 + k_bal * 0.44
        b.add_box(-14.20, -13.80, by_bal, by_bal + 0.26, 0.05, 0.78, "plinth_brick", 1.25)
    b.add_box(-14.26, -13.72, -19.46, -15.00, 0.78, 0.94, "granite", 1.8)

    # ── 4. South Main Wings (6 bays each, 3+3) & End Pavilions (3 bays each w/ 2F Arches) ──
    west_wing_xs = (-19.20, -16.95, -14.70, -11.90, -9.65, -7.40)
    east_wing_xs = (7.40, 9.65, 11.90, 14.70, 16.95, 19.20)
    for wx in west_wing_xs + east_wing_xs:
        _add_op_window("S", -15.00, wx, 1.50, 4.02, 1.22, round_arch=False, panes_x=3, panes_z=4)
        _add_op_window("S", -15.00, wx, 5.55, 8.10, 1.22, round_arch=False, panes_x=3, panes_z=4)
        # Subtle recessed brick spandrel frame between 1F & 2F (clearly visible in 20012_vert_wing!)
        b.add_box(wx - 0.66, wx + 0.66, -15.10, -14.98, 4.24, 4.40, "red_brick", 1.35)
        b.add_box(wx - 0.66, wx + 0.66, -15.10, -14.98, 5.14, 5.30, "red_brick", 1.35)

    # Subtle vertical brick pilasters between bays on South wings (20012_left & pop10!)
    for px_pil in (-18.08, -15.82, -13.30, -10.78, -8.52, 8.52, 10.78, 13.30, 15.82, 18.08):
        b.add_box(px_pil - 0.18, px_pil + 0.18, -15.09, -14.98, z_belt1, z_brick_top, "red_brick", 1.35)

    # Vertical dark rainwater downspouts on South facade (20012_left & 20012_right)
    for dx_pipe in (-20.48, -13.30, -6.22, 6.22, 13.30, 20.48):
        b.add_cylinder(dx_pipe, -15.18, -0.30, z_eave - 0.10, 0.055, 0.055, 8, "copper_trim")
        b.add_box(dx_pipe - 0.10, dx_pipe + 0.10, -15.24, -15.06, z_brick_top - 0.28, z_brick_top - 0.04, "copper_trim", 1.0)

    # Semi-basement arched openings under left (West) wing lower slope (visible in 20012_left!)
    for bx in (-19.20, -16.95):
        _add_op_window("S", -15.00, bx, -0.95, 0.72, 1.10, round_arch=True, panes_x=2, panes_z=2, sill_mk="granite_dark", surround_mk="plinth_brick")

    # West & East End Pavilions: 3 bays each — 2F semicircular arched windows + 1F rectangular windows
    for wx in (-25.55, -23.75, -21.95, 21.95, 23.75, 25.55):
        _add_op_window("S", -15.22, wx, 1.50, 4.02, 1.12, round_arch=False, panes_x=3, panes_z=4)
        _add_op_window("S", -15.22, wx, 5.55, 8.15, 1.12, round_arch=True, panes_x=3, panes_z=3)

    # ── 5. East Flank Facade (X=+27.00, Y=-15..+15, verified on 1926 & 1928 SE photos!) ──
    east_ys = (-12.60, -9.80, -6.80, -1.60, -0.25, 2.40, 3.75, 6.40, 7.75, 10.40, 11.75, 13.70)
    for wy in east_ys:
        w_e = 1.08 if wy < -4.0 or wy > 13.0 else 0.96
        _add_op_window("E", 27.00, wy, 1.48, 3.92, w_e, round_arch=False, panes_x=2, panes_z=4)
        _add_op_window("E", 27.00, wy, 5.55, 7.95, w_e, round_arch=False, panes_x=2, panes_z=4)

    # ── 6. West Flank & North Rear Courtyard Walls (plan-only basic fenestration; no close-up photo) ──
    for wy in (-12.2, -8.8, -5.4, -1.5, 2.5, 6.5, 10.5, 13.5):
        _add_op_window("W", -27.00, wy, 1.48, 3.92, 1.12, round_arch=False, panes_x=2, panes_z=4)
        _add_op_window("W", -27.00, wy, 5.55, 7.95, 1.12, round_arch=False, panes_x=2, panes_z=4)
    for wx in (-24.5, -21.2, -18.0, 18.0, 21.2, 24.5):
        _add_op_window("N", 15.00, wx, 1.48, 3.92, 1.10, round_arch=False, panes_x=2, panes_z=4)
        _add_op_window("N", 15.00, wx, 5.55, 7.95, 1.10, round_arch=False, panes_x=2, panes_z=4)
    for wx in (-4.8, -1.6, 1.6, 4.8):
        _add_op_window("N", 11.00, wx, 1.48, 3.92, 1.10, round_arch=False, panes_x=2, panes_z=4)
        _add_op_window("N", 11.00, wx, 5.55, 7.95, 1.10, round_arch=False, panes_x=2, panes_z=4)
    for wy in (1.5, 5.5, 9.5, 12.8):
        _add_op_window("E", -15.50, wy, 1.48, 3.92, 1.10, round_arch=False, panes_x=2, panes_z=4)
        _add_op_window("E", -15.50, wy, 5.55, 7.95, 1.10, round_arch=False, panes_x=2, panes_z=4)
        _add_op_window("W", 15.50, wy, 1.48, 3.92, 1.10, round_arch=False, panes_x=2, panes_z=4)
        _add_op_window("W", 15.50, wy, 5.55, 7.95, 1.10, round_arch=False, panes_x=2, panes_z=4)
    for wx in (-13.0, -9.8, 9.8, 13.0):
        _add_op_window("N", -1.50, wx, 1.48, 3.92, 1.10, round_arch=False, panes_x=2, panes_z=4)
        _add_op_window("N", -1.50, wx, 5.55, 7.95, 1.10, round_arch=False, panes_x=2, panes_z=4)

    # ── 7. Unified Continuous Ш-Plan Hipped Roofs (seamless L/U junctions, zero coplanar overlaps!) ──
    ov = 0.55
    ze = z_eave - 0.02
    zr = z_ridge
    us = 3.2

    # Key eave & ridge vertices
    SW = (-27.00 - ov, -15.00 - ov, ze)
    SE = (27.00 + ov, -15.00 - ov, ze)
    NE = (27.00 + ov, 15.00 + ov, ze)
    NW = (-27.00 - ov, 15.00 + ov, ze)
    W_in_N = (-15.50 + ov, 15.00 + ov, ze)
    W_in_S = (-15.50 + ov, -1.50 + ov, ze)
    E_in_N = (15.50 - ov, 15.00 + ov, ze)
    E_in_S = (15.50 - ov, -1.50 + ov, ze)

    RL = (-21.25, -8.25, zr)   # SW corner ridge junction
    RR = (21.25, -8.25, zr)    # SE corner ridge junction
    RW_N = (-21.25, 9.25, zr)  # West wing north ridge end
    RE_N = (21.25, 9.25, zr)   # East wing north ridge end

    # Main continuous South slope
    b.add_quad_uv(SW, SE, RR, RL, "slate_roof", (0, 0), (55 / us, 0), (49 / us, 2.2), (6 / us, 2.2))
    # Main continuous East outer slope (SE -> NE)
    b.add_quad_uv(SE, NE, RE_N, RR, "slate_roof", (0, 0), (31 / us, 0), (25 / us, 2.2), (6 / us, 2.2))
    # Main continuous West outer slope (NW -> SW)
    b.add_quad_uv(NW, SW, RL, RW_N, "slate_roof", (0, 0), (31 / us, 0), (25 / us, 2.2), (6 / us, 2.2))
    # North hip triangles of West & East rear wings
    b.add_tri_uv(W_in_N, NW, RW_N, "slate_roof", (0, 0), (12.6 / us, 0), (6.3 / us, 2.2))
    b.add_tri_uv(NE, E_in_N, RE_N, "slate_roof", (0, 0), (12.6 / us, 0), (6.3 / us, 2.2))
    # Inner courtyard slopes of West wing, East wing, and South bar North side
    b.add_quad_uv(W_in_S, W_in_N, RW_N, RL, "slate_roof", (0, 0), (16.5 / us, 0), (17.5 / us, 2.2), (0, 2.2))
    b.add_quad_uv(E_in_N, E_in_S, RR, RE_N, "slate_roof", (0, 0), (16.5 / us, 0), (17.5 / us, 2.2), (0, 2.2))
    b.add_quad_uv(E_in_S, W_in_S, RL, RR, "slate_roof", (0, 0), (30 / us, 0), (36 / us, 2.2), (6 / us, 2.2))

    # Ridge cap beams (copper_trim)
    b.add_box(RL[0] - 0.14, RR[0] + 0.14, -8.39, -8.11, zr - 0.06, zr + 0.16, "copper_trim", 1.4)
    b.add_box(RL[0] - 0.14, RL[0] + 0.14, RL[1] - 0.14, RW_N[1] + 0.14, zr - 0.06, zr + 0.16, "copper_trim", 1.4)
    b.add_box(RR[0] - 0.14, RR[0] + 0.14, RR[1] - 0.14, RE_N[1] + 0.14, zr - 0.06, zr + 0.16, "copper_trim", 1.4)

    # Center Rear Wing Hipped Roof (X [-7.20..+7.20], Y [-8.25..+11.00], joins cleanly at Z=13.65)
    b.add_hip_roof(-7.20, 7.20, -8.25, 11.00, ze, zr - 0.05, "slate_roof", "copper_trim", overhang=ov, u_scale=us)

    # ── 8. Center Pavilion 2-Stage Mansard + Upper Hipped Roof (exact 20012_center!) ──
    # Stage 1: Steep lower mansard skirt (Z = 10.46 .. 12.15)
    m_x0, m_x1, m_y0, m_y1 = -6.65, 6.65, -17.35, -6.20
    c_x0, c_x1, c_y0, c_y1 = -5.75, 5.75, -16.45, -7.10
    t_x0, t_x1, t_y0, t_y1 = -1.15, 1.15, -11.50, -9.20

    MSW, MSE, MNE, MNW = (m_x0, m_y0, z_pav_eave - 0.02), (m_x1, m_y0, z_pav_eave - 0.02), (m_x1, m_y1, z_pav_eave - 0.02), (m_x0, m_y1, z_pav_eave - 0.02)
    CSW, CSE, CNE, CNW = (c_x0, c_y0, z_pav_curb), (c_x1, c_y0, z_pav_curb), (c_x1, c_y1, z_pav_curb), (c_x0, c_y1, z_pav_curb)
    TSW, TSE, TNE, TNW = (t_x0, t_y0, z_pav_top), (t_x1, t_y0, z_pav_top), (t_x1, t_y1, z_pav_top), (t_x0, t_y1, z_pav_top)

    # Lower mansard 4 slopes
    b.add_quad_uv(MSW, MSE, CSE, CSW, "slate_roof", (0, 0), (4.2, 0), (3.8, 0.8), (0.4, 0.8))
    b.add_quad_uv(MSE, MNE, CNE, CSE, "slate_roof", (0, 0), (4.2, 0), (3.8, 0.8), (0.4, 0.8))
    b.add_quad_uv(MNE, MNW, CNW, CNE, "slate_roof", (0, 0), (4.2, 0), (3.8, 0.8), (0.4, 0.8))
    b.add_quad_uv(MNW, MSW, CSW, CNW, "slate_roof", (0, 0), (4.2, 0), (3.8, 0.8), (0.4, 0.8))

    # Perimeter mansard curb molding strips (split around center eyebrow dormer X in [-2.35..+2.35])
    b.add_box(c_x0 - 0.14, -2.35, c_y0 - 0.16, c_y0 + 0.12, z_pav_curb - 0.08, z_pav_curb + 0.10, "copper_trim", 1.2)
    b.add_box(2.35, c_x1 + 0.14, c_y0 - 0.16, c_y0 + 0.12, z_pav_curb - 0.08, z_pav_curb + 0.10, "copper_trim", 1.2)
    b.add_box(c_x0 - 0.16, c_x0 + 0.10, c_y0 - 0.14, c_y1 + 0.14, z_pav_curb - 0.08, z_pav_curb + 0.10, "copper_trim", 1.2)
    b.add_box(c_x1 - 0.10, c_x1 + 0.16, c_y0 - 0.14, c_y1 + 0.14, z_pav_curb - 0.08, z_pav_curb + 0.10, "copper_trim", 1.2)

    # Upper hipped pyramid 4 slopes
    b.add_quad_uv(CSW, CSE, TSE, TSW, "slate_roof", (0, 0), (3.8, 0), (2.5, 2.0), (1.3, 2.0))
    b.add_quad_uv(CSE, CNE, TNE, TSE, "slate_roof", (0, 0), (3.8, 0), (2.5, 2.0), (1.3, 2.0))
    b.add_quad_uv(CNE, CNW, TNW, TNE, "slate_roof", (0, 0), (3.8, 0), (2.5, 2.0), (1.3, 2.0))
    b.add_quad_uv(CNW, CSW, TSW, TNW, "slate_roof", (0, 0), (3.8, 0), (2.5, 2.0), (1.3, 2.0))

    # Truncated roof deck cap + low crest ventilator + finial (copper_trim only, no slate top under it!)
    b.add_box(t_x0 - 0.12, t_x1 + 0.12, t_y0 - 0.12, t_y1 + 0.12, z_pav_top - 0.06, z_pav_top + 0.22, "copper_trim", 1.4)
    b.add_box(-0.78, 0.78, -10.48, -9.52, z_pav_top + 0.22, z_pav_top + 0.56, "copper_trim", 1.2)
    b.add_cylinder(0.0, -10.00, z_pav_top + 0.56, z_pav_top + 1.35, 0.045, 0.015, 6, "copper_trim")

    # ── 9. Seven Curved Eyebrow Dormers (눈썹 지붕창 7개) + Left Roof Flue ──
    def south_wing_y_at_z(z):
        frac = (z - ze) / max(1e-4, zr - ze)
        return (-15.00 - ov) + (15.00 + ov - 8.25) * frac

    def east_wing_x_at_z(z):
        frac = (z - ze) / max(1e-4, zr - ze)
        return (27.00 + ov) - (27.00 + ov - 21.25) * frac

    def pav_upper_y_at_z(z):
        frac = (z - z_pav_curb) / max(1e-4, z_pav_top - z_pav_curb)
        return c_y0 + (t_y0 - c_y0) * frac

    # 1) Center Pavilion Large Eyebrow Dormer (wide 4.80m x 1.05m arch on mansard curb Z=12.12)
    _add_eyebrow_dormer("S", 0.00, z_pav_curb - 0.03, 4.80, 1.05, pav_upper_y_at_z, depth_back=2.4, n_panes=3)
    # 2-3) South-West Wing Eyebrow Dormers (2, wide 3.45m x 0.86m)
    for dx_d in (-17.20, -10.40):
        _add_eyebrow_dormer("S", dx_d, 10.68, 3.45, 0.86, south_wing_y_at_z, depth_back=2.1, n_panes=3)
    # 4-5) South-East Wing Eyebrow Dormers (2, wide 3.45m x 0.86m)
    for dx_d in (10.40, 17.20):
        _add_eyebrow_dormer("S", dx_d, 10.68, 3.45, 0.86, south_wing_y_at_z, depth_back=2.1, n_panes=3)
    # 6-7) East Flank Wing Eyebrow Dormers (2, observed in 1926 & 1928 SE panoramas!)
    for dy_d in (-1.20, 7.80):
        _add_eyebrow_dormer("E", dy_d, 10.68, 3.45, 0.86, east_wing_x_at_z, depth_back=2.1, n_panes=3)

    # Small left brick chimney flue visible behind SW hip slope in 20012_left & shisei
    b.add_box(-19.55, -18.85, -6.95, -6.25, 12.20, 14.90, "red_brick", 1.2)
    b.add_box(-19.65, -18.75, -7.05, -6.15, 14.90, 15.10, "granite", 1.4)

    # ── 10. Low 1-Story Brick Connecting Corridor (East Wing North -> annex_west, 1924 plan + 1926/1928 photos) ──
    # Local X [+18.50 .. +23.20] (4.70m wide), Y [+15.00 .. +38.50] (stops ~1.5m south of annex_west Z=+4.0)
    cx0, cx1, cy0, cy1 = 18.50, 23.20, 15.00, 38.50
    cz_brick, cz_corn, cz_eave, cz_ridge = 5.85, 6.08, 6.24, 7.25
    b.add_box(cx0 - 0.16, cx1 + 0.16, cy0, cy1 + 0.16, z_found, z_plinth0, "granite_dark", 2.2)
    b.add_box(cx0 - 0.08, cx1 + 0.08, cy0, cy1 + 0.08, z_plinth0, z_plinth1, "plinth_brick", 1.25)
    b.add_box(cx0 - 0.12, cx1 + 0.12, cy0, cy1 + 0.12, z_plinth1, z_belt1, "granite", 1.8)
    b.add_box(cx0, cx1, cy0, cy1, z_belt1, cz_brick, "red_brick", 1.35)
    b.add_box(cx0 - 0.18, cx1 + 0.18, cy0, cy1 + 0.18, cz_brick, cz_corn, "granite", 1.8)
    b.add_box(cx0 - 0.24, cx1 + 0.24, cy0, cy1 + 0.24, cz_corn, cz_eave, "copper_trim", 1.6)
    b.add_hip_roof(cx0, cx1, cy0 - 0.3, cy1, cz_eave - 0.02, cz_ridge, "slate_roof", "copper_trim", overhang=0.38, u_scale=2.8)
    # Simple rhythmic corridor windows (plan-based; detailed openings not readable in distant 1926/1928 photos)
    for cy_w in (18.0, 21.5, 25.0, 28.5, 32.0, 35.5):
        _add_op_window("E", cx1, cy_w, 2.20, 4.95, 1.15, round_arch=False, panes_x=2, panes_z=3)
        _add_op_window("W", cx0, cy_w, 2.20, 4.95, 1.15, round_arch=False, panes_x=2, panes_z=3)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-16.0, -64.0, 14.0), cam_target=(0.0, -6.0, 6.5), lens=32.0, sun_rot=(48, 12, -32), ground_size=140.0)
    return save_export_render("outpatient_1924", root, [obj], render_name="outpatient_1924_hero")


def build_artists_house_1931():
    """
    1931 Former Keijo Imperial Univ. Headquarters / Artist's House (예술가의 집, w750371347):
      center in buildings.json = [351.75, -166.41], W = 50.17m, D = 19.52m, groundY = 35.43
      Exact U/T-plan aligned to OSM polygon (South wings projecting toward Marronnier Park):
        - Main corpus: X [-25.4 .. +24.3], Y [-5.2 .. +4.8]
        - South-West & South-East projecting wings: X [-25.4..-15.6] and [+17.8..+24.3], Y [-11.3..-5.0]
        - North-Center rear projecting auditorium/stair wing: X [-11.0..+9.2], Y [+4.8..+8.0]
      Iconic 1931 red-brick stripped-classical / Art Deco academic headquarters!
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Artists_House_1931")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new("ArtistsHouse1931_Root", None)
    root.empty_display_type = "ARROWS"
    col_root.objects.link(root)

    b = ArchMeshBuilder("ArtistsHouse_01_Main", mats)
    top_z = 8.40

    blocks = [
        (-25.40, 24.30, -5.20, 4.80),    # Main East-West block
        (-25.40, -15.60, -11.30, -4.90), # SW projecting wing
        (17.80, 24.30, -10.20, -4.90),   # SE projecting wing
        (-10.80, 9.20, 4.60, 8.00),      # North rear center block
    ]
    for (x0, x1, y0, y1) in blocks:
        b.add_box(x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, -3.20, -0.02, "granite_dark", 2.0)
        b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, -0.04, 0.92, "granite", 1.8)
        b.add_box(x0, x1, y0, y1, 0.90, top_z, "red_brick", 1.4)
        # Clean modernist-classical horizontal granite belt & bold stepped parapet cornice
        b.add_box(x0 - 0.14, x1 + 0.14, y0 - 0.14, y1 + 0.14, 4.42, 4.68, "granite", 1.8)
        b.add_box(x0 - 0.24, x1 + 0.24, y0 - 0.24, y1 + 0.24, top_z - 0.35, top_z, "granite", 1.8)
        b.add_box(x0 - 0.18, x1 + 0.18, y0 - 0.18, y1 + 0.18, top_z, top_z + 0.65, "red_brick", 1.4)
        b.add_box(x0 - 0.24, x1 + 0.24, y0 - 0.24, y1 + 0.24, top_z + 0.65, top_z + 0.86, "granite", 1.8)
        b.add_box(x0 + 0.4, x1 - 0.4, y0 + 0.4, y1 - 0.4, top_z - 0.08, top_z + 0.10, "granite_dark", 3.0)

    # Central Grand Granite Entrance Portico & Attic Parapet (South Front, X in [-6.0 .. +5.5], Y = -5.2 .. -7.4!)
    b.add_box(-5.6, 5.2, -7.25, -5.0, -3.20, 0.85, "granite", 1.8)
    for px in (-5.1, -2.5, 2.1, 4.7):
        b.add_box(px - 0.48, px + 0.48, -7.25, -5.0, 0.85, 4.65, "granite", 1.6)
    b.add_box(-5.8, 5.4, -7.45, -5.0, 4.50, 5.05, "granite", 1.8)
    # Recessed triple arched/rectangular main entrance behind granite colonnade
    for dx in (-2.0, 0.0, 2.0):
        add_window(b, "S", -5.20, dx, 0.90, 3.95, 1.55, arched=False, keystone=False, panes_x=2, panes_z=3, is_door=True, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
    # Elevated central 2F brick pier attic above portico
    b.add_box(-6.0, 5.6, -5.55, -5.0, 4.68, top_z + 1.35, "red_brick", 1.35)
    b.add_box(-6.2, 5.8, -5.75, -4.95, top_z + 1.32, top_z + 1.65, "granite", 1.8)
    for wx in (-3.6, -1.2, 1.2, 3.6):
        add_window(b, "S", -5.55, wx, 5.05, 7.65, 1.45, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")

    # South Courtyard Main Facade Flanking Windows + Vertical Brick Piers
    for wx in (-13.2, -10.5, -7.8, 7.6, 10.5, 13.4, 15.8):
        add_window(b, "S", -5.20, wx, 1.35, 3.95, 1.48, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
        add_window(b, "S", -5.20, wx, 5.05, 7.65, 1.48, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")

    # SW & SE Projecting Wings Front Windows
    for wx in (-23.0, -20.5, -18.0):
        add_window(b, "S", -11.30, wx, 1.35, 3.95, 1.42, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
        add_window(b, "S", -11.30, wx, 5.05, 7.65, 1.42, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
    for wx in (19.6, 22.4):
        add_window(b, "S", -10.20, wx, 1.35, 3.95, 1.42, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
        add_window(b, "S", -10.20, wx, 5.05, 7.65, 1.42, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")

    # North Rear & East/West Side Windows
    for wx in (-22.0, -18.5, -15.0, -12.0, 12.0, 15.5, 19.0, 22.0):
        add_window(b, "N", 4.80, wx, 1.35, 3.95, 1.45, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
        add_window(b, "N", 4.80, wx, 5.05, 7.65, 1.45, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
    for wx in (-8.2, -5.0, -1.8, 1.4, 4.6, 7.2):
        add_window(b, "N", 8.00, wx, 1.35, 3.95, 1.45, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
        add_window(b, "N", 8.00, wx, 5.05, 7.65, 1.45, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
    for wy in (-8.0, -4.5, -1.0, 2.5):
        add_window(b, "W", -25.40, wy, 1.35, 3.95, 1.45, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
        add_window(b, "W", -25.40, wy, 5.05, 7.65, 1.45, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
        add_window(b, "E", 24.30, wy, 1.35, 3.95, 1.45, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")
        add_window(b, "E", 24.30, wy, 5.05, 7.65, 1.45, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="red_brick", trim_mk="granite", sash_mk="sash_dark")

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-26.0, -44.0, 12.0), cam_target=(0.0, 0.0, 4.5), lens=34.0, ground_size=140.0)
    return save_export_render("w750371347", root, [obj], render_name="artists_house_hero")


def build_all():
    return {
        "ward_1908": build_ward_1908(),
        "ward_1908_w": build_ward_1908_west(),
        "iso_1908": _build_ward_body("iso_1908", 40.0, 10.5, 6.20, n_bays_long=14, n_vents=3, has_chimney=True, long_axis="X"),
        "kitchen_1908": _build_ward_body("kitchen_1908", 11.5, 33.0, 5.80, n_bays_long=9, n_vents=0, has_chimney=False, long_axis="Y", monitor_roof=True),
        "outpatient_1924": build_outpatient_1924(),
        "w750371347": build_artists_house_1931(),
    }


if __name__ == "__main__":
    import sys
    if "--only-ward-w" in sys.argv:
        print({"ward_1908_w": build_ward_1908_west()})
    else:
        print(build_all())
