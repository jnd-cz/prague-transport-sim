// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev bench (not part of the game): where a frame's time goes on the city's page (`?line=city`, src/cityDrive.js; #705).
// In the ride's page (tools/cityframe.py drives it, vsync off):
//   const { run } = await import('/tools/bench/cityframe.js'); await run({ frames: 600, pilot: true })
// The ride as the player opens it, in the cab with the mirror: a free ride stands at its place with the timetable's
// trams round it, a run (`&trip=`) is driven by the autopilot (`pilot`) from its first stop. Returns the frame
// interval (median, p95), the page's own time a frame (its scripts from the frame's start to its end, as src/perf.js
// counts it) and its parts in ms a frame: the page's own named parts (src/cityDrive.js, src/perf.js FrameParts, #1225:
// the steps of our tram, the timetable's trams and the junctions, the poses, the camera, the cab, the desk, the sound,
// the tiles and their objects, the scene's matrices, the draw and the mirror's), read from its frame log as each frame
// ends, and `rest`, the own time none of them holds; what a frame draws (calls, triangles, the scene's nodes and how
// many are meshes shown) and the GPU's own time where the browser has a timer.
// `pickTrip(line, at)`: a trip of the day's timetable to run, the line's nearest to `at` s (the ride's own fleet).
import { gpuTimer, cpuScore } from '/src/perf.js';

const median = (a) => { const s = [...a].sort((x, y) => x - y); return s.length ? s[Math.floor(s.length / 2)] : 0; };
const pct = (a, p) => { const s = [...a].sort((x, y) => x - y); return s.length ? s[Math.min(s.length - 1, Math.floor(s.length * p))] : 0; };
const mean = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0);
const ms = (x) => +x.toFixed(2);

export function pickTrip(line = '17', at = 8 * 3600) {
  const F = window.ride?.trams?.fleet;
  if (!F) return null;
  let best = null;
  // (a vehicle's first trip is not picked: it leaves a depot; the trip's shape must be one the graph covers)
  for (const v of F.vehicles) for (const t of v.trips.slice(1)) {
    if (String(t.line) !== String(line) || !F.shapes.has(t.shape)) continue;
    if (!best || Math.abs(t.dep - at) < Math.abs(best.dep - at)) best = t;
  }
  return best && { trip: best.id, date: F.day.date, dep: best.dep, head: best.head, shape: best.shape };
}

