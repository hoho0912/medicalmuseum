#!/usr/bin/env python3
"""주제 연구 보고서를 뷰어용 정적 JSON(viewer/data/reports.json)으로 빌드한다.

보고서는 contents/reports/*.md 에 기준문서/주제연구보고서_작성기준.md 대로 쓴다. 이 코드는 그 폴더의 파일을 모두 읽고,
기준에 맞지 않는 것이 있으면 멈춘다(scripts/topic_report.py). 같은 입력이면 같은 JSON이 나온다.
"""
import collections
import hashlib
import html
import json
import os
import re
import sys

import reader_text
import topic_report

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIEWER_DIR = os.path.join(ROOT, "viewer")
VIEWER_CONTENTS_JSON = os.path.join(VIEWER_DIR, "data/contents.json")
OUT_JSON = os.path.join(VIEWER_DIR, "data/reports.json")


# 건물마다 서 있던 시대. 보고서의 시대에 없던 건물은 잇지 않는다
BUILDING_ERAS = {b["id"]: set(b["eras"]) for b in json.load(open(os.path.join(VIEWER_DIR, "data/buildings.json"), encoding="utf-8"))}


def era_of_year(year):
    return next((e for e, last in enumerate((1907, 1910, 1925, 1945, 1967, 1977, 2001)) if year <= last), 7)


# 근거 자료에는 대한의원 때의 것이 섞여 있어도 보고서가 조선총독부의원에 관한 것이면 2기에만 둔다(기준문서/자료연결_기준.md)
ERA_FIX = {"report_shokutaku": {2}}


def report_record(idx, spec, matched_ids, unverified, body_html, vmap):
    # 시대, 주요 건물, 도판 목록 집계
    eras_set = set()
    bldg_counter = collections.Counter()
    plates = []
    seen_imgs = set()
    for rid in matched_ids:
        vit = vmap[rid]
        for e in vit.get("eras") or []:
            eras_set.add(e)
        for b in vit.get("buildings") or []:
            bldg_counter[b] += 1
        for img in vit.get("images") or []:
            if img in seen_imgs:
                continue
            if not os.path.isfile(os.path.join(VIEWER_DIR, img)):
                raise SystemExit(f"{spec['id']}: 도판 파일 없음 {img}")
            seen_imgs.add(img)
            plates.append({
                "url": img,
                "itemId": rid,
                "title": vit["title"],
                "date": vit.get("date", ""),
            })

    # 근거 자료에 뒤에 나온 연구가 있으면 보고서가 다루지 않는 시대까지 들어온다. 보고서의 기간(period)에 드는 시대만 둔다
    years = [int(y) for y in re.findall(r"(?<!\d)(?:1[4-9]|20)\d\d(?!\d)", spec["period"])]
    if years:
        eras_set = {e for e in eras_set if era_of_year(min(years)) <= e <= era_of_year(max(years))} or eras_set
    eras_set = ERA_FIX.get(spec["id"], eras_set)

    plain_text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body_html))).strip()
    # 검색용 압축 텍스트 (중복 토큰 정리, 제목·요약·키워드·핵심 본문 포함)
    item_titles = " ".join(vmap[rid]["title"] for rid in matched_ids)
    search_blob = " ".join([spec["title"], spec["summary"], spec["keywords"], item_titles, plain_text[:6000]])

    rec = {
        "no": idx,
        "id": spec["id"],
        "kind": spec["kind"],
        "title": spec["title"],
        "shortTitle": spec["shortTitle"],
        "period": spec["period"],
        "date": spec["date"],
        "eras": sorted(eras_set),
        "summary": spec["summary"],
        "keywords": spec["keywords"],
        "itemIds": matched_ids,
        "relatedIds": spec["relatedIds"],
        "itemCount": len(matched_ids),
        "plateCount": len(plates),
        "unverifiedCount": len(unverified),
        "buildings": [b for b, _ in bldg_counter.most_common() if BUILDING_ERAS[b] & eras_set],
        "plates": plates,
        "unverified": unverified,
        "searchText": search_blob,
        "bodyHtml": body_html,
    }
    return rec


def main():
    vc = json.load(open(VIEWER_CONTENTS_JSON, encoding="utf-8"))
    vmap = {it["id"]: it for it in vc["items"]}
    topics = topic_report.load_all(set(vmap))
    topics.sort(key=lambda t: (re.match(r"\d{4}", t["period"]).group(0) if re.match(r"\d{4}", t["period"]) else "9999", t["id"]))

    hasher = hashlib.sha256()
    reports_out = []
    for idx, spec in enumerate(topics, 1):
        hasher.update(open(spec["path"], "rb").read())
        reports_out.append(report_record(idx, spec, spec["itemIds"], spec["unverified"], spec["bodyHtml"], vmap))

    problems = []
    for r in reports_out:
        problems += reader_text.check("보고서", r["id"], r, ("title", "summary", "searchText"))
    reader_text.finish(problems)

    payload = {
        "source": {"collectionVersion": vc["source"]["collectionVersion"], "updatedAt": max((t["date"] for t in topics), default=""), "sha256": hasher.hexdigest()},
        "count": len(reports_out),
        "items": reports_out,
    }
    # 화면에 나오는 글의 기간 물결은 전각(～)으로 맞춘다. 태그 안(주소)은 건드리지 않는다
    def _wave(o):
        if isinstance(o, str):
            return "".join(part if part.startswith("<") else re.sub(r"(?<=[\d경호월년일쪽])\s?~\s?(?=[\d제])", "～", part) for part in re.split(r"(<[^>]+>)", o))
        if isinstance(o, list):
            return [_wave(x) for x in o]
        if isinstance(o, dict):
            return {k: (v if k in ("id", "url", "sha256") or k.endswith("Url") else _wave(v)) for k, v in o.items()}
        return o
    payload = _wave(payload)

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(json.dumps({"보고서수": len(reports_out), "근거 자료": sum(r["itemCount"] for r in reports_out), "도판": sum(r["plateCount"] for r in reports_out), "모르는 것": sum(r["unverifiedCount"] for r in reports_out)}, ensure_ascii=False))
    for r in reports_out:
        print(f"  {r['no']:2d}. {r['title']} · 근거 {r['itemCount']} · 시대 {r['eras']}")


if __name__ == "__main__":
    sys.exit(main())
