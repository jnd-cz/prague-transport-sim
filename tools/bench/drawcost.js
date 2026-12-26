// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev bench (not part of the game): what a frame of the city's page costs the page's thread at a set frame rate, and
// which layer of the world costs it (#908). tools/drawcost.py drives it on the city's page (`?line=city`):
//   const b = await import('/tools/bench/drawcost.js'); await b.begin({ line: '17', stop: 'Palackého náměstí' });
//   await b.drive({ seconds: 20, hz: 30 }); b.layers({ rounds: 12 });
//
// drive: the page's own frame is called with a clock that moves 1/hz s a frame, whatever the machine takes for it, so
// that a frame always holds the same steps of the simulation and two checkouts, or two processor rates, draw the same
// moments. (With the real clock a slowed page steps more in each frame and every figure grows with it.) A frame begins
// no sooner than 1/hz s after the last one, so the tiles' worker and fetches keep the pace they have on a machine that
// holds the rate. What a frame costs is then read against 1000 / hz ms.
// layers: the ride stopped at one moment, the scene's matrices, the main draw and the mirror's timed with every layer
// in the scene and with each one taken out, in turn: the difference is the layer's, its walk, matrices, culling,
// sorting and calls together (with, without, without, with: the machine's drift falls out; the middle rounds' mean, the
// page's clock being 0.1 ms coarse). The GPU is waited for between the draws, outside the times.
import { frameParts as P } from '/src/perf.js';
import { cityReference } from '/src/perfTest.js';

const sorted = (a) => [...a].sort((x, y) => x - y);
const pct = (a, p) => { const s = sorted(a); return s.length ? s[Math.min(s.length - 1, Math.floor(s.length * p))] : 0; };
const mean = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0);
// the mean of the middle half (at least one)
const middle = (a) => { const s = sorted(a), cut = Math.floor(s.length / 4); return mean(s.slice(cut, s.length - cut)); };
const ms = (x) => Math.round(x * 100) / 100;

// what a part of the frame is: the simulation's step (what #37's worker takes), the scene's update, the draws, the rest
export const GROUPS = {
  simulation: ['ride', 'game', 'trams', 'junctions', 'traffic'],
  'scene update': ['pose', 'trams pose', 'traffic pose', 'cars', 'people', 'camera', 'cab', 'weather', 'objects', 'tiles'],
  matrices: ['matrices'], 'main draw': ['draw', 'landmarks'], mirror: ['mirror'],
};
const groupOf = (k) => Object.keys(GROUPS).find((g) => GROUPS[g].includes(k)) || 'HUD, sound, rest';

// A run of the game's first day begun at a stop, driven by the autopilot: line's trip calling there nearest `at` (s)
export async function begin({ line = '17', stop = 'Palackého náměstí', at = 8 * 3600, traffic = 'low', model = 't3h', seed = 1 } = {}) {
  const page = window.perfTest.page, ctx = await page.day();
  const covered = new Set(ctx.routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape));
  const ref = cityReference(ctx.day, covered, line, stop, at);
  if (!ref) return null;
  document.getElementById('optModel').value = model;
  window.runSeed = seed;
  try { await window.cityPage.begin(`?trip=${encodeURIComponent(ref.id)}&stop=${ref.si}&traffic=${traffic}&obstacles=off`); } finally { delete window.runSeed; }
  window.menu.back?.();
  const { Autopilot } = await import('/src/autopilot.js');
  window.ride.pilot = new Autopilot();
  if (window.gfx) window.gfx.fixed = true;
  return ref;
}

// the page's frames taken over: `next()` runs the one asked for with the clock at `now`
function takeFrames() {
  const raf = window.requestAnimationFrame.bind(window);
  let asked = [], now = performance.now();
  window.requestAnimationFrame = (cb) => { asked.push(cb); return asked.length; };
  return {
    raf, get now() { return now; },
    next(dt) { now += dt; const cbs = asked; asked = []; for (const cb of cbs) cb(now); return cbs.length; },
    release() { window.requestAnimationFrame = raf; const cbs = asked; asked = []; for (const cb of cbs) raf(cb); },
  };
}

