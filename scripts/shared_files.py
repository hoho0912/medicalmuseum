#!/usr/bin/env python3
"""규칙과 검사 도구를 이 저장소의 모든 작업 폴더에 똑같이 둔다 (2026-12-18 사용자 지시).

왜 있는가: 작업 폴더마다 브랜치가 달라, 한 폴더에서 규칙을 고쳐도 다른 폴더에는 옛 규칙 파일이 남아 그대로 일하게 된다.
무엇을 하는가: scripts/shared_files.txt 에 적힌 파일이 어느 폴더에서든 커밋되면 나머지 폴더에도 같은 파일을 커밋한다.
  기준은 refs/shared/rules 한 곳에 둔다. 그 폴더에서 같은 파일을 고치던 중이면 고치던 내용과 합치고, 같은 줄이 부딪치면 건너뛰고 알린다.
  새 작업 폴더를 만들면(post-checkout) 규칙을 맞추고 뷰어 부품과 지도 판정 그림을 가져온다.
못 막는가: 커밋하지 않은 규칙(커밋해야 다른 폴더에 적용됨), --no-verify.
  커밋하지 않은 규칙은 status 의 「커밋 전」 칸과 pending 에 적는다(2026-12-23 —
  기준 문서를 한 폴더에서 쓰고 커밋하지 않아 이틀 동안 다른 폴더에 없던 일. 새로 쓴 파일은 status 에 나오지도 않았다).

쓰는 법:
  python3 scripts/shared_files.py status              # 폴더마다 규칙이 같은지, 자료가 몇 커밋 뒤처졌는지
  python3 scripts/shared_files.py pending             # 커밋하지 않아 다른 폴더에 적용되지 않은 규칙(고친 파일과 새로 쓴 파일)
  python3 scripts/shared_files.py pull                # 이 폴더를 기준에 맞춤
  python3 scripts/shared_files.py push                # 커밋한 규칙을 모든 폴더에 적용(post-commit 이 부름)
  python3 scripts/shared_files.py setup               # git 밖의 뷰어 부품·지도 판정 그림을 다른 폴더에서 가져옴
  python3 scripts/shared_files.py catchup <브랜치> [--folder <폴더>]   # 자료까지 그 브랜치에 맞춤. 작업일지·지시대장은 그 폴더 것을 둠
"""
import argparse
import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

REF = "refs/shared/rules"
LIST = "scripts/shared_files.txt"
RECORDS = ("작업일지.md", "작업일지-archive-*.md", "지시대장.md", "지시대장_보관*.md")
ENV = dict(os.environ, SHARED_SYNC="1")
for k in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_PREFIX"):
    ENV.pop(k, None)


def git(d, *a, data=None, check=True, env=None, raw=False):
    r = subprocess.run(["git", "-C", d, "-c", "core.quotepath=off", *a], input=data, capture_output=True, env=env or ENV)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a[:3])}: {r.stderr.decode(errors='replace').strip()[-400:]}")
    return r.stdout if raw else r.stdout.decode(errors="replace").strip()


def top():
    return git(os.getcwd(), "rev-parse", "--show-toplevel")


def worktrees(d):
    out, cur = [], {}
    for l in git(d, "worktree", "list", "--porcelain").split("\n") + [""]:
        if not l:
            if cur.get("worktree") and os.path.isdir(cur["worktree"]) and "bare" not in cur:
                out.append((cur["worktree"], cur.get("branch", "")))
            cur = {}
        else:
            k, _, v = l.partition(" ")
            cur[k] = v
    return out


def tree(d, rev):
    """경로 → (모드, 해시)"""
    r = git(d, "ls-tree", "-r", "-z", rev, check=False)
    return {p: (m.split()[0], m.split()[2]) for m, _, p in (x.partition("\t") for x in r.split("\0") if x)}


def patterns(d, rev):
    t = git(d, "show", f"{rev}:{LIST}", check=False)
    return [l.strip() for l in t.split("\n") if l.strip() and not l.startswith("#")]


def is_shared(p, pats):
    return any(p == q or (os.path.dirname(p) == os.path.dirname(q) and fnmatch.fnmatch(p, q)) for q in pats)


def standard(d):
    return tree(d, REF) if git(d, "rev-parse", "-q", "--verify", REF, check=False) else {}


