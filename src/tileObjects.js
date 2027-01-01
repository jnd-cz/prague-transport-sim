// SPDX-License-Identifier: AGPL-3.0-or-later
// What stands on a tile, drawn with the tile (#31, #715 stage D step 5): the layers of the tile's objects file
// (data/tiles/TILE.objects.bin, tools/tile_file.py, #1149: one file a tile beside its ground, each layer a section of
// it read by the header's table), fetched once when the ground's window draws the tile and dropped when it drops it:
// the buildings and the trees (`buildings`, `trees`, tools/tile_objects.py), its tracks' rails (`tracks`,
// tools/tile_tracks.py: each point with its top of rail and lean) and its street detail and furniture (`features`,
// tools/tile_features.py: the feature layer's records with the ground under each). Their heights are the build's: a
// building's passage lift and sunk foundation are in its vertices, a tree's ground in its record, so nothing here
// asks the ground.
//
// The trees stand as the build decided (tools/tile_trees.py: the rules a line's world applies at load, src/trees.js,
// and each one's size from the surface model where it reads one).
//
// The bridge models (`k` 1) are drawn where the build cut them for the tiles (tools/tile_bridges.py, #1059: the trams'
// space of every track out of them, their tops under the ground; data/tiles.json layers.buildings.bridges).
//
// The pedestrian crossings' zebra paint is a tile's own bars (`zebras`, tools/tile_zebras.py, #1059: each bar's
// four corners on the tile's ground), one mesh a tile.
//
// A tunnel through rock is a tile's own triangles (`tunnels`, tools/tile_tunnels.py, #1059: the vault and the
// floor, dry and lit from both sides, and the portals' stone in the weather): under the hill the tiles' ground has
// nothing, it holds one level a place.
//
// The trees take the weather as a line's world gives it them (src/trees.js, src/weather.js crownColor, crownThinning:
// the autumn's colours by species, bare and thinner in winter), each by its place, so a tree looks the same whichever
// tiles are held (#1145).
//
// `layers` (the constructor's option): only these layers are fetched and drawn; a line's world that still builds the
// rest itself asks for the buildings and the trees (src/main.js `?objects=tiles`, #1145).
//
// `network` (the constructor's option, src/roadHeights.js): each held tile's `network` layer is handed to it as the
// tile is read and taken out as it is dropped (the city's lanes' heights, #1190).
//
// The trees' fallen leaves in autumn (src/trees.js buildLeafLitter: patches of a leaf texture round each crown, more
// under bigger trees, few on a carriageway, none on a track bed) are made on the page, for the tiles the ground draws
// in detail and only once the weather is 'leaves': each patch lies on the ground's own height there (`lookup`, the
// ground's), and as records they would be ten times the trees'.
//
// (The retaining walls are the ground's, tools/wall_lines.py, #765; the `walls` section holds Geoportál's lines, which the
// overhead line's anchors read.)
import * as THREE from 'three';
import { rng } from './random.js';
import { wallRuns } from './wallRuns.js';
import { CUT_CODE, aimCut } from './crownCut.js';
import { weatherize, wetFactor, crownColor, crownThinning, leafTexture } from './weather.js';
import { lod2Materials, CLASS_COLORS, FACADE_COLORS, ROOF_COLORS } from './buildings.js';
import { RAIL_HEAD, BED_BELOW } from './heights.js';
import { ChunkedGeometry, GROUND_SNOW, STREET_SNOW } from './worldMesh.js';
import { DTM_KIND, GROUND_WEATHER } from './groundDraw.js';
import { addRail, railStripMaterial } from './railStrip.js';
import { Features, VERSION as FEATURES_VERSION } from './features.js';
import { buildStreetDetail } from './streets.js';
import { buildFurniture, loadFurniturePack } from './furniture.js';
import { buildShelters, buildStopFurniture } from './platforms.js';
import { buildOverhead, DELTA_RISE, pieces, trackAt } from './tileOverhead.js';
import { GFX } from './gfx.js';
import { NearBatches } from './nearbatch.js';
import { landmarkHaze } from './landmarks.js';
import { cellKey } from './cityLandmarks.js';
import { readNetwork } from './tileNetwork.js';
import { failed } from './deployState.js';
import { patient, patience } from './patient.js';
import { within } from './later.js';

// One bounded wait per optional module. The browser keeps even a stalled import for this page.
let bridges, materials, lampModels, figuresModule;
const optional = (promise, file) => within(promise, file).catch((e) => { console.warn('without', file, e); return null; });

// The page's loader owns retries and their delay. Share one read across legacy
// tiles, but let a later tile ask again after a failed download or parse.
export function boardPlacement(load) {
  let reading;
  return () => reading ??= load.get('data/city.placement.json').then((r) => r.json()).catch((e) => {
    reading = null;
    throw e;
  });
}

// A browser keeps a failed or pending module at its URL. Wait at most once
// per page, including when both the furniture and the boards need it.
let stopsModule;
function stopModels() {
  return stopsModule ??= within(import('./stopModels.js'), 'stopModels.js')
    .catch((e) => { console.warn('without the stop models', e); return null; });
}

const MAGIC = 0x4c544754; // "TGTL", little-endian (tools/tile_file.py)
const ROAD = new Set(['road', 'parking']); // (the survey's classes a carriageway has: src/trees.js onRoad)
const REACH_KEEP = 250; // m past the reach a tile's objects are kept (src/groundFile.js WINDOW_KEEP)
const KEEP = typeof location !== 'undefined' && /[?&](keepgeo|bot)\b/.test(location.search); // (the checks' marks)
const LAYERS = ['buildings', 'trees', 'tracks', 'features', 'zebras', 'tunnels', 'decks', 'platforms']; // (the sections of a tile's objects file that _load reads)
// a tile's street lamps, for src/lampModels.js (#1089): those on poles, and of those the archive has on buildings the ones
// that hang on a wire over the street, or would with a wall drawn to hang from and keep their light (tools/lamp_wires.py)
export const lampsOf = (feats) => [...['light_on_pole', 'decorative_light_on_pole'].flatMap((k) => feats.of(k)), ...feats.of('light_on_building').filter((r) => r.wire || r.lamp === 'light')];
const PLATFORM_TOP = 0xa7a197, PLATFORM_KERB = 0x8e8a82; // (a strip's top and its kerb faces: src/platforms.js)
const CROWN = 2.6;        // m: a crown's radius at scale 1 (src/trees.js)
const ROOF_FLAT = new THREE.Color('#77736d');

// a tile file's header, its payload's offset and its end; the file is the buffer from `from` on, `bytes` long (a
// layer inside an objects file: readObjects)
export function readTile(buf, from = 0, bytes = buf.byteLength - from) {
  const v = new DataView(buf, from, bytes);
  if (v.getUint32(0, true) !== MAGIC) throw new Error('not a tile\'s file');
  if (v.getUint32(4, true) !== 1) throw new Error(`a tile's file of version ${v.getUint32(4, true)}, the page reads 1`);
  const n = v.getUint32(8, true);
  return { header: JSON.parse(new TextDecoder().decode(new Uint8Array(buf, from + 12, n))), at: from + 12 + n, end: from + bytes };
}

// A tile's objects file (tools/tile_file.py objects_file): its header, and per layer of `sections` [[layer, offset,
// bytes], ...] where its own file lies in the buffer (the offsets from the payload's start, multiples of 8, so a
// layer's arrays are read in place). A layer is parsed only when `layer(name)` asks for it: { header, at, end, buf },
// or null where the tile has none.
export function readObjects(buf) {
  const f = readTile(buf), where = new Map(f.header.sections.map(([name, at, n]) => [name, [f.at + at, n]]));
  return { header: f.header, layers: [...where.keys()], layer: (name) => (where.has(name) ? { ...readTile(buf, ...where.get(name)), buf } : null) };
}

