#!/usr/bin/env python3
"""
Task P3 — Photograph- & Orthophoto-Matched Architectural 3D Models for the 7 Core Modern SNU Hospital Buildings:
  1. r19282599   - 서울대학교병원 본관 (1978 준공 기준, 지하1·지상13층, h=42.9m + 양 끝 수직 탑 47.5m + 중앙 옥탑 48.1m)
                   * seoularchive_H-TRNS-97132-770.jpg (1983.02.10), webzine201709_menu6-24.jpg (1973),
                     commons_Seoul_National_University_Hospital.jpg, commons_Emergency_department...,
                     1989/1996/2020 서울시 정사영상 + report3 73쪽 그림3.3
  2. w415939728  - 어린이병원 (1985, 8층, h=26.4m) — snuh_history03_pop01.jpg 남서 원호 커튼월·간판 + 북동 병동·옥상 녹색 방수
  3. w380863263  - 서울대학교병원 암병원 (2011, 6층, h=22.0m) — snuh_cancer.jpg 동측 정면(회색·노란 사암 외벽·유리벽·간판) + 2014_038.jpg 서측 계단형 청록 커튼월·간판
  4. w1027666925 - 서울대학교 치과병원 (2004, 8층, h=26.4m) — 2020 정사영상 남동 8층 병동(녹색 옥상) + 북측 4단 계단식 청록 유리 아트리움
  5. w304259111  - 의생명연구원 (1998, 11층, h=36.3m) — snuh_history03_pop03.jpg·2014_037.jpg 적갈색 화강석 모서리 코어·하부 백색 4층 기단·상부 리본창·적갈색 옥상
  6. w613332355  - 의학연구혁신센터 (2015, 5층, h=26.31m) — 2020 정사영상 회청색 평지붕·현대 유리·루버 입면
  7. w1027666926 - 중앙장애인 구강진료센터 (8층, h=26.08m) — snuh_children.jpg 회백색 솔리드 양측 코어·중앙 짙은 청회색 커튼월·상부 띠창
"""
import json
import math
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN_REPO_DIR = "/Users/hosan_korea/Work/projects/youtube/daehan_uiwon"
try:
    import bpy
    from mathutils import Vector
    from mathutils.geometry import tessellate_polygon
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import arch_lib
    if not os.path.isdir(arch_lib.TEX_DIR):
        _alt_tex = os.path.join(MAIN_REPO_DIR, "blender", "textures")
        if os.path.isdir(_alt_tex):
            arch_lib.TEX_DIR = _alt_tex
    from arch_lib import (
        ArchMeshBuilder,
        build_shared_materials,
        clear_scene,
        ensure_collection,
        make_pbr_mat,
    )
except ImportError:
    ArchMeshBuilder = object

MODELS_DIR = os.path.join(BASE_DIR, "viewer", "assets", "models")
MANIFEST_PATH = os.path.join(MODELS_DIR, "manifest.json")


def _resolve_sign_dir(rel_path):
    p = os.path.join(BASE_DIR, rel_path)
    if os.path.isdir(p):
        return p
    alt = os.path.join(MAIN_REPO_DIR, rel_path)
    return alt if os.path.isdir(alt) else p


SIGN_DIR_P3 = _resolve_sign_dir(os.path.join("out", "era_fix_20261210", "p3", "sign_textures"))
SIGN_DIR_P4 = _resolve_sign_dir(os.path.join("out", "era_fix_20261210", "p4", "sign_textures"))
SIGN_DIR_P5 = _resolve_sign_dir(os.path.join("out", "era_fix_20261210", "p5", "sign_textures"))
SIGN_DIR_P6 = _resolve_sign_dir(os.path.join("out", "era_fix_20261210", "p6", "sign_textures"))


def srgb_hex_to_lin(hex_str, alpha=1.0):
    s = str(hex_str).lstrip("#")
    def s2l(c):
        v = c / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (s2l(int(s[0:2], 16)), s2l(int(s[2:4], 16)), s2l(int(s[4:6], 16)), alpha)


def make_image_sign_mat(name, png_path, fallback_hex="#d8dcde"):
    mat = make_pbr_mat(name, base_color=srgb_hex_to_lin(fallback_hex), metallic=0.0, roughness=0.48)
    if os.path.exists(png_path):
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        tex = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(png_path, check_existing=True)
        img.colorspace_settings.name = "sRGB"
        try:
            img.pack()
        except Exception:
            pass
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def make_alpha_sign_mat(name, png_path, fallback_hex="#c42828"):
    """RGBA transparent PNG sign material so floating letters sit directly on walls/glass with ZERO box frame."""
    mat = make_pbr_mat(name, base_color=srgb_hex_to_lin(fallback_hex), metallic=0.05, roughness=0.42)
    if os.path.exists(png_path):
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        tex = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(png_path, check_existing=True)
        img.colorspace_settings.name = "sRGB"
        try:
            img.pack()
        except Exception:
            pass
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        for attr, val in (("blend_method", "BLEND"), ("surface_render_method", "BLENDED")):
            try:
                setattr(mat, attr, val)
            except Exception:
                pass
    return mat


def build_modern_materials():
    mats = build_shared_materials()
    mats.update({
        "precast_white": make_pbr_mat("Mat_SNUHPrecastWhite", base_color=srgb_hex_to_lin("#e4e5e0"), roughness=0.78),
        "precast_soffit": make_pbr_mat("Mat_SNUHPrecastSoffit", base_color=srgb_hex_to_lin("#b6b8b3"), roughness=0.84),
        "core_redbrick": make_pbr_mat("Mat_SNUHCoreRedBrick", base_color=srgb_hex_to_lin("#7d3d2f"), roughness=0.84),
        "dark_win": make_pbr_mat("Mat_SNUHDarkWindow", base_color=srgb_hex_to_lin("#202930"), metallic=0.22, roughness=0.18),
        "win_mullion": make_pbr_mat("Mat_SNUHWinMullion", base_color=srgb_hex_to_lin("#c7cac6"), metallic=0.25, roughness=0.45),
        "roof_green_urethane": make_pbr_mat("Mat_SNUHRoofGreen", base_color=srgb_hex_to_lin("#4b7d67"), roughness=0.84),
        "roof_core_brown": make_pbr_mat("Mat_SNUHCoreRoofBrown", base_color=srgb_hex_to_lin("#8d6c5d"), roughness=0.86),
        "podium_roof_gray": make_pbr_mat("Mat_SNUHPodiumRoofGray", base_color=srgb_hex_to_lin("#9a9e9f"), roughness=0.86),
        "podium_wall": make_pbr_mat("Mat_SNUHPodiumWall", base_color=srgb_hex_to_lin("#d7d8d3"), roughness=0.80),
        "alum_frame": make_pbr_mat("Mat_AlumFrameDark", base_color=srgb_hex_to_lin("#383e44"), metallic=0.45, roughness=0.38),
        "alum_silver": make_pbr_mat("Mat_AlumSilver", base_color=srgb_hex_to_lin("#aeb4b8"), metallic=0.50, roughness=0.36),
        "louver_metal": make_pbr_mat("Mat_LouverMetal", base_color=srgb_hex_to_lin("#6e757a"), metallic=0.40, roughness=0.48),
        "heli_pad": make_pbr_mat("Mat_HelipadSurface", base_color=srgb_hex_to_lin("#585a5c"), roughness=0.86),
        "heli_white": make_pbr_mat("Mat_HelipadMarkWhite", base_color=srgb_hex_to_lin("#eceee8"), roughness=0.55),
        # Cancer Hospital (w380863263)
        "cancer_gray": make_pbr_mat("Mat_CancerGrayGranite", base_color=srgb_hex_to_lin("#a7aaa8"), roughness=0.72),
        "cancer_sand": make_pbr_mat("Mat_CancerSandstone", base_color=srgb_hex_to_lin("#cba675"), roughness=0.76),
        "cancer_teal": make_pbr_mat("Mat_CancerTealGlass", base_color=srgb_hex_to_lin("#3a6e72"), metallic=0.22, roughness=0.14),
        "cancer_canopy": make_pbr_mat("Mat_CancerCanopyWhite", base_color=srgb_hex_to_lin("#d8dddf"), metallic=0.25, roughness=0.38),
        "cancer_roof": make_pbr_mat("Mat_CancerRoofLight", base_color=srgb_hex_to_lin("#b6b8ba"), roughness=0.84),
        "cancer_terrace_wood": make_pbr_mat("Mat_CancerTerraceWood", base_color=srgb_hex_to_lin("#8a735e"), roughness=0.86),
        "cancer_sign_east": make_image_sign_mat("Mat_CancerSignEast", os.path.join(SIGN_DIR_P3, "sign_cancer_east.png")),
        "cancer_sign_west": make_image_sign_mat("Mat_CancerSignWest", os.path.join(SIGN_DIR_P3, "sign_cancer_west.png")),
        # Children's Hospital (w415939728) — snuh_history03_pop01.jpg: silver-gray & warm metallic aluminum panels + thin ribbon windows
        "child_silver_warm": make_pbr_mat("Mat_ChildSilverWarm", base_color=srgb_hex_to_lin("#c2bcae"), metallic=0.36, roughness=0.40),
        "child_silver": make_pbr_mat("Mat_ChildSilverPanel", base_color=srgb_hex_to_lin("#d6d9dc"), metallic=0.34, roughness=0.38),
        "child_canopy": make_pbr_mat("Mat_ChildCanopySilver", base_color=srgb_hex_to_lin("#c4c8cc"), metallic=0.40, roughness=0.36),
        "child_ribbon_glass": make_pbr_mat("Mat_ChildRibbonGlass", base_color=srgb_hex_to_lin("#4f6e73"), metallic=0.25, roughness=0.14),
        "child_terra": make_pbr_mat("Mat_ChildTerraTower", base_color=srgb_hex_to_lin("#c0714d"), roughness=0.74),
        "child_cream": make_pbr_mat("Mat_ChildCreamStone", base_color=srgb_hex_to_lin("#dfd8ca"), roughness=0.76),
        "child_sign_sw": make_image_sign_mat("Mat_ChildSignSW", os.path.join(SIGN_DIR_P4, "sign_children_sw.png")),
        # Daehan Center (w1409124974 — snuh_history03_pop01.jpg right orange terracotta building)
        "daehan_ctr_orange": make_pbr_mat("Mat_DaehanCtrOrange", base_color=srgb_hex_to_lin("#d68140"), roughness=0.72),
        "daehan_ctr_groove": make_pbr_mat("Mat_DaehanCtrGroove", base_color=srgb_hex_to_lin("#a85e28"), roughness=0.80),
        "daehan_ctr_sign": make_image_sign_mat("Mat_DaehanCtrSign", os.path.join(SIGN_DIR_P4, "sign_daehan_center.png"), "#d68140"),
        # Emergency Medical Center & SNUH 7th-Era Signs / Construction Materials (P5)
        "er_white_wall": make_pbr_mat("Mat_ERWhiteWall", base_color=srgb_hex_to_lin("#eaedea"), roughness=0.72),
        "er_green_glass": make_pbr_mat("Mat_ERGreenGlass", base_color=srgb_hex_to_lin("#2c6266"), metallic=0.22, roughness=0.20),
        "er_teal_glass": make_pbr_mat("Mat_ERTealGlass", base_color=srgb_hex_to_lin("#1f5359"), metallic=0.18, roughness=0.22),
        "lobby_green_glass": make_pbr_mat("Mat_LobbyGreenGlass", base_color=srgb_hex_to_lin("#607e75"), metallic=0.18, roughness=0.22),
        "lobby_fascia_gray": make_pbr_mat("Mat_LobbyFasciaGray", base_color=srgb_hex_to_lin("#646b6f"), metallic=0.38, roughness=0.44),
        "lobby_steel_dark": make_pbr_mat("Mat_LobbySteelDark", base_color=srgb_hex_to_lin("#6a7074"), metallic=0.45, roughness=0.40),
        "er_sign_vert_red": make_alpha_sign_mat("Mat_ERSignVertRedAlpha", os.path.join(SIGN_DIR_P5, "sign_er_vert_red_alpha.png"), "#b82424"),
        "er_sign_horiz_red": make_alpha_sign_mat("Mat_ERSignHorizRedAlpha", os.path.join(SIGN_DIR_P5, "sign_er_horiz_red_alpha.png"), "#b82424"),
        "er_sign_emergency": make_alpha_sign_mat("Mat_ERSignEmergencyAlpha", os.path.join(SIGN_DIR_P5, "sign_er_emergency_alpha.png"), "#c22424"),
        "er_sign_pediatric": make_image_sign_mat("Mat_ERSignPediatric", os.path.join(SIGN_DIR_P5, "sign_er_pediatric.png"), "#eaedea"),
        "snuh_sign_rooftop": make_alpha_sign_mat("Mat_SNUHSignRooftopAlpha", os.path.join(SIGN_DIR_P5, "sign_snuh_rooftop_alpha.png"), "#3c5870"),
        "snuh_sign_lobby_eng": make_alpha_sign_mat("Mat_SNUHSignLobbyEngAlpha", os.path.join(SIGN_DIR_P6, "sign_snuh_lobby_fascia_p6.png"), "#e8ecee"),
        "cancer_res_sign_vert": make_alpha_sign_mat("Mat_CancerResSignVertAlpha", os.path.join(SIGN_DIR_P6, "sign_cancer_research_vert.png"), "#3a424a"),
        "concrete_raw": make_pbr_mat("Mat_ConcreteRaw1977", base_color=srgb_hex_to_lin("#9b9c97"), roughness=0.90),
        "concrete_dark": make_pbr_mat("Mat_ConcreteDark1977", base_color=srgb_hex_to_lin("#727470"), roughness=0.92),
        "scaffold_gray": make_pbr_mat("Mat_ScaffoldSteel1977", base_color=srgb_hex_to_lin("#676d70"), metallic=0.35, roughness=0.58),
        "crane_yellow": make_pbr_mat("Mat_TowerCraneYellow", base_color=srgb_hex_to_lin("#c9982a"), metallic=0.30, roughness=0.45),
        "shadow_void": make_pbr_mat("Mat_ConstShadowVoid", base_color=srgb_hex_to_lin("#26282a"), roughness=0.95),
        "dental70_concrete": make_pbr_mat("Mat_Dental70Concrete", base_color=srgb_hex_to_lin("#d6d3c9"), roughness=0.80),
        "dental70_roof": make_pbr_mat("Mat_Dental70Roof", base_color=srgb_hex_to_lin("#939696"), roughness=0.88),
        # Biomedical Research Institute (w304259111)
        "bms_red_granite": make_pbr_mat("Mat_BMSRedGranite", base_color=srgb_hex_to_lin("#6e3b33"), roughness=0.62),
        "bms_beige_stone": make_pbr_mat("Mat_BMSBeigeStone", base_color=srgb_hex_to_lin("#cfc7b8"), roughness=0.74),
        "bms_white_podium": make_pbr_mat("Mat_BMSWhitePodium", base_color=srgb_hex_to_lin("#deddd8"), roughness=0.76),
        "bms_roof_brown": make_pbr_mat("Mat_BMSRoofBrown", base_color=srgb_hex_to_lin("#6e5248"), roughness=0.86),
        # Dental & Oral Center & CMI
        "dental_blue_glass": make_pbr_mat("Mat_DentalBlueGlass", base_color=srgb_hex_to_lin("#35586c"), metallic=0.26, roughness=0.14),
        "oral_white_wall": make_pbr_mat("Mat_OralWhiteWall", base_color=srgb_hex_to_lin("#dfe1de"), roughness=0.76),
        "oral_dark_glass": make_pbr_mat("Mat_OralDarkGlass", base_color=srgb_hex_to_lin("#2d3f4d"), metallic=0.28, roughness=0.16),
        "oral_roof_gray": make_pbr_mat("Mat_OralRoofGray", base_color=srgb_hex_to_lin("#686a6d"), roughness=0.86),
        "cmi_roof_slate": make_pbr_mat("Mat_CMIRoofSlate", base_color=srgb_hex_to_lin("#5d717b"), roughness=0.84),
    })
    return mats


def load_buildings_map():
    with open(os.path.join(BASE_DIR, "viewer", "data", "buildings.json"), "r", encoding="utf-8") as f:
        return {b["id"]: b for b in json.load(f)}


