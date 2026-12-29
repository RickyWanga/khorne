#!/usr/bin/env python3
"""Makes khorne's seal: a figure in black, with one tear of blood and a phrase around him.

    python3 design/seal/seal.py [where the files go]

The figure (figures/veil.png) came out of an image model on Ricky's own computer (waiIllustriousSDXL v170), chosen from many
and reduced to black, white and red. Here it is set into the ring, printed badly on purpose (rough edges, places where the
ink did not take) and traced into one path for each of the two inks. Needs rsvg-convert, potrace, and fontTools, numpy, scipy
and Pillow for Python.
"""
import base64, io, math, re, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom

HERE = Path(__file__).resolve().parent
BLOOD, BONE, INK = "#da1530", "#efe4d2", "#070304"
SIZE, MID = 2000, 1000

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE

# Name, phrase, turned around or not, how large, what part of the picture's width is in the middle, where the K is.
SEALS = [("veil", "NO GODS, ONLY PROGRESS.", True, 1.4, .50, (880, 1640))]


def figure(name, turned, large, middle, k):
    """The picture, larger and with smooth edges, its first ink a little below the ring; and khorne's K cut into it."""
    rgb = np.asarray(Image.open(HERE / f"figures/{name}.png").convert("RGB"), float)
    if turned: rgb = rgb[:, ::-1]
    black, red = rgb[..., 0], 255 - (rgb[..., 0] - rgb[..., 1])
    top = np.argmax((black < 128).sum(1) > 6)
    n = 300  # what is cut off at the edge of the picture goes on

    def layer(a, kind, fat):
        a = np.pad(np.pad(a, ((0, n), (n, n)), "edge"), ((60, 0), (0, 0)), constant_values=255)
        a[:60 + top] = 255
        big = gaussian_filter(zoom(a, 3, order=1), 2.4 if kind == "k" else 5)
        big = np.clip((big - fat) * 4 + 128, 0, 255).astype(np.uint8)
        # Ink where it is dark, nothing where it is light, so that one can lie on the other.
        im = Image.new("RGBA", big.shape[::-1], (0, 0, 0, 0)); im.putalpha(Image.fromarray(255 - big))
        f = io.BytesIO(); im.save(f, "PNG")
        x, y = MID - (n + middle * (a.shape[1] - 2 * n)) * large, 282 - (60 + top) * large
        return (f'<image class="{kind}" x="{x:.1f}" y="{y:.1f}" width="{a.shape[1] * large:.1f}" height="{a.shape[0] * large:.1f}" '
                f'href="data:image/png;base64,{base64.b64encode(f.getvalue()).decode()}"/>')

    # A little fatter than drawn, so that fine lines survive the print, and blood most.
    out = layer(black, "k", 132) + layer(red, "r", 222)
    kx, ky = k
    return out + (f'<path class="k" style="fill:#fff" transform="translate({kx - 71:.0f} {ky - 64:.0f})" '
                  'd="M29 24L59.6 24 47.4 104 29 104ZM91.6 24L112 24 80 62 113 104 93.4 104 63.7 76 66.7 56Z"/>')


# ---- the ring

def letters(motto):
    font = instantiateVariableFont(TTFont(HERE.parent / "type/notodisplay.woff2"), {"wght": 900, "wdth": 88})
    glyphs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
    tall = font["OS/2"].sCapHeight
    out = []

    def around(text, cap, track, middle, inside):
        k = cap / tall
        r = 874 - cap / 2 if not inside else 874 + cap / 2
        if track is None:  # as wide as is needed to go most of the way around
            bare = sum(hmtx[cmap[ord(c)]][0] * k * (1.15 if c == " " else 1) for c in text)
            track = min(42, max(6, (math.radians(248) * r - bare) / (len(text) - 1)))
        adv = [hmtx[cmap[ord(c)]][0] * k * (1.15 if c == " " else 1) + track for c in text]
        a = middle - (1 if not inside else -1) * (sum(adv) - track) / 2 / r
        for c, w in zip(text, adv):
            half = (w - track) / 2 / r
            m = a + half if not inside else a - half
            at = r + (13 if c == "," else 0)  # or its tail would touch the ring
            x, y = MID + at * math.sin(m), MID - at * math.cos(m)
            t = m if not inside else m + math.pi
            pen = SVGPathPen(glyphs)
            co, si, h = math.cos(t), math.sin(t), (w - track) / 2 / k
            glyphs[cmap[ord(c)]].draw(TransformPen(pen, (co * k, si * k, si * k, -co * k, x - h * k * co, y - h * k * si)))
            out.append(f'<path class="k t" d="{pen.getCommands()}"/>')
            a += (w / r) if not inside else -(w / r)

    around(motto, 112, None, 0, False)
    around("KHORNE", 112, 33, math.pi, True)
    return "".join(out)


