#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""수집 콘텐츠(콘텐츠-수집 폴더의 contents/manifest_combined.json)를 뷰어가 읽는 자료로 바꾼다.

만드는 것
- viewer/data/contents.json        뷰어의 통합 검색과 상세 화면이 읽는 자료
- viewer/assets/contents/*.jpg     수집 폴더에 저장된 그림, sources/contents_images/ 에 따로 받아 둔 그림, contents/item_originals.json 에 번호로 적은 드라이브 원본을 화면 크기로 줄인 것
- viewer/assets/contents/texts/    수집 폴더에 저장된 원문 글 파일
- out/contents/era_map.csv  시대를 옮긴 결과(확인용)

지키는 것
- 수집 폴더는 읽기만 한다. 통합 목록의 항목을 줄이지 않는다.
- 이 뷰어는 내부 연구용이어서 이용 조건과 관계없이 조사한 자료를 모두 싣는다. 이용 조건은 칸에 그대로 적어 두고,
  논문 등으로 공개할 때 쓸지는 사용자가 그때 정한다(2026-12-18 사용자 말씀).
- 수집 자료의 시대 번호는 1~9차의 옛 6개 시대(0～5)와 10~12차의 뷰어 8개 시대(era_scheme="viewer8", 0～7)를 모두 지원한다.
  옛 6개 시대는 뷰어의 8개 시대(0～7)로 옮긴다: 0·1·2는 그대로, 4→6, 5→7, 옛 3(1924～1977)은 OLD3_TO 참조(나머지는 3).
  era_scheme="viewer8" 항목은 0～7기 번호를 변환 없이 그대로 쓴다.
- 건물의 좌표와 높이는 싣지 않는다. 뷰어가 buildings.json 에서 건물 id로 읽는다(수집 자료의 좌표는 v1.0.21 값).
- 사진 정합에 이미 쓴 그림은 SAME_AS_PRESET 에 적고, 뷰어가 그 옛 사진 항목에 설명을 합쳐 한 번만 보인다.
"""
import argparse
import csv
import hashlib
import io
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata

import originals
import building_link_rules as rules
import reader_text

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_JSON = os.path.join(ROOT, "viewer/data/contents.json")
OUT_IMG = os.path.join(ROOT, "viewer/assets/contents")
ERA_CSV = os.path.join(ROOT, "out/contents/era_map.csv")
MAX_PX = 1600

# 옛 3기(1924～1977)가 붙은 항목 가운데 3기(1926～1945)가 아니거나 여러 시대에 걸치는 것. 근거는 date_or_period 칸.
OLD3_TO = {
    # 1924～1925년은 2기(1910～1925)다(2026-12-21 시대 구분 변경)
    "jp_media_plate_ndl_shisei_1924_west_annex": [2], "jp_story_jvms_1925_kawata_elephant_cartilage": [2],
    "kr_media_nmk_20012_outpatient_glass": [2, 3], "kr_media_suwon_51086_athletic_field": [2, 3],
    "fig_sim_hoseop": [3, 4], "fig_paik_inje": [3, 4], "fig_yun_ilseon": [3, 4], "fig_chang_keeryo": [3, 4],
    "fig_myung_juwan": [3, 4], "fig_lyuh_woonhyung": [4],
    "story_clocktower_restoration": [3, 4, 5], "story_liberation_snuh_founding": [4],
    "story_korean_war_snuh_massacre": [4], "news_chosun_202504_massacre": [4], "en_wiki_snuh_massacre_1950": [4],
    "story_wartime_refuge_minnesota_project": [4], "story_1978_main_hospital_modernization": [5],
    # 1992년 개관과 2007년 통합 이야기여서 1924～1977년에 드는 일이 없다. 옛 4·5에서 온 6·7기만 남긴다.
    "story_historic_site_248_medical_museum": [],
    "lit_oh_byeongdeun_seoul": [4], "lit_ju_hamchunwon_memoir": [3, 4, 5], "lit_snucmaa_sigyetap": [5],
    "lit_kim_sigyetap_essay": [3, 4, 5], "lit_park_kim_sigyetap_book": [3, 4, 5],
    "jp_story_sugihara_kampo_pharmacology": [3, 4], "jp_story_konpeki_alumni_postwar_memory": [4, 5],
    "jp_story_ggc_nurse_midwife_training_postwar": [3, 4], "story_kim2014_colonial_doctors_phd_careers": [3, 4],
    "kr_media_mm2014_1963_west_rooftop": [4], "kr_media_snuh_1959_outpatient_jeep": [4],
    "kr_media_mm2015_1950s_aerial_and_1979_demo": [4], "kr_media_snuh_1946_urology_portico": [4],
    "kr_media_snuh_1947_nurses_forecourt": [4], "kr_media_snuh_1958_surgery_portico": [4],
    "kr_media_snuh_1959_intern1_portico": [4], "kr_media_snuh_1973_obgyn_newbldg": [5],
    "kr_media_snuh_1973_clinical_skybridge": [5], "kr_media_snuh_1970s_old_ward_rooftops": [5],
    "kr_media_snuh_1979_snowy_courtyard": [],
    "en_west_umn_1955_report1": [4], "en_west_maloney_1956_snu_medicine": [4], "en_west_mitchell_1958_snuh": [4],
    "en_west_schimert_1959_snu_medicine": [4], "en_west_gault_1961_snuh": [4],
    "en_west_umn_1962_final_report15": [4], "en_west_gault_1999_oral_history": [4],
}

# 사진 정합에 이미 쓴 그림. 2026-12-18 두 그림을 나란히 열어 같은 사진임을 보았다(out/contents_20261218/pairs.jpg).
# 1908 배면 사진은 소장처 번호(cid=11001)가 같다.
SAME_AS_PRESET = {
    "jp_media_plate_ggc_hosp_panorama_1913": "preset_1913_panorama",
    "jp_media_plate_keijo_univ_campus_1934": "preset_1934_keijo_univ",
    "jp_media_plate_ndl_annual8_1923_sw_ne": "preset_1923_annual8_sw",
    "jp_media_plate_ndl_shisei_1924_west_annex": "preset_1924_outpatient_shisei",
    "jp_media_plate_ndl_yoran_1928_sw_panorama": "preset_1928_yoran_se",
    "jp_media_plate_ndl_album_1921_frontal_wide": "preset_1921_panorama",
    "jp_media_plate_ndl_keijou_1939_chimney": "preset_1939_keijo_hosp_chimney",
    "kr_media_nmk_20012_outpatient_glass": "preset_1924_outpatient_glass",
    "kr_media_snuh_1908_rear_wards_original": "preset_1908_rear_wards",
}

# 따로 받아 둔 그림의 원본은 구글 드라이브에 있다(2026-12-27). 저장소에 없으면 드라이브의 것을 쓴다.
DRIVE_INPUT = os.path.join(originals.drive_root(), "대한의원_조사자료/04_문헌_신문_보고서/뷰어_입력자료_20261210")


def first_dir(*paths):
    return next((p for p in paths if os.path.isdir(p)), paths[0])


EXTRA_IMG = first_dir(os.path.join(ROOT, "sources/contents_images"),
                      "/Users/hosan_korea/Work/projects/youtube/daehan_uiwon/sources/contents_images",
                      os.path.join(DRIVE_INPUT, "contents_images"))
if not os.path.isdir(EXTRA_IMG):  # 그림 없이 돌리면 뷰어의 그림이 지워진다
    raise SystemExit(f"따로 받아 둔 그림 폴더가 없다. 드라이브 앱을 켜고 다시 돌린다: {EXTRA_IMG}")
OUT_TXT = os.path.join(OUT_IMG, "texts")
HANGUL = re.compile(r"[가-힣]")
LETTER = re.compile(r"[가-힣぀-ヿ一-鿿々A-Za-z]")


def hangul_ratio(s):
    n = len(LETTER.findall(s))
    return len(HANGUL.findall(s)) / n if n else 0.0


def last_group(s):
    """맨 끝 괄호 묶음의 시작 위치. 괄호가 글 끝에서 닫히지 않으면 None."""
    if not s.endswith(")"):
        return None
    depth = 0
    for i in range(len(s) - 1, -1, -1):
        if s[i] == ")":
            depth += 1
        elif s[i] == "(":
            depth -= 1
            if depth == 0:
                return i
    return None


def split_title(raw):
    """외국어 제목 뒤에 적힌 한국어 제목을 앞에 보이고 원래 제목을 아래에 적는다. 글자는 바꾸지 않는다."""
    s = raw.strip()
    m = re.match(r"^([一-鿿々]+) \(([가-힣 ]+)(, [^)]*)?\) — (.+)$", s)
    if m:
        return f"{m[2]} ({m[1]}{m[3] or ''}) — {m[4]}", ""
    i = last_group(s)
    if i:
        head, tail = s[:i].strip(), s[i + 1:-1].strip()
        if hangul_ratio(tail) >= 0.4 and hangul_ratio(head) < 0.25:
            return tail, head
    if " — " in s:
        head, tail = s.split(" — ", 1)
        if hangul_ratio(tail) >= 0.6 and hangul_ratio(head) < 0.2:
            return tail.strip(), head.strip()
    return s, ""


def clean(v):
    return unicodedata.normalize("NFC", str(v or "")).replace("**", "").strip()


DROP_SENTENCE = re.compile(r"원문 미확인\(열지 못함|로컬 저장|JPEG 파일\(.*직접 확인했다|육안 판독했다|중복 배제했다")
SENT_SPLIT = re.compile(r"(?<=[.다요)])\s+")


def plain_ending(t):
    """「-습니다/-ㅂ니다」로 끝난 문장을 다른 항목과 같은 「-다」로 맞춘다."""
    t = t.replace("아닙니다", "아니다").replace("입니다", "이다").replace("습니다", "다")

    def fix(m):
        code = ord(m.group(1)) - 0xAC00
        if code % 28 != 17:  # 받침 ㅂ
            return m.group(0)
        return chr(0xAC00 + code - 17 + 4) + "다"  # 받침 ㄴ + 다

    return re.sub(r"([가-힣])니다", fix, t)


def refine(text, fixes):
    """설명 글에서 작업용 표현을 걷어 낸다. 사실은 더하지도 빼지도 않는다."""
    t = text
    for old, new in fixes:
        t = t.replace(old, new)
    t = re.sub(r"별도 (?:항목|출처) no\.\d+ ", "", t)
    t = re.sub(r" 및 no\.\d+ ", " 및 ", t)
    t = re.sub(r" ?\(`[^`]+`\)", "", t)
    t = re.sub(r" ?\((?:[a-z0-9]+_)+[a-z0-9]+\)", "", t)
    t = re.sub(r" ?\([^()\s]*\.(?:jpe?g|png)\)", "", t)
    t = re.sub(r"`([^`]+)`", r"「\1」", t).replace("확인하지 못한 글자이다", "확인하지 못했다")
    kept = [x for x in SENT_SPLIT.split(t) if x and not DROP_SENTENCE.search(x)]
    return plain_ending(" ".join(kept)).strip()


READER_FIELDS = ("title", "original", "date", "place", "summary", "excerpt", "excerptKo", "look", "source", "institution", "ref", "rights", "check")
# 위치 칸의 괄호 속 건물 id. 건물 이름은 상세 화면의 「건물」에 나온다.
PLACE_ID = re.compile(r" ?\((?=[^)]*[a-z]_)(?:[a-z0-9_~/ ,→·]|측)+\)")
NDL_PID_RE = re.compile(r"(?:dl\.ndl\.go\.jp/pid/|ndljp/pid/|R100000039-I)(\d+)")


def load_ndl_access_map():
    path = os.path.join(ROOT, "contents/ndl_access_map.json")
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("pids", {})


def load_excerpt_translations():
    path = os.path.join(ROOT, "contents/excerpt_translations.json")
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("translations", {})


def ndl_fields(it, ndl_pids):
    url = str(it.get("source_url") or "")
    inst = clean(it.get("source_institution"))
    ref = clean(it.get("archive_ref"))
    src_title = clean(it.get("source_title"))
    blob = " ".join((url, inst, ref, src_title))
    if not any(k in blob for k in ("ndl.go.jp", "ndljp", "국립국회도서관", "국회도서관")):
        return {}
    if "nanet.go.kr" in blob and not any(k in blob for k in ("ndl.go.jp", "ndljp", "일본")):
        return {}
    out = {"isNdl": True}
    is_ndl_url = "ndl.go.jp" in url
    if is_ndl_url:
        m = NDL_PID_RE.search(url) or NDL_PID_RE.search(ref) or NDL_PID_RE.search(blob)
        pid = m.group(1) if m else None
        if pid and pid in ndl_pids:
            out["ndlAccess"] = ndl_pids[pid]
        elif any(h in url for h in ("crd.ndl.go.jp", "ndl.go.jp/portrait", "ndl.go.jp/kaleido")):
            out["ndlAccess"] = "web_public"
        else:
            rt_raw = clean(it.get("rights_and_usage"))
            if "도서관 안에서만" in rt_raw or "관내 한정" in rt_raw:
                out["ndlAccess"] = "ndl_only"
            elif "송신 서비스" in rt_raw or "송신 한정" in rt_raw:
                out["ndlAccess"] = "ooc"
            elif "인터넷 공개" in rt_raw:
                out["ndlAccess"] = "internet"
    vm = clean(it.get("verification_method"))
    rt = clean(it.get("rights_and_usage"))
    if (
        ("본문 검색" in vm and "NDL Lab 전문 OCR 색인" not in vm)
        or ("검색 발췌" in vm)
        or ("본문 검색으로 읽은 발췌" in rt)
        or ("검색 발췌" in rt and is_ndl_url)
    ):
        out["excerptMode"] = "ndl_snippet"
    return out


ERA_END = [1907, 1910, 1925, 1945, 1967, 1977, 2001, 9999]


def era_of_year(y):
    return next(i for i, end in enumerate(ERA_END) if y <= end)


def viewer_eras(item):
    if item.get("era_scheme") == "viewer8":
        out = sorted(set(item["era_ids"]))
        for e in out:
            if not (0 <= e <= 7):
                raise SystemExit(f"모르는 8시대 번호 {e}: {item['record_id']}")
        return out
    out = set()
    for e in item["era_ids"]:
        if e in (0, 1, 2):
            out.add(e)
        elif e == 3:
            out.update(OLD3_TO.get(item["record_id"], [3]))
        elif e == 4:
            out.add(6)
        elif e == 5:
            out.add(7)
        else:
            raise SystemExit(f"모르는 시대 번호 {e}: {item['record_id']}")
    return sorted(out)


def add_image(full, stem, wanted):
    name = stem + ".jpg"
    im = Image.open(full).convert("RGB")
    im.thumbnail((MAX_PX, MAX_PX), Image.LANCZOS)
    im.save(os.path.join(OUT_IMG, name), "JPEG", quality=84, optimize=True)
    wanted.add(name)
    return f"assets/contents/{name}"


# 목록 줄에 보일 매체 이름. 출처 칸에 가장 먼저 나온 것을 쓴다(앞이 보일 이름, 뒤가 자료에 적힌 다른 표기)
MEDIA = [
    ("황성신문", "皇城新聞"), ("대한매일신보", "大韓每日申報"), ("매일신보", "每日申報"), ("동아일보", "東亞日報"), ("조선일보", "朝鮮日報"), ("중앙일보", ""), ("매일경제", ""),
    ("한성신문", "漢城新聞"), ("조선신문", "朝鮮新聞"), ("조선신보", "朝鮮新報"), ("경성신보", "京城新報"), ("경성일보", "京城日報"), ("만주일일신문", "滿洲日日新聞|満洲日日新聞"),
    ("도쿄아사히신문", "東京朝日新聞"), ("요미우리신문", "讀賣新聞|読売新聞"), ("오사카아사히신문", "大阪朝日新聞"), ("오사카마이니치신문", "大阪毎日新聞"), ("대만일일신보", "台湾日日新報|臺灣日日新報"),
    ("도쿄니치니치신문", "東京日日新聞"), ("The Japan Times", "Japan Times|재팬 타임스"), ("The Japan Weekly Mail", "Japan Weekly Mail"), ("The Korea Review", "Korea Review"),
    ("The Korea Mission Field", "Korea Mission Field"), ("The Korean Repository", "Korean Repository"), ("Army and Navy Journal", ""), ("The Korea Times", "Korea Times"),
    ("The North-China Herald", "North-China Herald|노스 차이나 헤럴드"), ("Hong Kong Daily Press", "Hongkong Daily Press|Hongkong Weekly Press"),
    ("조선총독부 관보", "朝鮮總督府官報|朝鮮総督府官報|조선총독부관보"), ("대한제국 관보", "舊韓國官報|구한국 관보"), ("일본 관보", "『官報』"),
]
# 같은 기관이 한국어와 일본어로 섞여 적힌 것을 목록 줄에서는 1가지로 보인다(상세의 「제공」 칸은 원래 글자 그대로)
HOLDERS = [("国立国会図書館|일본 국립국회도서관", "일본 국립국회도서관"), ("国立公文書館", "일본 국립공문서관"), ("アジア歴史資料センター", "일본 아시아역사자료센터"),
           ("防衛省防衛研究所|방위성 방위연구소", "일본 방위연구소"), ("外務省外交史料館", "일본 외교사료관")]
IN_TITLE = re.compile(r"신문|신보|일보|Times|Herald|Review|관보|Press|Mail|헤럴드|타임스")


def medium_of(rec):
    """목록 줄에 보일 매체나 소장처. 제목에 매체 이름이 이미 있으면 비운다."""
    hits = [(rec["source"].find(n), ko, alt) for ko, alt in MEDIA for n in [ko, *filter(None, alt.split("|"))] if n in rec["source"]]
    if hits:
        _, ko, alt = min(hits)
        return "" if any(n in rec["title"] for n in [ko, *filter(None, alt.split("|"))]) else ko
    if rec["category"] == "newspaper_article" and IN_TITLE.search(rec["title"].split("—")[0]):
        return ""
    first = re.split(r"\s*[/(（;·]\s*", rec["institution"])[0].strip()
    return next((ko for pat, ko in HOLDERS if re.match(pat, first)), first)


def original_rows():
    """원본파일_목록.csv 의 번호 → 줄."""
    return {r["번호"]: r for v in originals.rows().values() for r in v}


def add_original(rid, spec, by_no, wanted):
    """contents/item_originals.json 에 적힌 원본 1개를 화면 크기로 줄인다. 이름에 번호와 자른 범위가 들어 있어, 이미 만든 것은 드라이브에서 다시 읽지 않는다."""
    box = spec.get("box")
    name = f"{rid}_o{spec['no']}" + (f"_p{spec['page']}" if spec.get("page") else "") + ("_" + "-".join(map(str, box)) if box else "") + ".jpg"
    out = os.path.join(OUT_IMG, name)
    if not os.path.isfile(out):
        row = by_no.get(str(spec["no"]))
        full = originals.path_of(row) if row else None
        if not full:
            raise SystemExit(f"{rid}: 원본 {spec['no']}번이 목록이나 드라이브에 없다")
        if spec.get("page"):  # PDF의 1쪽
            ppm = subprocess.run(["pdftoppm", "-f", str(spec["page"]), "-l", str(spec["page"]), "-scale-to", str(spec.get("max", MAX_PX)), full], capture_output=True, check=True).stdout
            im = Image.open(io.BytesIO(ppm))
        else:
            im = Image.open(full)
        im = im.crop(box) if box else im
        im = im.convert("RGB")
        px = spec.get("max", MAX_PX)
        im.thumbnail((px, px), Image.LANCZOS)
        im.save(out, "JPEG", quality=84, optimize=True)
    wanted.add(name)
    return f"assets/contents/{name}"


def people_photo_names():
    """인물 관계도(viewer/data/people_relations.json)가 사람 사진으로 쓰는 그림의 파일 이름.

    이야기·기록 항목의 그림이 아니어서 아래의 「쓰지 않는 그림 지우기」에 걸린다. 여기서 이름을 모아 지우지 않게 한다.
    """
    path = os.path.join(ROOT, "viewer/data/people_relations.json")
    if not os.path.isfile(path):
        return set()
    with open(path, encoding="utf-8") as f:
        people = json.load(f).get("people", [])
    srcs = (f.get("src", "") for p in people for f in [p.get("photo") or {}, *(p.get("photos") or [])])
    return {os.path.basename(s) for s in srcs if s.startswith("assets/contents/")}


def default_source():
    # 통합 목록 판이 가장 높은 곳을 쓴다: 옆 작업 폴더, 저장소 안 contents/
    cands = [os.path.join(os.path.dirname(ROOT), "콘텐츠-수집", "contents"),
             os.path.join(ROOT, "contents")]
    def ver(d):
        try:
            return tuple(int(x) for x in json.load(open(os.path.join(d, "manifest_combined.json"), encoding="utf-8"))["collectionVersion"].split("."))
        except Exception:
            return (-1,)
    return max(cands, key=ver)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=default_source(), help="contents 폴더")
    args = ap.parse_args()
    src = os.path.abspath(args.source)
    manifest = os.path.join(src, "manifest_combined.json")
    raw = open(manifest, "rb").read()
    doc = json.loads(raw)
    items = doc["items"]

    bids = {b["id"] for b in json.load(open(os.path.join(ROOT, "viewer/data/buildings.json"), encoding="utf-8"))}
    pids = {p["id"] for p in json.load(open(os.path.join(ROOT, "viewer/data/photo_presets.json"), encoding="utf-8"))}
    ids = {i["record_id"] for i in items}
    for name, table in (("OLD3_TO", OLD3_TO), ("SAME_AS_PRESET", SAME_AS_PRESET)):
        gone = set(table) - ids
        if gone:
            raise SystemExit(f"{name}에 적힌 항목이 수집 자료에 없습니다: {sorted(gone)}")
    if set(SAME_AS_PRESET.values()) - pids:
        raise SystemExit(f"없는 사진 프리셋: {sorted(set(SAME_AS_PRESET.values()) - pids)}")

    lw = json.load(open(os.path.join(ROOT, "contents/later_writings.json"), encoding="utf-8"))
    later, not_later = lw["published"], set(lw["firsthand"])
    fixes_all = json.load(open(os.path.join(ROOT, "scripts/contents_text_fixes.json"), encoding="utf-8"))
    ndl_pids = load_ndl_access_map()
    excerpt_ko_map = load_excerpt_translations()
    with open(os.path.join(ROOT, "contents/building_links.json"), encoding="utf-8") as f:
        blinks = json.load(f)
    gone = [x for k in ("add", "remove") for rid, v in blinks[k].items() for x in ([rid] if rid not in ids else []) + [b for b in v if b not in bids]]
    if gone:
        raise SystemExit(f"building_links.json 에 없는 콘텐츠나 건물: {gone}")
    os.makedirs(OUT_TXT, exist_ok=True)
    out, era_rows, wanted, wanted_txt = [], [], set(), set()
    problems = []
    shown = json.load(open(os.path.join(ROOT, "contents/item_originals.json"), encoding="utf-8"))
    by_no = original_rows()
    gone = (set(shown["items"]) | set(shown["youtube"]) | set(shown["noImage"])) - ids
    if gone:
        raise SystemExit(f"item_originals.json 에 적힌 항목이 수집 자료에 없습니다: {sorted(gone)}")
    no_picture = []
    # 지운 자료의 번호는 비워 두어 뒤의 자료의 번호가 밀리지 않게 한다(contents/removed_items.json)
    removed = json.load(open(os.path.join(ROOT, "contents/removed_items.json"), encoding="utf-8"))["items"]
    back = sorted({x["id"] for x in removed} & ids)
    if back:
        raise SystemExit(f"지운 자료가 수집 자료에 다시 들어 있습니다: {back}")
    skip = {x["no"] for x in removed}
    numbers = (n for n in itertools.count(1) if n not in skip)
    for no, it in zip(numbers, items):
        rid = it["record_id"]
        missing = [b for b in it["target_building_ids"] if b not in bids]
        if missing:
            raise SystemExit(f"{rid}: 뷰어에 없는 건물 {missing}")
        title, original = split_title(clean(it["title"]))
        fixes = fixes_all.get(str(no), [])
        raw_text = " ".join(clean(it.get(k)) for k in ("summary", "visual_description"))
        for old, _new in fixes:
            if old not in raw_text:
                raise SystemExit(f"고침표 {no}번: 수집 글에 없는 글자입니다 — {old[:40]}")
        images = []
        preset = SAME_AS_PRESET.get(rid)
        texts = []
        rels = [x.strip() for x in str(it.get("relative_media_path") or "").split(";")]
        rels += [("" if x.startswith(("contents/", "english/", "japan/", "media/")) else os.path.dirname(rels[0]) + "/../") + x for x in (it.get("additional_local_files") or [])]
        if it.get("local_primary_text_file"):
            rels.append(it["local_primary_text_file"].replace("contents/", "", 1))
        for rel in dict.fromkeys(os.path.normpath(x) for x in rels if x):
            full = os.path.join(src, rel)
            if not os.path.isfile(full):
                continue
            if re.search(r"\.(jpe?g|png|webp)$", rel, re.I) and not preset:
                images.append(add_image(full, os.path.splitext(os.path.basename(rel))[0], wanted))
            elif rel.endswith(".txt"):
                name = os.path.basename(rel)
                with open(full, "rb") as fi, open(os.path.join(OUT_TXT, name), "wb") as fo:
                    fo.write(fi.read())
                wanted_txt.add(name)
                texts.append(f"assets/contents/texts/{name}")
        # 수집 폴더에 저장하지 않았던 그림은 sources/contents_images/<항목 id>[_2…].jpg 로 따로 받아 둔다
        if not preset and os.path.isdir(EXTRA_IMG):
            for fn in sorted(os.listdir(EXTRA_IMG)):
                if re.fullmatch(re.escape(rid) + r"(_\d+)?\.(jpe?g|png|webp)", fn, re.I):
                    images.append(add_image(os.path.join(EXTRA_IMG, fn), os.path.splitext(fn)[0], wanted))
        if not preset:
            images += [add_original(rid, s, by_no, wanted) for s in shown["items"].get(rid, [])]
        # 사진·그림·영상·음원 항목은 창 안에서 실물이 보여야 한다. 보일 것이 없으면 까닭을 적어야 통과한다
        if it["category"] == "media_visual_audio" and not (images or preset or rid in shown["youtube"] or rid in shown["noImage"]):
            no_picture.append(f"{no} {rid}")
        held = os.path.join(ROOT, "contents/original_texts", rid + ".txt")  # 받아 둔 원문에서 뽑은 글(scripts/link_originals.py)
        if not texts and os.path.isfile(held):
            shutil.copyfile(held, os.path.join(OUT_TXT, rid + ".txt"))
            wanted_txt.add(rid + ".txt")
            texts.append(f"assets/contents/texts/{rid}.txt")
        eras = viewer_eras(it)
        blds = rules.linked(it["target_building_ids"], eras, blinks["add"].get(rid, []), blinks["remove"].get(rid, []))
        era_rows.append([no, rid, it["era_ids"], eras, it["date_or_period"], it["title"]])
        # 시대별 목록에 보일 시대: 뒤에 나온 연구·기사는 글이 나온 해의 시대에만 보인다(contents/later_writings.json)
        first = min([int(y) for y in re.findall(r"(?<!\d)(?:1[89]|20)\d\d(?!\d)", re.sub(r"\([^)]*\)", "", clean(it["date_or_period"])))] or [0])
        list_eras = [e for e in eras if e == era_of_year(later[rid])] if rid in later else None
        if rid not in later and rid not in not_later and eras and first >= 1946 and ERA_END[min(eras)] < first:
            raise SystemExit(f"{no}번 {rid}: {first}년에 나온 글이 {min(eras)}기에 들어 있다. 뒤에 나온 연구·기사면 contents/later_writings.json 의 published 에, 겪은 사람의 회고나 그때의 자료면 firsthand 에 적는다")
        rec = {
            "no": no, "id": rid, "category": it["category"], "reality": it["reality_type"],
            "title": title, "original": original, "date": clean(it["date_or_period"]), "eras": eras,
            "place": rules.place_of(clean(it["spatial_anchor"]), it["target_building_ids"], blds), "precision": it["anchor_precision"],
            "buildings": blds,
            "summary": refine(clean(it["summary"]), fixes), "excerpt": clean(it["key_excerpt_or_fact"]),
            "excerptKo": clean(it.get("key_excerpt_ko") or excerpt_ko_map.get(rid) or ""),
            "look": refine(clean(it.get("visual_description")), fixes),
            "source": clean(it["source_title"]), "institution": clean(it["source_institution"]), "ref": clean(it.get("archive_ref")), "url": it["source_url"],
            "rights": clean(it["rights_and_usage"]), "check": clean(it["source_check"]), "onlineAccess": clean(it.get("online_access")),
            "region": it["origin_region"], "wave": clean(it.get("wave")), "images": list(dict.fromkeys(images)), "texts": texts, "listEras": list_eras,
        }
        if preset:
            rec["presetId"] = preset
        if rid in shown["youtube"]:
            rec["youtube"] = shown["youtube"][rid]
        rec.update(ndl_fields(it, ndl_pids))
        # 독자가 읽는 글로 맞추고, 작업 경위를 적은 말이 남았으면 멈춘다(scripts/reader_text.py)
        rec["place"] = PLACE_ID.sub("", rec["place"])
        for fk in READER_FIELDS:
            if rec.get(fk):
                rec[fk] = reader_text.clean(rec[fk])
        reader_text.apply_fixes("contents", no, rec, READER_FIELDS)
        reader_text.tilde(rec, READER_FIELDS)
        rec["medium"] = medium_of(rec)
        problems += reader_text.check("이야기·기록", f"{no} {rid}", rec, READER_FIELDS)
        out.append({k: v for k, v in rec.items() if v not in ("", [], None) or k in ("eras", "buildings") or (k == "listEras" and v == [])})

    reader_text.finish(problems)
    if no_picture:
        raise SystemExit(f"그림이나 영상이 없는 사진·영상 항목 {len(no_picture)}건: {no_picture} — contents/item_originals.json 의 items·youtube 에 적거나, 공개된 그림이 없으면 noImage 에 까닭을 적는다")

    keep = wanted | people_photo_names()
    for fn in os.listdir(OUT_IMG):
        if fn.endswith(".jpg") and fn not in keep:
            os.remove(os.path.join(OUT_IMG, fn))
    for fn in os.listdir(OUT_TXT):
        if fn not in wanted_txt:
            os.remove(os.path.join(OUT_TXT, fn))
    payload = {
        "source": {"file": "contents/manifest_combined.json", "collectionVersion": doc["collectionVersion"],
                   "updatedAt": doc["updatedAt"], "sha256": hashlib.sha256(raw).hexdigest(),
                   "itemsSha256": hashlib.sha256(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()},
        "count": len(out), "items": out,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.makedirs(os.path.dirname(ERA_CSV), exist_ok=True)
    with open(ERA_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["번호", "항목", "수집 자료의 시대", "뷰어의 시대", "시기", "제목"])
        w.writerows(era_rows)
    print(json.dumps({"항목": len(out), "정합 사진과 합친 항목": len(SAME_AS_PRESET), "그림": len(wanted), "원문 글 파일": len(wanted_txt), "그림이 있는 항목": sum(bool(r.get("images")) for r in out),
                      "건물 연결 없음": sum(not r["buildings"] for r in out), "시대 없음": sum(not r["eras"] for r in out)}, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
