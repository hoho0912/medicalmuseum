#!/usr/bin/env python3
"""뷰어 페이지를 고친 뒤 그 페이지를 검수한 기록을 다룬다(기준문서/페이지검수_기준.md).

  python3 scripts/page_review.py todo            검수할 대상(체크리스트의 줄 전부)을 보인다
  python3 scripts/page_review.py seen --target <대상> --path "<들어간 차례>" --image <그림> \
          --intent … --links … --effect … --console … --result 맞음|고칠것 [--image <걸린 화면의 그림>] [--cause …] [--other …]
  python3 scripts/page_review.py status          대상마다 검수함·검수 전·그 뒤 바뀜을 보인다(검수 전이 있으면 끝 값 1)
  python3 scripts/page_review.py table           보고에 붙일 표

브라우저를 움직이지 않는다. 대상을 뽑고 기록을 적고 빠진 것을 센다.
앞 줄을 적은 뒤 화면 그림을 보지 않은 줄은 적지 못하게 한다. 막지 못하는 것: 그림을 보았지만 다른 화면의 그림인 것, 그림을 보고도 틀리게 적은 것. 화면은 세션이 브라우저 도구로 직접 열어 누른다.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.join(ROOT, "out/page_review/record.json")

KO = {"줄": "체크리스트의 줄"}

def sh(*a):
    return subprocess.run(a, cwd=ROOT, capture_output=True, text=True).stdout


def changed_files():
    out = []
    for line in sh("git", "-c", "core.quotepath=false", "status", "--porcelain", "--", "viewer").splitlines():
        p = line[3:].split(" -> ")[-1].strip().strip('"')
        if os.path.isdir(os.path.join(ROOT, p)):
            for d, _, fs in os.walk(os.path.join(ROOT, p)):
                out += [os.path.relpath(os.path.join(d, f), ROOT) for f in fs]
        else:
            out.append(p)
    return sorted(set(out))


def sig(x):
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def file_sig(paths):
    h = hashlib.sha256()
    for p in sorted(paths):
        try:
            with open(os.path.join(ROOT, p), "rb") as f:
                h.update(f.read())
        except OSError:
            h.update(b"-")
    return h.hexdigest()[:16]


CHECKLIST = os.path.join(ROOT, "out/page_review/checklist.md")


def targets():
    """대상 → {sig, why}. 대상은 수정한 부분 전체이고, 조정 세션이 쓴 체크리스트(out/page_review/checklist.md)의 줄이 그것이다(기준 2·3절).
    그 줄의 글이 달라지면 그 줄은 다시 검수한다. 걸린 줄을 고친 뒤에는 그 줄과 그 고침이 건드린 줄만 다시 본다(기준 1-2절 5번)"""
    try:
        with open(CHECKLIST, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        raise SystemExit("out/page_review/checklist.md 가 없다. 조정 세션이 수정한 부분 전체를 체크리스트로 먼저 쓴다(기준 2절)")
    out, page = {}, ""
    for ln in lines:
        if ln.startswith("## 페이지:"):
            page = ln[len("## 페이지:"):].split("(")[0].strip()
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if ln.startswith("|") and c and c[0].isdigit():
            out["줄:" + c[0]] = {"sig": sig([ln]), "why": [page + " · " + c[1]]}
    return out


def records():
    try:
        with open(STORE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def state(t, rec):
    r = rec.get(t[0])
    if not r:
        return "검수 전"
    if r["sig"] != t[1]["sig"]:
        return "검수 뒤 바뀜"
    return "검수함 · " + r["result"]


def todo():
    t, rec = targets(), records()
    by = {}
    for k in t:
        by.setdefault(k.split(":")[0], []).append(k)
    for kind, ks in by.items():
        left = [k for k in ks if not state((k, t[k]), rec).startswith("검수함")]
        print(f"[{KO.get(kind, kind)}] 대상 {len(ks)} · 남은 것 {len(left)}")
        for k in sorted(left):
            print(f"  {k}  ← {'; '.join(t[k]['why'])}")
    print(f"대상 {len(t)}, 남은 것 {sum(1 for k in t if not state((k, t[k]), rec).startswith('검수함'))}")


def shots_since_last_seen():
    """이 세션이 앞 줄을 적은 뒤 브라우저 화면 그림을 몇 장 보았는지 세션 기록에서 센다. (그림 수, 이번 명령에서 적는 줄 수)를 돌려주고, 기록을 못 찾으면 None"""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    found = glob.glob(os.path.expanduser(f"~/.claude/projects/*/{sid}.jsonl")) if sid else []
    if not found:
        return None
    calls, shots, now, ego = {}, 0, 1, ""  # ego: ego-browser 명령과 그 출력(찍은 그림의 경로가 들어 있다)
    with open(found[0], encoding="utf-8") as f:
        for line in f:
            if '"tool_use"' not in line and '"tool_result"' not in line:
                continue
            try:
                o = json.loads(line)
            except ValueError:
                continue
            body = (o.get("message") or {}).get("content")
            for b in body if isinstance(body, list) else []:
                if b.get("type") == "tool_use":
                    cmd = (b.get("input") or {}).get("command") or ""
                    n = len(re.findall(r"page_review\.py[\"']?\s+seen\b", cmd)) if b.get("name") == "Bash" else 0
                    pic = str((b.get("input") or {}).get("file_path") or "")
                    calls[b["id"]] = (b.get("name") or "", n, pic, "ego-browser" in cmd)
                    if "ego-browser" in cmd:
                        ego += cmd
                    if n:
                        now = n  # 아직 결과가 없는 마지막 것이 지금 이 명령이다
                elif b.get("type") == "tool_result":
                    name, n, pic, is_ego = calls.get(b.get("tool_use_id"), ("", 0, "", False))
                    if is_ego:
                        ego += json.dumps(b.get("content"), ensure_ascii=False)
                    if n and "로 적음" in json.dumps(b.get("content"), ensure_ascii=False):
                        shots = 0  # 앞 줄을 적었으면 그 뒤에 본 것만 센다
                    elif name == "Read" and pic.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and pic in ego:
                        shots += 1  # ego-browser로 찍은 화면 그림을 읽기 도구로 열어 본 것
    return shots, now


def seen(a):
    t = targets()
    if a.target not in t:
        raise SystemExit(f"{a.target}: 대상에 없는 이름이다(python3 scripts/page_review.py todo)")
    # 화면 그림을 보지 않고 글자로만 확인한 줄은 받지 않는다(기준 4절 5번, 2026-12-31 사용자 지시)
    got = shots_since_last_seen()
    if got is None:
        raise SystemExit("세션 기록을 찾지 못해 화면 그림을 보았는지 알 수 없다. 브라우저 도구로 화면을 열어 본 그 세션에서 적는다")
    if got[0] < got[1]:
        raise SystemExit(f"앞 줄을 적은 뒤 화면 그림을 {got[0]}장 보았는데 {got[1]}줄을 적으려 한다. 그 화면을 다시 열어 화면 그림을 보고, 글자로도 견준 뒤 1줄씩 적는다. 기록 파일의 크기나 시간을 까닭으로 화면 그림을 줄이지 않는다(기준 4절 5번)")
    # 그림은 걸린 것(고칠것)에만 붙인다. 맞는 줄마다 찍어 저장하지 않는다(기준 5절)
    img = None
    if a.image:
        img = os.path.join(ROOT, a.image) if not os.path.isabs(a.image) else a.image
        if not os.path.exists(img):
            raise SystemExit("그림 파일이 없다")
    elif a.result == "고칠것":
        raise SystemExit("고칠것이면 걸린 화면의 그림을 --image 로 붙인다")
    if ">" not in (a.path or ""):
        raise SystemExit("--path 에는 처음 화면에서 그 화면까지 누른 차례를 「처음 화면 > … > …」로 적는다. 주소에 값을 넣어 바로 연 화면은 검수가 아니다")
    for name, v, n in (("--intent", a.intent, 10), ("--links", a.links, 10), ("--effect", a.effect, 10), ("--console", a.console, 2)):
        if len((v or "").strip()) < n:
            raise SystemExit(f"{name} 가 비었다. 체크리스트의 의도·링크·링크의 효과와 콘솔을 모두 적는다")
    if a.result not in ("맞음", "고칠것"):
        raise SystemExit("--result 는 맞음·고칠것")
    causes = [c.strip() for c in (a.cause or "").split(",") if c.strip()]
    if a.result == "고칠것" and not causes:
        raise SystemExit("고칠것이면 --cause 에 원인 이름을 적는다(같은 원인은 같은 이름으로). 체크리스트 밖의 문제는 --other 에 적고 고칠것으로 적지 않는다")
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    import fcntl
    lock = open(STORE + ".lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX)  # 여러 작업자가 함께 적어도 기록이 덮이지 않게 한다
    rec = records()
    rec[a.target] = {"sig": t[a.target]["sig"], "when": time.strftime("%Y-%m-%d %H:%M"), "path": a.path, "image": os.path.relpath(img, ROOT) if img else "",
                     "intent": a.intent, "links": a.links, "effect": a.effect, "console": a.console, "result": a.result, "cause": causes, "other": a.other or ""}
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    print(f"{a.target}: {a.result} 로 적음")


def progress():
    """조정 세션이 일정 시간마다 본다: 수, 속도, 남은 시간, 되풀이되는 원인. 수만 보고 넘기지 말고 새 기록의 글을 읽는다(기준 1-2절)"""
    t, rec = targets(), records()
    live = {k: r for k, r in rec.items() if k in t and r.get("sig") == t[k]["sig"]}
    left = len(t) - sum(1 for r in live.values() if r["result"] == "맞음")
    now = time.time()
    whens = sorted(time.mktime(time.strptime(r["when"], "%Y-%m-%d %H:%M")) for r in live.values())
    if whens:
        print(f"첫 기록부터 {(now - whens[0]) / 60:.0f}분 지남")
    def ago(r):
        return (now - time.mktime(time.strptime(r["when"], "%Y-%m-%d %H:%M"))) / 60
    recent = sum(1 for r in live.values() if ago(r) <= 30)
    bad = [r for r in live.values() if r["result"] != "맞음"]
    print(f"대상 {len(t)} · 적은 것 {len(live)} · 맞음 {len(live) - len(bad)} · 고칠것 {len(bad)} · 남은 것 {left}")
    if whens and now > whens[0] and len(live) > 1:
        took = max((whens[-1] - whens[0]) / 60, 1)
        print(f"{took:.0f}분에 {len(live)}개 → 남은 것에 약 {left * took / len(live):.0f}분")
    causes = {}
    for r in bad:
        for c in r.get("cause") or ["(원인 이름 없음)"]:
            causes[c] = causes.get(c, 0) + 1
    for c, n in sorted(causes.items(), key=lambda x: -x[1]):
        print(f"  원인 {n}개: {c}")
    others = [r["other"] for r in live.values() if r.get("other")]
    if others:
        print(f"그 밖에 본 것 {len(others)}건(읽고 원인별로 묶어 보고한다)")
    warn = []
    if any(n >= 2 for n in causes.values()):
        warn.append("같은 원인이 되풀이된다. 작업을 종료하고 그 원인을 고친 뒤 다시 맡긴다")
    for w in warn:
        print("판단할 것: " + w)


def status(table=False):
    t, rec = targets(), records()
    count = {}
    for k in sorted(t):
        s = state((k, t[k]), rec)
        count[s.split(" · ")[-1] if s.startswith("검수함") else s] = count.get(s.split(" · ")[-1] if s.startswith("검수함") else s, 0) + 1
        if table:
            r = rec.get(k, {}) if s.startswith("검수함") else {}
            print(f"| {k} | {s} | {r.get('path', '')} | {r.get('intent', '')} | {r.get('links', '')} | {r.get('effect', '')} | {', '.join(r.get('cause') or [])} | {r.get('image', '')} |")
    print("대상 " + str(len(t)) + " · " + " · ".join(f"{k} {v}" for k, v in count.items()))
    bad = sum(v for k, v in count.items() if k != "맞음")
    if bad:
        print(f"검수가 끝나지 않았다: 맞음이 아닌 대상 {bad}. 이 수가 0이 되기 전에는 페이지를 고쳤다고 보고하지 않는다")
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["todo", "seen", "status", "table", "progress"])
    for k in ("target", "path", "image", "intent", "links", "effect", "console", "result", "cause", "other"):
        ap.add_argument("--" + k)
    a = ap.parse_args()
    if a.cmd == "todo":
        todo()
    elif a.cmd == "seen":
        seen(a)
    elif a.cmd == "progress":
        progress()
    else:
        sys.exit(status(a.cmd == "table"))
