// SPDX-License-Identifier: AGPL-3.0-or-later
// How the game runs on the player's machine (#350; src/main.js's until #421): the offer to send a shift's frame-time
// summary, the menu's performance test and its frame-rate overlay. The frame-time log itself is src/perf.js.
import { PerfLog, machine, gpuTimer } from './perf.js';
import { GFX, gfxQuery } from './gfx.js';
import { t } from './i18n.js';
import { sendNote } from './report.js';
import { PERF_KEY } from './menu.js';

const $ = (id) => document.getElementById(id);

// Every drawn frame of a shift goes into the frame-time log (src/perf.js); a note carries its summary, the
// machine and the load times, and a shift's end offers to send the summary: once, always (kept in this
// browser) or not now. Nothing is sent without a click or that "always". The menu's Data tab sets it to ask, always
// or never (src/menu.js, #896). el: the results card's place for the offer
export function offerPerf(el, perfLog, line) {
  const sum = perfLog.summary();
  if (!sum || sum.seconds < 30) return;
  let pref = null;
  try { pref = localStorage.getItem(PERF_KEY); } catch { /* (no storage) */ }
  if (pref === 'never') return;
  const send = async () => { el.textContent = (await sendNote({ kind: 'perf', line })) ? t('res.perfSent') : t('fb.errorFailed'); };
  if (pref === 'always') { send(); return; }
  el.innerHTML = `<div>${t('res.perfAsk')}</div><button id="perfSend">${t('res.perfSend')}</button> <button id="perfAlways">${t('res.perfAlways')}</button>`;
  $('perfSend').onclick = send;
  $('perfAlways').onclick = () => { try { localStorage.setItem(PERF_KEY, 'always'); } catch { /* (no storage) */ } send(); };
}

// The performance test (the menu): a minute of the autopilot on a fixed stretch, so runs on different machines
// compare: the line's middle stop, the trip nearest 8:00 there (rush hour), dry weather, seed 1, measured after
// 5 s to settle and from the departure on. It starts 10 s before the departure, not a shift's 40 s, so the wait is
// short and the minute all driving (the autopilot waited half a minute for the departure; maintainer, 2026-11-11). The
// GPU's own time per
// frame where the browser has a timer. Two buttons: the line loaded now, and the reference run: line 17 from
// Palackého náměstí with the detailed model, the heaviest line with surveyed streets, the one result every machine
// has in common. Its stop is named, not the middle one, so it stays when the route changes, even if line 17's
// runs later start from another stop such as Libuš (maintainer, 2026-11-11). From another line
// the reference opens line 17 (?reftest=<the line left>), runs there, and its "Back to the menu" goes back.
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
const REF_STOP = 'Palackého náměstí', PT_LEAD = 10;

export class PerfTest {
  // page: what the page holds now (getters: the shift's game and tram; a setter: rescale, a change of the render scale
  // run at the next frame's start) and its own: data, params, renderer, canvas, perfLog, hud, the menu's selStop,
  // selTrip and fillTrips, start(extra) the shift, applyScale and resize
  constructor(page) {
    this.page = page;
    this.test = null; // the test running: its phase, timer and logs
    $('btnPerfTest').addEventListener('click', () => this.start(false));
    $('btnPerfRef').addEventListener('click', () => {
      if (String(page.data.line) === REF_LINE) this.start(true);
      else location.search = `?line=${REF_LINE}&reftest=${encodeURIComponent(page.data.line)}${gfxQuery}`;
    });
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
    this.test = { t0: performance.now(), phase: 'warm', timer: gpuTimer(P.renderer.getContext()),
      meta: { ...P.perfLog.meta, test: true, reference, stop: data.stops[si].name } };
    P.game.msg(t('pt.running'), 'info', 8);
  }

