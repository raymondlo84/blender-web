#!/usr/bin/env python3
"""make_ornament_textures.py — PIL-generated print texture for the glass ornament decal.

Run with system python3 (needs PIL):  python3 tools/make_ornament_textures.py

Produces public/textures/ornament_decal.png (RGBA, 4096x1024):
  - opaque green wrap-around band with red serif "HAPPY HOLIDAYS" (centered at u=0.75,
    facing the Blender -Y "front")
  - green "2026" below it on transparency
  - fully transparent elsewhere
Banner/2026 green + red are sampled from the reference photo when available,
with fixed fallbacks. UV mapping: shell spans z 0.55..3.35 cm; v=0 at z=0.55 (bottom),
v=1 at z=3.35 (top). PIL row 0 = top = v 1.
"""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.expanduser("~/projects/blender-web/public/textures/ornament_decal.png")
PHOTO = os.path.expanduser(
    "~/.hermes/profiles/raymond/cache/documents/native-inputs/"
    "2ce52327d569a03f12c3ca8bc4be12a846700171a04c248c66eecc4c014c53e5/upload_jc_k6fu0.jpeg")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"

W, H = 4096, 1024
# shell z range and feature z ranges (cm)
Z0, Z1 = 0.55, 3.35
BAND_Z = (1.95, 3.15)     # green banner band
YEAR_Z = (0.75, 1.45)     # "2026"


def v_to_y(v):
    return (1.0 - v) * H


def sample_colors():
    """Average green / red pixels from the lower part of the reference photo."""
    fallback = {"green": (95, 158, 119), "red": (176, 32, 44)}
    if not os.path.exists(PHOTO):
        return fallback
    try:
        im = Image.open(PHOTO).convert("RGB")
        w, h = im.size
        px = im.load()
        greens, reds = [], []
        # lower 55% of the photo, where the banner sits
        for y in range(int(h * 0.45), h, 4):
            for x in range(int(w * 0.25), int(w * 0.75), 4):
                r, g, b = px[x, y]
                if g > 90 and g > r * 1.12 and g > b * 1.12:
                    greens.append((r, g, b))
                elif r > 110 and r > g * 1.5 and r > b * 1.4:
                    reds.append((r, g, b))
        avg = lambda ps: tuple(sum(c[i] for c in ps) // len(ps) for i in range(3)) if ps else None
        # bias toward the most saturated pixels (average includes shadow mush)
        def top_sat(ps, key):
            if not ps:
                return None
            ps = sorted(ps, key=key, reverse=True)
            return avg(ps[:max(1, len(ps) // 8)])
        g_best = top_sat(greens, lambda c: c[1] - (c[0] + c[2]) / 2)
        r_best = top_sat(reds, lambda c: c[0] - (c[1] + c[2]) / 2)
        return {"green": g_best or fallback["green"],
                "red": r_best or fallback["red"]}
    except Exception as e:
        print("color sampling failed:", e)
        return fallback


def main():
    cols = sample_colors()
    green = cols["green"]
    red = cols["red"]
    print("sampled band green:", green, "| text red:", red)

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # ---- green band (opaque, full wrap) ----
    y_top = v_to_y((BAND_Z[1] - Z0) / (Z1 - Z0))
    y_bot = v_to_y((BAND_Z[0] - Z0) / (Z1 - Z0))
    d.rectangle([0, y_top, W, y_bot], fill=(*green, 255))
    # subtle darker edge lines top/bottom for a printed-band feel
    dark = tuple(max(0, c - 38) for c in green) + (255,)
    d.rectangle([0, y_top, W, y_top + 5], fill=dark)
    d.rectangle([0, y_bot - 5, W, y_bot], fill=dark)

    # ---- "HAPPY HOLIDAYS" red serif, centered at u=0.75 ----
    text = "HAPPY HOLIDAYS"
    target_w = int(W * 0.30)
    size = 40
    while True:
        f = ImageFont.truetype(FONT, size)
        bb = d.textbbox((0, 0), text, font=f, stroke_width=5)
        if (bb[2] - bb[0]) >= target_w or size > 420:
            break
        size += 6
    f = ImageFont.truetype(FONT, size)
    bb = d.textbbox((0, 0), text, font=f, stroke_width=5)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    cx = int(W * 0.75)
    cy = (y_top + y_bot) // 2
    # thin darker-red outline like the photo's lettering
    d.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), text, font=f,
           fill=(90, 12, 20, 255), stroke_width=6, stroke_fill=(90, 12, 20, 255))
    d.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), text, font=f,
           fill=(*red, 255))
    print("banner font size:", size, "text w:", tw)

    # ---- "2026" green serif below the band, on transparency ----
    text2 = "2026"
    target_w2 = int(W * 0.19)
    size2 = 40
    while True:
        f2 = ImageFont.truetype(FONT, size2)
        bb2 = d.textbbox((0, 0), text2, font=f2, stroke_width=6)
        if (bb2[2] - bb2[0]) >= target_w2 or size2 > 420:
            break
        size2 += 6
    f2 = ImageFont.truetype(FONT, size2)
    bb2 = d.textbbox((0, 0), text2, font=f2, stroke_width=6)
    tw2, th2 = bb2[2] - bb2[0], bb2[3] - bb2[1]
    ymid = v_to_y(((YEAR_Z[0] + YEAR_Z[1]) / 2 - Z0) / (Z1 - Z0))
    x2 = int(W * 0.75) - tw2 // 2 - bb2[0]
    y2 = ymid - th2 // 2 - bb2[1]
    dark2 = tuple(max(0, c - 55) for c in green) + (255,)
    d.text((x2, y2), text2, font=f2, fill=dark2, stroke_width=7, stroke_fill=dark2)
    d.text((x2, y2), text2, font=f2, fill=(*green, 255))
    print("2026 font size:", size2, "text w:", tw2)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT)
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()