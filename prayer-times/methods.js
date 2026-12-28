// Prayer-time calculation methods, the same as the Adahly app uses (adhan
// library), shared by the page builder (Node) and the prayer pages (browser).
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('adhan'));
  else root.adahlyMethods = factory(root.adhan);
})(typeof self !== 'undefined' ? self : this, function (adhan) {
  const C = adhan.CalculationMethod;
  // Methods the library doesn't name: angles and minute adjustments as in the app.
  function custom(fajr, isha, opts) {
    const p = C.Other();
    p.fajrAngle = fajr; p.ishaAngle = isha;
    if (opts.ishaInterval) p.ishaInterval = opts.ishaInterval;
    p.methodAdjustments = Object.assign({fajr: 0, sunrise: 0, dhuhr: 0, asr: 0, maghrib: 0, isha: 0}, opts.adj || {});
    return p;
  }
  const METHODS = {
    muslimWorldLeague: ['Muslim World League', () => C.MuslimWorldLeague()],
    northAmerica: ['ISNA (North America)', () => C.NorthAmerica()],
    moonsightingCommittee: ['Moonsighting Committee', () => C.MoonsightingCommittee()],
    egyptian: ['Egyptian General Authority', () => C.Egyptian()],
    karachi: ['University of Islamic Sciences, Karachi', () => C.Karachi()],
    ummAlQura: ['Umm al-Qura, Makkah', () => C.UmmAlQura()],
    dubai: ['Dubai', () => C.Dubai()],
    qatar: ['Qatar', () => C.Qatar()],
    kuwait: ['Kuwait', () => C.Kuwait()],
    gulfRegion: ['Gulf region', () => custom(19.5, 0, {ishaInterval: 90})],
    singapore: ['Singapore, Malaysia, Brunei', () => C.Singapore()],
    indonesian: ['Indonesia (KEMENAG)', () => custom(20, 18, {adj: {dhuhr: 1}})],
    turkiye: ['Diyanet, Türkiye', () => C.Turkey()],
    tehran: ['Tehran', () => C.Tehran()],
    jordan: ['Jordan', () => custom(18, 18, {adj: {maghrib: 5}})],
    morocco: ['Morocco', () => custom(19, 17, {adj: {sunrise: -3, dhuhr: 5, maghrib: 5}})],
    algerian: ['Algeria', () => custom(18, 17, {})],
    tunisia: ['Tunisia', () => custom(18, 18, {})],
    france: ['France (UOIF)', () => custom(12, 12, {})],
    portugal: ['Portugal', () => custom(18, 0, {ishaInterval: 77, adj: {maghrib: 3}})],
    russia: ['Russia', () => custom(16, 15, {})],
  };
  // The usual method for a country (the app's CalcMethod.forCountry).
  const BY_COUNTRY = {SA: 'ummAlQura', YE: 'ummAlQura', AE: 'dubai', QA: 'qatar', KW: 'kuwait', BH: 'gulfRegion', OM: 'gulfRegion',
    EG: 'egyptian', SD: 'egyptian', LY: 'egyptian', SY: 'egyptian', LB: 'egyptian', PS: 'egyptian', JO: 'jordan',
    PK: 'karachi', IN: 'karachi', BD: 'karachi', AF: 'karachi', NP: 'karachi', LK: 'karachi',
    MY: 'singapore', SG: 'singapore', BN: 'singapore', ID: 'indonesian', TR: 'turkiye', IR: 'tehran',
    US: 'northAmerica', CA: 'northAmerica', GB: 'moonsightingCommittee', IE: 'moonsightingCommittee',
    MA: 'morocco', DZ: 'algerian', TN: 'tunisia', FR: 'france', PT: 'portugal', RU: 'russia'};
  const methodFor = cc => BY_COUNTRY[cc] || 'muslimWorldLeague';
  // Prayer times for one day (a Date at local noon is fine), both Asr times.
  function times(lat, lon, method, date) {
    const coords = new adhan.Coordinates(lat, lon);
    const p = METHODS[method][1]();
    p.highLatitudeRule = adhan.HighLatitudeRule.recommended(coords);
    p.madhab = adhan.Madhab.Shafi;
    const std = new adhan.PrayerTimes(coords, date, p);
    p.madhab = adhan.Madhab.Hanafi;
    const han = new adhan.PrayerTimes(coords, date, p);
    return {fajr: std.fajr, sunrise: std.sunrise, dhuhr: std.dhuhr, asr: std.asr, asrHanafi: han.asr, maghrib: std.maghrib, isha: std.isha};
  }
  return {METHODS, methodFor, times, label: m => METHODS[m][0]};
});
