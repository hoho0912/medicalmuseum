import json, math, sys
from PIL import Image, ImageDraw, ImageFont, ImageOps
# chk.py json x0 z0 x1 z1 out sc [map]
p=sys.argv[1]; x0,z0,x1,z1=map(float,sys.argv[2:6]); out=sys.argv[6]; sc=float(sys.argv[7]); k=sys.argv[8] if len(sys.argv)>8 else '1936_parcel'
im=Image.open(f'viewer/assets/maps/map_{k}.jpg').convert('RGB')
box=tuple(int(v) for v in ((x0+480)*2,(z0+440)*2,(x1+480)*2,(z1+440)*2))
c=ImageOps.autocontrast(ImageOps.grayscale(im.crop(box)),cutoff=2).convert('RGB')
W,H=int((x1-x0)*sc),int((z1-z0)*sc); c=c.resize((W,H),Image.LANCZOS)
d=ImageDraw.Draw(c,'RGBA'); f=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',12)
g=10
for x in range(int(math.ceil(x0/g)*g),int(x1)+1,g):
    px=(x-x0)*sc; d.line([(px,0),(px,H)],fill=(255,150,150,90) if x%50 else (255,0,0,140)); 
    if x%50==0: d.text((px+2,2),str(x),fill=(200,0,0),font=f)
for z in range(int(math.ceil(z0/g)*g),int(z1)+1,g):
    py=(z-z0)*sc; d.line([(0,py),(W,py)],fill=(255,150,150,90) if z%50 else (255,0,0,140));
    if z%50==0: d.text((2,py+2),str(z),fill=(200,0,0),font=f)
D=json.load(open(p,encoding='utf-8'))
items=[(r,(0,90,255)) for r in D['roads']]+[(s,(0,170,0)) for s in D['streams']]+[(t,(200,0,200)) for t in D.get('trams',[])]
for r,col in items:
    pts=r['pts']; w=r.get('width',1)/2
    P=[((x-x0)*sc,(z-z0)*sc) for x,z in pts]
    d.line(P,fill=col+(255,),width=2)
    for side in (1,-1):
        E=[]
        for i,(x,z) in enumerate(pts):
            a=pts[max(i-1,0)]; b=pts[min(i+1,len(pts)-1)]
            dx,dz=b[0]-a[0],b[1]-a[1]; L=math.hypot(dx,dz) or 1
            nx,nz=-dz/L*w*side,dx/L*w*side
            E.append(((x+nx-x0)*sc,(z+nz-z0)*sc))
        d.line(E,fill=(255,140,0,200),width=1)
    for q in P: d.ellipse([q[0]-2,q[1]-2,q[0]+2,q[1]+2],fill=col+(255,))
    m=P[len(P)//2]; d.text((m[0]+3,m[1]-12),r['id'][4:22],fill=col,font=f)
c.save(out,quality=85)