export async function drive({ seconds = 20, hz = 30, moving = true, warm = 2 } = {}) {
  const A = window.ride, R = window.renderer, dt = 1000 / hz, F = takeFrames(), info = R.info;
  const rows = [], log = window.perfLog, tick = () => new Promise((ok) => F.raf(ok));
  // (what the draws hold: calls and triangles of the world's own draw, not of the mirror's or the landmarks')
  const orig = R.render, scene = A.mirror.source;
  let calls = 0, tris = 0, rear = 0;
  R.render = function (sc, cam) {
    orig.call(this, sc, cam);
    if (sc !== scene) return;
    if (cam === A.mirror.camera) rear = info.render.calls; else { calls = info.render.calls; tris = info.render.triangles; }
  };
  // (the named parts as the page's log takes them at the frame's end, which clears them: src/perf.js PerfLog.spent)
  const spentAt = log.spent;
  let parts = {};
  log.spent = function (...a) { parts = Object.fromEntries(P.ms); return spentAt.apply(this, a); };
  const step = async () => {
    parts = null;
    // (no frame before its time: a machine that holds the rate waits for the display)
    const t0 = performance.now();
    F.next(dt);
    const own = performance.now() - t0;
    const kept = parts ?? Object.fromEntries(P.ms);
    while (performance.now() - t0 < dt - 4) await tick();
    await tick();
    return [t0, own, kept];
  };
  const spent = { calls: [], tris: [], rear: [] };
  let wait = 0;
  try {
    // (to its departure, at most 60 s of the clock, and `warm` s of driving: the doors, the first tiles and programs)
    for (let i = 0; moving && i < 60 * hz && A.tram.v < 0.5; i++) { await step(); wait++; }
    for (let i = 0; i < warm * hz; i++) await step();
    log.reset({});
    const s0 = A.ride.s;
    let heap = performance.memory?.usedJSHeapSize ?? null, made = [info.memory.geometries, info.memory.textures, info.programs.length], events = P.events.at(-1)?.[0] ?? 0;
    for (let i = 0; i < seconds * hz; i++) {
      rear = 0;
      const [t0, own, ps] = await step(), end = performance.now(), h = performance.memory?.usedJSHeapSize ?? null;
      const m = [info.memory.geometries, info.memory.textures, info.programs.length];
      rows.push({ own, between: P.events.filter(([t]) => t > events && (t < t0 || t > t0 + own)).reduce((a, e) => a + (e[3] || 0), 0), s: A.ride.s - s0, parts: ps,
        events: P.events.filter(([t]) => t > events).map(([, kind, id, d]) => `${kind} ${id} ${d} ms`),
        made: m.map((v, k) => v - made[k]), gc: heap !== null && heap - h > 1e6 ? ms((heap - h) / 1e6) : 0, took: end - t0 });
      made = m; heap = h; events = P.events.at(-1)?.[0] ?? events;
      spent.calls.push(calls); spent.tris.push(tris); if (rear) spent.rear.push(rear);
    }
  } finally { R.render = orig; log.spent = spentAt; F.release(); }
  const own = rows.map((r) => r.own), names = [...new Set(rows.flatMap((r) => Object.keys(r.parts)))];
  const col = (f) => { const a = rows.map(f); return { mean: ms(mean(a)), p50: ms(pct(a, 0.5)), p95: ms(pct(a, 0.95)), p99: ms(pct(a, 0.99)), max: ms(Math.max(...a)) }; };
  const inGroup = (r, g) => (g === 'HUD, sound, rest' ? r.own - Object.values(r.parts).reduce((a, b) => a + b, 0) : 0)
    + Object.entries(r.parts).reduce((a, [k, v]) => a + (groupOf(k) === g ? v : 0), 0);
  const med = Object.fromEntries(names.map((k) => [k, pct(rows.map((r) => r.parts[k] || 0), 0.5)]));
  const sum = log.summary(false);
  return {
    hz, frames: rows.length, waited: wait, metres: ms(rows.at(-1).s), speed: ms(A.tram.v),
    own: col((r) => r.own), over: { [Math.round(dt)]: rows.filter((r) => r.own > dt).length }, noSim: col((r) => r.own - inGroup(r, 'simulation')),
    groups: Object.fromEntries([...Object.keys(GROUPS), 'HUD, sound, rest'].map((g) => [g, col((r) => inGroup(r, g))])),
    parts: Object.fromEntries(names.map((k) => [k, col((r) => r.parts[k] || 0)]).sort((a, b) => b[1].mean - a[1].mean)),
    calls: Math.round(mean(spent.calls)), triangles: Math.round(mean(spent.tris)), rearCalls: Math.round(mean(spent.rear)),
    gc: { drops: rows.filter((r) => r.gc).length, mb: ms(rows.reduce((a, r) => a + r.gc, 0)) }, gpu: sum?.gpu ?? null, tiles: sum?.tiles ?? null,
    // (the slowest frames: what each took over the medians, and what was made or arrived in it)
    worst: [...rows].sort((a, b) => b.own - a.own).slice(0, 8).map((r) => ({ own: ms(r.own), at: ms(r.s),
      over: Object.fromEntries(Object.entries(r.parts).map(([k, v]) => [k, ms(v - med[k])]).filter(([, v]) => v > 1).sort((a, b) => b[1] - a[1])),
      made: r.made, gc: r.gc, events: r.events })),
    tasks: rows.flatMap((r) => r.events), rows: rows.map((r) => ({ own: ms(r.own), sim: ms(inGroup(r, 'simulation')), draw: ms(inGroup(r, 'main draw')), mirror: ms(inGroup(r, 'mirror')) })),
  };
}

