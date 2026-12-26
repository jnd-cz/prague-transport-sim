// SPDX-License-Identifier: AGPL-3.0-or-later
// Prague's historic trams drawn alone (#1519), for tools/historic_trams.py and its test: contact sheets by day and by
// night, the viewer page, the shapes' measures, and cars placed on given tracks. Nothing of the game loads but the
// modules shown.
import * as THREE from 'three';
import * as H from '/src/historicTrams.js';
import * as M from '/docs/research/museum-trams/models.js';
import { gearProblems, placeUnit, restPoints } from '/src/articulated.js';
import { TrackGraph } from '/src/trackGraph.js';

const WIRE = 5.34;
export const SHEETS = { 349: { ids: ['349'], title: 'motor car 349 (1915)' }, 2272: { ids: ['2272'], title: 'motor car 2272 (1931)' },
  1419: { ids: ['1419'], title: 'trailer 1419 (1933)' }, 412: { ids: ['412'], title: 'motor car 412 (1920)' }, 723: { ids: ['723'], title: 'trailer 723 (1920)' },
  pair412: { ids: ['412', '723'], title: '412 with trailer 723, coupled' }, pair: { ids: ['2272', '1419'], title: '2272 with trailer 1419, coupled' } };
let renderer = null;
const camera = new THREE.PerspectiveCamera(30, 4 / 3, 0.1, 400);
const look = (from, to, fov) => { camera.position.set(...from); camera.fov = fov; camera.updateProjectionMatrix(); camera.lookAt(...to); };
export function init(w, h) {
  if (!renderer) { renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); document.body.append(renderer.domElement); }
  renderer.setPixelRatio(1); renderer.setSize(w, h); camera.aspect = w / h;
}
const box = (w, h, d, x, y, z, color) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshLambertMaterial({ color })); m.position.set(x, y, z); return m; };
function scene(night) {
  // (by day the game's own two lights, src/cityMain.js)
  const s = new THREE.Scene(); s.background = new THREE.Color(night ? 0x0b0e15 : 0xc9d3db);
  s.add(new THREE.HemisphereLight(0xdfe9f5, 0x6b6a5c, night ? 0.18 : 1.6));
  const sun = new THREE.DirectionalLight(night ? 0xffd9a0 : 0xfff1dc, night ? 0.25 : 1.6); sun.position.set(40, 80, 60); s.add(sun);
  s.add(box(80, 0.02, 160, 0, -0.16, 0, 0x8a8a86)); for (const x of [-0.75, 0.75]) s.add(box(0.07, 0.15, 160, x, -0.075, 0, 0x55504a));
  s.add(box(0.02, 0.02, 160, 0, WIRE + 0.01, 0, 0x222222));
  return s;
}
const straight = (s) => [0, -s, 0, 0]; // (ahead is +z)
// a set standing on a straight track, its first car's middle at the origin
function stand(ids, night) {
  const cars = ids.map((id) => H.makeCar(id)), t = H.TYPES[ids[0]];
  H.hangUnits(ids, 0, (s) => straight(s + t.length / 2), cars);
  cars.forEach((car, k) => H.poseCar(car, { wire: WIRE, head: k ? 0 : 1, tail: k === cars.length - 1 ? -1 : 0, lit: night }));
  return cars;
}
// (a set's middle, its first car's at 0)
const middle = (ids) => (H.TYPES[ids[0]].length - ids.reduce((t, id) => t + H.TYPES[id].length, 0) + H.OVERLAP * (ids.length - 1)) / 2;
export function sheet(name, w = 640, h = 420) {
  const { ids, title } = SHEETS[name], pair = ids.length > 1, mid = middle(ids), k = pair ? 1.9 : 1;
  init(w, h);
  const day = scene(false), night = scene(true), a = stand(ids, false), b = stand(ids, true);
  day.add(...a); night.add(...b);
  const far = (on) => { for (const c of a) H.detailCar(c, on ? 1 : 100); };
  const views = [
    ['side', day, [-17 * k, 1.7, mid], [0, 2.3, mid], 38],
    ['front', day, [0, 1.8, 16], [0, 2.4, 0], 26],
    ['three-quarter', day, [-7.5 * k, 2.0, 11.5 * (pair ? 1.2 : 1)], [0, 2.1, mid * 0.75], pair ? 44 : 42],
    ['from above', day, [-7 * k, 8.5, 9.5], [0, 1.6, mid], 42],
    ['the running gear', day, [-6, 1.0, pair ? -2.5 : 2.6], [0, 0.9, pair ? -5.6 : 0.8], 46],
    ['the far level, three-quarter', day, [-7.5 * k, 2.0, 11.5 * (pair ? 1.2 : 1)], [0, 2.1, mid * 0.75], pair ? 44 : 42, true],
    ['by night, three-quarter', night, [-7.5 * k, 2.0, 11.5 * (pair ? 1.2 : 1)], [0, 2.1, mid * 0.75], pair ? 44 : 42],
    ['by night, from behind', night, [6.5 * k, 2.0, mid * 2 - 11.5], [0, 2.1, mid * 1.4], pair ? 46 : 42],
    ['near and far at 80 m', day, [-55, 6, 58], [0, 2.1, mid], 14, 'both'],
  ];
  const c = document.createElement('canvas'), across = 3; c.width = across * w; c.height = Math.ceil(views.length / across) * (h + 20) + 26;
  const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#111'; g.font = 'bold 15px sans-serif'; g.fillText(title, 6, 18); g.font = '13px sans-serif';
  views.forEach(([caption, s, from, to, fov, lv], i) => {
    const x = (i % across) * w, y = 26 + Math.floor(i / across) * (h + 20);
    look(from, to, fov); far(lv === true);
    renderer.render(s, camera); g.fillStyle = '#111'; g.fillText(caption, x + 6, y + 14);
    if (lv === 'both') { g.drawImage(renderer.domElement, 0, 0, w / 2, h, x + 1, y + 20, w / 2 - 1, h - 1); far(true); renderer.render(s, camera); g.drawImage(renderer.domElement, w / 2, 0, w / 2, h, x + w / 2 + 1, y + 20, w / 2 - 2, h - 1); } else g.drawImage(renderer.domElement, x + 1, y + 20, w - 2, h - 1);
  });
  for (const car of [...a, ...b]) H.disposeCar(car);
  return c.toDataURL('image/jpeg', 0.86);
}
// one view of a car by a camera of a photo: its place and aim in the car's frame, its field of view
export function view(ids, { from, to, fov, roll = 0, w = 1200, h = 900, night = false }) {
  init(w, h);
  const s = scene(night), cars = stand(ids, night); s.add(...cars); look(from, to, fov); camera.rotateZ(roll); renderer.render(s, camera);
  for (const car of cars) H.disposeCar(car);
  return renderer.domElement.toDataURL('image/jpeg', 0.9);
}

