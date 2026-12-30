// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev bench (not part of the game): the frame time and the draw calls with a tram model (#248, #250).
// In a page with the menu up (tools/frametime.py drives it in a headed browser; headless draws in software):
//   const { run } = await import('/tools/bench/frametime.js'); await run({ model: 't3h' })
// The scene: the first stop of the line's first trip, our set standing with its doors open, three more
// sets of the same model on the track ahead (fronts AI m ahead of ours: the nearest at its full level, the
// two others at the lighter one, as traffic sets them), the camera fixed 14 m off the platform side. The
// game runs (a paused one draws 4 frames a second, #149) with the run's seeded traffic.
// Returns the frame interval (median, p95; vsync off in the runner), the CPU time of renderer.render, the GPU's own
// time for a frame's draws where the browser has a timer (src/perf.js gpuTimer: on a fast GPU the interval is the
// CPU's, and only this shows what the fragments cost, #705), the draw calls and triangles of a frame, and each
// set's level. `fov`: the camera's vertical field in degrees
// (the cab's 62 unless given; the zoom key's 22.75, #382). `traffic`: seconds the traffic steps before the measurement,
// our tram standing, so that its cars fill the streets (#250: the street vehicles drawn; the page's ?boxcars draws the
// box cars instead); `stop`: the stop of the trip (its index in the menu); `ratio`: the renderer's pixel ratio (the
// page's own unless given: the display's, at most 1.75; a higher one makes the fragments the limit on a fast GPU).
import { startShift } from './shift.js';
import { cpuScore } from '/src/perf.js';

const AI = [45, 110, 180];

const median = (a) => { const s = [...a].sort((x, y) => x - y); return s[Math.floor(s.length / 2)]; };
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
const pct = (a, p) => { const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(s.length * p))]; };
const until = async (ok, ms = 120000) => {
  for (const t0 = performance.now(); !ok(); ) {
    if (performance.now() - t0 > ms) throw new Error('frametime: timed out waiting for the game');
    await new Promise((r) => setTimeout(r, 100));
  }
};
const count = (o) => { let n = 0; o.traverse(() => n++); return n; };
const frame = () => new Promise((r) => requestAnimationFrame(r));

