#!/usr/bin/env python3
"""Holiday Savings collateral: two kits, Evolution24 and Charlotte Square.

    python3 tools/collateral/collateral.py [out-dir]

Default out-dir: tools/collateral/out. For each brand it writes print-ready PDFs (with a PNG
preview of each), QR stickers, social images, and a zip of the lot:

  print/flyer.pdf             8.5 x 11 in, for the office printer (white margin, no bleed needed)
  print/poster.pdf            11 x 17 in window poster, 1/8 in bleed
  print/door-hanger.pdf       4.25 x 11 in, two sides, 1/8 in bleed, room at the top for the hole
  print/offer-card.pdf        3.5 x 2 in hand-out card, front and back, 1/8 in bleed
  print/business-card-*.pdf   3.5 x 2 in, front and back, 1/8 in bleed (not tied to the offer)
  stickers/round-3in.pdf      3 in round QR sticker, 1/8 in bleed (for a sticker printer)
  stickers/square-2in.pdf     2 in square QR sticker, 1/8 in bleed
  stickers/sheet-letter.pdf   twelve 2.5 in rounds on a letter sheet, to print and cut in-house
  social/*.jpg                Instagram/Facebook feed (1080 x 1350) and story (1080 x 1920)
  letterhead/                 the letterheads from tools/letterhead, copied in

Every QR code opens the brand's landing page with campaign tags, so the analytics dashboard
counts scans by piece: utm_source=<brand>-<piece>, utm_medium=qr, utm_campaign=holiday-2026.
  Evolution24       https://evolution24.net/deals/
  Charlotte Square  https://evolution24.net/deals/charlotte-square/
The offer's words come from data/deals.json (holiday_promo), Charlotte Square's holiday
prices from data/charlotte-holiday.json, the open homes from data/properties.json, through
scripts/build.py, so the kit says what the website says. After the offer ends the landing
pages say so; the business cards and letterheads stay good.

Needs Playwright (drawing), segno (QR codes; pip install segno) and Pillow.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import segno

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "out"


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
PROMO = build.PROMO
UNTIL = build.PROMO_UNTIL
CS_P = build.BY_SLUG["charlotte-square"]
CS_UNITS = sorted(build.CS_HOLIDAY.get("units") or [], key=lambda u: u["rent"])
EVO_UNITS = sorted(build.ALL_UNITS, key=lambda pu: pu[1]["rent"])
EHO = build.EHO.replace('fill="currentColor"', 'fill="var(--fg)"')
YEAR = UNTIL.year if UNTIL else 2026
DATES = f"December 1–{UNTIL.day}, {YEAR}" if UNTIL else "this December"
CAMPAIGN = f"holiday-{YEAR}"
TERMS = PROMO["terms"]

FONT_DIR = (ROOT / "assets/fonts").as_uri()
EVO_FONTS = f"""
@font-face {{ font-family: 'Instrument Serif'; src: url('{FONT_DIR}/instrument-serif-latin.woff2') format('woff2'); font-weight: 400; }}
@font-face {{ font-family: 'Instrument Serif'; src: url('{FONT_DIR}/instrument-serif-italic-latin.woff2') format('woff2'); font-style: italic; font-weight: 400; }}
@font-face {{ font-family: 'Manrope'; src: url('{FONT_DIR}/manrope-latin.woff2') format('woff2'); font-weight: 200 800; }}
"""
CS_FONTS = "@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500;1,600&family=Lato:wght@400;700;900&display=block');"


def jpg(slug, pid):
    return (ROOT / f"assets/img/{slug}/{slug}-{pid}.jpg").as_uri()


def cs_wordmark(color, accent, size=1.0, sub=True):
    return (f'<div class="wm" style="--s:{size}"><div class="wm-name" style="color:{color}">Charlotte <em style="color:{accent}">Square</em></div>'
            + (f'<div class="wm-sub" style="color:{accent}">Apartments · Rochester’s East End</div>' if sub else '') + '</div>')


# Each brand: its look, its words, and where its QR codes go.
EVO = dict(
    key="evolution24", name="Evolution24",
    fonts=EVO_FONTS, serif="'Instrument Serif', Georgia, serif", sans="'Manrope', Arial, sans-serif",
    ink="#151613", paper="#f4f1ea", paper2="#ebe6da", tan="#debb92", accent="#8a6232", muted="#5c5d55", on_ink_muted="#b9b6aa",
    logo_dark=build.standalone_lockup(("#debb92", "#e5e6d3")), logo_light=build.standalone_lockup(("#b88d5a", "#151613")),
    url="https://evolution24.net/deals/", url_text="evolution24.net/deals",
    phone=build.PHONE, who="Evolution24 leasing", place="Rochester · Syracuse · Manlius · Geneva",
    hero=jpg("561-south-main-street", "03-bedroom-tin-ceiling"),
    photos=[jpg("561-south-main-street", "02-studio-living"), jpg("561-south-main-street", "05-kitchen"), jpg("water-street", "07-lobby")],
    where="at every Evolution24 building",
    people=[dict(file="vicki", name="Vicki", lines=["vicki@evolution24.net", f"Office {build.PHONE}"]),
            dict(file="tesa", name="Tesa", lines=["tesa@evolution24.net", f"Office {build.PHONE}"])],
    card_url="https://evolution24.net/", card_url_text="evolution24.net",
    address=f"{build.OFFICE['street']}, {build.OFFICE['city']}, NY {build.OFFICE['zip']}",
)
CS = dict(
    key="charlotte-square", name="Charlotte Square",
    fonts=CS_FONTS, serif="'Cormorant Garamond', Georgia, serif", sans="'Lato', Arial, sans-serif",
    ink="#1c2530", paper="#f5f1e8", paper2="#ebe4d6", tan="#c9a66b", accent="#8a6a36", muted="#58606a", on_ink_muted="#aeb5bd",
    logo_dark=None, logo_light=None,
    url="https://evolution24.net/deals/charlotte-square/", url_text="evolution24.net/deals/charlotte-square",
    phone=CS_P["leasing"]["phone"], who=f"{CS_P['leasing']['name']}, leasing", place="50 Charlotte Street · Rochester’s East End",
    hero=jpg("charlotte-square", "01-exterior-facade"),
    photos=[jpg("charlotte-square", "03-living-room"), jpg("charlotte-square", "04-kitchen"), jpg("charlotte-square", "07-terrace")],
    where="at Charlotte Square",
    people=[dict(file="tatum", name=CS_P["leasing"]["name"], lines=["tatum@evolution24.net", CS_P["leasing"]["phone"]])],
    card_url="https://www.charlottesquareroc.com/", card_url_text="charlottesquareroc.com",
    address=f"{CS_P['street']}, {CS_P['city']}, NY {CS_P['zip']}",
)


def logo(b, dark, size=1.0):
    """The brand's logo: Evolution24's lockup, or Charlotte Square's wordmark."""
    if b is EVO:
        return f'<div class="logo" style="width:calc({size} * 2.2in)">{b["logo_dark" if dark else "logo_light"]}</div>'
    return cs_wordmark("#f5f1e8" if dark else b["ink"], b["tan"] if dark else b["accent"], size)


