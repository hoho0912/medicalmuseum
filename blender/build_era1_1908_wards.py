#!/usr/bin/env python3
"""
1~3기(1908~1934) 대한의원 동·서 제1·2·3호 병실 6종 및 2기 증축 공용 병동 2종(총 8종) Blender GLB 제작 스크립트 (작업 W2).

근거 자료 (우선순위):
  1. 1908 개원기념 사진첩 실물 사진:
     - p188_rear_panorama.png (서 제3호·동 제3호 병실 북면: 박공 포치 지붕 없는 일직선 우진각 처마선과 노출 계단,
       독립 동바리 기둥 열과 트인 마루 밑 그늘 공간, 기둥 주간 2짝 쌍창 배열, 낮은 환기 캡과 동편 굴뚝)
     - p188_right_side_view.png (동 제1·2·3호 병실 측면·지붕: 목조 하견판벽, 지면에 닿는 외측 부속동 기단 벽체,
       단정한 지붕 위 소형 환기구 비례)
     - p188_isolation_ward.png (좌측 동 제3호 병실 북면: 독립 동바리 기둥 열과 그 사이 트인 마루 밑 공간,
       주간별 연속 쌍창 및 낮고 단정한 지붕 환기구)
  2. 1차 도면 및 R1 정밀 실측 JSON:
     - out/era1_blueprint_audit_20261212/r1_blueprint/measurements.json (외곽 평면 치수 정밀도 0.000m 및 주회랑 무침범 유지)
     - nak_0000037040.jpg (병1 병실 원설계도: 建圖·平面圖·床伏圖·小屋伏圖 — 床伏圖의 본채·복도 독립 동바리 초석 격자와 박공 지붕 없는 북측 노출 계단 확인)
     - report3 p-190.png / p-191.png / p-194.png / 1911 本53
     - 2017 발굴보고서(ex2017): 병동 줄기초 및 1층 마루 높이 0.5~1.0m
  3. 합격·표기 기준: 블렌더_지시문_합격기준.md v1.0.10 (흑백 사진으로는 색과 재질을 바꾸지 않고 기존 재질·색상을 그대로 유지)
"""
import json
import math
import os
import sys
import bpy

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(THIS_DIR)
sys.path.insert(0, THIS_DIR)

import arch_lib
arch_lib.TEX_DIR = "/Users/hosan_korea/Work/projects/youtube/daehan_uiwon/blender/textures"

from arch_lib import (
    ArchMeshBuilder,
    build_shared_materials,
    clear_scene,
    ensure_collection,
    setup_studio,
)

MEASUREMENTS_PATH = os.path.join(
    BASE_DIR, "out", "era1_blueprint_audit_20261212", "r1_blueprint", "measurements.json"
)
MODELS_DIR = os.path.join(BASE_DIR, "viewer", "assets", "models")
W2_OUT_DIR = os.path.join(BASE_DIR, "out", "struct_fix_20261214", "w2_models")
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(W2_OUT_DIR, exist_ok=True)

WARD_TARGETS = [
    ("ward_w1", "ward_1908_t1_w", "t1", "W"),
    ("ward_e1", "ward_1908_t1_e", "t1", "E"),
    ("ward_w2", "ward_1908_t2_w", "t2", "W"),
    ("ward_e2", "ward_1908_t2_e", "t2", "E"),
    ("ward_w3", "ward_1908_t3_w", "t3", "W"),
    ("ward_e3", "ward_1908_t3_e", "t3", "E"),
]


