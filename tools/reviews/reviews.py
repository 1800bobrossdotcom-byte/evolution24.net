#!/usr/bin/env python3
"""Ask residents for a Google review: a flyer, review stickers and an email, in the brand's look.

    python3 tools/reviews/reviews.py [out-dir]

Default out-dir: tools/reviews/out. Writes
  flyer/review-flyer.pdf          8.5 x 11 in, for the office printer (and a PNG preview)
  stickers/round-2.5in.pdf        one 2.5 in round sticker, 1/8 in bleed, for a sticker printer
  stickers/square-2in.pdf         one 2 in square sticker, 1/8 in bleed
  stickers/sheet-round-letter.pdf twelve 2.5 in rounds on a letter sheet, to print and cut in-house
  stickers/sheet-square-letter.pdf twelve 2 in squares on a letter sheet
  email/review-request.html       the email blast (tables and inline styles, so mail apps draw it right)
  email/review-request.txt        its plain-text twin, and the subject lines
and, kept in git because the email's pictures must be on the website to show in an inbox,
  assets/email/                   the email's logo, picture and QR code.

Where the QR codes go: REVIEW_URL, the Google Business Profile's own review link, straight to
Google (not through our site), so a printed code never depends on our website being up. The
short address people can type, evolution24.net/review, is a redirect to the same link
(REDIRECTS in scripts/build.py).

Wording rules: it asks every resident for an honest review, and says so; it offers nothing in
return and never asks for stars. Google's policy and the FTC's rule on reviews both forbid
paying for reviews and steering only happy customers to them. It says nothing about who a home
is for.

Needs Playwright (drawing), segno (QR codes) and Pillow.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import segno
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "out"
SITE_ASSETS = ROOT / "assets" / "email"
REVIEW_URL = "https://g.page/r/CZn4J6gmovw8EBM/review"
SHORT_URL = "evolution24.net/review"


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


build = load("build", ROOT / "scripts/build.py")
PHONE, SITE = build.PHONE, build.SITE
ADDRESS = f"{build.OFFICE['street']}, {build.OFFICE['city']}, NY {build.OFFICE['zip']}"
EHO = build.EHO.replace('fill="currentColor"', 'fill="currentColor"')
FONTS = (ROOT / "assets/fonts").as_uri()
INK, PAPER, PAPER2, TAN, ACCENT, MUTED = "#151613", "#f4f1ea", "#ebe6da", "#debb92", "#8a6232", "#5c5d55"
STAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2l3.09 6.26 6.91 1-5 4.87 1.18 6.87L12 17.77l-6.18 3.23L7 14.13 2 9.26l6.91-1z" fill="currentColor"/></svg>'


def photo(slug, name):
    return (ROOT / f"assets/img/{slug}/{slug}-{name}.jpg").as_uri()


def qr_svg(dark=INK, light="#ffffff", border=2):
    return segno.make(REVIEW_URL, error="m").svg_inline(scale=10, border=border, dark=dark, light=light, omitsize=True)


def stars(size, color=TAN, gap=None):
    gap = size * .18 if gap is None else gap
    return (f'<div style="display:inline-flex;gap:{gap}pt;color:{color}">'
            + "".join(f'<span style="width:{size}pt;height:{size}pt;display:block">{STAR}</span>' for _ in range(5)) + "</div>")


def lockup(colors):
    return build.standalone_lockup(colors).replace("<svg ", '<svg style="display:block;width:100%;height:auto" ', 1)


CSS = f"""
@font-face {{ font-family: 'Instrument Serif'; src: url('{FONTS}/instrument-serif-latin.woff2') format('woff2'); font-weight: 400; }}
@font-face {{ font-family: 'Instrument Serif'; src: url('{FONTS}/instrument-serif-italic-latin.woff2') format('woff2'); font-style: italic; font-weight: 400; }}
@font-face {{ font-family: 'Manrope'; src: url('{FONTS}/manrope-latin.woff2') format('woff2'); font-weight: 200 800; }}
:root {{ --ink:{INK}; --paper:{PAPER}; --paper2:{PAPER2}; --tan:{TAN}; --accent:{ACCENT}; --muted:{MUTED};
  --serif:'Instrument Serif', Georgia, serif; --sans:'Manrope', Arial, sans-serif; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font-family: var(--sans); color: var(--ink); font-variant-numeric: lining-nums; font-feature-settings: 'lnum' 1; }}
