#!/usr/bin/env python3
"""0~7기 배경지도 선정·해상도·정합 공식 기준 상수 및 검증 모듈.

기준 문서: 배경지도_선정해상도_기준.md
"""

import hashlib
import json
import math
import os
import re
import struct

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 캔버스 및 핵심 구역(미터 단위, 대한의원 중심 원점)
ORIGIN_LON = 126.99896374999999
ORIGIN_LAT = 37.57843846666667
CANVAS_BOUNDS_M = {"xMin": -480.0, "xMax": 1120.0, "zMin": -440.0, "zMax": 440.0}
CORE_BOUNDS_M = {"xMin": -240.0, "xMax": 420.0, "zMin": -260.0, "zMax": 260.0}
CANVAS_W_M = 1600.0
CANVAS_D_M = 880.0

# 해상도·확대·용량·정합 오차 기준 상수
HIGH_SIZE_PX = (6400, 3520)
HIGH_PX_PER_M = 4.0
HIGH_MAX_BYTES = 6_000_000

STD_SIZE_PX = (3200, 1760)
STD_PX_PER_M = 2.0
STD_MAX_BYTES = 2_000_000
ORTHO_MAX_BYTES = 2_000_000

MIN_NATIVE_PX_PER_M = 1.0
# 원도 밀도 등급 경계(T1 이상, T2 이상, T3는 MIN_NATIVE_PX_PER_M 이상)와 High 출력을 고르는 원도 밀도 하한
TIER_T1_MIN_PX_PER_M = 4.0
TIER_T2_MIN_PX_PER_M = 2.0
HIGH_OUTPUT_MIN_NATIVE_PX_PER_M = 3.0
# JPEG 품질 범위(옛 기준 문서 3절 표에서 옮김, 2026-12-17)
JPEG_QUALITY_RANGE = {"High": (90, 92), "Standard": (88, 90)}
JPEG_QUALITY_EXCEPTIONS = {"2020_ortho": 80}
MAX_UPSCALE_RATIO = 2.0
MAX_CHECKPOINT_RMS_A_M = 2.0
MAX_INTERIOR_LOO_RMS_A_M = 3.0
MAX_CHECKPOINT_RMS_B_M = 5.0
MAX_INTERIOR_LOO_RMS_B_M = 10.0
MAX_CHECKPOINT_RMS_1906_M = 6.0
MAX_INTERIOR_LOO_RMS_1906_M = 10.0
# 하위 호환 별칭 (B급 상한)
MAX_CHECKPOINT_RMS_M = MAX_CHECKPOINT_RMS_B_M
MAX_INTERIOR_LOO_RMS_M = MAX_INTERIOR_LOO_RMS_B_M
MIN_FULL_COVERAGE_PCT = 90.0
MIN_CORE_COVERAGE_PCT = 100.0
# 원칙 3: 바깥 바탕 이름에 이 낱말이 들면 그 시기 지형도가 아니다
OUTER_BACKDROP_FORBIDDEN_TOKENS = ("hillshade", "neutral", "ortho", "aerial", "osm", "present", "2023")

PARTIAL_COVERAGE_EXEMPT_LAYERS = frozenset({
    "1906_madeungsan",
    "1908_blueprint",
    "1908_changgyeong",
    "1913_cadastral",
    "1916_site",
})

NON_HOSPITAL_POINT_EXCLUSIONS = (
    "중앙시험소",
    "공업전습소",
    "경성의전",
    "경성의학전문학교",
    "의과대학",
    "예술가의 집",
)
HOSPITAL_POINT_KEYWORDS = (
    "대한의원",
    "본관 좌",
    "본관 우",
    "날개채",
    "병실",
    "병동",
    "병사",
    "외래",
    "약국",
    "취사장",
    "간호부",
    "수술실",
    "해부실",
    "격리",
)


def is_hospital_point_label(label):
    """검증점·기준점 라벨이 병원 구역(대한의원·총독부의원·부속병원) 건물 점인지 판별한다."""
    if not isinstance(label, str) or not label.strip():
        return False
    s = label.strip()
    if any(ex in s for ex in NON_HOSPITAL_POINT_EXCLUSIONS):
        return False
    return any(kw in s for kw in HOSPITAL_POINT_KEYWORDS)

# 0~7기 시대별 고유 기본 배경지도(중복 없는 8종)
EXPECTED_ERA_DEFAULT_MAP = {
    0: "1906_madeungsan",
    1: "1908_blueprint",
    2: "1913_cadastral",
    3: "1937_topo",
    4: "1951_ams_l952",
    5: "1970_ams_l952",
    6: "1989_era6_map",
    7: "present_osm",
}

# 세부 시점마다 까는 기본 지도 (2026-12-22 사용자 말씀: 2기 1910～16은 1913_cadastral, 그 뒤는 1922_topo)
EXPECTED_SUB_ERA_DEFAULT_MAP = {2: {1923: "1922_topo", 1925: "1922_topo"}}

# 17종 배경지도 확정 목록 (시대순)
ORDERED_MAP_LAYERS = (
    "1906_madeungsan",
    "1908_blueprint",
    "1908_changgyeong",
    "1913_cadastral",
    "1916_site",
    "1922_topo",
    "1937_topo",
    "1936_parcel",
    "1946_ams",
    "1951_ams_l952",
    "1968_seoul",
    "1970_ams_l952",
    "1989_era6_map",
    "1989_ortho",
    "1996_ortho",
    "present_osm",
    "2020_ortho",
)

