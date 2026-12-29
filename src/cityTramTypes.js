// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's trams by their real types (#1520), behind `?gfx=tramtypes` and loaded only with it: which type each
// vehicle of the day is, and the near ones of the four modern types drawn and posed. Looks only: every tram drives,
// stops and clears its junctions at the length it had (src/cityTrams.js `length`, a T3 pair's 30.24 m). Its model's front
// stands at the tram's front, so the longer types' tails reach past its simulated end: OVER below, at most 1.75 m, less than
// the GAP of 2 m the next one keeps.
//
// **Which type** (`assignTypes`): a vehicle the feed's low-floor flag (trips.txt wheelchair_accessible 1) names on any trip
// takes one of the types seen on its first trip's line from its depot, in the shares they were seen in
// (assets/trams/service.json, tools/tram_types.py), in the order of the runs, so the counts match and no chance is
// used. A share of the T3R.PLF stays the T3 pair, as do the vehicles without the flag and the single cars
// (data/truth.json singleCars). The decision and why: `game.trams.types.of(v)`, F8.
//
// **How they are drawn**: a type is one geometry a level (src/tramTypes.js), one instance a tram, all types one material,
// so the four take at most eight draw calls. A tram's row of a float texture holds what it shows (lamps, doors, number) and
// a 3 x 4 matrix for each of its sections, bogies and the collector's arms; the vertex takes its bone's.
import * as THREE from 'three';
import { SHAPES } from './tramShapes.js';
import { matrixTexture, OPTICS } from './matrixSurface.js';
import { hardware, writeSigns, tramMatrix, loadSignFont, STRIDE, LAYER, BAND, nextCall } from './passengerSigns.js';
import { buildSteps, bonesOf, collectorPose, CODE } from './tramTypes.js';
import { placeUnit, gearOf } from './articulated.js';
import { signalsAt } from './lamps.js';
import { patient } from './patient.js';

export const MAX = 128;                    // trams of these types near at once; one past them stays a T3
const BONES = 12, W = 1 + 3 * BONES;       // texels a row
export const FAR_PX = 9, NEAR_PX = 11;     // px a metre under which a tram is drawn far, over which near again
const ANCHOR = 1000;                       // m the camera goes before the rows' origin follows it
const LIT = { brake: 1, left: 2, right: 4, head: 8, tail: 16 };
export const OVER = Object.fromEntries(Object.values(SHAPES).map((T) => [T.id, +(T.length - 30.24).toFixed(2)]));

// the type each vehicle of the day takes: Map(vehicle -> { type: a key of SHAPES or null (the T3), why })
export function assignTypes(vehicles, service) {
  const out = new Map(), groups = new Map();
  for (const v of vehicles) {
    const flags = v.trips.map((t) => t.low);
    if ((v.cars ?? 1) < 2) out.set(v, { type: null, why: 'a single car (singleCars)' });
    else if (flags.every((f) => f === undefined)) out.set(v, { type: null, why: 'no low-floor flag in the timetable' });
    else if (!flags.some(Boolean)) out.set(v, { type: null, why: 'no low-floor trip' });
    else {
      const line = service.lines[v.line], at = line?.[v.digit] ? [`line ${v.line} depot ${v.digit}`, line[v.digit]] : line?.all ? [`line ${v.line}`, line.all]
        : service.depots[v.digit] ? [`depot ${v.digit}`, service.depots[v.digit]] : ['the fleet', service.all];
      const key = `${v.line}|${v.digit}`;
      if (!groups.has(key)) groups.set(key, { by: at[0], seen: at[1], L: [] });
      groups.get(key).L.push(v);
    }
  }
  for (const { by, seen, L } of groups.values()) {
    const kinds = Object.entries(seen), total = kinds.reduce((t, [, n]) => t + n, 0), given = new Map(kinds.map(([k]) => [k, 0]));
    L.sort((a, b) => (+a.run || 0) - (+b.run || 0) || a.t0 - b.t0);
    // (each run the type furthest behind its share, so the counts come out right and the types mix along the runs)
    L.forEach((v, i) => {
      let best = null, most = -Infinity;
      for (const [k, n] of kinds) { const d = (n / total) * (i + 1) - given.get(k); if (d > most + 1e-9) { most = d; best = k; } }
      given.set(best, given.get(best) + 1);
      out.set(v, { type: SHAPES[best] ? best : null, why: `low floor, ${best} by the types seen on ${by} (${Math.round((100 * seen[best]) / total)} %)` });
    });
  }
  return out;
}

