// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's trams near the camera, all in eight draws (#908): the hybrid T3 sets src/farTrams.js leaves to their own
// models, some 69 meshes a car. Here a car is one geometry per material, whole as its full level is, and all the near cars
// are instances of it:
// - every part that moves against its car, or shows only at times (PARTS), is told by the vertex (`part`), and its place in
//   the car is read in the vertex shader from a texture of matrices, a row a car. The matrices are those of the set's own
//   nodes, which go on being posed as ever (src/models.js poseT3, src/consist.js): the doors through their 2 s, the bogies,
//   wheels, couplers, brake shoes, the collector's arms. A part not shown has a matrix of zeros.
// - the lamps as src/farTrams.js draws them.
// - the cards (route plates, destination, run number, side boards, fleet numbers) from one atlas, a set a block of it, drawn
//   again when its sign changes.
// The materials are copies of the template's, so the lighting, the two faces and the blending are the model's. A set in a
// livery, one with lights of its own hung on it (a Christmas tram's: `festive` in its userData, #1547), one of more than
// CARS cars, or one past SETS sets keeps its own model. gfx=nonearinst: they all do.
// Our own set is drawn so too in the mirror's picture, the only one of the cab view it is in (`ours`): it was 125 draws there,
// a third of the mirror's, most of them of parts behind its own side. Its passengers stay the children of its cars.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { riggedProto } from './rigged.js';
import { lampGeometry, lampLevels, lampMaterial } from './farTrams.js';
import { lightsForCar } from './lamps.js';

export const SETS = 15, CARS = 2;       // sets drawn from here at most, and cars in one
const BLOCKS = SETS + 1, ROWS = BLOCKS * CARS; // (the last block and its rows: our own set's)
const REACH = 9;                        // m round a car's middle that hold all of it (src/farTrams.js)
// A set's block of the atlas, px, and where each card lies in it: x, y, width, height. Half the size of the cards' own
// canvases (src/rigged.js); each a multiple of 64 px at a multiple of 64, so the first six smaller levels of the
// texture mix no two cards (at 12 px a metre, the farthest a set is drawn from here, a card is read at the sixth)
const BLOCK = [512, 1088], GRID = [8, BLOCKS / 8], ATLAS = [BLOCK[0] * GRID[0], BLOCK[1] * GRID[1]];
const CELL = { dest: [0, 0, 512, 192], side: [0, 192, 512, 320], normal: [0, 512, 256, 192], inverted: [256, 512, 256, 192],
  mirror: [0, 704, 192, 256], run: [192, 704, 192, 256], fleet: [0, 960, 256, 128] }; // (fleet: car k's lies k further right)

const filled = (n, v) => new THREE.BufferAttribute(new Float32Array(n).fill(v), 1);