// `seconds`: the measurement ends after that long too (a run is measured over a stretch of its way, not a count of frames)
export async function run({ frames = 600, seconds = null, warm = 120, pilot = false, ratio = null } = {}) {
  const A = window.ride, R = window.renderer;
  if (!A) throw new Error('cityframe: no ride on this page (?line=city)');
  if (window.gfx) window.gfx.fixed = true;
  if (ratio) { R.setPixelRatio(ratio); window.dispatchEvent(new Event('resize')); }
  if (pilot) {
    if (!A.game.onRun) throw new Error('cityframe: the autopilot drives a run only (&trip=, &day=)');
    const { Autopilot } = await import('/src/autopilot.js');
    A.pilot = new Autopilot();
    // (a run opens a minute before its trip leaves: stepped to where the tram moves, at most 3 min)
    for (let i = 0; i < 180 * 20 && A.tram.v < 0.5; i++) A.step(0.05);
  }
  // each part's time in the frame under way (ms): the page's own parts, as its frame log takes them at the frame's end
  // (a frame the log does not count, the first after a gap, has none: all of it `rest`)
  const parts = {}, cur = {}, log = window.perfLog, spent = log.spent;
  log.spent = function (ms, sim, draw, P) {
    if (P) for (const [k, v] of P.ms) cur[k] = v;
    return spent.call(this, ms, sim, draw, P);
  };
  const undo = [() => { log.spent = spent; }], scene = A.mirror.source;
  // (render: the GPU's time of the main draw where the browser has a timer, and what it drew)
  const orig = R.render;
  let info = null, n = 0, ended = false;
  const timer = gpuTimer(R.getContext());
  let queried = 0;
  R.render = function (sc, cam) {
    const main = sc === scene && cam !== A.mirror.camera, q = main && timer && n > warm;
    if (q) { timer.begin(); queried++; }
    try { orig.call(this, sc, cam); } finally {
      if (q) timer.end();
      if (main) info = { calls: R.info.render.calls, triangles: R.info.render.triangles };
    }
  };
  undo.push(() => { R.render = orig; });
  // the page's frames: its callback of requestAnimationFrame timed whole
  const raf = window.requestAnimationFrame.bind(window), own = [], gaps = [], calls = [], tris = [], slow = [];
  let last = null, done = null, began = null;
  const finished = new Promise((ok) => { done = ok; });
  window.requestAnimationFrame = (cb) => raf((now) => {
    const t = performance.now();
    for (const k in cur) delete cur[k];
    info = null;
    cb(now);
    const t1 = performance.now();
    timer?.poll();
    if (n++ >= warm && !ended) {
      began ??= t;
      own.push(t1 - t);
      if (last !== null) gaps.push(t - last);
      let sum = 0;
      for (const k in cur) { (parts[k] ||= []).push(cur[k]); sum += cur[k]; }
      (parts.rest ||= []).push(t1 - t - sum);
      // (the slowest frames whole, with their parts: a tile's arrival shows here, not in the means)
      slow.push({ ms: t1 - t, s: A.ride.s, parts: { ...cur, rest: t1 - t - sum } });
      if (slow.length > 400) { slow.sort((x, y) => y.ms - x.ms); slow.length = 8; }
      if (info) { calls.push(info.calls); tris.push(info.triangles); }
      if (own.length === frames || (seconds && t1 - began >= seconds * 1000)) { ended = true; done(); }
    }
    last = t;
  });
  const s0 = A.ride.s, before = cpuScore(); // (the machine's speed before and after the frames, #1225 step 5)
  const gp = window.gpuPasses; // (the page's GPU passes rest: one query at a time, #1225 step 6)
  if (gp) gp.paused = true;
  try { await finished; } finally {
    if (gp) gp.paused = false;
    window.requestAnimationFrame = raf;
    for (const u of undo) u();
  }
  for (let i = 0; timer && timer.times.length < queried && i < 60; i++) { await new Promise((r) => raf(r)); timer.poll(); }
  // (a part not met in a frame counts as 0 in it: the mirror draws every other frame)
  const perFrame = {};
  for (const [k, v] of Object.entries(parts)) perFrame[k] = ms(v.reduce((x, y) => x + y, 0) / own.length);
  let nodes = 0, meshes = 0, shown = 0;
  scene.traverse((o) => { nodes++; if (o.isMesh || o.isLine || o.isPoints) meshes++; });
  scene.traverseVisible((o) => { if (o.isMesh || o.isLine || o.isPoints) shown++; });
  // the timetable's trams as drawn: how many at each level of detail (src/t3simple.js detailSimple: 2 whole, 1 without
  // the plates, 0 the body alone), and their meshes shown of all
  const detail = { 0: 0, 1: 0, 2: 0, none: 0 }, tramMeshes = { shown: 0, all: 0 };
  for (const n of A.trams?.near.values() ?? []) {
    detail[n.model.userData.detail ?? 'none']++;
    n.model.traverse((o) => { if (o.isMesh) tramMeshes.all++; });
    n.model.traverseVisible((o) => { if (o.isMesh) tramMeshes.shown++; });
  }
  const gl = R.getContext(), med = median(own);
  return {
    cpuScoreBefore: before, cpuScore: cpuScore(),
    // (the vehicle drawn: ours, and since #1202 the timetable's trams too)
    vehicle: A.model?.userData?.vehicle ?? null, kind: A.model?.userData?.kind ?? null,
    frames: own.length, drove: ms(A.ride.s - s0), speed: ms(A.tram.v), pilot: !!A.pilot, run: !!A.game.onRun,
    frameMedian: ms(median(gaps)), frameP95: ms(pct(gaps, 0.95)), fps: +(1000 / (mean(gaps) || 1)).toFixed(1),
    ownMean: ms(mean(own)), ownP90: ms(pct(own, 0.9)), ownP99: ms(pct(own, 0.99)), ownMax: ms(Math.max(...own)), parts: perFrame,
    // (frames whose own time is over 3 times the median's: their count, the time they took over the median, ms)
    hitches: { frames: own.filter((v) => v > 3 * med).length, over: ms(own.reduce((a, v) => a + (v > 3 * med ? v - med : 0), 0)) },
    slowest: slow.sort((x, y) => y.ms - x.ms).slice(0, 5).map((f) => ({ ms: ms(f.ms), s: Math.round(f.s - s0),
      parts: Object.fromEntries(Object.entries(f.parts).filter(([, v]) => v >= 0.5).sort((x, y) => y[1] - x[1]).map(([k, v]) => [k, ms(v)])) })),
    calls: Math.round(mean(calls)), triangles: Math.round(mean(tris)), nodes, meshes, shown,
    gpuMs: timer?.times.length ? ms(timer.times.reduce((a, b) => a + b, 0) / (timer.times.length / (queried / own.length))) : null,
    trams: A.trams ? { all: A.trams.count, near: A.trams.near.size, detail, meshes: tramMeshes } : null,
    tiles: window.groundTiles?.drawn.size ?? null,
    pixelRatio: R.getPixelRatio(), drawn: [gl.drawingBufferWidth, gl.drawingBufferHeight], viewport: [innerWidth, innerHeight],
    at: A.ride.at(A.ride.s).slice(0, 2).map((v) => Math.round(v)),
  };
}
