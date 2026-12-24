// SPDX-License-Identifier: AGPL-3.0-or-later
// Prague's Christmas trams among the timetable's (#1547). Since 2016 the operator hangs strings of lights on a few
// cars each Advent; here FLEET of the day's vehicles wear them, the same ones for everybody on the same day. Only
// drawn: nothing the simulation steps reads this. Loaded on a day of the season alone (src/season.js).
//
// A decision made for missing data, shown in the console at the start and by `game.trams.festive`: which runs carry the lights is not published in
// a form the build reads, so they are picked by the day. The strings' layout is ours too, until photographs say more.
import * as THREE from 'three';

export const FLEET = 3;        // trams of a day that wear the lights (the real fleet has had about ten vehicles of all kinds)
const STEP = 0.12;             // m between two bulbs
const BULB = 0.032;            // m, a bulb's radius
const OUT = 1.28;              // m from the car's centre line: just proud of the 2.5 m body
const EAVE = 2.6, BELT = 1.64; // m over the rail: under the gutter; the belt line under the windows
const SIDE = [-6.1, 6.05];     // the straight side, rear to front (src/t3simple.js SPLIT)
const NOSE = 0.98, ROUND = 2.8; // the end's depth past the side and how square its corners are (CORNER, BODY_FRONT)
// the doors of the right side (x < 0), rear to front (src/t3simple.js DOORS): no string hangs across a door
const DOORS = [[-6.04, -4.71], [-1.41, -0.10], [4.71, 6.03]];
const WARM = new THREE.Color(1.0, 0.84, 0.5), GOLD = new THREE.Color(1.0, 0.66, 0.2);

// a number from the day and a vehicle's place in the day's list, the same in every browser
function mix(a) {
  a = Math.imul(a ^ (a >>> 16), 0x21f0aaad);
  a = Math.imul(a ^ (a >>> 15), 0x735a2d97);
  return (a ^ (a >>> 15)) >>> 0;
}

// the day's vehicles that wear the lights: FLEET of them, picked by the date alone
export function pick(vehicles, date) {
  const day = Number(String(date).replace(/\D/g, '')) || 0, out = new Set();
  if (!vehicles.length) return out;
  for (let k = 0; out.size < Math.min(FLEET, vehicles.length) && k < FLEET * 8; k++) out.add(vehicles[mix(day * 31 + k) % vehicles.length]);
  return out;
}

// the bulbs' places on one car, in its own frame (x across, y up, z along, the front at +z): [x, y, z, ...]
export function bulbs() {
  const p = [];
  const run = (x, y, z0, z1) => { for (let z = z0; z <= z1 + 1e-6; z += STEP) p.push(x, y, z); };
  run(OUT, EAVE, ...SIDE);
  run(-OUT, EAVE, ...SIDE);
  run(OUT, BELT, ...SIDE);
  let z0 = SIDE[0];
  for (const [a, b] of DOORS) { if (a - 0.1 > z0) run(-OUT, BELT, z0, a - 0.1); z0 = b + 0.1; }
  if (SIDE[1] > z0) run(-OUT, BELT, z0, SIDE[1]);
  // round both ends at the belt line, where the body is fullest
  const n = Math.round((Math.PI * (OUT + NOSE) / 2) / STEP);
  for (const end of [1, -1]) {
    for (let i = 1; i < n; i++) {
      const a = (Math.PI * i) / n, c = Math.cos(a), s = Math.sin(a);
      p.push(OUT * Math.sign(c) * Math.abs(c) ** (2 / ROUND), BELT, end * (Math.abs(SIDE[end > 0 ? 1 : 0]) + NOSE * s ** (2 / ROUND)));
    }
  }
  return p;
}

// hang the lights on a timetable tram's model (src/t3simple.js makeT3: its cars in userData.cars): one draw a car
export function dress(model) {
  if (model.userData.festive) return;
  model.userData.festive = true;
  const at = bulbs(), count = at.length / 3, m = new THREE.Matrix4();
  for (const car of model.userData.cars ?? []) {
    const mesh = new THREE.InstancedMesh(new THREE.OctahedronGeometry(BULB, 0), new THREE.MeshBasicMaterial({ toneMapped: false }), count);
    for (let i = 0; i < count; i++) {
      mesh.setMatrixAt(i, m.makeTranslation(at[3 * i], at[3 * i + 1], at[3 * i + 2]));
      mesh.setColorAt(i, i % 7 === 3 ? GOLD : WARM);
    }
    mesh.name = 'christmas-lights';
    mesh.frustumCulled = false; // (the car's own culling decides: the strings lie on its body)
    car.add(mesh);
  }
}

// { has(vehicle), dress(model), runs: what the console and game.trams.festive say } for src/cityTrams.js CityTrams.wear
export function festive(vehicles, date) {
  const set = pick(vehicles, date);
  const runs = [...set].map((v) => `${v.line} ${v.digit ?? ''}${String(v.run).padStart(2, '0')}`);
  return { has: (v) => set.has(v), dress, runs, date };
}
