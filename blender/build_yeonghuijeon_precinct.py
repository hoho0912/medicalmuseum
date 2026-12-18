#!/usr/bin/env python3
"""
Precision Architectural 3D Models for Yeonghuijeon Royal Portrait Precinct (영희전 일곽, 1900~1940s):
  - yonghuijeon_main      : 동향(서좌동향) 36칸 정전(9×4칸) + 월대 + 쌍어로(신도·어도) + 이안청(5×2칸) + ㄱ자 복도각(4칸) + 내담장·신문 좌우 행각(북5칸·남4칸)·소문
  - yonghuijeon_wing_glass_1925 : 신문 북행각 1925년 유리창 오버레이(동면 4짝 2×3 유리창·서면 2칸 유리창, 원점·회전 yonghuijeon_main 동일)
  - yonghuijeon_annex_n1  : 어재실(5×3칸=15칸 팔작지붕·계자난간) + 서측 수라간(5칸)·담장·일각문
  - yonghuijeon_annex_n2  : 예재실(5×3칸=15칸 팔작지붕·계자난간) + 어재실~예재실 연결 복도각(6칸)·동측 정문(2칸)
  - yonghuijeon_guard_ne  : 영처소(ㄱ자 19칸 맞배지붕) + 외곽 담장·일각문
  - yonghuijeon_guard_s   : 수복청(10칸)·제기고(2칸)·향대청(8칸) 및 남측 전사청(ㄱ자 29칸) 일곽
  - yonghuijeon_east_gate : 동측 외삼문(대문 6칸 맞배) + 동측 궁장 + 수문장청(4칸+측간 1칸)
  - yonghuijeon_eoro_1908 : 중삼문 밖 어로(17칸 반, 1908·1916년 지반 정합, 원점 외삼문 156.80,-239.00)
  - yonghuijeon_eoro_1925 : 중삼문 밖 어로(17칸 반, 1925년 지반 정합, 원점 외삼문 156.80,-239.00)
  - yonghuijeon_jungsammun: 중삼문(원점 111.90,-236.00, 양옆 행각보다 지붕이 높은 솟을대문 6칸=3×2, 2단 세로 살창·X가새 각재 판문) + 남북 제관방(남4·북8=12칸) + 제관방과 동행각 사이 문(2칸 솟을대문) + 동행각(8칸)

Sources:
  1. 2024 국가유산청·종로구 『서울 경모궁지 월대 및 복도각 주변정비공사 수리보고서』 CAD 도면(p.70·74·75·78·80)
  2. 1925 국립중앙박물관 소장 조선총독부박물관 유리건판 「서울종로 함춘원과 경모궁」 (건판 7352~7380)
  3. 1900 『영희전영건도감의궤』 「영희전도」 및 건물 칸수·물품 목록
  4. 1916 『총독부의원부지평면도 54-3』, 1924 『조선총독부의원 제10회 연보 평면도』, 1934~1941 『경성제국대학 건물배치도』
"""
import math
import os
import sys
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arch_lib import (
    ArchMeshBuilder,
    build_shared_materials,
    clear_scene,
    ensure_collection,
    save_export_render,
    setup_studio,
)


def add_matbae_giwa_roof(
    b: ArchMeshBuilder,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_eave: float,
    z_ridge: float,
    overhang_slope: float = 1.25,
    overhang_gable: float = 0.55,
    long_axis: str = "Y",
    add_ribs: bool = True,
    add_pungpan: bool = True,
    pungpan_drop: float = 1.15,
    add_chimi: bool = False,
    ridge_end_lift: float = 0.18,
    eave_end_lift: float = 0.20,
):
    """
    Authentic Korean Matbae (gable) concave matte earthenware clay giwa roof
    with optional suspended timber windboards (현수 풍판, seen in GP7352/7353/7355/7359/7362/7368)
    and zero coplanar face overlaps (>= 0.14m separation between different materials).
    """
    if long_axis == "Y":
        lx0, lx1 = x0 - overhang_slope, x1 + overhang_slope
        ly0, ly1 = y0 - overhang_gable, y1 + overhang_gable
        cx, cy = (lx0 + lx1) * 0.5, (ly0 + ly1) * 0.5
        half_u, half_v = (ly1 - ly0) * 0.5, (lx1 - lx0) * 0.5
        wall_half_v = (x1 - x0) * 0.5
        def to_w(u, v, z):
            return (cx + v, cy + u, z)
    else:
        lx0, lx1 = x0 - overhang_gable, x1 + overhang_gable
        ly0, ly1 = y0 - overhang_slope, y1 + overhang_slope
        cx, cy = (lx0 + lx1) * 0.5, (ly0 + ly1) * 0.5
        half_u, half_v = (lx1 - lx0) * 0.5, (ly1 - ly0) * 0.5
        wall_half_v = (y1 - y0) * 0.5
        def to_w(u, v, z):
            return (cx + u, cy + v, z)

    h_tot = z_ridge - z_eave
    ts = [0.0, 0.25, 0.50, 0.75, 1.0]

    def slope_z(t):
        return z_ridge * (1.0 - t) + z_eave * t - h_tot * 0.16 * math.sin(t * math.pi)

    def end_lift(u_frac, v_frac):
        return eave_end_lift * (abs(u_frac) ** 2.4) * (0.35 + 0.65 * abs(v_frac))

    # 1. Main Front & Rear Concave Giwa Slopes
    nu = max(6, min(16, int(half_u * 0.8)))
    for side in (-1, 1):
        for k in range(len(ts) - 1):
            ta, tb = ts[k], ts[k + 1]
            va, vb = side * half_v * ta, side * half_v * tb
            za0, zb0 = slope_z(ta), slope_z(tb)
            for j in range(nu):
                fa0, fa1 = -1.0 + 2.0 * (j / nu), -1.0 + 2.0 * ((j + 1) / nu)
                p0 = to_w(fa0 * half_u, va, za0 + end_lift(fa0, ta))
                p1 = to_w(fa1 * half_u, va, za0 + end_lift(fa1, ta))
                p2 = to_w(fa1 * half_u, vb, zb0 + end_lift(fa1, tb))
                p3 = to_w(fa0 * half_u, vb, zb0 + end_lift(fa0, tb))
                uv0, uv1 = (j * 0.85, ta * 2.4), ((j + 1) * 0.85, ta * 2.4)
                uv2, uv3 = ((j + 1) * 0.85, tb * 2.4), (j * 0.85, tb * 2.4)
                if (side == 1) == (long_axis == "Y"):
                    b.add_quad_uv(p0, p1, p2, p3, "giwa_roof", uv0, uv1, uv2, uv3)
                else:
                    b.add_quad_uv(p1, p0, p3, p2, "giwa_roof", uv1, uv0, uv3, uv2)

    # 2. Gable End Walls (박공벽 + 현수 풍판) cleanly recessed from roof edges
    for end_s in (-1, 1):
        # Inner plaster gable wall aligned with main building end wall (recessed inward by overhang_gable)
        u_wall = end_s * max(0.2, half_u - overhang_gable)
        p_top_w = to_w(u_wall, 0.0, z_ridge - 0.12)
        p_lw = to_w(u_wall, -wall_half_v, z_eave + 0.12)
        p_rw = to_w(u_wall, wall_half_v, z_eave + 0.12)
        if (end_s == 1) == (long_axis == "Y"):
            b.add_tri_uv(p_lw, p_rw, p_top_w, "hanok_plaster", (0, 0), (1, 0), (0.5, 1))
        else:
            b.add_tri_uv(p_rw, p_lw, p_top_w, "hanok_plaster", (1, 0), (0, 0), (0.5, 1))

        # Crimson bargeboards (박공널) & lime verge ridges (내림마루) at outer gable edge
        u_edge = end_s * (half_u - 0.04)
        for side in (-1, 1):
            for k in range(len(ts) - 1):
                ta, tb = ts[k], ts[k + 1]
                va, vb = side * half_v * ta, side * half_v * tb
                za = slope_z(ta) + end_lift(1.0, ta)
                zb = slope_z(tb) + end_lift(1.0, tb)
                b.add_oriented_cylinder(
                    to_w(u_edge, va, za - 0.12),
                    to_w(u_edge, vb, zb - 0.12),
                    0.12, 0.12, 6, "wood_crimson", smooth=False
                )
                b.add_oriented_cylinder(
                    to_w(u_edge, va, za + 0.15),
                    to_w(u_edge, vb, zb + 0.15),
                    0.13, 0.13, 6, "lime_ridge", smooth=False
                )

        # Suspended timber windboard (풍판, Pungpan) hanging from outer bargeboard!
        if add_pungpan:
            u_pp_in = end_s * (half_u - 0.22)
            u_pp_out = end_s * (half_u - 0.08)
            z_pp_bot = z_eave - pungpan_drop
            pts_pp = [
                (-half_v * 0.96, z_pp_bot),
                (half_v * 0.96, z_pp_bot),
                (half_v * 0.96, slope_z(0.96) - 0.14),
                (0.0, z_ridge - 0.18),
                (-half_v * 0.96, slope_z(0.96) - 0.14),
            ]
            if long_axis == "Y":
                y_a, y_b = sorted((cy + u_pp_in, cy + u_pp_out))
                b.add_prism_xz([(cx + pv, pz) for pv, pz in pts_pp], y_a, y_b, "wood_crimson", tile_m=1.4)
            else:
                x_a, x_b = sorted((cx + u_pp_in, cx + u_pp_out))
                b.add_prism_yz([(cy + pv, pz) for pv, pz in pts_pp], x_a, x_b, "wood_crimson", tile_m=1.4)

    # 3. Faceted Matte Clay Sukiwa Barrel Ribs
    if add_ribs:
        n_ribs = max(10, min(38, int(half_u * 3.2)))
        for side in (-1, 1):
            for ri in range(n_ribs):
                fu = -0.96 + 1.92 * (ri / max(1, n_ribs - 1))
                for k in range(len(ts) - 1):
                    ta, tb = ts[k], ts[k + 1]
                    p0 = to_w(fu * half_u, side * half_v * ta, slope_z(ta) + end_lift(fu, ta) + 0.055)
                    p1 = to_w(fu * half_u, side * half_v * tb, slope_z(tb) + end_lift(fu, tb) + 0.055)
                    b.add_oriented_cylinder(p0, p1, 0.052, 0.052, 5, "giwa_dark", smooth=False, tile_m=0.9)

    # 4. White Lime Main Ridge (용마루) & Chimi / Mangwa finials
    for j in range(8):
        fa, fb = -1.0 + 2.0 * (j / 8.0), -1.0 + 2.0 * ((j + 1) / 8.0)
        za = z_ridge + 0.22 + ridge_end_lift * (fa * fa)
        zb = z_ridge + 0.22 + ridge_end_lift * (fb * fb)
        b.add_oriented_cylinder(to_w(fa * half_u, 0, za), to_w(fb * half_u, 0, zb), 0.18, 0.18, 6, "lime_ridge", smooth=False)
        b.add_oriented_cylinder(to_w(fa * half_u, 0, za + 0.22), to_w(fb * half_u, 0, zb + 0.22), 0.13, 0.13, 6, "giwa_dark", smooth=False)

    if add_chimi:
        for end_s in (-1, 1):
            px, py, _ = to_w(end_s * (half_u - 0.15), 0.0, 0.0)
            b.add_cylinder(px, py, z_ridge + 0.36, z_ridge + 1.02, 0.22, 0.10, 6, "giwa_dark")


def add_clean_paljak_giwa_roof(
    b: ArchMeshBuilder,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_eave: float,
    z_ridge: float,
    overhang: float = 1.25,
    long_axis: str = "X",
    add_ribs: bool = True,
):
    """
    Korean Paljak (hipped-and-gabled) concave matte earthenware clay giwa roof
    with >= 0.14m separation between lime_ridge, wood_crimson, and giwa_dark (zero coplanar faces!).
    """
    lx0, lx1 = x0 - overhang, x1 + overhang
    ly0, ly1 = y0 - overhang, y1 + overhang
    cx, cy = (lx0 + lx1) * 0.5, (ly0 + ly1) * 0.5
    hw = (lx1 - lx0) * 0.5
    hd = (ly1 - ly0) * 0.5
    h_tot = z_ridge - z_eave

    if long_axis == "Y":
        half_u, half_v = hd, hw
        def to_w(u, v, z):
            return (cx + v, cy + u, z)
    else:
        half_u, half_v = hw, hd
        def to_w(u, v, z):
            return (cx + u, cy + v, z)

    ts = [0.0, 0.25, 0.50, 0.75, 1.0]
    def slope_z(t):
        return z_ridge * (1.0 - t) + z_eave * t - h_tot * 0.17 * math.sin(t * math.pi)
    def corner_lift(u_frac, v_frac):
        return 0.28 * (abs(u_frac) ** 2.2) * (abs(v_frac) ** 1.4)

    ridge_u = max(0.8, half_u - min(half_v * 0.72, half_u * 0.42))
    hapgak_v = half_v * 0.44
    hapgak_z = slope_z(0.44) - 0.08

    # 1. Main Front & Rear Concave Slopes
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
                    b.add_quad_uv(p0, p1, p2, p3, "giwa_roof", uv0, uv1, uv2, uv3)
                else:
                    b.add_quad_uv(p1, p0, p3, p2, "giwa_roof", uv1, uv0, uv3, uv2)

    # 2. End Hip Slopes & Recessed Triangular Hapgak Gable Walls
    for end_s in (-1, 1):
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
                    b.add_quad_uv(p1, p0, p3, p2, "giwa_roof", uv1, uv0, uv3, uv2)
                else:
                    b.add_quad_uv(p0, p1, p2, p3, "giwa_roof", uv0, uv1, uv2, uv3)

        # Recessed Hapgak wall & bargeboards (inset by 0.24m behind outer hip ridge!)
        u_hg = end_s * max(0.3, ridge_u - 0.16)
        p_top = to_w(u_hg, 0.0, z_ridge - 0.12)
        p_l = to_w(u_hg + end_s * (half_u - ridge_u) * 0.40, -hapgak_v * 0.90, hapgak_z - 0.08)
        p_r = to_w(u_hg + end_s * (half_u - ridge_u) * 0.40, hapgak_v * 0.90, hapgak_z - 0.08)
        if (end_s == 1) == (long_axis == "Y"):
            b.add_tri_uv(p_l, p_r, p_top, "hanok_plaster", (0, 0), (1, 0), (0.5, 1))
        else:
            b.add_tri_uv(p_r, p_l, p_top, "hanok_plaster", (1, 0), (0, 0), (0.5, 1))
        p_top_b = to_w(u_hg - end_s * 0.12, 0.0, z_ridge - 0.14)
        p_l_b = to_w(u_hg - end_s * 0.12 + end_s * (half_u - ridge_u) * 0.40, -hapgak_v * 0.90, hapgak_z - 0.12)
        p_r_b = to_w(u_hg - end_s * 0.12 + end_s * (half_u - ridge_u) * 0.40, hapgak_v * 0.90, hapgak_z - 0.12)
        b.add_oriented_cylinder(p_top_b, p_l_b, 0.11, 0.11, 6, "wood_crimson", smooth=False)
        b.add_oriented_cylinder(p_top_b, p_r_b, 0.11, 0.11, 6, "wood_crimson", smooth=False)

    # 3. Faceted Matte Clay Sukiwa Barrel Ribs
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
                    b.add_oriented_cylinder(p0, p1, 0.052, 0.052, 5, "giwa_dark", smooth=False, tile_m=0.9)

    # 4. Main Ridge & Corner Hip Ridges (>= 0.16m vertical offset between lime_ridge & giwa_dark cap!)
    for j in range(8):
        fa, fb = -1.0 + 2.0 * (j / 8.0), -1.0 + 2.0 * ((j + 1) / 8.0)
        za = z_ridge + 0.22 + 0.16 * (fa * fa)
        zb = z_ridge + 0.22 + 0.16 * (fb * fb)
        b.add_oriented_cylinder(to_w(fa * ridge_u, 0, za), to_w(fb * ridge_u, 0, zb), 0.18, 0.18, 6, "lime_ridge", smooth=False)
        b.add_oriented_cylinder(to_w(fa * ridge_u, 0, za + 0.34), to_w(fb * ridge_u, 0, zb + 0.34), 0.12, 0.12, 6, "giwa_dark", smooth=False)

    for end_s in (-1, 1):
        b.add_cylinder(*to_w(end_s * ridge_u, 0, 0)[:2], z_ridge + 0.42, z_ridge + 0.90, 0.18, 0.09, 6, "giwa_dark")
        for side in (-1, 1):
            for k in range(len(ts) - 1):
                ta, tb = ts[k], ts[k + 1]
                ua = end_s * (ridge_u + (half_u - ridge_u) * ta)
                ub = end_s * (ridge_u + (half_u - ridge_u) * tb)
                va, vb = side * half_v * ta, side * half_v * tb
                za = slope_z(ta) + corner_lift(1.0, ta) + 0.16
                zb = slope_z(tb) + corner_lift(1.0, tb) + 0.16
                b.add_oriented_cylinder(to_w(ua, va, za), to_w(ub, vb, zb), 0.12, 0.12, 6, "lime_ridge", smooth=False)
                b.add_oriented_cylinder(to_w(ua, va, za + 0.28), to_w(ub, vb, zb + 0.28), 0.09, 0.09, 6, "giwa_dark", smooth=False)


def add_walled_fence_segment(b: ArchMeshBuilder, x0: float, y0: float, x1: float, y1: float, z_bot: float, z_top: float, thick: float = 0.48, z_base_top: float = None):
    """ Korean palace brick/stone wall segment with giwa tile coping (기와담장, seen in GP7352/7362/7365). """
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    if length < 0.2:
        return
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    ang = math.atan2(dy, dx)
    if z_base_top is None:
        z_base_top = min(z_top - 0.4, z_bot + max(0.45, (z_top - z_bot) * 0.32))
    else:
        z_base_top = min(z_top - 0.45, max(z_bot + 0.45, z_base_top))
    # Lower granite plinth
    b.add_oriented_box(cx, cy, (z_bot + z_base_top) * 0.5, length, thick, z_base_top - z_bot, ang, "granite", 1.8)
    # Upper brick/lime body (slightly narrower by 4cm so no side coplanarity)
    b.add_oriented_box(cx, cy, (z_base_top + z_top) * 0.5, length - 0.02, thick - 0.06, z_top - z_base_top, ang, "hanok_plaster", 1.5)
    # Giwa coping cap (wider by 18cm, elevated above z_top)
    b.add_oriented_box(cx, cy, z_top + 0.14, length + 0.16, thick + 0.26, 0.28, ang, "giwa_dark", 1.2)


def _yhj_main_dem_sampler():
    """Return a callable (lx, ly) -> z_rel (m relative to groundY=46.07m) using 1925 DEM (max of bilinear and Three.js PlaneGeometry triangle)."""
    scripts_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import terrain_loader as tl
    dem = tl.load_dem(year=1925)
    nx, nz = int(dem["nx"]), int(dem["nz"])
    bb = dem["bounds_m"]
    x0, z0 = float(bb["x_min"]), float(bb["z_min"])
    step = (float(bb["x_max"]) - x0) / max(1, nx - 1)
    heights = dem["heights"]
    cx, cz, rot, g_y = 39.91, -220.70, 0.1606, 46.07
    c_r, s_r = math.cos(rot), math.sin(rot)

    def _sample_tri(wx: float, wz: float) -> float:
        fx = max(0.0, min(nx - 1.0001, (wx - x0) / step))
        fz = max(0.0, min(nz - 1.0001, (wz - z0) / step))
        ix, iz = int(math.floor(fx)), int(math.floor(fz))
        u, v = fx - ix, fz - iz
        h00 = heights[iz * nx + ix]
        h10 = heights[iz * nx + ix + 1]
        h01 = heights[(iz + 1) * nx + ix]
        h11 = heights[(iz + 1) * nx + ix + 1]
        if u + v <= 1.0:
            return h00 + u * (h10 - h00) + v * (h01 - h00)
        return h11 + (1.0 - u) * (h01 - h11) + (1.0 - v) * (h10 - h11)

    def sample_rel(lx: float, ly: float, use_tri_max: bool = False) -> float:
        wx = cx + lx * c_r - ly * s_r
        wz = cz - lx * s_r - ly * c_r
        hb = float(tl.sample_dem(dem, wx, wz))
        if use_tri_max:
            hb = max(hb, float(_sample_tri(wx, wz)))
        return hb - g_y

    return sample_rel


