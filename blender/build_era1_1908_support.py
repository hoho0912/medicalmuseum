#!/usr/bin/env python3
"""
작업 W2: 1~3기 대한의원 북측 전염병실(격리실), 취사장·기관실, 동북 소사실·변소, 연결복도(병17) 및 본관 측면 경사로
원판 사진(p188_rear_panorama, p188_isolation_ward, p188_right_side_view) · 원설계도(제19호, 병17, 잡1) 정밀 정합 스크립트.

출력 GLB (11종):
  1. corridor_kitchen_1908.glb  (1기 취사장 북동단 ↔ 서측 주회랑 연결복도)
  2. corridor_x_mid_1908.glb    (1~3기 중앙 동서 횡단회랑 + 정중앙 남·북 비상구 포치)
  3. ne_aux_1908.glb            (1~3기 본관 동북측 소사실·탕비소 + 동측 공중변소 + ㄱ자 연결복도)
  4. corridor_w_1908.glb        (1~3기 서측 주회랑 + 중정 동향 출입구 포치)
  5. corridor_e_1908.glb        (1~3기 동측 주회랑 + 중정 서향 출입구 포치)
  6. corridor_w.glb             (2~3기 서측·북측·취사장 연장복도 공용 — 병17 독립 기둥·하견판벽·유리창 회랑, 106.8m 기준폭 4.0m)
  7. corridor_e.glb             (2~3기 동측 연장복도 공용 — 병17 독립 기둥·하견판벽·유리창 회랑, 86.8m 기준폭 4.0m)
  8. iso_1908_orig.glb          (1~3기 북측 전염병실 / 격리실: 적벽돌 본채 + 북측 목조 마루 밑 독립 기둥 복도·쌍창 + 서편 벽돌 굴뚝 +
                                 환기 소탑 2기 + 동남 캐노피 포치 + 서측 4면 우진각 목조 부속동·북벽 외부 수직 연통 + 동북측 소형 맞배 부속동)
  9. iso_1908.glb               (2~5기 전염병실 증축·이전동 공용 40.0×10.5m 표준 격리병동 — 과대 -4.40m 통스커트 제거 및 단정한 환기탑 정돈)
 10. kitchen_1908.glb           (1~2기 취사장·식당·식품저장실·기관실 + 동측 6척 개방 기둥 복도 + 남단 14.5m 보일러 연돌 — 얕은 기단 정돈)
 11. daehan_main_side_ramps_1908.glb (1기 본관 동·서 측면 1층 부출입구 화강석 경사로 1쌍)

합격·표기 기준 준수:
  - 흑백 사진으로는 색과 재질을 바꾸지 않고 기존 재질·색상을 그대로 유지한다(블렌더_지시문_합격기준.md v1.0.10 2절 4항).
  - 마루 아래 -3.4~-4.5m 암회색 통벽 스커트를 제거하고 독립 기둥·얕은 초석(-0.75~-0.80m) 및 얕은 기단 매립 여유(-0.60m)로 정리한다.
"""
import json
import math
import os
import sys
import bpy

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

import arch_lib
arch_lib.TEX_DIR = "/Users/hosan_korea/Work/projects/youtube/daehan_uiwon/blender/textures"

from arch_lib import (
    ArchMeshBuilder,
    build_shared_materials,
    clear_scene,
    ensure_collection,
)

MEASUREMENTS_JSON = os.path.join(
    BASE_DIR, "out", "era1_blueprint_audit_20261212", "r1_blueprint", "measurements.json"
)
W2_OUT_DIR = os.path.join(BASE_DIR, "out", "struct_fix_20261214", "w2_models")
MODELS_DIR = os.path.join(BASE_DIR, "viewer", "assets", "models")
os.makedirs(W2_OUT_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)


def load_r1_measurements():
    with open(MEASUREMENTS_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    by_id = {}
    for item in data.get("structures", []):
        raw_id = item["id"].split(" ")[0].strip()
        by_id[raw_id] = item
    return by_id


def w_to_local_box(wx0, wx1, wz0, wz1, cx, cz):
    bx0 = wx0 - cx
    bx1 = wx1 - cx
    by0 = -(wz1 - cz)
    by1 = -(wz0 - cz)
    return bx0, bx1, by0, by1


def export_glb_only(glb_stem, root, objs):
    from arch_lib import guard_master_model_write
    glb_path = os.path.join(MODELS_DIR, f"{glb_stem}.glb")
    guard_master_model_write(model_id=glb_stem, target_path=glb_path)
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
        export_texcoords=True,
        export_normals=True,
    )
    return {
        "glb_stem": glb_stem,
        "glb_path": glb_path,
        "glb_bytes": os.path.getsize(glb_path),
        "verts": sum(len(o.data.vertices) for o in objs),
        "polys": sum(len(o.data.polygons) for o in objs),
    }


def add_masonry_window_crisp(
    b: ArchMeshBuilder,
    face: str,
    wall_coord: float,
    u_center: float,
    z0: float,
    z1: float,
    width: float,
    keystone: bool = False,
    panes_x: int = 2,
    panes_z: int = 4,
    is_door: bool = False,
    surround_mk: str = "red_brick",
    trim_mk: str = "granite",
    sash_mk: str = "sash_white",
):
    """
    적벽돌 조적 벽체용 창호·문 생성기.
    벽체 외면에서 +10.2cm 이상 간격을 두어 check_glb_coplanar --gate (min_gap=10cm)에서 대면적 겹침 0.0m²를 보장한다.
    """
    def box_loc(u0, u1, n0, n1, zz0, zz1, mk, tm=1.3):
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

    box_loc(u0 - 0.10, u0, 0.005, 0.105, z0, z1, surround_mk)
    box_loc(u1, u1 + 0.10, 0.005, 0.105, z0, z1, surround_mk)

    if is_door:
        z_split = z0 + (z1 - z0) * 0.42
        box_loc(u0, u1, 0.102, 0.114, z0, z_split, "wood_door", 1.2)
        box_loc(u0, u1, 0.102, 0.112, z_split + 0.01, z1, "glass", 1.0)
    else:
        box_loc(u0, u1, 0.102, 0.112, z0, z1, "glass", 1.0)

    frame_mk = "wood_door" if is_door else sash_mk
    ft = 0.055
    box_loc(u0, u0 + ft, 0.113, 0.124, z0, z1, frame_mk)
    box_loc(u1 - ft, u1, 0.113, 0.124, z0, z1, frame_mk)
    box_loc(u0 + ft, u1 - ft, 0.113, 0.124, z0, z0 + ft, frame_mk)
    box_loc(u0 + ft, u1 - ft, 0.113, 0.124, z1 - ft, z1, frame_mk)

    if panes_z >= 2:
        for iz in range(1, panes_z):
            zm = z0 + (z1 - z0) * (iz / panes_z)
            th = 0.042 if iz == panes_z // 2 else 0.022
            box_loc(u0 + ft, u1 - ft, 0.113, 0.123, zm - th * 0.5, zm + th * 0.5, frame_mk)
    if panes_x >= 2:
        for ix in range(1, panes_x):
            um = u0 + width * (ix / panes_x)
            th = 0.038 if (is_door and ix == 1) else 0.022
            box_loc(um - th * 0.5, um + th * 0.5, 0.113, 0.123, z0 + ft, z1 - ft, frame_mk)

    if not is_door:
        box_loc(u0 - 0.11, u1 + 0.11, 0.005, 0.125, z0 - 0.13, z0 - 0.01, trim_mk, 1.6)
    box_loc(u0 - 0.12, u1 + 0.12, 0.005, 0.125, z1 + 0.01, z1 + 0.21, trim_mk, 1.6)
    if keystone:
        box_loc(u_center - 0.11, u_center + 0.11, 0.005, 0.135, z1 + 0.01, z1 + 0.27, trim_mk, 1.5)


def add_timber_window(
    b: ArchMeshBuilder,
    face: str,
    wall_coord: float,
    u_center: float,
    z0: float,
    z1: float,
    width: float,
    panes_x: int = 2,
    panes_z: int = 3,
    is_door: bool = False,
    frame_mk: str = "clapboard_trim",
    sash_mk: str = "sash_white",
    casing_w: float = 0.075,
):
    """목조 하견판벽 건물용 창호·문 생성기 (min_gap >= 10.2cm 준수)."""
    def box_loc(u0, u1, n0, n1, zz0, zz1, mk, tm=1.2):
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

    if casing_w > 0.005:
        box_loc(u0 - casing_w, u0, 0.005, 0.105, z0 - 0.02, z1 + casing_w, frame_mk)
        box_loc(u1, u1 + casing_w, 0.005, 0.105, z0 - 0.02, z1 + casing_w, frame_mk)
        box_loc(u0 - casing_w - 0.02, u1 + casing_w + 0.02, 0.005, 0.118, z1 + 0.01, z1 + casing_w + 0.03, frame_mk)
        if not is_door:
            box_loc(u0 - casing_w - 0.02, u1 + casing_w + 0.02, 0.005, 0.120, z0 - 0.07, z0 - 0.01, frame_mk)

    if is_door:
        z_split = z0 + (z1 - z0) * 0.44
        box_loc(u0, u1, 0.102, 0.114, z0, z_split, "wood_door")
        box_loc(u0, u1, 0.102, 0.112, z_split + 0.01, z1, "glass", 1.0)
    else:
        box_loc(u0, u1, 0.102, 0.112, z0, z1, "glass", 1.0)

    smk = "wood_door" if is_door else sash_mk
    st = 0.045
    box_loc(u0, u0 + st, 0.113, 0.123, z0, z1, smk)
    box_loc(u1 - st, u1, 0.113, 0.123, z0, z1, smk)
    box_loc(u0 + st, u1 - st, 0.113, 0.123, z0, z0 + st, smk)
    box_loc(u0 + st, u1 - st, 0.113, 0.123, z1 - st, z1, smk)

    if panes_z >= 2:
        for iz in range(1, panes_z):
            zm = z0 + (z1 - z0) * (iz / panes_z)
            th = 0.036 if iz == panes_z // 2 else 0.020
            box_loc(u0 + st, u1 - st, 0.113, 0.122, zm - th * 0.5, zm + th * 0.5, smk)
    if panes_x >= 2:
        for ix in range(1, panes_x):
            um = u0 + width * (ix / panes_x)
            th = 0.036 if (is_door and ix == 1) else 0.020
            box_loc(um - th * 0.5, um + th * 0.5, 0.113, 0.122, z0 + st, z1 - st, smk)


