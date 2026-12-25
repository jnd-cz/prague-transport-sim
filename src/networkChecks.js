// SPDX-License-Identifier: AGPL-3.0-or-later
// Read-only neighbourhood of the city's built network (#1366). Keep the topology of complete
// edges even when only part of a line is in view. Positions and distances are in city metres.
import { roadPoints, laidLine, laneLine, junctionLine, along } from './cityOverlay.js';
import { Footways } from './footways.js';

const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const cell = (x, y) => Math.floor(x / 100) * 100003 + Math.floor(y / 100);
const add = (map, k, v) => {
  if (!map.has(k)) map.set(k, []);
  map.get(k).push(v);
};

// Index the full extent, including segments which pass through a cell without a vertex there.
function graphIndex(graph) {
  const cells = new Map(), E = graph.edges, degree = new Uint16Array(graph.nodes.id.length);
  for (let e = 0; e < E.a.length; e++) {
    if (E.walk && !E.walk[e]) continue;
    degree[E.a[e]]++; degree[E.b[e]]++;
    let x = 0, y = 0, l = Infinity, r = -Infinity, b = Infinity, t = -Infinity;
    const f = E.xy[e];
    for (let i = 0; i < f.length; i += 2) {
      x += f[i]; y += f[i + 1];
      l = Math.min(x, l); r = Math.max(x, r); b = Math.min(y, b); t = Math.max(y, t);
    }
    for (let i = Math.floor(l / 100000); i <= r / 100000; i++) {
      for (let j = Math.floor(b / 100000); j <= t / 100000; j++) add(cells, cell(i * 100, j * 100), e);
    }
  }
  return { degree, near([x, y], radius) {
    const ids = new Set();
    for (let i = Math.floor((x - radius) / 100); i <= (x + radius) / 100; i++) {
      for (let j = Math.floor((y - radius) / 100); j <= (y + radius) / 100; j++) {
        for (const e of cells.get(cell(i * 100, j * 100)) || []) ids.add(e);
      }
    }
    return ids;
  } };
}

function sidewalk(w, side) {
  // The walker's centre, without the random displacement within its side (Footways._sideOff).
  const p = [];
  for (let s = 0; s < w.path.length + 1; s++) {
    const q = w.path.at(s), [x, y] = w.rightAt(s, []), d = w.offAt(s, side * 0.3);
    p.push([q.x + x * d, q.y + y * d]);
  }
  return p;
}

export class ReviewNetwork {
  constructor(roads, lanes, footways, placement, layer) {
    if (lanes.roads !== roads.build || footways.roads !== roads.build || layer.roads !== roads.build ||
        layer.lanes !== lanes.build || layer.footways !== footways.build || placement.graph !== roads.graph)
      throw new Error('The roads, lanes, walks, objects and tiles belong to different builds.');
    Object.assign(this, { roads, lanes, footways, placement });
    this.walks = new Footways(layer);
    this.roadIndex = graphIndex(roads);
    this.walkIndex = graphIndex(footways);
    this.laid = new Map(lanes.laid.edge.map((e, i) => [e, lanes.laid.p[i]]));
    this.strips = new Map();
    lanes.lanes.edge.forEach((e, i) => add(this.strips, e, i));
    this.out = new Map();
    for (const list of [lanes.connectors, lanes.joins]) {
      const knots = new Map((list.k || []).map((k) => [k[0], k.slice(1)]));
      list.a.forEach((ln, i) => add(this.out, 2 * ln + (list.c[5 * i + 4] & 1), { list, i, kn: knots.get(i) }));
    }
  }

