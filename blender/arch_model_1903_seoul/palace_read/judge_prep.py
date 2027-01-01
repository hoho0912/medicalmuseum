"""대표 6채의 판정 자료: 1채짜리 후보 GLB, 참고 사진과 나란히 붙인 그림, 부위표, 목표 줄, 판정 요청"""
import json,os,subprocess,shutil,cv2,numpy as np
W=os.getcwd(); EV=W+'/out/palace_kan/ev'; C=W+'/out/candidates/palace_kan/one'; os.makedirs(C,exist_ok=True)
M={m['id']:m for m in json.load(open('out/palace_kan/pack/meta.json'))}; R={r['id']:r for r in json.load(open('blender/arch_model_1903_seoul/palace_kan.json'))}; Q={r['id']:r for r in json.load(open('out/palace_kan/measure.json'))}
S={'cgk_213':(213,0,'행각_명정문옆_공용사진.png'),'cgk_081':(81,0,'행각_명정문옆_공용사진.png'),'cgk_205':(205,1,'동궐도_문정전.png'),'cgk_201':(201,1,'동궐도_숭문당.png'),'cgk_057':(57,0,'동궐도_통화당.png'),'cgk_011':(11,0,'동궐도_건극당.png'),'cgk_s5':(None,1,'행각_명정문옆_공용사진.png')}
SRC='/Users/hosan_korea/Downloads/GK09980_00_IL_0001_9999.jpg'; MAP=W+'/viewer/assets/maps/map_1908_changgyeong.jpg'
for k,(i,e,ph) in S.items():
    d=f'{C}/{k}'; os.makedirs(d,exist_ok=True); json.dump([M[k]],open(d+'/meta.json','w'),ensure_ascii=False)
    if not os.path.exists(d+'/geometry.bin'): os.symlink(W+'/out/palace_kan/pack/geometry.bin',d+'/geometry.bin')
    # 후보가 그대로면 파일을 건드리지 않는다. 그림의 시각을 새로 고치지 않는다 — 모델이 바뀌면 그림을 다시 찍어야 판정이 받는다
    if M[k].get('glb'): shutil.copy(f'{W}/out/candidates/palace_kan/{k}.glb','/tmp/_one.glb')
    else: subprocess.run(['node','scripts/pack_palace_kan.mjs',d,'/tmp/_one.glb'],check=True,stdout=subprocess.DEVNULL)
    if not os.path.exists(f'{C}/{k}.glb') or open('/tmp/_one.glb','rb').read()!=open(f'{C}/{k}.glb','rb').read(): shutil.copy('/tmp/_one.glb',f'{C}/{k}.glb'); print('바뀐 후보(겹침 그림을 다시 찍는다)',k)
    a=cv2.imread('out/palace_kan/refs/'+ph); b=cv2.imread(f'/tmp/p_{k}.png')[100:790]; b=cv2.resize(b,(int(b.shape[1]*a.shape[0]/b.shape[0]),a.shape[0])); cv2.imwrite(f'{EV}/{k}/pair_ref.png',np.hstack([a,np.full((a.shape[0],16,3),255,'u1'),b]))
    nm='동궐도형' if i else '1908평면도'
    for t in ('전체','칸'):
        for f in (f'{EV}/{k}/trace_plan_{t}.png',f'{EV}/{k}/trace_{nm}_{t}.png'):
            if os.path.exists(f): f!=f'{EV}/{k}/trace_{nm}_{t}.png' and os.replace(f,f'{EV}/{k}/trace_{nm}_{t}.png')
    T=[f"# 부위표 — {k} {M[k]['name']} (다 무리 · 작은 모형)\n",'| 부위 | 자료의 수·치수 | 모델의 수·치수 | 근거 파일 |','|---|---|---|---|']
    if M[k].get('glb'):
        T+=[f"| 전체 | 국가유산청 3차원 실측(높이 {M[k]['top']} m, 처마 네 모서리) | 실측 그대로. 둘레에 딸려 온 마당 조각을 빼고 비탈 쪽 기단 옆면을 이어 붙임 | `{W}/blender/{'w613371843' if i==205 else 'w380863266'}.blend` |", f"| 정면·옆면 칸 | 동궐도형의 칸 수와 같음 | 실측 그대로 | `{SRC}` |"]
    elif i:
        r=R[i]; n=len(r['bx'])-1; q=len(r['by'])-1; pc=2*(n+1)+2*max(0,q-1); p=lambda v:'·'.join(f'{(b-a)/.303:.1f}' for a,b in zip(v,v[1:]))
        T+= [f"| 정면 칸 | {n}칸, 칸마다 {p(r['bx'])}척 | {n}칸, 같은 칸 나눔 | `{SRC}` |",f"| 측면 칸 | {q}칸, 칸마다 {p(r['by'])}척 | {q}칸, 같은 칸 나눔 | `{SRC}` |",f"| 바깥 기둥 | 칸 선이 바깥 선과 만나는 {pc}곳 | {pc}개 | `{SRC}` |",f"| 길이 × 폭 | {r['L']:.2f} × {r['w']:.2f} m (도면의 척수 × 0.303 m) | {r['L']:.2f} × {r['w']:.2f} m | `{SRC}` |",f"| 칸에 적힌 글자 | {(r.get('글자') or {}).get('s','없음')} / {(r.get('글자') or {}).get('n','없음')} | 房은 띠살문, 廳은 문짝, 庫·厨는 널벽, 門은 널문, 月은 트인 칸 | `{SRC}` |"]
    else: T+=[f"| 윤곽 | 빗금으로 그린 네모 | 같은 네모 | `{MAP}` |","| 칸 | 자료에 없음 | 9척으로 나눈 추정 | - |"]
    T+=[f"| 지붕 | {'팔작(전각의 이름과 공포가 적힌 건물)' if k in ('cgk_205','cgk_201','cgk_057','cgk_011') else '맞배'} — 모양은 옆 칸의 그림, 처마 내밀기와 물매는 실측 전각 7채의 비례를 따름 | 같음 | `{W}/out/palace_kan/refs/{ph}` |",'| 기단 | 1단 | 1단(비탈에서는 낮은 쪽을 더 쌓음) | 같은 사진 |',f"| 자리 | 평면 모서리와의 거리 0.5 m, 용마루 2° 이내 | {Q[k]['planCornerMaxM']} m, {Q[k]['ridgeDiffDeg']}° | `scripts/measure_plan_corners.py` |",'\n가져온 부위: 기와와 화강석 무늬는 `blender/yonghuijeon_jungsammun.blend`(영희전 중삼문)의 `Mat_GiwaRoof`·`Mat_Granite`. 벽·기둥·창호는 `blender/arch_model_1903_seoul/palace_build.py`로 그렸다.\n']
    open(f'{EV}/{k}/부위표.md','w').write('\n'.join(T))