def _add_sloped_curb_path(b: ArchMeshBuilder, xs, y0: float, y1: float, dem_fn, curb_w: float = 0.16, pav_lift: float = 0.03, curb_lift: float = 0.08):
    """Smooth sloped ceremonial stone walkway with flanking granite border curbs (no stair-stepped blocks)."""
    ym = 0.5 * (y0 + y1)
    zs = [max(dem_fn(x, y0, True), dem_fn(x, ym, True), dem_fn(x, y1, True)) for x in xs]
    for i in range(len(xs) - 1):
        xa, xb = xs[i], xs[i + 1]
        za, zb = zs[i], zs[i + 1]
        # Central flat bakseok paving (recessed laterally between border curbs)
        pts_pav = [(xa, za - 0.65), (xb, zb - 0.65), (xb, zb + pav_lift), (xa, za + pav_lift)]
        b.add_prism_xz(pts_pav, y0 + curb_w, y1 - curb_w, "granite", tile_m=1.2)
        # Flanking granite border curbs (장대석 경계석)
        pts_curb = [(xa, za - 0.65), (xb, zb - 0.65), (xb, zb + curb_lift), (xa, za + curb_lift)]
        b.add_prism_xz(pts_curb, y0, y0 + curb_w, "granite_dark", tile_m=1.2)
        b.add_prism_xz(pts_curb, y1 - curb_w, y1, "granite_dark", tile_m=1.2)


def _add_terrain_fence(b: ArchMeshBuilder, x0: float, y0: float, x1: float, y1: float, dem_fn, wall_h: float = 2.05, thick: float = 0.48, n_seg: int = 1):
    """Add brick-and-granite courtyard wall segments following local 1925 DEM height without floating or plinth burial."""
    for i in range(n_seg):
        t0, t1 = i / n_seg, (i + 1) / n_seg
        xa, ya = x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0
        xb, yb = x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1
        za, zb = dem_fn(xa, ya), dem_fn(xb, yb)
        zm = dem_fn(0.5 * (xa + xb), 0.5 * (ya + yb))
        z_bot = min(za, zb, zm) - 1.00
        z_base_top = max(za, zb, zm) + 0.35
        add_walled_fence_segment(b, xa, ya, xb, yb, z_bot, zm + wall_h, thick=thick, z_base_top=z_base_top)


def _add_sinmun_flanking_wing(
    b: ArchMeshBuilder,
    y_cols,
    x_w: float,
    x_e: float,
    z_ground: float,
    z_eave: float,
    z_ridge: float,
    wing_side: str = "south",
    open_bay_idx: int = -1,
    chimney_col_idx: int = -1,
    add_maru: bool = True,
):
    """Build Sinmun flanking corridor wing (북행각 5칸 EL 48.70m / 남행각 4칸 EL 49.45m; 신문은 양옆 행각보다 지붕이 높은 솟을대문).
    Matches GP7366 (East face), GP7364 & GP7363 (West face), and 1900 Uigwe.
    1925 glass windows on North Wing are placed in separate overlay model yonghuijeon_wing_glass_1925.glb;
    traditional wooden windows sit behind them in yonghuijeon_main.glb for 1908/1910-1923 compatibility."""
    y_min, y_max = y_cols[0], y_cols[-1]
    z_plinth = z_ground + 0.24
    # Granite foundation plinth (deep skirt into terrain)
    b.add_box(x_w - 0.08, x_e + 0.08, y_min - 0.12, y_max + 0.12, z_ground - 1.25, z_plinth, "granite", 1.5)

    # Exposed wooden columns on granite base stones along West & East rows
    for ci, cy in enumerate(y_cols):
        # West row columns
        for cx in (x_w + 0.12,):
            b.add_box(cx - 0.14, cx + 0.14, cy - 0.14, cy + 0.14, z_plinth, z_plinth + 0.16, "granite_dark", 0.8)
            b.add_box(cx - 0.10, cx + 0.10, cy - 0.10, cy + 0.10, z_plinth + 0.16, z_eave - 0.14, "wood_crimson", 1.0)
        # East row columns: on North wing, columns behind the East doorway & continuous 4-sash window (y=7.45, 9.55, 11.65)
        # sit recessed behind the wall plane so they do not stand in the open doorway or pierce the 1925 glass window (GP7366)
        if wing_side == "north" and ci in (1, 2, 3):
            cx_e = x_e - 0.46
        else:
            cx_e = x_e - 0.12
        b.add_box(cx_e - 0.14, cx_e + 0.14, cy - 0.14, cy + 0.14, z_plinth, z_plinth + 0.16, "granite_dark", 0.8)
        b.add_box(cx_e - 0.10, cx_e + 0.10, cy - 0.10, cy + 0.10, z_plinth + 0.16, z_eave - 0.14, "wood_crimson", 1.0)

        # Brick chimney pier on South wing West face (GP7364 South wing between Bay 0 & 1, y=-15.05)
        if ci == chimney_col_idx:
            b.add_box(x_w - 0.18, x_w + 0.36, cy - 0.28, cy + 0.28, z_plinth, z_plinth + 0.20, "granite_dark", 0.8)
            b.add_box(x_w - 0.16, x_w + 0.34, cy - 0.25, cy + 0.25, z_plinth + 0.20, z_eave - 0.06, "red_brick", 0.8)
            # Upper brick flue rising neatly through the giwa roof slope + dark giwa cap (GP7364)
            b.add_box(x_w + 0.02, x_w + 0.44, cy - 0.21, cy + 0.21, z_eave - 0.06, z_eave + 0.59, "red_brick", 0.8)
            b.add_box(x_w - 0.04, x_w + 0.50, cy - 0.27, cy + 0.27, z_eave + 0.59, z_eave + 0.71, "giwa_dark", 0.8)

    if wing_side == "north":
        # North Wing (북행각 5칸, y in [5.35 .. 15.85]):
        # West face from GP7364 (bays 0-1) & GP7363 (all 5 bays); East face from GP7366 (bays 0-3, bay 4 out of frame)
        z_wall_top = z_eave - 0.16
        # Core plaster mass recessed well inward (x_w + 0.56 .. x_e - 0.56) so West/East face claddings never coplanar
        for bi in range(len(y_cols) - 1):
            ya, yb = y_cols[bi], y_cols[bi + 1]
            # West face bay-by-bay (NO projecting maru veranda per GP7364 & GP7363)
            if bi == 0:
                # Bay 0 (y=5.35..7.45, GP7364 & GP7363): lower wood wainscot + open window w/ double outward shutters
                z_sill = z_plinth + 0.68
                z_wtop = z_eave - 0.28
                b.add_box(x_w + 0.24, x_w + 0.56, ya + 0.10, yb - 0.10, z_plinth, z_sill, "wood_door", 1.0)
                b.add_box(x_w + 0.56, x_w + 0.90, ya + 0.34, yb - 0.34, z_sill, z_wtop, "shadow_void", 1.0)
                b.add_box(x_w + 0.36, x_w + 0.56, ya + 0.10, ya + 0.34, z_sill, z_wall_top, "hanok_plaster", 1.2)
                b.add_box(x_w + 0.36, x_w + 0.56, yb - 0.34, yb - 0.10, z_sill, z_wall_top, "hanok_plaster", 1.2)
                b.add_box(x_w + 0.36, x_w + 0.56, ya + 0.34, yb - 0.34, z_wtop, z_wall_top, "hanok_plaster", 1.2)
                # Double outward-folding paneled wooden shutters swung open left & right
                b.add_box(x_w + 0.14, x_w + 0.26, ya + 0.10, ya + 0.34, z_sill, z_wtop, "wood_door", 1.0)
                b.add_box(x_w + 0.14, x_w + 0.26, yb - 0.34, yb - 0.10, z_sill, z_wtop, "wood_door", 1.0)
            elif bi == 1:
                # Bay 1 (y=7.45..9.55, GP7364 & GP7363): lower wood wainscot + wood window (1925 glass overlay at x_w+0.13)
                z_sill = z_plinth + 0.64
                z_wtop = z_eave - 0.30
                b.add_box(x_w + 0.24, x_w + 0.56, ya + 0.10, yb - 0.10, z_plinth, z_sill, "wood_door", 1.0)
                b.add_box(x_w + 0.36, x_w + 0.56, ya + 0.10, yb - 0.10, z_sill, z_wall_top, "hanok_plaster", 1.2)
                # Traditional wooden window (front face at x_w + 0.18 = 40.18; covered by glass overlay at 40.13 in 1925)
                b.add_box(x_w + 0.18, x_w + 0.34, ya + 0.20, yb - 0.20, z_sill, z_wtop, "wood_door", 1.0)
            elif bi == 2:
                # Bay 2 (y=9.55..11.65, GP7363): open doorway with threshold & open door leaves on sides
                b.add_box(x_w + 0.26, x_w + 0.90, ya + 0.12, yb - 0.12, z_plinth, z_plinth + 0.12, "granite_dark", 1.0)
                b.add_box(x_w + 0.64, x_w + 0.96, ya + 0.38, yb - 0.38, z_plinth + 0.12, z_eave - 0.26, "shadow_void", 1.0)
                b.add_box(x_w + 0.36, x_w + 0.56, ya + 0.10, ya + 0.38, z_plinth + 0.12, z_wall_top, "hanok_plaster", 1.2)
                b.add_box(x_w + 0.36, x_w + 0.56, yb - 0.38, yb - 0.10, z_plinth + 0.12, z_wall_top, "hanok_plaster", 1.2)
                b.add_box(x_w + 0.16, x_w + 0.54, ya + 0.38, ya + 0.50, z_plinth + 0.12, z_eave - 0.26, "wood_door", 1.0)
                b.add_box(x_w + 0.16, x_w + 0.54, yb - 0.50, yb - 0.38, z_plinth + 0.12, z_eave - 0.26, "wood_door", 1.0)
                b.add_box(x_w + 0.18, x_w + 0.56, ya + 0.10, yb - 0.10, z_eave - 0.26, z_wall_top, "wood_crimson", 1.0)
            else:
                # Bays 3 & 4 (y=11.65..15.85, GP7363): wood wainscot + window w/ outward-propped wooden shutters (들창)
                z_sill = z_plinth + 0.68
                z_wtop = z_eave - 0.28
                b.add_box(x_w + 0.24, x_w + 0.56, ya + 0.10, yb - 0.10, z_plinth, z_sill, "wood_door", 1.0)
                b.add_box(x_w + 0.36, x_w + 0.56, ya + 0.10, yb - 0.10, z_sill, z_wall_top, "hanok_plaster", 1.2)
                b.add_box(x_w + 0.18, x_w + 0.34, ya + 0.22, yb - 0.22, z_sill, z_wtop, "wood_door", 1.0)
                # Propped wooden shutter awning proud of plaster (>= 0.16m separation)
                b.add_box(x_w + 0.04, x_w + 0.16, ya + 0.24, yb - 0.24, z_sill + 0.16, z_wtop, "wood_door", 1.0)

        # Core interior mass between West & East claddings
        b.add_box(x_w + 0.96, x_e - 0.90, y_min + 0.10, y_max - 0.10, z_plinth, z_wall_top, "hanok_plaster", 1.4)

        # East face of North Wing (GP7366 & crop_gp7366_n_wing_east.jpg, exact ray-mapped Y spans):
        # 1) y=[5.35..7.04] (Bay 0 south): red brick lower dado + plaster upper wall + framed board
        z_brick_top = z_plinth + 1.05  # EL ~45.83 (-0.24)
        b.add_box(x_e - 0.44, x_e - 0.14, 5.45, 7.04, z_plinth, z_brick_top, "red_brick", 0.9)
        b.add_box(x_e - 0.44, x_e - 0.30, 5.45, 7.04, z_brick_top, z_wall_top, "hanok_plaster", 1.2)
        b.add_box(x_e - 0.26, x_e - 0.12, 5.58, 6.90, z_brick_top + 0.08, z_wall_top - 0.16, "wood_door", 1.0)

        # 2) y=[7.04..8.07]: Open doorway (문간) + single-leaf X-braced wooden shutter swung open to south
        b.add_box(x_e - 0.90, x_e - 0.20, 7.04, 8.07, z_plinth, z_plinth + 0.12, "granite_dark", 1.0)
        b.add_box(x_e - 0.90, x_e - 0.56, 7.08, 8.03, z_plinth + 0.12, 0.42, "shadow_void", 1.0)
        b.add_box(x_e - 0.44, x_e - 0.08, 7.04, 8.07, 0.42, z_wall_top, "wood_door", 1.0)
        # Open wooden plank shutter swung to the left (south) in front of Bay 0 brick wall (gap 0.16m from brick face)
        b.add_box(x_e + 0.02, x_e + 0.10, 6.26, 7.04, z_plinth + 0.06, 0.42, "wood_door", 1.0)

        # 3) y=[8.07..12.07] (4.00m wide): lower vertical wooden wainscot + upper fascia + traditional wood window
        #    (front face at x_e - 0.10 = 43.26; covered by 4-sash 2x3 glass overlay at x=43.26..43.31 in 1925!)
        z_ew_bot, z_ew_top = -0.94, 0.38
        b.add_box(x_e - 0.44, x_e - 0.10, 8.07, 12.07, z_plinth, z_ew_bot, "wood_door", 1.0)
        b.add_box(x_e - 0.44, x_e - 0.06, 8.07, 12.07, z_ew_top, z_wall_top, "wood_door", 1.0)
        # Traditional wooden window recessed behind 1925 glass overlay
        b.add_box(x_e - 0.44, x_e - 0.10, 8.07, 12.07, z_ew_bot, z_ew_top, "wood_door", 1.0)

        # 4) y=[12.07..13.75] (Bay 3 north half, visible at right edge of GP7366): red brick lower dado + plaster upper
        b.add_box(x_e - 0.44, x_e - 0.14, 12.07, 13.75, z_plinth, z_brick_top, "red_brick", 0.9)
        b.add_box(x_e - 0.44, x_e - 0.30, 12.07, 13.75, z_brick_top, z_wall_top, "hanok_plaster", 1.2)

        # 5) y=[13.75..15.85] (Bay 4, out of frame in GP7366 -> 자료 없음, keep existing plaster + wood window)
        b.add_box(x_e - 0.44, x_e - 0.30, 13.75, 15.75, z_plinth, z_wall_top, "hanok_plaster", 1.2)
        b.add_box(x_e - 0.26, x_e - 0.12, 14.10, 15.40, z_plinth + 0.52, z_eave - 0.36, "wood_door", 1.0)

    else:
        # South Wing (남행각 4칸, y in [-17.55 .. -7.35], GP7364 West face; East face occluded in GP7366 -> 자료 없음)
        for bi in range(len(y_cols) - 1):
            ya, yb = y_cols[bi], y_cols[bi + 1]
            if bi == open_bay_idx:
                # Bay 3 (Northmost bay, GP7364): Open doorway passage (문간) with dark interior & inward-swung doors
                b.add_box(x_w + 0.30, x_e - 0.26, ya + 0.12, yb - 0.12, z_plinth, z_plinth + 0.14, "granite_dark", 1.0)
                b.add_box(x_w + 0.72, x_e - 0.42, ya + 0.28, yb - 0.28, z_plinth + 0.14, z_eave - 0.28, "shadow_void", 1.0)
                b.add_box(x_w + 0.26, x_w + 0.72, ya + 0.12, ya + 0.28, z_plinth + 0.14, z_eave - 0.24, "wood_door", 1.0)
                b.add_box(x_w + 0.26, x_w + 0.72, yb - 0.28, yb - 0.12, z_plinth + 0.14, z_eave - 0.24, "wood_door", 1.0)
                b.add_box(x_w + 0.16, x_e - 0.16, ya + 0.10, yb - 0.10, z_eave - 0.34, z_eave - 0.14, "wood_crimson", 1.0)
            else:
                # Enclosed room core recessed behind West colonnade (>= 0.18m behind column front)
                b.add_box(x_w + 0.44, x_e - 0.26, ya + 0.10, yb - 0.10, z_plinth, z_eave - 0.16, "hanok_plaster", 1.4)
                # Projecting timber veranda (툇마루) along West front (GP7364: continuous across bays 0, 1, 2!)
                if add_maru:
                    b.add_box(x_w - 0.18, x_w + 0.44, ya + 0.10, yb - 0.10, z_plinth + 0.26, z_plinth + 0.40, "wood_door", 1.0)
                    for sy in (ya + 0.24, yb - 0.24):
                        b.add_box(x_w - 0.14, x_w + 0.06, sy - 0.08, sy + 0.08, z_plinth, z_plinth + 0.26, "granite_dark", 0.8)
                    # Small wooden front stepping stool in Bay 2 (GP7364)
                    if bi == 2:
                        ym = 0.5 * (ya + yb)
                        b.add_box(x_w - 0.46, x_w - 0.18, ym - 0.36, ym + 0.36, z_plinth, z_plinth + 0.20, "wood_door", 1.0)
                # West lower wooden dado (머름/하부 판벽) between veranda and window sill (GP7364)
                z_wbot, z_wtop = z_plinth + 0.72, z_eave - 0.30
                b.add_box(x_w + 0.24, x_w + 0.44, ya + 0.10, yb - 0.10, z_plinth + 0.40, z_wbot, "wood_door", 1.0)
                # West traditional 2-leaf Ttisalchang (전통 띠살창 2짝, GP7364 crop_r2_salchang_gidan.jpg):
                # 8 fine vertical muntins per leaf + 3 tight bottom horizontal bars + 2 mid + 2 top bars,
                # separated cleanly (>= 0.14m outer face gap) from bright white_plaster changhoji backing.
                wy0, wy1 = ya + 0.34, yb - 0.34
                wym = 0.5 * (wy0 + wy1)
                wh = z_wtop - z_wbot
                b.add_box(x_w + 0.32, x_w + 0.44, wy0, wy1, z_wbot, z_wtop, "white_plaster", 1.0)
                lx_a, lx_b = x_w + 0.18, x_w + 0.22
                # Outer frame rails (bottom, top) and 4 leaf stiles (left, center-L, center-R, right)
                b.add_box(lx_a, lx_b, wy0, wy1, z_wbot, z_wbot + 0.045, "wood_door", 1.0)
                b.add_box(lx_a, lx_b, wy0, wy1, z_wtop - 0.045, z_wtop, "wood_door", 1.0)
                for st_y in (wy0 + 0.022, wym - 0.022, wym + 0.022, wy1 - 0.022):
                    b.add_box(lx_a, lx_b, st_y - 0.022, st_y + 0.022, z_wbot + 0.045, z_wtop - 0.045, "wood_door", 1.0)
                # Per-leaf 8 fine vertical muntins + grouped horizontal ttisal bars (3 bottom, 2 mid, 2 top)
                for (la, lb) in ((wy0 + 0.044, wym - 0.044), (wym + 0.044, wy1 - 0.044)):
                    n_vert = 8
                    for vi in range(1, n_vert + 1):
                        vy = la + (lb - la) * (vi / (n_vert + 1.0))
                        b.add_box(lx_a, lx_b, vy - 0.009, vy + 0.009, z_wbot + 0.045, z_wtop - 0.045, "wood_door", 0.8)
                    for hf in (0.09, 0.16, 0.23, 0.51, 0.57, 0.86, 0.92):
                        hz = z_wbot + hf * wh
                        b.add_box(lx_a, lx_b, la, lb, hz - 0.009, hz + 0.009, "wood_door", 0.8)
                # East face recessed wood window (occluded in GP7366 -> 자료 없음, keep existing simple shape)
                b.add_box(x_e - 0.26, x_e - 0.10, wy0, wy1, z_plinth + 0.52, z_eave - 0.36, "wood_door", 1.0)

    # North & South end gable plaster walls
    for ey in (y_min, y_max):
        b.add_box(x_w + 0.22, x_e - 0.22, ey - 0.10, ey + 0.10, z_plinth, z_eave - 0.16, "hanok_plaster", 1.4)

    # Eave architrave beam (창방/장여) & lower Matbae giwa roof (NO pungpan, ridge along Y)
    b.add_box(x_w - 0.04, x_e + 0.04, y_min - 0.12, y_max + 0.12, z_eave - 0.14, z_eave + 0.08, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, x_w - 0.04, x_e + 0.04, y_min - 0.10, y_max + 0.10,
        z_eave=z_eave + 0.12, z_ridge=z_ridge,
        overhang_slope=0.82, overhang_gable=0.30,
        long_axis="Y", add_ribs=True, add_pungpan=False, add_chimi=False,
        ridge_end_lift=0.08, eave_end_lift=0.08,
    )


