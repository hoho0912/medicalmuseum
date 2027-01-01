"""실측 5동을 확인용 사본(out/palace_kan/root)의 목록에 넣는다. 실물 뷰어는 고치지 않는다."""
import json, os, shutil, sys
R = 'out/palace_kan/root/viewer/'
M = json.load(open(R + 'assets/models/manifest.json')); B = json.load(open(R + 'data/buildings.json'))
L = B if isinstance(B, list) else B['buildings']; byid = {x['id']: x for x in L}
C = json.load(open('out/palace_kan/scan2/build.json'))
sys.path.insert(0, 'scripts')
import terrain_loader as tl
D7 = tl.load_dem(era=7); GY = lambda q: round(float(tl.sample_dem(D7, *q)), 2)
for n, c in C.items():
    i = c['id']; g = f'out/candidates/scan2/{i}.glb'; shutil.copy(g, R + f'assets/models/scan_{i}.glb')
    if c.get('new'):                                      # 지금 있는 행각(6·7기): 옛 「일곽」 모델 2개를 대신한다
        t = json.loads(json.dumps(byid['w788188054'])); t.update(id=i, name=c['name'], eras=[6, 7], plan=c['plan'], center=c['center'], eraNames={'era6': c['name'], 'era7': c['name']}); t['groundY'] = GY(c['center']); t.pop('minGroundY', None); t.pop('maxGroundY', None); L.append(t); byid[i] = t
        M['models'][i] = json.loads(json.dumps(M['models']['w788188054']))
    m = M['models'][i]
    m.update(url=f'./assets/models/scan_{i}.glb', offset=[0, 0, 0], rotationY=0, version='2027-01-01-scan2-' + str(int(os.path.getmtime(g)))); m.pop('nodeName', None)
    m['source'] = '3D 스캔 — 국가유산청 창경궁 3차원 실측(공공데이터포털)'
    byid[i]['dataGrade'] = '실측'                     # 가운데와 평면은 고치지 않는다. 지도의 기준점이 이 값을 쓴다
for i in ('w788188056', 'w613371838', 'w613392455'):      # 실측이 없는 문 3채: 지붕만 행각과 같은 기와로 바꾼 것
    g = f'out/candidates/scan2/{i}.glb'; shutil.copy(g, R + f'assets/models/scan_{i}.glb'); M['models'][i].update(url=f'./assets/models/scan_{i}.glb', version='2027-01-01-gate-' + str(int(os.path.getmtime(g))))
# 종묘 정전(국가유산청 실측 도면의 치수)과 전사청(평면 자료와 사진). 놓인 곳은 그대로다. w382428479 는 정전 모델에 든 동월랑이라 뺀다
for i, src, gr in (('w170403802', '실측도면 — 국가유산청 「2014년 문화유산 디지털세트 3차원 DB구축」 종묘 정전 정면도·측면도·지붕평면도', '실측'), ('w170403820', '사진 — 국가유산청 종묘 전사청 사진, 평면은 OSM w170403820', '사진')):
    g = f'out/candidates/scan2/{i}.glb'; shutil.copy(g, R + f'assets/models/scan_{i}.glb'); M['models'][i].update(url=f'./assets/models/scan_{i}.glb', offset=[0, 0, 0], rotationY=0, version='2027-01-01-jm-' + str(int(os.path.getmtime(g))), source=src); M['models'][i].pop('nodeName', None); byid[i]['dataGrade'] = gr
byid['w613392450']['eras'] = [0, 1, 2, 3, 4, 5, 6, 7]
for i in ('cgk_201', 'cgk_205'): byid[i]['eras'] = [0, 1, 2, 3, 4, 5, 6, 7]; byid[i]['eraNames'].update({f'era{e}': byid[i]['name'] for e in (6, 7)})
DROP = {'w382428479', 'cgk_194', 'w788189946', 'w788189947', 'w380863266', 'w613371843', 'w788188054', 'w788188055', 'w788109480', 'w788109479', 'w788109482', 'w788109483', 'w788109486', 'w788109487', 'w1445743593'}      # 빈양문·숭문당·문정전·행각은 실측으로 바꿈, 홍화문 양옆 담은 담장 자료로 옮김
L[:] = [x for x in L if x['id'] not in DROP]
T0 = str(int(os.path.getmtime(R + 'assets/models/palace_kan_pack.glb')))      # 브라우저가 옛 묶음을 쓰지 않게 판을 바꾼다
for k, m in M['models'].items():
    if 'palace_kan_pack' in str(m.get('url')) or k in ('cgk_201', 'cgk_205'): m['version'] = '2027-01-01-' + T0
