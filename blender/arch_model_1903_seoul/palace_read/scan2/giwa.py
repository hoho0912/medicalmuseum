"""명정전 실측(국가유산청)의 지붕면을 정면으로 편 그림에서 이어 붙는 기와 무늬와 요철(노멀) 무늬를 만든다. 블렌더로 만든 건물과 담장 지붕이 함께 쓴다."""
import cv2,numpy as np
A=cv2.imread('/tmp/sl_e.png').astype('f4'); D=np.load('/tmp/sl_e.png.npy'); D=cv2.resize(D,(A.shape[1],A.shape[0]),interpolation=cv2.INTER_CUBIC); H0=-D; H0-=cv2.GaussianBlur(H0,(0,0),60)
g=cv2.cvtColor(A.astype('u1'),cv2.COLOR_BGR2GRAY).astype('f4').mean(0); g-=cv2.GaussianBlur(g[None],(0,0),40)[0]; n=len(g); ac=[float((g[:n-k]*g[k:]).mean()) for k in range(n//2)]
P=max(range(1650,1100,-1) if 0 else range(1950//1,int(1000),-1),key=lambda k:ac[k] if k<len(ac) else -9); p2=max(range(100,150),key=lambda k:ac[k]); m=16; best=max(range(int(p2*8*.93),min(len(ac),int(p2*8*1.07))),key=lambda k:ac[k]); print('2골',p2,'16골 폭 px',best,'m',round(best/171,3))
W=best; Hh=A.shape[0]; f=60; Ht=Hh-f; x0=(A.shape[1]-W-60)//2
def tile(I):
    B=I[:,x0:x0+W+60].copy(); w=np.linspace(0,1,60)[None,:]; w=w[...,None] if I.ndim==3 else w; T=B[:,:W].copy(); T[:,:60]=B[:,W:W+60]*(1-w)+B[:,:60]*w           # 좌우를 잇는다
    v=np.linspace(0,1,f)[:,None]; v=v[...,None] if I.ndim==3 else v; R=T[:Ht].copy(); R[:f]=T[Ht:Ht+f]*(1-v)+T[:f]*v; return R                                              # 위아래를 잇는다
C=tile(A); L=cv2.cvtColor(C.astype('u1'),cv2.COLOR_BGR2GRAY).astype('f4')[...,None]; C=L+(C-L)*.5; low=cv2.GaussianBlur(np.tile(C,(3,3,1)),(0,0),120)[C.shape[0]:2*C.shape[0],C.shape[1]:2*C.shape[1]]; C=np.clip(C-low+low.mean((0,1)),0,255)                       # 붉은 기와 조각의 채도와 큰 얼룩을 줄인다
Z=tile(H0); Z=cv2.GaussianBlur(np.tile(Z,(3,3)),(0,0),2.2)[Ht:2*Ht,W:2*W]; gx=(np.roll(Z,-1,1)-np.roll(Z,1,1))/2*171; gy=(np.roll(Z,-1,0)-np.roll(Z,1,0))/2*171; N=np.dstack([-gx,gy,np.ones_like(Z)*1.15]); N/=np.linalg.norm(N,axis=2,keepdims=True)
S=1024; a=cv2.resize(C,(S,S),interpolation=cv2.INTER_AREA).round().astype('u1'); nn=cv2.resize(((N*.5+.5)*255).astype('f4'),(S,S),interpolation=cv2.INTER_AREA).round().astype('u1')
cv2.imwrite('out/palace_kan/scan2/tex/giwa_scan_albedo.jpg',a,[1,88]); cv2.imwrite('out/palace_kan/scan2/tex/giwa_scan_normal.jpg',nn[:,:,::-1],[1,90]); print('무늬 크기 m',round(W/171,3),round(Ht/171,3),'평균색',a.reshape(-1,3).mean(0).round())
cv2.imwrite('/tmp/gt.png',np.hstack([np.tile(a,(2,2,1))[::2,::2],np.tile(nn[:,:,::-1],(2,2,1))[::2,::2]]))
