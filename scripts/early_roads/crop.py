import sys
from PIL import Image, ImageDraw, ImageFont, ImageOps
# usage: crop.py layer x0 z0 x1 z1 out [scale px per m] [grid m] [autocontrast]
k,x0,z0,x1,z1,out=sys.argv[1],*map(float,sys.argv[2:6]),sys.argv[6]
sc=float(sys.argv[7]) if len(sys.argv)>7 else 2.0
g=int(sys.argv[8]) if len(sys.argv)>8 else 20
ac=len(sys.argv)>9 and sys.argv[9]=='ac'
im=Image.open(f'viewer/assets/maps/map_{k}.jpg').convert('RGB')
box=tuple(int(v) for v in ((x0+480)*2,(z0+440)*2,(x1+480)*2,(z1+440)*2))
c=im.crop(box)
if ac: c=ImageOps.autocontrast(ImageOps.grayscale(c),cutoff=2).convert('RGB')
W=int((x1-x0)*sc);H=int((z1-z0)*sc)
c=c.resize((W,H),Image.LANCZOS)
d=ImageDraw.Draw(c)
f=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',13)
import math
for x in range(int(math.ceil(x0/g)*g),int(x1)+1,g):
    px=(x-x0)*sc; d.line([(px,0),(px,H)],fill=(255,0,0) if x%100==0 else (255,120,120),width=1); d.text((px+2,2),str(x),fill=(220,0,0),font=f)
for z in range(int(math.ceil(z0/g)*g),int(z1)+1,g):
    py=(z-z0)*sc; d.line([(0,py),(W,py)],fill=(255,0,0) if z%100==0 else (255,120,120),width=1); d.text((2,py+2),str(z),fill=(220,0,0),font=f)
c.save(out,quality=88)
