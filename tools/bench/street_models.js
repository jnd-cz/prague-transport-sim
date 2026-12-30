// SPDX-License-Identifier: AGPL-3.0-or-later
// The overhead line's supports and the signal heads drawn alone (#1234), for tools/street_models.py: contact sheets from a
// fixed set of cameras, the viewer page, the parts' measures and what a tile's supports cost. Nothing of the game loads
// but the modules shown. The supports go through src/tileOverhead.js buildOverhead with made-up records, the way a tile's do.
import * as THREE from 'three';
import { buildOverhead, pieces, ropeHeights } from '/src/tileOverhead.js';
import { Solid } from '/src/solids.js';
import * as supports from '/src/supportModels.js';
import * as signals from '/src/signalModels.js';
import { CONTACT_WIRE, makeT3, placeConsist, makePerson, makeTramSignal } from '/src/models.js';
import { StreetLights } from '/src/streetLights.js';
import { readObjects } from '/src/tileObjects.js';
import { Features } from '/src/features.js';
import { NearBatches } from '/src/nearbatch.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const mat = (color) => new THREE.MeshLambertMaterial({ color });
const box = (w, h, d, x, y, z, color) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat(color)); m.position.set(x, y, z); return m; };

// ---- the supports' scenes: two tracks along z, 3.1 m apart, the support looked at on z 0, its neighbours 25 m off
const HANG = 6.74, WIRE = CONTACT_WIRE, GAUGE = 1.55;
const TRACKS = [-GAUGE, GAUGE].map((x, i) => {
  const p = [], m = [];
  for (let y = -60; y <= 60; y += 2) { p.push([x, y, 0]); m.push(y + 60); }
  return { edge: `t${i}`, p, m, w: p.map(() => WIRE), under: [] };
});
const at = (x, y, kind, style, spans) => ({ kind, x, y, gz: 0, style, edge: spans[0][0], span: y + 60, side: spans[0][1], lat: Math.abs(x - TRACKS[+spans[0][0][1]].p[0][0]), hz: HANG,
  also: spans.slice(1).map(([edge, side]) => [edge, y + 60, side, Math.abs(x - TRACKS[+edge[1]].p[0][0]), HANG]) });
// a gate's two feet, `w` m either side, its span tied `over` the rail (tools/tile_features.py GATE_OVER)
const gates = (style, w, over) => rows((y) => [-1, 1].map((k) => {
  const o = at(k * w, y, 'catenary_pole', `gate:${style}`, [['t0', -k], ['t1', -k]]);
  return { ...o, hz: over, also: o.also.map((a) => [...a.slice(0, 4), over]), ties: [[-k * w, y], ...(y < 50 && style !== 'portal' ? [[-w, y + 25, w, y + 25, over]] : [])] };
}));
const rows = (f) => [-50, -25, 0, 25, 50].flatMap(f);
const across = (x, wall = false) => rows((y) => [at(-x, y, wall ? 'wall_rosette' : 'catenary_pole', wall ? 'wall' : 'span', [['t0', 1], ['t1', 1]]),
  at(x, y, wall ? 'wall_rosette' : 'catenary_pole', wall ? 'wall' : 'span', [['t0', -1], ['t1', -1]])]);
const KINDS = [['three-step', 'grey'], ['three-step-light', 'black'], ['two-step', 'grey'], ['octagon', 'black'], ['heb', 'grey']];

export const SUPPORTS = {
  span: { title: 'span wire between two masts (style span): three-step mast C', records: across(6), look: [6, 0], detail: [[4.4, 6.9, 1.6], [5.2, 6.74, 0]] },
  arm: { title: 'mast with a bracket arm over one track (style arm): three-step mast B', records: rows((y) => [at(4.3, y, 'catenary_pole', 'arm', [['t1', -1]]), at(-4.3, y, 'catenary_pole', 'arm', [['t0', 1]])]), look: [4.3, 0], detail: [[2.2, 5.2, 2.8], [3.2, 6.4, 0]] },
  'arm-both': { title: 'mast with one arm over both tracks (style arm): two stays', records: rows((y) => [at(4.5, y, 'catenary_pole', 'arm', [['t0', -1], ['t1', -1]])]), look: [4.5, 0], detail: [[0.6, 5.2, 4.6], [1.6, 6.5, 0]] },
  centre: { title: 'mast between the tracks, an arm each way (style centre)', records: rows((y) => [at(0, y, 'catenary_pole', 'centre', [['t0', -1], ['t1', 1]])]), wide: 2.4, look: [0, 0], detail: [[2.0, 5.0, 2.8], [0.6, 6.6, 0]] },
  'span-arm': { title: 'mast with a span wire and an arm (style span+arm)', records: rows((y) => [at(5, y, 'catenary_pole', 'span+arm', [['t1', -1]]), at(-6, y, 'catenary_pole', 'span', [['t0', 1]]), { ...at(5, y, 'catenary_pole', 'span+arm', [['t0', -1]]) }]), look: [5, 0], detail: [[3.0, 5.4, 2.6], [4.0, 6.5, 0]] },
  wall: { title: 'wall rosettes with a span wire (style wall)', records: across(8, true), walls: 8, look: [8, 0], detail: [[6.6, 6.7, 1.1], [7.8, 6.74, 0]] },
  lamp: { title: 'mast shared with a street lamp (part lamp; the record does not say it yet)', records: across(6), lamps: true, up: 1.2, look: [6, 0], detail: [[8.6, 9.3, 1.9], [6.7, 10.2, 0]] },
  masts: { title: 'masts: three-step C grey, B RAL 7021, two-step D, octagon RAL 7021, HEB 320', kit(k) { KINDS.forEach(([m, c], i) => k.mast(m, V(3.4 + i * 1.5, 0, 0), 8.5, supports.PAINTS[c])); }, look: [6.4, 0], detail: [[8.0, 1.6, 4.2], [6.4, 0.9, 0]] },
  section: { title: 'section insulators under a span, their feeders bridging them, the sign (label ÚD)', records: across(6).map((r) => (r.x > 0 && r.y % 50 === 0 ? { ...r, label: 'ÚD 66' } : r)), look: [0, 0], wideView: 1.1, detail: [[-0.4, 4.9, 4.2], [0.9, 5.8, 0]] },
  'section-arm': { title: 'section insulators under an arm over both tracks (label ÚD)', records: rows((y) => [{ ...at(4.5, y, 'catenary_pole', 'arm', [['t0', -1], ['t1', -1]]), label: 'ÚD 277' }]), look: [4.5, 0], detail: [[0.6, 4.6, 4.6], [1.4, 5.8, 0]] },
  feeder: { title: 'a feeding point on a span (label NB)', records: across(6).map((r) => (r.x > 0 && r.y % 50 === 0 ? { ...r, label: 'NB 193a' } : r)), look: [6, 0], detail: [[2.2, 5.2, 4.4], [3.6, 6.4, 0]] },
  portal: { title: 'portals of the bridge below Krejcárek (style gate:portal)', records: gates('portal', 5.75, 5.9), look: [0, 0], wideView: 1.2, detail: [[-1.6, 4.4, 4.2], [-2.0, 5.7, 0]] },
  arch: { title: 'arches of the Barrandov line (style gate:arch)', records: gates('arch', 5.03, 6.05), look: [0, 0], wideView: 1.2, detail: [[-1.2, 4.4, 4.6], [-1.6, 5.9, 0]] },
  twin: { title: 'twin arches of the Barrandov line (style gate:twin)', records: gates('twin', 5.03, 6.05), look: [0, 0], wideView: 1.2, detail: [[-2.6, 4.2, 5.4], [-1.2, 6.4, 0]] },
};

