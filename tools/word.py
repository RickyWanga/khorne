#!/usr/bin/env python3
"""Writes assets/paper/word.docx: how a report looks as a Word document. pandoc takes the styles, the margins and the foot of the
page from it, and nothing else. It is made of nothing but what is written here. word-zh.docx and its like are the same with the font
that Chinese or Korean is written in there; each language has its own form of many characters. word-rtl.docx is for what is read from
right to left."""
import io
import re
import zipfile
from pathlib import Path

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
INK, RED, GREY, LINE = "191213", "B00F26", "6F625F", "D8CCC9"


def both(run):
    """What is said of letters, said once more for Arabic and Hebrew: Word asks for that apart."""
    for tag in ("b", "i"):
        run = run.replace(f"<w:{tag}/>", f"<w:{tag}/><w:{tag}Cs/>")
    return re.sub(r'<w:sz w:val="(\d+)"/>', r'<w:sz w:val="\1"/><w:szCs w:val="\1"/>', run)


def style(id, name, based="Normal", para="", run="", kind="paragraph", next=None, more=""):
    run = both(run)
    return (f'<w:style w:type="{kind}" w:styleId="{id}"{" w:default=\"1\"" if id in ("Normal", "DefaultParagraphFont", "TableNormal") else ""}><w:name w:val="{name}"/>'
            + (f'<w:basedOn w:val="{based}"/>' if based else "") + (f'<w:next w:val="{next}"/>' if next else "") + "<w:qFormat/>"
            + (f"<w:pPr>{para}</w:pPr>" if para else "") + (f"<w:rPr>{run}</w:rPr>" if run else "") + more + "</w:style>")


def heading(n, half_points, before, after, color=INK, more=""):
    return style(f"Heading{n}", f"heading {n}", "Normal",
                 f'<w:keepNext/><w:keepLines/><w:spacing w:before="{before}" w:after="{after}" w:line="252" w:lineRule="auto"/><w:outlineLvl w:val="{n - 1}"/>',
                 f'<w:b/><w:color w:val="{color}"/><w:sz w:val="{half_points}"/>{more}', next="BodyText")


STYLES = f"""{HEAD}<w:styles {W}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Arial" w:eastAsia="EAST"/><w:color w:val="{INK}"/><w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="en-US"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="140" w:line="288" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>""" + "\n".join([
    style("Normal", "Normal", None),
    style("BodyText", "Body Text", para='<w:spacing w:before="0" w:after="140"/>'),
    style("FirstParagraph", "First Paragraph", "BodyText", next="BodyText"),
    style("Compact", "Compact", "BodyText", '<w:spacing w:before="20" w:after="20"/>'),
    style("Title", "Title", "Normal", f'<w:keepNext/><w:pBdr><w:bottom w:val="single" w:sz="18" w:space="7" w:color="{RED}"/></w:pBdr><w:spacing w:before="0" w:after="320" w:line="216" w:lineRule="auto"/>', '<w:b/><w:sz w:val="58"/>', next="BodyText"),
    style("Subtitle", "Subtitle", "Normal", '<w:spacing w:after="200"/>', f'<w:color w:val="{GREY}"/><w:sz w:val="26"/>', next="BodyText"),
    style("Author", "Author", "Normal", '<w:spacing w:after="40"/>', f'<w:color w:val="{GREY}"/>', next="BodyText"),
    style("Date", "Date", "Normal", '<w:spacing w:after="240"/>', f'<w:color w:val="{GREY}"/>', next="BodyText"),
    heading(1, 34, 400, 120), heading(2, 28, 360, 100), heading(3, 24, 300, 80), heading(4, 22, 260, 60, GREY), heading(5, 21, 220, 60, GREY), heading(6, 21, 220, 60, GREY),
    style("BlockText", "Block Text", "BodyText", f'<w:pBdr><w:left w:val="single" w:sz="18" w:space="12" w:color="{LINE}"/></w:pBdr><w:ind w:left="280"/>', f'<w:color w:val="{GREY}"/>'),
    style("SourceCode", "Source Code", "Normal", f'<w:pBdr><w:left w:val="single" w:sz="18" w:space="10" w:color="{RED}"/></w:pBdr><w:shd w:val="clear" w:color="auto" w:fill="F7F3F2"/><w:spacing w:before="60" w:after="180" w:line="264" w:lineRule="auto"/><w:ind w:left="240"/>', '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/><w:sz w:val="18"/>'),
    style("TableCaption", "Table Caption", "BodyText", '<w:keepNext/>', f'<w:i/><w:color w:val="{GREY}"/>'),
    style("ImageCaption", "Image Caption", "BodyText", '<w:spacing w:before="60" w:after="220"/>', f'<w:i/><w:color w:val="{GREY}"/><w:sz w:val="19"/>'),
    style("Figure", "Figure", "Normal"), style("CaptionedFigure", "Captioned Figure", "Figure", "<w:keepNext/>"),
    style("FootnoteText", "footnote text", "Normal", '<w:spacing w:after="40"/>', '<w:sz w:val="18"/>'),
    style("Footer", "footer", "Normal", '<w:tabs><w:tab w:val="right" w:pos="9620"/></w:tabs><w:spacing w:after="0"/>', f'<w:color w:val="{GREY}"/><w:sz w:val="16"/>'),
    style("DefaultParagraphFont", "Default Paragraph Font", None, kind="character"),
    style("VerbatimChar", "Verbatim Char", "DefaultParagraphFont", run='<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/><w:sz w:val="20"/>', kind="character"),
    style("FootnoteReference", "footnote reference", "DefaultParagraphFont", run='<w:vertAlign w:val="superscript"/>', kind="character"),
    style("Hyperlink", "Hyperlink", "DefaultParagraphFont", run=f'<w:color w:val="{RED}"/><w:u w:val="single"/>', kind="character"),
    f'<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="0" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="120" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>',
    f'<w:style w:type="table" w:customStyle="1" w:styleId="Table"><w:name w:val="Table"/><w:basedOn w:val="TableNormal"/><w:qFormat/><w:pPr><w:spacing w:before="50" w:after="50" w:line="252" w:lineRule="auto"/></w:pPr><w:rPr><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr>'
    f'<w:tblPr><w:tblBorders><w:insideH w:val="single" w:sz="4" w:space="0" w:color="{LINE}"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="{LINE}"/></w:tblBorders></w:tblPr>'
    f'<w:tblStylePr w:type="firstRow"><w:rPr><w:b/><w:bCs/></w:rPr><w:tcPr><w:tcBorders><w:bottom w:val="single" w:sz="12" w:space="0" w:color="{INK}"/></w:tcBorders></w:tcPr></w:tblStylePr></w:style>',
]) + "</w:styles>"

