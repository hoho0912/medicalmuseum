#!/usr/bin/env python3
"""
Precision Architectural Landscape 3D Model for Daehan Uiwon Front Plaza (대한의원 전면 광장·원형 분수대·석축·소나무 숲):
  - Circular Stone Fountain & Roundabout Flowerbed (centered at X=+0.9, Z_three=+26.0 -> Blender Y=-26.0, dia ~11.2m)
    matching report3.pdf 그림3.4 배치도 (sources/pages/p-057.png) & 1921 historical photo!
  - DEM-draped granite flagstone forecourt apron & porte-cochere curved planter curbs (daehan_2025.jpg)
  - Curved Driveway Granite Retaining Embankment Walls (석축·옹벽) flanking the hillside approach (1910/1921 photos)
  - Sculpted Korean Pine (소나무) & Cloud-Pruned Juniper (향나무) clusters framing the front terrace & west ridge
    WITHOUT obstructing the central arched porte-cochere or clock tower!

Coordinate convention:
  - Origin at Daehan Uiwon world (0, 0), Z = 0.0 at 52.25m ASL (sampleDem(0, 0)).
  - Blender (bx, by, bz) -> glTF Y-up Three.js (bx, bz, -by), so Three.js +Z (South) = Blender -Y!
  - Exports two named child meshes under DaehanPlaza_Root:
      1. DaehanPlaza_01_StoneAndFountain (always visible architectural plaza)
      2. DaehanPlaza_02_PineGrove (synced with viewer chk-trees toggle)
"""
import json
import math
import os
import random
import sys
import bpy
import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arch_lib import (
    BASE_DIR,
    ArchMeshBuilder,
    build_shared_materials,
    clear_scene,
    ensure_collection,
    make_pbr_mat,
    save_export_render,
    setup_studio,
)


def make_dem_origin_sampler(terrain_year=None):
    """Return dem_rel(bx, by) = sampleDem(bx, -by) - sampleDem(0, 0).
    terrain_year(또는 환경변수 DAEHAN_TERRAIN_YEAR)가 주어지면 scripts/terrain_loader.py 로
    해당 시대 합성 DEM을 읽고, 없으면 DAEHAN_DEM_PATH(기본 viewer/data/dem_grid.json)를 읽는다."""
    env_yr = os.environ.get("DAEHAN_TERRAIN_YEAR")
    yr = int(terrain_year) if terrain_year is not None else (int(env_yr) if env_yr else None)
    if yr is not None:
        scripts_dir = os.path.join(BASE_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import terrain_loader as tl
        dem = tl.load_dem(year=yr)
    else:
        dem_path = os.environ.get("DAEHAN_DEM_PATH") or os.path.join(BASE_DIR, "viewer", "data", "dem_grid.json")
        with open(dem_path, "r", encoding="utf-8") as f:
            dem = json.load(f)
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

    z0 = sample_world(0.0, 0.0)

    def dem_rel(bx, by):
        return sample_world(bx, -by) - z0

    return dem_rel, z0


def build_landscape_materials():
    mats = build_shared_materials()
    mats.update({
        "plaza_paver": make_pbr_mat(
            "Mat_PlazaPaver",
            "plaza_paver_albedo.png",
            "plaza_paver_normal.png",
            "plaza_paver_roughness.png",
            metallic=0.0, roughness=0.84, normal_strength=0.85,
        ),
        "fountain_water": make_pbr_mat(
            "Mat_FountainWater",
            "fountain_water_albedo.png",
            "fountain_water_normal.png",
            "fountain_water_roughness.png",
            metallic=0.14, roughness=0.08, normal_strength=0.65,
        ),
        "pine_bark": make_pbr_mat(
            "Mat_PineBark",
            "pine_bark_albedo.png",
            "pine_bark_normal.png",
            "pine_bark_roughness.png",
            metallic=0.0, roughness=0.92, normal_strength=0.95,
        ),
        "pine_foliage": make_pbr_mat(
            "Mat_PineFoliage",
            "pine_foliage_albedo.png",
            "pine_foliage_normal.png",
            "pine_foliage_roughness.png",
            metallic=0.0, roughness=0.88, normal_strength=0.85,
        ),
        "pine_foliage_deep": make_pbr_mat(
            "Mat_PineFoliageDeep",
            "pine_foliage_albedo.png",
            "pine_foliage_normal.png",
            "pine_foliage_roughness.png",
            base_color=(0.76, 0.80, 0.72, 1.0),
            metallic=0.0, roughness=0.90, normal_strength=0.90,
        ),
        "soil_bed": make_pbr_mat(
            "Mat_PlantingSoil",
            normal_file="granite_normal.png",
            base_color=(0.24, 0.20, 0.15, 1.0),
            metallic=0.0, roughness=0.95, normal_strength=0.6,
        ),
    })
    return mats


def add_organic_canopy_pad(b: ArchMeshBuilder, cx, cy, cz, rx, ry, rz, mat_key, seed=1, subdiv=2):
    """Add an organically perturbed flattened foliage cloud pad (textured PBR, zero primitive look!)."""
    rng = random.Random(seed)
    res = bmesh.ops.create_icosphere(b.bm, subdivisions=subdiv, radius=1.0)
    mi = b._get_mat_index(mat_key)
    verts = res["verts"]
    for v in verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Deterministic smooth angular undulation + slight bottom flattening like manicured Korean pine/juniper
        wob = 1.0 + 0.16 * math.sin(nx * 3.7 + seed) * math.cos(ny * 3.1 - seed * 0.7) + rng.uniform(-0.07, 0.07)
        zf = 0.62 if nz < 0.0 else 1.0
        v.co.x = cx + nx * rx * wob
        v.co.y = cy + ny * ry * wob
        v.co.z = cz + nz * rz * zf * wob
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mi
        f.smooth = True
    b._apply_box_uv(faces, tile_m=1.45)


def add_curved_stone_ring(b: ArchMeshBuilder, cx, cy, r_in, r_out, z0, z1, segs, mat_key, tile_m=2.0):
    """Build a crisp hollow circular dressed granite ring wall [r_in..r_out] × [z0..z1]."""
    mi = b._get_mat_index(mat_key)
    faces = []
    for i in range(segs):
        a0 = (2.0 * math.pi * i) / segs
        a1 = (2.0 * math.pi * (i + 1)) / segs
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)

        p_in0_b = (cx + c0 * r_in, cy + s0 * r_in, z0)
        p_in1_b = (cx + c1 * r_in, cy + s1 * r_in, z0)
        p_out0_b = (cx + c0 * r_out, cy + s0 * r_out, z0)
        p_out1_b = (cx + c1 * r_out, cy + s1 * r_out, z0)

        p_in0_t = (cx + c0 * r_in, cy + s0 * r_in, z1)
        p_in1_t = (cx + c1 * r_in, cy + s1 * r_in, z1)
        p_out0_t = (cx + c0 * r_out, cy + s0 * r_out, z1)
        p_out1_t = (cx + c1 * r_out, cy + s1 * r_out, z1)

        # Outer wall, inner wall, top coping, bottom cap
        quads = [
            (p_out0_b, p_out1_b, p_out1_t, p_out0_t),
            (p_in1_b, p_in0_b, p_in0_t, p_in1_t),
            (p_in0_t, p_out0_t, p_out1_t, p_in1_t),
            (p_out0_b, p_in0_b, p_in1_b, p_out1_b),
        ]
        for q in quads:
            vs = [b.bm.verts.new(p) for p in q]
            try:
                f = b.bm.faces.new(vs)
                f.material_index = mi
                faces.append(f)
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(b.bm, faces=faces)
    b._apply_box_uv(faces, tile_m=tile_m)


