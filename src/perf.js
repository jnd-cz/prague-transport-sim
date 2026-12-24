// SPDX-License-Identifier: AGPL-3.0-or-later
// How the game runs on the player's machine (#350): a frame-time log over a shift, the machine's facts, and
// the GPU's own time per frame where the browser offers a timer. A note carries them (src/report.js), a shift's
// end offers to send them, and the menu's performance test drives a fixed stretch to compare machines.
// A player's browser keeps vsync on, so the interval between frames stops at the display's rate: the shares of
// frames over 20 / 33 / 50 ms say whether the machine keeps up, not what a frame costs (tools/frametime.py
// measures that here, vsync off). The log is a counter per frame: no work in a frame beyond it.
// Beside the interval it keeps the page's own time in a frame (its scripts, from the frame's start to its end: the
// game's steps, the scene made ready, the draw calls sent). An interval far over it is spent drawing, in the
// browser's compositor or waiting for the display, which a smaller picture can shorten; one near it is the CPU's,
// which it cannot (#705: Firefox has no GPU timer, and most of the weak machines' results come from it).
// The performance test adds two measures that need no timer either (src/perfTest.js): the draw waited for, and a
// replay of the same departure with Low traffic.

import { GFX } from './gfx.js';
import { askWebGPU, webgpuFacts } from './webgpu.js';

const BINS = 201;          // 1 ms bins of the frame interval, the last one 200 ms and over
const GAP = 250;           // ms: the historical histogram drops these, even during continuous driving
const STRETCH = 100;       // m of route per bin of the slow frames' places
const FIRST = 300;         // m: the first stretch of a log, counted apart (the tiles arriving after the start, #711)
const PART_BINS = 1001;    // 0.1 ms bins of a part's time in a frame, the last one 100 ms and over
// A hitch (#1225 step 2): a frame interval of HITCH_MS or more, or of HITCH_X medians or more (the median of the log's
// intervals so far, from its 30th frame, in whole ms), each less half a 1 ms bin and its rounding: at 60 Hz three
// display intervals, 50.0 ms, are one (they fell under "over 50" and in the summary's 50 ms bin, 2.2 % of the city's
// test's frames here). The HITCH_LAST latest and the HITCH_WORST longest are kept whole.
const HITCH_MS = 50, HITCH_X = 3, HITCH_LAST = 50, HITCH_WORST = 20;
const EVENTS = 200;        // the latest events kept (FrameParts.event), for the hitches they fall in
const HITCH_PART = 0.5;    // ms: a part a hitch's record names

// The named parts of a frame (#1225): begin(name) … end() round each thing the frame loop does (the game's steps, the
// tiles' tick, the draw …); a part inside another is taken off the outer one's time. Each frame starts with drop();
// a frame the log counts hands its parts to PerfLog.spent, which keeps per part its mean, 90th percentile and maximum.
// Two clock reads a part, no allocation in a frame. A browser that rounds its clock (Firefox: to 1 ms or coarser
// without cross-origin isolation) leaves the means right and the small parts' percentiles in whole steps.
// event(kind, id, ms, n): something that happened, by its time (in a frame or between two: a tile's file read in a
// fetch's answer; step 2): a ground tile's meshes made ('tile'), a tile's objects ('objects'). A hitch's record names
// the events of its interval. Rare (a few a second at most): one small array each.
// With ?trace in the address (#1225 step 7) each part is a user-timing measure and each event a mark too, which a
// browser's performance recording (DevTools) shows on its timeline; the browser's buffer of them is emptied every
// MARKS_KEPT frames (the recording keeps its own).
const MARKS_KEPT = 600;
export class FrameParts {
  constructor() {
    this.stack = []; this.ms = new Map(); this.events = [];
    this.marks = typeof location !== 'undefined' && new URLSearchParams(location.search).has('trace'); this.frames = 0;
    this.off = GFX.nolog; // (?gfx=nolog: nothing recorded, src/gfx.js)
  }
  begin(name) { if (!this.off) this.stack.push(name, performance.now(), 0); }
  end() {
    const st = this.stack;
    if (!st.length) return;
    const inner = st.pop(), t0 = st.pop(), name = st.pop(), t1 = performance.now(), ms = t1 - t0;
    if (st.length) st[st.length - 1] += ms;
    this.ms.set(name, (this.ms.get(name) || 0) + ms - inner);
    if (this.marks) performance.measure(name, { start: t0, end: t1 });
  }
  // a new frame (also after a frame that threw half-way)
  drop() {
    this.stack.length = 0; this.ms.clear();
    if (this.marks && ++this.frames % MARKS_KEPT === 0) { performance.clearMeasures(); performance.clearMarks(); }
  }
  event(kind, id, ms = null, n = null) {
    if (this.off) return;
    const ev = this.events;
    if (ev.length >= EVENTS) ev.shift();
    ev.push([performance.now(), kind, id, ms === null ? null : Math.round(ms * 10) / 10, n]);
    if (this.marks) performance.mark(`${kind} ${id}`);
  }
  // the events from t0 to t1 (ms, the page's clock): [{ kind, id, ms, n, at (ms after t0) }]
  between(t0, t1) {
    const out = [];
    for (const [t, kind, id, ms, n] of this.events) if (t >= t0 && t <= t1) out.push({ kind, id, ...(ms !== null ? { ms } : {}), ...(n !== null ? { n } : {}), at: Math.round(t - t0) });
    return out;
  }
}
// the page's one recorder: the frame loop and what it calls write into it
export const frameParts = new FrameParts();

// A recording (#1225 step 7; the report's Record 30 s, src/perfReport.js): every counted frame of `ms` ms of driving
// whole, a row each: its time (ms from the recording's start), interval, own time, route position (m), game time
// stepped (ms) and its named parts (a column each, in the order first met; 0 where a part did not run); the events
// between its frames ([time, kind, id, ms, n]); the log's hitches within it. At most TRACE_ROWS rows (30 s at 200 Hz):
// a note's post stays under its 2 MB (tools/feedback.php).
const TRACE_ROWS = 6000, TRACE_EVENTS = 2000;
export class Trace {
  constructor(ms = 30000) { this.ms = ms; this.t0 = null; this.sum = 0; this.cols = new Map(); this.rows = []; this.events = []; this.last = null; }
  get done() { return this.sum >= this.ms || this.rows.length >= TRACE_ROWS; }

  // a counted frame (PerfLog.spent): its time, interval, own time, place, game time stepped (s), parts (a Map), and
  // the recorder whose events between the last frame and this one go in
  add(now, dt, own, s, sim, parts, fp) {
    if (this.done) return;
    const r2 = (x) => Math.round(x * 100) / 100;
    if (this.t0 === null) this.t0 = now - dt;
    this.sum += dt;
    const row = [r2(now - this.t0), r2(dt), r2(own), Number.isFinite(s) ? Math.round(s * 10) / 10 : null, sim === null ? null : r2(sim * 1000)];
    if (parts) for (const [k, v] of parts) { let i = this.cols.get(k); if (i === undefined) this.cols.set(k, i = this.cols.size); row[5 + i] = r2(v); }
    for (let i = 5; i < row.length; i++) row[i] ??= 0;
    this.rows.push(row);
    const from = this.last ?? this.t0;
    this.last = now;
    if (fp) for (const e of fp.between(from, now)) if (this.events.length < TRACE_EVENTS) this.events.push([r2(from + e.at - this.t0), e.kind, e.id, e.ms ?? null, e.n ?? null]);
  }

