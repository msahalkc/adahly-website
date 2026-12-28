"""Builds the qibla pages of adahly.com from the offline city list.

  pip install pygeomag timezonefinder   # once
  python3 tools/build_qibla.py

Writes qibla/index.html (the finder), qibla/<country>/index.html,
qibla/<country>/<city>/index.html, qibla/cities.json (the finder's search
list) and sitemap.xml. City data: GeoNames (CC BY 4.0). Magnetic declination:
NOAA World Magnetic Model 2025 (via pygeomag). Time zones: timezonefinder.
"""
import html
import json
import math
import os
import re
import shutil
import unicodedata
import datetime as dt
from collections import defaultdict
from zoneinfo import ZoneInfo

from pygeomag import GeoMag
from timezonefinder import TimezoneFinder

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KAABA = (21.4225, 39.8262)
PLAY = "https://play.google.com/store/apps/details?id=com.adahly.app"
SITE = "https://adahly.com"
TODAY = "2026-12-11"
POINTS = ["north", "north-northeast", "northeast", "east-northeast", "east", "east-southeast",
          "southeast", "south-southeast", "south", "south-southwest", "southwest",
          "west-southwest", "west", "west-northwest", "northwest", "north-northwest"]
# Other names people search for (from Search Console: "qibla direction calicut").
# Keyed by (country code, city name as in the city list).
ALIASES = {
    ("IN", "Kozhikode"): ["Calicut"], ("IN", "Cochin"): ["Kochi", "Ernakulam"],
    ("IN", "Thiruvananthapuram"): ["Trivandrum"], ("IN", "Thrissur"): ["Trichur"],
    ("IN", "Kollam"): ["Quilon"], ("IN", "Mumbai"): ["Bombay"], ("IN", "Chennai"): ["Madras"],
    ("IN", "Kolkata"): ["Calcutta"], ("IN", "Bengaluru"): ["Bangalore"], ("IN", "Mysore"): ["Mysuru"],
    ("IN", "Mangalore"): ["Mangaluru"], ("IN", "Pune"): ["Poona"], ("IN", "Varanasi"): ["Banaras", "Benares"],
    ("IN", "Allahabad"): ["Prayagraj"], ("IN", "Vadodara"): ["Baroda"], ("IN", "Bhubaneshwar"): ["Bhubaneswar"],
    ("IN", "Dehra Dun"): ["Dehradun"], ("IN", "Visakhapatnam"): ["Vizag"], ("IN", "Tiruchirappalli"): ["Trichy"],
    ("SA", "Mecca"): ["Makkah"], ("SA", "Medina"): ["Madinah"], ("SA", "Jeddah"): ["Jiddah"],
    ("VN", "Ho Chi Minh City"): ["Saigon"], ("UA", "Kyiv"): ["Kiev"], ("BD", "Chittagong"): ["Chattogram"],
}
# How people search for the qibla in their own language (Search Console showed
# "kıble finder" and "arah kiblat cimahi"). (lang, dir, phrase with {c} city, {b} bearing).
LOCAL = {}
for cc in ("ID",): LOCAL[cc] = ("id", "ltr", "Arah kiblat di {c}: {b}° dari utara sejati")
for cc in ("MY", "BN", "SG"): LOCAL[cc] = ("ms", "ltr", "Arah kiblat {c}: {b}° dari utara benar")
for cc in ("TR",): LOCAL[cc] = ("tr", "ltr", "{c} kıble yönü: gerçek kuzeyden {b}°")
for cc in ("SA", "AE", "QA", "KW", "OM", "BH", "EG", "JO", "IQ", "SY", "LB", "PS", "YE", "LY", "SD", "MA", "DZ", "TN", "MR"):
    LOCAL[cc] = ("ar", "rtl", "اتجاه القبلة في {c}: {b}° من الشمال الحقيقي")
