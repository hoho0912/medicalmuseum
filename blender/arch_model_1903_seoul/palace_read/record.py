"""묶은 채를 뷰어 좌표로 옮기고, 이름·지붕·기둥 높이를 붙여 건물 기록(palace_kan.json)으로 적는다."""
import sys; sys.path.insert(0,'out/palace_kan')
import json, math, numpy as np
from shapely.geometry import Polygon, Point
from shapely.strtree import STRtree
from geo import g0
M=.303/7.22                                     # 도면 1화소의 길이(m). 인정전 80척이 578화소, 1척 0.303 m
R=json.load(open('out/palace_kan/runs_m.json'))
B={x['id']:x for x in json.load(open('viewer/data/buildings.json'))}
# 창경궁 동쪽 담 쪽은 지금 남은 문과 십자각의 자리에 맞춰 조금 옮긴다
CT=np.array([(-215.3,-79.7,19.5,10.5),(-215.4,12.4,-.4,-5.1),(-221.4,86.1,-1.4,.4),(-226.1,46.3,.4,.3),(-283.3,43,0,-.6),(-355.6,36.9,-.5,-.3),(-362.7,14.2,1.9,0),(-441,79,0,0),(-463,140,0,0),(-330,-60,0,0),(-400,-60,0,0),(-260,120,0,0)],float)
# 지금 남은(1986년에 일부를 복원한) 행각의 지붕 윤곽(viewer/data/buildings.json 의 명정전 일곽·문정전 일곽·숭문당·수강재)에 축이 놓이게 옮긴다.
# (옮기기 전 이 도면의 자리 x, y, 더 옮길 거리 x, y). 같은 행각이 시대마다 다른 자리에 놓이지 않게 한다
AX=[(-348,75.7,0,1.25),(-291,80.6,0,.4),(-280.4,81.7,0,.55),(-287.2,77,.84,0),(-283.4,50,-.95,0),(-294.4,128.8,4.3,0),(-282.3,32,-.37,0),(-281.5,6.9,.6,0),(-285,5,0,-2.45),(-341.8,.1,0,-1.6),(-277,5.2,0,-2.5),(-221.4,6.5,0,.2),(-343.3,-22.8,-1.5,0),(-345.1,11.4,-2,0),(-345.7,20.3,-2,0),(-381,22.7,-.7,0),(-447,3,-.5,3.4),
    (-184.1,318,-29,17.1),(-316.6,-218.2,27.5,0)]        # 월근문은 지금 문의 자리에, 덕응방은 종묘 쪽 담에서 도면과 같은 거리(약 11 m)에 오게
def dsp(p,C): K=np.exp(-((C[:,None,:2]-C[None,:,:2])**2).sum(2)/2/38**2); return np.exp(-((p[:,None]-C[None,:,:2])**2).sum(2)/2/38**2)@np.linalg.solve(K+np.eye(len(C))*.02,C[:,2:])
_p=np.array([v[:2] for v in AX],float); _q=_p.copy()
for _ in range(30): _q=_p-dsp(_q,CT)
CT=np.vstack([CT,np.c_[_q,dsp(_q,CT)+np.array([v[2:] for v in AX])]])
def g(q):
    p=g0(q); d=((p[:,None]-CT[None,:,:2])**2).sum(2); K=np.exp(-((CT[:,None,:2]-CT[None,:,:2])**2).sum(2)/2/38**2); W=np.linalg.solve(K+np.eye(len(CT))*.02,CT[:,2:]); return p+np.exp(-d/2/38**2)@W
from geo import old, tb, F0
def place3(o,u,h):
    """한 채의 두 끝과 가운데를 옮긴다. 대보단 일곽은 1903년 지도의 터에 맞춰 옮기므로, 채의 가운데로 어느 쪽인지 정해 두 끝에 같은 방법을 쓴다."""
    q=np.array([o-u*h,o+u*h,o]); c=old(q)[2]; inn=c[0]<690 and c[1]<930 and not(560<c[0]<620 and c[1]>740) and not(500<c[0]<560 and c[1]>840)
    if not inn:
        p=F0(old(q)); d=((p[:,None]-CT[None,:,:2])**2).sum(2); K=np.exp(-((CT[:,None,:2]-CT[None,:,:2])**2).sum(2)/2/38**2); W=np.linalg.solve(K+np.eye(len(CT))*.02,CT[:,2:]); return p+np.exp(-d/2/38**2)@W
    p=tb(old(q)); v=p[1]-p[0]; v=v/np.hypot(*v)*h*M; return np.array([p[2]-v,p[2]+v,p[2]])            # 자리는 터에 맞추고 크기는 척수대로 둔다
