# 실측 건물을 다시 만든다: run.sh [이름]
S=out/palace_kan/scan2; mkdir -p out/candidates/scan2
python3 - $1 > /tmp/scan2_args.txt <<'P'
import json,sys; sys.path.insert(0,'scripts'); import terrain_loader as tl
C=json.load(open('out/palace_kan/scan2/build.json')); b=json.load(open('viewer/data/buildings.json')); b={x['id']:x for x in (b if isinstance(b,list) else b['buildings'])}; D=tl.load_dem(era=1)
for n,c in C.items():
    if len(sys.argv)>1 and sys.argv[1]!=n: continue
    q=c.get('center') or b[c['id']]['center']; print(n,c['id'],q[0],q[1],round(float(tl.sample_dem(D,*q)),3))
P
while read n i x z g; do (node $S/fin.mjs $n out/candidates/scan2/$i.glb $x $z $g && node $S/clean.mjs out/candidates/scan2/$i.glb | grep 덩어리) & done < /tmp/scan2_args.txt; wait
