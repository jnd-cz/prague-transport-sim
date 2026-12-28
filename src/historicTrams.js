// SPDX-License-Identifier: AGPL-3.0-or-later
// Prague's historic two-axle trams as light exterior models built in code (#1519): the motor cars 349 (1915), 412 (1920)
// and 2272 (1931) and the trailers 723 (1920), which runs behind 412, and 1419 (1933), behind 2272. Sizes from the
// published data sheets of the cars or of their series and from the works' drawings, the shapes between them measured on
// the maintainer's photos of 2026-11-21, 12-06 and 12-19; both, with what no source says, in
// docs/research/historic-trams.md. Not driveable: no cab, no saloon, no sound.
//
// A car stands on the rail plane (y 0), x to its left, z ahead, its middle at the origin. Both ends of a car are alike:
// an end is built once and turned half round. A car near by draws five meshes: the body (a colour a vertex), the glass,
// the lamps, the lettering and the posed bars (the collector's and the couplers'); past SWITCH one mesh of a few hundred
// triangles. Shapes are made when first asked for and shared; prepare() makes them between the frames.
import * as THREE from 'three';
import { Solid } from './solids.js';
import { placeUnit } from './articulated.js';
import { poseSection } from './consist.js';
import { carLamps, setLamps } from './lamps.js';

const C = { red: 0xb51d20, white: 0xe9e6da, yellow: 0xe9d773, gold: 0xe0a93a, wood: 0x9c5f2c, darkWood: 0x6b3d20, black: 0x1a1918, iron: 0x2a2928,
  tyre: 0x4a443d, roof: 0xd9d8d2, board: 0x5e452c, brass: 0x8d7a4a, chrome: 0xc9ccd0, collector: 0xb84a2c, strip: 0x26272a, grey: 0xb9b9b4, canvas: 0x8f7a55 };

// ---- the cars. `length`: over the couplers; `body`: over the dashes (the trailer's end walls); heights over the rail.
// The outlines are half an end's, [x, z] from the saloon's corner round to the middle of the dash.
const MOTOR = { kind: 'motor', length: 10.82, body: 9.62, width: 2.13, wheelbase: 3.1, wheel: 0.865, floor: 0.77, eave: 2.67,
  corner: 2.90, bumper: [0.65, 0.76], dash: 0.77, crown: 0.34,
  // (`cut`: its panes, from the car's middle)
  clerestory: { x: 0.58, z: 2.90, foot: 2.9, cut: [[0.02, 0.5], [0.56, 0.83], [0.89, 1.5], [1.56, 1.83], [1.89, 2.5], [2.56, 2.86]] } };
const mirrored = (half) => [...half.map(([a, b]) => [-b, -a]).reverse(), ...half];
export const CARS = {
  349: { ...MOTOR, number: '349', year: 1915, length: 10.8, body: 9.6, height: 3.262, sill: 1.80, sillFoot: 1.73, top: 2.62, red: 1.22, skirt: 0.91,
    // (the windows of a side, z from its middle; the narrow ones by the doors)
    windows: [[-2.74, -2.18], [-2.05, -0.77], [-0.64, 0.64], [0.77, 2.05], [2.18, 2.74]], panels: [-1.12, 1.12], frame: C.wood, rise: 0.07,
    door: { to: 3.66, leaves: 1 }, facets: [[1.065, 2.90], [1.05, 3.66], [1.0, 4.42], [0.62, 4.76]], lamp: 'brass', sign: 'disc',
    text: 'ELEKTRICKÉ DRÁHY KRÁL. HLAV. MĚSTA PRAHY.' },
  // (narrow and wide windows in turn, the narrow ones with a transom)
  412: { ...MOTOR, number: '412', year: 1920, length: 10.8, body: 9.6, height: 3.24, sill: 1.74, sillFoot: 1.68, top: 2.59, eave: 2.64, red: 1.17, skirt: 0.81, crown: 0.30,
    windows: [...mirrored([[0.29, 1.03], [1.15, 1.49], [1.62, 2.35], [2.48, 2.82]]).slice(0, 4), [-0.17, 0.17], [0.29, 1.03], [1.15, 1.49], [1.62, 2.35], [2.48, 2.82]], transom: 2.295,
    panels: [-1.1, 1.1], frame: C.wood, rise: 0, doorRise: 0.05, endRise: 0.03, door: { to: 3.88, leaves: 2 }, facets: [[1.065, 2.90], [1.05, 3.88], [0.965, 4.53], [0.57, 4.765]],
    line: [[1.05, 3.88], [1.03, 4.3], [0.99, 4.5], [0.9, 4.63], [0.76, 4.72], [0.55, 4.78], [0.28, 4.797], [0, 4.8]], lamp: 'chrome', sign: 'number', // (its disc at the front alone)
    clerestory: { x: 0.58, z: 2.90, foot: 2.86, cut: [[0.03, 0.3], [0.36, 0.93], [0.99, 1.27], [1.33, 1.6], [1.66, 2.24], [2.3, 2.76]] },
    text: 'ELEKTRICKÉ DRÁHY HLAV. MĚSTA PRAHY.' },
  2272: { ...MOTOR, number: '2272', year: 1931, height: 3.305, sill: 1.74, sillFoot: 1.69, top: 2.60, red: 1.15, skirt: 0.82,
    windows: [[-2.77, -1.806], [-1.617, -0.66], [-0.477, 0.477], [0.66, 1.617], [1.806, 2.77]], panels: [-1.71, 1.71], frame: null, rise: 0,
    door: { to: 4.05, leaves: 2 }, facets: [[1.065, 2.90], [1.05, 4.05], [1.0, 4.47], [0.62, 4.77]], lamp: 'chrome', sign: 'box',
    text: 'ELEKTRICKÉ DRÁHY HLAV. MĚSTA PRAHY.' },
  // (a motor car's body, small: `end`: what is higher at its platforms; `line`: its dash's outline, half)
  723: { kind: 'trailer', number: '723', year: 1920, length: 7.99, body: 6.99, width: 2.1, height: 2.93, wheelbase: 2.5, wheel: 0.6, floor: 0.68,
    eave: 2.38, corner: 2.10, dash: 0.60, crown: 0.34, sill: 1.40, sillFoot: 1.34, top: 2.27, red: 1.0, skirt: 0.73, end: { sill: 1.56, sillFoot: 1.51, top: 2.34 },
    windows: mirrored([[0.045, 0.975], [1.055, 1.965]]), panels: [-1.02, 1.02], frame: C.wood, rise: 0.07, door: { to: 2.98, leaves: 2 }, blind: 2.32,
    facets: [[1.05, 2.10], [1.05, 2.98], [0.87, 3.31], [0.48, 3.465]], line: [[1.05, 2.98], [1.01, 3.14], [0.92, 3.275], [0.8, 3.37], [0.65, 3.43], [0.45, 3.475], [0, 3.495]],
    clerestory: { x: 0.62, z: 1.93, foot: 2.68, cut: [[0.04, 0.35], [0.43, 0.95], [1.03, 1.56], [1.64, 1.87]] }, sign: 'red' },
  1419: { kind: 'trailer', number: '1419', year: 1933, length: 11.61, body: 10.41, width: 2.13, height: 2.935, wheelbase: 3.65, wheel: 0.58, floor: 0.39,
    eave: 2.50, corner: 3.879, sill: 1.485, sillFoot: 1.40, top: 2.39, red: 0.83, yellow: 0.74, skirt: 0.33, low: 0.16, arch: 0.49, doors: 1.04,
    windows: [[1.302, 2.452], [2.636, 3.786]], facets: [[1.065, 3.879], [0.77, 5.205]] },
};
export const IDS = Object.keys(CARS);
const platforms = (c) => !!c.door; // (a body with an entrance platform at each end: every car but 1419, whose doors are in the middle)
// coupled, the two Prague heads lie side by side: 0.9 m between the bodies of 2272 and 1419 on the photo of 2026-12-06
// where the published lengths over the couplers would leave 1.2 m
export const OVERLAP = 0.3;
const PIN = 0.75, PIN_Y = 0.42; // m from the coupler's face to the drawbar's pin, and its height [estimated]
export const SWITCH = 12;       // the far level under this many pixels a metre

