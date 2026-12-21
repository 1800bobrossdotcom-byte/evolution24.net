#!/usr/bin/env python3
"""Email signatures for the Evolution24 team: the team's existing signature design, exactly.

    python3 tools/signature/signature.py [out-dir]

The design is the one the team already uses (a picture, 430 x 129 as shown): the logo mark, a light
tan rule, the name in Instrument Serif, the title in tracked gold capitals, the email and phone in
Manrope with a small gold square between, and EVOLUTION24 PROPERTIES. Its sizes and positions were
measured from the original and match it to the pixel, so a new title or a new person looks the
same as everyone else's.

For each person in PEOPLE it writes
  assets/email/signature-<file>.png    the signature at twice its size, for sharp screens (an inbox
                                       loads it from evolution24.net: deploy before pasting)
  <out-dir>/<file>.png                 the same picture, to upload by hand if you prefer
  <out-dir>/<file>.html                open in a browser, select all, copy, paste into Gmail:
                                       Settings > See all settings > General > Signature
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "out"
ASSETS = ROOT / "assets" / "email"

PEOPLE = [
    dict(file="vicki", name="Vicki Barone", title="Director of Revenue Collections",
         email="vicki@evolution24.net", phone="585-481-6460"),
]

INK, TAN, RULE = "#151613", "#b88d5a", "#dcc3a3"
W, H = 430, 129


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


def card(p):
    """The signature as a page exactly W x H, every position as measured from the original."""
    mark = build.standalone_logo("mark", (TAN, INK)).replace('viewBox="310 0 380 290"', 'viewBox="318.7 7 363.3 271"')
    mark = mark.replace("<svg ", '<svg style="display:block;width:100%;height:auto" ', 1)
    return f"""<!doctype html><meta charset="utf-8"><style>
@font-face{{font-family:S;src:url({FONTS}/instrument-serif-latin.woff2)}}
@font-face{{font-family:M;font-weight:200 800;src:url({FONTS}/manrope-latin.woff2)}}
*{{margin:0;padding:0}} body{{width:{W}px;height:{H}px;background:#fff;position:relative;overflow:hidden}}
div{{position:absolute;white-space:nowrap;line-height:1}}
</style><body>
<div style="left:18px;top:32px;width:87.6px">{mark}</div>
<div style="left:125px;top:20px;width:1px;height:89px;background:{RULE}"></div>
<div style="left:145.6px;top:12px;font:400 30px S;color:{INK}">{p['name']}</div>
<div style="left:146px;top:54px;font:800 9.5px M;letter-spacing:2.35px;color:{TAN};text-transform:uppercase">{p['title']}</div>
<div style="left:146px;top:76px;font:600 12.9px M;color:{INK}">{p['email']}<span style="display:inline-block;width:5px;height:5px;background:{TAN};margin:0 10px;vertical-align:middle;position:relative;top:-1px"></span>{p['phone']}</div>
<div style="left:146px;top:99px;font:800 10px M;letter-spacing:2.45px;color:{TAN}">EVOLUTION<span style="color:{INK}">24</span> PROPERTIES</div>
</body>"""


def paste_html(p):
    return (f'<!doctype html><meta charset="utf-8"><title>{p["name"]}: email signature</title><body style="margin:24px">'
            f'<a href="{build.SITE}/"><img src="{build.SITE}/assets/email/signature-{p["file"]}.png" width="{W}" height="{H}" '
            f'alt="{p["name"]}, {p["title"]}, Evolution24 Properties. {p["email"]} · {p["phone"]}" style="display:block;width:{W}px;height:{H}px;border:0"></a>'
            f'</body>')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    jobs = []
    for p in PEOPLE:
        html = OUT / f"{p['file']}-card.html"
        html.write_text(card(p))
        jobs.append(dict(html=str(html), png=str(ASSETS / f"signature-{p['file']}.png")))
    script = r"""
const pw = require('playwright'); const jobs = JSON.parse(process.argv[1]);
(async () => { const b = await pw.chromium.launch();
  for (const j of jobs) { const p = await b.newPage({ viewport: { width: %d, height: %d }, deviceScaleFactor: 2 });
    await p.goto('file://' + j.html); await p.evaluate(() => document.fonts.ready); await p.screenshot({ path: j.png }); await p.close(); }
  await b.close(); })().catch((e) => { console.error(e); process.exit(1); });""" % (W, H)
    subprocess.run(["node", "-e", script, json.dumps(jobs)], check=True)
    for p in PEOPLE:
        (OUT / f"{p['file']}-card.html").unlink()
        (OUT / f"{p['file']}.png").write_bytes((ASSETS / f"signature-{p['file']}.png").read_bytes())
        (OUT / f"{p['file']}.html").write_text(paste_html(p))
    print(f"wrote {OUT} and {ASSETS}")


if __name__ == "__main__":
    main()
