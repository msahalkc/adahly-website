"""Prayer-time pages, Ramadan 2027 timetables and the qibla guide.

Called by build_qibla.py (run that, not this). Times come from
tools/prayer_data.js (Node + the adhan library, the same methods as the
Adahly app); `npm install` in tools/ once.
"""
import datetime as dt
import html
import json
import os
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
e = html.escape
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
RAMADAN_START = dt.date(2027, 2, 8)   # 1 Ramadan 1448, Umm al-Qura
SCRIPTS = ["/prayer-times/adhan.min.js", "/prayer-times/methods.js", "/prayer-times/prayer.js"]

# How people search for prayer times in their own language.
PT_LOCAL = {}
for cc in ("IN", "PK", "BD", "AF", "NP"): PT_LOCAL[cc] = ("en", "Namaz time")
for cc in ("ID",): PT_LOCAL[cc] = ("id", "Jadwal sholat")
for cc in ("MY", "BN", "SG"): PT_LOCAL[cc] = ("ms", "Waktu solat")
for cc in ("TR",): PT_LOCAL[cc] = ("tr", "Namaz vakitleri")
for cc in ("SA", "AE", "QA", "KW", "OM", "BH", "EG", "JO", "IQ", "SY", "LB", "PS", "YE", "LY", "SD", "MA", "DZ", "TN", "MR"):
    PT_LOCAL[cc] = ("ar", "مواقيت الصلاة")
for cc in ("FR", "BE", "SN", "CI", "ML", "NE", "BF", "GN", "CM", "TD"): PT_LOCAL[cc] = ("fr", "Horaires de prière")
for cc in ("DE", "AT"): PT_LOCAL[cc] = ("de", "Gebetszeiten")

APP_PT = ("Prayer alerts on your phone",
          "The Adahly app works these times out on your phone, even offline, and alerts you at each prayer. It also has a gentle prayer tracker, the Quran in Arabic and the qibla. Free, with no ads.")
APP_RAMADAN = ("Ramadan mode in the Adahly app",
               "Adahly switches to Ramadan mode by itself: suhoor and iftar times with a countdown, a suhoor reminder and an iftar alert, a fast tracker, taraweeh and a daily goal to finish the Quran by Eid. Free, with no ads.")


def clean(path):
    """Remove generated folders under path, keep its files (scripts)."""
    full = os.path.join(ROOT, path)
    os.makedirs(full, exist_ok=True)
    for d in os.listdir(full):
        if os.path.isdir(os.path.join(full, d)):
            shutil.rmtree(os.path.join(full, d))


def compute(cities):
    tools = os.path.join(ROOT, "tools")
    payload = json.dumps([{"key": c["path"], "lat": c["lat"], "lon": c["lon"], "cc": c["cc"], "tz": c["tz"]} for c in cities])
    env = dict(os.environ, NODE_PATH=os.path.join(tools, "node_modules"), TZ="UTC")  # UTC-noon dates
    out = subprocess.run(["node", os.path.join(tools, "prayer_data.js")], input=payload, capture_output=True,
                         text=True, check=True, env=env)
    return json.loads(out.stdout)


def app_box(title, text):
    return title, text


def country_list(links, popular):
    pop = "".join(l for cc, l in links if cc in popular)
    allc = "".join(l for cc, l in links)
    return (f'  <ul class="q-countries">\n{pop}  </ul>\n  <details class="q-all">\n    <summary>All {len(links)} countries</summary>\n'
            f'    <ul class="q-countries">\n{allc}    </ul>\n  </details>\n')


