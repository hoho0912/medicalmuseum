"""뷰어에 있던 궁궐 모델의 처마 가운데가 평면(OSM, 2020년 정사영상의 지붕과 같음)에서 얼마나 벗어났는지"""
import sys,json,numpy as np; sys.path[:0]=['scripts']; import measure_plan_corners as Q; from shapely.geometry import MultiPoint,Polygon
B={b['id']:b for b in json.load(open('viewer/data/buildings.json'))}; O={}
for i,b in B.items():
    if b.get('category')!='palace' or not(-490<b['center'][0]<-150 and -380<b['center'][1]<260): continue
    v=np.array([q[4] for q in Q.glb_vertices(f'viewer/assets/models/{i}.glb')]).reshape(-1,3); c=np.array(b['center']); y=v[:,1]; e=v[y>np.percentile(y,99.9)*.5][:,[0,2]]; e=e+c if abs(e.mean(0)).max()<60 else e
    m=np.array(MultiPoint(e[::7]).minimum_rotated_rectangle.exterior.coords)[:4].mean(0); p=np.array(Polygon(b['plan']).minimum_rotated_rectangle.exterior.coords)[:4].mean(0); d=p-m; O[i]=d.round(2).tolist(); print(i,b['name'],'옮길 값 동',round(d[0],2),'남',round(d[1],2),'처마',np.ptp(e,0).round(1),b['eras'][:1])
json.dump({i:O[i] for i in ('w170199436','w170199402','w170199411','w613392452','w613392451')},open('out/palace_kan/shift5.json','w'))