  // what a note carries: { v, seconds, frames, cut (the rows' cap reached), cols, rows, events, hitches (the log's
  // within it, their time from its start) }
  out(log) {
    const h = log?.t0 !== null && log?.hitch ? log.hitchSummary().last.filter((r) => log.t0 + r.t >= this.t0)
      .map((r) => ({ ...r, t: Math.round(log.t0 + r.t - this.t0) })) : [];
    return { v: 1, seconds: Math.round(this.sum / 100) / 10, frames: this.rows.length, cut: this.rows.length >= TRACE_ROWS,
      cols: ['t', 'dt', 'own', 's', 'sim', ...this.cols.keys()], rows: this.rows, events: this.events, hitches: h };
  }
}

const RING = 4096;          // the latest frames' times and intervals kept (the F8 strip's minute, src/perfStrip.js)
const FETCH_BINS = 2001;   // 1 ms bins of a tile file's fetch, the last one 2 s and over
const RECENT = 300;        // the latest long tasks and long animation frames kept, for the hitches they fall in
const GC_MB = 1;           // a heap drop between two frames of this much or more is a garbage collection's mark

// What happens outside the page's own frames (#1225 step 3), from the browser's own records where it keeps them
// (Chromium; elsewhere none, and the summary says so): its long tasks (PerformanceObserver 'longtask': a task of 50 ms
// or more, in a frame or between two) and its long animation frames ('long-animation-frame': a frame of 50 ms or more
// from its first task to its paint, with the time its rendering took and the scripts it ran: our frame's callback, a
// fetch's answer, a worker's message), and each of the tiles' files fetched (resource timing: its time, its size over
// the wire, whether the cache answered). One a page, started by its log (PerfLog.watch); each log counts from its reset
// (snap, since) and a hitch's record names what overlaps its interval (during).
//
// Every file of the page's load is counted by how it came (#339; the maintainer, 2026-12-21: whether a returning
// player's browser has the files or downloads them again): `files`, since the page loaded, by the kind of file.
// The host answers `no-cache` (tools/deploy.py), so a file the browser holds still makes a request, answered
// "unchanged": that round trip is counted apart from a file read from the cache with no request.

// How a file came, from its resource timing entry: 'cache' (the browser's cache, no request), 'same' (answered
// unchanged, a 304: a round trip and no body) or 'new' (downloaded); null where the entry does not tell (another
// origin's file without Timing-Allow-Origin has no sizes). `responseStatus` is not in every browser, and Chromium
// gives the kept answer's 200 for a file it asked about again (tools/test_perf.py: 200, 300 bytes over the wire for
// a body of 5000): a transfer smaller than the body it stands for is unchanged whatever the status says (a 304's
// transfer is its headers).
export function cameBy(e) {
  if (e.responseStatus === 304) return 'same';
  if (!e.transferSize) return e.decodedBodySize > 0 ? 'cache' : null;
  if (e.encodedBodySize > 0 && e.transferSize < e.encodedBodySize) return 'same';
  return 'new';
}

// the kind of one of the site's files by its address: 'tiles', 'data', 'timetable', 'assets' or 'code'; 'other' for
// anything else and for another origin's (the CDN's three.js)
export function fileKind(name, origin) {
  let u;
  try { u = new URL(name); } catch { return 'other'; }
  if (origin && u.origin !== origin) return 'other';
  const p = u.pathname;
  if (p.includes('/data/tiles/')) return 'tiles';
  if (p.includes('/timetables/') || /\/data\/[^/]*gtfs[^/]*$/.test(p)) return 'timetable';
  if (p.includes('/data/')) return 'data';
  if (p.includes('/assets/') || p.includes('/hosted/')) return 'assets';
  if (p.includes('/src/') || /\.(js|html|css|json|webmanifest)$/.test(p) || p.endsWith('/')) return 'code';
  return 'other';
}

// (the browser keeps 250 resource records unless told: more from here on, so the load's data and tiles fetched before
// the watch starts are still read; `resFull`: its 250 were full before this module ran, so some early files are missed)
const RES_KEPT = 250;
let resFull = false;
if (typeof performance !== 'undefined' && performance.getEntriesByType) {
  try {
    resFull = performance.getEntriesByType('resource').length >= RES_KEPT;
    performance.setResourceTimingBufferSize?.(6000);
  } catch { /* (not here) */ }
}

export class Outside {
  constructor() {
    this.started = false;
    this.t0 = 0;     // the page's clock when the watch started: a tile's file from before it is no ride's
    this.origin = typeof location !== 'undefined' ? location.origin : null;
    this.files = new Map(); // a kind of file -> { cache, same, new, unknown, bytes, sameMs, newMs } since the page loaded
    this.types = []; // (the entry types watched: [] where the browser has none of them)
    this.lt = { n: 0, ms: 0, max: 0 };
    this.lf = { n: 0, ms: 0, block: 0, render: 0, max: 0 };
    this.scripts = new Map(); // a long frame's script, by what called it -> { n, ms }
    this.res = { n: 0, cached: 0, bytes: 0, ms: 0, max: 0, ground: 0, objects: 0, hist: new Uint32Array(FETCH_BINS) };
    this.recent = []; // [start, end, 'task' | 'frame', blocking, render, scripts] of the latest RECENT
    this.live = new Set(); // (each log's longest since its snap: a maximum does not subtract)
  }

  start() {
    if (this.started || typeof PerformanceObserver === 'undefined') return;
    this.started = true;
    this.t0 = performance.now();
    const have = PerformanceObserver.supportedEntryTypes || [];
    const watch = (type, fn, buffered = false) => {
      if (!have.includes(type)) return;
      try { new PerformanceObserver((list) => { for (const e of list.getEntries()) fn(e); }).observe({ type, buffered }); this.types.push(type); } catch { /* (not here) */ }
    };
    watch('longtask', (e) => this.task(e));
    watch('long-animation-frame', (e) => this.frame(e));
    // (with the records kept from before: the load's files, for `files`)
    watch('resource', (e) => this.fetched(e), true);
  }

  _keep(rec) { if (this.recent.length >= RECENT) this.recent.shift(); this.recent.push(rec); }
  // a long task's entry
  task(e) {
    const L = this.lt;
    L.n++; L.ms += e.duration; if (e.duration > L.max) L.max = e.duration;
    for (const m of this.live) if (e.duration > m.lt) m.lt = e.duration;
    this._keep([e.startTime, e.startTime + e.duration, 'task']);
  }
  // a long animation frame's entry: its rendering's time from renderStart to its end; its scripts by what called them
  frame(e) {
    const L = this.lf, end = e.startTime + e.duration, render = e.renderStart > 0 ? end - e.renderStart : 0;
    L.n++; L.ms += e.duration; L.block += e.blockingDuration || 0; L.render += render; if (e.duration > L.max) L.max = e.duration;
    for (const m of this.live) if (e.duration > m.lf) m.lf = e.duration;
    const scripts = [];
    for (const s of e.scripts || []) {
      const file = (s.sourceURL || '').split('/').pop().split('?')[0];
      const name = `${s.invoker || s.invokerType}${s.sourceFunctionName ? ` ${s.sourceFunctionName}` : ''}${file ? ` (${file})` : ''}`.slice(0, 120);
      const c = this.scripts.get(name) || { n: 0, ms: 0 };
      c.n++; c.ms += s.duration;
      this.scripts.set(name, c);
      scripts.push([name, s.duration]);
    }
    this._keep([e.startTime, end, 'frame', e.blockingDuration || 0, render, scripts]);
  }
  // a resource's entry: a tile's ground or objects file (src/groundFile.js, src/tileObjects.js), the cache's where it
  // came with nothing over the wire
  fetched(e) {
    this.file(e);
    const m = /\/data\/tiles\/[^?]*\.(ground|objects)\.bin/.exec(e.name);
    if (!m || e.startTime < this.t0) return;
    const R = this.res;
    R.n++; R[m[1]]++;
    if (e.transferSize === 0 && e.decodedBodySize > 0) R.cached++;
    R.bytes += e.transferSize || 0; R.ms += e.duration; if (e.duration > R.max) R.max = e.duration;
    for (const x of this.live) if (e.duration > x.res) x.res = e.duration;
    R.hist[Math.min(FETCH_BINS - 1, Math.round(e.duration))]++;
  }

