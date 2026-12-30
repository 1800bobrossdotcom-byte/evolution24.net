#!/usr/bin/env python3
"""Build evolution24.net: every page, the crawl files and the security headers.

    python3 scripts/photos.py   # when photos change
    python3 scripts/build.py    # always; writes the site into the repo root

Facts live in data/properties.json; photo sizes and alt text in data/photos.json
(written by photos.py from source/photos/manifest.json). Edit those, or the
constants below, never the generated HTML.
"""
import datetime as dt
import base64
import hashlib
import html
import json
import re
import shutil
import urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- constants
SITE = "https://evolution24.net"          # the old site's canonical host; keep it
NAME = "Evolution24 Properties"
PHONE = "585-759-7117"
PHONE_TEL = "+15857597117"
EMAILS = ("vicki@evolution24.net", "tesa@evolution24.net")   # the leasing team, as the site shows it
EMAIL = EMAILS[0]                          # where one address must stand for both: structured data
MAILTO = "mailto:" + ",".join(EMAILS)      # one tap writes to both
# IndexNow (Bing, and the assistants that search with it): the key is public by design; it
# only proves the pings in scripts/indexnow.py come from this site. Served at /<key>.txt.
INDEXNOW_KEY = "09eb2f4f51d43e29a627de21d0fdfacf"
INSTAGRAM = "evolution24properties"
INSTAGRAM_URL = f"https://www.instagram.com/{INSTAGRAM}/"
FACEBOOK_URL = "https://www.facebook.com/profile.php?id=61596920452144"   # the Evolution24 Properties Page


def social_links(cls, labels=False):
    """Instagram and Facebook, as icons (with their names where labels is set)."""
    out = []
    for name, url, label in (("instagram", INSTAGRAM_URL, "Instagram"), ("facebook", FACEBOOK_URL, "Facebook")):
        text = f"<span>{label}</span>" if labels else ""
        out.append(f'<a href="{url}" rel="noopener" target="_blank" aria-label="{NAME} on {label}">{icon(name)}{text}</a>')
    return f'<span class="{cls}">{"".join(out)}</span>'


def emails_html(sep=" or "):
    return sep.join(f'<a href="mailto:{e}">{e}</a>' for e in EMAILS)
OFFICE = {"street": "176 N Water Street", "city": "Rochester", "region": "NY", "zip": "14604"}
OFFICE_GEO = (43.15981, -77.61129)        # from OpenStreetMap, matched to the house number
PORTAL = "https://evolution.twa.rentmanager.com/"
# The Properties map's streets: OpenStreetMap's own tile servers, free for a site of this
# size (operations.osmfoundation.org/policies/tiles: credit them, keep the Referer, no bulk
# downloads). The one thing the site loads from anyone else, and only once the map is about
# to come on screen. Another provider is this line and its attribution in main.js.
MAP_TILES = "https://tile.openstreetmap.org"
FOUNDED = 2024
BUILD_DATE = dt.date.today().isoformat()
PET_DEPOSIT, PET_FEE = 300, 45

DATA = json.loads((ROOT / "data" / "properties.json").read_text())
PHOTOS = json.loads((ROOT / "data" / "photos.json").read_text())
# Each unit's photos, and more of each building's, from the leasing team's Google Drive
# (scripts/unit_photos.py; where the folder is and how it is read: data/drive.json).
UNIT_PHOTOS_FILE = ROOT / "data" / "unit-photos.json"
UNIT_PHOTOS = {k: v for k, v in json.loads(UNIT_PHOTOS_FILE.read_text()).items() if not k.startswith("_")} if UNIT_PHOTOS_FILE.exists() else {}
DRIVE_LINES = set(json.loads((ROOT / "data" / "drive.json").read_text()).get("lines", []))
PROPS = DATA["properties"]
REGIONS = DATA["regions"]
UNITS_AS_OF = DATA["units_as_of"]
BY_SLUG = {p["slug"]: p for p in PROPS}

# The leasing special, from data/deals.json (the Facebook ads read it too): half off the first
# month on leases signed by a date, and a special rent on named homes. A special rent is the rent
# the site shows for that home, whatever Rent Manager says, so the site and the ads agree.
# Charlotte Square's own site shows its own. Both end with that date, Rochester's: the build
# after it (the Rent Manager job rebuilds every morning) shows neither, and main.js takes
# the popup down at midnight on a page built before.
DEALS = json.loads((ROOT / "data" / "deals.json").read_text())
HALF_OFF_UNTIL = dt.date.fromisoformat(DEALS["half_off"]["until"]) if DEALS.get("half_off") else None
DEAL_ON = bool(HALF_OFF_UNTIL and dt.datetime.now(ZoneInfo("America/New_York")).date() <= HALF_OFF_UNTIL)
for _slug, _homes in (DEALS.get("special", {}) if DEAL_ON else {}).items():
    for _h in _homes:
        for _u in BY_SLUG[_slug].get("units", []):
            if _u["unit"] == _h["unit"]:
                _u.update(rent=_h["rent"], special=True)
                if _h.get("detail") and not _u.get("note"):
                    _u["note"] = _h["detail"]
CS_LEASING = BY_SLUG["charlotte-square"]["leasing"]   # Charlotte Square's leasing contact, as its own site gives it

# The holiday promotion, from data/deals.json: $500 off the first month and a $100 Visa gift card at
# every building, between its dates (Rochester's). While it runs it takes the header's chip (a link to
# /deals/), the popup and the note above each list of homes; the day after until, it is gone.
PROMO = DEALS.get("holiday_promo") or {}
_today_ny = dt.datetime.now(ZoneInfo("America/New_York")).date()
PROMO_FROM = dt.date.fromisoformat(PROMO["from"]) if PROMO else None
PROMO_UNTIL = dt.date.fromisoformat(PROMO["until"]) if PROMO else None
PROMO_ON = bool(PROMO and PROMO_FROM <= _today_ny <= PROMO_UNTIL)

# Holiday pricing at Charlotte Square, read from its own site (/api/units carries `holiday` while
# it runs, and only the holiday homes still open), so the two sites always agree: a home leased
# there drops off here at the next build, and the promotion ends here when it ends there. The
# last good answer is kept in data/charlotte-holiday.json for a build that cannot reach the site.
# While it runs: Charlotte Square's card shows the holiday rents and links to its availability
# page, and the deal popup and header chip (main.js: once a visit, gone after its last day) carry
# it, whenever the half-off special is not running.
CS_UNITS_API = "https://www.charlottesquareroc.com/api/units"
CS_HOLIDAY_FILE = ROOT / "data" / "charlotte-holiday.json"
CS_AVAILABILITY = ("https://www.charlottesquareroc.com/availability/"
                   "?utm_source=evolution24&utm_medium=website&utm_campaign=holiday")


def _charlotte_holiday():
    import urllib.request
    try:
        req = urllib.request.Request(CS_UNITS_API, headers={"Accept": "application/json", "User-Agent": "evolution24.net build"})
        with urllib.request.urlopen(req, timeout=8) as r:
            d = json.loads(r.read())
        h, units = d.get("holiday"), [u for u in d.get("units", []) if u.get("holiday") and u.get("rent")]
        live = {"until": h["until"], "units": [
            {k: u[k] for k in ("unit", "beds", "baths", "den", "sqft", "rent", "ami", "available") if u.get(k) is not None}
            for u in sorted(units, key=lambda u: (u["rent"], str(u["unit"])))]} if h and units else {}
        text = json.dumps(live, indent=1) + "\n"
        if not CS_HOLIDAY_FILE.exists() or CS_HOLIDAY_FILE.read_text() != text:
            CS_HOLIDAY_FILE.write_text(text)
        return live
    except Exception:                                   # offline, or the site is down: the last answer
        try:
            return json.loads(CS_HOLIDAY_FILE.read_text())
        except Exception:
            return {}


CS_HOLIDAY = _charlotte_holiday()
_today_et = dt.datetime.now(ZoneInfo("America/New_York")).date()
HOLIDAY_ON = bool(CS_HOLIDAY.get("units")) and _today_et <= dt.date.fromisoformat(CS_HOLIDAY["until"])
HOLIDAY_UNTIL = dt.date.fromisoformat(CS_HOLIDAY["until"]) if HOLIDAY_ON else None
if HOLIDAY_ON:
    # The card, map and building page show the holiday rents, lowest to highest, as Charlotte
    # Square's own list does. When the lowest is an income-restricted (AMI) home, the card says so.
    _rents = [u["rent"] for u in CS_HOLIDAY["units"]]
    _low = min(CS_HOLIDAY["units"], key=lambda u: u["rent"])
    BY_SLUG["charlotte-square"].update(rent_range=[min(_rents), max(_rents)], rent_as_of=_today_et.isoformat(), holiday=True,
                                       holiday_low_ami=bool(_low.get("ami")))

FAQS = [
    ("How do I report a maintenance issue?",
     f'If your issue is an emergency, contact your property manager right away. If it is not an emergency, submit a maintenance request through <a href="{PORTAL}" rel="noopener">Tenant Web Access</a>.',
     "If your issue is an emergency, contact your property manager right away. If it is not an emergency, submit a maintenance request through Tenant Web Access."),
    ("How do I pay rent?",
     f'Rent can be paid by check, by money order, or electronically through <a href="{PORTAL}" rel="noopener">Tenant Web Access</a>. We do not accept cash for rent payments.',
     "Rent can be paid by check, by money order, or electronically through Tenant Web Access. We do not accept cash for rent payments."),
    ("What is your pet policy?",
     f"We allow up to two pets per apartment, with a ${PET_DEPOSIT} non-refundable pet deposit and a ${PET_FEE} monthly fee for each pet.",
     f"We allow up to two pets per apartment, with a ${PET_DEPOSIT} non-refundable pet deposit and a ${PET_FEE} monthly fee for each pet."),
    ("Do you offer extra storage?",
     "Additional storage varies by property. If you are interested, ask the property manager during your application.",
     "Additional storage varies by property. If you are interested, ask the property manager during your application."),
    ("How do I apply?",
     f'Every property and every available apartment on this site has an Apply button. It opens a short form for that home; send it, and our leasing team gets back to you with the application and next steps. You can also start from the <a href="/properties/">properties page</a> or call us on <a href="tel:{PHONE_TEL}">{PHONE}</a>.',
     f"Every property and every available apartment on this site has an Apply button. It opens a short form for that home; send it, and our leasing team gets back to you with the application and next steps. You can also call us on {PHONE}."),
    ("Where are your properties?",
     "In and around three cities in upstate New York: Rochester, Syracuse (including Manlius) and Geneva in the Finger Lakes.",
     "In and around three cities in upstate New York: Rochester, Syracuse (including Manlius) and Geneva in the Finger Lakes."),
]

# The contact form's choices, as (value, words). The same lists feed the form,
# the enquiry endpoint (api/leads-config.json) and the lead sheet
# (tools/lead-sheet/Code.gs), so the three cannot drift apart.
LEAD_OPTIONS = {
    "interest": [("tour", "Booking a tour"), ("availability", "Availability and pricing"), ("apply", "Applying"),
                 ("waitlist", "Joining the waitlist"), ("question", "A question"), ("commercial", "Commercial space"),
                 ("employer", "Employee housing partnership")],
    "bedrooms": [("studio", "Studio"), ("1", "1 bedroom"), ("2", "2 bedrooms"), ("3", "3 bedrooms"), ("any", "Not sure yet")],
    "move_in": [("asap", "As soon as possible"), ("1-2", "In 1–2 months"), ("3-6", "In 3–6 months"),
                ("later", "Later than that"), ("browsing", "Just looking")],
    "source": [("search", "Search"), ("listing", "Apartment listing site"), ("social", "Social media"),
               ("drive", "Drove or walked by"), ("referral", "Friend or resident")],
}
GENERAL_TAB = "General"          # the lead sheet's tab for enquiries with no property picked
CHARLOTTE_CONTACT = "https://www.charlottesquareroc.com/contact/"


# ---------------------------------------------------------------- helpers
esc = lambda s: html.escape(str(s), quote=True)


def money(n):
    return f"${n:,.0f}"


def fmt_date(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B %Y')}"


def photo(slug, pid):
    for p in PHOTOS[slug]:
        if p["id"] == pid:
            return p
    raise KeyError(f"{slug}/{pid}")


def gallery_photos(slug):
    """The building's own photos, with those of the building from the Drive (its exterior)
    second, after the first: they are new, so they show in the gallery's first five."""
    own = [p for p in PHOTOS[slug] if not p["thumb"]]
    return own[:1] + UNIT_PHOTOS.get(slug, {}).get("building", []) + own[1:]


def src(slug, p, w, ext="webp"):
    return f"/assets/img/{slug}/{slug}-{p['id']}-{w}.{ext}"


def srcset(slug, p, ext="webp"):
    return ", ".join(f"{src(slug, p, w, ext)} {w}w" for w in p["widths"])


def img(slug, pid, sizes="100vw", cls="", eager=False, alt=None, fit=960):
    p = photo(slug, pid) if isinstance(pid, str) else pid
    w = max([x for x in p["widths"] if x <= fit] or [p["widths"][0]])
    a = p["alt"] if alt is None else alt
    attrs = [f'src="{src(slug, p, w)}"', f'srcset="{srcset(slug, p)}"', f'sizes="{sizes}"',
             f'width="{p["w"]}"', f'height="{p["h"]}"', f'alt="{esc(a)}"']
    attrs.append('fetchpriority="high"' if eager else 'loading="lazy"')
    attrs.append('decoding="async"')
    if cls:
        attrs.append(f'class="{cls}"')
    # AVIF is about a quarter smaller than WebP; browsers without it take the WebP <img>.
    return (f'<picture><source type="image/avif" srcset="{srcset(slug, p, "avif")}" sizes="{sizes}">'
            f"<img {' '.join(attrs)}></picture>")


def beds_label(u):
    return "Studio" if u["beds"] == 0 else f"{u['beds']} bed"


def unit_type(u):
    parts = [beds_label(u)]
    if u.get("baths"):
        parts.append(f"{u['baths']} bath")
    return " · ".join(parts)


def unit_tag(u):
    return "studio" if u["beds"] == 0 else f"b{u['beds']}"


ALL_UNITS = sorted(((p, u) for p in PROPS for u in p["units"]), key=lambda x: x[1]["rent"])
RENT_FROM = min(u["rent"] for _, u in ALL_UNITS)
# Charlotte Square has its own site, form and lead sheet, so it is not one of this site's lead tabs.
LEAD_PROPS = [p for p in PROPS if not p.get("external")]


def prop_rent_from(p):
    if p["units"]:
        return min(u["rent"] for u in p["units"])
    if p.get("rent_range"):
        return p["rent_range"][0]
    return None


def prop_url(p):
    return f"/properties/{p['slug']}/"


# One page per region, at the words people search for: "apartments rochester ny".
CITY_SLUGS = {"rochester": "rochester-ny", "syracuse": "syracuse-ny", "geneva": "geneva-ny"}


def city_url(region):
    return f"/apartments/{CITY_SLUGS[region]}/"


# The date each page last changed, for the sitemap and structured data. A page's date
# moves only when what it says changes (a hash of its main content), not on every build.
DATES_FILE = ROOT / "data" / "page-dates.json"
DATES = json.loads(DATES_FILE.read_text()) if DATES_FILE.exists() else {}


def stamp(url, body):
    digest = hashlib.sha1(re.sub(r"\?v=[0-9a-f]{10}", "", body).encode()).hexdigest()[:16]
    rec = DATES.get(url)
    if not rec or rec["hash"] != digest:
        DATES[url] = {"hash": digest, "date": BUILD_DATE}
    return DATES[url]["date"]


def full_addr(p):
    return f"{p['street']}, {p['city']}, NY {p['zip']}"


def maps_q(p):
    return re.sub(r"\s+", "+", f"{p['street'].replace('–', '-')}, {p['city']}, NY {p['zip']}")


# ---------------------------------------------------------------- icons
def icon(name):
    paths = {
        "arrow": '<path d="M4 12h15M13 6l6 6-6 6"/>',
        "arrow-l": '<path d="M20 12H5M11 6l-6 6 6 6"/>',
        "close": '<path d="M6 6l12 12M18 6L6 18"/>',
        "download": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
        "phone": '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>',
        "key": '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3M14 9l2 2"/>',
        "wrench": '<path d="M14.7 6.3a4 4 0 0 0 5 5L22 14l-8 8-2.3-2.3a4 4 0 0 0-5-5L2 10l8-8z" transform="scale(.9) translate(1 1)"/>',
        "card": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h4"/>',
        "paw": '<circle cx="7" cy="9" r="1.8"/><circle cx="12" cy="6.5" r="1.8"/><circle cx="17" cy="9" r="1.8"/><path d="M12 12c-3 0-5.5 4-5.5 6s2 2 5.5 1 5.5 1 5.5-1-2.5-6-5.5-6z"/>',
        "box": '<path d="M3 7l9-4 9 4v10l-9 4-9-4z"/><path d="M3 7l9 4 9-4M12 11v10"/>',
        "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
        "instagram": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.5 6.5h.01"/>',
        "facebook": '<rect x="3" y="3" width="18" height="18" rx="5"/><path d="M15.5 7.5h-1.7c-1.5 0-2.3.9-2.3 2.4V21M9.2 13h5.6"/>',
        "pin": '<path d="M12 21s-7-6.2-7-12a7 7 0 0 1 14 0c0 5.8-7 12-7 12z"/><circle cx="12" cy="9" r="2.5"/>',
        "ext": '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
        "camera": '<path d="M3 8.5A1.5 1.5 0 0 1 4.5 7H7l1.6-2.2h6.8L17 7h2.5A1.5 1.5 0 0 1 21 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5z"/><circle cx="12" cy="12.8" r="3.6"/>',
        "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
        "chat": '<path d="M4 5h16v11H9.5L5 20v-4H4z"/>',
        "share": '<path d="M12 3v12M7.5 7.5 12 3l4.5 4.5M5 12v7a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-7"/>',
        "check": '<path d="M5 12.5l4.5 4.5L19 7"/>',
        "grid": '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/>',
    }
    return f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{paths[name]}</svg>'


# Brand marks for the share buttons: filled, not stroked like the icons above.
BRANDS = {
    "facebook": '<path d="M13.5 21v-7.5h2.6l.4-3h-3V8.6c0-.9.3-1.5 1.6-1.5h1.6V4.4c-.3 0-1.2-.1-2.3-.1-2.3 0-3.9 1.4-3.9 4v2.2H7.9v3h2.6V21z"/>',
    "linkedin": '<path d="M5 9h3v11H5zM6.5 4a1.75 1.75 0 1 1 0 3.5 1.75 1.75 0 0 1 0-3.5zM10 9h2.9v1.5c.4-.8 1.4-1.7 3-1.7 3.1 0 3.6 2 3.6 4.7V20h-3v-5.6c0-1.3 0-3-1.9-3s-2.1 1.4-2.1 2.9V20H10z"/>',
    "x": '<path d="M17.8 3h3.1l-6.8 7.7L22 21h-6.2l-4.9-6.4L5.3 21H2.2l7.2-8.3L2 3h6.4l4.4 5.8zm-1.1 16.2h1.7L7.4 4.7H5.6z"/>',
}


def brand(name):
    return f'<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">{BRANDS[name]}</svg>'


def share_bar(url, title, text, heading="Know someone good? <em>Pass it on.</em>", campaign="careers"):
    """Share buttons for one page: email, text, Facebook, LinkedIn, X, copy link, and the
    phone's own share sheet where there is one (main.js shows it). Each network's link
    carries its own utm_source, so the visits it brings show up by name in the admin."""
    q = urllib.parse.quote
    tag = lambda via: f"{url}?utm_source={via}&utm_medium=share&utm_campaign={campaign}"
    nets = [
        ("email", "Email", icon("mail"), f"mailto:?subject={q(title)}&body={q(text + chr(10) + chr(10) + tag('email'))}"),
        ("sms", "Text", icon("chat"), f"sms:?&body={q(text + ' ' + tag('sms'))}"),
        ("facebook", "Facebook", brand("facebook"), f"https://www.facebook.com/sharer/sharer.php?u={q(tag('facebook'), safe='')}"),
        ("linkedin", "LinkedIn", brand("linkedin"), f"https://www.linkedin.com/sharing/share-offsite/?url={q(tag('linkedin'), safe='')}"),
        ("x", "X", brand("x"), f"https://twitter.com/intent/tweet?text={q(text)}&url={q(tag('x'), safe='')}"),
    ]
    away = ' target="_blank" rel="noopener"'
    links = "".join(f'<a class="sh-btn" href="{esc(h)}" data-via="{v}"{"" if v in ("email", "sms") else away}>{ic}<span>{n}</span></a>'
                    for v, n, ic, h in nets)
    return f"""<div class="job-share" data-share data-url="{esc(tag('native'))}" data-title="{esc(title)}" data-text="{esc(text)}" data-reveal>
      <p class="sh-h">{heading}</p>
      <div class="sh-row"><button type="button" class="sh-btn sh-native" data-via="native" hidden>{icon('share')}<span>Share</span></button>{links}<button type="button" class="sh-btn sh-copy" data-via="copy" data-copy="{esc(tag('link'))}">{icon('link')}<span>Copy link</span></button></div>
      <p class="sh-said" role="status" aria-live="polite"></p>
    </div>"""


EHO = ('<svg viewBox="0 0 32 32" fill="currentColor" aria-hidden="true"><path d="M16 3 2 13h3v15h22V13h3zM9 16h14v3H9zm0 6h14v3H9z" fill-rule="evenodd"/></svg>')

# ---------------------------------------------------------------- logo
# The logo is traced from the owner's PSD (source/logo/) — one path per bar and
# per letter, so each can be animated on its own. Coordinates are in a
# 1000 × 410 box, the PSD at one-sixth scale.
LOGO_SRC = json.loads((ROOT / "source" / "logo" / "logo_vec.json").read_text())


def _scale(d):
    return re.sub(r"-?\d+(?:\.\d+)?", lambda m: f"{float(m.group()) / 6:.1f}".rstrip("0").rstrip("."), d)


LOGO = {"icon": [], "word": []}
for layer, cls in (("Icon cream", "c"), ("Icon tan", "t")):
    for c in LOGO_SRC[layer]["comps"]:
        LOGO["icon"].append({"cls": cls, "d": _scale(c["d"]), "x": c["bbox"][0], "y": c["bbox"][1]})
for layer, cls in (("Wordmark tan", "t"), ("Wordmark 24 cream", "c")):
    for c in LOGO_SRC[layer]["comps"]:
        LOGO["word"].append({"cls": cls, "d": _scale(c["d"]), "x": c["bbox"][0]})
LOGO["icon"].sort(key=lambda c: (c["x"], -c["y"]))
LOGO["word"].sort(key=lambda c: c["x"])
for i, c in enumerate(LOGO["icon"]):
    c["id"] = f"lgi{i}"
for i, c in enumerate(LOGO["word"]):
    c["id"] = f"lgw{i}"
LINE1 = [c for c in LOGO["word"] if c["x"] < 3300]   # EVOLUTION24
LINE2 = [c for c in LOGO["word"] if c["x"] >= 3300]  # PROPERTIES


def logo_defs():
    paths = "".join(f'<path id="{c["id"]}" d="{c["d"]}"/>' for c in LOGO["icon"] + LOGO["word"])
    return f'<svg class="logo-defs" aria-hidden="true" focusable="false"><defs>{paths}</defs></svg>'


def _uses(items, cls, start=0):
    return "".join(f'<use href="#{c["id"]}" class="{cls} lg-{c["cls"]} d{start + i}"/>' for i, c in enumerate(items))


def logo_stacked(title=True):
    t = f"<title>{NAME}</title>" if title else ""
    return (f'<svg viewBox="0 0 1000 410" role="img" aria-label="{NAME}">{t}'
            f'{_uses(LOGO["icon"], "lg-piece")}{_uses(LOGO["word"], "lg-word")}</svg>')


def logo_lockup():
    # Mark on the left, the two words stacked to its right.
    k = 1.35
    top = (274 - (44 * 2 + 22) * k) / 2
    return ('<svg viewBox="0 0 1116 274" aria-hidden="true" focusable="false">'
            f'<g transform="translate(-318 -7)">{_uses(LOGO["icon"], "lg-piece")}</g>'
            f'<g transform="translate(420 {top:.1f}) scale({k}) translate(-6 -360)">{_uses(LINE1, "lg-word")}</g>'
            f'<g transform="translate(420 {top + 66 * k:.1f}) scale({k}) translate(-562 -360)">{_uses(LINE2, "lg-word", len(LINE1))}</g>'
            '</svg>')


def logo_mark(cls="cta-mark"):
    return (f'<svg class="{cls}" viewBox="318 7 364 276" aria-hidden="true" focusable="false">'
            + "".join('<use href="#%s" class="lg-%s"/>' % (c["id"], c["cls"]) for c in LOGO["icon"]) + '</svg>')


def standalone_logo(kind, colors=("#debb92", "#e5e6d3"), bg=None):
    """A self-contained SVG file (favicon, og image source, downloads)."""
    t, c = colors
    fill = {"t": t, "c": c}
    b = f'<rect x="-100" y="-100" width="1300" height="700" fill="{bg}"/>' if bg else ""
    if kind == "mark":
        body = "".join(f'<path fill="{fill[x["cls"]]}" d="{x["d"]}"/>' for x in LOGO["icon"])
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="310 0 380 290">{b}{body}</svg>'
    body = "".join(f'<path fill="{fill[x["cls"]]}" d="{x["d"]}"/>' for x in LOGO["icon"] + LOGO["word"])
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 410">{b}{body}</svg>'


def standalone_lockup(colors=("#debb92", "#e5e6d3")):
    """Mark and the two-line wordmark side by side, as one self-contained SVG."""
    fill = {"t": colors[0], "c": colors[1]}
    k = 1.35
    top = (274 - (44 * 2 + 22) * k) / 2
    paths = lambda items: "".join(f'<path fill="{fill[x["cls"]]}" d="{x["d"]}"/>' for x in items)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1116 274">'
            f'<g transform="translate(-318 -7)">{paths(LOGO["icon"])}</g>'
            f'<g transform="translate(420 {top:.1f}) scale({k}) translate(-6 -360)">{paths(LINE1)}</g>'
            f'<g transform="translate(420 {top + 66 * k:.1f}) scale({k}) translate(-562 -360)">{paths(LINE2)}</g></svg>')