// ---- the signals' scenes: units side by side, each aspect lit in turn
const CAR = ['red', 'redamber', 'amber', 'green'];
const TRAM = [['stop'], ['straight'], ['left'], ['right'], ['straight-right'], ['straight-left'], ['left-right']];
export const SIGNALS = {
  'tram-new': { title: 'tram head, black board with a white band, call signal under it', unit: () => signals.tramPost({ board: 'new' }), y: 2.88, tall: 1.08, aspects: [...TRAM, ['stop', { call: ['straight'] }], ['stop', { call: ['left', 'right'] }]], old: 'tram', oldY: 3.6 },
  'tram-old': { title: 'tram head, white board with cut corners, bulb lamps', unit: () => signals.tramPost({ board: 'old', bulb: true }), y: 2.88, tall: 1.08, aspects: [...TRAM.slice(0, 4), ['stop', { call: ['straight'] }]], old: 'tram', oldY: 3.6 },
  distant: { title: 'distant signal: the tram head over its P plate', unit: () => signals.tramPost({ distant: true }), y: 2.8, tall: 1.0, aspects: [['stop'], ['straight']], old: 'distant', oldY: 3.65 },
  car: { title: 'car head 3 x 200 mm on its post', unit: () => signals.carPost(), y: 2.87, tall: 1.2, aspects: [...CAR.map((a) => [a]), ['dark']], old: 'car' },
  'car-arrow': { title: 'car head with the green arrow (S 5) and the amber walker (S 4a), grey back', unit: () => signals.carPost({ arrow: 'right', walker: true, back: 'grey' }), y: 2.87, tall: 1.2, aspects: [['red', { arrow: true }], ['green', { walker: true }], ['amber']], old: 'car' },
  'car-arm': { title: 'arm mast: 300 mm head over the carriageway, 200 mm on the mast', unit: () => signals.carMast({}), y: 4.4, x: -1.8, tall: 5.4, aspects: [['red'], ['green']], old: 'car' },
  shared: { title: 'arm mast shared with the tram head and call signal (Bělohorská\'s order)', unit: () => signals.carMast({ tram: 'new' }), y: 2.85, x: 0.05, tall: 1.3, aspects: [['red'], ['straight'], ['stop', { call: ['straight'] }]], old: 'car' },
  walk: { title: 'walkers\' head 2 x 200 mm with its push button', unit: () => signals.walkPost(), y: 2.6, tall: 0.95, aspects: [['red'], ['green'], ['dark']], old: 'walk', oldY: 2.3 },
  cycle: { title: 'cyclists\' head 3 x 100 mm', unit: () => signals.walkPost({ cyclists: true, button: false }), y: 2.56, tall: 0.75, aspects: CAR.map((a) => [a]), old: null },
};

let renderer = null, tram = null;
export function lights(scene, night) {
  // (by day the game's own two lights, src/main.js)
  scene.background = new THREE.Color(night ? 0x0b0e15 : 0xc9d3db);
  scene.add(new THREE.HemisphereLight(0xdfe9f5, 0x6b6a5c, night ? 0.18 : 1.6));
  const sun = new THREE.DirectionalLight(night ? 0xffd9a0 : 0xfff1dc, night ? 0.25 : 1.6);
  sun.position.set(40, 80, 60); scene.add(sun);
}
export function street(scene, rails = true) {
  scene.add(box(80, 0.02, 160, 0, -0.16, 0, 0x8a8a86));
  if (rails) for (const x of [-GAUGE, GAUGE]) for (const k of [-0.75, 0.75]) scene.add(box(0.07, 0.15, 160, x + k, -0.075, 0, 0x55504a));
}
export function theTram() {
  if (!tram) {
    tram = makeT3({ line: '22' });
    placeConsist(tram, 4, (s) => [GAUGE, -s, 0, 0]); // (its front 4 m towards the cameras)
  }
  return tram;
}
const farLevel = (meshes) => { for (const m of meshes) { const [, key] = /^(?:support|signal):(.+)\/near$/.exec(m.name) || []; if (!key) continue;
  const g = m.name.startsWith('support') ? supports.supportPart(key, 'far') : signals.signalPart(key, 'far'); if (g) m.geometry = g; else m.visible = false; } };

