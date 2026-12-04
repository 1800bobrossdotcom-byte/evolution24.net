"""Charlotte Square's pieces, in the look of charlottesquareroc.com (its "Gallery" style).

The official logo files (brand/ in the charlottesquareroc.com repo, copied to charlotte-square/logo),
never retyped: horizontal in colour on white, white on the brick red, the C mark where space is
tight. Clear space of a quarter of the red square's height round the logo; horizontal no smaller than
1.5 in, the C no smaller than 1/4 in (Charlotte-Square-Logo-Guide.pdf).

The site's Gallery treatment: white grounds and generous margins, hairline rules, photography framed
on the page (not under text), Instrument Serif at regular weight with italic emphasis in oxblood,
DM Sans with spaced capital eyebrows led by a short rule, quiet radius, no shadows, and an ink
band for the call to action.

collateral.py (Holiday Savings) and partners.py (Employee Housing Partnership) call bind() with
themselves, then use these pieces for the Charlotte Square kit.
"""
from pathlib import Path

A = Path(__file__).resolve().parent / "charlotte-square"
col = None   # collateral.py, set by bind()
pp = None    # partners.py, set by bind()


def bind(collateral=None, partners=None):
    global col, pp
    if collateral:
        col = collateral
    if partners:
        pp = partners


def img(name):
    return (A / "img" / name).as_uri()


HERO = img("hero-exterior.jpg")
PHOTOS = {k: img(v) for k, v in dict(
    exterior="hero-exterior.jpg", terrace="hero-terrace.jpg", lounge="hero-lounge.jpg", kitchen="residence-kitchen.jpg",
    living="unit-living.jpg", roof="terrace.jpg", plaza="exterior-plaza.jpg", leasing="leasing-lounge.jpg", open="unit-open-plan.jpg").items()}

_svg = {}


def logo(kind="horizontal", tone="color", width="2in"):
    """The official logo file, inline (it stays vector in the PDFs). kind: horizontal, stacked, mark."""
    f = f"charlotte-square-mark-{tone}.svg" if kind == "mark" else f"charlotte-square-logo-{kind}-{tone}.svg"
    if f not in _svg:
        _svg[f] = (A / "logo" / f).read_text()
    return f'<div class="cslogo" style="width:{width}">{_svg[f]}</div>'


def css():
    fd = (A / "fonts").as_uri()
    return f"""
@font-face {{ font-family: 'Instrument Serif'; src: url('{fd}/instrument-serif-latin.woff2') format('woff2'); font-weight: 400; }}
@font-face {{ font-family: 'Instrument Serif'; src: url('{fd}/instrument-serif-italic-latin.woff2') format('woff2'); font-style: italic; font-weight: 400; }}
@font-face {{ font-family: 'DM Sans'; src: url('{fd}/dm-sans-latin.woff2') format('woff2'); font-weight: 100 1000; }}
:root {{ --bg:#FFFFFF; --elev:#FAF8F5; --sunken:#F3F0EB; --ink:#1A1A1A; --muted:#4F4B47; --subtle:#6F6A65;
  --line:rgba(26,26,26,.14); --line-strong:rgba(26,26,26,.4); --accent:#7A1F12; --on-dark:#E8A48F; --brick:#A93B3F;
  --serif:'Instrument Serif', Georgia, serif; --sans:'DM Sans', Arial, sans-serif; --fg: currentColor; --r: 3pt; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font-family: var(--sans); color: var(--ink); background: #fff; }}
.sheet {{ position: relative; overflow: hidden; break-after: page; background: var(--bg); }}
.sheet:last-child {{ break-after: auto; }}
.cslogo svg {{ display: block; width: 100%; height: auto; }}
.cslogo title {{ display: none; }}
.h {{ font-family: var(--serif); font-weight: 400; letter-spacing: -.01em; line-height: 1.02; color: var(--ink); }}
.h em {{ font-style: italic; color: var(--accent); }}
.dark .h, .dark.h {{ color: #fff; }}
.dark .h em, .dark.h em {{ color: var(--on-dark); }}
.eb {{ display: flex; align-items: center; gap: .9em; font: 600 7pt/1.2 var(--sans); letter-spacing: .24em; text-transform: uppercase; color: var(--accent); }}
.eb::before {{ content: ""; flex: none; width: 2.3em; height: .75pt; background: currentColor; }}
.eb.c {{ justify-content: center; }}
.eb.c::after {{ content: ""; flex: none; width: 2.3em; height: .75pt; background: currentColor; }}
.dark .eb {{ color: var(--on-dark); }}
.p {{ font: 400 9.5pt/1.55 var(--sans); color: var(--muted); }}
.dark .p {{ color: rgba(255,255,255,.74); }}
.ph {{ background-size: cover; background-position: center; border-radius: var(--r); background-color: var(--sunken); }}
.hair {{ border-top: .75pt solid var(--line); }}
.badge {{ display: inline-block; padding: .5em 1em; border: .75pt solid var(--line-strong); border-radius: 99pt; font: 600 6.6pt/1 var(--sans); letter-spacing: .16em; text-transform: uppercase; }}
.qr svg {{ display: block; width: 100%; height: auto; }}
.qrbox {{ background: #fff; padding: 4pt; border: .75pt solid var(--line-strong); border-radius: var(--r); }}
.eho {{ display: inline-flex; align-items: center; gap: .5em; }}
.eho svg {{ width: 1.5em; height: 1.5em; }}
.fig {{ font-family: var(--serif); font-weight: 400; letter-spacing: -.02em; line-height: .86; }}
.band {{ background: var(--ink); color: #fff; border-radius: var(--r); }}
"""