def lead_sheet_code():
    """tools/lead-sheet/Code.gs with its generated blocks filled in: the properties
    that get a tab (not Charlotte Square), the "heard about us" choices, and the logo."""
    path = ROOT / "tools/lead-sheet/Code.gs"
    code = path.read_text()
    props = ",\n".join(f"  {{ name: {json.dumps(p['name'])}, city: {json.dumps(p['city'])}, region: {json.dumps(p['region'])} }}"
                         for p in LEAD_PROPS)
    block = ("/* GENERATED by scripts/build.py from the website's property list. Edit data/properties.json, not this block. */\n"
             f"const PROPERTIES = [\n{props},\n];\n"
             f"const SOURCES = {json.dumps([t for _, t in LEAD_OPTIONS['source']], ensure_ascii=False)};\n")
    code = re.sub(r"/\* GENERATED by scripts/build\.py from the website's property list\..*?(?=/\* END GENERATED \*/)", lambda m: block, code, flags=re.S)
    logo = ROOT / "source/logo/sheet-logo.png"
    if logo.exists():
        b64 = base64.b64encode(logo.read_bytes()).decode()
        code = re.sub(r"const LOGO_PNG = '[^']*';", lambda m: f"const LOGO_PNG = '{b64}';", code)
    return code


def rent_manager_check_code():
    """tools/rent-manager/Check.gs with the website's buildings and units filled in, by their
    Rent Manager IDs, so the check can say which ones Rent Manager knows by the same number."""
    path = ROOT / "tools/rent-manager/Check.gs"
    code = path.read_text()
    rows = ",\n".join(f"  {{ id: {p['pid']}, name: {json.dumps(p['name'])}, units: "
                      f"{json.dumps([[u['uid'], u['unit']] for u in p.get('units', [])], ensure_ascii=False)} }}"
                      for p in PROPS)
    block = ("/* GENERATED by scripts/build.py from the website's property list. Edit data/properties.json, not this block. */\n"
             f"const WEBSITE = [\n{rows},\n];\n")
    return re.sub(r"/\* GENERATED by scripts/build\.py from the website's property list\..*?(?=/\* END GENERATED \*/)", lambda m: block, code, flags=re.S)


def pay_report_code():
    """tools/pay-log/Report.gs with the logo filled in."""
    code = (ROOT / "tools/pay-log/Report.gs").read_text()
    logo = ROOT / "source/logo/sheet-logo.png"
    if logo.exists():
        b64 = base64.b64encode(logo.read_bytes()).decode()
        code = re.sub(r"const LOGO_PNG = '[^']*';", lambda m: f"const LOGO_PNG = '{b64}';", code)
    return code


# ---------------------------------------------------------------- page shell
HEAD_SCRIPT = ("document.documentElement.classList.add('js');"
               "try{var s=sessionStorage;if(!s.getItem('e24-intro')){s.setItem('e24-intro','1');"
               "if(location.pathname==='/'&&!matchMedia('(prefers-reduced-motion: reduce)').matches)"
               "document.documentElement.classList.add('is-intro')}}catch(e){}")
HEAD_HASH = "sha256-" + base64.b64encode(hashlib.sha256(HEAD_SCRIPT.encode()).digest()).decode()
CSP_BASE = ("default-src 'self'; base-uri 'none'; object-src 'none'; form-action 'self' mailto:; "
            f"script-src 'self' '{HEAD_HASH}'; style-src 'self'; img-src 'self' data: {MAP_TILES}; font-src 'self'; "
            "connect-src 'self'; frame-src https://www.google.com https://maps.google.com; manifest-src 'self'; "
            "upgrade-insecure-requests")
CSP_HEADER = CSP_BASE + "; frame-ancestors 'none'"

NAV = [("Properties", "/properties/"), ("Available now", "/properties/#available"), ("About", "/about-us/"), ("FAQs", "/faqs/"), ("Careers", "/careers/"), ("Contact", "/contact-us/")]


