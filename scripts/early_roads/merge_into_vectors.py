"""시대·지도별 정합 도로 JSON을 viewer/data/vectors.json에 병합합니다.

지원 파일(우선 순위):
  - 1906_madeungsan(0기 기본): roads_1906.json -> fallback roads_era0.json  => roadsEra0 / streamsEra0 / tramsEra0 / roadLabelsEra0
  - 1908_blueprint (1기 기본): roads_1908.json -> fallback roads_era1.json  => roadsEra1 / streamsEra1 / tramsEra1 / roadLabelsEra1
  - 1908_changgyeong(1기 비교): roads_1908cg.json                          => roads1908cg / streams1908cg / trams1908cg / roadLabels1908cg
  - 1913_cadastral          : roads_1913.json                              => roads1913 / streams1913 / trams1913 / roadLabels1913
  - 1916_site      (2기 기본): roads_1916.json -> fallback roads_era2.json  => roadsEra2 / streamsEra2 / tramsEra2 / roadLabelsEra2
  - 1922_topo               : roads_1922.json                              => roads1922 / streams1922 / trams1922 / roadLabels1922
  - 1937_topo      (3기 기본): roads_1937.json                              => roadsEra3 / streamsEra3 / tramsEra3 / roadLabelsEra3
  - 1936_parcel    (3기 비교): roads_1936.json -> fallback roads_era3.json  => roads1936 / streams1936 / trams1936 / roadLabels1936
  - 1946_ams                 : roads_1946.json                              => roads1946 / streams1946 / trams1946 / roadLabels1946
  - 1951_ams_l952 (4기 기본): roads_1951.json                              => roads1951 / streams1951 / trams1951 / roadLabels1951
  - 1970_ams_l952 (5기 기본): roads_1970.json                              => roads1970 / streams1970 / trams1970 / roadLabels1970
  - 1968_seoul    (5기 비교): roads_1968.json (있으면 덮어씀)                => roads1968 / streams1968 / tram1968 / roadLabels1968

길의 가운데와 폭은 fit_to_map.py로 지도에 그려진 양쪽 선에 맞춘다. 지도 그림을 바꾸면 그 지도의 도로도 다시 맞춘다.

build_catalog_and_presets.py도 vectors.json을 쓸 때 load_early_road_keys()를 마지막에 펼쳐 적용합니다.

사용: python3 scripts/early_roads/merge_into_vectors.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
VECTORS = os.path.join(ROOT, "viewer", "data", "vectors.json")
KINDS = {"primary", "secondary", "tertiary", "residential", "service", "path", "footway",
         "primary_link", "living_street", "steps", "pedestrian", "busway"}   # 뒤 5가지는 현대 OSM 길


def _clean_pts(pts):
    out = []
    for p in pts or []:
        x, z = float(p[0]), float(p[1])
        if not (-480.0 <= x <= 1120.0 and -440.0 <= z <= 440.0):
            raise ValueError(f"범위 밖 좌표: {p}")
        out.append([round(x, 2), round(z, 2)])
    return out


def _load_one(path, allow_sidewalk=False):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    roads = []
    for r in d.get("roads", []):
        pts = _clean_pts(r.get("pts"))
        if len(pts) < 2:
            continue
        kind = r.get("kind", "residential")
        if kind not in KINDS:
            raise ValueError(f"{path}: 알 수 없는 kind {kind} ({r.get('id')})")
        sw = bool(r.get("sidewalk", kind in ("primary", "secondary"))) if allow_sidewalk else False
        roads.append({
            "id": r["id"],
            "name": r.get("name", ""),
            "kind": kind,
            "width": float(r.get("width", 4.0)),
            "sidewalk": sw,
            "pts": pts,
            "source": r.get("source", ""),
        })
        if len(r.get("ws") or []) == len(pts):   # 점마다의 폭(trace_roads.py)
            roads[-1]["ws"] = [round(float(w), 1) for w in r["ws"]]
    streams = []
    for s in d.get("streams", []):
        if len(s.get("pts") or []) < 2:
            continue
        se = {"id": s["id"], "name": s.get("name", ""), "width": float(s.get("width", 6.0)), "pts": _clean_pts(s.get("pts"))}
        if s.get("source"):
            se["source"] = s["source"]
        streams.append(se)
    trams = [
        {"id": t["id"], "pts": _clean_pts(t.get("pts")), "source": t.get("source", "")}
        for t in d.get("trams", [])
        if len(t.get("pts") or []) >= 2
    ]
    labels = []
    for l in d.get("labels", []):
        entry = {
            "id": l["id"],
            "name": l["name"],
            "name_ko": l.get("name_ko", l["name"]),
            "name_print": l.get("name_print", ""),
            "pos": [round(float(l["pos"][0]), 2), round(float(l["pos"][1]), 2)],
            "kind": l.get("kind", "major"),
            "source": l.get("source", ""),
        }
        if l.get("meaning_ko"):
            entry["meaning_ko"] = l["meaning_ko"]
        if l.get("note"):
            entry["note"] = l["note"]
        labels.append(entry)
    return roads, streams, trams, labels


def _first_existing(*names):
    for nm in names:
        p = os.path.join(HERE, nm)
        if os.path.exists(p):
            return p
    return None


ROAD_SPECS = [
    ("1906", ("roads_1906.json", "roads_era0.json"), ("roadsEra0", "streamsEra0", "tramsEra0", "roadLabelsEra0"), False, "1906 (0기)"),
    ("1908", ("roads_1908.json", "roads_era1.json"), ("roadsEra1", "streamsEra1", "tramsEra1", "roadLabelsEra1"), False, "1908 (1기)"),
    ("1908cg", ("roads_1908cg.json",), ("roads1908cg", "streams1908cg", "trams1908cg", "roadLabels1908cg"), False, "1908 창경궁 평면도(1기 비교)"),
    ("1913", ("roads_1913.json",), ("roads1913", "streams1913", "trams1913", "roadLabels1913"), False, "1913 지적원도"),
    ("1916", ("roads_1916.json", "roads_era2.json"), ("roadsEra2", "streamsEra2", "tramsEra2", "roadLabelsEra2"), False, "1916 (2기 기본)"),
    ("1922", ("roads_1922.json",), ("roads1922", "streams1922", "trams1922", "roadLabels1922"), False, "1922 경성도"),
    ("1937", ("roads_1937.json",), ("roadsEra3", "streamsEra3", "tramsEra3", "roadLabelsEra3"), False, "1937 (3기 기본)"),
    ("1936", ("roads_1936.json", "roads_era3.json"), ("roads1936", "streams1936", "trams1936", "roadLabels1936"), False, "1936 지번도"),
    ("1946", ("roads_1946.json",), ("roads1946", "streams1946", "trams1946", "roadLabels1946"), True, "1946 AMS"),
    ("1951", ("roads_1951.json",), ("roads1951", "streams1951", "trams1951", "roadLabels1951"), True, "1951 (4기 기본)"),
    ("1970", ("roads_1970.json",), ("roads1970", "streams1970", "trams1970", "roadLabels1970"), True, "1970 (5기 기본)"),
    ("1968", ("roads_1968.json",), ("roads1968", "streams1968", "tram1968", "roadLabels1968"), True, "1968 (5기 비교)"),
    ("era6", ("roads_era6.json",), ("roadsEra6", "streamsEra6", "tramsEra6", "roadLabelsEra6"), True, "6기 기본"),
    ("ortho1989", ("roads_ortho1989.json",), ("roadsOrtho1989", "streamsOrtho1989", "tramsOrtho1989", "roadLabelsOrtho1989"), True, "1989 정사영상"),
    ("ortho1996", ("roads_ortho1996.json",), ("roadsOrtho1996", "streamsOrtho1996", "tramsOrtho1996", "roadLabelsOrtho1996"), True, "1996 정사영상"),
    ("ortho2020", ("roads_ortho2020.json",), ("roadsOrtho2020", "streamsOrtho2020", "tramsOrtho2020", "roadLabelsOrtho2020"), True, "2020 정사영상"),
    ("osm", ("roads_osm.json",), ("roads", "streamsModern", "tramsModern", "roadLabels"), True, "현대 OSM (7기 기본)"),
]


def load_early_road_keys(only_tags=None):
    keys = {}
    allowed = None
    if only_tags:
        allowed = {t.strip().lower() for t in only_tags if t.strip()}
    for tag, fnames, (rk, sk, tk, lk), allow_sw, _ in ROAD_SPECS:
        if allowed is not None and tag.lower() not in allowed and rk.lower() not in allowed:
            continue
        p = _first_existing(*fnames)
        if not p:
            if allowed is not None:
                raise FileNotFoundError(f"Requested road source for '{tag}' not found: {fnames}")
            continue
        roads, streams, trams, labels = _load_one(p, allow_sidewalk=allow_sw)
        keys[rk] = roads
        keys[sk] = streams
        keys[tk] = trams
        keys[lk] = labels
    return keys


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-1913", action="store_true", help="Update only roads1913/streams1913/trams1913/roadLabels1913 in vectors.json")
    ap.add_argument(
        "--only",
        default=None,
        help="Comma-separated map tags to update selectively while preserving all other vectors.json keys (e.g. 1937,1936,1946,1968; valid: 1906,1908,1913,1916,1922,1937,1936,1946,1968)",
    )
    args = ap.parse_args()

    with open(VECTORS, encoding="utf-8") as f:
        vec = json.load(f)

    only_tags = []
    if args.only_1913:
        only_tags.append("1913")
    if args.only:
        only_tags.extend([t.strip() for t in args.only.split(",") if t.strip()])

    if only_tags:
        keys = load_early_road_keys(only_tags=only_tags)
        vec.update(keys)
        with open(VECTORS, "w", encoding="utf-8") as f:
            json.dump(vec, f, ensure_ascii=False, separators=(",", ":"))
        for tag, _, (rk, sk, tk, lk), _, label in ROAD_SPECS:
            if rk in keys:
                print(f"{label:14s}: 도로 {len(keys[rk]):3d}개, 하천 {len(keys[sk])}개, 전차선 {len(keys[tk])}개, 이름표 {len(keys[lk])}개 (선택 갱신 · 타 키 보존)")
        return

    # Full early-road refresh: delete ONLY the exact keys managed by ROAD_SPECS (preserves roadsEra6, roads1951, etc.)
    managed_keys = {k for _, _, grp, _, _ in ROAD_SPECS for k in grp}
    for k in list(vec.keys()):
        if k in managed_keys:
            del vec[k]
    keys = load_early_road_keys()
    vec.update(keys)
    with open(VECTORS, "w", encoding="utf-8") as f:
        json.dump(vec, f, ensure_ascii=False, separators=(",", ":"))
    for _, _, (rk, sk, tk, lk), _, label in ROAD_SPECS:
        if rk in keys:
            print(f"{label:14s}: 도로 {len(keys[rk]):3d}개, 하천 {len(keys[sk])}개, 전차선 {len(keys[tk])}개, 이름표 {len(keys[lk])}개")


if __name__ == "__main__":
    main()
