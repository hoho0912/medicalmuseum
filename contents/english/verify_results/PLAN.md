# 영어권 대한의원·영희전 역사 콘텐츠 조사 계획 (PLAN)

## 1. 조사 목적 및 범위
- **대상**: 영어권 웹·디지털아카이브·도서관·박물관·학술DB·영자신문/역사매체에 수록된 **대한의원(건물·건축·부지 역사성)** 및 **영희전(어전·진전·경모궁 이전·연건동 연혁)** 관련 역사 콘텐츠
- **제외 기준 (엄격 적용)**: 서울대학교 의과대학·서울대학교병원 관련 현대 의학·임상·진료·질병 연구·의대 입시/교육 과정 정보 전면 제외. 오직 대한의원 건물의 역사성(건축·설계·시계탑·창건·식민지기 변천·문화유산·공간사) 및 영희전의 역사성(조선 왕실 어진봉안·1900년 경모궁지 이전·연건동 대한의원 부지와의 공간적 관계·철거/이안)에 집중.
- **기존 아카이브 중복 방지**: `contents/manifest_combined.json`(기존 한국·일본 220건)과 URL·소장번호를 대조해 이미 수록된 항목(예: Harvard `FHCL:30468688`)은 중복 계상하지 않고 비고로만 분리 표기.

## 2. 탐색 권역 (English-speaking Web & DB)
1. **1차 당대 영문 사료 (`en_primary_text`)**: Internet Archive, HathiTrust, Google Books, Library of Congress(Chronicling America), Trove(호주), Papers Past(뉴질랜드), Royal Asiatic Society Korea Branch(*Transactions*), *Annual Report on Reforms and Progress in Korea / Chosen*(1907~1930s), *The Korea Review*, *The Korea Mission Field*, *The Seoul Press*, 서구인 기행문·외교/선교 기록
2. **영미권 도서관·박물관 시각·아카이브 (`en_archive_visual`)**: Harvard LibraryCloud / Harvard-Yenching, Library of Congress, Cornell University Digital Collections, USC Digital Library, Smithsonian Open Access, Wellcome Collection, British Museum, Metropolitan Museum of Art, Wikimedia Commons(영문 메타), National Palace Museum / National Museum of Korea 영문 소장품
3. **영어권 역사·건축사·미술사 학술DB (`en_academic_history`)**: OpenAlex, Crossref, JSTOR, Cambridge Core, Project MUSE, PMC(건축·역사 논문 한정, 임상/의학 제외), *International Journal of Korean Art and Archaeology*(IJKAA), *Korea Journal*, *Journal of Korean Studies*, 영문 박사/석사 학위논문·단행본
4. **영문 문화유산 공식 DB 및 영자지 역사 기사 (`en_heritage_media`)**: Korea Heritage Service(국가유산청 영문), Seoul Metropolitan Government / Seoul Museum of History 영문, *The Korea Times*(Robert Neff 등 역사 칼럼), *The Korea Herald*, *Korea JoongAng Daily*, *KBS World*

## 3. 필드 명세표 (스탑훅 #3 데이터 정합성 기준)
| 필드명 | 출처 | 가공 방법 | 허용하지 않는 것 |
|---|---|---|---|
| `record_id` | 의미 기반 고유 슬러그 | `en_<topic>_<slug>` 생성 | 순차 숫자 패턴 |
| `topic` | 내용 분류 | `daehan_hospital` \| `yeonghuijeon` \| `both_site_connection` | 의학·임상 주제 혼입 |
| `category` | 사료 유형 분류 | `en_primary_text` \| `en_archive_visual` \| `en_academic_history` \| `en_heritage_media` | 임의 분류 |
| `title` | 원본 영문 페이지·서지·소장품 제목 | 직접 확인한 영문 원제 그대로 복사 (필요시 괄호 한글 병기) | 임의 창작 제목 |
| `date_or_period` | 원문 발행일·촬영일·대상 시기 | 원문 기재 연월일·시기 그대로 기재 | 미확인 연도 추정 |
| `era_ids` | 7시대 체계 (+0기 조선) | 관련 시대 정수 배열 (`[0]`~`[7]`) | 무관 시대 추가 |
| `spatial_anchor` | 연건동·대한의원·영희전 지명/건물 | 원문이 지시하는 실존 건물·구역명 | 허위 공간 매핑 |
| `target_building_ids` | `viewer/data/buildings.json` 실존 id | 실존 id 배열 (영희전 구역 이전 전 남부 훈도방 시기는 `[]` 허용하되 `map_alignment_notes`에 명시) | 미존재 id 기재 |
| `summary` | 직접 열람한 원문 텍스트·메타데이터 | 확인된 사실만 2~4문장 한국어 평서문 요약 | 미확인 내용 추정·과장 |
| `key_excerpt_or_fact` | 원문 영문 직접 발췌 | 직접 확인한 영문 구절 또는 실측 서지/도판 사실 | 미열람 인용문 위조 |
| `source_title` | 원본 출처·간행물·컬렉션명 | 원문 페이지 확인 명칭 그대로 복사 | 임의 축약·변경 |
| `source_institution` | 소장·발행 기관 또는 저자/매체 | 확인된 기관·출판사·매체명 기재 | 미확인 기관 추정 |
| `source_url` | 실제 접속·응답 확인한 공식/영구 URL | HTTP 200 또는 리다이렉트 최종 검증 URL 복사 | 가짜/미검증 URL, 리다이렉트 래퍼 URL |
| `language` | 원문 언어 | `en` (또는 `en/ko` 병기) | 한국어·일본어 전용 자료 혼입 |
| `verification_method` | 검증 경로 | `api_direct_fetch` \| `web_direct_fetch` \| `browser_verified` | 미검증 추측 |
| `rights_and_usage` | 원문 기재 권리 표시 | 퍼블릭도메인·CC·오픈액세스·저작권 보호 구분 기재 | 임의 권리 단정 |
| `exclusion_check` | 의학정보 배제 확인 | 서울대 의대 임상/의학정보 아님을 명시 | 의학 논문 통과 |

## 4. 검증 절차
- `contents_staging_english/staged_data.json`에 스테이징 작성 후 `verify_data.py` + 독립 URL/원문 실존성 교차검증 스크립트 실행
- 스탑훅 #1~#FINAL을 3회 연속(`verify_round_1.md`, `verify_round_2.md`, `verify_round_3.md`) ALL PASS 후에만 `contents/english/`로 확정 이관
- 열람 불가·페이월·URL 오류·서울대 의대 의학정보 해당 항목은 `excluded_or_unverified` 목록으로 분리 보고
