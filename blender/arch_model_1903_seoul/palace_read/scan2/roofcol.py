"""지붕 기와의 평균색을 무늬 그림에서 구한다. 위를 보는 면 가운데 처마 높이 위의 것만 넓이만큼 센다"""
import json,sys,glob,numpy as np,cv2
O=sys.argv[1]; L=lambda c:np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4); G=lambda c:np.where(c<=.0031308,c*12.92,1.055*np.maximum(c,1e-9)**(1/2.4)-.055); R={}
for id in sys.argv[2:]:
    J=json.load(open(f'{O}/{id}.json')); P=[(m,np.fromfile(m['bin'],'f4').reshape(-1,3,5)) for m in J]; y=np.concatenate([p[:,:,1].ravel() for _,p in P]); lo,hi=np.percentile(y,1),np.percentile(y,99.5); S=np.zeros(3); w0=0; X=[]
    for m,p in P:
        a=p[:,1,:3]-p[:,0,:3]; b=p[:,2,:3]-p[:,0,:3]; n=np.cross(a,b); A=np.linalg.norm(n,axis=1)/2; ny=n[:,1]/np.maximum(2*A,1e-9); k=(ny>.6)&(ny<.97)&(p[:,:,1].mean(1)>lo+.5*(hi-lo)); 
        if not k.any(): continue
        f=np.array(m['fac'][:3]); c=np.ones((k.sum(),3))
        if m['img']:
            I=cv2.imread(m['img'])[:,:,::-1]; I=cv2.resize(I,(512,512),interpolation=cv2.INTER_AREA); uv=p[k][:,:,3:].mean(1)%1; c=L(I[(uv[:,1]*512).astype(int)%512,(uv[:,0]*512).astype(int)%512]/255.)
        S+=(c*f*A[k,None]).sum(0); w0+=A[k].sum()
    s=S/w0; R[id]=s.tolist(); print(f"{id:14s} 지붕 {w0:7.0f}㎡  화면색 {np.round(G(s)*255).astype(int)}  R/G {s[0]/s[1]:.3f}  B/G {s[2]/s[1]:.3f}")
json.dump(R,open(O+'/roofcol.json','w'))
