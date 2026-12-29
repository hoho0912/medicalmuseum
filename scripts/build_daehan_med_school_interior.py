#!/usr/bin/env python3
"""1·2기(1909~1922) 대한의원 부속의학교(총독부의원 의학강습소) 1·2층 내부 절개 배치도 데이터 생성기.

원자료 근거 (1차 원도·사진 직접 판독):
  1) 국가기록원 소장 1909~1910년 대한의원 의학교 신축설계도 원본 (구글 드라이브 02_도면/2기_병원건물_설계도_20261222/web/img/):
     - nak_0000021689.jpg (「大韓醫院醫學校建物平面圖 縮尺百分之一 / 3」, 1960×1271 — 1·2층 평면 및 치수)
     - nak_0000021694.jpg (「大韓醫院醫學校平面圖」, 1960×1386 — 1·2층 평면·축척자)
     - nak_0000021691.jpg (「大韓醫院醫學校新築設計圖 / 5」, 정면도)
     - nak_0000021692.jpg (「大韓醫院醫學校軸組及各斷面圖 / 6」, 교실단면·중앙단면·종단면)
     - nak_0000021693.jpg (「大韓醫院醫學校背面及側面圖 / 7」, 배면도·측면도)
     - nak_0000023243.jpg (「大韓醫院醫學校玄關詳細圖」, 축척 1:20 — 층고 13척, 징두리판벽 3.5척, 창고 6척+란마 1.8척)
     - nak_0000022734.jpg (「大韓醫院醫學校御眞影奉安置所及受付口詳細圖」 — 2층 강당 어진영안치소·강단, 1층 수부구, 교실 상하개폐 흑판)
  2) 1913년 간행 실내 도판 (구글 드라이브 콘텐츠_원본/01_옛사진·그림/jp_media_plate_ggc_hosp_interior_1913.jpg):
     - 하단 컷 「朝鮮總督府醫院附屬醫學講習所敎室」 (1912년 현황, 교실 4열 장의자·교단·흑판·표본장)

좌표계:
  - viewer/assets/models/daehan_med_school_1909.glb 및 manifest.json(charity_ward_sw_1916)과 동일:
    +X = 동(정면 우측), -X = 서(정면 좌측), 외벽 외면 기준 X=[-29.545, +29.545] (195척 = 59.091m)
    +Y = 북(배면, 복도·변소 연결 방향), -Y = 남(정면 현관 방향), 외벽 외면 기준 Y=[-6.061, +6.667] (42척 = 12.727m)
    +Z = 높이 (GL=0.0, 화강석 기단 상단 +0.727m, 1층 바닥 +0.73m, 2층 바닥 +5.18m, 2층 클리핑 +5.15m)
  - Three.js 월드 변환: group.position = (-123.89, groundY + 0.50, +79.81), rotation.y = +0.2806 rad
    로컬 (x, y, z) -> Three.js (x, z, -y)
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "viewer" / "data" / "daehan_med_school_interior_1909.json"

CHEOK = 10.0 / 33.0  # 0.303030... m (1909년 도면 실측 축척 1척)

TE = 0.24  # 목조 회벽 외벽 두께 (0.8척)
TI = 0.20  # 주요 내벽 두께
TP = 0.16  # 경량 목조 간막이 두께
HE = TE * 0.5
HI = TI * 0.5
HP = TP * 0.5

# 외벽 외면 기준선 (daehan_med_school_1909.glb Mat_WhitePlaster와 0.000m 일치)
X_W_OUT = -97.5 * CHEOK   # -29.545
X_W_IN = -73.5 * CHEOK    # -22.273 (서익 동외면)
X_C_W = -31.5 * CHEOK     # -9.545  (중앙부 서외면)
X_C_E = +31.5 * CHEOK     # +9.545  (중앙부 동외면)
X_E_IN = +73.5 * CHEOK    # +22.273 (동익 서외면)
X_E_OUT = +97.5 * CHEOK   # +29.545

Y_N2_OUT = +22.0 * CHEOK  # +6.667  (양익 북외면)
Y_N1_OUT = +16.0 * CHEOK  # +4.848  (본채 북외면)
Y_S1_OUT = -14.0 * CHEOK  # -4.242  (교실·계단 남외면)
Y_S2_OUT = -20.0 * CHEOK  # -6.061  (양익·중앙부 남외면)

# 벽체 중심선 (외벽은 외면에서 HE=0.12m 안쪽)
X0 = X_W_OUT + HE         # -29.425 (서익 서벽)
X1 = X_W_IN - HE          # -22.393 (서익/서교실 경계벽)
X2 = -43.5 * CHEOK        # -13.182 (서교실/서계단 경계벽)
X3 = X_C_W + HE           # -9.425  (서계단/중앙부 경계벽)
X4 = -16.5 * CHEOK        # -5.000  (편집실/학생감실 경계벽)
X5 = -6.0 * CHEOK         # -1.818  (현관 서벽)
X6 = +6.0 * CHEOK         # +1.818  (현관 동벽)
X7 = +16.5 * CHEOK        # +5.000  (수부·응접실/사무실·부장실 경계벽)
X8 = X_C_E - HE           # +9.425  (중앙부/동계단 경계벽)
X9 = +43.5 * CHEOK        # +13.182 (동계단/동교실 경계벽)
X10 = X_E_IN + HE         # +22.393 (동교실/동익 경계벽)
X11 = X_E_OUT - HE        # +29.425 (동익 동벽)

Y_N2 = Y_N2_OUT - HE      # +6.547  (양익 북외벽)
Y_N1 = Y_N1_OUT - HE      # +4.728  (본채 북외벽)
Y_C2 = +10.0 * CHEOK      # +3.030  (북측 복도 남벽, 복도 폭 6척=1.82m)
Y_W = +7.0 * CHEOK        # +2.121  (양익 준비실/기계실 경계벽)
Y_C1 = +4.0 * CHEOK       # +1.212  (1층 중앙 북측실 남벽, 깊이 12척=3.64m)
Y_M = -5.0 * CHEOK        # -1.515  (1층 중앙 남측실 북벽, 깊이 15척=4.55m)
Y_ST = -8.0 * CHEOK       # -2.424  (1층 계단 하부 잡고 북벽, 깊이 6척=1.82m)
Y_S1 = Y_S1_OUT + HE      # -4.122  (교실·계단 남외벽)
Y_S2 = Y_S2_OUT + HE      # -5.941  (양익·중앙부 남외벽)


def r3(v):
    return round(float(v), 3)


def make_wall(
    x0,
    y0,
    x1,
    y1,
    thickness,
    kind="interior",
    openings=None,
    ext_side=None,
    start_pad=0.0,
    end_pad=0.0,
    ext_faces=None,
    in_style="wainscot1060",
    in_style_neg=None,
):
    faces = ext_faces if ext_faces is not None else (ext_side or "")
    rec = {
        "x0": r3(x0),
        "y0": r3(y0),
        "x1": r3(x1),
        "y1": r3(y1),
        "t": r3(thickness),
        "kind": kind,
        "openings": openings or [],
    }
    if start_pad:
        rec["startPad"] = r3(start_pad)
    if end_pad:
        rec["endPad"] = r3(end_pad)
    if ext_side:
        rec["extSide"] = ext_side
    if faces:
        rec["extFaces"] = faces
    if in_style:
        rec["inStyle"] = in_style
    if in_style_neg:
        rec["inStyleNeg"] = in_style_neg
    return rec


def wall_bbox(w):
    dx = w["x1"] - w["x0"]
    dy = w["y1"] - w["y0"]
    L = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / L, dy / L
    sp = w.get("startPad", 0.0)
    ep = w.get("endPad", 0.0)
    ax0, ay0 = w["x0"] - ux * sp, w["y0"] - uy * sp
    ax1, ay1 = w["x1"] + ux * ep, w["y1"] + uy * ep
    ht = w["t"] * 0.5
    if abs(ux) > abs(uy):
        return (min(ax0, ax1), ay0 - ht, max(ax0, ax1), ay0 + ht)
    return (ax0 - ht, min(ay0, ay1), ax0 + ht, max(ay0, ay1))


def validate_floor_walls(floor_num, walls):
    boxes = [wall_bbox(w) for w in walls]
    overlaps = []
    for i in range(len(walls)):
        x0a, y0a, x1a, y1a = boxes[i]
        for j in range(i + 1, len(walls)):
            x0b, y0b, x1b, y1b = boxes[j]
            ox = min(x1a, x1b) - max(x0a, x0b)
            oy = min(y1a, y1b) - max(y0a, y0b)
            if ox > 0.005 and oy > 0.005:
                overlaps.append((i, j, round(ox, 3), round(oy, 3), round(ox * oy, 4)))
    if overlaps:
        raise ValueError(f"{floor_num}F wall overlaps detected ({len(overlaps)}): {overlaps[:6]}")
    for i, w in enumerate(walls):
        L = ((w["x1"] - w["x0"]) ** 2 + (w["y1"] - w["y0"]) ** 2) ** 0.5
        lo = -w.get("startPad", 0.0)
        hi = L + w.get("endPad", 0.0)
        for op in w.get("openings", []):
            if op["d0"] < lo - 1e-4 or op["d1"] > hi + 1e-4:
                raise ValueError(f"{floor_num}F wall #{i} opening {op} outside [{lo:.3f}, {hi:.3f}]")


def validate_floor_rooms(floor_num, rooms):
    """같은 층 실 바닥 사각형(rect·extraRects)끼리의 평면 겹침(공면 Z-fighting 원인)을 자동 검증한다."""
    rects = []
    for r in rooms:
        for k, rc in enumerate([r["rect"], *(r.get("extraRects") or [])]):
            rects.append((r["id"], r["nameKo"], k, rc))
    overlaps = []
    for i in range(len(rects)):
        id1, n1, k1, (x0a, y0a, x1a, y1a) = rects[i]
        for j in range(i + 1, len(rects)):
            id2, n2, k2, (x0b, y0b, x1b, y1b) = rects[j]
            ox = min(x1a, x1b) - max(x0a, x0b)
            oy = min(y1a, y1b) - max(y0a, y0b)
            if ox > 0.005 and oy > 0.005:
                overlaps.append((f"{id1}({n1})[{k1}]", f"{id2}({n2})[{k2}]", round(ox, 3), round(oy, 3)))
    if overlaps:
        raise ValueError(f"{floor_num}F room floor overlaps detected ({len(overlaps)}): {overlaps[:6]}")


def win(center, width, sill=0.95, head=2.65):
    return {"type": "window", "d0": r3(center - width * 0.5), "d1": r3(center + width * 0.5), "sill": r3(sill), "head": r3(head)}


def door(center, width=1.15, head=2.35):
    return {"type": "door", "d0": r3(center - width * 0.5), "d1": r3(center + width * 0.5), "sill": 0.0, "head": r3(head)}


def counter_win(center, width=1.50, sill=1.05, head=2.15):
    return {"type": "counter", "d0": r3(center - width * 0.5), "d1": r3(center + width * 0.5), "sill": r3(sill), "head": r3(head)}


def make_room(
    rid,
    floor,
    zone,
    name_ko,
    name_hanja,
    short_label,
    category,
    x0,
    y0,
    x1,
    y1,
    finish,
    finish_ko,
    role,
    basis,
    label_pos=None,
    extra_rects=None,
    furniture=None,
    photo_ref="",
):
    rect = [r3(x0), r3(y0), r3(x1), r3(y1)]
    extras = [[r3(v) for v in er] for er in (extra_rects or [])]
    all_rects = [rect, *extras]
    area = sum(abs(rc[2] - rc[0]) * abs(rc[3] - rc[1]) for rc in all_rects)
    lp = label_pos if label_pos else [(x0 + x1) * 0.5, (y0 + y1) * 0.5]
    rec = {
        "id": rid,
        "floor": floor,
        "zone": zone,
        "nameKo": name_ko,
        "nameHanja": name_hanja,
        "shortLabel": short_label,
        "category": category,
        "rect": rect,
        "extraRects": extras,
        "areaM2": round(area, 1),
        "finish": finish,
        "finishKo": finish_ko,
        "role1908": role,
        "room2002": "1922~1923년 2층 벽돌 시료외래로 개축 후 한국전쟁기 소실",
        "basis": basis,
        "labelPos": [r3(lp[0]), r3(lp[1])],
        "furniture": furniture or [],
    }
    if photo_ref:
        rec["photoRef"] = photo_ref
    return rec


def classroom_furniture(xc, yc, face_dir="west"):
    """1913년 부속의학강습소 교실 도판(jp_media_plate_ggc_hosp_interior_1913.jpg)과
    nak_0000022734.jpg 상하개폐 흑판(上卸黑板)을 반영한 교실 집기 배치."""
    items = []
    if face_dir == "west":
        items.append({"kind": "blackboard", "x": r3(xc - 4.24), "y": r3(yc - 0.10), "w": 0.14, "d": 2.40})
        items.append({"kind": "dais", "x": r3(xc - 3.60), "y": r3(yc - 0.10), "w": 1.15, "d": 3.00})
        items.append({"kind": "lectern", "x": r3(xc - 3.55), "y": r3(yc - 0.10), "w": 0.65, "d": 1.10})
        items.append({"kind": "glass_cabinet", "x": r3(xc - 3.95), "y": r3(yc + 2.55), "w": 0.55, "d": 1.45})
        for col in range(4):
            bx = xc - 1.75 + col * 1.42
            for row in range(2):
                by = yc - 1.55 + row * 2.95
                items.append({"kind": "school_bench", "x": r3(bx), "y": r3(by), "w": 0.78, "d": 2.35})
    else:
        items.append({"kind": "blackboard", "x": r3(xc + 4.24), "y": r3(yc - 0.10), "w": 0.14, "d": 2.40})
        items.append({"kind": "dais", "x": r3(xc + 3.60), "y": r3(yc - 0.10), "w": 1.15, "d": 3.00})
        items.append({"kind": "lectern", "x": r3(xc + 3.55), "y": r3(yc - 0.10), "w": 0.65, "d": 1.10})
        items.append({"kind": "glass_cabinet", "x": r3(xc + 3.95), "y": r3(yc + 2.55), "w": 0.55, "d": 1.45})
        for col in range(4):
            bx = xc + 1.75 - col * 1.42
            for row in range(2):
                by = yc - 1.55 + row * 2.95
                items.append({"kind": "school_bench", "x": r3(bx), "y": r3(by), "w": 0.78, "d": 2.35})
    return items


def instrument_room_furniture(xc, yc, side="west"):
    """기계실(器械室) 기능 배치: 벽면 대형 유리 기구장과 중앙 기구대(실내 사진 미전래, 용도 추정)."""
    items = [
        {"kind": "lab_bench", "x": r3(xc), "y": r3(yc - 0.80), "w": 3.00, "d": 1.15},
        {"kind": "table", "x": r3(xc), "y": r3(yc + 1.45), "w": 2.60, "d": 1.00},
    ]
    wall_x = xc + 2.85 if side == "west" else xc - 2.85
    items.append({"kind": "glass_cabinet", "x": r3(wall_x), "y": r3(yc - 1.85), "w": 0.55, "d": 2.20})
    items.append({"kind": "glass_cabinet", "x": r3(wall_x), "y": r3(yc + 1.10), "w": 0.55, "d": 2.20})
    return items


def prep_room_furniture(xc, yc):
    """준비실(準備室) 기능 배치: 중앙 준비 탁자와 벽면 수납장(실내 사진 미전래, 용도 추정)."""
    return [
        {"kind": "table", "x": r3(xc), "y": r3(yc + 0.10), "w": 2.60, "d": 1.05},
        {"kind": "glass_cabinet", "x": r3(xc - 2.20), "y": r3(yc - 1.55), "w": 1.50, "d": 0.52},
        {"kind": "cabinet", "x": r3(xc + 1.95), "y": r3(yc - 1.55), "w": 1.40, "d": 0.50},
    ]


def build_floor1():
    """1층(階下平面): 1909년 nak_0000021689.jpg · 21694.jpg 원도 기준 19개 실 구획."""
    # ── 외벽 (남북 벽이 모서리 ±HE를 점유, 동서 벽은 내면에서 ±HE 멈춤) ──
    walls = [
        # 1) 서익 서외벽 (X0, Y_S2..Y_N2, 길이 12.488m)
        make_wall(X0, Y_S2, X0, Y_N2, TE, "exterior",
                  [win(1.55, 1.35), win(4.15, 1.35), win(6.75, 1.35), win(9.55, 1.25), win(11.20, 1.25)],
                  "W", start_pad=HE, end_pad=HE, ext_faces="WSN"),
        # 2) 동익 동외벽 (X11, Y_S2..Y_N2)
        make_wall(X11, Y_S2, X11, Y_N2, TE, "exterior",
                  [win(1.55, 1.35), win(4.15, 1.35), win(6.75, 1.35), win(9.55, 1.25), win(11.20, 1.25)],
                  "E", start_pad=HE, end_pad=HE, ext_faces="ESN"),

        # 3) 서익 남외벽 (Y_S2, X0..X1, 길이 7.032m: 2개 쌍창)
        make_wall(X0, Y_S2, X1, Y_S2, TE, "exterior",
                  [win(2.00, 1.90), win(5.05, 1.90)],
                  "S", start_pad=-HE, end_pad=-HE, ext_faces="S"),
        # 4) 동익 남외벽 (Y_S2, X10..X11)
        make_wall(X10, Y_S2, X11, Y_S2, TE, "exterior",
                  [win(2.00, 1.90), win(5.05, 1.90)],
                  "S", start_pad=-HE, end_pad=-HE, ext_faces="S"),

        # 5) 서익/서교실 경계벽 (X1, Y_S2..Y_N2): 남단·북단 돌출부는 외벽, 중간은 내벽
        make_wall(X1, Y_S2, X1, Y_S1, TE, "exterior", [], "E", start_pad=HE, end_pad=-HE, ext_faces="ES"),
        make_wall(X1, Y_S1, X1, Y_N1, TE, "interior",
                  [door(0.95, 1.10), door(8.00, 1.35)],
                  start_pad=HE, end_pad=HE),
        make_wall(X1, Y_N1, X1, Y_N2, TE, "exterior", [], "E", start_pad=-HE, end_pad=HE, ext_faces="EN"),

        # 6) 동교실/동익 경계벽 (X10, Y_S2..Y_N2)
        make_wall(X10, Y_S2, X10, Y_S1, TE, "exterior", [], "W", start_pad=HE, end_pad=-HE, ext_faces="WS"),
        make_wall(X10, Y_S1, X10, Y_N1, TE, "interior",
                  [door(0.95, 1.10), door(8.00, 1.35)],
                  start_pad=HE, end_pad=HE),
        make_wall(X10, Y_N1, X10, Y_N2, TE, "exterior", [], "W", start_pad=-HE, end_pad=HE, ext_faces="WN"),

        # 7) 서익·동익 북외벽 (Y_N2, 3개 창 — 21693 배면도)
        make_wall(X0, Y_N2, X1, Y_N2, TE, "exterior",
                  [win(1.45, 1.15), win(3.52, 1.15), win(5.58, 1.15)],
                  "N", start_pad=-HE, end_pad=-HE, ext_faces="N"),
        make_wall(X10, Y_N2, X11, Y_N2, TE, "exterior",
                  [win(1.45, 1.15), win(3.52, 1.15), win(5.58, 1.15)],
                  "N", start_pad=-HE, end_pad=-HE, ext_faces="N"),

        # 8) 서·동 후퇴부 남외벽 (Y_S1, X1..X3 및 X8..X10, 길이 12.968m: 교실 4창 + 잡고 1창)
        make_wall(X1, Y_S1, X3, Y_S1, TE, "exterior",
                  [win(1.25, 1.40), win(3.50, 1.40), win(5.75, 1.40), win(8.00, 1.40), win(11.05, 1.40)],
                  "S", start_pad=-HE, end_pad=-HE, ext_faces="S"),
        make_wall(X8, Y_S1, X10, Y_S1, TE, "exterior",
                  [win(1.90, 1.40), win(4.95, 1.40), win(7.20, 1.40), win(9.45, 1.40), win(11.70, 1.40)],
                  "S", start_pad=-HE, end_pad=-HE, ext_faces="S"),

        # 9) 중앙부 서·동 외벽 돌출단 (X3·X8, Y_S2..Y_S1) 및 남외벽 (Y_S2, X3..X8, 길이 18.850m)
        make_wall(X3, Y_S2, X3, Y_S1, TE, "exterior", [], "W", start_pad=HE, end_pad=HE, ext_faces="WS"),
        make_wall(X8, Y_S2, X8, Y_S1, TE, "exterior", [], "E", start_pad=HE, end_pad=HE, ext_faces="ES"),
        make_wall(X3, Y_S2, X8, Y_S2, TE, "exterior",
                  [
                      win(1.55, 1.35), win(3.95, 1.35), win(6.30, 1.25),   # 학생공실 3창
                      door(9.425, 1.94, head=2.60),                        # 중앙 현관 주출입문 (daehan_med_school_1909.glb Mat_WoodDoor 일치)
                      win(12.85, 1.30),                                    # 응접실 1창
                      win(15.40, 1.30), win(17.45, 1.30),                  # 부장실 2창
                  ],
                  "S", start_pad=-HE, end_pad=-HE, ext_faces="S"),

        # 10) 본채 북외벽 (Y_N1, X1..X10, 총 44.786m: 21693 배면도 창·중앙 후문)
        make_wall(X1, Y_N1, X10, Y_N1, TE, "exterior",
                  [
                      win(2.40, 1.20), win(6.00, 1.20), win(10.80, 1.30),   # 서 복도·계단 3창
                      win(14.55, 1.20), win(16.35, 1.20),                   # 편집실 2창
                      win(19.00, 1.20),                                     # 학생감실 1창
                      door(22.393, 1.94, head=2.55),                        # 중앙 북측 후문 (연결복도·변소 방향)
                      win(25.80, 1.20),                                     # 수부 1창
                      win(28.45, 1.20), win(30.25, 1.20),                   # 사무실 2창
                      win(34.00, 1.30), win(38.80, 1.20), win(42.40, 1.20), # 동 계단·복도 3창
                  ],
                  "N", start_pad=-HE, end_pad=-HE, ext_faces="N"),

        # ── 주요 내벽 ──
        # 11) 양익 준비실/기계실 경계벽 (Y_W, 중앙 쌍여닫이문)
        make_wall(X0, Y_W, X1, Y_W, TI, "interior", [door(3.52, 1.35)], start_pad=-HE, end_pad=-HE),
        make_wall(X10, Y_W, X11, Y_W, TI, "interior", [door(3.52, 1.35)], start_pad=-HE, end_pad=-HE),

        # 12) 좌우 교실 북측 복도벽 (Y_C2, 각 교실 2개 쌍여닫이문)
        make_wall(X1, Y_C2, X2, Y_C2, TI, "interior", [door(1.50, 1.35), door(7.50, 1.35)], start_pad=-HE, end_pad=-HI),
        make_wall(X9, Y_C2, X10, Y_C2, TI, "interior", [door(1.65, 1.35), door(7.65, 1.35)], start_pad=-HI, end_pad=-HE),

        # 13) 좌우 교실/계단실 경계벽 (X2·X9, Y_S1..Y_C2)
        make_wall(X2, Y_S1, X2, Y_C2, TI, "interior", [], start_pad=-HE, end_pad=HI),
        make_wall(X9, Y_S1, X9, Y_C2, TI, "interior", [], start_pad=-HE, end_pad=HI),

        # 14) 계단 하부 잡고 북벽 (Y_ST, X2..X3 및 X8..X9, 복도측 출입문)
        make_wall(X2, Y_ST, X3, Y_ST, TP, "partition", [door(2.85, 0.95)], start_pad=-HI, end_pad=-HE),
        make_wall(X8, Y_ST, X9, Y_ST, TP, "partition", [door(0.90, 0.95)], start_pad=-HE, end_pad=-HI),

        # 15) 중앙부 남측실(학생공실·응접실·부장실) 서·동·북·간막이벽
        make_wall(X3, Y_S1, X3, Y_M, TI, "interior", [], start_pad=-HE, end_pad=HI),
        make_wall(X8, Y_S1, X8, Y_M, TI, "interior", [], start_pad=-HE, end_pad=HI),
        make_wall(X5, Y_S2, X5, Y_M, TI, "interior", [door(2.55, 1.15)], start_pad=-HE, end_pad=HI),
        make_wall(X6, Y_S2, X6, Y_M, TI, "interior", [door(2.55, 1.15)], start_pad=-HE, end_pad=HI),
        make_wall(X7, Y_S2, X7, Y_M, TP, "partition", [door(3.40, 1.05)], start_pad=-HE, end_pad=-HI),
        # 학생공실 북벽 (Y_M, X3..X5) 및 응접실·부장실 북벽 (Y_M, X6..X8)
        make_wall(X3, Y_M, X5, Y_M, TI, "interior", [door(5.35, 1.35)], start_pad=-HI, end_pad=-HI),
        make_wall(X6, Y_M, X8, Y_M, TI, "interior", [door(1.65, 1.15), door(5.55, 1.15)], start_pad=-HI, end_pad=-HI),

        # 16) 중앙부 북측실(편집실·학생감실·수부·사무실) 서·동·남·간막이벽
        make_wall(X3, Y_C1, X3, Y_N1, TI, "interior", [], start_pad=HI, end_pad=-HE),
        make_wall(X4, Y_C1, X4, Y_N1, TP, "partition", [door(0.95, 1.00)], start_pad=-HI, end_pad=-HE),
        make_wall(X5, Y_C1, X5, Y_N1, TI, "interior", [], start_pad=HI, end_pad=-HE),
        make_wall(X6, Y_C1, X6, Y_N1, TI, "interior", [door(1.10, 1.05)], start_pad=HI, end_pad=-HE),
        make_wall(X7, Y_C1, X7, Y_N1, TP, "partition", [door(1.05, 1.00)], start_pad=-HI, end_pad=-HE),
        make_wall(X8, Y_C1, X8, Y_N1, TI, "interior", [], start_pad=HI, end_pad=-HE),
        # 편집실·학생감실 남벽 (Y_C1, X3..X5)
        make_wall(X3, Y_C1, X5, Y_C1, TI, "interior", [door(1.60, 1.10), door(5.45, 1.10)], start_pad=-HI, end_pad=-HI),
        # 수부·사무실 남벽 (Y_C1, X6..X8): 수부구(受付口, nak_0000022734.jpg) 창구 + 사무실 출입문
        make_wall(X6, Y_C1, X8, Y_C1, TI, "interior", [counter_win(1.60, 1.45, sill=1.05, head=2.15), door(5.65, 1.15)], start_pad=-HI, end_pad=-HI),
    ]
    validate_floor_walls(1, walls)

    rooms = [
        # 서익
        make_room("s1_prep_w", 1, "north", "준비실", "準備室", "준비실", "edu",
                  X0 + HE, Y_W + HI, X1 - HE, Y_N2 - HE, "wood", "미송 마루",
                  "서측 돌출익 북쪽 준비실이다. 기계실·복도와 문으로 이어지며 실험·수업 준비 공간이다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(準備室) · 21692(징두리판벽)",
                  furniture=prep_room_furniture((X0 + X1) * 0.5, (Y_W + Y_N2) * 0.5)),
        make_room("s1_inst_w", 1, "south", "기계실", "器械室", "기계실", "edu",
                  X0 + HE, Y_S2 + HE, X1 - HE, Y_W - HI, "wood", "미송 마루",
                  "서측 돌출익 남쪽 기계실이다. 의학 교육용 기구·표본을 보관하고 서측 교실과 준비실로 연결된다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(器械室) · 21692(징두리판벽)",
                  furniture=instrument_room_furniture((X0 + X1) * 0.5, (Y_S2 + Y_W) * 0.5, "west")),
        # 서측 날개
        make_room("s1_class_w", 1, "south", "교실", "敎室", "교실", "edu",
                  X1 + HE, Y_S1 + HE, X2 - HI, Y_C2 - HI, "wood", "미송 마루",
                  "1층 서측 교실(30×24척, 약 20평)이다. 1913년 간행 부속의학강습소 교실 도판의 4열 장의자·교단·표본장과 원도 nak_0000022734의 상하개폐 흑판을 반영했다.",
                  "국가기록원 nak_0000021689·21694(敎室) · 22734(上卸黑板) · 1913년 도판",
                  photo_ref="1913년 간행 『조선총독부의원 부속의학강습소 교실』 도판",
                  furniture=classroom_furniture((X1 + X2) * 0.5, (Y_S1 + Y_C2) * 0.5, "west")),
        make_room("s1_store_w", 1, "south", "잡고", "雜庫", "잡고", "support",
                  X2 + HI, Y_S1 + HE, X3 - HE, Y_ST - HP, "wood", "미송 마루",
                  "서측 계단 남쪽에 둔 소규모 수납 창고다(21689 雜庫, 21694는 무표기).",
                  "국가기록원 nak_0000021689(雜庫)",
                  furniture=[{"kind": "cabinet", "x": r3((X2 + X3) * 0.5 - 0.8), "y": r3((Y_S1 + Y_ST) * 0.5 - 0.25), "w": 1.35, "d": 0.48}]),
        make_room("s1_stair_w", 1, "core", "계단실", "", "계단실", "circulation",
                  X2 + HI, Y_ST + HP, X3 - HI, Y_C2, "wood", "목조 계단",
                  "1층과 2층 강당·교실을 잇는 서측 목조 계단실이다.",
                  "국가기록원 nak_0000021689·21692(縱斷面)",
                  label_pos=[(X2 + X3) * 0.5, 0.2]),
        # 중앙 서측
        make_room("s1_edit", 1, "north", "편집실", "編輯室", "편집실", "admin",
                  X3 + HI, Y_C1 + HI, X4 - HP, Y_N1 - HE, "wood", "미송 마루",
                  "중앙 북측 서쪽의 편집실이다. 교과서·강의록 편찬을 맡던 실로 추정된다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(編輯室)",
                  furniture=[
                      {"kind": "desk", "x": r3((X3 + X4) * 0.5 - 0.55), "y": r3((Y_C1 + Y_N1) * 0.5 + 0.35), "w": 1.45, "d": 0.78},
                      {"kind": "glass_cabinet", "x": r3(X3 + 0.55), "y": r3((Y_C1 + Y_N1) * 0.5 + 0.2), "w": 0.48, "d": 1.65},
                  ]),
        make_room("s1_proctor", 1, "north", "학생감실", "學生監室", "학생감실", "admin",
                  X4 + HP, Y_C1 + HI, X5 - HI, Y_N1 - HE, "wood", "미송 마루",
                  "학생 지도를 담당한 학생감의 집무실이다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(學生監室)",
                  furniture=[
                      {"kind": "desk", "x": r3((X4 + X5) * 0.5 + 0.15), "y": r3((Y_C1 + Y_N1) * 0.5 + 0.35), "w": 1.30, "d": 0.75},
                      {"kind": "chair", "x": r3((X4 + X5) * 0.5 + 0.15), "y": r3((Y_C1 + Y_N1) * 0.5 - 0.30), "w": 0.50, "d": 0.50},
                  ]),
        make_room("s1_student_wait", 1, "south", "학생공실", "學生控室", "학생공실", "support",
                  X3 + HI, Y_S2 + HE, X5 - HI, Y_M - HI, "wood", "미송 마루",
                  "중앙 현관 서쪽에 둔 학생 대기·휴게실이다(25.5×15척, 실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(學生控室)",
                  furniture=[
                      {"kind": "bench", "x": r3((X3 + X5) * 0.5 - 1.55), "y": r3((Y_S2 + Y_M) * 0.5 - 0.85), "w": 2.40, "d": 0.55},
                      {"kind": "bench", "x": r3((X3 + X5) * 0.5 - 1.55), "y": r3((Y_S2 + Y_M) * 0.5 + 0.75), "w": 2.40, "d": 0.55},
                      {"kind": "table", "x": r3((X3 + X5) * 0.5 + 1.55), "y": r3((Y_S2 + Y_M) * 0.5), "w": 2.10, "d": 0.95},
                  ]),
        # 중앙 현관 및 복도
        make_room("s1_hall", 1, "core", "현관", "玄關", "현관", "circulation",
                  X5 + HI, Y_S2 + HE, X6 - HI, Y_N1 - HE, "tile_cement", "현관 포장·미송 마루",
                  "정면 포치에서 북측 후문까지 관통하는 중앙 현관 홀이다. 동측에 수부구와 응접실, 서측에 학생공실이 면한다.",
                  "국가기록원 nak_0000021689·21694(玄關) · 23243(玄關詳細圖)",
                  label_pos=[0.0, -3.5]),
        make_room("s1_corridor", 1, "core", "복도", "", "복도", "circulation",
                  X3 - HI, Y_M + HI, X5 + HI, Y_C1 - HI, "wood", "미송 마루",
                  "중앙 동서 복도(폭 9척)와 좌우 교실 북측 복도(폭 6척)를 잇는 1층 주 동선이다.",
                  "국가기록원 nak_0000021689·21694(1층 평면도)",
                  extra_rects=[
                      [X6 - HI, Y_M + HI, X8 + HI, Y_C1 - HI],
                      [X1 + HE, Y_C2 + HI, X3 - HI, Y_N1 - HE],
                      [X8 + HI, Y_C2 + HI, X10 - HE, Y_N1 - HE],
                  ],
                  label_pos=[-17.5, 3.88]),
        # 중앙 동측
        make_room("s1_recep_desk", 1, "north", "수부", "受付", "수부", "admin",
                  X6 + HI, Y_C1 + HI, X7 - HP, Y_N1 - HE, "wood", "미송 마루",
                  "중앙 복도 쪽으로 장식 상인방이 달린 수부구(受付口, nak_0000022734)를 둔 접수실이다.",
                  "국가기록원 nak_0000021689·21694(受付) · 22734(受付口詳細圖)",
                  furniture=[
                      {"kind": "counter", "x": r3((X6 + X7) * 0.5), "y": r3(Y_C1 + 0.58), "w": 2.20, "d": 0.65},
                      {"kind": "chair", "x": r3((X6 + X7) * 0.5), "y": r3(Y_C1 + 1.35), "w": 0.48, "d": 0.48},
                  ]),
        make_room("s1_office", 1, "north", "사무실", "事務室", "사무실", "admin",
                  X7 + HP, Y_C1 + HI, X8 - HI, Y_N1 - HE, "wood", "미송 마루",
                  "부속의학교 학사·서무를 처리하던 사무실이다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(事務室)",
                  furniture=[
                      {"kind": "desk", "x": r3((X7 + X8) * 0.5 - 0.55), "y": r3((Y_C1 + Y_N1) * 0.5 + 0.35), "w": 1.50, "d": 0.78},
                      {"kind": "glass_cabinet", "x": r3(X8 - 0.55), "y": r3((Y_C1 + Y_N1) * 0.5 + 0.15), "w": 0.48, "d": 1.80},
                  ]),
        make_room("s1_reception", 1, "south", "응접실", "應接室", "응접실", "admin",
                  X6 + HI, Y_S2 + HE, X7 - HP, Y_M - HI, "wood", "미송 마루",
                  "현관 동쪽과 부장실 사이에 둔 응접실이다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(應接室)",
                  furniture=[
                      {"kind": "draped_table", "x": r3((X6 + X7) * 0.5), "y": r3((Y_S2 + Y_M) * 0.5), "w": 1.45, "d": 0.95},
                      {"kind": "upholstered_chair", "x": r3((X6 + X7) * 0.5), "y": r3((Y_S2 + Y_M) * 0.5 - 0.82), "w": 0.55, "d": 0.55},
                      {"kind": "upholstered_chair", "x": r3((X6 + X7) * 0.5), "y": r3((Y_S2 + Y_M) * 0.5 + 0.82), "w": 0.55, "d": 0.55},
                  ]),
        make_room("s1_director", 1, "south", "부장실", "部長室", "부장실", "admin",
                  X7 + HP, Y_S2 + HE, X8 - HI, Y_M - HI, "wood", "미송 마루",
                  "대한의원 의육부(교육부) 부장·교장의 집무실이다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(部長室)",
                  furniture=[
                      {"kind": "rug", "x": r3((X7 + X8) * 0.5), "y": r3((Y_S2 + Y_M) * 0.5), "w": 3.10, "d": 3.00},
                      {"kind": "rolltop_desk", "x": r3(X8 - 1.15), "y": r3((Y_S2 + Y_M) * 0.5 - 0.65), "w": 1.55, "d": 0.85},
                      {"kind": "draped_table", "x": r3((X7 + X8) * 0.5 - 0.55), "y": r3((Y_S2 + Y_M) * 0.5 + 0.65), "w": 1.40, "d": 0.90},
                  ]),
        # 동측 날개
        make_room("s1_store_e", 1, "south", "잡고", "雜庫", "잡고", "support",
                  X8 + HE, Y_S1 + HE, X9 - HI, Y_ST - HP, "wood", "미송 마루",
                  "동측 계단 남쪽에 둔 소규모 수납 창고다.",
                  "국가기록원 nak_0000021689·21694(雜庫)",
                  furniture=[{"kind": "cabinet", "x": r3((X8 + X9) * 0.5 + 0.8), "y": r3((Y_S1 + Y_ST) * 0.5 - 0.25), "w": 1.35, "d": 0.48}]),
        make_room("s1_stair_e", 1, "core", "계단실", "", "계단실", "circulation",
                  X8 + HI, Y_ST + HP, X9 - HI, Y_C2, "wood", "목조 계단",
                  "1층과 2층 강당·교실을 잇는 동측 목조 계단실이다.",
                  "국가기록원 nak_0000021689·21692(縱斷面)",
                  label_pos=[(X8 + X9) * 0.5, 0.2]),
        make_room("s1_class_e", 1, "south", "교실", "敎室", "교실", "edu",
                  X9 + HI, Y_S1 + HE, X10 - HE, Y_C2 - HI, "wood", "미송 마루",
                  "1층 동측 교실(30×24척, 약 20평)이다. 1913년 간행 부속의학강습소 교실 도판의 4열 장의자·교단·표본장과 원도 nak_0000022734의 상하개폐 흑판을 반영했다.",
                  "국가기록원 nak_0000021689·21694(敎室) · 22734(上卸黑板) · 1913년 도판",
                  photo_ref="1913년 간행 『조선총독부의원 부속의학강습소 교실』 도판",
                  furniture=classroom_furniture((X9 + X10) * 0.5, (Y_S1 + Y_C2) * 0.5, "east")),
        # 동익
        make_room("s1_prep_e", 1, "north", "준비실", "準備室", "준비실", "edu",
                  X10 + HE, Y_W + HI, X11 - HE, Y_N2 - HE, "wood", "미송 마루",
                  "동측 돌출익 북쪽 준비실이다. 기계실·복도와 문으로 이어지며 실험·수업 준비 공간이다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(準備室) · 21692(징두리판벽)",
                  furniture=prep_room_furniture((X10 + X11) * 0.5, (Y_W + Y_N2) * 0.5)),
        make_room("s1_inst_e", 1, "south", "기계실", "器械室", "기계실", "edu",
                  X10 + HE, Y_S2 + HE, X11 - HE, Y_W - HI, "wood", "미송 마루",
                  "동측 돌출익 남쪽 기계실이다. 의학 교육용 기구·표본을 보관하고 동측 교실과 준비실로 연결된다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(器械室) · 21692(징두리판벽)",
                  furniture=instrument_room_furniture((X10 + X11) * 0.5, (Y_S2 + Y_W) * 0.5, "east")),
    ]

    validate_floor_rooms(1, rooms)
    stairs = [
        {"side": "west", "mode": "med_lower1f", "x0": r3(X2 + HI), "x1": r3(X3 - HI), "y0": r3(Y_ST + HP), "y1": r3(Y_C2), "z0": 0.73, "z1": 3.25},
        {"side": "east", "mode": "med_lower1f", "x0": r3(X8 + HI), "x1": r3(X9 - HI), "y0": r3(Y_ST + HP), "y1": r3(Y_C2), "z0": 0.73, "z1": 3.25},
    ]

    return {
        "floor": 1,
        "label": "1층 (교실·기계실·행정)",
        "floorZ": 0.73,
        "cutHeight": 2.85,
        "walls": walls,
        "rooms": rooms,
        "stairs": stairs,
        "columns": [],
    }


def build_floor2():
    """2층(階上平面): 1909년 nak_0000021689.jpg · 21694.jpg 원도 기준 10개 실 구획(중앙 대형 강당·교실 2·기계실 2·준비실 2·복도·계단 2)."""
    walls = [
        # 1) 서익·동익 외벽 (X0·X11)
        make_wall(X0, Y_S2, X0, Y_N2, TE, "exterior",
                  [win(1.55, 1.35, 1.06, 2.62), win(4.15, 1.35, 1.06, 2.62), win(6.75, 1.35, 1.06, 2.62), win(9.55, 1.25, 1.06, 2.62), win(11.20, 1.25, 1.06, 2.62)],
                  "W", start_pad=HE, end_pad=HE, ext_faces="WSN"),
        make_wall(X11, Y_S2, X11, Y_N2, TE, "exterior",
                  [win(1.55, 1.35, 1.06, 2.62), win(4.15, 1.35, 1.06, 2.62), win(6.75, 1.35, 1.06, 2.62), win(9.55, 1.25, 1.06, 2.62), win(11.20, 1.25, 1.06, 2.62)],
                  "E", start_pad=HE, end_pad=HE, ext_faces="ESN"),

        # 2) 서익·동익 남외벽 (Y_S2)
        make_wall(X0, Y_S2, X1, Y_S2, TE, "exterior",
                  [win(2.00, 1.90, 1.06, 2.62), win(5.05, 1.90, 1.06, 2.62)],
                  "S", start_pad=-HE, end_pad=-HE, ext_faces="S"),
        make_wall(X10, Y_S2, X11, Y_S2, TE, "exterior",
                  [win(2.00, 1.90, 1.06, 2.62), win(5.05, 1.90, 1.06, 2.62)],
                  "S", start_pad=-HE, end_pad=-HE, ext_faces="S"),

        # 3) 서익·동익 경계벽 (X1·X10)
        make_wall(X1, Y_S2, X1, Y_S1, TE, "exterior", [], "E", start_pad=HE, end_pad=-HE, ext_faces="ES"),
        make_wall(X1, Y_S1, X1, Y_N1, TE, "interior",
                  [door(0.95, 1.10), door(8.00, 1.35)],
                  start_pad=HE, end_pad=HE),
        make_wall(X1, Y_N1, X1, Y_N2, TE, "exterior", [], "E", start_pad=-HE, end_pad=HE, ext_faces="EN"),

        make_wall(X10, Y_S2, X10, Y_S1, TE, "exterior", [], "W", start_pad=HE, end_pad=-HE, ext_faces="WS"),
        make_wall(X10, Y_S1, X10, Y_N1, TE, "interior",
                  [door(0.95, 1.10), door(8.00, 1.35)],
                  start_pad=HE, end_pad=HE),
        make_wall(X10, Y_N1, X10, Y_N2, TE, "exterior", [], "W", start_pad=-HE, end_pad=HE, ext_faces="WN"),

        # 4) 서익·동익 북외벽 (Y_N2)
        make_wall(X0, Y_N2, X1, Y_N2, TE, "exterior",
                  [win(1.45, 1.15, 1.06, 2.62), win(3.52, 1.15, 1.06, 2.62), win(5.58, 1.15, 1.06, 2.62)],
                  "N", start_pad=-HE, end_pad=-HE, ext_faces="N"),
        make_wall(X10, Y_N2, X11, Y_N2, TE, "exterior",
                  [win(1.45, 1.15, 1.06, 2.62), win(3.52, 1.15, 1.06, 2.62), win(5.58, 1.15, 1.06, 2.62)],
                  "N", start_pad=-HE, end_pad=-HE, ext_faces="N"),

        # 5) 좌우 교실·계단 남외벽 (Y_S1)
        make_wall(X1, Y_S1, X3, Y_S1, TE, "exterior",
                  [win(1.25, 1.40, 1.06, 2.62), win(3.50, 1.40, 1.06, 2.62), win(5.75, 1.40, 1.06, 2.62), win(8.00, 1.40, 1.06, 2.62), win(11.05, 1.40, 1.06, 2.62)],
                  "S", start_pad=-HE, end_pad=-HE, ext_faces="S"),
        make_wall(X8, Y_S1, X10, Y_S1, TE, "exterior",
                  [win(1.90, 1.40, 1.06, 2.62), win(4.95, 1.40, 1.06, 2.62), win(7.20, 1.40, 1.06, 2.62), win(9.45, 1.40, 1.06, 2.62), win(11.70, 1.40, 1.06, 2.62)],
                  "S", start_pad=-HE, end_pad=-HE, ext_faces="S"),

        # 6) 중앙 강당 서·동 돌출 외벽(X3·X8) 및 강당 남외벽(Y_S2, 중앙 3연창 + 좌우 3창씩)
        make_wall(X3, Y_S2, X3, Y_S1, TE, "exterior", [], "W", start_pad=HE, end_pad=HE, ext_faces="WS"),
        make_wall(X8, Y_S2, X8, Y_S1, TE, "exterior", [], "E", start_pad=HE, end_pad=HE, ext_faces="ES"),
        make_wall(X3, Y_S2, X8, Y_S2, TE, "exterior",
                  [
                      win(1.55, 1.35, 1.06, 2.62), win(3.95, 1.35, 1.06, 2.62), win(6.30, 1.25, 1.06, 2.62),
                      win(9.425, 2.80, 1.06, 2.62),  # 2층 중앙 장식 3연창 (nak_0000023243.jpg)
                      win(12.55, 1.25, 1.06, 2.62), win(14.90, 1.35, 1.06, 2.62), win(17.30, 1.35, 1.06, 2.62),
                  ],
                  "S", start_pad=-HE, end_pad=-HE, ext_faces="S"),

        # 7) 2층 북측 통복도 외벽 (Y_N1, X1..X10: 21693 배면도 연속 횡창 반영)
        make_wall(X1, Y_N1, X10, Y_N1, TE, "exterior",
                  [win(2.4 + i * 2.50, 2.10, 1.15, 2.55) for i in range(17)],
                  "N", start_pad=-HE, end_pad=-HE, ext_faces="N"),

        # ── 2층 내벽 ──
        # 8) 양익 준비실/기계실 경계벽 (Y_W)
        make_wall(X0, Y_W, X1, Y_W, TI, "interior", [door(3.52, 1.35)], start_pad=-HE, end_pad=-HE),
        make_wall(X10, Y_W, X11, Y_W, TI, "interior", [door(3.52, 1.35)], start_pad=-HE, end_pad=-HE),

        # 9) 좌우 교실 북벽 (Y_C2) 및 중앙 강당 북벽 (Y_C2, X3..X8: 양측 쌍여닫이문 2곳)
        make_wall(X1, Y_C2, X2, Y_C2, TI, "interior", [door(1.50, 1.35), door(7.50, 1.35)], start_pad=-HE, end_pad=-HI),
        make_wall(X3, Y_C2, X8, Y_C2, TI, "interior", [door(2.50, 1.55), door(16.35, 1.55)], start_pad=-HI, end_pad=-HI),
        make_wall(X9, Y_C2, X10, Y_C2, TI, "interior", [door(1.65, 1.35), door(7.65, 1.35)], start_pad=-HI, end_pad=-HE),

        # 10) 교실/계단 경계벽(X2·X9) 및 계단/강당 경계벽(X3·X8, Y_S1..Y_C2)
        make_wall(X2, Y_S1, X2, Y_C2, TI, "interior", [], start_pad=-HE, end_pad=HI),
        make_wall(X3, Y_S1, X3, Y_C2, TI, "interior", [], start_pad=-HE, end_pad=HI),
        make_wall(X8, Y_S1, X8, Y_C2, TI, "interior", [], start_pad=-HE, end_pad=HI),
        make_wall(X9, Y_S1, X9, Y_C2, TI, "interior", [], start_pad=-HE, end_pad=HI),
    ]
    validate_floor_walls(2, walls)

    # 2층 중앙 강당 집기: 원도 nak_0000021689·21692·22734의 서벽 강단(講壇)·어진영안치소(御眞影安置所) + 청중 좌석 열
    auditorium_furn = [
        {"kind": "dais", "x": r3(X3 + 1.05), "y": -1.45, "w": 1.65, "d": 4.20},
        {"kind": "shrine", "x": r3(X3 + 0.26), "y": -1.45, "w": 0.28, "d": 1.45},
        {"kind": "lectern", "x": r3(X3 + 1.38), "y": -1.45, "w": 0.72, "d": 1.30},
    ]
    for col in range(7):
        bx = X3 + 3.45 + col * 1.95
        for row in range(2):
            by = -3.45 + row * 3.95
            auditorium_furn.append({"kind": "school_bench", "x": r3(bx), "y": r3(by), "w": 0.80, "d": 3.05})

    rooms = [
        # 서익
        make_room("s2_prep_w", 2, "north", "준비실", "準備室", "준비실", "edu",
                  X0 + HE, Y_W + HI, X1 - HE, Y_N2 - HE, "wood", "미송 마루",
                  "2층 서측 돌출익 북쪽 준비실이다. 2층 기계실·통복도와 연결된다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(準備室)",
                  furniture=prep_room_furniture((X0 + X1) * 0.5, (Y_W + Y_N2) * 0.5)),
        make_room("s2_inst_w", 2, "south", "기계실", "器械室", "기계실", "edu",
                  X0 + HE, Y_S2 + HE, X1 - HE, Y_W - HI, "wood", "미송 마루",
                  "2층 서측 돌출익 남쪽 기계실이다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(器械室)",
                  furniture=instrument_room_furniture((X0 + X1) * 0.5, (Y_S2 + Y_W) * 0.5, "west")),
        # 서측 교실·계단
        make_room("s2_class_w", 2, "south", "교실", "敎室", "교실", "edu",
                  X1 + HE, Y_S1 + HE, X2 - HI, Y_C2 - HI, "wood", "미송 마루",
                  "2층 서측 교실(30×24척, 약 20평)이다. 1913년 부속의학강습소 교실 도판의 4열 장의자·교단·표본장과 원도 상하개폐 흑판을 반영했다.",
                  "국가기록원 nak_0000021689·21694(敎室) · 22734(上卸黑板) · 1913년 도판",
                  photo_ref="1913년 간행 『조선총독부의원 부속의학강습소 교실』 도판",
                  furniture=classroom_furniture((X1 + X2) * 0.5, (Y_S1 + Y_C2) * 0.5, "west")),
        make_room("s2_stair_w", 2, "core", "계단실", "", "계단실", "circulation",
                  X2 + HI, Y_S1 + HE, X3 - HI, Y_C2, "wood", "목조 계단",
                  "2층 서측 계단실이다. 북측 통복도로 올라 강당과 서측 교실로 이어진다.",
                  "국가기록원 nak_0000021689·21692(縱斷面)",
                  label_pos=[(X2 + X3) * 0.5, -0.8]),
        # 중앙 대형 강당
        make_room("s2_auditorium", 2, "south", "강당", "講堂", "강당", "edu",
                  X3 + HI, Y_S2 + HE, X8 - HI, Y_C2 - HI, "wood", "미송 마루",
                  "2층 중앙 전체를 차지하는 대형 강당(63×30척, 약 52평)이다. 원도 nak_0000021689·21692·22734에 따라 서벽 안쪽 계단식 강단과 벽면 어진영안치소(御眞影安置所), 3.5척 목조 징두리판벽을 반영했다.",
                  "국가기록원 nak_0000021689·21694(講堂·御眞影安置所) · 21692(中央斷面) · 22734(御眞影奉安置所詳細圖)",
                  furniture=auditorium_furn),
        # 동측 계단·교실
        make_room("s2_stair_e", 2, "core", "계단실", "", "계단실", "circulation",
                  X8 + HI, Y_S1 + HE, X9 - HI, Y_C2, "wood", "목조 계단",
                  "2층 동측 계단실이다. 북측 통복도로 올라 강당과 동측 교실로 이어진다.",
                  "국가기록원 nak_0000021689·21692(縱斷面)",
                  label_pos=[(X8 + X9) * 0.5, -0.8]),
        make_room("s2_class_e", 2, "south", "교실", "敎室", "교실", "edu",
                  X9 + HI, Y_S1 + HE, X10 - HE, Y_C2 - HI, "wood", "미송 마루",
                  "2층 동측 교실(30×24척, 약 20평)이다. 1913년 부속의학강습소 교실 도판의 4열 장의자·교단·표본장과 원도 상하개폐 흑판을 반영했다.",
                  "국가기록원 nak_0000021689·21694(敎室) · 22734(上卸黑板) · 1913년 도판",
                  photo_ref="1913년 간행 『조선총독부의원 부속의학강습소 교실』 도판",
                  furniture=classroom_furniture((X9 + X10) * 0.5, (Y_S1 + Y_C2) * 0.5, "east")),
        # 동익
        make_room("s2_prep_e", 2, "north", "준비실", "準備室", "준비실", "edu",
                  X10 + HE, Y_W + HI, X11 - HE, Y_N2 - HE, "wood", "미송 마루",
                  "2층 동측 돌출익 북쪽 준비실이다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(準備室)",
                  furniture=prep_room_furniture((X10 + X11) * 0.5, (Y_W + Y_N2) * 0.5)),
        make_room("s2_inst_e", 2, "south", "기계실", "器械室", "기계실", "edu",
                  X10 + HE, Y_S2 + HE, X11 - HE, Y_W - HI, "wood", "미송 마루",
                  "2층 동측 돌출익 남쪽 기계실이다(실내 사진이 없어 기능 배치로 표시했다).",
                  "국가기록원 nak_0000021689·21694(器械室)",
                  furniture=instrument_room_furniture((X10 + X11) * 0.5, (Y_S2 + Y_W) * 0.5, "east")),
        # 북측 통복도
        make_room("s2_corridor", 2, "north", "복도", "", "복도", "circulation",
                  X1 + HE, Y_C2 + HI, X10 - HE, Y_N1 - HE, "wood", "미송 마루",
                  "양쪽 끝 준비실에서 교실·계단·중앙 강당을 하나로 잇는 2층 북측 통복도(길이 147척, 폭 6척)다. 배면도(21693)의 연속 횡창을 반영했다.",
                  "국가기록원 nak_0000021689·21694 · 21693(背面圖)",
                  label_pos=[0.0, 3.88]),
    ]

    validate_floor_rooms(2, rooms)
    stairs2 = [
        {"side": "west", "mode": "med_upper2f", "x0": r3(X2 + HI), "x1": r3(X3 - HI), "y0": r3(Y_S1 + HE), "y1": r3(Y_C2), "z0": 3.10, "z1": 5.18},
        {"side": "east", "mode": "med_upper2f", "x0": r3(X8 + HI), "x1": r3(X9 - HI), "y0": r3(Y_S1 + HE), "y1": r3(Y_C2), "z0": 3.10, "z1": 5.18},
    ]

    return {
        "floor": 2,
        "label": "2층 (강당·교실·기계실)",
        "floorZ": 5.18,
        "cutHeight": 2.75,
        "walls": walls,
        "rooms": rooms,
        "stairs": stairs2,
        "columns": [],
    }


def main():
    payload = {
        "version": "1.0.0",
        "era": 1,
        "eras": [1, 2],
        "maxYear": 1922,
        "buildingId": "charity_ward_sw_1916",
        "exteriorStyle": "white_plaster",
        "porchStyle": "med_school",
        "clip2FY": 5.15,
        "plinthTopZ": 0.68,
        "plinthBottomZ": -2.30,
        "hideLabels": ["charity_ward_sw_1916", "charity_ward_corridor"],
        "title": "대한의원 부속의학교 1·2층 내부 (1909)",
        "subtitle": "국가기록원 21689·21691~21694·22734·23243 원도 · 1913년 교실 도판",
        "transform": {
            "originX": -123.89,
            "originZ": 79.81,
            "offsetY": 0.50,
            "groundYDefault": 43.09,
            "rotationY": 0.2806,
            "note": "viewer/assets/models/manifest.json charity_ward_sw_1916(daehan_med_school_1909.glb) 배치 좌표·회전각과 동일",
        },
        "camera": {
            "isoLocalOffset": [16.0, 34.0, 44.0],
            "isoLocalTarget": [-4.0, 2.2, 0.0],
            "planLocalOffset": [-4.0, 74.0, 8.0],
            "planLocalTarget": [-6.0, 2.0, 0.0],
        },
        "floorTabLabels": {
            "1f": "1층 (교실·행정)",
            "2f": "2층 (강당·교실)",
            "split": "1·2층 분해",
        },
        "footprint": {
            "sections": [
                [r3(X_W_OUT), r3(X_W_IN), r3(Y_S2_OUT), r3(Y_N2_OUT)],
                [r3(X_W_IN), r3(X_C_W), r3(Y_S1_OUT), r3(Y_N1_OUT)],
                [r3(X_C_W), r3(X_C_E), r3(Y_S2_OUT), r3(Y_N1_OUT)],
                [r3(X_C_E), r3(X_E_IN), r3(Y_S1_OUT), r3(Y_N1_OUT)],
                [r3(X_E_IN), r3(X_E_OUT), r3(Y_S2_OUT), r3(Y_N2_OUT)],
            ],
            "porch": [r3(-7.0 * CHEOK), r3(+7.0 * CHEOK), r3(-28.5 * CHEOK), r3(Y_S2_OUT)],
            "rearSteps": [r3(-6.0 * CHEOK), r3(+6.0 * CHEOK), r3(Y_N1_OUT), r3(Y_N1_OUT + 1.35)],
        },
        "categories": {
            "edu": {"label": "교실·강당·기계·준비실", "color": "#5ea698"},
            "admin": {"label": "부장·응접·사무·편집·학생감·수부", "color": "#d69e4a"},
            "support": {"label": "학생공실·잡고", "color": "#9a82b5"},
            "circulation": {"label": "현관·복도·계단", "color": "#8aa0b8"},
        },
        "floors": [build_floor1(), build_floor2()],
        "notes": [
            "1909년 신축 대한의원 부속의학교(1910~1916 조선총독부의원 부속의학강습소) 원도 평면도(nak_0000021689·21694)의 정면 195척(59.09m)×깊이 42척(12.73m) 목조 2층 배치를 그대로 옮겼다.",
            "모든 실명은 1909년 원도 한자 표기(準備室·器械室·敎室·雜庫·編輯室·學生監室·學生控室·玄關·受付·事務室·應接室·部長室·講堂·御眞影安置所)를 그대로 따랐고, 복도·계단실처럼 원도에 글자가 없는 칸은 한자를 비웠다.",
            "1·2층 전 실 하부에는 축조·단면도(21692)와 현관상세도(23243)의 3.5척(1,060mm) 세로 목조 징두리판벽과 상부 회벽을 적용했다.",
            "1·2층 교실 4실은 1913년 간행 부속의학강습소 교실 도판의 4열 장의자·교단·표본장과 원도 22734의 상하개폐 흑판을 반영했고, 2층 강당은 원도 21689·21692·22734의 서벽 강단과 어진영안치소를 반영했다.",
            "기계실·준비실·부장실·응접실·사무실·편집실·학생감실·학생공실·잡고는 실내 사진이 남아 있지 않아 도면 용도에 따른 기능 배치로 구분했다.",
            "2층 절개 보기에서는 기존 외관 모델(daehan_med_school_1909.glb)의 1층(+5.15m 이하)과 정면 포치를 그대로 남겨 외관과 2층 절개 사이 재질 차이를 없앴다.",
        ],
        "sources": [
            "국가기록원 소장 1909년 「大韓醫院醫學校建物平面圖 / 3」(nak_0000021689) · 「大韓醫院醫學校平面圖」(nak_0000021694)",
            "국가기록원 소장 1909년 정면도(21691) · 축조및각단면도(21692) · 배면및측면도(21693) · 현관상세도(23243)",
            "국가기록원 소장 1910년 「大韓醫院醫學校御眞影奉安置所及受付口詳細圖」(nak_0000022734)",
            "1913년 간행 도판 「朝鮮總督府醫院附屬醫學講習所敎室」(jp_media_plate_ggc_hosp_interior_1913.jpg)",
        ],
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    f1, f2 = payload["floors"]
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size:,} bytes)")
    print(f"  1F: {len(f1['rooms'])} rooms, {len(f1['walls'])} walls, {len(f1['stairs'])} stairs")
    print(f"  2F: {len(f2['rooms'])} rooms, {len(f2['walls'])} walls")


if __name__ == "__main__":
    main()
