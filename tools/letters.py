#!/usr/bin/env python3
"""Makes the fonts for what khorne's own ones have no letters for: Cyrillic and Greek, and Arabic. They stand beside them in assets/fonts.

    tools/letters.py FOLDER      fetches what is not in FOLDER yet from Google's collection of open fonts, and writes assets/fonts/{cyrillic,arabic}-*.ttf

Each is made to go with one of khorne's: as heavy, as large, and with nothing in it but these letters. All are under the SIL Open Font
License; see NOTICES.md. It needs fonttools. Chinese, Japanese and Korean have too many characters to bring them along: for these
tools/ui-fonts.c looks for the best fonts on the computer.
"""
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

FROM = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
TO = Path(__file__).resolve().parent.parent / "assets" / "fonts"
CYRILLIC = [*range(0x370, 0x400), *range(0x400, 0x460), *range(0x490, 0x4FA), 0x2116, 0x20, 0xA0, 0x301, 0x308]
ARABIC = [*range(0x600, 0x700), *range(0x750, 0x780), 0x200C, 0x200D, 0x20, 0xA0, 0xAB, 0xBB, 0x2026]
# What it is called here, where it is from, which of its cuts, how much larger it is made, how much narrower, and for whom.
ALL = [
    ("cyrillic-regular", "commissioner/Commissioner[FLAR,VOLM,slnt,wght].ttf", {"wght": 400, "slnt": 0, "FLAR": 0, "VOLM": 0}, 1.0, 1.0, CYRILLIC),
    ("cyrillic-medium", "commissioner/Commissioner[FLAR,VOLM,slnt,wght].ttf", {"wght": 510, "slnt": 0, "FLAR": 0, "VOLM": 0}, 1.0, 1.0, CYRILLIC),
    ("cyrillic-strong", "commissioner/Commissioner[FLAR,VOLM,slnt,wght].ttf", {"wght": 650, "slnt": 0, "FLAR": 0, "VOLM": 0}, 1.0, 1.0, CYRILLIC),
    ("cyrillic-italic", "commissioner/Commissioner[FLAR,VOLM,slnt,wght].ttf", {"wght": 400, "slnt": -11, "FLAR": 0, "VOLM": 0}, 1.0, 1.0, CYRILLIC),
    ("cyrillic-head", "sofiasansextracondensed/SofiaSansExtraCondensed[wght].ttf", {"wght": 900}, 0.735 / 0.655, 0.76, CYRILLIC),
    ("cyrillic-fell", "oldstandardtt/OldStandard-Italic.ttf", None, 1.0, 1.0, CYRILLIC),
    ("arabic-regular", "ibmplexsansarabic/IBMPlexSansArabic-Regular.ttf", None, 1.06, 1.0, ARABIC),
    ("arabic-medium", "ibmplexsansarabic/IBMPlexSansArabic-Medium.ttf", None, 1.06, 1.0, ARABIC),
    ("arabic-strong", "ibmplexsansarabic/IBMPlexSansArabic-SemiBold.ttf", None, 1.06, 1.0, ARABIC),
    ("arabic-head", "lalezar/Lalezar-Regular.ttf", None, 1.0, 1.0, ARABIC),
    ("arabic-fell", "amiri/Amiri-Regular.ttf", None, 1.12, 1.0, ARABIC),
]


def fetched(folder, name):
    f = folder / Path(name).name
    if not f.exists():
        with urllib.request.urlopen(FROM + urllib.parse.quote(name)) as r:
            f.write_bytes(r.read())
    return f


def as_in_russia(font):
    """Some fonts draw Cyrillic as it is written in Bulgaria, and have the letters of Russia for whoever asks. Here these are the usual ones."""
    if "GSUB" not in font:
        return
    t = font["GSUB"].table
    wanted = set()
    for s in t.ScriptList.ScriptRecord:
        for l in s.Script.LangSysRecord:
            if s.ScriptTag == "cyrl" and l.LangSysTag == "RUS ":
                wanted |= {n for i in l.LangSys.FeatureIndex if t.FeatureList.FeatureRecord[i].FeatureTag == "locl" for n in t.FeatureList.FeatureRecord[i].Feature.LookupListIndex}
    swap = {}
    for i in sorted(wanted):
        for sub in t.LookupList.Lookup[i].SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            swap |= getattr(sub, "mapping", {})
    for table in font["cmap"].tables:
        table.cmap = {c: swap.get(g, g) for c, g in table.cmap.items()}


