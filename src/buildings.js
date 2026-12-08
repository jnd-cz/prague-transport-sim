// SPDX-License-Identifier: AGPL-3.0-or-later
// The buildings: the 3D city model's (LOD2) with their façade and roof textures and the landmarks drawn past the
// fog, else OSM's footprints extruded; the roofs' index for what stands on them.
import * as THREE from 'three';
import { rng } from './random.js';
import { STREET_BELOW } from './heights.js';
import { tramClearance } from './tram.js';
import { CONTACT_WIRE } from './models.js';
import { Ceilings, makeWire, headroomAt, COLLECTOR, WIRE_FROM, SLAB_LEFT } from './wire.js';
import { LANDMARK_TALL, LANDMARK_HIGH, LANDMARK_RISE, landmarkHaze, textureMean } from './landmarks.js';
import { weatherize } from './weather.js';
import { GFX } from './gfx.js';
import { shelterOf } from './platforms.js';
import { ChunkedGeometry, FootprintIndex, GROUND_SNOW, W, addFlatPolygon, pointInRing, signedArea } from './worldMesh.js';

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
const MODEL_UNDER = 0.05; // m: a bridge model's top lies this far under the bed top inside the trams' sweep (#742) ...
const MODEL_REACH = 1.5;  // m: ... its corners from there up to this far over the rail heads (as over a street,
// STREET_REACH: at 0.5 m, with the cut no wider than the trams, the model's slabs 0.5-1.2 m over the rails stood between
// the tracks of Most Legií's junction, 53 m2 on line 17, #13)
// A bridge model's top over a street on the ground (#13): within MODEL_NEAR m of our route the model's corners from
// MODEL_UNDER under the survey's street to STREET_REACH over it come down under the street. Mosty 3D's footprints
// take in the abutments on land, its top there 0-1.5 m over the surveyed street: on line 17, within 40 m of the
// route, 1,229 m2 at Jiráskův most's junction (carriageway 657, sidewalk 219, island 109), 500 m2 at Štefánikův,
// 434 m2 at Most Legií, as light slabs over the carriageway and the crossings.
const MODEL_NEAR = 40, STREET_REACH = 1.5;
const MODEL_SIDE = 0.1, BODY_TOP = WIRE_FROM, COLLECTOR_OVER = 0.1; // m: the trams' space cut out of a model (envelope, below; COLLECTOR: src/wire.js)
// A model's underside lifted to the clearance (src/wire.js CLEARANCE, #71): its corners from LIFT_FROM m over the rails
// (lower is an abutment or a pier's foot) within the wire rule's reach of a lifted point. TOP_OVER: how far up the
// models are read over a track for their tops.
const LIFT_FROM = 3.0, TOP_OVER = 30;
const ROAD_CLEAR = 4.5, DECK_ROADS = ['road', 'parking', 'cycle']; // m: the vehicles' space over a surveyed deck's carriageway
const MODEL_STREETS = new Set(['road', 'sidewalk', 'island', 'median', 'tram', 'parking', 'cycle', 'platform', 'paved']);
export const ROOF_COLORS = ['#8c4a32', '#7a3f2c', '#5f5a55', '#6d6862', '#9a5638', '#4f4b47'].map((c) => new THREE.Color(c));

// Fallback: OSM footprints extruded to their tagged height, sitting on the terrain.
export function buildOsmBuildings(group, data, route, ground) {
  // (snow on the roofs: the faces that point up)
  const facadeMat = weatherize(new THREE.MeshLambertMaterial({ map: facadeTexture(), vertexColors: true }), { snow: GROUND_SNOW });
  const roofMat = weatherize(new THREE.MeshLambertMaterial({ vertexColors: true }), { snow: GROUND_SNOW });
  const walls = new ChunkedGeometry(facadeMat, { uv: true, color: true });
  const roofs = new ChunkedGeometry(roofMat, { color: true });
  let skipped = 0;
  data.buildings.forEach((b, idx) => {
    let ring = b.p;
    let blocked = false;
    for (const p of ring) if (route.distance(p[0], p[1]) < 2.5) { blocked = true; break; }
    let cx = 0, cy = 0;
    for (const p of ring) { cx += p[0]; cy += p[1]; }
    cx /= ring.length; cy /= ring.length;
    if (!blocked && route.distance(cx, cy) < 3) blocked = true;
    if (signedArea(ring) < 0) ring = [...ring].reverse();
    let hmin = Infinity, hsum = 0;
    for (const p of ring) { const h = ground.terrain.height(p[0], p[1]); hmin = Math.min(hmin, h); hsum += h; }
    let base = hmin - 1, top = hsum / ring.length + b.h;
    if (blocked) {
      // the tracks pass under this building (e.g. Letenska): raise it over the tram and wire
      skipped++;
      let ht = -Infinity;
      for (const p of ring) ht = Math.max(ht, ground.at(p[0], p[1], true));
      base = Math.max(ht, ground.at(cx, cy, true)) + 6.4;
      top = Math.max(base + 4, top);
    }
    const r = rng(idx * 7919 + 13);
    const col = FACADE_COLORS[Math.floor(r() * FACADE_COLORS.length)].toArray();
    const small = b.h < 4;
    const c = walls._chunk(ring[0][0], ring[0][1]);
    let u = 0;
    for (let i = 0; i < ring.length; i++) {
      const a = ring[i], d = ring[(i + 1) % ring.length];
      const len = Math.hypot(d[0] - a[0], d[1] - a[1]);
      const u0 = small ? 0 : u / 3.5, u1 = small ? 0 : (u + len) / 3.5;
      const v0 = small ? 0 : (base - top) / 3.2;
      const a0 = W(a[0], a[1], base), b0 = W(d[0], d[1], base), b1 = W(d[0], d[1], top), a1 = W(a[0], a[1], top);
      walls.tri(c, a0, b0, b1, [u0, v0, u1, v0, u1, 0], col);
      walls.tri(c, a0, b1, a1, [u0, v0, u1, 0, u0, 0], col);
      u += len;
    }
    addFlatPolygon(roofs, ring, top, ROOF_COLORS[Math.floor(r() * ROOF_COLORS.length)].toArray());
  });
  walls.build(group, 'building');
  roofs.build(group, 'building');
  console.log(`buildings: ${data.buildings.length} (${skipped} spanning the track)`);
}

