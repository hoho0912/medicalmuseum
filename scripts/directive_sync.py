#!/usr/bin/env python3
"""작업 폴더마다 있는 지시대장을 main 에 모아 커밋한다 (2026-12-26 사용자 지시).

왜 있는가: 지시대장은 작업 폴더마다 따로 쓰고 `.gitignore` 에 빠져 있어 작업 폴더를 지우면 그 폴더의 지시 기록이 함께 사라진다.
무엇을 하는가:
  - 각 작업 폴더의 `지시대장.md`(와 `지시대장-archive-*.md`·`지시대장*보관*.md`)를 읽어 main 의 `지시대장/<작업 폴더 이름>.md` 로 커밋한다. 작업 브랜치에는 커밋하지 않는다.
  - `지시대장/목록.md` 에 모든 폴더의 지시 기록을 최신순으로 모은다. 앞 지시를 찾을 때 이 파일을 먼저 연다.
  - 한 번 들어간 기록은 폴더 대장에서 없어져도 main 에 남긴다(폴더를 지우거나 같은 이름으로 새로 만들어도 같다).
  - 지시대장이 없는 작업 폴더에는 머리만 있는 `지시대장.md` 를 만들어 둔다.
  - 바뀐 것이 없으면 커밋하지 않는다. main 폴더의 다른 변경은 건드리지 않는다.
누가 부르는가: 클로드 훅 ~/.claude/hooks/worklog-autocommit.js, 안티그래비티 훅 ~/.gemini/config/antigravity-records-autocommit.py(대장을 고친 직후), git 훅 post-commit·post-merge·post-checkout(에이전트 종류와 관계없음).
못 하는 것: 지시대장에 적지 않은 말씀은 모이지 않는다. 훅이 없는 도구가 대장만 고치고 커밋하지 않으면 다음 커밋이나 다음 기록 때 모인다.
공개본: scripts/publish_github.py 가 `지시대장/` 를 뺀다.

쓰는 법:
  python3 scripts/directive_sync.py          # 모아서 커밋
  python3 scripts/directive_sync.py status   # 폴더마다 대장의 마지막 기록과 main 에 있는 마지막 기록
"""
import fcntl
import glob
import os
import re
import subprocess
import sys
import tempfile
import time

DIR, INDEX, REF = "지시대장", "지시대장/목록.md", "refs/heads/main"
KEPT = "## 폴더 대장에는 이제 없는 앞 기록"
NOTE = "<!-- scripts/directive_sync.py 가 작업 폴더의 지시대장.md 에서 옮긴 사본. 여기서 고치지 않고 그 폴더의 지시대장.md 를 고친다 -->"
TABLE_HDR = "| 시각 | 말씀 원문 | 처리 | 상태 |\n|---|---|---|---|"
SEP_RE = re.compile(r"^\|[\s:-]+(?:\|[\s:-]+)+\|?\s*$")
DATE_RE = re.compile(r"(20\d\d-\d\d-\d\d)(?:[^\d\n]{0,3}(\d\d:[\dx]{2}))?")
PIPE_SPLIT = re.compile(r"(?<!\\)\|")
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


def norm(s):
    return re.sub(r"\s+", " ", s.strip())


def parse_cells(line):
    s = line.strip()
    if not s.startswith("|"):
        return None
    if SEP_RE.match(s):
        return None
    inner = s[1:-1] if s.endswith("|") else s[1:]
    cells = [c.strip() for c in PIPE_SPLIT.split(inner)]
    if len(cells) < 2:
        return None
    if cells[0] in ("시각", "번호", "일시", "일시(KST)"):
        return None
    # 시각(날짜)이 첫째 또는 둘째 칸에 있는 행만 기록 행으로 본다
    if not (DATE_RE.search(cells[0]) or (len(cells) >= 2 and DATE_RE.search(cells[1]))):
        return None
    return cells


def row_info(line):
    cells = parse_cells(line)
    if not cells:
        return None
    if DATE_RE.search(cells[0]):
        when_cell, speech_cell = cells[0], cells[1]
        status_cell = cells[3] if len(cells) >= 4 else (cells[-1] if len(cells) >= 3 else "")
    else:
        when_cell = cells[1]
        speech_cell = cells[2] if len(cells) >= 3 else ""
        status_cell = cells[3] if len(cells) >= 4 else ""
    key = (norm(when_cell), norm(speech_cell))
    return key, when_cell.strip(), speech_cell.strip(), status_cell.strip(), line.rstrip()


def split_rows(text):
    """[(key, when_cell, speech_cell, status_cell, raw_line)]"""
    rows = []
    for line in text.splitlines():
        info = row_info(line)
        if info:
            rows.append(info)
    return rows


def when_sort_key(when_cell):
    m = DATE_RE.search(when_cell)
    return (m.group(1), m.group(2) or "") if m else ("", "")


