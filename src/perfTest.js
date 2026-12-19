// SPDX-License-Identifier: AGPL-3.0-or-later
// How the game runs on the player's machine (#350; src/main.js's until #421): the offer to send a shift's frame-time
// summary, the menu's performance test and its frame-rate overlay. The frame-time log itself is src/perf.js.
// The city's page (src/cityDrive.js, #1225 step 1b) runs the same test on a run of its own (CityPerfTest).
import { PerfLog, machine, cpuScore, testPhase } from './perf.js';
import { GFX, gfxQuery } from './gfx.js';
import { t } from './i18n.js';
import { sendNote } from './report.js';
import { PERF_KEY } from './menu.js';
import { tripRows, pickRows, hm } from './runPicker.js';

const $ = (id) => document.getElementById(id);

// Every drawn frame of a shift goes into the frame-time log (src/perf.js); a note carries its summary, the
// machine and the load times, and a shift's end offers to send the summary: once, always (kept in this
// browser) or not now. Nothing is sent without a click or that "always". The menu's Data tab sets it to ask, always
// or never (src/menu.js, #896). el: the results card's place for the offer; `report` (src/perfReport.js): its Send
// opens the report, the numbers shown with a note of the player's (#1225), instead of sending them at once
export function offerPerf(el, perfLog, line, report = null) {
  const sum = perfLog.summary(false);
  if (!sum || sum.seconds < 30) return;
  let pref = null;
  try { pref = localStorage.getItem(PERF_KEY); } catch { /* (no storage) */ }
  if (pref === 'never') return;
  const send = async () => { el.textContent = (await sendNote({ kind: 'perf', line })) ? t('res.perfSent') : t('fb.errorFailed'); };
  if (pref === 'always') { send(); return; }
  el.innerHTML = `<div>${t('res.perfAsk')}</div><button id="perfSend">${t('res.perfSend')}</button> <button id="perfAlways">${t('res.perfAlways')}</button>`;
  // (el may not be in the page yet: the city's end screen adds it after, src/runEnd.js)
  el.querySelector('#perfSend').onclick = report ? () => report.open() : send;
  el.querySelector('#perfAlways').onclick = () => { try { localStorage.setItem(PERF_KEY, 'always'); } catch { /* (no storage) */ } send(); };
}

// The performance test (the menu): a minute of the autopilot on a fixed stretch, so runs on different machines
// compare: the line's middle stop, the trip nearest 8:00 there (rush hour), dry weather, seed 1, measured after
// 5 s to settle and from the departure on. It starts 10 s before the departure, not a shift's 40 s, so the wait is
// short and the minute all driving (the autopilot waited half a minute for the departure; maintainer, 2026-11-11). The
// GPU's own time per frame and per pass where the browser has a timer (the page's, src/perf.js GpuPasses). Two buttons: the line loaded now, and the reference run: line 17 from
// Palackého náměstí with the detailed model, the heaviest line with surveyed streets, the one result every machine
// has in common. Its stop is named, not the middle one, so it stays when the route changes, even if line 17's
// runs later start from another stop such as Libuš (maintainer, 2026-11-11). Since #1308 the reference button opens the
// city's reference run (CityPerfTest below: line 17 from the same stop over the city's graph, ?line=city&reftest=<the
// line left>), and its "Back to the menu" goes back; line 17's own shift still runs it from `?line=17&reftest=`.
// (window.perfTestMs: a shorter run for tools/test_perf.py)
const PT_WARM = 5000, PT_LEN = window.perfTestMs || 60000;
// After the minute, two short stretches that say where a frame's time goes without the GPU's timer (Firefox has
// none, #705). PT_WAIT: each draw is waited for (a pixel read back, which returns once the GPU has drawn the
// frame): the time from the draw's first call to the picture done. Then PT_WINS windows of PT_WIN, in turn at half
// the resolution each way and at the full one (the route's places differ, so the two are measured side by side;
// each window's first PT_SKIP is left out, the canvas's new size settling): what a smaller picture gains on this
// machine. Neither stretch is in the minute's numbers.
const PT_WAIT = Math.min(3000, PT_LEN / 4), PT_WIN = Math.min(3000, PT_LEN / 4), PT_WINS = 4, PT_SKIP = Math.min(500, PT_LEN / 16);
const onePixel = new Uint8Array(4);
export const REF_LINE = '17';
export const REF_STOP = 'Palackého náměstí';
const PT_LEAD = 10;

