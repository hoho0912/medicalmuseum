#!/usr/bin/env python3
"""광역 첫 페이지(viewer/intro/wide)의 그림 8장을 블렌더 렌더링 PNG에서 만든다.
사용법: /usr/bin/python3 -B blender/arch_model_1908_wide/pack_wide_intro.py [<원본 폴더>] [<저장 폴더>]
"""
import pathlib
import sys
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/arch_model_1908_wide/passes"
OUT = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "viewer/intro/wide"
OUT.mkdir(parents=True, exist_ok=True)

for name, q in (("amb", 82), ("sun1", 80), ("sun2", 80), ("sun3", 80), ("sun4", 80), ("sun5", 80), ("lights", 88)):
    p = SRC / f"{name}.png"
    out_p = OUT / f"{name}.webp"
    Image.open(p).convert("RGB").resize((2208, 1242), Image.LANCZOS).save(out_p, quality=q, method=6)
    print(f"Packed {out_p.name}: {out_p.stat().st_size / 1024:.1f} KB")

W, H = 1656, 931
r, g, b = Image.open(SRC / "mask.png").convert("RGB").split()
r = r.resize((W, H), Image.BOX).point(lambda v: v // 16 * 17)
g = g.filter(ImageFilter.MaxFilter(3)).resize((W, H), Image.NEAREST).point(lambda v: 0 if v < 18 else v // 4 * 4)
b = b.resize((828, 465), Image.BICUBIC).resize((W, H), Image.BICUBIC)
out_m = OUT / "mask.webp"
Image.merge("RGB", (r, g, b)).save(out_m, lossless=True, quality=100, method=6)
print(f"Packed {out_m.name}: {out_m.stat().st_size / 1024:.1f} KB")
