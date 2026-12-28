// SPDX-License-Identifier: AGPL-3.0-or-later
// The Christmas greasing car 5572 as drawn (#1554): Prague's track greasing car, a T3 with its rear half cut down to a
// deck, in its Christmas lights. Only drawn, and loaded on a day it is out alone (src/cityDrive.js greasingOf).
//
// Known (the maintainer's film of the lighting-up at Vozovna Střešovice on 28 November 2026 and their photographs of
// 2025 and 2026, seen, not copied): the T3's front, the cabin with its front door and three windows on the right and four
// on the left, its rear wall behind the third window's place; behind it a deck at the height of the window sills, closed
// at the rear by the T3's own round end; the pantograph over the cabin's front windows, a dark box behind it; three amber
// beacons on the front's brow and one on the rear wall, which flash; two red lamps on the rear wall's corners; a blue box
// with an orange M and MAZACÍ VŮZ (greasing car) over the windscreen; a wrap of a snowy town, dark numbers. Cold white strings over
// the roof's shoulder, round each window and the front door, down the front's corners and along the deck's wall; amber
// rows on the front panel; a lit star on each side behind the last window and two on the cabin's rear wall; on the deck a
// golden outline of Prague's towers over a bridge's arches, a cold white wave along each side of it and an angel with a
// trumpet at the rear.
// Reconstructed here: the metres (read off the frames against the T3's own, no drawing of the car is known), the towers'
// and the angel's outlines (our own, simpler) and the number of bulbs (about a third, as src/christmasTram.js). Left out:
// the well in the deck's rear, the run board. The
// wrap's picture is our own snowy Prague (src/greasingWrap.js), not the real one's.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { makeSimpleSet, outline } from './t3simple.js';
import { CONTACT_WIRE, RAIL_TOP } from './models.js';
import { rng } from './random.js';
import { loose, placesOn, bulbs } from './christmasTram.js';
import { wrap } from './greasingWrap.js';

const CUT = -1.65;               // m from the car's middle: the cabin's rear wall
const WALL = 1.70, DECK = 1.64;  // m over the rail: the deck's wall and its floor
const CLOSED = 0.1;             // m: the T3's openings that end behind this, this car has not (the middle and rear doors, the windows there)
const COLD = [0.84, 0.92, 1.0], AMBER = [1.0, 0.62, 0.2], GOLD = [1.0, 0.72, 0.28], WARM = [1.0, 0.93, 0.74];
const PAINT = '#eef0f2', ROOF = '#e2e4e7', FLOOR = '#6b6f73';
const WIN_R = [[0.13, 1.44], [1.63, 2.95], [3.14, 4.46]], WIN_L = [[4.65, 5.95], [3.15, 4.46], [1.63, 2.95], [0.13, 1.44]]; // (src/t3simple.js)
const DOOR = [4.71, 6.03], STAR = { z: -0.8, y: 2.12, r: 0.2 };

// The part of a geometry on the side of a plane where `f(x, y, z)` (linear) is 0 or more: its triangles, cut there, every
// attribute drawn along the cut
export function clipped(geo, f) {
  const g = geo.index ? geo.toNonIndexed() : geo, names = Object.keys(g.attributes), out = Object.fromEntries(names.map((n) => [n, []]));
  const P = g.attributes.position, d = [0, 0, 0];
  const put = (i, j = i, t = 0) => { for (const n of names) { const a = g.attributes[n], k = a.itemSize; for (let q = 0; q < k; q++) out[n].push(a.array[i * k + q] * (1 - t) + a.array[j * k + q] * t); } };
  for (let i = 0; i < P.count; i += 3) {
    let inside = 0;
    for (let k = 0; k < 3; k++) { d[k] = f(P.getX(i + k), P.getY(i + k), P.getZ(i + k)); if (d[k] >= 0) inside++; }
    if (!inside) continue;
    const ring = [];
    for (let k = 0; k < 3; k++) {
      const m = (k + 1) % 3;
      if (d[k] >= 0) ring.push([i + k, i + k, 0]);
      if (d[k] >= 0 !== d[m] >= 0) ring.push([i + k, i + m, d[k] / (d[k] - d[m])]);
    }
    for (let k = 1; k + 1 < ring.length; k++) { put(...ring[0]); put(...ring[k]); put(...ring[k + 1]); }
  }
  const r = new THREE.BufferGeometry();
  for (const n of names) r.setAttribute(n, new THREE.Float32BufferAttribute(out[n], g.attributes[n].itemSize));
  return r;
}