for cc in ("PK",): LOCAL[cc] = ("ur", "rtl", "{c} میں قبلہ کا رخ: اصل شمال سے {b}°")
for cc in ("BD",): LOCAL[cc] = ("bn", "ltr", "{c}-এ কিবলার দিক: প্রকৃত উত্তর থেকে {b}°")
for cc in ("FR", "BE", "SN", "CI", "ML", "NE", "BF", "GN", "CM", "TD"):
    LOCAL[cc] = ("fr", "ltr", "Direction de la qibla à {c} : {b}° depuis le nord géographique")
for cc in ("IR",): LOCAL[cc] = ("fa", "rtl", "جهت قبله در {c}: {b} درجه از شمال جغرافیایی")
for cc in ("DE", "AT"): LOCAL[cc] = ("de", "ltr", "Qibla-Richtung in {c}: {b}° von geografisch Nord")
POPULAR = {"IN", "PK", "BD", "ID", "MY", "SA", "AE", "QA", "KW", "OM", "BH", "EG", "TR", "NG", "MA", "DZ", "IR", "IQ",
           "GB", "US", "CA", "AU", "DE", "FR", "NL", "LK", "MV", "SG", "ZA", "KE"}
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; font-src 'self'; "
       "script-src {s}; object-src 'none'; base-uri 'self'; form-action 'none'")
LANTERN = ('<svg width="34" height="34" viewBox="0 0 64 64" aria-hidden="true"><path d="M26 11a6 6 0 0 1 12 0" '
           'fill="none" stroke="#F4B43C" stroke-width="3.5" stroke-linecap="round"/><path d="M20 18 25 11h14l5 7z" '
           'fill="#F4B43C"/><rect x="17" y="18" width="30" height="32" rx="9" fill="none" stroke="#F4B43C" '
           'stroke-width="3.5"/><path d="M32 25c4 4.5 5.5 8 5.5 10.5a5.5 5.5 0 0 1-11 0c0-2.5 1.5-6 5.5-10.5z" '
           'fill="#F4B43C"/><path d="M21 50h22l-3 6H24z" fill="#F4B43C"/></svg>')