# 실측 건물의 지붕(위에서 보이는 면)을 행각과 같은 기와색에 맞춘다. 벽·기둥·기단의 색과 건물의 자리는 그대로다
import subprocess
TONE = [k for k in json.load(open('out/palace_kan/scan2/roofcol.json')) if k in byid and k not in ('_target', 'w613371838', 'w613392455', 'w788188056') and k not in DROP]
os.makedirs('out/candidates/scan2/tone', exist_ok=True)
J = [f"{k}={R}{M['models'][k]['url'].split('?')[0][2:]}=out/candidates/scan2/tone/{k}.glb" for k in TONE]
os.makedirs('out/palace_kan/scan2/tmp', exist_ok=True); BK = ('w612979930', 'w612979929', 'cgs_sbn')      # 낙선재 일곽: 자른 면이 까맣게 남은 실측
subprocess.run(['node', 'out/palace_kan/scan2/roofcol.mjs', 'out/palace_kan/scan2/tmp', *[x.rsplit('=', 1)[0] for x in J if x.split('=')[0] in BK]], check=True); subprocess.run([sys.executable, 'out/palace_kan/scan2/black.py', 'out/palace_kan/scan2/tmp', *BK], check=True)
for q in [subprocess.Popen(['node', 'out/palace_kan/scan2/tone.mjs', 'out/palace_kan/scan2/roofcol.json', *J[i::4]], stdout=subprocess.DEVNULL) for i in range(4)]: assert q.wait() == 0
for k in TONE:
    g = f'out/candidates/scan2/tone/{k}.glb'; shutil.copy(g, R + f'assets/models/tone_{k}.glb'); M['models'][k].update(url=f'./assets/models/tone_{k}.glb', version='2027-01-01-tone-' + str(int(os.path.getmtime(g))))
print('지붕색을 맞춘 실측', len(TONE))
json.dump(B, open(R + 'data/buildings.json', 'w'), ensure_ascii=False); json.dump(M, open(R + 'assets/models/manifest.json', 'w'), ensure_ascii=False)
# 담과 담장 지붕의 기와, 건물을 뚫는 나무: 확인용 사본의 파일만 고친다
v = R + 'data/vectors.json'
if os.path.islink(v): os.remove(v)
shutil.copy('viewer/data/vectors.json', v); os.system(f'{sys.executable} out/palace_kan/scan2/walls2.py {v}')
j = R + 'js/app.js'; t = open(j).read()
def r(a, b):
    global t
    assert t.count(a) == 1, (t.count(a), a[:60]); t = t.replace(a, b)
r("const giwaTex = loadTileTex('assets/textures/giwa_dark_92c56875.jpg');", "const giwaTex = loadTileTex('assets/textures/giwa_scan_albedo_28980506.jpg'); // 명정전 실측 지붕을 편 무늬 1장 5.918 × 6.251 m\n  giwaTex.repeat.set(1.5 / 5.918, 0.83 / 6.251);")
r("map: giwaTex, color: 0x45494e, roughness: 0.78, metalness: 0.06", "map: giwaTex, color: 0xc7c7c7, roughness: 0.92, metalness: 0.0")
r("ridgeGiwa: new THREE.MeshStandardMaterial({ color: 0x2a2d31, roughness: 0.74, metalness: 0.08 })", "ridgeGiwa: new THREE.MeshStandardMaterial({ color: 0x54554f, roughness: 0.92, metalness: 0.0 })")
r("/^(charity_ward|west_clinic|cgk_)/.test(b.id)", "(/^(charity_ward|west_clinic|cgk_)/.test(b.id) || b.category === 'palace')")
open(j, 'w').write(t)
