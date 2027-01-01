"""새 모델이 대신하는 옛 건물을 확인용 사본의 목록에서 먼저 뺀다(기준점 건물은 빼지 않는다)"""
import json
p = 'out/palace_kan/root/viewer/data/buildings.json'; B = json.load(open(p)); L = B if isinstance(B, list) else B['buildings']
OUT = {'w788189946', 'w788189947', 'w788109480', 'w788109479', 'w788109482', 'w788109483', 'w788109486', 'w788109487', 'w1445743593'}
L[:] = [b for b in L if b['id'] not in OUT]; json.dump(B, open(p, 'w'), ensure_ascii=False)