def bearing(lat, lon):
    p1, p2, dl = math.radians(lat), math.radians(KAABA[0]), math.radians(KAABA[1] - lon)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def distance(lat, lon, to=KAABA):
    p1, p2 = math.radians(lat), math.radians(to[0])
    dp, dl = p2 - p1, math.radians(to[1] - lon)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def subsolar(t):
    """Where the sun is overhead at UTC time t (Meeus, low precision, ~0.01°)."""
    jd = (t - dt.datetime(2000, 1, 1, 12)).total_seconds() / 86400 + 2451545.0
    T = (jd - 2451545.0) / 36525
    L0 = (280.46646 + 36000.76983 * T + 0.0003032 * T * T) % 360
    M = math.radians(357.52911 + 35999.05029 * T - 0.0001537 * T * T)
    C = ((1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(M)
         + (0.019993 - 0.000101 * T) * math.sin(2 * M) + 0.000289 * math.sin(3 * M))
    om = math.radians(125.04 - 1934.136 * T)
    lam = math.radians(L0 + C - 0.00569 - 0.00478 * math.sin(om))
    eps = math.radians(23 + (26 + (21.448 - 46.815 * T) / 60) / 60 + 0.00256 * math.cos(om))
    dec = math.asin(math.sin(eps) * math.sin(lam))
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    gmst = (280.46061837 + 360.98564736629 * (jd - 2451545.0)) % 360
    return math.degrees(dec), (math.degrees(ra) - gmst + 540) % 360 - 180


def arc(a, b):
    """Angle in degrees between two points on the globe."""
    p1, p2, dl = math.radians(a[0]), math.radians(b[0]), math.radians(b[1] - a[1])
    c = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def sun_over_kaaba(year):
    """The two moments in a year when the sun is directly above the Kaaba
    (late May and mid July), to the minute, in UTC."""
    out = []
    for month in (5, 7):
        t, best = dt.datetime(year, month, 1), None
        while t.month == month:
            d = arc(subsolar(t), KAABA)
            if best is None or d < best[0]:
                best = (d, t)
            t += dt.timedelta(minutes=1)
        out.append(best[1])
    return out


def point(b):
    return POINTS[round(b / 22.5) % 16]


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


e = html.escape


def dial(b):
    """The compass with the qibla needle, drawn in SVG (no script)."""
    ticks = "".join(
        f'<line x1="120" y1="14" x2="120" y2="{26 if i % 3 == 0 else 20}" transform="rotate({i * 30} 120 120)"/>'
        for i in range(12))
    return f'''<svg class="q-dial" viewBox="0 0 240 240" role="img" aria-label="Compass: the qibla is {b:.0f} degrees from north">
  <circle cx="120" cy="120" r="112" class="q-face"/>
  <g class="q-ticks">{ticks}</g>
  <g class="q-cardinal"><text x="120" y="44">N</text><text x="200" y="125">E</text><text x="120" y="206">S</text><text x="40" y="125">W</text></g>
  <g transform="rotate({b:.1f} 120 120)"><line x1="120" y1="120" x2="120" y2="40" class="q-arm"/><rect x="110" y="22" width="20" height="20" rx="3" class="q-kaaba"/><rect x="110" y="27" width="20" height="3" class="q-band"/></g>
  <circle cx="120" cy="120" r="7" class="q-hub"/>
</svg>'''


def fit(*parts, limit=160):
    """Join sentences until the next would pass the search-snippet limit (Bing
    flags descriptions over 160 characters)."""
    out = ""
    for part in parts:
        if part and len((out + " " + part).strip()) <= limit:
            out = (out + " " + part).strip()
    return out


def page(path, title, desc, body, ld, script=False, crumbs=None, scripts=None, app=None):
    app = app or ('Qibla, prayer times and the Quran in one app', 'Adahly finds the qibla with your phone’s compass, corrected to true north, and works offline. It also gives accurate prayer times and alerts, a prayer tracker and the Quran in Arabic. Free, with no ads.')
    scripts = scripts or (['/qibla/qibla.js'] if script else [])
    canonical = SITE + path
    crumbs = crumbs or []
    nav = " › ".join(f'<a href="{u}">{e(n)}</a>' for n, u in crumbs[:-1]) + (
        f" › <span>{e(crumbs[-1][0])}</span>" if crumbs else "")
    graph = list(ld)
    if crumbs:
        graph.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(crumbs)]})
    data = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="{CSP.format(s="'self'" if scripts else "'none'")}">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{e(title)}</title>
  <meta name="description" content="{e(desc)}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
  <meta name="theme-color" content="#0D4A3F">
  <meta property="og:site_name" content="Adahly">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(desc)}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:type" content="website">
  <meta property="og:image" content="{SITE}/og.jpg">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="canonical" href="{canonical}">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/styles.css">
  <script type="application/ld+json">{data}</script>
</head>
<body>
<header class="hero doc-header">
  <div class="wrap">
    <nav class="nav" aria-label="Main">
      <a class="brand" href="/">{LANTERN}
        Adahly
      </a>
      <div class="nav-links"><a href="/">Home</a><a href="/prayer-times/">Prayer times</a><a href="/qibla/">Qibla</a><a href="/ramadan/2027/">Ramadan 2027</a><a class="pill" href="{PLAY}" rel="noopener">Get the app</a></div>
    </nav>
  </div>
</header>
<main class="doc q-doc">
{f'  <p class="crumbs">{nav}</p>' if crumbs else ''}
{body}
  <aside class="q-app">
    <div>
      <h2>{e(app[0])}</h2>
      <p>{e(app[1])}</p>
    </div>
    <a class="btn" href="{PLAY}" rel="noopener">Get Adahly on Google Play</a>
  </aside>
</main>
<footer>
  <div class="wrap">
    <span>© 2026 Adahly · City data from <a href="https://www.geonames.org/">GeoNames</a> (CC BY 4.0)</span>
    <nav aria-label="Legal">
      <a href="/prayer-times/">Prayer times</a>
      <a href="/qibla/">Qibla finder</a>
      <a href="/qibla/how-to-find-the-qibla/">How to find the qibla</a>
      <a href="/ramadan/2027/">Ramadan 2027</a>
      <a href="/privacy.html">Privacy policy</a>
      <a href="/terms.html">Terms</a>
    </nav>
  </div>
