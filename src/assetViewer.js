// SPDX-License-Identifier: AGPL-3.0-or-later
// The asset viewer's page (asset-viewer.html, #726): a contributor's .glb or .gltf on a flat street beside one of the game's
// own models at one scale, with a 1.8 m staff and a T3, in the game's light of any hour. What the file holds and what is odd
// about it is src/assetReport.js's, ours are src/assetOurs.js's, the words src/assetText.js's. No city, no line and no data
// is loaded, and the file never leaves the browser. A whole folder is checked by src/packageCheck.js, and each of its models
// shown the same way. A file of several models (src/assetPack.js, #1606) is shown whole, or one of them alone, by the list, by a
// click on it or by the address (`#model=<name>`); the game's own pack is opened from the game's folder (`#pack=ipr-street`).
//
// The light is the game's own: src/weather.js Sky in dry weather, src/daylight.js Daylight by the clock with src/sun.js,
// and after dusk src/nightLight.js with the lamps of src/lampModels.js. `window.assetViewer` is for the tests.
import * as THREE from 'three';
import './standardLight.js'; // (before anything compiles)
import './litMaterials.js'; // (before any material is made)
import { Sky } from './weather.js';
import { Daylight } from './daylight.js';
import { LampField } from './lampModels.js';
import { OURS, aspectsOf, build, sizesOf } from './assetOurs.js';
import { Unreadable, count, oddities } from './assetReport.js';
import { freeModel, readModel } from './assetFile.js';
import { OUR_PACKS, addressOf, asked as askedFor, kindOf, packOf } from './assetPack.js';
import { checkFolder } from './packageCheck.js';
import { bothTexts, creditOf, licenceOf, numbersOf, parted, reportText, verdict } from './packageText.js';
import { clean, metres, number, say, sentence, size as bytesOf, toFix } from './assetText.js';
import { getLang, onLangChange, setLang } from './i18n.js';

const $ = (id) => document.getElementById(id);
const DAY = '2026-03-21';          // the day whose light the slider shows: the sun up from 6 to 18
const GAP = 0.7, STAFF = 1.8, BAND = 0.5, FOV = 32; // m either side of the staff; degrees

// ------------------------------------------------------------------ the street and its light (as src/cityMain.js sets them)
plain();
const canvas = $('gl'), renderer = start3d();
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(FOV, 1, 0.05, 1000), skyColour = new THREE.Color('#b9cfe0');
scene.background = skyColour;
scene.fog = new THREE.Fog(skyColour, 180, 950);
const hemi = new THREE.HemisphereLight(0xdfe9f5, 0x6b6a5c, 1.6), sun = new THREE.DirectionalLight(0xfff1dc, 1.6);
sun.position.set(-300, 500, 200);
scene.add(hemi, sun);
const sky = new Sky({ scene, camera, sky: skyColour, sun, hemi });
sky.apply('dry', { userData: { setWeather() {} } });
const lampGroup = new THREE.Group(), field = new LampField(lampGroup);
const daylight = new Daylight({ date: DAY, sky, objects: { lamps: field, standLamps: async () => {} }, renderer, scene, camera });
// the street's own lamps, across the carriageway: what lights the models after dusk, and stands there only then
const STREET = [-9, 9].map((x) => ({ lamp: 'crook', lampBy: 'viewer', x, y: -12, gz: 0, heading: 0 }));

function start3d() {
  try { return new THREE.WebGLRenderer({ canvas: $('gl'), antialias: true }); } catch (e) { $('status').textContent = say('noGl'); throw e; }
}
function paving() {
  const c = document.createElement('canvas'), g = c.getContext('2d');
  c.width = c.height = 128;
  g.fillStyle = '#8f8f8a'; g.fillRect(0, 0, 128, 128);
  g.strokeStyle = '#7b7b77'; g.lineWidth = 3; g.strokeRect(0, 0, 128, 128);
  const map = new THREE.CanvasTexture(c), size = 400;
  map.colorSpace = THREE.SRGBColorSpace; map.wrapS = map.wrapT = THREE.RepeatWrapping; map.repeat.set(size, size); map.anisotropy = 8;
  return new THREE.Mesh(new THREE.PlaneGeometry(size, size).rotateX(-Math.PI / 2), new THREE.MeshLambertMaterial({ map }));
}
function staff() {
  const g = new THREE.Group();
  g.name = 'staff';
  for (let y = 0, i = 0; y < STAFF; y += BAND, i++) {
    const h = Math.min(BAND, STAFF - y);
    g.add(new THREE.Mesh(new THREE.BoxGeometry(0.06, h, 0.06).translate(0, y + h / 2, 0), new THREE.MeshLambertMaterial({ color: i % 2 ? 0xf4f4f0 : 0xc8281e })));
  }
  return g;
}
const left = new THREE.Group(), right = new THREE.Group(), track = new THREE.Group();
scene.add(paving(), staff(), lampGroup, left, right, track);

