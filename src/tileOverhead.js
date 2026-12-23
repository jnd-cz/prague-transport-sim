// SPDX-License-Identifier: AGPL-3.0-or-later
// The overhead line on a tile (#31; the wire as a layer of the network is #1060): the contact wire over each piece of
// track, and the supports the build stood (the feature layer's catenary_pole and wall_rosette, tools/catenary.py): each
// span's two anchors with the span wire between them and a delta down to the contact wire, a bracket arm where a span
// has one anchor, as a line's world draws them (src/catenary.js), from the tile's own files alone:
// - the track's pieces (tools/tile_tracks.py): [edge, points, sides, m] with x, y, z per point;
// - the supports' records (tools/tile_features.py): `edge`, `span` (m along the edge), `side` (+1 left as the edge is
//   drawn), `lat` (m off the track), `hz` (the height the span hangs from at the support, m), `also` [[edge, span, side,
//   lat, hz], ...] for the further spans a support carries, `gz`; a catenary_node is an air node between a bridge's poles
//   (#1174): no pole, the span from it, and its `ties`, the two points the wire that holds it runs to.
// The wire hangs at the build's height where the tile's track points carry it (their `wire` value, tools/edge_wire.py,
// #1059: lower under a structure and near one), at its normal height on data without it. A span hangs from the heights
// the build gives its anchors (tools/tile_features.py hangs, #1059: SPAN_OVER over the rail, a pair's highest over
// several tracks, a pole on a slope's RISE over its foot); a span with none is not drawn: under a structure the wire
// hangs from it, and a lone anchor too far off has no arm. Not here: the zig-zag.
// A span whose track point lies in another tile is drawn there; one with an anchor in another tile shows its one
// anchor's pole here and no arm.
import * as THREE from 'three';
import { CONTACT_WIRE } from './models.js';

const DELTA_RISE = 0.45, DELTA_HALF = 1.0;
const ARM_MAX = 9;        // m: an anchor farther from its track reaches it by no arm (tools/catenary.py ARM)
const ONE_LINE = 3 * Math.PI / 180;  // a pole's arms leaving within this of each other are one arm (tools/catenary.py one_arm)
const POLE_H = 7.4;       // m: the pole's mesh
// a support's style (tools/catenary.py styles, #1234): a pole that carries a span wire is the heavier one, a bracket's
// pole (arm, centre) the lighter; a bracket arm a tube from the pole past its track, held by a stay from STAY_UP m higher
// up the pole to STAY_AT of the arm's length (src/catenary.js draws a line's own as a wire)
const LIGHT = new Set(['arm', 'centre']);
// a gate over both tracks (`gate:arch`, `gate:twin`, `gate:portal`; tools/support_fit.py): its two feet carry one span, tied
// between its legs this high over the rail (tools/tile_features.py GATE_OVER)
const GATE_OVER = { 'gate:arch': 6.05, 'gate:twin': 6.05, 'gate:portal': 5.9 };
const CURVED = 2000;      // m: a wider curve is straight for a gate's rods
const ARM_R = 0.045, STAY_R = 0.025, STAY_UP = 1.1, STAY_AT = 0.65;

let shared = null;
function materials() {
  return (shared ||= {
    wire: new THREE.LineBasicMaterial({ color: 0x222222 }),
    pole: new THREE.MeshLambertMaterial({ color: 0x4b5a4f }), poleGeo: new THREE.CylinderGeometry(0.12, 0.17, POLE_H, 6),
    lightGeo: new THREE.CylinderGeometry(0.09, 0.13, POLE_H, 6),
    tubeGeo: new THREE.CylinderGeometry(1, 1, 1, 5),
    rose: new THREE.MeshLambertMaterial({ color: 0x3a3a3a }), roseGeo: new THREE.CylinderGeometry(0.16, 0.16, 0.12, 8).rotateX(Math.PI / 2),
  });
}

