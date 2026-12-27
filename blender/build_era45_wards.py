#!/usr/bin/env python3
"""
4기(1946–1967) · 5기(1968–1977) 서울대학교 의과대학 부속병원 본관 북쪽 2층 RC 개축 병동 4열 및 중앙 도랑하 2동
전용 Blender GLB 6종 제작 스크립트.

근거 자료:
  1. 국가기록원 원설계도·배치도 (자료정리_20261210/02_도면/):
     - 1935 (4열 소아과·제1내과): nak_0000017674 (1:100 평면 255×42척), nak_0000018028 (1:100 각면자도), nak_0000018017 (1:20 구계, 처마 28.5척=8.64m, 4寸 구배)
     - 1936 (3열 제2외과·제2내과): nak_0000017525 (1:100 소옥복, 서단 T자 돌출), nak_0000017527 (1:20 구계, 처마 28.5척, 4寸), nak_0000017536 (도랑하)
     - 1937-1939 (2열 피부과·제1외과·제3내과): nak_0000018320 (1:20 구계, 처마 28.5척, 4寸, 창 6.75×3.5척, 층간 환기구), nak_0000037542 (1939-40 배치도)
     - 1939-1940 (1열 정형외과·이비인후과/안과·부인과): nak_0000017852 (1:20 구계, 처마 29.5척=8.94m, 5寸 구배), nak_0000017854 (1:100 소옥복, 동단 T자 돌출), nak_0000017849 (도랑하 1층 밀폐+2층 평지붕 테라스), nak_0000022705 (1:600 배치도)
     - 해방 후 1940년대 후반: nak_0000019176, nak_0000019177 (서울대학제일병원 배치도, 각 병동 과명 명기)
  2. 실물 사진 (흑백 — 색·재질은 기존 arch_lib 공용 병동 재질만 사용):
     - photo_1973_ward3.jpg (1973 제3병동 — 2열 남면 2연창·수평 차양띠·층간 환기구·우수관·동단 돌출부)
     - photo_1960_campus_aerial_south.jpg, photo_1960_old_wards_aerial.jpg, photo_1960_campus_aerial.jpg

좌표계 규약 (glTF Y-up 1:1 정합):
  - Blender (bx, by, bz) -> Three.js (x = bx, y = bz, z = -by)
  - 월드 (wx, wz) -> 중심 (cx, cz) 기준 로컬:
      bx = wx - cx
      by = -(wz - cz)  (+by = 북쪽 -Z, -by = 남쪽 +Z)
  - 바닥 기준고(bz = 0.0) = 해발 52.50m (각 모델 manifest.offset.y로 정확히 보정).
"""
import math
import os
import sys
import bpy

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(THIS_DIR)
sys.path.insert(0, THIS_DIR)

import arch_lib

# Fallback to shared textures folder (worktree-safe)
TEX_CANDIDATES = [
    os.path.join(BASE_DIR, "blender", "textures"),
    "/Users/hosan_korea/Work/projects/youtube/daehan_uiwon/blender/textures",
]
for tc in TEX_CANDIDATES:
    if os.path.isdir(tc):
        arch_lib.TEX_DIR = tc
        break

from arch_lib import (
    ArchMeshBuilder,
    build_shared_materials,
    clear_scene,
    ensure_collection,
)

MODELS_DIR = os.path.join(BASE_DIR, "viewer", "assets", "models")
os.makedirs(MODELS_DIR, exist_ok=True)


def w2l(wx0, wx1, wz_n, wz_s, cx, cz):
    """World (wx0, wx1, wz_north, wz_south) -> Blender local (bx0, bx1, by_south, by_north)."""
    return (wx0 - cx, wx1 - cx, -(wz_s - cz), -(wz_n - cz))


