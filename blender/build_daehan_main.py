#!/usr/bin/env python3
"""
Precision Architectural 3D Model of Seoul Daehan Uiwon Main Hall (대한의원 본관, 1908, 사적 제248호).
Built from 1st-hand Cultural Heritage Administration measured CAD drawings:
  report3.pdf A-007 (1F Plan), A-010 (Roof Plan), A-011 (South Elevation),
  A-012 (West Elevation), A-014 (North Rear Elevation),
  plus Seoul National Univ. Hospital Medical Museum clock tower drawings (clock4/clock5)
  and 1910/1915/2025 photographs.

Coordinate convention:
  - Building modeled symmetrically in local space:
      X in [-22.78, +22.78] (45.56m East-West)
      Y in [-7.495, +7.495] (14.99m North-South; -Y = South Front, +Y = North Rear)
      Z = 0.0 at GL (foundation skirt down to -3.80m, ridge +14.13m, spire +29.719m)
  - Root Empty placed at (+0.90, +4.65, 0.0), rot_z = +0.0079 rad to align exactly
    with OSM w614138825 polygon in viewer/data/buildings.json (center [0, 0]).
"""
import math
import os
import bpy
import bmesh
from mathutils import Matrix, Vector

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX_DIR = os.path.join(BASE_DIR, "blender", "textures")
BLEND_OUT = os.path.join(BASE_DIR, "blender", "daehan_main.blend")
GLB_OUT = os.path.join(BASE_DIR, "viewer", "assets", "models", "daehan_main.glb")
RENDER_DIR = os.path.join(BASE_DIR, "blender", "renders")
os.makedirs(RENDER_DIR, exist_ok=True)
os.makedirs(os.path.dirname(GLB_OUT), exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Scene Cleanup & Collections
# ---------------------------------------------------------------------------
def clear_scene():
    # Cleanly remove objects, child collections, and unused datablocks without touching UI or MCP timers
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


# ---------------------------------------------------------------------------
# 2. PBR Materials Library (with Packed High-Res Albedo / Normal / Roughness)
# ---------------------------------------------------------------------------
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


def build_materials():
    return {
        "red_brick": make_pbr_mat(
            "Mat_RedBrick",
            albedo_file="red_brick_albedo.png",
            normal_file="red_brick_normal.png",
            rough_file="red_brick_roughness.png",
            metallic=0.0,
            roughness=0.84,
            normal_strength=0.95,
        ),
        "plinth_brick": make_pbr_mat(
            "Mat_PlinthBrick",
            albedo_file="plinth_brick_albedo.png",
            normal_file="plinth_brick_normal.png",
            rough_file="plinth_brick_roughness.png",
            metallic=0.0,
            roughness=0.86,
            normal_strength=1.0,
        ),
        "granite": make_pbr_mat(
            "Mat_Granite",
            albedo_file="granite_albedo.png",
            normal_file="granite_normal.png",
            rough_file="granite_roughness.png",
            metallic=0.0,
            roughness=0.76,
            normal_strength=0.65,
        ),
        "granite_dark": make_pbr_mat(
            "Mat_GraniteFoundation",
            base_color=(0.46, 0.44, 0.41, 1.0),
            normal_file="granite_normal.png",
            metallic=0.0,
            roughness=0.88,
            normal_strength=0.7,
        ),
        "copper_roof": make_pbr_mat(
            "Mat_CopperRoof",
            base_color=(0.19, 0.20, 0.185, 1.0),
            normal_file="copper_roof_normal.png",
            rough_file="copper_roof_roughness.png",
            metallic=0.22,
            roughness=0.52,
            normal_strength=1.10,
        ),
        "copper_trim": make_pbr_mat(
            "Mat_CopperTrim",
            base_color=(0.036, 0.024, 0.020, 1.0),
            metallic=0.22,
            roughness=0.46,
        ),
        "copper_sheet": make_pbr_mat(
            "Mat_CopperSheet",
            base_color=(0.048, 0.030, 0.024, 1.0),
            metallic=0.20,
            roughness=0.52,
        ),
        "copper_dome_patina": make_pbr_mat(
            "Mat_CopperDomePatina",
            base_color=(0.038, 0.033, 0.029, 1.0),
            metallic=0.26,
            roughness=0.45,
        ),
        "copper_skirt_green": make_pbr_mat(
            "Mat_CopperSkirtGreen",
            base_color=(0.026, 0.036, 0.030, 1.0),
            metallic=0.22,
            roughness=0.58,
        ),
        "copper_deck_black": make_pbr_mat(
            "Mat_CopperDeckBlack",
            base_color=(0.014, 0.014, 0.014, 1.0),
            metallic=0.16,
            roughness=0.60,
        ),
        "tower_granite": make_pbr_mat(
            "Mat_TowerGranite",
            base_color=(0.28, 0.24, 0.20, 1.0),
            normal_file="granite_normal.png",
            rough_file="granite_roughness.png",
            metallic=0.0,
            roughness=0.80,
            normal_strength=0.65,
        ),
        "white_plaster": make_pbr_mat(
            "Mat_WhitePlaster",
            albedo_file="white_plaster_albedo.png",
            normal_file="white_plaster_normal.png",
            metallic=0.0,
            roughness=0.72,
            normal_strength=0.35,
        ),
        "tower_white": make_pbr_mat(
            "Mat_TowerWhite",
            base_color=(0.95, 0.95, 0.96, 1.0),
            normal_file="white_plaster_normal.png",
            metallic=0.0,
            roughness=0.62,
            normal_strength=0.12,
        ),
        "tower_window_grey": make_pbr_mat(
            "Mat_TowerWindowGrey",
            base_color=(0.44, 0.47, 0.51, 1.0),
            metallic=0.0,
            roughness=0.52,
        ),
        "tower_obs_glass": make_pbr_mat(
            "Mat_TowerObsGlass",
            base_color=(0.088, 0.098, 0.112, 1.0),
            metallic=0.08,
            roughness=0.22,
        ),
        "taegeuk_red": make_pbr_mat(
            "Mat_TaegeukRed",
            base_color=(0.56, 0.04, 0.04, 1.0),
            metallic=0.0,
            roughness=0.45,
        ),
        "taegeuk_blue": make_pbr_mat(
            "Mat_TaegeukBlue",
            base_color=(0.03, 0.14, 0.44, 1.0),
            metallic=0.0,
            roughness=0.45,
        ),
        "sash_white": make_pbr_mat(
            "Mat_WindowSash",
            base_color=(0.40, 0.44, 0.47, 1.0),
            metallic=0.0,
            roughness=0.50,
        ),
        "wood_door": make_pbr_mat(
            "Mat_WoodDoor",
            base_color=(0.10, 0.085, 0.075, 1.0),
            metallic=0.04,
            roughness=0.52,
        ),
        "glass": make_pbr_mat(
            "Mat_WindowGlass",
            base_color=(0.105, 0.122, 0.138, 1.0),
            metallic=0.10,
            roughness=0.20,
        ),
        "warm_glass": make_pbr_mat(
            "Mat_WarmTransomGlass",
            base_color=(0.34, 0.25, 0.14, 1.0),
            metallic=0.06,
            roughness=0.26,
        ),
        "shadow_void": make_pbr_mat(
            "Mat_ShadowVoid",
            base_color=(0.04, 0.04, 0.045, 1.0),
            metallic=0.0,
            roughness=0.95,
        ),
        "clock_face": make_pbr_mat(
            "Mat_ClockFace",
            albedo_file="clock_face.png",
            metallic=0.0,
            roughness=0.36,
        ),
        "plaque": make_pbr_mat(
            "Mat_PlaqueDaehan",
            albedo_file="plaque_daehan.png",
            metallic=0.08,
            roughness=0.42,
        ),
    }


# ---------------------------------------------------------------------------
# 3. Clean Multi-Material BMesh Builder with Physical-Meter Box UVs
# ---------------------------------------------------------------------------
class ArchMeshBuilder:
    """Accumulates crisp architectural geometry into a single multi-material Blender object."""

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

    def add_cylinder(self, cx, cy, z0, z1, r_bot, r_top, segs, mat_key, tile_m=1.8, smooth=False, rot_z=0.0):
        h = z1 - z0
        if h <= 1e-5:
            return
        mat = Matrix.Translation((cx, cy, (z0 + z1) * 0.5)) @ Matrix.Rotation(rot_z, 4, "Z")
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=True,
            cap_tris=False,
            segments=segs,
            radius1=r_bot,
            radius2=r_top,
            depth=h,
            matrix=mat,
        )
        mi = self._get_mat_index(mat_key)
        faces = list({f for v in res["verts"] for f in v.link_faces})
        for f in faces:
            f.material_index = mi
            f.smooth = smooth
        self._apply_box_uv(faces, tile_m=tile_m)

    def add_sphere(self, cx, cy, cz, r, mat_key, segs=12, rings=8):
        mat = Matrix.Translation((cx, cy, cz))
        res = bmesh.ops.create_uvsphere(
            self.bm, u_segments=segs, v_segments=rings, radius=r, matrix=mat
        )
        mi = self._get_mat_index(mat_key)
        faces = list({f for v in res["verts"] for f in v.link_faces})
        for f in faces:
            f.material_index = mi
            f.smooth = True
        self._apply_box_uv(faces, tile_m=1.0)

    def add_lathe(self, cx, cy, z_base, profile_rz, segs, mat_key, smooth=True, tile_m=1.8, rot_z=0.0):
        """Revolve a list of (radius, z_rel) points around vertical axis (cx, cy)."""
        mi = self._get_mat_index(mat_key)
        rings = []
        for r, zr in profile_rz:
            ring = []
            for s in range(segs):
                ang = rot_z + (2.0 * math.pi * s) / segs
                v = self.bm.verts.new((cx + math.cos(ang) * r, cy + math.sin(ang) * r, z_base + zr))
                ring.append(v)
            rings.append(ring)

        new_faces = []
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                try:
                    f = self.bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                    f.material_index = mi
                    f.smooth = smooth
                    # Cylindrical UV for crisp vertical standing-seam texture on domes
                    u0 = s / segs * 4.0
                    u1 = (s + 1) / segs * 4.0
                    v0 = profile_rz[i][1] / tile_m
                    v1 = profile_rz[i + 1][1] / tile_m
                    for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                        lp[self.uv_layer].uv = uv
                    new_faces.append(f)
                except ValueError:
                    pass
        # Top cap
        if len(rings[-1]) >= 3 and profile_rz[-1][0] > 1e-4:
            try:
                f = self.bm.faces.new(rings[-1])
                f.material_index = mi
                self._apply_box_uv([f], tile_m=tile_m)
            except ValueError:
                pass
        return new_faces

    def add_prism_xz(self, pts_xz, y0, y1, mat_key, tile_m=1.6):
        """Extrude a 2D polygon in the (X, Z) plane along Y from y0 to y1."""
        mi = self._get_mat_index(mat_key)
        front = [self.bm.verts.new((x, y0, z)) for (x, z) in pts_xz]
        back = [self.bm.verts.new((x, y1, z)) for (x, z) in pts_xz]
        n = len(pts_xz)
        faces = []
        try:
            f_front = self.bm.faces.new(front)
            f_front.material_index = mi
            faces.append(f_front)
        except ValueError:
            pass
        try:
            f_back = self.bm.faces.new(list(reversed(back)))
            f_back.material_index = mi
            faces.append(f_back)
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
        """Extrude a 2D polygon in the (Y, Z) plane along X from x0 to x1."""
        mi = self._get_mat_index(mat_key)
        front = [self.bm.verts.new((x0, y, z)) for (y, z) in pts_yz]
        back = [self.bm.verts.new((x1, y, z)) for (y, z) in pts_yz]
        n = len(pts_yz)
        faces = []
        try:
            f_front = self.bm.faces.new(front)
            f_front.material_index = mi
            faces.append(f_front)
        except ValueError:
            pass
        try:
            f_back = self.bm.faces.new(list(reversed(back)))
            f_back.material_index = mi
            faces.append(f_back)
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

    def add_quad_uv(self, p0, p1, p2, p3, mat_key, uv0=(0, 0), uv1=(1, 0), uv2=(1, 1), uv3=(0, 1)):
        """Add an oriented quad with explicit UVs (e.g., clock dial, plaque, roof slope)."""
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

    def add_oriented_disc_uv(self, center, u_axis, v_axis, radius, segs, mat_key):
        """Circular disc with exact planar [0..1]×[0..1] UVs (for clock dials)."""
        mi = self._get_mat_index(mat_key)
        c = Vector(center)
        ua = Vector(u_axis)
        va = Vector(v_axis)
        vc = self.bm.verts.new(c)
        ring = []
        for s in range(segs):
            ang = (2.0 * math.pi * s) / segs
            ca, sa = math.cos(ang), math.sin(ang)
            pt = c + ua * (ca * radius) + va * (sa * radius)
            ring.append((self.bm.verts.new(pt), (0.5 + 0.5 * ca, 0.5 + 0.5 * sa)))
        for s in range(segs):
            sn = (s + 1) % segs
            v1, uv1 = ring[s]
            v2, uv2 = ring[sn]
            f = self.bm.faces.new((vc, v1, v2))
            f.material_index = mi
            f.loops[0][self.uv_layer].uv = (0.5, 0.5)
            f.loops[1][self.uv_layer].uv = uv1
            f.loops[2][self.uv_layer].uv = uv2

    def add_arch_frame(self, cx, cy, z_spring, r_in, r_out, depth_y, axis="Y", mat_key="granite", segs=14, tile_m=1.5):
        """Build a solid 3D curved semicircular arch ring (with thickness along axis)."""
        mi = self._get_mat_index(mat_key)
        faces = []
        hd = depth_y * 0.5
        for i in range(segs):
            a0 = math.pi * (i / segs)
            a1 = math.pi * ((i + 1) / segs)
            # 4 corners in arch plane (local horizontal h, vertical z)
            pts2d = [
                (math.cos(a0) * r_in, z_spring + math.sin(a0) * r_in),
                (math.cos(a0) * r_out, z_spring + math.sin(a0) * r_out),
                (math.cos(a1) * r_out, z_spring + math.sin(a1) * r_out),
                (math.cos(a1) * r_in, z_spring + math.sin(a1) * r_in),
            ]
            if axis == "Y":
                f_pts = [(cx + h, cy - hd, z) for (h, z) in pts2d]
                b_pts = [(cx + h, cy + hd, z) for (h, z) in pts2d]
            else:  # axis == "X" (arch runs along Y, thickness along X)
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