def qr(b, piece, dark="#151613", light="#ffffff", url=None):
    """The QR code, as inline SVG, tagged with the piece it is printed on."""
    target = url or f"{b['url']}?utm_source={b['key']}-{piece}&utm_medium=qr&utm_campaign={CAMPAIGN}"
    return segno.make(target, error="m").svg_inline(scale=10, border=2, dark=dark, light=light, omitsize=True)


def offer_lines(b):
    """The open homes, short: Charlotte Square's holiday prices, or Evolution24's count and lowest rent."""
    if b is CS:
        return [(f"Unit {u['unit']}", f"{u['beds']} bed{' + den' if u.get('den') else ''} · {u['sqft']:,} sq ft", build.money(u["rent"]))
                for u in CS_UNITS]
    by = {}
    for p, u in EVO_UNITS:
        if p["slug"] == "charlotte-square":
            continue
        by.setdefault(p["slug"], (p, []))[1].append(u)
    rows = []
    for p, us in sorted(by.values(), key=lambda x: min(u["rent"] for u in x[1])):
        rows.append((p["name"], f"{len(us)} open · {p['city']}", "from " + build.money(min(u["rent"] for u in us))))
    return rows


def evo_open():
    n = sum(1 for p, _ in EVO_UNITS if p["slug"] != "charlotte-square")
    low = min(u["rent"] for p, u in EVO_UNITS if p["slug"] != "charlotte-square")
    return n, low


def small_print(b):
    extra = ""
    if b is CS and CS_UNITS:
        extra = " Holiday prices while available."
        if any(u.get("ami") for u in CS_UNITS):
            extra += " Income-restricted homes have household income limits."
    return f"{TERMS}{extra} Equal Housing Opportunity."


