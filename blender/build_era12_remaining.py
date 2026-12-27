#!/usr/bin/env python3
"""
Precision Architectural 3D Models for Remaining Era 1-2 Hospital/School & Heritage Site (6 buildings):
  1. keijo_med_1916_old (1916 경성의학전문학교 남동교사, H-shaped 2-story red-brick hall)
  2. corridor_w (1908 서측 장랑하 — 106.8m glazed covered hospital gallery)
  3. corridor_e (1908 동측 장랑하 — 86.8m glazed covered hospital gallery)
  4. pharm_1908 (1908 대한의원 약국 — 8.5m × 10.6m brick dispensary)
  5. gate_1908 (1908 창건기 전면 부속사 — 36.0m × 10.0m front wing)
  6. ward1_site (대한의원 제1병동 터 보존 유구 — archaeological foundation footprint & stele)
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


def build_keijo_med_1916_old():
    """
    1916 Keijo Medical College (경성의학전문학교 남동교사, H-shaped 2-story red-brick hall):
      Local coords:
        West wing:  X [-34.0 .. -16.0], Y [-37.67 .. +38.33]
        East wing:  X [+16.0 .. +34.0], Y [-37.67 .. +38.33]
        Center bar: X [-16.0 .. +16.0], Y [ -7.67 ..  +6.33]
      gY=49.2, minY=41.0 -> deep -9.6m granite foundation skirt!
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Keijo_Med_1916_Old")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoMed1916_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("KeijoMed1916_01_Main", mats)
    eave_z = 8.15
    ridge_z = 10.80

    wings = [
        (-34.0, -16.0, -37.67, 38.33),  # West wing
        (16.0, 34.0, -37.67, 38.33),    # East wing
        (-16.5, 16.5, -7.67, 6.33),     # Central connecting bridge
    ]
    for (x0, x1, y0, y1) in wings:
        b.add_box(x0 - 0.20, x1 + 0.20, y0 - 0.20, y1 + 0.20, -9.60, -0.02, "granite_dark", 2.4)
        b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, -0.04, 0.85, "plinth_brick", 1.3)
        b.add_box(x0 - 0.18, x1 + 0.18, y0 - 0.18, y1 + 0.18, 0.80, 1.00, "granite", 1.8)
        b.add_box(x0, x1, y0, y1, 0.98, eave_z, "red_brick", 1.45)
        b.add_box(x0 - 0.15, x1 + 0.15, y0 - 0.15, y1 + 0.15, 4.35, 4.65, "granite", 1.8)
        b.add_box(x0 - 0.24, x1 + 0.24, y0 - 0.24, y1 + 0.24, eave_z - 0.28, eave_z, "granite", 1.8)
        b.add_box(x0 - 0.30, x1 + 0.30, y0 - 0.30, y1 + 0.30, eave_z, eave_z + 0.18, "copper_trim", 1.6)

    # Grand Center Bridge South Entrance Portico & Triangular Pediment (facing South -Y courtyard!)
    y_sf = -7.67
    b.add_box(-3.6, 3.6, y_sf - 2.6, y_sf + 0.2, -9.60, 0.72, "granite", 1.8)
    for sx in (-2.9, 2.9):
        b.add_box(sx - 0.65, sx + 0.65, y_sf - 2.4, y_sf + 0.1, 0.70, 4.55, "granite", 1.6)
    b.add_arch_frame(0.0, y_sf - 1.95, 2.25, 1.75, 2.38, 0.90, axis="Y", mat_key="granite", segs=14)
    b.add_box(-3.7, 3.7, y_sf - 2.5, y_sf + 0.1, 4.10, 4.78, "granite", 1.8)
    b.add_prism_xz([(-5.2, eave_z), (5.2, eave_z), (0.0, eave_z + 2.35)], y_sf - 0.35, y_sf + 0.15, "red_brick", 1.35)
    b.add_prism_xz([(-5.5, eave_z + 0.08), (0.0, eave_z + 2.62), (5.5, eave_z + 0.08), (5.0, eave_z - 0.14), (0.0, eave_z + 2.20), (-5.0, eave_z - 0.14)], y_sf - 0.44, y_sf + 0.20, "granite", 1.6)

    # Central bridge windows (South & North)
    for wx in (-12.5, -8.5, -4.5, 4.5, 8.5, 12.5):
        add_window(b, "S", y_sf, wx, 1.35, 3.95, 1.35, arched=True, keystone=True, panes_x=2, panes_z=3)
        add_window(b, "S", y_sf, wx, 5.05, 7.55, 1.35, arched=False, keystone=True, panes_x=2, panes_z=3)
        add_window(b, "N", 6.33, wx, 1.35, 3.95, 1.35, arched=True, keystone=True, panes_x=2, panes_z=3)
        add_window(b, "N", 6.33, wx, 5.05, 7.55, 1.35, arched=False, keystone=True, panes_x=2, panes_z=3)
    for wx in (-1.6, 1.6):
        add_window(b, "S", y_sf, wx, 5.05, 7.55, 1.35, arched=False, keystone=True, panes_x=2, panes_z=3)

    # West & East Long Wings Outer & Courtyard Windows (14 bays along 76m length!)
    for i in range(14):
        wy = -33.5 + 68.0 * (i / 13.0)
        add_window(b, "W", -34.0, wy, 1.35, 3.95, 1.45, arched=True, keystone=True, panes_x=2, panes_z=3)
        add_window(b, "W", -34.0, wy, 5.05, 7.55, 1.45, arched=False, keystone=True, panes_x=2, panes_z=3)
        add_window(b, "E", 34.0, wy, 1.35, 3.95, 1.45, arched=True, keystone=True, panes_x=2, panes_z=3)
        add_window(b, "E", 34.0, wy, 5.05, 7.55, 1.45, arched=False, keystone=True, panes_x=2, panes_z=3)
        if wy < -9.5 or wy > 8.5:
            add_window(b, "E", -16.0, wy, 1.35, 3.95, 1.35, arched=True, keystone=True, panes_x=2, panes_z=3)
            add_window(b, "E", -16.0, wy, 5.05, 7.55, 1.35, arched=False, keystone=True, panes_x=2, panes_z=3)
            add_window(b, "W", 16.0, wy, 1.35, 3.95, 1.35, arched=True, keystone=True, panes_x=2, panes_z=3)
            add_window(b, "W", 16.0, wy, 5.05, 7.55, 1.35, arched=False, keystone=True, panes_x=2, panes_z=3)

    # South & North End Gable Facades of West & East Wings
    for xc in (-25.0, 25.0):
        for face, ey in (("S", -37.67), ("N", 38.33)):
            for dx in (-5.2, -1.7, 1.7, 5.2):
                add_window(b, face, ey, xc + dx, 1.35, 3.95, 1.35, arched=True, keystone=True, panes_x=2, panes_z=3)
                add_window(b, face, ey, xc + dx, 5.05, 7.55, 1.35, arched=False, keystone=True, panes_x=2, panes_z=3)

    # H-Shaped Intersecting Slate Hipped Roofs + Central Roof Cupola
    b.add_hip_roof(-34.0, -16.0, -37.67, 38.33, eave_z + 0.14, ridge_z, "slate_roof", "copper_trim", overhang=0.55)
    b.add_hip_roof(16.0, 34.0, -37.67, 38.33, eave_z + 0.14, ridge_z, "slate_roof", "copper_trim", overhang=0.55)
    b.add_hip_roof(-25.0, 25.0, -7.67, 6.33, eave_z + 0.12, ridge_z - 0.25, "slate_roof", "copper_trim", overhang=0.45)
    # Central ridge lantern cupola
    b.add_box(-1.3, 1.3, -1.9, 0.7, ridge_z - 0.4, ridge_z + 0.9, "copper_trim", 1.2)
    b.add_lathe(0.0, -0.6, ridge_z + 0.88, [(1.15, 0.0), (0.85, 0.45), (0.35, 0.95), (0.08, 1.35)], 8, "copper_trim", False, rot_z=math.pi / 8)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(56.0, -68.0, 26.0), cam_target=(0.0, 0.0, 5.5), lens=34.0, ground_size=180.0)
    return save_export_render("keijo_med_1916_old", root, [obj], render_name="keijo_med_1916_hero")