// ---- the shapes' measures
function one(g) {
  const p = g.attributes.position, nor = g.attributes.normal, ix = g.index, A = new THREE.Vector3(), B = A.clone(), C = A.clone(), N = A.clone(), n = A.clone();
  let bad = 0, flipped = 0, finite = true, hash = 2166136261;
  for (let i = 0; i < p.count; i++) for (const v of [p.getX(i), p.getY(i), p.getZ(i)]) { finite &&= Number.isFinite(v); hash = Math.imul(hash ^ Math.round(v * 1e4), 16777619) >>> 0; }
  for (let i = 0; i < ix.count; i += 3) {
    const q = [ix.getX(i), ix.getX(i + 1), ix.getX(i + 2)]; hash = Math.imul(hash ^ q[0], 16777619) >>> 0;
    A.fromBufferAttribute(p, q[0]); B.fromBufferAttribute(p, q[1]); C.fromBufferAttribute(p, q[2]); N.crossVectors(B.clone().sub(A), C.clone().sub(A));
    if (N.length() < 1e-7) { bad++; continue; }
    n.set(0, 0, 0); for (const k of q) n.add(new THREE.Vector3(nor.getX(k), nor.getY(k), nor.getZ(k)));
    if (N.dot(n) <= 0) flipped++;
  }
  g.computeBoundingBox();
  return { triangles: ix.count / 3, vertices: p.count, bytes: [...new Set(Object.values(g.attributes).map((a) => (a.data ?? a).array))].reduce((t, a) => t + a.byteLength, 0) + ix.array.byteLength, bad, flipped, finite, hash, min: g.boundingBox.min.toArray(), max: g.boundingBox.max.toArray() };
}
// (made afresh from a second copy of the module, so that two calls tell whether the shapes are the same each time)
export async function measure(copy = '') {
  const m = copy ? await import(`/src/historicTrams.js?${copy}`) : H, out = {};
  for (const id of m.IDS) {
    const t0 = performance.now(), near = m.shape(id), t1 = performance.now(), far = m.shape(id, 'far'), t2 = performance.now();
    out[id] = { near: Object.fromEntries(Object.entries(near).map(([k, g]) => [k, one(g)])), far: one(far.body), ms: { near: t1 - t0, far: t2 - t1 } };
    const t3 = performance.now(), car = m.makeCar(id); out[id].ms.car = performance.now() - t3;
    // (the roof's highest point: straight down on the middle, a quarter of the way to the end, clear of the collector's base)
    const down = new THREE.Raycaster(new THREE.Vector3(0.001, 10, m.CARS[id].body * 0.17), new THREE.Vector3(0, -1, 0)).intersectObject(new THREE.Mesh(near.body, new THREE.MeshBasicMaterial()));
    out[id].roof = down[0]?.point.y ?? NaN;
    let tris = 0, draws = 0; car.traverse((o) => { if (o.isMesh && o.name !== 'far') { draws++; tris += (o.geometry.index?.count ?? o.geometry.attributes.position.count) / 3 * (o.count ?? 1); } });
    out[id].car = { triangles: tris, draws }; m.disposeCar(car);
  }
  return { cars: m.CARS, types: m.TYPES, shapes: out, overlap: m.OVERLAP };
}
// the cars of docs/research/museum-trams: each one's meshes, and its drawing, year, width and length over the couplers
// (or its ploughs)
export const museum = () => Object.fromEntries(Object.entries(M.CARS).map(([id, c]) => {
  const { body, glass } = M.shape(id);
  return [id, { inv: c.inv, year: c.year, width: 2 * c.x, length: 2 * (c.coupler?.z ?? c.plough?.z[1] ?? c.nose ?? c.ends), body: one(body), glass: glass && one(glass) }];
}));
// the collector at each wire height: [the wire, collectorTop, the strips' top as their bars lie]
export function collector(id, wires) {
  const car = H.makeCar(id), M = new THREE.Matrix4(), out = wires.map((w) => {
    H.poseCar(car, { wire: w }); let top = 0;
    for (let i = 0; i < car.userData.collectorBars; i++) { car.userData.bars.getMatrixAt(i, M); const e = M.elements; top = Math.max(top, e[13] + 0.5 * Math.abs(e[5]) + Math.max(Math.abs(e[1]), Math.abs(e[9]))); }
    return [w, H.collectorTop(id, w), top];
  });
  H.disposeCar(car);
  return out;
}
// how many of the pixels a car covers show the back of a face, seen from all round and above
export function insideOut(id, level = 'near') {
  const W = 360; init(W, W);
  const back = new THREE.MeshBasicMaterial({ color: 0xff0000, side: THREE.BackSide }), front = new THREE.MeshBasicMaterial({ color: 0x00ff00 }), dark = new THREE.MeshBasicMaterial({ color: 0x0000ff, side: THREE.DoubleSide });
  const s = new THREE.Scene(); s.background = new THREE.Color(0); const P = H.shape(id, level);
  s.add(new THREE.Mesh(P.body, front), new THREE.Mesh(P.body, back)); for (const g of [P.glass, P.lamps]) if (g) s.add(new THREE.Mesh(g, dark));
  const c = new THREE.OrthographicCamera(-6, 6, 6, -6, 0.1, 100), gl = renderer.getContext(), px = new Uint8Array(W * W * 4), out = [];
  for (const [az, el] of [[0, 0.1], [0.7, 0.1], [1.57, 0.1], [2.4, 0.1], [3.14, 0.1], [4.7, 0.1], [0.7, 0.6], [3.9, 0.6], [0.1, 1.45]]) {
    c.position.set(30 * Math.sin(az) * Math.cos(el), 1.7 + 30 * Math.sin(el), 30 * Math.cos(az) * Math.cos(el)); c.lookAt(0, 1.7, 0); renderer.render(s, c);
    gl.readPixels(0, 0, W, W, gl.RGBA, gl.UNSIGNED_BYTE, px); let red = 0, all = 0; for (let i = 0; i < px.length; i += 4) { if (px[i] + px[i + 1] + px[i + 2] > 60) all++; if (px[i] > 128) red++; }
    out.push([az, el, red, all]);
  }
  return out;
}

