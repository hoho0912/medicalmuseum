#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""작업하면서 확인한 그림·검수표·작업자 보고를 구글 드라이브에 작업마다 폴더 1개로 저장하고, 담지 않은 폴더를 알려 준다(2026-12-30 사용자 말씀).

out/ 과 sources/external_staging/ 은 저장소에 들어가지 않아 작업 폴더를 지우면 없어진다. 나중에 작업을 다시 살필 때 쓸 자료라
main 에 합칠 때 드라이브 「대한의원_작업기록」(공개하지 않음)에 둔다. blender/ 의 장면 원본과 중간 자료 가운데 저장소에 들어가지 않는 것도 함께 저장한다. 규칙은 기준문서/원본자료_보관기준.md 5절에 있다.

쓰는 법
  python3 scripts/work_records.py save --name 지도_도로표시 --note <기록.md> --folders out/<폴더> … [--show <바로 열어 볼 파일> …] [--commit 193bb09f] [--date 20261230]
      드라이브 대한의원_작업기록/<날짜>_<이름>/ 에 기록.md, 보여줄 파일, 전체.zip, 블렌더.zip, 담은파일.csv 를 두고 목록.csv 에 1줄을 적는다.
      블렌더.zip 에는 블렌더 파일을 따로 묶는다. 외장 디스크에는 두지 않는다 — 밖에서 작업할 때 열 수 없다(2026-12-30 사용자 말씀).
      담지 않는 것: 임시 폴더(이름이 tmp 로 시작하거나 temp 인 폴더. 2026-12-31 사용자 지시), 저장소에 같은 내용이 있는 파일, 원본 목록에 등록한 파일, 링크, 다시 생기는 파일(.pyc). 뺀 것도 담은파일.csv 에 까닭과 함께 적는다.
  python3 scripts/work_records.py auto --root <작업 폴더> --commit <번호> --why "…"
      담지 않은 폴더와 담은 뒤 달라진 폴더를 모두 저장한다. 앞 기록에 담긴 파일은 다시 담지 않고 어느 기록에 있는지만 적는다. 지우지는 않는다.
      작업 폴더의 것이 main 에 올라가면 저절로 돈다 — 브랜치를 합칠 때는 worklog_sync.py, 공통 파일을 커밋할 때는 shared_files.py 가 start() 로 부른다.
      커밋을 기다리게 하지 않으려고 따로 돌고, 결과는 .git/work_records.log 에 적는다. 저장하지 못하면 다음 커밋 때 알린다.
  python3 scripts/work_records.py check [작업 폴더]     담지 않은 폴더와 담은 뒤 달라진 폴더를 출력한다
  python3 scripts/work_records.py skip <폴더> --why "…"   담지 않아도 되는 폴더로 적는다(그 뒤에 파일이 바뀌면 다시 알린다)
  python3 scripts/work_records.py clear <날짜_이름> --said "<사용자 말씀 시각>" [--refs-ok]
      사용자가 비우라고 한 때에만 돌린다. 드라이브에 올라갔고 내용이 같은지 파일마다 견준 뒤, 담은 폴더를 이 맥에서 지운다. 1개라도 다르면 지우지 않는다.
      임시 폴더는 드라이브에 없어도 함께 지운다. 그 안에 원본 목록에 등록하지 않은 PDF 가 있으면 지우지 않는다.
      저장소의 스크립트가 읽는 폴더도 지우지 않는다. 자료 파일이 근거 그림의 경로로만 적은 폴더는, 그 그림이 없어도 도는지 확인한 뒤 --refs-ok 를 붙인다.