// ------------------------------------------------------------------ what is shown
let ours = null, model = null, failure = null, given = null, reading = false; // (given: the last file's name; model: { file, bytes, root, report, notes })
let waiting = null; // the model the address names, until a file is open
// (model.many: the models of a file that holds several, src/assetPack.js packOf; model.k: the one shown alone, null: all of
// them, whose root, report and notes the model has then; model.ours: which of the game's own packs it is)
const one = () => (model?.many && model.k !== null ? model.many.models[model.k] : null);
const spread = () => !!model?.many?.set && model.k === null; // (set out by us in rows: no size and no origin of its own)
let quarter = 0, opening = 0, choosing = 0, wanted = 'game'; // (wanted: the size asked for of ours that have two)
let pack = null; // the folder checked: { name, given: [{ path, file }], result (null while it is read), now: what is being read }

const box = () => new THREE.Box3().copy(model.report.box).applyMatrix4(new THREE.Matrix4().makeRotationY(quarter * Math.PI / 2));
const has = () => model && !model.report.empty;

// ours to the left of the staff, theirs to the right, the T3 beyond, all at one distance from the eye
function arrange() {
  const x = -GAP - ours.box.max.x;
  left.position.x = x;
  field.set('ours', ours.lamp && [{ ...ours.lamp, x, mast: ours.lamp.mast && [x, 0], wire: ours.lamp.wire?.map((v, i) => (i === 0 || i === 2 ? v + x : v)) }]);
  right.rotation.y = quarter * Math.PI / 2;
  if (has()) right.position.x = GAP - box().min.x;
  track.position.x = (has() ? right.position.x + box().max.x : 0) + GAP + 1.5;
  redraw();
}

function extent(close) {
  const b = new THREE.Box3().setFromPoints([new THREE.Vector3(-0.1, 0, 0), new THREE.Vector3(0.1, STAFF, 0)]);
  if (!close) b.union(ours.box.clone().translate(new THREE.Vector3(left.position.x, 0, 0)));
  if (has()) b.union(box().translate(new THREE.Vector3(right.position.x, 0, 0)));
  if (!close && track.visible && track.children.length) b.expandByPoint(new THREE.Vector3(track.position.x + 1.4, 3.6, 0));
  return b;
}

// ------------------------------------------------------------------ the eye: turned, moved and brought closer about a point
const eye = { round: 0, up: 0.05, far: 20, at: new THREE.Vector3() };
// all that stands there in the view; `close`: the staff and what is right of it alone (a bin beside a lamp 9 m high is small)
function whole(close = false) {
  const b = extent(close);
  if (spread()) { // (rows of models: from above, all of them in the view)
    const s = b.getBoundingSphere(new THREE.Sphere()), half = Math.atan(Math.tan(FOV / 2 * Math.PI / 180) * Math.min(1, canvas.clientWidth / canvas.clientHeight || 1));
    eye.at.copy(s.center);
    Object.assign(eye, { round: 0, up: 0.6, far: Math.min(400, s.radius / Math.sin(half) * 0.85) });
    return redraw();
  }
  const w = b.max.x - b.min.x, h = b.max.y, t = Math.tan(FOV / 2 * Math.PI / 180), wide = canvas.clientWidth / canvas.clientHeight || 1;
  eye.at.set((b.min.x + b.max.x) / 2, h / 2, 0);
  Object.assign(eye, { round: 0, up: 0.05, far: Math.min(400, Math.max(h / t, w / t / wide) / 2 * 1.12 + Math.max(0, Math.min(5, b.max.z))) });
  redraw();
}
function look() {
  const c = Math.cos(eye.up);
  camera.position.set(Math.sin(eye.round) * c, Math.sin(eye.up), Math.cos(eye.round) * c).multiplyScalar(eye.far).add(eye.at);
  camera.position.y = Math.max(0.1, camera.position.y); // (never under the street)
  camera.lookAt(eye.at);
  camera.updateMatrixWorld();
}
const turn = (dx, dy) => { eye.round -= dx * 0.006; eye.up = Math.min(1.5, Math.max(-0.6, eye.up + dy * 0.006)); redraw(); };
const closer = (k) => { eye.far = Math.min(400, Math.max(0.2, eye.far * k)); redraw(); };
function move(dx, dy) {
  const m = 2 * eye.far * Math.tan(FOV / 2 * Math.PI / 180) / canvas.clientHeight, e = camera.matrixWorld.elements;
  for (const [k, d] of [[0, -dx * m], [4, dy * m]]) eye.at.add(new THREE.Vector3(e[k], e[k + 1], e[k + 2]).multiplyScalar(d));
  redraw();
}
const held = new Map();
let still = null; // where the one pointer went down, until it moves: a click
canvas.addEventListener('pointerdown', (e) => { canvas.setPointerCapture(e.pointerId); held.set(e.pointerId, [e.clientX, e.clientY]); still = held.size === 1 && !e.button ? [e.clientX, e.clientY] : null; });
for (const k of ['pointerup', 'pointercancel']) canvas.addEventListener(k, (e) => { held.delete(e.pointerId); if (k === 'pointerup' && still && spread()) { const n = under(e); if (n !== null) pick(n); } still = null; });
canvas.addEventListener('pointermove', (e) => {
  const was = held.get(e.pointerId), now = [e.clientX, e.clientY];
  if (still && Math.hypot(now[0] - still[0], now[1] - still[1]) > 4) still = null;
  if (!was) { const n = spread() ? under(e) : null; canvas.title = n === null ? '' : model.many.models[n].name; canvas.style.cursor = n === null ? '' : 'pointer'; return; }
  const dx = now[0] - was[0], dy = now[1] - was[1], other = [...held].find(([id]) => id !== e.pointerId)?.[1];
  held.set(e.pointerId, now);
  if (other) {
    const apart = (p) => Math.hypot(p[0] - other[0], p[1] - other[1]) || 1;
    closer(apart(was) / apart(now)); move(dx / 2, dy / 2);
  } else if (e.shiftKey || e.buttons & 6) move(dx, dy);
  else turn(dx, dy);
});
// which of the models set out is under the pointer: the one it hits, else the nearest whose box it hits (a bollard is thin), or null
const ray = new THREE.Raycaster();
function under(e) {
  const r = canvas.getBoundingClientRect(), { models } = model.many, at = new THREE.Vector3();
  ray.setFromCamera(new THREE.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), camera);
  right.updateMatrixWorld(true);
  const hit = ray.intersectObject(right, true)[0]?.object;
  for (let o = hit; o; o = o.parent) { const n = models.findIndex((m) => m.object === o); if (n >= 0) return n; }
  let best = null, far = Infinity;
  models.forEach((m, n) => { const p = ray.ray.intersectBox(m.report.box.clone().applyMatrix4(m.object.matrixWorld), at); if (p && p.distanceTo(camera.position) < far) { far = p.distanceTo(camera.position); best = n; } });
  return best;
}
canvas.addEventListener('wheel', (e) => { e.preventDefault(); closer(Math.exp(Math.sign(e.deltaY) * Math.min(100, Math.abs(e.deltaY)) * 0.0015)); }, { passive: false });
canvas.addEventListener('contextmenu', (e) => e.preventDefault());