function supportScene(def, level) {
  const scene = new THREE.Scene(); lights(scene, false); street(scene);
  let meshes;
  if (def.records) {
    const TR = def.wide ? TRACKS.map((t, i) => ({ ...t, p: t.p.map(([, y, z]) => [i ? def.wide : -def.wide, y, z]) })) : TRACKS;
    meshes = buildOverhead(TR, def.records.map((r) => (def.wide ? { ...r, lat: def.wide, also: r.also.map((a) => [a[0], a[1], a[2], def.wide, a[4]]) } : r)), supports).meshes;
  } else {
    const k = new supports.SupportKit(); def.kit(k);
    meshes = [...buildOverhead(TRACKS, [], supports).meshes, ...k.meshes()];
  }
  if (def.lamps) {
    const k = new supports.SupportKit();
    for (const y of [-50, -25, 0, 25, 50]) { k.lamp(V(6, 8.5, -y), 0); k.lamp(V(-6, 8.5, -y), Math.PI); }
    meshes.push(...k.meshes());
  }
  if (def.walls) for (const k of [-1, 1]) scene.add(box(1, 14, 120, k * (def.walls + 0.5), 6.85, 0, 0xb9ab93));
  if (level === 'far') farLevel(meshes);
  scene.add(...meshes);
  return scene;
}

export const camera = new THREE.PerspectiveCamera(30, 4 / 3, 0.1, 400);
export const look = (from, to, fov) => { camera.position.set(...from); camera.fov = fov; camera.updateProjectionMatrix(); camera.lookAt(...to); };

// a scene drawn from `from` looking at `to` (tools/bench/street_lamps.js)
export function shoot(scene, from, to, fov) { look(from, to, fov); renderer.render(scene, camera); return camera; }

export const gl = () => renderer;
export function init(w = 480, h = 360) {
  if (!renderer) { renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); document.body.append(renderer.domElement); }
  renderer.setPixelRatio(1); renderer.setSize(w, h); camera.aspect = w / h;
}
// cells: [[caption, draw()], ...] onto one picture, `across` in a row; a JPEG's data URL
export function compose(title, cells, across, w, h) {
  const c = document.createElement('canvas'), n = Math.ceil(cells.length / across);
  c.width = across * w; c.height = n * (h + 20) + 26;
  const g = c.getContext('2d');
  g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = '#111'; g.font = 'bold 15px sans-serif'; g.fillText(title, 6, 18);
  g.font = '13px sans-serif';
  cells.forEach(([caption, draw], i) => {
    const x = (i % across) * w, y = 26 + Math.floor(i / across) * (h + 20);
    draw();
    g.fillStyle = '#111'; g.fillText(caption, x + 6, y + 14);
    g.drawImage(renderer.domElement, x + 1, y + 20, w - 2, h - 1);
  });
  return c.toDataURL('image/jpeg', 0.86);
}

export function supportSheet(id) {
  const def = SUPPORTS[id], w = 480, h = 360, [lx, lz] = def.look, k = def.wideView ?? 1;
  init(w, h);
  const near = supportScene(def, 'near'), far = supportScene(def, 'far'), shot = (scene, from, to, fov) => () => { look(from, to, fov); renderer.render(scene, camera); };
  const up = def.up ?? 0, three = [[lx - 9 * k, 1.9, lz + 14 * k], [lx * 0.6, 4.4 + up, lz], 36 + 6 * up];
  const withTram = () => { near.add(theTram()); look([lx - 11, 2.2, lz + 13], [lx * 0.5, 3.6 + up, lz], 38 + 6 * up); renderer.render(near, camera); near.remove(tram); };
  return compose(`${id}: ${def.title}`, [
    ['front, along the track', shot(near, [0, 3.4, 20], [0, 4.4 + up, 0], 31 + 7 * up)],
    ['side', shot(near, [def.walls ? -6.4 : lx - 22, 3.4, 0.01], [lx, 4.4, 0], def.walls ? 42 : 34 + 6 * up)],
    ['three-quarter', shot(near, ...three)],
    ['beside a T3', withTram],
    ['close', shot(near, def.detail[0], def.detail[1], 50)],
    [`the far level (drawn past ${supports.SWITCH} m), the same camera as three-quarter`, shot(far, ...three)],
  ], 3, w, h);
}

// the game's street signal heads (src/streetLights.js), those round the origin drawn
const streetLights = (heads, kind) => { const L = new StreetLights(heads, kind); L.near(0, 0); return L.group; };
// what the game draws today in the same place, for the sheets' last cell
function today(kind) {
  if (!kind) return null;
  const h = [{ x: 0, z: 0, h: 0, face: 0 }];
  if (kind === 'car' || kind === 'walk') return streetLights(h, kind);
  const s = makeTramSignal({ distant: kind === 'distant' }); s.userData.set('stop'); return s;
}
function signalScene(def, { night = false, level = 'near', aspect = def.aspects[0], object = null } = {}) {
  const scene = new THREE.Scene(); lights(scene, night); street(scene, false);
  if (object) { scene.add(object); return scene; }
  const kit = new signals.SignalKit(), i = kit.add(def.unit(), { x: 0, z: 0, h: 0, face: 0 }), meshes = kit.meshes();
  kit.set(i, ...aspect);
  if (level === 'far') farLevel(meshes);
  scene.add(...meshes);
  return scene;
}
export function signalSheet(id) {
  const def = SIGNALS[id], w = 300, h = 300, x = def.x ?? 0, cells = [];
  init(w, h);
  const d = (def.tall / 2) / Math.tan(11 * Math.PI / 180) * 1.12;
  const cam = (deg, up = -0.12, y = def.y, k = 1) => { const f = deg * Math.PI / 180; look([x + d * k * Math.sin(f), y + d * k * up, d * k * Math.cos(f)], [x, y, 0.1], 22); };
  const cell = (caption, scene, aim) => cells.push([caption, () => { aim(); renderer.render(scene, camera); }]);
  const day = signalScene(def);
  cell('front', day, () => cam(0));
  cell('side', day, () => cam(90, 0));
  cell('three-quarter', day, () => cam(38));
  cell('back', day, () => cam(215, 0));
  cells.push(['beside a T3 and a person', () => {
    const t = theTram(), p = makePerson(1), was = t.position.x;
    t.position.x = was - 4.4; p.position.set(1.0, -0.15, 0.4); day.add(t, p);
    look([4.5, 2.0, 13], [-1.2, 2.2, 0], 32); renderer.render(day, camera);
    day.remove(p, t); t.position.x = was;
  }]);
  cell('the far level, three-quarter', signalScene(def, { level: 'far' }), () => cam(38));
  if (def.old) {
    // (today's tram heads are too large for the cell: drawn from half as far again)
    const k = def.oldY > 3 ? 1.5 : 1;
    cell(`the game today, front${k > 1 ? `, at 1 : ${k} of the scale` : ', the same scale'}`, signalScene(def, { object: today(def.old) }), () => cam(0, -0.12, def.oldY ?? def.y, k));
  }
  while (cells.length % 5) cells.push(['', () => { renderer.setClearColor(0xffffff); renderer.clear(); }]);
  for (const night of [false, true]) for (const a of def.aspects) {
    const o = a[1] ? ` ${Object.entries(a[1]).map(([k, v]) => (v === true ? k : `${k} ${v}`)).join(' ')}` : '';
    cell(`${night ? 'night' : 'day'}: ${a[0]}${o}`, signalScene(def, { night, aspect: a }), () => cam(16));
  }
  return compose(`${id}: ${def.title}`, cells, 5, w, h);
}

