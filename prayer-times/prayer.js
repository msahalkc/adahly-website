// Adahly prayer times page: works out today's times and this month's in your
// browser, for the city on the page. Nothing is sent or stored.
(() => {
  const el = document.getElementById('pt-live'); if (!el || !window.adahlyMethods) return;
  const lat = +el.dataset.lat, lon = +el.dataset.lon, tz = el.dataset.tz, method = el.dataset.method;
  const M = window.adahlyMethods;
  const fmt = d => d.toLocaleTimeString('en-GB', {timeZone: tz, hour: 'numeric', minute: '2-digit', hour12: true}).replace(' am', ' AM').replace(' pm', ' PM');
  // Today's date in the city, as a UTC noon (prayer times are per local day).
  const parts = new Intl.DateTimeFormat('en-CA', {timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit'}).format(new Date()).split('-').map(Number);
  // The library reads the date's local calendar day, so build it at local noon.
  const dayAt = (y, mo, d) => new Date(y, mo, d, 12);
  const today = M.times(lat, lon, method, dayAt(parts[0], parts[1] - 1, parts[2]));
  const names = [['fajr', 'Fajr'], ['sunrise', 'Sunrise'], ['dhuhr', 'Dhuhr'], ['asr', 'Asr'], ['asrHanafi', 'Asr (Hanafi)'], ['maghrib', 'Maghrib'], ['isha', 'Isha']];
  const now = new Date();
  const next = names.filter(([k]) => k !== 'sunrise' && k !== 'asrHanafi').find(([k]) => today[k] > now);
  document.getElementById('pt-date').textContent = new Intl.DateTimeFormat('en-GB', {timeZone: tz, weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'}).format(now);
  const list = document.getElementById('pt-today');
  list.innerHTML = '';
  for (const [k, label] of names) {
    const li = document.createElement('li');
    if (next && next[0] === k) li.className = 'next';
    li.innerHTML = `<span></span><b></b>`;
    li.firstChild.textContent = label; li.lastChild.textContent = fmt(today[k]);
    list.append(li);
  }
  const nx = document.getElementById('pt-next');
  if (next) {
    const tick = () => {
      const s = Math.max(0, Math.round((today[next[0]] - new Date()) / 1000));
      nx.textContent = `${next[1]} at ${fmt(today[next[0]])} · in ${Math.floor(s / 3600)}h ${String(Math.floor(s % 3600 / 60)).padStart(2, '0')}m`;
    };
    tick(); setInterval(tick, 30000);
  } else nx.textContent = 'Isha has begun. Tomorrow’s Fajr is in the table below.';
  // This month, day by day.
  const [y, mo] = [parts[0], parts[1] - 1], days = new Date(Date.UTC(y, mo + 1, 0)).getUTCDate();
  const body = document.getElementById('pt-month');
  document.getElementById('pt-month-title').textContent = new Intl.DateTimeFormat('en-GB', {month: 'long', year: 'numeric'}).format(dayAt(y, mo, 1));
  body.innerHTML = '';
  for (let d = 1; d <= days; d++) {
    const t = M.times(lat, lon, method, dayAt(y, mo, d)), tr = document.createElement('tr');
    if (d === parts[2]) tr.className = 'today';
    for (const v of [String(d), fmt(t.fajr), fmt(t.sunrise), fmt(t.dhuhr), fmt(t.asr), fmt(t.maghrib), fmt(t.isha)]) {
      const td = document.createElement('td'); td.textContent = v; tr.append(td);
    }
    body.append(tr);
  }
  document.getElementById('pt-month-wrap').hidden = false;
})();
