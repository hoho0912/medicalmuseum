#!/usr/bin/env python3
"""
Generate seamless high-resolution PBR textures (Albedo, Normal, Roughness)
and architectural graphics (Clock Dial, 大韓醫院 Signboard Plaque)
for the Blender precision model of Daehan Uiwon Main Hall (1908).
Pure Pillow implementation (no numpy required).
"""
import math
import os
import random
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")
os.makedirs(OUT_DIR, exist_ok=True)


def clamp(v: float, lo: int = 0, hi: int = 255) -> int:
    return lo if v < lo else (hi if v > hi else int(v))


def height_to_normal(height_img: Image.Image, strength: float = 3.0) -> Image.Image:
    """Convert an 'L' mode tileable height image into an OpenGL tangent-space RGB normal map."""
    w, h = height_img.size
    src = height_img.tobytes()
    out = bytearray(w * h * 3)
    s_half = 0.5 * strength / 255.0

    for y in range(h):
        ym = ((y - 1) % h) * w
        yc = y * w
        yp = ((y + 1) % h) * w
        row_out = yc * 3
        for x in range(w):
            xm = (x - 1) % w
            xp = (x + 1) % w
            gx = (src[yc + xp] - src[yc + xm]) * s_half
            gy = (src[yp + x] - src[ym + x]) * s_half
            nx = -gx
            ny = gy
            nz = 1.0
            inv_len = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
            idx = row_out + x * 3
            out[idx] = clamp((nx * inv_len * 0.5 + 0.5) * 255.0)
            out[idx + 1] = clamp((ny * inv_len * 0.5 + 0.5) * 255.0)
            out[idx + 2] = clamp((nz * inv_len * 0.5 + 0.5) * 255.0)

    return Image.frombytes("RGB", (w, h), bytes(out))


def add_grain_rgb(img: Image.Image, amp: float, seed: int) -> Image.Image:
    rng = random.Random(seed)
    w, h = img.size
    data = bytearray(img.tobytes())
    # Precompute small repeatable noise tile for fast realistic grain
    tw = 128
    noise_tile = [int(rng.gauss(0, amp)) for _ in range(tw * tw)]
    for y in range(h):
        nt_row = (y % tw) * tw
        row_base = y * w * 3
        for x in range(w):
            d = noise_tile[nt_row + ((x + y * 7) % tw)]
            i = row_base + x * 3
            r = data[i] + d
            g = data[i + 1] + d
            b = data[i + 2] + d
            data[i] = 0 if r < 0 else (255 if r > 255 else r)
            data[i + 1] = 0 if g < 0 else (255 if g > 255 else g)
            data[i + 2] = 0 if b < 0 else (255 if b > 255 else b)
    return Image.frombytes("RGB", (w, h), bytes(data))


