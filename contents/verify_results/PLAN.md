# 대한의원·연건동 아카이브 콘텐츠 수집 계획서 (PLAN)

- **작성일**: 2026-12-10
- **목적**: 사적 서울 대한의원 및 연건동 일대(옛 함춘원·경모궁지·대한의원·조선총독부의원·경성제국대학 의학부·현 서울대학교병원 캠퍼스)와 관련된 실재 인물, 역사적 이야기·사건, 근현대 신문기사, 문학·수필·가상 콘텐츠를 1차·공신력 출처 기준으로 수집해 별도 폴더(`contents/`)에 구조화 저장하고, 후속 지도 정합(3D 뷰어 핀·시대별 스토리 레이어)의 기준 데이터로 삼습니다.
- **스테이징 및 확정 경로**:
  - 스테이징: `contents_staging/` (`spec.json`, `raw_*.json`, `staged_data.json`, `verify_results/verify_round_1~3.md`)
  - 확정본(3회 연속 ALL PASS 후 이관): `contents/` (`manifest.json`, `README.md`, 분야별 폴더 4종 및 개별/분야별 데이터 파일)

## 1. 수집 범위 및 목표 건수
- 총 수집 목표: **56건** (4개 분야 × 각 14건 균형 수집, 부족분 임의 생성 금지)
  1. `real_figure` (실재인물): 14건 — 건립·설계·운영 주체, 의료진·학자, 입원·치료·활동 역사 인물
  2. `historical_story` (이야기·사건): 14건 — 함춘원·경모궁 전사(前史), 개원식, 시계탑, 3·1운동, 정신병동·간호부기숙사, 한국전쟁 병원 사건, 현대화·보존 등
  3. `newspaper_article` (신문기사): 14건 — 대한제국기(황성신문), 일제강점기(매일신보·동아일보·조선일보), 해방 이후~현대 주요 보도
  4. `literature_essay` (소설·수필·시·가상 콘텐츠): 14건 — 대한의원·총독부의원·대학병원·연건동·함춘원·시계탑이 배경·소재로 등장하는 소설·수필·회고·시·악장·영화 등

## 2. 필드 명세 (스탑훅 #3 기준)

| 필드명 | 출처 | 가공 방법 | 허용하지 않는 것 |
|--------|------|----------|----------------|
| `record_id` | 의미 기반 슬러그 | `<접두어>_<영문슬러그>` | 순차 숫자(`001, 002`) |
| `category` | 4대 분류 체계 | `real_figure \| historical_story \| newspaper_article \| literature_essay` | 임의 분류명 |
| `reality_type` | 실재·가상 구분 | `real \| fiction \| nonfiction_essay` (실재 체험·의례 기반 악장·한시·시집·회고록은 `nonfiction_essay`, 허구 소설·영화는 `fiction`) | 구분 모호 |
| `title` | 원본 출처·작품·기사명 | 공식 명칭·원제 그대로 기재 | 임의 창작 제목 |
| `date_or_period` | 원본 출처 기재 시기 | 원문 연월일·활동기 기재 | 근거 없는 추정 연도 |
| `era_ids` | `archive_version.json` 시대 체계 | `[0]~[5]` 정수 배열 (`0`: 조선 함춘원·경모궁, `1`: 1908 대한의원, `2`: 1910-1923 총독부의원, `3`: 1924-1977 경성제대 및 해방·전후 구 건물군 존치기, `4`: 1978-2001 서울대병원 현대화, `5`: 2004-현재) | 범위 외 숫자 |
| `spatial_anchor` | 연건동·대한의원 지명·건물명 | 원문 확인 장소명 기재 | 위치 무관 장소 |
| `target_building_ids` | `viewer/data/buildings.json` | 실존 building id 배열 | 존재하지 않는 id |
| `anchor_precision` | 공간 특정 수준 | `building_exact`(단일 건물 특정) \| `campus_zone`(복수 건물·구역 단위) \| `site_wide`(캠퍼스 전역·제도 행위) | 과장된 정밀도 표기 |
| `summary` | 직접 확인한 출처 내용 | 사실 중심 2~4문장 평서문 | 기억 기반 추론·과장 |
| `key_excerpt_or_fact` | 원문 구절·실증 사실 | 직접 확인한 발췌·핵심 사실 | 미확인 가상 인용 |
| `source_title` | 원본 문서·기사·서지 제목 | 그대로 복사 | 출처명 누락·축약 왜곡 |
| `source_institution` | 제공·소장 기관 또는 매체 | 확인된 기관명 기재 | 불명확 표기 |
| `source_url` | 실제 접속·검색 확인 URL | 유효 http/https URL 복사 | 임의 조립·미검증 URL |
| `verification_method` | 확인 수단 | `web_direct_fetch \| search_web_cross_checked \| local_primary_archive` | 미수행 수단 기재 |
| `rights_and_usage` | 저작권 상태 | 공공누리·퍼블릭도메인·저작권 보호(서지·요약만 수록) 명시 | 저작권 침해 전문 전재 |
| `map_alignment_notes` | 3D 지도 정합 설계 메모 | 핀 배치 위치·시대·연계 건물·뷰어 활용 메모 | 공란·복붙 템플릿 |

## 3. 검증 절차 (Triple-Pass Verification)
1. 모든 수집 결과는 `contents_staging/`에만 저장하고 `contents/`에는 직접 쓰지 않습니다.
2. 수집 완료 후 HTTP/URL 접근 검증 + `viewer/data/buildings.json` ID 실존성 대조 + `verify_data.py --rounds 3` 실행 + 독립 서브에이전트 교차 검수를 수행합니다.
3. `verify_round_1.md`, `verify_round_2.md`, `verify_round_3.md` 모두 `ALL PASS`를 기록하고 스탑훅 #5(실제 저장 파일·색인·MD 가독성 직접 확인)를 마친 뒤에만 `contents/`로 확정 이관합니다.
