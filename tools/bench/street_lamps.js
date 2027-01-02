// SPDX-License-Identifier: AGPL-3.0-or-later
// The street lamps drawn alone (#1089), for tools/street_lamps.py and tools/test_street_lamps.py: a contact sheet a type
// by day and by night, the parts' measures, what a tile's lamps cost and what src/lampModels.js LampField draws of
// made-up tiles. The scene, the lights and the T3 beside a lamp are tools/bench/street_models.js's.
import * as THREE from 'three';
import * as M from '/tools/bench/street_models.js';
import * as supports from '/src/supportModels.js';
import { DIM, PARTS, lampLevel, HEADS, PAINTS, SWITCH, REACH, LampField, lampPart, partOf } from '/src/lampModels.js';
import { FIGURES } from '/src/xmasModels.js';
import { NightLight, NIGHT_CODE, headlights, streetLight } from '/src/nightLight.js';
import { addCode } from '/src/litMaterials.js';
import { DEEP, lightAt } from '/src/sun.js';
import { lampsOf, readObjects, TileObjects } from '/src/tileObjects.js';
import { bridgeModels, replacesShaft, daylightHeads, paintRecords } from '/src/bridgeModels.js';
import { Features } from '/src/features.js';

export const TITLES = {
  crook: 'swan-neck lamp on its own column (the most common)', level: 'lamp with a level arm, dark green', lantern: 'historic lantern on a stepped mast',
  park: 'park and platform lamp', head: 'one luminaire on an overhead mast', twin: 'two luminaires on an overhead mast (Štefánikův most)',
  quad: 'four luminaires on an overhead mast (Hlávkův most)', 'lantern-head': 'the lantern on an overhead mast (most Legií)',
  span: 'luminaires on a wire across the street (Vodičkova, Jindřišská)',
};
export const FIGURE_TITLES = { star: 'star with two tails (Na Poříčí)', comet: 'comet (Hartigova)', angel: 'flying angel (Hartigova)', girl: 'girl angel (Hartigova)', bell: 'bell (Hartigova)',
  tree: 'tree (Seifertova)', gift: 'gift (Seifertova)', reindeer: 'reindeer (Seifertova)', snowman: 'snowman (Seifertova)', nicholas: 'St Nicholas (Seifertova)', church: 'church (Seifertova)',
  carp: 'carp with a crown (Seifertova, winter 2025)', ribbon: 'ribbon with a snowflake (Hartigova)', wave: 'wave with three snowflakes (Hartigova, autumn 2025)', sheaf: 'sheaf of stars (Bělohorská)',
  fountain: 'fountain of stars (Senovážné náměstí, Jindřišská)', arc: 'arc of five stars (Palmovka)', trio: 'three stars (Masarykovo nábřeží)', band: 'band with two stars (Havlíčkova)',
  kite: 'kite of scrolls (Kobylisy)', butterfly: 'butterfly (Kobylisy)' };
const TYPE = { head: 'crook', 'lantern-head': 'lantern' }, X = -5.6; // (a lamp left of the tracks, its arm over the street)

// the lamps of a sheet: one every 25 m along the street, as records a tile would carry; a wire between houses 24 m apart has two
const WIRE = [-12, 12, (12 + X) / 24, (12 - X) / 24];
const row = (part, xmas) => [-50, -25, 0, 25, 50].map((y) => ({ xmas, lamp: TYPE[part] ?? part, lampBy: 'fact', x: X, y, gz: 0, heading: 90, mast: HEADS.includes(part) ? [X, y] : undefined, wire: part === 'span' ? [WIRE[0], y, WIRE[1], y, WIRE[2], WIRE[3]] : undefined }));
// a sheet's scene after dark, as src/daylight.js has a ride's: the night's sky, the lamps up, their light in every material
let lit = null;
function dark(s, field) {
  const L = lightAt(DEEP), sky = new THREE.Color().setRGB(...L.sky, THREE.SRGBColorSpace);
  s.background = sky; s.fog.color.copy(sky);
  s.traverse((o) => { if (o.isHemisphereLight) o.intensity = 1.6 * L.hemi; else if (o.isDirectionalLight) o.intensity = 1.6 * L.sun; });
  addCode(NIGHT_CODE); streetLight(1);
  field.shine(1, lit ??= new NightLight());
}
const day = () => { addCode(null); streetLight(0); new LampField(new THREE.Group()); };

