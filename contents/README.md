# 대한의원 · 연건동 장소 콘텐츠 아카이브 (`contents/`)

> 2026-12-31에 이야기·기록 25건을 뷰어와 목록에서 지웠다. 지운 자료는 [`removed_items.json`](./removed_items.json)에 있다. 아래의 건수는 수집할 때의 수다.

대한의원(사적 제248호) 및 연건동 일대(옛 함춘원·경모궁지·대한의원·조선총독부의원·경성제국대학 의학부·현 서울대학교병원 캠퍼스)와 관련된 실재 인물, 역사 이야기·사건, 근현대 신문·관보·공문서, 문학·수필·가상 콘텐츠, 다각도 시각·기념사진 미디어를 1차·공신력 출처 기준으로 수집해 지도 정합(3D 뷰어 통합 검색·시대별 스토리 레이어)에 연결한 폴더입니다.

- **전체 통합 목록 바로가기 (확정 1510건 = 국내 623 + 일본·해외 728 + 영어권 158, `collectionVersion 2.0.0`)**: [`콘텐츠_전체목록.md`](./콘텐츠_전체목록.md) · [`콘텐츠_전체목록.csv`](./콘텐츠_전체목록.csv) · [`manifest_combined.json`](./manifest_combined.json)
- **통합 빌드 및 뷰어 연동 스크립트**: [`scripts/consolidate_contents_catalog.py`](../scripts/consolidate_contents_catalog.py)(1~14차 통합 목록 생성) → [`scripts/build_contents_data.py`](../scripts/build_contents_data.py)([`viewer/data/contents.json`](../viewer/data/contents.json) 및 `viewer/assets/contents/` 생성)
- **원문 확인 현황 (1510건 전체)**: 1~9차 252건 2026-12-17 원문 직접 대조 + 10차 보저 중령 23건 카본 3기 재검증 + 11~12차 257건 독립감사 및 `verify_data.py` 3회 연속 ALL PASS + 13차 459건 가운데 375건은 원문을 열어 확인, 84건은 공개된 문장 일부만 확인.
- **다중 파일 경로 표기 규칙 (`relative_media_path`)**: 한 행에 여러 펼침면 이미지·판독 도판·텍스트가 함께 붙을 때는 `relative_media_path` 칸에 각 상대 경로를 `; `(세미콜론+공백)로 이어 적습니다.
- **하위 큐레이션·조사 패키지**: [다각도 시각·기념사진 6차(50건)](./multi_angle_wave6.md) · [졸업생·진로 7차(22건)](./graduates_non_independence_wave7.md) · [순수 영어권 8~9차(29건)](./english/README.md) · [10차 보저 중령(23건)](./boger_1909_1910/보저중령_자료목록.md) · [11차 1차 보완조사(139건)](./supplement_20261221/대한의원_보완조사_종합보고서.md) · [12차 2차 보완조사(118건)](./supplement_20261221_p2/대한의원_2차보완조사_종합보고서.md)

## 1. 국내 아카이브 수집 현황 요약 (`contents/`, 총 104건)
- **확정 건수**: 총 **104건** (1차 기본 4분야 56건 + 6차 국내 다각도 시각·기념사진 41건 + 7차 국내 졸업생·진로 실증 5건 + 8차 위키 교체·KR 이관 2건 / 고유 출처 URL 104건)
- **연계 건물 수**: `viewer/data/buildings.json` 실존 건물 **40개 동** 좌표 해상 완료 (기준 판본 `DAU-3D-v1.0.21`)
- **검증 이력**: 1차 56건([verify_round_3.md](./verify_results/verify_round_3.md)), 6차 50건([wave6_multi_angle/verify_round_3.md](./verify_results/wave6_multi_angle/verify_round_3.md)) 모두 `research-verify` 3회 연속 통과

### 국내 분야별 구성
| 분야 | 폴더 | 건수 | 설명 |
|---|---|---:|---|
| 실재인물 | [`real_figures/`](./real_figures/README.md) | 15건 | 건립·설계·운영 주체, 근현대 의사·의학자, 입원·치료·활동 역사 인물, 8차 KR 이관 1건 |
| 역사 이야기·사건 | [`historical_stories/`](./historical_stories/README.md) | 20건 | 함춘원·경모궁 전사, 대한의원 창건·개원식, 시계탑, 3·1운동, 한국전쟁, 현대화·보존 이야기, 7차 5건·8차 KR 이관 1건 |
| 근현대 신문기사 | [`newspaper_articles/`](./newspaper_articles/README.md) | 14건 | 황성신문·매일신보·동아일보·조선일보·매일경제·중앙일보 등 원문 보도 자료 |
| 문학·수필·가상 콘텐츠 | [`literature_essays/`](./literature_essays/README.md) | 14건 | 대한의원·총독부의원·대학병원·함춘원·시계탑이 등장하는 소설·수필·회고·시·악장·영화 |
| 국내 비텍스트·시각·기념사진 | [`media/`](./media/README.md) | 41건 | 배면·내정·서→동·SW→NE·동측면·낙산/항공 부감·인물 단체사진·유리건판·1908 개원 기념엽서 (공공누리 1유형 6개 파일 로컬 저장) |

