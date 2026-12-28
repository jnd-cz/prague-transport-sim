// SPDX-License-Identifier: AGPL-3.0-or-later
// The buildings' looks, the 3D city model's (LOD2) façade and roof textures and colours, which the city's tiles draw them
// with (src/tileObjects.js, src/cityLandmarks.js; the line's own buildings went, #1145); the roofs' index for what
// stands on them (tools/lint.js).
import * as THREE from 'three';
import { rng } from './random.js';
import { weatherize } from './weather.js';
import { GFX } from './gfx.js';
import { GROUND_SNOW } from './worldMesh.js';

function facadeTexture() {
  const cv = document.createElement('canvas');
  cv.width = 128; cv.height = 128;
  const g = cv.getContext('2d');
  g.fillStyle = '#ffffff';
  g.fillRect(0, 0, 128, 128);
  const r = rng(7);
  for (let i = 0; i < 900; i++) {
    const v = 225 + Math.floor(r() * 30);
    g.fillStyle = `rgb(${v},${v},${v})`;
    g.fillRect(r() * 128, r() * 128, 2, 2);
  }
  // window: tile = 3.5 m wide x 3.2 m high
  g.fillStyle = '#d9d4c8';
  g.fillRect(30, 26, 68, 80);
  g.fillStyle = '#2b3440';
  g.fillRect(36, 32, 56, 68);
  g.fillStyle = '#56687a';
  g.fillRect(36, 32, 56, 24);
  g.fillStyle = '#d9d4c8';
  g.fillRect(62, 32, 4, 68);
  g.fillRect(36, 60, 56, 4);
  g.fillStyle = '#c9c3b6';
  g.fillRect(0, 120, 128, 8);
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

// Facade textures by building type: prefab panel blocks (paneláky), churches, industrial halls
// and glass office fronts. Each tile is white-ish and tinted per building by vertex colour.
function panelTexture() {
  // tile 3.6 m x 2.8 m: concrete panel with joints, a window, every other column a loggia
  const cv = document.createElement('canvas');
  cv.width = 256; cv.height = 200;
  const g = cv.getContext('2d');
  g.fillStyle = '#f2f0ea'; g.fillRect(0, 0, 256, 200);
  g.fillStyle = '#d8d4cb'; g.fillRect(0, 0, 256, 3); g.fillRect(0, 0, 3, 200);
  g.fillStyle = '#e4e1da'; g.fillRect(16, 150, 224, 18); // parapet band
  g.fillStyle = '#9aa3a8'; g.fillRect(40, 40, 96, 100);   // window
  g.fillStyle = '#2d3a44'; g.fillRect(46, 46, 84, 88);
  g.fillStyle = '#9aa3a8'; g.fillRect(86, 46, 4, 88);
  g.fillStyle = '#4a4f52'; g.fillRect(160, 30, 80, 120);  // loggia recess
  g.fillStyle = '#d6d2c8'; g.fillRect(156, 108, 88, 42);  // loggia parapet
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  return t;
}
function churchTexture() {
  // tile 5 m x 9 m: ashlar stone and one tall arched window
  const cv = document.createElement('canvas');
  cv.width = 128; cv.height = 230;
  const g = cv.getContext('2d');
  g.fillStyle = '#ffffff'; g.fillRect(0, 0, 128, 230);
  g.strokeStyle = 'rgba(0,0,0,.10)'; g.lineWidth = 1;
  for (let y = 0; y < 230; y += 12) { g.beginPath(); g.moveTo(0, y); g.lineTo(128, y); g.stroke();
    for (let x = (y / 12) % 2 ? 0 : 16; x < 128; x += 32) { g.beginPath(); g.moveTo(x, y); g.lineTo(x, y + 12); g.stroke(); } }
  g.fillStyle = '#2b2f36';
  g.beginPath(); g.moveTo(44, 190); g.lineTo(44, 70); g.arc(64, 70, 20, Math.PI, 0); g.lineTo(84, 190); g.closePath(); g.fill();
  g.strokeStyle = '#8a8f96'; g.lineWidth = 2;
  g.beginPath(); g.moveTo(64, 52); g.lineTo(64, 190); g.moveTo(44, 120); g.lineTo(84, 120); g.stroke();
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  return t;
}
function industrialTexture() {
  // tile 6 m x 4 m: vertical cladding ribs and a ribbon window
  const cv = document.createElement('canvas');
  cv.width = 192; cv.height = 128;
  const g = cv.getContext('2d');
  g.fillStyle = '#f4f4f4'; g.fillRect(0, 0, 192, 128);
  g.fillStyle = 'rgba(0,0,0,.07)';
  for (let x = 0; x < 192; x += 8) g.fillRect(x, 0, 3, 128);
  g.fillStyle = '#3a4650'; g.fillRect(0, 34, 192, 22);
  g.fillStyle = '#9aa0a4'; for (let x = 0; x < 192; x += 48) g.fillRect(x, 34, 3, 22);
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  return t;
}
function glassTexture() {
  // tile 1.5 m x 3.6 m: curtain wall with mullions and a spandrel band
  const cv = document.createElement('canvas');
  cv.width = 64; cv.height = 154;
  const g = cv.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 64, 154);
  gr.addColorStop(0, '#9fb6c6'); gr.addColorStop(1, '#55697a');
  g.fillStyle = gr; g.fillRect(0, 0, 64, 154);
  g.fillStyle = '#d9dcdf'; g.fillRect(0, 0, 3, 154); g.fillRect(0, 124, 64, 30);
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  return t;
}

