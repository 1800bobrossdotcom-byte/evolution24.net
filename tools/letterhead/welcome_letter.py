#!/usr/bin/env python3
"""The move-in welcome letter for 301 Central Avenue, as a Google Doc and as an email.

    python3 tools/letterhead/welcome_letter.py [out-dir]

Default out-dir: tools/letterhead/out/welcome. Writes
  301 Central Avenue - Welcome Letter.docx   Vicki's letterhead with the letter, styled; upload it to
                                             Google Drive and open it with Google Docs (see letterhead.py)
  301 Central Avenue - Welcome Letter.pdf    the same, to check how it looks (needs LibreOffice)
  welcome-email.html                         the same letter as an email: open it in a browser, select
                                             all, copy, and paste into a new message
  preview.png                                how the email looks
and puts the email's header picture in assets/email/ (it must be on the website for an inbox to show it).

The words are the leasing team's own letter, unchanged. The fill-ins ([Tenant Name], Unit _____) are
shaded so they are not missed; delete the shading as you fill each in.
"""
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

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


LH = load("letterhead", HERE / "letterhead.py")      # the header, footer, fonts and colours
build = LH.build

# ---------------------------------------------------------------- the buildings
# What differs from one building's welcome letter to the next. Add a building here (its address,
# what the rent includes, its electric company, a photo) and the email is made for it too.
BUILDINGS = {
    "301-central-avenue": dict(
        name="301 Central Avenue", street="301 Central Avenue", csz="Rochester, NY 14605",
        maps="https://www.google.com/maps/search/301+Central+Avenue",
        included="Water and garbage", tenant="Electricity, cable and internet",
        electric=("Rochester Gas & Electric (RG&E)", "RG&E", "1-800-743-2110", "tel:+18007432110", "www.rge.com", "https://www.rge.com"),
        photo="assets/img/301-central-avenue/301-central-avenue-01-exterior-aerial.jpg", crop=(40, .36),
        hero="welcome-301-central.jpg"),
}

# ---------------------------------------------------------------- the letter
FILE = "301 Central Avenue - Welcome Letter"
GREETING = "Hi [Tenant Name],"
INTRO = ["Welcome to 301 Central Avenue! We are excited to have you join our community and look forward to making "
         "your transition into your new home as smooth as possible.",
         "Please review the following information and complete the necessary steps prior to your move-in."]
MAPS = "https://www.google.com/maps/search/301+Central+Avenue"
ADDRESS = ("301 Central Avenue", "Unit _____", "Rochester, NY 14605")
INSURANCE_1 = ("Renters insurance is required throughout the duration of your tenancy. Attached to this email are two "
               "documents outlining your insurance options and enrollment instructions.")
INSURANCE_OPTIONS = ["Enroll in renters insurance through ePremium using the attached enrollment information.",
                     "Obtain your own renters insurance through a third-party provider of your choice."]
INSURANCE_2 = ("If you choose to obtain your own renters insurance, you MUST upload your proof of coverage directly to "
               "ePremium using the link below. Failure to upload and maintain verified coverage will result in "
               "non-compliance charges being applied to your account. Simply obtaining your own policy does not "
               "satisfy this requirement.")
UPLOAD_LABEL = "Third-Party Insurance Upload Link"
UPLOAD_URL = "https://www.epremiuminsurance.com/renters-insurance/Providers/ThirdParty/ThirdPartyUploadRouter.aspx"
INSURANCE_3 = "Please ensure your policy is effective as of your lease start date and remains active throughout your tenancy."
RGE_1 = ("You are responsible for electricity and must contact Rochester Gas & Electric (RG&E) to establish service in "
         "your name, effective as of your lease start date.")
RGE_ROWS = [("Phone", "1-800-743-2110", "tel:+18007432110"), ("Website", "www.rge.com", "https://www.rge.com"),
            ("Service address", "301 Central Avenue, Unit _____, Rochester, NY 14605", MAPS)]
