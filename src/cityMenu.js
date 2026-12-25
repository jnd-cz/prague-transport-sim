// SPDX-License-Identifier: AGPL-3.0-or-later
// The game's menu over the city's page (#1202): index.html's menu, its tabs as the line game's page has them
// (src/menu.js), over the city where the player is (src/cityDrive.js). The Drive tab: the run picker (src/runMenu.js)
// and the free ride (src/freeMenu.js); Start begins on this page, with no page load, the run last picked in the list
// (the one leaving next by the device's clock until the player picks; Enter or a double click on it begins it at once)
// from the start stop picked under it, else the free ride, the line beside Start saying which. The line
// list's legacy line games load their own page (#1185). The settings as on the line game's page: kept on this device,
// read by the next ride; the performance test drives the city's reference run (src/perfTest.js CityPerfTest, #1225), the
// reference test line 17's shift of the line game.
// The last ride kept on this device heads the Drive tab (#1261): what it was and how long ago, and Continue, which
// begins it again where it was left (src/cityDrive.js resume). Start over a kept run with points says so once first.
// Under it the first screen's two rides (#1450, src/welcome.js): First drive and Take a ride, begun as Start begins one.
import { t, getLang, setLang, onLangChange } from './i18n.js';
import { initMenu } from './menu.js';
import { loadedVersion, versionLine } from './deployState.js';
import { initHelp } from './help.js';
import { initPackages } from './packagesMenu.js';
import { loadInstalled } from './packages.js';
import { loadRegistry } from './vehicles.js';
import { VehicleMenu } from './vehicleMenu.js';
import { initFreeMenu, FREE } from './freeMenu.js';
import { initRunPicker } from './runMenu.js';
import { hm } from './runPicker.js';
import { runUrl } from './cityRun.js';
import { RouteFile } from './routeFile.js';
import { GFX, setting, setSetting } from './gfx.js';
import { AutoScale } from './autoscale.js';
import { firstRideUrl, rideNames } from './welcome.js';

const $ = (id) => document.getElementById(id);