def css(b):
    return f"""{b['fonts']}
:root {{ --ink:{b['ink']}; --paper:{b['paper']}; --paper2:{b['paper2']}; --tan:{b['tan']}; --accent:{b['accent']}; --muted:{b['muted']};
  --om:{b['on_ink_muted']}; --serif:{b['serif']}; --sans:{b['sans']}; --fg: currentColor; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font-family: var(--sans); color: var(--ink); font-variant-numeric: lining-nums; font-feature-settings: 'lnum' 1; }}
.sheet {{ position: relative; overflow: hidden; break-after: page; }}
.sheet:last-child {{ break-after: auto; }}
.logo svg {{ display: block; width: 100%; height: auto; }}
.wm {{ display: inline-block; }}
.wm-name {{ font: 600 calc(var(--s) * 40pt)/1 var(--serif); letter-spacing: .005em; white-space: nowrap; }}
.wm-name em {{ font-weight: 500; }}
.wm-sub {{ margin-top: calc(var(--s) * 6pt); font: 700 calc(var(--s) * 6.6pt)/1 var(--sans); letter-spacing: .34em; text-transform: uppercase; white-space: nowrap; }}
.kicker {{ font: 700 8pt/1.2 var(--sans); letter-spacing: .26em; text-transform: uppercase; color: var(--accent); }}
.dark .kicker {{ color: var(--tan); }}
.fig {{ font: 400 1pt/0.86 var(--serif); letter-spacing: -.02em; }}
.serif {{ font-family: var(--serif); }}
em {{ font-style: italic; }}
.qr svg {{ display: block; width: 100%; height: auto; }}
.eho {{ display: inline-flex; align-items: center; gap: .5em; }}
.eho svg {{ width: 1.5em; height: 1.5em; }}
.photo {{ background-size: cover; background-position: center; }}
"""


# ---------------------------------------------------------------- the pieces
def figs(b, scale, dark=True):
    """$500 + $100, the offer in figures."""
    c = "var(--tan)" if dark else "var(--ink)"
    sub = "var(--om)" if dark else "var(--muted)"
    f = lambda big, small: (f'<div><div class="fig" style="font-size:{scale}pt;color:{c}">{big}</div>'
                            f'<div style="margin-top:{scale * .12}pt;font:700 {max(6, scale * .085)}pt/1.25 var(--sans);letter-spacing:.2em;'
                            f'text-transform:uppercase;color:{sub}">{small}</div></div>')
    return (f'<div style="display:flex;align-items:flex-start;gap:{scale * .18}pt">{f("$500", "off your first month")}'
            f'<div class="fig" style="font-size:{scale * .55}pt;color:{sub};padding-top:{scale * .14}pt">+</div>{f("$100", "Visa gift card")}</div>')


def flyer(b):
    rows = offer_lines(b)[:5]
    table = "".join(f'<tr><td class="a">{a}</td><td class="m">{m}</td><td class="r">{r}</td></tr>' for a, m, r in rows)
    if b is CS:
        head = f'Holiday pricing, <em>from {build.money(CS_UNITS[0]["rent"])}</em>' if CS_UNITS else "Ask about the homes open now"
        note = "And the $500 off and the gift card come on top."
    else:
        n, low = evo_open()
        head = f'{n} homes open now, <em>from {build.money(low)}</em>'
        more = len(offer_lines(b)) - len(rows)
        note = (f"And {more} more building{'s' if more > 1 else ''}. " if more > 0 else "") + "Charlotte Square too: its holiday pricing is at evolution24.net/deals."
    return f"""<div class="sheet" style="width:8.5in;height:11in;padding:.45in;background:#fff">
  <div style="height:100%;display:grid;grid-template-rows:4.3in auto 1fr auto;background:var(--paper)">
    <div class="photo dark" style="position:relative;background-image:linear-gradient(180deg,rgba(0,0,0,.55),rgba(0,0,0,0) 32%,rgba(0,0,0,.1) 45%,rgba(0,0,0,.8)),url('{b['hero']}')">
      <div style="position:absolute;left:.45in;top:.4in">{logo(b, True, .9)}</div>
      <div style="position:absolute;left:.45in;right:.45in;bottom:.35in;color:#fff">
        <div class="kicker">Holiday savings · {DATES}</div>
        <div class="serif" style="margin-top:8pt;font-size:44pt;line-height:.98;color:#fff">Sign this December, <em style="color:var(--tan)">save twice.</em></div>
      </div>
    </div>
    <div style="display:grid;grid-template-columns:1fr 1.55in;gap:.35in;align-items:center;padding:.32in .45in .1in">
      <div>{figs(b, 66, dark=False)}
        <p style="margin-top:12pt;font:500 10.5pt/1.45 var(--sans);color:var(--ink)">On new leases signed {DATES} {b['where']}.</p></div>
      <div style="text-align:center"><div class="qr" style="background:#fff;padding:5pt;border:1.5pt solid var(--ink)">{qr(b, 'flyer')}</div>
        <div style="margin-top:6pt;font:800 7pt/1.2 var(--sans);letter-spacing:.18em;text-transform:uppercase">Scan to see the homes</div></div>
    </div>
    <div style="padding:.12in .45in 0">
      <div class="serif" style="font-size:22pt;line-height:1.05">{head}</div>
      <table style="margin-top:8pt;width:100%;border-collapse:collapse;font:500 9.5pt/1.2 var(--sans)">{table}</table>
      <p style="margin-top:6pt;font:500 8.5pt/1.3 var(--sans);color:var(--muted)">{note}</p>
    </div>
    <div style="padding:.2in .45in .28in;display:flex;justify-content:space-between;align-items:flex-end;gap:.3in;border-top:1pt solid var(--tan);margin:0 .45in;padding-left:0;padding-right:0">
      <div><div style="font:700 7pt/1 var(--sans);letter-spacing:.22em;text-transform:uppercase;color:var(--accent)">{b['who']}</div>
        <div class="serif" style="font-size:24pt;line-height:1.1;margin-top:3pt">{b['phone']}</div>
        <div style="font:600 9pt/1.3 var(--sans)">{b['url_text']}</div></div>
      <p style="max-width:3.9in;font:500 6.4pt/1.4 var(--sans);color:var(--muted)">{small_print(b)} <span class="eho" style="vertical-align:middle">{EHO}</span></p>
    </div>
  </div>
</div>
<style>td {{ padding: 5pt 0; border-bottom: .6pt solid var(--paper2); }} td.a {{ font-weight: 800; width: 34%; }} td.m {{ color: var(--muted); }}
td.r {{ text-align: right; font: 400 14pt/1 var(--serif); }}</style>"""