RGE_2 = "Please provide confirmation that service has been transferred into your name prior to move-in."
INCLUDED = ("Included in your rent", "Water and garbage")
TENANT = ("Tenant responsibility", "Electricity, cable and internet")
BEFORE = "Please ensure both your renters insurance and RG&E service are in place prior to your move-in."
CHECKLIST = ["Renters insurance in place", "RG&E service in your name"]
HELP = "If you have any questions or need assistance completing these steps, please do not hesitate to reach out."
CLOSE = "We look forward to welcoming you to your new home!"
SIGN = ("Best,", "Vicki Barone", "Property Manager", "Evolution24 Property Management")

INK, MUTED, TAN, ACCENT = LH.INK, LH.MUTED, LH.TAN, LH.ACCENT
PAPER, FILL = "F4F1EA", "F3E3C8"       # the callouts' ground; the fill-ins' shading


# ---------------------------------------------------------------- the Google Doc
def shade(el_pr, fill):
    shd = OxmlElement("w:shd")
    for k, v in (("val", "clear"), ("color", "auto"), ("fill", fill)):
        shd.set(qn(f"w:{k}"), v)
    el_pr.append(shd)


def run(p, text, size=10.5, name=None, color=None, bold=False, italic=False, fill=None):
    r = LH.font(p.add_run(text), size, name, color, bold, italic)
    if fill:
        shade(r._element.get_or_add_rPr(), fill)
    return r


def link(p, text, url, size=10.5, bold=False):
    """A hyperlink run in the accent colour, underlined."""
    rid = p.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rid)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    for tag, val in (("w:rFonts", None), ("w:b", None), ("w:color", ACCENT), ("w:sz", str(int(size * 2))), ("w:u", "single")):
        if tag == "w:b" and not bold:
            continue
        e = OxmlElement(tag)
        if tag == "w:rFonts":
            for a in ("ascii", "hAnsi", "eastAsia", "cs"):
                e.set(qn(f"w:{a}"), LH.SANS)
        elif val:
            e.set(qn("w:val"), val)
        rpr.append(e)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    r.append(t)
    h.append(r)
    p._p.append(h)


def fillable(p, text, **kw):
    """Text with [brackets] or a blank (_____) shaded, so a fill-in is not missed."""
    import re
    for part in re.split(r"(\[[^\]]+\]|_{3,})", text):
        if part:
            run(p, part, fill=FILL if re.fullmatch(r"\[[^\]]+\]|_{3,}", part) else None, **kw)


def heading(doc, text):
    p = doc.add_paragraph()
    run(p, text, 17, LH.SERIF, INK, bold=True)
    LH.spacing(p, 16, 6, 1.0)
    LH.border(p, "bottom", TAN, 6, 3)
    p.paragraph_format.keep_with_next = True
    return p


def para(doc, text="", after=8, **kw):
    p = doc.add_paragraph()
    if text:
        fillable(p, text, **kw)
    LH.spacing(p, 0, after)
    return p


def bullet(doc, text):
    p = doc.add_paragraph()
    run(p, "•\t" + text)
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.18)
    LH.spacing(p, 0, 4)
    return p


def table(doc, rows, cols, widths):
    t = doc.add_table(rows=rows, cols=cols)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    LH.no_borders(t)
    for i, w in enumerate(widths):
        t.columns[i].width = Inches(w)              # the grid, which Word and LibreOffice read
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Inches(w)
        trpr = row._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:cantSplit"))     # a row never breaks across two pages
    return t


def keep(t):
    """Keep a whole table on one page: every paragraph in it stays with the next."""
    for row in t.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True


def cell_style(cell, fill=None, left=None, pad=(110, 160, 110, 160), top=None):
    """Ground colour, a thick rule down the left edge, and padding (twips: top, left, bottom, right)."""
    tcpr = cell._tc.get_or_add_tcPr()
    if fill:
        shade(tcpr, fill)
    b = OxmlElement("w:tcBorders")
    for side, spec in (("left", left), ("top", top)):
        if spec:
            e = OxmlElement(f"w:{side}")
            for k, v in (("val", "single"), ("sz", str(spec[1])), ("space", "0"), ("color", spec[0])):
                e.set(qn(f"w:{k}"), v)
            b.append(e)
    tcpr.append(b)
    mar = OxmlElement("w:tcMar")
    for side, v in zip(("top", "left", "bottom", "right"), pad):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    tcpr.append(mar)