def add_rc_window(b: ArchMeshBuilder, face: str, wall_coord: float, u_center: float, z0: float, z1: float, width: float = 1.06):
    """
    1935–1940 RC 병동 2연창 개별 창호 (nak_0000018320 / photo_1973_ward3 기준).
    유리(+10.5cm)와 창살(+11.6..+12.8cm)을 벽면에서 >=10.2cm 이격해 check_glb_coplanar 공면 0건 유지.
    """
    hw = width * 0.5
    u0, u1 = u_center - hw, u_center + hw

    def box_n(ua, ub, na, nb, za, zb, mk, tm=1.4):
        if face == "S":
            b.add_box(ua, ub, wall_coord - nb, wall_coord - na, za, zb, mk, tm)
        elif face == "N":
            b.add_box(ua, ub, wall_coord + na, wall_coord + nb, za, zb, mk, tm)
        elif face == "W":
            b.add_box(wall_coord - nb, wall_coord - na, ua, ub, za, zb, mk, tm)
        elif face == "E":
            b.add_box(wall_coord + na, wall_coord + nb, ua, ub, za, zb, mk, tm)

    # White perimeter sash + upper hopper transom + 2x3 panes (n: 0.105 .. 0.128m, clear of wall by 10.5cm)
    # Place individual glass panes STRICTLY inside the 8 open pane cells so glass & sash have 0.00m² overlap!
    st = 0.055
    hm = 0.022
    z_tr = z0 + (z1 - z0) * 0.74
    ht = 0.032
    z_m1 = z0 + (z1 - z0) * 0.25
    z_m2 = z0 + (z1 - z0) * 0.50
    hmz = 0.014

    box_n(u0, u0 + st, 0.105, 0.128, z0, z1, "sash_white")
    box_n(u1 - st, u1, 0.105, 0.128, z0, z1, "sash_white")
    box_n(u0 + st, u1 - st, 0.105, 0.128, z0, z0 + st, "sash_white")
    box_n(u0 + st, u1 - st, 0.105, 0.128, z1 - st, z1, "sash_white")

    # Strong upper hopper transom at 74% height (상부 환기창 구분)
    box_n(u0 + st, u1 - st, 0.105, 0.132, z_tr - ht, z_tr + ht, "sash_white")
    # Center vertical mullion
    box_n(u_center - hm, u_center + hm, 0.105, 0.126, z0 + st, z1 - st, "sash_white")
    # Two horizontal muntins in lower section
    box_n(u0 + st, u1 - st, 0.105, 0.125, z_m1 - hmz, z_m1 + hmz, "sash_white")
    box_n(u0 + st, u1 - st, 0.105, 0.125, z_m2 - hmz, z_m2 + hmz, "sash_white")

    # Non-overlapping recessed glass panes inside each of the 2x4 cells (n: 0.108 .. 0.116m)
    u_cells = [(u0 + st + 0.002, u_center - hm - 0.002), (u_center + hm + 0.002, u1 - st - 0.002)]
    z_cells = [
        (z0 + st + 0.002, z_m1 - hmz - 0.002),
        (z_m1 + hmz + 0.002, z_m2 - hmz - 0.002),
        (z_m2 + hmz + 0.002, z_tr - ht - 0.002),
        (z_tr + ht + 0.002, z1 - st - 0.002),
    ]
    for ua, ub in u_cells:
        for za, zb in z_cells:
            if ub > ua and zb > za:
                box_n(ua, ub, 0.108, 0.116, za, zb, "glass")


def add_spandrel_vent(b: ArchMeshBuilder, face: str, wall_coord: float, u_center: float, z_mid: float = 4.50):
    """1·2층 사이 스팬드럴 소형 사각 환기구 (photo_1973_ward3 / nak_0000018320 실측)."""
    hw, hh = 0.21, 0.12
    u0, u1 = u_center - hw, u_center + hw
    z0, z1 = z_mid - hh, z_mid + hh
    if face == "S":
        b.add_box(u0, u1, wall_coord - 0.112, wall_coord - 0.102, z0, z1, "shadow_void", 1.0)
        b.add_box(u0 - 0.04, u1 + 0.04, wall_coord - 0.120, wall_coord - 0.102, z1, z1 + 0.04, "clapboard_trim", 1.0)
        b.add_box(u0 - 0.04, u1 + 0.04, wall_coord - 0.120, wall_coord - 0.102, z0 - 0.04, z0, "clapboard_trim", 1.0)
    elif face == "N":
        b.add_box(u0, u1, wall_coord + 0.102, wall_coord + 0.112, z0, z1, "shadow_void", 1.0)
        b.add_box(u0 - 0.04, u1 + 0.04, wall_coord + 0.102, wall_coord + 0.120, z1, z1 + 0.04, "clapboard_trim", 1.0)
        b.add_box(u0 - 0.04, u1 + 0.04, wall_coord + 0.102, wall_coord + 0.120, z0 - 0.04, z0, "clapboard_trim", 1.0)


def subtract_intervals(a0, a1, skips):
    """Return list of sub-intervals of [a0, a1] not covered by any (s0, s1) in skips."""
    segs = [(a0, a1)]
    for s0, s1 in skips:
        nxt = []
        for x0, x1 in segs:
            if s1 <= x0 or s0 >= x1:
                nxt.append((x0, x1))
            else:
                if x0 < s0:
                    nxt.append((x0, s0))
                if s1 < x1:
                    nxt.append((s1, x1))
        segs = nxt
    return [(x0, x1) for x0, x1 in segs if x1 - x0 > 0.35]