BLEED = 0.125


def bled(w, h, inner, bg):
    """A sheet with 1/8 in bleed all round: content is laid out on the trim size, inset by the bleed."""
    return (f'<div class="sheet" style="width:{w + 2 * BLEED}in;height:{h + 2 * BLEED}in;background:{bg};padding:{BLEED}in">'
            f'<div style="position:relative;width:{w}in;height:{h}in">{inner}</div></div>')


def poster(b):
    inner = f"""<div class="photo" style="position:absolute;inset:-{BLEED}in -{BLEED}in 45% -{BLEED}in;background-image:linear-gradient(180deg,rgba(0,0,0,.55),rgba(0,0,0,0) 22%,rgba(0,0,0,0) 55%,var(--ink)),url('{b['hero']}')"></div>
<div class="dark" style="position:absolute;left:.75in;top:.7in">{logo(b, True, 1.4)}</div>
<div class="dark" style="position:absolute;left:.75in;right:.75in;top:7.6in;color:#fff">
  <div class="kicker" style="font-size:12pt">Holiday savings · {DATES}</div>
  <div style="margin-top:.3in">{figs(b, 150)}</div>
  <div class="serif" style="margin-top:.35in;font-size:30pt;line-height:1.1;color:#fff">On new leases signed this month {b['where']}.</div>
  <div style="margin-top:.55in;display:grid;grid-template-columns:2.6in 1fr;gap:.5in;align-items:center">
    <div class="qr" style="background:#fff;padding:8pt">{qr(b, 'poster')}</div>
    <div><div style="font:800 13pt/1.2 var(--sans);letter-spacing:.2em;text-transform:uppercase;color:var(--tan)">Scan to see the homes</div>
      <div class="serif" style="margin-top:10pt;font-size:40pt;line-height:1;color:#fff">{b['phone']}</div>
      <div style="margin-top:8pt;font:600 13pt/1.3 var(--sans);color:var(--om)">{b['url_text']}</div></div>
  </div>
  <p style="margin-top:.45in;font:500 8.5pt/1.45 var(--sans);color:var(--om)">{small_print(b)} <span class="eho" style="vertical-align:middle;color:var(--om)">{EHO}</span></p>
</div>"""
    return bled(11, 17, inner, "var(--ink)")