// A car of `proto` (src/rigged.js) taken apart: its parts, by the order they are met in, and a geometry per material.
// parts: { at: the node's place in the walk of a car's full level, parent: the part it hangs on (0: the car), prefix: from
// its parent node's frame to that part's }
function takeApart(proto) {
  const { rig } = proto, info = rig.infoPlates || {}, pan = rig.pantograph || {}, styles = rig.routeStyles || {};
  const PARTS = new Set([...(rig.doors || []).flatMap((d) => d.leaves.flatMap((l) => [l.outer, l.inner])), ...(rig.bogies || []).map((b) => b.name),
    ...(rig.wheels || []).map((w) => w.name), ...(pan.linkages || []).flatMap((l) => [l.lower, l.upper]), pan.head,
    'R_shoe', 'R_coupler_front', 'R_coupler_rear', info.frontDestination, info.runNumber, 'R_dest', 'R_run'].filter(Boolean));
  const signals = { left: [], right: [] }, glows = new Set(rig.brakes || []), numbers = new Set(rig.numberPlates || []), sides = new Set(info.sideBoards || []);
  for (const side of ['left', 'right']) for (const name of rig.signals?.[side] || []) glows.add(name);
  const root = proto.template.clone(true); // (in the car's frame, as src/rigged.js makeRiggedSet turns it)
  root.rotation.y = proto.turn;
  root.updateMatrixWorld(true);
  const parts = [{ at: -1, parent: 0, prefix: null }], index = new Map(), inverse = [new THREE.Matrix4()];
  const partOf = (o) => { for (let q = o; q; q = q.parent) if (index.has(q)) return index.get(q); return 0; };
  const cardOf = (name) => (name === info.frontDestination ? 'dest' : name === info.runNumber ? 'run' : sides.has(name) ? 'side' : numbers.has(name) ? 'fleet' : styles[name]);
  const groups = new Map();
  let at = 0;
  root.traverse((o) => {
    if (PARTS.has(o.name)) {
      const parent = partOf(o.parent);
      index.set(o, parts.length);
      parts.push({ at, parent, prefix: new THREE.Matrix4().multiplyMatrices(inverse[parent], o.parent.matrixWorld) });
      inverse.push(o.matrixWorld.clone().invert());
    }
    at++;
    if (!o.isMesh) return;
    if (glows.has(o.name)) { for (const side of ['left', 'right']) if (rig.signals?.[side]?.includes(o.name)) signals[side].push(o); return; }
    const m = o.material, card = cardOf(o.name), p = partOf(o), src = o.geometry, n = src.attributes.position.count, g = new THREE.BufferGeometry();
    const used = ['position', 'normal', ...(m.vertexColors ? ['color'] : []), ...(m.map || m.normalMap || m.aoMap ? ['uv'] : []), ...(m.normalMap ? ['tangent'] : [])];
    for (const a of used) if (src.attributes[a]) g.setAttribute(a, src.attributes[a].clone());
    g.setIndex(src.index ? src.index.clone() : [...Array(n).keys()]);
    g.applyMatrix4(new THREE.Matrix4().multiplyMatrices(inverse[p], o.matrixWorld));
    g.setAttribute('part', filled(n, p));
    if (card) {
      const [x, y, w, h] = CELL[card], cell = new Float32Array(4 * n);
      for (let i = 0; i < n; i++) cell.set([x / ATLAS[0], y / ATLAS[1], w / ATLAS[0], h / ATLAS[1]], 4 * i);
      g.setAttribute('cell', new THREE.BufferAttribute(cell, 4));
      g.setAttribute('numbered', filled(n, card === 'fleet' ? 1 : 0));
    }
    // (the cards by what their materials differ in besides the map; the rest by the material)
    const key = card ? `cards ${m.transparent} ${m.roughness} ${m.side}` : m.uuid;
    if (!groups.has(key)) groups.set(key, { material: m, card: !!card, geos: [] });
    groups.get(key).geos.push(g);
  });
  const draws = [...groups.values()].map(({ material, card, geos }) => {
    const geometry = geos.length > 1 ? mergeGeometries(geos) : geos[0];
    if (!geometry) throw new Error(`the near trams: the parts of ${material.name || 'a material'} do not merge`);
    return { material, card, geometry };
  });
  // (the glass before the cards seen in and past it, as a car's own are met: of equal distance the first made is drawn first)
  draws.sort((a, b) => a.card - b.card);
  return { parts, draws, lamps: lampGeometry(proto.lamps, signals, new THREE.Matrix4()) };
}

// The vertex shader's part of it: a corner in its part's frame put into the car's (three texels, the matrix's rows), before
// three's own turn by the instance's matrix. `last`: the texel past the parts', where the car's cards lie in the atlas
const DECL = 'attribute float part;\nattribute float instanceRow;\nuniform highp sampler2D partPlaces;';
const NORMAL = `#include <beginnormal_vertex>
  ivec2 partAt = ivec2(3 * int(part + 0.5), int(instanceRow + 0.5));
  vec4 partX = texelFetch(partPlaces, partAt, 0), partY = texelFetch(partPlaces, partAt + ivec2(1, 0), 0), partZ = texelFetch(partPlaces, partAt + ivec2(2, 0), 0);
  objectNormal = vec3(dot(partX.xyz, objectNormal), dot(partY.xyz, objectNormal), dot(partZ.xyz, objectNormal));
  #ifdef USE_TANGENT
    objectTangent = vec3(dot(partX.xyz, objectTangent), dot(partY.xyz, objectTangent), dot(partZ.xyz, objectTangent));
  #endif`;
const PLACE = `#include <begin_vertex>
  transformed = vec3(dot(partX, vec4(transformed, 1.0)), dot(partY, vec4(transformed, 1.0)), dot(partZ, vec4(transformed, 1.0)));`;
