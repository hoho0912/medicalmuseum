#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""주제별 종합 연구 보고서(contents/*.md)를 뷰어용 정적 JSON(viewer/data/reports.json)으로 빌드한다.

목적:
  연구자가 '보저', '지석영', '촉탁', '이규선', '불령선인', '영업면허', '판임관', '카사티' 등을 검색할 때
  파편화된 개별 자료 카드만 나열되지 않고, 1차 사료 종합 요약·팩트체크·비교표·연표·도판 모아보기·
  수록 1차 자료 묶음·미열람 분리 항목을 한 보고서 안에서 바로 읽을 수 있도록 통합한다.

원칙:
  - contents/ 원본 마크다운·JSON은 읽기만 하고 수정하지 않는다.
  - 내부 작업 경로(sources/..., staging/...), 작업자/세션 코드, 로컬 SHA-256 대장, 깨지는 상대 링크를 정제한다.
  - 반복 실행 시 동일한 JSON이 나오는 멱등(idempotent) 빌드를 유지한다.
"""
import collections
import csv
import hashlib
import html
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENTS_DIR = os.path.join(ROOT, "contents")
VIEWER_DIR = os.path.join(ROOT, "viewer")
VIEWER_CONTENTS_JSON = os.path.join(VIEWER_DIR, "data/contents.json")
CATALOG_CSV = os.path.join(CONTENTS_DIR, "콘텐츠_전체목록.csv")
OUT_JSON = os.path.join(VIEWER_DIR, "data/reports.json")

BOGER_MANIFEST = os.path.join(CONTENTS_DIR, "boger_1909_1910/manifest.json")
SUPP1_MANIFEST = os.path.join(CONTENTS_DIR, "supplement_20261221/manifest.json")
SUPP2_MANIFEST = os.path.join(CONTENTS_DIR, "supplement_20261221_p2/manifest.json")

REPORT_SPECS = [
    {
        "id": "report_boger_1909_1910",
        "title": "주일 영국대사관 무관 보저 중령(1909~1910) 대한의원 입원·정산·사망 1차 자료 종합",
        "shortTitle": "보저 중령 대한의원 입원·정산·사망 종합",
        "period": "1909~1910 (1기·2기)",
        "wave": "10차",
        "date": "2026-12-21",
        "mdPath": "contents/boger_1909_1910/보저중령_자료목록.md",
        "summary": "1909년 10월 30일~12월 15일 47일간 경성 대한의원에 입원했던 주일 영국대사관 육군무관 R. W. 보저 중령의 발병 경위, 담당 의료진 11인, 입원료·손탁호텔 식대 등 469원 41전 최종 정산, 1910년 복귀 근무 및 12월 28일 양측성 폐렴 사망까지 1차 공문서·영국 관보·영자신문 23건(도판 11장)과 미열람 4건을 종합 정리한 보고서다.",
        "keywords": "보저 보저중령 Richard Wharton Boger 주일 영국대사관 무관 폐렴 469원 손탁호텔 맥도널드 아카시 기쿠치 키치너 조시가야",
        "matchCard": "boger_1909_1910/보저중령_자료목록.md",
        "unverifiedSource": ("boger", None),
        "dropSections": ["보관 파일 및 SHA-256 대장", "D군 — 미열람·추후 확인 항목"],
    },
    {
        "id": "report_ji_seokyeong",
        "title": "지석영 '무마차원 학생감' 1차 사료 팩트체크 및 1907~1935 행적 보고서",
        "shortTitle": "지석영 학생감 팩트체크 및 1907~1935 행적",
        "period": "1899~1935 (1기·2기·3기)",
        "wave": "11차",
        "date": "2026-12-21",
        "mdPath": "contents/supplement_20261221/지석영_무마차원_팩트체크_및_1910이후.md",
        "summary": "1907~1909년 대한의원관제 칙령 원문 비교와 1899~1911년 관보·실록 인사 연표, 1910년 직원록 1:1 판독을 통해 '불만 무마용 학생감' 서술의 1차 사실과 2차 해석을 가르고, 1911년 3월 28일 조선총독부의원 사무촉탁 해촉과 1912년 재동공립보통학교 학무위원, 1914년 의생면허 제6호, 1935년 별세까지 1차 사료로 재구성한 보고서다.",
        "keywords": "지석영 池錫永 학생감 학감 교관 무마차원 팩트체크 고타케 직원록 사무촉탁 관보 제171호 의생면허 재동보통학교 국문연구소 우두",
        "matchCard": "supplement_20261221/지석영_무마차원_팩트체크_및_1910이후.md",
        "unverifiedSource": ("supp1", {"ji_seokyeong"}),
        "dropSections": [],
    },
    {
        "id": "report_shokutaku",
        "title": "일제 초기 '촉탁(囑託)'의 법적 성격과 지석영 1910~1911년 사무촉탁 전말 분석",
        "shortTitle": "촉탁 법제 및 지석영 사무촉탁 분석",
        "period": "1910~1914 (1기·2기)",
        "wave": "12차",
        "date": "2026-12-21",
        "mdPath": "contents/supplement_20261221_p2/촉탁_법제_및_지석영_사무촉탁_분석.md",
        "summary": "1911년 조선총독부 훈령 제35호와 관보 117면 전수 대조를 통해 정식 관원(관등·봉급)과 비정규 촉탁원(채용·수당·일할정산)의 법적 차이를 밝히고, 1910년 10월 대한의원 개편 직후 구 대한의원 한국인 직원의 신분 전환과 1911년 3월 말 회계연도 경계 동시 해촉 흐름 속 지석영 사무촉탁 해촉의 맥락을 규명한 보고서다.",
        "keywords": "촉탁 囑託 사무촉탁 훈령 제35호 지석영 피병준 의무보조촉탁 월수당 28원 윤태하 강대식 회계연도 해촉 관보 제171호 제263호",
        "matchCard": "supplement_20261221_p2/촉탁_법제_및_지석영_사무촉탁_분석.md",
        "unverifiedSource": ("supp2", {"p2_shokutaku"}),
        "dropSections": [],
    },
    {
        "id": "report_korean_staff",
        "title": "대한의원 한국인 의료진·초기 졸업생 1910년 이후 명부 및 이규선(李圭璿) 검증",
        "shortTitle": "한국인 의료진 1910년 이후 명부 및 이규선 검증",
        "period": "1900~1935 (1기·2기·3기)",
        "wave": "11차",
        "date": "2026-12-21",
        "mdPath": "contents/supplement_20261221/한국인_의료진_1910이후_명부_및_이규선검증.md",
        "summary": "1907~1910년 대한의원 한국인 정규·비정규 직원과 초기 졸업생·간호부/산파의 1910년 이후 진로를 1차 관보·직원록·의적록으로 추적하고, 대한의원 의관 이규선(李圭璿, 醫朝87號)과 한의학자 이규준(李圭濬)의 혼동 원인을 1차 사료 6종 대조로 바로잡은 보고서다.",
        "keywords": "한국인 의료진 이규선 李圭璿 이규준 유세환 최규익 최국현 피병준 박계양 유병필 윤태하 강대식 박자혜 한정혜 일본의적록",
        "matchCard": "supplement_20261221/한국인_의료진_1910이후_명부_및_이규선검증.md",
        "unverifiedSource": ("supp1", {"korean_staff"}),
        "dropSections": [],
    },
    {
        "id": "report_supp1_overview",
        "title": "대한의원 영·미·일 누락 1차 자료 보완조사 종합 (이용요금·카사티·수가규정·영미 의학지)",
        "shortTitle": "영·미·일 누락 1차 자료 보완조사 종합",
        "period": "1904~1928 (0기·1기·2기·3기)",
        "wave": "11차",
        "date": "2026-12-21",
        "mdPath": "contents/supplement_20261221/대한의원_보완조사_종합보고서.md",
        "summary": "영국·미국·일본 1차 아카이브에서 새로 발굴한 1907년 영문 시정연보 대한의원 이용요금표(외국인 2배·약가 50% 가산)와 신축 비계 사진, 1909년 주한 이탈리아 영사 루이지 카사티 입원·별세 외교전보, 1920년 총독부의원 수가규정, 영미 의학지(JAMA·BMJ·Lancet) 보도를 종합 정리한 보고서다.",
        "keywords": "이용요금 시정연보 카사티 Luigi Casati 이탈리아 영사 수가규정 JAMA BMJ Lancet 통감부 통계연보 조선총독부의원 연보 스크랜턴",
        "matchCard": "supplement_20261221/대한의원_보완조사_종합보고서.md",
        "unverifiedSource": ("supp1", {"uk_us", "jp_jacar"}),
        "dropSections": ["수집 현황 총괄", "트랙 간 수치 대조 및 독립 감사·3회 검증 기록"],
    },
    {
        "id": "report_business",
        "title": "대한의원 한국인 의료진·초기 졸업생 영업면허·상업등기·개업·법인 활동 조사",
        "shortTitle": "영업면허·상업등기·개업·법인 활동 조사",
        "period": "1910~1945 (2기·3기)",
        "wave": "12차",
        "date": "2026-12-21",
        "mdPath": "contents/supplement_20261221_p2/영업면허_상업등기_개업활동_보고서.md",
        "summary": "1911년 5월 초기 졸업생 35인 일괄 의술개업면허부터 유세환·피병준·최국현·이규선·박계양·김명식 등 대한의원 출신 한국인 의료진의 개업 의원·약국·동양염직·배화여학교 재단이사 등 상업등기·법인 활동 46건을 1차 관보 원판으로 정리한 보고서다.",
        "keywords": "영업면허 의술개업면허 상업등기 개업 의원 약국 유세환 피병준 최국현 박계양 배화 동양염직 35인 면허반납",
        "matchCard": "supplement_20261221_p2/영업면허_상업등기_개업활동_보고서.md",
        "unverifiedSource": ("supp2", {"p2_business"}),
        "dropSections": ["미확인 분리 항목"],
    },
    {
        "id": "report_press_social",
        "title": "대한의원 미확인 판임관 13인 추적 및 초기 졸업생 공공·사회 역할 종합",
        "shortTitle": "판임관 13인 추적 및 초기 졸업생 공공사회 역할",
        "period": "1907~1947 (1기·2기·3기·4기)",
        "wave": "12차",
        "date": "2026-12-21",
        "mdPath": "contents/supplement_20261221_p2/판임관_초기졸업생_공공사회_역할보고서.md",
        "summary": "1차 조사에서 미확인이던 대한의원 한국인 판임관·비정규 직원 12인과 최장기 유임 조수 윤태하(13인), 1911~1915년 총독부의원 한국인 의원·조수 9인, 간호부 한정혜의 이후 진로와 공공의료·방역·의학단체·교육·언론·해방 직후 역할 37건을 추적한 보고서다.",
        "keywords": "판임관 13인 윤태하 강대식 강만식 오일상 이은즙 군수 지성윤 오카야마 심호섭 해방 한정혜 공공의료 방역 의학단체",
        "matchCard": "supplement_20261221_p2/판임관_초기졸업생_공공사회_역할보고서.md",
        "unverifiedSource": ("supp2", {"p2_press_social"}),
        "dropSections": ["[미확인] 분리 후속 과제"],
    },
    {
        "id": "report_futei",
        "title": "불령선인·치안·판결문·독립운동 자료 속 대한의원 한국인 직원·초기 졸업생 조사",
        "shortTitle": "불령선인·판결문·독립운동 역할 조사",
        "period": "1899~1935 (1기·2기·3기)",
        "wave": "12차",
        "date": "2026-12-21",
        "mdPath": "contents/supplement_20261221_p2/불령선인_판결문_독립운동_역할보고서.md",
        "summary": "JACAR 불령선인·치안 문서, 일제 감시대상 인물카드, 판결문에서 확인된 최규익·나영환·이규선·삼성병원·만주 이주 한인 의사 등의 행적 18건을 정리하고, 1908년 제중원 박자혜와 독립운동가 박자혜 등 동명이인·타 기관 사례를 1차 사료로 분리 검증한 보고서다.",
        "keywords": "불령선인 판결문 독립운동 치안 감시대상 최규익 나영환 만주 한인의사 박자혜 동명이인 JACAR 삼성병원",
        "matchCard": "supplement_20261221_p2/불령선인_판결문_독립운동_역할보고서.md",
        "unverifiedSource": ("supp2", {"p2_futei"}),
        "dropSections": ["`[미확인]` 분리 후속 과제 요약", "[미확인] 분리 후속 과제 요약"],
    },
    {
        "id": "report_english_primary",
        "title": "대한의원·영희전 순수 영어권(서구) 1차 문헌·미네소타 프로젝트·RASKB 조사",
        "shortTitle": "영어권 1차 문헌·미네소타 프로젝트·RASKB",
        "period": "1907~2019 (0기·1기·2기·3기·4기·6기·7기)",
        "wave": "8~9차",
        "date": "2026-12-17",
        "mdPath": "contents/english/README.md",
        "summary": "래드(1908)·스크랜턴(1908)·롱퍼드(1911)·아일랜드(1926)·미네소타 프로젝트 보고서 및 구술사(1955~1999)·영국왕립아시아학회 한국지부(RASKB) 회보 등 순수 서구권 1차 원문 29건(원문 텍스트 24개)을 정리한 보고서다.",
        "keywords": "영어권 서구 1차 문헌 미네소타 프로젝트 UMN RASKB 래드 Ladd 스크랜턴 Scranton 롱퍼드 아일랜드 말로니 골트 Gault",
        "matchWaves": ("8차", "9차"),
        "matchRegion": "EN",
        "unverifiedSource": None,
        "dropSections": ["본 목록에서 제외·분리 및 0건·미확인 처리한 자료군"],
    },
    {
        "id": "report_wave7_graduates",
        "title": "대한의원~일제강점기 조선인 졸업생 명단·진로 및 비독립운동 활동 조사",
        "shortTitle": "조선인 졸업생 명단·진로 및 학술·임상 활동",
        "period": "1911~1945 (2기·3기·4기)",
        "wave": "7차",
        "date": "2026-12-11",
        "mdPath": "contents/graduates_non_independence_wave7.md",
        "summary": "경성의학전문학교·경성제국대학 의학부 조선인 졸업생 명단, 의학박사·조교수 진출, J-STAGE 원문으로 확인한 민병기·이병훈·최의영·최영식·이호벽·강승호 등의 약리·위생·안과·생화학 임상·연구 활동 22건을 정리한 보고서다.",
        "keywords": "졸업생 명단 진로 경성의전 경성제대 의학부 조선인 의사 J-STAGE 민병기 이병훈 최의영 최영식 이호벽 강승호 기창덕",
        "matchWaves": ("7차",),
        "unverifiedSource": None,
        "dropSections": [],
    },
    {
        "id": "report_wave6_multi_angle",
        "title": "대한의원·연건동 다각도 시각·기념사진 및 1908 개원엽서 소장처 종합",
        "shortTitle": "다각도 시각·기념사진 및 개원엽서 소장처 종합",
        "period": "1907~1979 (1기~6기)",
        "wave": "6차",
        "date": "2026-12-11",
        "mdPath": "contents/multi_angle_wave6.md",
        "summary": "국내·일본 박물관·아카이브에서 수집한 대한의원·총독부의원·경성제대·서울대병원 다각도 사진과 1908년 개원·낙성 기념엽서 국내외 소장처 대조, 오인 건물 배제 및 좌우 반전 주의 사항 50건을 종합 정리한 보고서다.",
        "keywords": "다각도 사진 기념사진 개원엽서 1908 엽서 동은의학박물관 한글박물관 의학박물관 유리건판 화각 시점",
        "matchWaves": ("6차",),
        "unverifiedSource": None,
        "dropSections": [],
    },
    {
        "id": "report_wave5_jp_culture",
        "title": "일본 미공개 문화콘텐츠(박물관 엽서·영화목록·평면도·정신병동) 조사",
        "shortTitle": "일본 박물관 엽서·영화·평면도·정신병동 조사",
        "period": "1908~1945 (1기·2기·3기)",
        "wave": "5차",
        "date": "2026-12-11",
        "mdPath": "contents/japan/cultural_content_wave5.md",
        "summary": "일본 박물관 소장 그림엽서·초상, 조선총독부 키네마 영화목록(근위축증 기록영화), NDL 평면도·교가악보·흉상, 가시다 고로 정신병동 창설 기록, 의약·방역 통신 등 일본 미공개 문화콘텐츠 22건을 정리한 보고서다.",
        "keywords": "일본 문화콘텐츠 엽서 키네마 영화목록 근위축증 평면도 교가악보 흉상 정신병동 가시다 고로 방역",
        "matchWaves": ("5차",),
        "unverifiedSource": None,
        "dropSections": [],
    },
    {
        "id": "report_wave3_jp_stories",
        "title": "일본 미발굴 스토리텔링·입원기·소설·기행산문 컬렉션",
        "shortTitle": "일본 미발굴 입원기·소설·기행산문 컬렉션",
        "period": "1908~1945 (1기·2기·3기)",
        "wave": "3차",
        "date": "2026-12-10",
        "mdPath": "contents/japan/storytelling_discoveries.md",
        "summary": "다카하마 교시 소설 『조선』, 마타노 다쿠 『위항유기』(1908.9.26 시찰기), 혼다 요이치 개원식 참관기, 총독부의원 입원기·회춘원 수필·창경원 사자 부검 실화 등 일본 문헌 속 대한의원·연건동 이야기 18선을 주제별로 엮은 보고서다.",
        "keywords": "스토리텔링 입원기 소설 기행산문 다카하마 교시 마타노 다쿠 위항유기 혼다 요이치 회춘원 창경원 사자 코끼리",
        "matchWaves": ("3차",),
        # 1차 발굴 때 먼저 실린 3건. 보고서 본문 표에 함께 있다.
        "extraIds": ["jp_lit_okino_chikyu_wa_kumoru", "jp_lit_higuchi_kazen_nichibei", "jp_lit_ashizu_shinryoroku"],
        "unverifiedSource": None,
        "dropSections": [],
    },
]

# 공개 화면에서 숨길 작업용 메타 줄 패턴
DROP_LINE_RE = re.compile(
    r"^(?:작업 트랙:|-\s*\*\*작업 트랙\*\*:|-\s*\*\*기계 판독 목록|-\s*\*\*표 계산·필터용 목록|-\s*\*\*핵심 판독 도판|-\s*\*\*원본 PDF·전체 지면 스캔|-\s*\*\*기존 (?:아카이브|목록) 대비 위치|>\s*독립 감사 보완 반영본)"
)

INLINE_CLEAN_REPLACEMENTS = [
    ("`Gemini Carbon (High)` 3기 독립 재검증 지적 사항을 전수 반영한 목록입니다.", "독립 재검증을 거쳐 정리한 1차 자료 목록이다."),
    ("검증 대상 진술(직전 세션 `b9ad8ebc`):", "검증 대상 진술(이 조사에 앞서 작성한 초안):"),
    ("직전 세션 서술에는 네 가지 사실 누락·혼동·과장이 포함되었다.", "이 조사에 앞서 작성한 초안의 서술에는 네 가지 사실 누락·혼동·과장이 포함되었다."),
    ("직전 세션 서술", "앞서 작성한 초안의 서술"),
    ("직전 세션(`b9ad8ebc`)의", "이 조사에 앞서 작성한 초안의"),
    ("사용자 질문에 대한 1차 사료 기반 정밀 답변", "핵심 쟁점 1차 사료 기반 종합 판단"),
    ("사용자 질의:", "핵심 쟁점:"),
    ("사용자 질문의", "조사를 시작할 때 물음에 적힌"),
    ("(`p2_futei`)", ""),
    ("(`p2_business`)", ""),
    ("(`contents/english/`)", ""),
    ("(`Wave 5`, 총 22건)", "(총 22건)"),
    ("(`Wave 6`, 총 50건)", "(총 50건)"),
    ("(`Wave 7`, 22건)", "(22건)"),
    ("Wave 5 ", "5차 "),
    ("Wave 6 ", "6차 "),
    ("Wave 7 ", "7차 "),
    ("(`plates/staff_roster_1910_haksaenggam_1to1.png` 1:1 판독)", "(1910년 직원록 1:1 원판 판독)"),
    ("(`plates/ggk_19110329_171_jisy_1to1.png` 1:1 판독)", "(관보 제171호 1:1 원판 판독)"),
    ("(`plates/ggk_19110329_171_p3_jisy_context_1to1.png`)", "(관보 제171호 3면 원판)"),
    ("(`plates/ndl_2951701_f3_kunrei35_p2_1to1.png`)", "(조선총독부 훈령 제35호 원판)"),
    ("(`plates/ggk_19141015_662_p1_kantsucho378_1to1.png`)", "(관보 제662호 1면 원판)"),
    ("(`plates/ggk_19110901_304_p3_kantsucho256_1to1.png`)", "(관보 제304호 3면 원판)"),
    ("(`plates/ndl_784478_f35_staff_table_left_1to1.png`, `f36_staff_table_1to1.png`)", "(시정연보 35~36쪽 원판)"),
    ("(`plates/ggk_19110317_162_p1_kantsucho33_1to1.png`)", "(관보 제162호 1면 원판)"),
    ("(`plates/ndl_2951509_f14_edict319_1to1.png`)", "(일본 관보 호외 원판)"),
    ("(`plates/ggk_19101031_053_p8_hosp_oct1_1to1.png`)", "(관보 제53호 8면 원판)"),
    ("*(P2-4 트랙 1908·1909 직원록 순번 대조 및 1914.2.24 퇴관 원판으로 강만식=강대식 동일계보 확인)*", "(1908·1909 직원록 순번 대조 및 1914.2.24 퇴관 원판으로 강만식=강대식 동일계보 확인)"),
    ("기존 아카이브", "기존 목록"),
    ("로컬 보관", "보관"),
    ("로컬 확보", "확보"),
    ("로컬 원본", "확보 원본"),
    ("로컬 저장", "저장"),
    ("육안 판독", "1:1 원판 판독"),
    ("육안 확인", "원판 확인"),
    ("2026-12-11 조사·3회 연속 검증(`verify_round_1~3.md` ALL PASS)을 거쳐", "2026-12-11 조사를 거쳐"),
    ("`unverified_followup`", "「미열람·추후 확인」"),
    ("본 조사 세션 중", "조사 당시"),
    ("본 세션 중", "조사 당시"),
    ("본 세션에서", "이번 조사에서"),
    ("본 세션 미발견", "이번 조사 미발견"),
    ("세부 조회는 세션 중", "세부 조회는 조사 중"),
    ("세션 인증 제한", "사이트 접속 인증 제한"),
    ("세션 제한", "사이트 접속 제한"),
]

# 조사 과정만 적은 줄(건수 대장·검증 회차·작업 파일 안내)은 보고서 본문에 싣지 않는다.
PROCESS_LINE_RE = re.compile(
    r"^(?:[-*]\s*)?\*\*(?:검증 상태|검증 증적[^*]*|검증|신설 국내 미디어 폴더|산출물 규모|중복 배제|확정 수록 건수|미확인 분리 건수|미확인 분리 항목|"
    r"1:1 원판 직접 판독 도판|원판 1:1 직접 판독 도판|무결성 검증 요약)\*\*\s*:"
    r"|^상세 전문은 \[|^세부 근거는 \[records\.json\]"
)
LOCAL_LINK_RE = re.compile(r"\[([^\]]+)\]\((?!https?://)[^)]*\)")
WORK_FILE_RE = re.compile(r"\s*\(?`?(?:verify_round_[\w~]+|PLAN|audit_report|records|manifest)\.(?:md|json)`?\)?(?:의 `unverified_followup` 항목으로)?")
# 공개 자료에 있으면 안 되는 글자. 빌드가 끝나기 전에 모든 글 칸을 검사한다.
FORBIDDEN_RE = re.compile(r"/Users/|/Volumes/|file://|직전 세션|본 세션|사용자 질|워커|_auditor|verify_data|verify_round|unverified_followup|staging/|records\.json|SHA-256 대장")


def assert_public(value, where):
    if isinstance(value, dict):
        for k, v in value.items():
            assert_public(v, f"{where}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            assert_public(v, f"{where}[{i}]")
    elif isinstance(value, str):
        value = html.unescape(value)
        m = FORBIDDEN_RE.search(value)
        if m:
            raise SystemExit(f"공개하면 안 되는 글자: {where}: {value[max(0, m.start() - 60):m.end() + 60]!r}")

GENERIC_PLATE_REF_RE = re.compile(r"\s*\(`?(?:contents/|sources/)?(?:[a-z0-9_/-]+/)?plates/[A-Za-z0-9_.-]+\.(?:png|jpe?g)`?(?:[^)]*)\)")
GENERIC_STAGING_REF_RE = re.compile(r"\s*\(`?(?:sources|contents)/[^`\s)]+`?\)")


def clean_str(v):
    return unicodedata.normalize("NFC", str(v or "")).strip()


def sanitize_md_line(line):
    s = unicodedata.normalize("NFC", line)
    for old, new in INLINE_CLEAN_REPLACEMENTS:
        s = s.replace(old, new)
    s = GENERIC_PLATE_REF_RE.sub("", s)
    s = GENERIC_STAGING_REF_RE.sub("", s)
    s = LOCAL_LINK_RE.sub(r"\1", s)
    s = re.sub(r"\s*\(`plates/\d+`\)", "", s)
    s = re.sub(r"`plates/(\d+)`", r"도판 \1", s)
    s = WORK_FILE_RE.sub("", s)
    return s


def render_inline(text):
    """안전한 인라인 마크다운 -> HTML (외부 https 링크만 허용, 로컬 상대 링크는 평문 처리)."""
    # 먼저 링크와 인라인 코드를 토큰으로 분리해 XSS 방지
    tokens = []

    def stash(html_frag):
        key = f"\x00T{len(tokens)}\x00"
        tokens.append(html_frag)
        return key

    def repl_link(m):
        label, url = m.group(1), m.group(2).strip()
        clean_label = render_inline_basic(label)
        if re.match(r"^https?://", url, re.I):
            return stash(f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{clean_label}</a>')
        return stash(clean_label)

    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, text)

    def repl_code(m):
        return stash(f"<code>{html.escape(m.group(1))}</code>")

    s = re.sub(r"`([^`]+)`", repl_code, s)
    s = render_inline_basic(s)
    for i, frag in enumerate(tokens):
        s = s.replace(f"\x00T{i}\x00", frag)
    return s


def render_inline_basic(text):
    s = html.escape(text)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    return s


def split_table_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    # \| 이스케이프 보존
    placeholder = "\x01PIPE\x01"
    s = s.replace("\\|", placeholder)
    return [c.strip().replace(placeholder, "|") for c in s.split("|")]


def is_table_sep(line):
    s = line.strip()
    if "|" not in s:
        return False
    cells = split_table_row(s)
    return bool(cells) and all(re.fullmatch(r":?-{2,}:?", c.strip()) for c in cells if c.strip())


def markdown_to_html(md_text, drop_sections=None):
    drop_sections = drop_sections or []
    raw_lines = md_text.splitlines()
    # 첫 번째 H1 제목(모달 헤더에 표시)과 작업 메타 줄 제거, 제외 섹션 스킵
    lines = []
    skipped_h1 = False
    skip_until_level = None
    for raw in raw_lines:
        s = sanitize_md_line(raw)
        stripped = s.strip()
        m_h = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if m_h:
            lvl = len(m_h.group(1))
            heading_txt = m_h.group(2).strip()
            if skip_until_level is not None and lvl <= skip_until_level:
                skip_until_level = None
            if lvl == 1 and not skipped_h1:
                skipped_h1 = True
                continue
            if any(ds in heading_txt for ds in drop_sections):
                skip_until_level = lvl
                continue
        if skip_until_level is not None:
            continue
        if DROP_LINE_RE.match(stripped) or PROCESS_LINE_RE.match(stripped):
            continue
        lines.append(s)

    out = []
    plain_parts = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i].rstrip()
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if re.fullmatch(r"-{3,}|\*{3,}", stripped):
            out.append("<hr />")
            i += 1
            continue
        # 제목
        m_h = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if m_h:
            lvl = min(4, max(2, len(m_h.group(1))))
            if len(m_h.group(1)) == 1:
                lvl = 2
            txt = m_h.group(2).strip()
            plain_parts.append(txt)
            out.append(f"<h{lvl}>{render_inline(txt)}</h{lvl}>")
            i += 1
            continue
        # 표
        if "|" in stripped and i + 1 < n and is_table_sep(lines[i + 1]):
            headers = split_table_row(stripped)
            i += 2
            rows = []
            while i < n and "|" in lines[i].strip() and lines[i].strip():
                rows.append(split_table_row(lines[i]))
                i += 1
            plain_parts.extend(headers)
            for r in rows:
                plain_parts.extend(r)
            th_html = "".join(f"<th>{render_inline(c)}</th>" for c in headers)
            tr_html = "".join(
                "<tr>" + "".join(f"<td>{render_inline(c)}</td>" for c in (r + [""] * max(0, len(headers) - len(r)))[:len(headers)]) + "</tr>"
                for r in rows
            )
            out.append(f'<div class="rpt-table-wrap"><table class="rpt-table"><thead><tr>{th_html}</tr></thead><tbody>{tr_html}</tbody></table></div>')
            continue
        # 인용구
        if stripped.startswith(">"):
            q_lines = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            joined = " ".join(q_lines)
            plain_parts.append(joined)
            out.append(f"<blockquote>{render_inline(joined)}</blockquote>")
            continue
        # 순서 없는 목록
        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                item_txt = re.sub(r"^\s*[-*]\s+", "", lines[i]).strip()
                items.append(item_txt)
                plain_parts.append(item_txt)
                i += 1
            out.append("<ul>" + "".join(f"<li>{render_inline(x)}</li>" for x in items) + "</ul>")
            continue
        # 순서 있는 목록
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_txt = re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip()
                items.append(item_txt)
                plain_parts.append(item_txt)
                i += 1
            out.append("<ol>" + "".join(f"<li>{render_inline(x)}</li>" for x in items) + "</ol>")
            continue
        # 일반 문단
        p_lines = []
        while i < n:
            cur = lines[i].strip()
            if not cur or re.match(r"^(#{1,4}\s+|[-*]\s+|\d+\.\s+|>\s?|-{3,}$)", cur):
                break
            if "|" in cur and i + 1 < n and is_table_sep(lines[i + 1]):
                break
            p_lines.append(cur)
            i += 1
        joined = " ".join(p_lines)
        plain_parts.append(joined)
        out.append(f"<p>{render_inline(joined)}</p>")

    return "\n".join(out), " ".join(plain_parts)


def normalize_unverified(src_name, track_filter, boger_doc, supp1_doc, supp2_doc):
    out = []
    if src_name == "boger":
        for x in boger_doc.get("unverifiedFollowup") or []:
            out.append({
                "id": clean_str(x.get("id")),
                "title": clean_str(x.get("title")),
                "ref": clean_str(x.get("archive_ref")),
                "status": clean_str(x.get("status")) or "미열람",
                "note": clean_str(x.get("note")),
            })
    elif src_name == "supp1":
        for x in supp1_doc.get("unverifiedFollowup") or []:
            tr = x.get("_track") or ""
            if track_filter and tr not in track_filter:
                continue
            out.append({
                "id": clean_str(x.get("followup_id")),
                "title": clean_str(x.get("archive") or x.get("followup_id")),
                "ref": clean_str(x.get("archive_ref")),
                "status": clean_str(x.get("status")) or "[미확인]",
                "note": clean_str(x.get("reason")),
                "url": clean_str(x.get("source_url")),
            })
    elif src_name == "supp2":
        for x in supp2_doc.get("unverifiedFollowup") or []:
            tr = x.get("_track") or ""
            if track_filter and tr not in track_filter:
                continue
            note_parts = [clean_str(x.get("reason")), clean_str(x.get("next_action"))]
            out.append({
                "id": clean_str(tr),
                "title": clean_str(x.get("item")),
                "ref": "",
                "status": clean_str(x.get("status")) or "[미확인]",
                "note": " / ".join(p for p in note_parts if p),
            })
    return [{k: (v if k in ("id", "url") else sanitize_md_line(v)) for k, v in r.items() if v} for r in out]


def main():
    vc = json.load(open(VIEWER_CONTENTS_JSON, encoding="utf-8"))
    vmap = {it["id"]: it for it in vc["items"]}

    mc = json.load(open(os.path.join(CONTENTS_DIR, "manifest_combined.json"), encoding="utf-8"))
    boger_doc = json.load(open(BOGER_MANIFEST, encoding="utf-8"))
    supp1_doc = json.load(open(SUPP1_MANIFEST, encoding="utf-8"))
    supp2_doc = json.load(open(SUPP2_MANIFEST, encoding="utf-8"))

    # CSV에서 1~12차 wave 매핑 읽기
    wave_by_id = {}
    with open(CATALOG_CSV, encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            if len(row) > 10:
                wave_by_id[row[10]] = row[1]

    mc_by_id = {it["record_id"]: it for it in mc["items"]}

    reports_out = []
    hasher = hashlib.sha256()

    for idx, spec in enumerate(REPORT_SPECS, 1):
        md_abs = os.path.join(ROOT, spec["mdPath"])
        if not os.path.isfile(md_abs):
            raise SystemExit(f"보고서 파일 없음: {md_abs}")
        raw_bytes = open(md_abs, "rb").read()
        hasher.update(raw_bytes)
        md_text = raw_bytes.decode("utf-8")

        body_html, plain_text = markdown_to_html(md_text, spec.get("dropSections"))

        # 소속 1차 자료 항목 매칭
        matched_ids = []
        if spec.get("matchCard"):
            card = spec["matchCard"]
            for it in mc["items"]:
                if it.get("relative_card_path") == card and it["record_id"] in vmap:
                    matched_ids.append(it["record_id"])
        elif spec.get("matchWaves"):
            waves = set(spec["matchWaves"])
            reg = spec.get("matchRegion")
            for it in mc["items"]:
                rid = it["record_id"]
                if wave_by_id.get(rid) in waves and rid in vmap:
                    if reg and it.get("origin_region") != reg:
                        continue
                    matched_ids.append(rid)

        # 본문에 직접 언급된 기존 1~9차 항목 보완(예: 지석영 기존 인물 카드)
        if spec["id"] == "report_ji_seokyeong" and "fig_ji_seokyeong" in vmap and "fig_ji_seokyeong" not in matched_ids:
            matched_ids.insert(0, "fig_ji_seokyeong")
        if spec["id"] == "report_boger_1909_1910" and "boger_jacar_C04014562200" in vmap:
            pass

        for rid in spec.get("extraIds") or []:
            if rid not in vmap:
                raise SystemExit(f"{spec['id']}: 자료 없음 {rid}")
            if rid not in matched_ids:
                matched_ids.append(rid)

        # 시대, 주요 건물, 도판 목록 집계
        eras_set = set()
        bldg_counter = collections.Counter()
        plates = []
        seen_imgs = set()
        for rid in matched_ids:
            vit = vmap[rid]
            for e in vit.get("eras") or []:
                eras_set.add(e)
            for b in vit.get("buildings") or []:
                bldg_counter[b] += 1
            for img in vit.get("images") or []:
                if img in seen_imgs:
                    continue
                if not os.path.isfile(os.path.join(VIEWER_DIR, img)):
                    raise SystemExit(f"{spec['id']}: 도판 파일 없음 {img}")
                seen_imgs.add(img)
                plates.append({
                    "url": img,
                    "itemId": rid,
                    "title": vit["title"],
                    "date": vit.get("date", ""),
                })

        unverified = []
        if spec.get("unverifiedSource"):
            src_name, track_filter = spec["unverifiedSource"]
            unverified = normalize_unverified(src_name, track_filter, boger_doc, supp1_doc, supp2_doc)

        # 검색용 압축 텍스트 (중복 토큰 정리, 제목·요약·키워드·핵심 본문 포함)
        item_titles = " ".join(vmap[rid]["title"] for rid in matched_ids)
        search_blob = " ".join([spec["title"], spec["summary"], spec.get("keywords", ""), item_titles, plain_text[:6000]])

        reports_out.append({
            "no": idx,
            "id": spec["id"],
            "title": spec["title"],
            "shortTitle": spec["shortTitle"],
            "period": spec["period"],
            "wave": spec["wave"],
            "date": spec["date"],
            "eras": sorted(eras_set),
            "summary": spec["summary"],
            "keywords": spec.get("keywords", ""),
            "itemIds": matched_ids,
            "itemCount": len(matched_ids),
            "plateCount": len(plates),
            "unverifiedCount": len(unverified),
            "buildings": [b for b, _ in bldg_counter.most_common(8)],
            "plates": plates,
            "unverified": unverified,
            "searchText": search_blob,
            "bodyHtml": body_html,
        })

    payload = {
        "source": {
            "collectionVersion": vc["source"]["collectionVersion"],
            "updatedAt": "2026-12-23",
            "sha256": hasher.hexdigest(),
        },
        "count": len(reports_out),
        "items": reports_out,
    }
    assert_public(reports_out, "reports")
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
        f.write("\n")

    print(json.dumps({
        "보고서수": len(reports_out),
        "연결자료합계": sum(r["itemCount"] for r in reports_out),
        "도판합계": sum(r["plateCount"] for r in reports_out),
        "미확인합계": sum(r["unverifiedCount"] for r in reports_out),
        "파일크기KB": round(os.path.getsize(OUT_JSON) / 1024, 1),
    }, ensure_ascii=False))
    for r in reports_out:
        print(f"  {r['no']:2d}. {r['id']:26s} items={r['itemCount']:3d} plates={r['plateCount']:2d} unv={r['unverifiedCount']:2d} eras={r['eras']}")


if __name__ == "__main__":
    sys.exit(main())
