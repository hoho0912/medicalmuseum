#!/usr/bin/env python3
"""
Precision Architectural 3D Models for Split Era 2 (1910–1923 조선총독부의원 확장)
and Era 3 (1924–1945 경성제국대학 · 부속의원) Landmark Complexes (9 GLB models):
  1. nurses_dorm_1911      (1911 조선총독부의원 간호부기숙사 看護婦寄宿舎)
  2. psych_ward_1913       (1913 제생원 정신병실 · 동 제8호 병실 精神病室)
  3. charity_ward_sw       (남서측 시료병실 · 분병실 H자 병동, Era 2/3 공유)
  4. keijo_hosp_surg_1930  (부속의원 수술실 · 외과처치병동 手術室)
  5. outpatient_rc_1932    (1932 경성의전 부속의원 철근콘크리트 3층 외래진료소 醫院外來診療所)
  6. keijo_psych_1927      (1927 경성제대 부속의원 서북측 신축 정신병동)
  7. keijo_med_west_basic  (경성제대 의학부 기초의학교실 · 합동강의동)
  8. keijo_med_east_quad   (경성제대 의학부 본관 동측 중정익부)
  9. keijo_univ_law_lit    (동숭동 경성제국대학 법문학부 · 중앙도서관 본교사)
"""
import math
import os
import sys
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arch_lib import (
    BASE_DIR,
    ArchMeshBuilder,
    add_window,
    build_shared_materials,
    clear_scene,
    ensure_collection,
    save_export_render,
    setup_studio,
)


def _add_brick_wing(b, x0, x1, y0, y1, eave_z, ridge_z, skirt=-7.5, stories=2, wall_mat="red_brick", roof_mat="slate_roof", flat_roof=False):
    b.add_box(x0 - 0.18, x1 + 0.18, y0 - 0.18, y1 + 0.18, skirt, -0.02, "granite_dark", 2.2)
    b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, -0.04, 0.80, "plinth_brick", 1.3)
    b.add_box(x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, 0.76, 0.96, "granite", 1.8)
    b.add_box(x0, x1, y0, y1, 0.94, eave_z, wall_mat, 1.45)
    if stories >= 2:
        b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, 4.15, 4.42, "granite", 1.8)
    if stories >= 3:
        b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, 7.65, 7.92, "granite", 1.8)
    b.add_box(x0 - 0.22, x1 + 0.22, y0 - 0.22, y1 + 0.22, eave_z - 0.26, eave_z, "granite", 1.8)
    if flat_roof:
        # 4 perimeter parapet walls + granite coping framing a dark recessed roof deck
        p_top = ridge_z
        pw = 0.46
        deck_z = eave_z + 0.18
        # Recessed dark weatherproof roof deck
        b.add_box(x0 + 0.15, x1 - 0.15, y0 + 0.15, y1 - 0.15, eave_z - 0.10, deck_z, "slate_roof", 2.4)
        # Perimeter parapet walls (N, S, W, E)
        for (px0, px1, py0, py1) in (
            (x0, x1, y1 - pw, y1),
            (x0, x1, y0, y0 + pw),
            (x0, x0 + pw, y0 + pw, y1 - pw),
            (x1 - pw, x1, y0 + pw, y1 - pw),
        ):
            b.add_box(px0, px1, py0, py1, eave_z, p_top - 0.16, wall_mat, 1.45)
            b.add_box(px0 - 0.08, px1 + 0.08, py0 - 0.08, py1 + 0.08, p_top - 0.18, p_top, "granite", 1.8)
    else:
        b.add_box(x0 - 0.28, x1 + 0.28, y0 - 0.28, y1 + 0.28, eave_z, eave_z + 0.16, "copper_trim", 1.6)
        b.add_hip_roof(x0, x1, y0, y1, eave_z + 0.14, ridge_z, roof_mat, "copper_trim", overhang=0.52)


def _populate_wing_windows(b, x0, x1, y0, y1, stories=2, wall_mat="red_brick", arch_top=False):
    w = x1 - x0
    d = y1 - y0
    lvl_ranges = [(1.28, 3.72)]
    if stories >= 2:
        lvl_ranges.append((4.72, 7.22))
    if stories >= 3:
        lvl_ranges.append((8.22, 10.75))

    if w >= 7.5:
        nb = max(2, int(round((w - 2.6) / 3.4)))
        span = w - 3.0
        for i in range(nb):
            wx = (x0 + x1) * 0.5 - span * 0.5 + span * (i / max(1, nb - 1))
            for li, (z0, z1) in enumerate(lvl_ranges):
                use_arch = (stories == 1) or (arch_top and li == len(lvl_ranges) - 1)
                add_window(b, "S", y0, wx, z0, z1, 1.24, arched=use_arch, keystone=True, panes_x=2, panes_z=3, surround_mk=wall_mat)
                add_window(b, "N", y1, wx, z0, z1, 1.24, arched=use_arch, keystone=True, panes_x=2, panes_z=3, surround_mk=wall_mat)
    if d >= 7.5:
        nb = max(2, int(round((d - 2.6) / 3.4)))
        span = d - 3.0
        for i in range(nb):
            wy = (y0 + y1) * 0.5 - span * 0.5 + span * (i / max(1, nb - 1))
            for li, (z0, z1) in enumerate(lvl_ranges):
                use_arch = (stories == 1) or (arch_top and li == len(lvl_ranges) - 1)
                add_window(b, "W", x0, wy, z0, z1, 1.24, arched=use_arch, keystone=True, panes_x=2, panes_z=3, surround_mk=wall_mat)
                add_window(b, "E", x1, wy, z0, z1, 1.24, arched=use_arch, keystone=True, panes_x=2, panes_z=3, surround_mk=wall_mat)


