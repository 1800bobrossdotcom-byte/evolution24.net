#!/usr/bin/env python3
"""The move-in welcome email as a Word file that Rent Manager can import as a letter/email template.

    python3 tools/letterhead/welcome_rm.py [out-dir]

Default out-dir: tools/letterhead/out/welcome. Writes one file per building in welcome_letter.BUILDINGS:
  Welcome Email - <building> - Rent Manager.docx

Why a separate file: Rent Manager's Letter Templates page imports only its own files, Word (DOC, DOCX),
RTF and plain text (rmxhelp: Letters-Templates-Import-Export), not HTML, and it reads anything in
square brackets as a script. So this is the same letter (welcome_letter.py's words) in the simplest
Word that survives the import and an email: one column, no tables, no page header or footer,
email-safe fonts (Georgia and Arial), the pictures embedded rather than linked, and the fill-ins as
Rent Manager's own scripts:
  [Tenant.FirstName]   the tenant's first name   (rmxhelp: Scripts/Class/Tenant, FirstName)
  [Tenant.Unit.Name]   the unit                  (rmxhelp: Scripts/Class/Unit, Name; a child of Tenant)
No other square bracket appears anywhere in the text.
"""
import importlib.util
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "out" / "welcome"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    saved = sys.argv[:]
    sys.argv[1:] = []
    try:
        spec.loader.exec_module(module)
    finally:
        sys.argv[:] = saved
    return module


W = load("welcome_letter", HERE / "welcome_letter.py")      # the words, the buildings, the colours
NAME, UNIT = "[Tenant.FirstName]", "[Tenant.Unit.Name]"
SERIF, SANS = "Georgia", "Arial"
INK, MUTED, TAN, ACCENT = W.INK, W.MUTED, W.TAN, W.ACCENT


def rgb(h):
    return RGBColor.from_string(h)


def font(r, size=11, name=SANS, color=INK, bold=False, italic=False):
    r.font.name, r.font.size, r.font.bold, r.font.italic = name, Pt(size), bold, italic
    r.font.color.rgb = rgb(color)
    rpr = r._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for a in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{a}"), name)
    return r


def para(doc, after=8, before=0, align=None):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before, pf.space_after, pf.line_spacing = Pt(before), Pt(after), 1.2
    if align:
        p.alignment = align
    return p


def text(doc, s, after=8, **kw):
    p = para(doc, after)
    font(p.add_run(s), **kw)
    return p


def link(p, s, url, size=11, bold=False):
    rid = p.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rid)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    f = OxmlElement("w:rFonts")
    for a in ("ascii", "hAnsi", "eastAsia", "cs"):
        f.set(qn(f"w:{a}"), SANS)
    rpr.append(f)
    if bold:
        rpr.append(OxmlElement("w:b"))
    for tag, val in (("w:color", ACCENT), ("w:sz", str(int(size * 2))), ("w:u", "single")):
        e = OxmlElement(tag)
        e.set(qn("w:val"), val)
        rpr.append(e)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = s
    t.set(qn("xml:space"), "preserve")
    r.append(t)
    h.append(r)
    p._p.append(h)


def rule(p, color=TAN, size=8):
    ppr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    for k, v in (("val", "single"), ("sz", str(size)), ("space", "4"), ("color", color)):
        b.set(qn(f"w:{k}"), v)
    bdr.append(b)
    ppr.append(bdr)


def heading(doc, s):
    p = para(doc, 6, 14)
    font(p.add_run(s), 15, SERIF, INK, bold=True)
    rule(p)
    p.paragraph_format.keep_with_next = True


def label(doc, s, after=2):
    p = para(doc, after, 6)
    font(p.add_run(s.upper()), 9, SANS, ACCENT, bold=True)
    return p


def bullet(doc, s):
    p = para(doc, 4)
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.2)
    font(p.add_run("•  " + s))


