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

견주는 두 쪽을 같은 것으로 맞춘다(기준 5-1의 6번 「위에서 본 지붕 모서리 4곳이 평면 자료의 지붕 모서리에서 벗어난 거리」).
- 평면 자료가 지붕 선이면(--plan-naver 캡처, 또는 지붕 윤곽이라고 적힌 plan) 모델의 처마 윤곽과 견준다.
  처마 윤곽 = 땅에서 문 높이(LEVEL_ABOVE_GROUND_M) 위에 있는 모델 전부를 위에서 본 윤곽. 기단·계단·땅속 기초는 그 아래여서 들지 않고,
  첨탑·굴뚝·환기탑·옥상 계단실은 처마 윤곽 안쪽이어서 값을 바꾸지 않는다. 모델 전체 높이의 비율로 자르지 않는다.
- 평면 자료가 벽선이면(바닥 윤곽·벽선이라고 적힌 plan) 같은 높이에서 모델을 수평으로 자른 단면(벽 단면)과 견준다.
- buildings.json 의 plan 이 벽선인지 지붕 선인지는 그 건물의 planKind 칸(「벽선」·「지붕선」)이나 source·note 에 적힌 글자
  (바닥 윤곽·벽선·벽 윤곽 / 지붕 윤곽·지붕 선·처마 선)로만 가린다. 벽 단면과 견주는 것은 벽선이라고 적힌 건물뿐이다.
  적혀 있지 않으면 앞 판의 명령이 견주던 것과 같이 처마 윤곽과 견주고, 출력의 note 에 「평면 종류가 적혀 있지 않아 처마 윤곽과 견줌」을 적는다
  (그 plan 이 벽선이면 처마가 나온 만큼 값이 크게 나온다). 두 값(planCornerWallM·planCornerEaveM)은 언제나 함께 출력한다.
- 땅 높이는 모델 목록의 offset 에서 읽는다(뷰어는 모델 원점을 땅 + offset[1] 에 놓으므로 모델 좌표에서 땅은 -offset[1]).

- planCornerMaxM: 평면 윤곽 볼록 껍질과 위에서 고른 모델 윤곽의 볼록 껍질 사이
  양방향 꼭짓점→경계 거리의 최댓값(m). 오목한 일곽은 볼록 껍질로 단순해져 값이 실제보다 작게
  나올 수 있다(보수가 아니라 관대한 쪽) — 일곽은 겹친 그림 확인을 함께 둔다.
- ridgeDiffDeg: 평면 자료에 그려진 가장 긴 변의 방향과 모델 용마루 방향의 차(°, 0～90). 용마루 = 위에서 본 높이 지도에서 양옆 0.8m(또는 1.2m)로 지붕이 계속 내려가는 칸이
  같은 높이로 길게 이어진 선(마루) 가운데 가장 높은 것. 가장 긴 마루의 절반에 못 미치는 짧은 마루(환기탑·지붕창·옥상 계단실의 것)는 빼고 고른다.
  첨탑·굴뚝처럼 마루가 아닌 것은 꼭대기에 있어도 세지 않는다. 평지붕이나 꼭대기가 점인 지붕처럼
  그런 선이 없으면 값을 지어 출력하지 않고 ridgeDiffDeg 는 null, ridge 는 「용마루 없음」으로 출력한다.
- 무엇을 막는가 · 못 막는가: 땅속 기초·첨탑·굴뚝 때문에 지붕 아닌 것을 세는 것, 벽선 평면을 처마와 견주는 것을 막는다 ·
  문 높이보다 높은 월대·기단이 처마 밖으로 나온 건물, 처마가 문 높이보다 낮은 건물, plan 에 없는 부분(연결 복도·현관)이 모델에 있는 건물,
  양옆 비탈이 0.8m 에 못 미치는 좁은 지붕의 마루(용마루 없음으로 나옴), 방향 값의 칸 크기(0.2m) 때문에 생기는 오차(짧은 마루일수록 큼)는 남는다.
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


LEVEL_ABOVE_GROUND_M = 1.8   # 문 높이. 이 위는 벽과 지붕이고, 기단·계단·월대·땅속 기초는 이 아래다
WALL_WORDS, ROOF_WORDS = ("바닥 윤곽", "벽선", "벽 윤곽"), ("지붕 윤곽", "지붕 선", "지붕선", "처마 선", "처마 윤곽")
NO_RIDGE = "용마루 없음"


