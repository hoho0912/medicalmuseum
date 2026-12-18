#!/usr/bin/env python3
"""
Complete Blender 5.3 PBR Architectural Models for ALL Remaining Era 2 (1910–1923)
and Era 3 (1924–1945) Historical Buildings (15 GLB models -> 100% GLB coverage across Eras 1–3):

Custom Multi-Wing Landmarks (9):
  1. kth_main_h_west         (경성고등공업학교 서측 H자 본교사)
  2. kth_north_east_wing     (경성고등공업학교 동북 실험동)
  3. central_lab_w           (총독부 중앙시험소 서관)
  4. central_lab_e           (총독부 중앙시험소 본관)
  5. dongsung_south_u        (동숭정 남측 시험소 부속 ㄷ자 교사)
  6. keijo_med_north_lab     (경성제대 의학부 북관 · 병리·법의·세균학교실 ∃자 3익동)
  7. keijo_univ_science_hall (경성제국대학 동숭동 자연과학관 · 심리학교실)
  8. keijo_univ_east_lib     (경성제국대학 중앙도서관 본관 · 동북교사)
  9. keijo_univ_south_hall   (경성제국대학 동숭동 대강당 · 학생집회소 박공강당)

Reusable Historical Archetypes (6):
 10. hosp_boiler_chimney     (기관실·보일러동 + 고층 벽돌·콘크리트 연돌)
 11. hosp_autopsy_lab        (해부실·시실·소독처치실 고창 채광 모니터 병동)
 12. hosp_branch_ward        (분병실·시료진찰동·부속병실 단층 적벽돌 파빌리온)
 13. colonial_residence      (총독부의원·동숭정 원장·의관 관사)
 14. kth_workshop_hall       (경성고등공업학교·경성의전 박공 클리어스토리 실습·강의동)
 15. keijo_research_2f       (경성제국대학 2~3층 스크래치타일 연구실·서고·부속교실)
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
from build_era23_split import _add_brick_wing, _populate_wing_windows


def _add_gable_brick_hall(b, x0, x1, y0, y1, eave_z, ridge_z, skirt=-7.5, stories=2, wall_mat="red_brick", roof_mat="slate_roof", monitor=True):
    """Pitched gable industrial/academic brick hall with triangular brick pediments & optional ridge monitor."""
    b.add_box(x0 - 0.18, x1 + 0.18, y0 - 0.18, y1 + 0.18, skirt, -0.02, "granite_dark", 2.2)
    b.add_box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, -0.04, 0.78, "plinth_brick", 1.3)
    b.add_box(x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, 0.74, 0.94, "granite", 1.8)
    b.add_box(x0, x1, y0, y1, 0.92, eave_z, wall_mat, 1.45)
    if stories >= 2:
        b.add_box(x0 - 0.10, x1 + 0.10, y0 - 0.10, y1 + 0.10, 4.05, 4.30, "granite", 1.8)
    b.add_box(x0 - 0.22, x1 + 0.22, y0 - 0.22, y1 + 0.22, eave_z - 0.24, eave_z, "granite", 1.8)

    # Brick buttress pilasters along N/S long walls
    w = x1 - x0
    n_pil = max(3, int(round(w / 4.2)))
    for i in range(n_pil + 1):
        px = x0 + 0.35 + (w - 0.70) * (i / max(1, n_pil))
        b.add_box(px - 0.22, px + 0.22, y0 - 0.14, y1 + 0.14, 0.90, eave_z - 0.24, wall_mat, 1.3)

    # Triangular gable end walls at West (x0) and East (x1) + pitched slate roof slopes
    ov = 0.55
    cy = (y0 + y1) * 0.5
    b.add_prism_yz([(y0, eave_z), (y1, eave_z), (cy, ridge_z - 0.08)], x0, x0 + 0.42, wall_mat, 1.45)
    b.add_prism_yz([(y0, eave_z), (y1, eave_z), (cy, ridge_z - 0.08)], x1 - 0.42, x1, wall_mat, 1.45)

    lx0, lx1 = x0 - ov, x1 + ov
    ly0, ly1 = y0 - ov, y1 + ov
    ez = eave_z - 0.06
    rz = ridge_z + 0.08
    # South & North pitched roof slabs (extruded prism along X)
    b.add_prism_yz([(ly0, ez), (ly0, ez + 0.16), (cy, rz + 0.16), (cy, rz)], lx0, lx1, roof_mat, 2.2)
    b.add_prism_yz([(cy, rz), (cy, rz + 0.16), (ly1, ez + 0.16), (ly1, ez)], lx0, lx1, roof_mat, 2.2)
    # Granite/copper bargeboard & ridge cap
    b.add_box(lx0, lx1, cy - 0.18, cy + 0.18, rz + 0.10, rz + 0.28, "copper_trim", 1.5)

    if monitor and w >= 14.0:
        mx0, mx1 = x0 + w * 0.22, x1 - w * 0.22
        hd = min(2.1, (y1 - y0) * 0.19)
        mz0 = rz - 0.25
        mz1 = rz + 1.15
        b.add_box(mx0, mx1, cy - hd, cy + hd, mz0, mz1 - 0.18, "glass", 1.2)
        b.add_prism_yz([(cy - hd - 0.25, mz1 - 0.20), (cy + hd + 0.25, mz1 - 0.20), (cy, mz1 + 0.42)], mx0 - 0.25, mx1 + 0.25, roof_mat, 1.8)


def _spawn_oriented_wing(col_root, root, mats, name, wcx, wcy, w, d, ang_rad, eave_z, ridge_z, skirt=-7.5, stories=2, wall_mat="red_brick", roof_mat="slate_roof", flat_roof=False, arch_top=False, penthouse=False):
    b = ArchMeshBuilder(name, mats)
    hx, hy = w * 0.5, d * 0.5
    _add_brick_wing(b, -hx, hx, -hy, hy, eave_z=eave_z, ridge_z=ridge_z, skirt=skirt, stories=stories, wall_mat=wall_mat, roof_mat=roof_mat, flat_roof=flat_roof)
    _populate_wing_windows(b, -hx, hx, -hy, hy, stories=stories, wall_mat=wall_mat, arch_top=arch_top)
    if flat_roof and penthouse and w >= 18.0:
        b.add_box(-3.2, 3.2, -2.6, 2.6, eave_z, ridge_z + 2.2, wall_mat, 1.45)
        b.add_box(-3.4, 3.4, -2.8, 2.8, ridge_z + 2.02, ridge_z + 2.25, "granite", 1.8)
    obj = b.build_object(col_root, parent=root)
    obj.location = (wcx, wcy, 0.0)
    obj.rotation_euler = (0.0, 0.0, ang_rad)
    return obj


# ── 1~9. Custom Multi-Wing Landmarks ──

def build_kth_main_h_west():
    """Keijo Higher Technical School West H-Shaped Main Building (center [320.08, 11.42])."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KTH_MainHWest")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KTHMainHWest_Root", None)
    col_root.objects.link(root)

    ang = -0.135  # aligned with Daehak-ro eastern lot axis
    objs = [
        _spawn_oriented_wing(col_root, root, mats, "KTH_W_Bar", -12.6, -1.1, 16.8, 41.5, ang, 7.6, 9.7, skirt=-6.5, stories=2, wall_mat="red_brick"),
        _spawn_oriented_wing(col_root, root, mats, "KTH_E_Bar", 11.2, 5.9, 12.8, 63.2, ang, 7.6, 9.8, skirt=-6.5, stories=2, wall_mat="red_brick"),
        _spawn_oriented_wing(col_root, root, mats, "KTH_Cross", 1.2, -4.6, 17.0, 11.2, ang, 7.4, 9.3, skirt=-6.5, stories=2, wall_mat="red_brick"),
    ]
    setup_studio(col_studio, cam_loc=(-45.0, -45.0, 24.0), cam_target=(0.0, 0.0, 5.0))
    return save_export_render("kth_main_h_west", root, objs)