field = lambda what: f'<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> {what} </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
FILES = {
    "[Content_Types].xml": f'{HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
    + "".join(f'<Override PartName="/word/{p}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{t}+xml"/>' for p, t in (("document", "document.main"), ("styles", "styles"), ("footer1", "footer"), ("settings", "settings"))) + "</Types>",
    "_rels/.rels": f'{HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
    "word/_rels/document.xml.rels": f'{HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    + "".join(f'<Relationship Id="rId{n}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/{t}" Target="{f}.xml"/>' for n, (t, f) in enumerate((("styles", "styles"), ("footer", "footer1"), ("settings", "settings")), 1)) + "</Relationships>",
    "word/styles.xml": STYLES,
    "word/settings.xml": f'{HEAD}<w:settings {W}><w:defaultTabStop w:val="720"/><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>',
    "word/footer1.xml": f'{HEAD}<w:ftr {W}><w:p><w:pPr><w:pStyle w:val="Footer"/><w:jc w:val="right"/></w:pPr>{field("PAGE")}<w:r><w:t xml:space="preserve"> / </w:t></w:r>{field("NUMPAGES")}</w:p></w:ftr>',
    "word/document.xml": f'{HEAD}<w:document {W}><w:body><w:p><w:pPr><w:pStyle w:val="BodyText"/></w:pPr></w:p><w:sectPr><w:footerReference w:type="default" r:id="rId2"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1190" w:right="1140" w:bottom="1250" w:left="1140" w:header="680" w:footer="620" w:gutter="0"/></w:sectPr></w:body></w:document>',
}


def leftward(name, text):
    """The same, seen from the right: the title begins there, the bar of a quote stands there, and so does the first column of a table."""
    if name == "word/styles.xml":
        for style in ("Title", "Subtitle", "Author", "Date"):
            at = text.index("<w:spacing", text.index(f'w:styleId="{style}"'))
            text = text[:at] + "<w:bidi/>" + text[at:]
        at = text.index("<w:left ", text.index('w:styleId="BlockText"'))
        text = text[:at] + "<w:right " + text[at + len("<w:left "):]
        at = text.index("<w:tblPr>", text.index('w:styleId="Table"')) + len("<w:tblPr>")
        text = text[:at] + "<w:bidiVisual/>" + text[at:]
    return text.replace('<w:jc w:val="right"/>', '<w:jc w:val="left"/>') if name == "word/footer1.xml" else text


for file, font in (("word", "Yu Gothic"), ("word-rtl", "Yu Gothic"), ("word-zh", "Microsoft YaHei"), ("word-tw", "Microsoft JhengHei"), ("word-ko", "Malgun Gothic")):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in FILES.items():
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, (leftward(name, text) if file == "word-rtl" else text).replace("EAST", font))
    to = Path(__file__).resolve().parent.parent / "assets" / "paper" / f"{file}.docx"
    to.parent.mkdir(exist_ok=True)
    to.write_bytes(out.getvalue())
    print(to, len(out.getvalue()), "bytes")