def asset_version(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()[:10]


def org_node():
    return {
        "@type": "RealEstateAgent",
        "@id": f"{SITE}/#organization",
        "name": NAME,
        "url": f"{SITE}/",
        "logo": {"@type": "ImageObject", "url": f"{SITE}/assets/img/logo-512.png", "width": 512, "height": 512},
        "image": f"{SITE}/assets/img/og.png",
        "telephone": f"+1-{PHONE}",
        "email": EMAIL,
        "foundingDate": str(FOUNDED),
        "description": "Family-owned property management company with apartments in Rochester, Syracuse, Manlius and Geneva, New York.",
        "address": {"@type": "PostalAddress", "streetAddress": OFFICE["street"], "addressLocality": OFFICE["city"],
                    "addressRegion": OFFICE["region"], "postalCode": OFFICE["zip"], "addressCountry": "US"},
        "geo": {"@type": "GeoCoordinates", "latitude": OFFICE_GEO[0], "longitude": OFFICE_GEO[1]},
        "contactPoint": {"@type": "ContactPoint", "telephone": f"+1-{PHONE}", "contactType": "leasing",
                         "areaServed": "US-NY", "availableLanguage": "English"},
        "areaServed": [{"@type": "City", "name": n, "containedInPlace": {"@type": "State", "name": "New York"}}
                       for n in ("Rochester", "Syracuse", "Manlius", "Geneva")],
        "knowsAbout": ["Apartment rentals", "Property management", "Furnished apartments", "Loft apartments"],
        "sameAs": ["https://www.charlottesquareroc.com/", INSTAGRAM_URL, FACEBOOK_URL],
    }


def website_node():
    return {"@type": "WebSite", "@id": f"{SITE}/#website", "url": f"{SITE}/", "name": NAME,
            "publisher": {"@id": f"{SITE}/#organization"}, "inLanguage": "en-US"}


def crumbs_node(url, trail):
    items = [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(trail)]
    return {"@type": "BreadcrumbList", "@id": f"{SITE}{url}#breadcrumb", "itemListElement": items}


def og_for(name, alt):
    """The page's share card (1200 x 630, drawn by scripts/render-og.cjs), or the site's."""
    if (ROOT / f"assets/img/og/{name}.jpg").exists():
        return {"url": f"{SITE}/assets/img/og/{name}.jpg", "w": 1200, "h": 630, "alt": alt}
    return None


def og_jobs():
    """What scripts/render-og.cjs draws: one share card per property and city, and the site's."""
    def best(slug, pid):
        ph = photo(slug, pid)
        w = max([x for x in ph["widths"] if x <= 1600] or [ph["widths"][-1]])
        return src(slug, ph, w).lstrip("/")
    jobs = [{"name": "site", "photo": best("561-south-main-street", "03-bedroom-tin-ceiling"), "kicker": "Rochester · Syracuse · Geneva",
             "title": "An evolution in <em>home.</em>", "sub": "Family-owned apartments with character in upstate New York"}]
    for p in PROPS:
        n = len(p["units"])
        tag = f"{n} available now" if n else ("Our flagship" if p.get("external") else "Join the waitlist")
        # "301 Central Avenue" is its own address; "Water Street" needs its street number
        bits = ([] if p["name"][0].isdigit() else [p["street"]]) + ([p["bedrooms"]] if p.get("bedrooms") else [])
        sub = " · ".join(bits) or p["desc"].split(". ")[0].rstrip(".") + "."
        jobs.append({"name": p["slug"], "photo": best(p["slug"], p["cover"]), "kicker": f"{p['city']}, New York",
                     "title": esc(p["name"]), "sub": esc(sub), "tag": tag})
    for key, r in REGIONS.items():
        lead = next(p for p in PROPS if p["region"] == key)
        jobs.append({"name": f"city-{key}", "photo": best(*r.get("photo", (lead["slug"], lead["cover"]))), "kicker": "Evolution24 Properties",
                     "title": f"Apartments in <em>{esc(r['name'])}</em>", "sub": esc(r["blurb"])})
    if COMMERCIAL:   # the card a shared Commercial link shows
        c = COMMERCIAL[0]
        b = next(p for p in PROPS if p["slug"] == c["property"])
        jobs.append({"name": "commercial", "photo": best(c["photos"], cx_pics(c)[0]["id"]), "kicker": f"Commercial · {b['city']}, New York",
                     "title": f"Space for <em>business.</em>", "sub": f"{esc(c['title'])} · {esc(b['name'])}", "tag": "For lease"})
    if JOBS:   # the card a shared Careers link shows
        j = JOBS[0]
        first, _, last = j["title"].rpartition(" ")
        jobs.append({"name": "careers", "photo": best("181-st-paul-street", "03-studio-brick"), "kicker": "Careers · Rochester, New York",
                     "title": f"{esc(first)} <em>{esc(last)}.</em>" if first else f"<em>{esc(last)}.</em>",
                     "sub": f"{esc(j['type'])} · join a small, family-owned team", "tag": "Now hiring"})
    return jobs


def fit(text, *more, limit=158):
    """A meta description: the first sentence, then each further one that still fits whole
    (search results cut at about 160 characters, and a cut mid-word looks broken)."""
    for m in more:
        if len(text) + 1 + len(m) <= limit:
            text += " " + m
    return text


def page(*, url, title, desc, body, graph=(), crumbs=None, og=None, preload=None, page_type="WebPage", dark_header=True, extra_head="",
         contact="/contact-us/", lang="en", alternates=()):
    """lang "es": a page whose body is in Spanish (the header, menu and footer stay English and are
    marked so). alternates: (hreflang, url) pairs for the same page in each language."""
    canonical = SITE + url
    es = lang == "es"
    extra_head = "".join(f'<link rel="alternate" hreflang="{h}" href="{SITE}{u}">\n' for h, u in alternates) + extra_head
    og = og or og_for("site", f"{NAME}: apartments in Rochester, Syracuse and Geneva, NY") or \
        {"url": f"{SITE}/assets/img/og.png", "w": 1200, "h": 630, "alt": NAME}
    trail = crumbs or [("Home", "/")]
    modified = stamp(url, body)
    nodes = [website_node(), org_node(),
             {"@type": page_type, "@id": canonical + "#webpage", "url": canonical, "name": title, "description": desc,
              "isPartOf": {"@id": f"{SITE}/#website"}, "about": {"@id": f"{SITE}/#organization"},
              "primaryImageOfPage": {"@type": "ImageObject", "url": og["url"], "width": og["w"], "height": og["h"]},
              "breadcrumb": {"@id": canonical + "#breadcrumb"}, "inLanguage": "es-US" if es else "en-US", "dateModified": modified},
             crumbs_node(url, trail), *graph]
    ld = json.dumps({"@context": "https://schema.org", "@graph": nodes}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pre = ""
    if preload:
        slug, p = preload
        # The same AVIF set the hero's <picture> will pick, so the preload is not a second download.
        pre = (f'<link rel="preload" as="image" type="image/avif" imagesrcset="{srcset(slug, p, "avif")}" '
               f'imagesizes="100vw" fetchpriority="high">')
    js_v = asset_version("assets/js/main.js")
    current = lambda u: ' aria-current="page"' if (u == url or (u != "/" and url.startswith(u) and "#" not in u)) else ""
    links = [(n, contact if u == "/contact-us/" else u) for n, u in NAV]
    nav = "".join(f'<a href="{u}"{current(u)}>{n}</a>' for n, u in links)
    drawer_links = ([("Holiday deals", "/deals/")] if PROMO_ON else []) + links
    drawer = "".join(f'<a class="d-link i{i}" href="{u}">{n}</a>' for i, (n, u) in enumerate(drawer_links))
    out = f"""<!doctype html>
<html lang="en-US">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<script>{HEAD_SCRIPT}</script>
<meta http-equiv="Content-Security-Policy" content="{CSP_BASE}">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta name="theme-color" content="#151613">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME}">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{og['url']}">
<meta property="og:image:width" content="{og['w']}">
<meta property="og:image:height" content="{og['h']}">
<meta property="og:image:alt" content="{esc(og['alt'])}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{og['url']}">
<meta name="twitter:image:alt" content="{esc(og['alt'])}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="preload" href="/assets/fonts/manrope-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/instrument-serif-latin.woff2" as="font" type="font/woff2" crossorigin>
{pre}<style>{INLINE_CSS}</style>
<script src="/assets/js/main.js?v={js_v}" defer></script>
<script src="/assets/js/analytics.js?v={asset_version("assets/js/analytics.js")}" defer></script>
{extra_head}<script type="application/ld+json">{ld}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{logo_defs()}
<div class="intro" aria-hidden="true">{logo_stacked(False)}<span class="intro-line"></span></div>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/" aria-label="{NAME}, home">{logo_lockup()}</a>
    <nav class="nav" aria-label="Main">{nav}</nav>
    <div class="header-cta">
      {deal_chip() if url not in ("/privacy/", "/404.html") else ""}
      {social_links("header-social")}
      <a class="btn" href="{PORTAL}" rel="noopener">Residents</a>
      <button class="menu-btn" type="button" aria-label="Menu" aria-controls="drawer" aria-expanded="false"><span></span><span></span></button>
    </div>
  </div>
</header>
<div class="drawer" id="drawer">
  {drawer}
  <div class="d-foot">
    <a class="btn btn--solid" href="{PORTAL}" rel="noopener">Resident portal</a>
    {social_links("d-social", labels=True)}
    <a href="tel:{PHONE_TEL}">{PHONE}</a>
    <span>{OFFICE['street']}, {OFFICE['city']}, NY {OFFICE['zip']}</span>
  </div>
</div>
<main id="main">
{body}
</main>
{lightbox() if 'data-photos=' in body and 'class="lightbox"' not in body else ''}
{footer()}
{"" if url in ("/privacy/", "/404.html", "/deals/") or es else deal_dialog()}
</body>
</html>
"""
    if es:
        out = (out.replace('<html lang="en-US">', '<html lang="es-US">', 1)
                  .replace('<meta property="og:locale" content="en_US">', '<meta property="og:locale" content="es_US">\n<meta property="og:locale:alternate" content="en_US">', 1)
                  .replace('<a class="skip" href="#main">Skip to content</a>', '<a class="skip" href="#main">Saltar al contenido</a>', 1)
                  .replace('<header class="site-header">', '<header class="site-header" lang="en-US">', 1)
                  .replace('<div class="drawer" id="drawer">', '<div class="drawer" id="drawer" lang="en-US">', 1)
                  .replace('<footer class="site-footer">', '<footer class="site-footer" lang="en-US">', 1))
    return out


def footer():
    by_region = ""
    for key, r in REGIONS.items():
        links = "".join(f'<li><a href="{prop_url(p)}">{esc(p["name"])}</a></li>' for p in PROPS if p["region"] == key)
        by_region += f'<div><h2><a href="{city_url(key)}">{esc(r["name"])}</a></h2><ul>{links}</ul></div>'
    return f"""<footer class="site-footer">
  <div class="wrap">
    <div class="foot-grid">
      <div class="foot-brand">
        <a href="/" aria-label="{NAME}, home">{logo_stacked(False)}</a>
        <p>A family-owned property management company with apartments across Rochester, Syracuse and Geneva, New York.</p>
        <p><a href="tel:{PHONE_TEL}">{PHONE}</a><br>{emails_html("<br>")}<br>{OFFICE['street']}, {OFFICE['city']}, NY {OFFICE['zip']}</p>
        <p class="foot-socials"><a class="foot-social" href="{INSTAGRAM_URL}" rel="noopener">{icon('instagram')}<span>@{INSTAGRAM}</span></a>
        <a class="foot-social" href="{FACEBOOK_URL}" rel="noopener">{icon('facebook')}<span>Facebook</span></a></p>
      </div>
      {by_region}
    </div>
    <div class="foot-legal">
      <span class="eho">{EHO} Equal Housing Opportunity</span>
      <span><a href="{PORTAL}" rel="noopener">Resident portal</a> · <a href="/faqs/">FAQs</a> · <a href="/careers/">Careers{' (hiring)' if JOBS else ''}</a> · <a href="/commercial/">Commercial space{' (for lease)' if COMMERCIAL else ''}</a> · <a href="/employers/">For employers</a> · <a href="/privacy/">Privacy &amp; fair housing</a></span>
      <span>© {dt.date.today().year} {NAME}</span>
    </div>
  </div>
</footer>"""


def split_lines(text, i0=0):
    """'An evolution|in *home*.' → masked lines that rise in turn."""
    out = []
    for i, line in enumerate(text.split("|")):
        line = re.sub(r"\*(.+?)\*", r"<em>\1</em>", line)
        out.append(f'<span class="line"><span data-rise class="i{i0 + i}">{line}</span></span>')
    return "".join(out)


# ---------------------------------------------------------------- components
def card(p, i=0, sizes="(max-width: 760px) calc(100vw - 32px), (max-width: 1200px) calc(50vw - 40px), 420px"):
    n = len(p["units"])
    tags = [p["region"]] + (["available"] if n else []) + sorted({unit_tag(u) for u in p["units"]})
    badge = (f'<span class="badge badge--live">{n} available</span>' if n
             else '<span class="badge badge--holiday">Holiday pricing</span>' if p.get("holiday")
             else '<span class="badge">Visit site</span>' if p.get("external")
             else '<span class="badge">Join the waitlist</span>')
    rf = prop_rent_from(p)
    meta = []
    if p.get("bedrooms"):
        meta.append(esc(p["bedrooms"]))
    if rf:
        meta.append(f"From <b>{money(rf)}</b>")
    return f"""<a class="card i{i % 3}" href="{prop_url(p)}" data-tags="{' '.join(tags)}" data-reveal>
  <div class="card-media">{img(p['slug'], p['card'], sizes, alt='')}{badge}<span class="card-go">{icon('arrow')}</span></div>
  <div class="card-body">
    <span class="kicker">{esc(p['city'])}, NY</span>
    <h3>{esc(p['name'])}</h3>
    <p>{esc(p['street'])}</p>
    <div class="card-meta">{' · '.join(f'<span>{m}</span>' for m in meta)}</div>
  </div>
</a>"""


# ---------------------------------------------------------------- the map
# The Properties page lists every building beside a map with a numbered pin for each.
# main.js draws it with Leaflet (kept in assets/vendor/leaflet/, BSD-2), and the streets
# are MAP_TILES's (see the top of this file).


def rent_range(p):
    """"$1,075 – $1,850", from the homes open now (Charlotte Square: its listed range)."""
    rents = [u["rent"] for u in p["units"]] or list(p.get("rent_range") or [])
    if not rents:
        return ""
    lo, hi = min(rents), max(rents)
    return money(lo) if lo == hi else f"{money(lo)} – {money(hi)}"


def beds_range(p):
    """"Studio – 2 beds", from the homes open now; with none open, the building's own line."""
    beds = sorted({u["beds"] for u in p["units"]})
    if not beds:
        return p.get("bedrooms") or ""
    plural = lambda b: f"{b} bed" + ("s" if b > 1 else "")
    if len(beds) == 1:
        return "Studios" if beds[0] == 0 else plural(beds[0])
    lo = "Studio" if beds[0] == 0 else str(beds[0])
    return f"{lo} – {plural(beds[-1])}"


def leasing_phone(p):
    """(shown, tel:) — Charlotte Square leases from its own office; a building with its own
    "phone" in data/properties.json (The Biltmore) is called there; the rest call the office."""
    if p.get("external"):
        shown = p["leasing"]["phone"]
        return shown, "+1" + re.sub(r"\D", "", shown)
    if p.get("phone"):
        return p["phone"], "+1" + re.sub(r"\D", "", p["phone"])
    return PHONE, PHONE_TEL


def finder_action(p):
    """The row's main button: Apply, the building's own site, or its waitlist."""
    if p.get("external") and p.get("holiday"):
        return "See holiday pricing", CS_AVAILABILITY, ' rel="noopener"', "ext"
    if p.get("external"):
        href = f'{p["external"].rstrip("/")}/?utm_source=evolution24&utm_medium=website&utm_campaign=map'
        return "Visit its site", href, ' rel="noopener"', "ext"
    if p["units"]:
        return "Apply now", apply_url(p), f' data-apply data-property="{p["slug"]}"', "arrow"
    return "Join the waitlist", f"{prop_url(p)}#enquire", "", "arrow"


def finder_status(p):
    n = len(p["units"])
    return f"{n} available" if n else ("Leasing on its own site" if p.get("external") else "Waitlist")


def finder_row(p, i):
    n = len(p["units"])
    tags = [p["region"]] + (["available"] if n else []) + sorted({unit_tag(u) for u in p["units"]})
    badge = (f'<span class="badge badge--live">{n} available</span>' if n
             else '<span class="badge badge--holiday">Holiday pricing</span>' if p.get("holiday")
             else '<span class="badge">Visit site</span>' if p.get("external")
             else '<span class="badge">Waitlist</span>')
    label, href, attrs, ic = finder_action(p)
    shown, tel = leasing_phone(p)
    rr, beds = rent_range(p), beds_range(p)
    price = f'<span><b>{rr}</b><small>/mo</small></span>' if rr else '<span><b>Rents on request</b></span>'
    holiday_line = ""
    if p.get("holiday"):
        ami = (f'<small>The {money(p["rent_range"][0])} home is income-restricted (AMI); income limits apply.</small>'
               if p.get("holiday_low_ami") else "")
        holiday_line = (f'<p class="fl-holiday"><b>Holiday pricing</b> through {deal_day(HOLIDAY_UNTIL)}, '
                        f'while available{ami}</p>')
    beds_html = f'<span>{esc(beds)}</span>' if beds else ""
    return f"""<li class="fl" id="at-{p['slug']}" data-slug="{p['slug']}" data-tags="{' '.join(tags)}">
  <a class="fl-media" href="{prop_url(p)}" tabindex="-1" aria-hidden="true">{img(p['slug'], p['card'], '(max-width: 600px) 116px, (max-width: 980px) 40vw, 260px', alt='', fit=480)}{badge}<span class="fl-num">{i + 1:02d}</span></a>
  <div class="fl-body">
    <span class="kicker">{esc(p['area'])}</span>
    <h3><a href="{prop_url(p)}">{esc(p['name'])}</a></h3>
    <p class="fl-price">{price}{beds_html}</p>
    {holiday_line}
    <p class="fl-type">{esc(p['type'])} · {esc(p['street'])}, {esc(p['city'])}</p>
  </div>
  <div class="fl-act">
    <a class="btn btn--solid" href="{esc(href)}"{attrs}>{label} {icon(ic)}</a>
    <a class="fl-tel" href="tel:{tel}">{icon('phone')}<span>{shown}</span></a>
    <button class="fl-locate" type="button" data-locate="{p['slug']}" hidden>{icon('pin')}<span>On the map</span></button>
  </div>
</li>"""


def finder(props, group):
    """The list (filtered by the chips of [data-filter-group=group]) and the map beside it."""
    homes = []
    for i, p in enumerate(props):
        label, href, _, _ = finder_action(p)
        ph = photo(p["slug"], p["card"])
        homes.append({"slug": p["slug"], "n": i + 1, "name": p["name"], "at": p["geo"], "region": p["region"],
                      "url": prop_url(p), "area": p["area"], "rent": rent_range(p), "beds": beds_range(p),
                      "status": finder_status(p), "open": len(p["units"]), "ext": bool(p.get("external")),
                      "img": src(p["slug"], ph, next((w for w in sorted(ph["widths"]) if w >= 480), max(ph["widths"]))),
                      "cta": [label, href]})
    blob = json.dumps({"homes": homes, "regions": {k: r["name"] for k, r in REGIONS.items()}},
                      ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    leaflet = "/assets/vendor/leaflet/"
    return f"""<div class="finder{' finder--few' if len(props) <= 3 else ''}">
  <ol class="finder-list" data-filter-items="{group}">{''.join(finder_row(p, i) for i, p in enumerate(props))}</ol>
  <div class="finder-map" data-finder="{group}" data-tiles="{MAP_TILES}/{{z}}/{{x}}/{{y}}.png"
       data-js="{leaflet}leaflet.js?v={asset_version('assets/vendor/leaflet/leaflet.js')}" data-css="{leaflet}leaflet.css?v={asset_version('assets/vendor/leaflet/leaflet.css')}">
    <div class="fm-stage" role="region" aria-label="Map of our buildings. Each pin has the number of its building in the list."></div>
    <div class="fm-wait" aria-hidden="true">{icon('pin')}<span>Loading the map…</span></div>
  </div>
</div>
<script type="application/json" id="finder-data">{blob}</script>"""


# Apply goes to the building's own enquiry form, with the home and "Applying" chosen; the
# leasing team sends the application from there. data-apply marks it for the statistics.
def apply_url(p, u=None):
    unit = f"unit={u['uid']}&" if u else ""
    return f"{prop_url(p)}?{unit}interest=apply#enquire"


def deal_day(d=None):
    d = d or HALF_OFF_UNTIL
    return f"{d.strftime('%B')} {d.day}"


def deal_note():
    if PROMO_ON:
        return (f'<p class="deal-note"><b>Holiday savings:</b> {esc(PROMO["headline"])} and {esc(PROMO["plus"])} on new leases '
                f'signed by {deal_day(PROMO_UNTIL)}. <a href="/deals/">See the holiday deals</a> <span data-deal-left></span></p>')
    if not DEAL_ON:
        return ""
    return (f'<p class="deal-note"><b>Half off your first month</b> on leases signed by {deal_day()}. '
            f'<span data-deal-left></span></p>')


def deal_chip():
    """In the header, while the special runs: opens its dialog (or, without JavaScript, the homes).
    During the holiday promotion it is a tab: a link to /deals/."""
    if PROMO_ON:
        return '<a class="deal-chip" href="/deals/"><b>Holiday deals</b><span> · $500 off</span></a>'
    if not DEAL_ON and HOLIDAY_ON:
        return (f'<a class="deal-chip" href="{CS_AVAILABILITY}" rel="noopener" data-deal-open aria-controls="deal">'
                '<b>Holiday pricing</b><span> · Charlotte Square</span></a>')
    if not DEAL_ON:
        return ""
    return ('<a class="deal-chip" href="/properties/#available" data-deal-open aria-controls="deal">'
            '<b>½ off</b><span> first month</span></a>')


def deal_dialog():
    """The special, as a dialog main.js opens once a visit (the header's deal_chip brings it back).
    Off once its last day has passed, in the build and again in the browser."""
    if PROMO_ON:
        return promo_dialog()
    if not DEAL_ON and HOLIDAY_ON:
        return holiday_dialog()
    if not DEAL_ON:
        return ""
    rows = []
    for slug, homes in DEALS.get("special", {}).items():
        p = BY_SLUG[slug]
        for h in homes:
            if p.get("external"):
                href = f'{p["external"].rstrip("/")}/?utm_source=evolution24&utm_medium=website&utm_campaign=special'
                what, attrs = f"Unit {esc(h['unit'])}", f'href="{href}" rel="noopener" data-deal-link'
            else:
                u = next((x for x in p.get("units", []) if x["unit"] == h["unit"]), None)
                if not u:
                    continue                           # leased since: not offered
                what = f"Unit {esc(u['unit'])} · {unit_type(u).split(' · ')[0]}" + (f" · {esc(u['note'])}" if u.get("note") else "")
                attrs = f'href="{apply_url(p, u)}" data-apply data-deal-link data-property="{slug}" data-unit="{esc(u["unit"])}"'
            rows.append(f'<li><a {attrs}><span class="ds-where"><b>{esc(p["name"])}</b>{what}</span>'
                        f'<span class="ds-rent">{money(h["rent"])}<small>/mo</small></span>{icon("ext" if p.get("external") else "arrow")}</a></li>')
    specials = (f'<div class="deal-specials"><h3>Or take a special rent</h3><ul>{"".join(rows)}</ul></div>' if rows else "")
    last = HALF_OFF_UNTIL
    return f"""<dialog class="deal" id="deal" aria-labelledby="deal-title" data-until="{last.isoformat()}">
  <div class="deal-box">
    <form method="dialog"><button class="deal-x" aria-label="Close">{icon("close")}</button></form>
    <p class="label">Limited time · Every Evolution24 property</p>
    <h2 id="deal-title">Half off your <em>first month.</em></h2>
    <p class="deal-lead">Sign a lease by <b>{deal_day()}</b> and your first month’s rent is half off.</p>
    <p class="deal-clock"><span data-deal-left>Ends {deal_day()}</span></p>
    {specials}
    <div class="deal-actions">
      <a class="btn btn--solid" href="/properties/#available" data-deal-link>See homes available now {icon("arrow")}</a>
      <a class="btn" href="tel:{PHONE_TEL}" data-deal-link>Call {PHONE}</a>
    </div>
    <p class="deal-small">Half off the first month’s rent on leases signed by {deal_day()}, {last.year}. Special rents while available; not combined with half off. Equal Housing Opportunity.</p>
  </div>
</dialog>"""



def holiday_dialog():
    """Charlotte Square's holiday pricing, in the deal popup: its homes and rents, each linking
    to Charlotte Square's availability page, where they are leased."""
    p = BY_SLUG["charlotte-square"]
    shown, tel = leasing_phone(p)

    def kind(u):
        b = "Studio" if not u.get("beds") else f'{u["beds"]} bed' + (" + den" if u.get("den") else "")
        size = f' · {u["sqft"]:,} sq ft' if u.get("sqft") else ""
        return b + size + (" · Income-restricted" if u.get("ami") else "")
    rows = "".join(
        f'<li><a href="{CS_AVAILABILITY}" rel="noopener" data-deal-link><span class="ds-where"><b>Unit {esc(u["unit"])}</b>'
        f'{kind(u)}</span><span class="ds-rent">{money(u["rent"])}<small>/mo</small></span>{icon("ext")}</a></li>'
        for u in CS_HOLIDAY["units"])
    ami = [f'Unit {esc(u["unit"])}' for u in CS_HOLIDAY["units"] if u.get("ami")]
    ami_note = (f' {" and ".join(ami)} {"are income-restricted (AMI) homes" if len(ami) > 1 else "is an income-restricted (AMI) home"}:'
                ' household income limits apply.') if ami else ""
    last = HOLIDAY_UNTIL
    return f"""<dialog class="deal" id="deal" aria-labelledby="deal-title" data-until="{last.isoformat()}">
  <div class="deal-box">
    <form method="dialog"><button class="deal-x" aria-label="Close">{icon("close")}</button></form>
    <p class="label">Charlotte Square · East End, Rochester</p>
    <h2 id="deal-title">Holiday <em>pricing.</em></h2>
    <p class="deal-lead">{len(CS_HOLIDAY["units"])} homes at Charlotte Square at holiday prices, good through <b>{deal_day(last)}</b> while available.</p>
    <p class="deal-clock"><span data-deal-left>Ends {deal_day(last)}</span></p>
    <div class="deal-specials"><h3>The holiday homes</h3><ul>{rows}</ul></div>
    <div class="deal-actions">
      <a class="btn btn--solid" href="{CS_AVAILABILITY}" rel="noopener" data-deal-link>See them at charlottesquareroc.com {icon("ext")}</a>
      <a class="btn" href="tel:{tel}" data-deal-link>Call {shown}</a>
    </div>
    <p class="deal-small">Holiday pricing good through {deal_day(last)}, {last.year}, while available.{ami_note} Leased by Charlotte Square&rsquo;s own office. Equal Housing Opportunity.</p>
  </div>
</dialog>"""


def cs_holiday_from():
    """Charlotte Square's lowest holiday rent and how many homes, while its holiday pricing runs."""
    if not HOLIDAY_ON:
        return None
    return min(u["rent"] for u in CS_HOLIDAY["units"]), len(CS_HOLIDAY["units"])


def promo_small():
    cs = (" Charlotte Square’s holiday prices while available; its income-restricted (AMI) home has household income limits."
          if HOLIDAY_ON else "")
    return f'{esc(PROMO["terms"])}{cs} Equal Housing Opportunity.'


def promo_dialog():
    """The holiday promotion, as the popup (the box ad): the offer, and Charlotte Square's holiday pricing."""
    last = PROMO_UNTIL
    cs = cs_holiday_from()
    rows = ""
    if cs:
        rows = (f'<div class="deal-specials"><h3>And at Charlotte Square</h3><ul><li><a href="{CS_AVAILABILITY}" rel="noopener" data-deal-link>'
                f'<span class="ds-where"><b>Holiday pricing</b>{cs[1]} homes, on top of the $500 and the gift card</span>'
                f'<span class="ds-rent"><small>from </small>{money(cs[0])}<small>/mo</small></span>{icon("ext")}</a></li></ul></div>')
    return f"""<dialog class="deal" id="deal" aria-labelledby="deal-title" data-until="{last.isoformat()}">
  <div class="deal-box">
    <form method="dialog"><button class="deal-x" aria-label="Close">{icon("close")}</button></form>
    <p class="label">Holiday savings · Every Evolution24 building</p>
    <h2 id="deal-title">$500 off your <em>first month.</em></h2>
    <p class="deal-lead">Plus <b>{esc(PROMO["plus"])}</b>, on new leases signed by <b>{deal_day(last)}</b>.</p>
    <p class="deal-clock"><span data-deal-left>Ends {deal_day(last)}</span></p>
    {rows}
    <div class="deal-actions">
      <a class="btn btn--solid" href="/deals/" data-deal-link>See the holiday deals {icon("arrow")}</a>
      <a class="btn" href="tel:{PHONE_TEL}" data-deal-link>Call {PHONE}</a>
    </div>
    <p class="deal-small">{promo_small()}</p>
  </div>
</dialog>"""


def deals_page():
    """/deals/: the holiday promotion, every home it applies to, and Charlotte Square's holiday pricing.
    Between promotions it says there is nothing on, and points to the homes."""
    trail = [("Home", "/"), ("Holiday deals", "/deals/")]
    cs = cs_holiday_from()
    if not PROMO_ON:
        body = f"""{page_hero('Deals', 'No deals *right now.*', 'There is no special offer on at the moment. Every home we have open is on the properties page.', trail)}
{cta_block()}"""
        # Between promotions the page stays up (old links land somewhere) but out of search results.
        return page(url="/deals/", title="Deals | Evolution24 Properties", desc="Special offers on Evolution24 apartments, when there are any.",
                    body=body, crumbs=trail).replace('<meta name="robots" content="index, follow, max-image-preview:large">', '<meta name="robots" content="noindex, follow">')
    cs_rows = ""
    if cs:
        items = "".join(
            f'<li><a href="{CS_AVAILABILITY}" rel="noopener"><span class="hd-unit">Unit {esc(u["unit"])}</span>'
            f'<span class="hd-kind">{u["beds"]} bed{" + den" if u.get("den") else ""} · {u["sqft"]:,} sq ft'
            f'{" · Income-restricted" if u.get("ami") else ""}</span><span class="hd-rent">{money(u["rent"])}<small>/mo</small></span>{icon("ext")}</a></li>'
            for u in CS_HOLIDAY["units"])
        cs_rows = f"""<section class="section section--tight" id="charlotte-square">
  <div class="wrap">
    <p class="label" data-reveal>Charlotte Square · East End, Rochester</p>
    <h2 data-reveal class="i1">Holiday pricing, <em>and the deal.</em></h2>
    <p class="lead" data-reveal>At Charlotte Square, {cs[1]} homes are at holiday prices, from {money(cs[0])} a month, and the $500 off and the gift card come on top. Charlotte Square leases from its own office.</p>
    <ul class="hd-list" data-reveal>{items}</ul>
    <p class="hd-note" data-reveal>Holiday prices while available, through {deal_day(HOLIDAY_UNTIL)}. Unit numbers link to Charlotte Square’s own availability page, where each one has an Apply button.</p>
  </div>
</section>"""
    cs_line = f' Plus holiday pricing at Charlotte Square, from {money(cs[0])} a month.' if cs else ''
    body = f"""{page_hero('Holiday deals', 'Holiday *savings.*', f'{esc(PROMO["headline"])} and {esc(PROMO["plus"])}, on new leases signed by {deal_day(PROMO_UNTIL)}, at every Evolution24 building.{cs_line}', trail)}
<section class="section section--tight hd-first">
  <div class="wrap">
    <div class="hd-offer on-ink" data-reveal>
      <div class="hd-figs"><p class="hd-fig"><span>$500</span><small>off your first month</small></p><p class="hd-plus">+</p><p class="hd-fig"><span>$100</span><small>Visa gift card</small></p></div>
      <div class="hd-copy">
        <p class="label">December 1 to {deal_day(PROMO_UNTIL)}</p>
        <p class="hd-terms">On new leases signed by {deal_day(PROMO_UNTIL)}, at every building we manage in Rochester, Syracuse, Manlius and Geneva, Charlotte Square included.</p>
        <div class="hero-actions"><a class="btn btn--solid" href="#homes">See the homes {icon('arrow')}</a>{f'<a class="btn" href="#charlotte-square">Charlotte Square pricing</a>' if cs else ''}<a class="btn" href="tel:{PHONE_TEL}">Call {PHONE}</a></div>
        <p class="hd-small">{promo_small()}</p>
      </div>
    </div>
  </div>
</section>
{cs_rows}
<section class="section section--tight" id="homes">
  <div class="wrap">
    <p class="label" data-reveal>Available now · every other building</p>
    <h2 data-reveal class="i1">Sign for one <em>this month.</em></h2>
    <div data-reveal>{unit_filters(ALL_UNITS, 'deal-units')}{units_table(ALL_UNITS, group='deal-units', note=False)}</div>
  </div>
</section>
{cta_block(title="Ask about the *deal*.")}"""
    return page(url="/deals/", title="Holiday Deals: $500 Off + a $100 Visa Gift Card | Evolution24 Properties",
                desc=fit(f"{PROMO['headline']} and {PROMO['plus']} on new leases signed by {deal_day(PROMO_UNTIL)} at every Evolution24 apartment building in Rochester, Syracuse, Manlius and Geneva, NY."),
                body=body, crumbs=trail)

PARTNER = {"name": "Tatum Hartmann", "email": "tatum@evolution24.net", "phone": "585-748-5588", "tel": "+15857485588"}
PARTNER_GETS = [("Exclusive incentives", "Rental incentives and move-in promotions for employees of partner companies."),
                ("Help with the search", "Personal help finding the right apartment, and with the application and lease."),
                ("One local contact", "A dedicated person for every housing question, from first look to move-in day."),
                ("Relocation support", "For people moving to the area: help finding a home before they get here.")]


def employers_page():
    """/employers/: the Employee Housing Partnership. (Charlotte Square has its own page on its own
    site: https://www.charlottesquareroc.com/employers/.)"""
    url = "/employers/"
    trail = [("Home", "/"), ("Employers", url)]
    where = "Evolution24 apartments"
    gets = "".join(f'<li><h3>{t}</h3><p>{d}</p></li>' for t, d in PARTNER_GETS)
    tiers = f"""<div class="tiers" data-reveal>
  <div class="tier"><p class="label">Partner · free</p><h3>Housing <em>partner.</em></h3>
    <p>No cost to your company. Your employees get the partner incentives, a dedicated contact and help finding a home at {where}. We give you a flyer and a link for your onboarding and relocation materials.</p></div>
  <div class="tier tier--on"><p class="label">Optional · employer-sponsored</p><h3>Employer <em>sponsor.</em></h3>
    <p>Everything in the partnership, plus a contribution from you toward an employee’s first month’s rent or security deposit, as a recruiting or retention benefit. You decide whether, how much and for whom; we work out the details with you.</p></div>
</div>"""
    steps = [("Talk with Tatum", "A short call about your team: who is hiring, who is relocating, and what would help."),
             ("Share it with your team", "We send a one-page flyer and a link for your HR, onboarding and relocation materials."),
             ("We take it from there", "Your employees reach Tatum directly, and we help them find a home.")]
    step_html = "".join(f'<li><span class="cs-step-n">{i}</span><h3>{t}</h3><p>{d}</p></li>' for i, (t, d) in enumerate(steps, 1))
    by_city = {}
    for p in PROPS:
        by_city.setdefault(p["city"], []).append(p)
    link = lambda p: f'<a href="{prop_url(p)}">{esc(p["name"])}</a>'
    cities = "".join(f'<li><h3>{esc(c)}</h3><p>{", ".join(link(p) for p in ps)}</p></li>'
                     for c, ps in sorted(by_city.items(), key=lambda kv: -len(kv[1])))
    n_open = len(ALL_UNITS)
    place = f"""<section class="section ink"><div class="wrap split">
  <div><p class="label" data-reveal>Where</p><h2 data-reveal class="i1">{len(PROPS)} buildings, <em>{len(by_city)} cities.</em></h2>
  <p class="lead" data-reveal>Lofts downtown, historic buildings with character and Charlotte Square’s new construction in the East End: studios to three bedrooms, some furnished. {f'{n_open} homes are open today.' if n_open else ''}</p>
  <ul class="emp-cities" data-reveal>{cities}</ul></div>
  <div class="split-media"><div class="frame" data-reveal="clip">{img('561-south-main-street', '03-bedroom-tin-ceiling', '(max-width: 860px) 100vw, 45vw')}</div>
  <div class="frame frame--small" data-reveal="clip">{img('water-street', '07-lobby', '(max-width: 860px) 46vw, 20vw', fit=480)}</div></div>
</div></section>"""
    form = f"""<section class="section ink" id="enquire" aria-labelledby="enquire-h">
  <div class="wrap contact-grid">
    <div>
      <p class="label" data-reveal>For employers</p>
      <h2 id="enquire-h" data-reveal class="i1">Start a <em>partnership.</em></h2>
      <p class="lead" data-reveal>Tell us about your company and your team. {PARTNER['name']} will be in touch to set up a short call.</p>
      <p class="lead" data-reveal>Or reach Tatum directly: <a href="mailto:{PARTNER['email']}">{PARTNER['email']}</a>, <a href="tel:{PARTNER['tel']}">{PARTNER['phone']}</a>.</p>
    </div>
    <div class="contact-main">
      <div class="form-flash" id="sent" tabindex="-1" role="status">
        <h2>Thank you<span class="flash-name"></span>. Your message is with Tatum.</h2>
        <p>She will be in touch soon, and you will get an email to say it arrived.</p>
      </div>
      <div class="form-flash form-flash--error" id="not-sent" tabindex="-1" role="alert">
        <h2>Sorry, your message did not go through.</h2>
        <p>Please email <a href="mailto:{PARTNER['email']}">{PARTNER['email']}</a> or call <a href="tel:{PARTNER['tel']}">{PARTNER['phone']}</a>.</p>
      </div>
      <form class="form" id="employer-form" data-lead action="/api/inquiry/" method="post" data-reveal>
        <input type="hidden" name="form" value="contact"><input type="hidden" name="page" value="{url}"><input type="hidden" name="interest" value="employer">
        <div class="field"><label for="e-first">First name</label><input id="e-first" name="first_name" autocomplete="given-name" maxlength="80" required></div>
        <div class="field"><label for="e-last">Last name</label><input id="e-last" name="last_name" autocomplete="family-name" maxlength="80" required></div>
        <div class="field"><label for="e-email">Work email</label><input id="e-email" name="email" type="email" autocomplete="email" maxlength="160" required></div>
        <div class="field"><label for="e-phone">Phone</label><input id="e-phone" name="phone" type="tel" autocomplete="tel" maxlength="40"></div>
        <div class="field field--full"><label for="e-message">Your company, your role, and your team’s housing needs</label><textarea id="e-message" name="message" maxlength="2000" required></textarea><span class="count" aria-live="polite"></span></div>
        {ATTRIBUTION}
        {HONEYPOT}
        <p class="form-note">Your message goes straight to our team, who use it only to reply to you. <a href="/privacy/">Privacy</a>.</p>
        <div><button class="btn btn--solid" type="submit">Send to Tatum {icon('arrow')}</button></div>
        <p class="form-status" role="status" aria-live="polite"></p>
      </form>
    </div>
  </div>
</section>"""
    avail = "/properties/#available"
    employees = f"""<section class="section section--tight" id="employees">
  <div class="wrap">
    <p class="label" data-reveal>For employees</p>
    <h2 data-reveal class="i1">Does your employer <em>partner with us?</em></h2>
    <p class="lead" data-reveal>If your company is a housing partner, or it pointed you here, tell Tatum where you work: she will let you know the partner incentives and help you find a home.</p>
    <div class="hero-actions" data-reveal><a class="btn btn--solid" href="tel:{PARTNER['tel']}">Call Tatum {PARTNER['phone']}</a>
      <a class="btn" href="mailto:{PARTNER['email']}?subject=Employee%20housing%20partnership">Email {PARTNER['email']}</a>
      <a class="btn" href="{avail}">See what’s available {icon('arrow')}</a></div>
    <p class="hd-note" data-reveal>Partner incentives are for employees of partner companies, on new leases, and cannot be combined with other offers unless we say so. Equal Housing Opportunity.</p>
  </div>
</section>"""
    other = f'<p class="hd-note" data-reveal>Charlotte Square, our newest community, has <a href="https://www.charlottesquareroc.com/employers/" rel="noopener">its own partnership page</a>.</p>'
    h1 = "Housing for|*your team.*"
    lead = (f"A free employee housing partnership for Rochester employers: your new hires and relocating employees get partner incentives, "
            f"a dedicated contact and help finding a home at {where}.")
    body = f"""{page_hero('Employee Housing Partnership', h1, lead, trail)}
<section class="section section--tight" id="benefits">
  <div class="wrap">
    <p class="label" data-reveal>What your employees get</p>
    <h2 data-reveal class="i1">One less thing <em>to figure out.</em></h2>
    <p class="lead" data-reveal>Starting a new job is a lot. Finding a place to live shouldn’t be the hard part, especially for people moving to the area.</p>
    <ul class="emp-gets" data-reveal>{gets}</ul>
  </div>
</section>
<section class="section section--tight" id="tiers">
  <div class="wrap">
    <p class="label" data-reveal>Two ways to partner</p>
    <h2 data-reveal class="i1">Free, or <em>a step further.</em></h2>
    {tiers}
  </div>
</section>
<section class="section section--tight" id="how">
  <div class="wrap">
    <p class="label" data-reveal>How it works</p>
    <h2 data-reveal class="i1">Three steps <em>to start.</em></h2>
    <ol class="cs-steps" data-reveal>{step_html}</ol>
    {other}
  </div>
</section>
{place}
{employees}
{form}"""
    title = "Employee Housing Partnership | Evolution24 Properties"
    desc = fit(f"A free partnership for Rochester-area employers: partner incentives, a dedicated leasing contact and relocation help for your employees at {where}."
               , "Optional employer-sponsored rent or deposit contributions.")
    return page(url=url, title=title, desc=desc, body=body, crumbs=trail,
                og=og_for("site", "Employee Housing Partnership"))


# ---------------------------------------------------------------- unit photos
LINE = re.compile(r"^(\d+)([A-Z]+)$")


def unit_photo_set(p, u):
    """The photos to show for one home: its own (scripts/unit_photos.py, from the Drive), or, in
    a building whose units on the same letter share a layout (data/drive.json "lines"), those
    of the nearest unit on its line, as representative photos. Furnished homes get a furnished
    set where there is one. None when there are none."""
    units = UNIT_PHOTOS.get(p["slug"], {}).get("units", {})
    if not units:
        return None
    name = str(u["unit"]).upper()
    want = "Furnished" if furnished_unit(u) else "Unfurnished"

    def pick(sets):
        return (next((s for s in sets if s["set"] == want), None) or next((s for s in sets if not s["set"]), None)
                or sets[0])

    of = name if name in units else None
    if not of and p["slug"] in DRIVE_LINES and LINE.match(name):
        floor, line = int(LINE.match(name)[1]), LINE.match(name)[2]
        near = sorted((abs(int(m[1]) - floor), int(m[1]), k) for k in units if (m := LINE.match(k)) and m[2] == line)
        of = near[0][2] if near else None
    if not of:
        return None
    s = pick(units[of])
    if not s["photos"]:
        return None
    own = of == name
    kind = f" ({s['set'].lower()})" if s["set"] else ""
    note = "" if own else f"Representative photos: unit {of}{kind}, the same layout"
    size = f'{u["sqft"]:,} sq ft' if u.get("sqft") else ""
    tour = {"unit": str(u["unit"]), "property": p["slug"], "name": p["name"], "facts": " · ".join(x for x in (unit_type(u), size) if x),
            "rent": money(u["rent"]), "special": bool(u.get("special")), "apply": apply_url(p, u), "page": prop_url(p)}
    return {"key": f"{p['slug']}/{name}", "own": own, "of": of, "photos": s["photos"], "tour": tour,
            "title": f"Unit {u['unit']} · {p['name']}", "note": note, "set": s["set"] if own else None}


# The room a photo shows, from the first part of its alt text, for the tour's room buttons.
ROOMS = (("Outside", r"exterior|building|\bfront\b|fa[cç]ade|street"), ("Kitchen", r"kitchen"), ("Bath", r"bath|shower|vanity|toilet"), ("Bedroom", r"bedroom|\bbed\b|sleeping"),
         ("Closet", r"closet"), ("Living", r"living|loft|studio|sofa|seating|lounge"), ("Dining", r"dining"),
         ("Entry", r"entry|\bhall\b|door"), ("Views", r"window|view"))


def room_of(alt):
    a = alt.split(",")[0].lower()
    return next((name for name, pat in ROOMS if re.search(pat, a)), None)


def lb_photo(slug, ph):
    """One photo as the lightbox shows it: every size, its words, and its room."""
    return {"src": src(slug, ph, ph["widths"][-1]), "srcset": srcset(slug, ph), "avif": srcset(slug, ph, "avif"),
            "jpg": f"/assets/img/{slug}/{slug}-{ph['id']}.jpg", "alt": ph["alt"], "w": ph["w"], "h": ph["h"], "room": room_of(ph["alt"])}


def photo_button(p, u, ups):
    """The unit as a stack of its photos, its number and how many: one press opens the tour.
    On a computer, moving across the photo flips through them all (main.js)."""
    n = len(ups["photos"])
    what = f"{n} photo{'s' if n != 1 else ''}" if ups["own"] else "Similar unit"
    label = (f"Tour unit {u['unit']} at {p['name']}: {n} photos" if ups["own"]
             else f"Representative photos for unit {u['unit']} at {p['name']}: unit {ups['of']}, the same layout ({n})")
    thumb = img(p["slug"], ups["photos"][0], "112px", alt="", fit=480)
    return (f'<button class="u-pics" type="button" data-photos="{esc(ups["key"])}" aria-label="{esc(label)}">'
            f'<span class="u-thumb">{thumb}</span>'
            f'<span class="u-txt"><span class="u-num">{esc(u["unit"])}</span><span class="u-cam">{icon("camera")}{what}</span></span></button>')


def photos_blob(sets):
    """The photo sets a page's buttons open, for main.js's lightbox."""
    if not sets:
        return ""
    out = {}
    for s in sets:
        slug = s["key"].split("/")[0]
        out[s["key"]] = {"title": s["title"], "note": s["note"], "tour": s["tour"],
                         "photos": [lb_photo(slug, ph) for ph in s["photos"]]}
    blob = json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/json" class="unit-photos-data">{blob}</script>'


def lightbox(label="Photos"):
    """The photo viewer: a building's gallery, or a unit's tour, with its facts and Apply above,
    its rooms and a strip of every photo below (main.js fills it)."""
    return f"""<div class="lightbox" role="dialog" aria-modal="true" aria-label="{esc(label)}" inert>
  <div class="lb-top">
    <span class="lb-count"></span>
    <div class="lb-info" hidden><p class="lb-title"></p><p class="lb-facts"></p></div>
    <div class="lb-acts"><a class="btn btn--solid lb-apply" hidden></a><a class="lb-btn lb-dl" download aria-label="Download this photo (JPG)" title="Download (JPG)">{icon('download')}</a><button class="lb-btn lb-close" type="button" aria-label="Close photos">{icon('close')}</button></div>
  </div>
  <div class="lb-stage"><picture><source type="image/avif"><img alt=""></picture><button class="lb-btn lb-prev" type="button" aria-label="Previous photo">{icon('arrow-l')}</button><button class="lb-btn lb-next" type="button" aria-label="Next photo">{icon('arrow')}</button></div>
  <p class="lb-cap"></p>
  <div class="lb-rooms" role="group" aria-label="Rooms" hidden></div>
  <div class="lb-strip" role="group" aria-label="All photos"></div>
</div>"""


def units_table(rows, show_prop=True, group="units", contact="/contact-us/", note=True):
    trs = []
    sets = []
    for p, u in rows:
        prop_cell = (f'<td class="u-prop"><a href="{prop_url(p)}">{esc(p["name"])}</a><small>{esc(p["city"])}</small></td>'
                     if show_prop else "")
        size = f'{u["sqft"]:,} sq ft' if u.get("sqft") else "—"
        note = f' · {esc(u["note"])}' if u.get("note") else ""
        if u.get("available"):   # on notice or being readied: Rent Manager's move-out date
            d = dt.date.fromisoformat(u["available"])
            note += f' · <span class="u-when">From {d.strftime("%b")} {d.day}</span>'
        ups = unit_photo_set(p, u)
        if ups:
            sets.append(ups)
        unit_cell = photo_button(p, u, ups) if ups else esc(u["unit"])
        trs.append(f"""<tr data-tags="{unit_tag(u)} {p['region']}">
  {prop_cell}<td data-k="Unit">{unit_cell}</td><td>{unit_type(u)}{note}</td><td data-k="">{size}</td>
  <td class="u-rent">{money(u['rent'])}<small>/mo</small>{'<span class="u-special">Special</span>' if u.get('special') else ''}</td>
  <td class="u-act"><a class="btn" href="{apply_url(p, u)}" data-apply data-property="{p['slug']}" data-unit="{esc(u['unit'])}" aria-label="Apply for unit {esc(u['unit'])} at {esc(p['name'])}">Apply {icon('arrow')}</a></td>
</tr>""")
    head_prop = "<th>Property</th>" if show_prop else ""
    return f"""{deal_note() if note else ""}<table class="units" data-filter-items="{group}">
<caption>Availability and rents as listed on {fmt_date(UNITS_AS_OF)}. Our leasing team confirms the current rent and move-in date.</caption>
<thead><tr>{head_prop}<th>Unit</th><th>Type</th><th>Size</th><th>Rent</th><th><span class="sr-only">Apply</span></th></tr></thead>
<tbody>{''.join(trs)}</tbody></table>
<p class="lead" data-filter-empty="{group}" hidden>Nothing of that size is open right now. <a href="{contact}">Tell us what you are looking for</a> and we will be in touch.</p>{photos_blob(sets)}"""


def unit_filters(rows, group="units"):
    tags = {}
    for _, u in rows:
        tags[unit_tag(u)] = tags.get(unit_tag(u), 0) + 1
    order = ["studio", "b1", "b2", "b3"]
    names = {"studio": "Studios", "b1": "1 bed", "b2": "2 bed", "b3": "3 bed"}
    chips = [f'<button class="chip" type="button" data-value="all" aria-pressed="true">All <small>{len(rows)}</small></button>']
    chips += [f'<button class="chip" type="button" data-value="{t}" aria-pressed="false">{names[t]} <small>{tags[t]}</small></button>' for t in order if t in tags]
    return f'<div class="filters" data-filter-group="{group}" role="group" aria-label="Filter by size">{"".join(chips)}</div>'


def emph(t):
    return re.sub(r"[*](.+?)[*]", r"<em>\1</em>", t)


def building_index():
    """Every building as one balanced, clickable line under the home hero."""
    items = []
    for i, p in enumerate(PROPS):
        n = len(p["units"])
        status = f"{n} open" if n else ("Own site" if p.get("external") else "Waitlist")
        items.append(f'<li data-reveal class="i{i}"><a href="{prop_url(p)}" data-tip="{esc(p["city"])} · {status}">{esc(p["name"])}</a></li>')
    return "\n      ".join(items)


def cta_block(title="Find your *place*.", text=None, contact="/contact-us/"):
    """contact: where "Send a message" goes. A building's page passes its own
    /contact-us/?property=<slug>, so the enquiry lands on that building's tab."""
    text = text or f"Call the office or send us a note, about a tour, a home or an application. We are a small team and we answer."
    external = contact.startswith("https://")
    return f"""<section class="section cta ink">
  {logo_mark()}
  <div class="wrap cta-inner">
    <p class="label" data-reveal>Talk to us</p>
    <h2 data-reveal class="i1">{emph(title)}</h2>
    <p class="lead" data-reveal>{text}</p>
    <div class="cta-row" data-reveal>
      <a class="big" href="tel:{PHONE_TEL}">{PHONE}</a>
      <a class="btn btn--solid" href="{contact}"{' rel="noopener"' if external else ''}>Send a message {icon('ext' if external else 'arrow')}</a>
      <a class="btn" href="/properties/#available">See what’s available</a>
    </div>
  </div>
</section>"""


def page_hero(label, h1, lead, trail):
    crumbs = "".join(f'<li><a href="{u}">{esc(n)}</a></li>' if i < len(trail) - 1 else f'<li aria-current="page">{esc(n)}</li>'
                     for i, (n, u) in enumerate(trail))
    return f"""<section class="page-hero on-ink">
  {logo_mark()}
  <div class="wrap">
    <ol class="crumbs">{crumbs}</ol>
    <p class="label">{label}</p>
    <h1>{split_lines(h1)}</h1>
    {f'<p class="lead">{lead}</p>' if lead else ''}
  </div>
</section>"""


# ---------------------------------------------------------------- pages
def home():
    n_units = len(ALL_UNITS)
    slides = [("561-south-main-street", "03-bedroom-tin-ceiling"), ("301-central-avenue", "11-bedroom-sunlit"),
              ("charlotte-square", "01-exterior-facade"), ("water-street", "07-lobby"), ("561-south-main-street", "02-studio-living")]
    slide_html, dots = "", ""
    for i, (s, pid) in enumerate(slides):
        p, prop = photo(s, pid), BY_SLUG[s]
        cap = esc(f'<a href="{prop_url(prop)}">{esc(prop["name"])}</a> · {esc(prop["city"])}')
        slide_html += (f'<div class="hero-slide{" is-active" if i == 0 else ""}" data-caption="{cap}">'
                       f'{img(s, p, "100vw", eager=i == 0, fit=2000)}</div>')
        dots += f'<button type="button" class="{"is-active" if i == 0 else ""}" aria-label="Show photo {i + 1}"></button>'
    first = BY_SLUG[slides[0][0]]

    band_a = [("biltmore", "01-lobby"), ("379-south-main-street", "02-living-room"), ("121-park-drive", "01-exterior"),
              ("301-central-avenue", "04-kitchen"), ("561-south-main-street", "06-gas-range"), ("379-south-main-street", "09-bedroom-green"),
              ("145-south-fitzhugh-street", "15-studio-bedroom"), ("water-street", "03-loft-mezzanine")]
    band_b = [("121-park-drive", "02-porch-view"), ("301-central-avenue", "08-bedroom-brick"), ("biltmore", "03-entrance"),
              ("379-south-main-street", "01-aerial"), ("145-south-fitzhugh-street", "09-kitchen-red-fridge"), ("561-south-main-street", "01-exterior"),
              ("181-st-paul-street", "01-exterior"), ("301-central-avenue", "12-shower-marble")]
    def band_sizes(s, pid):   # the band's height is clamp(220px, 32vw, 440px); width follows each photo's shape
        ar = photo(s, pid)["w"] / photo(s, pid)["h"]
        return f"(max-width: 687px) {round(220 * ar)}px, (max-width: 1375px) {32 * ar:.1f}vw, {round(440 * ar)}px"
    band = lambda xs: "".join(img(s, pid, band_sizes(s, pid), fit=960) for s, pid in xs)

    body = f"""<section class="hero on-ink" aria-label="Introduction">
  <div class="hero-media">{slide_html}</div>
  <div class="hero-dots">{dots}</div>
  <p class="hero-caption"><a href="{prop_url(first)}">{esc(first['name'])}</a> · {esc(first['city'])}</p>
  <div class="wrap hero-inner">
    <h1>{split_lines('An evolution|in *home*.')}</h1>
    <div class="hero-foot">
      <div>
        <p class="lead i2" data-rise>Apartments with character across Rochester, Syracuse and Geneva, New York, from a family-owned company that picks up the phone.</p>
        <div class="hero-actions"><a class="btn btn--solid" href="/properties/">Find a home {icon('arrow')}</a><a class="btn" href="/properties/#available">{n_units} available now</a></div>
      </div>
      <div class="hero-stats">
        <div class="stat"><b data-count="{len(PROPS)}">{len(PROPS)}</b><span>Properties</span></div>
        <div class="stat"><b data-count="3">3</b><span>Regions</span></div>
        <div class="stat"><b data-count="{n_units}">{n_units}</b><span>Available now</span></div>
        <div class="stat"><b data-count="{RENT_FROM}" data-pre="$">{money(RENT_FROM)}</b><span>Rents from</span></div>
      </div>
    </div>
  </div>
</section>
<nav class="index" aria-label="Our buildings">
  <div class="wrap">
    <p class="label" data-reveal>Our buildings</p>
    <div class="index-clip"><ul class="index-list" role="list">
      {building_index()}
    </ul></div>
  </div>
</nav>

<section class="section" id="regions">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Where we are</p><h2 data-reveal class="i1">Three cities, <em>one family.</em></h2></div>
      <p class="lead i2" data-reveal>Downtown lofts and East End classics in Rochester, a restored Victorian outside Syracuse, and houses above Seneca Lake in Geneva. Every one managed by the people who own it.</p>
    </div>
    {prop_chips('home-props')}
    {by_city()}
    {finder(featured_order(), 'home-props')}
  </div>
</section>

<section class="band ink" aria-label="Inside our homes">
  <div class="band-track band-track--a">{band(band_a)}</div>
  <div class="band-track band-track--b">{band(band_b)}</div>
</section>

<section class="section" id="available">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Available now</p><h2 data-reveal class="i1">{n_units} homes, <em>ready.</em></h2></div>
      <p class="lead i2" data-reveal>Studios from {money(RENT_FROM)} to three bedrooms above Seneca Lake. Pick one, press Apply, and our leasing team takes it from there.</p>
    </div>
    <div data-reveal>{unit_filters(ALL_UNITS)}{units_table(ALL_UNITS)}</div>
  </div>
</section>

<section class="section ink">
  <div class="wrap split">
    <div class="split-media">
      <div class="frame" data-reveal="clip">{img('biltmore', '01-lobby', '(max-width: 860px) 100vw, 45vw', fit=1600)}</div>
      <div class="frame frame--small i2" data-reveal="clip">{img('121-park-drive', '01-exterior', '(max-width: 860px) 46vw, 22vw', fit=960)}</div>
    </div>
    <div>
      <p class="label" data-reveal>About us</p>
      <h2 data-reveal class="i1">Small by design. <em>Hands-on</em> by nature.</h2>
      <p class="lead" data-reveal>Evolution24 Properties was founded in {FOUNDED} by a husband-and-wife duo with a passion for property management. What began as an Airbnb venture now spans apartment buildings and houses in Rochester, Syracuse and Geneva.</p>
      <p data-reveal>As a family-owned company we keep things approachable: real people, quick answers, and homes we would be happy to live in ourselves.</p>
      <ul class="facts" data-reveal>
        <li><b>{FOUNDED}</b><span>Founded</span></li>
        <li><b>Family</b><span>Owned and operated</span></li>
        <li><b>{len(PROPS)}</b><span>Properties</span></li>
        <li><b>3</b><span>Upstate regions</span></li>
      </ul>
      <a class="btn" href="/about-us/" data-reveal>Our story {icon('arrow')}</a>
    </div>
  </div>
</section>

<section class="section" id="residents">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Residents</p><h2 data-reveal class="i1">Everything in <em>one portal.</em></h2></div>
      <p class="lead i2" data-reveal>Pay rent, request maintenance and keep track of your lease through Tenant Web Access, any time of day.</p>
    </div>
    <div class="tiles">
      <a class="tile" href="{PORTAL}" rel="noopener" data-reveal>{icon('card')}<h3>Pay rent</h3><p>Pay online in the portal, or by check or money order. We don’t accept cash.</p></a>
      <a class="tile i1" href="{PORTAL}" rel="noopener" data-reveal>{icon('wrench')}<h3>Maintenance</h3><p>Submit a work order online. For an emergency, call your property manager right away.</p></a>
      <a class="tile i2" href="/faqs/" data-reveal>{icon('paw')}<h3>Pets welcome</h3><p>Up to two per home: ${PET_DEPOSIT} non-refundable deposit and ${PET_FEE} a month per pet.</p></a>
      <a class="tile i3" href="/faqs/" data-reveal>{icon('box')}<h3>Storage</h3><p>Extra storage at some properties. Ask when you apply.</p></a>
    </div>
  </div>
</section>
{cta_block()}"""
    desc = (f"Family-owned apartments in Rochester, Syracuse, Manlius and Geneva, NY. Studios to 3 bedrooms, "
            f"{n_units} available now from {money(RENT_FROM)} a month.")
    faq_graph = []
    italic = '<link rel="preload" href="/assets/fonts/instrument-serif-italic-latin.woff2" as="font" type="font/woff2" crossorigin>\n'
    return page(url="/", title="Apartments in Rochester, Syracuse & Geneva, NY | Evolution24", desc=desc, body=body,
                preload=(slides[0][0], photo(*slides[0])), graph=faq_graph, extra_head=italic)


# The big three lead the Properties page, in this order; the rest follow as in properties.json.
FEATURED = ("charlotte-square", "181-st-paul-street", "water-street")


def featured_order():
    return [BY_SLUG[s] for s in FEATURED] + [p for p in PROPS if p["slug"] not in FEATURED]


def prop_chips(group):
    """All, each city, Available now: the chips over a list of buildings and its map."""
    chips = [('all', 'All', len(PROPS))] + [(k, r["name"], sum(1 for p in PROPS if p["region"] == k)) for k, r in REGIONS.items()]
    chips.append(("available", "Available now", sum(1 for p in PROPS if p["units"])))
    html = "".join(f'<button class="chip" type="button" data-value="{k}" aria-pressed="{str(k == "all").lower()}">{esc(n)} <small>{c}</small></button>' for k, n, c in chips)
    return f'<div class="filters" data-filter-group="{group}" role="group" aria-label="Filter properties">{html}</div>'


def by_city():
    links = " · ".join(f'<a href="{city_url(k)}">{esc(r["name"])}</a>' for k, r in REGIONS.items())
    # The kinds of home renters search for, linked from the strongest pages (home, properties),
    # so the search pages are found and ranked: Search Console shows them getting impressions.
    rk = "rochester"
    kinds = " · ".join(f'<a href="{search_url(rk, s)}">{esc(words)}</a>' for s, words, _, _ in SEARCHES.get(rk, []))
    more = f'<p class="by-city">In Rochester: {kinds}</p>' if kinds else ""
    return f'<p class="by-city">By city: {links}</p>{more}'


def properties_index():
    order = featured_order()
    items = [{"@type": "ListItem", "position": i + 1, "url": SITE + prop_url(p), "name": p["name"]} for i, p in enumerate(order)]
    body = f"""{page_hero('Properties', f'{len(PROPS)} places|to call *home*.', f'Every Evolution24 property in Rochester, Syracuse, Manlius and Geneva. {len(ALL_UNITS)} apartments are available now, from {money(RENT_FROM)} a month.', [('Home', '/'), ('Properties', '/properties/')])}
<section class="section section--tight">
  <div class="wrap">
    <h2 class="sr-only">All properties</h2>
    {prop_chips('props')}
    {by_city()}
    {finder(order, 'props')}
  </div>
</section>
{commercial_block()}
<section class="section ink" id="available">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Available now</p><h2 data-reveal class="i1">{len(ALL_UNITS)} homes, <em>ready.</em></h2></div>
      <p class="lead" data-reveal>Sorted by rent. Press Apply on any apartment to ask for it; our leasing team sends the application.</p>
    </div>
    <div data-reveal>{unit_filters(ALL_UNITS, 'all-units')}{units_table(ALL_UNITS, group='all-units')}</div>
  </div>
</section>
{cta_block('Not seeing *the one?*', 'New apartments open up all the time. Tell us what you need, where and when, and we will let you know first.')}"""
    graph = [{"@type": "ItemList", "@id": f"{SITE}/properties/#list", "name": "Evolution24 properties", "numberOfItems": len(PROPS), "itemListElement": items}]
    # Region pre-filter from the home page's links (?region=geneva) — handled without inline script.
    return page(url="/properties/", title=f"Apartments for Rent: All {len(PROPS)} Properties | Evolution24",
                desc=f"Browse {len(PROPS)} Evolution24 apartment properties in Rochester, Syracuse, Manlius and Geneva, NY. {len(ALL_UNITS)} units available now from {money(RENT_FROM)}/mo.",
                body=body, graph=graph, page_type="CollectionPage", crumbs=[("Home", "/"), ("Properties", "/properties/")])


def choose(name, label, fid, options=None, first="Choose one", selected=""):
    """A select from one of LEAD_OPTIONS (or the options given), as (value, words)."""
    opts = "".join(f'<option value="{esc(v)}"{" selected" if v == selected else ""}>{esc(t)}</option>'
                   for v, t in (options if options is not None else LEAD_OPTIONS[name]))
    blank = f'<option value="">{esc(first)}</option>' if first else ""
    return f'<div class="field"><label for="{fid}">{label}</label><select id="{fid}" name="{name}">{blank}{opts}</select></div>'


def move_in_field(fid):
    """Moving in: as soon as possible, one of the next six months (main.js adds them,
    so they are always the coming ones), or later."""
    opts = [("asap", "As soon as possible"), ("later", "Later than that")]
    return (f'<div class="field"><label for="{fid}">Moving in</label><select id="{fid}" name="move_in" data-months>'
            f'<option value="">Choose one</option>' + "".join(f'<option value="{v}">{t}</option>' for v, t in opts) + '</select></div>')


ATTRIBUTION = "".join(f'<input type="hidden" name="{n}">' for n in ("ref", "utm_source", "utm_medium", "utm_campaign", "landing"))
HONEYPOT = '<div class="hp" aria-hidden="true"><label>Leave this empty <input name="website" tabindex="-1" autocomplete="off"></label></div>'


def enquiry_form(p):
    """A building's own enquiry form: the homes it has open to pick from, a tour by default,
    and everything landing on the building's tab of the lead sheet (api/inquiry.js)."""
    ph, ph_tel = leasing_phone(p)
    slug, n = p["slug"], len(p["units"])
    units = sorted(p["units"], key=lambda u: u["rent"])
    if n:
        interests = [(v, t) for v, t in LEAD_OPTIONS["interest"] if v not in ("waitlist", "commercial", "employer")]
        home = choose("unit", "Home you’d like to see", "q-unit", [(str(u["uid"]), unit_label(u)) for u in units], first="Any of them")
        lead = (f"Book a tour, ask about a home, or ask anything about {esc(p['name'])}. "
                "It goes straight to our leasing team.")
        submit, picked = "Send to the leasing team", "tour"
    else:
        interests = [(v, t) for v, t in LEAD_OPTIONS["interest"] if v not in ("commercial", "employer")]
        home = choose("bedrooms", "Bedrooms", "q-bedrooms")
        lead = (f"Nothing is open at {esc(p['name'])} today. Tell us what you are looking for and "
                "we will let you know as soon as something comes up.")
        submit, picked = "Join the waitlist", "waitlist"
    return f"""<section class="section" id="enquire" aria-labelledby="enquire-h">
  <div class="wrap contact-grid">
    <div>
      <p class="label" data-reveal>Talk to us</p>
      <h2 id="enquire-h" data-reveal class="i1">Ask about <em>{esc(p['name'])}.</em></h2>
      <p class="lead" data-reveal>{lead}</p>
      <p class="lead" data-reveal>Or call {"us" if p.get("phone") else "the office"}: <a href="tel:{ph_tel}">{ph}</a>.</p>
    </div>
    <div class="contact-main">
      <div class="form-flash" id="sent" tabindex="-1" role="status">
        <h2>Thank you<span class="flash-name"></span>. Your message is with our team.</h2>
        <p>A team member will reply soon, and you will get an email to say it arrived. For anything urgent, call <a href="tel:{ph_tel}">{ph}</a>.</p>
      </div>
      <div class="form-flash form-flash--error" id="not-sent" tabindex="-1" role="alert">
        <h2>Sorry, your message did not go through.</h2>
        <p>Please call us on <a href="tel:{ph_tel}">{ph}</a>, or email {emails_html()}.</p>
      </div>
      <form class="form" id="enquiry-form" data-lead action="/api/inquiry/" method="post" data-reveal>
        <input type="hidden" name="form" value="property"><input type="hidden" name="property" value="{slug}"><input type="hidden" name="page" value="{prop_url(p)}">
        <div class="field"><label for="q-first">First name</label><input id="q-first" name="first_name" autocomplete="given-name" maxlength="80" required></div>
        <div class="field"><label for="q-last">Last name</label><input id="q-last" name="last_name" autocomplete="family-name" maxlength="80" required></div>
        <div class="field"><label for="q-email">Email</label><input id="q-email" name="email" type="email" autocomplete="email" maxlength="160" required></div>
        <div class="field"><label for="q-phone">Phone</label><input id="q-phone" name="phone" type="tel" autocomplete="tel" maxlength="40"></div>
        {choose('interest', 'I’m interested in', 'q-interest', interests, first='', selected=picked)}
        {home}
        {move_in_field('q-move-in')}
        {choose('source', 'How did you hear about us?', 'q-source')}
        <div class="field field--full"><label for="q-message">Anything we should know?</label><textarea id="q-message" name="message" maxlength="2000"></textarea><span class="count" aria-live="polite"></span></div>
        {ATTRIBUTION}
        {HONEYPOT}
        <p class="form-note">Your message goes straight to our leasing team, who use it only to reply to you. <a href="/privacy/">Privacy</a>.</p>
        <div><button class="btn btn--solid" type="submit">{submit} {icon('arrow')}</button></div>
        <p class="form-status" role="status" aria-live="polite"></p>
      </form>
    </div>
  </div>
</section>"""


def property_page(p):
    slug, url = p["slug"], prop_url(p)
    photos = gallery_photos(slug)
    cover = photo(slug, p["cover"])
    n = len(p["units"])
    rf = prop_rent_from(p)
    region = REGIONS[p["region"]]["name"]
    # Every "contact us" on this page names the building, so the enquiry lands on its own tab of the
    # lead sheet instead of General. Charlotte Square's go to its own site, form and lead sheet.
    contact = CHARLOTTE_CONTACT if p.get("external") else "#enquire"
    trail = [("Home", "/"), ("Properties", "/properties/"), (region, city_url(p["region"])), (p["name"], url)]
    crumbs = "".join(f'<li><a href="{u}">{esc(nm)}</a></li>' if i < 3 else f'<li aria-current="page">{esc(nm)}</li>' for i, (nm, u) in enumerate(trail))
    pills = [f'<span>{esc(p["type"])}</span>', f'<span>{esc(p["area"])}</span>']
    if p.get("bedrooms"):
        pills.append(f'<span>{esc(p["bedrooms"])}</span>')
    if n:
        pills.insert(0, f'<span class="live">{n} available now</span>')
    if p.get("external"):
        actions = (f'<a class="btn btn--solid" href="{p["external"]}" rel="noopener">Visit {esc(p["name"])} {icon("ext")}</a>'
                   f'<a class="btn" href="tel:+1{re.sub(r"[^0-9]", "", p["leasing"]["phone"])}">Call leasing</a>')
    else:
        actions = (f'<a class="btn btn--solid" href="{apply_url(p)}" data-apply data-property="{slug}">Apply now {icon("arrow")}</a>'
                   + (f'<a class="btn" href="#units">See {n} available</a>' if n else f'<a class="btn" href="#enquire">Join the waitlist</a>'))

    # Gallery: up to five in a mosaic whose layout depends on how many there are;
    # every photo is one click away in the lightbox.
    shown = photos[:5]
    layout = {1: ["g-f"], 2: ["g-a", "g-b"], 3: ["g-a", "g-b", "g-f"], 4: ["g-a", "g-b", "g-h", "g-h"]}.get(len(shown), ["g-a", "g-b", "g-c", "g-c", "g-c"])
    tiles = ""
    for i, ph in enumerate(shown):
        more = f'<span class="more">+{len(photos) - 5} more</span>' if i == 4 and len(photos) > 5 else ""
        sizes = "(max-width: 700px) 100vw, 58vw" if i < 2 or layout[i] == "g-f" else "(max-width: 700px) 50vw, 34vw"
        tiles += f'<button type="button" data-index="{i}" aria-label="Open photo {i + 1} of {len(photos)}: {esc(ph["alt"])}" data-reveal="clip" class="{layout[i]} i{i % 4}">{img(slug, ph, sizes, alt="", fit=1600 if i < 2 else 960)}{more}</button>'
    gdata = json.dumps([lb_photo(slug, ph) for ph in photos], ensure_ascii=False).replace("</", "<\\/")

    facts = [("Address", esc(full_addr(p))), ("Type", esc(p["type"]))]
    if p.get("bedrooms"):
        facts.append(("Homes", esc(p["bedrooms"])))
    if p.get("rent_range"):
        facts.append(("Rent", f'{money(p["rent_range"][0])} – {money(p["rent_range"][1])} <small>(as of {fmt_date(p["rent_as_of"])})</small>'))
    elif rf:
        facts.append(("Rent", f"From {money(rf)} a month"))
    if p.get("leasing"):
        l = p["leasing"]
        facts.append(("Leasing", f'{esc(l["name"])}, <a href="tel:+1{re.sub(r"[^0-9]", "", l["phone"])}">{esc(l["phone"])}</a><br><small>{esc(l["hours"])}</small>'))
    else:
        ph, ph_tel = leasing_phone(p)
        facts.append(("Phone" if p.get("phone") else "Office", f'<a href="tel:{ph_tel}">{ph}</a>'))
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts)
    amen = "".join(f"<li>{esc(a)}</li>" for a in p["amenities"])

    if n:
        units = f"""<section class="section ink" id="units">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Available now</p><h2 data-reveal class="i1">{n} {'home' if n == 1 else 'homes'} at <em>{esc(p['name'])}.</em></h2></div>
      <p class="lead" data-reveal>Press Apply on an apartment and tell us a little about yourself; our leasing team sends the application. Questions first? Call {leasing_phone(p)[0]}.</p>
    </div>
    <div data-reveal>{units_table([(p, u) for u in sorted(p['units'], key=lambda u: u['rent'])], show_prop=False, group='p-units', contact=contact)}</div>
  </div>
</section>"""
    elif p.get("external"):
        units = f"""<section class="section ink" id="units"><div class="wrap split">
  <div><p class="label" data-reveal>Leasing</p><h2 data-reveal class="i1">{esc(p['name'])} has its <em>own home</em> online.</h2>
  <p class="lead" data-reveal>Floor plans, amenities, the neighborhood and tour requests live on the building’s own site. Leasing is {esc(p['leasing']['name'])}, {esc(p['leasing']['phone'])}, {esc(p['leasing']['hours'])}.</p>
  <a class="btn btn--solid" data-reveal href="{p['external']}" rel="noopener">Go to charlottesquareroc.com {icon('ext')}</a></div>
  <div class="split-media"><div class="frame" data-reveal="clip">{img(slug, '07-terrace', '(max-width: 860px) 100vw, 45vw')}</div></div>
</div></section>"""
    else:
        units = f"""<section class="section ink" id="units"><div class="wrap">
  <p class="label" data-reveal>Availability</p><h2 data-reveal class="i1">Fully leased, <em>for now.</em></h2>
  <p class="lead" data-reveal>{'No apartments are' if p.get('commercial') else 'Nothing is'} open at {esc(p['name'])} today. Tell us what you are looking for and we will let you know as soon as something comes up.</p>
  <div class="hero-actions" data-reveal><a class="btn btn--solid" href="#enquire">Join the waitlist {icon('arrow')}</a><a class="btn" href="/properties/#available">See what’s available elsewhere</a></div>
</div></section>"""

    # Commercial space the lease worksheet marks vacant (data/properties.json "commercial", from
    # scripts/availability.mjs): listed apart from the homes, never counted or filtered as one.
    shops = p.get("commercial") or []
    if shops:
        rows = "".join(f'''<tr><td data-k="Unit">{esc(c['unit'])}</td><td>Commercial space</td>
  <td data-k="">{f"{c['sqft']:,} sq ft" if c.get('sqft') else '—'}</td>
  <td class="u-rent">{money(c['rent'])}<small>/mo{f" + {esc(c['plus'])}" if c.get('plus') else ''}</small></td>
  <td class="u-act"><a class="btn" href="#enquire" aria-label="Ask about commercial unit {esc(c['unit'])} at {esc(p['name'])}">Ask about it {icon('arrow')}</a></td></tr>'''
                       for c in sorted(shops, key=lambda c: c['rent']))
        units += f"""<section class="section ink section--tight" id="commercial">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Commercial space</p><h2 data-reveal class="i1">For <em>business.</em></h2></div>
      <p class="lead" data-reveal>{'This space is' if len(shops) == 1 else 'These spaces are'} for commercial use, not a home. Ask us about it, or call {leasing_phone(p)[0]}.</p>
    </div>
    <div data-reveal><table class="units"><caption class="sr-only">Commercial space at {esc(p['name'])}</caption>
<thead><tr><th>Unit</th><th>Type</th><th>Size</th><th>Rent</th><th><span class="sr-only">Ask</span></th></tr></thead>
<tbody>{rows}</tbody></table></div>
  </div>
</section>"""

    if p.get("external"):
        main_act = f'<a class="btn btn--solid" href="{p["external"]}" rel="noopener">Visit site</a>'
        call = "+1" + re.sub(r"[^0-9]", "", p["leasing"]["phone"])
    else:
        main_act = (f'<a class="btn btn--solid" href="#units">See {n} available</a>' if n else
                    f'<a class="btn btn--solid" href="#enquire">Join the waitlist</a>')
        call = leasing_phone(p)[1]
    mbar = (f'<div class="m-bar" data-mbar aria-label="Quick actions for {esc(p["name"])}" role="region" inert>'
            f'<a class="btn" href="tel:{call}">{icon("phone")} Call</a>{main_act}</div>')
    others = [o for o in PROPS if o["region"] == p["region"] and o is not p][:3]
    if len(others) < 3:
        others += [o for o in PROPS if o["region"] != p["region"] and o["units"]][: 3 - len(others)]
    embed = f"https://maps.google.com/maps?q={maps_q(p)}&output=embed&z=15"
    body = f"""<section class="p-hero on-ink">
  {img(slug, cover, '100vw', eager=True, alt='', fit=2000)}
  <div class="wrap">
    <ol class="crumbs">{crumbs}</ol>
    <p class="label">{esc(p['city'])}, New York</p>
    <h1>{split_lines(esc(p['name']))}</h1>
    <p class="addr">{esc(full_addr(p))}</p>
    <div class="p-hero-row"><div class="p-pills">{''.join(pills)}</div><div class="hero-actions">{actions}</div></div>
  </div>
</section>
<section class="section">
  <div class="wrap p-intro">
    <div>
      <p class="label" data-reveal>The building</p>
      <p class="desc" data-reveal>{esc(p['desc'])}</p>
    </div>
    <aside class="p-side" data-reveal>
      <dl class="dl">{dl}</dl>
      {f'<ul class="amen">{amen}</ul>' if amen else ''}
    </aside>
  </div>
</section>
<section class="section section--tight" aria-label="Photos">
  <div class="wrap">
    <div class="section-head"><div><p class="label" data-reveal>Photos</p><h2 data-reveal class="i1">A look <em>inside.</em></h2></div>
    {f'<p><button class="btn" type="button" data-open-gallery>{icon("grid")} All {len(photos)} photos</button></p>' if len(photos) > 1 else ''}</div>
    <div class="gallery" data-gallery>{tiles}</div>
  </div>
</section>
{units}
{'' if p.get('external') else enquiry_form(p)}
<section class="section section--tight">
  <div class="wrap">
    <p class="label" data-reveal>Location</p>
    <div class="map-slot on-ink" data-map="{esc(embed)}" data-title="Map of {esc(full_addr(p))}" data-reveal>
      <div class="map-grid"></div>
      <div class="map-pin">{icon('pin')}<p>{esc(full_addr(p))}</p>
        <div class="hero-actions"><button class="btn" type="button">Show the map</button><a class="btn" href="https://www.google.com/maps/dir/?api=1&amp;destination={maps_q(p)}" rel="noopener">Directions {icon('ext')}</a></div>
      </div>
    </div>
  </div>
</section>
{commercial_block("building", p["slug"])}
<section class="section">
  <div class="wrap">
    <div class="section-head"><div><p class="label" data-reveal>Keep looking</p><h2 data-reveal class="i1">More <em>nearby.</em></h2></div>
    <p data-reveal><a class="link" href="{city_url(p['region'])}">All apartments in {esc(region)} {icon('arrow')}</a></p></div>
    <div class="cards">{''.join(card(o, i) for i, o in enumerate(others))}</div>
  </div>
</section>
{mbar}
{cta_block(contact=contact)}
{lightbox(f"Photos of {p['name']}")}
<script type="application/json" id="gallery-data">{gdata}</script>"""

    # Structured data: the building, its address, its photos, and what is open now.
    node = {
        "@type": "ApartmentComplex" if p["type"] in ("Apartment building", "Apartment community") else "Residence",
        "@id": SITE + url + "#property",
        "name": p["name"],
        "description": p["desc"],
        "url": p.get("external") or SITE + url,
        "address": {"@type": "PostalAddress", "streetAddress": p["street"], "addressLocality": p["city"], "addressRegion": "NY",
                    "postalCode": p["zip"], "addressCountry": "US"},
        "image": [SITE + src(slug, ph, ph["widths"][-1]) for ph in photos[:6]],
        "hasMap": f"https://www.google.com/maps/search/?api=1&query={maps_q(p)}",
        **({"geo": {"@type": "GeoCoordinates", "latitude": p["geo"][0], "longitude": p["geo"][1]}} if p.get("geo") else {}),
        "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": a, "value": True} for a in p["amenities"]],
        "containedInPlace": {"@type": "City", "name": f"{p['city']}, New York", "url": SITE + city_url(p["region"])},
        "provider": {"@id": f"{SITE}/#organization"},
    }
    if p["type"] == "Apartment community":
        node["numberOfAccommodationUnits"] = 72
        node["telephone"] = "+1-585-748-5588"
    elif p.get("phone"):
        node["telephone"] = "+1-" + re.sub(r"\D", "", p["phone"])[-10:-7] + "-" + re.sub(r"\D", "", p["phone"])[-7:-4] + "-" + re.sub(r"\D", "", p["phone"])[-4:]
    if n:
        node["numberOfAvailableAccommodationUnits"] = n
        node["containsPlace"] = [{"@type": "Apartment", "name": f"{p['name']} unit {u['unit']}",
                                  "numberOfBedrooms": u["beds"], "numberOfRooms": max(1, u["beds"] + 1),
                                  **({"numberOfBathroomsTotal": u["baths"]} if u.get("baths") else {}),
                                  **({"floorSize": {"@type": "QuantitativeValue", "value": u["sqft"], "unitCode": "FTK"}} if u.get("sqft") else {})}
                                 for u in p["units"]]
    if rf:
        hi = p["rent_range"][1] if p.get("rent_range") else max(u["rent"] for u in p["units"])
        node["priceRange"] = f"{money(rf)}–{money(hi)} per month" if hi != rf else f"{money(rf)} per month"
    title_bits = f"{p['name']} Apartments, {p['city']} NY"
    title = f"{title_bits} | Evolution24" if len(title_bits) < 44 else title_bits
    what = p.get("bedrooms", "Apartments").replace("–", " to ")
    where = f"{what} at {p['street']}, {p['city']}, NY."
    if not p["name"][0].isdigit():  # "Water Street: studios to 3 bedrooms at 168–176 North Water Street, …"
        where = f"{p['name']}: {what[0].lower()}{what[1:]} at {p['street']}, {p['city']}, NY."
    avail = f"{n} available now from {money(rf)} a month." if n else (f"Rents from {money(rf)} a month." if rf else "Fully leased; join the waitlist.")
    desc = fit(f"{where} {avail}", "Managed by Evolution24, a family-owned landlord.", "Photos, amenities and tours by appointment.", "Tours by appointment.")
    return page(url=url, title=title, desc=desc, body=body, graph=[node], crumbs=trail,
                og=og_for(slug, f"{p['name']}, {full_addr(p)}"), preload=(slug, cover),
                contact="/contact-us/" if p.get("external") else contact)