def door_hanger(b):
    hole = '<div style="position:absolute;left:50%;top:.55in;width:1.25in;height:1.25in;margin-left:-.625in;border-radius:50%;border:1pt dashed rgba(255,255,255,.18)"></div>'
    front = f"""<div class="photo" style="position:absolute;inset:-{BLEED}in;background-image:linear-gradient(180deg,rgba(0,0,0,.35),rgba(0,0,0,.45) 30%,var(--ink) 62%),url('{b['hero']}');background-size:auto 62%;background-repeat:no-repeat;background-position:center top;background-color:var(--ink)"></div>{hole}
<div class="dark" style="position:absolute;left:.35in;right:.35in;top:2.3in;text-align:center;color:#fff">
  <div style="display:flex;justify-content:center">{logo(b, True, .75)}</div></div>
<div class="dark" style="position:absolute;left:.35in;right:.35in;top:5.6in;color:#fff">
  <div class="kicker">Holiday savings · {DATES}</div>
  <div class="serif" style="margin-top:8pt;font-size:30pt;line-height:1;color:#fff">Sign this December, <em style="color:var(--tan)">save twice.</em></div>
  <div style="margin-top:.25in">{figs(b, 56)}</div>
  <p style="margin-top:.2in;font:500 9pt/1.45 var(--sans);color:var(--om)">On new leases signed {DATES} {b['where']}.</p>
</div>"""
    back = f"""{hole}
<div style="position:absolute;left:.35in;right:.35in;top:2.25in;text-align:center">
  <div class="kicker">Scan to see the homes</div>
  <div class="qr" style="margin:10pt auto 0;width:2.3in;background:#fff;padding:5pt;border:1.5pt solid var(--ink)">{qr(b, 'door-hanger')}</div>
  <div style="margin-top:6pt;font:700 8.5pt/1.3 var(--sans)">{b['url_text']}</div>
</div>
<div style="position:absolute;left:.35in;right:.35in;top:5.75in">
  <div class="serif" style="font-size:19pt;line-height:1.05">{'Holiday pricing' if b is CS else 'Open now'}</div>
  <div style="margin-top:6pt;font:500 8pt/1.25 var(--sans)">{''.join(f'<div style="display:flex;justify-content:space-between;gap:8pt;padding:3.5pt 0;border-bottom:.6pt solid var(--paper2)"><b>{a}</b><span style="font:400 11pt/1 var(--serif)">{r}</span></div>' for a, m, r in offer_lines(b)[:6])}</div>
  <div style="margin-top:.2in;font:700 7pt/1 var(--sans);letter-spacing:.22em;text-transform:uppercase;color:var(--accent)">{b['who']}</div>
  <div class="serif" style="font-size:22pt;line-height:1.1;margin-top:3pt">{b['phone']}</div>
  <p style="margin-top:.14in;font:500 5.8pt/1.4 var(--sans);color:var(--muted)">{small_print(b)} <span class="eho" style="vertical-align:middle">{EHO}</span></p>
</div>"""
    return bled(4.25, 11, front, "var(--ink)") + bled(4.25, 11, back.replace("rgba(255,255,255,.18)", "rgba(0,0,0,.15)"), "var(--paper)")


def offer_card(b):
    front = f"""<div class="dark" style="position:absolute;inset:.16in .2in;color:#fff;display:flex;flex-direction:column;justify-content:space-between">
  <div style="display:flex;justify-content:space-between;align-items:flex-start">{logo(b, True, .42)}<div class="kicker" style="font-size:5pt;text-align:right">Holiday savings<br>{DATES}</div></div>
  <div>{figs(b, 34)}</div></div>"""
    back = f"""<div style="position:absolute;inset:.16in .2in;display:grid;grid-template-columns:1fr .95in;gap:.16in;align-items:center">
  <div><div class="serif" style="font-size:12.5pt;line-height:1.05">$500 off your first month <em>+ a $100 Visa gift card</em></div>
    <div style="margin-top:4pt;font:500 5.6pt/1.35 var(--sans);color:var(--muted)">On new leases signed {DATES} {b['where']}.</div>
    <div class="serif" style="margin-top:5pt;font-size:12pt">{b['phone']}</div>
    <div style="font:600 5.6pt/1.3 var(--sans)">{b['url_text']}</div></div>
  <div class="qr" style="background:#fff">{qr(b, 'offer-card')}</div></div>"""
    return bled(3.5, 2, front, "var(--ink)") + bled(3.5, 2, back, "var(--paper)")