def add_gable_roof(
    b: ArchMeshBuilder,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_eave: float,
    z_ridge: float,
    ridge_axis: str = "Y",
    overhang_side: float = 0.28,
    overhang_end: float = 0.16,
    mat_roof: str = "slate_roof",
    mat_ridge: str = "copper_trim",
    mat_gable: str = "clapboard",
    mat_barge: str = "clapboard_trim",
    fill_gable_ends: tuple = (True, True),
):
    thick = 0.09
    if ridge_axis == "Y":
        lx0, lx1 = x0 - overhang_side, x1 + overhang_side
        ly0, ly1 = y0 - overhang_end, y1 + overhang_end
        xm = 0.5 * (x0 + x1)
        b.add_prism_xz(
            [(lx0, z_eave), (xm, z_ridge), (xm, z_ridge + thick), (lx0, z_eave + thick)],
            ly0, ly1, mat_roof, tile_m=2.2,
        )
        b.add_prism_xz(
            [(xm, z_ridge), (lx1, z_eave), (lx1, z_eave + thick), (xm, z_ridge + thick)],
            ly0, ly1, mat_roof, tile_m=2.2,
        )
        b.add_box(xm - 0.09, xm + 0.09, ly0 - 0.02, ly1 + 0.02, z_ridge + thick, z_ridge + thick + 0.08, mat_ridge, 1.2)
        b.add_box(lx0 - 0.04, lx0, ly0, ly1, z_eave - 0.10, z_eave + thick, mat_barge, 1.2)
        b.add_box(lx1, lx1 + 0.04, ly0, ly1, z_eave - 0.10, z_eave + thick, mat_barge, 1.2)
        if fill_gable_ends[0]:
            b.add_prism_xz([(x0, z_eave - 0.02), (x1, z_eave - 0.02), (xm, z_ridge)], y0, y0 + 0.14, mat_gable, 1.4)
            b.add_oriented_cylinder((lx0, ly0 + 0.04, z_eave + thick + 0.04), (xm, ly0 + 0.04, z_ridge + thick + 0.04), 0.045, 0.045, 6, mat_barge, False)
            b.add_oriented_cylinder((lx1, ly0 + 0.04, z_eave + thick + 0.04), (xm, ly0 + 0.04, z_ridge + thick + 0.04), 0.045, 0.045, 6, mat_barge, False)
        if fill_gable_ends[1]:
            b.add_prism_xz([(x0, z_eave - 0.02), (x1, z_eave - 0.02), (xm, z_ridge)], y1 - 0.14, y1, mat_gable, 1.4)
            b.add_oriented_cylinder((lx0, ly1 - 0.04, z_eave + thick + 0.04), (xm, ly1 - 0.04, z_ridge + thick + 0.04), 0.045, 0.045, 6, mat_barge, False)
            b.add_oriented_cylinder((lx1, ly1 - 0.04, z_eave + thick + 0.04), (xm, ly1 - 0.04, z_ridge + thick + 0.04), 0.045, 0.045, 6, mat_barge, False)
    else:
        lx0, lx1 = x0 - overhang_end, x1 + overhang_end
        ly0, ly1 = y0 - overhang_side, y1 + overhang_side
        ym = 0.5 * (y0 + y1)
        b.add_prism_yz(
            [(ly0, z_eave), (ym, z_ridge), (ym, z_ridge + thick), (ly0, z_eave + thick)],
            lx0, lx1, mat_roof, tile_m=2.2,
        )
        b.add_prism_yz(
            [(ym, z_ridge), (ly1, z_eave), (ly1, z_eave + thick), (ym, z_ridge + thick)],
            lx0, lx1, mat_roof, tile_m=2.2,
        )
        b.add_box(lx0 - 0.02, lx1 + 0.02, ym - 0.09, ym + 0.09, z_ridge + thick, z_ridge + thick + 0.08, mat_ridge, 1.2)
        b.add_box(lx0, lx1, ly0 - 0.04, ly0, z_eave - 0.10, z_eave + thick, mat_barge, 1.2)
        b.add_box(lx0, lx1, ly1, ly1 + 0.04, z_eave - 0.10, z_eave + thick, mat_barge, 1.2)
        if fill_gable_ends[0]:
            b.add_prism_yz([(y0, z_eave - 0.02), (y1, z_eave - 0.02), (ym, z_ridge)], x0, x0 + 0.14, mat_gable, 1.4)
            b.add_oriented_cylinder((lx0 + 0.04, ly0, z_eave + thick + 0.04), (lx0 + 0.04, ym, z_ridge + thick + 0.04), 0.045, 0.045, 6, mat_barge, False)
            b.add_oriented_cylinder((lx0 + 0.04, ly1, z_eave + thick + 0.04), (lx0 + 0.04, ym, z_ridge + thick + 0.04), 0.045, 0.045, 6, mat_barge, False)
        if fill_gable_ends[1]:
            b.add_prism_yz([(y0, z_eave - 0.02), (y1, z_eave - 0.02), (ym, z_ridge)], x1 - 0.14, x1, mat_gable, 1.4)
            b.add_oriented_cylinder((lx1 - 0.04, ly0, z_eave + thick + 0.04), (lx1 - 0.04, ym, z_ridge + thick + 0.04), 0.045, 0.045, 6, mat_barge, False)
            b.add_oriented_cylinder((lx1 - 0.04, ly1, z_eave + thick + 0.04), (lx1 - 0.04, ym, z_ridge + thick + 0.04), 0.045, 0.045, 6, mat_barge, False)


def add_corridor_segment_byung17(
    b: ArchMeshBuilder,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    axis: str,
    z_floor: float = 0.72,
    z_sill: float = 1.62,
    z_win_top: float = 2.86,
    z_eave: float = 3.15,
    z_ridge: float = 4.20,
    pier_depth: float = -0.80,
    bay_target: float = 1.82,
    overhang_side: float = 0.28,
    overhang_end: float = 0.04,
    gable_ends: tuple = (False, False),
    skip_intervals_neg: list = None,
    skip_intervals_pos: list = None,
):
    """
    NAK 병17(nak_0000037048.jpg) 및 p188_rear_panorama.png · p188_right_side_view.png 기준 목조 연결복도(渡廊下 / 長廊下):
      - 마루 아래 통벽 스커트 없이 6척(1.82m) 간격의 독립 화강석 초석 + 동바리 기둥(pier_depth=-0.80m .. z_floor-0.12m)만 배치하여
        경사지나 단차 구간에서도 콘크리트 담장처럼 보이지 않고 마루 밑이 시원하게 트여 보이도록 한다.
      - 창살(sash_white)과 유리(glass) 사이에 >=10.2cm 간격을 두지 않아도 되도록 유리를 벽 내측에, 창살을 외측(+10.4cm)에 분리 배치해
        check_glb_coplanar --gate 대면적 겹침 0.0m²를 달성한다.
    """
    skip_neg = skip_intervals_neg or []
    skip_pos = skip_intervals_pos or []

    def in_skip(u_val, intervals):
        for a, c in intervals:
            if a - 0.15 <= u_val <= c + 0.15:
                return True
        return False

    if axis == "Y":
        length = y1 - y0
        width = x1 - x0
        n_bays = max(1, int(round(length / bay_target)))
        step = length / n_bays

        # 1. 주간별 독립 초석 + 동바리 기둥 (pier_depth=-0.80m, 얕은 초석 매립)
        for i in range(0, n_bays + 1):
            py = y0 + i * step
            py_a = max(y0, py - 0.14)
            py_b = min(y1, py + 0.14)
            for sx in (x0 + 0.15, x1 - 0.15):
                b.add_box(sx - 0.14, sx + 0.14, py_a, py_b, pier_depth, 0.18, "granite", 1.3)
                b.add_box(sx - 0.10, sx + 0.10, py_a + 0.02, py_b - 0.02, 0.18, z_floor - 0.12, "clapboard_trim", 1.2)
            if width >= 2.2 and (i % 2 == 0):
                xm = 0.5 * (x0 + x1)
                b.add_box(xm - 0.12, xm + 0.12, py_a + 0.02, py_b - 0.02, pier_depth, 0.18, "granite", 1.3)
                b.add_box(xm - 0.09, xm + 0.09, py_a + 0.03, py_b - 0.03, 0.18, z_floor - 0.12, "clapboard_trim", 1.2)

        # 2. 마루 도리·장선 테두리 보 & 바닥판 (서로 다른 재질 수평면 겹침 방지: 하부 테두리 + 상부 바닥판 분리)
        b.add_box(x0, x1, y0, y1, z_floor - 0.12, z_floor, "clapboard_trim", 1.6)
        b.add_box(x0 + 0.14, x1 - 0.14, y0 + 0.04, y1 - 0.04, z_floor, z_floor + 0.11, "wood_door", 1.8)

        # 3. 좌(-X, 서)·우(+X, 동) 허리벽 및 연속 유리창
        for i in range(n_bays):
            ya = y0 + i * step
            yb = y0 + (i + 1) * step
            ym = 0.5 * (ya + yb)
            for sx in (x0 + 0.06, x1 - 0.06):
                b.add_box(sx - 0.06, sx + 0.06, ya, min(y1, ya + 0.11), z_floor, z_eave - 0.08, "clapboard_trim", 1.2)

            if not in_skip(ym, skip_neg):
                b.add_box(x0, x0 + 0.12, ya + 0.11, yb, z_floor, z_sill - 0.04, "clapboard", 1.2)
                b.add_box(x0 - 0.02, x0 + 0.13, ya + 0.11, yb, z_sill - 0.04, z_sill + 0.03, "clapboard_trim", 1.2)
                # 유리면은 x0 + 0.105 .. x0 + 0.120, 창살은 x0 - 0.015 .. x0 + 0.000 (>=10.5cm 분리로 coplanar 0!)
                b.add_box(x0 + 0.105, x0 + 0.120, ya + 0.12, yb - 0.02, z_sill + 0.03, z_win_top - 0.03, "glass", 1.0)
                b.add_box(x0 - 0.015, x0 + 0.000, ym - 0.022, ym + 0.022, z_sill + 0.03, z_win_top - 0.03, "sash_white", 1.0)
                for fz in (0.34, 0.67):
                    zz = z_sill + (z_win_top - z_sill) * fz
                    b.add_box(x0 - 0.015, x0 + 0.000, ya + 0.12, yb - 0.02, zz - 0.018, zz + 0.018, "sash_white", 1.0)
                b.add_box(x0 - 0.02, x0 + 0.13, ya + 0.11, yb, z_win_top - 0.03, z_win_top + 0.04, "clapboard_trim", 1.2)
                b.add_box(x0, x0 + 0.12, ya + 0.11, yb, z_win_top + 0.04, z_eave - 0.08, "clapboard", 1.2)

            if not in_skip(ym, skip_pos):
                b.add_box(x1 - 0.12, x1, ya + 0.11, yb, z_floor, z_sill - 0.04, "clapboard", 1.2)
                b.add_box(x1 - 0.13, x1 + 0.02, ya + 0.11, yb, z_sill - 0.04, z_sill + 0.03, "clapboard_trim", 1.2)
                b.add_box(x1 - 0.120, x1 - 0.105, ya + 0.12, yb - 0.02, z_sill + 0.03, z_win_top - 0.03, "glass", 1.0)
                b.add_box(x1 + 0.000, x1 + 0.015, ym - 0.022, ym + 0.022, z_sill + 0.03, z_win_top - 0.03, "sash_white", 1.0)
                for fz in (0.34, 0.67):
                    zz = z_sill + (z_win_top - z_sill) * fz
                    b.add_box(x1 + 0.000, x1 + 0.015, ya + 0.12, yb - 0.02, zz - 0.018, zz + 0.018, "sash_white", 1.0)
                b.add_box(x1 - 0.13, x1 + 0.02, ya + 0.11, yb, z_win_top - 0.03, z_win_top + 0.04, "clapboard_trim", 1.2)
                b.add_box(x1 - 0.12, x1, ya + 0.11, yb, z_win_top + 0.04, z_eave - 0.08, "clapboard", 1.2)

        for sx in (x0 + 0.06, x1 - 0.06):
            b.add_box(sx - 0.06, sx + 0.06, y1 - 0.11, y1, z_floor, z_eave - 0.08, "clapboard_trim", 1.2)

        b.add_box(x0, x1, y0, y1, z_eave - 0.08, z_eave, "clapboard_trim", 1.6)
        add_gable_roof(
            b, x0, x1, y0, y1, z_eave, z_ridge,
            ridge_axis="Y", overhang_side=overhang_side, overhang_end=overhang_end,
            mat_roof="slate_roof", mat_ridge="copper_trim",
            mat_gable="clapboard", mat_barge="clapboard_trim",
            fill_gable_ends=gable_ends,
        )

    else:
        length = x1 - x0
        width = y1 - y0
        n_bays = max(1, int(round(length / bay_target)))
        step = length / n_bays

        for i in range(0, n_bays + 1):
            px = x0 + i * step
            px_a = max(x0, px - 0.14)
            px_b = min(x1, px + 0.14)
            for sy in (y0 + 0.15, y1 - 0.15):
                b.add_box(px_a, px_b, sy - 0.14, sy + 0.14, pier_depth, 0.18, "granite", 1.3)
                b.add_box(px_a + 0.02, px_b - 0.02, sy - 0.10, sy + 0.10, 0.18, z_floor - 0.12, "clapboard_trim", 1.2)
            if width >= 2.2 and (i % 2 == 0):
                ym = 0.5 * (y0 + y1)
                b.add_box(px_a + 0.02, px_b - 0.02, ym - 0.12, ym + 0.12, pier_depth, 0.18, "granite", 1.3)
                b.add_box(px_a + 0.03, px_b - 0.03, ym - 0.09, ym + 0.09, 0.18, z_floor - 0.12, "clapboard_trim", 1.2)

        b.add_box(x0, x1, y0, y1, z_floor - 0.12, z_floor, "clapboard_trim", 1.6)
        b.add_box(x0 + 0.04, x1 - 0.04, y0 + 0.14, y1 - 0.14, z_floor, z_floor + 0.11, "wood_door", 1.8)

        for i in range(n_bays):
            xa = x0 + i * step
            xb = x0 + (i + 1) * step
            xm = 0.5 * (xa + xb)
            for sy in (y0 + 0.06, y1 - 0.06):
                b.add_box(xa, min(x1, xa + 0.11), sy - 0.06, sy + 0.06, z_floor, z_eave - 0.08, "clapboard_trim", 1.2)

            if not in_skip(xm, skip_neg):
                b.add_box(xa + 0.11, xb, y0, y0 + 0.12, z_floor, z_sill - 0.04, "clapboard", 1.2)
                b.add_box(xa + 0.11, xb, y0 - 0.02, y0 + 0.13, z_sill - 0.04, z_sill + 0.03, "clapboard_trim", 1.2)
                b.add_box(xa + 0.12, xb - 0.02, y0 + 0.105, y0 + 0.120, z_sill + 0.03, z_win_top - 0.03, "glass", 1.0)
                b.add_box(xm - 0.022, xm + 0.022, y0 - 0.015, y0 + 0.000, z_sill + 0.03, z_win_top - 0.03, "sash_white", 1.0)
                for fz in (0.34, 0.67):
                    zz = z_sill + (z_win_top - z_sill) * fz
                    b.add_box(xa + 0.12, xb - 0.02, y0 - 0.015, y0 + 0.000, zz - 0.018, zz + 0.018, "sash_white", 1.0)
                b.add_box(xa + 0.11, xb, y0 - 0.02, y0 + 0.13, z_win_top - 0.03, z_win_top + 0.04, "clapboard_trim", 1.2)
                b.add_box(xa + 0.11, xb, y0, y0 + 0.12, z_win_top + 0.04, z_eave - 0.08, "clapboard", 1.2)

            if not in_skip(xm, skip_pos):
                b.add_box(xa + 0.11, xb, y1 - 0.12, y1, z_floor, z_sill - 0.04, "clapboard", 1.2)
                b.add_box(xa + 0.11, xb, y1 - 0.13, y1 + 0.02, z_sill - 0.04, z_sill + 0.03, "clapboard_trim", 1.2)
                b.add_box(xa + 0.12, xb - 0.02, y1 - 0.120, y1 - 0.105, z_sill + 0.03, z_win_top - 0.03, "glass", 1.0)
                b.add_box(xm - 0.022, xm + 0.022, y1 + 0.000, y1 + 0.015, z_sill + 0.03, z_win_top - 0.03, "sash_white", 1.0)
                for fz in (0.34, 0.67):
                    zz = z_sill + (z_win_top - z_sill) * fz
                    b.add_box(xa + 0.12, xb - 0.02, y1 + 0.000, y1 + 0.015, zz - 0.018, zz + 0.018, "sash_white", 1.0)
                b.add_box(xa + 0.11, xb, y1 - 0.13, y1 + 0.02, z_win_top - 0.03, z_win_top + 0.04, "clapboard_trim", 1.2)
                b.add_box(xa + 0.11, xb, y1 - 0.12, y1, z_win_top + 0.04, z_eave - 0.08, "clapboard", 1.2)

        for sy in (y0 + 0.06, y1 - 0.06):
            b.add_box(x1 - 0.11, x1, sy - 0.06, sy + 0.06, z_floor, z_eave - 0.08, "clapboard_trim", 1.2)

        b.add_box(x0, x1, y0, y1, z_eave - 0.08, z_eave, "clapboard_trim", 1.6)
        add_gable_roof(
            b, x0, x1, y0, y1, z_eave, z_ridge,
            ridge_axis="X", overhang_side=overhang_side, overhang_end=overhang_end,
            mat_roof="slate_roof", mat_ridge="copper_trim",
            mat_gable="clapboard", mat_barge="clapboard_trim",
            fill_gable_ends=gable_ends,
        )