function scene(part, night, level, xmas) {
  const s = new THREE.Scene(), g = new THREE.Group();
  M.lights(s, false); M.street(s); s.add(g);
  const f = new LampField(g);
  s.fog = new THREE.Fog(0xc9d3db, 300, 900);
  if (night) dark(s, f);
  f.set('a', row(part, xmas));
  if (HEADS.includes(part)) {
    const k = new supports.SupportKit();
    for (const r of row(part)) k.mast('three-step', new THREE.Vector3(r.x, 0, -r.y), DIM.lantern[1][1], PAINTS[part === 'lantern-head' ? 'green' : part === 'twin' ? 'light' : 'grey']);
    s.add(...k.meshes());
  }
  return (from, to, fov, tram = false) => {
    if (tram) s.add(M.theTram());
    if (night) s.traverse((o) => { for (const m of o.material ? [o.material].flat() : []) m.needsUpdate = true; }); // (the tram's and the lamps' are the day sheets' too)
    f.update({ position: new THREE.Vector3(...from) }, 900, M.gl());
    if (level === 'far') for (const [k, m] of f.meshes) if (k.endsWith('/near')) m.geometry = lampPart(k.split('/')[0], 'far');
    M.shoot(s, from, to, fov);
    if (tram) s.remove(M.theTram());
  };
}

export function sheet(part) {
  const w = 480, h = 420, by = scene(part, false), far = scene(part, false, 'far'), top = part === 'park' ? DIM.parkTop : part.startsWith('lantern') ? DIM.lanternTop : part === 'span' ? 9.3 : 10.7, x = X + 1;
  M.init(w, h);
  const three = [[X + 9, 1.7, 14], [X + 0.8, top * 0.5, 0], part === 'park' ? 24 : 42];
  const cells = [
    ['across the street', () => by([X + 1, top / 2, 26], [X + 1, top / 2, 0], part === 'park' ? 15 : 27)],
    ['along it, from the tracks', () => by([X + 20, top / 2, 0.01], [X, top / 2, 0], part === 'park' ? 18 : 33)],
    ['beside a T3', () => by([-13, 1.7, 17], [-2.5, top * 0.42, 0], 44, true)],
    ['the head', () => (part === 'span' ? by([X + 0.7, top - 1.4, 2.4], [X, top - 0.8, 0], 26) : by([x + 3, top - 2.5, 4.5], [x, top - 0.8, 0], part === 'park' ? 22 : 38))],
    part === 'span' ? ['from the pavement', () => by([X - 2, 1.7, 16], [X + 1, top - 0.8, 0], 12)] : ['the foot', () => by([X + 2.2, 1.6, 2.6], [X, 0.7, 0], 42)],
    [`the far level (past ${SWITCH} m), the camera of the last`, () => far(...three)],
    ['three-quarter', () => by(...three)],
  ];
  // (last: a lit field sets the shared material's uniform)
  let night = null;
  cells.push(['lit, after dark', () => { night = scene(part, true); night(...three); }]);
  cells.push(['lit, down the street', () => night([-1.5, 2.6, 62], [-2.5, 4.5, 0], 40)]);
  const out = M.compose(`${part}: ${TITLES[part]}`, cells, 3, w, h);
  day(); // (again)
  return out;
}

// a Christmas figure's sheet: on the mast or column it hangs from, as on the photos
export function figureSheet(key) {
  const w = 480, h = 420, part = key === 'star' ? 'level' : 'head', [lo, hi, out] = DIM[key], mid = (lo + hi) / 2, x = X + out / 2, by = scene(part, false, null, key), far = scene(part, false, 'far', key);
  M.init(w, h);
  const close = [[x, 1.7, 9], [x, mid, 0], 26], three = [[X + 9, 1.7, 14], [X + 0.8, 5.3, 0], 42];
  const cells = [['close, from the pavement', () => by(...close)], ['three-quarter', () => by(...three)], ['beside a T3', () => by([-13, 1.7, 17], [-2.5, 4.5, 0], 44, true)],
    [`the far level (past ${SWITCH} m), the camera of the last but one`, () => far(...three)]];
  let night = null;
  cells.push(['lit, close', () => { night = scene(part, true, null, key); night(...close); }], ['lit, three-quarter', () => night(...three)], ['lit, beside a T3', () => night([-13, 1.7, 17], [-2.5, 4.5, 0], 44, true)],
    ['lit, down the street', () => night([-1.5, 2.6, 62], [-2.5, 4.5, 0], 40)], ['lit, from behind', () => night([x - 1, 1.7, -9], [x, mid, 0], 40)]);
  const url = M.compose(`${key}: ${FIGURE_TITLES[key]}`, cells, 3, w, h);
  day();
  return url;
}

