// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's modern trams drawn alone (#1520), for tools/tram_models.py and tools/test_tram_models.py: sheets from
// fixed cameras by day and by night, the geometries' measures, their pose on a curve. Nothing of the game loads but the
// modules shown (src/tramTypes.js, src/cityTramTypes.js), on a track made here.
import * as THREE from 'three';
import { hardware, loadSignFont, LAYER, BAND, STRIDE } from '/src/passengerSigns.js';
import { signCalls } from '/src/cityRun.js';
import { SHAPES } from '/src/tramShapes.js';
import { build, buildSteps, bonesOf, collectorPose, digitBits, halfWidth, noseAt } from '/src/tramTypes.js';
import { TramTypes, assignTypes, OVER } from '/src/cityTramTypes.js';
import { gearProblems, gearOf } from '/src/articulated.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
// the types' keys
export const types = () => Object.keys(SHAPES);
export const shapes = () => Object.fromEntries(Object.values(SHAPES).map((T) => [T.id, { name: T.name, length: T.length, width: T.body.width, height: T.body.height, wheel: T.bogie.wheel,
  sections: T.gear.sections.map((s) => [s.from, s.to]), joints: T.gear.joints.map((j) => j.at), bogies: gearOf(T.gear).bogies.map((b) => [b.centre, b.wheelbase, b.turn]),
  doors: T.doors.filter((d) => d.side === 'R').length, problems: gearProblems(T.gear), over: OVER[T.id] }]));

// a track heading north (route y up) from s = 0, straight or a left curve of radius R from there
const straight = (s) => [0, s, 0, 0];
const curve = (R) => (s) => (s <= 0 ? [0, s, 0, 0] : [-R + R * Math.cos(s / R), R * Math.sin(s / R), 0, 0]);

async function stage(w, h) {
  const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  r.setSize(w, h);
  const scene = new THREE.Scene(), T = new TramTypes({ lines: {}, depots: {}, all: {} }, scene);
  await T.build();
  await loadSignFont();
  // (the city's page's lights, and as there no tone mapping: src/cityMain.js)
  const sun = new THREE.DirectionalLight(0xfff1dc, 1.6), sky = new THREE.HemisphereLight(0xdfe9f5, 0x6b6a5c, 1.6);
  sun.position.set(-300, 500, 200);
  scene.add(sun, sky);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 400).rotateX(-Math.PI / 2), new THREE.MeshLambertMaterial({ color: 0x8b8880 }));
  ground.position.y = -0.02;
  scene.add(ground);
  const light = (night) => { sun.intensity = night ? 0.05 : 1.6; sky.intensity = night ? 0.16 : 1.6; scene.background = new THREE.Color(night ? 0x0d1220 : 0xc4ccd2); T.night(night ? 1 : 0); };
  light(false);
  return { r, scene, T, light };
}
// a tram put on the stage: its front at s
function put(st, id, s, at, { line = '17', layout, door = 0, braking = false, indicate = null, behind = 0 } = {}) {
  const v = { line, run: 1, digit: 1 };
  st.T.kinds.set(v, { type: id, why: 'the sheet' });
  const node = st.T.model(v, layout), n = { model: node, R: { length: 1e4 }, doorU: door, collector: 5.34 };
  st.T.show(node, true); st.T.sign(node, line, '');
  st.T.pose(n, s, (q) => { const p = at(q); return [p[0] + behind, p[1], p[2], p[3]]; }, { braking, indicate }, 0.1);
  return n;
}
// one picture into a canvas at (x, y): `cam` an array [eye, target, fov] or { side: 1 | -1, len } (orthographic)
function shot(st, g, cam, x, y, w, h, far = null) {
  const { r, scene, T } = st;
  let c;
  if (Array.isArray(cam)) { c = new THREE.PerspectiveCamera(cam[2] || 35, w / h, 0.3, 500); c.position.copy(cam[0]); c.up.set(0, 1, 0); if (cam[3]) c.up.copy(cam[3]); c.lookAt(cam[1]); } else {
    const L = cam.len / 2 + 0.6, H = (2 * L * h) / w;
    c = new THREE.OrthographicCamera(-L, L, H - 0.35, -0.35, 0.1, 100);
    c.position.set(cam.side * 40, 0, -cam.mid); c.lookAt(0, 0, -cam.mid);
  }
  r.setSize(w, h);
  T.sync({ position: far ? V(5000, 0, 0) : V(0, 0, 0) }, far ? 1 : 1e6);
  T.next = null;
  scene.updateMatrixWorld(true); c.updateMatrixWorld(true);
  r.render(scene, c);
  g.drawImage(r.domElement, x, y);
}
const canvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); return [c, g]; };