def build_yonghuijeon_main():
    """
    Yeonghuijeon Main Shrine Precinct (영희전 정전 일곽, yonghuijeon_main, 1925 state):
      Anchored to 2024 KHIS Repair Report CAD (p.70·74·78·80), 1900 Uigwe (품목 p.165-175 & 영희전도),
      1916/1924/1934 site plans, and 1925 NMK Glass Plates (GP7353·7359·7360·7361·7362·7363·7364·7365·7371).
      Center in buildings.json = [39.91, -220.70], groundY = 46.07m, rotationY = +0.1606 rad.
      Local Blender coords (x = East toward Sinmun, y = North, z = Up relative to groundY=46.07m):
        - Main Hall (정전, 36칸 = 9×4칸, 44 columns: 평주 26 + 고주 18, PALJAK roof per 1900 Uigwe & GP7353):
            Stylobate: x in [-5.706 .. +5.724] (11.430m), y in [-14.782 .. +14.782] (29.564m), z_top = +1.01m (EL 33.58+13.50)
            Front open veranda (전퇴칸): x in [+1.95 .. +4.95] (clear of GP7364 camera at x=+2.465, y=+7.776!)
        - Front Woldae Terrace (전면 월대):
            x in [+5.724 .. +10.024] (4.300m), y in [-14.782 .. +14.782] (29.564m), z_top = +0.68m (EL 33.25+13.50)
            3 East staircases (x in [+10.024 .. +11.714], 1.690m) at y = +2.90, -0.15, -3.31 + 6 curved cheek stones + N/S end steps
        - Twin Ceremonial Paths (쌍어로: 어도 y=[2.37..3.44], 신도 y=[-0.65..+0.39], gap 1.980m, x=[11.714..39.104] = 27.390m):
            Smooth sloped stone walkways with flanking granite curbs + perpendicular Curb 1 at x = 33.604m (5.500m W of Sinmun)
        - Rear Iancheong (이안청, 10칸 = 5×2칸, PALJAK roof per 1900 Uigwe 추녀 4개 & 영희전도):
            Stylobate: x in [-19.480 .. -12.030] (7.450m), y in [-8.660 .. +9.180] (17.840m), z_top = +1.35m (above NW DEM +1.01m)
        - L-shaped Bokdogak Corridor (복도각 4칸, CAD p.70 exact: 3.180m N-S arm + 2.300m E-W arm):
            x in [-11.195 .. -5.715], y in [+9.93 .. +13.63] (E-W) and x in [-11.195 .. -8.015], y in [+3.47 .. +9.93] (N-S)
        - Inner Courtyard Brick Walls, North Side Gate (북소문 1-bay MATBAE roof w/ brick piers, GP7362/7371),
          & Sinmun Flanking Corridors (북행각 5칸 y=[5.35..15.85] & 남행각 4칸 y=[-17.60..-6.80], GP7359/7363/7364)
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Yeonghuijeon_Main_Precinct")
    col_studio = ensure_collection("Studio")

    root = bpy.data.objects.new("Yeonghuijeon_Main_Root", None)
    root.empty_display_type = "ARROWS"
    col_root.objects.link(root)

    dem_fn = _yhj_main_dem_sampler()
    b = ArchMeshBuilder("Yeonghuijeon_01_MainPrecinct", mats)

    # 1. Main Hall & Woldae Stylobates (정전지 11.430×29.564m + 전면 월대 4.300×29.564m, CAD p.70·74·78)
    z_stylo = 1.01   # CAD p.78 EL 33.58 + 13.50 = 47.08m (+1.01m above 46.07m)
    z_woldae = 0.68  # CAD p.78 EL 33.25 + 13.50 = 46.75m (+0.68m above 46.07m)
    # Deep foundation skirt under Main Hall + Woldae
    b.add_box(-5.78, 10.08, -14.84, 14.84, -1.60, -0.25, "granite_dark", 2.2)
    # Main Hall dressed granite stylobate (11.430m × 29.564m)
    b.add_box(-5.706, 5.724, -14.782, 14.782, -0.25, z_stylo, "granite", 1.8)
    # Front Woldae stone-paved terrace (4.300m × 29.564m; inner bakseok + outer curb separated laterally)
    b.add_box(5.724, 9.644, -14.402, 14.402, -0.25, z_woldae - 0.02, "granite", 1.5)
    b.add_box(9.644, 10.024, -14.782, 14.782, -0.25, z_woldae, "granite_dark", 1.4)
    b.add_box(5.724, 9.644, 14.402, 14.782, -0.25, z_woldae, "granite_dark", 1.4)
    b.add_box(5.724, 9.644, -14.782, -14.402, -0.25, z_woldae, "granite_dark", 1.4)

    # 3 East Front Ceremonial Staircases on Woldae (CAD p.74: 어계 y=+2.90, 신계 y=-0.15, 남계 y=-3.31; proj 1.690m)
    # 1925 courtyard floor at stair foot x=11.714m is 45.25m (z_floor = 45.25 - 46.07 = -0.820m), drop 1.500m from Woldae 46.75m
    # 6 treads (281.7mm each, total 1,690mm) x 7 risers (214.3mm each) reaching exact floor 45.25m
    z_stair_floor = 45.25 - 46.07
    for sy in (2.90, -0.15, -3.31):
        hw = 1.08
        z_skirt = min(z_stair_floor, dem_fn(11.714, sy)) - 0.65
        n_st = 6
        for st in range(n_st):
            sx0 = 10.024 + st * (1.690 / n_st)
            sx1 = 10.024 + (st + 1) * (1.690 / n_st)
            zt = z_woldae - (st + 1) * ((z_woldae - z_stair_floor) / (n_st + 1))
            b.add_box(sx0, sx1, sy - hw, sy + hw, z_skirt, zt, "granite", 1.3)
        # 6 curved/stepped granite cheek stones (운계석 6덩이, Uigwe & GP7365)
        cheek_pts = [
            (10.024, z_skirt),
            (11.714, z_skirt),
            (11.714, z_stair_floor + 0.22),
            (11.20, z_stair_floor + 0.68),
            (10.50, z_woldae + 0.08),
            (10.024, z_woldae + 0.18),
        ]
        for side in (-1, 1):
            cy0 = sy + side * hw
            cy1 = sy + side * (hw + 0.28)
            ya, yb = sorted((cy0, cy1))
            b.add_prism_xz(cheek_pts, ya, yb, "granite_dark", tile_m=1.2)

    # North & South Woldae end steps (CAD p.74 & GP7362)
    for end_s in (-1, 1):
        z_eb = dem_fn(8.10, end_s * 15.46) - 0.04
        for st in range(2):
            ya, yb = sorted((end_s * (14.782 + st * 0.34), end_s * (14.782 + (st + 1) * 0.34)))
            zt = z_woldae - (st + 1) * ((z_woldae - z_eb) / 2.5)
            b.add_box(7.40, 8.80, ya, yb, z_eb - 0.50, zt, "granite", 1.3)

    # 2. Twin Ceremonial Paths (쌍어로: 어도 y=[2.370..3.439], 신도 y=[-0.650..+0.390], gap 1.980m, x=[11.714..39.104])
    path_xs = [11.714, 13.0, 14.2, 15.5, 19.0, 26.5, 33.604, 39.104]
    _add_sloped_curb_path(b, path_xs, 2.370, 3.439, dem_fn)
    _add_sloped_curb_path(b, path_xs, -0.650, 0.390, dem_fn)

    # Perpendicular Granite Curb 1 (화강석 경계석 1단, CAD p.74·p.80 at x=33.604m = 5.500m W of Sinmun)
    # Sloped along Y to follow the 1925 courtyard terrain without burial or floating
    for curb_ys in ([3.45, 9.0, 15.0, 20.8], [0.40, 2.36], [-20.8, -14.0, -7.0, -0.66]):
        for ci in range(len(curb_ys) - 1):
            ya, yb = curb_ys[ci], curb_ys[ci + 1]
            za, zb = dem_fn(33.604, ya), dem_fn(33.604, yb)
            pts_c1 = [(ya, za - 0.60), (yb, zb - 0.60), (yb, zb + 0.11), (ya, za + 0.11)]
            b.add_prism_yz(pts_c1, 33.46, 33.75, "granite_dark", tile_m=1.4)

    # North-South bakseok stone walkway from Woldae north side to North Side Gate (GP7362 & 1916/1934 plan)
    for yi in range(3):
        ya = 15.46 + yi * (5.60 / 3.0)
        yb = 15.46 + (yi + 1) * (5.60 / 3.0)
        zm = dem_fn(16.10, 0.5 * (ya + yb))
        b.add_box(15.20, 17.00, ya, yb, zm - 0.50, zm + 0.08, "granite", 1.2)

    # 3. Yeonghuijeon Main Hall (정전 36칸 = 정면 9칸 × 측면 4칸, 44기둥: 평주 26 + 고주 18, 팔작지붕!)
    z_fl = z_stylo
    z_eave = 5.15
    # 9 uniform front bays of 3.111m (total 28.00m on 29.564m stylobate), aligning Bays 4-5-6 with the 3 CAD staircases
    col_ys = [-14.000 + i * (28.000 / 9.0) for i in range(10)]
    # 5 column grid lines along X (4 bays: rear 3 sanctuary bays 2.30m + front open veranda 전퇴칸 3.00m -> total 9.90m)
    # Sanctuary front wall sits at x=+1.70..+2.00, cleanly 0.46m behind GP7364 camera (x=+2.465, y=+7.776)!
    col_xs = [-4.95, -2.65, -0.35, 1.95, 4.95]

    for ix, cx in enumerate(col_xs):
        for iy, cy in enumerate(col_ys):
            is_outer = (ix in (0, 4)) or (iy in (0, 9))
            is_inner_high = (not is_outer) and (ix in (1, 3) or (ix == 2 and iy in (1, 8)))
            if is_outer or is_inner_high:
                b.add_cylinder(cx, cy, z_fl, z_fl + 0.28, 0.36, 0.30, 12, "granite")
                b.add_cylinder(cx, cy, z_fl + 0.28, z_eave - 0.18, 0.24, 0.21, 14, "wood_crimson", smooth=True)

    # Raised timber veranda floor (우물마루) across front open 퇴칸 (x in [+1.95 .. +5.05], top z=+1.22m, well below GP7364 cam z=+1.76m)
    b.add_box(1.95, 5.05, -14.05, 14.05, z_fl, z_fl + 0.21, "wood_door", 1.4)

    # Enclosed 6-chamber Portrait Sanctuary Core (신실 6실, x in [-4.92 .. +1.70], y in [-13.98 .. +13.98])
    b.add_box(-4.92, 1.70, -13.98, 13.98, z_fl, z_eave - 0.22, "hanok_plaster", 1.6)
    # North & South side dado/brick trim along sanctuary side walls
    for end_s in (-1, 1):
        wy_c = end_s * 14.14
        b.add_box(-4.92, 1.70, wy_c - 0.12, wy_c + 0.12, z_fl + 0.24, z_fl + 1.15, "granite_dark", 1.4)

    # East Front 9-Bay Bunhapmun Doors & Bright White Frames (분합문 + 상부 교창, GP7353 & Uigwe 분합 56짝 + 단분합 24짝)
    # Placed at x=+1.70..+2.04 (>=0.14m separation between plaster core, white_plaster frame, and crimson lattice muntins!)
    b.add_box(1.70, 1.88, -13.92, 13.92, z_fl + 0.21, z_fl + 0.85, "wood_crimson", 1.2)
    for bi in range(9):
        by0, by1 = col_ys[bi] + 0.28, col_ys[bi + 1] - 0.28
        bym = 0.5 * (by0 + by1)
        # Bright changhoji / plaster frame backing (clearly visible in GP7353!)
        b.add_box(1.72, 1.86, by0, by1, z_fl + 0.85, z_eave - 0.65, "white_plaster", 1.2)
        # Crimson door stiles & rails framing the 4-leaf bunhapmun (>=0.14m proud of white_plaster!)
        for mf in (-0.48, -0.16, 0.16, 0.48):
            my = bym + mf * (by1 - by0)
            b.add_box(1.86, 2.00, my - 0.05, my + 0.05, z_fl + 0.85, z_eave - 0.65, "wood_crimson", 1.0)
        for mz in (z_fl + 0.89, z_fl + 2.05, z_eave - 1.20, z_eave - 0.68):
            b.add_box(1.86, 2.00, by0, by1, mz - 0.05, mz + 0.05, "wood_crimson", 1.0)

    # Multi-bracket Ikgong / Dancheong Architrave Beams (창방·평방·익공 단청 띠)
    b.add_box(-5.18, 5.18, -14.28, 14.28, z_eave - 0.20, z_eave + 0.16, "dancheong_green", 1.4)
    b.add_box(-5.38, 5.38, -14.48, 14.48, z_eave + 0.16, z_eave + 0.44, "dancheong_gold", 1.4)

    # Grand East-Facing PALJAK (Hipped-and-Gabled) Giwa Roof (1900 Uigwe 추녀 4개·사라 4개·선자연 104개·잡상 32개 & GP7353!)
    add_clean_paljak_giwa_roof(
        b, -5.35, 5.35, -14.45, 14.45,
        z_eave=z_eave + 0.44, z_ridge=9.35,
        overhang=1.65, long_axis="Y", add_ribs=True,
    )

    # 4. Rear Iancheong (이안청 10칸 = 정면 5칸 × 측면 2칸, PALJAK roof per 1900 Uigwe 추녀 4개 & 영희전도, CAD p.70 7.450×17.840m)
    ia_x0, ia_x1 = -19.480, -12.030
    ia_y0, ia_y1 = -8.660, 9.180
    ia_zfl = 1.35  # Above 1925 DEM +1.01m at NW corner (prevents terrain burial!)
    ia_zeave = 4.55
    b.add_box(ia_x0 - 0.08, ia_x1 + 0.08, ia_y0 - 0.08, ia_y1 + 0.08, -1.20, ia_zfl - 0.45, "granite_dark", 2.0)
    b.add_box(ia_x0, ia_x1, ia_y0, ia_y1, ia_zfl - 0.45, ia_zfl, "granite", 1.6)
    ia_cys = [ia_y0 + 0.60 + i * ((ia_y1 - ia_y0 - 1.20) / 5.0) for i in range(6)]
    ia_cxs = [ia_x0 + 0.60, 0.5 * (ia_x0 + ia_x1), ia_x1 - 0.60]
    for ix, cx in enumerate(ia_cxs):
        for iy, cy in enumerate(ia_cys):
            if ix in (0, 2) or iy in (0, 5):
                b.add_cylinder(cx, cy, ia_zfl, ia_zfl + 0.22, 0.28, 0.24, 10, "granite")
                b.add_cylinder(cx, cy, ia_zfl + 0.22, ia_zeave - 0.16, 0.19, 0.17, 12, "wood_crimson", smooth=True)
    b.add_box(ia_x0 + 0.72, ia_x1 - 0.95, ia_y0 + 0.70, ia_y1 - 0.70, ia_zfl, ia_zeave - 0.18, "hanok_plaster", 1.5)
    for bi in range(5):
        by0, by1 = ia_cys[bi] + 0.24, ia_cys[bi + 1] - 0.24
        b.add_box(ia_x1 - 0.95, ia_x1 - 0.79, by0, by1, ia_zfl + 0.62, ia_zeave - 0.52, "white_plaster", 1.1)
    b.add_box(ia_x0 + 0.30, ia_x1 - 0.30, ia_y0 + 0.30, ia_y1 - 0.30, ia_zeave - 0.16, ia_zeave + 0.16, "dancheong_green", 1.2)
    add_clean_paljak_giwa_roof(
        b, ia_x0 + 0.30, ia_x1 - 0.30, ia_y0 + 0.30, ia_y1 - 0.30,
        z_eave=ia_zeave + 0.18, z_ridge=7.45,
        overhang=1.20, long_axis="Y", add_ribs=True,
    )

    # 5. L-Shaped Bokdogak Covered Corridor (이안청 복도각 4칸, CAD p.70 exact: 3.180m N-S arm + 2.300m E-W connector)
    # E-W arm: x in [-11.195 .. -5.715] (5.480m), y in [+9.930 .. +13.630] (3.700m)
    # N-S arm: x in [-11.195 .. -8.015] (3.180m), y in [+3.470 .. +9.930] (6.460m)
    bk_zfl = 1.15  # Above local DEM (+0.05..+0.95m)
    b.add_box(-11.195, -5.715, 9.930, 13.630, -0.80, bk_zfl, "granite", 1.5)
    b.add_box(-11.195, -8.015, 3.470, 9.920, -0.80, bk_zfl, "granite", 1.5)
    # Raised timber floor & side balustrades
    b.add_box(-11.05, -5.73, 10.10, 13.46, bk_zfl + 0.18, bk_zfl + 0.34, "wood_crimson", 1.2)
    b.add_box(-11.05, -8.16, 3.60, 10.10, bk_zfl + 0.18, bk_zfl + 0.34, "wood_crimson", 1.2)
    # 12 columns per 1900 Uigwe (이안청 복도각 기둥 12개)
    bk_cols = [
        (-5.95, 10.22), (-5.95, 13.34),
        (-8.22, 10.22), (-8.22, 13.34),
        (-10.92, 13.34), (-10.92, 10.22),
        (-8.22, 7.95), (-10.92, 7.95),
        (-8.22, 5.80), (-10.92, 5.80),
        (-8.22, 3.70), (-10.92, 3.70),
    ]
    for (cx, cy) in bk_cols:
        b.add_cylinder(cx, cy, bk_zfl, bk_zfl + 2.55, 0.16, 0.15, 10, "wood_crimson", smooth=True)
    b.add_box(-11.10, -5.78, 10.05, 13.51, bk_zfl + 2.55, bk_zfl + 2.82, "dancheong_green", 1.2)
    b.add_box(-11.10, -8.10, 3.55, 10.04, bk_zfl + 2.55, bk_zfl + 2.82, "dancheong_green", 1.2)
    add_matbae_giwa_roof(b, -11.10, -5.78, 10.05, 13.51, bk_zfl + 2.84, bk_zfl + 4.18, overhang_slope=0.80, overhang_gable=0.32, long_axis="X", add_ribs=False, add_pungpan=False)
    add_matbae_giwa_roof(b, -11.10, -8.10, 3.55, 9.95, bk_zfl + 2.84, bk_zfl + 4.08, overhang_slope=0.80, overhang_gable=0.32, long_axis="Y", add_ribs=False, add_pungpan=False)

    # 6. Inner Courtyard Enclosure Brick Walls (CAD p.70 & GP7362·7363·7364·7365) & North Side Gate (북소문 일각문, GP7362·7371)
    # West stepped wall behind Iancheong (CAD p.70 "담장")
    _add_terrain_fence(b, -22.7, -20.1, -22.7, -12.5, dem_fn, wall_h=2.05, n_seg=2)
    _add_terrain_fence(b, -22.7, -12.5, -24.2, -12.5, dem_fn, wall_h=2.05, n_seg=1)
    _add_terrain_fence(b, -24.2, -12.5, -24.2, 13.5, dem_fn, wall_h=2.05, n_seg=4)
    _add_terrain_fence(b, -24.2, 13.5, -22.7, 13.5, dem_fn, wall_h=2.05, n_seg=1)
    _add_terrain_fence(b, -22.7, 13.5, -22.7, 21.5, dem_fn, wall_h=2.05, n_seg=2)

    # North inner courtyard wall (y=+21.50 per CAD p.70 14.782+6.801m; taller step-up W of x=10m per GP7362)
    _add_terrain_fence(b, -22.7, 21.50, 9.8, 21.50, dem_fn, wall_h=2.25, n_seg=5)
    _add_terrain_fence(b, 9.8, 21.50, 14.70, 21.50, dem_fn, wall_h=1.95, n_seg=1)
    _add_terrain_fence(b, 17.50, 21.50, 41.68, 21.50, dem_fn, wall_h=1.95, n_seg=5)

    # North Side Gate (북소문 / 일각문 at x=16.10, y=21.50 — 1-bay MATBAE roof w/ brick piers per GP7362 & GP7371!)
    zg_ng = dem_fn(16.10, 21.50)
    b.add_box(14.70, 17.50, 20.95, 22.05, zg_ng - 0.80, zg_ng + 0.14, "granite", 1.3)
    # Brick gate piers (벽돌 문주) on granite plinths
    for gx in (15.05, 17.15):
        b.add_box(gx - 0.34, gx + 0.34, 21.18, 21.82, zg_ng + 0.14, zg_ng + 0.56, "granite_dark", 1.0)
        b.add_box(gx - 0.30, gx + 0.30, 21.22, 21.78, zg_ng + 0.56, zg_ng + 2.48, "hanok_plaster", 1.2)
    # Timber lintel & open wooden door leaves swung slightly inward
    b.add_box(14.75, 17.45, 21.28, 21.72, zg_ng + 2.48, zg_ng + 2.74, "wood_crimson", 1.0)
    b.add_box(15.38, 15.52, 21.52, 22.28, zg_ng + 0.18, zg_ng + 2.38, "wood_door", 1.0)
    b.add_box(16.68, 16.82, 21.52, 22.28, zg_ng + 0.18, zg_ng + 2.38, "wood_door", 1.0)
    add_matbae_giwa_roof(
        b, 14.72, 17.48, 21.05, 21.95,
        z_eave=zg_ng + 2.76, z_ridge=zg_ng + 3.82,
        overhang_slope=0.68, overhang_gable=0.38,
        long_axis="X", add_ribs=True, add_pungpan=False, add_chimi=False,
    )

    # South inner courtyard wall (sloping gently SE per CAD p.70 & GP7364·7365: y=-20.10 at W to -21.80 at SE corner)
    _add_terrain_fence(b, -22.7, -20.10, 10.0, -20.12, dem_fn, wall_h=2.00, n_seg=5)
    _add_terrain_fence(b, 10.0, -20.12, 41.68, -21.80, dem_fn, wall_h=1.95, n_seg=6)

    # 7. Sinmun Flanking Corridors (북행각 5칸 & 남행각 4칸; 신문은 양옆 행각보다 지붕이 높은 솟을대문, GP7366·7364·7363)
    #    Sinmun ridge top = EL 50.44..50.68m (실측, 미수정)
    #    North Wing: ridge center top = EL 48.70m (z=+2.630 -> z_ridge=2.058), eave symmetric = EL 47.17..47.27m (z_eave=0.98)
    #    South Wing: ridge center top = EL 49.45m (z=+3.380 -> z_ridge=2.808), eave symmetric = EL 47.26..47.36m (z_eave=1.07)
    zg_n = dem_fn(41.68, 10.60)
    n_cols = [5.35, 7.45, 9.55, 11.65, 13.75, 15.85]  # 5 bays (10.50m, 1900 영희전도 5칸 & GP7363 5칸)
    _add_sinmun_flanking_wing(
        b, n_cols, x_w=40.00, x_e=43.36,
        z_ground=zg_n, z_eave=0.98, z_ridge=2.058,
        wing_side="north", open_bay_idx=-1, chimney_col_idx=-1, add_maru=False,
    )
    # East brick wall north of North Wing to NE corner (GP7363)
    _add_terrain_fence(b, 41.68, 15.98, 41.68, 21.50, dem_fn, wall_h=1.95, n_seg=2)

    # South Wing (남행각 4칸 + 신문 남측 박공 아래 이음벽, GP7364 & GP7366)
    zg_s = dem_fn(41.68, -12.20)
    # Recessed connector wall under Sinmun south gable (y in [-7.35 .. -5.32], top matched to South Wing wall z=0.91m)
    b.add_box(40.70, 43.00, -7.35, -5.32, zg_s - 0.80, zg_s + 0.24, "granite", 1.3)
    b.add_box(40.78, 42.92, -7.35, -5.32, zg_s + 0.24, 0.91, "hanok_plaster", 1.3)
    # 4 main bays (y in [-17.55 .. -7.35], 10.20m; Bay 3 at north = open doorway, Brick chimney at col 1 y=-15.05)
    s_cols = [-17.55, -15.05, -12.55, -10.05, -7.35]
    _add_sinmun_flanking_wing(
        b, s_cols, x_w=40.00, x_e=43.36,
        z_ground=zg_s, z_eave=1.07, z_ridge=2.808,
        wing_side="south", open_bay_idx=3, chimney_col_idx=1, add_maru=True,
    )
    # East brick wall south of South Wing to SE corner (GP7364 right & GP7365 left)
    _add_terrain_fence(b, 41.68, -21.80, 41.68, -17.68, dem_fn, wall_h=1.95, n_seg=2)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(32.0, -32.0, 15.0), cam_target=(0.0, 0.0, 4.0), lens=32.0, ground_size=180.0)
    return save_export_render("yonghuijeon_main", root, [obj], render_name=None)


def build_yonghuijeon_wing_glass_1925():
    """
    1925 Glass Window Overlay for Yeonghuijeon Sinmun North Wing (yonghuijeon_wing_glass_1925.glb):
      - Same origin ([39.91, -220.70], groundY=46.07m) and rotationY (+0.1606 rad) as yonghuijeon_main.
      - Placed 0.05m proud outside yonghuijeon_main's wooden window front faces so 1908/1910-1923 views
        show traditional wood windows while 1924-1945 views overlay the 1925 glazed sashes (GP7366 & GP7364).
      - East face (GP7366): 4 sliding white-framed sashes spanning y=[8.07..12.07], z=[-0.94..+0.38],
        each sash divided into 2 cols x 3 rows (24 glass panes total), outer face at x=43.31 (0.05m E of 43.26).
      - West face Bay 1 (GP7364 & GP7363): 2-sash glazed window spanning y=[7.65..9.35], z=[-0.65..+0.68],
        each sash divided into 2 cols x 2 rows (8 glass panes total), outer face at x=40.13 (0.05m W of 40.18).
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Yeonghuijeon_WingGlass1925")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("WingGlass1925_Root", None)
    root.empty_display_type = "ARROWS"
    col_root.objects.link(root)

    dem_fn = _yhj_main_dem_sampler()
    zg_n = dem_fn(41.68, 10.60)
    z_plinth = zg_n + 0.24
    b = ArchMeshBuilder("Yeonghuijeon_WingGlass1925", mats)

    def add_glazed_sash_grid(x_in, x_out, y0, y1, z0, z1, n_sash, cols_per_sash, rows_per_sash):
        """Build non-overlapping sash_white frames/muntins with recessed glass panes strictly inside openings."""
        xa, xb = min(x_in, x_out), max(x_in, x_out)
        xm = 0.5 * (xa + xb)
        gx0, gx1 = xm - 0.008, xm + 0.008  # Thin glass inside frame opening (zero coplanarity with sash bars)
        ft = 0.045  # Outer sash frame thickness
        mt = 0.022  # Inner muntin thickness
        sw = (y1 - y0) / n_sash
        for si in range(n_sash):
            sy0 = y0 + si * sw
            sy1 = y0 + (si + 1) * sw
            # Outer sash frame (top, bottom, left, right)
            b.add_box(xa, xb, sy0, sy1, z0, z0 + ft, "sash_white", 1.0)
            b.add_box(xa, xb, sy0, sy1, z1 - ft, z1, "sash_white", 1.0)
            b.add_box(xa, xb, sy0, sy0 + ft, z0 + ft, z1 - ft, "sash_white", 1.0)
            b.add_box(xa, xb, sy1 - ft, sy1, z0 + ft, z1 - ft, "sash_white", 1.0)
            iy0, iy1 = sy0 + ft, sy1 - ft
            iz0, iz1 = z0 + ft, z1 - ft
            cw = (iy1 - iy0) / cols_per_sash
            rh = (iz1 - iz0) / rows_per_sash
            # Vertical muntins
            for ci in range(1, cols_per_sash):
                cy = iy0 + ci * cw
                b.add_box(xa, xb, cy - 0.5 * mt, cy + 0.5 * mt, iz0, iz1, "sash_white", 1.0)
            # Horizontal muntins (segmented between vertical muntins)
            for ri in range(1, rows_per_sash):
                rz = iz0 + ri * rh
                for ci in range(cols_per_sash):
                    pa = iy0 + ci * cw + (0.5 * mt if ci > 0 else 0.0)
                    pb = iy0 + (ci + 1) * cw - (0.5 * mt if ci < cols_per_sash - 1 else 0.0)
                    b.add_box(xa, xb, pa, pb, rz - 0.5 * mt, rz + 0.5 * mt, "sash_white", 1.0)
            # Glass panes strictly inside each cell opening
            for ci in range(cols_per_sash):
                pa = iy0 + ci * cw + (0.5 * mt if ci > 0 else 0.0)
                pb = iy0 + (ci + 1) * cw - (0.5 * mt if ci < cols_per_sash - 1 else 0.0)
                for ri in range(rows_per_sash):
                    za = iz0 + ri * rh + (0.5 * mt if ri > 0 else 0.0)
                    zb = iz0 + (ri + 1) * rh - (0.5 * mt if ri < rows_per_sash - 1 else 0.0)
                    b.add_box(gx0, gx1, pa, pb, za, zb, "glass", 1.0)

    # 1. East face 4-sash sliding glass window (GP7366: 4 sashes x 2 cols x 3 rows, 0.05m outside x=43.26 -> x=43.26..43.31)
    add_glazed_sash_grid(43.26, 43.31, 8.07, 12.07, -0.94, 0.38, n_sash=4, cols_per_sash=2, rows_per_sash=3)

    # 2. West face Bay 1 glazed window (GP7364 & GP7363: 2 sashes x 2 cols x 2 rows, 0.05m outside x=40.18 -> x=40.13..40.18)
    add_glazed_sash_grid(40.13, 40.18, 7.65, 9.35, z_plinth + 0.64, 0.98 - 0.30, n_sash=2, cols_per_sash=2, rows_per_sash=2)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(50.0, 10.0, 2.0), cam_target=(42.0, 10.0, 0.0), lens=40.0, ground_size=40.0)
    return save_export_render("yonghuijeon_wing_glass_1925", root, [obj], render_name=None)


