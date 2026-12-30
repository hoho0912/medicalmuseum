# 지도별 도로 자료

뷰어의 도로 표시는 지도에서 어디가 길인지 알아보게 하는 반투명한 색입니다. 지도 17종마다 길 자료가 따로 있고, 그 지도에 그려진(보이는) 길만 넣습니다. 지도에서 길이 끊기거나 없으면 표시도 끊기거나 없습니다(2026-12-30 사용자 말씀).

## 고치는 차례
1. 읽은 점은 `seeds/<지도키>.json`에 있습니다. 길 1개가 1줄입니다.
2. `/usr/bin/python3 scripts/early_roads/trace_roads.py trace <지도키>` — 지도에서 길의 양쪽 선을 찾아 가운데와 자리마다의 폭을 맞추고 `roads_*.json`을 씁니다. 방식(two·one·fill·keep)과 점선(`"line": "dashed"`) 적는 법은 그 파일 머리말에 있습니다.
3. `trace_roads.py sheet <지도키> x0 z0 x1 z1 <출력.jpg> [px/m]` — 겹친 그림을 열어 확인합니다. `--raw`는 지도만, `--ids`는 길 이름표입니다.
4. `/usr/bin/python3 scripts/early_roads/merge_into_vectors.py --only <꼬리표>` — 뷰어 자료(`viewer/data/vectors.json`)에 넣습니다.

지도 그림을 바꾸거나 옮기면 그 지도의 길도 1번부터 다시 합니다. 0기 길을 고치면 `/usr/bin/python3 scripts/build_madeungsan_1906_overlay.py`도 다시 돌립니다(땅 쓰임새 색칠이 길과 맞닿아 있습니다).

색과 폭 등급은 `viewer/js/app.js`의 `ROAD_CLASSES`에 있고, 화면의 색 안내는 `viewer/index.html`의 `road-legend`에 있습니다. 하나를 고치면 다른 하나도 고칩니다.

`fit_to_map.py`는 `trace_roads.py`가 지도 읽는 부분을 가져다 씁니다. `build_roads_1913.py`·`compose_1913.py`와 `roads_1913_cadastral.json`·`roads_1916_inner.json`·`roads_era1～3.json`, `work*/`는 앞 방식의 기록이고 돌리지 않습니다. 돌리면 지금 자료를 덮어씁니다.

## 좌표
- 뷰어 월드 좌표(m), X 동쪽+, Z 남쪽+.
- 지도 그림은 1600×880m를 덮고 왼쪽 위가 (-480, -440)입니다.
