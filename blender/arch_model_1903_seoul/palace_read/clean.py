"""찾은 칸을 정리한다: 빠진 칸을 이웃 칸에서 이어 찾고, 마당·글자·계단을 뺀다."""
import numpy as np, cv2, json
from PIL import Image
from shapely.geometry import Polygon
from shapely.strtree import STRtree
Image.MAX_IMAGE_PIXELS=None; cv2.setNumThreads(4)
SRC='/Users/hosan_korea/Downloads/GK09980_00_IL_0001_9999.jpg'
a=np.asarray(Image.open(SRC).convert('RGB'))
import os
if os.path.exists('out/palace_kan/ink.npy'): D=np.load('out/palace_kan/ink.npy')
else:
    H,W=a.shape[:2]; D=np.zeros((H,W),np.uint8)
    for y in range(0,H,2500):
        s=slice(max(0,y-80),min(H,y+2580)); R,G=a[s,:,0].astype(np.float32),a[s,:,1].astype(np.float32)
        dr=lambda V: cv2.GaussianBlur(cv2.dilate(V,np.ones((15,15))),(0,0),20)-V
        d=dr(R); d=np.clip(d-2*np.maximum(0,dr(G)-d-3),0,255).astype(np.uint8); o=y-s.start; D[y:min(H,y+2500)]=d[o:o+min(2500,H-y)]
    np.save('out/palace_kan/ink.npy',D)
H,W=D.shape; near=cv2.dilate((D>30).astype(np.uint8),np.ones((5,5),np.uint8)); core=(D>38).astype(np.uint8)
def on(p,q,n=24):
    t=np.linspace(0,1,n)[2:-2,None]; s=np.round(p*(1-t)+q*t).astype(int); s[:,0]=s[:,0].clip(0,W-1); s[:,1]=s[:,1].clip(0,H-1); return near[s[:,1],s[:,0]].mean()
def inside(q,k=.62):                                            # 칸 안쪽의 먹(글자) 비율
    c=q.mean(0); r=(q-c)*k+c; x,y=np.floor(r.min(0)).astype(int); X,Y=np.ceil(r.max(0)).astype(int); m=np.zeros((Y-y+1,X-x+1),np.uint8); cv2.fillPoly(m,[np.round(r-[x,y]).astype(np.int32)],1); b=core[y:Y+1,x:X+1]; m=m[:b.shape[0],:b.shape[1]]; return (b*m).sum()/max(1,m.sum())
C=[np.array(c['q'],float) for c in json.load(open('out/palace_kan/cells_raw.json'))]
def order(q):                                                   # 시계 방향, 가장 긴 가로변부터
    u,v=q[1]-q[0],q[2]-q[1]; return q if u[0]*v[1]-u[1]*v[0]>0 else q[::-1]
C=[order(q) for q in C]; S=lambda q:(np.hypot(*(q[1]-q[0])),np.hypot(*(q[2]-q[1])))
def ok_size(q): s=S(q); return 20<min(s)<130 and max(s)<245
inner=[inside(q) for q in C]
# 마당: 글자가 없고 큰 네모
K=[]
for q,i in zip(C,inner):
    s=S(q); lo,hi=min(s),max(s)
    if i<.004 and (lo>100 or hi>150 or lo*hi>9800): continue
    K.append(q)
C=K
for it in range(6):                                             # 이웃 칸에서 이어 찾기
    P=[Polygon(q) for q in C]; T=STRtree(P); new=[]
    NP=[]
    for q in C:
        s=S(q)
        if min(s)<40 or max(s)>125: continue
        for e in range(4):
            u,v=q[e],q[(e+1)%4]; n=q[e]-q[(e+3)%4]; L=np.hypot(*n); n/=L; best=None
            for h in np.arange(max(46,L*.72),min(100,L*1.35),2.):
                r=np.array([u,v,v+n*h,u+n*h]); f=[on(r[1],r[2]),on(r[2],r[3]),on(r[3],r[0])]
                if min(f)>.62 and (best is None or np.mean(f)-abs(h-L)*.001>best[0]): best=(np.mean(f)-abs(h-L)*.001,r)
            if best is None: continue
            r=order(best[1]); p=Polygon(r)
            if r.min()<0 or r[:,0].max()>=W or r[:,1].max()>=H: continue
            if any(P[j].intersection(p).area>.12*min(p.area,P[j].area) for j in T.query(p)): continue
            if any(p.intersection(z).area>.12*p.area for z in NP): continue
            if inside(r)<.02: continue                            # 글자가 있는 칸만 이어 찾는다
            new.append(r); NP.append(p)
    print('이어 찾은 칸',len(new)); C+=new
    if not new: break
# 무리: 맞닿은 칸끼리
P=[Polygon(q) for q in C]; T=STRtree(P); par=list(range(len(C)))
def root(i):
    while par[i]!=i: par[i]=par[par[i]]; i=par[i]
    return i
for i,p in enumerate(P):
    b=p.buffer(5)
    for j in T.query(b):
        if j>i and b.intersection(P[j]).area>5*18: par[root(j)]=root(i)
G={}
for i in range(len(C)): G.setdefault(root(i),[]).append(i)
out=[];gid=0
for g,ii in sorted(G.items(),key=lambda t:(P[t[1][0]].centroid.y//400,P[t[1][0]].centroid.x)):
    big=[i for i in ii if min(S(C[i]))>=44 and max(S(C[i]))<200]; ink=[inside(C[i]) for i in ii]
    if not big: continue
    if len(ii)==1 and ink[0]<.03: continue
    for i in ii: out.append(dict(q=[[round(float(v),1) for v in p] for p in C[i]],g=gid,t=round(float(inside(C[i])),3)))
    gid+=1
json.dump(out,open('out/palace_kan/cells.json','w')); print('칸',len(out),'무리',gid)
