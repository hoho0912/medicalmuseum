#!/usr/bin/env python3
"""2기 전기(1910~1920) 추정 민가 일괄 제작 — viewer/data/houses_1913.json → context_pack_e2_XX.glb

집 하나는 몸채·날개 직사각형(wings)마다 기단·벽·지붕을 쌓은 덩어리다(추정 매스).
- 초가: 흙벽, 짚 지붕(우진각), 기단 낮음
- 기와집: 회벽, 기와 지붕(우진각), 돌 기단
- 일본식 집: 흰 벽, 기와 지붕(우진각), 처마 높음
치수·색의 근거: out/era2_fix_20261218/house_refs_report.md 표2(국립중앙박물관 유리건판 7352(1925)·엽서 40105에서 센 값과 「추정」 값).
이 스크립트는 2026-12-18 처음 묶음을 만들 때 쓴 것이다. 지금 민가의 원본은 blender/context_pack_e2_00.blend 이고(blender/master_models.json),
고칠 때는 블렌더 작업 공통 기준 9-1절대로 그 원본 파일을 블렌더 앱에서 열어 고친 뒤 scripts/blend_export.py 로 내보낸다.
이 스크립트를 다시 돌려 민가를 처음부터 다시 만들지 않는다.

실행:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python blender/build_houses_1913.py
"""
import json
import math
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "out", "candidates", "houses_1913")  # 뷰어 밖 후보 — 판정을 통과한 뒤 model_swap.py install 로 넣는다
HOUSES = os.path.join(BASE_DIR, "viewer", "data", "houses_1913.json")
N_CHUNKS = 1  # 판정 프로그램이 후보 하나만 바꿔 넣으므로 한 묶음으로 둔다


