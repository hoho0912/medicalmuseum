#!/usr/bin/env python3
"""작업 폴더마다 있는 작업일지를 main 에 모아 커밋한다 (2026-12-23 사용자 지시).

왜 있는가: 작업일지는 작업 폴더마다 따로 쓴다. 2026-12-17 에는 훅이 그 폴더의 브랜치에 커밋해 코드 이력에 섞이고 합칠 때 부딪쳤고,
  2026-12-18 에 저장소에서 뺀 뒤로는 main 에 기록이 없고 작업 폴더를 지우면 일지도 없어졌다.
무엇을 하는가:
  - 각 작업 폴더의 `작업일지.md`(와 작업일지-archive-*.md)를 읽어 main 의 `작업일지/<작업 폴더 이름>.md` 로 커밋한다. 작업 브랜치에는 커밋하지 않는다.
  - `작업일지/목록.md` 에 모든 폴더의 기록 제목을 최신순으로 적는다. 앞 작업을 찾을 때 이 파일을 먼저 연다.
  - 한 번 들어간 기록은 폴더 일지에서 없어져도 main 에 남긴다(폴더를 지우거나 같은 이름으로 새로 만들어도 같다).
  - 일지가 없는 작업 폴더에는 머리만 있는 `작업일지.md` 를 만들어 둔다.
  - 바뀐 것이 없으면 커밋하지 않는다. main 폴더의 다른 변경은 건드리지 않는다.
누가 부르는가: 클로드 훅 ~/.claude/hooks/worklog-autocommit.js(일지를 고친 직후), git 훅 post-commit·post-merge·post-checkout(에이전트 종류와 관계없음).
못 하는 것: 일지에 적지 않은 일은 모이지 않는다. 클로드가 아닌 에이전트가 일지만 고치고 커밋하지 않으면 다음 커밋이나 다음 클로드 기록 때 모인다.
합칠 때: 작업 브랜치를 main 에 합치면 그 작업 폴더의 out/ 과 sources/external_staging/ 을 드라이브에 저장한다(scripts/work_records.py auto, 2026-12-30).
공개본: scripts/publish_github.py 가 `작업일지/` 를 뺀다.

쓰는 법:
  python3 scripts/worklog_sync.py          # 모아서 커밋
  python3 scripts/worklog_sync.py status   # 폴더마다 일지의 마지막 기록과 main 에 있는 마지막 기록
"""
import fcntl
import glob
import os
import re
import subprocess
import sys
import tempfile
import time

DIR, INDEX, REF = "작업일지", "작업일지/목록.md", "refs/heads/main"
KEPT = "## 폴더 일지에는 이제 없는 앞 기록"
NOTE = "<!-- scripts/worklog_sync.py 가 작업 폴더의 작업일지.md 에서 옮긴 사본. 여기서 고치지 않고 그 폴더의 작업일지.md 를 고친다 -->"
DATED = re.compile(r"(?m)^(?=#{2,3} [^\n]*20\d\d-\d\d-\d\d)")
ENV = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_PREFIX")}
ENV["SHARED_SYNC"] = "1"


def git(d, *a, data=None, check=True, env=None):
    r = subprocess.run(["git", "-C", d, "-c", "core.quotepath=off", *a], input=data, capture_output=True, env=env or ENV)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a[:3])}: {r.stderr.decode(errors='replace').strip()[-300:]}")
    return r.stdout.decode("utf-8", errors="replace")


def worktrees(d):
    out, cur = [], {}
    for l in git(d, "worktree", "list", "--porcelain").split("\n") + [""]:
        if l:
            k, _, v = l.partition(" ")
            cur[k] = v
        elif cur:
            if os.path.isdir(cur.get("worktree", "")) and "bare" not in cur:
                out.append((cur["worktree"], cur.get("branch", "")))
            cur = {}
    return out


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def split(text):
    """(첫 기록 앞의 글, [(제목 줄, 기록 전체)])"""
    parts = DATED.split(text)
    head = "" if DATED.match(parts[0]) else parts.pop(0)
    return head, [(p.split("\n", 1)[0].strip(), p.rstrip() + "\n") for p in parts if p.strip()]


def when(title):
    m = re.search(r"(20\d\d-\d\d-\d\d)(?:[^\d\n]{0,3}(\d\d:[\dx]{2}))?", title)
    return (m.group(1), m.group(2) or "") if m else ("", "")


