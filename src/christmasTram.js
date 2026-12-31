// SPDX-License-Identifier: AGPL-3.0-or-later
// Prague's Christmas trams among the timetable's (#1547). Since 2016 the operator hangs strings of lights on a few
// cars each Advent. Two of the 2026/27 season's are T3s, and those two run here: the single car 8083 (white, all cold
// white bulbs, line 23) and the pair 8308 + 8309 (cream and gold, warm white, mostly line 9). Only drawn: nothing the
// simulation steps reads this. Loaded on a day of the season alone (src/season.js).
//
// How the strings hang is read from the maintainer's film of the lighting-up of 28 November 2026 and photographs of
// December 2026: a deep band of bulbs over the whole roof shoulder, round both ends and parted at the destination box;
// a loop round every side window; a double column beside each door; the windscreen's and the rear window's sill and
// uprights; rows under the windscreen (a net on the pair); on the pair a strip along the skirt too. Two whites only,
// steady. The real cars carry some 4 000 bulbs each; here about a third, on the same lines, hung loosely (`loose`): the
// band is a mat of bulbs with no rows to be seen in it. Each bulb has a soft glow round it, faint by day and full as the
// scene's own light goes down (the maintainer, 25 December 2026: no precise pattern, no sharp points of light).
//
// Decisions made for missing data, said in the console at the start and held in `game.trams.festive`:
// - the run: where the operator's list names the day's (LISTED below, 23 December 2026 to 6 January 2027), that run of the day's
//   timetable, with every vehicle of it (a run cut at a depot break is two, one after the other). On the other days
//   8083's is the operator's standing run (line 23: run 2 on working days, 13 on Saturdays and Sundays, so on the holidays too) and the pair's,
//   which changes daily on that list, a two-car run of line 9 picked by the date. Where the day's timetable has no
//   such run, a run of the line picked by the date. A timetable's run numbers are the feed's order (docs/knowledge.md,
//   PID timetable): the operator's only where the feed was released on the day's own type;
// - the paint under the lights (a white and a cream wrap) is not drawn: the cars keep the fleet's red and cream.
import * as THREE from 'three';
import { rng } from './random.js';

const BULB = 0.024;                    // m, a bulb's radius
const PROUD = 0.025;                   // m a bulb sits off the body
const LOOSE = { band: [0.075, 0.036], front: [0.06, 0.03], string: [0.034, 0.016] }; // m at most a bulb hangs off its place: in the roof's band, across the front panel, on a string
// the glow (`halo`): round each bulb and, one in WIDE.every, a wide weak one for what they light together; how strong by day
// and in the dark, and the sky light (src/weather.js SKY's hemi) between which it comes up
const HALO = { size: 0.26, power: 0.42 }, WIDE = { every: 3, size: 0.9, power: 0.03 }, DAY = 0.16, DARK = [0.4, 1.0];
const BAND = [2.64, 2.71, 2.78, 2.85, 2.92, 2.98]; // m over the rail: the rows of the roof band (the shoulder, 2.6 to 3.0)
const SILL = 1.66, HEAD = 2.56;        // a window loop's lower and upper run
const WIN_R = [[-4.48, -3.16], [-2.98, -1.66], [0.13, 1.44], [1.63, 2.95], [3.14, 4.46]]; // (src/t3simple.js, x < 0)
const WIN_L = [[4.65, 5.95], [3.15, 4.46], [1.63, 2.95], [0.13, 1.44], [-1.37, -0.05], [-2.87, -1.56], [-4.38, -3.08], [-5.87, -4.57]];
const DOORS = [[-6.04, -4.71], [-1.41, -0.10], [4.71, 6.03]]; // (the right side's)
const COLD = [0.84, 0.92, 1.0], WARM = [1.0, 0.95, 0.84], GOLD = [1.0, 0.78, 0.36];
export const STYLES = {
  // 8083: every string cold white; level rows under the windscreen
  single: { band: COLD, frame: COLD, front: [1.40, 1.18, 0.96], net: false, skirt: null },
  // 8308 + 8309: a golden band, whiter frames, a net over the front panel, a strip along the skirt
  pair: { band: GOLD, frame: WARM, front: [1.53, 1.40, 1.27, 1.14, 1.01, 0.88], net: true, skirt: GOLD },
};

