# 일본 국립국회도서관(NDL) 검색 및 원문 구분 안내

- **처음 쓴 날**: `2026-12-26`
- **두는 곳**: 저장소의 `기준문서/` 폴더([목록.md](목록.md)). 커밋하면 모든 작업 폴더에 같은 파일로 놓인다.
- **뷰어 연동 파일**: `viewer/data/ndl_search_guide.json`, `viewer/ndl_guide.html`, `contents/ndl_access_map.json`, `scripts/build_contents_data.py`, `viewer/js/explore.js`, `viewer/people.html`

## 1. 목적

일본 국립국회도서관(NDL) 디지털컬렉션에서 원문 쪽 열람이 제한된 자료(`ooc` 송신 서비스 한정, `ndl_only` 관내 한정)를 NDL 본문 검색의 OCR 발췌 조각으로 이어 붙여 확인한 경우, 뷰어 화면에 전체 원문(full text)처럼 표시되거나 「원문 열기」를 눌렀을 때 원문이 열리지 않아 생기는 혼선을 막는다(2026-12-26 사용자 지시).

## 2. NDL 공개 등급 3가지와 데이터 표기

NDL 서지 메타데이터(`permission.rule`)를 기준으로 `contents/ndl_access_map.json`에 PID별 공개 등급을 기록하고, `scripts/build_contents_data.py`가 `viewer/data/contents.json`의 각 NDL 항목에 `isNdl`, `ndlAccess`, `excerptMode`를 부여한다.

| NDL `permission.rule` | `ndlAccess` 값 | 의미 | 일반 접속 원문 열람 | 뷰어 하단 버튼 이름 |
|---|---|---|---|---|
| `internet` | `internet` | 인터넷 공개 | 가능 | `원문 열기` |
| `ooc` | `ooc` | 송신 서비스 한정(등록 이용자·참여 도서관) | 불가(서지만 표시) | `NDL 서지 보기 (송신 한정 · 로그인 시 원문 열람)` |
| `ndl_only` | `ndl_only` | 국립국회도서관 관내 한정 | 불가(서지만 표시) | `NDL 서지 보기 (관내 한정 · 외부 원문 미공개)` |
| (PID 없는 NDL 웹페이지) | `web_public` | 초상·레퍼런스·전시 등 공개 웹페이지 | 가능 | `원문 열기` |

## 3. 전체 원문 인용과 본문 검색 발췌 조각의 구분

- **판정 기준**: NDL 항목 가운데 `verification_method` 또는 `rights_and_usage`에 NDL 본문 검색 발췌 확인이 적힌 항목(원문 전체 쪽 이미지를 열어 읽지 않고 NDL 본문 검색의 50~100자 OCR 발췌 조각을 조회·연결해 확인한 항목)에는 `excerptMode: "ndl_snippet"`을 부여한다.
- **화면 구분**:
  1. `excerptMode === "ndl_snippet"` 항목은 상세 화면에 `발췌 조각만 확인 · 관내 한정` / `송신 서비스 한정` / `인터넷 공개`를 한 줄로 보인다. 설명 문단은 붙이지 않는다(2026-12-31 사용자 말씀).
  2. 인용 접힘 제목을 `원문에서 옮긴 글`이 아니라 **`NDL 본문 검색 발췌 조각 (전문 아님)`**으로 바꾸고, 발췌 본문은 점선 테두리 상자(`.ndl-snippet-excerpt`) 안에 담아 앞뒤 생략·미확인 구간 표지와 OCR 오인식·누락 가능성을 명시한다. 여러 조각을 이어 붙인 항목은 조각 사이의 미확인 공백 구간과 OCR 훼손 지점을 생략하거나 임의 보정하지 않고 그대로 표기한다.
  3. 외국어 발췌가 있는 항목에는 `contents/excerpt_translations.json`(`excerptKo`)으로 한국어 해석을 첨부하고, 원문 아래에 「자체번역」이라는 제목으로만 보인다(2026-12-31 사용자 말씀)(`기준문서/주제연구보고서_작성기준.md` 5절).
  4. `출처와 원문 확인` 표에 `NDL 공개 범위`와 `인용 성격` 행을 함께 표시한다.
- **원문 확인 등급(`source_check`)**: NDL `ooc`·`ndl_only` 자료에서 본문 검색 발췌만 읽은 항목은 `있음(직접 읽음)`으로 적지 않고 `있음(일부 확인 못 함)`으로 적는다.

## 4. 모든 NDL 자료에 공통 안내 부착

- 뷰어의 모든 NDL 자료(`isNdl: true`, 인터넷 공개·송신 한정·관내 한정 전체)에는 `viewer/data/ndl_search_guide.json`을 불러와 **`일본 국립국회도서관(NDL) 검색·열람 안내`** 페이지(`./ndl_guide.html`)로 가는 링크 1줄만 붙인다. 안내 글을 자료마다 펼치거나 접어 넣지 않는다(2026-12-31 사용자 말씀).
- 인물 관계도(`viewer/people.html`)에서도 NDL 제한 자료의 링크를 `NDL 서지`로 구분하고, NDL 근거가 포함된 인물의 근거 목록 아래에 `./ndl_guide.html` 링크를 붙인다.
- 새 NDL PID를 `contents/`에 추가할 때는 `contents/ndl_access_map.json`에도 해당 PID의 공개 등급(`internet` / `ooc` / `ndl_only`)을 함께 기록한 뒤 `scripts/build_contents_data.py`를 돌린다.
