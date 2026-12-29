// SPDX-License-Identifier: AGPL-3.0-or-later
// The stops' furniture of src/stopModels.js drawn alone (#889), for tools/stop_models.py: contact sheets, the viewer page,
// the parts' measures and what tools/test_stop_models.py asks. The renderer, the lights and the measures are
// tools/bench/street_models.js's.
import * as THREE from 'three';
import * as stops from '/src/stopModels.js';
import { uLit } from '/src/shine.js';
import { makePerson, makeStopSign, disposeModel } from '/src/models.js';
import { buildFurniture } from '/src/furniture.js';
import { glassIn, makeIprShelter } from '/src/shelters.js';
import { buildShelters, buildStopFurniture } from '/src/platforms.js';
import { NearBatches } from '/src/nearbatch.js';
import { camera, compose, count, gl, init, insideOut as backsSeen, lights, look, measureOne, street, theTram } from '/tools/bench/street_models.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const draw = (scene) => gl().render(scene, camera), canvas = () => gl().domElement;
// (a stop as the build writes one: src/tileObjects.js gives the kit the same fields)
const KRAL = { stop: 'a', name: 'Královský letohrádek', code: 'A', lines: ['1', '2', '20', '22', '23', '25', '97'] };
const VOZ = { stop: 'b', name: 'Vozovna Žižkov', code: 'B', lines: ['1', '9', '10', '11', '13', '98', '99'] };

// what each sheet stands on the pavement: [part, x, z, turn, says]; `at`: what the cameras look at; `r`: how far round it
// they must see; `today`: what the game draws in its place without the switch
const signToday = (s) => makeStopSign(s.name, false, s.lines, s.code);
export const SHEETS = {
  post: { title: 'the stop post, straight', put: [['post:straight', 0, 0, 0, KRAL]], at: [0, 1.75, 0], r: 1.95, today: () => signToday(KRAL) },
  'post-island': { title: 'the stop post of an island: the frame in the railing\'s line, the head over the platform', put: [['post:island', 0, 0, 0, VOZ], ['rail:black', 0, -1.4, Math.PI / 2], ['rail:black', 0, 1.4, Math.PI / 2]], at: [-0.1, 1.75, 0], r: 2.0, today: () => signToday(VOZ) },
  'post-exit': { title: 'the plain post where people only get off (no record says so yet)', put: [['post:exit', 0, 0, 0, { ...KRAL, name: 'Královka', lines: [] }]], at: [0, 1.75, 0], r: 1.95 },
  shelter: { title: 'the 4 m shelter (P.3)', put: [['shelter:P.3', 0, 0, 0, KRAL]], at: [0, 1.25, 0], r: 2.5, today: () => makeIprShelter('P.3', 'near', KRAL.name) },
  'shelter-shallow': { title: 'the shallow 4 m shelter of a narrow platform (P.12)', put: [['shelter:P.12', 0, 0, 0, KRAL]], at: [0, 1.25, 0], r: 2.5, today: () => makeIprShelter('P.12', 'near', KRAL.name) },
  'shelter-advert': { title: 'the 4 m shelter with a lit poster case (P.1; no record has one)', put: [['shelter:P.1', 0, 0, 0, KRAL]], at: [0, 1.25, 0], r: 2.5, today: () => makeIprShelter('P.1', 'near', KRAL.name) },
  'shelter-long': { title: 'the 7 m shelter (P.7)', put: [['shelter:P.7', 0, 0, 0, VOZ]], at: [0, 1.25, 0], r: 3.6, today: () => makeIprShelter('P.7', 'near', VOZ.name) },
  'shelter-old': { title: 'the older shelter (one photograph; no record says where)', put: [['shelter:old', 0, 0, 0]], at: [0, 1.35, 0], r: 2.2 },
  railings: { title: 'railings, 2 m a bay: red and white, black tube', put: ['red-white', 'black'].flatMap((k, i) => [[`rail:${k}`, i * 4.4 - 3.2, 0, 0], [`rail:${k}`, i * 4.4 - 1.2, 0, 0]]), at: [0, 0.55, 0], r: 3.3 },
  'railings-filled': { title: 'railings, 2 m a bay: glass, bars', put: ['glass', 'bars'].flatMap((k, i) => [[`rail:${k}`, i * 4.4 - 3.2, 0, 0], [`rail:${k}`, i * 4.4 - 1.2, 0, 0]]), at: [0, 0.55, 0], r: 3.3 },
  small: { title: 'benches (IPR\'s two, the concrete one), bin, bicycle stand, bollard', put: [['bench:backrest', -4.2, 0, 0], ['bench:backless', -2, 0, 0], ['bench:concrete', 0.2, 0, 0], ['bin', 1.9, 0, 0], ['cycle-stand', 2.9, 0, 0], ['bollard', 3.7, 0, 0]], at: [-0.4, 0.5, 0], r: 3.2 },
  board: { title: 'the departures board (no record says where)', put: [['board', 0, 0, 0, VOZ]], at: [0, 1.7, 0], r: 2.1 },
  clock: { title: 'the clock on its own pole, and round a mast', put: [['clock:pole', 0, 0, 0]], at: [0, 2.4, 0], r: 2.5 },
  machine: { title: 'the ticket machine (one photograph from afar; no record says where)', put: [['machine', 0, 0, 0]], at: [0, 0.85, 0], r: 1.2 },
};

