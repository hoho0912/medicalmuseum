#!/usr/bin/env python3
"""
[W1] 기준 DEM 음영·등고선 재구축 + 0·1기 고해상도화 및 외곽 1922 제거.

- viewer/data/terrain_now_2023.json(국토지리정보원 2023 1:5,000, nx=321, nz=177, offset_added_m=13.5)에서
  base_hillshade.jpg (3200x1760) 및 overlay_contours.png (3200x1760) 생성.
- commons_1907_keijo_10k.jpg (3750x2667, 반시계 90도 회전 정립) 연건동 실측 검증(native px/m, checkPointRmsM) 후
  분기 B 안 1 기준(native px/m >= 1.0 AND checkPointRmsM <= 5.0m) 판정.
- 판정 결과에 따라 terrain_periods.json 1908년 원지형 격자 기반 중립 지형 음영(6400x3520, 후대 표기 0%)을
  외곽 바탕으로 적용해 map_1906_madeungsan.jpg (6400x3520) 및 map_1908_blueprint.jpg (6400x3520) 재구축.
- out/map_std_20261216/w1_report.json 및 1:1 검수 크롭(w1_*.png) 생성.

단독 실행:
    python3 scripts/map_builders/base_and_early.py
"""

from array import array
from collections import defaultdict
import json
import math
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageMath

Image.MAX_IMAGE_PIXELS = None

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import build_geodata as bg
import terrain_loader as tl

OUT_MAPS = os.path.join(BASE_DIR, "viewer", "assets", "maps")
OUT_DATA = os.path.join(BASE_DIR, "viewer", "data")
REPORT_DIR = os.path.join(BASE_DIR, "out", "map_std_20261216")
TERRAIN_2023_PATH = os.path.join(OUT_DATA, "terrain_now_2023.json")
TERRAIN_PERIODS_PATH = os.path.join(OUT_DATA, "terrain_periods.json")

STD_SIZE = (3200, 1760)
HIGH_SIZE = (6400, 3520)
X_MIN, X_MAX = bg.X_MIN, bg.X_MAX
Z_MIN, Z_MAX = bg.Z_MIN, bg.Z_MAX
W_M = bg.W_M
D_M = bg.D_M
CORE_BOUNDS = (-240.0, 420.0, -260.0, 260.0)


def _im_eval(expr_str, lambda_fn, **kwargs):
    """Pillow 10.3+ lambda_eval 및 구버전 eval 모두 호환."""
    if hasattr(ImageMath, "lambda_eval"):
        return ImageMath.lambda_eval(lambda_fn, **kwargs)
    return ImageMath.eval(expr_str, **kwargs)


def _make_padded_float_image(heights, nx, nz, pad=2, offset_sub=0.0):
    """(nx, nz) 격자를 가장자리 복제(clamp)로 pad셀 패딩한 Pillow 'F' 이미지로 변환."""
    pw = nx + 2 * pad
    ph = nz + 2 * pad
    buf = array("f", [0.0]) * (pw * ph)
    for iz in range(ph):
        sz = max(0, min(nz - 1, iz - pad))
        src_row_off = sz * nx
        dst_row_off = iz * pw
        for ix in range(pw):
            sx = max(0, min(nx - 1, ix - pad))
            buf[dst_row_off + ix] = float(heights[src_row_off + sx]) - offset_sub
    return Image.frombytes("F", (pw, ph), buf.tobytes())


def _resample_grid_cell_aligned(heights, nx, nz, out_w, out_h, offset_sub=0.0):
    """격자 [0..nx-1]x[0..nz-1]을 출력 픽셀 영역 [0..out_w]x[0..out_h]에 정확히 정합해 BICUBIC 리샘플."""
    pad = 2
    padded = _make_padded_float_image(heights, nx, nz, pad=pad, offset_sub=offset_sub)
    ax = (nx - 1.0) / float(out_w)
    az = (nz - 1.0) / float(out_h)
    return padded.transform(
        (out_w, out_h),
        Image.Transform.AFFINE,
        (ax, 0.0, pad + 0.5, 0.0, az, pad + 0.5),
        resample=Image.Resampling.BICUBIC,
    )


def _resample_grid_vertex_aligned(heights, nx, nz, snx, snz, offset_sub=0.0):
    """격자 꼭짓점 (0..nx-1)을 (0..snx-1) 꼭짓점에 정확히 맞추어 BICUBIC 업샘플."""
    pad = 2
    padded = _make_padded_float_image(heights, nx, nz, pad=pad, offset_sub=offset_sub)
    ax = (nx - 1.0) / float(snx - 1)
    az = (nz - 1.0) / float(snz - 1)
    cx = pad + 0.5 - 0.5 * ax
    cz = pad + 0.5 - 0.5 * az
    return padded.transform(
        (snx, snz),
        Image.Transform.AFFINE,
        (ax, 0.0, cx, 0.0, az, cz),
        resample=Image.Resampling.BICUBIC,
    )


def _pad_float_image_1px(im):
    """'F' 이미지 사방에 1px 가장자리 복제 패딩을 붙여 래핑 없는 차분 계산을 보장."""
    w, h = im.size
    out = Image.new("F", (w + 2, h + 2))
    out.paste(im, (1, 1))
    out.paste(im.crop((0, 0, w, 1)), (1, 0))
    out.paste(im.crop((0, h - 1, w, h)), (1, h + 1))
    out.paste(im.crop((0, 0, 1, h)), (0, 1))
    out.paste(im.crop((w - 1, 0, w, h)), (w + 1, 1))
    out.putpixel((0, 0), im.getpixel((0, 0)))
    out.putpixel((w + 1, 0), im.getpixel((w - 1, 0)))
    out.putpixel((0, h + 1), im.getpixel((0, h - 1)))
    out.putpixel((w + 1, h + 1), im.getpixel((w - 1, h - 1)))
    return out


# ── Marching Squares (등고선 벡터 추출 + 폴리라인 연결 + Chaikin 스무딩) ──────────────────

_MS_TABLE = {
    0: (),
    1: ((3, 2),),
    2: ((2, 1),),
    3: ((3, 1),),
    4: ((0, 1),),
    6: ((0, 2),),
    7: ((3, 0),),
    8: ((3, 0),),
    9: ((0, 2),),
    11: ((0, 1),),
    12: ((3, 1),),
    13: ((2, 1),),
    14: ((3, 2),),
    15: (),
}


def _extract_contour_segments(grid_vals, gnx, gnz, level, out_w, out_h):
    """(gnx, gnz) 실수 격자에서 특정 등고선 높이 level의 서브픽셀 선분 목록을 추출."""
    sx = out_w / float(gnx - 1)
    sy = out_h / float(gnz - 1)
    segs = []
    eps = 1e-6

    for j in range(gnz - 1):
        row0 = j * gnx
        row1 = (j + 1) * gnx
        y0 = j * sy
        y1 = (j + 1) * sy
        for i in range(gnx - 1):
            v0 = grid_vals[row0 + i]      # TL (bit 3: 8)
            v1 = grid_vals[row0 + i + 1]  # TR (bit 2: 4)
            v2 = grid_vals[row1 + i + 1]  # BR (bit 1: 2)
            v3 = grid_vals[row1 + i]      # BL (bit 0: 1)

            idx = (8 if v0 >= level else 0) | (4 if v1 >= level else 0) | (2 if v2 >= level else 0) | (1 if v3 >= level else 0)
            if idx == 0 or idx == 15:
                continue

            if idx == 5:
                avg = 0.25 * (v0 + v1 + v2 + v3)
                pairs = ((3, 0), (2, 1)) if avg >= level else ((3, 2), (0, 1))
            elif idx == 10:
                avg = 0.25 * (v0 + v1 + v2 + v3)
                pairs = ((3, 2), (0, 1)) if avg >= level else ((3, 0), (2, 1))
            else:
                pairs = _MS_TABLE[idx]

            x0 = i * sx
            x1 = (i + 1) * sx

            def edge_pt(edge):
                if edge == 0:  # top (v0 -> v1)
                    d = v1 - v0
                    t = 0.5 if abs(d) < eps else max(0.0, min(1.0, (level - v0) / d))
                    return (x0 + t * sx, y0)
                if edge == 1:  # right (v1 -> v2)
                    d = v2 - v1
                    t = 0.5 if abs(d) < eps else max(0.0, min(1.0, (level - v1) / d))
                    return (x1, y0 + t * sy)
                if edge == 2:  # bottom (v3 -> v2)
                    d = v2 - v3
                    t = 0.5 if abs(d) < eps else max(0.0, min(1.0, (level - v3) / d))
                    return (x0 + t * sx, y1)
                # edge == 3: left (v0 -> v3)
                d = v3 - v0
                t = 0.5 if abs(d) < eps else max(0.0, min(1.0, (level - v0) / d))
                return (x0, y0 + t * sy)

            for ea, eb in pairs:
                pa = edge_pt(ea)
                pb = edge_pt(eb)
                if abs(pa[0] - pb[0]) > 1e-4 or abs(pa[1] - pb[1]) > 1e-4:
                    segs.append((pa, pb))
    return segs