def merged(src, extra, old):
    """폴더 일지(src)를 앞에 두고, 보관 파일과 main 사본에만 있는 기록을 뒤에 남긴다."""
    body = src.rstrip() + "\n"
    seen = {t for t, _ in split(src)[1]}
    rest = []
    for t in extra + [old.replace(NOTE + "\n", "").replace(KEPT + "\n", "")]:
        for title, sec in split(t)[1]:
            if title not in seen:
                seen.add(title)
                rest.append((when(title), sec))
    rest.sort(key=lambda r: r[0], reverse=True)
    return NOTE + "\n" + body + (f"\n{KEPT}\n\n" + "\n".join(s for _, s in rest) if rest else "")


def index(files):
    rows, seen, last = [], set(), []
    for p in sorted(files, key=lambda p: (p.startswith(DIR + "/보관/"), p)):
        name = p[len(DIR) + 1:-3]
        mine = [t for t, _ in split(files[p])[1] if "이어받기" not in t]
        if mine:
            last.append((max(when(t) for t in mine), name, len(mine)))
        for t in mine:
            if t not in seen:
                seen.add(t)
                rows.append((when(t), name, re.sub(r"^#+\s*", "", t)))
    rows.sort(key=lambda r: r[0], reverse=True)
    last.sort(reverse=True)
    out = ["# 작업일지 목록", "",
           "모든 작업 폴더의 작업일지 제목을 최신순으로 모은 것이다. `scripts/worklog_sync.py` 가 만든다. 내용은 `작업일지/<폴더>.md` 에서 그 제목으로 찾는다.", "",
           "| 작업 폴더 | 마지막 기록 | 기록 수 |", "|---|---|---|"]
    out += [f"| {n} | {' '.join(w).strip()} | {c} |" for w, n, c in last]
    out += ["", "## 기록"]
    day = None
    for w, n, t in rows:
        if w[0] != day:
            day = w[0]
            out += ["", f"### {day}"]
        out.append(f"- [{n}] " + re.sub(r"^20\d\d-\d\d-\d\d\s*", "", t))
    return "\n".join(out) + "\n"


def tree_files(d, rev):
    out = {}
    for p in git(d, "ls-tree", "-r", "-z", "--name-only", rev, "--", DIR + "/", check=False).split("\0"):
        if p.endswith(".md") and p != INDEX:
            out[p] = git(d, "show", f"{rev}:{p}")
    return out


def folder_name(d, first):
    return "main" if d == first else os.path.basename(d)


def busy(d):
    gd = git(d, "rev-parse", "--absolute-git-dir").strip()
    return any(os.path.exists(os.path.join(gd, x)) for x in ("index.lock", "MERGE_HEAD", "rebase-merge", "rebase-apply", "CHERRY_PICK_HEAD"))