def _r2c_dem_sampler(cx: float, cz: float, rot: float):
    """Return callable (lx, ly) -> (z1925_rel, z1916_rel) relative to center DEM height."""
    scripts_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import terrain_loader as tl
    dem25 = tl.load_dem(year=1925)
    dem16 = tl.load_dem(year=1916)
    g25 = float(tl.sample_dem(dem25, cx, cz))
    g16 = float(tl.sample_dem(dem16, cx, cz))
    c_r, s_r = math.cos(rot), math.sin(rot)

    def sample(lx: float, ly: float):
        wx = cx + lx * c_r - ly * s_r
        wz = cz - lx * s_r - ly * c_r
        return float(tl.sample_dem(dem25, wx, wz)) - g25, float(tl.sample_dem(dem16, wx, wz)) - g16

    return sample


def _r2c_terrain_wall(b: ArchMeshBuilder, x0: float, y0: float, x1: float, y1: float, dem_fn, wall_h: float = 2.15, thick: float = 0.54, n_seg: int = 3):
    """Segmented palace stone/brick wall with giwa coping following 1916/1925 DEM without floating or burial."""
    for i in range(n_seg):
        t0, t1 = i / n_seg, (i + 1) / n_seg
        xa, ya = x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0
        xb, yb = x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1
        z25, z16 = dem_fn(0.5 * (xa + xb), 0.5 * (ya + yb))
        z_bot = min(z25, z16) - 1.40
        z_top = max(z25, z16) + wall_h
        add_walled_fence_segment(b, xa, ya, xb, yb, z_bot, z_top, thick=thick)


def _r2c_corridor_wing(
    b: ArchMeshBuilder,
    x_w: float,
    x_e: float,
    y_cols,
    z_bot: float,
    z_plinth: float,
    z_eave: float,
    z_ridge: float,
    add_north_brick_gable: bool = False,
):
    """Authentic Jegwanbang / Donghaenggak corridor wing (GP7367/7368/7369) with exposed columns,
    framed East plaster + high lattice transom windows (광창), West changhoji windows + maru, and Matbae roof."""
    y0, y1 = y_cols[0], y_cols[-1]
    b.add_box(x_w - 0.12, x_e + 0.12, y0 - 0.08, y1 + 0.08, z_bot, z_plinth, "granite", 1.5)
    # Exposed square columns along East & West rows
    for cy in y_cols:
        for cx in (x_w + 0.14, x_e - 0.14):
            b.add_box(cx - 0.14, cx + 0.14, cy - 0.14, cy + 0.14, z_plinth, z_plinth + 0.16, "granite_dark", 0.8)
            b.add_box(cx - 0.10, cx + 0.10, cy - 0.10, cy + 0.10, z_plinth + 0.16, z_eave - 0.14, "wood_crimson", 1.0)
    # Recessed bay walls + East framed plaster & high lattice window + West changhoji window & maru
    for bi in range(len(y_cols) - 1):
        ya, yb = y_cols[bi], y_cols[bi + 1]
        # Core plaster body recessed >= 0.24m behind outer column face
        b.add_box(x_w + 0.34, x_e - 0.34, ya + 0.10, yb - 0.10, z_plinth, z_eave - 0.16, "hanok_plaster", 1.5)
        # East lower brick dado & upper transom lattice window (광창, GP7368!)
        z_dado_top = min(z_plinth + 1.35, z_eave - 1.18)
        b.add_box(x_e - 0.34, x_e - 0.18, ya + 0.20, yb - 0.20, z_plinth + 0.04, z_dado_top, "granite_dark", 1.2)
        b.add_box(x_e - 0.34, x_e - 0.18, ya + 0.42, yb - 0.42, z_eave - 0.84, z_eave - 0.34, "wood_door", 0.9)
        # West courtyard wooden veranda (툇마루) & white changhoji sliding windows (GP7369!)
        b.add_box(x_w - 0.16, x_w + 0.34, ya + 0.14, yb - 0.14, z_plinth + 0.24, z_plinth + 0.38, "wood_door", 1.0)
        b.add_box(x_w + 0.18, x_w + 0.34, ya + 0.30, yb - 0.30, z_plinth + 0.56, z_eave - 0.36, "white_plaster", 1.0)
    # End gable walls (optional brick North end wall per GP7367!)
    b.add_box(x_w + 0.22, x_e - 0.22, y0 - 0.08, y0 + 0.08, z_plinth, z_eave - 0.16, "hanok_plaster", 1.4)
    end_mat = "granite_dark" if add_north_brick_gable else "hanok_plaster"
    b.add_box(x_w + 0.22, x_e - 0.22, y1 - 0.08, y1 + 0.08, z_plinth, z_eave - 0.16, end_mat, 1.4)
    # Architrave & Matbae roof (NO pungpan!)
    b.add_box(x_w - 0.04, x_e + 0.04, y0 - 0.08, y1 + 0.08, z_eave - 0.14, z_eave + 0.10, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, x_w - 0.04, x_e + 0.04, y0 - 0.06, y1 + 0.06,
        z_eave=z_eave + 0.12, z_ridge=z_ridge,
        overhang_slope=0.80, overhang_gable=0.28,
        long_axis="Y", add_ribs=True, add_pungpan=False, add_chimi=False,
    )


