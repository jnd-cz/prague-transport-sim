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
// steady. The real cars carry some 4 000 bulbs each; here about a third, on the same lines.
//
// Decisions made for missing data, said in the console at the start and held in `game.trams.festive`:
// - the run: 8083's is the operator's rule of December 2026 (line 23: run 2 on working days, 13 at weekends) where the
//   day's timetable has it, else a run of line 23 picked by the date; the pair's changes daily on a list the operator
//   publishes a week ahead (dpp.cz/vanoce, read 2026-12-24), so a two-car run of line 9 is picked by the date;
// - the paint under the lights (a white and a cream wrap) is not drawn: the cars keep the fleet's red and cream.
import * as THREE from 'three';

const BULB = 0.028;                    // m, a bulb's radius
const PROUD = 0.025;                   // m a bulb sits off the body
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

// The day's decorated trams: Map(vehicle -> 'single' | 'pair'). `vehicles`: the day's ({ line, run, cars }).
export function pick(vehicles, date) {
  const d = String(date).replace(/\D/g, ''), day = Number(d) || 0, out = new Map();
  const weekend = [0, 6].includes(new Date(Date.UTC(+d.slice(0, 4), +d.slice(4, 6) - 1, +d.slice(6, 8))).getUTCDay());
  const of = (line) => vehicles.filter((v) => String(v.line) === line);
  const by = (list, salt) => (list.length ? list[mix(day * 31 + salt) % list.length] : null);
  const l23 = of('23'), single = l23.find((v) => Number(v.run) === (weekend ? 13 : 2)) ?? by(l23, 1) ?? by(vehicles.filter((v) => (v.cars ?? 1) === 1), 1);
  if (single) out.set(single, 'single');
  const two = (list) => list.filter((v) => (v.cars ?? 1) === 2 && !out.has(v));
  const pair = by(two(of('9')), 2) ?? by(two(vehicles), 2);
  if (pair) out.set(pair, 'pair');
  return out;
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

const laid = new Map(); // style -> { at: Float32Array (x, y, z in a car's frame), col: Float32Array }: every T3 body is alike

// lay the strings on a car's body: a look from the side or the end at each place, the bulb where it meets the body
function lay(car, style) {
  if (laid.has(style)) return laid.get(style);
  const meshes = [];
  car.updateMatrixWorld(true);
  car.traverse((o) => { if (o.isMesh && !o.isInstancedMesh && o.name !== 'plate' && o.name !== 'display') meshes.push(o); });
  const inv = car.matrixWorld.clone().invert(), ray = new THREE.Raycaster(), o = new THREE.Vector3(), d = new THREE.Vector3();
  const at = [], col = [];
  for (const [from, y, a, c] of strings(style)) {
    if (from === 'L' || from === 'R') { o.set(from === 'L' ? 3 : -3, y, a); d.set(from === 'L' ? -1 : 1, 0, 0); }
    else { o.set(a, y, from === 'F' ? 9 : -9); d.set(0, 0, from === 'F' ? -1 : 1); }
    ray.set(o.clone().applyMatrix4(car.matrixWorld), d.clone().transformDirection(car.matrixWorld));
    ray.far = 4;
    const hit = ray.intersectObjects(meshes, false)[0];
    if (!hit) continue;
    const p = hit.point.applyMatrix4(inv).addScaledVector(d, -PROUD);
    // (a look through a wheel arch or past a corner meets something inside the body: no bulb hangs there)
    if ((from === 'L' || from === 'R') ? Math.abs(p.x) < 0.8 : Math.abs(p.z) < 5.6) continue;
    at.push(p.x, p.y, p.z);
    col.push(...c);
  }
  const got = { at: new Float32Array(at), col: new Float32Array(col) };
  laid.set(style, got);
  return got;
}

// hang the lights on a timetable tram's model (src/t3simple.js makeT3: its cars in userData.cars): one draw a car
export function dress(model, style = 'single') {
  if (model.userData.festive) return;
  model.userData.festive = style;
  const m = new THREE.Matrix4(), c = new THREE.Color();
  for (const car of model.userData.cars ?? []) {
    const { at, col } = lay(car, style), count = at.length / 3;
    const mesh = new THREE.InstancedMesh(new THREE.TetrahedronGeometry(BULB, 0), new THREE.MeshBasicMaterial({ toneMapped: false }), count);
    for (let i = 0; i < count; i++) {
      mesh.setMatrixAt(i, m.makeTranslation(at[3 * i], at[3 * i + 1], at[3 * i + 2]));
      mesh.setColorAt(i, c.setRGB(col[3 * i], col[3 * i + 1], col[3 * i + 2]));
    }
    mesh.name = 'christmas-lights';
    mesh.frustumCulled = false; // (the strings lie on the car's body and are seen with it)
    car.add(mesh);
  }
}

// { has(vehicle), dress(model), runs: what the console and game.trams.festive say } for src/cityTrams.js CityTrams.wear
export function festive(vehicles, date) {
  const map = pick(vehicles, date);
  const runs = [...map].map(([v, style]) => `${style} on ${v.line}/${v.run}`);
  return { has: (v) => map.has(v), dress: (model) => dress(model, map.get(model.userData.vehicle) ?? 'single'), runs, date };
}
