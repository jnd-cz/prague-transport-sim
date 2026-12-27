// SPDX-License-Identifier: AGPL-3.0-or-later
// The asset viewer's page (asset-viewer.html, #726): a contributor's .glb or .gltf on a flat street beside one of the game's
// own models at one scale, with a 1.8 m staff and a T3, in the game's light of any hour. What the file holds and what is odd
// about it is src/assetReport.js's, ours are src/assetOurs.js's, the words src/assetText.js's. No city, no line and no data
// is loaded, and the file never leaves the browser.
//
// The light is the game's own: src/weather.js Sky in dry weather, src/daylight.js Daylight by the clock with src/sun.js,
// and after dusk src/nightLight.js with the lamps of src/lampModels.js. `window.assetViewer` is for the tests.
import * as THREE from 'three';
import './standardLight.js'; // (before anything compiles)
import './litMaterials.js'; // (before any material is made)
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Sky } from './weather.js';
import { Daylight } from './daylight.js';
import { LampField } from './lampModels.js';
import { OURS, aspectsOf, build } from './assetOurs.js';
import { Unreadable, baseName, beside, count, header, measure, oddities, packing } from './assetReport.js';
import { metres, number, say, sentence } from './assetText.js';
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
let quarter = 0, opening = 0, choosing = 0;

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

function extent() {
  const b = new THREE.Box3().setFromPoints([new THREE.Vector3(-0.1, 0, 0), new THREE.Vector3(0.1, STAFF, 0)]);
  b.union(ours.box.clone().translate(new THREE.Vector3(left.position.x, 0, 0)));
  if (has()) b.union(box().translate(new THREE.Vector3(right.position.x, 0, 0)));
  if (track.visible && track.children.length) b.expandByPoint(new THREE.Vector3(track.position.x + 1.4, 3.6, 0));
  return b;
}

// ------------------------------------------------------------------ the eye: turned, moved and brought closer about a point
const eye = { round: 0, up: 0.05, far: 20, at: new THREE.Vector3() };
function whole() {
  const b = extent(), w = b.max.x - b.min.x, h = b.max.y, t = Math.tan(FOV / 2 * Math.PI / 180), wide = canvas.clientWidth / canvas.clientHeight || 1;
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
canvas.addEventListener('pointerdown', (e) => { canvas.setPointerCapture(e.pointerId); held.set(e.pointerId, [e.clientX, e.clientY]); });
for (const k of ['pointerup', 'pointercancel']) canvas.addEventListener(k, (e) => held.delete(e.pointerId));
canvas.addEventListener('pointermove', (e) => {
  const was = held.get(e.pointerId), now = [e.clientX, e.clientY];
  if (!was) return;
  const dx = now[0] - was[0], dy = now[1] - was[1], other = [...held].find(([id]) => id !== e.pointerId)?.[1];
  held.set(e.pointerId, now);
  if (other) {
    const apart = (p) => Math.hypot(p[0] - other[0], p[1] - other[1]) || 1;
    closer(apart(was) / apart(now)); move(dx / 2, dy / 2);
  } else if (e.shiftKey || e.buttons & 6) move(dx, dy);
  else turn(dx, dy);
});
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
  const gone = new Set(), drop = (o) => { if (o && !gone.has(o)) { gone.add(o); o.dispose(); } };
  for (const m of model.report.meshes) {
    drop(m.geometry); drop(twins.get(m.material)); drop(m.material);
    for (const t of Object.values(m.material)) if (t?.isTexture) { drop(t); t.image?.close?.(); }
  }
  twins.clear();
  model = null;
}