// ------------------------------------------------------------------ drawing: only when something has changed
let asked = 0;
function redraw() { asked ||= requestAnimationFrame(() => { asked = 0; draw(); }); }
function draw() {
  const w = canvas.clientWidth, h = canvas.clientHeight, ratio = Math.min(devicePixelRatio, 2);
  if (!w || !h) return;
  if (canvas.width !== Math.floor(w * ratio) || canvas.height !== Math.floor(h * ratio)) {
    renderer.setPixelRatio(ratio); renderer.setSize(w, h, false);
    camera.aspect = w / h; camera.updateProjectionMatrix();
  }
  look();
  field.update({ position: eye.at }, scene.fog.far, renderer); // (seen from the models: ours near at any distance)
  renderer.render(scene, camera);
  if (field.dirty) redraw(); // (a lamp's part made a frame later)
}
new ResizeObserver(redraw).observe($('view'));

// ------------------------------------------------------------------ the parts: hidden, or drawn in their own colour
const twins = new Map(); // a material -> the same lit, or unlit
function dressed(m, lit) {
  const flat = !!m.isMeshBasicMaterial;
  if (lit === !flat || !(flat || m.isMeshStandardMaterial)) return m; // (as the file has it; a line or a point has no other)
  if (!twins.has(m)) {
    // (a lamp's face that shines by its own colour alone, on a black ground, is drawn in that)
    const shines = !flat && m.emissive.getHex() && !m.emissiveMap, { name, side, transparent, opacity, alphaTest, depthWrite, forceSinglePass } = m;
    twins.set(m, new (flat ? THREE.MeshLambertMaterial : THREE.MeshBasicMaterial)({ name, side, transparent, opacity, alphaTest, depthWrite, forceSinglePass,
      color: shines ? m.emissive : m.color, map: shines ? null : m.map, vertexColors: !shines && m.vertexColors }));
  }
  return twins.get(m);
}
// (by layers, for a hidden mesh may have parts of its own under it)
function dress() {
  const nodes = new Map(model.report.nodes.map((n) => [n.object, n])), materials = new Map(model.report.materials.map((m) => [m.index, m])), meshes = new Map(model.report.meshes.map((m) => [m.object, m]));
  const walk = (o, shown, lit) => {
    const n = nodes.get(o), mesh = meshes.get(o);
    if (n) { shown &&= n.shown; lit &&= n.lit; }
    if (mesh) {
      const m = materials.get(mesh.key);
      o.layers.mask = shown && m.shown ? 1 : 0;
      o.material = dressed(mesh.material, lit && m.lit);
    }
    for (const c of o.children) walk(c, shown, lit);
  };
  walk(model.root, true, true);
  redraw();
}

