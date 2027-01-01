#!/usr/bin/env python3
"""건물 자료(buildings.json)에 준공·철거 연도 칸과 자료 등급 칸을 넣고, 연도가 있는 건물의 시대 칸을 연도에서 계산한다.

무엇을 막는가: 시대 칸을 손으로 적다가 그 시대에 있던 건물이 빠지는 것, 생성 스크립트를 다시 돌릴 때 연도·등급 칸이 지워지는 것.
못 막는가: 연도 대장에 없는 건물(주변 마을 등)의 시대 칸, 대장에 적힌 연도 자체가 틀린 것.

- 연도 대장: viewer/data/building_years.csv (id, built, demolished, 근거, 누가 확인했는지, eras_rule, keep_reason)
- 시대의 연도 범위: viewer/index.html 의 시대 단추 글자에서 읽는다(여기에 따로 적지 않는다).
- 시대 규칙: 「그 시대의 끝 해에 있었는가」(built <= 끝 해, 그리고 철거 연도가 없거나 끝 해 < 철거 연도).
  2026-12-11 대장 119동에 「끝 해」·「기간과 겹침」 두 규칙을 대어 보니 갈리는 건물은 annex_west 1동이었고,
  끝 해 규칙이 기존 시대 칸과 같았다.
- eras_rule 이 keep 인 건물과 isEraVariant(시대 전용 모델) 건물은 시대 칸을 건드리지 않는다.
- 자료 등급: 모델 목록(manifest.json)의 출처 글 머리말을 아래 표로 대응시킨다. 대응이 없으면 「가르지 못함」이다.

쓰는 법:
  python3 scripts/apply_years_and_grades.py --dry     # 바뀔 건물만 출력, 쓰지 않음
  python3 scripts/apply_years_and_grades.py           # buildings.json 에 씀
"""
import argparse
import csv
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILDINGS = os.path.join(ROOT, "viewer/data/buildings.json")
MANIFEST = os.path.join(ROOT, "viewer/assets/models/manifest.json")
YEARS = os.path.join(ROOT, "viewer/data/building_years.csv")
INDEX_HTML = os.path.join(ROOT, "viewer/index.html")
THIS_YEAR_CAP = 9999

# 출처 글 머리말 → 자료 등급. 등급 이름 4가지: 실측 / 사진 / 윤곽 / 추정
GRADE_BY_PREFIX = {
    "실측도면": "실측",
    "3D 스캔": "실측",
    "건립 당시 설계도·사진 기반": "사진",
    "건립 당시 설계도": "사진",
    "1928～29 설계도": "사진",
    "1928~29 설계도": "사진",
    "1908 병실 모델": "윤곽",
    "사진 외관 기반": "사진",
    "공개 사진": "사진",
    "현장 사진": "사진",
    "현재 실물 사진": "사진",
    "1960년대 항공사진": "사진",
    "1973~1977 공사 중 사진": "사진",
    "1978 준공 당시 사진": "사진",
    "고지도": "윤곽",
    "서울시 스마트서울맵 도로명주소 건축물 공간자료": "윤곽",
    "정사영상": "윤곽",
    "1996 정사영상": "윤곽",
    "1989 정사영상": "윤곽",
    "1968 시가도": "윤곽",
    "1968 시가도 윤곽 기반 단순 매스": "윤곽",
    "사진": "사진",  # 창경원 건물(2027-01-01)
    "설계도": "사진",
    "위성사진": "윤곽",
    "추정": "추정",  # 영희전 일첨문·내부 담장(2026-12-30)
    "문헌": "사진",  # 「문헌·사진·배치도 기반」 — 영희전 부속 건물 가운데 유리건판이 있는 것(2027-01-02)
    "사진 기반": "사진",  # 영희전 부속 건물(2027-01-02)
    "1913 지적원도 대지 추정 민가": "추정",  # scripts/build_houses_1913.py (2026-12-18)
}
GRADE_TEXT = {
    "실측": "실측도면·3차원 모델링 자료가 있음",
    "사진": "사진이 있음",
    "윤곽": "지도·공간자료의 윤곽만 있음(겉모습은 추정)",
    "추정": "추정",
    "가르지 못함": "가르지 못함(출처 글이 등급 표에 없음)",
}


def read_eras(index_html=INDEX_HTML):
    """뷰어의 시대 단추에서 (번호, 시작 해, 끝 해)를 읽는다. `~1907` 같은 단일 상한 표기도 파싱한다."""
    html = open(index_html, encoding="utf-8").read()
    eras = []
    for m in re.finditer(r'data-era="(\d+)">\s*<span class="era-year">\d+기 · ([^<]+)<', html):
        text = m.group(2).strip()
        ys = re.findall(r"\d{4}", text)
        if not ys:
            continue
        if len(ys) == 1 and (text.startswith("~") or text.startswith("～")):
            start = 0
            end = int(ys[0])
        else:
            start = int(ys[0])
            end = int(ys[1]) if len(ys) > 1 else (THIS_YEAR_CAP if "현재" in text else start)
        eras.append((int(m.group(1)), start, end))
    if not eras:
        raise SystemExit("viewer/index.html 에서 시대 단추를 읽지 못했습니다.")
    return eras


def parse_year_month(year_int, text=None, default_month=1):
    """연도와 `YYYY.M` 표기 문자열에서 `(연, 월)` 튜플을 돌려준다. 월 표기가 없으면 default_month."""
    if year_int is None:
        return None
    if text:
        m = re.search(rf"(?<!\d){int(year_int)}\s*\.\s*(\d{{1,2}})(?!\d)", str(text))
        if m:
            mo = int(m.group(1))
            if 1 <= mo <= 12:
                return (int(year_int), mo)
    return (int(year_int), int(default_month))


