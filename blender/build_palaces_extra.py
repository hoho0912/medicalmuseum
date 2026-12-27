#!/usr/bin/env python3
"""
Precision Architectural 3D Models for Remaining Changgyeonggung Palace Precinct (8 buildings)
using authentic dry matte earthenware clay Giwa PBR (metallic=0.0, roughness=0.95):
  1. w788188054 (창경궁 명정전 · 북행각 일곽 — 국보 제226호 명정전 2단 월대·팔작지붕 + 북행각)
  2. w788188055 (창경궁 문정전 · 남행각 일곽 — 문정전 + 남측 행각 회랑)
  3. w613392455 (월근문 — 3칸 전통 궁궐 문루)
  4. w613392454 (창경궁 관리소 — 전통 ㄱ자 목조 전각)
  5. w788189946, w788189947 (창경궁 장방형 행각 전각 2동)
  6. w788189948, w788189949 (창경궁 방형 전각 2동)
"""
import json
import math
import os
import sys
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arch_lib import (
    BASE_DIR,
    ArchMeshBuilder,
    build_shared_materials,
    clear_scene,
    ensure_collection,
    save_export_render,
    setup_studio,
)


def _make_dem_rel_sampler(bid, rot_z):
    """Return sample_rel(bx, by) = DEM(world_x, world_z) - DEM(center) for a building in local Blender coords."""
    with open(os.path.join(BASE_DIR, "viewer", "data", "dem_grid.json"), "r", encoding="utf-8") as f:
        dem = json.load(f)
    with open(os.path.join(BASE_DIR, "viewer", "data", "buildings.json"), "r", encoding="utf-8") as f:
        bldgs = json.load(f)
    rec = next(b for b in bldgs if b["id"] == bid)
    cx, cz = rec["center"]
    b = dem["bounds_m"]
    nx, nz, heights = dem["nx"], dem["nz"], dem["heights"]

    def sample_world(wx, wz):
        fx = max(0.0, min(nx - 1.0001, ((wx - b["x_min"]) / (b["x_max"] - b["x_min"])) * (nx - 1)))
        fz = max(0.0, min(nz - 1.0001, ((wz - b["z_min"]) / (b["z_max"] - b["z_min"])) * (nz - 1)))
        ix, iz = int(fx), int(fz)
        tx, tz = fx - ix, fz - iz
        h00 = heights[iz * nx + ix]
        h10 = heights[iz * nx + ix + 1]
        h01 = heights[(iz + 1) * nx + ix]
        h11 = heights[(iz + 1) * nx + ix + 1]
        return (h00 * (1.0 - tx) + h10 * tx) * (1.0 - tz) + (h01 * (1.0 - tx) + h11 * tx) * tz

    gy0 = sample_world(cx, cz)
    ca, sa = math.cos(rot_z), math.sin(rot_z)

    def sample_rel(bx, by):
        wbx = bx * ca - by * sa
        wby = bx * sa + by * ca
        return sample_world(cx + wbx, cz - wby) - gy0

    return sample_rel, gy0


def _sample_rect_dem(sample_rel, x0, x1, y0, y1):
    """Sample DEM relative heights across a local rectangle, returning (min_z, mid_z, max_z)."""
    vals = []
    for fx in (0.0, 0.5, 1.0):
        for fy in (0.0, 0.5, 1.0):
            vals.append(sample_rel(x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy))
    return min(vals), sample_rel((x0 + x1) * 0.5, (y0 + y1) * 0.5), max(vals)


