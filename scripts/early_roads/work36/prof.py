import sys, statistics
from PIL import Image
# usage: prof.py h|v const a0 a1 [thr] -> dark/colored line positions along z=const (h) or x=const (v)
im=Image.open('viewer/assets/maps/map_'+__import__('os').environ.get('MAP','1936_parcel')+'.jpg').convert('RGB')
mode=sys.argv[1]; c=float(sys.argv[2]); a0=float(sys.argv[3]); a1=float(sys.argv[4])
thr=float(sys.argv[5]) if len(sys.argv)>5 else 40
def px(x,z): return im.getpixel((int(round((x+480)*2)), int(round((z+440)*2))))
vals=[]
a=a0
while a<=a1:
    vals.append((a, px(a,c) if mode=='h' else px(c,a))); a+=0.5
bg=statistics.median([sum(p)/3 for _,p in vals])
out=[];run=[]
for a,p in vals:
    r,g,b=p; d=bg-(r+g+b)/3; tag=''
    if g>r+3 and g>b+3: tag='G'
    elif r-b>60 and d>10: tag='O'
    if d>thr or tag: run.append((a,tag,int(d)))
    else:
        if run: out.append(run); run=[]
if run: out.append(run)
print(' | '.join(f"{r[0][0]:.1f}..{r[-1][0]:.1f}{''.join(sorted(set(t for _,t,_ in r)))}" for r in out))