def build_jaesil_hall(
    b: ArchMeshBuilder,
    hw: float,
    hd: float,
    z_stylo: float = 0.78,
    z_eave: float = 4.05,
    z_ridge: float = 7.15,
    stair_mode: str = "continuous",
    balustrade_mode: str = "pyeong",
    add_east_stair: bool = False,
    add_chimney: bool = True,
):
    """
    Authentic 15-kan Royal Jaesil Hall builder (어재실 / 예재실: 정면 5칸 × 측면 3칸, 남향 팔작지붕,
    square columns 각주, GP7372/7373/7374/7375 & 1900 Uigwe 주초석 32괴):
      - stair_mode='continuous' (어재실 GP7373/7374) vs 'triple' (예재실 GP7372 3 separate stairs)
      - balustrade_mode='pyeong' (어재실 완자살 평난간 GP7374) vs 'gyeja' (예재실 계자난간 GP7372)
    """
    # Deep granite foundation skirt + multi-course dressed granite stylobate
    b.add_box(-hw - 0.12, hw + 0.12, -hd - 0.12, hd + 0.12, -2.60, -0.02, "granite_dark", 1.8)
    b.add_box(-hw, hw, -hd, hd, -0.02, z_stylo, "granite", 1.5)

    # Front South granite stairs + stone shoe-blocks (댓돌, GP7372/7373/7374!)
    if stair_mode == "continuous":
        # Continuous 2-step granite stair spanning bays 2..4 (어재실, GP7373/7374!)
        b.add_box(-4.60, 4.60, -hd - 0.92, -hd, -0.80, z_stylo * 0.46, "granite", 1.3)
        b.add_box(-4.60, 4.60, -hd - 0.46, -hd, z_stylo * 0.46, z_stylo * 0.88, "granite", 1.3)
    else:
        # Three separate 2-step granite stairs in front of bays 2, 3, 4 (예재실, GP7372!)
        for sx in (-3.05, 0.0, 3.05):
            b.add_box(sx - 1.12, sx + 1.12, -hd - 0.95, -hd, -0.90, z_stylo * 0.46, "granite", 1.2)
            b.add_box(sx - 1.12, sx + 1.12, -hd - 0.48, -hd, z_stylo * 0.46, z_stylo * 0.88, "granite", 1.2)
    if add_east_stair:
        # East end 2-step granite stair visible at far right of GP7372!
        b.add_box(hw, hw + 0.88, -1.65, 1.65, -0.90, z_stylo * 0.46, "granite", 1.2)
        b.add_box(hw, hw + 0.44, -1.65, 1.65, z_stylo * 0.46, z_stylo * 0.88, "granite", 1.2)

    col_xs = [-hw + 0.55 + i * ((2 * hw - 1.10) / 5.0) for i in range(6)]
    col_ys = [-hd + 0.55, -hd + 3.05, hd - 3.05, hd - 0.55]

    # Stone stepping blocks (댓돌) along south front edge of stylobate between columns (GP7372/7373/7374!)
    for bi in range(5):
        xa, xb = col_xs[bi] + 0.35, col_xs[bi + 1] - 0.35
        b.add_box(xa, xb, -hd + 0.04, -hd + 0.42, z_stylo, z_stylo + 0.24, "granite_dark", 1.0)

    # 32 Square timber columns (각주) on square granite base plinths (Uigwe 주초석 32괴 & GP7373/7374!)
    for ix, cx in enumerate(col_xs):
        for iy, cy in enumerate(col_ys):
            if iy in (0, 1, 3) or ix in (0, 5):
                b.add_box(cx - 0.24, cx + 0.24, cy - 0.24, cy + 0.24, z_stylo, z_stylo + 0.26, "granite_dark", 0.9)
                b.add_box(cx - 0.15, cx + 0.15, cy - 0.15, cy + 0.15, z_stylo + 0.26, z_eave - 0.16, "wood_crimson", 1.1)

    # Raised wooden veranda floor (퇴칸 우물마루) wrapping front & side bays
    z_maru = z_stylo + 0.38
    b.add_box(-hw + 0.48, hw - 0.48, -hd + 0.48, -hd + 3.05, z_stylo + 0.02, z_maru, "wood_door", 1.3)
    b.add_box(-hw + 0.48, -hw + 2.40, -hd + 3.05, hd - 0.48, z_stylo + 0.02, z_maru, "wood_door", 1.3)
    b.add_box(hw - 2.40, hw - 0.48, -hd + 3.05, hd - 0.48, z_stylo + 0.02, z_maru, "wood_door", 1.3)

    # Balustrades along South front (with central entry gaps in bays 1..3) and West/East sides
    z_rtop = z_maru + 0.54
    z_rmid = z_maru + 0.26
    for bi in range(5):
        xa, xb = col_xs[bi] + 0.18, col_xs[bi + 1] - 0.18
        if bi in (1, 2, 3):
            # Partial balustrade flanking entry opening (GP7372/7374!)
            segs = [(xa, xa + 0.55), (xb - 0.55, xb)]
        else:
            segs = [(xa, xb)]
        for (sa, sb) in segs:
            b.add_box(sa, sb, -hd + 0.44, -hd + 0.56, z_rtop - 0.06, z_rtop + 0.04, "wood_crimson", 1.0)
            b.add_box(sa, sb, -hd + 0.46, -hd + 0.54, z_rmid - 0.03, z_rmid + 0.03, "wood_crimson", 1.0)
            # Lattice mullions (평난간) or sculpted balusters (계자난간)
            n_m = max(2, int((sb - sa) / (0.28 if balustrade_mode == "pyeong" else 0.38)))
            for mi in range(n_m):
                mx = sa + (sb - sa) * ((mi + 0.5) / n_m)
                mw = 0.03 if balustrade_mode == "pyeong" else 0.06
                b.add_box(mx - mw, mx + mw, -hd + 0.47, -hd + 0.53, z_maru, z_rtop - 0.06, "wood_crimson", 0.8)
    for side in (-1, 1):
        rx = side * (hw - 0.52)
        for bi in range(3):
            ya, yb = col_ys[bi] + 0.18, col_ys[bi + 1] - 0.18
            b.add_box(rx - 0.06, rx + 0.06, ya, yb, z_rtop - 0.06, z_rtop + 0.04, "wood_crimson", 1.0)
            b.add_box(rx - 0.04, rx + 0.04, ya, yb, z_rmid - 0.03, z_rmid + 0.03, "wood_crimson", 1.0)
            n_m = max(4, int((yb - ya) / (0.30 if balustrade_mode == "pyeong" else 0.40)))
            for mi in range(n_m):
                my = ya + (yb - ya) * ((mi + 0.5) / n_m)
                mw = 0.03 if balustrade_mode == "pyeong" else 0.06
                b.add_box(rx - 0.03, rx + 0.03, my - mw, my + mw, z_maru, z_rtop - 0.06, "wood_crimson", 0.8)

    # Inner Ondol & Daecheong plaster core + 5-bay white plaster/changhoji & crimson Bunhapmun doors
    b.add_box(-hw + 0.85, hw - 0.85, -hd + 3.05, hd - 0.82, z_stylo, z_eave - 0.18, "hanok_plaster", 1.5)
    for bi in range(5):
        bx0, bx1 = col_xs[bi] + 0.24, col_xs[bi + 1] - 0.24
        bmx = 0.5 * (bx0 + bx1)
        b.add_box(bx0, bx1, -hd + 2.89, -hd + 3.05, z_maru + 0.12, z_eave - 0.52, "white_plaster", 1.1)
        # Bunhapmun lattice frame (>= 0.14m proud of plaster core)
        for mf in (-0.36, 0.0, 0.36):
            mx = bmx + mf * (bx1 - bx0)
            b.add_box(mx - 0.04, mx + 0.04, -hd + 2.75, -hd + 2.89, z_maru + 0.12, z_eave - 0.52, "wood_crimson", 1.0)
        b.add_box(bx0, bx1, -hd + 2.75, -hd + 2.89, z_eave - 1.05, z_eave - 0.95, "wood_crimson", 1.0)

    # Rear brick chimney (대연가 1좌, Uigwe L5896 / L5983)
    if add_chimney:
        b.add_box(-4.2, -3.3, hd + 0.65, hd + 1.45, -1.20, z_eave - 0.65, "granite_dark", 1.1)
        b.add_box(-4.35, -3.15, hd + 0.50, hd + 1.60, z_eave - 0.65, z_eave - 0.35, "giwa_dark", 0.9)

    # Multi-bracket Ikgong Dancheong eaves & Sweeping Paljak Giwa Roof (long_axis="X", GP7372/7373/7374!)
    b.add_box(-hw - 0.20, hw + 0.20, -hd - 0.20, hd + 0.20, z_eave - 0.16, z_eave + 0.14, "dancheong_green", 1.3)
    b.add_box(-hw - 0.36, hw + 0.36, -hd - 0.36, hd + 0.36, z_eave + 0.14, z_eave + 0.38, "dancheong_gold", 1.3)
    add_clean_paljak_giwa_roof(b, -hw - 0.25, hw + 0.25, -hd - 0.25, hd + 0.25, z_eave + 0.38, z_ridge, overhang=1.45, long_axis="X", add_ribs=True)


def build_yonghuijeon_annex_n1():
    """
    Eojaesil (영희전 어재실 15칸=5×3 남향 팔작지붕·각주·평난간·연속계단, GP7373/7374/7375)
    + West Suragan (서측 수라간 5칸=5×1 맞배지붕, 1916 plan Panel B x=[-19.2..-15.2], y=[-12.5..+0.5])
    + North/West Jaesil enclosure walls, rear stone terrace (축대), West/North side gates (각문), & ceremonial stone walk.
      Center in buildings.json = [59.80, -267.80], rotationY = +0.1606 rad (+9.20 deg).
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Yeonghuijeon_Eojaesil")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("Eojaesil_Root", None)
    col_root.objects.link(root)

    dem_fn = _r2c_dem_sampler(59.80, -267.80, 0.1606)
    b = ArchMeshBuilder("Yeonghuijeon_02_Eojaesil", mats)

    # 1. Eojaesil Main Hall (15.20m × 9.00m, continuous 2-step stair, rectilinear lattice balustrade, GP7373/7374)
    build_jaesil_hall(
        b, hw=7.60, hd=4.50, z_stylo=0.78, z_eave=4.05, z_ridge=7.15,
        stair_mode="continuous", balustrade_mode="pyeong", add_east_stair=False, add_chimney=True,
    )

    # 2. West Suragan (수라간 5칸 = 5×1칸, 1916 plan Panel B: x in [-19.2 .. -15.2], y in [-12.5 .. +0.5], 13.0×4.0m)
    zs25, zs16 = dem_fn(-17.2, -6.0)
    zs_bot = min(zs25, zs16) - 1.60
    zs_pl = max(zs25, zs16) + 0.42
    zs_eave = zs_pl + 2.65
    b.add_box(-19.25, -15.15, -12.55, 0.55, zs_bot, zs_pl, "granite", 1.5)
    sr_ys = [-12.30 + i * (12.60 / 5.0) for i in range(6)]
    for cy in sr_ys:
        for cx in (-19.0, -15.4):
            b.add_box(cx - 0.12, cx + 0.12, cy - 0.12, cy + 0.12, zs_pl, zs_eave - 0.14, "wood_crimson", 1.0)
    b.add_box(-18.85, -15.65, -12.25, 0.25, zs_pl, zs_eave - 0.16, "hanok_plaster", 1.4)
    # East courtyard doors/windows (Uigwe 분합 8짝·장지 4짝·쌍창 1부)
    for bi in range(5):
        ya, yb = sr_ys[bi] + 0.28, sr_ys[bi + 1] - 0.28
        mat_w = "wood_door" if bi in (1, 2) else "white_plaster"
        b.add_box(-15.65, -15.49, ya, yb, zs_pl + 0.40, zs_eave - 0.42, mat_w, 1.0)
    b.add_box(-19.15, -15.25, -12.45, 0.45, zs_eave - 0.14, zs_eave + 0.10, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, -19.15, -15.25, -12.45, 0.45,
        z_eave=zs_eave + 0.12, z_ridge=zs_eave + 1.55,
        overhang_slope=0.78, overhang_gable=0.28,
        long_axis="Y", add_ribs=True, add_pungpan=False, add_chimi=False,
    )

    # 3. Rear Stone Retaining Terrace (축대, GP7374 left background & Uigwe 양 재실 층대화계)
    zr25, zr16 = dem_fn(0.0, 7.2)
    b.add_box(-15.0, 11.2, 7.0, 7.9, min(zr25, zr16) - 1.40, max(zr25, zr16) + 0.85, "granite", 1.5)

    # 4. West & North Jaesil Courtyard Walls (1916 plan Panel B + Uigwe 서쪽 각문 1 · 북쪽 각문 1)
    # West wall with West side gate gap (y = 5.2 .. 7.4)
    _r2c_terrain_wall(b, -17.2, 0.60, -17.2, 5.20, dem_fn, wall_h=2.05, thick=0.50, n_seg=1)
    _r2c_terrain_wall(b, -17.2, 7.40, -17.2, 15.00, dem_fn, wall_h=2.05, thick=0.50, n_seg=2)
    # West side gate (어재실 서쪽 각문 1, 1-bay matbae roof)
    zwg25, zwg16 = dem_fn(-17.2, 6.3)
    zwg_pl = max(zwg25, zwg16) + 0.15
    b.add_box(-17.6, -16.8, 5.20, 7.40, min(zwg25, zwg16) - 1.20, zwg_pl, "granite", 1.2)
    b.add_box(-17.3, -17.1, 5.38, 7.22, zwg_pl, zwg_pl + 2.25, "wood_door", 1.0)
    add_matbae_giwa_roof(
        b, -17.65, -16.75, 5.15, 7.45,
        z_eave=zwg_pl + 2.35, z_ridge=zwg_pl + 3.25,
        overhang_slope=0.55, overhang_gable=0.25,
        long_axis="Y", add_ribs=False, add_pungpan=False, add_chimi=False,
    )
    # North wall with step-out at x=+8.5 (matching Panel B & Uigwe 북쪽 각문 1!)
    _r2c_terrain_wall(b, -17.2, 15.00, 8.50, 15.00, dem_fn, wall_h=2.05, thick=0.50, n_seg=4)
    _r2c_terrain_wall(b, 8.50, 15.00, 8.50, 19.50, dem_fn, wall_h=2.05, thick=0.50, n_seg=1)
    _r2c_terrain_wall(b, 8.50, 19.50, 12.20, 19.50, dem_fn, wall_h=2.05, thick=0.50, n_seg=1)

    # 5. Ceremonial Stone Walkway in front of Eojaesil (어재실 어로 8칸, GP7373 foreground right!)
    for (xa, xb) in ((-11.5, -4.0), (-4.0, 3.8), (3.8, 11.5)):
        zm25, zm16 = dem_fn(0.5 * (xa + xb), -9.0)
        z_top = max(zm25, zm16) + 0.06
        b.add_box(xa, xb, -9.85, -8.15, min(zm25, zm16) - 0.70, z_top, "granite", 1.3)
    # North branch connecting walkway to Eojaesil front steps
    zb25, zb16 = dem_fn(0.0, -6.8)
    b.add_box(-1.10, 1.10, -8.15, -5.42, min(zb25, zb16) - 0.70, max(zb25, zb16) + 0.06, "granite", 1.2)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(14.0, -22.0, 9.0), cam_target=(0.0, 0.0, 3.5), lens=34.0)
    return save_export_render("yonghuijeon_annex_n1", root, [obj], render_name=None)


def _r2c_oriented_matbae_roof(
    b: ArchMeshBuilder,
    cx: float,
    cy: float,
    half_u: float,
    half_v: float,
    ang: float,
    z_eave: float,
    z_ridge: float,
):
    """Compact oriented concave Matbae giwa roof (NO pungpan) along arbitrary XY angle ang."""
    ca, sa = math.cos(ang), math.sin(ang)
    def to_w(u, v, z):
        return (cx + u * ca - v * sa, cy + u * sa + v * ca, z)
    h_tot = z_ridge - z_eave
    ts = [0.0, 0.33, 0.67, 1.0]
    def sz(t):
        return z_ridge * (1.0 - t) + z_eave * t - h_tot * 0.14 * math.sin(t * math.pi)
    for side in (-1, 1):
        for k in range(len(ts) - 1):
            ta, tb = ts[k], ts[k + 1]
            va, vb = side * half_v * ta, side * half_v * tb
            p0 = to_w(-half_u, va, sz(ta))
            p1 = to_w(half_u, va, sz(ta))
            p2 = to_w(half_u, vb, sz(tb))
            p3 = to_w(-half_u, vb, sz(tb))
            if side == 1:
                b.add_quad_uv(p1, p0, p3, p2, "giwa_roof", (1, ta * 2), (0, ta * 2), (0, tb * 2), (1, tb * 2))
            else:
                b.add_quad_uv(p0, p1, p2, p3, "giwa_roof", (0, ta * 2), (1, ta * 2), (1, tb * 2), (0, tb * 2))
    # Main lime ridge & giwa cap (>=0.16m vertical offset)
    b.add_oriented_cylinder(to_w(-half_u, 0, z_ridge + 0.16), to_w(half_u, 0, z_ridge + 0.16), 0.14, 0.14, 6, "lime_ridge", smooth=False)
    b.add_oriented_cylinder(to_w(-half_u, 0, z_ridge + 0.34), to_w(half_u, 0, z_ridge + 0.34), 0.10, 0.10, 6, "giwa_dark", smooth=False)
    for end_s in (-1, 1):
        ue = end_s * (half_u - 0.04)
        uw = end_s * max(0.15, half_u - 0.28)
        p_top = to_w(uw, 0.0, z_ridge - 0.08)
        p_l = to_w(uw, -half_v * 0.82, z_eave + 0.06)
        p_r = to_w(uw, half_v * 0.82, z_eave + 0.06)
        if end_s == 1:
            b.add_tri_uv(p_r, p_l, p_top, "hanok_plaster", (1, 0), (0, 0), (0.5, 1))
        else:
            b.add_tri_uv(p_l, p_r, p_top, "hanok_plaster", (0, 0), (1, 0), (0.5, 1))
        for side in (-1, 1):
            b.add_oriented_cylinder(to_w(ue, 0, z_ridge + 0.12), to_w(ue, side * half_v, z_eave + 0.12), 0.10, 0.10, 6, "lime_ridge", smooth=False)


def build_yonghuijeon_annex_n2():
    """
    Yejaesil (영희전 예재실 15칸=5×3 남향 팔작지붕·3단 기단·계단3개소+동측계단·계자난간, GP7372/7373)
    + Stepped 6-kan Bokdogak Bridge (어재실 복도각 6칸 3단 계단식 지붕·돌기둥·난간, GP7375!)
    + North/South Jaesil courtyard walls & ceremonial stone walk (NO fake East wall — opens to Jeongmun/Donghaenggak!).
      Center in buildings.json = [81.80, -272.40], rotationY = +0.42 rad (+24.1 deg, matching 1916/1924/1934 plans!).
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Yeonghuijeon_Yejaesil")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("Yejaesil_Root", None)
    col_root.objects.link(root)

    dem_fn = _r2c_dem_sampler(81.80, -272.40, 0.42)
    b = ArchMeshBuilder("Yeonghuijeon_03_Yejaesil", mats)

    # 1. Yejaesil Main Hall (14.60m × 8.80m, tall 3-course granite stylobate z=1.05m, 3 front stairs + East stair, Gyeja-nangan — GP7372!)
    build_jaesil_hall(
        b, hw=7.30, hd=4.40, z_stylo=1.05, z_eave=4.32, z_ridge=7.42,
        stair_mode="triple", balustrade_mode="gyeja", add_east_stair=True, add_chimney=True,
    )

    # 2. Stepped 6-kan Bokdogak Bridge (어재실 복도각 6칸, GP7375! 3 stepped tiers descending W->E from Eojaesil to Yejaesil)
    # Runs from Eojaesil East veranda (-14.70, +2.85) to Yejaesil West veranda (-7.15, +0.10)
    p0x, p0y = -14.70, 2.85
    p1x, p1y = -7.15, 0.10
    ang_bk = math.atan2(p1y - p0y, p1x - p0x)
    L_bk = math.hypot(p1x - p0x, p1y - p0y)
    ca, sa = math.cos(ang_bk), math.sin(ang_bk)

    def bk_pt(u, v):
        return (p0x + u * ca - v * sa, p0y + u * sa + v * ca)

    # 3 stepped tiers (each 2 bays = 6 bays total, stepping down in floor & roof from West to East per GP7375!)
    tiers = [
        (0.00, L_bk * 0.34, 3.35, 5.75, 6.72),   # West tier meeting Eojaesil (highest!)
        (L_bk * 0.33, L_bk * 0.67, 2.45, 4.90, 5.88),  # Middle tier stepping down
        (L_bk * 0.66, L_bk * 1.00, 1.48, 4.02, 4.98),  # East tier meeting Yejaesil veranda
    ]
    for (ua, ub, z_fl, z_ev, z_rg) in tiers:
        um = 0.5 * (ua + ub)
        seg_l = ub - ua
        mx, my = bk_pt(um, 0.0)
        # Raised timber deck floor
        b.add_oriented_box(mx, my, z_fl - 0.11, seg_l + 0.08, 2.50, 0.22, ang_bk, "wood_door", 1.2)
        # North & South open lattice balustrades (GP7375!)
        for sv in (-1.18, 1.18):
            rx, ry = bk_pt(um, sv)
            b.add_oriented_box(rx, ry, z_fl + 0.54, seg_l, 0.10, 0.10, ang_bk, "wood_crimson", 1.0)
            b.add_oriented_box(rx, ry, z_fl + 0.28, seg_l, 0.08, 0.06, ang_bk, "wood_crimson", 1.0)
            for mf in (-0.35, -0.12, 0.12, 0.35):
                px, py = bk_pt(um + mf * seg_l, sv)
                b.add_oriented_box(px, py, z_fl + 0.26, 0.07, 0.07, 0.50, ang_bk, "wood_crimson", 0.8)
        # Dancheong architrave & stepped Matbae giwa roof
        b.add_oriented_box(mx, my, z_ev - 0.14, seg_l + 0.10, 2.68, 0.26, ang_bk, "dancheong_green", 1.2)
        _r2c_oriented_matbae_roof(b, mx, my, seg_l * 0.5 + 0.24, 2.15, ang_bk, z_ev + 0.02, z_rg)

    # 6 pairs of tall square granite piers (주초석 12덩이) + 12 square wooden columns (기둥 12개, Uigwe L5923 & GP7375!)
    for pi in range(6):
        u = 0.22 + (L_bk - 0.44) * (pi / 5.0)
        ti = 0 if pi < 2 else (1 if pi < 4 else 2)
        z_fl, z_ev = tiers[ti][2], tiers[ti][3]
        for sv in (-1.05, 1.05):
            px, py = bk_pt(u, sv)
            z25, z16 = dem_fn(px, py)
            b.add_oriented_box(px, py, 0.5 * (min(z25, z16) - 1.20 + z_fl - 0.22), 0.46, 0.46, (z_fl - 0.22) - (min(z25, z16) - 1.20), ang_bk, "granite", 1.2)
            b.add_oriented_box(px, py, 0.5 * (z_fl + z_ev - 0.26), 0.24, 0.24, (z_ev - 0.26) - z_fl, ang_bk, "wood_crimson", 1.0)

    # 3. North & South Jaesil Courtyard Walls (1916 plan Panel B — open on East toward Jeongmun/Donghaenggak!)
    # North perimeter wall continuing from annex_n1 (-5.17, 20.49) to moved Donghaenggak west face EG(-47.00, 52.20) -> N2(22.82, 1.43)
    _r2c_terrain_wall(b, -5.17, 20.49, 8.55, 18.40, dem_fn, wall_h=2.05, thick=0.50, n_seg=3)
    _r2c_terrain_wall(b, 8.55, 18.40, 14.20, 4.50, dem_fn, wall_h=2.05, thick=0.50, n_seg=3)
    _r2c_terrain_wall(b, 14.20, 4.50, 22.82, 1.43, dem_fn, wall_h=2.05, thick=0.50, n_seg=2)
    # South Jaesil partition wall from main_NE_corner (-13.53, -20.04) to moved North Jegwanbang west face EG(-47.00, 23.09) -> N2(15.36, -26.71)
    _r2c_terrain_wall(b, -13.53, -20.04, -2.50, -22.58, dem_fn, wall_h=2.00, thick=0.48, n_seg=2)
    _r2c_terrain_wall(b, -0.30, -23.09, 15.36, -26.71, dem_fn, wall_h=2.00, thick=0.48, n_seg=4)
    # South gate (예재실 남쪽 각문 1) at (-1.40, -22.84)
    zsg25, zsg16 = dem_fn(-1.40, -22.84)
    zsg_pl = max(zsg25, zsg16) + 0.15
    ang_sw = math.atan2(-26.71 - (-20.04), 15.36 - (-13.53))
    b.add_oriented_box(-1.40, -22.84, zsg_pl - 0.55, 2.30, 0.72, 1.40, ang_sw, "granite", 1.2)
    b.add_oriented_box(-1.40, -22.84, zsg_pl + 1.15, 2.00, 0.22, 2.25, ang_sw, "wood_door", 1.0)
    _r2c_oriented_matbae_roof(b, -1.40, -22.84, 1.35, 0.95, ang_sw, zsg_pl + 2.32, zsg_pl + 3.22)

    # 4. Ceremonial Stone Walkway (예재실 어로 8칸 — GP7373 leading East to moved Jeongmun EG(-47.30, 29.77) -> N2(16.78, -20.17)!)
    walk_pts = [(-10.5, -13.5), (0.0, -16.8), (16.78, -20.17)]
    for i in range(len(walk_pts) - 1):
        xa, ya = walk_pts[i]
        xb, yb = walk_pts[i + 1]
        mx, my = 0.5 * (xa + xb), 0.5 * (ya + yb)
        wl = math.hypot(xb - xa, yb - ya)
        wa = math.atan2(yb - ya, xb - xa)
        zw25, zw16 = dem_fn(mx, my)
        ztop = max(zw25, zw16) + 0.06
        zbot = min(zw25, zw16) - 0.65
        b.add_oriented_box(mx, my, 0.5 * (zbot + ztop), wl, 1.75, ztop - zbot, wa, "granite", 1.3)
    # Branch North from walkway to Yejaesil central front stair
    zb25, zb16 = dem_fn(0.0, -10.5)
    b.add_box(-1.05, 1.05, -16.5, -5.35, min(zb25, zb16) - 0.65, max(zb25, zb16) + 0.06, "granite", 1.2)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(14.0, -22.0, 9.0), cam_target=(-2.0, 0.0, 3.5), lens=34.0)
    return save_export_render("yonghuijeon_annex_n2", root, [obj], render_name=None)