// ---- the parts' measures, for the test and the docs' table
// (also tools/bench/street_lamps.js)
export const measureOne = (g) => {
  if (!g) return null;
  const p = g.attributes.position, ix = g.index, A = V(0, 0, 0), B = V(0, 0, 0), C = V(0, 0, 0), N = V(0, 0, 0), n = V(0, 0, 0);
  let bad = 0, flipped = 0, finite = true;
  for (let i = 0; i < p.count * 3; i++) finite &&= Number.isFinite(p.array[i]);
  for (let i = 0; i < ix.count; i += 3) {
    const q = [ix.getX(i), ix.getX(i + 1), ix.getX(i + 2)];
    A.fromBufferAttribute(p, q[0]); B.fromBufferAttribute(p, q[1]); C.fromBufferAttribute(p, q[2]);
    N.crossVectors(B.clone().sub(A), C.clone().sub(A));
    if (N.length() < 1e-8) { bad++; continue; }
    n.set(0, 0, 0); for (const k of q) n.add(V(g.attributes.normal.getX(k), g.attributes.normal.getY(k), g.attributes.normal.getZ(k)));
    if (N.dot(n) <= 0) flipped++;
  }
  g.computeBoundingBox();
  const b = g.boundingBox;
  return { triangles: ix.count / 3, vertices: p.count, bad, flipped, finite, min: b.min.toArray(), max: b.max.toArray() };
};
export function measure() {
  const one = measureOne;
  const of = (keys, f) => Object.fromEntries(keys.map((k) => [k, { near: one(f(k, 'near')), far: one(f(k, 'far')) }]));
  return { supports: of(supports.PARTS, supports.supportPart), signals: of(signals.PARTS, signals.signalPart),
    lamps: Object.fromEntries(signals.LAMP_KINDS.map((k) => [k, one(signals.lampPart(k))])) };
}

// How many pixels of each part show the back of a face from outside: the winding judged by what is seen, not by the normals,
// which src/solids.js makes from the winding. The supports from all round and above, the signals from before and above, none
// from the side a part is open on against what carries it (OPEN). `turned`: with the i-th triangle turned round, to see that the check would tell.
const GROUPS = [['support', supports.PARTS, supports.supportPart, null], ['signal', signals.PARTS, signals.signalPart, /^(post|mast|arm)$/]];
const OPEN = { 'support arm': -1, 'support rope-end': -1, 'support rosette': -1, 'signal arm': 1, 'signal mast': -1 }; // (along x)
export function insideOut(key = null, turned = -1, groups = GROUPS) {
  const W = 240; init(W, W);
  const back = new THREE.MeshBasicMaterial({ color: 0xff0000, side: THREE.BackSide, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 8 }), front = new THREE.MeshBasicMaterial({ color: 0x00ff00, side: THREE.FrontSide }), out = {};
  const c = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 100), gl = renderer.getContext(), px = new Uint8Array(W * W * 4), scene = new THREE.Scene();
  const look = (g, all, open) => {
    const dirs = all.filter(([az, el]) => !open || Math.sin(az) * Math.cos(el) * open < 0.02);
    if (turned >= 0) { g = g.clone(); g.setIndex(g.index.clone()); const a = g.index.array, t = a[turned * 3]; a[turned * 3] = a[turned * 3 + 1]; a[turned * 3 + 1] = t; }
    const b = new THREE.Box3().setFromBufferAttribute(g.attributes.position), mid = b.getCenter(V(0, 0, 0)), size = b.getSize(V(0, 0, 0)), views = size.y > 4 * size.x ? [0.1, 0.5, 0.9] : size.x > 4 * size.y ? [0.05, 0.5, 0.95] : [0.5];
    const r = views.length > 1 ? Math.max(0.5, Math.max(size.x, size.y) / 6) : size.length() / 2; let red = 0;
    // (the back faces first, so that a sheet drawn from both sides shows its front)
    const A = new THREE.Mesh(g, back), B = new THREE.Mesh(g, front); A.renderOrder = 0; B.renderOrder = 1; scene.clear(); scene.add(A, B); scene.background = new THREE.Color(0);
    for (const v of views) for (const [az, el] of dirs) {
      const at = views.length < 2 ? mid : size.y > size.x ? V(mid.x, b.min.y + v * size.y, mid.z) : V(b.min.x + v * size.x, mid.y, mid.z);
      const d = V(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el));
      c.left = c.bottom = -r; c.right = c.top = r; c.updateProjectionMatrix(); c.position.copy(at).addScaledVector(d, 40); c.lookAt(at);
      renderer.render(scene, c); gl.readPixels(0, 0, W, W, gl.RGBA, gl.UNSIGNED_BYTE, px);
      for (let i = 0; i < px.length; i += 4) if (px[i] > 128 && px[i + 1] < 64) red++;
    }
    return red;
  };
  const round = [0, 1, 2, 3, 4, 5, 6, 7].flatMap((i) => [[i * Math.PI / 4 + 0.1, 0.05], [i * Math.PI / 4 + 0.1, 0.9]]), before = [-1.1, -0.5, 0.05, 0.6, 1.2].flatMap((a) => [[a, 0.05], [a, 0.7]]);
  for (const [group, keys, f, posts] of groups) for (const k of keys) for (const lv of ['near', 'far']) {
    const g = (!key || key === `${k}/${lv}`) && f(k, lv);
    if (g) out[`${k}/${lv}`] = look(g, !posts || posts.test(k) ? round : before, OPEN[`${group} ${k.split(':')[0]}`]);
  }
  return out;
}

