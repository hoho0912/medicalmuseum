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

## 도구
- 확대 잘라보기: `python3 scripts/early_roads/crop.py <지도키> <x0> <z0> <x1> <z1> <출력.jpg> [px/m] [격자m] [ac=명암보정]`
- 겹쳐보기: `python3 scripts/early_roads/overlay.py <지도키> <JSON> <x0> <z0> <x1> <z1> <출력.jpg> [px/m]`
- 시대 자료를 vectors.json에 넣기: `python3 scripts/early_roads/merge_into_vectors.py`