def gap(doc, pts=6):
    p = doc.add_paragraph()
    LH.spacing(p, 0, 0, 1.0)
    run(p, "", 2)
    p.paragraph_format.space_after = Pt(pts)


def doc_file(dest, pics):
    person = LH.PEOPLE[0]                                    # Vicki's letterhead
    LH.letterhead(person, pics, dest)                        # the header and footer, with the template letter...
    doc = Document(str(dest))
    body = doc.element.body
    for el in list(body):                                    # ...which we clear, keeping the page setup
        if el.tag != qn("w:sectPr"):
            body.remove(el)

    p = para(doc, GREETING, 10)
    for t in INTRO:
        para(doc, t, 8)

    # the address, as a card
    gap(doc, 4)
    t = table(doc, 1, 1, [6.5])
    c = t.rows[0].cells[0]
    cell_style(c, PAPER, (TAN, 36))
    p = c.paragraphs[0]
    run(p, "YOUR NEW ADDRESS", 7.5, color=ACCENT, bold=True)
    LH.spacing(p, 0, 3, 1.0)
    p = c.add_paragraph()
    link(p, ADDRESS[0], MAPS, 15, True)
    run(p, ", ", 15, LH.SERIF, bold=True)
    fillable(p, ADDRESS[1], size=15, name=LH.SERIF, bold=True)
    LH.spacing(p, 0, 0, 1.0)
    p = c.add_paragraph()
    run(p, ADDRESS[2], 15, LH.SERIF, INK, bold=True)
    LH.spacing(p, 0, 0, 1.0)

    heading(doc, "Renters insurance")
    para(doc, INSURANCE_1, 6)
    p = para(doc, "You have the option to:", 4)
    p.paragraph_format.keep_with_next = True
    for o in INSURANCE_OPTIONS:
        bullet(doc, o)
    para(doc, INSURANCE_2, 8).paragraph_format.space_before = Pt(8)
    t = table(doc, 1, 1, [6.5])
    c = t.rows[0].cells[0]
    cell_style(c, INK, (TAN, 36), (140, 200, 140, 200))
    p = c.paragraphs[0]
    run(p, UPLOAD_LABEL.upper(), 7.5, color=TAN, bold=True)
    LH.spacing(p, 0, 3, 1.0)
    p = c.add_paragraph()
    rid = p.part.relate_to(UPLOAD_URL, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rid)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rf = OxmlElement("w:rFonts")
    for a in ("ascii", "hAnsi", "eastAsia", "cs"):
        rf.set(qn(f"w:{a}"), LH.SANS)
    col = OxmlElement("w:color")
    col.set(qn("w:val"), "E5E6D3")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "17")
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    for e in (rf, col, sz, u):
        rpr.append(e)
    r.append(rpr)
    tt = OxmlElement("w:t")
    tt.text = UPLOAD_URL
    r.append(tt)
    h.append(r)
    p._p.append(h)
    LH.spacing(p, 0, 0, 1.15)
    gap(doc, 8)
    para(doc, INSURANCE_3, 8)

    heading(doc, "RG&E – Utility service")
    para(doc, RGE_1, 6).paragraph_format.keep_with_next = True
    t = table(doc, len(RGE_ROWS), 2, [1.4, 5.1])
    for i, (k, v, url) in enumerate(RGE_ROWS):
        a, b = t.rows[i].cells
        for cell in (a, b):
            cell_style(cell, None, None, (70, 0, 70, 100), top=(PAPER.replace("F4F1EA", "E4DFD2"), 4) if i else None)
        run(a.paragraphs[0], k.upper(), 7.5, color=ACCENT, bold=True)
        LH.spacing(a.paragraphs[0], 0, 0, 1.0)
        pb = b.paragraphs[0]
        if "_____" in v:
            link(pb, "301 Central Avenue", url)
            fillable(pb, ", Unit _____, Rochester, NY 14605")
        else:
            link(pb, v, url)
        LH.spacing(pb, 0, 0, 1.0)
    keep(t)
    gap(doc, 6)
    para(doc, RGE_2, 8)

    heading(doc, "Utilities and services")
    t = table(doc, 1, 2, [3.2, 3.3])
    for cell, (k, v) in zip(t.rows[0].cells, (INCLUDED, TENANT)):
        cell_style(cell, PAPER, (TAN, 36), (110, 160, 110, 120))
        p = cell.paragraphs[0]
        run(p, k.upper(), 7.5, color=ACCENT, bold=True)
        LH.spacing(p, 0, 3, 1.0)
        p = cell.add_paragraph()
        run(p, v, 12.5, LH.SERIF, INK, bold=True)
        LH.spacing(p, 0, 0, 1.0)
    gap(doc, 10)

    # the closing reminder, as a checklist
    t = table(doc, 1, 1, [6.5])
    c = t.rows[0].cells[0]
    cell_style(c, INK, None, (170, 220, 170, 220))
    p = c.paragraphs[0]
    run(p, "BEFORE YOU MOVE IN", 7.5, color=TAN, bold=True)
    LH.spacing(p, 0, 5, 1.0)
    p = c.add_paragraph()
    run(p, BEFORE, 10.5, color="E5E6D3")
    LH.spacing(p, 0, 6, 1.2)
    for item in CHECKLIST:
        p = c.add_paragraph()
        run(p, "☐  ", 12, color=TAN)
        run(p, item, 10.5, color="FFFFFF", bold=True)
        LH.spacing(p, 0, 2, 1.1)
    gap(doc, 10)

    para(doc, HELP, 8)
    para(doc, CLOSE, 6)
    p = para(doc, SIGN[0], 14)
    p.paragraph_format.keep_with_next = True
    p = doc.add_paragraph()
    run(p, SIGN[1], 17, LH.SERIF, INK, bold=True)
    LH.spacing(p, 0, 0, 1.0)
    p.paragraph_format.keep_with_next = True
    for line in SIGN[2:]:
        p = doc.add_paragraph()
        run(p, line, 9, color=MUTED)
        LH.spacing(p, 0, 0, 1.1)
    doc.core_properties.title = FILE
    doc.core_properties.author = build.NAME
    doc.save(str(dest))


