"""roads_era3.json builder (scratch). Coordinates read from map_1936_parcel / map_1922_topo crops."""
import json, sys
SRC_P = "1936_parcel 화면 따라그림"
SRC_T = "1922_topo 화면 따라그림(1936_parcel 범위 밖)"
R = []
def road(id, kind, width, pts, name="", src=SRC_P):
    R.append({"id": "r36_" + id, "name": name, "kind": kind, "width": float(width), "pts": [[float(x), float(z)] for x, z in pts], "source": src})

exec(open(sys.argv[1], encoding="utf-8").read())

out = {"era": 3, "baseMap": "1936_parcel", "roads": R, "streams": STREAMS, "trams": TRAMS, "labels": LABELS}
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print(len(R), Counter(r["kind"] for r in R))