# ---------------------------------------------------------------- shared bits
def figs(scale, dark=False):
    """$500 + $100, the offer in figures, in the serif, the plus in oxblood."""
    c = "#fff" if dark else "var(--ink)"
    sub = "rgba(255,255,255,.7)" if dark else "var(--muted)"
    acc = "var(--on-dark)" if dark else "var(--accent)"
    f = lambda big, small: (f'<div><div class="fig" style="font-size:{scale}pt;color:{c}">{big}</div>'
                            f'<div style="margin-top:{scale * .14}pt;font:600 {max(5.5, scale * .08)}pt/1.25 var(--sans);letter-spacing:.2em;'
                            f'text-transform:uppercase;color:{sub}">{small}</div></div>')
    return (f'<div style="display:flex;align-items:flex-start;gap:{scale * .2}pt">{f("$500", "off your first month")}'
            f'<div class="fig" style="font-size:{scale * .62}pt;font-style:italic;color:{acc};padding-top:{scale * .1}pt">+</div>{f("$100", "Visa gift card")}</div>')


def price_rows(size=9.5, n=6):
    rows = col.offer_lines(col.CS)[:n]
    return "".join(f'<div style="display:grid;grid-template-columns:auto 1fr auto;gap:{size}pt;align-items:baseline;padding:{size * .55}pt 0;border-bottom:.75pt solid var(--line)">'
                   f'<b style="font:600 {size}pt/1.2 var(--sans)">{a}</b><span style="font:400 {size * .92}pt/1.2 var(--sans);color:var(--muted)">{m}</span>'
                   f'<span class="h" style="font-size:{size * 1.55}pt;line-height:1">{r}</span></div>' for a, m, r in rows)


def low():
    return col.build.money(col.CS_UNITS[0]["rent"]) if col.CS_UNITS else None


def fine(b, size=6.2, color="var(--subtle)"):
    return f'<p style="font:400 {size}pt/1.45 var(--sans);color:{color}">{col.small_print(b)} <span class="eho" style="vertical-align:middle">{col.EHO}</span></p>'


def contact(b, size=1.0, dark=False):
    c = "#fff" if dark else "var(--ink)"
    return (f'<div><div class="eb" style="font-size:{6.4 * size}pt">{b["who"]}</div>'
            f'<div class="h" style="margin-top:{5 * size}pt;font-size:{24 * size}pt;color:{c}">{b["phone"]}</div>'
            f'<div style="margin-top:{2 * size}pt;font:500 {8.6 * size}pt/1.35 var(--sans);color:{c}">{b["url_text"]}</div></div>')


def qr_block(svg, label, width, size=1.0):
    return (f'<div style="width:{width}"><div class="qr qrbox">{svg}</div>'
            f'<div style="margin-top:{5 * size}pt;text-align:center;font:600 {6 * size}pt/1.2 var(--sans);letter-spacing:.18em;text-transform:uppercase;color:var(--muted)">{label}</div></div>')