### 국내 실재·가상 구분
- 실재 역사 기록 및 시각 미디어(`real`): **90건** (실재인물 15 + 역사 이야기 20 + 신문기사 14 + 시각·기념사진 41)
- 비허구 문학·수필·시·악장·회고(`nonfiction_essay`): **10건**
- 가상·허구 콘텐츠(`fiction`, 소설·영화): **4건**

### 국내 시대별 분포 (복수 시대 연결 포함)
| 시대 | 구분 | 연결 건수 |
|---|---|---:|
| 0기 | 조선 (함춘원·경모궁, ~1906) | 8건 |
| 1기 | 1908 (대한의원 창건, 1907–1909) | 25건 |
| 2기 | 1910–1923 (총독부의원 확장) | 30건 |
| 3기 | 1924–1977 (경성제대 및 해방·전후 구 건물군 존치기) | 60건 |
| 4기 | 1978–2001 (서울대병원 현대화) | 17건 |
| 5기 | 2004–현재 (현재 캠퍼스) | 17건 |

## 2. 국내 주요 지도 정합 거점 건물 (상위 12개 동)
| 건물 ID | 건물명 | 연결 건수 | 3D 평면 중심 XZ (m) |
|---|---|---:|---|
| `daehan_main` | 대한의원 본관 (현 서울대병원 의학박물관) | 87건 | [0.0, -0.0] |
| `ward_w1` | 서 제1호 병실 | 21건 | [-28.14, -34.98] |
| `annex_east` | 동쪽 날개채 (현 의학박물관 별관) | 20건 | [39.65, -1.71] |
| `annex_west` | 서쪽 날개채 (1911~1980 철거) | 20건 | [-40.3, -3.25] |
| `keijo_med_main` | 의과대학행정관 (1926 경성제대 의학부 본관) | 19건 | [178.02, -234.78] |
| `ward_e1` | 동 제1호 병실 | 19건 | [28.22, -35.42] |
| `outpatient_1924` | 구 외래진료소 (外來本館, 1924 완공) | 15건 | [-46.33, 35.0] |
| `keijo_med_1916_old` | 경성의학전문학교 본교사 (연건동 28 남동교사) | 11건 | [216.0, 134.33] |
| `hamchunmun` | 함춘문 (경모궁지 정문) | 8건 | [81.07, -227.29] |
| `yonghuijeon_main` | 영희전 정전 (永禧殿, 구 경모궁 북측 능선) | 7건 | [36.0, -226.0] |
| `keijo_psych_1927` | 경성제대 부속의원 신축 정신병동 (1927.4 준공) | 6건 | [-90.17, -154.75] |
| `keijo_hosp_surg_1930` | 경성제대 부속의원 수술실 · 외과처치병동 (手術室) | 4건 | [-57.5, -21.1] |

## 3. 폴더 구조 및 지도 정합 연동 안내
- [`manifest.json`](./manifest.json): 국내 104건 통합 JSON (`collectionVersion 1.6.0`). 각 항목에 `target_building_ids` 및 `viewer/data/buildings.json` 기준 `resolved_anchors`가 포함되어 있습니다.
- `real_figures/`, `historical_stories/`, `newspaper_articles/`, `literature_essays/`, `media/`: 각 분야별 `index.json`, `README.md`, 개별 마크다운 카드 총 104개 파일 및 `media/images/` 공공누리 제1유형 고해상도 6개 파일.
- [`verify_results/`](./verify_results/): 1차 및 6차(`wave6_multi_angle/`) 계획서·명세서·1~3회 검증 보고서.

## 4. 저작권 및 이용 안내
- 공공누리 제1유형·NDL PDM·JACAR CC0 자료만 원본 고해상도 이미지를 로컬에 저장했습니다.
- 공공누리 제2·4유형 및 저작권 보호 대상인 박물관·병원·대학 아카이브, 근현대 언론·문학·영화 등은 무단 복제 없이 서지 정보, 원문 대조 기록, 짧은 핵심 구절과 공식 출처 URL만 수록했습니다.

