"""Builds the qibla pages of adahly.com from the offline city list.

  python3 tools/build_qibla.py

Writes qibla/index.html (the finder), qibla/<country>/index.html,
qibla/<country>/<city>/index.html, qibla/cities.json (the finder's search
list) and sitemap.xml. City data: GeoNames (CC BY 4.0).
"""
import html
import json
import math
import os
import re
import shutil
import unicodedata
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KAABA = (21.4225, 39.8262)
PLAY = "https://play.google.com/store/apps/details?id=com.adahly.app"
SITE = "https://adahly.com"
TODAY = "2026-12-11"
POINTS = ["north", "north-northeast", "northeast", "east-northeast", "east", "east-southeast",
          "southeast", "south-southeast", "south", "south-southwest", "southwest",
          "west-southwest", "west", "west-northwest", "northwest", "north-northwest"]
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


def page(path, title, desc, body, ld, script=False, crumbs=None):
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
  <meta http-equiv="Content-Security-Policy" content="{CSP.format(s="'self'" if script else "'none'")}">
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
      <div class="nav-links"><a href="/">Home</a><a href="/qibla/">Qibla finder</a><a class="pill" href="{PLAY}" rel="noopener">Get the app</a></div>
    </nav>
  </div>
</header>
<main class="doc q-doc">
{f'  <p class="crumbs">{nav}</p>' if crumbs else ''}
{body}
  <aside class="q-app">
    <div>
      <h2>Qibla, prayer times and the Quran in one app</h2>
      <p>Adahly finds the qibla with your phone’s compass, corrected to true north, and works offline. It also gives accurate prayer times and alerts, a prayer tracker and the Quran in Arabic. Free, with no ads.</p>
    </div>
    <a class="btn" href="{PLAY}" rel="noopener">Get Adahly on Google Play</a>
  </aside>
</main>
<footer>
  <div class="wrap">
    <span>© 2026 Adahly · City data from <a href="https://www.geonames.org/">GeoNames</a> (CC BY 4.0)</span>
    <nav aria-label="Legal">
      <a href="/qibla/">Qibla finder</a>
      <a href="/privacy.html">Privacy policy</a>
      <a href="/terms.html">Terms</a>
    </nav>
  </div>
</footer>
{'<script src="/qibla/qibla.js" defer></script>' if script else ''}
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

    # Pages for every city of 300,000+, and the five largest of each country.
    by_cc = defaultdict(list)
    for r in rows:
        by_cc[r["cc"]].append(r)
    chosen, seen = [], set()
    for r in rows:
        top = by_cc[r["cc"]].index(r) < 5
        key = (r["cc"], slug(r["name"]))
        if (r["pop"] >= 300000 or top) and key[1] and key not in seen:
            seen.add(key)
            chosen.append(r)
    for r in chosen:
        r["cslug"] = slug(countries[r["cc"]])
        r["path"] = f'/qibla/{r["cslug"]}/{slug(r["name"])}/'
        r["b"] = bearing(r["lat"], r["lon"])
        r["d"] = distance(r["lat"], r["lon"])

    # Start clean so removed cities don't leave stale pages.
    for d in os.listdir(os.path.join(ROOT, "qibla")):
        full = os.path.join(ROOT, "qibla", d)
        if os.path.isdir(full):
            shutil.rmtree(full)

    groups = defaultdict(list)
    for r in chosen:
        groups[r["cc"]].append(r)
    urls = []

    # City pages.
    for r in chosen:
        city, country = r["name"], countries[r["cc"]]
        b, d = r["b"], r["d"]
        at_kaaba = d < 30
        near = sorted((o for o in chosen if o is not r), key=lambda o: distance(r["lat"], r["lon"], (o["lat"], o["lon"])))[:8]
        turn = (f"Face north, then turn clockwise (to your right) by {b:.0f}°." if b <= 180
                else f"Face north, then turn anticlockwise (to your left) by {360 - b:.0f}°.")
        if at_kaaba:
            answer = f"{city} is in Makkah, by the Kaaba: face the Kaaba directly."
            title = f"Qibla Direction in {city}, {country} | Adahly"
        else:
            answer = (f"The qibla in {city}, {country} is {b:.1f}° from true north, {point(b)}. "
                      f"Makkah is about {round(d):,} km away.")
            title = f"Qibla Direction in {city}, {country}: {b:.0f}° {point(b).title()} | Adahly"
        desc = (answer + " Find it with any compass, or use the free Adahly qibla finder.")[:300]
        items = [
            (f"Which direction is the qibla in {e(city)}?", e(answer)),
            (f"How do I find the qibla in {e(city)} with a compass?",
             e(f"{turn} Phone compasses point to magnetic north, which can be a few degrees off true north; the Adahly app corrects for this automatically.")),
            ("Is this the same direction for every masjid in the city?",
             e(f"Within a city the direction changes by less than a degree, so {b:.0f}° works anywhere in {city}. If a local masjid is nearby, its mihrab is a good check.")),
        ]
        live = f'/qibla/?lat={r["lat"]:.4f}&amp;lon={r["lon"]:.4f}&amp;name={e(city.replace(" ", "+"))}'
        body = f'''  <h1>Qibla direction in {e(city)}</h1>
  <div class="q-card">
    {dial(b) if not at_kaaba else ''}
    <div class="q-facts">
      <p class="q-big">{'Face the Kaaba' if at_kaaba else f'{b:.1f}°'}</p>
      <p class="q-sub">{'You are in Makkah' if at_kaaba else f'from true north · {point(b)}'}</p>
      <dl>
        <div><dt>Distance to the Kaaba</dt><dd>{round(d):,} km</dd></div>
        <div><dt>City</dt><dd>{e(city)}, {e(country)}</dd></div>
        <div><dt>Coordinates</dt><dd>{r["lat"]:.4f}, {r["lon"]:.4f}</dd></div>
      </dl>
      <a class="btn q-btn" href="{live}">Open the live qibla compass</a>
    </div>
  </div>
  <p class="lead">{e(answer)} {'' if at_kaaba else e(turn)}</p>
  <h2>How to face the qibla in {e(city)}</h2>
  <ol class="q-steps">
    <li>Hold a compass or your phone flat, away from metal and magnets.</li>
    <li>{e(turn)}</li>
    <li>Use a landmark in that direction (a building, a road, a window) so you can face it again without the compass.</li>
  </ol>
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
  <p>Not listed? <a href="/qibla/">Use the qibla finder</a> with your location or any town.</p>
  <h2>Questions</h2>
{faq_html(items)}'''
        path = f"/qibla/{cslug}/"
        title = f"Qibla Direction in {country}: Every City | Adahly"
        crumbs = [("Home", "/"), ("Qibla finder", "/qibla/"), (country, path)]
        write(path, page(path, title, lead[:300], body, [faq_ld(items)], crumbs=crumbs))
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
  <p class="fine">Your location stays in your browser. Nothing is sent or stored.</p>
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
    with open(os.path.join(ROOT, "qibla/cities.json"), "w") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

    # Sitemap.
    entries = [("/", TODAY), ("/qibla/", TODAY)] + [(u, TODAY) for u in urls] + [
        ("/privacy.html", "2026-11-14"), ("/terms.html", "2026-11-13")]
    with open(os.path.join(ROOT, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u, d in entries:
            f.write(f"  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>\n")
        f.write("</urlset>\n")
    print(f"{len(chosen)} city pages, {len(groups)} country pages, {len(rows)} searchable cities")


if __name__ == "__main__":
    main()