  // each frame while a test runs
  step(now) {
    const P = this.page, game = P.game, tram = P.tram, perfLog = P.perfLog, renderer = P.renderer;
    if (!this.test || !game || game.finished) {
      if (this.test?.phase === 'windows') P.rescale = () => { P.applyScale(); P.resize(); };
      this.test = null;
      return;
    }
    const el = now - this.test.t0, pt = this.test;
    // (the minute is measured from the departure: boarding and the doors take ~14 s after the start, 2026-11-11 trace)
    const off = el > PT_WARM && (tram.v > 0.5 || el > PT_WARM + 60000);
    if (pt.phase === 'warm' && off) { pt.phase = 'run'; pt.t1 = now; pt.s0 = tram.s; perfLog.reset(pt.meta); }
    else if (pt.phase === 'run' && now - pt.t1 > PT_LEN) {
      // (the minute's numbers are taken here: the two stretches after it are apart)
      pt.sum = { ...perfLog.summary(), gpuMs: pt.timer?.median() ?? null, driven: Math.round(tram.s - pt.s0), pixelRatio: renderer.getPixelRatio() };
      pt.phase = 'wait'; pt.t2 = now; pt.wait = { n: 0, sum: 0 };
    } else if (pt.phase === 'wait' && now - pt.t2 > PT_WAIT) {
      pt.phase = 'windows'; pt.t3 = now; pt.k = -1;
      pt.logs = [new PerfLog(), new PerfLog()]; // (the half resolution's windows, the full one's)
      if (pt.timer) pt.timer.times.length = 0; // (the minute's GPU times are taken; the half windows' from here)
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
    this.test?.timer?.poll();
  }

  // the GPU's timer for this draw: the minute's draws, and the half resolution's windows'
  timing() {
    const pt = this.test;
    return (pt?.phase === 'run' || (pt?.log && pt.half)) && pt.timer;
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

  finish() {
    const P = this.page, renderer = P.renderer, data = P.data, params = P.params;
    const pt = this.test;
    this.test = null;
    P.game.paused = true;
    P.hud.show(false);
    const half = pt.logs?.[0].summary(), full = pt.logs?.[1].summary(), r1 = (x) => Math.round(x * 10) / 10;
    const sum = { ...pt.sum, ...(GFX.key ? { gfx: GFX.key } : {}),
      // (the draw waited for: ms from its first call to the picture done; the windows at half the resolution, and
      // the windows between them at the full one to read them against)
      ...(pt.wait?.n ? { drawWaitMs: r1(pt.wait.sum / pt.wait.n) } : {}),
      ...(half && full ? { half: { size: pt.size, fps: half.fps, over20: half.over[20], cpuMs: half.cpuMs ?? null, gpuMs: pt.timer?.median() ?? null,
        full: { fps: full.fps, over20: full.over[20], cpuMs: full.cpuMs ?? null } } } : {}) }, m = machine(renderer);
    // (frames over 20 ms: below a 60 Hz display's rate; a steady 30 fps has nearly all of them there and few over 50:
    // playable, not smooth. The first remote run, Intel HD Graphics 400 in Firefox: 34 fps, 74 % over 20 ms, 0.6 % over 33)
    const verdict = sum.over[20] < 5 ? 'good' : sum.over[50] < 5 ? 'ok' : 'slow';
    const row = (k, v) => `<tr><td>${t(k)}</td><td>${v}</td></tr>`;
    $('resultsCard').innerHTML = `
      <h1>${t(pt.meta.reference ? 'pt.titleRef' : 'pt.title')}</h1>
      <div class="sub">${data.line} · ${pt.meta.stop} · ${sum.seconds} s</div>
      <div style="font-size:22px;font-weight:700;margin:8px 0">${t(`pt.${verdict}`)}</div>
      <table class="res">
        ${row('pt.fps', sum.fps)}${row('pt.slow20', `${sum.over[20]} %`)}${row('pt.slow33', `${sum.over[33]} %`)}${row('pt.p90', `${sum.ms.p90} ms`)}
        ${sum.cpuMs !== undefined ? row('pt.cpu', `${sum.cpuMs} ms`) : ''}${sum.drawWaitMs !== undefined ? row('pt.drawWait', `${sum.drawWaitMs} ms`) : ''}
        ${sum.half ? row('pt.half', `${sum.half.fps} (${sum.half.size.join(' x ')}); ${t('pt.halfFull')} ${sum.half.full.fps}`) : ''}
        ${sum.gpuMs !== null ? row('pt.gpu', `${sum.gpuMs} ms`) : ''}${row('pt.draws', sum.calls.mean)}
        ${row('pt.tris', `${(sum.triangles.mean / 1e6).toFixed(2)} M`)}${row('pt.gpuName', m.gpu || '?')}${row('pt.screen', `${m.viewport} @${m.dpr}${m.pixelRatio !== m.dpr ? ` (${m.pixelRatio})` : ''}${GFX.key ? ` · gfx ${GFX.key}` : ''}`)}
      </table>
      <div class="sub">${t('pt.note')}</div>
      <button class="primary" id="ptSend">${t('pt.send')}</button> <button id="ptMenu">${t('pt.menu')}</button>`;
    $('results').classList.remove('hidden');
    $('ptSend').onclick = async () => {
      $('ptSend').disabled = true;
      $('ptSend').textContent = (await sendNote({ kind: 'perftest', line: data.line, perftest: sum })) ? t('pt.sent') : t('fb.errorFailed');
    };
    $('ptMenu').onclick = () => {
      // (a reference run started from another line goes back to it)
      if (params.get('reftest')) { location.search = `?line=${encodeURIComponent(params.get('reftest'))}${gfxQuery}`; return; }
      $('results').classList.add('hidden');
      $('menu').classList.remove('hidden');
    };
    window.perfTestResult = sum; // (tools/test_perf.py)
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
