// SPDX-License-Identifier: AGPL-3.0-or-later
// The furniture of Prague's tram stops, each thing built in code (#889): the stop post, the shelters, the railings, benches,
// bins, bicycle stands, bollards, clocks and the departures board, from the dimensions in docs/research/stop-furniture.md.
// Drawn only with ?gfx=stops (src/tileObjects.js) and in tools/stop_models.py; without either this module is not fetched.
//
// A thing is one geometry at two levels, near and far, drawn as instances (StopKit): y 0 the paving, its length on x, its
// front +z. All of them share one opaque material with a colour a vertex. A shelter's and a railing's glass is a second
// geometry in one shared glass material, near only and never writing depth: past SWITCH m the roof is opaque and the
// panes are their two rows of dots, so nothing far away is sorted. The stop's name, letter and lines are text, set from
// one sheet of glyphs for the whole city into quads (Lettering), a small mesh a stop, drawn within SWITCH m.
//
// After dark (#1557) the strips under a shelter's ribs, its name, its poster case, a post's sign and a clock's faces are lit
// from inside with the street lamps, as on the maintainer's night photos; a departures board's writing is lit by day too. The
// rest takes the street's light, and the strips throw theirs on the platform (roofLights).
//
// Where each thing stands, which way it turns and what it says come from the build's records, never from here.
import * as THREE from 'three';
import { ShineSolid, shining } from './shine.js';
import { makeIprBench } from './benches.js';
import { HEIGHT, LAYOUTS, STANDARD_DEPTH, skyGlass } from './shelters.js';
import { yaw } from './features.js';
import { placesOf } from './furniture.js';
import { shelterOf } from './platforms.js';

// m; each with its source in docs/research/stop-furniture.md, which tools/test_stop_models.py reads against the geometry.
// A pair of heights is from and to over the paving
export const DIM = {
  postHeight: 3.45, postWidth: 0.56, postRail: 0.035, postDepth: 0.14,
  sign: [2.87, 3.45], signDepth: 0.20, signFace: 0.50, // the tram's sign: its box, the blue square on it
  nameCase: [2.22, 2.85], noticeCase: [1.83, 2.18], timetable: [1.15, 1.75], warning: [0.89, 1.13],
  postBin: [0.19, 0.80], postFoot: [0.62, 0.28],
  islandHead: 0.24, islandFrame: 2.30, // the head's middle out from the turned frame, towards the track; the frame's top
  shelterRise: 0.09,         // the roof's front edge over its back edge
  shelterPost: 0.125,        // the round column's width
  shelterRibs: [6, 12],      // the spaces between ribs, from the first column to the last, of the 4 m and the 7 m one
  fascia: [1.87, 2.31], shelterName: 0.1875, // (the name's em, as src/shelters.js letters it: capitals 0.134, larger than the real 0.07 to be read in the game)
  glass: [0.23, 2.245], glassDots: [0.90, 1.50], dotPitch: 0.15, seat: 0.485, seatLength: 1.80,
  oldShelter: [2.75, 1.45, 2.35], // the older one: length, depth, the eaves' height
  railHeight: 1.10, railTube: 0.0483, railInfill: 0.0337, railBay: 2.0, railGlass: [0.19, 0.99],
  bin: [0.675, 0.375, 1.015],     // width, depth, height with the hood
  concreteBench: [1.80, 0.60, 0.80], // length, depth, height
  cycleStand: [0.59, 0.99], cycleTube: 0.050,
  bollard: [0.10, 1.10],
  board: [1.40, 0.70, 2.55],      // the departures board: width, height, its lower edge
  clockFace: 0.60, clockAt: 4.0, clockPole: 4.4,
  machine: [0.50, 0.40, 1.65],
};

const RED = 0xc8141c, WHITE = 0xf4f4f0, PAPER = 0xe9e7df, INK = 0x1c1c1c, BLUE = 0x1d57a5, YELLOW = 0xf2c81d;
const BLACK = 0x2f3234, NOTICE = 0x6a4c93, ORANGE = 0xe0862c, PALE = 0xdfe3cc, WOOD = 0x8f5636, CONCRETE = 0xa7a49b, STEEL = 0x8d949b;
const LAMP = 0x959aa6; // a strip's cover, its lamp off: a neutral dark grey seen from below, in the ground's brown light
const ROOF_FAR = 0x343b3d, DOTS_FAR = 0x6d7578, GREY_BLUE = 0x4a5258, RAIL_RED = 0xc22a26, RAIL_WHITE = 0xe9e9e4, MACHINE = 0xf0b81f;

// how a face shines (src/shine.js): white, whatever its colour; in its own colour; in it, warmer; a letter by day too
const TUBE = 255, PANEL = 170, WARM = 85, ALWAYS = 85;
// the light under a shelter's roof: its colour, and each lamp's of about 2 m of roof, against a street lamp's 1.25
const ROOF_LIGHT = { colour: 0xfff7ee, power: 0.6 };

export const SWITCH = 60; // m from the camera: the near level, the glass and the text inside, the far level outside

// ---- helpers on src/solids.js

const Q90 = new THREE.Matrix4().makeRotationY(-Math.PI / 2); // +z to -x: what faced the tram faces the track
function append(s, other, m = null) {
  const v = new THREE.Vector3(), i0 = s.pos.length / 3;
  for (let i = 0; i < other.pos.length; i += 3) {
    v.fromArray(other.pos, i); if (m) v.applyMatrix4(m);
    s.pos.push(v.x, v.y, v.z);
    v.fromArray(other.nor, i); if (m) v.transformDirection(m);
    s.nor.push(v.x, v.y, v.z);
  }
  for (const c of other.col) s.col.push(c);
  for (const l of other.lit) s.lit.push(l);
  for (const i of other.idx) s.idx.push(i + i0);
  return s;
}
// three's own geometry, indexed or not, in the colour set
function absorb(s, g) {
  const i0 = s.pos.length / 3, p = g.attributes.position, n = g.attributes.normal;
  for (let i = 0; i < p.count; i++) { s.pos.push(p.getX(i), p.getY(i), p.getZ(i)); s.nor.push(n.getX(i), n.getY(i), n.getZ(i)); s.col.push(...s.rgb); s.lit.push(s.shines); }
  for (let i = 0; i < (g.index?.count ?? p.count); i++) s.idx.push(i0 + (g.index ? g.index.getX(i) : i));
  return s;
}
// a convex outline of [z, y] corners, along its foot towards +z first, then up and back, drawn out from x0 to x1
function plate(s, outline, x0, x1) {
  s.fan(outline.map(([z, y]) => [x0, y, z])).fan(outline.slice().reverse().map(([z, y]) => [x1, y, z]));
  outline.forEach(([z, y], i) => {
    const [z2, y2] = outline[(i + 1) % outline.length];
    s.quad([x0, y, z], [x1, y, z], [x1, y2, z2], [x0, y2, z2]);
  });
  return s;
}
// an upright face towards +z: x0..x1, y0..y1 at z
const face = (s, x0, x1, y0, y1, z) => s.quad([x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]);
// a box between two heights
const upright = (s, x, [y0, y1], z, w, d, skip = '') => s.box([x, (y0 + y1) / 2, z], [w, y1 - y0, d], skip);

// ---- the stop post, facing the tram that comes (+z); its track is on its left as the tram runs, towards -x

const LAYER = 0.003; // m between a case and what is on it