def build_kth_north_east_wing():
    """Keijo Higher Technical School NE Experiment L-Wing (center [364.33, -30.67])."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KTH_NEWing")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KTHNEWing_Root", None)
    col_root.objects.link(root)

    ang = 0.125
    objs = [
        _spawn_oriented_wing(col_root, root, mats, "KTH_NE_Top", -1.2, 11.4, 23.4, 11.2, ang, 6.8, 8.8, skirt=-6.5, stories=2, wall_mat="red_brick"),
        _spawn_oriented_wing(col_root, root, mats, "KTH_NE_Stem", -5.2, -4.2, 12.8, 38.8, ang - 0.20, 6.8, 8.8, skirt=-6.5, stories=2, wall_mat="red_brick"),
    ]
    setup_studio(col_studio, cam_loc=(-36.0, -36.0, 20.0), cam_target=(0.0, 0.0, 4.5))
    return save_export_render("kth_north_east_wing", root, objs)


def build_central_lab_w():
    """Governor-General Central Testing Laboratory West L-Hall (center [311.0, 72.67])."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("CentralLab_W")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("CentralLabW_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("CentralLabW_01", mats)
    for (x0, x1, y0, y1) in ((-9.0, 0.0, -12.33, 15.67), (-9.0, 9.0, -12.33, -3.33)):
        _add_brick_wing(b, x0, x1, y0, y1, eave_z=6.9, ridge_z=8.85, skirt=-6.0, stories=2, wall_mat="red_brick")
        _populate_wing_windows(b, x0, x1, y0, y1, stories=2, wall_mat="red_brick")
    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-32.0, -32.0, 18.0), cam_target=(0.0, 0.0, 4.5))
    return save_export_render("central_lab_w", root, [obj])