def city_page(key):
    r = REGIONS[key]
    # The big three lead here too, as on /properties/ (in Rochester, the same numbers on both maps).
    props = sorted((p for p in PROPS if p["region"] == key),
                   key=lambda p: FEATURED.index(p["slug"]) if p["slug"] in FEATURED else len(FEATURED))
    rows = [(p, u) for p, u in ALL_UNITS if p["region"] == key]
    url, name = city_url(key), r["name"]
    towns = sorted(dict.fromkeys(p["city"] for p in props), key=lambda c: -sum(1 for p in props if p["city"] == c))
    word = lambda n: ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine")[n - 1] if n < 10 else str(n)
    k, rf = len(rows), min((u["rent"] for _, u in rows), default=None)
    where = " and ".join(towns)
    lead = esc(f"{len(props)} Evolution24 {'property' if len(props) == 1 else 'properties'} in {where}, New York. "
               + (f"{k} {'apartment is' if k == 1 else 'apartments are'} available now, from {money(rf)} a month." if k else "All are leased right now; join the waitlist and we will call you first."))
    h1 = {"rochester": "Apartments in|*Rochester*, NY.", "syracuse": "Apartments in|*Syracuse* &amp; Manlius.",
          "geneva": "Apartments in|*Geneva*, NY."}[key]
    n = word(len(props)).capitalize()
    h2 = {"rochester": f"{n} addresses, *one city.*", "syracuse": f"{n} houses, *{word(len(towns))} towns.*",
          "geneva": f"{n} houses *by the lake.*"}[key]
    places = "".join(f'<li><a href="{prop_url(p)}"><strong>{esc(p["name"])}</strong></a><span>{esc(p["street"])} · {esc(p["area"])}</span></li>' for p in props)
    if rows:
        avail = f"""<section class="section ink" id="available">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Available now</p><h2 data-reveal class="i1">{k} {'home' if k == 1 else 'homes'} in <em>{esc(name)}.</em></h2></div>
      <p class="lead" data-reveal>Sorted by rent. Press Apply on any apartment to ask for it; our leasing team sends the application.</p>
    </div>
    <div data-reveal>{unit_filters(rows, 'city-units')}{units_table(rows, group='city-units')}</div>
  </div>
</section>"""
    else:
        avail = f"""<section class="section ink" id="available"><div class="wrap">
  <p class="label" data-reveal>Availability</p><h2 data-reveal class="i1">Fully leased, <em>for now.</em></h2>
  <p class="lead" data-reveal>Nothing is open in {esc(name)} today. Tell us what you are looking for and we will let you know as soon as something comes up.</p>
  <div class="hero-actions" data-reveal><a class="btn btn--solid" href="/contact-us/?interest=waitlist">Join the waitlist {icon('arrow')}</a><a class="btn" href="/properties/#available">See what’s available elsewhere</a></div>
</div></section>"""
    faqs = [(f"How many apartments are available in {name} right now?",
             (f"{k}, as listed on {fmt_date(UNITS_AS_OF)}: " + "; ".join(f"{len([u for q, u in rows if q is p])} at {p['name']}" for p in props if any(q is p for q, _ in rows))
              + ". Availability changes often, and our leasing team confirms the current rent and move-in date.") if k else
             f"None are listed as of {fmt_date(UNITS_AS_OF)}. Join the waitlist and we will let you know when something opens."),
            (f"Where are Evolution24’s {name} apartments?",
             "; ".join(f"{p['name']}, {p['street']}, {p['city']} ({p['area']})" for p in props) + "."),
            ("Can I bring a pet?", f"Yes: up to two pets per home, with a ${PET_DEPOSIT} non-refundable deposit and ${PET_FEE} a month per pet."),
            ("How do I apply?", f"Choose an apartment and press Apply. It opens a short form for that home, and our leasing team gets back to you with the application. Questions first? Call {PHONE}.")]
    faq_html = "".join(f'<details data-reveal><summary>{esc(q)}<span class="pm" aria-hidden="true"></span></summary><div class="ans"><p>{esc(a)}</p></div></details>' for q, a in faqs)
    body = f"""{page_hero(f"{esc(name)}, New York", h1, lead, [('Home', '/'), ('Properties', '/properties/'), (name, url)])}
<section class="section section--tight">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Our buildings</p><h2 data-reveal class="i1">{emph(h2)}</h2></div>
      <p class="lead" data-reveal>{esc(r['blurb'])}</p>
    </div>
    {finder(props, 'city-props')}
  </div>
</section>
{avail}
<section class="section">
  <div class="wrap p-intro">
    <div>
      <p class="label" data-reveal>Where they are</p>
      <h2 data-reveal class="i1">Every address <em>in {esc(name)}.</em></h2>
      <ul class="places" data-reveal>{places}</ul>
      {search_links(key)}
      {f'<p class="by-city" lang="es">¿Prefiere español? <a href="{ES_URL}" hreflang="es">Apartamentos en Rochester, en español</a></p>' if key == "rochester" else ""}
    </div>
    <div>
      <p class="label" data-reveal>Questions</p>
      <div class="faq">{faq_html}</div>
    </div>
  </div>
</section>
{cta_block(f"Find your place in *{esc(name)}*.")}"""
    items = [{"@type": "ListItem", "position": i + 1, "url": SITE + prop_url(p), "name": p["name"]} for i, p in enumerate(props)]
    graph = [{"@type": "ItemList", "@id": f"{SITE}{url}#list", "name": f"Evolution24 apartments in {name}", "numberOfItems": len(props), "itemListElement": items},
             {"@type": "FAQPage", "@id": f"{SITE}{url}#faq", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}]
    title = f"Apartments for Rent in {name}, NY | Evolution24"
    desc = fit(f"{k} {'apartment' if k == 1 else 'apartments'} for rent in {name}, NY, from {money(rf)} a month." if k
               else f"Apartments in {name}, NY, from a family-owned landlord.",
               r["blurb"], " and ".join(f"{p['street']} in {p['city']}" for p in props) + ".", "Family-owned; tours by appointment.")
    alts = (("en-US", url), ("es-US", ES_URL), ("x-default", url)) if key == "rochester" else ()
    return page(url=url, title=title, desc=desc, body=body, graph=graph, page_type="CollectionPage",
                crumbs=[("Home", "/"), ("Properties", "/properties/"), (name, url)],
                og=og_for(f"city-{key}", f"Evolution24 apartments in {name}, New York"), preload=None, alternates=alts)