// the tram on the sign: a side view, black, `w` wide about [x, y], on z
function pictogram(s, x, y, w, z) {
  const k = w / 100, X = (v) => x + v * k, Y = (v) => y + v * k;
  s.paint(INK).fan([[X(-50), Y(-9), z], [X(50), Y(-9), z], [X(47), Y(10), z], [X(41), Y(15), z], [X(-41), Y(15), z], [X(-47), Y(10), z]]);
  for (const v of [-31, -19, 19, 31]) s.disc([X(v), Y(-10), z], [0, 0, 1], 5 * k, 6);
  s.quad([X(-13), Y(15), z], [X(-10), Y(15), z], [X(1), Y(27), z], [X(-2), Y(27), z]).quad([X(10), Y(15), z], [X(13), Y(15), z], [X(2), Y(27), z], [X(-1), Y(27), z]);
  face(s, X(-14), X(14), Y(27), Y(30), z);
  s.paint(WHITE);
  for (const v of [-42, -28, -14, 0, 14, 28]) face(s, X(v + 1.5), X(v + 12.5), Y(0), Y(9), z + 0.002);
}

// the sign and the name's case, about x 0
function head(far) {
  const s = new ShineSolid(), W = DIM.postWidth, z = DIM.signDepth / 2, zc = DIM.postDepth / 2, half = DIM.signFace / 2, y = (DIM.sign[0] + DIM.sign[1]) / 2, [n0, n1] = DIM.nameCase;
  upright(s.paint(RED), 0, DIM.sign, 0, W, DIM.signDepth);
  upright(s, 0, DIM.nameCase, 0, W, DIM.postDepth);
  face(s.paint(WHITE), -0.255, 0.255, n0 + 0.02, n1 - 0.02, zc + LAYER);
  const squares = far ? [[BLUE, 1], [WHITE, 0.78]] : [[WHITE, 1], [BLUE, 0.95], [WHITE, 0.76]];
  s.shine(PANEL, () => squares.forEach(([c, r], i) => face(s.paint(c), -half * r, half * r, y - half * r, y + half * r, z + (i + 1) * LAYER)));
  if (far) return face(s.paint(INK), -0.15, 0.15, y - 0.03, y + 0.04, z + 3 * LAYER);
  s.shine(PANEL, () => pictogram(s, 0, y - 0.02, 0.32, z + 4 * LAYER));
  return face(s.paint(0xb9b9b4), -0.24, 0.24, 2.545, 2.549, zc + 2 * LAYER);
}

// [x, y, yellow] of the timetable's six sheets, about the post's middle; what they lie on
const SHEETS = [[-0.155, 1.60], [0, 1.60], [0.155, 1.60], [-0.155, 1.30], [0, 1.30, true], [0.155, 1.30]];
const CASE_Z = DIM.postDepth / 2 - 0.01;

// the frame with what hangs in it below the head, up to `top`; facing +z. `bare`: no cases
function frame(top, far, bare = false) {
  const s = new ShineSolid().paint(RED), W = DIM.postWidth, r = DIM.postRail, D = DIM.postDepth, inner = W - 2 * r;
  if (far) {
    for (const k of [-1, 1]) upright(s, k * (W - r) / 2, [0, top], 0, r, D, 'y-');
    upright(s, 0, bare ? [1.76, 1.82] : [0.89, top], 0, inner, 2 * CASE_Z, 'x+x-');
    if (bare) return s;
    face(s.paint(NOTICE), -0.22, 0.22, ...DIM.noticeCase, CASE_Z + LAYER);
    face(s.paint(PAPER), -0.23, 0.23, DIM.timetable[0] + 0.03, DIM.timetable[1] - 0.03, CASE_Z + LAYER);
    return upright(s.paint(BLACK), 0, DIM.postBin, 0, 0.40, 0.24);
  }
  for (const k of [-1, 1]) for (const f of [-1, 1]) upright(s, k * (W - r) / 2, [0.02, top], f * (D - r) / 2, r, r, 'y-');
  s.box([0, 0.01, 0], [DIM.postFoot[0], 0.02, DIM.postFoot[1]], 'y-');
  for (const y of bare ? [0.35, 1.2, 1.79, top - 0.03] : [0.15, 0.86, 1.79]) s.box([0, y, 0], [inner, 0.05, D - 0.03]);
  if (bare) return s;
  for (const at of [DIM.noticeCase, DIM.timetable, DIM.warning]) upright(s, 0, at, 0, inner, 2 * CASE_Z);
  face(s.paint(NOTICE), -0.225, 0.02, DIM.noticeCase[0] + 0.02, DIM.noticeCase[1] - 0.02, CASE_Z + LAYER);
  face(s.paint(ORANGE), 0.03, 0.225, DIM.noticeCase[0] + 0.02, DIM.noticeCase[1] - 0.02, CASE_Z + LAYER);
  // (a sheet's columns as a grey block: the line's number over it is text)
  for (const [x, y, own] of SHEETS) {
    face(s.paint(own ? YELLOW : PAPER), x - 0.073, x + 0.073, y - 0.135, y + 0.135, CASE_Z + LAYER);
    face(s.paint(0xb4b1a8), x - 0.060, x + 0.060, y - 0.115, y + 0.055, CASE_Z + 2 * LAYER);
  }
  const mid = (DIM.warning[0] + DIM.warning[1]) / 2, w = CASE_Z + LAYER;
  face(s.paint(YELLOW), -0.055, 0.055, mid - 0.07, mid + 0.07, w);
  s.paint(INK).tri([-0.035, mid - 0.03, w + LAYER], [0.035, mid - 0.03, w + LAYER], [0, mid + 0.04, w + LAYER]);
  // the black bin, wider at its open top
  const [b0, b1] = DIM.postBin, P = (x, k, up, i = 0) => [x * ((up ? 0.205 : 0.17) - i), up ? b1 : b0, k * ((up ? 0.13 : 0.09) - i)];
  const round = [[-1, 1], [1, 1], [1, -1], [-1, -1]], t = 0.012, y = b1 - 0.05, bx = 0.205 - t, bz = 0.13 - t;
  s.paint(BLACK);
  round.forEach(([x, k], i) => {
    const [x2, k2] = round[(i + 1) % 4], low = (p) => [p[0], y, p[2]];
    s.quad(P(x, k, 0), P(x2, k2, 0), P(x2, k2, 1), P(x, k, 1)).quad(P(x, k, 1), P(x2, k2, 1), P(x2, k2, 1, t), P(x, k, 1, t));
    s.quad(low(P(x2, k2, 1, t)), low(P(x, k, 1, t)), P(x, k, 1, t), P(x2, k2, 1, t));
  });
  s.quad(P(-1, -1, 0), P(1, -1, 0), P(1, 1, 0), P(-1, 1, 0));
  return s.paint(0x14171a).quad([-bx, y, bz], [bx, y, bz], [bx, y, -bz], [-bx, y, -bz]);
}

function post(kind, far) {
  const s = new ShineSolid();
  if (kind !== 'island') return append(append(s, frame(DIM.nameCase[0] + 0.01, far, kind === 'exit')), head(far));
  // on an island the frame stands in the railing's line, its cases to the platform, and carries the head out over it
  const f = frame(DIM.islandFrame, far);
  if (!far) plate(f.paint(RED), [[CASE_Z, 1.95], [0.42, 2.20], [0.42, 2.225], [CASE_Z, 2.225]], -0.015, 0.015);
  return append(append(s, f, Q90), head(far), new THREE.Matrix4().makeTranslation(-DIM.islandHead, 0, 0));
}

// ---- the shelters: IPR's kinds (src/shelters.js LAYOUTS), the back wall towards -z

const outlineOf = (kind) => { const L = LAYOUTS[kind], front = (L.depth ?? STANDARD_DEPTH) / 2; return { L, front, wall: -front, back: -front + 0.14 }; };
const ribsOf = (L) => { const x0 = L.supports[0], n = DIM.shelterRibs[L.length > 5 ? 1 : 0]; return Array.from({ length: n - 1 }, (_, i) => x0 + (i + 1) * (L.supports.at(-1) - x0) / n); };
const roofAt = (f, z) => HEIGHT - DIM.shelterRise * (f.front - z) / (f.front - f.wall);