def build_central_lab_e():
    """Governor-General Central Testing Laboratory East Main C-Hall (center [364.75, 65.0])."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("CentralLab_E")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("CentralLabE_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("CentralLabE_01", mats)
    for (x0, x1, y0, y1) in ((-10.3, -1.0, -11.6, 11.6), (-10.3, 5.5, 4.0, 11.6), (-9.8, 6.2, -11.6, -4.0)):
        _add_brick_wing(b, x0, x1, y0, y1, eave_z=7.0, ridge_z=9.0, skirt=-6.5, stories=2, wall_mat="red_brick")
        _populate_wing_windows(b, x0, x1, y0, y1, stories=2, wall_mat="red_brick")
    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(32.0, -32.0, 18.0), cam_target=(0.0, 0.0, 4.5))
    return save_export_render("central_lab_e", root, [obj])


def build_dongsung_south_u():
    """Dongsung-jeong South Testing Lab U-Shaped Courtyard Annex (center [378.75, 144.75])."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("DongsungSouth_U")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("DongsungSouthU_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("DongsungSouthU_01", mats)
    for (x0, x1, y0, y1) in ((-23.75, -15.75, -10.25, 5.75), (-23.75, 23.25, -10.25, -3.25), (16.25, 23.25, -10.25, 7.75)):
        _add_brick_wing(b, x0, x1, y0, y1, eave_z=6.3, ridge_z=8.2, skirt=-6.5, stories=2, wall_mat="red_brick")
        _populate_wing_windows(b, x0, x1, y0, y1, stories=2, wall_mat="red_brick")
    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-36.0, -34.0, 18.0), cam_target=(0.0, 0.0, 4.0))
    return save_export_render("dongsung_south_u", root, [obj])


