#!/usr/bin/env python3
"""Employee Housing Partnership collateral: two kits, Evolution24 and Charlotte Square.

    python3 tools/collateral/partners.py [out-dir]

The local business outreach program: employers partner with us, free, so their employees get
partner incentives, help finding a home and one contact (Tatum); an employer can also sponsor
part of an employee's rent or deposit. Default out-dir: tools/collateral/out. For each brand:

  outreach/   the outreach letter on Tatum's letterhead (.docx, opens in Google Docs, and .pdf),
              and outreach.txt: the first email, a follow-up and a short LinkedIn note
  print/      employer one-pager (letter, two sides), employee flyer (letter, for break rooms and
              onboarding packets), leave-behind postcard (6 x 4 in, two sides, 1/8 in bleed),
              Tatum's business card (3.5 x 2 in, two sides, 1/8 in bleed)
  stickers/   3 in round QR sticker (1/8 in bleed) and a letter sheet of twelve 2.5 in rounds
  social/     LinkedIn (1200 x 627) and Instagram/Facebook feed (1080 x 1350) images
  letterhead/ Tatum's letterhead, blank
  previews/   PNGs of every print piece

QR codes open the brand's employer page with campaign tags (utm_source=<brand>-<piece>,
utm_medium=qr, utm_campaign=employer-partnership), so the dashboard counts them by piece.
  Evolution24       https://evolution24.net/employers/
  Charlotte Square  https://evolution24.net/employers/charlotte-square/
The employee flyer and stickers open the page's "For employees" part (#employees).
"""
import importlib.util
import shutil
import subprocess
import sys
import types
import zipfile
from pathlib import Path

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


col = load("collateral", HERE / "collateral.py")
col.OUT = OUT
lh = load("letterhead", ROOT / "tools/letterhead/letterhead.py")
build = col.build
EVO, CS, BLEED, EHO = col.EVO, col.CS, col.BLEED, col.EHO
P = build.PARTNER
CAMPAIGN = "employer-partnership"
URL = {"evolution24": "https://evolution24.net/employers/", "charlotte-square": "https://evolution24.net/employers/charlotte-square/"}
URL_TEXT = {"evolution24": "evolution24.net/employers", "charlotte-square": "evolution24.net/employers/charlotte-square"}
GETS = build.PARTNER_GETS
WHERE = {"evolution24": "Evolution24 apartments", "charlotte-square": "Charlotte Square"}


def qr(b, piece, employees=False):
    url = f"{URL[b['key']]}?utm_source={b['key']}-{piece}&utm_medium=qr&utm_campaign={CAMPAIGN}" + ("#employees" if employees else "")
    return col.qr(b, piece, url=url)


def tatum(b, dark=False, big=13):
    c = "#fff" if dark else "var(--ink)"
    m = "var(--om)" if dark else "var(--muted)"
    return (f'<div><div style="font:700 6.6pt/1 var(--sans);letter-spacing:.22em;text-transform:uppercase;color:{"var(--tan)" if dark else "var(--accent)"}">Your contact</div>'
            f'<div class="serif" style="margin-top:4pt;font-size:{big + 5}pt;line-height:1;color:{c}">{P["name"]}</div>'
            f'<div style="margin-top:4pt;font:600 {big * .66}pt/1.45 var(--sans);color:{c}">{P["email"]}<br>{P["phone"]}</div>'
            f'<div style="font:500 {big * .6}pt/1.45 var(--sans);color:{m}">{URL_TEXT[b["key"]]}</div></div>')


