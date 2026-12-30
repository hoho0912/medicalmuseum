"""1903년 지도에 인쇄된 길·구획·전차선·담 선을 그대로 떠서 모형 윗면에 새길 그림을 만든다.
글자, 나무 기호, 행정 경계(끊긴 선), 등고선(판 모서리로 따로 만든다), 성벽과 하천(입체로 만든다)은 뺀다. 지도에 없는 선은 더하지 않는다."""
import json, pathlib
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, label, find_objects, zoom, binary_dilation
from terrain_1903 import X0, X1, Y0, Y1
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parents[1]
R = .4                                   # m/화소
ERASE = json.load(open(HERE / 'data/erase_text.json')) if (HERE / 'data/erase_text.json').exists() else []
im = np.asarray(Image.open(ROOT / 'out/intro_1903/map1903.png').convert('L')).astype('f4')
c0, c1 = int((X0 + 1300) / .8), int((X1 + 1300) / .8); r0, r1 = int((1500 - Y1) / .8), int((1500 - Y0) / .8)
base = gaussian_filter(im, 18)
d = np.clip((base - im) / 95, 0, 1)[r0:r1, c0:c1]
D = np.clip(zoom(d, 2, order=3), 0, 1); D = gaussian_filter(D, .7)
px = lambda x, y: ((x - X0) / R, (Y1 - y) / R)
size = (D.shape[1], D.shape[0])
def layer(draw):
    i = Image.new('L', size); draw(ImageDraw.Draw(i)); return np.asarray(i) > 0
# 등고선: 딴 줄 위의 옅은 화소만 지운다
cont = layer(lambda q: [q.line([px(*p) for p in o['pts']], fill=255, width=9) for o in json.load(open(HERE / 'data/contours_1903.json'))])
D[cont & (gaussian_filter(D, 1.6) < .62)] = 0
f = json.load(open(HERE / 'data/features_1903.json')) if (HERE / 'data/features_1903.json').exists() else {}
def cut(q):
    for w in f.get('wall', []): q.line([px(*p) for p in w], fill=255, width=52, joint='curve')
    for w in f.get('water', []): q.polygon([px(*p) for p in w], fill=255, outline=255, width=9)
    for a in ERASE:
        (q.rectangle([px(a[0], a[3]), px(a[1], a[2])], fill=255) if len(a) == 4 else q.polygon([px(a[i], a[i + 1]) for i in range(0, len(a), 2)], fill=255))
D[layer(cut)] = 0
# 영희전: 담과 전각을 1916년 무렵 복원으로 세우므로 1903년 지도의 담 선과 안쪽 건물 선은 새기지 않는다
for w in f.get('garden', []):
    if min(p[0] for p in w) > -120 and max(p[0] for p in w) < 180 and min(p[1] for p in w) > 160 and max(p[1] for p in w) < 335:
        D[layer(lambda q: (q.polygon([px(*p) for p in w], fill=255), q.line([px(*p) for p in w], fill=255, width=20, joint='curve')))] = 0
# 글자와 끊긴 경계선 기호: 획이 사방으로 빽빽한 곳
gy_, gx_ = np.gradient(gaussian_filter(D, 1.2)); g = lambda a: gaussian_filter(a, 11)
xx, yy, xy = g(gx_ ** 2), g(gy_ ** 2), g(gx_ * gy_)
coh = np.sqrt((xx - yy) ** 2 + 4 * xy ** 2) / (xx + yy + 1e-6); den = g(D)
tram = layer(lambda q: [q.line([px(*p) for p in w], fill=255, width=24) for w in f.get('tram', [])])
D[(den > .29) & (coh < .45) & ~tram] = 0
lab, n = label(D > .3, np.ones((3, 3)))
CL = json.load(open(HERE / 'data/contours_1903.json'))
near = layer(lambda q: [q.line([px(*p) for p in o['pts']], fill=255, width=17 if o['k'] == 1 else 34) for o in CL])
keep = np.zeros(n + 1, bool)
for k, s in enumerate(find_objects(lab), 1):
    h, w = s[0].stop - s[0].start, s[1].stop - s[1].start
    cx, cy = X0 + (s[1].start + w / 2) * R, Y1 - (s[0].start + h / 2) * R
    if max(h, w) * R < (24 if -1000 < cx < -300 and -150 < cy < 620 else 36) or (h * R < 9 and w * R < 40): continue   # 뒤쪽은 나무 기호의 그림자 선
    q = lab[s] == k; a = q.sum()
    if (q & near[s]).sum() > .45 * a: continue                        # 남은 등고선 조각
    if max(h, w) * R < 75 and a / (np.hypot(h, w)) > 9: continue      # 큰 글자(坊·署 따위)
    keep[k] = True
m = binary_dilation(keep[lab], iterations=2)
out = np.clip((D * m - .26) / .34, 0, 1)
Image.fromarray((out * 255).astype('uint8')).save(HERE / 'data/linework_1903.png', optimize=True)
print(size, '남긴 선 묶음', keep.sum(), '/', n)
Image.fromarray(255 - (out * 255).astype('uint8')).resize((size[0] // 4 + 1, size[1] // 4 + 1), Image.LANCZOS).save(ROOT / 'out/intro_1903/line.png')
