#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""대한의원·연건동 수집 콘텐츠 통합 자료목록 빌더 (v2.0.0 · 1~14차).

입력(SSOT):
  - 기존 1~9차 기준본 252건 (contents/manifest_combined.json v1.9.0 · contents/콘텐츠_전체목록.csv · contents/콘텐츠_전체목록.md)
  - 10차 보저 중령(주일 영국대사관 육군무관, 1909~1910) 1차 자료군 23건 (contents/boger_1909_1910/manifest.json)
  - 11차 1차 보완조사(영국·미국·일본 누락 1차 자료 + 지석영·한국인 의료진) 139건 (contents/supplement_20261221/manifest.json)
  - 12차 2차 보완조사(촉탁 법제·불령선인 판결문·영업면허·공공사회 역할) 118건 (contents/supplement_20261221_p2/manifest.json)
  - 13차 주제 연구 보고서 근거 보충 (contents/supplement_20261223/manifest.json — 보고서를 쓰며 새로 확인한 자료를 items 끝에 더한다)
  - 14차 해외자료 추가확보 (contents/supplement_20261228/manifest.json — 일본·영어권 사이트에서 모아 원문과 견준 자료)
  - 건물 좌표 기준본 (viewer/data/buildings.json)

출력:
  - contents/manifest_combined.json (collectionVersion 2.0.0)
  - contents/콘텐츠_전체목록.csv (UTF-8 BOM, 28열)
  - contents/콘텐츠_전체목록.md (총괄표 + 1~14차 + 미열람·분리 58건 및 파생 카탈로그 안내)
  - contents/README.md (전체 현황 및 하위 폴더 색인)

원칙:
  - 하위 조사 패키지(boger_1909_1910/, supplement_20261221/, supplement_20261221_p2/)의 원본 파일은 수정하지 않는다.
  - 1~9차 252건의 순번(1~252)·원문 대조 기록·기존 본문을 보존하여 scripts/contents_text_fixes.json 및 viewer/data/contents.json과 100% 호환되게 유지한다.
  - 10차부터는 뷰어 8시대 체계(0~7기)로 작성되었으므로 era_scheme="viewer8"을 명시해 1946~1948년 항목(4기)이 6기로 오매핑되지 않게 한다.
  - 반복 실행해도 동일한 산출물이 나오는 멱등(idempotent) 빌드를 유지한다.
