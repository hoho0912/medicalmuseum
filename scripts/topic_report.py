#!/usr/bin/env python3
"""주제 연구 보고서(contents/reports/*.md)를 읽고, 작성 기준에 맞는지 보고, 뷰어용 HTML로 바꾼다.

작성 기준은 기준문서/주제연구보고서_작성기준.md 에만 있다. 이 파일은 그 기준 가운데 글자로 확인할 수 있는 것을 검사한다.
글이 「왜」에 실제로 답하는지는 이 검사가 알 수 없다. 그것은 기준 6절의 읽어 보기로 확인한다.

쓰는 법:
  python3 scripts/topic_report.py --check contents/reports/<파일>.md
"""
import argparse
import glob
import html
import json
import os
import re
import sys
import unicodedata

import reader_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(ROOT, "contents/reports")
STANDARD = "기준문서/주제연구보고서_작성기준.md"

# 기준 2절: 주제의 종류마다 첫째 절과 둘째 절의 제목
KIND_HEADS = {
    "인물": ("병원과의 관계", "있었던 일"),
    "사건": ("배경", "경과"),
    "제도": ("뜻", "병원에서 쓰인 방식"),
    "장소": ("장소 소개", "바뀐 과정"),
}
HEAD_MEANING = "이 기록으로 알 수 있는 것"
HEAD_DIFFER = "기록이 서로 다른 점"
HEAD_UNKNOWN = "아직 모르는 것"
REQUIRED = ("id", "kind", "topic", "searchWords", "title", "period", "date", "answer")
OPTIONAL = ("related",)

CITE = re.compile(r"\[\[([A-Za-z0-9_\-]+)\]\]")
# 기준 1절: 조사 묶음은 주제가 아니다
BATCH_TITLE = re.compile(r"\d+차|\d+건|\d+선|자료 ?목록|자료 ?종합|보완 ?조사|컬렉션|큐레이션|아카이브")
# 기준 3절·4절: 보고서 제목과 절 제목은 이름을 붙이듯 쓰고 묻는 문장으로 쓰지 않는다
QUESTION = re.compile(r"(?:[?？]|나|까|는가|은가|인가|한가|던가)$")
# 기준 3절: 답 칸에는 답을 적는다. 보고서를 소개하는 말은 답이 아니다
ABOUT_REPORT = re.compile(r"보고서|정리(?:한|했)|종합(?:한|했)|수록|\d+건|\d+장")


def parse(path):
    text = unicodedata.normalize("NFC", open(path, encoding="utf-8").read())
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise SystemExit(f"{path}: 맨 위에 --- 로 묶은 머리 칸이 없습니다. {STANDARD} 3절을 봅니다.")
    meta, last = {}, None
    for line in m.group(1).split("\n"):
        k = re.match(r"^([A-Za-z]+):\s*(.*)$", line)
        if k:
            last = k.group(1)
            meta[last] = k.group(2).strip()
        elif last and line.strip():
            meta[last] = f"{meta[last]} {line.strip()}".strip()
    sections, head = [], None
    for line in m.group(2).split("\n"):
        h = re.match(r"^##\s+(.+)$", line)
        if h:
            head = h.group(1).strip()
            sections.append([head, []])
        elif head is None:
            if line.strip():
                sections.append(["", [line]])
                head = ""
        else:
            sections[-1][1].append(line)
    return meta, [(h, "\n".join(b).strip()) for h, b in sections]


def blocks(body):
    """빈 줄로 나뉜 덩어리. 목록은 한 줄씩 가른다."""
    out = []
    for b in re.split(r"\n\s*\n", body):
        lines = [x for x in b.split("\n") if x.strip()]
        if not lines:
            continue
        if all(re.match(r"^\s*[-*]\s", x) for x in lines):
            out += [("li", re.sub(r"^\s*[-*]\s+", "", x)) for x in lines]
        elif lines[0].lstrip().startswith("|"):
            out.append(("table", "\n".join(lines)))
        elif lines[0].startswith("###"):
            out.append(("h3", lines[0].lstrip("# ").strip()))
            if lines[1:]:
                out.append(("p", " ".join(x.strip() for x in lines[1:])))
        else:
            out.append(("p", " ".join(x.strip() for x in lines)))
    return out


