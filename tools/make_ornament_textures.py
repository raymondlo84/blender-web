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
import os, math
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.expanduser("~/projects/blender-web/public/textures/ornament_decal.png")
OUT_LANTERNS = os.path.expanduser("~/projects/blender-web/public/textures/ornament_lanterns.png")
PHOTO = os.path.expanduser(
    "~/.hermes/profiles/raymond/cache/documents/native-inputs/"
    "2ce52327d569a03f12c3ca8bc4be12a846700171a04c248c66eecc4c014c53e5/upload_jc_k6fu0.jpeg")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"

W, H = 4096, 1024
# shell z range and feature z ranges (cm)
Z0, Z1 = 0.35, 2.60       # shell: "2026" at 0.50-1.10, band at 1.30-2.40
BAND_Z = (1.30, 2.40)     # green banner band — low, hugging the base curve
YEAR_Z = (0.50, 1.10)     # "2026" — below the band, near the bottom curve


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
    target_w2 = int(W * 0.17)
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
    make_lantern_row()


def make_lantern_row():
    """Printed lantern row: thin dark line with three lantern motifs + red tag,
    hanging from the line — flat decals per the photo/video fact-check."""
    W, H = 4096, 384
    LZ0, LZ1 = 5.35, 6.35    # shoulder/neck zone above the diorama (f_014)
    LINE_Z = 6.00
    TEAL = (58, 138, 122, 255)
    RED = (172, 44, 38, 255)
    WHITE = (238, 235, 226, 255)
    DARK = (70, 45, 42, 255)
    GREEN = (96, 150, 104, 255)
    ORANGE = (226, 130, 40, 255)

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def v_to_y(v):
        return (1.0 - v) * H

    line_y = v_to_y((LINE_Z - LZ0) / (LZ1 - LZ0))
    sag = 10.0

    def line_at(x):
        return line_y + sag * math.sin(math.pi * x / W)

    # sagging printed line, full wrap
    pts = [(x, line_at(x)) for x in range(0, W + 1, 8)]
    d.line(pts, fill=DARK, width=4)

    # ---- icon canvases (drawn natural-aspect, pasted pre-stretched) ----
    def cage_lantern():
        c = Image.new("RGBA", (140, 207), (0, 0, 0, 0))
        cd = ImageDraw.Draw(c)
        cd.ellipse([58, 2, 82, 26], outline=DARK, width=5)                 # hook ring
        cd.pieslice([30, 18, 110, 78], 180, 360, fill=TEAL, outline=DARK)  # dome
        cd.ellipse([64, 8, 76, 20], fill=DARK)                             # finial
        for x in (44, 62, 80, 98):                                         # cage bars
            cd.line([(x, 62), (x, 150)], fill=TEAL, width=6)
        cd.line([(36, 84), (104, 84)], fill=TEAL, width=5)                 # rings
        cd.line([(36, 130), (104, 130)], fill=TEAL, width=5)
        cd.polygon([(34, 150), (106, 150), (94, 172), (46, 172)], fill=TEAL, outline=DARK)  # base
        cd.rectangle([62, 100, 78, 148], fill=WHITE)                       # candle
        cd.ellipse([64, 88, 76, 104], fill=ORANGE)                         # flame
        return c

    def square_lantern():
        c = Image.new("RGBA", (140, 207), (0, 0, 0, 0))
        cd = ImageDraw.Draw(c)
        cd.arc([46, 4, 94, 52], 180, 360, fill=GREEN, width=6)             # handle
        cd.rectangle([30, 48, 110, 66], fill=RED, outline=DARK)            # top plate
        cd.rectangle([38, 66, 102, 158], fill=RED, outline=DARK)           # body
        cd.ellipse([52, 88, 88, 124], fill=WHITE, outline=DARK, width=3)   # white panel
        cd.rectangle([30, 158, 110, 176], fill=RED, outline=DARK)          # bottom plate
        cd.ellipse([62, 180, 78, 196], fill=ORANGE)                        # flame below? keep as finial dot
        return c

    def oil_lamp():
        c = Image.new("RGBA", (140, 207), (0, 0, 0, 0))
        cd = ImageDraw.Draw(c)
        cd.ellipse([58, 2, 82, 26], outline=RED, width=5)                  # ring
        cd.polygon([(52, 40), (88, 40), (80, 24), (60, 24)], fill=RED, outline=DARK)  # cap
        cd.ellipse([34, 44, 106, 150], fill=WHITE, outline=DARK, width=4)  # globe
        cd.polygon([(48, 150), (92, 150), (84, 172), (56, 172)], fill=RED, outline=DARK)  # base
        cd.ellipse([62, 74, 78, 118], fill=RED)                            # flame emblem
        cd.ellipse([66, 62, 74, 80], fill=RED)
        return c

    # paste three lanterns centered on the front (u=0.75), hung from the line
    # (shell r ~1.3-1.9 here: ~390 px/cm around, ~384 px/cm up)
    ICON_W, ICON_H = 155, 230
    cx0 = int(W * 0.75)
    for icon, dx in ((cage_lantern(), -250), (square_lantern(), 0), (oil_lamp(), 250)):
        scaled = icon.resize((ICON_W, ICON_H), Image.LANCZOS)
        x = cx0 + dx - ICON_W // 2
        y = int(line_at(cx0 + dx)) + 5
        img.paste(scaled, (x, y), scaled)

    # small red tag hanging from the line (f_028: "small red tag/flag")
    tx = cx0 + 530
    ty = int(line_at(tx))
    d.line([(tx, ty), (tx, ty + 14)], fill=DARK, width=3)
    d.rounded_rectangle([tx - 13, ty + 14, tx + 13, ty + 46], radius=4, fill=RED, outline=DARK, width=3)

    os.makedirs(os.path.dirname(OUT_LANTERNS), exist_ok=True)
    img.save(OUT_LANTERNS)
    print("wrote", OUT_LANTERNS, os.path.getsize(OUT_LANTERNS), "bytes")


if __name__ == "__main__":
    main()