// ---- on a track
const curveOf = (R) => (R ? (s) => [R * (1 - Math.cos(s / R)), -R * Math.sin(s / R), 0, 0] : (s) => [0, -s, 0, 0]);
export const problems = () => Object.fromEntries(H.IDS.map((id) => [id, gearProblems(H.TYPES[id])]));
// axles on a circle of radius R (0 a straight): the largest distance of a rest from it, the lateral throw of the body
export function onCurve(id, R) {
  const at = curveOf(R), t = H.TYPES[id], pose = placeUnit(t, 0, at), S = pose.sections[0];
  const off = (p) => (R ? Math.abs(Math.hypot(p[0] - R, p[1]) - R) : Math.abs(p[0]));
  return { rests: restPoints(t, pose)[0].map((r) => off(r.p)), middle: off(S.p), attack: pose.bogies.map((b) => b.attack), yaw: pose.bogies.map((b) => b.yaw) };
}
const corners = (id, p) => { // the body's outline in plan
  const c = H.CARS[id], out = [], f = c.facets, half = [[c.width / 2, 0], ...f, [0, c.body / 2]];
  const all = [...half, ...half.slice(0, -1).reverse().map(([x, z]) => [-x, z])], ring = [...all, ...all.slice(1, -1).map(([x, z]) => [-x, -z])];
  for (const [x, z] of ring) out.push([p.p[0] + Math.sin(p.yaw) * z + Math.cos(p.yaw) * x, p.p[1] - Math.cos(p.yaw) * z + Math.sin(p.yaw) * x]);
  return out;
};
const seg = (p, a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy); };
const gap = (A, B) => { let d = Infinity; for (const [P, Q] of [[A, B], [B, A]]) for (const p of P) Q.forEach((q, i) => { d = Math.min(d, seg(p, q, Q[(i + 1) % Q.length])); }); return d; };
// A set through edges of the city's graph from their first node to their last, in each direction, a step at a time: the
// smallest gap between the cars' bodies, the largest angle between a car and the drawbars, the furthest an axle is off
// the track's centre line, the link's length. `edges`: [[edge], ...] data/city.graph.json's numbers.
export async function through(ids, edges, step = 0.5) {
  const file = await (await fetch('/data/city.graph.json')).json(), graph = new TrackGraph(file), out = {};
  const total = ids.reduce((t, id) => t + H.TYPES[id].length, 0) - H.OVERLAP * (ids.length - 1), cars = ids.map((id) => H.makeCar(id));
  for (const e of edges) for (const dir of [1, -1]) {
    const L = file.edges.length[e] / 1000, at = (s) => { const [x, y] = graph.pointAlong(e, 0, dir > 0 ? s : L - s); return [x, y, 0, 0]; };
    const r = { gap: Infinity, bar: 0, link: [Infinity, 0], rest: 0, n: 0, throw: 0 };
    for (let s = total; s <= L; s += step) {
      const poses = H.hangUnits(ids, s, at, cars); r.n++;
      for (let k = 0; k < ids.length; k++) {
        const t = H.TYPES[ids[k]], m = t.length / 2;
        for (const b of t.sections[0].bogies) { const d = m - b.at, q = at(poses[k].front - b.at), p = [poses[k].p[0] + Math.sin(poses[k].yaw) * d, poses[k].p[1] - Math.cos(poses[k].yaw) * d]; r.rest = Math.max(r.rest, Math.hypot(p[0] - q[0], p[1] - q[1])); }
        if (!k) continue;
        r.gap = Math.min(r.gap, gap(corners(ids[k - 1], poses[k - 1]), corners(ids[k], poses[k])));
        const pin = (i, end) => new THREE.Vector3(0, 0, end * (H.TYPES[ids[i]].length / 2 - 0.75)).applyMatrix4(cars[i].matrix), a = pin(k - 1, -1), b = pin(k, 1), v = b.clone().sub(a), l = v.length();
        r.link = [Math.min(r.link[0], l), Math.max(r.link[1], l)];
        for (const i of [k - 1, k]) { const z = new THREE.Vector3(0, 0, 1).applyQuaternion(cars[i].quaternion); r.bar = Math.max(r.bar, Math.abs(Math.PI - v.angleTo(z))); }
      }
    }
    out[`${e}${dir > 0 ? '+' : '-'}`] = r;
  }
  for (const car of cars) H.disposeCar(car);
  return out;
}

