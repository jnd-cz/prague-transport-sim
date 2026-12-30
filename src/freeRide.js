// SPDX-License-Identifier: AGPL-3.0-or-later
// A free ride over the city's track graph (#32 "Next, on this"; #715): the player's tram on an edge of the graph, no
// line and no route given. Its route is made here from how the switches lie: from the tram's place on along each
// edge, at a faced switch into the leg it is set to, for AHEAD m (src/graphRoute.js over those pieces, so the tram's
// place, src/trackPlace.js, runs on it as on a line's). The player throws the next switch faced and the route is made
// again from the tram's piece on; it is made longer as the tram nears its end.
//
// On a timetable's route (#1017, its first use: data/city.routes.json by lookup, tools/graph_routes.py) the ride starts
// at the route's first stop and its route is the timetable's pieces, the track past their end as the switches lie. The
// tram asks each switch it faces within REQUEST m for the route's leg (a route request, src/trackPlace.js requestAhead),
// so it takes the timetabled way through every junction, each switch asked as the front passes its receiver (#1254). It leaves the route where the player throws a switch against
// it (Tab), and at the route's end: from there it rides free as without one (`left` says where and why). Off it by a
// switch, it is on the route again (`rejoin`, #1261): the switch thrown back before the tram reached it, or where a way round
// meets the route ahead of where it left and goes on with it for REJOIN m, as the switches lie.
//
// A junction's corner is set as one (#1146, maintainer 2026-12-08): the radio sends left, straight or right, and the
// junction's controller sets every switch of that corner for it. Here a corner is the next facing switch and the
// facing switches that stand within GROUP m behind one of its legs, none on a depot's or a siding's track (`yard`,
// depotEdges: the timetable's tracks, loops and connecting tracks are a corner's); Tab takes the corner to its next way
// out, left to right. In a depot the driver sets each switch by itself, and the switch iron and a contact in the wire
// work one switch everywhere.
//
// The track's shape under the tram comes from the city's per-edge files as src/cityTracks.js reads them: the edge's
// points (the graph's) and its top of rail every `step` m from its first node (data/city.heights.json).
import { endKey } from './trackGraph.js';
import { hyp } from './hypot.js';
import { GraphRoute } from './graphRoute.js';
import { PASS_NEAR } from './placementAlong.js';
import { TrackPlace } from './trackPlace.js';
import { RECEIVER } from './switchRadio.js';

export const AHEAD = 4000;   // m of route made ahead of the tram
const MORE = 1500;           // m left ahead at which it is made longer
const LEAN_MAX = 0.1, RAIL_BASE = 1.5; // m: the most the rails lean, over what (tools/cant.py CANT_MAX, src/route.js rollAt)
const LEG_LOOK = 14;         // m along a switch's leg for the side it leads to (src/graphRoute.js ALT_LOOK)
export const REQUEST = 120;  // m ahead a tram on a route asks the switches it faces for the route's leg
// m: a facing switch this near the one before (along its leg), neither on a depot's track, is of the same corner.
// On the graph (dd3fa0d9) 48 pairs of such switches on the timetable's tracks stand under 30 m apart (Palmovka,
// Palackého náměstí, Flora, Strossmayerovo náměstí, Anděl's double switches at 4.7 m), 3 at 30-40 m, then a thin run
// on to loops and termini (the maintainer found 30 m adequate on the next ten, 2026-12-08); loops and connecting
// tracks add 19 pairs (Spojovací, Královka, Levského, Malovanka, Slivenec, Sídliště Barrandov, Sídliště Ďáblice ...)
export const GROUP = 30;
const STOP_MATCH = 60;       // m between a route's stop (its `s`) and the placement's stop of that id found along the ride
const REJOIN = REQUEST;      // m the ride's way ahead lies along the timetable's route for the ride to follow it again

// The timetable's route a ride follows (data/city.routes.json `routes`): `key` a shape's id (`shape`, as L22V5), or a
// line's name (`route`, as 22) with its `direction` (0 or 1): of that line's shapes that way the one most trips run by.
// Only a route the graph covers (`status`); null where there is none.
export function pickRoute(routes, key, direction = 0) {
  key = String(key);
  let best = null;
  for (const r of routes) {
    if (r.status !== 'covered') continue;
    if (r.shape === key) return r;
    if (r.route === key && r.direction === direction && (!best || r.trips > best.trips)) best = r;
  }
  return best;
}