def add_retaining_wall_curve(b: ArchMeshBuilder, pts_xy, dem_rel, top_above=0.72, bot_below=2.8, thick=0.95, add_posts=True):
    """Build a curved dressed granite embankment retaining wall (석축·옹벽) hugging the real DEM slope."""
    for i in range(len(pts_xy) - 1):
        x0, y0 = pts_xy[i]
        x1, y1 = pts_xy[i + 1]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.2:
            continue
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        z_g0 = dem_rel(x0, y0)
        z_g1 = dem_rel(x1, y1)
        z_gm = dem_rel(mx, my)
        z_top = max(z_g0, z_g1, z_gm) + top_above
        z_bot = min(z_g0, z_g1, z_gm) - bot_below
        z_mid = z_top - 2.35
        rot_z = math.atan2(y1 - y0, x1 - x0)

        # Lower batter footing (dark granite) + upper dressed ashlar retaining masonry + moulded coping cap
        if z_mid > z_bot + 0.15:
            b.add_oriented_box(mx, my, (z_bot + z_mid) * 0.5, elen + 0.38, thick + 0.28, z_mid - z_bot, rot_z, "granite_dark", tile_m=2.2)
        b.add_oriented_box(mx, my, (z_mid + z_top) * 0.5, elen + 0.32, thick, z_top - z_mid, rot_z, "granite", tile_m=1.9)
        b.add_oriented_box(mx, my, z_top + 0.12, elen + 0.42, thick + 0.24, 0.24, rot_z, "granite", tile_m=1.6)

        if add_posts and (i == 0 or i == len(pts_xy) - 2 or i % 2 == 0):
            px, py = (x0, y0)
            zg = dem_rel(px, py)
            b.add_oriented_box(px, py, zg + top_above * 0.5 + 0.25, thick + 0.36, thick + 0.36, top_above + 1.25, rot_z, "granite", tile_m=1.6)
            b.add_oriented_box(px, py, zg + top_above + 0.96, thick + 0.52, thick + 0.52, 0.18, rot_z, "granite", tile_m=1.4)

    # End pillar pier
    if add_posts and len(pts_xy) >= 2:
        x0, y0 = pts_xy[-2]
        x1, y1 = pts_xy[-1]
        rot_z = math.atan2(y1 - y0, x1 - x0)
        zg = dem_rel(x1, y1)
        b.add_oriented_box(x1, y1, zg + top_above * 0.5 + 0.35, thick + 0.46, thick + 0.46, top_above + 1.50, rot_z, "granite", tile_m=1.6)
        b.add_oriented_box(x1, y1, zg + top_above + 1.18, thick + 0.64, thick + 0.64, 0.22, rot_z, "granite", tile_m=1.4)


def add_curved_planter_bed(b: ArchMeshBuilder, pts_xy, dem_rel, width=2.4, curb_h=0.42):
    """Low curved dressed granite planting curb & soil bed (matching daehan_2025.jpg flanking the portico)."""
    for i in range(len(pts_xy) - 1):
        x0, y0 = pts_xy[i]
        x1, y1 = pts_xy[i + 1]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.15:
            continue
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        zg = dem_rel(mx, my)
        rot_z = math.atan2(y1 - y0, x1 - x0)
        # Granite curb box sinking cleanly below DEM slope
        b.add_oriented_box(mx, my, zg - 0.55 + curb_h * 0.5, elen + 0.28, width, curb_h + 1.25, rot_z, "granite", tile_m=1.6)
        b.add_oriented_box(mx, my, zg + curb_h + 0.05, elen + 0.16, width - 0.34, 0.12, rot_z, "soil_bed", tile_m=1.4)