def plan_kind(b):
    """buildings.json 의 plan 이 벽선인지 지붕 선인지. 적힌 글자로만 가리고, 없거나 둘 다 있으면 (None, 까닭)."""
    k = b.get("planKind")
    if k in ("벽선", "지붕선"):
        return k, "planKind 칸"
    t = (b.get("source") or "") + " " + (b.get("note") or "")
    w, r = [x for x in WALL_WORDS if x in t], [x for x in ROOF_WORDS if x in t]
    if w and not r:
        return "벽선", "source·note 의 「%s」" % w[0]
    if r and not w:
        return "지붕선", "source·note 의 「%s」" % r[0]
    return None, ("source·note 에 벽과 지붕 낱말이 함께 있음" if w and r else "planKind 칸이 없고 source·note 에도 적혀 있지 않음")


def section_points(tris, level):
    """모델을 높이 level 에서 수평으로 자른 단면의 점(삼각형의 변이 그 높이를 지나는 곳)."""
    pts = []
    for a, b, c in tris:
        for p, q in ((a, b), (b, c), (c, a)):
            if (p[1] - level) * (q[1] - level) < 0:
                t = (level - p[1]) / (q[1] - p[1])
                pts.append((p[0] + t * (q[0] - p[0]), p[2] + t * (q[2] - p[2])))
    return pts


RIDGE_CELL_M = 0.2      # 위에서 본 높이 지도의 칸 크기
RIDGE_REACHES = (4, 6)  # 마루에서 양옆으로 내려가는지를 보는 거리(칸). 0.8m(좁은 지붕)와 1.2m(마루 대가 넓은 지붕) 가운데 하나라도 맞으면 마루 칸


def height_map(tris, cell=RIDGE_CELL_M):
    """위에서 본 높이 지도: 칸마다 그 칸에서 가장 높은 면의 높이."""
    H = {}
    for a, b, c in tris:
        for v in (a, b, c):
            k = (int(math.floor(v[0] / cell)), int(math.floor(v[2] / cell)))
            if v[1] > H.get(k, -1e9):
                H[k] = v[1]
        x0, x1 = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
        z0, z1 = min(a[2], b[2], c[2]), max(a[2], b[2], c[2])
        i0, i1 = int(math.floor(x0 / cell)), int(math.floor(x1 / cell))
        k0, k1 = int(math.floor(z0 / cell)), int(math.floor(z1 / cell))
        if i1 - i0 < 1 and k1 - k0 < 1:
            continue
        d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
        if abs(d) < 1e-12:      # 위에서 보면 선인 면(곧은 벽)
            continue
        for i in range(i0, i1 + 1):
            px = (i + 0.5) * cell
            for k in range(k0, k1 + 1):
                pz = (k + 0.5) * cell
                w0 = ((b[2] - c[2]) * (px - c[0]) + (c[0] - b[0]) * (pz - c[2])) / d
                w1 = ((c[2] - a[2]) * (px - c[0]) + (a[0] - c[0]) * (pz - c[2])) / d
                w2 = 1.0 - w0 - w1
                if w0 < -1e-9 or w1 < -1e-9 or w2 < -1e-9:
                    continue
                y = w0 * a[1] + w1 * b[1] + w2 * c[1]
                if y > H.get((i, k), -1e9):
                    H[(i, k)] = y
    return H


