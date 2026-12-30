// SPDX-License-Identifier: AGPL-3.0-or-later
// The driver's signs as plates of one atlas (#1521), on the city's page unless `?gfx=nosigns` or the menu's
// tick turns them off: every speed and gradient board, contact sign, receiver's sign and speed switch's number plate
// that src/cityTrackSigns.js would draw one by one (two draw calls and a canvas texture each, #1556), and the signs of data/city.plates.json (tools/track_plates.py):
// the section insulators' diamonds, the radio receivers' signs, those only a photo shows. All of them in two draw calls:
// - near, within DETAIL m of the tram: the plate with its fixings, a clamp and a rod (or one near each end of a wide
//   plate) up to the span it hangs from, or its pole;
// - far: the plate and its pole, no clamp nor rod.
// Both are one quad's instances over assets/signs/atlas.png (tools/sign_atlas.py): the face in front, grey behind, the
// corners round a triangle or a diamond cut away by the picture's alpha.
//
// Where a sign hangs is src/cityTrackSigns.js's: from the overhead line's span near its place, right of the tram's
// clearance, else on a pole. A diamond hangs where the build put it, DIAMOND_UP m over the rails. How large: SCALE.
// The receiver's sign stands with the radio only (the contact's sign without), at the build's place and not RADIO_BACK m
// before the fork. A board whose face the atlas lacks stays src/cityTrackSigns.js's.
// Its files are fetched with a ride, and not at all with the plates off.
import * as THREE from 'three';
import { tramClearance } from './tram.js';
import { SIGN_SCALE } from './speedSigns.js';
import { GFX } from './gfx.js';
import { settle, still } from './settle.js';

const NEAR = 300, AWAY = 360; // m from the tram: drawn within, left out past (src/cityTrackSigns.js)
const DETAIL = 45;            // m: past it a 15 mm rod is under half a pixel wide (1080p, 60 degrees)
const STAND = 2.6;            // m right of the track, on a pole (src/cityTrackSigns.js)
const HANG_TOP = 5.04, ROD = 1.25, ROD_MIN = 0.3; // m over the rails a hung sign's top, m from there up to the span where the
                              // tile's rope is not known, and at least: under a lower rope it hangs lower (the same)
const FOOT = 2.6;             // m over the rails a plate on a pole begins (src/models.js makeSpeedBoard)
const DIAMOND_UP = 5.9;       // m over the rails a diamond's middle: over the wire, as on the photos
const REACH = 16, BOARD_REACH = 30; // m to the span it hangs from (src/cityTrackSigns.js)
// Times their real size: the plates a driver reads figures on as the boards today (src/speedSigns.js SIGN_SCALE), the
// contact's and the receiver's as today's (0.4 m for 0.3), the large ones as they are
const SCALE = { contact: 4 / 3, receiver: 4 / 3, section: 1, diode: 1, risk: 1, narrow: 1 };
const RELEASE = new Set(['end', 'higher', 'climbEnd', 'descentEnd', 'zoneEnd']); // may hang past their place
const BACK = 0x7d8184;        // a plate's back, its clamps and rods
// F8: a mark over each sign of the rules', by rule
const RULE_COLOR = { insulator: 0x00e5ff, receiver: 0xff5cf4, photo: 0xffe14a };

// The atlas's key of a board of data/city.limits.json `signs` (tools/sign_atlas.py signs)
export function boardKey(r) {
  const { kind } = r;
  if (kind === 'warning') return r.digit ? `warning:${r.digit}` : 'warning';
  if (kind === 'smallRadius') return `smallRadius:${r.curve || r.arrow || 'left'}`;
  if (r.permille !== undefined) return `${kind}:${r.permille}`;
  if (kind === 'switchV' || kind === 'end' || kind === 'higherEnd' || kind === 'slow') return kind;
  return [kind, r.v, r.arrow].filter((x) => x !== undefined).join(':');
}

