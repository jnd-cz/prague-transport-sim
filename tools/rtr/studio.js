// SPDX-License-Identifier: AGPL-3.0-or-later
// Local study only. Use the same GLBs as the traffic preview, in metres with +X forward.
import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { CAR_PACK, carModel } from '/src/carTypes.js';

const $ = (s) => document.querySelector(s);
const vehicles = [
  ['fabia', 'Škoda Fabia', 'small'],
  ['octavia', 'Škoda Octavia', 'sedan'],
  ['skoda120', 'Škoda 120', 'compact'],
  ['c734', 'Karosa C 734', null, ['Blue', 'Red']],
  ['c954', 'Karosa C 954e', null, ['Green stripe', 'Red', 'Blue']],
  ['810', 'ČD 810', null, ['Red', 'Light blue']],
];
const colours = { 'Cherry red': 0xd63032, 'Adriatic blue': 0x34659a, Silver: 0xc5cbd0, 'Forest green': 0x367558, Ochre: 0xe9a530 };
const canvas = $('canvas'), scene = new T.Scene(), camera = new T.PerspectiveCamera(33, 1, 0.05, 300);
const renderer = new T.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(2, devicePixelRatio));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFSoftShadowMap;
scene.background = new T.Color(0xe4ebe8);
scene.fog = new T.Fog(0xe4ebe8, 24, 90);
const orbit = new OrbitControls(camera, canvas);
orbit.maxPolarAngle = Math.PI * 0.496;
const sun = new T.DirectionalLight(0xfff6e8, 2.15);
sun.position.set(6, 12, 8);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.normalBias = 0.008;
scene.add(sun, new T.HemisphereLight(0xfafcff, 0xc5ced2, 1.94));
const models = new T.Group(), road = new T.Group(), rails = new T.Group();
scene.add(models, road, rails);
function box(group, size, pos, color) {
  const part = new T.Mesh(new T.BoxGeometry(...size), new T.MeshStandardMaterial({ color }));
  part.position.set(...pos);
  group.add(part);
  part.receiveShadow = true;
  return part;
}
box(scene, [600, 0.1, 600], [0, -0.36, 0], 0xc8d1cf);
box(road, [140, 0.15, 7.6], [0, -0.075, 0], 0x686f73);
for (const s of [-1, 1]) {
  box(road, [140, 0.21, 0.21], [0, -0.035, s * 3.9], 0xc8ccc6);
  box(road, [140, 0.22, 3], [0, -0.04, s * 5.51], 0xb5bcb9);
  box(road, [140, 0.006, 0.09], [0, 0, s * 3.48], 0xe5e4d9);
  box(rails, [140, 0.14, 0.065], [0, -0.085, s * 0.75], 0x6a5651);
  box(rails, [140, 0.015, 0.067], [0, -0.0075, s * 0.75], 0xb6b9b5);
}
box(rails, [140, 0.055, 3.7], [0, -0.28, 0], 0x868884);
for (let i = -70; i <= 70; i++) box(rails, [0.225, 0.105, 2.58], [i * 0.62, -0.205, 0], 0x65594e);
for (let i = -10; i <= 10; i++) box(road, [2.4, 0.006, 0.10], [i * 5, 0, 0], 0xe5e4d9);

const loader = new GLTFLoader(), cache = new Map();
async function load(url, name) {
  if (!cache.has(url)) cache.set(url, loader.loadAsync(url));
  const gltf = await cache.get(url);
  const root = name ? gltf.scenes.find(s => s.children[0].name === name) : gltf.scene;
  root.traverse(m => { if (m.isMesh) m.castShadow = true; });
  return root;
}
function triangles(root) {
  let count = 0;
  root.traverse(m => { if (m.isMesh) count += m.geometry.index.count / 3; });
  return count.toLocaleString('en');
}
let active, selected = 0, compare = false, solo = false, ticket = 0, side = false;
const bounds = new T.Box3(), size = new T.Vector3(), centre = new T.Vector3();
const draw = () => renderer.render(scene, camera);
function frame() {
  if (!models.children.length) return;
  bounds.setFromObject(models).getCenter(centre);
  bounds.getSize(size);
  const radius = Math.max(size.x, size.z);
  const d = Math.max((size.x + size.z * (side ? 0 : 0.48)) / camera.aspect,
    size.y * 1.6 + (side ? 0 : (size.x * 0.57 + size.z) * 0.29)) / (2 * Math.tan(camera.fov * Math.PI / 360));
  orbit.target.copy(centre);
  camera.position.copy(centre).addScaledVector(side ? new T.Vector3(0, 0.05, 1) : new T.Vector3(0.65, 0.31, 1).normalize(), d * 1.21);
  orbit.minDistance = Math.max(1, size.z / 2);
  orbit.maxDistance = Math.max(d * 2, 20);
  scene.fog.near = d * 1.5 + radius;
  scene.fog.far = scene.fog.near + 30;
  const r = radius * 0.7 + 1;
  sun.position.set(6, 12, 8).setLength(Math.max(16, 1.3 * r));
  Object.assign(sun.shadow.camera, { left: -r, right: r, bottom: -r, top: r, far: 60 });
  sun.shadow.camera.updateProjectionMatrix();
  orbit.update();
  draw();
}
orbit.addEventListener('change', draw);
new ResizeObserver(() => {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  frame();
}).observe(canvas);