// a number from the day, the same in every browser
function mix(a) {
  a = Math.imul(a ^ (a >>> 16), 0x21f0aaad);
  a = Math.imul(a ^ (a >>> 15), 0x735a2d97);
  return (a ^ (a >>> 15)) >>> 0;
}

// The operator's list of the decorated vehicles' runs (https://www.dpp.cz/vanoce, "Jízdní řády", read 2026-12-24
// and 2026-12-31: a rolling list of about a week, each entry with its run sheet; the trams' 41 sheets of the first
// reading are kept in raw/reference/dpp/vanoce-2026/ and were read in full). The timetable's day -> [8083's, the pair's], each
// 'line/run'; null where the page has 8083's standing entry alone. 24 December 2026 ran a Saturday's timetable, 25 to
// 27 December a Sunday's. 1 January 2027 has a Sunday's too. The season's days before
// 23 December are not on the page.
export const LISTED = {
  20261223: ['23/2', '9/11'], 20261224: ['23/7', '9/4'], 20261225: ['23/10', '9/4'], 20261226: ['23/10', '9/4'],
  20261227: ['23/10', '9/4'], 20261228: [null, '9/26'], 20261229: [null, '21/5'], 20261230: [null, '9/14'],
  20261231: [null, '21/3'], 20270101: [null, '9/4'], 20270102: [null, '9/4'], 20270103: [null, '9/4'], 20270104: [null, '15/13'],
  20270105: [null, '9/7'], 20270106: [null, '9/11'],
};
const LIST = "the operator's list of the day", STANDING = "the operator's standing run", DATE = 'picked by the date';

// The day's decorated trams: [{ vehicle, style: 'single' | 'pair', why }]. `vehicles`: the day's ({ line, run, cars }).
function choose(vehicles, date) {
  const d = String(date).replace(/\D/g, ''), day = Number(d) || 0, out = [], taken = new Set();
  // (the holidays run a Sunday's timetable: src/greasingCar.js sheetOf has the same three)
  const weekend = [0, 6].includes(new Date(Date.UTC(+d.slice(0, 4), +d.slice(4, 6) - 1, +d.slice(6, 8))).getUTCDay()) || /(1225|1226|0101)$/.test(d);
  const of = (line) => vehicles.filter((v) => String(v.line) === line);
  const by = (list, salt) => (list.length ? [list[mix(day * 31 + salt) % list.length]] : []);
  // a run's vehicles ('line/run'): one, or one after the other where the run is cut at a depot break (src/cityRuns.js)
  const run = (key) => {
    if (!key) return [];
    const [line, n] = key.split('/');
    return of(line).filter((v) => Number(v.run) === Number(n));
  };
  const put = (list, style, why) => {
    for (const v of list) { taken.add(v); out.push({ vehicle: v, style, why }); }
    return list.length;
  };
  const [one, two] = LISTED[d] ?? [];
  put(run(one), 'single', LIST) || put(run(`23/${weekend ? 13 : 2}`), 'single', STANDING) || put(by(of('23'), 1), 'single', DATE)
    || put(by(vehicles.filter((v) => (v.cars ?? 1) === 1), 1), 'single', DATE);
  const pairs = (list) => list.filter((v) => (v.cars ?? 1) === 2 && !taken.has(v));
  put(pairs(run(two)), 'pair', LIST) || put(by(pairs(of('9')), 2), 'pair', DATE) || put(by(pairs(vehicles), 2), 'pair', DATE);
  return out;
}

// The day's decorated trams: Map(vehicle -> 'single' | 'pair').
export function pick(vehicles, date) {
  return new Map(choose(vehicles, date).map((c) => [c.vehicle, c.style]));
}

