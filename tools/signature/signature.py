#!/usr/bin/env python3
"""Email signatures for the Evolution24 team, in the brand's look.

    python3 tools/signature/signature.py [out-dir]

Default out-dir: tools/signature/out (not kept in git). For each person in PEOPLE it writes
  <name>.html   open it in a browser, select all (Ctrl+A / Cmd+A), copy, and paste into
                Gmail: Settings > See all settings > General > Signature.
  <name>.png    the same signature as one picture, for an email program that takes only an image.
and the logo mark the signatures show, assets/email/signature-mark.png (an inbox loads it
from evolution24.net, so the website must have it before the signature is pasted).

The text is real text (so the email and phone can be tapped, and nothing is lost when an
inbox blocks pictures): Georgia for the name, Arial for the rest, which every inbox has.
To change a title or add someone, edit PEOPLE and run it again.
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
ASSETS = ROOT / "assets" / "email"

PEOPLE = [
    dict(file="vicki", name="Vicki Barone", title="Director of Revenue Collections",
         email="vicki@evolution24.net", phone="585-481-6460"),
]

INK, TAN, TAN_DARK, MUTED, RULE = "#151613", "#b88d5a", "#8a6232", "#5c5d55", "#d9d4c8"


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
MARK_URL = f"{build.SITE}/assets/email/signature-mark.png"


def signature(p, mark=MARK_URL):
    tel = "+1" + "".join(c for c in p["phone"] if c.isdigit())
    return f"""<table cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;font-family:Arial,Helvetica,sans-serif">
 <tr>
  <td style="padding:0 18px 0 0;vertical-align:middle"><a href="{build.SITE}/" style="text-decoration:none"><img src="{mark}" width="96" height="73" alt="Evolution24 Properties" style="display:block;width:96px;height:73px;border:0"></a></td>
  <td style="padding:0 0 0 18px;border-left:1px solid {RULE};vertical-align:middle">
   <div style="font:normal 22px/1.15 Georgia,'Times New Roman',serif;color:{INK}">{p['name']}</div>
   <div style="padding-top:6px;font:bold 10px/1.3 Arial,Helvetica,sans-serif;letter-spacing:2px;text-transform:uppercase;color:{TAN_DARK}">{p['title']}</div>
   <div style="padding-top:9px;font:13px/1.4 Arial,Helvetica,sans-serif;color:{INK}"><a href="mailto:{p['email']}" style="color:{INK};text-decoration:none">{p['email']}</a>&nbsp;&nbsp;<span style="color:{TAN}">&#9632;</span>&nbsp;&nbsp;<a href="tel:{tel}" style="color:{INK};text-decoration:none">{p['phone']}</a></div>
   <div style="padding-top:6px;font:bold 10px/1.3 Arial,Helvetica,sans-serif;letter-spacing:2px;text-transform:uppercase"><a href="{build.SITE}/" style="text-decoration:none;color:{TAN}">Evolution<span style="color:{INK}">24</span> Properties</a></div>
  </td>
 </tr>
</table>"""


def draw(jobs):
    script = r"""
const pw = require('playwright'); const jobs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
(async () => { const b = await pw.chromium.launch();
  for (const j of jobs) {
    const p = await b.newPage({ deviceScaleFactor: j.scale, viewport: { width: 900, height: 400 } });
    await p.goto('file://' + j.html, { waitUntil: 'load' });
    await (await p.$(j.sel)).screenshot({ path: j.png, omitBackground: Boolean(j.transparent) });
    await p.close(); }
  await b.close(); })().catch((e) => { console.error(e); process.exit(1); });"""
    f = OUT / "jobs.json"
    f.write_text(json.dumps(jobs))
    subprocess.run(["node", "-e", script, str(f)], check=True)
    f.unlink()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    # the mark, tan bars and ink, at twice its shown size for sharp screens
    mark = build.standalone_logo("mark", ("#b88d5a", INK)).replace("<svg ", '<svg style="display:block;width:96px;height:73px" ', 1)
    (OUT / "mark.html").write_text(f'<!doctype html><body style="margin:0;background:transparent"><div id="m" style="display:inline-block">{mark}</div>')
    jobs = [dict(html=str(OUT / "mark.html"), png=str(ASSETS / "signature-mark.png"), sel="#m", scale=2, transparent=True)]
    draw(jobs)
    jobs = []
    for p in PEOPLE:
        (OUT / f"{p['file']}.html").write_text(
            f'<!doctype html><meta charset="utf-8"><title>{p["name"]}: email signature</title>'
            f'<body style="margin:24px;background:#fff">{signature(p)}</body>')
        (OUT / f"{p['file']}-preview.html").write_text(
            f'<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff"><div id="s" style="display:inline-block;padding:16px">'
            f'{signature(p, (ASSETS / "signature-mark.png").as_uri())}</div>')
        jobs.append(dict(html=str(OUT / f"{p['file']}-preview.html"), png=str(OUT / f"{p['file']}.png"), sel="#s", scale=2))
    draw(jobs)
    for p in PEOPLE:
        (OUT / f"{p['file']}-preview.html").unlink()
    (OUT / "mark.html").unlink()
    print(f"wrote {OUT} and {ASSETS / 'signature-mark.png'}")


if __name__ == "__main__":
    main()