def add_facade_bands_and_windows(
    b: ArchMeshBuilder,
    face: str,
    wall_coord: float,
    u_min: float,
    u_max: float,
    z_eave: float,
    skip_ranges=(),
    add_vents: bool = True,
    add_downspouts: bool = True,
    bay_pitch: float = 3.60,
):
    """1·2층 연속 수평 창대·차양띠, 2연창 리듬, 층간 환기구, 수직 우수관 배치."""
    def band_n(ua, ub, out_d, za, zb, mk):
        # Project outside wall from +0.105 to +out_d? No: continuous horizontal ledges project out from wall cleanly
        # Note: horizontal ledges have tiny vertical wall contact and large horizontal top/bottom surfaces,
        # so starting at na=0.015m avoids any coplanar face with the wall plane (wall is at n=0, ledge front at out_d >= 0.13m)!
        na = 0.005
        if face == "S":
            b.add_box(ua, ub, wall_coord - out_d, wall_coord - na, za, zb, mk, 1.8)
        elif face == "N":
            b.add_box(ua, ub, wall_coord + na, wall_coord + out_d, za, zb, mk, 1.8)
        elif face == "W":
            b.add_box(wall_coord - out_d, wall_coord - na, ua, ub, za, zb, mk, 1.8)
        elif face == "E":
            b.add_box(wall_coord + na, wall_coord + out_d, ua, ub, za, zb, mk, 1.8)

    # Vertical heights (1935/1937/1940 1:20 sections):
    # 1F sill 1.62, 1F window 1.63..3.68, 1F canopy 3.70..3.94
    # 2F sill 5.30, 2F window 5.31..7.36, 2F canopy 7.38..7.62
    segs = subtract_intervals(u_min, u_max, skip_ranges)
    for sa, sb in segs:
        # 1F & 2F sill bands (+0.14m out) and projecting concrete lintel canopies (+0.42m out)
        band_n(sa, sb, 0.14, 1.48, 1.62, "clapboard_trim")
        band_n(sa, sb, 0.42, 3.70, 3.94, "clapboard_trim")
        band_n(sa, sb, 0.14, 5.16, 5.30, "clapboard_trim")
        band_n(sa, sb, 0.42, 7.38, 7.62, "clapboard_trim")

        span = sb - sa
        margin = 0.65
        usable = span - 2.0 * margin
        if usable < 1.2:
            continue

        if usable < bay_pitch * 0.9:
            # Narrow face (e.g., 1 or 2 windows)
            nw = max(1, int(round(usable / 1.9)))
            for iw in range(nw):
                uc = sa + margin + usable * ((iw + 0.5) / nw)
                add_rc_window(b, face, wall_coord, uc, 1.63, 3.68, 1.06)
                add_rc_window(b, face, wall_coord, uc, 5.31, 7.36, 1.06)
        else:
            nbays = max(1, int(round(usable / bay_pitch)))
            step = usable / nbays
            for ib in range(nbays):
                bc = sa + margin + step * (ib + 0.5)
                if step >= 2.9:
                    # Paired 2 windows per structural bay (photo_1973_ward3 signature!)
                    off = min(0.76, step * 0.22)
                    for sgn in (-1.0, 1.0):
                        add_rc_window(b, face, wall_coord, bc + sgn * off, 1.63, 3.68, 1.06)
                        add_rc_window(b, face, wall_coord, bc + sgn * off, 5.31, 7.36, 1.06)
                    if add_vents and face in ("S", "N"):
                        add_spandrel_vent(b, face, wall_coord, bc, 4.52)
                else:
                    add_rc_window(b, face, wall_coord, bc, 1.63, 3.68, 1.06)
                    add_rc_window(b, face, wall_coord, bc, 5.31, 7.36, 1.06)

                # Vertical rainwater downspout every 3 bays on S/N walls
                if add_downspouts and face in ("S", "N") and ib > 0 and ib % 3 == 0:
                    px = sa + margin + step * ib
                    py = wall_coord - 0.18 if face == "S" else wall_coord + 0.18
                    b.add_oriented_cylinder((px, py, 0.20), (px, py, z_eave - 0.05), 0.055, 0.055, 6, "copper_trim", smooth=False)


def add_rc_block_body(b: ArchMeshBuilder, x0, x1, y0, y1, z_eave, skirt_bot=-7.0):
    """RC 병동 단일 직육면체 몸체 + 화강석 기초 스커트 + 기단 갑석 (내부 은면/공면 없음)."""
    # Deep granite terrain skirt (-7.0 .. 0.35m)
    b.add_box(x0 - 0.05, x1 + 0.05, y0 - 0.05, y1 + 0.05, skirt_bot, 0.35, "granite_dark", 2.4)
    # Granite water-table plinth (0.35 .. 0.78m)
    b.add_box(x0 - 0.02, x1 + 0.02, y0 - 0.02, y1 + 0.02, 0.35, 0.78, "granite", 2.0)
    # Main 2F RC mortar wall (0.78 .. z_eave - 0.14m)
    b.add_box(x0, x1, y0, y1, 0.78, z_eave - 0.14, "white_plaster", 2.6)