function shelter(kind, far) {
  const s = new ShineSolid().paint(BLACK), f = outlineOf(kind), { L, back, front, wall } = f, xs = L.supports, x0 = xs[0], x1 = xs.at(-1), half = L.length / 2, r = DIM.shelterPost / 2;
  const [g0, g1] = DIM.glass, [f0, f1] = DIM.fascia;
  for (const x of xs) {
    if (far) upright(s, x, [0, 2.3], back, 0.12, 0.12, 'y-y+');
    else s.tube([x, 0, back], [x, 2.20, back], r, r, 8);
  }
  // (the strip of light under a rib, on its underside `under`)
  const strips = (under) => s.paint(LAMP).shine(TUBE, () => { for (const x of ribsOf(L)) s.quad([x - 0.015, under(z0), z0], [x + 0.015, under(z0), z0], [x + 0.015, under(z1), z1], [x - 0.015, under(z1), z1]); }).paint(BLACK);
  const z0 = back + 0.12, z1 = front - 0.07;
  if (far) {
    plate(s.paint(ROOF_FAR), [[wall, roofAt(f, wall) - 0.08], [front, HEIGHT - 0.045], [front, HEIGHT], [wall, roofAt(f, wall)]], -half, half);
    strips((z) => roofAt(f, wall) - 0.08 + (z - wall) / (front - wall) * (HEIGHT - 0.045 - roofAt(f, wall) + 0.08) - 2 * LAYER);
  } else {
    // ribs under the glass, thinner to the front; the ends a broad shell over the columns
    const rib = (x, w, d) => plate(s, [[wall + 0.02, roofAt(f, wall) - d], [back + 0.35, roofAt(f, back + 0.35) - d], [front - 0.01, HEIGHT - 0.035], [front - 0.01, HEIGHT - 0.004], [wall + 0.02, roofAt(f, wall) - 0.004]], x - w / 2, x + w / 2);
    const shell = half - x1 + r, d = 0.075;
    for (const k of [-1, 1]) rib(k * (half - shell / 2), shell, 0.10);
    for (const x of ribsOf(L)) rib(x, 0.05, d);
    strips((z) => roofAt(f, z) - d + Math.max(0, z - back - 0.35) / (front - 0.01 - back - 0.35) * 0.04 - 3 * LAYER);
    s.box([0, HEIGHT - 0.022, front - 0.005], [L.length, 0.044, 0.03]).box([0, roofAt(f, wall) - 0.05, wall + 0.01], [L.length, 0.10, 0.02]);
    // the flare: each column's top forward into the roof
    for (const x of xs) plate(s, [[back - r, 2.10], [back + r, 2.10], [back + 0.40, 2.31], [back - r, 2.34]], x - r, x + r);
  }
  for (const [a, b] of L.passage ? L.bays : [[0, xs.length - 1]]) upright(s, (xs[a] + xs[b]) / 2, [f0, f1], back, xs[b] - xs[a] - 2 * r, 0.09, 'x+x-');
  for (const [a, b] of L.bays) {
    const p = xs[a] + r, q = xs[b] - r, w = q - p, n = Math.round(w / 1.06);
    s.box([(p + q) / 2, g0, back], [w, 0.07, 0.08], 'x+x-');
    if (far) dotsFar(s, p, q, back, false);
    else for (let i = 1; i < n; i++) {
      const x = p + w * i / n;
      upright(s, x, [g0 + 0.03, f0], back + 0.012, 0.012, 0.014, 'y+y-');
      // (the button that holds two panes together)
      for (const k of [-1, 1]) s.paint(STEEL).disc([x, DIM.glassDots[0], back + 0.012 + k * 0.012], [0, 0, k], 0.04, 8).paint(BLACK);
    }
    if (L.bench !== false) seat(s, q - 1.05, back, far);
  }
  for (const x of L.side ? [x0, x1] : []) {
    if (L.citylight && x < 0) { advert(s, x, back, far); continue; }
    const p = back + r, q = back + L.side;
    for (const y of [g0, g1]) s.box([x, y, (p + q) / 2], [0.055, 0.06, q - p], 'z-');
    if (far) dotsFar(s, p, q, x, true); else upright(s, x, [g0 + 0.03, g1 - 0.03], q - 0.012, 0.022, 0.022, 'y+y-');
  }
  return s;
}
// a pane far away: its two rows of dots, seen from both sides; from a to b along x on z `at`, or along z on x (`turned`)
function dotsFar(s, a, b, at, turned) {
  const P = (v, y) => (turned ? [at, y, v] : [v, y, at]), h = 0.012;
  s.paint(DOTS_FAR);
  for (const y of DIM.glassDots) for (const [p, q] of [[a, b], [b, a]]) s.quad(P(p, y - h), P(q, y - h), P(q, y + h), P(p, y + h));
  s.paint(BLACK);
}
function seat(s, x, back, far) {
  const n = far ? 1 : 5, d = 0.36, z0 = back + 0.09, z1 = z0 + d - 0.04;
  s.paint(WOOD);
  for (let i = 0; i < n; i++) s.box([x, DIM.seat - 0.016, z0 + d * (i + 0.5) / n], [DIM.seatLength, 0.032, d / n - (far ? 0 : 0.008)]);
  s.paint(BLACK);
  if (!far) for (const k of [-0.55, 0.55]) plate(s, [[back + 0.03, 0.25], [z1, 0.42], [z1, 0.453], [z1 - 0.06, 0.453], [back + 0.03, 0.31]], x + k - 0.022, x + k + 0.022);
}
// the lit case for posters at a shelter's end, both faces blank: a real poster is somebody's work
function advert(s, x, back, far) {
  const [g0, g1] = DIM.glass, z = back + 1.35 / 2, w = 0.59, y0 = 0.42, y1 = 2.12, e = 0.068;
  s.box([x, (g0 + g1) / 2, z], [0.13, g1 - g0 + 0.06, 1.35]).paint(0xd6dad7);
  s.shine(PANEL, () => s.quad([x + e, y0, z + w], [x + e, y0, z - w], [x + e, y1, z - w], [x + e, y1, z + w])
    .quad([x - e, y0, z - w], [x - e, y0, z + w], [x - e, y1, z + w], [x - e, y1, z - w])).paint(BLACK);
  if (!far) for (const k of [-0.5, 0.5]) s.box([x, 0.1, z + k], [0.09, 0.2, 0.09], 'y+y-');
}

// the older shelter: a square steel frame, a barrel roof in two steps, a slab under it
function oldShelter(far) {
  const s = new ShineSolid(), [w, d, h] = DIM.oldShelter, x = w / 2 - 0.05, z = d / 2 - 0.05, t = 0.08, n = far ? 3 : 6, deep = d / 2 + 0.08;
  s.paint(CONCRETE).box([0, 0.05, 0], [w + 0.2, 0.10, d + 0.2], 'y-').paint(GREY_BLUE);
  for (const [px, pz] of [[-x, -z], [x, -z], [-x, z], [x, z]]) upright(s, px, [0.1, h], pz, t, t, 'y-');
  for (const y of far ? [h] : [0.22, 1.2, h]) {
    s.box([0, y, -z], [2 * x - t, 0.05, 0.05], 'x+x-');
    for (const k of [-1, 1]) s.box([k * x, y, 0], [0.05, 0.05, 2 * z - t], 'z+z-');
  }
  s.box([0, h, z], [2 * x - t, 0.08, 0.06], 'x+x-');
  // the vaults: two, the right one higher, each a sheet seen from both sides
  for (const [x0, x1, lift] of [[-w / 2 - 0.08, 0, 0.02], [0, w / 2 + 0.08, 0.14]]) {
    const at = (i) => { const a = Math.PI * i / n; return [Math.cos(a) * deep, h + lift + Math.sin(a) * 0.34]; };
    s.paint(0xa9a68f);
    for (let i = 0; i < n; i++) {
      const [z0, y0] = at(i), [z1, y1] = at(i + 1);
      s.quad([x0, y0, z0], [x1, y0, z0], [x1, y1, z1], [x0, y1, z1]).quad([x1, y0, z0], [x0, y0, z0], [x0, y1, z1], [x1, y1, z1]);
    }
    s.paint(GREY_BLUE);
    for (const k of [-1, 1]) s.box([(x0 + x1) / 2, h + lift, k * deep], [x1 - x0, 0.06, 0.05]);
  }
  s.paint(PAPER).box([-0.55, 1.65, -z + 0.035], [0.80, 0.74, 0.02]);
  if (far) return s;
  s.paint(WOOD).box([0.35, 0.47, -z + 0.22], [1.5, 0.04, 0.30]).paint(GREY_BLUE);
  for (const k of [-0.2, 0.9]) upright(s, k, [0.1, 0.45], -z + 0.22, 0.05, 0.05, 'y+y-');
  return s;
}