def generate_brick_pbr(
    prefix: str,
    size: int,
    base_rgb: tuple,
    var_rgb: tuple,
    mortar_rgb: tuple,
    rows: int = 24,
    normal_strength: float = 4.5,
    seed: int = 1908,
):
    """Seamless Flemish-bond (alternating stretcher + header) brick Albedo/Normal/Roughness."""
    rng = random.Random(seed)
    albedo = Image.new("RGB", (size, size), mortar_rgb)
    height = Image.new("L", (size, size), 32)
    rough = Image.new("L", (size, size), 238)

    d_alb = ImageDraw.Draw(albedo)
    d_h = ImageDraw.Draw(height)
    d_r = ImageDraw.Draw(rough)

    row_h = size / rows
    mortar_v = max(2, int(round(row_h * 0.13)))
    mortar_h = max(2, int(round(row_h * 0.11)))

    n_units = max(4, int(round(size / (row_h * 3.4))))
    unit_w = size / n_units
    stretcher_w = unit_w * (2.0 / 3.0)
    header_w = unit_w * (1.0 / 3.0)

    for r in range(rows):
        y0 = int(round(r * row_h))
        y1 = int(round((r + 1) * row_h)) - mortar_v
        if y1 <= y0:
            continue
        x_shift = (unit_w * 0.5) if (r % 2 == 1) else 0.0
        for u in range(n_units + 2):
            for kind, bx_rel, bw in ((0, 0.0, stretcher_w), (1, stretcher_w, header_w)):
                bx0 = int(round(u * unit_w + bx_rel - x_shift))
                bx1 = int(round(u * unit_w + bx_rel + bw - x_shift)) - mortar_h
                col = [
                    clamp(base_rgb[c] + rng.gauss(0.0, var_rgb[c]))
                    for c in range(3)
                ]
                if kind == 1 and rng.random() < 0.35:
                    col = [clamp(col[0] - 11), clamp(col[1] - 7), clamp(col[2] - 5)]
                bh = clamp(202 + rng.uniform(-18, 22))
                br = clamp(204 + rng.uniform(-14, 18))

                # Draw wrapped horizontally across tile seam
                for offset in (-size, 0, size):
                    x0 = bx0 + offset
                    x1 = bx1 + offset
                    if x1 < 0 or x0 >= size:
                        continue
                    d_alb.rectangle((x0, y0, x1, y1), fill=tuple(col))
                    d_h.rectangle((x0, y0, x1, y1), fill=bh)
                    d_r.rectangle((x0, y0, x1, y1), fill=br)

    albedo = add_grain_rgb(albedo, amp=6.0, seed=seed + 11)
    h_smooth = height.filter(ImageFilter.GaussianBlur(0.9))

    albedo.save(os.path.join(OUT_DIR, f"{prefix}_albedo.png"))
    height_to_normal(h_smooth, strength=normal_strength).save(os.path.join(OUT_DIR, f"{prefix}_normal.png"))
    rough.save(os.path.join(OUT_DIR, f"{prefix}_roughness.png"))