.sheet {{ position: relative; overflow: hidden; break-after: page; }}
.sheet:last-child {{ break-after: auto; }}
.serif {{ font-family: var(--serif); }}
em {{ font-style: italic; }}
.qr svg {{ display: block; width: 100%; height: auto; }}
.photo {{ background-size: cover; background-position: center; }}
.kicker {{ font: 800 8pt/1.2 var(--sans); letter-spacing: .26em; text-transform: uppercase; color: var(--accent); }}
.dark .kicker {{ color: var(--tan); }}
.eho svg {{ width: 1.5em; height: 1.5em; vertical-align: -.35em; }}
"""


def page(body, size):
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}@page {{ size: {size}; margin: 0; }}</style></head><body>{body}</body></html>'


# ---------------------------------------------------------------- the flyer
def flyer():
    steps = [("Scan", "Point your phone's camera at the code."),
             ("Rate", "Pick your stars with your Google account."),
             ("Share", "Add a few words about living here, good or not so good.")]
    step_html = "".join(
        f'<div style="display:grid;grid-template-columns:.5in 1fr;align-items:center;padding:7pt 0;border-bottom:.6pt solid var(--paper2)">'
        f'<div class="serif" style="font-size:30pt;line-height:1;color:var(--accent)">{i}</div>'
        f'<div><div style="font:800 9pt/1.2 var(--sans);letter-spacing:.2em;text-transform:uppercase">{a}</div>'
        f'<div style="margin-top:3pt;font:500 10.5pt/1.4 var(--sans);color:var(--muted)">{b}</div></div></div>'
        for i, (a, b) in enumerate(steps, 1))
    strip = "".join(
        f'<div><div class="photo" style="height:1.2in;background-image:url(\'{p}\');background-position:{pos}"></div>'
        f'<div style="margin-top:5pt;font:700 6.6pt/1.2 var(--sans);letter-spacing:.2em;text-transform:uppercase;color:var(--muted)">{cap}</div></div>'
        for p, pos, cap in [(photo("water-street", "01-exterior"), "50% 40%", "Water Street"),
                            (photo("biltmore", "u-20-cd94320b"), "50% 60%", "The Biltmore"),
                            (photo("121-park-drive", "01-exterior"), "50% 60%", "121 Park Drive")])
    return f"""<div class="sheet" style="width:8.5in;height:11in;padding:.4in;background:#fff">
 <div style="height:100%;display:grid;grid-template-rows:3.75in 1fr auto;background:var(--paper)">
  <div class="dark" style="display:grid;grid-template-columns:1fr 2.9in;background:var(--ink);color:#fff;overflow:hidden">
    <div style="padding:.4in 0 .36in .5in;display:flex;flex-direction:column">
      <div style="width:1.9in">{lockup((TAN, "#e5e6d3"))}</div>
      <div style="margin-top:auto">
        <div class="kicker">Resident reviews</div>
        <div class="serif" style="margin-top:6pt;font-size:64pt;line-height:.9;color:#fff">How’s <em style="color:var(--tan)">home?</em></div>
        <div style="margin-top:10pt;max-width:3.7in;font:500 10.5pt/1.5 var(--sans);color:#cfcbbe">Your honest review helps the next neighbor find a place they’ll love, and helps us get better.</div>
      </div>
    </div>
    <div class="photo" style="margin:.35in .45in 0 0;border-radius:1.45in 1.45in 0 0;background-image:url('{photo("biltmore", "01-lobby")}');background-position:50% 35%"></div>
  </div>
  <div style="padding:.22in .5in 0;display:grid;grid-template-columns:2.35in 1fr;gap:.5in;align-items:center">
    <div style="text-align:center">
      <div class="qr" style="background:#fff;padding:6pt;border:1.6pt solid var(--ink);border-radius:6pt">{qr_svg()}</div>
      <div style="margin-top:7pt">{stars(13)}</div>
      <div class="serif" style="margin-top:4pt;font-size:18pt;line-height:1">Review us on Google</div>
      <div style="margin-top:5pt;font:700 8pt/1.2 var(--sans);letter-spacing:.12em;color:var(--accent)">{SHORT_URL}</div>
    </div>
    <div>{step_html}
      <div style="margin-top:12pt;font:500 9pt/1.5 var(--sans);color:var(--muted)">Takes about a minute. Reviews are public and show the name on your Google account.</div>
    </div>
  </div>
  <div style="padding:.16in .5in .26in">
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:.16in">{strip}</div>
    <div style="margin-top:.14in;padding-top:.12in;border-top:1pt solid var(--tan);display:flex;justify-content:space-between;align-items:flex-end;gap:.3in">
      <div><div class="kicker">Something we should fix?</div>
        <div style="margin-top:4pt;font:500 9.5pt/1.45 var(--sans);max-width:3.4in">Tell us directly and we'll make it right: <b>{PHONE}</b> · evolution24.net. You're always welcome to say it in a review too.</div></div>
      <div style="text-align:right;font:500 6.6pt/1.4 var(--sans);color:var(--muted)">Evolution24 Properties<br>{ADDRESS}<br><span class="eho">{EHO}</span> Equal Housing Opportunity</div>
    </div>
  </div>
 </div></div>"""


# ---------------------------------------------------------------- the stickers
BLEED = .125


def bled(w, h, inner, bg):
    """A piece w x h inches with a bleed all round: the colour runs to the edge, the design stays inside."""
    return (f'<div class="sheet" style="width:{w + 2 * BLEED}in;height:{h + 2 * BLEED}in;background:{bg}">'
            f'<div style="position:absolute;left:{BLEED}in;top:{BLEED}in;width:{w}in;height:{h}in">{inner}</div></div>')


def round_sticker(d):
    """d inches across: ring of words, five stars, the code and the name."""
    s = d / 2.5
    return f"""<div style="position:absolute;inset:0;border-radius:50%;background:var(--ink);color:#fff;overflow:hidden">
  <svg viewBox="0 0 250 250" style="position:absolute;inset:0;width:100%;height:100%" aria-hidden="true">
    <defs><path id="rg" d="M125 125m-103 0a103 103 0 1 1 206 0a103 103 0 1 1-206 0"/></defs>
    <text style="font:800 12.5px Manrope;letter-spacing:.22em;text-transform:uppercase;fill:{TAN}">
      <textPath href="#rg" textLength="640" lengthAdjust="spacing">Scan to review · Scan to review · Scan to review · </textPath></text></svg>
  <div style="position:absolute;left:0;right:0;top:{.44 * s}in;text-align:center">{stars(7.2 * s, TAN)}</div>
  <div class="qr" style="position:absolute;left:{.7 * s}in;top:{.64 * s}in;width:{1.1 * s}in;background:#fff;padding:{2.5 * s}pt;border-radius:{4 * s}pt">{qr_svg(border=1)}</div>
  <div class="serif" style="position:absolute;left:0;right:0;top:{1.93 * s}in;text-align:center;font-size:{13 * s}pt;line-height:1;color:#fff">Review <em style="color:{TAN}">Evolution24</em></div>