  // a file of the page, by its kind and how it came (cameBy); a round trip's and a download's times added up (they
  // overlap: it is the requests' time, not the wait's)
  file(e) {
    const kind = fileKind(e.name, this.origin), by = cameBy(e) ?? 'unknown';
    let f = this.files.get(kind);
    if (!f) this.files.set(kind, f = { cache: 0, same: 0, new: 0, unknown: 0, bytes: 0, sameMs: 0, newMs: 0 });
    f[by]++;
    f.bytes += e.transferSize || 0;
    if (by === 'same') f.sameMs += e.duration; else if (by === 'new') f.newMs += e.duration;
  }
  // { kind: { cache, same, new, unknown?, mb (over the wire), sameMs, newMs } } since the page loaded; `partial` where
  // the browser's record was full before it was read
  filesNow() {
    const out = {};
    for (const [k, f] of this.files) {
      out[k] = { cache: f.cache, same: f.same, new: f.new, ...(f.unknown ? { unknown: f.unknown } : {}),
        mb: Math.round(f.bytes / 1e5) / 10, sameMs: Math.round(f.sameMs), newMs: Math.round(f.newMs) };
    }
    if (resFull) out.partial = true;
    return out;
  }

  // the counts now, for a log's start, and its longest from here on (`max`); `prev`: the snap it replaces, whose longest
  // is no longer kept
  snap(prev = null) {
    if (prev) this.live.delete(prev.max);
    const max = { lt: 0, lf: 0, res: 0 };
    this.live.add(max);
    return { lt: { ...this.lt }, lf: { ...this.lf }, scripts: new Map([...this.scripts].map(([k, v]) => [k, { ...v }])),
      res: { ...this.res, hist: this.res.hist.slice() }, max };
  }

  // what came since a snap(): { longTasks, longFrames (with the scripts that took the most), tileFetch }, each null
  // where the browser keeps no such records
  since(s0) {
    const r = (x) => Math.round(x * 10) / 10, out = {};
    if (this.types.includes('longtask')) out.longTasks = { n: this.lt.n - s0.lt.n, ms: Math.round(this.lt.ms - s0.lt.ms), max: r(s0.max.lt) };
    if (this.types.includes('long-animation-frame')) {
      const L = this.lf, n = L.n - s0.lf.n, top = [];
      for (const [k, v] of this.scripts) {
        const ms = v.ms - (s0.scripts.get(k)?.ms || 0);
        if (ms >= 1) top.push([k, ms, v.n - (s0.scripts.get(k)?.n || 0)]);
      }
      top.sort((a, b) => b[1] - a[1]);
      out.longFrames = { n, ms: Math.round(L.ms - s0.lf.ms), blocking: Math.round(L.block - s0.lf.block), render: Math.round(L.render - s0.lf.render),
        max: r(s0.max.lf), scripts: Object.fromEntries(top.slice(0, 6).map(([k, ms, c]) => [k, { ms: Math.round(ms), n: c }])) };
    }
    if (this.types.includes('resource')) {
      const R = this.res, P = s0.res, n = R.n - P.n;
      let need = 0.9 * n, acc = 0, p90 = 0;
      for (let i = 0; i < FETCH_BINS && n; i++) if ((acc += R.hist[i] - P.hist[i]) >= need) { p90 = i; break; }
      out.tileFetch = { n, ground: R.ground - P.ground, objects: R.objects - P.objects, cached: R.cached - P.cached,
        mb: Math.round((R.bytes - P.bytes) / 1e5) / 10, ms: n ? Math.round((R.ms - P.ms) / n) : 0, p90, max: Math.round(s0.max.res) };
      out.files = this.filesNow();
    }
    return out;
  }

  // the long tasks and long frames overlapping t0 to t1 (ms, the page's clock): { longTask (ms), longFrame { ms,
  // blocking, render, scripts: { name: ms } } } of what there is
  during(t0, t1) {
    let task = 0, frame = null;
    for (const [a, b, kind, block, render, scripts] of this.recent) {
      if (b < t0 || a > t1) continue;
      if (kind === 'task') task += b - a;
      else {
        frame ??= { ms: 0, blocking: 0, render: 0, scripts: {} };
        frame.ms += b - a; frame.blocking += block; frame.render += render;
        for (const [k, ms] of scripts) frame.scripts[k] = (frame.scripts[k] || 0) + ms;
      }
    }
    const r = (x) => Math.round(x * 10) / 10, out = {};
    if (task) out.longTask = r(task);
    if (frame) {
      const top = Object.entries(frame.scripts).sort((a, b) => b[1] - a[1]).slice(0, 4);
      out.longFrame = { ms: r(frame.ms), blocking: r(frame.blocking), render: r(frame.render), scripts: Object.fromEntries(top.map(([k, v]) => [k, r(v)])) };
    }
    return out;
  }
}
export const outside = new Outside();

// The machine's speed (#1225 step 5): rounds of a fixed piece of arithmetic (square roots, a typed array read and
// written, as the game's steps do) counted for SCORE_MS ms after a short warm-up. A machine twice as fast scores about
// twice as high; one machine in another state (on battery, a busy system, a throttled processor) scores otherwise, so
// two results of one machine are read against each other only with their scores. A summary takes one as it is made
// (a click's, the game paused or ended); a performance test one more at its departure (cpuScoreBefore). A browser that
// rounds its clock to 1 ms (Firefox) counts within a round or two of 20 ms.
const SCORE_MS = 20, SCORE_WARM = 3;
const scoreBuf = new Float64Array(4096);
export function cpuScore(ms = SCORE_MS) {
  const A = scoreBuf;
  let x = 1, n = 0;
  const round = () => {
    for (let i = 0; i < 256; i++) { const k = (i * 97 + n * 31) & 4095; x = Math.sqrt(x * 1.000001 + A[k] + i); A[k] = x * 0.5; }
    n++;
  };
  for (const end = performance.now() + SCORE_WARM; performance.now() < end;) round();
  n = 0;
  for (const end = performance.now() + ms; performance.now() < end;) round();
  return Math.round((n * SCORE_MS) / ms) + (x > 1e300 ? 1 : 0); // (x read: the loop's work is not left out)
}