# ---------------------------------------------------------------- the email
SERIF_E = "Georgia, 'Times New Roman', serif"
SANS_E = "Arial, 'Helvetica Neue', Helvetica, sans-serif"
HOST = f"{build.SITE}/assets/email"


def fill_html(text):
    """Shade [fill-ins] and blanks."""
    import re
    from html import escape
    out = []
    for part in re.split(r"(\[[^\]]+\]|_{3,})", text):
        if re.fullmatch(r"\[[^\]]+\]|_{3,}", part or ""):
            out.append(f'<span style="background:#{FILL};padding:0 3px">{escape(part)}</span>')
        else:
            out.append(escape(part))
    return "".join(out)


def tok(text):
    """The fill-ins as plain tokens, for Rent Manager's merge fields to replace."""
    return text.replace("[Tenant Name]", "{{TENANT_NAME}}").replace("_____", "{{UNIT}}")


def email_html(base=HOST, key="301-central-avenue", tokens=False):
    b = BUILDINGS[key]
    fh = (lambda t: tok(t)) if tokens else fill_html
    rge_rows = [("Phone", b["electric"][2], b["electric"][3]), ("Website", b["electric"][4], b["electric"][5]),
                ("Service address", f"{b['street']}, Unit _____, {b['csz']}", b["maps"])]
    a = f'style="color:#{ACCENT};text-decoration:underline"'
    p = lambda t, pad="0 0 14px": f'<p style="margin:{pad};font:16px/1.6 {SANS_E};color:#{INK}">{t}</p>'
    kick = lambda t, c=ACCENT: f'<div style="font:bold 11px/1.2 {SANS_E};letter-spacing:2px;text-transform:uppercase;color:#{c}">{t}</div>'
    h2 = lambda t: (f'<div style="margin:30px 0 12px;padding-bottom:6px;border-bottom:1px solid #{TAN};font:bold 24px/1.2 {SERIF_E};color:#{INK}">{t}</div>')
    box = lambda inner, bg, left=True, pad="16px 20px": (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:6px 0 14px"><tr>'
        f'<td bgcolor="#{bg}" style="background:#{bg};{f"border-left:4px solid #{TAN};" if left else ""}padding:{pad}">{inner}</td></tr></table>')
    rows = "".join(
        f'<tr><td width="130" valign="top" style="padding:9px 0;border-top:{"1px solid #E4DFD2" if i else "0"};font:bold 11px/1.5 {SANS_E};letter-spacing:2px;text-transform:uppercase;color:#{ACCENT}">{k}</td>'
        f'<td valign="top" style="padding:9px 0;border-top:{"1px solid #E4DFD2" if i else "0"};font:16px/1.5 {SANS_E};color:#{INK}">'
        + (f'<a href="{url}" {a}>{b["street"]}</a>{fh(f", Unit _____, {b["csz"]}")}' if "_____" in v else f'<a href="{url}" {a}>{v}</a>')
        + '</td></tr>' for i, (k, v, url) in enumerate(rge_rows))
    two = "".join(
        f'<td width="50%" valign="top" bgcolor="#{PAPER}" style="background:#{PAPER};border-left:4px solid #{TAN};padding:14px 16px">'
        f'{kick(k)}<div style="padding-top:5px;font:bold 18px/1.3 {SERIF_E};color:#{INK}">{v}</div></td>' + ('<td width="12"></td>' if i == 0 else "")
        for i, (k, v) in enumerate((('Included in your rent', b['included']), ('Tenant responsibility', b['tenant']))))
    bullets = "".join(f'<li style="margin:0 0 6px;font:16px/1.55 {SANS_E};color:#{INK}">{o}</li>' for o in INSURANCE_OPTIONS)
    checks = "".join(f'<div style="padding-top:6px;font:bold 15px/1.4 {SANS_E};color:#ffffff"><span style="color:#{TAN};font-size:18px">&#9744;</span>&nbsp; {c}</div>' for c in CHECKLIST)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Welcome to {b['name']}</title></head>