def fold(s):
    return re.sub(r"\s+", "", s).lower()


def validate(path, meta, sections, content_ids, others=()):
    e = []
    add = lambda sec, msg: e.append(f"[기준 {sec}절] {msg}")
    for k in REQUIRED:
        if not meta.get(k):
            add(3, f"머리 칸 「{k}」가 비어 있습니다.")
    for k in meta:
        if k not in REQUIRED + OPTIONAL:
            add(3, f"머리 칸 「{k}」는 기준에 없는 칸입니다.")
    if e:
        return e
    if not re.fullmatch(r"report_[a-z0-9_]+", meta["id"]):
        add(3, "id는 report_ 로 시작하는 영문 소문자·숫자·밑줄입니다.")
    if meta["kind"] not in KIND_HEADS:
        add(2, f"종류 「{meta['kind']}」가 없습니다. {'·'.join(KIND_HEADS)} 가운데서 고릅니다.")
        return e
    if BATCH_TITLE.search(meta["title"] + " " + meta["topic"]):
        add(1, f"제목이나 주제에 조사 묶음을 가리키는 말이 있습니다: 「{BATCH_TITLE.search(meta['title'] + ' ' + meta['topic']).group(0)}」")
    words = [w.strip() for w in meta["searchWords"].split(",") if w.strip()]
    names = [meta["topic"]] + words
    if not any(fold(w) in fold(meta["title"]) for w in names):
        add(3, "제목에 주제 이름이 없습니다.")
    if QUESTION.search(meta["title"].strip()):
        add(3, f"제목이 묻는 문장입니다: 「{meta['title']}」. 주제의 이름으로 씁니다.")
    if not any(fold(w) in fold(meta["answer"]) for w in names):
        add(3, "답(answer)에 주제 이름이 없습니다. 검색한 사람은 이 칸만 먼저 읽습니다.")
    m = ABOUT_REPORT.search(meta["answer"])
    if m:
        add(3, f"답(answer)이 보고서를 소개하고 있습니다: 「{m.group(0)}」. 물음의 답을 적습니다.")
    if CITE.search(meta["answer"]):
        add(3, "답(answer)에는 근거 표시를 넣지 않습니다. 같은 내용을 본문 첫째 절에 근거와 함께 적습니다.")

    want = [*KIND_HEADS[meta["kind"]], HEAD_MEANING, HEAD_DIFFER, HEAD_UNKNOWN]
    got = [h for h, _ in sections]
    need = [h for h in want if h != HEAD_DIFFER or HEAD_DIFFER in got]
    if got != need:
        add(4, f"절의 제목과 차례가 다릅니다. 있어야 할 것: {need} / 지금: {got}")
        return e

    cited, table_len, text_len = [], 0, 0
    for h, body in sections:
        bl = blocks(body)
        if not bl:
            add(4, f"「{h}」 절이 비어 있습니다.")
        for kind, t in bl:
            if kind == "h3" and QUESTION.search(t.strip()):
                add(4, f"작은 제목이 묻는 문장입니다: 「{t}」. 내용의 이름으로 씁니다.")
            n = len(CITE.sub("", t))
            table_len += n if kind == "table" else 0
            text_len += n
            cited += CITE.findall(t)
            if kind == "table" and h == want[0]:
                add(4, "첫째 절에는 표를 두지 않습니다. 문장으로 답합니다.")
            if h != HEAD_UNKNOWN and kind in ("p", "li", "table") and not CITE.search(t):
                add(5, f"「{h}」 절에 근거 표시가 없는 문단이 있습니다: {t[:50]}…")
    if text_len and table_len * 2 > text_len:
        add(4, f"표가 본문의 절반을 넘습니다({table_len}/{text_len}자). 표는 이야기를 돕는 데만 씁니다.")
    for c in dict.fromkeys(cited):
        if c not in content_ids:
            add(5, f"근거로 적은 자료가 이야기·기록에 없습니다: {c}")
    related = [x.strip() for x in meta.get("related", "").split(",") if x.strip()]
    for c in related:
        if c not in content_ids:
            add(5, f"함께 볼 자료가 이야기·기록에 없습니다: {c}")
        if c in cited:
            add(5, f"본문에서 쓴 자료를 함께 볼 자료에도 적었습니다: {c}")
    for o_path, o in others:
        if o["id"] == meta["id"]:
            add(1, f"같은 id의 보고서가 있습니다: {o_path}")
        elif fold(o["topic"]) == fold(meta["topic"]):
            add(1, f"같은 주제의 보고서가 있습니다: {o_path}. 새로 쓰지 않고 그 보고서를 고칩니다.")
    e += [f"[기준 7절] {p}" for p in reader_text.check("보고서", meta["id"], {**meta, "본문": CITE.sub("", "\n".join(b for _, b in sections))}, ("title", "answer", "본문"))]
    return e