"""
import collections
import csv
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENTS_DIR = os.path.join(ROOT, "contents")
BUILDINGS_JSON = os.path.join(ROOT, "viewer/data/buildings.json")

MANIFEST_COMBINED = os.path.join(CONTENTS_DIR, "manifest_combined.json")
CATALOG_CSV = os.path.join(CONTENTS_DIR, "콘텐츠_전체목록.csv")
CATALOG_MD = os.path.join(CONTENTS_DIR, "콘텐츠_전체목록.md")
README_MD = os.path.join(CONTENTS_DIR, "README.md")

BOGER_MANIFEST = os.path.join(CONTENTS_DIR, "boger_1909_1910/manifest.json")
SUPP1_MANIFEST = os.path.join(CONTENTS_DIR, "supplement_20261221/manifest.json")
SUPP2_MANIFEST = os.path.join(CONTENTS_DIR, "supplement_20261221_p2/manifest.json")
SUPP3_MANIFEST = os.path.join(CONTENTS_DIR, "supplement_20261223/manifest.json")
SUPP4_MANIFEST = os.path.join(CONTENTS_DIR, "supplement_20261228/manifest.json")

COLLECTION_VERSION = "2.0.0"
UPDATED_AT = "2026-12-28"

CATEGORY_KO = {
    "real_figure": "실재인물",
    "historical_story": "역사 이야기·사건",
    "newspaper_article": "신문기사",
    "literature_essay": "문학·수필·가상",
    "media_visual_audio": "시각·음원·영상",
}

REALITY_KO = {
    "real": "실재",
    "nonfiction_essay": "비허구 산문",
    "fiction": "가상·허구",
}

SOURCE_TIER_KO = {
    "primary_official": "1차 공문서·관보",
    "primary_press": "1차 동시대 신문·정기간행물",
    "primary_medical_journal": "1차 의학·학술지",
    "primary_memoir": "1차 회고·기행",
    "secondary_scholarship": "학술 연구·선행문헌",
}

SUPP1_CARD_BY_TRACK = {
    "uk_us": "supplement_20261221/대한의원_보완조사_종합보고서.md",
    "jp_jacar": "supplement_20261221/대한의원_보완조사_종합보고서.md",
    "ji_seokyeong": "supplement_20261221/지석영_무마차원_팩트체크_및_1910이후.md",
    "korean_staff": "supplement_20261221/한국인_의료진_1910이후_명부_및_이규선검증.md",
}

SUPP2_CARD_BY_TRACK = {
    "p2_shokutaku": "supplement_20261221_p2/촉탁_법제_및_지석영_사무촉탁_분석.md",
    "p2_futei": "supplement_20261221_p2/불령선인_판결문_독립운동_역할보고서.md",
    "p2_business": "supplement_20261221_p2/영업면허_상업등기_개업활동_보고서.md",
    "p2_press_social": "supplement_20261221_p2/판임관_초기졸업생_공공사회_역할보고서.md",
}

SUPP1_TRACK_LABEL = {
    "uk_us": "영국·미국·영문 1차 아카이브",
    "jp_jacar": "일본 JACAR·NDL·법령·J-STAGE",
    "ji_seokyeong": "지석영 팩트체크 및 1910년 이후",
    "korean_staff": "한국인 의료진 1910년 이후 및 이규선 검증",
}

SUPP3_TRACK_LABEL = {
    "p3_report_basis": "주제 연구 보고서 근거",
    "p3_patient_story": "총독부의원·경성제대 부속의원의 환자와 사건",
}

SUPP2_TRACK_LABEL = {
    "p2_shokutaku": "촉탁 법제·지석영 사무촉탁",
    "p2_futei": "불령선인·판결문·독립운동",
    "p2_business": "영업면허·상업등기·개업활동",
    "p2_press_social": "판임관·초기졸업생 공공·사회 역할",
}

# 11차(supplement_20261221) 핵심 판독 도판 15장 -> 해당 record_id 1:1 매핑
SUPP1_PLATE_MAP = {
    "supp_ukus_jt_1910_08_27_ume_kenjiro_death": [
        "supplement_20261223/plates/01_JT19100827_p3_ume_obituary_a.png",
        "supplement_20261223/plates/02_JT19100827_p3_ume_obituary_b.png",
    ],
    "supp_ukus_ar_1907_taihan_fees_stats": [
        "supplement_20261221/plates/01_UKUS_AR1907_p91_fees_stats.png",
        "supplement_20261221/plates/02_UKUS_AR1907_n107_photo_plate.png",
    ],
    "supp_ukus_ar_1908_09_taihan_budget": [
        "supplement_20261221/plates/03_UKUS_AR1908_09_p164_revenue.png",
    ],
    "supp_ukus_jwm_1909_12_casati_death": [
        "supplement_20261221/plates/04_UKUS_JWM_19091218_casati.png",
    ],
    "supp_jp_jacar_1909_casati_daehan_hospital": [
        "supplement_20261221/plates/05_JP_JACAR_B18010529800_casati.png",
    ],
    "supp_jp_ndl_1920_ggc_hospital_shuka_kitei": [
        "supplement_20261221/plates/06_JP_NDL1621991_shuka_kitei_LT.png",
        "supplement_20261221/plates/07_JP_NDL1621991_shuka_kitei_LB.png",
    ],
    "supp_jp_ndl_1909_tokanfu_toukei_nenpo4_daehan": [
        "supplement_20261221/plates/08_JP_NDL805853_toukei4_p249.png",
    ],
    "supp_jisy_pressian_20100906_muma_source": [
        "supplement_20261221/plates/09_JISY_1910_staff_roster_full.png",
    ],
    "supp_jisy_ggk_19110329_shokutaku_dismiss": [
        "supplement_20261221/plates/10_JISY_GGK_19110329_171_shokutaku.png",
        "supplement_20261221_p2/plates/03_SHOK_GGK19110329_171_jisy_dismiss.png",
    ],
    "supp_jisy_ggk_19121107_jaedong_school_member": [
        "supplement_20261221/plates/11_JISY_GGK_19121107_082_jaedong.png",
    ],
    "supp_jisy_ggk_19140213_uisaeng_license6": [
        "supplement_20261221/plates/12_JISY_GGK_19140213_460_license6.png",
    ],
    "supp_jisy_ggk_19350318_license_return_death": [
        "supplement_20261221/plates/13_JISY_GGK_19350318_2452_death.png",
    ],
    "supp_krstaff_ndl_1929_isekiroku_leegyuseon_yubyeongpil_parkgyeyang": [
        "supplement_20261221/plates/14_KRSTAFF_NDL1050590_lee_gyuseon.png",
    ],
    "supp_krstaff_ndl_1915_ggc_roster_medofficers_assistants": [
        "supplement_20261221/plates/15_KRSTAFF_NDL927660_1915_roster.png",
    ],
}

# 12차(supplement_20261221_p2) 핵심 판독 도판 17장 매핑
# (03_SHOK_GGK19110329_171_jisy_dismiss.png는 11차 지석영 관보 제171호 항목의 광역 맥락 도판으로 함께 연결)
SUPP2_PLATE_MAP = {
    "p2_shok_ndl_19110414_kunrei35_shokutaku_teate_rule": [
        "supplement_20261221_p2/plates/01_SHOK_NDL2951701_kunrei35_p1.png",
    ],
    "p2_shok_ggk_19101031_hosp_oct1_panim_roster": [
        "supplement_20261221_p2/plates/02_SHOK_GGK19101031_053_oct1_panim.png",
    ],
    "p2_shok_ggk_19110415_zanmu_shokutaku_15_m43end": [
        "supplement_20261221_p2/plates/04_SHOK_GGK19110415_185_zanmu15.png",
    ],
    "p2_shok_ggk_19110715_pibyeongjun_hosp_shokutaku_28yen": [
        "supplement_20261221_p2/plates/05_SHOK_GGK19110715_263_pibyeongjun_28yen.png",
    ],
    "p2_futei_jacar_1899_choi_gyuik_senju": [
        "supplement_20261221_p2/plates/06_FUTEI_JACAR_C04013618800_choigyuik.png",
    ],
    "p2_futei_jacar_1923_na_yeonghwan_manchuria_doctors": [
        "supplement_20261221_p2/plates/07_FUTEI_JACAR_B03041644200_nayeonghwan.png",
    ],
    "p2_futei_jacar_1919_1921_futei_korean_doctors": [
        "supplement_20261221_p2/plates/08_FUTEI_JACAR_C06031088400_samseong.png",
    ],
    "p2_biz_ggk_19110531_35graduates_licenses": [
        "supplement_20261221_p2/plates/09_BIZ_GGK19110531_224_35grads.png",
    ],
    "p2_biz_ggk_19110810_pibyeongjun_yusehwan_registry": [
        "supplement_20261221_p2/plates/10_BIZ_GGK19110810_285_yusehwan_pi.png",
    ],
    "p2_biz_ggk_19170314_yusehwan_license_return": [
        "supplement_20261221_p2/plates/11_BIZ_GGK19170314_1381_yusehwan_death.png",
    ],
    "p2_biz_ggk_19190414_choigukhyeon_license_return": [
        "supplement_20261221_p2/plates/12_BIZ_GGK19190414_2001_choigukhyeon_death.png",
    ],
    "p2_biz_ggk_19200216_tongyang_dyeing_founding": [
        "supplement_20261221_p2/plates/13_BIZ_GGK19200216_2251_tongyang.png",
    ],
    "p2_biz_ggk_19420220_parkgyeyang_baehwa_board": [
        "supplement_20261221_p2/plates/14_BIZ_GGK19420220_4518_parkgyeyang.png",
    ],
    "p2_soc_ndl_1925_okayama_ji_seongyun_kang_wonyeong": [
        "supplement_20261221_p2/plates/15_SOC_NDL940616_jiseongyun_okayama.png",
    ],
    "p2_soc_ggk_19220911_lee_eunjeup_gunsu": [
        "supplement_20261221_p2/plates/16_SOC_GGK19220911_leeeunjeup_gunsu.png",
    ],
    "p2_soc_ndl_1917_yuntaeha_grade6_tenure": [
        "supplement_20261221_p2/plates/17_SOC_NDL927662_yuntaeha_grade6.png",
    ],
}

# build_contents_data.py와 동일한 1~9차(옛 6시대) -> 뷰어 8시대 매핑표 (요약 통계 일관성용)
OLD3_TO = {
    "fig_sim_hoseop": [3, 4], "fig_paik_inje": [3, 4], "fig_yun_ilseon": [3, 4], "fig_chang_keeryo": [3, 4],
    "fig_myung_juwan": [3, 4], "fig_lyuh_woonhyung": [4],
    "story_clocktower_restoration": [3, 4, 5], "story_liberation_snuh_founding": [4],
    "story_korean_war_snuh_massacre": [4], "news_chosun_202504_massacre": [4], "en_wiki_snuh_massacre_1950": [4],
    "story_wartime_refuge_minnesota_project": [4], "story_1978_main_hospital_modernization": [5],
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


def compute_viewer_eras(it):
    if it.get("era_scheme") == "viewer8":
        return sorted(set(it.get("era_ids") or []))
    out = set()
    for e in it.get("era_ids") or []:
        if e in (0, 1, 2):
            out.add(e)
        elif e == 3:
            out.update(OLD3_TO.get(it["record_id"], [3]))
        elif e == 4:
            out.add(6)
        elif e == 5:
            out.add(7)
    return sorted(out)


def md_escape(text):
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def resolve_anchors(bids, bmap):
    out = []
    for bid in bids:
        if bid not in bmap:
            raise SystemExit(f"viewer/data/buildings.json에 없는 건물 ID: {bid}")
        b = bmap[bid]
        out.append({
            "id": bid,
            "name": b["name"],
            "center_xz": b["center"],
            "ground_y": b.get("groundY"),
            "height": b.get("height"),
            "eras": b.get("eras", []),
        })
    return out


def infer_spatial_anchor(bids, bmap):
    if not bids:
        return "대한의원 · 연건동 일대 (외부 연계 기록)"
    names = [bmap[b]["name"].split(" (")[0] for b in bids]
    return " · ".join(names)


def infer_precision(bids):
    if not bids:
        return "site_wide"
    if len(bids) == 1 and bids[0] == "daehan_main":
        return "site_wide"
    return "campus_zone"


def normalize_boger_item(raw_it, bmap):
    it = dict(raw_it)
    it.pop("no", None)
    it["wave"] = "10차"
    it["collected_date"] = "2026-12-21"
    it["era_scheme"] = "viewer8"
    it["relative_card_path"] = "boger_1909_1910/보저중령_자료목록.md"
    # relative_media_path: 세미콜론 구분자 표준화 ("; ")
    if it.get("relative_media_path"):
        parts = [p.strip() for p in str(it["relative_media_path"]).split(";") if p.strip()]
        for p in parts:
            full = os.path.join(CONTENTS_DIR, p)
            if not os.path.isfile(full):
                raise SystemExit(f"보저 도판 파일 없음: {full}")
        it["relative_media_path"] = "; ".join(parts)
    it["resolved_anchors"] = resolve_anchors(it.get("target_building_ids") or [], bmap)
    return it


def normalize_supp_item(raw_it, wave, card_map, plate_map, plate_meta, bmap):
    it = dict(raw_it)
    rid = it["record_id"]
    it["wave"] = wave
    it["collected_date"] = raw_it.get("collected_date") or "2026-12-21"
    it["era_scheme"] = "viewer8"
    bids = it.get("target_building_ids") or []
    it["resolved_anchors"] = resolve_anchors(bids, bmap)
    if not it.get("spatial_anchor"):
        it["spatial_anchor"] = infer_spatial_anchor(bids, bmap)
    if not it.get("anchor_precision"):
        it["anchor_precision"] = infer_precision(bids)
    it["relative_card_path"] = card_map.get(it.get("track", ""), "")
    if it["relative_card_path"]:
        full_card = os.path.join(CONTENTS_DIR, it["relative_card_path"])
        if not os.path.isfile(full_card):
            raise SystemExit(f"보고서 파일 없음: {full_card}")
    plates = it.pop("plates", None) or plate_map.get(rid, [])
    if plates:
        descs = []
        for p in plates:
            full_p = os.path.join(CONTENTS_DIR, p)
            if not os.path.isfile(full_p):
                raise SystemExit(f"도판 파일 없음: {full_p}")
            fn = os.path.basename(p)
            pm = plate_meta.get(fn) or {}
            if pm.get("description"):
                descs.append(pm["description"])
        it["relative_media_path"] = "; ".join(plates)
        it["media_type"] = "1차 원판 도판"
        it["media_format_or_resolution"] = f"PNG {len(plates)}매"
        if descs and not it.get("visual_description"):
            it["visual_description"] = " / ".join(descs)
    return it


def number_at(position):
    """차례(1부터)를 번호로 바꾼다. 지운 자료의 번호는 다시 쓰지 않는다(contents/removed_items.json)."""
    with open(os.path.join(CONTENTS_DIR, "removed_items.json"), encoding="utf-8") as f:
        no = position
        for gone in sorted(x["no"] for x in json.load(f)["items"]):
            no += gone <= no
    return no


def item_to_csv_row(position, it, bmap, sub_type_override=None):
    no = number_at(position)
    bids = it.get("target_building_ids") or []
    bnames = "; ".join(bmap[b]["name"] for b in bids)
    eids = ", ".join(str(e) for e in (it.get("era_ids") or []))
    sub_type = sub_type_override or SOURCE_TIER_KO.get(it.get("source_tier", ""), REALITY_KO.get(it.get("reality_type", ""), "실재"))
    note = it.get("source_check_note") or it.get("verification_method") or ""
    return [
        str(no),
        it.get("wave", ""),
        it.get("collected_date", ""),
        it.get("origin_region", ""),
        it.get("category", ""),
        CATEGORY_KO.get(it.get("category", ""), it.get("category", "")),
        it.get("reality_type", ""),
        sub_type,
        "",
        it.get("track") or it.get("group") or it.get("korean_research_status") or "",
        it["record_id"],
        it.get("title", ""),
        it.get("date_or_period", ""),
        eids,
        ", ".join(bids),
        bnames,
        it.get("anchor_precision", ""),
        it.get("spatial_anchor", ""),
        it.get("media_type", ""),
        it.get("media_format_or_resolution", ""),
        it.get("relative_card_path", ""),
        it.get("relative_media_path", ""),
        it.get("source_institution", ""),
        it.get("source_title", ""),
        it.get("source_url", ""),
        it.get("rights_and_usage", ""),
        it.get("source_check", ""),
        note,
    ]


def build_summary(all_items, all_csv_rows, followups_total):
    by_region = collections.Counter(i["origin_region"] for i in all_items)
    by_cat = collections.Counter(i["category"] for i in all_items)
    by_real = collections.Counter(i["reality_type"] for i in all_items)
    by_wave = collections.Counter(row[1] for row in all_csv_rows)
    by_check = collections.Counter(i.get("source_check", "") for i in all_items)
    by_viewer_era = collections.Counter()
    bldg_counts = collections.Counter()
    urls = set()
    for i in all_items:
        for e in compute_viewer_eras(i):
            by_viewer_era[str(e)] += 1
        for b in i.get("target_building_ids") or []:
            bldg_counts[b] += 1
        if i.get("source_url"):
            urls.add(i["source_url"].strip())
    wave_order = [f"{n}차" for n in range(1, 15)]
    return {
        "totalItems": len(all_items),
        "byOriginRegion": {k: by_region[k] for k in ("KR", "JP", "EN")},
        "byCategory": {k: by_cat[k] for k in ("real_figure", "historical_story", "newspaper_article", "literature_essay", "media_visual_audio")},
        "byRealityType": {k: by_real[k] for k in ("real", "nonfiction_essay", "fiction")},
        "byWave": {w: by_wave[w] for w in wave_order if by_wave[w]},
        "byViewerEra": {str(e): by_viewer_era[str(e)] for e in range(8)},
        "uniqueSourceUrls": len(urls),
        "uniqueTargetBuildings": len(bldg_counts),
        "bySourceCheck": dict(by_check),
        "unverifiedFollowupCount_wave10_12": followups_total,
    }, bldg_counts


def format_eras_md(eids):
    if not eids:
        return "없음"
    return ", ".join(f"{e}기" for e in eids)


def format_buildings_md(bids):
    if not bids:
        return "없음"
    return ", ".join(f"`{b}`" for b in bids)


def format_media_md(rel_media):
    if not rel_media:
        return "외부 열람·서지"
    parts = [p.strip() for p in rel_media.split(";") if p.strip()]
    return "; ".join(f"[`{os.path.basename(p)}`](./{p})" for p in parts)


def build_wave_table_md(items, start_no, track_labels=None):
    lines = [
        "| No | 권역 | ID (안내·보고서) | 세부 분류 | 제목 | 시기 | 시대(8기) | 정합 건물 | 로컬 도판 | 출처 | 원문 확인 |",
        "|---:|---|---|---|---|---|---|---|---|---|---|",
    ]
    for offset, it in enumerate(items):
        no = number_at(start_no + offset)
        rid = it["record_id"]
        card = it.get("relative_card_path", "")
        id_cell = f"[`{rid}`](./{card})" if card else f"`{rid}`"
        if track_labels and it.get("track") in track_labels:
            sub = track_labels[it["track"]]
        elif it.get("group"):
            sub = it["group"]
        else:
            sub = SOURCE_TIER_KO.get(it.get("source_tier", ""), CATEGORY_KO.get(it["category"], ""))
        media_cell = format_media_md(it.get("relative_media_path", ""))
        inst = md_escape(it.get("source_institution", ""))
        url = it.get("source_url", "")
        src_cell = f"[{inst}]({url})" if url else inst
        lines.append(
            f"| {no} | {it['origin_region']} | {id_cell} | {md_escape(sub)} | {md_escape(it['title'])} | "
            f"{md_escape(it.get('date_or_period', ''))} | {format_eras_md(it.get('era_ids', []))} | "
            f"{format_buildings_md(it.get('target_building_ids', []))} | {media_cell} | {src_cell} | "
            f"{md_escape(it.get('source_check', ''))} |"
        )
    return "\n".join(lines)


def main():
    buildings = json.load(open(BUILDINGS_JSON, encoding="utf-8"))
    bmap = {b["id"]: b for b in buildings}

    # 1. 기존 1~9차 기준본 252건 로드 (멱등 보장)
    mc = json.load(open(MANIFEST_COMBINED, encoding="utf-8"))
    base_items = mc["items"][:252]
    if len(base_items) != 252 or base_items[0]["record_id"] != "fig_king_jeongjo" or base_items[251]["record_id"] != "en_west_kornegay_2019_daegu_hospital":
        raise SystemExit("기존 1~9차 252건 기준본 무결성 검증 실패 — v1.9.0 기준본을 먼저 확인하세요.")

    with open(CATALOG_CSV, encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        csv_header = next(r)
        base_csv_rows = list(r)[:252]
    if len(base_csv_rows) != 252 or base_csv_rows[0][10] != "fig_king_jeongjo" or base_csv_rows[251][10] != "en_west_kornegay_2019_daegu_hospital":
        raise SystemExit("기존 콘텐츠_전체목록.csv 1~252행 검증 실패")

    # 2. 10~12차 패키지 로드 및 정규화
    boger_doc = json.load(open(BOGER_MANIFEST, encoding="utf-8"))
    supp1_doc = json.load(open(SUPP1_MANIFEST, encoding="utf-8"))
    supp2_doc = json.load(open(SUPP2_MANIFEST, encoding="utf-8"))

    supp3_doc = json.load(open(SUPP3_MANIFEST, encoding="utf-8"))

    merged_plate_meta = {}
    merged_plate_meta.update(supp1_doc.get("plateFiles", {}))
    merged_plate_meta.update(supp2_doc.get("plateFiles", {}))
    merged_plate_meta.update(supp3_doc.get("plateFiles", {}))

    boger_items = [normalize_boger_item(it, bmap) for it in boger_doc["items"]]
    supp1_items = [
        normalize_supp_item(it, "11차", SUPP1_CARD_BY_TRACK, SUPP1_PLATE_MAP, merged_plate_meta, bmap)
        for it in supp1_doc["items"]
    ]
    supp2_items = [
        normalize_supp_item(it, "12차", SUPP2_CARD_BY_TRACK, SUPP2_PLATE_MAP, merged_plate_meta, bmap)
        for it in supp2_doc["items"]
    ]

    supp3_items = [
        normalize_supp_item(it, "13차", {}, {}, merged_plate_meta, bmap)
        for it in supp3_doc["items"]
    ]

    # 14차는 글과 건물 연결을 1건씩 읽고 정한 것이어서 빈 위치 칸을 채우지 않는다
    supp4_doc = json.load(open(SUPP4_MANIFEST, encoding="utf-8"))
    supp4_items = [{**it, "resolved_anchors": resolve_anchors(it.get("target_building_ids") or [], bmap)} for it in supp4_doc["items"]]
    supp4_read = sum(1 for it in supp4_items if it["source_check"] in ("있음(직접 읽음)", "고침(원문과 달랐음)"))
    supp4_checked = f"14차 {len(supp4_items)}건 가운데 {supp4_read}건은 원문을 열어 확인, {len(supp4_items) - supp4_read}건은 목록이나 일부만 확인"

    supp3_partial = sum(1 for it in supp3_items if it.get("source_check") != "있음(직접 읽음)")
    supp3_checked = f"13차 {len(supp3_items)}건 가운데 {len(supp3_items) - supp3_partial}건은 원문을 열어 확인, {supp3_partial}건은 공개된 문장 일부만 확인" if supp3_partial else f"13차 {len(supp3_items)}건은 원문을 열어 확인"

    all_items = base_items + boger_items + supp1_items + supp2_items + supp3_items + supp4_items

    # 3. 전수 중복·URL·건물 무결성 검증
    seen_ids = set()
    seen_urls = set()
    for idx, it in enumerate(all_items, 1):
        rid = it["record_id"]
        if rid in seen_ids:
            raise SystemExit(f"중복 record_id 발견 ({idx}번): {rid}")
        seen_ids.add(rid)
        url = (it.get("source_url") or "").strip()
        if not url:
            raise SystemExit(f"source_url 누락 ({idx}번): {rid}")
        if url in seen_urls:
            raise SystemExit(f"중복 source_url 발견 ({idx}번 {rid}): {url}")
        seen_urls.add(url)
        for bid in it.get("target_building_ids") or []:
            if bid not in bmap:
                raise SystemExit(f"없는 건물 ID ({rid}): {bid}")

    followups_boger = boger_doc.get("unverifiedFollowup", [])
    followups_supp1 = supp1_doc.get("unverifiedFollowup", [])
    followups_supp2 = supp2_doc.get("unverifiedFollowup", [])
    followups_total = len(followups_boger) + len(followups_supp1) + len(followups_supp2)

    all_csv_rows = list(base_csv_rows)
    for offset, it in enumerate(boger_items):
        all_csv_rows.append(item_to_csv_row(253 + offset, it, bmap, sub_type_override="1차 사료(보저 중령)"))
    for offset, it in enumerate(supp1_items):
        all_csv_rows.append(item_to_csv_row(253 + len(boger_items) + offset, it, bmap))
    for offset, it in enumerate(supp2_items):
        all_csv_rows.append(item_to_csv_row(253 + len(boger_items) + len(supp1_items) + offset, it, bmap))
    for offset, it in enumerate(supp3_items):
        all_csv_rows.append(item_to_csv_row(253 + len(boger_items) + len(supp1_items) + len(supp2_items) + offset, it, bmap))
    for offset, it in enumerate(supp4_items):
        all_csv_rows.append(item_to_csv_row(len(all_items) - len(supp4_items) + 1 + offset, it, bmap))

    summary, bldg_counts = build_summary(all_items, all_csv_rows, followups_total)

    # 4. contents/manifest_combined.json 저장
    new_sources = dict(mc.get("sources") or {})
    new_sources.update({
        "wave10_boger_1909_1910": "boger_1909_1910/manifest.json",
        "wave11_supplement_20261221": "supplement_20261221/manifest.json",
        "wave12_supplement_20261221_p2": "supplement_20261221_p2/manifest.json",
        "wave13_supplement_20261223": "supplement_20261223/manifest.json",
        "wave14_supplement_20261228": "supplement_20261228/manifest.json",
    })
    out_manifest = {
        "archiveTitle": mc.get("archiveTitle", "대한의원 · 연건동 장소 콘텐츠 통합 아카이브"),
        "collectionVersion": COLLECTION_VERSION,
        "archiveEditionReference": mc.get("archiveEditionReference", "DAU-3D-v1.0.53"),
        "originLonLat": mc.get("originLonLat", [126.998964, 37.578438]),
        "createdAt": mc.get("createdAt", "2026-12-10"),
        "updatedAt": UPDATED_AT,
        "verificationStatus": f"1~12차 532건 전수 교차검증 완료, {supp3_checked}, {supp4_checked} (1~9차 252건 원문 직접 대조 + 10차 보저 23건 카본 3기 재검증 + 11~12차 257건 독립감사 및 3회 연속 ALL PASS)",
        "summary": summary,
        "sources": new_sources,
        "items": all_items,
    }
    with open(MANIFEST_COMBINED, "w", encoding="utf-8") as f:
        json.dump(out_manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # 5. contents/콘텐츠_전체목록.csv 저장 (1~252행 보존 + 253행부터 추가)
    with open(CATALOG_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(csv_header)
        w.writerows(all_csv_rows)

    # 6. contents/콘텐츠_전체목록.md 갱신 (기존 ## 2 ~ ## 8-2 및 ## 9.1 ~ ## 9.7 원형 보존)
    old_md = open(CATALOG_MD, encoding="utf-8").read()
    m_sec2 = re.search(r"(?m)^## 2\. 국내 콘텐츠 전체 목록", old_md)
    m_sec83 = re.search(r"(?m)^## 8-3\.", old_md)
    m_sec9 = re.search(r"(?m)^## 9\. 미수록 별도 관리 항목", old_md)
    m_sec98 = re.search(r"(?m)^### 9\.8\b", old_md)
    if not m_sec2 or not m_sec9:
        raise SystemExit("콘텐츠_전체목록.md에서 ## 2 또는 ## 9 경계를 찾지 못했습니다.")

    mid_end = m_sec83.start() if m_sec83 else m_sec9.start()
    sec2_to_82 = old_md[m_sec2.start():mid_end].rstrip()
    sec9_end = m_sec98.start() if m_sec98 else len(old_md)
    sec9_1_to_9_7 = old_md[m_sec9.start():sec9_end].rstrip()

    # 유형×권역 교차 집계
    cross = collections.Counter()
    for it in all_items:
        cat_key = it["category"]
        if cat_key == "literature_essay":
            cat_key = "literature_fiction" if it["reality_type"] == "fiction" else "literature_nonfiction"
        cross[(cat_key, it["origin_region"])] += 1

    # 상위 15개 건물 집계
    top_bldgs = bldg_counts.most_common(15)
    era_labels_8 = [
        ("0", "0기", "조선 — 함춘원·경모궁, ~1906"),
        ("1", "1기", "1908 — 대한의원 창건, 1907~1909"),
        ("2", "2기", "1910~1923 — 조선총독부의원 확장"),
        ("3", "3기", "1924~1945 — 경성제대 의학부·부속의원"),
        ("4", "4기", "1946~1967 — 서울대 의대 부속병원"),
        ("5", "5기", "1968~1977 — 새 본관 공사기"),
        ("6", "6기", "1978~2001 — 서울대병원 현대화"),
        ("7", "7기", "2002~현재 — 현재 캠퍼스"),
    ]

    check_counts = summary["bySourceCheck"]
    check_rows_md = "\n".join(
        f"| {k} | {v}건 |" for k, v in sorted(check_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    )
    bldg_rows_md = "\n".join(
        f"| {rank} | `{bid}` | {bmap[bid]['name']} | {cnt}건 | `{bmap[bid]['center']}` |"
        for rank, (bid, cnt) in enumerate(top_bldgs, 1)
    )
    era_rows_md = "\n".join(
        f"| {elabel} | {edesc} | {summary['byViewerEra'][ekey]}건 |"
        for ekey, elabel, edesc in era_labels_8
    )

    kr_tot = summary["byOriginRegion"]["KR"]
    jp_tot = summary["byOriginRegion"]["JP"]
    en_tot = summary["byOriginRegion"]["EN"]

    header_md = f"""# 대한의원 · 연건동 조사 콘텐츠 전체 목록 (2026-12-10 ~ {UPDATED_AT})