export class PerfTest {
  // page: what the page holds now (getters: the shift's game and tram; a setter: rescale, a change of the render scale
  // run at the next frame's start) and its own: data, params, renderer, canvas, perfLog, hud, the menu's selStop,
  // selTrip and fillTrips, start(extra) the shift, applyScale and resize; optional back(), the result card's "Back to the
  // menu". `buttons`: the menu's two buttons start it (the line game's)
  constructor(page, { buttons = true } = {}) {
    this.page = page;
    this.test = null; // the test running: its phase, timer and logs
    if (!buttons) return;
    $('btnPerfTest').addEventListener('click', () => this.start(false));
    $('btnPerfRef').addEventListener('click', () => { location.search = `?line=city&reftest=${encodeURIComponent(page.data.line)}${gfxQuery}`; });
  }

  waitForDraw() {
    const gl = this.page.renderer.getContext();
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, onePixel);
  }

  async start(reference = false) {
    const P = this.page, data = P.data, selStop = P.selStop, selTrip = P.selTrip;
    const keep = { auto: $('optAuto').checked, weather: $('optWeather').value, model: $('optModel').value, cars: $('optCars').value };
    if (reference) { $('optModel').value = 'detailed'; $('optCars').value = 'auto'; }
    const named = reference ? data.stops.slice(0, -1).findIndex((st) => st.name === REF_STOP) : -1;
    const si = named >= 0 ? named : Math.floor((data.stops.length - 1) / 2), at8 = (trip) => Math.abs(trip[si] - 8 * 3600);
    selStop.value = si;
    P.fillTrips();
    selTrip.value = data.timetable.reduce((b, trip, i) => (at8(trip) < at8(data.timetable[b]) ? i : b), 0);
    $('optAuto').checked = true;
    $('optWeather').value = 'dry';
    window.runSeed = 1;
    try { await P.start({ lead: PT_LEAD }); } finally {
      delete window.runSeed;
      $('optAuto').checked = keep.auto;
      $('optWeather').value = keep.weather;
      $('optModel').value = keep.model;
      $('optCars').value = keep.cars;
    }
    this.begin({ reference, stop: data.stops[si].name });
  }

  // the test from here on the shift just begun (`meta`: what it runs, into its result)
  begin(meta) {
    testPhase('warm');
    const P = this.page;
    // (the GPU's times: the page's per pass, into the log of each frame, src/perf.js GpuPasses, #1225 step 6)
    this.test = { t0: performance.now(), phase: 'warm', game: P.game,
      meta: { ...P.perfLog.meta, test: true, ...meta } };
    P.game.msg(t('pt.running'), 'info', 8);
  }

  // each frame while a test runs
  step(now) {
    const P = this.page, game = P.game, tram = P.tram, perfLog = P.perfLog, renderer = P.renderer;
    // (ended by the shift's end, or by another shift begun: the city's page begins a ride without a page load)
    if (!this.test || !game || game.finished || game !== this.test.game) {
      if (this.test) testPhase('cancel');
      if (this.test?.phase === 'windows') P.rescale = () => { P.applyScale(); P.resize(); };
      this.test = null;
      return;
    }
    const el = now - this.test.t0, pt = this.test;
    // (the minute is measured from the departure: boarding and the doors take ~14 s after the start, 2026-11-11 trace)
    const off = el > PT_WARM && (tram.v > 0.5 || el > PT_WARM + 60000);
    // (the machine's speed at the departure, before the log's reset: its frame is not counted; the summary takes it again
    // after the minute, #1225 step 5)
    if (pt.phase === 'warm' && off) {
      pt.phase = 'run'; pt.meta.cpuScoreBefore = cpuScore(); pt.t1 = now; pt.s0 = tram.s;
      testPhase('run'); pt.wall = Date.now(); perfLog.reset(pt.meta);
      if (pt.meta.city) perfLog.last = now; // include a stall immediately after departure
    } else if (pt.phase === 'run' && now - pt.t1 > PT_LEN) {
      // (the minute's numbers are taken here: the two stretches after it are apart)
      testPhase('wait');
      const timing = { wallMs: Date.now() - pt.wall, elapsedMs: Math.round(now - pt.t1) };
      const s = perfLog.summary();
      pt.sum = { ...s, timing, gpuMs: s?.gpu?.draw?.p50 ?? null, driven: Math.round(tram.s - pt.s0), pixelRatio: renderer.getPixelRatio() };
      pt.phase = 'wait'; pt.t2 = now; pt.wait = { n: 0, sum: 0 };
    } else if (pt.phase === 'wait' && now - pt.t2 > PT_WAIT) {
      pt.phase = 'windows'; pt.t3 = now; pt.k = -1;
      testPhase('windows');
      pt.logs = [new PerfLog(), new PerfLog()]; // (the half resolution's windows, the full one's)
    }
    if (pt.phase === 'windows') {
      const k = Math.floor((now - pt.t3) / PT_WIN), half = k % 2 === 0;
      if (k !== pt.k) {
        pt.k = k;
        const halve = k < PT_WINS && half;
        P.rescale = () => {
          P.applyScale();
          if (halve) renderer.setPixelRatio(renderer.getPixelRatio() / 2);
          P.resize();
          if (halve) pt.size = [P.canvas.width, P.canvas.height];
        };
      }
      if (k >= PT_WINS) { this.finish(); return; }
      pt.half = half;
      pt.log = now - pt.t3 - k * PT_WIN > PT_SKIP ? pt.logs[half ? 0 : 1] : null;
    }
  }

  // a draw done (from: when its first call was made): a stretch of draws waited for, counted from there
  drawn(from) {
    const pt = this.test;
    if (pt?.phase === 'wait') { this.waitForDraw(); pt.wait.n++; pt.wait.sum += performance.now() - from; }
  }
  // the log a driving frame goes into: the shift's, the minute's; the waited draws in no log, the windows in theirs
  log(perfLog) {
    const pt = this.test;
    return !pt || pt.phase === 'warm' || pt.phase === 'run' ? perfLog : pt.log || null;
  }

  // the result card's line under its title
  sub(meta, sum) { return `${this.page.data.line} · ${meta.stop} · ${sum.seconds} s`; }

  finish() {
    testPhase('done');
    const P = this.page, renderer = P.renderer, data = P.data, params = P.params;
    const pt = this.test;
    this.test = null;
    P.game.paused = true;
    P.hud.show(false);
    const half = pt.logs?.[0].summary(false), full = pt.logs?.[1].summary(false), r1 = (x) => Math.round(x * 10) / 10;
    const sum = { ...pt.sum, ...(GFX.key ? { gfx: GFX.key } : {}),
      // (the draw waited for: ms from its first call to the picture done; the windows at half the resolution, and
      // the windows between them at the full one to read them against)
      ...(pt.wait?.n ? { drawWaitMs: r1(pt.wait.sum / pt.wait.n) } : {}),
      ...(half && full ? { half: { size: pt.size, fps: half.fps, over20: half.over[20], cpuMs: half.cpuMs ?? null, gpuMs: half.gpu?.draw?.p50 ?? null,
        full: { fps: full.fps, over20: full.over[20], cpuMs: full.cpuMs ?? null, gpuMs: full.gpu?.draw?.p50 ?? null } } } : {}) }, m = machine(renderer);
    // (frames over 20 ms: below a 60 Hz display's rate; a steady 30 fps has nearly all of them there and few over 50:
    // playable, not smooth. The first remote run, Intel HD Graphics 400 in Firefox: 34 fps, 74 % over 20 ms, 0.6 % over 33)
    const verdict = sum.over[20] < 5 ? 'good' : sum.over[50] < 5 ? 'ok' : 'slow';
    const row = (k, v) => `<tr><td>${t(k)}</td><td>${v}</td></tr>`;
    const sub = this.sub(pt.meta, sum);
    $('resultsCard').innerHTML = `
      <h1>${t(pt.meta.city ? 'pt.titleCity' : pt.meta.reference ? 'pt.titleRef' : 'pt.title')}</h1>
      <div class="sub"></div>
      <div style="font-size:22px;font-weight:700;margin:8px 0">${t(`pt.${verdict}`)}</div>
      <table class="res">
        ${row('pt.fps', sum.fps)}${row('pt.slow20', `${sum.over[20]} %`)}${row('pt.slow33', `${sum.over[33]} %`)}${row('pt.p90', `${sum.ms.p90} ms`)}
        ${sum.cpuMs !== undefined ? row('pt.cpu', `${sum.cpuMs} ms`) : ''}${sum.drawWaitMs !== undefined ? row('pt.drawWait', `${sum.drawWaitMs} ms`) : ''}
        ${sum.half ? row('pt.half', `${sum.half.fps} (${sum.half.size.join(' x ')}); ${t('pt.halfFull')} ${sum.half.full.fps}`) : ''}
        ${sum.gpuMs !== null ? row('pt.gpu', `${sum.gpuMs} ms`) : ''}${row('pt.draws', sum.calls.mean)}${row('pt.score', `${sum.cpuScoreBefore ?? '?'} / ${sum.cpuScore}`)}
        ${row('pt.tris', `${(sum.triangles.mean / 1e6).toFixed(2)} M`)}${row('pt.gpuName', m.gpu || '?')}${row('pt.screen', `${m.viewport} @${m.dpr}${m.pixelRatio !== m.dpr ? ` (${m.pixelRatio})` : ''}${GFX.key ? ` · gfx ${GFX.key}` : ''}`)}
      </table>
      <div class="sub">${t('pt.note')}</div>
      <button class="primary" id="ptSend">${t('pt.send')}</button> <button id="ptMenu">${t('pt.menu')}</button>`;
    $('resultsCard').querySelector('.sub').textContent = sub; // (a stop's name, as text)
    $('results').classList.remove('hidden');
    $('ptSend').onclick = async () => {
      $('ptSend').disabled = true;
      $('ptSend').textContent = (await sendNote({ kind: 'perftest', line: data.line, perftest: sum })) ? t('pt.sent') : t('fb.errorFailed');
    };
    $('ptMenu').onclick = () => {
      if (P.back) { $('results').classList.add('hidden'); P.back(); return; }
      // (a reference run started from another line goes back to it)
      if (params?.get('reftest')) { location.search = `?line=${encodeURIComponent(params.get('reftest'))}${gfxQuery}`; return; }
      $('results').classList.add('hidden');
      $('menu').classList.remove('hidden');
    };
    window.perfTestResult = sum; // (tools/test_perf.py)
  }
}

