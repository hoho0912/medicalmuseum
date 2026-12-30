"""영희전의 담과 전각에 걸린 나무를 뺀다(houses_1912.py 를 돌린 뒤에 돌린다)."""
import json, math, pathlib
import numpy as np
from scipy.spatial import cKDTree
HERE = pathlib.Path(__file__).parent; M = json.load(open(HERE / 'data/models/meta.json')); P = []
for k, m in M.items():
    if k.startswith('yonghuijeon') or k == 'hamchunmun':
        t = np.fromfile(HERE / f'data/models/{k}.f32', '<f4').reshape(-1, 3)[::3]; a = m['rot']
        P.append(np.c_[m['center'][0] + m['offset'][0] + math.cos(a) * t[:, 0] + math.sin(a) * t[:, 2], -m['center'][1] - m['offset'][2] + math.sin(a) * t[:, 0] - math.cos(a) * t[:, 2]])
T = cKDTree(np.concatenate(P)); J = json.load(open(HERE / 'data/houses_1912.json')); n = len(J['trees'])
J['trees'] = [t for t in J['trees'] if T.query(t[:2])[0] > 3.2 and not (13 < t[0] < 120 and 194 < t[1] < 254)]
json.dump(J, open(HERE / 'data/houses_1912.json', 'w')); print('뺀 나무', n - len(J['trees']))
