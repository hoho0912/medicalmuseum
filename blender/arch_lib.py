#!/usr/bin/env python3
"""
Shared Blender 5.3 Architectural Modeling Library for Daehan Uiwon Yeongeon-dong 3D Archive.
Provides clean non-destructive scene reset, packed PBR material factory,
multi-material BMesh architectural builder with world-meter box UVs,
3D window/door/roof/arch/lathe generators, daylight studio setup, and glTF 2.0 (.glb) export.
"""
import json
import math
import os
import sys
import bpy
import bmesh
from mathutils import Matrix, Vector

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX_DIR = os.path.join(BASE_DIR, "blender", "textures")
RENDER_DIR = os.path.join(BASE_DIR, "blender", "renders")
MODELS_DIR = os.path.join(BASE_DIR, "viewer", "assets", "models")
MASTER_MODELS_PATH = os.path.join(BASE_DIR, "blender", "master_models.json")
os.makedirs(RENDER_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)


def _load_master_models(master_path=None):
    p = master_path or MASTER_MODELS_PATH
    if not os.path.isfile(p):
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f).get("models") or {}
    except Exception:
        return {}


def guard_master_model_write(model_id=None, target_path=None, master_path=None):
    """목록(blender/master_models.json)에 든 모델의 원본 파일(.blend)이나 GLB를
    제작 스크립트가 덮어쓰려 하면 멈추고 「원본 파일을 고치십시오」를 출력한다."""
    models = _load_master_models(master_path)
    if not models:
        return

    matched_id = None
    if model_id and model_id in models:
        matched_id = model_id
    elif target_path:
        norm_target = os.path.realpath(os.path.abspath(target_path))
        base_stem, base_ext = os.path.splitext(os.path.basename(target_path))
        for mid, entry in models.items():
            for key in ("blend", "glb"):
                rel = entry.get(key)
                if not rel:
                    continue
                cand = os.path.realpath(os.path.join(BASE_DIR, rel))
                if norm_target == cand:
                    matched_id = mid
                    break
            if matched_id:
                break
        if not matched_id and base_ext.lower() in (".blend", ".glb") and base_stem in models:
            matched_id = base_stem

    if matched_id:
        entry = models[matched_id]
        blend_rel = entry.get("blend", f"blender/{matched_id}.blend")
        msg = (
            f"[덮어쓰기 차단] {matched_id}: blender/master_models.json 에 등록된 모델입니다. "
            f"제작 스크립트로 덮어쓸 수 없습니다. 원본 파일을 고치십시오 "
            f"({blend_rel} 편집 후 python3 scripts/blend_export.py {matched_id})"
        )
        print(msg, file=sys.stderr)
        raise SystemExit(1)


def clear_scene():
    """Cleanly clear objects/collections/unused datablocks without disrupting Blender MCP timers."""
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(scene.collection.children):
        scene.collection.children.unlink(col)
    for col in list(bpy.data.collections):
        if col.users == 0:
            bpy.data.collections.remove(col)
    for block_coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.images):
        for db in list(block_coll):
            if db.users == 0:
                block_coll.remove(db)
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def ensure_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def load_img(filename, colorspace="sRGB"):
    path = os.path.join(TEX_DIR, filename)
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = colorspace
    try:
        img.pack()
    except Exception:
        pass
    return img


