"""검수에 붙일 자료 그림: 동궐도형(1908년 평면도)을 건물 자리에 맞춰 편 그림과 그 범위"""
import json,numpy as np,cv2
cv2.setNumThreads(4)
R={r['id']:r for r in json.load(open('blender/arch_model_1903_seoul/palace_kan.json'))}; M={m['id']:m for m in json.load(open('out/palace_kan/pack/meta.json'))}
SEL={'cgk_011':11,'cgk_213':213,'cgk_081':81,'cgk_205':205,'cgk_201':201,'cgk_057':57,'cgk_s5':None}
import os; os.environ['OPENCV_IO_MAX_IMAGE_PIXELS']=str(2**40)
from PIL import Image; Image.MAX_IMAGE_PIXELS=None
src=Image.open('/Users/hosan_korea/Downloads/GK09980_00_IL_0001_9999.jpg').convert('RGB'); print(src.size); out={}
for k,i in SEL.items():
    P=np.array(M[k]['plan'],float)*[1,-1]; c=P.mean(0); h=max(np.ptp(P[:,0]),np.ptp(P[:,1]))/2*1.12+3; s=2400/(2*h)
    if i is None:
        I=cv2.imread('viewer/assets/maps/map_1908_changgyeong.jpg'); A=np.array([[.5,0,-480],[0,-.5,440]],float)    # 화소 → 뷰어
    else:
        n=[r for r in R.values() if r['궁']=='창경궁' and np.hypot(*(np.add(r['a'],r['b'])/2-c))<h+14 and r['w']>1.95]; px,vw=[],[]
        for r in n:
            o,u,L=np.array(r['px'][0]) if 'px' in r else np.array(r['o']),None,None; px.append(o); vw.append(np.add(r['a'],r['b'])/2)
        r=R[i]; o=np.array(r['o'],float)
        A,*_=np.linalg.lstsq(np.c_[np.array(px,float),np.ones(len(px))],np.array(vw),rcond=None); A=A.T
        # 이 채의 가운데와 축에 닮음으로 맞춘다: 방향과 자리는 이 채, 축척은 척수
        a,b=np.array(r['a']),np.array(r['b']); e=(b-a)/np.hypot(*(b-a)); m=.303/7.22*np.hypot(*(b-a))/r['L']; print(k,'둘레 채',len(n),'가로 세로 축척',round(np.hypot(*A[:,0]),4),round(np.hypot(*A[:,1]),4),round(m,4))
        q=np.array([[*(o+d)] for d in ((0,0),(100,0),(0,100))]); g=(A[:,:2]@np.array([[1,0],[0,1]])); th=np.arctan2(g[1,0],g[0,0]); 
        # 도면의 채 방향(화소)은 뷰어 방향을 거꾸로 옮겨 구한 뒤 90도 단위로 둥글린다
        ax=np.linalg.solve(A[:,:2],e); ax/=np.hypot(*ax); ang=np.degrees(np.arctan2(ax[1],ax[0])); ro=np.radians(round(ang/90)*90) if abs(ang-round(ang/90)*90)<4 else np.radians(ang)
        ux=np.array([np.cos(ro),np.sin(ro)]); T=np.outer(e,ux)*m+np.outer(np.array([e[1],-e[0]]),np.array([-ux[1],ux[0]]))*m
        cen=(a+b)/2; A=np.c_[T,cen-T@o]; x0,y0=(o-h/m*1.5).astype(int); W=int(h/m*3); I=cv2.cvtColor(np.array(src.crop((x0,y0,x0+W,y0+W))),cv2.COLOR_RGB2BGR); A=np.c_[A[:,:2],A[:,2]+A[:,:2]@[x0,y0]]
    V=np.array([[s,0,-s*(c[0]-h)],[0,-s,s*(c[1]+h)]]); F=np.c_[V[:,:2]@A[:,:2],V[:,:2]@A[:,2]+V[:,2]]
    J=cv2.warpAffine(I,F,(2400,2400),flags=cv2.INTER_AREA if i else cv2.INTER_CUBIC,borderValue=(255,255,255)); d=f'out/palace_kan/ev/{k}'; os.makedirs(d,exist_ok=True); cv2.imwrite(f'{d}/_src.png',J); K=J.copy()
    cv2.polylines(K,[((V[:,:2]@P.T+V[:,2:]).T).astype(int)],True,(0,0,255),4); cv2.imwrite(f'/tmp/s_{k}.png',cv2.resize(K,(800,800),interpolation=cv2.INTER_AREA)); out[k]=dict(c=c.tolist(),h=h,center=M[k]['center'],plan=P.tolist())
json.dump(out,open('out/palace_kan/ev/_sel.json','w'))
cv2.imwrite('/tmp/s_all.png',np.vstack([np.hstack([cv2.imread(f'/tmp/s_{k}.png') for k in list(SEL)[j:j+3]]) for j in (0,3)]))
