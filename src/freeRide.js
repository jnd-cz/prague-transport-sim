// SPDX-License-Identifier: AGPL-3.0-or-later
// A free ride over the city's track graph (#32 "Next, on this"; #715): the player's tram on an edge of the graph, no
// line and no route given. Its route is made here from how the switches lie: from the tram's place on along each
// edge, at a faced switch into the leg it is set to, for AHEAD m (src/graphRoute.js over those pieces, so the tram's
// place, src/trackPlace.js, runs on it as on a line's). The player throws the next switch faced and the route is made
// again from the tram's piece on; it is made longer as the tram nears its end.
//
// The track's shape under the tram comes from the city's per-edge files as src/cityTracks.js reads them: the edge's
// points (the graph's) and its top of rail every `step` m from its first node (data/city.heights.json).
import { endKey } from './trackGraph.js';
import { GraphRoute } from './graphRoute.js';
import { TrackPlace } from './trackPlace.js';

export const AHEAD = 4000;   // m of route made ahead of the tram
const MORE = 1500;           // m left ahead at which it is made longer
const LEAN_MAX = 0.1, RAIL_BASE = 1.5; // m: the most the rails lean, over what (tools/cant.py CANT_MAX, src/route.js rollAt)
const LEG_LOOK = 14;         // m along a switch's leg for the side it leads to (src/graphRoute.js ALT_LOOK)

// the pieces [[edge, dir, from, to], ...] from `off` m along `edge` (from its first node) going `dir` (+1: a to b),
// through each node by the switch's leg or the only pass, until `max` m are made or the track ends
export function walk(graph, edge, dir, off, max) {
  const out = [];
  let made = 0;
  for (;;) {
    const L = graph.length[edge], to = dir > 0 ? L : 0;
    out.push([edge, dir, off, to]);
    made += Math.abs(to - off);
    if (made >= max) break;
    const k = endKey(edge, dir > 0 ? 1 : 0), next = graph.next(k);
    if (!next.length) break;
    const sw = graph.switchAt(k), y = sw ? sw.set : next[0];
    edge = y >> 1;
    dir = (y & 1) ? -1 : 1;
    off = dir > 0 ? 0 : graph.length[edge];
  }
  return out;
}

// the edge nearest to (x, y) that is at least `room` m long, and the metres along it of its nearest point
export function nearestEdge(graph, x, y, room = 60) {
  let best = -1, bd = Infinity;
  for (let e = 0; e < graph.edgeCount; e++) {
    if (graph.length[e] < room) continue;
    const d = graph.distanceTo(e, x, y);
    if (d < bd) { bd = d; best = e; }
  }
  if (best < 0) return null;
  const p = graph.points(best);
  let off = 0, at = 0, nd = Infinity;
  for (let k = 0; k < p.length - 1; k++) {
    const a = p[k], b = p[k + 1], ex = b[0] - a[0], ey = b[1] - a[1], l = Math.hypot(ex, ey);
    const t = l > 0 ? Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / (l * l))) : 0;
    const d = Math.hypot(a[0] + ex * t - x, a[1] + ey * t - y);
    if (d < nd) { nd = d; at = off + l * t; }
    off += l;
  }
  // (the graph's length of an edge and its drawing's differ by millimetres)
  return { edge: best, off: Math.min(graph.length[best], at * graph.length[best] / (off || 1)), d: bd };
}