const PREFIX = /* glsl */ `
  attribute vec4 aCol; attribute vec4 aBone; attribute vec4 aOpen; attribute float aRow;
  uniform highp sampler2D uRows; uniform float uNight;
  varying vec3 vTint; varying vec3 vGlow; varying vec4 vMatrix;
  mat4 boneAt(float b) { int x = 1 + 3 * int(b + 0.5), y = int(aRow + 0.5);
    vec4 r0 = texelFetch(uRows, ivec2(x, y), 0), r1 = texelFetch(uRows, ivec2(x + 1, y), 0), r2 = texelFetch(uRows, ivec2(x + 2, y), 0);
    return mat4(r0.x, r1.x, r2.x, 0.0, r0.y, r1.y, r2.y, 0.0, r0.z, r1.z, r2.z, 0.0, r0.w, r1.w, r2.w, 1.0); }
  bool bitOf(float v, float b) { return mod(floor(v / b), 2.0) > 0.5; }`;
// (what a vertex shows by its code: a lamp lit at twice its colour or dimmed to 0.2 of it, as src/lamps.js; the windows and
// the saloon lit by night, and a little by day, as photos of dull days have them; a sign shares the vehicle's row)
const VERTEX = /* glsl */ `
  mat4 aBoneM = boneAt(aBone.x);
  vec4 aState = texelFetch(uRows, ivec2(0, int(aRow + 0.5)), 0);
  int aCode = int(aCol.a * 255.0 + 0.5);
  vec3 aLin = aCol.rgb * (aCol.rgb * (aCol.rgb * 0.305306011 + 0.682171111) + 0.012522878);
  vTint = aLin; vGlow = vec3(0.0);
  vMatrix = vec4(0., 0., -1., 0.);
  if (aCode == ${CODE.glass}) { vTint = aLin * (1.0 - 0.6 * uNight); vGlow = vec3(1.0, 0.89, 0.70) * (0.012 + 0.75 * uNight); }
  else if (aCode == ${CODE.cab}) { vTint = aLin * (1.0 - 0.6 * uNight); vGlow = vec3(1.0, 0.89, 0.70) * 0.05 * uNight; }
  else if (aCode == ${CODE.saloon}) vGlow = aLin * (0.35 + 0.6 * uNight);
  else if (aCode == ${CODE.digit}) {
    // Surface coordinates are in dots. Each sign occupies its own padded band.
    // State 4 is compact amber, 5/6 are the split unit shut/open.
    float mode = aState.w >= 5.0 ? 2.0 : aState.w == 4.0 ? 0.0 : aState.w, band = aOpen.w;
    // A negative front width selects the short 52T mask beside its number.
    // The game's 15T leaves open together. Real panels follow the leaf
    // covering their number (the rear door of each pair seen from outside).
    bool boarding = band == 4.0 && aState.w == 4.0;
    if (band == 4.0) band = 1.0;
    if (band == 5.0) band = 2.0;
    bool stacked = band == 3.0 && aState.z < 0.;
    if (band == 3.0) band = stacked ? 2.0 : 1.0;
    float width = stacked ? 108. : band == 0.0 ? abs(aState.z) : band == 1.0 ? (mode == 1.0 ? 112. : 120.) : (mode == 1.0 ? 28. : 32.);
    vec2 grid = vec2(width, mode == 2.0 ? 20.0 : 19.0);
    vMatrix = vec4(aOpen.xy * 0.001 * grid + vec2(stacked ? 48. : 8., 6. + ${BAND}. * band), aRow, boarding ? 4. : mode);
    if (aOpen.w == 4.0 && aState.w == 6.0) vMatrix.w = 6.;
    if (aOpen.w == 5.0) {
      vMatrix.x = 24. + (aOpen.x * 0.001 - 0.5) * 64.;
      vMatrix.w = aState.w == 6.0 ? 7. : 5.;
    }
    vTint = vec3(0.);
  }
  else if (aCode >= ${CODE.head}) {
    float aBit = aCode <= ${CODE.pos} ? ${LIT.head}.0 : aCode == ${CODE.tail} ? ${LIT.tail}.0 : aCode == ${CODE.brake} ? ${LIT.brake}.0 : aCode == ${CODE.left} ? ${LIT.left}.0 : ${LIT.right}.0;
    if (bitOf(aState.x, aBit)) { vTint = vec3(0.0); vGlow = aLin * (aCode == ${CODE.pos} ? 1.0 : aCode == ${CODE.tail} ? 1.2 : 2.0); } else vTint = aLin * (aCode <= ${CODE.pos} ? 0.45 : 0.35);
  }`;