// A short time's distribution (0.1 ms bins to 100 ms): the GPU's passes, #1225 step 6
const FINE_BINS = 1000;
class FineDist {
  constructor() { this.n = 0; this.sum = 0; this.max = 0; this.hist = new Uint32Array(FINE_BINS); }
  add(ms) {
    if (!(ms >= 0)) return;
    this.n++; this.sum += ms; if (ms > this.max) this.max = ms;
    this.hist[Math.min(FINE_BINS - 1, Math.round(ms * 10))]++;
  }
  at(p) {
    let acc = 0;
    for (let i = 0; i < FINE_BINS; i++) if ((acc += this.hist[i]) >= p * this.n) return i / 10;
    return (FINE_BINS - 1) / 10;
  }
  get out() {
    const r = (x) => Math.round(x * 100) / 100;
    return { n: this.n, ms: this.n ? r(this.sum / this.n) : 0, p50: this.at(0.5), p90: this.at(0.9), max: r(this.max) };
  }
}

// The GPU's time per pass (#1225 step 6). Where the browser has a timer (EXT_disjoint_timer_query_webgl2: Chromium;
// Firefox has none, #705) a query round each pass the page names (main, landmarks, mirror), its answer a few frames
// later into the log of the frame it was asked in (PerfLog.gpuTime). One query runs at a time (the extension allows
// no more): a pass ends the one before. Without a timer the frame's draw is waited for (a pixel read back) once every
// WAIT_EVERY ms: its frame and the next are not counted (PerfLog.drawWaited). `paused`: a bench's own timer runs
// (tools/bench/frametime.js, cityframe.js).
const WAIT_EVERY = 1000;
const onePixel = new Uint8Array(4);
export class GpuPasses {
  constructor(gl) {
    this.gl = gl;
    this.ext = typeof gl.createQuery === 'function' ? gl.getExtension?.('EXT_disjoint_timer_query_webgl2') ?? null : null;
    this.q = null; this.pending = []; this.log = null; this.f = 0; this.sample = false; this.lastWait = 0; this.paused = false;
  }

  // a frame's draws begin: their times into `log` (null: a frame not logged, nothing asked); sample false: no draw
  // waited for in it (a performance test's own stretches, src/perfTest.js)
  frame(log, sample = true) {
    this.poll();
    this.log = this.paused || GFX.nolog ? null : log; this.sample = sample; this.f++;
  }

  pass(name) {
    if (!this.ext || !this.log) return;
    this.end();
    const q = this.gl.createQuery();
    this.gl.beginQuery(this.ext.TIME_ELAPSED_EXT, q);
    this.q = { q, name, log: this.log, f: this.f };
  }

  // the pass ends; keep false: it drew nothing (the mirror's frames between its pictures), its query dropped
  end(keep = true) {
    const c = this.q;
    if (!c) return;
    this.gl.endQuery(this.ext.TIME_ELAPSED_EXT);
    this.q = null;
    if (keep) this.pending.push(c); else this.gl.deleteQuery(c.q);
  }

  // the answers come in order; a disjoint operation (the GPU's clock reset) drops those pending
  poll() {
    const gl = this.gl, P = this.pending;
    if (!P.length) return;
    const disjoint = gl.getParameter(this.ext.GPU_DISJOINT_EXT);
    while (P.length && (disjoint || gl.getQueryParameter(P[0].q, gl.QUERY_RESULT_AVAILABLE))) {
      const c = P.shift();
      if (!disjoint) c.log.gpuTime(c.name, gl.getQueryParameter(c.q, gl.QUERY_RESULT) / 1e6, c.f);
      gl.deleteQuery(c.q);
    }
  }

  // after the frame's draw (from: when its first call was made), without a timer: the draw waited for, once a while
  wait(now, from) {
    if (this.ext || !this.log || !this.sample || now - this.lastWait < WAIT_EVERY) return;
    this.lastWait = now;
    this.gl.readPixels(0, 0, 1, 1, this.gl.RGBA, this.gl.UNSIGNED_BYTE, onePixel);
    this.log.drawWaited(performance.now() - from);
  }
}

// The programs compiled (#1225 step 6): their count (links) and the time in the calls that compile, link and wait for
// the link's end (three.js asks for its status at a program's first use, which waits for a driver that links apart),
// since the page wrapped its context (watchCompiles, as the renderer is made: before its first program)
export const compiles = { n: 0, ms: 0 };
export function watchCompiles(gl) {
  if (!gl || gl.compilesWatched || GFX.nolog) return;
  gl.compilesWatched = true;
  const wrap = (name, after) => {
    const f = gl[name];
    if (typeof f !== 'function') return;
    gl[name] = function (a, b) { const t = performance.now(); try { return f.call(gl, a, b); } finally { after(performance.now() - t, b); } };
  };
  wrap('compileShader', (ms) => { compiles.ms += ms; });
  wrap('linkProgram', (ms) => { compiles.n++; compiles.ms += ms; });
  wrap('getProgramParameter', (ms, what) => { if (what === gl.LINK_STATUS) compiles.ms += ms; });
}

// A time's distribution (1 ms bins to FETCH_BINS): its count, mean, 90th percentile and longest (#1225 step 4)
class Dist {
  constructor() { this.n = 0; this.sum = 0; this.max = 0; this.hist = new Uint32Array(FETCH_BINS); }
  add(ms) {
    if (!(ms >= 0)) return;
    this.n++; this.sum += ms; if (ms > this.max) this.max = ms;
    this.hist[Math.min(FETCH_BINS - 1, Math.round(ms))]++;
  }
  get out() {
    let need = 0.9 * this.n, acc = 0, p90 = 0;
    for (let i = 0; i < FETCH_BINS && this.n; i++) if ((acc += this.hist[i]) >= need) { p90 = i; break; }
    const r = (x) => Math.round(x * 10) / 10;
    return { ms: this.n ? r(this.sum / this.n) : 0, p90, max: r(this.max) };
  }
}
const WAY = { ground: ['fetch', 'worker', 'queue', 'wait', 'make', 'total'], objects: ['fetch', 'models', 'make', 'total'] };
const SLOW_TILES = 5; // the slowest tiles' ways kept whole

// A driving log starts afresh after warm-up. Keep an independent clock from module
// evaluation, including loading and restored pages. A late timer means the page did
// not service this callback. It cannot identify paging, a suspended OS or a busy GPU.
const HEARTBEAT = 250;
export class PageClock {
  constructor(now, wall, hidden) {
    this.start = this.last = now;
    this.wall = this.lastWall = wall;
    this.hidden = hidden;
    this.hiddenMs = this.count = 0;
    this.gaps = []; this.events = [];
    this.phase = 'load';
  }
  tick(now, wall, hidden, event = null) {
    const ms = Math.round(now - this.last), wallMs = wall - this.lastWall;
    if (this.hidden) this.hiddenMs += now - this.last;
    else if (!hidden && Math.max(ms, wallMs) >= 1000) {
      this.count++;
      this.gaps.push({ phase: this.phase, at: Math.round(this.last), ms, wallMs });
      this.gaps.sort((a, b) => Math.max(b.ms, b.wallMs) - Math.max(a.ms, a.wallMs));
      if (this.gaps.length > 12) this.gaps.pop();
    }
    if (event) {
      this.events.push({ at: Math.round(now), wallMs: wall - this.wall, event });
      if (this.events.length > 24) this.events.shift();
    }
    this.last = now; this.lastWall = wall; this.hidden = hidden;
  }
  snapshot() {
    const nav = performance.getEntriesByType('navigation')[0];
    return { navigation: nav?.type ?? null, discarded: document.wasDiscarded ?? null,
      responseEnd: Math.round(nav?.responseEnd ?? 0), start: Math.round(this.start),
      elapsedMs: Math.round(this.last - this.start), wallMs: this.lastWall - this.wall,
      hiddenMs: Math.round(this.hiddenMs), heartbeatMs: HEARTBEAT, count: this.count,
      gaps: this.gaps.slice(), events: this.events.slice() };
  }
}