def clean_polygon_ccw(raw_plan, center):
    cx, cz = center
    pts = [(float(p[0] - cx), float(-(p[1] - cz))) for p in raw_plan]
    if len(pts) >= 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-4:
        pts.pop()
    dedup = []
    for p in pts:
        if not dedup or math.hypot(p[0] - dedup[-1][0], p[1] - dedup[-1][1]) > 0.10:
            dedup.append(p)
    if len(dedup) >= 2 and math.hypot(dedup[0][0] - dedup[-1][0], dedup[0][1] - dedup[-1][1]) < 0.10:
        dedup.pop()
    area2 = sum(dedup[i][0] * dedup[(i + 1) % len(dedup)][1] - dedup[(i + 1) % len(dedup)][0] * dedup[i][1] for i in range(len(dedup)))
    if area2 < 0.0:
        dedup.reverse()
    return dedup


def add_poly_prism(b: ArchMeshBuilder, pts, z0, z1, side_mk, top_mk=None, bot_mk=None, tile_u=9.0, tile_v=13.2):
    n = len(pts)
    if n < 3 or z1 <= z0 + 1e-4:
        return
    cum_u = 0.0
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 1e-4:
            continue
        u0, u1 = cum_u / tile_u, (cum_u + elen) / tile_u
        v0, v1 = z0 / tile_v, z1 / tile_v
        b.add_quad_uv((x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1), side_mk, (u0, v0), (u1, v0), (u1, v1), (u0, v1))
        cum_u += elen
    tris = tessellate_polygon([[Vector((p[0], p[1], 0.0)) for p in pts]])
    if top_mk is not None:
        for i0, i1, i2 in tris:
            p0, p1, p2 = pts[i0], pts[i1], pts[i2]
            if (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]) < 0:
                p1, p2 = p2, p1
            b.add_tri_uv((p0[0], p0[1], z1), (p1[0], p1[1], z1), (p2[0], p2[1], z1), top_mk, (p0[0] / 6, p0[1] / 6), (p1[0] / 6, p1[1] / 6), (p2[0] / 6, p2[1] / 6))
    if bot_mk is not None:
        for i0, i1, i2 in tris:
            p0, p1, p2 = pts[i0], pts[i1], pts[i2]
            if (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]) > 0:
                p1, p2 = p2, p1
            b.add_tri_uv((p0[0], p0[1], z0), (p1[0], p1[1], z0), (p2[0], p2[1], z0), bot_mk, (p0[0] / 6, p0[1] / 6), (p1[0] / 6, p1[1] / 6), (p2[0] / 6, p2[1] / 6))


def add_edge_strip(b: ArchMeshBuilder, x0, y0, x1, y1, z0, z1, d_in, d_out, mat_key, tile_m=2.8, ext_ends=0.0):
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
    b.add_oriented_box(cx, cy, cz, elen + ext_ends * 2.0, d_in + d_out, z1 - z0, rot_z, mat_key, tile_m=tile_m)


def export_glb_only(bid, root, objs):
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
        export_image_format="AUTO",
        export_jpeg_quality=85,
        export_texcoords=True,
        export_normals=True,
    )
    print(f"Exported {bid}.glb ({os.path.getsize(glb_path) // 1024} KB)")
    # Build-time coplanar/near-coplanar face check (catches buried roofs & <10cm wall Z-fighting on export)
    checker = os.path.join(BASE_DIR, "scripts", "check_glb_coplanar.py")
    if os.path.exists(checker):
        sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))
        try:
            import check_glb_coplanar as _cgc
            gate = _cgc.check_gate(glb_path, min_gap=0.10)
            print(f"[coplanar-check] {bid}.glb: ok={gate['ok']}, major(>=50m2,<10cm)={len(gate['major'])}, upper_roof(>=5m2,<10cm)={len(gate['upperRoof'])}")
            for v in gate["major"][:5]:
                print(f"  WARN major: {v['orient']} gap={v['gapCm']}cm area={v['overlapAreaM2']}m2 {v['matA']} <-> {v['matB']}")
            for v in gate["upperRoof"][:5]:
                print(f"  WARN roof : {v['orient']} gap={v['gapCm']}cm area={v['overlapAreaM2']}m2 y={v['yRangeM']} {v['matA']} <-> {v['matB']}")
        except Exception as _exc:
            print(f"[coplanar-check] skipped: {_exc}")