def drawing(motto, *how, only):
    """What is printed with one of the inks, "k" (the black one) or "r" (blood)."""
    hide = {"k": ".r", "r": ".k"}[only]
    rings = "".join(f'<circle class="k" style="fill:none" cx="1000" cy="1000" r="{r}" stroke="#000" stroke-width="{w}"/>' for r, w in ((970, 15), (950, 6), (796, 6), (778, 13)))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}"><style>.k{{fill:#000}}.r{{fill:#000}}.t{{stroke:#000;stroke-width:8;stroke-linejoin:round}}{hide}{{display:none}}</style>'
            f'<rect width="{SIZE}" height="{SIZE}" fill="#fff"/><clipPath id="in"><circle cx="1000" cy="1000" r="778"/></clipPath>'
            f'<g clip-path="url(#in)">{figure(*how)}</g>{rings}{letters(motto)}</svg>')


# ---- the print

def printed(svg, tmp):
    """The drawing as ink on paper: True where there is ink."""
    n = SIZE * 2
    (tmp / "a.svg").write_text(svg)
    subprocess.run(["rsvg-convert", "--unlimited", "-w", str(n), tmp / "a.svg", "-o", tmp / "a.png"], check=True)
    ink = 1 - np.asarray(Image.open(tmp / "a.png").convert("L"), float) / 255
    rng = np.random.default_rng(5)
    noise = lambda s: (lambda v: v / v.std())(gaussian_filter(rng.standard_normal((n, n)), s))
    y, x = np.mgrid[:n, :n] / 2 - MID
    ring = np.hypot(x, y) > 772
    edge = noise(5) * .6 + noise(14) * .5
    out = gaussian_filter(ink, 3.2) + edge * np.where(ring, .15, .055) > .5
    # Where the ink did not take: grains, in a few patches only.
    patch = np.clip(zoom((lambda v: v / v.std())(gaussian_filter(rng.standard_normal((250, 250)), 13)), n / 250, order=1) - 1.35, 0, 1)
    out &= np.hypot(y, x) < 984
    return out & ~(noise(2.1) > 3.3 - 2.0 * patch)


def traced(ink, tmp):
    Image.fromarray(~ink).convert("1").save(tmp / "b.pbm")
    subprocess.run(["potrace", "-s", "-t", "9", "-O", ".5", "-u", "5", "-o", tmp / "b.svg", tmp / "b.pbm"], check=True)
    s = (tmp / "b.svg").read_text()
    move = re.search(r'<g transform="([^"]+)"', s)[1]
    w = float(re.search(r'viewBox="0 0 ([\d.]+)', s)[1])
    d = " ".join(re.sub(r"\s+", " ", p) for p in re.findall(r'\sd="([^"]+)"', s))
    return f'<path transform="scale({SIZE / w:g}) {move}" d="{d}"/>'


def seal(name, motto, *how):
    disc = lambda c: f'<circle cx="1000" cy="1000" r="976" fill="{c}"/>'
    def plate(only):
        with tempfile.TemporaryDirectory() as t: return traced(printed(drawing(motto, name, *how, only=only), Path(t)), Path(t))
    plates, kinds = [plate("r"), plate("k")], (("", "", (BLOOD, INK)), ("-bone", disc(BONE), (BLOOD, INK)), ("-blood", disc(BLOOD), (BONE, INK)))
    head = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}"><title>khorne: {motto.lower()}</title>'
    for kind, back, colors in kinds:
        file = OUT / f"{name}{kind}.svg"
        file.write_text(head + back + "".join(f'<g fill="{c}">{p}</g>' for c, p in zip(colors, plates)) + "</svg>\n")
        subprocess.run(["rsvg-convert", "-w", str(SIZE), file, "-o", file.with_suffix(".png")], check=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for s in SEALS: seal(*s)
