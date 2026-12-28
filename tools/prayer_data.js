// Works out prayer times for the static pages. Reads a JSON list of cities
// [{key, lat, lon, method, tz}] on stdin, writes {key: {...}} on stdout.
// Run by build_qibla.py; uses the same methods as the browser and the app.
const m = require('../prayer-times/methods.js');
const RAMADAN_START = Date.UTC(2027, 1, 8, 12), RAMADAN_DAYS = 29;   // 1 Ramadan 1448 (Umm al-Qura)
const YEAR = 2027;
const fmt = (d, tz) => d.toLocaleTimeString('en-GB', {timeZone: tz, hour: 'numeric', minute: '2-digit', hour12: true})
  .replace(' am', ' AM').replace(' pm', ' PM');
let input = '';
process.stdin.on('data', c => input += c).on('end', () => {
  const out = {};
  for (const c of JSON.parse(input)) {
    const method = c.method || m.methodFor(c.cc);
    const t = d => m.times(c.lat, c.lon, method, new Date(d));
    const ramadan = [];
    for (let i = 0; i < RAMADAN_DAYS; i++) {
      const p = t(RAMADAN_START + i * 864e5);
      ramadan.push([fmt(p.fajr, c.tz), fmt(p.sunrise, c.tz), fmt(p.maghrib, c.tz), fmt(p.isha, c.tz)]);
    }
    const year = [];
    for (let mo = 0; mo < 12; mo++) for (const day of [1, 15]) {
      const p = t(Date.UTC(YEAR, mo, day, 12));
      year.push([mo, day, ...['fajr', 'sunrise', 'dhuhr', 'asr', 'asrHanafi', 'maghrib', 'isha'].map(k => fmt(p[k], c.tz))]);
    }
    out[c.key] = {method, label: m.label(method), ramadan, year};
  }
  process.stdout.write(JSON.stringify(out));
});