// ---- the railings: a bay of 2 m or 1 m along x, both sides alike

function rail(kind, short, far) {
  const s = new ShineSolid(), L = short ? 1 : DIM.railBay, R = DIM.railTube / 2, r = DIM.railInfill / 2, y = DIM.railHeight - R, x = L / 2 - R, n = far ? 3 : 8, m = far ? 3 : 6;
  const run = (h, rad, sides, a = -L / 2, b = L / 2) => s.tube([a, h, 0], [b, h, 0], rad, rad, sides, 3);
  if (kind === 'red-white') {
    // (painted a metre red, a metre white; a post in the middle of a bay)
    const parts = short ? 1 : 2;
    for (const [h, rad] of [[y, R], [0.72, r], [0.36, r]]) for (let i = 0; i < parts; i++) { s.paint(i ? RAIL_WHITE : RAIL_RED); run(h, rad, m, -L / 2 + L * i / parts, -L / 2 + L * (i + 1) / parts); }
    return s.paint(RAIL_WHITE).tube([0, 0, 0], [0, y, 0], R, R, m);
  }
  s.paint(BLACK);
  run(y, R, n);
  if (kind === 'black') {
    s.tube([0, 0, 0], [0, y, 0], R, R, m);
    for (const h of [0.72, 0.36]) run(h, r, m);
    if (!far) for (const [h, rad] of [[y, R], [0.72, r], [0.36, r]]) s.tube([-0.045, h, 0], [0.045, h, 0], rad + 0.006, rad + 0.006, 6, 3);
    return s;
  }
  for (const k of [-x, x]) s.tube([k, 0, 0], [k, y, 0], R, R, m);
  if (kind === 'bars') {
    const k = far ? 4 : Math.round(L / 0.125);
    s.box([0, 0.14, 0], [2 * x, 0.03, 0.03], 'x+x-');
    for (let i = 1; i < k; i++) upright(s, -L / 2 + L * i / k, [0.155, y], 0, far ? 0.03 : 0.014, 0.014, 'y+y-');
    return s;
  }
  // glass between two tubes, held by three clips on each; far away none
  const [g0, g1] = DIM.railGlass;
  run(g0 - 0.06, R, n, -x, x);
  if (!far) for (const k of short ? [-0.25, 0.25] : [-0.68, 0, 0.68]) for (const [a, b] of [[g0 - 0.05, g0 + 0.02], [g1 - 0.02, y]]) upright(s, k, [a, b], 0, 0.045, 0.03, a < 0.5 ? 'y-' : 'y+');
  return s;
}

// ---- the small things

// the city's litter bin: an oval body of expanded metal, a sloped hood on two arms
function bin(far) {
  const s = new ShineSolid(), [w, d, h] = DIM.bin, n = far ? 6 : 16, top = 0.80, e = (v) => Math.sign(v) * Math.abs(v) ** 0.6;
  const at = (i, k, y) => { const a = 2 * Math.PI * (i % n) / n; return [e(Math.cos(a)) * w / 2 * k, y, e(Math.sin(a)) * d / 2 * k]; };
  const wall = (k0, y0, k1, y1) => { for (let i = 0; i < n; i++) s.quad(at(i + 1, k0, y0), at(i, k0, y0), at(i, k1, y1), at(i + 1, k1, y1)); };
  s.paint(BLACK);
  if (far) wall(1, 0, 1, top);
  else {
    wall(0.90, 0, 0.90, 0.10); wall(0.90, 0.10, 1, 0.1001); wall(1, 0.10, 1, 0.14);
    s.paint(0x45494c); wall(1, 0.14, 1, 0.74);
    s.paint(BLACK); wall(1, 0.74, 1, top); wall(1, top, 0.88, top + 0.0001);
  }
  s.paint(0x17191b).fan(Array.from({ length: n }, (_, i) => at(n - i, far ? 1 : 0.88, top)));
  // the hood, higher at the back
  plate(s.paint(BLACK), [[-d / 2, h - 0.015], [d / 2, 0.915], [d / 2, 0.93], [-d / 2, h]], -w / 2 * 0.94, w / 2 * 0.94);
  // (a collar closes the back half between them)
  if (!far) for (let i = n / 2; i < n; i++) { const a = at(i, 0.88, top), b = at(i + 1, 0.88, top), c = at(i + 1, 0.88, 0.96), e2 = at(i, 0.88, 0.96); s.quad(b, a, e2, c).quad(a, b, c, e2); }
  return s;
}

function concreteBench(far) {
  const s = new ShineSolid().paint(CONCRETE), [L, d, h] = DIM.concreteBench, z0 = -d / 2, t = 0.05;
  for (const x of [-L / 2 + 0.22, L / 2 - 0.22]) {
    plate(s, [[z0 + 0.06, 0], [d / 2 - 0.05, 0], [d / 2, 0.40], [z0 + 0.12, 0.38]], x - t, x + t);
    plate(s, [[z0 + 0.06, 0.36], [z0 + 0.18, 0.38], [z0 + 0.06, h], [z0, h]], x - t, x + t);
  }
  s.paint(WOOD);
  if (far) return s.box([0, 0.42, 0.06], [L, 0.04, 0.40]).box([0, 0.66, z0 + 0.13], [L, 0.22, 0.04]);
  for (let i = 0; i < 4; i++) s.box([0, 0.42, d / 2 - 0.07 - i * 0.105], [L, 0.04, 0.09]);
  for (let i = 0; i < 2; i++) s.box([0, 0.58 + i * 0.14, z0 + 0.155 - i * 0.045], [L, 0.10, 0.035]);
  return s;
}

function iprBench(variant, far) {
  const s = new ShineSolid(), flat = variant === 'backless';
  if (far) {
    // (its outline alone: two ends, the seat, the back leaning on the ends' tops)
    s.paint(BLACK);
    for (const k of [-0.815, 0.815]) {
      for (const z of [-0.23, 0.22]) upright(s, k, [0, flat ? 0.41 : 0.38], z, 0.05, 0.05, 'y-');
      if (!flat) plate(s, [[-0.24, 0.38], [-0.18, 0.40], [-0.27, 0.86], [-0.33, 0.85]], k - 0.025, k + 0.025);
    }
    s.paint(WOOD).box([0, flat ? 0.425 : 0.395, flat ? 0 : 0.08], [1.8, 0.04, flat ? 0.5 : 0.46]);
    return flat ? s : plate(s, [[-0.21, 0.46], [-0.17, 0.47], [-0.26, 0.86], [-0.30, 0.85]], -0.9, 0.9);
  }
  const [metal, wood] = makeIprBench(variant, 'middle').children;
  absorb(s.paint(BLACK), metal.geometry); absorb(s.paint(WOOD), wood.geometry);
  metal.geometry.dispose(); wood.geometry.dispose();
  return s;
}