def tier_boxes(b, size=1.0):
    where = WHERE[b["key"]]
    box = lambda label, title, text, on: (
        f'<div style="padding:{14 * size}pt {14 * size}pt;border-radius:4pt;{"background:var(--ink);color:#fff" if on else "border:1pt solid var(--paper2);background:#fff"}">'
        f'<div style="font:700 {6.2 * size}pt/1 var(--sans);letter-spacing:.22em;text-transform:uppercase;color:{"var(--tan)" if on else "var(--accent)"}">{label}</div>'
        f'<div class="serif" style="margin-top:{6 * size}pt;font-size:{20 * size}pt;line-height:1">{title}</div>'
        f'<div style="margin-top:{6 * size}pt;font:500 {8.4 * size}pt/1.45 var(--sans);color:{"var(--om)" if on else "var(--muted)"}">{text}</div></div>')
    return (f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:{10 * size}pt">'
            + box("Partner · free", "Housing <em>partner</em>", f"No cost to your company. Your employees get partner incentives, a dedicated contact and help finding a home at {where}.", False)
            + box("Optional · employer-sponsored", "Employer <em style='color:var(--tan)'>sponsor</em>", "Everything in the partnership, plus your contribution toward an employee’s first month’s rent or security deposit. You decide whether, how much and for whom.", True)
            + "</div>")


def gets_grid(cols=2, size=1.0):
    items = "".join(f'<div style="padding-top:{7 * size}pt;border-top:1.5pt solid var(--tan)"><div class="serif" style="font-size:{14.5 * size}pt;line-height:1.05">{t}</div>'
                    f'<div style="margin-top:{3 * size}pt;font:500 {8.2 * size}pt/1.45 var(--sans);color:var(--muted)">{d}</div></div>' for t, d in GETS)
    return f'<div style="display:grid;grid-template-columns:repeat({cols},1fr);gap:{12 * size}pt {16 * size}pt">{items}</div>'


