# peaks.py map z x0 x1 [halflen] : horizontal transect at z (median over z+-halflen), list dark peaks x
# or: peaks.py map --v x z0 z1 [halflen]: vertical transect at x
import sys, numpy as np
from PIL import Image
k=sys.argv[1]
im=np.asarray(Image.open(f'viewer/assets/maps/map_{k}.jpg').convert('L'),dtype=float)
if sys.argv[2]=='--v':
    x=float(sys.argv[3]);a=float(sys.argv[4]);b=float(sys.argv[5]);hl=float(sys.argv[6]) if len(sys.argv)>6 else 3
    u0=int((x-hl+480)*2);u1=int((x+hl+480)*2);v0=int((a+440)*2);v1=int((b+440)*2)
    pr=255-np.median(im[v0:v1,u0:u1+1],axis=1); coord=lambda i:a+i/2
else:
    z=float(sys.argv[2]);a=float(sys.argv[3]);b=float(sys.argv[4]);hl=float(sys.argv[5]) if len(sys.argv)>5 else 3
    v0=int((z-hl+440)*2);v1=int((z+hl+440)*2);u0=int((a+480)*2);u1=int((b+480)*2)
    pr=255-np.median(im[v0:v1+1,u0:u1],axis=0); coord=lambda i:a+i/2
pr=np.convolve(pr,[.25,.5,.25],mode='same')
out=[]
for i in range(1,len(pr)-1):
    if pr[i]>=pr[i-1] and pr[i]>=pr[i+1]:
        lo=max(0,i-5);hi=min(len(pr),i+6)
        if pr[i]-pr[lo:hi].min()>15 and pr[i]>90: out.append(f'{coord(i):.1f}({int(pr[i])})')
print(' '.join(out))