# ---------------------------------------------------------------- en español
# Rochester's page in Spanish: Search Console showed "apartamentos en rochester" and its kin
# with impressions and no page of ours in Spanish. Body copy only; the chrome stays English.
ES_URL = "/es/apartamentos/rochester-ny/"
ES_MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
ES_BUILDINGS = {
    "301-central-avenue": ("Centro de Rochester", "Apartamentos completamente renovados de 1 y 2 habitaciones, amueblados o sin amueblar, con lavadora y secadora en el apartamento, lavaplatos y aire acondicionado central."),
    "145-south-fitzhugh-street": ("Justo afuera del centro", "Estudios y apartamentos de 1 habitación en una calle tranquila, cerca de tiendas, restaurantes, escuelas y hospitales. Estacionamiento fuera de la calle y lavandería en el edificio."),
    "water-street": ("Centro de Rochester", "Lofts renovados en dos edificios de ladrillo rojo en North Water Street, a pasos de Main Street y del río Genesee. Techos altos, ventanales, ascensor, gimnasio y lavandería en el edificio."),
    "biltmore": ("East End", "Un edificio clásico en Alexander Street con un vestíbulo restaurado. Estudios amueblados con WiFi y electrodomésticos incluidos, y se aceptan mascotas."),
    "181-st-paul-street": ("Centro de Rochester", "Lofts en un edificio de ladrillo de siete pisos en St. Paul Street: ventanas altas, pisos de madera y ladrillo pintado, cerca del río y del corazón de la ciudad."),
    "charlotte-square": ("East End", "Apartamentos de lujo de 1 a 3 habitaciones en un edificio nuevo, con terraza o balcón privado, lavadora y secadora, gimnasio, salón comunitario y garaje."),
}