def add_exit_stair_porch(
    b: ArchMeshBuilder,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    facing: str,
    z_floor: float = 0.72,
    pier_depth: float = -0.60,
):
    """
    회랑 중정 출입구 및 중앙 횡단회랑 비상구 계단:
    과대한 -3.8m 지하 통스커트와 무근거 박공 지붕을 제거하고,
    얕은 계단 기초(pier_depth=-0.60m) + 화강석 계단·뺨벽 + 마루 출입문으로 단정하게 제작한다.
    """
    b.add_box(x0, x1, y0, y1, pier_depth, 0.00, "granite_dark", 1.6)

    if facing in ("N", "S"):
        d = y1 - y0
        n_steps = 4
        xm = 0.5 * (x0 + x1)
        dw = min(1.05, (x1 - x0) - 0.20)
        if facing == "N":
            y_land = y0 + d * 0.35
            b.add_box(x0, x1, y0, y_land, 0.00, z_floor, "granite", 1.4)
            step_d = (y1 - y_land) / n_steps
            for s in range(n_steps):
                sa = y_land + s * step_d
                sb = y_land + (s + 1) * step_d
                sh = z_floor * (1.0 - (s + 0.5) / n_steps)
                b.add_box(x0 + 0.08, x1 - 0.08, sa, sb, 0.00, max(0.12, sh), "granite", 1.2)
            for sx in (x0 + 0.05, x1 - 0.05):
                b.add_box(sx - 0.05, sx + 0.05, y_land, y1, 0.00, z_floor * 0.65, "granite", 1.2)
                b.add_box(sx - 0.05, sx + 0.05, y0, y_land, z_floor, z_floor + 0.82, "clapboard_trim", 1.0)
            add_timber_window(b, "N", y0 + 0.02, xm, z_floor, 2.86, dw, panes_x=2, panes_z=2, is_door=True, casing_w=0.05)
        else:
            y_land = y1 - d * 0.35
            b.add_box(x0, x1, y_land, y1, 0.00, z_floor, "granite", 1.4)
            step_d = (y_land - y0) / n_steps
            for s in range(n_steps):
                sb = y_land - s * step_d
                sa = y_land - (s + 1) * step_d
                sh = z_floor * (1.0 - (s + 0.5) / n_steps)
                b.add_box(x0 + 0.08, x1 - 0.08, sa, sb, 0.00, max(0.12, sh), "granite", 1.2)
            for sx in (x0 + 0.05, x1 - 0.05):
                b.add_box(sx - 0.05, sx + 0.05, y0, y_land, 0.00, z_floor * 0.65, "granite", 1.2)
                b.add_box(sx - 0.05, sx + 0.05, y_land, y1, z_floor, z_floor + 0.82, "clapboard_trim", 1.0)
            add_timber_window(b, "S", y1 - 0.02, xm, z_floor, 2.86, dw, panes_x=2, panes_z=2, is_door=True, casing_w=0.05)
    else:
        w = x1 - x0
        n_steps = 4
        ym = 0.5 * (y0 + y1)
        dw = min(1.05, (y1 - y0) - 0.20)
        if facing == "E":
            x_land = x0 + w * 0.38
            b.add_box(x0, x_land, y0, y1, 0.00, z_floor, "granite", 1.4)
            step_w = (x1 - x_land) / n_steps
            for s in range(n_steps):
                sa = x_land + s * step_w
                sb = x_land + (s + 1) * step_w
                sh = z_floor * (1.0 - (s + 0.5) / n_steps)
                b.add_box(sa, sb, y0 + 0.08, y1 - 0.08, 0.00, max(0.12, sh), "granite", 1.2)
            for sy in (y0 + 0.05, y1 - 0.05):
                b.add_box(x_land, x1, sy - 0.05, sy + 0.05, 0.00, z_floor * 0.65, "granite", 1.2)
                b.add_box(x0, x_land, sy - 0.05, sy + 0.05, z_floor, z_floor + 0.82, "clapboard_trim", 1.0)
            add_timber_window(b, "E", x0 + 0.02, ym, z_floor, 2.86, dw, panes_x=2, panes_z=2, is_door=True, casing_w=0.05)
        else:
            x_land = x1 - w * 0.38
            b.add_box(x_land, x1, y0, y1, 0.00, z_floor, "granite", 1.4)
            step_w = (x_land - x0) / n_steps
            for s in range(n_steps):
                sb = x_land - s * step_w
                sa = x_land - (s + 1) * step_w
                sh = z_floor * (1.0 - (s + 0.5) / n_steps)
                b.add_box(sa, sb, y0 + 0.08, y1 - 0.08, 0.00, max(0.12, sh), "granite", 1.2)
            for sy in (y0 + 0.05, y1 - 0.05):
                b.add_box(x0, x_land, sy - 0.05, sy + 0.05, 0.00, z_floor * 0.65, "granite", 1.2)
                b.add_box(x_land, x1, sy - 0.05, sy + 0.05, z_floor, z_floor + 0.82, "clapboard_trim", 1.0)
            add_timber_window(b, "W", x1 - 0.02, ym, z_floor, 2.86, dw, panes_x=2, panes_z=2, is_door=True, casing_w=0.05)


def add_standing_seam_hip_roof(b: ArchMeshBuilder, x0, x1, y0, y1, z_eave, z_ridge, overhang=0.34, add_seam_ribs=False):
    """
    4면 우진각(모임지붕) 슬레이트/금속골 지붕 + 용마루·추녀마루 띠.
    add_seam_ribs=True 시 p188_rear_panorama.png 좌하단 격리실 서측 목조 부속동처럼
    처마에서 용마루/추녀마루로 오르는 선명한 세로 이음골(standing-seam / rib) 입체 디테일을 추가한다.
    """
    lx0, lx1 = x0 - overhang, x1 + overhang
    ly0, ly1 = y0 - overhang, y1 + overhang
    w = lx1 - lx0
    d = ly1 - ly0
    cx = 0.5 * (lx0 + lx1)
    cy = 0.5 * (ly0 + ly1)

    for ya, yb in ((ly0, ly0 + 0.10), (ly1 - 0.10, ly1)):
        b.add_box(lx0, lx1, ya, yb, z_eave - 0.05, z_eave + 0.04, "clapboard_trim", 1.5)
    for xa, xb in ((lx0, lx0 + 0.10), (lx1 - 0.10, lx1)):
        b.add_box(xa, xb, ly0 + 0.10, ly1 - 0.10, z_eave - 0.05, z_eave + 0.04, "clapboard_trim", 1.5)

    zb = z_eave + 0.04
    SW, SE, NE, NW = (lx0, ly0, zb), (lx1, ly0, zb), (lx1, ly1, zb), (lx0, ly1, zb)
    u_scale = 2.6

    if w >= d:
        inset = min(d * 0.50, w * 0.46)
        RL, RR = (lx0 + inset, cy, z_ridge), (lx1 - inset, cy, z_ridge)
        b.add_quad_uv(SW, SE, RR, RL, "slate_roof", (0, 0), (w / u_scale, 0), ((w - inset) / u_scale, 1.8), (inset / u_scale, 1.8))
        b.add_quad_uv(NE, NW, RL, RR, "slate_roof", (0, 0), (w / u_scale, 0), ((w - inset) / u_scale, 1.8), (inset / u_scale, 1.8))
        b.add_tri_uv(NW, SW, RL, "slate_roof", (0, 0), (d / u_scale, 0), (d / u_scale * 0.5, 1.8))
        b.add_tri_uv(SE, NE, RR, "slate_roof", (0, 0), (d / u_scale, 0), (d / u_scale * 0.5, 1.8))
        if RR[0] - RL[0] > 0.05:
            b.add_oriented_cylinder((RL[0] - 0.06, cy, z_ridge + 0.08), (RR[0] + 0.06, cy, z_ridge + 0.08), 0.065, 0.065, 6, "copper_trim", False)
        hip_pairs = ((RL, SW), (RL, NW), (RR, SE), (RR, NE))
    else:
        inset = min(w * 0.50, d * 0.46)
        RS, RN = (cx, ly0 + inset, z_ridge), (cx, ly1 - inset, z_ridge)
        b.add_quad_uv(SE, NE, RN, RS, "slate_roof", (0, 0), (d / u_scale, 0), ((d - inset) / u_scale, 1.8), (inset / u_scale, 1.8))
        b.add_quad_uv(NW, SW, RS, RN, "slate_roof", (0, 0), (d / u_scale, 0), ((d - inset) / u_scale, 1.8), (inset / u_scale, 1.8))
        b.add_tri_uv(SW, SE, RS, "slate_roof", (0, 0), (w / u_scale, 0), (w / u_scale * 0.5, 1.8))
        b.add_tri_uv(NE, NW, RN, "slate_roof", (0, 0), (w / u_scale, 0), (w / u_scale * 0.5, 1.8))
        if RN[1] - RS[1] > 0.05:
            b.add_oriented_cylinder((cx, RS[1] - 0.06, z_ridge + 0.08), (cx, RN[1] + 0.06, z_ridge + 0.08), 0.065, 0.065, 6, "copper_trim", False)
            # 용마루 양 끝 짧은 꼭지핀 (p188_rear_panorama 좌하단 우진각 부속동 지붕 꼭지 확인!)
            for py_fin in (RS[1], RN[1]):
                b.add_cylinder(cx, py_fin, z_ridge + 0.08, z_ridge + 0.34, 0.025, 0.008, 6, "copper_trim")
        hip_pairs = ((RS, SW), (RS, SE), (RN, NW), (RN, NE))

        if add_seam_ribs:
            rib_step = 0.52
            ny_r = max(6, int(round(d / rib_step)))
            for j in range(1, ny_r):
                ry = ly0 + d * (j / ny_r)
                if ry < RS[1]:
                    fr = (ry - ly0) / max(1e-4, RS[1] - ly0)
                    zt = zb + (z_ridge - zb) * fr
                    xt_w = lx0 + (cx - lx0) * fr
                    xt_e = lx1 - (lx1 - cx) * fr
                elif ry > RN[1]:
                    fr = (ly1 - ry) / max(1e-4, ly1 - RN[1])
                    zt = zb + (z_ridge - zb) * fr
                    xt_w = lx0 + (cx - lx0) * fr
                    xt_e = lx1 - (lx1 - cx) * fr
                else:
                    zt = z_ridge
                    xt_w = cx
                    xt_e = cx
                b.add_oriented_cylinder((xt_w, ry, zt + 0.03), (lx0, ry, zb + 0.03), 0.024, 0.024, 4, "slate_roof", False)
                b.add_oriented_cylinder((xt_e, ry, zt + 0.03), (lx1, ry, zb + 0.03), 0.024, 0.024, 4, "slate_roof", False)
            nx_r = max(4, int(round(w / rib_step)))
            for i in range(1, nx_r):
                rx = lx0 + w * (i / nx_r)
                fr = 1.0 - abs(rx - cx) / max(1e-4, w * 0.5)
                zt = zb + (z_ridge - zb) * fr
                yt_s = ly0 + inset * fr
                yt_n = ly1 - inset * fr
                b.add_oriented_cylinder((rx, yt_s, zt + 0.03), (rx, ly0, zb + 0.03), 0.024, 0.024, 4, "slate_roof", False)
                b.add_oriented_cylinder((rx, yt_n, zt + 0.03), (rx, ly1, zb + 0.03), 0.024, 0.024, 4, "slate_roof", False)

    for p_top, p_bot in hip_pairs:
        b.add_oriented_cylinder(
            (p_top[0], p_top[1], p_top[2] + 0.07),
            (p_bot[0], p_bot[1], p_bot[2] + 0.07),
            0.055, 0.055, 6, "copper_trim", False,
        )