// IPR Praha LOD2 buildings (real roof shapes, absolute heights). Walls get the facade texture
// (u along the wall, v up from the building's base), roofs a colour by slope. Buildings the
// track passes under are lifted clear of the tram; foundations are sunk to hide terrain gaps.
// building type from the OSM footprint under it, the roof shape and the size
const CHURCH = new Set(['church', 'cathedral', 'chapel', 'religious', 'synagogue', 'mosque', 'temple', 'monastery']);
const INDUSTRIAL = new Set(['industrial', 'warehouse', 'garage', 'garages', 'service', 'hangar', 'factory', 'manufacture',
  'storage_tank', 'transportation', 'train_station', 'shed', 'depot', 'parking']);
const OFFICE = new Set(['office', 'commercial', 'retail', 'hotel', 'supermarket', 'hospital', 'university', 'public']);
const RESID = new Set(['apartments', 'residential', 'yes', 'dormitory', 'flats']);
function buildingClass(kind, flatShare, height, area) {
  if (CHURCH.has(kind)) return 'church';
  if (INDUSTRIAL.has(kind)) return 'industrial';
  if (OFFICE.has(kind) && flatShare > 0.8 && height > 12) return 'glass';
  if (RESID.has(kind) && flatShare > 0.85 && height >= 15 && area >= 250) return 'panel';
  if (flatShare > 0.9 && height < 9 && area > 600) return 'industrial';
  return 'old';
}
export const CLASS_COLORS = {
  panel: ['#e9e6dc', '#d9dde0', '#efe2c4', '#dfe8d6', '#f0d9c8', '#d7dbe6'],
  church: ['#d8cfb8', '#cbc0a6', '#e2dccb', '#bfb59d'],
  industrial: ['#c9cbcc', '#b8bcbf', '#d6d2c4', '#a9b1b6'],
  glass: ['#ffffff', '#e6eef4', '#dfe6e0'],
};

// The contact wire's height under the bridge models (src/wire.js, #71), before anything is cut or drawn under them: what
// of the models stands over a track's collector (within COLLECTOR m of a drawn track, WIRE_FROM m or more over its
// rails), sampled every 0.4 m; the wire of every track passes under it, and the trams' space in a model ends at the
// wire. A model that leaves less than the clearance posted for the way under it (data.headroom, tools/clearances.py;
// the legal height where nothing is posted) counts as lifted to it, as buildLod2 then lifts it (LIFT_FROM, below).
// Sets and returns ground.wire.
export function bridgeWire(data, ground) {
  const geo = data.geo.buildings, arr = geo.arr, q = geo.q;
  const ceilings = new Ceilings();
  // A triangle's points over a track: halved along its longest side down to SCAN m, a piece dropped as soon as no
  // track comes within REACH m of it or it lies lower than WIRE_FROM m over the lowest rail that near (a deck the
  // tracks run on), the last pieces' corners taken. (Every 0.4 m of every triangle near a track asked for its distance
  // to the tracks: 9.3 s of line 17's load, the decks the tracks run on sampled whole.) The tracks' index answers to
  // its cells' 10 m; a larger piece is halved unasked.
  const REACH = COLLECTOR + 0.1, SCAN = 0.5, own = ground.trackOwn;
  const scan = (a, b, c) => {
    const cx = (a[0] + b[0] + c[0]) / 3, cy = (a[1] + b[1] + c[1]) / 3;
    const r = Math.sqrt(Math.max((a[0] - cx) ** 2 + (a[1] - cy) ** 2, (b[0] - cx) ** 2 + (b[1] - cy) ** 2, (c[0] - cx) ** 2 + (c[1] - cy) ** 2)) + REACH;
    if (r <= 9) {
      const low = own.lowest(cx, cy, r);
      if (low === null || Math.max(a[2], b[2], c[2]) <= low + WIRE_FROM) return;
    }
    const lab = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]), lbc = Math.hypot(c[0] - b[0], c[1] - b[1], c[2] - b[2]), lca = Math.hypot(a[0] - c[0], a[1] - c[1], a[2] - c[2]);
    const m = Math.max(lab, lbc, lca);
    if (m <= SCAN) {
      // (a last piece's corners, not its centre: the model's own corners and edges are among them, and a face's lowest
      // edge is what the wire passes under. By their centres the lowest point of the bridge over line 9 at s 800 read
      // 4.44 m over the rails, by the points inside each triangle before that 4.72 m.)
      for (const p of [a, b, c]) {
        if (!ground.trackWithin(p[0], p[1], REACH)) continue;
        const zr = ground.trackAt(p[0], p[1]);
        // (to TOP_OVER m up: a model's top over a point says how far its underside can be lifted)
        if (p[2] > zr + WIRE_FROM && p[2] < zr + TOP_OVER) ceilings.add(p[0], p[1], p[2], zr);
      }
      return;
    }
    if (m === lab) { const d = mid(a, b); scan(a, d, c); scan(d, b, c); }
    else if (m === lbc) { const d = mid(b, c); scan(a, b, d); scan(a, d, c); }
    else { const d = mid(c, a); scan(a, b, d); scan(d, b, c); }
  };
  if (own && ground.trackWithin && ground.trackAt) {
    for (const ch of geo.chunks) {
      if (!ch.k) continue;
      const [ox, oy, oz] = ch.o;
      let v = ch.v;
      for (const [bi, count] of ch.b.entries()) {
        if (ch.k[bi] === 1) {
          for (let t = v; t < v + count; t += 3) {
            scan([ox + arr[t * 3] * q, oy + arr[t * 3 + 1] * q, oz + arr[t * 3 + 2] * q], [ox + arr[t * 3 + 3] * q, oy + arr[t * 3 + 4] * q, oz + arr[t * 3 + 5] * q],
              [ox + arr[t * 3 + 6] * q, oy + arr[t * 3 + 7] * q, oz + arr[t * 3 + 8] * q]);
          }
        }
        v += count;
      }
    }
  }
  ceilings.lift(headroomAt(data.headroom));
  ground.wire = makeWire(data.tracks, ceilings, CONTACT_WIRE);
  const place = (d) => `(${d.x}, ${d.y}) a structure ${d.under} m over the rails`;
  if (ground.wire.lifts.length) console.log(`bridge models: the underside lifted to the clearance at ${ground.wire.lifts.length} places: ` + ground.wire.lifts.map((d) => `(${d.x}, ${d.y}) from ${d.from} to ${d.to} m over the rails (clearance ${d.mh} m)`).join('; '));
  if (ground.wire.drops.length) console.log(`contact wire: lower at ${ground.wire.drops.length} places: ` + ground.wire.drops.map((d) => `${place(d)}, the wire ${d.wire} m, back to ${CONTACT_WIRE} m within ${d.reach} m`).join('; '));
  if (ground.wire.impossible.length) console.log(`contact wire: ${ground.wire.impossible.length} places lower than a collector reaches, the wire left as it is and the model cut: ` + ground.wire.impossible.map(place).join('; '));
  return ground.wire;
}