def add_eave_ring(b: ArchMeshBuilder, x0, x1, y0, y1, z_eave, overhang=0.52, skip_x=None, skip_y=None):
    """처마 둘레 반자 및 물받이 띠(내부 수평판 없음 → 공면 0건)."""
    oh_x0 = 0.0 if skip_x == "min" else overhang
    oh_x1 = 0.0 if skip_x == "max" else overhang
    oh_y0 = 0.0 if skip_y == "min" else overhang
    oh_y1 = 0.0 if skip_y == "max" else overhang
    lx0, lx1 = x0 - oh_x0, x1 + oh_x1
    ly0, ly1 = y0 - oh_y0, y1 + oh_y1

    # Perimeter fascia/soffit ring (z_eave - 0.14 .. z_eave)
    if skip_y != "min":
        b.add_box(lx0, lx1, ly0, y0 + 0.02, z_eave - 0.14, z_eave, "white_plaster", 2.0)
        b.add_box(lx0, lx1, ly0, ly0 + 0.12, z_eave, z_eave + 0.08, "copper_trim", 1.8)
    if skip_y != "max":
        b.add_box(lx0, lx1, y1 - 0.02, ly1, z_eave - 0.14, z_eave, "white_plaster", 2.0)
        b.add_box(lx0, lx1, ly1 - 0.12, ly1, z_eave, z_eave + 0.08, "copper_trim", 1.8)
    y_in0 = y0 + 0.02 if skip_y != "min" else ly0
    y_in1 = y1 - 0.02 if skip_y != "max" else ly1
    if skip_x != "min" and y_in1 > y_in0:
        b.add_box(lx0, x0 + 0.02, y_in0, y_in1, z_eave - 0.14, z_eave, "white_plaster", 2.0)
        b.add_box(lx0, lx0 + 0.12, ly0 + 0.12, ly1 - 0.12, z_eave, z_eave + 0.08, "copper_trim", 1.8)
    if skip_x != "max" and y_in1 > y_in0:
        b.add_box(x1 - 0.02, lx1, y_in0, y_in1, z_eave - 0.14, z_eave, "white_plaster", 2.0)
        b.add_box(lx1 - 0.12, lx1, ly0 + 0.12, ly1 - 0.12, z_eave, z_eave + 0.08, "copper_trim", 1.8)


def add_hip_roof(b: ArchMeshBuilder, x0, x1, y0, y1, z_eave, z_ridge, overhang=0.52,
                 join_east_x=None, join_west_x=None, join_south_y=None, join_north_y=None):
    """
    우진각 기와/슬레이트 지붕 (slate_roof).
    join_east_x / join_west_x 지정 시 동·서측 T자 돌출 지붕 용마루(x=join_*_x)까지 수직 교차 접속해
    공면 0건을 보장하면서 깔끔한 T자 교차 지붕을 만든다.
    """
    oh_w = 0.0 if join_west_x is not None else overhang
    oh_e = 0.0 if join_east_x is not None else overhang
    oh_s = 0.0 if join_south_y is not None else overhang
    oh_n = 0.0 if join_north_y is not None else overhang

    lx0, lx1 = x0 - oh_w, x1 + oh_e
    ly0, ly1 = y0 - oh_s, y1 + oh_n
    w = lx1 - lx0
    d = ly1 - ly0
    cx = 0.5 * (lx0 + lx1)
    cy = 0.5 * (ly0 + ly1)
    z_base = z_eave + 0.08
    us = 2.6

    SW = (lx0, ly0, z_base)
    SE = (lx1, ly0, z_base)
    NE = (lx1, ly1, z_base)
    NW = (lx0, ly1, z_base)

    # Determine orientation: E-W ridge if w >= d (or explicitly joining east/west), else N-S ridge
    ew_ridge = (w >= d) or (join_east_x is not None) or (join_west_x is not None)
    if join_south_y is not None or join_north_y is not None:
        ew_ridge = False

    if ew_ridge:
        inset = min(d * 0.50, w * 0.45)
        rx0 = join_west_x if join_west_x is not None else (lx0 + inset)
        rx1 = join_east_x if join_east_x is not None else (lx1 - inset)
        RL = (rx0, cy, z_ridge)
        RR = (rx1, cy, z_ridge)

        b.add_quad_uv(SW, SE, RR, RL, "slate_roof", (0, 0), (w / us, 0), ((w - inset) / us, 2.5), (inset / us, 2.5))
        b.add_quad_uv(NE, NW, RL, RR, "slate_roof", (0, 0), (w / us, 0), ((w - inset) / us, 2.5), (inset / us, 2.5))
        hip_pairs = []
        if join_west_x is None:
            b.add_tri_uv(NW, SW, RL, "slate_roof", (0, 0), (d / us, 0), (d / us * 0.5, 2.5))
            hip_pairs.extend([(RL, SW), (RL, NW)])
        if join_east_x is None:
            b.add_tri_uv(SE, NE, RR, "slate_roof", (0, 0), (d / us, 0), (d / us * 0.5, 2.5))
            hip_pairs.extend([(RR, SE), (RR, NE)])

        if RR[0] - RL[0] > 0.1:
            b.add_oriented_cylinder((RL[0], cy, z_ridge + 0.11), (RR[0], cy, z_ridge + 0.11), 0.095, 0.095, 6, "copper_trim", smooth=False)
    else:
        inset = min(w * 0.50, d * 0.45)
        ry0 = join_south_y if join_south_y is not None else (ly0 + inset)
        ry1 = join_north_y if join_north_y is not None else (ly1 - inset)
        RS = (cx, ry0, z_ridge)
        RN = (cx, ry1, z_ridge)

        b.add_quad_uv(SE, NE, RN, RS, "slate_roof", (0, 0), (d / us, 0), ((d - inset) / us, 2.5), (inset / us, 2.5))
        b.add_quad_uv(NW, SW, RS, RN, "slate_roof", (0, 0), (d / us, 0), ((d - inset) / us, 2.5), (inset / us, 2.5))
        hip_pairs = []
        if join_south_y is None:
            b.add_tri_uv(SW, SE, RS, "slate_roof", (0, 0), (w / us, 0), (w / us * 0.5, 2.5))
            hip_pairs.extend([(RS, SW), (RS, SE)])
        if join_north_y is None:
            b.add_tri_uv(NE, NW, RN, "slate_roof", (0, 0), (w / us, 0), (w / us * 0.5, 2.5))
            hip_pairs.extend([(RN, NW), (RN, NE)])

        if RN[1] - RS[1] > 0.1:
            b.add_oriented_cylinder((cx, RS[1], z_ridge + 0.11), (cx, RN[1], z_ridge + 0.11), 0.095, 0.095, 6, "copper_trim", smooth=False)

    for p_top, p_bot in hip_pairs:
        b.add_oriented_cylinder((p_top[0], p_top[1], p_top[2] + 0.07), (p_bot[0], p_bot[1], p_bot[2] + 0.07), 0.075, 0.075, 6, "clapboard_trim", smooth=False)