def make_pbr_mat(
    name,
    albedo_file=None,
    normal_file=None,
    rough_file=None,
    base_color=(0.7, 0.7, 0.7, 1.0),
    metallic=0.0,
    roughness=0.65,
    normal_strength=0.85,
    specular_ior_level=None,
):
    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (200, 0)
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if specular_ior_level is not None and "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular_ior_level
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if albedo_file:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-260, 220)
        tex.image = load_img(albedo_file, "sRGB")
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if rough_file:
        tex_r = nt.nodes.new("ShaderNodeTexImage")
        tex_r.location = (-260, -20)
        tex_r.image = load_img(rough_file, "Non-Color")
        nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

    if normal_file:
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.location = (-360, -280)
        tex_n.image = load_img(normal_file, "Non-Color")
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-60, -280)
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_shared_materials():
    return {
        "red_brick": make_pbr_mat(
            "Mat_RedBrick", "red_brick_albedo.png", "red_brick_normal.png", "red_brick_roughness.png",
            metallic=0.0, roughness=0.84, normal_strength=0.95,
        ),
        "plinth_brick": make_pbr_mat(
            "Mat_PlinthBrick", "plinth_brick_albedo.png", "plinth_brick_normal.png", "plinth_brick_roughness.png",
            metallic=0.0, roughness=0.86, normal_strength=1.0,
        ),
        "ochre_tile": make_pbr_mat(
            "Mat_OchreScratchTile", "ochre_tile_albedo.png", "ochre_tile_normal.png", "ochre_tile_roughness.png",
            metallic=0.0, roughness=0.78, normal_strength=0.95,
        ),
        "clapboard": make_pbr_mat(
            "Mat_ClapboardWhite", "clapboard_white_albedo.png", "clapboard_white_normal.png", "clapboard_white_roughness.png",
            metallic=0.0, roughness=0.62, normal_strength=0.95,
        ),
        "clapboard_trim": make_pbr_mat(
            "Mat_ClapboardTrim", base_color=(0.76, 0.79, 0.84, 1.0), metallic=0.0, roughness=0.52,
        ),
        "granite": make_pbr_mat(
            "Mat_Granite", "granite_albedo.png", "granite_normal.png", "granite_roughness.png",
            metallic=0.0, roughness=0.76, normal_strength=0.65,
        ),
        "granite_dark": make_pbr_mat(
            "Mat_GraniteFoundation", normal_file="granite_normal.png",
            base_color=(0.44, 0.42, 0.39, 1.0), metallic=0.0, roughness=0.88, normal_strength=0.7,
        ),
        "copper_roof": make_pbr_mat(
            "Mat_CopperRoof", "copper_roof_albedo.png", "copper_roof_normal.png", "copper_roof_roughness.png",
            metallic=0.35, roughness=0.44, normal_strength=1.0,
        ),
        "copper_trim": make_pbr_mat(
            "Mat_CopperTrim", base_color=(0.075, 0.060, 0.052, 1.0), metallic=0.40, roughness=0.42,
        ),
        "slate_roof": make_pbr_mat(
            "Mat_SlateRoof", "copper_roof_albedo.png", "copper_roof_normal.png",
            base_color=(0.16, 0.18, 0.21, 1.0), metallic=0.18, roughness=0.58, normal_strength=0.85,
        ),
        "white_plaster": make_pbr_mat(
            "Mat_WhitePlaster", "white_plaster_albedo.png", "white_plaster_normal.png",
            metallic=0.0, roughness=0.72, normal_strength=0.35,
        ),
        "giwa_roof": make_pbr_mat(
            "Mat_GiwaRoof", "giwa_roof_albedo.png", "giwa_roof_normal.png", "giwa_roof_roughness.png",
            metallic=0.0, roughness=0.94, normal_strength=0.75, specular_ior_level=0.10,
        ),
        "giwa_dark": make_pbr_mat(
            "Mat_GiwaClay", "giwa_clay_albedo.png", "giwa_clay_normal.png", "giwa_clay_roughness.png",
            metallic=0.0, roughness=0.95, normal_strength=0.70, specular_ior_level=0.08,
        ),
        "lime_ridge": make_pbr_mat(
            "Mat_LimeRidge", "white_plaster_albedo.png", "white_plaster_normal.png",
            metallic=0.0, roughness=0.94, normal_strength=0.40, specular_ior_level=0.10,
        ),
        "hanok_plaster": make_pbr_mat(
            "Mat_HanokPlaster", "hanok_plaster_albedo.png", "hanok_plaster_normal.png",
            metallic=0.0, roughness=0.84, normal_strength=0.45,
        ),
        "wood_crimson": make_pbr_mat(
            "Mat_WoodCrimson", base_color=(0.24, 0.065, 0.052, 1.0), metallic=0.0, roughness=0.62,
        ),
        "dancheong_green": make_pbr_mat(
            "Mat_DancheongGreen", base_color=(0.10, 0.26, 0.20, 1.0), metallic=0.0, roughness=0.62,
        ),
        "dancheong_gold": make_pbr_mat(
            "Mat_DancheongAccent", base_color=(0.56, 0.22, 0.12, 1.0), metallic=0.0, roughness=0.58,
        ),
        "sash_white": make_pbr_mat(
            "Mat_WindowSash", base_color=(0.91, 0.90, 0.86, 1.0), metallic=0.0, roughness=0.48,
        ),
        "sash_dark": make_pbr_mat(
            "Mat_WindowSashDark", base_color=(0.14, 0.14, 0.13, 1.0), metallic=0.15, roughness=0.45,
        ),
        "wood_door": make_pbr_mat(
            "Mat_WoodDoor", base_color=(0.20, 0.13, 0.09, 1.0), metallic=0.0, roughness=0.58,
        ),
        "glass": make_pbr_mat(
            "Mat_WindowGlass", base_color=(0.06, 0.10, 0.14, 1.0), metallic=0.22, roughness=0.10,
        ),
        "shadow_void": make_pbr_mat(
            "Mat_ShadowVoid", base_color=(0.035, 0.035, 0.04, 1.0), metallic=0.0, roughness=0.95,
        ),
    }