def add_iso_ridge_ventilator(b: ArchMeshBuilder, vx: float, ym: float, ridge_z: float):
    """
    p188_isolation_ward.png 실물 비례의 격리실 용마루 환기 소탑(2기):
    기존 2.75m 과장 첨탑 대신 사진 속 단정한 2단 환기 소탑(총 높이 약 1.28m) 비례로 제작한다.
    """
    b.add_box(vx - 0.30, vx + 0.30, ym - 0.30, ym + 0.30, ridge_z - 0.12, ridge_z + 0.28, "copper_trim", 1.0)
    b.add_box(vx - 0.22, vx + 0.22, ym - 0.22, ym + 0.22, ridge_z + 0.28, ridge_z + 0.72, "sash_white", 1.0)
    b.add_box(vx - 0.14, vx + 0.14, ym - 0.24, ym + 0.24, ridge_z + 0.35, ridge_z + 0.65, "shadow_void", 1.0)
    b.add_box(vx - 0.24, vx + 0.24, ym - 0.14, ym + 0.14, ridge_z + 0.35, ridge_z + 0.65, "shadow_void", 1.0)
    b.add_lathe(
        vx, ym, ridge_z + 0.71,
        [(0.28, 0.0), (0.16, 0.20), (0.06, 0.40), (0.02, 0.52)],
        8, "copper_trim", False, rot_z=math.pi / 8,
    )
    b.add_cylinder(vx, ym, ridge_z + 1.22, ridge_z + 1.46, 0.022, 0.008, 6, "copper_trim")


# ---------------------------------------------------------------------------
# 1. corridor_kitchen_1908.glb
# ---------------------------------------------------------------------------
def build_corridor_kitchen_1908(r1, mats, col, parent_root=None, world_offset=(0, 0)):
    s = r1["corridor_kitchen_1908"]
    wx0, wx1 = s["x_min"], s["x_max"]
    wz0, wz1 = s["z_min"], s["z_max"]
    cx = 0.5 * (wx0 + wx1) - world_offset[0]
    cz = 0.5 * (wz0 + wz1) - world_offset[1]
    bx0, bx1, by0, by1 = w_to_local_box(wx0, wx1, wz0, wz1, cx, cz)

    b = ArchMeshBuilder("CorridorKitchen1908_01", mats)
    add_corridor_segment_byung17(
        b, bx0, bx1, by0, by1,
        axis="X",
        z_floor=0.68, z_sill=1.55, z_win_top=2.82, z_eave=3.10, z_ridge=4.00,
        pier_depth=-0.80, bay_target=1.845, overhang_side=0.26, overhang_end=0.02,
        gable_ends=(False, False),
    )
    return b.build_object(col, parent=parent_root)


# ---------------------------------------------------------------------------
# 2. corridor_x_mid_1908.glb
# ---------------------------------------------------------------------------
def build_corridor_x_mid_1908(r1, mats, col, parent_root=None, world_offset=(0, 0)):
    s = r1["corridor_x_mid_1916"]
    wx0, wx1 = s["x_min"], s["x_max"]
    wz0, wz1 = s["z_min"], s["z_max"]
    cx = 0.5 * (wx0 + wx1) - world_offset[0]
    cz = 0.5 * (wz0 + wz1) - world_offset[1]

    bx0, bx1, by0, by1 = w_to_local_box(wx0, wx1, wz0, wz1, cx, cz)
    subs = {sc["part"]: sc for sc in s["sub_components"]}
    np = subs["north_exit_porch"]
    sp = subs["south_exit_porch"]

    nbx0, nbx1, nby0, nby1 = w_to_local_box(np["x_min"], np["x_max"], np["z_min"], wz0, cx, cz)
    sbx0, sbx1, sby0, sby1 = w_to_local_box(sp["x_min"], sp["x_max"], wz1, sp["z_max"], cx, cz)

    b = ArchMeshBuilder("CorridorXMid1908_01", mats)
    add_corridor_segment_byung17(
        b, bx0, bx1, by0, by1,
        axis="X",
        z_floor=0.72, z_sill=1.60, z_win_top=2.90, z_eave=3.20, z_ridge=4.20,
        pier_depth=-0.80, bay_target=1.82, overhang_side=0.28, overhang_end=0.02,
        gable_ends=(False, False),
        skip_intervals_neg=[(sbx0, sbx1)],
        skip_intervals_pos=[(nbx0, nbx1)],
    )
    add_exit_stair_porch(b, nbx0, nbx1, nby0, nby1, facing="N", z_floor=0.72, pier_depth=-0.60)
    add_exit_stair_porch(b, sbx0, sbx1, sby0, sby1, facing="S", z_floor=0.72, pier_depth=-0.60)
    return b.build_object(col, parent=parent_root)


# ---------------------------------------------------------------------------
# 3. ne_aux_1908.glb
# ---------------------------------------------------------------------------
def build_ne_aux_1908(r1, mats, col, parent_root=None, world_offset=(0, 0)):
    s = r1["ne_annex_1908_complex"]
    wx0, wx1 = s["x_min"], s["x_max"]
    wz0, wz1 = s["z_min"], s["z_max"]
    cx = 0.5 * (wx0 + wx1) - world_offset[0]
    cz = 0.5 * (wz0 + wz1) - world_offset[1]

    subs = {sc["part"]: sc for sc in s["sub_components"]}
    st = subs["sosasil_tangbiso"]
    lt = subs["latrine_east"]
    cew = subs["corridor_l_ew"]
    cns = subs["corridor_l_ns"]

    b = ArchMeshBuilder("NeAux1908_01", mats)

    # 소사실·탕비소 (얕은 기단 매립 -0.60m)
    sx0, sx1, sy0, sy1 = w_to_local_box(st["x_min"], st["x_max"], st["z_min"], st["z_max"], cx, cz)
    b.add_box(sx0 - 0.05, sx1 + 0.05, sy0 - 0.05, sy1 + 0.05, -0.60, 0.00, "granite_dark", 1.8)
    b.add_box(sx0 - 0.03, sx1 + 0.03, sy0 - 0.03, sy1 + 0.03, 0.00, 0.54, "plinth_brick", 1.2)
    b.add_box(sx0 - 0.05, sx1 + 0.05, sy0 - 0.05, sy1 + 0.05, 0.54, 0.66, "granite", 1.5)
    b.add_box(sx0, sx1, sy0, sy1, 0.66, 3.06, "clapboard", 1.25)
    b.add_box(sx0 - 0.04, sx1 + 0.04, sy0 - 0.04, sy1 + 0.04, 3.06, 3.20, "clapboard_trim", 1.4)
    for frac in (0.18, 0.42, 0.68, 0.86):
        ux = sx0 + (sx1 - sx0) * frac
        add_timber_window(b, "S", sy0, ux, 1.18, 2.72, 0.92, panes_x=2, panes_z=3)
    add_timber_window(b, "E", sx1, 0.5 * (sy0 + sy1), 1.25, 2.68, 0.95, panes_x=2, panes_z=3)
    add_timber_window(b, "N", sy1, sx0 + 2.2, 0.66, 2.75, 1.00, panes_x=2, panes_z=2, is_door=True)
    add_timber_window(b, "N", sy1, sx0 + 5.6, 0.66, 2.75, 1.00, panes_x=2, panes_z=2, is_door=True)
    b.add_hip_roof(sx0, sx1, sy0, sy1, 3.20, 4.60, "slate_roof", "copper_trim", overhang=0.28)
    ch_x = sx0 + (sx1 - sx0) * 0.64
    ch_y = 0.5 * (sy0 + sy1) + 0.25
    b.add_box(ch_x - 0.26, ch_x + 0.26, ch_y - 0.26, ch_y + 0.26, 3.40, 5.05, "red_brick", 1.1)
    b.add_box(ch_x - 0.32, ch_x + 0.32, ch_y - 0.32, ch_y + 0.32, 5.05, 5.20, "granite", 1.2)

    # 동측 별동 공중변소 (얕은 기단 매립 -0.60m)
    lx0, lx1, ly0, ly1 = w_to_local_box(lt["x_min"], lt["x_max"], lt["z_min"], lt["z_max"], cx, cz)
    b.add_box(lx0 - 0.04, lx1 + 0.04, ly0 - 0.04, ly1 + 0.04, -0.60, 0.00, "granite_dark", 1.8)
    b.add_box(lx0 - 0.02, lx1 + 0.02, ly0 - 0.02, ly1 + 0.02, 0.00, 0.48, "plinth_brick", 1.2)
    b.add_box(lx0 - 0.04, lx1 + 0.04, ly0 - 0.04, ly1 + 0.04, 0.48, 0.58, "granite", 1.5)
    b.add_box(lx0, lx1, ly0, ly1, 0.58, 2.68, "clapboard", 1.2)
    b.add_box(lx0 - 0.04, lx1 + 0.04, ly0 - 0.04, ly1 + 0.04, 2.68, 2.80, "clapboard_trim", 1.4)
    for i_w in range(5):
        ux = lx0 + 0.85 + i_w * ((lx1 - lx0 - 1.70) / 4.0)
        add_timber_window(b, "S", ly0, ux, 1.82, 2.46, 0.74, panes_x=2, panes_z=1, casing_w=0.04)
        if i_w not in (0, 1):
            add_timber_window(b, "N", ly1, ux, 1.82, 2.46, 0.74, panes_x=2, panes_z=1, casing_w=0.04)
    add_timber_window(b, "E", lx1, 0.5 * (ly0 + ly1), 1.70, 2.46, 0.86, panes_x=2, panes_z=2, casing_w=0.04)
    b.add_hip_roof(lx0, lx1, ly0, ly1, 2.80, 4.00, "slate_roof", "copper_trim", overhang=0.22)

    # 북측 ㄱ자 연결회랑 (독립 기둥 pier_depth=-0.75m)
    ex0, ex1, ey0, ey1 = w_to_local_box(cew["x_min"], cew["x_max"], cew["z_min"], cew["z_max"], cx, cz)
    nx0, nx1, ny0, ny1 = w_to_local_box(cns["x_min"], cns["x_max"], -19.61, cns["z_max"], cx, cz)
    add_corridor_segment_byung17(
        b, ex0, ex1, ey0, ey1,
        axis="X",
        z_floor=0.60, z_sill=1.42, z_win_top=2.45, z_eave=2.70, z_ridge=3.50,
        pier_depth=-0.75, bay_target=1.80, overhang_side=0.20, overhang_end=0.04,
        gable_ends=(False, True),
        skip_intervals_neg=[(sx0, sx1), (nx0, nx1)],
    )
    add_corridor_segment_byung17(
        b, nx0, nx1, ny0, ny1,
        axis="Y",
        z_floor=0.60, z_sill=1.42, z_win_top=2.45, z_eave=2.70, z_ridge=3.45,
        pier_depth=-0.75, bay_target=1.86, overhang_side=0.20, overhang_end=0.02,
        gable_ends=(False, False),
    )

    return b.build_object(col, parent=parent_root)


