"""도로 중심선 JSON을 시대 고지도 텍스처 위에 그려 확인용 그림을 만듭니다.

사용: python3 scripts/early_roads/overlay.py <지도키> <도로JSON> <x0> <z0> <x1> <z1> <출력.jpg> [배율 px/m]
지도키: 1908_blueprint, 1913_cadastral, 1916_site, 1922_topo, 1936_parcel
좌표: 뷰어 월드 좌표(m, X 동쪽+, Z 남쪽+). 지도 텍스처 3200x1760px = 1600x880m, 원점 x=-480, z=-440.
"""
import json, math, sys
from PIL import Image, ImageDraw, ImageFont

KIND_COLOR = {"primary": (255, 0, 0), "secondary": (255, 110, 0), "tertiary": (230, 0, 200),
              "residential": (0, 90, 255), "service": (0, 170, 255), "path": (0, 170, 0), "stream": (0, 200, 200)}

def main():
    k, path = sys.argv[1], sys.argv[2]
    x0, z0, x1, z1 = map(float, sys.argv[3:7])
    out = sys.argv[7]
    sc = float(sys.argv[8]) if len(sys.argv) > 8 else 1.5
    im = Image.open(f"viewer/assets/maps/map_{k}.jpg").convert("RGB")
    box = tuple(int(v) for v in ((x0 + 480) * 2, (z0 + 440) * 2, (x1 + 480) * 2, (z1 + 440) * 2))
    W, H = int((x1 - x0) * sc), int((z1 - z0) * sc)
    c = im.crop(box).resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(c, "RGBA")
    f = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 12)
    g = 50
    for x in range(int(math.ceil(x0 / g) * g), int(x1) + 1, g):
        px = (x - x0) * sc
        d.line([(px, 0), (px, H)], fill=(120, 120, 120, 110), width=1)
        d.text((px + 2, 2), str(x), fill=(90, 90, 90), font=f)
    for z in range(int(math.ceil(z0 / g) * g), int(z1) + 1, g):
        py = (z - z0) * sc
        d.line([(0, py), (W, py)], fill=(120, 120, 120, 110), width=1)
        d.text((2, py + 2), str(z), fill=(90, 90, 90), font=f)
    data = json.load(open(path, encoding="utf-8"))
    items = data.get("roads", []) + [dict(s, kind="stream") for s in data.get("streams", [])]
    for r in items:
        pts = [((x - x0) * sc, (z - z0) * sc) for x, z in r["pts"]]
        col = KIND_COLOR.get(r.get("kind"), (255, 0, 0))
        wpx = max(2, int(float(r.get("width", 4)) * sc * 0.35))
        d.line(pts, fill=col + (150,), width=wpx)
        for p in pts:
            d.ellipse([p[0] - 2, p[1] - 2, p[0] + 2, p[1] + 2], fill=col + (230,))
        mid = pts[len(pts) // 2]
        d.text((mid[0] + 3, mid[1] + 3), r["id"].split("_", 1)[-1][:18], fill=col, font=f)
    c.save(out, quality=88)

if __name__ == "__main__":
    main()
