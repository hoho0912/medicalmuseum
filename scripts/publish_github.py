#!/usr/bin/env python3
"""GitHub 공개 저장소에 올릴 커밋을 만든다(올리지는 않는다).

작업 저장소의 한 커밋(기본 main)에서 기록 파일과 에이전트 지침 파일을 뺀 파일 트리로,
지난 커밋 역사 없이 공개용 가지(기본 github-public)에 커밋 1개를 더한다.
- 작업 폴더·작업 저장소의 파일과 역사는 건드리지 않는다(임시 색인만 쓴다).
- 작성자 이름·이메일은 인자로 받는다. 이메일은 GitHub의 noreply 주소를 쓴다
  (형식은 GitHub 문서 「Email addresses reference」의 「Your noreply email address」).
- 공개용 가지의 앞 커밋이 있으면 그 위에 잇는다. 그 가지에는 작업 저장소의 역사가 들어가지 않는다.

쓰는 법:
  python3 scripts/publish_github.py --name "<이름>" --email "<ID+USERNAME@users.noreply.github.com>"
  python3 scripts/publish_github.py --dry-run          # 뺄 파일과 크기만 보인다
올리기(사용자가 원격을 등록한 뒤):
  git push <원격 이름> github-public:main
"""
import argparse
import fnmatch
import os
import subprocess
import sys
import tempfile

# 공개본에서 빼는 파일. 작업 기록과 에이전트 지침이다(2026-12-18 사용자 지시로 정한 공개 저장소 준비).
EXCLUDE_PATTERNS = (
    "작업일지.md",
    "작업일지/*",  # 모든 작업 폴더의 일지 사본(scripts/worklog_sync.py)
    "작업일지-archive-*.md",
    "지시대장.md",
    "지시대장/*",  # 모든 작업 폴더의 지시대장 사본(scripts/directive_sync.py)
    "지시대장*보관*.md",
    "지시대장-archive-*.md",
    "자료목록/*",  # 공개하지 않는 드라이브 폴더의 파일 목록(scripts/drive_originals.py)
    "CLAUDE.md",
    "GEMINI.md",
    "AGENTS.md",
    ".agents/*",
    # 작업 보고·검토 문서와 작업 산출물(뷰어와 빌드가 읽지 않는 것). 2026-12-18 공개본 검사에서 말씀·작업 기록이 든 것을 뺌.
    "out/*",
    "코드검토_*.md",
    "회신검토_*.md",
    "배경지도_수정계획_*.md",
    # 블렌더 원본 파일. 페이지는 여기서 내보낸 GLB만 읽는다. 원본은 작업 저장소에서만 관리한다(2026-12-27 사용자 말씀).
    "blender/*.blend",
    # 블렌더 작업 공통 기준과 그 기록(에이전트에게 주는 기준과 세션 기록·말씀이 든 기록). 2026-12-21 사용자가 질문 창에서 빼고 올리는 안을 고르심.
    "블렌더_지시문_합격기준*.md",
    # 「문장으로 묻기」 중계 서버의 접속 방법과 설정 자리가 든 파일. 뷰어는 읽지 않는다.
    "relay/*",
    "RAG구축_계획안_*.md",
)
GITHUB_BLOCK_BYTES = 100 * 1024 * 1024  # GitHub는 100MiB가 넘는 파일을 막는다(About large files on GitHub)


def git(*args, env=None, input_text=None):
    r = subprocess.run(
        ["git", "-c", "core.quotepath=off", *args],
        capture_output=True, text=True, env=env, input=input_text,
    )
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} 실패: {r.stderr.strip()}")
    return r.stdout