2026-12-10부터 {UPDATED_AT}까지 대한의원 및 연건동 일대 3D 지형복원·지도 정합용으로 조사·검증한 콘텐츠 **확정 {len(all_items)}건**(국내 {kr_tot}건 + 일본·해외 {jp_tot}건 + 영어권 {en_tot}건)과 별도 분리·참고 항목(1~9차 분리군 + 10~12차 미열람·추후확인 분리 {followups_total}건)을 한곳에 모은 통합 목록입니다.

- **통합 JSON**: [`manifest_combined.json`](./manifest_combined.json) (`collectionVersion {COLLECTION_VERSION}`, 갱신일 `{UPDATED_AT}`, 고유 URL {summary['uniqueSourceUrls']}/{len(all_items)}, 연계 3D 건물 {summary['uniqueTargetBuildings']}개 동)
- **표 계산·필터용 CSV**: [`콘텐츠_전체목록.csv`](./콘텐츠_전체목록.csv) (UTF-8 BOM, {len(all_items)}행 전체 수록; 다중 로컬 파일 경로는 `relative_media_path`에 `; `로 구분)
- **뷰어 연동**: [`scripts/build_contents_data.py`](../scripts/build_contents_data.py)가 이 통합 목록을 읽어 [`viewer/data/contents.json`](../viewer/data/contents.json)과 `viewer/assets/contents/` 도판·원문 텍스트를 생성합니다.
- **하위 색인**: [국내 아카이브 안내](./README.md) · [국내 다각도 미디어(41건)](./media/README.md) · [일본 아카이브 안내](./japan/README.md) · [일본 스토리텔링 18선](./japan/storytelling_discoveries.md) · [일본 문화콘텐츠 5차(22건)](./japan/cultural_content_wave5.md) · [다각도 시각·기념사진 6차(50건)](./multi_angle_wave6.md) · [졸업생·진로·비독립운동 7차(22건)](./graduates_non_independence_wave7.md) · [순수 영어권 아카이브 8~9차(29건 · 원문 파일 24개)](./english/README.md) · [10차 보저 중령(23건 · 도판 11장)](./boger_1909_1910/보저중령_자료목록.md) · [11차 1차 보완조사(139건 · 도판 15장)](./supplement_20261221/대한의원_보완조사_종합보고서.md) · [12차 2차 보완조사(118건 · 도판 17장)](./supplement_20261221_p2/대한의원_2차보완조사_종합보고서.md)

