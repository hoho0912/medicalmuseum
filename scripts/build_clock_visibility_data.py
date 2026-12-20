#!/usr/bin/env python3
"""Build viewer/data/clock_visibility_1908.json from verified 2m 3-face viewshed outputs.

Encodes the 800x440 (2 m resolution, 352,000 cells, 140.80 ha) Era 1 (1908) 3-face
clock-tower visibility grid using lossless run-length encoding (RLE) along with
verified zone statistics, sensitivity comparisons, sources, and assumption notes.
"""

import argparse
import hashlib
import json
import os


DEFAULT_SCRATCH = (
    "/Users/hosan_korea/Library/Application Support/orca/agy-sessions/"
    "fe353d171dc0e9033ec6ae8154ac313f/brain/24223b43-933d-42e8-a2a2-21b61948488e/scratch"
)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pct1(count, total):
    return round((100.0 * count) / total, 1)


def rle_encode(raw_bytes):
    if not raw_bytes:
        return []
    out = []
    cur = raw_bytes[0]
    run = 1
    for b in raw_bytes[1:]:
        if b == cur:
            run += 1
        else:
            out.append(cur)
            out.append(run)
            cur = b
            run = 1
    out.append(cur)
    out.append(run)
    return out


def rle_decode(rle):
    out = bytearray()
    for i in range(0, len(rle), 2):
        out.extend(bytes([rle[i]]) * rle[i + 1])
    return bytes(out)