def es_date(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day} de {ES_MONTHS[d.month - 1]} de {d.year}"


def es_kind(u):
    b = u["beds"]
    k = "Estudio" if b == 0 else "1 habitación" if b == 1 else f"{b} habitaciones"
    return k + (" · Amueblado" if furnished_unit(u) else "")


def spanish_page():
    key = "rochester"
    url = ES_URL
    props = sorted((p for p in PROPS if p["region"] == key),
                   key=lambda p: FEATURED.index(p["slug"]) if p["slug"] in FEATURED else len(FEATURED))
    rows = [(p, u) for p, u in ALL_UNITS if p["region"] == key]
    k, rf = len(rows), min((u["rent"] for _, u in rows), default=None)
    trail = [("Inicio", "/"), ("Rochester", city_url(key)), ("En español", url)]
    lead = (f"{k} {'apartamento disponible' if k == 1 else 'apartamentos disponibles'} ahora, desde {money(rf)} al mes. "
            "Estudios, lofts y apartamentos de 1 a 3 habitaciones en el centro y el East End, de una empresa familiar.") if k else \
           "Estudios, lofts y apartamentos de 1 a 3 habitaciones en el centro y el East End, de una empresa familiar."
    cards = ""
    for p in props:
        area, text = ES_BUILDINGS.get(p["slug"], (p["area"], ""))
        n = sum(1 for q, _ in rows if q is p)
        if p.get("external"):
            status, href, rel = "Vea la disponibilidad en su sitio", CS_AVAILABILITY, ' rel="noopener"'
        else:
            status, href, rel = (f"{n} disponible{'s' if n != 1 else ''} ahora" if n else "Lista de espera"), prop_url(p), ""
        cards += (f'<li><a href="{href}"{rel}><strong>{esc(p["name"])}</strong></a>'
                  f'<span>{esc(p["street"])} · {esc(area)} · {esc(status)}</span>'
                  f'{f"<span>{esc(text)}</span>" if text else ""}</li>')
    trs = "".join(f"""<tr data-tags="{unit_tag(u)} {p['region']}">
  <td class="u-prop"><a href="{prop_url(p)}">{esc(p["name"])}</a><small>{esc(p["city"])}</small></td><td data-k="Unidad">{esc(u["unit"])}</td><td>{es_kind(u)}</td>
  <td data-k="">{f'{u["sqft"]:,} pies²' if u.get("sqft") else "—"}</td>
  <td class="u-rent">{money(u['rent'])}<small>/mes</small></td>
  <td class="u-act"><a class="btn" href="{apply_url(p, u)}" aria-label="Solicitar la unidad {esc(u['unit'])} en {esc(p['name'])}">Solicitar {icon('arrow')}</a></td>
</tr>""" for p, u in rows)
    if rows:
        avail = f"""<section class="section ink" id="available">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Disponibles ahora</p><h2 data-reveal class="i1">{k} {'hogar' if k == 1 else 'hogares'} en <em>Rochester.</em></h2></div>
      <p class="lead" data-reveal>Ordenados por renta. Presione Solicitar en cualquier apartamento y nuestro equipo le enviará la solicitud.</p>
    </div>
    <div data-reveal><table class="units">
<caption>Disponibilidad y rentas al {es_date(UNITS_AS_OF)}. Nuestro equipo confirma la renta y la fecha de mudanza.</caption>
<thead><tr><th>Edificio</th><th>Unidad</th><th>Tipo</th><th>Tamaño</th><th>Renta</th><th><span class="sr-only">Solicitar</span></th></tr></thead>
<tbody>{trs}</tbody></table></div>
  </div>
</section>"""
    else:
        avail = f"""<section class="section ink" id="available"><div class="wrap">
  <p class="label" data-reveal>Disponibilidad</p><h2 data-reveal class="i1">Todo rentado, <em>por ahora.</em></h2>
  <p class="lead" data-reveal>Hoy no hay apartamentos libres en Rochester. Únase a la lista de espera y le avisamos en cuanto se abra uno.</p>
</div></section>"""
    faqs = [("¿Cuántos apartamentos hay disponibles en Rochester?",
             (f"{k}, al {es_date(UNITS_AS_OF)}, desde {money(rf)} al mes. La disponibilidad cambia a menudo; nuestro equipo confirma la renta y la fecha de mudanza."
              if k else f"Ninguno al {es_date(UNITS_AS_OF)}. Únase a la lista de espera y le avisamos cuando se abra uno.")),
            ("¿Dónde están los apartamentos?",
             "; ".join(f"{p['name']}, {p['street']} ({ES_BUILDINGS.get(p['slug'], (p['area'],))[0]})" for p in props) + "."),
            ("¿Puedo tener mascotas?",
             f"Sí: hasta dos mascotas por hogar, con un depósito no reembolsable de ${PET_DEPOSIT} y ${PET_FEE} al mes por mascota. Charlotte Square tiene sus propias reglas."),
            ("¿Cómo hago la solicitud?",
             f"Elija un apartamento y presione Solicitar. Se abre un formulario corto (en inglés) y nuestro equipo le responde con la solicitud y los próximos pasos. También puede llamarnos al {PHONE}.")]
    faq_html = "".join(f'<details data-reveal><summary>{esc(q)}<span class="pm" aria-hidden="true"></span></summary><div class="ans"><p>{esc(a)}</p></div></details>' for q, a in faqs)
    body = f"""{page_hero('Rochester, Nueva York', 'Apartamentos en|*Rochester*, NY.', esc(lead), trail)}
{avail}
<section class="section">
  <div class="wrap p-intro">
    <div>
      <p class="label" data-reveal>Nuestros edificios</p>
      <h2 data-reveal class="i1">Cada dirección <em>en Rochester.</em></h2>
      <ul class="places" data-reveal>{cards}</ul>
      <p class="by-city" lang="en">In English: <a href="{city_url(key)}" hreflang="en">Apartments in Rochester, NY</a></p>
    </div>
    <div>
      <p class="label" data-reveal>Preguntas</p>
      <div class="faq">{faq_html}</div>
    </div>
  </div>
</section>
<section class="section cta ink">
  {logo_mark()}
  <div class="wrap cta-inner">
    <p class="label" data-reveal>Hable con nosotros</p>
    <h2 data-reveal class="i1">Encuentre su <em>hogar.</em></h2>
    <p class="lead" data-reveal>Llame a la oficina o envíenos un mensaje para una visita, un apartamento o una solicitud. Somos un equipo pequeño y respondemos.</p>
    <div class="cta-row" data-reveal>
      <a class="big" href="tel:{PHONE_TEL}">{PHONE}</a>
      <a class="btn btn--solid" href="/contact-us/">Enviar un mensaje {icon('arrow')}</a>
    </div>
  </div>
</section>"""
    items = [{"@type": "ListItem", "position": i + 1, "url": SITE + prop_url(p), "name": p["name"]} for i, p in enumerate(props)]
    graph = [{"@type": "ItemList", "@id": f"{SITE}{url}#list", "name": "Apartamentos de Evolution24 en Rochester", "numberOfItems": len(props), "itemListElement": items},
             {"@type": "FAQPage", "@id": f"{SITE}{url}#faq", "inLanguage": "es-US",
              "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}]
    title = "Apartamentos en Renta en Rochester, NY | Evolution24"
    desc = fit(f"{k} apartamentos en renta en Rochester, NY, desde {money(rf)} al mes." if k else "Apartamentos en renta en Rochester, NY.",
               "Estudios, lofts y de 1 a 3 habitaciones en el centro y el East End.", f"Llame al {PHONE}.")
    return page(url=url, title=title, desc=desc, body=body, graph=graph, page_type="CollectionPage", crumbs=trail,
                og=og_for(f"city-{key}", "Apartamentos de Evolution24 en Rochester, Nueva York"), lang="es",
                alternates=(("en-US", city_url(key)), ("es-US", url), ("x-default", city_url(key))))


def about():
    stops = "".join(f'<div class="stop"><h3>{esc(r["name"])}</h3><p>{esc(r["blurb"])}</p></div>' for r in REGIONS.values())
    body = f"""{page_hero('About us', 'An evolution|in *home*.', f'Founded in {FOUNDED} by a husband-and-wife duo with a passion for property management.', [('Home', '/'), ('About us', '/about-us/')])}
<section class="section">
  <div class="wrap split">
    <div>
      <p class="label" data-reveal>Our story</p>
      <h2 data-reveal class="i1">From one rental to <em>{len(PROPS)} properties.</em></h2>
      <p class="lead" data-reveal>Evolution24 Properties began as an Airbnb venture. It grew into a portfolio of apartment buildings and houses across the Syracuse, Rochester and Geneva areas.</p>
      <p data-reveal>As a family-owned organization we are committed to a hands-on, approachable management style, and to going above and beyond on communication and service for our residents. We renovate with care, keep what makes an old building special, and answer when you call.</p>
    </div>
    <div class="split-media">
      <div class="frame" data-reveal="clip">{img('379-south-main-street', '02-living-room', '(max-width: 860px) 100vw, 45vw')}</div>
      <div class="frame frame--small i2" data-reveal="clip">{img('water-street', '01-exterior', '(max-width: 860px) 46vw, 22vw')}</div>
    </div>
  </div>
</section>
<section class="section ink">
  <div class="wrap">
    <p class="label" data-reveal>Where we are</p>
    <h2 data-reveal class="i1">Rochester, Syracuse <em>and Geneva.</em></h2>
    <div class="route">{stops}</div>
  </div>
</section>
<section class="section">
  <div class="wrap">
    <div class="section-head"><div><p class="label" data-reveal>How we work</p><h2 data-reveal class="i1">What you can <em>expect.</em></h2></div></div>
    <div class="tiles">
      <div class="tile" data-reveal>{icon('phone')}<h3>Real people</h3><p>You deal with the owners and a small team, not a call center.</p></div>
      <div class="tile i1" data-reveal>{icon('wrench')}<h3>Quick repairs</h3><p>Work orders go straight to us through the resident portal.</p></div>
      <div class="tile i2" data-reveal>{icon('key')}<h3>Cared-for homes</h3><p>Fully renovated apartments that keep their original character.</p></div>
      <div class="tile i3" data-reveal>{icon('paw')}<h3>Pet friendly</h3><p>Up to two pets per home, with a clear, simple pet policy.</p></div>
    </div>
  </div>
</section>
{cta_block()}"""
    return page(url="/about-us/", title="About Evolution24 Properties | Family-Owned, Upstate NY",
                desc=f"Evolution24 Properties is a family-owned property manager founded in {FOUNDED}, with apartments in Rochester, Syracuse, Manlius and Geneva, New York.",
                body=body, page_type="AboutPage", crumbs=[("Home", "/"), ("About us", "/about-us/")])


# Open jobs (data/jobs.json): each a section of /careers/ and a JobPosting for Google's job search.
# Commercial space for /commercial/: what the lease worksheet marks vacant (each building's "commercial", written
# by scripts/availability.mjs, with its rent), told the way data/commercial.json describes it where it has an
# entry for that building and unit (photos, features, words). A space the worksheet no longer lists leaves the
# page by itself; one with no entry gets a plain listing from its building's facts and photos.
def _commercial():
    curated = json.loads((ROOT / "data" / "commercial.json").read_text())["spaces"]
    out = []
    for p in PROPS:
        for c in p.get("commercial") or []:
            unit = str(c["unit"])
            mine = next((x for x in curated if x["property"] == p["slug"] and str(x.get("unit")) == unit), None)
            if mine:
                out.append({**mine, **{k: c[k] for k in ("rent", "plus", "sqft") if c.get(k)}, "unit": unit})
                continue
            out.append({"slug": f"{p['slug']}-commercial-{unit.lower()}", "property": p["slug"], "unit": unit,
                        "photos": p["slug"],   # the building from outside only: its apartments are not the space
                        "photo_ids": [ph["id"] for ph in PHOTOS[p["slug"]] if not ph["thumb"]
                                      and re.search(r"exterior|facade|aerial|entrance|street", ph["id"])][:2] or [p["cover"]],
                        "title": "Commercial space", "where": f"Unit {unit}",
                        "summary": (f"{c['sqft']:,} square feet" if c.get("sqft") else "Commercial space")
                                   + f" at {p['name']}, in {p['area']}. Ask us for photos, the floor plan and a viewing.",
                        "features": [], "uses": [], "posted": DATA.get("units_as_of") or dt.date.today().isoformat(),
                        **{k: c[k] for k in ("rent", "plus", "sqft") if c.get(k)}})
    return out


def cx_pics(c):
    """A space's photos: the ones it names, else its whole photo folder."""
    if c.get("photo_ids"):
        return [photo(c["photos"], i) for i in c["photo_ids"]]
    return [ph for ph in PHOTOS[c["photos"]] if not ph["thumb"]]


def cx_terms(c):
    """'1,915 sq ft · $2,550/mo + taxes', or the call-us line when the worksheet has no rent."""
    bits = ([f"{c['sqft']:,} sq ft"] if c.get("sqft") else []) + \
           ([f"{money(c['rent'])}/mo" + (f" + {esc(c['plus'])}" if c.get("plus") else "")] if c.get("rent") else [])
    return " · ".join(bits) if bits else "Call us for the floor plan and terms"


COMMERCIAL = _commercial()
JOBS = [j for j in json.loads((ROOT / "data" / "jobs.json").read_text())["jobs"]
        if dt.date.fromisoformat(j["until"]) >= dt.date.today()]


def careers():
    posts, graph = "", []
    for j in JOBS:
        c = j["contact"]
        tel = "+1" + re.sub(r"\D", "", c["phone"])
        subject = f"{j['title']} at Evolution24"
        mail = f"mailto:{c['email']}?subject={subject.replace(' ', '%20')}"
        lis = lambda xs: "".join(f"<li>{esc(x)}</li>" for x in xs)
        posts += f"""<section class="section job" id="{j['slug']}">
  <div class="wrap">
    <div class="job-head">
      <div>
        <p class="label" data-reveal>Now hiring · {esc(j['type'])}</p>
        <h2 data-reveal class="i1">{esc(j['title'])}</h2>
        <p class="lead" data-reveal>{esc(j['summary'])}</p>
      </div>
      <dl class="job-facts" data-reveal>
        <div><dt>Hours</dt><dd>{esc(j['type'])}</dd></div>
        <div><dt>Where</dt><dd>{esc(j['where'])}</dd></div>
        <div><dt>Pay</dt><dd>Based on experience: ask {esc(c['short'])}</dd></div>
        <div><dt>Posted</dt><dd>{fmt_date(j['posted'])}</dd></div>
      </dl>
    </div>
    <div class="job-cols">
      <div data-reveal><h3>What you will do</h3><ul class="job-list">{lis(j['do'])}</ul></div>
      <div data-reveal class="i1"><h3>What you bring</h3><ul class="job-list">{lis(j['bring'])}</ul></div>
    </div>
    <div class="job-ask" data-reveal>
      {icon('wrench')}
      <div><h3>Interested? Talk to {esc(c['short'])}.</h3>
        <p>{esc(c['name'])} has the details: the hours, the pay and what a week looks like. Call, or email a few lines about your experience.</p></div>
      <div class="job-acts"><a class="btn btn--solid" href="tel:{tel}">{icon('phone')} Call {esc(c['phone'])}</a>
        <a class="btn" href="{esc(mail)}">{icon('mail')} Email {esc(c['short'])}</a></div>
    </div>
    {share_bar(f"{SITE}/careers/", f"Now hiring: {j['title']} at Evolution24", f"Evolution24 Properties is hiring a {j['type'].lower()} {j['title'].lower()} in Rochester, NY. Thought of you:")}
  </div>
</section>"""
        graph.append({"@type": "JobPosting", "@id": f"{SITE}/careers/#{j['slug']}", "title": j["title"],
                      "description": f"<p>{j['summary']}</p><p>What you will do:</p><ul>{lis(j['do'])}</ul><p>What you bring:</p><ul>{lis(j['bring'])}</ul><p>Contact {c['name']}, {c['phone']}, {c['email']}.</p>",
                      "datePosted": j["posted"], "validThrough": j["until"] + "T23:59:59-05:00", "employmentType": j["schema_type"],
                      "hiringOrganization": {"@type": "Organization", "name": NAME, "sameAs": f"{SITE}/",
                                             "logo": f"{SITE}/assets/img/logo-512.png"}, "directApply": False,
                      "jobLocation": {"@type": "Place", "address": {"@type": "PostalAddress", "streetAddress": OFFICE["street"],
                                      "addressLocality": OFFICE["city"], "addressRegion": OFFICE["region"], "postalCode": OFFICE["zip"], "addressCountry": "US"}}})
    if not posts:
        posts = f"""<section class="section"><div class="wrap"><h2 data-reveal>No openings <em>right now.</em></h2>
<p class="lead" data-reveal>We are a small team and we hire rarely, but we like to hear from good people. Call <a href="tel:{PHONE_TEL}">{PHONE}</a> or email {emails_html()}.</p></div></section>"""
    n = len(JOBS)
    lead = ("A small, family-owned team looking after apartments across Rochester, Syracuse and Geneva. "
            + (f"{'One role is' if n == 1 else f'{n} roles are'} open now." if n else "Nothing is open right now."))
    body = f"""{page_hero('Careers', 'Work with|*us.*', lead, [('Home', '/'), ('Careers', '/careers/')])}
{posts}
<section class="section ink">
  <div class="wrap">
    <div class="section-head"><div><p class="label" data-reveal>Why here</p><h2 data-reveal class="i1">Small team, <em>real work.</em></h2></div></div>
    <div class="tiles">
      <div class="tile" data-reveal>{icon('key')}<h3>Buildings with character</h3><p>Renovated lofts, classic East End buildings and Victorian houses, not cookie-cutter units.</p></div>
      <div class="tile i1" data-reveal>{icon('phone')}<h3>The owners, directly</h3><p>You work with the family who own the buildings, not layers of management.</p></div>
      <div class="tile i2" data-reveal>{icon('wrench')}<h3>Work that shows</h3><p>Every repair and every turned apartment is a home someone moves into.</p></div>
    </div>
  </div>
</section>
<section class="section section--tight"><div class="wrap"><p class="eho-line">{EHO} {NAME} is an equal opportunity employer.</p></div></section>"""
    title = f"Now Hiring: {JOBS[0]['title']}, Rochester NY | Evolution24" if n == 1 else "Careers | Evolution24 Properties"
    desc = (f"Now hiring: {', '.join(j['title'] + ' (' + j['type'].lower() + ')' for j in JOBS)} with Evolution24 Properties, "
            "a family-owned property manager in Rochester, NY." if n else "Careers at Evolution24 Properties, a family-owned property manager in Rochester, Syracuse and Geneva, NY.")
    return page(url="/careers/", title=title, desc=fit(desc), body=body, graph=graph, crumbs=[("Home", "/"), ("Careers", "/careers/")],
                og=og_for("careers", f"Now hiring at {NAME}" if n else f"Careers at {NAME}"))


def commercial_block(where="properties", slug=None):
    """A band that points to /commercial/ while a space is open: on the Properties page,
    and on the page of the building the space is in (slug)."""
    mine = [c for c in COMMERCIAL if slug is None or c["property"] == slug]
    if not mine:
        return ""
    c = mine[0]
    b = next(p for p in PROPS if p["slug"] == c["property"])
    head = (f"Also at {esc(b['name'])}: <em>space for business.</em>" if where == "building"
            else "Space for <em>business</em>, too.")
    lead = (f"A {esc(c['title'].lower())} below the apartments. {esc(c['where'])}. {cx_terms(c)}." if where == "building"
            else f"{esc(c['title'])} at {esc(b['name'])}, {esc(b['city'])}. {esc(c['where'])}. {cx_terms(c)}."
            + (f" {len(COMMERCIAL) - 1} more space{'s' if len(COMMERCIAL) > 2 else ''} on the page." if len(COMMERCIAL) > 1 else ""))
    ph = cx_pics(c)[0]
    return f"""<section class="section section--tight">
  <div class="wrap">
    <a class="cx-band" href="/commercial/#{c['slug']}" data-reveal>
      <span class="cx-band-pic">{img(c['photos'], ph['id'], '(max-width: 760px) 100vw, 40vw', alt='', fit=960)}</span>
      <span class="cx-band-tx"><span class="label">Commercial · for lease</span><span class="cx-band-h">{head}</span><span class="cx-band-p">{lead}</span>
      <span class="link">See the space {icon('arrow')}</span></span>
    </a>
  </div>
</section>"""


def commercial():
    posts, graph, gallery = "", [], []
    for c in COMMERCIAL:
        b = next(p for p in PROPS if p["slug"] == c["property"])
        pics = cx_pics(c)
        first = len(gallery)
        gallery += [lb_photo(c["photos"], ph) for ph in pics]
        tiles = "".join(
            f'<button type="button" data-index="{first + i}" aria-label="Open photo {i + 1} of {len(pics)}: {esc(ph["alt"])}" class="cx-pic{" cx-pic--main" if i == 0 else ""}" data-reveal="clip">'
            f'{img(c["photos"], ph["id"], "(max-width: 860px) 100vw, 60vw" if i == 0 else "(max-width: 860px) 100vw, 40vw", alt="", fit=1600 if i == 0 else 960)}</button>'
            for i, ph in enumerate(pics))
        feats = "".join(f"<li>{esc(x)}</li>" for x in c["features"]) or \
            f"<li>{esc(c['where'])} at {esc(b['name'])}</li><li>Photos, the floor plan and a viewing on request</li>"
        around = c.get("around") or [f"{b['name']} is our own building, so you deal with the owners directly", f"{b['area']}"]
        uses = "".join(f"<span>{esc(u)}</span>" for u in c.get("uses", []))
        posts += f"""<section class="section cx" id="{c['slug']}">
  <div class="wrap">
    <div class="cx-pics" data-gallery>{tiles}</div>
    <div class="job-head">
      <div>
        <p class="label" data-reveal>For lease · {esc(b['area'])}</p>
        <h2 data-reveal class="i1">{esc(c['title'])}{'' if c.get('features') else ' ' + esc(c['unit'])}, <em>{esc(b['name'])}.</em></h2>
        <p class="lead" data-reveal>{esc(c['summary'])}</p>
        {f'<p class="cx-uses" data-reveal>{uses}</p>' if uses else ''}
      </div>
      <dl class="job-facts" data-reveal>
        <div><dt>Address</dt><dd>{esc(full_addr(b))}</dd></div>
        <div><dt>Where</dt><dd>{esc(c['where'])}</dd></div>
        <div><dt>Size and rent</dt><dd>{cx_terms(c)}</dd></div>
        <div><dt>Viewings</dt><dd>By appointment: <a href="tel:{PHONE_TEL}">{PHONE}</a></dd></div>
      </dl>
    </div>
    <div class="job-cols">
      <div data-reveal><h3>The space</h3><ul class="job-list">{feats}</ul></div>
      <div data-reveal class="i1"><h3>Upstairs and around</h3><ul class="job-list">
        {"".join(f"<li>{esc(x)}</li>" for x in around)}
        <li>Apartments above: <a href="{prop_url(b)}">see {esc(b['name'])}</a></li>
      </ul></div>
    </div>
    {share_bar(f"{SITE}/commercial/", f"For lease: {c['title'].lower()} at {b['name']}, Rochester", f"Commercial space for lease at {b['name']}, Rochester NY: {c['title'].lower()}, {c['where'].lower()}.", heading="Know a business that needs a home? <em>Pass it on.</em>", campaign="commercial")}
  </div>
</section>"""
        graph.append({"@type": "RealEstateListing", "@id": f"{SITE}/commercial/#{c['slug']}", "name": f"{c['title']}, {b['name']}",
                      "url": f"{SITE}/commercial/#{c['slug']}", "datePosted": c["posted"], "description": c["summary"],
                      "image": [SITE + src(c["photos"], ph, ph["widths"][-1]) for ph in pics],
                      **({"priceSpecification": {"@type": "UnitPriceSpecification", "price": c["rent"], "priceCurrency": "USD",
                                                 "unitText": "MONTH"}} if c.get("rent") else {}),
                      "offers": {"@type": "Offer", "businessFunction": "http://purl.org/goodrelations/v1#LeaseOut",
                                 "availability": "https://schema.org/InStock", "seller": {"@id": f"{SITE}/#organization"}},
                      "about": {"@type": "Place", "name": f"{b['name']}, ground floor",
                                "address": {"@type": "PostalAddress", "streetAddress": b["street"], "addressLocality": b["city"],
                                            "addressRegion": "NY", "postalCode": b["zip"], "addressCountry": "US"},
                                "geo": {"@type": "GeoCoordinates", "latitude": b["geo"][0], "longitude": b["geo"][1]}}})
    if not posts:
        posts = f"""<section class="section"><div class="wrap"><h2 data-reveal>Nothing open <em>right now.</em></h2>
<p class="lead" data-reveal>Our commercial spaces are all let. Call <a href="tel:{PHONE_TEL}">{PHONE}</a> and we will tell you when one opens.</p></div></section>"""
    n = len(COMMERCIAL)
    form = f"""<section class="section ink" id="enquire" aria-labelledby="enquire-h">
  <div class="wrap contact-grid">
    <div>
      <p class="label" data-reveal>Talk to us</p>
      <h2 id="enquire-h" data-reveal class="i1">Tell us about <em>your business.</em></h2>
      <p class="lead" data-reveal>What you do, how much room you need and when. We will send the floor plan and terms, and set up a viewing.</p>
      <p class="lead" data-reveal>Or call the office: <a href="tel:{PHONE_TEL}">{PHONE}</a>.</p>
    </div>
    <div class="contact-main">
      <div class="form-flash" id="sent" tabindex="-1" role="status">
        <h2>Thank you<span class="flash-name"></span>. Your message is with our team.</h2>
        <p>We will be in touch soon, and you will get an email to say it arrived. For anything urgent, call <a href="tel:{PHONE_TEL}">{PHONE}</a>.</p>
      </div>
      <div class="form-flash form-flash--error" id="not-sent" tabindex="-1" role="alert">
        <h2>Sorry, your message did not go through.</h2>
        <p>Please call us on <a href="tel:{PHONE_TEL}">{PHONE}</a>, or email {emails_html()}.</p>
      </div>
      <form class="form" id="commercial-form" data-lead action="/api/inquiry/" method="post" data-reveal>
        <input type="hidden" name="form" value="contact"><input type="hidden" name="page" value="/commercial/"><input type="hidden" name="interest" value="commercial">
        <div class="field"><label for="x-first">First name</label><input id="x-first" name="first_name" autocomplete="given-name" maxlength="80" required></div>
        <div class="field"><label for="x-last">Last name</label><input id="x-last" name="last_name" autocomplete="family-name" maxlength="80" required></div>
        <div class="field"><label for="x-email">Email</label><input id="x-email" name="email" type="email" autocomplete="email" maxlength="160" required></div>
        <div class="field"><label for="x-phone">Phone</label><input id="x-phone" name="phone" type="tel" autocomplete="tel" maxlength="40"></div>
        <div class="field field--full"><label for="x-message">Your business, and what you need</label><textarea id="x-message" name="message" maxlength="2000" required></textarea><span class="count" aria-live="polite"></span></div>
        {ATTRIBUTION}
        {HONEYPOT}
        <p class="form-note">Your message goes straight to our team, who use it only to reply to you. <a href="/privacy/">Privacy</a>.</p>
        <div><button class="btn btn--solid" type="submit">Ask about the space {icon('arrow')}</button></div>
        <p class="form-status" role="status" aria-live="polite"></p>
      </form>
    </div>
  </div>
</section>"""
    gdata = json.dumps(gallery, ensure_ascii=False).replace("</", "<\\/")
    lead = ("Storefronts and ground floors in our own buildings, for shops, studios and offices. "
            + (f"{'One space is' if n == 1 else f'{n} spaces are'} open now." if n else "Nothing is open right now."))
    body = f"""{page_hero('Commercial', 'Space for|*business.*', lead, [('Home', '/'), ('Commercial', '/commercial/')])}
{posts}
{form}
{lightbox("Photos of the commercial space")}
<script type="application/json" id="gallery-data">{gdata}</script>"""
    c0 = COMMERCIAL[0] if n else None
    b0 = next(p for p in PROPS if p["slug"] == c0["property"]) if c0 else None
    title = (f"Commercial Space for Lease: {b0['name']}, Rochester NY | Evolution24" if n == 1
             else "Commercial Space for Lease, Rochester NY | Evolution24")
    desc = (f"For lease: {c0['title'].lower()} at {b0['name']}, {b0['city']}, NY. {c0['where']}, with display windows and an open floor. Call {PHONE}."
            if n == 1 else "Commercial space for lease from Evolution24 Properties, a family-owned landlord in Rochester, NY.")
    return page(url="/commercial/", title=title, desc=fit(desc), body=body, graph=graph, page_type="CollectionPage",
                crumbs=[("Home", "/"), ("Commercial", "/commercial/")],
                og=og_for("commercial", f"Commercial space for lease at {b0['name']}" if n else f"Commercial space at {NAME}"))


def faqs():
    items = "".join(f'<details data-reveal><summary>{esc(q)}<span class="pm" aria-hidden="true"></span></summary><div class="ans"><p>{a}</p></div></details>' for q, a, _ in FAQS)
    graph = [{"@type": "FAQPage", "@id": f"{SITE}/faqs/#faq", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain}} for q, _, plain in FAQS]}]
    body = f"""{page_hero('FAQs', 'Questions,|*answered.*', 'Rent, repairs, pets and storage. If yours is not here, call us.', [('Home', '/'), ('FAQs', '/faqs/')])}
<section class="section">
  <div class="wrap"><div class="faq">{items}</div></div>
</section>
<section class="section section--tight ink">
  <div class="wrap">
    <h2 class="sr-only">More help</h2>
    <div class="tiles">
      <a class="tile" href="{PORTAL}" rel="noopener">{icon('key')}<h3>Resident portal</h3><p>Pay rent and submit work orders in Tenant Web Access.</p></a>
      <a class="tile" href="tel:{PHONE_TEL}">{icon('phone')}<h3>{PHONE}</h3><p>Call the office.</p></a>
      <a class="tile" href="{MAILTO}">{icon('mail')}<h3>Email</h3><p>{"<br>".join(EMAILS)}</p></a>
      <a class="tile" href="{INSTAGRAM_URL}" rel="noopener">{icon('instagram')}<h3>Instagram</h3><p>@{INSTAGRAM}: new homes as they open.</p></a>
    </div>
  </div>
</section>"""
    return page(url="/faqs/", title="Resident FAQs: Rent, Repairs & Pets | Evolution24 Properties",
                desc=f"How to pay rent, report maintenance, our pet policy (up to two pets, ${PET_DEPOSIT} deposit, ${PET_FEE}/mo) and extra storage at Evolution24 Properties.",
                body=body, graph=graph, crumbs=[("Home", "/"), ("FAQs", "/faqs/")])