// ------------------------------------------------------------------ a file, from the disk to the street
function forget() {
  if (!model) return;
  right.clear();
  model.materials = new Map(views().flatMap((v) => v.report.meshes.map((m) => [m.object, m.material])));
  freeModel(model, twins);
  twins.clear();
  model = null;
}

const views = () => (model.many ? [model.many.all, ...model.many.models] : [model]); // (all that is shown of a file at one time or another)
const plainParts = (v) => { for (const p of [...v.report.nodes, ...v.report.materials]) Object.assign(p, { shown: true, lit: p.material ? !p.material.isMeshBasicMaterial : true }); };

// one model of a file that holds several alone at its own origin, by its number; null: all of them
function pick(k) {
  if (!model?.many) return;
  const { root, report, notes } = model.many.show(k);
  Object.assign(model, { root, report, notes, k });
  plainParts(model); quarter = 0; canvas.title = ''; canvas.style.cursor = '';
  right.clear(); right.add(root); dress();
  address(); arrange(); whole(true); words();
}
// the address names what is shown: behind the #, so that nothing of it is sent anywhere
function address() {
  const now = addressOf(model?.ours ?? null, one()?.name ?? null);
  if (location.hash !== now) history.replaceState(null, '', now || location.pathname + location.search);
}

// a pack of the game's own, from the game's folder (beside the page, or above the viewer that stands alone on a host)
async function openOurs(key, name = null) {
  const { path } = OUR_PACKS[key], file = path.split('/').pop(), n = ++opening;
  given = file; reading = true; pack = null; waiting = name;
  words();
  let got = null;
  try { const r = await fetch(`${(await site)?.alone ? '../' : ''}${path}`); if (r.ok) got = await r.blob(); } catch { /* (said below) */ }
  if (n !== opening) return; // (another came meanwhile)
  if (got) return open([{ path: file, file: got }], null, key);
  forget();
  reading = false; failure = { code: 'notHere', what: [file] };
  arrange(); whole(); words();
}
// what the address asks for: one of our packs, or a model of a file that only the visitor can open
function follow() {
  const want = askedFor(location.hash);
  if (want.pack && want.pack !== model?.ours) return openOurs(want.pack, want.model);
  const k = model?.many ? (want.model ? model.many.models.findIndex((m) => m.name === want.model) : null) : -1;
  if (k !== -1) { if (k !== model.k) pick(k); return; }
  if (model && want.model) model.lost = { code: 'notInFile', what: [want.model] }; else waiting = want.model;
  words();
}

// the files chosen or dropped, [{ path, file }]: the first model among them, or the one asked for, with what it names;
// `key`: which of our own packs it is
async function open(files, path = null, key = null) {
  const n = ++opening, main = files.find((f) => (path ? f.path === path : /\.(glb|gltf)$/i.test(f.path)));
  let got = null, bad = null;
  given = main?.path ?? null; reading = !!main;
  if (!path) pack = null;
  words();
  await ready;
  try {
    if (!main) throw new Unreadable('noModel');
    got = await readModel(main, files, !path);
    Object.assign(got, { file: main.path, ours: key, many: await packOf(got), k: null });
  } catch (e) { bad = e.finding ?? { code: 'broken', why: e.message }; }
  if (n !== opening) return; // (another came meanwhile)
  forget();
  reading = false; failure = bad; quarter = 0;
  if (got) {
    const name = waiting, k = got.many && name ? got.many.models.findIndex((m) => m.name === name) : -1;
    model = got; waiting = null;
    if (got.many) { const { root, report, notes } = got.many.show(k < 0 ? null : k); Object.assign(got, { root, report, notes, k: k < 0 ? null : k }); }
    if (name && k < 0) got.lost = { code: 'notInFile', what: [name] };
    plainParts(got);
    if (got.root) { right.add(got.root); dress(); }
    address();
  }
  $('file').value = '';
  arrange(); whole(!!model?.many); words();
}

let rules = null; // src/packageRules.json, asked for with the first folder
const theRules = () => (rules ??= fetch('src/packageRules.json').then((r) => r.json()));

// a folder: all of it checked, then its first readable model shown beside ours
async function openFolder(name, files) {
  const mine = pack = { name, given: files, result: null, now: null };
  words();
  await ready;
  const result = await checkFolder(files, await theRules(), (file, i, n) => { if (pack === mine) { mine.now = { file: clean(file), i: i + 1, n }; words(); } });
  if (pack !== mine) return result; // (another came meanwhile)
  mine.result = result;
  const first = result.models.find((m) => m.numbers?.size) ?? result.models[0];
  if (first) await open(files, first.path); else { opening++; forget(); given = null; failure = null; reading = false; arrange(); whole(); words(); }
  return result;
}