// a tube's matrix: the unit tube (y from -0.5 to 0.5, radius 1) from a to b, each [x, z, y] (y north), r thick
const UP = new THREE.Vector3(0, 1, 0);
function tubeMatrix(m, a, b, r) {
  const A = new THREE.Vector3(a[0], a[1], -a[2]), B = new THREE.Vector3(b[0], b[1], -b[2]), d = B.clone().sub(A), l = d.length() || 1e-3;
  return m.compose(A.add(B).multiplyScalar(0.5), new THREE.Quaternion().setFromUnitVectors(UP, d.divideScalar(l)), new THREE.Vector3(r, l, r));
}

// the tile's pieces as lines: [{ edge, m: [metres along the edge], p: [[x, y, z]], w: [the wire's height over the rail],
// under: [[from, to] m along the edge under a structure], null on data without them }]; `fields`: a point's values in their
// order (data/tiles.json layers.tracks.fields), `roofs` whether the pieces carry the stretches (layers.tracks.roofs)
export function pieces(header, A, fields = ['x', 'y', 'z', 'tilt', 'lift'], roofs = false) {
  const [ox, oy, oz] = header.o, out = [], n5 = fields.length, iw = fields.indexOf('wire');
  let v = 0;
  for (const [edge, n, , m0, under] of header.pieces) {
    const p = [], m = [], w = [];
    for (let i = 0; i < n; i++, v += n5) {
      p.push([ox + A[v], oy + A[v + 1], oz + A[v + 2]]);
      m.push(i ? m[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]) : m0);
      w.push(iw < 0 ? CONTACT_WIRE : A[v + iw]);
    }
    out.push({ edge, m, p, w, under: roofs ? under || [] : null });
  }
  return out;
}

// the track's point at `m` m along an edge, in one of the tile's pieces: { x, y, z, hx, hy, wire, roof (whether a
// structure stands over it; undefined on data without the stretches) }, or null
export function trackAt(byEdge, edge, m) {
  for (const pc of byEdge.get(edge) || []) {
    const n = pc.m.length;
    if (m < pc.m[0] - 0.5 || m > pc.m[n - 1] + 0.5) continue;
    let i = 0;
    while (i < n - 2 && pc.m[i + 1] < m) i++;
    const a = pc.p[i], b = pc.p[i + 1], u = Math.max(0, Math.min(1, (m - pc.m[i]) / ((pc.m[i + 1] - pc.m[i]) || 1)));
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const wire = pc.w ? pc.w[i] + (pc.w[i + 1] - pc.w[i]) * u : CONTACT_WIRE;
    const roof = pc.under ? pc.under.some(([f, t]) => m >= f && m <= t) : undefined;
    return { x: a[0] + (b[0] - a[0]) * u, y: a[1] + (b[1] - a[1]) * u, z: a[2] + (b[2] - a[2]) * u, hx: (b[0] - a[0]) / l, hy: (b[1] - a[1]) / l, wire, roof };
  }
  return null;
}

// The spans of the tile's supports: Map "edge:span" -> { edge, span, L, R } with an anchor { x, y, gz, wall, lat, hz }
export function spans(supports) {
  const out = new Map();
  for (const o of supports) {
    const supply = /^(ÚD|NB) /.exec(o.label ?? '')?.[1] ?? null;
    for (const [edge, span, side, lat, hz] of [[o.edge, o.span, o.side, o.lat, o.hz], ...(o.also || [])]) {
      if (edge === undefined || span === undefined) continue;
      const key = `${edge}:${span}`;
      if (!out.has(key)) out.set(key, { edge, span, L: null, R: null });
      out.get(key)[side > 0 ? 'L' : 'R'] = { x: o.x, y: o.y, gz: o.gz ?? null, wall: o.kind === 'wall_rosette', lat, hz: hz ?? null, style: o.style ?? null,
        ...(supply && GATE_OVER[o.style] && o.ties?.[0] ? { across: o.ties[0] } : {}),
        ...(supply ? { supply, own: edge === o.edge && span === o.span } : {}),
        ...(o.kind === 'catenary_node' ? { air: true, ties: o.ties || [] } : {}) };
    }
  }
  return out;
}