// a loop to lock a bicycle to, along x
function cycleStand(far) {
  const [w, h] = DIM.cycleStand, r = DIM.cycleTube / 2, x = w / 2 - r, y = h - r, c = 0.09, k = 0.3 * c;
  const line = far ? [[-x, 0], [-x, y], [x, y], [x, 0]] : [[-x, 0], [-x, y - c], [-x + k, y - k], [-x + c, y], [x - c, y], [x - k, y - k], [x, y - c], [x, 0]];
  return new ShineSolid().paint(BLACK).pipe(line, r, far ? 3 : 6);
}
function bollard(far) {
  const s = new ShineSolid().paint(BLACK), [w, h] = DIM.bollard;
  s.box([0, h / 2, 0], [w, h, 0.06], 'y-');
  return far ? s : s.paint(RAIL_WHITE).box([0, h - 0.16, 0], [w + 0.002, 0.05, 0.062], 'y+y-');
}

// the departures board, its own post at its right end; what it says is Lettering's
function board(far) {
  const s = new ShineSolid().paint(BLACK), [w, h, y0] = DIM.board, x = w / 2 - 0.08, a = x - 0.07, b = 0.1 - w / 2;
  upright(s, 0, [y0, y0 + h], 0, w, 0.14);
  upright(s, x, [0, y0], 0, 0.14, 0.14, 'y+y-');
  face(s.paint(0x0b0d10), -w / 2 + 0.05, w / 2 - 0.05, y0 + 0.05, y0 + h - 0.05, 0.07 + LAYER);
  if (far) return face(s.paint(PALE), -w / 2 + 0.12, w / 2 - 0.3, y0 + 0.25, y0 + 0.29, 0.07 + 2 * LAYER);
  // (a wedge under it, from its free end to the post)
  s.paint(BLACK).fan([[a, y0 - 0.12, 0.05], [a, y0, 0.05], [b, y0, 0.05]]).fan([[a, y0, -0.05], [a, y0 - 0.12, -0.05], [b, y0, -0.05]]);
  s.quad([b, y0, -0.05], [a, y0 - 0.12, -0.05], [a, y0 - 0.12, 0.05], [b, y0, 0.05]);
  for (const k of [x - 0.09, x - 0.02]) s.tube([k, y0 + h, 0], [k, y0 + h + 0.22, 0], 0.008, 0.005, 4, 1);
  return s.box([x, 0.01, 0], [0.30, 0.02, 0.30], 'y-');
}

// three faces round a mast (its own when `pole`), set at a fixed time: no clock in the game runs
function clock(pole, far) {
  const s = new ShineSolid(), R = DIM.clockFace / 2, y = DIM.clockAt, out = 0.24, z = out + 0.13, n = far ? 8 : 20;
  if (pole) s.paint(BLACK).turned([0, 0, 0], [0, 1, 0], [[0.09, 0], [0.09, 0.9], [0.055, 0.95], [0.055, DIM.clockPole]], far ? 4 : 8, 1);
  for (let i = 0; i < 3; i++) {
    const one = new ShineSolid();
    one.paint(BLACK).tube([0, y, out - 0.02], [0, y, z], R, R, n, 2).ring([0, y, z], [0, 0, 1], R, R - 0.03, n);
    one.paint(WHITE).shine(WARM, () => one.disc([0, y, z - 0.004], [0, 0, 1], R - 0.028, n)).paint(INK);
    // a bar on the face from a to b m out from its middle, at `deg` clockwise from the top
    const mark = (deg, a, b, w, up) => {
      const f = deg * Math.PI / 180, dx = Math.sin(f), dy = Math.cos(f), q = w / 2, P = (r, k) => [dx * r + dy * k, y + dy * r - dx * k, z + up];
      one.quad(P(a, q), P(b, q), P(b, -q), P(a, -q));
    };
    mark(310, 0, 0.15, 0.028, 0.004); mark(120, 0, 0.22, 0.020, 0.004);
    if (!far) {
      for (let k = 0; k < 12; k++) mark(k * 30, R - 0.08, R - 0.035, k % 3 ? 0.016 : 0.028, 0.002);
      one.paint(BLACK).box([0, y, out / 2], [0.05, 0.05, out], 'z+z-');
    }
    append(s, one, new THREE.Matrix4().makeRotationY(i * 2 * Math.PI / 3));
  }
  return s;
}

// the ticket machine: a yellow case with a dark column at its right and a screen
function machine(far) {
  const s = new ShineSolid(), [w, d, h] = DIM.machine, z = d / 2 + LAYER;
  s.paint(MACHINE).box([0, h / 2, 0], [w, h, d], 'y-');
  // (the dark unit in the upper half, on the right)
  face(s.paint(BLACK), 0, w / 2 - 0.02, 0.80, h - 0.10, z);
  if (far) return s;
  face(s.paint(0x6c8f9c), 0.03, w / 2 - 0.05, 1.28, 1.45, z + LAYER);
  face(s.paint(STEEL), 0.05, w / 2 - 0.07, 1.00, 1.12, z + LAYER);
  return face(s.paint(0x14171a), -w / 2 + 0.05, -0.04, 0.86, 0.96, z);
}

// ---- the glass: panes in one material, one small picture: a pane from DIM.glass's foot to its top, over it a strip of the
// roof's dark glass. It takes no light of its own; after dark it sinks with the sky's (src/shelters.js skyGlass)

const ROOF_V = 0.125, DOTS = 8; // (the strip's share of the picture; the dots along it, which is then repeated)
const paneV = (y) => (y - DIM.glass[0]) / (DIM.glass[1] - DIM.glass[0]) * (1 - ROOF_V);
class Panes {
  constructor() { this.pos = []; this.uv = []; this.idx = []; }

  quad(points, uv) {
    const i = this.pos.length / 3;
    for (const p of points) this.pos.push(...p);
    for (const t of uv) this.uv.push(...t);
    this.idx.push(i, i + 1, i + 2, i, i + 2, i + 3);
    return this;
  }

  // an upright pane from [x, z] to [x, z], y0 to y1: its dots at their heights over the paving, `up` m higher on the picture
  pane([x0, z0], [x1, z1], y0, y1, up = 0) {
    const l = Math.hypot(x1 - x0, z1 - z0) / (DOTS * DIM.dotPitch);
    return this.quad([[x0, y0, z0], [x1, y0, z1], [x1, y1, z1], [x0, y1, z0]], [[0, paneV(y0 + up)], [l, paneV(y0 + up)], [l, paneV(y1 + up)], [0, paneV(y1 + up)]]);
  }

  geometry(name) {
    const g = new THREE.BufferGeometry();
    g.name = name;
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(this.uv, 2));
    g.setIndex(this.idx);
    g.computeBoundingSphere();
    return g;
  }
}
function shelterGlass(kind) {
  const p = new Panes(), f = outlineOf(kind), { L, back, front, wall } = f, xs = L.supports, half = L.length / 2, r = DIM.shelterPost / 2, v = 1 - ROOF_V * 0.5, y = roofAt(f, wall) - 0.002;
  for (const [a, b] of L.bays) p.pane([xs[a] + r, back + 0.012], [xs[b] - r, back + 0.012], DIM.glass[0], DIM.fascia[0]);
  for (const x of L.side ? [xs[0], xs.at(-1)] : []) if (!(L.citylight && x < 0)) p.pane([x, back + r], [x, back + L.side], ...DIM.glass);
  p.quad([[-half, HEIGHT - 0.002, front], [half, HEIGHT - 0.002, front], [half, y, wall], [-half, y, wall]], [[0, v], [1, v], [1, v], [0, v]]);
  return p;
}
function oldGlass() {
  // (clear panes: the picture's plain foot, below its first row of rings)
  const p = new Panes(), [w, d, h] = DIM.oldShelter, x = w / 2 - 0.05, z = d / 2 - 0.05, uv = [[0, 0.003], [0.02, 0.003], [0.02, 0.005], [0, 0.005]];
  for (const [a, b] of [[[-x, -z], [x, -z]], [[-x, -z], [-x, z]], [[x, -z], [x, z]]]) p.quad([[a[0], 0.22, a[1]], [b[0], 0.22, b[1]], [b[0], h, b[1]], [a[0], h, a[1]]], uv);
  return p;
}
function railGlass(short) {
  // (the small rings only: both halves from the picture over the upper row of dots, two rings' rows, 0.15 m, the period)
  const x = (short ? 1 : DIM.railBay) / 2 - 2 * DIM.railTube, [a, b] = DIM.railGlass, mid = (a + b) / 2;
  return new Panes().pane([-x, 0], [x, 0], a, mid, 1.35).pane([-x, 0], [x, 0], mid, b, 1.05);
}

