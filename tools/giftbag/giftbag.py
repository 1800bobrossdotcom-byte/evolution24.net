#!/usr/bin/env python3
"""Welcome stickers for new residents' gift bags, in the brand's look.

    python3 tools/giftbag/giftbag.py [out-dir]

Default out-dir: tools/giftbag/out (not kept in git). Writes
  sheets/<design>-sheet.pdf     twelve 2.5 in rounds on a US Letter sheet, to print at home or in
                                the office on 2.5 in round label sheets (3 across, 4 down), or on
                                plain sticker paper and cut out (a light grey line shows the cut)
  sheets/mixed-sheet.pdf        four of each design on one sheet
  singles/<design>-2.5in.pdf    one sticker with 1/8 in bleed, for a sticker printer
                                (Sticker Mule, Vistaprint...): upload as a 2.5 in circle
  singles/bag-label-3.5x2in.pdf a rectangular label for the front or the fold of a bag
  previews/*.png                how they look
Designs: welcome (dark, words around the edge), home (cream, "Welcome home"), sweet (tan,
"Home sweet home") and the rectangular bag label.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "out"
BLEED = .125
D = 2.5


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
FONTS = (ROOT / "assets/fonts").as_uri()
INK, PAPER, TAN, TAN_LT, CREAM, ACCENT = "#151613", "#f4f1ea", "#b88d5a", "#debb92", "#e5e6d3", "#8a6232"

CSS = f"""
@font-face {{ font-family: S; src: url('{FONTS}/instrument-serif-latin.woff2'); }}
@font-face {{ font-family: S; font-style: italic; src: url('{FONTS}/instrument-serif-italic-latin.woff2'); }}
@font-face {{ font-family: M; font-weight: 200 800; src: url('{FONTS}/manrope-latin.woff2'); }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
.sheet {{ position: relative; overflow: hidden; break-after: page; }}
.c {{ position: absolute; inset: 0; border-radius: 50%; overflow: hidden; }}
.mk svg, .lk svg {{ display: block; width: 100%; height: auto; }}
em {{ font-style: italic; }}
"""


def mark(colors):
    return build.standalone_logo("mark", colors)


def lockup(colors):
    return build.standalone_lockup(colors)


def ring(text, color, size=12.5, r=103, length=640):
    return f"""<svg viewBox="0 0 250 250" style="position:absolute;inset:0;width:100%;height:100%" aria-hidden="true">
    <defs><path id="r{color[1:]}" d="M125 125m-{r} 0a{r} {r} 0 1 1 {2 * r} 0a{r} {r} 0 1 1 -{2 * r} 0"/></defs>
    <text style="font:800 {size}px M;letter-spacing:.24em;text-transform:uppercase;fill:{color}">
      <textPath href="#r{color[1:]}" textLength="{length}" lengthAdjust="spacing">{text}</textPath></text></svg>"""


def welcome():
    """Dark: the mark in the middle, WELCOME HOME around the edge."""
    return f"""<div class="c" style="background:{INK}">
  {ring("Welcome home · Evolution24 Properties · ", TAN_LT)}
  <div style="position:absolute;inset:.33in;border-radius:50%;border:1pt solid rgba(222,187,146,.4)"></div>
  <div class="mk" style="position:absolute;left:.66in;top:.66in;width:1.18in">{mark((TAN_LT, CREAM))}</div>
</div>"""


def home():
    """Cream: the mark, then "Welcome home" in the serif, then the name."""
    return f"""<div class="c" style="background:{PAPER};border:3pt solid {TAN}">
  <div class="mk" style="position:absolute;left:.82in;top:.34in;width:.86in">{mark((TAN, INK))}</div>
  <div style="position:absolute;left:0;right:0;top:1.08in;text-align:center;font:400 30pt/.95 S;color:{INK}">Welcome<br><em style="color:{ACCENT}">home.</em></div>
  <div style="position:absolute;left:0;right:0;top:1.98in;text-align:center;font:800 6.2pt/1 M;letter-spacing:.24em;color:{ACCENT}">EVOLUTION<span style="color:{INK}">24</span> PROPERTIES</div>
</div>"""


def sweet():
    """Tan: Home sweet home, with the mark in ink."""
    return f"""<div class="c" style="background:{TAN_LT}">
  {ring("Evolution24 · New keys, new home · ", INK, 11, 106, 655)}
  <div style="position:absolute;left:0;right:0;top:.5in;text-align:center;font:400 27pt/.92 S;color:{INK}">Home<br><em>sweet</em><br>home</div>
  <div class="mk" style="position:absolute;left:1.0in;top:1.66in;width:.5in">{mark((INK, INK))}</div>
</div>"""


def label():
    """3.5 x 2 in: for the front of a bag or folded over its top."""
    return f"""<div style="position:absolute;inset:0;background:{INK};border-radius:.12in;overflow:hidden">
  <div style="position:absolute;inset:.09in;border:1pt solid rgba(222,187,146,.45);border-radius:.08in"></div>
  <div class="lk" style="position:absolute;left:.3in;top:.3in;width:1.55in">{lockup((TAN_LT, CREAM))}</div>
  <div style="position:absolute;left:.3in;right:.3in;top:.82in;font:400 24pt/.95 S;color:#fff">Welcome <em style="color:{TAN_LT}">home.</em></div>
  <div style="position:absolute;left:.3in;right:.3in;top:1.42in;font:600 7.6pt/1.35 M;color:#cfccbf">A little something for your first night.<br>We're glad you're here.</div>
</div>"""


DESIGNS = {"welcome": welcome, "home": home, "sweet": sweet}


def page(body, w, h):
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}@page {{ size: {w}in {h}in; margin: 0; }}</style></head>'
            f'<body>{body}</body></html>')


def single(inner, w, h, bg, round_=True):
    clip = "border-radius:50%;" if round_ else ""
    return (f'<div class="sheet" style="width:{w + 2 * BLEED}in;height:{h + 2 * BLEED}in;background:{bg}">'
            f'<div style="position:absolute;left:{BLEED}in;top:{BLEED}in;width:{w}in;height:{h}in;{clip}">{inner}</div></div>')


def sheet(cells):
    cut = '<div style="position:absolute;inset:-1pt;border-radius:50%;border:.4pt solid #bbb"></div>'
    body = "".join(f'<div style="position:relative;width:{D}in;height:{D}in">{c}{cut}</div>' for c in cells)
    return (f'<div class="sheet" style="width:8.5in;height:11in;background:#fff;display:grid;place-content:center">'
            f'<div style="display:grid;grid-template-columns:repeat(3,auto);gap:.12in .25in">{body}</div></div>')


def draw(jobs):
    script = r"""
const pw = require('playwright'); const jobs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
(async () => { const b = await pw.chromium.launch();
  for (const j of jobs) {
    const p = await b.newPage({ deviceScaleFactor: j.scale, viewport: { width: Math.ceil(j.w * 96), height: Math.ceil(j.h * 96) } });
    await p.goto('file://' + j.html, { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready);
    await p.pdf({ path: j.pdf, width: j.w + 'in', height: j.h + 'in', printBackground: true, preferCSSPageSize: true });
    await (await p.$('.sheet')).screenshot({ path: j.png });
    await p.close(); }
  await b.close(); })().catch((e) => { console.error(e); process.exit(1); });"""
    f = OUT / "work" / "jobs.json"
    f.write_text(json.dumps(jobs))
    subprocess.run(["node", "-e", script, str(f)], check=True)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    for d in ("work", "sheets", "singles", "previews"):
        (OUT / d).mkdir(parents=True)
    work, jobs = OUT / "work", []

    def add(name, html, w, h, folder, scale=3):
        (work / f"{name}.html").write_text(page(html, w, h))
        jobs.append(dict(html=str(work / f"{name}.html"), pdf=str(OUT / folder / f"{name}.pdf"),
                         png=str(OUT / "previews" / f"{name}.png"), w=w, h=h, scale=scale))

    bgs = {"welcome": INK, "home": PAPER, "sweet": TAN_LT}
    for k, fn in DESIGNS.items():
        add(f"{k}-2.5in", single(fn(), D, D, bgs[k]), D + 2 * BLEED, D + 2 * BLEED, "singles")
        add(f"{k}-sheet", sheet([fn() for _ in range(12)]), 8.5, 11, "sheets", 2)
    add("mixed-sheet", sheet([fn() for fn in DESIGNS.values() for _ in range(4)]), 8.5, 11, "sheets", 2)
    add("bag-label-3.5x2in", single(label(), 3.5, 2, INK, round_=False), 3.5 + 2 * BLEED, 2 + 2 * BLEED, "singles")
    draw(jobs)
    shutil.rmtree(work)
    shutil.make_archive(str(OUT.parent / "Evolution24 Gift Bag Stickers"), "zip", OUT, ".")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