# 15종 지도별 공식 기준 명세
MAP_LAYER_STANDARDS = {
    "1906_madeungsan": {
        "fileName": "map_1906_madeungsan.jpg",
        "titleKo": "1906 마등산실형도 (장서각 RD04549)",
        "assignedEra": 0,
        "eraRole": "primary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "High",
        "outputSizePx": [6400, 3520],
        "outputPxPerM": 4.0,
        "maxFileBytes": HIGH_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "A",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_1906_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_1906_M,
        "hasHospitalDrawn": False,
        "outerBackdrop": "1903_keijo_10k_polynomial2_outer",
        "embeddedContours": 0,
        "defaultCoveragePct": (8.48, 34.78),
        "coverageFromBuilder": True,
        "defaultNativePxPerM": 3.9739,
        "scaleLabel": "1:1,200",
        "roadKey": "era0",
    },
    "1908_blueprint": {
        "fileName": "map_1908_blueprint.jpg",
        "titleKo": "1908 대한의원 배치도 원도 (국가기록원 제19호 · 서측 창경궁 장서각 RD04548 결합)",
        "assignedEra": 1,
        "eraRole": "primary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "High",
        "outputSizePx": [6400, 3520],
        "outputPxPerM": 4.0,
        "maxFileBytes": HIGH_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "A",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_A_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_A_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "1907_keijo_10k_affine_outer",
        "embeddedContours": 0,
        "defaultCoveragePct": (15.11, 15.33),
        "coverageFromBuilder": True,
        "defaultNativePxPerM": 7.8861,
        "scaleLabel": "1:300 (서측 창경궁 1:2,000 RD04548 결합)",
        "roadKey": "era1",
    },
    "1908_changgyeong": {
        "fileName": "map_1908_changgyeong.jpg",
        "titleKo": "1908 창경궁급비원평면도 (장서각 RD04548 · 0·1기 비교 · 1908.4 창경원 표기)",
        "assignedEra": 1,
        "eraRole": "secondary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": STD_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "B",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_B_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_B_M,
        "hasHospitalDrawn": False,
        "outerBackdrop": "1907_keijo_10k_affine_outer",
        "embeddedContours": 0,
        "defaultCoveragePct": (13.26, 7.73),
        "coverageFromBuilder": True,
        "defaultNativePxPerM": 2.19,
        "scaleLabel": "1:2,000 (隆熙二年四月 測量 · 1908.4 창경원 표기)",
        "roadKey": "map1908cg",
    },
    "1913_cadastral": {
        "fileName": "map_1913_cadastral.jpg",
        "titleKo": "1913 연건·원남·동숭 지적원도 12도엽",
        "assignedEra": 2,
        "eraRole": "primary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "High",
        "outputSizePx": [6400, 3520],
        "outputPxPerM": 4.0,
        "maxFileBytes": HIGH_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "A",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_A_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_A_M,
        "hasHospitalDrawn": False,
        "outerBackdrop": "map_1922_topo_outer",
        "embeddedContours": 0,
        "defaultCoveragePct": (26.22, 74.0),
        "coverageFromBuilder": True,
        "defaultNativePxPerM": 16.3,
        "scaleLabel": "1:600",
        "roadKey": "map1913",
    },
    "1916_site": {
        "fileName": "map_1916_site.jpg",
        "titleKo": "1916 총독부의원 부지평면도",
        "assignedEra": 2,
        "eraRole": "secondary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": STD_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "A",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_A_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_A_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "map_1922_topo_outer",
        "embeddedContours": 0,
        "defaultCoveragePct": (26.83, 80.64),
        "coverageFromBuilder": True,
        "defaultNativePxPerM": 1.381,
        "scaleLabel": "1:1,200",
        "roadKey": "era2",
    },
    "1922_topo": {
        "fileName": "map_1922_topo.jpg",
        "titleKo": "1922 조선총독부 경성도",
        "assignedEra": 2,
        "eraRole": "sub_primary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": STD_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "B",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_B_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_B_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 1.1289,
        "scaleLabel": "1:10,000",
        "roadKey": "map1922",
    },
    "1937_topo": {
        "fileName": "map_1937_topo.jpg",
        "titleKo": "1937 조선총독부 1:10,000 경성지형도 (스탠퍼드 외방도 其三·其一)",
        "assignedEra": 3,
        "eraRole": "primary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": STD_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "B",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_B_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_B_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 1.5202,
        "scaleLabel": "1:10,000 (1937 제4회 수정 측도 · 1942 발행 · 京城其三·其一 2도엽 접합)",
        "roadKey": "era3",
    },
    "1936_parcel": {
        "fileName": "map_1936_parcel.jpg",
        "titleKo": "1936 대경성정도 제5호 (3기 비교 · 지번도)",
        "assignedEra": 3,
        "eraRole": "secondary",
        "status": "fallback",
        "fallbackReason": (
            "3기 비교 레이어로 보존(2026-12-21 사용자 승인, 3기 기본 지도는 1937_topo로 교체): "
            "병원·길 겹침을 살린 커밋 37e40ce 판 + 홍화문·함춘문 부분 조각 유지. "
            "지번 없는 대형 공지 著名建物 약식 편위·덮는 범위·내부 오차 기준 미달(수치는 실측표)"
        ),
        "outputTier": "High",
        "outputSizePx": [6400, 3520],
        "outputPxPerM": 4.0,
        "maxFileBytes": HIGH_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "B",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_B_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_B_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "1927_daehakro_7500_similarity_outer_6400x3520",
        "embeddedContours": 0,
        "defaultCoveragePct": (69.38, 99.9),
        "defaultNativePxPerM": 3.1434,
        "scaleLabel": "1:6,000",
        "roadKey": "map1936",
    },
    "1946_ams": {
        "fileName": "map_1946_ams.jpg",
        "titleKo": "1946 미 육군지도국 AMS L951 (프린스턴판)",
        "assignedEra": 4,
        "eraRole": "secondary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": STD_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "B",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_B_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_B_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 1.2706,
        "scaleLabel": "1:12,500",
        "roadKey": "map1946",
    },
    "1951_ams_l952": {
        "fileName": "map_1951_ams_l952.jpg",
        "titleKo": "1951 미 육군지도국 AMS L952 서울북부도 (프린스턴판)",
        "assignedEra": 4,
        "eraRole": "primary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": STD_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "B",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_B_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_B_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 1.2486,
        "scaleLabel": "1:12,500",
        "roadKey": "map1951",
    },
    "1968_seoul": {
        "fileName": "map_1968_seoul.jpg",
        "titleKo": "1968 최신서울특별시가도",
        "assignedEra": 5,
        "eraRole": "secondary",
        "status": "fallback",
        "fallbackReason": (
            "원도 연건동 밀도 0.573 px/m < 1.0 px/m (upscaleRatio=3.49 > 2.0); "
            "1968년 상업 시가도의 대학로·대학천 폭 과장으로 구 경성의전 본교사 블록이 서측 편위되어 "
            "checkPointRmsM 5.75 m (개선 전 7.79 m -> 5.75 m, interiorLooRmsM 12.79 m -> 9.88 m); "
            "5기(1968-1977) 외부 1차 고해상도 지도 미확보(국토정보플랫폼 로그인 차단·서울시 1978 연건동 빈 화면·LOC Cloudflare 차단)"
        ),
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": STD_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "B",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_B_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_B_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 0.5726,
        "scaleLabel": "1:9,000",
        "roadKey": "map1968",
    },
    "1970_ams_l952": {
        "fileName": "map_1970_ams_l952.jpg",
        "titleKo": "1970년대 미군 서울 시가도(AMS L952, 1:20,000)",
        "assignedEra": 5,
        "eraRole": "primary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": STD_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "B",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_B_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_B_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 2.0,
        "scaleLabel": "1:20,000",
        "roadKey": "map1970",
    },
    "1989_era6_map": {
        "fileName": "map_1989_era6_map.jpg",
        "titleKo": "1989–1996 기준 6기 전용 디지털 지도",
        "assignedEra": 6,
        "eraRole": "primary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "High",
        "outputSizePx": [6400, 3520],
        "outputPxPerM": 4.0,
        "maxFileBytes": HIGH_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "A",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_A_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_A_M,
        "hasHospitalDrawn": False,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 4.0,
        "scaleLabel": "벡터 직접 렌더링 (1990 지형·6기 건물·도로)",
        "roadKey": "era6",
    },
    "1989_ortho": {
        "fileName": "map_1989_ortho.jpg",
        "titleKo": "1989 서울시 항공 정사영상",
        "assignedEra": 6,
        "eraRole": "secondary_ortho",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": ORTHO_MAX_BYTES,
        "isOrtho": True,
        "accuracyGrade": "A",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_A_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_A_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 2.113,
        "scaleLabel": "0.47 m/px (L18 실측 2.113 px/m · WMS 0.40 m/px · EPSG:5179)",
        "roadKey": "ortho1989",
    },
    "1996_ortho": {
        "fileName": "map_1996_ortho.jpg",
        "titleKo": "1996 서울시 항공 정사영상",
        "assignedEra": 6,
        "eraRole": "secondary_ortho",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": ORTHO_MAX_BYTES,
        "isOrtho": True,
        "accuracyGrade": "A",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_A_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_A_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 2.113,
        "scaleLabel": "0.47 m/px (TOC L18 · WMS 0.40 m/px · EPSG:5179)",
        "roadKey": "ortho1996",
    },
    "present_osm": {
        "fileName": "map_present_osm.jpg",
        "titleKo": "2023 현대 디지털 지도 (NGII 1:5,000 + OSM)",
        "assignedEra": 7,
        "eraRole": "primary",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "High",
        "outputSizePx": [6400, 3520],
        "outputPxPerM": 4.0,
        "maxFileBytes": HIGH_MAX_BYTES,
        "isOrtho": False,
        "accuracyGrade": "A",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_A_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_A_M,
        "hasHospitalDrawn": False,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 4.0,
        "scaleLabel": "벡터 직접 렌더링 (2023 지형·7기 건물·OSM)",
        "roadKey": "modern",
    },
    "2020_ortho": {
        "fileName": "map_2020_ortho.jpg",
        "titleKo": "2020 서울시 항공 정사영상",
        "assignedEra": 7,
        "eraRole": "secondary_ortho",
        "status": "verified",
        "fallbackReason": None,
        "outputTier": "Standard",
        "outputSizePx": [3200, 1760],
        "outputPxPerM": 2.0,
        "maxFileBytes": ORTHO_MAX_BYTES,
        "isOrtho": True,
        "accuracyGrade": "A",
        "maxCheckPointRmsM": MAX_CHECKPOINT_RMS_A_M,
        "maxInteriorLooRmsM": MAX_INTERIOR_LOO_RMS_A_M,
        "hasHospitalDrawn": True,
        "outerBackdrop": "none_full_coverage",
        "embeddedContours": 0,
        "defaultCoveragePct": (100.0, 100.0),
        "defaultNativePxPerM": 4.226,
        "scaleLabel": "0.24 m/px (L19 실측 4.226 px/m · 수집 4.000 px/m · EPSG:5179)",
        "roadKey": "ortho2020",
    },
}

# 옛 지도의 정합 오차 한도는 그 지도가 만들어진 시기의 규정에서 온다(정합 실무기준 8절, 2026-12-27 사용자 말씀).
# 값은 그 시기 지도 규정(그려진 지물의 위치 정확도)의 지도 위 길이에 축척을 곱한 땅 위 거리(m)다.
# basis: own = 그 지도의 규정, borrowed = 같은 시기·같은 계열·바탕 지도의 규정, nearest = 가장 가까운 시기의 규정.
# 내부 LOO 한도는 고치기 전 등급의 배수(내부 LOO 한도 ÷ 검증점 한도)를 그대로 곱한다.
# 그 시기 규정 값은 축척을 감안해 여유를 두는 데만 쓴다. 등급 한도보다 클 때만 한도를 넓히고,
# 작을 때는 등급 한도를 그대로 둔다(이미 맞춘 지도를 다시 맞추게 하지 않는다 — 2026-12-27 사용자 말씀).
PERIOD_RULE_LIMITS_M = {
    "1946_ams": {"kind": "지도 규정", "limitM": 10.6, "basis": "own", "rule": "미국 National Map Accuracy Standards(1947 판) 1/30 inch × 12,500"},
    "1951_ams_l952": {"kind": "지도 규정", "limitM": 10.6, "basis": "own", "rule": "같은 기준 1/30 inch × 12,500"},
    "1970_ams_l952": {"kind": "지도 규정", "limitM": 10.2, "basis": "own", "rule": "같은 기준 1/50 inch × 20,000"},
    "1968_seoul": {"kind": "지도 규정", "limitM": 4.5, "basis": "own", "rule": "공공측량의작업규정에관한기준(1963) 지물 ±0.5 mm × 9,000"},
}
for _k, _v in PERIOD_RULE_LIMITS_M.items():
    _std = MAP_LAYER_STANDARDS[_k]
    _ratio = float(_std["maxInteriorLooRmsM"]) / float(_std["maxCheckPointRmsM"])
    _std["periodRuleLimitM"] = float(_v["limitM"])
    _std["periodRuleKind"] = _v["kind"]
    # 측량 규정(기준점·도선·도면 접합의 허용치)은 측량할 때의 값이고 그려진 지도의 정확도가 아니어서 한도로 쓰지 않는다.
    # 한도를 넓히는 데 쓰는 것은 지도 규정(그려진 지물의 위치 정확도를 정한 것)뿐이다(2026-12-27 사용자 말씀).
    if _v["kind"] == "지도 규정" and float(_v["limitM"]) > float(_std["maxCheckPointRmsM"]):
        _std["maxCheckPointRmsM"] = float(_v["limitM"])
        _std["maxInteriorLooRmsM"] = round(float(_v["limitM"]) * _ratio, 2)
    _std["limitBasis"] = _v["basis"]
    _std["limitRule"] = _v["rule"]