let paneMat = null;
export function glassMaterial() {
  if (paneMat) return paneMat;
  const W = 256, H = 512, c = document.createElement('canvas'), ctx = c.getContext('2d'), m = H * (1 - ROOF_V) / (DIM.glass[1] - DIM.glass[0]), across = W / (DOTS * DIM.dotPitch); // (m, across: pixels a metre upwards and along)
  c.width = W; c.height = H;
  ctx.fillStyle = 'rgba(150,172,172,.20)'; ctx.fillRect(0, H * ROOF_V, W, H * (1 - ROOF_V));
  ctx.fillStyle = 'rgba(40,48,47,.80)'; ctx.fillRect(0, 0, W, H * ROOF_V);
  const dot = (x, y, d) => { ctx.beginPath(); ctx.ellipse(x * W, H * (1 - paneV(y)), d / 2 * across, d / 2 * m, 0, 0, 2 * Math.PI); };
  ctx.strokeStyle = 'rgba(60,66,68,.42)'; ctx.lineWidth = 1.2;
  for (let row = 0; row < 27; row++) for (let k = 0; k <= 16; k++) { dot((k + (row % 2) / 2) / 16, 0.27 + row * 0.075, 0.025); ctx.stroke(); }
  ctx.fillStyle = 'rgba(30,33,35,.92)';
  for (const y of DIM.glassDots) for (let k = 0; k < DOTS; k++) { dot((k + 0.5) / DOTS, y, 0.05); ctx.fill(); }
  const map = new THREE.CanvasTexture(c);
  map.colorSpace = THREE.SRGBColorSpace; map.wrapS = THREE.RepeatWrapping; map.anisotropy = 4;
  return (paneMat = skyGlass(new THREE.MeshBasicMaterial({ name: 'stop glass', map, transparent: true, depthWrite: false, side: THREE.DoubleSide, forceSinglePass: true })));
}

// ---- the parts by key

const SHELTERS = Object.keys(LAYOUTS).filter((k) => LAYOUTS[k].bays), RAILS = ['red-white', 'black', 'glass', 'bars'];
const MAKE = {
  ...Object.fromEntries(['straight', 'island', 'exit'].map((k) => [`post:${k}`, (far) => post(k, far)])),
  ...Object.fromEntries(SHELTERS.map((k) => [`shelter:${k}`, (far) => shelter(k, far)])), 'shelter:old': oldShelter,
  ...Object.fromEntries(RAILS.flatMap((k) => [[`rail:${k}`, (far) => rail(k, false, far)], [`rail:${k}-short`, (far) => rail(k, true, far)]])),
  'bench:backrest': (far) => iprBench('backrest', far), 'bench:backless': (far) => iprBench('backless', far), 'bench:concrete': concreteBench,
  bin, 'cycle-stand': cycleStand, bollard, board, clock: (far) => clock(false, far), 'clock:pole': (far) => clock(true, far), machine,
};
const GLASS = { ...Object.fromEntries(SHELTERS.map((k) => [`shelter:${k}`, () => shelterGlass(k)])), 'shelter:old': oldGlass, 'rail:glass': () => railGlass(false), 'rail:glass-short': () => railGlass(true) };
export const PARTS = Object.keys(MAKE), GLAZED = Object.keys(GLASS);
// the near rule's size, m (src/nearbatch.js): a thing's height
const SIZE = { post: DIM.postHeight, shelter: HEIGHT, rail: DIM.railHeight, bench: 0.8, bin: 1.0, 'cycle-stand': 0.9, bollard: 1.1, board: 3.2, clock: DIM.clockPole, machine: 1.7 };

// a part's geometry, made once: 'near', 'far' or 'glass' (null where it has none)
const made = new Map();
export function stopPart(key, level = 'near') {
  const k = `${key}/${level}`;
  if (!made.has(k)) made.set(k, level === 'glass' ? GLASS[key]?.().geometry(k) ?? null : MAKE[key](level === 'far').geometry(k));
  return made.get(k);
}
let solidMat = null;
export const stopMaterial = () => (solidMat ??= shining(new THREE.MeshLambertMaterial({ name: 'stop furniture', vertexColors: true }), 'stop-furniture',
  'uLit * (vLit > 0.9 ? vec3(1.35, 1.27, 1.12) : vLit > 0.5 ? diffuseColor.rgb * 1.05 : vLit > 0.1 ? diffuseColor.rgb * vec3(1.0, 0.80, 0.50) : vec3(0.0))'));

// ---- the text: one sheet of glyphs for the whole city

const RING = '\u25cb', DISC = '\u25cf'; // the circle round a platform's letter, open and filled: drawn, whatever font there is
export const CHARACTERS = ` -.,:;/()+'&!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÁČĎÉĚÍŇÓŘŠŤÚŮÝŽáčďéěíňóřšťúůýžäöüÄÖÜ${RING}${DISC}`;
const EM = 48, CELL = 62, BASE = 48, PAD = 3, SHEET = [1024, 320]; // pixels: a glyph's em, a row, its baseline, a glyph's side
let glyphs = null;
export function glyphSheet() {
  if (glyphs) return glyphs;
  const c = document.createElement('canvas'), ctx = c.getContext('2d'), at = new Map();
  [c.width, c.height] = SHEET;
  // (white on black, taken as the alpha: a small level of it stays the text's own colour, a clear canvas's goes grey)
  ctx.fillStyle = '#000'; ctx.fillRect(0, 0, c.width, c.height);
  ctx.font = `bold ${EM}px "Helvetica Neue", Arial, "Liberation Sans", sans-serif`;
  ctx.textBaseline = 'alphabetic'; ctx.fillStyle = ctx.strokeStyle = '#fff'; ctx.lineWidth = 3;
  let x = 2, y = 0;
  for (const ch of CHARACTERS) {
    const drawn = ch === RING || ch === DISC, w = drawn ? EM : ctx.measureText(ch).width, box = Math.ceil(w) + 2 * PAD;
    if (x + box > SHEET[0]) { x = 2; y += CELL; }
    if (!drawn) ctx.fillText(ch, x + PAD, y + BASE);
    else {
      // (its middle at half a capital's height over the baseline)
      ctx.beginPath(); ctx.arc(x + PAD + EM / 2, y + BASE - 0.36 * EM, EM / 2 - 2, 0, 2 * Math.PI);
      if (ch === RING) ctx.stroke(); else ctx.fill();
    }
    at.set(ch, { u0: x / SHEET[0], u1: (x + box) / SHEET[0], v0: 1 - (y + CELL - 1) / SHEET[1], v1: 1 - (y + 1) / SHEET[1], w: w / EM, box: box / EM });
    x += box + 2;
  }
  const map = new THREE.CanvasTexture(c);
  map.anisotropy = 4;
  return (glyphs = { map, at, used: y + CELL, height: SHEET[1], material: shining(new THREE.MeshLambertMaterial({ name: 'stop text', alphaMap: map, vertexColors: true, transparent: true, depthWrite: false }), 'stop-text',
    'diffuseColor.rgb * (vLit > 0.9 ? 1.1 * uLit : vLit > 0.1 ? 0.9 : 0.0)') });
}
const glyph = (ch) => { const { at } = glyphSheet(); return at.get(ch) ?? at.get('-'); };
export const textWidth = (text, size) => { let w = 0; for (const ch of String(text)) w += glyph(ch).w * size; return w; };