def contact():
    opts = "".join(f'<option value="{esc(p["slug"])}">{esc(p["name"])}, {esc(p["city"])}</option>' for p in LEAD_PROPS)
    body = f"""{page_hero('Contact', 'Let’s find|your *place*.', 'Questions about an apartment, a tour, or your lease. Call, email, or send a note below.', [('Home', '/'), ('Contact', '/contact-us/')])}
<section class="section">
  <div class="wrap contact-grid">
    <div class="contact-main">
      <div class="form-flash" id="sent" tabindex="-1" role="status">
        <h2>Thank you<span class="flash-name"></span>. Your message is with our team.</h2>
        <p>A team member will reply soon, and you will get an email to say it arrived. For anything urgent, call <a href="tel:{PHONE_TEL}">{PHONE}</a>.</p>
      </div>
      <div class="form-flash form-flash--error" id="not-sent" tabindex="-1" role="alert">
        <h2>Sorry, your message did not go through.</h2>
        <p>Please call us on <a href="tel:{PHONE_TEL}">{PHONE}</a>, or email {emails_html()}.</p>
      </div>
      <form class="form" id="contact-form" data-lead action="/api/inquiry/" method="post" data-reveal>
        <input type="hidden" name="form" value="contact"><input type="hidden" name="page" value="/contact-us/">
        <div class="field"><label for="c-first">First name</label><input id="c-first" name="first_name" autocomplete="given-name" maxlength="80" required></div>
        <div class="field"><label for="c-last">Last name</label><input id="c-last" name="last_name" autocomplete="family-name" maxlength="80" required></div>
        <div class="field"><label for="c-email">Email</label><input id="c-email" name="email" type="email" autocomplete="email" maxlength="160" required></div>
        <div class="field"><label for="c-phone">Phone</label><input id="c-phone" name="phone" type="tel" autocomplete="tel" maxlength="40"></div>
        <div class="field field--full"><label for="c-property">Property</label><select id="c-property" name="property"><option value="">Any, or not sure yet</option>{opts}</select>
          <p class="field-note">Looking at Charlotte Square? It has its own leasing team at <a href="{CHARLOTTE_CONTACT}" rel="noopener">charlottesquareroc.com</a>.</p></div>
        {choose('interest', 'I’m interested in', 'c-interest')}
        {choose('bedrooms', 'Bedrooms', 'c-bedrooms')}
        {move_in_field('c-move-in')}
        {choose('source', 'How did you hear about us?', 'c-source')}
        <div class="field field--full"><label for="c-message">Message</label><textarea id="c-message" name="message" maxlength="2000"></textarea><span class="count" aria-live="polite"></span></div>
        {ATTRIBUTION}
        {HONEYPOT}
        <p class="form-note">Your message goes straight to our leasing team, who use it only to reply to you. <a href="/privacy/">Privacy</a>.</p>
        <div><button class="btn btn--solid" type="submit">Send message {icon('arrow')}</button></div>
        <p class="form-status" role="status" aria-live="polite"></p>
      </form>
    </div>
    <div class="contact-cards" data-reveal>
      <h2 class="sr-only">Other ways to reach us</h2>
      <div><h3>Call</h3><a class="big" href="tel:{PHONE_TEL}">{PHONE}</a></div>
      <div><h3>Email</h3><p>{emails_html("<br>")}</p></div>
      <div><h3>Office</h3><p>{OFFICE['street']}<br>{OFFICE['city']}, NY {OFFICE['zip']}</p></div>
      <div><h3>Instagram</h3><p><a href="{INSTAGRAM_URL}" rel="noopener">@{INSTAGRAM}</a></p></div>
      <div><h3>Residents</h3><p>Pay rent and request maintenance in <a href="{PORTAL}" rel="noopener">Tenant Web Access</a>.</p></div>
      <div><h3>Charlotte Square</h3><p>Leasing: {esc(CS_LEASING['name'])}, <a href="tel:+1{re.sub(r'[^0-9]', '', CS_LEASING['phone'])}">{esc(CS_LEASING['phone'])}</a>, or <a href="{CHARLOTTE_CONTACT}" rel="noopener">its contact page</a></p></div>
    </div>
  </div>
</section>"""
    graph = [{"@type": "ContactPoint", "@id": f"{SITE}/contact-us/#contact", "telephone": f"+1-{PHONE}", "email": EMAIL,
              "contactType": "customer service", "areaServed": "US-NY", "availableLanguage": "English"}]
    return page(url="/contact-us/", title=f"Contact Evolution24 Properties | {PHONE}",
                desc=f"Contact Evolution24 Properties about an apartment in Rochester, Syracuse or Geneva, NY. Call {PHONE}, email us, or visit {OFFICE['street']}, Rochester.",
                body=body, graph=graph, page_type="ContactPage", crumbs=[("Home", "/"), ("Contact", "/contact-us/")])


def privacy():
    body = f"""{page_hero('Privacy &amp; fair housing', 'Plain *terms.*', '', [('Home', '/'), ('Privacy', '/privacy/')])}
<section class="section"><div class="wrap prose">
<h2>Fair housing</h2>
<p>{NAME} is an Equal Housing Opportunity provider. We do not discriminate on the basis of race, color, religion, sex, disability, familial status or national origin, nor on any basis protected by New York State law, including age, sexual orientation, gender identity or expression, marital status, military status, and lawful source of income.</p>
<h2>What this website collects</h2>
<p>This site sets no cookies for visitors and, apart from two kinds of map, loads nothing from third parties. It counts its own visits, on our own servers and nowhere else: which pages are viewed, which buttons are used (calling us, applying, the map), the website or ad link that brought you, your country as your connection shows it, and the kind of device. It never stores your IP address. Visits are grouped by a code made from your connection and browser that changes every day, so nobody can be recognised from one day to the next. If your browser sends Do Not Track or Global Privacy Control, nothing is counted at all.</p>
<p>When you send one of our forms, what you type is saved in our enquiry records (a database we run, hosted by Supabase), sent to our leasing team by email through our email provider, Resend, and added to our enquiry list in Google Workspace. If you asked about one of our buildings, it may also be added to that building’s records in our property management software, Rent Manager. We use it only to reply to you and to follow up on what you asked about, and we do not sell or share it. The form also notes which website or ad link brought you to us, if any (a Google search, say), and the first page you opened; your browser keeps that for the length of your visit only, not in a cookie.</p>
<p>After you send a form we email you once to say it arrived. Every such email has a link to stop them, and we send no more than one in twelve hours. To have an enquiry removed, call or email us.</p>
<p>To keep spam out, our forms check that they were sent from this site by a person (a signed code the page fetches as it loads; it is not a cookie and identifies no one), and messages that look like spam, such as sales pitches full of links, are held: kept for 30 days without being sent on, so that one caught by mistake can still reach us, then deleted.</p>
<p>The map of our buildings on the Properties page draws its streets from OpenStreetMap: when it comes on screen your browser fetches map images from OpenStreetMap’s servers, which see your IP address as any website does and are subject to the <a href="https://osmfoundation.org/wiki/Privacy_Policy" rel="noopener">OpenStreetMap Foundation’s privacy policy</a>. We send them nothing else. The map on each building’s page is only loaded from Google when you press “Show the map”, and is then subject to Google’s privacy policy. Applications and resident accounts are handled by our property management software, Rent Manager, in Tenant Web Access.</p>
<h2>Accessibility</h2>
<p>We want this site to work for everyone, including with a screen reader, a keyboard alone or reduced motion. If something is hard to use, call <a href="tel:{PHONE_TEL}">{PHONE}</a> or email {emails_html()} and we will help and fix it.</p>
<h2>Contact</h2>
<p>{NAME}, {OFFICE['street']}, {OFFICE['city']}, NY {OFFICE['zip']}.</p>
</div></section>"""
    return page(url="/privacy/", title="Privacy, Accessibility & Fair Housing | Evolution24 Properties",
                desc="Evolution24 Properties' privacy and accessibility statement. We are an Equal Housing Opportunity provider, and set no cookies for visitors.",
                body=body, crumbs=[("Home", "/"), ("Privacy", "/privacy/")])


def not_found():
    body = f"""<section class="nf ink"><div>
  <p class="label">404</p>
  <h1>{split_lines('This door is *locked.*')}</h1>
  <p class="lead">The page you wanted has moved or never existed. Try one of these instead.</p>
  <div class="hero-actions"><a class="btn btn--solid" href="/properties/">All properties {icon('arrow')}</a><a class="btn" href="/">Home</a></div>
</div></section>"""
    out = page(url="/404.html", title="Page not found | Evolution24 Properties", desc="This page could not be found.", body=body)
    return out.replace('<meta name="robots" content="index, follow, max-image-preview:large">', '<meta name="robots" content="noindex">')


# ---------------------------------------------------------------- legacy URLs
# WordPress served each building at /property-detail/?pid=N and each unit at
# /unit-detail/?uid=N. Hosts cannot redirect on a query string portably, so
# these stubs do it in a tiny script (assets/js/legacy.js); _redirects adds real
# 301s for the path-only URLs.
LEGACY_PIDS = {str(p["pid"]): prop_url(p) for p in PROPS}
LEGACY_UIDS = {str(u["uid"]): prop_url(p) + "#units" for p in PROPS for u in p["units"]}
# Pages for what renters type ("studio apartments rochester ny"): one city's homes of one kind,
# from the same Rent Manager list as every other page, so they fill and empty by themselves.
# A page with nothing open stays up, with its buildings and the waitlist: a page that came
# and went would leave search engines a dead link. Each kind: (slug, the words, a home
# that counts, a building that offers it).
def beds_offered(p):
    """The sizes a building has, from its "bedrooms" line: "Studios to 3 bedrooms" is 0 to 3."""
    t = (p.get("bedrooms") or "").lower()
    nums = [int(x) for x in re.findall(r"\d", t)]
    out = {0} if "studio" in t else set()
    if nums and ("to" in t or "–" in t or "-" in t):
        out |= set(range(0 if "studio" in t and "to" in t else min(nums), max(nums) + 1))
    return out | set(nums)


def furnished_unit(u):
    return "furnished" in (u.get("note") or "").lower()


def says(p, word):
    return word in f'{p.get("bedrooms", "")} {p.get("desc", "")} {p["name"]}'.lower()


SEARCHES = {"rochester": [
    ("studios", "Studio apartments", lambda p, u: u["beds"] == 0, lambda p: 0 in beds_offered(p)),
    ("one-bedroom", "One-bedroom apartments", lambda p, u: u["beds"] == 1, lambda p: 1 in beds_offered(p)),
    ("two-bedroom", "Two-bedroom apartments", lambda p, u: u["beds"] == 2, lambda p: 2 in beds_offered(p)),
    ("furnished", "Furnished apartments", lambda p, u: furnished_unit(u), lambda p: says(p, "furnish") or any(furnished_unit(u) for u in p["units"])),
    ("lofts", "Loft apartments", lambda p, u: says(p, "loft"), lambda p: says(p, "loft")),
    # Charlotte Square sets its own pet rules; everywhere else, two pets per home.
    ("pet-friendly", "Pet-friendly apartments", lambda p, u: not p.get("external"), lambda p: not p.get("external")),
]}


def search_label(words):
    """A search's short name, for breadcrumbs and links: "Studios", "One-bedroom", "Lofts"."""
    short = words.split(" apart")[0]
    return {"Studio": "Studios", "Loft": "Lofts"}.get(short, short)