def find_ridge(tris, cell=RIDGE_CELL_M):
    """용마루: 위에서 본 높이 지도에서, 양옆 0.8m(또는 1.2m)로 지붕이 계속 내려가는 칸(마루 칸)이 같은 높이로 길게 이어진 선.
    가장 높은 선을 고르되 가장 긴 선의 절반에 못 미치는 짧은 선은 뺀다. 돌려주는 것: {"dirDeg", "lengthM", "y"} 또는 None(용마루 없음).
    첨탑·둥근 지붕 꼭대기(점), 굴뚝(짧음), 평지붕과 난간벽(안쪽이 내려가지 않음), 귀마루·추녀마루(높이가 달라짐)는 마루 칸이 길게 이어지지 않는다."""
    H = height_map(tris, cell)
    crest = {}
    for (i, k), y in H.items():
        for n, di, dk in ((n, di, dk) for n in RIDGE_REACHES for di, dk in ((1, 0), (0, 1), (1, 1), (1, -1))):
            h = n // 2
            ok = True
            for sg in (1, -1):
                prof = [H.get((i + sg * s * di, k + sg * s * dk)) for s in range(1, n + 1)]
                if any(v is None or v > y + 0.02 for v in prof) or prof[h - 1] > y - 0.05 or prof[n - 1] > prof[h - 1] - 0.05:
                    ok = False
                    break
            if ok:
                crest[(i, k)] = y
                break
    found, seen = [], set()
    for start in crest:
        if start in seen:
            continue
        seen.add(start)
        comp, stack = [], [start]
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for di in (-1, 0, 1):
                for dk in (-1, 0, 1):
                    nb = (cur[0] + di, cur[1] + dk)
                    if nb in crest and nb not in seen and abs(crest[nb] - crest[cur]) <= 0.06:
                        seen.add(nb)
                        stack.append(nb)
        if len(comp) < 5:
            continue
        mx = sum(c[0] for c in comp) / len(comp)
        mz = sum(c[1] for c in comp) / len(comp)
        sxx = sum((c[0] - mx) ** 2 for c in comp)
        szz = sum((c[1] - mz) ** 2 for c in comp)
        sxz = sum((c[0] - mx) * (c[1] - mz) for c in comp)
        th = 0.5 * math.atan2(2 * sxz, sxx - szz)
        ux, uz = math.cos(th), math.sin(th)
        along = [(c[0] - mx) * ux + (c[1] - mz) * uz for c in comp]
        across = [-(c[0] - mx) * uz + (c[1] - mz) * ux for c in comp]
        length, width = (max(along) - min(along) + 1) * cell, (max(across) - min(across) + 1) * cell
        if length < 1.0 or length < 3.0 * width:
            continue
        found.append({"lengthM": length, "dirDeg": math.degrees(th) % 180.0, "y": sum(crest[c] for c in comp) / len(comp)})
    if not found:
        return None
    longest = max(f["lengthM"] for f in found)
    best = max((f for f in found if f["lengthM"] >= 0.5 * longest), key=lambda f: (round(f["y"], 1), f["lengthM"]))
    return {k: round(v, 2) for k, v in best.items()}


def plan_long_edge_angle(pts):
    """평면 자료의 가장 긴 변의 방향. 볼록 껍질의 변이 아니라 평면에 실제로 그려진 변에서 고른다(오목한 평면에서 껍질의 가장 긴 변은 대각선일 수 있다).
    한 직선 위에 이어진 변(방향 차이 3° 안)은 한 변으로 합쳐 길이를 구한다."""
    pts = [(p[0], p[1]) for p in pts]
    n = len(pts)
    edges = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L > 1e-6:
            edges.append([L, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 360.0])
    if not edges:
        return 0.0
    turn = lambda x, y: abs((x - y + 180.0) % 360.0 - 180.0)
    start = next((i for i in range(len(edges)) if turn(edges[i][1], edges[i - 1][1]) > 3.0), 0)
    edges = edges[start:] + edges[:start]
    runs = [list(edges[0])]
    for L, a in edges[1:]:
        if turn(a, runs[-1][1]) <= 3.0:
            runs[-1][0] += L
        else:
            runs.append([L, a])
    return max(runs)[1] % 180.0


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