function sceneOf(def, level = 'near') {
  const scene = new THREE.Scene(), kit = new stops.StopKit();
  lights(scene, false); street(scene, false);
  for (const o of scene.children) if (o.isMesh) o.position.y += 0.15; // (the pavement at 0)
  for (const [key, x, z, turn, says] of def.put) kit.put(key, V(x, 0, z), turn, says);
  scene.add(...kit.meshes({ level }));
  return scene;
}
export function sheet(id) {
  const def = SHEETS[id], w = 460, h = 400, [x, y, z] = def.at, fov = 28;
  init(w, h);
  const near = sceneOf(def), far = sceneOf(def, 'far'), d = def.r / Math.tan(fov / 2 * Math.PI / 180) * 1.08;
  const cam = (deg, up = 0.08, k = 1) => { const f = deg * Math.PI / 180; look([x + d * k * Math.sin(f), Math.max(0.3, y + d * k * up), z + d * k * Math.cos(f)], [x, y, z], fov); };
  const cell = (caption, scene, ...a) => [caption, () => { cam(...a); draw(scene); }];
  const cells = [cell('front', near, 0), cell('three-quarter', near, 35), cell('side', near, 90), cell('back', near, 205), cell('close', near, -25, 0.02, 0.5)];
  cells.push(['beside a T3 and a person', () => {
    const t = theTram(), p = makePerson(1), was = t.position.clone();
    t.position.set(was.x - 4.2 - def.r * 0.6, was.y + 0.02, was.z); p.position.set(def.r * 0.5 + 0.3, 0, 0.9); near.add(t, p);
    look([x + 5, 2.0, z + 13], [x - 0.8, 1.5, z], 34); draw(near);
    near.remove(t, p); t.position.copy(was);
  }]);
  cells.push(cell(`the far level (past ${stops.SWITCH} m), three-quarter`, far, 35));
  if (def.today) {
    const scene = new THREE.Scene(); lights(scene, false); scene.add(def.today());
    cells.push(cell('the game today, three-quarter', scene, 35));
  }
  return compose(`${id}: ${def.title}`, cells, 4, w, h);
}
// one picture of a sheet's things from `from` to `to` (field `fov`), w x h: beside a photograph, on the maintainer's sheets
export function picture(id, from, to, fov, w = 600, h = 600) {
  init(w, h); look(from, to, fov); camera.updateMatrixWorld(); draw(sceneOf(SHEETS[id]));
  return canvas().toDataURL('image/jpeg', 0.9);
}

// ---- the measures
export const dims = () => stops.DIM;
export function measure() {
  return Object.fromEntries(stops.PARTS.map((k) => {
    const g = stops.stopPart(k, 'glass');
    let glass = null;
    if (g) { g.computeBoundingBox(); const b = g.boundingBox; glass = { triangles: g.index.count / 3, min: b.min.toArray(), max: b.max.toArray() }; }
    return [k, { near: measureOne(stops.stopPart(k, 'near')), far: measureOne(stops.stopPart(k, 'far')), glass }];
  }));
}
export const insideOut = (turned = -1, key = null) => backsSeen(null, turned, [['stop', stops.PARTS.filter((k) => !key || k === key), stops.stopPart, null]]);

// the glyphs: the characters of `texts` the sheet lacks, how much of it is used, and each one drawn (some of its pixels white)
export function glyphs(texts) {
  const s = stops.glyphSheet(), missing = new Set(), blank = [], c = s.map.image, ctx = c.getContext('2d');
  for (const t of texts) for (const ch of t) if (!s.at.has(ch)) missing.add(ch);
  for (const [ch, g] of s.at) {
    const x = Math.round(g.u0 * c.width), y = Math.round((1 - g.v1) * c.height), a = ctx.getImageData(x, y, Math.round((g.u1 - g.u0) * c.width), Math.round((g.v1 - g.v0) * c.height)).data;
    let on = 0; for (let i = 0; i < a.length; i += 4) if (a[i] > 128) on++;
    if (!on && ch !== ' ') blank.push(ch);
  }
  return { missing: [...missing], blank, used: s.used, height: s.height, characters: s.at.size };
}
// how a name is set on a post: its rows, and how much the longer is narrowed
export const nameRows = (names) => names.map(([name, code]) => { const max = code ? 0.385 : 0.47, r = stops.rowsOf(name, 0.072, max); return [name, r, Math.min(1, max / Math.max(...r.map((t) => stops.textWidth(t, 0.072))))]; });

