"""Snap/check road centerlines against double parallel lines on a map texture.
usage: snap.py map in.json [out.json] [--ids id1,id2] [--maxshift 6]
For each vertex (and segment midpoints, report only) finds the pair of dark line peaks in the
perpendicular profile (median along +-3 m of tangent), spacing 2.5..14 m, whose midpoint is near
the current point. Reports offset (m) of the pair midpoint from the vertex. With out.json, moves
vertices by that offset when found and |offset| <= maxshift. Roads with "fixed": true are skipped.
"""
import sys, json, math
import numpy as np
from PIL import Image

args = [a for a in sys.argv[1:]]
ids = None; maxshift = 6.0; only = None
if '--ids' in args:
    i = args.index('--ids'); ids = set(args[i + 1].split(',')); del args[i:i + 2]
if '--maxshift' in args:
    i = args.index('--maxshift'); maxshift = float(args[i + 1]); del args[i:i + 2]
k, inp = args[0], args[1]
out = args[2] if len(args) > 2 else None
im = np.asarray(Image.open(f'viewer/assets/maps/map_{k}.jpg').convert('L'), dtype=float)
H, W = im.shape

def samp(x, z):
    u = (x + 480) * 2; v = (z + 440) * 2
    if not (0 <= u < W - 1 and 0 <= v < H - 1):
        return np.nan
    i, j = int(u), int(v); fu, fv = u - i, v - j
    return 255 - (im[j, i] * (1 - fu) * (1 - fv) + im[j, i + 1] * fu * (1 - fv) + im[j + 1, i] * (1 - fu) * fv + im[j + 1, i + 1] * fu * fv)

def profile(px, pz, tx, tz, hw=12, half_len=3):
    nx, nz = -tz, tx
    offs = np.arange(-hw, hw + 0.01, 0.5)
    ts = np.arange(-half_len, half_len + 0.01, 0.5)
    pr = []
    for o in offs:
        v = [samp(px + tx * t + nx * o, pz + tz * t + nz * o) for t in ts]
        v = [a for a in v if not np.isnan(a)]
        pr.append(np.median(v) if v else 0)
    pr = np.array(pr)
    pr = np.convolve(pr, [0.25, 0.5, 0.25], mode='same')
    return offs, pr

def find_pair(offs, pr, wexp=None):
    peaks = []
    for i in range(1, len(pr) - 1):
        if pr[i] >= pr[i - 1] and pr[i] >= pr[i + 1]:
            # prominence vs local surroundings within 2.5 m
            lo = max(0, i - 5); hi = min(len(pr), i + 6)
            prom = pr[i] - min(pr[lo:hi].min(), pr[i])
            if prom > 15 and pr[i] > 90:
                peaks.append(i)
    best = None
    for a in range(len(peaks)):
        for b in range(a + 1, len(peaks)):
            ia, ib = peaks[a], peaks[b]
            s = offs[ib] - offs[ia]
            if s < 2.5 or s > 14:
                continue
            if wexp and abs(s - wexp) > 1.6:
                continue
            inner = pr[ia + 2:ib - 1] if ib - ia > 3 else pr[ia + 1:ib]
            if len(inner) == 0:
                continue
            if inner.mean() > min(pr[ia], pr[ib]) - 25:
                continue
            mid = (offs[ia] + offs[ib]) / 2
            cost = abs(mid) + (0.4 * abs(s - wexp) if wexp else 0)
            if best is None or cost < best[0]:
                best = (cost, mid, s)
    return best

data = json.load(open(inp, encoding='utf-8'))
tot = []
for r in data['roads']:
    if ids and r['id'] not in ids:
        continue
    pts = r['pts']
    n = len(pts)
    newpts = [list(p) for p in pts]
    rep = []
    wexp = r.get('mapw')
    for i in range(n):
        a = pts[max(0, i - 1)]; b = pts[min(n - 1, i + 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]; L = math.hypot(tx, tz) or 1; tx /= L; tz /= L
        offs, pr = profile(pts[i][0], pts[i][1], tx, tz)
        bp = find_pair(offs, pr, wexp)
        if bp:
            mid, s = bp[1], bp[2]
            rep.append(f'v{i}:{mid:+.1f}/{s:.1f}')
            tot.append(abs(mid))
            if out and not r.get('fixed') and abs(mid) <= maxshift and not (r.get('lock') and i in r['lock']):
                newpts[i] = [round(pts[i][0] - tz * mid, 1), round(pts[i][1] + tx * mid, 1)]
        else:
            rep.append(f'v{i}:--')
    # segment midpoints (report)
    for i in range(n - 1):
        a, b = pts[i], pts[i + 1]
        tx, tz = b[0] - a[0], b[1] - a[1]; L = math.hypot(tx, tz) or 1; tx /= L; tz /= L
        mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        offs, pr = profile(mx, mz, tx, tz, half_len=min(6, L / 3))
        bp = find_pair(offs, pr, wexp)
        rep.append(f'm{i}:{bp[1]:+.1f}/{bp[2]:.1f}' if bp else f'm{i}:--')
    print(r['id'], r['kind'], ' '.join(rep))
    r['pts'] = newpts
if out:
    json.dump(data, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
if tot:
    print('found', len(tot), 'mean|off|', round(float(np.mean(tot)), 2), 'max', round(float(np.max(tot)), 2))