// the light on the street read back from its picture: [at a lamp's foot, a height away, past its edge, in the beam 12 m
// ahead, behind the tram], the ground's height it keeps, and how often it is drawn as the camera stands and moves
export function nightCheck() {
  M.init(64, 64);
  const n = new NightLight(), r = M.gl(), cam = (x) => ({ position: new THREE.Vector3(x, 210, 0) }), buf = new Uint16Array(4);
  const at = (x, z) => { r.readRenderTargetPixels(n.target, Math.floor((x + 192) / 0.75), Math.floor((z + 192) / 0.75), 1, 1, buf); return [...buf].map((v) => THREE.DataUtils.fromHalfFloat(v)); };
  n.set([[30, 30, 204, 10, 0xffffff, 1]]);
  n.update(r, cam(0));
  const out = { foot: at(30.3, 30.3), away: at(40.3, 30.3)[0], past: at(70, 30)[0], draws: [n.draws] };
  n.update(r, cam(3)); out.draws.push(n.draws);
  n.update(r, cam(10)); out.draws.push(n.draws);
  return Object.assign(out, ground());
}

// a grey ground in the dark as its material draws it (red, 0 to 255): with the lamps' code and the lamps off against the
// same ground without the code; under a lamp; in our headlights 12 m ahead, behind the tram, with them off
function ground() {
  const r = M.gl(), s = new THREE.Scene(), g = new THREE.PlaneGeometry(400, 400).rotateX(-Math.PI / 2), px = new Uint8Array(4);
  const mesh = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ color: 0x808080 })), cam = new THREE.OrthographicCamera(-40, 40, 40, -40, 1, 100);
  mesh.position.y = 200; s.add(mesh, new THREE.HemisphereLight(0xffffff, 0xffffff, 0.3));
  cam.position.set(0, 210, 0); cam.up.set(0, 0, -1); cam.lookAt(0, 200, 0);
  const at = (x, z) => { r.setRenderTarget(null); r.render(s, cam); const gl = r.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    gl.readPixels(Math.floor((x + 40) / 80 * w), Math.floor((40 - z) / 80 * h), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); return px[0]; };
  const n = new NightLight();
  n.set([[30, 30, 200, 10, 0xffffff, 1]]); n.update(r, cam);
  const out = { bare: at(0, -12) };
  addCode(NIGHT_CODE); mesh.material.needsUpdate = true;
  out.off = [at(0, -12), at(30, 30)];
  streetLight(1); out.dark = at(0, -12); out.lamp = at(30, 30);
  headlights(0, 0, 200, 0, -2); out.beam = at(0, -12); out.behind = at(0, 8);
  headlights(0, 0, 200, 0, -2, 0); out.beamOff = at(0, -12);
  day();
  return out;
}

