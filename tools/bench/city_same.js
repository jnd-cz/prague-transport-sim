// SPDX-License-Identifier: AGPL-3.0-or-later
// tools/city_same.py's page side: a run on the city's page stepped with no frames, the simulation's state hashed after
// every step and what is drawn every DRAWN steps; the cab's frame over many poses; the tiles' buildings. A hash says only
// whether two are the same: the bits of every number read, in order.
const f64 = new Float64Array(1), u32 = new Uint32Array(f64.buffer);
let h = 0;
const mix = (x) => { h = Math.imul(h ^ (x | 0), 16777619); };
const num = (v) => { f64[0] = v; mix(u32[0]); mix(u32[1]); };
const str = (s) => { for (let i = 0; i < s.length; i++) mix(s.charCodeAt(i)); mix(0xffff); };
const val = (v) => { if (v === undefined || v === null) mix(1); else if (typeof v === 'number') num(v); else if (typeof v === 'boolean') mix(v ? 3 : 2); else if (typeof v === 'string') str(v); };
const vals = (o, keys) => { for (const k of keys) val(o[k]); };
const taken = (fn) => { h = 2166136261; fn(); return h >>> 0; };
const words = (a) => { const u = new Uint32Array(a.buffer, a.byteOffset, a.byteLength >> 2); for (let i = 0; i < u.length; i++) mix(u[i]); };

const CAR = ['id', 'kind', 'active', 'alpha', 'dir', 's', 'd', 'v', 'vNow', 'dv', 'bold', 'toEnd', 'z', 'stood', 'why', 'hitTram', 'changedAt', 'walkHeld'];
const WALK = ['s', 'dir', 'v', 'side', 'alpha', 'goal', 'walked', 'why', 'leave', 'waitKerb', 'clear', 'stood', 'x', 'y', 'hx', 'hy', 'z', 'turnedAt', 'scanAt'];
const TRAM = ['tau', 'v', 'late', 'behind', 'stood', 'doorU', 'yieldAt', 'dwell', 'stopUntil', 'sigRoom', 'braking', 'why', 'off'];
const OURS = ['s', 'v', 'a', 'notch', 'passengers', 'voltage', 'current', 'mu', 'grade'];
const GAME = ['score', 'clock', 'nextStop', 'doorState', 'latAcc', 'currentLimit', 'collisions'];
const DRAWN = 30;

// one step's state: ours, the game, the traffic, the near trams, the signals and messages, the random draws so far
// (globalThis.cityDraws: tools/city_same.py puts the count and the hash into src/random.js as it serves it)
const state = (A) => taken(() => {
  const G = A.game, X = A.traffic, D = globalThis.cityDraws;
  mix(D.n); mix(D.h);
  vals(A.tram, OURS); vals(G, GAME);
  val(A.ride.place.edge); val(A.ride.place.off); val(A.ride.route.length);
  for (const c of G.carsOnTrack || []) { val(c.s); val(c.v); }
  mix((G.carsCrossing || []).length);
  for (const c of X?.traffic.cars ?? []) { vals(c, CAR); if (c.pose) vals(c.pose, ['x', 'y', 'z', 'hx', 'hy']); }
  for (const w of X?.traffic.slots || []) if (w) vals(w, WALK); else mix(7);
  for (const [v, n] of A.trams?.near ?? []) {
    str(`${v.line}/${v.run}`); val(n.place.s); val(n.place.length); val(n.R.length); vals(n, TRAM);
    val(n.by === 'us' ? 'us' : n.by?.id ?? (n.by ? `${n.by.line}/${n.by.run}` : null));
  }
  for (const m of G.messages) str(m.text);
  for (const s of G.signals) str(String(s.state));
});

const instances = (o) => {
  mix(o.count ?? 1);
  if (!o.instanceMatrix) return 0;
  for (let k = 0; k < 16 * o.count; k++) num(o.instanceMatrix.array[k]);
  for (const a of Object.values(o.geometry.attributes)) if (a.isInstancedBufferAttribute) for (let k = 0; k < a.itemSize * o.count; k++) num(a.array[k]);
  return o.count;
};
const place = (o) => { val(o.position.x); val(o.position.y); val(o.position.z); val(o.quaternion.x); val(o.quaternion.y); val(o.quaternion.z); val(o.quaternion.w); };