# ---------------------------------------------------------------------------
# 4. Architectural Window & Door Assembly Helper (Real 3D Recessed Frames!)
# ---------------------------------------------------------------------------
def add_window(
    b: ArchMeshBuilder,
    face: str,          # 'S' (-Y), 'N' (+Y), 'W' (-X), 'E' (+X)
    wall_coord: float,  # wall surface coordinate along normal axis
    u_center: float,    # center along facade horizontal axis (X for S/N, Y for W/E)
    z0: float,          # sill level
    z1: float,          # lintel/head level
    width: float,
    arched: bool = False,
    keystone: bool = True,
    pediment: bool = False,
    panes_x: int = 2,
    panes_z: int = 4,
    is_door: bool = False,
    surround_mk: str = "red_brick",
    style: str = "auto",  # 'wing_2f', 'arch_1f', 'plain_rear', 'pediment', 'minimal', 'auto'
):
    """
    Constructs a detailed 3D architectural window/door assembly projecting cleanly
    with recessed glass depth, slender grey timber mullions, stone sill, and
    authentic surround type matched to HS248 3D scan & A-011~A-014 elevations.
    """
    if style == "auto":
        if pediment:
            style = "pediment"
        elif arched:
            style = "arch_1f"
        else:
            style = "wing_2f"

    # Coordinate mapping: local (u along wall, n outward normal from wall, z vertical)
    def box_loc(u0, u1, n0, n1, zz0, zz1, mk, tm=1.4):
        if face == "S":
            b.add_box(u0, u1, wall_coord - n1, wall_coord - n0, zz0, zz1, mk, tile_m=tm)
        elif face == "N":
            b.add_box(u0, u1, wall_coord + n0, wall_coord + n1, zz0, zz1, mk, tile_m=tm)
        elif face == "W":
            b.add_box(wall_coord - n1, wall_coord - n0, u0, u1, zz0, zz1, mk, tile_m=tm)
        elif face == "E":
            b.add_box(wall_coord + n0, wall_coord + n1, u0, u1, zz0, zz1, mk, tile_m=tm)

    def prism_loc(pts_uz, n0, n1, mk, tm=1.4):
        if face == "S":
            b.add_prism_xz(pts_uz, wall_coord - n1, wall_coord - n0, mk, tile_m=tm)
        elif face == "N":
            b.add_prism_xz(pts_uz, wall_coord + n0, wall_coord + n1, mk, tile_m=tm)
        elif face == "W":
            b.add_prism_yz(pts_uz, wall_coord - n1, wall_coord - n0, mk, tile_m=tm)
        elif face == "E":
            b.add_prism_yz(pts_uz, wall_coord + n0, wall_coord + n1, mk, tile_m=tm)

    hw = width * 0.5
    u0, u1 = u_center - hw, u_center + hw
    arch_sag = 0.0
    if arched:
        arch_sag = 0.16 if is_door else (0.11 if width >= 0.70 else 0.065)
    z_spr = z1 - arch_sag

    # Slim outer brick/stone reveal cheek creating crisp recessed shadow without bloating width
    box_loc(u0 - 0.08, u0 + 0.02, -0.02, 0.09, z0, z_spr, surround_mk, 1.3)
    box_loc(u1 - 0.02, u1 + 0.08, -0.02, 0.09, z0, z_spr, surround_mk, 1.3)

    # Recessed glass pane & dark shadow backing
    if is_door:
        z_split = z0 + (z1 - z0) * 0.44
        door_mk = "sash_white" if face in ("W", "E") else "wood_door"
        box_loc(u0 + 0.04, u1 - 0.04, -0.01, 0.04, z0, z_split, door_mk, 1.2)
        box_loc(u0 + 0.04, u1 - 0.04, -0.01, 0.03, z_split, z1 - 0.02, "glass", 1.0)
        # Side door / vestibule door leaf panels & central meeting stile
        if face in ("W", "E"):
            for sgn_l in (-1, 1):
                lc = u_center + sgn_l * (width * 0.24)
                for pz0, pz1 in ((z0 + 0.14, z0 + 0.78), (z0 + 0.90, z_split - 0.10)):
                    box_loc(lc - width * 0.15, lc + width * 0.15, 0.035, 0.055, pz0, pz1, "sash_white", 1.0)
    else:
        box_loc(u0 + 0.03, u1 - 0.03, -0.01, 0.03, z0 + 0.03, z1 - 0.01, "glass", 1.0)

    # Slender cool-grey painted 3D wooden sash frame (matches HS248 scan & photos!)
    frame_mk = "sash_white" if (not is_door or face in ("W", "E")) else "wood_door"
    ft = 0.050 if width >= 0.70 else 0.038
    box_loc(u0 + 0.02, u0 + 0.02 + ft, 0.02, 0.075, z0 + 0.02, z_spr, frame_mk)
    box_loc(u1 - 0.02 - ft, u1 - 0.02, 0.02, 0.075, z0 + 0.02, z_spr, frame_mk)
    box_loc(u0 + 0.02, u1 - 0.02, 0.02, 0.075, z0 + 0.02, z0 + 0.02 + ft, frame_mk)

    if arched:
        # True curved segmental arch top sash frame + brick spandrel corners filling above the curve!
        n_seg_a = 10
        inner_arc = []
        outer_arc = []
        for k in range(n_seg_a + 1):
            t = k / n_seg_a
            uu = (u0 + 0.02) + (width - 0.04) * t
            sn = math.sin(math.pi * t)
            zz_out = z_spr + arch_sag * sn
            zz_in = max(z_spr - ft * 0.35, zz_out - ft)
            outer_arc.append((uu, zz_out))
            inner_arc.append((uu, zz_in))
        prism_loc(outer_arc + list(reversed(inner_arc)), 0.02, 0.078, frame_mk, 1.0)
        # Left & right red-brick segmental arch spandrels masking the rectangular glass corners!
        mid_i = n_seg_a // 2
        sp_L = [(u0 - 0.08, z_spr), (u_center + 0.01, z1 + 0.04), (u0 - 0.08, z1 + 0.04)]
        sp_L_poly = [(u0 - 0.08, z_spr)] + outer_arc[: mid_i + 1] + [(u_center, z1 + 0.08), (u0 - 0.08, z1 + 0.08)]
        sp_R_poly = outer_arc[mid_i:] + [(u1 + 0.08, z_spr), (u1 + 0.08, z1 + 0.08), (u_center, z1 + 0.08)]
        prism_loc(sp_L_poly, -0.02, 0.095, surround_mk, 1.25)
        prism_loc(sp_R_poly, -0.02, 0.095, surround_mk, 1.25)
    else:
        box_loc(u0 + 0.02, u1 - 0.02, 0.02, 0.075, z1 - 0.02 - ft, z1 - 0.02, frame_mk)

    # Authentic double-hung sash subdivision & fine margin muntins (HS248 scan & daehan_2025.jpg!)
    if is_door and face in ("W", "E"):
        z_trans = z1 - arch_sag - 0.54
        box_loc(u0 + 0.02, u1 - 0.02, 0.02, 0.08, z_trans - 0.032, z_trans + 0.032, frame_mk)
        box_loc(u_center - 0.026, u_center + 0.026, 0.025, 0.08, z0 + 0.02, z1 - 0.03, frame_mk)
        for fq in (-0.25, 0.25):
            uf = u_center + fq * width
            box_loc(uf - 0.014, uf + 0.014, 0.03, 0.072, z_trans, z1 - 0.06, frame_mk)
        box_loc(u0 + 0.04, u1 - 0.04, 0.03, 0.072, z_trans + 0.26, z_trans + 0.285, frame_mk)
    else:
        if panes_z >= 2:
            for iz in range(1, panes_z):
                zm = z0 + (z_spr - z0) * (iz / panes_z)
                th = 0.044 if iz == panes_z // 2 else 0.018
                box_loc(u0 + 0.04, u1 - 0.04, 0.03, 0.074, zm - th * 0.5, zm + th * 0.5, frame_mk)
        if not is_door and width >= 0.72 and style in ("wing_2f", "arch_1f", "arch_1f_tall_ks", "plain_rear"):
            # Authentic Prairie/geometric border muntins (2 vertical side margin bars instead of thick central cross!)
            for mu in (u0 + 0.18, u1 - 0.18):
                box_loc(mu - 0.011, mu + 0.011, 0.03, 0.068, z0 + 0.04, z1 - 0.05, frame_mk)
        elif panes_x >= 2:
            for ix in range(1, panes_x):
                um = u0 + width * (ix / panes_x)
                th = 0.042 if (is_door and ix == 1) else 0.018
                box_loc(um - th * 0.5, um + th * 0.5, 0.03, 0.074, z0 + 0.04, z1 - 0.04, frame_mk)
        if arched and not is_door and width >= 0.70:
            z_fan = z_spr - 0.06
            box_loc(u0 + 0.04, u1 - 0.04, 0.03, 0.074, z_fan - 0.018, z_fan + 0.018, frame_mk)

    # Projecting dressed white granite window sill
    if not is_door and style != "minimal_nosill":
        sill_ext = 0.13 if style != "plain_rear" else 0.08
        box_loc(u0 - sill_ext, u1 + sill_ext, -0.02, 0.19 if style != "plain_rear" else 0.14, z0 - 0.15, z0 + 0.02, "granite", 1.8)

    # Surround Header by Authentic Architectural Type (verified from HS248 scan & A-011~A-014)
    if style == "arch_1f":
        # Curved segmental red-brick arch voussoir band + angled white granite springer skewbacks & trapezoidal keystone!
        n_sa = 10
        ab_in, ab_out = [], []
        for k in range(n_sa + 1):
            t = k / n_sa
            uu_i = (u0 - 0.03) + (width + 0.06) * t
            uu_o = (u0 - 0.14) + (width + 0.28) * t
            sn = math.sin(math.pi * t)
            ab_in.append((uu_i, z_spr + arch_sag * sn))
            ab_out.append((uu_o, z_spr + 0.20 + (arch_sag + 0.08) * sn))
        prism_loc(ab_out + list(reversed(ab_in)), -0.02, 0.125, "red_brick", 1.2)
        # Angled granite skewback/impost blocks at left & right arch springings (matches m_south_wing_win.png & zoom_2025_wing_1f2f.png!)
        imp_h = 0.25 if not is_door else 0.30
        imp_w = 0.19 if not is_door else 0.24
        prism_loc(
            [(u0 - 0.01, z_spr - 0.06), (u0 + 0.03, z_spr + 0.12), (u0 - imp_w, z_spr + imp_h), (u0 - imp_w, z_spr - 0.06)],
            -0.02, 0.155, "granite", 1.5,
        )
        prism_loc(
            [(u1 + 0.01, z_spr - 0.06), (u1 + imp_w, z_spr - 0.06), (u1 + imp_w, z_spr + imp_h), (u1 - 0.03, z_spr + 0.12)],
            -0.02, 0.155, "granite", 1.5,
        )
        if keystone:
            ks_bot_w = 0.085 if not is_door else 0.105
            ks_top_w = 0.135 if not is_door else 0.165
            ks_top_z = z1 + (0.37 if not is_door else 0.42)
            prism_loc(
                [
                    (u_center - ks_bot_w, z1 - 0.03),
                    (u_center + ks_bot_w, z1 - 0.03),
                    (u_center + ks_top_w, ks_top_z),
                    (u_center - ks_top_w, ks_top_z),
                ],
                -0.02, 0.185, "granite", 1.5,
            )
            # Top cap molding on keystone
            box_loc(u_center - ks_top_w - 0.02, u_center + ks_top_w + 0.02, -0.02, 0.205, ks_top_z, ks_top_z + 0.045, "granite", 1.5)
    elif style == "arch_1f_tall_ks":
        # Tall 1F windows (End Pavilion center pair & West South 2 bays): curved brick arch + angled granite imposts + tapered tall keystone meeting 2F belt!
        n_sa = 10
        ab_in, ab_out = [], []
        for k in range(n_sa + 1):
            t = k / n_sa
            uu_i = (u0 - 0.03) + (width + 0.06) * t
            uu_o = (u0 - 0.14) + (width + 0.28) * t
            sn = math.sin(math.pi * t)
            ab_in.append((uu_i, z_spr + arch_sag * sn))
            ab_out.append((uu_o, z_spr + 0.22 + (arch_sag + 0.08) * sn))
        prism_loc(ab_out + list(reversed(ab_in)), -0.02, 0.125, "red_brick", 1.2)
        prism_loc(
            [(u0 - 0.01, z_spr - 0.06), (u0 + 0.03, z_spr + 0.13), (u0 - 0.20, z_spr + 0.28), (u0 - 0.20, z_spr - 0.06)],
            -0.02, 0.16, "granite", 1.5,
        )
        prism_loc(
            [(u1 + 0.01, z_spr - 0.06), (u1 + 0.20, z_spr - 0.06), (u1 + 0.20, z_spr + 0.28), (u1 - 0.03, z_spr + 0.13)],
            -0.02, 0.16, "granite", 1.5,
        )
        prism_loc(
            [(u_center - 0.09, z1 - 0.03), (u_center + 0.09, z1 - 0.03), (u_center + 0.15, 5.65), (u_center - 0.15, 5.65)],
            -0.02, 0.195, "granite", 1.5,
        )
    elif style == "flat_lintel":
        # Clean flat horizontal rectangular white granite lintel bar (End Pavilion 1F outer/inner narrow windows!)
        box_loc(u0 - 0.15, u1 + 0.15, -0.02, 0.165, z1 - 0.01, z1 + 0.25, "granite", 1.8)
    elif style == "wing_2f":
        # 2F stepped projecting granite cornice hood + recessed upper brick relieving arch + sculpted 2-tier console brackets!
        # Subtle curved brick relieving arch band directly above stone hood (matches zoom_wing2f_scan.png & A-011!)
        n_ra = 8
        ra_in, ra_out = [], []
        for k in range(n_ra + 1):
            t = k / n_ra
            uu = (u0 - 0.20) + (width + 0.40) * t
            sn = math.sin(math.pi * t)
            ra_in.append((uu, z1 + 0.24 + 0.04 * sn))
            ra_out.append((uu, z1 + 0.36 + 0.11 * sn))
        prism_loc(ra_out + list(reversed(ra_in)), -0.01, 0.065, "red_brick", 1.1)
        # Recessed grey blind-box / top transom hood shadow band under stone soffit
        box_loc(u0 + 0.02, u1 - 0.02, 0.01, 0.095, z1 - 0.12, z1 + 0.01, "sash_white", 1.0)
        # 3-step molded granite cornice hood (Z = z1 .. z1 + 0.28m, total width ~1.46m!)
        box_loc(u0 - 0.15, u1 + 0.15, -0.02, 0.15, z1 - 0.01, z1 + 0.09, "granite", 1.8)
        box_loc(u0 - 0.21, u1 + 0.21, -0.02, 0.22, z1 + 0.09, z1 + 0.18, "granite", 1.8)
        box_loc(u0 - 0.27, u1 + 0.27, -0.02, 0.29, z1 + 0.18, z1 + 0.28, "granite", 1.8)
        # Sculpted 2-tier notched granite console brackets with lower pendant drop (Z = z1 - 0.44 .. z1, zoom_2025_wing2f.png!)
        for sgn_b, ub_in, ub_out in ((-1, u0 + 0.01, u0 - 0.17), (1, u1 - 0.01, u1 + 0.17)):
            xa, xb = sorted((ub_in, ub_out))
            # Upper capital block under cornice soffit
            box_loc(xa, xb, -0.01, 0.20, z1 - 0.14, z1 + 0.01, "granite", 1.4)
            # Horizontal waist notch groove
            box_loc(xa + 0.015, xb - 0.015, -0.01, 0.14, z1 - 0.19, z1 - 0.14, "granite", 1.4)
            # Lower curved/stepped scroll body + tapered bottom drop
            box_loc(xa, xb, -0.01, 0.18, z1 - 0.34, z1 - 0.19, "granite", 1.4)
            box_loc(xa + 0.02, xb - 0.02, -0.01, 0.13, z1 - 0.43, z1 - 0.34, "granite", 1.4)
    elif style == "plain_rear":
        # Clean curved segmental red-brick arch reveal (North rear has NO white granite lintels or keystones!)
        if arched:
            n_sa = 8
            ab_in, ab_out = [], []
            for k in range(n_sa + 1):
                t = k / n_sa
                uu = (u0 - 0.05) + (width + 0.10) * t
                sn = math.sin(math.pi * t)
                ab_in.append((uu, z_spr + arch_sag * sn))
                ab_out.append((uu, z_spr + 0.18 + (arch_sag + 0.05) * sn))
            prism_loc(ab_out + list(reversed(ab_in)), -0.02, 0.115, "red_brick", 1.2)
        else:
            box_loc(u0 - 0.08, u1 + 0.08, -0.02, 0.115, z1 - 0.02, z1 + 0.18, "red_brick", 1.2)
    elif style == "pediment":
        # Stair-bay mid-landing projecting granite architrave + crisp triangular granite pediment + sculpted sill apron (cad_a11_porte.png!)
        box_loc(u0 - 0.10, u1 + 0.10, -0.01, 0.14, z0 - 0.28, z0 - 0.14, "granite", 1.6)
        box_loc(u_center - 0.12, u_center + 0.12, -0.01, 0.15, z0 - 0.36, z0 - 0.26, "granite", 1.6)
        box_loc(u0 - 0.18, u1 + 0.18, -0.02, 0.18, z1 - 0.02, z1 + 0.12, "granite", 1.8)
        box_loc(u0 - 0.32, u1 + 0.32, -0.02, 0.26, z1 + 0.12, z1 + 0.24, "granite", 1.8)
        # Side console brackets under stair-landing pediment
        for xa, xb in ((u0 - 0.20, u0 - 0.02), (u1 + 0.02, u1 + 0.20)):
            box_loc(xa, xb, -0.01, 0.18, z1 - 0.26, z1 + 0.01, "granite", 1.4)
        if face == "S":
            pts = [
                (u0 - 0.36, z1 + 0.22),
                (u1 + 0.36, z1 + 0.22),
                (u_center, z1 + 0.72),
            ]
            b.add_prism_xz(pts, wall_coord - 0.28, wall_coord + 0.02, "granite", 1.8)
            pts_in = [
                (u0 - 0.16, z1 + 0.28),
                (u1 + 0.16, z1 + 0.28),
                (u_center, z1 + 0.56),
            ]
            b.add_prism_xz(pts_in, wall_coord - 0.30, wall_coord - 0.22, "granite", 1.5)
    # style in ("minimal", "minimal_nosill"): no extra header (custom stone surround built by caller)


# ---------------------------------------------------------------------------
# 5. Build Each Architectural Subsystem (report3.pdf A-007 ~ A-014)
# ---------------------------------------------------------------------------
def build_plinth_and_foundation(mats, col, root):
    b = ArchMeshBuilder("Daehan_01_Plinth_Foundation", mats)

    # Stepped footprint sections matched to HS248 3D scan & A-007:
    #   Outer X = ±22.90m (45.80m), North = +7.60m, End Pav South = -7.55m (depth 15.15m),
    #   Wings South = -5.73m, Stair bays South = -6.68m, Central pav / tower base South = -7.10m!
    sections = [
        (-22.90, -15.22, -7.55, 7.60),  # West end pavilion
        (-15.22, -6.00, -5.73, 7.60),   # West recessed wing
        (-6.00, -3.00, -6.68, 7.60),    # West stair bay
        (-3.00, 3.00, -7.10, 7.60),     # Central bay / clock tower base (scan-verified -7.10m!)
        (3.00, 6.00, -6.68, 7.60),      # East stair bay
        (6.00, 15.22, -5.73, 7.60),     # East recessed wing
        (15.22, 22.90, -7.55, 7.60),    # East end pavilion
    ]

    for (x0, x1, y0, y1) in sections:
        # Deep hillside slope-anchoring underground granite skirt (Z = -3.80 .. -0.02)
        b.add_box(x0 - 0.22, x1 + 0.22, y0 - 0.22, y1 + 0.22, -3.80, -0.02, "granite_dark", 2.2)
        # Exposed dark clinker-brick basement plinth (GL 0.00 .. +0.82m)
        b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, -0.04, 0.82, "plinth_brick", 1.25)
        # Continuous dressed white granite water-table molding (Z = +0.76 .. +0.98m; stops cleanly at side doorways Y=+1.39±0.94!)
        if abs(x0) > 22.0 or abs(x1) > 22.0:
            # Split along Y at side door opening (0.44..2.34) so water table never cuts across side double door!
            b.add_box(x0 - 0.18, x1 + 0.18, y0 - 0.18, 0.44, 0.76, 0.98, "granite", 1.8)
            b.add_box(x0 - 0.18, x1 + 0.18, 2.34, y1 + 0.18, 0.76, 0.98, "granite", 1.8)
            # Keep inner core continuous behind side door
            ix0 = x0 + 0.20 if x0 < -22.0 else x0 - 0.18
            ix1 = x1 - 0.20 if x1 > 22.0 else x1 + 0.18
            b.add_box(ix0, ix1, 0.44, 2.34, 0.76, 0.98, "granite", 1.8)
        else:
            b.add_box(x0 - 0.18, x1 + 0.18, y0 - 0.18, y1 + 0.18, 0.76, 0.98, "granite", 1.8)

    # Stepped granite corner quoin blocks at all 4 outer corners of basement plinth (verified in m_west_south_porte_side, m_west_door_north, A-011/012/013/014!)
    for sx_c in (-1, 1):
        for sy_c, y_c in ((-1, -7.55), (1, 7.60)):
            xc0, xc1 = sorted((sx_c * 22.42, sx_c * 23.06))
            yc0, yc1 = sorted((y_c - sy_c * 0.42, y_c + sy_c * 0.16))
            b.add_box(xc0, xc1, yc0, yc1, -0.02, 0.30, "granite", 1.4)
            xc2, xc3 = sorted((sx_c * 22.14, sx_c * 23.06))
            yc2, yc3 = sorted((y_c - sy_c * 0.68, y_c + sy_c * 0.16))
            b.add_box(xc2, xc3, yc2, yc3, 0.30, 0.54, "granite", 1.4)
            b.add_box(xc0, xc1, yc0, yc1, 0.54, 0.78, "granite", 1.4)
        # Inner south projection step corners of end pavilions (X = ±15.22, Y = -7.55)
        xi0, xi1 = sorted((sx_c * 15.10, sx_c * 15.65))
        b.add_box(xi0, xi1, -7.71, -7.15, -0.02, 0.78, "granite", 1.4)

    # Stepped/raised granite water-table ledge across End Pavilion 1F coupled center windows (m_south_end_pav.png & A-011 exact!)
    for sx_p in (-1, 1):
        cx_p = sx_p * 19.01
        b.add_box(cx_p - 3.30, cx_p + 3.30, -7.75, -7.50, 0.96, 1.30, "plinth_brick", 1.2)
        b.add_box(cx_p - 3.38, cx_p + 3.38, -7.80, -7.48, 1.24, 1.44, "granite", 1.8)
        for s_step in (-1, 1):
            ux = cx_p + s_step * 3.38
            b.add_box(ux - 0.12, ux + 0.12, -7.80, -7.48, 0.78, 1.44, "granite", 1.6)

    # Basement ventilation slit windows aligned beneath measured scan window bays
    for wx in (-19.01, -13.78, -11.78, -9.75, -7.74, 7.74, 9.75, 11.78, 13.78, 19.01):
        y_w = -7.67 if abs(wx) > 15.2 else -5.85
        b.add_box(wx - 0.38, wx + 0.38, y_w - 0.05, y_w + 0.04, 0.16, 0.54, "granite", 1.4)
        b.add_box(wx - 0.30, wx + 0.30, y_w - 0.06, y_w + 0.02, 0.16, 0.44, "shadow_void", 1.0)
    for sx, sgn in ((-23.02, -1), (23.02, 1)):
        for wy in (-6.00, -3.85, -1.70, 3.85, 6.00):
            xa, xb = sorted((sx, sx + sgn * 0.06))
            b.add_box(xa, xb, wy - 0.38, wy + 0.38, 0.16, 0.54, "granite", 1.4)
            b.add_box(xa - (0.02 if sgn < 0 else 0), xb + (0.02 if sgn > 0 else 0), wy - 0.30, wy + 0.30, 0.16, 0.44, "shadow_void", 1.0)
    # North rear basement ventilation lintel slits (cad_a14_rear.png!)
    for rx_v in (-21.14, -18.71, -16.28, -13.80, -10.78, -7.80, -5.32, 5.32, 7.80, 10.78, 13.80, 16.28, 18.71, 21.14):
        b.add_box(rx_v - 0.36, rx_v + 0.36, 7.66, 7.75, 0.16, 0.52, "granite", 1.4)
        b.add_box(rx_v - 0.28, rx_v + 0.28, 7.68, 7.77, 0.16, 0.42, "shadow_void", 1.0)

    return b.build_object(col, parent=root)