def make(key, b, logo):
    unit_line = lambda s: s.replace("_____", UNIT)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    for side in ("left_margin", "right_margin"):
        setattr(sec, side, Inches(1))
    sec.top_margin = sec.bottom_margin = Inches(0.8)

    p = para(doc, 10)
    p.add_run().add_picture(str(logo), width=Inches(2.2))
    hero = ROOT / "assets" / "email" / b["hero"]
    if hero.exists():
        p = para(doc, 12)
        p.add_run().add_picture(str(hero), width=Inches(6.5))
    p = para(doc, 14)
    font(p.add_run("Welcome to "), 24, SERIF, INK)
    font(p.add_run(b["name"]), 24, SERIF, ACCENT, italic=True)

    text(doc, f"Hi {NAME},", 10)
    text(doc, W.INTRO[0].replace("301 Central Avenue", b["name"]))
    text(doc, W.INTRO[1], 10)

    label(doc, "Your new address")
    p = para(doc, 12)
    font(p.add_run(f"{b['street']}, Unit {UNIT}"), 13, SERIF, INK, bold=True)
    p.add_run().add_break()
    font(p.add_run(b["csz"]), 13, SERIF, INK, bold=True)

    heading(doc, "Renters insurance")
    text(doc, W.INSURANCE_1)
    text(doc, "You have the option to:", 4)
    for o in W.INSURANCE_OPTIONS:
        bullet(doc, o)
    text(doc, W.INSURANCE_2)
    p = para(doc, 8)
    link(p, W.UPLOAD_LABEL, W.UPLOAD_URL, bold=True)
    text(doc, W.INSURANCE_3)

    e = b["electric"]
    heading(doc, f"{e[1]} – Utility service")
    text(doc, W.RGE_1.replace("Rochester Gas & Electric (RG&E)", e[0]).replace("RG&E", e[1]))
    for k, v, url in (("Phone", e[2], e[3]), ("Website", e[4], e[5])):
        p = para(doc, 2)
        font(p.add_run(f"{k}: "), bold=True)
        link(p, v, url)
    p = para(doc, 8)
    font(p.add_run("Service address: "), bold=True)
    font(p.add_run(f"{b['street']}, Unit {UNIT}, {b['csz']}"))
    text(doc, W.RGE_2.replace("RG&E", e[1]))

    heading(doc, "Utilities and services")
    for k, v in (("Included in your rent", b["included"]), ("Tenant responsibility", b["tenant"])):
        p = para(doc, 4)
        font(p.add_run(f"{k}: "), bold=True)
        font(p.add_run(v))

    heading(doc, "Before you move in")
    text(doc, W.BEFORE.replace("RG&E", e[1]), 4)
    for c in W.CHECKLIST:
        p = para(doc, 4)
        p.paragraph_format.left_indent = Inches(0.1)
        font(p.add_run("☐  " + c.replace("RG&E", e[1])))
    text(doc, W.HELP, 8)
    text(doc, W.CLOSE, 14)

    text(doc, W.SIGN[0], 2)
    text(doc, W.SIGN[1], 0, size=13, name=SERIF, bold=True)
    text(doc, W.SIGN[2], 0, color=MUTED)
    text(doc, W.SIGN[3], 0, color=MUTED)
    p = para(doc, 14)
    link(p, "vicki@evolution24.net", "mailto:vicki@evolution24.net", size=10)
    font(p.add_run(f"  ·  Office {W.build.PHONE}"), 10, color=MUTED)

    p = para(doc, 0, 6)
    rule(p, "DDDDDD", 4)
    p = para(doc, 0)
    font(p.add_run(f"Evolution24 Properties  ·  {W.build.PHONE}  ·  Equal Housing Opportunity"), 9, color=MUTED)

    dest = OUT / f"Welcome Email - {b['name']} - Rent Manager.docx"
    doc.save(dest)
    # nothing but the two scripts may be in square brackets: Rent Manager would try to run it
    import re
    from zipfile import ZipFile
    xml = ZipFile(dest).read("word/document.xml").decode()
    words = re.sub(r"<[^>]+>", "", xml)
    stray = set(re.findall(r"\[[^\]]*\]", words)) - {NAME, UNIT}
    assert not stray, f"stray brackets: {stray}"
    return dest


def main():
    import shutil
    import tempfile
    OUT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp())
    try:
        logo = W.LH.pictures(work)["evolution24"]       # the logo for a light page: tan bars, ink words
        for key, b in W.BUILDINGS.items():
            print("wrote", make(key, b, logo))
    finally:
        shutil.rmtree(work)


if __name__ == "__main__":
    main()
