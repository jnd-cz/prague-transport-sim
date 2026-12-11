// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev bench (not part of the game): where a frame's time goes on the city's page (`?line=city`, src/cityDrive.js; #705).
// In the ride's page (tools/cityframe.py drives it, vsync off):
//   const { run } = await import('/tools/bench/cityframe.js'); await run({ frames: 600, pilot: true })
// The ride as the player opens it, in the cab with the mirror: a free ride stands at its place with the timetable's
// trams round it, a run (`&trip=`) is driven by the autopilot (`pilot`) from its first stop. Returns the frame
// interval (median, p95), the page's own time a frame (its scripts from the frame's start to its end, as src/perf.js
// counts the line game's) and its parts in ms a frame: the simulation's steps (ours, the timetable's trams, the
// junctions), the trams' poses, the tiles' and their objects' ticks, the landmarks' pass, the scene's matrices, the
// main draw, the mirror's draw, the desk and the sound; what a frame draws (calls, triangles, the scene's nodes and
// how many are meshes shown) and the GPU's own time where the browser has a timer.
// `pickTrip(line, at)`: a trip of the day's timetable to run, the line's nearest to `at` s (the ride's own fleet).
import { gpuTimer } from '/src/perf.js';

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
  // each part's time in the frame under way (ms); a part inside another is taken out of it
  const parts = {}, cur = {};
  let depth = [];
  const timed = (obj, name, key) => {
    if (!obj || typeof obj[name] !== 'function') return () => {};
    const orig = obj[name];
    obj[name] = function (...a) {
      const t = performance.now();
      depth.push(0);
      try { return orig.apply(this, a); } finally {
        const d = performance.now() - t, inner = depth.pop();
        cur[key] = (cur[key] || 0) + d - inner;
        if (depth.length) depth[depth.length - 1] += d;
      }
    };
    return () => { obj[name] = orig; };
  };
  const undo = [], scene = A.mirror.source;
  // (render: the scene's matrices first, apart; then the draw, the main one or the mirror's by its camera)
  const orig = R.render;
  let info = null, n = 0, ended = false;
  const timer = gpuTimer(R.getContext());
  let queried = 0;
  R.render = function (sc, cam) {
    const t = performance.now();
    sc.updateMatrixWorld();
    const t1 = performance.now(), auto = sc.matrixWorldAutoUpdate;
    sc.matrixWorldAutoUpdate = false;
    const q = timer && n > warm;
    if (q) { timer.begin(); queried++; }
    try { orig.call(this, sc, cam); } finally {
      if (q) timer.end();
      sc.matrixWorldAutoUpdate = auto;
      const t2 = performance.now(), k = sc !== scene ? 'draw other' : cam === A.mirror.camera ? 'draw mirror' : 'draw main';
      cur.matrices = (cur.matrices || 0) + t1 - t;
      cur[k] = (cur[k] || 0) + t2 - t1;
      if (depth.length) depth[depth.length - 1] += t2 - t;
      if (k === 'draw main') info = { calls: R.info.render.calls, triangles: R.info.render.triangles };
    }
  };
  undo.push(() => { R.render = orig; });
  undo.push(timed(A.game, 'update', 'step ours'));
  undo.push(timed(A.trams, 'step', 'step trams'));
  undo.push(timed(A.junctions, 'step', 'step junctions'));
  undo.push(timed(A.junctions, 'look', 'step junctions'));
  undo.push(timed(A.trams, 'pose', 'pose trams'));
  undo.push(timed(window.groundTiles, 'tick', 'tiles'));
  undo.push(timed(window.tileObjects, 'tick', 'tile objects'));
  undo.push(timed(window.landmarks, 'draw', 'landmarks'));
  undo.push(timed(A.mirror, 'draw', 'mirror (its own)'));
  undo.push(timed(A.hud, 'update', 'desk'));
  undo.push(timed(A.audio, 'update', 'sound'));
  // the page's frames: its callback of requestAnimationFrame timed whole
  const raf = window.requestAnimationFrame.bind(window), own = [], gaps = [], calls = [], tris = [], slow = [];
  let last = null, done = null, began = null;
  const finished = new Promise((ok) => { done = ok; });
  window.requestAnimationFrame = (cb) => raf((now) => {
    const t = performance.now();
    for (const k in cur) delete cur[k];
    depth = [];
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
  const s0 = A.ride.s;
  try { await finished; } finally {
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