// quads of glyphs gathered for one mesh; `size`: the em, m (a capital is 0.72 of it)
export class Lettering {
  constructor() { this.pos = []; this.nor = []; this.uv = []; this.col = []; this.lit = []; this.idx = []; this.said = []; }

  // `text` with the left end of its baseline (or its middle, `centre`) at [x, y, z] in the frame `m`, narrowed to `max` m;
  // `shines`: lit from inside, TUBE with the lamps or ALWAYS
  write(text, [x, y, z], size, m, { color = INK, max = Infinity, centre = false, shines = 0 } = {}) {
    const c = new THREE.Color(color), w = textWidth(text, size), k = Math.min(1, max / w), v = new THREE.Vector3(), px = size / EM;
    const n = new THREE.Vector3().setFromMatrixColumn(m, 2);
    let q = centre ? x - w * k / 2 : x;
    for (const ch of String(text)) {
      const g = glyph(ch);
      if (ch !== ' ') {
        const a = q - PAD * px * k, b = a + g.box * size * k, y0 = y - (CELL - 1 - BASE) * px, y1 = y + (BASE - 1) * px, i = this.pos.length / 3;
        for (const [ax, ay] of [[a, y0], [b, y0], [b, y1], [a, y1]]) { v.set(ax, ay, z).applyMatrix4(m); this.pos.push(v.x, v.y, v.z); this.nor.push(n.x, n.y, n.z); this.col.push(c.r, c.g, c.b); this.lit.push(shines / 255); }
        this.uv.push(g.u0, g.v0, g.u1, g.v0, g.u1, g.v1, g.u0, g.v1);
        this.idx.push(i, i + 1, i + 2, i, i + 2, i + 3);
      }
      q += g.w * size * k;
    }
    this.said.push(String(text));
    return this;
  }

  // the mesh, about its own middle
  mesh(name) {
    const g = new THREE.BufferGeometry(), mid = new THREE.Box3().setFromArray(this.pos).getCenter(new THREE.Vector3());
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.pos.map((v, i) => v - mid.getComponent(i % 3)), 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(this.uv, 2));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.nor, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(this.col, 3));
    g.setAttribute('lit', new THREE.Float32BufferAttribute(this.lit, 1));
    g.setIndex(this.idx);
    g.computeBoundingSphere();
    const mesh = new THREE.Mesh(g, glyphSheet().material);
    mesh.position.copy(mid); mesh.name = name; mesh.renderOrder = 1; // (after the glass it is seen through)
    return mesh;
  }
}

// a name on one row, or on two where it is longer than `max` m: broken where the longer of them is shortest
export function rowsOf(name, size, max) {
  const words = String(name).trim().split(/\s+/);
  if (textWidth(words.join(' '), size) <= max || words.length < 2) return [words.join(' ')];
  let best = null, least = Infinity;
  for (let i = 1; i < words.length; i++) {
    const r = [words.slice(0, i).join(' '), words.slice(i).join(' ')], w = Math.max(...r.map((t) => textWidth(t, size)));
    if (w < least) { least = w; best = r; }
  }
  return best;
}

// what a post says: the stop's name and its platform's letter, the lines four a row, a line over each timetable
function postText(t, kind, m, { name, code, lines = [], request }) {
  const island = kind === 'island', h = island ? new THREE.Matrix4().multiplyMatrices(m, new THREE.Matrix4().makeTranslation(-DIM.islandHead, 0, 0)) : m;
  const z = DIM.postDepth / 2 + 0.009, left = -0.235, size = 0.072, max = code ? 0.385 : 0.47, rows = rowsOf(name, size, max), y = rows.length > 1 ? [2.755, 2.675] : [2.735];
  rows.forEach((r, i) => t.write(r, [left, y[i], z], size, h, { max }));
  if (code) t.write(RING, [0.195, y[0] - 0.0104, z], 0.075, h, { centre: true }).write(code, [0.195, y[0], z], 0.046, h, { centre: true });
  if (request) t.write('na znamení', [left, 2.575, z], 0.045, h, { max: 0.47 });
  if (kind === 'exit') return t.write('Výstupní', [0, 2.41, z], 0.10, h, { centre: true, max: 0.46 }).write('Exit only', [0, 2.29, z], 0.07, h, { centre: true, max: 0.46 });
  const n = Math.max(2, Math.ceil(lines.length / 4)), pitch = 0.28 / n, em = Math.min(0.10, pitch * 1.05);
  lines.forEach((l, i) => t.write(l, [left + 0.055 + (i % 4) * 0.12, 2.535 - (Math.floor(i / 4) + 0.82) * pitch, z], em, h, { centre: true, max: 0.105 }));
  const b = island ? new THREE.Matrix4().multiplyMatrices(m, Q90) : m;
  SHEETS.slice(0, lines.length).forEach(([x, sy], i) => t.write(lines[i], [x, sy + 0.075, CASE_Z + 0.009], 0.055, b, { centre: true, max: 0.13 }));
  return t;
}
// a shelter's lit name in the fascia, left of its middle, and the same on its back; a long one moves to the middle, one
// longer than the plate is set smaller, as src/shelters.js does
function shelterText(t, kind, m, { name }) {
  if (!name || !LAYOUTS[kind]) return t;
  const { L, back } = outlineOf(kind), [a, b] = L.bays[0], w = L.supports[b] - L.supports[a], most = Math.min(3.25, w - 0.174) - 0.094, long = textWidth(name, DIM.shelterName);
  const size = DIM.shelterName * Math.min(1, most / long), half = (w - most) / 2 + Math.min(long, most) / 2, x = L.supports[a] + Math.max(w * 0.36, half), o = { color: WHITE, centre: true, shines: TUBE };
  const y = (DIM.fascia[0] + DIM.fascia[1]) / 2 - 0.36 * size; // (the capitals' middle in the fascia's)
  t.write(name, [x, y, back + 0.05], size, m, o);
  return t.write(name, [-x, y, -back + 0.05], size, new THREE.Matrix4().multiplyMatrices(m, new THREE.Matrix4().makeRotationY(Math.PI)), o);
}
// a departures board's first row, the platform's letter and the stop's name; then a row a line
function boardText(t, m, { name, code, lines = [] }) {
  const [w, h, y0] = DIM.board, z = 0.082, left = -w / 2 + 0.09, y = y0 + h - 0.145;
  if (code) t.write(DISC, [left + 0.05, y - 0.0137, z], 0.10, m, { color: WHITE, centre: true, shines: ALWAYS }).write(code, [left + 0.05, y, z + 0.002], 0.062, m, { centre: true });
  t.write(name, [left + (code ? 0.14 : 0), y, z], 0.085, m, { color: WHITE, max: w - 0.35, shines: ALWAYS });
  lines.slice(0, 4).forEach((l, i) => t.write(l, [left, y - 0.13 - i * 0.10, z], 0.09, m, { color: PALE, shines: ALWAYS }));
  return t;
}

// ---- the things of one tile gathered by part: put() each at its foot, then meshes()

const ONE = new THREE.Vector3(1, 1, 1), Y = new THREE.Vector3(0, 1, 0);
export class StopKit {
  constructor() { this.parts = new Map(); this.texts = new Map(); }