// the classes' wall materials with their texture's metres (w across, h a storey), and the roofs' material: the line's
// buildings' (buildLod2) and the tiles' (src/tileObjects.js)
export function lod2Materials() {
  const side = GFX.side; // (both faces, or ?gfx=front the front ones only, to measure what the back ones cost: #705)
  const classes = {
    // (snow on whatever points up: roofs, ledges)
    old: { mat: weatherize(new THREE.MeshLambertMaterial({ map: facadeTexture(), vertexColors: true, side }), { snow: GROUND_SNOW }), w: 3.5, h: 3.2 },
    panel: { mat: weatherize(new THREE.MeshLambertMaterial({ map: panelTexture(), vertexColors: true, side }), { snow: GROUND_SNOW }), w: 3.6, h: 2.8 },
    church: { mat: weatherize(new THREE.MeshLambertMaterial({ map: churchTexture(), vertexColors: true, side }), { snow: GROUND_SNOW }), w: 5, h: 9 },
    industrial: { mat: weatherize(new THREE.MeshLambertMaterial({ map: industrialTexture(), vertexColors: true, side }), { snow: GROUND_SNOW }), w: 6, h: 4 },
    glass: { mat: weatherize(new THREE.MeshLambertMaterial({ map: glassTexture(), vertexColors: true, side }), { snow: GROUND_SNOW }), w: 1.5, h: 3.6 },
  };
  return { classes, roof: weatherize(new THREE.MeshLambertMaterial({ vertexColors: true, side }), { snow: GROUND_SNOW }) };
}