// Two tiles, one shared post on the seam, one quay light below. The lamp field draws only
// the bridge head by day with generic lamps off, both at night and neither after unload.
export async function bridgeCheck() {
  const { NearBatches } = await import('/src/nearbatch.js');
  const r = { id: 'test', profile: 'iron', pitch: 2, axis: [0, 0, 12, 0], level: [[0, 201], [12, 201]],
    left: [[[0, 7], [12, 7]]], right: [[[0, -7], [4, -7]], [[8, -7], [12, -7]]], head: 'pendants' };
  const top = new Float32Array([0, 7, 201, 12, 7, 201, 12, 5, 201, 0, -7, 201, 12, -7, 201, 12, -5, 201]);
  const deck = { header: { o: [0, 0, 0], classes: ['sidewalk'], runs: [[6]] }, at: 0, end: top.byteLength, buf: top.buffer };
  const masts = new Map([['6,6', { x: 6, y: 6, zg: 200.35, stood: 7.7 }]]);
  const point = { id: 'a', x: 6, y: 6, gz: 201, lampBy: 'bridge', headingFrom: 'test', mast: [6, 6], lamp: 'pendants', heading: 90 };
  const quay = { id: 'quay', x: 6, y: 6, gz: 190 };
  const lamps = [point, { id: 'b', x: 6.1, y: 6, gz: 201, lamp: 'none', lampBy: 'same' }, quay];
  const cam = new THREE.PerspectiveCamera(), field = new LampField(new THREE.Group(), { days: false });
  const tile = (a, b) => {
    const near = new NearBatches();
    const d = bridgeModels([r], deck, [a, -10, b, 10], new THREE.MeshLambertMaterial(), near, b > 6 ? lamps : [], b > 6 ? masts : new Map());
    if (d.trim || top[2] !== 201) throw new Error('paving and shell corrections belong in the build');
    field.set(a, d.lamps, masts);
    near.update(cam, 900, 950);
    const xs = [];
    for (const mesh of d.meshes) for (let i = 0; i < mesh.count; i++) xs.push(mesh.instanceMatrix.array[16 * i + 12]);
    return xs.sort((a, b) => a - b);
  };
  // Keep the wire support and all its coordinates. Only the matching blade replaces a
  // stock shaft. An interior support and a lower light must still survive unchanged.
  const { buildOverhead } = await import('/src/tileOverhead.js');
  const white = { ...r, profile: 'white', head: 'flat', path: [135, 74, 63], pathInfill: [[4.7, 7]] };
  const supports = [6, 0].map((y) => ({ kind: 'catenary_pole', x: 6, y, gz: 200.35, rope: 207.55 }));
  const overhead = (replace) => buildOverhead([], supports, null, null, null, [], true, replace);
  const blade = { ...point, lamp: 'flat', heading: 180, fixed: 'added' };
  const ordinary = { ...point, lamp: 'lantern', lampBy: 'fact', mast: [6, 0] };
  const mixed = field.paints(paintRecords([blade, ordinary], true));
  if (mixed.get('6,0') !== PAINTS.green || mixed.get('6,6') !== paintRecords([blade])[0].paint ||
      field.paints(paintRecords([blade, ordinary])).has('6,0')) throw new Error('lost or exposed street mast paint beside a bridge');
  const a = overhead(null), b = overhead(replacesShaft([blade]));
  const count = (o) => o.meshes.reduce((n, m) => n + (m.isInstancedMesh ? m.count : 0), 0);
  if (count(a) !== 2 || count(b) !== 1 || JSON.stringify([...a.masts]) !== JSON.stringify([...b.masts])) {
    throw new Error('tailored bridge shaft lost or duplicated a wire attachment');
  }
  const whole = (crossing, anchors, points) => bridgeModels([crossing], deck, [0, -10, 12, 10],
    new THREE.MeshLambertMaterial(), new NearBatches(), points, anchors);
  const cross = { kind: 'catenary_pole', style: 'span', x: 0.3, y: 6, gz: 200.35, hz: 207.55 };
  supports.push(cross, { ...cross, x: 2, gz: 190 }, { ...cross, x: 3, hz: null });
  const ends = overhead(replacesShaft([blade, { ...blade, id: 'c', mast: [0.3, 6] }]));
  if (ends.masts.size !== 3 || ends.masts.get('0.3,6')?.top !== cross.hz + 0.4) {
    throw new Error('an anchor with its track on the neighbouring tile needs its own foot and tie');
  }
  const flat = whole(white, b.masts, [quay, blade]), painted = (l, z) => flat.surface(6, l, z, 'deck');
  if (flat.lamps.length !== 2 || flat.lamps[1].lamp !== 'flat' || flat.lamps[1].heading !== 180 ||
      painted(6, 201) !== white.path || painted(6, 190) || painted(3, 201) ||
      !flat.meshes.some((m) => m.name === 'bridge:blade/near' && m.userData.total === 1) ||
      flat.review.sources.length !== 1 || !flat.review.sources[0].inferred || flat.review.sources[0].records[0] !== blade.id ||
      whole(white, b.masts, []).lamps.length || whole(white, b.masts, []).meshes.some((m) => m.name.includes('blade'))) {
    throw new Error('bridge paint, lamp tip or shaft escaped its surveyed edge');
  }
  const steel = { ...r, profile: 'steel', head: 'short',
    hangers: { ends: [1, 11], pairs: 5, lateral: 5.3, origin: 0, drift: 0, crown: [[0, 3, 210, 210], [12, 3, 211, 211]] } };
  const hanger = { id: 'hanger', x: 6, y: 1.8, gz: 201, lamp: 'light', lampBy: 'hanger' };
  const rods = whole(steel, ends.masts, [{ ...point, lamp: 'short', heading: 0 }, hanger]);
  const arch = new LampField(new THREE.Group());
  arch.set('arch', [hanger]);
  arch.shine(1); arch.update(cam, 950);
  if (arch.drawn.unseen !== 1 || arch.drawn.near || arch.drawn.glow) throw new Error('an arch light needs no column or glow');
  arch.shine(0);
  const beam = rods.meshes.find((m) => m.name === 'bridge:hanger/near');
  if (rods.lamps.length !== 2 || rods.lamps[1] !== hanger || partOf(hanger) || rods.lamps[0].heading !== 0 || !beam || beam.userData.total !== 10) {
    throw new Error('extra pole in the track bed, wrong lamp direction or missing hanger');
  }
  const pins = new Set(), matrix = new THREE.Matrix4();
  for (let i = 0; i < beam.userData.total; i++) {
    beam.getMatrixAt(i, matrix);
    const pin = new THREE.Vector3(0, 0.5, 0).applyMatrix4(matrix);
    pins.add([pin.x.toFixed(2), Math.sign(pin.z)].join());
  }
  if (pins.size !== 10) throw new Error('more than one hanger on a crown pin');
  for (const part of ['flat', 'short', 'column']) for (const level of ['near', 'far']) {
    const g = lampPart(part, level);
    if (g.userData.lights.length !== 1 || !g.attributes.position.array.every(Number.isFinite)) {
      throw new Error('missing bridge lamp or invalid head geometry');
    }
  }
  // Start the street field one part at a time with the bridge behind two other parts.
  // Count both fields at each frame, including the return to daylight.
  const street = new LampField(new THREE.Group(), { days: false, bridgeDays: false });
  street.shine(0.35);
  const { trussMaterial } = await import('/src/lampMaterials.js');
  const shader = { uniforms: {}, vertexShader: '', fragmentShader: '' };
  trussMaterial().onBeforeCompile(shader);
  if (shader.uniforms.uTruss !== lampLevel) throw new Error('truss follows a different dusk level');
  const heads = daylightHeads(new THREE.Group());
  if (lampLevel.value !== 0.35) throw new Error('daylight heads reset the street lamp level');
  street.shine(0);
  const fitting = { ...point, day: true };
  heads.set('test', [fitting], masts);
  street.set('test', [{ ...quay, lamp: 'crook' }, { ...quay, lamp: 'park' }, fitting], masts);
  const visible = (f) => f.group.visible && f.meshes.get('pendants/near')?.visible ? 1 : 0;
  const scene = { lamps: street, bridgeHeads: heads };
  for (const [standing, level] of [[false, 0], [true, 0], [true, 0], [true, 0], [true, 1], [false, 0]]) {
    street.stand(standing);
    street.shine(level);
    TileObjects.prototype.eye.call(scene, cam, 900, 950);
    if (visible(heads) + visible(street) !== 1) throw new Error('lost or doubled a bridge head at dusk');
  }
  const east = tile(6, 12), west = tile(0, 6);
  field.update(cam, 950);
  const day = field.drawn.near;
  field.set('wire', [{ ...quay, lamp: 'span', wire: [0, 6, 12, 6, 0.5] }]);
  field.update(cam, 950);
  if (field.drawn.near !== 1 || field.drawn.wires) throw new Error('street wire exposed with only bridge heads drawn');
  field.set('wire', null);
  field.shine(1); field.update(cam, 950);
  const night = field.drawn.near, glow = field.drawn.glow;
  field.set(6, null); field.set(0, null); field.update(cam, 950);
  return { east, west, day, night, glow, gone: field.drawn.near, repeat: tile(6, 12),
    lights: ['near', 'far'].map((level) => lampPart('pendants', level).userData.lights.length) };
}

