#!/usr/bin/env python3
"""기준 문서 5-1의 6번(자리와 방향)의 숫자(planCornerMaxM·ridgeDiffDeg)를 명령으로 구한다.

만든 까닭(2026-12-20 사용자 지적): 작업자가 겹친 그림을 눈으로 읽어 숫자를 적게 했더니
같은 그림에서 지붕 모서리가 0.13m로도 2.37m로도 적혔다. 숫자는 사람이 읽지 않고 이 명령이 구한다.

무엇과 견주나: 공통 기준 5-1 아래 줄대로 증거 그림(overlay_plan.png)에 겹친 평면 자료와 견준다.
- --plan-naver <캡처 json>: 지금 서 있는 건물. 네이버 위성 캡처(프로젝트별 문서 1절)에서 짚은 지붕
  모서리(roofCornersPx)를 캡처의 가운데 좌표(centerXZ)·축척(mPerPx)으로 뷰어 좌표(m)로 바꿔 견주고,
  --draw 폴더에 같은 점을 그린 overlay_plan.png·plan_only.png를 만든다. 숫자와 증거 그림이 같은 자료다.
- --plan-naver 없이: 뷰어 좌표의 평면 윤곽(viewer/data/buildings.json 의 plan — OSM·고지도에서 온
  윤곽). 없어진 건물처럼 위성 캡처가 없는 때에만 쓴다.

- planCornerMaxM: 평면 윤곽 볼록 껍질과 모델 지붕(높이 상위 구간) 볼록 껍질 사이
  양방향 꼭짓점→경계 거리의 최댓값(m). 오목한 일곽은 볼록 껍질로 단순해져 값이 실제보다 작게
  나올 수 있다(보수가 아니라 관대한 쪽) — 일곽은 겹친 그림 확인을 함께 둔다.
- ridgeDiffDeg: 평면 윤곽 최장변 방향과 모델 용마루(최상부 0.5m) 최장 방향의 차(°, 0～90).
- --suggest: 자리·방향만 옮길 때(5-1 6번 「다르면」 칸)의 평행이동(dx, dz)과 회전 제안,
  적용했을 때의 planCornerMaxM 예상값.

쓰기: python3 scripts/measure_plan_corners.py --id w613371843 --glb out/candidates/w613371843.glb [--suggest]
여러 동: --ids w1 w2 … (--glb-dir out/candidates)
"""
import argparse, json, math, os, struct, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_glb_coplanar import read_glb_triangles  # GLB 꼭짓점 파서(이미 있는 것)
from optimize_non_context_glbs import resolve_gltf_node_modules  # gltf-transform 모듈 찾기(이미 있는 것)
from pathlib import Path

_DECOMPRESS_JS = """
const { NodeIO } = require('@gltf-transform/core');
const { ALL_EXTENSIONS } = require('@gltf-transform/extensions');
const draco3d = require('draco3dgltf');
(async () => {
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({ 'draco3d.decoder': await draco3d.createDecoderModule() });
  const doc = await io.read(process.argv[2]);
  for (const e of doc.getRoot().listExtensionsUsed())
    if (e.extensionName === 'KHR_draco_mesh_compression') e.dispose();
  await io.write(process.argv[3], doc);
})().catch(e => { console.error(e.message); process.exit(1); });
"""