# ---------------------------------------------------------------- Holiday Savings
def flyer(b):
    head = f'Holiday pricing, <em>from {low()}</em>' if low() else "Ask about the homes open now"
    return f"""<div class="sheet" style="width:8.5in;height:11in;padding:.55in .6in .45in">
  <div style="display:flex;justify-content:space-between;align-items:center">{logo(width='2.1in')}<span class="badge">{col.DATES}</span></div>
  <div style="margin-top:.32in;display:grid;grid-template-columns:1fr 3.35in;gap:.35in;align-items:end">
    <div><div class="eb">Holiday savings</div>
      <div class="h" style="margin-top:12pt;font-size:42pt">Sign this December, <em>save twice.</em></div>
      <p class="p" style="margin-top:12pt;font-size:10.5pt">On new leases signed {col.DATES} at Charlotte Square: $500 off your first month, and a $100 Visa gift card.</p></div>
    <div class="ph" style="height:2.75in;background-image:url('{PHOTOS['living']}')"></div>
  </div>
  <div class="ph" style="margin-top:.2in;height:2.15in;background-image:url('{HERO}');background-position:center 62%"></div>
  <div style="margin-top:.28in;display:grid;grid-template-columns:1fr 1.45in;gap:.45in;align-items:start">
    <div>{figs(52)}
      <div class="h" style="margin-top:.24in;font-size:19pt">{head}</div>
      <div style="margin-top:4pt">{price_rows(8.6, 3)}</div>
      <p style="margin-top:5pt;font:400 8pt/1.3 var(--sans);color:var(--subtle)">The $500 off and the gift card come on top of the holiday prices.</p></div>
    <div style="padding-top:4pt">{qr_block(col.qr(b, 'flyer'), 'Scan to see the homes', '1.45in')}</div>
  </div>
  <div class="hair" style="position:absolute;left:.6in;right:.6in;bottom:.42in;padding-top:.14in;display:flex;justify-content:space-between;align-items:flex-end;gap:.4in">
    {contact(b, .8)}<div style="max-width:3.9in">{fine(b, 6.2)}</div></div>
</div>"""


def poster(b):
    B = col.BLEED
    inner = f"""<div style="position:absolute;inset:.7in .75in auto;display:flex;justify-content:space-between;align-items:center">
  {logo(width='3.6in')}<span class="badge" style="font-size:10pt">{col.DATES}</span></div>
<div style="position:absolute;left:.75in;right:.75in;top:2.05in">
  <div class="eb" style="font-size:12pt">Holiday savings</div>
  <div class="h" style="margin-top:.18in;font-size:84pt">Sign this December, <em>save twice.</em></div></div>
<div class="ph" style="position:absolute;left:.75in;right:.75in;top:4.85in;height:4.5in;background-image:url('{HERO}');background-position:center 60%"></div>
<div style="position:absolute;left:.75in;right:.75in;top:9.8in">{figs(112)}
  <p class="p" style="margin-top:.22in;font-size:17pt;color:var(--ink)">On new leases signed {col.DATES} at Charlotte Square.</p></div>
<div class="hair" style="position:absolute;left:.75in;right:.75in;bottom:.7in;padding-top:.32in;display:grid;grid-template-columns:2.3in 1fr;gap:.45in;align-items:center">
  {qr_block(col.qr(b, 'poster'), 'Scan to see the homes', '2.3in', 1.7)}
  <div>{contact(b, 1.6)}<div style="margin-top:.24in">{fine(b, 8.4)}</div></div></div>"""
    return col.bled(11, 17, inner, "#fff")


def door_hanger(b):
    hole = '<div style="position:absolute;left:50%;top:.55in;width:1.25in;height:1.25in;margin-left:-.625in;border-radius:50%;border:.75pt dashed var(--line-strong)"></div>'
    front = f"""{hole}
<div style="position:absolute;left:0;right:0;top:2.15in;display:flex;justify-content:center">{logo('stacked', width='2in')}</div>
<div class="ph" style="position:absolute;left:.32in;right:.32in;top:4.35in;height:2.55in;background-image:url('{PHOTOS['terrace']}')"></div>
<div style="position:absolute;left:.32in;right:.32in;top:7.2in">
  <div class="eb">Holiday savings · {col.DATES.split(',')[0]}</div>
  <div class="h" style="margin-top:8pt;font-size:28pt">Sign this December, <em>save twice.</em></div>
  <div style="margin-top:.2in">{figs(46)}</div></div>"""
    back = f"""{hole}
<div style="position:absolute;left:.32in;right:.32in;top:2.15in;text-align:center">
  <div class="eb c">Scan to see the homes</div>
  <div style="margin:10pt auto 0;width:2.1in">{qr_block(col.qr(b, 'door-hanger'), b['url_text'].replace('evolution24.net/', 'evolution24.net/<br>'), '2.1in')}</div></div>
<div style="position:absolute;left:.32in;right:.32in;top:5.55in">
  <div class="h" style="font-size:19pt">{'Holiday pricing, <em>from ' + low() + '</em>' if low() else 'Open now'}</div>
  <div style="margin-top:4pt">{price_rows(7.6, 5)}</div>
  <div style="margin-top:.24in">{contact(b, .78)}</div>
  <div style="margin-top:.16in">{fine(b, 5.6)}</div>
  <div style="margin-top:.16in">{logo(width='1.6in')}</div></div>"""
    return col.bled(4.25, 11, front, "#fff") + col.bled(4.25, 11, back, "#fff")


