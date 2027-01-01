// SPDX-License-Identifier: AGPL-3.0-or-later
// A ride recorded and played again, with a sum of the simulation's state at each step (#1676): tools/ride_repeat.py's page
// side, and what a phone or another PC runs by itself (tools/bench/ride_repeat.html). On the game's page opened by
// ride_repeat_open.js:
//   record(spec)        a run driven by the player's keys in uneven frames (tools/test_city_replay.py's), its tape kept
//   play(file, opts)    the recording's tape on a ride begun the same way, held against the recording's sums as it goes
//   maths()             each maths function's results on inputs of our own, as a sum
//   show(address)       play() for a person: how far it is, then the result as text to copy
// A sum is of the numbers' own bits, so the last digit counts. Not in the state: the messages' text (the page's language).
export const PARTS = ['clock', 'tram', 'game', 'signals', 'trams', 'controllers', 'cars', 'walkers'];

const CAR = ['id', 'kind', 'active', 'alpha', 'dir', 's', 'd', 'v', 'vNow', 'dv', 'bold', 'toEnd', 'z', 'stood', 'why', 'changedAt', 'walkHeld'];
const WALK = ['s', 'dir', 'v', 'side', 'alpha', 'goal', 'walked', 'why', 'leave', 'waitKerb', 'clear', 'stood', 'x', 'y', 'hx', 'hy', 'z', 'turnedAt', 'scanAt'];
const TRAM = ['tau', 'v', 'late', 'behind', 'stood', 'doorU', 'yieldAt', 'dwell', 'stopUntil', 'sigRoom', 'braking', 'why', 'off'];

// Every value of the state, in order, to S: part(i), of(name) a thing of it, v(key, value)
function visit(A, S) {
  const C = A.core, G = A.game, T = A.tram, X = A.traffic?.traffic, place = A.ride.place;
  const some = (o, keys) => { for (const k of keys) S.v(k, o[k]); };
  const own = (o) => { for (const k of Object.keys(o)) { const t = typeof o[k]; if (t === 'number' || t === 'boolean') S.v(k, o[k]); } };
  S.part(0); S.of('clock');
  S.v('steps', C.ticks); S.v('time', A.time); S.v('game', G.clock); S.v('aged', C.aged);
  S.part(1); S.of('our tram');
  S.v('s', A.ride.s); S.v('edge', place.edge); S.v('off', place.off); own(T);
  S.of('our equipment'); own(T.eq);
  S.part(2); S.of('the game'); own(G);
  S.of('penalties'); own(G.penalties);
  G.messages.forEach((m, i) => { S.of(`message ${i}`); some(m, ['kind', 't', 'ttl']); });
  G.log.forEach((l, i) => { S.of(`stop ${i}`); some(l, ['name', 'missed', 'skipped', 'arr', 'dev']); });
  S.v('pilot', !!A.pilot); S.v('fast', !!A.fast);
  S.part(3);
  for (const s of G.signals) { S.of(`signal at ${Math.round(s.s)}`); S.v('state', String(s.state)); }
  S.of('switch ahead'); S.v('set', A.ride.nextSwitch(400)?.set ?? null);
  S.part(4);
  for (const [v, n] of A.trams?.near ?? []) { S.of(`tram ${v.line}/${v.run}`); S.v('s', n.place.s); S.v('of', n.R.length); some(n, TRAM); }
  S.part(5);
  for (const [id, c] of A.junctions?.ctl ?? []) {
    S.of(`controller ${typeof id === 'object' ? c.J.id ?? '' : id}`);
    S.v('clock', c.J.clock);
    for (const i of c.J.groups.keys()) S.v(`open ${i}`, c.J.open(c.J.groups[i].id));
  }
  S.part(6);
  (X?.cars ?? []).forEach((c, i) => { S.of(`car ${c.id ?? i}`); some(c, CAR); });
  S.part(7);
  (X?.slots ?? X?.walkers ?? []).forEach((w, i) => { S.of(`walker ${i}`); if (w) some(w, WALK); else S.v('none', true); });
}