// The switch's show (src/historicShow.js) on the city's own graph, heights and stops, with no page round it: one run of
// the pair in steps of 0.1 s. Where 349's front stands against its stop, the calls served, the run's time, the largest
// speed, the least gap between the pair and 349, the draws, and the triangles near and far.
export async function show(ids) {
  const { HistoricShow, STAND, RUN } = await import('/src/historicShow.js'), get = async (n) => (await fetch(`/data/city.${n}.json`)).json();
  const [file, heights, placement] = await Promise.all(['graph', 'heights', 'placement'].map(get));
  const cam = new THREE.PerspectiveCamera(60, 1.6, 0.3, 1500), sc = new THREE.Scene(), tracks = heights.z.map((z, e) => ({ e, zs: z?.map((v) => v / 1000) }));
  const make = () => new HistoricShow({ scene: sc, camera: cam, renderer: { domElement: { height: 800 }, getPixelRatio: () => 1 }, graph: new TrackGraph(file), tracks, step: heights.step, stops: placement.stops, ids });
  const s = await make().make(), served = [], T = s.track, out = { calls: s.calls.length, stops: RUN.stops.length, vMax: 0, gap: Infinity, time: 0, z: 0 };
  let wait = 0;
  for (; out.time < 600; out.time += 0.1) {
    const was = s.s; s.step1(0.1);
    if (s.s < was) break; // (round again)
    if (s.wait > 0 && wait <= 0) served.push(s.s);
    wait = s.wait; out.vMax = Math.max(out.vMax, s.v);
    const poses = s._place(s.ids, s.running, T, s.s);
    for (const [k, car] of s.running.entries()) { out.gap = Math.min(out.gap, Math.hypot(car.position.x - s.standing[0].position.x, car.position.z - s.standing[0].position.z)); out.z = Math.max(out.z, Math.abs(car.position.y - T.at(poses[k].front - H.TYPES[s.ids[k]].length / 2)[2])); }
  }
  out.off = served.map((x, i) => x - s.calls[i]);
  const stop = placement.stops.find((x) => x.id === STAND.stop), front = s.at349.at(s.at349.s(stop.point[1])), c = s.standing[0].position, m = H.TYPES[STAND.id].length / 2;
  out.stand = Math.hypot(front[0] - c.x, -front[1] - c.z) - m;
  const count = () => { let draws = 0, tris = 0; s.group.traverseVisible((o) => { if (o.isMesh) { draws++; tris += (o.geometry.index?.count ?? o.geometry.attributes.position.count) / 3 * (o.count ?? 1); } }); return { draws, tris }; };
  for (const [k, d] of [['near', 20], ['far', 400]]) { cam.position.copy(s.standing[0].position); cam.position.y += d; for (const car of s.running) car.position.copy(s.standing[0].position); s.paused = true; s._place = () => {}; s.tick(0); out[k] = count(); }
  return out;
}

