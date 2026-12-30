"""1903년 지도에서 한양도성 성벽, 하천, 전차선의 자리를 딴다."""
import json, pathlib
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d, binary_closing, binary_opening, label
from skimage.graph import route_through_array
from skimage.measure import find_contours, approximate_polygon
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parents[1]; S = .8
I = np.asarray(Image.open(ROOT / 'out/intro_1903/map1903.png')).astype('f4')
L = I.mean(2); dark = np.clip((gaussian_filter(L, 18) - L) / 90, 0, 1)
W = [
 [(235,1335),(240,1290),(262,1240),(290,1180),(335,1125),(380,1080),(418,1052)],
 [(436,1018),(450,995),(470,965),(495,955),(540,957),(580,945),(620,910),(650,870),(670,810),(700,760),(712,700),(722,640),(735,560),(728,510),(708,465),(706,440),(740,400),(790,350),(840,295),(872,240),(880,200),(874,160),(845,125),(815,90),(808,40),(820,-10),(845,-60),(850,-110),(863,-160),(863,-210),(845,-270),(848,-330),(863,-380),(873,-440),(882,-520),(892,-600),(903,-680),(922,-730),(930,-785)],
 [(968,-768),(988,-790),(992,-820),(975,-842),(948,-862),(945,-900),(950,-945),(953,-985),(962,-1030),(980,-1090),(995,-1150),(1010,-1205)],
]
T = [[(-1090,-892),(-900,-884),(-650,-886),(-400,-874),(-250,-866),(-100,-855),(60,-838),(140,-828),(300,-822),(430,-822),(600,-812),(700,-806),(790,-808),(880,-812),(918,-808),(935,-780),(958,-750),(1040,-735),(1140,-722)]]
def follow(P, sig, cor):
    c = 1 / (.05 + gaussian_filter(dark, sig)) ** 1.5; path = []
    P = [(int((1500 - y) / S), int((x + 1300) / S)) for x, y in P]
    for p, q in zip(P, P[1:]):
        a = np.maximum(np.minimum(p, q) - 30, 0); b = np.minimum(np.maximum(p, q) + 30, c.shape)
        yy, xx = np.mgrid[a[0]:b[0], a[1]:b[1]]; v = np.subtract(q, p); n = np.hypot(*v)
        u = np.clip(((yy - p[0]) * v[0] + (xx - p[1]) * v[1]) / n ** 2, 0, 1)
        off = np.hypot(yy - p[0] - u * v[0], xx - p[1] - u * v[1])
        r, _ = route_through_array(c[a[0]:b[0], a[1]:b[1]] * (1 + (off / cor) ** 2), tuple(np.subtract(p, a)), tuple(np.clip(np.subtract(q, a), 0, np.subtract(b, a) - 1)))
        path += [tuple(x) for x in np.array(r) + a]
    A = np.array(path, float); k = np.r_[True, np.hypot(*np.diff(A, axis=0).T) > 0]; A = A[k]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(A, axis=0).T))]; t = np.linspace(0, s[-1], int(s[-1] / 5) + 2)
    B = gaussian_filter1d(np.c_[np.interp(t, s, A[:, 0]), np.interp(t, s, A[:, 1])], 1.6, axis=0, mode='nearest')
    return np.round(np.c_[B[:, 1] * S - 1300, 1500 - B[:, 0] * S], 2).tolist()
# 종묘 바깥담, 창덕궁·창경궁 바깥담
Q = [
 [(-560,-112),(-480,-118),(-420,-140),(-360,-165),(-325,-190),(-300,-225),(-287,-265),(-272,-330),(-255,-410),(-235,-490),(-215,-560),(-200,-590),(-197,-620),(-215,-660),(-245,-690),(-290,-706),(-340,-694)],
 [(-430,-694),(-480,-655),(-540,-600),(-560,-565),(-600,-465),(-640,-360),(-668,-275),(-655,-230),(-628,-180),(-560,-112),(-602,2),(-640,-30),(-705,-82),(-740,-92),(-770,-70)],
 [(-198,-200),(-190,-160),(-198,-80),(-210,0),(-222,60),(-225,180),(-222,250),(-205,310),(-160,380),(-125,430),(-122,470),(-150,487),(-178,490),(-205,510),(-300,640),(-400,780),(-460,870),(-515,960)],
 [(-198,-200),(-285,-250)],
 [(-45,176),(40,176),(100,188),(163,215),(163,250),(150,300),(143,325),(105,316),(50,311),(-30,315),(-108,313),(-100,275),(-60,210),(-45,176)],   # 영희전
]
garden = [follow(w, 2, 7) for w in Q]
wall = [follow(w, 3.5, 9) for w in W]; tram = [follow(t, 2, 6) for t in T]
# 하천은 푸르게 칠한 곳
tint = gaussian_filter(I[..., 0] - I[..., 2], 3)
m = binary_opening(binary_closing(tint < 14, iterations=4), iterations=4)
m[:, int((1232 + 1300) / S):] = False
lab, n = label(m); sz = np.bincount(lab.ravel()); water = []
for k in range(1, n + 1):
    if sz[k] * S * S < 1500: continue
    a = np.pad(gaussian_filter((lab == k).astype('f4'), 2), 1)
    for c in find_contours(a, .5):
        c = approximate_polygon(c, .9) - 1
        P = np.c_[c[:, 1] * S - 1300, 1500 - c[:, 0] * S]
        if len(P) > 4 and np.ptp(P[:, 0]) > 40 and (P[:, 1].max() < -900 or P[:, 1].min() > 1000): water.append(np.round(P, 2).tolist())
water.append([[-819,-1125],[-763,-1124],[-765,-1146],[-819,-1150]])   # 접힌 자국 위라 푸른색이 바랜 구간
json.dump({'wall': wall, 'garden': garden, 'tram': tram, 'water': water}, open(HERE / 'data/features_1903.json', 'w'))
print('성벽', [len(w) for w in wall], '하천', [(len(w), [round(v) for v in (*np.min(w, 0), *np.max(w, 0))]) for w in water])
from PIL import ImageDraw
i = Image.open(ROOT / 'out/intro_1903/map1903.png'); d = ImageDraw.Draw(i); q = lambda P: [((x + 1300) / S, (1500 - y) / S) for x, y in P]
for w in water: d.line(q(w), fill='#06f', width=4)
for w in wall: d.line(q(w), fill='#e00', width=5)
for w in garden: d.line(q(w), fill='#d0d', width=4)
for w in tram: d.line(q(w), fill='#0a0', width=4)
i.crop((250, 230, 3080, 3370)).resize((1300, 1442)).save(ROOT / 'out/intro_1903/ov_f.png')
