"""남십자각 실측 무늬의 남쪽 벽에 난 구멍 얼룩 2곳을 같은 널의 옆 색으로 메운다(/tmp/wallM.npy: 벽을 정면으로 편 화소 → 무늬 그림 화소)"""
import cv2,numpy as np
M=np.load('/tmp/wallM.npy'); I=cv2.imread('out/palace_kan/scan2/src/MJJ_SSJGTex1_L.jpg'); W=cv2.remap(I,M[:,:,0],M[:,:,1],cv2.INTER_LINEAR); O=I.copy()
for (x0,x1,y0,y1),(dx,dy) in (((322,455,200,284),(-72,0)),((62,160,108,184),(0,-74))):
    A=np.zeros(I.shape,'f8'); N=np.zeros(I.shape[:2])
    for y in range(y0,y1):
        for x in range(x0,x1):
            u,v=np.round(M[y,x]).astype(int); sx,sy=x+dx,y+dy
            if dx: sx=262+(x-x0)%56          # 같은 높이의 왼쪽 깨끗한 부분
            c=W[sy,sx].astype(float)
            for a in (0,1): 
                for b in (0,1): A[min(v+a,I.shape[0]-1),min(u+b,I.shape[1]-1)]+=c; N[min(v+a,I.shape[0]-1),min(u+b,I.shape[1]-1)]+=1
    k=N>0; O[k]=(A[k]/N[k][:,None]).astype('u1')
cv2.imwrite('out/palace_kan/scan2/src/MJJ_SSJGTex1_L_fix.jpg',O,[cv2.IMWRITE_JPEG_QUALITY,95]); cv2.imwrite('/tmp/wallF.png',np.vstack([W,cv2.remap(O,M[:,:,0],M[:,:,1],cv2.INTER_LINEAR)]))
# 햇빛에 바랜 분홍색 벽과 벽에 굳은 처마 그림자: 벽의 붉은 칠만 행각 벽의 붉은색으로 맞춘다. 돌, 기와, 단청은 건드리지 않는다
import json
F='out/palace_kan/scan2/src/MJJ_SSJGTex1_L_fix.jpg'; J=json.load(open('/tmp/rd/raw_ssj.json')); p=np.fromfile(J[0]['bin'],'f4').reshape(-1,3,5).astype(float); H,Wd=O.shape[:2]
n=np.cross(p[:,1,:3]-p[:,0,:3],p[:,2,:3]-p[:,0,:3]); ny=abs(n[:,1])/np.maximum(np.linalg.norm(n,axis=1),1e-9); c=p[:,:,:3].mean(1)
k=(ny<.35)&(c[:,1]>5.9)&(c[:,1]<10.05)&(c[:,0]>-3.2)&(c[:,2]>-.6)&(c[:,2]<7.6)&~((c[:,0]>7.9)&(c[:,2]>5.75))&~((c[:,0]<.3)&(c[:,2]<1.15)); m=np.zeros((H,Wd),'u1')
for t in p[k]: cv2.fillConvexPoly(m,np.round(t[:,3:]%1*[Wd,H]*16).astype('i4'),1,cv2.LINE_8,4)
m=cv2.dilate(m,np.ones((3,3),'u1')); f=O.astype('f4'); b,g,r=f[:,:,0],f[:,:,1],f[:,:,2]; red=(m>0)&(r>g*1.22)&(r>b*1.05); L=f.mean(2)
w=red.astype('f4'); lo=cv2.GaussianBlur(L*w,(0,0),4)/np.maximum(cv2.GaussianBlur(w,(0,0),4),1e-3); q=np.clip((L/np.maximum(lo,1))**.8,.55,1.35)
T=np.array([50,54,104.],'f4'); X=f.copy(); X[red]=np.clip(T*q[red][:,None],0,255); a=cv2.GaussianBlur(red.astype('f4'),(0,0),.7)[:,:,None]; cv2.imwrite(F,(f*(1-a)+X*a).astype('u1'),[cv2.IMWRITE_JPEG_QUALITY,95]); print('붉은 벽 화소',int(red.sum()),'앞 평균',f[red].mean(0).round())