FORCE=[('대조전',(6653,19106),(5000+481/.36,17300+577/.36,5000+709/.36,17300+725/.36)),('환경전',(10490,21769),None)]
def poly(r,e=0):
    o,u=np.array(r['o']),np.array(r['u']); n=np.array([-u[1],u[0]]); a,b=r['L']/2+e,r['w']/2+e; return Polygon([o-u*a-n*b,o+u*a-n*b,o+u*a+n*b,o-u*a+n*b])
# 손으로 합칠 것: 한 전각이 퇴칸 때문에 나뉜 것
def join(pts):
    global R
    I=[i for i,r in enumerate(R) if any(poly(r).contains(Point(p)) for p in pts)]
    if len(I)<2: print('합칠 것이 없음',pts,I); return
    big=max(I,key=lambda i:R[i]['L']*R[i]['w']); u=np.array(R[big]['u']); n=np.array([-u[1],u[0]]); o=np.array(R[big]['o']); P=np.vstack([np.array(poly(R[i]).exterior.coords)[:4] for i in I]); a,b=(P-o)@u,(P-o)@n
    c=o+u*(a.min()+a.max())/2+n*(b.min()+b.max())/2; bx=sorted({round(v,1) for i in I if abs(np.dot(u,R[i]['u']))>.9 for v in [float((np.array(R[i]['o'])+np.array(R[i]['u'])*x-c)@u) for x in R[i]['bx']]}); by=sorted({round(v,1) for i in I if abs(np.dot(u,R[i]['u']))>.9 for v in [float((np.array(R[i]['o'])+np.array([-R[i]['u'][1],R[i]['u'][0]])*x-c)@n) for x in R[i]['by']]})
    def thin(v,h):
        o_=[-h]
        for x in v:
            if x-o_[-1]>20 and h-x>20: o_.append(x)
        return o_+[h]
    L,w=float(np.ptp(a)),float(np.ptp(b)); m=dict(o=c.tolist(),u=u.tolist(),L=L,w=w,bx=thin(bx,L/2),by=thin(by,w/2),mem=sum([R[i]['mem'] for i in I],[]))
    if w>L: m.update(u=n.tolist(),L=w,w=L,bx=thin(by,w/2),by=thin([-x for x in bx][::-1],L/2))
    R=[r for i,r in enumerate(R) if i not in I]+[m]
X4=lambda x,y:(5000+x/.36,17300+y/.36); X1=lambda x,y:(10000+x/.42,21500+y/.42); X5=lambda x,y:(x/.31,21000+y/.31)
join([X4(512,636),X4(597,650),X4(620,605),X4(618,692),X4(677,672)]); join([X1(150,113),X1(247,128),X1(279,90),X1(273,148)]); join([X1(206,491),X1(209,519),X1(209,462),X1(236,491)])
X8=lambda x,y:(6800+x/.5,13200+y/.5)
join([X8(557,347),X8(615,282),X8(595,305),X8(645,328),X8(612,384),X8(645,387),X8(680,407)]); join([X8(750,1578),X8(788,1541),X8(800,1592)])
# 명정문 양옆 행각: 두 줄로 놓인 데까지 한 채로, 북쪽의 한 줄은 따로
i650=next(i for i,r in enumerate(R) if poly(r).contains(Point(X1(1384,440)))); i617=next(i for i,r in enumerate(R) if poly(r).contains(Point(X1(1414,440))))
a,b=R[i650],R[i617]; top=lambda r:min(np.array(poly(r).exterior.coords)[:4,1].min(),1e9); bot=lambda r:np.array(poly(r).exterior.coords)[:4,1].max(); print('명정문 행각 두 줄',a['L'],b['L'],top(a),top(b),bot(a),bot(b))
y0,y1=max(top(a),top(b)),bot(a); xs=np.array([*np.array(poly(a).exterior.coords)[:4,0],*np.array(poly(b).exterior.coords)[:4,0]]); x0,x1=np.sort(xs)[:2].mean(),np.sort(xs)[-2:].mean()
yl=sorted([a['o'][1]+a['u'][1]*v for v in a['bx']]); c=[(x0+x1)/2,(y0+y1)/2]; m=dict(o=c,u=[0,1],L=y1-y0,w=x1-x0,bx=[-(y1-y0)/2]+[v-c[1] for v in yl if y0+22<v<y1-22]+[(y1-y0)/2],by=[-(x1-x0)/2,0,(x1-x0)/2],mem=a['mem']+b['mem'])
add=[m]
for r in (a,b):
    if top(r)<y0-60:
        v=sorted([r['o'][1]+r['u'][1]*q for q in r['bx']]); v=[q for q in v if q<=y0+20]; c=[r['o'][0],(v[0]+y0)/2]; h=(y0-v[0])/2; add.append(dict(o=c,u=[0,1],L=2*h,w=r['w'],bx=[-h]+[q-c[1] for q in v if v[0]+20<q<y0-20]+[h],by=[-r['w']/2,r['w']/2],mem=[]))
