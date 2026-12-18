"""Perpendicular darkness profile along a segment (helper for reading parallel road lines).
usage: prof.py map x0 z0 x1 z1 [halfwidth m=15]
Prints darkness (0-255, higher=darker) at offsets; offset + = right of direction (x0,z0)->(x1,z1) in screen (x east, z south).
"""
import sys, math
import numpy as np
from PIL import Image
k = sys.argv[1]; x0, z0, x1, z1 = map(float, sys.argv[2:6])
hw = float(sys.argv[6]) if len(sys.argv) > 6 else 15
im = np.asarray(Image.open(f'viewer/assets/maps/map_{k}.jpg').convert('L'), dtype=float)
L = math.hypot(x1 - x0, z1 - z0); ux, uz = (x1 - x0) / L, (z1 - z0) / L
nx, nz = -uz, ux  # right-hand normal in x-east/z-south frame
def samp(x, z):
    u = (x + 480) * 2; v = (z + 440) * 2
    i, j = int(u), int(v); fu, fv = u - i, v - j
    return (im[j, i] * (1 - fu) * (1 - fv) + im[j, i + 1] * fu * (1 - fv) + im[j + 1, i] * (1 - fu) * fv + im[j + 1, i + 1] * fu * fv)
offs = np.arange(-hw, hw + 0.01, 0.5)
ts = np.arange(0, L + 0.01, 0.5)
prof = []
for o in offs:
    vals = [samp(x0 + ux * t + nx * o, z0 + uz * t + nz * o) for t in ts]
    prof.append(255 - np.median(vals))
prof = np.array(prof)
base = np.percentile(prof, 30)
line = ''
for o, p in zip(offs, prof):
    bar = '#' * int(max(0, p - base) / 4)
    print(f'{o:6.1f} {p:6.1f} {bar}')