// the four views' cameras round a tram whose front is at s = 0 heading north (its front toward -z here)
const views = (L) => ({ front: [V(6.5, 2.4, -9), V(-0.2, 1.7, 3.5), 38], frontL: [V(-6.5, 2.4, -9), V(0.2, 1.7, 3.5), 38], rear: [V(6.5, 2.4, L + 9), V(-0.2, 1.7, L - 3.5), 38], head: [V(0, 1.9, -9), V(0, 1.75, 0), 26], tail: [V(0, 1.9, L + 9), V(0, 1.75, L), 26],
  roof: [V(-9, 11, L * 0.15), V(0, 2, L * 0.35), 60] });

// A type's sheet, 1800 px wide: both sides to scale, by day and by night the quarters and ends, the far level
export async function sheet(id) {
  const T = SHAPES[id], st = await stage(900, 560), W = 1800, hs = 330, hp = 420, [c, g] = canvas(W, hs * 4 + hp * 3), C = views(T.length), mid = -T.length / 2;
  const n = put(st, id, 0, straight), side = (s) => ({ side: s, len: T.length, mid });
  shot(st, g, side(1), 0, 0, W, hs); shot(st, g, side(-1), 0, hs, W, hs);
  shot(st, g, side(1), 0, hs * 2, W, hs, true);
  st.T.pose(Object.assign(n, { doorU: 1 }), 0, straight, { braking: true, indicate: 'right' }, 0.1);
  shot(st, g, side(1), 0, hs * 3, W, hs);
  st.T.pose(Object.assign(n, { doorU: 0 }), 0, straight, { braking: false, indicate: null }, 0.1);
  [['front', 0], ['head', 600], ['rear', 1200]].forEach(([k, x]) => shot(st, g, C[k], x, hs * 4, 600, hp));
  st.T.pose(Object.assign(n, { doorU: 1 }), 0, straight, { braking: true, indicate: 'right' }, 0.1);
  [['frontL', 0], ['roof', 600], ['tail', 1200]].forEach(([k, x]) => shot(st, g, C[k], x, hs * 4 + hp, 600, hp));
  st.light(true);
  [['front', 0], ['head', 600], ['rear', 1200]].forEach(([k, x]) => shot(st, g, C[k], x, hs * 4 + hp * 2, 600, hp));
  st.r.dispose();
  return c.toDataURL('image/jpeg', 0.9);
}
// the four types on a curve of radius R: from above and from the inside, near and far
export async function curveSheet(R = 20) {
  const st = await stage(900, 560), [c, g] = canvas(1800, 4 * 440), at = curve(R);
  const rail = (o) => { const p = []; for (let s = -30; s < R * Math.PI; s += 0.5) { const [x, y] = at(s), [x1, y1] = at(s + 0.01), l = Math.hypot(x1 - x, y1 - y); p.push(V(x + (y1 - y) / l * o, 0.01, -(y - (x1 - x) / l * o))); } return new THREE.Line(new THREE.BufferGeometry().setFromPoints(p), new THREE.LineBasicMaterial({ color: 0x303030 })); };
  st.scene.add(rail(0.7175), rail(-0.7175));
  Object.keys(SHAPES).forEach((id, i) => {
    const n = put(st, id, 34, at), a = at(17), top = [V(a[0], 42, -a[1]), V(a[0], 0, -a[1]), 42, V(0, 0, -1)];
    shot(st, g, top, 0, i * 440, 600, 440);
    shot(st, g, [V(-R, 5, -4), V(-R / 4, 1.4, -R * 0.8), 65], 600, i * 440, 600, 440);
    shot(st, g, [V(-R, 5, -4), V(-R / 4, 1.4, -R * 0.8), 65], 1200, i * 440, 600, 440, true);
    st.T.show(n.model, false); st.T.forget(n.model);
  });
  st.r.dispose();
  return c.toDataURL('image/jpeg', 0.9);
}