R=[r for i,r in enumerate(R) if i not in(i650,i617)]+add
# 명정문: 도면에 문 3칸이 행각보다 넓게 그려져 있다. 행각을 문의 양쪽에서 끊는다
i=next(i for i,r in enumerate(R) if poly(r).contains(Point(13319,23071))); r=R.pop(i); top_,bot_=r['o'][1]-r['L']/2,r['o'][1]+r['L']/2; yl=[r['o'][1]+v for v in r['bx']]; G0,G1=21500+598/.42,21500+723/.42
for a_,b_ in ((top_,G0),(G1,bot_)):
    v=[a_]+[q for q in yl if a_+22<q<b_-22]+[b_]; c=(a_+b_)/2; R.append(dict(o=[r['o'][0],c],u=[0,1],L=b_-a_,w=r['w'],bx=[q-c for q in v],by=r['by'],mem=[]))
R.append(dict(o=[10000+1393.5/.42,(G0+G1)/2],u=[0,1],L=G1-G0,w=71/.42,bx=[-(G1-G0)/2,21500+641/.42-(G0+G1)/2,21500+689/.42-(G0+G1)/2,(G1-G0)/2],by=[-71/.84,0,71/.84],mem=[]))
# 명정전: 뒤 퇴칸까지 한 전각이고, 남쪽의 「道」와 문은 따로다
R=[r for r in R if not(poly(r).contains(Point(X1(651,640))) or poly(r).contains(Point(X1(700,640))))]
bx_=[554,574,621,665,713,735]; c=(554+735)/2; R.append(dict(o=list(X1(697,c)),u=[0,1],L=181/.42,w=124/.42,bx=[(v-c)/.42 for v in bx_],by=[(v-697)/.42 for v in (635,668,703,737,759)],mem=[]))
c=(736+800)/2; R.append(dict(o=list(X1(651.5,c)),u=[0,1],L=64/.42,w=33/.42,bx=[-32/.42,(765-c)/.42,32/.42],by=[-33/.84,33/.84],mem=[]))
# 통명전 앞 퇴칸 줄과 그 서쪽 못의 다리는 따로 놓지 않는다
R=[r for r in R if not(poly(r).contains(Point(9000+130/.27,17300+896/.27)) and r['w']<60)]; R=[r for r in R if not poly(r).contains(Point(5000+1441/.36,17300+1190/.36))]
# 못·다리·돌담, 「今無」로 적힌 곳에 남은 조각
X2=lambda x,y:(9000+x/.27,17300+y/.27); X3=lambda x,y:(x/.28,16000+y/.28); X6=lambda x,y:(5000+x/.31,21500+y/.31)
NO=[X2(24,862),X2(15,892),X2(24,918),X2(1625,993),X2(851,1109),X2(1028,485),X2(795,584),X3(455,315),X3(393,434),X3(345,1068),X6(695,172)]
R=[r for r in R if not any(poly(r).contains(Point(q)) for q in NO)]
i=next(i for i,r in enumerate(R) if poly(r).contains(Point(X6(790,290)))); r=R[i]; u=np.array(r['u']); o=np.array(r['o']); u=u if u[0]>0 else -u; t=(np.array([7432,22373])-o)@u; h=r['L']/2; bx=sorted([v if r['u'][0]>0 else -v for v in r['bx']]); t=min(bx,key=lambda v:abs(v-t)); c=(t+h)/2; R[i]=dict(o=(o+u*c).tolist(),u=u.tolist(),L=h-t,w=r['w'],bx=[v-c for v in bx if v>=t-1],by=r['by'],mem=r['mem']); print('庫 줄의 칸',len(R[i]['bx'])-1)
# 글자나 담을 칸으로 읽은 작은 조각을 뺀다
n0=len(R); R=[r for r in R if not(r['w']<46 and r['L']<72) and not poly(r).buffer(3).contains(Point(13200+279/.17,17300+943/.17))]; print('뺀 작은 조각',n0-len(R))
# 「今無」 건물에 걸쳐 남은 조각과 겹친 조각을 뺀다
R=[r for r in R if not poly(r).contains(Point(5000+1135/.36,17300+1548/.36))]
P=[poly(r) for r in R]; T=STRtree(P); bad=set()
for i,p in enumerate(P):
    for j in T.query(p):
        if j==i or j in bad: continue
        e=p.intersection(P[j]).area
        if e>.5*p.area and (p.area<P[j].area or (p.area==P[j].area and i>j)): bad.add(i); break