def add_small_projection(b: ArchMeshBuilder, x0, x1, y0, y1, z_eave, z_ridge, side: str, join_y: float, skirt_bot=-7.0):
    """남·북측 소형 계단실/변소 돌출부 (몸체 + 창호 + 맞배/우진각 접속 지붕)."""
    add_rc_block_body(b, x0, x1, y0, y1, z_eave, skirt_bot=skirt_bot)
    add_eave_ring(b, x0, x1, y0, y1, z_eave, overhang=0.40, skip_y="max" if side == "S" else "min")
    if side == "S":
        add_hip_roof(b, x0, x1, y0, y1, z_eave, z_ridge, overhang=0.40, join_north_y=join_y)
        add_facade_bands_and_windows(b, "S", y0, x0, x1, z_eave, add_vents=False, add_downspouts=False)
    else:
        add_hip_roof(b, x0, x1, y0, y1, z_eave, z_ridge, overhang=0.40, join_south_y=join_y)
        add_facade_bands_and_windows(b, "N", y1, x0, x1, z_eave, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "W", x0, y0, y1, z_eave, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "E", x1, y0, y1, z_eave, add_vents=False, add_downspouts=False)


# ---------------------------------------------------------------------------
# Individual builders for the 6 new Era 4-5 structures
# ---------------------------------------------------------------------------

def build_ward_r1(b: ArchMeshBuilder):
    """Row 1 (ward_rc_r1_1940): 1940 정형외과·이비인후과·안과·부인과 병동 (처마 8.94m, 용마루 12.12m, 5寸)."""
    cx, cz = 13.65, -41.22
    ze, zr = 8.94, 12.12
    # Main bar: X=[-44.28, 60.94], Z=[-47.65, -34.78]
    mx0, mx1, my0, my1 = w2l(-44.28, 60.94, -47.65, -34.78, cx, cz)
    # East T-head: X=[60.94, 71.58], Z=[-51.61, -29.83]
    ex0, ex1, ey0, ey1 = w2l(60.94, 71.58, -51.61, -29.83, cx, cz)
    # South stair projection: X=[23.80, 29.49], Z=[-34.78, -31.31]
    sx0, sx1, sy0, sy1 = w2l(23.80, 29.49, -34.78, -31.31, cx, cz)
    # North central stair/service bay: X=[4.74, 12.16], Z=[-50.13, -47.65]
    nx0, nx1, ny0, ny1 = w2l(4.74, 12.16, -50.13, -47.65, cx, cz)
    # Central corridor X=[-1.12, 2.98] -> local
    cx0, cx1 = -1.12 - cx, 2.98 - cx

    # Main bar + East T-head bodies (butt flush at x=mx1=ex0)
    add_rc_block_body(b, mx0, mx1, my0, my1, ze, skirt_bot=-7.0)
    add_rc_block_body(b, ex0, ex1, ey0, ey1, ze, skirt_bot=-7.0)
    add_eave_ring(b, mx0, mx1, my0, my1, ze, overhang=0.52, skip_x="max")
    add_eave_ring(b, ex0, ex1, ey0, ey1, ze, overhang=0.52)

    # Intersecting T-hip roof (main ridge meets T-head N-S ridge cleanly at ex_c)
    ex_c = 0.5 * (ex0 + ex1)
    add_hip_roof(b, mx0, mx1, my0, my1, ze, zr, overhang=0.52, join_east_x=ex_c)
    add_hip_roof(b, ex0, ex1, ey0, ey1, ze, zr, overhang=0.52)

    # Facades on main bar (skip corridor & projecting bays)
    add_facade_bands_and_windows(b, "S", my0, mx0, mx1, ze, skip_ranges=[(cx0 - 0.3, cx1 + 0.3), (sx0 - 0.2, sx1 + 0.2)])
    add_facade_bands_and_windows(b, "N", my1, mx0, mx1, ze, skip_ranges=[(cx0 - 0.3, cx1 + 0.3), (nx0 - 0.2, nx1 + 0.2)])
    add_facade_bands_and_windows(b, "W", mx0, my0, my1, ze, add_vents=False, add_downspouts=False)

    # Facades on East T-head
    add_facade_bands_and_windows(b, "E", ex1, ey0, ey1, ze, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "S", ey0, ex0, ex1, ze, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "N", ey1, ex0, ex1, ze, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "W", ex0, ey0, ey1, ze, skip_ranges=[(my0 - 0.2, my1 + 0.2)], add_vents=False, add_downspouts=False)

    # South & North projecting bays
    cy_m = 0.5 * (my0 + my1)
    add_small_projection(b, sx0, sx1, sy0, sy1, ze, ze + 1.85, "S", cy_m, skirt_bot=-7.0)
    add_small_projection(b, nx0, nx1, ny0, ny1, ze, ze + 1.85, "N", cy_m, skirt_bot=-7.0)