def build_nurses_dorm_1911():
    """1911 Nurses' Dormitory (看護婦寄宿舎, 61.5m × 11.4m + NW entrance porch)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("NursesDorm_1911")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("NursesDorm1911_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("NursesDorm1911_01_Main", mats)
    _add_brick_wing(b, -30.5, 30.5, -5.7, 5.7, eave_z=6.25, ridge_z=8.35, skirt=-7.2, stories=2, wall_mat="red_brick")
    _add_brick_wing(b, -6.5, 2.5, 5.4, 10.6, eave_z=6.25, ridge_z=8.05, skirt=-7.2, stories=2, wall_mat="red_brick")
    _populate_wing_windows(b, -30.5, 30.5, -5.7, 5.7, stories=2, wall_mat="red_brick")
    # Roof ventilators
    for vx in (-16.0, 16.0):
        b.add_cylinder(vx, 0.0, 8.2, 9.05, 0.42, 0.42, 8, "copper_trim", rot_z=math.pi / 8)
        b.add_cylinder(vx, 0.0, 9.05, 9.55, 0.48, 0.04, 8, "slate_roof", rot_z=math.pi / 8)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-38.0, 36.0, 18.0), cam_target=(0.0, 0.0, 4.0))
    return save_export_render("nurses_dorm_1911", root, [obj])


def build_psych_ward_1913():
    """1913 Jesaengwon / East 8th Psychiatric Ward (精神病室, H-courtyard 41.2m × 21.2m)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("PsychWard_1913")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("PsychWard1913_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("PsychWard1913_01_Main", mats)
    wings = [
        (-20.4, 20.4, 4.2, 10.6),    # North bar
        (-20.4, 20.4, -10.6, -4.2),  # South bar
        (-15.5, -9.5, -5.0, 5.0),    # West court link
        (9.5, 15.5, -5.0, 5.0),      # East court link
        (-3.6, 3.6, 10.2, 14.5),     # North entry pavilion
    ]
    for (x0, x1, y0, y1) in wings:
        _add_brick_wing(b, x0, x1, y0, y1, eave_z=4.85, ridge_z=7.15, skirt=-8.8, stories=1, wall_mat="red_brick")
        _populate_wing_windows(b, x0, x1, y0, y1, stories=1, wall_mat="red_brick")

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(32.0, -34.0, 18.0), cam_target=(0.0, 0.0, 3.5))
    return save_export_render("psych_ward_1913", root, [obj])