const f64 = new Float64Array(1), u32 = new Uint32Array(f64.buffer);
const mix = (h, x) => Math.imul(h ^ (x | 0), 16777619);
const mixed = (h, v) => {
  if (typeof v === 'number') {
    if (v !== v) return mix(h, 5); // (a NaN's bits are the browser's choice)
    f64[0] = v + 0; // (-0 as 0)
    return mix(mix(h, u32[0]), u32[1]);
  }
  if (typeof v === 'string') { for (let i = 0; i < v.length; i++) h = mix(h, v.charCodeAt(i)); return mix(h, 0xffff); }
  return mix(h, v === undefined || v === null ? 1 : v ? 3 : 2);
};
const START = 2166136261 | 0;
const hex = (h) => (h >>> 0).toString(16).padStart(8, '0');
export const sumOf = (list) => hex(list.reduce((h, v) => mixed(h, v), START));

class Sums {
  part(i) { this.i = i; }
  of() { this.h[this.i] = mix(this.h[this.i], 11); }
  v(_, v) { this.h[this.i] = mixed(this.h[this.i], v); }
  take(A) { this.h = PARTS.map(() => START); visit(A, this); return this.h.map((h) => h >>> 0); }
}
// (the same values by name: { part: [[the thing, { key: value }], ...] })
class Named {
  part(i) { this.list = this.out[PARTS[i]] = []; }
  of(name) { this.now = {}; this.list.push([name, this.now]); }
  v(k, v) { this.now[k] = v === undefined ? null : v; }
  take(A) { this.out = {}; visit(A, this); return this.out; }
}

const differing = (a, b) => PARTS.filter((_, i) => a[i] !== b[i]);

// The ride of a recording begun: the menu's choices as they were then, for this ride alone (nothing is stored)
const MAKING = 200000;
async function begin({ url, seed, options = null, graph = null }, taping, { making = false, sites = false } = {}) {
  window.headless = true;
  window.headlessDraw = false;
  window.runSeed = seed;
  window.tape = taping;
  for (const e of document.querySelectorAll('select[id^=opt], input[type=checkbox][id^=opt]')) {
    const was = options?.[e.id];
    if (was === undefined || e.id === 'optLang') continue;
    if (e.type === 'checkbox') e.checked = was; else if (e.value !== was) e.value = was;
  }
  const M = window.rideMaths;
  if (M) Object.assign(M, { in: true, n: 0, a: 0, r: 0, want: making ? MAKING : 0, where: sites });
  if (!await window.cityPage.begin(url)) throw new Error('the ride did not start');
  if (M) Object.assign(M, { in: false, want: 0, where: false });
  const A = window.ride, F = A.traffic?.feed;
  A.paused = true;
  if (A.core.ticks) throw new Error(`the page stepped the ride ${A.core.ticks} times before it was held`);
  if (!A.game.onRun || !A.trams || !F) throw new Error('not the recording\'s ride: no run, no timetable trams or no cars');
  const build = A.ride.graph.build;
  if (graph && build !== graph) throw new Error(`this page has the track graph ${build}, the recording is of ${graph}: play it on the version it was made on`);
  F.auto = false; // (the tiles come at the recording's steps alone: settled)
  await settled(A);
  return A;
}
const settled = (A) => { const [x, y] = A.traffic.traffic.focus(); return A.traffic.feed.sync(x, y); };
const options = () => Object.fromEntries([...document.querySelectorAll('select[id^=opt], input[type=checkbox][id^=opt]')].map((e) => [e.id, e.type === 'checkbox' ? e.checked : e.value]));

