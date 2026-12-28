// SPDX-License-Identifier: AGPL-3.0-or-later
// The overhead line on a tile (#31; the wire as a layer of the network is #1060): the contact wire over each piece of
// track, and the supports the build stood (the feature layer's catenary_pole and wall_rosette, tools/catenary.py): each
// span's two anchors with the span wire between them and a delta down to the contact wire, a bracket arm where a span
// has one anchor, as a line's world draws them (src/catenary.js), from the tile's own files alone:
// - the track's pieces (tools/tile_tracks.py): [edge, points, sides, m] with x, y, z per point;
// - the supports' records (tools/tile_features.py): `edge`, `span` (m along the edge), `side` (+1 left as the edge is
//   drawn), `lat` (m off the track), `hz` (the height the span hangs from at the support, m), `also` [[edge, span, side,
//   lat, hz], ...] for the further spans a support carries, `gz`; a catenary_node is an air node between two poles, a
//   bridge's (#1174) or a street's (#1234): no pole, the span from it, and its `ties`, the two points the wire that holds it runs to.
// The wire hangs at the build's height where the tile's track points carry it (their `wire` value, tools/edge_wire.py,
// #1059: lower under a structure and near one), at its normal height on data without it. A span hangs from the heights
// the build gives its anchors (tools/tile_features.py hangs, #1059: SPAN_OVER over the rail, a pair's highest over
// several tracks, a pole on a slope's RISE over its foot); a span with none is not drawn: under a structure the wire
// hangs from it, and a lone anchor too far off has no arm. Not here: the zig-zag.
// A junction's web (#1234, tools/overhead_webs.py) is ropes read on orthophotos, each a `catenary_rope` record with its
// points at the build's heights (`p`), the wires it holds (`hung`: [the point's number, edge, m, the wire's height, the
// way it runs x, y]) and what its ends are (`tied`); its supports have the height they are tied at (`rope`).
// A span whose track point lies in another tile is drawn there; one with an anchor in another tile shows its one
// anchor's pole here and no arm.
import * as THREE from 'three';
import { CONTACT_WIRE } from './models.js';

// how a wire hangs from a span's rope (the maintainer's photo at Nákladové nádraží Žižkov, docs/research/overhead-supports.md
// "The span's rope", #1234): by a flat V along the wire, DELTA_RISE high and DELTA_HALF each way, the rope on its top. So the
// rope slopes from its anchors down to its wires, ROPE_SLOPE at most (nearer a mast a hanger is left between the two), and
// is never less than ROPE_LEAST over a wire
export const DELTA_RISE = 0.30;
const DELTA_HALF = 1.5, ROPE_SLOPE = 0.3, ROPE_LEAST = 0.12;
const ARM_OVER = 0.55;    // m: a plain bracket's foot over its highest wire
const ARM_MAX = 9;        // m: an anchor farther from its track reaches it by no arm (tools/catenary.py ARM)
const ONE_LINE = 3 * Math.PI / 180;  // a pole's arms leaving within this of each other are one arm (tools/catenary.py one_arm)
const SPAN_OVER = 6.74;   // m over the rail a span is tied to its supports (tools/tile_features.py)
const POLE_H = 7.4;       // m: the pole's mesh
const SUNK = 4.7;         // m: a pole whose rope is tied lower than this over its foot stands on ground 2 m or more over its track
const TIE_NEAR = 0.1;     // m: a node's tie lies this near the support it names (rounded apart: 0.7 cm at most, the next one 6 m off, #1234)
const POLE_LEAST = 0.9;   // m out of the ground, a mast sunk in ground as high as its rope: on a wall's top, by its shadow (#1234)
// a support's style (tools/catenary.py styles, #1234): a pole that carries a span wire is the heavier one, a bracket's
// pole (arm, centre) the lighter; a bracket arm a tube from the pole past its track, held by a stay from STAY_UP m higher
// up the pole to STAY_AT of the arm's length (src/catenary.js draws a line's own as a wire)
const LIGHT = new Set(['arm', 'centre']);
const ARM_R = 0.045, STAY_R = 0.025, STAY_UP = 1.1, STAY_AT = 0.65;