def one_pager(b):
    cs = b is CS
    title = "A home for <em style='color:var(--tan)'>your team.</em>" if cs else "Housing for <em style='color:var(--tan)'>your team.</em>"
    who = ("Charlotte Square is a 72-home apartment community in Rochester’s East End, managed by Evolution24 Properties." if cs
           else "Evolution24 Properties is a family-owned property management company based in Rochester.")
    front = f"""<div class="sheet" style="width:8.5in;height:11in;padding:.45in;background:#fff">
  <div style="height:100%;display:grid;grid-template-rows:3.3in auto auto 1fr auto;background:var(--paper)">
    <div class="photo dark" style="position:relative;background-image:linear-gradient(180deg,rgba(0,0,0,.6),rgba(0,0,0,.05) 35%,rgba(0,0,0,.15) 50%,rgba(0,0,0,.85)),url('{b['hero']}')">
      <div style="position:absolute;left:.45in;top:.35in">{col.logo(b, True, .85)}</div>
      <div style="position:absolute;left:.45in;right:.45in;bottom:.3in;color:#fff">
        <div class="kicker">Employee Housing Partnership · for employers</div>
        <div class="serif" style="margin-top:6pt;font-size:40pt;line-height:1;color:#fff">{title}</div></div>
    </div>
    <div style="padding:.28in .45in 0"><p style="font:500 10.5pt/1.5 var(--sans)">{who} We partner with local employers to make housing easier for their employees, especially people relocating to Rochester, starting new positions, or looking for a new place to call home.</p></div>
    <div style="padding:.22in .45in 0"><div class="kicker" style="margin-bottom:9pt">What your employees get</div>{gets_grid(2)}</div>
    <div style="padding:.24in .45in 0"><div class="kicker" style="margin-bottom:9pt">Two ways to partner</div>{tier_boxes(b)}</div>
    <div style="margin:0 .45in;padding:.16in 0 .24in;border-top:1pt solid var(--tan);display:grid;grid-template-columns:1fr 1in;gap:.3in;align-items:end">
      {tatum(b)}
      <div><div class="qr" style="background:#fff">{qr(b, 'one-pager')}</div><div style="margin-top:3pt;text-align:center;font:800 5.4pt/1.2 var(--sans);letter-spacing:.14em;text-transform:uppercase">Scan for details</div></div>
    </div>
  </div>
</div>"""
    steps = [("Talk with Tatum", "A short call about your team: who is hiring, who is relocating, and what would help."),
             ("Share it with your team", "We send an employee flyer and a link for your HR, onboarding and relocation materials."),
             ("We take it from there", "Your employees reach Tatum directly, and we help them find a home.")]
    step_html = "".join(f'<div><div style="display:inline-grid;place-items:center;width:20pt;height:20pt;border-radius:50%;background:var(--ink);color:var(--tan);font:800 8pt var(--sans)">{i}</div>'
                        f'<div class="serif" style="margin-top:6pt;font-size:15pt;line-height:1.05">{t}</div><div style="margin-top:3pt;font:500 8.2pt/1.45 var(--sans);color:var(--muted)">{d}</div></div>'
                        for i, (t, d) in enumerate(steps, 1))
    if cs:
        place = ("<div class='kicker' style='margin-bottom:8pt'>The building</div>"
                 f"<p style='font:500 9.5pt/1.5 var(--sans)'>{col.CS_P['desc']}</p>"
                 "<div style='margin-top:8pt;display:grid;grid-template-columns:1fr 1fr;gap:3pt 14pt;font:600 8.4pt/1.4 var(--sans)'>"
                 + "".join(f"<div>· {a}</div>" for a in col.CS_P["amenities"]) + "</div>")
    else:
        by = {}
        for p in build.PROPS:
            by.setdefault(p["city"], []).append(p["name"])
        place = ("<div class='kicker' style='margin-bottom:8pt'>Where</div>"
                 f"<p style='font:500 9.5pt/1.5 var(--sans)'>{len(build.PROPS)} buildings in {len(by)} cities: downtown lofts, historic buildings with character, and Charlotte Square’s new construction in the East End. Studios to three bedrooms, some furnished.</p>"
                 + "".join(f"<div style='margin-top:6pt;font:500 8.4pt/1.4 var(--sans)'><b style='letter-spacing:.14em;text-transform:uppercase;font-size:6.6pt;color:var(--accent)'>{c}</b><br>{', '.join(n)}</div>"
                           for c, n in sorted(by.items(), key=lambda kv: -len(kv[1]))))
    pics = "".join(f'<div class="photo" style="background-image:url(\'{p}\')"></div>' for p in b["photos"])
    back = f"""<div class="sheet" style="width:8.5in;height:11in;padding:.45in;background:#fff">
  <div style="height:100%;display:grid;grid-template-rows:2.6in auto 1fr auto;background:var(--paper)">
    <div style="display:grid;grid-template-columns:1.3fr 1fr 1fr;gap:4pt">{pics}</div>
    <div style="padding:.3in .45in 0"><div class="kicker" style="margin-bottom:10pt">How it works</div>
      <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:16pt">{step_html}</div></div>
    <div style="padding:.3in .45in 0;display:grid;grid-template-columns:1.25fr 1fr;gap:.35in">
      <div>{place}</div>
      <div><div class="kicker" style="margin-bottom:8pt">Who it helps</div>
        <div style="font:500 9.5pt/1.5 var(--sans)">
          <p style="padding:5pt 0;border-bottom:.6pt solid var(--paper2)"><b>New hires</b> starting a new position</p>
          <p style="padding:5pt 0;border-bottom:.6pt solid var(--paper2)"><b>People relocating</b> to the Rochester area</p>
          <p style="padding:5pt 0;border-bottom:.6pt solid var(--paper2)"><b>Anyone on your team</b> looking for a new place to call home</p></div>
        <div style="margin-top:12pt;font:500 8.6pt/1.5 var(--sans);color:var(--muted)">For your organization: one more resource for recruitment and retention, and a local contact your HR team can send people to.</div></div>
    </div>
    <div class="dark" style="margin:0 .45in .3in;padding:.22in .28in;background:var(--ink);border-radius:4pt;display:grid;grid-template-columns:1fr 1.05in;gap:.3in;align-items:center">
      <div><div class="serif" style="font-size:22pt;line-height:1.05;color:#fff">Start a <em style="color:var(--tan)">partnership.</em></div>
        <div style="margin-top:8pt">{tatum(b, dark=True, big=11)}</div></div>
      <div class="qr" style="background:#fff;padding:3pt">{qr(b, 'one-pager-back')}</div>
    </div>
  </div>
</div>"""
    return front + back