def narrowed(font, k):
    glyphs, metrics = font.getGlyphSet(), font["hmtx"]
    drawn = {}
    for name in font.getGlyphOrder():
        pen = TTGlyphPen(None)
        # Letters that are put together from others are drawn as a whole.
        from fontTools.pens.recordingPen import DecomposingRecordingPen
        whole = DecomposingRecordingPen(glyphs)
        glyphs[name].draw(whole)
        whole.replay(TransformPen(pen, (k, 0, 0, 1, 0, 0)))
        drawn[name] = pen.glyph()
    for name, g in drawn.items():
        font["glyf"][name] = g
        g.recalcBounds(font["glyf"])
        metrics[name] = (round(metrics[name][0] * k), g.xMin if g.numberOfContours else 0)
    if "GPOS" in font:
        for lookup in font["GPOS"].table.LookupList.Lookup:
            for sub in lookup.SubTable:
                sub = getattr(sub, "ExtSubTable", sub)
                for v in values_in(sub):
                    for what in ("XAdvance", "XPlacement"):
                        if getattr(v, what, None):
                            setattr(v, what, round(getattr(v, what) * k))
                for a in anchors_in(sub):
                    a.XCoordinate = round(a.XCoordinate * k)


def values_in(sub):
    for s in getattr(sub, "PairSet", None) or []:
        for r in s.PairValueRecord:
            yield from (v for v in (r.Value1, r.Value2) if v)
    for r in getattr(sub, "Class1Record", None) or []:
        for c in r.Class2Record:
            yield from (v for v in (c.Value1, c.Value2) if v)


def anchors_in(sub):
    if getattr(sub, "MarkArray", None):
        yield from (m.MarkAnchor for m in sub.MarkArray.MarkRecord)
    if getattr(sub, "BaseArray", None):
        yield from (a for b in sub.BaseArray.BaseRecord for a in b.BaseAnchor if a)


def main():
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for name, source, cut, larger, narrower, whom in ALL:
        font = TTFont(fetched(folder, source))
        if cut:
            font = instancer.instantiateVariableFont(font, {k: v for k, v in cut.items() if any(a.axisTag == k for a in font["fvar"].axes)})
        as_in_russia(font)
        o = subset.Options()
        o.hinting = False
        o.layout_features = ["ccmp", "locl", "init", "medi", "fina", "isol", "rlig", "liga", "calt", "mark", "mkmk", "kern", "curs"]
        o.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
        o.notdef_outline = True
        o.drop_tables += ["DSIG", "STAT", "meta", "gasp", "MVAR", "avar"]
        s = subset.Subsetter(o)
        s.populate(unicodes=whom)
        s.subset(font)
        if narrower != 1.0:
            narrowed(font, narrower)
        if larger != 1.0:
            font["head"].unitsPerEm = round(font["head"].unitsPerEm / larger)
        # A changed font has a name of its own; that of IBM's is reserved for theirs. Whose it is stays in it, and so does the license.
        whose, cut_ = (x.capitalize() for x in name.split("-"))
        for r in font["name"].names:
            own = {1: f"Khorne {whose}", 2: cut_, 3: f"Khorne {whose} {cut_}", 4: f"Khorne {whose} {cut_}", 6: f"Khorne{whose}-{cut_}"}
            if r.nameID in own:
                r.string = own[r.nameID]
        font.save(TO / f"{name}.ttf")
        print(f"{name}.ttf {(TO / f'{name}.ttf').stat().st_size}, {sum(c in font.getBestCmap() for c in whom)} of {len(whom)} characters")


if __name__ == "__main__":
    main()