// The city's performance test (#1225 step 1b; the city's page, src/cityDrive.js): the same minute and stretches after
// it, on a run of the timetable driven by the autopilot over the city's tiles as they stream in round it: line REF_LINE's
// trip of the game's timetable's first day calling at REF_STOP nearest CITY_AT (rush hour), begun at that stop (LEAD s
// before it leaves there, src/cityDrive.js) with the detailed model and the timetable's trams; seed 1. Along the
// embankment into the centre: the most tiles and objects arriving and the most trams near. The trip is the data's: a
// new timetable may pick another (the result names its trip and day).
export const CITY_AT = 8 * 3600;
const REF_MODEL = 't3h'; // (the detailed model, assets/vehicles.json's first, as the line game's reference)

// the reference trip of a day's timetable (src/runCards.js readRuns with its calls): { id, si (the call it begins at),
// at (s there), line, head, run }, or null. `covered`: the shapes the city's routes cover (data/city.routes.json)
export function cityReference(day, covered, line = REF_LINE, stop = REF_STOP, at = CITY_AT) {
  let best = null;
  for (const r of pickRows(tripRows(day), day, { mode: 'stop', line, stop })) {
    // (driven on from the stop: not its last call)
    if (!r.shape || !covered.has(r.shape) || r.si >= day.calls[r.i].length / 2 - 1) continue;
    if (!best || Math.abs(r.at - at) < Math.abs(best.at - at)) best = r;
  }
  return best && { id: best.id, si: best.si, at: best.at, line: best.line, head: best.head || best.to, run: best.run != null ? `${best.group}/${best.run}` : null };
}