def build_keijo_med_north_lab():
    """Keijo Imperial Univ. Medical Faculty North 3-Wing Hall (∃-shape, center [209.67, -335.17])."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KeijoMedNorthLab")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoMedNorthLab_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("KeijoMedNorthLab_01", mats)
    wings = [
        (14.33, 28.33, -37.17, 36.83),   # East spine along Daehak-ro
        (-21.67, 28.33, 23.83, 36.83),   # North wing
        (-15.67, 15.0, -6.17, 6.83),     # Middle wing
        (-19.67, 28.33, -37.17, -24.17), # South wing
    ]
    for (x0, x1, y0, y1) in wings:
        _add_brick_wing(b, x0, x1, y0, y1, eave_z=11.4, ridge_z=12.4, skirt=-9.5, stories=3, wall_mat="ochre_tile", flat_roof=True)
        _populate_wing_windows(b, x0, x1, y0, y1, stories=3, wall_mat="ochre_tile", arch_top=True)
    # Staircase penthouses on north & south intersections
    for py in (30.3, -30.6):
        b.add_box(16.5, 24.5, py - 3.2, py + 3.2, 11.4, 14.5, "ochre_tile", 1.45)
        b.add_box(16.3, 24.7, py - 3.4, py + 3.4, 14.3, 14.6, "granite", 1.8)
    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-46.0, -46.0, 26.0), cam_target=(5.0, 0.0, 6.0))
    return save_export_render("keijo_med_north_lab", root, [obj])


def build_keijo_univ_science_hall():
    """Dongsung-dong Keijo Imperial Univ. Natural Science & Psychology L-Hall (center [398.17, -120.67])."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KeijoUnivScience")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoUnivScience_Root", None)
    col_root.objects.link(root)

    ang = 0.192
    objs = [
        _spawn_oriented_wing(col_root, root, mats, "Sci_N_Wing", 4.5, 13.0, 68.5, 16.0, ang, 11.2, 12.2, skirt=-7.5, stories=3, wall_mat="ochre_tile", flat_roof=True, arch_top=True, penthouse=True),
        _spawn_oriented_wing(col_root, root, mats, "Sci_W_Wing", -20.5, -6.5, 16.0, 42.0, ang, 11.2, 12.2, skirt=-7.5, stories=3, wall_mat="ochre_tile", flat_roof=True, arch_top=True),
    ]
    setup_studio(col_studio, cam_loc=(-45.0, -45.0, 25.0), cam_target=(0.0, 0.0, 6.0))
    return save_export_render("keijo_univ_science_hall", root, objs)