// `load`: the page's loader (src/loading.js); `audio`: the page's TramAudio (the Audio tab's volume); `graph`: the
// city's TrackGraph; `lines`: data/lines.json's; `attribution`: the city's files' credits; `renderer`: the page's (the
// drawing's scale); `start(url)`: a ride begun by its address part (src/cityDrive.js begin); `kept()`: the last ride
// kept, or null; `resume()`: Continue; `perfTest()`: the performance test begun. Returns { vehicles (a promise of the
// registry's), open(why) }.
export function initCityMenu({ load, audio, graph, lines = [], attribution = '', renderer, start, kept = () => null, resume = () => {}, perfTest = null }) {
  const selLine = $('selLine'), what = $('startWhat');
  // the line games, legacy (the user, 2026-12-10, #1185): picking one loads its page
  const legacy = document.createElement('optgroup');
  legacy.label = t('menu.legacyLines');
  for (const l of lines) legacy.append(new Option(l.then ? `${l.line} → ${l.then}: ${l.from} → ${l.to} (${l.via})` : `${l.line}: ${l.from} → ${l.to}`, l.line));
  selLine.append(legacy);
  let picked = null, free = null; // (a run picked in the list: { url, label })
  // The run picked: its trip, day and calls, begun at the stop picked under the list, the first unless the list was by a
  // stop (the user, 2026-12-11, #1202). The list picks the run leaving next by itself until the player edits the free ride.
  let run = null, freeLast = false;
  const fromSel = $('pickFrom'), fromBox = $('pickFromBox');
  const runPicked = () => {
    // (`depot`: the run begun in its depot's yard before its vehicle's first trip, #1247)
    const r = run.r, depot = fromSel.value === 'depot', k = depot ? 0 : +fromSel.value || 0, c = run.calls[k], no = r.run != null ? `${r.group}/${r.run}` : r.line;
    picked = { url: runUrl(r.id, run.date, k, depot), label: t('menu.run', { run: no, line: r.line, time: hm(c ? c.at : r.dep), from: depot ? t('menu.fromDepot') : c ? c.name : r.from, to: r.to }) };
    showStart();
  };
  fromSel.addEventListener('change', runPicked);
  // what Start begins, said beside it (a reason the last one did not begin, in red, until the next choice)
  let replace = false; // (Start over a kept run with points: said once, and the next Start begins)
  let asked = null;    // (the ride that was said of, where no control of the menu begins it again: a first ride's, #1450)
  const showStart = (why = null) => {
    if (!why) { replace = false; asked = null; }
    const w = picked ? picked.label : free?.label();
    what.textContent = why ?? (w ? t('menu.startWhat', { what: w }) : t('menu.startNone'));
    what.classList.toggle('bad', !!why);
    $('btnStart').disabled = !w;
  };
  // the ride begun (the page closes the menu); over a kept run with points, once it was said that it replaces it
  const begin = (url) => {
    const k = kept(), l = k?.label;
    if (k?.kind === 'run' && l?.score && !replace) {
      showStart(t('menu.replaceRun', { run: l.run ?? l.line, pts: l.score }));
      replace = true;
      asked = url;
      return null;
    }
    replace = false;
    asked = null;
    return start(url);
  };
  // Continue: the last ride kept, as the menu opens
  const ago = (ms) => {
    const m = Math.max(0, Math.round(ms / 60000));
    return m < 1 ? t('ago.now') : m < 60 ? t('ago.min', { n: m }) : m < 2880 ? t('ago.h', { n: Math.round(m / 60) }) : t('ago.d', { n: Math.round(m / 1440) });
  };
  const keptText = (k) => {
    const l = k.label || {}, when = ago(Date.now() - (k.saved || Date.now()));
    if (k.kind === 'run') {
      if (l.first) return t('menu.contFirst', { line: l.line, head: l.head, stop: l.stop ?? '–', ago: when }); // (a first ride: no run's number, no points)
      return t('menu.contRun', { run: l.run ?? l.line, line: l.line, head: l.head, k: l.k, n: l.n, stop: l.stop ?? '–', time: l.dep != null ? hm(l.dep) : '', pts: l.score, ago: when });
    }
    if (l.run) return t('menu.contAfter', { run: l.run, pts: l.score, ago: when });
    return l.to ? t('menu.contFreeTo', { to: l.to, ago: when }) : t('menu.contFree', { ago: when });
  };
  const showKept = () => {
    const k = kept();
    $('contBox').hidden = !k;
    if (k) $('contWhat').textContent = keptText(k);
  };
  $('btnContinue').addEventListener('click', () => { void resume(); });
  // the first screen's rides (#1450): a row under Continue, each button with its line and stops (the build's names, as
  // text) for its tip; begun as Start begins a ride, a kept run with points said first
  const firstBox = Object.assign(document.createElement('div'), { id: 'firstBox', className: 'row' });
  const firstLabel = document.createElement('span');
  const firstBtn = Object.fromEntries(['drive', 'ride'].map((k) => {
    const b = Object.assign(document.createElement('button'), { type: 'button', id: k === 'drive' ? 'btnFirstDrive' : 'btnTakeRide' });
    b.dataset.shift = '';
    b.addEventListener('click', () => { void begin(firstRideUrl(k)); });
    return [k, b];
  }));
  firstBox.style.alignItems = 'center';
  firstBox.append(firstLabel, firstBtn.drive, firstBtn.ride);
  $('contBox').after(firstBox);
  let firstNames = null;
  const showFirst = () => {
    firstLabel.textContent = t('menu.firstRides');
    for (const [k, b] of Object.entries(firstBtn)) {
      b.textContent = t(`welcome.${k}`);
      if (firstNames) b.title = t(`welcome.${k}Sub`, firstNames[k]);
    }
  };
  void rideNames((u) => load.get(u)).then((n) => { firstNames = n; showFirst(); });
  showFirst();
  free = initFreeMenu({ selLine, graph, city: true, read: (u) => load.get(u), go: (url) => { void begin(url); },
    onEdit: () => { picked = null; freeLast = true; fromBox.hidden = true; $('pickList').selectedIndex = -1; showStart(); },
    onChange: () => showStart(), canStart: () => !!picked });
  selLine.addEventListener('change', () => {
    free.toggle();
    if (selLine.value === FREE) return;
    try { localStorage.setItem('tram.line', selLine.value); } catch { /* storage unavailable */ }
    location.search = `?line=${encodeURIComponent(selLine.value)}`; // (a line game's own world)
  });
  // (after "this replaces your kept run": Start begins the ride that was said of, the first screen's choice too)
  $('btnStart').addEventListener('click', () => { if (replace && asked) void begin(asked); else if (picked) void begin(picked.url); else free.start(); });

  // the run picker: a run the city's graph covers picked for Start, one of a line game loads its page as there
  let picker = null;
  const go = () => { if (picked) void begin(picked.url); };
  $('pickList').addEventListener('dblclick', go);
  $('pickList').addEventListener('keydown', (e) => { if (e.key === 'Enter' && picked) { e.preventDefault(); go(); } });
  void (async () => {
    let truth = null, routeFile = null;
    try { truth = await (await load.get('data/truth.json')).json(); } catch (e) { console.warn('the run picker: data/truth.json not read', e); }
    try { routeFile = new RouteFile(await (await load.get('data/city.routes.json')).json(), graph); } catch (e) { console.warn('the run picker: the city\'s routes not read', e); }
    picker = initRunPicker({ vehicleRuns: truth?.vehicleRuns ?? {}, lines, routeFile, graph, next: () => !freeLast, onPick: (x, stop) => {
      if (x.w.city) {
        freeLast = false;
        run = { r: x.r, date: picker.day.date, calls: picker.calls(x.r) };
        fromSel.replaceChildren(...(x.r.out ? [new Option(t('menu.fromDepot'), 'depot')] : []), ...run.calls.map((c) => new Option(`${hm(c.at)} ${c.name}`, c.si)));
        fromSel.value = String(x.r.si ?? 0); // (by a stop: the stop asked for)
        fromBox.hidden = !run.calls.length;
        runPicked();
      } else if (x.w.line) {
        try { localStorage.setItem('tram.line', x.w.line); } catch { /* storage unavailable */ }
        location.search = `?line=${encodeURIComponent(x.w.line)}&dep=${x.r.dep}${stop ? `&from=${encodeURIComponent(stop)}` : ''}`;
      }
    } });
    window.cityPicker = picker; // (the page's tests)
  })();

  // ---------------------------------------------------------------- the settings, as on the line game's page
  $('optLang').value = getLang();
  $('optLang').addEventListener('change', () => setLang($('optLang').value));
  initHelp();
  // (the Vehicles tab: our tram's model and sounds, the packages installed; the next ride reads them, src/cityDrive.js)
  let vehicleMenu = null;
  const vehicles = (async () => {
    try {
      // As on a line, check add-ons only once the vehicles they require are registered.
      const list = await loadRegistry((u) => load.get(u));
      try { await loadInstalled(); } catch (e) { console.warn('installed packages not read', e); }
      vehicleMenu = new VehicleMenu(list, async () => {});
      return list;
    } catch (e) { console.warn('the vehicles not read', e); return []; }
  })();
  initPackages({ onChange: () => vehicleMenu?.refresh() });
  // the drawing's scale (src/gfx.js) at once; "auto" the automatic one's (src/autoscale.js, as the line game's: it steps
  // down while the rides' driving frames are slow, the page's `autoScale`, #1313). The antialiasing is the canvas's: a
  // change loads the page again.
  const autoScale = new AutoScale();
  GFX.auto = autoScale.log;
  const scale = () => {
    const s = setting('scale');
    GFX.scale = GFX.fixed ? 1 : s === 'auto' ? autoScale.scale : +s;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, GFX.maxPixelRatio) * GFX.scale);
    dispatchEvent(new Event('resize'));
  };
  $('optScale').value = setting('scale');
  $('optScale').addEventListener('change', () => { setSetting('scale', $('optScale').value); scale(); });
  scale();
  $('optAA').checked = setting('aa') === 'on';
  $('optAA').addEventListener('change', () => {
    const want = $('optAA').checked ? 'on' : 'off';
    setSetting('aa', want);
    if (setting('aa') === want) location.reload(); else $('optAA').checked = !$('optAA').checked;
  });
  // (the performance test: the city's reference run, its label the city's)
  $('btnPerfTest').hidden = !perfTest;
  $('optObst').closest('label').hidden = true; // (obstacles on the track are still the line game's)
  $('btnPerfTest').dataset.i18n = 'menu.perfCity'; // (a language changed sets it again)
  $('btnPerfTest').textContent = t('menu.perfCity');
  if (perfTest) $('btnPerfTest').addEventListener('click', () => { void perfTest(); });
  if (perfTest) $('btnPerfRef').addEventListener('click', () => { void perfTest(); }); // (the reference run is the city's, #1308)
  $('btnPerfRef').hidden = !perfTest;
  // About: the city's files' credits, and which commit and data a deployed copy is (src/main.js's)
  $('attrib').textContent = attribution;
  void loadedVersion.then((v) => { $('attrib').textContent += versionLine(v); });
  onLangChange(() => { $('optLang').value = getLang(); legacy.label = t('menu.legacyLines'); showStart(); showKept(); showFirst(); vehicleMenu?.refresh(); });
  // (last: a kept setting is put back through its control's own change handler, every one of them set by now)
  initMenu({ audio, city: true });
  showStart();
  return {
    vehicles, // (the registry's vehicles, once read: [] where it was not)
    // a first ride begun ('drive' or 'ride', src/welcome.js), as its button begins it
    first: (kind) => begin(firstRideUrl(kind)),
    // a driving frame at `now` (ms) to the automatic scale: a function to call at the next frame's start where it steps
    // (a change of the canvas's size after a frame's draw showed that frame black, #705), else null
    autoScale(now) { return setting('scale') === 'auto' && !GFX.fixed && autoScale.frame(now) !== null ? scale : null; },
    // the menu over the page (the ride behind it paused by the page); `why`: a ride that did not begin
    open(why = null) {
      window.menu.open();
      showKept();
      if (why) showStart(why);
    },
  };
}