print('다른 채 안에 든 조각',len(bad)); R=[r for i,r in enumerate(R) if i not in bad]
HALL=[ # 이름, 도면 화소, 지붕, 층, 기둥 높이(척), 근거
('인정전',(3944,20678),'팔작',2,16,'柱長十六尺, 二層'),('선정전',(5200,20253),'팔작',1,11,'추정'),('대조전',(6653,19106),'팔작·무량각',1,11,'無樑閣'),('희정당',(5000+579/.36,17300+1000/.36),'팔작',1,10,'추정'),('경훈각·징광루',(5000+502/.36,17300+440/.36),'팔작',2,9,'二層'),
('옥화당',(5000+380/.36,17300+379/.36),'팔작',1,9,'추정'),('선원전',(2061,19978),'맞배',1,10,'柱長十尺'),('돈화문',(993,24630),'우진각',2,16,'柱長十六尺, 上層柱長八尺'),('인정문',(3945,22237),'팔작',1,12,'추정'),('진선문',(2306,23009),'맞배',1,11,'추정'),('숙장문',(4806,22649),'맞배',1,11,'추정'),
('주합루',(8010,13866),'팔작',2,9,'宙合樓'),('서향각',(7443,13870),'맞배',1,9,'書香閣'),('영화당',(8779,14471),'팔작',1,9,'暎花堂'),('부용정',(8229,15271),'맞배',1,8,'芙蓉亭, 十자'),('관물헌',(7356,20811),'팔작',1,9,'추정'),('성정각',(7050,21139),'팔작',1,9,'추정'),('승화루',(8200,21977),'팔작',2,8,'樓'),('빈청',(5619,22694),'팔작',1,9,'추정'),('규장각',(842,21329),'팔작',1,9,'추정'),('약방',(2400,21390),'팔작',1,9,'추정'),
('통명전',(9489,20515),'own'),('양화당',(10230,20544),'own'),('환경전',(10490,21769),'own'),('경춘전',(9826,21952),'own'),('함인정',(10490,22669),'own'),('홍화문',(14771,23065),'own'),('명정전',(11660,23033),'own'),('명정문',(13319,23071),'own'),('숭문당',(11079,23338),'own'),('선인문',(14657,26125),'own'),
('문정전',(11548,23552),'팔작',1,14,'柱長十四尺'),('빈양문',(11071,23031),'맞배',1,10,'十尺'),('통화당',(9000+1098/.27,17300+730/.27),'팔작',1,9,'柱長九尺三寸'),('건극당',(9000+717/.27,17300+289/.27),'팔작',1,9,'柱長九尺寸'),('연희당',(9000+402/.27,17300+1007/.27),'팔작',1,10,'추정')]
OUT=[]; P=[poly(r) for r in R]
# 후원: 도면과 1903년 지도의 축척이 곳마다 달라, 건물이 모인 무리마다 자리와 방향만 옮기고 크기는 척수대로 둔다
from shapely.ops import unary_union as _uu
_G=[i for i,r in enumerate(R) if r['o'][1]<16400]; _U=_uu([P[i].buffer(130) for i in _G]); _U=list(getattr(_U,'geoms',[_U])); RIG={}
for z in _U:
    c=np.array(z.centroid.coords[0]); m=place3(c,np.array([1.,0]),1)[2]; e=np.array([[260,0],[-260,0],[0,260],[0,-260]],float); q=np.array([place3(c+v,np.array([1.,0]),1)[2]-m for v in e]); k=e*[1,-1]; t=math.atan2((k[:,0]*q[:,1]-k[:,1]*q[:,0]).sum(),(k*q).sum()); C_,S_=math.cos(t),math.sin(t)
    for i in _G:
        if z.contains(Point(R[i]['o'])): RIG[i]=(c,m,np.array([[C_,-S_],[S_,C_]]))
