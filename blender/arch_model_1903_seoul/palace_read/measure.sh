node out/palace_kan/split.mjs; cp out/candidates/palace_kan/cgk_201.glb out/candidates/palace_kan/cgk_205.glb out/palace_kan/each/; cd out/palace_kan/root; IDS=$(python3 -c "
import json;print(' '.join(b['id'] for b in json.load(open('viewer/data/buildings.json')) if b['id'].startswith('cgk_')))"); echo $IDS | tr ' ' '\n' | xargs -P 6 -n 28 sh -c 'python3 scripts/measure_plan_corners.py --glb-dir ../each --ids "$@"' _ > ../measure.txt 2>../measure.err; cd ../../..; python3 - <<'Y'
import json,re
t=open('out/palace_kan/measure.txt').read(); d=json.JSONDecoder(); i=0; R=[]
while i<len(t):
    m=re.search(r'[\[{]',t[i:])
    if not m: break
    i+=m.start()
    try: o,j=d.raw_decode(t[i:])
    except Exception: i+=1; continue
    i+=j; R+=o if isinstance(o,list) else ([o] if 'planCornerMaxM' in o else [dict(v,id=k) if isinstance(v,dict) else v for k,v in o.items()])
json.dump(R,open('out/palace_kan/measure.json','w'),ensure_ascii=False); f=lambda x: x if isinstance(x,(int,float)) else 0
print('모두',len(R),'값 없음',[r.get('id') for r in R if r.get('planCornerMaxM') is None][:9],'모서리 0.5m 넘음',[(r['id'],r['planCornerMaxM']) for r in R if f(r.get('planCornerMaxM'))>.5],'용마루 2도 넘음',[(r['id'],r['ridgeDiffDeg']) for r in R if f(r.get('ridgeDiffDeg'))>2]); print('최대',max(f(r.get('planCornerMaxM')) for r in R),max(f(r.get('ridgeDiffDeg')) for r in R))
Y
