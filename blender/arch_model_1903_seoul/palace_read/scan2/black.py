"""실측 자료를 네모로 자를 때 생긴 검은 막음 면(무늬가 까맣고 세로로 놓인 면)의 세모 번호를 적는다. tone.mjs 가 회벽색으로 칠한다"""
import json,sys,numpy as np,cv2
O=sys.argv[1]
for id in sys.argv[2:]:
    J=json.load(open(f'{O}/{id}.json')); R=[]; n0=0; a0=0; A0=np.concatenate([np.fromfile(m['bin'],'f4').reshape(-1,3,5)[:,:,1].ravel() for m in J]); lo=np.percentile(A0,2)
    for m in J:
        p=np.fromfile(m['bin'],'f4').reshape(-1,3,5).astype(float); k=np.zeros(len(p),bool)
        if m['img']:
            I=cv2.imread(m['img']); h,w=I.shape[:2]; s=np.zeros(len(p))
            for q in ((1/3,1/3,1/3),(.7,.15,.15),(.15,.7,.15),(.15,.15,.7)): uv=np.einsum('ijk,j->ik',p[:,:,3:],np.array(q))%1; s=np.maximum(s,I[(uv[:,1]*h).astype(int)%h,(uv[:,0]*w).astype(int)%w].astype(int).sum(1))
            n=np.cross(p[:,1,:3]-p[:,0,:3],p[:,2,:3]-p[:,0,:3]); A=np.linalg.norm(n,axis=1)/2; k=(s<24)&(A>.004)&(abs(n[:,1])<A)&(p[:,:,1].mean(1)>lo-.5); n0+=k.sum(); a0+=A[k].sum()
        R.append(np.nonzero(k)[0].tolist())
    json.dump(R,open(f'{O}/black_{id}.json','w')); print(id,'검은 막음 면',n0,round(float(a0),1),'㎡')