def build_times(cities, countries, page, write, faq_ld, faq_html, fit, slug, popular):
    clean("prayer-times")
    clean("ramadan")
    data = compute(cities)
    urls = []
    groups = {}
    for c in cities:
        groups.setdefault(c["cc"], []).append(c)

    for c in cities:
        d = data[c["path"]]
        city, country, known = c["name"], countries[c["cc"]], c.get("known", c["name"])
        cs, ci = c["cslug"], slug(c["name"])
        label = d["label"]
        loc = PT_LOCAL.get(c["cc"])
        jan1 = d["year"][0]
        rows = "".join(
            f'    <tr><td>{s[1]} {MONTHS[s[0]][:3]}</td>' + "".join(f"<td>{v}</td>" for v in s[2:]) + "</tr>\n"
            for s in d["year"])

        # Prayer times.
        path = f"/prayer-times/{cs}/{ci}/"
        title = f"Prayer Times in {known} Today: Fajr to Isha | Adahly"
        if loc and len(title) < 50:
            title = f"Prayer Times in {known} Today ({loc[1]}) | Adahly"
        desc = fit(f"Prayer times in {known}, {country} today: Fajr, Sunrise, Dhuhr, Asr, Maghrib and Isha, and this month's timetable.",
                   f"{label} method.", "Free, no ads.")
        items = [
            (f"What are the prayer times in {e(known)} today?",
             e(f"They change a little every day. This page works out today's times for {city}. For example, on 1 January 2027: Fajr {jan1[2]}, Dhuhr {jan1[4]}, Asr {jan1[5]}, Maghrib {jan1[7]} and Isha {jan1[8]}.")),
            (f"Which calculation method is used for {e(city)}?",
             e(f"The {label} method, the one most used in {country}. The Adahly app lets you change it to match your masjid.")),
            ("Why are there two Asr times?",
             "The standard Asr (Shafi'i, Maliki, Hanbali) begins when an object's shadow equals its length; the Hanafi Asr begins when the shadow is twice its length, which is later. Follow the one your masjid uses."),
        ]
        body = f'''  <h1>Prayer times in {e(known)}</h1>
{f'  <p class="q-local" lang="{loc[0]}">{e(loc[1])} {e(city)}</p>' if loc else ''}
  <div class="q-card pt-card" id="pt-live" data-lat="{c['lat']:.4f}" data-lon="{c['lon']:.4f}" data-tz="{e(c['tz'])}" data-method="{d['method']}">
    <div class="q-facts">
      <p class="q-sub" id="pt-date">Today in {e(city)}</p>
      <p class="pt-next" id="pt-next">Next prayer</p>
      <ul class="pt-today" id="pt-today"><li><span>Fajr</span><b>{jan1[2]}</b></li><li><span>Sunrise</span><b>{jan1[3]}</b></li><li><span>Dhuhr</span><b>{jan1[4]}</b></li><li><span>Asr</span><b>{jan1[5]}</b></li><li><span>Asr (Hanafi)</span><b>{jan1[6]}</b></li><li><span>Maghrib</span><b>{jan1[7]}</b></li><li><span>Isha</span><b>{jan1[8]}</b></li></ul>
      <noscript><p class="fine">Shown: 1 January 2027. Turn on JavaScript for today's times, or see the table below.</p></noscript>
    </div>
  </div>
  <p class="fine">Times use the {e(label)} method, the most common in {e(country)}. Your local masjid may differ by a few minutes. Worked out in your browser: nothing is sent or stored.</p>
  <p class="q-links"><a href="/qibla/{cs}/{ci}/">Qibla direction in {e(city)}</a> · <a href="/ramadan/2027/{cs}/{ci}/">Ramadan 2027 in {e(city)}</a></p>
  <div id="pt-month-wrap" hidden>
    <h2>Prayer times in {e(city)}, <span id="pt-month-title"></span></h2>
    <div class="q-table"><table>
      <thead><tr><th>Day</th><th>Fajr</th><th>Sunrise</th><th>Dhuhr</th><th>Asr</th><th>Maghrib</th><th>Isha</th></tr></thead>
      <tbody id="pt-month"></tbody>
    </table></div>
  </div>
  <h2>Prayer times in {e(city)} through 2027</h2>
  <div class="q-table"><table>
    <thead><tr><th>Date</th><th>Fajr</th><th>Sunrise</th><th>Dhuhr</th><th>Asr</th><th>Asr (Hanafi)</th><th>Maghrib</th><th>Isha</th></tr></thead>
    <tbody>
{rows}    </tbody>
  </table></div>
  <h2>Questions</h2>
{faq_html(items)}'''
        crumbs = [("Home", "/"), ("Prayer times", "/prayer-times/"), (country, f"/prayer-times/{cs}/"), (city, path)]
        write(path, page(path, title, desc, body, [faq_ld(items)], crumbs=crumbs, scripts=SCRIPTS, app=APP_PT))
        urls.append(path)

        # Ramadan 2027.
        path = f"/ramadan/2027/{cs}/{ci}/"
        r1 = d["ramadan"][0]
        trs = []
        for i, (fajr, sunrise, maghrib, isha) in enumerate(d["ramadan"]):
            day = RAMADAN_START + dt.timedelta(days=i)
            odd = " class=\"odd-night\"" if i >= 19 and (i + 1) % 2 == 1 else ""
            trs.append(f'    <tr{odd}><td>{i + 1}</td><td>{day.day} {MONTHS[day.month - 1][:3]}</td><td>{day:%a}</td><td>{fajr}</td><td>{sunrise}</td><td>{maghrib}</td><td>{isha}</td></tr>\n')
        title = f"Ramadan 2027 in {known}: Suhoor & Iftar Times | Adahly"
        desc = fit(f"Ramadan 2027 timetable for {known}: suhoor and iftar times for all 29 days, from 8 February.",
                   f"Day 1: suhoor ends {r1[0]}, iftar {r1[2]}.", "Free, no ads.")
        items = [
            (f"When does Ramadan 2027 start in {e(city)}?",
             e("Ramadan 1448 is expected to begin on Monday 8 February 2027 by the Umm al-Qura calendar. In many countries it starts a day later, after the new moon is sighted, so follow your local masjid's announcement.")),
            (f"What time is iftar in {e(city)} on the first day of Ramadan?",
             e(f"On 8 February 2027, iftar (Maghrib) in {city} is at {r1[2]}, and suhoor ends at Fajr, {r1[0]}.")),
            ("When is Eid al-Fitr 2027?",
             "Around Tuesday 9 March 2027 if Ramadan lasts 29 days from 8 February, or a day later if it lasts 30 days or starts later where you live."),
        ]
        body = f'''  <h1>Ramadan 2027 in {e(known)}: suhoor and iftar times</h1>
  <p class="lead">Ramadan 1448 is expected to begin on <b>Monday 8 February 2027</b> (Umm al-Qura calendar). Suhoor ends at Fajr and iftar is at Maghrib. On the first day in {e(city)}: suhoor ends at <b>{r1[0]}</b>, iftar at <b>{r1[2]}</b>.</p>
  <div class="q-table"><table class="rt">
    <thead><tr><th>Day</th><th>Date</th><th></th><th>Suhoor ends (Fajr)</th><th>Sunrise</th><th>Iftar (Maghrib)</th><th>Isha</th></tr></thead>
    <tbody>
{"".join(trs)}    </tbody>
  </table></div>
  <p class="fine">Highlighted: the odd nights of the last ten (Laylat al-Qadr is sought in them). Times use the {e(label)} method; in many countries Ramadan starts a day after Umm al-Qura, so check your local masjid. Eid al-Fitr is expected around 9 March 2027.</p>
  <p class="q-links"><a href="/prayer-times/{cs}/{ci}/">Prayer times in {e(city)} today</a> · <a href="/qibla/{cs}/{ci}/">Qibla direction in {e(city)}</a></p>
  <h2>Questions</h2>
{faq_html(items)}'''
        crumbs = [("Home", "/"), ("Ramadan 2027", "/ramadan/2027/"), (country, f"/ramadan/2027/{cs}/"), (city, path)]
        write(path, page(path, title, desc, body, [faq_ld(items)], crumbs=crumbs, app=APP_RAMADAN))
        urls.append(path)

    # Country pages and indexes.
    pt_links, rm_links = [], []
    for cc, cs_ in sorted(groups.items(), key=lambda kv: countries[kv[0]]):
        country, cslug = countries[cc], cs_[0]["cslug"]
        label = data[cs_[0]["path"]]["label"]
        lst = sorted(cs_, key=lambda c: c["name"])
        path = f"/prayer-times/{cslug}/"
        rows = "".join(f'    <tr><td><a href="/prayer-times/{cslug}/{slug(c["name"])}/">{e(c["name"])}</a></td>'
                       f'<td>{data[c["path"]]["year"][0][2]}</td><td>{data[c["path"]]["year"][0][7]}</td></tr>\n' for c in lst)
        body = f'''  <h1>Prayer times in {e(country)}</h1>
  <p class="lead">Today's prayer times for every listed city in {e(country)}, using the {e(label)} method. Pick your city.</p>
  <div class="q-table"><table>
    <thead><tr><th>City</th><th>Fajr (1 Jan)</th><th>Maghrib (1 Jan)</th></tr></thead>
    <tbody>
{rows}    </tbody>
  </table></div>'''
        write(path, page(path, f"Prayer Times in {country}: Every City | Adahly",
                         fit(f"Prayer times for every city in {country}: Fajr, Dhuhr, Asr, Maghrib and Isha, using the {label} method.", "Free, no ads."),
                         body, [], crumbs=[("Home", "/"), ("Prayer times", "/prayer-times/"), (country, path)], app=APP_PT))
        urls.append(path)
        pt_links.append((cc, f'      <li><a href="{path}">{e(country)}</a></li>\n'))

        path = f"/ramadan/2027/{cslug}/"
        rows = "".join(f'    <tr><td><a href="/ramadan/2027/{cslug}/{slug(c["name"])}/">{e(c["name"])}</a></td>'
                       f'<td>{data[c["path"]]["ramadan"][0][0]}</td><td>{data[c["path"]]["ramadan"][0][2]}</td></tr>\n' for c in lst)
        body = f'''  <h1>Ramadan 2027 in {e(country)}</h1>
  <p class="lead">Suhoor and iftar timetables for every listed city in {e(country)}, for all 29 days from Monday 8 February 2027. Pick your city.</p>
  <div class="q-table"><table>
    <thead><tr><th>City</th><th>Suhoor ends, day 1</th><th>Iftar, day 1</th></tr></thead>
    <tbody>
{rows}    </tbody>
  </table></div>'''
        write(path, page(path, f"Ramadan 2027 in {country}: Suhoor & Iftar by City | Adahly",
                         fit(f"Ramadan 2027 suhoor and iftar timetables for every city in {country}, all 29 days from 8 February.", "Free, no ads."),
                         body, [], crumbs=[("Home", "/"), ("Ramadan 2027", "/ramadan/2027/"), (country, path)], app=APP_RAMADAN))
        urls.append(path)
        rm_links.append((cc, f'      <li><a href="{path}">{e(country)}</a></li>\n'))

    body = f'''  <h1>Prayer times</h1>
  <p class="lead">Accurate prayer times for {len(cities):,} cities: Fajr, Sunrise, Dhuhr, Asr (standard and Hanafi), Maghrib and Isha, today and through 2027. Each country uses its most common calculation method.</p>
  <h2>Choose your country</h2>
{country_list(pt_links, popular)}'''
    write("/prayer-times/", page("/prayer-times/", "Prayer Times Today for Every City | Adahly",
                                 "Prayer times today for cities worldwide: Fajr, Dhuhr, Asr, Maghrib and Isha, with each country's usual method. Free, no ads.",
                                 body, [], crumbs=[("Home", "/"), ("Prayer times", "/prayer-times/")], app=APP_PT))
    urls.insert(0, "/prayer-times/")
    body = f'''  <h1>Ramadan 2027 timetables</h1>
  <p class="lead">Ramadan 1448 is expected to begin on Monday 8 February 2027. Suhoor and iftar times for all 29 days in {len(cities):,} cities, with the odd nights of the last ten marked.</p>
  <h2>Choose your country</h2>
{country_list(rm_links, popular)}'''
    write("/ramadan/2027/", page("/ramadan/2027/", "Ramadan 2027 Timetable: Suhoor & Iftar Times | Adahly",
                                 "Ramadan 2027 starts around 8 February. Suhoor and iftar timetables for all 29 days in cities worldwide. Free, no ads.",
                                 body, [], crumbs=[("Home", "/"), ("Ramadan 2027", "/ramadan/2027/")], app=APP_RAMADAN))
    urls.insert(0, "/ramadan/2027/")
    return urls