// Test-only clocks (#705). Slowing an entire population changes its random
// draws and who meets at a crossing. Never apply these switches on a normal ride.
export function trafficClock(q) {
  const rate = (name) => q.get(name) === '15' ? 15 : q.get(name) === '30' ? 30 : 60;
  const carHz = rate('carHz'), walkHz = rate('walkHz');
  if (carHz === 60 && walkHz === 60) return null;
  const clock = (hz) => {
    let owed = 0;
    return (h) => {
      owed += h;
      if (owed + 1e-9 < 1 / hz) return null;
      const dt = owed;
      owed = 0;
      return dt;
    };
  };
  return { carHz, walkHz, cars: clock(carHz), walkers: clock(walkHz) };
}

export class CityPerfTest extends PerfTest {
  // page: as PerfTest's (no menu's lists; its data { line: 'city' }), and begin(url) a ride (src/cityDrive.js begin: the
  // ride now, or null), day() the game's timetable's first day ({ day, routes }), autopilot() the ride's on, and
  // failed(why) the test not begun
  constructor(page) { super(page, { buttons: false }); }

  async start() {
    const P = this.page;
    let ref = null, date = null;
    try {
      const ctx = await P.day();
      date = ctx.day.date;
      ref = cityReference(ctx.day, new Set(ctx.routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape)));
    } catch (e) { console.warn('the city\'s performance test: the timetable not read', e); }
    if (!ref) { P.failed(t('pt.noCity', { line: REF_LINE, stop: REF_STOP })); return; }
    const keep = $('optModel').value;
    $('optModel').value = REF_MODEL;
    window.runSeed = 1;
    let ride = null;
    try { ride = await P.begin(`?trip=${encodeURIComponent(ref.id)}&stop=${ref.si}`); } finally {
      delete window.runSeed;
      $('optModel').value = keep;
    }
    if (!ride) return; // (not begun: the menu says why)
    P.autopilot();
    const clock = ride.api.traffic && trafficClock(new URLSearchParams(location.search));
    this.begin({ reference: true, city: true, stop: REF_STOP, trip: ref.id, date, run: ref.run, head: ref.head, dep: ref.at,
      ...(clock ? { carHz: clock.carHz, walkHz: clock.walkHz } : {}) });
    this.test.trafficClock = clock;
  }

  sub(meta, sum) {
    return `${REF_LINE} → ${meta.head} · ${meta.stop} ${hm(meta.dep)}${meta.run ? ` · ${meta.run}` : ''} · ${meta.date} · ${sum.seconds} s`;
  }
}