def build_keijo_univ_east_lib():
    """Dongsung-dong Keijo Imperial Univ. Central Library & NE Hall (center [424.67, -263.67])."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KeijoUnivEastLib")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoUnivEastLib_Root", None)
    col_root.objects.link(root)

    ang = -0.092
    objs = [
        _spawn_oriented_wing(col_root, root, mats, "Lib_N_Wing", -0.5, 20.5, 54.5, 17.5, ang, 11.8, 13.0, skirt=-7.5, stories=3, wall_mat="ochre_tile", flat_roof=True, arch_top=True, penthouse=True),
        _spawn_oriented_wing(col_root, root, mats, "Lib_E_Wing", 14.5, -7.5, 19.5, 68.0, ang, 11.8, 13.0, skirt=-7.5, stories=3, wall_mat="ochre_tile", flat_roof=True, arch_top=True),
    ]
    setup_studio(col_studio, cam_loc=(-45.0, -45.0, 26.0), cam_target=(5.0, 0.0, 6.0))
    return save_export_render("keijo_univ_east_lib", root, objs)


def build_keijo_univ_south_hall():
    """Dongsung-dong Keijo Imperial Univ. Pitched-Roof Auditorium Hall (50.2m × 22.1m, center [335.5, -134.5]).
    Matched to legible macro silhouette in 1935 Naksan aerial postcard (photo_1930s_univ_aerial.jpg):
      - Steep pitched dark-tile/slate gable roof with raised pale stone-coped gable parapet edges
      - Dark masonry auditorium hall (single double-height tall-bay rhythm, subdued dark-framed openings,
        continuous light stone plinth & cornice belt — NOT bright white two-story classroom window grids)
      - Lower flanking entrance vestibule gable wing tucked against the West gable end
      - Unseen North rear & close-up window mullions noted honestly as illegible/자료 없음."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KeijoUnivSouthHall")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoUnivSouthHall_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("KeijoUnivSouthHall_01", mats)
    x0, x1, y0, y1 = -25.1, 25.1, -11.0, 11.0
    eave_z, ridge_z = 6.4, 11.6
    # Deep foundation + continuous light granite base plinth (prominent pale terrace base in 1935 aerial!)
    b.add_box(x0 - 0.25, x1 + 0.25, y0 - 0.25, y1 + 0.25, -6.8, -0.02, "granite_dark", 2.4)
    b.add_box(x0 - 0.18, x1 + 0.18, y0 - 0.18, y1 + 0.18, -0.04, 1.05, "granite", 2.0)
    # Dark masonry double-height auditorium main wall (1.02 .. 6.40m) + clean light cornice band
    b.add_box(x0, x1, y0, y1, 1.02, eave_z, "ochre_tile", 1.5)
    b.add_box(x0 - 0.22, x1 + 0.22, y0 - 0.22, y1 + 0.22, eave_z - 0.26, eave_z + 0.04, "granite", 1.8)
    # Recessed tall double-height vertical auditorium window bays (subdued dark frames matching 1935 aerial tone!)
    n_bays = 10
    span_x = (x1 - x0) - 5.2
    for i in range(n_bays):
        wx = x0 + 2.6 + span_x * (i / (n_bays - 1))
        for face, yc in (("S", y0), ("N", y1)):
            add_window(
                b, face, yc, wx, 1.85, eave_z - 0.85, 1.75,
                round_arch_top=True, keystone=False, panes_x=2, panes_z=4,
                surround_mk="ochre_tile", trim_mk="ochre_tile", sash_mk="sash_dark",
            )
    # Tall brick/tile gable end walls rising into raised pale stone-coped gable parapets (1935 aerial silhouette!)
    cy = 0.0
    b.add_prism_yz([(y0, eave_z - 0.05), (y1, eave_z - 0.05), (cy, ridge_z + 0.25)], x0, x0 + 0.55, "ochre_tile", 1.5)
    b.add_prism_yz([(y0, eave_z - 0.05), (y1, eave_z - 0.05), (cy, ridge_z + 0.25)], x1 - 0.55, x1, "ochre_tile", 1.5)
    # Steep dark pitched roof slabs tucked behind raised gable parapets
    ov_y = 0.50
    b.add_prism_yz([(y0 - ov_y, eave_z - 0.08), (y0 - ov_y, eave_z + 0.14), (cy, ridge_z + 0.16), (cy, ridge_z - 0.04)], x0 + 0.15, x1 - 0.15, "slate_roof", 2.2)
    b.add_prism_yz([(cy, ridge_z - 0.04), (cy, ridge_z + 0.16), (y1 + ov_y, eave_z + 0.14), (y1 + ov_y, eave_z - 0.08)], x0 + 0.15, x1 - 0.15, "slate_roof", 2.2)
    b.add_box(x0 - 0.05, x1 + 0.05, cy - 0.16, cy + 0.16, ridge_z + 0.10, ridge_z + 0.30, "copper_trim", 1.6)
    # Crisp pale stone-coped gable parapets on both East & West ends (prominent bright gable outline in 1935 aerial!)
    for gx in (x0 + 0.22, x1 - 0.22):
        b.add_oriented_cylinder((gx, y0 - 0.15, eave_z + 0.18), (gx, cy, ridge_z + 0.42), 0.22, 0.22, 6, "granite", False)
        b.add_oriented_cylinder((gx, y1 + 0.15, eave_z + 0.18), (gx, cy, ridge_z + 0.42), 0.22, 0.22, 6, "granite", False)
        for gy_e in (y0 - 0.20, y1 + 0.20):
            b.add_box(gx - 0.32, gx + 0.32, gy_e - 0.32, gy_e + 0.32, eave_z - 0.10, eave_z + 0.36, "granite", 1.4)

    # Lower West projecting entrance vestibule gable wing (visible tucked against near gable in 1935 aerial!)
    vx0, vx1, vy0, vy1 = -29.2, -24.8, -5.8, 5.8
    ve_z, vr_z = 4.9, 7.6
    b.add_box(vx0 - 0.18, vx1, vy0 - 0.18, vy1 + 0.18, -6.8, 1.05, "granite", 2.0)
    b.add_box(vx0, vx1, vy0, vy1, 1.02, ve_z, "ochre_tile", 1.5)
    b.add_box(vx0 - 0.18, vx1, vy0 - 0.18, vy1 + 0.18, ve_z - 0.22, ve_z + 0.04, "granite", 1.8)
    b.add_prism_yz([(vy0, ve_z), (vy1, ve_z), (0.0, vr_z + 0.15)], vx0, vx0 + 0.48, "ochre_tile", 1.5)
    b.add_prism_yz([(vy0 - 0.35, ve_z - 0.04), (vy0 - 0.35, ve_z + 0.12), (0.0, vr_z + 0.14), (0.0, vr_z - 0.02)], vx0 + 0.12, vx1, "slate_roof", 2.0)
    b.add_prism_yz([(0.0, vr_z - 0.02), (0.0, vr_z + 0.14), (vy1 + 0.35, ve_z + 0.12), (vy1 + 0.35, ve_z - 0.04)], vx0 + 0.12, vx1, "slate_roof", 2.0)
    b.add_oriented_cylinder((vx0 + 0.20, vy0 - 0.10, ve_z + 0.14), (vx0 + 0.20, 0.0, vr_z + 0.28), 0.16, 0.16, 6, "granite", False)
    b.add_oriented_cylinder((vx0 + 0.20, vy1 + 0.10, ve_z + 0.14), (vx0 + 0.20, 0.0, vr_z + 0.28), 0.16, 0.16, 6, "granite", False)
    for ey in (-2.4, 0.0, 2.4):
        add_window(b, "W", vx0, ey, 1.08, 3.85, 1.35, round_arch_top=True, keystone=False, panes_x=2, panes_z=3, is_door=(ey == 0.0), surround_mk="ochre_tile", trim_mk="granite", sash_mk="sash_dark")

    obj = b.build_object(col_root, parent=root)
    obj.rotation_euler = (0.0, 0.0, -0.100)
    setup_studio(col_studio, cam_loc=(-52.0, -44.0, 24.0), cam_target=(-2.0, 0.0, 5.5), lens=36.0)
    return save_export_render("keijo_univ_south_hall", root, [obj], render_name="keijo_univ_south_hall_hero")


