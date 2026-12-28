// SPDX-License-Identifier: AGPL-3.0-or-later
// How the game runs on the player's machine (#350; src/main.js's until #421): the offer to send a shift's frame-time
// summary, the menu's performance test and its frame-rate overlay. The frame-time log itself is src/perf.js.
// The city's page (src/cityDrive.js, #1225 step 1b) runs the same test on a run of its own (CityPerfTest).
import { machine, cpuScore, testPhase } from './perf.js';
import { GFX, gfxQuery } from './gfx.js';
import { t } from './i18n.js';
import { sendNote } from './report.js';
import { webgpuAnswer } from './webgpu.js';
import { PERF_KEY } from './menu.js';
import { judgeSample } from './trafficAuto.js';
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
  const send = async () => { await webgpuAnswer(); el.textContent = (await sendNote({ kind: 'perf', line })) ? t('res.perfSent') : t('fb.errorFailed'); };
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
// Keep the full minute and the separate draw-completion probe for comparison with older reports.
// Replay the same departure on Low instead of removing actors mid-ride. Compare equal time windows
// from departure, with each run's own warm-up. Never resize or recreate the canvas.
const PT_WAIT = Math.min(3000, PT_LEN / 4), PT_COMPARE = Math.min(15000, PT_LEN);
const onePixel = new Uint8Array(4);
export const REF_LINE = '17';
export const REF_STOP = 'Palackého náměstí';
const PT_LEAD = 10;

export class PerfTest {
  // The page supplies live getters for the game, tram and traffic, including after a replay.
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

  async start(reference = false, primary = null) {
    const P = this.page, data = P.data, selStop = P.selStop, selTrip = P.selTrip;
    const keep = { auto: $('optAuto').checked, weather: $('optWeather').value, rail: $('optRail').value, light: $('optLight').value, model: $('optModel').value, cars: $('optCars').value };
    if (reference) { $('optModel').value = 'detailed'; $('optCars').value = 'auto'; }
    const named = reference ? data.stops.slice(0, -1).findIndex((st) => st.name === REF_STOP) : -1;
    const si = named >= 0 ? named : Math.floor((data.stops.length - 1) / 2), at8 = (trip) => Math.abs(trip[si] - 8 * 3600);
    selStop.value = si;
    P.fillTrips();
    selTrip.value = data.timetable.reduce((b, trip, i) => (at8(trip) < at8(data.timetable[b]) ? i : b), 0);
    $('optAuto').checked = true;
    $('optWeather').value = 'dry';
    $('optRail').value = 'auto';
    $('optLight').value = 'day';
    window.runSeed = 1;
    try { await P.start({ lead: PT_LEAD }, primary ? { traffic: 'low' } : {}); } finally {
      delete window.runSeed;
      $('optAuto').checked = keep.auto;
      $('optWeather').value = keep.weather;
      $('optRail').value = keep.rail;
      $('optLight').value = keep.light;
      $('optModel').value = keep.model;
      $('optCars').value = keep.cars;
    }
    this.begin({ reference, stop: data.stops[si].name }, primary);
  }

  // the test from here on the shift just begun (`meta`: what it runs, into its result)
  begin(meta, primary) {
    testPhase(primary ? 'lowWarm' : 'warm');
    if (!primary) delete window.perfTestResult;
    const P = this.page;
    // (the GPU's times: the page's per pass, into the log of each frame, src/perf.js GpuPasses, #1225 step 6)
    this.test = { t0: performance.now(), phase: 'warm', game: P.game, primary,
      meta: { ...P.perfLog.meta, test: true, ...meta } };
    const said = t(primary ? 'pt.lowRun' : 'pt.running');
    if (P.send) P.send('say', said, 'info', 8); else P.game.msg(said, 'info', 8); // (`send`: the city's, a command to its simulation, #37)
  }

  // each frame while a test runs
  step(now) {
    const P = this.page, game = P.game, tram = P.tram, perfLog = P.perfLog, renderer = P.renderer;
    // (ended by the shift's end, or by another shift begun: the city's page begins a ride without a page load)
    if (!this.test || !game || game.finished || game !== this.test.game) {
      if (this.test) testPhase('cancel');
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
      testPhase(pt.primary ? 'lowRun' : 'run'); pt.wall = Date.now(); perfLog.reset(pt.meta);
      if (pt.meta.city) perfLog.last = now; // include a stall immediately after departure
    } else if (pt.phase === 'run') {
      const elapsedMs = Math.round(now - pt.t1);
      const traffic = P.traffic;
      if (!pt.sample && elapsedMs >= PT_COMPARE && traffic) {
        const s = perfLog.summary(false);
        if (s) pt.sample = {
          level: pt.meta.traffic, elapsedMs, driven: Math.round(tram.s - pt.s0),
          cars: traffic.cars.filter(c => c.kind === 'road' && c.active).length,
          walkers: traffic.slots?.filter(Boolean).length ?? 0,
          fps: s.pacing?.fps ?? s.fps, gameRate: s.pacing?.gameRate ?? s.gameRate,
          cpuMs: s.cpuMs, simMs: s.cpuSim, trafficMs: s.parts?.traffic?.ms, gpuMs: s.gpu?.draw?.p50,
          maxMs: s.pacing?.maxMs, size: [P.canvas.width, P.canvas.height],
          heapPeakMB: s.heapPeakMB, renderPeak: s.renderPeak,
        };
      }
      if (pt.primary) {
        if (elapsedMs >= PT_COMPARE) this.finish(pt.primary, pt.sample);
        return;
      }
      if (elapsedMs < PT_LEN) return;
      testPhase('wait');
      const timing = { wallMs: Date.now() - pt.wall, elapsedMs };
      const s = perfLog.summary();
      pt.sum = { ...s, timing, gpuMs: s?.gpu?.draw?.p50 ?? null, driven: Math.round(tram.s - pt.s0), pixelRatio: renderer.getPixelRatio() };
      pt.phase = 'wait'; pt.t2 = now; pt.wait = { n: 0, sum: 0 };
    } else if (pt.phase === 'wait' && now - pt.t2 > PT_WAIT) {
      if (!['medium', 'high'].includes(pt.sample?.level)) { this.finish(pt); return; }
      this.test = null;
      testPhase('restart');
      if (P.send) P.send('pause', true); else game.paused = true;
      // Retain the measurements only. The first game's world can be collected during the replay.
      const { meta, sum, sample, wait } = pt;
      void this.start(meta.reference, { meta, sum, sample, wait });
    }
  }

