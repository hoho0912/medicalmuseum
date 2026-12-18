# 3기 도로 중심선 — 구역 작업 지침 (공통)

작업 폴더: /Users/hosan_korea/Work/projects/youtube/daehan_uiwon (명령은 이 폴더에서 실행). 폴더 지침 GEMINI.md를 따릅니다.
먼저 scripts/early_roads/README.md를 읽으세요.

## 하지 말 것
- viewer/ 아래 파일, vectors.json, build 스크립트, scripts/early_roads/ 안 기존 파일을 고치지 않습니다. 서버·브라우저 작업을 하지 않습니다.
- 지도에서 확인 못 한 길을 지어내지 않습니다. 이름(name)은 지도에 인쇄된 경우만 그 글자 그대로, 아니면 빈 문자열. 현대 도로명 금지.
- 다른 구역 파일을 고치지 않습니다. 결과는 자기 part 파일 하나에만 씁니다.

## 좌표
- 뷰어 월드 좌표(m), X 동쪽+, Z 남쪽+. 텍스처 3200×1760px = 1600×880m, 화소 (u,v) → x=-480+u/2, z=-440+v/2.
- 기준 지도: viewer/assets/maps/map_1936_parcel.jpg (1936 지번구획입 대경성정도). 이 지도가 덮는 구역은 대략 x -480..870, z -300(위 가장자리는 x에 따라 -300..-260으로 휘어 있음)..440. 그 밖(북쪽, 동쪽 x>870)은 같은 텍스처 바탕의 회색 1922 경성도이며, 그 구역 길은 src=SRC_T로 적습니다.
- 지번 지도에서 길 = 번지 구획 사이의 빈 띠(두 줄 경계선 사이). 번지 숫자가 있는 구획 안은 길이 아닙니다. 굵은 선으로 둘린 구획 덩어리 사이 틈이 골목입니다. 町界는 주황 띠·점선으로 그려지며 그 자체는 길이 아닙니다(길 가운데를 따라가는 경우는 많음). 대학천은 황록색 좁은 띠(가운데 점선).
- 대한제국·식민지기 지도이므로 큰 구내(병원·학교·창경원)는 번지 숫자 없이 비어 있습니다. 그 안에서는 두 줄로 그려진 구내길만 길로 칩니다.

## 도구 (T = /Users/hosan_korea/Library/Application Support/orca/agy-sessions/6f26101c026647bc47914d12a9f93a99/brain/9fdc00f5-ff85-4954-9e30-27bc4eb5218d/scratch/tools, 경로에 공백이 있으니 따옴표로 감쌉니다)
- 확대: `python3 scripts/early_roads/crop.py 1936_parcel x0 z0 x1 z1 out.jpg 4 10 ac` (배율 px/m, 격자 m, ac=명암보정). 1922 구역은 지도키 1922_topo.
- 빈 띠 칠하기(골목 찾기 보조): `SC=3 /usr/bin/python3 "$T/roadmask.py" x0 z0 x1 z1 out.jpg 씨앗x,씨앗z ...` — 씨앗(이미 아는 길 위 점)에서 선에 막히지 않은 빈 칸을 빨갛게 칠합니다. 가는 빨간 띠 = 골목, 통째로 칠해진 번지 구획 = 경계선 틈으로 샌 것(길 아님). 1936 지도 전용. "seed on line"이 나오면 씨앗을 1~2m 옮깁니다. 반드시 /usr/bin/python3로 돌립니다(numpy).
- 선 위치 재기: `python3 "$T/prof.py" h <z> <x0> <x1> [문턱]` (z 고정 가로줄) / `v <x> <z0> <z1>` — 어두운 선 위치를 m로 출력. 글자에 걸리면 엉뚱한 값이 나오니 그림과 함께 씁니다. 1922 지도는 앞에 MAP=1922_topo.
- part 파일 → 확인용 JSON: `python3 "$T/build_part.py" <part.py> <out.json>` (핵심 큰길 core.json과 합쳐 줌)
- 겹쳐 확인: `python3 "$T/chk.py" <out.json> x0 z0 x1 z1 out.jpg 3 [지도키]` — 파란 중심선 + 주황 가장자리(±width/2). 주황선이 지도의 두 경계선에 붙고 파란선이 띠 가운데 오면 맞습니다. 목표 어긋남 3m 안.
- 그림은 read_file로 열어 직접 봅니다. 확인 그림은 scratch/checks/<구역>_*.jpg 로 저장합니다.

## part 파일 형식 (scratch/parts/<구역>.py)
```python
road("a_hosp_loop", "service", 5, [(-185,-26),(-170,-37), ...])          # id는 반드시 '<구역문자>_' 로 시작
road("e_topo_n1", "path", 2.5, [(...), ...], src=SRC_T)                    # 1922 지도에서 읽은 길
road("b_xxx", "tertiary", 5.5, [...], name="")                             # name은 인쇄된 경우만
```
- kind: primary(폭 8m 이상 큰길), secondary(6~8m), tertiary(5~6m), residential(골목 3~4.5m), service(구내길 3~5m), path(오솔길 2~3m). width는 지도에 그려진 띠 폭을 재서 적습니다(m).
- 점 간격: 곧은 길은 끝점만, 굽은 길은 10~20m마다. 길이 다른 길에 붙는 끝점은 그 길의 중심선 위에 둡니다(core.json 큰길 포함).
- 이미 core.json에 있는 큰길(창경원 앞 전차길 main_changgyeong_*, 원남동 동서 큰길 yulgok_w/e, 대학천 서쪽 큰길 stream_w)과 대학천·전차 궤도는 다시 넣지 않습니다. 어긋남이 보이면 보고만 합니다.
- 다른 구역과 경계에 걸친 길은 경계선까지(조금 넘겨도 됨) 그리고 보고에 "경계 걸침"으로 적습니다.

## 절차
1. 구역을 100~150m 칸으로 나눠 확대·빈 띠 칠하기로 길을 찾고 좌표를 읽습니다.
2. part 파일에 씁니다.
3. build_part → chk로 구역 전체를 칸별로 겹쳐 보고 어긋난 곳을 고칩니다. 겹쳐보기 확인을 최소 2회(고치기 전·후) 돌립니다.
4. 끝나면 부모에게 send_message로 짧은 평서문 보고: part 파일 경로, kind별 개수, 확인 그림 경로, 남은 어긋남·판단 못 한 곳(좌표로), 지도에 인쇄된 지명·길 이름이 있으면 글자와 위치(labels 후보).