# ── 10~15. High-Detail Reusable Historical Archetypes ──

def build_hosp_boiler_chimney():
    """Canonical Boiler & Power Plant (26.0m × 13.0m, ridge 6.8m + 23.0m tapered smokestack)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("HospBoilerChimney")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("HospBoilerChimney_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("HospBoiler_01", mats)
    _add_gable_brick_hall(b, -13.0, 13.0, -6.5, 6.5, eave_z=5.1, ridge_z=6.8, skirt=-8.0, stories=1, wall_mat="red_brick", roof_mat="slate_roof", monitor=True)
    _populate_wing_windows(b, -13.0, 13.0, -6.5, 6.5, stories=1, wall_mat="red_brick", arch_top=True)
    # Tall tapered brick/concrete smokestack on NE side (prominent in 1935 aerial postcard!)
    cx, cy = 7.5, 3.8
    b.add_box(cx - 2.1, cx + 2.1, cy - 2.1, cy + 2.1, -8.0, 3.6, "plinth_brick", 1.3)
    b.add_box(cx - 2.25, cx + 2.25, cy - 2.25, cy + 2.25, 3.5, 3.85, "granite", 1.8)
    b.add_cylinder(cx, cy, 3.8, 22.4, 1.55, 0.92, 16, "white_plaster")
    b.add_cylinder(cx, cy, 22.1, 22.8, 1.08, 1.02, 16, "granite_dark")
    b.add_cylinder(cx, cy, 22.8, 23.0, 0.72, 0.72, 16, "shadow_void")
    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-32.0, -32.0, 22.0), cam_target=(2.0, 0.0, 8.0))
    return save_export_render("hosp_boiler_chimney", root, [obj])


def build_hosp_autopsy_lab():
    """Canonical Autopsy / Pathology / Disinfection Pavilion (24.0m × 14.0m, ridge 6.2m + roof lantern)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("HospAutopsyLab")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("HospAutopsyLab_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("HospAutopsy_01", mats)
    _add_brick_wing(b, -12.0, 12.0, -7.0, 7.0, eave_z=4.45, ridge_z=6.2, skirt=-8.0, stories=1, wall_mat="red_brick", roof_mat="slate_roof")
    _populate_wing_windows(b, -12.0, 12.0, -7.0, 7.0, stories=1, wall_mat="red_brick", arch_top=True)
    # Raised north-light glazed roof monitor for dissection/sterilization illumination
    b.add_box(-5.5, 5.5, -2.2, 2.2, 5.6, 6.95, "glass", 1.2)
    b.add_hip_roof(-5.7, 5.7, -2.4, 2.4, 6.9, 7.55, "slate_roof", "copper_trim", overhang=0.35)
    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-28.0, -28.0, 16.0), cam_target=(0.0, 0.0, 3.2))
    return save_export_render("hosp_autopsy_lab", root, [obj])


