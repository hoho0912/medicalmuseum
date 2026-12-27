#!/usr/bin/env python3
"""시기별 사진 프러스텀 광선 대조 및 카메라 위치 검증 모듈 (how='모양', role='verification' 전용)."""
import math
import numpy as np
from .grid_solver import ZONES, sample_grid

W_PHOTOS = "viewer/data/photo_presets.json (59종) · out/terrain_evidence_20261213/merged.json"


def _preset_year(pr):
    sf, st, yp = pr.get("shotFrom"), pr.get("shotTo"), pr.get("yearPublished")
    if isinstance(sf, int) and isinstance(st, int):
        py = (sf + st) // 2
    elif isinstance(st, int):
        py = st
    elif isinstance(sf, int):
        py = sf
    elif isinstance(yp, int):
        py = yp
    else:
        return None
    if py < 1908 and isinstance(st, int) and st >= 1908:
        py = 1908
    return py


def _cast_frustum_cells(H, pr, x_min, z_min, step, in_site):
    """사진 프리셋 카메라(camPos·target·fov·aspect)에서 7x5 시야 광선을 쏴 실제 지형 교차 칸을 구한다."""
    nz, nx = H.shape
    mask = np.zeros((nz, nx), dtype=bool)
    cam = np.array(pr["camPos"], dtype=float)
    tgt = np.array(pr["target"], dtype=float)
    fwd = tgt - cam
    nrm = float(np.linalg.norm(fwd))
    if nrm < 1e-6:
        return mask
    fwd /= nrm
    up0 = np.array([0.0, 1.0, 0.0])
    right = np.cross(fwd, up0)
    rn = float(np.linalg.norm(right))
    if rn < 1e-6:
        right = np.array([1.0, 0.0, 0.0])
    else:
        right /= rn
    up = np.cross(right, fwd)
    roll = math.radians(float(pr.get("roll", 0.0) or 0.0))
    if abs(roll) > 1e-6:
        c, s = math.cos(roll), math.sin(roll)
        right, up = c * right + s * up, -s * right + c * up

    vfov = math.radians(float(pr.get("fov") or 40.0))
    aspect = float(pr.get("aspect") or 1.4)
    tan_y = math.tan(vfov * 0.5)
    tan_x = tan_y * aspect
    pp = pr.get("principalPoint") or [0.5, 0.5]
    cx_n, cy_n = float(pp[0]), float(pp[1])

    for u in (0.12, 0.25, 0.38, 0.50, 0.62, 0.75, 0.88):
        for v in (0.35, 0.50, 0.65, 0.78, 0.90):
            nx_c = (u - cx_n) * 2.0
            ny_c = (cy_n - v) * 2.0
            rd = fwd + nx_c * tan_x * right + ny_c * tan_y * up
            rd /= float(np.linalg.norm(rd))
            # 지면 아래로 향하는 광선만 지표 교차 탐색 (최대 260m, 4m 간격)
            if rd[1] >= -0.01:
                continue
            for d in range(8, 264, 4):
                px = cam[0] + rd[0] * d
                py = cam[1] + rd[1] * d
                pz = cam[2] + rd[2] * d
                ix = int(round((px - x_min) / step))
                iz = int(round((pz - z_min) / step))
                if not (0 <= ix < nx and 0 <= iz < nz):
                    break
                if py <= H[iz, ix]:
                    if in_site[iz, ix]:
                        mask[iz, ix] = True
                    break
    return mask


