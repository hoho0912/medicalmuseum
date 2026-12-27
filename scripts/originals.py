# -*- coding: utf-8 -*-
"""원본 파일이 있는 경로를 목록(자료목록/원본파일_목록.csv)에서 찾는다. 빌드 스크립트가 불러 쓴다.

  import originals
  p = originals.locate("nak_0000037710.jpg")                 # 이름으로
  p = originals.locate("era45_20261216/files/a.jpg")          # 이름이 같은 파일이 여러 개면 뒤쪽 경로까지 준다

드라이브에 있으면 드라이브의 경로를, 드라이브 폴더가 이 맥에 없으면 외장 디스크 사본의 경로를 돌려준다. 목록에 없으면 None.
이름이 같고 내용이 다른 파일이 여러 개면 비고 칸에 「빌드 입력」이 적힌 것을 쓰고, 적힌 것이 없으면 고르지 않고 멈춘다.
"""
import csv, glob, os, subprocess, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main_folder():
    """목록은 main 작업 폴더의 것 하나만 쓴다. 작업 폴더마다 따로 두면 서로 달라진다."""
    r = subprocess.run(["git", "-C", ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True)
    d = os.path.dirname(r.stdout.strip()) if r.returncode == 0 else ""
    return d if d and os.path.isdir(d) else ROOT


LIST = os.path.join(main_folder(), "자료목록/원본파일_목록.csv")
T31 = "/Volumes/T31"
_rows = None


def drive_root():
    return next(iter(glob.glob(os.path.expanduser("~/Library/CloudStorage/GoogleDrive-unrealmuseum1909*/내 드라이브"))), "")


def rows():
    global _rows
    if _rows is None:
        _rows = {}
        if os.path.exists(LIST):
            with open(LIST, encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    _rows.setdefault(os.path.basename(r["드라이브 경로"]), []).append(r)
    return _rows


def path_of(r):
    for p in (os.path.join(drive_root(), r["드라이브 경로"]) if drive_root() else "", os.path.join(T31, r["외장하드 사본"]) if r["외장하드 사본"] else ""):
        if p and os.path.isfile(p):
            return p
    return None


def locate(rel):
    rel = unicodedata.normalize("NFC", str(rel)).replace(os.sep, "/")
    hit = rows().get(rel.rsplit("/", 1)[-1], [])
    parts = rel.split("/")
    for n in range(len(parts), 0, -1):  # 뒤쪽 경로가 길게 맞는 것부터
        same = [r for r in hit if ("/" + r["드라이브 경로"]).endswith("/" + "/".join(parts[-n:]))]
        if same:
            same = [r for r in same if "빌드 입력" in r["비고"]] or same
            if len({r["sha256"] for r in same}) > 1:
                raise LookupError(f"이름이 같고 내용이 다른 원본이 {len(same)}개다: " + " | ".join(r["드라이브 경로"] for r in same))
            return next((p for r in same if (p := path_of(r))), None)
    return same_file(rel)


def same_file(rel):
    """내용이 같아 드라이브에 다른 이름으로 1개만 남긴 파일을 같은파일_목록.csv 에서 찾는다."""
    p = os.path.join(os.path.dirname(LIST), "같은파일_목록.csv")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8-sig", newline="") as f:
        hit = [r for r in csv.DictReader(f) if ("/" + unicodedata.normalize("NFC", r["외장하드·앞 폴더의 파일"])).endswith("/" + rel)]
    if len({r["sha256"] for r in hit}) != 1:
        return None
    return next((path_of(r) for v in rows().values() for r in v if r["드라이브 경로"] == hit[0]["드라이브에 있는 같은 파일"]), None)