# ==============================================================================
# 1. 서울대학교병원 본관 시대별 3종 분리:
#    - r19282599_1977_const (5기 · 1973~1977 공사 중 골조·비계·타워크레인, 간판·유리증축 없음)
#    - r19282599_1978       (6기 · 1978.10 준공 백색 프리캐스트 쌍Y자 원형, 간판·유리증축 없음)
#    - r19282599            (7기 · 현재 모습: 남측 곡면 유리 로비·옥상 간판·남동 응급의료센터 청록 유리 및 붉은 간판)
# ==============================================================================
def build_snuh_main_variant(bldg_rec, mode="present_2025"):
    bid = bldg_rec["id"]
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection(f"SNUH_{bid}")
    root = bpy.data.objects.new(f"{bid}_Root", None)
    col.objects.link(root)

    is_const = (mode == "const_1977")
    is_present = (mode == "present_2025")

    cx0, cz0 = bldg_rec["center"]  # [11.93, -130.54]
    lx = lambda wx: float(wx - cx0)
    ly = lambda wz: float(-(wz - cz0))

    pts_osm = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    gY = float(bldg_rec["groundY"])
    minY = float(bldg_rec.get("minGroundY", gY))
    skirt_z = round(min(-4.5, (minY - gY) - 2.6), 2)

    b = ArchMeshBuilder(f"{bid}_Arch", mats)

    with open(os.path.join(BASE_DIR, "viewer", "data", "dem_grid.json"), "r", encoding="utf-8") as df:
        dem_d = json.load(df)

    def local_ground_z(wx, wz):
        bm = dem_d["bounds_m"]
        nx_d, nz_d = dem_d["nx"], dem_d["nz"]
        fx = max(0.0, min(nx_d - 1.0001, ((wx - bm["x_min"]) / (bm["x_max"] - bm["x_min"])) * (nx_d - 1)))
        fz = max(0.0, min(nz_d - 1.0001, ((wz - bm["z_min"]) / (bm["z_max"] - bm["z_min"])) * (nz_d - 1)))
        ix, iz = int(fx), int(fz)
        tx_f, tz_f = fx - ix, fz - iz
        hd = dem_d["heights"]
        dem_y = (hd[iz * nx_d + ix] * (1 - tx_f) + hd[iz * nx_d + ix + 1] * tx_f) * (1 - tz_f) + (hd[(iz + 1) * nx_d + ix] * (1 - tx_f) + hd[(iz + 1) * nx_d + ix + 1] * tx_f) * tz_f
        return dem_y - gY

    # Material mapping by era mode
    mat_precast = "concrete_raw" if is_const else "precast_white"
    mat_soffit = "concrete_dark" if is_const else "precast_soffit"
    mat_podium = "concrete_raw" if is_const else "podium_wall"
    mat_window = "shadow_void" if is_const else "dark_win"
    mat_roof_wing = "concrete_raw" if is_const else "roof_green_urethane"
    mat_roof_core = "concrete_dark" if is_const else "roof_core_brown"
    mat_core_brick = "concrete_dark" if is_const else "core_redbrick"

    podium_h = 7.40
    podium_bot = -11.50
    # 5th era (const_1977): bldg_rec["plan"] already carries the 1989-orthophoto 1978 original South/East podium & construction West edge (x=-58.5).
    # 6th/7th eras: clip East SE ER zone at wx=57.5 and (in 7th era) clip South-Central lobby recess back to wz=-97.5 so the curved green-glass rotunda is exposed.
    if is_const:
        pts_pod = list(pts_osm)
    else:
        pts_pod = []
        for px_l, py_l in pts_osm:
            wx_v = px_l + cx0
            wz_v = -py_l + cz0
            if wx_v > 57.5 and -116.5 < wz_v < -84.0:
                pts_pod.append((lx(57.5), py_l))
            elif is_present and -25.8 < wx_v < 30.2 and wz_v > -97.5:
                pts_pod.append((px_l, ly(-97.5)))
            else:
                pts_pod.append((px_l, py_l))

    add_poly_prism(b, pts_pod, skirt_z, podium_bot, "granite_dark", bot_mk="granite_dark", tile_u=4.5, tile_v=3.5)
    # FIX (P5 Item 5): Use solid architectural precast wall as podium base instead of giant black window prism,
    # then articulate with crisp narrow recessed horizontal window ribbons (eliminating the giant black checkerboard grid!).
    add_poly_prism(b, pts_pod, podium_bot, podium_h, mat_podium, top_mk=("concrete_raw" if is_const else "podium_roof_gray"), tile_u=8.0, tile_v=13.2)

    n_p = len(pts_pod)
    podium_fl_levels = (-9.6, -6.4, -3.2, 0.0, 3.7)
    for i in range(n_p):
        x0, y0 = pts_pod[i]
        x1, y1 = pts_pod[(i + 1) % n_p]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.35:
            continue
        wx_m = (x0 + x1) * 0.5 + cx0
        wz_m = -(y0 + y1) * 0.5 + cz0
        if is_present and wx_m > 56.5 and -102.0 < wz_m < -82.0:
            continue
        gz_edge = min(local_ground_z(wx_m, wz_m), podium_h - 1.60)
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)
        # Granite base plinth at terrain contact
        add_edge_strip(b, x0, y0, x1, y1, gz_edge - 0.8, gz_edge + 0.70, 0.54, 0.42, "granite", tile_m=3.5, ext_ends=0.10)
        # Roof parapet coping band at +7.40m (ASL 62.90m, base of 3F ward tower)
        add_edge_strip(b, x0, y0, x1, y1, podium_h - 0.55, podium_h + 0.45, 0.54, 0.56, mat_precast, tile_m=3.2, ext_ends=0.12)
        # Horizontal floor ribbons: crisp narrow window strips (1.15m tall) framed by wide precast spandrels (2.15m)
        for zb in podium_fl_levels:
            win_b = zb + 1.05
            win_t = zb + 2.25
            if win_t > gz_edge + 0.9 and win_b < podium_h - 0.65:
                add_edge_strip(b, x0, y0, x1, y1, max(gz_edge + 0.75, win_b), min(podium_h - 0.60, win_t), 0.22, 0.15, mat_window, tile_m=3.0, ext_ends=-0.12)
                # Subtle horizontal precast ledge above and below ribbon
                add_edge_strip(b, x0, y0, x1, y1, zb - 0.05, zb + 1.05, 0.38, 0.29, mat_podium, tile_m=3.2, ext_ends=0.06)
        # Subtle vertical structural piers along long faces (stopped cleanly below roof parapet coping)
        if elen >= 6.0:
            nb = max(2, int(round(elen / 6.2)))
            z_start = gz_edge + 0.72
            h_pier = (podium_h - 0.58) - z_start
            if h_pier > 1.2:
                for k in range(nb + 1):
                    px = x0 + (x1 - x0) * (k / nb) + nx * (-0.04)
                    py = y0 + (y1 - y0) * (k / nb) + ny * (-0.04)
                    b.add_oriented_box(px, py, z_start + h_pier * 0.5, 0.48, 0.68, h_pier, rot_z, mat_podium, 2.8)

    # ==========================================================================
    # A2. 7TH ERA ONLY (present_2025): South Curved Green-Glass Main Lobby Rotunda,
    #     SE Emergency Medical Center (Teal Glass Box + Unframed Vertical Red Wall Sign),
    #     Rooftop Hangul Sign, and Repositioned North Skybridge (ZERO camera clipping!)
    #     (Coordinates shifted relative to true South Plaza datum gY = 55.50m ASL)
    # ==========================================================================
    if is_present:
        # 1. South Low Wide Glass-Box Main Lobby with Overhead Steel Pergola Trellis & Upper Fascia Sign
        #    (Task P6 Item 4: exact match to 2012 commons_Seoul_National_University_Hospital.jpg & 2014 photo!)
        #    - Wide gently bowed glass box: wx [-25.1 .. +29.5]
        #    - Low 3-story height: local Z = -3.20 .. +10.60m (~10.6m above plaza at Z=0.0m, flush with 4F base exposing 9 full ward floors 4F..12F + 13F!)
        #    - Solid gray aluminum upper fascia (Z = +10.45 .. +11.42m) carrying 'SEOUL NATIONAL UNIVERSITY HOSPITAL' lettering
        #    - Open structural steel louver/pergola shade trellis (철골 차양) projecting forward above the fascia (Z = +11.42 .. +12.60m)
        #    - Wide flat drop-off entrance canopy below (Z = +3.75 .. +4.27m, ~3.8m above plaza) with slim steel columns
        lob_x0, lob_x1 = -25.1, 29.5
        lob_xm = 0.5 * (lob_x0 + lob_x1)
        lob_hw = 0.5 * (lob_x1 - lob_x0)
        lob_z0 = -3.20
        lob_z1 = 10.60
        lob_fascia_top = 11.42
        n_seg_lob = 24

        def lobby_front_wz(wx_val):
            # Matches surveyed OSM r19282599 vertices v15..v20: (-25.1,-86.4) -> (2.2,-81.7) -> (29.5,-86.4)
            t_n = (wx_val - lob_xm) / lob_hw  # -1..+1
            return -86.4 + 4.7 * max(0.0, 1.0 - t_n * t_n)

        front_pts = []
        for k in range(n_seg_lob + 1):
            wx_k = lob_x0 + (lob_x1 - lob_x0) * (k / n_seg_lob)
            front_pts.append((lx(wx_k), ly(lobby_front_wz(wx_k)), wx_k, lobby_front_wz(wx_k)))

        lob_poly = [(p[0], p[1]) for p in front_pts] + [(lx(lob_x1), ly(-98.35)), (lx(lob_x0), ly(-98.35))]
        area2_l = sum(lob_poly[i][0] * lob_poly[(i + 1) % len(lob_poly)][1] - lob_poly[(i + 1) % len(lob_poly)][0] * lob_poly[i][1] for i in range(len(lob_poly)))
        if area2_l < 0:
            lob_poly.reverse()
        # Main low wide glass box volume
        add_poly_prism(b, lob_poly, lob_z0, lob_z1, "lobby_green_glass", top_mk="podium_roof_gray", tile_u=4.0, tile_v=3.5)
        # Interior dark floor slab strips slightly inside glass for multi-floor depth
        for z_sl in (4.20, 7.10, 9.65):
            for i in range(n_seg_lob):
                ax0, ay0, _, _ = front_pts[i]
                ax1, ay1, _, _ = front_pts[i + 1]
                add_edge_strip(b, ax0, ay0 + 0.35, ax1, ay1 + 0.35, z_sl - 0.18, z_sl + 0.18, 0.45, 0.05, "dark_win", 2.0, 0.02)

        # Crisp dense vertical silver mullions (24 bays) + 6 horizontal glass transoms + solid gray aluminum top fascia
        for i in range(n_seg_lob + 1):
            ax, ay, wx_i, wz_i = front_pts[i]
            b.add_box(ax - 0.07, ax + 0.07, ay - 0.10, ay + 0.08, lob_z0, lob_fascia_top, "alum_silver", 1.5)
        for i in range(n_seg_lob):
            ax0, ay0, _, _ = front_pts[i]
            ax1, ay1, _, _ = front_pts[i + 1]
            # 6 horizontal curtainwall transoms above canopy (matching 2012 photo grid)
            for zm in (4.40, 5.45, 6.50, 7.55, 8.60, 9.65):
                add_edge_strip(b, ax0, ay0, ax1, ay1, zm, zm + 0.12, 0.05, 0.14, "alum_silver", 2.0, 0.04)
            # Solid gray-silver top fascia band (Z = 10.45 .. 11.42m)
            add_edge_strip(b, ax0, ay0, ax1, ay1, lob_z1 - 0.15, lob_fascia_top, 0.25, 0.24, "lobby_fascia_gray", 2.5, 0.05)
            # Crisp thin metallic drip rim at top and bottom of fascia (14cm above fascia top -> zero coplanar overlap)
            add_edge_strip(b, ax0, ay0, ax1, ay1, lob_fascia_top - 0.06, lob_fascia_top + 0.14, 0.38, 0.38, "alum_silver", 2.0, 0.05)

        # Side East & West return walls of low glass box (visible in 2014 photo left side!)
        for sx_w in (lob_x0, lob_x1):
            sx_l = lx(sx_w)
            sy_f, sy_b = ly(lobby_front_wz(sx_w)), ly(-98.0)
            for zm in (4.40, 5.45, 6.50, 7.55, 8.60, 9.65):
                b.add_box(sx_l - 0.12, sx_l + 0.12, min(sy_f, sy_b), max(sy_f, sy_b), zm, zm + 0.12, "alum_silver", 2.0)
            b.add_box(sx_l - 0.22, sx_l + 0.22, min(sy_f, sy_b), max(sy_f, sy_b), lob_z1 - 0.15, lob_fascia_top, "lobby_fascia_gray", 2.5)
            for ks in range(1, 6):
                yk = sy_f + (sy_b - sy_f) * (ks / 6.0)
                b.add_box(sx_l - 0.10, sx_l + 0.10, yk - 0.07, yk + 0.07, lob_z0, lob_fascia_top, "alum_silver", 1.5)

        # 'SEOUL NATIONAL UNIVERSITY HOSPITAL' lettering mounted directly on the upper aluminum fascia (2012 & 2014 photos!)
        # Span across segments k=6..18 (wx ~ -9.8 .. +14.4, centered on front fascia)
        k_s0, k_s1 = 6, 18
        for k in range(k_s0, k_s1):
            ax0, ay0, _, _ = front_pts[k]
            ax1, ay1, _, _ = front_pts[k + 1]
            dx_s, dy_s = ax1 - ax0, ay1 - ay0
            elen_s = math.hypot(dx_s, dy_s)
            nx_s, ny_s = dy_s / elen_s, -dx_s / elen_s  # outward South normal
            u0 = (k - k_s0) / (k_s1 - k_s0)
            u1 = (k + 1 - k_s0) / (k_s1 - k_s0)
            off_s = 0.36
            b.add_quad_uv(
                (ax0 + nx_s * off_s, ay0 + ny_s * off_s, lob_z1 - 0.06),
                (ax1 + nx_s * off_s, ay1 + ny_s * off_s, lob_z1 - 0.06),
                (ax1 + nx_s * off_s, ay1 + ny_s * off_s, lob_fascia_top - 0.08),
                (ax0 + nx_s * off_s, ay0 + ny_s * off_s, lob_fascia_top - 0.08),
                "snuh_sign_lobby_eng", (u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0),
            )

        # Open structural steel pergola / louver sunshade trellis (철골 차양) above the lobby fascia (Z = 11.42 .. 12.60m)!
        z_tr_top = 12.60
        for k in range(0, n_seg_lob + 1, 2):
            ax, ay, wx_k, wz_k = front_pts[k]
            # Vertical steel support posts on roof edge
            b.add_box(ax - 0.10, ax + 0.10, ay - 0.10, ay + 0.10, lob_fascia_top, z_tr_top, "lobby_steel_dark", 1.5)
            b.add_box(ax - 0.10, ax + 0.10, ay + 3.8, ay + 4.0, lob_z1, z_tr_top, "lobby_steel_dark", 1.5)
            # Cantilevered steel I-beam rafter projecting 2.5m forward (-Y is South) and 4.6m back over roof (+Y)
            b.add_box(ax - 0.09, ax + 0.09, ay - 2.55, ay + 4.60, z_tr_top - 0.22, z_tr_top + 0.04, "alum_silver", 2.0)
        # 5 continuous parallel horizontal louver purlins running along the curved pergola roof
        for off_p in (-2.35, -1.25, -0.15, 1.15, 2.55, 4.05):
            for i in range(n_seg_lob):
                ax0, ay0, _, _ = front_pts[i]
                ax1, ay1, _, _ = front_pts[i + 1]
                add_edge_strip(b, ax0, ay0 + off_p, ax1, ay1 + off_p, z_tr_top - 0.04, z_tr_top + 0.10, 0.08, 0.08, "alum_silver", 2.0, 0.04)

        # Wide flat drop-off entrance canopy projecting South over driveway (Z = 3.75..4.27m)
        can_z = 3.75
        can_front_pts = []
        for k in range(n_seg_lob + 1):
            wx_k = (lob_x0 + 0.5) + ((lob_x1 + 0.5) - (lob_x0 + 0.5)) * (k / n_seg_lob)
            can_front_pts.append((lx(wx_k), ly(lobby_front_wz(wx_k) + 6.4)))
        can_poly = can_front_pts + [(front_pts[-1][0], front_pts[-1][1] + 0.5), (front_pts[0][0], front_pts[0][1] + 0.5)]
        area2_c = sum(can_poly[i][0] * can_poly[(i + 1) % len(can_poly)][1] - can_poly[(i + 1) % len(can_poly)][0] * can_poly[i][1] for i in range(len(can_poly)))
        if area2_c < 0:
            can_poly.reverse()
        add_poly_prism(b, can_poly, can_z, can_z + 0.52, "alum_silver", top_mk="lobby_fascia_gray", bot_mk="er_white_wall", tile_u=3.0, tile_v=1.5)
        # Slim round steel columns supporting wide entrance canopy
        for k in (1, 5, 9, 12, 15, 19, 23):
            cx_c, cy_c = can_front_pts[k]
            b.add_cylinder(cx_c, cy_c + 1.2, lob_z0, can_z, 0.24, 0.24, 10, "alum_silver")
        # Dark recessed automatic glass entrance doors under canopy
        b.add_box(lx(-16.0), lx(20.0), ly(-82.5), ly(-85.0), lob_z0, can_z - 0.05, "dark_win", 2.0)

        # 2. South-East Emergency Medical Center Wing on exact surveyed OSM footprint v27..v29 (wx 57.5..76.24, wz -97.0..-86.0)
        er_x0, er_x1 = lx(57.5), lx(76.24)
        er_y0, er_y1 = ly(-86.0), ly(-97.0)  # er_y0 is South, er_y1 is North (larger local Y)
        er_bot = -11.50
        er_top = 12.60  # World Y = 68.10m (~23m above East road Y=45.2m, matches both 2014 ER photo & snuh_children.jpg!)
        # Main large smooth bright white ER building volume (NO narrow frame box on East wall!)
        b.add_box(er_x0, er_x1, er_y0, er_y1, er_bot, er_top, "er_white_wall", 3.5)
        # Clean rooftop parapet rim & recessed roof mechanical penthouse (seen on top of white ER wing in snuh_children.jpg)
        b.add_box(er_x0 + 2.0, er_x1 - 3.2, er_y0 + 1.4, er_y1 - 1.2, er_top, er_top + 2.8, "podium_wall", 2.5)
        b.add_box(er_x0 - 0.06, er_x1 + 0.06, er_y0 - 0.06, er_y1 + 0.06, er_top - 0.12, er_top + 0.26, "alum_silver", 2.0)

        # East face (wx = 76.24 -> er_x1, snuh_children.jpg):
        #   - Wide unbroken bright white wall from South (wz=-86.0) to wz=-93.4
        #   - Floating vertical red 3D Hangul letters '응급의료센터' directly on the large white wall (transparent RGBA, NO border/frame!)
        sign_y_s, sign_y_n = ly(-87.6), ly(-91.8)
        b.add_quad_uv(
            (er_x1 + 0.13, sign_y_s, -2.1),
            (er_x1 + 0.13, sign_y_n, -2.1),
            (er_x1 + 0.13, sign_y_n, er_top - 1.0),
            (er_x1 + 0.13, sign_y_s, er_top - 1.0),
            "er_sign_vert_red", (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0),
        )
        # Narrow 5-pane dark teal vertical window shaft to the right (North) of the white sign wall (wz -93.6..-95.3)
        win_y_s, win_y_n = ly(-93.6), ly(-95.3)
        b.add_box(er_x1 - 0.16, er_x1 + 0.14, win_y_s, win_y_n, -5.2, er_top - 0.8, "er_teal_glass", 1.5)
        for zw_b in (-2.2, 1.2, 4.6, 8.0):
            b.add_box(er_x1 - 0.02, er_x1 + 0.26, win_y_s - 0.04, win_y_n + 0.04, zw_b, zw_b + 0.16, "alum_silver", 1.0)
        # Lower silver-and-teal glass curtainwall extension immediately North (wx 64.0..76.3, wz -105.5..-97.0, Z -11.5..+6.80)
        eg_x0, eg_x1 = lx(64.0), lx(76.30)
        eg_y0, eg_y1 = ly(-97.0), ly(-105.5)
        eg_top = 6.80
        b.add_box(eg_x0, eg_x1, eg_y0, eg_y1, er_bot, eg_top, "er_green_glass", 2.5)
        b.add_box(eg_x0 - 0.10, eg_x1 + 0.12, eg_y0 - 0.10, eg_y1 + 0.10, eg_top - 0.45, eg_top + 0.25, "alum_silver", 2.5)
        for z_m in (-3.8, -0.4, 3.0):
            b.add_box(eg_x1 - 0.04, eg_x1 + 0.10, eg_y0, eg_y1, z_m, z_m + 0.16, "alum_silver", 1.5)
        # Ground-level pedestrian canopy along ER East walkway
        b.add_box(er_x1, er_x1 + 2.4, er_y0 + 0.4, er_y1 - 0.4, -5.0, -4.65, "er_green_glass", 2.0)

        # South face of ER wing (wz = -86.0 -> er_y0, 2014 Emergency photo!):
        tg_x0, tg_x1 = lx(59.5), lx(72.8)
        tg_y_front = er_y0 - 0.65
        tg_top = 12.00
        b.add_box(tg_x0, tg_x1, tg_y_front, er_y0 + 0.2, -4.4, tg_top, "er_teal_glass", 2.5)
        # Projecting angled top stone cornice above teal glass box (2014 photo)
        b.add_box(tg_x0 - 0.4, tg_x1 + 0.4, tg_y_front - 0.55, er_y0 + 0.2, tg_top, tg_top + 0.95, "podium_wall", 2.5)
        # Silver aluminum curtainwall grid (5 columns x 4 horizontal transoms)
        for ix_m in range(6):
            xm = tg_x0 + (tg_x1 - tg_x0) * (ix_m / 5.0)
            b.add_box(xm - 0.08, xm + 0.08, tg_y_front - 0.14, tg_y_front + 0.16, -4.4, tg_top + 0.05, "alum_silver", 1.0)
        for zm_er in (-4.3, -0.2, 3.9, 8.0, tg_top - 0.05):
            b.add_box(tg_x0 - 0.08, tg_x1 + 0.08, tg_y_front - 0.14, tg_y_front + 0.16, zm_er - 0.08, zm_er + 0.08, "alum_silver", 1.0)
        # Horizontal red '응급의료센터' floating directly on the teal glass box (Z = 8.05..10.85)
        b.add_quad_uv(
            (lx(60.2), tg_y_front - 0.26, 8.05),
            (lx(72.1), tg_y_front - 0.26, 8.05),
            (lx(72.1), tg_y_front - 0.26, 10.85),
            (lx(60.2), tg_y_front - 0.26, 10.85),
            "er_sign_horiz_red", (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0),
        )
        # Protruding silver ambulance entrance canopy (wx 58.2..74.0, wz -86.0..-79.8, Z = -4.45..-3.60)
        ec_y0 = er_y0 - 6.2
        b.add_box(lx(58.2), lx(74.0), ec_y0, er_y0 + 0.2, -4.45, -3.60, "alum_silver", 2.2)
        # Red 'EMERGENCY' lettering directly on front fascia of canopy (facing South)
        b.add_quad_uv(
            (lx(62.2), ec_y0 - 0.05, -4.38),
            (lx(70.0), ec_y0 - 0.05, -4.38),
            (lx(70.0), ec_y0 - 0.05, -3.68),
            (lx(62.2), ec_y0 - 0.05, -3.68),
            "er_sign_emergency", (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0),
        )
        # Two smooth diagonal steel tie-rods suspending canopy from curtainwall (2014 photo signature!)
        for rx_w in (61.2, 71.2):
            r_x = lx(rx_w)
            n_seg = 28
            for ks in range(n_seg):
                t0, t1 = ks / n_seg, (ks + 1) / n_seg
                ya, za = tg_y_front + (ec_y0 + 0.8 - tg_y_front) * t0, 2.2 + (-3.6 - 2.2) * t0
                yb, zb = tg_y_front + (ec_y0 + 0.8 - tg_y_front) * t1, 2.2 + (-3.6 - 2.2) * t1
                b.add_box(r_x - 0.065, r_x + 0.065, min(ya, yb) - 0.06, max(ya, yb) + 0.06, min(za, zb) - 0.06, max(za, zb) + 0.06, "alum_silver", 1.0)
        # Glazed ambulance entrance doors under canopy (Z = -8.4..-4.45)
        b.add_box(lx(60.5), lx(71.8), er_y0 - 0.15, er_y0 + 0.2, -8.4, -4.45, "dark_win", 2.0)
        # Right white pier '소아응급센터' sign (seen on right white wall in 2014 photo)
        b.add_quad_uv(
            (lx(73.1), er_y0 - 0.06, -3.40),
            (lx(76.0), er_y0 - 0.06, -3.40),
            (lx(76.0), er_y0 - 0.06, -2.30),
            (lx(73.1), er_y0 - 0.06, -2.30),
            "er_sign_pediatric", (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0),
        )

        # East podium north-of-ER connector wing (kept cleanly North of wz = -114.5)
        ep_x0, ep_x1 = lx(60.5), lx(88.8)
        ep_y0, ep_y1 = ly(-114.5), ly(-119.5)
        b.add_box(ep_x0, ep_x1, ep_y0, ep_y1, er_bot, 7.90, "podium_wall", 3.5)

        # Overhead Skybridge cleanly positioned at wz = -118.5 (World Y = 58.30m)
        br_rot = math.atan2(ly(-114.5) - ly(-122.0), lx(102.5) - lx(89.5))
        b.add_oriented_box(lx(96.0), ly(-118.2), 2.80, 15.2, 3.8, 2.90, br_rot, "er_green_glass", 2.5)
        b.add_oriented_box(lx(96.0), ly(-118.2), 1.18, 15.5, 4.1, 0.34, br_rot, "child_silver", 2.5)
        b.add_oriented_box(lx(96.0), ly(-118.2), 4.42, 15.5, 4.1, 0.34, br_rot, "child_silver", 2.5)

    # B. North Central Rear Block with Rooftop Helipad (wz -182.8..-144.0, 8F -> Z = 26.60m, ASL 82.10m)
    nh_x0, nh_x1 = lx(-9.4), lx(13.2)
    nh_y0, nh_y1 = ly(-144.2), ly(-182.7)
    nh_top = 26.60
    b.add_box(min(nh_x0, nh_x1), max(nh_x0, nh_x1), min(nh_y0, nh_y1), max(nh_y0, nh_y1), podium_h - 0.2, nh_top - 0.25, mat_window, 4.0)
    for fl in range(1, 7):
        zf = podium_h + fl * 3.20
        sp_top = min(zf + 0.55, nh_top - 0.05)
        b.add_box(min(nh_x0, nh_x1) - 0.35, max(nh_x0, nh_x1) + 0.35, min(nh_y0, nh_y1) - 0.35, max(nh_y0, nh_y1) + 0.35, zf - 0.65, sp_top, mat_precast, 3.5)
    hx_lo, hx_hi = min(nh_x0, nh_x1) + 0.4, max(nh_x0, nh_x1) - 0.4
    hy_mid = ly(-166.0)
    b.add_box(hx_lo, hx_hi, min(nh_y0, nh_y1) + 0.4, hy_mid, nh_top - 0.05, nh_top + 0.25, mat_roof_wing, 4.0)
    if not is_const:
        b.add_box(hx_lo, hx_hi, hy_mid, max(nh_y0, nh_y1) - 0.4, nh_top - 0.05, nh_top + 0.45, "heli_pad", 4.0)
        hcx, hcy = (hx_lo + hx_hi) * 0.5, (hy_mid + max(nh_y0, nh_y1) - 0.4) * 0.5
        # Hollow 24-segment white ring (zero stacked coplanar inner/outer cylinders) + H-mark cleanly 17cm above helipad deck
        n_ring = 24
        r_in_h, r_out_h = 4.8, 5.6
        z_hr0, z_hr1 = nh_top + 0.45, nh_top + 0.62
        for kr in range(n_ring):
            a0 = 2.0 * math.pi * kr / n_ring
            a1 = 2.0 * math.pi * (kr + 1) / n_ring
            am = 0.5 * (a0 + a1)
            rm = 0.5 * (r_in_h + r_out_h)
            seg_len = 2.0 * r_out_h * math.sin(math.pi / n_ring) + 0.08
            b.add_oriented_box(
                hcx + rm * math.cos(am), hcy + rm * math.sin(am), 0.5 * (z_hr0 + z_hr1),
                seg_len, r_out_h - r_in_h, z_hr1 - z_hr0, am + math.pi * 0.5, "heli_white", 2.0,
            )
        b.add_box(hcx - 1.9, hcx - 1.2, hcy - 2.4, hcy + 2.4, z_hr0, z_hr1, "heli_white")
        b.add_box(hcx + 1.2, hcx + 1.9, hcy - 2.4, hcy + 2.4, z_hr0, z_hr1, "heli_white")
        b.add_box(hcx - 1.2, hcx + 1.2, hcy - 0.35, hcy + 0.35, z_hr0, z_hr1, "heli_white")
    else:
        b.add_box(hx_lo, hx_hi, hy_mid, max(nh_y0, nh_y1) - 0.4, nh_top - 0.05, nh_top + 0.25, "concrete_raw", 4.0)

    # C. 13-story Hospital Wings (above South Plaza datum 55.50m ASL:
    #    1F-2F podium 0..7.40m, 3F-12F 10 floors x 3.20m = 7.40..39.40m, 13F roof slab 42.00m + parapet 42.95m -> ASL 98.45m!)
    H_MAIN = 42.00
    FL_H = 3.20
    Z_12_TOP = podium_h + 10 * FL_H  # 39.40m (ASL 94.90m)

    def build_13f_wing(wx_knuckle, wz_knuckle, wx_tip, wz_tip, wing_w=14.4, tower_side_sign=1.0, add_scaffold=False):
        xA, yA = lx(wx_knuckle), ly(wz_knuckle)
        xB, yB = lx(wx_tip), ly(wz_tip)
        dx, dy = xB - xA, yB - yA
        L_full = math.hypot(dx, dy)
        ux, uy = dx / L_full, dy / L_full
        vx, vy = -uy, ux
        rot_z = math.atan2(dy, dx)

        brick_len = 5.8
        L_ward = L_full - brick_len
        cx_w = xA + ux * (L_ward * 0.5)
        cy_w = yA + uy * (L_ward * 0.5)

        b.add_oriented_box(
            cx_w, cy_w, (podium_h - 0.3 + (H_MAIN - 0.55)) * 0.5,
            L_ward, wing_w - (1.60 if is_const else 1.15), (H_MAIN - 0.55) - (podium_h - 0.3),
            rot_z, mat_window, tile_m=4.0,
        )

        # 3F..12F floor slabs (k=0 at 7.40m .. k=9 at 36.20m -> 10 typical ward window rows)
        for k_fl in range(0, 10):
            z_slab = podium_h + k_fl * FL_H
            b.add_oriented_box(cx_w, cy_w, z_slab - 0.58, L_ward - 0.40, wing_w - 0.52, 0.16, rot_z, mat_soffit, 3.5)
            sp_h = 0.68 if is_const else 1.24
            b.add_oriented_box(cx_w, cy_w, z_slab + 0.12, L_ward + 0.24, wing_w + 0.12, sp_h, rot_z, mat_precast, 3.5)

        # 12F overhanging lower cornice (Z_12_TOP = 39.40m) and 13F overhanging upper eave (H_MAIN = 42.00m, parapet top 42.95m -> ASL 98.45m)
        eave_add = 1.80
        b.add_oriented_box(cx_w, cy_w, Z_12_TOP - 0.52, L_ward + 0.45, wing_w + eave_add - 0.35, 0.20, rot_z, mat_soffit, 3.5)
        b.add_oriented_box(cx_w, cy_w, Z_12_TOP + 0.08, L_ward + 0.90, wing_w + eave_add, 0.85 if is_const else 1.05, rot_z, mat_precast, 3.5)
        b.add_oriented_box(cx_w, cy_w, H_MAIN - 0.36, L_ward + 0.60, wing_w + eave_add - 0.20, 0.20, rot_z, mat_soffit, 3.5)
        if is_const:
            b.add_oriented_box(cx_w, cy_w, H_MAIN + 0.475, L_ward + 1.0, wing_w + eave_add + 0.10, 0.95, rot_z, mat_precast, 3.5)
            b.add_oriented_box(cx_w, cy_w, H_MAIN + 0.85, L_ward - 0.6, wing_w - 0.2, 0.18, rot_z, mat_roof_wing, 5.0)
        else:
            # Lower overhanging white eave deck (H_MAIN - 0.25 .. H_MAIN + 0.35) + recessed green urethane roof (top H_MAIN + 0.65, +30cm above deck, -30cm below parapet)
            # + 4 perimeter white parapet walls rising to H_MAIN + 0.95 = 42.95m (ASL 98.45m, zero coplanar roof overlap!)
            b.add_oriented_box(cx_w, cy_w, H_MAIN + 0.05, L_ward + 1.0, wing_w + eave_add + 0.10, 0.60, rot_z, mat_precast, 3.5)
            b.add_oriented_box(cx_w, cy_w, H_MAIN + 0.50, L_ward - 0.40, wing_w + 0.20, 0.30, rot_z, mat_roof_wing, 5.0)
            par_z_c = H_MAIN + 0.65
            par_h = 0.60
            rim_t = 0.85
            rim_off_v = (wing_w + 0.20) * 0.5 + rim_t * 0.5
            for side in (-1.0, 1.0):
                b.add_oriented_box(
                    cx_w + vx * (side * rim_off_v), cy_w + vy * (side * rim_off_v), par_z_c,
                    L_ward + 1.0, rim_t, par_h, rot_z, mat_precast, 3.5,
                )
            end_t = 0.70
            for u_off in (-(L_ward * 0.5 + 0.50 - end_t * 0.5), (L_ward * 0.5 + 0.50 - end_t * 0.5)):
                b.add_oriented_box(
                    cx_w + ux * u_off, cy_w + uy * u_off, par_z_c,
                    end_t, wing_w + 0.20, par_h, rot_z, mat_precast, 3.5,
                )

        n_bays = max(5, int(round(L_ward / 3.65)))
        bay_len = L_ward / n_bays
        for k in range(n_bays + 1):
            s_pos = k * bay_len
            bx_c = xA + ux * s_pos
            by_c = yA + uy * s_pos
            for side in (-1.0, 1.0):
                px = bx_c + vx * (side * (wing_w * 0.5 - 0.22))
                py = by_c + vy * (side * (wing_w * 0.5 - 0.22))
                b.add_oriented_box(px, py, (podium_h + Z_12_TOP) * 0.5, 0.60, 0.42, Z_12_TOP - podium_h, rot_z, mat_precast, 3.0)
            if k < n_bays and not is_const:
                mx_c = xA + ux * (s_pos + bay_len * 0.5)
                my_c = yA + uy * (s_pos + bay_len * 0.5)
                for side in (-1.0, 1.0):
                    px = mx_c + vx * (side * (wing_w * 0.5 - 0.42))
                    py = my_c + vy * (side * (wing_w * 0.5 - 0.42))
                    b.add_oriented_box(px, py, (podium_h + H_MAIN) * 0.5, 0.24, 0.22, H_MAIN - podium_h, rot_z, "win_mullion", 2.5)

        # Construction scaffolding cage wrapping upper floors in 1973-1977 construction mode (Era 5!)
        if is_const and add_scaffold:
            for side in (-1.0, 1.0):
                for ks in range(0, n_bays + 1, 2):
                    sx = xA + ux * (ks * bay_len) + vx * (side * (wing_w * 0.5 + 0.95))
                    sy = yA + uy * (ks * bay_len) + vy * (side * (wing_w * 0.5 + 0.95))
                    b.add_oriented_box(sx, sy, 27.0, 0.24, 0.24, 24.0, rot_z, "scaffold_gray", 2.0)
                for z_sc in (15.0, 19.0, 23.0, 27.0, 31.0, 35.0, 39.0):
                    sc_x = cx_w + vx * (side * (wing_w * 0.5 + 0.95))
                    sc_y = cy_w + vy * (side * (wing_w * 0.5 + 0.95))
                    b.add_oriented_box(sc_x, sc_y, z_sc, L_ward, 0.22, 0.22, rot_z, "scaffold_gray", 2.0)

        # Wing-tip vertical core (red brick) & white stair tower:
        #   Finished (1978 & present): red brick top Z = 45.45m (ASL 100.95m), white shaft top Z = 46.30m (ASL 101.80m!)
        #   Construction (1973): unfinished concrete core top Z = 44.30m (ASL 99.80m), stair shaft top Z = 44.75m (ASL 100.25m)
        H_BRICK = 44.30 if is_const else 45.45
        H_SHAFT = 44.75 if is_const else 46.30
        T_BOT = -11.50
        brick_w = wing_w + 0.20
        cx_br = xA + ux * (L_ward + brick_len * 0.5)
        cy_br = yA + uy * (L_ward + brick_len * 0.5)
        b.add_oriented_box(cx_br, cy_br, (T_BOT + H_BRICK) * 0.5, brick_len, brick_w, H_BRICK - T_BOT, rot_z, mat_core_brick, 3.2)
        for side in (-1.0, 1.0):
            wx_col = xA + ux * (L_ward + 1.40) + vx * (side * (brick_w * 0.5 + 0.14))
            wy_col = yA + uy * (L_ward + 1.40) + vy * (side * (brick_w * 0.5 + 0.14))
            b.add_oriented_box(wx_col, wy_col, (-2.0 + H_MAIN + 0.90) * 0.5, 2.20, 0.42, (H_MAIN + 0.90) - (-2.0), rot_z, mat_precast, 3.0)
            wx_win = xA + ux * (L_ward + 1.40) + vx * (side * (brick_w * 0.5 + 0.28))
            wy_win = yA + uy * (L_ward + 1.40) + vy * (side * (brick_w * 0.5 + 0.28))
            for k_fl in range(-2, 11):
                zw = podium_h + (k_fl + 0.5) * FL_H
                b.add_oriented_box(wx_win, wy_win, zw, 1.15, 0.42, 1.55, rot_z, mat_window, 1.5)
        bx_bal = cx_br + vx * (tower_side_sign * 0.70)
        by_bal = cy_br + vy * (tower_side_sign * 0.70)
        b.add_oriented_box(bx_bal, by_bal, 43.35, brick_len - 0.6, brick_w + 1.60, 0.95, rot_z, mat_precast, 2.5)
        if not is_const:
            # Upper white balcony band kept cleanly 37.5cm below red-brick stair tower top (H_BRICK=45.45m)
            b.add_oriented_box(bx_bal, by_bal, H_BRICK - 0.65, brick_len + 0.25, brick_w + 1.70, 0.55, rot_z, mat_precast, 2.5)

        shaft_d = 3.00
        shaft_w = 5.00
        cx_sh = xA + ux * (L_full + shaft_d * 0.48)
        cy_sh = yA + uy * (L_full + shaft_d * 0.48)
        b.add_oriented_box(cx_sh, cy_sh, (T_BOT + H_SHAFT) * 0.5, shaft_d, shaft_w, H_SHAFT - T_BOT, rot_z, mat_precast, 3.0)
        cx_sl = xA + ux * (L_full + shaft_d * 0.53)
        cy_sl = yA + uy * (L_full + shaft_d * 0.53)
        slit_bot = -5.4 if is_present else -2.6
        b.add_oriented_box(cx_sl, cy_sl, (slit_bot + H_SHAFT - 1.1) * 0.5, shaft_d - 0.02, 1.65, (H_SHAFT - 1.1) - slit_bot, rot_z, mat_window, 2.0)
        for k_fl in range(-3 if is_present else -2, 12):
            zl = podium_h + k_fl * FL_H
            if zl < H_SHAFT - 1.2:
                b.add_oriented_box(cx_sl, cy_sl, zl, shaft_d + 0.24, 1.95, 0.16, rot_z, "scaffold_gray" if is_const else "win_mullion", 1.0)

        if not is_const:
            px_ph = xA + ux * (L_ward * 0.52)
            py_ph = yA + uy * (L_ward * 0.52)
            # Sit cleanly on top of green urethane roof (H_MAIN + 0.65) with zero coplanar overlap
            b.add_oriented_box(px_ph, py_ph, H_MAIN + 1.85, 6.8, 4.8, 2.40, rot_z, mat_precast, 2.5)
            b.add_oriented_box(px_ph, py_ph, H_MAIN + 3.16, 7.1, 5.1, 0.22, rot_z, "alum_silver", 2.0)

    # 4 wings aligned to OSM way 615828298, 1989/2020 orthophotos, and 2009 EXIF-locked photo:
    build_13f_wing(-24.8, -130.0, -45.6, -90.8, wing_w=14.2, tower_side_sign=-1.0, add_scaffold=True)
    build_13f_wing( 29.4, -130.2,  50.9, -91.0, wing_w=14.4, tower_side_sign= 1.0, add_scaffold=True)
    build_13f_wing(-24.8, -133.2, -45.8, -171.8, wing_w=14.4, tower_side_sign= 1.0, add_scaffold=False)
    build_13f_wing( 29.2, -133.2,  50.8, -173.4, wing_w=14.4, tower_side_sign=-1.0, add_scaffold=False)

    # D. Central East-West 13-Story Core & Octagonal Mechanical Penthouse (south facade at z=-117.5 per OSM way 615828298!)
    core_pts = [
        (lx(-24.5), ly(-124.5)),
        (lx(-16.5), ly(-120.1)),
        (lx(-12.0), ly(-117.6)),
        (lx( 16.1), ly(-117.4)),
        (lx( 22.1), ly(-120.9)),
        (lx( 29.5), ly(-124.5)),
        (lx( 29.5), ly(-138.0)),
        (lx( 18.5), ly(-140.5)),
        (lx(-14.5), ly(-140.5)),
        (lx(-24.5), ly(-138.0)),
    ]
    add_poly_prism(b, core_pts, podium_h - 0.3, H_MAIN, mat_window, top_mk=mat_roof_wing, tile_u=6.0, tile_v=13.2)

    n_c = len(core_pts)
    for i in range(n_c):
        x0, y0 = core_pts[i]
        x1, y1 = core_pts[(i + 1) % n_c]
        elen = math.hypot(x1 - x0, y1 - y0)
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)
        for k_fl in range(0, 10):
            z_slab = podium_h + k_fl * FL_H
            add_edge_strip(b, x0, y0, x1, y1, z_slab - 0.48, z_slab + (0.26 if is_const else 0.62), 0.25, 0.54, mat_precast, 3.2, 0.14)
        add_edge_strip(b, x0, y0, x1, y1, Z_12_TOP - 0.42, Z_12_TOP + 0.68, 0.30, 1.20, mat_precast, 3.2, 0.22)
        add_edge_strip(b, x0, y0, x1, y1, H_MAIN - 0.25, H_MAIN + 0.95, 0.35, 1.30, mat_precast, 3.2, 0.22)
        nb = max(2, int(round(elen / 2.45)))
        for k in range(nb + 1):
            px = x0 + (x1 - x0) * (k / nb) + nx * 0.12
            py = y0 + (y1 - y0) * (k / nb) + ny * 0.12
            b.add_oriented_box(px, py, (podium_h + (H_MAIN - 0.15)) * 0.5, 0.40, 0.62, (H_MAIN - 0.15) - podium_h, rot_z, mat_precast, 2.8)

    # Central Octagonal Mechanical Penthouse (south wall at z=-123.6 matching 2020 ortho brown roof & 2007/2009/2020 photos)
    ph_pts = [
        (lx(-21.0), ly(-126.8)),
        (lx(-13.5), ly(-123.6)),
        (lx( 17.5), ly(-123.6)),
        (lx( 25.0), ly(-126.8)),
        (lx( 25.0), ly(-136.5)),
        (lx( 17.5), ly(-139.2)),
        (lx(-13.5), ly(-139.2)),
        (lx(-21.0), ly(-136.5)),
    ]
    H_PH = 47.40 if is_const else 48.60  # Coping top 47.70m (ASL 103.20m) in 1973 const / 48.95m (ASL 104.45m) in 1978 & present
    add_poly_prism(b, ph_pts, H_MAIN + 0.05, H_PH, mat_precast, top_mk=mat_roof_core, tile_u=6.0, tile_v=5.5)
    for i in range(len(ph_pts)):
        x0, y0 = ph_pts[i]
        x1, y1 = ph_pts[(i + 1) % len(ph_pts)]
        add_edge_strip(b, x0, y0, x1, y1, H_PH - 0.15, H_PH + (0.30 if is_const else 0.35), 0.35, 0.22, mat_precast, 2.5, 0.10)

    if not is_const:
        # Maintenance hoist rail beam on South face of penthouse (clearly visible in 1983 photo)
        b.add_box(lx(4.0), lx(11.5), ly(-122.7), ly(-123.7), H_PH - 1.55, H_PH - 1.15, "alum_frame", 1.5)
        b.add_box(lx(9.5), lx(11.2), ly(-122.4), ly(-123.7), H_PH - 2.35, H_PH - 1.15, "alum_frame", 1.5)

    # 7th-Era Rooftop '서울대학교병원' Sign mounted directly on the South wall of the central octagonal penthouse (z=-123.35, Z=44.10..47.70m, ASL 99.6..103.2m)
    if is_present:
        b.add_quad_uv(
            (lx(-11.5), ly(-123.35), 44.10),
            (lx( 15.5), ly(-123.35), 44.10),
            (lx( 15.5), ly(-123.35), 47.70),
            (lx(-11.5), ly(-123.35), 47.70),
            "snuh_sign_rooftop", (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0),
        )

    # 5th-Era Construction Tower Crane (1 lattice tower crane on east side of central penthouse matching 1973 photo!)
    if is_const:
        def add_tower_crane(wx_c, wz_c, z_base, mast_h, jib_len, yaw_deg):
            cx_cr, cy_cr = lx(wx_c), ly(wz_c)
            yaw = math.radians(yaw_deg)
            ux, uy = math.cos(yaw), math.sin(yaw)
            # 4 vertical mast corner chords + horizontal braces
            for dx_m in (-0.80, 0.80):
                for dy_m in (-0.80, 0.80):
                    b.add_box(cx_cr + dx_m - 0.12, cx_cr + dx_m + 0.12, cy_cr + dy_m - 0.12, cy_cr + dy_m + 0.12, z_base, z_base + mast_h, "crane_yellow", 1.0)
            for zh in range(int(z_base) + 2, int(z_base + mast_h), 3):
                b.add_box(cx_cr - 0.90, cx_cr + 0.90, cy_cr - 0.90, cy_cr + 0.90, zh, zh + 0.18, "crane_yellow", 1.0)
            z_jib = z_base + mast_h - 1.2
            # Horizontal jib + counter-jib + concrete counterweight
            b.add_oriented_box(cx_cr + ux * (jib_len * 0.32), cy_cr + uy * (jib_len * 0.32), z_jib, jib_len * 1.15, 1.3, 1.25, yaw, "crane_yellow", 2.0)
            b.add_oriented_box(cx_cr - ux * 6.5, cy_cr - uy * 6.5, z_jib + 0.2, 3.8, 2.0, 1.6, yaw, "concrete_dark", 1.5)
            # Apex peak & hoist cable
            b.add_box(cx_cr - 0.50, cx_cr + 0.50, cy_cr - 0.50, cy_cr + 0.50, z_jib + 0.8, z_jib + 4.2, "crane_yellow", 1.0)
            # Hanging hook cable near mid-jib
            hx, hy = cx_cr + ux * (jib_len * 0.55), cy_cr + uy * (jib_len * 0.55)
            b.add_box(hx - 0.08, hx + 0.08, hy - 0.08, hy + 0.08, z_jib - 12.0, z_jib, "scaffold_gray", 1.0)
        add_tower_crane(20.0, -124.5, H_MAIN + 0.65, 11.5, 22.0, 155.0)

    for kx in (-26.5, 31.0):
        b.add_box(lx(kx - 4.2), lx(kx + 4.2), ly(-128.6), ly(-134.8), H_MAIN + 0.65, H_MAIN + 2.55, mat_precast, 2.5)
        b.add_box(lx(kx - 3.2), lx(kx + 3.2), ly(-129.5), ly(-133.9), H_MAIN + 2.55, H_MAIN + 2.85, mat_window, 2.0)

    obj = b.build_object(col, parent=root)
    export_glb_only(bid, root, [obj])