<body style="margin:0;padding:0;background:#EBE6DA">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#EBE6DA"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:600px;max-width:600px;background:#{PAPER}">
 <tr><td bgcolor="#{INK}" style="background:#{INK};padding:28px 40px 22px"><img src="{base}/review-logo.png" width="190" alt="Evolution24 Properties" style="display:block;width:190px;height:auto;border:0"></td></tr>
 <tr><td bgcolor="#{INK}" style="background:#{INK};padding:0 40px 30px">{kick("Move-in information", TAN)}
   <div style="padding-top:8px;font:normal 40px/1.05 {SERIF_E};color:#ffffff">Welcome to <i style="color:#{TAN}">{b['name']}</i></div></td></tr>
 <tr><td style="font-size:0;line-height:0"><img src="{base}/{b['hero']}" width="600" alt="{b['name']}, Rochester" style="display:block;width:100%;max-width:600px;height:auto;border:0"></td></tr>
 <tr><td style="padding:34px 40px 8px">
  {p(fh(GREETING), "0 0 14px")}
  {p(INTRO[0])}{p(INTRO[1], "0 0 16px")}
  {box(kick("Your new address") + f'<div style="padding-top:6px;font:bold 22px/1.3 {SERIF_E};color:#{INK}"><a href="{b['maps']}" style="color:#{INK};text-decoration:underline">{b['street']}</a>, {fh(ADDRESS[1])}<br>{b['csz']}</div>', PAPER)}

  {h2("Renters insurance")}
  {p(INSURANCE_1)}{p("You have the option to:", "0 0 8px")}
  <ul style="margin:0 0 14px;padding-left:22px">{bullets}</ul>
  {p(INSURANCE_2)}
  {box(kick("Third-party insurance upload link", TAN) + f'<div style="padding-top:6px;font:15px/1.5 {SANS_E};word-break:break-all"><a href="{UPLOAD_URL}" style="color:#E5E6D3;text-decoration:underline">{UPLOAD_URL}</a></div>', INK, True, "16px 20px")}
  {p(INSURANCE_3)}

  {h2("RG&amp;E – Utility service")}
  {p(RGE_1)}
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 14px">{rows}</table>
  {p(RGE_2)}

  {h2("Utilities and services")}
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 16px"><tr>{two}</tr></table>
  {box(kick("Before you move in", TAN) + f'<div style="padding:6px 0 4px;font:16px/1.55 {SANS_E};color:#E5E6D3">{BEFORE}</div>{checks}', INK, False, "18px 22px")}

  {p(HELP, "8px 0 14px")}
  {p(CLOSE, "0 0 18px")}
  <p style="margin:0 0 4px;font:16px/1.6 {SANS_E};color:#{INK}">{SIGN[0]}</p>
  <div style="font:bold 22px/1.2 {SERIF_E};color:#{INK}">{SIGN[1]}</div>
  <div style="font:13px/1.5 {SANS_E};color:#{MUTED}">{SIGN[2]}<br>{SIGN[3]}<br><a href="mailto:vicki@evolution24.net" style="color:#{ACCENT};text-decoration:none">vicki@evolution24.net</a> &middot; Office {build.PHONE}</div>
 </td></tr>
 <tr><td height="34" style="font-size:0;line-height:0">&nbsp;</td></tr>
 <tr><td bgcolor="#{INK}" style="background:#{INK};padding:22px 40px">
  <div style="font:12px/1.6 {SANS_E};color:#b9b6aa">Evolution24 Properties &middot; {build.OFFICE['street']}, {build.OFFICE['city']}, NY {build.OFFICE['zip']}<br>
   <a href="{build.SITE}/" style="color:#{TAN};text-decoration:none">evolution24.net</a> &middot; {build.PHONE} &middot; Equal Housing Opportunity</div>
 </td></tr>