print('후원의 무리',len(_U))
for i,r in enumerate(R):
    o,u=np.array(r['o'],float),np.array(r['u'],float); u/=np.hypot(*u); n=np.array([-u[1],u[0]]); h=r['L']/2
    if i in RIG:
        c_,m_,T_=RIG[i]; A,Bb,Cc=[m_+T_@((v-c_)*[1,-1]*M) for v in (o-u*h,o+u*h,o)]
    else: A,Bb,Cc=map(np.array,place3(o,u,h))
    nm=None
    for H in HALL:
        if P[i].buffer(4).contains(Point(H[1])): nm=H
    big=r['w']>=128 and r['L']<1150 and r['w']/r['L']>.2; nb=len(r['bx'])-1
    south=o[1]
    d=dict(id=0,o=[round(float(v)) for v in o],a=A,b=Bb,L=r['L']*M,w=r['w']*M,bx=[round((v+h)*M,2) for v in r['bx']],by=[round((r['w']/2-v)*M,2) for v in r['by'][::-1]])
    if nm: d['이름']=nm[0]
    if nm and nm[2]=='own': d['own']=1
    elif nm: d.update(지붕=nm[2],층=nm[3],기둥척=nm[4],근거=nm[5])
    else:
        sq=nb==1 and len(r['by'])==2
        d.update(지붕='모임' if sq and o[1]<16500 and .8<r['w']/r['L'] and r['w']>50 else '맞배',층=1,기둥척=8 if r['w']<100 else 9)
        if r['w']>=150 and r['L']<1000: d['지붕']='팔작'; d['기둥척']=9
    c=Cc; d['궁']='창경궁' if c[0]>np.interp(c[1],[-173,-144,-126,-68,-26,-25,16.6,16,39,58,104,126,262,390],[-345,-326,-324,-332,-336,-380,-383,-425,-427,-449,-497,-509,-534,-420]) and c[1]<420 else '창덕궁'
    d['a'],d['b']=[round(float(v),2) for v in A],[round(float(v),2) for v in Bb]; d['px']=[o.tolist(),u.tolist(),r['L'],r['w'],r['bx'],r.get('mem',[])]; OUT.append(d)
# 만나는 곳을 맞춘다: 다른 채의 옆에 닿는 끝은 그 채의 벽선에 정확히 붙이고, 좁은 퇴칸 줄은 본채의 방향을 따른다
def fr(d): a,b=np.array(d['a'],float),np.array(d['b'],float); L=np.hypot(*(b-a)); u=(b-a)/L; return a,b,u,np.array([-u[1],u[0]]),L
def pg(d,e=0.):
    a,b,u,n,L=fr(d); w=d['w']/2+e; a=a-u*e; b=b+u*e; return Polygon([a-n*w,b-n*w,b+n*w,a+n*w])
PXP=[Polygon([np.array(d['px'][0])-np.array([-d['px'][1][1],d['px'][1][0]])*d['px'][3]/2+np.array(d['px'][1])*sx*d['px'][2]/2 for sx in(-1,1)]+[np.array(d['px'][0])+np.array([-d['px'][1][1],d['px'][1][0]])*d['px'][3]/2+np.array(d['px'][1])*sx*d['px'][2]/2 for sx in(1,-1)]) for d in OUT]
TP=STRtree(PXP); nb=[[j for j in TP.query(PXP[i].buffer(10)) if j!=i and PXP[i].buffer(10).intersection(PXP[j]).area>10*14] for i in range(len(OUT))]
for i,d in enumerate(OUT):                                        # 좁은 줄
    if d['w']>=1.95: continue
    c=[j for j in nb[i] if OUT[j]['w']>1.95 and abs(np.dot(d['px'][1],OUT[j]['px'][1]))>.9]
    if not c: continue
    j=max(c,key=lambda j:PXP[i].buffer(10).intersection(PXP[j]).area); o=OUT[j]; a,b,u,n,L=fr(o); po,pu,pL=np.array(o['px'][0]),np.array(o['px'][1]),o['px'][2]; pn=np.array([-pu[1],pu[0]]); q=np.array(d['px'][0])-po; t=q@pu; sg=np.sign(q@pn)*(-1 if True else 1)
    k=L/(pL*M); m=(a+b)/2+u*t*M*k+n*sg*(o['w']/2+d['w']/2); h=d['px'][2]*M*k/2; d['a'],d['b']=(m-u*h).round(2).tolist(),(m+u*h).round(2).tolist()
for it in range(2):
    for i,d in enumerate(OUT):
        if d['w']<1.95 or d.get('own') or d.get('이름'): continue
        for e in (0,1):
            a,b,u,n,L=fr(d); E=b if e else a; out=u if e else -u; best=None
            for j in nb[i]:
                o=OUT[j]
                if o['w']<1.95: continue
                a2,b2,u2,n2,L2=fr(o); den=out@n2
                if abs(den)<.6: continue
                side=-np.sign(den); t=((a2+n2*side*o['w']/2-E)@n2)/den      # 이 채의 축이 저 채의 가까운 벽선과 만나는 데까지의 거리
                hit=(E+out*t-a2)@u2
                if -3.5<t<2.2 and -.6<hit<L2+.6 and (best is None or abs(t)<abs(best)): best=t
            if best is not None and L+best>1.2: E=E+out*best; d['b' if e else 'a']=E.round(2).tolist()
    for i,d in enumerate(OUT):                                    # 나란히 겹친 것: 좁은 쪽을 옆으로 민다
        for j in nb[i]:
            o=OUT[j]
            if o['w']<d['w'] or (o['w']==d['w'] and j<i) or d.get('own') or d.get('이름') or abs(np.dot(fr(d)[2],fr(o)[2]))<.95: continue
            A=pg(d).intersection(pg(o)).area
            if A<.4: continue
            a,b,u,n,L=fr(d); a2,b2,u2,n2,L2=fr(o); y=((a+b)/2-(a2+b2)/2)@n2; x=((a+b)/2-(a2+b2)/2)@u2; oy=(d['w']+o['w'])/2-abs(y); ox=(L+L2)/2-abs(x)
            if oy<ox: v=n2*np.sign(y)*(oy+.02); d['a'],d['b']=(a+v).round(2).tolist(),(b+v).round(2).tolist()
            else:
                if x>0: (d.__setitem__('a',(a+u*(ox+.02)).round(2).tolist()) if u@u2>0 else d.__setitem__('b',(b-u*(ox+.02)).round(2).tolist()))
                else: (d.__setitem__('b',(b-u*(ox+.02)).round(2).tolist()) if u@u2>0 else d.__setitem__('a',(a+u*(ox+.02)).round(2).tolist()))