def build_guide(page, write, faq_ld, faq_html):
    path = "/qibla/how-to-find-the-qibla/"
    items = [
        ("Which direction is the qibla?", "The qibla is the direction of the Kaaba in Makkah. From India and Pakistan it is roughly west, from Europe south-east, from North America north-east, and from Indonesia and Malaysia west-north-west. The exact angle depends on your city."),
        ("Is the qibla exactly west from India?", "Not exactly. From Kerala it is about 291° (west-north-west), from Mumbai about 280°, from Delhi about 266° and from Kolkata about 278°. Look up your city for the precise angle."),
        ("Can I pray if I am not sure of the qibla?", "Scholars agree that you should make a sincere effort to find the direction with what you have. If you then pray facing your best estimate, your prayer is valid even if you later find you were slightly off."),
        ("Why does my phone show a different direction from a website?", "Most phones point to magnetic north, while qibla angles are given from true north. The difference (magnetic declination) is under 2° in India but over 10° in parts of North America. Use your city's compass reading, or an app that corrects for it."),
    ]
    body = '''  <h1>How to find the qibla direction</h1>
  <p class="lead">The qibla is the direction of the Kaaba in Makkah, which Muslims face in salah. Here are five reliable ways to find it, with or without a phone.</p>
  <h2>1. Use a compass, with your city's compass reading</h2>
  <p>Qibla angles are measured from <b>true north</b>, but a compass (and most phone compass apps) points to <b>magnetic north</b>. The gap, called magnetic declination, is small in India and the Gulf but reaches 10–15° in parts of North America. So use the reading for a compass, not the true-north angle.</p>
  <ol class="q-steps">
    <li>Look up your city in the <a href="/qibla/">qibla finder</a>: each city page gives both the true-north angle and the compass reading.</li>
    <li>Hold the compass or phone flat, away from metal, magnets and electronics.</li>
    <li>Turn until the compass shows your city's compass reading. That is the qibla.</li>
    <li>Note a landmark in that direction (a window, a building, a road) so you can face it again without a compass.</li>
  </ol>
  <h2>2. Use the sun, twice a year</h2>
  <p>On about <b>28 May</b> (09:18 UTC) and <b>16 July</b> (09:27 UTC) each year, the sun stands directly above the Kaaba. At that exact moment, anywhere the sun is up, the qibla is straight towards the sun: face it and your shadow falls directly behind you. Each city page lists these moments in local time. Mark the direction on the ground to use all year.</p>
  <h2>3. Check against the sunset</h2>
  <p>Around the equinoxes (about 20 March and 22 September) the sun sets due west, at 270°. From most of India and Pakistan the qibla lies between about 255° and 295°, so on those evenings the setting sun is within about 25° of it. This is only a rough check; use your city's compass reading for the exact direction.</p>
  <h2>4. Ask or follow a masjid</h2>
  <p>A masjid's mihrab, the niche in the front wall, is built facing the qibla. Inside any masjid the rows already face it, and in a new place, local Muslims will usually know the direction.</p>
  <h2>5. Use a qibla app</h2>
  <p>A good qibla app uses your location and your phone's compass and <b>corrects magnetic north to true north</b> for you. Calibrate the compass by moving the phone in a figure 8, keep it flat and away from metal, and check it once against a known direction such as a masjid.</p>
  <h2>Common mistakes</h2>
  <ul>
    <li><b>Facing due west from India or due east from Europe.</b> The qibla follows the shortest path on the globe, which is rarely an exact compass point.</li>
    <li><b>Using a true-north angle on a magnetic compass</b> in places with large declination, such as North America.</li>
    <li><b>Reading the compass near metal:</b> cars, steel tables, speakers and laptops pull the needle.</li>
    <li><b>Using flat maps.</b> A straight line on a flat world map is not the shortest path, which is why the qibla from North America is north-east, not south-east.</li>
  </ul>
  <p class="q-links"><a href="/qibla/">Open the qibla finder</a> · <a href="/qibla/india/">Qibla direction in Indian cities</a> · <a href="/prayer-times/">Prayer times</a></p>
  <h2>Questions</h2>
''' + faq_html(items)
    article = {"@type": "Article", "headline": "How to find the qibla direction", "url": "https://adahly.com" + path,
               "author": {"@type": "Organization", "name": "Adahly"}, "datePublished": "2026-12-28",
               "description": "Five reliable ways to find the qibla direction: compass with your city's reading, the sun, a masjid and an app, and the common mistakes."}
    write(path, page(path, "How to Find the Qibla Direction: 5 Ways (With or Without a Phone) | Adahly",
                     "Five reliable ways to find the qibla: a compass with your city's reading, the sun on 28 May and 16 July, a masjid, and an app. Plus common mistakes.",
                     body, [article, faq_ld(items)], crumbs=[("Home", "/"), ("Qibla finder", "/qibla/"), ("How to find the qibla", path)]))
    return [path]
