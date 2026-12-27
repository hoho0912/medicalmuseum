#!/usr/bin/env python3
"""
Generate seamless high-resolution PBR textures (Albedo, Normal, Roughness)
for the 7 modern SNU Hospital buildings (1978-2015) and Daehan Uiwon front plaza landscape.
Pure Pillow implementation (no numpy required).
"""
import math
import os
import random
from PIL import Image, ImageDraw, ImageFilter

from generate_textures import add_grain_rgb, clamp, generate_brick_pbr, height_to_normal

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")
os.makedirs(OUT_DIR, exist_ok=True)


def generate_panel_grid_pbr(
    prefix: str,
    size: int = 512,
    cols: int = 4,
    rows: int = 8,
    base_rgb=(214, 210, 200),
    joint_rgb=(148, 144, 136),
    var_amp: float = 5.5,
    grain_amp: float = 4.2,
    base_rough: int = 196,
    normal_strength: float = 3.0,
    seed: int = 1978,
):
    """Architectural precast concrete / dressed stone rainscreen grid cladding."""
    rng = random.Random(seed)
    albedo = Image.new("RGB", (size, size), base_rgb)
    height = Image.new("L", (size, size), 210)
    rough = Image.new("L", (size, size), base_rough)

    da = ImageDraw.Draw(albedo)
    dh = ImageDraw.Draw(height)
    dr = ImageDraw.Draw(rough)

    cw = size / cols
    rh = size / rows
    for r in range(rows):
        y0 = int(round(r * rh))
        y1 = int(round((r + 1) * rh))
        for c in range(cols):
            x0 = int(round(c * cw))
            x1 = int(round((c + 1) * cw))
            dv = rng.uniform(-var_amp, var_amp)
            col = (clamp(base_rgb[0] + dv), clamp(base_rgb[1] + dv * 0.96), clamp(base_rgb[2] + dv * 0.92))
            rv = clamp(base_rough + rng.uniform(-14, 14))
            da.rectangle((x0 + 2, y0 + 2, x1 - 1, y1 - 1), fill=col)
            dr.rectangle((x0 + 2, y0 + 2, x1 - 1, y1 - 1), fill=rv)
            # Subtle vertical weathering streak near top of panel
            streak = (clamp(col[0] - 8), clamp(col[1] - 8), clamp(col[2] - 7))
            da.rectangle((x0 + 2, y0 + 2, x1 - 1, min(y1 - 1, y0 + 5)), fill=streak)

        # Horizontal panel joint
        da.rectangle((0, y0, size, y0 + 2), fill=joint_rgb)
        dh.rectangle((0, y0, size, y0 + 2), fill=46)
        dr.rectangle((0, y0, size, y0 + 2), fill=236)

    for c in range(cols):
        x0 = int(round(c * cw))
        da.rectangle((x0, 0, x0 + 2, size), fill=joint_rgb)
        dh.rectangle((x0, 0, x0 + 2, size), fill=52)
        dr.rectangle((x0, 0, x0 + 2, size), fill=234)

    albedo = add_grain_rgb(albedo, amp=grain_amp, seed=seed + 7)
    h_smooth = height.filter(ImageFilter.GaussianBlur(0.8))
    albedo.save(os.path.join(OUT_DIR, f"{prefix}_albedo.png"))
    height_to_normal(h_smooth, strength=normal_strength).save(os.path.join(OUT_DIR, f"{prefix}_normal.png"))
    rough.save(os.path.join(OUT_DIR, f"{prefix}_roughness.png"))