# ---------------------------------------------------------------------------
# 4 & 5. corridor_w_1908.glb / corridor_e_1908.glb
# ---------------------------------------------------------------------------
def build_corridor_w_1908(r1, mats, col, parent_root=None, world_offset=(0, 0)):
    wx0, wx1 = -11.87, -9.20
    wz0, wz1 = -99.90, -12.27
    cx = -10.535 - world_offset[0]
    cz = -56.085 - world_offset[1]

    bx0, bx1, by0, by1 = w_to_local_box(wx0, wx1, wz0, wz1, cx, cz)
    px0, px1, py0, py1 = w_to_local_box(-9.20, -6.63, -44.81, -43.43, cx, cz)

    b = ArchMeshBuilder("CorridorW1908_01", mats)
    add_corridor_segment_byung17(
        b, bx0, bx1, by0, by1,
        axis="Y",
        z_floor=0.72, z_sill=1.60, z_win_top=2.90, z_eave=3.20, z_ridge=4.20,
        pier_depth=-0.80, bay_target=1.825, overhang_side=0.28, overhang_end=0.02,
        gable_ends=(False, True),
        skip_intervals_pos=[(py0, py1)],
    )
    add_exit_stair_porch(b, px0, px1, py0, py1, facing="E", z_floor=0.72, pier_depth=-0.60)
    return b.build_object(col, parent=parent_root)


def build_corridor_e_1908(r1, mats, col, parent_root=None, world_offset=(0, 0)):
    wx0, wx1 = 10.82, 13.77
    wz0, wz1 = -79.43, -12.27
    cx = 12.295 - world_offset[0]
    cz = -45.850 - world_offset[1]

    bx0, bx1, by0, by1 = w_to_local_box(wx0, wx1, wz0, wz1, cx, cz)
    px0, px1, py0, py1 = w_to_local_box(8.24, 10.82, -44.81, -43.43, cx, cz)

    b = ArchMeshBuilder("CorridorE1908_01", mats)
    add_corridor_segment_byung17(
        b, bx0, bx1, by0, by1,
        axis="Y",
        z_floor=0.72, z_sill=1.60, z_win_top=2.90, z_eave=3.20, z_ridge=4.20,
        pier_depth=-0.80, bay_target=1.815, overhang_side=0.28, overhang_end=0.02,
        gable_ends=(False, True),
        skip_intervals_neg=[(py0, py1)],
    )
    add_exit_stair_porch(b, px0, px1, py0, py1, facing="W", z_floor=0.72, pier_depth=-0.60)
    return b.build_object(col, parent=parent_root)


# ---------------------------------------------------------------------------
# 6 & 7. corridor_w.glb / corridor_e.glb (2~3기 연장복도 공용 — 통벽 스커트 제거!)
# ---------------------------------------------------------------------------
def build_corridor_ext_generic(length_y: float, name_tag: str, mats, col, parent_root=None):
    """
    corridor_w_ext_1916, corridor_e_ext_1916, corridor_x_north_1916, corridor_kitchen_1916 등이
    manifest scale(X ≈ 0.64~0.76, Z ≈ 0.19~0.61)로 참조하는 폭 4.0m × 길이 length_y 표준 회랑 GLB.
    기존 -3.40m 암회색 콘크리트 통스커트와 적벽돌 통벽을 제거하고 병17 도면과 동일한 독립 초석·기둥 + 하견판벽 허리벽으로 교체한다.
    """
    hx = 2.00
    hy = length_y * 0.5
    b = ArchMeshBuilder(f"{name_tag}_01_Gallery", mats)
    add_corridor_segment_byung17(
        b, -hx, hx, -hy, hy,
        axis="Y",
        z_floor=0.72, z_sill=1.60, z_win_top=2.90, z_eave=3.18, z_ridge=4.20,
        pier_depth=-0.80, bay_target=3.60, overhang_side=0.30, overhang_end=0.04,
        gable_ends=(True, True),
    )
    return b.build_object(col, parent=parent_root)