export class FreeRide {
  // `graph`: TrackGraph; `tracks`: src/cityTracks.js records (each with `e` and `zs`); `step`: m between an edge's
  // heights; `start`: { edge, off, dir }; `length`: the tram's (m); `drive`: data/city.drive.json (tools/edge_drive.py:
  // the edges' radii and the switches' legs from left to right) or null, read from the graph's points then
  constructor(graph, tracks, step, start, length, drive = null) {
    this.graph = graph;
    this.step = step;
    this.arcs = drive?.curve?.arcs || null;      // an edge's curves [from, to, radius]
    this.speeds = drive?.speed?.v || null;        // an edge's curve speeds [from, to, km/h]
    this.legs = drive ? new Map(drive.switches.trunk.map((k, i) => [k, drive.switches.legs[i]])) : null;
    this.zs = new Map(tracks.filter((t) => t.zs).map((t) => [t.e, t.zs]));
    // (an edge's cross level and cant, src/cityTracks.js `lean`: lists { step, unit, v } along the edge from its first
    // node, + = the left rail lower as the edge is drawn)
    this.leans = new Map(tracks.filter((t) => t.lean?.length).map((t) => [t.e, t.lean]));
    this.ended = false; // the track ends within the route made
    // (the tram's rear stands on the start's edge: the route begins a tram's length and a little behind its front)
    const back = length + 10;
    const from = start.dir > 0 ? Math.max(0, start.off - back) : Math.min(graph.length[start.edge], start.off + back);
    this._make(walk(graph, start.edge, start.dir, from, AHEAD));
    this.place = new TrackPlace(this.route, Math.abs(start.off - from), length);
    this.thrown = 0;
  }

  _make(pieces) {
    this.route = new GraphRoute(this.graph, pieces);
    this.made = (this.made || 0) + 1; // (what reads along the route reads it again: src/rideLists.js)
    const last = this.route.pieces[this.route.pieces.length - 1];
    this.ended = !this.graph.next(last.exit).length && Math.abs(last.to - (last.dir > 0 ? this.graph.length[last.edge] : 0)) < 1e-6;
    if (this.place) { this.place.route = this.route; this.place.blocked = null; }
  }

  // the route made again from the tram's piece on, as the switches lie now
  remake() {
    const P = this.route.pieces, i = this.place.i;
    const kept = P.slice(0, i).map((p) => [p.edge, p.dir, p.from, p.to]);
    const p = P[i];
    this._make([...kept, ...walk(this.graph, p.edge, p.dir, p.from, AHEAD + Math.abs(this.place.off - p.from))]);
  }

  // after each step of the tram: a switch trailed on the way may have turned one the route faces further on (a loop),
  // and the route runs out
  tend() {
    if (this.place.blocked !== null) this.remake();
    else if (!this.ended && this.route.length - this.place.s < MORE) this.remake();
  }

  get s() { return this.place.s; }
  // the end of the track the tram may not pass, as a route position, or Infinity
  get end() { return this.ended ? this.route.length : Infinity; }

  // [x, y, top of rail, roll] at route position s (src/models.js placeConsist's `at`)
  at(s) {
    const R = this.route, q = Math.max(0, Math.min(R.length, s)), p = R.pieces[R.index(q)];
    const off = p.from + (q - p.s0) * p.k, [x, y] = this.graph.pointAlong(p.edge, 0, off);
    return [x, y, this._z(p.edge, off), this._roll(p.edge, off, p.dir)];
  }

  _z(edge, off) {
    const z = this.zs.get(edge);
    if (!z) return NaN;
    const f = Math.min(z.length - 1, Math.max(0, off / this.step)), i = Math.min(z.length - 2, Math.floor(f));
    return z.length < 2 ? z[0] : z[i] + (z[i + 1] - z[i]) * (f - i);
  }