  // a draw done (from: when its first call was made): a stretch of draws waited for, counted from there
  drawn(from) {
    const pt = this.test;
    if (pt?.phase === 'wait') { this.waitForDraw(); pt.wait.n++; pt.wait.sum += performance.now() - from; }
  }
  // the log a driving frame goes into: the shift's or the current test run's, excluding waited draws
  log(perfLog) {
    const pt = this.test;
    return !pt || pt.phase === 'warm' || pt.phase === 'run' ? perfLog : null;
  }

  // the result card's line under its title
  sub(meta, sum) { return `${this.page.data.line} · ${meta.stop} · ${sum.seconds} s`; }

  finish(pt, low) {
    testPhase('done');
    const P = this.page, renderer = P.renderer, data = P.data, params = P.params;
    this.test = null;
    if (P.send) P.send('pause', true); else P.game.paused = true;
    P.hud.show(false);
    P.release?.();
    // (the city's fixed departure at Medium is the automatic traffic level's best evidence: src/trafficAuto.js)
    const kept = pt.meta.city ? judgeSample(pt.sample) : null;
    const sum = { ...pt.sum, ...(GFX.key ? { gfx: GFX.key } : {}), ...(kept ? { trafficAuto: kept } : {}),
      ...(pt.wait.n ? { drawWaitMs: Math.round(10 * pt.wait.sum / pt.wait.n) / 10 } : {}),
      ...(low?.level === 'low' ? { trafficComparison: { baseline: pt.sample, low } } : {}) }, m = machine(renderer);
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
        ${sum.trafficComparison ? row('pt.traffic', `${t('traffic.' + pt.sample.level)} ${pt.sample.fps} / ${t('traffic.low')} ${low.fps}`) : ''}
        ${sum.gpuMs !== null ? row('pt.gpu', `${sum.gpuMs} ms`) : ''}${row('pt.draws', sum.calls.mean)}${row('pt.score', `${sum.cpuScoreBefore ?? '?'} / ${sum.cpuScore}`)}
        ${row('pt.tris', `${(sum.triangles.mean / 1e6).toFixed(2)} M`)}${row('pt.gpuName', m.gpu || '?')}${row('pt.screen', `${m.viewport} @${m.dpr}${m.pixelRatio !== m.dpr ? ` (${m.pixelRatio})` : ''}${GFX.key ? ` · gfx ${GFX.key}` : ''}`)}
      </table>
      <div class="sub">${t('pt.note')}</div>
      <button class="primary" id="ptSend">${t('pt.send')}</button> <button id="ptMenu">${t('pt.menu')}</button>`;
    $('resultsCard').querySelector('.sub').textContent = sub; // (a stop's name, as text)
    $('results').classList.remove('hidden');
    $('ptSend').onclick = async () => {
      $('ptSend').disabled = true;
      await webgpuAnswer();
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

  cancel() {
    if (this.test) testPhase('cancel');
    this.test = null;
  }

  async start(reference = true, primary = null) {
    const P = this.page;
    let ref = null, date = null;
    try {
      const ctx = await P.day();
      date = ctx.day.date;
      ref = cityReference(ctx.day, new Set(ctx.routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape)));
    } catch (e) { console.warn('the city\'s performance test: the timetable not read', e); }
    if (!ref) {
      if (primary) { this.test = null; testPhase('cancel'); P.release(); }
      P.failed(t('pt.noCity', { line: REF_LINE, stop: REF_STOP }));
      return;
    }
    const keep = $('optModel').value;
    $('optModel').value = REF_MODEL;
    window.runSeed = 1;
    let ride = null;
    try { ride = await P.begin(`?trip=${encodeURIComponent(ref.id)}&stop=${ref.si}${primary ? '&traffic=low' : ''}`, !!primary); } finally {
      delete window.runSeed;
      $('optModel').value = keep;
    }
    if (!ride) { this.test = null; testPhase('cancel'); return; }
    P.autopilot();
    const clock = ride.api.traffic && trafficClock(new URLSearchParams(location.search));
    this.begin({ reference: true, city: true, stop: REF_STOP, trip: ref.id, date, run: ref.run, head: ref.head, dep: ref.at,
      ...(clock ? { carHz: clock.carHz, walkHz: clock.walkHz } : {}) }, primary);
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