# ==============================================================================
# 2. w380863263: 서울대학교병원 암병원 (2011, 6층, H=22.0m)
#    - 동측 정면 마당(snuh_cancer.jpg): 회색 화강석 + 캔틸레버 노란 사암 매스 + 청록 유리 커튼월 + 1층 전체 캐노피 + 'SNUH 암병원 CANCER HOSPITAL' 간판
#    - 서측 창경궁로변(2014_038.jpg): 4단 계단형 테라스 청록 유리 커튼월 + 회백색 슬래브 띠 + 1층 입구 포털 'SNUH 서울대학교암병원' 간판
#    - 옥상(2020 정사영상): 동측 밝은 회백색 평지붕 + 서측 우드데크 조경 정원 테라스
# ==============================================================================
def build_w380863263_cancer(bldg_rec):
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection("SNUH_w380863263")
    root = bpy.data.objects.new("w380863263_Root", None)
    col.objects.link(root)

    cx0, cz0 = bldg_rec["center"]  # [-136.51, -48.72]
    lx = lambda wx: float(wx - cx0)
    ly = lambda wz: float(-(wz - cz0))
    pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    H = 22.0
    parapet_h = 1.45

    b = ArchMeshBuilder("w380863263_Arch", mats)
    add_poly_prism(b, pts, -7.5, 0.0, "granite_dark", bot_mk="granite_dark", tile_u=4.5, tile_v=3.5)
    add_poly_prism(b, pts, -0.02, 0.65, "granite", tile_u=4.0, tile_v=2.5)

    # Split East Main Block (wx -130.0 .. -101.4, wz -71.0 .. -8.5 -> full H=22.0m)
    # and West Stepped Changgyeonggung-ro Terraced Wing (wx -157.1 .. -129.5, wz -71.4 .. -32.1 -> stepped 2F/3F/4F/5F!)
    # First build East Main Block polygon (vertices 12, 13, 14, 15, 0, 11)
    raw = bldg_rec["plan"]
    east_poly_w = [raw[12], raw[13], raw[14], raw[15], raw[0], raw[11]]
    east_pts = clean_polygon_ccw(east_poly_w, bldg_rec["center"])
    add_poly_prism(b, east_pts, 0.65, H, "cancer_teal", top_mk="cancer_roof", tile_u=6.0, tile_v=18.0)

    # West Terraced Wing (Changgyeonggung-ro facade, 2014_038.jpg!):
    # Steps back from West (wx=-157) toward East (wx=-130) in 4 tiers with green/wood roof terraces!
    tiers = [
        (-157.0, -129.5, -71.3, -32.2, 0.65, 8.8, "cancer_terrace_wood"),   # 1F-2F full west footprint + portal level
        (-152.5, -129.5, -71.2, -33.0, 8.8, 13.4, "cancer_terrace_wood"),   # 3F terrace setback
        (-147.0, -129.5, -71.1, -34.0, 13.4, 17.8, "cancer_terrace_wood"),  # 4F terrace setback
        (-140.5, -129.5, -71.0, -35.0, 17.8, H, "cancer_roof"),             # 5F top tier
    ]
    for wx0, wx1, wz0, wz1, z0, z1, rmk in tiers:
        x_lo, x_hi = min(lx(wx0), lx(wx1)), max(lx(wx0), lx(wx1))
        y_lo, y_hi = min(ly(wz0), ly(wz1)), max(ly(wz0), ly(wz1))
        b.add_box(x_lo, x_hi, y_lo, y_hi, z0, z1, "cancer_teal", 3.5)
        b.add_box(x_lo + 0.15, x_hi - 0.15, y_lo + 0.15, y_hi - 0.15, z1 - 0.05, z1 + 0.12, rmk, 4.0)
        # Light gray horizontal slab fascia & silver mullions on West/North/South faces of each tier (2014_038.jpg!)
        b.add_box(x_lo - 0.18, x_hi + 0.05, y_lo - 0.18, y_hi + 0.18, z1 - 0.72, z1 + 0.25, "cancer_gray", 3.5)
        b.add_box(x_lo - 0.24, x_hi + 0.05, y_lo - 0.24, y_hi + 0.24, z1 + 0.22, z1 + 0.36, "alum_silver", 2.4)
        # Vertical aluminum curtainwall mullions along West face (x_lo)
        n_m = max(4, int(round((y_hi - y_lo) / 2.6)))
        for k in range(n_m + 1):
            ym = y_lo + (y_hi - y_lo) * (k / n_m)
            b.add_box(x_lo - 0.12, x_lo + 0.06, ym - 0.07, ym + 0.07, z0, z1 - 0.65, "alum_silver", 1.5)

    # West Changgyeonggung-ro Main Portal Frame & 'SNUH 서울대학교암병원' Signboard on South-West corner (2014_038.jpg right side!)
    px_w = lx(-157.35)
    py_s, py_n = ly(-32.5), ly(-50.5)
    p_lo, p_hi = min(py_s, py_n), max(py_s, py_n)
    b.add_box(px_w - 0.85, px_w + 0.4, p_lo, p_hi, 7.35, 8.95, "cancer_canopy", 2.5)
    b.add_quad_uv(
        (px_w - 0.88, p_hi - 0.6, 7.45), (px_w - 0.88, p_lo + 0.6, 7.45),
        (px_w - 0.88, p_lo + 0.6, 8.85), (px_w - 0.88, p_hi - 0.6, 8.85),
        "cancer_sign_west", (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0),
    )

    # Articulate East Main Block faces (especially East Front Plaza Facade matching snuh_cancer.jpg!)
    ne = len(east_pts)
    for i in range(ne):
        x0, y0 = east_pts[i]
        x1, y1 = east_pts[(i + 1) % ne]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.4:
            continue
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)

        if elen > 50.0 and nx > 0.85:
            # East Plaza Front Facade (f=0 South/left, f=1 North/right in snuh_cancer.jpg!)
            def add_e_seg(f0, f1, z0, z1, d_in, d_out, mk, tile_m=3.2):
                pa_x, pa_y = x0 + (x1 - x0) * f0, y0 + (y1 - y0) * f0
                pb_x, pb_y = x0 + (x1 - x0) * f1, y0 + (y1 - y0) * f1
                add_edge_strip(b, pa_x, pa_y, pb_x, pb_y, z0, z1, d_in, d_out, mk, tile_m=tile_m)

            # Upper gray stone fascia & 'SNUH 암병원 CANCER HOSPITAL' signboard
            add_e_seg(0.0, 1.0, 18.80, H + parapet_h, 0.55, 0.65, "cancer_gray", 3.5)
            add_e_seg(0.0, 1.0, H + parapet_h - 0.04, H + parapet_h + 0.26, 0.60, 0.78, "alum_silver", 2.4)
            s0x, s0y = x0 + (x1 - x0) * 0.54 + nx * 0.72, y0 + (y1 - y0) * 0.54 + ny * 0.72
            s1x, s1y = x0 + (x1 - x0) * 0.96 + nx * 0.72, y0 + (y1 - y0) * 0.96 + ny * 0.72
            add_e_seg(0.535, 0.965, 19.20, 22.75, -0.58, 0.70, "cancer_gray", 1.5)
            b.add_quad_uv(
                (s0x, s0y, 19.28), (s1x, s1y, 19.28), (s1x, s1y, 22.68), (s0x, s0y, 22.68),
                "cancer_sign_east", (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0),
            )
            # Central dark recessed vertical shadow slot
            add_e_seg(0.45, 0.505, 4.60, 18.85, 0.60, 0.12, "shadow_void", 1.0)
            # North (right) half: 4F teal curtainwall + 2F-3F cantilevered warm yellow sandstone block + punched slits + 2F teal glass
            add_e_seg(0.505, 0.995, 14.50, 18.85, 0.40, 0.24, "cancer_teal", 2.5)
            for k_m in range(18):
                fm = 0.505 + (0.995 - 0.505) * (k_m / 17.0)
                b.add_oriented_box(x0 + (x1 - x0) * fm + nx * 0.30, y0 + (y1 - y0) * fm + ny * 0.30, 16.68, 0.12, 0.18, 4.35, rot_z, "alum_silver", 1.0)
            add_e_seg(0.505, 0.995, 8.40, 14.55, 0.30, 1.55, "cancer_sand", 3.0)
            for zj in (9.9, 11.4, 12.9):
                add_e_seg(0.505, 0.995, zj, zj + 0.05, -1.50, 1.58, "granite_dark", 1.0)
            for f_sl in (0.535, 0.590, 0.645, 0.700):
                add_e_seg(f_sl, f_sl + 0.028, 12.25, 13.20, -1.48, 1.62, "shadow_void", 1.0)
            for f_sl in (0.745, 0.835):
                add_e_seg(f_sl, f_sl + 0.062, 10.05, 10.85, -1.48, 1.62, "shadow_void", 1.0)
            add_e_seg(0.505, 0.995, 4.65, 8.40, 0.30, 0.32, "cancer_teal", 2.0)

            # South (left) half: smooth gray stone cladding + 3F/4F ribbon glass + 2F lower-left warm yellow sandstone inset!
            add_e_seg(0.0, 0.450, 4.65, 18.85, 0.30, 0.58, "cancer_gray", 3.5)
            for z0_r, z1_r in ((15.0, 17.4), (10.5, 12.8)):
                add_e_seg(0.025, 0.355, z0_r, z1_r, -0.45, 0.64, "cancer_teal", 2.0)
                for k_m in range(12):
                    fm = 0.025 + 0.330 * (k_m / 11.0)
                    b.add_oriented_box(x0 + (x1 - x0) * fm + nx * 0.64, y0 + (y1 - y0) * fm + ny * 0.64, (z0_r + z1_r) * 0.5, 0.10, 0.14, z1_r - z0_r, rot_z, "alum_silver", 1.0)
            add_e_seg(0.030, 0.255, 5.15, 9.55, -0.50, 0.85, "cancer_sand", 2.8)
            for f_sl in (0.068, 0.115, 0.162):
                add_e_seg(f_sl, f_sl + 0.018, 6.20, 8.65, -0.78, 0.89, "shadow_void", 1.0)
            for f_v in (0.285, 0.325, 0.365, 0.405):
                add_e_seg(f_v, f_v + 0.022, 5.15, 9.50, -0.48, 0.65, "cancer_teal", 1.5)

            # 1F Continuous Glass-and-Steel Plaza Canopy + Round Columns
            add_e_seg(0.01, 0.99, 0.0, 4.65, 0.30, 0.18, "cancer_teal", 2.0)
            add_e_seg(0.06, 0.99, 4.30, 4.62, 0.10, 3.65, "cancer_canopy", 2.5)
            for ci in range(11):
                fc = 0.09 + 0.88 * (ci / 10.0)
                cx_c = x0 + (x1 - x0) * fc + nx * 3.15
                cy_c = y0 + (y1 - y0) * fc + ny * 3.15
                b.add_cylinder(cx_c, cy_c, -0.80, 4.35, 0.16, 0.16, 10, "alum_silver", smooth=True)
            continue

        # South, North, and West return walls of East Main Block: gray granite stone bands + teal ribbon windows (NO white checkerboard box!)
        for z_b, z_t in ((4.2, 5.4), (9.2, 10.5), (14.0, 15.3), (18.8, H + parapet_h)):
            add_edge_strip(b, x0, y0, x1, y1, z_b, z_t, 0.25, 0.48, "cancer_gray", 3.5, 0.20)
        add_edge_strip(b, x0, y0, x1, y1, H + parapet_h - 0.04, H + parapet_h + 0.22, 0.45, 0.60, "alum_silver", 2.4, 0.22)
        b.add_oriented_box(x0, y0, (0.65 + H + parapet_h) * 0.5, 0.95, 0.95, H + parapet_h - 0.65, rot_z, "cancer_gray", 3.2)
        nb = max(2, int(round(elen / 3.4)))
        for k in range(1, nb):
            px = x0 + (x1 - x0) * (k / nb) + nx * 0.20
            py = y0 + (y1 - y0) * (k / nb) + ny * 0.20
            b.add_oriented_box(px, py, (0.65 + 18.8) * 0.5, 0.16, 0.22, 18.15, rot_z, "alum_silver", 2.0)

    # Rooftop mechanical screen on East Main Block (verified in 2020 orthophoto)
    b.add_box(lx(-122.0), lx(-110.0), ly(-28.0), ly(-48.0), H, H + 2.4, "cancer_gray", 3.0)
    b.add_box(lx(-122.2), lx(-109.8), ly(-27.8), ly(-48.2), H + 2.38, H + 2.60, "alum_silver", 2.4)

    obj = b.build_object(col, parent=root)
    export_glb_only("w380863263", root, [obj])