  around(center, radius, tracks, objects) {
    const { roads, footways, lanes, walks } = this, L = lanes.lanes, R = roads.edges, F = footways.edges;
    const lines = [], obstacles = [], notes = [], spans = new Map();
    const near = (p) => dist(center, p) < radius + 24;
    const edges = this.roadIndex.near(center, radius + 24);
    const span = (ln) => {
      if (!spans.has(ln)) {
        const e = L.edge[ln], pts = this.laid.has(e) ? laidLine(this.laid.get(e)) : roadPoints(roads, e);
        const line = laneLine({ pts, len: R.length[e] / 1000 }, L, ln);
        spans.set(ln, { pts, line, ends: line.length > 1 ? [line[0].p, line.at(-1).p] : null });
      }
      return spans.get(ln);
    };
    for (const e of edges) {
      const p = roadPoints(roads, e), nodes = [R.a[e], R.b[e]], level = R.level[e];
      lines.push({ type: 'road', id: 'Road ' + e, info: roads.classes[R.cls[e]] + ' · OSM ' + R.way[e],
        p, nodes, level, ends: nodes.map((n) => this.roadIndex.degree[n] === 1), dir: R.oneway[e] });
      for (const ln of this.strips.get(e) || []) {
        const { pts, line, ends } = span(ln), kind = lanes.kinds[L.kind[ln]], dir = L.dir[ln];
        const id = (kind === 'parking' ? 'Parking strip ' : 'Lane ') + ln;
        const info = (kind === 'parking' ? 'no through travel' : kind) + ' · road ' + e, moving = kind === 'drive' || kind === 'bus';
        if (!ends) {
          const q = along(pts, (L.from[ln] + L.to[ln]) / 200);
          if (q && moving) notes.push({ kind: 'gap', p: [q.x, q.y], id, info: info + ' · no drawable span' });
          continue;
        }
        let p = [];
        const push = () => {
          if (p.length > 1) lines.push({ type: kind === 'parking' ? 'parking' : 'lane', id, info, p, level, dir, moving, e, kind });
          p = [];
        };
        for (let i = 0; i < line.length; i++) {
          const q = line[i];
          if (i && (q.gap ?? q.k - line[i - 1].k > 1)) {
            if (moving) notes.push({ kind: 'gap', id, info: info + ' · missing station', p: p.at(-1), to: q.p });
            push();
          }
          p.push(q.p);
        }
        push();
        if (!moving) continue;
        for (const end of dir === 0 ? [0, 1] : [dir > 0 ? 1 : 0]) {
          const paths = this.out.get(2 * ln + end) || [];
          let exits = 0;
          for (const { list, i, kn } of paths) {
            const dest = list.b[i], h = list.c.slice(5 * i, 5 * i + 5), to = span(dest).ends;
            if (!to || (L.dir[dest] && L.dir[dest] !== (h[4] & 2 ? -1 : 1))) continue;
            exits++;
            const points = junctionLine(ends, to, h, kn);
            if (points.length) lines.push({ type: 'turn', id: 'Turn ' + ln + ' → ' + dest, p: points,
              info: list === lanes.joins ? 'join' : 'junction', level, dir: 1 });
          }
          if (!exits) notes.push({ kind: paths.length ? 'gap' : 'end', p: ends[end], id,
            info: info + (paths.length ? ' · exit has no usable span' : ' · no exit in this direction') });
        }
      }
    }
    for (const e of this.walkIndex.near(center, radius + 24)) {
      const id = 'Walk ' + e, nodes = [F.a[e], F.b[e]], level = F.level[e], info = footways.classes[F.cls[e]] + ' · OSM ' + F.way[e];
      const runs = walks.byEdge.get(e);
      if (!runs) {
        const p = roadPoints(footways, e);
        // No sidewalk offsets off the loaded network. Show only the source axis, never
        // count that axis as an overlap or infer an end from a tile boundary.
        lines.push({ type: 'absent', id, info, p, level });
        continue;
      }
      for (const w of runs) {
        const tips = [w.p0 ? null : nodes[0], w.p0 + w.path.p.length === F.xy[e].length / 2 ? nodes[1] : null];
        const missing = w.links.map((links, k) => tips[k] != null && !links.length);
        for (const side of w.offAt ? [-1, 1].filter((s) => s < 0 ? w.sideL : w.sideR) : [0]) {
          const p = side ? sidewalk(w, side) : w.path.p;
          const name = id + (side < 0 ? ' L' : side > 0 ? ' R' : '');
          lines.push({ type: 'walk', id: name, info: info + (side ? ' · sidewalk' : w.street ? ' · no side data' : ''),
            p, level, nodes: tips, ends: missing, on: w.on, crossing: w.cross, unresolved: w.street && !side });
        }
      }
    }
    for (const t of tracks) {
      // Keep short pieces of long track edges. Include through segments.
      for (let j = 1; j < t.p.length; j++) {
        const a = t.p[j - 1], b = t.p[j];
        if (near(a) || near(b) || (dist(a, b) > 24 && dist(center, nearest(center, a, b)) < radius))
          lines.push({ type: 'rail', id: 'Track ' + t.e, p: [a, b] });
      }
    }
    for (const ms of objects.held.values()) for (const m of ms) if (m.userData.trees) {
      for (const p of m.userData.wx.dims) if (near(p)) obstacles.push({ p, name: 'tree' });
    }
    // (a rope's end in the air, a 2, is no obstacle: tools/overhead_webs.py)
    for (const [i, p] of this.placement.supports.entries()) if (p[2] !== 2 && near(p)) obstacles.push({ p, name: 'support ' + i });
    for (const [i, p] of this.placement.shelters.entries()) if (near(p)) obstacles.push({ p, name: 'shelter ' + i });
    return { lines, obstacles, notes };
  }
}

