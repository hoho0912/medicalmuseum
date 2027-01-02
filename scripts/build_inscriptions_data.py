#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""대한의원 실물 표기·인장·현판·지도 카탈로그(out/daehan_text_layer/)를 뷰어 정적 레이어로 변환한다.

입력(읽기 전용):
  - out/daehan_text_layer/daehan_inscriptions_dataset.json (실물 도판 79건 + 원문 텍스트 25건 = 104건)
  - out/daehan_text_layer/media/full/*.jpg (79장)
  - out/daehan_text_layer/media/detail/*.jpg (79장)
  - viewer/data/buildings.json (건물 ID 검증)
  - viewer/data/contents.json (기존 이야기·기록 ID 연결 검증)

출력:
  - viewer/data/inscriptions.json (공개·정적 뷰어용 104건, 로컬 경로·내부 작업자 코드 제거)
  - viewer/assets/inscriptions/full/*.jpg (79장)
  - viewer/assets/inscriptions/detail/*.jpg (79장)

원칙:
  - out/daehan_text_layer/ 원본은 읽기만 하고 수정하지 않는다.
  - 로컬 절대경로(/Volumes/, /Users/), 작업자 내부 ID(vis_w*, txt_w*, W1 등), 작업용 표현을
    공식 ID(DH-VIS-xxx, DH-TXT-xxx)와 자연스러운 한국어로 정제해 출력한다.
  - 반복 실행 시 동일한 JSON·파일이 생성되는 멱등(idempotent) 빌드를 유지한다.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import unicodedata

from PIL import Image

import building_link_rules as rules
import originals
import reader_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "out/daehan_text_layer")
Image.MAX_IMAGE_PIXELS = None
SRC_JSON = os.path.join(SRC_DIR, "daehan_inscriptions_dataset.json")
OUT_JSON = os.path.join(ROOT, "viewer/data/inscriptions.json")
OUT_ASSETS = os.path.join(ROOT, "viewer/assets/inscriptions")
BUILDINGS_JSON = os.path.join(ROOT, "viewer/data/buildings.json")
CONTENTS_JSON = os.path.join(ROOT, "viewer/data/contents.json")
ORIGINALS_JSON = os.path.join(ROOT, "contents/inscription_originals.json")  # 더 큰 원본에서 다시 자를 그림
# 1910년은 1기와 2기에 걸린다. 대한의원 때의 글자가 없고 조선총독부의원에 관한 것만이면 2기에 둔다(기준문서/자료연결_기준.md)
ERA_FIX = {"DH-VIS-046": [2], "DH-VIS-063": [2]}
LARGE_PX = 4000  # 「전체 원판」을 눌렀을 때 뜨는 그림의 긴 변

READER_FIELDS = ("title", "inscription", "readingNote", "excerpt", "story", "place", "location", "rights", "source", "institution", "catalogId")

EXACT_PHRASE_FIXES = [
    (
        "참고로 로컬 파일명·contents.json 제목은 「大韓病院ノ背面」이나 실제 저장된 이미지는 본관 정면 양각 엽서다.",
        "참고로 기존 소장 목록 표제는 「大韓病院ノ背面」으로 적혀 있으나 실제 도판은 본관 정면 양각 엽서다.",
    ),
    (
        "아울러 기존 아카이브에서 배면 엽서(txt_w1_002) 설명과 파일이 뒤바뀐 오류도 이번 1:1 판독으로 바로잡았다.",
        "아울러 기존 목록에서 배면 엽서(txt_w1_002) 설명과 도판이 뒤바뀐 오류도 1:1 판독으로 바로잡았다.",
    ),
    (
        "[교차검증] 코디네이터 1:1 직접 확인으로 '十' 아래 단획 '一'('明治四十一年六月', 1908년 6월) 및 약자 '医'를 확정하고 씨름 장면과 글자가 함께 보이는 크롭을 대표 상세 이미지로 연결함.",
        "1:1 교차 판독으로 '十' 아래 단획 '一'('明治四十一年六月', 1908년 6월) 및 약자 '医'를 확정하고 씨름 장면과 글자가 함께 보이는 부분을 상세 도판으로 연결했다.",
    ),
    (
        "기존 메타데이터 요약의 '大醫發'이 아니라",
        "기존 요약 표기의 '大醫發'이 아니라",
    ),
    (
        "(nak_1906_daehan_plan_19.jpg, vis_w2_007)",
        "(vis_w2_007)",
    ),
    (
        "로컬 이미지를 저장하지 않고 메타데이터로만 수록되어 있다.",
        "원판 이미지를 직접 수록하지 않고 서지 정보와 원문 링크로 수록했다.",
    ),
    (
        "기존 로컬 아카이브에서는 같은 이름의 파일(kr_media_dongeun_1908_rear_postcard.jpg)에 본관 정면 양각 엽서(vis_w1_007)가 잘못 연결되어 있어 실제 배면 엽서 이미지는 로컬에 없으나,",
        "기존 목록에서는 본관 정면 양각 엽서(vis_w1_007) 도판이 잘못 연결되어 있어 실제 배면 엽서 원판 이미지는 별도 수록하지 못했으나,",
    ),
    (
        "로컬 이미지 파일은 미확보 상태이나 국가유산청 OpenAPI와 서울대병원 의학박물관 웹페이지에 원본 이미지 URL이 존재하므로, 1910년 메이지 천황 어서명원본(vis_w4_003)과 짝을 이루는 최우선 원판 확보 대상이다.",
        "원판 이미지는 미수록 상태이나 국가유산청과 서울대병원 의학박물관 웹페이지에서 원문 자료를 열람할 수 있으며, 1910년 메이지 천황 어서명원본(vis_w4_003)과 짝을 이루는 핵심 비교 사료다.",
    ),
    (
        "실물 사진첩 표지·어필액 도판은 별도 보고서 PDF(report3.pdf 원색화보) 및 W1/박물관 소장 사진과 연동해 검증할 핵심 근거이다.",
        "실물 사진첩 표지·어필액 도판(DH-VIS-009·DH-VIS-014)과 함께 비교할 핵심 근거다.",
    ),
    (
        "로컬 이미지 미보유;",
        "원판 이미지 미수록;",
    ),
]

RANGE_REF_RE = re.compile(r"(?<![0-9A-Za-z_])((?:vis|txt)_w\d+)_(\d{3})~(\d{3})(?![0-9A-Za-z_])")
SINGLE_REF_RE = re.compile(r"(?<![0-9A-Za-z_])((?:vis|txt)_w\d+_\d{3})(?![0-9A-Za-z_])")
OFFICIAL_ID_RE = re.compile(r"(?<![0-9A-Za-z_])DH-(?:VIS|TXT)-\d{3}(?![0-9A-Za-z_])")


def clean_str(v):
    return unicodedata.normalize("NFC", str(v or "")).strip()


def build_worker_id_map(dataset):
    mapping = {}
    for it in dataset["visual_items"] + dataset["text_items"]:
        oid = it["id"]
        wid = it.get("worker_item_id")
        if wid:
            mapping[wid] = oid
        for m in it.get("merged_from") or []:
            did = m.get("dropped_id") if isinstance(m, dict) else None
            if did:
                mapping[did] = oid
    return mapping


def sanitize_text(text, w2id, self_id, related_acc):
    s = clean_str(text)
    if not s:
        return ""
    for old, new in EXACT_PHRASE_FIXES:
        s = s.replace(old, new)

    def repl_range(m):
        prefix, start_s, end_s = m.group(1), m.group(2), m.group(3)
        ids = []
        for n in range(int(start_s), int(end_s) + 1):
            key = f"{prefix}_{n:03d}"
            oid = w2id.get(key)
            if not oid:
                raise SystemExit(f"{self_id}: 매핑되지 않은 작업자 범위 ID: {key}")
            if oid not in ids:
                ids.append(oid)
            if oid != self_id and oid not in related_acc:
                related_acc.append(oid)
        return "·".join(ids)

    def repl_single(m):
        key = m.group(1)
        oid = w2id.get(key)
        if not oid:
            raise SystemExit(f"{self_id}: 매핑되지 않은 작업자 ID: {key}")
        if oid != self_id and oid not in related_acc:
            related_acc.append(oid)
        return oid

    s = RANGE_REF_RE.sub(repl_range, s)
    s = SINGLE_REF_RE.sub(repl_single, s)
    for oid in OFFICIAL_ID_RE.findall(s):
        if oid != self_id and oid not in related_acc:
            related_acc.append(oid)
    return s


def sync_image(src_path, dst_path):
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    if os.path.isfile(dst_path):
        if os.path.getsize(src_path) == os.path.getsize(dst_path):
            with open(src_path, "rb") as f1, open(dst_path, "rb") as f2:
                if f1.read() == f2.read():
                    return
    shutil.copy2(src_path, dst_path)


def media_path(src_dir, rel):
    p = os.path.join(src_dir, rel)
    return p if os.path.isfile(p) else originals.locate("daehan_text_layer/" + rel) or p


def cut_from_original(oid, src, spec, wanted, full_fn):
    """드라이브 원본에서 「글자 부분」과 「전체 원판」을 만든다. 상세 창에는 1600화소, 누르면 큰 그림이 뜬다.
    큰 그림은 large 폴더에 「전체 원판」과 같은 이름으로 둔다(뷰어가 폴더 이름만 바꿔 찾는다). 이미 있으면 다시 만들지 않는다.
    inscription_originals.json에 적은 것은 이름에 원본과 자른 범위의 표지가 들어가, 원본을 바꾸면 새로 만들어진다."""
    cap = spec.get("large", LARGE_PX)
    key = hashlib.sha1(f"{os.path.basename(src)}:{os.path.getsize(src)}:{spec.get('box')}:{cap}{':r%d' % spec['rotate'] if 'rotate' in spec else ''}".encode()).hexdigest()[:8]
    out, im = {}, None
    if spec.get("box"):
        full_fn = f"{oid}_{key}.jpg"
    jobs = [("large", full_fn, cap, 82)]
    if spec.get("box"):
        jobs += [("full", full_fn, 1600, 84), ("detail", f"{oid}_{key}_detail.jpg", None, 90)]
    for sub, fn, px, q in jobs:
        dst = os.path.join(OUT_ASSETS, sub, fn)
        if not os.path.isfile(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            im = im or Image.open(src).convert("RGB").rotate(spec.get("rotate", 0), expand=True)
            pic = im.crop(spec["box"]) if sub == "detail" else im.copy()
            if px:
                pic.thumbnail((px, px), Image.LANCZOS)
            pic.save(dst, "JPEG", quality=q, optimize=True)
        wanted[sub].add(fn)
        out[sub] = f"assets/inscriptions/{sub}/{fn}"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=SRC_JSON if os.path.isfile(SRC_JSON) else originals.locate("daehan_inscriptions_dataset.json"), help="daehan_inscriptions_dataset.json 경로")
    args = ap.parse_args()

    src_json = os.path.abspath(args.source)
    src_dir = os.path.dirname(src_json)
    raw_bytes = open(src_json, "rb").read()
    dataset = json.loads(raw_bytes)

    bids = {b["id"] for b in json.load(open(BUILDINGS_JSON, encoding="utf-8"))}
    cids = {c["id"] for c in json.load(open(CONTENTS_JSON, encoding="utf-8"))["items"]}
    w2id = build_worker_id_map(dataset)

    valid_official_ids = {it["id"] for it in dataset["visual_items"] + dataset["text_items"]}
    wanted_full = set()
    wanted_detail = set()
    wanted_large = set()
    wanted = {"full": wanted_full, "detail": wanted_detail, "large": wanted_large}
    bigger = json.load(open(ORIGINALS_JSON, encoding="utf-8"))["items"]
    by_no = {r["번호"]: r for rows in originals.rows().values() for r in rows}
    out_items = []

    no = 0
    problems = []
    # 원본 목록에서 빠졌거나 시기가 맞지 않는 건물 연결을 바로잡는 표
    with open(os.path.join(ROOT, "contents/building_links.json"), encoding="utf-8") as f:
        blinks = json.load(f)["inscriptions"]
    for kind, arr in (("visual", dataset["visual_items"]), ("text", dataset["text_items"])):
        for it in arr:
            no += 1
            oid = clean_str(it["id"])
            eras = ERA_FIX.get(oid) or sorted(set(int(e) for e in (it.get("era_ids") or [])))
            for e in eras:
                if not (0 <= e <= 7):
                    raise SystemExit(f"{oid}: 잘못된 시대 번호 {e}")

            sa = it.get("spatial_anchor") or {}
            tbids = rules.linked([b for b in sa.get("building_ids") or [] if b in bids], eras, blinks["add"].get(oid, []), blinks["remove"].get(oid, []))
            missing_b = [b for b in tbids if b not in bids]
            if missing_b:
                raise SystemExit(f"{oid}: buildings.json에 없는 건물 ID {missing_b}")

            prov = it.get("provenance") or {}
            cid = prov.get("existing_content_id")
            if cid and cid not in cids:
                cid = None

            related = []
            story = sanitize_text(it.get("cultural_story"), w2id, oid, related)
            reading_note = sanitize_text(it.get("inscription_reading_note"), w2id, oid, related) if kind == "visual" else ""
            excerpt = sanitize_text(it.get("original_excerpt"), w2id, oid, related) if kind == "text" else ""
            rights = sanitize_text(prov.get("rights_and_usage"), w2id, oid, related)

            rec = {
                "no": no,
                "id": oid,
                "kind": kind,
                "scope": clean_str(it.get("scope_tier")),
                "priority": clean_str(it.get("priority")),
                "themeId": clean_str(it.get("theme_id")),
                "theme": clean_str(it.get("story_theme")),
                "title": clean_str(it.get("title")),
                "inscription": clean_str(it.get("inscription_text") if kind == "visual" else it.get("quoted_designation")),
                "date": clean_str(it.get("date_str")),
                "sortYear": it.get("sort_year"),
                "eras": eras,
                "story": story,
                "buildings": tbids,
                "place": rules.place_of(clean_str(sa.get("anchor_label")), [b for b in sa.get("building_ids") or [] if b in bids], tbids),
                "precision": clean_str(sa.get("anchor_precision")) or "site_wide",
                "source": clean_str(prov.get("source_title")),
                "institution": clean_str(prov.get("institution")),
                "catalogId": clean_str(prov.get("catalog_id")),
                "url": clean_str(prov.get("source_url")),
                "rights": rights,
            }
            if kind == "visual":
                rec["mediaType"] = clean_str(it.get("media_type"))
                rec["scriptStyle"] = clean_str(it.get("script_style"))
                rec["location"] = clean_str(it.get("text_location_in_image"))
                rec["readingNote"] = reading_note
                # 「전체 원판」은 소장처에서 받은 원본이어야 한다. 다른 지도에 얹은 뷰어의 지도 층을 원본으로 넣지 않는다(DH-VIS-040은 뷰어 지도 자체가 그 자료다)
                if "assets/maps/" in str(it.get("source_original_path")) and oid != "DH-VIS-040":
                    raise SystemExit(f"{oid}: 뷰어의 지도 층을 전체 원판으로 넣었다. 원본 파일로 바꾼다 ({it['source_original_path']})")
                full_rel = clean_str(it.get("web_full_image"))
                detail_rel = clean_str(it.get("web_detail_image"))
                full_src = media_path(src_dir, full_rel)
                detail_src = media_path(src_dir, detail_rel)
                if not os.path.isfile(full_src) or not os.path.isfile(detail_src):
                    raise SystemExit(f"{oid}: 이미지 파일 없음 ({full_src}, {detail_src})")
                full_fn = os.path.basename(full_rel)
                detail_fn = os.path.basename(detail_rel)
                spec = bigger.get(oid, {})
                orig = originals.path_of(by_no[str(spec["no"])]) if "no" in spec else originals.locate(str(it.get("source_original_path")))
                if not orig:
                    raise SystemExit(f"{oid}: 드라이브 원본을 찾지 못했다 ({spec.get('no') or it.get('source_original_path')})")
                with Image.open(orig) as im0:
                    made = cut_from_original(oid, orig, spec, wanted, full_fn) if spec or max(im0.size) > 2000 else {}
                if "full" not in made:
                    sync_image(full_src, os.path.join(OUT_ASSETS, "full", full_fn))
                    sync_image(detail_src, os.path.join(OUT_ASSETS, "detail", detail_fn))
                    wanted_full.add(full_fn)
                    wanted_detail.add(detail_fn)
                rec["fullImage"] = made.get("full") or f"assets/inscriptions/full/{full_fn}"
                rec["detailImage"] = made.get("detail") or f"assets/inscriptions/detail/{detail_fn}"
                if "large" in made:
                    rec["hasLarge"] = True
                rec.update({k: spec[k] for k in ("catalogId", "url", "rights") if k in spec})
            else:
                rec["docType"] = clean_str(it.get("doc_type"))
                rec["excerpt"] = excerpt

            if cid:
                rec["contentId"] = cid
            rel_clean = [r for r in related if r in valid_official_ids and r != oid]
            if rel_clean:
                rec["relatedIds"] = rel_clean

            # 독자가 읽는 글로 맞추고, 작업 경위를 적은 말이 남았으면 멈춘다(scripts/reader_text.py)
            for fk in READER_FIELDS:
                if rec.get(fk):
                    rec[fk] = reader_text.clean(rec[fk], endings=(fk == "readingNote"))
            reader_text.apply_fixes("inscriptions", oid, rec, READER_FIELDS)
            problems += reader_text.check("표기·인장", oid, rec, READER_FIELDS)

            out_items.append({k: v for k, v in rec.items() if v not in ("", [], None) or k in ("eras", "buildings")})

    reader_text.finish(problems)

    # 잔여 미사용 이미지 정리
    for sub, keep in wanted.items():
        sdir = os.path.join(OUT_ASSETS, sub)
        if os.path.isdir(sdir):
            for fn in os.listdir(sdir):
                if fn not in keep:
                    os.remove(os.path.join(sdir, fn))

    themes = [
        {"id": clean_str(t["id"]), "label": clean_str(t["label"]), "desc": clean_str(t.get("desc"))}
        for t in (dataset.get("themes") or [])
    ]
    payload = {
        "source": {
            "file": "out/daehan_text_layer/daehan_inscriptions_dataset.json",
            "schemaVersion": clean_str((dataset.get("meta") or {}).get("schema_version")),
            "generatedAt": clean_str((dataset.get("meta") or {}).get("generated_at")),
            "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        },
        "themes": themes,
        "counts": {
            "total": len(out_items),
            "visual": sum(1 for x in out_items if x["kind"] == "visual"),
            "text": sum(1 for x in out_items if x["kind"] == "text"),
            "directDaehan": sum(1 for x in out_items if x["scope"] == "direct_daehan"),
            "transitionComparison": sum(1 for x in out_items if x["scope"] == "transition_comparison"),
        },
        "items": out_items,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
        f.write("\n")

    print(json.dumps({
        "항목": payload["counts"]["total"],
        "실물도판": payload["counts"]["visual"],
        "원문텍스트": payload["counts"]["text"],
        "직접표기": payload["counts"]["directDaehan"],
        "전환비교": payload["counts"]["transitionComparison"],
        "전체이미지": len(wanted_full),
        "상세이미지": len(wanted_detail),
        "이야기연결": sum(1 for x in out_items if x.get("contentId")),
        "상호연결": sum(1 for x in out_items if x.get("relatedIds")),
    }, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
