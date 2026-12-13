// SPDX-License-Identifier: AGPL-3.0-or-later
// A route over the city's track graph (#32; docs/decisions/2026-11-29-city-data-model.md §2): an ordered list of edges,
// each with its direction and the metres along the edge it enters and leaves at, and the route position `s` each
// piece spans. `s` is a view of the route (architecture.md §2): the driving, the autopilot and the panel read it as
// before, and what lies at `s` along the route that the graph holds (the facing and trailing switches, the crossings)
// is read here from the graph's nodes and passes.
//
// Its pieces come from the line file (data/lineN.json `route.path` / `.pathBack`: [[edge, dir, from, to, s0, s1], ...],
// tools/build_line.py, s along the line's drawn path) or from a route file (data/city.routes.json `edges`: [[edge, dir,
// from, to], ...], tools/graph_routes.py; s then the edges' own metres). Within a piece s and the edge's metres run in
// proportion, as tools/edge_lists.py reads them: the line's drawn path is the fitted curve of the same edges, a hair
// longer or shorter than the graph's drawing (0.3-0.4 % at most on the five lines).
import { endKey } from './trackGraph.js';

// m: a facing switch, a trailing one or a crossing this near the one before is the same place (two forks of one
// crossover; tools/di_network.py SWITCH_GAP)
const SWITCH_GAP = 3.0;
// m along a switch's other leg for the point the game shows it by (`alt`; tools/di_network.py ALT_LOOK)
const ALT_LOOK = 14.0;
// the frog lies where the other leg's centre line is a gauge off, read 5-25 m past the fork (tools/di_network.py GAUGE,
// FROG_RANGE): the game takes its measured median outside it
const GAUGE = 1.435, FROG_RANGE = [5.0, 25.0];

export class GraphRoute {
  // `graph`: src/trackGraph.js TrackGraph; `pieces`: [[edge, dir, from, to, s0?, s1?], ...]
  constructor(graph, pieces) {
    this.graph = graph;
    let s = 0;
    this.pieces = pieces.map(([edge, dir, from, to, s0, s1]) => {
      if (s0 === undefined) { s0 = s; s1 = s + Math.abs(to - from); }
      s = s1;
      const len = Math.abs(to - from);
      // (edge metres per route metre; a piece of no length is a node passed)
      return { edge, dir, from, to, s0, s1, k: len > 1e-9 ? (to - from) / (s1 - s0 || 1e-9) : 0,
        exit: endKey(edge, dir > 0 ? 1 : 0), entry: endKey(edge, dir > 0 ? 0 : 1) };
    });
    this.length = s;
    this.starts = Float64Array.from(this.pieces, (p) => p.s0);
    // where each piece ends: the node, the switch faced there (the route's leg its request) and the one trailed
    for (let i = 0; i < this.pieces.length - 1; i++) {
      const p = this.pieces[i], q = this.pieces[i + 1];
      if (!graph.next(p.exit).includes(q.entry)) throw new Error(`route: edge ${p.edge} does not lead into edge ${q.edge} at node ${graph.nodeAt(p.exit)}`);
      p.node = graph.nodeAt(p.exit);
      p.facing = graph.switchAt(p.exit);          // faced: it must lie in q.entry
      p.leg = q.entry;
      p.trailing = graph.switchAt(q.entry);       // trailed: pushed over to p.exit
    }
  }

