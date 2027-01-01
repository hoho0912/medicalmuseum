"""한 건물이 여러 채로 나뉜 것을 합친다: 합친 네모를 칸이 거의 다 채우면 한 채다."""
import json, numpy as np, math
from shapely.geometry import Polygon
from shapely.strtree import STRtree
D=json.load(open('out/palace_kan/runs_px.json')); Q=[np.array(c['q']) for c in D['cells']]; PC=[Polygon(q) for q in Q]
R=[]
for r in D['runs']:
    o,u=np.array(r['o']),np.array(r['u']); a,b=r['a']; o=o+u*(a+b)/2; R.append(dict(o=o,u=u,L=b-a,w=r['w'],mem=r['mem']))
def poly(r):
    u,n=r['u'],np.array([-r['u'][1],r['u'][0]]); return Polygon([r['o']-u*r['L']/2-n*r['w']/2,r['o']+u*r['L']/2-n*r['w']/2,r['o']+u*r['L']/2+n*r['w']/2,r['o']-u*r['L']/2+n*r['w']/2])
def union(A,B):
    big=A if A['L']*A['w']>=B['L']*B['w'] else B; u=big['u']; n=np.array([-u[1],u[0]]); pts=np.vstack([np.array(poly(A).exterior.coords)[:4],np.array(poly(B).exterior.coords)[:4]])
    a,b=(pts-big['o'])@u,(pts-big['o'])@n; o=big['o']+u*(a.min()+a.max())/2+n*(b.min()+b.max())/2; L,w=np.ptp(a),np.ptp(b)
    if w>L: u,L,w=n,w,L
    return dict(o=o,u=u,L=L,w=w,mem=A['mem']+B['mem'])
da=lambda A,B:abs((math.degrees(math.atan2(*A['u'][::-1])-math.atan2(*B['u'][::-1]))+45)%90-45)
def try_merge(lim):
    global R
    ch=False; P=[poly(r) for r in R]; T=STRtree(P); cand=[]
    for i,r in enumerate(R):
        for j in T.query(P[i].buffer(9)):
            if j<=i or da(r,R[j])>4.5: continue
            e=P[i].buffer(8).intersection(P[j]).area
            if e<8*16: continue
            m=union(r,R[j]); f=(sum(PC[k].area for k in m['mem']))/(m['L']*m['w'])
            hall=m['L']<1150 and m['w']<520; row=m['w']<176
            if f>lim and (hall or row) and m['L']/max(m['w'],1)>=.9: cand.append((f+ (0.05 if min(r['w'],R[j]['w'])<44 else 0),i,j,m))
    cand.sort(key=lambda t:-t[0]); used=set(); new=[]
    for f,i,j,m in cand:
        if i in used or j in used: continue
        used|={i,j}; new.append(m); ch=True
    R=[r for i,r in enumerate(R) if i not in used]+new; return ch
for lim in (.95,.92,.89,.86):
    while try_merge(lim): pass
# 칸 수: 채의 방향으로 놓인 칸막이 자리를 모은다
out=[]
for r in R:
    u=r['u']; n=np.array([-u[1],u[0]]); 
    if r['w']>r['L']: r['u'],r['L'],r['w']=n,r['w'],r['L']; u=r['u']; n=np.array([-u[1],u[0]])
    def lines(ax,half,size):
        v=[]
        for k in r['mem']:
            t=np.sort((Q[k]-r['o'])@ax); v+=[(t[:2].mean(),abs(np.ptp((Q[k]-r['o'])@(n if ax is u else u)))),(t[2:].mean(),abs(np.ptp((Q[k]-r['o'])@(n if ax is u else u))))]
        v.sort(); g=[]
        for a,wt in v:
            if g and a-g[-1][0][-1]<14: g[-1][0].append(a); g[-1][1]+=wt
            else: g.append([[a],wt])
        return [float(np.mean(a)) for a,wt in g if wt>.28*size]
    bx=lines(u,r['L']/2,r['w']*2); by=lines(n,r['w']/2,r['L']*2)
    fix=lambda b,h:[-h]+[x for x in b if -h+22<x<h-22]+[h]
    out.append(dict(o=[round(float(v),1) for v in r['o']],u=[round(float(v),5) for v in u],L=round(float(r['L']),1),w=round(float(r['w']),1),bx=[round(v,1) for v in fix(bx,r['L']/2)],by=[round(v,1) for v in fix(by,r['w']/2)],mem=r['mem']))
out.sort(key=lambda r:(r['o'][1]//500,r['o'][0])); json.dump(out,open('out/palace_kan/runs_m.json','w')); print('채',len(out)); 
print('폭이 한 칸보다 좁은 조각',sum(r['w']<44 for r in out),'칸 1개짜리',sum(len(r['bx'])==2 and len(r['by'])==2 for r in out))
json.dump(dict(runs=[dict(o=r['o'],u=r['u'],a=[-r['L']/2,r['L']/2],w=r['w']) for r in out],cells=D['cells']),open('out/palace_kan/runs_show.json','w'))