// triangles in one colour: `quads` [[a, b, c, d], ...], each a flat quad seen from outside against the clock
function quads(list, colour) {
  const pos = [], c = new THREE.Color(colour), col = [];
  for (const [a, b, p, q] of list) for (const v of [a, b, p, a, p, q]) { pos.push(...v); col.push(c.r, c.g, c.b); }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.computeVertexNormals();
  return g;
}
// a solid moved into place, in one colour (`c` a colour or [r, g, b] as shown)
function solid(geo, c, x, y, z, turn = null) {
  const g = (geo.index ? geo.toNonIndexed() : geo.clone());
  if (turn) g.applyQuaternion(turn);
  g.translate(x, y, z);
  g.deleteAttribute('uv');
  const k = Array.isArray(c) ? c : new THREE.Color(c).toArray(), col = [];
  for (let i = 0; i < g.attributes.position.count; i++) col.push(...k);
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  return g;
}
const UP = new THREE.Vector3(0, 1, 0);
// a rod from a to b, `w` m thick
function rod(a, b, w, c) {
  const A = new THREE.Vector3(...a), d = new THREE.Vector3(...b).sub(A), l = d.length();
  return solid(new THREE.BoxGeometry(w, l + w * 0.6, w), c, A.x + d.x / 2, A.y + d.y / 2, A.z + d.z / 2, new THREE.Quaternion().setFromUnitVectors(UP, d.normalize()));
}

// the outline points of the deck, from the cabin's rear wall on the right round the rear to it on the left (x, z), as the
// body has them at the height h
function round(h) {
  const p = outline(h).map((q) => [q.x, q.y]), n = p.findIndex(([x, z], i) => x > 0 && z < CUT && p[i - 1][1] >= CUT), half = p[0][0];
  const m = p.findIndex(([x, z], i) => i > n && x < 0 && z >= CUT);
  return [[-half, CUT], ...p.slice(n, m), [half, CUT]]; // (left, x > 0, round to the right)
}

// The body: the T3's to the cabin's rear wall whole, behind it to the deck's wall
const body = (geo) => mergeGeometries([clipped(geo, (x, y, z) => z - CUT), clipped(clipped(geo, (x, y, z) => CUT - z), (x, y) => WALL - y)]);

// What is fixed to it, in the T3's parts' one mesh: theirs up to the cut, the cabin's rear wall, the deck
function fixed(parts) {
  const keep = [clipped(parts, (x, y, z) => z - CUT), clipped(clipped(parts, (x, y, z) => CUT - z), (x, y) => WALL - y)];
  // the cabin's rear wall: its half width by the height, as the body's
  const rows = [];
  for (let h = DECK; h < 3.02; h += h < 2.6 ? 0.24 : 0.04) rows.push([Math.abs(outline(h)[0].x), h]);
  rows.push([Math.abs(outline(3.02)[0].x), 3.02]);
  const wall = rows.slice(1).map(([w, h], i) => { const [w0, h0] = rows[i]; return [[w0, h0, CUT], [-w0, h0, CUT], [-w, h, CUT], [w, h, CUT]]; });
  // the deck: the wall's top, 6 cm wide, down to the floor
  const o = round(WALL), i = o.map(([x, z]) => [x * 0.95, CUT + (z - CUT) * 0.988]), lip = [], floor = [];
  for (let k = 1; k < o.length; k++) {
    const [a, b, c, d] = [o[k - 1], o[k], i[k], i[k - 1]], at = (p, y) => [p[0], y, p[1]];
    lip.push([at(a, WALL), at(d, WALL), at(c, WALL), at(b, WALL)], [at(d, WALL), at(d, DECK), at(c, DECK), at(c, WALL)]);
    floor.push([[0, DECK, CUT], at(d, DECK), at(c, DECK), [0, DECK, CUT]]);
  }
  const G = [...keep, quads(wall, PAINT), quads(lip, PAINT), quads(floor, FLOOR)];
  G.push(solid(new THREE.BoxGeometry(1.5, 0.26, 0.8), '#2c2e30', 0, 3.2, -0.95), solid(new THREE.BoxGeometry(1.2, 0.05, 0.6), '#2c2e30', 0, 3.05, -0.95));
  for (const [x, y, z] of BEACONS) G.push(solid(new THREE.CylinderGeometry(0.055, 0.06, 0.04, 10), '#33363a', x, y - 0.06, z));
  return mergeGeometries(G.map((g) => { for (const n of Object.keys(g.attributes)) if (!['position', 'normal', 'color'].includes(n)) g.deleteAttribute(n); return g; }));
}
const BEACONS = [[-0.62, 3.08, 6.1], [0, 3.1, 6.1], [0.62, 3.08, 6.1], [0.25, 1.8, -6.72]];