def listed_names(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def search_url(key, slug):
    return f"{city_url(key)}{slug}/"


def search_links(key, here=None):
    current = ' aria-current="page"'
    links = [f'<a href="{search_url(key, s)}"{current if s == here else ""}>{esc(search_label(words))}</a>'
             for s, words, _, _ in SEARCHES.get(key, [])]
    return f'<p class="by-city">Looking for: {" · ".join(links)}</p>' if links else ""


def search_page(key, slug, words, home, building):
    r = REGIONS[key]
    name = r["name"]
    url = search_url(key, slug)
    props = [p for p in PROPS if p["region"] == key and building(p)]
    rows = [(p, u) for p, u in ALL_UNITS if p["region"] == key and home(p, u)]
    k = len(rows)
    rents = sorted(u["rent"] for _, u in rows)
    lower = words[0].lower() + words[1:]
    one = lower.replace("apartments", "apartment")
    at = sorted(dict.fromkeys(p["name"] for p, _ in rows))
    lead = (f"{k} {one if k == 1 else lower} open now in {name}, from {money(rents[0])} a month, at {listed_names(at)}."
            if k else f"None open in {name} today. Tell us what you are looking for and we will let you know first.")
    if slug == "pet-friendly":
        lead += f" Up to two pets per home: a ${PET_DEPOSIT} non-refundable deposit and ${PET_FEE} a month per pet."
    h1 = f"{words}|in *{name}*, NY."
    if rows:
        avail = f"""<section class="section ink" id="available">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Available now</p><h2 data-reveal class="i1">{k} {'home' if k == 1 else 'homes'}, <em>ready.</em></h2></div>
      <p class="lead" data-reveal>Sorted by rent. Press Apply on any apartment to ask for it; our leasing team sends the application.</p>
    </div>
    <div data-reveal>{units_table(rows, group=f'{slug}-units')}</div>
  </div>
</section>"""
    else:
        avail = f"""<section class="section ink" id="available"><div class="wrap">
  <p class="label" data-reveal>Availability</p><h2 data-reveal class="i1">Leased, <em>for now.</em></h2>
  <p class="lead" data-reveal>Nothing of this kind is open in {esc(name)} today. Join the waitlist and we will call you first.</p>
  <div class="hero-actions" data-reveal><a class="btn btn--solid" href="/contact-us/?interest=waitlist">Join the waitlist {icon('arrow')}</a><a class="btn" href="{city_url(key)}#available">Everything open in {esc(name)}</a></div>
</div></section>"""
    faqs = [(f"How many {lower} are available in {name}?",
             (f"{k}, as listed on {fmt_date(UNITS_AS_OF)}: " + "; ".join(f"{len([1 for q, _ in rows if q is p])} at {p['name']}" for p in PROPS if any(q is p for q, _ in rows))
              + ". Availability changes often, and our leasing team confirms the current rent and move-in date.") if k
             else f"None are listed as of {fmt_date(UNITS_AS_OF)}. Join the waitlist and we will let you know when one opens.")]
    if k:
        faqs.append((f"How much is a {one.replace('apartment', '').strip() or 'home'} in {name}?",
                     f"At Evolution24, {money(rents[0])} to {money(rents[-1])} a month, as listed on {fmt_date(UNITS_AS_OF)}." if rents[0] != rents[-1]
                     else f"{money(rents[0])} a month at Evolution24, as listed on {fmt_date(UNITS_AS_OF)}."))
    if props:
        faqs.append((f"Which Evolution24 buildings have {lower}?", "; ".join(f"{p['name']}, {p['street']} ({p['area']})" for p in props) + "."))
    faqs += [("Can I bring a pet?", f"Yes: up to two pets per home, with a ${PET_DEPOSIT} non-refundable deposit and ${PET_FEE} a month per pet."),
             ("How do I apply?", f"Choose an apartment and press Apply. It opens a short form for that home, and our leasing team gets back to you with the application. Questions first? Call {PHONE}.")]
    faq_html = "".join(f'<details data-reveal><summary>{esc(q)}<span class="pm" aria-hidden="true"></span></summary><div class="ans"><p>{esc(a)}</p></div></details>' for q, a in faqs)
    cards = f"""<section class="section section--tight">
  <div class="wrap">
    <div class="section-head">
      <div><p class="label" data-reveal>Where</p><h2 data-reveal class="i1">{len(props)} {'building' if len(props) == 1 else 'buildings'} <em>to see.</em></h2></div>
      <p class="lead" data-reveal>{esc(r['blurb'])}</p>
    </div>
    <div class="cards">{''.join(card(p, i) for i, p in enumerate(props))}</div>
  </div>
</section>""" if props else ""
    body = f"""{page_hero(f"{esc(name)}, New York", h1, esc(lead), [('Home', '/'), ('Properties', '/properties/'), (name, city_url(key)), (search_label(words), url)])}
{avail}
{cards}
<section class="section">
  <div class="wrap p-intro">
    <div>
      <p class="label" data-reveal>More in {esc(name)}</p>
      <h2 data-reveal class="i1">Other <em>searches.</em></h2>
      {search_links(key, slug)}
      <p class="lead"><a href="{city_url(key)}">Every Evolution24 apartment in {esc(name)}</a></p>
    </div>
    <div>
      <p class="label" data-reveal>Questions</p>
      <div class="faq">{faq_html}</div>
    </div>
  </div>
</section>
{cta_block(f"Find your place in *{esc(name)}*.")}"""
    items = [{"@type": "ListItem", "position": i + 1, "url": SITE + prop_url(p), "name": p["name"]} for i, p in enumerate(props)]
    graph = [{"@type": "ItemList", "@id": f"{SITE}{url}#list", "name": f"{words} in {name}, NY", "numberOfItems": len(props), "itemListElement": items},
             {"@type": "FAQPage", "@id": f"{SITE}{url}#faq", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}]
    title = f"{' '.join(w[:1].upper() + w[1:] for w in words.split())} for Rent in {name}, NY | Evolution24"
    desc = fit(*[x for x in (f"{k} {one if k == 1 else lower} for rent in {name}, NY, from {money(rents[0])} a month." if k
                             else f"{words} in {name}, NY, from a family-owned landlord.",
                             "Up to two pets per home." if slug == "pet-friendly" else "",
                             f"At {listed_names(p['name'] for p in props)}." if props else "", "Tours by appointment.") if x])
    return page(url=url, title=title, desc=desc, body=body, graph=graph, page_type="CollectionPage",
                crumbs=[("Home", "/"), ("Properties", "/properties/"), (name, city_url(key)), (search_label(words), url)],
                og=og_for(f"city-{key}", f"{words} in {name}, New York"), preload=None)


REDIRECTS = [("/home/", "/"), ("/feed/", "/"), ("/comments/feed/", "/"),
             ("/apartments/", "/properties/"), ("/about/", "/about-us/"), ("/contact/", "/contact-us/"),
             # Charlotte Square has its own site: its holiday homes and offer, and its employer page, live there
             ("/deals/charlotte-square/", "https://www.charlottesquareroc.com/availability/"),
             ("/employers/charlotte-square/", "https://www.charlottesquareroc.com/employers/"),
             # The short address on the resident-review flyer, stickers and email (tools/reviews): the
             # Google Business Profile's review form, so the link can change without reprinting anything
             ("/review/", "https://g.page/r/CZn4J6gmovw8EBM/review")]

# Printed QR codes (tools/qr): a short address per piece of print, sent on to the available
# homes with campaign tags, so the dashboard's Campaigns panel counts scans and enquiries for
# each. Temporary redirects, so a phone that scanned once does not keep an old destination
# if one is changed later: the printed code never needs reprinting.
QR_DEST = "/properties/?utm_source=qr&utm_medium=print&utm_campaign={}#available"
QR_LINKS = [("/qr/card/", QR_DEST.format("outreach-card")),
            ("/qr/flyer/", QR_DEST.format("outreach-flyer")),
            ("/qr/print/", QR_DEST.format("outreach-print"))]


def legacy_stub(kind):
    table = LEGACY_PIDS if kind == "pid" else LEGACY_UIDS
    return f"""<!doctype html>
<html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP_BASE}">
<title>Moved | {NAME}</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{SITE}/properties/">
<script src="/assets/js/legacy.js?v={asset_version('assets/js/legacy.js')}" defer data-param="{kind}" data-map='{json.dumps(table)}'></script>
<meta http-equiv="refresh" content="3; url=/properties/">
</head><body><p>This page has moved. <a href="/properties/">See all properties</a>.</p></body></html>
"""


def redirect_stub(to):
    full = to if to.startswith("http") else SITE + to  # a page here, or another site (Charlotte Square's)
    to, full = esc(to), esc(full)
    return f"""<!doctype html>
<html lang="en-US"><head><meta charset="utf-8"><title>Moved | {NAME}</title>
<meta name="robots" content="noindex, follow"><link rel="canonical" href="{full}">
<meta http-equiv="refresh" content="0; url={to}"></head>
<body><p>This page has moved to <a href="{to}">{full}</a>.</p></body></html>
"""


# ---------------------------------------------------------------- crawl files
def sitemap(urls):
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    for u, imgs in urls:
        out.append(f"  <url><loc>{SITE}{u}</loc><lastmod>{DATES.get(u, {}).get('date', BUILD_DATE)}</lastmod>")
        for loc, _ in imgs:
            out.append(f"    <image:image><image:loc>{SITE}{loc}</image:loc></image:image>")
        out.append("  </url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def llms():
    lines = [f"# {NAME}", "",
             f"> Family-owned property management company, founded {FOUNDED}, with apartments in Rochester, Syracuse, Manlius and Geneva, New York.", "",
             "## Contact",
             f"- Office: {OFFICE['street']}, {OFFICE['city']}, NY {OFFICE['zip']}",
             f"- Phone: {PHONE}",
             f"- Email: {', '.join(EMAILS)}",
             f"- Instagram: {INSTAGRAM_URL}",
             f"- Facebook: {FACEBOOK_URL}",
             *([f"- Holiday deals, through {deal_day(PROMO_UNTIL)}, {PROMO_UNTIL.year}: {PROMO['terms']} Details: {SITE}/deals/"] if PROMO_ON else []),
             f"- Residents pay rent and request maintenance at {PORTAL}",
             f"- Pets: up to two per apartment; ${PET_DEPOSIT} non-refundable deposit and ${PET_FEE} a month per pet.",
             "- Rent is paid by check, money order or online. Cash is not accepted.", "",
             "## By city"] + [f"- [Apartments in {r['name']}, NY]({SITE}{city_url(k)})" for k, r in REGIONS.items()] + [
             "", f"## Properties ({len(PROPS)})"]
    for p in PROPS:
        n = len(p["units"])
        bit = f"{n} available, from {money(prop_rent_from(p))}/mo" if n else ("see " + p["external"] if p.get("external") else "fully leased")
        lines.append(f"- [{p['name']}]({SITE}{prop_url(p)}): {full_addr(p)}. {p.get('bedrooms', p['type'])}. {bit}.")
    lines += ["", f"## Available apartments (as of {fmt_date(UNITS_AS_OF)})"]
    for p, u in ALL_UNITS:
        size = f", {u['sqft']} sq ft" if u.get("sqft") else ""
        lines.append(f"- {p['name']}, {p['city']}: unit {u['unit']}, {unit_type(u)}{size}, {money(u['rent'])}/mo. Apply: {SITE}{apply_url(p, u)}")
    if DEAL_ON:
        lines += ["", "## Leasing special", f"- Half off the first month's rent on leases signed by {deal_day()}, {HALF_OFF_UNTIL.year}, at every property.",
                  "- Special rents, while available, not combined with half off: " + "; ".join(
                      f"{BY_SLUG[s]['name']} unit {h['unit']} at {money(h['rent'])}/mo" for s, hs in DEALS.get("special", {}).items() for h in hs) + "."]
    lines += ["", "## Notes", "- Availability changes daily; the leasing team confirms the current rent and move-in date.",
              f"- Charlotte Square (50 Charlotte Street) has its own site at https://www.charlottesquareroc.com/ with leasing by {CS_LEASING['name']}, {CS_LEASING['phone']}."]
    return "\n".join(lines) + "\n"


# One list of headers and one of cache rules, written out in each host's dialect
# (_headers for Cloudflare Pages / Netlify, vercel.json for Vercel) so they cannot drift.
SECURITY_HEADERS = [
    ("Content-Security-Policy", CSP_HEADER),
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "strict-origin-when-cross-origin"),
    ("Cross-Origin-Opener-Policy", "same-origin"),
    ("Permissions-Policy", "accelerometer=(), autoplay=(), browsing-topics=(), camera=(), display-capture=(), geolocation=(), "
                           "gyroscope=(), magnetometer=(), microphone=(), payment=(), usb=()"),
]
SECURITY_HEADERS.append(("Speculation-Rules", '"/speculation-rules.json"'))
YEAR = "public, max-age=31536000, immutable"   # CSS/JS carry ?v=<content hash>, so a change is a new URL
CACHE_RULES = [("/assets/css/", YEAR), ("/assets/js/", YEAR), ("/assets/fonts/", YEAR), ("/assets/vendor/", YEAR), ("/assets/img/", "public, max-age=2592000")]
VERCEL_HOST = "evolution24-net.vercel.app"     # Vercel's own alias for the production deployment


def unit_label(u):
    """A home as an enquiry names it: "Unit 302RV · 1 bed · $1,590/mo", and its date if it opens later."""
    when = ""
    if u.get("available"):
        d = dt.date.fromisoformat(u["available"])
        when = f" · from {d.strftime('%b')} {d.day}"
    return f"Unit {u['unit']} · {beds_label(u)} · {money(u['rent'])}/mo{when}"


def leads_config():
    """What the server side needs to know about the site: the buildings (with their Rent Manager
    IDs and open units, so a building's form can only name a home it lists), the forms' choices,
    and the office. Read by every function in api/."""
    return json.dumps({
        "_about": "Generated by scripts/build.py from data/properties.json and LEAD_OPTIONS. Edit those, not this.",
        "properties": {p["slug"]: {"name": p["name"], "city": p["city"], "region": p["region"], "pid": p["pid"],
                                   **({"phone": p["phone"]} if p.get("phone") else {}),
                                   "units": {str(u["uid"]): {"label": unit_label(u), "bedrooms": "studio" if u["beds"] == 0 else str(min(u["beds"], 3))}
                                             for u in sorted(p["units"], key=lambda u: u["rent"])}}
                       for p in LEAD_PROPS},
        "external": {p["slug"]: {"name": p["name"], "city": p["city"]} for p in PROPS if p.get("external")},
        **{k: dict(v) for k, v in LEAD_OPTIONS.items()},
        "general_tab": GENERAL_TAB,
        "site": SITE,
        "office_phone": PHONE,
        "office_address": f"{OFFICE['street']}, {OFFICE['city']}, {OFFICE['region']} {OFFICE['zip']}",
        "units_as_of": UNITS_AS_OF,
        "open_units": len(ALL_UNITS),
        # The promotion email (api/_lib/campaign.js) reads its offer here: data/ is not deployed.
        "holiday_promo": {k: PROMO[k] for k in ("from", "until", "headline", "plus", "terms") if k in PROMO},
    }, indent=1, ensure_ascii=False) + "\n"


SPECULATION_RULES = {"prerender": [{"where": {"and": [
    {"href_matches": "/*"},
    {"not": {"href_matches": ["/api/*", "/admin/*", "/r/*", "/unsubscribe/*", "/property-detail/*", "/unit-detail/*", "/*.xml", "/*.txt", "/*.json"]}},
    {"not": {"selector_matches": "[rel~=nofollow], [target=_blank], [download], [href^='#']"}}]},
    "eagerness": "moderate"}]}


def headers():
    out = ["# Cloudflare Pages / Netlify. Generated by scripts/build.py — edit the generator.", "/*"]
    out += [f"  {k}: {v}" for k, v in SECURITY_HEADERS]
    out.append("  Strict-Transport-Security: max-age=31536000; includeSubDomains")
    out += ["", "/speculation-rules.json", "  Content-Type: application/speculationrules+json"]
    for prefix, value in CACHE_RULES:
        out += ["", f"{prefix}*", f"  Cache-Control: {value}"]
    return "\n".join(out) + "\n"


def vercel_json():
    """Vercel ignores _headers and _redirects; this is the same policy in its dialect.
    Vercel sets Strict-Transport-Security itself, so it is not repeated here."""
    redirects = [{"source": "/(.*)", "has": [{"type": "host", "value": "www.evolution24.net"}],
                  "destination": "https://evolution24.net/$1", "permanent": True}]
    for a, b in REDIRECTS:
        redirects += [{"source": a.rstrip("/"), "destination": b, "permanent": True},
                      {"source": a, "destination": b, "permanent": True}]
    # The old building and unit URLs, matched on their query string. trailingSlash has already
    # sent /property-detail?pid=8 to /property-detail/?pid=8 by the time these are checked.
    for key, table in (("pid", LEGACY_PIDS), ("uid", LEGACY_UIDS)):
        source = "/property-detail/" if key == "pid" else "/unit-detail/"
        for old, new in table.items():
            redirects.append({"source": source, "has": [{"type": "query", "key": key, "value": old}],
                              "destination": new, "permanent": True})
    for a, b in QR_LINKS:
        redirects += [{"source": a.rstrip("/"), "destination": b, "permanent": False},
                      {"source": a, "destination": b, "permanent": False}]
    redirects += [{"source": "/wp-admin/(.*)", "destination": "/", "permanent": True},
                  {"source": "/wp-login.php", "destination": "/", "permanent": True}]
    headers = [{"source": "/(.*)", "headers": [{"key": k, "value": v} for k, v in SECURITY_HEADERS]}]
    headers += [{"source": f"{prefix}(.*)", "headers": [{"key": "Cache-Control", "value": value}]} for prefix, value in CACHE_RULES]
    headers.append({"source": "/speculation-rules.json", "headers": [{"key": "Content-Type", "value": "application/speculationrules+json"}]})
    # The vercel.app alias duplicates the real domain; keep it out of search results.
    headers.append({"source": "/(.*)", "has": [{"type": "host", "value": VERCEL_HOST}],
                    "headers": [{"key": "X-Robots-Tag", "value": "noindex"}]})
    # The dashboard, shared reports and unsubscribe pages stay out of search results.
    for private in ("/admin/(.*)", "/r/(.*)", "/unsubscribe/(.*)"):
        headers.append({"source": private, "headers": [{"key": "X-Robots-Tag", "value": "noindex, nofollow"},
                                                         {"key": "Referrer-Policy", "value": "no-referrer"}]})
    # The enquiry waits on Google, the email provider and Rent Manager; a report reads a month of numbers.
    # A promotion batch reads Rent Manager, then sends fifty emails in one request.
    functions = {"api/inquiry.js": {"maxDuration": 30}, "api/reports.js": {"maxDuration": 30}, "api/stats.js": {"maxDuration": 20},
                 "api/campaign.js": {"maxDuration": 60}}
    # A shared report and an unsubscribe link are pages, served by functions.
    rewrites = [{"source": "/r/:token/", "destination": "/api/r/?token=:token"},
                {"source": "/unsubscribe/:token/", "destination": "/api/unsubscribe/?token=:token"}]
    return json.dumps({"$schema": "https://openapi.vercel.sh/vercel.json", "trailingSlash": True,
                       "functions": functions, "redirects": redirects, "rewrites": rewrites, "headers": headers}, indent=1) + "\n"


def redirects_file():
    lines = ["# Cloudflare Pages / Netlify. Generated by scripts/build.py — edit REDIRECTS there.",
             "# www → apex (the old site's canonical host)",
             "https://www.evolution24.net/* https://evolution24.net/:splat 301!"]
    lines += [f"{a} {b} 301" for a, b in REDIRECTS]
    lines += [f"{a.rstrip('/')} {b} 301" for a, b in REDIRECTS]
    lines += [f"{a} {b} 302" for a, b in QR_LINKS] + [f"{a.rstrip('/')} {b} 302" for a, b in QR_LINKS]
    lines += ["/about-us /about-us/ 301", "/contact-us /contact-us/ 301", "/faqs /faqs/ 301", "/properties /properties/ 301",
              "/wp-admin/* / 301", "/wp-login.php / 301"]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- write
def minify_css(css):
    """Comments out, whitespace down to what the syntax needs. Leaves strings, calc() and
    selectors alone: only runs of whitespace, and spaces next to { } ; and , go."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{};,])\s*", r"\1", css)
    css = re.sub(r";}", "}", css)
    return css.strip()


INLINE_CSS = ""


def inline_css():
    """main.css as it goes into each page's <style>: minified, with the font URLs made
    absolute (they were relative to /assets/css/), and the CSP hash that allows it."""
    global INLINE_CSS, CSP_BASE, CSP_HEADER
    INLINE_CSS = minify_css((ROOT / "assets/css/main.css").read_text()).replace("url('../fonts/", "url('/assets/fonts/")
    digest = "sha256-" + base64.b64encode(hashlib.sha256(INLINE_CSS.encode()).digest()).decode()
    CSP_BASE = re.sub(r"style-src 'self'[^;]*", f"style-src 'self' '{digest}'", CSP_BASE)
    CSP_HEADER = CSP_BASE + "; frame-ancestors 'none'"
    SECURITY_HEADERS[0] = ("Content-Security-Policy", CSP_HEADER)


def write(rel, text):
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def css_utilities():
    """--d and --i per element, as classes, because the CSP forbids style="" attributes."""
    css = ["/* GENERATED by scripts/build.py: stagger utilities (the CSP forbids inline style attributes). */"]
    css += [f".d{i}{{--d:{i}}}" for i in range(40)]
    css += [f".i{i}{{--i:{i}}}" for i in range(12)]
    return "\n".join(css) + "\n"


def main():
    # stagger utilities live in their own block at the end of main.css
    main_css = ROOT / "assets/css/main.css"
    text = main_css.read_text().split("/* GENERATED by scripts/build.py")[0].rstrip() + "\n\n" + css_utilities()
    main_css.write_text(text)
    inline_css()

    write("index.html", home())
    write("properties/index.html", properties_index())
    for p in PROPS:
        write(f"properties/{p['slug']}/index.html", property_page(p))
    for key in REGIONS:
        write(f"{city_url(key).strip('/')}/index.html", city_page(key))
        for slug, words, home_, building in SEARCHES.get(key, []):
            write(f"{search_url(key, slug).strip('/')}/index.html", search_page(key, slug, words, home_, building))
    write(ES_URL.strip("/") + "/index.html", spanish_page())
    write("about-us/index.html", about())
    write("faqs/index.html", faqs())
    write("careers/index.html", careers())
    write("commercial/index.html", commercial())
    write("contact-us/index.html", contact())
    write("privacy/index.html", privacy())
    write("deals/index.html", deals_page())
    write("employers/index.html", employers_page())
    write("404.html", not_found())
    write("property-detail/index.html", legacy_stub("pid"))
    write("unit-detail/index.html", legacy_stub("uid"))
    for a, b in REDIRECTS + QR_LINKS:
        if a.endswith("/") and "feed" not in a and a != "/home/":
            write(a.strip("/") + "/index.html", redirect_stub(b))

    # crawl surface
    urls = [("/", [(src(s, photo(s, i), 1600 if 1600 in photo(s, i)["widths"] else photo(s, i)["widths"][-1]), photo(s, i)["alt"])
                   for s, i in (("561-south-main-street", "03-bedroom-tin-ceiling"), ("biltmore", "01-lobby"))]),
            ("/properties/", [])] + [(city_url(k), []) for k in REGIONS] + [(search_url(k, s[0]), []) for k in REGIONS for s in SEARCHES.get(k, [])] + [(ES_URL, [])]
    for p in PROPS:
        urls.append((prop_url(p), [(src(p["slug"], ph, ph["widths"][-1]), ph["alt"]) for ph in gallery_photos(p["slug"])]))
    urls += [("/about-us/", []), ("/faqs/", []), ("/contact-us/", []), ("/careers/", []), ("/employers/", []), ("/commercial/", [(src(c["photos"], ph, ph["widths"][-1]), ph["alt"]) for c in COMMERCIAL for ph in cx_pics(c)]), ("/privacy/", [])]
    if PROMO_ON:
        urls += [("/deals/", [])]
    write("sitemap.xml", sitemap(urls))
    # The old /property-detail/ and /unit-detail/ URLs stay crawlable: search engines must see
    # their redirects to move the old rankings onto the new pages.
    write("robots.txt", "User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /admin/\nDisallow: /r/\nDisallow: /unsubscribe/\n\n"
                        "# Assistants that answer 'apartments near me' are a referral channel.\n"
                        "User-agent: GPTBot\nAllow: /\n\nUser-agent: OAI-SearchBot\nAllow: /\n\nUser-agent: ClaudeBot\nAllow: /\n\n"
                        "User-agent: PerplexityBot\nAllow: /\n\nUser-agent: Google-Extended\nAllow: /\n\n"
                        f"Sitemap: {SITE}/sitemap.xml\n")
    write("speculation-rules.json", json.dumps(SPECULATION_RULES, indent=1) + "\n")
    write("llms.txt", llms())
    write(f"{INDEXNOW_KEY}.txt", INDEXNOW_KEY + "\n")
    write("_headers", headers())
    write("_redirects", redirects_file())
    write("vercel.json", vercel_json())
    write("api/leads-config.json", leads_config())
    write("tools/lead-sheet/Code.gs", lead_sheet_code())
    write("tools/rent-manager/Check.gs", rent_manager_check_code())
    write("tools/pay-log/Report.gs", pay_report_code())
    write("source/logo/lockup.svg", standalone_lockup())
    write("site.webmanifest", json.dumps({"name": NAME, "short_name": "Evolution24", "start_url": "/", "display": "standalone",
                                         "background_color": "#151613", "theme_color": "#151613",
                                         "icons": [{"src": "/assets/img/logo-192.png", "sizes": "192x192", "type": "image/png"},
                                                   {"src": "/assets/img/logo-512.png", "sizes": "512x512", "type": "image/png"}]}, indent=1) + "\n")
    # A year ahead, renewed only when under six months are left, so a rebuild on any
    # given day (the availability job runs several a day) does not change the file.
    expires = (dt.date.today() + dt.timedelta(days=365)).isoformat()
    sec = ROOT / ".well-known" / "security.txt"
    kept = re.search(r"Expires: (\d{4}-\d{2}-\d{2})", sec.read_text()) if sec.exists() else None
    if kept and dt.date.fromisoformat(kept.group(1)) - dt.date.today() > dt.timedelta(days=182):
        expires = kept.group(1)
    write(".well-known/security.txt", f"Contact: {SITE}/contact-us/\nExpires: {expires}T00:00:00.000Z\nPreferred-Languages: en\nCanonical: {SITE}/.well-known/security.txt\n")
    write(".nojekyll", "")
    write("source/og/jobs.json", json.dumps(og_jobs(), indent=1) + "\n")
    DATES_FILE.write_text(json.dumps(dict(sorted(DATES.items())), indent=1) + "\n")

    # logo files
    write("favicon.svg", standalone_logo("mark", bg=None).replace('viewBox="310 0 380 290"', 'viewBox="300 -40 400 370"'))
    write("assets/img/logo.svg", standalone_logo("full"))
    write("assets/img/logo-on-light.svg", standalone_logo("full", colors=("#b88d5a", "#151613")))
    write("assets/img/mark.svg", standalone_logo("mark"))
    print(f"built {len(PROPS) + 7} pages, {len(ALL_UNITS)} units, sitemap with {sum(len(i) for _, i in urls)} images")


if __name__ == "__main__":
    main()