def generate_curtainwall_pbr(
    prefix: str,
    size: int = 512,
    cols: int = 6,
    rows: int = 4,
    glass_rgb=(36, 58, 72),
    mullion_rgb=(54, 60, 66),
    spandrel_rgb=(28, 42, 52),
    mullion_px: int = 4,
    spandrel_frac: float = 0.24,
    seed: int = 2011,
):
    """Architectural glazed curtain wall with mullions, transoms, spandrel bands & subtle interior depth."""
    rng = random.Random(seed)
    albedo = Image.new("RGB", (size, size), mullion_rgb)
    height = Image.new("L", (size, size), 232)
    rough = Image.new("L", (size, size), 118)

    da = ImageDraw.Draw(albedo)
    dh = ImageDraw.Draw(height)
    dr = ImageDraw.Draw(rough)

    cw = size / cols
    rh = size / rows

    for r in range(rows):
        y0 = int(round(r * rh))
        y1 = int(round((r + 1) * rh))
        sp_h = int(round((y1 - y0) * spandrel_frac))
        # Horizontal floor spandrel panel (opaque frit glass) at bottom of each floor module
        y_glass_bot = y1 - sp_h
        for c in range(cols):
            x0 = int(round(c * cw))
            x1 = int(round((c + 1) * cw))
            gx0 = x0 + mullion_px
            gx1 = x1 - mullion_px
            gy0 = y0 + mullion_px
            gy1 = y_glass_bot - 2

            # Subtle per-pane daylight reflection + interior blind variation
            dv = rng.uniform(-9, 11)
            blind = rng.random() < 0.34
            blind_drop = int((gy1 - gy0) * rng.uniform(0.28, 0.65)) if blind else 0

            for y in range(gy0, max(gy0, gy1)):
                t = (y - gy0) / max(1.0, (gy1 - gy0))
                # Sky reflection brighter toward top of glass pane
                sky_lift = (1.0 - t) * 20.0
                if blind and (y - gy0) < blind_drop:
                    # Subtle sunlit venetian blind behind glass
                    slat = 4 if ((y - gy0) % 4 < 2) else -3
                    col = (
                        clamp(glass_rgb[0] + 24 + dv + slat),
                        clamp(glass_rgb[1] + 26 + dv + slat),
                        clamp(glass_rgb[2] + 22 + dv + slat),
                    )
                else:
                    col = (
                        clamp(glass_rgb[0] + sky_lift * 0.75 + dv),
                        clamp(glass_rgb[1] + sky_lift * 0.95 + dv),
                        clamp(glass_rgb[2] + sky_lift * 1.10 + dv),
                    )
                da.line([(gx0, y), (gx1, y)], fill=col)

            dh.rectangle((gx0, gy0, gx1, gy1), fill=85)
            dr.rectangle((gx0, gy0, gx1, gy1), fill=clamp(34 + rng.uniform(-6, 8)))

            # Intermediate thin vertical sub-mullion if wide
            xm = (gx0 + gx1) // 2
            da.rectangle((xm - 1, gy0, xm + 1, gy1), fill=mullion_rgb)
            dh.rectangle((xm - 1, gy0, xm + 1, gy1), fill=208)
            dr.rectangle((xm - 1, gy0, xm + 1, gy1), fill=115)

            # Spandrel glass band
            sdv = rng.uniform(-4, 4)
            scol = (clamp(spandrel_rgb[0] + sdv), clamp(spandrel_rgb[1] + sdv), clamp(spandrel_rgb[2] + sdv))
            da.rectangle((gx0, y_glass_bot + 1, gx1, y1 - mullion_px), fill=scol)
            dh.rectangle((gx0, y_glass_bot + 1, gx1, y1 - mullion_px), fill=125)
            dr.rectangle((gx0, y_glass_bot + 1, gx1, y1 - mullion_px), fill=72)

    albedo = add_grain_rgb(albedo, amp=2.2, seed=seed + 13)
    h_smooth = height.filter(ImageFilter.GaussianBlur(0.7))
    albedo.save(os.path.join(OUT_DIR, f"{prefix}_albedo.png"))
    height_to_normal(h_smooth, strength=4.2).save(os.path.join(OUT_DIR, f"{prefix}_normal.png"))
    rough.save(os.path.join(OUT_DIR, f"{prefix}_roughness.png"))