// The plate's geometry: the plate, a pole, and in detail two clamps and two rods. `part`: 0 the plate, 1 and 2 the left
// and right clamp and rod, 3 the pole; a vertex's place is in its part's own unit (the shader sizes it by the instance)
function plateGeometry(detail) {
  const pos = [], nor = [], part = [], index = [];
  const quad = (p, n, a, b, c, d) => {
    const i = pos.length / 3;
    for (const v of [a, b, c, d]) { pos.push(...v); nor.push(...n); part.push(p); }
    index.push(i, i + 1, i + 2, i, i + 2, i + 3);
  };
  const box = (p, x, y0, y1, z0, z1) => {
    quad(p, [0, 0, 1], [-x, y0, z1], [x, y0, z1], [x, y1, z1], [-x, y1, z1]);
    quad(p, [0, 0, -1], [x, y0, z0], [-x, y0, z0], [-x, y1, z0], [x, y1, z0]);
    quad(p, [1, 0, 0], [x, y0, z1], [x, y0, z0], [x, y1, z0], [x, y1, z1]);
    quad(p, [-1, 0, 0], [-x, y0, z0], [-x, y0, z1], [-x, y1, z1], [-x, y1, z0]);
  };
  quad(0, [0, 0, 1], [-0.5, -1, 0], [0.5, -1, 0], [0.5, 0, 0], [-0.5, 0, 0]);
  if (detail) {
    for (const p of [1, 2]) {
      box(p, 0.028, -0.07, 0.03, -0.022, 0.012); // (the clamp over the plate's edge: its y as it is)
      box(p, 0.011, 2, 3, -0.016, 0.006);        // (the rod: y 2 to 3 goes from the clamp to the span)
    }
  }
  box(3, 0.035, 0, 1, -0.09, -0.02);             // (the pole behind the plate, from the ground to its top)
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('part', new THREE.Float32BufferAttribute(part, 1));
  g.setIndex(index);
  return g;
}

// The plate's material: `cell` the face's place in the atlas (u, v, width, height), `form` the plate's width and height,
// the rod's length up and the pole's down (0: none), `look` its hangers (0, 1 or 2) and whether both sides have the face
function plateMaterial(map) {
  const m = new THREE.MeshLambertMaterial({ map, alphaTest: 0.5, side: THREE.DoubleSide });
  const back = { value: new THREE.Color(BACK) };
  m.onBeforeCompile = (sh) => {
    sh.uniforms.plateBack = back;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>
attribute float part;
attribute vec4 cell;
attribute vec4 form;
attribute vec2 look;
varying vec2 vFace;
varying float vPlate;
varying float vBoth;`)
      .replace('#include <begin_vertex>', `vec3 transformed = vec3(position);
vPlate = part < 0.5 ? 1.0 : 0.0;
vBoth = look.y;
vFace = cell.xy + vec2(position.x + 0.5, -position.y) * cell.zw;
if (part < 0.5) transformed.xy *= form.xy;
else if (part < 2.5) {
  float on = part < 1.5 ? step(0.5, look.x) : step(1.5, look.x);
  if (position.y > 1.5) transformed.y = 0.03 + (position.y - 2.0) * max(0.0, form.z - 0.03);
  if (look.x > 1.5) transformed.x += (part < 1.5 ? -0.36 : 0.36) * form.x;
  transformed *= on;
} else {
  transformed.y = -form.w * (1.0 - position.y);
  transformed *= step(0.01, form.w);
}`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
uniform vec3 plateBack;
varying vec2 vFace;
varying float vPlate;
varying float vBoth;`)
      .replace('#include <map_fragment>', `vec4 faceTexel = texture2D(map, vFace);
diffuseColor.a = vPlate > 0.5 ? faceTexel.a : 1.0;
diffuseColor.rgb = vPlate > 0.5 && (gl_FrontFacing || vBoth > 0.5) ? faceTexel.rgb : plateBack;`);
  };
  m.customProgramCacheKey = () => 'sign-plates';
  return m;
}

// one draw call's signs: `max` of them at most, more made room for as they come
class Batch {
  constructor(detail, material) { Object.assign(this, { detail, material, max: 0, mesh: null }); }

  fill(slots, group) {
    if (slots.length > this.max) {
      if (this.mesh) { group.remove(this.mesh); this.mesh.geometry.dispose(); this.mesh.dispose(); }
      this.max = Math.max(64, slots.length * 2);
      const g = plateGeometry(this.detail);
      for (const [name, n] of [['cell', 4], ['form', 4], ['look', 2]]) g.setAttribute(name, new THREE.InstancedBufferAttribute(new Float32Array(this.max * n), n));
      this.mesh = new THREE.InstancedMesh(g, this.material, this.max);
      this.mesh.frustumCulled = false; // (its instances are anywhere round the tram)
      this.mesh.name = this.detail ? 'sign plates' : 'sign plates, far';
      group.add(settle(this.mesh)); // (at the world's origin: its instances have the places)
    }
    if (!this.mesh) return;
    const { cell, form, look } = this.mesh.geometry.attributes;
    slots.forEach((s, i) => {
      this.mesh.setMatrixAt(i, s.matrix);
      cell.array.set(s.cell, i * 4); form.array.set(s.form, i * 4); look.array.set(s.look, i * 2);
    });
    this.mesh.count = slots.length;
    this.mesh.visible = slots.length > 0; // (no draw call for none)
    this.mesh.instanceMatrix.needsUpdate = cell.needsUpdate = form.needsUpdate = look.needsUpdate = true;
  }
}