## 1. 조사 경과 및 유형별 총괄

### 1.1 수집 차수별 현황 (1~14차)
| 차수 | 조사 일시 | 권역·범위 | 확정 건수 | 비고 |
|---|---|---|---:|---|
| 1차 | 2026-12-10 16:45 | 국내 기본 4분야 | 56건 | 실재인물 14 · 역사 이야기 14 · 신문기사 14 · 문학·수필·가상 14 |
| 2차 | 2026-12-10 17:10 | 일본 기본 4분야 | 40건 | 실재인물 10 · 역사 이야기 10 · 신문·관보 10 · 문학·수필·가상 10 |
| 3차 | 2026-12-10 19:00 | 일본 미발굴 스토리텔링 확장 | 15건 | 역사 실화 2 · 신문기사 4 · 소설 2 · 입원기·수필·기행 7 · 18선 큐레이션 별도 정리 |
| 4차 | 2026-12-11 05:55 | 일본 비텍스트·시각·음원·영상 | 15건 | 고해상도 로컬 실물 이미지 13장 + 육성 음원 1건 + 뉴스영화 1건 |
| 5차 | 2026-12-11 06:58 | 일본 미공개 문화콘텐츠 확장 | 22건 | 일본 박물관 엽서·전시초상 6 · NDL 영화목록·평면도·교가악보·흉상 4 · 문학·신문 6 · 의약·방역·정신병동 6 |
| 6차 | 2026-12-11 10:25 | 국내·일본 다각도 시각·기념사진 | 50건 | 국내 신설 `media/` 41건 + 일본·해외 `japan/media/` 9건 (오픈라이선스 12개 파일 로컬 저장) |
| 7차 | 2026-12-11 15:50 | 졸업생 명단·진로 및 일본 기록 비독립운동 활동 | 22건 | 일본·해외 `JP` 17건(NDL PDM 원판 3건·4파일 + J-STAGE 14건) + 국내 `KR` 5건 |
| 8차 | 2026-12-17 09:42 | 순수 영어권(17건) + 기관 기록 교체·이관(JP 1 · KR 2) | 20건 | 서구인 1차 문헌 11건(`english/primary_texts/`) + 학자 연구 2건 + 미국 대학 아카이브 4건 + 기관 기록 교체 3건 |
| 9차 | 2026-12-17 14:30 | 순수 영어권 원문 추가 편입(미네소타 프로젝트·RASKB) | 12건 | UMN 보고서·구술사 7건 + RASKB 원문 5건(`english/primary_texts/13_~24_`) + 기존 3행 다중 파일 병합 |
| 10차 | 2026-12-21 07:52 | 주일 영국대사관 육군무관 보저 중령(1909~1910) 1차 자료군 | 23건 | JACAR 11건(원본 PDF 4건·도판 8장) + 영국 관보·TNA·BL 6건 + 동시대 영자지 6건(원본 4건·1:1 크롭 3장) / 미열람 분리 4건 |
| 11차 | 2026-12-21 12:51 | 1차 보완조사(영국·미국·일본 누락 1차 자료 + 지석영·한국인 의료진) | 139건 | `uk_us` 38 · `jp_jacar` 52 · `ji_seokyeong` 20 · `korean_staff` 29 (1:1 판독 도판 15장 · 독립감사 후 3회 연속 ALL PASS) / 미확인 분리 29건 |
| 12차 | 2026-12-21 14:23 | 2차 보완조사(촉탁 법제·불령선인 판결문·영업면허·공공사회 역할) | 118건 | `p2_shokutaku` 17 · `p2_futei` 18 · `p2_business` 46 · `p2_press_social` 37 (1:1 판독 도판 17장 · 독립감사 후 3회 연속 ALL PASS) / 미확인 분리 25건 |
| 13차 | 2026-12-23 | 주제 연구 보고서 근거 보충 | {len(supp3_items)}건 | 보고서를 쓰며 새로 확인한 자료(순종실록·동시대 영자지·소속 대학 기록) |
| 14차 | 2026-12-28 | 해외자료 추가확보 | {len(supp4_items)}건 | 일본·영어권 사이트에서 모아 원문과 견준 자료(도면과 지도는 넣지 않음)와 국립중앙도서관의 신문 사진·기사 9건, 병원·학교·인물의 옛 사진 79건(2026-12-29) |
| **합계** | **2026-12-10 ~ 12-28** | **국내 {kr_tot} + 일본·해외 {jp_tot} + 영어권 {en_tot}** | **{len(all_items)}건** | **고유 URL {summary['uniqueSourceUrls']}/{len(all_items)} · 10~12차 미열람·미확인 분리 {followups_total}건 별도 관리** |