// --- the lit figures, as (z, y over the deck's floor) polylines in the car's middle plane
const star = (r) => Array.from({ length: 11 }, (_, k) => { const a = Math.PI * (0.5 + k / 5), q = k % 2 ? r * 0.42 : r; return [q * Math.cos(a), q * Math.sin(a)]; });
// a tower's outline: from z0 to z1, its walls to h, its roof's point at top, a little wider at the eaves
const tower = (z0, z1, h, top) => [[z0, 0.55], [z0, h], [z0 + 0.03, h], [(z0 + z1) / 2, top], [z1 - 0.03, h], [z1, h], [z1, 0.55]];
export function skyline() {
  const out = [[[-2.0, 0.04], [-5.35, 0.04]], [[-2.0, 0.55], [-5.35, 0.55]], [[-2.0, 0.04], [-2.0, 0.55]], [[-5.35, 0.04], [-5.35, 0.55]]];
  for (let k = 0; k < 5; k++) { // the bridge's arches
    const zc = -2.33 - k * 0.67, r = 0.27;
    out.push(Array.from({ length: 9 }, (_, i) => { const a = Math.PI * i / 8; return [zc + r * Math.cos(a), 0.08 + 0.4 * Math.sin(a)]; }));
  }
  out.push([[-2.1, 0.55], [-2.1, 1.1], [-2.17, 1.2], [-2.3, 1.62], [-2.43, 1.2], [-2.5, 1.1], [-2.5, 0.55]], [[-2.1, 1.1], [-2.5, 1.1]]); // the tall church tower, by the cabin
  out.push([[-3.0, 0.55], [-3.0, 0.98], [-3.28, 1.26], [-3.56, 0.98], [-3.56, 0.55]], [[-3.0, 0.98], [-3.56, 0.98]]);                      // a gable
  out.push(tower(-3.64, -3.84, 1.02, 1.36), tower(-3.88, -4.08, 1.02, 1.36), [[-3.64, 0.86], [-4.08, 0.86]]);                          // twin towers
  out.push(tower(-4.28, -4.56, 0.9, 1.2));
  out.push(tower(-4.74, -4.93, 1.05, 1.44), tower(-4.99, -5.18, 1.05, 1.44), [[-4.74, 0.9], [-5.18, 0.9]]);
  return out;
}
const ANGEL = -5.95;
// the lit lines' bulbs: a place every STEP m along each, a little off it
const STEP = 0.07, FRAME = 0.8; // (the frame under them a little darker)
function along(line, c, r, lights) {
  for (let k = 1; k < line.length; k++) {
    const [a, b] = [line[k - 1], line[k]], n = Math.max(1, Math.round(Math.hypot(...a.map((v, i) => b[i] - v)) / STEP));
    for (let i = 0; i < n; i++) { const t = (i + r()) / n; lights.at.push(...a.map((v, j) => v + (b[j] - v) * t + (r() - 0.5) * 0.045)); lights.col.push(...c); }
  }
}
// the figures' frames, and into `lights` the bulbs on them
function figures(lights) {
  const r = rng(5572), G = [], at = (x, line, w, c) => { along(line.map(([z, y]) => [x, DECK + y, z]), c, r, lights); for (let k = 1; k < line.length; k++) G.push(rod([x, DECK + line[k - 1][1], line[k - 1][0]], [x, DECK + line[k][1], line[k][0]], w, c.map((v) => v * FRAME))); };
  for (const line of skyline()) at(0, line, 0.035, GOLD);
  // the wave on each side: two swinging lines between a foot rail and posts
  for (const x of [-0.72, 0.72]) {
    const wave = (h, a, f) => Array.from({ length: 25 }, (_, k) => [-2.15 - k * 0.133, h + a * Math.sin(k * 0.72 + f)]);
    at(x, wave(0.34, 0.09, 0), 0.028, COLD);
    at(x, wave(0.2, 0.07, 1.4), 0.022, COLD);
    at(x, [[-2.15, 0.04], [-5.35, 0.04]], 0.022, COLD);
    for (let k = 0; k < 5; k++) at(x, [[-2.15 - k * 0.8, 0.04], [-2.15 - k * 0.8, 0.42]], 0.022, COLD);
  }
  // the angel: a skirt, a head, two wings, a trumpet held up to the rear
  const cone = new THREE.ConeGeometry(0.2, 0.72, 10, 1, true);
  G.push(solid(cone, WARM, 0, DECK + 0.4, ANGEL), solid(new THREE.SphereGeometry(0.075, 8, 6), WARM, 0, DECK + 0.95, ANGEL));
  G.push(rod([0, DECK + 0.7, ANGEL], [0, DECK + 0.88, ANGEL], 0.11, WARM));
  for (let k = 0; k < 90; k++) { const t = 1 - Math.sqrt(r()), f = r() * 6.28, q = 0.205 * (1 - t); lights.at.push(q * Math.cos(f), DECK + 0.05 + 0.72 * t, ANGEL + q * Math.sin(f)); lights.col.push(...WARM); }
  for (const s of [-1, 1]) {
    const w = [[0.05, 0.82], [0.32, 1.02], [0.4, 0.8], [0.26, 0.62], [0.05, 0.7]];
    along(w.map(([x, y]) => [s * x, DECK + y, ANGEL + 0.06]), WARM, r, lights);
    for (let k = 1; k < w.length; k++) G.push(rod([s * w[k - 1][0], DECK + w[k - 1][1], ANGEL + 0.06], [s * w[k][0], DECK + w[k][1], ANGEL + 0.06], 0.03, WARM));
  }
  G.push(rod([0.04, DECK + 0.84, ANGEL], [0.02, DECK + 1.0, ANGEL - 0.2], 0.035, WARM), rod([0, DECK + 0.97, ANGEL - 0.08], [0, DECK + 1.2, ANGEL - 0.36], 0.03, WARM));
  // the stars: one on each side's blind panel, two on the cabin's rear wall
  const lit = (p) => { along(p, WARM, r, lights); for (let k = 1; k < p.length; k++) G.push(rod(p[k - 1], p[k], 0.026, WARM)); };
  for (const s of [-1, 1]) lit(star(STAR.r).map(([a, b]) => [s * 1.28, STAR.y + b, STAR.z + a]));
  for (const x of [-0.6, 0.55]) lit(star(0.17).map(([a, b]) => [x + a, 2.35 + b, CUT - 0.03]));
  // the red lamps on the rear wall's corners
  for (const x of [-0.8, 0.8]) G.push(solid(new THREE.BoxGeometry(0.2, 0.08, 0.1), '#e8261a', x, WALL + 0.05, -6.62));
  return mergeGeometries(G.map((g) => { g.deleteAttribute('normal'); return g; }));
}