</footer>
{"".join(f'<script src="{u}" defer></script>' for u in scripts)}
</body>
</html>
'''


def faq_ld(items):
    strip = lambda h: html.unescape(re.sub(r"<[^>]+>", "", h))
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": strip(q), "acceptedAnswer": {"@type": "Answer", "text": strip(a)}}
        for q, a in items]}


def faq_html(items):
    return '  <section class="faq">\n' + "".join(
        f"    <details><summary>{q}</summary><p>{a}</p></details>\n" for q, a in items) + "  </section>"


def write(path, text):
    full = os.path.join(ROOT, path.lstrip("/"), "index.html") if path.endswith("/") else os.path.join(ROOT, path.lstrip("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        f.write(text)


def main():
    countries = json.load(open(os.path.join(ROOT, "tools/data/countries.json")))
    rows = []
    for line in open(os.path.join(ROOT, "tools/data/cities.tsv")):
        name, cc, lat, lon, pop = line.rstrip("\n").split("\t")
        if cc in countries:
            rows.append({"name": name, "cc": cc, "lat": float(lat), "lon": float(lon), "pop": int(pop)})
    rows.sort(key=lambda r: -r["pop"])

    # Qibla pages: every city of 100,000+, Indian towns of 50,000+ (owner is in
    # Kerala) and each country's five largest. Prayer-time and Ramadan pages:
    # the "core" set, cities of 300,000+ and each country's five largest.
    by_cc = defaultdict(list)
    for r in rows:
        by_cc[r["cc"]].append(r)
    chosen, seen = [], set()
    for r in rows:
        top = by_cc[r["cc"]].index(r) < 5
        key = (r["cc"], slug(r["name"]))
        if (r["pop"] >= 100000 or (r["cc"] == "IN" and r["pop"] >= 50000) or top) and key[1] and key not in seen:
            seen.add(key)
            r["core"] = r["pop"] >= 300000 or top
            chosen.append(r)
    for r in chosen:
        r["cslug"] = slug(countries[r["cc"]])
        r["path"] = f'/qibla/{r["cslug"]}/{slug(r["name"])}/'
        r["b"] = bearing(r["lat"], r["lon"])
        r["d"] = distance(r["lat"], r["lon"])
        r["tz"] = None

    # Start clean so removed cities don't leave stale pages.
    for d in os.listdir(os.path.join(ROOT, "qibla")):
        full = os.path.join(ROOT, "qibla", d)
        if os.path.isdir(full):
            shutil.rmtree(full)

    groups = defaultdict(list)
    for r in chosen:
        groups[r["cc"]].append(r)
    urls = []

    # Compass correction and the sun method, worked out once per city.
    magnetic = GeoMag(coefficients_file="wmm/WMM_2025.COF")
    zones = TimezoneFinder()
    moments = sun_over_kaaba(int(TODAY[:4]) + 1)

    # City pages.
    for r in chosen:
        city, country = r["name"], countries[r["cc"]]
        b, d = r["b"], r["d"]
        at_kaaba = d < 30
        near = sorted((o for o in chosen if o is not r), key=lambda o: distance(r["lat"], r["lon"], (o["lat"], o["lon"])))[:8]
        decl = magnetic.calculate(glat=r["lat"], glon=r["lon"], alt=0, time=float(TODAY[:4]) + 1).d
        mag = (b - decl) % 360
        side = "east" if decl > 0 else "west"
        variation = (f"Magnetic north in {city} is almost the same as true north (under half a degree)."
                     if abs(decl) < 0.5 else
                     f"Magnetic north in {city} is {abs(decl):.1f}° {side} of true north, so a compass needs {mag:.0f}°, not {b:.0f}°.")
        turn = (f"Find north on your compass, then turn clockwise (to your right) until it reads {mag:.0f}°." if mag <= 180
                else f"Find north on your compass, then turn anticlockwise (to your left) by {360 - mag:.0f}°, until it reads {mag:.0f}°.")
        tz = r["tz"] = zones.timezone_at(lat=r["lat"], lng=r["lon"])
        sun_rows, sun_seen = [], 0
        for m in moments:
            altitude = 90 - arc((r["lat"], r["lon"]), subsolar(m))
            local = m.replace(tzinfo=dt.timezone.utc).astimezone(ZoneInfo(tz)) if tz else None
            when = (f"{local.day} {local:%B %Y}, {local:%I:%M %p}".replace(" 0", " ") + " local time") if local else f"{m:%d %B %Y}, {m:%H:%M} UTC"
            seen = altitude > 3
            sun_seen += seen
            sun_rows.append(f'    <li><b>{e(when)}</b> <span>{"the sun is up: face it" if seen else "the sun is below the horizon here"}</span></li>\n')
        sun_text = (f"Twice a year, at the moments below, the sun stands directly above the Kaaba, so from {city} the qibla is exactly "
                    f"towards the sun. Face the sun (your shadow falls straight behind you) and you face the qibla. "
                    f"Mark the direction with a landmark to use all year.") if sun_seen else (
                    f"Twice a year, at the moments below, the sun stands directly above the Kaaba, but it is below the horizon in {city}, "
                    f"so use a compass ({mag:.0f}°) or a landmark instead.")
        if at_kaaba:
            sun_rows, variation = [], "In Makkah you can see the Kaaba or the Masjid al-Haram: face it directly."
            turn = "Face the Kaaba directly."
            sun_text = "At these moments the sun stands directly above the Kaaba itself."
        alt = ALIASES.get((r["cc"], city), [])
        known = f"{city} ({', '.join(alt)})" if alt else city
        r["known"] = known
        if at_kaaba:
            answer = f"{city} is in Makkah, by the Kaaba: face the Kaaba directly."
            title = f"Qibla Direction in {known}, {country} | Adahly"
        else:
            answer = (f"The qibla in {known}, {country} is {b:.1f}° from true north, {point(b)}. "
                      f"Makkah is about {round(d):,} km away.")
            title = f"Qibla Direction in {known}, {country}: {b:.0f}° {point(b).title()} | Adahly"
        loc = LOCAL.get(r["cc"]) if not at_kaaba else None
        local_line = loc[2].format(c=city, b=f"{b:.0f}") if loc else ""
        desc = (fit(f"{city} is in Makkah: face the Kaaba directly.", "Free qibla finder by Adahly.") if at_kaaba else
                fit(f"Qibla in {known}: {b:.0f}° from true north ({point(b)}), {mag:.0f}° on a compass.",
                    f"Makkah is {round(d):,} km away.", f"{local_line}." if loc else "", "Free qibla finder."))
        items = [
            (f"Which direction is the qibla in {e(known)}?", e(answer)),
            (f"How do I find the qibla in {e(city)} with a compass?",
             e(f"{turn} {variation}")),
            (f"Can I find the qibla in {e(city)} with the sun?", e(
                (f"Yes, twice a year: on {moments[0].day} {moments[0]:%B} and {moments[1].day} {moments[1]:%B}, when the sun is directly above the Kaaba. "
                 f"Face the sun at that moment and you face the qibla. The exact local times are listed on this page.") if sun_seen
                else f"Not with the twice-yearly method: when the sun is above the Kaaba, it is below the horizon in {city}. Use a compass ({mag:.0f}°) instead.")),
            ("Is this the same direction for every masjid in the city?",
             e(f"Within a city the direction changes by less than a degree, so {b:.0f}° works anywhere in {city}. If a local masjid is nearby, its mihrab is a good check.")),
        ]
        live = f'/qibla/?lat={r["lat"]:.4f}&amp;lon={r["lon"]:.4f}&amp;name={e(city.replace(" ", "+"))}'
        body = f'''  <h1>Qibla direction in {e(known)}</h1>
  <div class="q-card">
    {dial(b) if not at_kaaba else ''}
    <div class="q-facts">
      <p class="q-big">{'Face the Kaaba' if at_kaaba else f'{b:.1f}°'}</p>
      <p class="q-sub">{'You are in Makkah' if at_kaaba else f'from true north · {point(b)}'}</p>
      <dl>
        <div><dt>On a compass</dt><dd>{'Face the Kaaba' if at_kaaba else f'{mag:.0f}° magnetic'}</dd></div>
        <div><dt>Distance to the Kaaba</dt><dd>{round(d):,} km</dd></div>
        <div><dt>City</dt><dd>{e(city)}, {e(country)}</dd></div>
        <div><dt>Coordinates</dt><dd>{r["lat"]:.4f}, {r["lon"]:.4f}</dd></div>
      </dl>
      <a class="btn q-btn" href="{live}">Open the live qibla compass</a>
    </div>
  </div>
  <p class="lead">{e(answer)} {'' if at_kaaba else e(turn)}</p>
{f'  <p class="q-local" lang="{loc[0]}" dir="{loc[1]}">{e(local_line)}</p>' if loc else ''}
  <h2>How to face the qibla in {e(city)}</h2>
  <ol class="q-steps">
    <li>Hold a compass or your phone flat, away from metal and magnets.</li>
    <li>{e(turn)}</li>
    <li>Use a landmark in that direction (a building, a road, a window) so you can face it again without the compass.</li>
  </ol>
  <p>{e(variation)}{'' if at_kaaba else f' The Adahly app and the <a href="{live}">live compass</a> correct for this automatically.'}</p>
  <h2>Find the qibla in {e(city)} with the sun</h2>
  <p>{e(sun_text)}</p>
  <ul class="q-sun">
{"".join(sun_rows)}  </ul>
{f"""  <p class="q-links"><a href="/prayer-times/{r['cslug']}/{slug(city)}/">Prayer times in {e(city)}</a> · <a href="/ramadan/2027/{r['cslug']}/{slug(city)}/">Ramadan 2027 in {e(city)}</a> · <a href="/qibla/how-to-find-the-qibla/">How to find the qibla</a></p>""" if r.get('core') else '  <p class="q-links"><a href="/qibla/how-to-find-the-qibla/">How to find the qibla, step by step</a></p>'}
  <h2>Qibla direction in nearby cities</h2>
  <ul class="q-cities">
{"".join(f'    <li><a href="{o["path"]}">{e(o["name"])}</a><span>{o["b"]:.0f}° {point(o["b"])}</span></li>{chr(10)}' for o in near)}  </ul>
  <h2>Questions</h2>
{faq_html(items)}'''
        crumbs = [("Home", "/"), ("Qibla finder", "/qibla/"), (country, f'/qibla/{r["cslug"]}/'), (city, r["path"])]
        write(r["path"], page(r["path"], title, desc, body, [faq_ld(items)], crumbs=crumbs))
        urls.append(r["path"])

    # Country pages.
    country_links = []
    for cc, cities in sorted(groups.items(), key=lambda kv: countries[kv[0]]):
        country, cslug = countries[cc], cities[0]["cslug"]
        bs = [c["b"] for c in cities if c["d"] >= 30]
        span = (f"from {min(bs):.0f}° to {max(bs):.0f}°" if bs and max(bs) - min(bs) >= 1
                else (f"about {bs[0]:.0f}°" if bs else ""))
        main_city = cities[0]
        lead = (f"In {country} the qibla is {span} from true north, depending on the city. "
                f"In {main_city['name']} it is {main_city['b']:.1f}°, {point(main_city['b'])}." if bs
                else f"{country} is in Makkah’s region: face the Kaaba directly.")
        rows_html = "".join(
            f'    <tr><td><a href="{c["path"]}">{e(c["name"])}</a></td><td>{c["b"]:.1f}°</td><td>{point(c["b"])}</td><td>{round(c["d"]):,} km</td></tr>\n'
            for c in sorted(cities, key=lambda c: c["name"]))
        items = [(f"Which direction is the qibla in {e(country)}?", e(lead)),
                 ("Why is the qibla different in each city?",
                  "The qibla is the shortest path on the globe to the Kaaba in Makkah, so its angle from north changes with where you stand.")]
        body = f'''  <h1>Qibla direction in {e(country)}</h1>
  <p class="lead">{e(lead)}</p>
  <div class="q-table"><table>
    <thead><tr><th>City</th><th>Qibla</th><th>Direction</th><th>To Makkah</th></tr></thead>
    <tbody>
{rows_html}    </tbody>
  </table></div>
  <p>Not listed? <a href="/qibla/">Use the qibla finder</a> with your location or any town, or read <a href="/qibla/how-to-find-the-qibla/">how to find the qibla</a>.</p>
  <h2>Questions</h2>
{faq_html(items)}'''
        path = f"/qibla/{cslug}/"
        title = f"Qibla Direction in {country}: Every City | Adahly"
        crumbs = [("Home", "/"), ("Qibla finder", "/qibla/"), (country, path)]
        cdesc = fit(f"Qibla direction in {country}: {span} from true north, depending on the city." if bs else lead,
                    f"{main_city['name']}: {main_city['b']:.0f}°." if bs else "", "Every city, with a compass reading.")
        write(path, page(path, title, cdesc, body, [faq_ld(items)], crumbs=crumbs))
        urls.append(path)
        country_links.append((cc, f'      <li><a href="{path}">{e(country)}</a></li>\n'))

    # The finder.
    items = [
        ("What is the qibla?", "The qibla is the direction of the Kaaba in Makkah, which Muslims face in salah. From anywhere in the world it is given as an angle from true north, along the shortest path on the globe."),
        ("How does this qibla finder work?", "It works out the angle from your location to the Kaaba with great-circle maths, the same method used by masjids and prayer apps. On a phone it can also use your compass and tell you which way to turn."),
        ("Is my location sent anywhere?", "No. Your location is used in your browser to work out the direction and is never sent to us or anyone else. The page sets no cookies."),
        ("How do I find the qibla without a compass?", "Use the angle from true north with a known landmark or map. Many cities have a masjid whose mihrab faces the qibla. The Adahly app also shows the direction on a compass corrected to true north."),
        ("Why does my phone’s compass differ from the angle?", "Phone compasses point to magnetic north, which can differ from true north by a few degrees depending on where you are. Metal and magnets nearby also disturb them: hold the phone flat and move it in a figure 8 to recalibrate."),
    ]
    app_ld = {"@type": "WebApplication", "name": "Adahly Qibla Finder", "url": SITE + "/qibla/",
              "applicationCategory": "UtilitiesApplication", "operatingSystem": "Any (web browser)",
              "isAccessibleForFree": True, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
              "description": "Find the qibla direction online from your location or any city, with a live compass on phones."}
    body = f'''  <h1>Qibla finder</h1>
  <p class="lead">Find the qibla direction from wherever you are, free and online. Use your location or search for a city: you’ll get the angle from true north, and on a phone, a live compass.</p>
  <p class="fine">Also called a qiblah finder or qibla compass: <span lang="id">pencari arah kiblat</span> · <span lang="tr">kıble bulucu</span> · <span lang="ar" dir="rtl">اتجاه القبلة</span> · <span lang="ur" dir="rtl">قبلہ رخ</span> · <span lang="fr">direction de la qibla</span>.</p>
  <div class="q-card q-tool">
    <svg class="q-dial" viewBox="0 0 240 240" role="img" aria-label="Qibla compass">
      <g id="q-rose">
        <circle cx="120" cy="120" r="112" class="q-face"/>
        <g class="q-ticks">{"".join(f'<line x1="120" y1="14" x2="120" y2="{26 if i % 3 == 0 else 20}" transform="rotate({i * 30} 120 120)"/>' for i in range(12))}</g>
        <g class="q-cardinal"><text x="120" y="44">N</text><text x="200" y="125">E</text><text x="120" y="206">S</text><text x="40" y="125">W</text></g>
      </g>
      <g id="q-needle" style="display:none"><line x1="120" y1="120" x2="120" y2="40" class="q-arm"/><rect x="110" y="22" width="20" height="20" rx="3" class="q-kaaba"/><rect x="110" y="27" width="20" height="3" class="q-band"/></g>
      <circle cx="120" cy="120" r="7" class="q-hub"/>
      <path id="q-top" d="M120 2 L128 14 L112 14 Z" class="q-top" style="display:none"/>
    </svg>
    <div class="q-facts">
      <button type="button" class="btn q-btn" id="q-locate">Use my location</button>
      <div class="q-search">
        <label for="q-city">or search for a city</label>
        <input id="q-city" type="search" autocomplete="off" placeholder="e.g. Kozhikode, London, Jakarta">
        <ul id="q-list" class="q-list"></ul>
      </div>
      <div id="q-result" hidden>
        <p class="q-place" id="q-place"></p>
        <p class="q-big" id="q-deg"></p>
        <p class="q-sub" id="q-words"></p>
        <p class="q-sub" id="q-dist"></p>
        <p id="q-turn" class="q-turn" hidden></p>
        <button type="button" class="btn q-btn q-ghost" id="q-compass">Use my phone’s compass</button>
        <p class="q-help" id="q-help" role="alert" hidden></p>
        <a id="q-more" hidden>More about this city</a>
      </div>
      <p class="q-status" id="q-status" role="status"></p>
      <noscript><p>The live finder needs JavaScript. Pick your country below to see the qibla for your city.</p></noscript>
    </div>
  </div>
  <p class="fine">Your location stays in your browser. Nothing is sent or stored. New to this? Read <a href="/qibla/how-to-find-the-qibla/">how to find the qibla, step by step</a>.</p>
  <h2>Qibla direction by country</h2>
  <ul class="q-countries">
{"".join(l for cc, l in country_links if cc in POPULAR)}  </ul>
  <details class="q-all">
    <summary>All {len(country_links)} countries</summary>
    <ul class="q-countries">
{"".join(l for cc, l in country_links)}    </ul>
  </details>
  <h2>Questions</h2>
{faq_html(items)}'''
    title = "Qibla Finder: Find the Qibla Direction Online | Adahly"
    desc = ("Free online qibla finder: find the qibla direction to the Kaaba from your location or any city, "
            "with a live compass on your phone. No sign-up, nothing stored.")
    write("/qibla/", page("/qibla/", title, desc, body, [app_ld, faq_ld(items)], script=True,
                          crumbs=[("Home", "/"), ("Qibla finder", "/qibla/")]))

    # The finder's search list: [name, cc, lat, lon, page or 0], largest first.
    pages = {(r["cc"], r["name"]): r["path"][len("/qibla/"):-1] for r in chosen}
    data = {"c": countries, "r": [[r["name"], r["cc"], round(r["lat"], 3), round(r["lon"], 3),
                                   pages.get((r["cc"], r["name"]), 0)] for r in rows]}
    # Old and other names find the same city in the search box.
    by_name = {(r["cc"], r["name"]): r for r in rows}
    for (cc, name), alts in ALIASES.items():
        r = by_name.get((cc, name))
        if r:
            for a in alts:
                data["r"].append([f"{a} ({name})", cc, round(r["lat"], 3), round(r["lon"], 3), pages.get((cc, name), 0)])
    with open(os.path.join(ROOT, "qibla/cities.json"), "w") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

    from build_times import build_times, build_guide
    urls += build_guide(page, write, faq_ld, faq_html)
    urls += build_times([r for r in chosen if r.get("core") and r.get("tz")], countries, page, write, faq_ld, faq_html, fit, slug, POPULAR)

    # Sitemap.
    entries = [("/", TODAY), ("/qibla/", TODAY)] + [(u, TODAY) for u in urls] + [
        ("/privacy.html", "2026-11-14"), ("/terms.html", "2026-11-13")]
    with open(os.path.join(ROOT, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u, d in entries:
            f.write(f"  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>\n")
        f.write("</urlset>\n")
    print(f"{len(urls)} pages in the sitemap; {len(chosen)} qibla city pages, {len(groups)} country pages, {len(rows)} searchable cities")


if __name__ == "__main__":
    main()