// `nudge`: the step our tram goes a billionth of a m/s faster at (tools/test_city_same.py: that it is seen)
export async function drive({ route, seed, traffic, steps, nudge = null }) {
  const B = await import('./city_run.js'), { Autopilot } = await import('/src/autopilot.js'), T = await import('three'), C = await import('/src/cameras.js');
  window.headless = true; window.headlessDraw = false;
  await B.open(route, seed, { traffic });
  const A = window.ride, G = A.game, X = A.traffic, H = 1 / 60;
  A.paused = true; A.pilot = new Autopilot(); G.pilot = A.pilot;
  if (X?.feed) X.feed.auto = false;
  let t = 1000;
  performance.now = () => t;
  const cam = new T.PerspectiveCamera(62, 16 / 9, 0.1, 2000), back = new T.PerspectiveCamera(30, 1, 0.1, 400);
  const texts = document.querySelectorAll('#top, #assist, #msgs, #info, #dash, #trip, #action'), out = { step: [], drawn: [], riders: 0 };
  globalThis.cityDraws = { n: 0, h: 0 }; // (the tiles' trees draw as their files arrive, in the load's order)
  for (let i = 0; i < steps; i++) {
    if (X && i % 600 === 0) { const [x, y] = X.traffic.focus(); await X.feed.sync(x, y); await new Promise((r) => setTimeout(r, 0)); }
    t += 1000 * H;
    if (i === nudge) A.tram.v += 1e-9;
    A.step(H);
    out.step.push(state(A));
    if (i % DRAWN) continue;
    C.poseCamera(cam, A.view, { model: A.model, s: A.ride.s, tram: A.tram, route: A.ride, profile: A.ride, dt: 0, t: 0 });
    cam.updateMatrixWorld(true);
    // (three frames of four with the mirror's camera, looking back)
    back.position.copy(cam.position); back.quaternion.copy(cam.quaternion); back.rotateY(Math.PI * 0.95); back.updateMatrixWorld(true);
    A.trams?.pose(0.5); X?.draw(cam);
    const pax = A.crowd ? A.crowd.sync(A.model, true) : undefined;
    A.people?.sync(cam, X?.view, A.crowd ?? X?.gameView, i % (4 * DRAWN) ? back : null, pax);
    A.hud.update(G, { ...G.opts, assist: true });
    const map = document.getElementById('minimap');
    out.drawn.push({
      trams: taken(() => { for (const [, n] of A.trams?.near ?? []) n.model.traverse((o) => { mix(o.visible ? 1 : 0); place(o); }); }),
      ours: taken(() => A.model.traverse((o) => { if (!o.name.startsWith('pass')) place(o); })),
      people: taken(() => A.people?.group.traverse((o) => { if (o.isMesh) instances(o); })),
      riders: taken(() => A.model.traverse((o) => { if (o.isInstancedMesh) out.riders += instances(o); })),
      poses: taken(() => { for (const r of A.people?.mint?.rigs ?? []) { const u = r.map.image.data; for (let k = 0; k < r.row * r.map.image.width * 4; k++) num(u[k]); } }),
      counts: taken(() => { const s = A.people?.stats ?? {}; vals(s, Object.keys(s).sort()); }),
      cars: taken(() => { for (const m of X?.view.group?.children ?? []) { mix(m.visible ? 1 : 0); place(m); } }),
      desk: taken(() => { for (const e of texts) str(e.outerHTML); }),
      map: taken(() => { words(map.getContext('2d').getImageData(0, 0, map.width, map.height).data); for (const l of A.hud.labels || []) { str(l.name); val(l.x0); val(l.y0); } }),
    });
  }
  return out;
}

// the cab's frame (src/cabframe.js), its canvas' pixels at each pose: three fields of view, the head turned each way, three
// pitches, the doors part open, with and without the mirror's hole; drawn twice, the second time at rest
export async function cab() {
  const T = await import('three'), { CabFrame, EYE } = await import('/src/cabframe.js');
  const box = document.createElement('div');
  box.style.cssText = 'position:fixed;inset:0;z-index:99999';
  box.innerHTML = '<div class="roof" style="position:absolute;top:0;left:0;right:0;height:60px"></div><canvas style="width:100%;height:100%"></canvas><div style="position:absolute;left:40px;top:90px;width:260px;height:150px"></div>';
  document.body.append(box);
  const [, cv, hole] = box.children, F = new CabFrame(cv), g = cv.getContext('2d'), FRONT = 7;
  const cam = new T.PerspectiveCamera(60, innerWidth / innerHeight, 0.1, 3000), car = new T.Object3D(), out = [];
  car.add(cam);
  let i = 0;
  for (const fov of [35, 62, 80]) for (let look = -2.2; look <= 2.2; look += 0.11) for (const pitch of [-0.35, 0, 0.2]) {
    cam.fov = fov; cam.updateProjectionMatrix();
    car.position.set(1000 + i * 0.7, 250, -300); car.rotation.set(0.01 * Math.sin(i), i * 0.37, 0.02);
    cam.position.set(EYE.x + 0.2 * Math.sin(look), EYE.h, FRONT - EYE.back); cam.rotation.set(pitch, Math.PI + look, 0, 'YXZ');
    for (let k = 0; k < 2; k++) F.draw(cam, car, FRONT, (i % 7) / 6, i % 5 ? null : hole);
    out.push(taken(() => words(g.getImageData(0, 0, cv.width, cv.height).data)));
    i++;
  }
  box.remove();
  return out;
}

// `most` tiles spread over the city: their buildings' meshes (src/tileObjects.js), [tile, hash]; and how many bytes the
// arrays kept between tiles come to after them, where the module says (buildingsKept)
export async function tiles(most) {
  const M = await import('/src/tileObjects.js'), P = M.TileObjects.prototype, tick = P.tick;
  let O = null;
  P.tick = function (...a) { O = this; return tick.apply(this, a); }; // (the page keeps its own to itself)
  for (let i = 0; i < 100 && !O; i++) await new Promise((ok) => setTimeout(ok, 100));
  P.tick = tick;
  if (!O) throw new Error('the page ticks no tile objects');
  const keys = [...O.at.keys()].sort(), out = [];
  let corners = 0, bytes = 0;
  for (let i = 0; i < keys.length; i += Math.max(1, Math.floor(keys.length / most))) {
    const f = await O._file(O.at.get(keys[i]));
    if (!f.layers.includes('buildings')) continue;
    const ms = O._buildings(f.layer('buildings'));
    out.push([keys[i], taken(() => {
      for (const m of ms) for (const k of Object.keys(m.geometry.attributes).sort()) {
        const a = m.geometry.attributes[k];
        str(k); words(a.array); bytes += a.array.byteLength;
        if (k === 'position') corners += a.count;
      }
      str(ms.landmarks.join());
    })]);
    for (const m of ms) m.geometry.dispose();
  }
  return { tiles: out, corners, bytes, kept: M.buildingsKept?.() ?? null };
}