// The world by layer: { name: [{ parent, node }] }, every node a direct child that can be taken off its parent
export function split() {
  const A = window.ride, out = {}, world = window.world, seen = new Set();
  const put = (name, node) => { if (!node?.parent || seen.has(node)) return; seen.add(node); (out[name] ||= []).push(node); };
  for (const n of A.trams?.near.values() ?? []) put('timetable trams', n.model);
  put('timetable trams', A.farTrams?.group); put('timetable trams', A.nearTrams?.group); // (and those drawn together, their own models hidden)
  put('our tram', A.model); put('our tram', A.nearTrams?.ours.group); // (in the mirror's picture ours is one of them)
  const objects = window.tileObjects?.group;
  for (const m of objects?.children ?? []) put(`tiles: ${m.userData.part || 'other'}`, m);
  if (objects) seen.add(objects);
  for (const g of world.children) for (const m of g.children) {
    if (m.userData.surface === 'ground') { put('ground tiles', m); seen.add(g); }
    if (m.userData.coarseGround) { put('far ground', m); seen.add(g); }
  }
  for (const m of window.landmarkCopies?.meshes ?? []) put('landmark copies', m);
  if (A.people) put('people', A.people.group);
  for (const h of A.heads.values()) put('signal heads', h);
  put('switch lamps', A.switchLamps?.group);
  put('track signs', A.trackSigns?.group);
  put('road traffic', A.traffic?.view?.group);
  if (window.weather) { put('weather', window.weather.rain); put('weather', window.weather.snow); }
  // (what no name above holds, by its place in the scene)
  const rest = (g) => { for (const m of g.children) if (!seen.has(m) && !m.isLight && !g.isMesh) {
    let inner = false;
    m.traverse((o) => { if (o !== m && seen.has(o)) inner = true; });
    if (inner) rest(m); else put(`other: ${m.name || m.userData.part || m.constructor.name}`, m);
  } };
  rest(world); rest(A.mirror.source);
  return out;
}