// where the strings run, before they are laid on the body: [from, y, a, b, colour] with `from` the side a look comes
// from ('L': x > 0, 'R': x < 0, 'F': the front, 'B': the rear), y its height, and (a, b) its place along z (from a side)
// or across x (from an end)
export function strings(style) {
  const S = STYLES[style], out = [];
  const run = (from, y, a0, a1, step, col, shift = 0) => { for (let a = a0 + shift; a <= a1 + 1e-6; a += step) out.push([from, y, a, col]); };
  BAND.forEach((y, k) => {
    for (const side of ['L', 'R']) run(side, y, -6.9, 6.9, 0.15, S.band, (k % 2) * 0.075);
    run('B', y, -1.0, 1.0, 0.15, S.band, (k % 2) * 0.075);
    for (const [a, b] of [[-1.0, -0.5], [0.5, 1.0]]) run('F', y, a, b, 0.15, S.band, (k % 2) * 0.075); // (parted at the destination box)
  });
  const loop = (side, [a, b]) => {
    run(side, SILL, a - 0.04, b + 0.04, 0.1, S.frame);
    run(side, HEAD, a - 0.04, b + 0.04, 0.1, S.frame);
    for (const z of [a - 0.04, b + 0.04]) for (let y = SILL + 0.1; y < HEAD - 0.05; y += 0.1) out.push([side, y, z, S.frame]);
  };
  WIN_R.forEach((w) => loop('R', w));
  WIN_L.forEach((w) => loop('L', w));
  for (const [a, b] of DOORS) for (const z of [a - 0.05, a - 0.13, b + 0.05, b + 0.13]) for (let y = SILL; y <= 2.6; y += 0.1) out.push(['R', y, z, S.frame]);
  for (const end of ['F', 'B']) {
    run(end, 1.62, -1.05, 1.05, 0.1, S.frame);
    for (const x of [-0.98, 0.98]) for (let y = 1.72; y <= 2.5; y += 0.1) out.push([end, y, x, S.frame]);
  }
  S.front.forEach((y, k) => run('F', y, -1.0, 1.0, 0.13, S.band, S.net ? (k % 2) * 0.065 : 0));
  if (S.net) run('F', 0.8, -1.05, 1.05, 0.1, S.band);
  if (S.skirt) for (const side of ['L', 'R']) run(side, 0.4, -6.8, 6.8, 0.1, S.skirt);
  return out;
}

// The strings as hands hang them: each place moved a little along and across its string, the same on every load
export function loose(looks, seed) {
  const r = rng(seed), off = (m) => (r() * 2 - 1) * m;
  return looks.map(([from, y, a, c]) => { const [u, v] = y > 2.6 ? LOOSE.band : from === 'F' && y > 0.9 && y < 1.6 && Math.abs(a) < 0.96 ? LOOSE.front : LOOSE.string; return [from, y + off(v), a + off(u), c]; });
}

const laid = new Map(); // style -> { at: Float32Array (x, y, z in a car's frame), col: Float32Array }: every T3 body is alike

// Lay strings on a car's body: `looks` as `strings` gives them, a look from the side or the end at each place, the bulb
// where it meets the body: { at (x, y, z each, in the car's frame), col }
export function placesOn(car, looks) {
  const meshes = [];
  car.updateMatrixWorld(true);
  car.traverse((o) => { if (o.isMesh && o.visible && !o.isInstancedMesh && o.name !== 'plate' && o.name !== 'display') meshes.push(o); });
  const inv = car.matrixWorld.clone().invert(), ray = new THREE.Raycaster(), o = new THREE.Vector3(), d = new THREE.Vector3();
  const at = [], col = [];
  for (const [from, y, a, c] of looks) {
    if (from === 'L' || from === 'R') { o.set(from === 'L' ? 3 : -3, y, a); d.set(from === 'L' ? -1 : 1, 0, 0); }
    else { o.set(a, y, from === 'F' ? 9 : -9); d.set(0, 0, from === 'F' ? -1 : 1); }
    ray.set(o.clone().applyMatrix4(car.matrixWorld), d.clone().transformDirection(car.matrixWorld));
    ray.far = 4;
    const hit = ray.intersectObjects(meshes, false)[0];
    if (!hit) continue;
    const p = hit.point.applyMatrix4(inv).addScaledVector(d, -PROUD);
    // (a look through a wheel arch or past a corner meets something inside the body: no bulb hangs there. One at the
    // mirrors meets their arms; nor on what is hidden, as the headlights' beams are: both found by #1554's pictures)
    if ((from === 'L' || from === 'R') ? Math.abs(p.x) < 0.8 || Math.abs(p.x) > 1.36 : Math.abs(p.z) < 5.6) continue;
    at.push(p.x, p.y, p.z);
    col.push(...c);
  }
  return { at: new Float32Array(at), col: new Float32Array(col) };
}
function lay(car, style) {
  if (!laid.has(style)) laid.set(style, placesOn(car, loose(strings(style), style.length)));
  return laid.get(style);
}

