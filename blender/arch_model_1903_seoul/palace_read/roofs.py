"""지붕 윤곽끼리 겹친 곳을 전부 찾는다. 새로 그린 채(cgk_)는 세모에서, 있는 모델은 GLB 에서 처마 윤곽과 높이를 읽는다"""
import json,sys,numpy as np
sys.path.insert(0,'scripts'); from shapely.geometry import Polygon,MultiPoint; from shapely.ops import unary_union; from shapely.strtree import STRtree
M={m['id']:m for m in json.load(open('out/palace_kan/pack/meta.json'))}; G=open('out/palace_kan/pack/geometry.bin','rb').read(); B={b['id']:b for b in json.load(open('out/palace_kan/root/viewer/data/buildings.json'))}
def cgk(k):
    m=M[k]; T=np.concatenate([np.frombuffer(G,'f4',p['count']*8,p['offset']).reshape(-1,3,8)[:,:,:3] for p in m['prims'] if p['mat'] in (5,6,7)]); return T+[m['center'][0],0,m['center'][1]]
def outline(T):
    P=T[:,:,[0,2]]; a=(P[:,1]-P[:,0]); b=(P[:,2]-P[:,0]); ar=abs(a[:,0]*b[:,1]-a[:,1]*b[:,0]); return unary_union([Polygon(t).buffer(.01) for t in P[ar>1e-3]])
if __name__=='__main__':
    E={}; 
    for k in M:
        if k in B: T=cgk(k); E[k]=(outline(T),T)
    json.dump({k:[list(map(list,g.exterior.coords)) for g in (o.geoms if hasattr(o,'geoms') else [o])] for k,(o,_) in E.items()},open('/tmp/roofs.json','w')); print(len(E))
    # 있는 모델의 처마 윤곽: 땅에서 2.2 m 위에 있는 세모를 위에서 본 것
    import measure_plan_corners as Q
    OLD=[k for k,b in B.items() if b.get('category')=='palace' and not k.startswith('cgk_') and any(e<=5 for e in b['eras']) and -490<b['center'][0]<-150 and -380<b['center'][1]<260]
    man=json.load(open('out/palace_kan/root/viewer/assets/models/manifest.json'))['models']; O={}
    for k in OLD:
        r=Q.glb_vertices('viewer/'+man[k]['url'].split('?')[0][2:]); t=np.array([q[4] for q in r],float)
        if t.ndim!=3: print(k,'세모 아님',t.shape); continue
        if len(t)>60000: t=t[np.argsort(-abs(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,1]))[:60000]]
        t=t[t[:,:,1].min(1)>2.6]; o=outline(t) if len(t) else None
        if o is None: continue
        c=B[k]['center']; g=o.centroid
        if abs(g.x-c[0])>40: from shapely.affinity import translate as tr; o=tr(o,c[0],c[1])
        O[k]=o; print(k,B[k]['name'],[round(v,1) for v in o.bounds],round(o.area))
    HALL=[k for k in E if B[k]['name'] in('건극당','통화당','연희당','여휘당','문정전','숭문당') or k in('cgk_022','cgk_023')]
    W={k:Polygon(B[k]['plan']) for k in E}; F=[]
    for h,o in [(k,O[k]) for k in O]+[(k,E[k][0]) for k in HALL]:
        for k in E:
            if k==h or (k in HALL and h in HALL and k<h): continue
            e=set(B[k]['eras'])&set(B[h]['eras'])
            if not e or not E[k][0].intersects(o): continue
            a=E[k][0].intersection(o).area
            if a>.3: F.append((round(a,1),h,B[h]['name'],k,B[k]['name'],round(W[k].intersection(o).area,1),sorted(e)))
    F.sort(key=lambda f:-f[0]); print(len(F)); [print(*f) for f in F]; json.dump(F,open('out/palace_kan/roofs_hit.json','w'),ensure_ascii=False)
    import pickle; pickle.dump(dict(O=O,E={k:E[k][0] for k in E}),open('/tmp/roofs.pkl','wb'))