def era_end_ym(era_num, end_year):
    """1기(1908–1910) ↔ 2기(1910–1925)는 1910.09 월 경계(1기 <= 1910.09, 2기 >= 1910.10)로 가른다."""
    if int(era_num) == 1 and int(end_year) == 1910:
        return (1910, 9)
    return (int(end_year), 12)


def read_years(path=YEARS):
    rows = {}
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows[r["id"]] = r
    return rows


def eras_from_years(built, demolished, eras, built_text=None, demolished_text=None):
    built_ym = parse_year_month(built, built_text, default_month=1)
    dem_ym = parse_year_month(demolished, demolished_text, default_month=1) if demolished is not None else None
    out = []
    for num, _start, end in eras:
        cut = era_end_ym(num, end)
        if built_ym > cut:
            continue
        if dem_ym is not None and dem_ym <= cut:
            continue
        out.append(num)
    return out


# 세부 연도가 있는 시대(2기 1916·1923·1925, 3기 1928·1936·1945 — viewer/js/app.js 의 ERA_SUB_YEARS).
# 준공·철거 연도가 시대 안에 들면 그 시대 화면의 세부 연도 칸(eraYearRange)도 연도에서 계산한다(2026-12-18).
SUB_YEAR_ERAS = (2, 3)


def era_year_range(built, demolished, start, end):
    """그 시대 안에서 건물이 서 있던 연도 범위. 시대 전체이면 None."""
    y0 = built if (built is not None and built > start) else start
    y1 = (demolished - 1) if (demolished is not None and demolished - 1 < end) else end
    if y0 == start and y1 == end:
        return None
    return [y0, y1]


def source_prefix(source):
    return re.split(r"[—(:·]", str(source or ""))[0].strip()


def grade_of(source):
    return GRADE_BY_PREFIX.get(source_prefix(source), "가르지 못함")


def apply(buildings, manifest_models, years, eras):
    """건물 목록을 고쳐 돌려준다. 바뀐 시대 칸 목록도 함께 돌려준다."""
    changes = []
    for b in buildings:
        model = manifest_models.get(b["id"])
        grade = grade_of(model.get("source")) if model else "가르지 못함"
        b["dataGrade"] = grade
        row = years.get(b["id"])
        if not row:
            continue
        built = int(row["built"]) if row["built"].strip() else None
        demolished = int(row["demolished"]) if row["demolished"].strip() else None
        b["built"] = built
        b["demolished"] = demolished
        b["builtText"] = row["built_text"]
        if row["demolished_text"].strip():
            b["demolishedText"] = row["demolished_text"]
        b["yearSource"] = row["source"]
        b["yearVerifiedBy"] = row["verified_by"]
        rule = row["eras_rule"].strip()
        if rule == "calc" and built is not None and not b.get("isEraVariant"):
            calc = eras_from_years(built, demolished, eras, row.get("built_text"), row.get("demolished_text"))
            if sorted(b["eras"]) != calc:
                changes.append((b["id"], b["name"], sorted(b["eras"]), calc, row["built_text"]))
                b["eras"] = calc
            b["erasFrom"] = "연도"
            for num, start, end in eras:
                if num not in SUB_YEAR_ERAS or num not in b["eras"]:
                    continue
                rng = era_year_range(built, demolished, start, end)
                cur = (b.get("eraYearRange") or {}).get(str(num))
                if rng is None:
                    # 연도를 고쳐 시대 전체가 되면 앞서 적힌 범위를 지운다(남겨 두면 화면에서 계속 숨는다)
                    if cur is not None:
                        changes.append((b["id"], b["name"], f"{num}기 세부 연도 {cur}", None, row["built_text"]))
                        del b["eraYearRange"][str(num)]
                        if not b["eraYearRange"]:
                            del b["eraYearRange"]
                    continue
                if cur != rng:
                    changes.append((b["id"], b["name"], f"{num}기 세부 연도 {cur}", rng, row["built_text"]))
                    b.setdefault("eraYearRange", {})[str(num)] = rng
        else:
            b["erasFrom"] = "손으로 적음: " + (row["keep_reason"] or "eras_rule=keep")
    return buildings, changes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="쓰지 않고 바뀔 건물만 출력")
    ap.add_argument("--buildings", default=BUILDINGS)
    args = ap.parse_args()
    buildings = json.load(open(args.buildings, encoding="utf-8"))
    models = json.load(open(MANIFEST, encoding="utf-8"))["models"]
    years = read_years()
    eras = read_eras()
    buildings, changes = apply(buildings, models, years, eras)
    from collections import Counter
    grades = Counter(b["dataGrade"] for b in buildings)
    print(json.dumps({
        "eras": eras,
        "yearRows": len(years),
        "withBuiltYear": sum(1 for b in buildings if b.get("built") is not None),
        "grades": dict(grades),
        "erasChanged": len(changes),
    }, ensure_ascii=False))
    for c in changes:
        print("시대 칸 바뀜:", c[0], c[1][:24], c[2], "→", c[3], "|", c[4][:24])
    if not args.dry:
        with open(args.buildings, "w", encoding="utf-8") as f:
            json.dump(buildings, f, ensure_ascii=False, separators=(",", ":"))
        print("쓴 파일:", args.buildings)
        # 만드는 단계에서 바로 시대 검사를 돌린다(판 올림은 검사를 돌리지 않는다 — 2026-12-12).
        import check_era_consistency as _era_check
        _problems = {k: len(v) for k, v in _era_check.run(args.buildings, MANIFEST).items() if v}
        print("시대 검사:", "OK" if not _problems else f"걸림 {_problems} — python3 scripts/check_era_consistency.py 로 목록을 본다")
        if _problems:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