// A car's running gear for src/articulated.js: one section on its two axles, neither of which turns against the body: each
// stands as a fixed bogie, its wheelbase only the length the track's heading is read over (what the flanges take up in a
// curve is the pose's `attack`).
const AXLE_READ = 0.3;
export const TYPES = Object.fromEntries(IDS.map((id) => {
  const c = CARS[id], m = c.length / 2, gap = (c.length - c.body) / 2;
  return [id, { name: c.number, kind: c.kind, length: c.length, width: c.width, joints: [],
    sections: [{ from: gap, to: c.length - gap, bogies: [-1, 1].map((d) => ({ at: m + d * c.wheelbase / 2, turn: 'fixed', wheelbase: AXLE_READ })) }] }];
}));

export { axle, band, grown, ledge, outline, rect, round, sheet, strip, wall }; // (docs/research/museum-trams builds its cars with them too)
// ---- drawing on walls. A wall runs from R to L, [x, z] each, right to left as seen from outside
function wall(R, L) {
  const l = Math.hypot(L[0] - R[0], L[1] - R[1]), r = [(R[0] - L[0]) / l, (R[1] - L[1]) / l], n = [-r[1], r[0]];
  // a point u m from the wall's left end, h over the rail, d m proud of it
  return { l, at: (u, h, d = 0) => [L[0] + r[0] * u + n[0] * d, h, L[1] + r[1] * u + n[1] * d] };
}
const rect = (s, w, u0, u1, h0, h1, d = 0) => s.quad(w.at(u0, h0, d), w.at(u1, h0, d), w.at(u1, h1, d), w.at(u0, h1, d));
// the side of a post at u, down to what stands d in from the wall beside it: seen from the right (way 1) or the left (-1)
const cheek = (s, w, u, h0, h1, way, d = 0.02) => { const [a, b] = way > 0 ? [0, -d] : [-d, 0]; s.quad(w.at(u, h0, a), w.at(u, h0, b), w.at(u, h1, b), w.at(u, h1, a)); };
// an outline, anticlockwise: its foot, then the top from right to left in n steps, `rise` lower at its ends
function outline(w, u0, u1, h0, h1, rise, n, d = 0) {
  const out = [w.at(u0, h0, d), w.at(u1, h0, d)];
  for (let i = 0; i <= n; i++) { const t = i / n; out.push(w.at(u1 + (u0 - u1) * t, h1 - rise * (2 * t - 1) ** 2, d)); }
  return out;
}
// a flat band between two outlines, left out where they meet
function band(s, outer, inner) {
  const v = (a, b) => new THREE.Vector3(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
  outer.forEach((a, i) => { const j = (i + 1) % outer.length; if (v(a, inner[j]).cross(v(outer[j], inner[i])).length() > 1e-6) s.quad(a, outer[j], inner[j], inner[i]); });
}
// a window in the wall's part `box` [u0, u1, h0, h1]: the wall round it, its frame, the reveal and the glass
function pane(k, w, box, hole, { colour = C.white, frame = null, rise = 0, deep = 0.03 } = {}) {
  const n = rise ? 6 : 1, F = 0.045, inner = frame ? [hole[0] + F, hole[1] - F, hole[2] + F, hole[3] - F] : hole;
  const outer = outline(w, ...box, 0, n), edge = outline(w, ...inner, rise, n), back = outline(w, ...inner, rise, n, -deep);
  if (frame) {
    const mid = outline(w, ...hole, 0, n);
    band(k.body.paint(colour), outer, mid); band(k.body.paint(frame), mid, edge); band(k.body, edge, back);
  } else { band(k.body.paint(colour), outer, edge); band(k.body.paint(C.grey), edge, back); }
  k.glass.fan(back);
}
// a gold line round a panel, `inset` inside it
function lining(s, w, u0, u1, h0, h1, inset = 0.045, t = 0.013, d = 0.007) {
  const a = [u0 + inset, u1 - inset, h0 + inset, h1 - inset];
  s.paint(C.gold).band(outline(w, ...a, 0, 1, d), outline(w, a[0] + t, a[1] - t, a[2] + t, a[3] - t, 0, 1, d));
}
const panel = (s, w, u0, u1, h0, h1, colour = C.red, d = 0.004) => { rect(s.paint(colour), w, u0, u1, h0, h1, d); lining(s, w, u0, u1, h0, h1); };

// ---- outlines in plan: [x, z] points from right to left, their normals, an outline moved `d` out
const round = (half) => [...half, ...half.filter(([x]) => x > 1e-6).reverse().map(([x, z]) => [-x, z])];
function normals(p) {
  return p.map((_, i) => {
    const a = p[Math.max(0, i - 1)], b = p[Math.min(p.length - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
    return [(b[1] - a[1]) / l, -(b[0] - a[0]) / l]; // (outside is on the right going round)
  });
}
const grown = (p, d) => { const n = normals(p); return p.map(([x, z], i) => [x + n[i][0] * d, z + n[i][1] * d]); };
// an upright band along an outline, smooth round it
function strip(s, p, h0, h1) {
  const n = normals(p), i0 = s.pos.length / 3;
  p.forEach(([x, z], i) => { const N = new THREE.Vector3(n[i][0], 0, n[i][1]); s.vertex(new THREE.Vector3(x, h0, z), N); s.vertex(new THREE.Vector3(x, h1, z), N); });
  for (let i = 0; i + 1 < p.length; i++) { const a = i0 + 2 * i; s.idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
}
// a level band between two outlines of as many points, seen from above (up) or below
function ledge(s, outer, inner, h, up = true) {
  for (let i = 0; i + 1 < outer.length; i++) {
    const [a, b, c, d] = [outer[i], outer[i + 1], inner[i + 1], inner[i]].map(([x, z]) => [x, h, z]);
    if (up) s.quad(a, d, c, b); else s.quad(a, b, c, d);
  }
}
// a smooth sheet over a grid of points [row][column], its rows going up and in, each row's columns from right to left
function sheet(s, grid, up = new THREE.Vector3(0, 1, 0)) {
  const P = grid.map((r) => r.map((p) => new THREE.Vector3(...p))), i0 = s.pos.length / 3, m = P[0].length, a = new THREE.Vector3(), b = new THREE.Vector3();
  P.forEach((row, i) => row.forEach((p, j) => {
    a.subVectors(P[Math.min(P.length - 1, i + 1)][j], P[Math.max(0, i - 1)][j]);
    b.subVectors(row[Math.min(m - 1, j + 1)], row[Math.max(0, j - 1)]);
    a.cross(b);
    s.vertex(p, a.lengthSq() < 1e-10 ? up : a.normalize());
  }));
  const tri = (x, y, z) => { if (a.subVectors(y[0], x[0]).cross(b.subVectors(z[0], x[0])).lengthSq() > 1e-10) s.idx.push(x[1], y[1], z[1]); };
  for (let i = 0; i + 1 < P.length; i++) for (let j = 0; j + 1 < m; j++) {
    const v = (r, c) => [P[r][c], i0 + r * m + c];
    tri(v(i, j), v(i + 1, j), v(i, j + 1)); tri(v(i, j + 1), v(i + 1, j), v(i + 1, j + 1));
  }
}

// ---- the parts of an end, for z > 0, and of a side, x > 0
// the dash's round outline, half: from the door's far post to the middle; the facets' corners lie on or inside it
const dashLine = (c) => {
  if (c.line) return c.line;
  const [, [x0, z0], [x1, z1], [x2, z2]] = c.facets, nose = c.body / 2;
  return [[x0, z0], [x1 + 0.03, z1 - 0.12], [x1 - 0.03, z1 + 0.08], [(x1 + x2) / 2 + 0.03, (z1 + z2) / 2 + 0.05], [x2, z2 + 0.015], [x2 / 2, nose - 0.012], [0, nose]];
};
// the sign on the roof of an end, in its middle: a round lamp, plain (349) or with a red spot (723), a disc with the
// line's number (412), or a box with the number on two sides (2272)
function roofSign(k, c) {
  const s = k.body, z = c.body / 2, y = c.eave + 0.32; // (a disc straight on the roof, which is 0.13 m over the eave there)
  if (c.sign === 'box') {
    s.paint(C.black).box([-0.7, 3.03, z - 0.5], [0.33, 0.33, 0.33], 'y-');
    k.mark('box', wall([-0.535, z - 0.334], [-0.865, z - 0.334]), 0, 0.33, 2.865, 3.195, 0.004); k.mark('box', wall([-0.866, z - 0.335], [-0.866, z - 0.665]), 0, 0.33, 2.865, 3.195, 0.004);
    return;
  }
  s.paint(C.black).box([0, y - 0.18, z - 0.19], [0.26, 0.08, 0.16]).turned([0, y, z - 0.3], [0, 0, 1], [[0.13, 0], [0.19, 0.12], [0.19, 0.22]], 14, 2);
  s.paint(c.sign === 'number' ? C.chrome : C.black).ring([0, y, z - 0.08], [0, 0, 1], 0.19, c.sign === 'disc' ? 0.125 : 0.155, 14);
  if (c.sign === 'number') {
    s.paint(C.black).disc([0, y, z - 0.082], [0, 0, 1], 0.157, 14);
    k.mark('box', wall([0.11, z - 0.08], [-0.11, z - 0.08]), 0, 0.22, y - 0.11, y + 0.11, 0.004);
    return;
  }
  k.lamp('sign', [0, y, z - 0.081], c.sign === 'red' ? 0.157 : 0.127, c.sign === 'red' ? 0xf2c877 : 0xe8e6dc);
  if (c.sign === 'red') k.lamp('tail', [0, y, z - 0.077], 0.05, 0xe03020);
}
function motorEnd(k, car) {
  const c = { ...car, ...car.end }, motor = c.kind === 'motor';
  const s = k.body, door = wall(c.facets[0], c.facets[1]), other = wall(...[c.facets[1], c.facets[0]].map(([x, z]) => [-x, z]));
  const dash = round(dashLine(c)), F = round([...c.facets.slice(1)]);
  // the door: its leaves, each a pane over a red panel
  for (const w of [door, other]) {
    const post = 0.07, n = c.door.leaves, lw = (w.l - 2 * post) / n, foot = c.floor;
    rect(s.paint(C.white), w, 0, post, foot, c.eave); rect(s, w, w.l - post, w.l, foot, c.eave);
    cheek(s, w, post, foot, c.eave, 1); cheek(s, w, w.l - post, foot, c.eave, -1);
    for (let i = 0; i < n; i++) {
      const u = post + i * lw, m = n > 1 ? 0.1 : 0.09;
      rect(s.paint(C.white), w, u, u + lw, foot, c.sill, -0.02);
      const inside = { ...w, at: (a, h, d = 0) => w.at(a, h, d - 0.02) };
      pane(k, inside, [u, u + lw, c.sill, c.eave], [u + m, u + lw - m, c.sill + 0.02, c.eave - 0.12], { rise: c.doorRise ?? c.rise });
      panel(s, inside, u + m - 0.03, u + lw - m + 0.03, foot + 0.06, c.sill - 0.09);
    }
    // the step under it and its slatted riser, the handrails
    const mid = w.at(w.l / 2, 0), sx = Math.sign(mid[0]);
    s.paint(motor ? C.board : C.black).box([sx * 0.99, 0.37, mid[2]], [0.3, 0.04, w.l - 0.12]);
    s.paint(C.iron).box([sx * 0.86, 0.57, mid[2]], [0.03, 0.38, w.l - 0.16]);
    for (const u of [0.035, w.l - 0.035]) s.paint(c.lamp === 'brass' ? C.brass : C.chrome).tube(w.at(u, 1.25, 0.05), w.at(u, 2.1, 0.05), 0.014, 0.014, 5);
  }
  // the platform's windows on their facets, between posts, and the dash under the sill
  for (let i = 0; i + 1 < F.length; i++) {
    const w = wall(F[i], F[i + 1]), p = 0.04;
    pane(k, w, [0, w.l, c.sill, c.eave], [p, w.l - p, c.sill + 0.01, c.top + 0.01], { frame: C.wood, rise: c.endRise ?? (c.rise && 0.05) });
  }
  strip(s.paint(C.red), dash, c.dash, c.sillFoot);
  for (const h of [c.sillFoot - 0.045, c.sillFoot - 0.075]) strip(s.paint(C.gold), grown(dash, 0.004), h - 0.008, h + 0.008);
  const out = grown(dash, 0.035);
  strip(s.paint(C.white), out, c.sillFoot, c.sill); ledge(s, out, grown(dash, -0.16), c.sill); ledge(s, out, dash, c.sillFoot, false);
  const z = c.body / 2, face = wall([0.7, z], [-0.7, z]);
  if (c.sign !== 'number') roofSign(k, c);
  if (!motor) {
    // a trailer's dash goes down past the floor: the sockets on it, the coupler's frame under it, the number and the plate
    ledge(s.paint(C.black), dash, grown(dash, -0.3), c.dash, false);
    for (const x of [-0.75, 0.75]) s.paint(C.red).box([x, 1.32, z - 0.09], [0.14, 0.15, 0.14]);
    for (const x of [-0.55, 0.55]) s.paint(C.iron).box([x, 0.47, z - 0.4], [0.07, 0.26, 0.07]);
    s.box([0, 0.34, z - 0.4], [1.17, 0.06, 0.07]);
    k.mark('number', face, 0.35, 1.05, 0.97, 1.335, 0.012); k.mark('plate', face, 0.42, 0.98, 1.34, 1.57, 0.07);
    k.mark('plateBack', { l: 1.4, at: (u, h, d = 0) => face.at(1.4 - u, h, d) }, 0.42, 0.98, 1.34, 1.57, 0.068);
    return;
  }
  // the bumper beam
  const [b0, b1] = c.bumper, rim = grown(dash, 0.12);
  strip(s.paint(C.black), rim, b0, b1); ledge(s, rim, grown(dash, -0.02), b1); ledge(s, rim, grown(dash, -0.3), b0, false);
  for (const x of [1, -1]) { // (its ends by the doors)
    const [o, i] = [rim, grown(dash, -0.02)].map((p) => p[x > 0 ? 0 : p.length - 1]), [a, b] = x > 0 ? [o, i] : [i, o];
    s.quad([a[0], b0, a[1]], [b[0], b0, b[1]], [b[0], b1, b[1]], [a[0], b1, a[1]]);
  }
  // the headlight in the dash: its round housing, the lens a lamp
  const L = 1.14, metal = c.lamp === 'brass' ? C.brass : C.chrome;
  s.paint(C.red).turned([0, L, z - 0.03], [0, 0, 1], [[0.215, 0], [0.205, 0.06]], 16, 1);
  s.paint(metal).turned([0, L, z + 0.03], [0, 0, 1], [[0.185, 0], [0.178, 0.05], [0.15, 0.11]], 16, 0);
  s.ring([0, L, z + 0.14], [0, 0, 1], 0.15, 0.125, 16);
  k.lamp('head', [0, L, z + 0.139], 0.127, 0xfff2cf); k.lamp('tail', [0.035, L + 0.04, z + 0.143], 0.03, 0xe03020);
  // the point iron on the dash's right, the socket beside it
  s.paint(C.iron).tube([-0.46, 0.86, z + 0.02], [-0.46, 1.62, z + 0.02], 0.014, 0.014, 5).box([-0.46, 0.9, z + 0.02], [0.07, 0.16, 0.03]);
  s.paint(C.red).box([-0.72, 1.6, z - 0.1], [0.12, 0.13, 0.1]);
  // the lifeguard at the end: two slats across on two hangers
  for (const x of [-0.62, 0.62]) s.paint(C.iron).box([x, 0.4, z - 0.12], [0.05, 0.55, 0.05]);
  s.paint(C.black).box([0, 0.2, z - 0.04], [1.96, 0.07, 0.035]).box([0, 0.12, z + 0.1], [1.96, 0.07, 0.035]);
  for (const x of [-0.62, 0.62]) s.box([x, 0.16, z], [0.04, 0.035, 0.3]);
  k.mark('number', face, 0.35, 1.05, 1.29, 1.655, 0.012); k.mark('plate', face, 0.42, 0.98, 1.64, 1.87, 0.07);
  k.mark('plateBack', { l: 1.4, at: (u, h, d = 0) => face.at(1.4 - u, h, d) }, 0.42, 0.98, 1.64, 1.87, 0.068);
  // the round side lamp at the saloon's corner
  for (const x of [1, -1]) { s.paint(C.black).turned([x * 1.065, 2.2, c.corner - 0.05], [x, 0, 0], [[0.05, 0], [0.045, 0.05]], 8, 0); k.lamp(x > 0 ? 'left' : 'right', [x * 1.116, 2.2, c.corner - 0.05], 0.045, 0xffb040, [x, 0, 0]); }
}
function motorSide(k, c) {
  const s = k.body, x = c.width / 2, zc = c.corner, w = wall([x, -zc], [x, zc]), U = (z) => zc - z;
  // the windows, each with the wall to the middle of the posts beside it
  c.windows.forEach(([a, b], i) => {
    const lo = i ? (c.windows[i - 1][1] + a) / 2 : -zc, hi = i + 1 < c.windows.length ? (b + c.windows[i + 1][0]) / 2 : zc;
    pane(k, w, [U(hi), U(lo), c.sill, c.eave], [U(b), U(a), c.sill, c.top], { frame: c.frame, rise: c.rise });
    if (c.transom && b - a < 0.4) rect(s.paint(c.frame), w, U(b) + 0.045, U(a) - 0.045, c.transom, c.transom + 0.045, -0.018);
  });
  // the sill, the red panels on black, the yellow band, the sole bar
  rect(s.paint(C.white), w, 0, w.l, c.sillFoot, c.sill, 0.025);
  s.quad(w.at(0, c.sill, 0.025), w.at(w.l, c.sill, 0.025), w.at(w.l, c.sill), w.at(0, c.sill));
  rect(s.paint(C.black), w, 0, w.l, c.red, c.sillFoot);
  const cut = [-zc + 0.02, ...c.panels, zc - 0.02];
  for (let i = 0; i < 3; i++) panel(s, w, U(cut[i + 1]) + 0.02, U(cut[i]) - 0.02, c.red + 0.03, c.sillFoot - 0.02);
  rect(s.paint(C.yellow), w, 0, w.l, c.skirt, c.red);
  rect(s.paint(C.black), w, 0.05, w.l - 0.05, c.red - 0.035, c.red - 0.028, 0.004); rect(s, w, 0.05, w.l - 0.05, c.skirt + 0.028, c.skirt + 0.035, 0.004);
  rect(s, w, 0, w.l, c.floor - 0.03, c.skirt, -0.04);
  const m = zc, h = (c.red + c.sillFoot) / 2, P = (c.panels[1] + zc) / 2;
  if (c.text) k.mark('text', w, m - 1.55, m + 1.55, c.skirt + 0.05, c.red - 0.045, 0.008); k.mark('crest', w, m - 0.13, m + 0.13, h - 0.15, h + 0.15, 0.012);
  for (const z of [-P, P]) k.mark('small', w, U(z) - 0.21, U(z) + 0.21, h - 0.09, h + 0.09, 0.01);
  if (c.blind) s.paint(C.canvas).tube([x + 0.05, c.blind, -zc + 0.1], [x + 0.05, c.blind, zc - 0.1], 0.04, 0.04, 6); // (the rolled sun blind)
}
// the roof over an outline [x, z] (half an end's, the side's corner added): up from the eave to the ridge, drawn in to
// `ridge` m from the car's middle; both sides of the end
function roof(s, half, eave, rise, ridge, steps = [0, 0.18, 0.4, 0.68, 1]) {
  const p = round([[half[0][0], 0], ...half]), dz = (z) => Math.min(z, ridge);
  const top = p.map(([x, z]) => [x, z]);
  const inward = ([x, z]) => { const l = Math.hypot(x, z - dz(z)) || 1; return [x * (1 - 0.16 / l), z - (z - dz(z)) * 0.16 / l]; };
  strip(s.paint(C.white), top, eave, eave + 0.06); ledge(s, top, top.map(inward), eave, false);
  s.paint(C.roof);
  sheet(s, steps.map((t) => top.map(([x, z]) => [x * (1 - t), eave + 0.06 + rise * (1 - (1 - t) ** 2), dz(z) + (z - dz(z)) * (1 - t)])));
}
function clerestory(k, c) {
  const { x, z, foot } = c.clerestory, s = k.body, edge = c.height - 0.05, over = 0.165;
  // (half: z from 0) its panes; the end wall
  for (const w of [wall([x, 0], [x, z]), wall([-x, z], [-x, 0])]) {
    const out = w.at(0, 0)[0] > 0;
    rect(s.paint(C.white), w, 0, w.l, foot, edge - 0.17); rect(s, w, 0, w.l, edge - 0.17, edge, -0.012);
    for (const [a, b] of c.clerestory.cut) { const u = out ? [w.l - b, w.l - a] : [a, b]; rect(k.glass, w, ...u, edge - 0.145, edge - 0.035, -0.006); }
  }
  rect(s.paint(C.white), wall([x, z], [-x, z]), 0, 2 * x, foot, edge);
  // the flat top, a little higher along its middle, past the walls all round
  const X = x + over, Z = z + 0.1;
  for (const w of [wall([X, 0], [X, Z]), wall([X, Z], [-X, Z]), wall([-X, Z], [-X, 0])]) rect(s.paint(C.white), w, 0, w.l, edge, edge + 0.025);
  s.paint(C.roof); const a = edge + 0.025, b = c.height;
  s.quad([X, a, Z], [X, a, 0], [0, b, 0], [0, b, Z]).quad([-X, a, 0], [-X, a, Z], [0, b, Z], [0, b, 0]).tri([X, a, Z], [0, b, Z], [-X, a, Z]);
  s.paint(C.white).quad([-X, edge, 0], [X, edge, 0], [X, edge, Z], [-X, edge, Z]);
}
// a wheel's outer face, its tyre and the axle box, for one axle at z
function axle(s, c, z, box) {
  const r = c.wheel / 2;
  for (const x of [-1, 1]) {
    s.paint(C.tyre).tube([x * 0.69, r, z], [x * 0.8, r, z], r, r, 18, 0).ring([x * 0.8, r, z], [x, 0, 0], r, r - 0.07, 18).disc([x * 0.69, r, z], [-x, 0, 0], r + 0.025, 18);
    s.paint(C.iron).turned([x * 0.775, r, z], [x, 0, 0], [[r - 0.07, 0], [r * 0.3, 0.012], [r * 0.3, 0.06]], 12, 1);
    s.paint(C.black).box([x * 0.92, r + 0.02, z], [0.16, box, box * 0.8]);
  }
  s.paint(C.iron).tube([-0.7, r, z], [0.7, r, z], 0.06, 0.06, 6);
}
function motorGear(s, c) {
  const z = c.wheelbase / 2, r = c.wheel / 2;
  axle(s, c, z, 0.3);
  for (const x of [-0.95, 0.95]) {
    // the leaf spring over the box, hung at its ends on coil springs from the frame
    s.paint(C.iron);
    for (const [l, h] of [[1.08, 0.7], [0.82, 0.665], [0.5, 0.63]]) s.box([x, h, z], [0.08, 0.034, l]);
    for (const d of [-0.62, 0.62]) s.tube([x, 0.3, z + d * 1.08], [x, 0.68, z + d * 0.96], 0.055, 0.055, 7).box([x, 0.72, z + d * 0.9], [0.05, 0.1, 0.1]);
    // the frame's bar under the boxes and the guard board over the rail (half: z from 0)
    s.paint(C.black).box([x, 0.29, 1.2], [0.05, 0.07, 2.4]).box([x * 1.05, 0.14, 1.32], [0.045, 0.17, 2.64], 'z-');
    s.box([x * 1.03, 0.23, 2.86], [0.05, 0.16, 0.5]); s.box([x * 0.95, 0.56, 0.34], [0.14, 0.3, 0.5]); s.box([x * 0.95, 0.56, 0.95], [0.03, 0.42, 0.05]);
  }
  s.box([0, r + 0.04, z - 0.5], [1.1, 0.42, 0.55]);                          // the motor by its axle
  s.box([0, c.floor - 0.08, 2.15], [1.9, 0.1, 4.3], 'z-').box([0, 0.55, 4.25], [1.1, 0.2, 0.5]); // the frame, the end's beam
}
function trailerSide(k, c) {
  const s = k.body, x = c.width / 2, w = wall([x, -c.corner], [x, c.corner]), U = (z) => c.corner - z, D = c.doors;
  // the four leaves in the middle, the post between the pairs
  const leaf = [[-1.02, -0.53], [-0.53, -0.04], [0.04, 0.53], [0.53, 1.02]];
  rect(s.paint(C.white), w, U(D), U(-D), c.eave - 0.05, c.eave); for (const [a, b] of [[-D, -1.02], [-0.04, 0.04], [1.02, D]]) rect(s, w, U(b), U(a), c.floor + 0.02, c.eave - 0.05);
  for (const [z, way] of [[-1.02, -1], [0.04, -1], [-0.04, 1], [1.02, 1]]) cheek(s, w, U(z), c.floor + 0.02, c.eave - 0.05, way);
  const inside = { ...w, at: (a, h, d = 0) => w.at(a, h, d - 0.02) };
  for (const [a, b] of leaf) {
    rect(s.paint(C.white), inside, U(b), U(a), c.floor + 0.02, c.sill - 0.02);
    pane(k, inside, [U(b), U(a), c.sill - 0.02, c.eave - 0.05], [U(b) + 0.1, U(a) - 0.1, c.sill, c.eave - 0.14]);
    panel(s, inside, U(b) + 0.09, U(a) - 0.09, c.floor + 0.12, c.sill - 0.13);
  }
  for (const z of [-0.06, 0.06, -D, D]) s.paint(C.chrome).tube(w.at(U(z), 0.95, 0.05), w.at(U(z), 1.95, 0.05), 0.014, 0.014, 5);
  rect(s.paint(C.black), w, U(D), U(-D), c.low + 0.02, c.floor + 0.02, -0.03);
  for (const e of [-1, 1]) {
    const u = (a, b) => { const p = [U(a * e), U(b * e)]; return [Math.min(...p), Math.max(...p)]; };
    pane(k, w, [...u(D, 2.53), c.sill, c.eave], [...u(...c.windows[0]), c.sill, c.top]);
    pane(k, w, [...u(2.53, c.corner), c.sill, c.eave], [...u(...c.windows[1]), c.sill, c.top]);
    rect(s.paint(C.white), w, ...u(D, c.corner), c.sillFoot, c.sill + 0.003, 0.012);
    rect(s.paint(C.black), w, ...u(D, c.corner), c.yellow, c.sillFoot);
    panel(s, w, ...u(D + 0.02, c.corner - 0.03), c.red + 0.01, c.sillFoot - 0.02);
    // the yellow skirt, cut out over the wheel and lower beside the door
    s.paint(C.yellow);
    const foot = [[D, c.low], [1.35, c.low], [1.505, c.arch], [2.12, c.arch], [2.32, c.skirt], [c.corner - 0.02, c.skirt]];
    for (let i = 0; i + 1 < foot.length; i++) {
      const [a, b] = e > 0 ? [foot[i + 1], foot[i]] : [foot[i], foot[i + 1]];
      s.quad(w.at(U(a[0] * e), a[1]), w.at(U(b[0] * e), b[1]), w.at(U(b[0] * e), c.yellow), w.at(U(a[0] * e), c.yellow));
    }
  }
  const h = (c.red + c.sillFoot) / 2, half = (D + c.corner) / 2;
  k.mark('crest', w, U(D + 0.75) - 0.12, U(D + 0.75) + 0.12, h - 0.13, h + 0.13, 0.012); k.mark('small', w, U(-half) - 0.2, U(-half) + 0.2, h - 0.085, h + 0.085, 0.01);
}
function trailerEnd(k, c) {
  const s = k.body, F = round(c.facets), z = c.body / 2;
  for (const i of [0, 2]) { // the sides, drawn in towards the end
    const w = wall(F[i], F[i + 1]);
    pane(k, w, [0, w.l, c.sill, c.eave], [i ? 0.1 : 0.09, w.l - (i ? 0.09 : 0.1), c.sill, c.top]);
    rect(s.paint(C.white), w, 0, w.l, c.sillFoot, c.sill + 0.003, 0.012); rect(s.paint(C.black), w, 0, w.l, c.yellow, c.sillFoot);
    panel(s, w, 0.03, w.l - 0.03, c.red + 0.01, c.sillFoot - 0.02); rect(s.paint(C.yellow), w, 0.03, w.l - 0.03, c.skirt, c.yellow); rect(s.paint(C.black), w, 0, w.l, c.skirt - 0.01, c.yellow, -0.006);
  }
  const w = wall(F[1], F[2]);
  pane(k, w, [0, w.l, c.sill, c.eave], [0.1, w.l - 0.1, c.sill + 0.01, c.top]);
  rect(s.paint(C.white), w, 0, w.l, c.sillFoot, c.sill + 0.003, 0.012); rect(s.paint(C.red), w, 0, w.l, 0.62, c.sillFoot);
  rect(s, w, 0, 0.4, c.skirt, 0.62); rect(s, w, w.l - 0.4, w.l, c.skirt, 0.62); lining(s, w, 0, w.l, 0.62, c.sillFoot);
  // the lamp box with its red spot on the roof's corner, the socket, the plate and the number
  s.paint(C.black).box([0.5, 2.92, z - 0.3], [0.36, 0.36, 0.34]);
  k.mark('spot', wall([0.68, z - 0.13], [0.32, z - 0.13]), 0, 0.36, 2.74, 3.1, 0.004);
  k.lamp('tail', [0.5, 2.92, z - 0.124], 0.055, 0xe03020);
  s.paint(C.red).box([0.66, 1.5, z + 0.03], [0.12, 0.1, 0.1]);
  k.mark('number', w, w.l / 2 - 0.33, w.l / 2 + 0.33, 0.92, 1.265, 0.01); k.mark('plate', w, w.l / 2 - 0.28, w.l / 2 + 0.28, 1.27, 1.5, 0.05);
  s.paint(C.black).box([0, 0.32, 4.2], [1.3, 0.14, 1.9]); rect(s, w, 0.12, w.l - 0.12, 0.39, 0.66, -0.3); // (behind the coupler's opening)
  // the roof's ventilators
  s.paint(C.white);
  for (const v of [3.78, 2.2]) s.turned([0, 2.86, v], [0, 1, 0], v > 3 ? [[0.16, 0], [0.16, 0.18]] : [[0.05, 0], [0.12, 0.1], [0.1, 0.17]], 8, 1);
}
// 723's: a leaf spring over each box, the guard boards along the rails, the frame (half: z from 0)
function smallGear(s, c) {
  const z = c.wheelbase / 2;
  axle(s, c, z, 0.2);
  for (const x of [-0.93, 0.93]) {
    s.paint(C.iron).box([x, 0.5, z], [0.08, 0.034, 1.1]).box([x, 0.465, z], [0.08, 0.034, 0.7]).box([x * 0.98, 0.56, 0.45], [0.05, 0.2, 0.05]);
    s.paint(C.black).box([x * 1.04, 0.13, 0.95], [0.045, 0.16, 1.9], 'z-');
  }
  s.box([0, c.floor - 0.1, 1.5], [1.9, 0.12, 3.0], 'z-').box([0, 0.34, 0.4], [1.1, 0.14, 0.8], 'z-');
}
function trailerGear(s, c) {
  axle(s, c, c.wheelbase / 2, 0.2);
  for (const x of [-0.93, 0.93]) s.paint(C.black).box([x, 0.12, c.wheelbase / 2 + 0.1], [0.045, 0.11, 1.25]).box([x, 0.46, c.wheelbase / 2], [0.07, 0.05, 0.8]);
  s.box([0, 0.3, c.wheelbase / 2 + 0.05], [1.3, 0.16, 2.6]);
}

// ---- the lettering: one small sheet per car and line, drawn in the browser's own serif face
const ATLAS = { w: 512, h: 256, text: [0, 0, 512, 40], number: [0, 44, 160, 84], small: [168, 44, 104, 44], plate: [280, 44, 200, 84], plateBack: [488, 44, 20, 20], box: [0, 136, 96, 96], crest: [104, 136, 96, 112], spot: [208, 136, 96, 96] };
function atlas(id, line, last) {
  const cv = document.createElement('canvas'), c = CARS[id]; cv.width = ATLAS.w; cv.height = ATLAS.h;
  const g = cv.getContext('2d'); g.textAlign = 'center'; g.textBaseline = 'middle';
  const put = (key, text, font, fill, edge, dx = 0, dy = 0) => {
    const [x, y, w, h] = ATLAS[key]; g.font = font; g.lineJoin = 'round';
    if (edge) { g.strokeStyle = edge; g.lineWidth = 4; g.strokeText(text, x + w / 2 + 2 + dx, y + h / 2 + 2 + dy, w - 10); }
    g.fillStyle = fill; g.fillText(text, x + w / 2 + dx, y + h / 2 + dy, w - 10);
  };
  const fill = (key, colour, r = 0) => { g.fillStyle = colour; g.beginPath(); g.roundRect(...ATLAS[key], r); g.fill(); };
  if (c.text) put('text', c.text, 'bold 29px "Times New Roman", serif', '#8a6a3c', null);
  put('number', c.number, 'bold 74px "Times New Roman", serif', '#c9a65a', '#1b1512'); put('small', c.number, 'bold 38px "Times New Roman", serif', '#c9a65a', '#1b1512');
  fill('plate', '#1a1a1a', 10); g.fillStyle = '#f4f2ea'; g.beginPath(); g.roundRect(283, 47, 194, 78, 8); g.fill();
  put('plate', line, 'bold 52px Arial, sans-serif', '#141414', null, -62); put('plate', last, 'bold 21px Arial, sans-serif', '#141414', null, 34, 14); put('plate', 'okružní jízda', '15px Arial, sans-serif', '#141414', null, 34, -18);
  fill('plateBack', '#8b8b88'); fill('box', '#161616'); put('box', line, 'bold 66px Arial, sans-serif', '#f4f2ea', null, 0, 4);
  fill('spot', '#161616'); g.fillStyle = '#f4f2ea'; g.fillRect(214, 142, 84, 84); g.fillStyle = '#c8281e'; g.beginPath(); g.arc(256, 184, 15, 0, 7); g.fill();
  // (the city's arms as a plain dark shield: the lettering and the crests are not copied)
  const [x, y] = ATLAS.crest; g.fillStyle = '#2a2320'; g.beginPath(); g.moveTo(x + 14, y + 12); g.lineTo(x + 82, y + 12); g.lineTo(x + 82, y + 62); g.quadraticCurveTo(x + 78, y + 90, x + 48, y + 104); g.quadraticCurveTo(x + 18, y + 90, x + 14, y + 62); g.fill();
  g.strokeStyle = '#a8864a'; g.lineWidth = 4; g.stroke();
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  return t;
}
class Kit {
  constructor() { this.body = new Solid(); this.glass = new Solid(); this.glass.paint(0xffffff); this.lamps = []; this.marks = []; }
  lamp(fn, at, r, colour, dir = [0, 0, 1]) { this.lamps.push({ fn, at, r, colour, dir }); }
  mark(key, w, u0, u1, h0, h1, d) { this.marks.push({ key, p: [w.at(u0, h0, d), w.at(u1, h0, d), w.at(u1, h1, d), w.at(u0, h1, d)] }); }
}
// a kit's parts added to a car: as they stand, and turned half round (`twice`): an end's functions are then the rear's
function add(car, k, twice = true) {
  for (const turn of twice ? [1, -1] : [1]) {
    for (const name of ['body', 'glass']) {
      const a = car[name], b = k[name], i0 = a.pos.length / 3;
      for (let i = 0; i < b.pos.length; i += 3) { a.pos.push(b.pos[i] * turn, b.pos[i + 1], b.pos[i + 2] * turn); a.nor.push(b.nor[i] * turn, b.nor[i + 1], b.nor[i + 2] * turn); }
      for (const v of b.col) a.col.push(v);
      for (const v of b.idx) a.idx.push(v + i0);
    }
    const flip = ([x, y, z]) => [x * turn, y, z * turn];
    for (const l of k.lamps) car.lamps.push({ ...l, fn: ['left', 'right'].includes(l.fn) ? (turn > 0 ? l.fn : l.fn === 'left' ? 'right' : 'left') : `${l.fn}${turn > 0 ? '1' : '2'}`, at: flip(l.at), dir: flip(l.dir) });
    for (const m of k.marks) car.marks.push({ key: m.key, p: m.p.map(flip) });
  }
}
function lampShape(list) {
  const s = new Solid(), parts = [];
  for (const l of list) { const start = s.pos.length / 3; s.paint(l.colour).disc(l.at, l.dir, l.r, 12); parts.push({ fn: l.fn, start, count: s.pos.length / 3 - start }); }
  const g = new THREE.BufferGeometry();
  for (const [name, a] of [['position', s.pos], ['normal', s.nor], ['color', s.col]]) g.setAttribute(name, new THREE.Float32BufferAttribute(a, 3));
  g.setIndex(s.idx); g.userData.lamps = parts;
  return g;
}
function markShape(list) {
  const pos = [], uv = [], nor = [], idx = [], a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  list.forEach(({ key, p }, i) => {
    const [x, y, w, h] = ATLAS[key], n = a.set(...p[1]).sub(c.set(...p[0])).cross(b.set(...p[3]).sub(c)).normalize();
    for (const q of p) { pos.push(...q); nor.push(n.x, n.y, n.z); }
    const u0 = x / ATLAS.w, u1 = (x + w) / ATLAS.w, v0 = 1 - (y + h) / ATLAS.h, v1 = 1 - y / ATLAS.h;
    uv.push(u0, v0, u1, v0, u1, v1, u0, v1); idx.push(4 * i, 4 * i + 1, 4 * i + 2, 4 * i, 4 * i + 2, 4 * i + 3);
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  return g;
}

function buildNear(id) {
  const c = CARS[id], car = new Kit(), side = new Kit(), end = new Kit(), once = new Kit();
  if (platforms(c)) {
    motorSide(side, c); motorEnd(end, c); (c.kind === 'motor' ? motorGear : smallGear)(end.body, c); clerestory(end, c);
    const dash = dashLine(c), tip = grown(round(dash), 0.1).slice(1, dash.length);
    roof(end.body, [[c.width / 2 + 0.07, c.corner], [c.width / 2 + 0.06, dash[0][1]], ...tip], c.eave, c.crown, c.corner - 0.3);
  }
  if (c.kind === 'motor') {
    // on the roof once: the collector's base on its two beams, the box of the new electrics at one end
    const s = once.body, h = c.height;
    s.paint(C.white).box([0, h + 0.05, 0], [1.0, 0.07, 0.14]); for (const x of [-0.42, 0.42]) s.paint(C.strip).box([x, h + 0.12, 0], [0.09, 0.07, 1.95]);
    s.paint(C.collector).box([0, h + 0.17, 0.35], [0.95, 0.06, 0.07]).box([0, h + 0.17, -0.35], [0.95, 0.06, 0.07]);
    if (c.sign === 'number') roofSign(once, c);
    const lift = c.eave + c.crown - 3.01;
    s.paint(C.white).box([0.1, 3.1 + lift, -3.4], [0.62, 0.32, 0.5]).box([0.1, 3.03 + lift, -3.8], [0.4, 0.14, 0.26]);
  } else if (!platforms(c)) {
    trailerSide(side, c); trailerEnd(end, c); trailerGear(end.body, c);
    const o = c.width / 2 + 0.05;
    roof(end.body, [[o, c.corner], [0.975, 4.6], [0.84, 5.2], [0.7, 5.29], [0, 5.32]], c.eave, c.height - c.eave - 0.06, c.corner + 0.1, [0, 0.12, 0.3, 0.55, 0.8, 1]);
    once.body.paint(C.black).box([0, 0.27, 0], [1.9, 0.18, 2.3]);
  }
  add(car, side); add(car, end); add(car, once, false);
  return { body: car.body.geometry(`historic:${id}/near`), glass: car.glass.geometry(`historic:${id}/glass`), lamps: lampShape(car.lamps), marks: markShape(car.marks) };
}
// far off: the outline with its bands of colour, the windows as dark panels between the posts, no wheels' detail
function buildFar(id) {
  const c = CARS[id], s = new Solid(), motor = platforms(c), x = c.width / 2, k = new Kit();
  const half = c.facets, line = round(half), yellow = motor ? c.red : c.yellow, glass = 0x23282b;
  for (let i = 0; i + 1 < line.length; i++) {
    const w = wall(line[i], line[i + 1]), door = motor && (i === 0 || i === line.length - 2);
    rect(k.body.paint(motor || i === 1 ? C.red : C.yellow), w, 0, w.l, motor ? c.dash : c.skirt, yellow);
    rect(k.body.paint(C.red), w, 0, w.l, yellow, c.sillFoot); rect(k.body.paint(C.white), w, 0, w.l, c.sillFoot, c.eave + 0.06);
    if (door) rect(k.body.paint(C.white), w, 0, 0.12, yellow, c.sillFoot, 0.01);
    rect(k.body.paint(glass), w, 0.09, w.l - 0.09, c.sill, c.top, 0.012);
  }
  const w = wall([x, -c.corner], [x, c.corner]), U = (z) => c.corner - z, side = new Kit();
  rect(side.body.paint(C.yellow), w, 0, w.l, c.skirt, yellow); rect(side.body.paint(C.red), w, 0, w.l, yellow, c.sillFoot); rect(side.body.paint(C.white), w, 0, w.l, c.sillFoot, c.eave + 0.06);
  for (const [a, b] of motor ? c.windows : [...c.windows, ...c.windows.map(([p, q]) => [-q, -p]), [-0.95, -0.1], [0.1, 0.95]]) rect(side.body.paint(glass), w, U(b), U(a), c.sill, c.top, 0.012);
  if (!motor) rect(side.body.paint(C.white), w, U(c.doors), U(-c.doors), c.floor, c.sillFoot, 0.01);
  const o = x + 0.06, tip = c.body / 2 + 0.1; // (the roof's end: over every facet)
  const eaves = round([[o, 0], [o, c.corner], ...(motor ? grown(round(half.slice(1)), 0.08).slice(0, half.length - 1) : [[half[1][0] + 0.12, tip - 0.1], [0, tip]])]);
  sheet(k.body.paint(C.roof), [0, 0.35, 1].map((t) => eaves.map(([a, z]) => {
    const r = Math.min(z, c.corner); return [a * (1 - t), c.eave + 0.06 + (motor ? c.crown : c.height - c.eave - 0.06) * (1 - (1 - t) ** 2), r + (z - r) * (1 - t)]; })));
  if (motor) {
    const b = k.body, { x: X, z, foot } = c.clerestory;
    b.paint(C.roof).box([0, (foot + c.height) / 2, z / 2 + 0.05], [2 * X + 0.28, c.height - foot, z + 0.1], 'z-y-');
    if (c.kind === 'motor') b.paint(C.black).box([0, 0.52, 3.85], [1.3, 0.54, 1.7], 'z-y+');
  }
  const [low, high] = motor ? [0.125, c.skirt + 0.02] : [0.25, 0.65], long = c.corner > 2.5 ? 3 : 1.9; // (up behind the skirt)
  k.body.paint(C.black).box([0, (low + high) / 2, long / 2], [1.7, high - low, long], 'z-y+');
  const car = new Kit(); add(car, k); add(car, side);
  s.pos = car.body.pos; s.nor = car.body.nor; s.col = car.body.col; s.idx = car.body.idx;
  return s.geometry(`historic:${id}/far`);
}
const SHAPES = new Map();
export function shape(id, level = 'near') {
  const key = `${id}/${level}`;
  if (!SHAPES.has(key)) {
    const made = level === 'far' ? { body: buildFar(id) } : buildNear(id);
    for (const g of Object.values(made)) g.userData.shared = true; // (kept: src/models.js disposeModel)
    SHAPES.set(key, made);
  }
  return SHAPES.get(key);
}
// the shapes of these cars, one a turn of the page's loop, so that no frame waits for more than one
export async function prepare(ids) {
  for (const id of ids) for (const level of ['far', 'near']) if (!SHAPES.has(`${id}/${level}`)) { await new Promise((r) => setTimeout(r)); shape(id, level); }
}

// ---- the bars that move: the collector's rhombus and the couplers' drawbars, an instance each of a six-sided unit bar
const PANTO = { x: 0.42, base: 0.35, lower: 1.38, upper: 1.95, tip: 0.06 }; // m, on the side photos of 2026-12-19 and 12-06
export const COLLECTOR = { down: 0.55, up: 3.2 }; // the strips' top over the frame's pivots
let unitBar = null;
function bar() {
  if (!unitBar) { unitBar = new THREE.CylinderGeometry(1, 1, 1, 6, 1, true).toNonIndexed(); unitBar.deleteAttribute('uv'); unitBar.computeVertexNormals(); unitBar.userData.shared = true; }
  return unitBar;
}
const foot = (c) => c.height + 0.17;
export const collectorTop = (id, wire) => { const h = foot(CARS[id]); return h + THREE.MathUtils.clamp(wire - h, COLLECTOR.down, COLLECTOR.up); };
// the collector's bars with its strips' top at `wire` over the rail: [from, to, radius, colour]
function collectorBars(id, wire) {
  const h = foot(CARS[id]), rise = collectorTop(id, wire) - h - 0.03, { x: X, base, lower, upper, tip } = PANTO, out = [];
  // the knee: `lower` from the base's pivot, `upper` from the head's
  const dz = tip - base, d = Math.hypot(dz, rise), a = (lower ** 2 - upper ** 2 + d ** 2) / (2 * d), e = Math.sqrt(Math.max(0, lower ** 2 - a ** 2));
  const kz = base + (dz * a + rise * e) / d, ky = (rise * a - dz * e) / d;
  for (const s of [-1, 1]) {
    for (const x of [-X, X]) out.push([[x * 0.6, h, s * base], [x, h + ky, s * kz], 0.034, C.collector], [[x, h + ky, s * kz], [x * 0.75, h + rise, s * tip], 0.016, C.collector]);
    out.push([[-X, h + ky, s * kz], [X, h + ky, s * kz], 0.026, C.collector]);
    // the strips and their horns
    out.push([[-0.55, h + rise + 0.01, s * 0.17], [0.55, h + rise + 0.01, s * 0.17], 0.02, C.strip]);
    for (const x of [-1, 1]) out.push([[x * 0.55, h + rise + 0.01, s * 0.17], [x * 0.82, h + rise - 0.16, s * 0.17], 0.016, C.strip]);
  }
  out.push([[-0.35, h + rise - 0.03, 0], [0.35, h + rise - 0.03, 0], 0.05, C.strip]);
  return out;
}
const HEAD = 0.3; // m: the coupler's head at the drawbar's end
// a coupler's drawbar and head from its pin along `dir` (a unit vector), or straight ahead
function couplerBars(id, end, dir) {
  const z = CARS[id].length / 2 - PIN, u = dir ?? [0, 0, end], at = (d) => [u[0] * d, PIN_Y + u[1] * d, end * z + u[2] * d];
  return [[at(-0.1), at(PIN - HEAD), 0.045, C.iron], [at(PIN - HEAD), at(PIN), 0.1, C.black]];
}
const M = new THREE.Matrix4(), Y = new THREE.Vector3(), Zv = new THREE.Vector3(), Xv = new THREE.Vector3(), A = new THREE.Vector3(), B = new THREE.Vector3(), colour = new THREE.Color();
function setBars(mesh, from, bars) {
  bars.forEach(([a, b, r, c], i) => {
    A.set(...a); B.set(...b); Y.subVectors(B, A); const l = Y.length(); Y.divideScalar(l);
    Zv.set(Math.abs(Y.y) > 0.9 ? 1 : 0, Math.abs(Y.y) > 0.9 ? 0 : 1, 0).addScaledVector(Y, -(Math.abs(Y.y) > 0.9 ? Y.x : Y.y)).normalize(); Xv.crossVectors(Y, Zv);
    mesh.setMatrixAt(from + i, M.makeBasis(Xv.multiplyScalar(r), Y.multiplyScalar(l), Zv.multiplyScalar(r)).setPosition(A.add(B).multiplyScalar(0.5)));
    mesh.setColorAt(from + i, colour.set(c));
  });
  mesh.instanceMatrix.needsUpdate = true;
}

// ---- a car and a set
const WARM = 0xffc56e;
export function makeCar(id, { line = '42', last = 'Dlabačov' } = {}) {
  const c = CARS[id], P = shape(id), group = new THREE.Group(), near = new THREE.Group();
  group.name = `historic:${id}`; group.rotation.order = 'YXZ';
  const paint = new THREE.MeshLambertMaterial({ vertexColors: true }), glass = new THREE.MeshLambertMaterial({ color: 0x20272b, emissive: WARM, emissiveIntensity: 0 });
  const mesh = (g, m, name, into = near) => { const o = new THREE.Mesh(g, m); o.name = name; into.add(o); return o; };
  mesh(P.body, paint, 'body'); mesh(P.glass, glass, 'glass');
  const lamps = carLamps(P.lamps); mesh(lamps.geo, new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false }), 'lamps');
  mesh(P.marks, new THREE.MeshLambertMaterial({ map: atlas(id, line, last), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 }), 'lettering');
  const n = c.kind === 'motor' ? collectorBars(id, 5.34).length : 0, bars = new THREE.InstancedMesh(bar(), new THREE.MeshLambertMaterial(), n + 4);
  bars.name = 'bars'; bars.frustumCulled = false; near.add(bars);
  const far = mesh(shape(id, 'far').body, paint, 'far', group); far.visible = false; group.add(near);
  Object.assign(group.userData, { id, near, far, lamps, glass, bars, collectorBars: n, wire: null, level: 'near' });
  for (const e of [1, -1]) setBars(bars, n + (e > 0 ? 0 : 2), couplerBars(id, e, null));
  poseCar(group, { wire: 5.34 });
  return group;
}
// What a car shows, each only when it changes: the collector on the wire `wire` m over the rail; the lamps: `head` and
// `tail` the end they show at (1 ahead, -1 behind, 0 none), `lit` the saloon's light and the sign (by night), the side
// lamps `left` and `right`
export function poseCar(car, { wire, head, tail, lit, left, right } = {}) {
  const u = car.userData, w = (u.want ||= { head: 0, tail: 0, lit: false, left: false, right: false });
  for (const [k, v] of Object.entries({ head, tail, lit, left, right })) if (v !== undefined) w[k] = v;
  if (u.collectorBars && wire !== undefined && Math.abs(wire - (u.wire ?? 0)) > 1e-3) { u.wire = wire; setBars(u.bars, 0, collectorBars(u.id, wire)); }
  setLamps(u.lamps, { head1: w.head > 0, head2: w.head < 0, tail1: w.tail > 0, tail2: w.tail < 0, sign1: w.lit, sign2: w.lit, left: w.left, right: w.right });
  u.glass.emissiveIntensity = w.lit ? 0.75 : 0;
}
// near or far by the pixels a metre takes at the car's distance
export function detailCar(car, pxPerM) {
  const u = car.userData, level = pxPerM < SWITCH ? 'far' : 'near';
  if (level !== u.level) { u.level = level; u.near.visible = level === 'near'; u.far.visible = level === 'far'; }
}
export function disposeCar(car) {
  const u = car.userData; u.lamps.geo.dispose(); u.bars.dispose();
  car.traverse((o) => { if (o.material) { o.material.map?.dispose(); o.material.dispose(); } });
  car.removeFromParent();
}

// Coupled cars on the track, the first's front coupler face at sFront: src/consist.js hangConsist for cars that are not
// alike. Each next car stands where its front pin is the coupled drawbars' length from the pin ahead. The poses, front to
// rear; with `cars` (makeCar's groups) they and their drawbars are set.
const pinned = (t, p, end) => { // a car's pin in the route's coordinates [x, y, height] from its pose
  const d = end * (t.length / 2 - PIN), c = Math.cos(p.pitch);
  return [p.p[0] + Math.sin(p.yaw) * c * d, p.p[1] - Math.cos(p.yaw) * c * d, p.p[2] + Math.sin(p.pitch) * d];
};
const LINK = 2 * PIN - OVERLAP;
export function hangUnits(ids, sFront, at, cars = null) {
  const poses = [];
  let front = sFront;
  ids.forEach((id, k) => {
    const t = TYPES[id];
    let p = placeUnit(t, front, at).sections[0];
    if (k) {
      const a = pinned(TYPES[ids[k - 1]], poses[k - 1], -1);
      for (let i = 0; i < 6; i++) {
        const b = pinned(t, p, 1), err = Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) - LINK;
        if (Math.abs(err) < 1e-4) break;
        front += err; p = placeUnit(t, front, at).sections[0];
      }
    }
    poses.push(p); p.front = front;
    front -= t.length - OVERLAP;
  });
  if (cars) {
    cars.forEach((car, k) => { poseSection(car, poses[k]); car.updateMatrix(); });
    const q = new THREE.Quaternion(), pin = (k, end) => new THREE.Vector3(0, PIN_Y, end * (TYPES[ids[k]].length / 2 - PIN)).applyMatrix4(cars[k].matrix);
    for (let k = 0; k + 1 < cars.length; k++) {
      const d = pin(k + 1, 1).sub(pin(k, -1)).normalize(), into = (car, v) => v.applyQuaternion(q.copy(car.quaternion).invert()).toArray();
      const u = cars[k].userData, v = cars[k + 1].userData;
      setBars(u.bars, u.collectorBars + 2, couplerBars(ids[k], -1, into(cars[k], d.clone()))); setBars(v.bars, v.collectorBars, couplerBars(ids[k + 1], 1, into(cars[k + 1], d.clone().negate())));
    }
  }
  return poses;
}
