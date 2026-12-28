#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""자료 연결 DB. 이야기·기록, 보고서, 인물 소개, 표기·인장, 옛 사진, 건물, 발굴 구역과 이름 사전의 대상을 한곳에서 잇는다.

뷰어 화면에 나오는 연결과 같은 자료로 만든다. 원본(여기서만 고친다):
  main 작업 폴더의 자료목록/이름사전.csv(사람·사건·기관·장소·용어·소장처), 콘텐츠_분야분류.csv(자료마다의 사건·인물·주제·빼는 이름),
  이 저장소의 contents/ 안 link_exclusions.json(잇지 않을 것), building_links.json·building_places.json(건물),
  item_links.json(같은 사진·도면·책), image_people.json(그림마다 찍힌 사람).
  원본을 고친 뒤 scripts/build_search_names.py 를 돌리고 이 스크립트를 돌린다. DB 파일은 만드는 것이라 고치지 않고 커밋하지 않는다.

  python3 scripts/link_db.py build              out/link_db/links.sqlite 를 만들고, 끊긴 연결이나 이어지지 않은 자료가 있으면 멈춘다
  python3 scripts/link_db.py show 지석영         그 이름에 이어진 자료를 모두 보인다. 자료 번호(content:… building:… 이야기·기록은 번호 숫자)도 된다
  python3 scripts/link_db.py table              종류마다의 연결 수
  python3 scripts/link_db.py gaps [대상 이름]     보고서와 인물 소개에 쓰이지 않은 자료를 찾는다
  python3 scripts/link_db.py sql "select …"      DB에 바로 묻는다. 표는 node, alias, link, image