## 5. 일본·해외 측 콘텐츠 아카이브 (`contents/japan/`, 총 119건)
- **전용 색인 및 데이터**: [`japan/README.md`](./japan/README.md), [`japan/manifest.json`](./japan/manifest.json)
- **국내 미소개·희귀 스토리텔링 큐레이션 (18건)**: [`japan/storytelling_discoveries.md`](./japan/storytelling_discoveries.md)
- **일본 미공개 문화콘텐츠 5차 큐레이션 (22건)**: [`japan/cultural_content_wave5.md`](./japan/cultural_content_wave5.md)
- **국내·일본 다각도 시각·기념사진 6차 큐레이션 (50건)**: [`multi_angle_wave6.md`](./multi_angle_wave6.md)
- **국내·일본·영어권 통합 전체 목록 및 지도 정합 JSON**: [`콘텐츠_전체목록.md`](./콘텐츠_전체목록.md) · [`콘텐츠_전체목록.csv`](./콘텐츠_전체목록.csv) · [`manifest_combined.json`](./manifest_combined.json) (**총 1510건** = 국내 623건 + 일본·해외 728건 + 영어권 158건 / 고유 URL 1510건 / 연계 3D 건물 **67개 동**)
- **일본·해외 분야별 구성 (총 119건)**:
  - 일본 측 실재인물 (`11건`, 8차 위키 교체·JP 이관 1건 포함): [`japan/real_figures/`](./japan/real_figures/README.md)
  - 일본 측 역사 이야기·기관 기록·실화 (`32건`, 7차 14건 포함): [`japan/historical_stories/`](./japan/historical_stories/README.md)
  - 일본 신문·관보 기사 (`15건`): [`japan/newspaper_articles/`](./japan/newspaper_articles/README.md)
  - 일본 문학·수필·입원기·가상 소설 (`24건` — 소설 4편 · 비허구 산문 20편): [`japan/literature_essays/`](./japan/literature_essays/README.md)
  - 일본·해외 비텍스트·시각·음원·영상 (`37건`, 7차 NDL 원판 3건 포함): [`japan/media/`](./japan/media/README.md)

## 6. 순수 영어권(비한국·비일본) 역사 아카이브 (`contents/english/`, 총 29건 · 8~9차 Wave 8~9)
- **전용 색인 및 데이터**: [`english/README.md`](./english/README.md), [`english/manifest.json`](./english/manifest.json), [`english/english_catalog.csv`](./english/english_catalog.csv)
- **로컬 확보 1차 원문·학술 전문 텍스트 (`24개 파일`)**: [`english/primary_texts/`](./english/primary_texts/) — 8차 11건(알렌 1895, 올링거 편 1892, 게일 1902 발췌, 스크랜턴 1908, 래드 1908, 《The Far Eastern Review》 1910·1914, 《The Korea Mission Field》 1913, 아일랜드 1926, 그라즈단제프 1944, 로버트 네프 2017) + 9차 13개 파일(게일 1902 RASKB 전문 `12_`[223번 병합] + 미네소타 프로젝트 UMN 보고서·구술사 7건 `15_~20_·22_` + RASKB 원문 5건: 보먼 1915 `13_`·채핀 1951 `14_`·클라크 1989 `21_`·켄달 2017 `23_`·코네게이 2019 `24_`)
- **영어권 세부 구성 (29건)**:
  - 서구인 1차 문헌·당대 기록 (`20건` — 8차 11건 + 9차 UMN 7건·보먼 1915·채핀 1951, 전량 로컬 `.txt` 확보)
  - 서구 학자 맥락 연구 (`5건` — 8차 2건[Todd A. Henry 2014, David Lee Kendall 2015] + 9차 RASKB 원문 3건[Donald N. Clark 1989, David Kendall 2017, Nate Kornegay 2019])
  - 미국 대학 소장 시각 아카이브 (`4건` — 럿거스대 무라카미 고사진 1건 + 하버드-옌칭도서관 영문 엽서 군집 3건·신규 17종)
  - *(권역 이관 분리 3건: 당초 8차에 수록되었던 No.238 야바시 켄키치·No.239 1950년 서울대병원 학살·No.240 화원 장경주는 일본·한국 1차 기관 기록으로 출처를 바꾼 뒤 각각 `JP` 1건·`KR` 2건으로 옮기고 영어권 목록에서 제외)*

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

## 10. 13차 — 주제 연구 보고서 근거 보충 (`contents/supplement_20261223/`, 459건)
- **데이터**: [`supplement_20261223/manifest.json`](./supplement_20261223/manifest.json), 도판 `supplement_20261223/plates/`
- **쓰는 법**: 주제 연구 보고서에 이야기·기록에 없는 근거가 필요하면 이 목록 끝에 항목을 더하고 `python3 scripts/consolidate_contents_catalog.py`와 `python3 scripts/build_contents_data.py --source contents`를 차례로 돌립니다.

## 11. 14차 — 해외자료 추가확보 (`contents/supplement_20261228/`, 519건)
- **데이터**: [`supplement_20261228/manifest.json`](./supplement_20261228/manifest.json), 그림 `supplement_20261228/images/`