def srgb_to_lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h):
    h = h.lstrip("#")
    return tuple(srgb_to_lin(int(h[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)


def add_thatch_roof(b, x0, x1, y0, y1, z_eave, z_ridge, mat, overhang=0.55):
    """초가 지붕: 모서리가 둥글고 두툼한 짚 지붕. 처마 끝은 두껍게 처지고, 위로 갈수록 둥글게 좁아져
    용마루 줄 없이 둥근 마루로 끝난다. 모양의 근거는 out/houses_1913/refs/gp7352_마을_x1980-2960_y1120-1420.png
    (국립중앙박물관 유리건판 7352, 1925)에 찍힌 초가다 — house_refs_report.md 표1 「초가 지붕은 우진각처럼 사방으로 둥글게 덮였다」."""
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    hw, hd = (x1 - x0) * 0.5 + overhang, (y1 - y0) * 0.5 + overhang
    long_x = hw >= hd
    a, c = (hw, hd) if long_x else (hd, hw)        # a: 긴 쪽 반 길이, c: 짧은 쪽 반 길이
    H = z_ridge - z_eave
    lip = 0.22                                       # 처마 끝 짚 두께
    N = 8                                            # 모서리 하나를 나누는 수

    def ring(ea, ec, z):
        r = min(ea, ec) * 0.55                       # 둥근 모서리 반지름
        pts = []
        for qx, qy, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
            ox, oy = qx * (ea - r), qy * (ec - r)
            for k in range(N + 1):
                t = math.radians(a0 + 90.0 * k / N)
                u, v = ox + r * math.cos(t), oy + r * math.sin(t)
                pts.append((cx + u, cy + v, z) if long_x else (cx - v, cy + u, z))
        return pts

    # 아래에서 위로: 처마 밑 → 처마 끝(가장 넓은 곳) → 둥글게 좁아지는 층 → 마루
    rings = [ring(a - 0.10, c - 0.10, z_eave - lip), ring(a, c, z_eave - lip * 0.35), ring(a - 0.03, c - 0.03, z_eave + 0.04)]
    K = 7
    for k in range(1, K + 1):
        th = (math.pi / 2) * k / K
        ins = c * 0.97 * (0.35 * (1 - math.cos(th)) + 0.65 * k / K)   # 짧은 쪽으로 들어간 거리
        z = z_eave + 0.04 + (H - 0.04) * (0.4 * math.sin(th) + 0.6 * k / K)
        rings.append(ring(max(a - ins, 0.12), max(c - ins, 0.03), z))
    M = len(rings[0])
    for lo, hi in zip(rings, rings[1:]):
        for i in range(M):
            j = (i + 1) % M
            b.add_quad_uv(lo[i], lo[j], hi[j], hi[i], mat, (i / M * 6, lo[i][2]), (j / M * 6 if j else 6, lo[i][2]),
                          (j / M * 6 if j else 6, hi[i][2]), (i / M * 6, hi[i][2]))
    top, bot = rings[-1], rings[0]
    ct = (cx, cy, top[0][2] + 0.02)
    cb = (cx, cy, bot[0][2])
    for i in range(M):
        j = (i + 1) % M
        b.add_tri_uv(top[i], top[j], ct, mat)
        b.add_tri_uv(bot[j], bot[i], cb, mat)


def add_gable_roof(b, x0, x1, y0, y1, z_eave, z_ridge, mat_roof, mat_ridge, mat_wall, overhang=0.8, curved=True):
    """맞배 지붕. curved=True 는 한식 기와집(지붕면이 아래로 휘고 처마와 용마루의 양 끝이 올라감, 용마루에 흰 줄),
    curved=False 는 일본식 집(곧은 박공 지붕). 모양의 근거는 out/houses_1913/refs/참고그림_모델_나란히_20261218.png 에 붙인
    국립중앙박물관 유리건판 7352(1925)의 한식 기와집과 2층 일본식 집이다."""
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    long_x = (x1 - x0) >= (y1 - y0)
    aw, cw = ((x1 - x0) * 0.5, (y1 - y0) * 0.5) if long_x else ((y1 - y0) * 0.5, (x1 - x0) * 0.5)   # 벽의 반 길이
    a, c = aw + overhang * 0.6, cw + overhang          # 지붕의 반 길이(박공 쪽은 덜 나옴)
    H = z_ridge - z_eave
    NU, NV = (10, 5) if curved else (1, 1)

    def P(u, v, dz=0.0):
        return (cx + u, cy + v, dz) if long_x else (cx - v, cy + u, dz)

    def z(u, v):
        t = abs(v) / c                               # 0 용마루, 1 처마
        zz = z_ridge - H * t
        if curved:
            zz -= 0.16 * H * 4 * t * (1 - t)         # 지붕면이 아래로 휨
            zz += (0.10 + 0.28 * t) * (abs(u) / a) ** 2   # 양 끝이 올라감(처마 쪽이 더)
        return zz

    us = [-a + 2 * a * i / NU for i in range(NU + 1)]
    for sgn in (1, -1):
        vs = [sgn * c * j / NV for j in range(NV + 1)]
        for i in range(NU):
            for j in range(NV):
                q = [P(us[i], vs[j], z(us[i], vs[j])), P(us[i + 1], vs[j], z(us[i + 1], vs[j])),
                     P(us[i + 1], vs[j + 1], z(us[i + 1], vs[j + 1])), P(us[i], vs[j + 1], z(us[i], vs[j + 1]))]
                if sgn > 0:
                    q = q[::-1]
                b.add_quad_uv(q[0], q[1], q[2], q[3], mat_roof, (i / 2, j / 2), ((i + 1) / 2, j / 2), ((i + 1) / 2, (j + 1) / 2), (i / 2, (j + 1) / 2))
                # 지붕 아랫면(처마 밑에서 보임)
                b.add_quad_uv(*[(p_[0], p_[1], p_[2] - 0.12) for p_ in q[::-1]], mat_roof)
        # 박공 벽: 벽 끝에서 지붕 밑까지 메운다
        for ue in (-aw, aw):
            for j in range(NV):
                v0, v1 = vs[j], vs[j + 1]
                if abs(v0) >= cw:
                    continue
                v1 = sgn * min(abs(v1), cw)
                b.add_quad_uv(P(ue, v0, z_eave - 0.05), P(ue, v1, z_eave - 0.05), P(ue, v1, z(ue, v1) - 0.12), P(ue, v0, z(ue, v0) - 0.12), mat_wall)
    # 용마루
    for i in range(NU):
        u0, u1 = us[i], us[i + 1]
        for dv in (1, -1):
            b.add_quad_uv(P(u0, dv * 0.14, z(u0, 0) - 0.02), P(u1, dv * 0.14, z(u1, 0) - 0.02), P(u1, 0, z(u1, 0) + 0.2), P(u0, 0, z(u0, 0) + 0.2), mat_ridge)


def smooth_thatch(obj, mat_name="Mat_H13_Thatch"):
    """짚 지붕 면만 꼭짓점을 잇고 부드럽게 보이게 한다(벽과 기단은 그대로)."""
    import bmesh
    me = obj.data
    idx = [i for i, m in enumerate(me.materials) if m and m.name == mat_name]
    if not idx:
        return
    bm = bmesh.new(); bm.from_mesh(me)
    faces = [f for f in bm.faces if f.material_index in idx]
    verts = list({v for f in faces for v in f.verts})
    bmesh.ops.remove_doubles(bm, verts=verts, dist=0.0005)
    for f in bm.faces:
        if f.material_index in idx:
            f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f.material_index in idx])
    bm.to_mesh(me); bm.free()


def main():
    os.makedirs(MODELS_DIR, exist_ok=True)
    import bpy
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from arch_lib import ArchMeshBuilder, clear_scene, ensure_collection, make_pbr_mat

    clear_scene()
    col = ensure_collection("Houses1913")
    data = json.load(open(HOUSES, encoding="utf-8"))["houses"]

    mats = {
        "stone": make_pbr_mat("Mat_H13_Stone", base_color=hex_lin("#8e8a82"), roughness=0.92),
        "mud": make_pbr_mat("Mat_H13_MudWall", base_color=hex_lin("#b49a72"), roughness=0.95),
        "plaster": make_pbr_mat("Mat_H13_Plaster", base_color=hex_lin("#d9d3c4"), roughness=0.88),
        "white": make_pbr_mat("Mat_H13_WhiteWall", base_color=hex_lin("#e6e2d8"), roughness=0.85),
        "thatch": make_pbr_mat("Mat_H13_Thatch", base_color=hex_lin("#a8946a"), roughness=0.98),
        "giwa": make_pbr_mat("Mat_H13_Giwa", base_color=hex_lin("#3a3c40"), roughness=0.80),
        "wafu": make_pbr_mat("Mat_H13_WafuRoof", base_color=hex_lin("#4a4c50"), roughness=0.78),
        # 기와집 용마루: 표2 「기와 지붕은 짙은 회색이고 용마루에 흰 줄이 있다」
        "ridge_white": make_pbr_mat("Mat_H13_RidgeWhite", base_color=hex_lin("#e2ded4"), roughness=0.85),
    }
    # 워크벤치 화면(판정용 블렌더 그림)이 재질 색으로 찍히게 보기 색을 바탕색과 같게 둔다
    for m in mats.values():
        try:
            bc = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
            m.diffuse_color = (bc[0], bc[1], bc[2], 1.0)
        except Exception:
            pass
    style = {
        "choga": dict(wall="mud", roof="thatch", ridge="thatch", plinth=0.25, overhang=0.55),
        "giwa": dict(wall="plaster", roof="giwa", ridge="ridge_white", plinth=0.45, overhang=0.85),
        "wafu": dict(wall="white", roof="wafu", ridge="wafu", plinth=0.45, overhang=0.70),
    }

    objs_by_id = {}
    for h in data:
        st = style[h["kind"]]
        b = ArchMeshBuilder(h["id"] + "_Mesh", mats)
        skirt = min(-0.6, (h["minGroundY"] - h["groundY"]) - 0.5)
        # 비탈: 벽 밑이 가장 높은 모서리의 땅보다 낮지 않게 기단을 올린다(낮은 쪽은 돌 기단이 드러난다)
        lift = max(0.0, h["maxGroundY"] - h["groundY"]) + 0.05
        plinth_top = st["plinth"] + lift
        eave = h["eave"] + lift
        ridge = h["ridge"] + lift
        for cx, cz, L, D in h["wings"]:
            # 집 기준 좌표(x 오른쪽, z 앞) → 블렌더(X, Y=-z)
            x0, x1 = cx - L / 2, cx + L / 2
            y0, y1 = -cz - D / 2, -cz + D / 2
            b.add_box(x0 - 0.15, x1 + 0.15, y0 - 0.15, y1 + 0.15, skirt, plinth_top, "stone")
            b.add_box(x0, x1, y0, y1, plinth_top, eave, st["wall"])
            if h["kind"] == "choga":
                add_thatch_roof(b, x0, x1, y0, y1, eave, ridge, st["roof"], overhang=st["overhang"])
            else:
                add_gable_roof(b, x0, x1, y0, y1, eave, ridge, st["roof"], st["ridge"], st["wall"],
                               overhang=st["overhang"], curved=(h["kind"] == "giwa"))
        obj = b.build_object(col)
        obj.name = h["id"]
        if h["kind"] == "choga":
            smooth_thatch(obj)
        # 앞서 정한 방향으로 돌린 뒤 변환을 메시에 굳힌다(노드 변환은 단위)
        obj.rotation_euler = (0.0, 0.0, -h["angleRad"])
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        # 묶음 안에서는 집마다 실제 자리에 둔다(서로 겹치지 않게). 뷰어는 노드 자리를 건물 중심으로 다시 정한다
        # (viewer/js/buildings.js attachBuildingGlbToItem 의 modelClone.position.set).
        obj.location = (h["center"][0], -h["center"][1], h["groundY"])
        objs_by_id[h["id"]] = obj

    # 서쪽에서 동쪽으로 고르게 4덩이로 나눈다
    ids = sorted(objs_by_id, key=lambda i: next(h["center"][0] for h in data if h["id"] == i))
    per = math.ceil(len(ids) / N_CHUNKS)
    chunks = {}
    for k in range(N_CHUNKS):
        part = ids[k * per:(k + 1) * per]
        if not part:
            continue
        fn = f"context_pack_e2_{k:02d}.glb"
        bpy.ops.object.select_all(action="DESELECT")
        for i in part:
            objs_by_id[i].select_set(True)
        bpy.context.view_layer.objects.active = objs_by_id[part[0]]
        bpy.ops.export_scene.gltf(
            filepath=os.path.join(MODELS_DIR, fn),
            export_format="GLB",
            use_selection=True,
            export_apply=True,
            export_materials="EXPORT",
            export_texcoords=True,
            export_normals=True,
            export_draco_mesh_compression_enable=True,
            export_draco_mesh_compression_level=6,
        )
        for i in part:
            chunks[i] = fn
    with open(os.path.join(BASE_DIR, "out", "houses_1913", "pack_map.json"), "w") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=0)
    print("houses", len(objs_by_id), "chunks", sorted(set(chunks.values())))
    # 판정에 낼 블렌더 화면: 묶음마다 첫 집을 위·옆에서 찍는다(워크벤치, 재질 색)
    import mathutils
    view_dir = os.path.join(BASE_DIR, "out", "houses_1913", "blender_view")
    os.makedirs(view_dir, exist_ok=True)
    reps = sorted({fn: i for i, fn in sorted(chunks.items(), reverse=True)}.values())
    ev_ids = os.path.join(BASE_DIR, "out", "houses_1913", "evidence_ids.json")
    if os.path.exists(ev_ids):  # 판정에 낼 집들(종류·평면마다 2채)
        reps = [i for i in json.load(open(ev_ids)) if i in objs_by_id]
    sc = bpy.context.scene
    # 재질의 바탕색이 그대로 보이게 EEVEE와 해 1개, 밝은 하늘로 찍는다
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    if sc.world is None:
        sc.world = bpy.data.worlds.new("H13World")
    sc.world.color = (0.55, 0.6, 0.65)
    sun_data = bpy.data.lights.new("H13Sun", type="SUN"); sun_data.energy = 3.0
    sun = bpy.data.objects.new("H13Sun", sun_data); sc.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50), 0.0, math.radians(30))
    sc.render.resolution_x, sc.render.resolution_y = 1000, 800
    cam_data = bpy.data.cameras.new("H13Cam"); cam = bpy.data.objects.new("H13Cam", cam_data)
    sc.collection.objects.link(cam); sc.camera = cam
    for o in objs_by_id.values():
        o.hide_render = True
    for rid in reps:
        o = objs_by_id[rid]; o.hide_render = False
        r = max(o.dimensions.x, o.dimensions.y) * 1.4 + 4
        base = o.location.copy()
        for name, loc in (("top", (0.01, 0.01, r * 2.2)), ("side", (r * 1.2, -r * 1.2, r * 0.7))):
            cam.location = base + mathutils.Vector(loc)
            d = base + mathutils.Vector((0, 0, 2.0)) - cam.location
            cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(view_dir, f"{rid}_{name}.png")
            bpy.ops.render.render(write_still=True)
        o.hide_render = True
    print("blender views", reps)


if __name__ == "__main__":
    main()
