#!/usr/bin/env python3
"""14종 배경지도 실측 사양표(배경지도_실측사양표.md) 생성 스크립트.

입력:
  - viewer/data/map_calibration_metrics.json
  - scripts/map_standards.py (MAP_LAYER_STANDARDS, ORDERED_MAP_LAYERS)
  - viewer/data/map_hospital_offsets.json (있으면 반영)

같은 입력이면 만든 시각 줄을 제외하고 항상 동일한 마크다운을 출력한다.
"""

import argparse
import datetime
import json
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import map_standards as ms  # noqa: E402

DEFAULT_METRICS_PATH = os.path.join(BASE_DIR, "viewer", "data", "map_calibration_metrics.json")
DEFAULT_OFFSETS_PATH = os.path.join(BASE_DIR, "viewer", "data", "map_hospital_offsets.json")
DEFAULT_OUT_PATH = os.path.join(BASE_DIR, "배경지도_실측사양표.md")
DEFAULT_MAPS_DIR = os.path.join(BASE_DIR, "viewer", "assets", "maps")


def _esc_md(text):
    if text is None:
        return "-"
    s = str(text).replace("\r\n", " ").replace("\n", " ").strip()
    if not s:
        return "-"
    return s.replace("|", "\\|")


def _fmt_era_role_grade(key, std):
    era = std["assignedEra"]
    role = std["eraRole"]
    grade = std["accuracyGrade"]
    if key == "1906_madeungsan" and std.get("maxCheckPointRmsM", 0) > ms.MAX_CHECKPOINT_RMS_A_M:
        grade_txt = f"{grade}·예외"
    else:
        grade_txt = grade
    return f"{era}기 `{role}` ({grade_txt})"


def _fmt_mode(rec):
    mode = rec.get("mode")
    if not mode:
        return "-"
    gcp_cnt = rec.get("gcpCount")
    if isinstance(gcp_cnt, int) and gcp_cnt > 0:
        return f"`{mode}` ({gcp_cnt}점)"
    return f"`{mode}`"


def _fmt_rms_with_count(rms, count):
    if not isinstance(rms, (int, float)):
        return "해당 없음"
    if isinstance(count, int) and count > 0:
        return f"`{float(rms):.2f} m` ({count}점)"
    return f"`{float(rms):.2f} m`"


def _fmt_hospital_offset(std, offsets_layers, key):
    if not std.get("hasHospitalDrawn"):
        return "병원 없음"
    if offsets_layers is None:
        return "미측정"
    h_rec = offsets_layers.get(key)
    if not isinstance(h_rec, dict):
        return "미측정"
    rms = h_rec.get("hospitalRmsM")
    mx = h_rec.get("hospitalMaxM")
    if isinstance(rms, (int, float)) and isinstance(mx, (int, float)):
        return f"`{float(rms):.2f} m` / `{float(mx):.2f} m`"
    if isinstance(rms, (int, float)):
        return f"`{float(rms):.2f} m` / -"
    return "미측정"


def _fmt_road_offset(std, offsets_layers, key):
    if offsets_layers is None:
        return "미측정"
    h_rec = offsets_layers.get(key)
    if not isinstance(h_rec, dict):
        return "해당 없음" if not std.get("hasHospitalDrawn") else "미측정"
    ro = h_rec.get("roadOffsetM")
    if isinstance(ro, (int, float)):
        suffix = " (저신뢰)" if h_rec.get("roadLowConfidence") else ""
        return f"`{float(ro):.2f} m`{suffix}"
    return "해당 없음"