def build_main_walls_and_windows(mats, col, root):
    b = ArchMeshBuilder("Daehan_02_Main_Walls_Windows", mats)

    # 1. Core 2-story Red Brick Volumes (Z = +0.94 .. +10.67m, scan-verified coordinates!)
    b.add_box(-22.90, 22.90, -5.73, 7.60, 0.94, 10.67, "red_brick", 1.35)     # Main rear + wings
    b.add_box(-22.90, -15.22, -7.55, -5.68, 0.94, 10.67, "red_brick", 1.35)   # West end pavilion projection
    b.add_box(15.22, 22.90, -7.55, -5.68, 0.94, 10.67, "red_brick", 1.35)     # East end pavilion projection
    b.add_box(-6.00, -3.00, -6.68, -5.68, 0.94, 10.67, "red_brick", 1.35)     # West stair bay
    b.add_box(3.00, 6.00, -6.68, -5.68, 0.94, 10.67, "red_brick", 1.35)       # East stair bay
    b.add_box(-3.00, 3.00, -7.10, -5.68, 0.94, 10.67, "red_brick", 1.35)      # Central pavilion under clock tower (-7.10m!)

    # 2. Continuous Molded White Granite Belt Courses & Top Entablature Cornice
    #    Scan-verified: 2F granite stringcourse runs along South, West & East walls ONLY (NOT across North rear!)
    belt_sections = [
        (-22.90, -15.22, -7.55, 7.60),
        (-15.22, -6.00, -5.73, 7.60),
        (-6.00, -3.00, -6.68, 7.60),
        (-3.00, 3.00, -7.10, 7.60),
        (3.00, 6.00, -6.68, 7.60),
        (6.00, 15.22, -5.73, 7.60),
        (15.22, 22.90, -7.55, 7.60),
    ]
    for (x0, x1, y0, y1) in belt_sections:
        # 2F floor stringcourse (+5.64 .. +6.02m): runs flush to North corner on West/East (y1 - 0.01) so zero side gap,
        # stops cleanly BEFORE North face so North rear stays pure red brick, AND splits around stair-bay landing window (±4.46±0.50)!
        if abs(x0 + 6.00) < 0.05 and abs(x1 + 3.00) < 0.05:
            b.add_box(x0 - 0.14, -4.96, y0 - 0.14, y1 - 0.01, 5.64, 6.02, "granite", 2.0)
            b.add_box(-3.96, x1 + 0.14, y0 - 0.14, y1 - 0.01, 5.64, 6.02, "granite", 2.0)
        elif abs(x0 - 3.00) < 0.05 and abs(x1 - 6.00) < 0.05:
            b.add_box(x0 - 0.14, 3.96, y0 - 0.14, y1 - 0.01, 5.64, 6.02, "granite", 2.0)
            b.add_box(4.96, x1 + 0.14, y0 - 0.14, y1 - 0.01, 5.64, 6.02, "granite", 2.0)
        else:
            b.add_box(x0 - 0.14, x1 + 0.14, y0 - 0.14, y1 - 0.01, 5.64, 6.02, "granite", 2.0)
        # Continuous molded 1F granite plinth-top / sill ledge on South/West/East only (Z=1.12..1.34m matching m_south_wing_win.png!)
        if abs(x0) > 22.0 or abs(x1) > 22.0:
            b.add_box(x0 - 0.10, x1 + 0.10, y0 - 0.10, 0.44, 1.12, 1.32, "granite", 2.0)
            b.add_box(x0 - 0.10, x1 + 0.10, 2.34, y1 - 0.02, 1.12, 1.32, "granite", 2.0)
        else:
            b.add_box(x0 - 0.10, x1 + 0.10, y0 - 0.10, y1 - 0.02, 1.12, 1.32, "granite", 2.0)
        # Upper architrave, brick frieze & projecting cornice (+10.18..10.66m cornice on S/W/E; NO continuous 9.8m band!)
        b.add_box(x0 - 0.14, x1 + 0.14, y0 - 0.14, y1 - 0.01, 10.18, 10.40, "granite", 2.0)
        b.add_box(x0 - 0.25, x1 + 0.25, y0 - 0.25, y1 - 0.01, 10.40, 10.66, "granite", 2.0)
    # Dark weathered copper eave gutter molding across North rear wall top + 2 short corner granite belt returns (cad_a14_rear.png!)
    b.add_box(-23.02, 23.02, 7.56, 7.82, 10.42, 10.66, "copper_trim", 1.8)
    for sx_n in (-1, 1):
        xn0, xn1 = sorted((sx_n * 22.15, sx_n * 23.04))
        b.add_box(xn0, xn1, 7.54, 7.72, 5.64, 6.02, "granite", 1.8)

    # 3. End Pavilion & Side Corner Solid Red-Brick Pilasters + Tall 3-Step Granite Capitals under 2F Belt (m_south_end_pav.png exact: Z=4.52..5.66m!)
    for px in (-22.58, -15.48, 15.48, 22.58):
        b.add_box(px - 0.42, px + 0.42, -7.69, -7.50, 0.94, 10.67, "red_brick", 1.3)
        b.add_box(px - 0.44, px + 0.44, -7.75, -7.50, 4.54, 5.05, "granite", 1.6)
        b.add_box(px - 0.47, px + 0.47, -7.79, -7.50, 5.05, 5.38, "granite", 1.6)
        b.add_box(px - 0.50, px + 0.50, -7.83, -7.50, 5.38, 5.66, "granite", 1.6)
        b.add_box(px - 0.46, px + 0.46, -7.78, -7.50, 9.72, 10.18, "granite", 1.6)
    for ex, sign in ((-22.90, -1), (22.90, 1)):
        for py in (-7.25, 7.30):
            b.add_box(ex + min(0, sign * 0.14), ex + max(0, sign * 0.14), py - 0.38, py + 0.38, 0.94, 10.67, "red_brick", 1.3)
            if py < 0:
                b.add_box(ex + min(0, sign * 0.18), ex + max(0, sign * 0.18), py - 0.42, py + 0.42, 4.54, 5.66, "granite", 1.6)
                b.add_box(ex + min(0, sign * 0.16), ex + max(0, sign * 0.16), py - 0.40, py + 0.40, 9.72, 10.18, "granite", 1.6)

    # 4. SOUTH FRONT FACADE WINDOWS (Exact HS248 scan measurements & A-011!)
    # 4a. Recessed Main Wings (4 bays West + 4 bays East, Y = -5.73; scan-verified Z = 1.32..3.94m 1F & 6.58..9.12m 2F!)
    wing_xs = [-13.78, -11.78, -9.75, -7.74, 7.74, 9.75, 11.78, 13.78]
    for wx in wing_xs:
        add_window(b, "S", -5.73, wx, 1.32, 3.94, 0.92, arched=True, keystone=True, panes_x=2, panes_z=4, style="arch_1f")
        add_window(b, "S", -5.73, wx, 6.58, 9.12, 0.92, arched=False, keystone=False, panes_x=2, panes_z=4, style="wing_2f")

    # 4b. Left & Right Projecting End Pavilions (X = ±19.01, Y = -7.55, exact HS248 scan measurements!)
    for sign in (-1, 1):
        cx = sign * 19.01
        # 1F: Outer & inner narrow windows (Z=1.42..3.42m, flat lintel top 3.67m);
        #     Center coupled tall pair (Z=1.42..4.52m) with segmental brick arches + shared center granite skewback + horizontal mid-jamb ties + tall keystones!
        add_window(b, "S", -7.55, sign * 21.47, 1.42, 3.42, 0.58, arched=False, keystone=False, panes_x=1, panes_z=3, style="flat_lintel")
        add_window(b, "S", -7.55, sign * 19.65, 1.42, 4.52, 0.90, arched=True, keystone=True, panes_x=2, panes_z=4, style="arch_1f_tall_ks")
        add_window(b, "S", -7.55, sign * 18.37, 1.42, 4.52, 0.90, arched=True, keystone=True, panes_x=2, panes_z=4, style="arch_1f_tall_ks")
        add_window(b, "S", -7.55, sign * 16.55, 1.42, 3.42, 0.58, arched=False, keystone=False, panes_x=1, panes_z=3, style="flat_lintel")
        # Shared diamond/pentagonal granite springer stone between coupled 1F windows + horizontal granite tie blocks at Z=3.80..3.96m (m_south_end_pav.png!)
        b.add_prism_xz(
            [(cx - 0.19, 4.34), (cx + 0.19, 4.34), (cx + 0.22, 4.58), (cx, 4.86), (cx - 0.22, 4.58)],
            -7.72, -7.52, "granite", 1.4,
        )
        for u_tie in (cx - 1.18, cx, cx + 1.18):
            hw_t = 0.20 if abs(u_tie - cx) < 0.05 else 0.14
            b.add_box(u_tie - hw_t, u_tie + hw_t, -7.69, -7.52, 3.80, 3.96, "granite", 1.5)

        # 2F: Coupled double window (±19.65, ±18.37, w=0.90m, Z=6.58..9.12m) — exact match to zoom_2025_endpav2f.png & m_south_end_pav.png!
        #     Features: stone sill, red-brick central pier w/ 2-tier granite capital, 2 outer 2-tier granite console brackets,
        #     3-step cornice hood, and hollow semicircular arch crest topped by a granite keystone meeting the twin attic window sill!
        add_window(b, "S", -7.55, sign * 19.65, 6.58, 9.12, 0.90, arched=False, keystone=False, panes_x=2, panes_z=4, style="minimal_nosill")
        add_window(b, "S", -7.55, sign * 18.37, 6.58, 9.12, 0.90, arched=False, keystone=False, panes_x=2, panes_z=4, style="minimal_nosill")
        for u_ep in (sign * 19.65, sign * 18.37):
            for mu in (u_ep - 0.27, u_ep + 0.27):
                b.add_box(mu - 0.011, mu + 0.011, -7.62, -7.58, 6.62, 9.08, "sash_white", 1.0)
        b.add_box(cx - 1.24, cx + 1.24, -7.76, -7.52, 6.42, 6.60, "granite", 1.8)
        # Central red-brick pier (cx±0.19) with 2-tier molded white granite capital (Z=8.70..9.12m!)
        b.add_box(cx - 0.19, cx + 0.19, -7.69, -7.52, 6.60, 8.70, "red_brick", 1.3)
        b.add_box(cx - 0.21, cx + 0.21, -7.74, -7.52, 8.70, 8.88, "granite", 1.4)
        b.add_box(cx - 0.23, cx + 0.23, -7.77, -7.52, 8.91, 9.12, "granite", 1.4)
        # Outer 2-tier notched granite console brackets beneath cornice hood ends (zoom_2025_endpav2f.png!)
        for s_br in (-1, 1):
            xb0, xb1 = sorted((cx + s_br * 1.10, cx + s_br * 1.28))
            b.add_box(xb0, xb1, -7.75, -7.52, 8.96, 9.12, "granite", 1.4)
            b.add_box(xb0 + 0.015, xb1 - 0.015, -7.70, -7.52, 8.91, 8.96, "granite", 1.4)
            b.add_box(xb0, xb1, -7.73, -7.52, 8.70, 8.91, "granite", 1.4)
        # 3-step molded granite cornice hood (Z=9.12..9.40m)
        b.add_box(cx - 1.32, cx + 1.32, -7.74, -7.52, 9.12, 9.21, "granite", 1.8)
        b.add_box(cx - 1.40, cx + 1.40, -7.80, -7.52, 9.21, 9.30, "granite", 1.8)
        b.add_box(cx - 1.48, cx + 1.48, -7.86, -7.52, 9.30, 9.40, "granite", 1.8)
        # Molded semicircular granite eyebrow arch (Z=9.38..9.96m) + central trapezoidal keystone rising to Z=10.16m!
        b.add_arch_frame(cx, -7.68, 9.38, 0.36, 0.56, 0.30, axis="Y", mat_key="granite", segs=14)
        b.add_arch_frame(cx, -7.72, 9.38, 0.48, 0.59, 0.24, axis="Y", mat_key="granite", segs=14)
        b.add_prism_xz(
            [(cx - 0.10, 9.80), (cx + 0.10, 9.80), (cx + 0.16, 10.16), (cx - 0.16, 10.16)],
            -7.82, -7.52, "granite", 1.4,
        )

    # 4c. Left & Right Stair Bays flanking Clock Tower (X = ±4.46, Y = -6.68, cad_a11_porte.png & grid_scan_porte.png exact!)
    for sign in (-1, 1):
        sx = sign * 4.46
        # 1F twin small windows: cad_a11_porte.png shows FLAT HORIZONTAL WHITE GRANITE LINTELS (NOT brick arches!)
        add_window(b, "S", -6.68, sx - 0.44, 1.42, 2.86, 0.50, arched=False, keystone=False, panes_x=1, panes_z=3, style="flat_lintel")
        add_window(b, "S", -6.68, sx + 0.44, 1.42, 2.86, 0.50, arched=False, keystone=False, panes_x=1, panes_z=3, style="flat_lintel")
        # Mid-height grand staircase landing window with triangular granite pediment + white upper transom panel (Z=4.18..7.22m, w=0.94m!)
        add_window(b, "S", -6.68, sx, 4.18, 7.22, 0.94, arched=False, keystone=False, pediment=True, panes_x=2, panes_z=4, style="pediment")
        b.add_box(sx - 0.41, sx + 0.41, -6.75, -6.69, 6.68, 7.16, "sash_white", 1.0)
        # Upper 2F small twin attic-stair windows (X = ±4.74, ±4.20, w=0.34m, Z=8.92..9.66m, continuous sill!)
        add_window(b, "S", -6.68, sx - 0.27, 8.92, 9.66, 0.34, arched=False, keystone=False, panes_x=1, panes_z=2, style="minimal_nosill")
        add_window(b, "S", -6.68, sx + 0.27, 8.92, 9.66, 0.34, arched=False, keystone=False, panes_x=1, panes_z=2, style="minimal_nosill")
        b.add_box(sx - 0.56, sx + 0.56, -6.86, -6.65, 8.75, 8.92, "granite", 1.6)

    # 4d. Central Pavilion 2F Tripartite Window + 4 Brick Piers w/ Granite Capitals & Upper Transom Panels (m_south_porte.png & zoom_2025_center_stair.png exact!)
    add_window(b, "S", -7.10, -1.28, 6.65, 9.52, 0.62, arched=False, keystone=False, panes_x=1, panes_z=3, style="minimal_nosill")
    add_window(b, "S", -7.10, 0.0, 6.65, 9.52, 0.92, arched=False, keystone=False, panes_x=2, panes_z=3, style="minimal_nosill")
    add_window(b, "S", -7.10, 1.28, 6.65, 9.52, 0.62, arched=False, keystone=False, panes_x=1, panes_z=3, style="minimal_nosill")
    # Light cool-grey solid molded wooden transom panels at top of all 3 windows (Z=8.92..9.48m, m_south_porte.png & zoom_2025_center_stair.png!)
    for u_tp, hw_tp in ((-1.28, 0.27), (0.0, 0.42), (1.28, 0.27)):
        b.add_box(u_tp - hw_tp, u_tp + hw_tp, -7.18, -7.11, 8.92, 9.48, "tower_white", 1.0)
        b.add_box(u_tp - hw_tp + 0.05, u_tp + hw_tp - 0.05, -7.20, -7.12, 8.98, 9.40, "sash_white", 1.0)
    # Continuous granite sill + 4 RED-BRICK pilasters (outer ±1.84m, inner ±0.72m) each topped by stepped white granite capitals (Z=9.24..9.66m!)
    b.add_box(-2.14, 2.14, -7.30, -7.08, 6.46, 6.65, "granite", 1.8)
    for px, hw_p in ((-1.84, 0.22), (-0.72, 0.20), (0.72, 0.20), (1.84, 0.22)):
        b.add_box(px - hw_p, px + hw_p, -7.24, -7.08, 6.65, 9.24, "red_brick", 1.3)
        b.add_box(px - hw_p - 0.03, px + hw_p + 0.03, -7.30, -7.08, 9.24, 9.46, "granite", 1.5)
        b.add_box(px - hw_p - 0.06, px + hw_p + 0.06, -7.35, -7.08, 9.46, 9.66, "granite", 1.5)
    # Outer granite frieze blocks & flanking square granite acroteria pedestals atop outer pilasters (Z=9.96..11.08m, zoom_2025_center_stair.png!)
    for px in (-1.84, 1.84):
        b.add_box(px - 0.24, px + 0.24, -7.32, -7.08, 9.96, 10.32, "granite", 1.5)
        b.add_box(px - 0.25, px + 0.25, -7.38, -7.06, 10.56, 11.10, "granite", 1.5)
    # Horizontal granite architrave (Z=9.66..9.96m), red-brick central frieze (Z=9.96..10.32m), projecting cornice (Z=10.32..10.56m)
    b.add_box(-2.18, 2.18, -7.36, -7.08, 9.66, 9.96, "granite", 1.8)
    b.add_box(-2.36, 2.36, -7.46, -7.06, 10.32, 10.56, "granite", 1.8)
    # Low classical triangular granite pediment (base Z=10.54, peak Z=11.24m matching m_south_porte.png!)
    b.add_prism_xz([(-2.08, 10.54), (2.08, 10.54), (0.0, 11.24)], -7.46, -7.06, "granite", 1.8)
    b.add_prism_xz([(-1.54, 10.64), (1.54, 10.64), (0.0, 11.04)], -7.49, -7.38, "red_brick", 1.3)

    # 5. WEST & EAST SIDE FACADES (X = ±22.90, exact HS248 scan measurements & A-012/A-013!)
    #    6 bays at Y = -6.00, -3.85, -1.70, +1.39, +3.85, +6.00; window width = 0.91m!
    #    West 1F South bays (-6.00, -3.85) are TALLER (Z=1.32..4.70m) per A-012 & m_west_south_porte_side.png!
    #    East 1F South bays are normal height (Z=1.32..4.02m) per A-013 & scan_body_east.png!
    #    Modern rainwater downspouts OMITTED ("만들지 않음" per Task D rule for non-original pipes/lights/corridor scars).
    side_ys = [-6.00, -3.85, -1.70, 1.39, 3.85, 6.00]
    for face, wx in (("W", -22.90), ("E", 22.90)):
        for idx, wy in enumerate(side_ys):
            if idx == 3:
                # 1F Side Double Door (Y = +1.39, w=1.86m, Z=0.42..3.76m, light grey double door + curved segmental fanlight!)
                add_window(b, face, wx, wy, 0.42, 3.76, 1.86, arched=True, keystone=True, panes_x=2, panes_z=4, is_door=True, style="arch_1f")
                # Low granite side threshold steps
                sgn_s = -1 if face == "W" else 1
                xa, xb = sorted((wx, wx + sgn_s * 0.55))
                b.add_box(xa, xb, wy - 1.12, wy + 1.12, -0.05, 0.42, "granite", 1.6)
            elif face == "W" and idx in (0, 1):
                # Taller South-West end-pavilion 1F windows with tall keystone meeting 2F belt (m_west_south_porte_side.png exact Z=1.32..4.66m!)
                add_window(b, face, wx, wy, 1.32, 4.66, 0.91, arched=True, keystone=True, panes_x=2, panes_z=5, style="arch_1f_tall_ks")
            else:
                add_window(b, face, wx, wy, 1.32, 3.94, 0.91, arched=True, keystone=True, panes_x=2, panes_z=4, style="arch_1f")
            # 2F: 6 identical narrow windows with stepped granite cornice hoods + 2-tier side brackets + upper brick relieving arch!
            add_window(b, face, wx, wy, 6.56, 9.12, 0.91, arched=False, keystone=False, panes_x=2, panes_z=4, style="wing_2f")

    # 6. NORTH REAR FACADE (Y = +7.60, exact HS248 scan measurements & A-014!)
    #    14 main bays (exact non-uniform spacing ±21.14, ±18.71, ±16.28, ±13.80, ±10.78, ±7.80, ±5.32m) + 2 center 2F (±1.87m)
    #    All narrow (w=0.91m), plain curved red-brick arch reveals with granite sills ONLY (no white lintels/keystones)!
    rear_left = [-21.14, -18.71, -16.28, -13.80, -10.78, -7.80, -5.32]
    rear_right = [5.32, 7.80, 10.78, 13.80, 16.28, 18.71, 21.14]
    for rx in rear_left + rear_right:
        add_window(b, "N", 7.60, rx, 1.34, 3.96, 0.91, arched=True, keystone=False, panes_x=2, panes_z=4, style="plain_rear")
        add_window(b, "N", 7.60, rx, 6.54, 8.86, 0.91, arched=False, keystone=False, panes_x=2, panes_z=4, style="plain_rear")
    # Center rear 2F twin windows (X = ±1.87m, exact scan!)
    for rx in (-1.87, 1.87):
        add_window(b, "N", 7.60, rx, 6.54, 8.86, 0.91, arched=False, keystone=False, panes_x=2, panes_z=4, style="plain_rear")
    # Center rear 1F 4-panel entrance portal + steps + flat brick soldier-arch lintel (m_north_door_and_win.png & cad_a14_rear.png!)
    b.add_box(-2.12, 2.12, 7.56, 7.70, 0.68, 3.42, "wood_door", 1.2)
    b.add_box(-1.98, 1.98, 7.60, 7.72, 0.76, 3.32, "glass", 1.0)
    # Lower door kick panels on center double leaves
    b.add_box(-0.98, 0.98, 7.62, 7.73, 0.72, 1.48, "wood_door", 1.0)
    for mx in (-1.04, 0.0, 1.04):
        hw_m = 0.065 if abs(mx) > 0.5 else 0.045
        b.add_box(mx - hw_m, mx + hw_m, 7.64, 7.76, 0.70, 3.38, "wood_door", 1.0)
    b.add_box(-2.06, 2.06, 7.64, 7.76, 2.74, 2.86, "wood_door", 1.0)
    b.add_box(-2.16, 2.16, 7.58, 7.71, 3.42, 3.74, "red_brick", 1.1)
    b.add_box(-2.35, 2.35, 7.60, 8.55, -0.05, 0.68, "granite", 1.8)
    b.add_box(-2.65, 2.65, 8.55, 9.20, -0.05, 0.36, "granite", 1.8)

    return b.build_object(col, parent=root)