function material(uniforms) {
  const m = new THREE.MeshLambertMaterial();
  m.name = 'tram types';
  m.customProgramCacheKey = () => 'tram-types';
  m.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, uniforms);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>\n${PREFIX}`)
      .replace('#include <beginnormal_vertex>', `${VERTEX}\n  vec3 objectNormal = mat3(aBoneM) * normal;`)
      .replace('#include <begin_vertex>', `vec3 transformed = position;
  if (aBone.z > 0.5) {
    vec3 aFar = (boneAt(aBone.y) * vec4(position + vec3(0.0, 0.0, aOpen.z * 0.001), 1.0)).xyz;
    transformed = mix((aBoneM * vec4(position, 1.0)).xyz, aFar, aBone.z / 255.0);
  } else {
    if (aCode == ${CODE.digit} && aOpen.w == 5.0 && aState.w < 5.0) transformed = vec3(0.);
    if (aOpen.w < -0.5) transformed += aOpen.xyz * 0.001 * aState.y;
    transformed = (aBoneM * vec4(transformed, 1.0)).xyz;
  }`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n  varying vec3 vTint; varying vec3 vGlow; varying vec4 vMatrix; uniform highp sampler2DArray uSigns; uniform float uNight, uScroll;\n' + OPTICS)
      .replace('#include <color_fragment>', 'diffuseColor.rgb *= vTint;')
      .replace('#include <emissivemap_fragment>', /* glsl */ `
        totalEmissiveRadiance += vGlow;
        float fp = max(length(dFdx(vMatrix.xy)), length(dFdy(vMatrix.xy)));
        if (vMatrix.z >= 0.) {
          vec2 pos = vMatrix.xy;
          float kind = floor(vMatrix.w + 0.5);
          bool blank = false;
          if (kind == 5. || kind == 7.) {
            // Fixed second housing. Its central number lights only while open.
            blank = kind == 5. || abs(pos.x - 24.) >= 16.;
            pos.x = clamp(pos.x, 3., 45.);
            kind = 2.;
          } else if (kind == 6.) {
            blank = abs(pos.x - 68.) >= 48.;
            pos += vec2(32., ${BAND}.);
            pos.x = clamp(pos.x, 49., 151.);
            kind = 2.;
          } else if (kind == 4.) {
            // Door-open 15T. Read the stationary top row and move the bottom
            // in whole columns through the central 64-dot aperture. Keep
            // derivatives from the glass, including at the clipping boundary.
            kind = 0.;
            blank = abs(pos.x - 68.) >= 32.;
            pos += vec2(32., ${BAND}.);
            if (pos.y >= 80.) pos.x += uScroll;
            blank = blank || abs(pos.x - 100.) >= 48.;
            pos.x = clamp(pos.x, 49., 151.);
          }
          vec3 coord = vec3(pos / vec2(textureSize(uSigns, 0).xy), vMatrix.z);
          float exactDot = texelFetch(uSigns, ivec3(floor(vec3(pos, vMatrix.z + 0.5))), 0).r;
          float meanDot = textureLod(uSigns, coord, clamp(log2(max(fp, 1.)), 0., 3.)).r;
          // Only the lit mask moves. The unlit diode lattice stays fixed
          // across the entire glass, including outside the moving window.
          totalEmissiveRadiance = diode(vMatrix.xy, fp, blank ? 0. : exactDot, blank ? 0. : meanDot, kind, uNight);
        }`);

  };
  return m;
}

export class TramTypes {
  // `world`: the group the trams stand in; `wire(edge, off)`: the contact wire's height over the rail top, or null
  constructor(service, world, { wire = null } = {}) {
    Object.assign(this, { service, world, wire });
    this.group = new THREE.Group();
    this.group.name = 'tram types';
    world.add(this.group);
    this.data = new Float32Array(W * MAX * 4);
    this.tex = new THREE.DataTexture(this.data, W, MAX, THREE.RGBAFormat, THREE.FloatType);
    this.signs = matrixTexture(new THREE.DataArrayTexture(new Uint8Array(MAX * LAYER), STRIDE, BAND * 3, MAX));
    this.signUploads = 0;
    this.uniforms = { uSigns: { value: this.signs }, uRows: { value: this.tex }, uNight: { value: 0 }, uScroll: { value: 0 } };
    this.mat = material(this.uniforms);
    this.meshes = new Map();   // type -> [near, far]
    this.kinds = new Map();    // vehicle -> { type, why }
    this.rows = new Map();     // row -> its near tram's record
    this.free = Array.from({ length: MAX }, (_, i) => MAX - 1 - i);
    this.origin = [0, 0, 0];
    this.fresh = false;
    this.built = { ms: 0, most: 0, steps: 0 };
    this._f = new Float64Array(12);
    this._col = {};
    this._q = {};
  }

  static async load(world, opts) {
    const r = await patient('assets/trams/service.json');
    if (!r.ok) throw new Error(`assets/trams/service.json: ${r.status}`);
    const T = new TramTypes(r.json(), world, opts);
    await T.build();
    return T;
  }

  // every type's geometries, a section a step with the page let through between them
  async build() {
    for (const id of Object.keys(SHAPES)) {
      const L = [];
      for (const far of [false, true]) {
        const steps = buildSteps(id, far);
        for (;;) {
          const t0 = performance.now(), r = steps.next();
          if (r.done) L.push(this._mesh(id, r.value, far));
          const ms = performance.now() - t0;
          this.built.ms += ms; this.built.steps++; this.built.most = Math.max(this.built.most, ms);
          if (r.done) break;
          await new Promise((k) => setTimeout(k, 0));
        }
      }
      this.meshes.set(id, L);
    }
    console.log(`tram types: ${this.meshes.size} types built in ${this.built.steps} steps, ${this.built.ms.toFixed(0)} ms, the longest ${this.built.most.toFixed(1)} ms`);
  }

  _mesh(id, b, far) {
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(b.position, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(b.normal, 3, true));
    g.setAttribute('aCol', new THREE.BufferAttribute(b.aCol, 4, true));
    g.setAttribute('aBone', new THREE.BufferAttribute(b.aBone, 4));
    g.setAttribute('aOpen', new THREE.BufferAttribute(b.aOpen, 4));
    g.setIndex(new THREE.BufferAttribute(b.index, 1));
    const row = new THREE.InstancedBufferAttribute(new Float32Array(MAX), 1);
    row.setUsage(THREE.DynamicDrawUsage);
    g.setAttribute('aRow', row);
    g.instanceCount = 0;
    const m = new THREE.Mesh(g, this.mat);
    m.name = `${id} ${far ? 'far' : 'near'}`;
    m.frustumCulled = false; // (its trams stand wherever their rows say)
    m.visible = false;
    m.userData = { triangles: b.triangles, vertices: b.vertices };
    this.group.add(m);
    return m;
  }

  // the day's vehicles given their types (src/cityTrams.js, once a fleet)
  assign(fleet) { this.kinds = assignTypes(fleet.vehicles, this.service); }
  of(v) { return this.kinds.get(v) ?? null; }

  // a vehicle's stand-in for its model, or null where it is a T3 (or no row is free): a node with what
  // src/cityTrams.js and src/cityDrive.js read of a model, its look a row of the texture
  model(v, layout = null) {
    const kind = this.kinds.get(v);
    if (!kind?.type || !this.meshes.has(kind.type) || !this.free.length) return null;
    const node = new THREE.Group(), T = SHAPES[kind.type], b = bonesOf(T);
    const rec = { v, T, b, node, row: this.free.pop(), on: false, far: false, key: null, line: null, profile: hardware(T.id, layout) };
    node.name = `${kind.type} ${v.line}/${v.run}`;
    node.userData = { kind: 'type', tramType: kind.type, why: kind.why, rec, vehicle: v, cars: [node], run: `${v.digit ?? ''}${String(v.run).padStart(2, '0')}` };
    this.rows.set(rec.row, rec);
    return node;
  }

  // (come near, gone; its row kept with its model until `forget`)
  show(node, on) { node.userData.rec.on = on; }
  forget(node) {
    const { row } = node.userData.rec;
    if (this.rows.get(row)?.node !== node) return;
    this.rows.delete(row);
    this.free.push(row);
  }

  sign(node, line, dest, calls = []) {
    const r = node.userData.rec;
    r.line = line; r.dest = dest; r.calls = calls; r.stop = -1; r.full = true;
    // A boarding page must never replace a do-not-board instruction.
    r.passenger = !/^NENASTUPUJTE$/i.test((dest || '').trim());
    Object.assign(node.userData, { line, dest, panel: r.profile });
  }

  _display(r) {
    if (r.line == null) return;
    if (!tramMatrix) {
      if (!this.lettering) this.lettering = loadSignFont().then(() => { this.lettering = null; });
      return;
    }
    const i = nextCall(r.calls, r.distance ?? 0);
    const changed = i !== r.stop;
    if (changed) {
      r.stop = i;
      r.next = r.calls[i]?.name ?? '';
      // 15T keeps the next stop. Other equipment cycles the main interchange
      // stops in the remaining trip, excluding both the next stop and terminus.
      r.via = r.T.id === '15T' ? [] : [...new Set(r.calls.slice(i + 1, -1)
        .map((q) => q.name).filter((name) => name !== r.next && /(?:nádraží|\[[ABCDMR]+\])/iu.test(name)))];
    }
    const phase = r.via.length ? r.phase % (2 + r.via.length) : 0;
    if (!r.full && !changed && r.shown === phase) return;
    const state = { line: r.line, dest: r.dest || '', next: r.next, via: r.via, phase };
    writeSigns(this.signs.image.data, LAYER * r.row, r.profile, state, !r.full);
    r.shown = phase; r.full = false;
    this.signs.addLayerUpdate(r.row); this.signs.needsUpdate = true;
    this.signUploads++;
  }

  // before a frame's poses: the rows' origin near the camera (a float has 0.5 mm at 8 km), every row then written anew
  begin(clock = 0) {
    // The photographs constrain direction and aperture. Speed is estimated.
    this.uniforms.uScroll.value = Math.floor(clock * 16) % 160 - 80;
    if (!this.next) return;
    this.origin = this.next; this.next = null;
    this.group.position.set(...this.origin);
  }

  // a near tram where its place is (src/cityTrams.js pose): the front at `s`, `at(q)` the track there; its lamps, doors,
  // number and collector. Written only where something changed
  pose(n, s, at, looks, clock) {
    const d = n.model.userData, r = d.rec;
    if (s !== n.posed || n.R !== n.posedR || r.origin !== this.origin) {
      n.posed = s; n.posedR = n.R; r.origin = this.origin;
      if (this.wire) {
        const p = n.R.placeAt(Math.max(0, s - r.T.pantograph.head), this._q);
        n.collector = p ? this.wire(p.edge, p.off) : null;
      }
      this._place(r, s, n.typeAt ||= along(n, at), n.collector ?? 5.34);
      this.fresh = true;
    }
    r.distance = s - (n.off || 0);
    r.phase = Math.floor(clock / 2);
    const sig = signalsAt(looks.indicate, clock), door = n.doorU ?? 0;
    // The compact layout survives the last part of closing. A one-second
    // hold is an estimate. A time jump cannot keep a stale page on screen.
    if (r.passenger && r.profile.boarding && door > 0) r.lastOpen = clock;
    const compact = r.passenger && r.profile.boarding && clock >= r.lastOpen && clock - r.lastOpen < 1;
    const mode = r.profile.split ? (r.passenger && door > 0 ? 6 : 5) : compact ? 4 : r.profile.kind;
    n.indicating = !!looks.indicate;
    const bits = LIT.head + LIT.tail + (looks.braking ? LIT.brake : 0) + (sig.left ? LIT.left : 0) + (sig.right ? LIT.right : 0), key = bits + 32 * Math.round(door * 1000) + 65536 * mode;
    if (key === r.key) return;
    r.key = key;
    const o = r.row * W * 4;
    this.data[o] = bits; this.data[o + 1] = door; this.data[o + 2] = r.profile.stacked ? -r.profile.front : r.profile.front; this.data[o + 3] = mode;
    this.fresh = true;
  }

  // a tram's matrices into its row, over the rows' origin
  _place(r, s, at, wire) {
    const { T, b, node } = r, P = placeUnit(T.gear, s, at), B = gearOf(T.gear).bogies, [ox, oy, oz] = this.origin;
    P.sections.forEach((q, k) => {
      this._write(r.row, k, q.p[0] - ox, q.p[2] - oy, -q.p[1] - oz, q.yaw, q.pitch, q.roll);
      if (k === 0) { this._f.set(this._m); node.position.set(q.p[0], q.p[2], -q.p[1]); }
    });
    P.bogies.forEach((g, i) => { const p = at(g.s), q = P.sections[B[i].sec]; this._write(r.row, b.sections + i, p[0] - ox, p[2] - oy, -p[1] - oz, q.yaw + g.yaw, q.pitch, q.roll); });
    // the collector on the first section: each bone (0, y, z) and a slope in the section's frame
    const c = collectorPose(T, wire, this._col), F = this._f;
    for (const [i, [y, z, t]] of [[b.lower, c.lower], [b.upper, c.upper], [b.head, c.head]]) {
      const o = (r.row * W + 1 + 3 * i) * 4, ct = Math.cos(t), st = Math.sin(t), D = this.data;
      for (let j = 0; j < 3; j++) {
        const x0 = F[4 * j], y0 = F[4 * j + 1], z0 = F[4 * j + 2];
        // (columns: x as it is; y (0, cos, -sin); z (0, sin, cos))
        D[o + 4 * j] = x0; D[o + 4 * j + 1] = y0 * ct - z0 * st; D[o + 4 * j + 2] = y0 * st + z0 * ct; D[o + 4 * j + 3] = y0 * y + z0 * z + F[4 * j + 3];
      }
    }
    r.placed = P;
  }

  // the matrix of a pose (yaw, then pitch, then the lean: src/consist.js poseSection) as three rows
  _write(row, bone, x, y, z, yaw, pitch, roll) {
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(-pitch), sp = Math.sin(-pitch), cr = Math.cos(-roll), sr = Math.sin(-roll), m = this._m ||= new Float64Array(12);
    m[0] = cy * cr + sy * sp * sr; m[1] = -cy * sr + sy * sp * cr; m[2] = sy * cp; m[3] = x;
    m[4] = cp * sr; m[5] = cp * cr; m[6] = -sp; m[7] = y;
    m[8] = -sy * cr + cy * sp * sr; m[9] = sy * sr + cy * sp * cr; m[10] = cy * cp; m[11] = z;
    this.data.set(m, (row * W + 1 + 3 * bone) * 4);
  }

  // each frame, before it is drawn: the level of each tram by the pixels a metre takes at its nearest section, the rows
  // sent. `k`: pixels a metre 1 m away (src/cityDrive.js)
  sync(camera, k) {
    const c = camera.position, O = this.origin, lists = this._lists ||= new Map([...this.meshes].map(([id]) => [id, [[], []]]));
    if (Math.abs(c.x - O[0]) > ANCHOR || Math.abs(c.z - O[2]) > ANCHOR) this.next = [Math.round(c.x), Math.round(c.y), Math.round(c.z)];
    for (const L of lists.values()) { L[0].length = 0; L[1].length = 0; }
    for (const r of this.rows.values()) {
      if (!r.on || !r.placed) continue;
      const S = r.placed.sections, a = S[0].p, b = S[S.length - 1].p, m = S[S.length >> 1].p;
      let d2 = Infinity;
      for (const p of [a, m, b]) { const dx = p[0] - c.x, dz = -p[1] - c.z; d2 = Math.min(d2, dx * dx + dz * dz); }
      const px = k / Math.max(1, Math.sqrt(d2) - 5);
      r.far = px < (r.far ? NEAR_PX : FAR_PX);
      if (!r.far) this._display(r);
      lists.get(r.T.id)[r.far ? 1 : 0].push(r.row);
    }
    for (const [id, L] of lists) L.forEach((rows, i) => {
      const m = this.meshes.get(id)[i], A = m.geometry.attributes.aRow;
      let same = m.geometry.instanceCount === rows.length;
      for (let j = 0; j < rows.length; j++) if (A.array[j] !== rows[j]) { A.array[j] = rows[j]; same = false; }
      if (same) return;
      m.geometry.instanceCount = rows.length;
      m.visible = rows.length > 0;
      A.needsUpdate = true;
    });
    if (this.fresh) { this.fresh = false; this.tex.needsUpdate = true; }
  }

  // The windows light up and the panels dim as street lights turn on.
  night(x) { this.uniforms.uNight.value = x; }

  // what is drawn now, and the day's vehicles by type
  stats() {
    const out = { signUploads: this.signUploads, signBytes: this.signs.image.data.byteLength, draws: 0, triangles: 0, near: 0, far: 0, types: {}, day: {} };
    for (const [id, L] of this.meshes) L.forEach((m, i) => {
      const n = m.geometry.instanceCount;
      if (!n) return;
      out.draws++; out.triangles += n * m.userData.triangles; out[i ? 'far' : 'near'] += n;
      out.types[id] = (out.types[id] || 0) + n;
    });
    for (const { type } of this.kinds.values()) out.day[type ?? 'T3'] = (out.day[type ?? 'T3'] || 0) + 1;
    return out;
  }

  // F8: the types drawn, their cost, and the nearest tram's type with its reason
  text(eye) {
    const s = this.stats(), list = (o) => Object.entries(o).map(([k, n]) => `${n} ${k}`).join(', ');
    let near = null, best = Infinity;
    for (const r of this.rows.values()) { const p = r.node.position, d = r.on ? Math.hypot(p.x - eye.x, p.z - eye.z) : Infinity; if (d < best) { best = d; near = r; } }
    return `types near: ${list(s.types) || 'none'} (${s.near} near, ${s.far} far level: ${s.draws} draws, ${s.triangles} triangles); the day's: ${list(s.day)}\n` +
      (near ? `${near.node.name}: ${near.T.name}, ${near.node.userData.why}, ${near.profile.family} (${near.profile.assumed ? 'assumed by type' : 'specified'}, ${near.profile.glyphs} glyphs)\n` : '');
  }

  dispose() {
    this.group.removeFromParent();
    for (const L of this.meshes.values()) for (const m of L) m.geometry.dispose();
    this.mat.dispose();
    this.tex.dispose();
    this.signs.dispose();
    this.meshes.clear();
    this.rows.clear();
  }
}

// the track along a near tram's route, on past the route's two ends in a straight line: the longer types' last bogie may
// stand up to 0.4 m past where the route begins (src/cityTrams.js _at stops there)
function along(n, at) {
  return (q) => {
    const l = n.R.length;
    if (q >= 0 && q <= l) return at(q);
    const e = q < 0 ? 0 : l, a = at(e), b = at(q < 0 ? 1 : l - 1), t = Math.abs(q - e);
    return [a[0] + (a[0] - b[0]) * t, a[1] + (a[1] - b[1]) * t, a[2] + (a[2] - b[2]) * t, 0];
  };
}