def build_payload(bin_path, meta_path):
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    with open(bin_path, "rb") as f:
        raw = f.read()

    gw, gh = int(meta["W"]), int(meta["H"])
    total = int(meta["totalCells"])
    assert len(raw) == gw * gh == total, f"Grid size mismatch: {len(raw)} vs {gw}*{gh}={total}"

    bin_sha256 = hashlib.sha256(raw).hexdigest()
    counts = [0] * 8
    for b in raw:
        assert 0 <= b <= 7, f"Invalid zone code: {b}"
        counts[b] += 1

    m = meta["scenarios"]["main_125_h30"]
    assert counts == m["counts"], f"Bin counts {counts} != meta counts {m['counts']}"

    rle = rle_encode(raw)
    assert rle_decode(rle) == raw, "RLE round-trip mismatch"

    thr = m["thresholds"]
    c_read = counts[7] + counts[6]
    c_disc = counts[5]
    c_theo = counts[4]
    c_sil = counts[3]
    c_north = counts[2]
    c_occ = counts[0] + counts[1]
    assert c_read + c_disc + c_theo + c_sil + c_north + c_occ == total

    zones = [
        {
            "key": "read",
            "codes": [7, 6],
            "label": "① 시각 판독 계산 구역",
            "shortLabel": "시각 판독",
            "range": "실효 ≤206 m (정밀 ≤103 m)",
            "cells": c_read,
            "ha": round(c_read * 4.0 / 10000.0, 2),
            "pct": pct1(c_read, total),
            "basis": "가정 기반 계산",
            "color": "#ee9224",
            "colorPrecise": "#cd2a22",
            "note": (
                f"분침 폭 3.0cm 가정 · 정밀 1′(≤103m) {m['ha'][7]:.2f} ha + "
                f"개략 0.5′(103~206m) {m['ha'][6]:.2f} ha · 45° 대각선 최대 {meta['maxDiag45ReadM']} m"
            ),
        },
        {
            "key": "disc",
            "codes": [5],
            "label": "② 원형 인지 계산 구역",
            "shortLabel": "원형 인지",
            "range": "실효 10′ (≤430 m, 판독 외)",
            "cells": c_disc,
            "ha": round(c_disc * 4.0 / 10000.0, 2),
            "pct": pct1(c_disc, total),
            "basis": "가정 기반 계산",
            "color": "#227eae",
            "note": (
                f"지름 1.25 m가 10′ 이상 보이는 범위(판독 포함 누적 {m['cum10Ha']:.2f} ha · "
                f"{pct1(m['cum10Cnt'], total):.1f}%) · 한옥·수목 미포함 상한"
            ),
        },
        {
            "key": "theo",
            "codes": [4],
            "label": "③ 이론 상한 (옅게 표시)",
            "shortLabel": "이론 상한",
            "range": "실효 5′~10′ (430~859 m)",
            "cells": c_theo,
            "ha": round(c_theo * 4.0 / 10000.0, 2),
            "pct": pct1(c_theo, total),
            "basis": "가정 기반 이론 상한",
            "color": "#7398c0",
            "note": (
                "5′~10′ 사이는 가정에서 나온 이론 상한(지도에서 옅은 색으로 칠함) · "
                "사선 각도·부분 가림으로 직선 430 m 안쪽 7.80 ha(19,498칸) 포함"
            ),
        },
        {
            "key": "sil",
            "codes": [3],
            "label": "④ 탑체 실루엣만 (시계판 미인지)",
            "shortLabel": "탑체 실루엣",
            "range": "실효 <5′ (859 m 밖 기준)",
            "cells": c_sil,
            "ha": round(c_sil * 4.0 / 10000.0, 2),
            "pct": pct1(c_sil, total),
            "basis": "가정 기반 계산",
            "color": "#b67ab0",
            "note": (
                "시계판은 5′ 미만으로 판별되지 않고 탑체 윤곽만 보임 · "
                "동남쪽 5,775칸·동북쪽 4,096칸·직선 859 m 안 사선 구간 2.05 ha 포함"
            ),
        },
        {
            "key": "north",
            "codes": [2],
            "label": "북측 시계 미설치 사각",
            "shortLabel": "북측 미설치",
            "range": "기하 조건 (동·남·서 3면)",
            "cells": c_north,
            "ha": round(c_north * 4.0 / 10000.0, 2),
            "pct": pct1(c_north, total),
            "basis": "원자료(2002 보고서) + 기하",
            "color": "#926630",
            "note": (
                "1908년 원형은 동·남·서 3면만 설치(2002 실측조사보고서 56·58·70·167·174쪽, "
                "북측은 1981/1982년 증설) · 앞면이 향하지 않는 기하 사각"
            ),
        },
        {
            "key": "occ",
            "codes": [0, 1],
            "label": "차폐 (지형·건물·성곽)",
            "shortLabel": "차폐",
            "range": "직선 시선 차단",
            "cells": c_occ,
            "ha": round(c_occ * 4.0 / 10000.0, 2),
            "pct": pct1(c_occ, total),
            "basis": "3D 지형·모델 레이캐스트",
            "color": "#3a424d",
            "note": (
                f"지형 차폐 {m['ha'][0]:.2f} ha({pct1(counts[0], total):.1f}%) + "
                f"1기 46동 GLB·탑체·성곽 11선 {m['ha'][1]:.2f} ha({pct1(counts[1], total):.1f}%) · 한옥·수목 미포함"
            ),
        },
    ]

    def sens_row(label, sc_key, basis_note):
        sc = meta["scenarios"][sc_key]
        return {
            "label": label,
            "dialM": sc["thresholds"]["dialM"],
            "handCm": round(sc["thresholds"]["handM"] * 100.0, 1),
            "readHa": sc["readSumHa"],
            "readPct": pct1(sc["readSumCnt"], total),
            "cum10Ha": sc["cum10Ha"],
            "cum10Pct": pct1(sc["cum10Cnt"], total),
            "d1M": round(sc["thresholds"]["d1"]),
            "d2M": round(sc["thresholds"]["d2"]),
            "note": basis_note,
        }

    sensitivity = [
        sens_row("주계산 · 지름 1.25 m · 분침 3.0 cm", "main_125_h30", "박물관 설명판·동창회지 2022 3쪽"),
        sens_row("비교 · 지름 1.45 m (도면 큰 쪽)", "dial_145_matched", "원설계도·2002 도면 A-043 테두리"),
        sens_row("비교 · 지름 1.60 m (사진 중간)", "dial_160_matched", "1908 사진 흰 원 1.49~1.71 m 중간"),
        sens_row("비교 · 지름 1.71 m (사진 상한)", "dial_171_matched", "1908 사진 흰 원 범위 큰 끝"),
        sens_row("민감도 · 분침 2.5 cm (가정 하한)", "hand_25_d125", "지름 1.25 m 고정 · 0.5′ 172 m"),
        sens_row("민감도 · 분침 4.0 cm (가정 상한)", "hand_40_d125", "지름 1.25 m 고정 · 0.5′ 275 m"),
        sens_row("민감도 · 저대비 2배 보수 가정", "low_contrast_125", "2′/1′/20′/10′ (근거 문헌 없는 가정)"),
        sens_row("민감도 · 높이 GL +22.30 m (도면)", "height_2230_d125", "모델 +22.10 m 대비 전 구역 차이 ≤0.03 ha"),
    ]

    terrain_1908_pct = pct1(int(meta["terrain1908Cells"]), int(meta["terrainTotalCells"]))

    return {
        "version": str(meta["version"]),
        "era": 1,
        "title": "1기(1908) 시계탑 3면 가시범위",
        "subtitle": "지름 1.25m · 분침 3.0cm(가정) · 동·남·서 3면 · 실효거리",
        "grid": {
            "w": gw,
            "h": gh,
            "resM": int(meta["res"]),
            "xMin": float(meta["xMin"]),
            "zMin": float(meta["zMin"]),
            "xMax": float(meta["xMin"]) + gw * float(meta["res"]),
            "zMax": float(meta["zMin"]) + gh * float(meta["res"]),
            "totalCells": total,
            "totalHa": float(meta["totalHa"]),
            "binSha256": bin_sha256,
        },
        "tower": {
            "x": float(meta["tc"][0]),
            "y": float(meta["tc"][1]),
            "z": float(meta["tc"][2]),
            "clockHeightModelGL": float(meta["clockHeightModelGL"]),
            "clockHeightCadGL": float(meta["clockHeightCadGL"]),
            "faces": list(meta["faces"]),
            "dialMainM": float(meta["dialMainM"]),
            "handWidthMainM": float(meta["handWidthMainM"]),
            "eyeH": float(meta["eyeH"]),
        },
        "rings": [
            {"r": round(thr["r1"], 2), "label": f"{round(thr['r1'])}m", "desc": "정밀 판독 1′ 기준선", "kind": "r1"},
            {"r": round(thr["r2"], 2), "label": f"{round(thr['r2'])}m", "desc": "개략 판독 0.5′ 기준선", "kind": "r2"},
            {"r": round(thr["d1"], 2), "label": f"{round(thr['d1'])}m", "desc": "원형 인지 10′ 기준선", "kind": "d1"},
            {"r": round(thr["d2"], 2), "label": f"{round(thr['d2'])}m", "desc": "이론 상한 5′ 기준선", "kind": "d2"},
        ],
        "zones": zones,
        "assumptions": [
            "구역 이름의 거리(103·206·430·859 m)는 직선거리가 아니라 보는 각도와 부분 가림을 넣어 늘린 실효거리 기준입니다. 셋째 구역 가운데 7.80 ha는 직선 430 m 안에 있고, 넷째 구역 가운데 2.05 ha는 직선 859 m 안에 있습니다.",
            "시력 1.0, 분침 폭 3.0 cm, 눈높이 1.5 m, 9점 배치(6/9·5/9 문턱), 10′·5′ 기준은 가정에서 나온 계산값입니다.",
            "1기 등록 건물 46동(758,566삼각형)과 성곽·궁장 11선(3.2 m/1.0 m)은 반영했으나 주변 일반 한옥·담장·수목은 포함하지 않아 판독 구역 밖 면적은 위쪽 한계입니다.",
            f"지형은 전체 140.80 ha 가운데 병원 터 {terrain_1908_pct:.1f}%({meta['terrain1908Cells']:,}/{meta['terrainTotalCells']:,}칸)만 1908년 값이고 나머지는 2023년 수치지형도입니다.",
        ],
        "sources": [
            "지름 1.25 m: 서울대병원 의학박물관 전시 설명판(블로그 사진 확인) 및 서울대의대 미주동창회지 2022년 1월 22일 3쪽 정준기 글(산출 근거 미기재).",
            "3면(동·남·서): 문화재청 《대한의원본관 실측조사보고서》(2002) 56·58·70·167·174쪽(북측은 1981년/1982년 증설 병기).",
            "시계 높이: 모델 지반 위 22.10 m(도면 A-011·A-043 기준 약 22.30 m 적용 시 전 구역 면적 차이 0.03 ha 이하).",
        ],
        "sensitivity": sensitivity,
        "rle": rle,
    }


def main():
    ap = argparse.ArgumentParser(description="Generate viewer/data/clock_visibility_1908.json")
    ap.add_argument("--bin", default=os.path.join(DEFAULT_SCRATCH, "viewshed_1908_3face_2m_20261220b.bin"))
    ap.add_argument("--meta", default=os.path.join(DEFAULT_SCRATCH, "viewshed_1908_3face_meta_20261220b.json"))
    ap.add_argument("--out", default=os.path.join(ROOT, "viewer", "data", "clock_visibility_1908.json"))
    args = ap.parse_args()

    payload = build_payload(args.bin, args.meta)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    size = os.path.getsize(args.out)
    print(
        f"Wrote {args.out} ({size:,} bytes) | cells={payload['grid']['totalCells']:,} "
        f"| rle_pairs={len(payload['rle']) // 2:,} | sha256={payload['grid']['binSha256'][:16]}"
    )


if __name__ == "__main__":
    main()