def add_dem_draped_apron(b: ArchMeshBuilder, dem_rel):
    """Build a crisp smooth polar granite apron ring encircling the fountain island (zero stair-stepping, leaves historic map visible)."""
    fx, fy = 0.9, -26.0
    r_in, r_out = 5.55, 8.65
    segs = 36
    rings = 3
    uv_s = 1.0 / 2.6
    for ir in range(rings):
        ra = r_in + (r_out - r_in) * (ir / rings)
        rb = r_in + (r_out - r_in) * ((ir + 1) / rings)
        for s in range(segs):
            a0 = (2.0 * math.pi * s) / segs
            a1 = (2.0 * math.pi * (s + 1)) / segs
            pts = [
                (fx + math.cos(a0) * ra, fy + math.sin(a0) * ra),
                (fx + math.cos(a1) * ra, fy + math.sin(a1) * ra),
                (fx + math.cos(a1) * rb, fy + math.sin(a1) * rb),
                (fx + math.cos(a0) * rb, fy + math.sin(a0) * rb),
            ]
            p3d = [(x, y, dem_rel(x, y) + 0.11) for (x, y) in pts]
            uvs = [(x * uv_s, y * uv_s) for (x, y) in pts]
            b.add_quad_uv(p3d[0], p3d[1], p3d[2], p3d[3], "plaza_paver", uvs[0], uvs[1], uvs[2], uvs[3])

    # Crisp granite arrival landing apron directly south of porte-cochere steps (X [-8..+9.8], BY [-9.5..-4.2])
    nx, ny = 8, 3
    for ix in range(nx):
        for iy in range(ny):
            xa = -7.8 + 17.4 * (ix / nx)
            xb = -7.8 + 17.4 * ((ix + 1) / nx)
            ya = -9.5 + 5.3 * (iy / ny)
            yb = -9.5 + 5.3 * ((iy + 1) / ny)
            p0 = (xa, ya, dem_rel(xa, ya) + 0.10)
            p1 = (xb, ya, dem_rel(xb, ya) + 0.10)
            p2 = (xb, yb, dem_rel(xb, yb) + 0.10)
            p3 = (xa, yb, dem_rel(xa, yb) + 0.10)
            b.add_quad_uv(p0, p1, p2, p3, "plaza_paver", (xa * uv_s, ya * uv_s), (xb * uv_s, ya * uv_s), (xb * uv_s, yb * uv_s), (xa * uv_s, yb * uv_s))


