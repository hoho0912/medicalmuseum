#!/usr/bin/env python3
"""
Precision Architectural 3D Models for Changgyeonggung Royal Gates & Yeonghuijeon Shrine
using authentic dry matte earthenware clay Giwa PBR (metallic=0.0, roughness=0.95):
  1. w380863258 (창경궁 홍화문, 국보 제384호 — 2층 중층 팔작지붕 정문)
  2. w613371838 (창경궁 선인문 — 3칸 단층 팔작지붕 동문)
  3. yonghuijeon_main (영희전 — 2단 화강석 월대·7칸 팔작지붕 왕실 어진전)
"""
import math
import os
import sys
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arch_lib import (
    ArchMeshBuilder,
    build_shared_materials,
    clear_scene,
    ensure_collection,
    save_export_render,
    setup_studio,
)


def build_honghwamun():
    """
    Changgyeonggung Honghwamun Gate (창경궁 홍화문, 국보 제384호):
      center in buildings.json = [-226.25, -46.29], groundY = 32.71, minY = 29.08
      Oriented rot_z = -0.092 rad (-5.3°), long axis Y (~17.6m), depth X (~9.4m), facing East (+X)!
      2-story Joseon Royal Palace Main Gate (중층 팔작지붕) w/ dry matte clay giwa!
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Changgyeong_Honghwamun")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new("Honghwamun_Root", None)
    root.empty_display_type = "ARROWS"
    root.rotation_euler = (0.0, 0.0, -0.092)
    col_root.objects.link(root)

    b = ArchMeshBuilder("Honghwamun_01_Gate", mats)

    # 1. Dressed Granite Stylobate Platform (기단, X [-4.9..+4.9], Y [-9.0..+9.0], Z -4.50..+0.68m)
    b.add_box(-5.1, 5.1, -9.2, 9.2, -4.50, 0.0, "granite_dark", 2.0)
    b.add_box(-4.9, 4.9, -9.0, 9.0, -0.02, 0.68, "granite", 1.8)
    # Central stone carriageway ramps on East & West approaches
    for sx in (-1, 1):
        b.add_box(sx * 4.85, sx * 6.20, -4.4, 4.4, -0.25, 0.42, "granite", 1.8)

    # 2. Ground Floor (1F, Z = 0.68 .. 4.35m): 3 Grand Crimson Gateways + Flanking Wall Bays
    col_ys_1f = [-7.2, -4.4, -1.55, 1.55, 4.4, 7.2]
    col_xs_1f = [-3.4, 0.0, 3.4]
    z1_top = 4.35
    for cx in col_xs_1f:
        for cy in col_ys_1f:
            b.add_cylinder(cx, cy, 0.65, 0.96, 0.38, 0.30, 12, "granite")
            b.add_cylinder(cx, cy, 0.94, z1_top, 0.25, 0.22, 14, "wood_crimson", smooth=True)

    # 3 Pairs of Tall Crimson Royal Gate Doors (중문 + 좌우 협문) along X=0
    for (y0, y1, h_add) in ((-4.25, -1.70, 0.0), (-1.40, 1.40, 0.22), (1.70, 4.25, 0.0)):
        b.add_box(-0.14, 0.14, y0, y1, 0.68, 3.65 + h_add, "wood_crimson", 1.2)
        ym = (y0 + y1) * 0.5
        b.add_box(-0.18, 0.18, ym - 0.08, ym + 0.08, 0.68, 3.85 + h_add, "wood_crimson", 1.0)
        # Decorative metal door studs / cross rails
        for rz in (1.15, 2.25, 3.35):
            b.add_box(-0.17, 0.17, y0, y1, rz, rz + 0.12, "copper_trim", 1.0)

    # Flanking North & South enclosed masonry/plaster walls (Y in [-7.2..-4.4] & [+4.4..+7.2])
    for (y0, y1) in ((-7.2, -4.4), (4.4, 7.2)):
        b.add_box(-3.2, 3.2, y0, y1, 0.68, 2.25, "granite", 1.6)
        b.add_box(-3.1, 3.1, y0 + 0.12, y1 - 0.12, 2.25, z1_top - 0.15, "hanok_plaster", 1.6)

    # 1F Dancheong Lintels, Multi-Brackets (다포) & Projecting Rafters (서까래)
    for cx in (-3.4, 3.4):
        b.add_box(cx - 0.22, cx + 0.22, -7.6, 7.6, z1_top - 0.10, z1_top + 0.34, "dancheong_green", 1.2)
        b.add_box(cx - 0.32, cx + 0.32, -7.8, 7.8, z1_top + 0.32, z1_top + 0.56, "dancheong_gold", 1.2)
    # 1F Lower Concave Matte Clay Giwa Eave Skirt (하층 처마, Z = 4.55 .. 6.25m)
    b.add_paljak_giwa_roof(-3.7, 3.7, -7.6, 7.6, 4.62, 6.45, overhang=1.65, long_axis="Y", add_ribs=True)

    # 3. Upper Pavilion Floor (2F 문루, Z = 5.65 .. 8.35m): Set back cleanly above 1F roof!
    col_ys_2f = [-6.2, -3.1, 0.0, 3.1, 6.2]
    col_xs_2f = [-2.55, 2.55]
    z2_bot, z2_top = 5.65, 8.25
    b.add_box(-2.95, 2.95, -6.65, 6.65, z2_bot - 0.25, z2_bot + 0.18, "wood_crimson", 1.4)
    for cx in col_xs_2f:
        for cy in col_ys_2f:
            b.add_cylinder(cx, cy, z2_bot + 0.15, z2_top, 0.20, 0.18, 12, "wood_crimson", smooth=True)
    # 2F Recessed Timber Lattice Pavilion Wall & Open Perimeter Balustrade (계자난간)
    b.add_box(-2.35, 2.35, -6.05, 6.05, z2_bot + 0.18, z2_top - 0.10, "wood_crimson", 1.4)
    # Pale changhoji upper lattice windows on 2F pavilion
    for sy in (-4.65, -1.55, 1.55, 4.65):
        b.add_box(-2.42, 2.42, sy - 1.05, sy + 1.05, z2_bot + 0.95, z2_top - 0.45, "hanok_plaster", 1.4)
    # Balustrade railing around all 4 sides of 2F pavilion
    for sx in (-2.90, 2.90):
        b.add_box(sx - 0.08, sx + 0.08, -6.60, 6.60, z2_bot + 0.68, z2_bot + 0.80, "wood_crimson", 1.0)
    for sy in (-6.60, 6.60):
        b.add_box(-2.90, 2.90, sy - 0.08, sy + 0.08, z2_bot + 0.68, z2_bot + 0.80, "wood_crimson", 1.0)
    # 2F Dancheong Multi-Bracket Eaves (다포 공포)
    b.add_box(-2.85, 2.85, -6.55, 6.55, z2_top - 0.08, z2_top + 0.36, "dancheong_green", 1.2)
    b.add_box(-3.05, 3.05, -6.75, 6.75, z2_top + 0.34, z2_top + 0.60, "dancheong_gold", 1.2)

    # 4. Grand Upper Concave Matte Clay Paljak Giwa Roof (상층 팔작지붕, Z = 8.65 .. 11.45m!)
    b.add_paljak_giwa_roof(-2.9, 2.9, -6.6, 6.6, 8.65, 11.45, overhang=1.75, long_axis="Y", add_ribs=True)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(19.0, -17.0, 8.5), cam_target=(0.0, 0.0, 5.5), lens=36.0, sun_rot=(46, 12, 42))
    return save_export_render("w380863258", root, [obj], render_name="honghwamun_hero")


def build_seoninmun():
    """
    Changgyeonggung Seoninmun Gate (창경궁 선인문, w613371838):
      center in buildings.json = [-195.0, 69.39], W = 8.62m, D = 11.50m, h = 9.81m
      3-kan single-story royal east palace gate on high granite stylobate w/ matte clay Paljak roof!
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Changgyeong_Seoninmun")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new("Seoninmun_Root", None)
    root.empty_display_type = "ARROWS"
    root.rotation_euler = (0.0, 0.0, -0.08)
    col_root.objects.link(root)

    b = ArchMeshBuilder("Seoninmun_01_Gate", mats)
    # Granite stylobate + slope skirt
    b.add_box(-4.2, 4.2, -5.8, 5.8, -3.20, 0.0, "granite_dark", 1.8)
    b.add_box(-4.0, 4.0, -5.6, 5.6, -0.02, 0.85, "granite", 1.6)
    # 3-kan crimson colonnade
    col_ys = [-4.6, -1.55, 1.55, 4.6]
    z_top = 4.65
    for cx in (-2.75, 0.0, 2.75):
        for cy in col_ys:
            b.add_cylinder(cx, cy, 0.82, 1.12, 0.34, 0.27, 12, "granite")
            b.add_cylinder(cx, cy, 1.10, z_top, 0.22, 0.20, 12, "wood_crimson", smooth=True)
    # 3 pairs of crimson palace doors
    for (y0, y1) in ((-4.45, -1.70), (-1.40, 1.40), (1.70, 4.45)):
        b.add_box(-0.12, 0.12, y0, y1, 0.85, 3.85, "wood_crimson", 1.2)
    # North & South ochre plaster walls
    for sy in (-4.6, 4.6):
        b.add_box(-2.65, 2.65, sy - 0.14, sy + 0.14, 0.85, z_top - 0.10, "hanok_plaster", 1.6)
        for rz in (0.85, 2.40, z_top - 0.15):
            b.add_box(-2.85, 2.85, sy - 0.18, sy + 0.18, rz, rz + 0.16, "wood_crimson", 1.2)
    # Dancheong eaves & matte clay Paljak giwa roof up to ~7.85m
    b.add_box(-3.0, 3.0, -4.9, 4.9, z_top - 0.08, z_top + 0.34, "dancheong_green", 1.2)
    b.add_box(-3.2, 3.2, -5.1, 5.1, z_top + 0.32, z_top + 0.56, "dancheong_gold", 1.2)
    b.add_paljak_giwa_roof(-3.0, 3.0, -4.9, 4.9, 5.00, 7.95, overhang=1.55, long_axis="Y", add_ribs=True)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(15.0, -13.0, 6.0), cam_target=(0.0, 0.0, 4.0), lens=36.0, sun_rot=(46, 12, 42))
    return save_export_render("w613371838", root, [obj], render_name=None)


def build_yonghuijeon():
    """
    Yeonghuijeon Royal Portrait Hall Precinct (영희전 정전 일곽, 1900 이건 ~ 1940년대):
      Delegates to build_yeonghuijeon_precinct.build_yonghuijeon_main() for the East-facing (서좌동향)
      36-kan (9×4) Main Hall + front Woldae + twin ceremonial paths (신도·어도) + 10-kan Iancheong +
      4-kan L-shaped Bokdogak + inner courtyard walls & Sinmun flanking corridors, calibrated to
      2024 KHIS Repair Report CAD (p.70·74·78·80) & 1925 NMK Glass Plates (GP7352~7365).
    """
    from build_yeonghuijeon_precinct import build_yonghuijeon_main
    return build_yonghuijeon_main()


def build_all():
    return {
        "w380863258": build_honghwamun(),
        "w613371838": build_seoninmun(),
        "yonghuijeon_main": build_yonghuijeon(),
    }


if __name__ == "__main__":
    print(build_all())
