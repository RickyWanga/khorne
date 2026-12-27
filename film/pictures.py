#!/usr/bin/env python3
"""Makes the mark and the fonts of the film: build/film/mark.png and {serif,mono}.ttf.

Needs fontTools and rsvg-convert, and the variable font Noto Serif, whose file is the first argument."""
import subprocess
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "film"
OUT.mkdir(parents=True, exist_ok=True)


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

subprocess.run(["rsvg-convert", "-w", "480", "-h", "480", str(ROOT / "assets/icon.svg"), "-o", str(OUT / "mark.png")], check=True)
print(*(f"{p.name}" for p in sorted(OUT.glob("*.png")) + sorted(OUT.glob("*.ttf"))))