export const dims = () => DIM;
export function measure() {
  return Object.fromEntries([...PARTS, ...FIGURES].map((k) => [k, Object.fromEntries(['near', 'far'].map((lv) => {
    const g = lampPart(k, lv), lit = g.attributes.lit;
    let n = 0;
    for (let i = 0; i < lit.count; i++) if (lit.getX(i) > 0.1) n++;
    return [lv, { ...M.measureOne(g), lit: n, lights: g.userData.lights, head: HEADS.includes(k) }];
  }))]));
}
export const insideOut = (key = null, turned = -1) => M.insideOut(key, turned, [['lamp', [...PARTS, ...FIGURES], lampPart, null]]);

// a digest of every part's bytes, made anew from the module with another address: the same code gives the same geometry
export async function digests(copy) {
  const mod = await import(`/src/lampModels.js?copy=${copy}`), out = {};
  for (const k of mod.PARTS) for (const lv of ['near', 'far']) {
    const g = mod.lampPart(k, lv), parts = [g.attributes.position.array, g.attributes.color.data.array, g.attributes.normal.data.array, g.index.array];
    const all = new Uint8Array(await new Blob(parts).arrayBuffer());
    out[`${k}/${lv}`] = [...new Uint8Array(await crypto.subtle.digest('SHA-256', all))].slice(0, 8).join('.');
  }
  return out;
}

