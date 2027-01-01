"""동궐도형 고해상도 화소 → 뷰어 좌표(x 동쪽, y 북쪽)."""
import sys, os, numpy as np, json
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
_c=os.getcwd(); os.chdir(H)
from strips2 import f as F0
os.chdir(_c)
K=np.load(H+'/new2old.npy'); BN=lambda q:np.stack([((q[:,0]-8683)/8683)**i*((q[:,1]-15000)/15000)**j for i in range(5) for j in range(5-i)],1)
old=lambda q:BN(np.atleast_2d(np.asarray(q,float)))@K
tb=lambda p:np.c_[-1012+(p[:,0]-60)/660*86,768-(p[:,1]-230)/630*134]      # 대보단 일곽
def g0(q):
    o=old(q); r=F0(o); b=(o[:,0]<690)&(o[:,1]<930)&~((o[:,0]>560)&(o[:,0]<620)&(o[:,1]>740))&~((o[:,0]>500)&(o[:,0]<560)&(o[:,1]>840))
    if b.any(): r[b]=tb(o[b])
    return r
