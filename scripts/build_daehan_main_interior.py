#!/usr/bin/env python3
"""1기(1908) 대한의원 본관 1·2층 내부 절개 배치도 데이터 생성기.

원자료 근거 (1차 도면·사진·보고서 직접 판독):
  1) 국가기록원 소장 1906~1908년 대한의원 본관 설계도 원본 (구글 드라이브 02_도면/):
     - nak_0000037752.jpg (제36호 「大韓醫院平面圖 縮尺百分一 下階」 본36)
     - nak_0000037751.jpg (제35호 「大韓醫院平面圖 縮尺百分一 上階」 본35)
     - nak_0000037988.jpg (「大韓醫院本館平面圖 上階·下階」)
     - nak_0000037121.jpg (제11호 본관 포치 상세도 본11 — 마름모 바닥·18×15척)
     - nak_0000037128.jpg (제30호 「大韓醫院受付及下足物入口詳細圖」 본30)
     - nak_0000040431.jpg (제28호 「大韓醫院會計口詳細圖」 본28 — 3연 회계 창구)
     - nak_0000039812.jpg (제33호 「大韓醫院本館藥渡口詳細圖」 본33 — 3연 투약 창구)
     - nak_0000040298.jpg (제29호 「大韓醫院本館階段詳細圖」 본29 — 계단·하부 출입문)
  2) 문화재청 《대한의원본관 실측조사보고서》(2002, report3.pdf):
     - A-007 1층 평면도, A-008 2층 평면도, A-022 횡단면도, 그림 7.1 중심선 치수
     - 133~136쪽 6.3절(회반죽 30mm 상벽, 2층 응접실·원장실 1,500mm / 기타 2층 실 840mm 목조 징두리판벽)
     - 184~186쪽 사진 7.1~7.13 · 212쪽 교실(1908년 『대한의원 개원식 기념사진첩』 실내 사진 14장)
     - 189~195쪽 8장 변경부분 및 보수내용(표 8.1)
  3) 이규철(2016), 「대한의원 본관의 건축 과정과 건축 계획적 특성」, 『의사학』 25(1)
  4) 탁지부 건축소(1909), 『建築所事業槪要 第一次』 45~47쪽 (바닥 재료: 미송·시멘트·대리석)

좌표계:
  - build_daehan_main.py 의 로컬 평면 좌표(mm 실측 기준)와 동일:
    +X = 동, -X = 서 (①=-22.551 .. ⑧=+22.551, 중심선 총폭 45.102m)
    +Y = 북(후면), -Y = 남(정면) (A=-7.265, B=-5.465, C=-0.050, D=+2.650, E=+7.265, 총깊이 14.530m)
    +Z = 높이 (GL=0.0, 1층 바닥 +0.816m, 2층 바닥 +6.100m, 천장/처마 +10.668m)
  - Three.js 월드 변환: group.position = (0.90, groundY, -4.65), rotation.y = +0.0079 rad
    로컬 (x, y, z) -> Three.js (x, z, -y)
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "viewer" / "data" / "daehan_main_interior_1908.json"

# 실측 중심선 축 (mm -> m, 원점=건물 기하 중심)
X_AX = {
    "1": -22.551,
    "2": -15.215,
    "3": -6.000,
    "4": -2.755,
    "5": 2.755,
    "6": 6.000,
    "7": 15.215,
    "8": 22.551,
}
Y_AX = {
    "A": -7.265,  # 양단부(수술실·시험실 / 원장실·고문실) 남측 외벽 중심
    "B": -5.465,  # 좌우 날개부(외과·안과·내과·이비인후과 / 교실·식당) 남측 외벽 중심
    "S": -6.380,  # 계단실·휴대품치장·수부 남측 돌출 외벽 중심
    "P": -6.800,  # 중앙 현관·응접실 남측 외벽 중심
    "C": -0.050,  # 중앙 복도 남측 내벽 중심
    "D": 2.650,   # 중앙 복도 북측 내벽 중심
    "E": 7.265,   # 북측 후면 외벽 중심
}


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
    in_style=None,
    in_style_neg=None,
):
    """벽체 세그먼트.
    in_style / in_style_neg: 실내 벽면 마감 코드
      - clinic1f: 1층 하부 목조 걸레받이·판벽 + 상부 회반죽(사진 7.1~7.5·7.8)
      - surgery1f: 1층 수술실 하부 위생 마감(1.5m) + 상부 회반죽(사진 7.6)
      - wainscot840: 2층 840mm 목조 징두리판벽 + 상부 회반죽(report3 134쪽·사진 7.13·212쪽 교실)
      - wainscot1500: 2층 1,500mm 목조 징두리판벽 + 상부 회반죽(사진 6.11·사진 7.12 원장실·고문실)
      - reception1500: 2층 1,500mm 목조 징두리판벽 + 상부 무늬 벽지(사진 7.11 응접실)
    동서 벽: in_style = 북면(+Y/-Z_three), in_style_neg = 남면(-Y/+Z_three)
    남북 벽: in_style = 동면(+X), in_style_neg = 서면(-X)
    """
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
    """벽체 중심선 + startPad/endPad + 두께로 실제 2D 점유 사각형 [bx0, by0, bx1, by1] 계산."""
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
    """모든 벽체 쌍의 평면 겹침과 개구부 범위 이탈을 자동 검증한다."""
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
    role_1908,
    room_2002,
    basis,
    furniture=None,
    label_pos=None,
    extra_rects=None,
    photo_ref=None,
):
    area = abs((x1 - x0) * (y1 - y0))
    if extra_rects:
        for rx0, ry0, rx1, ry1 in extra_rects:
            area += abs((rx1 - rx0) * (ry1 - ry0))
    lx = label_pos[0] if label_pos else (x0 + x1) * 0.5
    ly = label_pos[1] if label_pos else (y0 + y1) * 0.5
    rec = {
        "id": rid,
        "floor": floor,
        "zone": zone,
        "nameKo": name_ko,
        "nameHanja": name_hanja,
        "shortLabel": short_label,
        "category": category,
        "rect": [r3(x0), r3(y0), r3(x1), r3(y1)],
        "extraRects": [[r3(a), r3(b), r3(c), r3(d)] for (a, b, c, d) in (extra_rects or [])],
        "labelPos": [r3(lx), r3(ly)],
        "areaM2": round(area, 1),
        "finish": finish,
        "finishKo": finish_ko,
        "role1908": role_1908,
        "room2002": room_2002,
        "basis": basis,
        "furniture": furniture or [],
    }
    if photo_ref:
        rec["photoRef"] = photo_ref
    return rec


def build_floor1():
    """1층(下階, GL +0.816m, 절개 상단 +3.55m) 벽체·실·계단·기둥."""
    ext_t = 0.64      # 1층 외벽 3.0B 벽돌 실측 두께
    he = ext_t * 0.5  # 0.32m
    int_t = 0.38      # 1층 주요 내력 조적벽
    hi = int_t * 0.5  # 0.19m
    core_t = 0.48     # 중앙 시계탑 하부 조적벽
    part_t = 0.18     # 1층 경량 목조 간막이벽(원도 확인)
    hp = part_t * 0.5 # 0.09m

    walls = [
        # 1. 서단부 남벽 (수술실 남측 대형 창 3개, A선; 내부면은 수술실 위생 하벽 surgery1f)
        make_wall(X_AX["1"], Y_AX["A"], X_AX["2"], Y_AX["A"], ext_t, "exterior", [
            {"d0": 0.95, "d1": 2.35, "type": "window", "sill": 0.85, "head": 2.32},
            {"d0": 2.95, "d1": 4.38, "type": "window", "sill": 0.85, "head": 2.32},
            {"d0": 4.98, "d1": 6.38, "type": "window", "sill": 0.85, "head": 2.32},
        ], "S", -he, -he, "S", in_style="surgery1f"),
        # 2. 서단부 동쪽 단차벽 (A -> B; 서쪽 내부면은 수술실 surgery1f)
        make_wall(X_AX["2"], Y_AX["A"], X_AX["2"], Y_AX["B"], ext_t, "exterior", None, "E", he, he, "ES", in_style_neg="surgery1f"),
        # 3. 서측 날개 남벽 (외과 창 2 + 안과 창 2, B선)
        make_wall(X_AX["2"], Y_AX["B"], X_AX["3"], Y_AX["B"], ext_t, "exterior", [
            {"d0": 0.85, "d1": 2.00, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 2.75, "d1": 3.90, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 5.30, "d1": 6.45, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 7.20, "d1": 8.35, "type": "window", "sill": 0.95, "head": 2.32},
        ], "S", -he, -he, "S", in_style="clinic1f"),
        # 4. 서측 계단실·휴대품치장 돌출부 (쌍창, 본36·37988·A-007)
        make_wall(X_AX["3"], Y_AX["B"], X_AX["3"], Y_AX["S"], ext_t, "exterior", None, "W", he, he, "WS", in_style="clinic1f"),
        make_wall(X_AX["3"], Y_AX["S"], X_AX["4"], Y_AX["S"], ext_t, "exterior", [
            {"d0": 0.85, "d1": 1.38, "type": "window", "sill": 0.98, "head": 2.30},
            {"d0": 1.86, "d1": 2.39, "type": "window", "sill": 0.98, "head": 2.30},
        ], "S", -he, -he, "S", in_style="clinic1f"),
        make_wall(X_AX["4"], Y_AX["S"], X_AX["4"], Y_AX["P"], ext_t, "exterior", None, "W", he, he, "WS", in_style="clinic1f"),
        # 5. 중앙 현관 남벽 (주 출입구)
        make_wall(X_AX["4"], Y_AX["P"], X_AX["5"], Y_AX["P"], ext_t, "exterior", [
            {"d0": 1.45, "d1": 4.06, "type": "door", "sill": 0.0, "head": 2.734},
        ], "S", -he, -he, "S", in_style="clinic1f"),
        # 6. 동측 계단실·수부(受付) 돌출부 (쌍창)
        make_wall(X_AX["5"], Y_AX["P"], X_AX["5"], Y_AX["S"], ext_t, "exterior", None, "E", he, he, "ES", in_style_neg="clinic1f"),
        make_wall(X_AX["5"], Y_AX["S"], X_AX["6"], Y_AX["S"], ext_t, "exterior", [
            {"d0": 0.85, "d1": 1.38, "type": "window", "sill": 0.98, "head": 2.30},
            {"d0": 1.86, "d1": 2.39, "type": "window", "sill": 0.98, "head": 2.30},
        ], "S", -he, -he, "S", in_style="clinic1f"),
        make_wall(X_AX["6"], Y_AX["S"], X_AX["6"], Y_AX["B"], ext_t, "exterior", None, "E", he, he, "ES", in_style_neg="clinic1f"),
        # 7. 동측 날개 남벽 (내과 창 2 + 이비인후과 창 2, B선)
        make_wall(X_AX["6"], Y_AX["B"], X_AX["7"], Y_AX["B"], ext_t, "exterior", [
            {"d0": 0.85, "d1": 2.00, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 2.75, "d1": 3.90, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 5.30, "d1": 6.45, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 7.20, "d1": 8.35, "type": "window", "sill": 0.95, "head": 2.32},
        ], "S", -he, -he, "S", in_style="clinic1f"),
        # 8. 동단부 서쪽 단차벽 (B -> A)
        make_wall(X_AX["7"], Y_AX["B"], X_AX["7"], Y_AX["A"], ext_t, "exterior", None, "W", he, he, "WS", in_style="clinic1f"),
        # 9. 동단부 남벽 (시험실 남측 대형 창 3개, A선)
        make_wall(X_AX["7"], Y_AX["A"], X_AX["8"], Y_AX["A"], ext_t, "exterior", [
            {"d0": 0.95, "d1": 2.35, "type": "window", "sill": 0.85, "head": 2.32},
            {"d0": 2.95, "d1": 4.38, "type": "window", "sill": 0.85, "head": 2.32},
            {"d0": 4.98, "d1": 6.38, "type": "window", "sill": 0.85, "head": 2.32},
        ], "S", -he, -he, "S", in_style="clinic1f"),
        # 10. 서측 외벽 (①선: 수술실·준비실 구간은 surgery1f, 북측 부인과·복도는 clinic1f — 2구간 분리)
        make_wall(X_AX["1"], Y_AX["A"], X_AX["1"], Y_AX["C"], ext_t, "exterior", [
            {"d0": 1.05, "d1": 2.35, "type": "window", "sill": 0.85, "head": 2.32},  # 수술실 서창1
            {"d0": 2.95, "d1": 4.15, "type": "window", "sill": 0.85, "head": 2.32},  # 수술실 서창2
            {"d0": 5.10, "d1": 6.20, "type": "window", "sill": 0.95, "head": 2.32},  # 준비실 서창
        ], "W", he, 0.0, "WS", in_style="surgery1f"),
        make_wall(X_AX["1"], Y_AX["C"], X_AX["1"], Y_AX["E"], ext_t, "exterior", [
            {"d0": 0.435, "d1": 2.265, "type": "door", "sill": 0.0, "head": 2.734},  # 서측 부출입구(경사로 연결)
            {"d0": 3.935, "d1": 5.385, "type": "window", "sill": 0.90, "head": 2.32},# 부인과 서측 채광창
        ], "W", 0.0, he, "WN", in_style="clinic1f"),
        # 11. 동측 외벽 (⑧선)
        make_wall(X_AX["8"], Y_AX["A"], X_AX["8"], Y_AX["E"], ext_t, "exterior", [
            {"d0": 1.05, "d1": 2.35, "type": "window", "sill": 0.85, "head": 2.32},  # 시험실 동창1
            {"d0": 3.05, "d1": 4.35, "type": "window", "sill": 0.85, "head": 2.32},  # 시험실 동창2
            {"d0": 5.05, "d1": 6.25, "type": "window", "sill": 0.85, "head": 2.32},  # 시험실 동창3
            {"d0": 7.65, "d1": 9.48, "type": "door", "sill": 0.0, "head": 2.734},    # 동측 부출입구(경사로 연결)
            {"d0": 11.20, "d1": 12.50, "type": "window", "sill": 0.95, "head": 2.32},# 부인공소 동창
        ], "E", he, he, "ESN", in_style_neg="clinic1f"),
        # 12. 북측 후면 외벽 (E선 — 본36·37988·본33 藥渡口詳細圖 기준)
        make_wall(-22.551, Y_AX["E"], -12.300, Y_AX["E"], ext_t, "exterior", [
            {"d0": 1.10, "d1": 2.25, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 3.25, "d1": 4.40, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 6.25, "d1": 7.40, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 8.30, "d1": 9.45, "type": "window", "sill": 0.95, "head": 2.32},
        ], "N", -he, hi, "NE", in_style_neg="clinic1f"),
        make_wall(-9.650, Y_AX["E"], -2.755, Y_AX["E"], ext_t, "exterior", [
            {"d0": 1.10, "d1": 2.30, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 4.45, "d1": 5.65, "type": "window", "sill": 0.95, "head": 2.32},
        ], "N", hi, 0.0, "NW", in_style_neg="clinic1f"),
        # 12c. 약취공소 북벽 (본33 大韓醫院本館藥渡口詳細圖 — 좌·우 창구 + 중앙 대형 약도구 3연)
        make_wall(-2.755, Y_AX["E"], 2.755, Y_AX["E"], ext_t, "exterior", [
            {"d0": 0.65, "d1": 1.45, "type": "counter", "sill": 0.95, "head": 2.25},
            {"d0": 1.85, "d1": 3.66, "type": "counter", "sill": 0.95, "head": 2.35},
            {"d0": 4.06, "d1": 4.86, "type": "counter", "sill": 0.95, "head": 2.25},
        ], "N", 0.0, 0.0, "N", in_style_neg="clinic1f"),
        make_wall(2.755, Y_AX["E"], 9.600, Y_AX["E"], ext_t, "exterior", [
            {"d0": 1.05, "d1": 2.25, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 4.55, "d1": 5.75, "type": "window", "sill": 0.95, "head": 2.32},
        ], "N", 0.0, hi, "NE", in_style_neg="clinic1f"),
        make_wall(12.250, Y_AX["E"], 22.551, Y_AX["E"], ext_t, "exterior", [
            {"d0": 1.05, "d1": 2.20, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 3.25, "d1": 4.40, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 6.00, "d1": 7.15, "type": "window", "sill": 0.95, "head": 2.32},
            {"d0": 8.15, "d1": 9.30, "type": "window", "sill": 0.95, "head": 2.32},
        ], "N", hi, -he, "NW", in_style_neg="clinic1f"),

        # ---- 중앙 복도 남측 벽 (C선 = -0.050) ----
        # 수술실 북벽 구간 (-22.551 .. -15.215; 남측은 surgery1f, 북측 복도는 clinic1f)
        make_wall(-22.551, Y_AX["C"], -15.215, Y_AX["C"], int_t, "interior", [
            {"d0": 3.00, "d1": 4.20, "type": "door", "sill": 0.0, "head": 2.32},
        ], None, -he, 0.0, in_style="clinic1f", in_style_neg="surgery1f"),
        # 외과·안과 북벽 구간 (-15.215 .. -6.000)
        make_wall(-15.215, Y_AX["C"], -6.000, Y_AX["C"], int_t, "interior", [
            {"d0": 0.764, "d1": 1.914, "type": "door", "sill": 0.0, "head": 2.32},  # 외과 출입문
            {"d0": 6.964, "d1": 8.114, "type": "door", "sill": 0.0, "head": 2.32},  # 안과 출입문
        ], None, 0.0, hi, in_style="clinic1f", in_style_neg="clinic1f"),
        # 동쪽 날개 구간 (+6.000 .. +22.551)
        make_wall(6.000, Y_AX["C"], 22.551, Y_AX["C"], int_t, "interior", [
            {"d0": 1.15, "d1": 2.30, "type": "door", "sill": 0.0, "head": 2.32},   # 내과 출입문
            {"d0": 7.35, "d1": 8.50, "type": "door", "sill": 0.0, "head": 2.32},   # 이비인후과 출입문
            {"d0": 11.75, "d1": 12.95, "type": "door", "sill": 0.0, "head": 2.32}, # 시험실 출입문
        ], None, hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),

        # ---- 중앙 복도 북측 벽 (D선 = +2.650) ----
        make_wall(-22.551, Y_AX["D"], -12.300, Y_AX["D"], int_t, "interior", [
            {"d0": 3.90, "d1": 5.05, "type": "door", "sill": 0.0, "head": 2.32},   # 부인과 출입문
            {"d0": 8.40, "d1": 9.55, "type": "door", "sill": 0.0, "head": 2.32},   # 예비실 출입문
        ], None, -he, hi, in_style="clinic1f", in_style_neg="clinic1f"),
        make_wall(-9.650, Y_AX["D"], -2.755, Y_AX["D"], int_t, "interior", [
            {"d0": 1.10, "d1": 2.25, "type": "door", "sill": 0.0, "head": 2.32},   # 자비환자공소 출입문
            {"d0": 4.30, "d1": 5.45, "type": "door", "sill": 0.0, "head": 2.32},   # 회계실 출입문
        ], None, hi, hi, in_style="clinic1f", in_style_neg="clinic1f"),
        make_wall(2.755, Y_AX["D"], 9.600, Y_AX["D"], int_t, "interior", [
            {"d0": 1.10, "d1": 2.25, "type": "door", "sill": 0.0, "head": 2.32},   # 의약자직실 출입문
            {"d0": 4.45, "d1": 5.60, "type": "door", "sill": 0.0, "head": 2.32},   # 사무실/예진실 출입문
        ], None, hi, hi, in_style="clinic1f", in_style_neg="clinic1f"),
        make_wall(12.250, Y_AX["D"], 22.551, Y_AX["D"], int_t, "interior", [
            {"d0": 2.00, "d1": 3.20, "type": "door", "sill": 0.0, "head": 2.32},   # 남인공소 출입문
            {"d0": 7.10, "d1": 8.30, "type": "door", "sill": 0.0, "head": 2.32},   # 부인공소 출입문
        ], None, hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),

        # ---- 남측 실 간 구획벽 (Y: 외벽 내면 .. C선 내면, 겹침 0) ----
        # 수술실 내 준비실·소독실 간막이 (본36·37988·A-007; 양면 surgery1f)
        make_wall(-22.551, -2.690, -15.215, -2.690, part_t, "partition", [
            {"d0": 2.95, "d1": 4.30, "type": "door", "sill": 0.0, "head": 2.30},
        ], None, -he, -hi, in_style="surgery1f", in_style_neg="surgery1f"),
        make_wall(-19.941, -2.690, -19.941, Y_AX["C"], part_t, "partition", [
            {"d0": 0.70, "d1": 1.70, "type": "door", "sill": 0.0, "head": 2.25},
        ], None, -hp, -hi, in_style="surgery1f", in_style_neg="surgery1f"),
        make_wall(-17.946, -2.690, -17.946, Y_AX["C"], part_t, "partition", [
            {"d0": 0.70, "d1": 1.70, "type": "door", "sill": 0.0, "head": 2.25},
        ], None, -hp, -hi, in_style="surgery1f", in_style_neg="surgery1f"),
        # ②선: 수술실/외과 경계 (서면 surgery1f, 동면 clinic1f)
        make_wall(X_AX["2"], Y_AX["B"], X_AX["2"], Y_AX["C"], int_t, "interior", [
            {"d0": 1.40, "d1": 2.45, "type": "door", "sill": 0.0, "head": 2.32},
        ], None, -he, -hi, in_style="clinic1f", in_style_neg="surgery1f"),
        # 외과/안과 경계 (-10.655)
        make_wall(-10.655, Y_AX["B"], -10.655, Y_AX["C"], int_t, "interior", None, None, -he, -hi, in_style="clinic1f", in_style_neg="clinic1f"),
        # ③선: 안과/서측계단실·휴대품치장 경계
        make_wall(X_AX["3"], Y_AX["B"], X_AX["3"], Y_AX["C"], int_t, "interior", None, None, -he, -hi, in_style="clinic1f", in_style_neg="clinic1f"),
        # 서측 계단 하부 휴대품치장 북측 간막이 (본29·37988: 계단 하부 출입문 포함)
        make_wall(X_AX["3"], -4.250, X_AX["4"], -4.250, part_t, "partition", [
            {"d0": 1.70, "d1": 2.55, "type": "door", "sill": 0.0, "head": 2.15},
        ], None, -hi, -core_t * 0.5, in_style="clinic1f", in_style_neg="clinic1f"),
        # ④선: 휴대품치장/현관 경계 (본30 下足物入口)
        make_wall(X_AX["4"], Y_AX["S"], X_AX["4"], Y_AX["C"], core_t, "interior", [
            {"d0": 0.65, "d1": 1.65, "type": "door", "sill": 0.0, "head": 2.30},
        ], None, -he, hi, in_style="clinic1f", in_style_neg="clinic1f"),
        # ⑤선: 현관/수부(受付) 경계 (본30 受付正面 접수창구)
        make_wall(X_AX["5"], Y_AX["S"], X_AX["5"], Y_AX["C"], core_t, "interior", [
            {"d0": 0.65, "d1": 1.85, "type": "counter", "sill": 1.00, "head": 2.15},
        ], None, -he, hi, in_style="clinic1f", in_style_neg="clinic1f"),
        # 동측 계단 하부 수부(受付) 북측 간막이 (본29·37988: 출입문 포함)
        make_wall(X_AX["5"], -4.250, X_AX["6"], -4.250, part_t, "partition", [
            {"d0": 0.65, "d1": 1.50, "type": "door", "sill": 0.0, "head": 2.15},
        ], None, -core_t * 0.5, -hi, in_style="clinic1f", in_style_neg="clinic1f"),
        # ⑥선: 동측계단실·수부/내과 경계
        make_wall(X_AX["6"], Y_AX["B"], X_AX["6"], Y_AX["C"], int_t, "interior", None, None, -he, -hi, in_style="clinic1f", in_style_neg="clinic1f"),
        # 내과/이비인후과 경계 (nak_0000037988.jpg: 연결문 확인)
        make_wall(10.655, Y_AX["B"], 10.655, Y_AX["C"], part_t, "partition", [
            {"d0": 1.75, "d1": 2.75, "type": "door", "sill": 0.0, "head": 2.25},
        ], None, -he, -hi, in_style="clinic1f", in_style_neg="clinic1f"),
        # ⑦선: 이비인후과/시험실 경계 (본36·37988: 비개방 조적벽)
        make_wall(X_AX["7"], Y_AX["B"], X_AX["7"], Y_AX["C"], int_t, "interior", None, None, -he, -hi, in_style="clinic1f", in_style_neg="clinic1f"),

        # ---- 북측 실 간 구획벽 (Y: D선 내면 +hi .. E선 내면 -he, 겹침 0) ----
        make_wall(-17.003, Y_AX["D"], -17.003, Y_AX["E"], int_t, "interior", [
            {"d0": 1.40, "d1": 2.40, "type": "door", "sill": 0.0, "head": 2.30},
        ], None, -hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),
        make_wall(-12.300, Y_AX["D"], -12.300, Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),
        make_wall(-9.650, Y_AX["D"], -9.650, Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),
        make_wall(-6.100, Y_AX["D"], -6.100, Y_AX["E"], part_t, "partition", None, None, -hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),
        # ④선 연장: 회계실/약취공소 (본28 大韓醫院會計口詳細圖 — 3연 회계 창구)
        make_wall(X_AX["4"], Y_AX["D"], X_AX["4"], Y_AX["E"], int_t, "interior", [
            {"d0": 0.60, "d1": 1.25, "type": "counter", "sill": 1.00, "head": 2.15},
            {"d0": 1.65, "d1": 2.85, "type": "counter", "sill": 1.00, "head": 2.25},
            {"d0": 3.25, "d1": 3.90, "type": "counter", "sill": 1.00, "head": 2.15},
        ], None, -hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),
        make_wall(X_AX["5"], Y_AX["D"], X_AX["5"], Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),
        make_wall(6.150, Y_AX["D"], 6.150, Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),
        make_wall(9.600, Y_AX["D"], 9.600, Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),
        make_wall(12.250, Y_AX["D"], 12.250, Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),
        # 남인공소/부인공소 간막이 (nak_0000037988.jpg: 중앙 연결문 확인)
        make_wall(17.400, Y_AX["D"], 17.400, Y_AX["E"], part_t, "partition", [
            {"d0": 1.70, "d1": 2.75, "type": "door", "sill": 0.0, "head": 2.25},
        ], None, -hi, -he, in_style="clinic1f", in_style_neg="clinic1f"),
    ]
    validate_floor_walls(1, walls)

    rooms = [
        make_room(
            "f1_surgery", 1, "south", "수술실", "手術室", "수술실", "clinical",
            -22.551, -7.265, -15.215, -2.690,
            "marble", "대리석 바닥",
            "서측 단부 돌출 공간에 남·서 양면 대형 창을 두고 대리석 바닥과 1.5m 높이 위생 하벽으로 마감한 수술실이다. 1908년 사진 7.6에 중앙 수술대, 좌측 유리 기구대, 우측 소독통·대야 스탠드가 찍혀 있다.",
            "효산자료실-5 (107)", "국가기록원 본36·37988 · 『건축소사업개요』(1909) · 《대한의원본관 실측조사보고서》 사진 7.6",
            furniture=[
                {"kind": "op_table", "x": -18.85, "y": -4.95, "w": 2.15, "d": 0.80, "rot": 0},
                {"kind": "glass_trolley", "x": -20.55, "y": -5.10, "w": 0.90, "d": 0.55, "rot": 0},
                {"kind": "sterilizer_stand", "x": -17.15, "y": -5.35, "w": 0.65, "d": 0.65, "rot": 0},
                {"kind": "sterilizer_stand", "x": -16.95, "y": -4.35, "w": 0.65, "d": 0.65, "rot": 0},
                {"kind": "washbasin", "x": -21.95, "y": -6.30, "w": 0.55, "d": 0.45, "rot": 1.57},
            ],
            extra_rects=[(-19.941, -2.690, -17.946, -0.050)],
            photo_ref="《대한의원본관 실측조사보고서》 사진 7.6 (1908 수술실)",
        ),
        make_room(
            "f1_prep", 1, "south", "준비실", "準備室", "준비실", "clinical",
            -22.551, -2.690, -19.941, -0.050,
            "marble", "대리석 바닥(수술실 구획)",
            "수술실 북서측에 구획된 수술 준비 공간이다(본36 「準備室」, 37988 「準備」). 2002년 이전 간막이가 철거되었다.",
            "효산자료실-5 통합 (107)", "국가기록원 본36·37988 · A-007 · 《대한의원본관 실측조사보고서》 8.1절",
            furniture=[{"kind": "glass_cabinet", "x": -21.75, "y": -1.35, "w": 0.52, "d": 1.55, "rot": 0}],
        ),
        make_room(
            "f1_steril", 1, "south", "소독실", "消毒室", "소독실", "clinical",
            -17.946, -2.690, -15.215, -0.050,
            "marble", "대리석 바닥(수술실 구획)",
            "수술실 북동측에 구획된 기구 소독 공간이다(본36 「消毒室」, 37988 「消毒」). 2002년 이전 간막이가 철거되었다.",
            "효산자료실-5 통합 (107)", "국가기록원 본36·37988 · A-007 · 《대한의원본관 실측조사보고서》 8.1절",
            furniture=[
                {"kind": "sterilizer_stand", "x": -16.50, "y": -1.45, "w": 0.65, "d": 0.65, "rot": 0},
                {"kind": "glass_cabinet", "x": -15.80, "y": -1.35, "w": 0.50, "d": 1.45, "rot": 0},
            ],
        ),
        make_room(
            "f1_general_surgery", 1, "south", "외과", "外科", "외과", "clinical",
            -15.215, -5.465, -10.655, -0.050,
            "cement", "시멘트 바닥",
            "수술실과 직접 통하는 외과 진료실이다. 1909년 기록상 시멘트 바닥이며, 1908년 사진 7.5에 서벽 대형 유리 기구장, 중앙 가죽 진찰대, 남창 앞 3연 소독·세면 대야 스탠드와 세면대가 찍혀 있다.",
            "열람실 (106)", "국가기록원 본36·37988 · 『건축소사업개요』(1909) · 《대한의원본관 실측조사보고서》 사진 7.5",
            furniture=[
                {"kind": "glass_cabinet", "x": -14.65, "y": -2.85, "w": 0.55, "d": 2.30, "rot": 0},
                {"kind": "exam_bed", "x": -12.75, "y": -2.75, "w": 1.95, "d": 0.80, "rot": 0},
                {"kind": "basin_rack", "x": -13.10, "y": -4.65, "w": 1.90, "d": 0.48, "rot": 0},
                {"kind": "washbasin", "x": -11.35, "y": -4.85, "w": 0.58, "d": 0.45, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 사진 7.5 (1908 외과실)",
        ),
        make_room(
            "f1_ophthalmology", 1, "south", "안과", "眼科", "안과", "clinical",
            -10.655, -5.465, -6.000, -0.050,
            "wood", "미송 마루",
            "남향 자연 채광을 받도록 전면 서측에 배치한 안과 진료실이다. 1908년 사진 7.4에 창가 처치대(시약병 적재), 원형 진료 의자 2기, 기구장이 찍혀 있다.",
            "제3회의실 (105)", "국가기록원 본36·37988 · 《대한의원본관 실측조사보고서》 사진 7.4",
            furniture=[
                {"kind": "ent_table", "x": -8.35, "y": -4.15, "w": 1.40, "d": 0.72, "rot": 0},
                {"kind": "round_stool", "x": -8.75, "y": -3.15, "w": 0.46, "d": 0.46, "rot": 0},
                {"kind": "round_stool", "x": -7.85, "y": -3.15, "w": 0.46, "d": 0.46, "rot": 0},
                {"kind": "glass_cabinet", "x": -10.10, "y": -2.60, "w": 0.50, "d": 1.75, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 사진 7.4 (1908 안과실)",
        ),
        make_room(
            "f1_cloak_baggage", 1, "core", "휴대품치장", "攜帶品置場", "휴대품치장", "support",
            -6.000, -6.380, -2.755, -4.250,
            "wood", "미송 마루",
            "서측 계단 하부 남쪽에 둔 휴대품·신발 보관실이다. 본36·37988에 「攜帶品置場」, 본30 상세도에 「下足物入口」로 적혀 있다(2002년 보고서 표 8.1은 「비품창고」로 옮겨 적음).",
            "창고 (118)", "국가기록원 본36·37988 · 본30(0000037128) · A-007",
            furniture=[{"kind": "cabinet", "x": -5.30, "y": -5.25, "w": 0.48, "d": 1.55, "rot": 0}],
        ),
        make_room(
            "f1_stair_w", 1, "core", "계단실", "", "계단실", "circulation",
            -6.000, -4.250, -2.755, -0.050,
            "wood", "미송 마루",
            "1층 복도와 2층을 잇는 서측 목조 계단실이다(본29 계단 상세도 기준 바깥쪽 상행, 원도 실명 무표기).",
            "계단실 (117)", "국가기록원 본36·37988 · 본29(0000040298) · A-007",
            label_pos=(-4.38, -2.15),
        ),
        make_room(
            "f1_entrance", 1, "core", "현관", "玄關", "현관", "circulation",
            -2.755, -6.800, 2.755, -0.050,
            "tile_cement", "시멘트·격자 바닥",
            "남측 포치(본11 마름모 바닥)에서 들어서는 주 현관이다. 1909년 기록에 시멘트 바닥으로 적혀 있으며, 본36·37988·A-007 도면에 직교 격자선이 그려져 있다.",
            "현관 (104)", "국가기록원 본36·37988·본11 · 『건축소사업개요』(1909) · A-007",
        ),
        make_room(
            "f1_reception_desk", 1, "core", "수부", "受付", "수부", "admin",
            2.755, -6.380, 6.000, -4.250,
            "wood", "미송 마루",
            "동측 계단 하부 남쪽에 둔 외래 접수처이다. 본36·37988에 「受付」, 본30 상세도에 현관 쪽 아치형 접수 창구(「受付正面」)가 그려져 있다(2002년 보고서 7.2절은 「수위실」로 판독).",
            "창고 (118)", "국가기록원 본36·37988 · 본30(0000037128) · A-007",
            furniture=[{"kind": "desk", "x": 4.35, "y": -5.25, "w": 1.35, "d": 0.68, "rot": 0}],
        ),
        make_room(
            "f1_stair_e", 1, "core", "계단실", "", "계단실", "circulation",
            2.755, -4.250, 6.000, -0.050,
            "wood", "미송 마루",
            "1층 복도와 2층을 잇는 동측 목조 계단실이다(본29 계단 상세도 기준 바깥쪽 상행, 원도 실명 무표기).",
            "계단실 (117)", "국가기록원 본36·37988 · 본29(0000040298) · A-007",
            label_pos=(4.38, -2.15),
        ),
        make_room(
            "f1_internal_med", 1, "south", "내과", "內科", "내과", "clinical",
            6.000, -5.465, 10.655, -0.050,
            "wood", "미송 마루",
            "동측 전면의 내과 진료실이다. 1908년 사진 7.1에 짙은 미송 마루, 중앙 대형 목조 책상과 회전 팔걸이 의자 2기, 좌측 진찰대, 창가 세면대·수납대, 구석 체중계가 찍혀 있다.",
            "부속실 통합 (102)", "국가기록원 본36·37988 · 《대한의원본관 실측조사보고서》 사진 7.1 · 표 8.1",
            furniture=[
                {"kind": "exec_desk", "x": 8.35, "y": -2.75, "w": 1.75, "d": 0.90, "rot": 0},
                {"kind": "swivel_chair", "x": 7.80, "y": -3.70, "w": 0.58, "d": 0.58, "rot": 0},
                {"kind": "swivel_chair", "x": 8.95, "y": -3.70, "w": 0.58, "d": 0.58, "rot": 0},
                {"kind": "exam_bed", "x": 6.75, "y": -3.20, "w": 0.78, "d": 1.85, "rot": 0},
                {"kind": "washbasin", "x": 7.35, "y": -4.85, "w": 0.58, "d": 0.45, "rot": 0},
                {"kind": "med_scale", "x": 9.90, "y": -1.30, "w": 0.52, "d": 0.52, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 사진 7.1 (1908 내과실)",
        ),
        make_room(
            "f1_ent", 1, "south", "이비인후과", "耳鼻咽喉科", "이비인후과", "clinical",
            10.655, -5.465, 15.215, -0.050,
            "wood", "미송 마루",
            "내과와 시험실 사이의 이비인후과 진료실이다(37988에 내과와 연결문 확인). 1908년 사진 7.2에 남창 앞 처치 테이블(유리 시약병·진료기구), 원형 의자 2기, 벽면 세면·수납대가 찍혀 있다.",
            "부속실 통합 (102)", "국가기록원 본36·37988 · 《대한의원본관 실측조사보고서》 사진 7.2 · 표 8.1",
            furniture=[
                {"kind": "ent_table", "x": 12.95, "y": -4.05, "w": 1.45, "d": 0.72, "rot": 0},
                {"kind": "round_stool", "x": 12.45, "y": -3.05, "w": 0.46, "d": 0.46, "rot": 0},
                {"kind": "round_stool", "x": 13.45, "y": -3.05, "w": 0.46, "d": 0.46, "rot": 0},
                {"kind": "glass_cabinet", "x": 14.65, "y": -2.55, "w": 0.50, "d": 1.80, "rot": 0},
                {"kind": "washbasin", "x": 11.40, "y": -4.85, "w": 0.55, "d": 0.45, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 사진 7.2 (1908 이비인후과실)",
        ),
        make_room(
            "f1_lab", 1, "south", "시험실", "試驗室", "시험실", "clinical",
            15.215, -7.265, 22.551, -0.050,
            "wood", "미송 마루",
            "동측 단부 돌출 공간에 남·동 대형 창 6개를 둔 시험실이다. 1908년 사진 7.3에 창을 따라 길게 놓인 짙은 목조 시약 선반 일체형 실험대 2열과 내벽 대형 유리 시약장이 찍혀 있다.",
            "진료부원장실 (101)", "국가기록원 본36·37988 · 《대한의원본관 실측조사보고서》 사진 7.3 · 이규철(2016) 표 4",
            furniture=[
                {"kind": "lab_bench", "x": 18.85, "y": -5.65, "w": 4.90, "d": 0.92, "rot": 0},
                {"kind": "lab_bench", "x": 18.85, "y": -3.35, "w": 4.40, "d": 0.92, "rot": 0},
                {"kind": "glass_cabinet", "x": 15.80, "y": -3.60, "w": 0.55, "d": 2.90, "rot": 0},
                {"kind": "round_stool", "x": 17.50, "y": -4.50, "w": 0.44, "d": 0.44, "rot": 0},
                {"kind": "round_stool", "x": 19.60, "y": -4.50, "w": 0.44, "d": 0.44, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 사진 7.3 (1908 시험실)",
        ),
        make_room(
            "f1_corridor", 1, "core", "복도", "", "복도", "circulation",
            -22.551, -0.050, 22.551, 2.650,
            "wood", "미송 마루",
            "폭 9척(2.70m)의 동서 관통 중복도이다. 양 끝은 측면 경사로 부출입구로, 중앙은 현관·약취공소로 통한다(원도 실명 무표기).",
            "복도 (116)", "국가기록원 본36·37988 · A-007",
            label_pos=(-12.6, 1.30),
        ),
        make_room(
            "f1_gynecology", 1, "north", "부인과", "婦人科", "부인과", "clinical",
            -22.551, 2.650, -17.003, 7.265,
            "wood", "미송 마루",
            "북측 서단에 서면 대형 창을 내어 채광을 보완한 부인과 진료실이다. 1908년 사진 7.8에 북벽 대형 유리 기구장, 중앙 흰 법랑 진찰대, 이동 기구대 2기, 세면대가 찍혀 있다.",
            "효산자료실-4 (108)", "국가기록원 본36·37988 · 《대한의원본관 실측조사보고서》 사진 7.8 · 이규철(2016) 30～32쪽",
            furniture=[
                {"kind": "glass_cabinet", "x": -19.80, "y": 6.60, "w": 2.00, "d": 0.55, "rot": 0},
                {"kind": "op_table", "x": -20.00, "y": 4.85, "w": 1.85, "d": 0.78, "rot": 0},
                {"kind": "glass_trolley", "x": -18.30, "y": 5.05, "w": 0.85, "d": 0.52, "rot": 0},
                {"kind": "washbasin", "x": -21.85, "y": 4.20, "w": 0.55, "d": 0.45, "rot": 1.57},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 사진 7.8 (1908 부인과실)",
        ),
        make_room(
            "f1_reserve", 1, "north", "예비실", "豫備室", "예비실", "support",
            -17.003, 2.650, -12.300, 7.265,
            "wood", "미송 마루",
            "부인과 동쪽에 맞닿은 예비 공간이다(본36·37988 「豫備室」, 부인과와 연결문 확인). 1908년 실내 사진이 없어 집기는 추정이다.",
            "효산자료실-3 (109)", "국가기록원 본36·37988 · A-007",
            furniture=[{"kind": "cabinet", "x": -14.65, "y": 6.50, "w": 2.10, "d": 0.50, "rot": 0}],
        ),
        make_room(
            "f1_passage_w", 1, "north", "출입구", "", "출입구", "circulation",
            -12.300, 2.650, -9.650, 7.265,
            "wood", "미송 마루",
            "폭 9척 규모로 본관 뒤 서측 병실 회랑과 직결되던 북측 통로이다(원도 실명 무표기, 보고서 표 8.1 「출입구」).",
            "효산자료실-2 (110, 개구부 폐쇄)", "국가기록원 본36·37988 · 《대한의원본관 실측조사보고서》 7.2·8.1절",
        ),
        make_room(
            "f1_private_wait", 1, "north", "자비환자공소", "自費患者控所", "자비환자공소", "waiting",
            -9.650, 2.650, -6.100, 7.265,
            "wood", "미송 마루",
            "자비 외래 환자를 위해 회계실 옆에 구획한 대기실이다(본36·37988 「自費患者控所」). 실내 사진이 없어 벤치는 추정이다.",
            "효산자료실-1 통합 (111)", "국가기록원 본36·37988 · 《대한의원본관 실측조사보고서》 7.2절",
            furniture=[
                {"kind": "bench", "x": -7.85, "y": 5.85, "w": 2.10, "d": 0.52, "rot": 0},
                {"kind": "bench", "x": -7.85, "y": 4.45, "w": 2.10, "d": 0.52, "rot": 0},
            ],
        ),
        make_room(
            "f1_accounting", 1, "north", "회계실", "會計室", "회계실", "admin",
            -6.100, 2.650, -2.755, 7.265,
            "wood", "미송 마루",
            "동측 약취공소 쪽에 3연 회계 창구(본28 「大韓醫院會計口詳細圖」)를 두어 수납 업무를 보던 회계실이다.",
            "효산자료실-1 (111)", "국가기록원 본36·37988 · 본28(0000040431) · 《대한의원본관 실측조사보고서》 8.1절",
            furniture=[{"kind": "desk", "x": -4.40, "y": 4.95, "w": 1.55, "d": 0.78, "rot": 0}],
        ),
        make_room(
            "f1_dispensing_wait", 1, "north", "약취공소", "藥取控所", "약취공소", "waiting",
            -2.755, 2.650, 2.755, 7.265,
            "wood", "미송 마루",
            "복도 쪽에 원형 목조 기둥 2개를 세우고, 서측 3연 회계구(본28)와 북측 배면 약국 3연 약도구(본33)에 면한 투약 대기 공간이다(본36·37988·본37 「藥取控所」).",
            "북측 로비 (115)", "국가기록원 본36·37988 · 본28·본33·본37 · 《대한의원본관 실측조사보고서》 7.2절",
            furniture=[
                {"kind": "bench", "x": -1.25, "y": 4.75, "w": 1.75, "d": 0.50, "rot": 0},
                {"kind": "bench", "x": 1.25, "y": 4.75, "w": 1.75, "d": 0.50, "rot": 0},
            ],
        ),
        make_room(
            "f1_duty", 1, "north", "의약자직실", "醫藥者直室", "의약자직실", "admin",
            2.755, 2.650, 6.150, 7.265,
            "wood", "미송 마루",
            "약국과 약취공소 동쪽에 붙은 당직실이다. 37988에는 「醫藥者直室」, 본36에는 「醫藥局當直室」로 적혀 있다(보고서 7.2절 「의약자숙직실」).",
            "경비실 (112)", "국가기록원 37988(醫藥者直室)·본36(醫藥局當直室) · 《대한의원본관 실측조사보고서》 7.2절",
            furniture=[{"kind": "desk", "x": 4.45, "y": 4.95, "w": 1.40, "d": 0.75, "rot": 0}],
        ),
        make_room(
            "f1_office", 1, "north", "사무실", "事務室", "사무실", "admin",
            6.150, 2.650, 9.600, 7.265,
            "wood", "미송 마루",
            "37988 원도에 「事務室」로 적힌 행정 실이다(초기 본36 도면에는 「豫診室」로 기재되었다가 사무실로 변경됨).",
            "화장실 일부 (113)", "국가기록원 37988(事務室)·본36(豫診室) · 《대한의원본관 실측조사보고서》 표 8.1",
            furniture=[{"kind": "desk", "x": 7.85, "y": 4.95, "w": 1.55, "d": 0.78, "rot": 0}],
        ),
        make_room(
            "f1_passage_e", 1, "north", "출입구", "", "출입구", "circulation",
            9.600, 2.650, 12.250, 7.265,
            "wood", "미송 마루",
            "폭 9척 규모로 본관 뒤 동측 병실 회랑과 이어지던 북측 통로이다(원도 실명 무표기, 보고서 표 8.1 「출입구」).",
            "화장실 (113, 개구부 폐쇄)", "국가기록원 본36·37988 · 《대한의원본관 실측조사보고서》 7.2·8.1절",
        ),
        make_room(
            "f1_wait_men", 1, "north", "남인공소", "男人控所", "남인공소", "waiting",
            12.250, 2.650, 17.400, 7.265,
            "wood", "미송 마루",
            "남성 외래 환자 대기실이다. 37988에 「男人控所」, 본36에 「男子控所」로 적혀 있다(보고서 표 8.1 「남자대기실」).",
            "기획조정실장실 통합 (114)", "국가기록원 37988(男人控所)·본36(男子控所) · 《대한의원본관 실측조사보고서》 표 8.1",
            furniture=[
                {"kind": "bench", "x": 14.80, "y": 5.85, "w": 3.10, "d": 0.52, "rot": 0},
                {"kind": "bench", "x": 14.80, "y": 4.40, "w": 3.10, "d": 0.52, "rot": 0},
            ],
        ),
        make_room(
            "f1_wait_women", 1, "north", "부인공소", "婦人控所", "부인공소", "waiting",
            17.400, 2.650, 22.551, 7.265,
            "wood", "미송 마루",
            "여성 외래 환자 대기실이다. 본36과 37988 원도 모두 「婦人控所」로 적혀 있으며 남인공소와 간막이벽(연결문)으로 분리되었다(보고서 표 8.1은 「여자대기실(女人控所)」로 옮겨 적음).",
            "기획조정실장실 통합 (114)", "국가기록원 본36·37988(婦人控所) · 《대한의원본관 실측조사보고서》 8.1절",
            furniture=[
                {"kind": "bench", "x": 19.95, "y": 5.85, "w": 3.10, "d": 0.52, "rot": 0},
                {"kind": "bench", "x": 19.95, "y": 4.40, "w": 3.10, "d": 0.52, "rot": 0},
            ],
        ),
    ]

    validate_floor_rooms(1, rooms)
    return {
        "floor": 1,
        "title": "1층 — 외래 진료실 · 수술실 · 약취공소",
        "floorZ": 0.816,
        "cutHeight": 2.734,  # 0.816 + 2.734 = 3.550m
        "ceilingZ": 6.100,
        "walls": walls,
        "rooms": rooms,
        "columns": [
            {"x": -1.10, "y": Y_AX["D"], "r": 0.16, "h": 2.73, "note": "약취공소 원형 목조 기둥(서)"},
            {"x": 1.10, "y": Y_AX["D"], "r": 0.16, "h": 2.73, "note": "약취공소 원형 목조 기둥(동)"},
        ],
        "stairs": [
            {"id": "stair_1f_w", "x0": -5.80, "x1": -3.00, "y0": -4.16, "y1": -0.30, "z0": 0.83, "z1": 3.50, "side": "west", "mode": "lower1f"},
            {"id": "stair_1f_e", "x0": 3.00, "x1": 5.80, "y0": -4.16, "y1": -0.30, "z0": 0.83, "z1": 3.50, "side": "east", "mode": "lower1f"},
        ],
    }


def build_floor2():
    """2층(上階, GL +6.100m, 절개 상단 +8.75m) 벽체·실·계단."""
    ext_t = 0.54      # 2층 외벽 2.5B 벽돌 실측 두께
    he = ext_t * 0.5  # 0.27m
    int_t = 0.34      # 2층 주요 내벽
    hi = int_t * 0.5  # 0.17m
    core_t = 0.44
    hc = core_t * 0.5 # 0.22m

    # 실내 벽면 마감 고증(report3 134·193쪽, 사진 6.11, 사진 7.11~7.13, 212쪽 교실):
    #   원장실·고문실: 1,500mm 목조 징두리판벽 + 회반죽 상벽 (wainscot1500)
    #   응접실: 1,500mm 목조 징두리판벽 + 상부 다마스크 무늬 벽지 (reception1500, 사진 7.11)
    #   그 밖의 2층 실(교실·식당·의국·탈모실·급사실·복도): 840mm 목조 징두리판벽 + 회반죽 상벽 (wainscot840)
    walls = [
        # 1. 서단부 남벽 (원장실 남창 2개 — 내부면 wainscot1500)
        make_wall(X_AX["1"], Y_AX["A"], X_AX["2"], Y_AX["A"], ext_t, "exterior", [
            {"d0": 1.85, "d1": 3.25, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 4.10, "d1": 5.50, "type": "window", "sill": 0.90, "head": 2.24},
        ], "S", -he, -he, "S", in_style="wainscot1500"),
        make_wall(X_AX["2"], Y_AX["A"], X_AX["2"], Y_AX["B"], ext_t, "exterior", None, "E", he, he, "ES", in_style_neg="wainscot1500"),
        # 2. 서측 날개 남벽 (교실 남창 4개 — 내부면 wainscot840)
        make_wall(X_AX["2"], Y_AX["B"], X_AX["3"], Y_AX["B"], ext_t, "exterior", [
            {"d0": 0.85, "d1": 2.00, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 2.75, "d1": 3.90, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 5.30, "d1": 6.45, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 7.20, "d1": 8.35, "type": "window", "sill": 0.90, "head": 2.24},
        ], "S", -he, -he, "S", in_style="wainscot840"),
        # 3. 서측 계단실 돌출부
        make_wall(X_AX["3"], Y_AX["B"], X_AX["3"], Y_AX["S"], ext_t, "exterior", None, "W", he, he, "WS", in_style="wainscot840"),
        make_wall(X_AX["3"], Y_AX["S"], X_AX["4"], Y_AX["S"], ext_t, "exterior", [
            {"d0": 1.05, "d1": 2.15, "type": "window", "sill": 0.90, "head": 2.24},
        ], "S", -he, -he, "S", in_style="wainscot840"),
        make_wall(X_AX["4"], Y_AX["S"], X_AX["4"], Y_AX["P"], ext_t, "exterior", None, "W", he, he, "WS", in_style="reception1500"),
        # 4. 중앙 응접실 남벽 (발코니 출입문 + 좌우 창 — 내부면 reception1500)
        make_wall(X_AX["4"], Y_AX["P"], X_AX["5"], Y_AX["P"], ext_t, "exterior", [
            {"d0": 0.70, "d1": 1.65, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 2.15, "d1": 3.36, "type": "door", "sill": 0.0, "head": 2.650},
            {"d0": 3.86, "d1": 4.81, "type": "window", "sill": 0.90, "head": 2.24},
        ], "S", -he, -he, "S", in_style="reception1500"),
        # 5. 동측 계단실 돌출부
        make_wall(X_AX["5"], Y_AX["P"], X_AX["5"], Y_AX["S"], ext_t, "exterior", None, "E", he, he, "ES", in_style_neg="reception1500"),
        make_wall(X_AX["5"], Y_AX["S"], X_AX["6"], Y_AX["S"], ext_t, "exterior", [
            {"d0": 1.05, "d1": 2.15, "type": "window", "sill": 0.90, "head": 2.24},
        ], "S", -he, -he, "S", in_style="wainscot840"),
        make_wall(X_AX["6"], Y_AX["S"], X_AX["6"], Y_AX["B"], ext_t, "exterior", None, "E", he, he, "ES", in_style_neg="wainscot840"),
        # 6. 동측 날개 남벽 (식당 남창 4개)
        make_wall(X_AX["6"], Y_AX["B"], X_AX["7"], Y_AX["B"], ext_t, "exterior", [
            {"d0": 0.85, "d1": 2.00, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 2.75, "d1": 3.90, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 5.30, "d1": 6.45, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 7.20, "d1": 8.35, "type": "window", "sill": 0.90, "head": 2.24},
        ], "S", -he, -he, "S", in_style="wainscot840"),
        make_wall(X_AX["7"], Y_AX["B"], X_AX["7"], Y_AX["A"], ext_t, "exterior", None, "W", he, he, "WS", in_style="wainscot1500"),
        # 7. 동단부 남벽 (고문실 남창 2개 — 내부면 wainscot1500)
        make_wall(X_AX["7"], Y_AX["A"], X_AX["8"], Y_AX["A"], ext_t, "exterior", [
            {"d0": 1.85, "d1": 3.25, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 4.10, "d1": 5.50, "type": "window", "sill": 0.90, "head": 2.24},
        ], "S", -he, -he, "S", in_style="wainscot1500"),
        # 8. 서측 외벽 (원장실 구간 wainscot1500, 북측 복도·교실 구간 wainscot840)
        make_wall(X_AX["1"], Y_AX["A"], X_AX["1"], Y_AX["C"], ext_t, "exterior", [
            {"d0": 1.15, "d1": 2.30, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 3.05, "d1": 4.20, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 5.00, "d1": 6.15, "type": "window", "sill": 0.90, "head": 2.24},
        ], "W", he, 0.0, "WS", in_style="wainscot1500"),
        make_wall(X_AX["1"], Y_AX["C"], X_AX["1"], Y_AX["E"], ext_t, "exterior", [
            {"d0": 0.735, "d1": 1.935, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 3.935, "d1": 5.135, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 5.635, "d1": 6.785, "type": "window", "sill": 0.90, "head": 2.24},
        ], "W", 0.0, he, "WN", in_style="wainscot840"),
        # 9. 동측 외벽 (고문실 구간 wainscot1500, 북측 복도·교실 구간 wainscot840)
        make_wall(X_AX["8"], Y_AX["A"], X_AX["8"], Y_AX["C"], ext_t, "exterior", [
            {"d0": 1.15, "d1": 2.30, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 3.05, "d1": 4.20, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 5.00, "d1": 6.15, "type": "window", "sill": 0.90, "head": 2.24},
        ], "E", he, 0.0, "ES", in_style_neg="wainscot1500"),
        make_wall(X_AX["8"], Y_AX["C"], X_AX["8"], Y_AX["E"], ext_t, "exterior", [
            {"d0": 0.735, "d1": 1.935, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 3.935, "d1": 5.135, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 5.635, "d1": 6.785, "type": "window", "sill": 0.90, "head": 2.24},
        ], "E", 0.0, he, "EN", in_style_neg="wainscot840"),
        # 10. 북측 후면 외벽 (연속 창 16개 — 내부면 wainscot840)
        make_wall(X_AX["1"], Y_AX["E"], X_AX["8"], Y_AX["E"], ext_t, "exterior", [
            {"d0": 1.15, "d1": 2.30, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 3.30, "d1": 4.45, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 5.80, "d1": 6.95, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 8.20, "d1": 9.35, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 11.30, "d1": 12.45, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 13.85, "d1": 15.00, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 17.65, "d1": 18.80, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 20.65, "d1": 21.85, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 23.25, "d1": 24.45, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 26.30, "d1": 27.45, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 30.10, "d1": 31.25, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 32.65, "d1": 33.80, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 35.75, "d1": 36.90, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 38.15, "d1": 39.30, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 40.65, "d1": 41.80, "type": "window", "sill": 0.90, "head": 2.24},
            {"d0": 42.80, "d1": 43.95, "type": "window", "sill": 0.90, "head": 2.24},
        ], "N", -he, -he, "N", in_style_neg="wainscot840"),

        # ---- 2층 중앙 복도 남측 벽 (C선 = -0.050) ----
        # 원장실 북벽 (남면 wainscot1500, 북면 복도 wainscot840)
        make_wall(-22.551, Y_AX["C"], -15.215, Y_AX["C"], int_t, "interior", [
            {"d0": 4.95, "d1": 6.15, "type": "door", "sill": 0.0, "head": 2.24},
        ], None, -he, 0.0, in_style="wainscot840", in_style_neg="wainscot1500"),
        # 교실(남서) 북벽 (본35·37988: 문 2개)
        make_wall(-15.215, Y_AX["C"], -6.000, Y_AX["C"], int_t, "interior", [
            {"d0": 1.064, "d1": 2.264, "type": "door", "sill": 0.0, "head": 2.24},
            {"d0": 6.864, "d1": 8.064, "type": "door", "sill": 0.0, "head": 2.24},
        ], None, 0.0, hi, in_style="wainscot840", in_style_neg="wainscot840"),
        # 중앙 응접실 북벽 (Y = -1.800; 남면 응접실 reception1500, 북면 홀 wainscot840)
        make_wall(X_AX["4"], -1.800, X_AX["5"], -1.800, 0.42, "interior", [
            {"d0": 2.05, "d1": 3.46, "type": "door", "sill": 0.0, "head": 2.28},
        ], None, hc, hc, in_style="wainscot840", in_style_neg="reception1500"),
        # 식당 북벽 (본35·37988: 동측 문 1개)
        make_wall(6.000, Y_AX["C"], 15.215, Y_AX["C"], int_t, "interior", [
            {"d0": 7.00, "d1": 8.20, "type": "door", "sill": 0.0, "head": 2.24},
        ], None, hi, 0.0, in_style="wainscot840", in_style_neg="wainscot840"),
        # 고문실 북벽 (남면 wainscot1500, 북면 복도 wainscot840)
        make_wall(15.215, Y_AX["C"], 22.551, Y_AX["C"], int_t, "interior", [
            {"d0": 1.185, "d1": 2.385, "type": "door", "sill": 0.0, "head": 2.24},
        ], None, 0.0, -he, in_style="wainscot840", in_style_neg="wainscot1500"),

        # ---- 2층 중앙 복도 북측 벽 (D선 = +2.650) ----
        make_wall(-22.551, Y_AX["D"], 22.551, Y_AX["D"], int_t, "interior", [
            {"d0": 4.10, "d1": 5.30, "type": "door", "sill": 0.0, "head": 2.24},   # 북서 교실 문
            {"d0": 14.50, "d1": 15.70, "type": "door", "sill": 0.0, "head": 2.24}, # 북서 중 교실 문
            {"d0": 17.55, "d1": 18.65, "type": "door", "sill": 0.0, "head": 2.24}, # 탈모실 문
            {"d0": 21.95, "d1": 23.15, "type": "door", "sill": 0.0, "head": 2.24}, # 의국 문
            {"d0": 26.45, "d1": 27.55, "type": "door", "sill": 0.0, "head": 2.24}, # 급사실 문
            {"d0": 29.50, "d1": 30.70, "type": "door", "sill": 0.0, "head": 2.24}, # 북동 중 교실 문
            {"d0": 35.95, "d1": 37.15, "type": "door", "sill": 0.0, "head": 2.24}, # 북동 교실 문
        ], None, -he, -he, in_style="wainscot840", in_style_neg="wainscot840"),

        # ---- 2층 남측 실 간 구획벽 (겹침 0) ----
        make_wall(X_AX["2"], Y_AX["B"], X_AX["2"], Y_AX["C"], int_t, "interior", None, None, -he, -hi, in_style="wainscot840", in_style_neg="wainscot1500"),
        make_wall(X_AX["3"], Y_AX["B"], X_AX["3"], Y_AX["C"], int_t, "interior", None, None, -he, -hi, in_style="wainscot840", in_style_neg="wainscot840"),
        make_wall(X_AX["4"], Y_AX["S"], X_AX["4"], -1.800, core_t, "interior", None, None, -he, -0.21, in_style="reception1500", in_style_neg="wainscot840"),
        make_wall(X_AX["5"], Y_AX["S"], X_AX["5"], -1.800, core_t, "interior", None, None, -he, -0.21, in_style="wainscot840", in_style_neg="reception1500"),
        make_wall(X_AX["6"], Y_AX["B"], X_AX["6"], Y_AX["C"], int_t, "interior", None, None, -he, -hi, in_style="wainscot840", in_style_neg="wainscot840"),
        make_wall(X_AX["7"], Y_AX["B"], X_AX["7"], Y_AX["C"], int_t, "interior", None, None, -he, -hi, in_style="wainscot1500", in_style_neg="wainscot840"),

        # ---- 2층 북측 실 간 구획벽 (A-008·본35 실측치, 겹침 0) ----
        make_wall(-12.300, Y_AX["D"], -12.300, Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="wainscot840", in_style_neg="wainscot840"),
        make_wall(-6.100, Y_AX["D"], -6.100, Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="wainscot840", in_style_neg="wainscot840"),
        make_wall(X_AX["4"], Y_AX["D"], X_AX["4"], Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="wainscot840", in_style_neg="wainscot840"),
        make_wall(X_AX["5"], Y_AX["D"], X_AX["5"], Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="wainscot840", in_style_neg="wainscot840"),
        make_wall(6.150, Y_AX["D"], 6.150, Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="wainscot840", in_style_neg="wainscot840"),
        make_wall(12.250, Y_AX["D"], 12.250, Y_AX["E"], int_t, "interior", None, None, -hi, -he, in_style="wainscot840", in_style_neg="wainscot840"),
    ]
    validate_floor_walls(2, walls)

    rooms = [
        make_room(
            "f2_director", 2, "south", "원장실", "院長室", "원장실", "admin",
            -22.551, -7.265, -15.215, -0.050,
            "wood", "미송 마루 · 무늬 양탄자",
            "2층 서측 끝단 원장 집무실이다. 실측 1,500mm 목조 징두리판벽(사진 6.11)과 1908년 사진 7.12의 무늬 양탄자, 동벽 대형 서랍형 롤탑 책상, 팔걸이 의자, 식탁보 덮은 접견 탁자를 반영했다.",
            "전시실-1 (205)", "국가기록원 본35·37988 · 《대한의원본관 실측조사보고서》 134쪽·사진 6.11·사진 7.12",
            furniture=[
                {"kind": "rug", "x": -18.88, "y": -3.65, "w": 5.30, "d": 5.10, "rot": 0},
                {"kind": "rolltop_desk", "x": -16.15, "y": -3.80, "w": 1.05, "d": 1.95, "rot": 0},
                {"kind": "swivel_chair", "x": -17.30, "y": -3.80, "w": 0.62, "d": 0.62, "rot": 1.57},
                {"kind": "draped_table", "x": -19.85, "y": -3.30, "w": 1.45, "d": 1.25, "rot": 0},
                {"kind": "upholstered_chair", "x": -19.85, "y": -4.40, "w": 0.54, "d": 0.54, "rot": 0},
                {"kind": "upholstered_chair", "x": -20.95, "y": -3.30, "w": 0.54, "d": 0.54, "rot": 1.57},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 사진 7.12 (1908 원장실) · 사진 6.11 (1,500mm 징두리판벽)",
        ),
        make_room(
            "f2_class_1", 2, "south", "교실", "敎室", "교실", "education",
            -15.215, -5.465, -6.000, -0.050,
            "wood", "미송 마루",
            "1909년 5월 별동 의학교 신축 이전까지 의육부 강의실로 쓰인 2층 남서측 교실이다. 840mm 징두리판벽과 부록 212쪽 교실 사진의 짙은 목조 2인 책걸상 배열을 반영했다.",
            "교육연구장실 (204)", "국가기록원 본35·37988 · 《대한의원본관 실측조사보고서》 134쪽·212쪽 교실 사진 · 이규철(2016) 17쪽",
            furniture=[
                {"kind": "lectern", "x": -13.95, "y": -2.75, "w": 0.72, "d": 1.45, "rot": 0},
                {"kind": "class_row", "x": -11.45, "y": -2.75, "w": 0.68, "d": 3.40, "rot": 0},
                {"kind": "class_row", "x": -9.75, "y": -2.75, "w": 0.68, "d": 3.40, "rot": 0},
                {"kind": "class_row", "x": -8.05, "y": -2.75, "w": 0.68, "d": 3.40, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 부록 212쪽 (1908 교실)",
        ),
        make_room(
            "f2_stair_w", 2, "core", "계단실", "", "계단실", "circulation",
            -6.000, -6.380, -2.755, -0.050,
            "wood", "미송 마루",
            "1층에서 2층으로 이어지는 서측 목조 계단실이다(원도 실명 무표기).",
            "계단실 (214)", "국가기록원 본35·37988 · 본29 · A-008",
            label_pos=(-4.38, -4.80),
        ),
        make_room(
            "f2_reception", 2, "south", "응접실", "應接室", "응접실", "admin",
            -2.755, -6.800, 2.755, -1.800,
            "wood", "미송 마루 · 무늬 양탄자",
            "포치 상부 발코니에 면한 중앙 응접실이다(본35 「應接室」, 37988 「應接間」). 1908년 사진 7.11의 1,500mm 목조 징두리판벽, 상부 다마스크 무늬 벽지, 무늬 양탄자, 식탁보 덮은 응접 탁자와 의자 4기, 벽면 소파를 반영했다.",
            "홍보실장실 (203)", "국가기록원 본35(應接室)·37988(應接間) · 《대한의원본관 실측조사보고서》 134쪽·사진 6.11·사진 7.11",
            furniture=[
                {"kind": "rug", "x": 0.0, "y": -4.30, "w": 3.90, "d": 3.60, "rot": 0},
                {"kind": "draped_table", "x": 0.0, "y": -4.40, "w": 1.95, "d": 1.15, "rot": 0},
                {"kind": "upholstered_chair", "x": -1.35, "y": -4.40, "w": 0.54, "d": 0.54, "rot": 1.57},
                {"kind": "upholstered_chair", "x": 1.35, "y": -4.40, "w": 0.54, "d": 0.54, "rot": -1.57},
                {"kind": "upholstered_chair", "x": -0.45, "y": -5.35, "w": 0.54, "d": 0.54, "rot": 0},
                {"kind": "upholstered_chair", "x": 0.45, "y": -5.35, "w": 0.54, "d": 0.54, "rot": 0},
                {"kind": "sofa", "x": -1.95, "y": -2.70, "w": 1.75, "d": 0.68, "rot": 1.57},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 사진 7.11 (1908 응접실) · 사진 6.11 (1,500mm 징두리판벽)",
        ),
        make_room(
            "f2_stair_e", 2, "core", "계단실", "", "계단실", "circulation",
            2.755, -6.380, 6.000, -0.050,
            "wood", "미송 마루",
            "1층에서 2층으로 이어지는 동측 목조 계단실이다(원도 실명 무표기).",
            "계단실 (213)", "국가기록원 본35·37988 · 본29 · A-008",
            label_pos=(4.38, -4.80),
        ),
        make_room(
            "f2_dining", 2, "south", "식당", "食堂", "식당", "support",
            6.000, -5.465, 15.215, -0.050,
            "wood", "미송 마루",
            "2층 남동측에 배치된 식당이다(본35·37988 「食堂」). 1908년 실내 사진이 없어 식탁 배치는 추정이다.",
            "의료기구전시실-2 (202)", "국가기록원 본35·37988 · A-008 · 《대한의원본관 실측조사보고서》 7.2절",
            furniture=[
                {"kind": "conf_table", "x": 8.95, "y": -2.75, "w": 2.70, "d": 1.05, "rot": 0},
                {"kind": "conf_table", "x": 12.50, "y": -2.75, "w": 2.70, "d": 1.05, "rot": 0},
            ],
        ),
        make_room(
            "f2_advisor", 2, "south", "고문실", "顧問室", "고문실", "admin",
            15.215, -7.265, 22.551, -0.050,
            "wood", "미송 마루 · 양탄자(추정)",
            "원장실과 좌우 대칭을 이루는 2층 동측 끝단 고문실이다(본35·37988 「顧問室」). 원장실과 대칭 구성으로 1,500mm 징두리판벽과 집무 가구를 추정 배치했다.",
            "의료기구전시실-1 (201)", "국가기록원 본35·37988 · A-008 · 이규철(2016) 21쪽",
            furniture=[
                {"kind": "rug", "x": 18.88, "y": -3.65, "w": 5.10, "d": 4.90, "rot": 0},
                {"kind": "rolltop_desk", "x": 16.20, "y": -3.80, "w": 1.05, "d": 1.90, "rot": 0},
                {"kind": "swivel_chair", "x": 17.35, "y": -3.80, "w": 0.60, "d": 0.60, "rot": -1.57},
                {"kind": "draped_table", "x": 19.75, "y": -3.30, "w": 1.40, "d": 1.20, "rot": 0},
            ],
        ),
        make_room(
            "f2_corridor", 2, "core", "복도", "", "복도", "circulation",
            -22.551, -0.050, 22.551, 2.650,
            "wood", "미송 마루",
            "동서로 관통하는 2층 중복도와 응접실 앞 중앙 홀이다(원도 실명 무표기).",
            "복도 (213)", "국가기록원 본35·37988 · A-008",
            label_pos=(-12.6, 1.30),
            extra_rects=[(-2.755, -1.800, 2.755, -0.050)],
        ),
        make_room(
            "f2_class_2", 2, "north", "교실", "敎室", "교실", "education",
            -22.551, 2.650, -12.300, 7.265,
            "wood", "미송 마루",
            "2층 북서측 끝단 교실이다(본35·37988 「敎室」). 840mm 징두리판벽과 212쪽 교실 사진의 목조 책걸상 배열을 반영했다.",
            "수장고 (206)", "국가기록원 본35·37988 · 《대한의원본관 실측조사보고서》 134쪽·212쪽 교실 사진",
            furniture=[
                {"kind": "lectern", "x": -21.20, "y": 4.95, "w": 0.65, "d": 1.30, "rot": 0},
                {"kind": "class_row", "x": -18.70, "y": 4.95, "w": 0.62, "d": 3.00, "rot": 0},
                {"kind": "class_row", "x": -16.90, "y": 4.95, "w": 0.62, "d": 3.00, "rot": 0},
                {"kind": "class_row", "x": -15.10, "y": 4.95, "w": 0.62, "d": 3.00, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 부록 212쪽 (1908 교실)",
        ),
        make_room(
            "f2_class_3", 2, "north", "교실", "敎室", "교실", "education",
            -12.300, 2.650, -6.100, 7.265,
            "wood", "미송 마루",
            "탈모실 서쪽에 맞닿은 북측 교실이다(본35·37988 「敎室」). 『대한의원 개원식 기념사진첩』(1908)에 내부 사진이 실려 있다.",
            "전시실-2 (207)", "국가기록원 본35·37988 · 《대한의원본관 실측조사보고서》 134쪽·212쪽 교실 사진 · 이규철(2016) 주 33",
            furniture=[
                {"kind": "lectern", "x": -11.15, "y": 4.95, "w": 0.60, "d": 1.25, "rot": 0},
                {"kind": "class_row", "x": -9.20, "y": 4.95, "w": 0.62, "d": 2.90, "rot": 0},
                {"kind": "class_row", "x": -7.65, "y": 4.95, "w": 0.62, "d": 2.90, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 부록 212쪽 (1908 교실)",
        ),
        make_room(
            "f2_cloak", 2, "north", "탈모실", "脫帽室", "탈모실", "support",
            -6.100, 2.650, -2.755, 7.265,
            "wood", "미송 마루",
            "의국 서쪽에 둔 외투·모자 보관실이다(본35·37988 「脫帽室」).",
            "준비실 (208)", "국가기록원 본35·37988 · 《대한의원본관 실측조사보고서》 134쪽·7.2절",
            furniture=[{"kind": "cabinet", "x": -5.30, "y": 4.95, "w": 0.48, "d": 2.75, "rot": 0}],
        ),
        make_room(
            "f2_doctors", 2, "north", "의국", "醫局", "의국", "admin",
            -2.755, 2.650, 2.755, 7.265,
            "wood", "미송 마루",
            "2층 북측 중앙의 의국이다(본35·37988 「醫局」). 1908년 사진 7.13의 840mm 징두리판벽, 북벽 대형 유리문 목조 책장, 무늬 식탁보를 덮은 중앙 탁자와 곡목 의자를 반영했다.",
            "사무실 (209)", "국가기록원 본35·37988 · 《대한의원본관 실측조사보고서》 134쪽·사진 7.13",
            furniture=[
                {"kind": "glass_cabinet", "x": -1.15, "y": 6.60, "w": 2.05, "d": 0.52, "rot": 0},
                {"kind": "glass_cabinet", "x": 1.15, "y": 6.60, "w": 2.05, "d": 0.52, "rot": 0},
                {"kind": "draped_table", "x": 0.0, "y": 4.55, "w": 2.25, "d": 1.35, "rot": 0},
                {"kind": "chair", "x": -1.45, "y": 4.55, "w": 0.48, "d": 0.48, "rot": 1.57},
                {"kind": "chair", "x": 1.45, "y": 4.55, "w": 0.48, "d": 0.48, "rot": -1.57},
                {"kind": "chair", "x": -0.55, "y": 3.55, "w": 0.48, "d": 0.48, "rot": 0},
                {"kind": "chair", "x": 0.55, "y": 3.55, "w": 0.48, "d": 0.48, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 사진 7.13 (1908 의국)",
        ),
        make_room(
            "f2_attendant", 2, "north", "급사실", "給仕室", "급사실", "support",
            2.755, 2.650, 6.150, 7.265,
            "wood", "미송 마루",
            "의국 동쪽에 배치한 급사 대기실이다(본35 「給仕室」, 37988 「給仕」). 2002년에는 화장실로 개조되었다.",
            "화장실 (210)", "국가기록원 본35(給仕室)·37988(給仕) · 《대한의원본관 실측조사보고서》 표 8.1",
            furniture=[{"kind": "desk", "x": 4.45, "y": 5.05, "w": 1.25, "d": 0.70, "rot": 0}],
        ),
        make_room(
            "f2_class_4", 2, "north", "교실", "敎室", "교실", "education",
            6.150, 2.650, 12.250, 7.265,
            "wood", "미송 마루",
            "급사실 동쪽의 2층 북측 교실이다(본35·37988 「敎室」).",
            "병원전시실-1 (211)", "국가기록원 본35·37988 · 《대한의원본관 실측조사보고서》 134쪽·212쪽 교실 사진",
            furniture=[
                {"kind": "lectern", "x": 7.30, "y": 4.95, "w": 0.60, "d": 1.25, "rot": 0},
                {"kind": "class_row", "x": 9.10, "y": 4.95, "w": 0.62, "d": 2.90, "rot": 0},
                {"kind": "class_row", "x": 10.65, "y": 4.95, "w": 0.62, "d": 2.90, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 부록 212쪽 (1908 교실)",
        ),
        make_room(
            "f2_class_5", 2, "north", "교실", "敎室", "교실", "education",
            12.250, 2.650, 22.551, 7.265,
            "wood", "미송 마루",
            "2층 북동측 끝단 교실이다(본35·37988 「敎室」).",
            "병원전시실-2 (212)", "국가기록원 본35·37988 · 《대한의원본관 실측조사보고서》 134쪽·212쪽 교실 사진",
            furniture=[
                {"kind": "lectern", "x": 13.60, "y": 4.95, "w": 0.65, "d": 1.30, "rot": 0},
                {"kind": "class_row", "x": 16.00, "y": 4.95, "w": 0.62, "d": 3.00, "rot": 0},
                {"kind": "class_row", "x": 17.80, "y": 4.95, "w": 0.62, "d": 3.00, "rot": 0},
                {"kind": "class_row", "x": 19.60, "y": 4.95, "w": 0.62, "d": 3.00, "rot": 0},
            ],
            photo_ref="《대한의원본관 실측조사보고서》 부록 212쪽 (1908 교실)",
        ),
    ]

    validate_floor_rooms(2, rooms)
    return {
        "floor": 2,
        "title": "2층 — 원장실 · 고문실 · 응접실 · 의국 · 교실(5)",
        "floorZ": 6.100,
        "cutHeight": 2.650,  # 6.100 + 2.650 = 8.750m
        "ceilingZ": 10.668,
        "walls": walls,
        "rooms": rooms,
        "columns": [],
        "stairs": [
            {"id": "stair_2f_w", "x0": -5.80, "x1": -3.00, "y0": -5.80, "y1": -0.35, "z0": 3.55, "z1": 6.10, "side": "west", "mode": "upper2f"},
            {"id": "stair_2f_e", "x0": 3.00, "x1": 5.80, "y0": -5.80, "y1": -0.35, "z0": 3.55, "z1": 6.10, "side": "east", "mode": "upper2f"},
        ],
    }


def main():
    data = {
        "schemaVersion": "1.1.0",
        "buildingId": "daehan_main",
        "era": 1,
        "title": "1기(1908) 대한의원 본관 1·2층 내부",
        "subtitle": "국가기록원 본35·본36·37988 원도 · 1908 사진첩 · 2002 실측 CAD",
        "transform": {
            "originX": 0.90,
            "originZ": -4.65,
            "rotationY": 0.0079,
            "groundYDefault": 52.25,
        },
        "footprint": {
            "sections": [
                [-22.90, -15.22, -7.55, 7.60],
                [-15.22, -6.00, -5.73, 7.60],
                [-6.00, -3.00, -6.68, 7.60],
                [-3.00, 3.00, -7.10, 7.60],
                [3.00, 6.00, -6.68, 7.60],
                [6.00, 15.22, -5.73, 7.60],
                [15.22, 22.90, -7.55, 7.60],
            ],
            "porch": [-2.94, 2.94, -10.35, -7.12],
        },
        "categories": {
            "clinical": {"label": "진료·수술·시험", "color": "#5ea698"},
            "waiting": {"label": "환자·약취 공소", "color": "#d49a52"},
            "admin": {"label": "원장·고문·의국·행정·수부", "color": "#c96f5b"},
            "education": {"label": "교실 (5실)", "color": "#6f93c9"},
            "support": {"label": "식당·탈모·예비·급사·휴대품", "color": "#a284b5"},
            "circulation": {"label": "현관·복도·계단·출입구", "color": "#8e969d"},
        },
        "floors": [build_floor1(), build_floor2()],
        "notes": [
            "모든 실명은 국가기록원 소장 1906～1908년 원도(본36 0000037752 · 본35 0000037751 · 0000037988)의 표기를 원문 그대로 따랐다(攜帶品置場·受付·自費患者控所·藥取控所·醫藥者直室·男人控所·婦人控所·脫帽室·給仕室 등).",
            "벽체 축선(①~⑧ 45.102m × A~E 14.530m)과 표고(1층 +0.816m, 2층 +6.100m)는 문화재청 실측조사보고서(2002) 도면 A-007·A-008·A-022를 따랐고, 회계구 3연(본28)·약도구 3연(본33)·수부/하족물입구(본30)·계단 하부 문(본29)은 국가기록원 상세도를 반영했다.",
            "바닥 재료(수술실 대리석, 외과·현관 시멘트, 그 밖의 실 미송 마루)는 『건축소사업개요 제1차』(1909) 기록을, 실내 벽면 마감(2층 원장실·응접실 1,500mm / 기타 2층 실 840mm 목조 징두리판벽, 응접실 상부 무늬 벽지, 수술실 1.5m 위생 하벽, 상부 회반죽)은 보고서 134·193쪽과 1908년 『대한의원 개원식 기념사진첩』 사진 7.1～7.13·212쪽 교실 사진을 반영했다.",
            "수술실·외과·안과·내과·이비인후과·시험실·부인과·원장실·응접실·의국·교실의 집기·양탄자는 1908년 실내 촬영 사진을 바탕으로 구성했고, 사진이 남지 않은 실(식당·고문실·공소·회계실·사무실 등)의 가구와 색조·패턴 세부는 용도 추정이다.",
        ],
        "sources": [
            "국가기록원, 대한의원 본관 설계도 원본 — 본36(0000037752)·본35(0000037751)·0000037988·본11·본28·본29·본30·본33·본37",
            "문화재청, 《대한의원본관 실측조사보고서》(2002) — 133～136쪽 6.3절, 184～186·212쪽 1908년 실내 사진(사진 7.1～7.13·교실), 189～195쪽 8장, 도면 A-007·A-008·A-022",
            "이규철(2016), 「대한의원 본관의 건축 과정과 건축 계획적 특성」, 『의사학』 25(1) · 탁지부 건축소 『建築所事業槪要 第一次』(1909), 45～47쪽",
        ],
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    f1_n = len(data["floors"][0]["rooms"])
    f2_n = len(data["floors"][1]["rooms"])
    w1_n = len(data["floors"][0]["walls"])
    w2_n = len(data["floors"][1]["walls"])
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes) — 1F: {f1_n} rooms / {w1_n} walls, 2F: {f2_n} rooms / {w2_n} walls")


if __name__ == "__main__":
    main()