def business_card(b, person):
    front = f"""<div class="dark" style="position:absolute;inset:0;display:grid;place-items:center">{logo(b, True, .62)}</div>"""
    lines = "".join(f'<div>{x}</div>' for x in person["lines"])
    back = f"""<div style="position:absolute;inset:.2in .22in;display:grid;grid-template-columns:1fr .78in;gap:.14in;align-items:end">
  <div><div class="serif" style="font-size:16pt;line-height:1;font-weight:600">{person['name']}</div>
    <div style="margin-top:3pt;width:.4in;height:1pt;background:var(--tan)"></div>
    <div style="margin-top:6pt;font:500 6.6pt/1.5 var(--sans);color:var(--ink)">{lines}<div style="color:var(--muted)">{b['address']}</div></div></div>
  <div><div class="qr" style="background:#fff">{qr(b, 'business-card', url=b['card_url'] + f'?utm_source={b["key"]}-business-card&utm_medium=qr&utm_campaign=cards')}</div>
    <div style="margin-top:2pt;text-align:center;font:600 4.6pt/1.2 var(--sans)">{b['card_url_text']}</div></div>
</div>"""
    return bled(3.5, 2, front, "var(--ink)") + bled(3.5, 2, back, "var(--paper)")


def round_sticker(b, d, piece):
    """A round sticker d inches across: the offer around a QR code."""
    s = d / 3
    return f"""<div style="position:absolute;inset:0;border-radius:50%;background:var(--ink);display:grid;place-items:center;text-align:center;color:#fff">
  <div>
    <div style="font:800 {7.5 * s}pt/1 var(--sans);letter-spacing:.2em;text-transform:uppercase;color:var(--tan)">Scan for</div>
    <div class="serif" style="margin-top:{2 * s}pt;font-size:{20 * s}pt;line-height:1;color:#fff">$500 off <em style="color:var(--tan)">+ $100</em></div>
    <div class="qr" style="margin:{5 * s}pt auto 0;width:{1.25 * s}in;background:#fff;padding:{3 * s}pt;border-radius:{4 * s}pt">{qr(b, piece)}</div>
    <div style="margin-top:{5 * s}pt;font:700 {5.6 * s}pt/1.2 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--om)">{'Charlotte Square' if b is CS else 'Evolution24'} · Holiday {YEAR}</div>
  </div></div>"""


def stickers(b):
    rnd = bled(3, 3, round_sticker(b, 3, "sticker-round"), "var(--ink)")
    sq = bled(2, 2, f"""<div style="position:absolute;inset:0;display:grid;grid-template-rows:auto 1fr auto;padding:.14in;text-align:center;color:#fff">
  <div style="font:800 6.6pt/1 var(--sans);letter-spacing:.2em;text-transform:uppercase;color:var(--tan)">Holiday deals</div>
  <div class="qr" style="margin:.08in auto;height:1.2in;width:1.2in;background:#fff;padding:3pt;border-radius:3pt">{qr(b, 'sticker-square')}</div>
  <div class="serif" style="font-size:12pt;line-height:1;color:#fff">$500 off <em style="color:var(--tan)">+ $100</em></div></div>""", "var(--ink)")
    # twelve 2.5 in rounds, 3 x 4, centred on a letter sheet with a hairline cut guide around each
    cells = "".join(f'<div style="position:relative;width:2.5in;height:2.5in">{round_sticker(b, 2.5, "sticker-sheet")}'
                    f'<div style="position:absolute;inset:-1pt;border-radius:50%;border:.4pt solid #bbb"></div></div>' for _ in range(12))
    sheet = (f'<div class="sheet" style="width:8.5in;height:11in;background:#fff;display:grid;place-content:center">'
             f'<div style="display:grid;grid-template-columns:repeat(3,2.5in);gap:.12in .25in">{cells}</div></div>')
    return {"round-3in": rnd, "square-2in": sq, "sheet-letter": sheet}