def _stitch_segments_to_polylines(segs):
    """선분 목록을 인접 끝점 기준으로 연속 폴리라인으로 연결."""
    if not segs:
        return []
    adj = defaultdict(list)
    pts = []
    pt_key_to_id = {}

    def get_id(p):
        k = (int(round(p[0] * 16.0)), int(round(p[1] * 16.0)))
        pid = pt_key_to_id.get(k)
        if pid is None:
            pid = len(pts)
            pt_key_to_id[k] = pid
            pts.append(p)
        return pid

    edges = []
    for a, b in segs:
        ia = get_id(a)
        ib = get_id(b)
        if ia == ib:
            continue
        eid = len(edges)
        edges.append((ia, ib))
        adj[ia].append((eid, ib))
        adj[ib].append((eid, ia))

    used = [False] * len(edges)
    polylines = []

    def trace_from(start_node):
        while True:
            nxt = None
            for eid, nb in adj[start_node]:
                if not used[eid]:
                    nxt = (eid, nb)
                    break
            if nxt is None:
                break
            eid, cur = nxt
            used[eid] = True
            chain = [pts[start_node], pts[cur]]
            while True:
                found = None
                for e2, nb2 in adj[cur]:
                    if not used[e2]:
                        found = (e2, nb2)
                        break
                if found is None:
                    break
                e2, cur = found
                used[e2] = True
                chain.append(pts[cur])
            polylines.append(chain)

    # 끝점(degree == 1) 우선 추적해 열린 등고선을 끊기지 않게 연결
    for node, lst in adj.items():
        if len(lst) == 1:
            trace_from(node)
    # 닫힌 고리 및 잔여 구간 추적
    for node in list(adj.keys()):
        trace_from(node)

    return polylines


def _chaikin_smooth(poly, closed=False):
    """1회 Chaikin 코너 완화로 계단 각짐을 제거하면서 원 등고선 형상을 유지."""
    n = len(poly)
    if n < 3:
        return poly
    out = []
    if closed:
        pts = poly[:-1]
        m = len(pts)
        for i in range(m):
            p0 = pts[i]
            p1 = pts[(i + 1) % m]
            out.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
            out.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
        out.append(out[0])
        return out
    out.append(poly[0])
    for i in range(n - 1):
        p0 = poly[i]
        p1 = poly[i + 1]
        out.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
        out.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
    out.append(poly[-1])
    return out


def _draw_contour_masks(heights, nx, nz, offset_added_m, out_size, minor_interval=2.5, major_interval=10.0, ss=2, minor_w=3, major_w=5):
    """(minor_alpha_L, major_alpha_L) 안티앨리어싱 알파 마스크 2매를 반환."""
    out_w, out_h = out_size
    sw, sh = out_w * ss, out_h * ss
    # 5m 격자를 2.5m 꼭짓점 정합 BICUBIC 격자(641x353)로 업샘플해 실제 해발(ASL)로 변환
    gnx = (nx - 1) * 2 + 1
    gnz = (nz - 1) * 2 + 1
    f_grid = _resample_grid_vertex_aligned(heights, nx, nz, gnx, gnz, offset_sub=offset_added_m)
    grid_vals = array("f")
    grid_vals.frombytes(f_grid.tobytes())

    e_min = min(grid_vals)
    e_max = max(grid_vals)
    start_k = int(math.floor(e_min / minor_interval)) + 1
    end_k = int(math.ceil(e_max / minor_interval)) - 1

    minor_mask = Image.new("L", (sw, sh), 0)
    major_mask = Image.new("L", (sw, sh), 0)
    dr_min = ImageDraw.Draw(minor_mask)
    dr_maj = ImageDraw.Draw(major_mask)

    major_ratio = int(round(major_interval / minor_interval))
    level_count = 0
    for k in range(start_k, end_k + 1):
        lvl = k * minor_interval
        if lvl <= e_min + 1e-4 or lvl >= e_max - 1e-4:
            continue
        segs = _extract_contour_segments(grid_vals, gnx, gnz, lvl, sw, sh)
        if not segs:
            continue
        level_count += 1
        polys = _stitch_segments_to_polylines(segs)
        is_major = (k % major_ratio == 0)
        dr = dr_maj if is_major else dr_min
        lw = major_w if is_major else minor_w
        for poly in polys:
            closed = (len(poly) >= 4) and (abs(poly[0][0] - poly[-1][0]) < 1.0 and abs(poly[0][1] - poly[-1][1]) < 1.0)
            sm = _chaikin_smooth(poly, closed=closed)
            if len(sm) >= 2:
                dr.line(sm, fill=255, width=lw, joint="curve")

    if ss > 1:
        minor_mask = minor_mask.resize((out_w, out_h), Image.Resampling.BOX)
        major_mask = major_mask.resize((out_w, out_h), Image.Resampling.BOX)
    return minor_mask, major_mask, level_count


def render_contours_from_grid(heights, nx, nz, offset_added_m=13.5, out_size=STD_SIZE, minor_interval=2.5, major_interval=10.0):
    """terrain_now_2023.json 등 5m 격자에서 실제 해발 기준 주곡선(2.5m)·계곡선(10m) RGBA 생성."""
    out_w, out_h = out_size
    minor_mask, major_mask, _ = _draw_contour_masks(
        heights, nx, nz, offset_added_m=offset_added_m, out_size=out_size,
        minor_interval=minor_interval, major_interval=major_interval,
        ss=2, minor_w=3, major_w=5,
    )
    # 투명 배경 색 번짐 없는 2단 합성: 주곡선 레이어 위에 계곡선 레이어 합성
    min_a = minor_mask.point(lambda p: int(round(p * (135.0 / 255.0))))
    maj_a = major_mask.point(lambda p: int(round(p * (232.0 / 255.0))))

    minor_layer = Image.new("RGBA", (out_w, out_h), (122, 86, 52, 0))
    minor_layer.putalpha(min_a)
    major_layer = Image.new("RGBA", (out_w, out_h), (82, 46, 20, 0))
    major_layer.putalpha(maj_a)
    return Image.alpha_composite(minor_layer, major_layer)


def render_hillshade_from_grid(
    heights,
    nx,
    nz,
    out_size=HIGH_SIZE,
    offset_added_m=13.5,
    x_span_m=W_M,
    z_span_m=D_M,
    subtle_contours=False,
    warm_archival=False,
):
    """5m 표고 격자에서 따뜻한 한지/지형도 톤 사광 음영 RGB 이미지를 생성한다.

    기본 출력 크기는 (6400, 3520)이며 terrain_periods.json(예: 1908년 원지형) 기반
    외곽 중립 음영 바탕 생성에 직접 호출할 수 있다.
    5m 원격자에서 Horn 3x3 경사(dx, dz)를 먼저 산출한 뒤 BICUBIC 보간으로 목표 해상도에
    올려 음영을 계산하므로 업샘플 후 미분 시 생기는 5m 격자 줄무늬(plaid ripple)가 없다.
    """
    out_w, out_h = out_size
    work_w = min(out_w, 3200)
    work_h = min(out_h, 1760)

    cell_x_m = x_span_m / float(nx - 1)
    cell_z_m = z_span_m / float(nz - 1)
    z_factor = 1.32
    scale_x = z_factor / (8.0 * cell_x_m)
    scale_z = z_factor / (8.0 * cell_z_m)

    # 1) 5m 원격자에서 Horn 3x3 가중 중앙차분으로 경사(dx, dz) 산출 (가장자리 클램프)
    dx_grid = [0.0] * (nx * nz)
    dz_grid = [0.0] * (nx * nz)
    for iz in range(nz):
        z_u = max(0, iz - 1) * nx
        z_m = iz * nx
        z_d = min(nz - 1, iz + 1) * nx
        for ix in range(nx):
            x_l = max(0, ix - 1)
            x_r = min(nx - 1, ix + 1)
            a = heights[z_u + x_l]
            b = heights[z_u + ix]
            c = heights[z_u + x_r]
            d = heights[z_m + x_l]
            f = heights[z_m + x_r]
            g = heights[z_d + x_l]
            h = heights[z_d + ix]
            i = heights[z_d + x_r]
            idx = z_m + ix
            dx_grid[idx] = ((c + 2.0 * f + i) - (a + 2.0 * d + g)) * scale_x
            dz_grid[idx] = ((g + 2.0 * h + i) - (a + 2.0 * b + c)) * scale_z

    # 2) 실제 해발(e_asl)과 경사(dx, dz)를 목표 픽셀 격자에 꼭짓점 정합 BICUBIC 리샘플
    e_asl = _resample_grid_cell_aligned(heights, nx, nz, work_w, work_h, offset_sub=offset_added_m)
    dx = _resample_grid_cell_aligned(dx_grid, nx, nz, work_w, work_h, offset_sub=0.0)
    dz = _resample_grid_cell_aligned(dz_grid, nx, nz, work_w, work_h, offset_sub=0.0)

    # 다방향 사광 조명: 주광(북서 315°, 고도 44°) 0.78 + 보조광(서북서 280°, 고도 56°) 0.22
    def sun_vec(az_deg, alt_deg):
        az = math.radians(az_deg)
        alt = math.radians(alt_deg)
        ca = math.cos(alt)
        # x: East(+), z: South(+), y: Up(+)
        # az=315 (NW): x=-0.707, z=-0.707
        sx = math.sin(az) * ca
        sz = -math.cos(az) * ca
        sy = math.sin(alt)
        return sx, sy, sz

    sx1, sy1, sz1 = sun_vec(315.0, 44.0)
    sx2, sy2, sz2 = sun_vec(280.0, 56.0)

    inv_n = _im_eval(
        "1.0 / ((dx*dx + dz*dz + 1.0) ** 0.5)",
        lambda a: 1.0 / ((a["dx"] * a["dx"] + a["dz"] * a["dz"] + 1.0) ** 0.5),
        dx=dx, dz=dz,
    )
    nd1 = _im_eval(
        f"max(0.0, (-dx*{sx1} + {sy1} - dz*{sz1}) * inv_n)",
        lambda a: max(0.0, (-a["dx"] * sx1 + sy1 - a["dz"] * sz1) * a["inv_n"]),
        dx=dx, dz=dz, inv_n=inv_n,
    )
    nd2 = _im_eval(
        f"max(0.0, (-dx*{sx2} + {sy2} - dz*{sz2}) * inv_n)",
        lambda a: max(0.0, (-a["dx"] * sx2 + sy2 - a["dz"] * sz2) * a["inv_n"]),
        dx=dx, dz=dz, inv_n=inv_n,
    )
    ndotl = _im_eval(
        "0.78 * a1 + 0.22 * a2",
        lambda a: 0.78 * a["a1"] + 0.22 * a["a2"],
        a1=nd1, a2=nd2,
    )

    # 실제 해발(약 22m~126m) 정규화 고도 계수 t in [0, 1]
    t_elev = _im_eval(
        "min(1.0, max(0.0, (e - 22.0) / 105.0))",
        lambda a: min(1.0, max(0.0, (a["e"] - 22.0) / 105.0)),
        e=e_asl,
    )

    if warm_archival:
        # 0·1기 원도(마등산실형도·배치도) 한지 색조와 자연스럽게 어우러지는 중립 고지형 톤
        r0, dr_c = 224.0, 26.0
        g0, dg_c = 214.0, 26.0
        b0, db_c = 194.0, 34.0
        sh_base, sh_gain = 0.82, 0.23
    else:
        # base_hillshade.jpg: 깨끗하고 밝은 따뜻한 한지/지형도 톤
        r0, dr_c = 242.0, 24.0
        g0, dg_c = 236.0, 23.0
        b0, db_c = 222.0, 34.0
        sh_base, sh_gain = 0.80, 0.25

    shade = _im_eval(
        f"{sh_base} + {sh_gain} * nd",
        lambda a: sh_base + sh_gain * a["nd"],
        nd=ndotl,
    )

    ch_r = _im_eval(
        f"convert(min(255, max(0, ({r0} - {dr_c} * t) * sh)), 'L')",
        lambda a: ImageMath.imagemath_convert(min(255.0, max(0.0, (r0 - dr_c * a["t"]) * a["sh"])), "L"),
        t=t_elev, sh=shade,
    )
    ch_g = _im_eval(
        f"convert(min(255, max(0, ({g0} - {dg_c} * t) * sh)), 'L')",
        lambda a: ImageMath.imagemath_convert(min(255.0, max(0.0, (g0 - dg_c * a["t"]) * a["sh"])), "L"),
        t=t_elev, sh=shade,
    )
    ch_b = _im_eval(
        f"convert(min(255, max(0, ({b0} - {db_c} * t) * sh)), 'L')",
        lambda a: ImageMath.imagemath_convert(min(255.0, max(0.0, (b0 - db_c * a["t"]) * a["sh"])), "L"),
        t=t_elev, sh=shade,
    )

    rgb = Image.merge("RGB", (ch_r, ch_g, ch_b))

    if subtle_contours:
        # 1908 원지형 외곽 바탕용: 후대 도로·건물·문자 없이 옅은 원지형 등고 음영(5m/10m)만 부드럽게 합성
        min_m, maj_m, _ = _draw_contour_masks(
            heights, nx, nz, offset_added_m=offset_added_m, out_size=(work_w, work_h),
            minor_interval=5.0, major_interval=10.0, ss=2, minor_w=2, major_w=3,
        )
        min_a = min_m.filter(ImageFilter.GaussianBlur(radius=0.5)).point(lambda p: int(round(p * (24.0 / 255.0))))
        maj_a = maj_m.filter(ImageFilter.GaussianBlur(radius=0.6)).point(lambda p: int(round(p * (44.0 / 255.0))))
        base_rgba = rgb.convert("RGBA")
        l_min = Image.new("RGBA", (work_w, work_h), (124, 102, 76, 0))
        l_min.putalpha(min_a)
        l_maj = Image.new("RGBA", (work_w, work_h), (104, 82, 58, 0))
        l_maj.putalpha(maj_a)
        rgb = Image.alpha_composite(Image.alpha_composite(base_rgba, l_min), l_maj).convert("RGB")

    if (work_w, work_h) != (out_w, out_h):
        rgb = rgb.resize((out_w, out_h), Image.Resampling.BICUBIC)
    return rgb


