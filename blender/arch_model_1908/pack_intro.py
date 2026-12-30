#!/usr/bin/env python3
"""첫 페이지(viewer/intro)의 그림 8장을 블렌더에서 렌더링한 원본 PNG에서 만든다: pack_intro.py <원본 폴더> [<저장할 폴더>]
가리개(mask)는 창마다의 값이 번지지 않게 무손실로 저장한다. 렌더링하는 설정은 README.md 에 있다."""
import pathlib, sys
from PIL import Image, ImageFilter

SRC = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path(__file__).resolve().parents[2] / "viewer/intro"
OUT.mkdir(parents=True, exist_ok=True)
for name, q in (("amb", 80), ("sun1", 78), ("sun2", 78), ("sun3", 78), ("sun4", 78), ("sun5", 78), ("lights", 88)):
    Image.open(SRC / f"{name}.png").convert("RGB").resize((2208, 1242), Image.LANCZOS).save(OUT / f"{name}.webp", quality=q, method=6)
W, H = 1656, 931
r, g, b = Image.open(SRC / "mask.png").convert("RGB").split()
r = r.resize((W, H), Image.BOX).point(lambda v: v // 16 * 17)                                                       # 눈이 쌓이는 윗면
g = g.filter(ImageFilter.MaxFilter(3)).resize((W, H), Image.NEAREST).point(lambda v: 0 if v < 18 else v // 4 * 4)    # 창마다 켜지는 차례 (3px 최소 팽창으로 창살 보존)
b = b.resize((828, 465), Image.BICUBIC).resize((W, H), Image.BICUBIC)                                                # 카메라에서의 거리 (보행자 깊이 가림용 256단계 유지)
Image.merge("RGB", (r, g, b)).save(OUT / "mask.webp", lossless=True, quality=100, method=6)