// Every step of the ride looked at as it is made. `against`: a recording's steps, the first that differs from them kept by
// name; `named`: steps to keep by name whatever they are; `wanted`: the step whose maths calls are listed (0: the ride's
// making, its first MAKING calls); `sitesEvery`: the places in the code of that many steps' calls
function watched(A, { against = null, named = [], wanted = null, sitesEvery = 0 } = {}) {
  const C = A.core, tick = C.tick, S = new Sums(), N = new Named(), M = window.rideMaths;
  const W = { steps: [S.take(A)], seconds: [0], parted: null, named: {}, maths: M ? [[M.n, M.a >>> 0, M.r >>> 0]] : null, calls: wanted === 0 ? M.calls : null };
  let t = 0, next = 1;
  const look = (k) => {
    const sums = W.steps[k];
    if (named.includes(k)) W.named[k] = N.take(A);
    if (against && !W.parted && against[k] && differing(sums, against[k]).length) W.parted = { step: k, second: Math.ceil(t - 1e-6), parts: differing(sums, against[k]), state: N.take(A) };
  };
  look(0);
  C.tick = function (h) {
    const k = this.ticks + 1;
    if (M) Object.assign(M, { in: true, n: 0, a: 0, r: 0, want: k === wanted ? Infinity : 0, where: !!sitesEvery && k % sitesEvery === 0 });
    tick.call(this, h);
    if (M) { M.in = M.where = false; M.want = 0; W.maths.push([M.n, M.a >>> 0, M.r >>> 0]); if (k === wanted) W.calls = M.calls; }
    t += h;
    W.steps.push(S.take(A));
    look(k);
    // (the second of the game ends with this step)
    if (t >= next - 1e-6) { W.seconds.push(k); next++; }
  };
  W.result = () => ({ steps: W.steps, seconds: W.seconds, parted: W.parted, named: W.named, maths: W.maths, calls: W.calls,
    sites: M && sitesEvery ? M.sites : null, end: { s: A.ride.s, points: A.game.score }, final: sumOf(W.steps[W.steps.length - 1]), sum: sumOf(W.seconds.flatMap((k) => W.steps[k])) });
  return W;
}

// `keys`: [step, 'down' | 'up', key, code, shift] as tools/test_city_replay.py has them; `end`: steps; `look`: steps between
// two times the tiles are settled
export async function record({ url, seed = 1, keys, end, look = 400, commit = null }) {
  const opts = options(), A = await begin({ url, seed }, true), C = A.core, W = watched(A), at = [];
  const press = ([, way, key, code, shiftKey = false]) => window.dispatchEvent(new KeyboardEvent(`key${way}`, { key, code, shiftKey, bubbles: true }));
  let i = 0, n = 0;
  while (C.ticks < end) {
    const was = Math.floor(C.ticks / look);
    C.advance([0.017, 0.034, 0.009, 0.05, 0.0166][n++ % 5]); // (uneven frames, none or several steps each)
    C.settle();
    for (; i < keys.length && keys[i][0] <= C.ticks; i++) press(keys[i]);
    if (Math.floor(C.ticks / look) !== was) { at.push(C.ticks); await settled(A); await new Promise((r) => setTimeout(r, 0)); }
  }
  if (at[at.length - 1] !== C.ticks) at.push(C.ticks);
  if (C.tapeCut) throw new Error('the tape ended before the ride');
  const { steps, seconds, end: ended, final, sum } = W.result();
  return { v: 1, commit, graph: A.ride.graph.build, url, seed, options: opts, tape: C.tape, at, browser: navigator.userAgent, maths: maths(), steps, seconds, ended, final, sum };
}

export async function play(file, { named = [], wanted = null, sitesEvery = 0, without = null, progress = null } = {}) {
  const A = await begin(file, false, { making: wanted === 0, sites: !!sitesEvery }), t0 = performance.now();
  const W = watched(A, { against: file.steps, named, wanted, sitesEvery });
  const go = A.core.replay(without === null ? file.tape : file.tape.filter((_, i) => i !== without)), last = file.at[file.at.length - 1];
  for (const k of file.at) {
    go(k);
    await settled(A);
    progress?.(k / last, W.parted);
    await new Promise((r) => setTimeout(r, 0));
  }
  return { ...W.result(), browser: navigator.userAgent, ms: Math.round(performance.now() - t0) };
}