def generate_louver_metal_pbr(size: int = 512, slats: int = 32, seed: int = 2012):
    """Brushed silver-charcoal architectural aluminum louver / mechanical screen."""
    rng = random.Random(seed)
    albedo = Image.new("RGB", (size, size), (126, 132, 138))
    height = Image.new("L", (size, size), 150)
    rough = Image.new("L", (size, size), 112)

    da = ImageDraw.Draw(albedo)
    dh = ImageDraw.Draw(height)
    dr = ImageDraw.Draw(rough)

    sh = size / slats
    for i in range(slats):
        y0 = int(round(i * sh))
        y1 = int(round((i + 1) * sh))
        dv = rng.uniform(-3, 3)
        for y in range(y0, min(size, y1)):
            t = (y - y0) / max(1.0, (y1 - y0))
            if t < 0.24:
                # Shadow gap beneath louver fin
                col = (clamp(44 + dv), clamp(48 + dv), clamp(53 + dv))
                hv = 30
                rv = 210
            else:
                lift = (1.0 - (t - 0.24) / 0.76) * 24.0
                col = (clamp(118 + lift + dv), clamp(124 + lift + dv), clamp(130 + lift + dv))
                hv = clamp(120 + (1.0 - t) * 125)
                rv = 104
            da.line([(0, y), (size, y)], fill=col)
            dh.line([(0, y), (size, y)], fill=hv)
            dr.line([(0, y), (size, y)], fill=rv)

    # Vertical panel seam every quarter width
    for c in range(4):
        x = c * (size // 4)
        da.rectangle((x, 0, x + 2, size), fill=(72, 76, 82))
        dh.rectangle((x, 0, x + 2, size), fill=60)

    albedo = add_grain_rgb(albedo, amp=2.5, seed=seed + 5)
    albedo.save(os.path.join(OUT_DIR, "louver_metal_albedo.png"))
    height_to_normal(height.filter(ImageFilter.GaussianBlur(0.6)), strength=4.8).save(
        os.path.join(OUT_DIR, "louver_metal_normal.png")
    )
    rough.save(os.path.join(OUT_DIR, "louver_metal_roughness.png"))


def generate_roof_membrane_pbr(size: int = 512, seed: int = 1985):
    """Weathered concrete & waterproof membrane flat hospital roof deck with expansion joints."""
    rng = random.Random(seed)
    albedo = Image.new("RGB", (size, size), (154, 152, 146))
    height = Image.new("L", (size, size), 156)
    rough = Image.new("L", (size, size), 226)
    da = ImageDraw.Draw(albedo)
    dh = ImageDraw.Draw(height)

    step = size // 4
    for r in range(4):
        for c in range(4):
            x0, y0 = c * step, r * step
            dv = rng.uniform(-7, 7)
            col = (clamp(154 + dv), clamp(152 + dv), clamp(146 + dv))
            da.rectangle((x0 + 2, y0 + 2, x0 + step - 1, y0 + step - 1), fill=col)
            da.rectangle((x0, y0, x0 + step, y0 + 2), fill=(116, 114, 110))
            da.rectangle((x0, y0, x0 + 2, y0 + step), fill=(118, 116, 112))
            dh.rectangle((x0, y0, x0 + step, y0 + 2), fill=68)
            dh.rectangle((x0, y0, x0 + 2, y0 + step), fill=68)

    albedo = add_grain_rgb(albedo, amp=6.5, seed=seed + 17)
    albedo.save(os.path.join(OUT_DIR, "roof_membrane_albedo.png"))
    height_to_normal(height.filter(ImageFilter.GaussianBlur(0.9)), strength=2.4).save(
        os.path.join(OUT_DIR, "roof_membrane_normal.png")
    )
    rough.save(os.path.join(OUT_DIR, "roof_membrane_roughness.png"))


def generate_plaza_landscape_pbr(size: int = 512):
    """PBR textures for Daehan Uiwon front plaza: granite paver, fountain water, pine bark, pine needles."""
    # 1. Warm Seoul granite flagstone plaza paver
    generate_panel_grid_pbr(
        "plaza_paver",
        size=size,
        cols=8,
        rows=8,
        base_rgb=(176, 170, 158),
        joint_rgb=(112, 108, 100),
        var_amp=8.5,
        grain_amp=6.0,
        base_rough=212,
        normal_strength=3.4,
        seed=1910,
    )

    # 2. Fountain water (deep reflective dark-teal pool with subtle concentric ripples)
    albedo = Image.new("RGB", (size, size), (26, 48, 52))
    height = Image.new("L", (size, size), 128)
    rough = Image.new("L", (size, size), 26)
    pa = albedo.load()
    ph = height.load()
    cx = cy = size * 0.5
    for y in range(size):
        for x in range(size):
            dx, dy = (x - cx) / size, (y - cy) / size
            dist = math.sqrt(dx * dx + dy * dy)
            rip = math.sin(dist * 75.0) * 0.6 + math.sin(x * 0.14 + y * 0.09) * 0.4
            ph[x, y] = clamp(128 + rip * 42)
            lift = rip * 7.0
            pa[x, y] = (clamp(24 + lift), clamp(48 + lift * 1.2), clamp(54 + lift * 1.3))
    albedo.save(os.path.join(OUT_DIR, "fountain_water_albedo.png"))
    height_to_normal(height.filter(ImageFilter.GaussianBlur(1.2)), strength=2.2).save(
        os.path.join(OUT_DIR, "fountain_water_normal.png")
    )
    rough.save(os.path.join(OUT_DIR, "fountain_water_roughness.png"))

    # 3. Korean pine / juniper scaly bark
    rng = random.Random(1921)
    bark_a = Image.new("RGB", (size, size), (76, 56, 44))
    bark_h = Image.new("L", (size, size), 120)
    bark_r = Image.new("L", (size, size), 236)
    da = ImageDraw.Draw(bark_a)
    dh = ImageDraw.Draw(bark_h)
    for i in range(280):
        x0 = rng.randint(0, size - 1)
        y0 = rng.randint(0, size - 1)
        bw = rng.randint(8, 22)
        bh = rng.randint(24, 72)
        dv = rng.uniform(-16, 18)
        col = (clamp(78 + dv), clamp(56 + dv * 0.75), clamp(44 + dv * 0.6))
        hv = clamp(145 + rng.uniform(-45, 75))
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                if x0 + ox + bw >= 0 and x0 + ox < size and y0 + oy + bh >= 0 and y0 + oy < size:
                    da.rectangle((x0 + ox, y0 + oy, x0 + ox + bw, y0 + oy + bh), fill=col, outline=(42, 30, 24))
                    dh.rectangle((x0 + ox, y0 + oy, x0 + ox + bw, y0 + oy + bh), fill=hv, outline=48)
    bark_a = add_grain_rgb(bark_a, amp=6.0, seed=1922)
    bark_a.save(os.path.join(OUT_DIR, "pine_bark_albedo.png"))
    height_to_normal(bark_h.filter(ImageFilter.GaussianBlur(1.0)), strength=4.2).save(
        os.path.join(OUT_DIR, "pine_bark_normal.png")
    )
    bark_r.save(os.path.join(OUT_DIR, "pine_bark_roughness.png"))

    # 4. Sculpted Korean Pine & Juniper Foliage Needle Clusters (rich deep forest olive-emerald matching daehan_2025.jpg!)
    rng = random.Random(2025)
    fol_a = Image.new("RGB", (size, size), (28, 42, 24))
    fol_h = Image.new("L", (size, size), 84)
    fol_r = Image.new("L", (size, size), 232)
    da = ImageDraw.Draw(fol_a)
    dh = ImageDraw.Draw(fol_h)
    for _ in range(2800):
        cx0 = rng.randint(0, size - 1)
        cy0 = rng.randint(0, size - 1)
        rad = rng.randint(4, 14)
        tone = rng.uniform(-12, 20)
        col = (clamp(32 + tone * 0.80), clamp(49 + tone * 1.05), clamp(24 + tone * 0.60))
        hv = clamp(118 + tone * 4.2)
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                px0, py0 = cx0 + ox, cy0 + oy
                if px0 + rad >= 0 and px0 - rad < size and py0 + rad >= 0 and py0 - rad < size:
                    da.ellipse((px0 - rad, py0 - rad, px0 + rad, py0 + rad), fill=col)
                    dh.ellipse((px0 - rad, py0 - rad, px0 + rad, py0 + rad), fill=hv)
    fol_a = add_grain_rgb(fol_a, amp=5.0, seed=2026)
    fol_a.save(os.path.join(OUT_DIR, "pine_foliage_albedo.png"))
    height_to_normal(fol_h.filter(ImageFilter.GaussianBlur(1.1)), strength=3.8).save(
        os.path.join(OUT_DIR, "pine_foliage_normal.png")
    )
    fol_r.save(os.path.join(OUT_DIR, "pine_foliage_roughness.png"))


def main():
    # 1. 1978 SNU Hospital Main Building precast concrete panels (warm architectural ivory-gray)
    generate_panel_grid_pbr(
        "precast_snuh_main",
        size=512, cols=4, rows=6,
        base_rgb=(216, 212, 202), joint_rgb=(146, 142, 134),
        var_amp=5.0, grain_amp=4.5, base_rough=198, normal_strength=3.2, seed=1978,
    )
    # 2. 1985 Children's Hospital & Cancer Hospital warm beige/terracotta stone panels
    generate_panel_grid_pbr(
        "precast_terracotta",
        size=512, cols=4, rows=6,
        base_rgb=(208, 184, 152), joint_rgb=(138, 118, 96),
        var_amp=7.0, grain_amp=4.8, base_rough=194, normal_strength=3.3, seed=1985,
    )
    # 3. 2004 Dental / 2015 CMI / Contemporary pale cool-gray stone grid cladding
    generate_panel_grid_pbr(
        "stone_grid_modern",
        size=512, cols=4, rows=8,
        base_rgb=(198, 200, 202), joint_rgb=(126, 130, 134),
        var_amp=5.0, grain_amp=3.8, base_rough=188, normal_strength=3.1, seed=2015,
    )
    # 4. 1998 Biomedical Research Institute dark-red architectural brick
    generate_brick_pbr(
        "brick_research_dark",
        size=512,
        base_rgb=(122, 58, 48),
        var_rgb=(11, 7, 6),
        mortar_rgb=(146, 140, 134),
        rows=20,
        normal_strength=4.2,
        seed=1998,
    )
    # 5. Sleek dark-slate curtain wall glass (Cancer Hospital / Dental / CMI / Oral Care)
    generate_curtainwall_pbr(
        "curtainwall_slate",
        size=512, cols=6, rows=4,
        glass_rgb=(38, 62, 76), mullion_rgb=(54, 62, 68), spandrel_rgb=(26, 40, 50),
        mullion_px=4, spandrel_frac=0.22, seed=2011,
    )
    # 6. Blue-tinted ribbon glazing (SNUH Main / Children's / Biomedical Research)
    generate_curtainwall_pbr(
        "curtainwall_ribbon",
        size=512, cols=8, rows=4,
        glass_rgb=(42, 68, 92), mullion_rgb=(44, 48, 54), spandrel_rgb=(32, 46, 62),
        mullion_px=3, spandrel_frac=0.20, seed=1979,
    )
    # 7. Brushed aluminum louver fins & penthouse mechanical screens
    generate_louver_metal_pbr(size=512, slats=28, seed=2012)
    # 8. Modern flat roof membrane & gravel concrete slab
    generate_roof_membrane_pbr(size=512, seed=1985)
    # 9. Daehan Uiwon front plaza landscape PBR set
    generate_plaza_landscape_pbr(size=512)

    print("Generated modern SNU hospital & plaza PBR textures in:", OUT_DIR)


if __name__ == "__main__":
    main()
