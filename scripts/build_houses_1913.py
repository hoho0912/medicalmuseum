#!/usr/bin/env python3
"""2기(1910~1925) 화면에 1913 지적원도의 대지(垈) 필지마다 추정 민가를 놓는다(경성의전 부지 12채 1910~1916, 나머지 339채 1910~1925).

차례
  1. mosaic   1913 연건·원남·동숭 지적원도 12도엽을 지도 빌더(scripts/map_builders/era2_3_maps.py)와 같은
              도곽·모서리 값으로 이어 붙인 회색조 그림을 만든다(뷰어 지도보다 해상도가 높다).
  2. detect   「垈」 글자를 본보기 그림과 견주어 찾는다(정규화 상호상관).
  3. parcels  글자 둘레에서 필지 선으로 막힌 칸을 채워 필지 모양을 얻는다.
  4. houses   필지마다 기와집·초가 추정 평면(一·ㄱ·ㄷ자)을 놓는다.
  5. apply    viewer/data/buildings.json 에 h1913_ 로 시작하는 기록을 지우고 새로 넣는다(여러 번 돌려도 같다).

명령
  /usr/bin/python3 -B scripts/build_houses_1913.py mosaic
  /usr/bin/python3 -B scripts/build_houses_1913.py detect
  /usr/bin/python3 -B scripts/build_houses_1913.py houses
  /usr/bin/python3 -B scripts/build_houses_1913.py relocate   지도를 다시 맞춘 뒤: 집의 모양·종류·번호는 두고 자리만 새 식으로 옮긴다
  /usr/bin/python3 -B scripts/build_houses_1913.py apply      (이어서 scripts/apply_years_and_grades.py)

중간 산출물은 out/houses_1913/ 에, 결과는 viewer/data/houses_1913.json 에 둔다.
"""
import hashlib
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
sys.path.insert(0, os.path.join(BASE, "scripts", "map_builders"))

import era2_3_maps as em  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
OUT = os.path.join(BASE, "out", "houses_1913")
P = 20.0  # 이어 붙인 그림의 1m당 화소(원본 도엽은 약 20～21화소)
os.makedirs(OUT, exist_ok=True)


# ---------------------------------------------------------------- 좌표
# 지도 빌더와 같은 표를 쓴다: (월드 x, 월드 z, 8px/m 그림 u, v)
_GCPS_8 = [g[:4] for g in em.CADASTRAL_1913_SHEET_PTS]


def _fit_similarity(src, dst):
    """src (u,v) -> dst (x,z) 닮음변환 a,b,tx,ty: x = a*u - b*v + tx, z = b*u + a*v + ty"""
    A, y = [], []
    for (u, v), (x, z) in zip(src, dst):
        A.append([u, -v, 1, 0]); y.append(x)
        A.append([v, u, 0, 1]); y.append(z)
    sol, *_ = np.linalg.lstsq(np.array(A, float), np.array(y, float), rcond=None)
    return sol


_SIM = _fit_similarity([(u * P / 8.0, v * P / 8.0) for _, _, u, v in _GCPS_8], [(x, z) for x, z, _, _ in _GCPS_8])
_SIM_INV = _fit_similarity([(x, z) for x, z, _, _ in _GCPS_8], [(u * P / 8.0, v * P / 8.0) for _, _, u, v in _GCPS_8])


# houses_1913.json 에 놓은 식(placement)이 적혀 있지 않던 판의 식: 2026-12-26 재정합 전의 도곽점 8곳으로 구한 값
_SIM_BEFORE_20261226 = _fit_similarity(
    [(u * P / 8.0, v * P / 8.0) for _, _, u, v in _GCPS_8],
    [(-341.50, -488.09), (407.61, -488.12), (-341.49, -288.18), (407.60, -288.21),
     (-341.45, 111.64), (407.60, 111.61), (-91.78, -88.29), (157.92, 311.52)])


def px_to_world(u, v):
    a, b, tx, ty = _SIM
    return a * u - b * v + tx, b * u + a * v + ty


def world_to_px(x, z):
    a, b, tx, ty = _SIM_INV
    return a * x - b * z + tx, b * x + a * z + ty


# ---------------------------------------------------------------- 1. 이어 붙이기
# 국가기록원 원문 보기 창에서 받은 원본 크기 도엽(가로 5,968～6,344화소, 300dpi).
# 출처·해시: 자료정리_20261210/02_도면/nak_1913_hires/manifest.json
HIRES_DIR = os.path.join(em.MAIN_REPO, "자료정리_20261210", "02_도면", "nak_1913_hires")
OLD_W = 4958.0  # 지도 빌더 모서리 값이 기준으로 삼은 (줄여 저장한) 파일의 가로 화소


def _warp_hires(fn, corners, pw, ph):
    p = os.path.join(HIRES_DIR, fn)
    im = Image.open(p).convert("L")
    # 줄인 파일은 원본을 (원본 가로/4958)로 줄인 뒤 왼쪽·위 30화소를 잘라 낸 그림이다
    # (nak_1913_hires/register_to_4958.json — 도엽 12장 모두 같은 값, 상관 0.87～0.99)
    reg = json.load(open(os.path.join(HIRES_DIR, "register_to_4958.json")))[fn]
    k = reg["scale"]
    src = [((c[0] - reg["dx_lo"]) * k, (c[1] - reg["dy_lo"]) * k) for c in corners]
    local_dst = [(0.0, 0.0), (float(pw), 0.0), (0.0, float(ph)), (float(pw), float(ph))]
    coeffs = em.find_perspective_coeffs(local_dst, src)
    return im.transform((pw, ph), Image.Transform.PERSPECTIVE, coeffs, resample=Image.Resampling.BICUBIC)


