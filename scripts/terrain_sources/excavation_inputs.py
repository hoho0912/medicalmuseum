#!/usr/bin/env python3
"""발굴·시굴·수리보고서 22건(excavations_22.json) 및 1908 사진 사면·6기 정적 입력 합성 모듈."""
import json
import math
import os
import numpy as np
from .grid_solver import blend_poly, sample_grid

SRC_DIR = os.path.dirname(os.path.abspath(__file__))


def load_excavation_specs():
    with open(os.path.join(SRC_DIR, "excavations_22.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def load_era6_south_pre2004():
    with open(os.path.join(SRC_DIR, "era6_south_pre2004.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def apply_ward_yard_and_1908_sightline(H, period, year_mid, H_now, XX, ZZ, x_min, z_min, step, tracker, ex_spec):
    """1~5기 병동 마당(ex2017 풍화암반 원지반) + 1908 배면 우하단 풀숲 비탈 + 격리실 동북 절개 비탈 반영."""
    in_site = (XX >= -225.0) & (XX <= 280.0) & (ZZ >= -405.0) & (ZZ <= 348.0)
    wspec = ex_spec["ex2017_daehan_wards"]

    tz = np.clip((-18.0 - ZZ) / 127.0, 0.0, 1.0)
    east_gentle = 0.16 * np.tanh(XX / 26.0) * np.sin(np.pi * np.clip(tz, 0.05, 0.95))
    yard_target = 52.22 - 0.97 * (tz ** 0.92) + east_gentle
    protect_animal = ((XX >= 49.0) & (XX <= 65.0) & (ZZ >= -12.0) & (ZZ <= 4.0)) if year_mid >= 1926 else None

    # 단계 1: ex2017 병동 마당 원지반 평탄면 및 정면 시선 개방(카메라 발치 강제 융기 제거)
    H_before_yard = H.copy()
    if year_mid <= 1967:
        # 1:600 원도(nak_0000039947) 북서쪽 소나무 언덕 발치를 침범하지 않도록 z=-148..-112 서변 경계 축소
        yard_poly = [
            [-28.0, -148.0], [26.0, -148.0], [48.0, -124.0], [54.0, -18.0],
            [-52.0, -18.0], [-64.0, -36.0], [-64.0, -74.0], [-49.0, -76.0],
            [-49.0, -104.0], [-44.5, -121.0], [-30.0, -130.0],
        ]
        blend_poly(H, yard_poly, yard_target, XX, ZZ, x_min, z_min, step, skirt_m=5.0, protect_mask=protect_animal)
        blend_poly(H, [[-26.0, -16.0], [28.0, -16.0], [28.0, 10.0], [-26.0, 10.0]], 52.25, XX, ZZ, x_min, z_min, step, skirt_m=6.0, protect_mask=protect_animal)

        # 병동 북쪽·북서쪽 언덕 비탈은 1:600 고해상도 등고선(숫자)이 덮으므로 사진으로 어림한 비탈을 쓰지 않는다(2026-12-25)
    else:
        yard_5_poly = [[-50.0, -84.0], [54.0, -84.0], [54.0, -18.0], [-50.0, -18.0]]
        blend_poly(H, yard_5_poly, yard_target, XX, ZZ, x_min, z_min, step, skirt_m=14.0, protect_mask=protect_animal)
        blend_poly(H, [[-26.0, -16.0], [28.0, -16.0], [28.0, 10.0], [-26.0, 10.0]], 52.25, XX, ZZ, x_min, z_min, step, skirt_m=6.0, protect_mask=protect_animal)

    if tracker is not None:
        tracker.record_height(
            "ex2017_wards_bedrock",
            period,
            "도면",
            f"{wspec['source_pdf']} (풍화암반 원지반 1지점 51.25~51.30m·2지점 51.70~51.75m·3지점 51.40~51.50m, 1층 마루 52.00~52.25m 연속 완경사 마당)",
            False,
            H_before_yard,
            H,
            in_site,
            assumption="2015~2017년 정밀발굴 실측 풍화암반 원지반·줄기초 상면 표고가 1908년 창건~구 병동 존치기 마당 원지반을 보존함",
        )

    # 단계 2: 1908 배면 우하단 풀숲 비탈(14번) + 격리실 동북 절개 비탈(4절)
    if year_mid <= 1967:
        H_before_slopes = H.copy()

        # (b) p188_isolation_ward.png 우측(iso_1908 본채 및 동북 소형 맞배 부속동 앞 남동~동쪽) 밝은 흙 절개·단차 비탈 (1~2기)
        if year_mid <= 1910:
            # iso_1908 본채(X=[-25.3, 17.3], Z=[-143.7, -130.8])와 동북 맞배 부속동(X=[18.2, 23.8], Z=[-147.5, -141.3])
            # 발자국 + 2m 여유(5m 격자 이중선형 보간 인접 노드 포함) 보호
            protect_iso_cut = (
                ((XX >= -30.5) & (XX <= 20.5) & (ZZ >= -145.5) & (ZZ <= -129.5))
                | ((XX >= 14.5) & (XX <= 25.5) & (ZZ >= -150.5) & (ZZ <= -139.5))
            )
            if year_mid >= 1911:
                # 2기 신축 동측 북단 연장복도(corridor_e_ext_1916), 동북 부속동(ward_aux_ne_1916), 동5병동(ward_e_1912_5) 기단 보호
                protect_iso_cut |= (XX >= 4.5) & (XX <= 15.5) & (ZZ >= -135.5) & (ZZ <= -79.0)
                protect_iso_cut |= (XX >= 24.5) & (XX <= 37.0) & (ZZ >= -137.5) & (ZZ <= -128.0)
                protect_iso_cut |= (XX >= 9.5) & (XX <= 42.0) & (ZZ >= -121.0) & (ZZ <= -108.0)
            # 격리실·부속동 앞 대지(51.35m) 끝단에서 3.5~5m 폭의 또렷한 절개 급사면(51.35m -> 49.15m, ~2.2m 단차)으로 성형해 동쪽 계곡으로 열림
            t_se_x = np.clip((XX - 18.0) / 36.0, 0.0, 1.0)
            t_se_z = np.clip((ZZ - (-134.0)) / 14.0, 0.0, 1.0)
            iso_cut_tgt = 49.15 - 0.30 * (0.75 * t_se_x + 0.25 * t_se_z)
            if year_mid <= 1910:
                iso_cut_poly = [[19.5, -128.0], [26.5, -141.0], [56.0, -143.0], [56.0, -116.0], [19.5, -116.0]]
            else:
                iso_cut_poly = [[19.5, -127.0], [38.0, -141.0], [58.0, -141.0], [58.0, -121.0], [19.5, -121.0]]
            blend_poly(H, iso_cut_poly, iso_cut_tgt, XX, ZZ, x_min, z_min, step, skirt_m=4.2, protect_mask=protect_iso_cut)

        if tracker is not None:
            tracker.record_height(
                "photo_1908_rear_and_iso_slopes",
                period,
                "사진",
                f"{wspec['photo_ref']} · p188_isolation_ward.png(격리실 동남 절개 단차 비탈 51.35->49.15m, ~2.2m)",
                (year_mid <= 1910),
                H_before_slopes,
                H,
                in_site,
                assumption="" if year_mid <= 1910 else "격리실 동남 절개 비탈은 1908~1910년에만 두고, 1911년 병동 증축 뒤는 1:600 도면의 평평한 대지를 따름",
            )


def _cells_touching_inside(poly, margin_m, shape, x_min, z_min, step, sub=0.5):
    """담 안쪽(담에서 margin_m 들어온 곳)에 걸치는 격자 칸의 네 모서리를 True 로 돌려준다."""
    P = np.asarray(poly, dtype=float)
    Q = np.roll(P, -1, axis=0)
    nz, nx = shape
    out = np.zeros(shape, dtype=bool)
    i0, i1 = int((P[:, 0].min() - x_min) // step), int((P[:, 0].max() - x_min) // step)
    j0, j1 = int((P[:, 1].min() - z_min) // step), int((P[:, 1].max() - z_min) // step)
    offs = np.arange(sub / 2.0, step, sub)
    for j in range(max(0, j0), min(nz - 2, j1) + 1):
        for i in range(max(0, i0), min(nx - 2, i1) + 1):
            X, Z = np.meshgrid(x_min + i * step + offs, z_min + j * step + offs)
            X, Z = X.ravel(), Z.ravel()
            odd = np.zeros(X.size, dtype=bool)
            dist = np.full(X.size, 1e9)
            for (ax, az), (bx, bz) in zip(P, Q):
                if az != bz:
                    odd ^= ((az > Z) != (bz > Z)) & (X < (bx - ax) * (Z - az) / (bz - az) + ax)
                t = np.clip(((X - ax) * (bx - ax) + (Z - az) * (bz - az)) / ((bx - ax) ** 2 + (bz - az) ** 2), 0.0, 1.0)
                dist = np.minimum(dist, np.hypot(X - ax - t * (bx - ax), Z - az - t * (bz - az)))
            if np.any(odd & (dist >= margin_m)):
                out[j:j + 2, i:i + 2] = True
    return out


def apply_northeast_excavations(H, period, year_mid, H_now, XX, ZZ, x_min, z_min, step, tracker, ex_spec):
    """북동부 발굴·수리보고서(영희전 1~3기/4~5기 성토 분리, ex2021, ex2014a/b, ex2011b, ex2022, 내삽 3구역) 반영."""
    in_site = (XX >= -225.0) & (XX <= 280.0) & (ZZ >= -405.0) & (ZZ <= 348.0)
    nz, nx = H.shape

    # 1. 영희전 일곽 (1~3기: 46.07/47.08/44.68m -> 4~5기: 1950년대 이후 1차 성토 46.75/47.68/44.78m)
    H_before_yh = H.copy()
    yh_spec = ex_spec["ex2010_khis2024_yeonghuijeon"]
    if year_mid <= 1945:
        yh_court = float(yh_spec["courtyard_viewer_m"])          # 46.07
        yh_ian = float(yh_spec["iancheong_terrace"]["viewer_m"]) # 47.08
        yh_sin = float(yh_spec["sinmun_hamchunmun"]["viewer_m"]) # 44.68
        yh_stage_lbl = f"1~3기 원지반 정전 마당 {yh_court:.2f}m·이안청 단상 {yh_ian:.2f}m·신문 {yh_sin:.2f}m"
        yh_assump = "2010 발굴 및 2024 수리보고서 CAD 실측 유구 표고가 1~3기(1908~1945) 영희전·함춘문 원지반을 보존함"
    else:
        f45 = yh_spec["era4_5_postwar_fill"]
        yh_court = float(f45["courtyard_viewer_m"])  # 46.75
        yh_ian = float(f45["iancheong_viewer_m"])    # 47.68
        yh_sin = float(f45["sinmun_viewer_m"])       # 44.78
        yh_stage_lbl = f"4~5기 해방 후 1950년대 1차 성토층 정전 마당 {yh_court:.2f}m(+0.68m)·이안청 단상 {yh_ian:.2f}m·신문 {yh_sin:.2f}m"
        yh_assump = f45["note"]

    # 1968년 이전에는 남쪽 작은 언덕(1:600 도면 최고 154척)과 서쪽 비탈을 지우지 않게 마당 안쪽만 고친다
    keep_hill = year_mid <= 1967
    yh_poly = [[14.0, -246.0], [84.0, -246.0], [84.0, -212.0], [14.0, -212.0]] if keep_hill else [[10.0, -252.0], [88.0, -252.0], [88.0, -200.0], [10.0, -200.0]]
    tx_yh = np.clip((XX - 47.1) / (81.07 - 47.1), 0.0, 1.0)
    yh_surf = yh_court * (1.0 - tx_yh) + yh_sin * tx_yh
    blend_poly(H, yh_poly, yh_surf, XX, ZZ, x_min, z_min, step, skirt_m=7.0 if keep_hill else 24.0)
    blend_poly(H, [[16.0, -236.0], [26.0, -236.0], [26.0, -218.0], [16.0, -218.0]], yh_ian, XX, ZZ, x_min, z_min, step, skirt_m=6.0)
    blend_poly(H, [[31.5, -241.0], [47.0, -241.0], [47.0, -213.0], [31.5, -213.0]], yh_court, XX, ZZ, x_min, z_min, step, skirt_m=4.0)
    blend_poly(H, [[78.0, -232.0], [85.0, -232.0], [85.0, -222.0], [78.0, -222.0]], yh_sin, XX, ZZ, x_min, z_min, step, skirt_m=5.0)

    # 서쪽 비탈(x=-25..+15, z=-250..-195) 5m 인접 단차 <= 3.10m 단조 보정
    for iz in range(nz):
        z = z_min + iz * step
        if keep_hill or not (-250.0 <= z <= -195.0):
            continue
        ix_w = int(round((-25.0 - x_min) / step))
        ix_e = int(round((15.0 - x_min) / step))
        vw, ve = H[iz, ix_w], H[iz, ix_e]
        prev = vw
        for ix in range(ix_w + 1, ix_e):
            t = 0.5 * (1.0 - math.cos(math.pi * (ix - ix_w) / (ix_e - ix_w)))
            raw = (1.0 - t) * vw + t * ve
            val = min(prev, max(ve, raw))
            if prev - val > 3.05:
                val = prev - 3.05
            H[iz, ix] = val
            prev = val

    if tracker is not None:
        tracker.record_height(
            "ex2010_2024cad_yeonghuijeon",
            period,
            "도면",
            f"{yh_spec['source_pdf']} · 2016 한울 p.52(ex2010 공식요약) ({yh_stage_lbl})",
            False,
            H_before_yh,
            H,
            in_site,
            assumption=yh_assump,
        )

    # 2. 북동 대지(NE_TERRACE + ex2021 + ex2014a/b + ex2011b + ex2022 + 내삽 3구역 ex2006·ex2011c·ex2025)
    H_before_ne = H.copy()
    # 1925년까지는 1:600 고해상도 등고선을 쓴다(해발, 발굴 층 높이/1918년 땅: 의학도서관 터 2구역 28.5~28.95m/29.04m, 정신병실 26.8~27.5m/27.38m, 의대 본관 중정 26.8m 아래/28.02m)
    use_drawing = year_mid <= 1925
    if year_mid <= 1920:
        ne_depth, med_cy_depth = -1.70, -1.50
    elif year_mid <= 1945:
        ne_depth, med_cy_depth = -0.35, -0.98
    else:
        ne_depth, med_cy_depth = 0.0, 0.0

    tx_ne = np.clip((XX - 81.0) / 55.0, 0.0, 1.0)
    tx_east_drain = np.clip((275.0 - XX) / 50.0, 0.0, 1.0)
    ne_target = H_now + ((-0.25) * (1.0 - tx_ne) + ne_depth * tx_ne) * tx_east_drain
    ne_poly = [[82.0, -340.0], [272.0, -340.0], [272.0, -142.0], [112.0, -142.0], [82.0, -188.0]]
    protect_ne = ((XX <= 108.0) & (ZZ <= -292.0)) | ((XX >= 108.0) & (XX <= 156.0) & (ZZ >= -100.0) & (ZZ <= -52.0))
    if not use_drawing:
        blend_poly(H, ne_poly, ne_target, XX, ZZ, x_min, z_min, step, skirt_m=20.0, protect_mask=protect_ne)

    ex21_depth = -1.70 if year_mid <= 1920 else (-0.45 if year_mid <= 1945 else 0.0)
    if abs(ex21_depth) > 0.01 and not use_drawing:
        blend_poly(H, [[124.0, -216.0], [212.0, -216.0], [212.0, -154.0], [124.0, -154.0]], H_now + ex21_depth, XX, ZZ, x_min, z_min, step, skirt_m=18.0, protect_mask=protect_ne)
    if abs(med_cy_depth) > 0.01 and not use_drawing:
        blend_poly(H, [[190.0, -266.0], [210.0, -266.0], [210.0, -246.0], [190.0, -246.0]], H_now + med_cy_depth, XX, ZZ, x_min, z_min, step, skirt_m=14.0)

    for iz in range(nz):
        z = z_min + iz * step
        if use_drawing or not (-320.0 <= z <= -240.0):
            continue
        ix180 = int(round((180.0 - x_min) / step))
        ix275 = int(round((275.0 - x_min) / step))
        v180, v275 = H[iz, ix180], H_now[iz, ix275]
        for ix in range(ix180 + 1, ix275):
            t = (ix - ix180) / float(ix275 - ix180)
            floor_line = (1.0 - t) * min(v180, v275 + 0.6) + t * v275 - 0.15
            if H[iz, ix] < floor_line:
                H[iz, ix] = floor_line

    pond_target = 40.75 if year_mid <= 1920 else 41.55
    blend_poly(H, ex_spec["ex2014a_gyeongmogung_pond"]["polygon"], pond_target, XX, ZZ, x_min, z_min, step, skirt_m=6.0 if use_drawing else 18.0)

    inno_poly = ex_spec["ex2011b_innovation_center"]["polygon"]
    if use_drawing:
        pass  # 언덕마루만 높고 서쪽은 지금과 비슷한 1:600 도면을 따른다(구역 전체 +3m 가정을 없앰, 2026-12-25)
    else:
        # 절토한 언덕만 지금 땅 기준으로 두고, 남동쪽 의학전문학교 마당은 1:600 도면의 100척(38.2m)을 남긴다
        inno_cut = [[132.0, 64.0], [188.0, 46.0], [262.0, 46.0], [262.0, 78.0], [205.0, 80.0], [186.0, 92.0], [132.0, 102.0]]
        blend_poly(H, inno_cut, H_now + 0.45, XX, ZZ, x_min, z_min, step, skirt_m=16.0)

    # 원남동 20번지의 43.87m는 2021년 발굴 전 지면이다. 1967년까지는 1:600 도면의 등성이(126~132척)를 따른다
    if year_mid >= 1968:
        blend_poly(H, ex_spec["ex2022_wonnam_20_dotori_house"]["polygon"], 43.87, XX, ZZ, x_min, z_min, step, skirt_m=12.0)

    if 1911 <= year_mid <= 1925 and not use_drawing:
        blend_poly(H, [[62.0, -166.0], [115.0, -166.0], [115.0, -143.0], [62.0, -143.0]], 45.80, XX, ZZ, x_min, z_min, step, skirt_m=16.0)
    elif 1926 <= year_mid <= 1967:
        blend_poly(H, [[58.0, -170.0], [93.0, -170.0], [93.0, -153.0], [58.0, -153.0]], 46.60, XX, ZZ, x_min, z_min, step, skirt_m=16.0)

    if tracker is not None:
        tracker.record_height(
            "ex2021_2014ab_2011b_2022_stratigraphy",
            period,
            "도면",
            "2023 수도문물 연건동 28-2(ex2021 실측 3구역 200.1,-185.6) · 2016 한울 경모궁지(ex2014a)·의대 중정(ex2014b)·혁신센터(ex2011b) · 원남동 20(ex2022) · 내삽 3구역(ex2006·ex2011c·ex2025: 원문 표고 미기재, 북동 대지 다각형 내삽)",
            False,
            H_before_ne,
            H,
            in_site,
            assumption="발굴 토층도 문화층 해발표고(EL+13.50m)와 현대 매립(ex2014b 1946 이후 분리)·구릉 절토(ex2011b)를 반영하고, 원문 표고 미기재 3구역(ex2006·ex2011c·ex2025)은 북동 대지(NE_TERRACE) 다각형 시기별 값으로 내삽함",
        )

    # 3. 영희전 앞마당 1~3기(1908~1945) 단면 기울기 보정 (유리건판 7364 풀이 3점, 정전 기단·월대·이안청 및 4기 이후 미변경)
    if year_mid <= 1945 and "era1_3_courtyard_profile_1925" in yh_spec:
        H_before_cy = H.copy()
        cy_spec = yh_spec["era1_3_courtyard_profile_1925"]
        cx_yh, cz_yh = [float(v) for v in cy_spec["local_origin_xz"]]
        rot_yh = float(cy_spec["rotation_rad"])
        c_yh, s_yh = math.cos(rot_yh), math.sin(rot_yh)
        EE = (XX - cx_yh) * c_yh - (ZZ - cz_yh) * s_yh
        NN = -(XX - cx_yh) * s_yh - (ZZ - cz_yh) * c_yh

        ppts = cy_spec["profile_points"]
        e0, h0 = float(ppts[0]["e_m"]), float(ppts[0]["viewer_m"])
        e1, h1 = float(ppts[1]["e_m"]), float(ppts[1]["viewer_m"])
        e2, h2 = float(ppts[2]["e_m"]), float(ppts[2]["viewer_m"])
        slope1 = (h1 - h0) / (e1 - e0)
        slope2 = (h2 - h1) / (e2 - e1)
        slope3 = float(cy_spec.get("east_continuation_slope", -0.03))
        cy_target = np.where(
            EE <= e0,
            h0,
            np.where(
                EE <= e1,
                h0 + (EE - e0) * slope1,
                np.where(EE <= e2, h1 + (EE - e1) * slope2, h2 + (EE - e2) * slope3),
            ),
        )

        ext = cy_spec["extent_en"]
        e_lo = float(ext.get("stair_foot_e_min_m", ext["e_min_m"]))
        e_hi = float(ext["e_max_m"])
        n_lo = float(ext["n_min_m"])
        n_hi = float(ext["n_max_m"])
        sk_ns = float(ext.get("ns_wall_transition_m", 2.0))
        sk_e = float(ext.get("east_wall_transition_m", 1.5))

        def _band_weight(v, lo, hi, sk_l, sk_r):
            w = np.ones_like(v, dtype=float)
            if sk_l > 0.0:
                w = np.where(v < lo, np.where(v <= lo - sk_l, 0.0, 0.5 + 0.5 * np.cos(math.pi * (lo - v) / sk_l)), w)
            else:
                w = np.where(v < lo, 0.0, w)
            if sk_r > 0.0:
                w = np.where(v > hi, np.where(v >= hi + sk_r, 0.0, 0.5 + 0.5 * np.cos(math.pi * (v - hi) / sk_r)), w)
            else:
                w = np.where(v > hi, 0.0, w)
            return w

        w_cy = _band_weight(EE, e_lo, e_hi, 0.0, sk_e) * _band_weight(NN, n_lo, n_hi, sk_ns, sk_ns)
        # 정전 기단·월대 아래(e <= 10.024m) 및 이안청 땅 보호
        w_cy = np.where(EE <= 10.05, 0.0, w_cy)
        H[:] = w_cy * cy_target + (1.0 - w_cy) * H

        if tracker is not None:
            tracker.record_height(
                "photo_1925_gp7364_yeonghuijeon_courtyard",
                period,
                "사진",
                f"{cy_spec['source_ref']} (영희전 앞마당 1~3기 단면 e={e0:.2f}m {h0:.2f}m·e={e1:.2f}m {h1:.2f}m·e={e2:.2f}m {h2:.2f}m)",
                (period == "1924～1925"),
                H_before_cy,
                H,
                in_site,
                assumption=cy_spec["assumption"],
            )

        # 남쪽 담 안쪽: 1:600 도면의 언덕 비탈이 담을 넘어 들어온 칸을 담 안의 높이까지 깎는다(돋우지 않음, 담 바깥 언덕은 그대로)
        wi = cy_spec.get("wall_inside_flat")
        if wi:
            H_before_wi = H.copy()
            wi_target = cy_target.copy()
            for lv in sorted(wi["upper_levels"], key=lambda v: -float(v["e_max_m"])):
                wi_target = np.where(EE <= float(lv["e_max_m"]), float(lv["viewer_m"]), wi_target)
            cut = _cells_touching_inside(wi["inside_polygon_xz"], float(wi["margin_m"]), H.shape, x_min, z_min, step)
            H[:] = np.where(cut, np.minimum(H, wi_target), H)
            if tracker is not None:
                tracker.record_height(
                    "wall_inside_flat_yeonghuijeon",
                    period,
                    "도면",
                    f"{wi['source_ref']} (정전 일곽 남쪽 담 안쪽을 마당 높이로 고름)",
                    (year_mid <= 1925),
                    H_before_wi,
                    H,
                    in_site,
                    assumption=wi["assumption"],
                )


def apply_building_pads(H, period, year_mid, H_now, XX, ZZ, x_min, z_min, step, tracker):
    """1:600 도면의 등고선이 건물 평면을 지나는 곳(건물이 비탈에 걸리는 곳)만 건물 자리를 평평하게 고른다. 곳마다의 까닭은 building_pads_1600.json 의 why 에 있다."""
    in_site = (XX >= -225.0) & (XX <= 280.0) & (ZZ >= -405.0) & (ZZ <= 348.0)
    with open(os.path.join(SRC_DIR, "building_pads_1600.json"), "r", encoding="utf-8") as f:
        pads = json.load(f)["pads"]
    H_before = H.copy()
    period_end = int(period.split("～")[1])
    n = 0
    assumed = []
    for p in pads:
        if not (p["years"][0] <= period_end and year_mid <= p["years"][1]):
            continue
        if p.get("assumption"):
            assumed.append(f"{p['id']}: {p['assumption']}")
        level = p.get("level_m")
        if level is None:
            level = sample_grid(H_before, p["center"][0], p["center"][1], x_min, z_min, step)
        cut = p.get("max_cut_m")
        prot = None if cut is None else (H_before - level > float(cut))
        blend_poly(H, p["polygon"], level, XX, ZZ, x_min, z_min, step, skirt_m=float(p["skirt_m"]), protect_mask=prot)
        n += 1
    if tracker is not None and n:
        tracker.record_height(
            "building_pads_1600",
            period,
            "도면",
            f"건물 {n}곳 자리 고르기(scripts/terrain_sources/building_pads_1600.json) — 1:600 도면의 등고선이 건물 평면을 지나는 곳만 고름",
            (1911 <= year_mid <= 1925),
            H_before,
            H,
            in_site,
            assumption="건물 평면 안은 그 건물 가운데 땅 높이로 평평했던 것으로 둠(가정)" + ("; " + "; ".join(assumed) if assumed else ""),
        )


def build_era6_1978_2001_surface(H_now, XX, ZZ, x_min, z_min, step, tracker, ex_spec, south_pre2004):
    """6기(1978~2001): 정적 입력 era6_south_pre2004.json 및 2001 이후 5대 공사 구역 역투사 분리."""
    period = "1978～2001"
    in_site = (XX >= -225.0) & (XX <= 280.0) & (ZZ >= -405.0) & (ZZ <= 348.0)
    H6 = H_now.copy()
    nz, nx = H6.shape

    # (0) 정적 저장된 남서·남동 2004 치과병원·주차장 정비 전 경사 소구역 A·B 보존 (out/ 미의존)
    for ci, val in south_pre2004["cells"]:
        iz, ix = divmod(int(ci), nx)
        H6[iz, ix] = float(val)

    # (1) 본관 북쪽 구 병동 철거 후 지상 주차장 (ex2017 아스콘 하부 51.80~51.95m)
    tx_p = np.clip((XX + 55.0) / 150.0, 0.0, 1.0)
    tz_p = np.clip((-20.0 - ZZ) / 65.0, 0.0, 1.0)
    park_tgt = 51.95 - 0.10 * tx_p - 0.05 * tz_p
    blend_poly(H6, ex_spec["ex2017_daehan_wards"]["era6_parking_lot_asphalt_subbase"]["polygon"], park_tgt, XX, ZZ, x_min, z_min, step, skirt_m=18.0)

    # (2) 경모궁지 농구장 (ex2014a EL 27.85m = 41.35m)
    blend_poly(H6, ex_spec["ex2014a_gyeongmogung_pond"]["polygon"], 41.35, XX, ZZ, x_min, z_min, step, skirt_m=15.0)

    # (3) 2011 암병원·2007 서측 철골주차장 착공 전 서측 구 철탑주차장 완사면
    tx_w = np.clip((XX + 175.0) / 75.0, 0.0, 1.0)
    tz_w = np.clip((-ZZ) / 90.0, 0.0, 1.0)
    blend_poly(H6, [[-175.0, -90.0], [-100.0, -90.0], [-100.0, 0.0], [-175.0, 0.0]], 43.90 + 4.50 * tx_w + 0.85 * tz_w, XX, ZZ, x_min, z_min, step, skirt_m=15.0)

    # (4) 2015 혁신센터(ex2011b) 이전 구 KOICA 대지 (+0.45m)
    blend_poly(H6, ex_spec["ex2011b_innovation_center"]["polygon"], H_now + 0.45, XX, ZZ, x_min, z_min, step, skirt_m=14.0)

    # (5) 2024 도토리하우스(ex2022) 이전 필지 지면 (43.87m)
    blend_poly(H6, ex_spec["ex2022_wonnam_20_dotori_house"]["polygon"], 43.87, XX, ZZ, x_min, z_min, step, skirt_m=12.0)

    # 본관(0,0)=52.25m 고정 확인
    blend_poly(H6, [[-24.0, -14.0], [26.0, -14.0], [26.0, 8.0], [-24.0, 8.0]], H_now, XX, ZZ, x_min, z_min, step, skirt_m=4.0)

    # 2023 수치지형도는 행 0(role=base) 기저면이므로 차분 0인 바탕을 how='높이'로 적지 않고 role='base_reference'(how='모양')로 기록
    if tracker is not None:
        unchanged_base_mask = in_site & (np.abs(H6 - H_now) <= 0.01)
        tracker.record_verification(
            "ngii_2023_base_for_era6",
            period,
            "지형도",
            "viewer/data/terrain_now_2023.json (국토지리정보원 2023 1:5,000 수치지형도 바탕 참조 — 2001년 이후 공사 외 미변경 구역 유지)",
            False,
            unchanged_base_mask,
            in_site,
            assumption="행 0 바탕(terrain_now_2023.json) 대비 차분이 0인 구역의 기저면 참조(표고 미변경, how='모양'·role='base_reference')",
            role="base_reference",
        )
        tracker.record_height(
            "era6_excavation_pre2001_surfaces",
            period,
            "도면",
            "scripts/terrain_sources/era6_south_pre2004.json(남서·남동 2004 이전 286셀) · ex2017(본관 북쪽 지상 주차장 51.80~51.95m) · report3 A-003/A-004 · ex2014a(41.35m) · ex2011b · ex2022(43.87m) · 서측 구 철탑주차장 사면",
            True,
            H_now,
            H6,
            in_site,
            assumption="2001년 실측 배치도(A-003/A-004)와 2011~2022년 착공 직전 발굴 토층도 상면 지표 및 정적 남측 사면(era6_south_pre2004.json)으로 6기 표고를 복원함",
        )
        for uz in ("남서쪽 둔덕", "북쪽 언덕"):
            tracker.record_unused(
                period,
                "도면",
                uz,
                f"1978~2001년 「{uz}」 구역(새 본관 준공 뒤 절토·평탄화 완료 구간)의 당대 실측 지반 표고 도면이 아카이브에 없어 2023 수치지형도 바탕을 유지함",
                "자료정리_20261210/02_도면/목록.md (660건) · 자료정리_20261210/05_보고서_쪽그림/",
                set_by="자료",
            )
    return H6