// what the parts' joints keep: a bent pipe's thickness either side of a corner (src/solids.js pipe: each corner's ring lies r
// from the leg's axis and from the beam's), and the stay's foot at the eye an arm carries, however far it is stretched
export function joints() {
  const D = supports.DIM, out = { gate: 0, eye: 0 };
  const r = 0.12, bent = new Solid().pipe([[-3, 0], [-3, 6], [3, 6], [3, 0]], r, 8).geometry('bent').attributes.position;
  for (let i = 0; i < bent.count; i++) {
    const x = Math.abs(bent.getX(i)) - 3, y = bent.getY(i) - 6, z = bent.getZ(i);
    if (y > -1) out.gate = Math.max(out.gate, Math.abs(Math.hypot(x, z) - r), Math.abs(Math.hypot(y, z) - r));
  }
  for (let L = 2; L < 9.8; L += 0.37) {
    const k = new supports.SupportKit(); k.arm(V(0, 6, 0), V(L, 6, 0), 8);
    const [[key, [[M]]]] = k.parts, p = supports.supportPart(key).attributes.position; let top = -1, sum = 0, n = 0;
    for (let i = 0; i < p.count; i++) { if (p.getX(i) < 1) continue; const y = p.getY(i); if (y > top + 1e-6) { top = y; sum = n = 0; } if (y > top - 1e-6) { sum += p.getX(i); n++; } }
    out.eye = Math.max(out.eye, Math.abs(V(sum / n, 0, 0).applyMatrix4(M).x - k.ropes[1].x));
  }
  return out;
}