def add_sculpted_korean_pine(b: ArchMeshBuilder, tx, ty, z_ground, height=6.5, style="cloud_juniper", lean_xy=(0.25, -0.15), seed=101):
    """
    Build an organic multi-tier Korean pine (소나무) or cloud-pruned juniper (향나무):
      - Sinuous multi-segment tapered bark trunk & spreading boughs (pine_bark PBR)
      - Layered sculpted organic cloud foliage pads (pine_foliage PBR, NEVER toy cones!)
    """
    rng = random.Random(seed)
    z0 = z_ground - 0.45  # Deep root anchor below terrain

    if style == "cloud_juniper":
        # Manicured heritage Korean juniper flanking Daehan Uiwon porte-cochere (daehan_2025.jpg!)
        lx, ly = lean_xy
        p0 = (tx, ty, z0)
        p1 = (tx + lx * 0.55, ty + ly * 0.55, z_ground + height * 0.36)
        p2 = (tx + lx * 1.15, ty + ly * 1.15, z_ground + height * 0.72)
        b.add_oriented_cylinder(p0, p1, 0.24, 0.18, 7, "pine_bark", smooth=True, tile_m=1.2)
        b.add_oriented_cylinder(p1, p2, 0.18, 0.11, 7, "pine_bark", smooth=True, tile_m=1.2)

        # 6 spreading sinuous boughs topped with multi-tuft rounded cloud-pruned foliage clusters
        n_pads = 6
        for k in range(n_pads):
            ang = (2.0 * math.pi * k) / n_pads + rng.uniform(-0.28, 0.28)
            tier = k / max(1, n_pads - 1)
            reach = height * (0.42 - tier * 0.18) * rng.uniform(0.85, 1.12)
            bz_start = z_ground + height * (0.30 + tier * 0.42)
            base_pt = (tx + lx * (0.4 + tier * 0.7), ty + ly * (0.4 + tier * 0.7), bz_start)
            tip_pt = (
                base_pt[0] + math.cos(ang) * reach,
                base_pt[1] + math.sin(ang) * reach,
                bz_start + height * rng.uniform(0.10, 0.20),
            )
            b.add_oriented_cylinder(base_pt, tip_pt, 0.10, 0.055, 6, "pine_bark", smooth=True, tile_m=1.0)
            pr = height * rng.uniform(0.20, 0.28)
            mk = "pine_foliage" if k % 2 == 0 else "pine_foliage_deep"
            add_organic_canopy_pad(b, tip_pt[0], tip_pt[1], tip_pt[2] + pr * 0.25, pr * 1.08, pr * 1.02, pr * 0.66, mk, seed=seed * 17 + k)
            # Secondary overlapping tuft for dense botanical cloud silhouette
            add_organic_canopy_pad(
                b,
                tip_pt[0] + math.cos(ang + 0.8) * pr * 0.55,
                tip_pt[1] + math.sin(ang + 0.8) * pr * 0.55,
                tip_pt[2] + pr * 0.42,
                pr * 0.74, pr * 0.70, pr * 0.54,
                "pine_foliage_deep" if k % 2 == 0 else "pine_foliage",
                seed=seed * 29 + k,
            )

        # Crown apex multi-tuft cloud pad
        add_organic_canopy_pad(
            b, p2[0], p2[1], z_ground + height * 0.88,
            height * 0.30, height * 0.28, height * 0.22,
            "pine_foliage", seed=seed * 31,
        )
        add_organic_canopy_pad(
            b, p2[0] + lx * 0.18, p2[1] - 0.12, z_ground + height * 0.98,
            height * 0.21, height * 0.20, height * 0.16,
            "pine_foliage_deep", seed=seed * 37,
        )

    elif style == "columnar_evergreen":
        # Tall ovoid manicured Korean yew / cedar flanking the left & right Daehan Uiwon wings (daehan_2025.jpg!)
        b.add_cylinder(tx, ty, z0, z_ground + height * 0.65, 0.26, 0.14, 7, "pine_bark", smooth=True, tile_m=1.2)
        for k, (zf, rf, hfac) in enumerate([(0.34, 0.30, 0.28), (0.54, 0.33, 0.30), (0.74, 0.28, 0.27), (0.90, 0.20, 0.22)]):
            ox = rng.uniform(-0.22, 0.22)
            oy = rng.uniform(-0.22, 0.22)
            mk = "pine_foliage_deep" if k % 2 == 0 else "pine_foliage"
            add_organic_canopy_pad(
                b, tx + ox, ty + oy, z_ground + height * zf,
                height * rf, height * rf * 0.95, height * hfac, mk, seed=seed * 23 + k,
            )

    else:
        # Stately Korean Red Pine (소나무) with curved leaning trunk & layered umbrella crown (west Hamchunwon ridge!)
        lx, ly = lean_xy
        p0 = (tx, ty, z0)
        p1 = (tx + lx * 0.6, ty + ly * 0.6, z_ground + height * 0.38)
        p2 = (tx + lx * 1.3, ty + ly * 1.2, z_ground + height * 0.72)
        p3 = (tx + lx * 1.5, ty + ly * 1.4, z_ground + height * 0.88)
        b.add_oriented_cylinder(p0, p1, 0.32, 0.24, 8, "pine_bark", smooth=True, tile_m=1.4)
        b.add_oriented_cylinder(p1, p2, 0.24, 0.17, 7, "pine_bark", smooth=True, tile_m=1.4)
        b.add_oriented_cylinder(p2, p3, 0.17, 0.10, 6, "pine_bark", smooth=True, tile_m=1.4)

        for k in range(6):
            ang = (2.0 * math.pi * k) / 6.0 + rng.uniform(-0.30, 0.30)
            reach = height * rng.uniform(0.24, 0.36)
            z_b = z_ground + height * rng.uniform(0.58, 0.80)
            base_pt = (tx + lx * 1.15, ty + ly * 1.05, z_b)
            tip_pt = (base_pt[0] + math.cos(ang) * reach, base_pt[1] + math.sin(ang) * reach, z_b + height * 0.09)
            b.add_oriented_cylinder(base_pt, tip_pt, 0.11, 0.055, 6, "pine_bark", smooth=True, tile_m=1.1)
            pr = height * rng.uniform(0.18, 0.24)
            mk = "pine_foliage" if k % 2 == 0 else "pine_foliage_deep"
            add_organic_canopy_pad(b, tip_pt[0], tip_pt[1], tip_pt[2] + pr * 0.28, pr * 1.14, pr * 1.06, pr * 0.64, mk, seed=seed * 19 + k)
            add_organic_canopy_pad(
                b,
                tip_pt[0] + math.cos(ang - 0.7) * pr * 0.52,
                tip_pt[1] + math.sin(ang - 0.7) * pr * 0.52,
                tip_pt[2] + pr * 0.50,
                pr * 0.78, pr * 0.72, pr * 0.54,
                "pine_foliage_deep" if k % 2 == 0 else "pine_foliage",
                seed=seed * 53 + k,
            )

        add_organic_canopy_pad(
            b, p3[0], p3[1], z_ground + height * 0.94,
            height * 0.28, height * 0.26, height * 0.22,
            "pine_foliage", seed=seed * 41,
        )
        add_organic_canopy_pad(
            b, p3[0] - lx * 0.22, p3[1] + 0.18, z_ground + height * 1.03,
            height * 0.19, height * 0.18, height * 0.16,
            "pine_foliage_deep", seed=seed * 47,
        )