const clock = !GFX.nolog && typeof document !== 'undefined' && new PageClock(performance.now(), Date.now(), document.hidden);
function pulse(event) {
  clock.tick(performance.now(), Date.now(), document.hidden, event);
  if (clock.phase === 'load' && window.loadTimes) { clock.phase = 'ready'; askWebGPU(); } // (for the reports: nothing waits for it, #1539)
}
export function testPhase(phase) {
  if (!clock) return;
  pulse(phase);
  clock.phase = phase;
}
if (clock) {
  setInterval(pulse, HEARTBEAT);
  document.addEventListener('visibilitychange', () => pulse(document.visibilityState));
  for (const name of ['freeze', 'resume']) document.addEventListener(name, () => pulse(name));
  for (const name of ['pagehide', 'pageshow']) window.addEventListener(name, (e) => pulse(e.persisted ? name + '-cached' : name));
}

export class PerfLog {
  constructor() { this.info = null; this.where = null; this.reset(); }

  // (#1225 step 2) the renderer whose counts a hitch's record compares (its programs, geometries and textures), and
  // where(): the tram's place now, { x, y, tile }, read for a hitch's record; (step 3) the browser's records of what
  // happens outside the frames watched from here (the page's log calls it; a test's own logs read them too)
  // (step 4) depth(d): the tiles' queue now into d: [ground jobs on their way, ground tiles waiting to be made, objects
  // on their way], read each counted frame
  watch(renderer, where = null, depth = null) {
    this.info = renderer.info; this.where = where; this.depthOf = depth;
    if (!GFX.nolog) outside.start();
    this.o0 = outside.snap(this.o0);
  }

  // a new shift (or test): what it ran with
  reset(meta = {}) {
    this.meta = meta;
    this.trace = null; // (a recording under way, step 7: a new log ends it)
    this.hist = new Uint32Array(BINS);
    this.n = 0; this.sum = 0; this.sim = 0; this.multi = 0;
    // (the page's own time in a frame, 1 ms bins; of it the game's steps and the draws' calls)
    this.own = { n: 0, sum: 0, sim: 0, draw: 0, hist: new Uint32Array(BINS) };
    this.parts = new Map(); // name -> { n: frames it ran in, sum, max (ms), hist (0.1 ms bins) }: FrameParts
    this.slowAt = new Map(); // route bin -> frames over 33 ms
    this.calls = { sum: 0, max: 0 }; this.tris = { sum: 0, max: 0 };
    this.last = 0;
    this.gapOnly = false;
    this.pacing = { n: 0, ms: 0, sim: 0, slow: 0, gaps: 0, max: 0 };
    this.rear = { fresh: 0, cached: 0, freshMs: 0, cachedMs: 0 };
    this.s0 = null; this.first = { n: 0, slow: 0 }; // (the frames of the first FIRST m from where the log starts)
    this.tileFails = 0;
    // (#1225 step 2) the hitches: their count, the time they took over the median in all (ms), the longest, and the
    // latest and the longest records; the median of the intervals (ms, from the 30th frame, every 64); the frame before
    // the one under way (its own time, start, parts, place, the game time it stepped, what the renderer made in it), which
    // a hitch's record names; the renderer's counts at the last frame's end
    this.t0 = null; this.med = 0;
    this.hitch = { n: 0, over: 0, max: 0, last: [], worst: [] };
    this.prev = { own: null, began: 0, parts: new Map(), s: null, sim: null, made: null, compile: 0 };
    this.lastS = null; this.lastSim = null; this.fp = null;
    this.gp = this.gg = this.gt = -1;
    // (the latest RING frames: their times and intervals, ms; `ri` the next slot)
    this.ringT = new Float64Array(RING); this.ringD = new Float32Array(RING); this.ri = 0;
    // (#1225 step 3) the interval outside the page's own frame: the interval less the frame before it's own time (1 ms
    // bins); the heap at the last frame and its drops of GC_MB or more (`moved`: the frames it read otherwise than the
    // last, 0 where the browser rounds it); the browser's records from here
    this.out = { n: 0, sum: 0, hist: new Uint32Array(BINS) };
    this.heap = { at: null, peak: 0, moved: 0, n: 0, mb: 0, drop: 0 };
    this.peakGeometry = this.peakTextures = 0;
    this.o0 = outside.snap(this.o0);
    // (step 4) the tiles' ways by phase, the slowest ground tiles' whole, those made before the log's first frame (the
    // start's window), and the queue's depth: its most and its sum over the counted frames
    this.way = { ground: Object.fromEntries(WAY.ground.map((k) => [k, new Dist()])), objects: Object.fromEntries(WAY.objects.map((k) => [k, new Dist()])),
      slow: [], start: 0 };
    this.depth = { d: [0, 0, 0], max: [0, 0, 0], sum: [0, 0, 0], n: 0 };
    // (step 6) the GPU's time per pass where the browser has a timer (GpuPasses: each pass's, and each frame's draw,
    // its passes but the mirror's, the frame `f` whose sum `s` is open), else the draws waited for and the frames left
    // out after one (`skip`); the programs compiled: the count and time at the reset and at the last counted frame's end
    this.gpu = { passes: new Map(), draw: new FineDist(), f: -1, s: 0, wait: new FineDist(), skip: 0 };
    this.c0 = { n: compiles.n, ms: compiles.ms }; this.cAt = compiles.ms;
  }

  // a pass's GPU time (ms), its query asked in the frame f (GpuPasses)
  gpuTime(name, ms, f) {
    const G = this.gpu;
    let d = G.passes.get(name);
    if (!d) G.passes.set(name, d = new FineDist());
    d.add(ms);
    if (name === 'mirror') return;
    if (f !== G.f) { if (G.f >= 0) G.draw.add(G.s); G.f = f; G.s = 0; }
    G.s += ms;
  }

  // a draw waited for (ms from its first call to the picture done, GpuPasses.wait): its frame and the next one, whose
  // interval holds the wait, are not counted
  drawWaited(ms) { this.gpu.wait.add(ms); this.gpu.skip = 2; }

  // the GPU's times as a summary carries them: { timer: true, main, landmarks, mirror: each pass's, draw: a frame's
  // passes but the mirror's }, each { n, ms (mean), p50, p90, max }; without a timer { timer: false, wait }; or null
  gpuSummary() {
    const G = this.gpu;
    if (G.passes.size) return { timer: true, ...Object.fromEntries([...G.passes].map(([k, d]) => [k, d.out])), ...(G.draw.n ? { draw: G.draw.out } : {}) };
    return G.wait.n ? { timer: false, wait: G.wait.out } : null;
  }