def offer_card(b):
    front = f"""<div style="position:absolute;inset:-{col.BLEED}in;background:var(--brick)"></div>
<div style="position:absolute;left:.22in;top:.22in">{logo(tone='white', width='1.6in')}</div>
<div style="position:absolute;left:.22in;right:.22in;bottom:.2in;display:flex;justify-content:space-between;align-items:flex-end;color:#fff">
  <div class="fig" style="font-size:30pt;color:#fff">$500 <i style="font-size:20pt">+</i> $100</div>
  <div style="font:600 5pt/1.4 var(--sans);letter-spacing:.2em;text-transform:uppercase;text-align:right">Holiday savings<br>{col.DATES.split(',')[0]}</div></div>"""
    back = f"""<div style="position:absolute;inset:.18in .2in;display:grid;grid-template-columns:1fr .92in;gap:.16in;align-items:center">
  <div><div class="eb" style="font-size:4.8pt">Holiday savings</div>
    <div class="h" style="margin-top:4pt;font-size:12.5pt;line-height:1.05">$500 off your first month <em>+ a $100 Visa gift card</em></div>
    <div style="margin-top:4pt;font:400 5.6pt/1.4 var(--sans);color:var(--muted)">On new leases signed {col.DATES}.</div>
    <div class="h" style="margin-top:5pt;font-size:12pt">{b['phone']}</div></div>
  <div class="qr qrbox" style="padding:2pt">{col.qr(b, 'offer-card')}</div></div>"""
    return col.bled(3.5, 2, front, "var(--brick)") + col.bled(3.5, 2, back, "#fff")


def business_card(b, person, qr_svg=None, qr_label=None):
    """Front: the white logo on the brick red. Back: the person, on white."""
    front = f"""<div style="position:absolute;inset:-{col.BLEED}in;background:var(--brick)"></div>
<div style="position:absolute;inset:0;display:grid;place-items:center">{logo(tone='white', width='2.3in')}</div>"""
    lines = "".join(f'<div>{x}</div>' for x in person["lines"])
    svg = qr_svg or col.qr(b, 'business-card', url=b['card_url'] + f'?utm_source={b["key"]}-business-card&utm_medium=qr&utm_campaign=cards')
    back = f"""<div style="position:absolute;left:.22in;top:.2in">{logo('mark', width='.3in')}</div>
<div style="position:absolute;inset:.2in .22in;display:grid;grid-template-columns:1fr .74in;gap:.16in;align-items:end">
  <div><div class="h" style="font-size:17pt;line-height:1">{person['name']}</div>
    <div class="eb" style="margin-top:4pt;font-size:4.8pt">Leasing · Charlotte Square</div>
    <div style="margin-top:6pt;font:400 6.4pt/1.5 var(--sans);color:var(--ink)">{lines}<div style="color:var(--muted)">{b['address']}</div></div></div>
  <div><div class="qr qrbox" style="padding:2pt">{svg}</div>
    <div style="margin-top:2pt;text-align:center;font:500 4.4pt/1.2 var(--sans);color:var(--muted)">{qr_label or b['card_url_text']}</div></div></div>"""
    return col.bled(3.5, 2, front, "var(--brick)") + col.bled(3.5, 2, back, "#fff")


def round_face(d, top, mid, svg, foot, qr_w=1.25):
    """A round sticker d in across, white: the C mark, a line, the QR code, a line."""
    s = d / 3
    return f"""<div style="position:absolute;inset:0;border-radius:50%;background:#fff;border:{1.2 * s}pt solid var(--ink);display:grid;place-items:center;text-align:center">
  <div style="display:flex;flex-direction:column;align-items:center">
    {logo('mark', width=f'{.3 * s:.3f}in')}
    <div style="margin-top:{5 * s}pt;font:600 {5.8 * s}pt/1.25 var(--sans);letter-spacing:.2em;text-transform:uppercase;color:var(--accent)">{top}</div>
    <div class="qr" style="margin-top:{4 * s}pt;width:{qr_w * s}in">{svg}</div>
    <div class="h" style="margin-top:{3 * s}pt;font-size:{13 * s}pt">{mid}</div>
    <div style="margin-top:{3 * s}pt;font:500 {4.6 * s}pt/1.2 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--subtle)">{foot}</div>
  </div></div>"""


def sticker_sheet(face):
    cells = "".join(f'<div style="position:relative;width:2.5in;height:2.5in">{face()}'
                    f'<div style="position:absolute;inset:-1pt;border-radius:50%;border:.4pt solid #bbb"></div></div>' for _ in range(12))
    return (f'<div class="sheet" style="width:8.5in;height:11in;display:grid;place-content:center">'
            f'<div style="display:grid;grid-template-columns:repeat(3,2.5in);gap:.12in .25in">{cells}</div></div>')