const CARD_UV = (last) => `#include <uv_vertex>
  vec4 cardAt = texelFetch(partPlaces, ivec2(${last}, int(instanceRow + 0.5)), 0);
  vCard.xy = cell.xy + cardAt.xy + vec2(numbered * cardAt.z, 0.0);
  vCard.zw = vCard.xy + cell.zw;
  vMapUv = mix(vCard.xy, vCard.zw, uv);`;
// (held half a texel inside its card at the level it is read at: a card's own texture ends at its edge)
const CARD_MAP = `
  vec2 cardX = dFdx(vMapUv), cardY = dFdy(vMapUv), cardSize = vec2(textureSize(map, 0));
  float cardTexels = max(1.0, max(length(cardX * cardSize), length(cardY * cardSize)));
  vec2 cardEdge = min(0.5 * exp2(ceil(log2(cardTexels))) / cardSize, 0.5 * (vCard.zw - vCard.xy));
  diffuseColor *= textureGrad(map, clamp(vMapUv, vCard.xy + cardEdge, vCard.zw - cardEdge), cardX, cardY);`;
function patched(mat, places, last, card) {
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.partPlaces = places;
    sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>\n${DECL}${card ? '\nattribute vec4 cell;\nattribute float numbered;\nvarying vec4 vCard;' : ''}`)
      .replace('#include <beginnormal_vertex>', NORMAL).replace('#include <begin_vertex>', PLACE);
    if (!card) return;
    sh.vertexShader = sh.vertexShader.replace('#include <uv_vertex>', CARD_UV(last));
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec4 vCard;').replace('#include <map_fragment>', CARD_MAP);
  };
  mat.customProgramCacheKey = () => (card ? `near-trams-card-${last}` : 'near-trams');
  return mat;
}

export class NearTrams {
  // `world`: the scene's group the trams stand in (it does not move); `renderer`: draws the cards into the atlas
  constructor(world, vehicle, renderer) {
    this.world = world; this.renderer = renderer;
    this.proto = riggedProto(vehicle);
    if (!this.proto?.lamps) throw new Error(`${vehicle}: no rig with its own lamps`);
    const A = takeApart(this.proto), P = this.parts = A.parts, W = this.width = 3 * P.length + 1;
    this._w = P.map(() => new THREE.Matrix4());
    const data = this.data = new Float32Array(4 * W * ROWS);
    for (let r = 0; r < ROWS; r++) for (let i = 0; i < 3; i++) data[4 * (r * W + i) + i] = 1; // (part 0, the car: where it is)
    this.places = new THREE.DataTexture(data, W, ROWS, THREE.RGBAFormat, THREE.FloatType);
    this.places.needsUpdate = true;
    // (three gives a texture that is only drawn into its memory and its smaller levels, without a picture to upload)
    const atlas = this.atlas = new THREE.FramebufferTexture(ATLAS[0], ATLAS[1]);
    Object.assign(atlas, { colorSpace: THREE.SRGBColorSpace, flipY: false, magFilter: THREE.LinearFilter, minFilter: THREE.LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4 });
    this.block = document.createElement('canvas');
    [this.block.width, this.block.height] = BLOCK;
    this.ink = this.block.getContext('2d');
    this.ink.imageSmoothingQuality = 'high';

    this.group = new THREE.Group();
    this.group.name = 'near trams';
    // the opaque draws' instances from the nearest car on, the blended ones' from the farthest, as three orders separate ones
    const list = (n) => ({ matrix: new THREE.InstancedBufferAttribute(new Float32Array(16 * n), 16).setUsage(THREE.DynamicDrawUsage),
      row: new THREE.InstancedBufferAttribute(new Float32Array(n), 1).setUsage(THREE.DynamicDrawUsage) });
    this.near = list(ROWS); this.last = list(ROWS);
    this.lampA = new THREE.InstancedBufferAttribute(new Float32Array(4 * ROWS), 4).setUsage(THREE.DynamicDrawUsage);
    this.lampB = new THREE.InstancedBufferAttribute(new Float32Array(3 * ROWS), 3).setUsage(THREE.DynamicDrawUsage);
    this.meshes = [];
    // our own set's: the same corners and materials, instances of its own
    this.ours = { group: new THREE.Group(), near: list(CARS), last: list(CARS), meshes: [], drawn: 0, bodies: [], hidden: [],
      lampA: new THREE.InstancedBufferAttribute(new Float32Array(4 * CARS), 4).setUsage(THREE.DynamicDrawUsage),
      lampB: new THREE.InstancedBufferAttribute(new Float32Array(3 * CARS), 3).setUsage(THREE.DynamicDrawUsage) };
    this.ours.group.name = 'our tram in the mirror'; this.ours.group.visible = false;
    const one = (S, geometry, material, most) => {
      const m = new THREE.InstancedMesh(geometry, material, most);
      m.instanceMatrix = (material.transparent ? S.last : S.near).matrix;
      m.count = 0; m.boundingSphere = new THREE.Sphere();
      S.meshes.push(m); S.group.add(m);
    };
    const make = (geometry, material, lamps) => {
      const O = this.ours, g = new THREE.BufferGeometry().setIndex(geometry.index), L = material.transparent ? 'last' : 'near';
      for (const [k, a] of Object.entries(geometry.attributes)) g.setAttribute(k, a);
      if (lamps) for (const [q, S] of [[geometry, this], [g, O]]) { q.setAttribute('instanceLampA', S.lampA); q.setAttribute('instanceLampB', S.lampB); }
      else for (const [q, S] of [[geometry, this], [g, O]]) q.setAttribute('instanceRow', S[L].row);
      one(this, geometry, material, ROWS); one(O, g, material, CARS);
    };
    const places = { value: this.places };
    for (const d of A.draws) {
      const material = patched(d.material.clone(), places, W - 1, d.card);
      if (d.card) material.map = atlas;
      make(d.geometry, material, false);
    }
    make(A.lamps, lampMaterial(), true);
    world.add(this.group, this.ours.group);

    // the sets drawn from here: { row: of its first car, model, seen: the frame it was last asked for in, fresh: its rows are
    // to be written whatever it says, stale: by car, cards: what is on its cards: src/rigged.js's materials, drawn: their maps }
    this.recs = Array.from({ length: BLOCKS }, (_, i) => ({ row: i * CARS, model: null, seen: 0, fresh: false, stale: new Array(CARS).fill(true), cards: null, drawn: [] }));
    this.ours.rec = this.recs.pop();
    this.frame = 1;
    this.sets = 0; this.cars = 0; this.drawn = 0; // (drawn from here now, and the cars of them in a view)
    this._order = new Int32Array(ROWS); this._far = new Float64Array(ROWS);
    this._f = [new THREE.Frustum(), new THREE.Frustum()];
    this._pv = new THREE.Matrix4(); this._s = new THREE.Sphere(); this._box = new THREE.Box3(); this._v = new THREE.Vector2();
  }

  _fits(u) { return u.proto === this.proto && u.level === 'full' && !u.livery && !u.dealt?.livery && u.cars.length <= CARS; }

  // Whether near tram n (src/cityTrams.js) is drawn from here in this frame, its own model hidden: asked each frame of every
  // one not drawn far; one no longer asked for is given back in sync
  take(n) {
    const M = n.model, u = M.userData;
    if (u.festive) return false; // (hung on it while it was drawn from here too: sync gives it back)
    let rec = u.nearRec;
    if (!rec) {
      if (!this._fits(u)) return false;
      for (const r of this.recs) if (!r.model) { rec = r; break; }
      if (!rec) return false;
      u.nearRec = rec;
      rec.model = M; rec.fresh = true; rec.cards = u.nearCards ||= this._cardsOf(u); rec.drawn.length = 0;
    }
    rec.seen = this.frame;
    M.visible = false;
    return true;
  }

  // (a set that has gone far is on its lighter level and stays hidden: src/cityTrams.js far)
  _give(rec) {
    const u = rec.model.userData;
    u.nearRec = null;
    if (u.level === 'full') { rec.model.visible = true; u.moved = true; }
    rec.model = rec.cards = null;
  }

  // The set's materials with a card's canvas, and the card's place in its block
  _cardsOf(u) {
    const out = [], P = u.cars[0].userData.rig.plates, put = (o, cell, k = 0) => { if (o) out.push({ m: o.material, cell: CELL[cell], k }); };
    for (const [node, style] of P.route) put(node, style);
    put(P.dest, 'dest'); put(P.run, 'run'); put(P.side.find(Boolean), 'side');
    u.cars.forEach((car, k) => {
      let plate = null; // (its four in one mesh, named by one of them)
      car.userData.rig.full.traverse((o) => { if (!plate && o.isMesh && this.proto.rig.numberPlates?.includes(o.name)) plate = o; });
      put(plate, 'fleet', k);
    });
    return out;
  }

  // The set's cards drawn into its block, where one has changed (src/rigged.js setRiggedLine gives a material another map)
  _sign(rec) {
    let same = true;
    for (let i = 0; i < rec.cards.length; i++) if (rec.drawn[i] !== rec.cards[i].m.map) { rec.drawn[i] = rec.cards[i].m.map; same = false; }
    if (same) return false;
    const x = this.ink, i = rec.row / CARS, bx = (i % GRID[0]) * BLOCK[0], by = Math.floor(i / GRID[0]) * BLOCK[1];
    x.clearRect(0, 0, BLOCK[0], BLOCK[1]);
    for (const { m, cell, k } of rec.cards) if (m.map?.image) x.drawImage(m.map.image, cell[0] + k * cell[2], cell[1], cell[2], cell[3]);
    // (a new texture each time: three copies one it has uploaded from the GPU, its old picture)
    const picture = new THREE.CanvasTexture(this.block);
    this._v.set(bx, by);
    if (+THREE.REVISION < 165) this.renderer.copyTextureToTexture(this._v, picture, this.atlas); // (its arguments changed in r165)
    else this.renderer.copyTextureToTexture(picture, this.atlas, null, this._v);
    for (let k = 0; k < CARS; k++) {
      const o = 4 * ((rec.row + k) * this.width + this.width - 1);
      this.data[o] = bx / ATLAS[0]; this.data[o + 1] = by / ATLAS[1]; this.data[o + 2] = (k * CELL.fleet[2]) / ATLAS[0];
    }
    return true;
  }

  // A car's parts where its nodes stand, into its row
  _pose(car, row) {
    const P = this.parts, W = this._w, D = this.data, r = car.userData.rig;
    let nodes = r.nearNodes;
    if (!nodes) {
      const all = [];
      r.full.traverse((o) => all.push(o)); // (met in the template's order: a copy of it)
      nodes = r.nearNodes = P.map((p) => all[p.at] ?? null);
    }
    let o = 4 * (row * this.width + 3);
    for (let p = 1; p < P.length; p++) {
      const node = nodes[p], q = P[p], m = W[p];
      node.updateMatrix();
      m.multiplyMatrices(q.prefix, node.matrix);
      if (q.parent) m.premultiply(W[q.parent]);
      const e = m.elements, on = node.visible ? 1 : 0;
      for (let i = 0; i < 3; i++) for (let j = 0; j < 4; j++) D[o++] = on * e[4 * j + i];
    }
  }

  _view(i, camera) {
    camera.updateMatrixWorld();
    this._f[i].setFromProjectionMatrix(this._pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
  }

  // The sets taken in this frame as they stand (each frame, after the cameras and take): the cars in the camera's or the
  // mirror's view. `ours`: our own set's model, to be drawn from here in the mirror's picture (mirrored)
  sync(camera, rear = null, ours = null) {
    this._view(0, camera);
    if (rear) this._view(1, rear);
    let dirty = this._ourSet(rear && ours, rear);
    // (the places from the camera's, not the world's origin km away: a float there is a millimetre, a nearby plate's edge
    // would tremble by it)
    const eye = this.group.position.setFromMatrixPosition(camera.matrixWorld), S = this._s, order = this._order, far = this._far;
    let n = 0, sets = 0, cars = 0;
    for (const rec of this.recs) {
      if (!rec.model) continue;
      if (rec.seen !== this.frame) { this._give(rec); continue; }
      const u = rec.model.userData;
      sets++;
      if (this._sign(rec)) rec.fresh = dirty = true;
      const moved = rec.fresh || u.moved !== false;
      rec.fresh = false; u.moved = false;
      for (let k = 0; k < u.cars.length; k++) {
        const car = u.cars[k];
        cars++;
        if (moved) rec.stale[k] = true;
        S.center.copy(car.position); S.radius = REACH;
        if (!this._f[0].intersectsSphere(S) && !(rear && this._f[1].intersectsSphere(S))) continue;
        if (rec.stale[k]) { car.updateMatrix(); this._pose(car, rec.row + k); rec.stale[k] = false; dirty = true; }
        const d = S.center.distanceToSquared(eye);
        let i = n++;
        for (; i > 0 && far[i - 1] > d; i--) { far[i] = far[i - 1]; order[i] = order[i - 1]; }
        far[i] = d; order[i] = rec.row + k;
      }
    }
    this.frame++;
    this.sets = sets; this.cars = cars; this.drawn = n;
    const box = this._box.makeEmpty();
    for (let i = 0; i < n; i++) {
      const rec = this.recs[Math.floor(order[i] / CARS)], k = order[i] % CARS, u = rec.model.userData, car = u.cars[k];
      this._put(this.near, i, car, order[i], eye);
      this._put(this.last, n - 1 - i, car, order[i], eye);
      lampLevels(this.lampA, this.lampB, i, lightsForCar(k, u.lampState));
      box.expandByPoint(S.center.subVectors(car.position, eye));
    }
    if (n) box.getBoundingSphere(S);
    for (const m of this.meshes) { m.count = n; m.visible = n > 0; m.boundingSphere.copy(S); m.boundingSphere.radius += REACH; }
    if (dirty) this.places.needsUpdate = true;
    if (!n) return;
    this.near.matrix.needsUpdate = this.near.row.needsUpdate = this.last.matrix.needsUpdate = this.last.row.needsUpdate = true;
    this.lampA.needsUpdate = this.lampB.needsUpdate = true;
  }

  // Our own set as it stands now, its cars ordered as above from the mirror's camera
  _ourSet(model, rear) {
    const O = this.ours, rec = O.rec, u = model?.userData;
    O.drawn = 0;
    if (!u || !this._fits(u)) { rec.model = null; return false; }
    if (rec.model !== model) {
      rec.model = model; rec.cards = u.nearCards ||= this._cardsOf(u); rec.drawn.length = 0;
      // (what is drawn of a car from here: the parts its template gave its full level, its passengers added after them, and its lamps)
      const most = this.proto.template.children.length;
      O.bodies = u.cars.flatMap((car) => [...car.userData.rig.full.children.slice(0, most), ...car.children.filter((o) => o.name === 'R_lamps')]);
    }
    this._sign(rec);
    const eye = O.group.position.setFromMatrixPosition(rear.matrixWorld), n = u.cars.length, S = this._s, box = this._box.makeEmpty();
    const first = n > 1 && u.cars[1].position.distanceToSquared(eye) < u.cars[0].position.distanceToSquared(eye) ? 1 : 0;
    for (let i = 0; i < n; i++) {
      const k = i ? 1 - first : first, car = u.cars[k];
      car.updateMatrix(); this._pose(car, rec.row + k);
      this._put(O.near, i, car, rec.row + k, eye);
      this._put(O.last, n - 1 - i, car, rec.row + k, eye);
      lampLevels(O.lampA, O.lampB, i, lightsForCar(k, u.lampState));
      box.expandByPoint(S.center.subVectors(car.position, eye));
    }
    box.getBoundingSphere(S);
    for (const m of O.meshes) { m.count = n; m.boundingSphere.copy(S); m.boundingSphere.radius += REACH; }
    O.near.matrix.needsUpdate = O.near.row.needsUpdate = O.last.matrix.needsUpdate = O.last.row.needsUpdate = O.lampA.needsUpdate = O.lampB.needsUpdate = true;
    O.drawn = n;
    return true;
  }
  // Round the mirror's draw: on, our own set drawn from here and its model's parts not, its passengers as ever; off, as before
  mirrored(on) {
    const O = this.ours;
    if (on && !O.drawn || on === O.group.visible) return;
    O.group.visible = on;
    if (on) O.hidden = O.bodies.map((o) => o.visible);
    O.bodies.forEach((o, i) => { o.visible = on ? false : O.hidden[i]; });
  }

  _put(L, i, car, row, eye) {
    const E = L.matrix.array, e = car.matrix.elements, o = 16 * i;
    E.set(e, o);
    E[o + 12] = e[12] - eye.x; E[o + 13] = e[13] - eye.y; E[o + 14] = e[14] - eye.z;
    L.row.array[i] = row;
  }

  dispose() {
    for (const rec of this.recs) if (rec.model) this._give(rec);
    this.mirrored(false);
    this.group.removeFromParent(); this.ours.group.removeFromParent();
    for (const m of [...this.meshes, ...this.ours.meshes]) { m.geometry.dispose(); m.material.dispose(); m.dispose(); }
    this.places.dispose(); this.atlas.dispose();
  }
}