def employee_flyer(b):
    cs = b is CS
    brand = "Charlotte Square" if cs else "Evolution24 Properties"
    return f"""<div class="sheet" style="width:8.5in;height:11in;padding:.45in;background:#fff">
  <div style="height:100%;display:grid;grid-template-rows:4.6in 1fr auto;background:var(--paper)">
    <div class="photo dark" style="position:relative;background-image:linear-gradient(180deg,rgba(0,0,0,.6),rgba(0,0,0,0) 35%,rgba(0,0,0,.1) 50%,rgba(0,0,0,.85)),url('{b['photos'][0]}')">
      <div style="position:absolute;left:.45in;top:.35in">{col.logo(b, True, .85)}</div>
      <div style="position:absolute;left:.45in;right:.45in;bottom:.32in;color:#fff">
        <div class="kicker">An employee housing perk</div>
        <div class="serif" style="margin-top:6pt;font-size:{36 if cs else 42}pt;line-height:1;color:#fff">New job? New city? <em style="color:var(--tan)">New place.</em></div></div>
    </div>
    <div style="padding:.32in .45in 0;display:grid;grid-template-columns:1fr 1.6in;gap:.4in">
      <div><p class="serif" style="font-size:17pt;line-height:1.25">Your employer is a housing partner of {brand}. As an employee, you get:</p>
        <div style="margin-top:14pt">{gets_grid(2, .95)}</div></div>
      <div style="text-align:center"><div class="qr" style="background:#fff;padding:5pt;border:1.5pt solid var(--ink)">{qr(b, 'employee-flyer', employees=True)}</div>
        <div style="margin-top:6pt;font:800 7pt/1.3 var(--sans);letter-spacing:.16em;text-transform:uppercase">Scan, or call Tatum</div>
        <div class="serif" style="margin-top:4pt;font-size:16pt">{P['phone']}</div>
        <div style="font:600 7.4pt/1.4 var(--sans)">{P['email']}</div></div>
    </div>
    <div style="margin:0 .45in;padding:.16in 0 .26in;border-top:1pt solid var(--tan);display:flex;justify-content:space-between;align-items:flex-end;gap:.3in">
      <div style="font:600 9pt/1.4 var(--sans)">Tell Tatum where you work: she’ll share the partner incentives and help you find a home{' at Charlotte Square' if cs else ''}.<br><span style="color:var(--muted);font-weight:500">{URL_TEXT[b['key']]}</span></div>
      <p style="max-width:2.6in;font:500 6.2pt/1.4 var(--sans);color:var(--muted);text-align:right">Partner incentives are for employees of partner companies, on new leases. Equal Housing Opportunity. <span class="eho" style="vertical-align:middle">{EHO}</span></p>
    </div>
  </div>
</div>"""