const ROW = 1 + 3 * 12; // texels a tram's row (src/cityTramTypes.js W)
const hash = (b) => { let h = 2166136261; for (const k of ['position', 'normal', 'aCol', 'aBone', 'aOpen', 'index']) for (const x of new Uint8Array(b[k].buffer)) h = Math.imul(h ^ x, 16777619); return h >>> 0; };
// each geometry's triangles, bytes, time to build, longest step, hash twice, and what is wrong with its faces
export function measure() {
  const out = {};
  for (const T of Object.values(SHAPES)) {
    out[T.id] = {};
    for (const far of [false, true]) {
      const t0 = performance.now(), steps = buildSteps(T.id, far);
      let b, most = 0;
      for (;;) { const t = performance.now(), r = steps.next(); most = Math.max(most, performance.now() - t); if (r.done) { b = r.value; break; } }
      const ms = performance.now() - t0, B = bonesOf(T), P = b.position, N = b.normal, I = b.index;
      let bad = 0, thin = 0, nan = 0;
      for (const x of P) if (!Number.isFinite(x)) nan++;
      for (let i = 0; i < I.length; i += 3) {
        const p = [0, 1, 2].map((q) => [0, 1, 2].map((a) => P[3 * I[i + q] + a])), u = p[1].map((x, a) => x - p[0][a]), v = p[2].map((x, a) => x - p[0][a]);
        const c = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = Math.hypot(...c), n = [0, 1, 2].map((a) => (N[3 * I[i] + a] + N[3 * I[i + 1] + a] + N[3 * I[i + 2] + a]) / 381);
        if (l < 1e-9) thin++; else if ((c[0] * n[0] + c[1] * n[1] + c[2] * n[2]) / l < 0.2) bad++;
      }
      let bone = 0;
      for (let i = 0; i < b.aBone.length; i += 4) bone = Math.max(bone, b.aBone[i], b.aBone[i + 1]);
      // the body on the straight, along the vehicle from its front: the sections' bones only
      const box = { d0: Infinity, d1: -Infinity, x: 0, y: 0 };
      for (let i = 0; i < b.vertices; i++) {
        const k = b.aBone[4 * i];
        if (k >= B.sections) continue;
        const S = T.gear.sections[k], d = (S.from + S.to) / 2 - P[3 * i + 2], y = P[3 * i + 1];
        box.d0 = Math.min(box.d0, d); box.d1 = Math.max(box.d1, d); if (y > 0.7 && y < 1.25) box.x = Math.max(box.x, Math.abs(P[3 * i])); box.y = Math.max(box.y, y);
      }
      out[T.id][far ? 'far' : 'near'] = { triangles: b.triangles, vertices: b.vertices, bytes: ['position', 'normal', 'aCol', 'aBone', 'aOpen', 'index'].reduce((t, k) => t + b[k].byteLength, 0), ms, most, hash: hash(b), again: hash(build(T.id, far)), bad, thin, nan, bones: B.count, bone, box };
    }
  }
  return out;
}

// A type posed on a curve of radius R by the game's own code (src/cityTramTypes.js _place), read back from its row: how far
// each bogie's middle stands from the track, and each axle; the sections' ends against each other at the joints
export function onCurve(R) {
  const T = new TramTypes({ lines: {}, depots: {}, all: {} }, new THREE.Scene()), at = curve(R), out = {};
  const off = (p) => Math.abs(Math.hypot(p[0] + R, p[1]) - R);
  for (const id of Object.keys(SHAPES)) {
    const S = SHAPES[id], B = bonesOf(S), r = { T: S, b: B, node: new THREE.Group(), row: 3 };
    let bogie = 0, axle = 0, pivot = 0, joint = 0, yaw = 0, body = 0;
    for (let s = S.length + 2; s < S.length + 12; s += 0.5) {
      T._place(r, s, at, 5.34);
      const m = (k, x, y, z) => { const o = (r.row * ROW + 1 + 3 * k) * 4, D = T.data; return [0, 1, 2].map((a) => D[o + 4 * a] * x + D[o + 4 * a + 1] * y + D[o + 4 * a + 2] * z + D[o + 4 * a + 3]); };
      const track = (p) => [p[0], -p[2]];
      gearOf(S.gear).bogies.forEach((g, i) => {
        bogie = Math.max(bogie, off(track(m(B.sections + i, 0, 0, 0))));
        for (const z of [g.wheelbase / 2, -g.wheelbase / 2]) axle = Math.max(axle, off(track(m(B.sections + i, 0, 0, z))));
      });
      // (the bodies on their bogies: each section's points over what it rests on; the 15T's two at a joint have a pivot
      // each over an axle and no pin between them, so theirs is no gap)
      gearOf(S.gear).rests.forEach((L, k) => L.forEach((q) => { pivot = Math.max(pivot, off(track(m(k, 0, 0, (S.gear.sections[k].from + S.gear.sections[k].to) / 2 - q.at)))); }));
      S.gear.joints.forEach((j, k) => {
        const mid = (q) => (S.gear.sections[q].from + S.gear.sections[q].to) / 2, a = m(k, 0, 0, mid(k) - j.at), b = m(k + 1, 0, 0, mid(k + 1) - j.at);
        if (j.bogie?.pivots !== 'axles') joint = Math.max(joint, Math.hypot(a[0] - b[0], a[2] - b[2])); yaw = Math.max(yaw, Math.abs(r.placed.joints[k].yaw));
      });
      // (how far a corner of the body stands from the track's middle: the envelope)
      S.shells.forEach(([d0, d1], k) => { const mid = (S.gear.sections[k].from + S.gear.sections[k].to) / 2; for (const d of [Math.max(d0, S.ends.f.from), (d0 + d1) / 2, Math.min(d1, S.length - S.ends.f.from)]) for (const x of [1, -1]) body = Math.max(body, off(track(m(k, x * S.body.width / 2, 1, mid - d)))); });
    }
    out[id] = { bogie, axle, pivot, joint, yaw, body };
  }
  return out;
}

