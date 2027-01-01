// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev bench (not part of the game): what tree crowns cover in the outside view (V) along a ride (#1665). In the ride's
// page (tools/outside_view.py drives it, the traffic and the timetable's trams off):
//   const { along } = await import('/tools/bench/outside_view.js'); await along({ every: 5, upTo: 400 })
// The autopilot drives; every `every` m of the way the page's own frame poses the camera, and the bench draws from it
// into a small target of its own, with the crowns in their own materials (so a crown the page leaves out, or a part of
// one, is not counted) and all else as depth alone over a colour no crown has. Counted in its pixels, each a share 0-1:
//   screen  the crowns in sight, of the whole picture
//   tram    our tram behind a crown, of the tram's own pixels
//   street  the street beside it behind a crown: a strip SIDE m to each side, from BEHIND m past the set's rear to
//           AHEAD m before the lead car's centre, of the strip's own pixels
//   inside  the camera stands in a crown (its ellipsoid)
import * as THREE from 'three';
import { CAR_PITCH, T3 } from '/src/tram.js';

const W = 480, H = 270, SIDE = 8, BEHIND = 5, AHEAD = 25;
const CROWNS = 5, TRAM = 6, STREET = 7;  // (layers no object of the game is on)
const NONE = 0xff00ff;
let kit = null;

const frame = () => new Promise((r) => requestAnimationFrame(r));
const mats = (o) => (Array.isArray(o.material) ? o.material : o.material ? [o.material] : []);
// the tiles' settled objects round the camera (the page's frames ask for them)
async function settled(most = 60000) {
  const t0 = performance.now();
  do { await frame(); if (performance.now() - t0 > most) throw new Error('outside_view: the tiles did not settle'); } while (!window.tileObjects.settled);
  for (let i = 0; i < 3; i++) await frame();
}

function crowns() {
  const out = [];
  for (const ms of window.tileObjects.held.values()) for (const m of ms) if (m.userData.trees) out.push(m);
  return out;
}

export function look() {
  const A = window.ride, R = window.renderer, camera = window.inspect.camera, model = A.model;
  let scene = window.tileObjects.group;
  while (scene.parent) scene = scene.parent;
  if (!kit) {
    const strip = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.DoubleSide, fog: false }));
    strip.layers.set(STREET);
    kit = { target: new THREE.WebGLRenderTarget(W, H), px: new Uint8Array(W * H * 4), strip };
  }
  const { target, px, strip } = kit, trees = crowns(), leaf = new Set(trees.flatMap(mats));
  const lead = model.userData.cars[0], cars = model.userData.cars.length;
  const back = T3.length / 2 + (cars - 1) * CAR_PITCH + BEHIND;
  strip.scale.set(2 * SIDE, 1, back + AHEAD);
  strip.rotation.y = lead.rotation.y;
  strip.position.copy(lead.position).add(new THREE.Vector3(Math.sin(lead.rotation.y), 0, Math.cos(lead.rotation.y)).multiplyScalar((AHEAD - back) / 2));
  strip.position.y += 0.1;
  scene.add(strip);
  for (const m of trees) m.layers.enable(CROWNS);
  model.traverse((o) => o.layers.enable(TRAM));
  // (all but the crowns: their depth alone)
  const quiet = new Map();
  scene.traverse((o) => { for (const m of mats(o)) if (!leaf.has(m) && m !== strip.material && !quiet.has(m)) quiet.set(m, m.colorWrite); });
  const was = { mask: camera.layers.mask, bg: scene.background, clear: R.getClearColor(new THREE.Color()), alpha: R.getClearAlpha(), rt: R.getRenderTarget(), auto: R.autoClear };
  scene.background = null;
  R.setClearColor(NONE, 1); R.autoClear = true;
  R.setRenderTarget(target);
  const draw = () => {
    R.render(scene, camera);
    R.readRenderTargetPixels(target, 0, 0, W, H, px);
    const on = new Uint8Array(W * H);
    for (let i = 0; i < on.length; i++) on[i] = px[4 * i] > 250 && px[4 * i + 1] < 5 && px[4 * i + 2] > 250 ? 0 : 1;
    return on;
  };
  const out = {};
  try {
    const masks = {};
    for (const [name, layer] of [['tram', TRAM], ['street', STREET]]) { camera.layers.set(layer); masks[name] = draw(); }
    for (const m of quiet.keys()) m.colorWrite = false;
    strip.material.colorWrite = false;
    for (const [name, layer] of [['tram', TRAM], ['street', STREET]]) {
      camera.layers.set(CROWNS); camera.layers.enable(layer);
      const c = draw(), own = masks[name];
      let n = 0, hid = 0;
      for (let i = 0; i < c.length; i++) if (own[i]) { n++; hid += c[i]; }
      out[name] = n ? hid / n : 0;
      out[`${name}Px`] = n / c.length;
    }
    scene.remove(strip);
    camera.layers.mask = was.mask;
    const all = draw();
    out.screen = all.reduce((a, v) => a + v, 0) / all.length;
  } finally {
    scene.remove(strip);
    for (const [m, w] of quiet) m.colorWrite = w;
    strip.material.colorWrite = true;
    for (const m of trees) m.layers.disable(CROWNS);
    model.traverse((o) => o.layers.disable(TRAM));
    camera.layers.mask = was.mask;
    scene.background = was.bg;
    R.setClearColor(was.clear, was.alpha); R.autoClear = was.auto;
    R.setRenderTarget(was.rt);
  }
  const c = camera.position;
  out.inside = trees.some((m) => m.userData.wx.dims.some(([x, y, z, b, t, r]) => ((c.x - x) ** 2 + (-c.z - y) ** 2) / (r * r) + ((c.y - z - (b + t) / 2) / ((t - b) / 2)) ** 2 < 1));
  return out;
}

// the ride made ready: the autopilot, the outside view, the season (`weather`, src/weather.js WEATHER_LOOK's keys)
// and driven to `from` m
export async function ready({ weather = 'dry', from = 0 } = {}) {
  const A = window.ride, { Autopilot } = await import('/src/autopilot.js');
  A.paused = true;
  A.pilot = new Autopilot();
  A.view.chase = true;
  document.body.classList.add('chase');
  window.world.userData.setWeather(weather);
  // (the camera behind the tram at once, not trailing: src/cameras.js)
  A.view.orbit.drag = 1e9;
  for (let i = 0; A.tram.s < from && !A.game.ended; i++) { A.step(1 / 30, 3); if (i % 60 === 0) await frame(); } // (a frame now and then: the tiles are asked for)
  await settled();
  return { stops: A.game.stops.map((s) => ({ id: s.id, name: s.name, at: s.target })), length: A.ride.length ?? A.ride.line?.rec.length ?? null, cars: A.model.userData.cars.length };
}

// up to `n` samples from where the ride stands, `every` m apart; `until`: places (m) where it stops for a picture first
export async function along({ every = 5, n = 20, until = [] } = {}) {
  const A = window.ride, out = [];
  let last = A.tram.s, end = false, at = null;
  while (out.length < n && !end) {
    const next = until.find((s) => s > last + 0.01) ?? Infinity, goal = Math.min(last + every, next);
    let steps = 0;
    while (A.tram.s < goal && !end) {
      A.step(1 / 30, 3);
      end = !!A.game.ended || !A.game.onRun || ++steps > 6000; // (10 minutes without a metre: over)
    }
    if (end) break;
    last = A.tram.s;
    await settled();
    out.push({ s: +last.toFixed(1), ...look() });
    if (goal === next) { at = next; break; }
  }
  return { rows: out, end, at };
}