// livery: a livery id (#529) our set and the sets ahead wear; none, the vehicle's own
// pageTimer: the page's own GPU passes run (src/perf.js GpuPasses) and the bench's timer does not (gpuMs null): the
// page as a player has it, to measure what its logging costs (with ?gfx=nolog against without, #1225)
export async function run({ model = 't3h', frames = 600, warm = 120, ai = AI, fov = null, livery = null, traffic = 0, stop = 0, ratio = null, pageTimer = false } = {}) {
  const $ = (id) => document.getElementById(id);
  window.runSeed = 1; // (the run's seeded stream: the same traffic for every model)
  $('selStop').value = String(stop); $('selStop').dispatchEvent(new Event('change'));
  $('selTrip').value = '0'; $('optWeather').value = 'dry'; $('optTemp').value = 'autumn'; $('optObst').value = 'off';
  $('optAuto').checked = false;
  const sel = $('optModel');
  sel.value = model; sel.dispatchEvent(new Event('change'));
  if (livery && $('optLivery')) { $('optLivery').value = livery; $('optLivery').dispatchEvent(new Event('change')); }
  await startShift({ timeout: 120 });
  await until(() => window.tramModel?.userData.vehicle === model && window.camera);
  const { makeT3, placeConsist } = await import('/src/models.js');
  const { setRiggedLevel, FULL_OUT } = await import('/src/rigged.js');
  const { gpuTimer } = await import('/src/perf.js');
  const g = window.game, route = g.route, s0 = g.tram.s;
  const at = (q) => { const p = route.at(q); return [p.x, p.y, g.profile.height(q), route.rollAt(q)]; };
  // the camera: 14 m off the platform (right) side of our set's middle, 3 m up, looking 40 m ahead
  window.freeCam = true;
  const c = route.offset(s0 - 15, -14), l = route.at(s0 + 40);
  window.camera.position.set(c.x, g.profile.height(s0 - 15) + 3, -c.y);
  window.camera.lookAt(l.x, g.profile.height(s0 + 40) + 1.5, -l.y);
  if (fov) { window.camera.fov = fov; window.camera.updateProjectionMatrix(); }
  if (window.gfx) window.gfx.fixed = true; // (no automatic render scale during a measurement: src/autoscale.js)
  if (ratio) { window.renderer.setPixelRatio(ratio); window.dispatchEvent(new Event('resize')); } // (the page's resize sets the size)
  window.camera.updateMatrixWorld();
  const sets = ai.map((d) => {
    const m = makeT3({ line: g.line, cars: 2, vehicle: model, run: '899', variant: livery ? 'T3SUCS' : null, livery });
    placeConsist(m, s0 + d, at);
    window.scene.add(m);
    const p = m.userData.cars[0].position, far = Math.hypot(p.x - window.camera.position.x, p.z - window.camera.position.z);
    setRiggedLevel(m, far < FULL_OUT ? 'full' : 'light');
    return { m, far: Math.round(far) };
  });
  for (let t = 0; t < traffic; t += 1 / 30) window.traffic.update(1 / 30);
  if (traffic) window.run.trafficView.sync(window.camera);
  // the CPU time of each render (the GPU's work shows in the frame interval)
  const r = window.renderer, orig = r.render;
  // (split: the scene's matrix update, which render does first, and the rest of render)
  const cpu = [], umw = [];
  let info = null;
  // (a query around every render of a frame: the landmarks' pass, the world, the mirror's picture when it is drawn)
  const timer = pageTimer ? null : gpuTimer(r.getContext()), gaps = [];
  let timed = 0;
  r.render = function (scene, cam) {
    const t = performance.now();
    scene.updateMatrixWorld();
    const t1 = performance.now(), auto = scene.matrixWorldAutoUpdate;
    scene.matrixWorldAutoUpdate = false;
    const measured = timer && gaps.length > 0;
    if (measured) { timer.begin(); timed++; }
    orig.call(this, scene, cam);
    if (measured) timer.end();
    scene.matrixWorldAutoUpdate = auto;
    cpu.push(performance.now() - t); umw.push(t1 - t);
    // (the game's scene only: the landmarks' pass renders its own scene first, 1 call, src/landmarks.js)
    if (!info && cpu.length > warm && scene === window.scene) info = { calls: r.info.render.calls, triangles: r.info.render.triangles };
  };
  const before = cpuScore(); // (the machine's speed before and after the frames, #1225 step 5)
  const gp = pageTimer ? null : window.gpuPasses; // (the page's GPU passes rest: one query at a time, #1225 step 6)
  if (gp) gp.paused = true;
  const n0 = window.perfLog?.n ?? 0;
  // (the page's own time a frame: its frame callbacks timed here, by their frame's time, whatever its log does: with
  // ?gfx=nolog against without, what the logging costs, #1225; the bench's own callbacks only resolve a promise)
  const raf0 = window.requestAnimationFrame, ownAt = new Map();
  let from = Infinity;
  window.requestAnimationFrame = (cb) => raf0.call(window, (ft) => {
    const a = performance.now();
    try { cb(ft); } finally { if (ft >= from) ownAt.set(ft, (ownAt.get(ft) || 0) + performance.now() - a); }
  });
  try {
    let t = performance.now();
    for (let i = 0; i < warm + frames; i++) {
      if (i === warm) from = performance.now();
      await frame();
      const now = performance.now();
      if (i >= warm) gaps.push(now - t);
      t = now;
      timer?.poll();
    }
  } finally {
    r.render = orig;
    window.requestAnimationFrame = raf0;
    if (gp) gp.paused = false;
  }
  const own = [...ownAt.values()];
  // (a query answers a few frames later: the last ones are waited for, at most a second)
  for (let i = 0; timer && timer.times.length < timed && i < 60; i++) { await frame(); timer.poll(); }
  const gpuMs = timer?.times.length ? timer.times.reduce((a, b) => a + b, 0) / (timer.times.length / (timed / gaps.length)) : null;
  const c2 = cpu.slice(warm), setNodes = sets.length ? count(sets[0].m) : 0, nodes = count(window.scene);
  for (const { m } of sets) window.scene.remove(m);
  const ms = (x) => +x.toFixed(2);
  return {
    cpuScoreBefore: before, cpuScore: cpuScore(),
    model, kind: window.tramModel.userData.kind, fov: +window.camera.fov.toFixed(2), frames: gaps.length,
    frameMedian: ms(median(gaps)), frameP95: ms(pct(gaps, 0.95)), frameP99: ms(pct(gaps, 0.99)), fps: +(1000 / median(gaps)).toFixed(1), frameMean: +mean(gaps).toFixed(3),
    // (the frames the page's frame-time log counted meanwhile: 0 with ?gfx=nolog; the page's own time a frame, its
    // frame callbacks', mean and median)
    logged: (window.perfLog?.n ?? 0) - n0, ownMean: own.length ? +mean(own).toFixed(3) : null, ownMedian: own.length ? ms(median(own)) : null,
    renderMedian: ms(median(c2)), renderP95: ms(pct(c2, 0.95)), matrixMedian: ms(median(umw.slice(warm))), ...info,
    // (the GPU's time for a frame's draws, the mean over the measured frames; null where the browser has no timer)
    gpuMs: gpuMs === null ? null : ms(gpuMs),
    nodes, tramNodes: count(window.tramModel), setNodes,
    sets: sets.map(({ m, far }) => ({ far, level: m.userData.level ?? m.userData.kind })),
    viewport: [innerWidth, innerHeight, devicePixelRatio],
    // (what the renderer draws at: the page caps the display's ratio, and ?gfx=pr1 lowers it, src/gfx.js; the
    // drawing buffer's own size, which a browser makes smaller than the canvas asks when it is too large)
    pixelRatio: window.renderer.getPixelRatio(), drawn: [r.getContext().drawingBufferWidth, r.getContext().drawingBufferHeight],
    canvas: [r.domElement.width, r.domElement.height],
    // the traffic's cars in the streets, and as drawn (src/cars.js: near and far models; none with ?boxcars)
    trafficCars: window.traffic.cars.filter((c) => c.active).length, cars: window.cars ? { ...window.cars.stats } : null,
    // the people as drawn (src/people.js: animated figures, full and middle, each its own skinned copy; the far batch)
    people: window.people ? { ...window.people.stats } : null,
  };
}