def inline(t, order):
    s = html.escape(t)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)

    def cite(m):
        n = order.index(m.group(1)) + 1
        return f'<button type="button" class="rpt-cite" data-kind="content" data-id="{m.group(1)}" title="근거 자료 {n}">{n}</button>'
    return CITE.sub(cite, s)


def render(sections):
    order = list(dict.fromkeys(CITE.findall("\n".join(b for _, b in sections))))
    out = []
    for h, body in sections:
        out.append(f"<h2>{html.escape(h)}</h2>")
        in_list = False
        for kind, t in blocks(body):
            if in_list and kind != "li":
                out.append("</ul>")
                in_list = False
            if kind == "li":
                if not in_list:
                    out.append("<ul>")
                    in_list = True
                out.append(f"<li>{inline(t, order)}</li>")
            elif kind == "table":
                rows = [[c.strip() for c in x.strip().strip("|").split("|")] for x in t.split("\n")]
                rows = [r for r in rows if not all(re.fullmatch(r":?-+:?", c) for c in r)]
                out.append('<div class="rpt-table-wrap"><table class="rpt-table"><thead><tr>' + "".join(f"<th>{inline(c, order)}</th>" for c in rows[0]) + "</tr></thead><tbody>"
                           + "".join("<tr>" + "".join(f"<td>{inline(c, order)}</td>" for c in r) + "</tr>" for r in rows[1:]) + "</tbody></table></div>")
            else:
                out.append(f"<{kind}>{inline(t, order)}</{kind}>")
        if in_list:
            out.append("</ul>")
    return "\n".join(out), order


def load_all(content_ids, paths=None):
    """기준에 맞는 보고서만 돌려준다. 맞지 않는 것이 있으면 빌드를 멈춘다."""
    paths = sorted(glob.glob(os.path.join(REPORT_DIR, "*.md"))) if paths is None else paths
    parsed = [(p, *parse(p)) for p in paths]
    bad, out = [], []
    for p, meta, sections in parsed:
        errs = validate(p, meta, sections, content_ids, [(q, m) for q, m, _ in parsed if q != p and "id" in m and "topic" in m])
        if errs:
            bad.append(f"{os.path.relpath(p, ROOT)}\n  " + "\n  ".join(errs))
            continue
        body_html, order = render(sections)
        unknown = [CITE.sub("", t).strip() for k, t in blocks(dict(sections)[HEAD_UNKNOWN]) if k in ("p", "li")]
        out.append({
            "path": p, "id": meta["id"], "kind": meta["kind"], "title": meta["title"], "shortTitle": meta["title"], "period": meta["period"],
            "date": meta["date"], "summary": meta["answer"], "keywords": " ".join([meta["topic"], *[w.strip() for w in meta["searchWords"].split(",")]]),
            "itemIds": order, "relatedIds": [x.strip() for x in meta.get("related", "").split(",") if x.strip()],
            "unverified": [{"title": u, "status": "확인하지 못함"} for u in unknown], "bodyHtml": body_html,
        })
    if bad:
        raise SystemExit(f"주제 연구 보고서가 작성 기준({STANDARD})에 맞지 않습니다.\n" + "\n".join(bad))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", required=True, help="검사할 보고서 파일")
    a = ap.parse_args()
    ids = {x["id"] for x in json.load(open(os.path.join(ROOT, "viewer/data/contents.json"), encoding="utf-8"))["items"]}
    r = load_all(ids, [os.path.abspath(a.check)])[0]
    print(json.dumps({"검사": "통과", "id": r["id"], "근거 자료": len(r["itemIds"]), "함께 볼 자료": len(r["relatedIds"]), "모르는 것": len(r["unverified"])}, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