export const FACADE_COLORS = ['#e8d9b5', '#d9c7a0', '#efe3c8', '#c9b79a', '#e3c9b0', '#d6d0c2', '#e6d2a8', '#cfc3ad',
  '#e0b9a0', '#b9c4c9', '#d8cfb8', '#f0e6d2'].map((c) => new THREE.Color(c));
export const ROOF_COLORS = ['#8c4a32', '#7a3f2c', '#5f5a55', '#6d6862', '#9a5638', '#4f4b47'].map((c) => new THREE.Color(c));

export const CLASS_COLORS = {
  panel: ['#e9e6dc', '#d9dde0', '#efe2c4', '#dfe8d6', '#f0d9c8', '#d7dbe6'],
  church: ['#d8cfb8', '#cbc0a6', '#e2dccb', '#bfb59d'],
  industrial: ['#c9cbcc', '#b8bcbf', '#d6d2c4', '#a9b1b6'],
  glass: ['#ffffff', '#e6eef4', '#dfe6e0'],
};

// the classes' wall materials with their texture's metres (w across, h a storey), and the roofs' material: the line's
// the tiles' buildings (src/tileObjects.js)
export function lod2Materials() {
  const side = GFX.side, window = (mat, ...rect) => { mat.userData.window = rect; return mat; }; // (the window's part of a texture's tile, which src/nightLight.js lights: left, foot, right, top) // (both faces, or ?gfx=front the front ones only, to measure what the back ones cost: #705)
  const classes = {
    // (snow on whatever points up: roofs, ledges)
    old: { mat: window(weatherize(new THREE.MeshLambertMaterial({ map: facadeTexture(), vertexColors: true, side }), { snow: GROUND_SNOW }), 0.28, 0.22, 0.72, 0.75), w: 3.5, h: 3.2 },
    panel: { mat: window(weatherize(new THREE.MeshLambertMaterial({ map: panelTexture(), vertexColors: true, side }), { snow: GROUND_SNOW }), 0.18, 0.33, 0.51, 0.77), w: 3.6, h: 2.8 },
    church: { mat: weatherize(new THREE.MeshLambertMaterial({ map: churchTexture(), vertexColors: true, side }), { snow: GROUND_SNOW }), w: 5, h: 9 },
    industrial: { mat: weatherize(new THREE.MeshLambertMaterial({ map: industrialTexture(), vertexColors: true, side }), { snow: GROUND_SNOW }), w: 6, h: 4 },
    glass: { mat: window(weatherize(new THREE.MeshLambertMaterial({ map: glassTexture(), vertexColors: true, side }), { snow: GROUND_SNOW }), 0.05, 0.2, 1, 1), w: 1.5, h: 3.6 },
  };
  return { classes, roof: weatherize(new THREE.MeshLambertMaterial({ vertexColors: true, side }), { snow: GROUND_SNOW }) };
}

// Roofs of the drawn buildings (meshes tagged `building`) in a 4 m grid: `roof(x, y)` is the height
// of the highest roof over the point, or null; a point under a roof is inside a building.
export function roofIndex(group) {
  const grid = new Map(), cell = 4;
  group.traverse((m) => {
    if (!m.isMesh || !m.userData.building) return;
    const a = m.geometry.attributes.position;
    for (let i = 0; i + 2 < a.count; i += 3) {
      const t = [];
      for (let k = 0; k < 3; k++) t.push(a.getX(i + k), -a.getZ(i + k), a.getY(i + k));
      const area = (t[3] - t[0]) * (t[7] - t[1]) - (t[4] - t[1]) * (t[6] - t[0]);
      if (Math.abs(area) < 0.5) continue; // walls (vertical) and slivers
      const x0 = Math.floor(Math.min(t[0], t[3], t[6]) / cell), x1 = Math.floor(Math.max(t[0], t[3], t[6]) / cell);
      const y0 = Math.floor(Math.min(t[1], t[4], t[7]) / cell), y1 = Math.floor(Math.max(t[1], t[4], t[7]) / cell);
      for (let ix = x0; ix <= x1; ix++) for (let iy = y0; iy <= y1; iy++) {
        const k = ix * 100003 + iy;
        if (!grid.has(k)) grid.set(k, []);
        grid.get(k).push(t);
      }
    }
  });
  return (x, y) => {
    let best = null;
    for (const t of grid.get(Math.floor(x / cell) * 100003 + Math.floor(y / cell)) || []) {
      const d = (t[4] - t[7]) * (t[0] - t[6]) + (t[6] - t[3]) * (t[1] - t[7]);
      const w1 = ((t[4] - t[7]) * (x - t[6]) + (t[6] - t[3]) * (y - t[7])) / d;
      const w2 = ((t[7] - t[1]) * (x - t[6]) + (t[0] - t[6]) * (y - t[7])) / d;
      if (w1 < 0 || w2 < 0 || w1 + w2 > 1) continue;
      const z = w1 * t[2] + w2 * t[5] + (1 - w1 - w2) * t[8];
      if (best === null || z > best) best = z;
    }
    return best;
  };
}