### 1.2 국내·일본·영어권 유형별 교차표
| 유형 구분 | 국내 (KR) | 일본·해외 (JP) | 영어권 (EN) | 합계 |
|---|---:|---:|---:|---:|
| 실재인물 (`real_figure`) | {cross[('real_figure','KR')]}건 | {cross[('real_figure','JP')]}건 | {cross[('real_figure','EN')]}건 | {summary['byCategory']['real_figure']}건 |
| 역사 이야기·사건 (`historical_story`) | {cross[('historical_story','KR')]}건 | {cross[('historical_story','JP')]}건 | {cross[('historical_story','EN')]}건 | {summary['byCategory']['historical_story']}건 |
| 신문·관보 기사 (`newspaper_article`) | {cross[('newspaper_article','KR')]}건 | {cross[('newspaper_article','JP')]}건 | {cross[('newspaper_article','EN')]}건 | {summary['byCategory']['newspaper_article']}건 |
| 문학·수필 비허구 산문 (`literature_essay` / `nonfiction_essay`) | {cross[('literature_nonfiction','KR')]}건 | {cross[('literature_nonfiction','JP')]}건 | {cross[('literature_nonfiction','EN')]}건 | {cross[('literature_nonfiction','KR')] + cross[('literature_nonfiction','JP')] + cross[('literature_nonfiction','EN')]}건 |
| 문학·영상 가상·허구 (`literature_essay` / `fiction`) | {cross[('literature_fiction','KR')]}건 | {cross[('literature_fiction','JP')]}건 | {cross[('literature_fiction','EN')]}건 | {cross[('literature_fiction','KR')] + cross[('literature_fiction','JP')] + cross[('literature_fiction','EN')]}건 |
| 비텍스트·시각·음원·영상 (`media_visual_audio`) | {cross[('media_visual_audio','KR')]}건 | {cross[('media_visual_audio','JP')]}건 | {cross[('media_visual_audio','EN')]}건 | {summary['byCategory']['media_visual_audio']}건 |
| **합계** | **{kr_tot}건** | **{jp_tot}건** | **{en_tot}건** | **{len(all_items)}건** |