// the pieces [[edge, dir, from, to], ...] from `off` m along `edge` (from its first node) going `dir` (+1: a to b),
// through each node by the switch's leg or the only pass, until `max` m are made or the track ends; `pick`: a Map of
// switches to the leg taken there instead (the radio's way picked, src/rideGame.js _previewOf)
export function walk(graph, edge, dir, off, max, pick = null) {
  const out = [];
  let made = 0;
  for (;;) {
    const L = graph.length[edge], to = dir > 0 ? L : 0;
    out.push([edge, dir, off, to]);
    made += Math.abs(to - off);
    if (made >= max) break;
    const k = endKey(edge, dir > 0 ? 1 : 0), next = graph.next(k);
    if (!next.length) break;
    const sw = graph.switchAt(k), y = sw ? pick?.get(sw) ?? sw.set : next[0];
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

// The depots' and sidings' track: the edges off the timetable's (`routed`, a Set of edges) whose part of such track,
// joined by the graph's passes, has a track end (a depot's hall, a siding's stub). A part without one joins the
// timetable's track at both ends: a loop or a connecting track (Spojovací's loop), whose corners are set as one as a
// street junction's (maintainer, 2026-12-08). On the graph (dd3fa0d9): of the 1,115 edges off the timetable 703 are
// a depot's or a siding's, 412 loops and connecting tracks; of the 477 facing switches off it, 364 and 113.
export function depotEdges(graph, routed) {
  const E = graph.edgeCount, up = Int32Array.from({ length: E }, (_, i) => i);
  const find = (a) => { while (up[a] !== a) { up[a] = up[up[a]]; a = up[a]; } return a; };
  for (let k = 0; k < 2 * E; k++) {
    if (routed.has(k >> 1)) continue;
    for (const y of graph.next(k)) if (!routed.has(y >> 1)) up[find(k >> 1)] = find(y >> 1);
  }
  const ends = new Set();
  for (let k = 0; k < 2 * E; k++) if (!routed.has(k >> 1) && !graph.next(k).length) ends.add(find(k >> 1));
  const out = new Set();
  for (let e = 0; e < E; e++) if (!routed.has(e) && ends.has(find(e))) out.add(e);
  return out;
}

// A single switch's lamp, Tab choices and guide use the same leg keys and the same approach as
// tools/city_placement.py lamp_names. A change of a few cm matters on interlaced track (#1415).
export function lampNames(g, sw, shows) {
  const x = g.nodeX[sw.node], y = g.nodeY[sw.node], t = sw.trunk;
  const back = g.pointAlong(t >> 1, t & 1, 3), hx = x - back[0], hy = y - back[1];
  const a = sw.legs.map((leg) => {
    const p = g.pointAlong(leg >> 1, leg & 1, LEG_LOOK), vx = p[0] - x, vy = p[1] - y;
    return Math.atan2(hx * vy - hy * vx, hx * vx + hy * vy);
  });
  if (a.length === 2 && shows === 'sides') return new Map(sw.legs.map((leg, i) => [leg, a[i] > a[1 - i] ? 'left' : 'right']));
  let k = a.reduce((best, v, i) => (Math.abs(v) < Math.abs(a[best]) ? i : best), 0);
  if (a.length === 2 && shows === 'other') k = 1 - k;
  return new Map(sw.legs.map((leg, i) => [leg, i === k ? 'straight' : a[i] > a[k] ? 'left' : 'right']));
}

// (kept for points and ways read at once)
const AT_A = [0, 0, 0, 0], AT_B = [0, 0, 0, 0], WAY_A = [0, 0], WAY_B = [0, 0];

export class FreeRide {
  // `graph`: TrackGraph; `tracks`: src/cityTracks.js records (each with `e` and `zs`); `step`: m between an edge's
  // heights; `start`: { edge, off, dir }; `length`: the tram's (m); `drive`: data/city.drive.json (tools/edge_drive.py:
  // the edges' curve speeds and the switches' legs from left to right) or null, read from the graph's points then; `line`: a
  // timetable's route to follow (pickRoute's record; `start` is not read then), its stops' names by id in `names`
  constructor(graph, tracks, step, start, length, drive = null, line = null, names = null) {
    this.graph = graph;
    this.step = step;
    this.speeds = drive?.speed?.v || null;        // an edge's curve speeds [from, to, km/h]
    this.legs = drive ? new Map(drive.switches.trunk.map((k, i) => [k, drive.switches.legs[i]])) : null;
    this.zs = new Map(tracks.filter((t) => t.zs).map((t) => [t.e, t.zs]));
    // (an edge's cross level and cant, src/cityTracks.js `lean`: lists { step, unit, v } along the edge from its first
    // node, + = the left rail lower as the edge is drawn)
    this.leans = new Map(tracks.filter((t) => t.lean?.length).map((t) => [t.e, t.lean]));
    this.ended = false; // the track ends within the route made
    this.line = null;   // the timetable's route followed: { rec, s0, s1 (where it begins and ends on the ride's route), last (its last piece's index), stops }
    this.left = null;   // where and why the ride left it: { s, why: 'thrown' | 'end' }
    this.thrown = 0;
    this.yard = null;   // the depots' and sidings' edges (a Set, depotEdges, src/cityDrive.js), or null: every switch by itself
    if (line) { this._follow(line, length, names, start?.stop ?? 0, start?.at ?? null); return; }
    // (the route begins a tram's length and a little behind its front: the track behind walked back as the switches
    // lie, turned round, so a front at a platform near an edge's start has its body on the edge before, #1146)
    const back = walk(graph, start.edge, -start.dir, start.off, length + 10).map(([e, d, a, b]) => [e, -d, b, a]).reverse();
    const ahead = walk(graph, start.edge, start.dir, start.off, AHEAD);
    const s0 = back.reduce((t, p) => t + Math.abs(p[3] - p[2]), 0);
    ahead[0] = [start.edge, start.dir, back[back.length - 1][2], ahead[0][3]]; // (the last piece walked back is the start's edge)
    this._make([...back.slice(0, -1), ...ahead]);
    this.place = new TrackPlace(this.route, s0, length, true);
  }

  // the ride on a timetable's route: the track behind its first piece for the tram's body (walked back from it as the
  // switches lie, turned round), the route's pieces, the track past its end; the tram's front at its first stop, or at
  // stop `from` (an index into the record's stops: the menu's start stop, #1202), or `at` m along the record (a ride
  // continued where it was left, #1261)
  _follow(rec, length, names, from = 0, at = null) {
    const g = this.graph, P = rec.edges.map((p) => p.slice(0, 4));
    const [e0, d0, f0] = P[0];
    const back = walk(g, e0, -d0, f0, length + 10).map(([e, d, a, b]) => [e, -d, b, a]).reverse();
    const s0 = back.reduce((t, p) => t + Math.abs(p[3] - p[2]), 0);
    P[0] = [e0, d0, back[back.length - 1][2], P[0][3]]; // (the last piece walked back is the route's first edge)
    const last = back.length - 2 + P.length;
    const q = P[P.length - 1];
    const pieces = [...back.slice(0, -1), ...P.slice(0, -1), ...walk(g, q[0], q[1], q[2], AHEAD)];
    // (a run's record gives each stop its departure in the timetable and its trip, src/cityRun.js)
    const stops = rec.stops.map(([id, s, , dep = null, trip = null], n) => ({ id, s: s0 + s, name: names?.get(id) ?? id, n, dep, trip }));
    // (`at`: each record piece's start along the record)
    let a = 0;
    const starts = rec.edges.map((p) => { const x = a; a += Math.abs(p[3] - p[2]); return x; });
    this.line = { rec, s0, s1: s0 + rec.length, last, stops, from, at: starts };
    this._make(pieces);
    const s = at !== null ? s0 + Math.max(0, Math.min(rec.length, at)) : (stops[from] ?? stops[0]).s;
    this.place = new TrackPlace(this.route, Math.max(length, s), length, true);
    this.ask(); // (before the first step: a route's first switch may lie a few metres on)
  }

  // on the timetable's route still
  get following() { return !!this.line && !this.left; }

  // `at`: where the switch thrown against the route stands, ahead (the tram leaves the route there)
  _leave(why, at = null) {
    if (this.following) this.left = { s: this.s, why, at: at ?? this.s };
  }

  // the place on the graph `x` m along the timetable's route's record: { edge, dir, off }, or null past it
  recPlace(x) {
    const R = this.line.rec.edges, A = this.line.at;
    for (let j = R.length - 1; j >= 0; j--) {
      if (x < A[j] - 1e-6) continue;
      const [edge, dir, a, b] = R[j], len = Math.abs(b - a);
      return x - A[j] > len + 1e-6 ? null : { edge, dir, off: a + dir * (x - A[j]) };
    }
    return null;
  }

  // Replace only the part of the run ahead of the fork. The player may have moved on while the
  // card was open, so check the pieces already driven before adopting a different platform.
  takePlatform(rec, fork) {
    const L = this.line, i = this.place.i, P = this.route.pieces;
    const k = P.findIndex((p) => Math.abs(p.s0 - this.left.at) < 0.01 && p.s1 > p.s0);
    const choice = rec.changes.at(-1), target = rec.stops[choice.n][1];
    if (k < 0 || k > i || this.s - L.s0 > target) return false;
    for (let a = k; a <= i; a++) {
      const q = rec.edges[fork + a - k];
      if (!q || P[a].edge !== q[0] || P[a].dir !== q[1]) return false;
    }
    const j = fork + i - k, p = P[i], b = rec.edges[j][3];
    if ((b - this.place.off) * p.dir < 0) return false;
    let s = 0;
    L.rec = rec;
    L.at = rec.edges.map((q) => { const at = s; s += Math.abs(q[3] - q[2]); return at; });
    for (const st of L.stops) st.id = rec.stops[st.n][0];
    this._join(j);
    return true;
  }

  // Back on the timetable's route left by a switch (#1261): where the tram's piece lies on one of the record's pieces
  // ahead of where it left and the ride's way on from it lies along the record for REJOIN m (or to its end; to just past
  // the switch thrown against it while that is still ahead: the route sets the ones after it, #1623), the ride
  // follows the route again from there: the pieces driven, this one to the record piece's end, the record's after it,
  // the track past its end; the record's positions (s0, s1, the stops) moved to the ride's. True where it did.
  rejoin() {
    if (!this.line || !this.left || this.left.why === 'end') return false;
    const P = this.route.pieces, i = this.place.i, p = P[i], off = this.place.off, L = this.line, R = L.rec.edges;
    const key = `${this.made}:${i}`;
    if (this.place.beyond || key === this._tried) return false;
    this._tried = key;
    const back = this.left.s - L.s0 - 1; // (no further back along the record than where it left)
    for (let j = 0; j < R.length; j++) {
      const [e, d, a, b] = R[j];
      if (e !== p.edge || d !== p.dir || (off - a) * d < -0.5 || (b - off) * d < -0.5 || L.at[j] + Math.abs(off - a) < back) continue;
      // (past the switch thrown, ahead still: its leg stands until the tram has passed it)
      let ok = true, m = Math.abs(b - off), k = 1;
      // (`here`: not a later pass of this track, a trip further on: that one has to go the thrown switch's way too)
      const here = Math.abs(L.at[j] + Math.abs(off - a) - (this.s - L.s0)) < 1;
      const ahead = this.left.why === 'thrown' ? this.left.at - this.s : 0, need = here && ahead > 0 ? ahead + 20 : Math.max(REJOIN, ahead + 20);
      for (; ok && m < need && j + k < R.length; k++) {
        const q = P[i + k], r = R[j + k];
        if (!q) break;
        ok = q.edge === r[0] && q.dir === r[1];
        m += Math.abs(r[3] - r[2]);
      }
      if (!ok) continue;
      this._join(j);
      return true;
    }
    return false;
  }

  _join(j) {
    const L = this.line, R = L.rec.edges, [,, a, b] = R[j], P = this.route.pieces, i = this.place.i, p = P[i];
    const s0 = this.s - L.at[j] - Math.abs(this.place.off - a), tail = R.slice(j + 1), piece = (q) => [q.edge, q.dir, q.from, q.to];
    const q = tail.length ? tail.at(-1) : [p.edge, p.dir, p.from, b];
    const pieces = [...P.slice(0, i).map(piece), ...(tail.length ? [[p.edge, p.dir, p.from, b], ...tail.slice(0, -1)] : []),
      ...walk(this.graph, q[0], q[1], q[2], AHEAD)];
    Object.assign(L, { s0, s1: s0 + L.rec.length, last: i + tail.length });
    for (const st of L.stops) st.s = s0 + L.rec.stops[st.n][1];
    this.left = null;
    this._make(pieces);
  }

  // The route's stops ahead of s, each { id, name, target (where the front stops), request, n (its index in the route's
  // stops), dep and trip (a run's: its departure in the timetable or null, its trip's index) }: the placement's stop of
  // that id along the ride (src/rideLists.js `stops`) where there is one near, else the route's own `s`. [] off the route,
  // but past its end (`left` 'end'): the route ends at its last stop's sign, and a tram stopping past the sign within the
  // stop's zone still stands at that stop (src/rideGame.js onRun, #1261)
  lineStops(lists, s, slack = 3) {
    if (!this.line || (this.left && this.left.why !== 'end')) return [];
    const out = [];
    for (const st of this.line.stops) {
      const m = lists?.stops.find((x) => x.id === st.id && Math.abs(x.s - st.s) < STOP_MATCH);
      // (a stop's sign is read on either pass of its edge, src/placementAlong.js sEither: where the ride passes it both
      // ways, the route and the track past its end, it may lie on the other pass; the stop's own point then)
      const target = !m ? st.s : Math.abs(m.target - m.s) < STOP_MATCH ? m.target : m.s;
      // Both ends on this pass or the ordinary stop without ends. A null start reads as metre zero in
      // the zone and access arithmetic; an end found on the next pass can be kilometres away (#1203).
      const local = (x) => x != null && Math.abs(x - target) <= PASS_NEAR;
      let p0 = m?.p0, p1 = m?.p1;
      // The first trip can enter the platform by another leg (Sídliště Petřiny, #1285).
      // A later pass of that stop has both ends. Transfer only their offsets from the same
      // directed stop point, and only if the end we did read here agrees.
      if (m && !m.pass && local(p0) !== local(p1)) {
        const here = this.route.pieces[this.route.index(m.s)];
        for (const q of lists.stops) {
          if (!q.pass || q.id !== m.id || q.p0 == null || q.p1 == null) continue;
          const there = this.route.pieces[this.route.index(q.s)];
          if (there.edge !== here.edge || there.dir !== here.dir) continue;
          const a = m.s + (q.p0 - q.s), b = m.s + (q.p1 - q.s);
          if (!local(a) || !local(b) || a < 0 || b <= a || b > this.route.length) continue;
          if (Math.abs(local(p0) ? p0 - a : p1 - b) > 1e-6) continue;
          p0 = a; p1 = b; break;
        }
      }
      const ends = local(p0) && local(p1);
      if (target >= s - slack) out.push({ id: st.id, name: m?.name ?? st.name, target, request: !!m?.request, placed: !!m, n: st.n, dep: st.dep, trip: st.trip,
        p0: ends ? p0 : undefined, p1: ends ? p1 : undefined, city: m?.band ? { vienna: m.vienna ?? null, band: m.band } : null });
    }
    return out;
  }

  _make(pieces) {
    this.route = new GraphRoute(this.graph, pieces);
    this.made = (this.made || 0) + 1; // (what reads along the route reads it again: src/rideLists.js)
    const last = this.route.pieces[this.route.pieces.length - 1];
    this.ended = !this.graph.next(last.exit).length && Math.abs(last.to - (last.dir > 0 ? this.graph.length[last.edge] : 0)) < 1e-6;
    if (this.place) { this.place.route = this.route; this.place.blocked = null; this.place.unlock(); }
  }

  // the route made again from the tram's piece on, as the switches lie now (on a timetable's route: its pieces on as
  // they are, the track past its end as the switches lie)
  remake() {
    const P = this.route.pieces, i = this.place.i, piece = (p) => [p.edge, p.dir, p.from, p.to];
    const kept = P.slice(0, i).map(piece);
    if (this.following && i < this.line.last) {
      const q = P[this.line.last];
      this._make([...kept, ...P.slice(i, this.line.last).map(piece), ...walk(this.graph, q.edge, q.dir, q.from, AHEAD)]);
      return;
    }
    const p = P[i];
    this._make([...kept, ...walk(this.graph, p.edge, p.dir, p.from, AHEAD + Math.abs(this.place.off - p.from))]);
  }

  // Back over the fork just taken. Once clear, the run's usual requests set the booked way again.
  // On a triangle drive into the first stub, back onto the second and drive out. Only remake the
  // track behind the car when it is standing entirely on the first stub. The cab stays at its offset.
  shuntStep(tram) {
    const h = this.shunt, P = this.place;
    const ready = ([sw, leg]) => sw.freeFor(P) && sw.request(leg, P) && sw.still;
    if (!h.triangle) {
      if (this.s > this.left.at - 1) {
        // A driver who stopped beyond the frog may have released the original lock.
        if (tram.eq.direction === -1 && this.s >= this.left.at && !ready(h.entry)) return 'wait';
        return 'back';
      }
      const p = this.route.pieces[P.i], q = this.line.rec.edges[h.fork - 1];
      if (q && p.edge === q[0] && p.dir === q[1]) this._join(h.fork - 1);
      else this.remake();
      this.shunt = null;
      return 'forward';
    }
    const { back, legs, into } = h.triangle;
    if (!h.backing) {
      const a = into.at(-1);
      if (P.edge !== a[0] || (P.off - a[2]) * a[1] < tram.length + 1) return 'enter';
      if (Math.abs(tram.v) > 0.05) return 'stop';
      if (!ready(legs[0]) || !ready(legs[1])) return 'wait';
      const pieces = back.map(([e, d, x, y]) => [e, -d, y, x]).reverse();
      const driven = Math.abs(P.off - a[2]);
      this._make(pieces);
      P.seek(this.route.pieces.at(-1).s0 + driven);
      this.left.at = 0;
      ready(legs[0]); ready(legs[1]);
      h.backing = true;
    }
    if (P.edge !== back.at(-1)[0] || this.s > this.route.pieces[0].s1 - 1) return 'back';
    if (Math.abs(tram.v) > 0.05) return 'stop';
    if (!ready(legs[2])) return 'wait';
    this.shunt = null;
    this.remake();
    this.ask();
    return 'forward';
  }

  // after each step of the tram: its requests ahead (the route's legs, or free the legs its way was made by: held for
  // it until it passes, #35), a timetable's route's end passed; a switch trailed on the way may have turned one the
  // route faces further on (a loop), and the route runs out
  tend() {
    // (past a timetable's route's end the track as the switches lie now: a loop's trailed on the way may have turned one)
    if (this.following && this.place.s > this.line.s1) { this._leave('end'); this.remake(); }
    // (off the route by a switch: on it again where the way meets it, #1261)
    if (this.shunt?.backing) return;
    if (this.left && this.left.why !== 'end' && !this.shunt) this.rejoin();
    // (a switch another tram holds: on a timetable's route the tram waits for it, as at a signal; free, its way is
    // made again as the switch lies)
    // (no further than the tram ahead, `lead` m on: src/cityTrams.js, a queued tram's requests)
    if (this.lead < REQUEST) this.place.unlockBeyond(this.lead, REQUEST);
    if (this.ask() !== null && !this.following) this.remake();
    if (this.place.blocked !== null) this.remake();
    else if (!this.ended && this.route.length - this.place.s < MORE) this.remake();
  }

  // the route's requests of the switches ahead (src/trackPlace.js requestAhead): held for the tram from their receivers
  // on, RECEIVER m before them (#1254); `place.waitAt` where it must stand before one another tram holds, or (behind
  // one of the timetable's trams on its track, `tramAhead` m to its tail: src/cityTrams.js) the first one past that
  // tram, which takes it first
  ask() {
    const P = this.place, out = P.requestAhead(Math.min(REQUEST, this.lead ?? Infinity), RECEIVER + 1, RECEIVER);
    if (P.waitAt === null && this.tramAhead < REQUEST) {
      const at = P.facingAhead(this.tramAhead, REQUEST);
      if (at !== null && at - RECEIVER > P.s - 0.5) P.waitAt = at - RECEIVER;
    }
    return out;
  }

  get s() { return this.place.s; }
  // the end of the track the tram may not pass, as a route position, or Infinity
  get end() { return this.ended ? this.route.length : Infinity; }

  // [x, y, top of rail, roll] at route position s (src/models.js placeConsist's `at`)
  at(s, out = [0, 0, 0, 0]) {
    const R = this.route, q = Math.max(0, Math.min(R.length, s)), p = R.pieces[R.index(q)], off = p.from + (q - p.s0) * p.k;
    this.graph.pointAlong(p.edge, 0, off, out);
    out[2] = this._z(p.edge, off); out[3] = this._roll(p.edge, off, p.dir);
    return out;
  }

  _z(edge, off) {
    const z = this.zs.get(edge);
    if (!z) return NaN;
    const f = Math.min(z.length - 1, Math.max(0, off / this.step)), i = Math.min(z.length - 2, Math.floor(f));
    return z.length < 2 ? z[0] : z[i] + (z[i + 1] - z[i]) * (f - i);
  }

  height(s) { const R = this.route, q = Math.max(0, Math.min(R.length, s)), p = R.pieces[R.index(q)]; return this._z(p.edge, p.from + (q - p.s0) * p.k); }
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
  heading(s, span = 6, out = [0, 0]) {
    const a = this.at(s - span / 2, AT_A), b = this.at(s + span / 2, AT_B), l = hyp(b[0] - a[0], b[1] - a[1]) || 1;
    out[0] = (b[0] - a[0]) / l; out[1] = (b[1] - a[1]) / l;
    return out;
  }
  // the curve's radius at s (m), from the turn over `span` m (the build's curvature: over 16 m, src/route.js _radius)
  radiusAt(s, span = 10) {
    const a = this.heading(s - span / 2, 6, WAY_A), b = this.heading(s + span / 2, 6, WAY_B);
    // (past the track's end a chord has no length and no direction: straight, where atan2(0, -0) read a half turn, R 5 m)
    if (!(a[0] || a[1]) || !(b[0] || b[1])) return 1e6;
    const turn = Math.abs(Math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1]));
    return turn > 1e-5 ? span / turn : 1e6;
  }
  // the curve's radius at s for the derailment rule, of the track there over 16 m as the limits' (tools/cant.py). Not the
  // build's curve pieces (data/city.drive.json `curve`): a piece keeps its body's radius over its run in and out, and past
  // the turn into Myslíkova a tram in the 50 again derailed at 34 km/h on a R 23 m that had ended (#1475)
  radiusOf(s) { return this.radiusAt(s, 16); }
  // the cant at s (m, its size: src/route.js cantAt), the edge's own without the road's cross level (src/cityTracks.js
  // `lean`, its `kind`), 0 where the data has none
  cantAt(s) {
    const R = this.route, q = Math.max(0, Math.min(R.length, s)), p = R.pieces[R.index(q)];
    const l = this.leans.get(p.edge)?.find((x) => x.kind === 'cant'), n = l?.v.length;
    if (!n) return 0;
    const f = Math.max(0, Math.min(n - 1.001, (p.from + (q - p.s0) * p.k) / l.step)), i = Math.floor(f), u = f - i;
    return Math.abs((n < 2 ? l.v[0] : l.v[i] * (1 - u) + l.v[i + 1] * u) * l.unit);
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

  // The next switch the tram faces within `reach` m: { sw, s, dist, piece, legs (its legs, left to right), set (index
  // into legs), paths, at, corner }, or null. `paths`: the ways out of its corner, left to right, each { steps:
  // [[switch, leg], ...], name: 'left' | 'straight' | 'right' }; `at`: the path the switches lie in; `corner`: the
  // switches of the corner (1: a switch by itself, its paths its legs)
  nextSwitch(reach = 400) {
    const P = this.route.pieces, g = this.graph;
    for (let i = this.place.i; i < P.length - 1; i++) {
      const p = P[i];
      if (p.s1 - this.s > reach) break;
      if (!p.facing || p.s1 < this.s) continue;
      const here = this.at(p.s1), h = this.heading(p.s1 - 3);
      const side = (leg) => { const t = g.pointAlong(leg >> 1, leg & 1, LEG_LOOK); return h[0] * (t[1] - here[1]) - h[1] * (t[0] - here[0]); };
      const legs = this.legs?.get(p.facing.trunk) ?? [...p.facing.legs].sort((a, b) => side(b) - side(a));
      let paths = this._corner(p.facing);
      const corner = new Set(paths.flatMap((q) => q.steps.map((x) => x[0]))).size;
      if (corner < 2 && legs.length === 2) {
        const names = lampNames(g, p.facing, this.lampShows?.get(p.facing.trunk));
        paths = legs.map((leg) => ({ steps: [[p.facing, leg]], out: leg, name: names.get(leg) }));
      } else {
        if (corner < 2) paths = legs.map((leg) => ({ steps: [[p.facing, leg]], out: leg }));
        // (left to right by where each way out heads: LEG_LOOK m along its last leg, seen from the first switch)
        const turn = (q) => { const t = g.pointAlong(q.out >> 1, q.out & 1, LEG_LOOK), v = [t[0] - here[0], t[1] - here[1]]; return Math.atan2(h[0] * v[1] - h[1] * v[0], h[0] * v[0] + h[1] * v[1]); };
        for (const q of paths) q.turn = turn(q);
        if (corner >= 2) paths.sort((a, b) => b.turn - a.turn);
        // A whole corner keeps its exit names, including far left and far right.
        const off = paths.map((q) => Math.abs(q.turn)), k = off.indexOf(Math.min(...off));
        paths.forEach((q, j) => { q.name = j < k - 1 ? 'farLeft' : j < k ? 'left' : j > k + 1 ? 'farRight' : j > k ? 'right' : 'straight'; });
      }
      const at = paths.findIndex((q) => q.steps.every(([w, leg]) => w.set === leg));
      return { sw: p.facing, s: p.s1, dist: p.s1 - this.s, legs, set: legs.indexOf(p.facing.set), piece: i, paths, at, corner };
    }
    return null;
  }

  // The ways out of the corner faced at switch `sw`: [{ steps: [[switch, leg], ...], out (the last leg) }]; one per
  // leg where the switch stands by itself (on a depot's or a siding's track, or no other within GROUP m)
  _corner(sw, seen = new Set()) {
    const g = this.graph, Y = this.yard, out = [];
    seen.add(sw);
    for (const leg of sw.legs) {
      // (along the leg through the nodes with one way on: crossings, joints; to the next switch faced within GROUP m)
      let y = leg, d = 0, next = null;
      for (let n = 0; n < 12; n++) {
        d += g.length[y >> 1];
        if (d > GROUP) break;
        const x = y ^ 1, on = g.next(x);
        if (on.length > 1) { next = g.switchAt(x); break; }
        if (on.length !== 1) break;
        y = on[0];
      }
      const corner = Y && !Y.has(sw.trunk >> 1) && next && !seen.has(next) && !Y.has(next.trunk >> 1);
      if (!corner) { out.push({ steps: [[sw, leg]], out: leg }); continue; }
      for (const q of this._corner(next, seen)) out.push({ steps: [[sw, leg], ...q.steps], out: q.out });
    }
    seen.delete(sw);
    return out;
  }

  // Throw the next corner faced to its way out `to` (an index into its paths, left to right), or on to its next way;
  // `one`: its first switch alone (the switch iron, a contact in the wire), `to` then an index into its legs. False
  // where there is none, a tram stands over a switch or another's request holds one. Against a timetable's route the
  // ride leaves it.
  throwNext(to = null, reach = 400, one = false) {
    if (this.shunt?.backing) return false;
    const n = this.nextSwitch(reach);
    if (!n) return false;
    let steps;
    if (one || n.corner < 2) {
      steps = [[n.sw, n.legs[to === null ? (n.set + 1) % n.legs.length : Math.max(0, Math.min(n.legs.length - 1, to))]]];
    } else {
      const q = n.paths[to === null ? (Math.max(0, n.at) + 1) % n.paths.length : Math.max(0, Math.min(n.paths.length - 1, to))];
      steps = q.steps;
    }
    // (all of the corner or none: a switch a tram stands over or another tram holds keeps the corner as it lies)
    if (steps.some(([w, leg]) => w.set !== leg && (w.over > 0 || (w.lock && w.lock !== this.place)))) return false;
    // (held for the tram from its receiver on, as its route's requests are: thrown further off it is only set, #1254)
    const by = n.dist <= RECEIVER + 2 || steps.some(([w]) => w.lock === this.place) ? this.place : null;
    for (const [w, leg] of steps) if (!w.request(leg, by)) return false;
    if (this.following) {
      const P = this.route.pieces;
      for (const [w, leg] of steps) {
        const i = P.findIndex((p, j) => j >= n.piece && p.facing === w);
        if (i >= 0 && i <= this.line.last && P[i].leg !== leg) { this._leave('thrown', P[i].s1); break; }
        if (i < 0) break;
      }
    }
    this.thrown++;
    this.remake();
    return true;
  }
}