def stickers(b):
    face = lambda d, piece: round_face(d, "Holiday savings", "$500 off <em>+ $100</em>", col.qr(b, piece), f"Scan to see the homes · {col.YEAR}")
    rnd = col.bled(3, 3, face(3, "sticker-round"), "#fff")
    sq = col.bled(2, 2, f"""<div style="position:absolute;inset:0;border:1pt solid var(--ink);border-radius:4pt;padding:.13in;display:grid;grid-template-rows:auto 1fr auto;justify-items:center;text-align:center">
  <div style="display:flex;align-items:center;gap:5pt">{logo('mark', width='.25in')}<span style="font:600 5.6pt/1 var(--sans);letter-spacing:.2em;text-transform:uppercase;color:var(--accent)">Holiday deals</span></div>
  <div class="qr" style="margin:.06in 0;width:1.12in">{col.qr(b, 'sticker-square')}</div>
  <div class="h" style="font-size:12pt">$500 off <em>+ $100</em></div></div>""", "#fff")
    return {"round-3in": rnd, "square-2in": sq, "sheet-letter": sticker_sheet(lambda: face(2.5, "sticker-sheet"))}


def social(b, kind, w, h):
    tall = h > w * 1.3
    if kind == "offer":
        return f"""<div class="sheet" style="width:{w}px;height:{h}px;padding:{'120px' if tall else '72px'} 80px">
  <div style="display:flex;justify-content:space-between;align-items:center">{logo(width='420px')}</div>
  <div class="ph" style="margin-top:{'90px' if tall else '48px'};height:{'860px' if tall else '430px'};background-image:url('{HERO}');background-position:center 62%"></div>
  <div class="eb" style="margin-top:{'72px' if tall else '46px'};font-size:20px">Holiday savings · {col.DATES}</div>
  <div style="margin-top:28px">{figs(124 if tall else 100)}</div>
  <div class="h" style="margin-top:{'52px' if tall else '30px'};font-size:{58 if tall else 46}px;line-height:1.1">On new leases signed this month <em>at Charlotte Square.</em></div>
  <div class="hair" style="position:absolute;left:80px;right:80px;bottom:{'120px' if tall else '64px'};padding-top:24px;display:flex;justify-content:space-between;font:500 24px/1.3 var(--sans)">
    <span>{b['url_text']}</span><span>{b['phone']}</span></div></div>"""
    rows = col.offer_lines(b)[:5 if tall else 3]
    items = "".join(f'<div style="display:grid;grid-template-columns:1fr auto;align-items:baseline;gap:20px;padding:16px 0;border-bottom:1.5px solid var(--line)">'
                    f'<div><div style="font:600 26px/1.15 var(--sans)">{a}</div><div style="margin-top:4px;font:400 21px/1.2 var(--sans);color:var(--muted)">{m}</div></div>'
                    f'<div class="h" style="font-size:46px;line-height:1">{r}</div></div>' for a, m, r in rows)
    title = f'Holiday pricing, <em>from {low()}.</em>' if low() else "The homes open now."
    return f"""<div class="sheet" style="width:{w}px;height:{h}px;padding:{'110px' if tall else '64px'} 80px">
  {logo(width='380px')}
  <div style="margin-top:{'56px' if tall else '36px'};display:grid;grid-template-columns:1.25fr 1fr;grid-template-rows:1fr 1fr;gap:12px;height:{'700px' if tall else '440px'}">
    <div class="ph" style="grid-row:span 2;background-image:url('{PHOTOS['living']}')"></div>
    <div class="ph" style="background-image:url('{PHOTOS['kitchen']}')"></div>
    <div class="ph" style="background-image:url('{PHOTOS['terrace']}')"></div></div>
  <div class="eb" style="margin-top:{'56px' if tall else '36px'};font-size:18px">Holiday savings · {col.DATES}</div>
  <div class="h" style="margin-top:20px;font-size:62px">{title}</div>
  <div style="margin-top:10px">{items}</div>
  <div style="margin-top:22px;font:500 22px/1.4 var(--sans)">Plus $500 off your first month and a $100 Visa gift card. <span style="color:var(--accent)">{b['url_text']}</span></div></div>"""