  // `at`: the world's x, y, z; `turn`: rad about y; `says`: { stop, name, code, lines, request }, what is written on it
  put(key, at, turn, says = null) {
    if (!MAKE[key]) throw new RangeError(`no part ${key}`);
    const m = new THREE.Matrix4().compose(at, new THREE.Quaternion().setFromAxisAngle(Y, turn), ONE), [what, kind] = key.split(':');
    if (!this.parts.has(key)) this.parts.set(key, []);
    this.parts.get(key).push(m);
    if (!says) return;
    const id = says.stop ?? `${at.x},${at.z}`;
    if (!this.texts.has(id)) this.texts.set(id, new Lettering());
    const t = this.texts.get(id);
    if (what === 'post') postText(t, kind, m, says); else if (what === 'shelter') shelterText(t, kind, m, says); else if (what === 'board') boardText(t, m, says);
  }

  // the lights under the shelters' roofs, for src/lampModels.js LampField.cast
  roofLights() {
    const out = [], v = new THREE.Vector3();
    for (const [key, all] of this.parts) {
      const kind = key.startsWith('shelter:') ? key.slice(8) : null;
      if (!LAYOUTS[kind]) continue; // (the older shelter has none)
      const { L, back, front } = outlineOf(kind), n = Math.round(L.length / 2.3), x0 = L.supports[0], w = L.supports.at(-1) - x0;
      for (const m of all) for (let i = 0; i < n; i++) {
        v.set(x0 + w * (i + 0.5) / n, 0, (back + front) / 2).applyMatrix4(m);
        out.push([v.x, v.z, v.y, HEIGHT - 0.1, ROOF_LIGHT.colour, ROOF_LIGHT.power]);
      }
    }
    return out;
  }

  // `near` (src/nearbatch.js NearBatches): both levels, each instance drawn by one of them; without it `level` alone
  meshes({ near = null, level = 'near' } = {}) {
    const out = [];
    const mesh = (geo, material, key, lv, all, split) => {
      const o = new THREE.InstancedMesh(geo, material, all.length);
      all.forEach((m, i) => o.setMatrixAt(i, m));
      o.name = `stop:${key}/${lv}`;
      if (near) near.add(o, o.name, SIZE[key.split(':')[0]], false, split); else o.computeBoundingSphere();
      out.push(o);
    };
    for (const [key, all] of this.parts) {
      for (const lv of near ? ['near', 'far'] : [level]) mesh(stopPart(key, lv), stopMaterial(), key, lv, all, lv === 'near' ? { to: SWITCH } : { from: SWITCH });
      if (GLASS[key] && (near || level === 'near')) mesh(stopPart(key, 'glass'), glassMaterial(), key, 'glass', all, { to: SWITCH });
    }
    for (const [id, t] of near || level === 'near' ? this.texts : []) {
      if (!t.idx.length) continue;
      const text = t.mesh(`stop:text ${id}`), lod = new THREE.LOD();
      lod.position.copy(text.position); text.position.set(0, 0, 0);
      lod.addLevel(text, 0);
      if (near) lod.addLevel(new THREE.Object3D(), SWITCH);
      lod.name = text.name; lod.userData.said = t.said; lod.dispose = () => text.geometry.dispose();
      out.push(lod);
    }
    return out;
  }
}

// ---- which part stands for a record (src/tileObjects.js _stops)

// the feature layer's railing variants (tools/features.py)
const RAIL_OF = { 'railing-glass': 'glass', 'railing-glass-rounded': 'glass', 'railing-tubular-glass': 'glass', 'railing-three-bars': 'black', 'railing-tubular-three-bars': 'black',
  'railing-bars': 'bars', 'railing-tubular-bars': 'bars', 'railing-red-white': 'red-white' };
export function railKey(variant) {
  const v = variant || 'railing-glass';
  return `rail:${RAIL_OF[v.replace(/-short$/, '')] ?? 'glass'}${v.endsWith('-short') ? '-short' : ''}`;
}

// a sign's post: an island's where a railing runs along its track within BESIDE m on the side away from it, else the
// straight one. `sign`: x, y, h (the way trams run, rad from east); a railing's record is its bay's middle, its heading (compass
// degrees) square to its length
const BESIDE = 2, ALONG = 25 * Math.PI / 180;
export function postKind(sign, railings) {
  const c = Math.cos(sign.h), s = Math.sin(sign.h);
  for (const r of railings) {
    const dx = r.x - sign.x, dy = r.y - sign.y, along = dx * c + dy * s, right = dx * s - dy * c;
    if (Math.abs(along) > 1.5 || right < -0.6 || right > BESIDE) continue;
    if (Math.abs(Math.cos((90 - (r.heading ?? 0)) * Math.PI / 180 - sign.h)) < Math.sin(ALONG)) return 'island';
  }
  return 'straight';
}

// What a tile shows of all this (src/tileObjects.js): the furniture and the shelters of its feature records (`feats`, a
// Features or null), its stops' signs and rule's shelters (`platforms`, the header of that layer), each where src/furniture.js
// and src/platforms.js stand theirs; and the clocks. A sign keeps an empty object at its foot, the one `known` (a Map) gives
// for its stop while the tile is held. near: the page's NearBatches. Returns { drawn, lights }: what to add to the scene, and the
// lights under the shelters' roofs (StopKit.roofLights).
export function stopThings(feats, platforms, known, near) {
  const kit = new StopKit(), at = (x, y, z) => new THREE.Vector3(x, z, -y), of = (kind) => feats?.of(kind) || [], out = [];
  const put = (kind, key) => { for (const [o, turn, x, y, z] of placesOf(kind, of(kind))) { const k = key(o); if (k) kit.put(k, at(x, y, z), turn); } };
  put('bench', (o) => (o.variant === 'backless' ? 'bench:backless' : 'bench:backrest'));
  put('waste_basket', () => 'bin');
  put('bicycle_parking', (o) => (!o.variant || o.variant === 'stands' ? 'cycle-stand' : null));
  put('bollard', () => 'bollard');
  put('railing', (o) => railKey(o.variant));
  // (a clock on a mast of the overhead line hangs round it, else it has its own pole)
  for (const o of of('clock')) {
    const mast = of('catenary_pole').find((p) => Math.hypot(p.x - o.x, p.y - o.y) < 1);
    kit.put(mast ? 'clock' : 'clock:pole', at((mast ?? o).x, (mast ?? o).y, (mast ?? o).gz ?? o.gz), yaw(o.heading ?? 0));
  }
  for (const o of of('shelter')) {
    const k = shelterOf(o);
    if (!k.reject) kit.put(`shelter:${k.variant}`, at(o.x, o.y, o.gz ?? o.z), yaw(o.heading ?? 0), { stop: o.stop ?? o.id, name: o.name ?? '' });
  }
  for (const g of platforms?.shelters ?? []) kit.put(`shelter:${g.model}`, at(g.x, g.y, g.z), Math.atan2(Math.cos(g.h), -Math.sin(g.h)) + Math.PI / 2, { stop: g.id, name: g.name });
  const railings = of('railing');
  for (const g of platforms?.signs ?? []) {
    const foot = new THREE.Object3D(), turn = Math.atan2(-Math.cos(g.h), Math.sin(g.h));
    foot.position.copy(at(g.x, g.y, g.z)); foot.rotation.y = turn;
    Object.assign(foot.userData, { stop: g.id, sign: true });
    foot.dispose = () => { if (known.get(g.id) === foot) known.delete(g.id); };
    known.set(g.id, foot); out.push(foot);
    kit.put(`post:${postKind(g, railings)}`, foot.position, turn, { stop: g.id, name: g.name, code: g.code, lines: g.lines || [], request: !!g.request });
  }
  out.push(...kit.meshes({ near }));
  for (const m of out) m.userData.part = 'platforms';
  return { drawn: out, lights: kit.roofLights() };
}
