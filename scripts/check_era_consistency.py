#!/usr/bin/env python3
"""건물 자료의 시대 칸이 연도·모델 목록·시대별 높이 한도와 어긋나는지 센다. 걸리면 종료 코드 1.

무엇을 막는가: 그 시대 뒤에 지은 건물이 옛 시대 화면에 들어가는 것(연도 대장에 연도가 있는 건물),
  철거한 뒤의 시대 화면에 남는 것, 모델 등록이 없는 건물(뷰어 상자), 1946～1977 화면 주변 마을에 높은 건물이 들어가는 것.
못 막는가: 연도 대장에 없는 건물의 시대 오류, 건물의 겉모습이 사진과 다른 것, 대장의 연도가 틀린 것.

판 스크립트(build_version_manifest.py)가 판 올림과 --check-only 에서 이 검사를 돌린다.

쓰는 법:
  python3 scripts/check_era_consistency.py
  python3 scripts/check_era_consistency.py --buildings <다른 buildings.json> --manifest <다른 manifest.json>
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apply_years_and_grades as ay  # noqa: E402

# 주변 마을(category context) 높이 한도 — 4기·5기(1946～1977) 화면. 2026-12-11 P6 검수에서 센 값(12m 이상 0동).
VILLAGE_MAX_HEIGHT_M = 12.0
VILLAGE_ERA_END_BEFORE = 1978


def run(buildings_path, manifest_path):
    buildings = json.load(open(buildings_path, encoding="utf-8"))
    models = json.load(open(manifest_path, encoding="utf-8"))["models"]
    years = ay.read_years()
    eras = ay.read_eras()
    era_end = {n: e for n, _s, e in eras}
    problems = {"no_model": [], "built_after_era": [], "left_after_demolition": [],
                "calc_mismatch": [], "village_too_tall": []}
    for b in buildings:
        if b["id"] not in models:
            problems["no_model"].append(b["id"])
        row = years.get(b["id"])
        if row:
            built = int(row["built"]) if row["built"].strip() else None
            demolished = int(row["demolished"]) if row["demolished"].strip() else None
            if built is not None and not b.get("isEraVariant"):
                built_ym = ay.parse_year_month(built, row.get("built_text"), default_month=1)
                dem_ym = ay.parse_year_month(demolished, row.get("demolished_text"), default_month=1) if demolished is not None else None
                for e in b["eras"]:
                    cut = ay.era_end_ym(e, era_end[e])
                    # 연도 대장에 까닭을 적어 시대 칸을 손으로 둔 건물(eras_rule=keep)은 지은 해보다 앞 시대에 보여도 걸지 않는다
                    if built_ym > cut and row["eras_rule"].strip() != "keep":
                        problems["built_after_era"].append((b["id"], b["name"][:20], built, e))
                    if dem_ym is not None and dem_ym <= cut:
                        problems["left_after_demolition"].append((b["id"], b["name"][:20], demolished, e))
                if row["eras_rule"].strip() == "calc":
                    calc = ay.eras_from_years(built, demolished, eras, row.get("built_text"), row.get("demolished_text"))
                    if sorted(b["eras"]) != calc:
                        problems["calc_mismatch"].append((b["id"], sorted(b["eras"]), calc))
        if b.get("category") == "context" and float(b.get("height") or 0) >= VILLAGE_MAX_HEIGHT_M:
            for e in b["eras"]:
                if era_end[e] < VILLAGE_ERA_END_BEFORE and era_end[e] >= 1946:
                    problems["village_too_tall"].append((b["id"], b.get("height"), e))
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--buildings", default=ay.BUILDINGS)
    ap.add_argument("--manifest", default=ay.MANIFEST)
    args = ap.parse_args()
    problems = run(args.buildings, args.manifest)
    total = sum(len(v) for v in problems.values())
    print(json.dumps({"eraCheck": "OK" if total == 0 else "FAIL",
                      "counts": {k: len(v) for k, v in problems.items()}}, ensure_ascii=False))
    for k, v in problems.items():
        for item in v[:12]:
            print(" ", k, item)
    sys.exit(0 if total == 0 else 1)


if __name__ == "__main__":
    main()