def glb_vertices(path):
    """GLB 꼭짓점. Draco 압축이면 임시로 풀어서 읽는다."""
    with open(path, 'rb') as f:
        head = f.read(20)
        c0_len = struct.unpack_from('<I', head, 12)[0]
        f.seek(20)
        is_draco = b'KHR_draco_mesh_compression' in f.read(c0_len)
    if not is_draco:
        return read_glb_triangles(path)
    nm = resolve_gltf_node_modules(Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    with open(path, 'rb') as f:
        f.seek(20)
        gj = json.loads(f.read(c0_len).decode('utf-8'))
    with tempfile.TemporaryDirectory() as td:
        js, out = os.path.join(td, 'd.js'), os.path.join(td, 'out.glb')
        src = os.path.join(td, 'in.glb')
        open(src, 'wb').write(open(path, 'rb').read())
        # 분리된 외부 텍스처(uri)는 꼭짓점과 무관하므로 빈 파일로 채워 읽기만 통과시킨다
        for im in gj.get('images', []):
            uri = im.get('uri')
            if uri and '://' not in uri:
                p = os.path.normpath(os.path.join(td, uri))
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, 'wb').close()
        open(js, 'w').write(_DECOMPRESS_JS)
        env = dict(os.environ, NODE_PATH=nm)
        r = subprocess.run(['node', js, src, out], env=env, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError('Draco 풀기 실패: ' + (r.stderr or r.stdout)[:300])
        return read_glb_triangles(out)


def convex_hull(pts):
    pts = sorted(set((round(x, 4), round(z, 4)) for x, z in pts))
    if len(pts) <= 2:
        return list(pts)
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo = []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    up = []
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def pt_seg_dist(p, a, b):
    ax, az = a; bx, bz = b; px, pz = p
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / L2))
    cx, cz = ax + t * dx, az + t * dz
    return math.hypot(px - cx, pz - cz)


def pt_poly_dist(p, poly):
    n = len(poly)
    if n == 1:
        return math.hypot(p[0] - poly[0][0], p[1] - poly[0][1])
    return min(pt_seg_dist(p, poly[i], poly[(i + 1) % n]) for i in range(n))


def hull_gap(ha, hb):
    """두 볼록 껍질 사이 양방향 꼭짓점→경계 거리의 최댓값과 그 꼭짓점."""
    worst, where = 0.0, None
    for p in ha:
        d = pt_poly_dist(p, hb)
        if d > worst:
            worst, where = d, ('자료', p)
    for p in hb:
        d = pt_poly_dist(p, ha)
        if d > worst:
            worst, where = d, ('모델', p)
    return worst, where


def longest_edge_angle(poly):
    best, ang = -1.0, 0.0
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L > best:
            best, ang = L, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    return ang % 180.0