// The tile's overhead line as meshes: `tracks` pieces(), `supports` the catenary_pole, wall_rosette and catenary_node
// records. `models` (src/supportModels.js, ?gfx=supports, #1234): the masts, arms, rosettes and rope ends as Prague has
// them, else the plain cones and tubes; `near` (src/nearbatch.js) has them drawn near the camera only
export function buildOverhead(tracks, supports, models = null, near = null) {
  const M = materials(), wire = [], poles = new Map(), roses = [], kit = models && new models.SupportKit();
  const V = (x, z, y) => new THREE.Vector3(x, z, -y);
  for (const pc of tracks) {
    // (a piece every second point, about 4 m; every point where the wire is lower than normal, so that it follows the
    // rails closely under a structure: src/catenary.js)
    const w = pc.w || pc.p.map(() => CONTACT_WIRE);
    for (let i = 0; i < pc.p.length - 1;) {
      let j = Math.min(pc.p.length - 1, i + 2);
      if (j > i + 1 && (w[i] < CONTACT_WIRE - 0.01 || w[j] < CONTACT_WIRE - 0.01)) j = i + 1;
      const a = pc.p[i], b = pc.p[j];
      wire.push(V(a[0], a[2] + w[i], a[1]), V(b[0], b[2] + w[j], b[1]));
      i = j;
    }
  }
  const byEdge = new Map();
  for (const pc of tracks) { if (!byEdge.has(pc.edge)) byEdge.set(pc.edge, []); byEdge.get(pc.edge).push(pc); }
  let drawn = 0, arms = 0, elsewhere = 0, under = 0;
  // (a span over several tracks is recorded once a track, tools/catenary.py cross: one wire between its two anchors,
  // at the height the build gives them all, each track's delta hung from it; it was a wire a track, a few cm apart, #1174)
  // (a gate stands once, drawn with its span rope by the tile of its foot farther west, whose record has the other's place
  // in `ties`: 13 of 81 stand across a tiles' border; without the models its feet are two poles)
  const gate = (a) => kit && a && a.hz !== null && GATE_OVER[a.style] !== undefined;
  let gates = 0;
  if (kit) for (const o of supports) {
    const [x, y] = o.ties?.[0] ?? [];
    if (!gate(o) || x === undefined || (x - o.x || y - o.y) < 0) continue;
    const z = o.gz ?? o.hz - GATE_OVER[o.style];
    kit.gateSpan(o.style.slice(5), V(o.x, z, o.y), V(x, z, y), o.hz, GATE_OVER[o.style]);
    gates++;
    if (o.style !== 'gate:portal') {
      // (each track's feeder line over the arches, to the next one the build names: tools/tile_features.py gate_lines)
      const over = GATE_OVER[o.style], p = kit.linePoints(V(o.x, z, o.y), V(x, z, y), o.hz, over), n = o.ties[1];
      kit.lineSeat(p);
      if (n) kit.gateLines(p, kit.linePoints(V(n[0], 0, n[1]), V(n[2], 0, n[3]), n[4], over));
    }
  }
  // (across the wire at a gate, to the outer side of the curve there; on the straight, R over CURVED m, to the west: both
  // tracks' rods lie to one side)
  const outward = (sp, t) => {
    const p = trackAt(byEdge, sp.edge, sp.span - 12) || t, q = trackAt(byEdge, sp.edge, sp.span + 12) || t, turn = p.hx * q.hy - p.hy * q.hx;
    const s = Math.abs(turn) > 24 / CURVED ? Math.sign(turn) : -(Math.sign(t.hy) || Math.sign(-t.hx));
    return V(t.hy * s, 0, -t.hx * s);
  };
  // (a support DPP numbers as a section insulator's, ÚD, or a feeding point's, NB: the wires of the span or the arm that its
  // record names first get the equipment, those it holds besides do not)
  const fed = new Map(), tie = (s) => {
    const over = GATE_OVER[s.style], z = s.gz ?? s.hz - over, [x, y] = s.across ?? [s.x, s.y];
    return kit.ties(s.style.slice(5), V(s.x, z, s.y), V(x, z, y), s.hz, over).p;
  };
  const feed = (a, rope, t, zw, at, over, end = null, sag = 0) => {
    if (!kit || !a?.supply) return;
    const k = `${a.x},${a.y}|${rope}`;
    if (!fed.has(k)) fed.set(k, { a, at, over, end, sag, own: false, wires: [] });
    const f = fed.get(k);
    f.own ||= a.own; f.wires.push({ at: V(t.x, zw, t.y), hx: t.hx, hz: -t.hy });
  };
  const deltas = [], wireKey = (p) => `${p.x.toFixed(1)},${p.z.toFixed(1)}`;
  const strung = new Set(), tied = new Set(), rosed = new Set(), lone = new Map();
  for (const sp of spans(supports).values()) {
    const t = trackAt(byEdge, sp.edge, sp.span);
    if (!t) { elsewhere++; continue; }
    const anchors = [sp.L, sp.R].filter((a) => a && a.hz !== null);
    if (!anchors.length) { under++; continue; } // (no span here: under a structure, or no arm reaches)
    const pair = sp.L && sp.R ? [`${sp.L.x},${sp.L.y}`, `${sp.R.x},${sp.R.y}`].sort().join('|') : null, zw = t.z + t.wire;
    for (const a of anchors) {
      if (a.wall) {
        const k = `${a.x},${a.y},${a.hz}`;
        if (!rosed.has(k)) {
          rosed.add(k); roses.push([a.x, a.hz, a.y]);
          const to = sp.L && sp.R ? (a === sp.L ? sp.R : sp.L) : t;
          // (on its wall: the record has no wall, and the track's square lies nearer it than the rope does, 1.2 against
          // 3.6 degrees at the median of the 2,150 with a building's wall within 1 m, #1234)
          const sg = (to.x - a.x) * -t.hy + (to.y - a.y) * t.hx < 0 ? -1 : 1;
          kit?.rosette(V(a.x, a.hz, a.y), V(-t.hy * sg, 0, t.hx * sg));
        }
        continue;
      }
      if (a.air) {
        // (an air node: the wire that holds it, from the pole or node before it to the one after it, at the span's
        // height; once a node, however many spans it carries)
        const k = `${a.x},${a.y}`;
        if (!tied.has(k)) { tied.add(k); for (const [x, y] of a.ties) wire.push(V(a.x, a.hz, a.y), V(x, a.hz, y)); }
        continue;
      }
      if (gate(a)) continue;
      // (a pole from its foot to 0.4 m over the span, however low it stands; one pole a place, the tallest asked of it)
      const k = `${a.x},${a.y}`, zg = a.gz ?? t.z;
      poles.set(k, { x: a.x, y: a.y, zg, top: Math.max(poles.get(k)?.top ?? -Infinity, a.hz + 0.4), light: LIGHT.has(a.style) });
    }
    let a = sp.L, b = sp.R;
    if (gate(a ?? b)) { a ??= b; b ??= a; }
    if (!a || !b) {
      // a bracket arm, drawn below with the pole's others on its line; none from a far one, whose span's other anchor
      // stands in another tile (the build gives a lone far anchor no height)
      const side = a ? 1 : -1;
      a = a || b;
      if (a.lat > ARM_MAX) continue;
      const k = `${a.x},${a.y}`;
      if (!lone.has(k)) lone.set(k, []);
      lone.get(k).push({ a, t, side, zw, th: Math.atan2(t.y - a.y, t.x - a.x), d: Math.hypot(t.x - a.x, t.y - a.y) });
      continue;
    }
    const za = a.hz ?? b.hz, zb = b.hz ?? za;
    if (!gate(a) && (!pair || !strung.has(pair))) { wire.push(V(a.x, za, a.y), V(b.x, zb, b.y)); if (pair) strung.add(pair); kit?.span(V(a.x, za, a.y), V(b.x, zb, b.y), a.air, b.air); }
    for (const s of a === b ? [a] : [a, b]) if (!s.wall && !s.air) feed(s, pair ?? 'gate', t, zw, gate(s) ? tie(s) : V(s.x, s.hz ?? za, s.y), s.hz ?? za,
      ...(gate(s) ? [null, models.gateSag(s.style.slice(5))] : [s === a ? V(b.x, zb, b.y) : V(a.x, za, a.y)]));
    if (gate(a)) { kit.gateHang(a.style.slice(5), V(t.x, zw, t.y), a.hz, V(t.hx, 0, t.hy), outward(sp, t)); drawn++; continue; }
    // the delta under the span over this track: a hanger down to DELTA_RISE over the wire, two legs fore and aft
    const la = Math.hypot(t.x - a.x, t.y - a.y), lb = Math.hypot(t.x - b.x, t.y - b.y), u = la / ((la + lb) || 1);
    const zs = za + (zb - za) * u, tz = Math.min(zw + DELTA_RISE, (zs + zw) / 2), apex = V(t.x, tz, t.y);
    deltas.push([wireKey(V(t.x, zw, t.y)), V(t.x, zs, t.y), apex, ...[-1, 1].map((k) => V(t.x + k * DELTA_HALF * t.hx, zw, t.y + k * DELTA_HALF * t.hy))]);
    drawn++;
  }
  // a pole's bracket arms on one line are one arm (tools/catenary.py one_arm puts a nearer track's arm on the farther
  // one's line): from the pole to 0.8 m past its farthest track at the highest of their heights, each track's delta hung
  // from it; it was an arm a track, each at its own height and ending past its own track, two arms seen (#1332). The arm
  // a tube with its stay (#1234); the pole up to the stay's top.
  const tubes = [];
  for (const [k, all] of lone.entries()) {
    const groups = [];
    for (const l of all) {
      const g = groups.find((g) => Math.abs(((l.th - g[0].th) % (2 * Math.PI) + 3 * Math.PI) % (2 * Math.PI) - Math.PI) <= ONE_LINE);
      if (g) g.push(l); else groups.push([l]);
    }
    for (const g of groups) {
      const far = g.reduce((p, l) => (l.d > p.d ? l : p)), a = far.a, t = far.t, s = far.side;
      const za = Math.max(...g.map((l) => l.a.hz)), zb = za - 0.25;
      const bx = t.x - t.hy * -s * 0.8, by = t.y + t.hx * -s * 0.8, L = Math.hypot(bx - a.x, by - a.y) || 1;
      const p = poles.get(k);
      if (kit) {
        const wires = g.map((l) => ({ at: V(l.t.x, l.zw, l.t.y), hx: l.t.hx, hz: -l.t.hy })), pole = V(a.x, za, a.y);
        const top = kit.bracket(pole, V(bx, za, by), wires), y = kit.armY(pole, wires);
        for (const l of g) feed(l.a, `arm${groups.indexOf(g)}`, l.t, l.zw, pole.clone().setY(y), y);
        if (p) p.top = Math.max(p.top, top);
        arms++; drawn += g.length;
        continue;
      }
      tubes.push([[a.x, za, a.y], [bx, zb, by], ARM_R],
        [[a.x, za + STAY_UP, a.y], [a.x + (bx - a.x) * STAY_AT, za + (zb - za) * STAY_AT, a.y + (by - a.y) * STAY_AT], STAY_R]);
      if (p) p.top = Math.max(p.top, za + STAY_UP + 0.2);
      arms++;
      for (const l of g) {
        const u = Math.min(1, l.d / L), zs = za + (zb - za) * u, tz = Math.min(l.zw + DELTA_RISE, (zs + l.zw) / 2), apex = V(l.t.x, tz, l.t.y);
        wire.push(V(l.t.x, zs, l.t.y), apex);
        for (const k of [-1, 1]) wire.push(apex, V(l.t.x + k * DELTA_HALF * l.t.hx, l.zw, l.t.y + k * DELTA_HALF * l.t.hy));
        drawn++;
      }
    }
  }
  const out = [], supply = { 'ÚD': 0, NB: 0 }, done = new Set();
  if (kit) {
    for (const f of fed.values()) {
      if (!f.own) continue;
      // (one insulator a wire: a span may have a ÚD at both its ends)
      const wires = f.wires.filter((w) => { const k = f.a.supply + wireKey(w.at); return !done.has(k) && done.add(k); });
      if (!wires.length) continue;
      kit.supply(f.a.supply, f.at, gate(f.a) ? null : V(f.a.x, f.a.gz ?? poles.get(`${f.a.x},${f.a.y}`)?.zg ?? f.over - 6.74, f.a.y), wires, f.over, f.end, f.sag);
      supply[f.a.supply]++;
    }
    for (const p of poles.values()) kit.mast(p.light ? 'three-step-light' : 'three-step', V(p.x, p.zg, p.y), kit.mastHeight(p.top - p.zg));
    wire.push(...kit.ropes);
    out.push(...kit.meshes({ near }));
  }
  // (a section insulator hangs by its own V: the span's hanger ends at its hook)
  const hook = kit && models.DIM.hook;
  for (const [k, top, apex, p, q] of deltas) {
    if (done.has(`ÚD${k}`)) wire.push(top, apex.clone().setY(p.y + hook)); else wire.push(top, apex, apex, p, apex, q);
  }
  if (wire.length) {
    const lines = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(wire), M.wire);
    lines.userData.own = true;
    out.push(lines);
  }
  const m = new THREE.Matrix4();
  if (!kit) for (const light of [false, true]) {
    const ps = [...poles.values()].filter((p) => p.light === light);
    if (!ps.length) continue;
    const mesh = new THREE.InstancedMesh(light ? M.lightGeo : M.poleGeo, M.pole, ps.length);
    ps.forEach((p, i) => { const h = Math.max(3, p.top - p.zg); m.makeScale(1, h / POLE_H, 1).setPosition(p.x, p.zg + h / 2, -p.y); mesh.setMatrixAt(i, m); });
    out.push(mesh);
  }
  if (tubes.length) {
    const mesh = new THREE.InstancedMesh(M.tubeGeo, M.pole, tubes.length);
    tubes.forEach(([a, b, r], i) => mesh.setMatrixAt(i, tubeMatrix(m, a, b, r)));
    out.push(mesh);
  }
  if (roses.length && !kit) {
    const mesh = new THREE.InstancedMesh(M.roseGeo, M.rose, roses.length);
    roses.forEach(([x, h, y], i) => { m.makeTranslation(x, h, -y); mesh.setMatrixAt(i, m); });
    out.push(mesh);
  }
  // (each mesh's sphere over what it draws, so that a tile's overhead behind the camera is not drawn)
  for (const o of out) { o.userData.part = 'catenary'; if (o.isInstancedMesh) { if (o.userData.total === undefined) o.computeBoundingSphere(); } else o.geometry.computeBoundingSphere(); }
  return { meshes: out, spans: drawn, arms, poles: poles.size, gates, insulators: supply['ÚD'], feeds: supply.NB, light: [...poles.values()].filter((p) => p.light).length, tubes: tubes.length, rosettes: roses.length, elsewhere, under };
}
