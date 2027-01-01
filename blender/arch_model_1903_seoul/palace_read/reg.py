import numpy as np, cv2, json
a=cv2.imread('out/palace_kan/old.jpg',0); print(a.shape)
from PIL import Image; Image.MAX_IMAGE_PIXELS=None
im=Image.open('/Users/hosan_korea/Downloads/GK09980_00_IL_0001_9999.jpg'); im.draft('L',(4400,7600)); im=im.convert('L'); k=3600/im.size[0]; s=17367/3600; b=np.asarray(im.resize((3600,int(round(30000/s))),Image.LANCZOS)); print(b.shape)
S=cv2.SIFT_create(60000,contrastThreshold=.015); ka,da=S.detectAndCompute(a,None); kb,db=S.detectAndCompute(b,None); print(len(ka),len(kb))
m=cv2.FlannBasedMatcher(dict(algorithm=1,trees=4),dict(checks=48)).knnMatch(da,db,k=2); g=[x for x,y in m if x.distance<.72*y.distance]
A=np.float64([ka[x.queryIdx].pt for x in g]); B=np.float64([kb[x.trainIdx].pt for x in g])*s
H,ok=cv2.findHomography(A,B,cv2.RANSAC,14); ok=ok.ravel()>0; print('맞은 점',ok.sum(),'/',len(g)); A,B=A[ok],B[ok]
def basis(p,d=4):
    x,y=(p[:,0]-1772)/1772,(p[:,1]-3108)/3108; return np.stack([x**i*y**j for i in range(d+1) for j in range(d+1-i)],1)
BN=lambda q:np.stack([((q[:,0]-8683)/8683)**i*((q[:,1]-15000)/15000)**j for i in range(5) for j in range(5-i)],1)
K=np.linalg.lstsq(BN(B),A,rcond=None)[0]; r=np.hypot(*(BN(B)@K-A).T); k=r<np.percentile(r,97); K=np.linalg.lstsq(BN(B[k]),A[k],rcond=None)[0]; r=np.hypot(*(BN(B[k])@K-A[k]).T); print('새→옛 화소 어긋남(옛 화소) 가운데',np.median(r).round(2),'95%',np.percentile(r,95).round(2))
np.save('out/palace_kan/new2old.npy',K)