export function layers({ rounds = 12, gpu = true } = {}) {
  const A = window.ride, R = window.renderer, scene = A.mirror.source, camera = window.weather?.camera ?? A.view.camera, gl = R.getContext();
  const F = takeFrames(), L = split(), px = new Uint8Array(4), M = A.mirror, info = R.info.render, fog = scene.fog, { near, far } = fog;
  const mirrored = (on) => { A.farTrams?.mirrored(on); A.nearTrams?.mirrored(on); }; // (the trams drawn together: the mirror's, not the camera's)
  const wait = () => gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
  const ext = gpu ? gl.getExtension('EXT_disjoint_timer_query_webgl2') : null;
  if (window.gpuPasses) window.gpuPasses.paused = true;
  const once = () => {
    const t0 = performance.now();
    scene.updateMatrixWorld();
    const t1 = performance.now();
    scene.matrixWorldAutoUpdate = false;
    R.setRenderTarget(null);
    R.render(scene, camera);
    const t2 = performance.now(), calls = info.calls, triangles = info.triangles;
    wait();
    // (the mirror's picture as src/mirror.js draws it: the scene's fog nearer, its target, our own car shown)
    const vis = A.model.visible, t3 = performance.now();
    A.model.visible = true; fog.near = M.camera.far * 0.4; fog.far = M.camera.far; mirrored(true);
    R.setRenderTarget(M.target);
    R.render(scene, M.camera);
    const t4 = performance.now(), rear = info.calls;
    R.setRenderTarget(null);
    fog.near = near; fog.far = far; A.model.visible = vis; mirrored(false); scene.matrixWorldAutoUpdate = true;
    wait();
    return { matrices: t1 - t0, draw: t2 - t1, mirror: t4 - t3, calls, triangles, rear };
  };
  const without = (nodes, fn) => {
    const kept = new Map();
    for (const n of nodes) if (!kept.has(n.parent)) kept.set(n.parent, n.parent.children);
    const off = new Set(nodes);
    for (const [p, ch] of kept) p.children = ch.filter((c) => !off.has(c));
    try { return fn(); } finally { for (const [p, ch] of kept) p.children = ch; }
  };
  const count = (nodes) => {
    const c = { nodes: 0, meshes: 0, shown: 0, materials: new Set() };
    for (const n of nodes) {
      n.traverse((o) => { c.nodes++; if (o.isMesh || o.isLine || o.isPoints) { c.meshes++; for (const m of [o.material].flat()) c.materials.add(m); } });
      n.traverseVisible((o) => { if (o.isMesh || o.isLine || o.isPoints) c.shown++; });
    }
    return { ...c, materials: c.materials.size };
  };
  const names = Object.keys(L), T = { all: [], ...Object.fromEntries(names.map((k) => [k, []])) };
  // (the GPU's own time of the main draw with and without a layer: a query a draw, answered after the round)
  const gpuTime = (fn) => {
    if (!ext) return null;
    const q = gl.createQuery();
    gl.beginQuery(ext.TIME_ELAPSED_EXT, q); fn(); gl.endQuery(ext.TIME_ELAPSED_EXT); wait();
    return q;
  };
  const queries = Object.fromEntries(Object.keys(T).map((k) => [k, []]));
  const bare = () => { scene.matrixWorldAutoUpdate = false; R.render(scene, camera); scene.matrixWorldAutoUpdate = true; };
  let out = null;
  try {
    for (let i = 0; i < 5; i++) once();
    for (let r = 0; r < rounds; r++) {
      for (const k of names) {
        const a = once(), b = without(L[k], once), c = without(L[k], once), d = once();
        T.all.push(a, d);
        T[k].push(Object.fromEntries(Object.keys(a).map((f) => [f, (a[f] + d[f] - b[f] - c[f]) / 2])));
        if (r < 4) { queries[k].push(without(L[k], () => gpuTime(bare))); queries.all.push(gpuTime(bare)); }
      }
    }
    const med = (a, f) => pct(a.map(f), 0.5), all = Object.fromEntries(['matrices', 'draw', 'mirror', 'calls', 'triangles', 'rear'].map((f) => [f, med(T.all, (x) => x[f])]));
    out = { all: Object.fromEntries(Object.entries(all).map(([k, v]) => [k, ms(v)])), layers: {}, queries, ext };
    for (const k of names) {
      const d = (f) => ms(middle(T[k].map((x) => x[f])));
      out.layers[k] = { matrices: d('matrices'), draw: d('draw'), mirror: d('mirror'), calls: d('calls'), triangles: d('triangles'), rear: d('rear'), ...count(L[k]) };
    }
  } finally {
    fog.near = near; fog.far = far; mirrored(false); scene.matrixWorldAutoUpdate = true;
    if (window.gpuPasses) window.gpuPasses.paused = false;
    F.release();
  }
  delete out.ext; delete out.queries;
  return answers(gl, ext, queries).then((g) => {
    if (g) { out.all.gpu = ms(g.all); for (const k of names) out.layers[k].gpu = ms(g.all - g[k]); }
    return out;
  });
}

async function answers(gl, ext, queries) {
  if (!ext) return null;
  const out = {};
  for (const [k, qs] of Object.entries(queries)) {
    const a = [];
    for (const q of qs) {
      for (let i = 0; i < 100 && !gl.getQueryParameter(q, gl.QUERY_RESULT_AVAILABLE); i++) await new Promise((ok) => setTimeout(ok, 5));
      a.push(gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6);
      gl.deleteQuery(q);
    }
    out[k] = pct(a, 0.5);
  }
  return out;
}