def build_porte_cochere(mats, col, root):
    """Grand South Entrance Porte-Cochere (현관), Red-Brick Spandrel Arch, 2F Balustrade & '院 醫 韓 大' Plaque (m_south_porte.png & scan_verts exact!)."""
    b = ArchMeshBuilder("Daehan_03_Porte_Cochere", mats)

    y_wall = -7.10    # Flush with scan-verified central pavilion wall (-7.10m!)
    y_front = -11.68  # Scan-verified front pier & arch wall face (-11.66..-11.69m; cornice projects to -12.06m!)
    hw = 2.94         # Scan-verified pier outer half-width ±2.94m (total pier span 5.88m; cornice ±3.46m!)

    # 1. Ground platform, deep foundation skirt & 6 wide front granite stairs
    b.add_box(-hw - 0.30, hw + 0.30, y_front - 0.45, y_wall + 0.20, -3.80, 0.64, "granite_dark", 2.0)
    b.add_box(-hw - 0.18, hw + 0.18, y_front - 0.32, y_wall + 0.10, 0.0, 0.66, "granite", 1.8)
    for s in range(6):
        z_top = 0.66 - s * 0.115
        y_step = y_front - 0.32 - s * 0.28
        b.add_box(-1.82 - s * 0.05, 1.82 + s * 0.05, y_step - 0.28, y_step, -0.20, z_top, "granite", 1.8)

    # Curved splaying granite wing parapet walls flanking front steps (A-007 & daehan_2025.jpg)
    for sign in (-1, 1):
        for seg in range(5):
            t = seg / 4.0
            wx = sign * (2.98 + t * 2.10)
            wy = y_front - 0.16 - t * 1.05
            hz = 1.12 - t * 0.60
            b.add_box(wx - 0.28, wx + 0.28, wy - 0.28, wy + 0.28, -0.25, hz, "granite", 1.6)
        b.add_cylinder(sign * 5.22, y_front - 1.25, -0.20, 0.70, 0.25, 0.21, 10, "granite")

    # 2. Outer Granite Corner Pilasters (X = ±2.66m, width 0.54m: |X|=2.39..2.93m, Z = 0.66 .. 5.20m; m_south_porte.png exact!)
    for sx in (-2.66, 2.66):
        for sy in (y_front + 0.44, y_wall - 0.44):
            # Stepped plinth base (Z=0.55..1.44m)
            b.add_box(sx - 0.33, sx + 0.33, sy - 0.46, sy + 0.46, 0.55, 1.24, "granite", 1.6)
            b.add_box(sx - 0.36, sx + 0.36, sy - 0.49, sy + 0.49, 1.24, 1.44, "granite", 1.6)
            # Clean slender rectangular pilaster shaft (Z=1.44..4.52m, narrow 54cm width leaving wide brick spandrels!)
            b.add_box(sx - 0.27, sx + 0.27, sy - 0.40, sy + 0.40, 1.44, 4.52, "granite", 1.6)
            # Molded neck band (Z=4.44..4.58m) + triglyph-fluted capital block (Z=4.58..5.18m, cad_a11_porte.png!)
            b.add_box(sx - 0.31, sx + 0.31, sy - 0.44, sy + 0.44, 4.44, 4.58, "granite", 1.5)
            b.add_box(sx - 0.29, sx + 0.29, sy - 0.42, sy + 0.42, 4.58, 5.10, "granite", 1.5)
            for gf in (-0.12, 0.0, 0.12):
                b.add_box(sx + gf - 0.022, sx + gf + 0.022, sy - 0.445, sy + 0.445, 4.64, 5.02, "granite_dark", 1.0)
            b.add_box(sx - 0.33, sx + 0.33, sy - 0.46, sy + 0.46, 5.10, 5.22, "granite", 1.5)

    # 2b. Inner Engaged Round Granite Arch Jamb Columns flanking Front Arch Opening (X = ±2.05m, Z = 0.66 .. 2.38m; zoom_2025_porte.png exact!)
    for sign_j in (-1, 1):
        jx = sign_j * 2.05
        jy = y_front + 0.42
        # Backing granite jamb block abutting outer pier (|X|=1.82..2.40m)
        xa_j, xb_j = sorted((sign_j * 1.84, sign_j * 2.40))
        b.add_box(xa_j, xb_j, y_front + 0.10, y_front + 0.80, 0.66, 2.24, "granite", 1.5)
        # Sculpted round half-column shaft bulging smoothly on inner opening side (Z=0.88..2.18m)
        b.add_cylinder(jx, y_front + 0.26, 0.66, 0.88, 0.25, 0.23, 14, "granite", smooth=True)
        b.add_cylinder(jx, y_front + 0.26, 0.88, 2.18, 0.22, 0.20, 16, "granite", smooth=True)
        # Molded impost capital block at Z=2.18..2.40m projecting slightly inward (to |X|=1.72m as measured in scan!)
        xc_0, xc_1 = sorted((sign_j * 1.73, sign_j * 2.40))
        b.add_box(xc_0, xc_1, y_front + 0.03, y_front + 0.84, 2.18, 2.28, "granite", 1.5)
        b.add_box(xc_0 - (0.03 if sign_j > 0 else 0.0), xc_1 + (0.03 if sign_j < 0 else 0.0), y_front + 0.0, y_front + 0.86, 2.28, 2.40, "granite", 1.5)

    # 3. Authentic Stepped Extrados Granite Voussoir Arch + WIDE RED-BRICK SPANDRELS (z_spring=2.40m, r_in=1.83m -> crown Z=4.23m!)
    #    Measured directly in m_south_porte.png & zoom_2025_porte.png:
    #    - Intrados radius r_in = 1.83m (opening width 3.66m, crown Z = 4.23m)
    #    - 11 radial granite voussoirs with stepped extrados radii + tall triple-stepped central keystone group rising to Z=5.18m!
    z_spr_p = 2.40
    r_in_p = 1.83
    # Base smooth inner arch soffit ring (r=1.83..2.26m)
    b.add_arch_frame(0.0, y_front + 0.44, z_spr_p, r_in_p, 2.26, 0.80, axis="Y", mat_key="granite", segs=22)
    # Red-brick spandrel wall filling wide space between granite arch extrados & outer pilasters/frieze (|X| up to 2.40m, Z=2.36..5.18m!)
    for sgn_sp in (-1, 1):
        sp_pts = [(sgn_sp * 2.41, 2.36), (sgn_sp * 2.41, 5.18), (sgn_sp * 0.36, 5.18)]
        for ka in range(11):
            ang = math.radians(82.0 - ka * 8.2)
            sp_pts.append((sgn_sp * math.cos(ang) * 2.24, z_spr_p + math.sin(ang) * 2.24))
        if sgn_sp < 0:
            sp_pts = list(reversed(sp_pts))
        b.add_prism_xz(sp_pts, y_front + 0.10, y_front + 0.78, "red_brick", 1.25)

    # Individual stepped-extrados granite voussoirs (4 blocks per side + 3-part tall central keystone!)
    voussoir_specs = [
        (0.0, 17.0, 2.34),
        (17.5, 35.0, 2.38),
        (35.5, 53.0, 2.35),
        (53.5, 70.5, 2.40),
    ]
    for sgn_v in (-1, 1):
        for deg0, deg1, r_ext in voussoir_specs:
            a0, a1 = math.radians(deg0), math.radians(deg1)
            am = 0.5 * (a0 + a1)
            pts_v = [
                (sgn_v * math.cos(a0) * (r_in_p + 0.01), z_spr_p + math.sin(a0) * (r_in_p + 0.01)),
                (sgn_v * math.cos(a0) * r_ext, z_spr_p + math.sin(a0) * r_ext),
                (sgn_v * math.cos(am) * (r_ext + 0.02), z_spr_p + math.sin(am) * (r_ext + 0.02)),
                (sgn_v * math.cos(a1) * r_ext, z_spr_p + math.sin(a1) * r_ext),
                (sgn_v * math.cos(a1) * (r_in_p + 0.01), z_spr_p + math.sin(a1) * (r_in_p + 0.01)),
            ]
            if sgn_v < 0:
                pts_v = list(reversed(pts_v))
            b.add_prism_xz(pts_v, y_front + 0.03, y_front + 0.83, "granite", 1.5)

    # Triple-stepped central keystone assembly (flanking shoulder blocks to Z=4.84m + center tapered keystone to Z=4.98m, m_south_porte.png!)
    b.add_prism_xz(
        [(-0.56, 4.14), (0.56, 4.14), (0.68, 4.84), (-0.68, 4.84)],
        y_front + 0.04, y_front + 0.84, "granite", 1.5,
    )
    b.add_prism_xz(
        [(-0.22, 4.18), (0.22, 4.18), (0.34, 4.98), (-0.34, 4.98)],
        y_front - 0.01, y_front + 0.87, "granite", 1.5,
    )
    # Horizontal granite frieze band directly beneath cornice (Z=4.96..5.20m across |X|<=2.42m, m_south_porte.png!)
    b.add_box(-2.42, 2.42, y_front + 0.06, y_front + 0.80, 4.96, 5.20, "granite", 1.7)

    # East & West Side Drive-Through Arches (scan-verified opening span 3.25m -> r_in=1.62m, crown Z=4.02m, brick spandrels!)
    y_side_mid = (y_front + y_wall) * 0.5  # -9.39m
    for sx in (-2.66, 2.66):
        b.add_arch_frame(sx, y_side_mid, 2.40, 1.62, 2.06, 0.56, axis="X", mat_key="granite", segs=18)
        for sgn_sy in (-1, 1):
            sp_yz = [(y_side_mid + sgn_sy * 2.12, 2.38), (y_side_mid + sgn_sy * 2.12, 5.18), (y_side_mid + sgn_sy * 0.26, 5.18)]
            for ka in range(9):
                ang = math.radians(82.0 - ka * 10.2)
                sp_yz.append((y_side_mid + sgn_sy * math.cos(ang) * 2.02, 2.40 + math.sin(ang) * 2.02))
            if sgn_sy < 0:
                sp_yz = list(reversed(sp_yz))
            b.add_prism_yz(sp_yz, sx - 0.25, sx + 0.25, "red_brick", 1.25)
        b.add_box(sx - 0.32, sx + 0.32, y_side_mid - 0.44, y_side_mid + 0.44, 3.98, 4.94, "granite", 1.5)
        b.add_box(sx - 0.35, sx + 0.35, y_side_mid - 0.22, y_side_mid + 0.22, 3.96, 5.18, "granite", 1.5)
        b.add_box(sx - 0.28, sx + 0.28, y_front + 0.82, y_wall - 0.82, 4.94, 5.20, "granite", 1.7)

    # Vaulted white-plaster porte-cochere interior ceiling & plastered inner side vestibule walls visible through arch (m_south_porte.png!)
    b.add_box(-2.38, 2.38, y_front + 0.75, y_wall + 0.02, 4.32, 5.06, "white_plaster", 2.0)
    for sx_in in (-1.78, 1.78):
        xa_w, xb_w = sorted((sx_in, sx_in + (0.28 if sx_in > 0 else -0.28)))
        b.add_box(xa_w, xb_w, y_wall - 0.55, y_wall + 0.04, 0.66, 4.35, "white_plaster", 1.6)
    b.add_box(-1.82, 1.82, y_wall - 0.06, y_wall + 0.05, 0.66, 4.38, "white_plaster", 1.6)

    # 4. Sleek Portico Granite Architrave & Projecting Cornice (Z = 5.18 .. 5.76m; scan front projection -12.06m, width ±3.46m!)
    b.add_box(-3.06, 3.06, y_front - 0.12, y_wall + 0.10, 5.18, 5.42, "granite", 1.8)
    b.add_box(-3.28, 3.28, y_front - 0.24, y_wall + 0.10, 5.42, 5.56, "granite", 1.8)
    b.add_box(-3.46, 3.46, y_front - 0.38, y_wall + 0.10, 5.56, 5.74, "granite", 1.8)
    b.add_box(-3.36, 3.36, y_front - 0.26, y_wall + 0.10, 5.74, 5.80, "copper_deck_black", 1.6)

    # 5. Authentic Carved Dark-Timber 4-Panel Vestibule Entrance + Warm Glazed Transom & Semicircular Tympanum (m_south_porte.png exact!)
    #    Outer carved dark wood surround: X in [-1.52, +1.52], Z = 0.66 .. 3.42m + semicircular carved arch tympanum to Z = 4.24m!
    yv = y_wall - 0.06
    b.add_box(-1.52, -1.32, yv - 0.12, yv + 0.06, 0.66, 3.44, "wood_door", 1.0)
    b.add_box(1.32, 1.52, yv - 0.12, yv + 0.06, 0.66, 3.44, "wood_door", 1.0)
    b.add_box(-1.56, 1.56, yv - 0.15, yv + 0.06, 3.30, 3.48, "wood_door", 1.0)
    # Semicircular dark carved timber tympanum above transom (Z=3.46..4.26m) with central circular medallion relief
    tymp_door = []
    for kd in range(15):
        ang_d = math.pi * (kd / 14.0)
        tymp_door.append((math.cos(ang_d) * 1.48, 3.46 + math.sin(ang_d) * 0.78))
    b.add_prism_xz(tymp_door, yv - 0.11, yv + 0.04, "wood_door", 1.0)
    b.add_arch_frame(0.0, yv - 0.06, 3.46, 1.34, 1.50, 0.14, axis="Y", mat_key="wood_door", segs=16)
    b.add_oriented_disc_uv((0.0, yv - 0.12, 3.76), (1, 0, 0), (0, 0, 1), 0.21, 16, "copper_trim")
    # Warm amber-lit 5-pane rectangular transom window (Z=2.66..3.30m, X=-1.32..+1.32m, m_south_porte.png!)
    b.add_box(-1.32, 1.32, yv - 0.04, yv + 0.02, 2.66, 3.30, "warm_glass", 1.0)
    b.add_box(-1.36, 1.36, yv - 0.12, yv + 0.05, 2.54, 2.68, "wood_door", 1.0)
    for tx in (-0.80, -0.27, 0.27, 0.80):
        b.add_box(tx - 0.024, tx + 0.024, yv - 0.08, yv + 0.03, 2.66, 3.30, "wood_door", 1.0)
    # 4-division lower vestibule door leaves (2 side lights + 2 central double doors, Z=0.66..2.54m)
    b.add_box(-1.32, 1.32, yv - 0.05, yv + 0.02, 0.66, 1.36, "wood_door", 1.0)
    b.add_box(-1.30, 1.30, yv - 0.03, yv + 0.02, 1.36, 2.54, "warm_glass", 1.0)
    for mx_d, hw_d in ((-0.72, 0.055), (0.0, 0.065), (0.72, 0.055)):
        b.add_box(mx_d - hw_d, mx_d + hw_d, yv - 0.10, yv + 0.04, 0.66, 2.56, "wood_door", 1.0)
    # Molded lower wood panels + vertical mullion bars inside glass lights
    for lx_c, lw_c in ((-1.02, 0.20), (-0.36, 0.24), (0.36, 0.24), (1.02, 0.20)):
        b.add_box(lx_c - lw_c, lx_c + lw_c, yv - 0.08, yv - 0.04, 0.78, 1.24, "copper_trim", 0.8)
        b.add_box(lx_c - 0.012, lx_c + 0.012, yv - 0.06, yv - 0.02, 1.36, 2.52, "wood_door", 0.8)

    # 6. Portico 2F Terrace Open Balustrade (Z = 5.78 .. 6.72m — dark bronze frame + 4 WHITE turned balusters/side!)
    for px, hw_bp in ((-2.68, 0.28), (-1.12, 0.18), (1.12, 0.18), (2.68, 0.28)):
        b.add_box(px - hw_bp, px + hw_bp, y_front + 0.02, y_front + 0.54, 5.78, 6.60, "copper_sheet", 1.4)
        b.add_box(px - hw_bp - 0.04, px + hw_bp + 0.04, y_front - 0.04, y_front + 0.60, 6.60, 6.74, "copper_trim", 1.4)
    # 4 crisp WHITE turned balusters each side between piers (X = ±1.32..±2.40, Z = 5.94..6.48m; m_south_porte.png!)
    for x0, x1 in ((-2.40, -1.32), (1.32, 2.40)):
        b.add_box(x0, x1, y_front + 0.10, y_front + 0.46, 5.80, 5.94, "copper_sheet", 1.4)
        b.add_box(x0, x1, y_front + 0.06, y_front + 0.50, 6.48, 6.62, "copper_trim", 1.4)
        for bi in range(4):
            bx = x0 + (x1 - x0) * (bi + 0.5) / 4.0
            b.add_lathe(
                bx, y_front + 0.28, 5.94,
                [(0.068, 0.00), (0.048, 0.07), (0.082, 0.20), (0.070, 0.36), (0.044, 0.46), (0.066, 0.54)],
                segs=10, mat_key="tower_white", smooth=True, tile_m=0.6,
            )
    # East & West side balustrades along portico deck (dark bronze frame + 9 white turned balusters)
    for sx in (-2.68, 2.68):
        b.add_box(sx - 0.18, sx + 0.18, y_front + 0.54, y_wall, 5.80, 5.94, "copper_sheet", 1.4)
        b.add_box(sx - 0.20, sx + 0.20, y_front + 0.54, y_wall, 6.48, 6.62, "copper_trim", 1.4)
        for bi in range(9):
            by = (y_front + 0.78) + (y_wall - 0.24 - (y_front + 0.78)) * (bi / 8.0)
            b.add_lathe(
                sx, by, 5.94,
                [(0.064, 0.00), (0.045, 0.07), (0.078, 0.20), (0.066, 0.36), (0.042, 0.46), (0.062, 0.54)],
                segs=10, mat_key="tower_white", smooth=True, tile_m=0.6,
            )

    # 7. Authentic Historic '院 醫 韓 大' Plaque & Compact Scroll-Volute Bronze Crest (Z = 5.90 .. 7.42m; zoom_2025_porte.png!)
    b.add_box(-1.08, 1.08, y_front + 0.04, y_front + 0.52, 5.82, 6.60, "copper_sheet", 1.4)
    yp = y_front + 0.02
    b.add_quad_uv(
        (-0.92, yp, 5.94),
        (0.92, yp, 5.94),
        (0.92, yp, 6.48),
        (-0.92, yp, 6.48),
        "plaque",
        (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0),
    )
    b.add_box(-1.16, 1.16, y_front - 0.03, y_front + 0.58, 6.60, 6.74, "copper_trim", 1.4)
    # Compact low ogee pediment crest + 2 bronze scroll eyes + small center orb finial peaking at Z = 7.42m!
    crest_pts = [(-0.88, 6.72)]
    for kc in range(13):
        t = kc / 12.0
        cx_c = -0.88 + 1.76 * t
        cz_c = 6.72 + 0.38 * (math.sin(math.pi * t) ** 1.3)
        crest_pts.append((cx_c, cz_c))
    crest_pts.append((0.88, 6.72))
    b.add_prism_xz(crest_pts, y_front + 0.04, y_front + 0.46, "copper_trim", 1.2)
    for s_eye in (-0.32, 0.32):
        b.add_oriented_disc_uv((s_eye, y_front + 0.03, 6.86), (1, 0, 0), (0, 0, 1), 0.075, 12, "copper_sheet")
        b.add_oriented_disc_uv((s_eye, y_front + 0.025, 6.86), (1, 0, 0), (0, 0, 1), 0.042, 10, "copper_deck_black")
    b.add_cylinder(0.0, y_front + 0.25, 7.08, 7.35, 0.095, 0.065, 10, "copper_trim")
    b.add_sphere(0.0, y_front + 0.25, 7.34, 0.095, "copper_trim")

    return b.build_object(col, parent=root)