async function read(file, files) {
  const buffer = await file.arrayBuffer(), json = header(buffer), pack = packing(json), by = new Map(files.map((f) => [f.name, f])), needs = beside(json);
  if (pack.stop.length) throw new Unreadable('packed', { what: pack.stop });
  const lost = (names) => names.filter((n) => !by.has(n));
  if (lost(needs.buffers).length) throw new Unreadable('missing', { files: lost([...needs.buffers, ...needs.images]) });
  // (what a .gltf names is taken from the files given with it, never from an address)
  const urls = new Map([...needs.buffers, ...needs.images].filter((n) => by.has(n)).map((n) => [n, URL.createObjectURL(by.get(n))])), manager = new THREE.LoadingManager();
  manager.setURLModifier((u) => (/^(blob|data):/i.test(u) ? u : urls.get(baseName(u)) ?? 'data:,'));
  try {
    const gltf = await new GLTFLoader(manager).parseAsync(buffer, '').catch((e) => { throw new Unreadable('broken', { why: e.message }); });
    const report = await measure(gltf, json, new Map(files.map((f) => [f.name, f.size])));
    for (const l of report.lights) l.removeFromParent();
    for (const p of [...report.nodes, ...report.materials]) Object.assign(p, { shown: true, lit: p.lit ?? true });
    for (const m of report.meshes) m.material.userData = {}; // (a file's own notes are nothing for the game's programs: src/nightLight.js)
    const notes = [], broken = report.textures.filter((t) => t.width === null), away = new Set(lost(needs.images));
    if (pack.copy.length) notes.push({ code: 'packedCopy', what: pack.copy });
    if (away.size) notes.push({ code: 'pictureMissing', files: [...away] });
    if (broken.some((t) => !away.has(t.file))) notes.push({ code: 'pictureBroken', files: broken.filter((t) => !away.has(t.file)).map((t) => t.name) });
    if (report.scenes > 1) notes.push({ code: 'scenes', n: report.scenes });
    const through = report.materials.filter((m) => m.through).map((m) => m.name ?? `#${m.index}`);
    if (through.length) notes.push({ code: 'transmission', what: through });
    if (report.lights.length) notes.push({ code: 'lights', n: report.lights.length });
    if (report.unknown.length) notes.push({ code: 'unknown', what: report.unknown });
    return { file: file.name, bytes: files.reduce((n, f) => n + (f === file || urls.has(f.name) ? f.size : 0), 0), root: gltf.scene, report, notes };
  } finally { for (const u of urls.values()) URL.revokeObjectURL(u); }
}

// the files chosen or dropped: the first model among them, with what it names
async function open(files) {
  const n = ++opening, file = files.find((f) => /\.(glb|gltf)$/i.test(f.name));
  let got = null, bad = null;
  given = file?.name ?? null; reading = !!file;
  words();
  await ready;
  try {
    if (!file) throw new Unreadable('noModel');
    got = await read(file, files);
  } catch (e) { bad = e.finding ?? { code: 'broken', why: e.message }; }
  if (n !== opening) return; // (another came meanwhile)
  forget();
  reading = false; failure = bad; quarter = 0;
  if (got) { model = got; if (got.root) { right.add(got.root); dress(); } }
  $('file').value = '';
  arrange(); whole(); words();
}

