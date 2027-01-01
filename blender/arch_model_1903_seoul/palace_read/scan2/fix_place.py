"""실측 모델을 지금 뷰어에 있는 모델의 자리와 방향에 놓는다. 기준점(viewer/data/landmarks_3d.json)과 건물 자리는 옮기지 않는다.
항공사진·도면에 맞춰 옮기지 않는다: 1개 시기의 그림에 맞추면 같은 건물을 쓰는 다른 시기의 지도와 사진이 틀어진다."""
import json, numpy as np, cv2
S='out/palace_kan/scan2/'; C=json.load(open(S+'build.json')); B=json.load(open('viewer/data/buildings.json')); B=B if isinstance(B,list) else B['buildings']; CE={b['id']:b['center'] for b in B}; P=json.load(open(S+'place.json')); L=json.load(open('viewer/data/landmarks_3d.json'))
def tri(f): return np.fromfile(f,'f4').reshape(-1,3,3).astype(float)
def roof(T,f):                                        # 위쪽 지붕의 가운데와 방향(긴 변)
    y=T.reshape(-1,3); h=y[:,1]; q=y[h>h.min()+f*np.ptp(h)][:,[0,2]].astype('f4'); (c,(w,d),a)=cv2.minAreaRect(q); a=a if w>=d else a+90; return np.array(c,float),a%180,max(w,d),min(w,d)
F=dict(mjj=(.60,.60),hhm=(.62,.62),nsj=(.62,.62),ssj=(.62,.62))
for n,(fn,fo) in F.items():
    c=C[n]; T=tri(S+n+'.bin'); X=T.mean(1); k=np.ones(len(T),bool)
    for b in c['drop']: k&=~((X[:,0]>=b[0])&(X[:,0]<=b[1])&(X[:,2]>=b[2])&(X[:,2]<=b[3])&(X[:,1]>=b[4])&(X[:,1]<=b[5]))
    cn,an,ln,wn=roof(T[k],fn); co,ao,lo,wo=roof(tri(S+'old/'+c['id']+'.bin'),fo); ce=np.array(CE[c['id']]); co=co+ce
    y0=P[n]['yaw']; cand=[y0+d for d in (0,)]; best=y0; da=((ao-(an-y0)+90)%180)-90 if 0 else None      # 화면의 각은 z 가 아래여서 돌림(yaw)과 부호가 반대다
    res=(ao-((an-y0)%180)+90)%180-90; yaw=y0-res; print(n,c['id'],'옛 지붕',lo.round(1) if hasattr(lo,'round') else round(lo,1),round(wo,1),'실측',round(ln,1),round(wn,1),'옛 방향',round(ao,1),'실측 방향',round((an-y0)%180,1),'돌림',round(y0,1),'→',round(yaw,1),'옛 가운데',co.round(2),'앞서 놓은 곳과의 차',(co-(np.array(P[n]['at']))).round(2))
    P[n]=dict(yaw=round(float(yaw),2),pin=[round(float(v),3) for v in cn],at=[round(float(v),3) for v in co])
json.dump(P,open(S+'place.json','w'),indent=1)
# 십자각 2채는 지붕이 십자 모양이어서 지붕 네모로 방향을 정하지 못한다. 지금 평면의 가운데(기준점)에 몸체 가운데를, 행각 쪽 변의 방향에 행각 쪽을 맞춘다
P['nsj']=dict(yaw=5.2,pin=[19.25,3.38],at=CE['w788189948']); P['ssj']=dict(yaw=5.5,pin=[3.6,3.9],at=CE['w788189949'])
# 빈양문은 기준점이 아니다. 명정전 뒤 복도에 이어진 건물이어서, 실측에서 명정전과 떨어진 거리와 방향을 그대로 지킨다(명정전을 따라 놓는다)
def T_(v): a=np.radians(v['yaw']); c,s=np.cos(a),np.sin(a); R=np.array([[c,s],[-s,c]]); return R,np.array(v['at'])-R@np.array(v['pin'])
m0=dict(yaw=93.61,pin=[3.06,5.72],at=[-359.668,-36.51]); b0=dict(yaw=-87.4,pin=[7.6,5.5],at=[-384.2,-35.8]); R0,t0=T_(m0); R1,t1=T_(P['mjj']); D=R1@R0.T; at=D@(np.array(b0['at'])-t0)+t1; P['bym']=dict(yaw=round(b0['yaw']+P['mjj']['yaw']-m0['yaw'],2),pin=b0['pin'],at=at.round(3).tolist()); print('빈양문',P['bym'],'지금 평면 가운데 -383.4,-35.5')
P['c205']=dict(yaw=0,pin=[0,0],at=[-360.73,-14.2]); P['c201']=dict(yaw=0,pin=[0,0],at=[-381.67,-23.53]); json.dump(P,open(S+'place.json','w'),indent=1)