// ---- the viewer
export async function viewer() {
  init(innerWidth, innerHeight);
  const bar = document.createElement('div'), pick = document.createElement('select'), night = document.createElement('input'), far = document.createElement('input'), note = document.createElement('span');
  bar.style.cssText = 'position:fixed;left:8px;top:8px;background:#fffd;padding:6px;font:13px sans-serif'; night.type = far.type = 'checkbox';
  for (const k of Object.keys(SHEETS)) pick.append(new Option(SHEETS[k].title, k));
  for (const [k, c] of Object.entries(M.CARS)) pick.append(new Option(`${c.city}: ${c.name} (${c.year})`, k));
  bar.append(pick, ' ', night, 'night ', far, 'far level ', note); document.body.append(bar);
  let s, cars = [], az = -0.6, el = 0.12, d = 16;
  const make = () => {
    for (const c of cars) if (c.userData.id) H.disposeCar(c);
    s = scene(night.checked);
    if (!SHEETS[pick.value]) { cars = [M.makeCar(pick.value)]; s.add(...cars); return; }
    cars = stand(SHEETS[pick.value].ids, night.checked); for (const c of cars) H.detailCar(c, far.checked ? 1 : 100); s.add(...cars);
  };
  for (const o of [pick, night, far]) o.onchange = make; make();
  renderer.domElement.onpointermove = (e) => { if (e.buttons) { az -= e.movementX / 200; el = Math.max(-0.05, Math.min(1.5, el + e.movementY / 200)); } };
  renderer.domElement.onwheel = (e) => { d = Math.max(3, Math.min(150, d * (e.deltaY > 0 ? 1.1 : 0.9))); };
  const mid = () => (SHEETS[pick.value] ? middle(SHEETS[pick.value].ids) : 0);
  (function frame() { requestAnimationFrame(frame); look([d * Math.sin(az) * Math.cos(el), 1.8 + d * Math.sin(el), mid() + d * Math.cos(az) * Math.cos(el)], [0, 1.8, mid()], 40); renderer.render(s, camera); note.textContent = `${renderer.info.render.calls} calls, ${renderer.info.render.triangles} triangles`; })();
}