def _add_hanok_wing(b, x0, x1, y0, y1, z_base, z_eave, z_ridge, skirt_z, long_axis="X", overhang=1.15, add_ribs=True):
    """Helper to construct a clean Joseon timber hall/cloister wing with matte clay Paljak roof."""
    # Stepped granite retaining base (natural dressed ashlar masonry down ~4.2m, dark footing below ground)
    stone_split = max(skirt_z, z_base - 4.2)
    if stone_split > skirt_z + 0.05:
        b.add_box(x0 - 0.34, x1 + 0.34, y0 - 0.34, y1 + 0.34, skirt_z, stone_split + 0.04, "granite_dark", 2.2)
    b.add_box(x0 - 0.28, x1 + 0.28, y0 - 0.28, y1 + 0.28, stone_split, z_base - 0.02, "granite", 1.9)
    b.add_box(x0 - 0.20, x1 + 0.20, y0 - 0.20, y1 + 0.20, z_base - 0.05, z_base + 0.45, "granite", 1.8)
    zb = z_base + 0.45
    # Core timber-and-ochre plaster hall body
    b.add_box(x0 + 0.35, x1 - 0.35, y0 + 0.35, y1 - 0.35, zb, z_eave - 0.12, "hanok_plaster", 1.8)
    # Lower crimson timber dado around perimeter
    b.add_box(x0 + 0.30, x1 - 0.30, y0 + 0.30, y1 - 0.30, zb, zb + 0.95, "wood_crimson", 1.4)
    # Perimeter crimson columns (두리기둥)
    w, d = x1 - x0, y1 - y0
    nx = max(2, int(round(w / 3.4)) + 1)
    ny = max(2, int(round(d / 3.4)) + 1)
    for ix in range(nx):
        cx = x0 + 0.25 + (w - 0.50) * (ix / (nx - 1))
        for cy in (y0 + 0.25, y1 - 0.25):
            b.add_cylinder(cx, cy, zb, zb + 0.24, 0.28, 0.22, 10, "granite")
            b.add_cylinder(cx, cy, zb + 0.22, z_eave, 0.19, 0.17, 10, "wood_crimson", smooth=True)
    for iy in range(1, ny - 1):
        cy = y0 + 0.25 + (d - 0.50) * (iy / (ny - 1))
        for cx in (x0 + 0.25, x1 - 0.25):
            b.add_cylinder(cx, cy, zb, zb + 0.24, 0.28, 0.22, 10, "granite")
            b.add_cylinder(cx, cy, zb + 0.22, z_eave, 0.19, 0.17, 10, "wood_crimson", smooth=True)
    # Pale changhoji lattice door/window bays on front/back
    if long_axis == "X" and nx >= 3:
        for ix in range(nx - 1):
            bx0 = x0 + 0.55 + (w - 0.50) * (ix / (nx - 1))
            bx1 = x0 - 0.05 + (w - 0.50) * ((ix + 1) / (nx - 1))
            if bx1 - bx0 > 0.8:
                b.add_box(bx0, bx1, y0 + 0.26, y1 - 0.26, zb + 0.98, z_eave - 0.45, "white_plaster", 1.4)
    elif long_axis == "Y" and ny >= 3:
        for iy in range(ny - 1):
            by0 = y0 + 0.55 + (d - 0.50) * (iy / (ny - 1))
            by1 = y0 - 0.05 + (d - 0.50) * ((iy + 1) / (ny - 1))
            if by1 - by0 > 0.8:
                b.add_box(x0 + 0.26, x1 - 0.26, by0, by1, zb + 0.98, z_eave - 0.45, "white_plaster", 1.4)

    # Dancheong bracket beams (창방/공포)
    b.add_box(x0 - 0.05, x1 + 0.05, y0 - 0.05, y1 + 0.05, z_eave - 0.08, z_eave + 0.30, "dancheong_green", 1.4)
    b.add_box(x0 - 0.20, x1 + 0.20, y0 - 0.20, y1 + 0.20, z_eave + 0.28, z_eave + 0.52, "dancheong_gold", 1.4)

    # Matte earthenware clay Paljak Giwa Roof!
    b.add_paljak_giwa_roof(x0, x1, y0, y1, z_eave + 0.46, z_ridge, overhang=overhang, long_axis=long_axis, add_ribs=add_ribs)