def build_charity_ward_sw():
    """Southwest H-shaped Charity / Branch Ward (病室, 63.0m × 23.0m)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("CharityWard_SW")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("CharityWardSW_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("CharityWardSW_01_Main", mats)
    wings = [
        (-31.0, 31.0, -4.8, 4.8),     # Long main spine
        (-31.0, -21.5, -11.4, 11.4),  # West cross wing
        (21.5, 31.0, -11.4, 11.4),    # East cross wing
        (-4.5, 4.5, 4.5, 11.8),       # North corridor connector
    ]
    for (x0, x1, y0, y1) in wings:
        _add_brick_wing(b, x0, x1, y0, y1, eave_z=4.75, ridge_z=6.95, skirt=-5.5, stories=1, wall_mat="red_brick")
        _populate_wing_windows(b, x0, x1, y0, y1, stories=1, wall_mat="red_brick")

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-42.0, -38.0, 20.0), cam_target=(0.0, 0.0, 3.5))
    return save_export_render("charity_ward_sw", root, [obj])


def build_keijo_hosp_surg_1930():
    """Era 3 West Surgical & External-Treatment Complex (手術室, local-centered at [-57.5, -21.1]).

    W5 (2026-12-10): 1928～29 설계도(22726 평면·벽돌 단수 높이, 19189 講義室)와 사진 2.4(1960년대 항공, W1 카메라 되비춤)로 다시 만든다.
    근거 표: out/era_restore_20261210/west_v2/W5_parts_table.md, W5_window_table.md.
    로컬 좌표: x = 뷰어 x + 57.5, y = -(뷰어 z + 21.1), z = 바닥(해발 47.36m)부터. 바닥과 뷰어 땅높이(46.90m)의 차 0.47m는 manifest offset[1]로 준다.
    벽돌 1단 = 2寸2分5厘 = 0.0682m (18400 「162B」 = 「36.45」尺). 모든 동은 난간 두른 평지붕(22726 범례 「屋根勾配ハ→」, 사진 2.4).
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KeijoHospSurg_1930")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoHospSurg1930_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("KeijoHospSurg1930_01_Main", mats)
    B = 0.0682  # 벽돌 1단(m)
    WALL, DECK, COPE = "ochre_tile", "lime_ridge", "lime_ridge"
    Z_BOT = -9.0  # 비탈 아래까지 벽을 내린다(南家 남쪽 땅은 바닥보다 7.8m 낮다, dem_grid)

    def rounded(p_prev, corner, p_next, r, n=8):
        """corner 모서리를 반지름 r 4분의 1 원으로 바꾼 점 목록(corner 자리에 넣는다)."""
        def unit(q):
            dx, dy = q[0] - corner[0], q[1] - corner[1]
            ln = math.hypot(dx, dy)
            return dx / ln, dy / ln
        ua, ub = unit(p_prev), unit(p_next)
        c = (corner[0] + (ua[0] + ub[0]) * r, corner[1] + (ua[1] + ub[1]) * r)
        s = (corner[0] + ua[0] * r, corner[1] + ua[1] * r)
        e = (corner[0] + ub[0] * r, corner[1] + ub[1] * r)
        a0, a1 = math.atan2(s[1] - c[1], s[0] - c[0]), math.atan2(e[1] - c[1], e[0] - c[0])
        d = a1 - a0
        while d > math.pi:
            d -= 2 * math.pi
        while d < -math.pi:
            d += 2 * math.pi
        return [(c[0] + r * math.cos(a0 + d * k / n), c[1] + r * math.sin(a0 + d * k / n)) for k in range(n + 1)]

    # (이름, 평면(로컬 x, y), 난간 꼭대기 높이 m, 근거)
    sw_arc = rounded((-29.1, -46.0), (-29.1, -49.3), (-19.6, -49.3), 1.4)
    lec_arc = rounded((-12.24, -16.37), (-12.24, -28.95), (-2.17, -28.95), 4.0)
    parts = [
        ("북쪽 날개", [(-27.8, 13.9), (17.8, 13.9), (17.8, 20.8), (-7.5, 20.8), (-7.5, 25.4), (-27.8, 25.4)], 200 * B,
         "사진 2.4 남쪽 면 난간 되비춤 z -35.0, 동쪽 끝 x -39.7, 건너편 난간 z -41.9(동쪽)·-46.0(x -65 서쪽); 높이 글자 없음(北家 200B)"),
        ("北家", [(-25.51, -3.1), (-22.25, -5.43), (-22.25, -8.46), (-15.96, -8.46), (-15.96, 13.9), (-25.74, 13.9)], 200 * B,
         "22726 「200B」, 동쪽 면 사진 B1·B2"),
        ("北家 外科手術室 동", [(-16.0, -13.3), (11.0, -13.3), (11.0, -4.9), (-16.0, -4.9)], 179 * B,
         "22726 「179B」, 북쪽 면 사진 M1·M2"),
        ("가운데 돌출 동", [(-15.96, -21.26), (-15.96, -8.46), (-31.1, -8.46), (-31.1, -18.0), (-25.84, -18.0), (-25.84, -21.26)], 162 * B,
         "22726 평면, 서쪽 면 사진 (220,987)(315,1025) x -88.6, 높이 글자 없음(162B)"),
        ("南家", [(-29.1, -46.0), (-16.4, -46.0), (-16.4, -21.26), (-29.1, -21.26)], 162 * B,
         "22726·18400 「162B」, 서쪽·남쪽 면 사진 S1～S4"),
        ("南家 남쪽 끝 돌출", [(-19.6, -46.0), (-19.6, -49.3)] + list(reversed(sw_arc)) + [(-29.1, -46.0)], 139 * B,
         "22726 「139B」, 남서 둥근 모서리"),
        ("강의실 동", [(-12.24, -16.37), (-1.06, -16.37), (-1.06, -22.43), (0.33, -22.43), (0.33, -26.45), (-2.17, -28.95)] + list(reversed(lec_arc))[:-1] + [(-12.24, -24.95)], 182 * B,
         "높이 사진 (570,907)(630,925) 해발 59.8～59.9 = 182B; 서남 둥근 모서리 반지름 4m(사진), 동남 깎은 모서리(19189)"),
        ("강의실 동 남쪽 이음", [(-16.34, -30.58), (-12.24, -30.58), (-12.24, -21.26), (-16.34, -21.26)], 162 * B,
         "22726 평면, 높이 글자 없음(162B)"),
        ("안과수술실 동", [(-16.34, -38.03), (-12.24, -38.03), (-11.08, -37.1), (-11.08, -31.51), (-12.24, -30.58), (-16.34, -30.58)], 162 * B,
         "22726 오각, 높이 글자 없음(162B)"),
    ]
    STAIR_TOP = 64.0 - 47.36  # 사진 2.4 계단탑 꼭대기 해발 64.0
    towers = [
        ("계단탑", [(-18.99, -18.79), (-15.36, -18.79), (-15.36, -13.95), (-18.99, -13.95)], STAIR_TOP, "22726 「14.5」「7.0」尺, 꼭대기 사진"),
        ("북쪽 날개 탑옥", [(-17.1, 21.2), (-12.2, 21.2), (-12.2, 25.4), (-17.1, 25.4)], STAIR_TOP, "사진 지붕 모서리 4점 (44,725)(83,740)(148,718)(95,708)을 64.0에 되비춤, 북쪽 날개 지붕 안에 드는 높이"),
    ]

    def ccw(pts):
        return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) > 0

    def inside(pt, pts):
        x, y = pt
        c = False
        for i in range(len(pts)):
            (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % len(pts)]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
        return c

    def covered(pt, z, me):
        """pt(로컬 x, y)가 다른 동 안이고 그 동 꼭대기가 z보다 높으면 True."""
        return any(nm != me and top > z and inside(pt, pp) for nm, pp, top, _ in parts + towers)

    def solid(pts, z0, z1, mat_side, mat_top):
        """평면 pts를 z0～z1로 세운 닫힌 기둥. 윗면이 평지붕 면이다."""
        if not ccw(pts):
            pts = list(reversed(pts))
        bm = b.bm
        lo = [bm.verts.new((x, y, z0)) for x, y in pts]
        hi = [bm.verts.new((x, y, z1)) for x, y in pts]
        n = len(pts)
        side = [bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i])) for i in range(n)]
        top = bm.faces.new(hi)
        bot = bm.faces.new(list(reversed(lo)))
        for f in side + [bot]:
            f.material_index = b._get_mat_index(mat_side)
        top.material_index = b._get_mat_index(mat_top)
        b._apply_box_uv(side + [top, bot], tile_m=1.45)

    def parapet(pts, top, me, h=0.9, t=0.3):
        """바깥 둘레에만 난간: 변을 1m 이하로 나눠, 바깥쪽 0.4m 점이 같은 높이 이상 동 안이면 뺀다."""
        if not ccw(pts):
            pts = list(reversed(pts))
        n = len(pts)
        for i in range(n):
            (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
            ln = math.hypot(x2 - x1, y2 - y1)
            if ln < 1e-3:
                continue
            ux, uy = (x2 - x1) / ln, (y2 - y1) / ln
            nx, ny = uy, -ux  # 반시계 다각형의 바깥 법선
            k = max(1, int(math.ceil(ln / 1.0)))
            for j in range(k):
                a, c = ln * j / k, ln * (j + 1) / k
                mx, my = x1 + ux * (a + c) * 0.5, y1 + uy * (a + c) * 0.5
                if covered((mx + nx * 0.4, my + ny * 0.4), top - 0.05, me):
                    continue
                rot = math.atan2(uy, ux)
                L = (c - a) + 0.06
                b.add_oriented_box(mx - nx * t * 0.5, my - ny * t * 0.5, top - h * 0.5 - 0.06, L, t, h - 0.12, rot, WALL, 1.45)
                b.add_oriented_box(mx - nx * (t * 0.5 - 0.04), my - ny * (t * 0.5 - 0.04), top - 0.07, L, t + 0.12, 0.14, rot, COPE, 1.8)

    for nm, pts, top, _ in parts:
        solid(pts, Z_BOT, top - 0.9, WALL, DECK)
        parapet(pts, top, nm)
    for nm, pts, top, _ in towers:
        solid(pts, 8.0, top, WALL, DECK)
        parapet(pts, top, nm, h=0.45, t=0.25)
        # 탑 윗면 처마 띠
        x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
        y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
        b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, top - 0.75, top - 0.6, COPE, 1.8)

    # 창: (면, 벽 좌표, u0, u1, 무리 수, 무리마다 창 수, 동 꼭대기, 차양, 동) — W5_window_table.md(W6에서 사진의 두 개씩 붙은 무리로 고침)
    # 무리 사이에 세로 벽기둥을 둔다(사진 2.4 북쪽 날개 남쪽 면·南家 서쪽 면). 지하 줄은 두지 않는다(사진에서 보이지 않음).
    def rows_for(top):
        sh = (top - 1.5) / 3.0
        return [(k * sh + 0.95, k * sh + sh - 0.7) for k in range(3)]

    T_N, T_W, T_S, T_L, T_E = 200 * B, 179 * B, 162 * B, 182 * B, 139 * B
    runs = [
        ("S", 13.9, -15.96, 17.8, 9, 2, T_N, False, "북쪽 날개"),  # 사진: 두 개씩 붙은 무리 간격 3.79m
        ("N", 25.4, -27.8, -7.5, 5, 2, T_N, False, "북쪽 날개"),
        ("N", 20.8, -7.5, 17.8, 7, 2, T_N, False, "북쪽 날개"),
        ("E", -7.5, 20.8, 25.4, 1, 1, T_N, False, "북쪽 날개"),
        ("E", 17.8, 13.9, 20.8, 1, 2, T_N, False, "북쪽 날개"),
        ("W", -27.8, 13.9, 25.4, 3, 2, T_N, False, "북쪽 날개"),
        ("W", -25.74, -3.1, 13.9, 4, 2, T_N, False, "北家"),
        ("E", -15.96, -4.9, 13.9, 5, 2, T_N, False, "北家"),
        ("N", -4.9, -15.96, 11.0, 7, 2, T_W, False, "北家 外科手術室 동"),
        ("E", 11.0, -13.3, -4.9, 1, 2, T_W, False, "北家 外科手術室 동"),
        ("S", -13.3, -15.96, 11.0, 7, 2, T_W, False, "北家 外科手術室 동"),
        ("W", -31.1, -18.0, -8.46, 1, 3, T_S, True, "가운데 돌출 동"),
        ("N", -8.46, -31.1, -22.25, 1, 2, T_S, False, "가운데 돌출 동"),
        ("S", -18.0, -31.1, -25.84, 1, 2, T_S, False, "가운데 돌출 동"),
        ("W", -29.1, -46.0, -21.26, [-46.0, -40.02, -34.51, -28.55, -22.84, -21.26], [2, 1, 2, 2, 0], T_S, False, "南家"),  # 사진 벽기둥 z 18.92·13.41·7.45·1.74 되비춤
        ("N", -21.26, -29.1, -25.84, 1, 1, T_S, False, "南家"),
        ("E", -16.4, -46.0, -38.03, 1, 2, T_S, False, "南家"),
        ("S", -46.0, -19.6, -16.4, 1, 1, T_S, False, "南家"),
        ("S", -49.3, -27.7, -19.6, 2, 2, T_E, False, "南家 남쪽 끝 돌출"),
        ("E", -19.6, -49.3, -46.0, 1, 1, T_E, False, "南家 남쪽 끝 돌출"),
        ("W", -12.24, -21.26, -16.37, 1, 2, T_L, False, "강의실 동"),
        ("S", -28.95, -8.24, -2.17, 1, 2, T_L, False, "강의실 동"),
        ("N", -16.37, -12.24, -1.06, 3, 2, T_L, False, "강의실 동"),
        ("E", -1.06, -22.43, -16.37, 1, 2, T_L, False, "강의실 동"),
        ("E", 0.33, -26.45, -22.43, 1, 1, T_L, False, "강의실 동"),
        ("E", -11.08, -37.1, -31.51, 1, 2, T_S, False, "안과수술실 동"),
        ("S", -38.03, -16.34, -12.24, 1, 1, T_S, False, "안과수술실 동"),
    ]
    out_n = {"S": (0.0, -1.0), "N": (0.0, 1.0), "W": (-1.0, 0.0), "E": (1.0, 0.0)}
    WW, GAP = 1.0, 0.35  # 창 폭, 한 무리 안 창 사이
    for face, wc, u0, u1, g, k, top, awn, me in runs:
        bounds = g if isinstance(g, list) else [u0 + (u1 - u0) * i / g for i in range(g + 1)]
        ks = k if isinstance(k, list) else [k] * (len(bounds) - 1)
        ox, oy = out_n[face]
        rr = rows_for(top)
        for gi in range(len(bounds) - 1):
            uc = (bounds[gi] + bounds[gi + 1]) * 0.5
            us = [uc + (j - (ks[gi] - 1) * 0.5) * (WW + GAP) for j in range(ks[gi])]
            for ri, (z0, z1) in enumerate(rr):
                for u in us:
                    px, py = (wc, u) if face in ("W", "E") else (u, wc)
                    if covered((px + ox * 0.4, py + oy * 0.4), z1, me):
                        continue
                    add_window(b, face, wc, u, z0, z1, WW, keystone=False, panes_x=2, panes_z=3, surround_mk=WALL, trim_mk="granite", sash_mk="sash_white")
                    if awn and ri == len(rr) - 1:
                        # 흰 차양(사진 2.4 가운데 돌출 동 서쪽 면·南家 남쪽 끝 둥근 모서리 아래): 창 위에서 0.9m 내민 비스듬한 판
                        zt = z1 + 0.30
                        if face == "W":
                            b.add_prism_xz([(wc, zt), (wc - 0.9, zt - 0.55), (wc - 0.9, zt - 0.65), (wc, zt - 0.10)], u - 0.62, u + 0.62, "sash_white", 1.0)
                        elif face == "S":
                            b.add_prism_yz([(wc, zt), (wc - 0.9, zt - 0.55), (wc - 0.9, zt - 0.65), (wc, zt - 0.10)], u - 0.62, u + 0.62, "sash_white", 1.0)
            # 무리 사이 세로 벽기둥(폭 0.55m, 0.18m 내밈)
            if gi > 0:
                ub = bounds[gi]
                px, py = (wc, ub) if face in ("W", "E") else (ub, wc)
                if not covered((px + ox * 0.4, py + oy * 0.4), 1.0, me):
                    zt = top - 0.9
                    if face == "S":
                        b.add_box(ub - 0.275, ub + 0.275, wc - 0.18, wc + 0.02, -1.0, zt, WALL, 1.45)
                    elif face == "N":
                        b.add_box(ub - 0.275, ub + 0.275, wc - 0.02, wc + 0.18, -1.0, zt, WALL, 1.45)
                    elif face == "W":
                        b.add_box(wc - 0.18, wc + 0.02, ub - 0.275, ub + 0.275, -1.0, zt, WALL, 1.45)
                    else:
                        b.add_box(wc - 0.02, wc + 0.18, ub - 0.275, ub + 0.275, -1.0, zt, WALL, 1.45)
    # 南家 남쪽 끝 돌출 서쪽 면, 둥근 모서리 바로 아래 차양 달린 창 1(사진 2.4 차양 가운데 (675,1171)). 위 줄을 난간 바로 아래까지 올린다.
    add_window(b, "W", -29.1, -47.45, 6.3, 8.05, 0.85, keystone=False, panes_x=2, panes_z=3, surround_mk=WALL, trim_mk="granite", sash_mk="sash_white")
    b.add_prism_xz([(-29.1, 8.35), (-29.7, 7.95), (-29.7, 7.85), (-29.1, 8.25)], -47.9, -47.0, "sash_white", 1.0)
    # 가운데 돌출 동 서쪽 면 1층 위 길게 내민 차양(사진 (225～315, 1095～1120))
    sh_s = (T_S - 1.5) / 3.0
    b.add_box(-32.3, -31.1, -17.6, -8.9, sh_s - 0.12, sh_s + 0.06, "granite", 1.8)
    # 계단탑 창·문(사진: 서쪽 면 창 1·문 1, 북쪽 면 좁은 창 3), 탑옥 창·문
    add_window(b, "W", -18.99, -17.4, T_S + 1.0, T_S + 3.2, 1.0, keystone=False, panes_x=2, panes_z=3, surround_mk=WALL)
    add_window(b, "W", -18.99, -15.0 - 0.9, T_S + 0.05, T_S + 2.3, 1.0, keystone=False, panes_x=1, panes_z=2, is_door=True, surround_mk=WALL)
    for u in (-18.1, -17.17, -16.24):
        add_window(b, "N", -13.95, u, T_N - 0.6, T_N + 1.9, 0.5, keystone=False, panes_x=1, panes_z=3, surround_mk=WALL)
    add_window(b, "S", 21.2, -15.7, T_N - 0.85, T_N + 1.3, 0.9, keystone=False, panes_x=1, panes_z=2, is_door=True, surround_mk=WALL)
    add_window(b, "S", 21.2, -13.6, T_N - 0.1, T_N + 1.4, 0.9, keystone=False, panes_x=2, panes_z=2, surround_mk=WALL)
    add_window(b, "W", -17.1, 23.0, T_N - 0.1, T_N + 1.4, 0.9, keystone=False, panes_x=2, panes_z=2, surround_mk=WALL)

    # 굴뚝: 사진 2.4 왼쪽 앞, 위로 가늘어지는 벽돌 원통. 자리 뷰어 (-102, -2), 땅 해발 43.47(W3), 꼭대기·굵기는 사진 폭(위 약 40px, 아래 약 60px)
    # W6: 꼭대기 가운데 화소 (103.5,781)을 80.75m에 되비춘 자리 뷰어 (-103.89, -0.63), 땅 해발 43.38(dem_grid). 굵기는 화소 폭 비교로 그대로.
    from arch_lib import make_pbr_mat
    mats["chimney_dark"] = make_pbr_mat("Mat_ChimneyDark", normal_file="plinth_brick_normal.png", base_color=(0.042, 0.036, 0.033, 1.0), roughness=0.92, normal_strength=1.0)
    cx, cy = -46.39, -20.47
    g0, g1 = 43.38 - 47.36, 80.75 - 47.36
    b.add_cylinder(cx, cy, g0 - 1.0, g0 + 1.2, 2.1, 2.1, 16, "chimney_dark", 1.3)
    b.add_cylinder(cx, cy, g0 + 1.2, g1 - 0.8, 1.75, 1.0, 18, "chimney_dark", 1.6, smooth=True)  # 사진 밝기 59: 짙은 벽돌
    b.add_cylinder(cx, cy, g1 - 0.8, g1, 1.15, 1.15, 18, "chimney_dark", 1.3)
    b.add_cylinder(cx, cy, g1 - 0.05, g1 + 0.01, 0.8, 0.8, 18, "shadow_void")

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-44.0, -45.0, 24.0), cam_target=(0.0, 0.0, 5.0))
    return save_export_render("keijo_hosp_surg_1930", root, [obj])