OUT=[d for d in OUT if math.dist(d['a'],d['b'])>.9]
# 두 줄로 놓인 채의 끝이 조금 겹친 것은 좁은 쪽(같으면 짧은 쪽)의 끝을 줄인다
for it in range(12):
    n_=0
    for i,d in enumerate(OUT):
        for j in nb[i]:
            o=OUT[j]
            if d.get('own') or d.get('이름') or (o['w'],o['L'],j)<(d['w'],d['L'],i): continue
            if pg(d).intersection(pg(o)).area<.8: continue
            a,b,u,n,L=fr(d); c=np.array(pg(o).centroid.coords[0]); n_+=1
            if (c-(a+b)/2)@u>0: d['b']=(b-u*.3).round(2).tolist()
            else: d['a']=(a+u*.3).round(2).tolist()
    if not n_: break
# 칸마다 적힌 글자
CL=json.load(open('out/palace_kan/runs_px.json'))['cells']; LT=json.load(open('out/palace_kan/letters.json')); CC=np.array([np.mean(c['q'],0) for c in CL]); CP=[Polygon(c['q']) for c in CL]; TC=STRtree(CP)
KIND={'房':'room','廳':'hall','庫':'store','厨':'store','門':'gate','月':'open','':'open','退':'open','厠':'store'}
for i,d in enumerate(OUT):
    if d.get('own'): continue
    o,u,L,w,bx,_=d['px']; o,u=np.array(o),np.array(u); n=np.array([-u[1],u[0]]); tx=[]; K=dict(s=[],n=[])
    for x0,x1 in zip(bx,bx[1:]):
        for key,sg in (('s',1),('n',-1)):
            best=None
            for q in np.linspace(.06,.94,9):                         # 바깥쪽에서 안쪽으로 가며 첫 살림칸
                pt=Point(o+u*(x0+x1)/2+n*sg*(w/2-w*q)); h=[c for c in TC.query(pt) if CP[c].contains(pt) and not CL[c]['x']]
                if h:
                    c=h[0]; ch=LT[c]['ch'] if LT[c]['m']>=.03 or LT[c]['ch'] in('退','') else '?'
                    if best is None: best=ch
                    if ch not in('退',''): break
            K[key].append(best if best is not None else '')
    d['글자']=dict(s=''.join(c or '·' for c in K['s']),n=''.join(c or '·' for c in K['n'])); known=[c for c in K['s']+K['n'] if c not in('','退','?','月')]
    kind={k:[KIND.get(c,'room') if not(c=='?' or (c=='' and known)) else 'room' for c in K[k]] for k in K}
    one=len(d['by'])<=2 or (len(d['by'])==3 and min(np.diff(d['by']))<1.9)
    if one and d['w']<5 and not d.get('이름') and known:            # 한 겹 행각: 마당 쪽만 문을 내고 바깥쪽은 막힌 벽(추정)
        a,b=np.array(d['a']),np.array(d['b']); m=(a+b)/2; nn=np.array([-(b-a)[1],(b-a)[0]])/np.hypot(*(b-a)); g_=[(np.array(OUT[j]['a'])+np.array(OUT[j]['b']))/2-m for j in nb[i]]; v=sum(float(x@nn) for x in g_)
        far='s' if v>1 else 'n' if v<-1 else ('n' if nn[1]>abs(nn[0]) or nn[0]<-abs(nn[1]) else 's')
        kind[far]=['gate' if k=='gate' else 'wall' for k in kind[far]]
    if d.get('이름') in ('돈화문','인정문','진선문','숙장문'): kind={k:['gate']*len(v) for k,v in kind.items()}
    elif d.get('이름'): kind={k:[c if c=='room' else 'hall' for c in v] for k,v in kind.items()}
    d['칸']=kind