def build_constants_section():
    """기준 상수와 시대별 지도(1절)를 map_standards.py에서 만든다."""
    c = ms.CANVAS_BOUNDS_M
    k = ms.CORE_BOUNDS_M
    hq = ms.JPEG_QUALITY_RANGE
    ex = ", ".join(f"`{a}` {b}" for a, b in ms.JPEG_QUALITY_EXCEPTIONS.items()) or "없음"
    out = [
        "## 1. 기준 상수와 시대별 지도",
        "",
        f"- 원점: 대한의원 본관 중심 `{ms.ORIGIN_LON}, {ms.ORIGIN_LAT}` (로컬 `X = 0, Z = 0`)",
        f"- 전체 캔버스: `X {c['xMin']} .. {c['xMax']} m`, `Z {c['zMin']} .. {c['zMax']} m` (`{ms.CANVAS_W_M:.0f} × {ms.CANVAS_D_M:.0f} m`)",
        f"- 핵심 구역: `X {k['xMin']} .. {k['xMax']} m`, `Z {k['zMin']} .. {k['zMax']} m`",
        "",
        "| 원도 밀도 등급 | `nativePxPerM` |",
        "|---|---|",
        f"| `T1` | `>= {ms.TIER_T1_MIN_PX_PER_M}` |",
        f"| `T2` | `{ms.TIER_T2_MIN_PX_PER_M} ~ < {ms.TIER_T1_MIN_PX_PER_M}` |",
        f"| `T3` | `{ms.MIN_NATIVE_PX_PER_M} ~ < {ms.TIER_T2_MIN_PX_PER_M}` |",
        f"| `BELOW_MIN` | `< {ms.MIN_NATIVE_PX_PER_M}` (기본 지도로 쓰지 않음, 대체 자료가 없으면 `fallback`만) |",
        "",
        f"- `High` 출력은 원도 밀도 `>= {ms.HIGH_OUTPUT_MIN_NATIVE_PX_PER_M}`일 때 고른다.",
        "",
        "| 출력 등급 | 크기 | 출력 밀도 | JPEG 품질 | 용량 상한 |",
        "|---|---|---:|---|---:|",
        f"| `High` | `{ms.HIGH_SIZE_PX[0]} × {ms.HIGH_SIZE_PX[1]}` | `{ms.HIGH_PX_PER_M}` | `{hq['High'][0]}~{hq['High'][1]}` | `{ms.HIGH_MAX_BYTES:,} B` |",
        f"| `Standard` | `{ms.STD_SIZE_PX[0]} × {ms.STD_SIZE_PX[1]}` | `{ms.STD_PX_PER_M}` | `{hq['Standard'][0]}~{hq['Standard'][1]}` (예외 {ex}) | `{ms.STD_MAX_BYTES:,} B` (정사영상 `{ms.ORTHO_MAX_BYTES:,} B`) |",
        "",
        f"- 확대 배율 상한: `upscaleRatio <= {ms.MAX_UPSCALE_RATIO}`",
        f"- 피복률 하한(전체를 덮는 `verified` 지도): 전체 `{ms.MIN_FULL_COVERAGE_PCT}%`, 핵심 구역 `{ms.MIN_CORE_COVERAGE_PCT}%`. 제외: "
        + ", ".join(f"`{x}`" for x in sorted(ms.PARTIAL_COVERAGE_EXEMPT_LAYERS)),
        f"- 정합 오차 한도(`verified`): A급 검증점 `{ms.MAX_CHECKPOINT_RMS_A_M} m`·내부 LOO `{ms.MAX_INTERIOR_LOO_RMS_A_M} m`, "
        f"B급 `{ms.MAX_CHECKPOINT_RMS_B_M} m`·`{ms.MAX_INTERIOR_LOO_RMS_B_M} m`. 그 시기 지도 규정이 그려진 지물의 위치 정확도를 숫자로 정한 지도 {len(ms.PERIOD_RULE_LIMITS_M)}장은 그 값이 등급 한도보다 클 때 한도를 넓힌다(정합 실무기준 8절):",
    ] + [
        f"  - `{k}`: 검증점 `{ms.MAP_LAYER_STANDARDS[k]['maxCheckPointRmsM']} m`·내부 LOO `{ms.MAP_LAYER_STANDARDS[k]['maxInteriorLooRmsM']} m` — 그 시기 지도 규정 값 `{v['limitM']} m`: {v['rule']} ({ {'own': '그 지도의 규정', 'borrowed': '같은 시기·계열·바탕 지도의 규정', 'nearest': '가장 가까운 시기의 규정'}[v['basis']] })"
        for k, v in ms.PERIOD_RULE_LIMITS_M.items()
    ] + [
        "- 바깥 바탕으로 쓰지 않는 것(이름에 든 낱말): " + ", ".join(f"`{x}`" for x in ms.OUTER_BACKDROP_FORBIDDEN_TOKENS),
        "",
        "| 시대 | 기본 지도 | 세부 연도 지도 | 비교 지도 |",
        "|---|---|---|---|",
    ]
    for era in sorted(ms.EXPECTED_ERA_DEFAULT_MAP):
        sub = ms.EXPECTED_SUB_ERA_DEFAULT_MAP.get(era, {})
        sub_txt = ", ".join(f"{y}: `{m}`" for y, m in sorted(sub.items())) or "-"
        default = ms.EXPECTED_ERA_DEFAULT_MAP[era]
        cmp_keys = [
            key for key in ms.ORDERED_MAP_LAYERS
            if ms.MAP_LAYER_STANDARDS[key].get("assignedEra") == era and key != default and key not in sub.values()
        ]
        cmp_txt = ", ".join(f"`{x}`" for x in cmp_keys) or "-"
        out.append(f"| {era}기 | `{default}` | {sub_txt} | {cmp_txt} |")
    out.append("")
    return out


