# -*- coding: utf-8 -*-
"""자료와 건물을 이을 때 콘텐츠·표기 스크립트가 함께 쓰는 규칙.

contents/building_places.json 의 same 에 묶인 건물은 시대마다 모형이 따로 있다. 수집 자료가 다른 시대의
모형을 가리키면 그 자료의 시대에 서 있는 모형으로 바꾼다.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILDINGS = {b["id"]: b for b in json.load(open(os.path.join(ROOT, "viewer/data/buildings.json"), encoding="utf-8"))}
SAME = [g["ids"] for g in json.load(open(os.path.join(ROOT, "contents/building_places.json"), encoding="utf-8"))["same"]]


def short_name(bid):
    return BUILDINGS[bid]["name"].split(" (")[0].strip()


def fit_eras(ids, eras):
    out = []
    for bid in ids:
        group = next((g for g in SAME if bid in g), None)
        if group and eras and not set(BUILDINGS[bid]["eras"]) & set(eras):
            out += [x for x in group if set(BUILDINGS[x]["eras"]) & set(eras)] or [bid]
        else:
            out.append(bid)
    return list(dict.fromkeys(out))


def linked(ids, eras, add=(), remove=()):
    return fit_eras([b for b in dict.fromkeys([*ids, *add]) if b not in set(remove)], eras)


def place_of(place, before, after):
    """장소 칸이 건물 이름을 이어 적은 것이면 바로잡은 건물의 이름으로 다시 적는다."""
    rest = place
    for name in sorted({short_name(b) for b in before}, key=len, reverse=True):
        rest = rest.replace(name, "")
    if before != after and place and not rest.replace("·", "").strip():
        return " · ".join(dict.fromkeys(short_name(b) for b in after))
    return place