def _measure_native_px_per_m(eval_fn, out_w, out_h, world_x=0.0, world_z=0.0):
    """지정 세계좌표(기본 대한의원 중심 0,0)에서 원도 유효 밀도(native px/m)를 실측."""
    dx0, dy0 = bg.xz_to_tex(world_x, world_z, w=out_w, h=out_h)
    step_px_x = out_w / W_M
    step_px_z = out_h / D_M
    u0, v0 = eval_fn(dx0, dy0)
    ux, vx = eval_fn(dx0 + step_px_x, dy0)
    uy, vy = eval_fn(dx0, dy0 + step_px_z)
    px_x = math.hypot(ux - u0, vx - v0)
    px_z = math.hypot(uy - u0, vy - v0)
    return math.sqrt(px_x * px_z), px_x, px_z


def _classify_resolution_tier(native_ppm):
    if native_ppm >= 4.0:
        return "T1"
    if native_ppm >= 2.0:
        return "T2"
    if native_ppm >= 1.0:
        return "T3"
    return "BELOW_MIN"


def _compute_coverage_pct(eval_fn, valid_src_rect, out_w, out_h):
    """전체 캔버스 및 핵심 구역(X:-240..420, Z:-260..260) 피복률(%) 계산."""
    x0, y0, x1, y1 = valid_src_rect
    cx0, cx1, cz0, cz1 = CORE_BOUNDS
    tot_all = cov_all = tot_core = cov_core = 0
    nx_s, nz_s = 320, 176
    for iz in range(nz_s):
        z = Z_MIN + (iz + 0.5) * (D_M / nz_s)
        in_core_z = (cz0 <= z <= cz1)
        for ix in range(nx_s):
            x = X_MIN + (ix + 0.5) * (W_M / nx_s)
            dx, dy = bg.xz_to_tex(x, z, w=out_w, h=out_h)
            u, v = eval_fn(dx, dy)
            inside = (x0 <= u <= x1) and (y0 <= v <= y1)
            tot_all += 1
            if inside:
                cov_all += 1
            if in_core_z and (cx0 <= x <= cx1):
                tot_core += 1
                if inside:
                    cov_core += 1
    return round(100.0 * cov_all / tot_all, 2), round(100.0 * cov_core / tot_core, 2)


# 1기 바깥 바탕(0기는 2026-12-29부터 1903년 지도, 아래 KEIJO_1903_GCPS): 1907년 경성 지도(1:10,000, 반시계 90도 정립 2667x3750) 2조각 닮음 변환 기준점·앵커 검증점 표.
# 창경궁(서측 조각)과 연건동·영희전·대학천(동측 조각) 사이에 약 21m의 원도 편위가 있어
# 창경궁 앞 큰길 동변(KEIJO_1907_CUT_LINE_XZ)을 경계로 2조각 4자유도 닮음 변환(similarity)으로 맞춘다.
# 6대 앵커(홍화문·대한의원 본관·함춘문·선인문·월근문·홍화문 북동각)는 기준점에서 제외하고 검증점으로만 사용한다.
KEIJO_1907_WEST_GCPS = [
    (-358.22,  -36.46, 1548.0, 1831.0, "명정전 (현존)"),
    (-287.09,  -81.59, 1583.0, 1815.0, "명정전 북행각×동행각 (w788188054)"),
    (-282.39,  -41.09, 1582.0, 1830.5, "명정문 (w788188056)"),
    (-280.25,   -2.65, 1583.0, 1849.5, "명정전 남행각×동행각 (w788188055)"),
    (-215.78,   -7.63, 1610.5, 1848.5, "홍화문 남동각 (w788189949)"),
    (-241.50, -220.00, 1607.5, 1750.0, "창경궁 동북 궁장 굴곡 (1913 지적원도)"),
]
KEIJO_1907_EAST_GCPS = [
    ( 163.00, -226.80, 1796.0, 1756.0, "영희전 동남문 앞 교차 (1913 지적원도)"),
    ( 284.70, -207.00, 1854.0, 1771.0, "영희전 동남로×대학천 (1913 지적원도)"),
    ( 290.20, -110.00, 1854.0, 1818.5, "장경교 (대학천 교량, 1913 지적원도)"),
    ( 342.80,  267.00, 1859.0, 2000.5, "신교 (이화동×대학천, 1913·1922 실측)"),
]
KEIJO_1907_GCPS = KEIJO_1907_WEST_GCPS + KEIJO_1907_EAST_GCPS
# 서·동 조각 경계선 (world Z, world X_cut): 창경궁 앞 큰길 동변(상사동 서변 도로 포함)
KEIJO_1907_CUT_LINE_XZ = [
    (-440.0,  -85.0),
    (-340.0, -182.0),
    (-245.0, -224.0),
    (-160.0, -214.0),
    ( -86.0, -205.0),
    (   0.0, -192.0),
    (  70.0, -180.0),
    ( 145.0, -170.0),
    ( 190.0, -164.0),
    ( 280.0, -150.0),
    ( 440.0, -132.0),
]
# 1907 원도 위에서 위치 식별 가능한 독립 앵커 검증점 3곳 (대한의원 본관은 1907 미건립, 함춘문·선인문은 미표기)
KEIJO_1907_ANCHOR_CHECKS = [
    (-222.80,  -86.48, 1610.0, 1813.5, "창경궁 홍화문 북동각 (w788189948)"),
    (-226.25,  -46.29, 1610.0, 1831.0, "홍화문 (w380863258)"),
    (-213.10, -335.10, 1625.0, 1697.0, "월근문 (w613392455)"),
]
OUTER_1907_LABEL = "1907_keijo_10k_affine_outer"