def build_roofs_parapets_and_ventilators(mats, col, root):
    """
    Standing-seam weathered grey-green copper hipped roof (A-010 & HS248 scan, ridge GL+14.130m),
    stepped copper-capped parapets, stair-bay curved-volute parapets with 6 white balusters,
    End Pavilion triangular gables with white granite pier caps & 4-way cross attic windows,
    rear saddle roof behind clock tower, and TWO SQUARE louvered ridge ventilator cupolas (GL+16.339m).
    """
    b = ArchMeshBuilder("Daehan_04_Roofs_Ventilators", mats)

    eave_z = 10.67
    parapet_z = 11.18
    ridge_z = 14.08  # + cap -> GL+14.13m (matching scan ridge 13.95..14.13m)

    # 1. Perimeter Stepped Brick Parapet Walls + Dark Copper Coping (A-011 / A-014 / HS248 scan)
    # Rear North parapet + NE/NW corner stepped parapet piers (A-014 & scan_body_north!)
    b.add_box(-22.96, 22.96, 7.12, 7.70, eave_z, parapet_z, "red_brick", 1.4)
    b.add_box(-23.06, 23.06, 7.04, 7.78, parapet_z, parapet_z + 0.24, "copper_trim", 1.6)
    for sx in (-22.50, 22.50):
        b.add_box(sx - 0.52, sx + 0.52, 7.04, 7.78, parapet_z, parapet_z + 0.42, "red_brick", 1.3)
        b.add_box(sx - 0.58, sx + 0.58, 6.98, 7.84, parapet_z + 0.42, parapet_z + 0.56, "copper_trim", 1.4)
    # West & East side parapets
    for sx in (-22.96, 22.36):
        b.add_box(sx, sx + 0.60, -7.60, 7.65, eave_z, parapet_z, "red_brick", 1.4)
        b.add_box(sx - 0.08, sx + 0.68, -7.70, 7.75, parapet_z, parapet_z + 0.24, "copper_trim", 1.6)
    # South wing parapets (recessed wings, Y = -5.73)
    for x0, x1 in ((-15.25, -6.00), (6.00, 15.25)):
        b.add_box(x0, x1, -5.83, -5.28, eave_z, parapet_z, "red_brick", 1.4)
        b.add_box(x0 - 0.08, x1 + 0.08, -5.93, -5.20, parapet_z, parapet_z + 0.24, "copper_trim", 1.6)

    # Signature Mini-Balustrade Parapet Slots flanking Clock Tower over Stair Bays (X = ±4.50, Y = -6.68!)
    # Verified from scan_body_south.png & A-011: curved-volute transition shoulder meeting tower shaft + 6 crisp WHITE balusters!
    for sign in (-1, 1):
        cx = sign * 4.50
        # Outer stair-bay brick pier (away from tower)
        xo = cx + sign * 1.18
        b.add_box(xo - 0.34, xo + 0.34, -6.78, -6.18, eave_z, parapet_z + 0.32, "red_brick", 1.3)
        # Inner curved-volute transition shoulder abutting clock tower brick shaft (|x| = 3.00 .. 3.65m!)
        x_t = sign * 3.00
        vol_pts = [
            (x_t, eave_z),
            (x_t + sign * 0.72, eave_z),
            (x_t + sign * 0.72, parapet_z + 0.34),
            (x_t + sign * 0.44, parapet_z + 0.46),
            (x_t + sign * 0.24, parapet_z + 0.78),
            (x_t + sign * 0.10, parapet_z + 1.04),
            (x_t, parapet_z + 1.12),
        ]
        if sign < 0:
            vol_pts = list(reversed(vol_pts))
        b.add_prism_xz(vol_pts, -6.78, -6.18, "red_brick", 1.3)
        # Dark copper cap running up the curved volute shoulder
        vol_cap = [
            (x_t + sign * 0.76, parapet_z + 0.32),
            (x_t + sign * 0.76, parapet_z + 0.48),
            (x_t + sign * 0.42, parapet_z + 0.62),
            (x_t + sign * 0.22, parapet_z + 0.92),
            (x_t, parapet_z + 1.24),
            (x_t, parapet_z + 1.08),
            (x_t + sign * 0.14, parapet_z + 0.96),
            (x_t + sign * 0.36, parapet_z + 0.48),
        ]
        if sign < 0:
            vol_cap = list(reversed(vol_cap))
        b.add_prism_xz(vol_cap, -6.86, -6.12, "copper_trim", 1.4)

        # Recessed dark-bronze slot enclosing 6 crisp WHITE turned balusters (scan_body_south!)
        x_slot0, x_slot1 = sorted((x_t + sign * 0.72, xo - sign * 0.34))
        b.add_box(x_slot0, x_slot1, -6.72, -6.30, eave_z, eave_z + 0.18, "copper_trim", 1.4)
        for bi in range(6):
            bx = x_slot0 + (x_slot1 - x_slot0) * (bi + 0.5) / 6.0
            b.add_lathe(
                bx, -6.50, eave_z + 0.18,
                [(0.048, 0.0), (0.034, 0.06), (0.064, 0.16), (0.056, 0.28), (0.032, 0.38), (0.050, 0.44)],
                segs=10, mat_key="tower_white", smooth=True, tile_m=0.6,
            )
        # Dark-bronze top coping bar bridging over the 6-baluster slot
        x_bar0, x_bar1 = sorted((x_t + sign * 0.68, xo + sign * 0.42))
        b.add_box(x_bar0, x_bar1, -6.86, -6.10, parapet_z + 0.12, parapet_z + 0.38, "copper_trim", 1.6)
        # Signature circular recessed white scroll eye on curved volute shoulder (front of -6.86 bronze cap!)
        b.add_oriented_disc_uv((x_t + sign * 0.36, -6.88, parapet_z + 0.50), (1, 0, 0), (0, 0, 1), 0.13, 14, "tower_white")
        b.add_oriented_disc_uv((x_t + sign * 0.36, -6.89, parapet_z + 0.50), (1, 0, 0), (0, 0, 1), 0.055, 10, "copper_trim")

    # 2. Left & Right End Pavilion Triangular Pediment Gables (X = ±19.01, Y = -7.55, zoom_2025_endpav2f.png & m_south_end_pav.png exact!)
    for sign in (-1, 1):
        cx = sign * 19.01
        # Stepped outer & inner corner parapet piers with BOLD WHITE GRANITE CAP BLOCKS (m_south_end_pav.png!)
        for dx in (-3.57, 3.57):
            px = cx + dx
            b.add_box(px - 0.46, px + 0.46, -7.76, -7.00, eave_z, parapet_z + 0.38, "red_brick", 1.3)
            b.add_box(px - 0.53, px + 0.53, -7.82, -6.94, parapet_z + 0.38, parapet_z + 0.90, "granite", 1.4)
            b.add_box(px - 0.57, px + 0.57, -7.86, -6.90, parapet_z + 0.88, parapet_z + 1.02, "granite", 1.4)
        # Main red-brick triangular pediment gable wall (continuous brick from Z=10.18..12.06m so NO horizontal white cornice cuts under attic slits! m_south_end_pav.png & zoom_2025_endpav2f.png!)
        gable_base_z = 10.64
        gable_peak_z = 12.04
        b.add_box(cx - 3.08, cx + 3.08, -7.84, -7.06, 10.16, 10.67, "red_brick", 1.3)
        b.add_prism_xz(
            [(cx - 3.30, gable_base_z), (cx + 3.30, gable_base_z), (cx, gable_peak_z)],
            -7.58, -7.06, "red_brick", 1.3,
        )
        # Stepped dark-bronze attic parapet box & scrolled side volutes rising behind the triangular gable (m_south_end_pav.png & zoom_2025_endpav2f.png!)
        b.add_box(cx - 2.02, cx + 2.02, -7.52, -6.88, 11.30, 12.18, "copper_sheet", 1.4)
        b.add_box(cx - 2.12, cx + 2.12, -7.56, -6.84, 12.16, 12.28, "copper_trim", 1.4)
        for s_gv in (-1, 1):
            xv0, xv1 = sorted((cx + s_gv * 2.02, cx + s_gv * 2.68))
            b.add_box(xv0, xv1, -7.50, -6.92, 11.20, 11.76, "copper_sheet", 1.2)
            b.add_oriented_disc_uv((cx + s_gv * 2.34, -7.53, 11.52), (1, 0, 0), (0, 0, 1), 0.14, 12, "copper_trim")
        # Crisp white granite raking cornice + dark copper flashing cap along both gable slopes!
        b.add_prism_xz(
            [
                (cx - 3.42, gable_base_z + 0.06),
                (cx, gable_peak_z + 0.24),
                (cx + 3.42, gable_base_z + 0.06),
                (cx + 3.22, gable_base_z - 0.12),
                (cx, gable_peak_z - 0.04),
                (cx - 3.22, gable_base_z - 0.12),
            ],
            -7.76, -6.96, "granite", 1.6,
        )
        b.add_prism_xz(
            [
                (cx - 3.50, gable_base_z + 0.18),
                (cx, gable_peak_z + 0.40),
                (cx + 3.50, gable_base_z + 0.18),
                (cx + 3.40, gable_base_z + 0.04),
                (cx, gable_peak_z + 0.20),
                (cx - 3.40, gable_base_z + 0.04),
            ],
            -7.84, -6.90, "copper_trim", 1.6,
        )
        # TWIN Narrow Rectangular Attic Slit Windows inside triangular tympanum (zoom_2025_endpav2f.png & m_south_end_pav.png exact!)
        #   - 2 narrow slits at cx ± 0.25m (width 0.18m, Z = 10.34..10.84m) projecting cleanly in front of brick tympanum!
        aw_z0, aw_z1 = 10.34, 10.84
        for s_slit in (-1, 1):
            ux_s = cx + s_slit * 0.25
            b.add_box(ux_s - 0.09, ux_s + 0.09, -7.85, -7.48, aw_z0, aw_z1, "glass", 0.8)
            b.add_box(ux_s - 0.105, ux_s - 0.075, -7.87, -7.52, aw_z0, aw_z1, "sash_white", 0.8)
            b.add_box(ux_s + 0.075, ux_s + 0.105, -7.87, -7.52, aw_z0, aw_z1, "sash_white", 0.8)
        b.add_box(cx - 0.145, cx + 0.145, -7.86, -7.50, aw_z0, aw_z1, "red_brick", 1.0)
        b.add_box(cx - 0.50, cx + 0.50, -7.90, -7.50, aw_z0 - 0.16, aw_z0 + 0.01, "granite", 1.4)
        b.add_box(cx - 0.20, cx + 0.20, -7.92, -7.50, aw_z0 - 0.24, aw_z0 - 0.12, "granite", 1.4)
        b.add_box(cx - 0.52, cx + 0.52, -7.92, -7.50, aw_z1 - 0.01, aw_z1 + 0.18, "granite", 1.4)
        # Ornamental dark-bronze finial pedestal & slender spire atop stepped attic parapet (Z=12.26..13.68m, m_south_end_pav.png exact!)
        b.add_box(cx - 0.42, cx + 0.42, -7.66, -7.02, 12.24, 12.46, "copper_sheet", 1.2)
        b.add_box(cx - 0.24, cx + 0.24, -7.60, -7.08, 12.46, 12.66, "copper_trim", 1.2)
        b.add_cylinder(cx, -7.34, 12.66, 13.68, 0.090, 0.016, 8, "copper_trim")
        b.add_sphere(cx, -7.34, 12.82, 0.12, "copper_trim")

    # 3. True Standing-Seam Weathered Copper Hipped Main Roof (A-010 & HS248 scan exact plan!)
    #    Scan-verified ridge apexes at X = ±16.50m, Y = +0.92m!
    xL, xR = -22.65, 22.65
    yS, yN = -5.58, 7.42
    rxL, rxR = -16.50, 16.50
    ry = 0.92
    z0 = 11.02
    z1 = ridge_z

    SW = (xL, yS, z0)
    SE = (xR, yS, z0)
    NE = (xR, yN, z0)
    NW = (xL, yN, z0)
    RL = (rxL, ry, z1)
    RR = (rxR, ry, z1)

    u_scale = 3.8
    b.add_quad_uv(
        SW, SE, RR, RL, "copper_roof",
        (xL / u_scale, 0.0), (xR / u_scale, 0.0), (rxR / u_scale, 2.2), (rxL / u_scale, 2.2),
    )
    b.add_quad_uv(
        NE, NW, RL, RR, "copper_roof",
        (xR / u_scale, 0.0), (xL / u_scale, 0.0), (rxL / u_scale, 2.2), (rxR / u_scale, 2.2),
    )
    b.add_tri_uv(NW, SW, RL, "copper_roof", (0.0, 0.0), (3.4, 0.0), (1.7, 2.2))
    b.add_tri_uv(SE, NE, RR, "copper_roof", (0.0, 0.0), (3.4, 0.0), (1.7, 2.2))

    # Rear connecting saddle/gable roof joining the back of the clock tower (Y = -1.11m) into main ridge (Y = +0.92m, A-010 & scan_body_top!)
    t_rl = (-3.00, -1.11, 11.15)
    t_rr = (3.00, -1.11, 11.15)
    t_mid_top = (0.0, -1.11, ridge_z)
    t_ridge_join = (0.0, ry, ridge_z)
    b.add_tri_uv(t_rl, (-3.00, ry, 11.15), t_mid_top, "copper_roof", (0, 0), (1, 0), (0.5, 1))
    b.add_tri_uv(t_mid_top, (-3.00, ry, 11.15), t_ridge_join, "copper_roof", (0, 0), (1, 0), (0.5, 1))
    b.add_tri_uv((3.00, ry, 11.15), t_rr, t_mid_top, "copper_roof", (0, 0), (1, 0), (0.5, 1))
    b.add_tri_uv((3.00, ry, 11.15), t_mid_top, t_ridge_join, "copper_roof", (0, 0), (1, 0), (0.5, 1))
    b.add_box(-0.14, 0.14, -1.15, ry + 0.10, ridge_z - 0.06, ridge_z + 0.18, "copper_trim", 1.4)

    # End-pavilion south projecting cross-gable roof caps joining cleanly into main hip roof (no tall side box!)
    # Matches scan_body_west & scan_body_east: ridge at GL+12.24m sloping cleanly into the hip roof valley!
    for sign in (-1, 1):
        cx = sign * 19.01
        g_pk = 12.24
        p_fl = (cx - 3.30, -7.15, 11.02)
        p_fr = (cx + 3.30, -7.15, 11.02)
        p_bl = (cx - 3.30, -5.55, 11.02)
        p_br = (cx + 3.30, -5.55, 11.02)
        p_tf = (cx, -7.15, g_pk)
        p_tb = (cx, -3.95, g_pk)  # Intersects main hip roof cleanly (no protruding vertical wall!)
        b.add_tri_uv(p_bl, p_fl, p_tf, "copper_roof", (0.0, 0.0), (1.0, 0.0), (0.5, 1.0))
        b.add_tri_uv(p_bl, p_tf, p_tb, "copper_roof", (0.0, 0.0), (1.0, 0.0), (0.5, 1.0))
        b.add_tri_uv(p_fr, p_br, p_tf, "copper_roof", (0.0, 0.0), (1.0, 0.0), (0.5, 1.0))
        b.add_tri_uv(p_br, p_tb, p_tf, "copper_roof", (0.0, 0.0), (1.0, 0.0), (0.5, 1.0))
        b.add_box(cx - 0.12, cx + 0.12, -7.20, -3.95, g_pk - 0.06, g_pk + 0.12, "copper_trim", 1.4)

    # Raised main ridge beam cap (X = -16.50 .. +16.50, Y = +0.92, top GL+14.13m)
    b.add_box(rxL - 0.25, rxR + 0.25, ry - 0.18, ry + 0.18, ridge_z - 0.08, 14.18, "copper_trim", 1.6)

    # 4. TWO Iconic SQUARE-PLAN Louvered Ridge Ventilator Cupolas (조형물 상세도-1, scan-verified X = ±16.50m, Y = +0.92m, GL+16.339m!)
    for vx in (-16.50, 16.50):
        # Stepped square copper base collar seated on hip ridge apex
        b.add_box(vx - 0.56, vx + 0.56, ry - 0.56, ry + 0.56, ridge_z - 0.38, ridge_z + 0.22, "copper_sheet", 1.2)
        b.add_box(vx - 0.50, vx + 0.50, ry - 0.50, ry + 0.50, ridge_z + 0.22, ridge_z + 0.34, "copper_trim", 1.2)
        # Square louvered ventilator body (0.86 × 0.86m, 4 corner pilasters + dark recessed louver slats!)
        z_v0, z_v1 = ridge_z + 0.34, ridge_z + 1.18
        b.add_box(vx - 0.38, vx + 0.38, ry - 0.38, ry + 0.38, z_v0, z_v1, "copper_deck_black", 1.0)
        for sx_c in (-0.37, 0.37):
            for sy_c in (-0.37, 0.37):
                b.add_box(vx + sx_c - 0.075, vx + sx_c + 0.075, ry + sy_c - 0.075, ry + sy_c + 0.075, z_v0, z_v1, "copper_sheet", 1.0)
        # 5 horizontal louver slats on all 4 faces
        for li in range(5):
            zl = z_v0 + 0.10 + li * 0.155
            b.add_box(vx - 0.32, vx + 0.32, ry - 0.43, ry + 0.43, zl, zl + 0.048, "copper_roof", 1.0)
            b.add_box(vx - 0.43, vx + 0.43, ry - 0.32, ry + 0.32, zl, zl + 0.048, "copper_roof", 1.0)
        # Molded square upper cornice cap
        b.add_box(vx - 0.49, vx + 0.49, ry - 0.49, ry + 0.49, z_v1, z_v1 + 0.11, "copper_trim", 1.2)
        b.add_box(vx - 0.53, vx + 0.53, ry - 0.53, ry + 0.53, z_v1 + 0.11, z_v1 + 0.19, "copper_trim", 1.2)
        # Curved 4-sided pyramidal/ogee dome cap (matches scan_body_south/west/top!)
        cap_steps = [
            (0.46, 0.00),
            (0.43, 0.16),
            (0.35, 0.34),
            (0.22, 0.50),
            (0.09, 0.62),
        ]
        z_cap0 = z_v1 + 0.19
        b.add_lathe(vx, ry, z_cap0, cap_steps, segs=4, mat_key="copper_dome_patina", smooth=False, tile_m=1.0, rot_z=math.pi / 4.0)
        # Slender finial spike reaching A-011 / A-014 exact GL+16.339m!
        b.add_cylinder(vx, ry, z_cap0 + 0.60, 16.339, 0.042, 0.014, 6, "copper_trim")

    return b.build_object(col, parent=root)