def build_myeongjeongjeon_precinct():
    """
    Changgyeonggung Myeongjeongjeon & North Cloister Precinct (w788188054):
      Local footprint: X [-79.3 .. +75.5], Y [-32.9 .. +16.1], gY=35.7, minY=26.1 -> skirt -11.0m!
      Features:
        - National Treasure #226 Myeongjeongjeon Main Throne Hall (facing East +X) on 2-tier Woldae!
        - North Cloister Corridor (북행각) running East-West along Y [+5.5 .. +14.5]
        - Myeongjeongmun East Inner Gate Wing along X [+12 .. +21], Y [-28 .. +6]
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Changgyeong_Myeongjeongjeon")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("Myeongjeongjeon_Root", None)
    root.rotation_euler = (0.0, 0.0, 0.068)  # Matches Changgyeonggung palace grid (~+3.9°)
    col_root.objects.link(root)

    b = ArchMeshBuilder("Myeongjeongjeon_01_Precinct", mats)
    skirt = -11.0

    # 1. Grand 2-Tier Dressed Granite Woldae Terrace under Myeongjeongjeon (X [-76..-46], Y [-28..+8])
    b.add_box(-76.5, -46.0, -28.0, 8.0, skirt, 0.0, "granite_dark", 2.4)
    b.add_box(-76.0, -46.5, -27.5, 7.5, -0.02, 0.85, "granite", 2.0)
    b.add_box(-73.0, -51.5, -23.5, 4.5, 0.82, 1.85, "granite", 2.0)
    # East ceremonial royal staircases (어계 + 좌우 계단) facing Honghwamun (+X)
    for sy, sw in ((-17.5, 2.0), (-9.5, 3.2), (-1.5, 2.0)):
        for st in range(5):
            b.add_box(-51.5 + st * 0.42, -51.5 + (st + 1) * 0.42, sy - sw, sy + sw, 0.82, 1.80 - st * 0.20, "granite", 1.6)

    # 2. Myeongjeongjeon Main Throne Hall (5-kan East-facing Paljak hall, X [-70..-55], Y [-21..+2], ridge Z=11.4m!)
    _add_hanok_wing(b, -70.0, -55.5, -20.5, 1.5, z_base=1.82, z_eave=6.45, z_ridge=11.45, skirt_z=skirt, long_axis="Y", overhang=1.95, add_ribs=True)

    # 3. North Cloister Corridor (북행각, X [-54..+72], Y [+5.5..+14.0], matte clay giwa!)
    _add_hanok_wing(b, -54.0, 72.0, 5.5, 13.8, z_base=0.0, z_eave=3.55, z_ridge=5.95, skirt_z=skirt, long_axis="X", overhang=1.05, add_ribs=False)

    # 4. East Inner Gate Wing (명정문 일곽, X [+11..+20], Y [-27..+6])
    _add_hanok_wing(b, 11.5, 20.0, -27.5, 6.0, z_base=0.0, z_eave=4.20, z_ridge=7.10, skirt_z=skirt, long_axis="Y", overhang=1.25, add_ribs=True)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(15.0, -68.0, 32.0), cam_target=(-30.0, -4.0, 5.5), lens=34.0, ground_size=220.0)
    return save_export_render("w788188054", root, [obj], render_name="myeongjeongjeon_hero")


def build_munjeongjeon_precinct():
    """
    Changgyeonggung Munjeongjeon & South Cloister Precinct (w788188055):
      Local footprint: X [-57.2 .. +73.6], Y [-28.6 .. +31.6], center gY=53.55m, east edge drops to 37.33m.
      Samples real DEM elevation from viewer/data/dem_grid.json so Munjeongjeon and every stepped bay
      of the North/South cloister and East flanking wing sit naturally on the hillside with modest
      2~3m dressed granite stone retaining terraces (계단식 행각·월대) instead of a 16m cliff wall!
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Changgyeong_Munjeongjeon")
    col_studio = ensure_collection("Studio")
    rot_z = 0.068
    root = bpy.data.objects.new("Munjeongjeon_Root", None)
    root.rotation_euler = (0.0, 0.0, rot_z)
    col_root.objects.link(root)

    sample_rel, gy0 = _make_dem_rel_sampler("w788188055", rot_z)
    b = ArchMeshBuilder("Munjeongjeon_01_Precinct", mats)

    # 1. Munjeongjeon Main Council Hall (X [-43.5..-21.5], Y [-5.5..+9.0], center X≈-32.5, Y≈+1.75)
    # Real DEM at (-33, +2) is ~ -5.88m (east edge -2.2m, west edge -8.8m) -> 2-tier stepped granite Woldae!
    m_min, m_mid, m_max = _sample_rect_dem(sample_rel, -43.5, -21.5, -5.5, 9.0)
    m_base = round(m_mid + 1.9, 2)  # ~ -3.9m: clean terrace cut on east, modest 2-tier steps on west
    m_mid_step = round(m_base - 2.3, 2)
    m_skirt = round(m_min - 2.2, 2)
    # Lower & upper stepped granite Woldae terrace under Munjeongjeon
    b.add_box(-47.0, -19.5, -9.8, 11.2, m_skirt, m_mid_step - 2.6, "granite_dark", 2.2)
    b.add_box(-46.8, -19.7, -9.6, 11.0, m_mid_step - 2.65, m_mid_step, "granite", 2.0)
    b.add_box(-46.5, -20.0, -9.4, 10.8, m_mid_step - 0.05, m_mid_step + 0.35, "granite", 1.8)
    b.add_box(-44.8, -20.4, -7.8, 10.0, m_mid_step + 0.25, m_base + 0.04, "granite", 1.9)
    # Ceremonial south stone steps descending from Woldae
    for st in range(5):
        sy0 = -7.8 - (st + 1) * 0.42
        sy1 = -7.8 - st * 0.42
        b.add_box(-35.5, -29.5, sy0, sy1, m_mid_step, m_base - st * 0.32, "granite", 1.6)
    _add_hanok_wing(
        b, -43.5, -21.5, -5.5, 9.0,
        z_base=m_base, z_eave=m_base + 3.85, z_ridge=m_base + 7.85,
        skirt_z=m_mid_step - 0.4, long_axis="X", overhang=1.60, add_ribs=True,
    )

    # 2. Stepped Cloister Corridor (X [-54..+68], Y [+17.8..+25.0]) — 10 terraced bays following DEM slope!
    corridor_xs = [-54.0, -42.0, -30.0, -18.0, -6.0, 6.0, 18.0, 30.0, 42.0, 54.0, 66.5]
    corridor_steps = []
    for i in range(len(corridor_xs) - 1):
        xa = corridor_xs[i] - (0.45 if i > 0 else 0.0)
        xb = corridor_xs[i + 1] + (0.45 if i < len(corridor_xs) - 2 else 0.0)
        c_min, c_mid, c_max = _sample_rect_dem(sample_rel, xa, xb, 17.8, 25.0)
        z_bay = round(c_mid * 0.65 + c_max * 0.35, 2)
        z_skirt = round(c_min - 2.0, 2)
        corridor_steps.append((round(xa, 1), round(xb, 1), z_bay, round(c_min, 2), round(z_bay - c_min, 2)))
        _add_hanok_wing(
            b, xa, xb, 17.8, 25.0,
            z_base=z_bay, z_eave=z_bay + 3.35, z_ridge=z_bay + 5.65,
            skirt_z=z_skirt, long_axis="X", overhang=0.95, add_ribs=False,
        )

    # 3. East Flanking Hall Wing (X [+56.5..+63.5], Y [-24.0..+18.2]) — 4 stepped bays descending southward!
    east_ys = [18.2, 7.6, -3.0, -13.5, -24.0]
    east_steps = []
    for i in range(len(east_ys) - 1):
        yb = east_ys[i] + (0.45 if i > 0 else 0.0)
        ya = east_ys[i + 1] - (0.45 if i < len(east_ys) - 2 else 0.0)
        e_min, e_mid, e_max = _sample_rect_dem(sample_rel, 56.5, 63.5, ya, yb)
        z_bay = round(e_mid * 0.65 + e_max * 0.35, 2)
        z_skirt = round(e_min - 2.2, 2)
        east_steps.append((round(ya, 1), round(yb, 1), z_bay, round(e_min, 2), round(z_bay - e_min, 2)))
        _add_hanok_wing(
            b, 56.5, 63.5, ya, yb,
            z_base=z_bay, z_eave=z_bay + 3.45, z_ridge=z_bay + 5.85,
            skirt_z=z_skirt, long_axis="Y", overhang=1.00, add_ribs=False,
        )

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(92.0, -64.0, 26.0), cam_target=(12.0, 4.0, -4.0), lens=32.0, ground_size=240.0)
    # Lower StudioGround below east stepped base so render reveals full stepped profile clearly
    sg = bpy.data.objects.get("StudioGround")
    if sg:
        sg.location = (0.0, 0.0, -16.5)
    res = save_export_render("w788188055", root, [obj], render_name="munjeongjeon_hero")
    res["munjeongjeon_z_base"] = m_base
    res["corridor_steps"] = corridor_steps
    res["east_steps"] = east_steps
    return res