// One mesh's corners as they are found, in arrays kept for the next tile (#1495; `uv`: with the texture's)
class Corners {
  constructor(uv) { this.n = 0; this.keys = uv ? ['pos', 'nor', 'col', 'uv'] : ['pos', 'nor', 'col']; for (const k of this.keys) this[k] = new Float32Array(3072 * (k === 'uv' ? 2 : 3)); }

  // the triangle at corner t of xyz (its numbers `q` m) with its normal and colour; its first corner's number
  tri(xyz, t, q, nx, ny, nz, r, g, b) {
    const i = this.n;
    if (3 * i + 9 > this.pos.length) for (const k of this.keys) { const was = this[k]; this[k] = new Float32Array(was.length * 2); this[k].set(was); }
    const P = this.pos, N = this.nor, C = this.col;
    for (let j = 3 * i, v = 3 * t; j < 3 * i + 9; j += 3, v += 3) {
      P[j] = xyz[v] * q; P[j + 1] = xyz[v + 2] * q; P[j + 2] = -(xyz[v + 1] * q);
      N[j] = nx; N[j + 1] = nz; N[j + 2] = -ny; C[j] = r; C[j + 1] = g; C[j + 2] = b;
    }
    this.n += 3;
    return i;
  }

  take() {
    const out = {};
    for (const k of this.keys) out[k] = this[k].slice(0, this.n * (k === 'uv' ? 2 : 3));
    return out;
  }
}
const parts = new Map(); // a mesh's name in buildingArrays -> its Corners
let wallFaces = new Int32Array(1024), wallNormals = new Float64Array(4096), wallLines = new Float64Array(3072); // (a building's walls: each face's first corner, its normal, its line)
const part = (k, uv) => { let c = parts.get(k); if (!c) parts.set(k, c = new Corners(uv)); return c; };

// A tile's buildings as arrays, about the tile's origin `o` (three.js axes: x east, y up, z south): per class the
// walls { pos, nor, col, uv }, and the roofs { pos, nor, col } (and the glass, the same). `classes`: the index's class names; `sizes`: each class's
// texture metres { w, h }. `cut`: the bridge models (`k` 1) are cut for the tiles by the build (tools/tile_bridges.py:
// the trams' space out of them, their tops under the ground), and are drawn as they are, in concrete with the roofs;
// without it they are left out, as the page cuts them along a route only (src/buildings.js). `lm`: the landmarks'
// corners by plan to all their buildings (src/cityLandmarks.js landmarkCorners): a building with corners in LANDMARK_SHARE
// of one landmark's cells is that landmark's, its walls and roofs apart in `lm` ({ walls, roof }) to take the
// landmarks' haze, the landmarks' indices in `found` (#1320).
export function buildingArrays(header, xyz, classes, sizes, cut = false, lm = null) {
  for (const c of parts.values()) c.n = 0;
  const q = header.q, roof = part('roof', false), markRoof = part('mark roof', false), used = new Map(); // (the walls met: name -> [a landmark's, class, Corners])
  const glass = part('glass', false), tint = new THREE.Color();
  const [ox, oy] = header.o, cell = (i) => cellKey(ox + xyz[i * 3] * q, oy + xyz[i * 3 + 1] * q), found = new Set();
  // (the landmark the building is, or -1)
  const landmarkOf = (v0, count) => {
    if (!lm || ![0, 1, 2].some((k) => k < count && lm.has(cell(v0 + k)))) return -1;
    const votes = new Map(), cells = new Set();
    let top = -Infinity;
    for (let i = v0; i < v0 + count; i++) {
      top = Math.max(top, xyz[i * 3 + 2]);
      cells.add(cell(i));
    }
    for (const c of cells) for (const l of lm.get(c) || []) votes.set(l, (votes.get(l) || 0) + 1);
    // A low annex can share most of its corners with a tower. The tiles sink the foot, but
    // both files keep the roof (allow for rounding the model and the tile separately).
    top = header.o[2] + top * q;
    let best = -1, n = 0;
    for (const [l, met] of votes) {
      const k = met / l.cells;
      if (Math.abs(l.top - top) > 2 * q) continue;
      if (k > n) { best = l.index; n = k; }
      else if (k === n) best = -1;
    }
    return n >= LANDMARK_SHARE ? best : -1;
  };
  let v = 0, drawn = 0, bridges = 0, landmarks = 0;
  for (let bi = 0; bi < header.b.length; bi++) {
    const count = header.b[bi], cls = classes[header.c[bi]], v0 = v;
    v += count;
    // (a part of a building: concrete, or in the colour the build gives it, its glass apart: tools/tile_canopies.py)
    const piece = header.k?.[bi], paint = header.paint?.[bi];
    if (piece && cut) {
      if (paint) tint.set(paint); else tint.setRGB(0.62, 0.61, 0.58);
      const { r, g, b } = tint, to = piece === 2 ? glass : roof;
      for (let t = v0; t < v0 + count; t += 3) {
        const ax = xyz[t * 3] * q, ay = xyz[t * 3 + 1] * q, az = xyz[t * 3 + 2] * q;
        const bx = xyz[t * 3 + 3] * q, by = xyz[t * 3 + 4] * q, bz = xyz[t * 3 + 5] * q;
        const ex = xyz[t * 3 + 6] * q, ey = xyz[t * 3 + 7] * q, ez = xyz[t * 3 + 8] * q;
        let nx = (by - ay) * (ez - az) - (bz - az) * (ey - ay), ny = (bz - az) * (ex - ax) - (bx - ax) * (ez - az), nz = (bx - ax) * (ey - ay) - (by - ay) * (ex - ax);
        const l = Math.hypot(nx, ny, nz);
        if (l < 1e-6) continue;
        nx /= l; ny /= l; nz /= l;
        const k = 0.75 + 0.25 * Math.abs(nz); // (src/buildings.js: a model's concrete, its level faces lighter)
        to.tri(xyz, t, q, nx, ny, nz, r * k, g * k, b * k);
      }
      bridges++;
      continue;
    }
    if (piece || !sizes[cls]) { bridges++; continue; }
    let zmin = Infinity, cx = 0, cy = 0;
    for (let i = v0; i < v0 + count; i++) { zmin = Math.min(zmin, xyz[i * 3 + 2]); cx += xyz[i * 3]; cy += xyz[i * 3 + 1]; }
    zmin *= q;
    // (the storeys count from the ground, not from the sunk foundation's foot: tools/tile_objects.py SINK)
    const foot = zmin + (header.lift?.[bi] ? 0 : 2.5);
    // (its colours by its place, the same at every load and whichever tiles are held)
    // (a building with an opening cut into it: by its whole model's place, `seed`, so that the cut changes no colour)
    const [sx, sy] = header.seed?.[bi] || [Math.round((header.o[0] + cx / count * q) * 10), Math.round((header.o[1] + cy / count * q) * 10)];
    const r = rng(sx * 73856093 ^ sy * 19349663);
    const pal = CLASS_COLORS[cls];
    const facade = pal ? new THREE.Color(pal[Math.floor(r() * pal.length)]) : FACADE_COLORS[Math.floor(r() * FACADE_COLORS.length)];
    const tile = ROOF_COLORS[Math.floor(r() * 3)];
    const li = landmarkOf(v0, count), own = li >= 0, RF = own ? markRoof : roof;
    if (own) { landmarks++; found.add(li); }
    const wk = `${own ? 'mark ' : ''}walls ${cls}`, S = sizes[cls];
    if (!used.has(wk)) used.set(wk, [own, cls, part(wk, true)]);
    const W = used.get(wk)[2];
    let n = 0;
    for (let t = v0; t < v0 + count; t += 3) {
      const ax = xyz[t * 3] * q, ay = xyz[t * 3 + 1] * q, az = xyz[t * 3 + 2] * q;
      const bx = xyz[t * 3 + 3] * q, by = xyz[t * 3 + 4] * q, bz = xyz[t * 3 + 5] * q;
      const ex = xyz[t * 3 + 6] * q, ey = xyz[t * 3 + 7] * q, ez = xyz[t * 3 + 8] * q;
      let nx = (by - ay) * (ez - az) - (bz - az) * (ey - ay), ny = (bz - az) * (ex - ax) - (bx - ax) * (ez - az), nz = (bx - ax) * (ey - ay) - (by - ay) * (ex - ax);
      const l = Math.hypot(nx, ny, nz);
      if (l < 1e-6) continue;
      nx /= l; ny /= l; nz /= l;
      if (Math.abs(nz) > 0.3) {
        const c = Math.abs(nz) > 0.97 ? ROOF_FLAT : tile;
        RF.tri(xyz, t, q, nx, ny, nz, c.r, c.g, c.b);
      } else {
        if (n === wallFaces.length) { const f = wallFaces, m = wallNormals; wallFaces = new Int32Array(2 * n); wallFaces.set(f); wallNormals = new Float64Array(8 * n); wallNormals.set(m); wallLines = new Float64Array(6 * n); }
        wallFaces[n] = t; wallNormals[4 * n] = nx; wallNormals[4 * n + 1] = ny; wallNormals[4 * n + 2] = nz; wallNormals[4 * n + 3] = l; n++;
      }
    }
    wallRuns(xyz, wallFaces, wallNormals, n, q, S.w, wallLines);
    for (let f = 0; f < n; f++) {
      const t = wallFaces[f], tx = wallLines[3 * f], ty = wallLines[3 * f + 1], c = wallLines[3 * f + 2];
      const u = 2 * W.tri(xyz, t, q, wallNormals[4 * f], wallNormals[4 * f + 1], wallNormals[4 * f + 2], facade.r, facade.g, facade.b), U = W.uv;
      for (let k = 0; k < 3; k++) { const v = 3 * (t + k); U[u + 2 * k] = (xyz[v] * q * tx + xyz[v + 1] * q * ty + c) / S.w; U[u + 2 * k + 1] = (xyz[v + 2] * q - foot - 0.4) / S.h; }
    }
    drawn++;
  }
  const walls = {}, mark = { walls: {}, roof: markRoof.take() };
  for (const [own, cls, c] of used.values()) (own ? mark.walls : walls)[cls] = c.take();
  return { walls, roof: roof.take(), glass: glass.take(), drawn, bridges, lm: mark, landmarks, found: [...found] };
}
// (all but a few: the two files' corners lie up to 5 cm apart, a metre cell's edge between them now and then. Of the
// landmark's cells, not of the building's corners: the build gives it more where its walls are set back, #984. In data
// 2026-12-28 the 405 landmarks' buildings meet 0.94 or more, the next building 0.5.)
const LANDMARK_SHARE = 0.75;

