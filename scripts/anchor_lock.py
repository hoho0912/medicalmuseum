"""기준점과 이미 놓인 건물의 자리가 커밋된 값 그대로인지 본다. 달라진 것이 있으면 그 이름과 거리를 적고 1로 끝난다.
건물 모델을 만들거나 바꾸거나 지도를 맞춘 뒤에 돌린다: python3 scripts/anchor_lock.py [견줄 뷰어 폴더 …]   (기준: 기준문서/건물배치_기준.md)"""
import json, math, subprocess, sys
git = lambda p: json.loads(subprocess.run(['git', 'show', 'HEAD:' + p], capture_output=True, text=True, check=True).stdout)
ls = lambda b: b if isinstance(b, list) else b['buildings']
bad = []
for root in sys.argv[1:] or ['viewer']:
    A, B = {x['id']: x for x in ls(git('viewer/data/buildings.json'))}, {x['id']: x for x in ls(json.load(open(root + '/data/buildings.json')))}
    M0, M1 = git('viewer/assets/models/manifest.json')['models'], json.load(open(root + '/assets/models/manifest.json'))['models']
    n = 0
    for i, a in A.items():
        b = B.get(i)
        if not b: bad.append((root, i, a['name'], '목록에서 빠짐')); continue
        n += 1
        d = math.dist(a['center'], b['center']); o = math.dist((M0.get(i, {}).get('offset') or [0, 0, 0]), (M1.get(i, {}).get('offset') or [0, 0, 0]))
        if d > .001 or o > .001 or a.get('plan') != b.get('plan'): bad.append((root, i, a['name'], f'가운데 {d:.2f} m · 옮긴 값 {o:.2f} m · 평면 {"같음" if a.get("plan") == b.get("plan") else "다름"}'))
    print(root, '견준 건물', n)
for f in ('viewer/data/landmarks_3d.json', 'viewer/data/photo_presets.json', 'viewer/data/map_anchor_checks.json', 'scripts/map_standards.py', 'scripts/photo_points/preset_points.json'):
    same = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', f]).returncode == 0; print(f, '그대로' if same else '달라짐')
    if not same: bad.append(('기준 자료', f, '', '달라짐'))
print('달라진 것', len(bad)); [print(' ', *x) for x in bad]
sys.exit(1 if bad else 0)