# ==============================================================================
# 3. w415939728: 어린이병원 (1985, 8층, H=26.4m — snuh_history03_pop01.jpg + 2020 정사영상)
#    - 남서단 둥근 3층 로툰다(금갈색·은백색 금속패널 + 2줄 리본창 + 상단 '어린이병원 CHILDREN'S HOSPITAL' 간판)
#    - 중앙·북동 8층 병동(크림색 석재/프리캐스트 가로 띠 + 청록 유리 + 적갈색/크림색 상부 코어 탑 + 녹색 우레탄 옥상)
# ==============================================================================
def build_w415939728_children(bldg_rec):
    """
    Children's Hospital (w415939728, center=[158.44, -112.43], gY=50.46m):
      - Actual ground at SW curved rotunda (wx=89..108, wz=-88..-44) is DEM 44.5~45.3m -> local Z = -5.6m!
      - In snuh_history03_pop01.jpg:
        * 1F glazed lobby entrance at Z = -5.6 .. -1.8m with curved silver-gray overhang canopy at Z = -1.8 .. -1.35m!
        * Smooth silver-warm metallic cylindrical curtainwall body from Z = -1.35m up to Z = +9.2m with TWO thin
          continuous horizontal ribbon window bands (each ~1.05m tall with fine vertical silver mullions: 2F ribbon
          Z = +0.55 .. +1.60m, 3F ribbon Z = +4.65 .. +5.70m) separated by wide smooth metallic spandrel panels!
        * Upper bright silver-gray aluminum crown fascia (Z = +5.70 .. +9.20m) carrying '어린이병원 CHILDREN'S HOSPITAL' sign!
        * Behind the rotunda, the 8F ward wing is set back further NE (wx >= 124) so the tall cream stone & terracotta
          elevator/stair core towers (rising above the ward roof) stand out cleanly against the sky just as in pop01.jpg!
    """
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection("SNUH_w415939728")
    root = bpy.data.objects.new("w415939728_Root", None)
    col.objects.link(root)

    cx0, cz0 = bldg_rec["center"]
    lx = lambda wx: float(wx - cx0)
    ly = lambda wz: float(-(wz - cz0))
    pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    H = 26.4

    b = ArchMeshBuilder("w415939728_Arch", mats)
    # Deep foundation below Z = -5.8m, then SW rotunda base Z = -5.6 .. +8.4m (exact 3-story height ~14.0m above road Y=44.8m!)
    # Note: groundY may shift slightly when NW footprint is refined; anchor rotunda heights to WORLD elevations so
    # snuh_history03_pop01.jpg and snuh_children.jpg vertical geometry stays locked to real world Y!
    gY_ch = float(bldg_rec["groundY"])
    H_ROT_TOP = round(58.86 - gY_ch, 3)   # World Y = 58.86m (3F silver crown top ~14.0m above road Y=44.86m)
    Z_ROT_GND = round(44.86 - gY_ch, 3)   # World Y = 44.86m (road level at SW rotunda)
    def wz_to_lz(wy):
        return round(wy - gY_ch, 3)
    add_poly_prism(b, pts, wz_to_lz(36.0), Z_ROT_GND, "granite_dark", bot_mk="granite_dark")
    # Smooth silver-gray/warm-metallic cylinder core
    add_poly_prism(b, pts, Z_ROT_GND, H_ROT_TOP, "child_silver_warm", top_mk="podium_roof_gray", tile_u=7.0, tile_v=14.0)

    z_1f_top = wz_to_lz(48.55)
    z_can_top = wz_to_lz(49.00)
    z_r1_lo, z_r1_hi = wz_to_lz(50.85), wz_to_lz(51.85)
    z_r2_lo, z_r2_hi = wz_to_lz(54.75), wz_to_lz(55.75)
    z_seam = wz_to_lz(57.35)

    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.3:
            continue
        wx_mid = (x0 + x1) * 0.5 + cx0
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)
        if wx_mid < 129.0:
            # 1F glazed lobby entrance + light stone/aluminum columns & mullions + curved projecting silver canopy
            add_edge_strip(b, x0, y0, x1, y1, Z_ROT_GND - 0.4, z_1f_top, 0.18, 0.12, "child_ribbon_glass", 2.2, 0.05)
            add_edge_strip(b, x0, y0, x1, y1, Z_ROT_GND - 0.5, Z_ROT_GND + 0.35, 0.22, 0.28, "child_cream", 2.5, 0.08)
            nm_1f = max(2, int(round(elen / 2.2)))
            for k1 in range(nm_1f + 1):
                px1 = x0 + (x1 - x0) * (k1 / nm_1f) + nx * 0.20
                py1 = y0 + (y1 - y0) * (k1 / nm_1f) + ny * 0.20
                w_col = 0.42 if (k1 % 2 == 0) else 0.12
                mk_col = "child_cream" if (k1 % 2 == 0) else "child_silver"
                b.add_oriented_box(px1, py1, (Z_ROT_GND + z_1f_top) * 0.5, w_col, 0.22, z_1f_top - Z_ROT_GND, rot_z, mk_col, 1.5)
            add_edge_strip(b, x0, y0, x1, y1, z_1f_top, z_can_top, 0.15, 1.45, "child_canopy", 2.5, 0.14)
            # Wide smooth metallic aluminum spandrel panels:
            add_edge_strip(b, x0, y0, x1, y1, z_can_top, z_r1_lo, 0.15, 0.28, "child_silver_warm", 2.8, 0.08)
            add_edge_strip(b, x0, y0, x1, y1, z_r1_hi, z_r2_lo, 0.15, 0.28, "child_silver_warm", 2.8, 0.08)
            # TWO THIN continuous ribbon window bands (height = 1.00m each) + fine silver mullions
            for zw0, zw1 in ((z_r1_lo, z_r1_hi), (z_r2_lo, z_r2_hi)):
                add_edge_strip(b, x0, y0, x1, y1, zw0, zw1, 0.15, 0.22, "child_ribbon_glass", 2.2, 0.05)
                nm_rib = max(2, int(round(elen / 1.15)))
                for km in range(nm_rib + 1):
                    px = x0 + (x1 - x0) * (km / nm_rib) + nx * 0.24
                    py = y0 + (y1 - y0) * (km / nm_rib) + ny * 0.24
                    b.add_oriented_box(px, py, (zw0 + zw1) * 0.5, 0.08, 0.08, zw1 - zw0, rot_z, "child_silver", 1.0)
            # Upper bright silver-gray aluminum fascia crown
            add_edge_strip(b, x0, y0, x1, y1, z_r2_hi, H_ROT_TOP + 0.15, 0.20, 0.32, "child_silver", 3.0, 0.09)
            add_edge_strip(b, x0, y0, x1, y1, z_seam, z_seam + 0.08, -0.28, 0.35, "alum_silver", 2.0, 0.09)

            # Span continuous UV (0..1) across the SW curved rotunda segments facing SW (wz -83.2 at left .. -63.2 at right)!
            wz0_s, wz1_s = -y0 + cz0, -y1 + cz0
            wz_m = 0.5 * (wz0_s + wz1_s)
            if -83.5 < wz_m < -63.0 and nx < -0.35:
                u0 = max(0.0, min(1.0, (wz0_s - (-83.04)) / (-63.20 - (-83.04))))
                u1 = max(0.0, min(1.0, (wz1_s - (-83.04)) / (-63.20 - (-83.04))))
                sx0, sy0 = x0 + nx * 0.36, y0 + ny * 0.36
                sx1, sy1 = x1 + nx * 0.36, y1 + ny * 0.36
                b.add_quad_uv((sx0, sy0, z_r2_hi + 0.22), (sx1, sy1, z_r2_hi + 0.22), (sx1, sy1, H_ROT_TOP - 0.12), (sx0, sy0, H_ROT_TOP - 0.12), "child_sign_sw", (u0, 0), (u1, 0), (u1, 1), (u0, 1))

    # Main 8-Story NE Ward Wing strictly on SPBD #20983 + NE annex footprint (ZERO overlap onto 3F SW rotunda roof #20686!)
    raw = bldg_rec["plan"]
    ne_raw = raw[0:19] + [[128.21, -65.67], [118.90, -76.32], [122.05, -79.33], [108.60, -95.31]]
    ne_pts = clean_polygon_ccw(ne_raw, bldg_rec["center"])
    H_WORLD_TOP = wz_to_lz(76.86)  # Preserve exact 8F world roof height 76.86m (50.46 + 26.4)
    add_poly_prism(b, ne_pts, H_ROT_TOP - 0.2, H_WORLD_TOP, "child_ribbon_glass", top_mk="roof_green_urethane", tile_u=8.0, tile_v=13.2)
    nn = len(ne_pts)
    for i in range(nn):
        x0, y0 = ne_pts[i]
        x1, y1 = ne_pts[(i + 1) % nn]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.4:
            continue
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)
        for fl in range(3, 9):
            zf = wz_to_lz(50.46 + fl * 3.3)
            add_edge_strip(b, x0, y0, x1, y1, zf - 0.65, zf + 0.55, 0.20, 0.44, "child_cream", 3.2, 0.16)
        add_edge_strip(b, x0, y0, x1, y1, H_WORLD_TOP - 0.1, H_WORLD_TOP + 1.25, 0.38, 0.52, "child_cream", 3.2, 0.20)
        nb = max(2, int(round(elen / 3.8)))
        for k in range(nb + 1):
            px = x0 + (x1 - x0) * (k / nb) + nx * 0.20
            py = y0 + (y1 - y0) * (k / nb) + ny * 0.20
            z_lo = H_ROT_TOP if ((x0 + x1) * 0.5 + cx0) < 130.0 else wz_to_lz(51.11)
            b.add_oriented_box(px, py, (z_lo + H_WORLD_TOP + 1.1) * 0.5, 0.48, 0.36, H_WORLD_TOP + 1.1 - z_lo, rot_z, "child_cream", 3.0)

    # Prominent Cream Stone & Terracotta Vertical Elevator/Stair Core Towers at exact 2020 orthophoto positions on 8F wing (#20983)!
    # Cream stair/elevator core at (114.5, -87.5) and orange-brown terracotta core roof visibly at (122.5, -79.5) on 2020 orthophoto!
    rot_w = math.atan2(ly(-133.8) - ly(-95.31), lx(154.0) - lx(108.60))
    z_cr_top = wz_to_lz(77.26)
    z_tr_top = wz_to_lz(74.66)
    b.add_oriented_box(lx(114.5), ly(-87.5), (H_ROT_TOP + z_cr_top) * 0.5, 10.5, 10.2, z_cr_top - H_ROT_TOP, rot_w, "child_cream", 3.0)
    b.add_oriented_box(lx(122.5), ly(-79.5), (H_ROT_TOP + z_tr_top) * 0.5, 8.6, 8.8, z_tr_top - H_ROT_TOP, rot_w, "child_terra", 3.0)
    b.add_oriented_box(lx(175.0), ly(-122.0), H_WORLD_TOP + 1.9, 13.0, 8.5, 3.8, rot_w, "child_cream", 3.0)

    obj = b.build_object(col, parent=root)
    export_glb_only("w415939728", root, [obj])


