# band.py map x0 x1 z0 z1 step : for each z, list light runs (>=4m) in horizontal profile (median over +-2m in z)
import sys, numpy as np
from PIL import Image
k=sys.argv[1]; x0,x1,z0,z1,st=map(float,sys.argv[2:7])
im=np.asarray(Image.open(f'viewer/assets/maps/map_{k}.jpg').convert('L'),dtype=float)
z=z0
while z<=z1:
    v0=int((z-2+440)*2);v1=int((z+2+440)*2);u0=int((x0+480)*2);u1=int((x1+480)*2)
    pr=np.percentile(im[v0:v1+1,u0:u1],25,axis=0)
    thr=np.percentile(pr,60)-25
    light=pr>thr
    runs=[];i=0
    while i<len(light):
        if light[i]:
            j=i
            while j<len(light) and light[j]: j+=1
            if (j-i)/2>=4: runs.append(f'{x0+i/2:.0f}..{x0+j/2:.0f}')
            i=j
        else: i+=1
    print(f'z={z:.0f}: '+' '.join(runs))
    z+=st
