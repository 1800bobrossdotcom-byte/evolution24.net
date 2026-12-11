#!/usr/bin/env python3
"""A carousel ad for one open home: square cards (1080 x 1080, what Facebook and Instagram
carousel ads ask for) from the home's own photos, then the building's, then an end card.

    python3 tools/ads/carousel.py biltmore 20 [out-dir]

Default out-dir: tools/ads/out/<slug>-<unit>-carousel. Writes card-1.jpg ... card-N.jpg,
contact-sheet.jpg (every card on one sheet) and copy.md (the primary text, each card's
headline, description and alt text, and the link).

The home's rent, size and bedrooms come from data/properties.json, the list the website's
"Available now" shows, so run it again after a rent changes. What each photo shows, and so
what its card says, is written in CARDS below, one entry per home. Like ads.py, nothing says
or implies who the home is for, and the end card carries the Equal Housing Opportunity mark
and the date its rent was listed.
"""
import datetime as dt
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    saved = sys.argv[:]
    sys.argv[1:] = []                    # the Instagram kit reads its own out-dir from argv
    try:
        spec.loader.exec_module(module)
    finally:
        sys.argv[:] = saved
    return module


build = load("build", ROOT / "scripts/build.py")
kit = load("kit", ROOT / "tools/instagram/make.py")
PROPS = {p["slug"]: p for p in build.PROPS}
SIZE = 1080

# Per home: its photos in order, each with (file, focus x, focus y, headline, caption).
# The first card is the cover; the files are under assets/img/<slug>/ (the site's unit photos)
# or source/photos/<slug>/ (the building's).
CARDS = {
    ("biltmore", "20"): dict(
        pitch="a bright one-bedroom with hardwood floors, a white-tiled kitchen and windows on two sides",
        cards=[
            ("assets/img/biltmore/biltmore-u-20-cd94320b.jpg", .5, .55,
             "Hardwood, brass and big windows", "The living room"),
            ("assets/img/biltmore/biltmore-u-20-a3e5438e.jpg", .5, .5,
             "Light from two windows", "Living room, looking through to the bedroom"),
            ("assets/img/biltmore/biltmore-u-20-768e49e4.jpg", .5, .5,
             "Windows on two sides", "The bedroom"),
            ("assets/img/biltmore/biltmore-u-20-02dde795.jpg", .5, .5,
             "Shaker cabinets, subway tile", "The kitchen, with stainless appliances"),
            ("assets/img/biltmore/biltmore-u-20-7a4e09f5.jpg", .5, .5,
             "A tiled walk-in shower", "The bathroom"),
            ("assets/img/biltmore/biltmore-u-20-534df58a.jpg", .5, .45,
             "Tree-top views", "From the living room windows"),
            ("source/photos/biltmore/01-lobby.png", .5, .5,
             "A restored mosaic lobby", "Mosaic tile, crystal and black lacquer"),
        ]),
}