# ==============================================================================
# 4. w304259111: 의생명연구원 (1998, 11층, H=36.3m — snuh_history03_pop03.jpg + 2014_037.jpg + 2020 정사영상)
#    - 1~4층 밝은 화강석 돌출 포디움(1층 필로티 적갈색 화강석 사각 기둥열 + 2~4층 사각 창)
#    - 5~11층 베이지 석재 가로 스팬드럴 띠 + 청회색 리본 유리창
#    - 모서리 적갈색 광택 화강석 수직 코어 탑(지붕 위로 돌출) + 적갈색 방수 옥상 및 냉각탑 설비
# ==============================================================================
def build_w304259111_biomed(bldg_rec):
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection("SNUH_w304259111")
    root = bpy.data.objects.new("w304259111_Root", None)
    col.objects.link(root)

    pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    H = 36.3
    FL_H = 3.30
    Z_POD = 4 * FL_H  # 13.2m (4F podium)

    b = ArchMeshBuilder("w304259111_Arch", mats)
    add_poly_prism(b, pts, -7.0, 0.0, "granite_dark", bot_mk="granite_dark")
    add_poly_prism(b, pts, -0.02, 0.65, "granite")
    # Main dark-teal glazed core + brown roof membrane (verified in 2020 orthophoto #6a5047!)
    add_poly_prism(b, pts, 0.65, H, "oral_dark_glass", top_mk="bms_roof_brown", tile_u=7.5, tile_v=13.2)

    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.4:
            continue
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)

        # 1F colonnade red-granite square piers + 2F-4F projecting white granite podium bands (pop03.jpg!)
        for fl in (2, 3, 4):
            zf = fl * FL_H
            add_edge_strip(b, x0, y0, x1, y1, zf - 1.15, zf + 0.35, 0.20, 0.62, "bms_white_podium", 3.2, 0.22)
        nb_pod = max(2, int(round(elen / 4.4)))
        for k in range(nb_pod + 1):
            px = x0 + (x1 - x0) * (k / nb_pod) + nx * 0.30
            py = y0 + (y1 - y0) * (k / nb_pod) + ny * 0.30
            # 1F red granite colonnade pier
            b.add_oriented_box(px, py, 2.1, 0.85, 0.68, 3.6, rot_z, "bms_red_granite", 2.0)
            # 2F-4F white stone pier between punched windows
            b.add_oriented_box(px, py, (3.8 + Z_POD + 0.3) * 0.5, 1.05, 0.62, Z_POD - 3.5, rot_z, "bms_white_podium", 2.8)

        # 5F-11F clean horizontal beige stone spandrel bands + thin dark mullions (pop03.jpg & 2014_037.jpg!)
        for fl in range(5, 12):
            zf = fl * FL_H
            add_edge_strip(b, x0, y0, x1, y1, zf - 0.85, zf + 0.45, 0.20, 0.40, "bms_beige_stone", 3.4, 0.16)
        add_edge_strip(b, x0, y0, x1, y1, H - 0.10, H + 1.35, 0.40, 0.58, "bms_beige_stone", 3.4, 0.24)
        add_edge_strip(b, x0, y0, x1, y1, H + 1.32, H + 1.55, 0.45, 0.72, "alum_silver", 2.4, 0.26)

        # Polished Red-Brown Granite Vertical Corner Core Shafts at major corners (pop03.jpg signature vertical tower!)
        if elen >= 10.0:
            b.add_oriented_box(x0 + tx * 1.4, y0 + ty * 1.4, (0.65 + H + 4.2) * 0.5, 3.2, 1.35, H + 3.55, rot_z, "bms_red_granite", 3.0)

    # Rooftop mechanical penthouses & white cooling towers seen in 2020 orthophoto
    dom_rot = math.atan2(pts[8][1] - pts[7][1], pts[8][0] - pts[7][0])
    for oy in (-14.0, 10.0):
        b.add_oriented_box(0.0, oy, H + 2.1, 11.5, 14.0, 4.2, dom_rot, "bms_beige_stone", 3.2)
        b.add_oriented_box(0.0, oy, H + 4.3, 11.9, 14.4, 0.24, dom_rot, "alum_silver", 2.4)
        b.add_cylinder(0.0, oy, H + 4.4, H + 6.0, 2.2, 2.2, 16, "precast_white")

    obj = b.build_object(col, parent=root)
    export_glb_only("w304259111", root, [obj])