# ---------------------------------------------------------------- Employee Housing Partnership
def tatum(size=1.0, dark=False):
    P = pp.P
    c = "#fff" if dark else "var(--ink)"
    return (f'<div><div class="eb" style="font-size:{6.4 * size}pt">Your contact</div>'
            f'<div class="h" style="margin-top:{5 * size}pt;font-size:{20 * size}pt;color:{c}">{P["name"]}</div>'
            f'<div style="margin-top:{4 * size}pt;font:500 {8.6 * size}pt/1.5 var(--sans);color:{c}">{P["email"]}<br>{P["phone"]}</div>'
            f'<div style="font:400 {8 * size}pt/1.5 var(--sans);color:{"rgba(255,255,255,.7)" if dark else "var(--muted)"}">{pp.URL_TEXT["charlotte-square"]}</div></div>')


def gets(cols=2, size=1.0):
    items = "".join(f'<div class="hair" style="padding-top:{8 * size}pt"><div class="h" style="font-size:{15 * size}pt;line-height:1.08">{t}</div>'
                    f'<div class="p" style="margin-top:{3 * size}pt;font-size:{8.3 * size}pt;line-height:1.5">{d}</div></div>' for t, d in pp.GETS)
    return f'<div style="display:grid;grid-template-columns:repeat({cols},1fr);gap:{13 * size}pt {18 * size}pt">{items}</div>'


def tiers(size=1.0):
    box = lambda label, title, text, on: (
        f'<div class="{"band dark" if on else ""}" style="padding:{15 * size}pt;border-radius:var(--r);{"" if on else "border:.75pt solid var(--line-strong)"}">'
        f'<div class="eb" style="font-size:{6 * size}pt">{label}</div>'
        f'<div class="h" style="margin-top:{8 * size}pt;font-size:{21 * size}pt">{title}</div>'
        f'<div class="p" style="margin-top:{6 * size}pt;font-size:{8.4 * size}pt">{text}</div></div>')
    return (f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:{10 * size}pt">'
            + box("Partner · free", "Housing <em>partner</em>", "No cost to your company. Your employees get partner incentives, a dedicated contact and help finding a home at Charlotte Square.", False)
            + box("Optional · employer-sponsored", "Employer <em>sponsor</em>", "Everything in the partnership, plus your contribution toward an employee’s first month’s rent or security deposit. You decide whether, how much and for whom.", True)
            + "</div>")


def one_pager(b):
    front = f"""<div class="sheet" style="width:8.5in;height:11in;padding:.55in .6in .45in">
  <div style="display:flex;justify-content:space-between;align-items:center">{logo(width='2.1in')}<span class="badge">For employers</span></div>
  <div style="margin-top:.32in;display:grid;grid-template-columns:1fr 3.2in;gap:.38in;align-items:stretch">
    <div style="display:flex;flex-direction:column;justify-content:flex-end"><div class="eb">Employee Housing Partnership</div>
      <div class="h" style="margin-top:12pt;font-size:50pt">A home for <em>your team.</em></div>
      <p class="p" style="margin-top:14pt;font-size:10pt">Charlotte Square is a 72-home apartment community in Rochester’s East End, managed by Evolution24 Properties. We partner with local employers to make housing easier for their employees, especially people relocating to Rochester, starting new positions, or looking for a new place to call home.</p></div>
    <div class="ph" style="height:3.6in;background-image:url('{PHOTOS['leasing']}')"></div>
  </div>
  <div style="margin-top:.36in"><div class="eb" style="margin-bottom:10pt">What your employees get</div>{gets(2)}</div>
  <div style="margin-top:.32in"><div class="eb" style="margin-bottom:10pt">Two ways to partner</div>{tiers()}</div>
  <div class="hair" style="position:absolute;left:.6in;right:.6in;bottom:.42in;padding-top:.16in;display:grid;grid-template-columns:1fr .95in;gap:.3in;align-items:end">
    {tatum(.9)}{qr_block(pp.qr(b, 'one-pager'), 'Scan for details', '.95in', .9)}</div>
</div>"""
    steps = [("Talk with Tatum", "A short call about your team: who is hiring, who is relocating, and what would help."),
             ("Share it with your team", "We send an employee flyer and a link for your HR, onboarding and relocation materials."),
             ("We take it from there", "Your employees reach Tatum directly, and we help them find a home.")]
    step_html = "".join(f'<div class="hair" style="padding-top:9pt"><div class="h" style="font-size:24pt;font-style:italic;color:var(--accent)">0{i}</div>'
                        f'<div class="h" style="margin-top:6pt;font-size:15pt">{t}</div><div class="p" style="margin-top:3pt;font-size:8.3pt">{d}</div></div>'
                        for i, (t, d) in enumerate(steps, 1))
    amen = "".join(f'<div style="padding:3.5pt 0;border-bottom:.75pt solid var(--line)">{a}</div>' for a in col.CS_P["amenities"])
    back = f"""<div class="sheet" style="width:8.5in;height:11in;padding:.55in .6in .45in">
  <div style="display:grid;grid-template-columns:1.35fr 1fr 1fr;gap:6pt;height:2.7in">
    <div class="ph" style="background-image:url('{HERO}')"></div><div class="ph" style="background-image:url('{PHOTOS['living']}')"></div>
    <div class="ph" style="background-image:url('{PHOTOS['kitchen']}')"></div></div>
  <div style="margin-top:.36in"><div class="eb" style="margin-bottom:10pt">How it works</div>
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:18pt">{step_html}</div></div>
  <div style="margin-top:.36in;display:grid;grid-template-columns:1.2fr 1fr;gap:.4in">
    <div><div class="eb" style="margin-bottom:9pt">The building</div>
      <p class="p" style="font-size:9pt">{col.CS_P['desc']}</p>
      <div style="margin-top:8pt;display:grid;grid-template-columns:1fr 1fr;column-gap:14pt;font:500 8pt/1.35 var(--sans)">{amen}</div></div>
    <div><div class="eb" style="margin-bottom:9pt">Who it helps</div>
      <div style="font:400 9.4pt/1.5 var(--sans)">
        <p style="padding:5pt 0;border-bottom:.75pt solid var(--line)"><b style="font-weight:600">New hires</b> starting a new position</p>
        <p style="padding:5pt 0;border-bottom:.75pt solid var(--line)"><b style="font-weight:600">People relocating</b> to the Rochester area</p>
        <p style="padding:5pt 0;border-bottom:.75pt solid var(--line)"><b style="font-weight:600">Anyone on your team</b> looking for a new place to call home</p></div>
      <p class="p" style="margin-top:10pt;font-size:8.4pt">For your organization: one more resource for recruitment and retention, and a local contact your HR team can send people to.</p></div>
  </div>
  <div class="band dark" style="position:absolute;left:.6in;right:.6in;bottom:.45in;padding:.26in .3in;display:grid;grid-template-columns:1fr 1in;gap:.3in;align-items:center">
    <div><div class="h" style="font-size:24pt">Start a <em>partnership.</em></div><div style="margin-top:10pt">{tatum(.85, dark=True)}</div></div>
    <div class="qr" style="background:#fff;padding:4pt;border-radius:var(--r)">{pp.qr(b, 'one-pager-back')}</div></div>
</div>"""
    return front + back