def add_dem_draped_early_roundabout(b_stone: ArchMeshBuilder, b_trees: ArchMeshBuilder, dem_rel):
    """1~5기(1908~1977) 근대 앞마당 중앙 원형 화단 (1908 개원 사진·1916 54-3 도면·1921 파노라마·1973 정면 사진 정합):
    - 2025년식 현관 앞 화강석 판석 광장, 곡선 경계석 화단, 3m 2단 조각 분수탑, 큰 구름 전정 향나무 없음.
    - 고지도 마사토 회차로가 그대로 드러나도록 원형 화단 둘레(중심 (0.9, -26.0), 반경 5.10m)에만
      DEM 꼭짓점을 정확히 드레이핑한 낮은 화강석 연석(+0.26m)·식재토(+0.16m)·소박한 낮은 관목과
      지하 2.8m 매립 기초 스커트를 두어 1~5기 전 연도(1908~1973)에서 들뜸·관통 없이 밀착한다."""
    fx, fy = 0.9, -26.0
    segs = 36
    r_in, r_out = 4.62, 5.12
    z_skirt_bot = -3.60  # Z0=52.25 기준 48.65m ASL 이하까지 깊게 내려 어떤 옛 DEM에서도 하단 들뜸 0

    mi_granite = b_stone._get_mat_index("granite")
    mi_dark = b_stone._get_mat_index("granite_dark")
    curb_faces = []
    skirt_faces = []

    ring_z = [dem_rel(fx + math.cos(2.0 * math.pi * i / segs) * r_out, fy + math.sin(2.0 * math.pi * i / segs) * r_out) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        a0 = (2.0 * math.pi * i) / segs
        a1 = (2.0 * math.pi * j) / segs
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)

        zg0 = ring_z[i]
        zg1 = ring_z[j]
        zt0 = zg0 + 0.26
        zt1 = zg1 + 0.26
        zm0 = zg0 - 0.35
        zm1 = zg1 - 0.35

        # Upper dressed granite curb [zm..zt] draped smoothly along exact DEM contour
        p_out0_m = (fx + c0 * r_out, fy + s0 * r_out, zm0)
        p_out1_m = (fx + c1 * r_out, fy + s1 * r_out, zm1)
        p_out0_t = (fx + c0 * r_out, fy + s0 * r_out, zt0)
        p_out1_t = (fx + c1 * r_out, fy + s1 * r_out, zt1)

        p_in0_m = (fx + c0 * r_in, fy + s0 * r_in, zm0)
        p_in1_m = (fx + c1 * r_in, fy + s1 * r_in, zm1)
        p_in0_t = (fx + c0 * r_in, fy + s0 * r_in, zt0)
        p_in1_t = (fx + c1 * r_in, fy + s1 * r_in, zt1)

        for q in [
            (p_out0_m, p_out1_m, p_out1_t, p_out0_t),
            (p_in1_m, p_in0_m, p_in0_t, p_in1_t),
            (p_in0_t, p_out0_t, p_out1_t, p_in1_t),
        ]:
            vs = [b_stone.bm.verts.new(p) for p in q]
            try:
                f = b_stone.bm.faces.new(vs)
                f.material_index = mi_granite
                curb_faces.append(f)
            except ValueError:
                pass

        # Deep foundation skirt [z_skirt_bot..zm]
        p_out0_b = (fx + c0 * (r_out + 0.04), fy + s0 * (r_out + 0.04), z_skirt_bot)
        p_out1_b = (fx + c1 * (r_out + 0.04), fy + s1 * (r_out + 0.04), z_skirt_bot)
        vs_s = [b_stone.bm.verts.new(p) for p in (p_out0_b, p_out1_b, p_out1_m, p_out0_m)]
        try:
            fs = b_stone.bm.faces.new(vs_s)
            fs.material_index = mi_dark
            skirt_faces.append(fs)
        except ValueError:
            pass

    bmesh.ops.recalc_face_normals(b_stone.bm, faces=curb_faces + skirt_faces)
    b_stone._apply_box_uv(curb_faces, tile_m=1.5)
    b_stone._apply_box_uv(skirt_faces, tile_m=2.0)

    # DEM-draped interior mounded planting soil bed (R = 0..4.64m, 3 polar rings, +0.16m at rim to +0.28m at crown)
    rings = 3
    r_soil = 4.64
    uv_s = 1.0 / 2.2
    zc = dem_rel(fx, fy) + 0.28
    for ir in range(rings):
        t0 = ir / rings
        t1 = (ir + 1) / rings
        ra = r_soil * t0
        rb = r_soil * t1
        crown_a = 0.28 * (1.0 - t0 * t0) + 0.15 * (t0 * t0)
        crown_b = 0.28 * (1.0 - t1 * t1) + 0.15 * (t1 * t1)
        for i in range(segs):
            a0 = (2.0 * math.pi * i) / segs
            a1 = (2.0 * math.pi * (i + 1)) / segs
            xb0, yb0 = fx + math.cos(a0) * rb, fy + math.sin(a0) * rb
            xb1, yb1 = fx + math.cos(a1) * rb, fy + math.sin(a1) * rb
            pb0 = (xb0, yb0, dem_rel(xb0, yb0) + crown_b)
            pb1 = (xb1, yb1, dem_rel(xb1, yb1) + crown_b)
            if ir == 0:
                pc = (fx, fy, zc)
                b_stone.add_tri_uv(pc, pb0, pb1, "soil_bed", (fx * uv_s, fy * uv_s), (xb0 * uv_s, yb0 * uv_s), (xb1 * uv_s, yb1 * uv_s))
            else:
                xa0, ya0 = fx + math.cos(a0) * ra, fy + math.sin(a0) * ra
                xa1, ya1 = fx + math.cos(a1) * ra, fy + math.sin(a1) * ra
                pa0 = (xa0, ya0, dem_rel(xa0, ya0) + crown_a)
                pa1 = (xa1, ya1, dem_rel(xa1, ya1) + crown_a)
                b_stone.add_quad_uv(pa0, pb0, pb1, pa1, "soil_bed", (xa0 * uv_s, ya0 * uv_s), (xb0 * uv_s, yb0 * uv_s), (xb1 * uv_s, yb1 * uv_s), (xa1 * uv_s, ya1 * uv_s))

    # Modest low shrubs / turf mounds inside the circular flowerbed (synced to PineGrove tree toggle so 1908~1973 views stay clean)
    for k in range(12):
        ang = (2.0 * math.pi * k) / 12.0
        sx = fx + math.cos(ang) * 3.35
        sy = fy + math.sin(ang) * 3.35
        sz = dem_rel(sx, sy) + 0.36
        mk = "pine_foliage" if k % 2 == 0 else "pine_foliage_deep"
        add_organic_canopy_pad(b_trees, sx, sy, sz, 0.56, 0.54, 0.28, mk, seed=700 + k, subdiv=2)
    add_organic_canopy_pad(b_trees, fx, fy, zc + 0.24, 0.95, 0.95, 0.34, "pine_foliage", seed=799, subdiv=2)
    return zc