def postcard(b):
    cs = b is CS
    front = f"""<div class="photo" style="position:absolute;inset:-{BLEED}in;background-image:linear-gradient(90deg,var(--ink) 0%,rgba(0,0,0,.55) 45%,rgba(0,0,0,0) 75%),url('{b['hero']}')"></div>
<div class="dark" style="position:absolute;left:.4in;top:.38in">{col.logo(b, True, .62)}</div>
<div class="dark" style="position:absolute;left:.4in;bottom:.4in;width:3.4in;color:#fff">
  <div class="kicker" style="font-size:6.4pt">Employee Housing Partnership</div>
  <div class="serif" style="margin-top:5pt;font-size:30pt;line-height:1;color:#fff">{'A home for' if cs else 'Housing for'} <em style="color:var(--tan)">your team.</em></div></div>"""
    back = f"""<div style="position:absolute;inset:.32in .36in;display:grid;grid-template-columns:1fr 1.15in;gap:.28in">
  <div><div class="serif" style="font-size:15pt;line-height:1.1">A free housing partnership for {'Rochester' if cs else 'local'} employers.</div>
    <div style="margin-top:6pt;font:500 7.4pt/1.5 var(--sans);color:var(--muted)">Your employees get partner incentives, help finding a home{' at Charlotte Square' if cs else ''} and one local contact, especially when they’re relocating or starting a new job. Optional: sponsor part of an employee’s first month’s rent or security deposit.</div>
    <div style="margin-top:10pt">{tatum(b, big=9.5)}</div></div>
  <div style="align-self:end"><div class="qr" style="background:#fff">{qr(b, 'postcard')}</div>
    <div style="margin-top:3pt;text-align:center;font:800 5pt/1.2 var(--sans);letter-spacing:.14em;text-transform:uppercase">Scan for details</div></div>
</div>"""
    return col.bled(6, 4, front, "var(--ink)") + col.bled(6, 4, back, "var(--paper)")


def card(b):
    front = f'<div class="dark" style="position:absolute;inset:0;display:grid;place-items:center">{col.logo(b, True, .62)}</div>'
    back = f"""<div style="position:absolute;inset:.2in .22in;display:grid;grid-template-columns:1fr .78in;gap:.14in;align-items:end">
  <div><div class="serif" style="font-size:16pt;line-height:1;font-weight:600">{P['name']}</div>
    <div style="margin-top:3pt;width:.4in;height:1pt;background:var(--tan)"></div>
    <div style="margin-top:6pt;font:500 6.6pt/1.5 var(--sans)"><div>{P['email']}</div><div>{P['phone']}</div><div style="color:var(--muted)">{b['address']}</div></div></div>
  <div><div class="qr" style="background:#fff">{qr(b, 'business-card')}</div>
    <div style="margin-top:2pt;text-align:center;font:600 4.4pt/1.2 var(--sans)">Employee housing</div></div>
</div>"""
    return col.bled(3.5, 2, front, "var(--ink)") + col.bled(3.5, 2, back, "var(--paper)")


def round_sticker(b, d, piece):
    s = d / 3
    return f"""<div style="position:absolute;inset:0;border-radius:50%;background:var(--ink);display:grid;place-items:center;text-align:center;color:#fff">
  <div>
    <div style="font:800 {6.6 * s}pt/1.2 var(--sans);letter-spacing:.2em;text-transform:uppercase;color:var(--tan)">Employee<br>housing perk</div>
    <div class="qr" style="margin:{5 * s}pt auto 0;width:{1.3 * s}in;background:#fff;padding:{3 * s}pt;border-radius:{4 * s}pt">{qr(b, piece, employees=True)}</div>
    <div class="serif" style="margin-top:{5 * s}pt;font-size:{13 * s}pt;line-height:1;color:#fff">Scan to <em style="color:var(--tan)">find a home</em></div>
    <div style="margin-top:{4 * s}pt;font:700 {5 * s}pt/1.2 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--om)">{'Charlotte Square' if b is CS else 'Evolution24'}</div>
  </div></div>"""


def stickers(b):
    rnd = col.bled(3, 3, round_sticker(b, 3, "sticker-round"), "var(--ink)")
    cells = "".join(f'<div style="position:relative;width:2.5in;height:2.5in">{round_sticker(b, 2.5, "sticker-sheet")}'
                    f'<div style="position:absolute;inset:-1pt;border-radius:50%;border:.4pt solid #bbb"></div></div>' for _ in range(12))
    sheet = (f'<div class="sheet" style="width:8.5in;height:11in;background:#fff;display:grid;place-content:center">'
             f'<div style="display:grid;grid-template-columns:repeat(3,2.5in);gap:.12in .25in">{cells}</div></div>')
    return rnd, sheet