# 기준 건물(앵커) 표 — 좌표는 3D 특징점 사전(viewer/data/landmarks_3d.json)의 점에서만 읽는다.
# 여기에는 사전의 점 id만 적고 좌표를 따로 적지 않는다. 점이 여럿이면 가로·세로 평균을 쓴다.
# 사전에 없는 앵커가 필요하면 새 목록을 만들지 않고 사전에 점을 더한다(기준 문서 원칙 7).
# 시대(eras)와 평면(plan)은 buildingId로 viewer/data/buildings.json에서 읽는다.
LANDMARKS_FILE = os.path.join(BASE_DIR, "viewer", "data", "landmarks_3d.json")
MAP_ANCHORS = (
    {"key": "honghwamun", "buildingId": "w380863258", "nameKo": "홍화문",
     "landmarkIds": ("honghwamun_center",)},
    {"key": "daehan_main", "buildingId": "daehan_main", "nameKo": "대한의원 본관",
     "landmarkIds": ("daehan_main_origin",)},
    # 영희전 쪽 앵커는 정전의 4각 기단이다(건물은 없어졌어도 기단은 그 자리에 남는다). 함춘문(영희전 신문)은 앵커가 아니다(2026-12-25).
    {"key": "yonghuijeon_main", "buildingId": "yonghuijeon_main", "nameKo": "영희전 정전 기단",
     "landmarkIds": ("yhj_main_NE_base", "yhj_main_SE_base", "yhj_main_SW_base", "yhj_main_NW_base")},
    {"key": "seoninmun", "buildingId": "w613371838", "nameKo": "창경궁 선인문",
     "landmarkIds": ("seoninmun_center",)},
    {"key": "wolgeunmun", "buildingId": "w613392455", "nameKo": "월근문",
     "landmarkIds": ("wolgeunmun_center",)},
    {"key": "honghwamun_ne", "buildingId": "w788189948", "nameKo": "창경궁 홍화문 북동각",
     "landmarkIds": ("changgyeong_w788189948_center",)},
    {"key": "myeongjeongjeon", "buildingId": "w380863260", "nameKo": "창경궁 명정전",
     "landmarkIds": ("myeongjeongjeon_center",)},
    {"key": "gongup_main", "buildingId": "w776794476", "nameKo": "구 공업전습소 본관",
     "landmarkIds": ("gongup_main_center",)},
)

# 원도 내부 국소 상대 편위 또는 결합 원도 축척 차이에 따른 명시적 앵커 거리 한도 예외 (기준 문서 원칙 7)
# 키: (지도키, 앵커키) -> {"limitM": float, "reason": str}
ANCHOR_OFFSET_LIMIT_OVERRIDES = {
    # 함춘문이 앵커이던 때의 한도 예외(기록으로만 둠 — 2026-12-25에 영희전 쪽 앵커가 정전 기단으로 바뀌어 쓰이지 않음. 새 앵커에 예외는 두지 않음):
    # ("1937_topo", "hamchunmun"): {
    #     "limitM": 7.5,
    #     "reason": "1937 제4회 수정 측도 원판 자체에서 영희전 정전↔함춘문 간격이 실측(47.1m) 대비 약 58m(+11m)로 과장 인쇄된 국소 상대 편위 예외(2026-12-21 사용자 승인)",
    # },
    ("1908_blueprint", "honghwamun"): {
        "limitM": 5.0,
        "reason": "1기 1908_blueprint 서측 창경궁 구역에 결합된 장서각 RD04548(1:2,000)은 B급 한도(5.0m) 적용(2026-12-21 사용자 승인)",
    },
    ("1908_blueprint", "seoninmun"): {
        "limitM": 5.0,
        "reason": "1기 1908_blueprint 서측 창경궁 구역에 결합된 장서각 RD04548(1:2,000)은 B급 한도(5.0m) 적용(2026-12-21 사용자 승인)",
    },
    ("1908_blueprint", "wolgeunmun"): {
        "limitM": 5.0,
        "reason": "1기 1908_blueprint 서측 창경궁 구역에 결합된 장서각 RD04548(1:2,000)은 B급 한도(5.0m) 적용(2026-12-21 사용자 승인)",
    },
    ("1908_blueprint", "honghwamun_ne"): {
        "limitM": 5.0,
        "reason": "1기 1908_blueprint 서측 창경궁 구역에 결합된 장서각 RD04548(1:2,000)은 B급 한도(5.0m) 적용(2026-12-21 사용자 승인)",
    },
    ("1908_blueprint", "myeongjeongjeon"): {
        "limitM": 5.0,
        "reason": "1기 1908_blueprint 서측 창경궁 구역에 결합된 장서각 RD04548(1:2,000)은 B급 한도(5.0m) 적용(2026-12-21 사용자 승인)",
    },
    # 구 공업전습소 본관(gongup_main)은 좌표를 실제 건물로 바로잡은 뒤 늘렸던 한도 7개를 원래 값으로 되돌림(2026-12-23 사용자 말씀). 1989 정사영상만 지붕 기복 변위로 남김
    # 2026-12-21 신규 앵커 2종(myeongjeongjeon, gongup_main) 전 시대 추가 시 기존 미수정 2·4·5기 지도에서 실측된 기존 정합 편위 기준선(별도 재정합 전 보존)
    ("1922_topo", "myeongjeongjeon"): {"limitM": 7.5, "reason": "기존 미수정 2기 1922_topo 서측 조각 실측 편위 기준선(7.1m, 향후 재정합 후보)"},
    ("1913_cadastral", "myeongjeongjeon"): {"limitM": 7.5, "reason": "바깥 1922_topo 공유 구역 실측 편위 기준선(7.1m)"},
    ("1916_site", "myeongjeongjeon"): {"limitM": 7.5, "reason": "바깥 1922_topo 공유 구역 실측 편위 기준선(7.1m)"},
    ("outer:map_1922_topo_outer", "myeongjeongjeon"): {"limitM": 7.5, "reason": "바깥 1922_topo 실측 편위 기준선(7.1m)"},
    ("1946_ams", "myeongjeongjeon"): {"limitM": 7.5, "reason": "기존 미수정 4기 비교 1946_ams 실측 편위 기준선(6.8m, 검은 격자선 중첩)"},
    ("1968_seoul", "myeongjeongjeon"): {"limitM": 20.0, "reason": "기존 미수정 5기 fallback 1968_seoul 창경원 약식 편위 기준선(19.3m)"},
    ("1970_ams_l952", "myeongjeongjeon"): {"limitM": 14.0, "reason": "기존 미수정 5기 1970_ams_l952 1:20,000 서편위 기준선(13.4m)"},
    ("1989_ortho", "gongup_main"): {"limitM": 2.5, "reason": "1989 정사영상 구 공업전습소 본관 지붕 기복 변위 기준선(2.04m)"},
}

# 바깥 지형도(바깥 바탕 이름 -> 바깥 그림 파일 경로)
OUTER_BACKDROP_FILES = {
    "1903_keijo_10k_polynomial2_outer": "viewer/data/outer_maps/outer_1903_keijo_6400.jpg",
    "1907_keijo_10k_affine_outer": "viewer/data/outer_maps/outer_1907_keijo_6400.jpg",
    "map_1922_topo_outer": "viewer/assets/maps/map_1922_topo.jpg",
    "1927_daehakro_7500_similarity_outer_6400x3520": "viewer/data/outer_maps/outer_1927_6400.jpg",
}

ANCHOR_ON_VALUES = ("원도", "바깥 지형도")
ANCHOR_STATUS_VALUES = ("맞음", "어긋남", "지도에 없음")
ANCHOR_ABSENT_KINDS = ("시대에 없음", "그려지지 않음")
ANCHOR_MEASURABLE_READ_KINDS = ("건물·문 기호", "모서리·접속부")
ANCHOR_REFERENCE_READ_KINDS = ("글자", "선 위의 점")
ANCHOR_READ_KINDS = ANCHOR_MEASURABLE_READ_KINDS + ANCHOR_REFERENCE_READ_KINDS


def outer_backdrop_key(outer_name):
    return f"outer:{outer_name}"


def parse_outer_backdrop_key(record_key):
    if isinstance(record_key, str) and record_key.startswith("outer:"):
        return record_key[len("outer:"):]
    return None


def outer_backdrop_era(outer_name):
    """바깥 바탕을 사용하는 지도 가운데 가장 이른 시대를 돌려준다."""
    eras = [
        int(std["assignedEra"])
        for std in MAP_LAYER_STANDARDS.values()
        if std.get("outerBackdrop") == outer_name
    ]
    return min(eras) if eras else 0