class ArchMeshBuilder:
    """Accumulates crisp multi-material architectural geometry with world-meter box UVs."""

    def __init__(self, name, materials_dict):
        self.name = name
        self.mats_dict = materials_dict
        self.mat_order = []
        self.mat_idx = {}
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.verify()

    def _get_mat_index(self, mat_key):
        if mat_key not in self.mat_idx:
            self.mat_idx[mat_key] = len(self.mat_order)
            self.mat_order.append(mat_key)
        return self.mat_idx[mat_key]

    def _apply_box_uv(self, faces, tile_m=1.4):
        inv = 1.0 / max(1e-4, tile_m)
        for f in faces:
            f.normal_update()
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x * inv, co.y * inv
                elif ay >= ax:
                    u, v = co.x * inv, co.z * inv
                else:
                    u, v = co.y * inv, co.z * inv
                loop[self.uv_layer].uv = (u, v)

    def add_box(self, x0, x1, y0, y1, z0, z1, mat_key, tile_m=1.5):
        if abs(x1 - x0) < 1e-5 or abs(y1 - y0) < 1e-5 or abs(z1 - z0) < 1e-5:
            return
        mx, my, mz = (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5
        sx, sy, sz = abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)
        mat = Matrix.Translation((mx, my, mz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)
        mi = self._get_mat_index(mat_key)
        faces = list({f for v in res["verts"] for f in v.link_faces})
        for f in faces:
            f.material_index = mi
        self._apply_box_uv(faces, tile_m=tile_m)

    def add_oriented_box(self, cx, cy, cz, sx, sy, sz, rot_z, mat_key, tile_m=1.5):
        mat = (
            Matrix.Translation((cx, cy, cz))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)
        mi = self._get_mat_index(mat_key)
        faces = list({f for v in res["verts"] for f in v.link_faces})
        for f in faces:
            f.material_index = mi
        self._apply_box_uv(faces, tile_m=tile_m)

    def add_cylinder(self, cx, cy, z0, z1, r_bot, r_top, segs, mat_key, tile_m=1.6, smooth=False, rot_z=0.0):
        h = z1 - z0
        if h <= 1e-5:
            return
        mat = Matrix.Translation((cx, cy, (z0 + z1) * 0.5)) @ Matrix.Rotation(rot_z, 4, "Z")
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segs,
            radius1=r_bot, radius2=r_top, depth=h, matrix=mat,
        )
        mi = self._get_mat_index(mat_key)
        faces = list({f for v in res["verts"] for f in v.link_faces})
        for f in faces:
            f.material_index = mi
            f.smooth = smooth
        self._apply_box_uv(faces, tile_m=tile_m)

    def add_oriented_cylinder(self, p0, p1, r0, r1, segs, mat_key, smooth=True, tile_m=1.4):
        v0, v1 = Vector(p0), Vector(p1)
        vec = v1 - v0
        h = vec.length
        if h <= 1e-5:
            return
        mid = (v0 + v1) * 0.5
        q = Vector((0, 0, 1)).rotation_difference(vec.normalized())
        mat = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segs,
            radius1=r0, radius2=r1, depth=h, matrix=mat,
        )
        mi = self._get_mat_index(mat_key)
        faces = list({f for v in res["verts"] for f in v.link_faces})
        for f in faces:
            f.material_index = mi
            f.smooth = smooth
        self._apply_box_uv(faces, tile_m=tile_m)

    def add_sphere(self, cx, cy, cz, r, mat_key, segs=12, rings=8):
        mat = Matrix.Translation((cx, cy, cz))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=segs, v_segments=rings, radius=r, matrix=mat)
        mi = self._get_mat_index(mat_key)
        faces = list({f for v in res["verts"] for f in v.link_faces})
        for f in faces:
            f.material_index = mi
            f.smooth = True
        self._apply_box_uv(faces, tile_m=1.0)

    def add_lathe(self, cx, cy, z_base, profile_rz, segs, mat_key, smooth=True, tile_m=1.8, rot_z=0.0):
        mi = self._get_mat_index(mat_key)
        rings = []
        for r, zr in profile_rz:
            ring = []
            for s in range(segs):
                ang = rot_z + (2.0 * math.pi * s) / segs
                v = self.bm.verts.new((cx + math.cos(ang) * r, cy + math.sin(ang) * r, z_base + zr))
                ring.append(v)
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                try:
                    f = self.bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                    f.material_index = mi
                    f.smooth = smooth
                    u0, u1 = s / segs * 4.0, (s + 1) / segs * 4.0
                    v0, v1 = profile_rz[i][1] / tile_m, profile_rz[i + 1][1] / tile_m
                    for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                        lp[self.uv_layer].uv = uv
                except ValueError:
                    pass
        if len(rings[-1]) >= 3 and profile_rz[-1][0] > 1e-4:
            try:
                f = self.bm.faces.new(rings[-1])
                f.material_index = mi
                self._apply_box_uv([f], tile_m=tile_m)
            except ValueError:
                pass

    def add_prism_xz(self, pts_xz, y0, y1, mat_key, tile_m=1.6):
        mi = self._get_mat_index(mat_key)
        front = [self.bm.verts.new((x, y0, z)) for (x, z) in pts_xz]
        back = [self.bm.verts.new((x, y1, z)) for (x, z) in pts_xz]
        n = len(pts_xz)
        faces = []
        for loop_v in (front, list(reversed(back))):
            try:
                f = self.bm.faces.new(loop_v)
                f.material_index = mi
                faces.append(f)
            except ValueError:
                pass
        for i in range(n):
            j = (i + 1) % n
            try:
                fs = self.bm.faces.new((front[j], front[i], back[i], back[j]))
                fs.material_index = mi
                faces.append(fs)
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(self.bm, faces=faces)
        self._apply_box_uv(faces, tile_m=tile_m)

    def add_prism_yz(self, pts_yz, x0, x1, mat_key, tile_m=1.6):
        mi = self._get_mat_index(mat_key)
        left = [self.bm.verts.new((x0, y, z)) for (y, z) in pts_yz]
        right = [self.bm.verts.new((x1, y, z)) for (y, z) in pts_yz]
        n = len(pts_yz)
        faces = []
        for loop_v in (left, list(reversed(right))):
            try:
                f = self.bm.faces.new(loop_v)
                f.material_index = mi
                faces.append(f)
            except ValueError:
                pass
        for i in range(n):
            j = (i + 1) % n
            try:
                fs = self.bm.faces.new((left[j], left[i], right[i], right[j]))
                fs.material_index = mi
                faces.append(fs)
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(self.bm, faces=faces)
        self._apply_box_uv(faces, tile_m=tile_m)

    def add_quad_uv(self, p0, p1, p2, p3, mat_key, uv0=(0, 0), uv1=(1, 0), uv2=(1, 1), uv3=(0, 1)):
        mi = self._get_mat_index(mat_key)
        vs = [self.bm.verts.new(p) for p in (p0, p1, p2, p3)]
        f = self.bm.faces.new(vs)
        f.material_index = mi
        for lp, uv in zip(f.loops, (uv0, uv1, uv2, uv3)):
            lp[self.uv_layer].uv = uv
        return f

    def add_tri_uv(self, p0, p1, p2, mat_key, uv0=(0, 0), uv1=(1, 0), uv2=(0.5, 1)):
        mi = self._get_mat_index(mat_key)
        vs = [self.bm.verts.new(p) for p in (p0, p1, p2)]
        f = self.bm.faces.new(vs)
        f.material_index = mi
        for lp, uv in zip(f.loops, (uv0, uv1, uv2)):
            lp[self.uv_layer].uv = uv
        return f

    def add_arch_frame(self, cx, cy, z_spring, r_in, r_out, depth, axis="Y", mat_key="granite", segs=14, tile_m=1.5):
        mi = self._get_mat_index(mat_key)
        faces = []
        hd = depth * 0.5
        for i in range(segs):
            a0 = math.pi * (i / segs)
            a1 = math.pi * ((i + 1) / segs)
            pts2d = [
                (math.cos(a0) * r_in, z_spring + math.sin(a0) * r_in),
                (math.cos(a0) * r_out, z_spring + math.sin(a0) * r_out),
                (math.cos(a1) * r_out, z_spring + math.sin(a1) * r_out),
                (math.cos(a1) * r_in, z_spring + math.sin(a1) * r_in),
            ]
            if axis == "Y":
                f_pts = [(cx + h, cy - hd, z) for (h, z) in pts2d]
                b_pts = [(cx + h, cy + hd, z) for (h, z) in pts2d]
            else:
                f_pts = [(cx - hd, cy + h, z) for (h, z) in pts2d]
                b_pts = [(cx + hd, cy + h, z) for (h, z) in pts2d]
            fv = [self.bm.verts.new(p) for p in f_pts]
            bv = [self.bm.verts.new(p) for p in b_pts]
            for verts in (
                (fv[0], fv[1], fv[2], fv[3]),
                (bv[3], bv[2], bv[1], bv[0]),
                (fv[0], fv[3], bv[3], bv[0]),
                (fv[1], bv[1], bv[2], fv[2]),
                (fv[0], bv[0], bv[1], fv[1]),
                (fv[3], fv[2], bv[2], bv[3]),
            ):
                try:
                    f = self.bm.faces.new(verts)
                    f.material_index = mi
                    faces.append(f)
                except ValueError:
                    pass
        bmesh.ops.recalc_face_normals(self.bm, faces=faces)
        self._apply_box_uv(faces, tile_m=tile_m)

    def add_hip_roof(self, x0, x1, y0, y1, z_eave, z_ridge, mat_roof="copper_roof", mat_trim="copper_trim", overhang=0.45, u_scale=3.6):
        lx0, lx1 = x0 - overhang, x1 + overhang
        ly0, ly1 = y0 - overhang, y1 + overhang
        w, d = lx1 - lx0, ly1 - ly0
        cx, cy = (lx0 + lx1) * 0.5, (ly0 + ly1) * 0.5
        inset = min(min(w, d) * 0.48, max(0.8, (z_ridge - z_eave) * 1.15))

        SW, SE, NE, NW = (lx0, ly0, z_eave), (lx1, ly0, z_eave), (lx1, ly1, z_eave), (lx0, ly1, z_eave)
        if w >= d:
            RL, RR = (lx0 + inset, cy, z_ridge), (lx1 - inset, cy, z_ridge)
            self.add_quad_uv(SW, SE, RR, RL, mat_roof, (0, 0), (w / u_scale, 0), ((w - inset) / u_scale, 2.0), (inset / u_scale, 2.0))
            self.add_quad_uv(NE, NW, RL, RR, mat_roof, (0, 0), (w / u_scale, 0), ((w - inset) / u_scale, 2.0), (inset / u_scale, 2.0))
            self.add_tri_uv(NW, SW, RL, mat_roof, (0, 0), (d / u_scale, 0), (d / u_scale * 0.5, 2.0))
            self.add_tri_uv(SE, NE, RR, mat_roof, (0, 0), (d / u_scale, 0), (d / u_scale * 0.5, 2.0))
            self.add_box(RL[0] - 0.15, RR[0] + 0.15, cy - 0.14, cy + 0.14, z_ridge - 0.08, z_ridge + 0.16, mat_trim, 1.4)
        else:
            RS, RN = (cx, ly0 + inset, z_ridge), (cx, ly1 - inset, z_ridge)
            self.add_quad_uv(SE, NE, RN, RS, mat_roof, (0, 0), (d / u_scale, 0), ((d - inset) / u_scale, 2.0), (inset / u_scale, 2.0))
            self.add_quad_uv(NW, SW, RS, RN, mat_roof, (0, 0), (d / u_scale, 0), ((d - inset) / u_scale, 2.0), (inset / u_scale, 2.0))
            self.add_tri_uv(SW, SE, RS, mat_roof, (0, 0), (w / u_scale, 0), (w / u_scale * 0.5, 2.0))
            self.add_tri_uv(NE, NW, RN, mat_roof, (0, 0), (w / u_scale, 0), (w / u_scale * 0.5, 2.0))
            self.add_box(cx - 0.14, cx + 0.14, RS[1] - 0.15, RN[1] + 0.15, z_ridge - 0.08, z_ridge + 0.16, mat_trim, 1.4)

    def add_paljak_giwa_roof(self, x0, x1, y0, y1, z_eave, z_ridge, overhang=1.45, long_axis="Y", add_ribs=True):
        """
        Authentic Korean Paljak (hip-and-gable) concave matte earthenware clay giwa roof!
        Features flared concave catenary slopes, upturned corner eaves (귀솟음),
        triangular timber hapgak (합각) gable ends, white lime ridges (용마루/내림마루/추녀마루),
        and faceted matte clay sukiwa barrel ribs (non-metallic!).
        """
        lx0, lx1 = x0 - overhang, x1 + overhang
        ly0, ly1 = y0 - overhang, y1 + overhang
        cx, cy = (lx0 + lx1) * 0.5, (ly0 + ly1) * 0.5
        hw = (lx1 - lx0) * 0.5
        hd = (ly1 - ly0) * 0.5
        h_tot = z_ridge - z_eave

        # Normalize to local coordinates where U is along ridge, V is across slope!
        if long_axis == "Y":
            half_u, half_v = hd, hw
            def to_w(u, v, z): return (cx + v, cy + u, z)
        else:
            half_u, half_v = hw, hd
            def to_w(u, v, z): return (cx + u, cy + v, z)

        # 4-segment concave slope profile from ridge (t=0) to eave (t=1)
        ts = [0.0, 0.25, 0.50, 0.75, 1.0]
        def slope_z(t):
            # Concave Korean roof curve dipping 17% below linear chord
            return z_ridge * (1.0 - t) + z_eave * t - h_tot * 0.17 * math.sin(t * math.pi)
        def corner_lift(u_frac, v_frac):
            return 0.28 * (abs(u_frac) ** 2.2) * (abs(v_frac) ** 1.4)

        # Ridge half-length (inset for upper gable hapgak & hipped lower eaves)
        ridge_u = max(0.8, half_u - min(half_v * 0.72, half_u * 0.42))
        hapgak_v = half_v * 0.44
        hapgak_z = slope_z(0.44) - 0.08

        # 1. Main Front & Rear Concave Slopes (full width expanding from ridge_u to half_u)
        nu = 10
        for side in (-1, 1):
            for k in range(len(ts) - 1):
                ta, tb = ts[k], ts[k + 1]
                va, vb = side * half_v * ta, side * half_v * tb
                ua_max = ridge_u + (half_u - ridge_u) * ta
                ub_max = ridge_u + (half_u - ridge_u) * tb
                za0, zb0 = slope_z(ta), slope_z(tb)
                for j in range(nu):
                    fa0, fa1 = -1.0 + 2.0 * (j / nu), -1.0 + 2.0 * ((j + 1) / nu)
                    p0 = to_w(fa0 * ua_max, va, za0 + corner_lift(fa0, ta))
                    p1 = to_w(fa1 * ua_max, va, za0 + corner_lift(fa1, ta))
                    p2 = to_w(fa1 * ub_max, vb, zb0 + corner_lift(fa1, tb))
                    p3 = to_w(fa0 * ub_max, vb, zb0 + corner_lift(fa0, tb))
                    uv0, uv1 = (j * 0.85, ta * 2.4), ((j + 1) * 0.85, ta * 2.4)
                    uv2, uv3 = ((j + 1) * 0.85, tb * 2.4), (j * 0.85, tb * 2.4)
                    if (side == 1) == (long_axis == "Y"):
                        self.add_quad_uv(p0, p1, p2, p3, "giwa_roof", uv0, uv1, uv2, uv3)
                    else:
                        self.add_quad_uv(p1, p0, p3, p2, "giwa_roof", uv1, uv0, uv3, uv2)

        # 2. End Hip Slopes (below the triangular hapgak gable!) & Timber Hapgak Walls
        for end_s in (-1, 1):
            # Lower hip skirt from hapgak level (t=0.44) out to outer eave (t=1.0)
            t_hip = [0.44, 0.63, 0.82, 1.0]
            nv = 6
            for k in range(len(t_hip) - 1):
                ta, tb = t_hip[k], t_hip[k + 1]
                ua = end_s * (ridge_u + (half_u - ridge_u) * ta)
                ub = end_s * (ridge_u + (half_u - ridge_u) * tb)
                va_max, vb_max = half_v * ta, half_v * tb
                za0, zb0 = slope_z(ta), slope_z(tb)
                for j in range(nv):
                    fa0, fa1 = -1.0 + 2.0 * (j / nv), -1.0 + 2.0 * ((j + 1) / nv)
                    p0 = to_w(ua, fa0 * va_max, za0 + corner_lift(1.0, ta * abs(fa0)))
                    p1 = to_w(ua, fa1 * va_max, za0 + corner_lift(1.0, ta * abs(fa1)))
                    p2 = to_w(ub, fa1 * vb_max, zb0 + corner_lift(1.0, tb * abs(fa1)))
                    p3 = to_w(ub, fa0 * vb_max, zb0 + corner_lift(1.0, tb * abs(fa0)))
                    uv0, uv1 = (j * 0.7, ta * 2.2), ((j + 1) * 0.7, ta * 2.2)
                    uv2, uv3 = ((j + 1) * 0.7, tb * 2.2), (j * 0.7, tb * 2.2)
                    if (end_s == 1) == (long_axis == "Y"):
                        self.add_quad_uv(p1, p0, p3, p2, "giwa_roof", uv1, uv0, uv3, uv2)
                    else:
                        self.add_quad_uv(p0, p1, p2, p3, "giwa_roof", uv0, uv1, uv2, uv3)

            # Triangular Hapgak (합각) gable infill panel recessed cleanly at end_s * ridge_u
            u_hg = end_s * (ridge_u + 0.05)
            p_top = to_w(u_hg, 0.0, z_ridge + 0.05)
            p_l = to_w(u_hg + end_s * (half_u - ridge_u) * 0.44, -hapgak_v, hapgak_z)
            p_r = to_w(u_hg + end_s * (half_u - ridge_u) * 0.44, hapgak_v, hapgak_z)
            self.add_tri_uv(p_l, p_r, p_top, "hanok_plaster", (0, 0), (1, 0), (0.5, 1))
            self.add_tri_uv(p_r, p_l, p_top, "hanok_plaster", (1, 0), (0, 0), (0.5, 1))
            # Dark crimson bargeboards (박공) framing the hapgak triangle
            self.add_oriented_cylinder(p_top, p_l, 0.13, 0.13, 6, "wood_crimson", smooth=False)
            self.add_oriented_cylinder(p_top, p_r, 0.13, 0.13, 6, "wood_crimson", smooth=False)

        # 3. Faceted Matte Clay Sukiwa Barrel Ribs (smooth=False, zero metallic highlight!)
        if add_ribs:
            n_ribs = max(14, min(36, int(ridge_u * 4.2)))
            for side in (-1, 1):
                for ri in range(n_ribs):
                    fu = -0.96 + 1.92 * (ri / max(1, n_ribs - 1))
                    for k in range(len(ts) - 1):
                        ta, tb = ts[k], ts[k + 1]
                        ua = fu * (ridge_u + (half_u - ridge_u) * ta)
                        ub = fu * (ridge_u + (half_u - ridge_u) * tb)
                        p0 = to_w(ua, side * half_v * ta, slope_z(ta) + corner_lift(fu, ta) + 0.055)
                        p1 = to_w(ub, side * half_v * tb, slope_z(tb) + corner_lift(fu, tb) + 0.055)
                        self.add_oriented_cylinder(p0, p1, 0.055, 0.055, 5, "giwa_dark", smooth=False, tile_m=0.9)

        # 4. Sweeping White Lime Main Ridge (용마루) & Corner Hip Ridges (내림마루 / 추녀마루)
        for j in range(8):
            fa = -1.0 + 2.0 * (j / 8.0)
            fb = -1.0 + 2.0 * ((j + 1) / 8.0)
            za = z_ridge + 0.22 + 0.16 * (fa * fa)
            zb = z_ridge + 0.22 + 0.16 * (fb * fb)
            self.add_oriented_cylinder(to_w(fa * ridge_u, 0, za), to_w(fb * ridge_u, 0, zb), 0.18, 0.18, 6, "lime_ridge", smooth=False)
            self.add_oriented_cylinder(to_w(fa * ridge_u, 0, za + 0.20), to_w(fb * ridge_u, 0, zb + 0.20), 0.14, 0.14, 6, "giwa_dark", smooth=False)

        for end_s in (-1, 1):
            # Yongdu / Chimi end finials on main ridge
            self.add_cylinder(*to_w(end_s * ridge_u, 0, 0)[:2], z_ridge + 0.35, z_ridge + 0.85, 0.18, 0.09, 6, "giwa_dark")
            for side in (-1, 1):
                for k in range(len(ts) - 1):
                    ta, tb = ts[k], ts[k + 1]
                    ua = end_s * (ridge_u + (half_u - ridge_u) * ta)
                    ub = end_s * (ridge_u + (half_u - ridge_u) * tb)
                    va, vb = side * half_v * ta, side * half_v * tb
                    za = slope_z(ta) + corner_lift(1.0, ta) + 0.14
                    zb = slope_z(tb) + corner_lift(1.0, tb) + 0.14
                    self.add_oriented_cylinder(to_w(ua, va, za), to_w(ub, vb, zb), 0.13, 0.13, 6, "lime_ridge", smooth=False)
                    self.add_oriented_cylinder(to_w(ua, va, za + 0.14), to_w(ub, vb, zb + 0.14), 0.10, 0.10, 6, "giwa_dark", smooth=False)

    def build_object(self, collection, parent=None):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mk in self.mat_order:
            mesh.materials.append(self.mats_dict[mk])
        obj = bpy.data.objects.new(self.name, mesh)
        collection.objects.link(obj)
        if parent is not None:
            obj.parent = parent
        return obj


