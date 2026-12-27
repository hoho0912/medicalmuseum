"""Aid: flood-fill blank (unlined) space from seed points to reveal the connected road-band network.
usage: /usr/bin/python3 roadmask.py x0 z0 x1 z1 out.jpg seedx,seedz [seedx,seedz ...]
"""
import sys
import numpy as np
from PIL import Image, ImageFilter
from collections import deque
x0,z0,x1,z1=map(float,sys.argv[1:5]); out=sys.argv[5]
seeds=[tuple(map(float,s.split(','))) for s in sys.argv[6:]]
im=Image.open('viewer/assets/maps/map_'+__import__('os').environ.get('MAP','1936_parcel')+'.jpg').convert('RGB')
box=tuple(int(v) for v in ((x0+480)*2,(z0+440)*2,(x1+480)*2,(z1+440)*2))
c=im.crop(box)
a=np.asarray(c).astype(int)
r,g,b=a[...,0],a[...,1],a[...,2]
lum=(r+g+b)/3
bg=np.median(lum)
dark=(lum<bg-45)|((g>r+3)&(g>b+3))   # lines/text/hatch and green stream
dm=Image.fromarray((dark*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
dark=np.asarray(dm)>0
H,W=dark.shape
fill=np.zeros_like(dark)
q=deque()
for sx,sz in seeds:
    u=int((sx-x0)*2); v=int((sz-z0)*2)
    if 0<=u<W and 0<=v<H and not dark[v,u]: fill[v,u]=True; q.append((v,u))
    else: print('seed on line',sx,sz)
while q:
    v,u=q.popleft()
    for dv,du in ((1,0),(-1,0),(0,1),(0,-1)):
        nv,nu=v+dv,u+du
        if 0<=nv<H and 0<=nu<W and not fill[nv,nu] and not dark[nv,nu]:
            fill[nv,nu]=True; q.append((nv,nu))
o=a.copy()
o[fill]=(o[fill]*0.45+np.array([255,40,40])*0.55).astype(int)
import math,os
from PIL import ImageDraw, ImageFont
SC=float(os.environ.get('SC','3'))
img=Image.fromarray(o.astype(np.uint8)).resize((int((x1-x0)*SC),int((z1-z0)*SC)))
d=ImageDraw.Draw(img,'RGBA');f=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',12)
for x in range(int(math.ceil(x0/10)*10),int(x1)+1,10):
    px=(x-x0)*SC; d.line([(px,0),(px,img.height)],fill=(0,0,255,60) if x%50 else (0,0,255,140))
    if x%50==0: d.text((px+2,2),str(x),fill=(0,0,200),font=f)
for z in range(int(math.ceil(z0/10)*10),int(z1)+1,10):
    py=(z-z0)*SC; d.line([(0,py),(img.width,py)],fill=(0,0,255,60) if z%50 else (0,0,255,140))
    if z%50==0: d.text((2,py+2),str(z),fill=(0,0,200),font=f)
img.save(out,quality=88)
print('filled px',fill.sum())