def generate_granite_pbr(size: int = 512, seed: int = 2025):
    """Dressed Seoul light warm granite with subtle ashlar joints and mineral speckle."""
    rng = random.Random(seed)
    albedo = Image.new("RGB", (size, size), (206, 198, 184))
    height = Image.new("L", (size, size), 192)
    rough = Image.new("L", (size, size), 192)

    d_alb = ImageDraw.Draw(albedo)
    d_h = ImageDraw.Draw(height)

    rows = 4
    rh = size // rows
    for r in range(rows):
        y = r * rh
        shift = (size // 4) if (r % 2 == 1) else 0
        for c in range(2):
            bx0 = (c * (size // 2) + shift) % size
            bx1 = bx0 + size // 2
            dv = int(rng.uniform(-6, 6))
            col = (clamp(206 + dv), clamp(198 + dv), clamp(184 + dv))
            for off in (-size, 0):
                d_alb.rectangle((bx0 + off + 2, y + 2, bx1 + off - 1, y + rh - 1), fill=col)
            # Ashlar joints
            for off in (-size, 0):
                d_alb.rectangle((bx0 + off, y, bx0 + off + 2, y + rh), fill=(176, 170, 160))
                d_h.rectangle((bx0 + off, y, bx0 + off + 2, y + rh), fill=78)
        d_alb.rectangle((0, y, size, y + 2), fill=(174, 168, 158))
        d_h.rectangle((0, y, size, y + 2), fill=72)

    # Mineral biotite & quartz granite speckle
    px = albedo.load()
    rpx = rough.load()
    for y in range(size):
        for x in range(size):
            rv = rng.random()
            r0, g0, b0 = px[x, y]
            if rv < 0.08:
                px[x, y] = (clamp(r0 - 34), clamp(g0 - 34), clamp(b0 - 32))
                rpx[x, y] = 212
            elif rv < 0.15:
                px[x, y] = (clamp(r0 + 16), clamp(g0 + 16), clamp(b0 + 15))
                rpx[x, y] = 162
            else:
                d = int(rng.gauss(0, 4.5))
                px[x, y] = (clamp(r0 + d), clamp(g0 + d), clamp(b0 + d))

    h_smooth = height.filter(ImageFilter.GaussianBlur(0.8))
    albedo.save(os.path.join(OUT_DIR, "granite_albedo.png"))
    height_to_normal(h_smooth, strength=2.8).save(os.path.join(OUT_DIR, "granite_normal.png"))
    rough.save(os.path.join(OUT_DIR, "granite_roughness.png"))


def generate_copper_roof_pbr(size: int = 512, seams: int = 12, seed: int = 2001):
    """Weathered dark architectural bronze/copper standing-seam roofing (2001 restoration)."""
    rng = random.Random(seed)
    albedo = Image.new("RGB", (size, size), (52, 44, 39))
    height = Image.new("L", (size, size), 76)
    rough = Image.new("L", (size, size), 124)

    d_alb = ImageDraw.Draw(albedo)
    d_h = ImageDraw.Draw(height)
    d_r = ImageDraw.Draw(rough)

    step = size / seams
    for s in range(seams):
        x0 = int(round(s * step))
        x1 = int(round((s + 1) * step))
        dv = int(rng.uniform(-4, 4))
        pcol = (clamp(52 + dv), clamp(44 + dv), clamp(39 + dv))
        d_alb.rectangle((x0, 0, x1, size), fill=pcol)
        d_r.rectangle((x0, 0, x1, size), fill=clamp(124 + rng.uniform(-10, 12)))

        # Crisp standing-seam raised rib profile
        for dx, hv, mult, rv in (
            (-2, 140, 0.88, 132),
            (-1, 240, 1.18, 96),
            (0, 250, 1.24, 92),
            (1, 185, 0.94, 118),
            (2, 95, 0.80, 142),
        ):
            xi = (x0 + dx) % size
            rc = (clamp(pcol[0] * mult), clamp(pcol[1] * mult), clamp(pcol[2] * mult))
            d_alb.line([(xi, 0), (xi, size)], fill=rc)
            d_h.line([(xi, 0), (xi, size)], fill=hv)
            d_r.line([(xi, 0), (xi, size)], fill=rv)

    # Horizontal seam line
    hy = size // 2
    d_alb.rectangle((0, hy, size, hy + 1), fill=(58, 50, 45))
    d_h.rectangle((0, hy, size, hy + 1), fill=118)

    albedo = add_grain_rgb(albedo, amp=3.5, seed=seed + 7)
    h_smooth = height.filter(ImageFilter.GaussianBlur(0.6))
    albedo.save(os.path.join(OUT_DIR, "copper_roof_albedo.png"))
    height_to_normal(h_smooth, strength=5.0).save(os.path.join(OUT_DIR, "copper_roof_normal.png"))
    rough.save(os.path.join(OUT_DIR, "copper_roof_roughness.png"))


def generate_white_plaster_pbr(size: int = 512, seed: int = 1909):
    """Bright warm off-white plaster / painted stone for upper clock tower pavilion."""
    albedo = Image.new("RGB", (size, size), (244, 240, 232))
    albedo = add_grain_rgb(albedo, amp=3.5, seed=seed)
    height = Image.new("L", (size, size), 128)
    rng = random.Random(seed)
    px = height.load()
    for y in range(size):
        for x in range(size):
            px[x, y] = clamp(128 + rng.gauss(0, 8))
    h_smooth = height.filter(ImageFilter.GaussianBlur(1.2))
    albedo.save(os.path.join(OUT_DIR, "white_plaster_albedo.png"))
    height_to_normal(h_smooth, strength=1.5).save(os.path.join(OUT_DIR, "white_plaster_normal.png"))


def find_font(candidates, size):
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def generate_clock_face(size: int = 1024):
    """Authentic 1908 Daehan Uiwon circular clock dial with Roman numerals & ornate hands."""
    img = Image.new("RGB", (size, size), (246, 242, 232))
    draw = ImageDraw.Draw(img)
    cx = cy = size // 2
    r_outer = int(size * 0.485)

    draw.ellipse((cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer), fill=(54, 48, 43))
    r_bezel = int(size * 0.448)
    draw.ellipse((cx - r_bezel, cy - r_bezel, cx + r_bezel, cy + r_bezel), fill=(250, 247, 238))

    r_t1 = int(size * 0.422)
    r_t2 = int(size * 0.390)
    draw.ellipse((cx - r_t1, cy - r_t1, cx + r_t1, cy + r_t1), outline=(34, 32, 30), width=6)
    draw.ellipse((cx - r_t2, cy - r_t2, cx + r_t2, cy + r_t2), outline=(34, 32, 30), width=4)

    for m in range(60):
        ang = math.radians(m * 6 - 90)
        w = 10 if (m % 5 == 0) else 4
        p1 = (cx + math.cos(ang) * r_t2, cy + math.sin(ang) * r_t2)
        p2 = (cx + math.cos(ang) * r_t1, cy + math.sin(ang) * r_t1)
        draw.line([p1, p2], fill=(16, 15, 14), width=w)

    numerals = ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
    font = find_font(
        [
            "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
            "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
            "/System/Library/Fonts/Times.ttc",
        ],
        int(size * 0.102),
    )
    r_num = size * 0.305
    for i, num in enumerate(numerals):
        ang = math.radians(i * 30 - 90)
        nx = cx + math.cos(ang) * r_num
        ny = cy + math.sin(ang) * r_num
        bbox = draw.textbbox((0, 0), num, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((nx - tw / 2, ny - th / 2 - bbox[1] * 0.35), num, fill=(14, 13, 12), font=font)

    r_in = int(size * 0.205)
    draw.ellipse((cx - r_in, cy - r_in, cx + r_in, cy + r_in), outline=(125, 116, 100), width=4)

    def draw_hand(deg_from_top, length, width_base, tail=0.15):
        ang = math.radians(deg_from_top - 90)
        perp = ang + math.pi / 2
        tip = (cx + math.cos(ang) * length, cy + math.sin(ang) * length)
        back = (cx - math.cos(ang) * (length * tail), cy - math.sin(ang) * (length * tail))
        l_pt = (cx + math.cos(perp) * width_base, cy + math.sin(perp) * width_base)
        r_pt = (cx - math.cos(perp) * width_base, cy - math.sin(perp) * width_base)
        draw.polygon([back, l_pt, tip, r_pt], fill=(14, 13, 12))
        sr = width_base * 1.55
        sx = cx + math.cos(ang) * (length * 0.70)
        sy = cy + math.sin(ang) * (length * 0.70)
        draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(14, 13, 12))

    draw_hand(305, size * 0.265, size * 0.023)
    draw_hand(60, size * 0.375, size * 0.017)

    r_boss = int(size * 0.028)
    draw.ellipse((cx - r_boss, cy - r_boss, cx + r_boss, cy + r_boss), fill=(36, 33, 30), outline=(185, 156, 94), width=4)
    img.save(os.path.join(OUT_DIR, "clock_face.png"))


def generate_plaque():
    """Authentic historic Daehan Uiwon signboard plaque: '院 醫 韓 大' (right-to-left traditional order)."""
    w, h = 1024, 288
    img = Image.new("RGB", (w, h), (38, 34, 30))
    img = add_grain_rgb(img, amp=3.0, seed=1908)
    draw = ImageDraw.Draw(img)

    draw.rectangle((8, 8, w - 9, h - 9), outline=(198, 180, 136), width=10)
    draw.rectangle((24, 24, w - 25, h - 25), outline=(128, 114, 86), width=4)

    font = find_font(
        [
            "/System/Library/Fonts/Supplemental/AppleMyungjo.ttf",
            "/System/Library/Fonts/Supplemental/Songti.ttc",
            "/System/Library/Fonts/STHeiti Medium.ttc",
        ],
        158,
    )
    chars = ["院", "醫", "韓", "大"]
    xs = [165, 395, 625, 855]
    for ch, x in zip(chars, xs):
        bbox = draw.textbbox((0, 0), ch, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((x - tw / 2 + 3, h / 2 - th / 2 - bbox[1] * 0.45 + 3), ch, fill=(12, 10, 8), font=font)
        draw.text((x - tw / 2, h / 2 - th / 2 - bbox[1] * 0.45), ch, fill=(240, 226, 188), font=font)

    img.save(os.path.join(OUT_DIR, "plaque_daehan.png"))


def generate_clapboard_pbr(size: int = 512, boards: int = 16, seed: int = 1908):
    """Pale cool-white horizontal wooden clapboard siding (1908 Gongup Jeonsupso Main Hall)."""
    rng = random.Random(seed)
    albedo = Image.new("RGB", (size, size), (218, 223, 230))
    height = Image.new("L", (size, size), 160)
    rough = Image.new("L", (size, size), 158)

    d_alb = ImageDraw.Draw(albedo)
    d_h = ImageDraw.Draw(height)
    d_r = ImageDraw.Draw(rough)

    bh = size / boards
    for i in range(boards):
        y0 = int(round(i * bh))
        y1 = int(round((i + 1) * bh))
        dv = int(rng.uniform(-4, 4))
        # Tapered clapboard shading: lighter at top, crisp overlap shadow at bottom edge
        for y in range(y0, min(size, y1)):
            t = (y - y0) / max(1.0, (y1 - y0))
            if y >= y1 - 3:
                col = (clamp(150 + dv), clamp(156 + dv), clamp(164 + dv))
                hv = 42
                rv = 195
            else:
                shade = 1.0 - t * 0.06
                col = (clamp((220 + dv) * shade), clamp((225 + dv) * shade), clamp((232 + dv) * shade))
                hv = clamp(120 + t * 115)
                rv = clamp(150 + dv)
            d_alb.line([(0, y), (size, y)], fill=col)
            d_h.line([(0, y), (size, y)], fill=hv)
            d_r.line([(0, y), (size, y)], fill=rv)

    albedo = add_grain_rgb(albedo, amp=2.8, seed=seed + 3)
    h_smooth = height.filter(ImageFilter.GaussianBlur(0.7))
    albedo.save(os.path.join(OUT_DIR, "clapboard_white_albedo.png"))
    height_to_normal(h_smooth, strength=4.2).save(os.path.join(OUT_DIR, "clapboard_white_normal.png"))
    rough.save(os.path.join(OUT_DIR, "clapboard_white_roughness.png"))


def generate_giwa_pbr(size: int = 512, cols: int = 12, rows: int = 14, seed: int = 1776):
    """Authentic dry unglazed Korean earthenware clay giwa roof tiles (matte, dusty charcoal-clay)."""
    rng = random.Random(seed)
    albedo = Image.new("RGB", (size, size), (64, 65, 68))
    height = Image.new("L", (size, size), 120)
    rough = Image.new("L", (size, size), 242)

    px_a = albedo.load()
    px_h = height.load()
    px_r = rough.load()
    col_w = size / cols
    row_h = size / rows

    col_var = [rng.uniform(-5, 5) for _ in range(cols)]
    for y in range(size):
        row_t = (y % row_h) / row_h
        row_step = -12 if row_t > 0.86 else (row_t * 3.5)
        for x in range(size):
            ci = int(x / col_w) % cols
            ct = (x % col_w) / col_w
            # Dry matte earthenware tone: subtle shadow in overlap seam, NO bright metallic highlight
            if ct < 0.34:
                s = math.sin((ct / 0.34) * math.pi)
                hv = 148 + s * 78
                lum = 65 + s * 10 + col_var[ci] + row_step * 0.5
                rv = 236 - s * 6
            else:
                u = (ct - 0.34) / 0.66
                dip = math.sin(u * math.pi)
                hv = 114 - dip * 44
                lum = 59 - dip * 9 + col_var[ci] + row_step
                rv = 244 + dip * 6
            # Warm dusty clay neutrality (avoid bluish metallic steel tint)
            px_a[x, y] = (clamp(lum * 1.00), clamp(lum * 1.00), clamp(lum * 1.01))
            px_h[x, y] = clamp(hv - (24 if row_t > 0.88 else 0))
            px_r[x, y] = clamp(rv, 228, 252)

    albedo = add_grain_rgb(albedo, amp=4.8, seed=seed + 5)
    h_smooth = height.filter(ImageFilter.GaussianBlur(0.9))
    albedo.save(os.path.join(OUT_DIR, "giwa_roof_albedo.png"))
    height_to_normal(h_smooth, strength=3.2).save(os.path.join(OUT_DIR, "giwa_roof_normal.png"))
    rough.save(os.path.join(OUT_DIR, "giwa_roof_roughness.png"))

    # Dedicated dry porous earthenware clay texture for 3D sukiwa barrel tiles & ridge caps
    clay_alb = Image.new("RGB", (size, size), (62, 62, 65))
    clay_h = Image.new("L", (size, size), 128)
    clay_r = Image.new("L", (size, size), 244)
    d_ca = ImageDraw.Draw(clay_alb)
    d_ch = ImageDraw.Draw(clay_h)
    # Subtle horizontal tile overlap joints every ~36px
    step_y = size // 14
    for r in range(14):
        yy = r * step_y
        dv = int(rng.uniform(-4, 4))
        d_ca.rectangle((0, yy, size, yy + step_y - 2), fill=(clamp(62 + dv), clamp(62 + dv), clamp(64 + dv)))
        d_ca.rectangle((0, yy + step_y - 2, size, yy + step_y), fill=(40, 40, 42))
        d_ch.rectangle((0, yy + step_y - 2, size, yy + step_y), fill=65)
    clay_alb = add_grain_rgb(clay_alb, amp=5.5, seed=seed + 19)
    px_ch = clay_h.load()
    for y in range(size):
        for x in range(size):
            px_ch[x, y] = clamp(px_ch[x, y] + rng.gauss(0, 14))
    clay_alb.save(os.path.join(OUT_DIR, "giwa_clay_albedo.png"))
    height_to_normal(clay_h.filter(ImageFilter.GaussianBlur(0.8)), strength=2.6).save(
        os.path.join(OUT_DIR, "giwa_clay_normal.png")
    )
    clay_r.save(os.path.join(OUT_DIR, "giwa_clay_roughness.png"))


def generate_hanok_plaster_pbr(size: int = 512, seed: int = 1779):
    """Warm ochre-cream traditional Joseon lime-earth wall plaster (Hamchunmun side walls)."""
    albedo = Image.new("RGB", (size, size), (218, 195, 134))
    albedo = add_grain_rgb(albedo, amp=5.0, seed=seed)
    height = Image.new("L", (size, size), 128)
    rng = random.Random(seed)
    px = height.load()
    for y in range(size):
        for x in range(size):
            px[x, y] = clamp(128 + rng.gauss(0, 10))
    albedo.save(os.path.join(OUT_DIR, "hanok_plaster_albedo.png"))
    height_to_normal(height.filter(ImageFilter.GaussianBlur(1.1)), strength=1.8).save(
        os.path.join(OUT_DIR, "hanok_plaster_normal.png")
    )


def main():
    generate_brick_pbr(
        "red_brick",
        size=512,
        base_rgb=(154, 62, 42),
        var_rgb=(14, 9, 7),
        mortar_rgb=(184, 173, 158),
        rows=16,
        normal_strength=4.5,
        seed=1908,
    )
    generate_brick_pbr(
        "plinth_brick",
        size=512,
        base_rgb=(74, 50, 46),
        var_rgb=(9, 7, 6),
        mortar_rgb=(142, 134, 124),
        rows=16,
        normal_strength=4.6,
        seed=1907,
    )
    # Warm ochre-brown scratch tile brick (1926 Keijo Imperial Univ. Medical Hall / SNU Med Admin)
    generate_brick_pbr(
        "ochre_tile",
        size=512,
        base_rgb=(150, 126, 92),
        var_rgb=(15, 13, 10),
        mortar_rgb=(118, 106, 90),
        rows=20,
        normal_strength=4.2,
        seed=1926,
    )
    generate_granite_pbr(512, seed=2025)
    generate_copper_roof_pbr(512, seams=12, seed=2001)
    generate_white_plaster_pbr(512, seed=1909)
    generate_clapboard_pbr(512, boards=16, seed=1908)
    generate_giwa_pbr(512, cols=12, rows=14, seed=1776)
    generate_hanok_plaster_pbr(512, seed=1779)
    generate_clock_face(1024)
    generate_plaque()
    print("Generated all PBR textures in:", OUT_DIR)
    for fn in sorted(os.listdir(OUT_DIR)):
        fp = os.path.join(OUT_DIR, fn)
        print(f"  {fn}: {os.path.getsize(fp)//1024} KB")


if __name__ == "__main__":
    main()