사람과 사건의 연결은 일 표(contents/item_events.json, scripts/item_events.py)에서 나온다. 자료 → 「말하는 일」 → 일 → 「한 사람」 → 사람의 차례로 이어진다.
"""
import json, os, re, sqlite3, sys
import names

ROOT = names.ROOT
DB = os.path.join(ROOT, "out/link_db/links.sqlite")
SCHEMA = """
create table node(id text primary key, kind text, no int, title text, date text, body text);
create table alias(node text, name text, vague int);
create table link(src text, rel text, dst text, basis text, primary key(src, rel, dst));
create table image(path text primary key, node text);
create index l1 on link(dst); create index a1 on alias(name);
"""
KIND = {"content": "이야기·기록", "report": "보고서", "person": "인물 소개", "inscription": "표기·인장", "photo": "옛 사진", "building": "건물", "zone": "발굴 구역"}


def load(name):
    with open(os.path.join(ROOT, "viewer/data", name + ".json"), encoding="utf-8") as f:
        return json.load(f)


def text(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def build():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    tmp = DB + ".new"  # 다 만들고 검사를 통과한 뒤에 바꾼다
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    db.executescript(SCHEMA)
    node = lambda i, k, no, t, d, b: db.execute("insert into node values(?,?,?,?,?,?)", (i, k, no, t, d, b))
    link = lambda s, r, d, b="": db.execute("insert or ignore into link values(?,?,?,?)", (s, r, d, b))
    dic, contents, reports = load("search_names"), load("contents")["items"], load("reports")["items"]
    insc, rel, photos = load("inscriptions")["items"], load("people_relations"), load("photo_presets")
    buildings, zones = [b for b in load("buildings") if b.get("category") != "context"], load("excavation_zones")["zones"]
    j = lambda x, ks: text(" ".join(str(x.get(k) or "") for k in ks))

    for e in dic["names"]:
        node("name:" + e["id"], e["kind"], None, e["name"], None, e["desc"])
        db.executemany("insert into alias values(?,?,?)", [("name:" + e["id"], n, 0) for n in e["names"]] + [("name:" + e["id"], n, 1) for n in e["vague"]])
        for l in e["links"]:
            k, i = l.split(":", 1)
            link("name:" + e["id"], "이 대상을 다룬 글", {"people": "person"}.get(k, k) + ":" + i)
    for c in contents:
        i = "content:" + c["id"]
        node(i, KIND["content"], c["no"], c["title"], c["date"], j(c, ("title", "original", "summary", "excerpt", "excerptKo", "look")))
        db.executemany("insert or ignore into image values(?,?)", [(p, i) for p in c.get("images") or []])
        for b in c["buildings"]:
            link(i, "건물", "building:" + b)
        if c.get("presetId"):
            link(i, "합친 옛 사진", "photo:" + c["presetId"])
        v = dic["contents"][c["id"]]
        for q, why in (("r", "사건·인물"), ("t", "제목·요약·주제"), ("m", "원문·출처")):
            for n in v.get(q, []):
                link(i, "나오는 이름", "name:" + n, why)
        for s in dic["images"].get(c["id"], []):
            for p, where in s["p"]:
                link(i, "찍힌 사람", "name:" + p, f"{c['images'][s['k']]} {where}".strip())
    for r in reports:
        i = "report:" + r["id"]
        node(i, KIND["report"], r["no"], r["title"], r["period"], text(r["title"] + " " + r["summary"] + " " + r["bodyHtml"]))
        for x in r["itemIds"]:
            link(i, "근거 자료", "content:" + x)
        for x in r["relatedIds"]:
            link(i, "함께 볼 자료", "content:" + x)
        for b in r["buildings"]:
            link(i, "건물", "building:" + b)
    for x in insc:
        i = "inscription:" + x["id"]
        node(i, KIND["inscription"], x["no"], x["title"], x["date"], j(x, ("title", "inscription", "story", "readingNote", "excerpt")))
        for b in x["buildings"]:
            link(i, "건물", "building:" + b)
        for y in x.get("relatedIds") or []:
            link(i, "견줄 표기", "inscription:" + y)
        if x.get("contentId"):
            link(i, "같은 자료", "content:" + x["contentId"])
    for p in photos:
        i = "photo:" + p["id"]
        node(i, KIND["photo"], None, p["title"], str(p.get("year") or ""), text(" ".join([p["title"], p.get("source") or "", *(p.get("visibleLandmarks") or [])])))
        for b in dic["photoBuildings"][p["id"]]:
            link(i, "건물", "building:" + b)
    for b in buildings:
        node("building:" + b["id"], KIND["building"], None, b["name"], str(b.get("builtText") or ""), j(b, ("name", "note", "source")))
    for z in zones:
        node("zone:" + z["id"], KIND["zone"], z["num"], z["title"], z["period"], j(z, ("title", "org", "report", "loc", "findings")))
    for p in rel["people"]:
        i = "person:" + p["id"]
        node(i, KIND["person"], None, p["name"], p["life"], text(" ".join([p["name"], p["role"], (p.get("intro") or [""])[0], *(f[0] for f in p["facts"])])))
        for k, v in set(re.findall(r'"([cr]):([^"]+)"', json.dumps([p.get("intro"), p["facts"]], ensure_ascii=False))):
            link(i, "근거 자료", {"c": "content:", "r": "report:"}[k] + v)
        for m in p.get("mentions") or []:
            link(i, "나오는 자료", "content:" + m)
        if p.get("card"):
            link(i, "같은 자료", "content:" + p["card"])
    for l in rel["links"]:
        link("person:" + l["a"], "인물 관계", "person:" + l["b"], l["text"])
    for k, v in dic["items"].items():
        for n in v:
            link(k, "나오는 이름", "name:" + n)
    # 일 표(contents/item_events.json): 자료가 말하는 일, 그 일을 한 사람, 일어난 건물, 그 일이 드는 사건
    for k, e in dic.get("events", {}).items():
        node("event:" + k, "일", None, e["w"], e["d"], e["w"])
        for b in e.get("b", []):
            link("event:" + k, "일어난 건물", "building:" + b)
        if e.get("e"):
            link("event:" + k, "드는 사건", "name:" + e["e"])
    for cid, v in dic.get("itemEvents", {}).items():
        for ev, primary, quote, who, *_ in v.get("v", []):
            link("content:" + cid, "말하는 일" if primary else "뒤에 돌아본 일", "event:" + ev, quote)
            for name, pid, did in who:
                if pid:
                    link("event:" + ev, "한 사람", "name:" + pid, f"{name}: {did}")
    no_event = {"content:" + c for c, v in dic.get("itemEvents", {}).items() if "n" in v}  # 읽었고 일을 말하지 않는 자료. 까닭이 일 표에 적혀 있다
    for z, v in dic["zoneBuildings"].items():
        for b in v:
            link("zone:" + z, "구역에 드는 건물", "building:" + b)

    def ring(ids, r, why=""):
        for a in ids:
            for b in ids:
                if a < b:
                    link(a, r, b, why)
    for g in dic["sameBuildings"]:
        ring(["building:" + x for x in g], "같은 건물")
    for d, g in dic["days"]:
        ring(["content:" + x for x in g], "같은 날", d)
    for t, g in dic["books"]:
        ring(["content:" + x for x in g], "같은 책", t)
    for a, b, why in dic["pairs"]:
        link(a, "같은 사진·도면·책", b, why)
    # 끊긴 연결과 이어지지 않은 자료가 하나라도 있으면 만들지 않는다
    broken = db.execute("select src, rel, dst from link where src not in (select id from node) or dst not in (select id from node)").fetchall()
    alone = db.execute("""select id, title from node where kind in ({}) and id not in (select src from link where dst not in (select id from node where kind='소장처'))
        and id not in (select dst from link)""".format(",".join(repr(k) for k in KIND.values()))).fetchall()
    # 이름만으로 이어진 자료는 그 이름이 다른 자료에도 있어야 다른 자료로 갈 수 있다
    dead = db.execute("""select n.id, n.title from node n where n.kind in ({}) and not exists (select 1 from link a where (a.src=n.id or a.dst=n.id) and a.rel<>'나오는 이름')
        and not exists (select 1 from link a join link b on b.dst=a.dst and b.src<>a.src where a.src=n.id and a.rel='나오는 이름' and b.rel='나오는 이름')""".format(",".join(repr(k) for k in KIND.values()))).fetchall()
    alone, dead = ([r for r in x if r[0] not in no_event] for x in (alone, dead))
    if broken or alone or dead:
        raise SystemExit(f"끊긴 연결 {len(broken)}: {broken[:10]}\n이어지지 않은 자료 {len(alone)}: {alone[:10]}\n다른 자료로 갈 길이 없는 자료 {len(dead)}: {dead[:10]}")
    db.commit()
    os.replace(tmp, DB)
    q = lambda s: db.execute(s).fetchone()[0]
    print(json.dumps({"자료": q("select count(*) from node where id not like 'name:%'"), "이름": q("select count(*) from node where id like 'name:%'"), "연결": q("select count(*) from link"),
                      "끊긴 연결": 0, "이어지지 않은 자료": 0}, ensure_ascii=False))


def find(db, q):
    if q.isdigit():
        r = db.execute("select id, title from node where kind='이야기·기록' and no=?", (int(q),)).fetchone()
    else:
        r = db.execute("select id, title from node where id=?", (q,)).fetchone() or db.execute(
            "select distinct n.id, n.title from node n join alias a on a.node=n.id where a.name=? order by n.title=? desc, a.vague", (q, q)).fetchone()
    if not r:
        raise SystemExit(f"사전에 없는 이름이나 번호: {q}")
    return r


def show(db, q):
    i, title = find(db, q)
    print("##", i, title)
    for rel, kind, no, t, basis in db.execute("""select l.rel, n.kind, n.no, n.title, l.basis from link l join node n on n.id=case when l.src=? then l.dst else l.src end
            where l.src=? or l.dst=? order by n.kind, l.rel, n.date""", (i, i, i)):
        print(f"  [{kind}] {no or ''} {t} ({rel}{' · ' + basis if basis else ''})")


def table(db):
    for r in db.execute("""select a.kind, l.rel, b.kind, count(*) from link l join node a on a.id=l.src join node b on b.id=l.dst group by 1, 2, 3 order by 1, 2, 4 desc"""):
        print(" | ".join(str(x) for x in r))


GAPS = {
    "보고서의 주인공이 나오는 이야기·기록인데 그 보고서가 쓰지도 함께 보이지도 않음": """
      select e.title, i.no, i.title from link o join node e on e.id=o.src and e.id like 'name:%' join link m on m.dst=e.id and m.rel='나오는 이름' join node i on i.id=m.src and i.kind='이야기·기록'
      where o.dst like 'report:%' and not exists(select 1 from link c where c.src=o.dst and c.dst=i.id) {w}""",
    "인물 소개가 있는 사람이 나오는 이야기·기록인데 인물 소개의 근거나 나오는 자료에 없음(화면에는 이름으로 이어져 나온다)": """
      select e.title, i.no, i.title from link o join node e on e.id=o.src and e.id like 'name:%' join link m on m.dst=e.id and m.rel='나오는 이름' join node i on i.id=m.src and i.kind='이야기·기록'
      where o.dst like 'person:%' and not exists(select 1 from link c where c.src=o.dst and c.dst=i.id) {w}""",
}


def gaps(db, q=None):
    w, a = ("and e.id=?", (find(db, q)[0],)) if q else ("", ())
    for t, s in GAPS.items():
        rows = db.execute(s.format(w=w) + " order by e.title", a).fetchall()
        print(f"\n# {t}: {len(rows)}")
        for r in rows:
            print("  ", " | ".join(str(x)[:90] for x in r))


if __name__ == "__main__":
    cmd, arg = (sys.argv[1:] + ["", ""])[:2]
    if cmd == "build":
        build()
    elif cmd in ("show", "gaps", "sql", "table"):
        db = sqlite3.connect(DB)
        if cmd == "sql":
            for r in db.execute(arg):
                print(" | ".join(str(x) for x in r))
        elif cmd == "table":
            table(db)
        else:
            show(db, arg) if cmd == "show" else gaps(db, arg or None)
    else:
        print(__doc__)
