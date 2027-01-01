"""전각과 행각의 지붕이 서로 뚫는 곳을 높이로 찾는다. 0.1 m 칸마다 지붕의 위 높이와 아래 높이를 적고, 두 높이 구간이 겹치면 뚫은 것이다"""
import json,sys,pickle,os,numpy as np,cv2
sys.path[:0]=['scripts','out/palace_kan']; from roofs import M,G,B
S=.1
def raster(T,o,n):
    """T: 세모(x,y,z). 돌려주는 것: 위 높이, 아래 높이"""
    P=((T[:,:,[0,2]]-o)/S); y=T[:,:,1]; up=np.full(n,-99.,'f4'); lo=np.full(n,99.,'f4')
    i=np.argsort(y.mean(1)); Q=np.round(P*16).astype('i4')
    for k in i: cv2.fillConvexPoly(up,Q[k],float(y[k].mean()),cv2.LINE_8,4)
    for k in i[::-1]: cv2.fillConvexPoly(lo,Q[k],float(y[k].mean()),cv2.LINE_8,4)
    return up,lo
def halls():
    f='/tmp/halls.pkl'
    if os.path.exists(f): return pickle.load(open(f,'rb'))
    import measure_plan_corners as Q; man=json.load(open('viewer/assets/models/manifest.json'))['models']; H={}
    for k,b in B.items():
        if b.get('category')!='palace' or k.startswith('cgk_') or not any(e<=5 for e in b['eras']) or not(-490<b['center'][0]<-150 and -380<b['center'][1]<260): continue
        t=np.array([q[4] for q in Q.glb_vertices('viewer/'+man[k]['url'].split('?')[0][2:])],float); t=t+[b['center'][0],0,b['center'][1]] if abs(t[:,:,0].mean())<40 else t
        a=abs((t[:,1,0]-t[:,0,0])*(t[:,2,2]-t[:,0,2])-(t[:,1,2]-t[:,0,2])*(t[:,2,0]-t[:,0,0])); t=t[a>2e-4]; H[k]=t.astype('f4')
    O=json.load(open('out/palace_kan/shift5.json')); H={k:(t+np.array([O[k][0],0,O[k][1]],'f4') if k in O else t) for k,t in H.items()}
    pickle.dump(H,open(f,'wb')); return H
def tri(k):
    m=M[k]
    if not m['prims']:
        import measure_plan_corners as Q; return (np.array([q[4] for q in Q.glb_vertices(f'out/candidates/palace_kan/{k}.glb')],float)+[m['center'][0],0,m['center'][1]]).astype('f4')
    return np.concatenate([np.frombuffer(G,'f4',p['count']*8,p['offset']).reshape(-1,3,8)[:,:,:3] for p in m['prims']])+[m['center'][0],0,m['center'][1]]
if __name__=='__main__':
    H=halls(); HN=[k for k in M if k in B and B[k]['name'] in('건극당','통화당','연희당','문정전','숭문당') or k in('cgk_022','cgk_023')]; K=[k for k in M if k in B]; A={}
    for k in K: A[k]=tri(k)
    out=[]
    for h in list(H)+HN:
        t=(H[h] if h in H else A[h]); t=t+[0,B[h]['groundY'],0]; o=t[:,:,[0,2]].min((0,1))-.3; n=tuple(np.ceil((t[:,:,[0,2]].max((0,1))-o+.3)/S).astype(int)[::-1]); r=t[t[:,:,1].min(1)>B[h]['groundY']+2.6]; hu,hl=raster(r,o,n); w=t[(t[:,:,1].max(1)>B[h]['groundY']+1.6)&(t[:,:,1].min(1)<B[h]['groundY']+2.4)]
        for k in K:
            if k==h or (k in HN and h in HN and k<h) or not set(B[k]['eras'])&set(B[h]['eras']): continue
            T=A[k]+[0,B[k]['groundY'],0]; b0,b1=T[:,:,[0,2]].min((0,1)),T[:,:,[0,2]].max((0,1))
            if (b1<o).any() or (b0>o+np.array(n[::-1])*S).any(): continue
            c=((T[:,:,[0,2]].max(1)>o)&(T[:,:,[0,2]].min(1)<o+np.array(n[::-1])*S)).all(1); T=T[c]
            if not len(T): continue
            ku,kl=raster(T,o,n); both=(hu>0)&(ku>0); p=both&(ku>hl+.05)&(ku<99)        # 행각의 꼭대기가 전각 지붕의 아래 면보다 높은 칸
            a,q=both.sum()*S*S,p.sum()*S*S
            if a>.3: ys,xs=np.nonzero(p if q>0 else both); out.append((round(float(q),1),round(float(a),1),h,B[h]['name'],k,B[k]['name'],sorted(set(B[k]['eras'])&set(B[h]['eras']))[:2],round(float((ku-hl)[both].max()),2),[round(float(v),1) for v in (o[0]+xs.mean()*S,o[1]+ys.mean()*S)]))
    out.sort(key=lambda r:-r[0]); print('뚫은 짝',sum(r[0]>.2 for r in out),'처마 밑으로만 지나는 짝',sum(r[0]<=.2 for r in out)); [print(*r) for r in out]; json.dump(out,open('out/palace_kan/pierce.json','w'),ensure_ascii=False)
