"""지붕을 뚫는 행각마다 가장 적게 옮기거나 줄이는 값을 찾는다. 옆으로 옮기기(칸은 그대로) 또는 닿은 쪽 끝을 줄이기"""
import sys,json,numpy as np; sys.path[:0]=['scripts','out/palace_kan']
from pierce import *
H=halls(); HN=[k for k in M if k in B and B[k]['name'] in('건극당','통화당','연희당','문정전','숭문당') or k in('cgk_022','cgk_023')]; K=[k for k in M if k in B]; A={k:tri(k) for k in K}
R={}
def hall(h):
    if h not in R:
        t=(H[h] if h in H else A[h])+[0,B[h]['groundY'],0]; o=t[:,:,[0,2]].min((0,1))-.3; n=tuple(np.ceil((t[:,:,[0,2]].max((0,1))-o+.3)/S).astype(int)[::-1]); r=t[t[:,:,1].min(1)>B[h]['groundY']+2.6]; R[h]=(o,n,*raster(r,o,n))
    return R[h]
def hit(h,k,T):
    o,n,hu,hl=hall(h); T=T+[0,B[k]['groundY'],0]; c=((T[:,:,[0,2]].max(1)>o)&(T[:,:,[0,2]].min(1)<o+np.array(n[::-1])*S)).all(1); T=T[c]
    if not len(T): return 0.
    ku,_=raster(T,o,n); return float(((hu>0)&(ku>0)&(ku>hl+.05)&(ku<99)).sum()*S*S)
P=[r for r in json.load(open('out/palace_kan/pierce.json')) if r[0]>.2]; ks=sorted({r[4] for r in P})
for k in ks:
    a,b,c,d=[np.array(p) for p in M[k]['plan']]; L=np.hypot(*(b-a)); u=(b-a)/L; n=(d-a)/np.hypot(*(d-a)); m=(a+c)/2
    near=[h for h in list(H)+HN if h!=k and set(B[h]['eras'])&set(B[k]['eras']) and np.hypot(*(np.array(B[h]['center'])-m))<L/2+26]
    f=lambda T: sum(hit(h,k,T) for h in near); T0=A[k]; xz=T0[:,:,[0,2]]; best=[]
    for s in np.arange(.2,3.01,.2):
        for sg in (1,-1):
            T=T0.copy(); T[:,:,[0,2]]=xz+n*sg*s
            if f(T)<=.1: best.append((s,'옆으로',round(float(sg*s),1),(n*sg*s).round(2).tolist()))
        for e in (0,1):
            q=(xz-m)@u; g=(q-L/2 if e==0 else q+L/2); T=T0.copy(); T[:,:,[0,2]]=xz-(g*(s/L))[...,None]*u
            if f(T)<=.1: best.append((s,'끝 줄이기','a' if e==0 else 'b',round(float(s),1)))
        if len(best)>=1: break
    print(k,B[k]['name'],'길이',round(L,1),'폭',round(float(np.hypot(*(d-a))),1),'지금',round(f(T0),1),'가까운 전각',[B[h]['name'] for h in near],best[:4],'a',a.tolist(),'b',b.tolist())