// what the field draws of made-up tiles: every lamp once, near or far, none twice, none past its reach, none after its
// tile is gone; a head on its mast's top, a mast taller than usual with its head higher, on one that the ground high over
// its track hides down on what shows of it (#1234)
export function fieldCheck(types) {
  const g = new THREE.Group(), f = new LampField(g), eye = (x) => ({ position: new THREE.Vector3(x, 3, 0) }), one = (o) => ({ lamp: 'crook', lampBy: 'street', gz: 200, heading: 90, y: 0, ...o });
  const many = Array.from({ length: 200 }, (_, i) => one({ x: i * 10 }));
  f.set('a', many);
  f.set('b', [one({ x: 5, y: 20, mast: [5.2, 20] }), one({ x: 6, y: 40, lamp: 'twin', mast: [6, 40] }), one({ x: 7, y: 9, lamp: 'none', lampBy: 'same' }), one({ x: 8, y: 9, lamp: 'park', gz: undefined })],
    new Map([['6,40', { zg: 199, top: 209 }]]));
  f.update(eye(0), 950);
  const at = (k) => { const m = f.meshes.get(k), M4 = new THREE.Matrix4(); return m ? Array.from({ length: m.count }, (_, i) => { m.getMatrixAt(i, M4); return [...new THREE.Vector3().setFromMatrixPosition(M4)].map((v) => +v.toFixed(2)); }) : []; };
  const out = { first: { ...f.drawn }, near: at('crook/near').length, far: at('crook/far').length, xs: [...at('crook/near'), ...at('crook/far')].map((p) => p[0]),
    head: at('head/near'), twin: at('twin/near'), counts: f.counts(), switch: SWITCH, reach: REACH };
  out.mastPaints = [...f.paints([one({ x: 1, y: 2, lamp: 'lantern', mast: [1, 2] }), one({ x: 3, y: 4, mast: [3, 4] }), one({ x: 5, y: 6, lamp: 'lantern' })])];
  const n = f.drawn.refills;
  f.update(eye(3), 950); out.still = f.drawn.refills - n;
  f.update(eye(1000), 950); out.moved = f.drawn.refills - n; out.after = { ...f.drawn };
  f.set('a', null); f.update(eye(1000), 950); out.gone = f.drawn.near + f.drawn.far;
  const dir = new THREE.Vector3(1, 0, 0);
  f.set('c', [one({ x: 1000, heading: 0 }), one({ x: 1001, heading: 90 })]); f.update(eye(1000), 950);
  const m = new THREE.Matrix4(), mesh = f.meshes.get('crook/near');
  out.ways = [0, 1].map((i) => { mesh.getMatrixAt(i, m); return dir.clone().transformDirection(m).toArray().map((v) => +v.toFixed(3)); }); // (north is -z, east +x)
  out.unknown = partOf({ lamp: 'gone' });
  // (every type the build writes has its part, on its own column and on a mast; a paint of its own is taken)
  // (one hung on a wire has neither column nor mast, and none without its wire)
  out.types = types.filter((lamp) => lamp !== 'span').map((lamp) => [lamp, partOf({ lamp }), partOf({ lamp, mast: [0, 0] })]);
  out.loose = partOf({ lamp: 'span' });
  f.set('c', null); f.set('d', [one({ x: 1000 }), one({ x: 1001, lamp: 'crook:green' })]); f.update(eye(1000), 950);
  const c = new THREE.Color();
  out.paints = [0, 1].map((i) => { f.meshes.get('crook/near').getColorAt(i, c); return c.getHex(); });
  // (a lamp's figure hangs from the same place, its heights over the ground)
  f.set('e', [one({ x: 1002, y: 3, mast: [1002, 3], xmas: 'comet' })]); f.update(eye(1000), 950);
  out.figure = at('comet/near');
  f.set('e', null); f.set('w', [one({ x: 1007, y: 30, lamp: 'span', lampBy: 'hook', wire: [1000, 30, 1000, 50, 0.25, 0.75] })]); f.update(eye(1000), 950);
  out.hung = at('span/near'); out.wires = f.drawn.wires;
  out.line = Array.from(f.wires.geometry.attributes.position.array.slice(0, 3 * f.wires.geometry.drawRange.count)).map((v) => +v.toFixed(2));
  f.set('w', null); f.update(eye(1000), 950); out.unhung = [f.drawn.wires, f.wires.visible];
  f.set('m', [0.9, 7.1, 8.5].map((_, i) => one({ x: 1003 + i, y: 5, mast: [1003 + i, 5] })), new Map([0.9, 7.1, 8.5].map((stood, i) => [`${1003 + i},5`, { zg: 200, top: 200 + stood, stood }])));
  f.update(eye(1000), 950); out.sunk = at('head/near').map((p) => p[1]);
  // (a lamp left out with its light kept, `light`: no body and no glow by day or night, its light on the street once the lamps are
  // up; none of a lamp that is gone, none without the ground's height)
  const cast = [];
  f.set('d', null); f.set('m', null);
  f.set('u', [one({ x: 1010, y: 7, lamp: 'light', lampBy: 'roadway' }), one({ x: 1012, y: 7, lamp: 'none', lampBy: 'gone' }), one({ x: 1014, y: 7, lamp: 'light', lampBy: 'nowire', gz: undefined })]);
  f.update(eye(1010), 950); out.unseenByDay = [f.drawn.unseen, f.drawn.near + f.drawn.far];
  f.shine(1, { set: (lights) => cast.push(...lights.map((l) => l.slice(0, 6).map((v) => +v.toFixed(3)))), update() {} });
  f.update(eye(1010), 950); out.unseen = { cast: [...cast], drawn: f.drawn.unseen, bodies: f.drawn.near + f.drawn.far, glow: f.drawn.glow, counts: f.counts() };
  f.set('u', null); cast.length = 0; f.update(eye(1010), 950); out.unseenGone = [cast.length, f.drawn.unseen];
  f.shine(0, null);
  return out;
}