def build_outpatient_rc_1932():
    """1932 Keijo Medical College / Hospital SE RC 3-Story Modernist Wing (60.0m × 14.2m)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("OutpatientRC_1932")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("OutpatientRC1932_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("OutpatientRC1932_01_Main", mats)
    _add_brick_wing(b, -30.0, 30.0, -7.1, 7.1, eave_z=10.6, ridge_z=11.45, skirt=-7.8, stories=3, wall_mat="white_plaster", flat_roof=True)
    _populate_wing_windows(b, -30.0, 30.0, -7.1, 7.1, stories=3, wall_mat="white_plaster")
    # Modernist 1932 4-story central staircase penthouse & cantilevered NW entrance canopy
    b.add_box(-4.5, 4.5, 1.0, 7.3, 10.6, 13.9, "white_plaster", 1.6)
    b.add_box(-4.7, 4.7, 0.8, 7.5, 13.7, 14.0, "granite", 1.8)
    b.add_box(-2.4, 2.4, 7.22, 7.38, 2.2, 13.1, "glass", 1.0)
    b.add_box(-5.2, 5.2, 7.0, 9.8, 3.6, 4.05, "granite", 1.6)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-38.0, 36.0, 22.0), cam_target=(0.0, 0.0, 6.0))
    return save_export_render("outpatient_rc_1932", root, [obj])


def build_keijo_psych_1927():
    """1927 Rebuilt Psychiatric Ward on NW Hill (精神病棟, I/H-shaped 2-story 44m × 42m)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KeijoPsych_1927")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoPsych1927_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("KeijoPsych1927_01_Main", mats)
    wings = [
        (-17.0, 17.0, 12.0, 21.0),   # North wing
        (-22.5, 22.5, -21.0, -11.0), # South main wing
        (-5.5, 5.5, -11.5, 12.5),    # Central spine
    ]
    for (x0, x1, y0, y1) in wings:
        _add_brick_wing(b, x0, x1, y0, y1, eave_z=6.6, ridge_z=8.55, skirt=-8.5, stories=2, wall_mat="ochre_tile")
        _populate_wing_windows(b, x0, x1, y0, y1, stories=2, wall_mat="ochre_tile")

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-36.0, -40.0, 22.0), cam_target=(0.0, 0.0, 4.0))
    return save_export_render("keijo_psych_1927", root, [obj])


