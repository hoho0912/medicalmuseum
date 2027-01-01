"""프로그램이 놓친 줄을 그림에서 읽은 네 모서리와 칸 수로 더하고, 무리를 다시 묶는다."""
import numpy as np, json
from shapely.geometry import Polygon
from shapely.strtree import STRtree
C=[dict(q=c['q'],t=c['t']) for c in json.load(open('out/palace_kan/cells.json'))]+[dict(q=q,t=.2) for q in json.load(open('out/palace_kan/cells_rot.json'))]
F={'s1':(10000,21500,.42),'s6':(5000,21500,.31),'r1':(5000,24000,.31),'r3':(0,18600,.5),'s7':(9200,25200,.28),'f':(0,0,1)}
ROW=[('r3',(611,208),(643,203),(697,505),(661,513),1,11),('r3',(591,211),(611,208),(622,290),(606,293),1,3),('r3',(1163,786),(1203,794),(1193,853),(1152,845),2,2),
 ('f',(10560,20071),(10710,20071),(10710,20116),(10560,20116),3,1),
 ('s1',(463,1493),(527,1512),(520,1535),(455,1515),3,1),('s1',(1034,1492),(1056,1492),(1056,1527),(1034,1527),1,2),('s1',(1033,1527),(1097,1527),(1097,1552),(1033,1552),4,1),
 ('s1',(62,1410),(72,1414),(55,1456),(45,1452),1,2),('s1',(191,1459),(204,1464),(190,1503),(176,1498),1,2),('s1',(229,1521),(250,1527),(243,1551),(222,1545),1,1),
 ('s1',(583,843),(717,843),(717,883),(583,883),3,1),
 ('r1',(966,104),(1035,127),(1028,150),(958,128),4,1),('r1',(1218,191),(1281,211),(1274,231),(1211,212),3,1),('r1',(1349,185),(1423,208),(1417,228),(1343,206),4,1),
 ('s6',(1141,1148),(1160,1153),(1147,1199),(1128,1194),1,3),('r1',(1345,512),(1433,541),(1426,562),(1338,534),5,1),('s6',(1160,1322),(1177,1330),(1163,1362),(1146,1354),1,2),('s6',(1160,1381),(1177,1389),(1170,1404),(1153,1396),1,1),('s6',(1064,1104),(1085,1121),(1076,1135),(1056,1118),2,1),
 ('s7',(520,239),(552,239),(552,252),(520,252),2,1)]
P=[Polygon(c['q']) for c in C]; T=STRtree(P); add=0
for f,a,b,c,d,n,m in ROW:
    x,y,k=F[f]; a,b,c,d=[np.array(p,float)/k+[x,y] for p in (a,b,c,d)]
    L=lambda u,v:(a*(1-u)+b*u)*(1-v)+(d*(1-u)+c*u)*v
    for i in range(n):
        for j in range(m):
            q=[L(i/n,j/m),L((i+1)/n,j/m),L((i+1)/n,(j+1)/m),L(i/n,(j+1)/m)]; p=Polygon(q)
            if any(P[h].intersection(p).area>.3*min(p.area,P[h].area) for h in T.query(p)): continue
            C.append(dict(q=[[round(float(v),1) for v in r] for r in q],t=.1)); add+=1
P=[Polygon(c['q']) for c in C]; T=STRtree(P); par=list(range(len(C)))
def root(i):
    while par[i]!=i: par[i]=par[par[i]]; i=par[i]
    return i
for i,p in enumerate(P):
    b=p.buffer(6)
    for j in T.query(b):
        if j>i and b.intersection(P[j]).area>6*18: par[root(j)]=root(i)
G={}
for i in range(len(C)): G.setdefault(root(i),[]).append(i)
g=0
for _,ii in sorted(G.items(),key=lambda t:(P[t[1][0]].centroid.y//400,P[t[1][0]].centroid.x)):
    for i in ii: C[i]['g']=g
    g+=1
json.dump(C,open('out/palace_kan/cells2.json','w')); print('더한 칸',add,'모두',len(C),'무리',g)
