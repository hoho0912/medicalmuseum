#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""뷰어 검색이 쓰는 이름 사전과 분야 분류(viewer/data/search_names.json)를 만든다.

원본은 main 작업 폴더의 자료목록/이름사전.csv 와 자료목록/콘텐츠_분야분류.csv 이다. 결과 파일을 손으로 고치지 않는다.
사전이나 분류를 고친 뒤, 또는 콘텐츠를 더한 뒤 돌린다. 분류하지 않은 콘텐츠나 없는 번호가 있으면 멈춘다.

  python3 scripts/build_search_names.py
"""
import csv, json, os, sys

import names

OUT = os.path.join(names.ROOT, "viewer/data/search_names.json")
CLASSES = os.path.join(os.path.dirname(names.DICT), "콘텐츠_분야분류.csv")
# 분야 14개(2026-12-27 사용자 확정). 넣는 것은 자료목록/분야분류_안내.md 에 있다
FIELDS = [("병원", ["건물과 장소", "병원 운영과 제도"]),
          ("의학", ["진료와 환자", "전염병과 위생", "의학 교육", "연구와 학술", "의료인의 이력"]),
          ("시대와 사회", ["정치와 독립운동", "재판과 범죄", "왕실과 궁궐", "종교", "외교와 외국인", "경제와 사회활동", "도시와 문화"])]


def main():
    bad, _ = names.check()
    fields = [n for _, l in FIELDS for n in l]
    entries = [r for r in names.load() if r["구분"] != "건물"]
    ids = {r["번호"] for r in entries}
    with open(os.path.join(names.ROOT, "viewer/data/contents.json"), encoding="utf-8") as f:
        want = [c["id"] for c in json.load(f)["items"]]
    contents = {}
    with open(CLASSES, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            cid, fs = r["콘텐츠 번호"], [r["대표 분야"], *names.split(r["함께 넣는 분야"])]
            refs = [x.split(" ", 1)[0] for x in names.split(r["사건"]) + names.split(r["나오는 인물"])]
            bad += [f"{cid}: 없는 분야 {x}" for x in fs if x not in fields] + [f"{cid}: 사전에 없는 번호 {x}" for x in refs if x not in ids]
            contents[cid] = {"f": [fields.index(x) for x in fs if x in fields], "r": refs}
    bad += [f"분야를 정하지 않은 콘텐츠: {c}" for c in want if c not in contents] + [f"뷰어에 없는 콘텐츠: {c}" for c in contents if c not in set(want)]
    if bad:
        raise SystemExit("고칠 것이 있어 만들지 않았다:\n" + "\n".join(bad))
    out = {"source": {"names": "자료목록/이름사전.csv", "fields": "자료목록/콘텐츠_분야분류.csv"},
           "han": " ".join(a + b for a, b in sorted(names.HAN.items())),
           "fieldGroups": [{"name": g, "fields": [fields.index(n) for n in l]} for g, l in FIELDS], "fields": fields,
           "names": [{"id": r["번호"], "kind": r["구분"], "name": r["대표 이름"], "desc": r["설명"], "names": r["names"], "vague": r["vague"],
                      "links": names.split((r["이어진 자료"] or "").replace(" ", ";"))} for r in entries],
           "contents": {c: contents[c] for c in want}}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    print(json.dumps({"이름": len(entries), "분야": len(fields), "콘텐츠": len(want), "바이트": os.path.getsize(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