# ---------------------------------------------------------------------------
# 8. iso_1908_orig.glb (북측 전염병실 / 격리실 — p188_rear_panorama & p188_isolation_ward 완전 대조 정합!)
# ---------------------------------------------------------------------------
def build_iso_1908_orig(r1, mats, col, parent_root=None, world_offset=(0, 0)):
    """
    1908 북측 전염병실(격리실, iso_1908_orig.glb) 두 사진 교차 검증 반영:
      1) 본채 남·동·서 3면(병실 구획 Z[-138.90, -131.98]): p188_isolation_ward.png와 같이 지면에 닿는 벽돌 기단(얕은 매립 -0.65m) +
         적벽돌 조적벽 + 화강석 창대/인방 띠 + 동벽 3창 + 남면 출입문 상부 박공 캐노피 포치.
      2) 본채 북측 복도(廊下 Z[-140.83, -138.90]): p188_rear_panorama.png 좌하단에서 명확히 확인되듯 적벽돌 통벽이 아니라
         **마루 밑 독립 동바리 기둥 열과 트인 어두운 마루 밑 공간** 위에 목조 하견판벽 허리벽과 기둥 주간 2짝 쌍창이 연속 배열된 베란다 복도이며,
         본채 주 지붕보다 한 단 낮은 북측 처마 지붕이 덮고, 본채 서편 지붕면 위로 **단정한 벽돌 굴뚝**이 솟아 있음!
      3) 서측 목조 부속동(便所·脫衣室·浴室 18×33척, X[-25.31, -20.11], Z[-143.66, -133.70]):
         p188_rear_panorama.png 좌하단 실물과 같이 박공(맞배) 지붕이 아니라 **세로 이음골이 선명한 4면 우진각(모임) 지붕**이며,
         **북벽 중앙 하부 퇴비함/분뇨 수거함 위에 Y자 분기관이 달린 외부 수직 환기 연통**이 처마 위로 솟아 있고,
         북벽 동반부 쌍창·서반부 3연 소형 고창, 서벽 북반부 3연 창 + 중앙 소형 창 구성을 갖춤!
      4) 동북측 소형 맞배 부속동(소독·부속고): p188_isolation_ward.png 우측 끝, 본채 동벽 너머 동북쪽에 나란히 선
         세로 판벽·남동향 박공(맞배) 지붕·출입문 소형 차양·우측 가로창 구조의 소형 부속동을 실물 비례대로 구현!
    """
    s = r1["iso_1908"]
    cx = -4.005 - world_offset[0]
    cz = -137.250 - world_offset[1]

    subs = {sc["part"]: sc for sc in s["sub_components"]}
    mb = subs["main_iso_body"]             # X[-16.36, +17.30], Z[-140.83, -131.98]
    wa = subs["west_latrine_bath_annex"]   # X[-25.31, -20.11], Z[-143.66, -133.70]
    se = subs["se_entrance_porch"]         # X[+10.93, +13.55], Z[-132.00, -130.84]

    b = ArchMeshBuilder("Iso1908Orig_01", mats)

    # 8A. 본채 적벽돌 병실동 (남측 본채 Z[-138.90, -131.98] + 동단 욕실·탈의실 구획 X[+13.60, +17.30]은 북벽까지 적벽돌 일체)
    #     서·중앙 북측 복도(X[-16.36, +13.60], Z[-140.83, -138.90])는 독립 기둥 위 목조 유리창 복도!
    mx0, mx1, my0, my1 = w_to_local_box(mb["x_min"], mb["x_max"], mb["z_min"], mb["z_max"], cx, cz)
    y_corr_s = my1 - 1.92   # 본채 북벽과 북측 목조 복도의 경계 (복도 폭 약 6척 = 1.92m)
    x_east_brick = mx1 - 3.70  # 동단 욕실·탈의실·입구(16.5척 내외) 조적 구획
    eave_z = 4.20
    ridge_z = 6.20
    z_floor = 0.84

    # 본채 적벽돌 구획 얕은 매립 기초(-0.65m) + 지상 벽돌 기단 + 화강석 갑석
    # (1) 남측 본채 전체 [mx0 .. mx1] x [my0 .. y_corr_s]
    b.add_box(mx0 - 0.08, mx1 + 0.08, my0 - 0.08, y_corr_s + 0.04, -0.65, 0.00, "granite_dark", 1.8)
    b.add_box(mx0 - 0.04, mx1 + 0.04, my0 - 0.04, y_corr_s + 0.02, 0.00, 0.70, "plinth_brick", 1.25)
    b.add_box(mx0 - 0.08, mx1 + 0.08, my0 - 0.08, y_corr_s + 0.04, 0.70, z_floor, "granite", 1.8)
    b.add_box(mx0, mx1, my0, y_corr_s, z_floor, eave_z - 0.20, "red_brick", 1.35)

    # (2) 동단 북동 모서리 구획 [x_east_brick .. mx1] x [y_corr_s .. my1] (p188_isolation_ward.png 동벽 3창 전체가 하나의 적벽돌 우진각 측벽!)
    b.add_box(x_east_brick - 0.04, mx1 + 0.08, y_corr_s, my1 + 0.08, -0.65, 0.00, "granite_dark", 1.8)
    b.add_box(x_east_brick - 0.02, mx1 + 0.04, y_corr_s, my1 + 0.04, 0.00, 0.70, "plinth_brick", 1.25)
    b.add_box(x_east_brick - 0.04, mx1 + 0.08, y_corr_s, my1 + 0.08, 0.70, z_floor, "granite", 1.8)
    b.add_box(x_east_brick, mx1, y_corr_s, my1, z_floor, eave_z - 0.20, "red_brick", 1.35)

    # 화강석 창대 띠·상인방 띠·처마 돌림띠 (남·동·서 조적면 둘레에만 스트립으로 배치해 내부 coplanar 0!)
    for z_band_a, z_band_b, out_d in ((1.18, 1.30, 0.05), (3.52, 3.64, 0.05), (eave_z - 0.20, eave_z, 0.12)):
        # South strip
        b.add_box(mx0 - out_d, mx1 + out_d, my0 - out_d, my0 + 0.06, z_band_a, z_band_b, "granite", 1.8)
        # East full strip (my0 .. my1)
        b.add_box(mx1 - 0.06, mx1 + out_d, my0 + 0.06, my1 + out_d, z_band_a, z_band_b, "granite", 1.8)
        # West strip (my0 .. y_corr_s)
        b.add_box(mx0 - out_d, mx0 + 0.06, my0 + 0.06, y_corr_s, z_band_a, z_band_b, "granite", 1.8)
        # NE North short strip (x_east_brick .. mx1)
        b.add_box(x_east_brick, mx1 - 0.06, my1 - 0.06, my1 + out_d, z_band_a, z_band_b, "granite", 1.8)

    # 8B. 본채 북측 목조 베란다 복도 ([mx0 .. x_east_brick] x [y_corr_s .. my1]):
    #     p188_rear_panorama.png 좌하단과 정확히 일치하는 마루 밑 독립 동바리 기둥 열 + 트인 그늘 공간 + 목조 허리벽 + 연속 쌍창 + 하단 경사 처마 지붕!
    corr_span_x = x_east_brick - mx0
    n_corr_bays = max(8, int(round(corr_span_x / 1.85)))
    corr_step = corr_span_x / n_corr_bays
    for ib in range(n_corr_bays + 1):
        px = mx0 + ib * corr_step
        px_a = max(mx0, px - 0.13)
        px_b = min(x_east_brick, px + 0.13)
        # 북벽 외열 독립 초석 + 동바리 기둥 (마루 밑이 훤히 트여 기둥 열이 선명히 보임!)
        b.add_box(px_a, px_b, my1 - 0.28, my1 - 0.02, -0.80, 0.18, "granite", 1.2)
        b.add_box(px_a + 0.02, px_b - 0.02, my1 - 0.25, my1 - 0.05, 0.18, z_floor - 0.12, "clapboard_trim", 1.1)

    # 북측 복도 마루 테두리 보 & 안쪽 마루 밑 그늘 천장
    b.add_box(mx0, x_east_brick, my1 - 0.24, my1, z_floor - 0.12, z_floor, "clapboard_trim", 1.5)
    b.add_box(mx0 + 0.05, x_east_brick - 0.05, y_corr_s, my1 - 0.24, z_floor - 0.08, z_floor, "shadow_void", 1.6)
    # 북측 복도 목조 하견판벽 외벽 (z_floor .. 3.42m)
    corr_eave_z = 3.46
    b.add_box(mx0, x_east_brick, my1 - 0.16, my1, z_floor, corr_eave_z - 0.10, "clapboard", 1.2)
    b.add_box(mx0 - 0.03, x_east_brick, my1 - 0.18, my1 + 0.03, corr_eave_z - 0.10, corr_eave_z, "clapboard_trim", 1.4)

    for ib in range(n_corr_bays):
        xa = mx0 + ib * corr_step
        xb = xa + corr_step
        xc = 0.5 * (xa + xb)
        b.add_box(xa - 0.04, xa + 0.04, my1, my1 + 0.035, z_floor, corr_eave_z - 0.10, "clapboard_trim", 1.2)
        # 각 주간마다 2짝 쌍창 (2×3 창살, p188_rear_panorama 좌하단 실물과 일치!)
        lw = max(0.50, min(0.74, (corr_step - 0.24) * 0.48))
        off_u = lw * 0.5 + 0.035
        for sgn in (-1.0, 1.0):
            add_timber_window(b, "N", my1, xc + sgn * off_u, 1.58, 3.16, lw, panes_x=2, panes_z=3, casing_w=0.025)

    # 북측 복도 상부 외쪽지붕(lean-to veranda roof, p188_rear_panorama 좌하단 본채 지붕 아래 밝은 경사 지붕 단차 확인!)
    b.add_prism_yz(
        [(my1 + 0.26, corr_eave_z), (y_corr_s - 0.05, eave_z - 0.06),
         (y_corr_s - 0.05, eave_z + 0.03), (my1 + 0.26, corr_eave_z + 0.08)],
        mx0 - 0.20, x_east_brick + 0.02, "slate_roof", tile_m=2.0,
    )

    # 남면·동면·서면 조적부 창호 및 동남 출입 캐노피 포치 (p188_isolation_ward.png!)
    px0, px1, py0, py1 = w_to_local_box(se["x_min"], se["x_max"], se["z_min"], se["z_max"], cx, cz)
    pxm = 0.5 * (px0 + px1)

    n_s_bays = 12
    for i in range(n_s_bays):
        ux = mx0 + 1.45 + i * ((mx1 - mx0 - 2.90) / (n_s_bays - 1))
        if px0 - 0.55 <= ux <= px1 + 0.55:
            continue
        add_masonry_window_crisp(b, "S", my0, ux, 1.30, 3.52, 1.02, keystone=False, panes_x=2, panes_z=4)

    # 동단 북벽 `入口` 출입문
    add_masonry_window_crisp(b, "N", my1, 0.5 * (x_east_brick + mx1), 0.86, 3.46, 1.16, keystone=False, panes_x=2, panes_z=3, is_door=True)

    # 동벽 3연 장창 (p188_isolation_ward.png 우측 적벽돌 본채 동벽 3개 창 정확히 일치!)
    for frac_y in (0.22, 0.50, 0.78):
        uy = my0 + (my1 - my0) * frac_y
        add_masonry_window_crisp(b, "E", mx1, uy, 1.30, 3.52, 0.98, keystone=False, panes_x=2, panes_z=4)

    for uy in (my0 + 1.6, my0 + 4.0):
        add_masonry_window_crisp(b, "W", mx0, uy, 1.30, 3.52, 0.96, keystone=False, panes_x=2, panes_z=4)

    # 남동측 출입문 및 까치발 삼각 박공 캐노피 포치 (p188_isolation_ward.png!)
    add_masonry_window_crisp(b, "S", my0, pxm, 0.86, 3.56, 1.48, keystone=True, panes_x=2, panes_z=3, is_door=True)
    b.add_box(px0, px1, py0, py1, -0.60, 0.00, "granite_dark", 1.6)
    y_land = py1 - (py1 - py0) * 0.44
    b.add_box(px0, px1, y_land, py1, 0.00, z_floor, "granite", 1.4)
    for s_i in range(4):
        sb = y_land - s_i * ((y_land - py0) / 4.0)
        sa = y_land - (s_i + 1) * ((y_land - py0) / 4.0)
        b.add_box(px0 + 0.08, px1 - 0.08, sa, sb, 0.00, max(0.12, z_floor * (1.0 - (s_i + 0.5) / 4.0)), "granite", 1.2)
    for sx_p in (px0 + 0.14, px1 - 0.14):
        b.add_oriented_cylinder((sx_p, py1 - 0.04, 2.35), (sx_p, py0 + 0.16, 3.32), 0.055, 0.055, 6, "clapboard_trim", False)
    add_gable_roof(
        b, px0, px1, py0, py1 + 0.04, 3.35, 4.12,
        ridge_axis="Y", overhang_side=0.14, overhang_end=0.08,
        mat_roof="slate_roof", mat_ridge="copper_trim",
        mat_gable="clapboard_trim", mat_barge="clapboard_trim",
        fill_gable_ends=(True, False),
    )

    # 본채 우진각 지붕: 서·중앙은 본채 벽체 [my0 .. y_corr_s]를 덮고 동단은 [my0 .. my1]까지 자연스럽게 감싸도록 전체 우진각 지붕 구성
    # (p188_rear_panorama 좌하단에서 본채 서측 추녀마루가 y_corr_s 북서 모서리로 내려오고 그 아래 북측 복도 외쪽지붕이 돌출된 형태와 정확히 일치!)
    b.add_hip_roof(mx0, mx1, my0, y_corr_s, eave_z, ridge_z, "slate_roof", "copper_trim", overhang=0.38)
    b.add_hip_roof(x_east_brick - 1.2, mx1, my0, my1, eave_z, ridge_z - 0.02, "slate_roof", "copper_trim", overhang=0.38)

    # 용마루 환기 소탑 2기 (p188_isolation_ward.png 실물 비례)
    ym_main = 0.5 * (my0 + y_corr_s)
    for frac_v in (0.34, 0.78):
        vx = mx0 + (mx1 - mx0) * frac_v
        add_iso_ridge_ventilator(b, vx, ym_main, ridge_z)

    # 서편 북사면 벽돌 굴뚝 (p188_rear_panorama.png 좌하단 본채 서북 추녀마루 근처의 선명한 각형 굴뚝 + 상단 2단 테두리 캡!)
    chx_w = mx0 + 3.25
    chy_w = y_corr_s - 0.85
    b.add_box(chx_w - 0.36, chx_w + 0.36, chy_w - 0.36, chy_w + 0.36, eave_z + 0.15, ridge_z + 1.02, "red_brick", 1.1)
    b.add_box(chx_w - 0.43, chx_w + 0.43, chy_w - 0.43, chy_w + 0.43, ridge_z + 0.76, ridge_z + 0.86, "granite", 1.2)
    b.add_box(chx_w - 0.45, chx_w + 0.45, chy_w - 0.45, chy_w + 0.45, ridge_z + 1.02, ridge_z + 1.15, "granite", 1.2)

    # 중앙 동편 보조 소형 연돌 (p188_isolation_ward.png)
    chx_e = mx0 + (mx1 - mx0) * 0.58
    b.add_box(chx_e - 0.30, chx_e + 0.30, ym_main + 0.25, ym_main + 0.85, eave_z + 0.40, ridge_z + 0.78, "red_brick", 1.1)
    b.add_box(chx_e - 0.36, chx_e + 0.36, ym_main + 0.20, ym_main + 0.90, ridge_z + 0.78, ridge_z + 0.90, "granite", 1.2)

    # 8C. 서측 연결복도 (X[-20.12, -16.36], Z[-140.80, -139.04]) 및 남향 비상구 계단 (X[-19.26, -17.53], Z[-139.04, -134.00])
    nx0, nx1, ny0, ny1 = w_to_local_box(-20.12, -16.36, -140.80, -139.04, cx, cz)
    ex0, ex1, ey0, ey1 = w_to_local_box(-19.26, -17.53, -139.04, -134.00, cx, cz)
    add_corridor_segment_byung17(
        b, nx0, nx1, ny0, ny1,
        axis="X",
        z_floor=0.76, z_sill=1.60, z_win_top=2.82, z_eave=3.15, z_ridge=3.90,
        pier_depth=-0.80, bay_target=1.88, overhang_side=0.22, overhang_end=0.02,
        gable_ends=(False, False),
        skip_intervals_neg=[(ex0, ex1)],
    )
    ey_mid = ey0 + 1.95
    add_corridor_segment_byung17(
        b, ex0, ex1, ey_mid, ey1,
        axis="Y",
        z_floor=0.76, z_sill=1.60, z_win_top=2.82, z_eave=3.10, z_ridge=3.80,
        pier_depth=-0.80, bay_target=1.55, overhang_side=0.20, overhang_end=0.02,
        gable_ends=(False, False),
    )
    add_exit_stair_porch(b, ex0, ex1, ey0, ey_mid, facing="S", z_floor=0.76, pier_depth=-0.60)

    # 8D. 서측 목조 부속동 (便所·脫衣室·浴室 18×33척 = 5.20×9.96m, X[-25.31, -20.11], Z[-143.66, -133.70])
    #     p188_rear_panorama.png 좌하단 실물과 1:1 정합:
    #       - 지면에 밀착된 기단 벽체(-0.60m 얕은 매립) + 목조 하견판벽
    #       - 세로 골이 선명한 4면 우진각(모임) 지붕 (종전 박공지붕 오작 수정!)
    #       - 북벽 중앙 하단 목조 수거함(cleanout box) + Y자 경사 분기관 + 처마 위로 솟은 외부 수직 환기 연통(vent stack)!
    #       - 북벽 좌측(동반부) 2연 창 + 우측(서반부) 3연 소형 고창, 서벽 좌측(북반부) 3연 창 + 중앙 우측 소형 단독 창!
    ax0, ax1, ay0, ay1 = w_to_local_box(wa["x_min"], wa["x_max"], wa["z_min"], wa["z_max"], cx, cz)
    aeave_z = 3.28
    aridge_z = 4.52
    aw = ax1 - ax0
    ad = ay1 - ay0

    b.add_box(ax0 - 0.05, ax1 + 0.05, ay0 - 0.05, ay1 + 0.05, -0.60, 0.00, "granite_dark", 1.8)
    b.add_box(ax0 - 0.03, ax1 + 0.03, ay0 - 0.03, ay1 + 0.03, 0.00, 0.42, "plinth_brick", 1.2)
    b.add_box(ax0 - 0.05, ax1 + 0.05, ay0 - 0.05, ay1 + 0.05, 0.42, 0.54, "granite", 1.5)
    b.add_box(ax0, ax1, ay0, ay1, 0.54, aeave_z - 0.12, "clapboard", 1.2)
    b.add_box(ax0 - 0.04, ax1 + 0.04, ay0 - 0.04, ay1 + 0.04, aeave_z - 0.12, aeave_z, "clapboard_trim", 1.4)
    for cx_p in (ax0 + 0.07, ax1 - 0.07):
        for cy_p in (ay0 + 0.07, ay1 - 0.07):
            b.add_box(cx_p - 0.08, cx_p + 0.08, cy_p - 0.08, cy_p + 0.08, 0.54, aeave_z - 0.12, "clapboard_trim", 1.0)

    # 북벽 창호: 동반부(+X, 본채 쪽) 중형 2연 창 + 서반부(-X) 소형 고창 3연 (p188_rear_panorama 좌하단 실물!)
    for fx_n in (0.80, 0.61):
        add_timber_window(b, "N", ay1, ax0 + aw * fx_n, 1.72, 2.68, 0.82, panes_x=2, panes_z=2, casing_w=0.035)
    for fx_n in (0.41, 0.26, 0.12):
        add_timber_window(b, "N", ay1, ax0 + aw * fx_n, 2.05, 2.68, 0.56, panes_x=2, panes_z=1, casing_w=0.03)

    # 북벽 중앙 하단 분뇨 수거함 + Y자 분기관 + 외부 수직 환기 연통 (p188_rear_panorama 좌하단 핵심 실물 디테일!)
    vx_pipe = ax0 + aw * 0.36
    # 하단 세로 널판 수거함 덮개 및 지면 콘크리트 패드
    b.add_box(vx_pipe - 0.95, vx_pipe + 0.95, ay1 + 0.02, ay1 + 0.46, 0.00, 0.82, "wood_door", 1.0)
    b.add_prism_yz(
        [(ay1 + 0.01, 0.98), (ay1 + 0.48, 0.82), (ay1 + 0.48, 0.88), (ay1 + 0.01, 1.05)],
        vx_pipe - 0.98, vx_pipe + 0.98, "clapboard_trim", tile_m=1.0,
    )
    b.add_box(vx_pipe - 1.15, vx_pipe + 1.05, ay1 + 0.02, ay1 + 1.05, -0.05, 0.05, "granite", 1.4)
    # Y자 양갈래 하부 흡기관 -> 중앙 수직 연통 합류 -> 처마 앞을 지나 지붕 위로 상승 + 삿갓형 연통 캡
    y_pipe = ay1 + 0.24
    b.add_oriented_cylinder((vx_pipe - 0.52, y_pipe, 0.82), (vx_pipe, y_pipe, 1.24), 0.065, 0.065, 8, "granite", True)
    b.add_oriented_cylinder((vx_pipe + 0.52, y_pipe, 0.82), (vx_pipe, y_pipe, 1.24), 0.065, 0.065, 8, "granite", True)
    b.add_oriented_cylinder((vx_pipe, y_pipe, 1.20), (vx_pipe - 0.10, y_pipe + 0.12, aeave_z + 0.72), 0.075, 0.068, 10, "granite", True)
    # 상단 원추형 환기 삿갓 캡
    b.add_cylinder(vx_pipe - 0.10, y_pipe + 0.12, aeave_z + 0.72, aeave_z + 0.86, 0.17, 0.02, 10, "copper_trim", smooth=True)

    # 서벽 창호: 북반부(+Y) 3연 창 + 남반부 중앙 소형 단독 창 (p188_rear_panorama 좌하단 서벽과 정확히 일치!)
    for fy_w in (0.84, 0.71, 0.58):
        add_timber_window(b, "W", ax0, ay0 + ad * fy_w, 1.72, 2.68, 0.96, panes_x=2, panes_z=2, casing_w=0.035)
    add_timber_window(b, "W", ax0, ay0 + ad * 0.36, 1.88, 2.66, 0.62, panes_x=1, panes_z=2, casing_w=0.035)

    # 남벽 및 동벽 욕실 채광창
    add_timber_window(b, "S", ay0, 0.5 * (ax0 + ax1), 1.42, 2.72, 1.50, panes_x=3, panes_z=2, casing_w=0.04)
    add_timber_window(b, "E", ax1, ay0 + 2.2, 1.52, 2.70, 1.02, panes_x=2, panes_z=2, casing_w=0.04)

    # 서측 부속동 4면 우진각(모임) 지붕 + 세로 이음골
    add_standing_seam_hip_roof(b, ax0, ax1, ay0, ay1, z_eave=aeave_z, z_ridge=aridge_z, overhang=0.32, add_seam_ribs=True)

    # 8E. 동북측 소형 맞배(박공) 목조 부속동 (p188_isolation_ward.png 우측 끝 실물 건물, PnP 실측 정합!):
    #     p188_isolation_ward.png 카메라(camPos≈[97.6, 54.1, -105.4], WNW 280.6°) 역산 정합 결과:
    #     본채 북동 모서리(17.30, -140.83) 바로 동북쪽(월드 X[+18.20, +23.80], Z[-147.50, -141.30], 동서 5.6m × 남북 6.2m):
    #       - 동서 방향 용마루(ridge_axis="X")의 맞배(박공) 지붕 -> 동쪽 정면(E)에 삼각 박공면과 가로 3분할 창 노출
    #       - 남쪽 측면(S, 카메라 좌측면) 동반부에 소형 경사 차양이 달린 출입문과 서반부 소형 창 노출
    #       - 세로 판벽(wood_door + 수직 쫄대)과 얕은 기단(-0.60m)
    ex_s0, ex_s1, ey_s0, ey_s1 = w_to_local_box(18.20, 23.80, -147.50, -141.30, cx, cz)
    seave_z = 2.65
    sridge_z = 3.85
    b.add_box(ex_s0 - 0.04, ex_s1 + 0.04, ey_s0 - 0.04, ey_s1 + 0.04, -0.60, 0.00, "granite_dark", 1.6)
    b.add_box(ex_s0 - 0.02, ex_s1 + 0.02, ey_s0 - 0.02, ey_s1 + 0.02, 0.00, 0.24, "granite", 1.4)
    b.add_box(ex_s0, ex_s1, ey_s0, ey_s1, 0.24, seave_z, "wood_door", 1.2)
    sw_shed = ex_s1 - ex_s0
    sd_shed = ey_s1 - ey_s0
    for ix_b in range(1, 12):
        xb_s = ex_s0 + sw_shed * (ix_b / 12.0)
        b.add_box(xb_s - 0.025, xb_s + 0.025, ey_s0 - 0.025, ey_s0, 0.24, seave_z, "wood_door", 0.8)
        b.add_box(xb_s - 0.025, xb_s + 0.025, ey_s1, ey_s1 + 0.025, 0.24, seave_z, "wood_door", 0.8)
    for iy_b in range(1, 13):
        yb_s = ey_s0 + sd_shed * (iy_b / 13.0)
        b.add_box(ex_s0 - 0.025, ex_s0, yb_s - 0.025, yb_s + 0.025, 0.24, seave_z, "wood_door", 0.8)
        b.add_box(ex_s1, ex_s1 + 0.025, yb_s - 0.025, yb_s + 0.025, 0.24, seave_z, "wood_door", 0.8)

    # 동쪽 박공 정면(E) 중앙 가로 3분할 창 (p188_isolation_ward.png 우측 끝 맞배 부속동 박공면 실물!)
    add_timber_window(b, "E", ex_s1, ey_s0 + sd_shed * 0.50, 1.18, 1.98, 1.48, panes_x=3, panes_z=2, frame_mk="clapboard_trim", casing_w=0.04)
    # 남쪽 측면(S) 동반부 출입문 + 상부 소형 경사 차양 + 서반부 소형 창 (p188_isolation_ward.png 실물!)
    door_sx = ex_s0 + sw_shed * 0.72
    add_timber_window(b, "S", ey_s0, door_sx, 0.26, 2.08, 0.96, panes_x=1, panes_z=2, is_door=True, frame_mk="clapboard_trim", casing_w=0.04)
    b.add_prism_yz(
        [(ey_s0 - 0.58, 2.06), (ey_s0 + 0.02, 2.26), (ey_s0 + 0.02, 2.32), (ey_s0 - 0.58, 2.12)],
        door_sx - 0.68, door_sx + 0.68, "slate_roof", tile_m=1.4,
    )
    add_timber_window(b, "S", ey_s0, ex_s0 + sw_shed * 0.25, 1.32, 1.98, 0.78, panes_x=2, panes_z=1, frame_mk="clapboard_trim", casing_w=0.035)

    # 동서 용마루 맞배(박공) 지붕 (동쪽 박공면 노출)
    add_gable_roof(
        b, ex_s0, ex_s1, ey_s0, ey_s1, seave_z, sridge_z,
        ridge_axis="X", overhang_side=0.34, overhang_end=0.32,
        mat_roof="slate_roof", mat_ridge="copper_trim",
        mat_gable="wood_door", mat_barge="clapboard_trim",
        fill_gable_ends=(True, True),
    )

    return b.build_object(col, parent=parent_root)