// the bulbs at `placesOn`'s places on a car, no two quite alike, and their glow: two draws
export function bulbs(car, { at, col }) {
  const m = new THREE.Matrix4(), c = new THREE.Color(), count = at.length / 3, r = rng(count);
  const p = new THREE.Vector3(), q = new THREE.Quaternion(), e = new THREE.Euler(), k = new THREE.Vector3();
  const mesh = new THREE.InstancedMesh(new THREE.TetrahedronGeometry(BULB, 0), new THREE.MeshBasicMaterial({ toneMapped: false }), count);
  for (let i = 0; i < count; i++) {
    q.setFromEuler(e.set(r() * 6.28, r() * 6.28, 0));
    mesh.setMatrixAt(i, m.compose(p.fromArray(at, 3 * i), q, k.setScalar(0.7 + 0.6 * r())));
    mesh.setColorAt(i, c.fromArray(col, 3 * i).multiplyScalar(0.72 + 0.28 * r()));
  }
  mesh.name = 'christmas-lights';
  mesh.frustumCulled = false; // (the strings lie on the car's body and are seen with it)
  car.add(mesh, halo(at, col));
}

// The bulbs' glow: soft discs added over the picture, no light on what stands near. Each lies a little nearer to the eye
// than its bulb, so that the body it hangs on does not cut it in half; one smaller than two pixels fades instead of
// staying two pixels wide (a tram far away would else outshine a near one)
function halo(at, col) {
  const pos = [], c = [], wide = [], n = at.length / 3;
  const put = (i, h) => { pos.push(at[3 * i], at[3 * i + 1], at[3 * i + 2]); c.push(...[0, 1, 2].map((j) => col[3 * i + j] ** 1.6 * h.power)); wide.push(h.size); }; // (deeper in colour than the bulb itself)
  for (let i = 0; i < n; i++) put(i, HALO);
  for (let i = 0; i < n; i += WIDE.every) put(i, WIDE);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
  g.setAttribute('wide', new THREE.Float32BufferAttribute(wide, 1));
  const m = new THREE.PointsMaterial({ size: 1, vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false, toneMapped: false });
  m.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace('uniform float size;', 'uniform float size;\nattribute float wide;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nmvPosition.xyz *= 1.0 - min(0.5, 0.35 * wide / length(mvPosition.xyz));\ngl_Position = projectionMatrix * mvPosition;')
      .replace('gl_PointSize = size;', 'gl_PointSize = size * wide;')
      .replace('#include <logdepthbuf_vertex>', 'vColor.rgb *= min(1.0, gl_PointSize * gl_PointSize / 4.0);\ngl_PointSize = max(2.0, gl_PointSize);\n#include <logdepthbuf_vertex>');
    s.fragmentShader = s.fragmentShader.replace('#include <map_particle_fragment>', 'float off = min(1.0, 2.0 * length(gl_PointCoord - 0.5));\ndiffuseColor.a *= (1.0 - off) * (1.0 - off);');
  };
  m.customProgramCacheKey = () => 'christmas-glow';
  const points = new THREE.Points(g, m);
  points.name = 'christmas-glow';
  points.onBeforeRender = (renderer, scene) => { m.opacity = glowIn(scene); };
  return points;
}
// how strong the glow is in a scene: by its sky light, the weather's or the night's
export function glowIn(scene) {
  const sky = scene.children.find((o) => o.isHemisphereLight)?.intensity ?? DARK[1];
  return DAY + (1 - DAY) * Math.max(0, Math.min(1, (DARK[1] - sky) / (DARK[1] - DARK[0])));
}

// hang the lights on a timetable tram's model (src/t3simple.js makeT3: its cars in userData.cars): two draws a car
export function dress(model, style = 'single') {
  if (model.userData.festive) return;
  model.userData.festive = style;
  for (const car of model.userData.cars ?? []) bulbs(car, lay(car, style));
}

// { has(vehicle), dress(model), runs: what the console and game.trams.festive say } for src/cityTrams.js CityTrams.wear
export function festive(vehicles, date) {
  const chosen = choose(vehicles, date), map = new Map(chosen.map((c) => [c.vehicle, c.style]));
  const runs = [...new Set(chosen.map((c) => `${c.style} on ${c.vehicle.line}/${c.vehicle.run} (${c.why})`))];
  return { has: (v) => map.has(v), dress: (model) => dress(model, map.get(model.userData.vehicle) ?? 'single'), runs, date };
}