  height(s) { return this.at(s)[2]; }
  // the tram's lean at s (rad, + = towards its left: src/route.js rollAt): the edge's cant and cross level together, at
  // most LEAN_MAX, the other way round where the tram runs against the way the edge is drawn
  rollAt(s) { const R = this.route, q = Math.max(0, Math.min(R.length, s)), p = R.pieces[R.index(q)]; return this._roll(p.edge, p.from + (q - p.s0) * p.k, p.dir); }
  _roll(edge, off, dir) {
    const L = this.leans.get(edge);
    if (!L) return 0;
    let c = 0;
    for (const l of L) {
      const n = l.v.length;
      if (!n) continue;
      const f = Math.max(0, Math.min(n - 1.001, off / l.step)), i = Math.floor(f), u = f - i;
      c += (n < 2 ? l.v[0] : l.v[i] * (1 - u) + l.v[i + 1] * u) * l.unit;
    }
    return (dir > 0 ? 1 : -1) * Math.atan2(Math.max(-LEAN_MAX, Math.min(LEAN_MAX, c)), RAIL_BASE);
  }
  grade(s, span = 8) { return (this.height(s + span / 2) - this.height(s - span / 2)) / span; }
  heading(s, span = 6) {
    const a = this.at(s - span / 2), b = this.at(s + span / 2), l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    return [(b[0] - a[0]) / l, (b[1] - a[1]) / l];
  }
  // the curve's radius at s (m), from the turn over `span` m (the build's curvature: over 16 m, src/route.js _radius)
  radiusAt(s, span = 10) {
    const a = this.heading(s - span / 2), b = this.heading(s + span / 2);
    const turn = Math.abs(Math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1]));
    return turn > 1e-5 ? span / turn : 1e6;
  }
  // the curve's radius at s as the limits read it: the build's for the edge there, else from the route's points over 16 m
  radiusOf(s) {
    if (!this.arcs) return this.radiusAt(s, 16);
    const [edge, off] = this._on(s), a = (this.arcs[edge] || []).find((x) => off >= x[0] && off <= x[1]);
    return a ? a[2] : 1e6;
  }
  // the speed the curve at s allows by the build (km/h), null where it is the general one or the data has none
  curveSpeedOf(s) {
    if (!this.speeds) return null;
    const [edge, off] = this._on(s), v = (this.speeds[edge] || []).find((x) => off >= x[0] && off <= x[1]);
    return v ? v[2] : null;
  }
  // [edge, metres along it from its first node] at route position s
  _on(s) {
    const R = this.route, q = Math.max(0, Math.min(R.length, s)), p = R.pieces[R.index(q)];
    return [p.edge, p.from + (q - p.s0) * p.k];
  }
  // the point `lateral` m to the left of the track at s, and the track's heading there
  offset(s, lateral) {
    const p = this.at(s), h = this.heading(s, 3);
    return { x: p[0] - h[1] * lateral, y: p[1] + h[0] * lateral, z: p[2], hx: h[0], hy: h[1] };
  }

  // The next switch the tram faces within `reach` m: { sw, s, dist, legs (left to right), set (index into legs) }, or null
  nextSwitch(reach = 400) {
    const P = this.route.pieces, g = this.graph;
    for (let i = this.place.i; i < P.length - 1; i++) {
      const p = P[i];
      if (p.s1 - this.s > reach) break;
      if (!p.facing || p.s1 < this.s) continue;
      const here = this.at(p.s1), h = this.heading(p.s1 - 3);
      const side = (leg) => { const t = g.pointAlong(leg >> 1, leg & 1, LEG_LOOK); return h[0] * (t[1] - here[1]) - h[1] * (t[0] - here[0]); };
      const legs = this.legs?.get(p.facing.trunk) ?? [...p.facing.legs].sort((a, b) => side(b) - side(a));
      return { sw: p.facing, s: p.s1, dist: p.s1 - this.s, legs, set: legs.indexOf(p.facing.set), piece: i };
    }
    return null;
  }

  // throw the next switch faced: to the leg `to` (an index into its legs, left to right), or on to its next leg.
  // False where there is none or a tram stands over it.
  throwNext(to = null, reach = 400) {
    const n = this.nextSwitch(reach);
    if (!n) return false;
    const leg = n.legs[to === null ? (n.set + 1) % n.legs.length : Math.max(0, Math.min(n.legs.length - 1, to))];
    if (!n.sw.request(leg)) return false;
    this.thrown++;
    this.remake();
    return true;
  }
}