def load_ward_measurements():
    with open(MEASUREMENTS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    by_id = {s["id"]: s for s in data["structures"]}
    out = {}
    for wid, _, _, _ in WARD_TARGETS:
        if wid not in by_id:
            raise KeyError(f"{wid} not found in {MEASUREMENTS_PATH}")
        out[wid] = by_id[wid]
    return out


def world_rect_to_local(sub, cx, cz):
    """Convert world [x_min, x_max, z_min, z_max] to Blender local (bx0, bx1, by0, by1)."""
    bx0 = sub["x_min"] - cx
    bx1 = sub["x_max"] - cx
    by0 = -(sub["z_max"] - cz)
    by1 = -(sub["z_min"] - cz)
    return bx0, bx1, by0, by1


def add_slate_hip_roof(b: ArchMeshBuilder, x0, x1, y0, y1, z_eave, z_ridge, overhang=0.44, flush_x=None):
    """
    1908 개원 사진(p188_right_side_view / p188_rear_panorama) 및 병1 小屋伏圖 기준
    우진각(모임지붕) 슬레이트 지붕 + 처마 반자 + 용마루·추녀마루 띠.
    flush_x='min'/'max' 시 주회랑 접속단 처마만 주회랑 지붕과 맞닿는 선(0.05m)으로 정돈해 주회랑 내부 관통을 방지한다.
    """
    oh_x0 = 0.05 if flush_x == "min" else overhang
    oh_x1 = 0.05 if flush_x == "max" else overhang
    lx0, lx1 = x0 - oh_x0, x1 + oh_x1
    ly0, ly1 = y0 - overhang, y1 + overhang
    w = lx1 - lx0
    d = ly1 - ly0
    cx = 0.5 * (lx0 + lx1)
    cy = 0.5 * (ly0 + ly1)

    ring_s0, ring_s1 = ly0 + 0.02, min(y0 + 0.05, cy - 0.1)
    ring_n0, ring_n1 = max(y1 - 0.05, cy + 0.1), ly1 - 0.02
    ring_w0, ring_w1 = lx0 + 0.02, min(x0 + 0.05, cx - 0.1)
    ring_e0, ring_e1 = max(x1 - 0.05, cx + 0.1), lx1 - 0.02
    for ya, yb in ((ring_s0, ring_s1), (ring_n0, ring_n1)):
        b.add_box(lx0 + 0.02, lx1 - 0.02, ya, yb, z_eave - 0.14, z_eave - 0.01, "white_plaster", 1.8)
    for xa, xb in ((ring_w0, ring_w1), (ring_e0, ring_e1)):
        b.add_box(xa, xb, ring_s1, ring_n0, z_eave - 0.14, z_eave - 0.01, "white_plaster", 1.8)

    for ya, yb in ((ly0, ly0 + 0.12), (ly1 - 0.12, ly1)):
        b.add_box(lx0, lx1, ya, yb, z_eave - 0.01, z_eave + 0.06, "copper_trim", 1.6)
    for xa, xb in ((lx0, lx0 + 0.12), (lx1 - 0.12, lx1)):
        b.add_box(xa, xb, ly0 + 0.12, ly1 - 0.12, z_eave - 0.01, z_eave + 0.06, "copper_trim", 1.6)

    z_base = z_eave + 0.06
    u_scale = 2.8
    SW = (lx0, ly0, z_base)
    SE = (lx1, ly0, z_base)
    NE = (lx1, ly1, z_base)
    NW = (lx0, ly1, z_base)

    if w >= d:
        inset = min(d * 0.50, w * 0.46)
        RL = (lx0 + inset, cy, z_ridge)
        RR = (lx1 - inset, cy, z_ridge)
        b.add_quad_uv(SW, SE, RR, RL, "slate_roof", (0, 0), (w / u_scale, 0), ((w - inset) / u_scale, 2.0), (inset / u_scale, 2.0))
        b.add_quad_uv(NE, NW, RL, RR, "slate_roof", (0, 0), (w / u_scale, 0), ((w - inset) / u_scale, 2.0), (inset / u_scale, 2.0))
        b.add_tri_uv(NW, SW, RL, "slate_roof", (0, 0), (d / u_scale, 0), (d / u_scale * 0.5, 2.0))
        b.add_tri_uv(SE, NE, RR, "slate_roof", (0, 0), (d / u_scale, 0), (d / u_scale * 0.5, 2.0))

        if RR[0] - RL[0] > 0.08:
            b.add_oriented_cylinder(
                (RL[0] - 0.06, cy, z_ridge + 0.07),
                (RR[0] + 0.06, cy, z_ridge + 0.07),
                0.085, 0.085, 6, "clapboard_trim", smooth=False,
            )
            b.add_oriented_cylinder(
                (RL[0] - 0.08, cy, z_ridge + 0.15),
                (RR[0] + 0.08, cy, z_ridge + 0.15),
                0.065, 0.065, 6, "copper_trim", smooth=False,
            )
        hip_pairs = ((RL, SW), (RL, NW), (RR, SE), (RR, NE))
    else:
        inset = min(w * 0.50, d * 0.46)
        RS = (cx, ly0 + inset, z_ridge)
        RN = (cx, ly1 - inset, z_ridge)
        b.add_quad_uv(SE, NE, RN, RS, "slate_roof", (0, 0), (d / u_scale, 0), ((d - inset) / u_scale, 2.0), (inset / u_scale, 2.0))
        b.add_quad_uv(NW, SW, RS, RN, "slate_roof", (0, 0), (d / u_scale, 0), ((d - inset) / u_scale, 2.0), (inset / u_scale, 2.0))
        b.add_tri_uv(SW, SE, RS, "slate_roof", (0, 0), (w / u_scale, 0), (w / u_scale * 0.5, 2.0))
        b.add_tri_uv(NE, NW, RN, "slate_roof", (0, 0), (w / u_scale, 0), (w / u_scale * 0.5, 2.0))

        if RN[1] - RS[1] > 0.08:
            b.add_oriented_cylinder(
                (cx, RS[1] - 0.06, z_ridge + 0.07),
                (cx, RN[1] + 0.06, z_ridge + 0.07),
                0.085, 0.085, 6, "clapboard_trim", smooth=False,
            )
            b.add_oriented_cylinder(
                (cx, RS[1] - 0.08, z_ridge + 0.15),
                (cx, RN[1] + 0.08, z_ridge + 0.15),
                0.065, 0.065, 6, "copper_trim", smooth=False,
            )
        hip_pairs = ((RS, SW), (RS, SE), (RN, NW), (RN, NE))

    for p_top, p_bot in hip_pairs:
        b.add_oriented_cylinder(
            (p_top[0], p_top[1], p_top[2] + 0.06),
            (p_bot[0], p_bot[1], p_bot[2] + 0.06),
            0.068, 0.068, 6, "clapboard_trim", smooth=False,
        )
        b.add_oriented_cylinder(
            (p_top[0], p_top[1], p_top[2] + 0.13),
            (p_bot[0], p_bot[1], p_bot[2] + 0.13),
            0.052, 0.052, 6, "copper_trim", smooth=False,
        )


def add_slate_gable_roof_ew(b: ArchMeshBuilder, x0, x1, y0, y1, z_eave, z_ridge, overhang_y=0.22):
    """동서 방향 용마루를 갖는 연결목(渡廊下) 양쪽 맞배 슬레이트 지붕."""
    ly0, ly1 = y0 - overhang_y, y1 + overhang_y
    cy = 0.5 * (y0 + y1)
    b.add_box(x0, x1, ly0, ly1, z_eave - 0.06, z_eave + 0.02, "white_plaster", 1.6)
    b.add_prism_yz(
        [(ly0, z_eave + 0.02), (ly0, z_eave + 0.10), (cy, z_ridge + 0.08), (cy, z_ridge)],
        x0, x1, "slate_roof", 2.0,
    )
    b.add_prism_yz(
        [(cy, z_ridge), (cy, z_ridge + 0.08), (ly1, z_eave + 0.10), (ly1, z_eave + 0.02)],
        x0, x1, "slate_roof", 2.0,
    )
    b.add_oriented_cylinder(
        (x0, cy, z_ridge + 0.11),
        (x1, cy, z_ridge + 0.11),
        0.065, 0.065, 6, "copper_trim", smooth=False,
    )


def add_open_pier_underfloor(
    b: ArchMeshBuilder,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_floor: float = 0.78,
    y_corridor_split: float = None,
    pier_spacing_x: float = 1.82,
    pier_bot: float = -0.80,
    flush_x: str = None,
):
    """
    p188_rear_panorama.png · p188_isolation_ward.png · 병1 床伏圖 실물 기준
    본채 및 북측 복도 마루 하부 독립 동바리 기둥(piers/posts) 열 + 깊숙이 트인 어두운 마루 밑 공간.
      - 기존 -4.40m 암회색 통스커트 상자 및 외벽 벽돌 통벽 완전 제거
      - 기둥 주간마다 개별 화강석 초석(z: pier_bot .. +0.18m)과 동바리 기둥(z: +0.18 .. z_floor - 0.12m) 배치
      - 마루 테두리 토대·멍에 보(z: z_floor - 0.12 .. z_floor) 및 안쪽으로 1.05m 이상 후퇴된 어두운 마루 밑 코어(shadow_void) 배치
    """
    w = x1 - x0
    d = y1 - y0
    nx = max(2, int(round(w / pier_spacing_x)))
    step_x = w / nx

    y_rows = [y0 + 0.15, y1 - 0.15]
    if y_corridor_split is not None and (y0 + 1.0) < y_corridor_split < (y1 - 0.8):
        y_rows.append(y_corridor_split)
    if d >= 6.0:
        y_mid_s = 0.5 * (y0 + (y_corridor_split if y_corridor_split is not None else y1))
        y_rows.append(y_mid_s)

    for ix in range(nx + 1):
        if ix == 0:
            px = x0 + (0.14 if flush_x == "min" else 0.16)
        elif ix == nx:
            px = x1 - (0.14 if flush_x == "max" else 0.16)
        else:
            px = x0 + ix * step_x

        for py in y_rows:
            # 개별 초석 (footing: pier_bot .. +0.18m, 지면 접지 기준선 y=0.0m 통과)
            fx0 = max(x0 if flush_x == "min" else x0 - 0.02, px - 0.14)
            fx1 = min(x1 if flush_x == "max" else x1 + 0.02, px + 0.14)
            fy0 = max(y0 - 0.02, py - 0.14)
            fy1 = min(y1 + 0.02, py + 0.14)
            b.add_box(fx0, fx1, fy0, fy1, pier_bot, 0.18, "granite", 1.2)
            # 상부 동바리 기둥 (post: +0.18 .. z_floor - 0.12m)
            px0_p = max(x0 if flush_x == "min" else x0 - 0.01, px - 0.10)
            px1_p = min(x1 if flush_x == "max" else x1 + 0.01, px + 0.10)
            b.add_box(px0_p, px1_p, py - 0.10, py + 0.10, 0.18, z_floor - 0.12, "plinth_brick", 1.1)

    # 마루 밑 둘레 멍에·장선 테두리 보 (z_floor - 0.12 .. z_floor)
    beam_h0 = z_floor - 0.12
    for ya, yb in ((y0, y0 + 0.22), (y1 - 0.22, y1)):
        b.add_box(x0, x1, ya, yb, beam_h0, z_floor, "clapboard_trim", 1.5)
    for xa, xb in ((x0, x0 + 0.22), (x1 - 0.22, x1)):
        b.add_box(xa, xb, y0 + 0.22, y1 - 0.22, beam_h0, z_floor, "clapboard_trim", 1.5)

    # 안쪽으로 깊숙이 후퇴된 어두운 마루 밑 공간 코어 (기둥 사이로 트인 어두운 그늘 형성, 절벽 노출 방지)
    inset_x = min(1.10, w * 0.22)
    inset_y = min(1.05, d * 0.22)
    if (x1 - inset_x) - (x0 + inset_x) > 0.4 and (y1 - inset_y) - (y0 + inset_y) > 0.4:
        b.add_box(
            x0 + inset_x,
            x1 - inset_x,
            y0 + inset_y,
            y1 - inset_y,
            -0.25,
            beam_h0,
            "shadow_void",
            1.5,
        )
    # 마루 하부 수평 반자판 (기둥 위를 덮어 마루 밑 그늘 천장 마감)
    b.add_box(x0 + 0.08, x1 - 0.08, y0 + 0.08, y1 - 0.08, beam_h0 - 0.03, beam_h0, "shadow_void", 1.8)


def add_grounded_annex_plinth(
    b: ArchMeshBuilder,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_top: float = 0.72,
    embed_bot: float = -0.60,
    vent_spacing: float = 2.4,
):
    """
    외측 便所及浴室 부속동 전용 기단 벽체:
    p188_rear_panorama.png 및 p188_right_side_view.png 실물과 같이 지면에 닿는 기단 벽체를 유지하되,
    과대한 -4.40m 통스커트 대신 y = -0.60m 얕은 매립 여유만 부여한다.
    """
    # 얕은 지중 매립 기단부 (-0.60 .. 0.00m) + 지상 하부 화강석 굽도리 (0.00 .. 0.24m)
    b.add_box(x0 - 0.04, x1 + 0.04, y0 - 0.04, y1 + 0.04, embed_bot, 0.00, "granite_dark", 1.8)
    b.add_box(x0 - 0.03, x1 + 0.03, y0 - 0.03, y1 + 0.03, 0.00, 0.24, "granite", 1.6)
    # 지상 벽돌 기단 몸체 (0.24 .. z_top - 0.14m)
    b.add_box(x0, x1, y0, y1, 0.24, z_top - 0.14, "plinth_brick", 1.3)
    # 상부 화강석 갑석 물끊기 (z_top - 0.14 .. z_top)
    b.add_box(x0 - 0.015, x1 + 0.015, y0 - 0.015, y1 + 0.015, z_top - 0.14, z_top, "granite", 1.8)

    w = x1 - x0
    d = y1 - y0
    if w >= 3.0:
        nv_x = max(1, int(w // vent_spacing))
        for i in range(nv_x):
            vx = x0 + w * ((i + 0.5) / nv_x)
            b.add_box(vx - 0.22, vx + 0.22, y0 - 0.04, y0 - 0.005, 0.30, 0.50, "granite", 1.0)
            b.add_box(vx - 0.16, vx + 0.16, y0 - 0.05, y0 - 0.015, 0.34, 0.46, "shadow_void", 1.0)
            b.add_box(vx - 0.22, vx + 0.22, y1 + 0.005, y1 + 0.04, 0.30, 0.50, "granite", 1.0)
            b.add_box(vx - 0.16, vx + 0.16, y1 + 0.015, y1 + 0.05, 0.34, 0.46, "shadow_void", 1.0)
    if d >= 3.8:
        nv_y = max(1, int(d // vent_spacing))
        for j in range(nv_y):
            vy = y0 + d * ((j + 0.5) / nv_y)
            b.add_box(x0 - 0.04, x0 - 0.005, vy - 0.22, vy + 0.22, 0.30, 0.50, "granite", 1.0)
            b.add_box(x0 - 0.05, x0 - 0.015, vy - 0.16, vy + 0.16, 0.34, 0.46, "shadow_void", 1.0)
            b.add_box(x1 + 0.005, x1 + 0.04, vy - 0.22, vy + 0.22, 0.30, 0.50, "granite", 1.0)
            b.add_box(x1 + 0.015, x1 + 0.05, vy - 0.16, vy + 0.16, 0.34, 0.46, "shadow_void", 1.0)


def add_corner_pilasters(b: ArchMeshBuilder, x0, x1, y0, y1, z0, z1, t=0.14, out=0.025, flush_x=None):
    """목조 하견판벽 모서리 수직 코너 트림 기둥 (flush_x='min'/'max' 시 주회랑 접속면 돌출 0.000m)."""
    ox0 = 0.0 if flush_x == "min" else out
    ox1 = 0.0 if flush_x == "max" else out
    b.add_box(x0 - ox0, x0 + t, y0 - out, y0 + t, z0, z1, "clapboard_trim", 1.4)
    b.add_box(x1 - t, x1 + ox1, y0 - out, y0 + t, z0, z1, "clapboard_trim", 1.4)
    b.add_box(x0 - ox0, x0 + t, y1 - t, y1 + out, z0, z1, "clapboard_trim", 1.4)
    b.add_box(x1 - t, x1 + ox1, y1 - t, y1 + out, z0, z1, "clapboard_trim", 1.4)


def add_timber_window(
    b: ArchMeshBuilder,
    face: str,
    wall_coord: float,
    u_center: float,
    z0: float,
    z1: float,
    width: float,
    panes_x: int = 2,
    panes_z: int = 4,
    is_door: bool = False,
    casing_w: float = 0.08,
):
    """
    목조 하견판벽 전용 창호·문 생성기.
    벽면으로부터 바깥쪽 +10.2cm 지점에 유리/문짝을 두고 +11.3~12.4cm에 창살을 배치해
    check_glb_coplanar --gate (min_gap=10cm)를 통과한다.
    """
    hw = width * 0.5
    u0, u1 = u_center - hw, u_center + hw

    def box_n(ua, ub, na, nb, za, zb, mk, tm=1.2):
        if face == "S":
            b.add_box(ua, ub, wall_coord - nb, wall_coord - na, za, zb, mk, tm)
        elif face == "N":
            b.add_box(ua, ub, wall_coord + na, wall_coord + nb, za, zb, mk, tm)
        elif face == "W":
            b.add_box(wall_coord - nb, wall_coord - na, ua, ub, za, zb, mk, tm)
        elif face == "E":
            b.add_box(wall_coord + na, wall_coord + nb, ua, ub, za, zb, mk, tm)

    if casing_w > 0.005:
        box_n(u0 - casing_w, u0, 0.005, 0.105, z0 - 0.02, z1 + 0.05, "clapboard_trim")
        box_n(u1, u1 + casing_w, 0.005, 0.105, z0 - 0.02, z1 + 0.05, "clapboard_trim")
        box_n(u0 - casing_w - 0.03, u1 + casing_w + 0.03, 0.005, 0.120, z1 + 0.05, z1 + 0.14, "white_plaster")
        if not is_door:
            box_n(u0 - casing_w - 0.03, u1 + casing_w + 0.03, 0.005, 0.122, z0 - 0.11, z0 - 0.02, "white_plaster")

    if is_door:
        z_mid = z0 + (z1 - z0) * 0.44
        box_n(u0, u1, 0.102, 0.114, z0, z_mid, "wood_door")
        box_n(u0, u1, 0.102, 0.112, z_mid + 0.01, z1, "glass")
    else:
        box_n(u0, u1, 0.102, 0.112, z0, z1, "glass")

    sash_mk = "wood_door" if is_door else "sash_white"
    st = 0.050
    box_n(u0, u0 + st, 0.113, 0.124, z0, z1, sash_mk)
    box_n(u1 - st, u1, 0.113, 0.124, z0, z1, sash_mk)
    box_n(u0 + st, u1 - st, 0.113, 0.124, z0, z0 + st, sash_mk)
    box_n(u0 + st, u1 - st, 0.113, 0.124, z1 - st, z1, sash_mk)

    if panes_x >= 2:
        for ix in range(1, panes_x):
            um = u0 + width * (ix / panes_x)
            mw = 0.036 if (is_door and ix == panes_x // 2) else 0.024
            box_n(um - mw * 0.5, um + mw * 0.5, 0.113, 0.123, z0 + st, z1 - st, sash_mk)
    if panes_z >= 2:
        for iz in range(1, panes_z):
            zm = z0 + (z1 - z0) * (iz / panes_z)
            mh = 0.040 if iz == panes_z // 2 else 0.022
            box_n(u0 + st, u1 - st, 0.113, 0.123, zm - mh * 0.5, zm + mh * 0.5, sash_mk)


def add_open_north_stair(b: ArchMeshBuilder, ex0: float, ex1: float, ey0: float, ey1: float, z_floor: float):
    """
    p188_rear_panorama.png · 병1 平面圖·床伏圖 실물 기준 북면 중앙 노출 출입 계단:
      - 박공 포치 지붕 및 상부 기둥 없음 -> 본채 북면 우진각 처마선이 끊김 없이 일직선으로 통과!
      - 마루(z_floor)에서 북쪽 마당(z=0.0m)으로 내려오면서 하단으로 살짝 벌어지는 사다리꼴 측면 뺨벽(cheek curbs)과 디딤단.
    """
    n_steps = 5
    y_start = ey0 + 0.02
    total_d = max(0.8, ey1 - y_start)
    step_d = total_d / n_steps
    max_flare = 0.20  # 마당 쪽 하단에서 좌우로 완만히 벌어지는 사다리꼴 계단

    # 지면 아래 얕은 계단 기초 (-0.45 .. 0.00m)
    b.add_box(ex0 - max_flare, ex1 + max_flare, y_start, ey1, -0.45, 0.00, "granite_dark", 1.4)

    for si in range(n_steps):
        t0 = si / n_steps
        t1 = (si + 1) / n_steps
        sy_a = y_start + t0 * total_d
        sy_b = y_start + t1 * total_d
        flare = max_flare * t1
        sz_top = z_floor * (1.0 - si / n_steps) - 0.03
        sz_top = max(0.12, sz_top)
        b.add_box(ex0 - flare + 0.08, ex1 + flare - 0.08, sy_a, sy_b, 0.00, sz_top, "granite", 1.3)
        # 양측 사다리꼴 경사 뺨벽(cheek curb, 디딤단보다 +10cm 높게 감싸 내려옴)
        curb_top = min(z_floor + 0.08, sz_top + 0.11)
        b.add_box(ex0 - flare - 0.04, ex0 - flare + 0.08, sy_a, sy_b, 0.00, curb_top, "granite", 1.2)
        b.add_box(ex1 + flare - 0.08, ex1 + flare + 0.04, sy_a, sy_b, 0.00, curb_top, "granite", 1.2)


def add_low_ridge_ventilator(b: ArchMeshBuilder, vx: float, cy: float, z_ridge: float, scale_h: float = 1.0):
    """
    p188_right_side_view.png · p188_isolation_ward.png 실물 비례의 낮고 단정한 지붕 환기 소탑(루버 캡):
    과장된 2.28m 교회 첨탑을 제거하고 전체 높이 약 0.68~0.80m의 단정한 사각 루버 환기구 + 낮은 피라미드 캡으로 제작한다.
    """
    hw_base = 0.24 * scale_h
    hw_body = 0.18 * scale_h
    z1 = z_ridge + 0.20 * scale_h
    z2 = z_ridge + 0.52 * scale_h
    z3 = z_ridge + 0.74 * scale_h
    b.add_box(vx - hw_base, vx + hw_base, cy - hw_base, cy + hw_base, z_ridge - 0.08, z1, "copper_trim", 1.0)
    b.add_box(vx - hw_body, vx + hw_body, cy - hw_body, cy + hw_body, z1, z2, "sash_white", 1.0)
    b.add_box(vx - hw_body * 0.65, vx + hw_body * 0.65, cy - hw_body - 0.015, cy + hw_body + 0.015, z1 + 0.05, z2 - 0.05, "shadow_void", 1.0)
    b.add_box(vx - hw_body - 0.015, vx + hw_body + 0.015, cy - hw_body * 0.65, cy + hw_body * 0.65, z1 + 0.05, z2 - 0.05, "shadow_void", 1.0)
    # 낮은 사각모임(피라미드) 지붕 캡 + 짧은 꼭지봉
    b.add_lathe(
        vx, cy, z2 - 0.01,
        [(hw_base * 1.18, 0.0), (hw_body * 0.55, (z3 - z2) * 0.72), (0.025, z3 - z2)],
        4, "copper_trim", False, rot_z=math.pi / 4,
    )
    b.add_cylinder(vx, cy, z3, z3 + 0.14 * scale_h, 0.022, 0.010, 6, "copper_trim")


def add_north_corridor_paired_windows(
    b: ArchMeshBuilder,
    mx0: float,
    mx1: float,
    my1: float,
    ex0: float,
    ex1: float,
    z_plinth: float,
    h_eave_main: float,
):
    """
    p188_rear_panorama.png · p188_isolation_ward.png · 병1 床伏圖/平面圖 기준 북면 복도 창호 배열:
    13개 등간격 3×3분할 임의 창호 대신, 6척(약 1.82m) 기둥 주간마다 수직 기둥선(mullion post)을 세우고
    각 주간 안에 2짝 쌍창(각 짝 2×3 격자 미서기 유리창)이 연속 배열되며 중앙 계단 출입구 칸이 명확히 구분되는 리듬으로 제작한다.
    """
    mw = mx1 - mx0
    em_cx = 0.5 * (ex0 + ex1)
    door_w = max(0.96, min(1.26, (ex1 - ex0) - 0.08))

    # 중앙 노출 계단 출입구 양개문 + 상부 고창(transom)
    add_timber_window(
        b, "N", my1, em_cx, z_plinth + 0.02, 3.26,
        width=door_w, panes_x=2, panes_z=3, is_door=True, casing_w=0.07,
    )
    # 출입구 양옆 수직 주간 기둥
    for px_d in (em_cx - door_w * 0.5 - 0.10, em_cx + door_w * 0.5 + 0.10):
        if mx0 + 0.15 < px_d < mx1 - 0.15:
            b.add_box(px_d - 0.055, px_d + 0.055, my1, my1 + 0.045, z_plinth, h_eave_main - 0.18, "clapboard_trim", 1.2)

    # 좌측 구간 [mx0 + 0.32 .. door_left] 및 우측 구간 [door_right .. mx1 - 0.32]을 6척(~1.82m) 기둥 주간으로 분할
    segments = [
        (mx0 + 0.34, em_cx - door_w * 0.5 - 0.22),
        (em_cx + door_w * 0.5 + 0.22, mx1 - 0.34),
    ]
    for seg_a, seg_b in segments:
        span = seg_b - seg_a
        if span < 1.10:
            continue
        n_bays = max(1, int(round(span / 1.82)))
        bay_w = span / n_bays
        for bi in range(n_bays + 1):
            px = seg_a + bi * bay_w
            b.add_box(px - 0.045, px + 0.045, my1, my1 + 0.038, z_plinth, h_eave_main - 0.18, "clapboard_trim", 1.2)
        for bi in range(n_bays):
            xa = seg_a + bi * bay_w
            xb = xa + bay_w
            xc = 0.5 * (xa + xb)
            # 주간 1칸 안의 2짝 쌍창 (좌·우 2짝이 좁은 중간 선대를 사이에 두고 나란히 배치)
            leaf_gap = 0.07
            leaf_w = max(0.48, min(0.76, (bay_w - 0.26 - leaf_gap) * 0.5))
            offset_u = leaf_w * 0.5 + leaf_gap * 0.5
            for sign in (-1.0, 1.0):
                add_timber_window(
                    b, "N", my1, xc + sign * offset_u,
                    1.64, 3.24, width=leaf_w, panes_x=2, panes_z=3, is_door=False, casing_w=0.03,
                )
            # 쌍창 상부를 하나로 묶는 주간 인방 띠
            b.add_box(xa + 0.06, xb - 0.06, my1 + 0.005, my1 + 0.125, 3.25, 3.35, "white_plaster", 1.4)
            b.add_box(xa + 0.06, xb - 0.06, my1 + 0.005, my1 + 0.125, 1.52, 1.63, "white_plaster", 1.4)


def build_single_ward_mesh(b: ArchMeshBuilder, spec: dict, ward_type: str, side: str):
    """
    measurements.json의 단일 병실 항목(spec)에서 sub_components를 직접 읽어
    1:1 로컬 메쉬를 생성한다. (외곽 평면 치수 정밀도 0.000m 및 주회랑 무침범 유지)
    """
    cx, cz = spec["cx"], spec["cz"]
    subs = {s["part"]: s for s in spec["sub_components"]}

    z_plinth = 0.78
    h_eave_main = 4.15
    h_ridge_main = 6.20
    h_eave_annex = 3.45
    h_ridge_annex = 4.85
    h_eave_link = 3.25
    h_ridge_link = 4.15

    # ------------------------------------------------------------------
    # 1. 본채 + 북측 복도 (main_ward_body: 79.14 × 31.71척 ≈ 24.0 × 9.6m)
    # ------------------------------------------------------------------
    mb = subs["main_ward_body"]
    mx0, mx1, my0, my1 = world_rect_to_local(mb, cx, cz)
    mw = mx1 - mx0
    md = my1 - my0

    inner_flush = "min" if side == "E" else "max"
    fx0 = mx0 if side == "E" else mx0 - 0.025
    fx1 = mx1 + 0.025 if side == "E" else mx1
    sx0 = mx0 if side == "E" else mx0 - 0.02
    sx1 = mx1 + 0.02 if side == "E" else mx1

    # 마루 아래 독립 동바리 기둥 열 및 깊숙이 트인 어두운 공간 (통스커트 제거!)
    y_corr_split = my1 - 1.98
    h_eave_corr = 3.56
    add_open_pier_underfloor(
        b, mx0, mx1, my0, my1,
        z_floor=z_plinth, y_corridor_split=y_corr_split,
        pier_spacing_x=1.82, pier_bot=-0.80, flush_x=inner_flush,
    )

    # 목조 하견판벽 본채(my0..y_corr_split, eave 4.15m) + 북측 복도(y_corr_split..my1, eave 3.56m) 분절 구성
    # (병1 小屋伏圖 및 p188_rear_panorama.png의 본채 우진각 지붕 아래 한 단 내려온 북측 복도 외쪽지붕 실물 재현!)
    b.add_box(mx0, mx1, my0, y_corr_split, z_plinth, h_eave_main - 0.18, "clapboard", 1.25)
    b.add_box(mx0, mx1, y_corr_split, my1, z_plinth, h_eave_corr - 0.14, "clapboard", 1.25)
    # 본채 처마 상인방 둘레 띠 (남·동·서·내측북)
    b.add_box(fx0, fx1, my0 - 0.025, my0 + 0.08, h_eave_main - 0.18, h_eave_main, "white_plaster", 1.6)
    b.add_box(fx0, fx1, y_corr_split - 0.08, y_corr_split + 0.02, h_eave_main - 0.18, h_eave_main, "white_plaster", 1.6)
    for sx_a, sx_b in ((fx0, mx0 + 0.08), (mx1 - 0.08, fx1)):
        b.add_box(sx_a, sx_b, my0 + 0.08, y_corr_split - 0.08, h_eave_main - 0.18, h_eave_main, "white_plaster", 1.6)
    # 북측 복도 처마 상인방 띠 (h_eave_corr - 0.14 .. h_eave_corr)
    b.add_box(fx0, fx1, my1 - 0.08, my1 + 0.025, h_eave_corr - 0.14, h_eave_corr, "white_plaster", 1.6)
    add_corner_pilasters(b, mx0, mx1, my0, y_corr_split, z_plinth, h_eave_main - 0.18, t=0.16, out=0.025, flush_x=inner_flush)
    for sx_p in (mx0, mx1 - 0.14):
        b.add_box(sx_p, sx_p + 0.14, my1 - 0.14, my1 + 0.02, z_plinth, h_eave_corr - 0.14, "clapboard_trim", 1.4)
    for sy_a, sy_b in ((my0 - 0.02, my0 + 0.06), (my1 - 0.06, my1 + 0.02)):
        b.add_box(sx0, sx1, sy_a, sy_b, z_plinth, z_plinth + 0.11, "clapboard_trim", 1.5)
    for sx_a, sx_b in ((sx0, mx0 + 0.06), (mx1 - 0.06, sx1)):
        b.add_box(sx_a, sx_b, my0 + 0.06, my1 - 0.06, z_plinth, z_plinth + 0.11, "clapboard_trim", 1.5)

    # 남면 1 + 2×5 비등간격 11창 (병1 建圖·平面圖)
    norm_u_from_inner = [
        0.058,
        0.155, 0.238,
        0.338, 0.421,
        0.521, 0.604,
        0.704, 0.787,
        0.885, 0.952,
    ]
    for nf in norm_u_from_inner:
        wx_win = (mx0 + nf * mw) if side == "E" else (mx1 - nf * mw)
        add_timber_window(b, "S", my0, wx_win, 1.28, 3.46, width=0.98, panes_x=2, panes_z=4)

    pier_norms = [0.106, 0.288, 0.471, 0.654, 0.836]
    for pnf in pier_norms:
        px = (mx0 + pnf * mw) if side == "E" else (mx1 - pnf * mw)
        b.add_box(px - 0.05, px + 0.05, my0 - 0.025, my0, z_plinth + 0.08, h_eave_main - 0.14, "clapboard_trim", 1.4)
        b.add_cylinder(px + 0.12, my0 - 0.06, 0.05, h_eave_main - 0.08, 0.035, 0.035, 8, "copper_trim")

    # 북면 복도 기둥 주간 2짝 쌍창 연속 배열 + 중앙 노출 계단 출입구
    em = subs["north_emergency_exit"]
    ex0, ex1, ey0, ey1 = world_rect_to_local(em, cx, cz)
    add_north_corridor_paired_windows(b, mx0, mx1, my1, ex0, ex1, z_plinth, h_eave_corr)

    # 외측 단부 채광창 2개
    outer_face = "E" if side == "E" else "W"
    outer_x = mx1 if side == "E" else mx0
    for wy_off in (my0 + 1.75, my0 + 4.15):
        add_timber_window(b, outer_face, outer_x, wy_off, 1.28, 3.46, width=0.96, panes_x=2, panes_z=4)

    # 본채 우진각 슬레이트 지붕([my0..y_corr_split]) + 북측 복도 연속 외쪽지붕([y_corr_split..my1])
    # (북면 중앙 포치 박공이 없어 복도 처마선이 끝에서 끝까지 일직선으로 통과!)
    add_slate_hip_roof(b, mx0, mx1, my0, y_corr_split, z_eave=h_eave_main, z_ridge=h_ridge_main, overhang=0.42, flush_x=inner_flush)
    oh_cx0 = 0.05 if inner_flush == "min" else 0.42
    oh_cx1 = 0.05 if inner_flush == "max" else 0.42
    b.add_box(mx0 - oh_cx0, mx1 + oh_cx1, my1 + 0.30, my1 + 0.42, h_eave_corr - 0.02, h_eave_corr + 0.06, "copper_trim", 1.6)
    b.add_prism_yz(
        [(my1 + 0.42, h_eave_corr + 0.02), (y_corr_split - 0.05, h_eave_main - 0.06),
         (y_corr_split - 0.05, h_eave_main + 0.04), (my1 + 0.42, h_eave_corr + 0.10)],
        mx0 - oh_cx0, mx1 + oh_cx1, "slate_roof", tile_m=2.2,
    )

    # 지붕 위 환기구 및 굴뚝 (원판 사진 실물 대조 결과 분화 반영!):
    cy_main = 0.5 * (my0 + y_corr_split)
    is_w3 = (ward_type == "t3" and side == "W")
    if not is_w3:
        for v_nf in (0.23, 0.77):
            vx = (mx0 + v_nf * mw) if side == "E" else (mx1 - v_nf * mw)
            add_low_ridge_ventilator(b, vx, cy_main, h_ridge_main, scale_h=0.95)

    # 내측(주회랑 인접 배선실·간호부실 쪽) 난방 벽돌 연돌 (서 제3호는 동편 굴뚝, 동측 병실은 서편 굴뚝)
    ch_nf = 0.20 if is_w3 else 0.34
    ch_x = (mx0 + ch_nf * mw) if side == "E" else (mx1 - ch_nf * mw)
    ch_y = cy_main + (0.55 if not is_w3 else 0.35)
    b.add_box(ch_x - 0.28, ch_x + 0.28, ch_y - 0.28, ch_y + 0.28, h_eave_main + 0.40, h_ridge_main + 0.88, "plinth_brick", 1.1)
    b.add_box(ch_x - 0.34, ch_x + 0.34, ch_y - 0.34, ch_y + 0.34, h_ridge_main + 0.88, h_ridge_main + 1.00, "granite", 1.2)

    # ------------------------------------------------------------------
    # 2. 북측 중앙 노출 계단 (north_emergency_exit: 박공 지붕·기둥 제거, 노출 사다리꼴 계단)
    # ------------------------------------------------------------------
    add_open_north_stair(b, ex0, ex1, ey0, ey1, z_floor=z_plinth)

    # ------------------------------------------------------------------
    # 3. 유형별 외측 연결목 및 변소·욕실 부속동 분화 (t1 / t2 / t3)
    # ------------------------------------------------------------------
    if ward_type in ("t1", "t3"):
        nk = subs["connecting_neck"]
        nx0, nx1, ny0, ny1 = world_rect_to_local(nk, cx, cz)
        ank_key = "outer_annex_e" if side == "E" else "outer_annex_w"
        an = subs[ank_key]
        ax0, ax1, ay0, ay1 = world_rect_to_local(an, cx, cz)

        nx0_c = max(nx0, mx1 + 0.03) if side == "E" else max(nx0, ax1 + 0.03)
        nx1_c = min(nx1, ax0 - 0.03) if side == "E" else min(nx1, mx0 - 0.03)

        # 연결목(渡廊下) 마루 밑 중앙 독립 기둥 + 트인 하부 공간 (-4.40m 통박스 제거!)
        nmx = 0.5 * (nx0_c + nx1_c)
        for py_n in (ny0 + 0.16, ny1 - 0.16):
            b.add_box(nmx - 0.18, nmx + 0.18, py_n - 0.14, py_n + 0.14, -0.75, 0.18, "granite", 1.2)
            b.add_box(nmx - 0.13, nmx + 0.13, py_n - 0.11, py_n + 0.11, 0.18, z_plinth - 0.10, "plinth_brick", 1.2)
        b.add_box(nx0_c, nx1_c, ny0, ny1, z_plinth - 0.10, z_plinth, "clapboard_trim", 1.5)
        b.add_box(nx0_c, nx1_c, ny0, ny1, z_plinth, h_eave_link, "clapboard", 1.15)
        nw_span = nx1_c - nx0_c
        for k in range(2):
            wx_l = nx0_c + nw_span * (0.27 + 0.46 * k)
            add_timber_window(b, "S", ny0, wx_l, 1.48, 2.55, width=min(1.15, nw_span * 0.36), panes_x=3, panes_z=2)
            add_timber_window(b, "N", ny1, wx_l, 1.48, 2.55, width=min(1.15, nw_span * 0.36), panes_x=3, panes_z=2)
        n_cl = 5
        for kc in range(n_cl):
            cxc = nx0_c + nw_span * ((kc + 0.5) / n_cl)
            cw = min(0.46, nw_span / n_cl * 0.72)
            add_timber_window(b, "S", ny0, cxc, 2.70, 3.08, width=cw, panes_x=1, panes_z=1, casing_w=0.03)
            add_timber_window(b, "N", ny1, cxc, 2.70, 3.08, width=cw, panes_x=1, panes_z=1, casing_w=0.03)

        add_slate_gable_roof_ew(b, nx0_c - 0.02, nx1_c + 0.02, ny0, ny1, z_eave=h_eave_link, z_ridge=h_ridge_link, overhang_y=0.24)

        # 외측 便所及浴室 우진각 부속동: 지면에 닿는 기단 벽체 유지 (얕은 매립 여유 -0.60m)
        add_grounded_annex_plinth(b, ax0, ax1, ay0, ay1, z_top=z_plinth - 0.06, embed_bot=-0.60, vent_spacing=2.4)
        b.add_box(ax0, ax1, ay0, ay1, z_plinth - 0.06, h_eave_annex - 0.16, "clapboard", 1.2)
        for sy_a, sy_b in ((ay0 - 0.02, ay0 + 0.08), (ay1 - 0.08, ay1 + 0.02)):
            b.add_box(ax0 - 0.02, ax1 + 0.02, sy_a, sy_b, h_eave_annex - 0.16, h_eave_annex, "white_plaster", 1.6)
        for sx_a, sx_b in ((ax0 - 0.02, ax0 + 0.08), (ax1 - 0.08, ax1 + 0.02)):
            b.add_box(sx_a, sx_b, ay0 + 0.08, ay1 - 0.08, h_eave_annex - 0.16, h_eave_annex, "white_plaster", 1.6)
        add_corner_pilasters(b, ax0, ax1, ay0, ay1, z_plinth - 0.06, h_eave_annex - 0.16, t=0.14, out=0.025)

        aw = ax1 - ax0
        ad = ay1 - ay0
        n_s_win = 3 if ward_type == "t3" else 2
        for i in range(n_s_win):
            wx_a = ax0 + aw * ((i + 0.5) / n_s_win)
            add_timber_window(b, "S", ay0, wx_a, 1.32, 2.88, width=min(1.32, aw / n_s_win * 0.66), panes_x=3, panes_z=3)

        # 북벽 변소 고창열 (p188_rear_panorama.png의 서3호 서측 부속동 북벽 좌측 중창 + 우측 소형 고창 리듬 반영)
        if ward_type == "t3":
            if side == "W":
                # 동쪽(본채 쪽, +X) 욕실/세면 측 중창 2연 + 서쪽(-X) 변소 소형 고창 3연
                for fx, zw0, pw in ((0.78, 1.68, 0.92), (0.58, 1.68, 0.92), (0.38, 2.10, 0.62), (0.24, 2.10, 0.62), (0.10, 2.10, 0.62)):
                    add_timber_window(b, "N", ay1, ax0 + aw * fx, zw0, 2.88, width=pw, panes_x=2, panes_z=2 if zw0 < 1.9 else 1, casing_w=0.04)
            else:
                for fx, zw0, pw in ((0.22, 1.68, 0.92), (0.42, 1.68, 0.92), (0.62, 2.10, 0.62), (0.76, 2.10, 0.62), (0.90, 2.10, 0.62)):
                    add_timber_window(b, "N", ay1, ax0 + aw * fx, zw0, 2.88, width=pw, panes_x=2, panes_z=2 if zw0 < 1.9 else 1, casing_w=0.04)
        else:
            for i in range(3):
                wx_a = ax0 + aw * ((i + 0.5) / 3)
                add_timber_window(b, "N", ay1, wx_a, 2.08, 2.90, width=min(0.90, aw / 3 * 0.66), panes_x=2, panes_z=1, casing_w=0.04)

        annex_outer_face = "E" if side == "E" else "W"
        annex_outer_x = ax1 if side == "E" else ax0
        for fy in (0.20, 0.42):
            add_timber_window(b, annex_outer_face, annex_outer_x, ay0 + ad * fy, 1.46, 2.86, width=1.02, panes_x=2, panes_z=2)
        for fy in (0.64, 0.78, 0.90):
            add_timber_window(b, annex_outer_face, annex_outer_x, ay0 + ad * fy, 2.12, 2.90, width=0.70, panes_x=2, panes_z=1, casing_w=0.04)

        annex_inner_face = "W" if side == "E" else "E"
        annex_inner_x = ax0 if side == "E" else ax1
        if ny0 - ay0 > 2.2:
            add_timber_window(b, annex_inner_face, annex_inner_x, 0.5 * (ay0 + ny0), 1.46, 2.86, width=1.02, panes_x=2, panes_z=2)

        add_slate_hip_roof(b, ax0, ax1, ay0, ay1, z_eave=h_eave_annex, z_ridge=h_ridge_annex, overhang=0.38)

    elif ward_type == "t2":
        lt = subs["outer_compact_latrine"]
        lx0, lx1, ly0, ly1 = world_rect_to_local(lt, cx, cz)
        lx0_c = max(lx0, mx1 + 0.03) if side == "E" else lx0
        lx1_c = lx1 if side == "E" else min(lx1, mx0 - 0.03)
        ld = ly1 - ly0

        if side == "W":
            split_bx = -39.94 - cx
            lat_x0, lat_x1 = lx0_c, split_bx
            nck_x0, nck_x1 = split_bx + 0.03, lx1_c
        else:
            split_bx = 41.31 - cx
            nck_x0, nck_x1 = lx0_c, split_bx - 0.03
            lat_x0, lat_x1 = split_bx, lx1_c

        nck_y0, nck_y1 = ly0, min(ly1, my1)

        # 제2호 연결목 마루 밑 독립 기둥 (-4.40m 통박스 제거)
        nck_mx = 0.5 * (nck_x0 + nck_x1)
        for py_n in (nck_y0 + 0.16, nck_y1 - 0.16):
            b.add_box(nck_mx - 0.16, nck_mx + 0.16, py_n - 0.14, py_n + 0.14, -0.75, 0.18, "granite", 1.2)
            b.add_box(nck_mx - 0.12, nck_mx + 0.12, py_n - 0.11, py_n + 0.11, 0.18, z_plinth - 0.10, "plinth_brick", 1.2)
        b.add_box(nck_x0, nck_x1, nck_y0, nck_y1, z_plinth - 0.10, z_plinth, "clapboard_trim", 1.5)
        b.add_box(nck_x0, nck_x1, nck_y0, nck_y1, z_plinth, h_eave_link, "clapboard", 1.15)
        nck_w = nck_x1 - nck_x0
        for k in range(2):
            wx_n = nck_x0 + nck_w * (0.28 + 0.44 * k)
            add_timber_window(b, "S", nck_y0, wx_n, 1.48, 2.55, width=min(1.10, nck_w * 0.36), panes_x=3, panes_z=2)
            add_timber_window(b, "N", nck_y1, wx_n, 1.48, 2.55, width=min(1.10, nck_w * 0.36), panes_x=3, panes_z=2)
        add_slate_gable_roof_ew(b, nck_x0 - 0.02, nck_x1 + 0.02, nck_y0, nck_y1, z_eave=h_eave_link, z_ridge=h_ridge_link, overhang_y=0.22)

        # 소형 일자형 변소동: 지면 접지 기단 벽체 (-0.60m 얕은 매립 여유)
        h_eave_t2_lat = 3.40
        h_ridge_t2_lat = 4.45
        add_grounded_annex_plinth(b, lat_x0, lat_x1, ly0, ly1, z_top=z_plinth - 0.06, embed_bot=-0.60, vent_spacing=2.0)
        b.add_box(lat_x0, lat_x1, ly0, ly1, z_plinth - 0.06, h_eave_t2_lat - 0.16, "clapboard", 1.2)
        for sy_a, sy_b in ((ly0 - 0.02, ly0 + 0.08), (ly1 - 0.08, ly1 + 0.02)):
            b.add_box(lat_x0 - 0.02, lat_x1 + 0.02, sy_a, sy_b, h_eave_t2_lat - 0.16, h_eave_t2_lat, "white_plaster", 1.6)
        for sx_a, sx_b in ((lat_x0 - 0.02, lat_x0 + 0.08), (lat_x1 - 0.08, lat_x1 + 0.02)):
            b.add_box(sx_a, sx_b, ly0 + 0.08, ly1 - 0.08, h_eave_t2_lat - 0.16, h_eave_t2_lat, "white_plaster", 1.6)
        add_corner_pilasters(b, lat_x0, lat_x1, ly0, ly1, z_plinth - 0.06, h_eave_t2_lat - 0.16, t=0.13, out=0.025)

        lat_w = lat_x1 - lat_x0
        for i in range(3):
            wx_lt = lat_x0 + lat_w * ((i + 0.5) / 3.0)
            add_timber_window(b, "N", ly1, wx_lt, 2.12, 2.90, width=min(0.78, lat_w / 3.0 * 0.68), panes_x=2, panes_z=1, casing_w=0.04)
        for i in range(2):
            wx_lt = lat_x0 + lat_w * ((i + 0.5) / 2.0)
            add_timber_window(b, "S", ly0, wx_lt, 1.90, 2.86, width=min(0.92, lat_w / 2.0 * 0.62), panes_x=2, panes_z=2, casing_w=0.04)
        lat_outer_face = "E" if side == "E" else "W"
        lat_outer_x = lat_x1 if side == "E" else lat_x0
        for fy in (0.30, 0.70):
            add_timber_window(b, lat_outer_face, lat_outer_x, ly0 + ld * fy, 2.10, 2.90, width=0.76, panes_x=2, panes_z=1, casing_w=0.04)

        add_slate_hip_roof(b, lat_x0, lat_x1, ly0, ly1, z_eave=h_eave_t2_lat, z_ridge=h_ridge_t2_lat, overhang=0.34)


def build_shared_era2_ward_spec(side: str) -> dict:
    """
    2~3기 증축 병동(ward_e_1911_4, ward_e_1912_5 -> ward_1908.glb / ward_w_1911_3, ward_w_1911_5 -> ward_1908_w.glb) 및
    keijo_inf_ne_1931이 공유하는 약 29.1m × 10.0m(scaleX ≈ 1.01~1.10 적용 시 29.5~32.1m 정합) 표준 목조 병동 사양.
    기존 -4.40m 통스커트, 적벽돌·한식 기와 오적용, 주회랑 침범 포치, 북면 박공 포치, 2.55m 과장 첨탑을 모두 걷어내고
    1911 本53 및 1916 부지평면도 54-3의 목조 신병실(新病室) 규격(본채 + 북측 노출 계단 + 연결목 + 외측 우진각 부속동)으로 정돈한다.
    """
    # 중심 (0, 0) 기준 X: [-14.55, +14.55] (총폭 29.10m), Z(=-Y): [-5.20, +4.80]
    if side == "E":
        return {
            "cx": 0.0,
            "cz": 0.0,
            "polygon_xz": [],
            "sub_components": [
                {"part": "main_ward_body", "x_min": -14.55, "x_max": 6.45, "z_min": -4.75, "z_max": 4.80},
                {"part": "north_emergency_exit", "x_min": -4.70, "x_max": -3.40, "z_min": -7.25, "z_max": -4.75},
                {"part": "connecting_neck", "x_min": 6.45, "x_max": 9.55, "z_min": -4.75, "z_max": -1.85},
                {"part": "outer_annex_e", "x_min": 9.55, "x_max": 14.55, "z_min": -6.35, "z_max": 3.45},
            ],
        }
    else:
        return {
            "cx": 0.0,
            "cz": 0.0,
            "polygon_xz": [],
            "sub_components": [
                {"part": "main_ward_body", "x_min": -6.45, "x_max": 14.55, "z_min": -4.75, "z_max": 4.80},
                {"part": "north_emergency_exit", "x_min": 3.40, "x_max": 4.70, "z_min": -7.25, "z_max": -4.75},
                {"part": "connecting_neck", "x_min": -9.55, "x_max": -6.45, "z_min": -4.75, "z_max": -1.85},
                {"part": "outer_annex_w", "x_min": -14.55, "x_max": -9.55, "z_min": -6.35, "z_max": 3.45},
            ],
        }


def export_ward_glb(model_name: str, root_obj, mesh_objs):
    """viewer/assets/models/<model_name>.glb 로 내보낸다."""
    from arch_lib import guard_master_model_write
    glb_path = os.path.join(MODELS_DIR, f"{model_name}.glb")
    guard_master_model_write(model_id=model_name, target_path=glb_path)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    root_obj.select_set(True)
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root_obj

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
        "model": model_name,
        "glb": glb_path,
        "glb_kb": os.path.getsize(glb_path) // 1024 if os.path.exists(glb_path) else 0,
        "verts": sum(len(o.data.vertices) for o in mesh_objs),
        "polys": sum(len(o.data.polygons) for o in mesh_objs),
    }


def main():
    ward_specs = load_ward_measurements()
    results = []

    all_targets = list(WARD_TARGETS) + [
        ("shared_ward_e_1911", "ward_1908", "t1", "E"),
        ("shared_ward_w_1911", "ward_1908_w", "t1", "W"),
    ]

    for wid, model_name, wtype, side in all_targets:
        spec = ward_specs[wid] if wid in ward_specs else build_shared_era2_ward_spec(side)
        clear_scene()
        mats = build_shared_materials()
        col_root = ensure_collection(f"Col_{model_name}")
        root = bpy.data.objects.new(f"{model_name}_Root", None)
        root.empty_display_type = "ARROWS"
        col_root.objects.link(root)

        builder = ArchMeshBuilder(f"{model_name}_01_Ward", mats)
        build_single_ward_mesh(builder, spec, wtype, side)
        obj = builder.build_object(col_root, parent=root)

        info = export_ward_glb(model_name, root, [obj])
        info["building_id"] = wid
        info["type"] = wtype
        info["side"] = side
        results.append(info)
        print(f"[W2-wards] Exported {wid} -> {info['glb']} ({info['glb_kb']} KB, {info['verts']} verts, {info['polys']} polys)")

    out_summary = os.path.join(W2_OUT_DIR, "wards_export_summary.json")
    with open(out_summary, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"[W2-wards] Completed all {len(results)} ward GLBs -> {out_summary}")


if __name__ == "__main__":
    main()