def build_ward_r2(b: ArchMeshBuilder):
    """Row 2 (ward_rc_r2_1939): 1937–1939 피부과·제1외과·제3내과 병동 / 1973 제3병동 (처마 8.64m, 용마루 11.18m, 4寸)."""
    cx, cz = 11.79, -76.37
    ze, zr = 8.64, 11.18
    # Main bar: X=[-48.00, 61.68], Z=[-82.81, -69.93]
    mx0, mx1, my0, my1 = w2l(-48.00, 61.68, -82.81, -69.93, cx, cz)
    # East projecting head: X=[61.68, 71.58], Z=[-86.27, -66.96]
    ex0, ex1, ey0, ey1 = w2l(61.68, 71.58, -86.27, -66.96, cx, cz)
    # North projecting bays (2 stair/toilet bays + subtle west north extension cleared from r19282599 SW wing!)
    nb1x0, nb1x1, nb1y0, nb1y1 = w2l(-29.43, -20.51, -84.79, -82.81, cx, cz)
    nb2x0, nb2x1, nb2y0, nb2y1 = w2l(19.59, 28.75, -84.79, -82.81, cx, cz)
    nbwx0, nbwx1, nbwy0, nbwy1 = w2l(-48.00, -38.83, -84.00, -82.81, cx, cz)
    cx0, cx1 = -1.12 - cx, 2.98 - cx

    # Deep skirt (-8.5m) for east slope down to 44.8m ASL
    add_rc_block_body(b, mx0, mx1, my0, my1, ze, skirt_bot=-8.5)
    add_rc_block_body(b, ex0, ex1, ey0, ey1, ze, skirt_bot=-8.5)
    add_eave_ring(b, mx0, mx1, my0, my1, ze, overhang=0.52, skip_x="max")
    add_eave_ring(b, ex0, ex1, ey0, ey1, ze, overhang=0.52)

    ex_c = 0.5 * (ex0 + ex1)
    add_hip_roof(b, mx0, mx1, my0, my1, ze, zr, overhang=0.52, join_east_x=ex_c)
    add_hip_roof(b, ex0, ex1, ey0, ey1, ze, zr, overhang=0.52)

    # Facades on main bar (1973 photo south facade: continuous crisp 2-story paired windows + canopy + vents + downspouts!)
    add_facade_bands_and_windows(b, "S", my0, mx0, mx1, ze, skip_ranges=[(cx0 - 0.3, cx1 + 0.3)], bay_pitch=3.55)
    add_facade_bands_and_windows(
        b, "N", my1, mx0, mx1, ze,
        skip_ranges=[(cx0 - 0.3, cx1 + 0.3), (nb1x0 - 0.2, nb1x1 + 0.2), (nb2x0 - 0.2, nb2x1 + 0.2), (nbwx0 - 0.1, nbwx1 + 0.2)],
        bay_pitch=3.55,
    )
    add_facade_bands_and_windows(b, "W", mx0, my0, my1, ze, add_vents=False, add_downspouts=False)

    # Facades on East projecting head (clearly visible at far right of photo_1973_ward3.jpg!)
    add_facade_bands_and_windows(b, "E", ex1, ey0, ey1, ze, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "S", ey0, ex0, ex1, ze, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "N", ey1, ex0, ex1, ze, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "W", ex0, ey0, ey1, ze, skip_ranges=[(my0 - 0.2, my1 + 0.2)], add_vents=False, add_downspouts=False)

    # North service projections
    cy_m = 0.5 * (my0 + my1)
    add_small_projection(b, nb1x0, nb1x1, nb1y0, nb1y1, ze, ze + 1.80, "N", cy_m, skirt_bot=-8.5)
    add_small_projection(b, nb2x0, nb2x1, nb2y0, nb2y1, ze, ze + 1.80, "N", cy_m, skirt_bot=-8.5)
    add_small_projection(b, nbwx0, nbwx1, nbwy0, nbwy1, ze, ze + 1.50, "N", cy_m, skirt_bot=-8.5)


