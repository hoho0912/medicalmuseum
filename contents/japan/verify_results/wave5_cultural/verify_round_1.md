# VERIFY Round 1 검증 보고서 (Wave 5 일본 미발굴 문화콘텐츠)

- **검증 일시**: 2026-12-11
- **검증 대상**: `contents_staging_jp_cultural/staged_data.json` (**22건 확정**, 초기 최소 목표 16건 → 4축 실물 발굴 23건 → 도심 참고 영상 `jp_media_video_nfaj_keijo_dayori_1932` 분리 후 22건 정합)
- **명세 기준**: `contents_staging_jp_cultural/spec.json` (26개 필수 필드)

## 1. 초기 Round 1 실패·감사 이력 (리셋 전)
1. 초기 `verify_data.py` 실행(23건 vs 목표 16건): 스탑훅 `#2`·`#3` 통과, `#4` FAIL (`건수 초과: 7건 초과`).
2. 독립 아카이브 감사관(`audit_report.json`) 점검: **8 PASS · 12 MINOR_FIX · 3 FAIL**:
   - FAIL 3건: `390109`(좌우 반전 인쇄 도판 미식별), `40105`(2매 병치 합성 엽서의 기하학적 방위 서술 오류), `14893`(상단 중앙 박스 실물 원문 `「朝鮮京城」` 오독).
   - MINOR_FIX 12건: `nfaj_1932` 직접 촬영지 구분, `14884` 해상도 `1600×1019 px`·`동숭정 199`·`w776794476`, `20067` 추정 표기, `juntendo_sato_uniform_portrait` 전시 웹 오기 `1918` 주석, `keijo_prep_song_1930` 루비 후리가나 교정, `yamashita_1916` 판권기 `1916-10-20`, `matano_1909` `11~12코마` 구분, `kankoku_boeki_1908` 흑점 `35·14·28·10·6`·`景慕宮·敦化門` 정정, `jjhp_2018` `1918년 입학·1회 졸업`, 금지어(`절대`·`필수`·`전면`) 순화, `downloads/` 보조 파일 5건 `downloads_aux_colophons/`로 분리.
3. 위 수정 및 `jp_media_video_nfaj_keijo_dayori_1932`의 `urban_context_references.json` 분리를 완료하고 Round 1부터 재실행.

## 2. 재실행 스탑훅 판정표 (Round 1)
| 스탑훅 | 검증 항목 | 결과 | 근거 및 수치 |
|---|---|---|---|
| `#1` | 스테이징 게이트 | **PASS** | 전건 `contents_staging_jp_cultural/staged_data.json` 및 `downloads/` 스테이징 보관 |
| `#1A` | 이미지 판독 검증 | **PASS** | 12개 로컬 PDM 이미지 + 사토 흉상 줌(`從六位 古茂田 敬太郎 撰`·`堅貞所以悠久也`) + 후쿠오카 `14893` 줌(`PROFIL OF KOREA`·`朝鮮京城`) 직접 열람, `(??)` 0건 |
| `#2` | 위조 탐지 (자동+수동) | **PASS** | `verify_data.py` `#2_auto`·`#2_heuristic` 0건 오류, URL 22/22 고유·HTTP 200, ID·원판 중복 0건 |
| `#3` | 데이터 정합성 | **PASS** | `spec.json` 26개 필수 필드·허용 외 제작 방식 0건, 금지어 0건 |
| `#4` | 건수 정합성 | **PASS** | 목표 22건 = 실제 검증 통과 22건 |
| `#5` | 결과물 검증 | *COMMIT 후 수행* | 이관 뒤 실물 파일·링크 열람 검증 예정 |
| `#FINAL` | 파이프라인 수행 | **PASS** | `verify_data.py` Round 1 `ALL PASS` (문제 0건) |