def build_keijo_med_west_basic():
    """Keijo Imperial Univ. Medical Faculty Basic Sciences Hall (local-centered at [140.9, -236.5])."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KeijoMedWestBasic")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoMedWestBasic_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("KeijoMedWestBasic_01_Main", mats)
    wings = [
        (-8.9, 4.1, -33.5, 34.5),    # Main N-S laboratory spine
        (-18.9, 7.1, 22.5, 34.5),    # North pathology/anatomy wing
        (-17.9, 23.3, -7.5, 4.5),    # Center bridge connecting to keijo_med_main
        (-17.9, 7.1, -33.5, -21.5),  # South biochemistry/lecture wing
    ]
    for (x0, x1, y0, y1) in wings:
        _add_brick_wing(b, x0, x1, y0, y1, eave_z=11.4, ridge_z=12.4, skirt=-10.2, stories=3, wall_mat="ochre_tile", flat_roof=True)
        _populate_wing_windows(b, x0, x1, y0, y1, stories=3, wall_mat="ochre_tile", arch_top=True)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-46.0, -48.0, 26.0), cam_target=(0.0, 0.0, 6.0))
    return save_export_render("keijo_med_west_basic", root, [obj])


def build_keijo_med_east_quad():
    """Keijo Imperial Univ. Medical Faculty East Stream-Front Hall, Lecture Auditorium & Boiler Chimney
    (local-centered at [190.68, -231.0], direct match to 1933 postcard sources/commons/keijo_med_1930s.jpg)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KeijoMedEastQuad")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoMedEastQuad_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("KeijoMedEastQuad_01_Main", mats)

    def add_arched_brick_win(face, coord, u, z0, z1, w, panes_x=2, panes_z=3, fanlight=True):
        """Recessed red-brick semicircular arched window with white multi-pane sash, granite sill & radial fanlight muntins (keijo_med_1930s.jpg)."""
        add_window(
            b, face, coord, u, z0, z1, w,
            round_arch_top=True, keystone=False,
            panes_x=panes_x, panes_z=panes_z,
            surround_mk="red_brick", trim_mk="red_brick", sash_mk="sash_white",
        )
        hw = w * 0.5
        r_fan = hw * 0.88
        zc_fan = z1 - hw
        if face == "E":
            b.add_box(coord - 0.04, coord + 0.14, u - hw - 0.08, u + hw + 0.08, z0 - 0.12, z0 + 0.02, "granite", 1.4)
            if fanlight and z1 - z0 > w * 1.1:
                b.add_box(coord + 0.04, coord + 0.10, u - r_fan, u + r_fan, zc_fan - 0.025, zc_fan + 0.025, "sash_white", 1.0)
                for ang_f in (36, 72, 108, 144):
                    rf = math.radians(ang_f)
                    b.add_oriented_cylinder((coord + 0.075, u, zc_fan), (coord + 0.075, u + math.cos(rf) * r_fan, zc_fan + math.sin(rf) * r_fan), 0.022, 0.022, 4, "sash_white", False)
        elif face == "W":
            b.add_box(coord - 0.14, coord + 0.04, u - hw - 0.08, u + hw + 0.08, z0 - 0.12, z0 + 0.02, "granite", 1.4)
        elif face == "S":
            b.add_box(u - hw - 0.08, u + hw + 0.08, coord - 0.14, coord + 0.04, z0 - 0.12, z0 + 0.02, "granite", 1.4)
            if fanlight and z1 - z0 > w * 1.1:
                b.add_box(u - r_fan, u + r_fan, coord - 0.10, coord - 0.04, zc_fan - 0.025, zc_fan + 0.025, "sash_white", 1.0)
                for ang_f in (36, 72, 108, 144):
                    rf = math.radians(ang_f)
                    b.add_oriented_cylinder((u, coord - 0.075, zc_fan), (u + math.cos(rf) * r_fan, coord - 0.075, zc_fan + math.sin(rf) * r_fan), 0.022, 0.022, 4, "sash_white", False)
        elif face == "N":
            b.add_box(u - hw - 0.08, u + hw + 0.08, coord - 0.04, coord + 0.14, z0 - 0.12, z0 + 0.02, "granite", 1.4)

    def add_triple_attic_slits(face, coord, u_ctr, z0, z1, spacing=0.72, w=0.36):
        """Signature 3-slit arched attic vent cluster under every gable peak in keijo_med_1930s.jpg."""
        for du in (-spacing, 0.0, spacing):
            add_window(
                b, face, coord, u_ctr + du, z0, z1, w,
                round_arch_top=True, keystone=False, panes_x=1, panes_z=1,
                surround_mk="red_brick", trim_mk="red_brick", sash_mk="sash_white",
            )

    def add_ew_gable(x0, x1, y0, y1, ez, rz, stories=2, wall_mk="red_brick", coped_e=True, coped_w=True):
        b.add_box(x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, -11.0, -0.02, "granite_dark", 2.2)
        b.add_box(x0 - 0.10, x1 + 0.10, y0 - 0.10, y1 + 0.10, -0.04, 0.72, "granite", 1.8)
        b.add_box(x0, x1, y0, y1, 0.70, ez, wall_mk, 1.45)
        b.add_box(x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, ez - 0.18, ez, "granite", 1.8)
        cy = 0.5 * (y0 + y1)
        b.add_prism_yz([(y0, ez - 0.04), (y1, ez - 0.04), (cy, rz + 0.06)], x0, x0 + 0.45, wall_mk, 1.45)
        b.add_prism_yz([(y0, ez - 0.04), (y1, ez - 0.04), (cy, rz + 0.06)], x1 - 0.45, x1, wall_mk, 1.45)
        ov_y = 0.45
        ov_x = 0.22
        b.add_prism_yz([(y0 - ov_y, ez - 0.06), (y0 - ov_y, ez + 0.12), (cy, rz + 0.18), (cy, rz)], x0 - ov_x, x1 + ov_x, "giwa_roof", 2.0)
        b.add_prism_yz([(cy, rz), (cy, rz + 0.18), (y1 + ov_y, ez + 0.12), (y1 + ov_y, ez - 0.06)], x0 - ov_x, x1 + ov_x, "giwa_roof", 2.0)
        b.add_box(x0 - ov_x, x1 + ov_x, cy - 0.14, cy + 0.14, rz + 0.10, rz + 0.28, "lime_ridge", 1.6)
        # Signature crisp white plaster/stone gable rake coping + horizontal return ears (keijo_med_1930s.jpg!)
        for gx, do_cope in ((x1, coped_e), (x0, coped_w)):
            if not do_cope:
                continue
            b.add_oriented_cylinder((gx, y0 - ov_y * 0.75, ez + 0.16), (gx, cy, rz + 0.26), 0.15, 0.15, 6, "lime_ridge", False)
            b.add_oriented_cylinder((gx, y1 + ov_y * 0.75, ez + 0.16), (gx, cy, rz + 0.26), 0.15, 0.15, 6, "lime_ridge", False)
            for gy_ear in (y0 - ov_y * 0.85, y1 + ov_y * 0.85):
                b.add_box(gx - 0.26, gx + 0.26, gy_ear - 0.26, gy_ear + 0.26, ez - 0.02, ez + 0.26, "lime_ridge", 1.2)

    def add_ns_gable(x0, x1, y0, y1, ez, rz, stories=2, wall_mk="red_brick", coped_s=True, coped_n=True):
        b.add_box(x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, -11.0, -0.02, "granite_dark", 2.2)
        b.add_box(x0 - 0.10, x1 + 0.10, y0 - 0.10, y1 + 0.10, -0.04, 0.72, "granite", 1.8)
        b.add_box(x0, x1, y0, y1, 0.70, ez, wall_mk, 1.45)
        b.add_box(x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, ez - 0.18, ez, "granite", 1.8)
        cx = 0.5 * (x0 + x1)
        b.add_prism_xz([(x0, ez - 0.04), (x1, ez - 0.04), (cx, rz + 0.06)], y0, y0 + 0.45, wall_mk, 1.45)
        b.add_prism_xz([(x0, ez - 0.04), (x1, ez - 0.04), (cx, rz + 0.06)], y1 - 0.45, y1, wall_mk, 1.45)
        ov_x = 0.45
        ov_y = 0.22
        b.add_prism_xz([(x0 - ov_x, ez - 0.06), (x0 - ov_x, ez + 0.12), (cx, rz + 0.18), (cx, rz)], y0 - ov_y, y1 + ov_y, "giwa_roof", 2.0)
        b.add_prism_xz([(cx, rz), (cx, rz + 0.18), (x1 + ov_x, ez + 0.12), (x1 + ov_x, ez - 0.06)], y0 - ov_y, y1 + ov_y, "giwa_roof", 2.0)
        b.add_box(cx - 0.14, cx + 0.14, y0 - ov_y, y1 + ov_y, rz + 0.10, rz + 0.28, "lime_ridge", 1.6)
        for gy, do_cope in ((y0, coped_s), (y1, coped_n)):
            if not do_cope:
                continue
            b.add_oriented_cylinder((x0 - ov_x * 0.75, gy, ez + 0.16), (cx, gy, rz + 0.26), 0.15, 0.15, 6, "lime_ridge", False)
            b.add_oriented_cylinder((x1 + ov_x * 0.75, gy, ez + 0.16), (cx, gy, rz + 0.26), 0.15, 0.15, 6, "lime_ridge", False)
            for gx_ear in (x0 - ov_x * 0.85, x1 + ov_x * 0.85):
                b.add_box(gx_ear - 0.26, gx_ear + 0.26, gy - 0.26, gy + 0.26, ez - 0.02, ez + 0.26, "lime_ridge", 1.2)

    # 1. Main N-S 2-Story Stream-Front Brick Hall (X: 1.5 .. 10.6, Y: -22.5 .. +31.0, eave 7.6m, steep ridge 11.4m!)
    add_ns_gable(1.5, 10.6, -22.5, 31.0, ez=7.6, rz=11.4, stories=2, wall_mk="red_brick", coped_s=True, coped_n=False)
    # South gable peak of 2F main hall: 3 small arched attic slits (clearly visible in keijo_med_1930s.jpg!)
    add_triple_attic_slits("S", -22.5, 6.05, 8.20, 9.45, spacing=0.82, w=0.42)
    # East 2F arched windows across main facade:
    #   Left of portico (Y = -19.0, -14.2, -11.4, -8.6), Center 5-arch arcade over portico (Y = 0.0 .. 12.0), Right of portico (Y = 17.5, 20.5, 23.5)
    for wy in (-19.5, -14.8, -11.8, -8.8, 17.6, 20.8, 24.0):
        add_arched_brick_win("E", 10.6, wy, 4.55, 6.95, 1.38, panes_x=2, panes_z=3)
    for wy in (-14.8, -11.8, -8.8, 17.6, 20.8, 24.0):
        add_arched_brick_win("E", 10.6, wy, 1.15, 3.60, 1.38, panes_x=2, panes_z=3)
    # 5 closely-spaced semicircular arched windows on 2F directly above the 1F portico (exact keijo_med_1930s.jpg!)
    for wy in (-3.2, -0.4, 2.4, 5.2, 8.0, 10.8):
        add_arched_brick_win("E", 10.6, wy, 4.55, 6.90, 1.18, panes_x=2, panes_z=3)
    # Crisp white vertical rainwater downpipes dividing facade bays (keijo_med_1930s.jpg!)
    for dy_p in (-22.1, -16.8, -6.4, 14.8, 26.8):
        b.add_cylinder(10.72, dy_p, 0.15, 7.65, 0.065, 0.065, 8, "sash_white")
    # Small roof ridge ventilators / dormers & brick stove chimneys along main 2F ridge
    for vy_r in (-12.0, 4.0, 18.0):
        b.add_box(5.70, 6.40, vy_r - 0.35, vy_r + 0.35, 10.8, 12.15, "red_brick", 1.2)
        b.add_box(5.60, 6.50, vy_r - 0.45, vy_r + 0.45, 12.08, 12.26, "granite", 1.4)

    # Unseen West courtyard rear links & rear West wall windows (East wall uses custom photo-matched windows above; rear reported as 자료 없음)
    for (ly0, ly1) in ((29.0, 38.0), (-5.0, 4.0)):
        _add_brick_wing(b, -5.48, 2.0, ly0, ly1, eave_z=7.2, ridge_z=9.2, skirt=-11.0, stories=2, wall_mat="red_brick", roof_mat="giwa_dark")
    for wy in range(-18, 28, 4):
        add_arched_brick_win("W", 1.5, float(wy), 1.15, 3.60, 1.32, panes_x=2, panes_z=3)
        add_arched_brick_win("W", 1.5, float(wy), 4.55, 6.95, 1.32, panes_x=2, panes_z=3)

    # 2. North Projecting 2-Story Transverse Gable Wing (far right in keijo_med_1930s.jpg: 3 arched bays × 2F + 3 attic slits!)
    add_ew_gable(1.5, 12.6, 27.6, 38.8, ez=7.6, rz=11.4, stories=2, wall_mk="red_brick", coped_e=True, coped_w=False)
    for wy in (30.2, 33.2, 36.2):
        add_arched_brick_win("E", 12.6, wy, 1.15, 3.60, 1.28, panes_x=2, panes_z=3)
        add_arched_brick_win("E", 12.6, wy, 4.55, 6.95, 1.28, panes_x=2, panes_z=3)
    add_triple_attic_slits("E", 12.6, 33.2, 8.20, 9.45, spacing=0.82, w=0.40)

    # 3. East Stream-Front 1-Story Red-Brick 3-Arch Portico w/ White Arch Center Portal & Balcony Parapet (exact 3 arches in keijo_med_1930s.jpg!)
    px0, px1, py0, py1 = 10.4, 13.0, -3.2, 11.4
    b.add_box(px0, px1, py0, py1, -11.0, 0.0, "granite_dark", 2.0)
    b.add_box(px0, px1 + 0.10, py0 - 0.10, py1 + 0.10, -0.02, 0.72, "granite", 1.8)
    b.add_box(px0, px1, py0, py1, 0.70, 4.25, "red_brick", 1.35)
    # Crisp white balcony cornice & low parapet rail atop 1F portico
    b.add_box(px0, px1 + 0.22, py0 - 0.22, py1 + 0.22, 4.18, 4.46, "granite", 1.8)
    b.add_box(px1 - 0.24, px1 + 0.12, py0 - 0.10, py1 + 0.10, 4.44, 4.78, "lime_ridge", 1.6)
    # Center wide semicircular arched entrance with prominent WHITE STONE arch surround (exact keijo_med_1930s.jpg!)
    p_ctr_y = 4.1
    b.add_box(px1 - 0.25, px1 + 0.05, p_ctr_y - 1.25, p_ctr_y + 1.25, 0.72, 3.20, "shadow_void", 1.0)
    b.add_arch_frame(px1 + 0.04, p_ctr_y, 2.25, 1.22, 1.68, 0.36, axis="X", mat_key="lime_ridge", segs=14)
    for dy_j in (-1.45, 1.45):
        b.add_box(px1 - 0.08, px1 + 0.18, p_ctr_y + dy_j - 0.22, p_ctr_y + dy_j + 0.22, 0.72, 2.28, "lime_ridge", 1.4)
    # 1 flanking recessed arched window on each side of center arch (total = exact 3-arch portico!)
    for ay in (-0.3, 8.5):
        add_arched_brick_win("E", px1, ay, 1.15, 3.55, 1.52, panes_x=2, panes_z=3)

    # 3B. Pointed-Gable 1-Story Brick Entrance Porch at South Junction (X: 10.4 .. 13.4, Y: -22.2 .. -16.8, keijo_med_1930s.jpg!)
    add_ew_gable(10.4, 13.4, -22.2, -16.8, ez=3.55, rz=5.75, stories=1, wall_mk="red_brick", coped_e=True, coped_w=False)
    # Deep recessed semicircular arched doorway in pointed-gable porch
    b.add_box(13.10, 13.46, -20.55, -18.45, 0.70, 2.95, "shadow_void", 1.0)
    b.add_arch_frame(13.38, -19.50, 2.15, 1.02, 1.38, 0.32, axis="X", mat_key="red_brick", segs=12)

    # 4. South 1-Story Link & 5-Arch-Window Pitched-Gable Lecture Auditorium (합동강의실, left foreground in keijo_med_1930s.jpg!)
    # Low 1-story link wing (Y: -27.8 .. -22.2) with 2 arched windows
    _add_brick_wing(b, 2.0, 11.2, -27.8, -22.2, eave_z=4.2, ridge_z=5.8, skirt=-11.0, stories=1, wall_mat="red_brick", roof_mat="giwa_roof")
    for wy in (-26.0, -23.9):
        add_arched_brick_win("E", 11.2, wy, 1.15, 3.45, 1.05, panes_x=2, panes_z=3)
    # Steep pitched-gable Lecture Auditorium (X: -3.5 .. 13.8, Y: -41.4 .. -27.6, eave 5.3m, ridge 9.2m!)
    add_ew_gable(-3.5, 13.8, -41.4, -27.6, ez=5.3, rz=9.2, stories=1, wall_mk="red_brick", coped_e=True, coped_w=True)
    # East gable front: 5 tall recessed arched windows + 3 tiny attic slits under white-coped gable peak!
    for wy in (-39.2, -36.8, -34.5, -32.2, -29.8):
        add_arched_brick_win("E", 13.8, wy, 1.15, 4.55, 1.24, panes_x=2, panes_z=4)
    add_triple_attic_slits("E", 13.8, -34.5, 6.20, 7.25, spacing=0.72, w=0.38)
    # South flank: 5 tall narrow arched windows + 1 broader arched corner window + white downpipes!
    for wx in (-1.4, 0.8, 3.0, 5.2, 7.4):
        add_arched_brick_win("S", -41.4, wx, 1.15, 4.45, 1.08, panes_x=2, panes_z=4)
    add_arched_brick_win("S", -41.4, 10.8, 1.15, 4.45, 1.48, panes_x=3, panes_z=4)
    for dx_s in (-3.1, 8.9, 13.4):
        b.add_cylinder(dx_s, -41.52, 0.15, 5.35, 0.06, 0.06, 8, "sash_white")

    # 5. Tall Tapered Circular Red-Brick Boiler Smokestack rising behind South gable junction (keijo_med_1930s.jpg!)
    sx, sy = -3.8, -11.5
    b.add_box(sx - 1.9, sx + 1.9, sy - 1.9, sy + 1.9, -11.0, 3.5, "plinth_brick", 1.3)
    b.add_cylinder(sx, sy, 3.4, 27.6, 1.46, 0.88, 18, "red_brick", smooth=True)
    b.add_cylinder(sx, sy, 27.2, 27.9, 1.06, 1.02, 18, "plinth_brick", smooth=False)
    b.add_cylinder(sx, sy, 27.9, 28.1, 0.68, 0.68, 18, "shadow_void")

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(44.0, -52.0, 14.0), cam_target=(6.0, -10.0, 6.5), lens=38.0)
    return save_export_render("keijo_med_east_quad", root, [obj], render_name="keijo_med_east_quad_hero")


