#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""일 표. 이야기·기록 1건을 처음부터 끝까지 읽고, 그 자료가 말하는 일(누가 언제 어디서 무엇을 했는가)을 적은 표를 다룬다.

화면의 연결은 이 표에서 나온다. 낱말이 글에 있다는 것만으로는 잇지 않는다. 기준은 기준문서/자료연결_기준.md 에 있다.

  python3 scripts/item_events.py batch <폴더>          읽을 자료를 날짜 차례로 묶어 <폴더>/batch_NN.json 과 사전.tsv 를 만든다
  python3 scripts/item_events.py check <result 파일>   읽고 적은 결과 1묶음을 검사한다. 마지막 줄이 「자료 N/N, 걸린 것 0」이면 통과
  python3 scripts/item_events.py status <폴더>         묶음마다 읽은 자료 수와 걸린 것 수
  python3 scripts/item_events.py candidates <폴더>     묶음이 달라 번호가 다르게 붙은 같은 일일 수 있는 짝을 찾는다
  python3 scripts/item_events.py people <폴더>         사전 번호 없이 적힌 사람을 이름마다 모은다
  python3 scripts/item_events.py merge <폴더>          묶음 결과를 합쳐 contents/item_events.json 을 만든다
  python3 scripts/item_events.py fold <파일…>          같은 일로 판정한 일 번호를 저장소의 일 표에서 한 번호로 묶는다
  python3 scripts/item_events.py topic-batch <폴더>    기관·장소·용어·사건 단추를 읽고 가를 묶음(topicbatch_NN.json)을 만든다
  python3 scripts/item_events.py topic-check <파일>    읽고 가른 결과 1묶음을 검사한다
  python3 scripts/item_events.py topics <폴더>         읽고 가른 결과를 저장소의 일 표(topics 칸)에 넣는다
  python3 scripts/item_events.py names-batch <폴더> <dump>  표기·옛 사진·건물·발굴·보고서·인물 소개의 이름 단추를 읽고 가를 묶음을 만든다
  python3 scripts/item_events.py names-check <파일>    그 결과 1묶음을 검사한다
  python3 scripts/item_events.py names <폴더>          그 결과를 contents/item_names.json 에 넣는다
  python3 scripts/item_events.py verify                저장소의 일 표를 검사한다. 마지막 줄이 「읽고 적은 자료 N/N … 걸린 것 0」이면 통과

결과 파일의 모양(자료 1건):
  {"id": 자료 번호 글자, "no": 숫자,
   "events": [{"key": 묶음 안의 일 번호(같은 일을 다룬 자료끼리 같은 글자), "date": "1908-01-21"·"1908-01"·"1908"·"1909-09~1909-10",
               "what": 무슨 일인지 한 문장, "when": "그때"(그 일이 있던 때의 기록)·"뒤"(뒤에 돌아본 글),
               "buildings": [건물 번호], "entry": 이름 사전의 사건 번호나 "",
               "people": [{"name": 글에 적힌 이름, "id": 사전 번호나 "", "did": 그 사람이 한 일이나 겪은 일, "quote": 근거 문장}],
               "quote": 근거 문장}],
   "images": [{"k": 그림 차례(0부터), "people": [{"name", "id", "where", "quote"}], "event": 일 번호나 ""}],
   "none": 일을 말하지 않는 자료면 그 까닭, "unsure": [가르지 못한 것]}
