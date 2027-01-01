#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""원본 자료(이미지·PDF·글·3차원)를 구글 드라이브에 올리고, 파일마다 목록에 한 줄을 적고, 목록과 실제 파일을 견준다.

원본은 드라이브에, 목록은 이 저장소에 둔다(2026-12-27 사용자 말씀). 외장 디스크 T31은 수동 백업이다. add·scan 은 T31에 쓰지 않고, backup 을 돌릴 때만 복사한다(2026-12-28 사용자 말씀).
- 목록: main 작업 폴더의 자료목록/원본파일_목록.csv. 파일 1개에 한 줄이다. 여기서만 고친다. 드라이브의 같은 이름 파일은 보기용 사본이다.
- 드라이브(unrealmuseum1909):
    대한의원_원본자료   링크가 있는 사람은 누구나 볼 수 있다. 이 명령은 여기에 올리지 않는다(콘텐츠 원본은 content_originals.py).
    대한의원_조사자료   공개하지 않는다. 새 자료는 여기에 올린다.
- 외장 디스크 사본: /Volumes/T31/대한의원_드라이브사본/<드라이브와 같은 경로>. 2026-12-27에 옮긴 자료는 옛 보관 폴더가 사본이다.

쓰는 법
  python3 scripts/drive_originals.py add <파일…> --to 02_도면 --title "…" --year 1919 --inst "국가기록원" --url https://… [--rights …] [--used <콘텐츠·사진 번호>] [--text <뽑은 글.txt>]
  python3 scripts/drive_originals.py check [--hash]     목록에 없는 파일, 없어진 파일, 크기가 다른 파일을 찾고, 아직 백업하지 않은 파일의 수를 센다. --hash 는 내용까지 견준다(드라이브에서 받아 온다)
  python3 scripts/drive_originals.py backup             T31에 사본이 없는 파일을 복사한다. T31을 연결하고 손으로 돌린다
  python3 scripts/drive_originals.py folders           작업 폴더에만 있고 드라이브에 없는 원본을 찾는다. 작업일지를 적을 때마다 worklog_sync.py 가 부른다
  python3 scripts/drive_originals.py scan               드라이브에 손으로 넣은 파일을 목록에 넣는다(제목 칸은 비어 있다)
  python3 scripts/drive_originals.py path <이름·번호·sha256 앞자리>    파일이 있는 경로를 출력한다