// where the strings run: src/christmasTram.js `strings`' places, on this car
export function strings() {
  const out = [], run = (from, y, a, b, step, c, shift = 0) => { for (let q = a + shift; q <= b + 1e-6; q += step) out.push([from, y, q, c]); };
  [2.64, 2.71, 2.78, 2.85, 2.92, 2.98].forEach((y, k) => {
    const odd = (k % 2) * 0.075;
    for (const side of ['L', 'R']) run(side, y, CUT + 0.05, 6.9, 0.15, COLD, odd);
    for (const [a, b] of [[-1.0, -0.32], [0.32, 1.0]]) run('F', y, a, b, 0.15, COLD, odd); // (parted at the M's box)
  });
  const up = (from, z, y0, y1) => { for (let y = y0; y <= y1 + 1e-6; y += 0.1) out.push([from, y, z, COLD]); };
  for (const [side, list] of [['R', WIN_R], ['L', WIN_L]]) for (const [a, b] of list) {
    for (const y of [1.66, 2.56]) run(side, y, a - 0.04, b + 0.04, 0.1, COLD);
    for (const z of [a - 0.04, b + 0.04]) up(side, z, 1.76, 2.5);
  }
  for (const z of [DOOR[0] - 0.09, DOOR[1] + 0.09]) up('R', z, 0.6, 2.6);
  for (const side of ['L', 'R']) { up(side, CUT + 0.04, 1.76, 2.6); run(side, WALL - 0.03, -6.7, CUT, 0.1, COLD); }
  run('B', WALL - 0.03, -1.0, 1.0, 0.1, COLD);
  for (const x of [-0.97, 0.97]) { up('F', x, 0.95, 2.5); up('B', x, 0.75, 1.6); }
  run('F', 0.82, -1.0, 1.0, 0.1, COLD);
  for (const [y, s] of [[1.58, 0], [1.52, 0.05], [1.26, 0]]) run('F', y, -0.9, 0.9, 0.1, AMBER, s);
  return out;
}