### 1.3 뷰어 8시대 기준 연결 분포 (복수 시대 포함)
| 시대 | 시기 구분 (3D 뷰어 8시대 기준) | 연결 건수 |
|---|---|---:|
{era_rows_md}

> 1~9차 252건의 `manifest_combined.json` 원본 `era_ids`는 기존 6시대 체계를 보존하고 `scripts/build_contents_data.py`가 뷰어 8시대로 변환하며, 10차부터의 {len(all_items) - 252}건은 `era_scheme: "viewer8"`로 뷰어 8시대 번호(`0~7`)를 직접 사용합니다.

### 1.4 주요 지도 정합 거점 건물 (총 {summary['uniqueTargetBuildings']}개 동 중 상위 15개 동)
| 순위 | 건물 ID | 건물명 | 연결 건수 | 평면 중심 XZ (m) |
|---:|---|---|---:|---|
{bldg_rows_md}

### 1.5 원문 확인 현황 ({len(all_items)}건 전체)
| 원문 확인 상태 | 건수 |
|---|---:|
{check_rows_md}
| **합계** | **{len(all_items)}건** |

- 1~9차 252건의 2026-12-17 직접 대조 상세 근거: [`verify_results/reverify_20261217/direct_check_246.md`](./verify_results/reverify_20261217/direct_check_246.md)
- 10차 보저 중령 23건: `Gemini Carbon (High)` 3기 독립 재검증·수정 완료 ([`boger_1909_1910/보저중령_자료목록.md`](./boger_1909_1910/보저중령_자료목록.md))
- 11차 1차 보완조사 139건: 독립 감사(`w5_auditor`, 1:1 도판 48매·URL 28건·해시 271/271) 결함 8건 보완 후 `verify_data.py` 3회 연속 ALL PASS
- 12차 2차 보완조사 118건: 독립 감사(`independent_audit_p2.md`, 1:1 도판 51매·URL 30건·해시 291개) 결함 9건 보완 후 `verify_data.py` 3회 연속 ALL PASS
- 13차 주제 연구 보고서 근거 보충 {len(supp3_items)}건: 원문 누리집과 스캔 면을 열어 확인(일부만 확인한 자료 {supp3_partial}건)
- 14차 해외자료 추가확보 {len(supp4_items)}건: 원문을 열어 옮긴 글과 견줌(목록이나 일부만 확인한 자료 {len(supp4_items) - supp4_read}건)
"""

    sec83_md = (
        "\n\n## 8-3. 10차 — 주일 영국대사관 육군무관 보저 중령(1909~1910 대한의원 입원·사망) 1차 자료군 (`Wave 10`, 23건 — 2026-12-21)\n\n"
        "1909년 10월 30일~12월 15일 경성 대한의원에 47일간 입원했던 주일 영국대사관 육군무관 리처드 워튼 보저 중령(Major and Brevet Lieutenant-Colonel Richard Wharton Boger, R.A., 1868~1910)의 입원·진료비 정산·1910년 복귀 및 사망·군장 관련 1차 공문서·관보·동시대 영자신문 확정 23건(핵심 판독 도판 11장)입니다. 상세 해제와 원본 PDF 8건 SHA-256 대장은 [`boger_1909_1910/보저중령_자료목록.md`](./boger_1909_1910/보저중령_자료목록.md)에 수록되어 있습니다.\n\n"
        + build_wave_table_md(boger_items, 253)
    )

    sec84_md = (
        "\n\n## 8-4. 11차 — 1차 보완조사: 영국·미국·일본 누락 1차 자료 및 지석영·한국인 의료진 1910년 이후 검증 (`Wave 11`, 139건 — 2026-12-21)\n\n"
        "기존 275건(1~10차)과 중복 0건인 신규 확정 139건(`uk_us` 38건 · `jp_jacar` 52건 · `ji_seokyeong` 20건 · `korean_staff` 29건, 1:1 판독 도판 15장)입니다. 세부 분석과 팩트체크 전문은 [`supplement_20261221/대한의원_보완조사_종합보고서.md`](./supplement_20261221/대한의원_보완조사_종합보고서.md), [`지석영_무마차원_팩트체크_및_1910이후.md`](./supplement_20261221/지석영_무마차원_팩트체크_및_1910이후.md), [`한국인_의료진_1910이후_명부_및_이규선검증.md`](./supplement_20261221/한국인_의료진_1910이후_명부_및_이규선검증.md)에 수록되어 있습니다.\n\n"
        + build_wave_table_md(supp1_items, 253 + len(boger_items), SUPP1_TRACK_LABEL)
    )

    sec85_md = (
        "\n\n## 8-5. 12차 — 2차 보완조사: 촉탁 법제·불령선인 판결문·영업면허·판임관 및 초기 졸업생 공공사회 역할 (`Wave 12`, 118건 — 2026-12-21)\n\n"
        "기존 414건(1~11차)과 중복 0건인 신규 확정 118건(`p2_shokutaku` 17건 · `p2_futei` 18건 · `p2_business` 46건 · `p2_press_social` 37건, 1:1 판독 도판 17장)입니다. 세부 보고서는 [`supplement_20261221_p2/대한의원_2차보완조사_종합보고서.md`](./supplement_20261221_p2/대한의원_2차보완조사_종합보고서.md) 및 4개 트랙별 보고서에 수록되어 있습니다.\n\n"
        + build_wave_table_md(supp2_items, 253 + len(boger_items) + len(supp1_items), SUPP2_TRACK_LABEL)
    )

    sec86_md = (
        f"\n\n## 8-6. 13차 — 주제 연구 보고서 근거 보충 (`Wave 13`, {len(supp3_items)}건 — 2026-12-23부터)\n\n"
        "주제 연구 보고서를 쓰면서 새로 확인해 근거로 쓴 자료입니다. 원본 목록은 [`supplement_20261223/manifest.json`](./supplement_20261223/manifest.json)입니다.\n\n"
        + build_wave_table_md(supp3_items, 253 + len(boger_items) + len(supp1_items) + len(supp2_items), SUPP3_TRACK_LABEL)
    )

    sec87_md = (
        f"\n\n## 8-7. 14차 — 해외자료 추가확보 (`Wave 14`, {len(supp4_items)}건 — 2026-12-28)\n\n"
        "일본과 영어권 사이트에서 모아 원문과 견준 자료와, 2026-12-29에 더한 국립중앙도서관의 신문 사진·기사 9건과 병원·학교·인물의 옛 사진 79건입니다. 원본 목록은 [`supplement_20261228/manifest.json`](./supplement_20261228/manifest.json)입니다.\n\n"
        + build_wave_table_md(supp4_items, len(all_items) - len(supp4_items) + 1)
    )

    sec98_md = f"""

