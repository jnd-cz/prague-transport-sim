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
// stretch at half the resolution.

import { GFX } from './gfx.js';

const BINS = 201;          // 1 ms bins of the frame interval, the last one 200 ms and over
const GAP = 250;           // ms: a longer interval is a pause, a hidden tab or an idle redraw, not a frame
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
export class FrameParts {
  constructor() { this.stack = []; this.ms = new Map(); this.events = []; }
  begin(name) { this.stack.push(name, performance.now(), 0); }
  end() {
    const st = this.stack;
    if (!st.length) return;
    const inner = st.pop(), t0 = st.pop(), name = st.pop(), ms = performance.now() - t0;
    if (st.length) st[st.length - 1] += ms;
    this.ms.set(name, (this.ms.get(name) || 0) + ms - inner);
  }
  // a new frame (also after a frame that threw half-way)
  drop() { this.stack.length = 0; this.ms.clear(); }
  event(kind, id, ms = null, n = null) {
    const ev = this.events;
    if (ev.length >= EVENTS) ev.shift();
    ev.push([performance.now(), kind, id, ms === null ? null : Math.round(ms * 10) / 10, n]);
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

const RING = 4096;          // the latest frames' times and intervals kept (the F8 strip's minute, src/perfStrip.js)

export class PerfLog {
  constructor() { this.info = null; this.where = null; this.reset(); }

  // (#1225 step 2) the renderer whose counts a hitch's record compares (its programs, geometries and textures), and
  // where(): the tram's place now, { x, y, tile }, read for a hitch's record
  watch(renderer, where = null) { this.info = renderer.info; this.where = where; }

  // a new shift (or test): what it ran with
  reset(meta = {}) {
    this.meta = meta;
    this.hist = new Uint32Array(BINS);
    this.n = 0; this.sum = 0; this.sim = 0; this.multi = 0;
    // (the page's own time in a frame, 1 ms bins; of it the game's steps and the draws' calls)
    this.own = { n: 0, sum: 0, sim: 0, draw: 0, hist: new Uint32Array(BINS) };
    this.parts = new Map(); // name -> { n: frames it ran in, sum, max (ms), hist (0.1 ms bins) }: FrameParts
    this.slowAt = new Map(); // route bin -> frames over 33 ms
    this.calls = { sum: 0, max: 0 }; this.tris = { sum: 0, max: 0 };
    this.last = 0;
    this.s0 = null; this.first = { n: 0, slow: 0 }; // (the frames of the first FIRST m from where the log starts)
    this.tileFails = 0;
    // (#1225 step 2) the hitches: their count, the time they took over the median in all (ms), the longest, and the
    // latest and the longest records; the median of the intervals (ms, from the 30th frame, every 64); the frame before
    // the one under way (its own time, start, parts, place, the game time it stepped, what the renderer made in it), which
    // a hitch's record names; the renderer's counts at the last frame's end
    this.t0 = null; this.med = 0;
    this.hitch = { n: 0, over: 0, max: 0, last: [], worst: [] };
    this.prev = { own: null, began: 0, parts: new Map(), s: null, sim: null, made: null };
    this.lastS = null; this.lastSim = null; this.fp = null;
    this.gp = this.gg = this.gt = -1;
    // (the latest RING frames: their times and intervals, ms; `ri` the next slot)
    this.ringT = new Float64Array(RING); this.ringD = new Float32Array(RING); this.ri = 0;
  }

  // one drawn frame while driving: now (ms), the tram's route position, the renderer's counts, the game time it
  // stepped (s; several steps when the frame took over 50 ms, #609). True when the frame was counted.
  frame(now, s, info, sim = null) {
    const dt = now - this.last;
    this.last = now;
    if (!(dt > 0 && dt < GAP) || document.hidden) { this.prev.own = null; return false; }
    this.hist[Math.min(BINS - 1, Math.round(dt))]++;
    this.n++; this.sum += dt;
    this.t0 ??= now;
    this.ringT[this.ri] = now; this.ringD[this.ri] = dt; this.ri = (this.ri + 1) % RING;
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

  // a counted frame's own time (ms), at its end, and of it the game's steps and the draws' calls (the scene made
  // ready and sent, not the GPU's work), and its named parts (a FrameParts, emptied here). A browser may round its
  // clock to 1 ms or coarser: the means hold.
  spent(ms, sim = 0, draw = 0, parts = null) {
    if (!(ms >= 0)) { parts?.drop(); return; }
    this.own.n++; this.own.sum += ms; this.own.sim += sim; this.own.draw += draw;
    this.own.hist[Math.min(BINS - 1, Math.round(ms))]++;
    // (this frame, for a hitch in the interval after it: no allocation but where the renderer made something)
    const p = this.prev;
    p.own = ms; p.began = performance.now() - ms; p.s = this.lastS; p.sim = this.lastSim; p.made = this._made();
    p.parts.clear();
    if (!parts) return;
    this.fp = parts;
    for (const [name, t] of parts.ms) p.parts.set(name, t);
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

  // what the renderer made since the last counted frame's end: { programs, geometries, textures } (those that changed;
  // a count down is the dropped ones), or null
  _made() {
    const g = this.info;
    if (!g) return null;
    const p = g.programs?.length ?? 0, ge = g.memory.geometries, tx = g.memory.textures;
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
    const rec = { t: Math.round(now - this.t0), ms: r1(dt), med: this.med, own: known ? r1(p.own) : null,
      ...(known && p.s !== null ? { s: Math.round(p.s) } : {}), ...(at ? { at: [Math.round(at.x), Math.round(at.y)], tile: at.tile ?? null } : {}),
      ...(known && p.sim !== null ? { stepped: Math.round(p.sim * 1000) } : {}), parts,
      ...(known && p.made ? { made: p.made } : {}), events: this.fp ? this.fp.between(known ? p.began : now - dt, now) : [] };
    h.last.push(rec);
    if (h.last.length > HITCH_LAST) h.last.shift();
    const w = h.worst;
    if (w.length < HITCH_WORST || rec.ms > w[w.length - 1].ms) {
      w.push(rec);
      w.sort((a, b) => b.ms - a.ms);
      if (w.length > HITCH_WORST) w.pop();
    }
  }

  // the hitches as a summary carries them: { n, longest (ms), over (ms over the median in all), last, worst }
  hitchSummary() {
    const h = this.hitch;
    return { n: h.n, longest: Math.round(h.max * 10) / 10, over: Math.round(h.over), last: h.last.slice(), worst: h.worst.slice() };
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

  // what a note or a test sends: small, no per-frame data
  summary() {
    if (!this.n) return null;
    const worst = [...this.slowAt].sort((a, b) => b[1] - a[1]).slice(0, 5)
      .map(([k, c]) => ({ s: k * STRETCH, slow: c }));
    const mem = performance.memory;
    return {
      ...this.meta, frames: this.n, seconds: Math.round(this.sum / 100) / 10, fps: Math.round((this.n * 10000) / this.sum) / 10,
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
      ...(mem ? { heapMB: Math.round(mem.usedJSHeapSize / 1e6) } : {}),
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