CSS = """
:root{--ink:#151613;--paper:#f4f1ea;--tan:#debb92;--cream:#eeeadf;--accent:#8a6232;--muted:#5c5d55}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--ink)}
.card{position:relative;width:1080px;height:1080px;overflow:hidden;color:var(--cream);font-family:Manrope;background:var(--ink)}
.photo{position:absolute;left:0;top:0;width:1080px;height:840px;object-fit:cover;display:block}
.shade{position:absolute;left:0;top:0;width:1080px;height:840px;
  background:linear-gradient(180deg,rgba(21,22,19,.6),rgba(21,22,19,0) 240px),linear-gradient(0deg,rgba(21,22,19,.35),rgba(21,22,19,0) 140px)}
.band{position:absolute;left:0;right:0;top:840px;bottom:0;background:var(--ink);padding:40px 60px 0}
.kicker{font:800 20px/1 Manrope;letter-spacing:.28em;text-transform:uppercase;color:var(--tan)}
.head{font:400 64px/1.02 'Instrument Serif';margin-top:16px;color:var(--cream)}
.count{position:absolute;right:60px;top:40px;font:800 20px/1 Manrope;letter-spacing:.2em;color:var(--tan);opacity:.8}
.next{position:absolute;right:60px;bottom:52px;font:700 18px/1 Manrope;letter-spacing:.2em;text-transform:uppercase;color:var(--cream);opacity:.55}
.lockup{position:absolute;left:56px;top:48px;width:330px;filter:drop-shadow(0 1px 10px rgba(21,22,19,.5))}
.mark{position:absolute;left:56px;top:48px;width:64px;filter:drop-shadow(0 1px 10px rgba(21,22,19,.5))}
.stamp{position:absolute;right:52px;top:44px;width:230px;height:230px;transform:rotate(-10deg)}
.stamp .disc{fill:var(--tan)} .stamp .rule{fill:none;stroke:var(--ink);stroke-width:2;opacity:.35}
.stamp .ringt{font:800 25px Manrope;letter-spacing:.2em;text-transform:uppercase;fill:var(--ink)}
.stamp .num{font:400 86px 'Instrument Serif';text-anchor:middle;fill:var(--ink)}
.stamp .sub{font:800 18px Manrope;letter-spacing:.28em;text-transform:uppercase;text-anchor:middle;fill:var(--ink)}
.cover .band{padding-top:36px}
.cover .head{font-size:76px}
.facts{display:flex;justify-content:space-between;align-items:baseline;margin-top:14px}
.facts p{font:600 26px/1 Manrope;color:var(--cream);opacity:.9}
.price{font:400 58px/1 'Instrument Serif';color:var(--tan)}
.price small{font:600 22px Manrope;color:var(--cream);opacity:.7;margin-left:4px}
.end{background:var(--paper);color:var(--ink);display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:0 90px}
.end .endmark{width:120px;margin-bottom:44px}
.end .kicker{color:var(--accent)}
.end .big{font:400 96px/1 'Instrument Serif';margin-top:22px}
.end .phone{font:400 84px/1 'Instrument Serif';margin-top:34px;color:var(--accent)}
.end .url{font:700 26px/1 Manrope;letter-spacing:.06em;margin-top:30px;color:var(--ink)}
.end .rule{width:120px;height:2px;background:var(--tan);margin:44px 0 36px}
.end .facts2{font:600 24px/1.4 Manrope;color:var(--muted)}
.end .legal{position:absolute;left:60px;right:60px;bottom:44px;display:flex;justify-content:space-between;align-items:center;font:600 17px/1 Manrope;color:var(--muted)}
.end .legal span{display:flex;align-items:center;gap:10px}
.end .legal svg{width:26px;height:26px}
"""