### 9.8 Wave 10~12 미열람·추후확인 분리 항목 (58건) 및 기타 최근 수집 산출물 안내
- **10차 보저 중령 미열람·추후확인 분리 ({len(followups_boger)}건)**: 영국 TNA FO 262·371·566 원문 철, 《The Seoul Press》 1909년 원본 지면, 1909 병상일지·1910 GRO 해외사망등록부, 조시가야 영원 묘비 현장 사진 — 상세는 [`boger_1909_1910/보저중령_자료목록.md`](./boger_1909_1910/보저중령_자료목록.md) 7절 참조.
- **11차 1차 보완조사 미확인 분리 ({len(followups_supp1)}건)**: `uk_us` 8건 · `jp_jacar` 8건 · `ji_seokyeong` 5건 · `korean_staff` 8건 — 상세는 [`supplement_20261221/manifest.json`](./supplement_20261221/manifest.json) `unverifiedFollowup` 및 각 세부 보고서 참조.
- **12차 2차 보완조사 미확인 분리 ({len(followups_supp2)}건)**: `p2_shokutaku` 3건 · `p2_futei` 7건 · `p2_business` 7건 · `p2_press_social` 8건 — 상세는 [`supplement_20261221_p2/manifest.json`](./supplement_20261221_p2/manifest.json) `unverifiedFollowup` 및 각 세부 보고서 참조.
- **파생 실물 표기·인장·현판 카탈로그 (뷰어 「표기·인장」 탭 반영)**: 2026-12-19 구축한 `out/daehan_text_layer/`(실물 이미지 표기 79건 + 분리 텍스트 25건 = 104건, 웹 패키징 이미지 158장)는 `scripts/build_inscriptions_data.py`를 통해 `viewer/data/inscriptions.json`과 `viewer/assets/inscriptions/`로 빌드되어 뷰어의 「표기·인장」 탭과 건물 상세에 통합 반영되어 있습니다.
- **외부 원도 추가분 (지도 레이어 반영 완료)**: 2026-12-21 스테이징 3회 검증 후 확정한 `sources/external_maps/manifest.json` 4건(1937 경성 1:10,000 2도엽 + 1908 장서각 `RD04548` 창경궁급비원평면도 PDF·정립본)은 이미 1·3기 배경지도 레이어(`1908_changgyeong`, `1908_blueprint`, `1937_topo`) 및 [`배경지도_실측사양표.md`](../배경지도_실측사양표.md)에 등재되어 있습니다.
"""

    full_md = header_md.rstrip() + "\n\n" + sec2_to_82 + sec83_md + sec84_md + sec85_md + sec86_md + sec87_md + "\n\n" + sec9_1_to_9_7 + sec98_md
    with open(CATALOG_MD, "w", encoding="utf-8") as f:
        f.write(full_md)

    # 7. contents/README.md 갱신 (1~6절 보존 + 상단 요약 및 7~9절 추가)
    old_readme = open(README_MD, encoding="utf-8").read()
    m_sec1 = re.search(r"(?m)^## 1\. 국내 아카이브 수집 현황 요약", old_readme)
    m_sec7 = re.search(r"(?m)^## 7\.", old_readme)
    if not m_sec1:
        raise SystemExit("contents/README.md에서 ## 1 경계를 찾지 못했습니다.")
    readme_body_end = m_sec7.start() if m_sec7 else len(old_readme)
    readme_1_to_6 = old_readme[m_sec1.start():readme_body_end].rstrip()
    readme_1_to_6 = readme_1_to_6.replace("육안 판독 기록", "원문 대조 기록")
    readme_1_to_6 = re.sub(
        r"- \*\*국내·일본·영어권 통합 전체 목록 및 지도 정합 JSON\*\*:.*",
        f"- **국내·일본·영어권 통합 전체 목록 및 지도 정합 JSON**: [`콘텐츠_전체목록.md`](./콘텐츠_전체목록.md) · [`콘텐츠_전체목록.csv`](./콘텐츠_전체목록.csv) · [`manifest_combined.json`](./manifest_combined.json) (**총 {len(all_items)}건** = 국내 {kr_tot}건 + 일본·해외 {jp_tot}건 + 영어권 {en_tot}건 / 고유 URL {summary['uniqueSourceUrls']}건 / 연계 3D 건물 **{summary['uniqueTargetBuildings']}개 동**)",
        readme_1_to_6,
    )

    # 5절 내부 구 통합 요약 한 줄을 1~9차 기준 표기로 명확히 유지하면서 상단과 7~10절을 지금 건수로 갱신
    readme_head = f"""# 대한의원 · 연건동 장소 콘텐츠 아카이브 (`contents/`)