def angle_diff(a, b):
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def centroid(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def rotate(pts, deg, cx, cz):
    r = math.radians(deg); c, s = math.cos(r), math.sin(r)
    return [((x - cx) * c - (z - cz) * s + cx, (x - cx) * s + (z - cz) * c + cz) for x, z in pts]


def naver_plan(js_path):
    """캡처 json의 지붕 모서리(px) → 뷰어 좌표(m). 그림 x 오른쪽 = 동(+X), 그림 y 아래 = 남(+Z)."""
    j = json.load(open(js_path, encoding='utf-8'))
    pts = j.get('roofCornersPx') or []
    if len(pts) < 3:
        raise ValueError(f'{js_path}: roofCornersPx 가 3점보다 적음 — 캡처에서 지붕 모서리를 짚어 적는다')
    (cx, cz), (px0, py0), m = j['centerXZ'], j['centerPx'], j['mPerPx']
    return j, [(cx + (u - px0) * m, cz + (v - py0) * m) for u, v in pts]


def draw_overlay(j, js_path, plan_pts, roof_hull, worst, out_dir):
    from PIL import Image, ImageDraw
    img = Image.open(os.path.join(os.path.dirname(js_path), j['image'])).convert('RGB')
    (cx, cz), (px0, py0), m = j['centerXZ'], j['centerPx'], j['mPerPx']
    to_px = lambda x, z: (px0 + (x - cx) / m, py0 + (z - cz) / m)
    allp = [to_px(*p) for p in plan_pts] + [to_px(*p) for p in roof_hull]
    pad = 6.0 / m
    box = [max(0, int(min(p[0] for p in allp) - pad)), max(0, int(min(p[1] for p in allp) - pad)),
           min(img.width, int(max(p[0] for p in allp) + pad)), min(img.height, int(max(p[1] for p in allp) + pad))]
    os.makedirs(out_dir, exist_ok=True)
    img.crop(box).save(os.path.join(out_dir, 'plan_only.png'))
    ov = img.copy(); d = ImageDraw.Draw(ov)
    pp = [to_px(*p) for p in plan_pts]
    d.line(pp + [pp[0]], fill=(255, 40, 40), width=2)
    for k, (u, v) in enumerate(pp):
        d.ellipse([u - 4, v - 4, u + 4, v + 4], outline=(255, 40, 40), width=2)
        d.text((u + 6, v - 12), f'P{k + 1}', fill=(255, 255, 0))
    rp = [to_px(*p) for p in roof_hull]
    d.line(rp + [rp[0]], fill=(0, 230, 255), width=2)
    if worst:
        u, v = to_px(*worst)
        d.ellipse([u - 7, v - 7, u + 7, v + 7], outline=(255, 0, 255), width=3)
    ov.crop(box).save(os.path.join(out_dir, 'overlay_plan.png'))
    return {'overlay_plan': os.path.join(out_dir, 'overlay_plan.png'), 'plan_only': os.path.join(out_dir, 'plan_only.png'),
            '그림': '빨강 = 캡처에서 짚은 지붕 모서리(P1…), 하늘색 = 모델 지붕 볼록 껍질, 자주 원 = 가장 많이 벗어난 곳'}


def measure(root, bid, glb, roof_frac=0.55, suggest=False, plan_naver=None, draw=None):
    bjs = json.load(open(os.path.join(root, 'viewer/data/buildings.json')))
    b = next((x for x in bjs if x.get('id') == bid), None)
    if not b:
        return {'id': bid, 'error': 'buildings.json에 없음'}
    nj = None
    if plan_naver:
        try:
            nj, npts = naver_plan(plan_naver)
        except ValueError as e:
            return {'id': bid, 'error': str(e)}
        plan_hull = convex_hull(npts)
    elif b.get('plan'):
        plan_hull = convex_hull([(p[0], p[1]) for p in b['plan']])
    else:
        return {'id': bid, 'error': 'buildings.json에 plan이 없고 --plan-naver 도 없음'}
    tris = glb_vertices(os.path.join(root, glb))
    vs = set()
    for _m, _n, _d, _a, (p, q, r) in tris:
        vs.update((p, q, r))
    if not vs:
        return {'id': bid, 'error': 'GLB에 꼭짓점이 없음'}
    # 뷰어와 같은 배치로 월드 좌표로 바꾼다: 회전(rotationY, 모델 원점) → + center + offset
    # (viewer/js/buildings.js 414행: position.set(b.center[0]+off[0], gY+off[1], b.center[1]+off[2]))
    man = json.load(open(os.path.join(root, 'viewer/assets/models/manifest.json')))
    meta = (man.get('models') or man).get(bid) or {}
    off = meta.get('offset') or [0, 0, 0]
    roty = float(meta.get('rotationY') or 0)  # 모델 목록의 rotationY 는 라디안이다(buildings.js 가 그대로 rotation.y 에 넣음)
    cx, cz = b['center'][0] + off[0], b['center'][1] + off[2]
    c, s = math.cos(roty), math.sin(roty)
    # 배율도 뷰어처럼 회전 앞에 곱한다. 여러 건물이 같은 GLB를 배율만 달리해 쓴다
    sc = meta.get('scale') or 1
    sx, sy, sz = (sc if isinstance(sc, (list, tuple)) else (sc, sc, sc))
    vs = {(c * x * sx + s * z * sz + cx, y * sy, -s * x * sx + c * z * sz + cz) for x, y, z in vs}
    ys = [v[1] for v in vs]
    ymin, ymax = min(ys), max(ys)
    roof_y = ymin + roof_frac * (ymax - ymin)
    roof_pts = [(v[0], v[2]) for v in vs if v[1] >= roof_y]
    if len(roof_pts) < 3:
        roof_pts = [(v[0], v[2]) for v in vs]
    roof_hull = convex_hull(roof_pts)
    top_pts = [(v[0], v[2]) for v in vs if v[1] >= ymax - 0.5] or roof_pts
    gap, where = hull_gap(plan_hull, roof_hull)
    ridge = angle_diff(longest_edge_angle(plan_hull),
                       longest_edge_angle(convex_hull(top_pts)) if len(convex_hull(top_pts)) >= 2 else longest_edge_angle(roof_hull))
    out = {'id': bid, 'glb': glb, 'planSource': plan_naver or 'viewer/data/buildings.json plan',
           'planCornerMaxM': round(gap, 2), 'ridgeDiffDeg': round(ridge, 2),
           'worstAt': {'side': where[0], 'xz': [round(where[1][0], 2), round(where[1][1], 2)]} if where else None,
           'roofCutY': round(roof_y, 2), 'planPts': len(plan_hull), 'roofPts': len(roof_hull),
           'planCenter': [round(c, 2) for c in centroid(plan_hull)], 'roofCenter': [round(c, 2) for c in centroid(roof_hull)]}
    if nj is not None and draw:
        out['draw'] = draw_overlay(nj, plan_naver, npts, roof_hull, where[1] if where else None, draw)
    if suggest:
        # 평행이동을 좌표 하강으로 찾는다(모양 차이가 남으면 그만큼은 이동으로 줄지 않는다)
        def gap_at(dx, dz):
            return hull_gap(plan_hull, [(x + dx, z + dz) for x, z in roof_hull])[0]
        bx = bz = 0.0
        best = gap_at(0, 0)
        for step in (2.0, 1.0, 0.5, 0.25, 0.1, 0.05):
            improved = True
            while improved:
                improved = False
                for ddx, ddz in ((step, 0), (-step, 0), (0, step), (0, -step), (step, step), (step, -step), (-step, step), (-step, -step)):
                    g = gap_at(bx + ddx, bz + ddz)
                    if g < best - 1e-6:
                        best, bx, bz, improved = g, bx + ddx, bz + ddz, True
        drot = longest_edge_angle(plan_hull) - longest_edge_angle(roof_hull)
        drot = (drot + 90.0) % 180.0 - 90.0
        pc = centroid(plan_hull)
        movedr = convex_hull(rotate([(x + bx, z + bz) for x, z in roof_hull], drot, pc[0], pc[1]))
        g2, _ = hull_gap(plan_hull, movedr)
        out['suggest'] = {'dx': round(bx, 3), 'dz': round(bz, 3), 'rotDeg': round(drot, 2),
                          'planCornerMaxM_이동만': round(best, 2), 'planCornerMaxM_이동과회전': round(g2, 2),
                          '남는_차이는_모양': round(min(best, g2), 2)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', default='.')
    ap.add_argument('--id'), ap.add_argument('--glb')
    ap.add_argument('--ids', nargs='*'), ap.add_argument('--glb-dir', default='out/candidates')
    ap.add_argument('--roof-frac', type=float, default=0.55)
    ap.add_argument('--suggest', action='store_true')
    ap.add_argument('--plan-naver', help='네이버 위성 캡처 json(roofCornersPx·centerXZ·mPerPx) — 지금 서 있는 건물')
    ap.add_argument('--draw', help='overlay_plan.png·plan_only.png를 둘 폴더(--plan-naver 와 함께)')
    a = ap.parse_args()
    jobs = [(a.id, a.glb)] if a.id else [(i, os.path.join(a.glb_dir, i + '.glb')) for i in (a.ids or [])]
    if not jobs:
        ap.error('--id --glb 또는 --ids 를 적습니다')
    res = [measure(os.path.abspath(a.root), i, g, a.roof_frac, a.suggest, a.plan_naver, a.draw) for i, g in jobs]
    print(json.dumps(res if len(res) > 1 else res[0], ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
