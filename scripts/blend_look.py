#!/usr/bin/env python3
"""블렌더 원본 파일(blender/<id>.blend)을 고치기 전과 고친 뒤에 같은 각도로 찍고, 무엇이 달라졌는지 견준다.

무엇을 막는가: 만든 모델의 지금 모습을 보지 않고 제작 스크립트로 처음부터 다시 만드는 것,
  고치라고 하신 곳이 아닌 곳이 함께 바뀐 것을 모르고 넘기는 것.
못 막는가: 그림을 열지 않는 것, 자료와 다른 모양을 같다고 보는 것(자료 대조는 블렌더_지시문_합격기준.md 5절).

쓰는 법:
  python3 scripts/blend_look.py before <모델 id>     # 고치기 전: 원본 사본·그림 6장·수치를 out/blend_look/<id>/before/ 에 저장
  (원본 파일을 열어 고치고 저장한다)
  python3 scripts/blend_look.py after <모델 id>      # 고친 뒤: 같은 카메라로 찍고 전후를 나란히 붙인 그림과 달라진 것 표를 만듦
  python3 scripts/blend_look.py restore <모델 id>    # 고치기 전 원본으로 되돌림

before 는 이미 있으면 덮어쓰지 않는다. 새로 고치기를 시작할 때만 --new 를 붙인다.
앞 회차는 archive_rounds.py 가 구글 드라이브로 옮기고 원래 자리에 링크를 남긴다. 시도가 닫혀 이미 옮겨진 회차 뒤에는 --new 없이 before 를 돌려도 새 회차로 시작한다.
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile

import archive_rounds

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MASTER = os.path.join(BASE, "blender/master_models.json")
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
VIEWS = ["front", "back", "left", "right", "top", "oblique"]

HELPER = r"""
import bpy, json, math, sys
from mathutils import Vector
cfg = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
sc = bpy.context.scene
objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("Studio")]
for o in bpy.data.objects:
    if o.type == "LIGHT" or (o.type == "MESH" and o not in objs):
        o.hide_render = True
dg = bpy.context.evaluated_depsgraph_get()
stats = {}
lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
for o in objs:
    ev = o.evaluated_get(dg); me = ev.to_mesh(); mw = o.matrix_world
    co = [mw @ v.co for v in me.vertices]
    olo = [round(min(c[i] for c in co), 3) for i in range(3)] if co else None
    ohi = [round(max(c[i] for c in co), 3) for i in range(3)] if co else None
    for c in co:
        for i in range(3):
            lo[i], hi[i] = min(lo[i], c[i]), max(hi[i], c[i])
    per = {}
    for p in me.polygons:
        m = o.material_slots[p.material_index].material if p.material_index < len(o.material_slots) else None
        k = m.name if m else "(없음)"
        a = per.setdefault(k, [0, 0.0]); a[0] += 1; a[1] += p.area
    stats[o.name] = {"verts": len(me.vertices), "faces": len(me.polygons), "min": olo, "max": ohi,
                     "materials": {k: {"faces": v[0], "area": round(v[1], 1)} for k, v in sorted(per.items())}}
    ev.to_mesh_clear()