대한의원(사적 제248호) 및 연건동 일대(옛 함춘원·경모궁지·대한의원·조선총독부의원·경성제국대학 의학부·현 서울대학교병원 캠퍼스)와 관련된 실재 인물, 역사 이야기·사건, 근현대 신문·관보·공문서, 문학·수필·가상 콘텐츠, 다각도 시각·기념사진 미디어를 1차·공신력 출처 기준으로 수집해 지도 정합(3D 뷰어 통합 검색·시대별 스토리 레이어)에 연결한 폴더입니다.

- **전체 통합 목록 바로가기 (확정 {len(all_items)}건 = 국내 {kr_tot} + 일본·해외 {jp_tot} + 영어권 {en_tot}, `collectionVersion {COLLECTION_VERSION}`)**: [`콘텐츠_전체목록.md`](./콘텐츠_전체목록.md) · [`콘텐츠_전체목록.csv`](./콘텐츠_전체목록.csv) · [`manifest_combined.json`](./manifest_combined.json)
- **통합 빌드 및 뷰어 연동 스크립트**: [`scripts/consolidate_contents_catalog.py`](../scripts/consolidate_contents_catalog.py)(1~14차 통합 목록 생성) → [`scripts/build_contents_data.py`](../scripts/build_contents_data.py)([`viewer/data/contents.json`](../viewer/data/contents.json) 및 `viewer/assets/contents/` 생성)
- **원문 확인 현황 ({len(all_items)}건 전체)**: 1~9차 252건 2026-12-17 원문 직접 대조 + 10차 보저 중령 23건 카본 3기 재검증 + 11~12차 257건 독립감사 및 `verify_data.py` 3회 연속 ALL PASS + {supp3_checked}.
- **다중 파일 경로 표기 규칙 (`relative_media_path`)**: 한 행에 여러 펼침면 이미지·판독 도판·텍스트가 함께 붙을 때는 `relative_media_path` 칸에 각 상대 경로를 `; `(세미콜론+공백)로 이어 적습니다.
- **하위 큐레이션·조사 패키지**: [다각도 시각·기념사진 6차(50건)](./multi_angle_wave6.md) · [졸업생·진로 7차(22건)](./graduates_non_independence_wave7.md) · [순수 영어권 8~9차(29건)](./english/README.md) · [10차 보저 중령(23건)](./boger_1909_1910/보저중령_자료목록.md) · [11차 1차 보완조사(139건)](./supplement_20261221/대한의원_보완조사_종합보고서.md) · [12차 2차 보완조사(118건)](./supplement_20261221_p2/대한의원_2차보완조사_종합보고서.md)
"""

    readme_7_to_9 = f"""

## 7. 10차 — 주일 영국대사관 육군무관 보저 중령(1909~1910) 1차 자료군 (`contents/boger_1909_1910/`, 확정 23건 · 도판 11장)
- **목록·데이터**: [`boger_1909_1910/보저중령_자료목록.md`](./boger_1909_1910/보저중령_자료목록.md), [`boger_1909_1910/보저중령_자료목록.csv`](./boger_1909_1910/보저중령_자료목록.csv), [`boger_1909_1910/manifest.json`](./boger_1909_1910/manifest.json)
- **구성**: JACAR 일본 공문서 11건(원본 PDF 4건·도판 8장) + 영국 관보·TNA·BL 6건 + 동시대 영자지 6건(원본 4건·1:1 크롭 3장) / 미열람 분리 4건. 원본 PDF·전체 스캔 8건은 `sources/boger_1909_1910/`에 보관.

## 8. 11차 — 1차 보완조사: 영국·미국·일본 누락 1차 자료 및 지석영·한국인 의료진 1910년 이후 검증 (`contents/supplement_20261221/`, 확정 139건 · 도판 15장)
- **종합 보고서·목록**: [`supplement_20261221/대한의원_보완조사_종합보고서.md`](./supplement_20261221/대한의원_보완조사_종합보고서.md), [`supplement_20261221/대한의원_보완조사_목록.csv`](./supplement_20261221/대한의원_보완조사_목록.csv), [`supplement_20261221/manifest.json`](./supplement_20261221/manifest.json)
- **세부 보고서**: [`지석영_무마차원_팩트체크_및_1910이후.md`](./supplement_20261221/지석영_무마차원_팩트체크_및_1910이후.md), [`한국인_의료진_1910이후_명부_및_이규선검증.md`](./supplement_20261221/한국인_의료진_1910이후_명부_및_이규선검증.md)
- **구성**: `uk_us` 38건(이용요금표·카사티·영미 의학저널 9종) + `jp_jacar` 52건(JACAR·NDL·수가규정·법령) + `ji_seokyeong` 20건 + `korean_staff` 29건 / 미확인 분리 29건.

## 9. 12차 — 2차 보완조사: 촉탁 법제·불령선인 판결문·영업면허·판임관 및 초기 졸업생 공공사회 역할 (`contents/supplement_20261221_p2/`, 확정 118건 · 도판 17장)
- **종합 보고서·목록**: [`supplement_20261221_p2/대한의원_2차보완조사_종합보고서.md`](./supplement_20261221_p2/대한의원_2차보완조사_종합보고서.md), [`supplement_20261221_p2/대한의원_2차보완조사_목록.csv`](./supplement_20261221_p2/대한의원_2차보완조사_목록.csv), [`supplement_20261221_p2/manifest.json`](./supplement_20261221_p2/manifest.json)
- **세부 보고서**: [`촉탁_법제_및_지석영_사무촉탁_분석.md`](./supplement_20261221_p2/촉탁_법제_및_지석영_사무촉탁_분석.md), [`불령선인_판결문_독립운동_역할보고서.md`](./supplement_20261221_p2/불령선인_판결문_독립운동_역할보고서.md), [`영업면허_상업등기_개업활동_보고서.md`](./supplement_20261221_p2/영업면허_상업등기_개업활동_보고서.md), [`판임관_초기졸업생_공공사회_역할보고서.md`](./supplement_20261221_p2/판임관_초기졸업생_공공사회_역할보고서.md)
- **구성**: `p2_shokutaku` 17건 + `p2_futei` 18건 + `p2_business` 46건 + `p2_press_social` 37건 / 미확인 분리 25건.

## 10. 13차 — 주제 연구 보고서 근거 보충 (`contents/supplement_20261223/`, {len(supp3_items)}건)
- **데이터**: [`supplement_20261223/manifest.json`](./supplement_20261223/manifest.json), 도판 `supplement_20261223/plates/`
- **쓰는 법**: 주제 연구 보고서에 이야기·기록에 없는 근거가 필요하면 이 목록 끝에 항목을 더하고 `python3 scripts/consolidate_contents_catalog.py`와 `python3 scripts/build_contents_data.py --source contents`를 차례로 돌립니다.

## 11. 14차 — 해외자료 추가확보 (`contents/supplement_20261228/`, {len(supp4_items)}건)
- **데이터**: [`supplement_20261228/manifest.json`](./supplement_20261228/manifest.json), 그림 `supplement_20261228/images/`
"""

    with open(README_MD, "w", encoding="utf-8") as f:
        f.write(readme_head.rstrip() + "\n\n" + readme_1_to_6 + readme_7_to_9)

    print(json.dumps({
        "collectionVersion": COLLECTION_VERSION,
        "totalItems": len(all_items),
        "byWave": summary["byWave"],
        "byOriginRegion": summary["byOriginRegion"],
        "byViewerEra": summary["byViewerEra"],
        "uniqueSourceUrls": summary["uniqueSourceUrls"],
        "uniqueTargetBuildings": summary["uniqueTargetBuildings"],
        "linkedNewPlates": sum(len(v) for v in SUPP1_PLATE_MAP.values()) + sum(len(v) for v in SUPP2_PLATE_MAP.values()) + sum(1 for it in boger_items for _ in (it.get("relative_media_path", "").split(";") if it.get("relative_media_path") else [])),
        "followups_wave10_12": followups_total,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