def build_clock_tower(mats, col, root):
    """
    Neo-Baroque Central Clock Tower (GL+10.65m → GL+29.719m), rebuilt in v1.0.6 directly
    against 1st-hand physical evidence:
      - User real-world photograph (sources/user_refs/user_tower_photo_20261210.png)
      - Leveled 3D scan of Historic Site No. 248 (sources/scan_HS248/HS248_Daehan_Hospital,_Seoul_low.obj)
      - Cultural Heritage Administration CAD drawings (report3.pdf A-010, A-011, A-043, A-106)
    Key real-world structural geometry verified from scan + photo + A-043/A-010 plans:
      - Brick shaft with deeply recessed 3-light S window & 1-light E/W windows, L-shaped corner shields,
        6 granite console brackets per face, white dentil band (28/face), overhanging dark-bronze cornice
      - Dark-bronze balustrade & 4 corner obelisk pinnacles with 14 WHITE turned balusters/face
        and central Taegeuk roundel pier
      - White square core (±1.66m) with grey 2-leaf observation doors, dark-bronze window hood cornice,
        4 engaged 45° diagonal corner pilasters, and 4 FREESTANDING round Ionic corner columns (±2.02m)
        supporting 45° radial entablature beams, stepped dark-bronze corner cornices & 45° corner orb finials
      - Dark-bronze circular clock bezels w/ short 9/3h tabs, 12h keystone & concave curved 6h apron,
        white tympanum spandrels, and all-dark-bronze semicircular arched pediment eaves
      - Concave copper roof skirt, 5-bay square pedestal (real scan widths: 2.37m body / 2.81m upper eave),
        12-sided flat-faceted standing-seam copper dome (15° rotated dodecagon), Ø203mm neck collar (no sphere),
        and 3-pronged lightning spire reaching GL+29.719m (no crossbar).
    """
    b = ArchMeshBuilder("Daehan_05_Clock_Tower", mats)

    cx = 0.0
    cy = -4.11   # Scan-verified tower center (-4.109m); South face at cy - 3.00 = -7.11m flush with central pavilion!
    hw = 3.00    # 6.00m × 6.00m brick shaft (scan measured 6.006m × 5.999m)

    # Local helper: axis-aligned box rotated by ang_rad around tower center (cx, cy)
    # Local (u, v) = (radial outward along ang_rad, perpendicular CCW)
    def add_rot_box(u0, u1, v0, v1, z0, z1, ang_rad, mat_key, tile_m=1.4):
        if abs(u1 - u0) < 1e-5 or abs(v1 - v0) < 1e-5 or abs(z1 - z0) < 1e-5:
            return
        um, vm, zm = 0.5 * (u0 + u1), 0.5 * (v0 + v1), 0.5 * (z0 + z1)
        su, sv, sz = abs(u1 - u0), abs(v1 - v0), abs(z1 - z0)
        ca, sa = math.cos(ang_rad), math.sin(ang_rad)
        wx = cx + um * ca - vm * sa
        wy = cy + um * sa + vm * ca
        mat = (
            Matrix.Translation((wx, wy, zm))
            @ Matrix.Rotation(ang_rad, 4, "Z")
            @ Matrix.Diagonal((su, sv, sz, 1.0))
        )
        res = bmesh.ops.create_cube(b.bm, size=1.0, matrix=mat)
        mi = b._get_mat_index(mat_key)
        faces = list({f for v in res["verts"] for f in v.link_faces})
        for f in faces:
            f.material_index = mi
        b._apply_box_uv(faces, tile_m=tile_m)

    # Helper: recessed brick-shaft window cavity assembly (sash & glass set 0.22m INSIDE brick face)
    def add_recessed_brick_window(face, wall_coord, u_ctr, z0, z1, width, recess=0.22, panes_x=2, panes_z=3):
        hw_w = width * 0.5
        u0, u1 = u_ctr - hw_w, u_ctr + hw_w

        def box_loc(a0, a1, n_in0, n_in1, zz0, zz1, mk, tm=1.2):
            # n_in positive means INWARD into wall from wall_coord
            if face == "S":
                b.add_box(a0, a1, wall_coord + n_in0, wall_coord + n_in1, zz0, zz1, mk, tile_m=tm)
            elif face == "N":
                b.add_box(a0, a1, wall_coord - n_in1, wall_coord - n_in0, zz0, zz1, mk, tile_m=tm)
            elif face == "W":
                b.add_box(wall_coord + n_in0, wall_coord + n_in1, a0, a1, zz0, zz1, mk, tile_m=tm)
            elif face == "E":
                b.add_box(wall_coord - n_in1, wall_coord - n_in0, a0, a1, zz0, zz1, mk, tile_m=tm)

        # Dark glass pane at back of recess
        box_loc(u0 + 0.02, u1 - 0.02, recess - 0.02, recess + 0.02, z0 + 0.02, z1 - 0.02, "glass", 1.0)
        # Grey painted timber outer sash frame inside recess
        ft = 0.048
        box_loc(u0, u0 + ft, recess - 0.07, recess, z0, z1, "tower_window_grey", 1.0)
        box_loc(u1 - ft, u1, recess - 0.07, recess, z0, z1, "tower_window_grey", 1.0)
        box_loc(u0, u1, recess - 0.07, recess, z0, z0 + ft, "tower_window_grey", 1.0)
        box_loc(u0, u1, recess - 0.07, recess, z1 - ft, z1, "tower_window_grey", 1.0)
        # Inner muntins (2x3 glass grid seen in scan_ortho_south & scan_ortho_east)
        for ix in range(1, panes_x):
            um = u0 + width * (ix / panes_x)
            box_loc(um - 0.015, um + 0.015, recess - 0.06, recess - 0.01, z0 + ft, z1 - ft, "tower_window_grey", 1.0)
        for iz in range(1, panes_z):
            zm = z0 + (z1 - z0) * (iz / panes_z)
            box_loc(u0 + ft, u1 - ft, recess - 0.06, recess - 0.01, zm - 0.015, zm + 0.015, "tower_window_grey", 1.0)

    # ------------------------------------------------------------------
    # TIER 1: Red-Brick Tower Shaft (Z = +10.65 .. +17.34m, scan-verified exact Z!)
    # ------------------------------------------------------------------
    # Split vertically around the GL+14.68..15.56m window band so openings are genuinely recessed!
    b.add_box(cx - hw, cx + hw, cy - hw, cy + hw, 10.65, 14.68, "red_brick", 1.35)
    b.add_box(cx - hw, cx + hw, cy - hw, cy + hw, 15.56, 17.34, "red_brick", 1.35)

    # Window band core (inset by 0.24m on S, E, W) + outer brick wall piers between openings
    rec_d = 0.24
    b.add_box(cx - hw + rec_d, cx + hw - rec_d, cy - hw + rec_d, cy + hw, 14.68, 15.56, "red_brick", 1.35)
    # South face outer brick skin (3 openings at x = -0.78, 0.0, +0.78, each width 0.48m -> matching scan_ortho_south_grid!)
    for sx0, sx1 in ((-hw, -1.02), (-0.54, -0.24), (0.24, 0.54), (1.02, hw)):
        b.add_box(cx + sx0, cx + sx1, cy - hw, cy - hw + rec_d, 14.68, 15.56, "red_brick", 1.35)
    # West & East face outer brick skin (1 narrow opening each: width 0.46m)
    for sy0, sy1 in ((-hw + rec_d, -0.23), (0.23, hw)):
        b.add_box(cx - hw, cx - hw + rec_d, cy + sy0, cy + sy1, 14.68, 15.56, "red_brick", 1.35)
        b.add_box(cx + hw - rec_d, cx + hw, cy + sy0, cy + sy1, 14.68, 15.56, "red_brick", 1.35)

    # South 3-light recessed windows + continuous flat granite sill & lintel
    y_sf = cy - hw
    for wx in (-0.78, 0.0, 0.78):
        add_recessed_brick_window("S", y_sf, wx, 14.68, 15.56, 0.48, recess=0.22, panes_x=2, panes_z=3)
    b.add_box(-1.24, 1.24, y_sf - 0.08, y_sf + 0.06, 14.48, 14.68, "granite", 1.6)
    b.add_box(-1.24, 1.24, y_sf - 0.06, y_sf + 0.06, 15.56, 15.78, "granite", 1.6)

    # East & West single deeply-recessed narrow windows + flat rectangular granite sill & lintel (NO keystone!)
    add_recessed_brick_window("W", cx - hw, cy, 14.68, 15.54, 0.46, recess=0.22, panes_x=2, panes_z=3)
    add_recessed_brick_window("E", cx + hw, cy, 14.68, 15.54, 0.46, recess=0.22, panes_x=2, panes_z=3)
    b.add_box(cx - hw - 0.07, cx - hw + 0.06, cy - 0.36, cy + 0.36, 14.48, 14.68, "granite", 1.6)
    b.add_box(cx - hw - 0.05, cx - hw + 0.06, cy - 0.38, cy + 0.38, 15.54, 15.76, "granite", 1.6)
    b.add_box(cx + hw - 0.06, cx + hw + 0.07, cy - 0.36, cy + 0.36, 14.48, 14.68, "granite", 1.6)
    b.add_box(cx + hw - 0.06, cx + hw + 0.05, cy - 0.38, cy + 0.38, 15.54, 15.76, "granite", 1.6)

    # 4 Corner L-Shaped Carved Weathered-Granite Shields wrapping upper corners (GL+16.44 .. +17.34m = 0.90m, matching photo!)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x_a0, x_a1 = sorted((cx + sx * 2.26, cx + sx * 3.12))
            y_a0, y_a1 = sorted((cy + sy * 2.94, cy + sy * 3.12))
            b.add_box(x_a0, x_a1, y_a0, y_a1, 16.50, 17.34, "tower_granite", 1.4)
            x_b0, x_b1 = sorted((cx + sx * 2.94, cx + sx * 3.12))
            y_b0, y_b1 = sorted((cy + sy * 2.26, cy + sy * 3.12))
            b.add_box(x_b0, x_b1, y_b0, y_b1, 16.50, 17.34, "tower_granite", 1.4)
            # Lower ogee shield-tip drop on both faces (GL+16.38 .. +16.52m)
            x_t0, x_t1 = sorted((cx + sx * 2.44, cx + sx * 2.94))
            b.add_box(x_t0, x_t1, y_a0, y_a1, 16.38, 16.52, "tower_granite", 1.4)
            y_t0, y_t1 = sorted((cy + sy * 2.44, cy + sy * 2.94))
            b.add_box(x_b0, x_b1, y_t0, y_t1, 16.38, 16.52, "tower_granite", 1.4)
            # Raised heraldic shield frame relief panel
            y_r0, y_r1 = sorted((cy + sy * 3.11, cy + sy * 3.17))
            b.add_box(x_t0, x_t1, y_r0, y_r1, 16.54, 17.24, "tower_granite", 1.2)
            x_r0, x_r1 = sorted((cx + sx * 3.11, cx + sx * 3.17))
            b.add_box(x_r0, x_r1, y_t0, y_t1, 16.54, 17.24, "tower_granite", 1.2)

    # 6 SHORT Sculpted Weathered-Granite Console Brackets per face (GL+16.66 .. +17.34m = 0.68m tall, exact photo proportion!)
    bracket_us = (-1.72, -1.03, -0.34, 0.34, 1.03, 1.72)
    for bu in bracket_us:
        for sgn in (-1, 1):
            y0_1, y1_1 = sorted((cy + sgn * hw, cy + sgn * (hw + 0.08)))
            y0_2, y1_2 = sorted((cy + sgn * hw, cy + sgn * (hw + 0.13)))
            y0_3, y1_3 = sorted((cy + sgn * hw, cy + sgn * (hw + 0.19)))
            b.add_box(cx + bu - 0.105, cx + bu + 0.105, y0_1, y1_1, 16.66, 16.82, "tower_granite", 1.2)
            b.add_box(cx + bu - 0.125, cx + bu + 0.125, y0_2, y1_2, 16.82, 17.12, "tower_granite", 1.2)
            b.add_box(cx + bu - 0.145, cx + bu + 0.145, y0_3, y1_3, 17.12, 17.34, "tower_granite", 1.2)
            x0_1, x1_1 = sorted((cx + sgn * hw, cx + sgn * (hw + 0.08)))
            x0_2, x1_2 = sorted((cx + sgn * hw, cx + sgn * (hw + 0.13)))
            x0_3, x1_3 = sorted((cx + sgn * hw, cx + sgn * (hw + 0.19)))
            b.add_box(x0_1, x1_1, cy + bu - 0.105, cy + bu + 0.105, 16.66, 16.82, "tower_granite", 1.2)
            b.add_box(x0_2, x1_2, cy + bu - 0.125, cy + bu + 0.125, 16.82, 17.12, "tower_granite", 1.2)
            b.add_box(x0_3, x1_3, cy + bu - 0.145, cy + bu + 0.145, 17.12, 17.34, "tower_granite", 1.2)

    # ------------------------------------------------------------------
    # TIER 2: Near-Black Frieze, Crisp White Dentil Band (34/face), Overhanging Cornice & Near-Black Deck (Z = +17.34 .. +20.86m)
    # ------------------------------------------------------------------
    b.add_box(cx - 3.16, cx + 3.16, cy - 3.16, cy + 3.16, 17.34, 17.44, "copper_deck_black", 1.4)
    b.add_box(cx - 3.22, cx + 3.22, cy - 3.22, cy + 3.22, 17.44, 17.58, "copper_deck_black", 1.4)

    # Fine Crisp White Dentil Band (치열 띠, 34 teeth per face, GL+17.44 .. +17.58m — exact scan Z!)
    n_dent = 34
    for idn in range(n_dent):
        du = -3.14 + (6.28 * idn) / (n_dent - 1)
        for sgn in (-1, 1):
            yd0, yd1 = sorted((cy + sgn * 3.21, cy + sgn * 3.33))
            b.add_box(cx + du - 0.048, cx + du + 0.048, yd0, yd1, 17.44, 17.57, "tower_white", 0.8)
            xd0, xd1 = sorted((cx + sgn * 3.21, cx + sgn * 3.33))
            b.add_box(xd0, xd1, cy + du - 0.048, cy + du + 0.048, 17.44, 17.57, "tower_white", 0.8)

    # Multi-stepped overhanging dark-bronze cornice & NEAR-BLACK top flashing deck (GL+17.58 .. +18.14m, scan max ±3.69m!)
    b.add_box(cx - 3.40, cx + 3.40, cy - 3.40, cy + 3.40, 17.58, 17.72, "copper_trim", 1.4)
    b.add_box(cx - 3.56, cx + 3.56, cy - 3.56, cy + 3.56, 17.72, 17.88, "copper_trim", 1.4)
    b.add_box(cx - 3.69, cx + 3.69, cy - 3.69, cy + 3.69, 17.88, 18.02, "copper_trim", 1.4)
    # Near-black weathered copper top flashing deck (matching photo 06_balustrade.png!)
    b.add_box(cx - 3.64, cx + 3.64, cy - 3.64, cy + 3.64, 18.02, 18.14, "copper_deck_black", 1.4)

    # Helper: 3D Taegeuk Roundel (white rim + red upper / blue lower S-divided disc) on each central balustrade pier
    def add_taegeuk_roundel(rcx, rcy, rcz, axis_n, sgn_n):
        r_rim = 0.145
        r_in = 0.122
        depth_t = 0.022
        # Build flat disc mesh in local (u, z) plane, extruded along normal by depth_t
        def pt_3d(lu, lz, ln):
            if axis_n == "Y":
                return (rcx + lu, rcy + sgn_n * ln, rcz + lz)
            else:
                return (rcx + sgn_n * ln, rcy + lu, rcz + lz)

        # Outer white border ring (24 segments)
        mi_w = b._get_mat_index("tower_white")
        mi_r = b._get_mat_index("taegeuk_red")
        mi_b = b._get_mat_index("taegeuk_blue")
        n_seg = 24
        for isg in range(n_seg):
            a0 = (2.0 * math.pi * isg) / n_seg
            a1 = (2.0 * math.pi * (isg + 1)) / n_seg
            p0 = b.bm.verts.new(pt_3d(math.cos(a0) * r_in, math.sin(a0) * r_in, depth_t))
            p1 = b.bm.verts.new(pt_3d(math.cos(a0) * r_rim, math.sin(a0) * r_rim, depth_t))
            p2 = b.bm.verts.new(pt_3d(math.cos(a1) * r_rim, math.sin(a1) * r_rim, depth_t))
            p3 = b.bm.verts.new(pt_3d(math.cos(a1) * r_in, math.sin(a1) * r_in, depth_t))
            q1 = b.bm.verts.new(pt_3d(math.cos(a0) * r_rim, math.sin(a0) * r_rim, 0.0))
            q2 = b.bm.verts.new(pt_3d(math.cos(a1) * r_rim, math.sin(a1) * r_rim, 0.0))
            for vs in ((p0, p1, p2, p3), (p1, q1, q2, p2)):
                try:
                    f = b.bm.faces.new(vs)
                    f.material_index = mi_w
                except ValueError:
                    pass
        # Inner Taegeuk halves (diagonal S-division matching real photo: red upper-left/top, blue lower-right/bottom)
        # Discretize inner disc into small polar cells and assign red vs blue by Taegeuk S-curve!
        nr_c, nt_c = 6, 24
        for ir in range(nr_c):
            ra = r_in * (ir / nr_c)
            rb = r_in * ((ir + 1) / nr_c)
            rm = 0.5 * (ra + rb)
            for it in range(nt_c):
                t0 = (2.0 * math.pi * it) / nt_c
                t1 = (2.0 * math.pi * (it + 1)) / nt_c
                tm = 0.5 * (t0 + t1)
                um, zm = math.cos(tm) * rm, math.sin(tm) * rm
                # Rotate by +18 deg to match natural Korean Taegeuk tilt
                ur = um * math.cos(0.32) - zm * math.sin(0.32)
                zr = um * math.sin(0.32) + zm * math.cos(0.32)
                # Standard Taegeuk S-boundary: upper semicircle minus left lobe + right lobe
                d_left = math.hypot(ur + r_in * 0.5, zr)
                d_right = math.hypot(ur - r_in * 0.5, zr)
                is_red = (zr >= 0.0 and d_right >= r_in * 0.5) or (d_left < r_in * 0.5)
                mi_use = mi_r if is_red else mi_b
                if ir == 0:
                    vs = (
                        b.bm.verts.new(pt_3d(0.0, 0.0, depth_t)),
                        b.bm.verts.new(pt_3d(math.cos(t0) * rb, math.sin(t0) * rb, depth_t)),
                        b.bm.verts.new(pt_3d(math.cos(t1) * rb, math.sin(t1) * rb, depth_t)),
                    )
                else:
                    vs = (
                        b.bm.verts.new(pt_3d(math.cos(t0) * ra, math.sin(t0) * ra, depth_t)),
                        b.bm.verts.new(pt_3d(math.cos(t0) * rb, math.sin(t0) * rb, depth_t)),
                        b.bm.verts.new(pt_3d(math.cos(t1) * rb, math.sin(t1) * rb, depth_t)),
                        b.bm.verts.new(pt_3d(math.cos(t1) * ra, math.sin(t1) * ra, depth_t)),
                    )
                try:
                    f = b.bm.faces.new(vs)
                    f.material_index = mi_use
                except ValueError:
                    pass

    # Viewing Deck Balustrade (bw = 2.78m from scan, dark-bronze rails & piers, 14 WHITE bulbous turned balusters/face!)
    bw = 2.78
    bal_positions = [-2.22, -1.94, -1.66, -1.38, -1.10, -0.82, -0.54, 0.54, 0.82, 1.10, 1.38, 1.66, 1.94, 2.22]
    bal_profile = [
        (0.055, 0.00),
        (0.036, 0.04),
        (0.082, 0.11),
        (0.090, 0.17),
        (0.072, 0.23),
        (0.038, 0.29),
        (0.038, 0.34),
        (0.068, 0.39),
    ]
    for axis_b, sgn_b in (("Y", -1), ("Y", 1), ("X", -1), ("X", 1)):
        if axis_b == "Y":
            yb = cy + sgn_b * bw
            # Bottom dark-bronze stepped rail (+18.14 .. +18.36m)
            b.add_box(cx - bw + 0.30, cx + bw - 0.30, yb - 0.18, yb + 0.18, 18.14, 18.26, "copper_sheet", 1.2)
            b.add_box(cx - bw + 0.30, cx + bw - 0.30, yb - 0.14, yb + 0.14, 18.26, 18.36, "copper_trim", 1.2)
            # Top dark-bronze molded handrail (+18.78 .. +18.96m) split left/right of central pier
            for x_seg0, x_seg1 in ((cx - bw + 0.30, cx - 0.28), (cx + 0.28, cx + bw - 0.30)):
                b.add_box(x_seg0, x_seg1, yb - 0.14, yb + 0.14, 18.78, 18.87, "copper_sheet", 1.2)
                b.add_box(x_seg0, x_seg1, yb - 0.17, yb + 0.17, 18.87, 18.96, "copper_trim", 1.2)
            # Central dark-bronze pedestal pier (+18.14 .. +19.26m) + 3D Taegeuk Roundel
            b.add_box(cx - 0.29, cx + 0.29, yb - 0.22, yb + 0.22, 18.14, 19.12, "copper_sheet", 1.0)
            b.add_box(cx - 0.35, cx + 0.35, yb - 0.26, yb + 0.26, 19.12, 19.18, "copper_trim", 1.0)
            b.add_box(cx - 0.42, cx + 0.42, yb - 0.30, yb + 0.30, 19.18, 19.26, "copper_trim", 1.0)
            add_taegeuk_roundel(cx, yb + sgn_b * 0.22, 18.65, "Y", sgn_b)
            # 14 WHITE turned balusters (7 left + 7 right, matching user photo & 3D scan!)
            for bp in bal_positions:
                b.add_box(cx + bp - 0.082, cx + bp + 0.082, yb - 0.082, yb + 0.082, 18.36, 18.40, "tower_white", 0.6)
                b.add_lathe(cx + bp, yb, 18.40, bal_profile, segs=12, mat_key="tower_white", smooth=True, tile_m=0.6)
                b.add_box(cx + bp - 0.082, cx + bp + 0.082, yb - 0.082, yb + 0.082, 18.77, 18.80, "tower_white", 0.6)
        else:
            xb = cx + sgn_b * bw
            b.add_box(xb - 0.18, xb + 0.18, cy - bw + 0.30, cy + bw - 0.30, 18.14, 18.26, "copper_sheet", 1.2)
            b.add_box(xb - 0.14, xb + 0.14, cy - bw + 0.30, cy + bw - 0.30, 18.26, 18.36, "copper_trim", 1.2)
            for y_seg0, y_seg1 in ((cy - bw + 0.30, cy - 0.28), (cy + 0.28, cy + bw - 0.30)):
                b.add_box(xb - 0.14, xb + 0.14, y_seg0, y_seg1, 18.78, 18.87, "copper_sheet", 1.2)
                b.add_box(xb - 0.17, xb + 0.17, y_seg0, y_seg1, 18.87, 18.96, "copper_trim", 1.2)
            b.add_box(xb - 0.22, xb + 0.22, cy - 0.29, cy + 0.29, 18.14, 19.12, "copper_sheet", 1.0)
            b.add_box(xb - 0.26, xb + 0.26, cy - 0.35, cy + 0.35, 19.12, 19.18, "copper_trim", 1.0)
            b.add_box(xb - 0.30, xb + 0.30, cy - 0.42, cy + 0.42, 19.18, 19.26, "copper_trim", 1.0)
            add_taegeuk_roundel(xb + sgn_b * 0.22, cy, 18.65, "X", sgn_b)
            for bp in bal_positions:
                b.add_box(xb - 0.082, xb + 0.082, cy + bp - 0.082, cy + bp + 0.082, 18.36, 18.40, "tower_white", 0.6)
                b.add_lathe(xb, cy + bp, 18.40, bal_profile, segs=12, mat_key="tower_white", smooth=True, tile_m=0.6)
                b.add_box(xb - 0.082, xb + 0.082, cy + bp - 0.082, cy + bp + 0.082, 18.77, 18.80, "tower_white", 0.6)

    # 4 Stepped Corner Obelisk / Urn Pinnacles (조형물 상세도-4, dark bronze, GL+18.14 .. +20.86m, exact scan height!)
    urn_profile = [
        (0.185, 0.00),
        (0.145, 0.09),
        (0.155, 0.16),
        (0.242, 0.24),
        (0.256, 0.34),
        (0.232, 0.44),
        (0.125, 0.50),
        (0.100, 0.59),
        (0.135, 0.65),
    ]
    for sx in (-1, 1):
        for sy in (-1, 1):
            px = cx + sx * bw
            py = cy + sy * bw
            b.add_box(px - 0.38, px + 0.38, py - 0.38, py + 0.38, 18.14, 18.30, "copper_sheet", 1.0)
            b.add_box(px - 0.32, px + 0.32, py - 0.32, py + 0.32, 18.30, 19.08, "copper_sheet", 1.0)
            b.add_box(px - 0.39, px + 0.39, py - 0.39, py + 0.39, 19.08, 19.18, "copper_trim", 1.0)
            b.add_box(px - 0.44, px + 0.44, py - 0.44, py + 0.44, 19.18, 19.28, "copper_trim", 1.0)
            b.add_box(px - 0.25, px + 0.25, py - 0.25, py + 0.25, 19.28, 19.41, "copper_sheet", 0.8)
            b.add_lathe(px, py, 19.41, urn_profile, segs=16, mat_key="copper_sheet", smooth=True, tile_m=0.8)
            b.add_box(px - 0.165, px + 0.165, py - 0.165, py + 0.165, 20.06, 20.22, "copper_trim", 0.8)
            b.add_box(px - 0.115, px + 0.115, py - 0.115, py + 0.115, 20.22, 20.32, "copper_trim", 0.8)
            b.add_cylinder(px, py, 20.32, 20.86, 0.088, 0.012, 4, "copper_sheet", smooth=False, rot_z=math.pi / 4.0)

    # ------------------------------------------------------------------
    # TIER 3 & 4: White Core (±1.68m), Compact Dark-Grey Observation Doors (+18.30..+20.68m),
    #             4 Engaged 45° Pilasters, 4 THICKER Freestanding Round Ionic Corner Columns,
    #             & BOLD White Square Entablature Blocks (+22.08..+22.64m) -> Dark Corner Cornices (+22.64..+22.96m)
    # ------------------------------------------------------------------
    core_hw = 1.72  # Flush with white tympanum (±1.72m -> zero vertical seam hairline!)
    b.add_box(cx - core_hw, cx + core_hw, cy - core_hw, cy + core_hw, 18.14, 22.64, "tower_white", 1.8)

    # Compact Recessed Dark-Grey 2-Leaf Observation Glass Doors (+18.30..+20.76m)
    # Directly below the sleek dark-bronze window hood cornice (+20.76..+20.96m, 20cm sleek profile!)
    for axis_dir, sgn in (("Y", -1), ("Y", 1), ("X", -1), ("X", 1)):
        def wbox(u0, u1, n0, n1, zz0, zz1, mk, tm=1.2):
            if axis_dir == "Y":
                ya, yb = sorted((cy + sgn * (core_hw + n0), cy + sgn * (core_hw + n1)))
                b.add_box(cx + u0, cx + u1, ya, yb, zz0, zz1, mk, tile_m=tm)
            else:
                xa, xb = sorted((cx + sgn * (core_hw + n0), cx + sgn * (core_hw + n1)))
                b.add_box(xa, xb, cy + u0, cy + u1, zz0, zz1, mk, tile_m=tm)

        # Slim crisp grey eared (crossette) door frame (±0.92m outer, eared lintel ±0.98m)
        wbox(-0.92, -0.82, -0.02, 0.075, 18.30, 20.74, "tower_window_grey", 1.2)
        wbox(0.82, 0.92, -0.02, 0.075, 18.30, 20.74, "tower_window_grey", 1.2)
        wbox(-0.98, 0.98, -0.02, 0.085, 20.62, 20.76, "tower_window_grey", 1.2)
        # Inner mid-grey observation window glass (+18.96..+20.62m, matched to user_tower_photo_20261210.png brightness!) & solid grey lower door panels (+18.30..+18.96m)
        wbox(-0.82, 0.82, -0.02, 0.02, 18.96, 20.62, "tower_obs_glass", 1.0)
        wbox(-0.82, 0.82, -0.02, 0.05, 18.30, 18.96, "tower_window_grey", 1.0)
        # Slim 2-leaf sash frames & central vertical double stile (1 column x 3 panes per leaf!)
        wbox(-0.055, 0.055, 0.01, 0.070, 18.30, 20.62, "tower_window_grey", 1.0)
        wbox(-0.82, -0.75, 0.01, 0.070, 18.30, 20.62, "tower_window_grey", 1.0)
        wbox(0.75, 0.82, 0.01, 0.070, 18.30, 20.62, "tower_window_grey", 1.0)
        wbox(-0.82, 0.82, 0.01, 0.070, 20.55, 20.62, "tower_window_grey", 1.0)
        wbox(-0.82, 0.82, 0.01, 0.070, 18.92, 19.00, "tower_window_grey", 1.0)
        # 2 slim horizontal muntins per leaf -> 3 crisp stacked glass panes per door leaf
        for mz in (19.52, 20.08):
            wbox(-0.75, 0.75, 0.015, 0.058, mz - 0.018, mz + 0.018, "tower_window_grey", 1.0)

        # SLEEK ALL-DARK-BRONZE Window Hood Cornice (+20.76..+20.96m = 20cm tall, exact photo proportion!)
        wbox(-1.08, 1.08, -0.02, 0.22, 20.76, 20.82, "copper_sheet", 1.2)
        wbox(-1.18, 1.18, -0.02, 0.34, 20.82, 20.89, "copper_trim", 1.2)
        wbox(-1.26, 1.26, -0.02, 0.42, 20.89, 20.94, "copper_trim", 1.2)
        wbox(-1.20, 1.20, -0.02, 0.36, 20.94, 20.97, "copper_deck_black", 1.2)

    # Helper: 3D Coiled Spiral Ionic Volute Scroll on side face (v = side_v_sgn * half_t) of a 45°-rotated capital!
    def add_diag_ionic_volutes(u_ctr, v_half_t, z_vol, ang_rad, span_u=0.175):
        """Place paired 3D coiled Ionic volutes on BOTH side faces (+v and -v) of a 45° diagonal capital."""
        mi_w = b._get_mat_index("tower_white")
        mi_g = b._get_mat_index("granite_dark")
        ca, sa = math.cos(ang_rad), math.sin(ang_rad)
        e_u = Vector((ca, sa, 0.0))
        e_v = Vector((-sa, ca, 0.0))
        c_base = Vector((cx, cy, 0.0))

        for side_u in (-1, 1):
            u_sc = u_ctr + side_u * span_u
            r_out = 0.088
            # Bolster cylinder spanning across width v in [-v_half_t .. +v_half_t]
            ctr_b = c_base + e_u * u_sc + Vector((0.0, 0.0, z_vol))
            q_v = Vector((0.0, 0.0, 1.0)).rotation_difference(e_v)
            res_b = bmesh.ops.create_cone(
                b.bm, cap_ends=True, cap_tris=False, segments=14,
                radius1=r_out, radius2=r_out, depth=v_half_t * 2.0,
                matrix=Matrix.Translation(ctr_b) @ q_v.to_matrix().to_4x4(),
            )
            fb = list({f for v in res_b["verts"] for f in v.link_faces})
            for f in fb:
                f.material_index = mi_w
                f.smooth = True
            b._apply_box_uv(fb, tile_m=0.5)

            # Spiral ridge on both +v and -v faces of the bolster
            for sv in (-1, 1):
                plate_c = ctr_b + e_v * (sv * (v_half_t + 0.004))
                res_d = bmesh.ops.create_cone(
                    b.bm, cap_ends=True, cap_tris=False, segments=12,
                    radius1=r_out * 0.78, radius2=r_out * 0.78, depth=0.008,
                    matrix=Matrix.Translation(plate_c) @ q_v.to_matrix().to_4x4(),
                )
                for f in {f for v in res_d["verts"] for f in v.link_faces}:
                    f.material_index = mi_g

                prev_pt = None
                n_sp = 16
                for ks in range(n_sp + 1):
                    t = ks / n_sp
                    ang_s = 0.35 + t * (3.5 * math.pi)
                    rad_s = 0.014 + 0.064 * t
                    pt = plate_c + e_v * (sv * 0.012) - e_u * (side_u * math.cos(ang_s) * rad_s) + Vector((0.0, 0.0, math.sin(ang_s) * rad_s))
                    if prev_pt is not None:
                        seg = pt - prev_pt
                        if seg.length > 1e-4:
                            qs = Vector((0.0, 0.0, 1.0)).rotation_difference(seg.normalized())
                            res_s = bmesh.ops.create_cone(
                                b.bm, cap_ends=True, cap_tris=False, segments=6,
                                radius1=0.012, radius2=0.012, depth=seg.length * 1.15,
                                matrix=Matrix.Translation((prev_pt + pt) * 0.5) @ qs.to_matrix().to_4x4(),
                            )
                            for f in {f for v in res_s["verts"] for f in v.link_faces}:
                                f.material_index = mi_w
                                f.smooth = True
                    prev_pt = pt

    # Build ALL FOUR 45° Diagonal Corner Assemblies (NE=45°, NW=135°, SW=225°, SE=315°)!
    # Exact millimeter-calibrated heights from scan_ortho_south_grid.png & measure_v107_scan.py:
    #   - Column shaft: GL+19.22 .. +21.74m (THICKER Ø0.43m -> Ø0.38m matching scan half_v=0.217m!)
    #   - Ionic capital: GL+21.74 .. +22.08m (aligned with clock lower-midline!)
    #   - BOLD Stepped White Square Entablature Block: GL+22.08 .. +22.64m (architrave + frieze + stepped cornice bed!)
    #   - Overhanging dark-bronze corner cornice: GL+22.64 .. +22.96m (u_max = 3.52m, width = 1.08m)
    #   - 45° dark-bronze corner orb finial: GL+22.96 .. +23.68m
    for k_corner in range(4):
        ang_c = math.radians(45.0 + 90.0 * k_corner)
        ca, sa = math.cos(ang_c), math.sin(ang_c)

        # 1) Engaged 45° Diagonal Corner Pilaster attached to the ±1.68m square core corner (u = 2.02..2.46m)
        add_rot_box(2.02, 2.50, -0.24, 0.24, 18.14, 19.00, ang_c, "tower_white", 1.2)
        add_rot_box(2.02, 2.48, -0.22, 0.22, 19.00, 19.22, ang_c, "tower_white", 1.2)
        add_rot_box(2.02, 2.44, -0.20, 0.20, 19.22, 21.76, ang_c, "tower_white", 1.4)
        add_rot_box(2.02, 2.50, -0.24, 0.24, 21.76, 21.96, ang_c, "tower_white", 1.0)
        add_rot_box(2.02, 2.54, -0.27, 0.27, 21.96, 22.08, ang_c, "tower_white", 1.0)
        add_diag_ionic_volutes(2.33, 0.22, 21.88, ang_c, span_u=0.14)

        # 2) ONE THICKER Freestanding Round White Ionic Corner Column at exact scan center u_col = 2.91m ((±2.058, ±2.058))!
        u_col = 2.91
        col_x = cx + u_col * ca
        col_y = cy + u_col * sa
        # Independent 45°-rotated square plinth (GL+18.14..18.98m)
        add_rot_box(u_col - 0.27, u_col + 0.27, -0.27, 0.27, 18.14, 18.90, ang_c, "tower_white", 1.0)
        add_rot_box(u_col - 0.29, u_col + 0.29, -0.29, 0.29, 18.90, 18.98, ang_c, "tower_white", 1.0)
        # Molded circular Attic column base (+18.98..+19.22m)
        b.add_lathe(
            col_x, col_y, 18.98,
            [(0.275, 0.00), (0.285, 0.050), (0.242, 0.095), (0.224, 0.140), (0.248, 0.185), (0.215, 0.240)],
            segs=20, mat_key="tower_white", smooth=True, tile_m=0.8,
        )
        # Bold tapered smooth cylindrical shaft (+19.22..+21.74m, diam 0.430m -> 0.380m matching scan half_v=0.217m!)
        b.add_lathe(
            col_x, col_y, 19.22,
            [(0.215, 0.00), (0.212, 0.65), (0.206, 1.30), (0.198, 1.95), (0.190, 2.52)],
            segs=24, mat_key="tower_white", smooth=True, tile_m=1.4,
        )
        # Astragal neck ring & bold Ionic capital (+21.74..+22.08m)
        b.add_cylinder(col_x, col_y, 21.74, 21.80, 0.208, 0.208, 22, "tower_white", smooth=True)
        b.add_cylinder(col_x, col_y, 21.80, 21.97, 0.194, 0.248, 22, "tower_white", smooth=True)
        add_rot_box(u_col - 0.28, u_col + 0.28, -0.28, 0.28, 21.97, 22.08, ang_c, "tower_white", 1.0)
        add_diag_ionic_volutes(u_col, 0.23, 21.88, ang_c, span_u=0.205)

        # 3) BOLD STEPPED WHITE SQUARE ENTABLATURE BLOCK (+22.08..+22.64m, 56cm tall!) bridging capital to cornice!
        #    Matches 01_columns.png LEFT & scan_ortho_south_grid.png (architrave + crisp stepped moldings + frieze + bed molding!)
        add_rot_box(1.92, 3.22, -0.285, 0.285, 22.08, 22.17, ang_c, "tower_white", 1.2)
        add_rot_box(1.92, 3.28, -0.320, 0.320, 22.17, 22.24, ang_c, "tower_white", 1.2)
        add_rot_box(1.92, 3.20, -0.280, 0.280, 22.24, 22.48, ang_c, "tower_white", 1.2)
        add_rot_box(1.90, 3.26, -0.325, 0.325, 22.48, 22.56, ang_c, "tower_white", 1.2)
        add_rot_box(1.88, 3.34, -0.375, 0.375, 22.56, 22.64, ang_c, "tower_white", 1.2)

        # Dark-bronze overhanging corner cornice (+22.64..+22.96m, scan u_max=3.52m, width 1.08m!)
        add_rot_box(1.82, 3.42, -0.440, 0.440, 22.64, 22.74, ang_c, "copper_sheet", 1.2)
        add_rot_box(1.76, 3.53, -0.540, 0.540, 22.74, 22.88, ang_c, "copper_trim", 1.2)
        add_rot_box(1.76, 3.44, -0.470, 0.470, 22.88, 22.96, ang_c, "copper_deck_black", 1.2)

        # 4) 45°-Rotated Dark-Bronze Corner Orb Finial (조형물 상세도-3, GL+22.96 .. +23.68m, centered at u_fin = 2.94m!)
        u_fin = 2.94
        fx = cx + u_fin * ca
        fy = cy + u_fin * sa
        add_rot_box(u_fin - 0.24, u_fin + 0.24, -0.24, 0.24, 22.96, 23.20, ang_c, "copper_sheet", 1.0)
        add_rot_box(u_fin - 0.29, u_fin + 0.29, -0.29, 0.29, 23.20, 23.28, ang_c, "copper_trim", 1.0)
        b.add_lathe(
            fx, fy, 23.28,
            [(0.18, 0.00), (0.115, 0.07), (0.088, 0.145), (0.128, 0.220), (0.128, 0.295), (0.058, 0.360), (0.012, 0.400)],
            segs=8, mat_key="copper_sheet", smooth=False, tile_m=0.8, rot_z=ang_c,
        )

    # ------------------------------------------------------------------
    # 4 Clock Faces (clock_z = 22.15m!), Sleeker Molded Bezels (dial Ø1.30m / bezel Ø1.60m),
    # 9/3h Bars, 12h Keystone, LOW WIDE Stepped 6h Apron (+20.96..+21.50m),
    # Bright White Arch Spandrels & ALL-DARK-BRONZE Semicircular Arched Pediment Eaves (+22.64..+23.72m)
    # ------------------------------------------------------------------
    clock_z = 22.10  # Calibrated to exact 02_clock_frame.png & scan_ortho_south_grid.png (+22.10m)!
    dial_r = 0.655   # Ø1.31m Roman dial filling almost the entire circular bezel!
    bezel_r = 0.790  # Ø1.58m sleek dark-bronze molded bezel (13.5cm rim!)
    wall_clk = 1.72  # Flush with white core (±1.72m -> zero vertical wall seam!)

    faces_cfg = [
        ("S", (cx, cy - wall_clk - 0.03, clock_z), (1, 0, 0), (0, 0, 1), "Y", (cx, cy - wall_clk - 0.04), -1),
        ("N", (cx, cy + wall_clk + 0.03, clock_z), (-1, 0, 0), (0, 0, 1), "Y", (cx, cy + wall_clk + 0.04), 1),
        ("E", (cx + wall_clk + 0.03, cy, clock_z), (0, 1, 0), (0, 0, 1), "X", (cx + wall_clk + 0.04, cy), 1),
        ("W", (cx - wall_clk - 0.03, cy, clock_z), (0, -1, 0), (0, 0, 1), "X", (cx - wall_clk - 0.04, cy), -1),
    ]

    # Helper to extrude a 2D (u, z) polygon along facade normal
    def add_facade_prism(pts_uz, a_ax, n_coord0, n_coord1, mat_key, tile_m=1.2):
        mi = b._get_mat_index(mat_key)
        n0, n1 = sorted((n_coord0, n_coord1))
        if a_ax == "Y":
            front = [b.bm.verts.new((cx + u, n0, z)) for (u, z) in pts_uz]
            back = [b.bm.verts.new((cx + u, n1, z)) for (u, z) in pts_uz]
        else:
            front = [b.bm.verts.new((n0, cy + u, z)) for (u, z) in pts_uz]
            back = [b.bm.verts.new((n1, cy + u, z)) for (u, z) in pts_uz]
        n_p = len(pts_uz)
        faces = []
        for loop_vs in (front, list(reversed(back))):
            try:
                f = b.bm.faces.new(loop_vs)
                f.material_index = mi
                faces.append(f)
            except ValueError:
                pass
        for i in range(n_p):
            j = (i + 1) % n_p
            try:
                fs = b.bm.faces.new((front[j], front[i], back[i], back[j]))
                fs.material_index = mi
                faces.append(fs)
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(b.bm, faces=faces)
        b._apply_box_uv(faces, tile_m=tile_m)

    for fname, d_ctr, u_ax, v_ax, a_ax, a_ctr, sgn in faces_cfg:
        base_c = cy if a_ax == "Y" else cx

        # 1) Clean uninterrupted white plaster tympanum wall inside the semicircular arch (r = 1.16m -> top +23.31m!)
        tymp_pts = [(-1.44, 20.96), (1.44, 20.96), (1.16, clock_z)]
        for ka in range(1, 20):
            ang_a = math.pi * (ka / 20.0)
            tymp_pts.append((math.cos(ang_a) * 1.16, clock_z + math.sin(ang_a) * 1.16))
        tymp_pts.append((-1.16, clock_z))
        add_facade_prism(tymp_pts, a_ax, base_c + sgn * 1.50, base_c + sgn * wall_clk, "tower_white", 1.6)

        # 2) Clock bezel outer ornaments:
        #    - 9 & 3 o'clock horizontal dark-bronze bars (±0.77..±1.24m, exact scan_ortho_south_grid.png span!)
        tab_n0 = base_c + sgn * (wall_clk - 0.02)
        tab_n1 = base_c + sgn * (wall_clk + 0.14)
        for su in (-1, 1):
            u_a, u_b = sorted((su * 0.76, su * 1.21))
            u_c0, u_c1 = sorted((su * 1.18, su * 1.25))
            na, nb = sorted((tab_n0, tab_n1))
            if a_ax == "Y":
                b.add_box(cx + u_a, cx + u_b, na, nb, clock_z - 0.088, clock_z + 0.088, "copper_trim", 1.0)
                b.add_box(cx + u_c0, cx + u_c1, na - (0.015 if sgn < 0 else 0.0), nb + (0.015 if sgn > 0 else 0.0), clock_z - 0.102, clock_z + 0.102, "copper_sheet", 1.0)
            else:
                b.add_box(na, nb, cy + u_a, cy + u_b, clock_z - 0.088, clock_z + 0.088, "copper_trim", 1.0)
                b.add_box(na - (0.015 if sgn < 0 else 0.0), nb + (0.015 if sgn > 0 else 0.0), cy + u_c0, cy + u_c1, clock_z - 0.102, clock_z + 0.102, "copper_sheet", 1.0)

        #    - 12 o'clock trapezoidal fluted dark-bronze keystone bridging bezel (+22.90m) into arch soffit (+23.33m)
        ks_pts = [(-0.15, clock_z + 0.74), (0.15, clock_z + 0.74), (0.24, clock_z + 1.18), (-0.24, clock_z + 1.18)]
        add_facade_prism(ks_pts, a_ax, tab_n0, base_c + sgn * (wall_clk + 0.16), "copper_sheet", 1.0)
        for kx in (-0.075, 0.075):
            kr_pts = [(kx - 0.022, clock_z + 0.76), (kx + 0.022, clock_z + 0.76), (kx * 1.38 + 0.022, clock_z + 1.16), (kx * 1.38 - 0.022, clock_z + 1.16)]
            add_facade_prism(kr_pts, a_ax, base_c + sgn * (wall_clk + 0.14), base_c + sgn * (wall_clk + 0.18), "copper_trim", 1.0)

        #    - LOW WIDE STEPPED/CONCAVE 6 o'clock apron cradle (+20.96 .. +21.40m, squat 42cm tall & wide ±1.08m!)
        step_n0, step_n1 = sorted((tab_n0, base_c + sgn * (wall_clk + 0.17)))
        if a_ax == "Y":
            b.add_box(cx - 1.08, cx + 1.08, step_n0, step_n1, 20.96, 21.04, "copper_trim", 1.0)
            b.add_box(cx - 0.99, cx + 0.99, step_n0, step_n1, 21.04, 21.11, "copper_sheet", 1.0)
        else:
            b.add_box(step_n0, step_n1, cy - 1.08, cy + 1.08, 20.96, 21.04, "copper_trim", 1.0)
            b.add_box(step_n0, step_n1, cy - 0.99, cy + 0.99, 21.04, 21.11, "copper_sheet", 1.0)
        apron_pts = [(-0.98, 21.09), (0.98, 21.09), (0.98, 21.13)]
        for ka in range(1, 9):
            t = ka / 8.0
            u_r = 0.60 + 0.38 * ((1.0 - t) ** 1.9)
            z_r = 21.13 + 0.28 * t
            apron_pts.append((u_r, z_r))
        for ka in range(8, -1, -1):
            t = ka / 8.0
            u_l = -(0.60 + 0.38 * ((1.0 - t) ** 1.9))
            z_l = 21.13 + 0.28 * t
            apron_pts.append((u_l, z_l))
        add_facade_prism(apron_pts, a_ax, tab_n0, base_c + sgn * (wall_clk + 0.14), "copper_sheet", 1.0)
        rib_pts = [(-0.12, 20.96), (0.12, 20.96), (0.10, 21.35), (-0.10, 21.35)]
        add_facade_prism(rib_pts, a_ax, tab_n0, base_c + sgn * (wall_clk + 0.17), "copper_trim", 1.0)

        # 3) Full 360-degree sleek dark-bronze circular bezel (dial Ø1.30m / bezel Ø1.60m -> crisp 15cm molded rim!)
        def add_full_ring(r_in_ring, r_out_ring, n_mid, thickness, mk, segs=36):
            mi_r = b._get_mat_index(mk)
            hd = thickness * 0.5
            r_faces = []
            for irg in range(segs):
                a0 = (2.0 * math.pi * irg) / segs
                a1 = (2.0 * math.pi * (irg + 1)) / segs
                pts2 = [
                    (math.cos(a0) * r_in_ring, clock_z + math.sin(a0) * r_in_ring),
                    (math.cos(a0) * r_out_ring, clock_z + math.sin(a0) * r_out_ring),
                    (math.cos(a1) * r_out_ring, clock_z + math.sin(a1) * r_out_ring),
                    (math.cos(a1) * r_in_ring, clock_z + math.sin(a1) * r_in_ring),
                ]
                if a_ax == "Y":
                    fv = [b.bm.verts.new((cx + h, n_mid - hd, z)) for (h, z) in pts2]
                    bv = [b.bm.verts.new((cx + h, n_mid + hd, z)) for (h, z) in pts2]
                else:
                    fv = [b.bm.verts.new((n_mid - hd, cy + h, z)) for (h, z) in pts2]
                    bv = [b.bm.verts.new((n_mid + hd, cy + h, z)) for (h, z) in pts2]
                for vs in ((fv[0], fv[1], fv[2], fv[3]), (bv[3], bv[2], bv[1], bv[0]),
                           (fv[0], fv[3], bv[3], bv[0]), (fv[1], bv[1], bv[2], fv[2])):
                    try:
                        f = b.bm.faces.new(vs)
                        f.material_index = mi_r
                        r_faces.append(f)
                    except ValueError:
                        pass
            bmesh.ops.recalc_face_normals(b.bm, faces=r_faces)
            b._apply_box_uv(r_faces, tile_m=1.0)

        add_full_ring(dial_r, bezel_r, base_c + sgn * (wall_clk + 0.06), 0.16, "copper_sheet", 36)
        add_full_ring(dial_r + 0.03, bezel_r - 0.04, base_c + sgn * (wall_clk + 0.13), 0.06, "copper_trim", 36)
        add_full_ring(dial_r, dial_r + 0.035, base_c + sgn * (wall_clk + 0.15), 0.05, "copper_trim", 36)

        # 4) Circular white Roman-numeral clock dial face
        b.add_oriented_disc_uv(d_ctr, u_ax, v_ax, dial_r + 0.01, 36, "clock_face")

        # 5) ALL-DARK-BRONZE Semicircular Arched Pediment Eave (springing at +22.64m, crown +23.71m matching scan +23.72m!)
        def add_partial_arch(acx, acy, z_ctr, r_in_a, r_out_a, depth_a, axis_a, mk_a, deg0=18.0, deg1=162.0, segs_a=28):
            mi_a = b._get_mat_index(mk_a)
            hd_a = depth_a * 0.5
            a_faces = []
            rad0, rad1 = math.radians(deg0), math.radians(deg1)
            for ia in range(segs_a):
                a0 = rad0 + (rad1 - rad0) * (ia / segs_a)
                a1 = rad0 + (rad1 - rad0) * ((ia + 1) / segs_a)
                pts2 = [
                    (math.cos(a0) * r_in_a, z_ctr + math.sin(a0) * r_in_a),
                    (math.cos(a0) * r_out_a, z_ctr + math.sin(a0) * r_out_a),
                    (math.cos(a1) * r_out_a, z_ctr + math.sin(a1) * r_out_a),
                    (math.cos(a1) * r_in_a, z_ctr + math.sin(a1) * r_in_a),
                ]
                if axis_a == "Y":
                    fv = [b.bm.verts.new((acx + h, acy - hd_a, z)) for (h, z) in pts2]
                    bv = [b.bm.verts.new((acx + h, acy + hd_a, z)) for (h, z) in pts2]
                else:
                    fv = [b.bm.verts.new((acx - hd_a, acy + h, z)) for (h, z) in pts2]
                    bv = [b.bm.verts.new((acx + hd_a, acy + h, z)) for (h, z) in pts2]
                for vs in ((fv[0], fv[1], fv[2], fv[3]), (bv[3], bv[2], bv[1], bv[0]),
                           (fv[0], fv[3], bv[3], bv[0]), (fv[1], bv[1], bv[2], fv[2]),
                           (fv[0], bv[0], bv[1], fv[1]), (fv[3], fv[2], bv[2], bv[3])):
                    try:
                        f = b.bm.faces.new(vs)
                        f.material_index = mi_a
                        a_faces.append(f)
                    except ValueError:
                        pass
            bmesh.ops.recalc_face_normals(b.bm, faces=a_faces)
            b._apply_box_uv(a_faces, tile_m=1.2)

        arch_in_ctr = (cx, cy + sgn * 1.72) if a_ax == "Y" else (cx + sgn * 1.72, cy)
        arch_out_ctr = (cx, cy + sgn * 1.78) if a_ax == "Y" else (cx + sgn * 1.78, cy)
        add_partial_arch(arch_in_ctr[0], arch_in_ctr[1], clock_z, 1.14, 1.32, 0.42, a_ax, "copper_sheet", 20.0, 160.0, 28)
        add_partial_arch(arch_out_ctr[0], arch_out_ctr[1], clock_z, 1.31, 1.56, 0.66, a_ax, "copper_trim", 18.0, 162.0, 28)

        #    - Horizontal dark-bronze return wings at arch springing (+22.64..+22.96m) joining 45° corner cornices cleanly!
        for su in (-1, 1):
            uw0, uw1 = sorted((su * 1.18, su * 2.15))
            if a_ax == "Y":
                n0w, n1w = sorted((cy + sgn * 1.54, cy + sgn * 2.08))
                b.add_box(cx + uw0, cx + uw1, n0w, n1w, 22.64, 22.88, "copper_trim", 1.2)
                b.add_box(cx + uw0, cx + uw1, n0w, n1w, 22.88, 22.96, "copper_deck_black", 1.2)
            else:
                n0w, n1w = sorted((cx + sgn * 1.54, cx + sgn * 2.08))
                b.add_box(n0w, n1w, cy + uw0, cy + uw1, 22.64, 22.88, "copper_trim", 1.2)
                b.add_box(n0w, n1w, cy + uw0, cy + uw1, 22.88, 22.96, "copper_deck_black", 1.2)

    # ------------------------------------------------------------------
    # TIER 5: Concave Copper Skirt, Real-Width 5-Bay Square Pedestal,
    #         EXACT-SCAN LOW FLAT-CROWNED 12-FACETED DOME (+25.62..+26.98m), Knob Collar & 3-Prong Spire (+29.719m)
    # ------------------------------------------------------------------
    def add_square_frustum(z0, z1, hw0, hw1, mat_key, tile_m=1.4):
        v_bot = [
            b.bm.verts.new((cx - hw0, cy - hw0, z0)),
            b.bm.verts.new((cx + hw0, cy - hw0, z0)),
            b.bm.verts.new((cx + hw0, cy + hw0, z0)),
            b.bm.verts.new((cx - hw0, cy + hw0, z0)),
        ]
        v_top = [
            b.bm.verts.new((cx - hw1, cy - hw1, z1)),
            b.bm.verts.new((cx + hw1, cy - hw1, z1)),
            b.bm.verts.new((cx + hw1, cy + hw1, z1)),
            b.bm.verts.new((cx - hw1, cy + hw1, z1)),
        ]
        mi_f = b._get_mat_index(mat_key)
        f_list = []
        for i in range(4):
            j = (i + 1) % 4
            try:
                f = b.bm.faces.new((v_bot[i], v_bot[j], v_top[j], v_top[i]))
                f.material_index = mi_f
                f_list.append(f)
            except ValueError:
                pass
        for cap in (list(reversed(v_bot)), v_top):
            try:
                fc = b.bm.faces.new(cap)
                fc.material_index = mi_f
                f_list.append(fc)
            except ValueError:
                pass
        b._apply_box_uv(f_list, tile_m=tile_m)

    # 1. Concave flared 4-sided DARK GREY-GREEN copper transition roof skirt strictly BEHIND the ±1.72m white arch tympanum!
    skirt_steps = [
        (22.96, 1.62),
        (23.16, 1.56),
        (23.36, 1.50),
        (23.56, 1.44),
        (23.74, 1.40),
        (23.90, 1.38),
    ]
    for k in range(len(skirt_steps) - 1):
        za, hwa = skirt_steps[k]
        zb, hwb = skirt_steps[k + 1]
        add_square_frustum(za, zb, hwa, hwb, "copper_skirt_green", 1.4)

    # Low smooth dark grey-green corner roof cheek hidden cleanly behind the 45° finials
    for k_corner in range(4):
        ang_c = math.radians(45.0 + 90.0 * k_corner)
        add_rot_box(1.50, 2.66, -0.34, 0.34, 22.94, 23.16, ang_c, "copper_skirt_green", 1.2)

    # 2. Square Pedestal Base Molding (GL+23.90 .. +24.30m, scan max width = 3.00m -> ±1.50m at GL+24.14m!)
    add_square_frustum(23.90, 24.00, 1.38, 1.46, "copper_sheet", 1.2)
    add_square_frustum(24.00, 24.14, 1.46, 1.50, "copper_trim", 1.2)
    add_square_frustum(24.14, 24.22, 1.50, 1.42, "copper_trim", 1.2)
    add_square_frustum(24.22, 24.30, 1.42, 1.19, "copper_sheet", 1.2)

    # 3. Real-Width Square 5-Bay Pedestal Body (GL+24.30 .. +25.12m, height 0.82m, scan outer ±1.188m, recessed ±1.055m!)
    ped_neck_hw = 1.148
    ped_max_hw = 1.188
    ped_rec_hw = 1.055

    b.add_box(cx - ped_rec_hw, cx + ped_rec_hw, cy - ped_rec_hw, cy + ped_rec_hw, 24.30, 25.12, "copper_sheet", 1.4)
    b.add_box(cx - ped_rec_hw - 0.008, cx + ped_rec_hw + 0.008, cy - ped_rec_hw - 0.008, cy + ped_rec_hw + 0.008, 24.705, 24.715, "copper_trim", 1.0)
    b.add_box(cx - ped_neck_hw, cx + ped_neck_hw, cy - ped_neck_hw, cy + ped_neck_hw, 24.30, 24.38, "copper_trim", 1.2)
    b.add_box(cx - ped_neck_hw, cx + ped_neck_hw, cy - ped_neck_hw, cy + ped_neck_hw, 25.04, 25.12, "copper_trim", 1.2)

    mi_cs = b._get_mat_index("copper_sheet")
    mi_ct = b._get_mat_index("copper_trim")
    mi_dp = b._get_mat_index("copper_dome_patina")
    pier_bays = [
        (-1.148, -0.720, 0.038, 0.034),
        (-0.214, +0.214, 0.034, 0.034),
        (+0.720, +1.148, 0.034, 0.038),
    ]
    nz_p, nu_p = 12, 8
    z_p0, z_p1 = 24.38, 25.04
    for f_axis, f_sgn in (("Y", -1), ("Y", 1), ("X", -1), ("X", 1)):
        for (u0_n, u1_n, bulge_l, bulge_r) in pier_bays:
            grid_v = []
            for iz in range(nz_p + 1):
                tz = iz / nz_p
                zz = z_p0 + (z_p1 - z_p0) * tz
                bz = math.sin(math.pi * tz)
                u_left = u0_n - bulge_l * bz
                u_right = u1_n + bulge_r * bz
                pts_row = [(u_left, ped_rec_hw - 0.01)]
                for iu in range(nu_p + 1):
                    tu = iu / nu_p
                    uu = u_left + (u_right - u_left) * tu
                    bu = math.sin(math.pi * tu) ** 0.62
                    dd = 1.120 + 0.025 * bz + (ped_max_hw - 1.145) * bu * (0.38 + 0.62 * bz)
                    pts_row.append((uu, dd))
                pts_row.append((u_right, ped_rec_hw - 0.01))
                row_v = []
                for (uu, dd) in pts_row:
                    vx, vy = (cx + uu, cy + f_sgn * dd) if f_axis == "Y" else (cx + f_sgn * dd, cy + uu)
                    row_v.append(b.bm.verts.new((vx, vy, zz)))
                grid_v.append(row_v)
            ncols = len(grid_v[0])
            p_faces = []
            for iz in range(nz_p):
                for ic in range(ncols - 1):
                    v00, v01 = grid_v[iz][ic], grid_v[iz][ic + 1]
                    v10, v11 = grid_v[iz + 1][ic], grid_v[iz + 1][ic + 1]
                    quad = (v00, v01, v11, v10) if (f_axis == "Y" and f_sgn < 0) or (f_axis == "X" and f_sgn > 0) else (v01, v00, v10, v11)
                    try:
                        fq = b.bm.faces.new(quad)
                        fq.material_index = mi_cs
                        fq.smooth = (0 < ic < ncols - 2)
                        p_faces.append(fq)
                    except ValueError:
                        pass
            bmesh.ops.recalc_face_normals(b.bm, faces=p_faces)
            b._apply_box_uv(p_faces, tile_m=1.0)

    # 4. Real-Width Square Pedestal Upper Cornice & Sloped Hipped Top Cap (GL+25.12 .. +25.56m, scan exact ±1.404m -> ±1.11m!)
    add_square_frustum(25.12, 25.20, 1.175, 1.240, "copper_sheet", 1.2)
    add_square_frustum(25.20, 25.30, 1.240, 1.335, "copper_trim", 1.2)
    add_square_frustum(25.30, 25.39, 1.335, 1.404, "copper_trim", 1.2)
    add_square_frustum(25.39, 25.44, 1.404, 1.404, "copper_trim", 1.2)
    # Sloped dark hipped pedestal cap directly matching 05_dome.png LEFT & scan!
    add_square_frustum(25.44, 25.50, 1.404, 1.235, "copper_deck_black", 1.2)
    add_square_frustum(25.50, 25.56, 1.235, 1.110, "copper_deck_black", 1.2)

    # 5. EXACT-SCAN LOW FLAT-CROWNED 12-FACETED STANDING-SEAM COPPER DOME (GL+25.56 .. +26.91m, height 1.35m!)
    #    Low broad squat dome silhouette matching BOTH 05_dome.png LEFT & HS248 scan profile!
    n_sides = 12
    rot_dome = math.pi / 12.0  # 15 deg so flat panels face E/N/W/S and standing-seam ribs lie at 15°, 45°, 75°...
    inv_cos15 = 1.0 / math.cos(math.pi / 12.0)

    dome_rings_flat = [
        (1.110, 25.56),
        (1.162, 25.62),
        (1.210, 25.68),
        (1.255, 25.74),
        (1.292, 25.80),
        (1.318, 25.86),
        (1.332, 25.92),
        (1.336, 26.00),  # Low wide belly (flat span 2.672m, rib-to-rib 2.766m!)
        (1.334, 26.08),
        (1.324, 26.16),
        (1.304, 26.24),
        (1.272, 26.32),
        (1.224, 26.40),
        (1.160, 26.48),
        (1.076, 26.56),
        (0.972, 26.64),
        (0.842, 26.70),
        (0.695, 26.76),
        (0.530, 26.81),
        (0.370, 26.85),
        (0.245, 26.88),
        (0.178, 26.91),  # Broad flat low cupola crown matching 05_dome.png LEFT!
    ]

    # Build 12 independent flat-faceted copper panels (unshared meridian vertices for crisp polygonal facet shading!)
    dome_faces = []
    for si in range(n_sides):
        a0 = rot_dome + (2.0 * math.pi * si) / n_sides
        a1 = rot_dome + (2.0 * math.pi * (si + 1)) / n_sides
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        col_v0, col_v1 = [], []
        for (rf, zz) in dome_rings_flat:
            rv = rf * inv_cos15
            col_v0.append(b.bm.verts.new((cx + c0 * rv, cy + s0 * rv, zz)))
            col_v1.append(b.bm.verts.new((cx + c1 * rv, cy + s1 * rv, zz)))
        for ir in range(len(dome_rings_flat) - 1):
            try:
                fd = b.bm.faces.new((col_v0[ir], col_v1[ir], col_v1[ir + 1], col_v0[ir + 1]))
                fd.material_index = mi_dp
                fd.smooth = False
                dome_faces.append(fd)
            except ValueError:
                pass

        # Raised standing-seam rib along meridian a0 (15°, 45°, 75°, ..., 345°!)
        tv_x, tv_y = -s0, c0
        rib_rings = []
        for (rf, zz) in dome_rings_flat:
            rv_in = rf * inv_cos15 - 0.004
            rv_out = rf * inv_cos15 + 0.017
            hw_r = 0.012
            p_il = b.bm.verts.new((cx + c0 * rv_in - tv_x * hw_r, cy + s0 * rv_in - tv_y * hw_r, zz))
            p_ir = b.bm.verts.new((cx + c0 * rv_in + tv_x * hw_r, cy + s0 * rv_in + tv_y * hw_r, zz))
            p_or = b.bm.verts.new((cx + c0 * rv_out + tv_x * (hw_r * 0.65), cy + s0 * rv_out + tv_y * (hw_r * 0.65), zz))
            p_ol = b.bm.verts.new((cx + c0 * rv_out - tv_x * (hw_r * 0.65), cy + s0 * rv_out - tv_y * (hw_r * 0.65), zz))
            rib_rings.append((p_il, p_ir, p_or, p_ol))
        for ir in range(len(rib_rings) - 1):
            rA, rB = rib_rings[ir], rib_rings[ir + 1]
            for e0, e1 in ((1, 2), (2, 3), (3, 0)):
                try:
                    fr = b.bm.faces.new((rA[e0], rA[e1], rB[e1], rB[e0]))
                    fr.material_index = mi_ct
                    fr.smooth = False
                    dome_faces.append(fr)
                except ValueError:
                    pass

    # Subtle horizontal copper-sheet overlap seam ring encircling the 12-sided dome at GL+26.18m
    rf_seam = 1.320 * inv_cos15 + 0.008
    b.add_cylinder(cx, cy, 26.170, 26.198, rf_seam, rf_seam, n_sides, "copper_trim", smooth=False, rot_z=rot_dome)
    bmesh.ops.recalc_face_normals(b.bm, faces=dome_faces)
    b._apply_box_uv(dome_faces, tile_m=1.6)

    # 6. Compact Stepped Dome Finial Knob/Collar: GL+26.90 .. +27.14m (exact photo knob silhouette, NO sphere!)
    neck_profile = [
        (0.185, 0.000),  # +26.90m
        (0.140, 0.045),
        (0.128, 0.080),
        (0.128, 0.125),
        (0.088, 0.155),
        (0.070, 0.195),
        (0.046, 0.240),  # +27.14m
    ]
    b.add_lathe(cx, cy, 26.90, neck_profile, segs=16, mat_key="copper_trim", smooth=True, tile_m=0.8)

    # 7. Dark Lightning Rod Spire: GL+27.14 .. +29.360m (calibrated directly to user_tower_photo y=10px [29.36m],
    #    daehan_2025.jpg [29.34m], and real dome crown 26.98m + A-106 rod length 2.36m = 29.34m; NO crossbar, NO sphere!)
    b.add_cylinder(cx, cy, 27.140, 27.380, 0.044, 0.036, 12, "copper_deck_black", smooth=True)
    b.add_cylinder(cx, cy, 27.380, 28.320, 0.036, 0.025, 12, "copper_deck_black", smooth=True)
    b.add_cylinder(cx, cy, 28.320, 29.360, 0.023, 0.011, 10, "copper_deck_black", smooth=True)

    # 3-Pronged Lightning Arrestor Fork right at spire tip (+29.14..+29.350m, visible in user_tower_photo & daehan_2025!)
    fork_z0, fork_z1, fork_r_spread = 29.140, 29.348, 0.110
    for prong_i in range(3):
        pang = (2.0 * math.pi * prong_i) / 3.0 + math.pi / 6.0
        p0 = Vector((cx, cy, fork_z0))
        p1 = Vector((cx + math.cos(pang) * fork_r_spread, cy + math.sin(pang) * fork_r_spread, fork_z1))
        vec = p1 - p0
        q = Vector((0, 0, 1)).rotation_difference(vec.normalized())
        res_p = bmesh.ops.create_cone(
            b.bm, cap_ends=True, cap_tris=False, segments=8,
            radius1=0.009, radius2=0.003, depth=vec.length,
            matrix=Matrix.Translation((p0 + p1) * 0.5) @ q.to_matrix().to_4x4(),
        )
        faces_p = list({f for v in res_p["verts"] for f in v.link_faces})
        for f in faces_p:
            f.material_index = mi_ct
            f.smooth = True
        b._apply_box_uv(faces_p, tile_m=0.5)

    return b.build_object(col, parent=root)