def load_landmark_points(landmarks_file=None):
    """3D 특징점 사전의 점을 {점 id: (X, Z)}로 돌려준다. 같은 id가 두 번 나오면 ValueError."""
    lm_path = landmarks_file or LANDMARKS_FILE
    with open(lm_path, "r", encoding="utf-8") as f:
        doc = json.load(f)
    pts = {}
    for grp in doc.get("groups") or []:
        for pid, pt in (grp.get("points") or {}).items():
            if pid in pts:
                raise ValueError(f"landmarks_3d.json에 같은 점 id가 두 번 있음: {pid}")
            pos = pt.get("pos") or []
            pts[pid] = (float(pos[0]), float(pos[2]))
    return pts


def load_map_anchors(buildings_file=None, landmarks_file=None):
    """MAP_ANCHORS의 앵커마다 좌표(center)는 3D 특징점 사전의 점에서, 시대(eras)·평면(plan)은 buildings.json에서 읽는다.

    사전에 없는 점 id를 가리키는 앵커는 center를 None으로, missingLandmarkIds에 그 id를 넣어 돌려준다
    (검사가 anchor_landmark_missing으로 잡는다)."""
    b_path = buildings_file or os.path.join(BASE_DIR, "viewer", "data", "buildings.json")
    with open(b_path, "r", encoding="utf-8") as f:
        buildings = json.load(f)
    by_id = {b["id"]: b for b in buildings if isinstance(b, dict) and "id" in b}
    lm_pts = load_landmark_points(landmarks_file)
    out = []
    for item in MAP_ANCHORS:
        bid = item["buildingId"]
        if bid not in by_id:
            raise KeyError(f"buildings.json에 앵커 건물 id가 없음: {bid}")
        b = by_id[bid]
        ids = tuple(item.get("landmarkIds") or ())
        missing = [i for i in ids if i not in lm_pts]
        if not ids:
            missing = ["(landmarkIds 비어 있음)"]
        center = None
        if not missing:
            xs = [lm_pts[i][0] for i in ids]
            zs = [lm_pts[i][1] for i in ids]
            center = [sum(xs) / len(xs), sum(zs) / len(zs)]
        out.append({
            "key": item["key"],
            "buildingId": bid,
            "nameKo": item["nameKo"],
            "landmarkIds": list(ids),
            "missingLandmarkIds": missing,
            "center": center,
            "eras": [int(e) for e in (b.get("eras") or [])],
            "plan": b.get("plan") or [],
        })
    return out


def tex_px_to_world(u, v, img_w, img_h):
    """지도 텍스처 화소 (u, v)를 월드 좌표 (X, Z) 미터로 바꾼다."""
    x = (float(u) / float(img_w)) * CANVAS_W_M + CANVAS_BOUNDS_M["xMin"]
    z = (float(v) / float(img_h)) * CANVAS_D_M + CANVAS_BOUNDS_M["zMin"]
    return (x, z)


def world_to_tex_px(x, z, img_w, img_h):
    """월드 좌표 (X, Z) 미터를 지도 텍스처 화소 (u, v)로 바꾼다."""
    u = ((float(x) - CANVAS_BOUNDS_M["xMin"]) / CANVAS_W_M) * float(img_w)
    v = ((float(z) - CANVAS_BOUNDS_M["zMin"]) / CANVAS_D_M) * float(img_h)
    return (u, v)


def anchor_limit_m(layer_key, on, anchor_key=None):
    """지도 키(또는 outer:<바깥 바탕>)와 표시 위치('원도' / '바깥 지형도')에 따른 앵커 거리 한도(m)를 돌려준다."""
    if anchor_key is not None and (layer_key, anchor_key) in ANCHOR_OFFSET_LIMIT_OVERRIDES:
        return float(ANCHOR_OFFSET_LIMIT_OVERRIDES[(layer_key, anchor_key)]["limitM"])
    if parse_outer_backdrop_key(layer_key) is not None or on == "바깥 지형도":
        return float(MAX_CHECKPOINT_RMS_B_M)
    if on == "원도":
        return float(MAP_LAYER_STANDARDS[layer_key]["maxCheckPointRmsM"])
    raise ValueError(f"알 수 없는 on 값: {on}")


def compute_anchor_offset_m(tex_px, img_size, world_center):
    """텍스처 화소와 앵커 좌표(3D 특징점 사전의 점) 사이의 거리(m)를 계산한다."""
    wx, wz = tex_px_to_world(tex_px[0], tex_px[1], img_size[0], img_size[1])
    dx = wx - float(world_center[0])
    dz = wz - float(world_center[1])
    dist = math.hypot(dx, dz)
    return {
        "worldPos": [round(wx, 3), round(wz, 3)],
        "dxM": round(dx, 3),
        "dzM": round(dz, 3),
        "offsetM": round(dist, 3),
        "rawOffsetM": dist,
    }


def classify_resolution_tier(native_px_per_m):
    if native_px_per_m is None or not isinstance(native_px_per_m, (int, float)):
        return "BELOW_MIN"
    val = float(native_px_per_m)
    if val >= TIER_T1_MIN_PX_PER_M:
        return "T1"
    if val >= TIER_T2_MIN_PX_PER_M:
        return "T2"
    if val >= MIN_NATIVE_PX_PER_M:
        return "T3"
    return "BELOW_MIN"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_jpeg_size(path):
    """JPEG SOF 마커에서 (width, height)를 직접 읽는다."""
    with open(path, "rb") as f:
        sig = f.read(2)
        if sig != b"\xff\xd8":
            return None
        while True:
            b = f.read(1)
            if not b:
                return None
            while b != b"\xff":
                b = f.read(1)
                if not b:
                    return None
            while b == b"\xff":
                b = f.read(1)
                if not b:
                    return None
            marker = b[0]
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            seg_len_raw = f.read(2)
            if len(seg_len_raw) < 2:
                return None
            seg_len = struct.unpack(">H", seg_len_raw)[0]
            if seg_len < 2:
                return None
            # SOF0..SOF3, SOF5..SOF7, SOF9..SOF11, SOF13..SOF15
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                data = f.read(5)
                if len(data) < 5:
                    return None
                height, width = struct.unpack(">HH", data[1:5])
                return (width, height)
            f.seek(seg_len - 2, os.SEEK_CUR)


def _extract_js_object_body(src, const_name):
    m = re.search(rf"\b(?:const|let|var)\s+{re.escape(const_name)}\s*=\s*\{{", src)
    if not m:
        return None
    start = m.end()
    depth = 1
    i = start
    in_str = None
    in_line_comment = False
    in_block_comment = False
    n = len(src)
    while i < n and depth > 0:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch in ("'", '"', "`"):
            in_str = ch
            i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[start:i]
        i += 1
    return None