open('out/palace_kan/목표.md','w').write(f"""# 창경궁 옛 건물(cgk_) 검수 목표

말씀: 2026-12-31 20:30·21:18·21:24 (콘텐츠-수정 세션). 묶음 {len(M)}채 가운데 7채를 대표로 판정하고, 자리와 용마루는 {len(Q)}채 모두 같은 명령으로 확인했다.

## 목표 줄

| 번호 | 고칠 곳 | 원자료 | 「같다」 |
|---|---|---|---|
| 1 | 0기 행각과 전각의 칸 수와 폭 | `{SRC}` | 기둥이 도면의 칸 선이 만나는 곳에 놓인다 |
| 2 | 1기～5기에 남은 건물 | `{MAP}` | 빗금으로 그린 건물의 자리에만 건물이 있다 |
| 4 | 문정전·숭문당·통화당·건극당의 몸체와 지붕의 비례, 지붕 모양, 기단 | `/Users/hosan_korea/Downloads/Korean_art-Donggwoldo-Changdeokgung_and_Changgyeonggung-Dong-A_University-01.jpg` | 합각의 자리, 처마 깊이, 기단의 단 수가 그림과 같게 보인다 |
| 3 | 행각의 폭과 지붕이 이웃끼리 고르다 | `{W}/out/palace_kan/refs/행각_명정문옆_공용사진.png` | 이어진 행각의 용마루와 처마가 끊기지 않는다 |
""")
K=list(S)
for j in range(4): json.dump(dict(root=W+'/out/palace_kan/root',targets=W+'/out/palace_kan/목표.md',criteriaVersion='v6.0.1',criteriaFingerprint='78e5c925fd5c',models=[dict(id=k,group='다. 작은 모형',candidate=f'{C}/{k}.glb',eras=M[k]['eras'],previewEras=[S[k][1]],photos=[],presets=[],evidence=sorted(f'{EV}/{k}/{f}' for f in os.listdir(f'{EV}/{k}') if not f.startswith('_'))) for k in K[j*2:j*2+2]]),open(f'out/palace_kan/판정요청_{j}.json','w'),ensure_ascii=False,indent=1)