"""
import argparse, csv, fcntl, glob, hashlib, json, os, shutil, subprocess, sys, time, unicodedata

import originals

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIST = originals.LIST  # main 작업 폴더의 목록 하나만 쓴다
ACCOUNT = next(iter(glob.glob(os.path.expanduser("~/Library/CloudStorage/GoogleDrive-unrealmuseum1909*"))), "")
DRIVE = os.path.join(ACCOUNT, "내 드라이브")
PUBLIC, PRIVATE = "대한의원_원본자료", "대한의원_조사자료"
T31 = "/Volumes/T31"
COPY = os.path.join(T31, "대한의원_드라이브사본")
COLS = ["번호", "드라이브 경로", "종류", "제목", "연도", "소장처", "원래 주소", "이용 조건", "쓰인 곳", "공개", "드라이브 번호", "크기", "sha256", "글자 파일", "외장하드 사본", "비고"]
KIND = {**dict.fromkeys(("jpg", "jpeg", "png", "tif", "tiff", "gif", "jp2", "webp", "bmp"), "이미지"), "pdf": "PDF",
        **dict.fromkeys(("txt", "md", "html", "htm", "xml", "json", "csv", "tsv", "xlsx", "log", "hocr"), "글"),
        **dict.fromkeys(("obj", "glb", "gltf", "mtl", "ply", "stl", "fbx", "blend", "las", "laz", "skp", "dae", "3ds", "bin"), "3차원"), "zip": "묶음"}
# 드라이브 앱이나 이 명령이 만드는 파일. 원본이 아니다.
SKIP = {".DS_Store", "Icon\r", "원본파일_목록.csv"}


def nfc(s):
    return unicodedata.normalize("NFC", s)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def kind(name):
    return KIND.get(name.rsplit(".", 1)[-1].lower() if "." in name else "", "그 밖")


def drive_id(path):
    r = subprocess.run(["xattr", "-p", "com.google.drivefs.item-id#S", path], capture_output=True, text=True)
    v = r.stdout.strip()
    return v if r.returncode == 0 and len(v) >= 20 and not v.startswith("local") else ""


def wait_ids(paths, minutes=15):
    end, ids = time.time() + minutes * 60, {}
    while True:
        for p in paths:
            if p not in ids and (v := drive_id(p)):
                ids[p] = v
        if len(ids) == len(paths) or time.time() > end:
            return ids
        time.sleep(3)


def load():
    if not os.path.exists(LIST):
        return []
    with open(LIST, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(rows):
    os.makedirs(os.path.dirname(LIST), exist_ok=True)
    tmp = LIST + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, COLS, lineterminator="\n")
        w.writeheader()
        w.writerows({c: r.get(c, "") for c in COLS} for r in rows)
    os.replace(tmp, LIST)
    shutil.copyfile(LIST, os.path.join(DRIVE, PRIVATE, os.path.basename(LIST)))


def next_no(rows):
    return max((int(r["번호"]) for r in rows), default=0) + 1


def walk():
    """드라이브의 두 폴더에 든 원본 파일: {드라이브 경로: 실제 경로}"""
    out = {}
    for top in (PUBLIC, PRIVATE):
        for r, d, fs in os.walk(os.path.join(DRIVE, top)):
            for n in fs:
                if n not in SKIP and not n.startswith("._"):
                    p = os.path.join(r, n)
                    out[nfc(os.path.relpath(p, DRIVE))] = p
    return out


def add(a):
    rows = load()
    by_sha = {r["sha256"]: r for r in rows}
    used = {r["드라이브 경로"] for r in rows}
    files = list(a.files) + ([a.text] if a.text else [])
    if a.text and len(a.files) != 1:
        sys.exit("--text 는 파일 1개를 올릴 때만 쓴다.")
    todo = []
    for src in files:
        if not os.path.isfile(src):
            sys.exit(f"파일이 없다: {src}")
        h = sha(src)
        if h in by_sha:
            print(f"이미 있다: {src} = {by_sha[h]['번호']}번 {by_sha[h]['드라이브 경로']}")
            continue
        name = nfc(os.path.basename(src))
        if src == a.text:  # 뽑은 글은 원본과 이름을 맞춘다
            name = os.path.splitext(nfc(os.path.basename(a.files[0])))[0] + ".txt"
        rel = f"{PRIVATE}/{nfc(a.to).strip('/')}/{name}"
        if rel in used or os.path.exists(os.path.join(DRIVE, rel)):
            sys.exit(f"드라이브에 이름이 같고 내용이 다른 파일이 있다: {rel}")
        todo.append((src, h, rel))
        used.add(rel)
    top = nfc(a.to).split("/")[0]
    if todo and not os.path.isdir(os.path.join(DRIVE, PRIVATE, top)):
        sys.exit(f"없는 종류 폴더다: {top}. 있는 것: " + ", ".join(sorted(x for x in os.listdir(os.path.join(DRIVE, PRIVATE)) if x[:2].isdigit())))
    for src, h, rel in todo:
        dst = os.path.join(DRIVE, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        if sha(dst) != h:
            sys.exit(f"복사한 파일이 원본과 다르다: {dst}")
    ids = wait_ids([os.path.join(DRIVE, rel) for _, _, rel in todo])
    n = next_no(rows)
    text_rel = next((rel for src, _, rel in todo if a.text and src == a.text), "")
    for src, h, rel in todo:
        rows.append({"번호": n, "드라이브 경로": rel, "종류": kind(rel), "제목": a.title, "연도": a.year, "소장처": a.inst, "원래 주소": a.url, "이용 조건": a.rights,
                     "쓰인 곳": a.used, "공개": "비공개", "드라이브 번호": ids.get(os.path.join(DRIVE, rel), ""), "크기": os.path.getsize(src), "sha256": h,
                     "글자 파일": text_rel if rel != text_rel else "", "외장하드 사본": ""})
        print(f"{n}번 {rel}")
        n += 1
    if todo:
        save(rows)


def scan(_):
    rows, have = load(), None
    have = {r["드라이브 경로"] for r in rows}
    n, new = next_no(rows), 0
    for rel, p in sorted(walk().items()):
        if rel in have:
            continue
        h = sha(p)
        rows.append({"번호": n, "드라이브 경로": rel, "종류": kind(rel), "공개": "공개" if rel.startswith(PUBLIC) else "비공개", "드라이브 번호": drive_id(p),
                     "크기": os.path.getsize(p), "sha256": h, "외장하드 사본": ""})
        n, new = n + 1, new + 1
    save(rows)
    print(f"새로 넣은 파일 {new}개. 제목·연도·소장처·주소 칸을 채운다.")


def backup(_):
    """목록에 있고 T31에 사본이 없는 파일을 복사하고, 해시가 목록과 같을 때만 사본 칸을 적는다."""
    if not os.path.ismount(T31):
        sys.exit("외장 디스크 T31이 연결되지 않았다. 연결한 뒤 다시 돌린다.")
    rows, done, bad = load(), 0, []
    for r in rows:
        if r["외장하드 사본"] and os.path.isfile(os.path.join(T31, r["외장하드 사본"])):
            continue
        src, dst = os.path.join(DRIVE, r["드라이브 경로"]), os.path.join(COPY, r["드라이브 경로"])
        if not os.path.isfile(src):
            bad.append(f"드라이브에 없는 파일: {r['번호']}번 {r['드라이브 경로']}")
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst + ".part")
        if sha(dst + ".part") != r["sha256"]:
            os.remove(dst + ".part")
            bad.append(f"복사한 파일이 목록의 해시와 다르다: {r['번호']}번 {r['드라이브 경로']}")
            continue
        os.replace(dst + ".part", dst)
        r["외장하드 사본"], done = os.path.relpath(dst, T31), done + 1
    if done:
        save(rows)
    print(f"T31에 백업한 파일 {done}개, 백업하지 못한 파일 {len(bad)}개" + "".join("\n  " + b for b in bad))
    return 1 if bad else 0


def check(a):
    rows, real = load(), walk()
    listed = {r["드라이브 경로"]: r for r in rows}
    bad = [f"목록에 없는 파일: {p}" for p in real if p not in listed]
    bad += [f"드라이브에 없는 파일: {p}" for p in listed if p not in real]
    bad += [f"크기가 다름: {p}" for p, r in listed.items() if p in real and os.path.getsize(real[p]) != int(r["크기"])]
    bad += [f"드라이브 번호가 빈 줄: {r['번호']}번 {p}" for p, r in listed.items() if not r["드라이브 번호"]]
    bad += [f"글자 파일이 없음: {r['번호']}번" for r in rows if r["글자 파일"] and r["글자 파일"] not in real]
    mounted = os.path.ismount(T31)
    if mounted:
        for r in rows:
            if not r["외장하드 사본"]:  # 아직 백업하지 않은 파일은 걸린 것이 아니다
                continue
            p = os.path.join(T31, r["외장하드 사본"])
            if not os.path.isfile(p):
                bad.append(f"외장하드 사본이 없음: {r['번호']}번 {r['드라이브 경로']}")
            elif os.path.getsize(p) != int(r["크기"]):
                bad.append(f"외장하드 사본의 크기가 다름: {r['번호']}번")
    if a.hash:
        bad += [f"내용이 다름: {p}" for p, r in listed.items() if p in real and sha(real[p]) != r["sha256"]]
    print(json.dumps({"목록": len(rows), "드라이브 파일": len(real), "외장하드": "견줌" if mounted else "연결되지 않아 견주지 않음", "아직 백업하지 않은 파일": sum(not r["외장하드 사본"] for r in rows), "걸린 것": len(bad), "앞 30개": bad[:30]}, ensure_ascii=False, indent=1))
    return 1 if bad else 0


def folder_only():
    """작업 폴더의 sources/·contents_staging*/ 에 든 이미지·PDF·3차원 자료와 out/ 의 PDF 가운데 목록에 없는 것.
    이 폴더들은 저장소에 들어가지 않아 작업 폴더를 지우면 함께 없어진다(2026-12-27 설계도 124개를 맥 백업에서 되찾은 일)."""
    r = subprocess.run(["git", "-C", ROOT, "worktree", "list", "--porcelain"], capture_output=True, text=True).stdout
    tops = [l[9:] for l in r.splitlines() if l.startswith("worktree ") and os.path.isdir(l[9:])]
    have = {x["sha256"] for x in load()}
    cache_file = os.path.join(tops[0], "out/material_index/sha_cache.json")
    try:
        with open(cache_file, encoding="utf-8") as f:
            cache = json.load(f)
    except (OSError, ValueError):
        cache = {}
    now, left = {}, []
    for top in tops:
        roots = [os.path.join(top, "sources"), *glob.glob(os.path.join(top, "contents_staging*")), os.path.join(top, "out")]
        for root in roots:
            for d, ds, fs in os.walk(root):  # 링크로 걸린 폴더(외장 디스크)는 따라가지 않는다
                ds[:] = [x for x in ds if x not in ("__pycache__", "node_modules", "material_index")]
                for n in fs:
                    k, p = kind(n), os.path.join(d, n)
                    if n.startswith("._") or os.path.islink(p) or not (k == "PDF" or (k in ("이미지", "3차원") and root != roots[-1])):
                        continue
                    s = os.stat(p)
                    key = f"{p}|{s.st_size}|{int(s.st_mtime)}"
                    now[key] = cache.get(key) or sha(p)
                    if now[key] not in have:
                        left.append(p)
    os.makedirs(os.path.dirname(cache_file), exist_ok=True)
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(now, f, ensure_ascii=False)
    return left


def folders(_):
    left = folder_only()
    print(f"작업 폴더에만 있는 원본 {len(left)}개" + "".join("\n  " + p for p in left[:40]))
    return 1 if left else 0


def path(a):
    k = nfc(a.key)
    hit = [r for r in load() if r["번호"] == k or k in r["드라이브 경로"] or (len(k) >= 8 and r["sha256"].startswith(k))]
    for r in hit[:50]:
        print(f"{r['번호']}번 {os.path.join(DRIVE, r['드라이브 경로'])}")
    return 0 if hit else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add"); p.add_argument("files", nargs="+"); p.add_argument("--to", required=True); p.add_argument("--title", required=True)
    for k in ("year", "inst", "url", "rights", "used", "text"):
        p.add_argument("--" + k, default="", required=k in ("year", "inst", "url"))  # 모르면 「모름」으로 적는다(기준문서/원본자료_보관기준.md 3절)
    p.set_defaults(f=add)
    sub.add_parser("scan").set_defaults(f=scan)
    sub.add_parser("backup").set_defaults(f=backup)
    sub.add_parser("folders").set_defaults(f=folders)
    p = sub.add_parser("check"); p.add_argument("--hash", action="store_true"); p.set_defaults(f=check)
    p = sub.add_parser("path"); p.add_argument("key"); p.set_defaults(f=path)
    o = ap.parse_args()
    if o.cmd in ("add", "scan", "backup"):  # 여러 세션이 한꺼번에 목록을 고치지 않게 한다
        os.makedirs(os.path.dirname(LIST), exist_ok=True)
        lock = open(os.path.join(originals.main_folder(), ".git", "drive_originals.lock"), "w")
        fcntl.flock(lock, fcntl.LOCK_EX)
    if not ACCOUNT:
        sys.exit("이 맥에 구글 드라이브(unrealmuseum1909) 동기화 폴더가 없다. 드라이브 앱을 켜고 다시 돌린다.")
    sys.exit(o.f(o))