def build_daehan_front_plaza(mode=None):
    plaza_mode = (mode or os.environ.get("DAEHAN_PLAZA_MODE") or "modern").strip().lower()
    is_early = plaza_mode in ("early", "1916", "1936", "pre1978")

    clear_scene()
    mats = build_landscape_materials()
    if is_early:
        # 1~5기(1908~1977) 앞마당 기준 지형: terrain_loader.py 의 1936(3기 대표) 격자를 기본으로 쓰되,
        # 중앙 원형 화단(R<=5.5m)은 1916/1936 중 높은 지면(max) 위에 얹어 정적 GLB 단독으로도 1~5기 전 연도 관통이 0이 되게 한다.
        dem_1916, z0_16 = make_dem_origin_sampler(terrain_year=1916)
        dem_1936, z0_36 = make_dem_origin_sampler(terrain_year=1936)
        z0_asl = z0_36

        def dem_rel(bx, by):
            if math.hypot(bx - 0.9, by - (-26.0)) <= 5.8:
                return max(dem_1916(bx, by), dem_1936(bx, by))
            return dem_1936(bx, by)
    else:
        dem_rel, z0_asl = make_dem_origin_sampler()

    col_root = ensure_collection("Daehan_Front_Plaza")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("DaehanPlaza_Root", None)
    col_root.objects.link(root)

    b_stone = ArchMeshBuilder("DaehanPlaza_01_StoneAndFountain", mats)
    b_trees = ArchMeshBuilder("DaehanPlaza_02_PineGrove", mats)

    fx, fy = 0.9, -26.0
    if is_early:
        # ------------------------------------------------------------------
        # EARLY MODE (1~5기 · 1908~1977):
        #   - 중앙 낮은 화강석 연석 원형 화단 + 식재토 + 낮은 관목 (현대 판석 광장·곡선 화단·2단 조각 분수탑·구름 향나무 제거!)
        #   - 좌우 진입로 석축 옹벽(서측 끝은 1924 외래진료소 대지 절토 전후 모두 ±0.10m 내로 맞물리는 동·서 진입 경사선에 배치)
        # ------------------------------------------------------------------
        z_deck = round(add_dem_draped_early_roundabout(b_stone, b_trees, dem_rel), 3)

        east_wall_pts = [
            (36.0, -6.5),
            (32.5, -12.5),
            (27.5, -19.0),
            (21.5, -26.0),
            (15.5, -31.8),
            (10.0, -35.0),
        ]
        add_retaining_wall_curve(b_stone, east_wall_pts, dem_rel, top_above=0.46, bot_below=3.4, thick=0.82, add_posts=True)

        west_wall_pts = [
            (-33.5, -6.8),
            (-29.5, -13.0),
            (-24.5, -19.5),
            (-19.0, -26.5),
            (-13.5, -32.0),
            (-10.0, -35.0),
        ]
        add_retaining_wall_curve(b_stone, west_wall_pts, dem_rel, top_above=0.46, bot_below=3.4, thick=0.82, add_posts=True)

        # 함춘원 서측·동측 언덕 소나무 몇 그루만 외곽 사면에 배치(본관 현관 앞 구름 전정 향나무·열주 주목 모두 제거)
        tree_specs = [
            (-34.5, -10.5, 6.8, "korean_pine", (0.55, -0.30), 301),
            (-38.5, -16.5, 7.6, "korean_pine", (0.60, -0.25), 302),
            (-31.5, -21.5, 6.4, "korean_pine", (0.45, -0.35), 303),
            (37.2,  -11.5, 6.5, "korean_pine", (-0.45, -0.30), 401),
            (36.0,  -18.8, 7.2, "korean_pine", (-0.55, -0.25), 402),
        ]
    else:
        # ------------------------------------------------------------------
        # MODERN MODE (6~7기 · 1978~현재):
        # 1. CIRCULAR STONE FOUNTAIN & ROUNDABOUT FLOWERBED (report3 그림3.4)
        #    Centered at X = +0.9, Z_three = +26.0 -> Blender Y = -26.0, dia ~11.2m
        # ------------------------------------------------------------------
        z_f_north = dem_rel(fx, fy + 5.6)  # ~ -4.48m
        z_f_center = dem_rel(fx, fy)       # ~ -5.62m
        z_f_south = dem_rel(fx, fy - 5.6)  # ~ -6.70m

        # Level fountain island deck set cleanly at north rim elevation + 0.15m -> ~ -4.30m!
        # Downhill south side presents a handsome ~2.3m circular dressed granite retaining drum!
        z_deck = round(z_f_north + 0.18, 2)
        z_skirt = round(z_f_south - 2.6, 2)
        z_curb_top = round(z_deck + 0.38, 2)

        # Outer retaining base drum & dressed granite curb ring (R=5.65m)
        b_stone.add_cylinder(fx, fy, z_skirt, z_deck - 1.6, 5.78, 5.72, 36, "granite_dark", tile_m=2.2)
        b_stone.add_cylinder(fx, fy, z_deck - 1.65, z_deck, 5.72, 5.65, 36, "granite", tile_m=2.0)
        add_curved_stone_ring(b_stone, fx, fy, 5.05, 5.65, z_deck - 0.04, z_curb_top, 36, "granite", tile_m=1.6)
        # Outer moulded coping cap ring
        add_curved_stone_ring(b_stone, fx, fy, 4.98, 5.74, z_curb_top - 0.04, z_curb_top + 0.12, 36, "granite", tile_m=1.4)

        # Roundabout evergreen planting ring & granite flagstone walk (R=3.55..5.05m)
        b_stone.add_cylinder(fx, fy, z_deck - 0.05, z_deck + 0.24, 5.08, 5.08, 36, "soil_bed", tile_m=2.0)
        add_curved_stone_ring(b_stone, fx, fy, 3.50, 4.05, z_deck + 0.18, z_deck + 0.30, 32, "plaza_paver", tile_m=1.6)

        # Low clipped evergreen shrub border encircling the fountain island (18 lush organic pads!)
        for k in range(18):
            ang = (2.0 * math.pi * k) / 18.0
            sx = fx + math.cos(ang) * 4.55
            sy = fy + math.sin(ang) * 4.55
            mk = "pine_foliage" if k % 2 == 0 else "pine_foliage_deep"
            add_organic_canopy_pad(b_stone, sx, sy, z_deck + 0.56, 0.72, 0.72, 0.44, mk, seed=500 + k, subdiv=2)

        # Inner Classical Tiered Granite Fountain Basin (R=3.52m)
        z_basin_top = round(z_deck + 0.92, 2)
        z_water = round(z_basin_top - 0.16, 2)
        add_curved_stone_ring(b_stone, fx, fy, 3.06, 3.54, z_deck + 0.20, z_basin_top, 32, "granite", tile_m=1.5)
        add_curved_stone_ring(b_stone, fx, fy, 2.98, 3.64, z_basin_top - 0.04, z_basin_top + 0.13, 32, "granite", tile_m=1.4)
        # Dark basin floor & reflective rippled fountain water disk
        b_stone.add_cylinder(fx, fy, z_deck + 0.16, z_deck + 0.36, 3.10, 3.10, 32, "granite_dark", tile_m=2.0)
        b_stone.add_cylinder(fx, fy, z_water - 0.06, z_water, 3.08, 3.08, 32, "fountain_water", tile_m=2.4)

        # Classical 2-Tier Turned Granite Fountain Pedestal & Tiered Bowls at exact center!
        fountain_profile = [
            (1.18, 0.00),
            (1.15, 0.22),
            (0.92, 0.35),
            (0.68, 0.52),
            (0.46, 0.95),
            (0.56, 1.18),
            (1.52, 1.48),  # Lower wide carved stone bowl
            (1.58, 1.62),
            (1.42, 1.66),
            (0.42, 1.46),
            (0.32, 2.02),
            (0.92, 2.26),  # Upper secondary bowl
            (0.96, 2.38),
            (0.84, 2.41),
            (0.26, 2.24),
            (0.22, 2.66),
            (0.14, 2.86),
            (0.03, 3.04),  # Classical finial spire
        ]
        b_stone.add_lathe(fx, fy, z_deck + 0.34, fountain_profile, 24, "granite", smooth=True, tile_m=1.4)
        # Water sheen inside lower & upper bowls
        b_stone.add_cylinder(fx, fy, z_deck + 1.88, z_deck + 1.94, 1.38, 1.38, 24, "fountain_water", tile_m=1.4)
        b_stone.add_cylinder(fx, fy, z_deck + 2.65, z_deck + 2.70, 0.80, 0.80, 20, "fountain_water", tile_m=1.2)

        # ------------------------------------------------------------------
        # 2. FORECOURT PAVED APRON, PORTE-COCHERE PLANTERS & CURVED RETAINING WALLS (석축·옹벽)
        # ------------------------------------------------------------------
        add_dem_draped_apron(b_stone, dem_rel)

        # Flanking curved granite planter curbs directly beside Daehan Uiwon's arched porte-cochere (daehan_2025.jpg!)
        # Leaves wide open central driveway clear across X ∈ [-4.4 .. +6.2]!
        add_curved_planter_bed(b_stone, [(-14.2, -3.6), (-10.8, -4.8), (-7.4, -5.4), (-5.0, -5.0)], dem_rel, width=2.4, curb_h=0.40)
        add_curved_planter_bed(b_stone, [(6.8, -5.0), (9.4, -5.4), (12.8, -4.8), (16.0, -3.6)], dem_rel, width=2.4, curb_h=0.40)

        # Curved East & South-East Granite Embankment Retaining Wall (석축·옹벽 along front hillside drop)
        east_wall_pts = [
            (36.0, -6.5),
            (32.5, -12.5),
            (27.5, -19.0),
            (21.5, -26.0),
            (15.5, -31.8),
            (10.5, -35.2),
        ]
        add_retaining_wall_curve(b_stone, east_wall_pts, dem_rel, top_above=0.72, bot_below=3.4, thick=0.95, add_posts=True)

        # Curved West & South-West Granite Embankment Retaining Wall (symmetrically framing the forecourt terrace)
        west_wall_pts = [
            (-33.5, -6.8),
            (-29.5, -13.0),
            (-24.5, -19.5),
            (-19.0, -26.5),
            (-13.5, -32.0),
            (-8.8, -35.2),
        ]
        add_retaining_wall_curve(b_stone, west_wall_pts, dem_rel, top_above=0.72, bot_below=3.4, thick=0.95, add_posts=True)

        # ------------------------------------------------------------------
        # 3. SCULPTED KOREAN PINE & JUNIPER GROVE (NEVER blocking entrance arch or clock tower!)
        # ------------------------------------------------------------------
        tree_specs = [
            # Porte-cochere flanking cloud-pruned junipers (directly matching daehan_2025.jpg!)
            (-7.4,  -5.2, 4.1, "cloud_juniper",      (-0.55, -0.25), 101),
            (-11.8, -4.5, 4.9, "cloud_juniper",      (-0.45, -0.20), 102),
            (9.2,   -5.2, 4.3, "cloud_juniper",      (0.55,  -0.25), 103),
            (13.6,  -4.6, 5.1, "cloud_juniper",      (0.45,  -0.20), 104),

            # Wing-flanking tall columnar evergreens (matching daehan_2025.jpg right/left wings!)
            (-19.6, -5.0, 6.8, "columnar_evergreen", (0.0,   0.0),   201),
            (20.6,  -5.0, 6.6, "columnar_evergreen", (0.0,   0.0),   202),
            (-24.8, -5.8, 7.2, "columnar_evergreen", (0.0,   0.0),   203),

            # West Hamchunwon ridge Korean red pine grove (clearly outside west retaining wall!)
            (-34.5, -10.5, 8.6, "korean_pine",       (0.65,  -0.35), 301),
            (-38.5, -16.5, 9.8, "korean_pine",       (0.70,  -0.25), 302),
            (-31.5, -21.5, 7.9, "korean_pine",       (0.55,  -0.45), 303),
            (-35.0, -27.5, 9.2, "korean_pine",       (0.60,  -0.30), 304),
            (-25.5, -29.5, 7.4, "korean_pine",       (0.45,  -0.40), 305),
            (-39.5,  -4.5, 9.4, "korean_pine",       (-0.50,  0.30), 306),

            # East embankment & terrace framing Korean pines (clearly outside east retaining wall & annex_east!)
            (37.2,  -11.5, 7.8, "korean_pine",       (-0.55, -0.35), 401),
            (36.0,  -18.8, 8.9, "korean_pine",       (-0.65, -0.30), 402),
            (29.8,  -25.2, 7.4, "korean_pine",       (-0.45, -0.40), 403),
            (34.5,  -29.5, 8.4, "korean_pine",       (-0.55, -0.25), 404),

            # South driveway gatepost accent sculpted junipers (clearly outside retaining wall gate piers!)
            (-15.8, -34.8, 4.2, "cloud_juniper",     (-0.35, -0.35), 501),
            (17.5,  -34.8, 4.4, "cloud_juniper",     (0.35,  -0.35), 502),
        ]

    for tx, ty, th, style, lean, sd in tree_specs:
        zg = dem_rel(tx, ty)
        add_sculpted_korean_pine(b_trees, tx, ty, zg, height=th, style=style, lean_xy=lean, seed=sd)

    obj_stone = b_stone.build_object(col_root, parent=root)
    obj_trees = b_trees.build_object(col_root, parent=root)

    # Studio preview camera looking NE-to-N across circular fountain/flowerbed & pine grove toward Daehan Uiwon site
    setup_studio(
        col_studio,
        cam_loc=(-32.0, -58.0, 17.5) if is_early else (-34.0, -64.0, 18.0),
        cam_target=(0.5, -20.0, -0.4) if is_early else (2.0, -19.0, -3.5),
        lens=32.0,
        ground_size=180.0,
    )
    sg = bpy.data.objects.get("StudioGround")
    if sg:
        if is_early:
            # Preview-only DEM-draped studio ground (NOT exported into GLB) so render shows true ~0.26m low curb profile!
            bpy.data.objects.remove(sg, do_unlink=True)
            bm_sg = bmesh.new()
            g_nx, g_ny = 36, 28
            for ix in range(g_nx):
                xa = -56.0 + 112.0 * (ix / g_nx)
                xb = -56.0 + 112.0 * ((ix + 1) / g_nx)
                for iy in range(g_ny):
                    ya = -52.0 + 58.0 * (iy / g_ny)
                    yb = -52.0 + 58.0 * ((iy + 1) / g_ny)
                    vs = [
                        bm_sg.verts.new((xa, ya, dem_rel(xa, ya))),
                        bm_sg.verts.new((xb, ya, dem_rel(xb, ya))),
                        bm_sg.verts.new((xb, yb, dem_rel(xb, yb))),
                        bm_sg.verts.new((xa, yb, dem_rel(xa, yb))),
                    ]
                    f = bm_sg.faces.new(vs)
                    f.smooth = True
            me_sg = bpy.data.meshes.new("StudioTerrainPreview_Mesh")
            bm_sg.to_mesh(me_sg)
            bm_sg.free()
            obj_sg = bpy.data.objects.new("StudioGround", me_sg)
            mat_sg = make_pbr_mat("Mat_StudioSand", base_color=(0.68, 0.63, 0.54, 1.0), roughness=0.95)
            me_sg.materials.append(mat_sg)
            col_studio.objects.link(obj_sg)
        else:
            sg.location = (0.0, 0.0, -10.2)

    default_out = "daehan_front_plaza_early" if is_early else "daehan_front_plaza"
    default_render = "daehan_plaza_early_hero" if is_early else "daehan_plaza_hero"
    out_id = os.environ.get("DAEHAN_OUT_ID") or default_out
    render_name = os.environ.get("DAEHAN_RENDER_NAME") or default_render
    res = save_export_render(out_id, root, [obj_stone, obj_trees], render_name=render_name)
    res["mode"] = "early" if is_early else "modern"
    res["origin_asl_m"] = round(z0_asl, 2)
    res["fountain_center_bl"] = [fx, fy, z_deck]
    res["tree_count"] = len(tree_specs)
    return res


if __name__ == "__main__":
    print(build_daehan_front_plaza())