export const count = (meshes, camera = null) => {
  let triangles = 0, calls = 0, lines = 0;
  const f = camera && new THREE.Frustum().setFromProjectionMatrix(new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
  for (const m of meshes) {
    if (m.isInstancedMesh && !m.count) continue;
    if (f && !f.intersectsObject(m)) continue;
    calls++;
    if (m.isLineSegments) lines += m.geometry.attributes.position.count / 2;
    else triangles += (m.geometry.index ?? m.geometry.attributes.position).count / 3 * (m.count ?? 1);
  }
  return { triangles, calls, lines };
};

// the heads of a middling junction, each drawn by today's models and by the kit: draw calls and triangles
export function signalCost(tramHeads = 6, cars = 12, walkers = 16) {
  const at = (n) => Array.from({ length: n }, (_, i) => ({ x: i * 3, z: 0, h: 0, face: 0 })), flat = (g) => { const l = []; g.traverse((o) => { if (o.isMesh) l.push(o); }); return l; };
  const old = [...at(tramHeads).flatMap(() => flat(makeTramSignal())), ...flat(streetLights(at(cars), 'car')), ...flat(streetLights(at(walkers), 'walk'))];
  const kit = new signals.SignalKit();
  for (const p of at(tramHeads)) kit.add(signals.tramPost(), p);
  for (const p of at(cars)) kit.add(signals.carPost(), p);
  for (const p of at(walkers)) kit.add(signals.walkPost(), p);
  return { tramHeads, cars, walkers, today: count(old), near: count(kit.meshes()), far: count(kit.meshes({ level: 'far' })) };
}

// The ends of ropes, hangers and Vs that hold nothing: each has to lie on the contact wire, on another rope, on a plain
// bracket's tube or at a support's place, within 1 cm; at a support's place
// it has to be at a height the build ties a span at there (with the models up to 0.5 m over it: the cables' own rope). And the hangers left between a rope and its wire's V, m
export function hanging(P, rec, sup = null) {
  const lines = (o) => { const a = o.meshes.find((m) => m.isLineSegments).geometry.attributes.position, s = []; for (let i = 0; i < a.count; i += 2) s.push([0, 1].map((k) => V(a.getX(i + k), a.getY(i + k), a.getZ(i + k)))); return s; };
  // (an anchor with no height of its own takes its span's other's)
  const ends = new Map(), each = (r) => [[r.edge, r.span, 0, 0, r.hz], ...(r.also || [])];
  for (const r of rec) for (const [e, m, , , h] of each(r)) ends.set(`${e}:${m}`, [...(ends.get(`${e}:${m}`) || []), h]);
  const heights = (r) => each(r).flatMap(([e, m, , , h]) => (Number.isFinite(h) ? [h] : ends.get(`${e}:${m}`).filter(Number.isFinite)));
  const o = buildOverhead(P, rec, sup), all = lines(o), first = lines(buildOverhead(P, [])).length, M = new THREE.Matrix4();
  const tubes = sup ? [] : o.meshes.filter((m) => m.isInstancedMesh && m.count === o.tubes && m.geometry.parameters.height === 1).flatMap((m) => Array.from({ length: m.count }, (_, i) => { m.getMatrixAt(i, M); return [V(0, -0.5, 0).applyMatrix4(M), V(0, 0.5, 0).applyMatrix4(M)]; }));
  const tied = (e) => rec.some((r) => (Math.hypot(r.x - e.x, -r.y - e.z) < 0.02 || r.ties?.some((t) => Math.hypot(t[0] - e.x, -t[1] - e.z) < 0.02))
    && heights(r).some((h) => e.y > h - 0.01 && e.y < h + (sup ? 0.5 : 0.01)));
  const segs = [...all, ...tubes].map((s) => new THREE.Line3(...s)), box = segs.map((s) => new THREE.Box3().setFromPoints([s.start, s.end]).expandByScalar(0.01)), q = V(0, 0, 0), loose = [], drops = [];
  for (let i = first; i < all.length; i++) {
    const [a, b] = all[i];
    if (Math.hypot(a.x - b.x, a.z - b.z) < 1e-4) drops.push(a.distanceTo(b));
    for (const e of [a, b]) {
      if (tied(e)) continue;
      if (!segs.some((s, k) => k !== i && box[k].containsPoint(e) && s.closestPointToPoint(e, true, q).distanceTo(e) < 0.01)) loose.push([e.x, e.y, e.z].map((v) => +v.toFixed(2)));
    }
  }
  drops.sort((x, y) => x - y);
  return { spans: o.spans, bent: o.bent, ends: 2 * (all.length - first), loose, hangers: drops.length, longest: +(drops[drops.length - 1] ?? 0).toFixed(2) };
}
// two tracks round a curve of 25 m on a grade of 8 %, the outer one 0.1 m higher; masts that do not stand square to them,
// arms on the inner side; and the heights of a rope over wires of different height
export function ropes() {
  const R = [25, 28], P = R.map((r, i) => {
    const p = [], m = [];
    for (let k = 0; k <= 24; k++) { const f = k * 0.07; p.push([r * Math.cos(f), r * Math.sin(f), 200 + 0.08 * 25 * f + 0.1 * i]); m.push(k ? m[k - 1] + Math.hypot(p[k][0] - p[k - 1][0], p[k][1] - p[k - 1][1]) : 0); }
    return { edge: i, p, m, w: p.map(() => WIRE), under: [] };
  });
  const sup = (r, f, slip, side, style, both = true) => { const z = 200 + 2 * f; return { kind: 'catenary_pole', x: r * Math.cos(f + slip), y: r * Math.sin(f + slip), gz: z, style, edge: 0, span: 25 * f, side, lat: Math.abs(r - 25), hz: z + 0.1 + HANG,
    also: both ? [[1, 28 * f, side, Math.abs(r - 28), z + 0.1 + HANG]] : [] }; };
  const spans = [0.3, 0.7, 1.1].flatMap((f) => [sup(19, f, -0.08, 1, 'span'), sup(35, f, 0.08, -1, 'span')]), arms = [0.5, 0.9].map((f) => sup(20.5, f, 0.03, 1, 'arm'));
  // (a rope whose record names a track it does not cross: run to its wire all the same, and counted)
  const astray = [sup(19, 0.3, -0.08, 1, 'span'), sup(35, 0.3, 0.08, -1, 'span')];
  for (const r of astray) r.also[0][1] = 28 * 0.7;
  // (ropes over up to six wires at any heights under the line between their ends: none bends downwards, none lies lower
  // over a wire than ROPE_LEAST)
  let seed = 7, sag = Infinity, over = Infinity;
  const rnd = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  for (let i = 0; i < 20000; i++) {
    const L = 8 + 30 * rnd(), za = 6.2 + 1.2 * rnd(), zb = za + rnd() - 0.5, hangs = Array.from({ length: 1 + Math.floor(6 * rnd()) }, () => ({ d: 0.5 + (L - 1) * rnd(), w: 4.2 + 1.3 * rnd() })).sort((p, q) => p.d - q.d);
    const ys = ropeHeights(L, za, zb, hangs), p = [[0, za], ...hangs.map((h, k) => [h.d, ys[k]]), [L, zb]];
    hangs.forEach((h, k) => { over = Math.min(over, ys[k] - h.w); });
    for (let k = 1; k + 1 < p.length; k++) { const [a, b, c] = [p[k - 1], p[k], p[k + 1]]; sag = Math.min(sag, a[1] + (c[1] - a[1]) * (b[0] - a[0]) / (c[0] - a[0]) - b[1]); }
  }
  return { plain: hanging(P, [...spans, ...arms]), models: hanging(P, spans, supports), astray: hanging(P, astray), random: { sag: +sag.toFixed(6), over: +over.toFixed(3) },
    heights: [[[5, 5.34], [8, 5.34]], [[5, 5.34], [8, 5.5], [11, 5.34]], [[1.5, 5.34]], [[6, 4.5]]].map((h) => ropeHeights(16, HANG, HANG, h.map(([d, w]) => ({ d, w }))).map((v) => +v.toFixed(3))) };
}
// masts on ground `d` m over a straight track's rail, the rope tied where the build ties it (tools/tile_features.py CLEAR,
// RISE): how far each stands out of the ground, plain and with the models, and the models' foot over the ground
export function sunkMasts() {
  const track = [{ edge: 0, p: [[0, 0, 200], [40, 0, 200]], m: [0, 40], w: [WIRE, WIRE], under: [] }], M = new THREE.Matrix4();
  return [0, 1.9, 2.5, 3, 4.3, 6.34, 9].map((d) => {
    const t = 200 + HANG, z = 200 + d, rec = [[7, z, 1, t >= z + 0.3 ? t : z + 1], [-7, 200, -1, t]].map(([y, gz, side, hz]) => ({ kind: 'catenary_pole', x: 20, y, gz, style: 'span', edge: 0, span: 20, side, lat: 7, hz }));
    const read = (o, ours, len) => { for (const m of o.meshes) for (let i = 0; m.isInstancedMesh && ours(m) && i < m.count; i++) { m.getMatrixAt(i, M); const e = M.elements; if (Math.abs(e[14] + 7) < 0.01) return [e[13] + e[5] * len[1] - z, e[13] + e[5] * len[0] - z].map((v) => +v.toFixed(2)); } return null; };
    const a = buildOverhead(track, rec), b = buildOverhead(track, rec, supports);
    return { d, plain: read(a, (m) => m.geometry.parameters?.height === 7.4, [-3.7, 3.7])[0], models: read(b, (m) => m.name.startsWith('support:mast'), [0, supports.DIM.mastHeight]), sunk: a.sunk };
  });
}
async function tileParts(name) {
  const index = await (await fetch('/data/tiles.json')).json(), f = readObjects(await (await fetch(`/data/tiles/${name}.objects.bin`)).arrayBuffer()), rails = f.layer('tracks'), feats = new Features(f.layer('features').header);
  return [pieces(rails.header, new Float32Array(rails.buf, rails.at, (rails.end - rails.at) >> 2), index.layers.tracks.fields, !!index.layers.tracks.roofs), ['catenary_pole', 'wall_rosette', 'catenary_node'].flatMap((k) => [...feats.of(k)])];
}
export async function tileRopes(name) { return hanging(...await tileParts(name)); }

// a tile's overhead line today and with the models: triangles, draw calls and wire pieces of the whole tile, and as drawn
// from a cab at each support's track point looking along the track (the mean and the worst over them)
export async function tileCost(name) {
  const index = await (await fetch('/data/tiles.json')).json();
  const f = readObjects(await (await fetch(`/data/tiles/${name}.objects.bin`)).arrayBuffer()), rails = f.layer('tracks'), ft = f.layer('features');
  const feats = new Features(ft.header), rec = [...feats.of('catenary_pole'), ...feats.of('wall_rosette'), ...feats.of('catenary_node')];
  const P = pieces(rails.header, new Float32Array(rails.buf, rails.at, (rails.end - rails.at) >> 2), index.layers.tracks.fields, !!index.layers.tracks.roofs);
  const near = new NearBatches(), t0 = performance.now(), a = buildOverhead(P, rec), t1 = performance.now(), b = buildOverhead(P, rec, supports, near), t2 = performance.now();
  const cam = new THREE.PerspectiveCamera(62, 16 / 9, 0.3, 950), seen = { today: [], models: [] };
  for (const pc of P) for (let i = 0; i + 1 < pc.p.length; i += 12) {
    const p = pc.p[i], q = pc.p[i + 1];
    cam.position.set(p[0], p[2] + 2.6, -p[1]); cam.lookAt(q[0], p[2] + 2.6, -q[1]); cam.updateMatrixWorld();
    near.update(cam, 1080, 950);
    seen.today.push(count(a.meshes, cam)); seen.models.push(count(b.meshes, cam));
  }
  const sum = (l) => ({ views: l.length, mean: Object.fromEntries(['triangles', 'calls'].map((k) => [k, Math.round(l.reduce((s, v) => s + v[k], 0) / l.length)])), max: { triangles: Math.max(...l.map((v) => v.triangles)), calls: Math.max(...l.map((v) => v.calls)) } });
  const whole = buildOverhead(P, rec, supports).meshes; // (the whole tile near: more than it ever draws)
  return { name, supports: rec.length, poles: a.poles, today: count(a.meshes), models: count(whole), nearSets: near.sets.length,
    cab: { today: sum(seen.today), models: sum(seen.models) }, ms: { today: +(t1 - t0).toFixed(1), models: +(t2 - t1).toFixed(1) } };
}

// What the near rule takes on a drive over the tiles' supports: a camera along each tile's longest track at 50 km/h, 60
// frames a second; ms of update() in a frame, over the frames, and the share of the frames that refill. `rule`: the module
export async function refillCost(names, rule = '/src/nearbatch.js') {
  const { NearBatches: Rule } = await import(rule), near = new Rule(), index = await (await fetch('/data/tiles.json')).json(), way = [];
  for (const name of names) {
    const f = readObjects(await (await fetch(`/data/tiles/${name}.objects.bin`)).arrayBuffer()), rails = f.layer('tracks'), ft = f.layer('features');
    if (!rails || !ft) continue; // (a tile without tracks or supports)
    const feats = new Features(ft.header), P = pieces(rails.header, new Float32Array(rails.buf, rails.at, (rails.end - rails.at) >> 2), index.layers.tracks.fields, !!index.layers.tracks.roofs);
    buildOverhead(P, ['catenary_pole', 'wall_rosette', 'catenary_node'].flatMap((k) => [...feats.of(k)]), supports, near);
    way.push(P.reduce((a, b) => (b.p.length > a.p.length ? b : a)).p);
  }
  const cam = new THREE.PerspectiveCamera(62, 16 / 9, 0.3, 950), ms = []; let refills = 0;
  for (const p of way) for (let i = 0, d = 0; i + 1 < p.length;) {
    const l = Math.hypot(p[i + 1][0] - p[i][0], p[i + 1][1] - p[i][1]);
    if (d > l) { d -= l; i++; continue; }
    cam.position.set(p[i][0] + (p[i + 1][0] - p[i][0]) * d / (l || 1), p[i][2] + 2.6, -(p[i][1] + (p[i + 1][1] - p[i][1]) * d / (l || 1)));
    const t = performance.now(); if (near.update(cam, 1080, 950)) refills++; ms.push(performance.now() - t);
    d += 50 / 3.6 / 60;
  }
  const rest = ms.slice(5).sort((a, b) => a - b), q = (f) => +rest[Math.floor(f * (rest.length - 1))].toFixed(2);
  return { rule, tiles: way.length, sets: near.sets.length, frames: ms.length, refilling: +(refills / ms.length).toFixed(3), mean: +(rest.reduce((a, b) => a + b, 0) / rest.length).toFixed(3), p99: q(0.99), max: q(1) };
}

// ---- what tools/test_street_models.py asks
export const dims = () => ({ supports: supports.DIM, signals: signals.DIM });
export function litAspects() {
  const kit = new signals.SignalKit(), t = kit.add(signals.tramPost(), { x: 0, z: 0, h: 0, face: 0 }), c = kit.add(signals.carPost(), { x: 3, z: 0, h: null, face: 1 });
  const meshes = kit.meshes(), out = { tram: {}, car: {} };
  // (read back from the meshes' colours, not from what set() was told)
  const lit = (i) => kit.units[i].lamps.filter(([kind, k, own]) => { const q = new THREE.Color(); kit.drawn.get(`lamp ${kind}`)[0].getColorAt(k, q); return q.getHex() === own.lit.getHex(); }).map(([, , own]) => own.name).sort();
  for (const [a] of TRAM) { kit.set(t, a); out.tram[a] = lit(t).join(''); }
  for (const a of [...CAR, 'dark']) { kit.set(c, a); out.car[a] = lit(c); }
  const M = new THREE.Matrix4(); meshes.find((m) => m.name === 'signal:car:200:3/near').getMatrixAt(0, M);
  out.hidden = M.getMaxScaleOnAxis();
  return out;
}
export function madeUp() {
  const out = {};
  const slant = { records: across(8, true).map((r) => (r.x > 0 ? { ...r, y: r.y + 6 } : r)) };
  for (const [id, def] of [...Object.entries(SUPPORTS), ['wall-slant', slant]]) {
    if (!def.records) continue;
    const facts = (o) => ({ spans: o.spans, arms: o.arms, poles: o.poles + 2 * o.gates, light: o.light, rosettes: o.rosettes, elsewhere: o.elsewhere, under: o.under });
    const a = buildOverhead(TRACKS, def.records), b = buildOverhead(TRACKS, def.records, supports), M = new THREE.Matrix4(), armOver = [], heights = [];
    for (const m of b.meshes) for (let i = 0; i < (m.count ?? 0) && m.isInstancedMesh; i++) {
      m.getMatrixAt(i, M);
      if (m.name.startsWith('support:arm')) armOver.push(+(M.elements[13] - WIRE).toFixed(3));
      if (m.name.startsWith('support:mast')) heights.push(+(M.elements[5] * supports.DIM.mastHeight).toFixed(2));
    }
    // (a rosette off its track's square, degrees: its rope may leave the wall at a slant, the last place's does)
    const off = b.meshes.filter((m) => m.name.startsWith('support:rosette')).flatMap((m) => Array.from({ length: m.count }, (_, i) => { m.getMatrixAt(i, M); return Math.asin(Math.min(1, Math.abs(M.elements[2]))) * 180 / Math.PI; }));
    out[id] = { today: facts(a), models: facts(b), armOver, heights, off };
  }
  return out;
}
// (a camera walked past a row of masts: each within the pictures' range drawn once, by one level)
export function splitCheck() {
  const kit = new supports.SupportKit(), near = new NearBatches(), cam = new THREE.PerspectiveCamera(62, 1, 0.3, 950), M = new THREE.Matrix4(), out = { wrong: 0, near: 0, far: 0 };
  for (let i = 0; i < 80; i++) kit.mast('three-step', V(i * 5, 0, 0), 8.5);
  const meshes = kit.meshes({ near });
  for (let x = 0; x <= 400; x += 1.7) {
    cam.position.set(x, 3, 0); near.update(cam, 1080, 950);
    const seen = new Map();
    for (const m of meshes) for (let i = 0; i < m.count; i++) {
      M.fromArray(m.instanceMatrix.array, i * 16); const k = Math.round(M.elements[12]);
      seen.set(k, (seen.get(k) || 0) + 1);
      const d = Math.abs(k - x), isNear = m.name.endsWith('/near');
      out[isNear ? 'near' : 'far']++;
      if (isNear ? d > supports.SWITCH * 1.11 : d < supports.SWITCH * 0.89) out.wrong++;
    }
    if (seen.size !== 80 || [...seen.values()].some((n) => n !== 1)) out.wrong++;
  }
  return out;
}

// ---- the viewer: a scene of the menu, turned with the mouse
export async function viewer() {
  const { OrbitControls } = await import('three/addons/controls/OrbitControls.js');
  init(innerWidth, innerHeight - 40);
  const bar = document.createElement('div'), pick = document.createElement('select'), aspect = document.createElement('select'), night = document.createElement('input'), far = document.createElement('input');
  night.type = far.type = 'checkbox';
  for (const [k, d] of [...Object.entries(SUPPORTS).map(([k, d]) => [`support ${k}`, d]), ...Object.entries(SIGNALS).map(([k, d]) => [`signal ${k}`, d])]) pick.add(new Option(`${k}: ${d.title}`, k));
  bar.append(pick, ' ', aspect, ' night ', night, ' far level ', far); bar.style.cssText = 'height:34px;font:14px sans-serif'; document.body.prepend(bar);
  const controls = new OrbitControls(camera, renderer.domElement);
  let scene = null, last = '';
  const show = () => {
    const [kind, id] = pick.value.split(' '), def = (kind === 'support' ? SUPPORTS : SIGNALS)[id], level = far.checked ? 'far' : 'near';
    if (pick.value !== last) {
      aspect.replaceChildren(...(def.aspects || []).map((a, i) => new Option(`${a[0]} ${a[1] ? JSON.stringify(a[1]) : ''}`, i)));
      if (kind === 'support') { look([def.look[0] - 9, 2, 14], [def.look[0], 4.4, 0], 40); controls.target.set(def.look[0], 4.4, 0); } else { look([1.5, def.y - 0.3, 4], [def.x ?? 0, def.y, 0], 40); controls.target.set(def.x ?? 0, def.y, 0); }
      last = pick.value;
    }
    scene = kind === 'support' ? supportScene(def, level) : signalScene(def, { night: night.checked, level, aspect: def.aspects[+aspect.value || 0] });
    controls.update();
  };
  for (const e of [pick, aspect, night, far]) e.addEventListener('change', show);
  show();
  renderer.setAnimationLoop(() => renderer.render(scene, camera));
}