"""
import argparse, csv, datetime, fcntl, hashlib, os, re, shutil, subprocess, sys, tempfile, time, unicodedata, zipfile

for _k in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_PREFIX"):   # 깃 훅이 넘긴 값이 남으면 다른 작업 폴더를 볼 때 틀린다
    os.environ.pop(_k, None)

import originals

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP = "대한의원_작업기록"
COLS = ["날짜", "이름", "작업 폴더", "담은 폴더", "커밋", "파일 수", "크기", "묶음 sha256", "임시 묶음 sha256", "저장한 때", "비고"]
PARENTS = ("out", "sources/external_staging")
SCENES = "blender"   # 장면 원본. 폴더 1개로 묶어 보고, 저장소에 없는 파일만 담는다. clear 는 지우지 않는다
# 명령이 다시 만들거나 이어서 쓰는 폴더. 작업 1건의 기록이 아니어서 알리지 않는다.
TOOL = {"material_index", "link_db", "contents", "material_maps", "map_overlay", "map_verify", "anchor_checks", "blend_look", "model_trials", "candidates", "map_1906_madeungsan"}
IN_USE = TOOL | {"page_review", SCENES}   # 기록은 담지만, 명령이 이어서 쓰므로 clear 가 지우지 않는다
SKIP_DIR = re.compile(r"^(__pycache__|node_modules)$")
SKIP_EXT = (".pyc", ".lock")
TEMP_DIR = re.compile(r"^(tmp|temp($|[_\-\d]))", re.I)   # 임시 폴더. 드라이브에 담지 않는다
in_temp = lambda folder: any(TEMP_DIR.match(x) for x in folder.split("/"))
is_blend = lambda p: p.lower().endswith((".blend", ".blend1"))   # 블렌더.zip 에 묶을 파일
nfc = lambda s: unicodedata.normalize("NFC", s)


def sha(p, opened=None):
    h = hashlib.sha256()
    with opened or open(p, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def store():
    d = originals.drive_root()
    if not d or not os.path.isdir(d):
        sys.exit("구글 드라이브 폴더를 찾지 못했다. 드라이브 앱이 켜져 있는지 본다.")
    return os.path.join(d, TOP)


def rows():
    p = os.path.join(store(), "목록.csv")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def add_row(r):
    top = store()
    os.makedirs(top, exist_ok=True)
    with open(os.path.join(tempfile.gettempdir(), "work_records.lock"), "w") as k:   # 여러 작업 폴더가 함께 적어도 줄이 없어지지 않게
        fcntl.flock(k, fcntl.LOCK_EX)
        all_, p = rows() + [r], os.path.join(top, "목록.csv")
        with open(p + ".tmp", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, COLS, lineterminator="\n", extrasaction="ignore")
            w.writeheader(); w.writerows(all_)
        os.replace(p + ".tmp", p)


def files_of(root, folders):
    """(담을 후보, [(파일, 뺀 까닭)]) — 경로는 작업 폴더에서 본 것"""
    take, out = [], []
    for f in folders:
        for d, ds, fs in os.walk(os.path.join(root, f)):
            if in_temp(os.path.relpath(d, root)):
                ds.clear(); out.append((os.path.relpath(d, root) + "/", "임시 폴더"))
                continue
            for x in list(ds):
                if SKIP_DIR.match(x) or os.path.islink(os.path.join(d, x)):
                    ds.remove(x); out.append((os.path.relpath(os.path.join(d, x), root) + "/", "다시 생기는 폴더나 링크"))
            for n in sorted(fs):
                p = os.path.relpath(os.path.join(d, n), root)
                if n == ".DS_Store":
                    continue
                if p.startswith(SCENES + "/") and n.lower().endswith(".blend1"):
                    out.append((p, "블렌더가 저절로 남기는 바로 앞 저장본"))
                elif os.path.islink(os.path.join(root, p)) or n.lower().endswith(SKIP_EXT):
                    out.append((p, "링크이거나 다시 생기는 파일"))
                else:
                    take.append(p)
    return take, out


def in_git(root, paths):
    """저장소에 같은 내용이 들어 있는 파일"""
    if not paths:
        return set()
    run = lambda a, i: subprocess.run(["git", "-C", root, *a], input=i, capture_output=True, text=True, check=True).stdout.split("\n")
    ids = run(["hash-object", "--no-filters", "--stdin-paths"], "\n".join(paths) + "\n")[:len(paths)]
    kept = {l[:40] for l in run(["rev-list", "--objects", "--all"], "")}   # 어느 커밋에도 없는 조각은 나중에 지워지므로 세지 않는다
    return {p for p, g in zip(paths, ids) if g in kept}


def registered():
    if not os.path.exists(originals.LIST):
        return set()
    with open(originals.LIST, encoding="utf-8-sig", newline="") as f:
        return {r["sha256"] for r in csv.DictReader(f)}


def saved(root, folders):
    """이 작업 폴더에서 같은 폴더를 담은 앞 기록들"""
    me = nfc(os.path.basename(root))
    return [r for r in rows() if r["작업 폴더"] == me and r["묶음 sha256"] and set(folders) & set(r["담은 폴더"].split("; "))]


def packed(rs):
    """{(파일, sha256): 담은 기록의 이름} — 묶음 안에 실제로 든 파일만"""
    have = {}
    for r in rs:
        n = f"{r['날짜']}_{r['이름']}"
        with open(os.path.join(store(), n, "담은파일.csv"), encoding="utf-8-sig", newline="") as f:
            have.update({(x["파일"], x["sha256"]): n for x in csv.DictReader(f) if x["sha256"]})
    return have


def save(a, again=True):
    """again=False 이면 앞 기록에 같은 내용으로 담긴 파일은 다시 담지 않는다"""
    root = os.path.abspath(a.root)
    folders = [nfc(os.path.relpath(os.path.join(root, f), root)) for f in a.folders]
    for f in folders:
        if f.startswith("..") or not os.path.isdir(os.path.join(root, f)):
            sys.exit(f"작업 폴더 안에 없는 폴더다: {f}")
    for f in [a.note, *a.show]:
        if not os.path.isfile(f):
            sys.exit(f"파일이 없다: {f}")
    name = f"{a.date}_{nfc(a.name)}"
    dst = os.path.join(store(), name)
    if os.path.exists(dst):
        sys.exit(f"같은 이름이 이미 있다: {TOP}/{name}. 이름을 달리 준다(앞 기록을 덮어쓰지 않는다).")
    names = ["기록.md", "전체.zip", "블렌더.zip", "담은파일.csv"] + [nfc(os.path.basename(s)) for s in a.show]
    if len(set(names)) != len(names):
        sys.exit("보여줄 파일의 이름이 겹친다.")
    began = time.time()
    take, out = files_of(root, folders)
    git, reg, body = in_git(root, take), registered(), []
    before = {} if again else packed(saved(root, folders))
    for p in take:
        h = sha(os.path.join(root, p))
        if p in git:
            out.append((p, "저장소에 같은 내용이 있음"))
        elif h in reg:
            out.append((p, "원본 목록에 등록됨"))
        elif (nfc(p), h) in before:
            out.append((p, f"앞 기록에 담김: {before[nfc(p), h]}"))
        else:
            body.append((p, h))
    if not again and not body:   # 새로 담을 내용이 없으면 폴더를 만들지 않고 목록에만 적는다
        add_row({"날짜": a.date, "이름": nfc(a.name), "작업 폴더": nfc(os.path.basename(root)), "담은 폴더": "; ".join(folders), "커밋": a.commit,
                 "파일 수": 0, "저장한 때": f"{began:.0f}", "비고": "모두 앞 기록이나 저장소에 있어 새로 담지 않음"})
        return
    with tempfile.TemporaryDirectory() as td:
        packs = {"전체.zip": [p for p, _ in body if not is_blend(p)], "블렌더.zip": [p for p, _ in body if is_blend(p)]}
        if not packs["블렌더.zip"]:
            del packs["블렌더.zip"]
        for n, ps in packs.items():
            with zipfile.ZipFile(os.path.join(td, n), "w", zipfile.ZIP_DEFLATED, compresslevel=6) as f:
                for p in ps:
                    f.write(os.path.join(root, p), nfc(p))
            with zipfile.ZipFile(os.path.join(td, n)) as f:
                if (bad := f.testzip()) or len(f.namelist()) != len(ps):
                    sys.exit(f"묶음이 온전하지 않다: {n} {bad}")
                want = dict(body)
                for p in ps:   # 묶는 동안 다른 작업이 고친 파일이 있으면 적힌 해시와 묶음 안의 내용이 달라진다
                    if sha(p, f.open(nfc(p))) != want[p]:
                        sys.exit(f"묶는 동안 바뀐 파일이 있다: {p}")
        c = os.path.join(td, "담은파일.csv")
        with open(c, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["파일", "sha256", "담지 않은 까닭"])
            w.writerows([nfc(p), h, ""] for p, h in body)
            w.writerows([nfc(p), "", why] for p, why in out)
        work = dst + ".저장중"
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work)
        for src, n in [(a.note, "기록.md"), *((os.path.join(td, n), n) for n in packs), (c, "담은파일.csv"), *((s, nfc(os.path.basename(s))) for s in a.show)]:
            shutil.copyfile(src, os.path.join(work, n))
            if sha(src) != sha(os.path.join(work, n)):
                sys.exit(f"복사한 파일이 다르다: {n}")
        zs = {n: sha(os.path.join(td, n)) for n in packs}
        size = sum(os.path.getsize(os.path.join(td, n)) for n in packs)
    os.rename(work, dst)
    add_row({"날짜": a.date, "이름": nfc(a.name), "작업 폴더": nfc(os.path.basename(root)), "담은 폴더": "; ".join(folders), "커밋": a.commit,
             "파일 수": len(body), "크기": size, "묶음 sha256": zs["전체.zip"], "임시 묶음 sha256": zs.get("블렌더.zip", ""), "저장한 때": f"{began:.0f}", "비고": ""})
    print(f"드라이브 {TOP}/{name}\n  담은 파일 {len(body)}개, 묶음 {size / 1e6:.0f}MB, 담지 않은 것 {len(out)}개(담은파일.csv 에 까닭)")


def unsaved(root):
    """[(폴더, MB, 까닭)] — 담지 않았거나 담은 뒤 달라진 폴더"""
    me, done = nfc(os.path.basename(root)), {}
    for r in rows():
        if r["작업 폴더"] == me:
            for f in r["담은 폴더"].split("; "):
                done[f] = max(done.get(f, 0), float(r["저장한 때"]))
    ls = subprocess.run(["git", "-C", root, "ls-files", "-z", "--", *PARENTS, SCENES], capture_output=True, text=True).stdout
    tracked, left = {nfc(x) for x in ls.split("\0")}, []   # 저장소에 넣어 둔 파일은 담을 것이 아니다
    look = [f"{par}/{n}" for par in PARENTS if os.path.isdir(os.path.join(root, par)) for n in sorted(os.listdir(os.path.join(root, par))) if n not in TOOL]
    for q in look + [SCENES]:
        f, p = nfc(q), os.path.join(root, q)
        if os.path.islink(p) or not os.path.isdir(p):
            continue
        fs = [os.path.join(root, x) for x in files_of(root, [q])[0] if nfc(x) not in tracked]
        if fs and max(os.stat(x).st_mtime for x in fs) > done.get(f, 0):
            mb = sum(os.path.getsize(x) for x in fs) / 1e6
            left.append((f, mb, "담은 뒤 달라짐" if f in done else "담지 않음"))
    return sorted(left, key=lambda x: -x[1])


def log_path(root):
    g = subprocess.run(["git", "-C", root, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True, check=True).stdout.strip()
    return os.path.join(g, "work_records.log")


def start(root, commit, why):
    """담지 않은 폴더가 있으면 저장을 따로 돌리고 알릴 글을 돌려준다. 커밋은 기다리지 않는다"""
    left = unsaved(root)
    if not left:
        return message(root)
    commit = subprocess.run(["git", "-C", root, "rev-parse", "--short", commit], capture_output=True, text=True).stdout.strip()
    with open(log_path(root), "a") as f:
        subprocess.Popen([sys.executable, "-B", os.path.abspath(__file__), "auto", "--root", root, "--commit", commit, "--why", why],
                         stdin=subprocess.DEVNULL, stdout=f, stderr=f, start_new_session=True, cwd=root)
    return (f"[작업기록] {os.path.basename(root)}: 폴더 {len(left)}개 · {sum(x[1] for x in left):.0f}MB 를 드라이브 {TOP} 에 저장하기 시작함({why}). "
            f"지우지는 않습니다. 끝났는지는 python3 scripts/work_records.py check")


def auto(a):
    root = os.path.abspath(a.root)
    me = nfc(os.path.basename(root))
    say = lambda t: print(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {me}: {t}", flush=True)
    with open(log_path(root) + ".lock", "w") as k:   # 커밋이 잇달아도 한 번에 1개씩
        fcntl.flock(k, fcntl.LOCK_EX)
        for left_try in (2, 1, 0):   # 다른 작업이 그 폴더를 고치는 중이면 잠시 뒤에 다시 한다
            try:
                left = unsaved(root)
                if not left:
                    return say("담을 것이 없음")
                now, sub = datetime.datetime.now(), subprocess.run(["git", "-C", root, "log", "-1", "--format=%h %s", a.commit], capture_output=True, text=True).stdout.strip()
                with tempfile.TemporaryDirectory() as td:
                    a.note = os.path.join(td, "기록.md")
                    with open(a.note, "w", encoding="utf-8") as f:
                        f.write(f"# {me} — {now:%Y-%m-%d %H:%M} 저절로 저장한 기록\n\n- 저장한 까닭: {a.why}\n- 커밋: {sub}\n"
                                f"- 무엇을 왜 했는지: 저장소 main 의 `작업일지/{me}.md` 에서 이 시각 앞의 기록을 본다\n- 담은 폴더:\n"
                                + "".join(f"  - `{f_}` · {mb:.0f}MB · {w}\n" for f_, mb, w in left)
                                + "- 앞 기록에 담긴 파일은 다시 담지 않았다. 어느 기록에 있는지는 `담은파일.csv` 에 있다\n")
                    a.name, a.date, a.folders, a.show = f"{me}_{now:%H%M%S}", f"{now:%Y%m%d}", [x[0] for x in left], []
                    save(a, again=False)
                return say(f"저장함 {a.date}_{a.name}")
            except (Exception, SystemExit) as e:
                if not left_try:
                    say(f"저장하지 못함 — {e}")
                    return 1
                time.sleep(20)


def failed(root):
    """저절로 저장한 마지막 결과가 실패인 작업 폴더의 줄들"""
    last, p = {}, log_path(root)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for x in f:
                if m := re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d (.+?): ", x):
                    last[m[1]] = x.strip()
    return "; ".join(x for x in last.values() if "저장하지 못함" in x)


def message(root, most=60):
    left = unsaved(root)
    if not left:
        return f"[작업기록] {os.path.basename(root)}: 드라이브에 담지 않은 폴더 0개"
    return (f"[작업기록] {os.path.basename(root)}: 드라이브에 담지 않은 폴더 {len(left)}개" + "".join(f"\n  {f} · {mb:.0f}MB · {w}" for f, mb, w in left[:most])
            + (f"\n  … 그 밖에 {len(left) - most}개" if len(left) > most else "") + "\n  python3 scripts/work_records.py save 로 저장하거나, 남길 것이 아니면 skip 으로 적습니다")


def check(a):
    root = os.path.abspath(a.folder)
    print(message(root))
    return 1 if unsaved(root) else 0


def skip(a):
    root = os.path.abspath(a.root)
    f = nfc(os.path.relpath(os.path.join(root, a.folder), root))
    if f.startswith("..") or not os.path.isdir(os.path.join(root, f)):
        sys.exit(f"작업 폴더 안에 없는 폴더다: {f}")
    add_row({"날짜": datetime.date.today().strftime("%Y%m%d"), "이름": "담지 않음", "작업 폴더": nfc(os.path.basename(root)), "담은 폴더": f, "저장한 때": f"{time.time():.0f}", "비고": a.why})
    print(f"담지 않아도 되는 폴더로 적음: {f}")


def is_uploaded(path):
    code = "import Foundation\nlet u=URL(fileURLWithPath:CommandLine.arguments[1])\nlet v=try u.resourceValues(forKeys:[.ubiquitousItemIsUploadedKey])\nprint(v.ubiquitousItemIsUploaded == true ? \"올라감\" : \"아님\")"
    with tempfile.TemporaryDirectory() as td:
        s = os.path.join(td, "u.swift")
        with open(s, "w") as f:
            f.write(code)
        return subprocess.run(["swift", s, path], capture_output=True, text=True).stdout.strip() == "올라감"


def clear(a):
    root, me = os.path.abspath(a.root), nfc(os.path.basename(os.path.abspath(a.root)))
    r = next((r for r in rows() if f"{r['날짜']}_{r['이름']}" == nfc(a.record) and r["작업 폴더"] == me), None)
    if not r or not r["묶음 sha256"]:
        sys.exit(f"이 작업 폴더에서 저장한 기록이 아니다: {a.record}")
    parts = saved(root, r["담은 폴더"].split("; "))   # 저절로 저장한 기록은 앞 기록에 담긴 파일을 빼므로 함께 본다
    for q in parts:
        box = os.path.join(store(), f"{q['날짜']}_{q['이름']}")
        second = "블렌더.zip" if os.path.isfile(os.path.join(box, "블렌더.zip")) else "임시폴더.zip"   # 2026-12-31 앞의 기록은 임시폴더.zip 이다
        for n, want in (("전체.zip", q["묶음 sha256"]), (second, q.get("임시 묶음 sha256"))):
            z = os.path.join(box, n)
            if want and (not os.path.isfile(z) or sha(z) != want):
                sys.exit(f"드라이브의 {z} 이 저장할 때와 다르다. 지우지 않았다.")
            if want and not is_uploaded(z):
                sys.exit(f"드라이브에 {z} 이 아직 다 올라가지 않았다. 지우지 않았다.")
    folders = [f for f in r["담은 폴더"].split("; ") if os.path.isdir(os.path.join(root, f)) and not IN_USE & set(f.split("/"))]
    for f in folders:   # 저장소의 스크립트가 읽는 폴더는 지우면 그것이 돌지 않는다
        used = subprocess.run(["git", "-C", root, "-c", "core.quotepath=off", "grep", "-lF", f, "--", "scripts", "viewer", "blender", "contents"], capture_output=True, text=True).stdout.split("\n")[:-1]
        code = [u for u in used if u.endswith((".py", ".mjs", ".js", ".sh", ".html"))]
        if code or (used and not a.refs_ok):
            sys.exit(f"{f} 를 읽거나 가리키는 파일이 있어 지우지 않았다: {', '.join((code or used)[:5])}")
    if not folders:
        sys.exit("지울 폴더가 없다.")
    have = packed(parts)
    every = [os.path.relpath(os.path.join(q, n), root) for f in folders for q, _, fs in os.walk(os.path.join(root, f)) for n in fs if n != ".DS_Store" and not n.endswith(".pyc")]
    links = [p for p in every if os.path.islink(os.path.join(root, p))]
    every = [p for p in every if p not in set(links)]
    temp = [p for p in every if in_temp(os.path.dirname(p)) and not p.lower().endswith(".pdf")]   # 담지 않기로 한 것이어서 드라이브에 없어도 된다
    kept = set(temp)
    git, reg = in_git(root, [p for p in every if p not in kept]), registered()
    lost = links + [p for p in every if p not in kept and p not in git and (nfc(p), h := sha(os.path.join(root, p))) not in have and h not in reg]
    if lost:
        sys.exit(f"드라이브에도 저장소에도 없는 파일 {len(lost)}개가 있어 지우지 않았다: " + ", ".join(lost[:8]))
    for f in folders:
        shutil.rmtree(os.path.join(root, f))
    print(f"지움: {', '.join(folders)} (파일 {len(every)}개, 그 가운데 담지 않은 임시 파일 {len(temp)}개, 말씀 {a.said}). 자료는 드라이브 {TOP} 의 {', '.join(q['날짜'] + '_' + q['이름'] for q in parts)} 에 있다")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("save"); p.add_argument("--name", required=True); p.add_argument("--note", required=True); p.add_argument("--folders", nargs="+", required=True)
    p.add_argument("--show", nargs="*", default=[]); p.add_argument("--commit", default=""); p.add_argument("--date", default=datetime.date.today().strftime("%Y%m%d")); p.set_defaults(f=save)
    u = sub.add_parser("auto"); u.add_argument("--commit", default="HEAD"); u.add_argument("--why", required=True); u.set_defaults(f=auto)
    p = sub.add_parser("check"); p.add_argument("folder", nargs="?", default=ROOT); p.set_defaults(f=check)
    q = sub.add_parser("skip"); q.add_argument("folder"); q.add_argument("--why", required=True); q.set_defaults(f=skip)
    c = sub.add_parser("clear"); c.add_argument("record"); c.add_argument("--said", required=True); c.add_argument("--refs-ok", action="store_true"); c.set_defaults(f=clear)
    for x in (sub.choices["save"], u, q, c):
        x.add_argument("--root", default=ROOT)
    a = ap.parse_args()
    sys.exit(a.f(a) or 0)