def stamp(num, sub, ring="Now renting"):
    ring = " · ".join([ring] * max(1, 48 // (len(ring) + 3))) + " · "
    return ('<svg class="stamp" viewBox="0 0 300 300" aria-hidden="true">'
            '<defs><path id="ring" d="M150 150m-112 0a112 112 0 1 1 224 0a112 112 0 1 1-224 0"/></defs>'
            '<circle cx="150" cy="150" r="148" class="disc"/><circle cx="150" cy="150" r="84" class="rule"/>'
            f'<text class="ringt"><textPath href="#ring" textLength="700" lengthAdjust="spacing">{ring}</textPath></text>'
            f'<text x="150" y="168" class="num">{build.esc(num)}</text>'
            f'<text x="150" y="204" class="sub">{build.esc(sub)}</text></svg>')


def page(body):
    return f'<!doctype html><meta charset="utf-8"><style>{kit.fonts()}{CSS}</style>{body}'


def prep(src, focus, name, work):
    im = ImageOps.exif_transpose(Image.open(ROOT / src)).convert("RGB")
    im = kit.grade(ImageOps.fit(im, (SIZE, 840), Image.LANCZOS, centering=focus))
    im.save(work / name, quality=94, subsampling=0)
    return (work / name).as_uri()


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    slug, unit = sys.argv[1], sys.argv[2]
    if (slug, unit) not in CARDS:
        sys.exit(f"No cards written for {slug} {unit}: add them to CARDS in {Path(__file__).name}")
    p = PROPS[slug]
    home = next((u for u in p.get("units", []) if str(u["unit"]) == unit), None)
    if not home:
        sys.exit(f"{p['name']} {unit} is not in the open homes list; is it still for rent?")
    spec = CARDS[(slug, unit)]
    out = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else HERE / "out" / f"{slug}-{unit}-carousel"
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)

    beds = "Studio" if home["beds"] == 0 else f"{home['beds']} bed"
    facts = f"{beds} · {home['baths']} bath · {home['sqft']:,} sq ft"
    rent = build.money(home["rent"])
    area = p.get("area", p["city"]).split(",")[0]
    url = f"{build.SITE}{build.prop_url(p)}"
    link = (f"{url}?utm_source=facebook&utm_medium=paid_social"
            f"&utm_campaign=now-renting-{slug}-{unit}&utm_content=carousel")
    short = url.replace("https://", "").replace("www.", "").rstrip("/")
    phone = p.get("phone") or build.leasing_phone(p)
    listed = dt.date.today().strftime("%B %-d, %Y")
    n = len(spec["cards"]) + 1
    lockup = build.standalone_lockup().replace("<svg ", '<svg class="lockup" ', 1)
    mark = build.standalone_logo("mark").replace("<svg ", '<svg class="mark" ', 1)

    jobs, copy = [], []
    for i, (src, fx, fy, head, cap) in enumerate(spec["cards"], 1):
        photo = prep(src, (fx, fy), f"photo-{i}.jpg", work)
        if i == 1:
            body = f'''<div class="card cover"><img class="photo" src="{photo}" alt=""><div class="shade"></div>
  {lockup}{stamp(unit, "Unit")}
  <div class="band"><p class="kicker">{build.esc(p["name"])} · {build.esc(area)}</p>
    <div class="facts"><h1 class="head" style="margin:0">{build.esc(p["street"])}</h1><p class="price">{rent}<small>/mo</small></p></div>
    <div class="facts"><p>{build.esc(facts)}</p><p style="opacity:.55;font-size:18px;letter-spacing:.2em">SWIPE →</p></div></div></div>'''
            headline, desc = f"{p['name']} · Unit {unit}", f"{facts} · {rent}/mo"
        else:
            body = f'''<div class="card"><img class="photo" src="{photo}" alt=""><div class="shade"></div>{mark}
  <div class="band"><p class="kicker">{build.esc(cap)}</p><h1 class="head">{build.esc(head)}</h1>
    <p class="count">{i:02d} / {n:02d}</p></div></div>'''
            headline, desc = head, f"{p['name']} · {rent}/mo"
        (work / f"card-{i}.html").write_text(page(body))
        jobs.append(dict(html=str(work / f"card-{i}.html"), png=str(work / f"card-{i}.png"), width=SIZE, height=SIZE))
        copy.append((i, headline, desc, f"{cap}: {head.lower() if i > 1 else facts}. {p['name']} unit {unit}, {p['street']}, {p['city']}."))

    endmark = build.standalone_logo("mark", kit.ON_LIGHT).replace("<svg ", '<svg class="endmark" ', 1)
    body = f'''<div class="card end">{endmark}
  <p class="kicker">{build.esc(p["name"])} · Unit {build.esc(unit)}</p>
  <p class="big">Tours by appointment</p>
  <p class="phone">{build.esc(phone)}</p>
  <p class="url">{build.esc(short)}</p>
  <div class="rule"></div>
  <p class="facts2">{build.esc(facts)} · {rent}/mo<br>{build.esc(p["street"])}, {build.esc(p["city"])}</p>
  <div class="legal"><span>{build.EHO} Equal Housing Opportunity</span><span>Rent as listed {listed}</span></div></div>'''
    (work / f"card-{n}.html").write_text(page(body))
    jobs.append(dict(html=str(work / f"card-{n}.html"), png=str(work / f"card-{n}.png"), width=SIZE, height=SIZE))
    copy.append((n, "Book a tour", f"Call {phone}", f"Evolution24 Properties logo. {p['name']} unit {unit}, tours by appointment, {phone}."))

    (work / "jobs.json").write_text(json.dumps(jobs))
    subprocess.run(["node", str(ROOT / "tools/instagram/render.cjs"), str(work / "jobs.json")], check=True)

    cards = []
    for i in range(1, n + 1):
        im = Image.open(work / f"card-{i}.png").convert("RGB")
        im.save(out / f"card-{i}.jpg", quality=92, subsampling=0)
        cards.append(im)
    cols, t, g = 4, 360, 16
    rows = -(-n // cols)
    sheet = Image.new("RGB", (cols * t + (cols + 1) * g, rows * t + (rows + 1) * g), "#151613")
    for k, im in enumerate(cards):
        sheet.paste(im.resize((t, t), Image.LANCZOS), (g + (k % cols) * (t + g), g + (k // cols) * (t + g)))
    sheet.save(out / "contact-sheet.jpg", quality=90)

    primary = (f"Now renting at {p['name']}, {p['street']}: {spec['pitch']}. "
               f"Unit {unit} is {facts.replace(' · ', ', ')}, at {rent} a month. "
               f"Call {phone} to book a tour.")
    lines = [f"# {p['name']} unit {unit}: carousel ad", "",
             f"Rent as listed {listed}. Cards are 1080 x 1080 JPGs, in order.", "",
             "**Special ad category:** Housing (Facebook requires it for rentals).", "",
             f"**Primary text:**\n\n{primary}", "",
             f"**Link (every card):** {link}", "", "**Button:** Learn more", "",
             "| Card | Headline | Description | Alt text |", "|---|---|---|---|"]
    lines += [f"| {i} | {h} | {d} | {a} |" for i, h, d, a in copy]
    lines += ["", "Equal Housing Opportunity."]
    (out / "copy.md").write_text("\n".join(lines) + "\n")
    print(f"{n} cards in {out}")


if __name__ == "__main__":
    main()