// a shelter's name as it is drawn, by its ink, m: [the kind, the name, today's height and length, the model's, the model's
// ends along the shelter]
export function shelterNames(kinds, names) {
  const inkOf = (c, x0, y0, w, h) => {
    const a = c.getContext('2d').getImageData(x0, y0, w, h).data, r = [w, h, -1, -1];
    // (white: opaque on today's clear canvas, bright on the sheet's black one)
    for (let i = 0; i < w * h; i++) if (a[i * 4] > 128 && a[i * 4 + 3] > 128) { const x = i % w, y = Math.floor(i / w); r[0] = Math.min(r[0], x); r[1] = Math.min(r[1], y); r[2] = Math.max(r[2], x + 1); r[3] = Math.max(r[3], y + 1); }
    return r;
  };
  const sheet = stops.glyphSheet().map.image, inks = new Map();
  return kinds.flatMap((kind) => names.map((name) => {
    const c = makeIprShelter(kind, 'near', name).getObjectByName('stop-name').material.map.image, a = inkOf(c, 0, 0, c.width, c.height);
    const kit = new stops.StopKit(); kit.put(`shelter:${kind}`, V(0, 0, 0), 0, { stop: 'a', name });
    const lod = kit.meshes().find((m) => m.isLOD), { position: p, uv } = lod.levels[0].object.geometry.attributes, box = new THREE.Box2();
    for (let i = 0; i < p.count / 2; i += 4) { // (the front's quads: the first half)
      const x = Math.round(uv.getX(i) * sheet.width), y = Math.round((1 - uv.getY(i + 2)) * sheet.height), w = Math.round((uv.getX(i + 1) - uv.getX(i)) * sheet.width), h = Math.round((uv.getY(i + 2) - uv.getY(i)) * sheet.height), k = `${x},${y}`;
      if (!inks.has(k)) inks.set(k, inkOf(sheet, x, y, w, h));
      const r = inks.get(k), left = p.getX(i), top = p.getY(i + 2), sx = (p.getX(i + 1) - left) / w, sy = (top - p.getY(i)) / h;
      box.expandByPoint(new THREE.Vector2(left + r[0] * sx, top - r[3] * sy)).expandByPoint(new THREE.Vector2(left + r[2] * sx, top - r[1] * sy));
    }
    const size = box.getSize(new THREE.Vector2());
    return [kind, name, (a[3] - a[1]) / 512, (a[2] - a[0]) / 512, size.y, size.x, box.min.x + lod.position.x, box.max.x + lod.position.x];
  }));
}

