#!/usr/bin/env python3
"""
Task P3 — Updated Custom Blender 5.3 Models for the 5 New 1946–1968 Buildings (Era 4 & Era 5):
  1. new_pharm_col_u_1958        (서울대학교 약학대학 본관·제2·3호관·생약연구소 일곽, 4층 콘크리트 본관 — 원본은 blender/new_pharm_col_u_1958.blend에서 관리, 벽 황갈색 스크래치 타일·띠/평지붕 화강석)
  2. new_med_south_wing_1960s    (의과대학 기초교실 남서 증축동, 2층 — 원본은 blender/new_med_south_wing_1960s.blend에서 관리, 벽 황갈색 스크래치 타일·기단/평지붕 화강석)
  3. new_pharm_south_annex_1968  (약학대학·의과대학 남측 별관동, 2층 — 원본은 blender/new_pharm_south_annex_1968.blend에서 관리, 벽 황갈색 스크래치 타일·기단/평지붕 화강석)
  4. new_med_se_wing_1960s       (의과대학 본관 남동 연장 익동, 2층 — 원본은 blender/new_med_se_wing_1960s.blend에서 관리, 벽 황갈색 스크래치 타일·기단/평지붕 화강석)
  5. new_changgyeong_elem_n_1960s (창경국민학교 본관 T자 교사, 3층 — 1968 시가도 T자 해칭 정합 + 단순 평지붕 3단 창 매스)
  6. snu_med_main_1960s          (서울대학교 의과대학 본관 4·5기 — 원본은 blender/snu_med_main_1960s.blend에서 관리, 벽 황갈색 스크래치 타일·띠 화강석·지붕 슬레이트)
  7. snu_med_basic_w_1960s       (서울대학교 의과대학 기초의학교실·합동강의동 4·5기 — 원본은 blender/snu_med_basic_w_1960s.blend에서 관리, 벽 황갈색 스크래치 타일·띠 화강석·지붕 슬레이트)
"""
import json
import math
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "viewer", "assets", "models")
MANIFEST_PATH = os.path.join(MODELS_DIR, "manifest.json")
BUILDINGS_PATH = os.path.join(BASE_DIR, "viewer", "data", "buildings.json")
P3_RENDERS_DIR = os.path.join(BASE_DIR, "out", "era_fix_20261210", "p3", "p2_fixes")

NEW5_MANIFEST_META = {
    "new_pharm_col_u_1958": {
        "pinHeight": 16.5,
        "source": (
            "1968 시가도·1960년대 사진·신문 기사 기반 — commons_1968_seoul_9000.jpg(「藥大」 ㄷ자 해칭 바닥 윤곽), "
            "경향신문 1974-04-09 4면 한구동 회고(「건평6백여평의 4층콘크리트 본관」), webzine201709_menu6-5.jpg(우상단 4층 백색 외벽·창 줄 4단·평지붕 확인; "
            "수목에 가린 중정 하부 입면 세부는 읽지 못함) (4기·5기 공용 모델)"
        ),
    },
    "new_med_south_wing_1960s": {
        "pinHeight": 9.6,
        "source": (
            "1968 시가도 윤곽 기반 단순 매스 — commons_1968_seoul_9000.jpg(의학부 본관 남서측 ㅗ/ㄱ자 해칭 바닥 윤곽), "
            "webzine201709_menu6-5.jpg(수목에 가려 지붕·벽 재질 읽지 못함 — 임의 경사지붕·벽돌을 만들지 않고 2층 창 줄 2단 단순 평면 매스로 제작) (4기·5기 공용 모델)"
        ),
    },
    "new_pharm_south_annex_1968": {
        "pinHeight": 9.6,
        "source": (
            "1968 시가도 윤곽 기반 단순 매스 — commons_1968_seoul_9000.jpg(「藥大」 동남측 남북 장방형 해칭 바닥 윤곽 정합), "
            "webzine201709_menu6-5.jpg(수목에 가려 층수·지붕·벽 재질 읽지 못함 — 2층 창 줄 2단 단순 평면 매스로 제작) (4기·5기 공용 모델)"
        ),
    },
    "new_med_se_wing_1960s": {
        "pinHeight": 9.6,
        "source": (
            "1968 시가도 윤곽 기반 단순 매스 — commons_1968_seoul_9000.jpg(의대 동측 중정 남단 서·동 두 덩이와 가는 연결 날개 해칭 바닥 윤곽 정합), "
            "webzine201709_menu6-5.jpg(수목에 가려 지붕·벽 재질 읽지 못함 — 임의 박공지붕·벽돌을 만들지 않고 2층 창 줄 2단 단순 평면 매스로 제작) (4기·5기 공용 모델)"
        ),
    },
    "new_changgyeong_elem_n_1960s": {
        "pinHeight": 12.8,
        "source": (
            "1968 시가도 윤곽 기반 단순 매스 — commons_1968_seoul_9000.jpg(「274 昌慶國民」 북서편 T자 해칭 바닥 윤곽 정합), "
            "report3 사진2.4(화면 남동 경계 밖이라 층수·지붕·벽 재질 읽지 못함 — 3층 창 줄 3단 단순 평면 매스로 제작) (4기·5기 공용 모델)"
        ),
    },
    "snu_med_main_1960s": {
        "pinHeight": 16.5,
        "source": (
            "1960년대 항공사진·1968 시가도·1989 정사영상 기반 — webzine201709_menu6-5.jpg(하단 중앙 밝은 석조·타일 외벽 3층 ㅁ자 중정 본관: 동측 5칸 아치 중앙부·1층 아치 포치·모임지붕·남·북·서 4면 중정 날개, 1990년대 옥상 증축 전 원형), "
            "commons_1968_seoul_9000.jpg(「醫科大學」 ㅁ자 해칭 윤곽), 서울시 정사영상(1989) (4기·5기 공용 모델)"
        ),
    },
    "snu_med_basic_w_1960s": {
        "pinHeight": 14.2,
        "source": (
            "1960년대 항공사진·1968 시가도·1989 정사영상 기반 — webzine201709_menu6-5.jpg(의대 본관 서측 연결 박공/모임지붕 기초의학교실 동), "
            "commons_1968_seoul_9000.jpg(「醫科大學」 서측 연결 해칭), 서울시 정사영상(1989) (4기·5기 공용 모델)"
        ),
    },
}


