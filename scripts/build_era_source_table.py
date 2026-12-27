#!/usr/bin/env python3
"""자료정리 폴더의 목록 6개에서 「시대 × 자료 종류」 건수 표를 만든다(시대별_자료표_YYYYMMDD.md).

무엇을 막는가: 어느 시대에 어떤 자료가 없는지 모르는 채 모델 제작을 맡기는 것.
못 막는가: 목록의 「연도」 칸이 비었거나 틀린 자료, 자료가 그 건물을 실제로 보여 주는지(건수만 센다).

시대의 연도 범위는 viewer/index.html 의 시대 단추에서 읽는다. 연도 칸에서 처음 나오는 4자리 수를 그 자료의 연도로 본다.
쓰는 법: python3 scripts/build_era_source_table.py
"""
import datetime
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apply_years_and_grades as ay  # noqa: E402

ROOT = ay.ROOT
SRC = os.path.join(ROOT, "자료정리_20261210")


def main():
    eras = ay.read_eras()
    # 시대 사이의 빈 해(1909, 2002～2003)는 앞 시대에 붙여 센다.
    bounds = []
    for i, (n, s, e) in enumerate(eras):
        end = eras[i + 1][1] - 1 if i + 1 < len(eras) else 9999
        bounds.append((n, s, end, f"{n}기 {s}" + ("" if s == e else ("–현재" if e == 9999 else f"–{e}"))))
    folders = sorted(d for d in glob.glob(os.path.join(SRC, "0*")) if os.path.isdir(d))
    table = {}
    for d in folders:
        name = os.path.basename(d)
        counts = {b[3]: 0 for b in bounds}
        counts["1908 이전"] = 0
        counts["연도 칸에서 못 읽음"] = 0
        total = 0
        path = os.path.join(d, "목록.md")
        if not os.path.exists(path):
            continue
        for line in open(path, encoding="utf-8"):
            if not line.startswith("|") or line.startswith("|---") or line.startswith("| 파일 "):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 4:
                continue
            total += 1
            m = re.search(r"(?<!\d)(1[5-9]\d\d|20\d\d)(?!\d)", cells[3])
            if not m:
                counts["연도 칸에서 못 읽음"] += 1
                continue
            y = int(m.group(1))
            if y < bounds[0][1]:
                counts["1908 이전"] += 1
                continue
            for _n, s, end, label in bounds:
                if s <= y <= end:
                    counts[label] += 1
                    break
        table[name] = (total, counts)
    cols = ["1908 이전"] + [b[3] for b in bounds] + ["연도 칸에서 못 읽음"]
    today = datetime.date.today().strftime("%Y%m%d")
    out = os.path.join(ROOT, f"시대별_자료표_{today}.md")
    lines = [f"# 시대별 자료표 ({today[:4]}-{today[4:6]}-{today[6:]})", "",
             "`자료정리_20261210/` 아래 목록 6개의 「연도」 칸에서 센 건수다. `scripts/build_era_source_table.py`가 만든다(손으로 고치지 않는다).",
             "건수는 그 연도의 자료가 폴더에 몇 건 있는지이고, 그 자료가 어느 건물을 보여 주는지는 목록의 「보이는 것·그려진 것」 칸을 열어야 안다.",
             "모델 제작을 맡기기 전에 이 표에서 그 시대의 칸이 0이거나 적은 자료 종류를 먼저 보고, 그 시대를 어디까지 만들지(윤곽과 높이까지인지, 겉모습까지인지)를 지시문에 적는다.", "",
             "| 자료 종류 | 전체 | " + " | ".join(cols) + " |", "|---|---:|" + "---:|" * len(cols)]
    for name, (total, counts) in table.items():
        lines.append(f"| {name} | {total} | " + " | ".join(str(counts[c]) for c in cols) + " |")
    lines += ["", "## 읽는 법",
              "- 0인 칸은 그 시대의 그 종류 자료가 폴더에 없다는 뜻이다.",
              "- 「연도 칸에서 못 읽음」은 목록의 연도 칸이 비었거나 4자리 연도가 없는 자료다.",
              "- 시대 사이의 빈 해(1909년, 2002～2003년)는 앞 시대에 붙여 셌다."]
    open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(out)
    for name, (total, counts) in table.items():
        print(name, total, [counts[c] for c in cols])


if __name__ == "__main__":
    main()