def social(b, kind, w, h):
    tall = h > w * 1.3
    if kind == "offer":
        return f"""<div class="sheet dark" style="width:{w}px;height:{h}px;background:var(--ink);color:#fff">
  <div class="photo" style="position:absolute;inset:0 0 {'38%' if tall else '44%'} 0;background-image:linear-gradient(180deg,rgba(0,0,0,.6),rgba(0,0,0,0) 30%,rgba(0,0,0,0) 60%,var(--ink)),url('{b['hero']}')"></div>
  <div style="position:absolute;left:72px;top:{'110px' if tall else '64px'}">{logo(b, True, 1.05)}</div>
  <div style="position:absolute;left:72px;right:72px;bottom:{'190px' if tall else '80px'}">
    <div class="kicker" style="font-size:22px">Holiday savings · {DATES}</div>
    <div style="margin-top:26px">{figs(b, 104)}</div>
    <div class="serif" style="margin-top:30px;font-size:46px;line-height:1.1;color:#fff">On new leases signed this month {b['where']}.</div>
    <div style="margin-top:28px;font:700 22px/1.3 var(--sans);letter-spacing:.08em;color:var(--tan)">{b['url_text']} · {b['phone']}</div>
  </div></div>"""
    # the homes: photos and the prices
    rows = offer_lines(b)[:6 if tall else 4]
    items = "".join(f'<div style="display:flex;justify-content:space-between;align-items:baseline;gap:20px;padding:16px 0;border-bottom:1.5px solid rgba(255,255,255,.14)">'
                    f'<div><div style="font:800 26px/1.1 var(--sans);color:#fff">{a}</div><div style="margin-top:4px;font:500 20px/1.2 var(--sans);color:var(--om)">{m}</div></div>'
                    f'<div class="serif" style="font-size:44px;line-height:1;color:var(--tan)">{r}</div></div>' for a, m, r in rows)
    strip = "".join(f'<div class="photo" style="{"grid-row:span 2;" if i == 0 else ""}background-image:url(\'{p}\')"></div>' for i, p in enumerate(b["photos"]))
    title = (f'Holiday pricing, <em style="color:var(--tan)">from {build.money(CS_UNITS[0]["rent"])}.</em>' if b is CS and CS_UNITS
             else f'{evo_open()[0]} homes open, <em style="color:var(--tan)">from {build.money(evo_open()[1])}.</em>')
    return f"""<div class="sheet dark" style="width:{w}px;height:{h}px;background:var(--ink);color:#fff">
  <div style="position:absolute;left:0;right:0;top:0;height:{'800px' if tall else '500px'};display:grid;grid-template-columns:1.4fr 1fr;grid-template-rows:1fr 1fr;gap:8px">
    {strip}</div>
  <div style="position:absolute;left:72px;right:72px;top:{'880px' if tall else '560px'}">
    <div style="display:flex;justify-content:space-between;align-items:center">{logo(b, True, .7)}<div class="kicker" style="font-size:18px">{DATES}</div></div>
    <div class="serif" style="margin-top:28px;font-size:64px;line-height:1.02;color:#fff">{title}</div>
    <div style="margin-top:14px">{items}</div>
    <div style="margin-top:26px;font:700 22px/1.35 var(--sans);color:#fff">Plus $500 off your first month and a $100 Visa gift card.</div>
    <div style="margin-top:8px;font:700 20px/1.3 var(--sans);letter-spacing:.06em;color:var(--tan)">{b['url_text']} · {b['phone']}</div>
  </div></div>"""


# ---------------------------------------------------------------- drawing
def page_html(b, body, size_css):
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{css(b)}@page {{ size: {size_css}; margin: 0; }}</style></head>'
            f'<body>{body}</body></html>')


def draw(jobs):
    """Each job: (html file, pdf path or None, png path, width, height in CSS units, kind). PDFs at
    their print size; PNG previews at 2x (social images at their pixel size)."""
    script = r"""
const pw = require('playwright'); const jobs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
(async () => { const b = await pw.chromium.launch();
  for (const j of jobs) {
    const p = await b.newPage({ deviceScaleFactor: j.scale, viewport: { width: Math.ceil(j.vw), height: Math.ceil(j.vh) } });
    await p.goto('file://' + j.html, { waitUntil: 'networkidle' }); await p.evaluate(() => document.fonts.ready);
    if (j.pdf) await p.pdf({ path: j.pdf, width: j.w, height: j.h, printBackground: true, preferCSSPageSize: true });
    const sheets = await p.$$('.sheet');
    for (let i = 0; i < sheets.length && i < j.pngs.length; i++) await sheets[i].screenshot({ path: j.pngs[i], type: j.pngs[i].endsWith('.jpg') ? 'jpeg' : 'png', ...(j.pngs[i].endsWith('.jpg') ? { quality: 92 } : {}) });
    await p.close(); }
  await b.close(); })().catch((e) => { console.error(e); process.exit(1); });"""
    f = OUT / "work" / "jobs.json"
    f.write_text(json.dumps(jobs))
    subprocess.run(["node", "-e", script, str(f)], check=True)