async function show(reset = true) {
  const mine = ++ticket, [id, label, reference, liveries] = active, rail = id === '810';
  const suffix = rail ? (selected ? '-blue' : '') : liveries ? ['', '-red', '-region'][selected] : '';
  $('#message').textContent = 'Loading vehicle…';
  $('#message').hidden = false;
  try {
    const [main, trailer, stock] = await Promise.all([
      load('models/' + id + suffix + '.glb'),
      rail && !solo && load('models/bdtax' + suffix + '.glb'),
      compare && reference && load('/' + CAR_PACK, carModel(reference, 'near')),
    ]);
    if (mine !== ticket) return;
    models.clear();
    road.visible = !rail;
    rails.visible = rail;
    const colour = Object.values(colours)[selected];
    main.traverse(m => { if (m.material?.name === 'paint') m.material.color.setHex(colour); });
    const length = bounds.setFromObject(main).getSize(size).x;
    main.position.set(trailer ? length / 2 : 0, 0, rail ? 0 : stock ? 1.83 : 1.6);
    models.add(main);
    if (trailer) {
      trailer.position.x = -bounds.setFromObject(trailer).getSize(size).x / 2;
      models.add(trailer);
    }
    if (stock) {
      stock.position.z = -1.83;
      stock.traverse(m => { if (['paint', 'mirror_cap'].includes(m.material?.name)) m.material.color.setHex(colour); });
      models.add(stock);
    }
    $('h1').textContent = label + (trailer ? ' + Bdtax 782' : '');
    $('#detail').textContent = (trailer ? '2 × ' : '') + length.toFixed(3) + ' m  ·  '
      + triangles(main) + (trailer ? ' + ' + triangles(trailer) : '') + ' triangles'
      + (stock ? '  ·  Generated ' + reference + ' in the far lane' : '');
    if (reset) frame(); else draw();
    $('#message').hidden = true;
    canvas.dataset.model = id + suffix;
  } catch (e) {
    $('#message').textContent = 'Could not load vehicle. ' + e.message;
  }
}
function select(item) {
  active = item;
  const [id, , reference, liveries] = item;
  selected = 0; compare = false; solo = false; side = false;
  for (const b of document.querySelectorAll('nav button')) b.setAttribute('aria-pressed', b.id === id);
  $('#variant').replaceChildren(...(liveries || Object.keys(colours)).map((v, i) => new Option(v, i)));
  $('#compare').hidden = !reference;
  $('#compare').setAttribute('aria-pressed', false);
  $('#solo').hidden = id !== '810';
  $('#solo').textContent = 'Railcar only';
  show();
}
for (const item of vehicles) {
  const [id, name] = item;
  const heading = { fabia: 'Passenger cars', c734: 'Intercity buses', 810: 'Local rail' }[id];
  if (heading) {
    const el = document.createElement('small'); el.textContent = heading; $('nav').append(el);
  }
  const b = document.createElement('button');
  b.id = id; b.textContent = name; b.onclick = () => { location.hash = id; };
  $('nav').append(b);
}
$('#variant').onchange = e => { selected = +e.target.value; show(false); };
$('#compare').onclick = () => { compare = !compare; $('#compare').setAttribute('aria-pressed', compare); show(); };
$('#solo').onclick = () => { solo = !solo; $('#solo').textContent = solo ? 'Add trailer' : 'Railcar only'; show(); };
$('#side').onclick = () => { side = true; frame(); };
$('#reset').onclick = () => { side = false; frame(); };
window.onhashchange = () => select(vehicles.find(v => v[0] === location.hash.slice(1)) || vehicles[0]);
window.onhashchange();
if (location.search.includes('drive')) $('#drive').hidden = false;