def build_yonghuijeon_guard_ne():
    """
    Yeongcheoso (영희전 영처소 ㄷ/ㄱ자 19칸 = 동남본채 12칸 팔작 + 북서연결채 4칸 맞배 + 서측돌출채 3칸 맞배, GP7377!)
    + Yeongcheoso Toilet (영처소 측간 1칸, Uigwe & 1916/1924 plans)
    + Stepped fieldstone-and-mortar compound walls (잡석 담장 + 남쪽 각문 2, GP7377 & 1916 plan Panel C).
      Center in buildings.json = [131.50, -292.50], rotationY = +0.10 rad (+5.73 deg).
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Yeonghuijeon_Yeongcheoso")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("Yeongcheoso_Root", None)
    col_root.objects.link(root)

    dem_fn = _r2c_dem_sampler(131.50, -292.50, 0.10)
    b = ArchMeshBuilder("Yeonghuijeon_04_Yeongcheoso", mats)

    # 1. East-South Main Wing (4×3=12칸, Paljak roof long_axis="X" showing West Hapgak triangle per GP7377 right!)
    zm25, zm16 = dem_fn(1.2, -2.0)
    zm_bot = min(zm25, zm16) - 1.60
    zm_pl = max(zm25, zm16) + 0.45
    zm_eave = zm_pl + 3.05
    b.add_box(-4.60, 7.10, -5.90, 1.80, zm_bot, zm_pl, "granite", 1.5)
    m_xs = [-4.30 + i * (11.10 / 4.0) for i in range(5)]
    for cx in m_xs:
        for cy in (-5.60, 1.50):
            b.add_box(cx - 0.13, cx + 0.13, cy - 0.13, cy + 0.13, zm_pl, zm_eave - 0.16, "wood_crimson", 1.0)
    b.add_box(-4.15, 6.65, -5.35, 1.35, zm_pl, zm_eave - 0.18, "hanok_plaster", 1.5)
    for bi in range(4):
        xa, xb = m_xs[bi] + 0.34, m_xs[bi + 1] - 0.34
        b.add_box(xa, xb, -5.51, -5.35, zm_pl + 0.50, zm_eave - 0.48, "white_plaster", 1.0)
    b.add_box(-4.55, 7.05, -5.85, 1.75, zm_eave - 0.16, zm_eave + 0.12, "dancheong_green", 1.2)
    add_clean_paljak_giwa_roof(
        b, -4.55, 7.05, -5.85, 1.75,
        z_eave=zm_eave + 0.14, z_ridge=zm_eave + 2.30,
        overhang=1.05, long_axis="X", add_ribs=True,
    )

    # 2. North-Center Connecting Wing (E-W 4칸, lower Matbae roof long_axis="X", GP7377 center!)
    zn25, zn16 = dem_fn(-8.5, 4.3)
    zn_bot = min(zn25, zn16) - 1.60
    zn_pl = max(zn25, zn16) + 0.42
    zn_eave = zn_pl + 2.65
    b.add_box(-15.90, -0.80, 1.85, 6.85, zn_bot, zn_pl, "granite", 1.5)
    nw_xs = [-15.60 + i * (14.40 / 4.0) for i in range(5)]
    for cx in nw_xs:
        for cy in (2.10, 6.60):
            b.add_box(cx - 0.12, cx + 0.12, cy - 0.12, cy + 0.12, zn_pl, zn_eave - 0.14, "wood_crimson", 1.0)
    b.add_box(-15.45, -1.05, 2.30, 6.40, zn_pl, zn_eave - 0.16, "hanok_plaster", 1.5)
    for bi in range(4):
        xa, xb = nw_xs[bi] + 0.40, nw_xs[bi + 1] - 0.40
        b.add_box(xa, xb, 2.14, 2.30, zn_pl + 0.45, zn_eave - 0.42, "white_plaster", 1.0)
    b.add_box(-15.80, -0.90, 1.92, 6.78, zn_eave - 0.14, zn_eave + 0.10, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, -15.80, -0.90, 1.92, 6.78,
        z_eave=zn_eave + 0.12, z_ridge=zn_eave + 1.58,
        overhang_slope=0.82, overhang_gable=0.30,
        long_axis="X", add_ribs=True, add_pungpan=False, add_chimi=False,
    )

    # 3. West Projecting Wing (N-S 3칸, Matbae roof long_axis="Y" + stone-mortar South gable wall per GP7377 left!)
    zw25, zw16 = dem_fn(-13.6, -1.2)
    zw_bot = min(zw25, zw16) - 1.60
    zw_pl = max(zw25, zw16) + 0.42
    zw_eave = zw_pl + 2.58
    b.add_box(-15.90, -11.35, -4.30, 1.82, zw_bot, zw_pl, "granite", 1.5)
    b.add_box(-15.65, -11.60, -4.05, 1.65, zw_pl, zw_eave - 0.16, "hanok_plaster", 1.4)
    # Prominent fieldstone-and-mortar South gable end wall (GP7377 left foreground!)
    b.add_box(-15.75, -11.50, -4.22, -4.06, zw_pl, zw_eave - 0.14, "granite_dark", 1.2)
    # East courtyard doors/windows on West projecting wing
    for by in (-2.9, -0.4):
        b.add_box(-11.60, -11.44, by - 0.75, by + 0.75, zw_pl + 0.42, zw_eave - 0.44, "wood_door", 1.0)
    b.add_box(-15.80, -11.45, -4.20, 1.75, zw_eave - 0.14, zw_eave + 0.10, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, -15.80, -11.45, -4.20, 1.75,
        z_eave=zw_eave + 0.12, z_ridge=zw_eave + 1.48,
        overhang_slope=0.75, overhang_gable=0.30,
        long_axis="Y", add_ribs=True, add_pungpan=False, add_chimi=False,
    )

    # 4. Yeongcheoso Toilet (영처소 측간 1칸, Uigwe & 1916/1924 plans at [-7.0..-4.2, +8.8..+11.2])
    zt25, zt16 = dem_fn(-5.6, 10.0)
    zt_pl = max(zt25, zt16) + 0.30
    b.add_box(-7.0, -4.2, 8.8, 11.2, min(zt25, zt16) - 1.40, zt_pl, "granite", 1.3)
    b.add_box(-6.85, -4.35, 8.95, 11.05, zt_pl, zt_pl + 2.05, "hanok_plaster", 1.2)
    add_matbae_giwa_roof(
        b, -6.95, -4.25, 8.85, 11.15,
        z_eave=zt_pl + 2.08, z_ridge=zt_pl + 2.95,
        overhang_slope=0.45, overhang_gable=0.22,
        long_axis="X", add_ribs=False, add_pungpan=False, add_chimi=False,
    )

    # 5. Stepped Compound Fieldstone-Mortar Walls (GP7377 foreground!) & South Gates (영처소 남쪽 각문 2)
    # South wall with 2 gate openings (x=-8.2..-6.4 and x=6.2..8.0) and stepped height (lower West, higher East per GP7377!)
    _r2c_terrain_wall(b, -13.0, -14.2, -8.2, -14.2, dem_fn, wall_h=1.80, thick=0.50, n_seg=1)
    _r2c_terrain_wall(b, -6.4, -14.2, 0.5, -14.2, dem_fn, wall_h=1.85, thick=0.50, n_seg=2)
    _r2c_terrain_wall(b, 0.5, -14.2, 6.2, -14.2, dem_fn, wall_h=2.12, thick=0.50, n_seg=1)
    _r2c_terrain_wall(b, 8.0, -14.2, 14.2, -14.2, dem_fn, wall_h=2.15, thick=0.50, n_seg=1)
    for gx in (-7.3, 7.1):
        zg25, zg16 = dem_fn(gx, -14.2)
        zg_pl = max(zg25, zg16) + 0.14
        b.add_box(gx - 0.90, gx + 0.90, -14.55, -13.85, min(zg25, zg16) - 1.20, zg_pl, "granite", 1.2)
        b.add_box(gx - 0.78, gx + 0.78, -14.30, -14.10, zg_pl, zg_pl + 2.15, "wood_door", 1.0)
        add_matbae_giwa_roof(b, gx - 0.95, gx + 0.95, -14.60, -13.80, zg_pl + 2.25, zg_pl + 3.08, overhang_slope=0.48, overhang_gable=0.22, long_axis="X", add_ribs=False, add_pungpan=False)
    # West wall running up toward SW corner of West wing (leaving small entry doorway gap at y=-5.4..-4.3 per GP7377!)
    _r2c_terrain_wall(b, -13.0, -14.2, -13.0, -5.4, dem_fn, wall_h=1.80, thick=0.50, n_seg=2)
    # East outer palace wall continuing seamlessly north from east_gate wall end + North perimeter wall (Panel C)
    _r2c_terrain_wall(b, 14.2, -14.2, 14.2, 18.5, dem_fn, wall_h=2.20, thick=0.56, n_seg=5)
    _r2c_terrain_wall(b, -15.0, 18.5, 14.2, 18.5, dem_fn, wall_h=2.10, thick=0.54, n_seg=4)

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(18.0, -24.0, 10.0), cam_target=(0.0, 0.0, 3.0), lens=34.0)
    return save_export_render("yonghuijeon_guard_ne", root, [obj], render_name=None)


def build_yonghuijeon_guard_s():
    """
    Jeggigo (제기고 2칸) · Hyangdaecheong (향대청 8칸 팔작) · Jeongamcheong (전감청 3칸) · Toilet (측간 1칸)
    · Jeonsacheong (전사청 29칸 = 서채 사선익 + 동채 ㄱ자 본채 + 제정 祭井), yonghuijeon_guard_s.
      Center in buildings.json = [99.00, -212.00], rotationY = +0.1606 rad (+9.20 deg).
      NOTE: yonghuijeon_main South Wing (남행각, R2A) East eave ends at guard_s local x = -12.72m.
      All guard_s structures stay strictly at x >= -11.50m (>= 1.22m clearance -> 0.00m overlap!).
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Yeonghuijeon_SouthAnnexes")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("SouthAnnexes_Root", None)
    col_root.objects.link(root)

    dem_fn = _r2c_dem_sampler(99.00, -212.00, 0.1606)
    b = ArchMeshBuilder("Yeonghuijeon_05_SouthAnnexes", mats)

    # 1. Jeggigo (제기고 2칸 = 2×1칸, 1916 plan Panel D: x in [-11.4 .. -7.6], y in [+2.4 .. +8.4], Uigwe 기둥 6·판벽판)
    z1_25, z1_16 = dem_fn(-9.5, 5.4)
    z1_bot = min(z1_25, z1_16) - 1.60
    z1_pl = max(z1_25, z1_16) + 0.42
    z1_eave = z1_pl + 2.55
    b.add_box(-11.45, -7.55, 2.35, 8.45, z1_bot, z1_pl, "granite", 1.4)
    for cy in (2.60, 5.40, 8.20):
        for cx in (-11.20, -7.80):
            b.add_box(cx - 0.11, cx + 0.11, cy - 0.11, cy + 0.11, z1_pl, z1_eave - 0.14, "wood_crimson", 1.0)
    b.add_box(-11.05, -7.95, 2.65, 8.15, z1_pl, z1_eave - 0.16, "hanok_plaster", 1.4)
    # East timber plank doors (판벽판/문)
    for by in (4.0, 6.8):
        b.add_box(-7.95, -7.79, by - 0.72, by + 0.72, z1_pl + 0.25, z1_eave - 0.42, "wood_door", 1.0)
    b.add_box(-11.35, -7.65, 2.45, 8.35, z1_eave - 0.14, z1_eave + 0.10, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, -11.35, -7.65, 2.45, 8.35,
        z_eave=z1_eave + 0.12, z_ridge=z1_eave + 1.42,
        overhang_slope=0.68, overhang_gable=0.26,
        long_axis="Y", add_ribs=True, add_pungpan=False, add_chimi=False,
    )

    # 2. Hyangdaecheong (향대청 8칸 = 4×2칸, Paljak roof long_axis="X", Panel D x in [-5.8 .. +4.8], y in [+3.8 .. +10.0])
    z2_25, z2_16 = dem_fn(-0.5, 6.9)
    z2_bot = min(z2_25, z2_16) - 1.70
    z2_pl = max(z2_25, z2_16) + 0.52
    z2_eave = z2_pl + 2.98
    b.add_box(-5.90, 4.85, 3.70, 10.10, z2_bot, z2_pl, "granite", 1.5)
    hd_xs = [-5.55 + i * (10.05 / 4.0) for i in range(5)]
    for cx in hd_xs:
        for cy in (4.05, 9.75):
            b.add_box(cx - 0.13, cx + 0.13, cy - 0.13, cy + 0.13, z2_pl, z2_eave - 0.16, "wood_crimson", 1.0)
    b.add_box(-5.40, 4.40, 4.25, 9.45, z2_pl, z2_eave - 0.18, "hanok_plaster", 1.5)
    # North & South veranda windows/plank doors (Uigwe 판문감·퇴칸 마루판)
    for bi in range(4):
        xa, xb = hd_xs[bi] + 0.30, hd_xs[bi + 1] - 0.30
        b.add_box(xa, xb, 9.45, 9.61, z2_pl + 0.45, z2_eave - 0.45, "white_plaster", 1.0)
        b.add_box(xa, xb, 4.09, 4.25, z2_pl + 0.45, z2_eave - 0.45, "white_plaster", 1.0)
    b.add_box(-5.80, 4.78, 3.80, 10.00, z2_eave - 0.16, z2_eave + 0.12, "dancheong_green", 1.2)
    add_clean_paljak_giwa_roof(
        b, -5.80, 4.78, 3.80, 10.00,
        z_eave=z2_eave + 0.14, z_ridge=z2_eave + 2.28,
        overhang=1.05, long_axis="X", add_ribs=True,
    )

    # 3. Jeongamcheong (전감청 3칸 = 3×1칸, Panel D x in [+4.95 .. +10.25], y in [+5.0 .. +9.2], Matbae roof)
    z3_25, z3_16 = dem_fn(7.6, 7.1)
    z3_bot = min(z3_25, z3_16) - 1.70
    z3_pl = max(z3_25, z3_16) + 0.44
    z3_eave = z3_pl + 2.52
    b.add_box(4.95, 10.25, 4.95, 9.25, z3_bot, z3_pl, "granite", 1.4)
    jg_xs = [5.15 + i * (4.90 / 3.0) for i in range(4)]
    for cx in jg_xs:
        for cy in (5.20, 9.00):
            b.add_box(cx - 0.11, cx + 0.11, cy - 0.11, cy + 0.11, z3_pl, z3_eave - 0.14, "wood_crimson", 1.0)
    b.add_box(5.30, 9.90, 5.40, 8.80, z3_pl, z3_eave - 0.16, "hanok_plaster", 1.4)
    for bi in range(3):
        xa, xb = jg_xs[bi] + 0.24, jg_xs[bi + 1] - 0.24
        b.add_box(xa, xb, 8.80, 8.96, z3_pl + 0.40, z3_eave - 0.42, "white_plaster", 1.0)
    b.add_box(5.05, 10.15, 5.05, 9.15, z3_eave - 0.14, z3_eave + 0.10, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, 5.05, 10.15, 5.05, 9.15,
        z_eave=z3_eave + 0.12, z_ridge=z3_eave + 1.38,
        overhang_slope=0.68, overhang_gable=0.25,
        long_axis="X", add_ribs=True, add_pungpan=False, add_chimi=False,
    )

    # 4. Subokcheong / Hyangdaecheong Toilet (측간 1칸, Uigwe & Panel D at [+9.0..+11.2, +1.2..+3.4])
    zt25, zt16 = dem_fn(10.1, 2.3)
    zt_pl = max(zt25, zt16) + 0.30
    b.add_box(9.0, 11.2, 1.2, 3.4, min(zt25, zt16) - 1.40, zt_pl, "granite", 1.3)
    b.add_box(9.15, 11.05, 1.35, 3.25, zt_pl, zt_pl + 2.00, "hanok_plaster", 1.2)
    add_matbae_giwa_roof(b, 9.05, 11.15, 1.25, 3.35, zt_pl + 2.04, zt_pl + 2.86, overhang_slope=0.42, overhang_gable=0.20, long_axis="X", add_ribs=False, add_pungpan=False)

    # 5. Courtyard Enclosure Walls around Jeggigo / Hyangdaecheong / Jeongamcheong (strictly x >= -11.50!)
    _r2c_terrain_wall(b, -11.50, 1.80, 8.60, 1.80, dem_fn, wall_h=1.85, thick=0.46, n_seg=3)
    _r2c_terrain_wall(b, -11.50, 12.20, 0.40, 12.20, dem_fn, wall_h=1.85, thick=0.46, n_seg=2)
    # North wall extended east to meet moved South Jegwanbang west face EG(-47.00, -5.21) -> GS(14.37, 12.20)
    _r2c_terrain_wall(b, 2.60, 12.20, 14.37, 12.20, dem_fn, wall_h=1.85, thick=0.46, n_seg=3)
    # Hyangdaecheong North side gate (향대청 북쪽 각문 1 at x=+1.5, y=+12.2)
    zng25, zng16 = dem_fn(1.5, 12.2)
    zng_pl = max(zng25, zng16) + 0.14
    b.add_box(0.40, 2.60, 11.85, 12.55, min(zng25, zng16) - 1.20, zng_pl, "granite", 1.2)
    b.add_box(0.58, 2.42, 12.10, 12.30, zng_pl, zng_pl + 2.15, "wood_door", 1.0)
    add_matbae_giwa_roof(b, 0.35, 2.65, 11.80, 12.60, zng_pl + 2.24, zng_pl + 3.08, overhang_slope=0.48, overhang_gable=0.22, long_axis="X", add_ribs=False, add_pungpan=False)

    # 6. Jeonsacheong (전사청 29칸 = 서채 사선익 9칸 + 동채 ㄱ자 본채 20칸 + 제정 祭井, 1916 plan R2C2 corrected alignment)
    # 6a. West slanted wing (서채 9칸: target world (108.6, -190.2) -> GS(5.99, -23.06), L=19.60m × W=5.30m, ang=-1.2877 rad)
    jw_cx, jw_cy, jw_L, jw_W, ang_jw = 5.99, -23.06, 19.60, 5.30, -1.2877
    ca_jw, sa_jw = math.cos(ang_jw), math.sin(ang_jw)
    jw_dem = [v for u in (-9.6, 0.0, 9.6) for v in dem_fn(jw_cx + u * ca_jw, jw_cy + u * sa_jw)]
    zw_bot = min(jw_dem) - 1.60
    zw_pl = max(jw_dem) + 0.42
    zw_eave = zw_pl + 2.62
    b.add_oriented_box(jw_cx, jw_cy, 0.5 * (zw_bot + zw_pl), jw_L, jw_W, zw_pl - zw_bot, ang_jw, "granite", 1.5)
    # 10 pairs of exposed crimson columns = 9 bays (9칸)
    for bi in range(10):
        u_col = -9.35 + bi * (18.70 / 9.0)
        for v_col in (-2.38, 2.38):
            px = jw_cx + u_col * ca_jw - v_col * sa_jw
            py = jw_cy + u_col * sa_jw + v_col * ca_jw
            b.add_oriented_box(px, py, 0.5 * (zw_pl + zw_eave - 0.14), 0.22, 0.22, (zw_eave - 0.14) - zw_pl, ang_jw, "wood_crimson", 1.0)
    b.add_oriented_box(jw_cx, jw_cy, 0.5 * (zw_pl + zw_eave - 0.16), jw_L - 0.80, jw_W - 0.90, (zw_eave - 0.16) - zw_pl, ang_jw, "hanok_plaster", 1.5)
    # 9 courtyard-facing (East, +v) changhoji windows (clear of plaster face v=+2.20 -> window at v=+2.29, thick 0.14 -> [2.22..2.36])
    for bi in range(9):
        u_mid = -9.35 + (bi + 0.5) * (18.70 / 9.0)
        px = jw_cx + u_mid * ca_jw - 2.29 * sa_jw
        py = jw_cy + u_mid * sa_jw + 2.29 * ca_jw
        b.add_oriented_box(px, py, 0.5 * (zw_pl + 0.45 + zw_eave - 0.45), 1.42, 0.14, (zw_eave - 0.45) - (zw_pl + 0.45), ang_jw, "white_plaster", 1.0)
    b.add_oriented_box(jw_cx, jw_cy, zw_eave - 0.02, jw_L - 0.16, jw_W - 0.16, 0.24, ang_jw, "dancheong_green", 1.2)
    _r2c_oriented_matbae_roof(b, jw_cx, jw_cy, 0.5 * jw_L + 0.30, 0.5 * jw_W + 0.72, ang_jw, zw_eave + 0.12, zw_eave + 1.65)

    # 6b. East L-shaped Main Wing (동채 ㄱ자 20칸 = 동서채 5×2=10칸 + 남북채 5×2=10칸, flush outer East wall x=25.60)
    je_dem = [
        v for (lx, ly) in ((10.90, -16.70), (18.25, -16.70), (25.60, -16.70), (22.95, -18.95), (22.95, -24.30), (22.95, -29.65))
        for v in dem_fn(lx, ly)
    ]
    ze_bot = min(je_dem) - 1.60
    ze_pl = max(je_dem) + 0.45
    ze_eave = ze_pl + 2.75
    # North E-W arm (5×2=10칸): x=[10.90..25.60] (center 18.25), y=[-18.90..-14.50] (center -16.70) -> world (119.69, -198.43)
    b.add_box(10.90, 25.60, -18.90, -14.50, ze_bot, ze_pl, "granite", 1.5)
    ew_xs = [11.20 + i * (14.10 / 5.0) for i in range(6)]
    for cx in ew_xs:
        for cy in (-18.62, -14.78):
            b.add_box(cx - 0.12, cx + 0.12, cy - 0.12, cy + 0.12, ze_pl, ze_eave - 0.14, "wood_crimson", 1.0)
    b.add_box(11.30, 25.20, -18.48, -14.92, ze_pl, ze_eave - 0.16, "hanok_plaster", 1.5)
    for bi in range(3):
        bx = 0.5 * (ew_xs[bi] + ew_xs[bi + 1])
        b.add_box(bx - 0.90, bx + 0.90, -18.64, -18.50, ze_pl + 0.45, ze_eave - 0.45, "white_plaster", 1.0)
    b.add_box(11.00, 25.50, -18.80, -14.60, ze_eave - 0.14, ze_eave + 0.10, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, 11.00, 25.50, -18.80, -14.60,
        z_eave=ze_eave + 0.12, z_ridge=ze_eave + 1.72,
        overhang_slope=0.85, overhang_gable=0.34,
        long_axis="X", add_ribs=True, add_pungpan=False, add_chimi=False,
    )
    # East N-S arm (5×2=10칸): x=[20.30..25.60] (center 22.95), y=[-29.65..-18.95] (center -24.30) -> world (125.54, -191.68)
    b.add_box(20.30, 25.60, -29.65, -18.95, ze_bot, ze_pl, "granite", 1.5)
    ns_ys = [-29.35 + i * (10.10 / 5.0) for i in range(6)]
    for cy in ns_ys:
        for cx in (20.58, 25.32):
            b.add_box(cx - 0.12, cx + 0.12, cy - 0.12, cy + 0.12, ze_pl, ze_eave - 0.14, "wood_crimson", 1.0)
    b.add_box(20.72, 25.20, -29.25, -19.05, ze_pl, ze_eave - 0.16, "hanok_plaster", 1.5)
    for bi in range(5):
        by = 0.5 * (ns_ys[bi] + ns_ys[bi + 1])
        b.add_box(20.56, 20.70, by - 0.68, by + 0.68, ze_pl + 0.45, ze_eave - 0.45, "white_plaster", 1.0)
    b.add_box(20.40, 25.50, -29.55, -19.00, ze_eave - 0.14, ze_eave + 0.10, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, 20.40, 25.50, -29.55, -19.00,
        z_eave=ze_eave + 0.12, z_ridge=ze_eave + 1.62,
        overhang_slope=0.85, overhang_gable=0.30,
        long_axis="Y", add_ribs=True, add_pungpan=False, add_chimi=False,
    )

    # 6c. Sacrificial Well (제정 祭井 ○, 1916 plan well court -> world (125.60, -205.40) -> GS(25.20, -10.77))
    zjw25, zjw16 = dem_fn(25.20, -10.77)
    zjw_pl = max(zjw25, zjw16) + 0.18
    b.add_box(23.90, 26.50, -12.07, -9.47, min(zjw25, zjw16) - 1.40, zjw_pl, "granite", 1.2)
    b.add_cylinder(25.20, -10.77, zjw_pl, zjw_pl + 0.72, 0.78, 0.75, 10, "granite_dark")

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(28.0, -34.0, 14.0), cam_target=(6.0, -6.0, 3.0), lens=34.0, ground_size=140.0)
    return save_export_render("yonghuijeon_guard_s", root, [obj], render_name=None)