"""
import csv, json, os, re, sys
import names

ROOT = names.ROOT
TEXT_KEYS = ("title", "original", "date", "place", "summary", "excerpt", "excerptKo", "look")
BUDGET = 42000  # 묶음 1개의 글자 수
DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?(~\d{4}(-\d{2}(-\d{2})?)?)?$")


def squeeze(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(s or ""))).strip()


def contents():
    with open(os.path.join(ROOT, "viewer/data/contents.json"), encoding="utf-8") as f:
        return json.load(f)["items"]


def item_text(c):
    return " ".join(squeeze(c.get(k)) for k in TEXT_KEYS)


def sort_key(c):
    m = re.search(r"(\d{4})(?:\D{1,2}(\d{1,2}))?(?:\D{1,2}(\d{1,2}))?", c.get("date") or "")
    return tuple(int(x or 0) for x in m.groups()) if m else (9999, 0, 0)


def dictionary():
    """사람·사건·기관·장소와 건물. 번호 → (구분, 이름들)"""
    out = {}
    with open(names.DICT, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["구분"] in ("인물", "사건", "기관", "장소"):
                out[r["번호"]] = (r["구분"], [r["대표 이름"], r["한자"], r["원어"], r["다른 이름"], r["여러 뜻이 있는 이름"]], r["설명"])
    with open(os.path.join(ROOT, "viewer/data/buildings.json"), encoding="utf-8") as f:
        for b in json.load(f):
            if b.get("category") != "context":
                out[b["id"]] = ("건물", [b["name"], "; ".join(sorted(set((b.get("eraNames") or {}).values())))], str(b.get("builtText") or ""))
    return out


def batch(folder):
    os.makedirs(folder, exist_ok=True)
    rows, group, size, n = sorted(contents(), key=sort_key), [], 0, 0
    def flush():
        nonlocal group, size, n
        if group:
            n += 1
            with open(os.path.join(folder, f"batch_{n:02d}.json"), "w", encoding="utf-8") as f:
                json.dump({"batch": n, "items": group}, f, ensure_ascii=False, indent=1)
            print(f"batch_{n:02d}.json 자료 {len(group)}건 {size}자 ({group[0]['date'][:12]} … {group[-1]['date'][:12]})")
        group, size = [], 0
    for c in rows:
        t = len(item_text(c))
        if group and size + t > BUDGET:
            flush()
        group.append({k: c[k] for k in ("id", "no", *TEXT_KEYS, "buildings", "images", "source") if c.get(k) not in (None, "", [])})
        size += t
    flush()
    with open(os.path.join(folder, "사전.tsv"), "w", encoding="utf-8") as f:
        f.write("번호\t구분\t이름\t설명\n")
        for i, (kind, ns, desc) in dictionary().items():
            f.write("\t".join([i, kind, "; ".join(x for x in ns if x), desc.replace("\t", " ")]) + "\n")
    print(f"묶음 {n}개, 자료 {len(rows)}건")


def check(path, quiet=False):
    with open(path, encoding="utf-8") as f:
        res = json.load(f)
    with open(os.path.join(os.path.dirname(path), f"batch_{int(res['batch']):02d}.json"), encoding="utf-8") as f:
        want = {c["id"]: c for c in json.load(f)["items"]}
    dic, bad, keys, seen = dictionary(), [], {}, set()
    err = lambda c, msg: bad.append(f"{c.get('no', '?')} {c.get('id', '?')}: {msg}")
    for it in res["items"]:
        c = want.get(it.get("id"))
        if not c:
            err(it, "이 묶음에 없는 자료"); continue
        if it["id"] in seen:
            err(it, "두 번 적힘")
        seen.add(it["id"])
        text = item_text(c)
        evs = it.get("events") or []
        if not evs and len(it.get("none") or "") < 8:
            err(it, "일도 없고 none 의 까닭도 없음")
        if evs and it.get("none"):
            err(it, "일이 있는데 none 도 적힘")
        def quoted(q, who):
            q = squeeze(q)
            if not 8 <= len(q) <= 160:
                err(it, f"{who} 근거 문장 길이 {len(q)}자(8～160자)")
            elif q not in text:
                err(it, f"{who} 근거 문장이 자료의 글에 없음: {q[:40]}")
        mine = set()
        for e in evs:
            k, who = e.get("key") or "", f"일 「{(e.get('what') or '')[:16]}」"
            if not k:
                err(it, f"{who} key 없음")
            mine.add(k)
            if not DATE.match(e.get("date") or ""):
                err(it, f"{who} 날짜 모양: {e.get('date')}")
            # 같은 일은 자료마다 날짜의 자세함이 달라도 된다(1910-09 와 1910-09-07). 날이 서로 다르면 걸린다
            d0, d1 = keys.get(k) or "", e.get("date") or ""
            if d0 and "~" not in d0 + d1 and not (d0.startswith(d1) or d1.startswith(d0)):
                err(it, f"{who} 같은 key {k} 의 날짜가 어긋남: {d0} / {d1}")
            if len(d1) > len(d0) and "~" not in d1:
                keys[k] = d1
            if not re.search(r"다\.?$", (e.get("what") or "").strip()) or len(e.get("what") or "") < 8:
                err(it, f"{who} what 이 완결된 문장이 아님")
            if e.get("when") not in ("그때", "뒤"):
                err(it, f"{who} when 은 그때·뒤")
            for b in e.get("buildings") or []:
                if dic.get(b, ("",))[0] != "건물":
                    err(it, f"{who} 없는 건물 번호 {b}")
            if e.get("entry") and dic.get(e["entry"], ("",))[0] != "사건":
                err(it, f"{who} 사건이 아닌 번호 {e['entry']}")
            quoted(e.get("quote"), who)
            for p in e.get("people") or []:
                if not p.get("name") or squeeze(p["name"]) not in text:
                    err(it, f"{who} 사람 이름이 자료의 글에 없음: {p.get('name')}")
                if p.get("id") and dic.get(p["id"], ("",))[0] != "인물":
                    err(it, f"{who} 인물이 아닌 번호 {p['id']}")
                if len(p.get("did") or "") < 4:
                    err(it, f"{who} {p.get('name')} 의 did 없음")
                quoted(p.get("quote"), f"{who} {p.get('name')}")
        for g in it.get("images") or []:
            if not isinstance(g.get("k"), int) or g["k"] >= len(c.get("images") or []):
                err(it, f"없는 그림 차례 {g.get('k')}")
            if g.get("event") and g["event"] not in mine:
                err(it, f"그림의 일 번호 {g['event']} 가 이 자료의 일에 없음")
            for p in g.get("people") or []:
                if p.get("id") and dic.get(p["id"], ("",))[0] != "인물":
                    err(it, f"그림 속 인물이 아닌 번호 {p['id']}")
                quoted(p.get("quote"), f"그림 {g.get('k')} {p.get('name')}")
    for i in want:
        if i not in seen:
            bad.append(f"{want[i]['no']} {i}: 읽은 결과가 없음")
    if not quiet:
        for b in bad:
            print(b)
        ev = sum(len(it.get("events") or []) for it in res["items"])
        nope = sum(1 for it in res["items"] if not it.get("events"))
        noid = sum(1 for it in res["items"] for e in it.get("events") or [] for p in e.get("people") or [] if not p.get("id"))
        print(f"일 {ev}줄, 일이 없는 자료 {nope}건, 사전 번호가 없는 사람 {noid}번, 가르지 못한 것 {sum(len(it.get('unsure') or []) for it in res['items'])}개")
        print(f"자료 {len(seen & set(want))}/{len(want)}, 걸린 것 {len(bad)}")
    return len(seen & set(want)), len(want), len(bad)


def status(folder):
    done = total = 0
    for name in sorted(os.listdir(folder)):
        if re.match(r"batch_\d+\.json$", name):
            r = os.path.join(folder, name.replace("batch", "result"))
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                n = len(json.load(f)["items"])
            a, _, b = check(r, quiet=True) if os.path.exists(r) else (0, n, "-")
            done, total = done + a, total + n
            print(f"{name}  읽은 자료 {a}/{n}  걸린 것 {b}")
    print(f"모두 {done}/{total}")


def _results(folder):
    for name in sorted(os.listdir(folder)):
        if re.match(r"result_\d+\.json$", name):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                res = json.load(f)
            for it in res["items"]:
                yield int(res["batch"]), it


def candidates(folder):
    """묶음이 달라 일 번호가 다르게 붙었지만 같은 일일 수 있는 짝을 찾아 <폴더>/candidates.json 에 쓴다. 같은 일인지는 두 자료를 읽고 정해 same.json 에 적는다"""
    evs = {}
    for b, it in _results(folder):
        for e in it.get("events") or []:
            v = evs.setdefault(e["key"], {"key": e["key"], "batch": b, "date": e["date"], "what": e["what"], "entry": e.get("entry") or "", "ids": set(), "names": set(), "items": []})
            v["ids"] |= {p["id"] for p in e.get("people") or [] if p.get("id")}
            v["names"] |= {squeeze(p["name"]) for p in e.get("people") or []}
            v["items"].append(it["no"])
            if len(e["date"]) > len(v["date"]):
                v["date"] = e["date"]
    grams = lambda s: {s[i:i + 2] for i in range(len(s) - 1)}
    rows = sorted(evs.values(), key=lambda v: v["date"])
    out = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if not b["date"].startswith(a["date"][:4]):
                break
            if a["batch"] == b["batch"] or "~" in a["date"] + b["date"]:
                continue
            short, long_ = sorted((a["date"], b["date"]), key=len)
            if not long_.startswith(short):
                continue
            who = (a["ids"] & b["ids"]) or (a["names"] & b["names"])
            ga, gb = grams(a["what"]), grams(b["what"])
            near = len(ga & gb) / max(1, len(ga | gb))
            same_day = a["date"] == b["date"] and len(a["date"]) == 10
            if (same_day and (who or (a["entry"] and a["entry"] == b["entry"]) or near >= 0.3)) or (who and near >= 0.2) or (a["entry"] and a["entry"] == b["entry"] and near >= 0.3):
                out.append({"a": {k: a[k] for k in ("key", "date", "what", "items")}, "b": {k: b[k] for k in ("key", "date", "what", "items")}, "same": None})
    with open(os.path.join(folder, "candidates.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"일 {len(evs)}개, 같은 일일 수 있는 짝 {len(out)}개 → candidates.json")


def people(folder):
    """사전 번호 없이 적힌 사람을 이름마다 모아 보인다. 자료 2건 이상에 나오면 이름 사전에 넣을지 본다"""
    seen = {}
    for _, it in _results(folder):
        for e in it.get("events") or []:
            for p in e.get("people") or []:
                if not p.get("id"):
                    seen.setdefault(squeeze(p["name"]), set()).add(it["no"])
    rows = sorted(seen.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    for n, nos in rows:
        if len(nos) > 1:
            print(f"{len(nos)}\t{n}\t{' '.join(map(str, sorted(nos)[:12]))}")
    print(f"사전 번호가 없는 이름 {len(rows)}개, 자료 2건 이상에 나오는 이름 {sum(1 for _, v in rows if len(v) > 1)}개")


def autoplace(path):
    """place 칸이 그 자료의 buildings 칸의 건물 이름만 늘어놓은 자료의 번호를 보인다. 이런 place 는 자료의 글이 아니어서 건물의 근거로 쓰지 않는다"""
    import building_link_rules as rules
    with open(path, encoding="utf-8") as f:
        items = json.load(f)["items"]
    out = []
    for c in items:
        rest = c.get("place") or ""
        for name in sorted({rules.short_name(b) for b in c.get("buildings") or [] if b in rules.BUILDINGS}, key=len, reverse=True):
            rest = rest.replace(name, "")
        if c.get("place") and c.get("buildings") and not rest.replace("·", "").strip():
            out.append(c["no"])
    print(" ".join(map(str, sorted(out))))
    print(f"자료 {len(items)}건 가운데 place 가 건물 연결의 이름뿐인 자료 {len(out)}건")
    return set(out)


TOPIC_KINDS = ("기관", "장소", "용어", "사건")


def _topic_dict():
    out = {}
    with open(names.DICT, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["구분"] in TOPIC_KINDS:
                out[r["번호"]] = (r["구분"], r["대표 이름"], r["설명"], "; ".join(x for x in (r["한자"], r["원어"], r["다른 이름"]) if x))
    return out


def topic_batch(folder):
    """기관·장소·용어·사건 단추를 읽고 가를 묶음을 만든다. 묶음은 일 표를 만들 때의 batch_NN.json 과 같은 자료이고,
    자료마다 지금 뷰어가 제목·요약의 낱말로 이어 놓은 이름(candidates)을 붙인다"""
    with open(os.path.join(ROOT, "viewer/data/search_names.json"), encoding="utf-8") as f:
        dic = json.load(f)
    td, total = _topic_dict(), 0
    for name in sorted(os.listdir(folder)):
        if not re.match(r"batch_\d+\.json$", name):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            b = json.load(f)
        for c in b["items"]:
            c["candidates"] = [{"id": i, "kind": td[i][0], "name": td[i][1], "desc": td[i][2]} for i in dic["contents"][c["id"]].get("t", []) if i in td]
            total += len(c["candidates"])
        with open(os.path.join(folder, name.replace("batch", "topicbatch")), "w", encoding="utf-8") as f:
            json.dump(b, f, ensure_ascii=False, indent=1)
    with open(os.path.join(folder, "사전_주제.tsv"), "w", encoding="utf-8") as f:
        f.write("번호\t구분\t이름\t다른 이름\t설명\n")
        for i, (kind, nm, desc, more) in td.items():
            f.write("\t".join([i, kind, nm, more, desc.replace("\t", " ")]) + "\n")
    print(f"가를 이름 {total}개, 사전의 기관·장소·용어·사건 {len(td)}개")


def topic_check(path, quiet=False):
    """기관·장소·용어·사건을 읽고 가른 결과 1묶음을 검사한다. 마지막 줄이 「자료 N/N, 걸린 것 0」이면 통과"""
    with open(path, encoding="utf-8") as f:
        res = json.load(f)
    with open(os.path.join(os.path.dirname(path), f"topicbatch_{int(res['batch']):02d}.json"), encoding="utf-8") as f:
        want = {c["id"]: c for c in json.load(f)["items"]}
    td, bad, seen, keep, drop, added = _topic_dict(), [], set(), 0, 0, 0
    for it in res["items"]:
        c = want.get(it.get("id"))
        if not c:
            bad.append(f"{it.get('no')}: 이 묶음에 없는 자료"); continue
        seen.add(it["id"])
        text, cand = item_text(c), {x["id"] for x in c["candidates"]}
        got = [t.get("id") for t in it.get("topics") or []]
        bad += [f"{c['no']}: 가르지 않은 이름 {i}" for i in cand if i not in got] + [f"{c['no']}: 두 번 적힌 이름 {i}" for i in set(got) if got.count(i) > 1]
        bad += [f"{c['no']}: 후보에 없는 이름 {i}(더할 이름은 add 에 적는다)" for i in got if i not in cand]
        def basis(t, who):
            q = squeeze(t.get("quote"))
            if not re.search(r"다\.?$", (t.get("how") or "").strip()) or len(t.get("how") or "") < 8:
                bad.append(f"{c['no']}: {who} how 가 완결된 문장이 아님")
            if not 8 <= len(q) <= 160 or q not in text:
                bad.append(f"{c['no']}: {who} 근거 문장이 자료의 글에 없거나 길이가 맞지 않음: {q[:40]}")
        for t in it.get("topics") or []:
            if t.get("keep") is True:
                keep += 1; basis(t, t["id"])
            elif t.get("keep") is False:
                drop += 1
                if len(t.get("why") or "") < 6:
                    bad.append(f"{c['no']}: {t.get('id')} 뗀 까닭(why)이 없음")
            else:
                bad.append(f"{c['no']}: {t.get('id')} keep 은 true·false")
        for t in it.get("add") or []:
            added += 1
            if t.get("id") not in td or t["id"] in cand:
                bad.append(f"{c['no']}: add 의 번호 {t.get('id')} 가 사전의 기관·장소·용어·사건이 아니거나 후보에 이미 있음")
            basis(t, f"add {t.get('id')}")
    bad += [f"{want[i]['no']}: 읽은 결과가 없음" for i in want if i not in seen]
    if not quiet:
        for b in bad:
            print(b)
        print(f"남긴 이름 {keep}개, 뗀 이름 {drop}개, 더한 이름 {added}개")
        print(f"자료 {len(seen)}/{len(want)}, 걸린 것 {len(bad)}")
    return len(seen), len(want), len(bad)


def topics_apply(folder):
    """읽고 가른 결과 16묶음을 저장소의 일 표에 넣는다. 자료마다 topics 칸에 남긴 이름과 더한 이름을 근거와 함께 적는다"""
    st, n = load(), 0
    for name in sorted(os.listdir(folder)):
        if not re.match(r"topicbatch_\d+\.json$", name):
            continue
        r = os.path.join(folder, name.replace("topicbatch", "topic"))
        if not os.path.exists(r) or topic_check(r, quiet=True)[2] or topic_check(r, quiet=True)[0] != topic_check(r, quiet=True)[1]:
            raise SystemExit(f"{name}: 결과가 없거나 검사에 걸려 넣지 않았다")
        with open(r, encoding="utf-8") as f:
            for it in json.load(f)["items"]:
                rows = [t for t in it.get("topics") or [] if t.get("keep")] + (it.get("add") or [])
                st["items"][it["id"]]["topics"] = [{"id": t["id"], "how": t["how"], "quote": squeeze(t["quote"])} for t in rows]
                n += len(rows)
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"자료 {sum(1 for v in st['items'].values() if 'topics' in v)}건에 이름 {n}개를 적음")


OTHER_KO = {"inscription": "표기·인장", "photo": "옛 사진", "building": "건물", "zone": "발굴 구역", "report": "주제 연구 보고서", "person": "인물 소개"}
NAMES_STORE = os.path.join(ROOT, "contents/item_names.json")


def _all_names():
    out = {}
    with open(names.DICT, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            out[r["번호"]] = (r["구분"], r["대표 이름"], r["설명"])
    return out


def names_batch(folder, dump):
    """이야기·기록이 아닌 자료(표기·인장, 옛 사진, 건물, 발굴 구역, 보고서, 인물 소개)의 이름 단추를 읽고 가를 묶음을 만든다.
    dump 는 python3 scripts/build_search_names.py --dump-others <파일> 이 쓴 것(자료마다의 글과 낱말로 이어진 이름)"""
    with open(dump, encoding="utf-8") as f:
        d = json.load(f)
    dic, group, size, n, total = _all_names(), [], 0, 0, 0
    def flush():
        nonlocal group, size, n
        if group:
            n += 1
            with open(os.path.join(folder, f"namebatch_{n:02d}.json"), "w", encoding="utf-8") as f:
                json.dump({"batch": n, "items": group}, f, ensure_ascii=False, indent=1)
            print(f"namebatch_{n:02d}.json 자료 {len(group)}건 {size}자 이름 {sum(len(x['candidates']) for x in group)}개 ({group[0]['key'].split(':')[0]} … {group[-1]['key'].split(':')[0]})")
        group, size = [], 0
    for k in sorted(d, key=lambda k: (list(OTHER_KO).index(k.split(":")[0]), k)):
        v = d[k]
        if not v["cand"]:
            continue
        cost = len(v["text"]) + 60 * len(v["cand"])
        if group and size + cost > 46000:
            flush()
        group.append({"key": k, "kind": OTHER_KO[k.split(":")[0]], "text": squeeze(v["text"]),
                      "candidates": [{"id": i, "kind": dic[i][0], "name": dic[i][1], "desc": dic[i][2]} for i in v["cand"]]})
        size += cost
        total += len(v["cand"])
    flush()
    print(f"묶음 {n}개, 가를 이름 {total}개")


def names_check(path, quiet=False):
    with open(path, encoding="utf-8") as f:
        res = json.load(f)
    with open(os.path.join(os.path.dirname(path), f"namebatch_{int(res['batch']):02d}.json"), encoding="utf-8") as f:
        want = {c["key"]: c for c in json.load(f)["items"]}
    bad, seen, keep, drop = [], set(), 0, 0
    for it in res["items"]:
        c = want.get(it.get("key"))
        if not c:
            bad.append(f"{it.get('key')}: 이 묶음에 없는 자료"); continue
        seen.add(it["key"])
        cand = {x["id"] for x in c["candidates"]}
        got = [t.get("id") for t in it.get("names") or []]
        bad += [f"{c['key']}: 가르지 않은 이름 {i}" for i in cand if i not in got] + [f"{c['key']}: 두 번 적힌 이름 {i}" for i in set(got) if got.count(i) > 1]
        bad += [f"{c['key']}: 후보에 없는 이름 {i}" for i in got if i not in cand]
        for t in it.get("names") or []:
            if t.get("keep") is True:
                keep += 1
                q = squeeze(t.get("quote"))
                if not re.search(r"다\.?$", (t.get("how") or "").strip()) or len(t.get("how") or "") < 8:
                    bad.append(f"{c['key']}: {t['id']} how 가 완결된 문장이 아님")
                if not 6 <= len(q) <= 160 or q not in c["text"]:
                    bad.append(f"{c['key']}: {t['id']} 근거 문장이 자료의 글에 없거나 길이가 맞지 않음: {q[:40]}")
            elif t.get("keep") is False:
                drop += 1
                if len(t.get("why") or "") < 6:
                    bad.append(f"{c['key']}: {t.get('id')} 뗀 까닭(why)이 없음")
            else:
                bad.append(f"{c['key']}: {t.get('id')} keep 은 true·false")
    bad += [f"{k}: 읽은 결과가 없음" for k in want if k not in seen]
    if not quiet:
        for b in bad:
            print(b)
        print(f"남긴 이름 {keep}개, 뗀 이름 {drop}개")
        print(f"자료 {len(seen)}/{len(want)}, 걸린 것 {len(bad)}")
    return len(seen), len(want), len(bad)


def names_apply(folder):
    """읽고 가른 결과를 contents/item_names.json 에 넣는다. 빌드(build_search_names.py)는 여기 적힌 자료에 대해 낱말로 찾은 이름을 쓰지 않는다"""
    items, n = {}, 0
    for name in sorted(os.listdir(folder)):
        if not re.match(r"namebatch_\d+\.json$", name):
            continue
        r = os.path.join(folder, name.replace("namebatch", "name"))
        if not os.path.exists(r) or names_check(r, quiet=True)[2] or names_check(r, quiet=True)[0] != names_check(r, quiet=True)[1]:
            raise SystemExit(f"{name}: 결과가 없거나 검사에 걸려 넣지 않았다")
        with open(r, encoding="utf-8") as f:
            for it in json.load(f)["items"]:
                items[it["key"]] = [{"id": t["id"], "how": t["how"], "quote": squeeze(t["quote"])} for t in it["names"] if t.get("keep")]
                n += len(items[it["key"]])
    add = os.path.join(folder, "name_add.json")
    if os.path.exists(add):
        # 낱말로 찾은 후보에 없던 이름(글에는 다른 모양으로 적힌 것)을 글을 읽고 더한 것. 근거 문장이 그 자료의 글에 있어야 한다
        with open(os.path.join(folder, "others_dump.json"), encoding="utf-8") as f:
            dump = json.load(f)
        dic = _all_names()
        with open(add, encoding="utf-8") as f:
            for t in json.load(f)["add"]:
                q = squeeze(t["quote"])
                if t["id"] not in dic or q not in squeeze(dump[t["key"]]["text"]) or not re.search(r"다\.?$", t["how"].strip()):
                    raise SystemExit(f"name_add.json: {t['key']} {t['id']} 없는 번호이거나 근거 문장이 글에 없음")
                if all(x["id"] != t["id"] for x in items.setdefault(t["key"], [])):
                    items[t["key"]].append({"id": t["id"], "how": t["how"], "quote": q})
                    n += 1
    note = ("이야기·기록이 아닌 자료(표기·인장 inscription, 옛 사진 photo, 건물 building, 발굴 구역 zone, 보고서 report, 인물 소개 person)마다, 그 자료의 글을 읽고 그 자료가 실제로 다루는 이름만 적은 것. "
            "how 는 그 자료가 그 대상에 대해 말하는 것, quote 는 그 자료의 글에서 옮긴 근거 문장. 여기 적힌 자료는 낱말로 찾은 이름을 쓰지 않는다(기준문서/자료연결_기준.md)")
    with open(NAMES_STORE, "w", encoding="utf-8") as f:
        json.dump({"설명": note, "items": items}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"자료 {len(items)}건에 이름 {n}개를 적음 → contents/item_names.json")


STORE = os.path.join(ROOT, "contents/item_events.json")
NOTE = ("자료마다 그 자료가 말하는 일. 자료를 처음부터 끝까지 읽고 적는다(기준문서/자료연결_기준.md). events 는 일(날짜 date, 무슨 일 what, 건물 buildings, 이름 사전의 사건 entry), "
        "items 는 자료마다의 일(event 일 번호, when 그때·뒤, what 그 자료가 그 일을 적은 문장, quote 근거 문장, people 사람과 한 일)과 그림에 찍힌 사람(images), 일을 말하지 않는 자료의 까닭(none). "
        "새 자료를 더하면 여기에 적고 python3 scripts/item_events.py verify 를 돌린다")


def merge(folder):
    """묶음 결과를 합쳐 contents/item_events.json 을 만든다. <폴더>/same.json 은 묶음이 달라 번호가 다르게 붙은 같은 일의 묶음([[key, key…]…])"""
    rows, bad = [], 0
    for name in sorted(os.listdir(folder)):
        if re.match(r"batch_\d+\.json$", name):
            r = os.path.join(folder, name.replace("batch", "result"))
            if not os.path.exists(r) or check(r, quiet=True)[2] or check(r, quiet=True)[0] != check(r, quiet=True)[1]:
                print(f"{name}: 결과가 없거나 검사에 걸림"); bad += 1; continue
            with open(r, encoding="utf-8") as f:
                rows += json.load(f)["items"]
    if bad:
        raise SystemExit("읽지 않은 묶음이 있어 만들지 않았다")
    up = {}
    def root(k):
        while up.get(k, k) != k:
            k = up[k]
        return k
    same = os.path.join(folder, "same.json")
    if os.path.exists(same):
        with open(same, encoding="utf-8") as f:
            for g in json.load(f):
                for k in g[1:]:
                    up[root(k)] = root(g[0])
    known = set()
    groups = {}
    for it in rows:
        for e in it.get("events") or []:
            known.add(e["key"])
            groups.setdefault(root(e["key"]), []).append(e)
    lost = [k for k in up if k not in known]
    if lost:
        raise SystemExit(f"same.json 에 없는 일 번호: {lost[:10]}")
    old = {}
    if os.path.exists(STORE):
        with open(STORE, encoding="utf-8") as f:
            old = {(v["date"], v["what"]): k for k, v in json.load(f)["events"].items()}
    events, ids, n = {}, {}, max([int(v[1:]) for v in old.values()] or [0])
    def head(g):  # 그때의 기록 가운데 사람을 가장 많이 적은 줄, 그다음은 가장 짧은 문장을 일의 이름으로 쓰고, 날짜는 가장 자세한 것을 쓴다
        first = sorted(g, key=lambda e: (e["when"] != "그때", -len(e.get("people") or []), len(e["what"]), e["what"]))[0]
        return {"date": sorted((e["date"] for e in g), key=len)[-1], "what": first["what"],
                "buildings": sorted({b for e in g for b in e.get("buildings") or []}), "entry": next((e["entry"] for e in g if e.get("entry")), "")}
    for k, g in sorted(groups.items(), key=lambda kv: (head(kv[1])["date"], head(kv[1])["what"])):
        h = head(g)
        days = {e["date"] for e in g if len(e["date"]) == 10}
        if len(days) > 1:
            print(f"같은 일로 묶였는데 날이 다름: {k} {sorted(days)} {h['what'][:30]}"); bad += 1
        i = old.pop((h["date"], h["what"]), None)  # 앞에 붙인 번호는 1번만 다시 쓴다. 날짜와 문장이 같은 다른 일이 한 번호로 합쳐지지 않게 한다
        if not i:
            n += 1
            i = f"V{n:05d}"
        ids[k], events[i] = i, h
    if bad:
        raise SystemExit("고칠 것이 있어 만들지 않았다")
    items = {}
    for it in rows:
        v = {}
        if it.get("events"):
            v["events"] = [{"event": ids[root(e["key"])], "when": e["when"], "what": e["what"], "quote": squeeze(e["quote"]),
                            "people": [{"name": squeeze(p["name"]), "id": p.get("id") or "", "did": p["did"], "quote": squeeze(p["quote"])} for p in e.get("people") or []]} for e in it["events"]]
        imgs = [{"k": g["k"], "people": [{"name": p.get("name", ""), "id": p.get("id") or "", "where": p.get("where", ""), "quote": squeeze(p.get("quote"))} for p in g.get("people") or []],
                 "event": ids[root(g["event"])] if g.get("event") else ""} for g in it.get("images") or []]
        if imgs:
            v["images"] = imgs
        if not it.get("events"):
            v["none"] = it["none"]
        if it.get("unsure"):
            v["unsure"] = it["unsure"]
        items[it["id"]] = v
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump({"설명": NOTE, "events": events, "items": items}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"일 {len(events)}개, 자료 {len(items)}건, 일이 없는 자료 {sum(1 for v in items.values() if 'none' in v)}건 → contents/item_events.json")


def load():
    with open(STORE, encoding="utf-8") as f:
        return json.load(f)


def fold(paths):
    """저장소의 일 표에서, 한 사람의 같은 일이 여러 줄로 갈라진 것을 한 번호로 묶는다.
    파일은 [{"person": 사전 번호, "keep": 남길 일 번호, "fold": [묶어 넣을 일 번호…], "why": 까닭}…].
    묶음은 그 사람에게만 건다. 여러 사람이 함께 나오는 일(직원록, 한꺼번에 낸 발령)은 그 사람의 줄만 keep 으로 옮기고 다른 사람의 줄은 그대로 둔다"""
    st = load()
    ev = st["events"]
    moved = split = skipped = 0
    for path in paths:
        with open(path, encoding="utf-8") as f:
            groups = json.load(f)
        for g in groups:
            keep, who = g["keep"], g["person"]
            if keep not in ev:
                skipped += 1
                continue
            for k in g["fold"]:
                if k == keep or k not in ev:
                    skipped += k != keep
                    continue
                for v in st["items"].values():
                    rows = v.get("events") or []
                    for e in list(rows):
                        if e["event"] != k:
                            continue
                        mine = [p for p in e["people"] if p["id"] == who]
                        if not mine:
                            continue
                        if len(mine) == len(e["people"]):  # 그 사람만 나오는 줄은 줄째로 옮긴다
                            e["event"] = keep
                            moved += 1
                        else:  # 다른 사람도 나오는 줄은 그 사람만 떼어 keep 의 줄로 옮긴다
                            e["people"] = [p for p in e["people"] if p["id"] != who]
                            rows.append({"event": keep, "when": e["when"], "what": e["what"], "quote": e["quote"], "people": mine})
                            split += 1
    for v in st["items"].values():
        seen = {}
        for e in v.get("events") or []:
            if e["event"] in seen:  # 한 자료가 같은 일을 두 줄로 적게 되면 한 줄로 합치고 사람을 모은다
                first = seen[e["event"]]
                first["people"] += [p for p in e["people"] if (p["id"] or p["name"]) not in {(q["id"] or q["name"]) for q in first["people"]}]
            else:
                seen[e["event"]] = e
        if v.get("events"):
            v["events"] = list(seen.values())
    used = {e["event"] for v in st["items"].values() for e in v.get("events") or []}
    gone = [k for k in ev if k not in used]
    for v in st["items"].values():
        for g in v.get("images") or []:
            if g.get("event") in gone:
                g["event"] = ""
    for k in gone:
        del ev[k]
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"줄째로 옮긴 것 {moved}줄, 그 사람만 떼어 옮긴 것 {split}줄, 없는 번호여서 건너뛴 것 {skipped}개, 말하는 자료가 없어져 지운 일 {len(gone)}개, 남은 일 {len(ev)}개")


def verify(quiet=False):
    """저장소의 일 표를 검사한다. 읽지 않은 자료, 글에 없는 근거 문장, 없는 번호가 있으면 걸린다. 빌드(build_search_names.py)가 부른다"""
    st, dic, bad = load(), dictionary(), []
    cs = {c["id"]: c for c in contents()}
    used = set()
    for cid, c in cs.items():
        v = st["items"].get(cid)
        if v is None:
            bad.append(f"읽지 않은 자료: {c['no']} {c['title'][:40]}"); continue
        text = item_text(c)
        if not v.get("events") and len(v.get("none") or "") < 8:
            bad.append(f"{c['no']}: 일도 없고 none 의 까닭도 없음")
        for e in v.get("events") or []:
            used.add(e["event"])
            if e["event"] not in st["events"]:
                bad.append(f"{c['no']}: 없는 일 번호 {e['event']}")
            if e.get("when") not in ("그때", "뒤"):
                bad.append(f"{c['no']}: when 은 그때·뒤")
            for q, who in [(e.get("quote"), "일")] + [(p.get("quote"), p.get("name")) for p in e.get("people") or []]:
                if squeeze(q) not in text or len(squeeze(q)) < 8:
                    bad.append(f"{c['no']}: {who} 근거 문장이 자료의 글에 없음: {squeeze(q)[:40]}")
            for p in e.get("people") or []:
                if p.get("id") and dic.get(p["id"], ("",))[0] != "인물":
                    bad.append(f"{c['no']}: 인물이 아닌 번호 {p['id']}")
        for t in v.get("topics") or []:
            if squeeze(t.get("quote")) not in text:
                bad.append(f"{c['no']}: 이름 {t['id']} 의 근거 문장이 자료의 글에 없음")
        for g in v.get("images") or []:
            if g["k"] >= len(c.get("images") or []):
                bad.append(f"{c['no']}: 없는 그림 차례 {g['k']}")
            bad += [f"{c['no']}: 그림 속 인물이 아닌 번호 {p['id']}" for p in g.get("people") or [] if p.get("id") and dic.get(p["id"], ("",))[0] != "인물"]
    bad += [f"뷰어에 없는 자료: {cid}" for cid in st["items"] if cid not in cs]
    for i, e in st["events"].items():
        if not DATE.match(e["date"]):
            bad.append(f"{i}: 날짜 모양 {e['date']}")
        bad += [f"{i}: 없는 건물 번호 {b}" for b in e.get("buildings") or [] if dic.get(b, ("",))[0] != "건물"]
        if e.get("entry") and dic.get(e["entry"], ("",))[0] != "사건":
            bad.append(f"{i}: 사건이 아닌 번호 {e['entry']}")
        if i not in used:
            bad.append(f"{i}: 이 일을 말하는 자료가 없음")
    if not quiet:
        for b in bad:
            print(b)
        print(f"읽고 적은 자료 {len(set(st['items']) & set(cs))}/{len(cs)}, 일 {len(st['events'])}개, 걸린 것 {len(bad)}")
    return bad


if __name__ == "__main__":
    cmd, arg = (sys.argv[1:] + ["", ""])[:2]
    if cmd == "names-batch" and arg:
        names_batch(arg, sys.argv[3])
    elif cmd == "names-check" and arg:
        sys.exit(1 if names_check(arg)[2] else 0)
    elif cmd == "names" and arg:
        names_apply(arg)
    elif cmd == "topic-batch" and arg:
        topic_batch(arg)
    elif cmd == "topic-check" and arg:
        sys.exit(1 if topic_check(arg)[2] else 0)
    elif cmd == "topics" and arg:
        topics_apply(arg)
    elif cmd == "fold" and arg:
        fold(sys.argv[2:])
    elif cmd == "merge" and arg:
        merge(arg)
    elif cmd == "autoplace" and arg:
        autoplace(arg)
    elif cmd == "candidates" and arg:
        candidates(arg)
    elif cmd == "people" and arg:
        people(arg)
    elif cmd == "verify":
        sys.exit(1 if verify() else 0)
    elif cmd == "batch" and arg:
        batch(arg)
    elif cmd == "check" and arg:
        sys.exit(1 if check(arg)[2] else 0)
    elif cmd == "status" and arg:
        status(arg)
    else:
        print(__doc__)