def pending(d):
    """커밋하지 않아 다른 폴더에 적용되지 않은 공통 파일. [{"folder", "edited", "new"}] — new 는 새로 쓰고 한 번도 커밋하지 않은 파일."""
    std, out = standard(d), []
    for w, _ in worktrees(d):
        pats = set(patterns(w, "HEAD"))
        try:
            with open(os.path.join(w, LIST), encoding="utf-8") as f:
                pats |= {l.strip() for l in f if l.strip() and not l.startswith("#")}
        except OSError:
            pass
        ch = [x for x in git(w, "status", "--porcelain", "-z", "--untracked-files=all", raw=True).decode(errors="replace").split("\0") if len(x) > 3]
        edited = sorted(x[3:] for x in ch if x[:2] != "??" and (x[3:] in std or is_shared(x[3:], pats)))
        new = sorted(x[3:] for x in ch if x[:2] == "??" and is_shared(x[3:], pats))
        if edited or new:
            out.append({"folder": os.path.basename(w), "edited": edited, "new": new})
    return out


def commit_tree(d, files, parent, base, msg):
    """base 트리에 files 를 얹은 커밋을 만든다. 값이 None 이면 지운다. 작업 폴더와 실제 색인은 건드리지 않는다."""
    fd, idx = tempfile.mkstemp()
    os.close(fd)
    os.remove(idx)
    env = dict(ENV, GIT_INDEX_FILE=idx)
    try:
        if base:
            git(d, "read-tree", base, env=env)
        for p, v in files.items():
            if v is None:
                git(d, "update-index", "--force-remove", "--", p, env=env)
            else:
                git(d, "update-index", "--add", "--cacheinfo", f"{v[0]},{v[1]},{p}", env=env)
        t = git(d, "write-tree", env=env)
    finally:
        if os.path.exists(idx):
            os.remove(idx)
    return git(d, "commit-tree", t, *(["-p", parent] if parent else []), "-m", msg)


def publish(d):
    """지금 커밋의 공통 파일 가운데 이번 커밋이 바꾼 것을 기준에 올린다."""
    std, head = standard(d), tree(d, "HEAD")
    pats = patterns(d, "HEAD")
    if not pats:
        return []
    mine = {p: v for p, v in head.items() if is_shared(p, pats)}
    if not std:
        ch = mine
    else:
        touched = git(d, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", "-m", "-z", "HEAD").split("\0")
        ch = {p: mine.get(p) for p in touched if p and is_shared(p, pats) and std.get(p) != mine.get(p)}
        ch.update({p: v for p, v in mine.items() if p not in std})
    if ch:
        old = git(d, "rev-parse", "-q", "--verify", REF, check=False)
        new = commit_tree(d, ch, old, old, f"공통 규칙·도구: {', '.join(sorted(ch))[:200]}\n\n{git(d, 'rev-parse', 'HEAD')}")
        git(d, "update-ref", REF, new)
    return sorted(ch)


def apply(d, branch, by_hand=False):
    """작업 폴더 1개를 기준에 맞춘다. (맞춘 파일, 건너뛴 파일과 까닭)을 돌려준다.
    by_hand: 그 폴더에서 직접 pull 을 부른 때. 부딪치면 고치던 글을 out/ 에 저장하고 기준으로 바꾼다."""
    std, head = standard(d), tree(d, "HEAD")
    want = {p: v for p, v in std.items() if head.get(p) != v}
    if not want:
        return [], []
    gd = git(d, "rev-parse", "--absolute-git-dir")
    if not branch or any(os.path.exists(os.path.join(gd, x)) for x in ("MERGE_HEAD", "rebase-merge", "rebase-apply", "CHERRY_PICK_HEAD")):
        return [], [("전체", "합치거나 되돌리는 중이거나 브랜치가 없음")]
    for _ in range(20):
        if not os.path.exists(os.path.join(gd, "index.lock")):
            break
        time.sleep(0.25)
    else:
        return [], [("전체", "다른 git 명령이 도는 중")]
    ok, skip, write = {}, [], {}
    for p, v in want.items():
        f = os.path.join(d, p)
        new = git(d, "cat-file", "blob", v[1], raw=True)
        cur = open(f, "rb").read() if os.path.isfile(f) else None
        base = git(d, "cat-file", "blob", head[p][1], raw=True) if p in head else None
        staged = git(d, "diff", "--cached", "--name-only", "--", p)
        if staged and git(d, "show", f":{p}", raw=True, check=False) != cur:
            skip.append((p, "일부만 올려 둔 변경이 있음"))
            continue
        if cur is not None and cur != base and cur != new:
            with tempfile.TemporaryDirectory() as t:
                for n, c in (("a", cur), ("b", base or b""), ("c", new)):
                    open(os.path.join(t, n), "wb").write(c)
                m = subprocess.run(["git", "merge-file", "-p", "a", "b", "c"], cwd=t, capture_output=True, env=ENV)
            if m.returncode and by_hand:
                keep = os.path.join(d, "out/규칙_고치던글", time.strftime("%Y%m%d-%H%M%S"), p)
                os.makedirs(os.path.dirname(keep), exist_ok=True)
                with open(keep, "wb") as o:
                    o.write(cur)
                print(f"[공통 규칙] {p}: 고치던 줄이 기준과 부딪쳐 기준으로 바꿨습니다. 고치던 글은 {os.path.relpath(keep, d)} 에 있습니다. 필요한 줄을 다시 넣고 커밋합니다.")
                write[p], ok[p] = new, v
                continue
            if m.returncode:
                skip.append((p, "이 폴더에서 고치던 줄과 부딪침 — 그 폴더에서 python3 scripts/shared_files.py pull"))
                continue
            write[p] = m.stdout
        else:
            write[p] = new
        ok[p] = v
    if ok:
        h = git(d, "rev-parse", "HEAD")
        c = commit_tree(d, ok, h, h, "chore: 공통 규칙·도구를 기준에 맞춤\n\n" + "\n".join(sorted(ok)))
        git(d, "update-ref", "-m", "shared_files", branch, c, h)
        for p, v in ok.items():
            git(d, "update-index", "--add", "--cacheinfo", f"{v[0]},{v[1]},{p}")
            f = os.path.join(d, p)
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f + ".shared_tmp", "wb") as o:
                o.write(write[p])
            os.chmod(f + ".shared_tmp", 0o755 if v[0] == "100755" else 0o644)
            os.replace(f + ".shared_tmp", f)
    return sorted(ok), skip