def add_window(
    b: ArchMeshBuilder,
    face: str,
    wall_coord: float,
    u_center: float,
    z0: float,
    z1: float,
    width: float,
    arched: bool = False,
    round_arch_top: bool = False,
    keystone: bool = True,
    pediment: bool = False,
    panes_x: int = 2,
    panes_z: int = 4,
    is_door: bool = False,
    surround_mk: str = "red_brick",
    trim_mk: str = "granite",
    sash_mk: str = "sash_white",
):
    """Reusable 3D recessed architectural window/door helper for all Western/modern buildings."""
    def box_loc(u0, u1, n0, n1, zz0, zz1, mk, tm=1.4):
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

    # Side reveals
    box_loc(u0 - 0.13, u0 + 0.04, -0.02, 0.13, z0, z1, surround_mk, 1.3)
    box_loc(u1 - 0.04, u1 + 0.13, -0.02, 0.13, z0, z1, surround_mk, 1.3)

    # Glass / door core
    if is_door:
        z_split = z0 + (z1 - z0) * 0.42
        box_loc(u0 + 0.05, u1 - 0.05, -0.01, 0.04, z0, z_split, "wood_door", 1.2)
        box_loc(u0 + 0.05, u1 - 0.05, -0.01, 0.03, z_split, z1 - 0.04, "glass", 1.0)
    else:
        box_loc(u0 + 0.04, u1 - 0.04, -0.01, 0.03, z0 + 0.04, z1 - 0.04, "glass", 1.0)

    # Frame & muntins
    frame_mk = "wood_door" if is_door else sash_mk
    ft = 0.075
    box_loc(u0 + 0.03, u0 + 0.03 + ft, 0.02, 0.09, z0 + 0.02, z1 - 0.02, frame_mk)
    box_loc(u1 - 0.03 - ft, u1 - 0.03, 0.02, 0.09, z0 + 0.02, z1 - 0.02, frame_mk)
    box_loc(u0 + 0.03, u1 - 0.03, 0.02, 0.09, z0 + 0.02, z0 + 0.02 + ft, frame_mk)
    if not round_arch_top:
        box_loc(u0 + 0.03, u1 - 0.03, 0.02, 0.09, z1 - 0.02 - ft, z1 - 0.02, frame_mk)

    if panes_z >= 2:
        for iz in range(1, panes_z):
            zm = z0 + (z1 - z0) * (iz / panes_z)
            th = 0.052 if iz == panes_z // 2 else 0.026
            box_loc(u0 + 0.05, u1 - 0.05, 0.03, 0.085, zm - th * 0.5, zm + th * 0.5, frame_mk)
    if panes_x >= 2:
        for ix in range(1, panes_x):
            um = u0 + width * (ix / panes_x)
            th = 0.048 if (is_door and ix == 1) else 0.026
            box_loc(um - th * 0.5, um + th * 0.5, 0.03, 0.085, z0 + 0.05, z1 - 0.05, frame_mk)

    # Sill
    if not is_door:
        box_loc(u0 - 0.14, u1 + 0.14, -0.02, 0.21, z0 - 0.15, z0 + 0.03, trim_mk, 1.8)

    # Top treatment
    if round_arch_top:
        # True semicircular Romanesque arched head (e.g. 1926 Keijo Medical Hall 3F!)
        z_sp = z1 - hw * 0.35
        ax = "Y" if face in ("S", "N") else "X"
        off_n = -0.10 if face in ("S", "W") else 0.10
        if face in ("S", "N"):
            b.add_arch_frame(u_center, wall_coord + off_n, z_sp, hw - 0.04, hw + 0.24, 0.22, axis="Y", mat_key=trim_mk, segs=12)
            # Dark glass semicircular fanlight fill
            box_loc(u0 + 0.08, u1 - 0.08, -0.01, 0.03, z_sp, z_sp + hw * 0.88, "glass", 1.0)
        else:
            b.add_arch_frame(wall_coord + off_n, u_center, z_sp, hw - 0.04, hw + 0.24, 0.22, axis="X", mat_key=trim_mk, segs=12)
            box_loc(u0 + 0.08, u1 - 0.08, -0.01, 0.03, z_sp, z_sp + hw * 0.88, "glass", 1.0)
    elif arched:
        box_loc(u0 - 0.12, u1 + 0.12, -0.02, 0.16, z1 - 0.02, z1 + 0.28, surround_mk, 1.2)
        box_loc(u0 - 0.17, u0 + 0.11, -0.02, 0.18, z1 - 0.06, z1 + 0.15, trim_mk, 1.6)
        box_loc(u1 - 0.11, u1 + 0.17, -0.02, 0.18, z1 - 0.06, z1 + 0.15, trim_mk, 1.6)
        if keystone:
            box_loc(u_center - 0.13, u_center + 0.13, -0.02, 0.22, z1 - 0.04, z1 + 0.36, trim_mk, 1.6)
    else:
        box_loc(u0 - 0.15, u1 + 0.15, -0.02, 0.18, z1 - 0.02, z1 + 0.25, trim_mk, 1.8)
        if keystone:
            box_loc(u_center - 0.13, u_center + 0.13, -0.02, 0.23, z1 - 0.04, z1 + 0.32, trim_mk, 1.6)

    if pediment:
        box_loc(u0 - 0.24, u1 + 0.24, -0.02, 0.28, z1 + 0.20, z1 + 0.36, trim_mk, 1.8)
        if face == "S":
            b.add_prism_xz([(u0 - 0.28, z1 + 0.34), (u1 + 0.28, z1 + 0.34), (u_center, z1 + 0.96)], wall_coord - 0.30, wall_coord + 0.02, trim_mk, 1.8)
        elif face == "E":
            b.add_prism_yz([(u0 - 0.28, z1 + 0.34), (u1 + 0.28, z1 + 0.34), (u_center, z1 + 0.96)], wall_coord - 0.02, wall_coord + 0.30, trim_mk, 1.8)