async function choose(kind, key, aspect = 0) {
  const n = ++choosing, got = await build(kind, key, field, wanted);
  if (n !== choosing) return;
  left.clear();
  ours = { ...got, kind, key, ...count(got.counted) };
  left.add(ours.group);
  $('aspect').replaceChildren(...aspectsOf(kind, key).map((_, i) => new Option('', i)));
  $('aspect').value = aspect;
  $('aspectRow').classList.toggle('hidden', !aspectsOf(kind, key).length);
  const sizes = sizesOf(kind, key);
  $('sizeRow').classList.toggle('hidden', !sizes.length);
  $('size').disabled = sizes.length < 2;
  if (ours.size) $('size').value = ours.size;
  shine();
  arrange(); whole(); words();
}
function shine() {
  const a = aspectsOf(ours.kind, ours.key)[+$('aspect').value || 0];
  if (a) ours.set(...a);
  redraw();
}

let tram = null;
async function showTram() {
  if ($('tram').checked && !tram) {
    const { makeT3, placeConsist } = await import('./models.js');
    if (!tram) {
      tram = makeT3({ line: '22' });
      placeConsist(tram, 0, (s) => [0, -s, 0, 0]); // (its front level with the models)
      track.add(tram);
      for (const x of [-0.75, 0.75]) track.add(new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.01, 120).translate(x, 0.004, 0), new THREE.MeshLambertMaterial({ color: 0x55504a })));
    }
  }
  track.visible = $('tram').checked;
  arrange(); whole();
}

const clock = () => `${String(Math.floor($('time').value / 60)).padStart(2, '0')}:${String($('time').value % 60).padStart(2, '0')}`;
function hour() {
  daylight.update($('time').value * 60);
  const f = daylight.facts();
  field.set('street', f.lamps > 0 ? STREET : null);
  $('light').textContent = say('light', { clock: clock(), height: number(Math.round(f.height)), lamps: say(f.lamps > 0 ? 'on' : 'off') });
  redraw();
}

// ------------------------------------------------------------------ the words: every one from the file set as text
const el = (tag, text, ...inside) => { const e = document.createElement(tag); if (text !== null) e.textContent = text; e.append(...inside); return e; };
const MOST = 12; // findings of all the models of a pack together; the rest are counted
function findings() {
  if (failure || !model) return failure ? [failure] : [];
  const largest = Math.max(...ours.box.getSize(new THREE.Vector3()).toArray()), odd = (v) => oddities(v.report, largest).filter((f) => !model.ours || f.level === 'note'), lost = model.lost ? [model.lost] : [];
  if (!model.many || model.k !== null) return [...lost, ...model.notes, ...odd(model)];
  const each = model.many.models.flatMap((m) => odd(m).filter((f) => f.level !== 'note').map((f) => ({ ...f, of: m.name }))); // (a model's notes: when it stands alone)
  return [...lost, ...model.notes, ...each.slice(0, MOST), ...(each.length > MOST ? [{ code: 'moreOf', n: each.length - MOST }] : [])];
}
const shownName = () => [model.file, ...(one() ? [one().name] : [])].join(', '); // (the file, and which model of it)
const oursName = () => [`${ours.kind}.${ours.key}`, ...(ours.size ? [`size.${ours.size}`] : [])].map((k) => say(k)).join(', '); // (and which size of it is shown)
const sides = (b) => b.getSize(new THREE.Vector3()).toArray().map((v) => metres(v)).join(' × ') + ' m';

function numbers() {
  const r = model?.report, b = ours.box, row = (key, a, c) => el('tr', null, el('th', say(`r.${key}`)), el('td', a), el('td', failure ? say('r.unread') : r ? c(r) : '–'));
  const range = (b) => `${metres(b.min.y)} … ${metres(b.max.y)} m`;
  const picture = (t) => `${t.name}: ${t.width ? `${t.width} × ${t.height}` : '?'}${t.type ? `, ${t.type}` : ''}${t.bytes ? `, ${bytesOf(t.bytes)}` : ''}`;
  $('report').replaceChildren(el('tr', null, el('th', ''), el('th', [say('ours'), ...(ours.size ? [say(`size.${ours.size}`)] : [])].join(', ')), el('th', say(model?.ours ? 'oursRight' : 'yours'))),
    row('file', '–', () => `${shownName()}, ${bytesOf(model.bytes)}`),
    ...['triangles', 'vertices', 'calls'].map((k) => row(k, number(ours[k]), (r) => number(r[k]))),
    row('materials', number(new Set(ours.counted.map((m) => m.material)).size), (r) => number(r.materials.length)),
    row('textures', number(new Set(ours.counted.map((m) => m.material.map).filter(Boolean)).size), (r) => [number(r.textures.length), ...r.textures.map(picture)].join('\n')),
    row('size', sides(b), (r) => (r.empty || spread() ? '–' : sides(r.box))), row('y', range(b), (r) => (r.empty || spread() ? '–' : range(r.box))));
  for (const td of $('report').querySelectorAll('td')) td.style.whiteSpace = 'pre-line';
}