def sync(d):
    ws = worktrees(d)
    first = ws[0][0]
    for w, b in ws:
        p = os.path.join(w, "작업일지.md")
        if not os.path.exists(p):
            with open(p, "x", encoding="utf-8") as f:
                f.write(f"# 작업일지 — {os.path.basename(first)} (작업 폴더 {os.path.basename(w)} · 브랜치 {b.replace('refs/heads/', '') or '없음'})\n\n## 누적 작업 기록\n")
    for _ in range(4):
        head = git(d, "rev-parse", REF).strip()
        old = tree_files(d, head)
        new = dict(old)
        for w, _b in ws:
            src = read(os.path.join(w, "작업일지.md"))
            extra = [read(p) for p in sorted(glob.glob(os.path.join(glob.escape(w), "작업일지-archive-*.md")))]
            p = f"{DIR}/{folder_name(w, first)}.md"
            if not split(src)[1] and not extra and p not in old:
                continue  # 아직 기록이 없는 폴더
            new[p] = merged(src, extra, old.get(p, ""))
        changed = {p: t for p, t in new.items() if old.get(p) != t}
        idx = index(new)
        if git(d, "show", f"{head}:{INDEX}", check=False) != idx:
            changed[INDEX] = idx
        if not changed:
            return "바뀐 것 없음"
        holder = next((w for w, b in ws if b == REF), None)
        if holder and busy(holder):
            time.sleep(0.6)
            continue
        fd, tmp = tempfile.mkstemp()
        os.close(fd)
        os.remove(tmp)
        env = dict(ENV, GIT_INDEX_FILE=tmp)
        blobs = {}
        try:
            git(d, "read-tree", head, env=env)
            for p, t in changed.items():
                blobs[p] = git(d, "hash-object", "-w", "--stdin", data=t.encode()).strip()
                git(d, "update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
            tree = git(d, "write-tree", env=env).strip()
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        names = ", ".join(sorted(p[len(DIR) + 1:-3] for p in changed if p != INDEX)) or "목록"
        c = git(d, "commit-tree", tree, "-p", head, "-m", f"docs: 작업일지 {names}").strip()
        try:
            git(d, "update-ref", "-m", "worklog_sync", REF, c, head)
        except RuntimeError:
            continue  # 그사이 main 이 앞으로 갔으면 다시 읽는다
        if holder:
            for p, h in blobs.items():
                git(holder, "update-index", "--add", "--cacheinfo", f"100644,{h},{p}")
                f = os.path.join(holder, p)
                os.makedirs(os.path.dirname(f), exist_ok=True)
                with open(f + ".tmp", "w", encoding="utf-8") as o:
                    o.write(changed[p])
                os.replace(f + ".tmp", f)
        return f"main 에 커밋 {c[:7]} ({names})"
    raise RuntimeError("main 폴더에서 다른 git 작업이 끝나지 않아 커밋하지 못함 — 다음 기록 때 다시 한다")


def status(d):
    ws = worktrees(d)
    have = tree_files(d, REF)
    print("| 작업 폴더 | 폴더 일지의 마지막 기록 | main 에 있는 마지막 기록 | 빠진 기록 |\n|---|---|---|---|")
    bad = 0
    for w, _ in ws:
        n = folder_name(w, ws[0][0])
        p = os.path.join(w, "작업일지.md")
        a = split(read(p))[1] if os.path.exists(p) else []
        b = split(have.get(f"{DIR}/{n}.md", "").replace(KEPT + "\n", ""))[1]
        miss = [t for t, s in a if (t, s) not in b]
        bad += bool(miss)
        f = lambda q: " ".join(max((when(t) for t, _ in q), default=("없음", ""))).strip()  # noqa: E731
        print(f"| {n} | {f(a)} | {f(b)} | {len(miss)} |")
    return 1 if bad else 0


def main():
    d = git(os.getcwd(), "rev-parse", "--show-toplevel").strip()
    if sys.argv[1:] == ["status"]:
        sys.exit(status(d))
    lock = os.path.join(os.path.abspath(os.path.join(d, git(d, "rev-parse", "--git-common-dir").strip())), "worklog_sync.lock")
    with open(lock, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            print("[작업일지] " + sync(d))
        except (RuntimeError, OSError, ValueError) as e:
            print(f"[작업일지] 커밋하지 못함: {e}", file=sys.stderr)
            sys.exit(1)
    # 작업 폴더에만 있는 원본은 폴더를 지우면 없어진다. 알리기만 한다(기준문서/원본자료_보관기준.md)
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import drive_originals
        if left := drive_originals.folder_only():
            print(f"[원본] 드라이브에 올리지 않고 작업 폴더에만 있는 원본 {len(left)}개: {', '.join(left[:3])} … python3 scripts/drive_originals.py add 로 올립니다")
    except Exception as e:
        print(f"[원본] 작업 폴더의 원본을 견주지 못함: {e}")
    # 작업 브랜치를 main 에 합친 직후에만: 그 작업 폴더의 확인 그림·검수 기록을 드라이브에 저장한다. 지우지는 않는다(같은 기준 5절).
    # 공통 파일을 커밋해 main 에 올라갈 때는 shared_files.py 가 같은 일을 한다
    try:
        import work_records
        if git(d, "symbolic-ref", "-q", "HEAD", check=False).strip() == REF:
            act = os.environ.get("GIT_REFLOG_ACTION", "").split()
            names = act[1:] if act[:1] == ["merge"] else []
            tips = git(d, "log", "-1", "--format=%P", check=False).split()[1:]   # 부딪친 곳을 고치고 커밋으로 끝낸 합치기
            for w, b in worktrees(d)[1:]:
                if b and (b.replace("refs/heads/", "") in names or git(d, "rev-parse", b, check=False).strip() in tips):
                    print(work_records.start(w, "HEAD", "작업 브랜치를 main 에 합침"))
        if bad := work_records.failed(d):
            print(f"[작업기록] 드라이브에 저절로 저장하지 못한 기록이 있습니다: {bad}")
    except (Exception, SystemExit) as e:
        print(f"[작업기록] 드라이브에 저장하지 못함: {e}")


if __name__ == "__main__":
    main()
