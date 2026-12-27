#!/usr/bin/env python3
"""Makes the still pictures and the fonts of the film: build/film/{engraving,code,mark}.png and {serif,mono}.ttf.

Needs Pillow, fontTools and rsvg-convert, and the variable font Noto Serif, whose file is the first argument."""
import subprocess
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "film"
OUT.mkdir(parents=True, exist_ok=True)
GROUND = (6, 2, 3)


def letters(font, to, *more):
    o = subset.Options()
    o.layout_features = ["kern", "liga", "lnum", "pnum"]
    s = subset.Subsetter(o)
    s.populate(unicodes=[*range(0x20, 0x17F), 0x2019, 0x2018, 0x201C, 0x201D, 0x2013, 0x2014, 0x2026, 0xB7, 0xD7, *more])
    s.subset(font)
    font.save(OUT / to)


# Narrow, as all films about Blood have it.
if len(sys.argv) > 1:
    letters(instancer.instantiateVariableFont(TTFont(sys.argv[1]), {"wght": 500, "wdth": 62.5}), "serif.ttf")
letters(TTFont(ROOT / "assets/fonts/geistmono.ttf"), "mono.ttf")

# Marcus Curtius in embers, on the right half.
body, ink = (Image.open(ROOT / f"assets/champions/curtius-{part}.webp").convert("RGBA").getchannel("A") for part in ("body", "ink"))
w, h = 1290, 1373
body, ink = body.resize((w, h), Image.LANCZOS), ink.resize((w, h), Image.LANCZOS)
light = Image.new("L", (w, h))
draw = light.load()
for y in range(0, h):
    for x in range(0, w):
        far = (((x - 0.55 * w) / 760) ** 2 + ((y - 0.27 * h) / 900) ** 2) ** 0.5
        draw[x, y] = max(0, min(255, int(255 * (1.12 - far * 1.15))))
page = Image.new("RGB", (1920, 1080), GROUND)
page.paste(Image.new("RGB", (w, h), (196, 22, 42)), (760, 30), ImageChops.multiply(body, light))
page.paste(Image.new("RGB", (w, h), GROUND), (760, 30), ink)
page.save(OUT / "engraving.png")

# khorne's own code, as it is.
page = Image.new("RGB", (1920, 2600), GROUND)
draw = ImageDraw.Draw(page)
font = ImageFont.truetype(str(ROOT / "assets/fonts/geistmono.ttf"), 25)
code = (ROOT / "app/poster.blood").read_text().split("\n")
for i, line in enumerate(code[104:180]):
    draw.text((90, 20 + i * 34), line[:128], font=font, fill=(112, 18, 32) if not line.strip().startswith("//") else (66, 14, 22))
page.save(OUT / "code.png")

subprocess.run(["rsvg-convert", "-w", "480", "-h", "480", str(ROOT / "assets/icon.svg"), "-o", str(OUT / "mark.png")], check=True)
print(*(f"{p.name}" for p in sorted(OUT.glob("*.png")) + sorted(OUT.glob("*.ttf"))))