def build_corridor(cid, length_y):
    """1908 Covered Glazed Hospital Connecting Gallery (장랑하, 4.0m × length_y — 병17 독립 기둥·하견판벽 구조)."""
    from build_era1_1908_support import add_corridor_segment_byung17
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection(f"Corridor_{cid}")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new(f"{cid}_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder(f"{cid}_01_Gallery", mats)
    hx = 2.0
    hy = length_y * 0.5
    add_corridor_segment_byung17(
        b, -hx, hx, -hy, hy,
        axis="Y",
        z_floor=0.72, z_sill=1.60, z_win_top=2.90, z_eave=3.18, z_ridge=4.20,
        pier_depth=-0.80, bay_target=3.60, overhang_side=0.30, overhang_end=0.04,
        gable_ends=(True, True),
    )

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(18.0, -24.0, 9.0), cam_target=(0.0, 0.0, 2.2), lens=36.0)
    return save_export_render(cid, root, [obj], render_name=None)


def build_pharm_1908():
    """1908 Daehan Uiwon Dispensary / Pharmacy (대한의원 약국, 8.5m × 10.6m)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Pharm_1908")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("Pharm1908_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("Pharm1908_01_Hall", mats)
    hx, hy = 4.25, 5.30
    eave_z, ridge_z = 3.85, 5.65
    b.add_box(-hx - 0.14, hx + 0.14, -hy - 0.14, hy + 0.14, -3.20, -0.02, "granite_dark", 1.8)
    b.add_box(-hx - 0.08, hx + 0.08, -hy - 0.08, hy + 0.08, -0.04, 0.72, "plinth_brick", 1.25)
    b.add_box(-hx - 0.12, hx + 0.12, -hy - 0.12, hy + 0.12, 0.68, 0.86, "granite", 1.6)
    b.add_box(-hx, hx, -hy, hy, 0.84, eave_z, "red_brick", 1.35)
    b.add_box(-hx - 0.18, hx + 0.18, -hy - 0.18, hy + 0.18, eave_z - 0.22, eave_z, "granite", 1.6)

    for wy in (-2.6, 0.0, 2.6):
        add_window(b, "W", -hx, wy, 1.22, 3.35, 1.15, arched=True, keystone=True, panes_x=2, panes_z=3)
        add_window(b, "E", hx, wy, 1.22, 3.35, 1.15, arched=True, keystone=True, panes_x=2, panes_z=3)
    for wx in (-1.8, 1.8):
        add_window(b, "S", -hy, wx, 1.22, 3.35, 1.15, arched=True, keystone=True, panes_x=2, panes_z=3)
        add_window(b, "N", hy, wx, 1.22, 3.35, 1.15, arched=True, keystone=True, panes_x=2, panes_z=3)

    b.add_hip_roof(-hx, hx, -hy, hy, eave_z, ridge_z, "slate_roof", "copper_trim", overhang=0.45)
    b.add_cylinder(0.0, 0.0, ridge_z - 0.15, ridge_z + 0.65, 0.34, 0.34, 8, "copper_trim", rot_z=math.pi / 8)
    b.add_lathe(0.0, 0.0, ridge_z + 0.62, [(0.42, 0.0), (0.28, 0.25), (0.06, 0.55)], 8, "copper_trim", False, rot_z=math.pi / 8)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-14.0, -16.0, 7.0), cam_target=(0.0, 0.0, 2.8), lens=36.0)
    return save_export_render("pharm_1908", root, [obj], render_name=None)


def build_gate_1908():
    """1908 Founding Front Administration / Gatehouse Wing (창건 당시 전면 부속사, 36.0m × 10.0m)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Gate_1908")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("Gate1908_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("Gate1908_01_Hall", mats)
    hx, hy = 18.0, 5.0
    eave_z, ridge_z = 3.75, 5.65
    b.add_box(-hx - 0.16, hx + 0.16, -hy - 0.16, hy + 0.16, -3.60, -0.02, "granite_dark", 2.0)
    b.add_box(-hx - 0.10, hx + 0.10, -hy - 0.10, hy + 0.10, -0.04, 0.72, "plinth_brick", 1.25)
    b.add_box(-hx - 0.14, hx + 0.14, -hy - 0.14, hy + 0.14, 0.68, 0.86, "granite", 1.8)
    b.add_box(-hx, hx, -hy, hy, 0.84, eave_z, "red_brick", 1.35)
    b.add_box(-hx - 0.20, hx + 0.20, -hy - 0.20, hy + 0.20, eave_z - 0.24, eave_z, "granite", 1.8)

    # Central projecting entrance pavilion + triangular gable
    b.add_box(-3.6, 3.6, -hy - 0.65, -hy + 0.2, 0.84, eave_z + 0.35, "red_brick", 1.35)
    b.add_prism_xz([(-3.8, eave_z + 0.25), (3.8, eave_z + 0.25), (0.0, ridge_z + 0.35)], -hy - 0.75, -hy + 0.15, "granite", 1.6)
    add_window(b, "S", -hy - 0.65, 0.0, 0.86, 3.40, 1.85, arched=True, keystone=True, panes_x=2, panes_z=3, is_door=True)

    for wx in (-15.0, -12.0, -9.0, -6.0, 6.0, 9.0, 12.0, 15.0):
        add_window(b, "S", -hy, wx, 1.20, 3.28, 1.18, arched=True, keystone=True, panes_x=2, panes_z=3)
        add_window(b, "N", hy, wx, 1.20, 3.28, 1.18, arched=True, keystone=True, panes_x=2, panes_z=3)
    for wx in (-2.0, 2.0):
        add_window(b, "N", hy, wx, 1.20, 3.28, 1.18, arched=True, keystone=True, panes_x=2, panes_z=3)
    for face, ex in (("W", -hx), ("E", hx)):
        for wy in (-2.2, 2.2):
            add_window(b, face, ex, wy, 1.20, 3.28, 1.15, arched=True, keystone=True, panes_x=2, panes_z=3)

    b.add_hip_roof(-hx, hx, -hy, hy, eave_z, ridge_z, "slate_roof", "copper_trim", overhang=0.48)
    for vx in (-11.0, 11.0):
        b.add_cylinder(vx, 0.0, ridge_z - 0.15, ridge_z + 0.55, 0.34, 0.34, 8, "copper_trim", rot_z=math.pi / 8)
        b.add_lathe(vx, 0.0, ridge_z + 0.52, [(0.42, 0.0), (0.26, 0.25), (0.05, 0.52)], 8, "copper_trim", False, rot_z=math.pi / 8)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-22.0, -28.0, 9.0), cam_target=(0.0, 0.0, 2.8), lens=34.0)
    return save_export_render("gate_1908", root, [obj], render_name=None)