// ------------------------------------------------------------------ performance overlay
// Menu option: frames per second, frame time (average and worst over the last second), what the
// renderer drew and the JS heap where the browser reports it (Chromium: performance.memory). scaleSet: the menu's
// render scale now
export class PerfOverlay {
  constructor(renderer, canvas, scaleSet) {
    Object.assign(this, { renderer, canvas, scaleSet });
    this.on = false;
    this.frames = 0; this.since = performance.now(); this.last = performance.now(); this.worst = 0;
    $('optPerf').addEventListener('change', () => { this.on = $('optPerf').checked; $('perf').classList.toggle('hidden', !this.on); });
  }

  // each frame while it is on
  update(now) {
    this.frames++;
    this.worst = Math.max(this.worst, now - this.last);
    this.last = now;
    if (now - this.since < 1000) return;
    const fps = (this.frames * 1000) / (now - this.since), info = this.renderer.info.render, mem = performance.memory, canvas = this.canvas;
    $('perf').textContent = `${fps.toFixed(0)} FPS   ${(1000 / fps).toFixed(1)} ms avg   ${this.worst.toFixed(0)} ms worst\n`
      + `${info.calls} draw calls   ${(info.triangles / 1e6).toFixed(2)} M triangles`
      // (what is drawn, and the automatic scale's last decision: src/autoscale.js)
      + `\n${canvas.width} x ${canvas.height}` + (GFX.scale < 1 ? `   scale ${GFX.scale * 100} %` : '')
      + (this.scaleSet() === 'auto' && GFX.auto.length ? `   auto: ${GFX.auto.at(-1).why} (${GFX.auto.at(-1).slow} % slow frames)` : '')
      + (mem ? `\nJS heap ${(mem.usedJSHeapSize / 1e6).toFixed(0)} / ${(mem.jsHeapSizeLimit / 1e6).toFixed(0)} MB` : '');
    this.frames = 0; this.since = now; this.worst = 0;
  }
}
