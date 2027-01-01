"""칸에 적힌 글자를 가른다: 글자를 아는 줄(명정전 앞마당 남북 행각)을 본보기로 삼아 가장 닮은 글자를 고른다."""
import json, numpy as np, cv2
from skimage.feature import hog as HG
D=json.load(open('out/palace_kan/runs_px.json')); C=D['cells']; I=np.load('out/palace_kan/ink.npy',mmap_mode='r'); H,W=I.shape
Q=np.array([c['q'] for c in C],np.float32); cen=Q.mean(1)
def patch(q,rot):
    q=np.roll(q,-rot,0); s=48; d=np.float32([[-3,-3],[s+3,-3],[s+3,s+3],[-3,s+3]]); x0,y0=np.floor(q.min(0)).astype(int)-4; x1,y1=np.ceil(q.max(0)).astype(int)+4; x0,y0=max(0,x0),max(0,y0)
    b=np.asarray(I[y0:y1,x0:x1]); M=cv2.getPerspectiveTransform(np.float32(q-[x0,y0]),d); return cv2.warpPerspective(b,M,(s,s),flags=cv2.INTER_AREA)
def feat(p):
    p=p.astype(np.float32).copy(); p[:4]=p[-4:]=0; p[:,:4]=p[:,-4:]=0; m=p>35
    if m.sum()<40: return None
    ys,xs=np.nonzero(m); cy,cx=ys.mean(),xs.mean(); p=cv2.warpAffine((m*255).astype(np.uint8),np.float32([[1,0,24-cx],[0,1,24-cy]]),(48,48)); p=cv2.GaussianBlur(p,(0,0),1.3).astype(np.float32)
    h=HG(p,orientations=9,pixels_per_cell=(8,8),cells_per_block=(2,2),feature_vector=True); g=cv2.resize(p,(16,16)).ravel()/255; v=np.r_[h/ (np.linalg.norm(h)+1e-6), .8*g/(np.linalg.norm(g)+1e-6)]; return v
def near(x,y):
    d=np.hypot(*(cen-[x,y]).T); i=int(d.argmin()); return i if d[i]<34 else None
k=5400/1366; OX,OY=10000,17500
ROW=[(455,1150,[32,92,151,211,268,345,420,500,583,655,720,793,866,940,1007,1083,1158,1234,1308,1386,1461,1536,1606],85,165,'房房房門房房厨房房房廳房門庫庫庫庫庫庫庫庫庫','房房廳門廳廳厨廳廳廳廳月門      月庫庫'),
     (488,1595,[35,99,163,231,297,364,425,481,538,601,661,725,787,847,908,971,1035,1104,1177,1252,1325,1402,1475],78,150,'房廳廳廳房房厨房厨房房廳房門房房房廳廳房庫庫','房廳廳廳房房厨房厨房房廳房門房房房廳廳房庫庫')]
SE=[]; 
for x,y,X,y1,y2,t1,t2 in ROW:
    for j,(a,b) in enumerate(zip(X,X[1:])):
        for yy,t in((y1,t1),(y2,t2)):
            ch=t[j]
            if ch==' ': continue
            i=near(OX+x*k+(a+b)/2,OY+y*k+(yy if ch!='門' else (y1+y2)/2))
            if i is None: continue
            SE.append((i,ch))
def upright(i):                                          # 네 모서리를 그림의 위쪽부터 놓는다
    q=Q[i]; o=np.argsort(np.arctan2(*(q-q.mean(0))[:,::-1].T)); q=q[o]; r=np.argmin((q-q.min(0)).sum(1)); return np.roll(q,-r,0)
S=[(ch,feat(patch(upright(i),0)),i) for i,ch in SE]; S=[s for s in S if s[1] is not None]
extra=[('退',11060,24800)]
print('본보기',len(S),{c:sum(s[0]==c for s in S) for c in set(s[0] for s in S)})
A=np.array([s[1] for s in S]); lab=np.array([s[0] for s in S])
def classify(i,skip=False):
    q=upright(i); best=[]
    for r in range(4):
        v=feat(patch(q,r))
        if v is None: return '',1.,0
        d=A@v
        if skip: d=np.where([s[2]==i for s in S],-9,d)
        for c in set(lab): m=np.sort(d[lab==c])[-3:].mean() if (lab==c).sum()>=3 else d[lab==c].max(); best.append((m,c,r))
    best.sort(reverse=True); second=next(b for b in best if b[1]!=best[0][1]); return best[0][1],float(best[0][0]),float(best[0][0]-second[0])
ok=sum(classify(s[2],True)[0]==s[0] for s in S); print('본보기끼리 맞힘',ok,'/',len(S))
T=[(860,1150,[94,175,250,334,417,497,580,663,745,893,978,1060,1130,1218,1307,1387,1479,1565,1647],80,155,'房房門房厨房房廳 房房門廳厨房廳廳 ','房房門房厨房房廳 房房門廳厨房廳  '),(860,1590,[37,123,201,277,354,431,507,587,663,815,895,982,1052,1137,1222,1311,1393,1480,1586],98,172,'門房厨房房廳廳房 廳廳廳廳廳廳廳  ','門房厨房房廳廳房 廳廳廳廳廳廳廳  ')]
n=g=0; mis=[]
for x,y,X,y1,y2,t1,t2 in T:
    for j,(a,b) in enumerate(zip(X,X[1:])):
        for yy,t in((y1,t1),(y2,t2)):
            if t[j]==' ': continue
            i=near(OX+x*k+(a+b)/2,OY+y*k+(yy if t[j]!='門' else (y1+y2)/2))
            if i is None: continue
            c=classify(i); n+=1; g+=c[0]==t[j]; 
            if c[0]!=t[j]: mis.append((t[j],c[0]))
print('시험(본보기에 없는 바깥마당 행각)',g,'/',n,mis)
R=[]
for i,c in enumerate(C):
    lo=min(np.hypot(*(Q[i][1]-Q[i][0])),np.hypot(*(Q[i][2]-Q[i][1])))
    R.append(('退',1,1) if lo<44 else ('',1,1) if c['t']<.012 else classify(i))
# 厠(뒷간)이 적힌 칸 44곳의 가운데 화소. 본보기에 없어 廳·厨·退로 읽던 글자여서, 닮은 칸을 1개씩 확대해 읽고 자리로 적었다(2027-01-01)
CHEUK=[[14370,25136],[11875,28707],[13916,25208],[6989,10154],[2169,25307],[9203,24753],[1756,21230],[13636,19312],[2132,25271],[11528,25191],[13576,19313],[9257,24773],[5956,20743],[12726,19320],[2095,25235],[5954,20685],[983,18223],[1325,21680],[5953,20628],[7302,23187],[5860,13752],[994,18282],[13696,19312],[970,17210],[1814,21230],[9415,24169],[5766,19724],[1528,24484],[2937,24001],[9471,24187],[2029,25163],[7251,23166],[2380,22125],[5958,20799],[5998,21116],[2063,25200],[10546,10827],[7198,23145],[1005,18339],[5588,21610],[8143,11006],[7357,23208],[4831,21545],[2857,21058]]
for x,y in CHEUK: R[near(x,y)]=('厠',1,1)
json.dump([dict(ch=r[0],s=round(r[1],3),m=round(r[2],3)) for r in R],open('out/palace_kan/letters.json','w'),ensure_ascii=False)
import collections; print(collections.Counter(r[0] for r in R)); print('믿기 어려운 것(차이 .03 아래)',sum(r[2]<.03 for r in R))