def _strip_js_comments(body):
    out = []
    i = 0
    n = len(body)
    in_str = None
    while i < n:
        ch = body[i]
        nxt = body[i + 1] if i + 1 < n else ""
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(body[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ("'", '"'):
            in_str = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "/":
            while i < n and body[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (body[i] == "*" and body[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _parse_js_flat_map(body):
    if body is None:
        return None
    clean = _strip_js_comments(body)
    pairs = {}
    pat = re.compile(r"""(?:['"]([^'"]+)['"]|(\b[A-Za-z0-9_]+))\s*:\s*['"]([^'"]*)['"]""")
    for m in pat.finditer(clean):
        key = m.group(1) if m.group(1) is not None else m.group(2)
        val = m.group(3)
        pairs[key] = val
    return pairs


def parse_app_js_map_tables(app_js_path):
    with open(app_js_path, "r", encoding="utf-8") as f:
        src = f.read()
    era_raw = _parse_js_flat_map(_extract_js_object_body(src, "ERA_DEFAULT_MAP"))
    era_map = None
    if era_raw is not None:
        era_map = {}
        for k, v in era_raw.items():
            try:
                era_map[int(k)] = v
            except ValueError:
                era_map[k] = v
    map_urls = _parse_js_flat_map(_extract_js_object_body(src, "MAP_URLS"))
    road_key_by_map = _parse_js_flat_map(_extract_js_object_body(src, "ROAD_KEY_BY_MAP"))
    return {
        "ERA_DEFAULT_MAP": era_map,
        "MAP_URLS": map_urls,
        "ROAD_KEY_BY_MAP": road_key_by_map,
    }


def _validate_anchor_record(
    record_key,
    img_path,
    fallback_size,
    era,
    ac_layers,
    ac_path,
    anchor_defs,
    add_issue,
    actual_sha=None,
    actual_size=None,
):
    is_outer = parse_outer_backdrop_key(record_key) is not None
    if ac_layers is None:
        add_issue(record_key, "anchor_check_missing", f"앵커 판정 기록 파일 없음 또는 형식 오류: {ac_path}")
        return
    arec = ac_layers.get(record_key)
    if not isinstance(arec, dict):
        add_issue(record_key, "anchor_check_missing", f"앵커 판정 기록 없음: {record_key}")
        return

    cur_map_sha = actual_sha
    cur_size = actual_size
    if not os.path.exists(img_path):
        add_issue(record_key, "anchor_check_stale", f"지도/바깥 그림 파일 없음: {img_path}")
    else:
        if cur_map_sha is None:
            cur_map_sha = sha256_file(img_path)
        if cur_size is None:
            cur_size = read_jpeg_size(img_path)
        rec_map_sha = arec.get("mapSha256")
        if not isinstance(rec_map_sha, str) or rec_map_sha.strip() != cur_map_sha:
            add_issue(
                record_key,
                "anchor_check_stale",
                f"앵커 기록 mapSha256({str(rec_map_sha)[:12]}) != 현재 파일({cur_map_sha[:12]})",
            )

    ov_rel = arec.get("overlayImage")
    rec_ov_sha = arec.get("overlaySha256")
    if not isinstance(ov_rel, str) or not ov_rel.strip():
        add_issue(record_key, "anchor_check_missing", f"앵커 겹친 그림 경로(overlayImage) 누락: {record_key}")
    else:
        ov_abs = ov_rel if os.path.isabs(ov_rel) else os.path.join(BASE_DIR, ov_rel)
        if not os.path.exists(ov_abs):
            add_issue(record_key, "anchor_check_stale", f"앵커 겹친 그림 파일 없음: {ov_rel}")
        else:
            cur_ov_sha = sha256_file(ov_abs)
            if not isinstance(rec_ov_sha, str) or rec_ov_sha.strip() != cur_ov_sha:
                add_issue(
                    record_key,
                    "anchor_check_stale",
                    f"앵커 기록 overlaySha256({str(rec_ov_sha)[:12]}) != 현재 겹친 그림({cur_ov_sha[:12]})",
                )

    anchors_map = arec.get("anchors")
    if not isinstance(anchors_map, dict):
        add_issue(record_key, "anchor_check_missing", f"anchors 항목 누락: {record_key}")
        return

    img_size_for_anchor = cur_size or tuple(fallback_size)
    measured_count = 0
    measured_on_map = 0  # 그 지도의 원도에서 거리로 판정한 앵커 수(바깥 지형도에서 읽은 것은 세지 않음)
    for adef in anchor_defs:
        akey = adef["key"]
        aentry = anchors_map.get(akey)
        if not isinstance(aentry, dict):
            add_issue(record_key, "anchor_check_missing", f"{adef['nameKo']}({akey}) 판정 없음({era}기)")
            continue
        astatus = aentry.get("status")
        read_kind = aentry.get("readKind")
        if astatus == "지도에 없음":
            akind = aentry.get("absentKind")
            if akind not in ANCHOR_ABSENT_KINDS:
                add_issue(
                    record_key,
                    "anchor_check_missing",
                    f"{adef['nameKo']}({akey}) '지도에 없음'의 까닭 종류(absentKind) 누락 또는 오류: {akind}",
                )
            elif akind == "시대에 없음":
                if era in adef["eras"]:
                    add_issue(
                        record_key,
                        "anchor_check_missing",
                        f"{adef['nameKo']}({akey})는 {era}기 buildings.json에 존재하므로 '시대에 없음' 불가",
                    )
            elif akind == "그려지지 않음":
                reason = aentry.get("reason")
                if not isinstance(reason, str) or not reason.strip():
                    add_issue(
                        record_key,
                        "anchor_check_missing",
                        f"{adef['nameKo']}({akey}) '그려지지 않음'이나 reason이 비어 있음",
                    )
                if read_kind is not None and read_kind not in ANCHOR_REFERENCE_READ_KINDS:
                    add_issue(
                        record_key,
                        "anchor_check_missing",
                        f"{adef['nameKo']}({akey}) '그려지지 않음' 항목의 readKind가 참고 종류('글자'·'선 위의 점')가 아님: {read_kind}",
                    )
        elif astatus in ("맞음", "어긋남"):
            if read_kind in ANCHOR_REFERENCE_READ_KINDS:
                # 글자·선 위의 점은 판정에서 그려지지 않음으로 보고 거리는 참고로만 둔다(한도 판정·실패 제외, 판정 앵커 수 미포함)
                ref_reason = aentry.get("reason") or aentry.get("note")
                if not isinstance(ref_reason, str) or not ref_reason.strip():
                    add_issue(
                        record_key,
                        "anchor_check_missing",
                        f"{adef['nameKo']}({akey}) readKind='{read_kind}' 참고 항목에 까닭(reason/note)이 비어 있음",
                    )
                continue
            if read_kind not in ANCHOR_MEASURABLE_READ_KINDS:
                add_issue(
                    record_key,
                    "anchor_check_missing",
                    f"{adef['nameKo']}({akey}) readKind 누락 또는 오류(허용 {ANCHOR_READ_KINDS}): {read_kind}",
                )
                continue
            measured_count += 1
            tex_px = aentry.get("texPx")
            on = aentry.get("on")
            if not (
                isinstance(tex_px, (list, tuple))
                and len(tex_px) == 2
                and all(isinstance(v, (int, float)) for v in tex_px)
            ):
                add_issue(
                    record_key,
                    "anchor_check_missing",
                    f"{adef['nameKo']}({akey}) texPx 누락 또는 형식 오류: {tex_px}",
                )
                continue
            allowed_on = ("바깥 지형도",) if is_outer else ANCHOR_ON_VALUES
            if on not in allowed_on:
                add_issue(
                    record_key,
                    "anchor_check_missing",
                    f"{adef['nameKo']}({akey}) on 값 오류(허용 {allowed_on}): {on}",
                )
                continue
            if on == "원도":
                measured_on_map += 1
            calc = compute_anchor_offset_m(tex_px, img_size_for_anchor, adef["center"])
            lim = anchor_limit_m(record_key, on, anchor_key=akey)
            if calc["rawOffsetM"] > lim + 1e-9 or astatus == "어긋남":
                add_issue(
                    record_key,
                    "anchor_offset_exceeded",
                    f"{adef['nameKo']}({akey}) [{on}·{read_kind}] 거리 {calc['offsetM']:.2f}m > 한도 {lim:.1f}m (texPx={list(tex_px)}, status={astatus})",
                )
        else:
            add_issue(
                record_key,
                "anchor_check_missing",
                f"{adef['nameKo']}({akey}) 판정 status 오류: {astatus}",
            )

    if measured_count == 0:
        add_issue(
            record_key,
            "anchor_check_missing",
            f"{record_key}: '맞음' 또는 '어긋남'으로 판정한 앵커가 0개임(최소 1개 이상 필요)",
        )

    # 앵커가 원도에 하나도 그려져 있지 않은 지도(필지만 그린 지적원도 등)는 바깥 지형도의 앵커로 확인된 것이 아니다.
    # 앵커에 맞춰 놓은 다른 지도와 함께 그려진 길·경계선으로 견준 기록(crossChecks)이 있어야 하고, 그 거리가 한도 안이어야 한다
    # (기준문서/고지도_정합보정_실무기준.md 2절 1번, 2026-12-26 사용자 말씀).
    if not is_outer and measured_on_map == 0:
        cross = arec.get("crossChecks")
        if not isinstance(cross, list) or not cross:
            add_issue(
                record_key,
                "anchor_check_missing",
                f"{record_key}: 원도에서 판정한 앵커가 0개임 — 앵커에 맞춘 다른 지도와 함께 그려진 길·경계선으로 견준 기록(crossChecks)이 없음",
            )
        else:
            lim_x = anchor_limit_m(record_key, "원도")
            for c in cross:
                off = c.get("offsetM") if isinstance(c, dict) else None
                if not isinstance(off, (int, float)) or not str(c.get("withLayer") or "").strip() or not str(c.get("featureKo") or "").strip():
                    add_issue(record_key, "anchor_check_missing", f"{record_key}: crossChecks 항목에 withLayer·featureKo·offsetM 가운데 빠진 것이 있음: {c}")
                elif off > lim_x + 1e-9:
                    add_issue(
                        record_key,
                        "anchor_offset_exceeded",
                        f"{record_key}: [{c.get('withLayer')}와 견줌] {c.get('featureKo')} 거리 {off:.2f}m > 한도 {lim_x:.1f}m",
                    )


def validate_map_standards(
    metrics_file=None,
    maps_dir=None,
    app_js_file=None,
    verify_sha256=True,
    hospital_offsets_file=None,
    anchor_checks_file=None,
    buildings_file=None,
    outer_files=None,
    landmarks_file=None,
):
    """15종 배경지도 파일·해상도·확대배율·피복률·fallback 사유·등고선 분리·정합 오차·앵커 위치·app.js 매핑을 검사한다."""
    m_path = metrics_file or os.path.join(BASE_DIR, "viewer", "data", "map_calibration_metrics.json")
    imgs_dir = maps_dir or os.path.join(BASE_DIR, "viewer", "assets", "maps")
    js_path = app_js_file
    hosp_path = hospital_offsets_file or os.path.join(BASE_DIR, "viewer", "data", "map_hospital_offsets.json")
    ac_path = anchor_checks_file or os.path.join(BASE_DIR, "viewer", "data", "map_anchor_checks.json")
    anchor_defs_all = load_map_anchors(buildings_file, landmarks_file)
    anchor_defs = [a for a in anchor_defs_all if not a["missingLandmarkIds"]]
    ac_layers = None
    if ac_path and os.path.exists(ac_path):
        try:
            with open(ac_path, "r", encoding="utf-8") as f:
                ac_doc = json.load(f)
            if isinstance(ac_doc, dict) and isinstance(ac_doc.get("layers"), dict):
                ac_layers = ac_doc["layers"]
        except (OSError, ValueError):
            ac_layers = None

    hosp_layers = None
    if hosp_path and os.path.exists(hosp_path):
        try:
            with open(hosp_path, "r", encoding="utf-8") as f:
                hosp_doc = json.load(f)
            if isinstance(hosp_doc, dict) and isinstance(hosp_doc.get("layers"), dict):
                hosp_layers = hosp_doc["layers"]
        except (OSError, ValueError):
            hosp_layers = None

    issues = []
    by_reason = {}

    def add_issue(layer, reason, detail):
        issues.append({"layer": layer, "reason": reason, "detail": detail})
        by_reason[reason] = by_reason.get(reason, 0) + 1

    for adef in anchor_defs_all:
        if adef["missingLandmarkIds"]:
            add_issue(
                "*",
                "anchor_landmark_missing",
                f"{adef['nameKo']}({adef['key']})가 가리키는 점이 3D 특징점 사전에 없음: "
                f"{', '.join(adef['missingLandmarkIds'])} — 사전에 점을 더하고 MAP_ANCHORS는 그 id만 가리킨다",
            )

    if not os.path.exists(m_path):
        add_issue("*", "missing_metrics_file", f"map_calibration_metrics.json 없음: {m_path}")
        return {
            "ok": False,
            "checkedLayers": 0,
            "expectedLayers": len(ORDERED_MAP_LAYERS),
            "issueCount": len(issues),
            "byReason": by_reason,
            "issues": issues,
            "appJsChecked": False,
        }

    with open(m_path, "r", encoding="utf-8") as f:
        metrics_doc = json.load(f)
    layers = metrics_doc.get("layers") if isinstance(metrics_doc, dict) else None
    if not isinstance(layers, dict):
        add_issue("*", "invalid_metrics_schema", "metrics JSON에 layers 객체가 없음")
        layers = {}

    expected_set = set(ORDERED_MAP_LAYERS)
    actual_set = set(layers.keys())
    for missing_k in sorted(expected_set - actual_set):
        add_issue(missing_k, "missing_layer_in_metrics", f"map_calibration_metrics.json에 레이어 누락: {missing_k}")
    for extra_k in sorted(actual_set - expected_set):
        add_issue(extra_k, "unexpected_layer_in_metrics", f"확정 15종 목록에 없는 레이어: {extra_k}")

    checked_layers = 0
    for key in ORDERED_MAP_LAYERS:
        std = MAP_LAYER_STANDARDS[key]
        rec = layers.get(key)
        if not isinstance(rec, dict):
            continue
        checked_layers += 1

        # 1) 이미지 파일 실재, JPEG 헤더 크기, 파일 용량 상한 검사
        img_path = os.path.join(imgs_dir, std["fileName"])
        actual_sha = None
        actual_size = None
        expected_size = list(std["outputSizePx"])
        rec_size = rec.get("outputSizePx")
        if rec_size != expected_size:
            add_issue(
                key,
                "output_size_spec_mismatch",
                f"메트릭 outputSizePx={rec_size} != 기준 {expected_size}",
            )
        if not os.path.exists(img_path):
            add_issue(key, "missing_map_image", f"이미지 파일 없음: {std['fileName']}")
        else:
            actual_size = read_jpeg_size(img_path)
            if actual_size is None:
                add_issue(key, "invalid_jpeg_header", f"JPEG 헤더 판독 실패: {std['fileName']}")
            elif list(actual_size) != expected_size or (isinstance(rec_size, list) and list(actual_size) != rec_size):
                add_issue(
                    key,
                    "jpeg_size_mismatch",
                    f"실제 JPEG 크기 {list(actual_size)} != 기준/메트릭 {expected_size} / {rec_size}",
                )
            actual_bytes = os.path.getsize(img_path)
            max_bytes = std["maxFileBytes"]
            if actual_bytes > max_bytes:
                add_issue(
                    key,
                    "file_size_exceeded",
                    f"파일 크기 {actual_bytes:,} bytes > 상한 {max_bytes:,} bytes",
                )
            rec_bytes = rec.get("fileBytes")
            if isinstance(rec_bytes, int) and rec_bytes > max_bytes:
                add_issue(
                    key,
                    "metrics_file_size_exceeded",
                    f"기록 fileBytes {rec_bytes:,} bytes > 상한 {max_bytes:,} bytes",
                )
            if isinstance(rec_bytes, int) and rec_bytes != actual_bytes:
                add_issue(
                    key,
                    "file_bytes_mismatch",
                    f"기록 fileBytes({rec_bytes}) != 실제 파일 크기({actual_bytes})",
                )
            rec_sha = rec.get("sha256")
            if verify_sha256 and isinstance(rec_sha, str) and rec_sha.strip():
                actual_sha = sha256_file(img_path)
                if actual_sha != rec_sha:
                    add_issue(
                        key,
                        "sha256_mismatch",
                        f"기록 sha256({rec_sha[:12]}) != 실제({actual_sha[:12]})",
                    )

        # 2) status, nativePxPerM, upscaleRatio 검사
        status = rec.get("status")
        if status not in ("verified", "fallback"):
            add_issue(key, "invalid_status", f"status 값이 올바르지 않음: {status}")

        native_ppm = rec.get("nativePxPerM")
        out_ppm = rec.get("outputPxPerM")
        upscale = rec.get("upscaleRatio")
        if not isinstance(native_ppm, (int, float)) or native_ppm <= 0:
            add_issue(key, "missing_native_px_per_m", f"nativePxPerM 누락 또는 비양수: {native_ppm}")
        if not isinstance(out_ppm, (int, float)) or abs(float(out_ppm) - std["outputPxPerM"]) > 1e-6:
            add_issue(key, "output_px_per_m_mismatch", f"outputPxPerM={out_ppm} != 기준 {std['outputPxPerM']}")
        if not isinstance(upscale, (int, float)) or upscale <= 0:
            add_issue(key, "missing_upscale_ratio", f"upscaleRatio 누락 또는 비양수: {upscale}")

        if status == "verified":
            if isinstance(native_ppm, (int, float)) and float(native_ppm) < MIN_NATIVE_PX_PER_M:
                add_issue(
                    key,
                    "native_density_below_min",
                    f"verified 레이어 nativePxPerM={native_ppm} < 하한 {MIN_NATIVE_PX_PER_M}",
                )
            calc_upscale = (float(out_ppm) / float(native_ppm)) if (isinstance(out_ppm, (int, float)) and isinstance(native_ppm, (int, float)) and native_ppm > 0) else None
            if (isinstance(upscale, (int, float)) and float(upscale) > MAX_UPSCALE_RATIO + 1e-9) or (
                calc_upscale is not None and calc_upscale > MAX_UPSCALE_RATIO + 1e-9
            ):
                add_issue(
                    key,
                    "upscale_ratio_exceeded",
                    f"verified 레이어 upscaleRatio={upscale} (계산값={calc_upscale:.3f}) > 상한 {MAX_UPSCALE_RATIO}"
                    if calc_upscale is not None
                    else f"verified 레이어 upscaleRatio={upscale} > 상한 {MAX_UPSCALE_RATIO}",
                )

        # 3) fallback 사유 검사
        if status == "fallback":
            fb_reason = rec.get("fallbackReason")
            if not isinstance(fb_reason, str) or not fb_reason.strip():
                add_issue(key, "missing_fallback_reason", "status=fallback 레이어에 fallbackReason이 비어 있음")

        # 4) 등고선 분리 검사
        emb_contours = rec.get("embeddedContours")
        if emb_contours != 0:
            add_issue(
                key,
                "embedded_contours_nonzero",
                f"embeddedContours={emb_contours} (배경지도 내부 등고선 굽기 금지, 0이어야 함)",
            )

        # 5) 정합 오차 상한 검사 (verified 레이어)
        if status == "verified":
            chk_rms = rec.get("checkPointRmsM")
            max_chk = std["maxCheckPointRmsM"]
            if isinstance(chk_rms, (int, float)) and float(chk_rms) > max_chk:
                add_issue(
                    key,
                    "checkpoint_rms_exceeded",
                    f"checkPointRmsM={chk_rms}m > 허용 상한 {max_chk}m",
                )
            loo_rms = rec.get("interiorLooRmsM")
            max_loo = std["maxInteriorLooRmsM"]
            if isinstance(loo_rms, (int, float)) and float(loo_rms) > max_loo:
                add_issue(
                    key,
                    "interior_loo_rms_exceeded",
                    f"interiorLooRmsM={loo_rms}m > 허용 상한 {max_loo}m",
                )

        # 5b) 덮는 범위(피복률) 검사 (전체 >= 90%, 핵심 구역 100%, 원도 부분도 1906·1908·1913·1916 제외)
        canvas_cov = rec.get("canvasCoveragePct")
        core_cov = rec.get("coreCoveragePct")
        if not isinstance(canvas_cov, (int, float)) or not isinstance(core_cov, (int, float)):
            add_issue(
                key,
                "missing_coverage_pct",
                f"canvasCoveragePct={canvas_cov}, coreCoveragePct={core_cov} 누락 또는 비수치",
            )
        elif status == "verified" and key not in PARTIAL_COVERAGE_EXEMPT_LAYERS:
            if float(canvas_cov) < MIN_FULL_COVERAGE_PCT - 1e-9:
                add_issue(
                    key,
                    "canvas_coverage_below_min",
                    f"canvasCoveragePct={canvas_cov}% < 허용 하한 {MIN_FULL_COVERAGE_PCT}%",
                )
            if float(core_cov) < MIN_CORE_COVERAGE_PCT - 1e-9:
                add_issue(
                    key,
                    "core_coverage_below_min",
                    f"coreCoveragePct={core_cov}% < 허용 하한 {MIN_CORE_COVERAGE_PCT}%",
                )

        # 5d) 원칙 3 — 지도가 덮지 않는 바깥은 그 시기 지형도(2026-12-17 사용자 지시). 설정값(outerBackdrop)만 본다.
        backdrop = std.get("outerBackdrop") or rec.get("outerBackdrop")
        if backdrop and backdrop != "none_full_coverage":
            low = str(backdrop).lower()
            if any(tok in low for tok in OUTER_BACKDROP_FORBIDDEN_TOKENS):
                add_issue(
                    key,
                    "outer_backdrop_not_period_map",
                    f"바깥 바탕 {backdrop}이 그 시기 지형도가 아님(음영·항공사진·지금 지도)",
                )

        # 5c) 병원이 그려진 지도: 병원 검증점 오차는 적혀 있는지만 본다(합격 판정은 지도 전체 한도, 2026-12-16 오후 승인 기준)
        if status == "verified" and std.get("hasHospitalDrawn"):
            if not isinstance(rec.get("hospitalCheckPointRmsM"), (int, float)):
                add_issue(key, "missing_hospital_check_points", "병원이 그려진 verified 레이어에 병원 검증점 오차(hospitalCheckPointRmsM)가 없음")

        # 5e) 지도 앵커 위치 판정 검사 (15장 모두 대상)
        _validate_anchor_record(
            record_key=key,
            img_path=img_path,
            fallback_size=std["outputSizePx"],
            era=std["assignedEra"],
            ac_layers=ac_layers,
            ac_path=ac_path,
            anchor_defs=anchor_defs,
            add_issue=add_issue,
            actual_sha=actual_sha,
            actual_size=actual_size,
        )

    # 5f) 바깥 지형도 별도 앵커 판정 검사 (outer:<바깥 바탕 이름>)
    outer_map_table = outer_files if outer_files is not None else OUTER_BACKDROP_FILES
    for outer_name, rel_or_abs in outer_map_table.items():
        o_key = outer_backdrop_key(outer_name)
        o_img = rel_or_abs if os.path.isabs(rel_or_abs) else os.path.join(BASE_DIR, rel_or_abs)
        _validate_anchor_record(
            record_key=o_key,
            img_path=o_img,
            fallback_size=HIGH_SIZE_PX,
            era=outer_backdrop_era(outer_name),
            ac_layers=ac_layers,
            ac_path=ac_path,
            anchor_defs=anchor_defs,
            add_issue=add_issue,
        )

    # 6) app.js 매핑 검사 (ERA_DEFAULT_MAP 8고유, MAP_URLS 15종, ROAD_KEY_BY_MAP 15종 -> 기준 도로 키 일치)
    app_js_checked = False
    if js_path is not None:
        app_js_checked = True
        if not os.path.exists(js_path):
            add_issue("app.js", "missing_app_js", f"app.js 파일 없음: {js_path}")
        else:
            parsed = parse_app_js_map_tables(js_path)
            era_map = parsed["ERA_DEFAULT_MAP"]
            map_urls = parsed["MAP_URLS"]
            road_map = parsed["ROAD_KEY_BY_MAP"]

            if not isinstance(era_map, dict):
                add_issue("app.js", "missing_era_default_map", "app.js에서 ERA_DEFAULT_MAP 파싱 실패")
            else:
                expected_eras = list(range(8))
                missing_eras = [e for e in expected_eras if e not in era_map]
                if missing_eras:
                    add_issue("app.js", "incomplete_era_default_map", f"ERA_DEFAULT_MAP 누락 시대: {missing_eras}")
                else:
                    era_vals = [era_map[e] for e in expected_eras]
                    if len(set(era_vals)) != 8:
                        add_issue(
                            "app.js",
                            "duplicate_era_default_map",
                            f"0~7기 ERA_DEFAULT_MAP에 중복 지도 존재(고유 {len(set(era_vals))}종/8기): {era_map}",
                        )
                    for e in expected_eras:
                        if era_map[e] != EXPECTED_ERA_DEFAULT_MAP[e]:
                            add_issue(
                                "app.js",
                                "era_default_map_mismatch",
                                f"{e}기 기본 지도 {era_map[e]} != 기준 {EXPECTED_ERA_DEFAULT_MAP[e]}",
                            )

            with open(js_path, encoding="utf-8") as f:
                m = re.search(r"const ERA_SUB_DEFAULT_MAP = \{(.*?)\n\};", f.read(), re.S)
            sub_map = {int(e): {int(y): k for y, k in re.findall(r"(\d{4}):\s*'([^']+)'", body)}
                       for e, body in re.findall(r"(\d):\s*\{([^}]*)\}", m.group(1))} if m else {}
            if sub_map != EXPECTED_SUB_ERA_DEFAULT_MAP:
                add_issue("app.js", "sub_era_default_map_mismatch", f"세부 시점 지도 {sub_map} != 기준 {EXPECTED_SUB_ERA_DEFAULT_MAP}")

            if not isinstance(map_urls, dict):
                add_issue("app.js", "missing_map_urls", "app.js에서 MAP_URLS 파싱 실패")
            else:
                missing_u = sorted(expected_set - set(map_urls.keys()))
                extra_u = sorted(set(map_urls.keys()) - expected_set)
                if missing_u:
                    add_issue("app.js", "missing_map_urls_keys", f"MAP_URLS 누락 레이어({len(missing_u)}종): {missing_u}")
                if extra_u:
                    add_issue("app.js", "extra_map_urls_keys", f"MAP_URLS 미등록 레이어: {extra_u}")

            if not isinstance(road_map, dict):
                add_issue("app.js", "missing_road_key_by_map", "app.js에서 ROAD_KEY_BY_MAP 파싱 실패")
            else:
                missing_r = sorted(expected_set - set(road_map.keys()))
                extra_r = sorted(set(road_map.keys()) - expected_set)
                if missing_r:
                    add_issue("app.js", "missing_road_map_keys", f"ROAD_KEY_BY_MAP 누락 레이어({len(missing_r)}종): {missing_r}")
                if extra_r:
                    add_issue("app.js", "extra_road_map_keys", f"ROAD_KEY_BY_MAP 미등록 레이어: {extra_r}")
                if not missing_r and not extra_r:
                    road_vals = [road_map[k] for k in ORDERED_MAP_LAYERS]
                    expected_road_map = {k: MAP_LAYER_STANDARDS[k]["roadKey"] for k in ORDERED_MAP_LAYERS}
                    expected_unique_roads = len(set(expected_road_map.values()))
                    if any(not str(v).strip() for v in road_vals):
                        add_issue("app.js", "empty_road_key", "ROAD_KEY_BY_MAP에 빈 도로 키 존재")
                    elif len(set(road_vals)) != expected_unique_roads:
                        add_issue(
                            "app.js",
                            "duplicate_road_key_by_map",
                            f"ROAD_KEY_BY_MAP 고유 도로 키 수 불일치(실제 {len(set(road_vals))}종 / 기준 {expected_unique_roads}종)",
                        )
                    for k in ORDERED_MAP_LAYERS:
                        if road_map.get(k) != expected_road_map[k]:
                            add_issue(
                                "app.js",
                                "road_key_spec_mismatch",
                                f"ROAD_KEY_BY_MAP[{k}]={road_map.get(k)} != 기준 {expected_road_map[k]}",
                            )
                if isinstance(map_urls, dict) and set(map_urls.keys()) != set(road_map.keys()):
                    add_issue(
                        "app.js",
                        "map_urls_road_key_mismatch",
                        "MAP_URLS와 ROAD_KEY_BY_MAP의 키 집합이 일치하지 않음",
                    )

    return {
        "ok": len(issues) == 0,
        "checkedLayers": checked_layers,
        "expectedLayers": len(ORDERED_MAP_LAYERS),
        "issueCount": len(issues),
        "byReason": by_reason,
        "issues": issues,
        "appJsChecked": app_js_checked,
    }


# ---------------------------------------------------------------------------
# 원칙 ↔ 검사 짝 (2026-12-17 사용자 지시 — 재발 방지안 2·4)
# 기준 문서의 「원칙검사표」를 읽고, 「판정」 줄의 사유 코드마다 틀린 입력을 넣어
# 그 코드가 실제로 나오는지 본다. 검사 단계가 남아 있어도 내용이 비면 걸린다.
# ---------------------------------------------------------------------------
PRINCIPLE_DOC_PATH = os.path.join(BASE_DIR, "배경지도_선정해상도_기준.md")
_TABLE_START = "<!-- 원칙검사표:시작 -->"
_TABLE_END = "<!-- 원칙검사표:끝 -->"


def parse_principle_table(doc_path=None):
    """기준 문서의 원칙검사표를 [(원칙, 갈래, [사유 코드])]로 읽는다. 표가 없으면 None."""
    p = doc_path or PRINCIPLE_DOC_PATH
    with open(p, "r", encoding="utf-8") as f:
        src = f.read()
    if _TABLE_START not in src or _TABLE_END not in src:
        return None, src
    body = src.split(_TABLE_START, 1)[1].split(_TABLE_END, 1)[0]
    rows = []
    for line in body.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or cells[0] in ("원칙", "") or set(cells[0]) <= set("-: "):
            continue
        codes = re.findall(r"`([a-z0-9_]+)`", cells[2])
        rows.append((cells[0], cells[1], codes))
    return rows, src


def _mutated_inputs(
    tmp,
    metrics_path,
    app_js_path,
    anchor_checks_path=None,
    mutate_metrics=None,
    mutate_js=None,
    mutate_std=None,
    mutate_anchors=None,
):
    with open(metrics_path, "r", encoding="utf-8") as f:
        doc = json.load(f)
    if mutate_metrics:
        mutate_metrics(doc["layers"])
    m_out = os.path.join(tmp, "metrics.json")
    with open(m_out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    with open(app_js_path, "r", encoding="utf-8") as f:
        js = f.read()
    if mutate_js:
        js = mutate_js(js)
    j_out = os.path.join(tmp, "app.js")
    with open(j_out, "w", encoding="utf-8") as f:
        f.write(js)
    a_out = None
    if anchor_checks_path and os.path.exists(anchor_checks_path):
        with open(anchor_checks_path, "r", encoding="utf-8") as f:
            adoc = json.load(f)
    else:
        adoc = {"schemaVersion": 1, "layers": {}}
    if mutate_anchors:
        mutate_anchors(adoc)
    a_out = os.path.join(tmp, "anchor_checks.json")
    with open(a_out, "w", encoding="utf-8") as f:
        json.dump(adoc, f, ensure_ascii=False)
    return m_out, j_out, a_out


def _anchor_missing(doc):
    doc.setdefault("layers", {}).pop("1922_topo", None)


def _anchor_stale(doc):
    layers = doc.setdefault("layers", {})
    rec = layers.setdefault(
        "1922_topo",
        {"overlayImage": "out/anchor_checks/1922_topo/overlay.png", "overlaySha256": "0" * 64, "anchors": {}},
    )
    rec["mapSha256"] = "0" * 64


def _anchor_offset_exceeded(doc):
    layers = doc.setdefault("layers", {})
    rec = layers.setdefault(
        "1922_topo",
        {
            "mapSha256": "0" * 64,
            "overlayImage": "out/anchor_checks/1922_topo/overlay.png",
            "overlaySha256": "0" * 64,
            "anchors": {},
        },
    )
    rec.setdefault("anchors", {})["honghwamun"] = {
        "status": "맞음",
        "on": "원도",
        "readKind": "건물·문 기호",
        "texPx": [0.0, 0.0],
    }


def _drop_landmark(point_id):
    def fn(doc):
        for grp in doc.get("groups") or []:
            (grp.get("points") or {}).pop(point_id, None)
    return fn


def _set(layer, field, value):
    def fn(layers):
        layers[layer][field] = value
    return fn


def _set_many(layer, **fields):
    def fn(layers):
        layers[layer].update(fields)
    return fn


def _js_sub(pattern, repl):
    def fn(js):
        new, n = re.subn(pattern, repl, js, count=1)
        if n != 1:
            raise ValueError(f"app.js에서 바꿀 자리를 못 찾음: {pattern}")
        return new
    return fn


# 사유 코드마다 그 코드가 나와야 하는 틀린 입력
PRINCIPLE_PROBES = {
    "embedded_contours_nonzero": dict(mutate_metrics=_set("1922_topo", "embeddedContours", 1)),
    "era_default_map_mismatch": dict(mutate_js=_js_sub(r"(const ERA_DEFAULT_MAP = \{[^}]*?\n\s*5:\s*)'[^']+'", r"\1'1968_seoul'")),
    "canvas_coverage_below_min": dict(mutate_metrics=_set_many("1922_topo", status="verified", canvasCoveragePct=50.0)),
    "outer_backdrop_not_period_map": dict(mutate_std=("1913_cadastral", "outerBackdrop", "neutral_hillshade_2023")),
    "interior_loo_rms_exceeded": dict(mutate_metrics=_set_many("1922_topo", status="verified", interiorLooRmsM=99.0)),
    "core_coverage_below_min": dict(mutate_metrics=_set_many("1922_topo", status="verified", coreCoveragePct=50.0)),
    "duplicate_era_default_map": dict(mutate_js=_js_sub(r"(const ERA_DEFAULT_MAP = \{[^}]*?\n\s*6:\s*)'[^']+'", r"\1'1970_ams_l952'")),
    "checkpoint_rms_exceeded": dict(mutate_metrics=_set_many("1922_topo", status="verified", checkPointRmsM=99.0)),
    "road_key_spec_mismatch": dict(mutate_js=_js_sub(r"(const ROAD_KEY_BY_MAP = \{[^}]*?'1922_topo':\s*)'[^']+'", r"\1'modern'")),
    "native_density_below_min": dict(mutate_metrics=_set_many("1922_topo", status="verified", nativePxPerM=0.5)),
    "upscale_ratio_exceeded": dict(mutate_metrics=_set_many("1922_topo", status="verified", upscaleRatio=3.0)),
    "missing_fallback_reason": dict(mutate_metrics=_set_many("1936_parcel", status="fallback", fallbackReason="")),
    "anchor_check_missing": dict(mutate_anchors=_anchor_missing),
    "anchor_check_stale": dict(mutate_anchors=_anchor_stale),
    "anchor_offset_exceeded": dict(mutate_anchors=_anchor_offset_exceeded),
    "anchor_landmark_missing": dict(mutate_landmarks=_drop_landmark("daehan_main_origin")),
}


def probe_reason(
    code,
    metrics_file=None,
    maps_dir=None,
    app_js_file=None,
    hospital_offsets_file=None,
    anchor_checks_file=None,
    buildings_file=None,
    outer_files=None,
    landmarks_file=None,
):
    """틀린 입력을 넣어 사유 코드 code가 나오는지 본다. (나옴, 설명)."""
    import tempfile
    spec = PRINCIPLE_PROBES.get(code)
    if spec is None:
        return False, "틀린 입력이 정해지지 않은 사유 코드"
    std_patch = spec.get("mutate_std")
    lm_patch = spec.get("mutate_landmarks")
    spec = {k: v for k, v in spec.items() if k != "mutate_landmarks"}
    m_path = metrics_file or os.path.join(BASE_DIR, "viewer", "data", "map_calibration_metrics.json")
    j_path = app_js_file or os.path.join(BASE_DIR, "viewer", "js", "app.js")
    a_path = anchor_checks_file or os.path.join(BASE_DIR, "viewer", "data", "map_anchor_checks.json")
    with tempfile.TemporaryDirectory() as tmp:
        try:
            m_out, j_out, a_out = _mutated_inputs(tmp, m_path, j_path, anchor_checks_path=a_path, **spec)
        except (ValueError, KeyError) as e:
            return False, f"틀린 입력을 만들지 못함: {e}"
        l_out = landmarks_file
        if lm_patch:
            with open(landmarks_file or LANDMARKS_FILE, "r", encoding="utf-8") as f:
                lm_doc = json.load(f)
            lm_patch(lm_doc)
            l_out = os.path.join(tmp, "landmarks_3d.json")
            with open(l_out, "w", encoding="utf-8") as f:
                json.dump(lm_doc, f, ensure_ascii=False)
        saved = None
        if std_patch:
            layer, field, value = std_patch
            saved = (layer, field, MAP_LAYER_STANDARDS[layer].get(field))
            MAP_LAYER_STANDARDS[layer][field] = value
        try:
            res = validate_map_standards(
                metrics_file=m_out,
                maps_dir=maps_dir,
                app_js_file=j_out,
                verify_sha256=False,
                hospital_offsets_file=hospital_offsets_file,
                anchor_checks_file=a_out,
                buildings_file=buildings_file,
                outer_files=outer_files,
                landmarks_file=l_out,
            )
        finally:
            if saved:
                MAP_LAYER_STANDARDS[saved[0]][saved[1]] = saved[2]
    hit = any(i["reason"] == code for i in res["issues"])
    return hit, ("나옴" if hit else "틀린 입력을 넣어도 이 사유 코드가 나오지 않음(검사가 비었거나 빠짐)")


def check_principle_bindings(doc_path=None, **kw):
    """원칙마다 검사가 짝지어져 있고, 판정 검사가 실제로 걸리는지 본다."""
    issues = []
    rows, src = parse_principle_table(doc_path)
    if rows is None:
        return {"ok": False, "rows": [], "issues": [{"principle": "*", "reason": "missing_principle_table",
                "detail": "기준 문서에 원칙검사표(<!-- 원칙검사표:시작 --> … 끝)가 없음"}]}
    headings = re.findall(r"^### (원칙 \d+)\.", src, flags=re.M)
    listed = {r[0] for r in rows}
    for h in headings:
        if h not in listed:
            issues.append({"principle": h, "reason": "principle_without_check",
                           "detail": "원칙검사표에 이 원칙의 줄이 없음"})
    out_rows = []
    for name, kind, codes in rows:
        row = {"principle": name, "kind": kind, "codes": {}}
        if kind == "판정":
            if not codes:
                issues.append({"principle": name, "reason": "principle_without_check",
                               "detail": "판정 줄에 사유 코드가 없음"})
            for c in codes:
                hit, why = probe_reason(c, **kw)
                row["codes"][c] = why
                if not hit:
                    issues.append({"principle": name, "reason": "principle_check_empty", "detail": f"{c}: {why}"})
        elif kind != "참고":
            issues.append({"principle": name, "reason": "invalid_principle_kind",
                           "detail": f"갈래는 「판정」이나 「참고」여야 함: {kind}"})
        out_rows.append(row)
    return {"ok": not issues, "rows": out_rows, "issues": issues}