def social(b, w, h):
    cs = b is CS
    wide = w > h
    title = ("A home for <em style='color:var(--tan)'>your team.</em>" if cs else "Housing for <em style='color:var(--tan)'>your team.</em>")
    if wide:
        return f"""<div class="sheet dark" style="width:{w}px;height:{h}px;background:var(--ink);color:#fff">
  <div class="photo" style="position:absolute;inset:0 0 0 46%;background-image:linear-gradient(90deg,var(--ink),rgba(0,0,0,0) 35%),url('{b['hero']}')"></div>
  <div style="position:absolute;left:64px;top:56px;width:560px">{col.logo(b, True, .8)}
    <div class="kicker" style="margin-top:56px;font-size:16px">Employee Housing Partnership</div>
    <div class="serif" style="margin-top:14px;font-size:64px;line-height:1;color:#fff">{title}</div>
    <div style="margin-top:20px;font:500 21px/1.45 var(--sans);color:var(--om)">A free partnership for Rochester employers: incentives, a dedicated contact and relocation help for your employees.</div>
    <div style="margin-top:22px;font:700 18px/1.3 var(--sans);letter-spacing:.06em;color:var(--tan)">{URL_TEXT[b['key']]}</div></div></div>"""
    items = "".join(f'<div style="padding:16px 0;border-top:2px solid rgba(255,255,255,.14)"><div class="serif" style="font-size:36px;line-height:1;color:#fff">{t}</div>'
                    f'<div style="margin-top:6px;font:500 20px/1.4 var(--sans);color:var(--om)">{d}</div></div>' for t, d in GETS)
    return f"""<div class="sheet dark" style="width:{w}px;height:{h}px;background:var(--ink);color:#fff">
  <div class="photo" style="position:absolute;inset:0 0 58% 0;background-image:linear-gradient(180deg,rgba(0,0,0,.55),rgba(0,0,0,0) 40%,var(--ink)),url('{b['hero']}')"></div>
  <div style="position:absolute;left:72px;top:64px">{col.logo(b, True, 1)}</div>
  <div style="position:absolute;left:72px;right:72px;top:470px">
    <div class="kicker" style="font-size:18px">Employee Housing Partnership · for employers</div>
    <div class="serif" style="margin-top:14px;font-size:76px;line-height:1;color:#fff">{title}</div>
    <div style="margin-top:22px;display:grid;grid-template-columns:1fr 1fr;column-gap:36px">{items}</div>
    <div style="margin-top:20px;font:700 21px/1.3 var(--sans);letter-spacing:.06em;color:var(--tan)">Free to partner · {URL_TEXT[b['key']]}</div>
  </div></div>"""


# ---------------------------------------------------------------- the outreach words
def letter(b):
    """Tatum's outreach letter (her draft, tightened), for each brand."""
    cs = b is CS
    intro = ("My name is Tatum Hartmann, and I’m reaching out on behalf of Charlotte Square, a 72-home apartment community in Rochester’s East End, managed by Evolution24 Properties."
             if cs else "My name is Tatum Hartmann, and I’m reaching out on behalf of Evolution24 Properties, a family-owned property management company based in Rochester.")
    home = ", at Charlotte Square" if cs else ""
    return [
        "[Date]", "[Name]\n[Title]\n[Company Name]\n[Street address]\n[City, State ZIP]",
        "Hello [Name],",
        intro,
        "We’re partnering with local employers to give their employees an easier path to quality housing, especially people relocating to Rochester, starting a new position, or looking for a new place to call home. I’d love to explore an employee housing partnership with [Company Name].",
        f"The partnership is free for your organization. Your employees would get:",
        "• Exclusive rental incentives and move-in promotions",
        f"• Personal help with their apartment search and leasing{home}",
        "• A dedicated local contact for housing questions",
        "• Help finding a home when relocating to the Rochester area",
        "For companies that want to go a step further, there is an optional employer-sponsored incentive: your organization contributes toward an employee’s first month’s rent or security deposit, as a recruiting or retention benefit. You decide whether, how much and for whom.",
        "Our goal is a relationship that makes finding housing easier for your employees, and gives your organization one more resource for recruitment and retention.",
        "Would you be the right person to speak with about employee benefits, HR partnerships or relocation resources? If not, I’d be grateful if you could point me to the right colleague. I’d love to share more about what we have in mind.",
    ]


