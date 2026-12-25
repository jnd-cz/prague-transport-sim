// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's trams as their own types on the city's page (#1520, `?line=city&gfx=tramtypes`), for
// tools/test_city_tram_types.py: a ride stepped with what each near tram did, the types dealt and drawn, places to
// take a type's picture at and the pictures.
import * as THREE from 'three';

const wait = async (f, n = 600) => { for (let i = 0; i < n && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
const frames = async (n) => { for (let i = 0; i < n; i++) await new Promise((ok) => requestAnimationFrame(ok)); };
export const ready = async () => !!(await wait(() => window.ride?.trams));

// `steps` of 0.05 s, every tram near written down each second: where it is, its speed, what holds it, its doors
export function drive(steps = 1800) {
  const A = window.ride, C = A.trams, log = [], ms = [];
  A.paused = true;
  for (let i = 0; i < steps; i += 20) {
    const t0 = performance.now();
    A.step(0.05, 20);
    ms.push((performance.now() - t0) / 20);
    log.push([...C.near].map(([v, n]) => `${v.line}/${v.run} ${n.place.s.toFixed(6)} ${n.v.toFixed(6)} ${n.why ?? ''} ${(n.doorU ?? 0).toFixed(3)} ${n.place.length}`).sort().join('; '));
  }
  ms.sort((a, b) => a - b);
  return { log, near: C.near.size, median: ms[ms.length >> 1], time: A.time };
}

// what is drawn of them: the day's types, the near ones each with its model and place, the overlay's text
export async function state() {
  const A = window.ride, C = A.trams, T = C.types;
  if (!T) return { types: null, modules: performance.getEntriesByType('resource').map((r) => r.name).filter((n) => /ram(Types|Shapes|TramTypes)|service\.json/.test(n)) };
  const h = window.headless;
  window.headless = false; // (each frame drawn: headless and paused, the page draws once a second)
  await frames(3);
  window.headless = h;
  const near = [...C.near].map(([v, n]) => ({ run: `${v.line}/${v.run}`, type: n.model.userData.tramType ?? null, dealt: T.of(v)?.type ?? null, why: T.of(v)?.why ?? null,
    at: C._at(n.R, n.place.s).slice(0, 2), node: [n.model.position.x, -n.model.position.z], row: n.model.userData.rec?.row ?? null, collector: n.collector ?? null }));
  return { types: T.stats(), built: T.built, near, text: T.text(A.view ? window.inspect.camera.position : { x: 0, z: 0 }), rows: T.rows.size, free: T.free.length };
}

// how a tram's place looks for a picture: the least radius of the track under it, by three points a bogie's distance apart
function radius(P, at, s) {
  let r = Infinity;
  for (let q = s - 6; q > s - 26; q -= 4) {
    const [a, b, c] = [q + 5, q, q - 5].map(at), A = Math.hypot(b[0] - a[0], b[1] - a[1]), B = Math.hypot(c[0] - b[0], c[1] - b[1]), D = Math.hypot(c[0] - a[0], c[1] - a[1]);
    const x = Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2;
    if (x > 1e-6) r = Math.min(r, (A * B * D) / (4 * x));
  }
  return r;
}
// Where a vehicle of `type` stands at a stop, runs through its tightest curve ('curve') or over points in a curve
// ('points') between 9:00 and 15:00: { run, t, r, from: a place for the ride to stand at, behind it on its way
// at a stop, else past the curve: standing before it our tram would hold it up }
export function pick(type, kind) {
  const C = window.ride.trams, F = C.fleet, g = F.g, T = C.types;
  const nodes = [...g.switches.keys()].map((k) => g.nodeAt(k)).map((n) => [g.nodeX[n], g.nodeY[n]]);
  let best = null;
  for (const v of F.vehicles) {
    if (T.of(v)?.type !== type || !F.plan(v)) continue;
    for (let t = 9 * 3600; t < 15 * 3600; t += kind === 'stop' ? 7 : 3) {
      const w = F.where(v, t);
      if (!w || w.move.kind !== 'trip' || w.s < 150 || w.s > w.R.length - 60) continue;
      if (kind === 'stop' ? !w.standing : w.standing) continue;
      const at = (q) => { const p = w.R.placeAt(q); return g.pointAlong(p.edge, 0, p.off); };
      const r = radius(w, at, w.s);
      if (kind === 'stop' && r < 400) continue;
      if (kind === 'points') { const m = at(w.s - 15); if (r > 60 || !nodes.some((n) => Math.hypot(n[0] - m[0], n[1] - m[1]) < 5)) continue; }
      if (!best || (kind !== 'stop' && r < best.r - 0.5)) best = { run: `${v.line}/${v.run}`, t, r, from: at(kind === 'stop' ? Math.max(5, w.s - 140) : Math.min(w.R.length - 5, w.s + 95)), xy: at(w.s - 15), s: w.s };
      if (kind === 'stop') return best;
    }
  }
  return best;
}

// The page's picture of the tram `run`, stepped until it is as asked: `kind` as pick's; `night`: the lights of the scene
// turned down and the windows lit, which the game itself has not. Each of `cams` [m ahead of the front, m to its right,
// m over the rail, m behind the front looked at]
export async function picture(run, kind, cams, { night = false, most = 4000 } = {}) {
  const A = window.ride, C = A.trams, T = C.types, I = window.inspect;
  A.paused = true;
  window.headless = false; // (its frames drawn now, the steps still the bench's: paused)
  const find = () => [...C.near].find(([v]) => `${v.line}/${v.run}` === run)?.[1];
  let n = null, r = Infinity;
  for (let i = 0; i < most; i += 5) {
    A.step(0.05, 5);
    n = find();
    if (!n) continue;
    if (kind === 'stop') { if ((n.doorU ?? 0) > 0.99) break; continue; }
    const x = radius(null, (q) => C._at(n.R, q), n.place.s);
    if (x > r + 0.05 && r < 45) break;
    r = Math.min(r, x);
  }
  if (!n) return { error: `${run} not near` };
  if (!I.active) I.toggle(true);
  I.paused = true; I._setMode('fly');
  const out = [], s = n.place.s, scene = A.mirror?.source ?? window.scene, kept = [];
  if (night) {
    T.night(1);
    scene.traverse((o) => { if (o.isLight) { kept.push([o, o.intensity]); o.intensity *= 0.07; } });
  }
  for (const [ahead, right, up, back] of cams) {
    const f = C._at(n.R, s), g = C._at(n.R, s - 3), l = Math.hypot(f[0] - g[0], f[1] - g[1]), hx = (f[0] - g[0]) / l, hy = (f[1] - g[1]) / l, m = C._at(n.R, s - back);
    const eye = new THREE.Vector3(f[0] + ahead * hx + right * hy, f[2] + up, -(f[1] + ahead * hy - right * hx)), to = new THREE.Vector3(m[0], m[2] + 1.6, -m[1]), d = to.sub(eye).normalize();
    I.camera.position.copy(eye);
    I.flyYaw = Math.atan2(-d.x, -d.z); I.flyPitch = Math.asin(d.y);
    await frames(150); // (the tiles and details of the new view come)
    const R = window.renderer, bg = scene.background, fog = scene.fog?.color?.clone();
    if (night) { scene.background = new THREE.Color(0x0b1020); scene.fog?.color?.set(0x0b1020); }
    R.setRenderTarget(null);
    R.render(scene, I.camera);
    out.push(R.domElement.toDataURL('image/jpeg', 0.88));
    if (night) { scene.background = bg; if (fog) scene.fog.color.copy(fog); }
  }
  for (const [o, x] of kept) o.intensity = x;
  T?.night(0);
  return { pictures: out, r: Number.isFinite(r) ? r : null, stats: T?.stats() ?? null, door: n.doorU ?? 0 };
}