# ==============================================================================
# 5. w1027666925: 서울대학교 치과병원 (2004, 8층, H=26.4m — 2020 정사영상 남동 8층 녹색옥상 병동 + 북측 4단 청록유리 아트리움)
# ==============================================================================
def build_w1027666925_dental(bldg_rec):
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection("SNUH_w1027666925")
    root = bpy.data.objects.new("w1027666925_Root", None)
    col.objects.link(root)

    cx0, cz0 = bldg_rec["center"]  # [67.65, 76.24]
    lx = lambda wx: float(wx - cx0)
    ly = lambda wz: float(-(wz - cz0))
    pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    H = 26.4

    b = ArchMeshBuilder("w1027666925_Arch", mats)
    add_poly_prism(b, pts, -6.5, 0.0, "granite_dark", bot_mk="granite_dark")
    add_poly_prism(b, pts, -0.02, 0.65, "granite")

    # Lower 4-story podium + stepped blue-glass atrium covering exact OSM footprint (Z = 0.65 .. 14.8m, blue glass roof!)
    add_poly_prism(b, pts, 0.65, 14.8, "dental_blue_glass", top_mk="dental_blue_glass", tile_u=7.0, tile_v=14.0)
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.3:
            continue
        for z_b, z_t in ((3.8, 4.6), (7.4, 8.2), (11.0, 11.8), (14.2, 15.3)):
            add_edge_strip(b, x0, y0, x1, y1, z_b, z_t, 0.20, 0.36, "oral_white_wall", 3.2, 0.14)

    # Stepped North Skylight ridges seen in 2020 orthophoto (wz 58 .. 84)
    for k_st, wz_s in enumerate((62.0, 69.0, 76.0)):
        y_lo, y_hi = min(ly(wz_s), ly(wz_s + 5.5)), max(ly(wz_s), ly(wz_s + 5.5))
        zt = 15.4 + k_st * 1.4
        b.add_box(lx(39.0), lx(83.0), y_lo, y_hi, 14.8, zt, "dental_blue_glass", 3.0)
        b.add_box(lx(38.8), lx(83.2), y_lo - 0.15, y_lo + 0.2, zt - 0.3, zt + 0.15, "alum_silver", 2.0)

    # South 8-Story Main Ward Bar (wz 83.0 .. 102.0, wx 36.2 .. 93.8, green urethane roof in 2020 orthophoto!)
    sx0, sx1 = lx(36.3), lx(93.6)
    sy0, sy1 = ly(101.8), ly(83.0)
    x_lo, x_hi = min(sx0, sx1), max(sx0, sx1)
    y_lo, y_hi = min(sy0, sy1), max(sy0, sy1)
    b.add_box(x_lo, x_hi, y_lo, y_hi, 14.5, H, "dental_blue_glass", 4.0)
    b.add_box(x_lo + 0.3, x_hi - 0.3, y_lo + 0.3, y_hi - 0.3, H - 0.05, H + 0.22, "roof_green_urethane", 4.5)
    for fl in range(5, 9):
        zf = fl * 3.3
        b.add_box(x_lo - 0.35, x_hi + 0.35, y_lo - 0.35, y_hi + 0.35, zf - 0.58, zf + 0.48, "oral_white_wall", 3.2)
    b.add_box(x_lo - 0.40, x_hi + 0.40, y_lo - 0.40, y_hi + 0.40, H, H + 1.15, "oral_white_wall", 3.2)
    for xm in range(int(x_lo) + 3, int(x_hi), 4):
        b.add_box(xm - 0.22, xm + 0.22, y_lo - 0.28, y_hi + 0.28, 14.8, H + 1.0, "oral_white_wall", 2.5)
    b.add_box((x_lo + x_hi) * 0.5 - 8.0, (x_lo + x_hi) * 0.5 + 8.0, (y_lo + y_hi) * 0.5 - 3.5, (y_lo + y_hi) * 0.5 + 3.5, H + 0.2, H + 3.4, "oral_white_wall", 3.0)

    obj = b.build_object(col, parent=root)
    export_glb_only("w1027666925", root, [obj])


# ==============================================================================
# 6. w1027666926: 중앙장애인 구강진료센터 / 치과병원 임상교육연구동 (8층, H=26.08m — snuh_children.jpg 배경 건물!)
#    - snuh_children.jpg 좌상단 실물: 좌·우 밝은 회백색 솔리드 석재/프리캐스트 코어 벽(세로 슬릿 창) + 중앙 큰 짙은 청회색 유리 커튼월 + 최상층 수평 띠창
# ==============================================================================
def build_w1027666926_oral(bldg_rec):
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection("SNUH_w1027666926")
    root = bpy.data.objects.new("w1027666926_Root", None)
    col.objects.link(root)

    pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    H = 26.08

    b = ArchMeshBuilder("w1027666926_Arch", mats)
    add_poly_prism(b, pts, -6.5, 0.0, "granite_dark", bot_mk="granite_dark")
    add_poly_prism(b, pts, -0.02, 0.65, "granite")
    # Solid light off-white stone/precast body + dark gray solar/membrane roof (#646265 in 2020 ortho)
    add_poly_prism(b, pts, 0.65, H, "oral_white_wall", top_mk="oral_roof_gray", tile_u=7.0, tile_v=13.0)

    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.4:
            continue
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)
        add_edge_strip(b, x0, y0, x1, y1, H - 0.1, H + 1.15, 0.35, 0.24, "oral_white_wall", 3.0, 0.15)
        add_edge_strip(b, x0, y0, x1, y1, H + 1.12, H + 1.32, 0.40, 0.34, "alum_silver", 2.4, 0.18)

        if elen >= 22.0:
            # Signature facade seen in snuh_children.jpg: wide central dark-blue/slate curtainwall panel (f=0.22..0.78, Z=3.8..21.5m),
            # solid white flanking piers (f=0..0.22 and 0.78..1.0) with narrow horizontal slot ribs, and top floor ribbon window (Z=22.4..24.4m)!
            pa_x, pa_y = x0 + (x1 - x0) * 0.22, y0 + (y1 - y0) * 0.22
            pb_x, pb_y = x0 + (x1 - x0) * 0.78, y0 + (y1 - y0) * 0.78
            add_edge_strip(b, pa_x, pa_y, pb_x, pb_y, 3.8, 21.5, -0.05, 0.16, "oral_dark_glass", 3.0)
            # Thin aluminum grid on central glass curtainwall
            for km in range(9):
                fm = 0.22 + 0.56 * (km / 8.0)
                b.add_oriented_box(x0 + (x1 - x0) * fm + nx * 0.18, y0 + (y1 - y0) * fm + ny * 0.18, 12.65, 0.10, 0.08, 17.7, rot_z, "alum_silver", 1.5)
            for fl in range(2, 7):
                zf = fl * 3.25
                add_edge_strip(b, pa_x, pa_y, pb_x, pb_y, zf - 0.08, zf + 0.08, -0.10, 0.20, "alum_silver", 2.0)
            # Flanking solid white piers with subtle horizontal slot windows
            for fl in range(2, 7):
                zf = fl * 3.25 + 1.2
                for f0, f1 in ((0.05, 0.17), (0.83, 0.95)):
                    qa_x, qa_y = x0 + (x1 - x0) * f0, y0 + (y1 - y0) * f0
                    qb_x, qb_y = x0 + (x1 - x0) * f1, y0 + (y1 - y0) * f1
                    add_edge_strip(b, qa_x, qa_y, qb_x, qb_y, zf, zf + 0.65, -0.04, 0.14, "oral_dark_glass", 1.5)
            # Top floor horizontal window band
            ta_x, ta_y = x0 + (x1 - x0) * 0.12, y0 + (y1 - y0) * 0.12
            tb_x, tb_y = x0 + (x1 - x0) * 0.88, y0 + (y1 - y0) * 0.88
            add_edge_strip(b, ta_x, ta_y, tb_x, tb_y, 22.6, 24.3, -0.04, 0.16, "oral_dark_glass", 2.5)
        elif elen >= 9.0:
            # Shorter wings: clean ribbon windows per floor
            for fl in range(1, 8):
                zf = fl * 3.25 + 1.2
                qa_x, qa_y = x0 + (x1 - x0) * 0.15, y0 + (y1 - y0) * 0.15
                qb_x, qb_y = x0 + (x1 - x0) * 0.85, y0 + (y1 - y0) * 0.85
                add_edge_strip(b, qa_x, qa_y, qb_x, qb_y, zf, zf + 1.45, -0.04, 0.15, "oral_dark_glass", 2.0)

    b.add_box(-18.0, -4.0, 6.0, 14.0, H, H + 3.2, "oral_white_wall", 3.0)
    obj = b.build_object(col, parent=root)
    export_glb_only("w1027666926", root, [obj])


# ==============================================================================
# 7. w613332355: 의학연구혁신센터 (CMI, 2015, 5층, H=26.31m — 2020 정사영상 #5d717b 청회색 지붕 + 루버·유리 입면)
# ==============================================================================
def build_w613332355_cmi(bldg_rec):
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection("SNUH_w613332355")
    root = bpy.data.objects.new("w613332355_Root", None)
    col.objects.link(root)

    pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    H = 26.31
    FL_H = H / 5.0

    b = ArchMeshBuilder("w613332355_Arch", mats)
    add_poly_prism(b, pts, -7.5, 0.0, "granite_dark", bot_mk="granite_dark")
    add_poly_prism(b, pts, -0.02, 0.65, "granite")
    add_poly_prism(b, pts, 0.65, H, "dental_blue_glass", top_mk="cmi_roof_slate", tile_u=8.5, tile_v=FL_H * 4.0)

    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.35:
            continue
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)
        for fl in range(1, 6):
            zf = fl * FL_H
            add_edge_strip(b, x0, y0, x1, y1, zf - 0.75, zf + 0.55, 0.22, 0.44, "oral_white_wall", 3.2, 0.16)
            if fl < 5:
                add_edge_strip(b, x0, y0, x1, y1, zf + FL_H * 0.5, zf + FL_H * 0.5 + 0.14, 0.05, 0.48, "alum_silver", 2.0, 0.06)
        add_edge_strip(b, x0, y0, x1, y1, H - 0.1, H + 1.35, 0.40, 0.56, "oral_white_wall", 3.2, 0.20)
        add_edge_strip(b, x0, y0, x1, y1, H + 1.32, H + 1.54, 0.45, 0.75, "alum_silver", 2.4, 0.22)
        nb = max(2, int(round(elen / 4.2)))
        for k in range(nb + 1):
            px = x0 + (x1 - x0) * (k / nb) + nx * 0.18
            py = y0 + (y1 - y0) * (k / nb) + ny * 0.18
            b.add_oriented_box(px, py, (0.65 + H + 1.2) * 0.5, 0.36, 0.32, H + 0.55, rot_z, "oral_white_wall" if k % 3 == 0 else "alum_frame", 2.8)

    b.add_box(-16.0, 12.0, -4.5, 4.5, H, H + 3.4, "louver_metal", 2.5)
    b.add_box(-16.3, 12.3, -4.8, 4.8, H + 3.38, H + 3.62, "alum_silver", 2.4)
    obj = b.build_object(col, parent=root)
    export_glb_only("w613332355", root, [obj])


# ==============================================================================
# 8. w1409124974: 대한외래 지상출입동 (Daehan Center, 2019, H=6.6m — snuh_history03_pop01.jpg 우측 주황색 테라코타 벽 건물!)
# ==============================================================================
def build_w1409124974_daehan_center(bldg_rec):
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection("SNUH_w1409124974")
    root = bpy.data.objects.new("w1409124974_Root", None)
    col.objects.link(root)

    pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    H = 6.8

    b = ArchMeshBuilder("w1409124974_Arch", mats)
    add_poly_prism(b, pts, -4.5, 0.25, "granite_dark", bot_mk="granite_dark")
    add_poly_prism(b, pts, 0.23, H, "daehan_ctr_orange", top_mk="podium_roof_gray", tile_u=4.0, tile_v=3.4)

    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.3:
            continue
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)
        # Silver metal roof coping trim (seen at top of orange terracotta wall in pop01.jpg!)
        add_edge_strip(b, x0, y0, x1, y1, H - 0.12, H + 0.18, 0.25, 0.16, "alum_silver", 2.0, 0.10)
        # Horizontal terracotta rainscreen joint grooves every 0.55m
        for zg in (1.1, 1.65, 2.2, 2.75, 3.3, 3.85, 4.4, 4.95, 5.5, 6.05):
            add_edge_strip(b, x0, y0, x1, y1, zg, zg + 0.045, -0.02, 0.06, "daehan_ctr_groove", 2.0, 0.02)
        # West & North faces visible in snuh_history03_pop01.jpg (camera at SW ~[48,-38] looking ENE toward [112,-76]):
        # West face (nx < -0.7, wx=84.6, spanning wz=-43.7 at North/left to -27.6 at South/right):
        #   - Left (North) recessed dark louver doorway/vent bay + right 'Daehan Center 대한외래' sign!
        if nx < -0.7 and elen > 10.0:
            # Left dark vertical louver recess (f = 0.06..0.20 along North->South or check orientation)
            # Determine which endpoint is North (larger local y since ly = -(wz - cz0))
            if y0 >= y1:
                # p0 is North (left in pop01.jpg), p1 is South (right in pop01.jpg)
                f_lv0, f_lv1 = 0.05, 0.19
                f_sg0, f_sg1 = 0.42, 0.94
                sx0, sy0 = x0 + (x1 - x0) * f_sg0 + nx * 0.09, y0 + (y1 - y0) * f_sg0 + ny * 0.09
                sx1, sy1 = x0 + (x1 - x0) * f_sg1 + nx * 0.09, y0 + (y1 - y0) * f_sg1 + ny * 0.09
            else:
                f_lv0, f_lv1 = 0.81, 0.95
                f_sg0, f_sg1 = 0.06, 0.58
                sx0, sy0 = x0 + (x1 - x0) * f_sg1 + nx * 0.09, y0 + (y1 - y0) * f_sg1 + ny * 0.09
                sx1, sy1 = x0 + (x1 - x0) * f_sg0 + nx * 0.09, y0 + (y1 - y0) * f_sg0 + ny * 0.09
            lx_a, ly_a = x0 + (x1 - x0) * f_lv0, y0 + (y1 - y0) * f_lv0
            lx_b, ly_b = x0 + (x1 - x0) * f_lv1, y0 + (y1 - y0) * f_lv1
            add_edge_strip(b, lx_a, ly_a, lx_b, ly_b, 0.3, 5.1, 0.10, 0.10, "louver_metal", 1.2)
            b.add_quad_uv((sx0, sy0, 3.6), (sx1, sy1, 3.6), (sx1, sy1, 5.7), (sx0, sy0, 5.7), "daehan_ctr_sign", (0, 0), (1, 0), (1, 1), (0, 1))

    obj = b.build_object(col, parent=root)
    export_glb_only("w1409124974", root, [obj])


# ==============================================================================
# 9. old_dental: 구 서울대 치과병원 (1970.1 개원 7층 -> 2001 배치도 #5 8층, H=26.4m — 1989·1996 정사영상 실측 위치!)
# ==============================================================================
def build_old_dental_1970(bldg_rec):
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection("SNUH_old_dental")
    root = bpy.data.objects.new("old_dental_Root", None)
    col.objects.link(root)

    cx0, cz0 = bldg_rec["center"]
    lx = lambda wx: float(wx - cx0)
    ly = lambda wz: float(-(wz - cz0))
    pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    H = 26.4  # 8 stories
    H_N = 13.6  # North lower 4-story wing visible in 1996 orthophoto (wz 57.5..76.5)

    b = ArchMeshBuilder("old_dental_Arch", mats)
    add_poly_prism(b, pts, -6.0, 0.0, "granite_dark", bot_mk="granite_dark")
    add_poly_prism(b, pts, -0.02, 0.65, "granite")
    # Base 4-story mass across full 1996 orthophoto footprint
    add_poly_prism(b, pts, 0.65, H_N, "dark_win", top_mk="podium_roof_gray", tile_u=7.0, tile_v=13.2)
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.3:
            continue
        for fl in range(1, 5):
            zf = fl * 3.3
            add_edge_strip(b, x0, y0, x1, y1, zf - 0.55, zf + 0.45, 0.18, 0.34, "oral_white_wall", 3.0, 0.14)

    # South 8-story main tower bar (wx 34.4..91.2, wz 76.2..98.8 — casts deep shadow & bright roof with circular/square penthouses in 1996 ortho!)
    sx0, sx1 = min(lx(34.4), lx(91.2)), max(lx(34.4), lx(91.2))
    sy0, sy1 = min(ly(98.8), ly(76.2)), max(ly(98.8), ly(76.2))
    b.add_box(sx0, sx1, sy0, sy1, H_N - 0.2, H, "dark_win", 4.0)
    b.add_box(sx0 + 0.25, sx1 - 0.25, sy0 + 0.25, sy1 - 0.25, H - 0.05, H + 0.20, "cancer_roof", 4.5)
    for fl in range(5, 9):
        zf = fl * 3.3
        b.add_box(sx0 - 0.32, sx1 + 0.32, sy0 - 0.32, sy1 + 0.32, zf - 0.55, zf + 0.45, "oral_white_wall", 3.2)
    b.add_box(sx0 - 0.38, sx1 + 0.38, sy0 - 0.38, sy1 + 0.38, H, H + 1.05, "oral_white_wall", 3.2)
    for xm in range(int(sx0) + 3, int(sx1), 4):
        b.add_box(xm - 0.20, xm + 0.20, sy0 - 0.26, sy1 + 0.26, 0.65, H + 0.9, "oral_white_wall", 2.5)
    # SE rooftop elevator penthouse & circular water tank visible in 1996 orthophoto (se_dental_96.png!)
    b.add_box(lx(68.5), lx(83.5), ly(97.5), ly(84.5), H + 0.2, H + 3.8, "oral_white_wall", 3.0)
    b.add_cylinder(lx(56.5), ly(89.5), H + 0.2, H + 3.2, 2.8, 2.8, 18, "precast_white")

    obj = b.build_object(col, parent=root)
    export_glb_only("old_dental", root, [obj])