# ---------------------------------------------------------------------------
# 9. iso_1908.glb (2~5기 증축·이전 전염병실 공용 40.0 × 10.5m 표준 격리병동 — 과대 통스커트·첨탑 정돈)
# ---------------------------------------------------------------------------
def build_iso_1908_generic(r1, mats, col, parent_root=None, world_offset=(0, 0)):
    """
    inf_ward_ne_1911(2기) 및 keijo_inf_w_1931(3~5기)이 참조하는 iso_1908.glb(40.0 × 10.5m).
    기존 -4.40m 통스커트와 2.05m 과장 첨탑을 제거하고, 얕은 매립 기단(-0.65m)과 단정한 환기 소탑으로 정돈한다.
    """
    hx, hy = 20.0, 5.25
    eave_z, ridge_z = 3.95, 6.20
    b = ArchMeshBuilder("Iso1908Generic_01", mats)

    b.add_box(-hx - 0.08, hx + 0.08, -hy - 0.08, hy + 0.08, -0.65, 0.00, "granite_dark", 1.8)
    b.add_box(-hx - 0.04, hx + 0.04, -hy - 0.04, hy + 0.04, 0.00, 0.70, "plinth_brick", 1.25)
    b.add_box(-hx - 0.08, hx + 0.08, -hy - 0.08, hy + 0.08, 0.70, 0.84, "granite", 1.8)
    b.add_box(-hx, hx, -hy, hy, 0.84, eave_z - 0.20, "red_brick", 1.35)
    b.add_box(-hx - 0.12, hx + 0.12, -hy - 0.12, hy + 0.12, eave_z - 0.20, eave_z, "granite", 1.8)

    span = 40.0 - 3.2
    for i in range(13):
        wx = -span * 0.5 + span * (i / 12.0)
        add_masonry_window_crisp(b, "S", -hy, wx, 1.26, 3.44, 1.08, keystone=False, panes_x=2, panes_z=4)
        add_masonry_window_crisp(b, "N", hy, wx, 1.26, 3.44, 1.08, keystone=False, panes_x=2, panes_z=4)
    for face, ex in (("W", -hx), ("E", hx)):
        add_masonry_window_crisp(b, face, ex, 0.0, 0.86, 3.42, 1.32, keystone=True, panes_x=2, panes_z=3, is_door=True)
        for wy in (-2.7, 2.7):
            add_masonry_window_crisp(b, face, ex, wy, 1.26, 3.44, 1.02, keystone=False, panes_x=2, panes_z=4)

    b.add_hip_roof(-hx, hx, -hy, hy, eave_z, ridge_z, "slate_roof", "copper_trim", overhang=0.42)
    for vx in (-9.5, 9.5):
        add_iso_ridge_ventilator(b, vx, 0.0, ridge_z)
    b.add_box(4.8 - 0.34, 4.8 + 0.34, 0.5, 1.2, eave_z + 0.4, ridge_z + 0.92, "red_brick", 1.1)
    b.add_box(4.8 - 0.40, 4.8 + 0.40, 0.44, 1.26, ridge_z + 0.92, ridge_z + 1.05, "granite", 1.2)

    return b.build_object(col, parent=parent_root)