def setup_studio(col, cam_loc, cam_target, lens=34.0, sun_rot=(48, 12, -38), ground_size=120.0):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -1.15

    world = bpy.data.worlds.new("StudioSky")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    wout = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    try:
        sky = nt.nodes.new("ShaderNodeTexSky")
        if hasattr(sky, "sky_type"):
            for st in ("NISHITA", "MULTIPLE_SCATTERING", "SINGLE_SCATTERING"):
                try:
                    sky.sky_type = st
                    break
                except Exception:
                    pass
        if hasattr(sky, "sun_elevation"):
            sky.sun_elevation = math.radians(38.0)
        if hasattr(sky, "sun_rotation"):
            sky.sun_rotation = math.radians(-145.0)
        bg.inputs["Strength"].default_value = 0.28
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    except Exception:
        bg.inputs["Color"].default_value = (0.48, 0.64, 0.86, 1.0)
        bg.inputs["Strength"].default_value = 0.8
    nt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    sun_data = bpy.data.lights.new("KeySun", type="SUN")
    sun_data.energy = 2.0
    sun_data.angle = math.radians(1.5)
    sun_obj = bpy.data.objects.new("KeySun", sun_data)
    sun_obj.rotation_euler = tuple(math.radians(a) for a in sun_rot)
    col.objects.link(sun_obj)

    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=ground_size)
    gmesh = bpy.data.meshes.new("StudioGround_Mesh")
    bm.to_mesh(gmesh)
    bm.free()
    gmesh.materials.append(make_pbr_mat("Mat_StudioGround", base_color=(0.56, 0.54, 0.50, 1.0), roughness=0.92))
    gobj = bpy.data.objects.new("StudioGround", gmesh)
    gobj.location = (0.0, 0.0, -0.02)
    col.objects.link(gobj)

    cdata = bpy.data.cameras.new("Cam_Preview")
    cdata.lens = lens
    cdata.clip_end = 1000.0
    cobj = bpy.data.objects.new("Cam_Preview", cdata)
    cobj.location = Vector(cam_loc)
    direction = Vector(cam_target) - Vector(cam_loc)
    cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cobj)
    scene.camera = cobj
    return cobj


def save_export_render(building_id, root, objs, render_name=None):
    blend_path = os.path.join(BASE_DIR, "blender", f"{building_id}.blend")
    glb_path = os.path.join(MODELS_DIR, f"{building_id}.glb")
    guard_master_model_write(model_id=building_id, target_path=blend_path)
    guard_master_model_write(model_id=building_id, target_path=glb_path)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)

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
        export_texcoords=True,
        export_normals=True,
    )

    render_path = None
    if render_name:
        render_path = os.path.join(RENDER_DIR, f"{render_name}.png")
        bpy.context.scene.render.filepath = render_path
        bpy.ops.render.render(write_still=True)

    return {
        "id": building_id,
        "blend": blend_path,
        "glb": glb_path,
        "glb_kb": os.path.getsize(glb_path) // 1024 if os.path.exists(glb_path) else 0,
        "verts": sum(len(o.data.vertices) for o in objs),
        "polys": sum(len(o.data.polygons) for o in objs),
        "render": render_path,
    }
