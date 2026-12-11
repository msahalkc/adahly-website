// Adahly qibla finder. Runs only in your browser: your location is used to
// work out the direction and is never sent anywhere. No cookies, no storage.
(() => {
  const KAABA = [21.4225, 39.8262];
  const rad = d => d * Math.PI / 180, deg = r => r * 180 / Math.PI;
  const POINTS = ['north', 'north-northeast', 'northeast', 'east-northeast', 'east', 'east-southeast', 'southeast', 'south-southeast',
    'south', 'south-southwest', 'southwest', 'west-southwest', 'west', 'west-northwest', 'northwest', 'north-northwest'];
  const bearing = (lat, lon) => {
    const p1 = rad(lat), p2 = rad(KAABA[0]), dl = rad(KAABA[1] - lon);
    const y = Math.sin(dl) * Math.cos(p2), x = Math.cos(p1) * Math.sin(p2) - Math.sin(p1) * Math.cos(p2) * Math.cos(dl);
    return (deg(Math.atan2(y, x)) + 360) % 360;
  };
  const distance = (lat, lon) => {
    const p1 = rad(lat), p2 = rad(KAABA[0]), dp = p2 - p1, dl = rad(KAABA[1] - lon);
    const a = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
    return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  };
  const $ = id => document.getElementById(id);
  const out = $('q-result'), status = $('q-status'), needle = $('q-needle'), rose = $('q-rose');
  let qibla = null, heading = null;

  function show(name, lat, lon, link) {
    const d = distance(lat, lon);
    qibla = d < 3 ? null : bearing(lat, lon);
    out.hidden = false;
    $('q-place').textContent = name;
    if (qibla === null) {
      $('q-deg').textContent = 'Makkah';
      $('q-words').textContent = 'You are at the Kaaba: face it directly.';
      $('q-dist').textContent = '';
    } else {
      $('q-deg').textContent = qibla.toFixed(1) + '°';
      $('q-words').textContent = 'from true north, ' + POINTS[Math.round(qibla / 22.5) % 16];
      $('q-dist').textContent = 'Makkah is ' + Math.round(d).toLocaleString('en') + ' km away.';
    }
    if (matchMedia('(max-width: 700px)').matches) out.scrollIntoView({behavior: 'smooth', block: 'start'});
    const more = $('q-more');
    more.hidden = !link;
    if (link) more.href = link;
    draw();
  }

  function draw() {
    const h = heading ?? 0;
    rose.setAttribute('transform', `rotate(${-h} 120 120)`);
    // Keep N, E, S and W upright while the dial turns.
    for (const t of rose.querySelectorAll('text')) t.setAttribute('transform', `rotate(${h} ${t.getAttribute('x')} ${+t.getAttribute('y') - 6})`);
    needle.style.display = qibla === null ? 'none' : '';
    if (qibla !== null) needle.setAttribute('transform', `rotate(${qibla - h} 120 120)`);
    const turn = $('q-turn');
    if (heading === null || qibla === null) { turn.hidden = true; return; }
    const diff = ((qibla - heading + 540) % 360) - 180;
    turn.hidden = false;
    turn.className = 'q-turn' + (Math.abs(diff) < 4 ? ' on' : '');
    turn.textContent = Math.abs(diff) < 4 ? 'You are facing the qibla'
      : (diff > 0 ? 'Turn right ' : 'Turn left ') + Math.round(Math.abs(diff)) + '°';
  }

  // Your location: asked only when you press the button, used here only.
  $('q-locate').addEventListener('click', () => {
    if (!navigator.geolocation) { status.textContent = 'Location isn’t available in this browser. Search for your city instead.'; return; }
    status.textContent = 'Finding you…';
    navigator.geolocation.getCurrentPosition(p => {
      status.textContent = '';
      show('Your location', p.coords.latitude, p.coords.longitude);
    }, () => { status.textContent = 'Location wasn’t shared. Search for your city instead.'; },
    {enableHighAccuracy: false, timeout: 15000, maximumAge: 600000});
  });

  // City search over the offline list, loaded the first time you type.
  const input = $('q-city'), list = $('q-list');
  let cities = null, countries = null, loading = null;
  const norm = s => s.normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const load = () => loading ??= fetch('/qibla/cities.json').then(r => r.json()).then(j => {
    countries = j.c; cities = j.r.map(r => [...r, norm(r[0])]);
  });
  input.addEventListener('focus', load, {once: true});
  input.addEventListener('input', async () => {
    await load();
    const q = norm(input.value.trim());
    list.innerHTML = '';
    if (q.length < 2) return;
    const hits = [];
    for (const c of cities) { if (c[5].startsWith(q)) { hits.push(c); if (hits.length >= 8) break; } }
    if (hits.length < 8) for (const c of cities) { if (!c[5].startsWith(q) && c[5].includes(q)) { hits.push(c); if (hits.length >= 8) break; } }
    for (const c of hits) {
      const li = document.createElement('li');
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = `${c[0]}, ${countries[c[1]] || c[1]}`;
      b.addEventListener('click', () => {
        input.value = b.textContent; list.innerHTML = '';
        show(b.textContent, c[2], c[3], c[4] ? '/qibla/' + c[4] + '/' : null);
      });
      li.append(b); list.append(li);
    }
  });

  // Live compass on phones (Android Chrome and iPhone Safari).
  const start = $('q-compass'), help = $('q-help');
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent);
  // How to turn motion sensors back on, for the browser in hand.
  const blocked = () => {
    help.hidden = false;
    help.innerHTML = ios
      ? '<b>Compass access is off.</b> Reload this page and tap <b>Allow</b> when Safari asks about motion. If it doesn’t ask, open <b>Settings › Apps › Safari</b>, clear this website’s data, and try again.'
      : '<b>Compass access is off for this site.</b> Tap the icon to the left of the address bar, open <b>Permissions</b> (or <b>Site settings</b>), set <b>Motion sensors</b> to <b>Allow</b>, then reload the page.';
    start.hidden = false;
    start.textContent = 'Try the compass again';
    status.textContent = '';
  };
  if (!('DeviceOrientationEvent' in window)) start.hidden = true;
  let listening = false, waiting = null;
  const angle = () => (screen.orientation && screen.orientation.angle) || window.orientation || 0;
  const on = e => {
    let h = null;
    if (typeof e.webkitCompassHeading === 'number') h = e.webkitCompassHeading;
    else if (e.absolute && typeof e.alpha === 'number') h = 360 - e.alpha;
    if (h === null) return;
    heading = (h + angle() + 360) % 360;
    help.hidden = true;
    $('q-top').style.display = '';
    draw();
  };
  start.addEventListener('click', async () => {
    help.hidden = true;
    if (typeof DeviceOrientationEvent.requestPermission === 'function') {
      let answer = 'denied';
      try { answer = await DeviceOrientationEvent.requestPermission(); } catch { /* asked outside a tap */ }
      if (answer !== 'granted') { blocked(); return; }
    }
    if (!listening) {
      window.addEventListener('deviceorientationabsolute', on);
      window.addEventListener('deviceorientation', on);
      listening = true;
    }
    start.hidden = true;
    status.textContent = 'Hold your phone flat, away from metal, with its top pointing ahead. Turn until the Kaaba is at the top. Phone compasses point to magnetic north, which can differ from true north by a few degrees.';
    clearTimeout(waiting);
    // Chrome sends no readings at all when motion sensors are blocked, so
    // silence after a moment means blocked (or a phone without a compass).
    waiting = setTimeout(() => {
      if (heading !== null) return;
      if (matchMedia('(pointer: coarse)').matches) blocked();
      else status.textContent = 'No compass on this device. Use the angle from true north with a landmark, a map or the sun.';
    }, 2500);
  });

  // A city page can open the finder already set: /qibla/?lat=..&lon=..&name=..
  const q = new URLSearchParams(location.search);
  const lat = parseFloat(q.get('lat')), lon = parseFloat(q.get('lon'));
  if (Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180) {
    show((q.get('name') || 'Your place').slice(0, 80), lat, lon);
  }
})();