  // a tile's way, timed as it was made (src/groundFile.js GroundTiles.onWay, kind 'ground'; src/tileObjects.js, 'objects')
  tileWay(kind, w) {
    const D = this.way[kind];
    if (!D) return;
    for (const k of WAY[kind]) D[k].add(w[k]);
    if (!this.n) this.way.start++;
    if (kind !== 'ground') return;
    const s = this.way.slow;
    if (s.length < SLOW_TILES || w.total > s[s.length - 1].total) {
      const r1 = (x) => Math.round(x * 10) / 10;
      s.push({ key: w.key, ...Object.fromEntries(WAY.ground.map((k) => [k, r1(w[k])])), ...(this.t0 !== null ? { t: Math.round(performance.now() - this.t0) } : {}) });
      s.sort((a, b) => b.total - a.total);
      if (s.length > SLOW_TILES) s.pop();
    }
  }

  // the tiles' ways as a summary carries them: { ground: { n, fetch, worker, queue, wait, make, total: { ms, p90, max } },
  // objects: { n, fetch, models, make, total }, start (made before the first frame), depth: { jobs, ready, objects:
  // { mean, max } }, slowest: [the slowest ground tiles' ways] }, or null where none came and nothing waited
  waySummary() {
    const W = this.way, D = this.depth, part = (kind) => ({ n: W[kind].total.n, ...Object.fromEntries(WAY[kind].map((k) => [k, W[kind][k].out])) });
    if (!W.ground.total.n && !W.objects.total.n && !D.max.some((v) => v)) return null;
    const dm = (i) => ({ mean: D.n ? Math.round((D.sum[i] / D.n) * 10) / 10 : 0, max: D.max[i] });
    return { ground: part('ground'), objects: part('objects'), start: W.start, depth: { jobs: dm(0), ready: dm(1), objects: dm(2) }, slowest: W.slow.slice() };
  }

  // one drawn frame while driving: now (ms), the tram's route position, the renderer's counts, the game time it
  // stepped (s; several steps when the frame took over 50 ms, #609). True when we need its own time.
  frame(now, s, info, sim = null, previous = null) {
    if (GFX.nolog) return false; // (?gfx=nolog: the log off, src/gfx.js)
    const dt = now - this.last, skip = this.gpu.skip > 0 && this.gpu.skip-- > 0; // (after a draw waited for: step 6)
    // The city's previous animation timestamp distinguishes consecutive driving frames from
    // a return from pause. Keep long stalls here even though the historical histogram drops them.
    const consecutive = previous === this.last && previous > 0 && dt > 0 && !skip && !document.hidden;
    if (consecutive) {
      const p = this.pacing;
      p.n++; p.ms += dt; p.sim += sim * 1000;
      if (dt > 33.4) p.slow++;
      if (dt >= GAP) p.gaps++;
      p.max = Math.max(p.max, dt);
    }
    this.last = now;
    this.gapOnly = consecutive && dt >= GAP;
    if (this.gapOnly) {
      this.t0 ??= now - dt;
      this._heap();
      this._hitch(now, dt);
      this.lastS = Number.isFinite(s) ? s : null; this.lastSim = sim;
      return true; // keep the preceding work for a second stall, without changing historical means
    }
    if (!(dt > 0 && dt < GAP) || document.hidden || skip) { this.prev.own = null; return false; }
    this.hist[Math.min(BINS - 1, Math.round(dt))]++;
    this.n++; this.sum += dt;
    this.t0 ??= now;
    this.ringT[this.ri] = now; this.ringD[this.ri] = dt; this.ri = (this.ri + 1) % RING;
    this.lastNow = now; this.lastDt = dt; // (a recording's row, step 7)
    if (this.prev.own !== null) {
      const o = Math.max(0, dt - this.prev.own);
      this.out.n++; this.out.sum += o; this.out.hist[Math.min(BINS - 1, Math.round(o))]++;
    }
    this._heap();
    if (this.depthOf) {
      const D = this.depth;
      this.depthOf(D.d);
      D.n++;
      for (let i = 0; i < 3; i++) { D.sum[i] += D.d[i]; if (D.d[i] > D.max[i]) D.max[i] = D.d[i]; }
    }
    if (this.n === 30 || (this.n & 63) === 0) this.med = this.pct(0.5);
    if (dt >= this.hitchMs) this._hitch(now, dt);
    this.lastS = Number.isFinite(s) ? s : null; this.lastSim = sim;
    if (sim !== null) { this.sim += sim * 1000; if (sim > 0.0505) this.multi++; }
    if (Number.isFinite(s)) {
      if (this.s0 === null) this.s0 = s;
      if (s - this.s0 < FIRST) { this.first.n++; if (dt > 33.4) this.first.slow++; }
    }
    if (dt > 33.4 && Number.isFinite(s)) {
      const k = Math.floor(s / STRETCH);
      this.slowAt.set(k, (this.slowAt.get(k) || 0) + 1);
    }
    if (info) {
      this.calls.sum += info.calls; this.calls.max = Math.max(this.calls.max, info.calls);
      this.tris.sum += info.triangles; this.tris.max = Math.max(this.tris.max, info.triangles);
    }
    return true;
  }

  // Both paths include presenting the texture. Only a refresh also submits the rear view.
  mirror(drew, ms) {
    if (this.gapOnly) return;
    const r = this.rear;
    if (drew) { r.fresh++; r.freshMs += ms; }
    else { r.cached++; r.cachedMs += ms; }
  }

  // a counted frame's own time (ms), at its end, and of it the game's steps and the draws' calls (the scene made
  // ready and sent, not the GPU's work), and its named parts (a FrameParts, emptied here). A browser may round its
  // clock to 1 ms or coarser: the means hold.
  spent(ms, sim = 0, draw = 0, parts = null) {
    if (!(ms >= 0)) { parts?.drop(); return; }
    // (this frame, for a hitch in the interval after it: no allocation but where the renderer made something)
    const p = this.prev;
    p.own = ms; p.began = performance.now() - ms; p.s = this.lastS; p.sim = this.lastSim; p.made = this._made();
    p.compile = compiles.ms - this.cAt; this.cAt = compiles.ms; // (step 6: the programs' compiling in it, ms)
    p.parts.clear();
    if (parts) {
      this.fp = parts;
      for (const [name, t] of parts.ms) p.parts.set(name, t);
    }
    if (this.gapOnly) { parts?.drop(); return; }
    this.own.n++; this.own.sum += ms; this.own.sim += sim; this.own.draw += draw;
    this.own.hist[Math.min(BINS - 1, Math.round(ms))]++;
    this.trace?.add(this.lastNow, this.lastDt, ms, this.lastS, this.lastSim, parts?.ms, parts); // (step 7: a recording)
    if (!parts) return;
    for (const [name, t] of parts.ms) {
      let p = this.parts.get(name);
      if (!p) this.parts.set(name, p = { n: 0, sum: 0, max: 0, hist: new Uint32Array(PART_BINS) });
      p.n++; p.sum += t; if (t > p.max) p.max = t;
      p.hist[Math.min(PART_BINS - 1, Math.max(0, Math.round(t * 10)))]++;
    }
    parts.drop();
  }