def outreach_txt(b):
    cs = b is CS
    name = "Charlotte Square" if cs else "Evolution24 Properties"
    body = letter(b)[2:]
    sig = f"Thank you,\n\n{P['name']}\n{name}\n{P['email']} · {P['phone']}\n{URL_TEXT[b['key']]}"
    first = "\n\n".join(x if not x.startswith("• ") else x for x in body).replace("\n\n• ", "\n• ")
    return f"""{name}: Employee Housing Partnership outreach
(Fill in the [brackets]. The letter on Tatum's letterhead is in this folder too.)

======================================================================
1. FIRST EMAIL
======================================================================
Subject: Employee housing partnership for [Company Name]

{first}

{sig}

======================================================================
2. FOLLOW-UP (about a week later, as a reply to the first)
======================================================================
Subject: Re: Employee housing partnership for [Company Name]

Hi [Name],

I wanted to follow up on my note about an employee housing partnership with [Company Name]. It's free for your organization, and it gives your new hires and relocating employees a local contact, help finding a home{' at Charlotte Square' if cs else ''} and partner move-in incentives.

There's a one-page overview here: {URL[b['key']]}

Would a 15-minute call next week work? If someone else on your team handles benefits or relocation, I'd be glad to reach out to them instead.

{sig}

======================================================================
3. LINKEDIN NOTE (connection request, under 300 characters)
======================================================================
Hi [Name], I'm Tatum with {'Charlotte Square, managed by Evolution24' if cs else 'Evolution24 Properties'} in Rochester. We're starting free employee housing partnerships with local employers: incentives and leasing help for new hires and people relocating. I'd love to connect and share more.
"""


# ---------------------------------------------------------------- the kits
def kit(b):
    base = OUT / f"partners-{b['key']}"
    if base.exists():
        shutil.rmtree(base)
    work = OUT / "work" / f"partners-{b['key']}"
    work.mkdir(parents=True, exist_ok=True)
    jobs = []

    def job(name, folder, body, w_in, h_in, pages=1, px=None):
        (base / folder).mkdir(parents=True, exist_ok=True)
        html = work / f"{name}.html"
        if px:
            w, h = px
            html.write_text(col.page_html(b, body, f"{w}px {h}px"))
            jobs.append(dict(html=str(html), pdf=None, pngs=[str(base / folder / f"{name}.jpg")], w=f"{w}px", h=f"{h}px", vw=w, vh=h, scale=1))
            return
        html.write_text(col.page_html(b, body, f"{w_in}in {h_in}in"))
        (base / "previews").mkdir(parents=True, exist_ok=True)
        pngs = [str(base / "previews" / f"{name}{'' if pages == 1 else '-' + ('front', 'back')[i]}.png") for i in range(pages)]
        jobs.append(dict(html=str(html), pdf=str(base / folder / f"{name}.pdf"), pngs=pngs, w=f"{w_in}in", h=f"{h_in}in",
                         vw=w_in * 96, vh=h_in * 96 * pages, scale=2))

    B2 = 2 * BLEED
    if b is CS:  # Charlotte Square's pieces: its official logo files and its website's look (charlotte.py)
        X = col.CSX
        X.bind(collateral=types.SimpleNamespace(**vars(col)), partners=types.SimpleNamespace(**globals()))
        T = types.SimpleNamespace(one_pager=X.one_pager, employee_flyer=X.employee_flyer, postcard=X.postcard, card=X.card,
                                  stickers=X.partner_stickers, social=X.partner_social)
    else:
        T = types.SimpleNamespace(one_pager=one_pager, employee_flyer=employee_flyer, postcard=postcard, card=card, stickers=stickers, social=social)
    job("employer-one-pager", "print", T.one_pager(b), 8.5, 11, pages=2)
    job("employee-flyer", "print", T.employee_flyer(b), 8.5, 11)
    job("postcard", "print", T.postcard(b), 6 + B2, 4 + B2, pages=2)
    job("business-card-tatum", "print", T.card(b), 3.5 + B2, 2 + B2, pages=2)
    rnd, sheet = T.stickers(b)
    job("round-3in", "stickers", rnd, 3 + B2, 3 + B2)
    job("sheet-letter", "stickers", sheet, 8.5, 11)
    job("linkedin", "social", T.social(b, 1200, 627), 0, 0, px=(1200, 627))
    job("feed", "social", T.social(b, 1080, 1350), 0, 0, px=(1080, 1350))
    col.draw(jobs)

    # outreach: the letter on Tatum's letterhead, and the emails
    out = base / "outreach"
    out.mkdir(parents=True, exist_ok=True)
    person = next(p for p in lh.PEOPLE if p["name"] == P["name"] and (p["logo"] == "charlotte-square") == (b is CS))
    pics = lh.pictures(work)
    docx = out / f"{'Charlotte Square' if b is CS else 'Evolution24'} Partnership Letter - Tatum.docx"
    lh.letterhead(person, pics, docx, letter=letter(b))
    if shutil.which("soffice"):
        subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(out), str(docx)], check=True, capture_output=True)
    (out / "outreach.txt").write_text(outreach_txt(b))
    (base / "letterhead").mkdir(exist_ok=True)
    blank = ROOT / "tools/letterhead/out"
    for f in blank.glob(f"{person['file']}.*"):
        shutil.copy(f, base / "letterhead" / f.name)
    (base / "README.txt").write_text(readme(b))
    z = OUT / f"{'Charlotte Square' if b is CS else 'Evolution24'} Employee Housing Partnership Kit.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(base.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(base))
    print(z.name, f"{z.stat().st_size / 1e6:.1f} MB")