export function nearest(p, a, b) {
  const x = b[0] - a[0], y = b[1] - a[1];
  const u = Math.max(0, Math.min(1, ((p[0] - a[0]) * x + (p[1] - a[1]) * y) / (x * x + y * y || 1)));
  return [a[0] + x * u, a[1] + y * u];
}

// Screen for places worth a look, never repair topology. Index segments, not just vertices:
// an unjoined end often falls in the middle of a long straight. Compare like levels only.
export function inspectNetwork({ lines, obstacles, notes }, center, radius, lookup) {
  const within = (p) => dist(p, center) <= radius;
  const byCell = new Map(), found = new Map(), bin = (x, y) => Math.floor(x / 8) * 100003 + Math.floor(y / 8);
  const flag = (kind, l, p, why, to) => {
    const key = [kind, l.id, why, p.map((v) => Math.round(v / 5))].join('/');
    if (within(p)) found.set(key, { kind, id: l.id, info: why, p, to });
  };
  const joints = new Map();
  const out = notes.filter((n) => within(n.p));
  for (const l of lines) {
    for (let i = 1; i < l.p.length; i++) {
      const a = l.p[i - 1], b = l.p[i], len = dist(a, b);
      if (len < 0.001 || dist(center, nearest(center, a, b)) > radius + 6) continue;
      const s = { l, a, b, dx: (b[0] - a[0]) / len, dy: (b[1] - a[1]) / len };
      for (let x = Math.floor((Math.min(a[0], b[0]) - 4) / 8); x <= (Math.max(a[0], b[0]) + 4) / 8; x++) {
        for (let y = Math.floor((Math.min(a[1], b[1]) - 4) / 8); y <= (Math.max(a[1], b[1]) + 4) / 8; y++)
          add(byCell, bin(x * 8, y * 8), s);
      }
    }
  }
  const nearby = (p) => byCell.get(bin(...p)) || [];
  for (const l of lines) {
    if (l.type === 'rail' || l.type === 'parking' || (l.type === 'lane' && !l.moving)) continue;
    const { p, type } = l;
    if (type === 'absent') {
      const q = p.find(within);
      if (q && lookup.height(...q) != null) flag('absent', l, q, 'Graph edge without a loaded walk');
      continue;
    }
    // A bend at a degree-two node is easy to miss if both edges are straight.
    if (l.nodes && !l.unresolved) l.nodes.forEach((node, i) => {
      const a = i ? p.at(-1) : p[0], b = i ? p.at(-2) : p[1];
      if (node != null && within(a) && dist(a, b) > 0.05) add(joints, type + '/' + node, { a, b, l });
    });
    l.ends?.forEach((dead, i) => {
      const a = i ? p.at(-1) : p[0];
      if (!dead || !within(a)) return;
      flag('end', l, a, l.info + ' · no continuation');
      let best = 4, target, other;
      for (const { l: o, a: u, b: v } of nearby(a)) {
        if (type !== o.type || o.id === l.id || o.level !== l.level || o.nodes.some((n) => n != null && l.nodes.includes(n))) continue;
        const q = nearest(a, u, v), d = dist(a, q);
        if (d < best) { best = d; target = q; other = o; }
      }
      if (other) flag('gap', l, a, best.toFixed(2) + ' m to ' + other.id + ' · no shared node', target);
    });
    let road = 0, over = 0, last = '', onRoad = false;
    const seen = new Set();
    for (let i = 1; i < p.length; i++) {
      const a = p[i - 1], b = p[i], len = dist(a, b);
      if (len < 0.001) continue;
      const dx = (b[0] - a[0]) / len, dy = (b[1] - a[1]) / len;
      if (i > 1 && within(a)) {
        const c = p[i - 2], d = dist(c, a);
        const cos = ((a[0] - c[0]) * dx + (a[1] - c[1]) * dy) / d;
        if (d > 0.05 && len > 0.05 && cos < 0.5) flag('bend', l, a, Math.round(Math.acos(Math.max(-1, cos)) * 180 / Math.PI) + '° change · ' + l.info);
      }
      if (type === 'road' || l.unresolved || dist(center, nearest(center, a, b)) > radius) { road = over = 0; continue; }
      const n = Math.ceil(len), step = len / n;
      for (let j = 0; j < n; j++) {
        const q = [a[0] + dx * (j + 0.5) * step, a[1] + dy * (j + 0.5) * step];
        if (!within(q)) { road = over = 0; continue; }
        if (!l.level && !seen.has('plot') && lookup.kind(...q) === 'plot') {
          flag('object', l, q, 'Inside a building plot'); seen.add('plot');
        }
        let parallel = '', lane = false;
        for (const s of nearby(q)) {
          const o = s.l;
          if (o.type !== 'rail' && (!o.moving || o.level !== l.level || o.e === l.e)) continue;
          if (Math.abs(dx * s.dx + dy * s.dy) < 0.9) continue;
          const d = dist(q, nearest(q, s.a, s.b));
          if (o.type === 'rail') {
            if (!l.level && d < 1.6) parallel = o.id;
          } else if (type === 'walk') {
            if (d < 1.4) lane = true;
          } else if (d < 1.6) parallel = o.id;
        }
        over = parallel && last === parallel ? over + step : parallel ? step : 0;
        last = parallel;
        if (over >= 4 && !seen.has(parallel)) {
          flag('overlap', l, q, 'Runs beside ' + parallel + ' within 1.6 m for ≥4 m'); seen.add(parallel);
        }
        if (type !== 'walk') continue;
        const on = l.on === 2;
        // A mapped crossing is supposed to be on road surface. Keep evidence of
        // travel along a lane there, but do not flag the surface alone.
        road = on || lane || (!l.level && !l.crossing && lookup.survey(...q)?.c === 'road') ? road + step : 0;
        if (!onRoad && (on || road >= 6)) {
          flag(on ? 'shared' : 'road', l, q, on ? 'Walk assigned to the carriageway' :
            l.crossing ? '≥6 m along lane · crossing nearby' : '≥6 m on road surface or along lane');
          onRoad = true;
        }
      }
    }
  }
  for (const group of joints.values()) {
    if (group.length !== 2) continue;
    const [u, v] = group;
    if (u.l === v.l || u.l.level !== v.l.level || dist(u.a, v.a) > 0.05) continue;
    const cos = ((u.a[0] - u.b[0]) * (v.b[0] - v.a[0]) + (u.a[1] - u.b[1]) * (v.b[1] - v.a[1])) /
      (dist(u.a, u.b) * dist(v.a, v.b));
    if (cos < 0.5) flag('bend', u.l, u.a, Math.round(Math.acos(Math.max(-1, cos)) * 180 / Math.PI) + '° into ' + v.l.id);
  }
  for (const { p, name } of obstacles) {
    if (!within(p)) continue;
    for (const { a, b, l } of nearby(p)) {
      if (l.level || !(l.moving || l.type === 'walk' || l.type === 'turn') || l.unresolved) continue;
      const q = nearest(p, a, b), d = dist(p, q);
      if (d < (l.type === 'walk' ? 0.55 : 1)) flag('object', l, p.slice(0, 2), name + ' · ' + d.toFixed(2) + ' m from centre', q);
    }
  }
  return [...out, ...found.values()].sort((a, b) => dist(a.p, center) - dist(b.p, center));
}