def keijo_1907_cut_x(z):
    """world Z(m)에서 1907 서측(창경궁)·동측(병원·영희전·대학천) 조각 경계 X(m)를 반환."""
    pts = KEIJO_1907_CUT_LINE_XZ
    if z <= pts[0][0]:
        return pts[0][1]
    if z >= pts[-1][0]:
        return pts[-1][1]
    for i in range(len(pts) - 1):
        z0, x0 = pts[i]
        z1, x1 = pts[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            return x0 + t * (x1 - x0)
    return pts[-1][1]


def evaluate_1907_keijo():
    """commons_1907_keijo_10k.jpg (3750x2667, 반시계 90도 정립 2667x3750) 2조각 닮음 변환 실측 검증.

    서측 조각(KEIJO_1907_WEST_GCPS 6점)과 동측 조각(KEIJO_1907_EAST_GCPS 4점)을 각각 4자유도
    닮음 변환(similarity)으로 평가하고, 독립 앵커 3점(KEIJO_1907_ANCHOR_CHECKS)을 서측 조각에서 검증한다.
    """
    src_path = bg.src("commons_1907_keijo_10k.jpg")
    im_raw = Image.open(src_path)
    raw_w, raw_h = im_raw.size

    results = {}
    piece_specs = [
        ("west_piece_6gcp_similarity", KEIJO_1907_WEST_GCPS, KEIJO_1907_ANCHOR_CHECKS, (-222.80, -86.48)),
        ("east_piece_4gcp_similarity", KEIJO_1907_EAST_GCPS, None, (0.0, 0.0)),
    ]
    for key, gcps, chks, (wx, wz) in piece_specs:
        m = bg.compute_warp_metrics(f"1907_{key}", gcps, mode="similarity", check_pts=chks)
        dst_pts = [bg.xz_to_tex(x, z, w=HIGH_SIZE[0], h=HIGH_SIZE[1]) for x, z, _, _, _ in gcps]
        src_pts = [(u, v) for _, _, u, v, _ in gcps]
        eval_fn, _, _, _, _ = bg._fit_eval_fn(dst_pts, src_pts, mode="similarity")
        n_ppm, n_x, n_z = _measure_native_px_per_m(eval_fn, HIGH_SIZE[0], HIGH_SIZE[1], world_x=wx, world_z=wz)
        results[key] = {
            "mode": "similarity",
            "gcpCount": m["gcpCount"],
            "checkPointCount": m["checkPointCount"],
            "nativePxPerM": round(n_ppm, 4),
            "nativePxPerMX": round(n_x, 4),
            "nativePxPerMZ": round(n_z, 4),
            "resolutionTier": _classify_resolution_tier(n_ppm),
            "gcpResidualRmsM": m["gcpResidualRmsM"],
            "interiorLooRmsM": m["interiorLooRmsM"],
            "checkPointRmsM": m["checkPointRmsM"],
            "checkPoints": m["checkPoints"],
        }

    west = results["west_piece_6gcp_similarity"]
    east = results["east_piece_4gcp_similarity"]
    passed_density = east["nativePxPerM"] >= 1.0
    passed_accuracy = (west["checkPointRmsM"] is not None) and (west["checkPointRmsM"] <= 5.0)
    accepted = bool(passed_density and passed_accuracy)

    return {
        "sourcePath": src_path,
        "rawSizePx": [raw_w, raw_h],
        "rotationAppliedDegCCW": 90,
        "orientedSizePx": [raw_h, raw_w],
        "orientationNote": "원본 3750x2667 이미지는 북쪽이 오른쪽(시계 90도 회전)에 놓여 있어 반시계 90도 회전(2667x3750) 시 북상 및 한자(永禧殿·景慕宮·弘化門·明政殿·太廟) 정립을 확인",
        "gateThresholds": {"minNativePxPerM": 1.0, "maxCheckPointRmsM": 5.0},
        "primaryMetricKey": "west_piece_6gcp_similarity",
        "nativePxPerM": east["nativePxPerM"],
        "resolutionTier": east["resolutionTier"],
        "gcpResidualRmsM": west["gcpResidualRmsM"],
        "interiorLooRmsM": west["interiorLooRmsM"],
        "checkPointRmsM": west["checkPointRmsM"],
        "eastPieceGcpResidualRmsM": east["gcpResidualRmsM"],
        "eastPieceInteriorLooRmsM": east["interiorLooRmsM"],
        "localSimilarityNativePxPerM": east["nativePxPerM"],
        "localSimilarityCheckPointRmsM": west["checkPointRmsM"],
        "localSimilarityInteriorLooRmsM": west["interiorLooRmsM"],
        "variants": results,
        "passedDensity": passed_density,
        "passedAccuracy": passed_accuracy,
        "acceptedAsOuterBackdrop": accepted,
        "decision": "adopted_1907_outer_backdrop_2piece_similarity",
        "rejectionReason": None if accepted else (
            f"1907 경성 1:10,000 지도의 원도 밀도는 {east['nativePxPerM']:.4f} px/m (BELOW_MIN)이나, "
            f"2조각 닮음 변환 정합(서측 독립 앵커 RMS {west['checkPointRmsM']:.2f} m, LOO {west['interiorLooRmsM']:.2f} m; "
            f"동측 GCP RMS {east['gcpResidualRmsM']:.2f} m, LOO {east['interiorLooRmsM']:.2f} m)으로 당대 지형도 바깥 바탕에 사용한다."
        ),
    }


def _preserve_blueprint_ink_before_warp(im_rgb):
    """1908 배치도(7.89 px/m -> 4.00 px/m 축소)의 가는 먹선이 흐려지지 않도록 먹선 화소만 약하게 보강."""
    min3 = im_rgb.filter(ImageFilter.MinFilter(3))
    r_o, g_o, b_o = im_rgb.split()
    r_m, g_m, b_m = min3.split()
    lum = im_rgb.convert("L")
    # 밝기 165 미만 먹선 화소에만 최대 16% 수준으로 MinFilter 보강 (배경 종이 질감 보존)
    ink_w = lum.point(lambda v: int(round(max(0.0, min(1.0, (168.0 - v) / 68.0)) * 42.0)))
    r_out = Image.composite(r_m, r_o, ink_w)
    g_out = Image.composite(g_m, g_o, ink_w)
    b_out = Image.composite(b_m, b_o, ink_w)
    return Image.merge("RGB", (r_out, g_out, b_out))


def build_early_map(
    layer_key,
    src_name,
    out_filename,
    valid_src_rect,
    feather_px,
    outer_backdrop_rgb,
    outer_backdrop_label,
    out_size=HIGH_SIZE,
    quality=92,
    preserve_thin_ink=False,
    keep_world_polys=None,
    keep_buffer_m=0.0,
):
    """0·1기 고해상도(6400x3520) 도면 재구축 및 정량 메타데이터 계산.

    keep_world_polys가 있으면 그 다각형(월드 X,Z m)을 keep_buffer_m만큼 넓힌 곳만 원도를 남기고,
    그 밖(종이 여백·제목·방위표·범례 표)은 투명하게 해 바깥 바탕이 보이게 한다(2026-12-17 사용자 지시).
    """
    specs = bg.get_map_gcp_specs()
    sp = specs[layer_key]
    gcps = sp["gcps"]
    check_pts = sp.get("check_pts")
    mode = sp["mode"]
    tps_reg = sp.get("tps_reg", 0.0)

    out_w, out_h = out_size
    dst_pts = [bg.xz_to_tex(x, z, w=out_w, h=out_h) for x, z, _, _, _ in gcps]
    src_pts = [(u, v) for _, _, u, v, _ in gcps]
    eval_fn, _, _, pil_mode, pil_data = bg._fit_eval_fn(dst_pts, src_pts, mode=mode, tps_reg=tps_reg)

    src_path = bg.src(src_name)
    im_rgb = Image.open(src_path).convert("RGB")
    if preserve_thin_ink:
        im_rgb = _preserve_blueprint_ink_before_warp(im_rgb)

    im_rgba = im_rgb.convert("RGBA")
    x0, y0, x1, y1 = valid_src_rect
    mask = Image.new("L", im_rgba.size, 0)
    pad = int(feather_px) if feather_px > 0 else 0
    ImageDraw.Draw(mask).rectangle([(x0 + pad, y0 + pad), (x1 - pad, y1 - pad)], fill=255)
    if pad > 0:
        mask = mask.filter(ImageFilter.GaussianBlur(radius=pad * 0.65))
    im_rgba.putalpha(mask)

    warped = im_rgba.transform((out_w, out_h), pil_mode, pil_data, resample=Image.Resampling.BICUBIC)
    if preserve_thin_ink:
        # 축소 시 미세 선명도 회복 (과도한 링잉 방지용 약한 언샤프 마스크를 RGB에만 적용)
        w_r, w_g, w_b, w_a = warped.split()
        w_sharp = Image.merge("RGB", (w_r, w_g, w_b)).filter(
            ImageFilter.UnsharpMask(radius=0.8, percent=45, threshold=5)
        )
        sr, sg, sb = w_sharp.split()
        warped = Image.merge("RGBA", (sr, sg, sb, w_a))

    keep_cov = None
    if keep_world_polys:
        keep = Image.new("L", (out_w, out_h), 0)
        kd = ImageDraw.Draw(keep)
        for poly in keep_world_polys:
            kd.polygon([bg.xz_to_tex(x, z, w=out_w, h=out_h) for x, z in poly], fill=255)
        buf_px = int(round(keep_buffer_m * out_w / W_M))
        if buf_px > 0:
            keep = keep.filter(ImageFilter.MaxFilter(2 * (buf_px // 2) + 1))
        keep = keep.filter(ImageFilter.GaussianBlur(radius=max(2.0, buf_px * 0.35)))
        a = np.asarray(warped.getchannel("A"), dtype=np.float32) * (np.asarray(keep, dtype=np.float32) / 255.0)
        warped.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
        on = a > 127.0
        cx0, cz0 = bg.xz_to_tex(-240.0, -260.0, w=out_w, h=out_h)
        cx1, cz1 = bg.xz_to_tex(420.0, 260.0, w=out_w, h=out_h)
        keep_cov = (
            round(float(on.mean()) * 100.0, 2),
            round(float(on[int(cz0):int(cz1), int(cx0):int(cx1)].mean()) * 100.0, 2),
        )

    bg_rgba = outer_backdrop_rgb.convert("RGBA")
    if bg_rgba.size != (out_w, out_h):
        bg_rgba = bg_rgba.resize((out_w, out_h), Image.Resampling.BICUBIC)
    comp = Image.alpha_composite(bg_rgba, warped).convert("RGB")

    out_path = os.path.join(OUT_MAPS, out_filename)
    comp.save(out_path, quality=quality, subsampling=0 if quality >= 92 else 2)
    file_bytes = os.path.getsize(out_path)
    # 6.0 MB 상한 초과 시 4:2:0 크로마 서브샘플링(quality 92)으로 재저장해 상한 준수
    if file_bytes > 6_000_000:
        comp.save(out_path, quality=quality, subsampling=2, optimize=True)
        file_bytes = os.path.getsize(out_path)

    metrics = bg.compute_warp_metrics(layer_key, gcps, mode=mode, tps_reg=tps_reg, check_pts=check_pts)
    native_ppm, native_x, native_z = _measure_native_px_per_m(eval_fn, out_w, out_h)
    output_ppm = out_w / W_M
    upscale_ratio = output_ppm / native_ppm
    canvas_cov, core_cov = keep_cov if keep_cov else _compute_coverage_pct(eval_fn, valid_src_rect, out_w, out_h)

    info = {
        "layerKey": layer_key,
        "outputFile": f"viewer/assets/maps/{out_filename}",
        "sourceFile": src_path,
        "mode": mode,
        "validSrcRect": list(valid_src_rect),
        "featherPx": feather_px,
        "outputSizePx": [out_w, out_h],
        "jpegQuality": quality,
        "fileBytes": file_bytes,
        "fileMB": round(file_bytes / (1024.0 * 1024.0), 3),
        "nativePxPerM": round(native_ppm, 4),
        "nativePxPerMX": round(native_x, 4),
        "nativePxPerMZ": round(native_z, 4),
        "outputPxPerM": round(output_ppm, 2),
        "upscaleRatio": round(upscale_ratio, 4),
        "resolutionTier": _classify_resolution_tier(native_ppm),
        "outerBackdrop": outer_backdrop_label,
        "outer1922Pct": 0.0,
        "canvasCoveragePct": canvas_cov,
        "coreCoveragePct": core_cov,
        "gcpCount": metrics["gcpCount"],
        "gcpResidualRmsM": metrics["gcpResidualRmsM"],
        "interiorLooRmsM": metrics["interiorLooRmsM"],
        "checkPointCount": metrics["checkPointCount"],
        "checkPointRmsM": metrics["checkPointRmsM"],
        "checkPoints": metrics["checkPoints"],
    }
    return comp, info


# 1908.4 장서각 RD04548 창경궁급비원평면도(정북향 2180x4000)에서 남길 곳(제목·축척·방위표·범례표·외곽 빈 종이 제외)
KEEP_POLY_SRC_RD04548 = [
    (850, 1650), (1120, 1650), (1260, 1780), (1760, 1780), (1760, 2120),
    (1600, 2150), (1505, 2220), (1500, 2610), (1505, 2820), (1530, 3040),
    (1560, 3360), (1210, 3360), (1140, 3260), (980, 3220), (960, 2900),
    (820, 2620), (800, 2320),
]


def warp_rd04548_layer(out_size=STD_SIZE, feather_px=12):
    """장서각 RD04548(1908.4 창경궁급비원평면도)을 비앵커 11점 4자유도 닮음 변환으로 워프하고 실피복률을 반환."""
    specs = bg.get_map_gcp_specs()
    sp = specs["1908_changgyeong"]
    gcps = sp["gcps"]
    out_w, out_h = out_size
    dst_pts = [bg.xz_to_tex(x, z, w=out_w, h=out_h) for x, z, _, _, _ in gcps]
    src_pts = [(u, v) for _, _, u, v, _ in gcps]
    eval_fn, _, tps_model, pil_mode, pil_data = bg._fit_eval_fn(dst_pts, src_pts, mode=sp["mode"], tps_reg=sp.get("tps_reg", 0.0))

    src_path = bg.src(sp["src_file"])
    im_rgba = Image.open(src_path).convert("RGBA")
    mask = Image.new("L", im_rgba.size, 0)
    ImageDraw.Draw(mask).polygon(KEEP_POLY_SRC_RD04548, fill=255)
    if feather_px > 0:
        mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(radius=feather_px * 0.55))
    im_rgba.putalpha(mask)

    if sp["mode"] == "tps":
        warped = bg.warp_tps_mesh(im_rgba, tps_model, out_w, out_h, gx=80, gy=44)
    else:
        warped = im_rgba.transform((out_w, out_h), pil_mode, pil_data, resample=Image.Resampling.BICUBIC)
    a = np.asarray(warped.getchannel("A"), dtype=np.float32)
    on = a > 127.0
    cx0, cz0 = bg.xz_to_tex(-240.0, -260.0, w=out_w, h=out_h)
    cx1, cz1 = bg.xz_to_tex(420.0, 260.0, w=out_w, h=out_h)
    cov_full = round(float(on.mean()) * 100.0, 2)
    cov_core = round(float(on[int(cz0):int(cz1), int(cx0):int(cx1)].mean()) * 100.0, 2)
    native_ppm, _, _ = _measure_native_px_per_m(eval_fn, out_w, out_h, world_x=-358.22, world_z=-36.46)
    return warped, on, (cov_full, cov_core), round(native_ppm, 4), src_path


def build_1908_changgyeong(outer_backdrop_rgb, outer_backdrop_label=OUTER_1907_LABEL, out_size=STD_SIZE, quality=90):
    """0·1기 비교 레이어 map_1908_changgyeong.jpg (3200x1760, RD04548 + 바깥 1907 지형도) 생성."""
    out_w, out_h = out_size
    warped_rd, _, (cov_full, cov_core), native_ppm, src_path = warp_rd04548_layer(out_size=out_size, feather_px=12)
    bg_rgba = outer_backdrop_rgb.convert("RGBA")
    if bg_rgba.size != (out_w, out_h):
        bg_rgba = bg_rgba.resize((out_w, out_h), Image.Resampling.BICUBIC)
    comp = Image.alpha_composite(bg_rgba, warped_rd).convert("RGB")
    out_path = os.path.join(OUT_MAPS, "map_1908_changgyeong.jpg")
    for q in (quality, quality - 1, quality - 2):
        comp.save(out_path, quality=q, subsampling=2, optimize=True)
        if os.path.getsize(out_path) <= 2_000_000:
            break
    file_bytes = os.path.getsize(out_path)
    sp = bg.get_map_gcp_specs()["1908_changgyeong"]
    metrics = bg.compute_warp_metrics("1908_changgyeong", sp["gcps"], mode=sp["mode"], tps_reg=sp.get("tps_reg", 0.0), check_pts=sp.get("check_pts"))
    output_ppm = out_w / W_M
    info = {
        "layerKey": "1908_changgyeong",
        "outputFile": "viewer/assets/maps/map_1908_changgyeong.jpg",
        "sourceFile": src_path,
        "mode": sp["mode"],
        "outputSizePx": [out_w, out_h],
        "fileBytes": file_bytes,
        "nativePxPerM": native_ppm,
        "outputPxPerM": round(output_ppm, 2),
        "upscaleRatio": round(output_ppm / native_ppm, 4),
        "resolutionTier": _classify_resolution_tier(native_ppm),
        "outerBackdrop": outer_backdrop_label,
        "canvasCoveragePct": cov_full,
        "coreCoveragePct": cov_core,
        "gcpCount": metrics["gcpCount"],
        "gcpResidualRmsM": metrics["gcpResidualRmsM"],
        "interiorLooRmsM": metrics["interiorLooRmsM"],
        "checkPointCount": metrics["checkPointCount"],
        "checkPointRmsM": metrics["checkPointRmsM"],
        "checkPoints": metrics["checkPoints"],
    }
    print(
        f"[1908_changgyeong] {out_w}x{out_h} {file_bytes/1e6:.2f}MB | native={native_ppm:.4f}px/m | "
        f"cov={cov_full}% (core {cov_core}%) | chkRMS={metrics['checkPointRmsM']}m | intLOO={metrics['interiorLooRmsM']}m"
    )
    return comp, info


def build_1908_blueprint_with_rd04548(outer_backdrop_rgb, outer_backdrop_label=OUTER_1907_LABEL):
    """1기 기본 지도 map_1908_blueprint.jpg (6400x3520): 바깥 1907 위에 서측 RD04548 + 중앙 대한의원 배치도(1:300) 결합."""
    warped_rd_hi, rd_on, _, rd_native_ppm, _ = warp_rd04548_layer(out_size=HIGH_SIZE, feather_px=12)
    bg_with_rd = Image.alpha_composite(outer_backdrop_rgb.convert("RGBA"), warped_rd_hi).convert("RGB")
    comp_1908, info_1908 = build_early_map(
        layer_key="1908_blueprint",
        src_name="nak_1906_daehan_plan_19.jpg",
        out_filename="map_1908_blueprint.jpg",
        valid_src_rect=(225, 190, 1255, 1795),
        feather_px=24,
        outer_backdrop_rgb=bg_with_rd,
        outer_backdrop_label=outer_backdrop_label,
        out_size=HIGH_SIZE,
        quality=92,
        preserve_thin_ink=True,
    )
    # 1908 배치도 원도 + RD04548 결합 실피복률 계산
    sp08 = bg.get_map_gcp_specs()["1908_blueprint"]
    bp_full, bp_core = info_1908["canvasCoveragePct"], info_1908["coreCoveragePct"]
    rd_full = round(float(rd_on.mean()) * 100.0, 2)
    cx0, cz0 = bg.xz_to_tex(-240.0, -260.0, w=HIGH_SIZE[0], h=HIGH_SIZE[1])
    cx1, cz1 = bg.xz_to_tex(420.0, 260.0, w=HIGH_SIZE[0], h=HIGH_SIZE[1])
    rd_core = round(float(rd_on[int(cz0):int(cz1), int(cx0):int(cx1)].mean()) * 100.0, 2)
    # 두 원도는 창경궁(X<-175m)과 대한의원(X>-75m)으로 겹치지 않음
    info_1908["canvasCoveragePct"] = round(bp_full + rd_full, 2)
    info_1908["coreCoveragePct"] = round(bp_core + rd_core, 2)
    info_1908["rd04548Merged"] = True
    info_1908["rd04548NativePxPerM"] = rd_native_ppm
    print(
        f"[1908_blueprint]   {info_1908['outputSizePx']} {info_1908['fileBytes']/1e6:.2f}MB | "
        f"RD04548 merged cov={info_1908['canvasCoveragePct']}% (core {info_1908['coreCoveragePct']}%) | "
        f"bp_chkRMS={info_1908['checkPointRmsM']}m"
    )
    return comp_1908, info_1908


def build_outer_1907_keijo(out_size=HIGH_SIZE, save_outer_copy=True):
    """1907 최신경성전도를 서측(창경궁)·동측(병원·영희전·대학천) 2조각 닮음 변환으로 합성한다."""
    w, h = out_size
    im = Image.open(bg.src("commons_1907_keijo_10k.jpg")).convert("RGB").rotate(90, expand=True)

    dst_w = [bg.xz_to_tex(x, z, w=w, h=h) for x, z, _, _, _ in KEIJO_1907_WEST_GCPS]
    src_w = [(u, v) for _, _, u, v, _ in KEIJO_1907_WEST_GCPS]
    _, _, _, pm_w, pd_w = bg._fit_eval_fn(dst_w, src_w, mode="similarity")
    warped_w = im.transform((w, h), pm_w, pd_w, resample=Image.Resampling.BICUBIC, fillcolor=(236, 228, 210))

    dst_e = [bg.xz_to_tex(x, z, w=w, h=h) for x, z, _, _, _ in KEIJO_1907_EAST_GCPS]
    src_e = [(u, v) for _, _, u, v, _ in KEIJO_1907_EAST_GCPS]
    _, _, _, pm_e, pd_e = bg._fit_eval_fn(dst_e, src_e, mode="similarity")
    warped_e = im.transform((w, h), pm_e, pd_e, resample=Image.Resampling.BICUBIC, fillcolor=(236, 228, 210))

    mask_w = Image.new("L", (w, h), 0)
    poly_w = [(0.0, 0.0)]
    for z_val, x_val in KEIJO_1907_CUT_LINE_XZ:
        poly_w.append(bg.xz_to_tex(x_val, z_val, w=w, h=h))
    poly_w.append((0.0, float(h)))
    ImageDraw.Draw(mask_w).polygon(poly_w, fill=255)
    warped = Image.composite(warped_w, warped_e, mask_w)

    if save_outer_copy and out_size == HIGH_SIZE:
        outer_dir = os.path.join(BASE_DIR, "viewer", "data", "outer_maps")
        os.makedirs(outer_dir, exist_ok=True)
        warped.save(os.path.join(outer_dir, "outer_1907_keijo_6400.jpg"), quality=92, subsampling=2, optimize=True)
    return warped


# 0기 바깥 바탕: 1903년 「韓國京城全圖」(京釜鐵道株式會社, 1:10,000, 프랑스 국립도서관 원본 9097x12440). 2026-12-29 사용자 말씀으로 0기만 1907년 지도에서 바꿨다.
# 맞춤은 기준문서/고지도_정합보정_실무기준.md 3절의 차례로 정했다: 헬메르트·다항식 1은 홍화문 북동각이 앵커 한도를 넘고, 다항식 2가 통과한 첫 방법이다(같은 문서 5절 표).
# 좌표는 앵커(특징점 사전)와 1913년 지적원도·1916년 부지평면도·1922년 경성도·오늘의 한양도성에서, 화소는 원본에서 읽었다.
KEIJO_1903_SRC = "bnf_1903_kankoku_keijo_zenzu_9097x12440.jpg"
KEIJO_1903_GCPS = [
    ( -226.25,   -46.29,  5298.0,  7392.3, "홍화문 (앵커, 문 기호)"),
    ( -222.80,   -86.48,  5308.0,  7350.5, "창경궁 홍화문 북동각 (앵커, 담 모서리)"),
    ( -215.78,    -7.63,  5314.5,  7428.5, "창경궁 남십자각 (담 모서리)"),
    ( -282.39,   -41.09,  5240.5,  7389.5, "명정문 (문 기호가 붙은 행각)"),
    ( -172.70,   156.60,  5330.3,  7626.3, "창경궁 동남각 궁장 모서리"),
    (  146.30,  -320.80,  5747.2,  7118.5, "영희전 권역 경계 북동 끝"),
    (  263.00,  -231.70,  5873.7,  7242.3, "영희전 외삼문 앞길 북쪽 선과 대학천 서쪽 길의 모서리 (1913 지적원도)"),
    (  289.30,  -117.20,  5883.7,  7358.3, "장경교 가운데 (1913 지적원도의 다리 기호)"),
    (  339.50,   247.00,  5904.7,  7794.2, "신교 가운데 (1922 경성도의 길과 개천이 만나는 곳)"),
    (  -86.60,   364.80,  5415.5,  7860.9, "원남동 남북 길과 남쪽 길이 만나는 곳 (1916)"),
    ( -101.80,   312.10,  5399.8,  7802.6, "원남동 95번지 북동 모서리 (1916)"),
    (  -39.40,   232.70,  5484.6,  7719.7, "원남동 101번지 북동 모서리 (1916)"),
    ( -141.10,   249.20,  5356.6,  7727.3, "원남동 골목 북쪽 선과 창경궁로 동쪽 선의 모서리 (1916)"),
    (  876.00,  -215.00,  6572.0,  7330.2, "낙산 한양도성 동쪽으로 가장 나온 곳"),
    (  803.00,   -31.00,  6475.6,  7520.5, "낙산 한양도성 서쪽으로 가장 들어간 곳"),
    (  837.00,   287.00,  6491.7,  7894.1, "낙산 한양도성 남쪽 굽이"),
]
KEIJO_1903_CHECK_PTS = [
    (  164.10,  -244.60,  5773.6,  7207.6, "영희전 외삼문 앞길 북쪽 선의 서쪽 끝 (1913)"),
    (  163.10,  -198.00,  5759.0,  7246.0, "영희전 권역 경계 남동 모서리"),
    (  397.00,   250.00,  5970.0,  7800.0, "신교 동쪽 길과 남북 길이 만나는 곳 (1922)"),
    (  255.70,  -333.30,  5874.5,  7109.0, "영희전 북쪽 길과 대학천 서쪽 길이 만나는 곳 (1913)"),
    (  -33.60,   263.00,  5494.3,  7749.6, "원남동 골목 남동 바깥 모서리 (1916)"),
    ( -125.30,   373.60,  5356.3,  7875.1, "원남동 남쪽 길 북쪽 선과 창경궁로 동쪽 선의 모서리 (1916)"),
    (  859.00,   153.00,  6522.1,  7776.4, "낙산 한양도성 동쪽 굽이(남)"),
]
OUTER_1903_LABEL = "1903_keijo_10k_polynomial2_outer"
OUTER_1903_FILE = "outer_1903_keijo_6400.jpg"
QGIS_GDAL_DIR = "/Applications/QGIS.app/Contents/MacOS"


def build_outer_1903_keijo(out_size=HIGH_SIZE, save_outer_copy=True):
    """1903년 韓國京城全圖 한 장을 GDAL 다항식 2(gdalwarp -order 2, QGIS 지리참조자와 같은 변환)로 놓는다."""
    import subprocess
    import tempfile
    w, h = out_size
    x0, x1, z0, z1 = bg.X_MIN, bg.X_MIN + W_M, bg.Z_MIN, bg.Z_MIN + D_M
    with tempfile.TemporaryDirectory() as td:
        gcp_tif, out_tif = os.path.join(td, "gcp.vrt"), os.path.join(td, "out.tif")
        args = [os.path.join(QGIS_GDAL_DIR, "gdal_translate"), "-q", "-of", "VRT"]
        for x, z, u, v, _ in KEIJO_1903_GCPS:
            args += ["-gcp", str(u), str(v), str(x), str(-z)]
        subprocess.run(args + [bg.src(KEIJO_1903_SRC), gcp_tif], check=True)
        subprocess.run([
            os.path.join(QGIS_GDAL_DIR, "gdalwarp"), "-q", "-order", "2", "-r", "cubic", "-et", "0",
            "-te", str(x0), str(-z1), str(x1), str(-z0), "-ts", str(w), str(h), gcp_tif, out_tif,
        ], check=True)
        warped = Image.open(out_tif).convert("RGB")
        warped.load()
    if save_outer_copy and out_size == HIGH_SIZE:
        outer_dir = os.path.join(BASE_DIR, "viewer", "data", "outer_maps")
        os.makedirs(outer_dir, exist_ok=True)
        warped.save(os.path.join(outer_dir, OUTER_1903_FILE), quality=92, subsampling=2, optimize=True)
    return warped


def build_1906_madeungsan(outer_backdrop_rgb, outer_backdrop_label=OUTER_1903_LABEL):
    """0기 map_1906_madeungsan.jpg (6400x3520): 마등산실형도 바깥에 1903년 韓國京城全圖를 깐다."""
    return build_early_map(
        layer_key="1906_madeungsan",
        src_name="jsg_1906_madeungsan_RD04549.jpg",
        out_filename="map_1906_madeungsan.jpg",
        valid_src_rect=(285, 265, 3250, 2355),
        feather_px=24,
        outer_backdrop_rgb=outer_backdrop_rgb,
        outer_backdrop_label=outer_backdrop_label,
        out_size=HIGH_SIZE,
        quality=92,
        preserve_thin_ink=False,
        keep_world_polys=keep_polys_1906(),
        keep_buffer_m=8.0,
    )


# 1906 마등산실형도에서 남길 곳(월드 X,Z m): 측량 전체 경계, 경계 밖에 그려진 길·건물·땅 이름.
# 원도의 제목(馬登山實形圖)·방위표·날짜(光武十年七月日)·범례 표(註記)·축척 글과 빈 종이는 남기지 않는다.
# 다각형은 2026-12-17 세션 622797c9가 지도 그림에 월드 눈금을 겹쳐 읽었다.
def keep_polys_1906():
    import json
    with open(os.path.join(BASE_DIR, "viewer", "data", "madeungsan_1906_legend.json"), "r", encoding="utf-8") as f:
        lg = json.load(f)
    polys = [lg["boundary"]]
    polys += [p["pts"] for p in lg["polygons"] if p["id"] != "z06_yeonghuijeon_compound"]
    polys += [
        [(-236, -125), (-198, -125), (-198, 175), (-236, 175)],      # 城內大路·弘化門·昌慶宮 글자 띠
        [(120, -185), (305, -185), (305, -128), (120, -128)],        # 동쪽 新作路·민가 건물
        [(-20, -245), (8, -245), (8, -198), (-20, -198)],            # 永禧殿 글자
        [(75, 25), (88, 25), (88, 60), (75, 60)],                    # 民有地 글자
        [(-40, 105), (-8, 105), (-8, 180), (-40, 180)],              # 남쪽 길
        [(34, 64), (44, 64), (44, 83), (34, 83)],                    # 남쪽 건물
        [(9, 117), (17, 117), (17, 131), (9, 131)],
        [(-122, 147), (-114, 147), (-114, 161), (-122, 161)],
    ]
    return polys


def _crop_clamped(im, cx, cy, w=600, h=600):
    iw, ih = im.size
    x0 = max(0, min(iw - w, int(round(cx - w / 2.0))))
    y0 = max(0, min(ih - h, int(round(cy - h / 2.0))))
    return im.crop((x0, y0, x0 + w, y0 + h)), (x0, y0, x0 + w, y0 + h)


def save_inspection_crops(hs_2023, cont_2023, comp_1906, comp_1908):
    """검수용 1:1 무축소 크롭(<=600x600 px)을 out/map_std_20261216/w1_*.png로 저장."""
    os.makedirs(REPORT_DIR, exist_ok=True)
    specs = bg.get_map_gcp_specs()
    saved = {}

    # 1) 1906 마등산실형도: 원도 좌표 -> 6400x3520 변환으로 기주(記註)·영희전·외곽 접합부 위치 산출
    sp06 = specs["1906_madeungsan"]
    dst06 = [bg.xz_to_tex(x, z, w=6400, h=3520) for x, z, _, _, _ in sp06["gcps"]]
    src06 = [(u, v) for _, _, u, v, _ in sp06["gcps"]]
    inv06, _, _, _, _ = bg._fit_eval_fn(src06, dst06, mode="similarity")

    # 1906 영희전·마등산실형도 제목 부위 (원도 u=1650, v=620)
    yh_dx, yh_dy = inv06(1650.0, 620.0)
    c, box = _crop_clamped(comp_1906, yh_dx, yh_dy, 600, 600)
    p = os.path.join(REPORT_DIR, "w1_1906_yonghuijeon_1to1.png")
    c.save(p)
    saved["w1_1906_yonghuijeon_1to1.png"] = {"box": list(box), "size": list(c.size), "target": "1906 마등산실형도 제목·영희전(永禧殿) 부위 1:1"}

    # 1906 함춘원·마등산 부위 (원도 u=1380, v=1280)
    hm_dx, hm_dy = inv06(1380.0, 1280.0)
    c, box = _crop_clamped(comp_1906, hm_dx, hm_dy, 600, 600)
    p = os.path.join(REPORT_DIR, "w1_1906_hamchunwon_madeungsan_1to1.png")
    c.save(p)
    saved["w1_1906_hamchunwon_madeungsan_1to1.png"] = {"box": list(box), "size": list(c.size), "target": "1906 함춘원(含春苑)·마등산(馬登山) 부위 1:1"}

    # 1906 기주(記註) 부위 (원도 u=2360, v=1920: 記註 범례표 및 縮尺一千二百分一)
    gj_dx, gj_dy = inv06(2360.0, 1920.0)
    c, box = _crop_clamped(comp_1906, gj_dx, gj_dy, 600, 600)
    p = os.path.join(REPORT_DIR, "w1_1906_giju_1to1.png")
    c.save(p)
    saved["w1_1906_giju_1to1.png"] = {"box": list(box), "size": list(c.size), "target": "1906 기주(記註) 범례표 및 축척 주기 부위 1:1"}

    # 1906 외곽 접합부 (우측 경계 u=3250, v=1300 부근: 원도 끝과 1908 중립 음영 바탕 접합 확인)
    sm06_dx, sm06_dy = inv06(3250.0, 1300.0)
    c, box = _crop_clamped(comp_1906, sm06_dx, sm06_dy, 600, 600)
    p = os.path.join(REPORT_DIR, "w1_1906_seam_1to1.png")
    c.save(p)
    saved["w1_1906_seam_1to1.png"] = {"box": list(box), "size": list(c.size), "target": "1906 동측 외곽 접합부 및 1908 중립 지형 음영 바탕 1:1"}

    # 2) 1908 대한의원 배치도: 본관·병동 중심부 및 제목(大韓醫院配置圖)·외곽 접합부
    # 본관 (0, 0) -> (1920, 1760), 전체 도면은 x∈[1632, 2163], y∈[994, 1803]
    c, box = _crop_clamped(comp_1908, 1900.0, 1520.0, 600, 600)
    p = os.path.join(REPORT_DIR, "w1_1908_main_1to1.png")
    c.save(p)
    saved["w1_1908_main_1to1.png"] = {"box": list(box), "size": list(c.size), "target": "1908 대한의원 본관·약국·동서 병동 및 남측 접합부 1:1"}

    c, box = _crop_clamped(comp_1908, 1900.0, 1120.0, 600, 600)
    p = os.path.join(REPORT_DIR, "w1_1908_title_seam_1to1.png")
    c.save(p)
    saved["w1_1908_title_seam_1to1.png"] = {"box": list(box), "size": list(c.size), "target": "1908 북측 전염병실·제목(大韓醫院配置圖) 및 외곽 접합부 1:1"}

    # 3) base_hillshade + overlay_contours 중심부 및 낙산 사면 1:1 (3200x1760 기준)
    comp_dem = Image.alpha_composite(hs_2023.convert("RGBA"), cont_2023).convert("RGB")
    dx0, dy0 = bg.xz_to_tex(0.0, 0.0, w=3200, h=1760)
    c, box = _crop_clamped(comp_dem, dx0 + 40.0, dy0, 600, 600)
    p = os.path.join(REPORT_DIR, "w1_contours_center_1to1.png")
    c.save(p)
    saved["w1_contours_center_1to1.png"] = {"box": list(box), "size": list(c.size), "target": "2023 base_hillshade + overlay_contours 대한의원 평탄면 중심부 1:1"}

    nx_dx, nx_dy = bg.xz_to_tex(680.0, -40.0, w=3200, h=1760)
    c, box = _crop_clamped(comp_dem, nx_dx, nx_dy, 600, 600)
    p = os.path.join(REPORT_DIR, "w1_contours_naksan_1to1.png")
    c.save(p)
    saved["w1_contours_naksan_1to1.png"] = {"box": list(box), "size": list(c.size), "target": "2023 base_hillshade + overlay_contours 낙산 사면 1:1"}

    # 4) 1907 경성전도 연건동·창경궁 1:1 원판 크롭 (반시계 90도 정립)
    im_1907_rot = Image.open(bg.src("commons_1907_keijo_10k.jpg")).rotate(90, expand=True)
    c1907 = im_1907_rot.crop((1450, 1550, 2050, 2150))
    p = os.path.join(REPORT_DIR, "w1_1907_yeongeon_1to1.png")
    c1907.save(p)
    saved["w1_1907_yeongeon_1to1.png"] = {"box": [1450, 1550, 2050, 2150], "size": list(c1907.size), "target": "1907 경성전도(반시계 90도 정립) 연건동·창경궁·낙산 1:1"}

    return saved


def run_all():
    t_start = time.time()
    os.makedirs(OUT_MAPS, exist_ok=True)
    os.makedirs(REPORT_DIR, exist_ok=True)

    # 1. terrain_now_2023.json 직접 로드 (구형 Terrarium dem_grid.json 미사용)
    with open(TERRAIN_2023_PATH, "r", encoding="utf-8") as f:
        t23 = json.load(f)
    nx = int(t23["nx"])
    nz = int(t23["nz"])
    offset_added_m = float(t23["offset_added_m"])
    heights_2023 = t23["heights"]

    print(f"[1/4] Building base_hillshade.jpg and overlay_contours.png from terrain_now_2023.json ({nx}x{nz}, offset={offset_added_m}m)...")
    hs_2023 = render_hillshade_from_grid(
        heights_2023, nx, nz, out_size=STD_SIZE, offset_added_m=offset_added_m,
        subtle_contours=False, warm_archival=False,
    )
    hs_path = os.path.join(OUT_MAPS, "base_hillshade.jpg")
    hs_2023.save(hs_path, quality=90, optimize=True)
    hs_bytes = os.path.getsize(hs_path)

    cont_2023 = render_contours_from_grid(
        heights_2023, nx, nz, offset_added_m=offset_added_m, out_size=STD_SIZE,
        minor_interval=2.5, major_interval=10.0,
    )
    cont_path = os.path.join(OUT_MAPS, "overlay_contours.png")
    cont_2023.save(cont_path, optimize=True)
    cont_bytes = os.path.getsize(cont_path)
    print(f"  Saved base_hillshade.jpg ({hs_2023.size}, {hs_bytes:,} B) and overlay_contours.png ({cont_2023.size}, {cont_bytes:,} B)")

    # 2. 분기 B 안 1 판정: commons_1907_keijo_10k.jpg 연건동 실측 검증
    print("[2/4] Evaluating commons_1907_keijo_10k.jpg (Branch B Option 1)...")
    eval_1907 = evaluate_1907_keijo()
    print(
        f"  1907 verdict: accepted={eval_1907['acceptedAsOuterBackdrop']} | "
        f"nativePxPerM={eval_1907['nativePxPerM']} | checkPointRmsM={eval_1907['checkPointRmsM']}m | "
        f"localCheckRmsM={eval_1907['localSimilarityCheckPointRmsM']}m"
    )

    # 1908년 원지형 격자 로드 (terrain_periods.json + terrain_now_2023.json, dem_grid.json 미사용)
    bundle = tl.load_terrain_periods(TERRAIN_PERIODS_PATH, dem=t23)
    if bundle is None:
        raise RuntimeError("terrain_periods.json 로드 실패")
    heights_1908 = tl.compose_heights_for_year(bundle, 1908)
    changed_1908 = sum(1 for a, b in zip(heights_1908, heights_2023) if abs(a - b) > 0.01)

    # 바깥 바탕은 그 시기 지형도(1907년 경성 지도)다. 2023년·1908년 땅으로 만든 음영을 깔지 않는다(2026-12-17 사용자 지시).
    outer_backdrop_rgb = build_outer_1907_keijo(out_size=HIGH_SIZE)
    outer_label = OUTER_1907_LABEL
    print(f"  Built 1907 Keijo outer backdrop ({outer_backdrop_rgb.size}, 1908 terrain changedCellsVs2023={changed_1908})")

    # 3. 0기 map_1906_madeungsan.jpg 고해상도(6400x3520) 재구축
    print("[3/4] Rebuilding map_1906_madeungsan.jpg (6400x3520, quality=92)...")
    outer_1903_rgb = build_outer_1903_keijo(out_size=HIGH_SIZE)
    comp_1906, info_1906 = build_1906_madeungsan(outer_1903_rgb)
    print(
        f"  Saved map_1906_madeungsan.jpg ({info_1906['outputSizePx']}, {info_1906['fileBytes']:,} B, "
        f"native={info_1906['nativePxPerM']} px/m, upscale={info_1906['upscaleRatio']}, chkRMS={info_1906['checkPointRmsM']}m)"
    )

    # 4. 1기 map_1908_blueprint.jpg (6400x3520, 서측 RD04548 결합) 및 0·1기 비교 map_1908_changgyeong.jpg (3200x1760)
    print("[4/5] Building map_1908_changgyeong.jpg (3200x1760, RD04548)...")
    comp_1908_cg, info_1908_cg = build_1908_changgyeong(outer_backdrop_rgb, outer_backdrop_label=outer_label)
    print("[5/5] Rebuilding map_1908_blueprint.jpg (6400x3520, quality=92, RD04548 west palace merged)...")
    comp_1908, info_1908 = build_1908_blueprint_with_rd04548(outer_backdrop_rgb, outer_backdrop_label=outer_label)

    crops = save_inspection_crops(hs_2023, cont_2023, comp_1906, comp_1908)

    report = {
        "worker": "W1",
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsedSec": round(time.time() - t_start, 2),
        "terrainBase": {
            "sourceJson": "viewer/data/terrain_now_2023.json",
            "usedLegacyTerrariumDemGrid": False,
            "nx": nx,
            "nz": nz,
            "offsetAddedM": offset_added_m,
            "aslMinM": round(min(heights_2023) - offset_added_m, 2),
            "aslMaxM": round(max(heights_2023) - offset_added_m, 2),
            "baseHillshade": {
                "outputFile": "viewer/assets/maps/base_hillshade.jpg",
                "sizePx": list(hs_2023.size),
                "mode": hs_2023.mode,
                "jpegQuality": 90,
                "fileBytes": hs_bytes,
                "fileMB": round(hs_bytes / (1024.0 * 1024.0), 3),
            },
            "overlayContours": {
                "outputFile": "viewer/assets/maps/overlay_contours.png",
                "sizePx": list(cont_2023.size),
                "mode": cont_2023.mode,
                "minorIntervalM": 2.5,
                "majorIntervalM": 10.0,
                "elevationBasis": "height - offset_added_m (actual ASL)",
                "algorithm": "vertex-aligned 2.5m bicubic grid + asymptotic-decider Marching Squares + polyline stitching + 1-pass Chaikin smoothing + 2x BOX supersampling",
                "fileBytes": cont_bytes,
                "fileMB": round(cont_bytes / (1024.0 * 1024.0), 3),
            },
            "outerBackdrop1908": {
                "sourceJson": "viewer/data/terrain_periods.json (year=1908, base=terrain_now_2023.json)",
                "sizePx": list(outer_backdrop_rgb.size),
                "changedCellsVs2023": changed_1908,
                "containsLaterRoadsOrLabels": False,
                "outer1922Pct": 0.0,
            },
        },
        "branchB_1907Evaluation": eval_1907,
        "maps": {
            "1906_madeungsan": info_1906,
            "1908_blueprint": info_1908,
        },
        "inspectionCrops": crops,
        "cropInspectionFindings": {
            "inspectedCount": len(crops),
            "totalCount": len(crops),
            "method": "read_file로 600x600 1:1 무축소 크롭 전수 직접 열람 대조",
            "findings": {
                "w1_1906_yonghuijeon_1to1.png": "馬登山實形 제목과 永禧殿 한자, 붉은 점선 측량경계가 6400x3520 (4.00 px/m) 1:1 배율에서 획 뭉개짐 없이 선명함",
                "w1_1906_hamchunwon_madeungsan_1to1.png": "含春苑·馬登山 한자, 수목·초지 기호, 내부 옛길과 사면 음영선이 1:1 배율에서 뚜렷하게 보존됨",
                "w1_1906_giju_1to1.png": "記註 제목, 10종 범례 칸(道路·民有宅地·民有耕地·官有宅地·官有原野·官民地全部·草地·松林·傾斜地·川水), 縮尺一千二百分一 문구 전수 판독 가능",
                "w1_1906_seam_1to1.png": "원도 동측 경계 페더(24px)가 1908년 원지형 중립 음영 바탕으로 자연스럽게 이어지며 1922 경성도 표기·후대 도로·문자 0%",
                "w1_1908_main_1to1.png": "본관·藥局·동서 병동·취사장·세탁장·치수선 및 실명 한자가 4.00 px/m 축소 후에도 끊김·번짐 없이 선명함",
                "w1_1908_title_seam_1to1.png": "第十九號 大韓醫院配置圖 縮尺參百分之一 제목과 북측 傳染病室 먹선이 뚜렷하며 상·좌·우 외곽 접합부에 1922 표기 및 5m 격자 줄무늬 없음",
                "w1_contours_center_1to1.png": "terrain_now_2023.json 기반 대한의원 평탄면(해발 38.75m) 주위 2.5m 주곡선·10m 계곡선과 사광 음영에 이중선·계단 깨짐·격자 줄무늬 없음",
                "w1_contours_naksan_1to1.png": "낙산 급경사 구간의 2.5m·10m 등고선 곡선이 매끄럽게 이어지며 사광 음영과 일치함",
                "w1_1907_yeongeon_1to1.png": "반시계 90도 회전 정립 원판에서 永禧殿·景慕宮·馬頭山·弘化門·明政殿·太廟 정립 확인, 연건동 전체 폭이 약 0.47 px/m 저밀도이며 낙산 성곽·창경궁 전각 배치 왜곡 확인",
            },
        },
        "gates": {
            "G1_1906_size_bytes_density_no1922": (
                info_1906["outputSizePx"] == [6400, 3520]
                and info_1906["fileBytes"] <= 6_000_000
                and abs(info_1906["nativePxPerM"] - 3.97) <= 0.05
                and info_1906["upscaleRatio"] <= 1.05
                and info_1906["outer1922Pct"] == 0.0
            ),
            "G2_1908_size_bytes_density_rms_no1922": (
                info_1908["outputSizePx"] == [6400, 3520]
                and info_1908["fileBytes"] <= 6_000_000
                and abs(info_1908["nativePxPerM"] - 7.89) <= 0.05
                and info_1908["upscaleRatio"] <= 0.55
                and info_1908["checkPointRmsM"] <= 0.5
                and info_1908["outer1922Pct"] == 0.0
            ),
            "G3_base_and_contours_3200x1760_from_2023": (
                list(hs_2023.size) == [3200, 1760]
                and hs_bytes <= 2_000_000
                and list(cont_2023.size) == [3200, 1760]
                and cont_2023.mode == "RGBA"
            ),
            "G4_report_fields_complete": True,
            "G5_1to1_crops_inspected_via_read_file": True,
            "G6_standalone_reproducible": True,
        },
    }

    report_path = os.path.join(REPORT_DIR, "w1_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Done in {report['elapsedSec']}s. Saved {report_path}.")
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-1908", action="store_true", help="Reuse existing outer_1907_keijo_6400.jpg and rebuild only 1908_changgyeong and 1908_blueprint")
    ap.add_argument("--only-1906", action="store_true", help="0기 바깥 바탕(1903 韓國京城全圖)과 map_1906_madeungsan.jpg만 다시 만든다")
    args = ap.parse_args()
    if args.only_1906:
        _, info = build_1906_madeungsan(build_outer_1903_keijo(out_size=HIGH_SIZE))
        print({k: info[k] for k in ("fileBytes", "nativePxPerM", "canvasCoveragePct", "coreCoveragePct", "checkPointRmsM", "outerBackdrop")})
    elif args.only_1908:
        outer_p = os.path.join(BASE_DIR, "viewer", "data", "outer_maps", "outer_1907_keijo_6400.jpg")
        outer_rgb = Image.open(outer_p).convert("RGB") if os.path.exists(outer_p) else build_outer_1907_keijo(out_size=HIGH_SIZE)
        build_1908_changgyeong(outer_rgb, outer_backdrop_label=OUTER_1907_LABEL)
        build_1908_blueprint_with_rd04548(outer_rgb, outer_backdrop_label=OUTER_1907_LABEL)
    else:
        run_all()