box = cfg.get("box") or [list(lo), list(hi)]
lo, hi = Vector(box[0]), Vector(box[1])
c, size = (lo + hi) / 2, hi - lo
r = size.length / 2
cam = bpy.data.objects.new("LookCam", bpy.data.cameras.new("LookCam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.clip_end = r * 20 + 100
sun = bpy.data.objects.new("LookSun", bpy.data.lights.new("LookSun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 3.0; sun.rotation_euler = (math.radians(50), 0, math.radians(35))
w = bpy.data.worlds.new("LookWorld"); sc.world = w; w.use_nodes = True
bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
if bg:
    bg.inputs[0].default_value = (0.75, 0.8, 0.88, 1); bg.inputs[1].default_value = 0.7
eng = [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items]
sc.render.engine = next(e for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES") if e in eng)
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1600, 1100, 100
sc.render.image_settings.file_format = "PNG"
asp = 1600 / 1100
D = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (-1, 0, 0), "right": (1, 0, 0), "top": (0, 0, 1), "oblique": (0.75, -1, 0.7)}
for name in cfg["views"]:
    d = Vector(D[name]).normalized()
    cam.location = c + d * (r * 3 + 10)
    q = (-d).to_track_quat("-Z", "Y"); cam.rotation_euler = q.to_euler()
    ax, ay = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0))
    ew = sum(abs(ax[i]) * size[i] for i in range(3)); eh = sum(abs(ay[i]) * size[i] for i in range(3))
    cam.data.ortho_scale = max(ew, eh * asp, 1.0) * 1.08
    sc.render.filepath = cfg["out"] + "/" + name + ".png"
    bpy.ops.render.render(write_still=True)
json.dump({"box": [list(lo), list(hi)], "objects": stats}, open(cfg["out"] + "/stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
"""


def blend_of(mid):
    with open(MASTER, encoding="utf-8") as f:
        m = json.load(f)["models"].get(mid)
    if not m:
        sys.exit(f"blender/master_models.json 에 {mid} 가 없다. 일괄 제작 모델이면 원본 파일을 먼저 만들어 blend_export.py --register 로 올린다.")
    return os.path.join(BASE, m["blend"])


def shoot(blend, out, box=None):
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        cfg, py = os.path.join(t, "cfg.json"), os.path.join(t, "look.py")
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump({"out": out, "views": VIEWS, "box": box}, f)
        with open(py, "w", encoding="utf-8") as f:
            f.write(HELPER)
        r = subprocess.run([BLENDER, "--background", blend, "--python-exit-code", "1", "--python", py, "--", cfg],
                           capture_output=True, text=True, timeout=900)
    lack = [v for v in VIEWS if not os.path.exists(os.path.join(out, v + ".png"))]
    if r.returncode or lack or not os.path.exists(os.path.join(out, "stats.json")):
        sys.exit(f"그림을 찍지 못했다({lack}):\n{(r.stderr or r.stdout)[-1500:]}")
    with open(os.path.join(out, "stats.json"), encoding="utf-8") as f:
        return json.load(f)


def diff_rows(a, b):
    rows = []
    for n in sorted(set(a) | set(b)):
        if n not in a or n not in b:
            rows.append((n, "부분", "없음" if n not in a else "있음", "없음" if n not in b else "있음"))
            continue
        for k, label in (("verts", "꼭짓점 수"), ("faces", "면 수"), ("min", "경계 최소"), ("max", "경계 최대")):
            if a[n][k] != b[n][k]:
                rows.append((n, label, a[n][k], b[n][k]))
        for m in sorted(set(a[n]["materials"]) | set(b[n]["materials"])):
            x, y = a[n]["materials"].get(m), b[n]["materials"].get(m)
            if x != y:
                f = lambda v: "없음" if v is None else f"{v['faces']}면 {v['area']}㎡"  # noqa: E731
                rows.append((n, f"재질 {m}", f(x), f(y)))
    return rows


def pair_images(d):
    from PIL import Image, ImageChops

    changed = []
    for v in VIEWS:
        a, b = (Image.open(os.path.join(d, s, v + ".png")).convert("RGB") for s in ("before", "after"))
        mask = ImageChops.difference(a, b).convert("L").point(lambda x: 255 if x > 12 else 0)
        pct = round(100.0 * mask.histogram()[255] / (a.width * a.height), 2)
        box = mask.getbbox()
        sheet = Image.new("RGB", (a.width * 2 + 20, a.height), "white")
        sheet.paste(a, (0, 0))
        sheet.paste(b, (a.width + 20, 0))
        sheet.save(os.path.join(d, f"pair_{v}.png"))
        changed.append((v, pct, box))
    return changed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["before", "after", "restore"])
    ap.add_argument("id")
    ap.add_argument("--new", action="store_true", help="새로 고치기를 시작한다(앞의 before 를 날짜 폴더로 옮김)")
    a = ap.parse_args()
    blend, d = blend_of(a.id), os.path.join(BASE, "out/blend_look", a.id)
    bdir, adir = os.path.join(d, "before"), os.path.join(d, "after")
    copy = os.path.join(bdir, "원본.blend")
    if a.cmd == "before":
        if os.path.lexists(d) and (os.path.islink(d) or os.path.exists(copy)):
            if not a.new and not os.path.islink(d):
                sys.exit(f"이미 있다: {bdir}. 이어서 고치는 중이면 그대로 쓰고, 새로 시작하면 --new 를 붙인다.")
            os.rename(d, d + "_" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        shoot(blend, bdir)
        shutil.copy2(blend, copy)
        print(f"저장함: {bdir}\n먼저 열 그림: " + ", ".join(v + ".png" for v in VIEWS))
        archive_rounds.archive(BASE)
        return
    if os.path.islink(d) and not os.path.exists(d):
        sys.exit(f"이 회차는 끝나서 드라이브로 옮겨졌고 지금 드라이브 폴더를 열 수 없다: {os.readlink(d)}")
    if os.path.islink(d) and a.cmd == "after":
        sys.exit("이 회차는 끝나서 드라이브로 옮겨졌다. 새로 고치려면 before 를 먼저 돌린다.")
    if not os.path.exists(copy):
        sys.exit("고치기 전 저장이 없다. 고치기 전에 before 를 먼저 돌린다.")
    if a.cmd == "restore":
        shutil.copy2(copy, blend)
        print(f"되돌림: {os.path.relpath(blend, BASE)}")
        return
    with open(os.path.join(bdir, "stats.json"), encoding="utf-8") as f:
        old = json.load(f)
    new = shoot(blend, adir, box=old["box"])
    rows, views = diff_rows(old["objects"], new["objects"]), pair_images(d)
    out = ["| 부분 | 달라진 것 | 고치기 전 | 고친 뒤 |", "|---|---|---|---|"]
    out += [f"| {n} | {k} | {x} | {y} |" for n, k, x, y in rows] or ["| - | 수치로 달라진 것 없음 | - | - |"]
    names = sorted(new["objects"])
    out += ["", f"표에 없는 부분은 꼭짓점 수·면 수·경계 상자(놓인 곳과 크기)·재질이 고치기 전과 같다. 견준 부분 {len(names)}개: " + ", ".join(names)]
    out += ["", "| 각도 | 달라진 화소(%) | 달라진 범위(x0, y0, x1, y1) | 나란히 붙인 그림 |", "|---|---|---|---|"]
    out += [f"| {v} | {p} | {b or '-'} | {os.path.relpath(os.path.join(d, f'pair_{v}.png'), BASE)} |" for v, p, b in views]
    with open(os.path.join(d, "전후비교.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
