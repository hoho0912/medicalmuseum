"""창경궁 동쪽 담을 문과 십자각에 잇는다. 문과 십자각(지도의 기준점)은 옮기지 않고 담의 끝만 고친다.
사용법: python walls2.py <vectors.json>"""
import json, sys
import numpy as np
P = json.load(open('out/palace_kan/scan2/place.json'))


def at(n, x, z):
    """실측 좌표의 점이 뷰어에서 놓인 곳"""
    v = P[n]; a = np.radians(v['yaw']); c, s = np.cos(a), np.sin(a)
    return (np.array([[c, s], [-s, c]]) @ (np.array([x, z]) - v['pin']) + v['at']).round(2).tolist()


F = sys.argv[1]; raw = open(F).read(); V = json.loads(raw); W = {w['id']: w for w in V['walls']}
# 선인문: 문의 가운데 축에 놓인 바깥 기둥 둘(모델 w613371838 의 cols_outer)에 담을 붙인다
c = np.array([-195.0, 69.39]); n_post, s_post = (c + [-1.62, -5.55]).round(2).tolist(), (c + [-.58, .92]).round(2).tolist()
W['w788842856']['pts'] = [n_post, at('ssj', 9.0, 6.6)]
e = W['w301282735_e']['pts']; e[:] = [p for p in e if p[1] > 76] + [s_post]
W['w788842857']['pts'][0] = at('nsj', 23.4, .2); W['w788842857']['pts'][-1] = [-214.75, -332.8]      # 월근문 서쪽 기둥
W['w788901981']['pts'][0] = [-210.15, -337.3]                  # 월근문 동쪽 기둥
for i in ('cg_east_n', 'cg_east_s'): W.pop(i, None)
V['walls'] = [w for w in V['walls'] if w['id'] in W] + [
    dict(id='cg_east_n', name='창경궁 동쪽 궁장(홍화문 북쪽)', pts=[at('hhm', -2614.4, 917.4), at('nsj', 15.3, 6.6)]),
    dict(id='cg_east_s', name='창경궁 동쪽 궁장(홍화문 남쪽)', pts=[at('hhm', -2629.4, 917.4), at('ssj', -.8, 1.0)])]
json.dump(V, open(F, 'w'), ensure_ascii=False, separators=(',', ':') if '", "' not in raw[:400] else (', ', ': '))
for i in ('w788842856', 'w301282735_e', 'w788842857', 'cg_east_n', 'cg_east_s'): print(i, next(w for w in V['walls'] if w['id'] == i)['pts'][:3])