// the list of a pack's models, the levels of a kind under its name
function several() {
  const { models } = model?.many ?? { models: [] }, list = $('models'), kinds = new Map();
  $('modelsBox').classList.toggle('hidden', !model?.many);
  $('credit').textContent = model?.ours ? say('credit', { who: OUR_PACKS[model.ours].credit }) : '';
  if (!model?.many) { list.replaceChildren(); return; }
  models.forEach((m, k) => kinds.set(kindOf(m.name), [...(kinds.get(kindOf(m.name)) ?? []), [m, k]]));
  list.replaceChildren(new Option(say('allModels', { n: number(models.length) }), 'all'), ...[...kinds].flatMap(([kind, of]) => {
    const some = of.length > 1, options = of.map(([m, k]) => new Option(say('model', { name: (some && m.name.slice(kind.length).replace(/^--/, '')) || m.name, size: sides(m.report.box), n: number(m.report.triangles) }), k));
    if (!some) return options;
    const g = el('optgroup', null, ...options);
    g.label = kind;
    return [g];
  }));
  list.value = model.k ?? 'all';
  $('modelsHelp').textContent = say(model.many.set ? 'modelsHelp' : 'modelsTop');
}

function parts() {
  $('partsBox').classList.toggle('hidden', !model?.report.nodes.length);
  if (!model) { $('parts').replaceChildren(); return; }
  const tick = (p, k, name) => { const i = el('input', null); Object.assign(i, { type: 'checkbox', checked: p[k], onchange: () => { p[k] = i.checked; dress(); } }); i.setAttribute('aria-label', `${say(k)}: ${name}`); return el('td', null, i); };
  const table = (list, name, more) => el('table', null, el('tr', null, el('th', say('shown')), el('th', say('lit')), el('th', '')), ...list.map((p) => {
    const td = el('td', name(p)), note = more(p);
    if (p.depth) td.style.paddingLeft = `${Math.min(p.depth, 8) * 12}px`;
    if (note) { const s = el('span', `  ${note}`); s.className = 'dim'; td.append(s); }
    return el('tr', null, tick(p, 'shown', name(p)), tick(p, 'lit', name(p)), td);
  }));
  $('parts').replaceChildren(el('h3', say('nodes')), table(model.report.nodes, (p) => p.name ?? say('noName', { n: p.index }), (p) => (p.triangles ? `${number(p.triangles)} △` : '')),
    el('h3', say('materials')), table(model.report.materials, (p) => p.name ?? (p.index < 0 ? say('noMaterial') : say('noName', { n: p.index })), () => ''));
}

const items = (list) => el('ul', null, ...list.map((f) => { const li = el('li', sentence(f)); li.dataset.code = f.code; li.dataset.level = f.level; return li; }));
function folder() {
  $('packBox').classList.toggle('hidden', !pack);
  if (!pack) { $('pack').replaceChildren(); return; }
  const r = pack.result, title = el('h2', say('pack', { name: clean(pack.name) }));
  if (!r) { $('pack').replaceChildren(title, el('p', pack.now ? say('checking', pack.now) : say('loading', { file: clean(pack.name) }))); return; }
  const levels = (findings, tag, model = false) => parted(findings, model).flatMap(([head, f]) => [el(tag, head), items(f)]);
  const word = el('p', verdict(r)), row = (key, text) => el('tr', null, el('th', say(key)), el('td', text));
  word.className = r.stops ? 'verdict stop' : r.looks ? 'verdict look' : 'verdict'; word.id = 'verdict';
  const model = (m) => {
    const show = el('button', say('pack.show')), head = el('h3', `${clean(m.path)} `, show);
    show.type = 'button'; show.setAttribute('aria-label', `${say('pack.show')}: ${clean(m.path)}`); show.onclick = () => open(pack.given, m.path);
    const facts = m.numbers ? [numbersOf(m.numbers).join('; ')] : [];
    if (m.says) facts.push(say('pack.says', { who: clean(m.says) }));
    const box = el('div', null, head, ...facts.map((t) => { const p = el('p', t); p.className = 'dim'; return p; }), ...(m.findings.some((f) => f.level !== 'note') ? [] : [el('p', say('fine'))]), ...levels(m.findings, 'h4', true));
    box.className = 'model';
    return box;
  };
  const files = el('details', null, el('summary', say('pack.sum', { n: number(r.files.length), bytes: bytesOf(r.bytes) })),
    el('table', null, ...r.files.map((f) => el('tr', null, el('td', clean(f.path)), el('td', say(`kind.${f.kind ?? 'none'}`)), el('td', bytesOf(f.bytes))))));
  const save = el('button', say('pack.save'));
  save.type = 'button'; save.id = 'savePack'; save.onclick = () => download(new Blob([bothTexts(r, pack.name)], { type: 'text/plain;charset=utf-8' }), `${tidy(pack.name)}-report.txt`);
  $('pack').replaceChildren(title, word, el('table', null, row('pack.licence', licenceOf(r)), row('pack.credit', creditOf(r))), ...levels(r.findings, 'h3'),
    ...(r.models.length ? [el('h2', say('pack.models')), ...r.models.map(model)] : []), files, el('div', null, save));
}