# 뷰어에 모델이 있는 전각은 다시 그리지 않는다. 그 모델이 덮는 채는 모델 이름만 적는다
OWN={'통명전':'w170199436','양화당':'w170199402','환경전':'w170199411','경춘전':'w613392452','함인정':'w613392451','홍화문':'w380863258','명정전':'w380863260','명정문':'w788188056','숭문당':'w380863266','선인문':'w613371838'}
from shapely.geometry import box as _box
YC=Polygon([(p[0],-p[1]) for p in B['r2264939']['plan']]).buffer(.5)
for d in OUT:
    if d.get('own'): d['모델']=OWN[d['이름']]
    elif pg(d).intersection(YC).area>.2*pg(d).area: d.update(own=1,모델='r2264939',이름='영춘헌·집복헌')
    elif math.dist([(d['a'][0]+d['b'][0])/2,(d['a'][1]+d['b'][1])/2],(-216,8))<9 and d['L']<9: d.update(own=1,모델='w788189949',이름='남십자각')
print('모델이 있는 채',sum(1 for d in OUT if d.get('own')))
# 육모정: 도면에 육각으로 그려진 두 정자
for nm,q,sz,rot in (('평원루',(8690,22186),136,0),('존덕정',(9234,7979),156,90)):
    c=g(np.array([q],float))[0]; k=sz*M; e=np.array([k*.866/2,0]); OUT.append(dict(id=0,o=list(q),a=(c-e).round(2).tolist(),b=(c+e).round(2).tolist(),L=k*.866,w=k*.866,bx=[0,round(k*.866,2)],by=[0,round(k*.866,2)],이름=nm,지붕='육모',층=1,기둥척=8,근거='도면의 육각',궁='창덕궁',육각=round(k/2,2),돌림=rot))
# 1칸짜리에서 폭이 길이보다 크면 용마루가 긴 쪽을 따르게 방향을 바꾼다
for d in OUT:
    if len(d['bx'])==2 and not d.get('own') and not d.get('이름') and d['지붕']=='맞배':
        a,b,u,n,L=fr(d)
        if d['w']>L*.995 and d['w']>1.95:
            m=(a+b)/2; w=d['w']; d['a'],d['b']=(m-n*w/2).round(2).tolist(),(m+n*w/2).round(2).tolist(); d['L']=w; d['w']=float(L); d['bx']=[0,round(w,2)] if len(d['by'])<3 else [round(v,2) for v in d['by']]; d['by']=[0,round(float(L),2)]
            k=d.get('칸') or {}; one=(k.get('s') or ['room'])[0]; nb_=len(d['bx'])-1; d['칸']=dict(s=[one]*nb_,n=[one]*nb_)
OUT.sort(key=lambda d:(d['궁'],-round((d['a'][1]+d['b'][1])/2/20),d['a'][0]))
# 번호는 도면의 가운데 화소에 고정한다(palace_read/ids.json). 자리를 다시 맞춰도 번호가 바뀌지 않는다
import pathlib; _f=pathlib.Path('out/palace_kan/ids.json'); ID=json.load(open(_f if _f.exists() else 'blender/arch_model_1903_seoul/palace_read/ids.json')); assert len(OUT)==len(ID),(len(OUT),len(ID))
for d in OUT: d['id']=ID[f"{d['o'][0]},{d['o'][1]}"]; PX=d.pop('px',None); U11=PX[1] if d['id']==11 else globals().get('U11')      # 건극당의 도면 방향
OUT.sort(key=lambda d:d['id'])
# 도면에 글자로 적힌 척수가 그려진 칸과 5% 넘게 다른 전각은 글자를 따른다(길이쪽 칸, 폭쪽 칸, 기둥, 처마 내밀기 m). 숭문당은 글자(26척 × 26척)가 지금 있는 건물의 지붕(약 13.4 × 12.3 m)보다 작아 그려진 칸을 따른다
WR={'문정전':([13.5,14.5,13.5],[9,14,9],14.5,2.6),'통화당':([10,10,10,10],[9,19,5],9.5,2.2)}
for d in OUT:
    if d.get('이름') in WR:
        bx,by,H,ov=WR[d['이름']]; c=(np.array(d['a'])+np.array(d['b']))/2; u=np.array(d['b'])-np.array(d['a']); u=u/np.hypot(*u); cs=lambda v:[round(float(x)*.303,3) for x in np.r_[0,np.cumsum(v)]]
        assert len(bx)==len(d['bx'])-1 and len(by)==len(d['by'])-1,(d['이름'],len(d['bx']),len(d['by'])); d['bx'],d['by']=cs(bx),cs(by); d['L'],d['w']=d['bx'][-1],d['by'][-1]; d['a'],d['b']=(c-u*d['L']/2).round(2).tolist(),(c+u*d['L']/2).round(2).tolist(); d['기둥척']=H; d['척수']='글자'
        if ov: d['처마']=ov
