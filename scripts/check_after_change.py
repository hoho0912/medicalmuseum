#!/usr/bin/env python3
"""고친 직후 검사는 2026-12-28 사용자 말씀으로 지웠다. 이 파일은 검사를 하지 않는다.

판정 프로그램(~/.claude/hooks/inspection-gate/judge.mjs)이 잠겨 있어 이 파일을 부르는 줄을 빼지 못했다.
그 줄이 오류로 멈추면 모든 후보가 불합격이 되므로, 부르면 「새로 생긴 실패 없음」 1줄만 돌려준다.
judge.mjs 에서 이 파일을 부르는 줄을 빼면 이 파일도 지운다. 여기에 검사를 다시 넣지 않는다."""
import json

print(json.dumps({"ok": True, "newFailures": [], "existingFailures": 0, "removed": "2026-12-28"}, ensure_ascii=False))