def register_verified_photo_and_camera_checks(
    H, period, yf, yt, XX, ZZ, x_min, z_min, step, presets, tracker, zone_masks, in_site
):
    """시기별 사진 시야 광선 교차 및 카메라 발치 검증을 수행하고 how='모양'(role='verification')으로 기록한다."""
    nz, nx = H.shape

    # (1) 당대(또는 인접 시기) 사진 프리셋 시야 광선 실측 검증 (how='모양', cells_affected_height=0)
    own_presets = []
    near_presets = []
    for pr in presets:
        py = _preset_year(pr)
        if py is None:
            continue
        if yf <= py <= yt:
            own_presets.append(pr)
        elif yt <= 1945 and 1908 <= py <= 1939:
            near_presets.append(pr)
        elif 1946 <= yt <= 1977 and 1946 <= py <= 1977:
            near_presets.append(pr)

    photo_own_mask = np.zeros((nz, nx), dtype=bool)
    for pr in own_presets:
        photo_own_mask |= _cast_frustum_cells(H, pr, x_min, z_min, step, in_site)

    photo_near_mask = np.zeros((nz, nx), dtype=bool)
    for pr in near_presets:
        photo_near_mask |= _cast_frustum_cells(H, pr, x_min, z_min, step, in_site)

    if yt <= 1945:
        sid = "photos_forecourt_knoll_raycast_1908_1939"
        lbl_own = f"viewer/data/photo_presets.json ({yf}~{yt}년 당대 사진 {len(own_presets)}종 프러스텀 광선 지면 교차 대조)"
        lbl_near = "viewer/data/photo_presets.json (1908~1939년 지상 사진 프러스텀 광선 지면 교차 대조 — 앞마당·진입로·둑·언덕 형상 연속 확인)"
    elif yt <= 1977:
        sid = "photos_aerial_and_construction_1946_1977"
        lbl_own = f"viewer/data/photo_presets.json ({yf}~{yt}년 당대 항공·지상 사진 {len(own_presets)}종 프러스텀 광선 지면 교차 대조)"
        lbl_near = "viewer/data/photo_presets.json (1946~1977년 항공·공사기 사진 프러스텀 광선 지면 교차 대조)"
    else:
        sid = "photos_1978_2001_raycast"
        lbl_own = f"viewer/data/photo_presets.json ({yf}~{yt}년 당대 사진 {len(own_presets)}종 7x5 프러스텀 광선 지면 교차 대조)"
        lbl_near = lbl_own

    for zname in ZONES:
        zm = zone_masks[zname]
        if int(np.sum(photo_own_mask & zm)) > 0:
            tracker.record_verification(
                sid, period, "사진", lbl_own, True, photo_own_mask & zm, in_site,
                assumption="당대 사진 프러스텀 7x5 광선 교차로 외형·시선 정합을 검증함(격자 표고 미변경)",
                zones=[zname],
            )
        elif int(np.sum(photo_near_mask & zm)) > 0:
            tracker.record_verification(
                f"{sid}_adj", period, "사진", lbl_near, False, photo_near_mask & zm, in_site,
                assumption="당대 사진 시야가 닿지 않는 구역을 인접 시기 사진 광선 대조로 형상 연속성만 확인함(표고 미변경)",
                zones=[zname],
            )
        else:
            tracker.record_unused(
                period, "사진", zname,
                f"{yf}~{yt}년 및 인접 시기 사진 프리셋(59종) 프러스텀 광선이 「{zname}」 구역 지면에 교차하지 않음",
                W_PHOTOS, set_by="자료",
            )

    # (2) 촬영 위치(카메라 발치 5m 반경 실제 셀만 표시, 전 시기 how='모양'·role='verification')
    cam_zones_hit = {}
    cam_masks = {z: np.zeros((nz, nx), dtype=bool) for z in ZONES}
    for pr in own_presets:
        cx, cy, cz = pr["camPos"]
        g_cam = sample_grid(H, cx, cz, x_min, z_min, step)
        agl = round(cy - g_cam, 2)
        kind = (pr.get("heightBasis") or {}).get("kind", "")
        ix = int(np.clip(round((cx - x_min) / step), 0, nx - 1))
        iz = int(np.clip(round((cz - z_min) / step), 0, nz - 1))
        hit_z = None
        for zname, zm in zone_masks.items():
            if zm[iz, ix]:
                hit_z = zname
                break
        if hit_z is None:
            hit_z = "그 밖의 병원 터"
        foot = ((XX - cx) ** 2 + (ZZ - cz) ** 2) <= (5.5 ** 2)
        if not np.any(foot & zone_masks[hit_z]):
            foot[iz, ix] = True
        cam_masks[hit_z] |= (foot & zone_masks[hit_z])
        cam_zones_hit.setdefault(hit_z, []).append((pr["id"], round(g_cam, 2), agl, kind))

    for zname in ZONES:
        hits = cam_zones_hit.get(zname, [])
        if hits:
            desc = ", ".join(f"{pid}(지면 {g}m, AGL {agl:+.2f}m, {k})" for pid, g, agl, k in hits[:4])
            if len(hits) > 4:
                desc += f" 외 {len(hits) - 4}종"
            added = tracker.record_verification(
                f"cam_verify_{yf}_{yt}_{zname}",
                period,
                "촬영 위치",
                f"viewer/data/photo_presets.json ({desc})",
                True,
                cam_masks[zname],
                in_site,
                assumption="촬영 위치는 지형 높이 생성에 쓰지 않고 카메라 발치 지면고·AGL 검증(모양)에만 사용함",
                zones=[zname],
            )
            if not added:
                # 촬영 위치가 모두 병원 터 밖이어서 구역 안에 발밑 칸이 없는 때: 「쓰지 않음」으로 닫지 않고,
                # 그 구역에서 촬영 위치와 가장 가까운 터 안 칸의 땅으로 발밑 높이를 견준다고 가정해 적는다(GEMINI.md 3절).
                zin = zone_masks[zname] & in_site
                near = np.zeros((nz, nx), dtype=bool)
                far = []
                if np.any(zin):
                    ids = {h[0] for h in hits}
                    for pr in own_presets:
                        if pr["id"] not in ids:
                            continue
                        d2 = np.where(zin, (XX - pr["camPos"][0]) ** 2 + (ZZ - pr["camPos"][2]) ** 2, np.inf)
                        k = np.unravel_index(int(np.argmin(d2)), d2.shape)
                        near[k] = True
                        far.append(f"{pr['id']} {float(np.sqrt(d2[k])):.1f}m")
                added = bool(np.any(near)) and tracker.record_verification(
                    f"cam_verify_{yf}_{yt}_{zname}_nearest",
                    period,
                    "촬영 위치",
                    f"viewer/data/photo_presets.json ({yf}~{yt}년 사진 {len(hits)}종의 촬영 위치가 병원 터 밖 — 가장 가까운 터 안 칸: {', '.join(far)})",
                    True,
                    near,
                    in_site,
                    assumption="가정: 촬영 위치가 병원 터 밖이어서 발밑 높이를 그 구역에서 가장 가까운 터 안 칸의 땅으로 견줌. 촬영 위치는 지형 높이 생성에 쓰지 않음",
                    zones=[zname],
                )
                if not added:
                    tracker.record_unused(
                        period, "촬영 위치", zname,
                        f"{yf}~{yt}년 사진의 촬영 위치({', '.join(h[0] for h in hits)})가 병원 터 밖이고 「{zname}」 구역에 터 안 칸이 없음",
                        W_PHOTOS, set_by="자료",
                    )
        else:
            tracker.record_unused(
                period, "촬영 위치", zname,
                f"{yf}~{yt}년 촬영 사진 프리셋(59종) 중 「{zname}」 구역 내부에서 촬영된 지상 카메라 위치가 없음",
                W_PHOTOS, set_by="자료",
            )