def build_yonghuijeon_east_gate():
    """
    Oesammun (외삼문 6칸=3×2, 맞배지붕·풍판없음·홍살, GP7355/7356/7357) + East Palace Wall (동측 궁장, GP7352/7353)
    + Sumunjangcheong (수문장청 4칸 + 측간 1칸).
      Center in buildings.json = [156.80, -239.00], rotationY = +0.1606 rad (+9.20 deg).
      NOTE: Jungsammun row is split into yonghuijeon_jungsammun.glb; outer ceremonial road (중삼문 밖 어로)
      is split into yonghuijeon_eoro_1908.glb (1908/1916 DEM) and yonghuijeon_eoro_1925.glb (1925 DEM).
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Yeonghuijeon_EastGates")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("EastGates_Root", None)
    col_root.objects.link(root)

    dem_fn = _r2c_dem_sampler(156.80, -239.00, 0.1606)
    b = ArchMeshBuilder("Yeonghuijeon_06_EastGates", mats)

    # 1. Oesammun (외삼문 6칸 = 정면 3칸 × 측면 2칸, 맞배지붕 NO pungpan, brick/stone side walls, Hongsal doors — GP7355/7356/7357!)
    z_oe_pl = 0.44
    z_oe_eave = 3.72
    b.add_box(-3.15, 3.15, -5.65, 5.65, -1.80, z_oe_pl, "granite", 1.5)
    # Dressed approach threshold stones (East & West)
    b.add_box(3.15, 3.85, -5.20, 5.20, -1.20, 0.22, "granite_dark", 1.3)
    b.add_box(-3.85, -3.15, -5.20, 5.20, -1.20, 0.22, "granite_dark", 1.3)
    col_ys_oe = [-5.00, -1.72, 1.72, 5.00]
    col_xs_oe = [-2.35, 0.0, 2.35]
    for cx in col_xs_oe:
        for cy in col_ys_oe:
            b.add_box(cx - 0.26, cx + 0.26, cy - 0.26, cy + 0.26, z_oe_pl, z_oe_pl + 0.24, "granite_dark", 0.9)
            b.add_cylinder(cx, cy, z_oe_pl + 0.24, z_oe_eave - 0.16, 0.20, 0.18, 12, "wood_crimson", smooth=True)
    # 3 pairs of solid wooden plank doors (판문) + upper vertical Hongsal lattice spindles (GP7355!)
    for (ya, yb) in ((-4.76, -1.96), (-1.48, 1.48), (1.96, 4.76)):
        b.add_box(-0.12, 0.12, ya, yb, z_oe_pl + 0.04, 2.52, "wood_door", 1.1)
        b.add_box(-0.14, 0.14, ya, yb, 2.52, 2.68, "wood_crimson", 0.9)
        b.add_box(-0.14, 0.14, ya, yb, z_oe_eave - 0.34, z_oe_eave - 0.18, "wood_crimson", 0.9)
        n_sp = max(7, int((yb - ya) / 0.24))
        for si in range(n_sp):
            sy = ya + 0.14 + (yb - ya - 0.28) * (si / max(1, n_sp - 1))
            b.add_box(-0.04, 0.04, sy - 0.03, sy + 0.03, 2.68, z_oe_eave - 0.34, "wood_crimson", 0.6)
    # North & South masonry/stone-brick gable side walls (GP7356/7357!)
    for end_s in (-1, 1):
        wy = end_s * 5.00
        b.add_box(-2.35, 2.35, wy - 0.24, wy + 0.24, z_oe_pl, z_oe_eave - 0.18, "granite_dark", 1.3)
    # Architrave & Matbae roof (NO pungpan — verified in GP7355/7356/7357!)
    b.add_box(-2.65, 2.65, -5.35, 5.35, z_oe_eave - 0.16, z_oe_eave + 0.14, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, -2.65, 2.65, -5.35, 5.35,
        z_eave=z_oe_eave + 0.16, z_ridge=6.18,
        overhang_slope=1.22, overhang_gable=0.52,
        long_axis="Y", add_ribs=True, add_pungpan=False, add_chimi=True,
    )

    # 2. East Outer Stone Palace Wall (동측 궁장 돌담 — 1916 plan trace + GP7352/7353 step-in at Yeongcheoso SE!)
    _r2c_terrain_wall(b, 0.0, 5.50, 3.20, 34.50, dem_fn, wall_h=2.25, thick=0.58, n_seg=5)
    _r2c_terrain_wall(b, 3.20, 34.50, -5.20, 36.20, dem_fn, wall_h=2.25, thick=0.58, n_seg=2)
    _r2c_terrain_wall(b, -5.20, 36.20, -4.40, 41.20, dem_fn, wall_h=2.25, thick=0.58, n_seg=1)
    _r2c_terrain_wall(b, 0.0, -5.50, -2.80, -31.50, dem_fn, wall_h=2.15, thick=0.58, n_seg=4)

    # 3. Sumunjangcheong (수문장청 4칸 = 4×1칸, 맞배지붕, Uigwe 기둥6·박공2 & 1916 plan Panel A) + Toilet (측간 1칸)
    #    (중삼문 밖 어로는 yonghuijeon_eoro_1908.glb / yonghuijeon_eoro_1925.glb 로 분리)
    zs25, zs16 = dem_fn(-12.0, -15.5)
    zs_bot = min(zs25, zs16) - 1.50
    zs_pl = max(zs25, zs16) + 0.36
    zs_eave = zs_pl + 2.55
    b.add_box(-16.6, -7.4, -17.6, -13.4, zs_bot, zs_pl, "granite", 1.5)
    sm_xs = [-16.3, -14.15, -12.0, -9.85, -7.7]
    for cx in sm_xs:
        for cy in (-17.3, -13.7):
            b.add_box(cx - 0.12, cx + 0.12, cy - 0.12, cy + 0.12, zs_pl, zs_eave - 0.14, "wood_crimson", 1.0)
    b.add_box(-16.1, -7.9, -17.1, -13.9, zs_pl, zs_eave - 0.16, "hanok_plaster", 1.4)
    for bi in range(4):
        xa, xb = sm_xs[bi] + 0.32, sm_xs[bi + 1] - 0.32
        b.add_box(xa, xb, -13.90, -13.74, zs_pl + 0.45, zs_eave - 0.45, "white_plaster", 1.0)
    b.add_box(-16.5, -7.5, -17.5, -13.5, zs_eave - 0.14, zs_eave + 0.10, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, -16.5, -7.5, -17.5, -13.5,
        z_eave=zs_eave + 0.12, z_ridge=zs_eave + 1.50,
        overhang_slope=0.78, overhang_gable=0.30,
        long_axis="X", add_ribs=True, add_pungpan=False, add_chimi=False,
    )
    # Sumunjangcheong Toilet (측간 1칸, Uigwe & 1916 plan at [-4.5..-2.1, -22.5..-20.1])
    zt25, zt16 = dem_fn(-3.3, -21.3)
    zt_pl = max(zt25, zt16) + 0.28
    b.add_box(-4.5, -2.1, -22.5, -20.1, min(zt25, zt16) - 1.30, zt_pl, "granite", 1.3)
    b.add_box(-4.35, -2.25, -22.35, -20.25, zt_pl, zt_pl + 2.05, "hanok_plaster", 1.2)
    add_matbae_giwa_roof(
        b, -4.45, -2.15, -22.45, -20.15,
        z_eave=zt_pl + 2.08, z_ridge=zt_pl + 2.92,
        overhang_slope=0.45, overhang_gable=0.22,
        long_axis="Y", add_ribs=False, add_pungpan=False, add_chimi=False,
    )

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(22.0, -24.0, 10.0), cam_target=(-8.0, 0.0, 3.5), lens=34.0, ground_size=180.0)
    return save_export_render("yonghuijeon_east_gate", root, [obj], render_name=None)


def build_yonghuijeon_jungsammun():
    """
    Jungsammun Row (중삼문·남북 제관방·제관방과 동행각 사이 문·동행각, yonghuijeon_jungsammun.glb):
      - Origin: Jungsammun center [111.90, -236.00], rotationY = +0.1606 rad (+9.20 deg), z=0 = DEM at (111.90, -236.00).
      - Jungsammun (중삼문 6칸=3×2, 양옆 행각보다 지붕이 높은 솟을대문, 2단 세로 살창 7·8·7살, 양면 돌출 X가새 각재, GP7359/7360):
          plinth z_pl=+0.15m (exposed +0.11..+0.17m in 1925, +0.02..+0.26m in 1908/1916; skirt down to -1.50m).
      - South Jegwanbang (남 제관방 4칸, y=[-14.27..-4.85], z_pl=+0.12m, ridge 2.26m below Jungsammun).
      - North Jegwanbang (북 제관방 8칸, y=[+4.85..+24.05], z_pl=+0.28m, ridge 2.10m below Jungsammun).
      - Jaesil Jeongmun (제관방과 동행각 사이 문 2칸 솟을대문, y=[+24.05..+29.15], z_pl=+0.32m, GP7367/7368/7369).
      - Donghaenggak (동행각 8칸, y=[+29.15..+48.95], z_pl=+0.32m, GP7367/7369).
    """
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("Yeonghuijeon_Jungsammun")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("Jungsammun_Root", None)
    root.empty_display_type = "ARROWS"
    col_root.objects.link(root)

    b = ArchMeshBuilder("Yeonghuijeon_07_JungsammunRow", mats)
    lx_row = 0.0
    ly_js = 0.0
    z_skirt_bot = -1.50  # >1.25m below lowest ground (-0.237m) across 1908/1916/1925

    def add_x_batten_prism(cx_off, y_a, z_a, y_b, z_b, half_w, half_t, mat_key):
        """Protruding rectangular diagonal timber batten (각재) on East or West door face."""
        dy, dz = y_b - y_a, z_b - z_a
        L = math.hypot(dy, dz)
        if L < 1e-4:
            return
        ny, nz = -dz / L * half_w, dy / L * half_w
        pts = [
            (y_a - ny, z_a - nz),
            (y_b - ny, z_b - nz),
            (y_b + ny, z_b + nz),
            (y_a + ny, z_a + nz),
        ]
        b.add_prism_yz(pts, cx_off - half_t, cx_off + half_t, mat_key, tile_m=1.0)

    # 1. Jungsammun (x in [-2.80 .. +2.80], y in [-4.85 .. +4.85])
    #    Modeled after Sinmun (hamchunmun) roof slope (~31.2 deg) & GP7359/7360; plinth z_pl=+0.15m (+0.11..+0.17m in 1925)
    zj_pl = 0.15
    zj_eave = zj_pl + 3.45  # 3.60m (roof eave 3.74m, center ridge top 6.50m)
    b.add_box(lx_row - 2.80, lx_row + 2.80, ly_js - 4.85, ly_js + 4.85, z_skirt_bot, zj_pl, "granite", 1.5)
    js_ys = [ly_js - 4.50, ly_js - 1.55, ly_js + 1.55, ly_js + 4.50]
    js_xs = [lx_row - 2.30, lx_row, lx_row + 2.30]
    for cx in js_xs:
        for cy in js_ys:
            b.add_box(cx - 0.22, cx + 0.22, cy - 0.22, cy + 0.22, zj_pl, zj_pl + 0.20, "granite_dark", 0.8)
            b.add_cylinder(cx, cy, zj_pl + 0.20, zj_eave - 0.16, 0.18, 0.16, 10, "wood_crimson", smooth=True)
    # 3 pairs of double wooden doors with prominent protruding rectangular X-brace battens (0.080m wide, 0.04m proud on E & W)
    # and upper 2-tier open vertical salchang (GP7360 & GP7359: 7 / 8 / 7 slats per leaf)
    z_d0 = zj_pl + 0.08
    z_d1 = zj_eave - 0.30
    door_specs = (
        (ly_js - 4.28, ly_js - 1.78, 7),  # South bay (우측 칸 in GP7360)
        (ly_js - 1.32, ly_js + 1.32, 8),  # Center bay (어간, 9 slits -> 8 slats/leaf)
        (ly_js + 1.78, ly_js + 4.28, 7),  # North bay (좌측 칸 in GP7360, 8 slits -> 7 slats/leaf)
    )
    for (ya, yb, n_slats) in door_specs:
        ym = 0.5 * (ya + yb)
        b.add_box(lx_row - 0.11, lx_row + 0.11, ya, yb, zj_pl, z_d0, "wood_crimson", 0.9)
        b.add_box(lx_row - 0.12, lx_row + 0.12, ya, yb, z_d1, zj_eave - 0.16, "wood_crimson", 0.9)
        for st_y in (ya + 0.045, ym - 0.045, ym + 0.045, yb - 0.045):
            b.add_box(lx_row - 0.075, lx_row + 0.075, st_y - 0.045, st_y + 0.045, z_d0, z_d1, "wood_crimson", 0.9)
        for (la, lb) in ((ya + 0.09, ym - 0.09), (ym + 0.09, yb - 0.09)):
            for (ra, rb) in (
                (z_d0, z_d0 + 0.10),
                (z_d0 + 1.64, z_d0 + 1.74),
                (z_d0 + 1.96, z_d0 + 2.06),
                (z_d0 + 2.39, z_d0 + 2.51),
                (z_d1 - 0.08, z_d1),
            ):
                b.add_box(lx_row - 0.075, lx_row + 0.075, la, lb, ra, rb, "wood_crimson", 0.9)
            # Recessed solid lower plank panel (thickness +/-0.035)
            b.add_box(lx_row - 0.035, lx_row + 0.035, la, lb, z_d0 + 0.10, z_d0 + 1.64, "wood_door", 1.1)
            # Prominent rectangular timber X-brace battens (0.080m wide = 6.5% of leaf width, 0.040m proud on E & W faces!)
            for sx_off in (-0.056, 0.056):
                add_x_batten_prism(lx_row + sx_off, la + 0.03, z_d0 + 0.13, lb - 0.03, z_d0 + 1.61, 0.040, 0.020, "wood_crimson")
                add_x_batten_prism(lx_row + sx_off, lb - 0.03, z_d0 + 0.13, la + 0.03, z_d0 + 1.61, 0.040, 0.020, "wood_crimson")
            # Narrow middle solid wood band strictly inside rails/stiles
            b.add_box(lx_row - 0.035, lx_row + 0.035, la, lb, z_d0 + 1.74, z_d0 + 1.96, "wood_door", 1.1)
            # 2-tier open vertical salchang slats (lower 0.33m, upper 0.48m, open slits between slats)
            for si in range(1, n_slats + 1):
                sy = la + (lb - la) * (si / (n_slats + 1.0))
                b.add_box(lx_row - 0.028, lx_row + 0.028, sy - 0.020, sy + 0.020, z_d0 + 2.06, z_d0 + 2.39, "wood_crimson", 0.8)
                b.add_box(lx_row - 0.028, lx_row + 0.028, sy - 0.020, sy + 0.020, z_d0 + 2.51, z_d1 - 0.08, "wood_crimson", 0.8)
    for end_s in (-1, 1):
        wy = ly_js + end_s * 4.52
        b.add_box(lx_row - 2.20, lx_row + 2.20, wy - 0.16, wy + 0.16, zj_pl, zj_eave - 0.16, "hanok_plaster", 1.3)
    b.add_box(lx_row - 2.60, lx_row + 2.60, ly_js - 4.75, ly_js + 4.75, zj_eave - 0.16, zj_eave + 0.14, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, lx_row - 2.60, lx_row + 2.60, ly_js - 4.75, ly_js + 4.75,
        z_eave=zj_eave + 0.14, z_ridge=zj_eave + 2.33,
        overhang_slope=1.02, overhang_gable=0.34,
        long_axis="Y", add_ribs=True, add_pungpan=False, add_chimi=True,
    )

    # 2. South Jegwanbang (남 제관방 4칸, y in [-14.27 .. -4.85], z_pl=+0.12m, ridge center 4.24m -> 2.26m below Jungsammun)
    zjs_pl = 0.12
    s_cols = [-14.27 + i * (9.42 / 4.0) for i in range(5)]
    _r2c_corridor_wing(
        b, x_w=lx_row - 2.20, x_e=lx_row + 2.20, y_cols=s_cols,
        z_bot=z_skirt_bot, z_plinth=zjs_pl,
        z_eave=zjs_pl + 2.38, z_ridge=zjs_pl + 3.55,
    )

    # 3. North Jegwanbang (북 제관방 8칸, y in [+4.85 .. +24.05], z_pl=+0.28m, ridge center 4.40m -> 2.10m below Jungsammun)
    zjn_pl = 0.28
    n_cols = [4.85 + i * (19.20 / 8.0) for i in range(9)]
    _r2c_corridor_wing(
        b, x_w=lx_row - 2.20, x_e=lx_row + 2.20, y_cols=n_cols,
        z_bot=z_skirt_bot, z_plinth=zjn_pl,
        z_eave=zjn_pl + 2.38, z_ridge=zjn_pl + 3.55,
    )

    # 4. Jaesil Jeongmun (제관방과 동행각 사이 문 2칸 솟을대문, y in [+24.05 .. +29.15], z_pl=+0.32m, continuous with N Jegwanbang)
    zjm_pl = 0.32
    zjm_eave = zjm_pl + 3.42
    b.add_box(lx_row - 2.50, lx_row + 2.50, 24.05, 27.05, z_skirt_bot, zjm_pl, "granite", 1.4)
    for cx in (lx_row - 2.00, lx_row, lx_row + 2.00):
        for cy in (24.25, 26.85):
            b.add_box(cx - 0.16, cx + 0.16, cy - 0.16, cy + 0.16, zjm_pl, zjm_pl + 0.18, "granite_dark", 0.8)
            b.add_box(cx - 0.12, cx + 0.12, cy - 0.12, cy + 0.12, zjm_pl + 0.18, zjm_eave - 0.16, "wood_crimson", 1.0)
    b.add_box(lx_row - 0.12, lx_row + 0.12, 24.42, 26.68, zjm_pl + 0.04, zjm_eave - 0.38, "wood_door", 1.1)
    b.add_box(lx_row - 0.14, lx_row + 0.14, 24.30, 26.80, zjm_eave - 0.38, zjm_eave - 0.16, "wood_crimson", 0.9)
    b.add_box(lx_row - 2.30, lx_row + 2.30, 24.10, 27.00, zjm_eave - 0.16, zjm_eave + 0.12, "dancheong_green", 1.2)
    add_matbae_giwa_roof(
        b, lx_row - 2.30, lx_row + 2.30, 24.10, 27.00,
        z_eave=zjm_eave + 0.14, z_ridge=zjm_eave + 1.68,
        overhang_slope=0.95, overhang_gable=0.32,
        long_axis="Y", add_ribs=True, add_pungpan=False, add_chimi=False,
    )
    zjm_eave2 = zjm_pl + 2.68
    b.add_box(lx_row - 2.20, lx_row + 2.20, 27.06, 29.15, z_skirt_bot, zjm_pl, "granite", 1.4)
    for cx in (lx_row - 1.80, lx_row + 1.80):
        b.add_box(cx - 0.11, cx + 0.11, 28.92, 29.14, zjm_pl, zjm_eave2 - 0.14, "wood_crimson", 1.0)
    b.add_box(lx_row - 0.12, lx_row + 0.12, 27.20, 28.90, zjm_pl + 0.04, zjm_eave2 - 0.32, "wood_door", 1.0)
    b.add_box(lx_row - 2.10, lx_row + 2.10, 27.08, 29.12, zjm_eave2 - 0.14, zjm_eave2 + 0.10, "dancheong_green", 1.1)
    add_matbae_giwa_roof(
        b, lx_row - 2.10, lx_row + 2.10, 27.10, 29.12,
        z_eave=zjm_eave2 + 0.12, z_ridge=zjm_eave2 + 1.42,
        overhang_slope=0.80, overhang_gable=0.22,
        long_axis="Y", add_ribs=True, add_pungpan=False, add_chimi=False,
    )

    # 5. Donghaenggak (동행각 8칸, y in [+29.15 .. +48.95], z_pl=+0.32m, flush with Jaesil Jeongmun)
    zd_pl = 0.32
    d_cols = [29.15 + i * (19.80 / 8.0) for i in range(9)]
    _r2c_corridor_wing(
        b, x_w=lx_row - 2.20, x_e=lx_row + 2.20, y_cols=d_cols,
        z_bot=z_skirt_bot, z_plinth=zd_pl,
        z_eave=zd_pl + 2.70, z_ridge=zd_pl + 4.14,
        add_north_brick_gable=True,
    )

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-22.0, 0.0, 5.0), cam_target=(0.0, 0.0, 3.0), lens=36.0, ground_size=140.0)
    return save_export_render("yonghuijeon_jungsammun", root, [obj], render_name=None)


def _build_yonghuijeon_eoro(model_id: str, years):
    """Build outer ceremonial stone road (중삼문 밖 어로 17칸 반) following exact terrain of `years`.
    Origin = Oesammun center [156.80, -239.00], rotationY = +0.1606 rad, z=0 = Oesammun DEM of that year."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection(f"Yeonghuijeon_{model_id}")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new(f"{model_id}_Root", None)
    root.empty_display_type = "ARROWS"
    col_root.objects.link(root)

    scripts_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import terrain_loader as tl

    cx, cz, rot = 156.80, -239.00, 0.1606
    c_r, s_r = math.cos(rot), math.sin(rot)
    dems = [tl.load_dem(year=yr) for yr in years]
    g0s = [float(tl.sample_dem(d, cx, cz)) for d in dems]

    def sample_tri_max(dem, wx, wz):
        nx, nz = int(dem["nx"]), int(dem["nz"])
        bb = dem["bounds_m"]
        x0, z0 = float(bb["x_min"]), float(bb["z_min"])
        step = (float(bb["x_max"]) - x0) / max(1, nx - 1)
        heights = dem["heights"]
        fx = max(0.0, min(nx - 1.0001, (wx - x0) / step))
        fz = max(0.0, min(nz - 1.0001, (wz - z0) / step))
        ix, iz = int(math.floor(fx)), int(math.floor(fz))
        u, v = fx - ix, fz - iz
        h00 = heights[iz * nx + ix]
        h10 = heights[iz * nx + ix + 1]
        h01 = heights[(iz + 1) * nx + ix]
        h11 = heights[(iz + 1) * nx + ix + 1]
        ht = (h00 + u * (h10 - h00) + v * (h01 - h00)) if (u + v <= 1.0) else (h11 + (1.0 - u) * (h01 - h11) + (1.0 - v) * (h10 - h11))
        return max(float(tl.sample_dem(dem, wx, wz)), float(ht))

    def sample_rel_max_min(lx, ly):
        vals = []
        for dem, g0 in zip(dems, g0s):
            wx = cx + lx * c_r - ly * s_r
            wz = cz - lx * s_r - ly * c_r
            vals.append(sample_tri_max(dem, wx, wz) - g0)
        return max(vals), min(vals)

    b = ArchMeshBuilder(f"Yeonghuijeon_{model_id}", mats)
    rp0, rp1 = (-42.00, 4.22), (-3.85, 0.00)
    rdx, rdy = rp1[0] - rp0[0], rp1[1] - rp0[1]
    rlen = math.hypot(rdx, rdy)
    rnx, rny = -rdy / rlen, rdx / rlen
    n_seg = 8
    road_ts = [i / float(n_seg) for i in range(n_seg + 1)]
    road_pts = [(rp0[0] + rdx * t, rp0[1] + rdy * t) for t in road_ts]
    # Sample across full road width (-2.14, 0, +2.14) so terrain cross-slope never buries either edge
    road_z_max = []
    road_z_min = []
    for (px, py) in road_pts:
        z_hi, z_lo = -1e9, 1e9
        for dv in (-2.14, 0.0, 2.14):
            hi, lo = sample_rel_max_min(px + dv * rnx, py + dv * rny)
            z_hi = max(z_hi, hi)
            z_lo = min(z_lo, lo)
        road_z_max.append(z_hi)
        road_z_min.append(z_lo)

    for (v0, v1, lift, mat_r) in ((-1.90, 1.90, 0.05, "granite"), (-2.14, -1.92, 0.10, "granite_dark"), (1.92, 2.14, 0.10, "granite_dark")):
        for i in range(len(road_pts) - 1):
            ax, ay = road_pts[i]
            bx, by = road_pts[i + 1]
            za_bot, za_top = road_z_min[i] - 0.70, road_z_max[i] + lift
            zb_bot, zb_top = road_z_min[i + 1] - 0.70, road_z_max[i + 1] + lift
            p0t = (ax + v0 * rnx, ay + v0 * rny, za_top)
            p1t = (bx + v0 * rnx, by + v0 * rny, zb_top)
            p2t = (bx + v1 * rnx, by + v1 * rny, zb_top)
            p3t = (ax + v1 * rnx, ay + v1 * rny, za_top)
            p0b = (ax + v0 * rnx, ay + v0 * rny, za_bot)
            p1b = (bx + v0 * rnx, by + v0 * rny, zb_bot)
            p2b = (bx + v1 * rnx, by + v1 * rny, zb_bot)
            p3b = (ax + v1 * rnx, ay + v1 * rny, za_bot)
            b.add_quad_uv(p0t, p1t, p2t, p3t, mat_r, (0, 0), (1, 0), (1, 1), (0, 1))
            b.add_quad_uv(p0b, p1b, p1t, p0t, mat_r, (0, 0), (1, 0), (1, 1), (0, 1))
            b.add_quad_uv(p2b, p3b, p3t, p2t, mat_r, (0, 0), (1, 0), (1, 1), (0, 1))
            if i == 0:
                b.add_quad_uv(p3b, p0b, p0t, p3t, mat_r, (0, 0), (1, 0), (1, 1), (0, 1))
            if i == len(road_pts) - 2:
                b.add_quad_uv(p1b, p2b, p2t, p1t, mat_r, (0, 0), (1, 0), (1, 1), (0, 1))

    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-22.0, -24.0, 12.0), cam_target=(-22.0, 2.0, 0.5), lens=34.0, ground_size=120.0)
    return save_export_render(model_id, root, [obj], render_name=None)