function plain() {
  document.documentElement.lang = getLang();
  document.title = say('title');
  for (const e of document.querySelectorAll('[data-say]')) e.textContent = say(e.dataset.say);
  $('language').lang = getLang() === 'cs' ? 'en' : 'cs';
}
function words() {
  plain();
  about();
  folder();
  $('status').textContent = reading ? say('loading', { file: given }) : waiting && !model ? say('linkAsks', { name: clean(waiting) }) : given ?? say('none');
  several();
  for (const o of $('ours').querySelectorAll('option')) o.textContent = say(o.value);
  for (const g of $('ours').querySelectorAll('optgroup')) g.label = say(`kind.${g.dataset.kind}`);
  if (!ours) return;
  aspectsOf(ours.kind, ours.key).forEach(([a, more = {}], i) => { $('aspect').options[i].textContent = [a, ...Object.keys(more)].map((k) => say(`a.${k}`)).join(' + '); });
  for (const o of $('size').options) o.textContent = say(`size.${o.value}`);
  $('sizeHelp').textContent = !ours.size ? '' : ours.widths ? say('sizeHelp', { game: metres(ours.widths.game), real: metres(ours.widths.real) }) : say('sizeOnly');
  const found = findings();
  $('warnings').replaceChildren(...(model && found.every((f) => f.level === 'note') ? [el('li', say('fine'))] : []), ...found.map((f) => { const li = el('li', sentence(f)); li.className = f.level === 'note' ? '' : 'bad'; li.dataset.code = f.code; return li; }));
  numbers(); parts(); hour(); summary();
}