def build_simple_palace_hall(bid, w, d, h_ridge, skirt_z=-4.0, is_L=False):
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection(f"Palace_{bid}")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new(f"{bid}_Root", None)
    root.rotation_euler = (0.0, 0.0, -0.08)
    col_root.objects.link(root)

    b = ArchMeshBuilder(f"{bid}_01_Hall", mats)
    if is_L:
        # L-shaped traditional Joseon palace management annex (관리소)
        _add_hanok_wing(b, -13.5, 7.5, 2.0, 9.8, z_base=0.0, z_eave=3.45, z_ridge=6.05, skirt_z=skirt_z, long_axis="X", overhang=1.05, add_ribs=True)
        _add_hanok_wing(b, -13.5, -5.5, -9.5, 3.5, z_base=0.0, z_eave=3.45, z_ridge=5.95, skirt_z=skirt_z, long_axis="Y", overhang=1.05, add_ribs=False)
    else:
        hx, hy = w * 0.5, d * 0.5
        long_ax = "X" if w >= d else "Y"
        z_eave = max(2.6, h_ridge * 0.56)
        _add_hanok_wing(b, -hx, hx, -hy, hy, z_base=0.0, z_eave=z_eave, z_ridge=h_ridge, skirt_z=skirt_z, long_axis=long_ax, overhang=min(1.4, min(w, d) * 0.24), add_ribs=(max(w, d) < 16.0))

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(18.0, -18.0, 10.0), cam_target=(0.0, 0.0, 3.0), lens=36.0)
    return save_export_render(bid, root, [obj], render_name=None)


def build_all():
    return {
        "w788188054": build_myeongjeongjeon_precinct(),
        "w788188055": build_munjeongjeon_precinct(),
        "w613392455": build_simple_palace_hall("w613392455", 9.6, 9.6, 5.20, skirt_z=-3.5),
        "w613392454": build_simple_palace_hall("w613392454", 22.0, 19.0, 6.05, skirt_z=-4.2, is_L=True),
        "w788189946": build_simple_palace_hall("w788189946", 4.4, 26.2, 4.95, skirt_z=-5.2),
        "w788189947": build_simple_palace_hall("w788189947", 4.6, 25.4, 7.20, skirt_z=-3.5),
        "w788189948": build_simple_palace_hall("w788189948", 9.2, 9.2, 7.80, skirt_z=-3.5),
        "w788189949": build_simple_palace_hall("w788189949", 9.2, 8.8, 5.85, skirt_z=-3.8),
    }


if __name__ == "__main__":
    print(build_all())