def build_yonghuijeon_eoro_1908():
    return _build_yonghuijeon_eoro("yonghuijeon_eoro_1908", (1908, 1916))


def build_yonghuijeon_eoro_1925():
    return _build_yonghuijeon_eoro("yonghuijeon_eoro_1925", (1925,))


def build_all_yeonghuijeon():
    return {
        "yonghuijeon_main": build_yonghuijeon_main(),
        "yonghuijeon_wing_glass_1925": build_yonghuijeon_wing_glass_1925(),
        "yonghuijeon_annex_n1": build_yonghuijeon_annex_n1(),
        "yonghuijeon_annex_n2": build_yonghuijeon_annex_n2(),
        "yonghuijeon_guard_ne": build_yonghuijeon_guard_ne(),
        "yonghuijeon_guard_s": build_yonghuijeon_guard_s(),
        "yonghuijeon_east_gate": build_yonghuijeon_east_gate(),
        "yonghuijeon_jungsammun": build_yonghuijeon_jungsammun(),
        "yonghuijeon_eoro_1908": build_yonghuijeon_eoro_1908(),
        "yonghuijeon_eoro_1925": build_yonghuijeon_eoro_1925(),
    }


if __name__ == "__main__":
    import json
    builders = {
        "yonghuijeon_main": build_yonghuijeon_main,
        "yonghuijeon_wing_glass_1925": build_yonghuijeon_wing_glass_1925,
        "yonghuijeon_annex_n1": build_yonghuijeon_annex_n1,
        "yonghuijeon_annex_n2": build_yonghuijeon_annex_n2,
        "yonghuijeon_guard_ne": build_yonghuijeon_guard_ne,
        "yonghuijeon_guard_s": build_yonghuijeon_guard_s,
        "yonghuijeon_east_gate": build_yonghuijeon_east_gate,
        "yonghuijeon_jungsammun": build_yonghuijeon_jungsammun,
        "yonghuijeon_eoro_1908": build_yonghuijeon_eoro_1908,
        "yonghuijeon_eoro_1925": build_yonghuijeon_eoro_1925,
    }
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--only" in argv:
        idx = argv.index("--only")
        names = argv[idx + 1:]
        res = {n: builders[n]() for n in names if n in builders}
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(build_all_yeonghuijeon(), ensure_ascii=False, indent=2))
