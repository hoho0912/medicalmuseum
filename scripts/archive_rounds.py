#!/usr/bin/env python3
"""끝난 회차의 블렌더 사본을 구글 드라이브로 옮긴다 (2026-12-23 사용자 지시. 2026-12-30 사용자 말씀으로 외장 디스크 T31에서 드라이브로 바꿈 — 밖에서도 열 수 있게).

왜 있는가: blend_look.py before --new 는 앞 회차 폴더에 날짜를 붙여 두기만 하고, model_swap.py 는 시도를 닫아도
  저장해 둔 원래 파일을 그대로 두어, 끝난 회차의 사본이 이 PC에 계속 쌓였다.
부르는 곳: blend_look.py before(새 회차를 시작할 때), model_swap.py accept·rollback(시도를 닫을 때). 손으로 돌려도 된다.

옮기는 것(끝난 회차):
  1. out/blend_look/<모델 id>_<날짜-시각>/          새 회차가 시작돼 날짜가 붙은 앞 회차
  2. out/blend_look/<모델 id>/                      그 모델의 시도가 이 폴더를 마지막으로 고친 뒤에 닫힌 것
  3. out/model_trials/<시도>/                       닫힌 시도(합격·되돌림·닫음)
  4. blender/*.blend1 등                            블렌더가 저장할 때 남기는 앞 저장본. 시도가 닫혔거나 하루 넘게 바뀌지 않은 것
옮기지 않는 것: 「시도 중」인 시도와 그 모델의 날짜 없는 blend_look 폴더, 블렌더 원본(.blend), git 이 추적하는 파일, 후보(out/candidates).

옮기는 법: 드라이브 폴더에 복사 → 파일마다 sha256 대조 → 원래 자리를 드라이브를 가리키는 링크로 바꿈(4번은 링크 없이 옮김).
  링크가 남으므로 blend_look.py restore 와 model_swap.py rollback 은 드라이브 앱이 켜져 있으면 그대로 돈다(이 맥에 사본이 없으면 드라이브에서 받아 온다).
  드라이브 폴더가 없거나 대조가 다르면 PC의 것을 그대로 두고 알린다. 남은 것은 다음에 불릴 때 옮긴다.
보관하는 곳: 구글 드라이브 대한의원_작업기록/블렌더_회차/<작업 폴더 이름>/<작업 폴더 안의 경로>

쓰는 법:
  python3 scripts/archive_rounds.py              # 이 작업 폴더
  python3 scripts/archive_rounds.py --all        # 이 저장소의 모든 작업 폴더
  python3 scripts/archive_rounds.py --all --list # 옮길 것만 보임
"""
import argparse
import datetime
import fcntl
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import originals

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DISK = originals.drive_root()   # 드라이브 폴더가 이 맥에 없으면 빈 글자
DEST = os.path.join(DISK or "/드라이브없음", "대한의원_작업기록/블렌더_회차")
DATED = re.compile(r"_\d{8}-\d{6}$")
OPEN = "시도 중"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def files_of(p):
    if os.path.isfile(p):
        return [""]
    return sorted(os.path.relpath(os.path.join(r, f), p) for r, _, fs in os.walk(p) for f in fs if f != ".DS_Store")


def size_of(p):
    return sum(os.path.getsize(os.path.join(p, f) if f else p) for f in files_of(p))


def newest(p):
    return max((os.path.getmtime(os.path.join(p, f)) for f in files_of(p)), default=0)


def trials(root):
    """열린 시도의 모델 id 모음과, 모델마다 시도가 닫힌 마지막 시각."""
    opened, closed, done = set(), {}, []
    for sp in sorted(glob.glob(os.path.join(glob.escape(root), "out/model_trials/*/state.json"))):
        with open(sp, encoding="utf-8") as f:
            s = json.load(f)
        if s.get("status") == OPEN:
            opened.update(s["ids"])
            continue
        done.append(os.path.dirname(sp))
        stamp = s.get("accepted") or s.get("rolledBack")
        t = datetime.datetime.strptime(stamp, "%Y%m%d-%H%M%S").timestamp() if stamp else os.path.getmtime(sp)
        for i in s["ids"]:
            closed[i] = max(closed.get(i, 0), t)
    return opened, closed, done


def ended(root):
    """끝난 회차의 (경로, 링크를 남기는가) 목록."""
    opened, closed, done = trials(root)
    out = []
    look = os.path.join(root, "out/blend_look")
    if not os.path.islink(look):
        for d in sorted(glob.glob(os.path.join(glob.escape(look), "*"))):
            name = os.path.basename(d)
            if os.path.islink(d) or not os.path.isdir(d):
                continue
            if DATED.search(name) or (name not in opened and newest(d) <= closed.get(name, 0)):
                out.append((d, True))
    if not os.path.islink(os.path.join(root, "out/model_trials")):
        out += [(d, True) for d in done if not os.path.islink(d)]
    for f in sorted(glob.glob(os.path.join(glob.escape(root), "blender/*.blend[0-9]*"))):
        name, t = os.path.basename(f).split(".blend")[0], os.path.getmtime(f)
        if not os.path.islink(f) and (time.time() - t > 86400 or (name not in opened and t <= closed.get(name, 0))):
            out.append((f, False))
    if out:
        r = subprocess.run(["git", "-C", root, "ls-files", "-z", "--", "out/blend_look", "out/model_trials", "blender"], capture_output=True, text=True)
        tracked = [os.path.join(root, x) for x in r.stdout.split("\0") if x]
        out = [(p, k) for p, k in out if not any(t == p or t.startswith(p + "/") for t in tracked)]
    return out