// the box over the windscreen: MAZACÍ VŮZ, greasing car
function sign() {
  const cv = document.createElement('canvas');
  cv.width = 256; cv.height = 160;
  const g = cv.getContext('2d');
  g.fillStyle = '#1d4f91'; g.fillRect(0, 0, 256, 160);
  g.fillStyle = '#f39a1e'; g.textAlign = 'center';
  g.font = 'bold 112px Arial, sans-serif'; g.fillText('M', 128, 98);
  g.font = 'bold 34px Arial, sans-serif'; g.fillText('MAZACÍ VŮZ', 128, 142);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  return new THREE.MeshBasicMaterial({ map: t });
}

let SHAPES = null; // (made once: the car's own geometries and its strings' places)
const FLASH = 1100; // ms a beacon's turn

export function makeGreasingCar() {
  const root = new THREE.Group(), mats = { rbMat: sign() };
  makeSimpleSet(root, 1, null, mats, CONTACT_WIRE - RAIL_TOP, { variant: 'T3', fleet: ['5572'], numbers: { colour: '#22252b' },
    paint: { body: PAINT, band: PAINT, roof: ROOF, bumper: '#d9dcdf', wrap, closed: CLOSED, louvre: -2.98 } });
  Object.assign(root.userData, { kind: 'simple', line: 'M', run: '401', dest: null, works: 5572 });
  const car = root.userData.cars[0], part = (name) => car.children.find((o) => o.name === name);
  if (!SHAPES) {
    const lights = { at: [], col: [] };
    SHAPES = { body: body(part('body').geometry), parts: fixed(part('parts').geometry), figures: figures(lights),
      beacons: mergeGeometries(BEACONS.map(([x, y, z]) => solid(new THREE.CylinderGeometry(0.045, 0.055, 0.12, 10), '#ffffff', x, y, z))) };
    for (const g of Object.values(SHAPES)) g.userData.shared = true;
    SHAPES.figureLights = lights;
  }
  part('body').geometry = SHAPES.body;
  part('parts').geometry = SHAPES.parts;
  for (const o of car.children.filter((x) => x.name === 'plate' && x.material !== mats.rbMat)) car.remove(o);
  if (!SHAPES.lights) { const s = placesOn(car, loose(strings(), 5572)), f = SHAPES.figureLights; SHAPES.lights = { at: [...s.at, ...f.at], col: [...s.col, ...f.col] }; }
  bulbs(car, SHAPES.lights);
  const add = (g, m, name) => { const o = new THREE.Mesh(g, m); o.name = name; car.add(o); return o; };
  add(SHAPES.figures, new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false }), 'christmas-figures');
  // (the beacons turn by the page's clock: looks alone, nothing reads them)
  const amber = add(SHAPES.beacons, new THREE.MeshBasicMaterial({ toneMapped: false }), 'beacons');
  amber.onBeforeRender = () => { const on = (performance.now() % FLASH) / FLASH < 0.35; amber.material.color.setRGB(on ? 1 : 0.5, on ? 0.6 : 0.2, on ? 0.08 : 0.02); };
  amber.onBeforeRender();
  return root;
}