# ---------------------------------------------------------------------------
# 6. Studio Daylight Lighting, Inspection Cameras, Export & Renders
# ---------------------------------------------------------------------------
def setup_studio_and_cameras(col):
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

    # Clear bright daylight sky world (balanced exposure for true brick/granite/copper tones)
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

    # Balanced afternoon Sun key light (illuminates South & West/East facades with crisp shadows)
    sun_data = bpy.data.lights.new("KeySun", type="SUN")
    sun_data.energy = 2.0
    sun_data.angle = math.radians(1.5)
    sun_obj = bpy.data.objects.new("KeySun", sun_data)
    sun_obj.rotation_euler = (math.radians(48), math.radians(12), math.radians(-38))
    col.objects.link(sun_obj)

    # Subtle architectural ground context apron (for Blender renders ONLY, excluded from GLB export!)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=90.0)
    gmesh = bpy.data.meshes.new("StudioGround_Mesh")
    bm.to_mesh(gmesh)
    bm.free()
    gmat = make_pbr_mat("Mat_StudioGround", base_color=(0.58, 0.56, 0.52, 1.0), roughness=0.92)
    gmesh.materials.append(gmat)
    gobj = bpy.data.objects.new("StudioGround", gmesh)
    gobj.location = (0.9, 4.65, -0.02)
    col.objects.link(gobj)

    def make_cam(name, loc, target, lens=35.0):
        cdata = bpy.data.cameras.new(name)
        cdata.lens = lens
        cdata.clip_end = 1000.0
        cobj = bpy.data.objects.new(name, cdata)
        cobj.location = Vector(loc)
        direction = Vector(target) - Vector(loc)
        cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        col.objects.link(cobj)
        return cobj

    # World center of building is around (+0.9, +4.65); frame full spire (GL+29.72m) with sky margin!
    cams = {
        "daehan_hero": make_cam("Cam_South34_Hero", (-30.0, -40.0, 10.0), (1.0, 1.0, 13.5), lens=30.0),
        "daehan_front": make_cam("Cam_SouthFront_Elev", (0.9, -58.0, 13.5), (0.9, 0.0, 14.2), lens=36.0),
        "daehan_tower": make_cam("Cam_ClockTower_Close", (-14.0, -24.0, 19.5), (0.9, 0.2, 22.8), lens=44.0),
        "daehan_rear": make_cam("Cam_NorthEast_Rear", (38.0, 44.0, 18.0), (1.0, 4.0, 12.5), lens=32.0),
    }
    scene.camera = cams["daehan_hero"]
    return cams


