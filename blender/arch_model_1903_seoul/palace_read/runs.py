"""칸을 건물의 곧은 채로 묶는다. 채마다 칸 수, 칸을 나눈 자리, 폭을 도면 그대로 적는다."""
import sys; sys.path.insert(0,'out/palace_kan')
import json, numpy as np, math
from shapely.geometry import Polygon, Point, LineString
from shapely.strtree import STRtree
from shapely.ops import unary_union
C=json.load(open('out/palace_kan/cells2.json'))
BL=[Polygon(p) for p in json.load(open('out/palace_kan/blank.json'))]
NOW_NONE=[6,17,19,20,29,65,72,78,79,80,82,104,122,126,129,132,133,134,135,138]                       # 도면에 「今無」로 적힌 건물
NOT=[18,33,105,106,107,123]                                                                           # 담·마당·금천교
gone=unary_union([BL[i] for i in NOW_NONE]); nob=unary_union([BL[i].buffer(-4) for i in NOT])
PT_NONE=[(12140,21370),(12800,21440),(11990,27340),(12900,27200),(13560,27150),(13490,27180),(14790,23000)][:6]
BOX_NOT=[(1900,22900,2250,23150),(12320,24190,12620,24300),(1400,22880,2150,23180),(9160,20680,9330,20760)]                    # 계단, 「今無」 복도, 금천교
def drop(p):
    c=p.representative_point()
    if gone.contains(c): return '今無'
    if nob.contains(c): return 'x'
    if any(p.contains(Point(q)) for q in PT_NONE): return '今無'
    if any(a<=c.x<=u and b<=c.y<=v for a,b,u,v in BOX_NOT): return 'x'
Q=[np.array(c['q']) for c in C]; P=[Polygon(q) for q in Q]
S=np.array([[np.hypot(*(q[1]-q[0])),np.hypot(*(q[2]-q[1]))] for q in Q])
tag=[drop(p) for p in P]
# 마당으로 잘못 남은 큰 칸(글자 없음)
MAIN=[(3944,20678),(5200,20253),(11660,23033),(11548,23552),(2061,19978),(4806,22649),(2306,23009)]
def near_main(c): return any(math.hypot(c.x-x,c.y-y)<330 for x,y in MAIN)
for i,p in enumerate(P):
    if tag[i] is None and C[i]['t']<.02 and S[i].min()>84 and not near_main(p.centroid): tag[i]='마당'
# 인정전: 도면의 칸 선대로 넣는다(15·15·20·15·15척, 앞뒤 15척 넷)
k=.818; IX=[127,213,300,437,517,600]; IY=[178,256,343,434,523]
ij=[i for i,p in enumerate(P) if 3500+110/k<p.centroid.x<3500+620/k and 20250+165/k<p.centroid.y<20250+540/k]
for i in ij: tag[i]='x'
for a,b in zip(IX,IX[1:]):
    for c,d in zip(IY,IY[1:]): Q.append(np.array([[3500+a/k,20250+c/k],[3500+b/k,20250+c/k],[3500+b/k,20250+d/k],[3500+a/k,20250+d/k]])); P.append(Polygon(Q[-1])); tag.append(None); C.append(dict(q=Q[-1].tolist(),t=.0,g=-1))
# 명정전·문정전도 칸 선대로
def grid(x0,y0,k,IX,IY):
    global P,Q
    b=(x0+IX[0]/k,y0+IY[0]/k,x0+IX[-1]/k,y0+IY[-1]/k)
    for i,p in enumerate(P):
        c=p.centroid
        if b[0]<c.x<b[2] and b[1]<c.y<b[3]: tag[i]='x'
    for a,bb in zip(IX,IX[1:]):
        for c,d in zip(IY,IY[1:]): Q.append(np.array([[x0+a/k,y0+c/k],[x0+bb/k,y0+c/k],[x0+bb/k,y0+d/k],[x0+a/k,y0+d/k]])); P.append(Polygon(Q[-1])); tag.append(None); C.append(dict(q=Q[-1].tolist(),t=.0,g=-1))
grid(10000,21500,.42,[635,668,703,737,759],[554,574,621,665,713,735]); grid(10000,21500,.42,[583,626,672,717],[827,843,883,898])
S=np.array([[np.hypot(*(q[1]-q[0])),np.hypot(*(q[2]-q[1]))] for q in Q])
live=[i for i in range(len(P)) if tag[i] is None]
print('칸',len(P),'今無',sum(t=='今無' for t in tag),'건물이 아닌 것',sum(t in('x','마당') for t in tag),'쓰는 칸',len(live))
T=STRtree([P[i] for i in live])
ang=lambda i:(math.degrees(math.atan2(*(Q[i][1]-Q[i][0])[::-1]))+45)%90-45
used=set(); R=[]
def frame(i,ax):
    d=Q[i][1]-Q[i][0] if ax==0 else Q[i][2]-Q[i][1]; d=d/np.hypot(*d); return d,np.array([-d[1],d[0]])
def span(i,o,u,n):
    r=(Q[i]-o); a,b=r@u,r@n; return (np.sort(a)[:2].mean(),np.sort(a)[2:].mean(),np.sort(b)[:2].mean(),np.sort(b)[2:].mean())