let shared = null;
function materials() {
  return (shared ||= {
    wire: new THREE.LineBasicMaterial({ color: 0x222222 }),
    painted: new THREE.MeshLambertMaterial(),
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
    let i = 0, j = n - 2;   // (the piece's first stretch that ends at m or past it, its last one at most)
    while (i < j) { const k = (i + j) >> 1; if (pc.m[k + 1] < m) i = k + 1; else j = k; }
    const a = pc.p[i], b = pc.p[i + 1], u = Math.max(0, Math.min(1, (m - pc.m[i]) / ((pc.m[i + 1] - pc.m[i]) || 1)));
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const wire = pc.w ? pc.w[i] + (pc.w[i + 1] - pc.w[i]) * u : CONTACT_WIRE;
    const roof = pc.under ? pc.under.some(([f, t]) => m >= f && m <= t) : undefined;
    return { x: a[0] + (b[0] - a[0]) * u, y: a[1] + (b[1] - a[1]) * u, z: a[2] + (b[2] - a[2]) * u, hx: (b[0] - a[0]) / l, hy: (b[1] - a[1]) / l, wire, roof };
  }
  return null;
}

// The spans of the tile's supports: Map "edge:span" -> { edge, span, L, R } with an anchor { x, y, gz, wall, lat, hz, rec (the
// record), own (whether the record names this span first) }
export function spans(supports) {
  const out = new Map();
  for (const o of supports) {
    for (const [edge, span, side, lat, hz] of [[o.edge, o.span, o.side, o.lat, o.hz], ...(o.also || [])]) {
      if (edge === undefined || span === undefined) continue;
      const key = `${edge}:${span}`;
      if (!out.has(key)) out.set(key, { edge, span, L: null, R: null });
      out.get(key)[side > 0 ? 'L' : 'R'] = { x: o.x, y: o.y, gz: o.gz ?? null, wall: o.kind === 'wall_rosette', lat, hz: hz ?? null, style: o.style ?? null, rec: o, own: edge === o.edge && span === o.span,
        ...(o.kind === 'catenary_node' ? { air: true, ties: o.ties || [] } : {}) };
    }
  }
  return out;
}

// The heights of a span's rope over its wires: tied `za` and `zb` high at its ends, `L` m apart, `hangs` [{ d (m from the
// first end), w (the wire's height) }] in the order of `d`. A rope pulled tight with weights on it bends upwards only, so
// it is the lower hull of the heights asked: one wire higher than its neighbours has it less than DELTA_RISE over it.
// Where that is under ROPE_LEAST the rope lies as high as one tied to that wire alone does (the highest of ropes that
// bend upwards does so too). Only a wire over the straight line between the ends would bend it downwards
export function ropeHeights(L, za, zb, hangs) {
  const want = hangs.map(({ d, w }) => Math.max(w + DELTA_RISE, za - ROPE_SLOPE * d, zb - ROPE_SLOPE * (L - d)));
  const on = (P, d) => { let i = 1; while (i < P.length - 1 && P[i][0] < d) i++; const [a, b] = [P[i - 1], P[i]]; return a[1] + (b[1] - a[1]) * (d - a[0]) / ((b[0] - a[0]) || 1); };
  const hull = [];
  for (const p of [[0, za], ...hangs.map((h, i) => [h.d, want[i]]), [L, zb]]) {
    while (hull.length > 1) {
      const [a, b] = hull.slice(-2);
      if ((b[1] - a[1]) * (p[0] - a[0]) < (p[1] - a[1]) * (b[0] - a[0])) break;
      hull.pop();
    }
    hull.push(p);
  }
  const low = hangs.filter(({ d, w }) => on(hull, d) < w + ROPE_LEAST).map(({ d, w }) => [[0, za], [d, w + ROPE_LEAST], [L, zb]]);
  return hangs.map(({ d }) => Math.max(on(hull, d), ...low.map((P) => on(P, d))));
}

// The tile's overhead line as meshes: `tracks` pieces(), `supports` the catenary_pole, wall_rosette and catenary_node
// records. The result's `ropes`: each rope and arm drawn, { P (its points, the world's), bent (whether it runs to a wire
// it does not cross) }, for what hangs from them (src/tileObjects.js ropeOver) and F8. `models` (src/supportModels.js,
// ?gfx=supports, #1234): the masts, arms, rosettes and rope ends as Prague has them, else the plain cones and tubes;
// `near` (src/nearbatch.js) has them drawn near the camera only; `paints` a mast's colour by its place where it carries a
// lamp of another (src/lampModels.js); `webs`: the junctions' ropes, the catenary_rope records
export function buildOverhead(tracks, supports, models = null, near = null, paints = null, webs = [], paintPlain = false, replacesShaft = null) {
  const M = materials(), wire = [], poles = new Map(), roses = [], kit = models && new models.SupportKit();
  const V = (x, z, y) => new THREE.Vector3(x, z, -y);
  const byEdge = new Map();   // (the wire as drawn, so that what holds it ends on it)
  for (const pc of tracks) {
    // (a piece every second point, about 4 m; every point where the wire is lower than normal, so that it follows the
    // rails closely under a structure: src/catenary.js)
    const w = pc.w || pc.p.map(() => CONTACT_WIRE), line = { edge: pc.edge, m: [pc.m[0]], p: [pc.p[0]], w: [w[0]] };
    for (let i = 0; i < pc.p.length - 1;) {
      let j = Math.min(pc.p.length - 1, i + 2);
      if (j > i + 1 && (w[i] < CONTACT_WIRE - 0.01 || w[j] < CONTACT_WIRE - 0.01)) j = i + 1;
      const a = pc.p[i], b = pc.p[j];
      wire.push(V(a[0], a[2] + w[i], a[1]), V(b[0], b[2] + w[j], b[1]));
      line.m.push(pc.m[j]); line.p.push(b); line.w.push(w[j]);
      i = j;
    }
    if (!byEdge.has(pc.edge)) byEdge.set(pc.edge, []);
    byEdge.get(pc.edge).push(line);
  }
  // the contact wire at `m` along an edge: { at (the world's place), hx, hz (the way it runs), on(d) (the place d m on) }
  const wireAt = (edge, m, t = trackAt(byEdge, edge, m)) => {
    const V3 = (q) => V(q.x, q.z + q.wire, q.y), at = V3(t);
    // (no farther than the piece goes: past its end the wire is another edge's, or another tile's)
    const on = (d) => { for (const f of [1, 0.75, 0.5, 0.25]) { const q = trackAt(byEdge, edge, m + f * d); if (q) return V3(q); } return at.clone(); };
    return { at, hx: t.hx, hz: -t.hy, on };
  };
  // where a rope or an arm from a to b crosses the wire of the span `sp`, seen from above: { d (m from a), wire }, or null
  // where it runs along it or passes more than 8 m from the span's own place
  const crossing = (sp, a, b) => {
    const L = Math.hypot(b.x - a.x, b.y - a.y) || 1, ux = (b.x - a.x) / L, uy = (b.y - a.y) / L;
    let m = sp.span, t = trackAt(byEdge, sp.edge, m);
    for (let k = 0; k < 4 && t; k++) {
      const n = t.hx * uy - t.hy * ux, s = Math.abs(n) < 0.3 ? NaN : -((t.x - a.x) * uy - (t.y - a.y) * ux) / n;
      if (!(Math.abs(m + s - sp.span) <= 8)) return null;
      if (Math.abs(s) < 1e-4) break;
      t = trackAt(byEdge, sp.edge, m += s);
    }
    const d = t ? (t.x - a.x) * ux + (t.y - a.y) * uy : -1;
    return d > 0.3 && d < L - 0.05 ? { d, wire: wireAt(sp.edge, m, t) } : null;
  };
  let drawn = 0, arms = 0, elsewhere = 0, under = 0;
  // (a span over several tracks is recorded once a track, tools/catenary.py cross: one wire between its two anchors,
  // at the height the build gives them all, each track's delta hung from it; it was a wire a track, a few cm apart, #1174)
  // (a gate, #1234: with the models one piece, src/supportModels.js drawGates; without them its feet are two poles)
  const gate = (a) => !!kit?.isGate(a), gates = kit ? kit.drawGates(supports) : 0;
  const deltas = [], ropes = new Map(), lines = kit ? kit.lines : [];
  let bent = 0;
  const tied = new Set(), rosed = new Set(), lone = new Map();
  // the wires that hold an air node, to the pole or node on either side: each once, though two nodes tied to each other both
  // record it, straight from the height the one is tied at to the other's (#1234; it was level at each node's own height,
  // two wires between two nodes of a bridge that climbs). An end in another tile has no height here: its wire goes on at the
  // slope of the node's other one (within 3 cm of its pole at 6 of the 8 such ends), level where that has none either
  const tiedAt = (o) => Math.max(...[o?.hz, o?.rope, ...(o?.also || []).map((s) => s[4])].filter(Number.isFinite));
  const hold = (a) => {
    const z = tiedAt(a.rec), ends = a.ties.map(([x, y]) => {
      const o = supports.find((s) => Math.abs(s.x - x) < TIE_NEAR && Math.abs(s.y - y) < TIE_NEAR) ?? { x, y }, zo = tiedAt(o), d = Math.hypot(o.x - a.x, o.y - a.y);
      return { o, d, zo, rise: Number.isFinite(zo) && d > 0 ? (zo - z) / d : null };
    });
    const on = -(ends.find((e) => e.rise !== null)?.rise ?? 0);
    for (const { o, d, zo } of ends) {
      const k = [`${a.x},${a.y}`, `${o.x},${o.y}`].sort().join('|');
      if (!tied.has(k)) { tied.add(k); wire.push(V(a.x, z, a.y), V(o.x, Number.isFinite(zo) ? zo : z + on * d, o.y)); }
    }
  };
  for (const sp of spans(supports).values()) {
    const t = trackAt(byEdge, sp.edge, sp.span);
    if (!t) {
      elsewhere++;
      // (a track of another tile under this rope: the rope comes down to its wire here too, so that both tiles draw one)
      if (sp.L && sp.R && sp.L.hz !== null && sp.R.hz !== null) {
        const k = [`${sp.L.x},${sp.L.y}`, `${sp.R.x},${sp.R.y}`].sort().join('|');
        if (!ropes.has(k)) ropes.set(k, { a: sp.L, b: sp.R, hangs: [] });
        const r = ropes.get(k), L = Math.hypot(r.b.x - r.a.x, r.b.y - r.a.y), [p, q] = r.a.x === sp.L.x && r.a.y === sp.L.y ? [sp.L.lat, sp.R.lat] : [sp.R.lat, sp.L.lat];
        if (p + q > 0) r.hangs.push({ d: L * p / (p + q), w: Math.max(sp.L.hz, sp.R.hz) - SPAN_OVER + CONTACT_WIRE });
      }
      continue;
    }
    const anchors = [sp.L, sp.R].filter((a) => a && a.hz !== null);
    if (!anchors.length) { under++; continue; } // (no span here: under a structure, or no arm reaches)
    const pair = sp.L && sp.R ? [`${sp.L.x},${sp.L.y}`, `${sp.R.x},${sp.R.y}`].sort().join('|') : null;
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
      if (a.air) { hold(a); continue; }
      if (gate(a)) continue;
      // (a pole from its foot to 0.4 m over the span, however low it stands; one pole a place, the tallest asked of it)
      const k = `${a.x},${a.y}`, zg = a.gz ?? t.z;
      poles.set(k, { x: a.x, y: a.y, zg, tie: Math.max(poles.get(k)?.tie ?? -Infinity, a.hz - zg), top: Math.max(poles.get(k)?.top ?? -Infinity, a.hz + 0.4), light: LIGHT.has(a.style) });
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
      lone.get(k).push({ a, t, sp, side, zw: t.z + t.wire, th: Math.atan2(t.y - a.y, t.x - a.x), d: Math.hypot(t.x - a.x, t.y - a.y) });
      continue;
    }
    if (gate(a)) {
      kit.gateWire(a, b, pair, wireAt(sp.edge, sp.span), t, (d) => trackAt(byEdge, sp.edge, sp.span + d));
      drawn++;
      continue;
    }
    if (!ropes.has(pair)) ropes.set(pair, { a, b, hangs: [] });
    const r = ropes.get(pair), c = crossing(sp, r.a, r.b), its = c?.wire ?? wireAt(sp.edge, sp.span, t);
    if (!c) bent++;
    r.hangs.push({ bent: !c, d: c?.d ?? Math.hypot(t.x - r.a.x, t.y - r.a.y), w: its.at.y, wire: its });
  }
  // each rope once, from its anchor over its wires to the other: at a wire on the V that takes it, or on a hanger to it
  for (const [pair, { a, b, hangs }] of ropes) {
    if (!hangs.some((h) => h.wire)) continue;
    hangs.sort((p, q) => p.d - q.d);
    const za = a.hz ?? b.hz, zb = b.hz ?? za, A = V(a.x, za, a.y), B = V(b.x, zb, b.y), L = Math.hypot(b.x - a.x, b.y - a.y);
    const ys = ropeHeights(L, za, zb, hangs), at = (h, y) => (h.wire ? h.wire.at.clone().setY(y) : A.clone().lerp(B, h.d / L).setY(y));
    const P = [A, ...hangs.map((h, i) => at(h, ys[i])), B];
    for (let i = 1; i < P.length; i++) wire.push(P[i - 1], P[i]);
    lines.push({ P, bent: hangs.some((h) => h.bent) });
    kit?.span(P, a.air, b.air);
    const line = [[0, za], ...hangs.map((h, i) => [h.d, ys[i]]), [L, zb]], back = line.map(([d, y]) => [L - d, y]).reverse();
    hangs.forEach((h, i) => {
      if (!h.wire) return;
      if (!a.wall && !a.air) kit?.feed(a, pair, h.wire, A, line, B);
      if (!b.wall && !b.air) kit?.feed(b, pair, h.wire, B, back, A);
      deltas.push([h.wire, P[i + 1]]);
      drawn++;
    });
  }
  // the junctions' webs: each rope through its points, from its wires a V as from a span's
  const place = (x, y) => `${Math.round(x * 5)},${Math.round(y * 5)}`, stands = new Map(supports.map((o) => [place(o.x, o.y), o]));
  const facing = new Map(), feeds = new Map();
  for (const o of supports) {
    if ((o.rope ?? null) === null) continue;
    if (o.kind === 'wall_rosette') { roses.push([o.x, o.rope, o.y]); continue; }
    const k = `${o.x},${o.y}`, zg = o.gz ?? o.rope - SPAN_OVER;
    poles.set(k, { x: o.x, y: o.y, zg, tie: Math.max(poles.get(k)?.tie ?? -Infinity, o.rope - zg), top: Math.max(poles.get(k)?.top ?? -Infinity, o.rope + 0.4), light: false });
  }
  for (const o of webs) {
    const P = [];
    for (let i = 0; i < (o.p?.length ?? 0); i += 3) P.push(V(o.p[i], o.p[i + 2], o.p[i + 1]));
    if (P.length < 2) continue;
    for (let i = 1; i < P.length; i++) wire.push(P[i - 1], P[i]);
    lines.push({ P });
    const held = o.hung.map(([i, edge, m, z, hx, hy]) => {
      const t = trackAt(byEdge, edge, m), at = V(o.p[3 * i], z, o.p[3 * i + 1]);
      return [t ? wireAt(edge, m, t) : { at, hx, hz: -hy, on: (d) => at.clone().add(new THREE.Vector3(hx * d, 0, -hy * d)) }, P[i]];
    });
    for (const h of held) { deltas.push(h); drawn++; }
    if (!kit) continue;
    // (tied by an insulated end to a pole or a wall; a knot and a wire's own holder have none)
    const fast = o.tied.map((t) => t === 'pole' || t === 'wall');
    kit.span(P, !fast[0], !fast[1]);
    for (const [q, tied] of [[P, o.tied[0]], [[...P].reverse(), o.tied[1]]]) {
      const k = place(q[0].x, -q[0].z);
      if (tied === 'wall') {
        if (!facing.has(k)) facing.set(k, { at: q[0], out: new THREE.Vector3() });
        facing.get(k).out.add(q[1].clone().sub(q[0]).setY(0).normalize());
      }
      // (a feeding point's or an insulator's pole has them on one of its ropes, the one over the most wires; one that
      // carries a span too has them there)
      if (tied === 'pole' && stands.has(k) && stands.get(k).edge === undefined && held.length > (feeds.get(k)?.held.length ?? 0)) feeds.set(k, { a: stands.get(k), id: o.id, q, held });
    }
  }
  for (const { at, out } of facing.values()) kit.rosette(at, out);   // (its ropes' middle: they fan out from its wall)
  for (const { a, id, q, held } of feeds.values()) {
    const line = q.map((v) => [Math.hypot(v.x - q[0].x, v.z - q[0].z), v.y]);
    for (const [w] of held) kit.feed({ x: a.x, y: a.y, gz: a.gz ?? null, rec: a, own: true, hz: a.rope }, id, w, q[0], line, q[q.length - 1]);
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
      const hz = Math.max(...g.map((l) => l.a.hz)), za = kit ? hz : Math.min(hz, Math.max(...g.map((l) => l.zw)) + ARM_OVER), zb = za - 0.25;
      const bx = t.x - t.hy * -s * 0.8, by = t.y + t.hx * -s * 0.8, L = Math.hypot(bx - a.x, by - a.y) || 1;
      // (each wire where the arm crosses it)
      const over = g.map((l) => { const c = crossing(l.sp, a, { x: bx, y: by }); return c ?? { d: l.d, wire: wireAt(l.sp.edge, l.sp.span, l.t) }; });
      const p = poles.get(k);
      if (kit) {
        const wires = over.map((c) => c.wire), pole = V(a.x, za, a.y);
        const top = kit.bracket(pole, V(bx, za, by), wires), y = kit.armY(pole, wires);
        lines.push({ P: [pole.clone().setY(y), V(bx, y, by)] });
        g.forEach((l, i) => kit.feed(l.a, `arm${groups.indexOf(g)}`, wires[i], pole.clone().setY(y), [[0, y]]));
        if (p) p.top = Math.max(p.top, top);
        arms++; drawn += g.length;
        continue;
      }
      lines.push({ P: [V(a.x, za, a.y), V(bx, zb, by)] });
      tubes.push([[a.x, za, a.y], [bx, zb, by], ARM_R],
        [[a.x, za + STAY_UP, a.y], [a.x + (bx - a.x) * STAY_AT, za + (zb - za) * STAY_AT, a.y + (by - a.y) * STAY_AT], STAY_R]);
      if (p) p.top = Math.max(p.top, za + STAY_UP + 0.2);
      arms++;
      for (const { d, wire: w } of over) {
        const top = V(a.x, za, a.y).lerp(V(bx, zb, by), Math.min(1, d / L));
        deltas.push([w, top]);
        drawn++;
      }
    }
  }
  const out = [];
  // A bridge support can lie just over a tile edge from its span. Keep its recorded
  // foot and tie if this tile draws that shaft, even when it has no segment of that track.
  if (replacesShaft) for (const { kind, style, x, y, gz, hz } of supports) {
    if (kind !== 'catenary_pole' || style !== 'span' || !Number.isFinite(gz) || !Number.isFinite(hz)) continue;
    const k = `${x},${y}`;
    if (poles.has(k)) continue;
    const p = { x, y, zg: gz, tie: hz - gz, top: hz + 0.4, light: false };
    if (replacesShaft(p)) poles.set(k, p);
  }
  // A tailored bridge shaft stands on the same foot. Keep the pole in all wire work and
  // in the lamp anchor map. Only the plain or stepped shaft itself is replaced.
  const standard = replacesShaft ? [...poles.values()].filter((p) => {
    if (!replacesShaft(p)) return true;
    p.stood = Math.max(POLE_LEAST, p.top - p.zg);
    return false;
  }) : null;
  let supply = null;
  if (kit) {
    supply = kit.supplies(poles);
    for (const p of standard ?? poles.values()) p.stood = kit.stand(p.light ? 'three-step-light' : 'three-step', V(p.x, p.zg, p.y), Math.max(POLE_LEAST, p.top - p.zg), p.tie, paints?.get(`${p.x},${p.y}`));
    wire.push(...kit.ropes);
    out.push(...kit.meshes({ near }));
  }
  // (a section insulator hangs by its own V: the span's hanger ends at its hook)
  for (const [w, top] of deltas) {
    const hook = kit?.hookAt(w), apex = w.at.clone().setY(w.at.y + (hook ?? Math.min(DELTA_RISE, top.y - w.at.y)));
    if (top.distanceToSquared(apex) > 1e-6) wire.push(top, apex);
    if (hook === undefined) for (const k of [-1, 1]) wire.push(apex, w.on(k * DELTA_HALF));
  }
  if (wire.length) {
    const mesh = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(wire), M.wire);
    mesh.userData.own = true;
    out.push(mesh);
  }
  const m = new THREE.Matrix4();
  if (!kit) for (const light of [false, true]) {
    const ps = (standard ?? [...poles.values()]).filter((p) => p.light === light);
    if (!ps.length) continue;
    const painted = paintPlain && paints?.size && ps.some((p) => paints.has(`${p.x},${p.y}`));
    const mesh = new THREE.InstancedMesh(light ? M.lightGeo : M.poleGeo, painted ? M.painted : M.pole, ps.length);
    if (painted) ps.forEach((p, i) => mesh.setColorAt(i, new THREE.Color(paints.get(`${p.x},${p.y}`) ?? 0x4b5a4f)));
    ps.forEach((p, i) => { const h = p.stood = Math.max(POLE_LEAST, p.top - p.zg); m.makeScale(1, h / POLE_H, 1).setPosition(p.x, p.zg + h / 2, -p.y); mesh.setMatrixAt(i, m); });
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
  return { meshes: out, spans: drawn, arms, poles: poles.size, sunk: [...poles.values()].filter((p) => p.tie < SUNK).length, gates, insulators: supply?.['ÚD'] ?? 0, feeds: supply?.NB ?? 0, light: [...poles.values()].filter((p) => p.light).length, tubes: tubes.length, rosettes: roses.length, elsewhere, under, bent, ropes: lines, masts: poles };
}