def kit(b):
    base = OUT / b["key"]
    if base.exists():
        shutil.rmtree(base)
    work = OUT / "work" / b["key"]
    work.mkdir(parents=True, exist_ok=True)
    jobs = []

    def job(name, folder, body, w_in, h_in, pages=1, social_px=None):
        (base / folder).mkdir(parents=True, exist_ok=True)
        html = work / f"{name}.html"
        if social_px:
            w, h = social_px
            html.write_text(page_html(b, body, f"{w}px {h}px"))
            jobs.append(dict(html=str(html), pdf=None, pngs=[str(base / folder / f"{name}.jpg")], w=f"{w}px", h=f"{h}px", vw=w, vh=h, scale=1))
            return
        html.write_text(page_html(b, body, f"{w_in}in {h_in}in"))
        pngs = [str(base / "previews" / f"{name}{'' if pages == 1 else '-' + ('front', 'back')[i]}.png") for i in range(pages)]
        (base / "previews").mkdir(parents=True, exist_ok=True)
        jobs.append(dict(html=str(html), pdf=str(base / folder / f"{name}.pdf"), pngs=pngs, w=f"{w_in}in", h=f"{h_in}in",
                         vw=w_in * 96, vh=h_in * 96 * pages, scale=2))

    B2 = 2 * BLEED
    job("flyer", "print", flyer(b), 8.5, 11)
    job("poster", "print", poster(b), 11 + B2, 17 + B2)
    job("door-hanger", "print", door_hanger(b), 4.25 + B2, 11 + B2, pages=2)
    job("offer-card", "print", offer_card(b), 3.5 + B2, 2 + B2, pages=2)
    for person in b["people"]:
        job(f"business-card-{person['file']}", "print", business_card(b, person), 3.5 + B2, 2 + B2, pages=2)
    for name, body in stickers(b).items():
        size = {"round-3in": 3 + B2, "square-2in": 2 + B2}.get(name)
        if size:
            job(name, "stickers", body, size, size)
        else:
            job(name, "stickers", body, 8.5, 11)
    for kind in ("offer", "homes"):
        job(f"{kind}-feed", "social", social(b, kind, 1080, 1350), 0, 0, social_px=(1080, 1350))
        job(f"{kind}-story", "social", social(b, kind, 1080, 1920), 0, 0, social_px=(1080, 1920))
    draw(jobs)

    lh = ROOT / "tools/letterhead/out"
    if lh.exists():
        (base / "letterhead").mkdir(exist_ok=True)
        for f in lh.glob("*.*"):
            if (b is CS) == f.name.startswith("Charlotte"):
                shutil.copy(f, base / "letterhead" / f.name)
    (base / "README.txt").write_text(readme(b))
    z = OUT / f"{b['name']} Holiday {YEAR} Collateral.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(base.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(base))
    print(z.name, f"{z.stat().st_size / 1e6:.1f} MB")


def readme(b):
    return f"""{b['name']} · Holiday Savings {YEAR} collateral

The offer: {TERMS}
Every QR code opens {b['url']} (the scans show in the website's analytics dashboard under
Campaigns, as {b['key']}-<piece> / qr / {CAMPAIGN}). Business-card codes open {b['card_url']}.

print/
  flyer.pdf                 8.5 x 11 in. Prints on the office printer; the white margin is part of the design.
  poster.pdf                11 x 17 in window poster. Includes 1/8 in bleed: tell the print shop "trim to 11 x 17".
  door-hanger.pdf           4.25 x 11 in, front and back, 1/8 in bleed. Ask for a standard door hanger die:
                            1.25 in hole centred near the top (the faint dashed circle shows where; it is cut away).
  offer-card.pdf            3.5 x 2 in hand-out card, front and back, 1/8 in bleed. Business-card stock.
  business-card-*.pdf       3.5 x 2 in, front and back, 1/8 in bleed. Not tied to the offer: good all year.
stickers/
  round-3in.pdf             3 in circle, 1/8 in bleed: upload as-is to a sticker printer (e.g. a 3 in circle die cut).
  square-2in.pdf            2 in square, 1/8 in bleed.
  sheet-letter.pdf          twelve 2.5 in rounds on a letter sheet, with a light grey cut guide, for printing
                            on sticker paper in the office and cutting by hand or with a 2.5 in circle punch.
social/
  offer-feed.jpg / offer-story.jpg     the offer (feed 1080 x 1350, story 1080 x 1920)
  homes-feed.jpg / homes-story.jpg     the homes and prices, as of the day this kit was made
letterhead/                 Google Docs letterheads (open the .docx with Google Docs).
previews/                   PNG pictures of every print piece, to check or to send round.

Prices and open homes are as of the day the kit was made; the landing page stays current.
The offer ends {UNTIL.strftime('%B %d, %Y') if UNTIL else ''}: after that the QR codes open a page that says so.
Remake: python3 tools/collateral/collateral.py
"""


def main():
    if not build.PROMO_ON:
        print("The holiday offer is not on (data/deals.json holiday_promo); the kit would advertise an offer that has ended.")
        sys.exit(1)
    OUT.mkdir(parents=True, exist_ok=True)
    for b in (EVO, CS):
        kit(b)


if __name__ == "__main__":
    main()