def build_ward1_site():
    """
    Preserved Archaeological Monument of Daehan Uiwon Ward No. 1 Site (대한의원 제1병동 터, 29.0m × 16.0m):
      Granite perimeter plaza curb, exposed historic red-brick foundation footing outline,
      interior partition footing traces, and granite commemorative stele pedestal!
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Ward1_Heritage_Site")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("Ward1Site_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("Ward1Site_01_Monument", mats)
    # Deep hillside retaining base & dressed granite memorial plaza slab
    b.add_box(-14.5, 14.5, -8.0, 8.0, -3.40, 0.0, "granite_dark", 2.2)
    b.add_box(-14.5, 14.5, -8.0, 8.0, -0.02, 0.24, "granite", 2.0)
    # Low perimeter granite curb framing the memorial site
    for sy in (-7.85, 7.85):
        b.add_box(-14.5, 14.5, sy - 0.22, sy + 0.22, 0.22, 0.44, "granite", 1.5)
    for sx in (-14.35, 14.35):
        b.add_box(sx - 0.22, sx + 0.22, -8.0, 8.0, 0.22, 0.44, "granite", 1.5)

    # Exposed archaeological 1908 red-brick ward foundation footing walls (26m × 9.6m outline + room dividers!)
    for sy in (-4.8, 4.8):
        b.add_box(-13.0, 13.0, sy - 0.34, sy + 0.34, 0.22, 0.68, "plinth_brick", 1.2)
        b.add_box(-13.05, 13.05, sy - 0.38, sy + 0.38, 0.66, 0.78, "granite", 1.4)
    for sx in (-13.0, -6.5, 0.0, 6.5, 13.0):
        b.add_box(sx - 0.32, sx + 0.32, -4.8, 4.8, 0.22, 0.66, "plinth_brick", 1.2)
        b.add_box(sx - 0.36, sx + 0.36, -4.8, 4.8, 0.64, 0.76, "granite", 1.4)

    # Commemorative granite stele & bronze explanatory plaque lectern at South front center
    b.add_box(-1.1, 1.1, -6.9, -5.7, 0.24, 0.56, "granite", 1.4)
    b.add_box(-0.65, 0.65, -6.55, -6.05, 0.56, 2.05, "granite", 1.4)
    b.add_box(-0.48, 0.48, -6.60, -6.52, 0.85, 1.80, "copper_trim", 1.0)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-16.0, -20.0, 9.0), cam_target=(0.0, 0.0, 0.5), lens=36.0)
    return save_export_render("ward1_site", root, [obj], render_name=None)


def build_all():
    return {
        "keijo_med_1916_old": build_keijo_med_1916_old(),
        "corridor_w": build_corridor("corridor_w", 106.8),
        "corridor_e": build_corridor("corridor_e", 86.8),
        "pharm_1908": build_pharm_1908(),
        "gate_1908": build_gate_1908(),
        "ward1_site": build_ward1_site(),
    }


if __name__ == "__main__":
    print(build_all())