def readme(b):
    return f"""{'Charlotte Square' if b is CS else 'Evolution24'} · Employee Housing Partnership kit

The program: a free partnership for local employers. Their employees get partner incentives,
help finding a home and one contact ({P['name']}, {P['email']}, {P['phone']}). Optional tier:
the employer sponsors part of an employee's first month's rent or security deposit.
Employer page: {URL[b['key']]}  (has the employer form; enquiries arrive as "Employee housing partnership")

outreach/
  *Partnership Letter - Tatum.docx/.pdf   the outreach letter on Tatum's letterhead. Open the .docx with
                                           Google Docs, fill in the [brackets], then print or attach.
  outreach.txt                             first email, a follow-up a week later, and a LinkedIn note.
print/
  employer-one-pager.pdf    letter, two sides: the program for HR (leave it, attach it, or print it).
  employee-flyer.pdf        letter: for a partner's break room, intranet or onboarding packet.
  postcard.pdf              6 x 4 in leave-behind, two sides, 1/8 in bleed (trim to 6 x 4).
  business-card-tatum.pdf   3.5 x 2 in, two sides, 1/8 in bleed. Its QR opens the employer page.
stickers/
  round-3in.pdf             3 in circle, 1/8 in bleed, for a sticker printer: for partners' welcome kits.
  sheet-letter.pdf          twelve 2.5 in rounds on a letter sheet, to print on sticker paper and cut.
social/
  linkedin.jpg (1200 x 627) and feed.jpg (1080 x 1350): announcing the program to employers.
letterhead/                 Tatum's blank letterhead.
previews/                   PNGs of every print piece.

QR codes: tagged utm_source={b['key']}-<piece>, utm_medium=qr, utm_campaign={CAMPAIGN}, so the analytics
dashboard shows which pieces are scanned. The employee flyer and stickers open the page's "For employees" part.
Remake: python3 tools/collateral/partners.py
"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for b in (EVO, CS):
        kit(b)


if __name__ == "__main__":
    main()