def build_mosaic():
    mw = int(round((em.E_MAX_1913 - em.E_MIN_1913) * P))
    mh = int(round((em.N_MAX_1913 - em.N_MIN_1913) * P))
    mosaic = np.full((mh, mw), 255, np.uint8)
    cov = Image.new("L", (mw, mh), 0)
    sheet_src = {}
    for fn, E0, E1, N0, N1, tl, tr, bl, br in em.YEONGEON_1913_SHEETS:
        x0 = int(round((E0 - em.E_MIN_1913) * P)); y0 = int(round((em.N_MAX_1913 - N1) * P))
        x1 = int(round((E1 - em.E_MIN_1913) * P)); y1 = int(round((em.N_MAX_1913 - N0) * P))
        pw, ph = x1 - x0, y1 - y0
        patch = _warp_hires(fn, (tl, tr, bl, br), pw, ph)
        sheet_src[fn] = "국가기록원 원본 크기 " + "x".join(map(str, Image.open(os.path.join(HIRES_DIR, fn)).size))
        if fn == "nak_1913_cad_yeongeon_09.jpg":
            patch = em._attenuate_directional_fine_grid(patch)
        key = (E0, E1, N0, N1)
        south_empty = None
        if key in em.DONGSUNG_1913_COMPLEMENTS:
            ds = em.DONGSUNG_1913_COMPLEMENTS[key]
            ds_l = em._attenuate_fine_grid(_warp_hires(ds["file"], ds["corners"], pw, ph))
            s = P / 8.0
            seam = [(q[0] * s, q[1] * s) for q in ds["seam_polyline_8ppm"]]
            m = Image.new("L", (pw, ph), 0)
            ImageDraw.Draw(m).polygon(seam + [(pw, ph), (pw, 0)], fill=255)
            patch = Image.fromarray(np.where(np.asarray(m) > 127, np.asarray(ds_l), np.asarray(patch)))
            if "south_empty_mask_8ppm" in ds:
                south_empty = [(x0 + q[0] * s, y0 + q[1] * s) for q in ds["south_empty_mask_8ppm"]]
        mosaic[y0:y1, x0:x1] = np.asarray(patch)
        cov.paste(255, (x0, y0, x1, y1))
        if south_empty:
            ImageDraw.Draw(cov).polygon(south_empty, fill=0)
    for poly in em.OUTSIDE_POLYS_1913_WORLD:
        ImageDraw.Draw(cov).polygon([world_to_px(x, z) for x, z in poly], fill=0)
    # 도곽 테두리 굵은 선을 빼려고 조금 깎는다(지도 빌더의 13px@8ppm과 같은 1.6m)
    cov = cov.filter(ImageFilter.MinFilter(int(1.6 * P) | 1))
    Image.fromarray(mosaic).save(os.path.join(OUT, "mosaic_gray.png"))
    cov.save(os.path.join(OUT, "mosaic_cov.png"))
    with open(os.path.join(OUT, "mosaic_sources.json"), "w") as f:
        json.dump(sheet_src, f, ensure_ascii=False, indent=1)
    print("mosaic", mosaic.shape, sheet_src)


def load_mosaic():
    g = np.asarray(Image.open(os.path.join(OUT, "mosaic_gray.png")).convert("L"))
    c = np.asarray(Image.open(os.path.join(OUT, "mosaic_cov.png")).convert("L")) > 127
    return g, c


# ---------------------------------------------------------------- 2. 「垈」 글자 찾기
# 본보기 글자의 자리(이어 붙인 그림 화소). 연건동 11호 도엽의 「垈 311」·「垈 310」 필지 글자.
# 아래 자리는 1m당 12화소 그림에서 고른 값이어서 P/12 를 곱해 쓴다.
_TPL12 = [(4672, 7780), (4645, 7864), (6235, 5067), (5753, 5270),
          # 동숭동 12·13호 도엽(글씨가 다르다)
          (8255, 2958), (7937, 3012), (8040, 3060)]
TEMPLATE_CENTERS = [(int(x * P / 12), int(y * P / 12)) for x, y in _TPL12] + [
    # 북쪽 줄 13·08·02호(글씨가 다르다) — 1m당 20화소 그림의 자리
    (11105, 3412), (11718, 3550), (11843, 4025)]
# 견줄 다른 지목 글자(연건동 10호 도엽): 「田」 2개, 「道」 1개
OTHER_TEMPLATES = {k: [(int(x * P / 12), int(y * P / 12)) for x, y in v]
                   for k, v in {"田": [(6205, 5585), (6060, 5618)], "道": [(5690, 5555)]}.items()}
OTHER_TEMPLATES["田"] += [(10166, 3825), (10567, 4275)]  # 북쪽 줄(20화소 그림의 자리)
TPL_HALF = (int(16 * P / 12), int(14 * P / 12))  # 가로 반폭, 세로 반높이(px)


def _cut_template(g, cx, cy):
    hw, hh = TPL_HALF
    win = g[cy - hh - 6:cy + hh + 6, cx - hw - 6:cx + hw + 6].astype(np.float32)
    ink = win < 140
    ys, xs = np.nonzero(ink)
    # 가운데에서 가장 가까운 먹 덩어리를 기준으로 다시 가운데를 잡는다
    my, mx = int(np.median(ys)), int(np.median(xs))
    cy2, cx2 = cy - hh - 6 + my, cx - hw - 6 + mx
    return g[cy2 - hh:cy2 + hh + 1, cx2 - hw:cx2 + hw + 1].astype(np.float32)