</table></td></tr></table></body></html>"""


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    work = OUT / "work"
    work.mkdir()
    old = HERE / "out" / "work"
    if all((old / f"{n}.png").exists() for n in ("evolution24", "eho")):
        pics = {n: old / f"{n}.png" for n in ("evolution24", "charlotte-square", "eho")}
    else:
        pics = LH.pictures(work)

    dest = OUT / f"{FILE}.docx"
    doc_file(dest, pics)
    soffice = shutil.which("soffice")
    if soffice:
        subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(OUT), str(dest)], check=True, capture_output=True)

    site = ROOT / "assets" / "email"
    site.mkdir(parents=True, exist_ok=True)
    script = r"""
const pw = require('playwright'); (async () => { const b = await pw.chromium.launch();
  const p = await b.newPage({ viewport: { width: 700, height: 900 } });
  await p.goto('file://' + process.argv[1], { waitUntil: 'load' });
  await p.screenshot({ path: process.argv[2], fullPage: true }); await b.close(); })();"""
    for key, b in BUILDINGS.items():
        src = Image.open(ROOT / b["photo"]).convert("RGB")
        w, h = src.size
        top, ratio = b["crop"]
        src.crop((0, top, w, top + round(w * ratio))).save(site / b["hero"], quality=88, subsampling=0, optimize=True)
        slug = key.replace("-avenue", "").replace("-street", "")
        (OUT / f"welcome-email-{slug}.html").write_text(email_html(key=key))                 # to read, with the fill-ins shaded
        rm = email_html(key=key, tokens=True)                                                # for Rent Manager: tokens to replace
        (OUT / f"welcome-email-{slug}-rent-manager.html").write_text(rm)
        (OUT / f"welcome-email-{slug}-rent-manager-body.html").write_text(rm[rm.index("<body"):].split(">", 1)[1].rsplit("</body>", 1)[0].strip())
        (work / f"preview-{slug}.html").write_text(email_html(site.as_uri(), key))
        subprocess.run(["node", "-e", script, str(work / f"preview-{slug}.html"), str(OUT / f"preview-{slug}.png")], check=True)
    shutil.rmtree(work)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