def install_hooks(d):
    """저장소의 git 훅을 모든 작업 폴더가 함께 쓰는 자리에 둔다."""
    dst = os.path.join(os.path.abspath(os.path.join(d, git(d, "rev-parse", "--git-common-dir"))), "hooks")
    for p, (mode, h) in standard(d).items():
        if p.startswith("scripts/git_hooks/"):
            f = os.path.join(dst, os.path.basename(p))
            body = git(d, "cat-file", "blob", h, raw=True)
            if not os.path.exists(f) or open(f, "rb").read() != body:
                with open(f + ".tmp", "wb") as o:
                    o.write(body)
                os.chmod(f + ".tmp", 0o755)
                os.replace(f + ".tmp", f)


def clone(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if subprocess.run(["cp", "-Rc", src, dst], capture_output=True).returncode:
        (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dst)


def sha(f):
    return hashlib.sha256(open(f, "rb").read()).hexdigest()


def setup(d):
    """git 에 없는 뷰어 부품과 지도 판정 그림을 다른 작업 폴더에서 가져온다."""
    others = [w for w, _ in worktrees(d) if w != d]
    got = []
    nm = "viewer/node_modules"
    if os.path.isdir(os.path.join(d, "viewer")) and not os.path.exists(os.path.join(d, nm)):
        for w in others:
            if os.path.isdir(os.path.join(w, nm)) and not os.path.islink(os.path.join(w, nm)):
                clone(os.path.join(w, nm), os.path.join(d, nm))
                got.append(nm)
                break
    try:
        with open(os.path.join(d, "viewer/data/map_anchor_checks.json"), encoding="utf-8") as f:
            rows = json.load(f)["layers"].values()
    except (OSError, ValueError, KeyError):
        rows = []
    for r in rows:
        p, h = r.get("overlayImage"), r.get("overlaySha256")
        if not p or (os.path.isfile(os.path.join(d, p)) and sha(os.path.join(d, p)) == h):
            continue
        for w in others:
            if os.path.isfile(os.path.join(w, p)) and sha(os.path.join(w, p)) == h:
                if os.path.exists(os.path.join(d, p)):
                    os.remove(os.path.join(d, p))
                clone(os.path.join(w, p), os.path.join(d, p))
                got.append(p)
                break
    return got


def catchup(d, branch, src):
    """작업 폴더 d 의 자료까지 src 브랜치에 맞춘다. 임시 폴더에서 합친 뒤 실제 폴더는 빨리감기만 한다."""
    if not branch:
        return "브랜치가 없는 폴더"
    h = git(d, "rev-parse", "HEAD")
    if not git(d, "rev-list", f"{h}..{src}"):
        return "이미 맞음"
    rec = lambda t: {p: v for p, v in t.items() if "/" not in p and any(fnmatch.fnmatch(p, q) for q in RECORDS)}  # noqa: E731
    t = tempfile.mkdtemp(prefix="catchup_")
    try:
        git(d, "worktree", "add", "-q", "--detach", "--force", t, h)
        git(t, "merge", "--no-ff", "--no-commit", src, check=False)
        mine, theirs = rec(tree(d, h)), rec(tree(d, src))
        for p in set(mine) | set(theirs):
            if p in mine:
                git(t, "checkout", h, "--", p)
            else:
                git(t, "rm", "-q", "-f", "--ignore-unmatch", "--", p)
        bad = git(t, "diff", "--name-only", "--diff-filter=U")
        if bad:
            return "부딪치는 파일이 있어 맞추지 않음: " + bad.replace("\n", ", ")
        git(t, "commit", "-q", "--no-verify", "-m", f"merge: {src}의 자료·도구에 맞춤(작업일지·지시대장은 이 폴더 것)")
        c = git(t, "rev-parse", "HEAD")
    finally:
        git(d, "worktree", "remove", "--force", t, check=False)
        shutil.rmtree(t, ignore_errors=True)
    r = subprocess.run(["git", "-C", d, "-c", "core.quotepath=off", "merge", "--ff-only", "-q", c], capture_output=True, text=True, env=ENV)
    return "맞춤" if r.returncode == 0 else "저장하지 않은 변경과 겹쳐 맞추지 않음: " + r.stderr.strip()[-600:]


def report(d, res):
    for w, ok, skip in res:
        if ok or skip:
            print(f"[공통 규칙] {os.path.basename(w)}: 맞춤 {len(ok)}" + (" · 건너뜀 " + "; ".join(f"{p}({why})" for p, why in skip) if skip else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["status", "pull", "push", "setup", "catchup", "precommit", "pending"])
    ap.add_argument("src", nargs="?")
    ap.add_argument("--folder")
    a = ap.parse_args()
    d = os.path.abspath(a.folder) if a.folder else top()
    d = git(d, "rev-parse", "--show-toplevel")
    ws = worktrees(d)
    br = dict(ws).get(d, "")
    if a.cmd == "push":
        sent = publish(d)
        install_hooks(d)
        report(d, [(w, *apply(w, b)) for w, b in ws])
        if sent and d != ws[0][0]:   # 공통 파일은 합치지 않고도 main 에 올라가므로, 이 작업 폴더의 확인 그림·검수 기록도 이때 드라이브에 저장한다(기준문서/원본자료_보관기준.md 5절)
            try:
                sys.path.insert(0, os.path.join(ws[0][0], "scripts"))
                import work_records
                print(work_records.start(d, "HEAD", "공통 파일이 main 에 올라감"))
            except (Exception, SystemExit) as e:
                print(f"[작업기록] 드라이브에 저장하지 못함: {e}")
    elif a.cmd == "pull":
        report(d, [(d, *apply(d, br, by_hand=True))])
        install_hooks(d)
    elif a.cmd == "setup":
        got = setup(d)
        if got:
            print(f"[공통 규칙] 다른 폴더에서 가져옴: {len(got)}건")
    elif a.cmd == "catchup":
        if not a.src:
            sys.exit("맞출 브랜치를 적습니다.")
        print(f"{os.path.basename(d)}: {catchup(d, br, a.src)}")
        report(d, [(d, *apply(d, br))])
        setup(d)
    elif a.cmd == "precommit":
        std, head = standard(d), tree(d, "HEAD")
        st = [p for p in git(d, "diff", "--cached", "--name-only", "-z", env=dict(os.environ)).split("\0") if p]
        old = [p for p in st if p in std and head.get(p) != std[p]]
        if old:
            print("[공통 규칙] 커밋하지 않았습니다. 다른 폴더에서 먼저 바뀐 파일의 옛 판 위에서 고쳤습니다: " + ", ".join(old))
            print("  할 일: python3 scripts/shared_files.py pull → 고친 내용이 합쳐지면 다시 커밋합니다.")
            sys.exit(1)
    elif a.cmd == "pending":
        rows = pending(d)
        for r in rows:
            print(f"[공통 규칙] {r['folder']}: 커밋 전 — 고친 파일 {', '.join(r['edited']) or '없음'} · 새 파일 {', '.join(r['new']) or '없음'}")
        if not rows:
            print("[공통 규칙] 커밋하지 않은 규칙이 없습니다.")
    else:
        std = standard(d)
        pend = {r["folder"]: r for r in pending(d)}
        print("| 작업 폴더 | 규칙·도구 | 다른 폴더에만 있는 자료 커밋(viewer·blender) | 뷰어 부품 |\n|---|---|---|---|")
        bad = 0
        for w, _ in ws:
            t = tree(w, "HEAD")
            diff = [p for p, v in std.items() if t.get(p) != v]
            pr = pend.get(os.path.basename(w), {})
            edit = pr.get("edited", []) + [x + "(새 파일)" for x in pr.get("new", [])]
            bad += bool(diff)
            print(f"| {os.path.basename(w)} | {'같음' if not diff else '다름 ' + ', '.join(diff)}{' · 커밋 전 ' + ', '.join(x for x in edit if x) if any(edit) else ''} | {git(w, 'rev-list', '--count', '--no-merges', *[x for _, x in ws if x], '^HEAD', '--', 'viewer', 'blender')} | {'있음' if os.path.exists(os.path.join(w, 'viewer/node_modules')) else '없음'} |")
        sys.exit(1 if bad or not std else 0)


if __name__ == "__main__":
    main()