def employee_flyer(b):
    P = pp.P
    return f"""<div class="sheet" style="width:8.5in;height:11in;padding:.55in .6in .45in">
  <div style="display:flex;justify-content:space-between;align-items:center">{logo(width='2.1in')}<span class="badge">For employees</span></div>
  <div style="margin-top:.32in;display:grid;grid-template-columns:3.1in 1fr;gap:.38in">
    <div class="ph" style="height:4.15in;background-image:url('{PHOTOS['living']}')"></div>
    <div style="display:flex;flex-direction:column;justify-content:flex-end"><div class="eb">An employee housing perk</div>
      <div class="h" style="margin-top:12pt;font-size:44pt">New job? New city? <em>New place.</em></div>
      <p class="h" style="margin-top:14pt;font-size:16pt;line-height:1.25;color:var(--muted)">Your employer is a housing partner of Charlotte Square, in Rochester’s East End. As an employee, you get:</p></div>
  </div>
  <div style="margin-top:.34in">{gets(2)}</div>
  <div class="band dark" style="margin-top:.34in;padding:.24in .3in;display:grid;grid-template-columns:1fr 1.15in;gap:.3in;align-items:center">
    <div><div class="h" style="font-size:22pt">Tell Tatum <em>where you work.</em></div>
      <p class="p" style="margin-top:6pt;font-size:9pt">She’ll share the partner incentives and help you find a home at Charlotte Square.</p>
      <div class="h" style="margin-top:10pt;font-size:20pt">{P['phone']}</div>
      <div style="font:500 8.6pt/1.4 var(--sans)">{P['email']}</div></div>
    <div><div class="qr" style="background:#fff;padding:4pt;border-radius:var(--r)">{pp.qr(b, 'employee-flyer', employees=True)}</div>
      <div style="margin-top:5pt;text-align:center;font:600 5.8pt/1.2 var(--sans);letter-spacing:.18em;text-transform:uppercase;color:var(--on-dark)">Scan to start</div></div></div>
  <div class="hair" style="position:absolute;left:.6in;right:.6in;bottom:.42in;padding-top:.12in;display:flex;justify-content:space-between;gap:.3in;align-items:center">
    <span style="font:500 8pt/1.3 var(--sans);color:var(--muted)">{pp.URL_TEXT['charlotte-square']}</span>
    <p style="font:400 6.2pt/1.4 var(--sans);color:var(--subtle);text-align:right">Partner incentives are for employees of partner companies, on new leases. Equal Housing Opportunity. <span class="eho" style="vertical-align:middle">{col.EHO}</span></p></div>
</div>"""


