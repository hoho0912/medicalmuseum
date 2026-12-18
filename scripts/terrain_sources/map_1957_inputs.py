#!/usr/bin/env python3
"""4기(1946~1967) 1957 서울특별시지도 1:12,500 등고선 사면 보간 및 1948~49 암거 4선 배수 검증 모듈."""
import numpy as np
from .grid_solver import blend_poly, densify_poly, gauss2d, poly_blend_weights, sample_grid, triangulate_on_grid


def apply_1957_contours_and_culverts(
    H, period, year_mid, H_now, XX, ZZ, x_min, z_min, step, tracker, maps, in_site, apply_1957=True
):
    """4기(1946~1967) 1957 1:12,500 등고선 사면 보간(보호 구역 제외 최대 가중치 0.78) 및 1948~49 암거 4선 검증."""
    nz, nx = H.shape
    m57 = maps["map_1957_seoul_12500_sheetD"]
    H_before = H.copy()

    raw_contour_pts = []
    if apply_1957:
        pts57 = []
        for c in m57["contours"]:
            elev = float(c["viewer_m"])
            pts57.extend(densify_poly([[p[0], p[1], elev] for p in c["pts"]], spacing=8.0))
            for p in c["pts"]:
                raw_contour_pts.append((float(p[0]), float(p[1]), elev))

        # 핵심 고정 기준점 + 남측 앞마당 배수 골(암거 경로) 기준점을 함께 구속해 1957 5m 등고선 보간이 배수 골에 역경사 둔덕을 만들지 않게 함
        for ax, az in [
            (0, 0), (-39.5, 125.0), (-52.8, 111.2), (128.0, -73.0),
            (-61.0, -166.2), (-70.0, -252.0), (-50.0, 45.0),
            (36.0, -226.0), (81.1, -227.3),
            (-6.0, 82.0), (1.0, 102.0), (8.0, 124.0), (16.0, 148.0), (24.0, 172.0),
        ]:
            pts57.append(np.array([ax, az, sample_grid(H, ax, az, x_min, z_min, step)]))
        for x in np.linspace(-230, 285, 40):
            pts57.append(np.array([x, -405.0, sample_grid(H, x, -405.0, x_min, z_min, step)]))
            pts57.append(np.array([x, 348.0, sample_grid(H, x, 348.0, x_min, z_min, step)]))
        H_57 = gauss2d(triangulate_on_grid(pts57, XX, ZZ, H), sigma=0.75)

        # 정밀 도면·발굴·표고점 핵심부 및 남측 앞마당 좁은 배수 골만 부드러운 코사인 보호 마스크 적용
        W_prot = np.zeros((nz, nx), dtype=float)
        prot_polys = [
            ([[-82.0, -156.0], [58.0, -156.0], [58.0, 94.0], [-82.0, 94.0]], 16.0),
            ([[-64.0, 102.0], [-34.0, 102.0], [-34.0, 134.0], [-64.0, 134.0]], 12.0),
            ([[16.0, -246.0], [86.0, -246.0], [86.0, -206.0], [16.0, -206.0]], 14.0),
            ([[178.0, -362.0], [205.0, -362.0], [205.0, -338.0], [178.0, -338.0]], 12.0),
            ([[-43.0, 208.0], [-15.0, 208.0], [-15.0, 236.0], [-43.0, 236.0]], 10.0),
            ([[-14.0, 66.0], [2.0, 66.0], [32.0, 176.0], [12.0, 176.0]], 10.0),
        ]
        for poly, sk in prot_polys:
            W_prot = np.maximum(W_prot, poly_blend_weights(poly, XX, ZZ, x_min, z_min, step, sk))
        for bx, bz, rad in ((128.0, -73.0, 14.0), (-61.0, -166.2, 16.0), (-70.0, -252.0, 18.0)):
            d_b = np.hypot(XX - bx, ZZ - bz)
            wb = np.where(d_b <= rad, 1.0, np.where(d_b >= rad + 12.0, 0.0, 0.5 + 0.5 * np.cos(np.pi * (d_b - rad) / 12.0)))
            W_prot = np.maximum(W_prot, wb)

        peak_w = 0.78
        w57 = np.where(in_site, peak_w * (1.0 - W_prot), 0.0)
        H[:] = (1.0 - w57) * H + w57 * H_57
        blend_poly(H, [[85.0, -255.0], [160.0, -255.0], [160.0, -195.0], [85.0, -195.0]], H_now, XX, ZZ, x_min, z_min, step, skirt_m=18.0)

        if tracker is not None:
            tracker.record_height(
                "map_1957_seoul_12500_contours",
                period,
                "지형도",
                f"seoulmuseum_1957_seoul_12500_sheetD.jpg (총 {len(raw_contour_pts)}점, 최대 가중치 {peak_w:.2f}) + 1958 약학대학 부지",
                (1946 <= year_mid <= 1967),
                H_before,
                H,
                in_site,
                assumption="" if (1946 <= year_mid <= 1967) else "1957년 1:12,500 지형도 사면 등고선이 1970년대 외곽 개변 전까지 유지됨",
            )
    else:
        blend_poly(H, [[85.0, -255.0], [160.0, -255.0], [160.0, -195.0], [85.0, -195.0]], H_now, XX, ZZ, x_min, z_min, step, skirt_m=18.0)

    if tracker is not None:
        culv_mask = np.zeros((nz, nx), dtype=bool)
        for vec in m57["culvert_drainage_checks_1948_49"]["vectors"]:
            fx, fz = vec["from_xz"]
            tx, tz = vec["to_xz"]
            for t in np.linspace(0.0, 1.0, 25):
                px, pz = fx + t * (tx - fx), fz + t * (tz - fz)
                ix = int(np.clip(round((px - x_min) / step), 0, nx - 1))
                iz = int(np.clip(round((pz - z_min) / step), 0, nz - 1))
                culv_mask[iz, ix] = True
        tracker.record_verification(
            "culverts_1948_49_drainage_check",
            period,
            "도면",
            "1948~49 암거도(nak_0000022599·37892·39370) 4선 하향 배수 검증 (최종 격자 실측값으로 갱신 예정)",
            (1946 <= year_mid <= 1967),
            culv_mask,
            in_site,
            assumption="1948~49 암거 4선 시점→종점 하향 구배 검증 전용(격자 표고 미변경)",
        )