  // the parts as a summary carries them, the costliest first: { name: { ms (a frame's mean, over every counted
  // frame, those it did not run in as 0), p90, max } } and `other`, the own time no part holds
  partsSummary() {
    const n = this.own.n, r = (x) => Math.round(x * 100) / 100, out = {};
    if (!n || !this.parts.size) return null;
    let held = 0;
    for (const [name, p] of [...this.parts].sort((a, b) => b[1].sum - a[1].sum)) {
      // (the frames it did not run in sit below every bin)
      let acc = n - p.n, at = 0;
      const need = 0.9 * n;
      if (acc < need) for (; at < PART_BINS; at++) if ((acc += p.hist[at]) >= need) break;
      out[name] = { ms: r(p.sum / n), p90: r(Math.min(at, PART_BINS - 1) / 10), max: r(p.max) };
      held += p.sum;
    }
    out.other = { ms: r(Math.max(0, this.own.sum - held) / n) };
    return out;
  }

  // the heap read once a counted frame (Chromium's performance.memory: rounded and still unless the browser was started
  // with --enable-precise-memory-info): a drop of GC_MB or more since the last frame is a collection's mark, `drop` (MB)
  // the last frame's, for its hitch
  _heap() {
    const m = performance.memory, H = this.heap;
    if (!m) return;
    const h = m.usedJSHeapSize;
    H.peak = Math.max(H.peak, h);
    H.drop = 0;
    if (H.at !== null && h !== H.at) {
      H.moved++;
      if (h <= H.at - GC_MB * 1e6) { H.n++; H.drop = (H.at - h) / 1e6; H.mb += H.drop; }
    }
    H.at = h;
  }

  // what the renderer made since the last counted frame's end: { programs, geometries, textures } (those that changed;
  // a count down is the dropped ones), or null
  _made() {
    const g = this.info;
    if (!g) return null;
    const p = g.programs?.length ?? 0, ge = g.memory.geometries, tx = g.memory.textures;
    this.peakGeometry = Math.max(this.peakGeometry, ge);
    this.peakTextures = Math.max(this.peakTextures, tx);
    let out = null;
    if (this.gp >= 0 && (p !== this.gp || ge !== this.gg || tx !== this.gt)) {
      out = {};
      if (p !== this.gp) out.programs = p - this.gp;
      if (ge !== this.gg) out.geometries = ge - this.gg;
      if (tx !== this.gt) out.textures = tx - this.gt;
    }
    this.gp = p; this.gg = ge; this.gt = tx;
    return out;
  }

  // A hitch (#1225 step 2): the interval `dt` up to `now` and the frame it followed (this.prev): that frame's own time,
  // its parts of HITCH_PART ms or more, the game time it stepped, the place, what the renderer made in it and the events
  // from its start to now (the tiles and objects made, in it or between the frames)
  _hitch(now, dt) {
    const h = this.hitch, p = this.prev, r1 = (x) => Math.round(x * 10) / 10;
    h.n++; h.over += Math.max(0, dt - this.med); if (dt > h.max) h.max = dt;
    let at = null;
    try { at = this.where?.() ?? null; } catch { /* (the page between rides) */ }
    const known = p.own !== null, parts = {};
    if (known) for (const [k, v] of [...p.parts].filter((e) => e[1] >= HITCH_PART).sort((a, b) => b[1] - a[1])) parts[k] = r1(v);
    const rec = { t: Math.round(now - this.t0), ms: r1(dt), med: this.med, own: known ? r1(p.own) : null, ...(known ? { outside: r1(Math.max(0, dt - p.own)) } : {}),
      ...(this.heap.drop ? { gc: r1(this.heap.drop) } : {}),
      ...(known && p.s !== null ? { s: Math.round(p.s) } : {}), ...(at ? { at: [Math.round(at.x), Math.round(at.y)], tile: at.tile ?? null } : {}),
      ...(known && p.sim !== null ? { stepped: Math.round(p.sim * 1000) } : {}), parts,
      ...(known && p.made ? { made: p.made } : {}), ...(known && p.compile >= 0.1 ? { compile: r1(p.compile) } : {}), events: this.fp ? this.fp.between(known ? p.began : now - dt, now) : [] };
    h.last.push(rec);
    if (h.last.length > HITCH_LAST) h.last.shift();
    const w = h.worst;
    if (w.length < HITCH_WORST || rec.ms > w[w.length - 1].ms) {
      w.push(rec);
      w.sort((a, b) => b.ms - a.ms);
      if (w.length > HITCH_WORST) w.pop();
    }
  }

  // the hitches as a summary carries them: { n, longest (ms), over (ms over the median in all), last, worst }, each
  // record with the browser's long tasks and long frames overlapping its interval (step 3: they come after it)
  hitchSummary() {
    const h = this.hitch, t0 = this.t0, more = (r) => ({ ...r, ...outside.during(t0 + r.t - r.ms, t0 + r.t) });
    return { n: h.n, longest: Math.round(h.max * 10) / 10, over: Math.round(h.over), last: h.last.map(more), worst: h.worst.map(more) };
  }

  // the latest frames within `ms` of `now`: [[time, interval], …] oldest first (the F8 strip, src/perfStrip.js)
  recent(now, ms) {
    const out = [];
    for (let k = 1; k <= Math.min(RING, this.n); k++) {
      const i = (this.ri - k + RING) % RING;
      if (this.ringT[i] < now - ms) break;
      out.push([this.ringT[i], this.ringD[i]]);
    }
    return out.reverse();
  }

  // the interval a frame is a hitch from (ms)
  get hitchMs() { return this.med > 0 ? Math.min(HITCH_MS - 0.5, HITCH_X * this.med - 1.5) : HITCH_MS - 0.5; }

  // a ground tile failed to decode (src/groundFile.js, #711)
  tileFailed() { this.tileFails++; }

  // the interval below which a share p of the frames fall (ms)
  pct(p, hist = this.hist, n = this.n) {
    let need = p * n, acc = 0;
    for (let i = 0; i < BINS; i++) if ((acc += hist[i]) >= need) return i;
    return BINS - 1;
  }

  over(ms) {
    let c = 0;
    for (let i = Math.ceil(ms); i < BINS; i++) c += this.hist[i];
    return this.n ? Math.round((c / this.n) * 1000) / 10 : 0; // % of frames
  }