  // the piece holding route position s (the first at s 0 or before, the last past the end)
  index(s) {
    const st = this.starts;
    let lo = 0, hi = st.length - 1;
    if (s <= st[0]) return 0;
    if (s >= st[hi]) return hi;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (st[mid] <= s) lo = mid; else hi = mid; }
    return lo;
  }

  // (edge, metres along it from its first node, dir) at route position s, or null off the pieces
  placeAt(s, out = null) {
    const p = this.pieces[this.index(s)];
    if (s < p.s0 - 1e-6 || s > p.s1 + 1e-6) return null;
    // (`out`: an object written into instead of a new one, for the timetable's trams' many reads a step, #1284)
    const o = out || {};
    o.edge = p.edge; o.off = p.from + (s - p.s0) * p.k; o.dir = p.dir;
    return o;
  }

  // The facing switches the route passes, at its `s`, as the game reads them (the line file's `switches`, which the
  // build found the same way: tools/di_network.py Drawn.facing): where the route leaves a node by one of two or more
  // ends the one it arrived by passes to. Each: `s`, `routeDiverging` (the route turns off the straighter leg),
  // `routeSide`, `alt` (the other leg's point ALT_LOOK m on, where the game shows it), `frog`, and `piece` (the route's
  // piece ending at it: its switch and the leg the route requests). `at(s)`: the route's point and heading at s (src/route.js
  // Route.at over the same drawn path).
  facing(at) {
    const g = this.graph, out = [];
    for (let i = 0; i < this.pieces.length - 1; i++) {
      const p = this.pieces[i];
      if (!p.facing) continue;
      const alts = p.facing.legs.filter((z) => z !== p.leg);
      const s = p.s1;
      if (out.length && s - out[out.length - 1].s < SWITCH_GAP) { out[out.length - 1].pieces.push(i); continue; }
      const here = xy(at(s)), back = xy(at(Math.max(0, s - 2))), ahead = xy(at(s + ALT_LOOK));
      const dIn = unit(here[0] - back[0], here[1] - back[1]);
      const vRoute = [ahead[0] - here[0], ahead[1] - here[1]];
      const z = alts[0], tgt = g.pointAlong(z >> 1, z & 1, ALT_LOOK);
      const vAlt = [tgt[0] - here[0], tgt[1] - here[1]];
      const cr = dIn[0] * vRoute[1] - dIn[1] * vRoute[0], ca = dIn[0] * vAlt[1] - dIn[1] * vAlt[0];
      const w = { s: round1(s), routeDiverging: angle(dIn, vRoute) > angle(dIn, vAlt), routeSide: cr > ca ? 'left' : 'right',
        alt: [round1(tgt[0]), round1(tgt[1])], node: p.node, pieces: [i] };
      const frog = frogAt(g, z >> 1, (d) => xy(at(s + d)));
      if (frog !== null) w.frog = frog;
      out.push(w);
    }
    return out;
  }

  // What else the route passes that slows a tram (D 1/2 § 25.4-5; the line file's `trackwork`, tools/di_network.py
  // Drawn.trackwork): `trailing` [{s, fromDiverging, frog?}], where the route could have come by another end and faces
  // no switch, and `crossings` [s], the graph's crossing nodes.
  trackwork(at) {
    const g = this.graph, trailing = [], crossings = [];
    for (let i = 0; i < this.pieces.length - 1; i++) {
      const p = this.pieces[i], s = p.s1;
      if (g.nodeKind[p.node] === 'crossing') {
        if (!crossings.length || s - crossings[crossings.length - 1] >= SWITCH_GAP) crossings.push(round1(s));
        continue;
      }
      if (!p.trailing || p.facing) continue;
      if (trailing.length && s - trailing[trailing.length - 1].s < SWITCH_GAP) continue;
      const alts = p.trailing.legs.filter((z) => z !== p.exit);
      const here = xy(at(s)), on2 = xy(at(s + 2)), on = unit(on2[0] - here[0], on2[1] - here[1]);
      const back = xy(at(Math.max(0, s - ALT_LOOK)));
      const vRoute = [back[0] - here[0], back[1] - here[1]];
      const z = alts[0], tgt = g.pointAlong(z >> 1, z & 1, ALT_LOOK);
      const vAlt = [tgt[0] - here[0], tgt[1] - here[1]];
      // (each leg against the way on: 1 = in line, the more in line is the straight branch)
      const inRoute = -(on[0] * vRoute[0] + on[1] * vRoute[1]) / (Math.hypot(...vRoute) || 1);
      const inAlt = -(on[0] * vAlt[0] + on[1] * vAlt[1]) / (Math.hypot(...vAlt) || 1);
      const w = { s: round1(s), fromDiverging: inRoute < inAlt };
      const frog = frogAt(g, z >> 1, (d) => xy(at(Math.max(0, s - d))));
      if (frog !== null) w.frog = frog;
      trailing.push(w);
    }
    return { trailing, crossings };
  }
}

const xy = (p) => [p.x, p.y];
const round1 = (v) => Math.round(v * 10) / 10;
function unit(x, y) { const l = Math.hypot(x, y) || 1; return [x / l, y / l]; }
function angle(u, v) {
  const c = (u[0] * v[0] + u[1] * v[1]) / ((Math.hypot(...u) * Math.hypot(...v)) || 1);
  return Math.acos(Math.max(-1, Math.min(1, c)));
}

// how far along the route from a fork the other leg (edge `e`) lies a gauge off, to 0.5 m, or null outside FROG_RANGE;
// `onRoute(d)` the route's point d m past the fork (tools/di_network.py _frog)
function frogAt(g, e, onRoute) {
  for (let k = 1; k <= FROG_RANGE[1] * 2; k++) {
    const d = k * 0.5, [x, y] = onRoute(d);
    if (g.distanceTo(e, x, y) >= GAUGE) return d >= FROG_RANGE[0] ? d : null;
  }
  return null;
}