def _ncc_tile(img, tpl):
    """정규화 상호상관(가운데 정렬). img, tpl 은 float32."""
    th, tw = tpl.shape
    t = tpl - tpl.mean()
    tn = math.sqrt(float((t * t).sum())) + 1e-6
    H, W = img.shape
    fh, fw = H + th, W + tw
    F = np.fft.rfft2(img, (fh, fw))
    T = np.fft.rfft2(t[::-1, ::-1], (fh, fw))
    corr = np.fft.irfft2(F * T, (fh, fw))[th - 1:H, tw - 1:W]
    # 창 안의 평균·제곱합(적분 그림)
    ii = np.pad(img, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    ii2 = np.pad(img * img, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    s = ii[th:, tw:] - ii[:-th, tw:] - ii[th:, :-tw] + ii[:-th, :-tw]
    s2 = ii2[th:, tw:] - ii2[:-th, tw:] - ii2[th:, :-tw] + ii2[:-th, :-tw]
    n = th * tw
    var = np.maximum(s2 - s * s / n, 1e-6)
    r = corr / (np.sqrt(var) * tn)  # 크기 (H-th+1, W-tw+1), 창의 왼쪽 위 기준
    # 빈 종이·흐린 모눈만 있는 창은 고르지 않는다(창 안 표준편차 30 미만)
    r[var / n < 30.0 ** 2] = -1.0
    return np.clip(r, -1.0, 1.0)


def detect(threshold=0.55):
    g, cov = load_mosaic()
    tpls = [_cut_template(g, cx, cy) for cx, cy in TEMPLATE_CENTERS]
    for i, t in enumerate(tpls):
        Image.fromarray(np.clip(t, 0, 255).astype(np.uint8)).resize((t.shape[1] * 6, t.shape[0] * 6), Image.NEAREST).save(os.path.join(OUT, f"tpl_{i}.png"))
    th, tw = tpls[0].shape
    H, W = g.shape
    score = np.full((H, W), -1.0, np.float32)
    tile = 1200
    gf = g.astype(np.float32)
    for y0 in range(0, H, tile):
        for x0 in range(0, W, tile):
            y1, x1 = min(H, y0 + tile + th), min(W, x0 + tile + tw)
            sub = gf[y0:y1, x0:x1]
            if not cov[y0:min(H, y0 + tile), x0:min(W, x0 + tile)].any():
                continue
            best = None
            for t in tpls:
                r = _ncc_tile(sub, t)
                best = r if best is None else np.maximum(best, r)
            hh, ww = best.shape
            cy, cx = y0 + th // 2, x0 + tw // 2
            score[cy:cy + hh, cx:cx + ww] = np.maximum(score[cy:cy + hh, cx:cx + ww], best[: H - cy, : W - cx])
    score[~cov] = -1
    # 극대점 고르기(반경 14px)
    pts = []
    cand = np.argwhere(score > threshold)
    order = np.argsort(-score[cand[:, 0], cand[:, 1]])
    taken = np.zeros_like(score, dtype=bool)
    R = int(22 * P / 12)
    for k in order:
        y, x = cand[k]
        if taken[y, x]:
            continue
        pts.append((int(x), int(y), float(score[y, x])))
        taken[max(0, y - R):y + R + 1, max(0, x - R):x + R + 1] = True
    others = {k: [_cut_template(g, cx, cy) for cx, cy in v] for k, v in OTHER_TEMPLATES.items()}

    def local_best(x, y, tlist):
        best = -1.0
        for t in tlist:
            hh, hw = t.shape[0] // 2, t.shape[1] // 2
            for dy in range(-3, 4):
                for dx in range(-3, 4):
                    w = gf[y + dy - hh:y + dy - hh + t.shape[0], x + dx - hw:x + dx - hw + t.shape[1]]
                    if w.shape != t.shape:
                        continue
                    a = w - w.mean(); b = t - t.mean()
                    den = math.sqrt(float((a * a).sum()) * float((b * b).sum())) + 1e-6
                    best = max(best, float((a * b).sum()) / den)
        return best

    recs = []
    for x, y, s in pts:
        wx, wz = px_to_world(x, y)
        s_dae = local_best(x, y, tpls)
        s_oth = {k: local_best(x, y, v) for k, v in others.items()}
        k_oth = max(s_oth, key=s_oth.get)
        label = "垈" if (s_dae >= 0.5 and s_dae >= s_oth[k_oth] + 0.03) else (k_oth if s_oth[k_oth] >= s_dae else "?")
        recs.append({"u": x, "v": y, "score": round(s_dae, 3), "other": k_oth, "otherScore": round(s_oth[k_oth], 3),
                     "label": label, "x": round(wx, 2), "z": round(wz, 2)})
    with open(os.path.join(OUT, "dae_labels.json"), "w") as f:
        json.dump(recs, f, ensure_ascii=False)
    print("labels", len(recs), "threshold", threshold)


# ---------------------------------------------------------------- 3. 필지 모양
WIN_M = 34.0          # 필지를 채울 창의 반폭(m). 창 끝에 닿으면 선이 끊겨 새어 나간 것으로 본다
MAX_PARCEL_M2 = 1500  # 이보다 큰 대지는 관청·학교 터로 보고 집을 놓지 않는다
MIN_PARCEL_M2 = 25
GRID_THR = 0.10     # 모눈 줄로 볼 먹 비율의 아래 한도
GRID_HALF = 1       # 모눈 줄 둘레로 지울 화소(±)
WALL_DIL_M = 0.35   # 벽을 넓힐 폭(m)


def _grid_lines(ink, axis):
    """조각 안에서 모눈 줄(가로 axis=1 이면 행, 세로 axis=0 이면 열)의 자리. 먹 비율이 둘레보다 뚜렷이 높은 줄."""
    p = ink.mean(axis=axis)
    base = np.median(p)
    thr = max(GRID_THR, base * 3 + 0.02)
    idx = [i for i in range(1, len(p) - 1) if p[i] > thr and p[i] >= p[i - 1] and p[i] >= p[i + 1]]
    return idx


def _walls(g):
    """필지 선(먹)을 벽으로 만든다.
    1) 120보다 어두운 화소를 먹으로 본다(가는 펜 선도 남긴다).
    2) 도엽은 가로·세로가 그림 축에 맞게 펴져 있으므로, 먹 비율이 뚜렷이 높은 가로줄·세로줄(인쇄된 모눈과 도곽선)을
       찾아 그 줄 ±1px의 먹을 지운다. 모눈을 가로지르는 필지 선에 생긴 틈은 3)에서 막힌다.
    3) 0.35m 넓혀 점선·틈을 막는다."""
    ink = g < 120
    rows = _grid_lines(ink, 1)
    cols = _grid_lines(ink, 0)
    m = ink.copy()
    for r in rows:
        m[max(0, r - GRID_HALF):r + GRID_HALF + 1, :] = False
    for c in cols:
        m[:, max(0, c - GRID_HALF):c + GRID_HALF + 1] = False
    w = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(int(WALL_DIL_M * P) | 1))
    return np.asarray(w) > 127


def _hull(points):
    pts = sorted(set(map(tuple, points)))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _min_area_rect_angle(hull):
    best = None
    n = len(hull)
    for i in range(n):
        x0, y0 = hull[i]; x1, y1 = hull[(i + 1) % n]
        ang = math.atan2(y1 - y0, x1 - x0)
        c, s = math.cos(-ang), math.sin(-ang)
        xs = [c * x - s * y for x, y in hull]; ys = [s * x + c * y for x, y in hull]
        area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        if best is None or area < best[0]:
            best = (area, ang)
    return best[1] if best else 0.0


def _walls_half(g):
    """벽 그림을 2000px 조각으로 나눠 만들고(겹침 200px) 2배 줄인다: 2x2 칸 가운데 하나라도 벽이면 벽.
    한 번 만든 것은 out/houses_1913/walls_half.png 에 두고 다시 쓴다(바탕 그림이 더 새것이면 다시 만든다)."""
    cache = os.path.join(OUT, "walls_half.png")
    src = os.path.join(OUT, "mosaic_gray.png")
    if os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(src):
        return np.asarray(Image.open(cache)) > 127
    H, W = g.shape
    H2, W2 = H // 2, W // 2
    out = np.zeros((H2, W2), bool)
    TY, TX = int(100 * P), int(125 * P)  # 도엽(250m x 200m)의 4분의 1 — 조각이 도엽 경계를 넘지 않게
    for y0 in range(0, H, TY):
        for x0 in range(0, W, TX):
            w = _walls(g[y0:min(H, y0 + TY), x0:min(W, x0 + TX)])
            hh, ww = w.shape[0] // 2, w.shape[1] // 2
            out[y0 // 2:y0 // 2 + hh, x0 // 2:x0 // 2 + ww] = w[:hh * 2, :ww * 2].reshape(hh, 2, ww, 2).any(axis=(1, 3))
    Image.fromarray((out * 255).astype(np.uint8)).save(cache)
    return out


def _components(free):
    """빈 칸(free=True)을 4방향으로 이어진 덩어리로 나눈다. 가로 줄마다 이어진 구간(run)을 묶는 방식.
    돌려주는 것: runs (줄, 시작, 끝(포함)) 배열, 구간마다 덩어리 번호, 줄마다 구간 범위."""
    H, W = free.shape
    starts, ends, rows = [], [], []
    row_ptr = np.zeros(H + 1, np.int64)
    pad = np.zeros((H, W + 2), np.int8)
    pad[:, 1:-1] = free
    d = np.diff(pad, axis=1)
    for y in range(H):
        st = np.nonzero(d[y] == 1)[0]
        en = np.nonzero(d[y] == -1)[0] - 1
        starts.append(st); ends.append(en); rows.append(np.full(len(st), y))
        row_ptr[y + 1] = row_ptr[y] + len(st)
    S = np.concatenate(starts); E = np.concatenate(ends); R = np.concatenate(rows)
    parent = list(range(len(S)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for y in range(1, H):
        a0, a1 = row_ptr[y - 1], row_ptr[y]
        b0, b1 = row_ptr[y], row_ptr[y + 1]
        i, j = a0, b0
        while i < a1 and j < b1:
            if S[i] <= E[j] and S[j] <= E[i]:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[rj] = ri
            if E[i] < E[j]:
                i += 1
            else:
                j += 1
    comp = np.array([find(i) for i in range(len(S))], np.int64)
    return R, S, E, comp, row_ptr


def parcels():
    g, cov = load_mosaic()
    walls = _walls_half(g)
    H2, W2 = walls.shape
    Q = P / 2.0
    cov2 = cov[:H2 * 2, :W2 * 2][::2, ::2]
    free = (~walls) & cov2
    R, S, E, comp, row_ptr = _components(free)
    lens = (E - S + 1).astype(np.int64)
    area_px = np.bincount(comp, weights=lens, minlength=len(S))
    labels = [r for r in json.load(open(os.path.join(OUT, "dae_labels.json"))) if r["label"] == "垈"]
    stats = {"labels": len(labels), "noComp": 0, "small": 0, "large": 0, "ok": 0, "dupParcel": 0}
    used = set()
    out = []

    def comp_at(x, y):
        if not (0 <= y < H2 and 0 <= x < W2) or not free[y, x]:
            return None
        lo, hi = row_ptr[y], row_ptr[y + 1]
        k = lo + np.searchsorted(S[lo:hi], x, side="right") - 1
        if k < lo or E[k] < x:
            return None
        return int(comp[k])

    # 글자마다 둘레 점이 떨어지는 칸 가운데 가장 큰 칸을 고른다
    pick = []
    for r in labels:
        u, v = r["u"] / 2.0, r["v"] / 2.0
        cands = {}
        for rad in (2.2, 3.4):
            for k in range(16):
                ang = 2 * math.pi * k / 16
                c = comp_at(int(u + rad * Q * math.cos(ang)), int(v + rad * Q * math.sin(ang)))
                if c is not None:
                    cands[c] = area_px[c] / (Q * Q)
        if not cands:
            stats["noComp"] += 1
            continue
        ok = {c: a for c, a in cands.items() if a >= MIN_PARCEL_M2}
        if not ok:
            stats["small"] += 1
            continue
        # 대지 크기 안의 칸이 있으면 그것을, 없으면(선이 끊겨 이웃과 이어진 칸) 가장 큰 칸을 쓴다
        within = {c: a for c, a in ok.items() if a <= MAX_PARCEL_M2}
        c = max(within, key=within.get) if within else max(ok, key=ok.get)
        pick.append((r, c, u, v))
    from collections import defaultdict
    by_comp = defaultdict(list)
    for r, c, u, v in pick:
        by_comp[c].append((r, u, v))
    REACH = 12.0 * Q  # 이어진 칸에서는 글자에서 12m 안만 그 필지로 본다
    for c, group in by_comp.items():
        idx = np.nonzero(comp == c)[0]
        whole = area_px[c] / (Q * Q)
        single = len(group) == 1 and whole <= MAX_PARCEL_M2
        if not single:
            # 글자들 둘레 상자 안의 구간만 펼친다
            us = [g_[1] for g_ in group]; vs = [g_[2] for g_ in group]
            bx0, bx1 = min(us) - REACH, max(us) + REACH
            by0, by1 = min(vs) - REACH, max(vs) + REACH
            idx = idx[(R[idx] >= by0) & (R[idx] <= by1) & (E[idx] >= bx0) & (S[idx] <= bx1)]
        ys = np.concatenate([np.full(E[i] - S[i] + 1, R[i]) for i in idx])
        xs = np.concatenate([np.arange(S[i], E[i] + 1) for i in idx])
        if single:
            owner = np.zeros(len(xs), np.int64)
        else:
            d = np.stack([(xs - gu) ** 2 + (ys - gv) ** 2 for _, gu, gv in group])
            owner = d.argmin(axis=0)
            owner[d.min(axis=0) > REACH ** 2] = -1
        for gi, (r, _, _) in enumerate(group):
            sel = owner == gi
            if sel.sum() / (Q * Q) < MIN_PARCEL_M2:
                stats["small"] += 1
                continue
            px, py = xs[sel], ys[sel]
            area = sel.sum() / (Q * Q)
            y0, x0 = py.min(), px.min()
            m = np.zeros((py.max() - y0 + 1, px.max() - x0 + 1), bool)
            m[py - y0, px - x0] = True
            step = max(1, int(len(px) / 4000))
            hull_px = _hull(list(zip((px[::step] * 2).tolist(), (py[::step] * 2).tolist())))
            hull_w = [px_to_world(qx, qy) for qx, qy in hull_px]
            mm = Image.fromarray((np.pad(m, 4) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(int(Q * 0.4) | 1))
            mm = np.asarray(mm)[4:-4, 4:-4] > 127
            sub = int(Q)
            inside = []
            for yy in range(0, mm.shape[0], sub):
                for xx in range(0, mm.shape[1], sub):
                    if mm[yy, xx]:
                        inside.append([round(cc, 2) for cc in px_to_world((xx + x0) * 2, (yy + y0) * 2)])
            ang = _min_area_rect_angle([(x, z) for x, z in hull_w])
            cxw, czw = px_to_world(px.mean() * 2, py.mean() * 2)
            out.append({
                "id": f"p{len(out):04d}", "label": [r["x"], r["z"]], "labelScore": r["score"],
                "areaM2": round(float(area), 1), "center": [round(cxw, 2), round(czw, 2)],
                "hull": [[round(x, 2), round(z, 2)] for x, z in hull_w], "inside1m": inside,
                "axisRad": round(ang, 4), "split": (not single),
            })
            stats["ok"] += 1
    with open(os.path.join(OUT, "parcels.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False)
    print("parcels", stats)


# ---------------------------------------------------------------- 4. 집 놓기
KAN = 2.4  # 칸(m) — house_refs_report.md 표2

# 근거: out/era2_fix_20261218/house_refs_report.md 표2 (국립중앙박물관 유리건판 7352(1925)·엽서 40105에서 센 값과 「추정」 값)
TYPES = {
    "choga": {"name": "초가", "eave": 2.0, "ridge": 3.3, "roof": "choga", "roofColor": "#a8946a", "wall": "#b49a72"},
    "giwa": {"name": "기와집", "eave": 2.6, "ridge": 5.0, "roof": "giwa", "roofColor": "#3a3c40", "wall": "#d9d3c4"},
    "wafu": {"name": "일본식 집", "eave": 3.0, "ridge": 4.8, "roof": "wafu", "roofColor": "#4a4c50", "wall": "#e6e2d8"},
}


def _h(seed, k):
    return int(hashlib.sha1(f"{seed}:{k}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def _house_shape(kind, plan_kind, seed):
    """집 몸채·날개 직사각형 목록(집 기준 좌표, 앞면이 +x 쪽으로 길게). 각 (cx, cz, 길이, 깊이). 벽 기준 치수.
    근거: house_refs_report.md 표2 — 칸 약 2.4m, 一자 초가 앞면 약 8～9m(3～4칸)·깊이 4～5m,
    ㄱ자 몸채 3～4칸 + 날개 2～3칸, ㄷ자는 기와집만 한 변 3～5칸. 일본식 집의 치수는 표2에 없어 추정."""
    if plan_kind == "ilja2":
        # 좁은 대지의 2칸 초가: 벽 2칸(4.8m) × 깊이 3.6m (2026-12-18 사용자 말씀 「옵션2」 — 좁은 필지 채우기)
        return [(0.0, 0.0, 2 * KAN, 3.6)]
    if plan_kind == "ilja":
        n = 3 + (1 if _h(seed, "n") > 0.5 else 0)
        D = 4.2 if kind == "choga" else (4.8 if kind == "giwa" else 6.0)
        if kind == "choga":
            # 벽 7.9m — 유리건판 7352 길가 초가의 벽 292픽셀을 사람 키 59픽셀(1.6m 가정)로 환산한 값(표2 근거 칸),
            # 처마 0.55m씩 나와 처마 끝에서 끝까지 9.0m — 표2 「앞면 길이 약 8～9m(지붕 처마 끝까지 약 9m)」
            return [(0.0, 0.0, 7.9, D)]
        return [(0.0, 0.0, n * KAN, D)]
    if plan_kind == "giyeok":
        n = 3 + (1 if _h(seed, "n") > 0.5 else 0)
        m = 2 + (1 if _h(seed, "m") > 0.5 else 0)
        L = n * KAN; D = 4.2 if kind == "choga" else 4.8
        Lw = m * KAN; Dw = 4.2
        # 몸채는 가로, 날개는 몸채 오른쪽 끝에서 앞쪽(+z)으로
        return [(0.0, 0.0, L, D), (L / 2 - Dw / 2, D / 2 + Lw / 2, Dw, Lw)]
    # ㄷ자(기와집만)
    n = 4 + (1 if _h(seed, "n") > 0.5 else 0)
    m = 2 + (1 if _h(seed, "m") > 0.5 else 0)
    L = n * KAN; D = 4.8; Lw = m * KAN; Dw = 4.2
    return [(0.0, 0.0, L, D), (-L / 2 + Dw / 2, D / 2 + Lw / 2, Dw, Lw), (L / 2 - Dw / 2, D / 2 + Lw / 2, Dw, Lw)]


def _rect_pts(cx, cz, L, D, ang, ox, oz, scale=1.0):
    c, s = math.cos(ang), math.sin(ang)
    out = []
    for dx, dz in ((-L / 2, -D / 2), (L / 2, -D / 2), (L / 2, D / 2), (-L / 2, D / 2)):
        x, z = (cx + dx) * scale, (cz + dz) * scale
        out.append((ox + c * x - s * z, oz + s * x + c * z))
    return out


def _pip(x, z, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, zi = poly[i]; xj, zj = poly[j]
        if ((zi > z) != (zj > z)) and (x < (xj - xi) * (z - zi) / (zj - zi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _union_outline(rects):
    """직사각형 1～3개(같은 각도)의 바깥 윤곽. 집 기준 좌표의 격자(0.3m)로 칠한 뒤 경계를 따라간다."""
    xs = [cx + sx * L / 2 for cx, cz, L, D in rects for sx in (-1, 1)]
    zs = [cz + sz * D / 2 for cx, cz, L, D in rects for sz in (-1, 1)]
    xs_u = sorted(set(round(v, 3) for v in xs)); zs_u = sorted(set(round(v, 3) for v in zs))
    def filled(i, j):
        mx = (xs_u[i] + xs_u[i + 1]) / 2; mz = (zs_u[j] + zs_u[j + 1]) / 2
        return any(abs(mx - cx) <= L / 2 + 1e-6 and abs(mz - cz) <= D / 2 + 1e-6 for cx, cz, L, D in rects)
    # 경계 변 모으기
    edges = []
    for i in range(len(xs_u) - 1):
        for j in range(len(zs_u) - 1):
            if not filled(i, j):
                continue
            x0, x1, z0, z1 = xs_u[i], xs_u[i + 1], zs_u[j], zs_u[j + 1]
            if j == 0 or not filled(i, j - 1): edges.append(((x0, z0), (x1, z0)))
            if i == len(xs_u) - 2 or not filled(i + 1, j): edges.append(((x1, z0), (x1, z1)))
            if j == len(zs_u) - 2 or not filled(i, j + 1): edges.append(((x1, z1), (x0, z1)))
            if i == 0 or not filled(i - 1, j): edges.append(((x0, z1), (x0, z0)))
    nxt = {}
    for a, b in edges:
        nxt.setdefault(a, []).append(b)
    start = min(nxt)
    poly = [start]; cur = start
    for _ in range(len(edges)):
        b = nxt[cur].pop(0)
        if b == start:
            break
        poly.append(b); cur = b
    # 한 줄 위의 점 빼기
    clean = []
    for k, p in enumerate(poly):
        a = poly[k - 1]; c = poly[(k + 1) % len(poly)]
        if abs((p[0] - a[0]) * (c[1] - p[1]) - (p[1] - a[1]) * (c[0] - p[0])) > 1e-9:
            clean.append(p)
    return clean


def houses():
    sys.path.insert(0, os.path.join(BASE, "scripts"))
    import terrain_loader as tl
    dem = tl.load_dem(era=2, year=1916)
    pcs = json.load(open(os.path.join(OUT, "parcels.json")))
    vis = json.load(open(os.path.join(BASE, "out", "era2_fix_20261218", "visible_1916.json")))
    blockers = []
    for b in vis:
        p = b.get("plan")
        if p and isinstance(p[0], list) and len(p) >= 3 and not b["id"].startswith("keijo_med_1916"):
            blockers.append([(float(x), float(z)) for x, z in p])
    # 1913 도로(지도 짝 map1913)와 하천(대학천) — 집이 길이나 물 위에 놓이지 않게 둘 다 피한다
    vec = json.load(open(os.path.join(BASE, "viewer", "data", "vectors.json")))
    roads = []
    for key in ("roads1913", "map1913", "streams1913"):
        for r in (vec.get(key) or []):
            pts = r.get("pts") or r.get("points") or r.get("coords") or []
            if pts:
                roads.append((pts, float(r.get("width") or r.get("w") or 4.0)))
    out, skipped = [], {"noFit": 0, "blocked": 0, "road": 0}

    def near_blocker(pts, buf=2.0):
        for poly in blockers:
            xs = [p[0] for p in poly]; zs = [p[1] for p in poly]
            if max(p[0] for p in pts) < min(xs) - buf or min(p[0] for p in pts) > max(xs) + buf:
                continue
            if max(p[1] for p in pts) < min(zs) - buf or min(p[1] for p in pts) > max(zs) + buf:
                continue
            for x, z in pts:
                if _pip(x, z, poly):
                    return True
            for x, z in poly:
                if _pip(x, z, pts):
                    return True
        return False

    def _seg_dist(p, q, a_, b_):
        """선분 pq 와 선분 ab 사이 가장 가까운 거리."""
        def pt_seg(px, pz, ax, az, bx, bz):
            vx, vz = bx - ax, bz - az
            t = max(0.0, min(1.0, ((px - ax) * vx + (pz - az) * vz) / (vx * vx + vz * vz + 1e-12)))
            return math.hypot(px - (ax + t * vx), pz - (az + t * vz))
        def cross(o, a1, b1):
            return (a1[0] - o[0]) * (b1[1] - o[1]) - (a1[1] - o[1]) * (b1[0] - o[0])
        d1, d2 = cross(p, q, a_), cross(p, q, b_)
        d3, d4 = cross(a_, b_, p), cross(a_, b_, q)
        if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
            return 0.0
        return min(pt_seg(*p, *a_, *b_), pt_seg(*q, *a_, *b_), pt_seg(*a_, *p, *q), pt_seg(*b_, *p, *q))

    def on_road(pts):
        """1913 도로(폭의 반 + 0.3m) 안에 집의 변이 들거나 도로 마디가 집 안에 있으면 걸린다."""
        n = len(pts)
        xs = [p[0] for p in pts]; zs = [p[1] for p in pts]
        for line, wdt in roads:
            lx = [q[0] for q in line]; lz = [q[1] for q in line]
            if max(lx) < min(xs) - wdt or min(lx) > max(xs) + wdt or max(lz) < min(zs) - wdt or min(lz) > max(zs) + wdt:
                continue
            for k in range(len(line) - 1):
                a_ = (line[k][0], line[k][1]); b_ = (line[k + 1][0], line[k + 1][1])
                if _pip(a_[0], a_[1], pts):
                    return True
                for i in range(n):
                    if _seg_dist(tuple(pts[i]), tuple(pts[(i + 1) % n]), a_, b_) < wdt / 2 + 0.3:
                        return True
        return False

    for pc in pcs:
        seed = pc["id"] + f"{pc['label'][0]:.1f}{pc['label'][1]:.1f}"
        area = pc["areaM2"]
        r = _h(seed, "kind")
        kind = "choga" if r < 0.62 else ("giwa" if r < 0.91 else "wafu")  # 표2 6 : 3 : 1(넣지 못한 필지를 빼고 그 비율에 가깝게)
        if kind == "wafu":
            plan_kind = "ilja"
        elif kind == "giwa" and area >= 250 and _h(seed, "plan") < 0.5:
            plan_kind = "digeut"
        elif area >= 110 and _h(seed, "plan") < 0.6:
            plan_kind = "giyeok"
        else:
            plan_kind = "ilja"
        hull = [tuple(p) for p in pc["hull"]]
        inside = pc["inside1m"]
        cx0, cz0 = pc["center"]
        placed = None
        # 크기는 줄이지 않는다 — 참고표(house_refs_report.md 표2)의 칸 약 2.4m·一자 앞면 8～9m를 지킨다. 들어가지 않는 좁은 필지는 비운다
        # 좁은 대지: 2칸 집을 필지에 들어갈 만큼 줄여 넣는다(2026-12-18 사용자 말씀 「옵션2. 추정 표시 제외.」 「그대로 해」)
        tries = [(plan_kind, 1.0)] + ([("ilja", 1.0)] if plan_kind != "ilja" else []) + [("ilja2", sc_) for sc_ in (1.0, 0.875, 0.75, 0.625)]
        origins = [(cx0, cz0)] + [tuple(q) for q in inside[:: max(1, len(inside) // 40)]]
        why = "noFit"
        for pk, sc in tries:
            kk = kind if pk != "ilja2" else "choga"
            rects = _house_shape(kk if not (pk == "digeut" and kk != "giwa") else "giwa", pk, seed)
            for dang in (0.0, math.pi / 2, math.pi, -math.pi / 2):
                ang = pc["axisRad"] + dang
                for ox, oz in origins:
                    pts = [pt for rc in rects for pt in _rect_pts(*rc, ang, ox, oz, sc)]
                    if not all(_pip(x, z, hull) for x, z in pts):
                        continue
                    if any(min((x - a_) ** 2 + (z - b_) ** 2 for a_, b_ in inside) > 1.0 ** 2 for x, z in pts):
                        continue
                    local = _union_outline([(cx * sc, cz * sc, L * sc, D * sc) for cx, cz, L, D in rects])
                    c_, s_ = math.cos(ang), math.sin(ang)
                    plan = [[round(ox + c_ * x - s_ * z, 2), round(oz + s_ * x + c_ * z, 2)] for x, z in local]
                    if near_blocker(plan):
                        why = "blocked"; continue
                    if on_road(plan):
                        why = "road"; continue
                    placed = (pk, sc, ang, ox, oz, rects, plan, kk)
                    break
                if placed:
                    break
            if placed:
                break
        if not placed:
            skipped[why] += 1
            continue
        pk, sc, ang, ox, oz, rects, plan, kind = placed
        ys = [tl.sample_dem(dem, x, z) for x, z in plan]
        gy = tl.sample_dem(dem, ox, oz)
        t = TYPES[kind]
        pk_ko = {"ilja": "一자", "ilja2": "一자", "giyeok": "ㄱ자", "digeut": "ㄷ자"}[pk]
        hid = f"h1913_{pc['id']}"
        out.append({
            "id": hid, "kind": kind, "planKind": pk, "scale": sc,
            "name": f"1913 지적원도 대지 추정 민가 ({t['name']} {pk_ko})",
            "center": [round(ox, 2), round(oz, 2)], "angleRad": round(ang, 4),
            "wings": [[round(cx * sc, 3), round(cz * sc, 3), round(L * sc, 3), round(D * sc, 3)] for cx, cz, L, D in rects],
            "plan": plan, "eave": t["eave"], "ridge": t["ridge"], "roof": t["roof"],
            "roofColor": t["roofColor"], "wall": t["wall"],
            "groundY": round(gy, 2), "minGroundY": round(min(ys), 2), "maxGroundY": round(max(ys), 2),
            "parcel": {"id": pc["id"], "areaM2": pc["areaM2"], "label": pc["label"], "labelScore": pc["labelScore"]},
        })
    # 집끼리 겹치면 뒤의 것을 뺀다
    kept = []
    for hrec in out:
        if any(_overlap(hrec["plan"], k["plan"]) for k in kept):
            skipped.setdefault("overlap", 0)
            skipped["overlap"] += 1
            continue
        kept.append(hrec)
    with open(os.path.join(BASE, "viewer", "data", "houses_1913.json"), "w") as f:
        json.dump({"note": "1913 지적원도 「垈」 필지의 추정 민가. scripts/build_houses_1913.py 가 만든다. 손으로 고치지 않는다.",
                   "placement": [float(v) for v in _SIM], "houses": kept}, f, ensure_ascii=False, indent=0)
    from collections import Counter
    print("houses", len(kept), "parcels", len(pcs), skipped,
          Counter(h["kind"] for h in kept), Counter(h["planKind"] for h in kept))


def relocate():
    """지적원도를 다시 맞추면 집을 새로 고르지 않고 지금 있는 집을 지도와 같은 식으로 옮긴다.
    글자 찾기부터 다시 돌리면 씨앗(글자 자리)이 달라져 집의 종류와 번호가 바뀌고 묶음 GLB와 맞지 않는다.
    땅 높이는 새 자리에서 다시 읽는다. 놓은 식을 파일에 적으므로 여러 번 돌려도 같다."""
    import terrain_loader as tl
    path = os.path.join(BASE, "viewer", "data", "houses_1913.json")
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    a, b, tx, ty = doc.get("placement") or [float(v) for v in _SIM_BEFORE_20261226]
    det = a * a + b * b

    def mv(p):
        x, z = p[0] - tx, p[1] - ty
        nx, nz = px_to_world((a * x + b * z) / det, (a * z - b * x) / det)
        return [round(float(nx), 2), round(float(nz), 2)]

    dem = tl.load_dem(era=2, year=1916)
    far = 0.0
    for h in doc["houses"]:
        c0 = h["center"]
        h["plan"] = [mv(p) for p in h["plan"]]
        h["center"] = mv(c0)
        h["parcel"]["label"] = mv(h["parcel"]["label"])
        ys = [tl.sample_dem(dem, x, z) for x, z in h["plan"]]
        h["groundY"] = round(tl.sample_dem(dem, *h["center"]), 2)
        h["minGroundY"], h["maxGroundY"] = round(min(ys), 2), round(max(ys), 2)
        far = max(far, math.hypot(h["center"][0] - c0[0], h["center"][1] - c0[1]))
    out = {"note": doc["note"], "placement": [float(v) for v in _SIM], "houses": doc["houses"]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0)
    print("relocate", len(doc["houses"]), "가장 멀리 옮긴 거리", round(far, 2))


def _overlap(a, b):
    if max(p[0] for p in a) < min(p[0] for p in b) or min(p[0] for p in a) > max(p[0] for p in b):
        return False
    if max(p[1] for p in a) < min(p[1] for p in b) or min(p[1] for p in a) > max(p[1] for p in b):
        return False
    return any(_pip(x, z, b) for x, z in a) or any(_pip(x, z, a) for x, z in b)


# 1917.12 경성의학전문학교 동남 기슭 교사 신축으로 철거되는 부지 구획 내 12채 (2026-12-21 사용자 승인)
KEIJO_MED_SITE_HOUSE_IDS = frozenset({
    "h1913_p0159", "h1913_p0204", "h1913_p0205", "h1913_p0201",
    "h1913_p0104", "h1913_p0078", "h1913_p0121", "h1913_p0264",
    "h1913_p0311", "h1913_p0148", "h1913_p0234", "h1913_p0081",
})

# 공업전문학교·중앙시험소 부지에 든 집(2026-12-22 배치도 대조): 1916년 배치도에 이미 학교 건물이 있는 곳은 1915년까지, 1918년 도면의 새 건물 자리는 1916년까지
KTH_SITE_HOUSE_END = {
    "h1913_p0144": 1915, "h1913_p0211": 1915, "h1913_p0212": 1915, "h1913_p0315": 1915, "h1913_p0369": 1915, "h1913_p0103": 1915,
    "h1913_p0062": 1916, "h1913_p0092": 1916, "h1913_p0110": 1916, "h1913_p0094": 1916,
}

# 1925년 유리건판 7352·7353·7354에 빈 밭으로 찍힌 곳의 집(2026-12-27 사용자 말씀): 2기 셋째 시점(1924～25)에서만 뺀다
PHOTO_1925_EMPTY_FIELD_HOUSE_END = {h: 1923 for h in (
    "h1913_p0005", "h1913_p0006", "h1913_p0032", "h1913_p0042", "h1913_p0049", "h1913_p0060",
    "h1913_p0086", "h1913_p0116", "h1913_p0209", "h1913_p0304", "h1913_p0320", "h1913_p0353")}

# 영희전 궁장(1900 의궤 「永禧殿圖」·1916 배치도)의 담 위에 놓인 집: 넣지 않는다(2026-12-27 사용자 말씀)
ON_PALACE_WALL_HOUSE_IDS = frozenset({"h1913_p0033", "h1913_p0041"})

# ---------------------------------------------------------------- 5. 건물 자료·모델 목록에 넣기
REF_TEXT = ("참고 주택: 국립중앙박물관 유리건판 7352(1925)·엽서 40105(초가 6 : 기와 3 : 일본식 1, 一자 초가 앞면 약 8～9m, "
            "처마 초가 2.0m·기와 2.4～2.8m 추정)")


def apply(remove_only=False):
    """viewer/data/buildings.json 과 viewer/assets/models/manifest.json 에서 h1913_ 기록을 지우고 새로 넣는다.
    모델 파일(묶음 GLB)은 여기서 쓰지 않는다 — 판정을 통과한 후보를 model_swap.py install 로 넣는다."""
    houses = json.load(open(os.path.join(BASE, "viewer", "data", "houses_1913.json"), encoding="utf-8"))["houses"]
    pack_path = os.path.join(OUT, "pack_map.json")
    bpath = os.path.join(BASE, "viewer", "data", "buildings.json")
    mpath = os.path.join(BASE, "viewer", "assets", "models", "manifest.json")
    bs_before = json.load(open(bpath, encoding="utf-8"))
    bs = [b for b in bs_before if not b["id"].startswith("h1913_")]
    man = json.load(open(mpath, encoding="utf-8"))
    if os.path.exists(pack_path):
        pack = json.load(open(pack_path, encoding="utf-8"))
    else:  # 묶음 GLB를 새로 만들지 않았으면 지금 모델 목록의 묶음을 그대로 쓴다
        pack = {k: os.path.basename(v["url"]) for k, v in man["models"].items() if k.startswith("h1913_")}
    models_before = man["models"]
    man["models"] = {k: v for k, v in models_before.items() if not k.startswith("h1913_")}
    sheet_src = "1913 연건·원남·동숭 지적원도(국가기록원 BJCA000294～330, 원본 크기 다운로드) 「垈」 필지"
    if remove_only:
        houses = []  # 되돌리기(블렌더 기준 9-3): h1913_ 기록만 지운다
    houses = [h for h in houses if h["id"] not in ON_PALACE_WALL_HOUSE_IDS]
    for h in houses:
        if h["id"] not in pack:
            raise SystemExit(f"묶음 GLB에 없는 집: {h['id']} — blender/build_houses_1913.py 를 다시 돌린다")
        xs = [p[0] for p in h["plan"]]; zs = [p[1] for p in h["plan"]]
        area = 0.0
        for i in range(len(h["plan"])):
            x0, z0 = h["plan"][i]; x1, z1 = h["plan"][(i + 1) % len(h["plan"])]
            area += x0 * z1 - x1 * z0
        kind_ko = TYPES[h["kind"]]["name"]
        in_keijo_med = h["id"] in KEIJO_MED_SITE_HOUSE_IDS
        eyr_end = 1916 if in_keijo_med else KTH_SITE_HOUSE_END.get(h["id"], PHOTO_1925_EMPTY_FIELD_HOUSE_END.get(h["id"], 1925))
        span_desc = "2기 1단계(1910～1916, 경성의전 교사 신축 전) 화면에만 보인다." if in_keijo_med else f"2기(1910～{eyr_end}) 화면에 보인다."
        note = (f"{kind_ko}{'로' if kind_ko == '초가' else '으로'} 추정했다(필지 {h['parcel']['areaM2']}㎡). "
                f"1913 지적원도의 대지 필지마다 놓은 추정 건물이며, 실제 집의 모양과 위치를 알려 주는 자료는 없다. {span_desc}")
        bs.append({
            "id": h["id"], "name": h["name"], "category": "context", "eras": [2],
            "eraYearRange": {"2": [1910, eyr_end]}, "eraNames": {"era2": h["name"]},
            "plan": h["plan"], "center": h["center"], "area": round(abs(area) / 2, 1),
            "groundY": h["groundY"], "minGroundY": h["minGroundY"], "maxGroundY": h["maxGroundY"],
            "height": h["ridge"], "levels": 1, "wall": h["wall"], "roof": "hip", "roofColor": h["roofColor"],
            "roofColorStatus": "추정", "osmId": None,
            "source": f"{sheet_src}; {REF_TEXT}", "note": note, "dataGrade": "추정", "isEraVariant": True,  # 4·5기 주변 주택(_e4·_e5)처럼 그 시대 전용 기록 — 뒤 시대에 철거 흔적으로 그리지 않는다
        })
        man["models"][h["id"]] = {
            "url": "./assets/models/" + pack[h["id"]], "nodeName": h["id"],
            # 묶음 GLB를 새로 만들지 않았으면 넣을 때 적힌 판 글자를 그대로 둔다
            "version": "2026-12-18-h1913" if os.path.exists(pack_path) else models_before[h["id"]]["version"],
            "offset": [0, 0, 0], "rotationY": 0, "pinHeight": round(h["ridge"] + 1.5, 2),
            "source": f"1913 지적원도 대지 추정 민가 — {sheet_src}; {REF_TEXT} (2기 전용)",
        }
    # 있던 기록은 있던 차례에 둔다
    at = {b["id"]: i for i, b in enumerate(bs_before)}
    bs.sort(key=lambda b: at.get(b["id"], len(at)))
    at = {k: i for i, k in enumerate(models_before)}
    man["models"] = dict(sorted(man["models"].items(), key=lambda kv: at.get(kv[0], len(at))))
    with open(bpath, "w", encoding="utf-8") as f:
        json.dump(bs, f, ensure_ascii=False, separators=(",", ":"))
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("apply", len(houses), "buildings", len(bs), "models", len(man["models"]))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "mosaic":
        build_mosaic()
    elif cmd == "detect":
        detect(float(sys.argv[2]) if len(sys.argv) > 2 else 0.55)
    elif cmd == "parcels":
        parcels()
    elif cmd == "houses":
        houses()
    elif cmd == "relocate":
        relocate()
    elif cmd == "apply":
        apply(remove_only=("--remove" in sys.argv))
    else:
        print(__doc__)