// The maths functions on the same numbers everywhere (mulberry32 of src/random.js, whole numbers alone): a sum of each
// one's results. `sqrt` is exact by the language's rules, so it is the same in every browser or the sum is wrong
export function maths(n = 20000) {
  const out = {};
  const run = (name, f, ...ranges) => {
    let t = 7, h = START;
    const next = ([a, b]) => {
      t = (t + 0x6d2b79f5) | 0;
      let r = Math.imul(t ^ (t >>> 15), 1 | t);
      r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
      return a + (b - a) * (((r ^ (r >>> 14)) >>> 0) / 4294967296);
    };
    for (let i = 0; i < n; i++) h = mixed(h, f(...ranges.map(next)));
    out[name] = hex(h);
  };
  run('sqrt', Math.sqrt, [0, 1e6]);
  run('sin', Math.sin, [-7, 7]); run('cos', Math.cos, [-7, 7]); run('tan', Math.tan, [-1.5, 1.5]);
  run('asin', Math.asin, [-1, 1]); run('acos', Math.acos, [-1, 1]); run('atan', Math.atan, [-50, 50]); run('atan2', Math.atan2, [-900, 900], [-900, 900]);
  run('exp', Math.exp, [-30, 5]); run('expm1', Math.expm1, [-2, 2]); run('log', Math.log, [0, 1000]); run('log2', Math.log2, [0, 1000]);
  run('hypot', Math.hypot, [-900, 900], [-900, 900]); run('hypot of 3', Math.hypot, [-900, 900], [-900, 900], [-900, 900]);
  run('**2', (x) => x ** 2, [-900, 900]); run('**y', (x, y) => x ** y, [0, 900], [-3, 3]);
  return out;
}

// For a person at a phone or another PC: played, and the answer as text to copy
export async function show(address) {
  const box = document.createElement('div');
  box.id = 'rideRepeat';
  box.style.cssText = 'position:fixed;inset:0;z-index:2147483647;background:#111;color:#eee;font:16px/1.5 system-ui,sans-serif;padding:16px;overflow:auto;user-select:text;-webkit-user-select:text';
  const head = document.createElement('p'), text = document.createElement('textarea'), copy = document.createElement('button');
  text.readOnly = true;
  text.style.cssText = 'width:100%;height:60vh;font:13px/1.4 monospace;display:none';
  copy.textContent = 'Copy';
  copy.style.cssText = 'font-size:18px;padding:10px 24px;display:none';
  // (a page of the home network has no clipboard of its own: the text selected, and the browser's old copy)
  copy.addEventListener('click', async () => {
    text.focus(); text.select(); text.setSelectionRange(0, text.value.length);
    let ok = false;
    try { await navigator.clipboard.writeText(text.value); ok = true; } catch { ok = document.execCommand('copy'); }
    copy.textContent = ok ? 'Copied' : 'Select the text and copy it';
  });
  box.append(head, copy, text);
  document.body.append(box);
  head.textContent = 'Beginning the ride… Keep this page open and the screen on.';
  let said;
  try {
    const r = await fetch(address);
    if (!r.ok) throw new Error(`${address}: ${r.status}. Record a ride first: tools/ride_repeat.py`);
    const file = await r.json();
    const got = await play(file, { progress: (p, parted) => { head.textContent = `Playing the ride: ${Math.round(100 * p)} %${parted ? ', no longer the same' : ''}. Keep this page open and the screen on.`; } });
    said = report(file, got);
    window.rideRepeat = got;
  } catch (e) { console.error(e); said = `ride_repeat: not played\n${navigator.userAgent}\n${e.message || e}`; }
  head.textContent = 'Done. Copy the text and send it back.';
  text.value = said;
  text.style.display = copy.style.display = '';
}

export function report(file, got) {
  const mine = maths(), other = Object.keys(mine).filter((k) => mine[k] !== file.maths[k]), p = got.parted;
  const lines = [`ride_repeat ${file.v}, the ride of ${file.commit ?? 'an unnamed commit'}, sum ${file.sum}`, `browser: ${navigator.userAgent}`,
    `machine: ${navigator.platform}, ${navigator.hardwareConcurrency} threads`,
    p ? `answer: PARTS at step ${p.step}, second ${p.second}: ${p.parts.join(', ')}` : `answer: equal, ${got.steps.length - 1} steps, ${got.seconds.length - 1} s`,
    `final: ${got.final}, seconds: ${got.sum}`, `our tram's end: ${got.end.s} m, ${got.end.points} points (the recording: ${file.ended?.s} m, ${file.ended?.points} points)`, `maths: ${other.length ? `other than the recording's browser: ${other.join(', ')}` : 'as the recording\'s browser'}`,
    Object.entries(mine).map(([k, v]) => `${k} ${v}`).join(' '), `played in ${Math.round(got.ms / 1000)} s`];
  return lines.join('\n');
}