def build_hosp_branch_ward():
    """Canonical Single-Story Brick Branch Ward & Clinic Pavilion (20.0m × 10.0m, ridge 5.6m)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("HospBranchWard")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("HospBranchWard_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("HospBranch_01", mats)
    _add_brick_wing(b, -10.0, 10.0, -5.0, 5.0, eave_z=4.05, ridge_z=5.6, skirt=-8.0, stories=1, wall_mat="red_brick", roof_mat="slate_roof")
    _populate_wing_windows(b, -10.0, 10.0, -5.0, 5.0, stories=1, wall_mat="red_brick", arch_top=True)
    # Entrance porch & roof ventilator turret
    b.add_box(-1.8, 1.8, -6.2, -4.8, -8.0, 0.85, "granite", 1.8)
    b.add_hip_roof(-1.9, 1.9, -6.3, -4.7, 3.35, 4.15, "slate_roof", "copper_trim", overhang=0.28)
    b.add_cylinder(0.0, 0.0, 5.45, 6.25, 0.38, 0.38, 8, "copper_trim", rot_z=math.pi / 8)
    b.add_cylinder(0.0, 0.0, 6.25, 6.68, 0.46, 0.04, 8, "slate_roof", rot_z=math.pi / 8)
    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-24.0, -24.0, 14.0), cam_target=(0.0, 0.0, 2.8))
    return save_export_render("hosp_branch_ward", root, [obj])


def build_colonial_residence():
    """Canonical Official Hospital / Faculty Residence (관사, 15.0m × 12.0m, ridge 5.8m, matte clay tile roof)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("ColonialResidence")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("ColonialResidence_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("ColonialRes_01", mats)
    # Brick wainscot + white weatherboard upper wall + matte dark clay tile hipped roof
    b.add_box(-7.65, 7.65, -6.15, 6.15, -7.5, -0.02, "granite_dark", 2.0)
    b.add_box(-7.55, 7.55, -6.05, 6.05, -0.04, 1.05, "plinth_brick", 1.3)
    b.add_box(-7.5, 7.5, -6.0, 6.0, 1.02, 3.85, "clapboard", 1.5)
    b.add_hip_roof(-7.5, 7.5, -6.0, 6.0, 3.80, 5.80, "giwa_dark", "lime_ridge", overhang=0.65)
    _populate_wing_windows(b, -7.5, 7.5, -6.0, 6.0, stories=1, wall_mat="clapboard", arch_top=False)
    # Genkan entrance vestibule + red-brick hearth chimney
    b.add_box(-2.1, 1.5, -7.4, -5.8, -7.5, 3.35, "clapboard", 1.4)
    b.add_hip_roof(-2.2, 1.6, -7.5, -5.7, 3.30, 4.35, "giwa_dark", "lime_ridge", overhang=0.45)
    b.add_box(3.4, 4.4, 1.2, 2.2, 3.5, 6.65, "red_brick", 1.1)
    b.add_box(3.3, 4.5, 1.1, 2.3, 6.55, 6.78, "granite", 1.5)
    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-22.0, -22.0, 13.0), cam_target=(0.0, 0.0, 2.8))
    return save_export_render("colonial_residence", root, [obj])