</div>"""


def square_sticker():
    return f"""<div style="position:absolute;inset:0;background:var(--paper);display:grid;grid-template-rows:auto 1fr auto;padding:.13in .14in .12in;text-align:center">
  <div style="font:800 6pt/1 var(--sans);letter-spacing:.22em;text-transform:uppercase;color:var(--accent)">How’s home?</div>
  <div class="qr" style="margin:.07in auto;width:1.17in;background:#fff;padding:3pt;border:1pt solid var(--ink);border-radius:3pt;align-self:center">{qr_svg(border=1)}</div>
  <div><div>{stars(8, ACCENT)}</div><div class="serif" style="margin-top:2pt;font-size:12pt;line-height:1.05">Review us <em>on Google</em></div></div>
</div>"""


def stickers():
    rnd = bled(2.5, 2.5, round_sticker(2.5), "var(--ink)")
    sq = bled(2, 2, square_sticker(), "var(--paper)")
    cut = lambda radius: f'<div style="position:absolute;inset:-1pt;border-radius:{radius};border:.4pt solid #bbb"></div>'
    rounds = "".join(f'<div style="position:relative;width:2.5in;height:2.5in">{round_sticker(2.5)}{cut("50%")}</div>' for _ in range(12))
    squares = "".join(f'<div style="position:relative;width:2in;height:2in;border:.4pt solid #bbb">{square_sticker()}</div>' for _ in range(12))
    grid = lambda cells, cols, gap: (f'<div class="sheet" style="width:8.5in;height:11in;background:#fff;display:grid;place-content:center">'
                                      f'<div style="display:grid;grid-template-columns:repeat({cols},auto);gap:{gap}">{cells}</div></div>')
    return {"round-2.5in": (rnd, 2.5 + 2 * BLEED, 2.5 + 2 * BLEED), "square-2in": (sq, 2 + 2 * BLEED, 2 + 2 * BLEED),
            "sheet-round-letter": (grid(rounds, 3, ".12in .25in"), 8.5, 11), "sheet-square-letter": (grid(squares, 3, ".3in .5in"), 8.5, 11)}


# ---------------------------------------------------------------- the email's pictures
def email_assets(work):
    """Logo, picture and QR code for the email, written to assets/email/ (they must be on the website for an inbox to show them)."""
    SITE_ASSETS.mkdir(parents=True, exist_ok=True)
    src = Image.open(ROOT / "assets/img/biltmore/biltmore-01-lobby.jpg").convert("RGB")
    w, h = src.size
    top = round(h * .13)
    hero = src.crop((0, top, w, top + round(w * .5)))                 # a wide slice of the lobby
    hero.save(SITE_ASSETS / "review-hero.jpg", quality=88, subsampling=0, optimize=True)
    segno.make(REVIEW_URL, error="m").save(SITE_ASSETS / "review-qr.png", scale=8, border=2, dark=INK, light="#ffffff")
    html = work / "email-logo.html"
    html.write_text(page(f'<div id="l" style="width:560px;background:transparent">{lockup((TAN, "#e5e6d3"))}</div>', "560px 140px"))
    return html


# ---------------------------------------------------------------- the email
SUBJECTS = ["How’s home? Tell us in a minute", "Your review helps your neighbors (and us)", "A quick favor, from your Evolution24 team"]


def email():
    base = f"{SITE}/assets/email"
    serif = "Georgia, 'Times New Roman', serif"
    sans = "'Manrope', 'Helvetica Neue', Helvetica, Arial, sans-serif"
    step = lambda n, a, b: (f'<tr><td width="44" valign="top" style="padding:10px 0;font:italic 30px/1 {serif};color:{ACCENT}">{n}</td>'
                            f'<td valign="top" style="padding:10px 0;border-bottom:1px solid {PAPER2}">'
                            f'<div style="font:800 12px/1.3 {sans};letter-spacing:2px;text-transform:uppercase;color:{INK}">{a}</div>'
                            f'<div style="padding-top:3px;font:500 15px/1.5 {sans};color:{MUTED}">{b}</div></td></tr>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light">
<title>How’s home? Tell us in a minute</title>
<style>
  @media only screen and (max-width: 620px) {{ .w {{ width: 100% !important; }} .px {{ padding-left: 24px !important; padding-right: 24px !important; }}
    .h1 {{ font-size: 44px !important; }} .stack {{ display: block !important; width: 100% !important; text-align: center !important; }} .hide {{ display: none !important; }} }}
</style></head>
<body style="margin:0;padding:0;background:{PAPER2};">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;font-size:1px;line-height:1px;color:{PAPER2}">Your honest review helps the next neighbor find a place they'll love. It takes about a minute.&#847;&zwnj;&nbsp;&#847;&zwnj;&nbsp;&#847;&zwnj;&nbsp;&#847;&zwnj;&nbsp;&#847;&zwnj;&nbsp;</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{PAPER2}"><tr><td align="center" style="padding:24px 12px">
 <table role="presentation" class="w" width="600" cellpadding="0" cellspacing="0" border="0" style="width:600px;max-width:600px;background:{PAPER}">
  <tr><td bgcolor="{INK}" align="left" class="px" style="padding:30px 40px 26px;background:{INK}">
    <img src="{base}/review-logo.png" width="190" alt="Evolution24 Properties" style="display:block;width:190px;height:auto;border:0">
  </td></tr>
  <tr><td bgcolor="{INK}" class="px" style="padding:0 40px 36px;background:{INK}">
    <div style="font:800 11px/1.2 {sans};letter-spacing:3px;text-transform:uppercase;color:{TAN}">Resident reviews</div>
    <div class="h1" style="padding-top:10px;font:400 64px/0.95 {serif};color:#ffffff">How’s <i style="color:{TAN}">home?</i></div>
  </td></tr>
  <tr><td style="font-size:0;line-height:0"><img src="{base}/review-hero.jpg" width="600" alt="The restored lobby at The Biltmore" style="display:block;width:100%;max-width:600px;height:auto;border:0"></td></tr>
  <tr><td class="px" style="padding:36px 40px 8px">
    <div style="font:500 17px/1.6 {sans};color:{INK}">Hello from your Evolution24 team,</div>
    <div style="padding-top:14px;font:500 16px/1.65 {sans};color:{INK}">We'd love to hear what it's really like to live in your home. A short, honest Google review helps the next neighbor find a place they'll love, and it shows us what to keep doing and what to fix.</div>
    <div style="padding-top:14px;font:500 16px/1.65 {sans};color:{INK}">Good, bad or somewhere in between, we want to read it. It takes about a minute.</div>
  </td></tr>
  <tr><td align="center" class="px" style="padding:22px 40px 10px">
    <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr><td bgcolor="{INK}" style="border-radius:3px;background:{INK}">
      <a href="{REVIEW_URL}" style="display:inline-block;padding:18px 38px;font:800 13px/1 {sans};letter-spacing:2.5px;text-transform:uppercase;color:{TAN};text-decoration:none">Write a review &nbsp;&rarr;</a>
    </td></tr></table>
    <div style="padding-top:12px;font:500 13px/1.5 {sans};color:{MUTED}">Or visit <a href="{REVIEW_URL}" style="color:{ACCENT};text-decoration:underline">{SHORT_URL}</a></div>
  </td></tr>
  <tr><td class="px" style="padding:26px 40px 8px">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>
      <td class="stack" valign="top" style="padding-right:24px">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
          {step(1, "Tap the button", "On your phone or your computer.")}
          {step(2, "Pick your stars", "You'll sign in with your Google account.")}
          {step(3, "Add a few words", "Tell us what living here is like, the good and the not so good.")}
        </table></td>
      <td class="stack hide" width="150" valign="top" align="center" style="padding-top:10px">
        <img src="{base}/review-qr.png" width="140" alt="QR code to the review page" style="display:block;width:140px;height:140px;border:1px solid {INK};border-radius:4px">
        <div style="padding-top:8px;font:700 10px/1.4 {sans};letter-spacing:2px;text-transform:uppercase;color:{MUTED}">On a computer?<br>Scan with your phone</div></td>
    </tr></table>
  </td></tr>
  <tr><td class="px" style="padding:22px 40px 34px">
    <div style="padding:18px 20px;background:{PAPER2};border-left:3px solid {TAN}">
      <div style="font:800 11px/1.2 {sans};letter-spacing:2.5px;text-transform:uppercase;color:{ACCENT}">Something we should fix?</div>
      <div style="padding-top:6px;font:500 15px/1.55 {sans};color:{INK}">Tell us directly and we'll make it right: call <a href="tel:+15857597117" style="color:{INK};font-weight:700;text-decoration:none">{PHONE}</a>. You're always welcome to say it in a review too.</div>
    </div>
    <div style="padding-top:22px;font:500 16px/1.6 {sans};color:{INK}">Thank you for making your home with us.<br><span style="font:italic 20px/1.6 {serif}">The Evolution24 team</span></div>
  </td></tr>
  <tr><td bgcolor="{INK}" class="px" style="padding:26px 40px;background:{INK}">
    <div style="font:500 12px/1.6 {sans};color:#b9b6aa">Evolution24 Properties &middot; {ADDRESS}<br>
      <a href="{SITE}/" style="color:{TAN};text-decoration:none">evolution24.net</a> &middot; {PHONE}</div>
    <div style="padding-top:12px;font:500 11px/1.6 {sans};color:#8f8c82">Reviews are public on Google and show the name on your Google account. We are an Equal Housing Opportunity provider.<br>
      You're receiving this because you're a resident of an Evolution24 building. <a href="{{{{UNSUBSCRIBE_URL}}}}" style="color:#b9b6aa;text-decoration:underline">Unsubscribe</a></div>
  </td></tr>
 </table></td></tr></table></body></html>"""