def excluded(path):
    return any(fnmatch.fnmatchcase(path, pat) for pat in EXCLUDE_PATTERNS)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", default="main", help="공개본을 만들 작업 저장소의 커밋·가지(기본 main)")
    ap.add_argument("--branch", default="github-public", help="공개용 가지 이름(기본 github-public)")
    ap.add_argument("--name", default=os.environ.get("PUBLIC_GIT_NAME", ""), help="공개 커밋의 작성자 이름")
    ap.add_argument("--email", default=os.environ.get("PUBLIC_GIT_EMAIL", ""), help="공개 커밋의 작성자 이메일(GitHub noreply 주소)")
    ap.add_argument("--message", default="", help="커밋 메시지(비우면 원본 커밋과 판 번호로 적음)")
    ap.add_argument("--dry-run", action="store_true", help="커밋을 만들지 않고 뺄 파일과 크기만 보인다")
    a = ap.parse_args()

    top = git("rev-parse", "--show-toplevel").strip()
    os.chdir(top)
    src = git("rev-parse", "--verify", f"{a.ref}^{{commit}}").strip()

    rows = []  # (경로, 크기)
    for line in git("ls-tree", "-r", "-l", "-z", src).split("\0"):
        if not line:
            continue
        meta, path = line.split("\t", 1)
        size = meta.split()[3]
        rows.append((path, int(size) if size.isdigit() else 0))
    drop = [p for p, _ in rows if excluded(p)]
    keep = [(p, s) for p, s in rows if not excluded(p)]
    leaked = [p for p, _ in keep if "작업일지" in p or "지시대장" in p]
    if leaked:
        raise SystemExit("작업 기록이 공개본에 들어가려 해 멈춥니다. EXCLUDE_PATTERNS 를 고칩니다: " + ", ".join(leaked))
    too_big = [(p, s) for p, s in keep if s > GITHUB_BLOCK_BYTES]

    print(f"원본 커밋 {src[:7]} ({a.ref}) · 파일 {len(rows)}개 → 공개본 {len(keep)}개")
    print("뺀 파일:" + ("".join(f"\n  - {p}" for p in drop) if drop else " 없음"))
    print(f"공개본 크기(풀린 상태): {sum(s for _, s in keep) / 1048576:.1f} MB")
    if too_big:
        raise SystemExit("100MiB가 넘는 파일이 있어 GitHub가 받지 않습니다: " + ", ".join(p for p, _ in too_big))
    for need in (".nojekyll", "index.html", "viewer/index.html", "viewer/vendor/three/build/three.module.js"):
        if need not in {p for p, _ in keep}:
            raise SystemExit(f"공개본에 {need}가 없습니다. 이 파일이 없으면 GitHub Pages에서 뷰어가 열리지 않습니다.")
    if a.dry_run:
        return

    if not a.name or not a.email:
        raise SystemExit("--name과 --email(GitHub noreply 주소)을 주어야 커밋을 만듭니다.")
    if "noreply" not in a.email:
        print("알림: 이메일이 noreply 주소가 아닙니다. 공개 저장소의 커밋에 그대로 보입니다.", file=sys.stderr)

    with tempfile.TemporaryDirectory(prefix="publish_idx_") as td:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(td, "index"))
        git("read-tree", src, env=env)
        if drop:
            git("update-index", "--force-remove", "-z", "--stdin", env=env, input_text="\0".join(drop) + "\0")
        tree = git("write-tree", env=env).strip()

    ref = f"refs/heads/{a.branch}"
    parent = subprocess.run(["git", "rev-parse", "--verify", "-q", ref], capture_output=True, text=True).stdout.strip()
    if parent and git("rev-parse", f"{parent}^{{tree}}").strip() == tree:
        print(f"{a.branch}의 마지막 커밋과 내용이 같아 새 커밋을 만들지 않았습니다: {parent[:7]}")
        return
    version = ""
    try:
        import json
        version = json.loads(git("show", f"{src}:viewer/data/archive_version.json")).get("version", "")
    except SystemExit:
        pass
    msg = a.message or f"공개본: 제{version}판 (원본 커밋 {src[:7]})"
    cenv = dict(
        os.environ,
        GIT_AUTHOR_NAME=a.name, GIT_AUTHOR_EMAIL=a.email,
        GIT_COMMITTER_NAME=a.name, GIT_COMMITTER_EMAIL=a.email,
    )
    args = ["commit-tree", tree, "-m", msg] + (["-p", parent] if parent else [])
    commit = git(*args, env=cenv).strip()
    git("update-ref", ref, commit, *([parent] if parent else []))
    print(f"{a.branch} ← {commit[:7]} (트리 {tree[:7]}, 앞 커밋 {parent[:7] if parent else '없음'})")
    print(f"올리기: git push <원격 이름> {a.branch}:main")


if __name__ == "__main__":
    main()