def build_kth_workshop_hall():
    """Canonical 2-Story Industrial Pitched-Gable Engineering Workshop / Lecture Hall (28.0m × 11.0m, ridge 8.2m)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KTHWorkshopHall")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KTHWorkshopHall_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("KTHWorkshop_01", mats)
    _add_gable_brick_hall(b, -14.0, 14.0, -5.5, 5.5, eave_z=6.05, ridge_z=8.2, skirt=-7.5, stories=2, wall_mat="red_brick", roof_mat="slate_roof", monitor=True)
    _populate_wing_windows(b, -14.0, 14.0, -5.5, 5.5, stories=2, wall_mat="red_brick", arch_top=False)
    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-32.0, -30.0, 18.0), cam_target=(0.0, 0.0, 4.2))
    return save_export_render("kth_workshop_hall", root, [obj])


def build_keijo_research_2f():
    """Canonical 2-Story Collegiate Scratch-Tile Research / Library Annex (24.0m × 11.0m, ridge 8.4m)."""
    clear_scene()
    mats = build_shared_materials()
    col_root = ensure_collection("KeijoResearch2F")
    col_studio = ensure_collection("Studio")
    root = bpy.data.objects.new("KeijoResearch2F_Root", None)
    col_root.objects.link(root)

    b = ArchMeshBuilder("KeijoResearch2F_01", mats)
    _add_brick_wing(b, -12.0, 12.0, -5.5, 5.5, eave_z=6.65, ridge_z=8.4, skirt=-8.0, stories=2, wall_mat="ochre_tile", roof_mat="slate_roof")
    _populate_wing_windows(b, -12.0, 12.0, -5.5, 5.5, stories=2, wall_mat="ochre_tile", arch_top=True)
    obj = b.build_object(col_root, parent=root)
    setup_studio(col_studio, cam_loc=(-28.0, -28.0, 16.0), cam_target=(0.0, 0.0, 4.0))
    return save_export_render("keijo_research_2f", root, [obj])


def build_all():
    out = {
        "kth_main_h_west": build_kth_main_h_west(),
        "kth_north_east_wing": build_kth_north_east_wing(),
        "central_lab_w": build_central_lab_w(),
        "central_lab_e": build_central_lab_e(),
        "dongsung_south_u": build_dongsung_south_u(),
        "keijo_med_north_lab": build_keijo_med_north_lab(),
        "keijo_univ_science_hall": build_keijo_univ_science_hall(),
        "keijo_univ_east_lib": build_keijo_univ_east_lib(),
        "keijo_univ_south_hall": build_keijo_univ_south_hall(),
        "hosp_boiler_chimney": build_hosp_boiler_chimney(),
        "hosp_autopsy_lab": build_hosp_autopsy_lab(),
        "hosp_branch_ward": build_hosp_branch_ward(),
        "colonial_residence": build_colonial_residence(),
        "kth_workshop_hall": build_kth_workshop_hall(),
        "keijo_research_2f": build_keijo_research_2f(),
    }
    main_blend = os.path.join(BASE_DIR, "blender", "daehan_main.blend")
    if os.path.exists(main_blend):
        bpy.ops.wm.open_mainfile(filepath=main_blend)
    return out


if __name__ == "__main__":
    print(build_all())
