#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""뷰어 검색이 쓰는 이름 사전과 분야 분류(viewer/data/search_names.json)를 만든다.

원본은 main 작업 폴더의 자료목록/이름사전.csv 와 자료목록/콘텐츠_분야분류.csv 이다. 결과 파일을 손으로 고치지 않는다.
사전이나 분류를 고친 뒤, 또는 콘텐츠를 더한 뒤 돌린다. 분류하지 않은 콘텐츠나 없는 번호가 있으면 멈춘다.

  python3 scripts/build_search_names.py
"""
import csv, fnmatch, json, os, re, sys

import item_events
import names

OUT = os.path.join(names.ROOT, "viewer/data/search_names.json")
READ_NAMES = os.path.join(names.ROOT, "contents/item_names.json")
CLASSES = os.path.join(os.path.dirname(names.DICT), "콘텐츠_분야분류.csv")
# 분야 14개(2026-12-27 사용자 확정). 넣는 것은 자료목록/분야분류_안내.md 에 있다
FIELDS = [("병원", ["건물과 장소", "병원 운영과 제도"]),
          ("의학", ["진료와 환자", "전염병과 위생", "의학 교육", "연구와 학술", "의료인의 이력"]),
          ("시대와 사회", ["정치와 독립운동", "재판과 범죄", "왕실과 궁궐", "종교", "외교와 외국인", "경제와 사회활동", "도시와 문화"])]

HANGUL = re.compile(r"[가-힣]+")
with open(os.path.join(names.ROOT, "contents/link_exclusions.json"), encoding="utf-8") as _f:
    EXCLUDE = json.load(_f)


def finder(name, eid=""):
    """이름이 글에 나오는지 보는 함수. 한글 이름은 다른 낱말의 가운데에 든 글자(「38.8도이며」의 「도이」)를 세지 않게 낱말의 첫머리에서만 찾는다.
    eid(이름 사전의 번호)를 주면 link_exclusions.json 의 words 에 적은 다른 대상의 이름(「의생명연구원」의 「의생」)을 가린 뒤 찾는다."""
    f, words = _finder(name), EXCLUDE["words"].get(eid)
    if not words:
        return f
    hide = re.compile("|".join(r"\s*".join(map(re.escape, w.replace(" ", ""))) for w in words))
    hide2 = re.compile("|".join(re.escape(names.fold(w)) for w in words))  # 약자와 정자를 섞어 쓴 한자도 가린다
    return lambda raw, folded: f(raw, folded) and (lambda t: f(t, hide2.sub("□", names.fold(t))))(hide.sub("□", raw))


def _finder(name):
    k = names.fold(name)
    if len(k) < 2:
        return lambda raw, folded: False
    if HANGUL.fullmatch(k):
        tail = "(?![적감])" if len(k) == 2 else ""
        gap = r"[\s·]*" if len(k) > 3 or " " in name else ""  # 짧은 이름은 띄어 쓴 글자(「金海志의 생애」의 「의생」)를 잇지 않는다
        pat = re.compile(("" if len(k) > 4 else "(?<![가-힣])") + gap.join(map(re.escape, k)) + tail)
        return lambda raw, folded: bool(pat.search(raw))
    if k.isascii():
        pat = re.compile(r"(?<![a-z])" + r"[\s.'’-]*".join(map(re.escape, k)) + r"(?![a-z])", re.I)
        return lambda raw, folded: bool(pat.search(raw))
    return lambda raw, folded: k in folded


def other_items(entries, contents, items, dump=None):
    """이야기·기록이 아닌 자료(표기·인장, 옛 사진, 건물, 발굴 구역, 보고서, 인물)의 글에 나오는 이름. contents/link_exclusions.json 은 사람이 읽고 뺀 것"""
    def load(n):
        with open(os.path.join(names.ROOT, "viewer/data", n), encoding="utf-8") as f:
            return json.load(f)
    cut = EXCLUDE["exclude"]
    j = lambda x, ks: " ".join(str(x.get(k) or "") for k in ks)
    plain = lambda h: re.sub(r"<[^>]+>", " ", h or "")
    rel = load("people_relations.json")
    text, eras = {}, {}
    for x in load("inscriptions.json")["items"]:
        text["inscription:" + x["id"]] = j(x, ("title", "inscription", "story", "readingNote", "excerpt", "source", "place", "institution"))
    for p in load("photo_presets.json"):  # 촬영 시기의 근거(shotBasis)와 찍은 곳(spotName)에는 사진에 나오지 않는 건물이 적혀 있어 쓰지 않는다
        text["photo:" + p["id"]] = j(p, ("title", "source")) + " " + " ".join(p.get("visibleLandmarks") or [])
    for b in load("buildings.json"):
        if b.get("category") != "context":
            text["building:" + b["id"]] = " ".join([b["name"], *(b.get("eraNames") or {}).values(), b.get("note") or "", b.get("source") or ""])
            eras["building:" + b["id"]] = b["eras"]
    for z in load("excavation_zones.json")["zones"]:
        text["zone:" + z["id"]] = j(z, ("title", "org", "report", "loc", "findings", "status"))
    for r in load("reports.json")["items"]:
        text["report:" + r["id"]] = f"{r['title']} {r['summary']} {plain(r['bodyHtml'])}"
    for p in rel["people"]:
        text["person:" + p["id"]] = " ".join([p["name"], p.get("role") or "", (p.get("intro") or [""])[0], *(f[0] for f in p["facts"]),
                                             *(l["text"] for l in rel["links"] if p["id"] in (l["a"], l["b"]))])
    ids = {r["번호"] for r in entries}
    wrong = [k for k in cut if k not in text] + [i for v in [EXCLUDE["words"], *cut.values()] for i in v if i not in ids]
    if wrong:
        raise SystemExit("link_exclusions.json 에 없는 번호: " + " ".join(wrong))
    fs = [(r["번호"], [finder(n, r["번호"]) for n in r["names"] if r["구분"] != "인물" or len(names.fold(n)) > 1]) for r in entries]
    out = {}
    for k, t in text.items():
        fold = names.fold(t)
        out[k] = [i for i, f in fs if i not in cut.get(k, []) and any(g(t, fold) for g in f)]
    if dump:  # 읽고 가를 묶음을 만들 때 쓴다: 자료마다의 글과, 글에 낱말이 있어 이어진 이름
        with open(dump, "w", encoding="utf-8") as f:
            json.dump({k: {"text": text[k], "cand": out[k]} for k in text}, f, ensure_ascii=False)
        return out
    # 자료를 읽고 가른 것(contents/item_names.json)이 있는 자료는 낱말로 찾은 이름을 쓰지 않고 그 이름만 잇는다
    read = {}
    if os.path.exists(READ_NAMES):
        with open(READ_NAMES, encoding="utf-8") as f:
            read = json.load(f)["items"]
    bad = [f"item_names.json: 없는 자료 {k}" for k in read if k not in text]
    for k, rows in read.items():
        if k in text:
            flat = re.sub(r"\s+", " ", text[k])
            bad += [f"item_names.json: {k} 의 {x['id']} 근거 문장이 그 자료의 글에 없음" for x in rows if re.sub(r"\s+", " ", x["quote"]).strip() not in flat]
            bad += [f"item_names.json: {k} 의 없는 번호 {x['id']}" for x in rows if x["id"] not in ids]
            out[k] = [x["id"] for x in rows]
    if bad:
        raise SystemExit("\n".join(bad[:30]))
    # 사전에서 그 보고서·인물 소개로 이어 둔 이름(제목에 이름이 글자 그대로 없는 사건 보고서도 있다)
    for r in entries:
        for l in names.split((r["이어진 자료"] or "").replace(" ", ";")):
            k = l.replace("people:", "person:")
            if k in out and not k.startswith("building:") and r["번호"] not in out[k]:
                out[k].append(r["번호"])
    # 건물이 속한 기관과 놓인 곳(contents/building_places.json)
    with open(os.path.join(names.ROOT, "contents/building_places.json"), encoding="utf-8") as f:
        for g in json.load(f)["groups"]:
            for p in g["ids"]:
                hit = [k for k in eras if fnmatch.fnmatchcase(k[9:], p)]
                add = [*g.get("to", []), *g.get("byEra", {}).values()]
                if not hit or set(add) - ids:
                    raise SystemExit(f"building_places.json 에 없는 건물이나 이름: {p} {set(add) - ids}")
                for k in hit:
                    out[k] += [i for i in dict.fromkeys([*(g["byEra"][str(e)] for e in eras[k] if str(e) in g.get("byEra", {})), *g.get("to", [])]) if i not in out[k]]
    empty = [k for k, v in out.items() if not v and k not in read]  # 읽고 가른 자료는 이을 이름이 없어도 된다
    if empty:
        raise SystemExit("다른 자료와 이을 이름이 없는 자료: " + " ".join(empty))
    # 이야기·기록에 합친 옛 사진은 그 자료의 이름도 잇는다
    for c in items:
        if c.get("presetId") and "photo:" + c["presetId"] in out:
            o = out["photo:" + c["presetId"]]
            o += [i for q in ("r", "t", "m") for i in contents[c["id"]].get(q, []) if i not in o]
    return out


def item_pairs(others, contents):
    """같은 사진·도면·책을 다룬 자료의 짝(contents/item_links.json)"""
    with open(os.path.join(names.ROOT, "contents/item_links.json"), encoding="utf-8") as f:
        pairs = json.load(f)["pairs"]
    have = set(others) | {"content:" + c for c in contents}
    gone = [k for p in pairs for k in p[:2] if k not in have]
    if gone:
        raise SystemExit("item_links.json 에 없는 자료: " + " ".join(gone))
    return pairs


def same_groups(items):
    """이름 말고 자료끼리 이어지는 묶음: 날짜가 같은 자료, 시대마다 모형이 다른 같은 건물, 발굴 구역에 드는 건물"""
    def load(n):
        with open(os.path.join(names.ROOT, "viewer/data", n), encoding="utf-8") as f:
            return json.load(f)
    days = {}
    for c in items:
        d = set(re.findall(r"(?<!\d)((?:1[89]|20)\d\d)[-년.]\s*(\d{1,2})[-월.]\s*(\d{1,2})(?!\d)", c.get("date") or ""))
        # 「등록 2020-12-29」처럼 그림을 올린 날은 그 일이 있던 날이 아니다
        if len(d) == 1 and min(d)[0] < "2000" and not re.search(r"\d\s*[~～–]\s*\d", c["date"]):
            y, m, n = d.pop()
            days.setdefault(f"{y}-{int(m):02d}-{int(n):02d}", []).append(c["id"])
    bld = {b["id"]: b for b in load("buildings.json") if b.get("category") != "context"}
    with open(os.path.join(names.ROOT, "contents/building_places.json"), encoding="utf-8") as f:
        same = json.load(f)["same"]
    gone = [i for g in same for i in g["ids"] if i not in bld]
    if gone:
        raise SystemExit("building_places.json 의 same 에 없는 건물: " + " ".join(gone))

    def inside(p, poly):
        r, n = False, len(poly)
        for i in range(n):
            (a, b), (c, d) = poly[i], poly[i - 1]
            if (b > p[1]) != (d > p[1]) and p[0] < (c - a) * (p[1] - b) / (d - b) + a:
                r = not r
        return r
    zones = {}
    for z in load("excavation_zones.json")["zones"]:
        zones[z["id"]] = [i for i, b in bld.items() if any(any(inside(p, q) for p in [b["center"], *b["plan"]]) or any(inside(p, b["plan"]) for p in q) for q in z["polys"])]
    # 옛 사진에 보이는 건물: 정합에 쓰는 표시(landmarks)와 contents/building_links.json 의 photos
    with open(os.path.join(names.ROOT, "contents/building_links.json"), encoding="utf-8") as f:
        more = json.load(f)["photos"]
    photos = {p["id"]: list(dict.fromkeys([l["id"] for l in p.get("landmarks") or [] if l.get("id")] + more.get(p["id"], []))) for p in load("photo_presets.json")}
    gone = [k for k in more if k not in photos] + [b for v in photos.values() for b in v if b not in bld] + [k for k, v in photos.items() if not v and k not in more]  # 어느 건물인지 모르는 사진은 building_links.json 에 빈 목록으로 적는다
    if gone:
        raise SystemExit("옛 사진과 건물의 연결에 없는 사진·건물이나 건물이 없는 사진: " + " ".join(gone))
    return {"photoBuildings": photos, "days": [[d, v] for d, v in sorted(days.items()) if len(v) > 1], "sameBuildings": [g["ids"] for g in same], "zoneBuildings": zones}


def main():
    bad, _ = names.check()
    fields = [n for _, l in FIELDS for n in l]
    entries = [r for r in names.load() if r["구분"] != "건물"]
    ids = {r["번호"] for r in entries}
    with open(os.path.join(names.ROOT, "viewer/data/contents.json"), encoding="utf-8") as f:
        want = [c["id"] for c in json.load(f)["items"]]
    with open(os.path.join(names.ROOT, "contents/removed_items.json"), encoding="utf-8") as f:
        removed = {x["id"] for x in json.load(f)["items"]}  # 뷰어에서 지운 자료는 분류표에 남아 있어도 읽지 않는다
    contents, themes, cut = {}, {}, {}
    with open(CLASSES, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["콘텐츠 번호"] in removed:
                continue
            cid, fs = r["콘텐츠 번호"], [r["대표 분야"], *names.split(r["함께 넣는 분야"])]
            refs = [x.split(" ", 1)[0] for x in names.split(r["사건"])]
            listed = [x.split(" ", 1)[0] for x in names.split(r["나오는 인물"])]  # 글에 이름이 있다는 표시일 뿐이어서 잇는 데 쓰지 않는다. 번호만 검사한다
            themes[cid] = [x.split(" ", 1)[0] for x in names.split(r.get("주제"))]
            cut[cid] = [x.split(" ", 1)[0] for x in names.split(r.get("빼는 이름"))]
            bad += [f"{cid}: 없는 분야 {x}" for x in fs if x not in fields] + [f"{cid}: 사전에 없는 번호 {x}" for x in refs + listed + themes[cid] + cut[cid] if x not in ids]
            contents[cid] = {"f": [fields.index(x) for x in fs if x in fields], "r": refs}
    bad += [f"분야를 정하지 않은 콘텐츠: {c}" for c in want if c not in contents] + [f"뷰어에 없는 콘텐츠: {c}" for c in contents if c not in set(want)]
    # 그림마다 찍힌 사람(contents/image_people.json). 뷰어의 「이 사람이 찍힌 사진」이 쓴다
    with open(os.path.join(names.ROOT, "viewer/data/contents.json"), encoding="utf-8") as f:
        pics = {c["id"]: c.get("images") or [] for c in json.load(f)["items"]}
    images = {}
    with open(os.path.join(names.ROOT, "contents/image_people.json"), encoding="utf-8") as f:
        for im in json.load(f)["images"]:
            if im["path"] not in pics.get(im["item"], []):
                bad.append(f"image_people.json: {im['item']}에 없는 그림 {im['path']}")
                continue
            bad += [f"image_people.json: 사전에 없는 번호 {p['id']}" for p in im["people"] if p["id"] not in ids]
            images.setdefault(im["item"], []).append({"k": pics[im["item"]].index(im["path"]), "p": [[p["id"], p.get("where", "")] for p in im["people"]]})
    # 보고서마다 그 주제인 사람·사건이 사전에서 그 보고서로 이어져 있어야 한다. 빠지면 그 사람의 자료와 다른 보고서에서 이 보고서로 갈 수 없다
    linked = {l[7:] for r in entries for l in names.split((r["이어진 자료"] or "").replace(" ", ";")) if l.startswith("report:")}
    with open(os.path.join(names.ROOT, "viewer/data/reports.json"), encoding="utf-8") as f:
        bad += [f"이름 사전에서 이어지지 않은 보고서: {x['id']} {x['title']}" for x in json.load(f)["items"] if x["id"] not in linked]
    # 일 표(contents/item_events.json): 자료를 읽고 적은 일과 그 일을 한 사람. 사람과 사건은 여기서만 잇는다
    bad += item_events.verify(quiet=True) if os.path.exists(item_events.STORE) else ["contents/item_events.json 이 없다"]
    store = item_events.load() if os.path.exists(item_events.STORE) else {"events": {}, "items": {}}
    for cid, v in store["items"].items():
        for g in v.get("images") or []:
            who = [[p["id"], p.get("where", "")] for p in g.get("people") or [] if p.get("id")]
            slot = next((s for s in images.get(cid, []) if s["k"] == g["k"]), None)
            if who and slot is None:
                images.setdefault(cid, []).append({"k": g["k"], "p": who})
            elif who:
                slot["p"] += [w for w in who if w[0] not in {x[0] for x in slot["p"]}]
    # r 은 분류표의 사건과, 일 표에서 그 자료의 일을 한 사람·그 일이 드는 사건, 사진에 찍힌 사람. t 는 제목·요약에 나온 사건·기관·장소·용어.
    # 글에 이름만 있는 사람과 원문·출처에만 나온 이름은 잇지 않는다. t 는 다루는 자료가 적은 이름부터 적고, 자료 1건에만 나오는 이름은 뺀다
    with open(os.path.join(names.ROOT, "viewer/data/contents.json"), encoding="utf-8") as f:
        items = json.load(f)["items"]
    texts = {}
    for c in items:
        head, rest = f"{c['title']} {c['summary']}", " ".join(str(c.get(k) or "") for k in ("original", "excerpt", "excerptKo", "source", "institution"))
        texts[c["id"]] = (head, names.fold(head), rest, names.fold(rest))
    found = {c: ([], []) for c in texts}
    for r in entries:
        person = r["구분"] == "인물"
        fs = [finder(n, r["번호"]) for n in r["names"] if not person or len(names.fold(n)) > 2]
        for c, (head, fhead, rest, frest) in texts.items():
            if any(f(head, fhead) for f in fs):
                found[c][0].append(r["번호"])
            elif any(f(rest, frest) for f in fs):
                found[c][1].append(r["번호"])
    person = {r["번호"] for r in entries if r["구분"] == "인물"}
    keeper = {r["번호"] for r in entries if r["구분"] == "소장처"}
    for c, (t, m) in found.items():
        have = contents[c]["r"]
        for e in store["items"].get(c, {}).get("events") or []:
            ent = store["events"].get(e["event"], {}).get("entry")
            have += [i for i in ([ent] if ent else []) + [p["id"] for p in e.get("people") or [] if p.get("id")] if i in ids and i not in have]
        have += [i for i in dict.fromkeys(w[0] for slot in images.get(c, []) for w in slot["p"]) if i in ids and i not in have]  # 그 자료의 사진에 찍힌 사람
        m[:] = []
        t[:] = [i for i in t if i not in cut[c]]  # 글자가 같은 다른 이름이어서 사람이 읽고 뺀 것
        m[:] = [i for i in m if i not in cut[c]]
        t += [i for i in themes[c] if i not in t]
        m[:] = [i for i in m if i not in t]
        # 기관·장소·용어·사건도 자료를 읽고 가른 것(일 표의 topics 칸)이 있으면 그것만 잇는다. 없는 자료만 제목·요약의 낱말로 잇는다
        read = store["items"].get(c, {}).get("topics")
        if read is not None:
            t[:] = [x["id"] for x in read if x["id"] in ids]
        contents[c]["t"], contents[c]["m"] = ([i for i in x if i not in person and i not in have and i not in keeper] for x in (t, m))
    others = other_items(entries, contents, items)
    size = {}
    for v in contents.values():
        for i in v["r"] + v["t"] + v["m"]:
            size[i] = size.get(i, 0) + 1
    for v in others.values():
        for i in v:
            size[i] = size.get(i, 0) + 1
    # 같은 책·잡지·문서철에서 옮긴 자료(출처 글의 『』《》 안의 이름)
    books, known = {}, {names.fold(n) for r in entries for n in r["names"]}
    for c in items:
        for b in set(re.findall(r"[『《](.{3,60}?)[』》]", re.sub(r"\s+", " ", c.get("source") or ""))):
            if names.fold(b) not in known:  # 사전에 있는 신문·문서는 이름으로 이미 이어진다
                books.setdefault(names.fold(b), [b, []])[1].append(c["id"])
    for v in contents.values():
        for k in ("t", "m"):
            v[k] = sorted((i for i in v[k] if size[i] > 1), key=lambda i: (size[i], i))
            if not v[k]:
                del v[k]
    # 어느 자료든 읽고 일 표에 적혀 있어야 한다(위의 item_events.verify 가 본다). 일을 말하지 않는 자료는 까닭이 적혀 있다
    if bad:
        raise SystemExit("고칠 것이 있어 만들지 않았다:\n" + "\n".join(bad))
    out = {"source": {"names": "자료목록/이름사전.csv", "fields": "자료목록/콘텐츠_분야분류.csv"},
           "han": " ".join(a + b for a, b in sorted(names.HAN.items())),
           "fieldGroups": [{"name": g, "fields": [fields.index(n) for n in l]} for g, l in FIELDS], "fields": fields,
           "names": [{"id": r["번호"], "kind": r["구분"], "name": r["대표 이름"], "desc": r["설명"], "names": r["names"], "vague": r["vague"],
                      "links": names.split((r["이어진 자료"] or "").replace(" ", ";"))} for r in entries],
           "contents": {c: contents[c] for c in want}, "images": images,
           # 일: d 날짜, w 무슨 일, b 건물, e 사건. 자료마다의 일: [일 번호, 그때의 기록이면 1, 근거 문장, [[이름, 사전 번호, 한 일]…], 그 자료가 적은 문장(일의 이름과 다를 때)]. n 은 일을 말하지 않는 까닭
           "events": {k: {"d": e["date"], "w": e["what"], **({"b": e["buildings"]} if e.get("buildings") else {}), **({"e": e["entry"]} if e.get("entry") else {})} for k, e in store["events"].items()},
           "itemEvents": {c: ({"v": [[e["event"], int(e["when"] == "그때"), e["quote"], [[p["name"], p.get("id") or "", p["did"]] for p in e.get("people") or []],
                                     *([e["what"]] if e.get("what") and e["what"] != store["events"][e["event"]]["what"] else [])] for e in v["events"]]} if v.get("events") else {"n": v.get("none", "")})
                          for c, v in store["items"].items() if c in set(want)},
           "items": {k: [i for i in v if size[i] > 1] for k, v in others.items()},
           "books": [v for v in books.values() if len(v[1]) > 1], "pairs": item_pairs(others, contents), **same_groups(items)}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    print(json.dumps({"이름": len(entries), "분야": len(fields), "콘텐츠": len(want), "바이트": os.path.getsize(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--dump-others":
        other_items([r for r in names.load() if r["구분"] != "건물"], {}, [], dump=sys.argv[2])
    else:
        sys.exit(main())