def update_manifest_new5():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        doc = json.load(f)
    models = doc.setdefault("models", {})
    for bid, info in NEW5_MANIFEST_META.items():
        glb_p = os.path.join(MODELS_DIR, f"{bid}.glb")
        if not os.path.exists(glb_p):
            raise FileNotFoundError(f"Missing new GLB: {glb_p}")
        models[bid] = {
            "url": f"./assets/models/{bid}.glb",
            "version": "2026-12-11-p5",
            "offset": [0, 0, 0],
            "rotationY": 0,
            "pinHeight": info["pinHeight"],
            "source": info["source"],
        }
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("Updated 5 new Era 4/5 entries in manifest.json (version=2026-12-10-p3).")


def build_in_blender():
    import bpy
    from mathutils import Vector
    from mathutils.geometry import tessellate_polygon

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from arch_lib import (
        ArchMeshBuilder,
        add_window,
        build_shared_materials,
        clear_scene,
        ensure_collection,
        make_pbr_mat,
        setup_studio,
    )

    os.makedirs(P3_RENDERS_DIR, exist_ok=True)
    with open(BUILDINGS_PATH, "r", encoding="utf-8") as f:
        bldgs = {b["id"]: b for b in json.load(f)}

    def add_poly_prism(b: ArchMeshBuilder, pts, z0, z1, side_mk, top_mk=None, bot_mk=None, tile_u=4.0, tile_v=3.5):
        n = len(pts)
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
        if top_mk:
            for i0, i1, i2 in tris:
                p0, p1, p2 = pts[i0], pts[i1], pts[i2]
                if (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]) < 0:
                    p1, p2 = p2, p1
                b.add_tri_uv((p0[0], p0[1], z1), (p1[0], p1[1], z1), (p2[0], p2[1], z1), top_mk, (p0[0] * 0.2, p0[1] * 0.2), (p1[0] * 0.2, p1[1] * 0.2), (p2[0] * 0.2, p2[1] * 0.2))
        if bot_mk:
            for i0, i1, i2 in tris:
                p0, p1, p2 = pts[i0], pts[i1], pts[i2]
                if (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]) > 0:
                    p1, p2 = p2, p1
                b.add_tri_uv((p0[0], p0[1], z0), (p1[0], p1[1], z0), (p2[0], p2[1], z0), bot_mk, (p0[0] * 0.2, p0[1] * 0.2), (p1[0] * 0.2, p1[1] * 0.2), (p2[0] * 0.2, p2[1] * 0.2))

    def to_local_ccw(plan, center):
        cx, cz = center
        pts = [(float(p[0] - cx), float(-(p[1] - cz))) for p in plan]
        area2 = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
        if area2 < 0:
            pts.reverse()
        return pts

    def add_simple_windows_along_polygon(b, pts, stories, floor_h, plinth_h, win_w=1.15, step=3.2):
        """Place clean recessed dark window rectangles with exact `stories` rows along every polygon edge >= 3.2m."""
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            elen = math.hypot(x1 - x0, y1 - y0)
            if elen < 3.2:
                continue
            tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
            nx, ny = ty, -tx
            rot_z = math.atan2(ty, tx)
            nb = max(1, int(round((elen - 2.0) / step)))
            for k in range(nb):
                f = 0.5 if nb == 1 else (1.2 + (elen - 2.4) * (k / (nb - 1))) / elen
                px = x0 + (x1 - x0) * f + nx * 0.04
                py = y0 + (y1 - y0) * f + ny * 0.04
                for s in range(stories):
                    zc = plinth_h + (s + 0.52) * floor_h
                    wh = floor_h * 0.52
                    b.add_oriented_box(px, py, zc, win_w, 0.10, wh, rot_z, "unlit_window", tile_m=1.5)

    def build_simple_unverified_mass(b, rec, stories):
        """Clean neutral matte plaster mass with exact 1968 polygon & exact `stories` window rows (NO fabricated brick or gable roofs!)."""
        pts = to_local_ccw(rec["plan"], rec["center"])
        H = float(rec["height"])
        plinth_h = 0.45
        floor_h = (H - plinth_h) / max(1, stories)
        add_poly_prism(b, pts, -5.5, 0.0, "granite_dark", bot_mk="granite_dark")
        add_poly_prism(b, pts, -0.02, plinth_h, "neutral_base")
        add_poly_prism(b, pts, plinth_h - 0.02, H, "neutral_wall", top_mk="neutral_roof")
        # Subtle parapet coping rim (0.25m high) along exact polygon
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            elen = math.hypot(x1 - x0, y1 - y0)
            if elen < 0.2:
                continue
            tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
            nx, ny = ty, -tx
            rot_z = math.atan2(ty, tx)
            b.add_oriented_box((x0 + x1) * 0.5 - nx * 0.14, (y0 + y1) * 0.5 - ny * 0.14, H + 0.14, elen, 0.28, 0.28, rot_z, "neutral_wall", tile_m=2.0)
        add_simple_windows_along_polygon(b, pts, stories, floor_h, plinth_h)

    def build_pharm_u(b, rec):
        """1. new_pharm_col_u_1958: Verified 4-story white concrete U-shaped Pharmacy College (visible in menu6-5 + 1974 article)."""
        cx, cz = rec["center"]
        lx = lambda wx: wx - cx
        ly = lambda wz: -(wz - cz)
        pts = to_local_ccw(rec["plan"], rec["center"])
        plinth_h = 0.55
        floor_h = 3.25
        w_top_4 = plinth_h + 4 * floor_h
        w_top_3 = plinth_h + 3 * floor_h
        add_poly_prism(b, pts, -6.8, 0.0, "granite_dark", bot_mk="granite_dark")
        add_poly_prism(b, pts, -0.02, plinth_h, "granite")

        def add_rc_wing(wx0, wx1, wz0, wz1, st):
            x0, x1 = min(lx(wx0), lx(wx1)), max(lx(wx0), lx(wx1))
            y0, y1 = min(ly(wz0), ly(wz1)), max(ly(wz0), ly(wz1))
            wt = plinth_h + st * floor_h
            b.add_box(x0, x1, y0, y1, plinth_h - 0.02, wt, "white_rc", 2.4)
            b.add_box(x0 + 0.25, x1 - 0.25, y0 + 0.25, y1 - 0.25, wt - 0.05, wt + 0.08, "neutral_roof", 3.0)
            for s in range(1, st + 1):
                zb = plinth_h + s * floor_h
                b.add_box(x0 - 0.06, x1 + 0.06, y0 - 0.06, y1 + 0.06, zb - 0.16, zb + 0.05, "granite", 2.0)
            b.add_box(x0, x1, y0, y1, wt, wt + 0.55, "white_rc", 2.4)

        add_rc_wing(77.0, 92.0, -267.0, -253.0, 4)
        add_rc_wing(77.0, 96.0, -253.0, -211.0, 4)
        add_rc_wing(96.0, 110.0, -253.0, -242.0, 3)
        add_rc_wing(110.0, 128.0, -263.0, -219.0, 4)
        b.add_box(lx(82.0), lx(90.0), ly(-244.0), ly(-236.0), w_top_4, w_top_4 + 2.4, "white_rc", 2.0)

        # Exact 4 rows of windows on 4F wings, 3 rows on 3F center link
        def face_wins(x0, y0, x1, y1, st):
            elen = math.hypot(x1 - x0, y1 - y0)
            tx, ty = (x1 - x0) / elen, (y1 - y0) / elen
            nx, ny = ty, -tx
            rot_z = math.atan2(ty, tx)
            nb = max(1, int(round((elen - 2.2) / 3.2)))
            for k in range(nb):
                f = 0.5 if nb == 1 else (1.3 + (elen - 2.6) * (k / (nb - 1))) / elen
                px, py = x0 + (x1 - x0) * f + nx * 0.05, y0 + (y1 - y0) * f + ny * 0.05
                for s in range(st):
                    zc = plinth_h + (s + 0.50) * floor_h
                    b.add_oriented_box(px, py, zc, 1.25, 0.12, floor_h * 0.52, rot_z, "unlit_window", 1.5)

        # CCW exterior edges of U-building
        face_wins(lx(77.0), ly(-267.0), lx(77.0), ly(-211.0), 4)   # West
        face_wins(lx(77.0), ly(-211.0), lx(96.0), ly(-211.0), 4)   # South W
        face_wins(lx(96.0), ly(-211.0), lx(96.0), ly(-242.0), 4)   # Courtyard W
        face_wins(lx(96.0), ly(-242.0), lx(110.0), ly(-242.0), 3)  # Link S
        face_wins(lx(110.0), ly(-242.0), lx(110.0), ly(-219.0), 4) # Courtyard E
        face_wins(lx(110.0), ly(-219.0), lx(128.0), ly(-219.0), 4) # South E
        face_wins(lx(128.0), ly(-219.0), lx(128.0), ly(-263.0), 4) # East
        face_wins(lx(128.0), ly(-263.0), lx(110.0), ly(-263.0), 4) # North E
        face_wins(lx(110.0), ly(-253.0), lx(92.0), ly(-253.0), 3)  # Link N
        face_wins(lx(92.0), ly(-267.0), lx(77.0), ly(-267.0), 4)   # North W

    def build_snu_med_main_1960s(b, rec):
        """
        6. snu_med_main_1960s: 1960s Seoul National University College of Medicine Main Courtyard Building (ㅁ자 황갈색 스크래치 타일 본관)
           - 이 모델의 원본은 blender/snu_med_main_1960s.blend 이며, 스크립트로 다시 만들지 않고 원본 .blend 파일을 고쳐 scripts/blend_export.py 로 내보낸다.
           - 벽 재질은 황갈색 스크래치 타일(Mat_OchreScratchTile), 띠·기단·난간 윗면은 화강석(Mat_Granite), 경사지붕은 슬레이트(Mat_SlateRoof)이다
             (근거: 컬러 사진 snu_med_main.jpg, 3기 keijo_med_main_1926.blend, 6·7기 keijo_med_main.blend, 3기 keijo_med_west_basic.blend).
           - 아래 형상 코드는 초기 제작 이력 보존용이며, 모양·자리는 webzine201709_menu6-5.jpg·commons_1968_seoul_9000.jpg·1989 정사영상 기준이다.
           - Closed 4-wing courtyard (ㅁ-shape):
             * East Front Wing (facing Daehak-ro, wx 207.5..222.5, wz -273.6..-195.3):
               3 stories (top Z = 13.6m), ochre scratch-tile facade with granite stringcourses, 5-bay projecting central pavilion
               (wz -246..-222, wx 207.0..223.8) with tall 2F-3F Romanesque arched windows, 1F projecting arched entrance portico
               (wx 223.8..226.8), low hipped roof with roof dormers on central pavilion, and flat parapet roofs on N & S wings
               with 3 rows of arched/rectangular windows.
             * North Wing (wx 165.4..222.5, wz -273.6..-260.5): 3 stories, flat roof with parapet.
             * South Wing (wx 165.4..222.5, wz -208.4..-195.3): 3 stories, flat roof with small pitched stair penthouse at NW corner.
             * West Wing (wx 165.4..184.5, wz -273.6..-195.3): 3 stories, central projecting pitched-roof hall (wz -248..-220, hipped roof to Z=15.6m
               with 2 small roof dormers facing courtyard) + N/S 3F flanking bars.
        """
        cx, cz = rec["center"]  # [193.88, -234.45]
        lx = lambda wx: float(wx - cx)
        ly = lambda wz: float(-(wz - cz))

        H_3F = 13.2
        SKIRT = -9.5

        def add_quad_wing(wx0, wx1, wz0, wz1, z_top=H_3F, hip_h=0.0, wall_mk="med60_stone"):
            x0, x1 = min(lx(wx0), lx(wx1)), max(lx(wx0), lx(wx1))
            y0, y1 = min(ly(wz0), ly(wz1)), max(ly(wz0), ly(wz1))
            b.add_box(x0 - 0.15, x1 + 0.15, y0 - 0.15, y1 + 0.15, SKIRT, 0.0, "granite_dark", 2.5)
            b.add_box(x0 - 0.10, x1 + 0.10, y0 - 0.10, y1 + 0.10, -0.02, 0.95, "med60_trim", 2.0)
            b.add_box(x0, x1, y0, y1, 0.93, z_top, wall_mk, 2.2)
            # Horizontal floor stringcourses & cornice
            for zs in (4.6, 8.6, z_top - 0.35):
                b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, zs, zs + 0.24, "med60_trim", 2.0)
            if hip_h > 0.1:
                b.add_hip_roof(x0, x1, y0, y1, z_top, z_top + hip_h, "med60_roof_hip", "med60_trim", overhang=0.45)
            else:
                # Parapet + subtle low-pitched hipped roof behind parapet (matches menu6-5.jpg aerial shading!)
                b.add_box(x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, z_top, z_top + 0.58, wall_mk, 2.0)
                b.add_box(x0 - 0.22, x1 + 0.22, y0 - 0.22, y1 + 0.22, z_top + 0.56, z_top + 0.72, "med60_trim", 2.0)
                b.add_hip_roof(x0 + 0.35, x1 - 0.35, y0 + 0.35, y1 - 0.35, z_top + 0.15, z_top + 1.55, "med60_roof_hip", "med60_trim", overhang=0.0)

        # 1. Four Courtyard Wings forming the closed ㅁ-plan (verified against webzine201709_menu6-5.jpg):
        # East Front Wing (wx 207.5..222.5, wz -273.6..-195.3) with low-pitched ridged roof behind parapet
        add_quad_wing(207.5, 222.5, -273.6, -195.3, H_3F, hip_h=0.0)
        # East Central Pavilion (wx 207.0..223.8, wz -246.5..-222.5) with hipped roof + 3 dormers
        add_quad_wing(207.0, 223.8, -246.5, -222.5, H_3F + 0.55, hip_h=2.55)
        for wz_dm in (-240.5, -234.5, -228.5):
            b.add_box(lx(218.5), lx(221.4), ly(wz_dm + 0.8), ly(wz_dm - 0.8), H_3F + 1.2, H_3F + 2.25, "med60_trim", 1.0)
        # East 1F Projecting Arched Entrance Portico (wx 223.8..227.6, wz -240.2..-228.8) — prominent projection in menu6-5.jpg!
        px0, px1 = lx(223.6), lx(227.6)
        py0, py1 = min(ly(-240.2), ly(-228.8)), max(ly(-240.2), ly(-228.8))
        b.add_box(px0, px1, py0, py1, SKIRT, 0.0, "granite_dark", 2.0)
        b.add_box(px0, px1, py0, py1, 0.0, 5.10, "med60_stone", 1.8)
        b.add_box(px0, px1 + 0.25, py0 - 0.25, py1 + 0.25, 5.08, 5.75, "med60_trim", 1.8)
        b.add_box(px1 - 0.45, px1 + 0.06, (py0 + py1) * 0.5 - 2.1, (py0 + py1) * 0.5 + 2.1, 0.6, 4.1, "shadow_void", 1.0)
        b.add_arch_frame(px1 - 0.08, (py0 + py1) * 0.5, 2.4, 2.05, 2.55, 0.48, axis="X", mat_key="med60_trim", segs=14)

        # North Wing (wx 165.4..208.0, wz -273.6..-260.5) & South Wing (wx 165.4..208.0, wz -208.4..-195.3)
        add_quad_wing(165.4, 208.0, -273.6, -260.5, H_3F, hip_h=0.0)
        add_quad_wing(165.4, 208.0, -208.4, -195.3, H_3F, hip_h=0.0)
        # FIX (P5 Item 8): Small raised gabled/hipped stair penthouse is on the NORTH-WEST corner of the courtyard (upper-right of courtyard in menu6-5.jpg!)
        add_quad_wing(178.0, 188.5, -273.2, -260.8, H_3F + 1.4, hip_h=2.0)

        # West Wing (wx 165.4..184.5, wz -273.6..-195.3) + Darker Brick/Masonry Central Taller Auditorium Wing (wz -250.5..-220.5)
        add_quad_wing(165.4, 184.5, -273.6, -195.3, H_3F, hip_h=0.0)
        add_quad_wing(164.8, 185.0, -250.5, -220.5, H_3F + 1.1, hip_h=3.1, wall_mk="med60_west_brick")
        for wz_dm in (-240.0, -231.0):
            b.add_box(lx(181.0), lx(183.6), ly(wz_dm + 0.8), ly(wz_dm - 0.8), H_3F + 1.8, H_3F + 2.8, "med60_trim", 1.0)

        # 2. Populate 3 stories of rhythmic arched-top / rectangular windows on East front, N/S outer faces, and inner courtyard faces!
        def add_3f_facade_wins(face, coord, u_list, w_win=1.65, arch_3f=True):
            for u in u_list:
                add_window(b, face, coord, u, 1.45, 3.85, w_win, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="med60_stone", trim_mk="med60_trim", sash_mk="sash_dark")
                add_window(b, face, coord, u, 5.10, 7.65, w_win, arched=False, keystone=False, panes_x=2, panes_z=3, surround_mk="med60_stone", trim_mk="med60_trim", sash_mk="sash_dark")
                add_window(b, face, coord, u, 8.95, 12.15, w_win, round_arch_top=arch_3f, keystone=False, panes_x=2, panes_z=4, surround_mk="med60_stone", trim_mk="med60_trim", sash_mk="sash_dark")

        # East Main Facade: 5 central pavilion bays + 6 North bays + 6 South bays (exact match to menu6-5_med_zoom.png!)
        ctr_us = [ly(wz) for wz in (-242.5, -238.5, -234.5, -230.5, -226.5)]
        for u in ctr_us:
            if abs(u - ly(-234.5)) > 5.5:
                add_window(b, "E", lx(223.8), u, 1.45, 3.85, 1.85, arched=False, panes_x=2, panes_z=3, surround_mk="med60_stone", trim_mk="med60_trim", sash_mk="sash_dark")
            add_window(b, "E", lx(223.8), u, 5.15, 7.75, 1.85, arched=False, panes_x=2, panes_z=3, surround_mk="med60_stone", trim_mk="med60_trim", sash_mk="sash_dark")
            add_window(b, "E", lx(223.8), u, 8.95, 12.55, 1.85, round_arch_top=True, panes_x=2, panes_z=4, surround_mk="med60_stone", trim_mk="med60_trim", sash_mk="sash_dark")
        flank_wzs = [-271.2, -267.4, -263.6, -259.8, -256.0, -252.2, -248.4, -220.6, -216.8, -213.0, -209.2, -205.4, -201.6, -197.8]
        add_3f_facade_wins("E", lx(222.5), [ly(wz) for wz in flank_wzs], w_win=1.60, arch_3f=True)
        # West outer facade
        add_3f_facade_wins("W", lx(165.4), [ly(wz) for wz in flank_wzs], w_win=1.60, arch_3f=False)
        # South & North outer facades (wx 169..219)
        ns_xs = [lx(wx) for wx in range(170, 220, 4)]
        add_3f_facade_wins("S", ly(-195.3), ns_xs, w_win=1.55, arch_3f=True)
        add_3f_facade_wins("N", ly(-273.6), ns_xs, w_win=1.55, arch_3f=False)
        # Inner Courtyard facades (seen inside the ㅁ courtyard in menu6-5!)
        cy_wzs = [ly(wz) for wz in range(-256, -211, 5)]
        add_3f_facade_wins("E", lx(185.0), [ly(wz) for wz in (-246, -241, -236, -231, -226)], w_win=1.55, arch_3f=True)
        add_3f_facade_wins("W", lx(207.5), cy_wzs, w_win=1.50, arch_3f=False)
        cx_in_xs = [lx(wx) for wx in (189, 194, 199, 204)]
        add_3f_facade_wins("S", ly(-260.5), cx_in_xs, w_win=1.50, arch_3f=False)
        add_3f_facade_wins("N", ly(-208.4), cx_in_xs, w_win=1.50, arch_3f=False)

    def build_snu_med_basic_w_1960s(b, rec):
        """
        7. snu_med_basic_w_1960s: 1960s Basic Medical Science Wings West of Medical Main.
           - 이 모델의 원본은 blender/snu_med_basic_w_1960s.blend 이며, 스크립트로 다시 만들지 않고 원본 .blend 파일을 고쳐 scripts/blend_export.py 로 내보낸다.
           - 벽은 황갈색 스크래치 타일(Mat_OchreScratchTile), 띠·기단은 화강석(Mat_Granite), 경사지붕은 슬레이트(Mat_SlateRoof)이다
             (근거: 컬러 사진 snu_med_main.jpg, 3기 keijo_med_main_1926.blend·keijo_med_west_basic.blend, 6·7기 keijo_med_main.blend).
        """
        cx, cz = rec["center"]
        lx = lambda wx: float(wx - cx)
        ly = lambda wz: float(-(wz - cz))
        wings = [
            (132.0, 145.0, -271.0, -203.0, 8.8, 2.6),  # Main N-S spine
            (122.0, 148.0, -271.0, -259.0, 8.8, 2.6),  # North wing
            (145.0, 164.2, -241.0, -229.0, 8.2, 2.2),  # Center connecting wing to Medical Main
            (123.0, 148.0, -215.0, -203.0, 8.8, 2.6),  # South wing
        ]
        for wx0, wx1, wz0, wz1, ez, rh in wings:
            x0, x1 = min(lx(wx0), lx(wx1)), max(lx(wx0), lx(wx1))
            y0, y1 = min(ly(wz0), ly(wz1)), max(ly(wz0), ly(wz1))
            b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, -9.5, 0.0, "granite_dark", 2.4)
            b.add_box(x0 - 0.08, x1 + 0.08, y0 - 0.08, y1 + 0.08, -0.02, 0.85, "med60_trim", 2.0)
            b.add_box(x0, x1, y0, y1, 0.83, ez, "med60_stone", 2.2)
            b.add_box(x0 - 0.10, x1 + 0.10, y0 - 0.10, y1 + 0.10, 4.6, 4.82, "med60_trim", 2.0)
            b.add_hip_roof(x0, x1, y0, y1, ez, ez + rh, "med60_roof_hip", "med60_trim", overhang=0.45)
            # 2 stories of windows along long faces
            if (x1 - x0) >= (y1 - y0):
                n_w = max(2, int((x1 - x0 - 2.0) / 3.4))
                for k in range(n_w):
                    ux = x0 + 1.6 + (x1 - x0 - 3.2) * (k / max(1, n_w - 1))
                    for z0_w, z1_w in ((1.35, 3.85), (5.15, 7.75)):
                        add_window(b, "S", y0, ux, z0_w, z1_w, 1.45, arched=False, panes_x=2, panes_z=3, surround_mk="med60_stone", trim_mk="med60_trim", sash_mk="sash_dark")
                        add_window(b, "N", y1, ux, z0_w, z1_w, 1.45, arched=False, panes_x=2, panes_z=3, surround_mk="med60_stone", trim_mk="med60_trim", sash_mk="sash_dark")
            else:
                n_w = max(2, int((y1 - y0 - 2.0) / 3.4))
                for k in range(n_w):
                    uy = y0 + 1.6 + (y1 - y0 - 3.2) * (k / max(1, n_w - 1))
                    for z0_w, z1_w in ((1.35, 3.85), (5.15, 7.75)):
                        add_window(b, "E", x1, uy, z0_w, z1_w, 1.45, arched=False, panes_x=2, panes_z=3, surround_mk="med60_stone", trim_mk="med60_trim", sash_mk="sash_dark")
                        add_window(b, "W", x0, uy, z0_w, z1_w, 1.45, arched=False, panes_x=2, panes_z=3, surround_mk="med60_stone", trim_mk="med60_trim", sash_mk="sash_dark")

    def export_and_render(bid, build_fn, oblique_cam_loc, oblique_tgt):
        clear_scene()
        mats = build_shared_materials()
        mats["white_rc"] = make_pbr_mat("Mat_WhiteRC", base_color=(0.76, 0.75, 0.72, 1.0), roughness=0.82)
        mats["neutral_wall"] = make_pbr_mat("Mat_UnverifiedNeutralWall", base_color=(0.66, 0.64, 0.60, 1.0), roughness=0.88)
        mats["neutral_base"] = make_pbr_mat("Mat_UnverifiedNeutralBase", base_color=(0.46, 0.45, 0.43, 1.0), roughness=0.90)
        mats["neutral_roof"] = make_pbr_mat("Mat_UnverifiedNeutralRoof", base_color=(0.42, 0.43, 0.44, 1.0), roughness=0.90)
        mats["unlit_window"] = make_pbr_mat("Mat_SimpleWindowDark", base_color=(0.14, 0.16, 0.18, 1.0), metallic=0.1, roughness=0.35)
        mats["med60_stone"] = make_pbr_mat("Mat_Med60BrightStone", base_color=(0.74, 0.72, 0.67, 1.0), roughness=0.80)
        mats["med60_trim"] = make_pbr_mat("Mat_Med60Trim", base_color=(0.82, 0.80, 0.76, 1.0), roughness=0.76)
        mats["med60_roof_flat"] = make_pbr_mat("Mat_Med60RoofFlat", base_color=(0.56, 0.56, 0.55, 1.0), roughness=0.86)
        mats["med60_roof_hip"] = make_pbr_mat("Mat_Med60RoofHip", base_color=(0.44, 0.45, 0.46, 1.0), roughness=0.82)
        mats["med60_west_brick"] = make_pbr_mat("Mat_Med60WestBrick", base_color=(0.52, 0.44, 0.40, 1.0), roughness=0.84)

        col = ensure_collection(f"Col_{bid}")
        root = bpy.data.objects.new(f"{bid}_Root", None)
        col.objects.link(root)

        rec = bldgs[bid]
        b = ArchMeshBuilder(f"{bid}_Mesh", mats)
        build_fn(b, rec)
        obj = b.build_object(col, parent=root)

        from arch_lib import guard_master_model_write
        glb_path = os.path.join(MODELS_DIR, f"{bid}.glb")
        guard_master_model_write(model_id=bid, target_path=glb_path)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        root.select_set(True)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = root
        bpy.ops.export_scene.gltf(
            filepath=glb_path,
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_materials="EXPORT",
            export_image_format="JPEG",
            export_jpeg_quality=80,
            export_texcoords=True,
            export_normals=True,
        )

        cam = setup_studio(col, cam_loc=oblique_cam_loc, cam_target=oblique_tgt, lens=42.0, ground_size=140.0)
        bpy.context.scene.render.resolution_x = 1000
        bpy.context.scene.render.resolution_y = 750
        bpy.context.scene.render.filepath = os.path.join(P3_RENDERS_DIR, f"{bid}_oblique.png")
        bpy.ops.render.render(write_still=True)

        xs = [p[0] - rec["center"][0] for p in rec["plan"]]
        ys = [-(p[1] - rec["center"][1]) for p in rec["plan"]]
        span = max(max(xs) - min(xs), max(ys) - min(ys)) * 1.45 + 8.0
        mid_x, mid_y = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = span
        cam.location = Vector((mid_x, mid_y, 80.0))
        cam.rotation_euler = (0.0, 0.0, 0.0)
        bpy.context.scene.render.resolution_x = 800
        bpy.context.scene.render.resolution_y = 800
        bpy.context.scene.render.filepath = os.path.join(P3_RENDERS_DIR, f"{bid}_topdown.png")
        bpy.ops.render.render(write_still=True)
        print(f"Built & rendered {bid}: glb={os.path.getsize(glb_path)//1024}KB")

    extra = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    only = {extra[i + 1] for i in range(len(extra) - 1) if extra[i] == "--only"}
    all_jobs = [
        ("new_pharm_col_u_1958", build_pharm_u, (56.0, -44.0, 36.0), (0.0, 0.0, 6.5)),
        ("new_med_south_wing_1960s", lambda b, r: build_simple_unverified_mass(b, r, 2), (38.0, -32.0, 22.0), (0.0, 0.0, 3.6)),
        ("new_pharm_south_annex_1968", lambda b, r: build_simple_unverified_mass(b, r, 2), (28.0, -24.0, 18.0), (0.0, 0.0, 3.6)),
        ("new_med_se_wing_1960s", lambda b, r: build_simple_unverified_mass(b, r, 2), (44.0, -34.0, 24.0), (0.0, 0.0, 3.6)),
        ("new_changgyeong_elem_n_1960s", lambda b, r: build_simple_unverified_mass(b, r, 3), (-38.0, -42.0, 26.0), (0.0, 0.0, 5.0)),
        ("snu_med_main_1960s", build_snu_med_main_1960s, (68.0, -32.0, 44.0), (0.0, 0.0, 6.5)),
        ("snu_med_basic_w_1960s", build_snu_med_basic_w_1960s, (56.0, -38.0, 34.0), (0.0, 0.0, 5.5)),
    ]
    for bid, fn, cam_l, cam_t in all_jobs:
        if only and bid not in only:
            continue
        export_and_render(bid, fn, cam_l, cam_t)


if __name__ == "__main__":
    if "--update-manifest" in sys.argv:
        update_manifest_new5()
    else:
        build_in_blender()
