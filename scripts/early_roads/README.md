# 1~3기 도로 중심선 자료

뷰어 1~3기 화면에 도로 색을 입히기 위한 손 따라그림 자료입니다. 각 시대 기본 지도 텍스처(뷰어에 실제로 깔리는 그림)를 기준으로 그립니다.

| 파일 | 시대 | 기준 지도 텍스처 |
|---|---|---|
| `roads_era1.json` | 1기 1908 | `1908_blueprint`(대한의원 배치도, 병원 구역) + 바탕 `1922_topo` 중 1908년에 있던 길만 |
| `roads_era2.json` | 2기 1910–1923 | `1922_topo`(경성도 1:10,000) + `1916_site`(총독부의원 부지평면도, 병원 구역) |
| `roads_era3.json` | 3기 1924–1945 | `1936_parcel`(대경성정도 제5호) 덮인 구역, 그 밖은 바탕 `1922_topo` |

## 좌표
- 뷰어 월드 좌표(m), X 동쪽+, Z 남쪽+.
- 지도 텍스처는 3200×1760px = 1600×880m, 화소 (u, v) → x = -480 + u/2, z = -440 + v/2.

## JSON 형식
```json
{
  "era": 2,
  "baseMap": "1922_topo",
  "roads": [
    {"id": "r22_xxx", "name": "", "kind": "primary|secondary|tertiary|residential|service|path",
     "width": 8.0, "pts": [[x, z], ...], "source": "1922_topo 화면 따라그림"}
  ],
  "streams": [{"id": "s22_daehakcheon", "name": "대학천", "width": 6.0, "pts": [[x, z], ...]}],
  "labels": [{"id": "lbl22_xxx", "name": "...", "pos": [x, z], "kind": "major", "source": "..."}]
}
```

## 지도에 맞추기 (2026-12-22)
길은 지도에 그려진 양쪽 선의 가운데에 놓고, 폭은 두 선 사이로 정합니다.
1. 지도 그림을 바꾸거나 옮기면 그 지도의 `roads_*.json`을 다시 맞춥니다: `/usr/bin/python3 scripts/early_roads/fit_to_map.py <지도키> <씨앗 JSON> <출력 JSON>`
2. `overlay.py`로 겹친 그림을 만들어 원래 크기로 엽니다.
3. JSON에 `fittedMap`(지도 파일 이름)과 `fittedMapSha256`을 적고 `merge_into_vectors.py`로 넣습니다. `check_after_change.py`의 `roadsFitMap`이 시대 기본 지도와 도로가 짝이 맞는지, 도로를 맞춘 뒤 지도가 바뀌었는지를 봅니다.

길마다 `fitted`가 `edges`(두 선으로 맞춤)·`fill`(색칠된 길로 맞춤)·`keep`(지도에서 읽은 선 그대로)인지 적혀 있습니다.

## 도구
- 확대 잘라보기: `python3 scripts/early_roads/crop.py <지도키> <x0> <z0> <x1> <z1> <출력.jpg> [px/m] [격자m] [ac=명암보정]`
- 겹쳐보기: `python3 scripts/early_roads/overlay.py <지도키> <JSON> <x0> <z0> <x1> <z1> <출력.jpg> [px/m]`
- 시대 자료를 vectors.json에 넣기: `python3 scripts/early_roads/merge_into_vectors.py`