// the collector's head against the wire, at heights over the rail
export const collectors = () => Object.fromEntries(Object.values(SHAPES).map((T) => [T.id, [4.2, 4.8, 5.34, 5.6, 6.0].map((w) => { const c = collectorPose(T, w), [a, b] = T.pantograph.arms;
  return { wire: w, head: c.head[0], lower: Math.hypot(c.upper[0] - c.lower[0], c.upper[1] - c.lower[1]) - a, upper: Math.hypot(c.head[0] - c.upper[0], c.head[1] - c.upper[1]) - b }; })]));
export const digits = (L) => L.map(digitBits);
export const profile = (id, y) => [halfWidth(SHAPES[id], y), noseAt(SHAPES[id], 'f', y)];

// the assignment on a made-up day: [[line, digit, cars, low flags, run], ...] -> [[type, why], ...]
export function assigned(rows, service) {
  const V = rows.map(([line, digit, cars, low, run]) => ({ line, digit, cars, run, t0: run, trips: low.map((f) => ({ low: f ?? undefined })) })), K = assignTypes(V, service);
  return V.map((v) => [K.get(v).type, K.get(v).why]);
}

// CPU ms a tram a pose with every one moving (its row written) and standing, `n` trams on a curve
export function poseCost(n = 40, steps = 300) {
  const T = new TramTypes({ lines: {}, depots: {}, all: {} }, new THREE.Scene()), at = curve(60), ids = Object.keys(SHAPES), out = {};
  for (const id of ids) {
    T.meshes.set(id, []);
    const L = Array.from({ length: n }, (_, i) => put({ T }, id, 60 + i, at)), run = (move) => { const t0 = performance.now(); for (let k = 0; k < steps; k++) for (const x of L) T.pose(x, 60 + (move ? k * 0.1 : 0), at, { braking: false, indicate: null }, 0.1); return ((performance.now() - t0) * 1000) / steps / n; };
    run(true);
    out[id] = { moving: +run(true).toFixed(2), standing: +(run(false), run(false)).toFixed(3) };
    for (const x of L) T.forget(x.model);
  }
  return out;
}