// (a tile's records carry the build's ground under them: nothing is asked)
const NO_GROUND = { surface: () => NaN, at: () => NaN };
const asFurniture = (g) => [...g.children].map((m) => { m.userData.part = 'furniture'; m.frustumCulled = m.userData.total !== undefined; return m; });

export class TileObjects {
  // `group`: where the meshes go; `index`: data/tiles.json; `tiles`: the ground's GroundTiles (its window decides)
  // `lookup`: the ground's (src/groundFile.js: kind, survey, hitZ), for the fallen leaves; without it there are none
  // `rails` false: the tracks' layer for the overhead line over them only, the rails being a line's own (#1145)
  // `near`: the world's NearBatches (src/nearbatch.js): the street detail and furniture drawn near the camera only, by
  // the line world's rule (without it every instance of a held tile is drawn: 22 tiles' of line 17 at Národní divadlo
  // were 290 draw calls and 0.6 M triangles more than the line's own, #1145)
  constructor(group, index, tiles, { layers = null, lookup = null, rails = true, near = null, network = null } = {}) {
    this.layers = layers && new Set(layers);
    this.network = network;
    this.onMade = null; // (key, ms, meshes): told of each tile's objects made (src/perf.js FrameParts.event, #1225)
    this.onWay = null; // (#1225 step 4) { key, fetch (asked to its file read), models (the furniture's first), make, total }
    this.rails = rails;
    this.near = near;
    this.lamps = null; // (the street lamps of the tiles held, src/lampModels.js: ?gfx=lamps, and once a ride is dark: standLamps, #1089, #1557)
    this.figures = false; // (the Christmas lights on their masts, by the day the ride's look follows: dress, #1640)
    this.bridgeEdges = new Map(); // F8/console: held profiles, runs without paving and the masts in use
    this.bridgeLamps = new Map();
    this.bridgeHeads = null;
    this.hasEdges = !!index.layers.decks?.edges;
    this.masts = new Map(); // key -> the tile's overhead masts by their place, for the lamps on them
    this.levels = null; // (?gfx=supports or stops on a page without `near`, the city's: their models' own two levels, eye())
    this.lookup = lookup;
    this.littered = new Set(); // (the tiles whose leaves are made)
    this.weather = 'dry';
    this.group = new THREE.Group();
    this.group.matrixAutoUpdate = false;
    // (its meshes carry their parts as the world's do and come and go with their tiles: review mode hides them or sees
    // through them as each comes, `added`, src/reviewView.js partsOf)
    this.group.userData.parts = true;
    group.add(this.group);
    this.tiles = tiles;
    this.graph = index.graph;
    this.networkIndex = index.layers.network;
    this.classes = index.layers.buildings?.classes || [];
    this.bridgesCut = index.layers.buildings?.bridges === 1; // (tools/tile_bridges.py: the models as the tiles draw them)
    this.at = new Map(index.tiles.filter((t) => t.objects && (LAYERS.some((l) => t[l] && this._wants(l)) || (network && t.network))).map((t) => [`${t.e},${t.n}`, t]));
    // (the placed objects, tools/tile_features.py: read where the page reads their version)
    this.hasFeatures = index.layers.features?.version === FEATURES_VERSION;
    this.half = index.layers.tracks?.half ?? 0.72;
    // (a point's values in the tracks' files, in their order: x, y, z, tilt, lift, and the wire's height where the
    // build has it, tools/tile_tracks.py)
    this.trackFields = index.layers.tracks?.fields || ['x', 'y', 'z', 'tilt', 'lift'];
    this.trackRoofs = !!index.layers.tracks?.roofs; // (the pieces' stretches under a structure: src/tileOverhead.js)
    // (the stops' signs and rule's shelters in the platforms layer, tools/tile_platforms.py FURNITURE: the games stand none)
    this.hasStopFurniture = index.layers.platforms?.furniture === 1 && this._wants('platforms');
    this.pid = { placements: new Map() }; // PID boards share the current ride's clock, timetable and installation facts (#1572)
    this.signs = new Map(); // a stop's id -> its sign's model, of the tiles held
    this.hasTracks = !!index.layers.tracks; // (the rails are the tiles': src/cityMain.js makes none for the whole city)
    // (rails: their strip's profile from src/railStrip.js; glossy when wet, roughness set by the weather: src/world.js railMat)
    this.railMat = railStripMaterial();
    this.held = new Map();  // key -> the tile's meshes
    this.feats = new Map(); // key -> the held tile's feature records (src/features.js), for the dev overlay (src/cityOverlay.js)
    this.roofs = new Map(); // key -> the lights under its shelters' roofs (src/stopModels.js roofLights), for the lamps' light on the street
    this.ropes = new Map(); // key -> the tile's span ropes and bracket arms as drawn (src/tileOverhead.js)
    this.wires = new Map(); // key -> the tile's track pieces by edge, with the wire's height (wireAt)
    this.busy = new Set();
    this.failed = new Map(); // key -> when to ask again (ms)
    this.fetched = { tiles: 0, files: 0, bytes: 0, buildings: 0, trees: 0, pieces: 0, features: 0, zebras: 0, tunnels: 0, decks: 0, platforms: 0, signs: 0, ruleShelters: 0, spans: 0, bent: 0, sunk: 0, ropeRise: DELTA_RISE, poles: 0, ms: 0 };
    // (a tunnel's vault and floor, and its portals' stone: src/structures.js buildRockTunnels' two)
    this.tunnelIn = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide });
    this.tunnelOut = weatherize(new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }), { wet: wetFactor('#8b8475', '#6b6559'), snow: GROUND_SNOW });
    // (the survey's decks: a bridge's carriageway, sidewalks and slab, tools/tile_decks.py; src/groundDraw.js buildDtm's.
    // By class in the ground's materials (src/groundDraw.js GROUND_WEATHER, DTM_KIND): a carriageway's slush, a walkway's
    // trodden snow, a track's strip `bed:<style>` the bed's, so a street goes on over its bridge as it lies on the ground;
    // before, every deck took the lawns' snow. The slab's sides and underside (`slab`) lie behind a bridge model's face
    // where both do; no top is pulled forward: the rails stand 3 cm over a deck and stay in front of it, #733)
    const deckMat = (o, back = 0) => weatherize(new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide,
      ...(back ? { polygonOffset: true, polygonOffsetFactor: back, polygonOffsetUnits: back } : {}) }), o);
    this.deckMats = { ...Object.fromEntries(['street', 'other', 'green', 'water', 'bed'].map((k) => [k, deckMat(GROUND_WEATHER[k])])),
      slab: deckMat({ wet: 0.8, snow: GROUND_SNOW }, 2) };
    // (the stops' platforms the survey does not draw: src/platforms.js platformMesh's, tools/tile_platforms.py)
    this.platformMat = weatherize(new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }), { wet: 0.8, snow: GROUND_SNOW });
    // (the zebras' paint: src/streets.js buildZebras' own)
    this.paint = weatherize(new THREE.MeshLambertMaterial({ color: 0xe9e9e4, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }),
      { wet: wetFactor('#e9e9e4', '#c9cbcc'), snow: STREET_SNOW, slush: true });
    const M = lod2Materials();
    this.mats = M;
    // (the glass round a metro staircase: seen through, from both sides, tools/tile_canopies.py)
    this.glassMat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, transparent: true, opacity: 0.3, depthWrite: false });
    this.lmMats = new Map(); // a material -> its copy in the landmarks' haze
    this.landmarkCorners = null; // the landmarks' corners by plan (src/cityLandmarks.js), set by the page that has them
    this.lmDrawn = new Map(); // key -> the landmarks (their indices) whose buildings the tile draws
    this.sizes = Object.fromEntries(Object.entries(M.classes).map(([k, c]) => [k, { w: c.w, h: c.h }]));
    this.leaf = weatherize(new THREE.MeshLambertMaterial({ color: 0xffffff, flatShading: true }), { snow: 0.15 });
    // (the crowns' in the outside view: open round our tram, src/crownCut.js, #1665)
    this.leafCut = weatherize(new THREE.MeshLambertMaterial({ color: 0xffffff, flatShading: true }), { snow: 0.15, more: CUT_CODE });
    this.cut = false;
    this.bark = new THREE.MeshLambertMaterial({ color: 0x5b4632 });
    this.crownGeo = new THREE.IcosahedronGeometry(CROWN, 0);
    this.trunkGeo = new THREE.CylinderGeometry(0.18, 0.25, 3, 5);
    this.bushGeo = new THREE.IcosahedronGeometry(1, 0);
    // (plants in a container: a concrete planter with a small shrub, src/trees.js)
    this.potGeo = new THREE.BoxGeometry(1, 0.6, 1);
    this.shrubGeo = new THREE.IcosahedronGeometry(0.55, 0);
    this.potMat = weatherize(new THREE.MeshLambertMaterial({ color: 0x9a968c }), { snow: GROUND_SNOW });
    this.litterGeo = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
    this.litterMat = null; // (its texture is drawn the first autumn)
  }

  // The face and its instanced housing use different programs. Both levels of
  // the housing share stopMaterial. Sample both programs even on an empty tile.
  pidSample() {
    return this.pid.sample ??= Promise.all([
      within(import('./matrixSurface.js'), 'matrixSurface.js'), stopModels(),
    ]).then(([{ matrixMaterial }, stops]) => {
      if (!stops) return null;
      return new THREE.Group().add(
        new THREE.Mesh(new THREE.PlaneGeometry(1, 0.5), matrixMaterial({ family: 'pid', width: 2, height: 1 })),
        new THREE.InstancedMesh(stops.stopPart('board'), stops.stopMaterial(), 1));
    }).catch((e) => { console.warn('without the PID sample', e); return null; });
  }

  // a mesh of each material the tiles share, for the programs' compile ahead (src/compileAhead.js): the first tile with a
  // plant in a pot, a deck or a tunnel may come in as the tram drives (#908)
  async samples() {
    const lamps = this.hasEdges ? await (materials ??= optional(import('./lampMaterials.js'), 'lampMaterials.js')) : null;
    const samples = lamps?.bridgeSamples(this.potGeo, this.deckMats.other) ?? [];
    const crown = new THREE.InstancedMesh(this.crownGeo, this.leaf, 1);
    crown.setColorAt(0, new THREE.Color());
    const cut = crown.clone();
    cut.material = this.leafCut;
    return [...samples, crown, cut, new THREE.InstancedMesh(this.trunkGeo, this.bark, 1), new THREE.InstancedMesh(this.potGeo, this.potMat, 1),
      ...[this.tunnelIn, this.tunnelOut, ...Object.values(this.deckMats), this.platformMat, this.paint].map((m) => new THREE.Mesh(this.potGeo, m))];
  }

  // a tile's fallen leaves, once its ground is drawn in detail and the weather is 'leaves': round each tree of its
  // crown mesh, as src/trees.js lays them (6 + 8 k patches within 1.3 crown radii, k the tree's size; 3 of 4 on a
  // carriageway left out; none on a track's bed or off the ground held), each by its tree's place
  _litter(key) {
    const ms = this.held.get(key), crown = ms?.find((m) => m.userData.trees), lk = this.lookup;
    this.littered.add(key);
    if (!crown) return;
    const list = [];
    for (const [x, y, , , , R] of crown.userData.wx.dims) {
      const k = R / (CROWN * 1.1), r = rng((Math.round(x * 10) * 83492791) ^ (Math.round(y * 10) * 2971215073)), reach = CROWN * 1.3 * k;
      for (let j = Math.round(6 + k * 8); j > 0; j--) {
        const a = r() * Math.PI * 2, d = Math.sqrt(r()) * reach, px = x + Math.cos(a) * d, py = y + Math.sin(a) * d;
        const size = 2 + r() * 2.2, rot = r() * Math.PI * 2, light = 0.85 + r() * 0.3, keep = r();
        const kind = lk.kind(px, py), z = lk.hitZ;
        if (kind === null || kind === 'bed') continue;
        if (kind === 'survey' && keep < 0.75 && ROAD.has(lk.survey(px, py)?.c)) continue;
        list.push([px, py, z, size, rot, light]);
      }
    }
    if (!list.length) return;
    this.litterMat ??= new THREE.MeshLambertMaterial({ map: leafTexture(), alphaTest: 0.5, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    const mesh = new THREE.InstancedMesh(this.litterGeo, this.litterMat, list.length);
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0), col = new THREE.Color();
    list.forEach(([x, y, z, size, rot, light], i) => {
      p.set(x, z + 0.03, -y); q.setFromAxisAngle(up, rot); s.set(size, 1, size); m.compose(p, q, s);
      mesh.setMatrixAt(i, m);
      mesh.setColorAt(i, col.setScalar(light));
    });
    mesh.computeBoundingSphere();
    Object.assign(mesh.userData, { part: 'trees', litter: true });
    mesh.visible = this.weather === 'leaves';
    this.group.add(mesh);
    this.group.userData.added?.([mesh]);
    ms.push(mesh);
    this.fetched.litter = (this.fetched.litter || 0) + list.length;
  }

  _wants(layer) { return !this.layers || this.layers.has(layer); }

  // the weather for the trees held and the ones to come (src/weather.js: SKY's keys)
  setWeather(w) {
    this.weather = w;
    for (const ms of this.held.values()) for (const m of ms) { if (m.userData.wx) this._treeWeather(m); if (m.userData.litter) m.visible = w === 'leaves'; }
  }

  _treeWeather(mesh) {
    const { ids, greens, place } = mesh.userData.wx, col = new THREE.Color();
    for (let i = 0; i < ids.length; i++) {
      mesh.setColorAt(i, crownColor(ids[i], this.weather, greens[i], col));
      if (place) place(i, crownThinning(ids[i], this.weather));
    }
    mesh.instanceColor.needsUpdate = true;
    mesh.instanceMatrix.needsUpdate = true;
  }

  // each frame: the tiles the ground draws get their objects, the ones it dropped lose them. With `at` ([x, y]) and
  // `reach` (m) also every tile within `reach` of `at`, as far as the fog lets one see: a line's world stood whole to
  // the fog's end, and what stands on a tile needs no ground of it (its heights are the build's). Such a tile is
  // dropped REACH_KEEP m past the reach, so that one at its edge does not come and go.
  tick(now = performance.now(), at = null, reach = 0) {
    const drawn = this.tiles.drawn, has = (k) => this.at.has(k);
    this.want = at && reach ? this.tiles.near([at], reach, has) : null;
    const keep = at && reach ? this.tiles.near([at], reach + REACH_KEEP, has) : null;
    const wanted = (key) => drawn.has(key) || !!keep?.has(key);
    for (const key of [...drawn.keys(), ...(this.want || [])]) {
      if (this.held.has(key) || this.busy.has(key) || !this.at.has(key) || (this.failed.get(key) || 0) > now) continue;
      this.busy.add(key);
      const pending = []; // dispose already registered boards and near batches if a later layer fails
      this._load(key, pending).then((ms) => { if (wanted(key) || this.tiles.drawn.has(key) || this.want?.has(key)) this.held.set(key, this._leaves(ms)); else { this._drop(ms); this._forget(key); } })
        .catch((e) => { this._drop(pending); this._forget(key); this.failed.set(key, performance.now() + 30000); console.warn(`tile ${key}: its objects not read`, e); failed('tile'); })
        .finally(() => this.busy.delete(key));
    }
    for (const [key, ms] of this.held) if (!wanted(key)) { this._drop(ms); this.held.delete(key); this.littered.delete(key); this._forget(key); }
    // (the fallen leaves: a tile a tick, where the ground is drawn in detail, so that its lookup answers)
    if (this.lookup && this.weather === 'leaves') {
      for (const key of drawn.keys()) if (this.held.has(key) && !this.littered.has(key)) { this._litter(key); break; }
    }
  }

  // each frame, once the camera and our tram are posed: `model` our set in the outside view, null in every other. The
  // crowns between the camera and it are open then (src/crownCut.js, #1665)
  sight(camera, model) {
    if (model) aimCut(camera, model);
    if (this.cut === !!model) return;
    this.cut = !!model;
    for (const ms of this.held.values()) this._leaves(ms);
  }

  // a tile's crowns in the view's material (a tile may be made in one view and held in another)
  _leaves(ms) {
    for (const m of ms) if (m.userData.trees) m.material = this.cut ? this.leafCut : this.leaf;
    return ms;
  }

  // before a draw, from the pages that have no near batches: the supports near `camera` at the near level (`px` the
  // picture's height, `fog` its end, m), the others at the far one (#1234)
  eye(camera, px, fog, renderer) {
    this.levels?.update(camera, px, fog);
    this.lamps?.update(camera, fog, renderer);
    // At dusk the ordinary lamp batches take over the same heads and add
    // the light they cast. Never show both versions of a fitting.
    if (this.bridgeHeads) {
      const day = this.bridgeHeads, night = this.lamps;
      // Standing can create just one new batch per frame. Only hand over
      // the parts already present, and restore each batch at dawn.
      day.group.visible = !night?.level && (!night?.standing || night.dirty);
      if (day.group.visible) {
        day.update(camera, fog);
        if (night?.standing || this.handingOver) {
          for (const [k, mesh] of day.meshes) mesh.visible = mesh.count > 0 && !night?.meshes.get(k)?.visible;
          this.handingOver = night?.standing;
        }
      }
    }
  }

  // every tile the ground draws with its objects held: the checks' page (?keepgeo, ?bot), whose ground keeps every
  // tile of the line, waits for this before it is ready, as it waits for its ground (a check that started at once read
  // the decks of the tiles round the start only: the crossing check 0 rail samples on line 23, #1145)
  async whole() {
    for (;;) {
      this.tick();
      if (this.settled) return;
      await new Promise((ok) => setTimeout(ok, 50));
    }
  }

  // the contact wire's height over the rail at `m` m along graph edge `edge`, as the held tiles' tracks carry it (the
  // build's, lower under a structure: tools/edge_wire.py, #1059, #71), or null where no held tile has that track
  wireAt(edge, m) {
    for (const byEdge of this.wires.values()) {
      const t = byEdge.has(edge) ? trackAt(byEdge, edge, m) : null;
      if (t) return t.wire;
    }
    return null;
  }

  // the height of the span's rope or the arm nearest (x, y), as drawn, within `reach` m; null where none is, undefined
  // where the tile there is not held (what hangs there asks again: src/cityTrackSigns.js, src/cityLamps.js)
  ropeOver(x, y, reach = 2.5) {
    let best = reach, z = this.ropes.has(this.tiles.keyAt(x, y)) ? null : undefined;
    for (const ropes of this.ropes.values()) for (const { P } of ropes) for (let i = 1; i < P.length; i++) {
      const a = P[i - 1], b = P[i], dx = b.x - a.x, dz = b.z - a.z;
      const t = Math.max(0, Math.min(1, ((x - a.x) * dx + (-y - a.z) * dz) / (dx * dx + dz * dz || 1)));
      const d = Math.hypot(a.x + t * dx - x, a.z + t * dz + y);
      if (d < best) { best = d; z = a.y + t * (b.y - a.y); }
    }
    return z;
  }

  // the landmarks whose buildings the held tiles draw (their indices in the landmarks' file, src/cityLandmarks.js)
  landmarksDrawn() {
    const out = [];
    for (const key of this.held.keys()) for (const i of this.lmDrawn.get(key) || []) out.push(i);
    return out.sort((a, b) => a - b);
  }

  // the landmarks that came after tiles were made (#1590): `corners` for the tiles to come, and which of their buildings the
  // held ones draw, so that no copy stands in one of them
  async landmarksCame(corners) {
    this.landmarkCorners = corners;
    for (const key of [...this.held.keys()]) {
      const b = (await this._file(this.at.get(key))).layer('buildings');
      if (b && this.held.has(key)) this.lmDrawn.set(key, buildingArrays(b.header, new Int16Array(b.buf, b.at, (b.end - b.at) >> 1), this.classes, this.sizes, this.bridgesCut, corners).found);
    }
  }

  // nothing asked for is still on its way (the page's tests wait for it)
  get settled() { return !this.busy.size && [...this.tiles.drawn.keys(), ...(this.want || [])].every((k) => !this.at.has(k) || this.held.has(k) || this.failed.has(k)); }

  _drop(ms) { for (const m of ms) { this.group.remove(m); this.near?.remove(m); this.levels?.remove(m); if (m.userData.own) m.geometry.dispose(); m.dispose?.(); } }

  // what is kept by a tile's key beside its meshes, gone with it
  _forget(key) {
    this.lamps?.set(key, null);
    this.bridgeHeads?.set(key, null);
    this.lamps?.cast(key, null);
    for (const kept of [this.feats, this.roofs, this.ropes, this.wires, this.lmDrawn, this.masts, this.bridgeEdges, this.bridgeLamps]) kept.delete(key);
    this.network?.set(key, null);
  }

  // The street lamps of the tiles held and to come, fetched once: by ?gfx=lamps with the first tile, else when a ride
  // comes into the dark (src/daylight.js), and then drawn after dark only. In the season with the Christmas lights on their masts
  async standLamps() {
    // lampModels also depends on lampMaterials, including at the first dusk.
    const L = await (lampModels ??= optional(import('./lampModels.js'), 'lampModels.js'));
    if (!L) return null;
    if (this.figures) await (figuresModule ??= optional(import('./xmasModels.js'), 'xmasModels.js'));
    if (this.lamps) return this.lamps;
    this.lamps = new L.LampField(this.group, { days: GFX.lamps, bridgeDays: false });
    for (const key of this.feats.keys()) this._lampsOf(key);
    for (const [key, lights] of this.roofs) this.lamps.cast(key, lights);
    return this.lamps;
  }

  // whether the ride's day is one of the Christmas season (src/season.js christmasSeason), by day and after dark alike: the
  // lamps that stand from a ride of another season take the figures or lose them
  async dress(figures) {
    if (figures === this.figures) return;
    this.figures = figures;
    if (!this.lamps) return;
    if (figures) await (figuresModule ??= optional(import('./xmasModels.js'), 'xmasModels.js'));
    for (const key of this.feats.keys()) this._lampsOf(key);
  }

  _lampsOf(key) { const f = this.feats.get(key); if (f) this.lamps.set(key, this.bridgeLamps.get(key) ?? lampsOf(f), this.masts.get(key), this.figures); }

  // a tile's objects file, fetched once for every layer of it
  async _file(t) {
    const r = await patient(`data/tiles/${t.name}.objects.bin?d=${t.objects.digest}`);
    if (!r.ok) throw new Error(`${t.name}.objects.bin: HTTP ${r.status}`);
    const buf = r.bytes.buffer, f = readObjects(buf);
    if (this.graph && f.header.graph !== this.graph) throw new Error(`${t.name}.objects.bin is of graph ${f.header.graph}, the index of ${this.graph}`);
    this.fetched.files++;
    this.fetched.bytes += buf.byteLength;
    return f;
  }

  async _load(key, out = []) {
    const t = this.at.get(key), ask = performance.now();
    const file = await this._file(t), read = performance.now();
    if (this.network && file.layers.includes('network')) this.network.set(key, readNetwork(file.layer('network'), t, this.networkIndex));
    const [buildings, tr, rails, ft, zb, tn, dk, pf] = LAYERS.map((layer) => (this._wants(layer) && (layer !== 'features' || this.hasFeatures) ? file.layer(layer) : null));
    // (the furniture's models come with the first tile that has any)
    // (?gfx=stops: the stops' furniture as Prague has it, fetched with the first tile that has any, #889)
    const stops = GFX.stops && (ft || pf) ? await stopModels() : null;
    const sites = pf?.header.boards ?? pf?.header.signs?.filter((g) => this.pid.sites?.[g.id]);
    const placed = ft ? await this._features(ft.header, !stops, key) : [];
    const feats = ft ? new Features(ft.header) : null;
    const models = GFX.supports && rails ? await import('./supportModels.js') : null;
    const edges = dk?.header.edges;
    const bridge = edges?.length ? await (bridges ??= optional(import('./bridgeModels.js'), 'bridgeModels.js')) : null;
    const street = GFX.lamps && feats ? await this.standLamps() : null;
    if (bridge && !street) this.bridgeHeads ??= bridge.daylightHeads(this.group);
    if (feats) this.feats.set(key, feats);
    const lamps = feats && (street || bridge) ? lampsOf(feats) : null;
    const t0 = performance.now();
    out.push(...placed);
    if (rails && this.rails) out.push(...this._tracks(rails));
    // (the overhead line over the tile's tracks, with the supports of its feature records: src/tileOverhead.js)
    if (rails) {
      const supports = feats ? [...feats.of('catenary_pole'), ...feats.of('wall_rosette'), ...feats.of('catenary_node')] : [], webs = feats ? feats.of('catenary_rope') : [];
      const A = new Float32Array(rails.buf, rails.at, (rails.end - rails.at) >> 2);
      const P = pieces(rails.header, A, this.trackFields, this.trackRoofs), byEdge = new Map();
      for (const pc of P) { if (!byEdge.has(pc.edge)) byEdge.set(pc.edge, []); byEdge.get(pc.edge).push(pc); }
      this.wires.set(key, byEdge);
      // (?gfx=supports: the masts and arms as Prague has them, fetched with the first tile that has any, #1234)
      const painted = lamps && bridge ? bridge.paintRecords(lamps, GFX.lamps) : lamps;
      const oh = buildOverhead(P, supports, models, this.near ?? (models && (this.levels ??= new NearBatches())), painted && (this.bridgeHeads ?? this.lamps).paints(painted), webs, !!bridge, bridge?.replacesShaft(painted));
      out.push(...oh.meshes);
      this.masts.set(key, oh.masts);
      this.ropes.set(key, oh.ropes);
      this.fetched.spans += oh.spans;
      this.fetched.bent += oh.bent;
      this.fetched.poles += oh.poles;
      this.fetched.sunk += oh.sunk;
    }
    let detail;
    if (bridge) {
      detail = bridge.bridgeModels(edges, dk, t.box, this.deckMats.other, this.near ?? (this.levels ??= new NearBatches()), lamps || [], this.masts.get(key) ?? new Map());
      this.bridgeEdges.set(key, detail.review);
      this.bridgeLamps.set(key, detail.lamps);
      this.bridgeHeads?.set(key, detail.lamps.filter((r) => r.day), this.masts.get(key));
      out.push(...detail.meshes);
    }
    if (this.lamps) this._lampsOf(key);
    if (zb) out.push(...this._zebras(zb));
    if (tn) out.push(...this._tunnels(tn));
    if (dk) out.push(...this._decks(dk, detail?.surface));
    if (pf) out.push(...this._platforms(pf, !stops));
    if (stops) {
      const things = stops.stopThings(feats, pf?.header, this.signs, this.near ?? (this.levels ??= new NearBatches()));
      out.push(...things.drawn);
      this.roofs.set(key, things.lights);
      this.lamps?.cast(key, things.lights);
    }
    // The boards need both sample modules. Don't wait again on a silent dependency.
    if (sites?.length && await this.pidSample()) {
      try {
        const boards = await (this.pid.boards ??= within(import('./pidBoards.js'), 'pidBoards.js'));
        out.push(...await boards.boardThings(sites, this.pid, this.near ?? (this.levels ??= new NearBatches()), this.lookup, dk));
      } catch (e) { console.warn(`tile ${key}: without its PID boards`, e); }
    }
    if (buildings) { const bm = this._buildings(buildings); out.push(...bm); this.lmDrawn.set(key, bm.landmarks); }
    if (tr) out.push(...this._trees(tr.header.trees));
    for (const m of out) this.group.add(m);
    this.group.userData.added?.(out);
    this.fetched.tiles++;
    this.fetched.ms += performance.now() - t0;
    const end = performance.now();
    this.onMade?.(key, end - t0, out.length); // (the frame log's events, #1225: made between two frames)
    this.onWay?.({ key, fetch: read - ask, models: t0 - read, make: end - t0, total: end - ask });
    return out;
  }

  // a tile's street detail (covers, inlets, hydrants: src/streets.js) and furniture (benches, bins, stands, bollards,
  // railings: src/furniture.js), each record on the build's ground under it (`gz`); the kinds no model draws yet are
  // in the file and not drawn
  async _features(header, furniture = true, key = null) {
    const data = { features: new Features(header) }, ground = NO_GROUND;
    const out = [];
    // (and the stops' shelters: src/platforms.js buildShelters, the line world's models)
    // (by the near rule where the world has one: its sets keep each mesh's sphere to the instances drawn)
    // (a lost furniture pack leaves the tile its other things; the furniture comes when the pack does: _furnish)
    const stands = furniture ? await buildFurniture(data, ground, this.near).catch((e) => { console.warn(`tile ${key}: without its street furniture`, e); this._furnish(key, header); return null; }) : null;
    for (const g of [buildStreetDetail(data, ground, this.near), ...(stands ? [stands] : []), ...(furniture ? [buildShelters(data, ground)] : [])]) out.push(...asFurniture(g));
    this.fetched.features += header.groups.reduce((n, g) => n + g.id.length, 0);
    return out;
  }

  // the tiles made without the street furniture (#1590): the pack asked for until it comes, then theirs put in, those held still
  _furnish(key, header) {
    const first = !this.bare;
    (this.bare ??= new Map()).set(key, header);
    if (!first) return;
    void (async () => {
      for (let pause = patience.again[0]; ; pause = Math.min(patience.again[1], 2 * pause)) {
        await new Promise((r) => setTimeout(r, pause * 1000));
        if (await loadFurniturePack().catch(() => null)) break;
      }
      const bare = this.bare;
      this.bare = null;
      for (const [k, h] of bare) {
        const ms = this.held.get(k);
        if (!ms) continue; // (gone, or on its way anew)
        const more = asFurniture(await buildFurniture({ features: new Features(h) }, NO_GROUND, this.near));
        if (this.held.get(k) !== ms) { this._drop(more); continue; }
        for (const m of more) this.group.add(m);
        ms.push(...more);
        this.group.userData.added?.(more);
      }
    })();
  }

  // a tile's tunnels: runs of triangles [vertices, r, g, b, inside] (tools/tile_tunnels.py), the inside's in one mesh
  // and the portals' in another. The colours are sRGB, as the page's every other (read as linear before: paler, #733)
  _tunnels({ header, at, end, buf }, part = 'tunnels') {
    const A = new Float32Array(buf, at, (end - at) >> 2), [ox, oy, oz] = header.o, out = [];
    for (const inside of [1, 0]) {
      const pos = [], col = [];
      let v = 0;
      for (const [n, r, g, b, where] of header.runs) {
        if (where === inside) {
          const c = new THREE.Color().setRGB(r / 255, g / 255, b / 255, THREE.SRGBColorSpace);
          for (let i = v; i < v + n; i++) { pos.push(A[i * 3], A[i * 3 + 2], -A[i * 3 + 1]); col.push(c.r, c.g, c.b); }
        }
        v += n;
      }
      if (!pos.length) continue;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
      geo.computeVertexNormals();
      geo.computeBoundingSphere();
      const m = new THREE.Mesh(geo, inside ? this.tunnelIn : this.tunnelOut);
      m.position.set(ox, oz, -oy);
      m.updateMatrix();
      m.matrixAutoUpdate = false;
      Object.assign(m.userData, { part, own: true });
      out.push(m);
    }
    this.fetched[part] += 1;
    return out;
  }

  // a tile's decks (tools/tile_decks.py): runs of triangles [vertices, r, g, b, 0] by class (header.classes), a mesh a
  // material (deckMats), the colours sRGB
  _decks({ header, at, end, buf }, surface = null) {
    const A = new Float32Array(buf, at, (end - at) >> 2), [ox, oy, oz] = header.o, by = {}, c = new THREE.Color(), out = [];
    let v = 0;
    header.runs.forEach(([n, r, g, b], k) => {
      const cls = header.classes?.[k] ?? '';
      const kind = cls === 'slab' ? 'slab' : cls.startsWith('bed:') ? 'bed' : DTM_KIND[cls] || 'other';
      const o = (by[kind] ??= { pos: [], col: [], ranges: [] }), f = o.pos.length / 9;
      c.setRGB(r / 255, g / 255, b / 255, THREE.SRGBColorSpace);
      const path = surface && (cls === 'sidewalk' || cls === 'paved' || cls === 'deck');
      for (let i = v; i < v + n; i++) {
        if (path && i % 3 === 0) {
          const j = i * 3, at = (i) => (A[i] + A[i + 3] + A[i + 6]) / 3;
          const [red, green, blue] = surface(ox + at(j), oy + at(j + 1), oz + at(j + 2), cls) ?? [r, g, b];
          c.setRGB(red / 255, green / 255, blue / 255, THREE.SRGBColorSpace);
        }
        o.pos.push(A[i * 3], A[i * 3 + 2], -A[i * 3 + 1]); o.col.push(c.r, c.g, c.b);
      }
      o.ranges.push([f, f + n / 3, cls, 1, null]);
      v += n;
    });
    for (const [kind, o] of Object.entries(by)) {
      if (!o.pos.length) continue;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(o.pos, 3));
      geo.setAttribute('color', new THREE.Float32BufferAttribute(o.col, 3));
      geo.computeVertexNormals();
      geo.computeBoundingSphere();
      const m = new THREE.Mesh(geo, this.deckMats[kind]);
      m.position.set(ox, oz, -oy);
      m.updateMatrix();
      m.matrixAutoUpdate = false;
      // (a deck is a surveyed surface to the checks, as a line's own was, src/groundDraw.js buildDtm: tools/lint.js
      // reads what carries the rails; with ?keepgeo each run's class, the level 1, for tools/bench/crossingSlab.js)
      Object.assign(m.userData, { part: 'decks', own: true, surface: 'dtm', deckKind: kind });
      if (KEEP) m.userData.surfaceRanges = o.ranges;
      out.push(m);
    }
    this.fetched.decks += 1;
    return out;
  }

  // a tile's zebra bars: four corners a bar (x, y, z from the tile's origin, tools/tile_zebras.py), two triangles each
  _zebras({ header, at, end, buf }) {
    const A = new Float32Array(buf, at, (end - at) >> 2), n = header.bars, [ox, oy, oz] = header.o;
    if (!n) return [];
    const pos = new Float32Array(n * 12), idx = new Uint32Array(n * 6);
    for (let i = 0; i < n * 4; i++) { pos[i * 3] = A[i * 3]; pos[i * 3 + 1] = A[i * 3 + 2]; pos[i * 3 + 2] = -A[i * 3 + 1]; }
    // (the corners run round the bar: its face up)
    for (let i = 0; i < n; i++) idx.set([i * 4, i * 4 + 2, i * 4 + 1, i * 4, i * 4 + 3, i * 4 + 2], i * 6);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    g.computeVertexNormals();
    g.computeBoundingSphere();
    const m = new THREE.Mesh(g, this.paint);
    m.position.set(ox, oz, -oy);
    m.updateMatrix();
    m.matrixAutoUpdate = false;
    Object.assign(m.userData, { part: 'zebras', own: true });
    this.fetched.zebras += n;
    return [m];
  }

  // a tile's platform strips (tools/tile_platforms.py, #1058): triangles' corners x, y, z from the tile's origin, the
  // tops' first (`runs`), then the kerbs' faces; a platform to the checks (tools/lint.js), as a line's own strip was.
  // And its stops' signs and rule's shelters (src/platforms.js buildStopFurniture; this.signs: a stop's id -> its sign
  // while its tile is held).
  _platforms({ header, at, end, buf }, furniture = true) {
    const things = furniture ? buildStopFurniture(header) : [];
    for (const m of things) {
      m.userData.part = 'platforms';
      if (m.userData.sign) { this.signs.set(m.userData.stop, m); const free = m.dispose; m.dispose = () => { if (this.signs.get(m.userData.stop) === m) this.signs.delete(m.userData.stop); free(); }; }
    }
    this.fetched.signs += header.signs?.length ?? 0;
    this.fetched.ruleShelters += header.shelters?.length ?? 0;
    const A = new Float32Array(buf, at, (end - at) >> 2), [nt, nk] = header.runs, n = nt + nk, [ox, oy, oz] = header.o;
    if (!n) return things;
    const pos = new Float32Array(n * 3), col = new Float32Array(n * 3), top = new THREE.Color(PLATFORM_TOP), kerb = new THREE.Color(PLATFORM_KERB);
    for (let i = 0; i < n; i++) {
      pos[i * 3] = A[i * 3]; pos[i * 3 + 1] = A[i * 3 + 2]; pos[i * 3 + 2] = -A[i * 3 + 1];
      const c = i < nt ? top : kerb;
      col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.computeVertexNormals();
    g.computeBoundingSphere();
    const m = new THREE.Mesh(g, this.platformMat);
    m.position.set(ox, oz, -oy);
    m.updateMatrix();
    m.matrixAutoUpdate = false;
    Object.assign(m.userData, { part: 'platforms', own: true, surface: 'platform' });
    this.fetched.platforms += header.strips;
    return [m, ...things];
  }

  // a tile's rails: two `half` m either side of each piece's line on its top of rail, leaning by its tilt: a grooved
  // rail's strip where the rails lie in their bed, a plain head with its sides where they stand over it (src/railStrip.js)
  _tracks({ header, at, end, buf }) {
    const A = new Float32Array(buf, at, (end - at) >> 2), [ox, oy, oz] = header.o, H = this.half;
    const cg = new ChunkedGeometry(this.railMat, { uv: true }), tmp = new THREE.Group();
    let v = 0;
    for (const [, n] of header.pieces) {
      const line = [], z = [], tilt = [], lift = [];
      for (let i = 0; i < n; i++, v += this.trackFields.length) { line.push([ox + A[v], oy + A[v + 1]]); z.push(oz + A[v + 2]); tilt.push(A[v + 3]); lift.push(A[v + 4]); }
      for (const side of [1, -1]) {
        addRail(cg, line, side, H, z.map((q, i) => q + side * tilt[i] + RAIL_HEAD), lift,
          (i, face) => z[i] - lift[i] - BED_BELOW + tilt[i] * (side + face / H));
      }
    }
    cg.build(tmp, 'rail');
    const out = [...tmp.children];
    for (const m of out) Object.assign(m.userData, { part: 'rail', own: true });
    this.fetched.pieces += header.pieces.length;
    return out;
  }

  _buildings({ header, at, end, buf }) {
    const xyz = new Int16Array(buf, at, (end - at) >> 1), [ox, oy, oz] = header.o;
    const A = buildingArrays(header, xyz, this.classes, this.sizes, this.bridgesCut, this.landmarkCorners), out = [];
    const mk = (a, mat) => {
      if (!a.pos.length) return;
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(a.pos, 3));
      g.setAttribute('normal', new THREE.BufferAttribute(a.nor, 3));
      g.setAttribute('color', new THREE.BufferAttribute(a.col, 3));
      if (a.uv) g.setAttribute('uv', new THREE.BufferAttribute(a.uv, 2));
      g.computeBoundingSphere();
      const m = new THREE.Mesh(g, mat);
      m.position.set(ox, oz, -oy);
      m.updateMatrix();
      m.matrixAutoUpdate = false;
      Object.assign(m.userData, { building: true, part: 'buildings', own: true });
      out.push(m);
    };
    for (const [cls, a] of Object.entries(A.walls)) mk(a, this.mats.classes[cls].mat);
    mk(A.roof, this.mats.roof);
    mk(A.glass, this.glassMat);
    // a landmark's building in the landmarks' haze (src/landmarks.js), as its copy farther off (src/cityLandmarks.js)
    const hazed = (m) => { if (!this.lmMats.has(m)) this.lmMats.set(m, landmarkHaze(weatherize(m.clone(), m.userData.weather))); return this.lmMats.get(m); };
    for (const [cls, a] of Object.entries(A.lm.walls)) mk(a, hazed(this.mats.classes[cls].mat));
    mk(A.lm.roof, hazed(this.mats.roof));
    this.fetched.landmarks = (this.fetched.landmarks || 0) + A.landmarks;
    out.landmarks = A.found;
    this.fetched.buildings += A.drawn;
    if (this.bridgesCut) this.fetched.bridges = (this.fetched.bridges || 0) + A.bridges;
    return out;
  }

  // the register's kinds (tools/geoportal.py): 0 a deciduous tree, 1 a conifer, 2 a bush or hedge, 3 plants in a
  // container, 4 a sample along a tree row; 5 a tree of one of OSM's woods (tools/tile_trees.py); z null: off the
  // tile's ground
  _trees(list) {
    const trees = list.filter((p) => p[3] !== null && (p[2] === 0 || p[2] === 1 || p[2] === 4 || p[2] === 5));
    const bushes = list.filter((p) => p[3] !== null && p[2] === 2);
    const pots = list.filter((p) => p[3] !== null && p[2] === 3);
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3(), out = [];
    const key = (x, y) => Math.round(x * 10) * 73856093 ^ Math.round(y * 10) * 19349663;
    const seed = (x, y) => rng(key(x, y));
    // (a plant's number for the weather's rules, src/weather.js: by its place, the same in every tile and at every load)
    const id = (x, y) => (key(x, y) >>> 0) % 1000003;
    const green = (r) => new THREE.Color().setHSL(0.24 + r() * 0.06, 0.35 + r() * 0.15, 0.25 + r() * 0.1);
    const weathered = (mesh, recs, greens, place) => {
      mesh.userData.wx = { ids: recs.map(([x, y]) => id(x, y)), greens, place, dims: null };
      this._treeWeather(mesh);
    };
    if (trees.length) {
      const crown = new THREE.InstancedMesh(this.crownGeo, this.leaf, trees.length), trunk = new THREE.InstancedMesh(this.trunkGeo, this.bark, trees.length);
      const dims = [], greens = [];
      trees.forEach((rec, i) => {
        const [x, y, , z] = rec, r = seed(x, y);
        // (the crown the build gave it, tools/tile_trees.py: its bottom and top over the ground, its radius; a record
        // without one, data before the trees' rules were the build's: the unit tree by its place)
        let b = rec[4], t = rec[5], R = rec[6];
        if (rec.length < 7) { const k = 0.75 + r() * 0.6; b = 5.4 * k - CROWN * 1.4 * k; t = 5.4 * k + CROWN * 1.4 * k; R = CROWN * 1.1 * k; }
        dims.push([x, y, z, b, t, R]);
        greens.push(green(r));
        // (the trunk reaches 0.17 of the crown's height into it; a tall tree's is thicker, src/trees.js)
        const h = b + (t - b) * 0.17, th = Math.max(1, t / 15);
        s.set(th, h / 3, th); p.set(x, z + h / 2, -y); m.compose(p, q, s);
        trunk.setMatrixAt(i, m);
      });
      // (a thinner crown keeps its top lower, not its bottom: src/trees.js)
      const place = (i, f) => {
        const [x, y, z, b, t, R] = dims[i], half = (t - b) / 2;
        s.set(R * f / CROWN, half * f / CROWN, R * f / CROWN); p.set(x, z + b + half + half * (f - 1) * 0.5, -y); m.compose(p, q, s);
        crown.setMatrixAt(i, m);
      };
      weathered(crown, trees, greens, place);
      crown.userData.wx.dims = dims;
      crown.userData.trees = true;
      out.push(crown, trunk);
    }
    if (bushes.length) {
      const bush = new THREE.InstancedMesh(this.bushGeo, this.leaf, bushes.length), greens = [];
      bushes.forEach((rec, i) => {
        const [x, y, , z] = rec, r = seed(x, y), k = rec[4] ?? 0.8 + r() * 0.6;
        s.set(k, k * 0.8, k); p.set(x, z + 0.55 * k, -y); m.compose(p, q, s);
        bush.setMatrixAt(i, m);
        greens.push(green(r));
      });
      weathered(bush, bushes, greens, null);
      out.push(bush);
    }
    if (pots.length) {
      const pot = new THREE.InstancedMesh(this.potGeo, this.potMat, pots.length), shrub = new THREE.InstancedMesh(this.shrubGeo, this.leaf, pots.length), greens = [];
      s.set(1, 1, 1);
      pots.forEach(([x, y, , z], i) => {
        p.set(x, z + 0.3, -y); m.compose(p, q, s); pot.setMatrixAt(i, m);
        p.set(x, z + 0.95, -y); m.compose(p, q, s); shrub.setMatrixAt(i, m);
        greens.push(green(seed(x, y)));
      });
      weathered(shrub, pots, greens, null);
      out.push(pot, shrub);
    }
    for (const o of out) { o.userData.part = 'trees'; o.frustumCulled = false; o.computeBoundingSphere?.(); o.frustumCulled = true; }
    this.fetched.trees += trees.length + bushes.length + pots.length;
    return out;
  }
}