def build_ward_r3(b: ArchMeshBuilder):
    """Row 3 (ward_rc_r3_1936): 1936 제2외과·제2내과 병동 (처마 8.64m, 용마루 11.18m, 4寸, 서단 T자 돌출)."""
    cx, cz = -1.95, -110.29
    ze, zr = 8.64, 11.18
    # Main bar: X=[-41.81, 47.81], Z=[-116.72, -103.85]
    mx0, mx1, my0, my1 = w2l(-41.81, 47.81, -116.72, -103.85, cx, cz)
    # West T-head (nak_0000017525.jpg!): X=[-51.71, -41.81], Z=[-119.94, -101.13]
    wx0, wx1, wy0, wy1 = w2l(-51.71, -41.81, -119.94, -101.13, cx, cz)
    # North central bay: X=[4.74, 11.67], Z=[-119.20, -116.72]
    nx0, nx1, ny0, ny1 = w2l(4.74, 11.67, -119.20, -116.72, cx, cz)
    cx0, cx1 = -1.12 - cx, 2.98 - cx

    add_rc_block_body(b, mx0, mx1, my0, my1, ze, skirt_bot=-6.5)
    add_rc_block_body(b, wx0, wx1, wy0, wy1, ze, skirt_bot=-6.5)
    add_eave_ring(b, mx0, mx1, my0, my1, ze, overhang=0.52, skip_x="min")
    add_eave_ring(b, wx0, wx1, wy0, wy1, ze, overhang=0.52)

    wx_c = 0.5 * (wx0 + wx1)
    add_hip_roof(b, mx0, mx1, my0, my1, ze, zr, overhang=0.52, join_west_x=wx_c)
    add_hip_roof(b, wx0, wx1, wy0, wy1, ze, zr, overhang=0.52)

    add_facade_bands_and_windows(b, "S", my0, mx0, mx1, ze, skip_ranges=[(cx0 - 0.3, cx1 + 0.3)])
    add_facade_bands_and_windows(b, "N", my1, mx0, mx1, ze, skip_ranges=[(cx0 - 0.3, cx1 + 0.3), (nx0 - 0.2, nx1 + 0.2)])
    add_facade_bands_and_windows(b, "E", mx1, my0, my1, ze, add_vents=False, add_downspouts=False)

    add_facade_bands_and_windows(b, "W", wx0, wy0, wy1, ze, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "S", wy0, wx0, wx1, ze, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "N", wy1, wx0, wx1, ze, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "E", wx1, wy0, wy1, ze, skip_ranges=[(my0 - 0.2, my1 + 0.2)], add_vents=False, add_downspouts=False)

    cy_m = 0.5 * (my0 + my1)
    add_small_projection(b, nx0, nx1, ny0, ny1, ze, ze + 1.80, "N", cy_m, skirt_bot=-6.5)


def build_ward_r4(b: ArchMeshBuilder):
    """Row 4 (ward_rc_r4_1935): 1935 소아과·제1내과 병동 (nak_0000017674/18028/18017, 처마 8.64m, 용마루 11.18m, 4寸)."""
    cx, cz = -1.58, -142.48
    ze, zr = 8.64, 11.18
    # Main bar: X=[-41.81, 38.65], Z=[-148.91, -136.04]
    mx0, mx1, my0, my1 = w2l(-41.81, 38.65, -148.91, -136.04, cx, cz)
    cx0, cx1 = -1.12 - cx, 2.98 - cx

    add_rc_block_body(b, mx0, mx1, my0, my1, ze, skirt_bot=-6.5)
    add_eave_ring(b, mx0, mx1, my0, my1, ze, overhang=0.52)
    add_hip_roof(b, mx0, mx1, my0, my1, ze, zr, overhang=0.52)

    add_facade_bands_and_windows(b, "S", my0, mx0, mx1, ze, skip_ranges=[(cx0 - 0.3, cx1 + 0.3)])
    add_facade_bands_and_windows(b, "N", my1, mx0, mx1, ze)
    add_facade_bands_and_windows(b, "W", mx0, my0, my1, ze, add_vents=False, add_downspouts=False)
    add_facade_bands_and_windows(b, "E", mx1, my0, my1, ze, add_vents=False, add_downspouts=False)

    # Two subtle gable dormers on south roof and three on north roof per nak_0000018028.jpg
    for dx in (-11.0, 11.0):
        # South dormer gable accent (clear above roof plane)
        b.add_prism_xz([(dx - 2.1, ze + 0.08), (dx + 2.1, ze + 0.08), (dx, ze + 1.55)], my0 - 0.45, my0 + 1.80, "slate_roof", 1.8)
    for dx in (-11.0, 0.9 - cx, 11.0):
        b.add_prism_xz([(dx - 2.1, ze + 0.08), (dx + 2.1, ze + 0.08), (dx, ze + 1.55)], my1 - 1.80, my1 + 0.45, "slate_roof", 1.8)