def build_keijo_univ_law_lit():
    """Dongsung-dong Keijo Imperial Univ. Faculty of Law & Letters + Library (local-centered at [352.0, -207.17])."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KeijoUnivLawLit")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoUnivLawLit_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("KeijoUnivLawLit_01_Main", mats)
    wings = [
        (-17.0, -3.0, -31.67, 22.83), # West main hall facing Daehak-ro
        (-17.0, 20.0, 8.83, 22.83),   # North library & lecture wing
    ]
    for (x0, x1, y0, y1) in wings:
        _add_brick_wing(b, x0, x1, y0, y1, eave_z=12.1, ridge_z=13.2, skirt=-5.0, stories=3, wall_mat="ochre_tile", flat_roof=True)
        _populate_wing_windows(b, x0, x1, y0, y1, stories=3, wall_mat="ochre_tile", arch_top=True)
    # Collegiate corner tower accent at NW intersection
    b.add_box(-17.4, -9.6, 15.2, 23.2, 12.8, 15.6, "ochre_tile", 1.45)
    b.add_box(-17.6, -9.4, 15.0, 23.4, 15.4, 15.75, "granite", 1.8)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-42.0, 42.0, 24.0), cam_target=(0.0, 0.0, 6.0))
    return save_export_render("keijo_univ_law_lit", root, [obj])


def build_all():
    out = {
        "nurses_dorm_1911": build_nurses_dorm_1911(),
        "psych_ward_1913": build_psych_ward_1913(),
        "charity_ward_sw": build_charity_ward_sw(),
        "keijo_hosp_surg_1930": build_keijo_hosp_surg_1930(),
        "outpatient_rc_1932": build_outpatient_rc_1932(),
        "keijo_psych_1927": build_keijo_psych_1927(),
        "keijo_med_west_basic": build_keijo_med_west_basic(),
        "keijo_med_east_quad": build_keijo_med_east_quad(),
        "keijo_univ_law_lit": build_keijo_univ_law_lit(),
    }
    # Restore daehan_main.blend in active Blender session
    main_blend = os.path.join(BASE_DIR, "blender", "daehan_main.blend")
    if os.path.exists(main_blend):
        bpy.ops.wm.open_mainfile(filepath=main_blend)
    return out


if __name__ == "__main__":
    print(build_all())