// ---- a made-up tile: what src/tileObjects.js draws of the same records without the switch, and stopThings with it
const RECORDS = {
  bench: [{ id: 'b1', x: 3, y: 4, gz: 200, heading: 30 }, { id: 'b2', x: 5, y: 4, gz: 201, heading: 120, variant: 'backless' }],
  waste_basket: [{ id: 'w1', x: 7, y: 1, gz: 200, heading: 10 }],
  bicycle_parking: [{ id: 'c1', x: 20, y: 9, gz: 200, heading: 50, capacity: 5 }, { id: 'c2', x: 26, y: 9, gz: 200, heading: 50, stands: [26, 9, 200.1, 27, 9, 200.2] }, { id: 'c3', x: 30, y: 9, gz: 200, heading: 50, variant: 'wall_loops' }],
  bollard: [{ id: 'p1', x: 1, y: 1, gz: 199 }],
  railing: [{ id: 'r1', x: 12, y: -3, gz: 200, heading: 0, variant: 'railing-glass' }, { id: 'r2', x: 13.5, y: -3, gz: 200, heading: 0, variant: 'railing-glass-short' }],
  shelter: [{ id: 's1', x: 18, y: -2, gz: 200, heading: 0, variant: 'P.12', stop: 'S1', name: 'Kobylisy' }, { id: 's2', x: 60, y: -2, gz: 200, heading: 77, variant: 'P.7', name: 'Lávka' }, { id: 's3', x: 80, y: -2, gz: 200, heading: 0, variant: 'none' }],
  clock: [{ id: 'k1', x: 40, y: 0, gz: 200 }, { id: 'k2', x: 50, y: 0, gz: 200 }],
  catenary_pole: [{ id: 'm1', x: 40.4, y: 0, gz: 200 }],
};
const SIGNS = [{ id: 'S1', x: 12, y: -2, z: 200, h: 0, name: 'Kobylisy', code: 'B', lines: ['3', '10', '17'] }, { id: 'S2', x: -30, y: 5, z: 201, h: 2.2, name: 'Těšnov', code: null, lines: ['8'], request: true }];
const RULED = [{ id: 'S2', x: -36, y: 5, z: 201, h: 2.2, model: 'P.3', name: 'Těšnov' }];
export async function madeUp() {
  const feats = { of: (k) => RECORDS[k] || [] }, known = new Map(), sets = new NearBatches(), near = [];
  const { drawn: meshes, lights: cast } = stops.stopThings(feats, { signs: SIGNS, shelters: RULED }, known, sets);
  // (the kept instances' places: src/nearbatch.js draws them as the camera comes)
  const M = new THREE.Matrix4(), place = (m) => [m.elements[12], m.elements[13], m.elements[14], Math.atan2(m.elements[8], m.elements[0])].map((v) => +v.toFixed(3) || 0);
  const all = (m) => Array.from({ length: m.userData.total ?? m.count }, (_, i) => { m.getMatrixAt(i, M); return place(M); });
  const models = {}, glass = {};
  for (const m of meshes) {
    const [, key, lv] = /^stop:([^/]+)\/(near|far|glass)$/.exec(m.name) || [];
    if (key) (lv === 'near' ? models : lv === 'glass' ? glass : (near[key] ??= {}))[key] = all(m);
  }
  const today = {}, put = (k, o) => { o.updateMatrixWorld(true); (today[k] ??= []).push(place(o.matrixWorld)); };
  const group = await buildFurniture({ features: feats }, { surface: () => NaN });
  const KEY = { 'bench:backrest': 'bench:backrest', 'bench:backless': 'bench:backless', 'bin-large': 'bin', 'cycle-stand': 'cycle-stand', bollard: 'bollard', 'railing-glass': 'rail:glass', 'railing-glass-short': 'rail:glass-short' };
  for (const m of group.children) today[KEY[m.name.split(':').slice(2).join(':')]] = all(m);
  for (const s of buildShelters({ features: feats }, { at: () => NaN }).children) put(`shelter:${s.name.split(' ')[1]}`, s);
  // (a sign or a rule's shelter each; what else is in the list is a mesh of the signs' common parts, at the tile's origin, #908)
  for (const o of buildStopFurniture({ signs: SIGNS, shelters: RULED })) if (o.userData.sign || o.userData.rule) put(o.userData.sign ? 'post' : `shelter:${o.userData.rule}`, o);
  const said = Object.fromEntries(meshes.filter((m) => m.isLOD).map((m) => [m.name, m.userData.said]));
  return { today, models, glass, said, cast: cast.map((l) => l.map((v) => +v.toFixed(3))), materials: [...new Set(meshes.flatMap((m) => (m.isLOD ? m.levels[0].object : m).material?.name ?? []))], signs: [...known.keys()], sets: sets.sets.length };
}
// after dark (#1557): the triangles of each part that give light, by how (src/shine.js `lit`), near and far; the letters' ways of
// shining, by the text; the glass's colour under a tenth of the sky's light; and a shelter from below and a post from the
// front in the dark (no light in the scene), the lamps off and on: the pixels that show anything, and the brightest
export function afterDark() {
  const parts = {};
  for (const k of stops.PARTS) for (const lv of ['near', 'far']) {
    const g = stops.stopPart(k, lv), lit = g.attributes.lit, n = {};
    for (let i = 0; i < g.index.count; i += 3) { const v = Math.round(lit.getX(g.index.getX(i)) * 255); if (v) n[v] = (n[v] ?? 0) + 1; }
    if (Object.keys(n).length) (parts[k] ??= {})[lv] = n;
  }
  const kit = new stops.StopKit(), text = {};
  kit.put('shelter:P.3', V(0, 0, 0), 0, { ...KRAL, stop: 'shelter' }); kit.put('post:straight', V(0, 0, 0), 0, { ...KRAL, stop: 'post' }); kit.put('board', V(0, 0, 0), 0, { ...VOZ, stop: 'board' });
  for (const m of kit.meshes()) if (m.isLOD) text[m.name.split(' ')[1]] = [...new Set(Array.from(m.levels[0].object.geometry.attributes.lit.array, (v) => Math.round(v * 255)))];
  glassIn(0.1); const glass = stops.glassMaterial().color.r; glassIn(0); // (then no sky: a pane shows it, not the lamps)
  init(240, 240);
  const seen = {}, a = new Uint8Array(240 * 240 * 4), was = uLit.value;
  for (const [key, from, to] of [['shelter:P.3', [0.3, 1.2, 0.6], [0.3, 3, 0.4]], ['post:straight', [0, 2.8, 2.5], [0, 2.8, 0]]]) {
    const scene = new THREE.Scene(), k = new stops.StopKit(); k.put(key, V(0, 0, 0), 0); scene.background = new THREE.Color(0); scene.add(...k.meshes());
    seen[key] = [0, 1].map((level) => {
      uLit.value = level; look(from, to, 60); camera.updateMatrixWorld(); draw(scene);
      const c = gl().getContext(); c.readPixels(0, 0, 240, 240, c.RGBA, c.UNSIGNED_BYTE, a);
      let on = 0, top = 0; for (let i = 0; i < a.length; i += 4) { const v = Math.max(a[i], a[i + 1], a[i + 2]); if (v > 40) on++; top = Math.max(top, v); }
      return [on, top];
    });
  }
  uLit.value = was; glassIn(1);
  return { parts, text, glass, seen };
}
// a camera walked past a row of shelters: each drawn once, near or far, the glass with the near one alone
export function levels() {
  const kit = new stops.StopKit(), near = new NearBatches(), cam = new THREE.PerspectiveCamera(62, 1, 0.3, 950), out = { wrong: 0, near: 0, far: 0 };
  for (let i = 0; i < 60; i++) kit.put('shelter:P.3', V(i * 6, 0, 0), 0);
  const meshes = kit.meshes({ near }), xs = (m) => Array.from({ length: m.count }, (_, i) => Math.round(m.instanceMatrix.array[i * 16 + 12])).sort((a, b) => a - b), by = Object.fromEntries(meshes.map((m) => [m.name.split('/')[1], m]));
  for (let x = 0; x <= 360; x += 1.9) {
    cam.position.set(x, 3, 0); near.update(cam, 1080, 950);
    const n = xs(by.near), f = xs(by.far), g = xs(by.glass);
    out.near += n.length; out.far += f.length;
    if (n.length + f.length !== 60 || new Set([...n, ...f]).size !== 60 || n.join() !== g.join()) out.wrong++;
    if (n.some((v) => Math.abs(v - x) > stops.SWITCH * 1.11) || f.some((v) => Math.abs(v - x) < stops.SWITCH * 0.89)) out.wrong++;
  }
  return out;
}

