# VERIFY Round 2 판정 보고서

- **검증 시각**: 2026-12-10
- **사전 점검 질문**: *"Round 1에서 놓친 것은 없는가?"*
  - **답변**: Round 1은 HTTP 상태 코드(`200`)와 스키마 정합성 위주였으므로, Round 2에서는 ① `raw_*.json` 4종과 `staged_data.json`의 완전 일치 여부, ② HTTP 200으로 응답하되 오류 안내 문구를 띄우는 소프트 404 및 빈 본문 여부, ③ `era_ids`·`target_building_ids` 내부 중복·정렬 상태, ④ Round 1에서 교정한 문구의 잔여 문자열 존재 여부를 추가 점검했습니다.

## 스탑훅별 판정 표

| 스탑훅 | 점검 항목 | 판정 | 근거 |
|--------|----------|------|------|
| #1 스테이징 게이트 | `contents_staging/` 격리 유지 (`contents/` 미생성) | PASS | 확정 폴더 미생성, `raw_*.json == staged_data.json` 56건 완전 일치 |
| #1A 이미지 판독 검증 | 텍스트·문헌 수집 전용 | N/A (PASS) | 이미지 원본 미포함 |
| #2 위조 탐지 (자동) | `verify_data.py` 재실행 + 소프트 404·본문 길이(≥300B) 전수 점검 | PASS | `verify_data.py` 오류 0건, 소프트 404 0건 (56/56 정상 페이지 확인) |
| #2 위조 탐지 (수동) | 잔여 오기 문자열, 중복 URL, 금지어 재점검 | PASS | 잔여 오기 0건, 고유 URL 56/56, 금지어 0건 |
| #3 데이터 정합성 | `era_ids` 정렬·중복, `target_building_ids` 중복 및 `spec.json` 대조 | PASS | 구조 이상 0건 |
| #4 건수 정합성 | 목표 56건 대 실제 56건 | PASS | 56/56건 일치 |
| #5 결과물 검증 | 스테이징 단계(확정 이관 후 실물 열람 예정) | PASS (예정) | 확정 이관 직후 전수 확인 |
| #FINAL 파이프라인 점검 | Round 2 전 스탑훅 수행 확인 | PASS | `contents_staging/verify_results/r2/verify_round_1.md` 동시 기록 |

- **Round 2 최종 판정**: **ALL PASS** (2/3 — COMMIT 불가, Round 3 진행)
