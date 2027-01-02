#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""이미 받아 둔 원문(자료목록/콘텐츠_원본_현황.csv 에 적힌 드라이브 파일)을 뷰어의 상세 창에 잇는다. 새로 받지 않는다.

  python3 scripts/link_originals.py            모든 콘텐츠를 훑는다. 그다음 build_contents_data.py 를 돌린다
  python3 scripts/link_originals.py --report   쓰지 않고, 원문을 갖고 있는데 창에 보이지 않는 콘텐츠만 센다

만드는 것
- contents/original_texts/<항목 id>.txt   웹 쪽·글 파일·JSON에서 뽑은 원문 본문
- contents/item_originals.json 의 items   그림이 없는 항목에 PDF의 인용한 쪽을 {"no": 번호, "page": 쪽} 으로 더한다(이미 적힌 항목은 두고 간다)

맞는 원문인지는 콘텐츠의 인용문(excerpt)을 4글자씩 끊어 원문에 몇 할이 있는지로 정한다. 4할에 못 미치면 넣지 않는다.
"""
import argparse, csv, html, json, os, re, subprocess, sys, unicodedata, warnings, zipfile
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import urlparse

import originals

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXTS = os.path.join(ROOT, "contents/original_texts")
SHOWN = os.path.join(ROOT, "contents/item_originals.json")
MIN, MIN_PDF, LONG = 0.4, 0.3, 40000
TEXT_EXT = (".html", ".txt", ".json", ".xml")
# 의병 체포·활동 대목이 든 글은 소장처 주소만 두고 원문을 싣지 않는다(작업일지 2026-12-23, 의병 관련 내용 보류)
HELD = {"p3_jh_kang_career", "p3_dongnip7_kang_hague", "p3_kr_19091015_katsura_ulcer"}


def norm(s):
    return re.sub(r"[^0-9A-Za-z가-힣぀-ヿ一-鿿]", "", unicodedata.normalize("NFKC", html.unescape(s or ""))).lower()


def grams(s, n=4):
    s = norm(s)
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def cover(ex, text):
    return len(ex & grams(text)) / len(ex) if ex else 0


def decode(raw):
    m = re.search(rb"charset=[\"']?([\w-]+)", raw[:3000], re.I)
    for e in ("utf-8", *([m[1].decode()] if m else []), "cp949", "shift_jis", "euc_jp"):
        try:
            return raw.decode(e)
        except (UnicodeDecodeError, LookupError):
            pass
    return raw.decode("utf-8", "replace")


def crop(ex, text, around):
    """인용문이 걸린 줄의 앞뒤만 남긴다(차림표가 섞인 글)."""
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    hit = [i for i, l in enumerate(lines) if len(grams(l) & ex) >= 3]
    return "\n".join(lines[max(0, hit[0] - around):hit[-1] + around + 1]) if hit else ""


def tidy(t):
    out = []
    for l in html.unescape(t).replace("\r", "").split("\n"):
        if re.fullmatch(r"[\s|:\-–*]*", l):
            l = ""
        l = re.sub(r"^\s*-\s+", "", re.sub(r"\s*\|\s*", "  ", l)).strip()
        l = re.sub(r"^#+\s+|\*\*", "", l)
        if re.fullmatch(r"(\(\d+,\d+\),?)+", l):  # 신문 기사의 지면 좌표
            continue
        if l or (out and out[-1]):
            out.append(l)
    return "\n".join(out).strip()


def plain(t, ex, common):
    """같은 사이트의 여러 쪽에 되풀이되는 줄(차림표·단추)과 짧은 줄이 이어지는 머리·꼬리를 뺀다. 인용문이 든 줄은 남긴다."""
    keep = lambda l: bool(grams(l) & ex)
    lines = [l for l in t.split("\n") if keep(l) or l not in common]
    full = [l for l in lines if l]
    if len(full) < len(lines) * 0.65:  # 줄마다 빈 줄이 끼어 있는 글
        lines = full
    if len(full) > 25 and sum(len(l) < 12 for l in full) > len(full) * 0.55:
        return crop(ex, "\n".join(lines), 4)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def leaves(j):
    if isinstance(j, str):
        yield j
    elif isinstance(j, dict):
        for v in j.values():
            yield from leaves(v)
    elif isinstance(j, list):
        for v in j:
            yield from leaves(v)


def text_of(name, raw, ex):
    ext = os.path.splitext(name)[1].lower()
    s = decode(raw)
    if ext == ".html":
        # 국립중앙도서관 신문 쪽은 옛한글을 사용자 정의 글자로 넣어 글자가 빠지거나 틀리게 나온다
        if "국립중앙도서관" in s and re.search("[\ue000-\uf8ff]", s):
            return ""
        import trafilatura
        from bs4 import BeautifulSoup
        warnings.filterwarnings("ignore")
        a = trafilatura.extract(s, include_comments=False, include_tables=True, favor_recall=True) or ""
        soup = BeautifulSoup(s, "lxml")
        for q in soup(["script", "style", "nav", "header", "footer", "noscript", "form", "svg"]):
            q.decompose()
        b = soup.get_text("\n")
        return a if cover(ex, a) >= MIN else crop(ex, b, 4)
    if ext == ".json":
        try:
            best = max(leaves(json.loads(s)), key=lambda t: cover(ex, t), default="")
        except ValueError:
            return ""
        return re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", best))
    if ext == ".xml":
        return re.sub(r"<[^>]+>", " ", s)
    return crop(ex, s, 4) if re.match(r"https?://", s) else s


def job(a):
    rid, excerpt, files, has_image = a
    ex = grams(excerpt)
    best, pages = ("", 0), []
    for no, path, member in files:
        ext = os.path.splitext(member or path)[1].lower()
        try:
            if ext == ".pdf":
                if has_image:
                    continue
                t = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, timeout=90).stdout.decode("utf-8", "replace").split("\f")
                sc = [cover(ex, p) for p in t]
                top = max(sc, default=0)
                if top >= MIN_PDF and not pages:
                    pages = [{"no": int(no), "page": i + 1} for i, v in enumerate(sc) if v >= max(0.25, top * 0.5)][:3]
            elif ext in TEXT_EXT:
                raw = zipfile.ZipFile(path).read(member) if member else open(path, "rb").read()
                t = tidy(text_of(member or path, raw, ex))
                v = cover(ex, t)
                # 조사하며 그 자료의 글만 따로 적어 둔 글 파일은 인용문을 줄여 옮긴 것이 많아 2할부터 맞는 것으로 본다
                if ext == ".txt" and 0.2 <= v < MIN and len(t) < LONG and not re.match(rb"\s*(\xef\xbb\xbf)?https?://", raw):
                    v = MIN
                if v > best[1] + 0.05:
                    best = (t, v)
        except Exception as e:  # 깨진 파일 1개 때문에 멈추지 않는다
            print(f"읽지 못함: {rid} {no} {e!r}"[:160], file=sys.stderr)
    return rid, best[0] if best[1] >= MIN else "", pages


def finish(t, excerpt, common):
    ex = grams(excerpt)
    own = min(cover(ex, t), MIN)
    t = plain(t, ex, common)
    if cover(ex, t) < own or len(norm(t)) <= 1.15 * len(norm(excerpt)) or len(re.findall("[\ue000-\uf8ff]", t)) > len(t) * 0.005:
        return ""
    if len(t) > LONG:  # 책 1권처럼 긴 글은 인용한 대목의 앞뒤를 보인다
        step = 2000
        at = max(range(0, len(t), step), key=lambda i: len(grams(t[i:i + 2 * step]) & ex))
        lo, hi = max(0, at - LONG // 4), min(len(t), at + LONG // 4)
        t = ("…\n" if lo else "") + t[lo:hi].strip() + ("\n…" if hi < len(t) else "")
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    folder = os.path.dirname(originals.LIST)
    by_no = {r["번호"]: r for v in originals.rows().values() for r in v}
    state = {r["콘텐츠 번호"]: r for r in csv.DictReader(open(os.path.join(folder, "콘텐츠_원본_현황.csv"), encoding="utf-8-sig"))}
    items = json.load(open(os.path.join(ROOT, "viewer/data/contents.json"), encoding="utf-8"))["items"]
    shown = json.load(open(SHOWN, encoding="utf-8"))
    if args.report:
        left = [f"{x['no']} {x['id']}" for x in items if not any(x.get(k) for k in ("images", "texts", "youtube", "presetId")) and state.get(x["id"], {}).get("원본 파일 번호")]
        print(f"원문을 갖고 있는데 창에 보이지 않는 콘텐츠 {len(left)}건", *left, sep="\n")
        return
    members, jobs = {}, []
    for x in items:
        s = state.get(x["id"])
        if not s or x.get("presetId") or x["id"] in HELD:
            continue
        files = []
        for no in s["원본 파일 번호"].split():
            path = originals.path_of(by_no[no]) if no in by_no else None
            if not path:
                continue
            if path.lower().endswith(".zip"):
                if path not in members:
                    members[path] = {os.path.basename(n): n for n in zipfile.ZipFile(path).namelist()}
                files += [(no, path, members[path][os.path.basename(m)]) for m in re.split(r"[;\s]+", s["묶음 안의 파일"]) if os.path.basename(m) in members[path]]
            else:
                files.append((no, path, ""))
        if files:
            jobs.append((x["id"], x["excerpt"], files, bool(x.get("images")) or x["id"] in shown["items"]))
    os.makedirs(TEXTS, exist_ok=True)
    nt = np = 0
    with ProcessPoolExecutor(6) as ex:
        found = list(ex.map(job, jobs, chunksize=6))
        by_id = {x["id"]: x for x in items}
        host = lambda rid: urlparse(by_id[rid]["url"] or "").netloc
        seen = {}
        for rid, t, _ in found:
            for l in set(t.split("\n")):
                if 0 < len(l) < 60:
                    seen.setdefault(host(rid), {}).setdefault(l, set()).add(hash(t))  # 같은 쪽을 쓰는 콘텐츠는 1번으로 센다
        common = {h: {l for l, n in c.items() if len(n) >= (2 if len(l) < 20 else 3)} for h, c in seen.items()}
        for f in os.listdir(TEXTS):
            os.remove(os.path.join(TEXTS, f))
        for rid, t, pages in found:
            t = finish(t, by_id[rid]["excerpt"], common.get(host(rid), set())) if t else ""
            if t:
                with open(os.path.join(TEXTS, rid + ".txt"), "w", encoding="utf-8") as f:
                    f.write(t + "\n")
                nt += 1
            if pages and rid not in shown["items"]:
                shown["items"][rid] = pages
                np += 1
    order = {x["id"]: x["no"] for x in items}
    shown["items"] = dict(sorted(shown["items"].items(), key=lambda kv: order.get(kv[0], 0)))
    s = json.dumps(shown, ensure_ascii=False, indent=1)
    s = re.sub(r'\{\s+"no": ([^{}]*?)\s+\}', lambda q: '{"no": ' + re.sub(r"\s+", " ", q[1]).replace("[ ", "[").replace(" ]", "]") + "}", s)
    with open(SHOWN, "w", encoding="utf-8") as f:
        f.write(s + "\n")
    print(json.dumps({"훑은 콘텐츠": len(jobs), "원문 글": nt, "PDF 쪽을 더한 콘텐츠": np}, ensure_ascii=False))


if __name__ == "__main__":
    main()