// `bridgesOnly`: the bridge models alone (the buildings are the tiles', src/tileObjects.js, #1145)
export function buildLod2(group, data, route, ground, bridgesOnly = false) {
  const geo = data.geo.buildings, arr = geo.arr, q = geo.q;
  const { classes: CLASSES, roof: roofMat } = lod2Materials();
  // OSM footprints say what a building is (church, apartments, warehouse ...)
  const osm = new FootprintIndex(data.buildings.map((b) => b.p));
  const kindAt = (x, y) => {
    const arr2 = osm.map.get(`${Math.floor(x / osm.cell)},${Math.floor(y / osm.cell)}`);
    if (!arr2) return 'yes';
    for (const e of arr2) if (x >= e.minX && x <= e.maxX && y >= e.minY && y <= e.maxY && pointInRing(x, y, e.ring)) return e.kind || 'yes';
    return 'yes';
  };
  data.buildings.forEach((b, i) => { osm.entries[i].kind = b.k; });
  const counts = {};
  let bIndex = 0, lifted = 0, total = 0, undersides = 0, surrogates = 0;
  // The IPR shelters stand on the survey's footprints (src/platforms.js, #889); IPR's LOD2 has some shelters as solids of
  // their own (Spojovací A: one covering 11.81 of the footprint's 14.00 m²). A solid over at least SURROGATE_COVER of a
  // footprint, its box at most SURROGATE_BOX times the footprint's area and SURROGATE_TALL m high, is that shelter, left
  // out; a building beside it covers none of the footprint and stays.
  const SURROGATE_COVER = 0.5, SURROGATE_BOX = 3, SURROGATE_TALL = 4.5;
  const shelters = (data.features?.of('shelter') || []).filter((o) => !shelterOf(o).reject).map((o) => {
    const h = ((o.heading ?? 0) * Math.PI) / 180, fx = Math.sin(h), fy = Math.cos(h), lx = fy, ly = -fx, pts = [];
    for (let a = -o.length / 2 + 0.25; a < o.length / 2; a += 0.5) for (let b = -o.width / 2 + 0.25; b < o.width / 2; b += 0.5) pts.push([o.x + a * lx + b * fx, o.y + a * ly + b * fy]);
    const r = Math.hypot(o.length, o.width) / 2;
    return { pts, area: o.length * o.width, x0: o.x - r, x1: o.x + r, y0: o.y - r, y1: o.y + r };
  });
  const inTri = (px, py, ax, ay, bx, by, cx, cy) => {
    const d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by), d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy), d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay);
    return !((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0));
  };
  const surrogate = (xs, ys, zs, count) => {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    for (let i = 0; i < count; i++) { x0 = Math.min(x0, xs[i]); x1 = Math.max(x1, xs[i]); y0 = Math.min(y0, ys[i]); y1 = Math.max(y1, ys[i]); z0 = Math.min(z0, zs[i]); z1 = Math.max(z1, zs[i]); }
    if (z1 - z0 > SURROGATE_TALL) return false;
    return shelters.some((s) => {
      if (x1 < s.x0 || x0 > s.x1 || y1 < s.y0 || y0 > s.y1 || (x1 - x0) * (y1 - y0) > SURROGATE_BOX * s.area) return false;
      let hit = 0;
      for (const [px, py] of s.pts) {
        for (let t = 0; t + 2 < count; t += 3) if (inTri(px, py, xs[t], ys[t], xs[t + 1], ys[t + 1], xs[t + 2], ys[t + 2])) { hit++; break; }
      }
      return hit >= SURROGATE_COVER * s.pts.length;
    });
  };
  // the car roads on bridges: a bridge model is cut out over them too (half their width, 0.4-4.5 m over
  // their surface; parapet blocks 1.2-1.7 m over the deck stood in the lanes, the lint deckClip)
  const bridgeRoads = new Map(), RC = 20;
  for (const r of data.roads) {
    if (!r.b || !r.c) continue;
    const hf = ground.way(r.way || r.p, true);
    for (let i = 1; i < r.p.length; i++) {
      const a = r.p[i - 1], b = r.p[i], seg = { a, b, hw: r.w / 2, hf };
      for (let gx = Math.floor((Math.min(a[0], b[0]) - 25) / RC); gx <= Math.floor((Math.max(a[0], b[0]) + 25) / RC); gx++) {
        for (let gy = Math.floor((Math.min(a[1], b[1]) - 25) / RC); gy <= Math.floor((Math.max(a[1], b[1]) + 25) / RC); gy++) {
          const k = gx * 100003 + gy;
          if (!bridgeRoads.has(k)) bridgeRoads.set(k, []);
          bridgeRoads.get(k).push(seg);
        }
      }
    }
  }
  // the bridge road under (x, y) within its half width (+ how far), or null
  const roadUnder = (x, y, pad = 0) => {
    for (const sg of bridgeRoads.get(Math.floor(x / RC) * 100003 + Math.floor(y / RC)) || []) {
      const { a, b } = sg, ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey || 1e-9;
      const t = Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / l2));
      if (Math.hypot(a[0] + ex * t - x, a[1] + ey * t - y) < sg.hw + pad) return sg;
    }
    return null;
  };
  // (x, y) in the space the trams sweep in plan, ours and the opposite track's (3 m beyond each, the profile's
  // cross-section): the top of rail `zr` and the bed top `zb` there, else null (n: its nearest route point)
  const sweep = (x, y, n = route.nearest(x, y)) => {
    if (!n) return null;
    const o = ground.profile.backOffset(n.s);
    if (n.d > Math.abs(o) + 3.5) return null;
    const q = route.at(n.s), l = q.hx * (y - q.y) - q.hy * (x - q.x); // (left > 0, as src/world.js lateralOf)
    if (l < Math.min(0, o) - 3 || l > Math.max(0, o) + 3) return null;
    // (each track's own rails and bed to the line midway between them: the cross-section's line from one track to
    // the other left the model 0.22 m over our bed where the other track stands higher, line 22 s 18184)
    const lb = ground.profile.onBack(n.s, l) ? o : 0, zr = ground.profile.heightAt(n.s, lb);
    return { zr, zb: zr - ground.profile.lift(n.s, lb) };
  };
  // The space a tram takes on each track (ours, and the opposite one at its offset), cut out of a bridge model: the car
  // body, the half width a T3 sweeps there (src/tram.js tramClearance less its margin) and MODEL_SIDE m, from just over
  // the rail heads up to BODY_TOP m, and the collector, COLLECTOR m a side from there to COLLECTOR_OVER m over the
  // contact wire there (ground.wire, src/wire.js: lower under a structure, so that a bridge lower than the wire's normal
  // height is not cut, #71; the lint's mounted-clear-of-tram takes the same two boxes). No wider: the cut was 3 m past each track
  // and 5.8 m high, and took 314 m2 of faces off Trojský most's arch, whose legs come no nearer than 1.62 m to a track's
  // axis at the body's height and pass 5.50 m over the rails at their lowest (line 17 s 17970; the maintainer, #13:
  // the model kept whole). For a point: how far it lies inside each face of each box, m (left, right, floor, ceiling
  // of our track's body, of its collector, then the opposite track's two); null off the route.
  const envelope = (x, y, z) => {
    const n = route.nearest(x, y);
    if (!n) return null;
    const o = ground.profile.backOffset(n.s), E = new Array(16).fill(-1);
    if (n.d > Math.abs(o) + 3.5) return E;
    const q = route.at(n.s), l = q.hx * (y - q.y) - q.hy * (x - q.x), hw = tramClearance(route, n.s) - 0.25 + MODEL_SIDE;
    for (let i = 0; i < (o ? 2 : 1); i++) {
      const a = i ? o : 0, zr = ground.profile.heightAt(n.s, a), h = z - zr, d = l - a, k = i * 8;
      const c = i ? route.offset(n.s, o) : q, wire = ground.wire ? ground.wire.over(c.x, c.y, zr) : CONTACT_WIRE;
      E[k] = d + hw; E[k + 1] = hw - d; E[k + 2] = h - 0.02; E[k + 3] = BODY_TOP - h;
      E[k + 4] = d + COLLECTOR; E[k + 5] = COLLECTOR - d; E[k + 6] = h - BODY_TOP; E[k + 7] = wire + COLLECTOR_OVER - h;
    }
    return E;
  };
  const inEnvelope = (E) => !!E && [0, 4, 8, 12].some((k) => E[k] > 0 && E[k + 1] > 0 && E[k + 2] > 0 && E[k + 3] > 0);
  // landmarks (src/landmarks.js): in meshes of their own with a lighter haze, and their triangles copied for the pass
  // past the far plane; "high ground" over the line's typical ground, the median along its route
  const along = [];
  for (let s = 0; s < route.length; s += 50) { const p = route.at(s); along.push(ground.at(p.x, p.y)); }
  along.sort((a, b) => a - b);
  const baseMed = along[along.length >> 1] ?? 0;
  const lmPos = [], lmNor = [], lmCol = [], lmMats = new Map();
  let lmCount = 0;
  const lmList = []; // [x, y, height, base]: which buildings the rule picked (window.landmarks.list)
  const lmMat = (m) => {
    if (!lmMats.has(m)) lmMats.set(m, landmarkHaze(weatherize(m.clone(), m.userData.weather)));
    return lmMats.get(m);
  };
  if (!ground.wire) bridgeWire(data, ground);
  for (const ch of geo.chunks) {
    const [ox, oy, oz] = ch.o;
    const walls = {}, wallsL = {};
    for (const k in CLASSES) { walls[k] = { pos: [], nor: [], uv: [], col: [] }; wallsL[k] = { pos: [], nor: [], uv: [], col: [] }; }
    const rPos = [], rNor = [], rCol = [], lrPos = [], lrNor = [], lrCol = [];
    let v = ch.v;
    for (const [bi, count] of ch.b.entries()) {
      const isBridge = ch.k?.[bi] === 1; // Mosty 3D: concrete, never lifted or sunk
      if (bridgesOnly && !isBridge) { v += count; bIndex++; continue; }
      // decode this building
      let xs = new Float32Array(count), ys = new Float32Array(count), zs = new Float32Array(count);
      let zmin = Infinity;
      for (let i = 0; i < count; i++, v++) {
        xs[i] = ox + arr[v * 3] * q;
        ys[i] = oy + arr[v * 3 + 1] * q;
        zs[i] = oz + arr[v * 3 + 2] * q;
        zmin = Math.min(zmin, zs[i]);
      }
      if (!isBridge && shelters.length && surrogate(xs, ys, zs, count)) { surrogates++; bIndex++; continue; }
      // a bridge model near our track: triangles split to <= 1.5 m, so the tram's envelope (below) cuts
      // just that space out of it (a coarse block's top, 1.6-1.9 m over the surveyed bed, spanned the
      // track with triangles whose centres lay outside the envelope: Modřany s 5070, 5824)
      let n3 = count;
      if (isBridge) {
        const near = (t) => [0, 1, 2].some((k) => route.distance(xs[t + k], ys[t + k]) < MODEL_NEAR || roadUnder(xs[t + k], ys[t + k], 25) || ground.dtm?.deckAt(xs[t + k], ys[t + k]) != null);
        const out = [];
        const split = (a, b, c, depth) => {
          const l = (p, q2) => Math.hypot(p[0] - q2[0], p[1] - q2[1], p[2] - q2[2]);
          const lab = l(a, b), lbc = l(b, c), lca = l(c, a), m = Math.max(lab, lbc, lca);
          if (m <= 1.5 || depth > 10) { out.push(a, b, c); return; }
          const mid = (p, q2) => [(p[0] + q2[0]) / 2, (p[1] + q2[1]) / 2, (p[2] + q2[2]) / 2];
          if (m === lab) { const d = mid(a, b); split(a, d, c, depth + 1); split(d, b, c, depth + 1); }
          else if (m === lbc) { const d = mid(b, c); split(a, b, d, depth + 1); split(a, d, c, depth + 1); }
          else { const d = mid(c, a); split(a, b, d, depth + 1); split(d, b, c, depth + 1); }
        };
        for (let t = 0; t < count; t += 3) {
          const P = [0, 1, 2].map((k) => [xs[t + k], ys[t + k], zs[t + k]]);
          if (near(t)) split(P[0], P[1], P[2], 0);
          else out.push(...P);
        }
        // The underside lifted to the clearance where the model leaves less over a track (src/wire.js CLEARANCE, #71):
        // each corner between LIFT_FROM m over the rails and the height asked for comes up to it, or to SLAB_LEFT m
        // under the model's own top there, whichever is lower. A corner of the top stays (its top is itself), so a
        // stair or a ramp keeps its surface.
        const Wr = ground.wire;
        let nearLift = false;
        if (Wr.lifts.length) { // (the models near a lifted place alone: by their boxes)
          let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
          for (let i = 0; i < count; i++) { x0 = Math.min(x0, xs[i]); x1 = Math.max(x1, xs[i]); y0 = Math.min(y0, ys[i]); y1 = Math.max(y1, ys[i]); }
          nearLift = Wr.liftNear(x0, y0, x1, y1);
        }
        if (nearLift) {
          const L = out.map((p) => { const l = Wr.liftAt(p[0], p[1]); return l && p[2] >= l.zr + LIFT_FROM && p[2] < l.to ? l : null; });
          if (L.some(Boolean)) {
            const tops = new Ceilings(); // (the model's own points near the lifted places, every 0.3 m)
            for (let t = 0; t < out.length; t += 3) {
              const [a, b, c] = [out[t], out[t + 1], out[t + 2]];
              if (!Wr.liftNear(Math.min(a[0], b[0], c[0]), Math.min(a[1], b[1], c[1]), Math.max(a[0], b[0], c[0]), Math.max(a[1], b[1], c[1]))) continue;
              const n = Math.max(1, Math.ceil(Math.max(Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]), Math.hypot(c[0] - a[0], c[1] - a[1], c[2] - a[2])) / 0.3));
              for (let i = 0; i <= n; i++) for (let j = 0; i + j <= n; j++) {
                const bu = i / n, bv = j / n, bw = 1 - bu - bv, x = bw * a[0] + bu * b[0] + bv * c[0], y = bw * a[1] + bu * b[1] + bv * c[1];
                if (Wr.liftNear(x, y, x, y)) tops.add(x, y, bw * a[2] + bu * b[2] + bv * c[2]);
              }
            }
            for (let i = 0; i < out.length; i++) {
              if (!L[i]) continue;
              const p = out[i], z = Math.min(L[i].to, tops.highest(p[0], p[1], 0.45) - SLAB_LEFT);
              if (z > p[2]) { out[i] = [p[0], p[1], z]; undersides++; }
            }
          }
        }
        // The trams' space (envelope, above) is cut out of the model along its own faces (#13: a clean cut, not dropped
        // triangles): a triangle that reaches into one of its boxes is clipped at the box's two sides, its floor and its
        // ceiling, and what lies inside goes. Dropped by their centres alone, the triangles left teeth up to 1.5 m long
        // along the cut (the underside of the road bridge over line 22 at s 18170).
        const clipPoly = (poly, k, sign) => { // (the part of a polygon where sign * its k-th term >= 0)
          const res = [];
          for (let i = 0; i < poly.length; i++) {
            const a = poly[i], b = poly[(i + 1) % poly.length], fa = sign * a[k], fb = sign * b[k];
            if (fa >= 0) res.push(a);
            if ((fa >= 0) !== (fb >= 0)) { const u = fa / (fa - fb); res.push(a.map((v, j) => v + (b[j] - a[j]) * u)); }
          }
          return res;
        };
        const cut = [];
        let clipped = 0;
        for (let t = 0; t < out.length; t += 3) {
          const P = [out[t], out[t + 1], out[t + 2]];
          const c = route.nearest((P[0][0] + P[1][0] + P[2][0]) / 3, (P[0][1] + P[1][1] + P[2][1]) / 3);
          const F = c && c.d < Math.abs(ground.profile.backOffset(c.s)) + 5.5 ? P.map((p) => envelope(p[0], p[1], p[2])) : null;
          // (a box the triangle lies wholly outside one face of leaves it as it is)
          const reaches = (b) => ![0, 1, 2, 3].some((k) => F.every((f) => f[b * 4 + k] <= 0));
          if (!F || F.some((f) => !f) || ![0, 1, 2, 3].some(reaches)) { cut.push(...P); continue; }
          clipped++;
          let pieces = [P.map((p, i) => [p[0], p[1], p[2], ...F[i]])];
          for (let b = 0; b < 4; b++) {
            const next = [];
            for (let rest of pieces) {
              if ([0, 1, 2, 3].some((k) => rest.every((v) => v[3 + b * 4 + k] <= 0))) { next.push(rest); continue; }
              for (let k = 3 + b * 4; k < 7 + b * 4 && rest.length >= 3; k++) {
                const outside = clipPoly(rest, k, -1);
                if (outside.length >= 3) next.push(outside);
                rest = clipPoly(rest, k, 1);
              }
            }
            pieces = next;
          }
          for (const poly of pieces) for (let i = 2; i < poly.length; i++) cut.push(poly[0], poly[i - 1], poly[i]);
        }
        if (clipped || out.length !== count) {
          n3 = cut.length;
          xs = Float32Array.from(cut, (p) => p[0]); ys = Float32Array.from(cut, (p) => p[1]); zs = Float32Array.from(cut, (p) => p[2]);
        }
      }
      // the tram passes under it (a passage): lift everything below the wire clear of the track
      let clear = -Infinity;
      for (let i = 0; i < n3; i += 3) {
        if (route.distance(xs[i], ys[i]) < 2.5) clear = Math.max(clear, ground.at(xs[i], ys[i], true) + 6.3);
      }
      if (isBridge) clear = -Infinity;
      if (clear > zmin + 0.5) {
        lifted++;
        for (let i = 0; i < n3; i++) zs[i] = Math.max(zs[i], clear);
        zmin = clear;
      } else if (!isBridge) {
        for (let i = 0; i < n3; i++) if (zs[i] < zmin + 0.3) zs[i] -= 2.5; // sink the foundation
      }
      const r = rng(bIndex * 7919 + 13);
      // classify: roof flatness, height, footprint size, OSM tag under the centroid
      let flat = 0, roof = 0, zmax = -Infinity, minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity, cxs = 0, cys = 0;
      for (let t = 0; t < n3; t += 3) {
        const ux = xs[t + 1] - xs[t], uy = ys[t + 1] - ys[t], uz = zs[t + 1] - zs[t], vx = xs[t + 2] - xs[t], vy = ys[t + 2] - ys[t], vz = zs[t + 2] - zs[t];
        const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx, l = Math.hypot(nx, ny, nz);
        if (l > 1e-6 && Math.abs(nz) / l > 0.3) { roof += l; if (Math.abs(nz) / l > 0.97) flat += l; }
      }
      for (let i = 0; i < n3; i++) {
        zmax = Math.max(zmax, zs[i]); cxs += xs[i]; cys += ys[i];
        minX = Math.min(minX, xs[i]); maxX = Math.max(maxX, xs[i]); minY = Math.min(minY, ys[i]); maxY = Math.max(maxY, ys[i]);
      }
      const cls = buildingClass(kindAt(cxs / n3, cys / n3), roof ? flat / roof : 0, zmax - zmin, (maxX - minX) * (maxY - minY) * 0.6);
      counts[isBridge ? 'bridge' : cls] = (counts[isBridge ? 'bridge' : cls] || 0) + 1;
      const lm = !isBridge && (zmax - zmin >= LANDMARK_TALL || (zmax - zmin >= LANDMARK_HIGH && zmin >= baseMed + LANDMARK_RISE));
      if (lm) { lmCount++; lmList.push([Math.round(cxs / n3), Math.round(cys / n3), Math.round(zmax - zmin), Math.round(zmin)]); }
      const C = CLASSES[cls], W = (lm ? wallsL : walls)[cls], pal = CLASS_COLORS[cls];
      const RP = lm ? lrPos : rPos, RN = lm ? lrNor : rNor, RC2 = lm ? lrCol : rCol;
      const facade = pal ? new THREE.Color(pal[Math.floor(r() * pal.length)]) : FACADE_COLORS[Math.floor(r() * FACADE_COLORS.length)];
      const roofTile = ROOF_COLORS[Math.floor(r() * 3)], roofFlat = new THREE.Color('#77736d');
      for (let t = 0; t < n3; t += 3) {
        const ax = xs[t], ay = ys[t], bx = xs[t + 1], by = ys[t + 1], cx = xs[t + 2], cy = ys[t + 2];
        let az = zs[t], bz = zs[t + 1], cz = zs[t + 2];
        // nothing of a bridge model inside the trams' space (envelope, above; the clip took it out, this holds for what
        // the clip's straight cuts left): at the north end of Čechův most a slab 3.7 m above the deck cut through the
        // tram, and the model's top 0-0.5 m over the real deck would cover the rails (src/heights.js)
        if (isBridge) {
          const mx = (ax + bx + cx) / 3, my = (ay + by + cy) / 3, n = route.nearest(mx, my);
          if (inEnvelope(envelope(mx, my, (az + bz + cz) / 3))) continue;
          // (and under that space the model lies under the bed, not in the ballast up to the rail heads: its corners
          // within the sweep come down to MODEL_UNDER under the bed top, the opposite track's bed under its rails
          // (the profile's cross-section, #197: on main its rails ran on the model's top). Krejcárek, line 37: the track climbs
          // 6.2 % onto the viaduct's north end, numeric DI of 2023 and the archive alike, where the coarse model's top
          // falls 2 %: it stood 0.06-0.19 m over the bed top at s 3480-3488, and 0.04-0.06 m over it before the
          // south abutment, s 3030-3038, #742. A triangle's corners lie within 1.5 m of its centre: the split above)
          if (n && n.d < MODEL_NEAR + 1.5) {
            const under = (x, y, z) => {
              const w = sweep(x, y);
              // (to MODEL_REACH over the rail heads only: a road bridge's underside 5.6 m over the track came down
              // as spikes, line 22 s 18184)
              if (w) return z > w.zb - MODEL_UNDER && z < w.zr + MODEL_REACH ? w.zb - MODEL_UNDER : z;
              // (off the tracks, over the survey's street on the ground: under it, #13)
              const g = route.distance(x, y) < MODEL_NEAR ? ground.dtm?._hitTri(x, y) : null;
              return g && MODEL_STREETS.has(g.c) && z > g.z - MODEL_UNDER && z < g.z + STREET_REACH ? g.z - MODEL_UNDER : z;
            };
            az = under(ax, ay, az); bz = under(bx, by, bz); cz = under(cx, cy, cz);
          }
          // (over a flat deck, flushDtm, the deck and its parapets are the survey's: the model's top showed between the
          // survey's areas as grey bars across the ballast, and its edge beam as teeth along the deck's edge, #549)
          if (n && n.d < 8 && ground.dtm?.flatDeck?.(n.s)) {
            // (by its highest corner: by the centre, the corners of the split triangles poked through the ballast)
            const zd = ground.profile.height(n.s) - ground.profile.lift(n.s) - STREET_BELOW, hz = Math.max(az, bz, cz);
            // (and only wholly over the survey's deck: past its end the model is the deck, and cut it left a hole under
            // the track before the abutment, s 3032-3038)
            const onDeck = (x, y) => ground.dtm.deckAt(x, y, zd, 0.5) !== null;
            if (hz > zd - 0.1 && Math.min(az, bz, cz) < zd + 5.8 && onDeck(ax, ay) && onDeck(bx, by) && onDeck(cx, cy)) continue;
          }
          const mz = (az + bz + cz) / 3;
          // (an OSM road's ribbon is drawn on a bridge where the survey has no deck, src/streets.js: there the ribbon's
          // width and height are the vehicles' space. Where the survey has the deck its carriageway is, below: the
          // ribbon of a street with tracks is as wide as the tracks too, and its space took Trojský most's arch legs
          // off 1.5-4.5 m over the deck, 147 m2, 3-8 m from the route, #13)
          const zdk = ground.dtm?.deckAt(mx, my, mz - ROAD_CLEAR / 2 - 0.1, ROAD_CLEAR / 2 + 0.1);
          const rd = zdk === null || zdk === undefined ? roadUnder(mx, my) : null;
          if (rd) {
            const zr = rd.hf(mx, my);
            if (mz > zr + 0.14 && mz < zr + ROAD_CLEAR) continue; // (from just over the ribbon, drawn 0.12 over zr)
          }
          // Over the surveyed deck (the survey is exact, the model coarse: at Štefánikův most its top stood in the track
          // and the roads): nothing of the model over a carriageway of the deck up to ROAD_CLEAR m, the vehicles' space.
          const overRoad = (cl) => { const zc = ground.dtm?.deckAt(mx, my, mz - ROAD_CLEAR / 2, ROAD_CLEAR / 2, cl); return zc !== null && zc !== undefined && mz > zc; };
          if (DECK_ROADS.some(overRoad)) continue;
          // Elsewhere on the deck the model's corners up to STREET_REACH m over it come down under it: its top 0-0.5 m
          // over the real deck, its low blocks, and the corners that stood through the deck as light specks in Trojský
          // most's lanes (141 m2, #13). What stands higher stays, the bridge's own: the legs of Trojský most's arch come
          // down beside the tracks, and everything up to 4.7 m over the deck was dropped (the maintainer, #13: the model
          // kept whole).
          const below = (x, y, z) => {
            const zc = ground.dtm?.deckAt(x, y, z, STREET_REACH);
            return zc !== null && zc !== undefined && z > zc - MODEL_UNDER ? zc - MODEL_UNDER : z;
          };
          az = below(ax, ay, az); bz = below(bx, by, bz); cz = below(cx, cy, cz);
        }
        let nx = (by - ay) * (cz - az) - (bz - az) * (cy - ay);
        let ny = (bz - az) * (cx - ax) - (bx - ax) * (cz - az);
        let nz = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
        const l = Math.hypot(nx, ny, nz);
        if (l < 1e-6) continue;
        nx /= l; ny /= l; nz /= l;
        const tri = [[ax, ay, az], [bx, by, bz], [cx, cy, cz]];
        if (isBridge) {
          const k = 0.75 + 0.25 * Math.abs(nz);
          for (const [x, y, z] of tri) { rPos.push(x, z, -y); rNor.push(nx, nz, -ny); rCol.push(0.62 * k, 0.61 * k, 0.58 * k); }
        } else if (Math.abs(nz) > 0.3) {
          const col = Math.abs(nz) > 0.97 ? roofFlat : roofTile;
          for (const [x, y, z] of tri) { RP.push(x, z, -y); RN.push(nx, nz, -ny); RC2.push(col.r, col.g, col.b); }
          if (lm) for (const [x, y, z] of tri) { lmPos.push(x, z, -y); lmNor.push(nx, nz, -ny); lmCol.push(col.r, col.g, col.b); }
        } else {
          const hl = Math.hypot(nx, ny) || 1, tx = -ny / hl, ty = nx / hl;
          for (const [x, y, z] of tri) {
            W.pos.push(x, z, -y); W.nor.push(nx, nz, -ny); W.col.push(facade.r, facade.g, facade.b);
            W.uv.push((x * tx + y * ty) / C.w, (z - zmin - 0.4) / C.h);
          }
          if (lm) {
            const t = textureMean(C.mat.map); // (the copy has no texture: its mean)
            for (const [x, y, z] of tri) { lmPos.push(x, z, -y); lmNor.push(nx, nz, -ny); lmCol.push(facade.r * t, facade.g * t, facade.b * t); }
          }
        }
      }
      bIndex++;
      total++;
    }
    const mk = (pos, nor, col, uv, mat, landmark = false) => {
      if (!pos.length) return;
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
      g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
      if (uv) g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
      g.computeBoundingSphere();
      const m = new THREE.Mesh(g, mat);
      m.matrixAutoUpdate = false;
      m.userData.building = true; // read by the lints (trees in buildings)
      if (landmark) m.userData.landmark = true;
      group.add(m);
    };
    for (const k in walls) mk(walls[k].pos, walls[k].nor, walls[k].col, walls[k].uv, CLASSES[k].mat);
    mk(rPos, rNor, rCol, null, roofMat);
    for (const k in wallsL) mk(wallsL[k].pos, wallsL[k].nor, wallsL[k].col, wallsL[k].uv, lmMat(CLASSES[k].mat), true);
    mk(lrPos, lrNor, lrCol, null, lmMat(roofMat), true);
  }
  if (lmPos.length) group.userData.landmarks = { pos: lmPos, nor: lmNor, col: lmCol, list: lmList, baseMed: Math.round(baseMed) };
  console.log(`landmarks: ${lmCount} buildings, ${lmPos.length / 9} triangles (line's ground ${Math.round(baseMed)} m)`);
  console.log(`LOD2 buildings: ${total} (${lifted} spanning the track, ${surrogates} left out for the IPR shelter standing there)`, counts);
  group.userData.shelterSurrogates = surrogates; // (tools/test_features_page.py)
  if (undersides) console.log(`bridge models: ${undersides} corners of undersides lifted to the clearance`);
  ground.wire.undersides = undersides;
}

const mid = (p, q) => [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2];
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