# ---------------------------------------------------------------------------
# 10. kitchen_1908.glb (취사장·식당·식품저장실·기관실 + 동측 6척 개방 복도 + 남단 보일러 연돌)
# ---------------------------------------------------------------------------
def build_kitchen_1908(r1, mats, col, parent_root=None, world_offset=(0, 0)):
    cx = -57.855 - world_offset[0]
    cz = -54.445 - world_offset[1]

    hx0, hx1, hy0, hy1 = w_to_local_box(-63.30, -54.23, -71.71, -37.18, cx, cz)
    vx0, vx1, vy0, vy1 = w_to_local_box(-54.23, -52.41, -71.71, -37.18, cx, cz)

    b = ArchMeshBuilder("Kitchen1908_01", mats)
    eave_z = 3.80
    ridge_z = 5.80
    ver_eave_z = 2.92

    # 서측 본채 (30 × 114척): 잡1 汽罐室断面 도면과 같이 지면 접지 줄기초 기단(-0.65m 얕은 매립 여유) + 하부 세로 징두리판벽 + 상부 하견판벽
    b.add_box(hx0 - 0.06, hx1 + 0.04, hy0 - 0.06, hy1 + 0.06, -0.65, 0.00, "granite_dark", 1.8)
    b.add_box(hx0 - 0.04, hx1 + 0.03, hy0 - 0.04, hy1 + 0.04, 0.00, 0.58, "plinth_brick", 1.25)
    b.add_box(hx0 - 0.06, hx1 + 0.04, hy0 - 0.06, hy1 + 0.06, 0.58, 0.72, "granite", 1.6)
    b.add_box(hx0, hx1, hy0, hy1, 0.72, 1.32, "clapboard_trim", 1.2)
    b.add_box(hx0, hx1, hy0, hy1, 1.32, eave_z - 0.16, "clapboard", 1.30)
    b.add_box(hx0 - 0.08, hx1 + 0.08, hy0 - 0.08, hy1 + 0.08, eave_z - 0.16, eave_z, "clapboard_trim", 1.5)

    for wy_b in (hy0 + 1.8, hy0 + 3.8, hy0 + 5.8):
        add_timber_window(b, "W", hx0, wy_b, 1.34, 3.24, 1.05, panes_x=2, panes_z=3)
    add_timber_window(b, "W", hx0, hy0 + 7.8, 0.74, 3.10, 1.25, panes_x=2, panes_z=2, is_door=True)
    for k_c in range(8):
        wy_c = hy0 + 10.6 + k_c * 2.22
        add_timber_window(b, "W", hx0, wy_c, 1.34, 3.24, 1.55, panes_x=3, panes_z=3)
    for wy_n in (hy1 - 4.0, hy1 - 1.7):
        add_timber_window(b, "W", hx0, wy_n, 1.34, 3.24, 1.55, panes_x=3, panes_z=3)

    hxm = 0.5 * (hx0 + hx1)
    add_timber_window(b, "S", hy0, hxm, 0.74, 3.28, 2.10, panes_x=2, panes_z=3, is_door=True)
    for dx_s in (-2.75, 2.75):
        add_timber_window(b, "S", hy0, hxm + dx_s, 1.34, 3.24, 1.10, panes_x=2, panes_z=3)

    for dx_n in (-2.30, 2.30):
        add_timber_window(b, "N", hy1, hxm + dx_n, 1.34, 3.24, 1.35, panes_x=3, panes_z=3)

    for k_e in range(10):
        wy_e = hy0 + 2.0 + k_e * 3.35
        is_d = k_e in (1, 5, 9)
        add_timber_window(b, "E", hx1, wy_e, 0.74 if is_d else 1.34, 3.18, 1.25, panes_x=2, panes_z=3, is_door=is_d)

    b.add_hip_roof(hx0, hx1, hy0, hy1, eave_z, ridge_z, "slate_roof", "copper_trim", overhang=0.34)

    # 동측 6척 개방 회랑 (잡1 廊下断面: 통스커트 제거 -> 독립 초석 + 목조 기둥 열 + 개방 마루)
    n_cols = 19
    col_step = (vy1 - vy0) / n_cols
    b.add_box(vx0, vx1, vy0, vy1, 0.56, 0.68, "clapboard_trim", 1.6)
    b.add_box(vx0 + 0.08, vx1 - 0.14, vy0 + 0.04, vy1 - 0.04, 0.68, 0.79, "wood_door", 1.8)
    px_col = vx1 - 0.10
    for ic in range(n_cols + 1):
        py_c = vy0 + ic * col_step
        py_a = max(vy0, py_c - 0.14)
        py_b = min(vy1, py_c + 0.14)
        b.add_box(px_col - 0.13, px_col + 0.10, py_a, py_b, -0.75, 0.56, "granite", 1.2)
        b.add_box(px_col - 0.07, px_col + 0.07, max(vy0, py_c - 0.07), min(vy1, py_c + 0.07), 0.68, ver_eave_z - 0.12, "clapboard_trim", 1.0)
        b.add_oriented_cylinder((px_col - 0.04, py_c, 2.35), (hx1 + 0.05, py_c, 3.35), 0.045, 0.045, 6, "clapboard_trim", False)
    b.add_box(px_col - 0.09, px_col + 0.09, vy0, vy1, ver_eave_z - 0.12, ver_eave_z + 0.02, "clapboard_trim", 1.4)
    vx_eave = vx1 + 0.24
    b.add_prism_xz(
        [(hx1 - 0.05, 3.62), (vx_eave, ver_eave_z), (vx_eave, ver_eave_z + 0.09), (hx1 - 0.05, 3.72)],
        vy0 - 0.20, vy1 + 0.20, "slate_roof", tile_m=2.2,
    )

    # 남단 기관실 보일러 연돌 (p188_right_side_view.png 배경 고연돌 실물 확인!)
    ch_wx, ch_wz = -58.65, -40.50
    ch_bx = ch_wx - cx
    ch_by = -(ch_wz - cz)
    b.add_box(ch_bx - 0.95, ch_bx + 0.95, ch_by - 0.95, ch_by + 0.95, 0.72, 6.65, "red_brick", 1.3)
    b.add_box(ch_bx - 1.06, ch_bx + 1.06, ch_by - 1.06, ch_by + 1.06, 6.65, 6.95, "granite", 1.4)
    b.add_box(ch_bx - 0.82, ch_bx + 0.82, ch_by - 0.82, ch_by + 0.82, 6.95, 7.35, "plinth_brick", 1.2)
    b.add_cylinder(ch_bx, ch_by, 7.35, 14.22, 0.68, 0.50, 16, "plinth_brick", tile_m=1.5, smooth=True)
    for ring_z, ring_r in ((9.50, 0.66), (11.80, 0.60), (13.95, 0.56)):
        b.add_cylinder(ch_bx, ch_by, ring_z - 0.07, ring_z + 0.07, ring_r + 0.03, ring_r + 0.03, 16, "copper_trim", smooth=True)
    b.add_cylinder(ch_bx, ch_by, 14.22, 14.50, 0.58, 0.54, 16, "granite_dark", smooth=True)
    b.add_cylinder(ch_bx, ch_by, 14.50, 14.62, 0.36, 0.36, 12, "shadow_void", smooth=False)

    return b.build_object(col, parent=parent_root)


# ---------------------------------------------------------------------------
# 11. daehan_main_side_ramps_1908.glb
# ---------------------------------------------------------------------------
def build_daehan_main_side_ramps_1908(r1, mats, col, parent_root=None, world_offset=(0, 0)):
    cx = 1.01 - world_offset[0]
    cz = -5.435 - world_offset[1]

    b = ArchMeshBuilder("DaehanMainSideRamps1908_01", mats)
    ramps = [
        ("W", -26.11, -21.78, -6.46, -4.41),
        ("E",  23.85,  28.13, -6.46, -4.41),
    ]
    h_outer = 0.05
    h_inner = 1.15
    parapet_dh = 0.35
    cheek_t = 0.24
    landing_w = 0.92
    skirt_z = -0.80

    for side, wx0, wx1, wz0, wz1 in ramps:
        bx0, bx1, by0, by1 = w_to_local_box(wx0, wx1, wz0, wz1, cx, cz)
        ry0, ry1 = by0 + cheek_t, by1 - cheek_t

        if side == "W":
            x_land = bx1 - landing_w
            b.add_prism_xz(
                [(bx0, skirt_z), (bx1, skirt_z), (bx1, h_inner - 0.12), (x_land, h_inner - 0.12), (bx0, h_outer - 0.12)],
                ry0, ry1, "granite_dark", tile_m=1.8,
            )
            b.add_prism_xz(
                [(bx0, h_outer - 0.12), (x_land, h_inner - 0.12), (bx1, h_inner - 0.12),
                 (bx1, h_inner + 0.02), (x_land, h_inner + 0.02), (bx0, h_outer + 0.04)],
                ry0, ry1, "granite", tile_m=1.4,
            )
            for cy_a, cy_b in ((by0, ry0), (ry1, by1)):
                b.add_prism_xz(
                    [(bx0, skirt_z), (bx1, skirt_z), (bx1, h_inner + parapet_dh),
                     (x_land, h_inner + parapet_dh), (bx0, h_outer + parapet_dh)],
                    cy_a, cy_b, "granite", tile_m=1.4,
                )
                b.add_box(bx0, bx0 + 0.34, cy_a - 0.02, cy_b + 0.02, skirt_z, h_outer + parapet_dh + 0.12, "granite", 1.2)
        else:
            x_land = bx0 + landing_w
            b.add_prism_xz(
                [(bx0, skirt_z), (bx1, skirt_z), (bx1, h_outer - 0.12), (x_land, h_inner - 0.12), (bx0, h_inner - 0.12)],
                ry0, ry1, "granite_dark", tile_m=1.8,
            )
            b.add_prism_xz(
                [(bx0, h_inner - 0.12), (x_land, h_inner - 0.12), (bx1, h_outer - 0.12),
                 (bx1, h_outer + 0.04), (x_land, h_inner + 0.02), (bx0, h_inner + 0.02)],
                ry0, ry1, "granite", tile_m=1.4,
            )
            for cy_a, cy_b in ((by0, ry0), (ry1, by1)):
                b.add_prism_xz(
                    [(bx0, skirt_z), (bx1, skirt_z), (bx1, h_outer + parapet_dh),
                     (x_land, h_inner + parapet_dh), (bx0, h_inner + parapet_dh)],
                    cy_a, cy_b, "granite", tile_m=1.4,
                )
                b.add_box(bx1 - 0.34, bx1, cy_a - 0.02, cy_b + 0.02, skirt_z, h_outer + parapet_dh + 0.12, "granite", 1.2)

    return b.build_object(col, parent=parent_root)


def build_single_and_export(glb_stem, builder_fn, r1):
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection(f"Col_{glb_stem}")
    root = bpy.data.objects.new(f"{glb_stem}_Root", None)
    col_root.objects.link(root)

    obj = builder_fn(r1, mats, col_root, parent_root=root, world_offset=(0.0, 0.0))
    return export_glb_only(glb_stem, root, [obj])


def main():
    r1 = load_r1_measurements()
    results = {}

    targets = [
        ("corridor_kitchen_1908", build_corridor_kitchen_1908),
        ("corridor_x_mid_1908", build_corridor_x_mid_1908),
        ("ne_aux_1908", build_ne_aux_1908),
        ("corridor_w_1908", build_corridor_w_1908),
        ("corridor_e_1908", build_corridor_e_1908),
        ("corridor_w", lambda _r1, mats, col, parent_root=None, world_offset=(0, 0): build_corridor_ext_generic(106.8, "corridor_w", mats, col, parent_root)),
        ("corridor_e", lambda _r1, mats, col, parent_root=None, world_offset=(0, 0): build_corridor_ext_generic(86.8, "corridor_e", mats, col, parent_root)),
        ("iso_1908_orig", build_iso_1908_orig),
        ("iso_1908", build_iso_1908_generic),
        ("kitchen_1908", build_kitchen_1908),
        ("daehan_main_side_ramps_1908", build_daehan_main_side_ramps_1908),
    ]

    for stem, fn in targets:
        info = build_single_and_export(stem, fn, r1)
        results[stem] = info
        print(f"[W2-support] Exported {stem}.glb ({info['glb_bytes']//1024} KB, {info['verts']} verts, {info['polys']} polys)")

    out_summary = os.path.join(W2_OUT_DIR, "support_export_summary.json")
    with open(out_summary, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"[W2-support] Completed all {len(results)} support GLBs -> {out_summary}")


if __name__ == "__main__":
    main()