export class SignPlates {
  // `signs`: the page's CityTrackSigns, whose boards, contact and radio signs and number plates it takes over; `atlas`:
  // assets/signs/atlas.json; `map`: its picture; `file`: data/city.plates.json, or null (the build has none yet)
  // `diamonds`: the insulators' are drawn here, not by the supports' models
  constructor(signs, { atlas, map, file = null, diamonds = true }) {
    Object.assign(this, { signs, atlas, file });
    this.graph = signs.graph;
    if (file && file.graph !== this.graph.build) { console.warn(`signs: data/city.plates.json is of graph ${file.graph}, the graph is ${this.graph.build}`); this.file = file = null; }
    this.group = still(new THREE.Group());
    this.recs = [];
    this.missing = new Set(); // the faces the atlas lacks
    const receivers = (file?.plates || []).some((p) => p.rule === 'receiver');
    for (const r of signs.recs) {
      const key = r.kind === 'board' ? boardKey(r.face) : r.kind === 'contact' ? 'contact' : r.kind === 'radio' ? 'receiver'
        : r.kind === 'plate' ? `speedSwitch:${r.face}` : null;
      if (!key) continue;
      if (!atlas.cells[key]) { this.missing.add(key); continue; }
      r.plated = true; // (src/cityTrackSigns.js draws it no more)
      // (with the build's receivers, theirs in the radio signs' place; a speed switch's radio sign too: its number says it)
      if (r.kind === 'radio' && receivers) continue;
      this.recs.push({ id: r.id, key, rule: r.kind === 'board' ? (r.face.fact ? 'photo' : 'board') : r.kind, edge: r.edge, m: r.m, dir: r.dir, x: r.x, y: r.y,
        after: r.after, reach: r.kind === 'board' ? BOARD_REACH : REACH });
    }
    for (const p of file?.plates || []) {
      if (p.rule === 'receiver' && !signs.radio) continue;
      if (p.rule === 'insulator' && !diamonds) continue;
      if (!atlas.cells[p.kind]) { this.missing.add(p.kind); continue; }
      const [x, y] = p.at || this.graph.pointAlong(p.edge, 0, p.m);
      this.recs.push({ id: p.id, key: p.kind, rule: p.rule, edge: p.edge, m: p.m, dir: p.dir, twin: p.twin, x, y, at: p.at,
        after: RELEASE.has(p.kind.split(':')[0]), reach: BOARD_REACH });
    }
    if (this.missing.size) console.warn(`signs: not in the atlas: ${[...this.missing].join(', ')}`);
    const material = plateMaterial(map);
    this.near = new Batch(true, material);
    this.far = new Batch(false, material);
    this.shown = { near: [], far: [] };
    this.marks = null; // F8's
    this.route = null;
    this.on = new Set();
  }

  // The sign's slot (its matrix and attributes), or null while its track's height is not known
  _slot(r) {
    if (r.slot) return r.slot;
    const S = this.signs, [kind] = r.key.split(':'), k = SCALE[kind] ?? SIGN_SCALE;
    const [u, v, cw, ch, mw, mh, hangers] = this.atlas.cells[r.key], [W, H] = this.atlas.size, w = mw * k, h = mh * k;
    const span = r.at ? null : S._span(r.edge, r.m, r.dir || 1, r.after, r.reach), at = span ? span.m : r.m;
    // (a span past its edge's end is on the next edge, the way read there: src/cityTrackSigns.js _spanPast)
    const edge = span?.e ?? r.edge, dir = span?.dir ?? (r.dir || 1);
    const zt = S.z(edge, at);
    if (!Number.isFinite(zt)) return null;
    const q = S._at(edge, at, dir);
    let { x, y } = q, top, up = 0, down = 0, hang = hangers, rope = null;
    if (r.at) {
      [x, y] = r.at; top = DIAMOND_UP + h / 2; up = 0.25; hang = 1;
    } else {
      const lat = span ? tramClearance({ radiusAt: () => S._radius(edge, at) }, 0) + Math.max(0.2, w / 2) : STAND;
      x += q.hy * lat; y -= q.hx * lat;
      if (span) {
        rope = S.rope(x, y);
        top = Math.min(HANG_TOP, (rope ?? Infinity) - zt - ROD_MIN);
        up = rope ? rope - zt - top : ROD;
      } else { top = FOOT + h; down = top; hang = 0; }
    }
    const matrix = new THREE.Matrix4().makeRotationY(Math.atan2(-q.hx, q.hy)).setPosition(x, zt + top, -y);
    // (the picture's first row is its top: the texture is not flipped)
    r.slot = { matrix, cell: [u / W, v / H, cw / W, ch / H], form: [w, h, up, down], look: [hang, r.dir === 0 ? 1 : 0], x, y, z: zt + top, hung: !!span, ropeless: rope === undefined };
    return r.slot;
  }

