# 대한의원 · 연건동 장소 콘텐츠 아카이브 (`contents/`)

대한의원(사적 제248호) 및 연건동 일대(옛 함춘원·경모궁지·대한의원·조선총독부의원·경성제국대학 의학부·현 서울대학교병원 캠퍼스)와 관련된 실재 인물, 역사 이야기·사건, 근현대 신문기사, 문학·수필·가상 콘텐츠, 그리고 다각도 시각·기념사진 미디어를 1차·공신력 출처 기준으로 수집해 지도 정합(3D 뷰어 핀·시대별 스토리 레이어)에 바로 연결할 수 있도록 정리한 폴더입니다.

- **전체 통합 목록 바로가기 (확정 220건 + 분리·참고 항목)**: [`콘텐츠_전체목록.md`](./콘텐츠_전체목록.md) · [`콘텐츠_전체목록.csv`](./콘텐츠_전체목록.csv) · [`manifest_combined.json`](./manifest_combined.json)
- **다각도 시각·기념사진 6차 큐레이션 (`Wave 6`, 50건)**: [`multi_angle_wave6.md`](./multi_angle_wave6.md)
- **졸업생 명단·진로·비독립운동 7차 큐레이션 (`Wave 7`, 22건)**: [`graduates_non_independence_wave7.md`](./graduates_non_independence_wave7.md)

## 1. 국내 아카이브 수집 현황 요약 (`contents/`, 총 102건)
- **확정 건수**: 총 **97건** (1차 기본 4분야 56건 + **6차 국내 다각도 시각·기념사진 41건** / 고유 출처 URL 97건)
- **연계 건물 수**: `viewer/data/buildings.json` 실존 건물 **39개 동** 좌표 해상 완료 (기준 판본 `DAU-3D-v1.0.21`)
- **검증 이력**: 1차 56건([verify_round_3.md](./verify_results/verify_round_3.md)), 6차 50건([wave6_multi_angle/verify_round_3.md](./verify_results/wave6_multi_angle/verify_round_3.md)) 모두 `research-verify` 3회 연속 통과

### 국내 분야별 구성
| 분야 | 폴더 | 건수 | 설명 |
|---|---|---:|---|
| 실재인물 | [`real_figures/`](./real_figures/README.md) | 14건 | 건립·설계·운영 주체, 근현대 의사·의학자, 입원·치료·활동 역사 인물 |
| 역사 이야기·사건 | [`historical_stories/`](./historical_stories/README.md) | 14건 | 함춘원·경모궁 전사, 대한의원 창건·개원식, 시계탑, 3·1운동, 한국전쟁, 현대화·보존 이야기 |
| 근현대 신문기사 | [`newspaper_articles/`](./newspaper_articles/README.md) | 14건 | 황성신문·매일신보·동아일보·조선일보·매일경제·중앙일보 등 원문 보도 자료 |
| 문학·수필·가상 콘텐츠 | [`literature_essays/`](./literature_essays/README.md) | 14건 | 대한의원·총독부의원·대학병원·함춘원·시계탑이 등장하는 소설·수필·회고·시·악장·영화 |
| 국내 비텍스트·시각·기념사진 | [`media/`](./media/README.md) | 41건 | 배면·내정·서→동·SW→NE·동측면·낙산/항공 부감·인물 단체사진·유리건판·1908 개원 기념엽서 (공공누리 1유형 6개 파일 로컬 저장) |

### 국내 실재·가상 구분
- 실재 역사 기록 및 시각 미디어(`real`): **83건** (실재인물 14 + 역사 이야기 14 + 신문기사 14 + 시각·기념사진 41)
- 비허구 문학·수필·시·악장·회고(`nonfiction_essay`): **10건**
- 가상·허구 콘텐츠(`fiction`, 소설·영화): **4건**

### 국내 시대별 분포 (복수 시대 연결 포함)
| 시대 | 구분 | 연결 건수 |
|---|---|---:|
| 0기 | 조선 (함춘원·경모궁, ~1906) | 7건 |
| 1기 | 1908 (대한의원 창건, 1907–1909) | 23건 |
| 2기 | 1910–1923 (총독부의원 확장) | 26건 |
| 3기 | 1924–1977 (경성제대 및 해방·전후 구 건물군 존치기) | 54건 |
| 4기 | 1978–2001 (서울대병원 현대화) | 17건 |
| 5기 | 2004–현재 (현재 캠퍼스) | 17건 |