  // what a note or a test sends: small, no per-frame data; `score`: with the machine's speed (20 ms of arithmetic:
  // left out where the summary is only looked at)
  summary(score = true) {
    if (!this.n && !this.pacing.n) return null;
    const worst = [...this.slowAt].sort((a, b) => b[1] - a[1]).slice(0, 5)
      .map(([k, c]) => ({ s: k * STRETCH, slow: c }));
    const mem = performance.memory;
    const p = this.pacing, r = this.rear, mean = (sum, n) => n ? Math.round(100 * sum / n) / 100 : null;
    const pacing = p.n ? { frames: p.n, fps: mean(1000 * p.n, p.ms), gameRate: Math.round(1000 * p.sim / p.ms) / 1000,
      over33: p.slow, gaps250: p.gaps, maxMs: Math.round(p.max * 10) / 10 } : null;
    // Even a minute made entirely of stalls must be reportable. No legacy samples.
    if (!this.n) return { ...this.meta, frames: 0, seconds: 0, fps: pacing.fps, gameRate: pacing.gameRate,
      pacing, hitches: this.hitchSummary(), over: { 20: 100, 33: 100, 50: 100 },
      ms: { p50: null, p90: null, p99: null }, calls: { mean: null }, triangles: { mean: null } };
    return {
      ...this.meta, frames: this.n, seconds: Math.round(this.sum / 100) / 10, fps: Math.round((this.n * 10000) / this.sum) / 10,
      ...(pacing ? { pacing } : {}),
      ...(r.fresh || r.cached ? { mirror: { fresh: r.fresh, cached: r.cached,
        freshMs: mean(r.freshMs, r.fresh), cachedMs: mean(r.cachedMs, r.cached) } } : {}),
      ms: { p50: this.pct(0.5), p90: this.pct(0.9), p99: this.pct(0.99) },
      // (the page's own time a frame: its mean and the time 9 frames in 10 stay within, ms)
      ...(this.own.n ? { cpuMs: Math.round((this.own.sum / this.own.n) * 10) / 10, cpuP90: this.pct(0.9, this.own.hist, this.own.n),
        cpuSim: Math.round((this.own.sim / this.own.n) * 10) / 10, cpuDraw: Math.round((this.own.draw / this.own.n) * 10) / 10 } : {}),
      // (of it the frame's named parts, #1225)
      ...(this.parts.size ? { parts: this.partsSummary() } : {}),
      over: { 20: this.over(20.5), 33: this.over(33.4), 50: this.over(50) },
      // (the game's time against the frames' real time: 1 when it keeps real time; the frames that took several steps, %)
      gameRate: Math.round((this.sim / this.sum) * 1000) / 1000, multiStep: Math.round((this.multi / this.n) * 1000) / 10,
      worst, calls: { mean: Math.round(this.calls.sum / this.n), max: this.calls.max },
      triangles: { mean: Math.round(this.tris.sum / this.n), max: this.tris.max },
      // (the first 300 m: its frames and the share over 33 ms, %)
      first300: { frames: this.first.n, over33: this.first.n ? Math.round((this.first.slow / this.first.n) * 1000) / 10 : 0 },
      ...(this.tileFails ? { tileFails: this.tileFails } : {}),
      // (the hitches, #1225 step 2: their count, the longest, the latest and the longest records)
      hitches: this.hitchSummary(),
      // (step 3: the interval outside the page's own frame, its mean and the time 9 in 10 stay within, ms; the heap's
      // drops, where the browser's heap moves; the browser's long tasks and long frames and the tiles' files fetched)
      ...(this.out.n ? { outsideMs: Math.round((this.out.sum / this.out.n) * 10) / 10, outsideP90: this.pct(0.9, this.out.hist, this.out.n) } : {}),
      ...(this.heap.at !== null ? { gc: this.heap.moved ? { n: this.heap.n, mb: Math.round(this.heap.mb) } : null } : {}),
      ...outside.since(this.o0),
      // (step 4: the tiles' ways, timed per tile, and the queue's depth)
      ...((w) => (w ? { tiles: w } : {}))(this.waySummary()),
      // (step 6: the GPU's time per pass, or the draws waited for; the programs compiled in the log and since the page opened)
      ...((g) => (g ? { gpu: g } : {}))(this.gpuSummary()),
      compiles: { n: compiles.n - this.c0.n, ms: Math.round(compiles.ms - this.c0.ms), page: { n: compiles.n, ms: Math.round(compiles.ms) } },
      // (step 5: the machine's speed as the summary is made)
      ...(score ? { cpuScore: cpuScore() } : {}),
      // Sampled JS heap and resource counts only. Neither measures process RAM or VRAM.
      ...(mem ? { heapMB: Math.round(mem.usedJSHeapSize / 1e6), heapPeakMB: Math.round(Math.max(this.heap.peak, mem.usedJSHeapSize) / 1e6) } : {}),
      ...(this.gg >= 0 ? { renderPeak: { geometries: this.peakGeometry, textures: this.peakTextures } } : {}),
    };
  }
}

// the machine as the page sees it: no identifier, only what tells machines apart for performance
export function machine(renderer) {
  const out = { cores: navigator.hardwareConcurrency || null, memoryGB: navigator.deviceMemory || null,
    screen: `${screen.width}x${screen.height}`, viewport: `${innerWidth}x${innerHeight}`, dpr: devicePixelRatio,
    touch: navigator.maxTouchPoints > 0,
    // (the page's state when the note is sent: a phone's note says whether its on-screen controls were on, #485)
    controls: document.body.classList.contains('touch'), fullscreen: !!(document.fullscreenElement || document.webkitFullscreenElement),
    standalone: matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches, orientation: screen.orientation?.type ?? null };
  if (clock) { pulse(); out.pageTiming = clock.snapshot(); }
  out.webgpu = webgpuFacts();
  try {
    const gl = renderer.getContext();
    out.webgl2 = typeof WebGL2RenderingContext !== 'undefined' && gl instanceof WebGL2RenderingContext;
    out.pixelRatio = renderer.getPixelRatio();
    // (what the frames were drawn with: the canvas as the browser gave it, the render scale and what the automatic
    // one decided, the address's switches: src/gfx.js, #705)
    out.antialias = !!gl.getContextAttributes()?.antialias;
    out.logDepth = GFX.logDepth;
    out.scale = GFX.scale;
    if (GFX.auto?.length) out.autoScale = GFX.auto;
    if (GFX.key) out.gfx = GFX.key;
    out.maxTexture = gl.getParameter(gl.MAX_TEXTURE_SIZE);
    const dbg = gl.getExtension('WEBGL_debug_renderer_info');
    // (some browsers hide it, or give only the vendor: then the GPU stays unknown)
    out.gpu = dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : null;
    out.gpuVendor = dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : null;
  } catch { /* (a lost context) */ }
  return out;
}

// the browser's name and major version from its user agent, as a player reads it (tools/feedback.py browser() the same
// way); the agent's start where it names none of these
export function browserOf(ua) {
  for (const [k, name] of [['Edg', 'Edge'], ['OPR', 'Opera'], ['Firefox', 'Firefox'], ['Chrome', 'Chrome'], ['Version', 'Safari']]) {
    const m = new RegExp(`${k}/(\\d+)`).exec(ua);
    if (m) return `${name} ${m[1]}`;
  }
  return ua.slice(0, 60);
}

// The GPU's time per frame (EXT_disjoint_timer_query_webgl2): begin()/end() around the draw, poll() each frame
// collects the answers that are ready (a query answers a few frames later). null where the browser has no timer.
// The benches' (tools/bench); the pages' own are per pass (GpuPasses)
export function gpuTimer(gl) {
  const ext = gl.getExtension?.('EXT_disjoint_timer_query_webgl2');
  if (!ext || typeof gl.createQuery !== 'function') return null;
  const pending = [], times = [];
  let q = null;
  return {
    times,
    begin() { if (q) return; q = gl.createQuery(); gl.beginQuery(ext.TIME_ELAPSED_EXT, q); },
    end() { if (!q) return; gl.endQuery(ext.TIME_ELAPSED_EXT); pending.push(q); q = null; },
    poll() {
      const disjoint = gl.getParameter(ext.GPU_DISJOINT_EXT);
      while (pending.length && gl.getQueryParameter(pending[0], gl.QUERY_RESULT_AVAILABLE)) {
        const p = pending.shift();
        if (!disjoint) times.push(gl.getQueryParameter(p, gl.QUERY_RESULT) / 1e6);
        gl.deleteQuery(p);
      }
    },
    median() {
      if (!times.length) return null;
      const a = [...times].sort((x, y) => x - y);
      return Math.round(a[a.length >> 1] * 100) / 100;
    },
  };
}
