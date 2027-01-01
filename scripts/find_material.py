#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""이미 갖고 있는 자료(보고서·도면·사진·신문·조사 기록·3차원 실측)를 한 번에 찾는다.

쓰는 법
  python3 scripts/find_material.py 별관 부속가            # 낱말로 찾기
  python3 scripts/find_material.py --building annex_east   # 건물로 찾기: 그 건물의 다른 이름까지 넣고, 그 건물이 찍힌 사진을 해 차례로 출력
  python3 scripts/find_material.py --building keijo_med_lecture --at 176,-309 강의실   # 뷰어에 없는 건물: 놓일 곳과 낱말을 준다
  python3 scripts/find_material.py --list                  # 찾는 범위에 든 PDF와 글자가 없는 쪽(도면·사진)

무엇을 막는가: 보고서 1개를 낱말 하나로 훑고 「기록이 없다」고 적는 것, 받아 둔 보고서·실측 자료를 열지 않고 새로 찾거나 판단하는 것.
못 막는가: 출력된 자료를 열지 않는 것. 글자가 없는 쪽(도면·사진)은 낱말로 찾히지 않으므로 쪽 번호만 알려 준다 — 직접 연다.
"""
import csv
import argparse, glob, hashlib, json, os, re, subprocess, sys, zipfile
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _main_folder():
    """자료 보관 폴더와 모아 둔 작업일지가 있는 main 작업 폴더. 경로를 글자로 적지 않고 저장소에서 구한다."""
    try:
        r = subprocess.run(["git", "-C", BASE, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True)
        d = os.path.dirname(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else ""
    except OSError:
        d = ""
    return d if d and os.path.isdir(d) else BASE


MAIN = _main_folder()
HOME = os.path.expanduser("~")
CACHE = os.path.join(MAIN, "out/material_index")
# 자료가 있는 곳. 새 보관 장소가 생기면 여기에 한 줄 더한다.
PDF_DIRS = [
    # 구글 드라이브 폴더 이름에는 계정 이메일이 들어 있다. 공개본에 이메일이 실리지 않게 글자로 적지 않고 찾는다.
    *sorted(glob.glob(os.path.join(HOME, "Library/CloudStorage/GoogleDrive-*/내 드라이브/대한의원_원본자료"))),
    *sorted(glob.glob(os.path.join(HOME, "Library/CloudStorage/GoogleDrive-*/내 드라이브/대한의원_조사자료"))),
    os.path.join(MAIN, "자료정리_20261210"),
    os.path.join(HOME, "Downloads"),
]
# 구글 드라이브 「대한의원_조사자료」: 받아 둔 원본과 조사 기록 전부(2026-12-27). main의 자료정리_20261210 은 이 폴더를 가리키는 링크다.
DRIVE_DIRS = sorted(glob.glob(os.path.join(HOME, "Library/CloudStorage/GoogleDrive-*/내 드라이브/대한의원_조사자료")))
TEXT_DIRS = [
    os.path.join(BASE, "sources/external_staging"),
    os.path.join(MAIN, "sources/external_staging"),
    os.path.join(MAIN, "자료목록"),
    os.path.join(MAIN, "contents"),
    os.path.join(MAIN, "작업일지"),
    *sorted(glob.glob(os.path.join(MAIN, "out/material_index/t31_archive_*"))),
]
TOPIC = re.compile("대한의원|총독부의원|총독부 의원|경성제국대학|경성제대|연건동|경모궁|영희전|함춘원|창경궁|서울대학교병원")
# 낱말로 찾히지 않는 자료(실측 모델·도면 쪽): 건물마다 먼저 연다. 새로 알게 되면 여기에 한 줄 더한다.
FIRST_OPEN = {
    "daehan_main": ["자료정리_20261210/06_3D모델링_지형/HS248_Daehan_Hospital,_Seoul_low.obj (국가유산청 3차원 실측, 본관과 동쪽 날개채)",
                    "2021_KHIS_서울대한의원_보수공사_수리보고서.pdf 132～151쪽 (준공도면: 배치·평면·지붕·입면·단면)", "report3.pdf (문화재청 2002 실측조사보고서) 부록 도면"],
    "keijo_animal_1930": ["report3.pdf (문화재청 2002) 72쪽 그림3.2: 동쪽 날개채 바로 동쪽은 「硏究室」, 「動物舎」는 더 동쪽의 다른 건물",
                          "자료정리_20261210/02_도면/nak_0000022150.jpg·nak_0000022119.jpg (국가기록원 1930 동물실 신축 설계도)"],
    "pathology_lab_1919": ["report3.pdf (문화재청 2002) 72쪽 그림3.2: 동쪽 날개채 바로 동쪽의 「硏究室」",
                           "자료정리_20261210/02_도면/nak_0000040420.jpg (국가기록원 「總督府醫院病理硏究室新築設計圖」 1919.7, 1/100 네 면·평면), nak_0000038070.jpg(지붕)·nak_0000038071.jpg(1/20 정면)·nak_0000038072.jpg(1/20 옆면)",
                           "자료정리_20261210/02_도면/nak_0000039423.jpg (같은 설계도의 배치도, 1/600)"],
    "keijo_med_north_lab": ["자료정리_20261210/02_도면/경성제대_의학부_설계도_20261225/출처목록.md (국가기록원 1925 의화학교실 신축 설계도: nak_0000017358 평면, nak_0000022691 단면, nak_0000019160 현관, nak_0000019158 학생 실습실)"],
    "keijo_med_main_1926": ["자료정리_20261210/02_도면/경성제대_의학부_설계도_20261225/출처목록.md (국가기록원 1926～27 본관 신축, 1935 증축 설계도: nak_0000017379 평면, nak_0000022861 입면, nak_0000023053 1936 배치도)"],
    "annex_east": ["자료정리_20261210/06_3D모델링_지형/HS248_Daehan_Hospital,_Seoul_low.obj (국가유산청 3차원 실측, 본관과 동쪽 날개채)",
                   "2021_KHIS_서울대한의원_보수공사_수리보고서.pdf 152～162쪽 (준공도면 A-121～: 별관 평면도·정면도·측면도·배면도·단면도, 팔각 탑 포함), 133～135쪽 (전체 평면·지붕)"],
    "yonghuijeon_east_gate": ["자료정리_20261210/02_도면/영희전의궤_1900/출처.md (1900 영희전영건도감의궤 규장각 奎14243 002a쪽 「永禧殿圖」: 건물·담·문의 순서, 축척 없음)"],
    "yonghuijeon_main": ["자료정리_20261210/02_도면/영희전의궤_1900/출처.md (1900 영희전영건도감의궤 규장각 奎14243 002a쪽 「永禧殿圖」: 건물·담·문의 순서, 축척 없음)"],
}
# 자료마다 다르게 부르는 이름. 건물 자료의 이름(name·eraNames)에 더해 찾는다.
ALIASES = {
    "daehan_main": ["본관", "시계탑", "本館"],
    "annex_east": ["동쪽 날개채", "별관", "동측 부속", "동측에 연결된 부속가", "附屬家", "부속건물", "좌우날개", "좌우 날개", "동서 날개채", "팔각 탑", "포탑"],
    "keijo_animal_1930": ["동물실", "動物室", "동물사", "動物舎"],
    # 동쪽 날개채 바로 동쪽에 따로 서 있던 건물이다. 날개채나 동물실의 다른 이름이 아니다.
    "pathology_lab_1919": ["병리연구실", "病理硏究室", "病理研究室", "硏究室", "研究室"],
    "keijo_med_north_lab": ["의화학교실", "醫化學", "의학부특별교실"],
    "keijo_med_main_1926": ["의학부본관", "醫學部本館"],
    # 이 모델에는 정전을 두른 담과 북쪽 담의 작은 문이 함께 들어 있다
    "yonghuijeon_main": ["일각문", "북소문", "내담장", "월대"],
    "annex_west": ["서쪽 날개채", "서측 부속", "부속건물", "좌우날개", "좌우 날개", "동서 날개채", "임상강의실", "臨牀講義室", "臨床講義室"],
}


# 조선총독부의원 연보 — 병원 건물의 연도와 쓰임은 앞뒤 해를 이어서 연다(2026-12-30, 완공한 해를 쓰기 시작한 해로 적은 일).
# (회, 해, 연혁·업무 개황·직원 쪽, 건물표·평면도 쪽). 해를 확인하지 않은 회는 비워 둔다. 제12회는 갖고 있지 않다.
_NL = "자료정리_20261210/04_문헌_신문_보고서/영희전_조사_20261213/바_문헌/원문/연보_국립중앙도서관_CNTS-"
_ND = "자료정리_20261210/04_문헌_신문_보고서/전염병지방병연구과_20261230/ndl_"
ANNUAL = [
    ("제1회", "", _NL + "00048003071/제01회_vol1_p007～008", "p025～031"),
    ("제2회", "", _NL + "00048003071/제02회_vol2_p005～014", "p045～052"),
    ("제3회", "", _NL + "00047997810/vol2_p005～008", "p056～061"),
    ("제4회", "1916년 말", _NL + "00048003071/제04회_vol3_p005～011", "p036～041, p285～288"),
    ("제5회", "1917년 말", _NL + "00048003071/제05회_vol4_p005～011", "p045～049, p309～313"),
    ("제6회", "1918년 말", _NL + "00048003071/제06회_vol5_p005～011", "p314～325"),
    ("제7회", "1919～1920년 말", _ND + "1901008_6～7", "208～210, 215L"),
    ("제8회", "1921년 말", _ND + "1881308_6, 8, 10", "76～77, 81L"),
    ("제9회", "1922년 말", _ND + "1881310_7", "90～91, 95L"),
    ("제10회", "", _NL + "00048003071/제10회_vol6_p005～010", "p172～183"),
    ("제11회", "", _NL + "00048003071/제11회_vol7_p005～010", "p158～169"),
    ("제13회", "", _NL + "00048003071/제13회_vol8_p005～010", "p162～171"),
    ("제14·15회", "", _NL + "00047997810/vol4_p004～016", "p256～267"),
]


def yearly_rows(bid):
    """그 건물이 해마다 자료에 무엇으로 적혔는지 원문을 열어 옮겨 둔 표를 먼저 출력한다. 표가 없으면 그 사실을 출력한다."""
    with open(os.path.join(BASE, "자료목록/건물별_해마다기록.csv"), encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["건물 id"] == bid]
    print("\n## 해마다 적힌 것 (원문을 열어 옮긴 표 — 이 표와 어긋나는 문장은 틀린 것이다)")
    for r in rows:
        print(f"- {r['해']}: {r['적힌 것']} ({r['자료와 쪽']})")
    if not rows:
        print("- 아직 옮기지 않은 건물이다. 아래 연보 쪽을 열어 해마다 적힌 것을 자료목록/건물별_해마다기록.csv 에 먼저 옮겨 적고, 그 뒤에 연도와 쓰임을 판단한다.")


def annual_reports():
    print("\n## 총독부의원 연보 (해 차례 — 확인할 해와 그 앞해, 다음 해를 모두 연다)")
    print("- 완공, 설비, 사용 시작, 옮김, 쓰임이 바뀐 것은 다른 일이다. 연혁과 업무 개황, 직원표, 건물표, 평면도에서 일마다 찾는다.")
    print("- 쪽 그림을 직접 연다. 기계가 읽은 글자 파일은 틀려 있어 낱말로 찾아지지 않는다.")
    for n, y, a, b in ANNUAL:
        print(f"- {n}{' ' + y if y else ''} — 연혁·개황·직원 {a} / 건물표·평면도 {b}")
    print("- 이십년사(1928): 자료정리_20261210/04_문헌_신문_보고서/영희전_조사_20261213/바_문헌/원문/통계도서관_朝鮮總督府醫院二十年史_1928_원문.pdf (본문 쪽 번호 + 7 = PDF 쪽)")


def norm(s):
    return re.sub(r"\s+", "", s)


def pdf_pages(path):
    st = os.stat(path)
    key = hashlib.sha1(f"{path}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:16]
    c = os.path.join(CACHE, key + ".json")
    if os.path.exists(c):
        with open(c, encoding="utf-8") as f:
            return json.load(f)["pages"]
    r = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True)
    pages = r.stdout.decode("utf-8", "ignore").split("\f")[:-1]
    os.makedirs(CACHE, exist_ok=True)
    with open(c, "w", encoding="utf-8") as f:
        json.dump({"path": path, "pages": pages}, f, ensure_ascii=False)
    return pages


def drive_texts():
    """드라이브의 글 파일과 작은파일.zip 안의 글을 (경로, 줄 목록)으로 돌려준다. 한 번 읽은 것은 out/material_index/texts 에 둔다."""
    d0 = os.path.join(CACHE, "texts"); os.makedirs(d0, exist_ok=True)
    def one(p):
        st = os.stat(p)
        c = os.path.join(d0, hashlib.sha1(f"{p}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:20] + ".json")
        if os.path.exists(c):
            with open(c, encoding="utf-8") as f:
                return json.load(f)
        if p.endswith(".zip"):
            with zipfile.ZipFile(p) as z:
                got = [[f"{p} 안의 {n}", z.read(n).decode("utf-8", "ignore")] for n in z.namelist() if n.lower().endswith((".txt", ".md", ".csv", ".tsv"))]
        else:
            with open(p, encoding="utf-8", errors="ignore") as f:
                got = [[p, f.read()]]
        with open(c, "w", encoding="utf-8") as f:
            json.dump(got, f, ensure_ascii=False)
        return got
    fs = [p for d in DRIVE_DIRS for e in ("txt", "md", "csv", "tsv") for p in glob.glob(os.path.join(d, "**/*." + e), recursive=True) if os.path.basename(p) != "원본파일_목록.csv"]
    fs += [p for d in DRIVE_DIRS for p in glob.glob(os.path.join(d, "**/작은파일.zip"), recursive=True)]
    with ThreadPoolExecutor(6) as ex:
        return [(n, t.splitlines()) for g in ex.map(one, fs) for n, t in g]


def collect_pdfs():
    fs, seen = [], set()
    for d in PDF_DIRS:
        deep = d != os.path.join(HOME, "Downloads")
        for p in (glob.glob(os.path.join(d, "**/*.pdf"), recursive=True) if deep else glob.glob(os.path.join(d, "*.pdf"))):
            if not os.path.basename(p).startswith("._") and os.path.realpath(p) not in seen:
                seen.add(os.path.realpath(p)); fs.append(p)
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(pdf_pages, fs))
    return [(p, g) for p, g in zip(fs, got) if not p.startswith(os.path.join(HOME, "Downloads")) or TOPIC.search("".join(g))]


def original_files(keys):
    """원본 파일 목록(main 자료목록/원본파일_목록.csv)에서 걸린 파일을 빼지 않고 출력한다. 제목을 폴더 이름으로 넣은 파일은 폴더마다 한 줄로 묶는다."""
    print("\n## 원본 파일 목록 (지도·도면·사진·문헌 — 걸린 것 전부)")
    n, folders = 0, {}
    with open(os.path.join(MAIN, "자료목록/원본파일_목록.csv"), encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not any(k in norm(" ".join(r[c] or "" for c in ("드라이브 경로", "제목", "연도", "소장처", "쓰인 곳", "비고"))) for k in keys):
                continue
            n += 1
            if "제목은 폴더 이름" in (r["비고"] or ""):
                folders.setdefault(os.path.dirname(r["드라이브 경로"]), []).append(os.path.basename(r["드라이브 경로"]))
            else:
                print(f"- {r['번호']}번 {r['제목']} · {r['연도'] or '연도 없음'} · {r['소장처'] or '소장처 없음'} — {r['드라이브 경로']}" + (f" · 쓰인 곳 {r['쓰인 곳']}" if r["쓰인 곳"] else "") + (f" · {r['비고']}" if r["비고"] else ""))
    for d, fs in sorted(folders.items()):
        print(f"- {d}/ — {len(fs)}개: {', '.join(fs[:3])}" + (" …" if len(fs) > 3 else ""))
    print(f"- 모두 {n}건" if n else "- 없음")


def blank_ranges(pages):
    no = [i + 1 for i, t in enumerate(pages) if len(norm(t)) < 40]
    out, s = [], None
    for i, n in enumerate(no):
        s = n if s is None else s
        if i + 1 == len(no) or no[i + 1] != n + 1:
            out.append(f"{s}～{n}" if s != n else str(s)); s = None
    return len(no), ", ".join(out[:12]) + (" …" if len(out) > 12 else "")


def short(p):
    for d in DRIVE_DIRS:  # main 폴더의 링크 이름으로 짧게 적는다. main 폴더에서 그대로 열린다
        p = p.replace(d, "자료정리_20261210")
    return p.replace(MAIN + "/", "").replace(HOME, "~")


def photos_of(bid):
    """그 건물의 특징점이 화면 안에 드는 사진. 시대 칸과 끝 해를 보지 않는다 — 없어졌다고 적힌 뒤의 사진도 나온다."""
    sys.path.insert(0, os.path.join(BASE, "scripts")); sys.path.insert(0, os.path.join(BASE, "scripts/vendor"))
    import match_photo as mp, realign_presets as rp
    ctx = rp.Context()
    with open(os.path.join(BASE, "viewer/data/landmarks_3d.json"), encoding="utf-8") as f:
        pts = [it["pos"] for g in json.load(f)["groups"] for it in g["points"].values() if (it.get("buildingId") or g.get("buildingId")) == bid]
    rows = []
    for p in ctx.presets:
        w, h = ctx.photo_size(p)
        n = 0
        for q in pts:
            z = mp.project_point(tuple(q), tuple(p["camPos"]), *rp.pose_of(p)[3:8], w / h)
            n += z is not None and 0 <= z[0] <= 1 and 0 <= z[1] <= 1
        if n:
            img = next((v for v in p.values() if isinstance(v, str) and v.lower().endswith((".jpg", ".png"))), "")
            rows.append((p.get("shotFrom") or p.get("year") or 0, p.get("shotTo") or p.get("year") or 0, p.get("title", p["id"]), img, n, len(pts)))
    return sorted(rows, key=lambda r: (int(str(r[1])[:4] or 0), int(str(r[0])[:4] or 0)))


def map_sheet(bid, b, at):
    """뷰어에 넣어 둔 지도를 해 차례로 그 건물 둘레만 잘라 한 장에 모은다. 노란 선은 지금 뷰어의 그 건물 윤곽이다."""
    from PIL import Image, ImageDraw, ImageFont
    Image.MAX_IMAGE_PIXELS = None
    sys.path.insert(0, os.path.join(BASE, "scripts"))
    import map_standards as ms
    c = ms.CANVAS_BOUNDS_M
    cx, cz = at or b["center"]
    half = 60 if at or not b.get("plan") else max(60, 25 + max(max(abs(x - cx), abs(z - cz)) for x, z in b["plan"]))
    if not (c["xMin"] < cx < c["xMax"] and c["zMin"] < cz < c["zMax"]):
        return None, []
    try:
        font = ImageFont.truetype("/System/Library/Fonts/AppleSDGothicNeo.ttc", 22)
    except OSError:
        font = ImageFont.load_default()
    S, cells, names = 480, [], []
    for k in ms.ORDERED_MAP_LAYERS:
        std = ms.MAP_LAYER_STANDARDS[k]
        f = os.path.join(BASE, "viewer/assets/maps", std["fileName"])
        if not os.path.exists(f):
            continue
        im = Image.open(f).convert("RGB")
        kx, kz = im.width / ms.CANVAS_W_M, im.height / ms.CANVAS_D_M
        im = im.crop((int((cx - half - c["xMin"]) * kx), int((cz - half - c["zMin"]) * kz), int((cx + half - c["xMin"]) * kx), int((cz + half - c["zMin"]) * kz))).resize((S, S), Image.LANCZOS)
        dr = ImageDraw.Draw(im)
        t = lambda x, z: ((x - cx + half) * S / 2 / half, (z - cz + half) * S / 2 / half)
        if b and b.get("plan"):
            q = [t(x, z) for x, z in b["plan"]]
            dr.line(q + q[:1], fill=(255, 200, 0), width=3)
        if at:
            x, y = t(*at); dr.line((x - 9, y, x + 9, y), fill=(255, 0, 0), width=3); dr.line((x, y - 9, x, y + 9), fill=(255, 0, 0), width=3)
        dr.rectangle((0, 0, S, 30), fill=(255, 255, 255)); dr.text((6, 2), k, fill=(0, 0, 0), font=font)
        cells.append(im); names.append(k)
    n = 5
    sheet = Image.new("RGB", (S * n, S * -(-len(cells) // n)), (255, 255, 255))
    for i, im in enumerate(cells):
        sheet.paste(im, (i % n * S, i // n * S))
    out = os.path.join(BASE, "out/material_maps", f"maps_{bid}.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True); sheet.save(out, quality=90)
    return out, names


def similar_models(bid, b, all_b, at):
    """창·문·재질을 가져다 쓸 만한 블렌더 원본: 시대가 겹치고 자료 등급이 윤곽·추정이 아닌 것부터, 그다음 가까운 것부터."""
    cx, cz = at or b["center"]
    eras = set((b or {}).get("eras") or [])
    palace = bool(b) and b.get("category") == "palace"
    rank = {"윤곽": 1, "추정": 2}
    r = []
    for x in all_b:
        f = f"blender/{x['id']}.blend"
        if x["id"] == bid or not x.get("center") or not os.path.exists(os.path.join(BASE, f)) or (eras and not eras & set(x.get("eras") or [])) or (x.get("category") == "palace") != palace:
            continue
        r.append((rank.get(x.get("dataGrade"), 0), ((x["center"][0] - cx) ** 2 + (x["center"][1] - cz) ** 2) ** .5, f, x["name"], x.get("dataGrade")))
    return sorted(r)[:14]


def materials(bid):
    """모델 파일에 든 재질 이름. 벽돌집인지 목조인지를 열기 전에 가린다."""
    try:
        with open(os.path.join(BASE, "viewer/assets/models", bid + ".glb"), "rb") as f:
            f.read(12); n = int.from_bytes(f.read(4), "little"); f.read(4)
            return ", ".join(m.get("name", "").replace("Mat_", "") for m in json.loads(f.read(n)).get("materials", [])[:9])
    except (OSError, ValueError):
        return ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="*"); ap.add_argument("--building"); ap.add_argument("--list", action="store_true")
    ap.add_argument("--at", help="뷰어에 없는 건물이 놓일 곳 x,z"); ap.add_argument("--receipt", help="먼저 열 자료 목록을 이 파일에 적는다(할 일 목록 장치가 부름)")
    ap.add_argument("--lines", type=int, default=3, help="자료마다 보일 줄 수")
    a = ap.parse_args()
    pdfs = collect_pdfs()
    if a.list:
        for p, g in pdfs:
            n, r = blank_ranges(g)
            print(f"- {short(p)} — {len(g)}쪽, 글자가 없는 쪽 {n}" + (f" ({r})" if n else ""))
        return
    words = list(a.words)
    b, all_b, at = None, [], tuple(float(v) for v in a.at.split(",")) if a.at else None
    if a.building:
        with open(os.path.join(BASE, "viewer/data/buildings.json"), encoding="utf-8") as f:
            d = json.load(f)
        all_b = d if isinstance(d, list) else d["buildings"]
        b = next((x for x in all_b if x["id"] == a.building), None)
        if not b and not (at and words):
            sys.exit(f"건물 자료에 없는 id: {a.building} — 뷰어에 없는 건물이면 놓일 곳(--at x,z)과 찾을 낱말을 함께 준다")
        names = [b.get("name", "")] + list((b.get("eraNames") or {}).values()) if b else []
        words += [re.split(r"\s*[(（·]", n)[0].strip() for n in names] + ALIASES.get(a.building, [])
    words = [w for w in dict.fromkeys(words) if len(norm(w)) >= 2]
    if not words:
        ap.error("낱말이나 --building 을 적는다")
    print("찾은 낱말:", " · ".join(words))
    keys = [norm(w) for w in words]
    hit = lambda line: [w for w, k in zip(words, keys) if k in norm(line)]
    if b and 2 in (b.get("eras") or []):
        yearly_rows(a.building)
    if not b or 2 in (b.get("eras") or []):
        annual_reports()
    print("\n## 보고서·논문 PDF (많이 나온 차례)")
    rows, none = [], []
    for p, g in pdfs:
        L = [(i + 1, l.strip(), hit(l)) for i, t in enumerate(g) for l in t.splitlines() if hit(l)]
        (rows if L else none).append((p, g, L))
    for p, g, L in sorted(rows, key=lambda r: -len(r[2])):
        n, r = blank_ranges(g)
        print(f"- {short(p)} — {len(g)}쪽 가운데 {len({x[0] for x in L})}쪽, {len(L)}줄" + (f" · 글자가 없는 쪽 {n}개({r})는 도면·사진이므로 직접 연다" if n else ""))
        for pg, l, w in L[: a.lines]:
            print(f"    {pg}쪽: {re.sub(chr(32) + '+', ' ', l)[:110]}")
    if none:
        print("- 낱말이 나오지 않은 PDF: " + ", ".join(os.path.basename(p) + ("(글자 없음 — 직접 연다)" if blank_ranges(g)[0] > len(g) * .8 else "") for p, g, _ in none))
    original_files(keys)
    print("\n## 글 자료 (목록·수집 대장·신문·콘텐츠·작업일지)")
    T = []
    for d in TEXT_DIRS:
        for ext in ("txt", "md", "csv"):
            for p in glob.glob(os.path.join(d, "**/*." + ext), recursive=True):
                if os.path.basename(p).startswith("._"):
                    continue
                with open(p, encoding="utf-8", errors="ignore") as f:
                    L = [(i + 1, l.strip()) for i, l in enumerate(f) if any(k in norm(l) for k in keys)]
                if L:
                    T.append((p, L))
    T.sort(key=lambda r: -len(r[1]))
    for p, L in T[:25]:
        print(f"- {short(p)} — {len(L)}줄: " + " / ".join(f"{i}행 {l[:60]}" for i, l in L[: max(1, a.lines - 1)]))
    if len(T) > 25:
        print(f"- 그 밖의 글 자료 {len(T) - 25}개 (낱말을 좁혀 다시 찾는다)")
    print("\n## 드라이브의 조사 기록과 받아 둔 글")
    D = [(n, L) for n, t in drive_texts() if (L := [(i + 1, l.strip()) for i, l in enumerate(t) if any(k in norm(l) for k in keys)])]
    D.sort(key=lambda r: -len(r[1]))
    for n, L in D[:25]:
        print(f"- {short(n)} — {len(L)}줄: " + " / ".join(f"{i}행 {l[:60]}" for i, l in L[: max(1, a.lines - 1)]))
    print(f"- 그 밖의 글 {len(D) - 25}개 (낱말을 좁혀 다시 찾는다)" if len(D) > 25 else "" if D else "- 없음")
    if a.building:
        print("\n## 먼저 열 실측 모델과 도면 쪽")
        print("\n".join("- " + s for s in FIRST_OPEN.get(a.building, ["등록된 것 없음"])))
        first = [re.split(r" [(0-9]", x)[0] for x in FIRST_OPEN.get(a.building, [])]
        sheet, layers = map_sheet(a.building, b, at)
        print("\n## 뷰어에 넣어 둔 지도 (밖에서 새 지도를 받기 전에 먼저 연다)")
        print(f"- {short(sheet)} — {len(layers)}장을 이 건물 둘레만 잘라 모은 그림: {', '.join(layers)}" if sheet else "- 뷰어 지도 범위 밖")
        sim = similar_models(a.building, b, all_b, at)
        print("\n## 창·문·재질을 가져다 쓸 만한 블렌더 원본 (새로 그리기 전에 1개 이상 연다)")
        print("\n".join(f"- {f} — {n} ({g}, {m:.0f}m) 재질: {materials(f[8:-6])}" for _, m, f, n, g in sim) or "- 없음")
        if a.receipt:
            with open(a.receipt, "w", encoding="utf-8") as f:
                json.dump({"building": a.building, "all": ["건물배치_기준.md"] + ([os.path.basename(sheet)] if sheet else []),
                           "any": [[os.path.basename(p) for p in first]] if first else [], "otherBlend": bool(sim)}, f, ensure_ascii=False)
        print("\n## 이 건물이 화면 안에 드는 사진 (해 차례, 없어졌다고 적힌 해 뒤의 사진도 나옴 — 나무나 다른 건물에 가린 것은 열어 보아야 안다)")
        for y0, y1, t, img, n, m in photos_of(a.building):
            print(f"- {y0}～{y1} {t} · viewer/{img} (점 {n}/{m})")


if __name__ == "__main__":
    main()