// Exercise the live texture, not just the glyph compositor. Reuse the same row
// between types to catch stale pixels when a wide panel gives way to a narrow one.
// The full-size panel stays behind the sliding leaves. Its open-door page
// holds the number in place while the lower line moves in whole columns.
function boarding(st) {
  const { T } = st, n = put(st, '15T', 0, straight), node = n.model;
  const panel = node.userData.rec.T.sideBoards[0], z = panel.d, y = panel.y;
  const cam = [V(3.9, y, z), V(0, y, z), 10];
  const [, g] = canvas(640, 200);
  T.sign(node, '11', 'Spojovací', [{ s: 7, name: 'Flora [A]' }]);
  function see(door, clock) {
    n.doorU = door;
    T.begin(clock);
    T.pose(n, 0, straight, { braking: false, indicate: null }, clock);
    shot(st, g, cam, 0, 0, 640, 200);
    return g.getImageData(0, 0, 640, 200).data;
  }
  const closed = see(0, 3), sent = T.signUploads;
  const first = see(1, 4), second = see(1, 5), held = see(0, 5.2), back = see(0, 6.5);
  const number = (p) => p.slice(640 * 60 * 4, 640 * 97 * 4);
  const lower = (p) => p.slice(640 * 107 * 4, 640 * 140 * 4);
  const lit = (p) => p.reduce((n, v, i) => n + (i % 4 === 0 && v > 150 && p[i + 2] < 105), 0);
  const same = (a, b) => a.every((v, i) => v === b[i]);
  const stable = sent === T.signUploads;
  T.sign(node, '11', 'NENASTUPUJTE');
  const instruction = see(1, 7);
  const warning = lit(instruction) > 100 && same(instruction, see(1, 8));
  T.forget(node);
  // Same camera on the pendant of a car with two cases. Count only the
  // central portion, clear of the door leaf and the main panel above it.
  const split = put(st, '15T', 0, straight, { line: '3', layout: { family: 'em', split: true } });
  T.sign(split.model, '3', 'Lehovec');
  function pendant(door) {
    split.doorU = door;
    T.pose(split, 0, straight, { braking: false, indicate: null }, 9);
    shot(st, g, [V(3.9, y - 0.235, z), V(0, y - 0.235, z), 10], 0, 0, 640, 200);
    return lit(g.getImageData(270, 65, 100, 70).data);
  }
  const dark = pendant(0), light = pendant(1), shut = pendant(0);
  T.forget(split.model);
  return { warning, pendant: light > dark + 60 && shut === dark, stationary: same(number(first), number(second)) && lit(number(first)) > 60,
    moves: !same(lower(first), lower(second)) && lit(lower(second)) > 100,
    hold: !same(closed, held), restores: same(closed, back), stable,
    separate: hardware('15T', { family: 'em', split: true }).split && !hardware('15T', { family: 'em' }).split
      && hardware('15T').boarding && hardware('15T').assumed };
}

export async function displays() {
  const st = await stage(640, 200), T = st.T, result = [];
  const [, g] = canvas(640, 200);
  const day = { names: ['Not served', 'Ohrada', 'Flora'], stopIds: ['X', 'A', 'B'],
    calls: [[0, 0, 1, 1, 2, 2]], callStops: [[0, 1, 2]], signIcons: new Map([['B', 'Ma']]) };
  const calls = signCalls(day, { i: 0 }, [['A', 7], ['B', 99]]);
  for (const id of ['52T', 'KT8', '14T', '15T']) {
    const n = put(st, id, 0, straight), node = n.model, r = node.userData.rec;
    T.sign(node, '12', 'Lehovec', calls);
    const y = r.T.ends.f.board.y;
    const move = (s) => {
      T.pose(n, s, straight, { braking: false, indicate: null }, 0.1);
      shot(st, g, [V(0, y, -3.2 - s), V(0, y, -s), 10], 0, 0, 640, 200);
    };
    move(0);
    const pixels = g.getImageData(190, 60, 260, 80).data;
    let lit = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      if (pixels[i + 1] > 110 && pixels[i] > 125 && pixels[i + 2] < 105) lit++;
    }
    const bytes = T.signs.image.data, off = r.row * LAYER, first = bytes.slice(off, off + LAYER);
    const sent = T.signUploads;
    move(0); move(8);
    const stable = T.signUploads === sent;
    move(16);
    const diff = [0, 1, 2].map((k) => {
      const base = k * BAND * STRIDE;
      return first.subarray(base, base + BAND * STRIDE).some((v, j) => bytes[off + base + j] !== v);
    });
    const stacked = (ys) => ys.some(y => {
      const a = (2 * BAND + 6 + y) * STRIDE + 70;
      return first.subarray(a, a + 64).some(Boolean);
    });
    const short = stacked([3, 5, 7]) && stacked([12, 14, 16]);
    result.push({ id, lit, stable, diff, short, next: r.next, row: r.row, draws: T.stats().draws });
    T.forget(node);
  }
  const profiles = [['KT8'], ['KT8', { family: 'bustec' }], ['15T', { family: 'em' }], ['52T']].map(args => {
    const p = hardware(...args); return [p.front, p.side, p.number, p.height];
  });
  const doors = boarding(st);
  T.dispose(); st.r.dispose();
  return { result, profiles, calls, doors, long: !hardware('52T', { long: true }).stacked && hardware('52T').stacked };
}
