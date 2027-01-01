import json,numpy as np,cv2
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
C=json.load(open('out/palace_kan/cells2.json')); im=np.asarray(Image.open('/Users/hosan_korea/Downloads/GK09980_00_IL_0001_9999.jpg').convert('RGB'))[:,:,::-1]
from shapely.geometry import Polygon
from shapely.ops import unary_union
B=[c for c in C if c['t']<.012]; U=unary_union([Polygon(c['q']).buffer(8) for c in B]); U=[p for p in getattr(U,'geoms',[U]) if p.area>9000]
U.sort(key=lambda p:(p.centroid.y//600,p.centroid.x)); print(len(U)); T=[]
for n,p in enumerate(U):
    x0,y0,x1,y1=[int(v) for v in p.bounds]; m=130; b=im[max(0,y0-m):y1+m,max(0,x0-m):x1+m].copy(); cv2.polylines(b,[(np.array(p.exterior.coords)-[max(0,x0-m),max(0,y0-m)]).astype(int)],True,(0,120,255),4)
    k=min(1,420/max(b.shape[:2])); b=cv2.resize(b,None,fx=k,fy=k,interpolation=cv2.INTER_AREA); t=np.full((440,430,3),255,np.uint8); t[18:18+b.shape[0],:b.shape[1]]=b; cv2.putText(t,f'{n} {x0},{y0}',(3,13),0,.45,(0,0,255),1); T.append(t)
json.dump([list(map(list,p.exterior.coords)) for p in U],open('out/palace_kan/blank.json','w'))
for s in range(0,len(T),20):
    t=T[s:s+20]+[np.full((440,430,3),255,np.uint8)]*(20-len(T[s:s+20])); cv2.imwrite(f'/tmp/bl{s//20}.png',cv2.resize(np.vstack([np.hstack(t[r*5:r*5+5]) for r in range(4)]),None,fx=.86,fy=.86,interpolation=cv2.INTER_AREA))