def email_text():
    return f"""SUBJECT LINES (pick one; the first is the strongest)
  1. {SUBJECTS[0]}
  2. {SUBJECTS[1]}
  3. {SUBJECTS[2]}
PREVIEW TEXT: Your honest review helps the next neighbor find a place they'll love. It takes about a minute.

--- plain-text version ---

How’s home?

Hello from your Evolution24 team,

We'd love to hear what it's really like to live in your home. A short, honest Google review helps the next neighbor find a place they'll love, and it shows us what to keep doing and what to fix.

Good, bad or somewhere in between, we want to read it. It takes about a minute.

Write a review: {REVIEW_URL}
(or visit {SHORT_URL})

1. Open the link, on your phone or your computer.
2. Pick your stars. You'll sign in with your Google account.
3. Add a few words about what living here is like, the good and the not so good.

Something we should fix? Tell us directly and we'll make it right: call {PHONE}. You're always welcome to say it in a review too.

Thank you for making your home with us.
The Evolution24 team

Evolution24 Properties · {ADDRESS}
evolution24.net · {PHONE}
Reviews are public on Google and show the name on your Google account. Equal Housing Opportunity.
You're receiving this because you're a resident of an Evolution24 building. Unsubscribe: {{{{UNSUBSCRIBE_URL}}}}
"""