def postcard(b):
    front = f"""<div style="position:absolute;left:.32in;top:.32in;width:2.55in;bottom:.32in;display:flex;flex-direction:column;justify-content:space-between">
  {logo(width='1.75in')}
  <div><div class="eb" style="font-size:5.6pt">Employee Housing Partnership</div>
    <div class="h" style="margin-top:7pt;font-size:28pt">A home for <em>your team.</em></div></div></div>
<div class="ph" style="position:absolute;left:3.12in;right:.32in;top:.32in;bottom:.32in;background-image:url('{PHOTOS['terrace']}')"></div>"""
    back = f"""<div style="position:absolute;inset:.32in .36in;display:grid;grid-template-columns:1fr 1.1in;gap:.3in">
  <div><div class="eb" style="font-size:5.6pt">For Rochester employers</div>
    <div class="h" style="margin-top:6pt;font-size:16pt;line-height:1.1">A free housing partnership, <em>for your team.</em></div>
    <div class="p" style="margin-top:6pt;font-size:7.3pt">Your employees get partner incentives, help finding a home at Charlotte Square and one local contact, especially when they’re relocating or starting a new job. Optional: sponsor part of an employee’s first month’s rent or security deposit.</div>
    <div class="hair" style="margin-top:9pt;padding-top:7pt">{tatum(.72)}</div></div>
  <div style="display:flex;flex-direction:column;justify-content:space-between;align-items:flex-end">
    {logo('mark', width='.32in')}{qr_block(pp.qr(b, 'postcard'), 'Scan for details', '1.1in', .85)}</div>
</div>"""
    return col.bled(6, 4, front, "#fff") + col.bled(6, 4, back, "#fff")


def card(b):
    P = pp.P
    person = dict(name=P["name"], lines=[P["email"], P["phone"]])
    return business_card(b, person, qr_svg=pp.qr(b, "business-card"), qr_label="Employee housing")


def partner_stickers(b):
    face = lambda d, piece: round_face(d, "Employee<br>housing perk", "Scan to <em>find a home</em>", pp.qr(b, piece, employees=True), "Charlotte Square partners", 1.3)
    return col.bled(3, 3, face(3, "sticker-round"), "#fff"), sticker_sheet(lambda: face(2.5, "sticker-sheet"))


def partner_social(b, w, h):
    if w > h:
        return f"""<div class="sheet" style="width:{w}px;height:{h}px">
  <div style="position:absolute;left:64px;top:56px;bottom:56px;width:560px;display:flex;flex-direction:column;justify-content:space-between">
    {logo(width='330px')}
    <div><div class="eb" style="font-size:15px">Employee Housing Partnership</div>
      <div class="h" style="margin-top:14px;font-size:66px">A home for <em>your team.</em></div>
      <div class="p" style="margin-top:16px;font-size:20px">A free partnership for Rochester employers: incentives, a dedicated contact and relocation help for your employees.</div>
      <div class="hair" style="margin-top:20px;padding-top:14px;font:500 18px/1.3 var(--sans);color:var(--accent)">{pp.URL_TEXT['charlotte-square']}</div></div></div>
  <div class="ph" style="position:absolute;left:680px;right:56px;top:56px;bottom:56px;background-image:url('{PHOTOS['leasing']}')"></div></div>"""
    items = "".join(f'<div class="hair" style="padding:16px 0 4px"><div class="h" style="font-size:34px">{t}</div>'
                    f'<div class="p" style="margin-top:6px;font-size:19px;line-height:1.4">{d}</div></div>' for t, d in pp.GETS)
    return f"""<div class="sheet" style="width:{w}px;height:{h}px;padding:72px 80px">
  <div style="display:flex;justify-content:space-between;align-items:center">{logo(width='380px')}<span class="badge" style="font-size:15px">For employers</span></div>
  <div class="ph" style="margin-top:44px;height:420px;background-image:url('{PHOTOS['leasing']}')"></div>
  <div class="eb" style="margin-top:44px;font-size:18px">Employee Housing Partnership</div>
  <div class="h" style="margin-top:14px;font-size:76px">A home for <em>your team.</em></div>
  <div style="margin-top:22px;display:grid;grid-template-columns:1fr 1fr;column-gap:40px">{items}</div>
  <div style="position:absolute;left:80px;right:80px;bottom:64px;display:flex;justify-content:space-between;font:500 21px/1.3 var(--sans)">
    <span>Free to partner</span><span style="color:var(--accent)">{pp.URL_TEXT['charlotte-square']}</span></div></div>"""