def chain(i,ax,pool):
    u,n=frame(i,ax); seq=[i]
    for sg in (1,-1):
        cur=i
        while True:
            o=Q[cur].mean(0); a0,a1,b0,b1=span(cur,o,u,n); L=a1-a0; w=b1-b0; best=None
            for t in T.query(Point(*(o+u*sg*(L/2+6))).buffer(8)):
                j=live[t]
                if j==cur or j in seq or j not in pool or abs((ang(j)-ang(cur)+45)%90-45)>5: continue
                c0,c1,d0,d1=span(j,o,u,n); gap=(c0-a1) if sg>0 else (a0-c1); ov=min(b1,d1)-max(b0,d0)
                if abs(gap)<13 and ov>.72*max(w,d1-d0): best=j; break
            if best is None: break
            seq=seq+[best] if sg>0 else [best]+seq
            v=Q[best].mean(0)-Q[cur].mean(0); 
            cur=best
    return seq
def rect(seq,ax=None):
    c=np.array([Q[j].mean(0) for j in seq])
    if len(seq)>1: d=c[-1]-c[0]; u=d/np.hypot(*d)
    else: u=frame(seq[0],ax)[0]
    n=np.array([-u[1],u[0]]); o=c.mean(0); s=[span(j,o,u,n) for j in seq]
    return o,u,n,min(x[0] for x in s),max(x[1] for x in s),float(np.median([x[2] for x in s])),float(np.median([x[3] for x in s])),s
import heapq
pool=set(live); heap=[]; cnt=0
def push(i,ax):
    global cnt
    sq=chain(i,ax,pool); r=rect(sq,ax); L=r[4]-r[3]; w=r[6]-r[5]; cnt+=1; heapq.heappush(heap,(-L*(1 if w>=40 else .3),cnt,sq,ax,i)); return sq
for ax in (0,1):
    seen=set()
    for i in live:
        if i in seen: continue
        for q in push(i,ax):
            if abs(np.dot(frame(q,ax)[0],frame(i,ax)[0]))>.7: seen.add(q)
stale={}
while pool:
    while True:
        if not heap:
            for i in list(pool): push(i,0); push(i,1)
        _,_,sq,ax,i0=heapq.heappop(heap)
        if all(q in pool for q in sq): break
        # 일부가 이미 쓰인 줄은 남은 칸으로 다시 잇는다
        rest=[q for q in sq if q in pool]; done=set()
        for q in rest:
            if q in done: continue
            a=ax if abs(np.dot(frame(q,ax)[0],frame(sq[0],ax)[0]))>.7 else 1-ax
            done|=set(push(q,a))
    best=(0,sq,ax)
    sq,ax=best[1],best[2]; o,u,n,a0,a1,b0,b1,s=rect(sq,ax); mem=list(sq); rows=[(b0,b1)]
    br=sorted([x[0] for x in s])+[a1]
    grow=True
    while grow:                                                                # 같은 채의 나란한 줄(둘째 칸 줄, 퇴칸 줄)
        grow=False
        for sg in (1,-1):
            e=b1 if sg>0 else b0; cand=[]
            box=Polygon([o+u*a0+n*e,o+u*a1+n*e,o+u*a1+n*(e+sg*12),o+u*a0+n*(e+sg*12)])
            for t in T.query(box):
                j=live[t]
                if j not in pool or j in mem or abs((ang(j)-ang(sq[0])+45)%90-45)>5: continue
                c0,c1,d0,d1=span(j,o,u,n); gap=(d0-e) if sg>0 else (e-d1)
                if abs(gap)<13 and c0>a0-14 and c1<a1+14: cand.append((j,c0,c1,d0,d1))
            if not cand: continue
            cov=sum(min(a1,c[2])-max(a0,c[1]) for c in cand)/(a1-a0); dep=np.median([c[4]-c[3] for c in cand]); cand=[c for c in cand if abs((c[4]-c[3])-dep)<.35*dep+6]; cov=sum(min(a1,c[2])-max(a0,c[1]) for c in cand)/(a1-a0)
            tot=(b1-b0)+dep
            if cov>.84 and tot<460 and (tot<175 or (a1-a0)<1100):
                mem+=[c[0] for c in cand]
                if sg>0: b1=float(np.median([c[4] for c in cand])); rows.append((e,b1))
                else: b0=float(np.median([c[3] for c in cand])); rows.insert(0,(b0,e))
                grow=True
    for j in mem: pool.discard(j)
    R.append(dict(o=(o+n*(b0+b1)/2).tolist(),u=u.tolist(),a=[a0,a1],w=b1-b0,br=[round(x,1) for x in br],rows=[[round(r[0]-(b0+b1)/2,1),round(r[1]-(b0+b1)/2,1)] for r in sorted(rows)],mem=mem,n=len(sq)))
json.dump(dict(runs=R,cells=[dict(q=np.round(q,1).tolist(),t=c['t'],x=t) for q,c,t in zip(Q,C,tag)]),open('out/palace_kan/runs_px.json','w'))
print('채',len(R),'칸 합',sum(len(r['mem']) for r in R))
import collections; print('칸 수 분포',sorted(collections.Counter(r['n'] for r in R).items()))