def measure(root, bid, glb, roof_frac=None, suggest=False, plan_naver=None, draw=None, plan_kind_arg=None):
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
        plan_hull, plan_dir = convex_hull(npts), plan_long_edge_angle(npts)
        kind, basis = '지붕선', '--plan-naver 캡처(지붕 바깥 모서리를 짚은 것)'
    elif b.get('plan'):
        plan_hull, plan_dir = convex_hull([(p[0], p[1]) for p in b['plan']]), plan_long_edge_angle(b['plan'])
        kind, basis = plan_kind(b)
        if plan_kind_arg:   # 손으로 돌려 두 값을 따로 볼 때만 쓴다. 판정 프로그램은 이 인자를 주지 않는다
            kind, basis = plan_kind_arg, '--plan-kind 인자(자료에 적힌 것이 아님)'
    else:
        return {'id': bid, 'error': 'buildings.json에 plan이 없고 --plan-naver 도 없음'}
    raw = [t[4] for t in glb_vertices(os.path.join(root, glb))]
    if not raw:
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
    place = lambda v: (c * v[0] * sx + s * v[2] * sz + cx, v[1] * sy, -s * v[0] * sx + c * v[2] * sz + cz)
    tris = [(place(p), place(q), place(r)) for p, q, r in raw]
    # 땅: 뷰어는 모델 원점을 땅 + offset[1] 에 놓는다. 그래서 이 좌표(모델 y × 배율)에서 땅은 -offset[1] 이다
    level = -float(off[1]) + LEVEL_ABOVE_GROUND_M
    above = {(v[0], v[2]) for t in tris for v in t if v[1] >= level}
    if len(above) < 3:
        return {'id': bid, 'error': f'땅에서 {LEVEL_ABOVE_GROUND_M}m 위에 모델이 없어 처마 윤곽을 구하지 못함'}
    eave_hull = convex_hull(above)
    sec = section_points(tris, level)
    wall_hull = convex_hull(sec) if len(sec) >= 3 else None
    g_eave, w_eave = hull_gap(plan_hull, eave_hull)
    g_wall, w_wall = hull_gap(plan_hull, wall_hull) if wall_hull else (None, None)
    if kind == '지붕선':
        gap, where, roof_hull, against = g_eave, w_eave, eave_hull, '처마 윤곽'
    elif kind == '벽선' and wall_hull:
        gap, where, roof_hull, against = g_wall, w_wall, wall_hull, '벽 단면'
    else:   # 평면 종류가 적혀 있지 않음: 앞 판과 같이 지붕 쪽(처마 윤곽)과 견준다
        gap, where, roof_hull, against = g_eave, w_eave, eave_hull, '처마 윤곽'
    rg = find_ridge(tris)
    ridge = angle_diff(plan_dir, rg['dirDeg']) if rg else None
    out = {'id': bid, 'glb': glb, 'planSource': plan_naver or 'viewer/data/buildings.json plan',
           'planKind': kind, 'planKindBasis': basis, 'comparedWith': against,
           'planCornerMaxM': None if gap is None else round(gap, 2), 'ridgeDiffDeg': None if ridge is None else round(ridge, 2),
           'ridge': rg or NO_RIDGE,
           'planCornerWallM': None if g_wall is None else round(g_wall, 2), 'planCornerEaveM': round(g_eave, 2),
           'worstAt': {'side': where[0], 'xz': [round(where[1][0], 2), round(where[1][1], 2)]} if where else None,
           'roofCutY': round(level, 2), 'planPts': len(plan_hull), 'roofPts': len(roof_hull),
           'planCenter': [round(c, 2) for c in centroid(plan_hull)], 'roofCenter': [round(c, 2) for c in centroid(roof_hull)]}
    if kind is None:
        out['note'] = '평면 종류가 적혀 있지 않아 처마 윤곽과 견줌(' + basis + ')'
    elif kind == '벽선' and not wall_hull:
        out['note'] = '벽선 평면인데 벽 단면을 구하지 못해 처마 윤곽과 견줌'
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
        drot = plan_dir - (rg['dirDeg'] if rg else longest_edge_angle(roof_hull))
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
    ap.add_argument('--roof-frac', type=float, default=None, help='쓰지 않는다(앞 판의 인자. 지붕을 모델 높이의 비율로 자르지 않는다)')
    ap.add_argument('--suggest', action='store_true')
    ap.add_argument('--plan-naver', help='네이버 위성 캡처 json(roofCornersPx·centerXZ·mPerPx) — 지금 서 있는 건물')
    ap.add_argument('--plan-kind', choices=['벽선', '지붕선'], help='buildings.json plan 을 벽선·지붕선으로 보고 견줌(손으로 따져 볼 때만. 판정에는 쓰지 않는다)')
    ap.add_argument('--draw', help='overlay_plan.png·plan_only.png를 둘 폴더(--plan-naver 와 함께)')
    a = ap.parse_args()
    jobs = [(a.id, a.glb)] if a.id else [(i, os.path.join(a.glb_dir, i + '.glb')) for i in (a.ids or [])]
    if not jobs:
        ap.error('--id --glb 또는 --ids 를 적습니다')
    res = [measure(os.path.abspath(a.root), i, g, a.roof_frac, a.suggest, a.plan_naver, a.draw, a.plan_kind) for i, g in jobs]
    print(json.dumps(res if len(res) > 1 else res[0], ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