# ---------------------------------------------------------------- drawing
def draw(jobs):
    """Each job: html, pdf path or None, png path, w and h in inches (pdf), scale."""
    script = r"""
const pw = require('playwright'); const jobs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
(async () => { const b = await pw.chromium.launch();
  for (const j of jobs) {
    const p = await b.newPage({ deviceScaleFactor: j.scale || 2, viewport: { width: Math.ceil(j.vw), height: Math.ceil(j.vh) } });
    await p.goto('file://' + j.html, { waitUntil: 'networkidle' }); await p.evaluate(() => document.fonts.ready);
    if (j.pdf) await p.pdf({ path: j.pdf, width: j.w + 'in', height: j.h + 'in', printBackground: true, preferCSSPageSize: true });
    if (j.png) { const el = await p.$(j.sel || '.sheet'); await (el || p).screenshot({ path: j.png, omitBackground: Boolean(j.transparent), ...(j.full ? { fullPage: true } : {}) }); }
    await p.close(); }
  await b.close(); })().catch((e) => { console.error(e); process.exit(1); });"""
    f = OUT / "work" / "jobs.json"
    f.write_text(json.dumps(jobs))
    subprocess.run(["node", "-e", script, str(f)], check=True)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    for d in ("work", "flyer", "stickers", "email", "previews"):
        (OUT / d).mkdir(parents=True)
    work = OUT / "work"
    jobs = []

    (work / "flyer.html").write_text(page(flyer(), "8.5in 11in"))
    jobs.append(dict(html=str(work / "flyer.html"), pdf=str(OUT / "flyer/review-flyer.pdf"), png=str(OUT / "previews/flyer.png"), w=8.5, h=11, vw=816, vh=1056))
    for name, (html, w, h) in stickers().items():
        (work / f"{name}.html").write_text(page(html, f"{w}in {h}in"))
        jobs.append(dict(html=str(work / f"{name}.html"), pdf=str(OUT / f"stickers/{name}.pdf"), png=str(OUT / f"previews/{name}.png"),
                         w=w, h=h, vw=w * 96, vh=h * 96, scale=3 if w < 4 else 2))

    logo_html = email_assets(work)
    jobs.append(dict(html=str(logo_html), pdf=None, png=str(SITE_ASSETS / "review-logo.png"), vw=560, vh=140, scale=1, sel="#l", transparent=True))
    draw(jobs)

    (OUT / "email/review-request.html").write_text(email())
    (OUT / "email/review-request.txt").write_text(email_text())
    (work / "email-preview.html").write_text(email().replace(f"{SITE}/assets/email", SITE_ASSETS.as_uri()))   # pictures from disk, for the preview only
    draw([dict(html=str(work / "email-preview.html"), pdf=None, png=str(OUT / "previews/email.png"), vw=700, vh=900, scale=1, sel="body", full=True)])
    shutil.copy(HERE / "README.md", OUT / "README.md")
    shutil.rmtree(work)
    shutil.make_archive(str(OUT.parent / "Evolution24 Resident Review Kit"), "zip", OUT, ".")
    print(f"wrote {OUT} and {SITE_ASSETS}")


if __name__ == "__main__":
    main()