// the page's version, and the licence and the source of just that version: version.json, which a deploy writes beside the page
// (tools/deploy.py; `alone`: the viewer has a folder of its own, --viewer, and the game lies above it). A checkout has none
const REPO = 'https://github.com/jnd-cz/prague-transport-sim';
let version = null;
function about() {
  const at = version?.commit, day = new Date(version?.deployed ?? NaN);
  $('version').textContent = !at ? say('about.none') : say('about.version', { v: [version.tag || at.slice(0, 7), ...(isNaN(day) ? [] : [day.toLocaleDateString(getLang(), { dateStyle: 'medium' })])].join(', ') });
  $('licence').href = `${REPO}/blob/${at ?? 'main'}/LICENSE`;
  $('source').href = at ? `${REPO}/tree/${at}` : REPO;
  $('game').href = version?.alone ? '../' : './';
}
const site = fetch('version.json', { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((v) => { if (/^[0-9a-f]{40}$/.test(v?.commit)) { version = v; about(); } return version; });

// the same findings and numbers as plain text, for a contributor to hand to whoever (or whatever) makes the model
function summary() {
  const any = !!(model || failure), found = findings();
  const rows = [...$('report').querySelectorAll('tr')].slice(1).map((tr) => { const [a, b] = [...tr.querySelectorAll('td')].map((td) => td.textContent.replace(/\n/g, '; ')); return `- ${tr.querySelector('th').textContent}: ${a} → ${b}`; });
  $('summaryText').value = !any ? '' : [say('s.head', { file: model ? shownName() : given ?? '?', size: model ? bytesOf(model.bytes) : say('r.unread') }), say('s.beside', { ours: oursName() }), '',
    ...toFix(found), '', say('s.numbers'), ...rows, '', say('s.expects')].join('\n');
  $('summaryText').setAttribute('aria-label', say('summary'));
  $('copy').disabled = !any;
  $('copied').textContent = '';
}
async function copy() {
  const t = $('summaryText');
  try { await navigator.clipboard.writeText(t.value); $('copied').textContent = say('copied'); } catch { t.focus(); t.select(); $('copied').textContent = say('copyFailed'); }
}

// ------------------------------------------------------------------ the picture: the view and a line that says what it shows
function picture() {
  draw();
  const c = document.createElement('canvas'), g = c.getContext('2d'), k = canvas.width / canvas.clientWidth, strip = Math.round(30 * k);
  c.width = canvas.width; c.height = canvas.height + strip;
  g.drawImage(canvas, 0, 0); // (in the same task as the draw: the canvas keeps nothing after it)
  g.fillStyle = '#1d2026'; g.fillRect(0, canvas.height, c.width, strip);
  g.fillStyle = '#eee'; g.font = `${13 * k}px system-ui, sans-serif`; g.textBaseline = 'middle';
  const line = [`${say('ours')}: ${oursName()}, ${sides(ours.box)}`, ...(has() ? [`${say(model.ours ? 'oursRight' : 'yours')}: ${shownName()}${spread() ? '' : `, ${sides(model.report.box)}`}`] : []), clock()];
  g.fillText(line.join('   |   '), 10 * k, canvas.height + strip / 2, c.width - 20 * k);
  return new Promise((done) => c.toBlob(done, 'image/png'));
}
const tidy = (name) => name.replace(/\.\w+$/, '').replace(/[^\w-]+/g, '-');
function download(blob, name) {
  const url = URL.createObjectURL(blob), a = el('a', null);
  a.href = url; a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
const save = async () => download(await picture(), `${tidy(model?.file ?? ours.key)}${one() ? `-${tidy(one().name)}` : ''}-${clock().replace(':', '')}.png`);

// ------------------------------------------------------------------ the page
for (const [kind, keys] of Object.entries(OURS)) {
  const g = document.createElement('optgroup');
  g.dataset.kind = kind;
  g.append(...keys.map((k) => new Option('', `${kind}.${k}`)));
  $('ours').append(g);
}
const picked = () => { const [kind, ...key] = $('ours').value.split('.'); return [kind, key.join('.')]; }; // (by the list: `ours` is the one before while the next is built)
$('ours').onchange = () => choose(...picked());
$('aspect').onchange = shine;
$('size').onchange = () => { const [kind, key] = picked(); wanted = $('size').value; return choose(kind, key, kind === ours?.kind && key === ours.key ? +$('aspect').value || 0 : 0); };
$('time').oninput = hour;
$('tram').onchange = showTram;
$('turn').onclick = () => { quarter = (quarter + 1) % 4; arrange(); };
$('reset').onclick = () => whole();
$('save').onclick = save;
$('copy').onclick = copy;
$('pick').onclick = () => $('file').click();
$('file').onchange = () => { if ($('file').files.length) open(named($('file').files)); };
$('models').onchange = () => pick($('models').value === 'all' ? null : +$('models').value);
$('ourPack').onclick = () => openOurs('ipr-street');
addEventListener('hashchange', follow);
$('folder').onclick = () => $('files').click();
$('files').onchange = () => { // (each file's path, the folder's own name first)
  const files = [...$('files').files], name = files[0]?.webkitRelativePath.split('/')[0];
  if (files.length) openFolder(name, files.map((file) => ({ path: file.webkitRelativePath.split('/').slice(1).join('/'), file })));
  $('files').value = '';
};
$('language').onclick = () => setLang(getLang() === 'cs' ? 'en' : 'cs');
onLangChange(words);
let over = 0; // (a drag passes from element to element: in and out counted)
const dragged = (d) => { over = Math.max(0, d ? over + d : 0); $('drop').classList.toggle('hidden', !over); };
addEventListener('dragenter', (e) => { e.preventDefault(); if (e.dataTransfer.types.includes('Files')) dragged(1); });
addEventListener('dragleave', () => dragged(-1));
addEventListener('dragover', (e) => e.preventDefault());
addEventListener('drop', (e) => {
  e.preventDefault(); dragged(0);
  const inside = [...e.dataTransfer.items].map((i) => i.webkitGetAsEntry?.()).filter(Boolean), dir = inside.find((x) => x.isDirectory);
  if (dir) walk(dir).then((files) => openFolder(dir.name, files)); else if (e.dataTransfer.files.length) open(named(e.dataTransfer.files));
});
const named = (files) => [...files].map((file) => ({ path: file.name, file }));
// a dropped folder's files, those of every folder under it too; no more than a check looks through, and one over
async function walk(dir, at = '', out = []) {
  const reader = dir.createReader(), ask = () => new Promise((ok, no) => reader.readEntries(ok, no)), most = (await theRules()).caps.entries;
  for (let some = await ask(); some.length && out.length <= most; some = await ask()) for (const x of some) {
    if (x.isDirectory) await walk(x, `${at}${x.name}/`, out); else out.push({ path: at + x.name, file: await new Promise((ok, no) => x.file(ok, no)) });
  }
  return out;
}

track.visible = false;
words();
// (once in the dark, so that the lamps and their light are there whatever the hour)
const ready = daylight.start(23 * 3600).then(() => $('ours').onchange());
await ready;
if (location.hash) follow();

window.assetViewer = { THREE, open: (files) => open(named(files)), openFolder, openOurs, pick, reportText, draw, picture, renderer, scene, camera, eye, left, right, field,
  facts: () => ({ ours: { kind: ours.kind, key: ours.key, shown: ours.size, widths: ours.widths, triangles: ours.triangles, vertices: ours.vertices, calls: ours.calls, size: ours.box.getSize(new THREE.Vector3()).toArray() },
    model: model && { file: model.file, bytes: model.bytes, triangles: model.report.triangles, vertices: model.report.vertices, calls: model.report.calls, materials: model.report.materials.map((m) => m.name), nodes: model.report.nodes.map((n) => n.name),
      many: model.many && { k: model.k, set: model.many.set, models: model.many.models.map((m) => ({ name: m.name, triangles: m.report.triangles, size: m.report.size })) }, textures: model.report.textures, min: model.report.box.min.toArray(), max: model.report.box.max.toArray() },
    findings: findings(), light: daylight.facts(), pack: pack && { name: pack.name, result: pack.result } }) };
