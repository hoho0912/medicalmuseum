#!/usr/bin/env python3
"""동궐도형의 칸대로 그린 창경궁 건물(cgk_)을 뷰어의 건물 자료와 모델 목록에 넣는다.

자료는 blender/arch_model_1903_seoul/palace_pack.py 가 적은 meta.json, 모델은 scripts/pack_palace_kan.mjs 가 묶은 palace_kan_pack.glb 이다.
  0기        동궐도형(규장각 奎貴9980)의 건물
  1기～5기   1908년 4월 창경궁급비원평면도(장서각 RD04548)에 남아 있는 건물. 2기부터는 창경원 시기의 도면을 정하기 전까지 이 평면도를 쓴다
  6기·7기    바꾸지 않는다(지금 있는 건물의 모델을 그대로 쓴다)
쓰는 법: python3 scripts/build_palace_kan_data.py <meta.json> [--root <뷰어가 든 폴더>]   (여러 번 돌려도 같다)
"""
import argparse, json, math, os, sys
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(BASE, 'scripts'))
import terrain_loader as tl  # noqa: E402
ap = argparse.ArgumentParser(); ap.add_argument('meta'); ap.add_argument('--root', default=BASE); A = ap.parse_args()
BP, MP = os.path.join(A.root, 'viewer/data/buildings.json'), os.path.join(A.root, 'viewer/assets/models/manifest.json')
blds = [b for b in json.load(open(BP, encoding='utf-8')) if not b['id'].startswith('cgk_')]; man = json.load(open(MP, encoding='utf-8')); M = man['models'] = {k: v for k, v in man['models'].items() if not k.startswith('cgk_')}
DEM = {e: tl.load_dem(era=e) for e in range(8)}; ground = lambda e, p: float(tl.sample_dem(DEM[e], *p))
OLD = {k: [6, 7] for k in ('w788188054', 'w788188055', 'w380863266', 'w612979929')}   # 명정전 일곽·문정전 일곽·숭문당·수강재의 옛 모델은 지금 모습(6·7기)에만 둔다
for b in blds:
    if b['id'] in OLD: b['eras'] = OLD[b['id']]; b['eraNames'] = {k: v for k, v in b['eraNames'].items() if int(k[3:]) in b['eras']}


def clip(P, Q):                                               # 볼록한 네모끼리 겹친 넓이
    area = lambda R: abs(sum(R[i][0] * R[(i + 1) % len(R)][1] - R[(i + 1) % len(R)][0] * R[i][1] for i in range(len(R)))) / 2 if len(R) > 2 else 0
    s = sum((Q[(i + 1) % len(Q)][0] - Q[i][0]) * (Q[(i + 1) % len(Q)][1] + Q[i][1]) for i in range(len(Q))); Q = Q if s < 0 else Q[::-1]; R = P
    for i in range(len(Q)):
        a, b = Q[i], Q[(i + 1) % len(Q)]; f = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]); N = []
        for j in range(len(R)):
            p, q = R[j], R[(j + 1) % len(R)]; fp, fq = f(p), f(q)
            if fp >= 0: N.append(p)
            if fp * fq < 0: t = fp / (fp - fq); N.append([p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])])
        R = N
        if len(R) < 3: return 0
    return area(R)


rect = lambda b: b['plan'] if len(b['plan']) == 4 else None
def inside(p, P):
    c = False
    for i in range(len(P)):
        a, b = P[i], P[i - 1]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]: c = not c
    return c
near = [b for b in blds if b.get('plan') and -490 < b['center'][0] < -160 and -380 < b['center'][1] < 260 and b['id'] not in OLD]
G = 11; skip, n = [], 0
for m in json.load(open(A.meta, encoding='utf-8')):
    a, b, c, d = m.get('quad') or m['plan']; pts = [[a[0] + (b[0] - a[0]) * (i + .5) / G + (d[0] - a[0]) * (j + .5) / G, a[1] + (b[1] - a[1]) * (i + .5) / G + (d[1] - a[1]) * (j + .5) / G] for i in range(G) for j in range(G)]
    eras, hit = [], {}
    for e in m['eras']:                                       # 그 시기에 이미 모델이 있는 건물의 자리이면 넣지 않는다
        o = next((x for x in near if e in x['eras'] and sum(inside(p, x['plan']) for p in pts) > .2 * len(pts)), None)
        if o: hit[e] = o['id'] + ' ' + o['name']
        else: eras.append(e)
    if hit: skip.append((m['id'], m['name'], sorted(set(hit.values())), sorted(hit)))
    if not eras: continue
    n += 1; cen = m['center']; e0 = eras[0]; gy = [ground(e0, p) for p in pts]; nm = m.get('names'); label = bool(m.get('label'))
    src = ('고지도 — 1908년 4월 「창경궁급비원평면도」(장서각 RD04548)에 빗금으로 그려진 건물' if m.get('plan1908') else '고지도 — 「동궐도형」(규장각 奎貴9980, 1907～1910년 무렵)에 그려진 칸 수와 폭')
    if m.get('glb'): src = '3D 스캔 — 국가유산청 창경궁 3차원 실측(공공데이터포털)'
    name = lambda e: (nm['0'] if e == 0 else nm['1']) if nm else m['name']
    blds.append(dict(id=m['id'], name=name(e0), category='palace', eras=eras, eraNames={f'era{e}': name(e) for e in eras}, plan=m['plan'], center=cen, groundY=round(ground(e0, cen), 2), minGroundY=round(min(gy), 2), maxGroundY=round(max(gy), 2),
        height=m['top'], levels=1, area=round(math.dist(a, b) * math.dist(b, c), 1), wall='#b8986b', roof='gable', roofColor='#34373a', tower=None, turret=None, flat=False, planKind='지붕선' if m.get('roofline') else '벽선', source=src + (' (지붕선)' if m.get('roofline') else ' (벽선)'), osm_id=None,
        note=m['note'] + ('' if m.get('glb') else ' 지붕 모양과 높이는 추정이다.'), isEraVariant=True, dataGrade='실측' if m.get('glb') else '윤곽', built=None, demolished=None, builtText='1908년 이전(지은 해 확인하지 못함)', demolishedText='연도 확인하지 못함',
        yearSource='동궐도형(규장각 奎貴9980)·창경궁급비원평면도(장서각 RD04548)', yearVerifiedBy='도면 대조(2027-01-01)', erasFrom='지도', **({} if label else {'noLabel': True})))
    M[m['id']] = dict(url='./assets/models/' + m.get('glb', 'palace_kan_pack.glb'), **({} if m.get('glb') else {'nodeName': m['id']}), version='2027-01-01-cgk3', offset=[0, 0, 0], rotationY=0, pinHeight=round(m['top'] + 1.5, 2), source=src)
fmt = open(BP, encoding='utf-8').read(400); ind = 1 if fmt.startswith('[\n {') else 2 if fmt.startswith('[\n  {') else None
open(BP, 'w', encoding='utf-8').write(json.dumps(blds, ensure_ascii=False, indent=ind, separators=None if ind else (',', ':')) + ('\n' if ind else ''))
fmt = open(MP, encoding='utf-8').read(200); ind = 2 if fmt.startswith('{\n  "') else 1 if fmt.startswith('{\n "') else None
open(MP, 'w', encoding='utf-8').write(json.dumps(man, ensure_ascii=False, indent=ind, separators=None if ind else (',', ':')) + ('\n' if ind else ''))
print('넣은 건물', n); [print('  이미 있는 건물의 자리여서 뺌', *s) for s in skip]