// one stop, its post, shelter and four bays of railing: draw calls and triangles today and with the models
export function stopCost(kind = 'P.3') {
  const flat = (g) => { const l = []; g.traverse((o) => { if (o.isMesh) l.push(o); }); return l; }, kit = new stops.StopKit();
  kit.put('post:straight', V(0, 0, 0), 0, KRAL); kit.put(`shelter:${kind}`, V(0, 0, -9), 0, KRAL);
  const sign = signToday(KRAL), a = [...flat(sign), ...flat(makeIprShelter(kind, 'near', KRAL.name))], out = { kind, today: count(a), models: count(kit.meshes().flatMap(flat)), far: count(kit.meshes({ level: 'far' })) };
  disposeModel(sign);
  return out;
}

export async function viewer() {
  const { OrbitControls } = await import('three/addons/controls/OrbitControls.js');
  init(innerWidth, innerHeight - 40);
  const bar = document.createElement('div'), pick = document.createElement('select'), far = document.createElement('input');
  far.type = 'checkbox'; bar.style.cssText = 'height:34px;font:14px sans-serif';
  for (const [k, d] of Object.entries(SHEETS)) pick.add(new Option(`${k}: ${d.title}`, k));
  bar.append(pick, ' far level ', far); document.body.prepend(bar);
  const controls = new OrbitControls(camera, canvas());
  let scene = null, last = '';
  const show = () => {
    const def = SHEETS[pick.value], [x, y, z] = def.at;
    if (pick.value !== last) { look([x + def.r, y + 0.4, z + def.r * 3], def.at, 40); controls.target.set(x, y, z); last = pick.value; }
    scene = sceneOf(def, far.checked ? 'far' : 'near'); controls.update(); draw(scene);
  };
  for (const e of [pick, far]) e.addEventListener('change', show);
  controls.addEventListener('change', () => draw(scene)); // (a picture a change: an open viewer costs nothing)
  show();
}