// what a tile's lamps are and cost, from its own file: all near, all far, and by an eye that goes round the tile's lamps
export async function tileCost(name) {
  const f = readObjects(await (await fetch(`/data/tiles/${name}.objects.bin`)).arrayBuffer()), feats = new Features(f.layer('features').header);
  const records = lampsOf(feats);
  const rec = paintRecords(records, true), t = { near: 0, far: 0 }, parts = {};
  const drawn = rec.filter((r) => partOf(r) && r.gz !== undefined);
  for (const r of drawn) { const p = partOf(r); parts[p] = (parts[p] || 0) + 1; for (const lv of ['near', 'far']) t[lv] += lampPart(p, lv).index.count / 3; }
  const field = new LampField(new THREE.Group()), views = [], t0 = performance.now();
  field.set('a', rec);
  const set = performance.now() - t0;
  for (let i = 0; i < drawn.length; i += 5) { field.at = null; field.update({ position: new THREE.Vector3(drawn[i].x, 0, -drawn[i].y) }, 950); views.push({ ...field.drawn }); }
  const mean = (k) => +(views.reduce((s, v) => s + v[k], 0) / Math.max(1, views.length)).toFixed(k === 'ms' ? 2 : 0);
  return { name, records: rec.length, drawn: drawn.length, parts, allNear: t.near, allFar: t.far, byEye: { triangles: mean('triangles'), calls: mean('calls'), near: mean('near'), refillMs: mean('ms') }, setMs: +set.toFixed(1) };
}