  // the signs round (x, y): those within NEAR m, kept until AWAY m, in the near or the far draw call
  look(x, y) {
    const near = [], far = [];
    let again = false; // (one hung before its tile was held: again, from the rope the tile draws)
    for (const r of this.recs) {
      const d = Math.hypot(r.x - x, r.y - y);
      if (d > (this.on.has(r) ? AWAY : NEAR)) { this.on.delete(r); continue; }
      if (r.slot?.ropeless && this.signs.rope(r.slot.x, r.slot.y) !== undefined) { r.slot = null; again = true; }
      if (!this._slot(r)) continue;
      this.on.add(r);
      (d < DETAIL ? near : far).push(r);
    }
    const same = (a, b) => a.length === b.length && a.every((r, i) => r === b[i]);
    if (again || !same(near, this.shown.near)) this.near.fill(near.map((r) => r.slot), this.group);
    if (again || !same(far, this.shown.far)) this.far.fill(far.map((r) => r.slot), this.group);
    const moved = again || !same(near, this.shown.near) || !same(far, this.shown.far);
    this.shown = { near, far };
    if (moved && this.marks) this._mark();
  }

  // F8's marks (`debug`: shown), and the ride's route for counts()
  update(ride, debug) {
    this.route = ride;
    if (debug && !this.marks) this._mark();
    else if (!debug && this.marks) this._unmark();
  }

  _unmark() {
    this.group.remove(this.marks);
    this.marks.geometry.dispose(); this.marks.material.dispose(); this.marks.dispose();
    this.marks = null;
  }

  // a ball over each sign a rule or a photo put there, in the rule's colour
  _mark() {
    if (this.marks) this._unmark();
    const some = [...this.on].filter((r) => RULE_COLOR[r.rule]), m = new THREE.Matrix4(), c = new THREE.Color();
    this.marks = new THREE.InstancedMesh(new THREE.SphereGeometry(0.18, 8, 6), new THREE.MeshBasicMaterial({ fog: false }), Math.max(1, some.length));
    this.marks.count = some.length;
    this.marks.frustumCulled = false;
    some.forEach((r, i) => {
      this.marks.setMatrixAt(i, m.makeTranslation(r.slot.x, r.slot.z + 0.45, -r.slot.y));
      this.marks.setColorAt(i, c.setHex(RULE_COLOR[r.rule]));
    });
    this.group.add(settle(this.marks));
  }

  // Of the ride's route: how many signs of each rule it passes and reads, { rule: { face: n } }
  onRoute(pieces = this.route?.route?.pieces) {
    const by = new Map(), out = {};
    for (const p of pieces || []) (by.get(p.edge) || by.set(p.edge, []).get(p.edge)).push(p);
    const passes = (e, m, dir) => (by.get(e) || []).some((p) => (!dir || dir > 0 === p.dir > 0) && m >= Math.min(p.from, p.to) && m <= Math.max(p.from, p.to));
    for (const r of this.recs) {
      if (!passes(r.edge, r.m, r.dir) && !(r.twin && passes(r.twin[0], r.twin[1], 0))) continue;
      const c = (out[r.rule] ||= {});
      c[r.key] = (c[r.key] || 0) + 1;
    }
    return out;
  }

  // for the page's test, the console (window.ride.trackSigns.plates.counts()) and F8
  counts() {
    const records = {}, drawn = {};
    for (const r of this.recs) records[r.rule] = (records[r.rule] || 0) + 1;
    for (const r of this.on) drawn[r.rule] = (drawn[r.rule] || 0) + 1;
    return { records, drawn, near: this.shown.near.length, far: this.shown.far.length, marks: this.marks?.count ?? 0,
      calls: [this.near.mesh, this.far.mesh].filter((m) => m?.visible).length, missing: [...this.missing], route: this.onRoute() };
  }
}

// The plates over `signs`, their files read by `load` (the page's: `get`): the atlas's picture and cells, the build's places
export async function signPlates(signs, load) {
  const [picture, cells, places] = await Promise.all(['assets/signs/atlas.png', 'assets/signs/atlas.json', 'data/city.plates.json']
    .map((u) => load.get(u).catch(() => null)));
  if (!picture?.ok || !cells?.ok) throw new Error('assets/signs: the atlas not read');
  // (with the supports' switch their models draw the insulators' diamonds, once they have one: src/supportModels.js, #1234)
  const diamonds = !(GFX.supports && (await import('./supportModels.js')).DIM.diamond);
  // (the page's loader gives a body with arrayBuffer() and json() alone: src/loading.js)
  const map = new THREE.Texture(await createImageBitmap(new Blob([await picture.arrayBuffer()], { type: 'image/png' }), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }));
  map.flipY = false;
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 8;
  map.needsUpdate = true;
  if (!places?.ok) console.warn('signs: data/city.plates.json not read (python -P -E tools/track_plates.py): the boards and the switches\' signs alone');
  return new SignPlates(signs, { atlas: await cells.json(), map, file: places?.ok ? await places.json() : null, diamonds });
}
