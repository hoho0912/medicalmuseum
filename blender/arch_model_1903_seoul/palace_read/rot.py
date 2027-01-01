"""기울어진 건물에서 글자가 선에 닿아 놓친 칸을, 그림을 그 기울기로 돌려 다시 찾는다."""
import numpy as np, cv2, json, sys
from shapely.geometry import Polygon
from shapely.strtree import STRtree
from concurrent.futures import ThreadPoolExecutor
cv2.setNumThreads(1)
D=np.load('out/palace_kan/ink.npy',mmap_mode='r'); H,W=D.shape
C=json.load(open('out/palace_kan/cells.json')); P=[Polygon(c['q']) for c in C]; T=STRtree(P)
S=2200; TL=[(x,y) for y in range(15600,30000,S) for x in range(0,W,S)]; AN=[-33,-27,-21,-17,-13,-8,-4,4,8,13,17,21,27,33]
def one(t):
    x0,y0=t; M=250; ox,oy=max(0,x0-M),max(0,y0-M); d=np.asarray(D[oy:y0+S+M,ox:x0+S+M]); h,w=d.shape; out=[]
    if (d>40).mean()<.004: return out
    for an in AN:
        A=cv2.getRotationMatrix2D((w/2,h/2),an,1); c,s=abs(A[0,0]),abs(A[0,1]); nw,nh=int(h*s+w*c),int(h*c+w*s); A[0,2]+=nw/2-w/2; A[1,2]+=nh/2-h/2; I=cv2.invertAffineTransform(A)
        r=cv2.warpAffine(d,A,(nw,nh),flags=cv2.INTER_LINEAR); near=cv2.dilate((r>28).astype(np.uint8),np.ones((5,5),np.uint8))
        for th in (30,45):
            e=cv2.dilate((r>th).astype(np.uint8),np.ones((2,2),np.uint8)); ink=cv2.morphologyEx(e,cv2.MORPH_OPEN,np.ones((1,30),np.uint8))|cv2.morphologyEx(e,cv2.MORPH_OPEN,np.ones((30,1),np.uint8)); ink=cv2.dilate(ink,np.ones((5,5),np.uint8))
            n,lab,st,_=cv2.connectedComponentsWithStats(1-ink,connectivity=4)
            for i in range(1,n):
                x,y,ww,hh,ar=st[i]
                if not(38<=min(ww,hh) and max(ww,hh)<=125 and ar>.88*ww*hh): continue
                q=np.array([[x-3,y-3],[x+ww+3,y-3],[x+ww+3,y+hh+3],[x-3,y+hh+3]],float)
                sd=[np.mean([near[min(nh-1,max(0,int(v))),min(nw-1,max(0,int(u)))] for u,v in np.linspace(q[k],q[(k+1)%4],24)[2:-2]]) for k in range(4)]
                if min(sd)<.7: continue
                b=r[y+8:y+hh-8,x+8:x+ww-8]
                if b.size==0 or (b>38).mean()<.025: continue          # 글자가 있는 칸만
                g=q@I[:,:2].T+I[:,2]+[ox,oy]; cc=g.mean(0)
                if x0<=cc[0]<x0+S and y0<=cc[1]<y0+S: out.append((np.mean(sd),g))
    return out
with ThreadPoolExecutor(5) as ex: R=[o for r in ex.map(one,TL) for o in r]
R.sort(key=lambda t:-t[0]); N=[]
for f,g in R:
    p=Polygon(g)
    if any(P[j].intersection(p).area>.12*min(p.area,P[j].area) for j in T.query(p)): continue
    if any(z.intersection(p).area>.12*min(p.area,z.area) for z in N): continue
    N.append(p)
json.dump([[[round(float(v),1) for v in q] for q in list(p.exterior.coords)[:4]] for p in N],open('out/palace_kan/cells_rot.json','w')); print('더 찾은 칸',len(N))