def add_corridor_segment(b: ArchMeshBuilder, x0, x1, y0, y1, skirt_bot=-5.0):
    """
    중앙 연결복도 1개 구간 (nak_0000017849 / 18028 / 17536 기준):
    1층 밀폐 RC 복도(높이 4.40m, 동·서 3x3 격자창 및 출입문) + 2층 밝은 평지붕 옥상 보행 테라스 + 양측 철제 난간(높이 5.45m).
    """
    z_roof = 4.40
    # Granite foundation skirt & plinth
    b.add_box(x0 - 0.05, x1 + 0.05, y0, y1, skirt_bot, 0.35, "granite_dark", 2.0)
    b.add_box(x0 - 0.02, x1 + 0.02, y0, y1, 0.35, 0.78, "granite", 1.8)
    # 1F enclosed corridor body (white_plaster, 0.78 .. 4.18m)
    b.add_box(x0, x1, y0, y1, 0.78, z_roof - 0.22, "white_plaster", 2.0)
    # Concrete terrace deck / eave cornice slab (4.18 .. 4.42m, projects +0.20m E/W)
    b.add_box(x0 - 0.20, x1 + 0.20, y0, y1, z_roof - 0.22, z_roof + 0.02, "clapboard_trim", 2.2)

    # 2F rooftop open walkway railings on both East and West edges (4.42 .. 5.45m)
    for rx in (x0 - 0.08, x1 + 0.08):
        # Low concrete curb (4.42 .. 4.58m)
        b.add_box(rx - 0.06, rx + 0.06, y0 + 0.05, y1 - 0.05, z_roof + 0.02, z_roof + 0.18, "clapboard_trim", 1.4)
        # Top & mid horizontal steel pipe rails
        b.add_oriented_cylinder((rx, y0 + 0.1, z_roof + 1.02), (rx, y1 - 0.1, z_roof + 1.02), 0.032, 0.032, 6, "copper_trim", smooth=False)
        b.add_oriented_cylinder((rx, y0 + 0.1, z_roof + 0.62), (rx, y1 - 0.1, z_roof + 0.62), 0.024, 0.024, 6, "copper_trim", smooth=False)
        # Vertical posts every ~2.2m
        span = y1 - y0
        np_ = max(2, int(round(span / 2.2)))
        for ip in range(np_ + 1):
            py = y0 + 0.15 + (span - 0.30) * (ip / np_)
            b.add_oriented_cylinder((rx, py, z_roof + 0.18), (rx, py, z_roof + 1.04), 0.028, 0.028, 6, "copper_trim", smooth=False)

    # 1F East & West corridor windows (square 3x3 panes, ~3.4m spacing per nak_0000018028)
    span = y1 - y0
    nw = max(2, int(round((span - 2.0) / 3.4)))
    for iw in range(nw):
        yc = y0 + 1.0 + (span - 2.0) * ((iw + 0.5) / nw)
        for face, wc in (("W", x0), ("E", x1)):
            add_rc_window(b, face, wc, yc, 1.55, 3.35, 1.35)


def build_corridor_s(b: ArchMeshBuilder):
    """남측 중앙 연결복도 (corridor_rc_center_s_1940, 4·5기): 본관–1열 및 1열–2열."""
    cx, cz = 0.93, -41.09
    # Seg 1: Main north (-12.25) -> Row 1 south (-34.78)
    s1 = w2l(-1.12, 2.98, -34.78, -12.25, cx, cz)
    # Seg 2: Row 1 north (-47.65) -> Row 2 south (-69.93)
    s2 = w2l(-1.12, 2.98, -69.93, -47.65, cx, cz)
    add_corridor_segment(b, *s1, skirt_bot=-5.0)
    add_corridor_segment(b, *s2, skirt_bot=-5.0)


def build_corridor_n(b: ArchMeshBuilder):
    """북측 중앙 연결복도 (corridor_rc_center_n_1936, 4기): 2열–3열 및 3열–4열."""
    cx, cz = 0.93, -109.43
    # Seg 3: Row 2 north (-82.81) -> Row 3 south (-103.85)
    s3 = w2l(-1.12, 2.98, -103.85, -82.81, cx, cz)
    # Seg 4: Row 3 north (-116.72) -> Row 4 south (-136.04)
    s4 = w2l(-1.12, 2.98, -136.04, -116.72, cx, cz)
    add_corridor_segment(b, *s3, skirt_bot=-5.0)
    add_corridor_segment(b, *s4, skirt_bot=-5.0)


TARGETS = [
    ("ward_rc_r1_1940", build_ward_r1),
    ("ward_rc_r2_1939", build_ward_r2),
    ("ward_rc_r3_1936", build_ward_r3),
    ("ward_rc_r4_1935", build_ward_r4),
    ("corridor_rc_center_s_1940", build_corridor_s),
    ("corridor_rc_center_n_1936", build_corridor_n),
]


def export_glb(model_name, root, mesh_objs):
    from arch_lib import guard_master_model_write
    glb_path = os.path.join(MODELS_DIR, f"{model_name}.glb")
    guard_master_model_write(model_id=model_name, target_path=glb_path)
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for obj in mesh_objs:
        obj.select_set(True)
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
        "model": model_name,
        "glb": glb_path,
        "glb_kb": os.path.getsize(glb_path) // 1024 if os.path.exists(glb_path) else 0,
        "verts": sum(len(o.data.vertices) for o in mesh_objs),
        "polys": sum(len(o.data.polygons) for o in mesh_objs),
    }


def main():
    for model_name, builder_fn in TARGETS:
        clear_scene()
        mats = build_shared_materials()
        col_root = ensure_collection(f"Col_{model_name}")
        root = bpy.data.objects.new(f"{model_name}_Root", None)
        root.empty_display_type = "ARROWS"
        col_root.objects.link(root)

        builder = ArchMeshBuilder(f"{model_name}_01_Body", mats)
        builder_fn(builder)
        obj = builder.build_object(col_root, parent=root)

        info = export_glb(model_name, root, [obj])
        print(f"[WARDS45] Exported {model_name} -> {info['glb']} ({info['glb_kb']} KB, {info['verts']} verts, {info['polys']} polys)")


if __name__ == "__main__":
    main()
