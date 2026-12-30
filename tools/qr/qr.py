"""Printed QR codes for Evolution24: one per kind of print, each pointing at a short address
on evolution24.net (QR_LINKS in scripts/build.py) that redirects to the available homes with
campaign tags. The dashboard's Campaigns panel then counts visits and enquiries for each.

    python3.13 tools/qr/qr.py <outdir>

Writes, per code: SVG, PDF and EPS (vector, for the printer) and a 2400 px PNG, in brand ink
on a transparent background, with the four-module quiet zone scanners need.
"""
import sys
from pathlib import Path

import segno

INK = "#151613"
CODES = {
    "business-card": "https://evolution24.net/qr/card/",
    "flyer": "https://evolution24.net/qr/flyer/",
    "other-print": "https://evolution24.net/qr/print/",
}

out = Path(sys.argv[1] if len(sys.argv) > 1 else "qr-out")
out.mkdir(parents=True, exist_ok=True)
for name, url in CODES.items():
    qr = segno.make(url, error="h", micro=False)
    base = out / f"evolution24-qr-{name}"
    qr.save(f"{base}.svg", dark=INK, light=None, border=4, scale=10)
    qr.save(f"{base}.pdf", dark=INK, light=None, border=4, scale=10)
    qr.save(f"{base}.eps", dark=INK, light=None, border=4, scale=10)
    modules = qr.symbol_size(border=4)[0]
    qr.save(f"{base}.png", dark=INK, light=None, border=4, scale=max(1, 2400 // modules))
    print(name, url, f"version {qr.version}, {modules} modules")