def build_markdown(
    metrics_path=DEFAULT_METRICS_PATH,
    offsets_path=DEFAULT_OFFSETS_PATH,
    maps_dir=DEFAULT_MAPS_DIR,
    generated_at=None,
):
    with open(metrics_path, "r", encoding="utf-8") as f:
        metrics_doc = json.load(f)
    metrics_layers = metrics_doc.get("layers") if isinstance(metrics_doc, dict) else {}
    if not isinstance(metrics_layers, dict):
        metrics_layers = {}

    offsets_layers = None
    offsets_exists = bool(offsets_path and os.path.exists(offsets_path))
    if offsets_exists:
        with open(offsets_path, "r", encoding="utf-8") as f:
            off_doc = json.load(f)
        if isinstance(off_doc, dict) and isinstance(off_doc.get("layers"), dict):
            offsets_layers = off_doc["layers"]

    if generated_at is None:
        ts = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    else:
        ts = str(generated_at)

    lines = [
        f"# 배경지도 {len(ms.ORDERED_MAP_LAYERS)}종 실측 사양표",
        "",
        "> 이 파일은 스크립트가 만든다. 손으로 고치지 않는다.",
        f"- 만든 시각: {ts}",
        "- 생성 스크립트: `scripts/build_map_spec_table.py`",
        f"- 입력 파일: `viewer/data/map_calibration_metrics.json`, `scripts/map_standards.py`, "
        + ("`viewer/data/map_hospital_offsets.json`" if offsets_layers is not None else "`viewer/data/map_hospital_offsets.json` (없음)"),
        "- 값은 `scripts/map_standards.py` 한 곳에만 있고, 기준 문서 `배경지도_선정해상도_기준.md`는 이 표를 가리킨다(2026-12-17 사용자 지시).",
        "",
    ]
    lines += build_constants_section()
    lines += [
        "## 2. 지도별 실측 수치",
        "",
        "- 병원·도로 어긋남은 참고 수치다(원칙 0). 한도와 견주지 않고, 그려진 건물과 빠진 건물을 갈라 읽는다(정합 실무기준 8절). 용량은 십진 `10^6 B` 기준.",
        "",
        "| 순서 | 키 | 시대·역할(등급) | 상태 | 출력 크기 | 용량 | 원도 밀도(등급) | 확대 배율 | 맞춤 방식 | 검증점 RMS | 내부 LOO | 병원 어긋남 RMS·최대 | 도로 어긋남 | 전체/핵심 덮는 범위 | 바깥 바탕 | fallbackReason |",
        "|---:|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---|",
    ]

    for idx, key in enumerate(ms.ORDERED_MAP_LAYERS, start=1):
        std = ms.MAP_LAYER_STANDARDS[key]
        rec = metrics_layers.get(key) if isinstance(metrics_layers.get(key), dict) else {}

        status = std.get("status") or rec.get("status") or "-"
        out_size = rec.get("outputSizePx") or std.get("outputSizePx")
        size_txt = f"`{out_size[0]}×{out_size[1]}`" if isinstance(out_size, list) and len(out_size) == 2 else "-"

        file_bytes = rec.get("fileBytes")
        if not isinstance(file_bytes, int) or file_bytes <= 0:
            img_p = os.path.join(maps_dir, std["fileName"])
            file_bytes = os.path.getsize(img_p) if os.path.exists(img_p) else None
        bytes_txt = f"`{file_bytes / 1_000_000:.2f} MB`" if isinstance(file_bytes, int) else "-"

        native_ppm = rec.get("nativePxPerM")
        if not isinstance(native_ppm, (int, float)):
            native_ppm = std.get("defaultNativePxPerM")
        tier = rec.get("resolutionTier") or ms.classify_resolution_tier(native_ppm)
        native_txt = f"`{float(native_ppm):.3f}` (`{tier}`)" if isinstance(native_ppm, (int, float)) else "-"

        upscale = rec.get("upscaleRatio")
        if not isinstance(upscale, (int, float)) and isinstance(native_ppm, (int, float)) and native_ppm > 0:
            out_ppm = rec.get("outputPxPerM") or std.get("outputPxPerM")
            if isinstance(out_ppm, (int, float)):
                upscale = float(out_ppm) / float(native_ppm)
        upscale_txt = f"`{float(upscale):.3f}×`" if isinstance(upscale, (int, float)) else "-"

        mode_txt = _fmt_mode(rec)
        chk_txt = _fmt_rms_with_count(rec.get("checkPointRmsM"), rec.get("checkPointCount"))
        loo_txt = _fmt_rms_with_count(rec.get("interiorLooRmsM"), rec.get("interiorLooCount"))
        hosp_txt = _fmt_hospital_offset(std, offsets_layers, key)
        road_txt = _fmt_road_offset(std, offsets_layers, key)

        cov_full = rec.get("canvasCoveragePct")
        cov_core = rec.get("coreCoveragePct")
        if not isinstance(cov_full, (int, float)) or not isinstance(cov_core, (int, float)):
            cov_full, cov_core = std.get("defaultCoveragePct", (None, None))
        cov_txt = (
            f"`{float(cov_full):.2f}% / {float(cov_core):.2f}%`"
            if isinstance(cov_full, (int, float)) and isinstance(cov_core, (int, float))
            else "-"
        )

        backdrop = std.get("outerBackdrop") or rec.get("outerBackdrop") or "-"
        backdrop_txt = f"`{backdrop}`" if backdrop != "-" else "-"

        fb_reason = std.get("fallbackReason") if status == "fallback" else None
        if not fb_reason and status == "fallback":
            fb_reason = rec.get("fallbackReason")
        fb_txt = _esc_md(fb_reason)

        row = (
            f"| {idx} | `{key}` | {_fmt_era_role_grade(key, std)} | `{status}` | {size_txt} | "
            f"{bytes_txt} | {native_txt} | {upscale_txt} | {mode_txt} | {chk_txt} | "
            f"{loo_txt} | {hosp_txt} | {road_txt} | {cov_txt} | {backdrop_txt} | {fb_txt} |"
        )
        lines.append(row)

    lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="배경지도 실측 사양표(배경지도_실측사양표.md)를 생성한다.")
    ap.add_argument("--metrics", default=DEFAULT_METRICS_PATH, help="map_calibration_metrics.json 경로")
    ap.add_argument("--offsets", default=DEFAULT_OFFSETS_PATH, help="map_hospital_offsets.json 경로")
    ap.add_argument("--maps-dir", default=DEFAULT_MAPS_DIR, help="배경지도 이미지 디렉터리")
    ap.add_argument("--out", default=DEFAULT_OUT_PATH, help="출력 마크다운 파일 경로")
    args = ap.parse_args()

    md = build_markdown(
        metrics_path=args.metrics,
        offsets_path=args.offsets,
        maps_dir=args.maps_dir,
    )
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"Wrote {args.out} ({len(md.splitlines())} lines)")


if __name__ == "__main__":
    main()
