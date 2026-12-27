# 대한의원 설립 시기(1908～1909) 건축모형

- 장면 파일: `blender/daehan_arch_model_1908.blend`. 뷰어의 3D 모델(GLB)로 내보내는 파일이 아니어서 `blender/master_models.json`에는 넣지 않는다.
- 건물은 `blender/`의 건물별 원본에서 가져와 재질만 모형용으로 바꾼 사본이다. 원본을 고쳐도 이 장면은 저절로 바뀌지 않는다.
- 큰 렌더링 그림과 첫 페이지의 원본 PNG는 외장 디스크 `T31/daehan_uiwon_보관_회차/dugong/out/`의 `arch_model_daehan_20261227`(첫 페이지 원본은 그 안의 `passes/`)과 `intro_20261227`에 있다.

## 이 폴더의 파일

| 파일 | 하는 일 |
|---|---|
| `export_layer_svgs.py` · `contour_grid.py` | 1:600 지형도 등고선에서 4척 판과 길 테두리 도면(`svg/`), 건물 자리(`placement_1908.json`)를 만든다. `/usr/bin/python3`으로 돌린다 |
| `svg/` | 장면에 불러온 도면. 판 19장, 길 13장. 1px = 0.0254/90 m |
| `pack_intro.py` | 렌더링한 PNG 8장을 `viewer/intro`의 그림으로 줄인다 |

판을 다시 만들면 `viewer/intro/walkers.js`의 `PATHS`(사람이 다니는 길의 높이)도 판의 윗면에 맞춰 고친다.

## 카메라

`Cam_A_Overview` 전경 · `Cam_B_Front` 본관과 병동 · `Cam_C_Top` 위에서 · `Cam_D_Layers` 부속의학교 · `Cam_Intro` 뷰어 첫 페이지

## 첫 페이지 원본 PNG를 렌더링하는 설정

`Cam_Intro`, 2400×1350, Cycles 96샘플, 색 변환 Standard, 노출 0. `Window_Key`는 렌더링에서 끈다.

| 파일 | 하늘빛(World, 흰색) | `Intro_Sun` 방위·높이 | 그 밖 |
|---|---|---|---|
| `amb` | 1.0 | 끔 | |
| `sun1`～`sun5` | 0 | 88°·11°, 122°·24°, 180°·38°, 238°·24°, 272°·11° | 세기 3.0, 각지름 3.5° |
| `lights` | 0 | 끔 | `Model_WindowPale` 발광 5.0(1, .60, .26), `Mat_ClockFace` 발광 3.0(1, .80, .52), 노출 -2, 256샘플 |
| `mask` | 0 | 끔 | 재질을 발광으로 바꿔 빨강 = 위를 향한 면(판과 바닥은 0), 초록 = 창마다 다른 값(시계는 .12), 파랑 = 카메라에서의 거리(300～800m)를 적음. 색 변환 Raw, 노이즈 제거와 디더 끔 |

렌더링을 마치면 바꾼 설정을 되돌리고 저장한다.
