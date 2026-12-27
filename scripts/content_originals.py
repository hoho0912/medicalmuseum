#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""이야기·기록 자료의 원본 파일을 구글 드라이브에 올리고, 자료마다 받는 링크를 적는다.

- 올리는 곳: 드라이브(unrealmuseum1909) 「대한의원_원본자료/콘텐츠_원본/<묶음>/」. 이 맥의 동기화 폴더에 복사하면 올라간다.
  이 폴더는 링크가 있는 모든 사용자가 볼 수 있다. 사용자가 올리라고 한 때에만 add 를 돌린다.
- 링크를 적는 곳: viewer/data/download_links.json 의 contents 칸 {자료 id: [{name, url, bytes}]}.
  뷰어의 자료 상세 창 「원본 받기」 줄이 이 칸을 읽는다. 원본을 저장해 둔 자료만 적고, 링크를 지어 넣지 않는다.
- 파일 번호는 드라이브 앱이 올린 파일에 붙이는 확장 속성(com.google.drivefs.item-id#S)에서 읽는다.

쓰는 법
  python3 scripts/content_originals.py add <대응표.json>   대응표: {자료 id: {원본 파일 경로: 묶음 폴더 이름}}
  python3 scripts/content_originals.py check [--net]       적힌 링크와 드라이브 파일이 같은지 본다. --net 은 주소마다 응답도 본다
"""
import argparse
import csv
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINKS = os.path.join(ROOT, "viewer/data/download_links.json")
CONTENTS = os.path.join(ROOT, "viewer/data/contents.json")
ACCOUNT = next(iter(glob.glob(os.path.expanduser("~/Library/CloudStorage/GoogleDrive-unrealmuseum1909*"))), "")
DRIVE = os.path.join(ACCOUNT, "내 드라이브/대한의원_원본자료/콘텐츠_원본")
FOLDER = "콘텐츠_원본"
FILE_ID = re.compile(r"^[A-Za-z0-9_-]{20,}$")


def nfc(s):
    return unicodedata.normalize("NFC", s)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def drive_id(path):
    r = subprocess.run(["xattr", "-p", "com.google.drivefs.item-id#S", path], capture_output=True, text=True)
    v = r.stdout.strip()
    return v if r.returncode == 0 and FILE_ID.match(v) and not v.startswith("local") else None


def wait_ids(paths, minutes):
    """드라이브 앱이 올리고 번호를 붙일 때까지 기다린다."""
    ids, end = {}, time.time() + minutes * 60
    while True:
        for p in paths:
            if p not in ids and (v := drive_id(p)):
                ids[p] = v
        left = [p for p in paths if p not in ids]
        if not left or time.time() > end:
            return ids, left
        time.sleep(5)


def file_url(i):
    return f"https://drive.google.com/file/d/{i}/view?usp=sharing"


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_links(doc):
    with open(LINKS, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")


def add(table, minutes):
    items = {i["id"]: i for i in load(CONTENTS)["items"]}
    unknown = sorted(set(table) - set(items))
    if unknown:
        raise SystemExit(f"contents.json에 없는 자료 id: {unknown}")
    missing = sorted({p for v in table.values() for p in v if not os.path.isfile(p)})
    if missing:
        raise SystemExit(f"원본 파일이 없습니다: {missing}")
    # 같은 묶음에 이름이 같고 내용이 다른 파일이 있으면 멈춘다. 내용이 같으면 한 번만 올린다.
    target, digest = {}, {}
    for files in table.values():
        for src, group in files.items():
            dst = os.path.join(DRIVE, nfc(group), nfc(os.path.basename(src)))
            h = digest.get(src) or sha(src)
            digest[src] = h
            if target.setdefault(dst, (src, h))[1] != h:
                raise SystemExit(f"이름이 같고 내용이 다른 파일입니다: {src} / {target[dst][0]}")
    for dst, (src, h) in sorted(target.items()):
        if os.path.isfile(dst):
            if sha(dst) != h:
                raise SystemExit(f"드라이브에 이름이 같고 내용이 다른 파일이 있습니다: {dst}")
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
    ids, left = wait_ids(sorted(target), minutes)
    if left:
        raise SystemExit(f"아직 올라가지 않은 파일 {len(left)}개. 조금 뒤 같은 명령을 다시 돌리면 이어서 한다: {left[:5]}")
    doc = load(LINKS)
    links = doc.setdefault("contents", {})
    for rid, files in table.items():
        rows = {r["name"]: r for r in links.get(rid, [])}
        for src, group in files.items():
            dst = os.path.join(DRIVE, nfc(group), nfc(os.path.basename(src)))
            name = f"{nfc(group)}/{os.path.basename(dst)}"
            rows[name] = {"name": name, "url": file_url(ids[dst]), "bytes": os.path.getsize(dst)}
        links[rid] = [rows[k] for k in sorted(rows)]
    order = {rid: n for n, rid in enumerate(items)}
    doc["contents"] = dict(sorted(links.items(), key=lambda kv: order.get(kv[0], 10 ** 6)))
    if (i := drive_id(DRIVE)):
        doc["folders"][FOLDER] = f"https://drive.google.com/drive/folders/{i}?usp=sharing"
    save_links(doc)
    write_list(doc, items)
    print(json.dumps({"자료": len(table), "올린 파일": len(target), "링크가 있는 자료 모두": len(links)}, ensure_ascii=False))


def write_list(doc, items):
    """받는 사람이 파일이 어느 자료의 원본인지 볼 수 있게 드라이브에 목록을 둔다."""
    with open(os.path.join(DRIVE, "목록.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["자료 번호", "제목", "시기", "파일", "출처", "소장처", "원래 주소", "이용 조건"])
        for rid, rows in doc["contents"].items():
            c = items[rid]
            for r in rows:
                w.writerow([c["no"], c["title"], c["date"], r["name"], c.get("source", ""), c.get("institution", ""), c.get("url", ""), c.get("rights", "")])


def check(net):
    doc = load(LINKS)
    ids = {i["id"] for i in load(CONTENTS)["items"]}
    rows = {r["name"]: r for v in doc.get("contents", {}).values() for r in v}
    bad = [f"contents.json에 없는 자료: {k}" for k in doc.get("contents", {}) if k not in ids]
    for name, r in rows.items():
        p = os.path.join(DRIVE, name)
        if not os.path.isfile(p):
            bad.append(f"드라이브에 없음: {name}")
        elif file_url(drive_id(p)) != r["url"] or os.path.getsize(p) != r["bytes"]:
            bad.append(f"링크나 크기가 다름: {name}")
    if net:
        def ping(r):
            try:
                with urllib.request.urlopen(urllib.request.Request(r["url"], headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as f:
                    page = f.read(200000).decode("utf-8", "ignore")
                    return None if f.status == 200 and "accounts.google.com/v3/signin" not in f.url and os.path.basename(r["name"]) in nfc(page) else f"열리지 않음: {r['name']}"
            except Exception as e:
                return f"열리지 않음: {r['name']} ({e})"
        with ThreadPoolExecutor(8) as ex:
            bad += [x for x in ex.map(ping, rows.values()) if x]
    print(json.dumps({"링크가 있는 자료": len(doc.get("contents", {})), "파일": len(rows), "걸린 것": bad}, ensure_ascii=False, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("table")
    a.add_argument("--minutes", type=float, default=8)
    c = sub.add_parser("check")
    c.add_argument("--net", action="store_true")
    o = ap.parse_args()
    if not ACCOUNT:
        raise SystemExit("이 맥에 구글 드라이브(unrealmuseum1909) 동기화 폴더가 없습니다. 드라이브 앱을 켜고 다시 돌립니다.")
    sys.exit(add(load(o.table), o.minutes) if o.cmd == "add" else check(o.net))