def merged(src, extra, old):
    """폴더 대장(src)을 앞에 두고, 보관 파일과 main 사본에만 있는 행을 뒤에 남긴다."""
    body = src.rstrip() + "\n"
    seen = {r[0] for r in split_rows(src)}
    rest = []
    cleaned_old = old.replace(NOTE + "\n", "").replace(KEPT + "\n", "")
    for t in extra + [cleaned_old]:
        for key, when_cell, _speech, _status, raw in split_rows(t):
            if key not in seen:
                seen.add(key)
                rest.append((when_sort_key(when_cell), raw))
    rest.sort(key=lambda r: r[0], reverse=True)
    if rest:
        tail = f"\n{KEPT}\n\n{TABLE_HDR}\n" + "\n".join(raw for _, raw in rest) + "\n"
    else:
        tail = ""
    return NOTE + "\n" + body + tail


def index(files):
    rows, seen, last = [], set(), []
    for p in sorted(files, key=lambda p: (p.startswith(DIR + "/보관/"), p)):
        name = p[len(DIR) + 1:-3]
        mine = split_rows(files[p])
        if mine:
            last.append((max(when_sort_key(r[1]) for r in mine), name, len(mine)))
        for key, when_cell, speech, status, _raw in mine:
            if key not in seen:
                seen.add(key)
                rows.append((when_sort_key(when_cell), name, when_cell, status, speech))
    rows.sort(key=lambda r: r[0], reverse=True)
    last.sort(reverse=True)
    out = [
        "# 지시대장 목록", "",
        "모든 작업 폴더의 지시대장 기록을 최신순으로 모은 것이다. `scripts/directive_sync.py` 가 만든다. 처리 내용과 전문은 `지시대장/<폴더>.md` 에서 찾는다.", "",
        "| 작업 폴더 | 마지막 기록 | 기록 수 |", "|---|---|---|",
    ]
    out += [f"| {n} | {' '.join(w).strip()} | {c} |" for w, n, c in last]
    out += ["", "## 기록"]
    day = None
    for w, n, when_cell, status, speech in rows:
        if w[0] != day:
            day = w[0]
            out += ["", f"### {day}"]
        time_part = re.sub(r"^20\d\d-\d\d-\d\d\s*", "", when_cell).strip()
        speech_one = re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", " ", speech, flags=re.I)).strip()
        st_tag = f"[{status}] " if status else ""
        head = f"[{n}] {time_part} {st_tag}".strip()
        out.append(f"- {head} {speech_one}".rstrip())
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


def extra_files(w):
    esc = glob.escape(w)
    paths = sorted(set(glob.glob(os.path.join(esc, "지시대장-archive-*.md")) + glob.glob(os.path.join(esc, "지시대장*보관*.md"))))
    return [read(p) for p in paths]


def sync(d):
    ws = worktrees(d)
    first = ws[0][0]
    for w, _b in ws:
        p = os.path.join(w, "지시대장.md")
        if not os.path.exists(p):
            with open(p, "x", encoding="utf-8") as f:
                f.write(
                    f"# 지시대장 — {os.path.basename(first)} (작업 폴더 {folder_name(w, first)})\n\n"
                    "사용자가 「지시」라는 낱말을 넣어 하신 말씀만 적습니다. 말씀 칸에는 원문만 적습니다.\n\n"
                    f"{TABLE_HDR}\n"
                )
    for _ in range(4):
        head = git(d, "rev-parse", REF).strip()
        old = tree_files(d, head)
        new = dict(old)
        for w, _b in ws:
            src = read(os.path.join(w, "지시대장.md"))
            extra = extra_files(w)
            p = f"{DIR}/{folder_name(w, first)}.md"
            if not split_rows(src) and not any(split_rows(x) for x in extra) and p not in old:
                continue  # 아직 기록이 없는 폴더
            new[p] = merged(src, extra, old.get(p, ""))
        changed = {p: t for p, t in new.items() if old.get(p) != t}
        if new:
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
        c = git(d, "commit-tree", tree, "-p", head, "-m", f"docs: 지시대장 {names}").strip()
        try:
            git(d, "update-ref", "-m", "directive_sync", REF, c, head)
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
    print("| 작업 폴더 | 폴더 대장의 마지막 기록 | main 에 있는 마지막 기록 | 빠진 기록 |\n|---|---|---|---|")
    bad = 0
    for w, _ in ws:
        n = folder_name(w, ws[0][0])
        p = os.path.join(w, "지시대장.md")
        a = split_rows(read(p)) if os.path.exists(p) else []
        b = split_rows(have.get(f"{DIR}/{n}.md", ""))
        b_exact = {(r[0], norm(r[4])) for r in b}
        miss = [r for r in a if (r[0], norm(r[4])) not in b_exact]
        bad += bool(miss)
        f = lambda q: " ".join(max((when_sort_key(r[1]) for r in q), default=("없음", ""))).strip()  # noqa: E731
        print(f"| {n} | {f(a)} | {f(b)} | {len(miss)} |")
    return 1 if bad else 0


def main():
    d = git(os.getcwd(), "rev-parse", "--show-toplevel").strip()
    if sys.argv[1:] == ["status"]:
        sys.exit(status(d))
    lock = os.path.join(os.path.abspath(os.path.join(d, git(d, "rev-parse", "--git-common-dir").strip())), "directive_sync.lock")
    with open(lock, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            print("[지시대장] " + sync(d))
        except (RuntimeError, OSError, ValueError) as e:
            print(f"[지시대장] 커밋하지 못함: {e}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
