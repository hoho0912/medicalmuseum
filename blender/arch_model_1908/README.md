# 대한의원 설립 시기(1908～1909) 건축모형

- 장면 파일: `blender/daehan_arch_model_1908.blend`. 뷰어의 3D 모델(GLB)로 내보내는 파일이 아니어서 `blender/master_models.json`에는 넣지 않는다.
- 등고선 적층은 1:600 총독부의원 지형도 실측 원도(`scripts/terrain_sources/contour_1600_hires.json`)의 원래 간격인 **2척(0.606m)**으로 98～172척 38장을 쌓았다(유계 Cubic 보간 `cubic_bound=0.45`, 약한 평활화 `sigma=0.75`, 원도 12,181점 중앙값 수평 오차 0.043m).
- 건물은 `blender/`의 건물별 원본에서 가져와 재질만 모형용으로 바꾼 사본이다. 원본을 고쳐도 이 장면은 저절로 바뀌지 않는다.
- 2026-12-28에 다시 만든 모형의 렌더링 그림과 첫 페이지 원본 PNG는 구글 드라이브 `대한의원_작업기록/20261229_첫페이지_건축모형/`의 `전체.zip`(`out/arch_model_1908/`)에 있다. 광역 모형의 블렌더 원본 `daehan_arch_model_1908_wide.blend`(37MB, 저장소에 들어가지 않음)와 렌더링 원본도 같은 폴더에 있다.
- 그 앞 4척 간격 모형(2026-12-27)의 렌더링 그림과 첫 페이지 원본 PNG는 구글 드라이브 `대한의원_조사자료/06_3D모델링_지형/대한의원_건축모형_20261227/`의 `arch_model_daehan_20261227.zip`(첫 페이지 원본은 그 안의 `passes/`)과 `intro_20261227.zip`에 있다.

## 이 폴더의 파일

| 파일 | 하는 일 |
|---|---|
| `export_layer_svgs.py` · `contour_grid.py` | 1:600 지형도 원도 등고선에서 2척 판(`board_*.svg` 38장), 길 테두리(`road_*.svg` 25장, 1기 주 도로 3선 + 1916 부지평면도 기반 병원 서남 관사 구내길), 정문 연장 벽돌담(`wall_*.svg` 10장, 창경궁 앞 큰길 동쪽 경계 추종), 건물 자리(`placement_1908.json`), 판 높이 목록(`boards_1908.json`), 보행자 경로 높이(`walker_paths_1908.json`)를 만든다. `/usr/bin/python3`으로 돌린다 |
| `svg/` | 장면에 불러온 도면. 판 38장, 길 25장, 정문 연장 담장 10장. 1px = 0.0254/90 m |
| `pack_intro.py` | 렌더링한 PNG 8장을 `viewer/intro`의 WebP 8장으로 줄인다(`mask.webp` B채널은 256단계 깊이 가림용으로 유지) |

판을 다시 만들면 `walker_paths_1908.json`의 경로를 `viewer/intro/walkers.js`의 `PATHS`에 반영한다.

## 카메라

`Cam_A_Overview` 전경 · `Cam_B_Front` 본관과 병동 · `Cam_C_Top` 위에서 · `Cam_D_Layers` 부속의학교 · `Cam_Intro` 뷰어 첫 페이지

## 첫 페이지 원본 PNG를 렌더링하는 설정

`Cam_Intro`, 2400×1350, Cycles Metal GPU(adaptive sampling 0.02), 색 변환 Standard, 노출 0. `Window_Key`는 렌더링에서 끈다.

| 파일 | 하늘빛(World, 흰색) | `Intro_Sun` 방위·높이 | 그 밖 |
|---|---|---|---|
| `amb` | 1.0 | 끔 | 64샘플 |
| `sun1`～`sun5` | 0 | 88°·11°, 122°·24°, 180°·38°, 238°·24°, 272°·11° | 세기 3.0, 각지름 3.5°, 64샘플 |
| `lights` | 0 | 끔 | `Model_WindowPale` 발광 4.0(1, .60, .26), `Model_WindowCorridor` 발광 1.35(1, .54, .20), `Mat_ClockFace` 발광 2.8(1, .80, .52), 노출 -2, 160샘플 |
| `mask` | 0 | 끔 | 재질을 발광으로 바꿔 빨강 = 위를 향한 면(판·길·바닥은 0), 초록 = 창마다 다른 값(시계는 .12), 파랑 = 카메라에서의 거리(300～800m)를 적음. 색 변환 Raw, 노이즈 제거와 디더 끔, 16샘플 |

렌더링을 마치면 바꾼 설정을 되돌린다(`revert_mainfile`).