# ==============================================================================
# 10. dental_college_1970: 1970.1 개원 서울대 치과대학·부속병원 (서측 창경로변 w380863262 부지, 지하1·지상7층, H=22.4m)
# ==============================================================================
def build_dental_college_1970(bldg_rec):
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection("SNUH_dental_college_1970")
    root = bpy.data.objects.new("dental_college_1970_Root", None)
    col.objects.link(root)

    cx0, cz0 = bldg_rec["center"]
    pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    H = float(bldg_rec.get("height", 22.4))
    levels = 7
    fl_h = (H - 0.65) / levels

    b = ArchMeshBuilder("dental_college_1970_Arch", mats)
    add_poly_prism(b, pts, -5.5, 0.0, "granite_dark", bot_mk="granite_dark")
    add_poly_prism(b, pts, -0.02, 0.65, "granite")
    # Solid light precast concrete 7-story volume with clean horizontal ribbon windows
    add_poly_prism(b, pts, 0.65, H, "dental70_concrete", top_mk="dental70_roof", tile_u=7.0, tile_v=12.0)

    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.35:
            continue
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)
        # Parapet rim
        add_edge_strip(b, x0, y0, x1, y1, H - 0.15, H + 0.95, 0.25, 0.32, "dental70_concrete", 3.0, 0.12)
        for fl in range(levels):
            zb = 0.65 + fl * fl_h
            # Recessed dark horizontal window ribbon on each of 7 stories
            add_edge_strip(b, x0, y0, x1, y1, zb + 0.95, zb + fl_h - 0.65, 0.02, 0.09, "dark_win", 3.0, -0.15)
            # Projecting horizontal concrete spandrel ledge
            add_edge_strip(b, x0, y0, x1, y1, zb, zb + 0.95, 0.10, 0.24, "dental70_concrete", 3.0, 0.10)
        if elen >= 6.0:
            nb = max(2, int(round(elen / 5.2)))
            for k in range(nb + 1):
                px = x0 + (x1 - x0) * (k / nb) + nx * 0.14
                py = y0 + (y1 - y0) * (k / nb) + ny * 0.14
                b.add_oriented_box(px, py, (0.65 + H + 0.8) * 0.5, 0.44, 0.26, H + 0.15, rot_z, "dental70_concrete", 2.5)

    # Rooftop stair/elevator mechanical penthouse matching 1989 orthophoto (west_dental_1989.png)
    b.add_box(-8.5, 7.5, -5.0, 5.5, H, H + 3.2, "dental70_concrete", 3.0)
    b.add_box(-8.7, 7.7, -5.2, 5.7, H + 3.15, H + 3.45, "dental70_roof", 3.0)

    obj = b.build_object(col, parent=root)
    export_glb_only("dental_college_1970", root, [obj])


# ==============================================================================
# 10. w1556492614: 삼성암연구동 (서울대학교 의과대학 암연구소, 10층, H=34.0m — snuh_children.jpg 중앙 좌측!)
#     - snuh_children.jpg 실물 확인: 밝은 회백색 석재 외벽 + 좌·우 솔리드 벽체(좌측 세로 창 7칸·우측 '서울대학교 의과대학 암연구소 삼성암연구동' 세로 글자) + 중앙 큰 짙은 청회색 유리 커튼월
# ==============================================================================
def build_w1556492614_cancer_research(bldg_rec):
    clear_scene()
    mats = build_modern_materials()
    col = ensure_collection("SNUH_w1556492614")
    root = bpy.data.objects.new("w1556492614_Root", None)
    col.objects.link(root)

    pts = clean_polygon_ccw(bldg_rec["plan"], bldg_rec["center"])
    H = float(bldg_rec["height"])  # 47.0m (10F research lab + penthouse)
    fl_h = H / 10.0

    b = ArchMeshBuilder("w1556492614_Arch", mats)
    add_poly_prism(b, pts, -6.5, 0.0, "granite_dark", bot_mk="granite_dark")
    add_poly_prism(b, pts, -0.02, 0.65, "granite")
    add_poly_prism(b, pts, 0.65, H, "oral_white_wall", top_mk="roof_green_urethane", tile_u=7.0, tile_v=12.0)

    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.4:
            continue
        tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = ty, -tx
        rot_z = math.atan2(ty, tx)
        # Parapet rim & horizontal stone course bands
        add_edge_strip(b, x0, y0, x1, y1, H - 0.15, H + 0.95, 0.35, 0.22, "oral_white_wall", 3.0, 0.12)
        for fl in range(1, 10):
            zf = fl * fl_h
            add_edge_strip(b, x0, y0, x1, y1, zf - 0.09, zf + 0.09, -0.10, 0.12, "precast_soffit", 2.0, 0.04)

        if elen >= 25.0 and ny > 0.55:
            # North facade facing Daehan Uiwon & Children's Hospital skybridge (snuh_children.jpg!):
            pa_x, pa_y = x0 + (x1 - x0) * 0.24, y0 + (y1 - y0) * 0.24
            pb_x, pb_y = x0 + (x1 - x0) * 0.78, y0 + (y1 - y0) * 0.78
            # Large dark blue-slate central glass curtainwall
            cw_bot, cw_top = fl_h * 1.0, H - 0.6
            add_edge_strip(b, pa_x, pa_y, pb_x, pb_y, cw_bot, cw_top, -0.05, 0.18, "dental_blue_glass", 3.0)
            for km in range(9):
                fm = 0.24 + 0.54 * (km / 8.0)
                b.add_oriented_box(x0 + (x1 - x0) * fm + nx * 0.20, y0 + (y1 - y0) * fm + ny * 0.20, (cw_bot + cw_top) * 0.5, 0.11, 0.08, cw_top - cw_bot, rot_z, "alum_silver", 1.5)
            for fl in range(2, 10):
                zf = fl * fl_h
                add_edge_strip(b, pa_x, pa_y, pb_x, pb_y, zf - 0.07, zf + 0.07, -0.15, 0.22, "alum_silver", 2.0)
            # Left (East) pier: vertical column of 7 punched dark square windows (f = 0.10..0.18)
            for fl in range(2, 9):
                zf = fl * fl_h + fl_h * 0.22
                wa_x, wa_y = x0 + (x1 - x0) * 0.10, y0 + (y1 - y0) * 0.10
                wb_x, wb_y = x0 + (x1 - x0) * 0.17, y0 + (y1 - y0) * 0.17
                add_edge_strip(b, wa_x, wa_y, wb_x, wb_y, zf, zf + fl_h * 0.52, -0.02, 0.16, "oral_dark_glass", 1.5)
            # Right (West) pier: vertical Hangul sign '서울대학교 의과대학 / 암연구소 삼성암연구동'
            sa_x, sa_y = x0 + (x1 - x0) * 0.80 + nx * 0.24, y0 + (y1 - y0) * 0.80 + ny * 0.24
            sb_x, sb_y = x0 + (x1 - x0) * 0.96 + nx * 0.24, y0 + (y1 - y0) * 0.96 + ny * 0.24
            b.add_quad_uv(
                (sa_x, sa_y, H * 0.42), (sb_x, sb_y, H * 0.42), (sb_x, sb_y, H * 0.94), (sa_x, sa_y, H * 0.94),
                "cancer_res_sign_vert", (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0),
            )
        elif elen >= 22.0 and nx > 0.55:
            # East facade (visible angled on left of 삼성암연구동 in snuh_children.jpg): narrow vertical slit window
            wa_x, wa_y = x0 + (x1 - x0) * 0.26, y0 + (y1 - y0) * 0.26
            wb_x, wb_y = x0 + (x1 - x0) * 0.31, y0 + (y1 - y0) * 0.31
            add_edge_strip(b, wa_x, wa_y, wb_x, wb_y, fl_h * 1.5, H * 0.86, -0.02, 0.15, "oral_dark_glass", 1.5)
        elif elen >= 10.0:
            for fl in range(2, 10):
                zf = fl * fl_h + fl_h * 0.25
                add_edge_strip(b, x0, y0, x1, y1, zf, zf + fl_h * 0.42, -0.02, 0.12, "oral_dark_glass", 2.5, -1.0)

    obj = b.build_object(col, parent=root)
    export_glb_only("w1556492614", root, [obj])


def update_manifest_versions():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        doc = json.load(f)
    models = doc["models"]
    sources = {
        "r19282599_1977_const": (
            "1973~1977 공사 중 사진·신문·정사영상 기반 — webzine201709_menu6-24.jpg(1973 골조 공사), 동아·경향신문(1968.3 기공·1977 공정 약 70%·1978 완공), "
            "서울시 정사영상(1989 1978 원형 남·동측 기단)·쌍Y자 평면(미완성 노출 콘크리트 골조·상부 비계·타워크레인 2기, 후대 남측 유리 로비·동서 증축부 제외) (5기 전용 모델)"
        ),
        "r19282599_1978": (
            "1978 준공 당시 사진·정사영상·실측보고서 기반 — seoularchive_H-TRNS-97132-770.jpg(1983.02.10 남→북 실물 사진: 백색 프리캐스트 가로 돌출 띠·들어간 2짝 창 줄·양 끝 수직 탑·중앙 옥탑), "
            "서울시 정사영상(1989·1996 쌍Y자 평면·녹색 방수 옥상·헬리패드), report3 58·73쪽 그림3.3 #1 (2000년대 이후 곡면 유리 로비·응급의료센터 간판·옥상 간판 제외) (6기 전용 모델)"
        ),
        "r19282599": (
            "현재 실물 사진·정사영상·실측보고서 기반 — commons_Seoul_National_University_Hospital.jpg(2012 남측 광장: 낮고 넓은 유리 상자 로비·상단 철골 차양·상부 근접 영문 현판·출입 캐노피·옥상 서울대학교병원 간판), "
            "commons_Emergency_department_seoul_national_university_hospital.jpg(2014 남동 응급실 청록 유리박스·EMERGENCY 차양·응급의료센터·소아응급센터 간판), "
            "snuh_children.jpg(응급의료센터 동측 백색 외벽 직부 붉은 세로 간판), 서울시 정사영상(2020), OSM r19282599 (7기 전용 모델)"
        ),
        "w1556492614": (
            "현장 사진·정사영상 기반 — snuh_children.jpg(중앙 좌측 서울대학교 의과대학 암연구소 삼성암연구동: 회백색 석재 양측 벽체·좌측 7단 사각창·중앙 청회색 커튼월·우측 세로 글자), "
            "서울시 정사영상(2020), OSM w1556492614 (6기·7기 공용 모델)"
        ),
        "dental_college_1970": (
            "1989 정사영상·실측보고서·신문 기사 기반 — 경향신문 1970-01-06 4면·조선일보 1970-01-06 7면(1969.12.28 연건동 신축 7층 이전·1970.1.8 개원), "
            "서울시 정사영상(1989 서측 창경로변 w380863262 부지 7층 본관 확인; 지상 벽면 근접 사진 자료 없음), report3 73쪽 그림3.3 #V(치대 본관)·그림3.4(치과부) (5기 전용 모델)"
        ),
        "w380863263": (
            "현장 사진·정사영상 기반 — snuh_cancer.jpg(동측 정면 회색 화강석·노란 사암 캔틸레버·청록 유리 커튼월·1층 캐노피·SNUH 암병원 간판), "
            "commons_Seoul_National_University_Hospital_2014_038.jpg(서측 창경궁로변 4단 계단식 청록 커튼월·SNUH 서울대학교암병원 간판), "
            "서울시 정사영상(2020 옥상·조경 테라스), OSM w380863263 (7기 전용 모델)"
        ),
        "w415939728": (
            "공개 사진·정사영상·배치도 기반 — snuh_history03_pop01.jpg(남서 원호형 금속·리본창 로툰다 및 어린이병원 간판·상부 코어 탑), "
            "서울시 정사영상(2020 북동 8층 병동·녹색 방수 옥상), report3 73쪽 그림3.3 #2, OSM w415939728 (6기·7기 공용 모델)"
        ),
        "w304259111": (
            "공개 사진·정사영상·배치도 기반 — snuh_history03_pop03.jpg·commons_2014_037.jpg(1~4층 백색 석재 기단·적갈색 화강석 필로티 기둥과 모서리 수직 코어 탑·5~11층 리본창), "
            "서울시 정사영상(2020 적갈색 옥상·냉각탑), report3 73쪽 그림3.3 #6, OSM w304259111 (6기·7기 공용 모델)"
        ),
        "w1027666925": (
            "정사영상·OSM 평면 기반 — 서울시 정사영상(2020 남측 8층 녹색 방수 옥상 병동 및 북측 계단식 청록 유리 아트리움 지붕 확인; 지상 벽면 사진 자료 없음), "
            "OSM w1027666925 (7기 전용 모델)"
        ),
        "w1027666926": (
            "현장 사진·정사영상·배치도 기반 — snuh_children.jpg(좌상단 회백색 솔리드 양측 코어·중앙 청회색 커튼월·최상층 띠창), "
            "서울시 정사영상(2020 회색 옥상), report3 73쪽 그림3.3 #14, OSM w1027666926 (6기·7기 공용 모델)"
        ),
        "w613332355": (
            "정사영상·OSM 평면 기반 — 서울시 정사영상(2020 청회색 옥상·설비 루버 확인; 지상 벽면 사진 자료 없음), "
            "OSM w613332355, GBA LoD1 26.3m (7기 전용 모델)"
        ),
        "w1409124974": (
            "공개 사진·정사영상·공식 공간자료 기반 — snuh_history03_pop01.jpg(어린이병원 우측 주황색 테라코타 가로 줄눈 외벽·좌측 루버·Daehan Center 대한외래 간판), "
            "서울시 정사영상(2020)·스마트서울맵 tl_spbd_buld #20692, OSM w1409124974 (7기 전용 모델)"
        ),
        "old_dental": (
            "1996 정사영상·실측보고서 기반 — 1989.8 창경국민학교 이전 후 1989.12 착공·1993.5 준공한 8층 치과병원(1989 정사영상에는 부재하고 1996 정사영상에서 확인; 지상 벽면 사진 자료 없음), "
            "report3 73쪽 그림3.3 #5(치과병원 8층) (6기 전용 모델)"
        ),
    }
    pin_heights = {
        "r19282599_1977_const": 49.5,
        "r19282599_1978": 49.5,
        "r19282599": 49.5,
        "w1556492614": 49.2,
        "dental_college_1970": 24.6,
        "w1409124974": 9.0,
        "old_dental": 28.6,
    }
    for bid, src in sources.items():
        if bid not in models:
            models[bid] = {
                "url": f"./assets/models/{bid}.glb",
                "version": "2026-12-11-p5",
                "offset": [0, 0, 0],
                "rotationY": 0,
                "pinHeight": pin_heights.get(bid, 28.6),
                "source": src,
            }
        else:
            models[bid]["version"] = "2026-12-11-p5"
            models[bid]["source"] = src
            if bid in pin_heights:
                models[bid]["pinHeight"] = pin_heights[bid]
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Updated {len(sources)} hospital model entries in manifest.json (version=2026-12-11-p5).")


def build_all(only_ids=None):
    bldgs = load_buildings_map()
    tasks = [
        ("r19282599_1977_const", lambda: build_snuh_main_variant(bldgs["r19282599_1977_const"], "const_1977")),
        ("r19282599_1978", lambda: build_snuh_main_variant(bldgs["r19282599_1978"], "completed_1978")),
        ("r19282599", lambda: build_snuh_main_variant(bldgs["r19282599"], "present_2025")),
        ("dental_college_1970", lambda: build_dental_college_1970(bldgs["dental_college_1970"])),
        ("w380863263", lambda: build_w380863263_cancer(bldgs["w380863263"])),
        ("w415939728", lambda: build_w415939728_children(bldgs["w415939728"])),
        ("w304259111", lambda: build_w304259111_biomed(bldgs["w304259111"])),
        ("w1027666925", lambda: build_w1027666925_dental(bldgs["w1027666925"])),
        ("w1027666926", lambda: build_w1027666926_oral(bldgs["w1027666926"])),
        ("w613332355", lambda: build_w613332355_cmi(bldgs["w613332355"])),
        ("w1409124974", lambda: build_w1409124974_daehan_center(bldgs["w1409124974"])),
        ("old_dental", lambda: build_old_dental_1970(bldgs["old_dental"])),
        ("w1556492614", lambda: build_w1556492614_cancer_research(bldgs["w1556492614"])),
    ]
    for bid, fn in tasks:
        if only_ids and bid not in only_ids:
            continue
        fn()


if __name__ == "__main__":
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    if "--update-manifest" in extra or "--update-manifest" in argv:
        update_manifest_versions()
    else:
        only = [extra[i + 1] for i in range(len(extra) - 1) if extra[i] == "--only"]
        build_all(set(only) if only else None)