## 2. 국내 주요 지도 정합 거점 건물 (상위 12개 동)
| 건물 ID | 건물명 | 연결 건수 | 3D 평면 중심 XZ (m) |
|---|---|---:|---|
| `daehan_main` | 대한의원 본관 (현 서울대병원 의학박물관) | 81건 | [0.0, -0.0] |
| `ward_w1` | 서 제1호 병실 | 20건 | [-28.14, -34.98] |
| `annex_west` | 서쪽 날개채 (1911~1980 철거) | 20건 | [-40.3, -3.25] |
| `annex_east` | 동쪽 날개채 (현 의학박물관 별관) | 20건 | [39.65, -1.71] |
| `ward_e1` | 동 제1호 병실 | 18건 | [28.22, -35.42] |
| `keijo_med_main` | 의과대학행정관 (1926 경성제대 의학부 본관) | 16건 | [178.02, -234.78] |
| `outpatient_1924` | 구 외래진료소 (外來本館, 1924 완공) | 15건 | [-46.33, 35.0] |
| `hamchunmun` | 함춘문 (경모궁지 정문) | 8건 | [81.07, -227.29] |
| `keijo_med_1916_old` | 경성의학전문학교 본교사 (연건동 28 남동교사) | 7건 | [216.0, 134.33] |
| `yonghuijeon_main` | 영희전 정전 (永禧殿, 구 경모궁 북측 능선) | 6건 | [36.0, -226.0] |
| `keijo_psych_1927` | 경성제대 부속의원 신축 정신병동 (1927.4 준공) | 6건 | [-90.17, -154.75] |
| `pharm_1908` | 대한의원 약국 (28×35척) | 4건 | [0.54, -16.51] |

## 3. 폴더 구조 및 지도 정합 연동 안내
- [`manifest.json`](./manifest.json): 국내 97건 통합 JSON (`collectionVersion 1.6.0`). 각 항목에 `target_building_ids` 및 `viewer/data/buildings.json` 기준 `resolved_anchors`가 포함되어 있습니다.
- `real_figures/`, `historical_stories/`, `newspaper_articles/`, `literature_essays/`, `media/`: 각 분야별 `index.json`, `README.md`, 개별 마크다운 카드 총 97개 파일 및 `media/images/` 공공누리 제1유형 고해상도 6개 파일.
- [`verify_results/`](./verify_results/): 1차 및 6차(`wave6_multi_angle/`) 계획서·명세서·1~3회 검증 보고서.

## 4. 저작권 및 이용 안내
- 공공누리 제1유형·NDL PDM·JACAR CC0 자료만 원본 고해상도 이미지를 로컬에 저장했습니다.
- 공공누리 제2·4유형 및 저작권 보호 대상인 박물관·병원·대학 아카이브, 근현대 언론·문학·영화 등은 무단 복제 없이 서지 정보, 육안 판독 기록, 짧은 핵심 구절과 공식 출처 URL만 수록했습니다.

## 5. 일본·해외 측 콘텐츠 아카이브 (`contents/japan/`, 총 118건)
- **전용 색인 및 데이터**: [`japan/README.md`](./japan/README.md), [`japan/manifest.json`](./japan/manifest.json)
- **국내 미소개·희귀 스토리텔링 큐레이션 (18건)**: [`japan/storytelling_discoveries.md`](./japan/storytelling_discoveries.md)
- **일본 미공개 문화콘텐츠 5차 큐레이션 (22건)**: [`japan/cultural_content_wave5.md`](./japan/cultural_content_wave5.md)
- **국내·일본 다각도 시각·기념사진 6차 큐레이션 (50건)**: [`multi_angle_wave6.md`](./multi_angle_wave6.md)
- **국내·일본 통합 전체 목록 및 지도 정합 JSON**: [`콘텐츠_전체목록.md`](./콘텐츠_전체목록.md) · [`콘텐츠_전체목록.csv`](./콘텐츠_전체목록.csv) · [`manifest_combined.json`](./manifest_combined.json) (**총 198건** = 국내 97건 + 일본·해외 101건 / 고유 URL 198건 / 연계 3D 건물 **56개 동**)
- **일본·해외 분야별 구성**:
  - 일본 측 실재인물 (`10건`): [`japan/real_figures/`](./japan/real_figures/README.md)
  - 일본 측 역사 이야기·기관 기록·실화 (`18건`): [`japan/historical_stories/`](./japan/historical_stories/README.md)
  - 일본 신문·관보 기사 (`15건`): [`japan/newspaper_articles/`](./japan/newspaper_articles/README.md)
  - 일본 문학·수필·입원기·가상 소설 (`24건` — 소설 4편 · 비허구 산문 20편): [`japan/literature_essays/`](./japan/literature_essays/README.md)
  - 일본·해외 비텍스트·시각·음원·영상 (`34건`): [`japan/media/`](./japan/media/README.md)