def move(root, p, link, dest):
    rel = os.path.relpath(p, root)
    if not link:
        rel += "_" + datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y%m%d-%H%M%S")
    to = os.path.join(dest, os.path.basename(root), rel)
    if os.path.lexists(to):
        to += "_" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    names = files_of(p)
    if os.path.isdir(p) and any(os.path.islink(os.path.join(r, x)) for r, ds, fs in os.walk(p) for x in ds + fs):
        raise RuntimeError("안에 링크가 있어 옮기지 않음")
    if shutil.disk_usage(dest).free < size_of(p) + (1 << 30):
        raise RuntimeError("이 맥에 남은 용량이 모자라 드라이브 폴더에 복사하지 못함")
    part, before = to + ".옮기는중", {}
    if os.path.isdir(part):
        shutil.rmtree(part)
    for n in names:
        a, b = (os.path.join(p, n), os.path.join(part, n)) if n else (p, part)
        os.makedirs(os.path.dirname(b), exist_ok=True)
        st = os.stat(a)
        shutil.copyfile(a, b)
        os.utime(b, (st.st_atime, st.st_mtime))
        before[a] = (st.st_size, st.st_mtime_ns)
        if sha(a) != sha(b):
            raise RuntimeError(f"복사본이 다름: {n or rel}")
    if not names:
        os.makedirs(part, exist_ok=True)
    if files_of(p) != names or any((os.stat(a).st_size, os.stat(a).st_mtime_ns) != v for a, v in before.items()):
        raise RuntimeError("옮기는 동안 파일이 바뀜")
    os.rename(part, to)
    if link:
        old = p + ".지울것"
        os.rename(p, old)
        os.symlink(to, p)
        shutil.rmtree(old)
    else:
        os.remove(p)
    return to


def archive(root=BASE, dest=DEST, show=False):
    """끝난 회차를 옮긴다. 옮기지 못해도 부른 명령은 멈추지 않게, 예외를 던지지 않고 알리기만 한다."""
    root = os.path.realpath(root)
    result = {"moved": 0, "bytes": 0, "left": []}
    try:
        items = ended(root)
        if show or not items:
            for p, _ in items:
                print(f"{size_of(p) / 1e6:8.1f}MB  {p}")
                result["moved"] += 1
                result["bytes"] += size_of(p)
            return result
        if dest == DEST and not os.path.isdir(DISK):
            result["left"] = [p for p, _ in items]
            print(f"[회차 보관] 드라이브 폴더를 찾지 못해 끝난 회차 {len(items)}개가 이 PC에 남아 있음. 드라이브 앱을 켠 뒤 python3 scripts/archive_rounds.py")
            return result
        os.makedirs(dest, exist_ok=True)
        key = hashlib.sha1(root.encode()).hexdigest()[:12]
        with open(os.path.join(tempfile.gettempdir(), f"archive_rounds_{key}.lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            for p, link in ended(root):
                try:
                    n = size_of(p)
                    to = move(root, p, link, dest)
                    result["moved"] += 1
                    result["bytes"] += n
                    with open(os.path.join(dest, "옮긴목록.tsv"), "a", encoding="utf-8") as f:
                        f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M}\t{n}\t{p}\t{to}\n")
                except (OSError, RuntimeError) as e:
                    result["left"].append(p)
                    print(f"[회차 보관] 옮기지 못함: {p} — {e}")
        print(f"[회차 보관] {os.path.basename(root)}: 끝난 회차 {result['moved']}개 {result['bytes'] / 1e6:.0f}MB를 {dest} 로 옮김, 옮기지 못한 것 {len(result['left'])}개")
    except Exception as e:  # 보관이 안 돼도 모델 작업은 이어져야 한다
        result["left"].append(root)
        print(f"[회차 보관] 멈춤: {root} — {type(e).__name__}: {e}")
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="이 저장소의 모든 작업 폴더")
    ap.add_argument("--list", action="store_true", help="옮길 것만 보임")
    ap.add_argument("--root", default=BASE)
    ap.add_argument("--dest", default=DEST)
    a = ap.parse_args()
    roots = [a.root]
    if a.all:
        r = subprocess.run(["git", "-C", a.root, "-c", "core.quotepath=off", "worktree", "list", "--porcelain", "-z"], capture_output=True, text=True, check=True)
        roots = [x[9:] for x in r.stdout.split("\0") if x.startswith("worktree ")]
    res = [archive(x, a.dest, a.list) for x in roots]
    print(f"합계 {sum(x['moved'] for x in res)}개 {sum(x['bytes'] for x in res) / 1e9:.2f}GB, 옮기지 못한 것 {sum(len(x['left']) for x in res)}개")
    sys.exit(1 if any(x["left"] for x in res) else 0)


if __name__ == "__main__":
    main()