# 건물이 아닌데 칸으로 읽은 것(2027-01-01에 작은 채 328개를 도면에서 확대해 1개씩 봄). 번호가 바뀌지 않게 지우지 않고 까닭을 적어 둔다
DROP={'우물':(8,692),'못':(271,352),'계단·다리':(62,275,277,278,281,334,462,649),'마당이나 담의 문':(104,158,163,170,406,472,582,589,617),'「今無」로 적힌 칸':(229,240,241,242),'일영대(돌로 쌓은 대)':(806,),'담이나 이름 글자':(0,269,287,542,573,601)}
for w_,I_ in DROP.items():
    for i_ in I_: OUT[i_]['뺌']=w_
# 덕응방(德應房): 가운데 줄이 칸으로 읽히지 않아 위아래 끝 줄만 2채로 읽혔다. 8칸 1채로 합친다
m0,m1=[(np.array(OUT[k]['a'])+np.array(OUT[k]['b']))/2 for k in (250,259)]; u_=(m1-m0)/np.hypot(*(m1-m0)); L_=float(np.hypot(*(m1-m0)))*8/7; c_=(m0+m1)/2; w_=round((OUT[250]['L']+OUT[259]['L'])/2,2)
OUT[250].update(a=(c_-u_*L_/2).round(2).tolist(),b=(c_+u_*L_/2).round(2).tolist(),L=L_,w=w_,bx=[L_*k/8 for k in range(9)],by=[0,w_/2,w_],칸=dict(s=['store']*8,n=['store']*8),글자=dict(s='',n='')); OUT[250]['이름표']='덕응방'; OUT[259]['뺌']='250에 합침'
# 건극당: 동쪽 끝 1칸은 도면에 본채보다 좁게(북쪽으로 六尺 들어가) 그려져 있다. 8칸 본채와 낮은 지붕의 1칸으로 나눈다. 동궐도에도 낮은 채가 동쪽에 붙어 있다. 본채의 폭은 글자(六尺·八尺·五尺)
d=OUT[11]; assert d['이름']=='건극당' and len(d['bx'])==10; a_,b_=np.array(d['a']),np.array(d['b']); u_=(b_-a_)/np.hypot(*(b_-a_)); n_=np.array([-u_[1],u_[0]]); x1=d['bx'][1]; c_=(a_+b_)/2+u_*x1/2; W=[0,1.818,4.242,5.757]; Lm=d['L']-x1; ww=W[3]-W[1]; g2=d['글자']; k2=d['칸']; cw=c_-u_*(Lm+x1)/2+n_*(W[3]-ww)/2
wing=dict(d,id=len(OUT),a=(cw-u_*x1/2).round(2).tolist(),b=(cw+u_*x1/2).round(2).tolist(),L=x1,w=ww,bx=[0,x1],by=[0,2.06,ww],지붕='맞배',끝팔작=0,기둥척=7,기단=.55,처마=1.,물매=.5,이름표='건극당 동쪽 칸',글자=dict(s=g2['s'][0],n=g2['n'][0]),칸=dict(s=k2['s'][:1],n=k2['n'][:1]),근거='동궐도형의 좁은 끝 칸. 낮은 지붕은 동궐도'); wing.pop('이름')
d.update(a=(c_-u_*Lm/2).round(2).tolist(),b=(c_+u_*Lm/2).round(2).tolist(),L=Lm,w=W[3],bx=[round(v-x1,2) for v in d['bx'][1:]],by=W,글자=dict(s=g2['s'][1:],n=g2['n'][1:]),칸={k:v[1:] for k,v in k2.items()},척수='폭은 글자'); d['o'],wing['o']=[(np.array(d['o'])+np.array(U11)*v/M).round().astype(int).tolist() for v in (x1/2,-Lm/2)]; OUT.append(wing)
json.dump(OUT,open('out/palace_kan/kan.json','w'),ensure_ascii=False)
s=[math.dist(d['a'],d['b'])/d['L'] for d in OUT if d['L']>20 and d['o'][1]>16500]; print('채',len(OUT),'긴 채의 자리 길이÷척수 길이: 가운데',round(np.median(s),3),'10～90%',np.percentile(s,[10,90]).round(3))
import collections; print(collections.Counter((d['궁'],d.get('지붕','own')) for d in OUT)); print([d['이름'] for d in OUT if '이름' in d]); print('못 찾은 이름',[h[0] for h in HALL if h[0] not in [d.get('이름') for d in OUT]])