def export_glb(root, building_objs):
    import sys as _sys
    _bdir = os.path.dirname(os.path.abspath(__file__))
    if _bdir not in _sys.path:
        _sys.path.insert(0, _bdir)
    from arch_lib import guard_master_model_write
    guard_master_model_write(model_id="daehan_main", target_path=GLB_OUT)
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for o in building_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root

    bpy.ops.export_scene.gltf(
        filepath=GLB_OUT,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_texcoords=True,
        export_normals=True,
    )


def build_all(render_previews=True):
    clear_scene()
    mats = build_materials()

    col_root = ensure_collection("Daehan_Uiwon_Main_1908")
    col_plinth = ensure_collection("01_Plinth_Foundation", col_root)
    col_walls = ensure_collection("02_Main_Walls_Windows", col_root)
    col_porch = ensure_collection("03_Porte_Cochere", col_root)
    col_roofs = ensure_collection("04_Roofs_Ventilators", col_root)
    col_tower = ensure_collection("05_Clock_Tower", col_root)
    col_studio = ensure_collection("06_Studio_Cameras_Lights")

    # Root empty aligned precisely with OSM polygon w614138825 in viewer/data/buildings.json
    root = bpy.data.objects.new("DaehanMain_Root", None)
    root.empty_display_type = "ARROWS"
    root.empty_display_size = 2.0
    root.location = (0.90, 4.65, 0.0)
    root.rotation_euler = (0.0, 0.0, 0.0079)
    col_root.objects.link(root)

    objs = [
        build_plinth_and_foundation(mats, col_plinth, root),
        build_main_walls_and_windows(mats, col_walls, root),
        build_porte_cochere(mats, col_porch, root),
        build_roofs_parapets_and_ventilators(mats, col_roofs, root),
        build_clock_tower(mats, col_tower, root),
    ]

    cams = setup_studio_and_cameras(col_studio)
    bpy.context.view_layer.update()

    # Save master .blend
    import sys as _sys
    _bdir = os.path.dirname(os.path.abspath(__file__))
    if _bdir not in _sys.path:
        _sys.path.insert(0, _bdir)
    from arch_lib import guard_master_model_write
    guard_master_model_write(model_id="daehan_main", target_path=BLEND_OUT)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)

    # Export clean glTF 2.0 (.glb) for Three.js viewer
    export_glb(root, objs)

    # Render multi-angle visual QA previews
    rendered_paths = {}
    if render_previews:
        scene = bpy.context.scene
        for key, cam in cams.items():
            scene.camera = cam
            out_png = os.path.join(RENDER_DIR, f"{key}.png")
            scene.render.filepath = out_png
            bpy.ops.render.render(write_still=True)
            rendered_paths[key] = out_png
        scene.camera = cams["daehan_hero"]

    total_verts = sum(len(o.data.vertices) for o in objs)
    total_polys = sum(len(o.data.polygons) for o in objs)
    glb_kb = os.path.getsize(GLB_OUT) // 1024 if os.path.exists(GLB_OUT) else 0
    return {
        "blend_file": BLEND_OUT,
        "glb_file": GLB_OUT,
        "glb_size_kb": glb_kb,
        "objects": [o.name for o in objs],
        "total_verts": total_verts,
        "total_polys": total_polys,
        "renders": rendered_paths,
    }


if __name__ == "__main__":
    info = build_all(render_previews=True)
    print("BUILD_OK:", info)