async function choose(kind, key) {
  const n = ++choosing, got = await build(kind, key, field);
  if (n !== choosing) return;
  left.clear();
  ours = { ...got, kind, key, ...count(got.counted) };
  left.add(ours.group);
  $('aspect').replaceChildren(...aspectsOf(kind, key).map((_, i) => new Option('', i)));
  $('aspectRow').classList.toggle('hidden', !aspectsOf(kind, key).length);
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
const kb = (n) => (n >= 1e6 ? `${number(n / 1e6, 1)} MB` : `${number(n / 1e3, n < 1e4 ? 1 : 0)} kB`);
const findings = () => (failure ? [failure] : model ? [...model.notes, ...oddities(model.report, Math.max(...ours.box.getSize(new THREE.Vector3()).toArray()))] : []);
const sides = (b) => b.getSize(new THREE.Vector3()).toArray().map(metres).join(' × ') + ' m';

function numbers() {
  const r = model?.report, b = ours.box, row = (key, a, c) => el('tr', null, el('th', say(`r.${key}`)), el('td', a), el('td', failure ? say('r.unread') : r ? c(r) : '–'));
  const range = (b) => `${metres(b.min.y)} … ${metres(b.max.y)} m`;
  const picture = (t) => `${t.name}: ${t.width ? `${t.width} × ${t.height}` : '?'}${t.type ? `, ${t.type}` : ''}${t.bytes ? `, ${kb(t.bytes)}` : ''}`;
  $('report').replaceChildren(el('tr', null, el('th', ''), el('th', say('ours')), el('th', say('yours'))),
    row('file', '–', () => `${model.file}, ${kb(model.bytes)}`),
    ...['triangles', 'vertices', 'calls'].map((k) => row(k, number(ours[k]), (r) => number(r[k]))),
    row('materials', number(new Set(ours.counted.map((m) => m.material)).size), (r) => number(r.materials.length)),
    row('textures', '0', (r) => [number(r.textures.length), ...r.textures.map(picture)].join('\n')),
    row('size', sides(b), (r) => (r.empty ? '–' : sides(r.box))), row('y', range(b), (r) => (r.empty ? '–' : range(r.box))));
  for (const td of $('report').querySelectorAll('td')) td.style.whiteSpace = 'pre-line';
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

function plain() {
  document.documentElement.lang = getLang();
  document.title = say('title');
  for (const e of document.querySelectorAll('[data-say]')) e.textContent = say(e.dataset.say);
  $('language').lang = getLang() === 'cs' ? 'en' : 'cs';
}
function words() {
  plain();
  $('status').textContent = reading ? say('loading', { file: given }) : given ?? say('none');
  for (const o of $('ours').querySelectorAll('option')) o.textContent = say(o.value);
  for (const g of $('ours').querySelectorAll('optgroup')) g.label = say(`kind.${g.dataset.kind}`);
  if (!ours) return;
  aspectsOf(ours.kind, ours.key).forEach(([a, more = {}], i) => { $('aspect').options[i].textContent = [a, ...Object.keys(more)].map((k) => say(`a.${k}`)).join(' + '); });
  const found = findings();
  $('warnings').replaceChildren(...found.map((f) => { const li = el('li', sentence(f)); li.className = 'bad'; li.dataset.code = f.code; return li; }), ...(model && !found.length ? [el('li', say('fine'))] : []));
  numbers(); parts(); hour(); summary();
}

// the same findings and numbers as plain text, for a contributor to hand to whoever (or whatever) makes the model
function summary() {
  const any = !!(model || failure), found = findings();
  const rows = [...$('report').querySelectorAll('tr')].slice(1).map((tr) => { const [a, b] = [...tr.querySelectorAll('td')].map((td) => td.textContent.replace(/\n/g, '; ')); return `- ${tr.querySelector('th').textContent}: ${a} → ${b}`; });
  $('summaryText').value = !any ? '' : [say('s.head', { file: model?.file ?? given ?? '?', size: model ? kb(model.bytes) : say('r.unread') }), say('s.beside', { ours: say(`${ours.kind}.${ours.key}`) }), '',
    say('s.fix'), ...(found.length ? found.map((f) => `- ${sentence(f)}`) : [`- ${say('fine')}`]), '', say('s.numbers'), ...rows, '', say('s.expects')].join('\n');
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
  const line = [`${say('ours')}: ${say(`${ours.kind}.${ours.key}`)}, ${sides(ours.box)}`, ...(has() ? [`${say('yours')}: ${model.file}, ${sides(model.report.box)}`] : []), clock()];
  g.fillText(line.join('   |   '), 10 * k, canvas.height + strip / 2, c.width - 20 * k);
  return new Promise((done) => c.toBlob(done, 'image/png'));
}
async function save() {
  const url = URL.createObjectURL(await picture()), a = el('a', null);
  a.href = url; a.download = `${(model?.file ?? ours.key).replace(/\.\w+$/, '').replace(/[^\w-]+/g, '-')}-${clock().replace(':', '')}.png`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

// ------------------------------------------------------------------ the page
for (const [kind, keys] of Object.entries(OURS)) {
  const g = document.createElement('optgroup');
  g.dataset.kind = kind;
  g.append(...keys.map((k) => new Option('', `${kind}.${k}`)));
  $('ours').append(g);
}
$('ours').onchange = () => { const [kind, ...key] = $('ours').value.split('.'); return choose(kind, key.join('.')); };
$('aspect').onchange = shine;
$('time').oninput = hour;
$('tram').onchange = showTram;
$('turn').onclick = () => { quarter = (quarter + 1) % 4; arrange(); };
$('reset').onclick = whole;
$('save').onclick = save;
$('copy').onclick = copy;
$('pick').onclick = () => $('file').click();
$('file').onchange = () => { if ($('file').files.length) open([...$('file').files]); };
$('language').onclick = () => setLang(getLang() === 'cs' ? 'en' : 'cs');
onLangChange(words);
let over = 0; // (a drag passes from element to element: in and out counted)
const dragged = (d) => { over = Math.max(0, d ? over + d : 0); $('drop').classList.toggle('hidden', !over); };
addEventListener('dragenter', (e) => { e.preventDefault(); if (e.dataTransfer.types.includes('Files')) dragged(1); });
addEventListener('dragleave', () => dragged(-1));
addEventListener('dragover', (e) => e.preventDefault());
addEventListener('drop', (e) => { e.preventDefault(); dragged(0); if (e.dataTransfer.files.length) open([...e.dataTransfer.files]); });

track.visible = false;
words();
// (once in the dark, so that the lamps and their light are there whatever the hour)
const ready = daylight.start(23 * 3600).then(() => $('ours').onchange());
await ready;

window.assetViewer = { THREE, open, draw, picture, renderer, scene, camera, eye, left, right, field,
  facts: () => ({ ours: { kind: ours.kind, key: ours.key, triangles: ours.triangles, vertices: ours.vertices, calls: ours.calls, size: ours.box.getSize(new THREE.Vector3()).toArray() },
    model: model && { file: model.file, bytes: model.bytes, triangles: model.report.triangles, vertices: model.report.vertices, calls: model.report.calls, materials: model.report.materials.map((m) => m.name), nodes: model.report.nodes.map((n) => n.name),
      textures: model.report.textures, min: model.report.box.min.toArray(), max: model.report.box.max.toArray() },
    findings: findings(), light: daylight.facts() }) };
