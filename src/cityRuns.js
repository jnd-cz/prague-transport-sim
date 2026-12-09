// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's trams as vehicles on the city's track graph (#35, #985): each vehicle of the day's runs
// (src/gtfsRuns.js vehicleRuns: a run's trips cut at its depot breaks) drives out of its depot, runs its trips over
// their routes (data/city.routes.json by the trip's shape, tools/graph_routes.py), at each terminus goes on round the
// loop to its next trip's first stop and stands there until it departs, and after its last trip drives into its depot.
// Pure: no DOM and no drawing (src/cityDrive.js draws the ones near the player).
//
// What the timetable does not say, and the rule taken here:
// - **The way between two trips, and into and out of a depot:** the shortest over the graph (Ways), forward over its
//   passes the way trams run on each edge (data/city.speeds.json `dir`), reversing only at a track's dead end (a
//   single track's end: a bidirectional tram) and in a depot's yard (tools/stop_depots.py: the graph's track ends
//   within YARD m of the depot's stop, reversing within REVERSE m of them; tools/graph_drive.py drives the same). A
//   way that needs a reversal elsewhere (a triangle's) is not found: the vehicle is listed with its reason.
// - **Which hall track:** the yard's track end the shortest way reaches; the feed has no hall tracks.
// - **Where it waits at a terminus:** at the next trip's first stop, the loop driven on arrival (the feed has no
//   layover places); a stop shared by several waiting trams is not divided yet.
// - **The times between stops:** the feed's departures (`calls`), whole minutes, a run of stops sharing one spread by
//   their metres; the tram stands DWELL s before each where the time leaves it, accelerating and braking at ACC up to
//   VMAX between. Where the feed's time is shorter than that, the tram runs late until the next slack gives it back,
//   and a late arrival delays the turn and the next trip. Non-service moves drive at SLOW.
import { endKey } from './trackGraph.js';
import { GraphRoute } from './graphRoute.js';

export const YARD = 450;      // m: a depot's yard, the graph's track ends this near its stop (tools/stop_depots.py)
export const REVERSE = 150;   // m: reversing permitted at the graph's nodes this near a yard's track ends (the same)
export const SLOW = 20 / 3.6; // m/s: a non-service move (a loop, a depot run)
export const FAST = 40 / 3.6; // m/s: the fastest a turn drives where the layover is short
export const VMAX = 50 / 3.6; // m/s: the fastest a trip drives between its stops (the general limit, data/truth.json)
export const ACC = 1.0;       // m/s²: starting and braking
export const DWELL = 20;      // s a tram stands before a stop's departure
const TURN_COST = 300;        // m a reversal costs in the search
const BOUND = 25000;          // m: the longest way searched

// a small binary heap of [cost, key]
class Heap {
  constructor() { this.a = []; }
  get size() { return this.a.length; }
  push(c, k) {
    const a = this.a;
    a.push([c, k]);
    for (let i = a.length - 1; i > 0;) { const p = (i - 1) >> 1; if (a[p][0] <= a[i][0]) break; [a[p], a[i]] = [a[i], a[p]]; i = p; }
  }
  pop() {
    const a = this.a, top = a[0], last = a.pop();
    if (a.length) {
      a[0] = last;
      for (let i = 0; ;) {
        const l = 2 * i + 1, r = l + 1;
        let m = i;
        if (l < a.length && a[l][0] < a[m][0]) m = l;
        if (r < a.length && a[r][0] < a[m][0]) m = r;
        if (m === i) break;
        [a[m], a[i]] = [a[i], a[m]];
        i = m;
      }
    }
    return top;
  }
}

// The ways a tram drives between two places of the graph, as segments of pieces [[edge, dir, from, to], ...] (a new
// segment after each reversal), or null
export class Ways {
  // `graph`: TrackGraph; `way`: per edge the way trams run on it (1, -1, 0 both); `depots`: [{ name, x, y }] (their stops);
  // `deadEnds`: reversing at a track's dead end (false: nowhere but in the depots' yards, as the player's one-ended
  // tram drives, src/ridePlan.js); `bound`: the longest way searched (m)
  constructor(graph, way, depots, { deadEnds = true, bound = BOUND } = {}) {
    this.g = graph;
    this.way = way;
    this.deadEnds = deadEnds;
    this.bound = bound;
    this.yards = new Map();  // depot -> the end keys of its yard's track ends
    this.rev = new Set();    // the nodes where reversing is permitted besides the dead ends
    const g = graph, ends = [];
    for (let e = 0; e < g.edgeCount; e++) for (const side of [0, 1]) {
      const k = endKey(e, side), n = g.nodeAt(k);
      if (g.nodeKind[n] === 'end' && !g.next(k).length) ends.push(k);
    }
    for (const d of depots) {
      const ks = ends.filter((k) => { const n = g.nodeAt(k); return Math.hypot(g.nodeX[n] - d.x, g.nodeY[n] - d.y) <= YARD; });
      if (!ks.length) continue;
      this.yards.set(d.name, new Set(ks));
      for (const k of ks) {
        const n0 = g.nodeAt(k);
        for (let n = 0; n < g.nodeX.length; n++) if (Math.hypot(g.nodeX[n] - g.nodeX[n0], g.nodeY[n] - g.nodeY[n0]) <= REVERSE) this.rev.add(n);
      }
    }
  }

  _dir(y) { return (y & 1) ? -1 : 1; } // entering an edge at its end y & 1 runs it that way

  // entering edge y >> 1 at its end y & 1 from `node`: the way trams run on it, or a yard's tracks
  _allowed(y, node) {
    const w = this.way[y >> 1];
    return !w || w === this._dir(y) || this.rev.has(node);
  }

  // `from`: { edge, dir, off } or { yard: depot }; `to`: { edge, dir, off } or { yard: depot }
  find(from, to) {
    const g = this.g, L = g.length;
    if (from.edge !== undefined && to.edge === from.edge && to.dir === from.dir && (to.off - from.off) * from.dir >= -1e-6) {
      return [[[from.edge, from.dir, from.off, to.off]]];
    }
    const goalYard = to.yard !== undefined ? this.yards.get(to.yard) : null;
    if (to.yard !== undefined && !goalYard) return null;
    const best = new Map(), prev = new Map(), heap = new Heap();
    const enter = (y, c, p, rev) => {
      if (c > this.bound || (best.has(y) && best.get(y) <= c)) return;
      best.set(y, c);
      prev.set(y, [p, rev]);
      heap.push(c, y);
    };
    // from an edge's end x reached at cost c, by entry p (-1: the start)
    const leave = (x, c, p) => {
      const n = g.nodeAt(x);
      for (const y of g.next(x)) if (this._allowed(y, n)) enter(y, c, p, false);
      if (this.rev.has(n) || (this.deadEnds && !g.next(x).length)) enter(x, c + TURN_COST, p, true);
    };
    if (from.yard !== undefined) {
      const ys = this.yards.get(from.yard);
      if (!ys) return null;
      for (const y of ys) enter(y, 0, -1, false);
    } else {
      leave(endKey(from.edge, from.dir > 0 ? 1 : 0), from.dir > 0 ? L[from.edge] - from.off : from.off, -1);
    }
    let done = null, doneCost = Infinity;
    while (heap.size) {
      const [c, y] = heap.pop();
      if (c > best.get(y)) continue;
      if (c >= doneCost) break;
      const e = y >> 1, d = this._dir(y);
      if (goalYard ? goalYard.has(y ^ 1) : e === to.edge && d === to.dir) {
        const t = c + (goalYard ? L[e] : d > 0 ? to.off : L[e] - to.off);
        if (t < doneCost) { doneCost = t; done = y; }
      }
      leave(y ^ 1, c + L[e], y);
    }
    if (done === null) return null;
    // the entries back to the start, then the pieces forward
    const chain = [];
    for (let y = done; y !== -1; y = prev.get(y)[0]) chain.push(y);
    chain.reverse();
    const segs = [[]];
    if (from.yard === undefined) segs[0].push([from.edge, from.dir, from.off, from.dir > 0 ? L[from.edge] : 0]);
    chain.forEach((y, i) => {
      const e = y >> 1, d = this._dir(y), a = d > 0 ? 0 : L[e];
      if (prev.get(y)[1] && segs[segs.length - 1].length) segs.push([]);
      const b = i === chain.length - 1 && !goalYard ? to.off : d > 0 ? L[e] : 0;
      segs[segs.length - 1].push([e, d, a, b]);
    });
    return segs.map(drop0).filter((s) => s.length);
  }
}

// pieces of no length dropped (a start at an edge's end, a goal at one), one kept where all are
function drop0(ps) {
  const out = ps.filter((p) => Math.abs(p[3] - p[2]) > 1e-6);
  return out.length ? out : ps.slice(0, 1);
}

// s along a stretch of `d` m driven in `T` s from a stand to a stand, at time τ: a trapezoid of ACC, a triangle
// where T is short for it
export function along(d, T, tau) {
  if (d <= 0) return 0;
  if (T <= 0 || tau >= T) return d;
  if (tau <= 0) return 0;
  let a = ACC, v;
  const q = a * a * T * T - 4 * a * d;
  if (q >= 0) v = (a * T - Math.sqrt(q)) / 2;
  else { v = 2 * d / T; a = 2 * v / T; } // (the triangle the time allows)
  const ta = v / a;
  if (tau < ta) return 0.5 * a * tau * tau;
  if (tau > T - ta) return d - 0.5 * a * (T - tau) * (T - tau);
  return 0.5 * a * ta * ta + v * (tau - ta);
}

// the time a non-service move of `d` m takes at SLOW
const slowTime = (d) => d / SLOW + SLOW / ACC;
// the shortest time a trip drives `d` m between two stands
const driveTime = (d) => (d > 0 ? d / VMAX + VMAX / ACC : 0);

// A day's vehicles as moves over the graph: { kind: 'out' | 'trip' | 'turn' | 'in', segs: [GraphRoute ...], t0, t1,
// trip, knots: [[s, t], ...] (a trip's: where the tram departs from at the time) }
export class Fleet {
  // `ways`: Ways; `routes`: data/city.routes.json `routes`; `day`: the worker's answer (src/runCards.js readRuns with
  // calls and ids): `runs`, `trips` [[id, line, first, dep, last, arr, head, shape], ...], `callStops`, `stopIds`, `calls`
  constructor(ways, routes, day) {
    this.ways = ways;
    this.g = ways.g;
    this.shapes = new Map(routes.filter((r) => r.status === 'covered').map((r) => [r.shape, r]));
    this.trip = new Map();
    day.trips.forEach((t, i) => this.trip.set(t[0], { i, id: t[0], line: t[1], dep: t[3], arr: t[5], head: t[6], shape: t[7] }));
    this.day = day;
    this.vehicles = [];
    for (const r of day.runs) for (const v of r.vehicles) {
      const trips = v.trips.map((id) => this.trip.get(id)).filter(Boolean);
      if (!trips.length) continue;
      this.vehicles.push({ run: r.number, digit: v.digit ?? r.digit, depot: v.depot, depotIn: v.depotIn || v.depot, line: trips[0].line,
        trips, t0: trips[0].dep, t1: trips[trips.length - 1].arr, plan: null, why: null });
    }
    this.cache = new Map(); // the ways between shapes and depots, by their ends
  }

  // the vehicles on the way at time t (its pull-out begun, its pull-in not ended), their plans made
  at(t) {
    const out = [];
    for (const v of this.vehicles) {
      if (t < v.t0 - 1800 || t > v.t1 + 1800) continue;
      const p = this.plan(v);
      if (p && t >= p[0].t0 && t <= p[p.length - 1].t1) out.push(v);
    }
    return out;
  }

  _way(key, from, to) {
    if (!this.cache.has(key)) {
      const segs = this.ways.find(from, to);
      this.cache.set(key, segs && segs.map((s) => new GraphRoute(this.g, s)));
    }
    return this.cache.get(key);
  }

  // a vehicle's moves (made once), or null with `why`
  plan(v) {
    if (v.plan || v.why) return v.plan;
    const moves = [], fail = (why) => { v.why = why; return null; };
    const recs = v.trips.map((t) => this.shapes.get(t.shape));
    const k = recs.findIndex((r) => !r);
    if (k >= 0) return fail(`trip ${v.trips[k].id}: its shape ${v.trips[k].shape} is no route over the graph`);
    const head = (r) => { const e = r.edges[0]; return { edge: e[0], dir: e[1], off: e[2] }; };
    const tail = (r) => { const e = r.edges[r.edges.length - 1]; return { edge: e[0], dir: e[1], off: e[3] }; };
    // out of the depot
    const out = this._way(`${v.depot}>${recs[0].shape}`, { yard: v.depot }, head(recs[0]));
    if (!out) return fail(`no way out of depot ${v.depot} to ${recs[0].shape}'s start`);
    const tOut = slowTime(out.reduce((t, R) => t + R.length, 0));
    let t = v.trips[0].dep - tOut - DWELL;
    for (const R of out) { moves.push({ kind: 'out', segs: [R], t0: t, t1: t + slowTime(R.length) }); t += slowTime(R.length); }
    let ready = t; // (when the tram can start its next trip: a late one later than its departure)
    v.late = 0;    // s: the latest it ends a trip past the timetable's arrival
    for (let i = 0; i < recs.length; i++) {
      const trip = v.trips[i], r = recs[i], K = this._knots(trip, r, ready), end = K[K.length - 1][1];
      moves.push({ kind: 'trip', segs: [this._tripRoute(r)], t0: K[0][1], t1: end, trip, knots: K });
      v.late = Math.max(v.late, end - trip.arr);
      ready = end;
      if (i === recs.length - 1) break;
      const turn = this._way(`${r.shape}>${recs[i + 1].shape}`, tail(r), head(recs[i + 1]));
      if (!turn) return fail(`no way from ${r.shape}'s end to ${recs[i + 1].shape}'s start without reversing off a dead end or a yard`);
      // (from its arrival, at SLOW where the layover leaves the time, else as fast as it does up to FAST; it stands at
      // the next trip's first stop until that departs. Where even FAST does not fit, the next trip starts late from it:
      // `late` s, and the plan's next move begins before this one ends)
      const d = turn.reduce((x, R) => x + R.length, 0);
      if (d < 0.5) continue;
      const room = v.trips[i + 1].dep - DWELL - end;
      const T = slowTime(d) <= room ? slowTime(d) : Math.max(room, d / FAST + FAST / ACC);
      let tt = end;
      for (const R of turn) { const dt = T * R.length / d; moves.push({ kind: 'turn', segs: [R], t0: tt, t1: tt + dt }); tt += dt; }
      ready = tt;
    }
    const last = recs[recs.length - 1];
    const inn = this._way(`${last.shape}>${v.depotIn}`, tail(last), { yard: v.depotIn });
    if (!inn) return fail(`no way from ${last.shape}'s end into depot ${v.depotIn}`);
    t = ready + DWELL;
    for (const R of inn) { moves.push({ kind: 'in', segs: [R], t0: t, t1: t + slowTime(R.length) }); t += slowTime(R.length); }
    v.plan = moves;
    return moves;
  }

  _tripRoute(r) {
    if (!this.cache.has(r.shape)) this.cache.set(r.shape, new GraphRoute(this.g, r.edges.map((e) => e.slice(0, 4))));
    return this.cache.get(r.shape);
  }

  // [[s, departure], ...]: the trip's calls (the feed's stops and departures) matched in order to its route's stops,
  // from the route's start to its end, none sooner than the tram can drive it (from `ready` on)
  _knots(trip, r, ready = -Infinity) {
    const ids = this.day.stopIds, calls = this.day.callStops?.[trip.i], times = this.day.calls?.[trip.i];
    const out = [];
    if (ids && calls && times) {
      let j = 0;
      for (let c = 0; c < calls.length; c++) {
        const id = ids[calls[c]];
        let k = j;
        while (k < r.stops.length && r.stops[k][0] !== id) k++;
        if (k < r.stops.length) { out.push([r.stops[k][1], times[2 * c + 1]]); j = k + 1; }
      }
    }
    if (out.length < 2) out.splice(0, out.length, [0, trip.dep], [r.length, trip.arr]);
    // (the feed's times are whole minutes: stops a few hundred metres apart share one. Each run of a time is spread
    // by the metres over to the next time, or from the time before where the run ends the trip)
    for (let i = 0; i < out.length;) {
      let j = i;
      while (j + 1 < out.length && out[j + 1][1] === out[i][1]) j++;
      if (j > i) {
        const [a, b] = j + 1 < out.length ? [i, j + 1] : [i - 1, j];
        if (a >= 0) {
          const [sa, ta] = out[a], [sb, tb] = out[b];
          for (let k = Math.max(a + 1, i); k < (b === j + 1 ? j + 1 : j); k++) out[k][1] = ta + (tb - ta) * (out[k][0] - sa) / ((sb - sa) || 1);
        }
      }
      i = j + 1;
    }
    // (from the route's start and to its end, where its first and last stops stand off them)
    if (out[0][0] > 0.5) out.unshift([0, out[0][1] - driveTime(out[0][0])]);
    const z = out[out.length - 1];
    if (r.length - z[0] > 0.5) out.push([r.length, z[1] + driveTime(r.length - z[0])]);
    out[0][1] = Math.max(out[0][1], ready);
    for (let i = 0; i + 1 < out.length; i++) out[i + 1][1] = Math.max(out[i + 1][1], out[i][1] + driveTime(out[i + 1][0] - out[i][0]));
    return out;
  }

  // Where vehicle v is at time t: { move, R (the GraphRoute it is on), s, standing } or null (in its depot)
  where(v, t) {
    const p = this.plan(v);
    if (!p || t < p[0].t0 || t > p[p.length - 1].t1) return null;
    let m = p[0];
    for (const x of p) { if (x.t0 <= t) m = x; else break; }
    const R = m.segs[0];
    if (m.kind !== 'trip') {
      const T = m.t1 - m.t0;
      return { move: m, R, s: along(R.length, T, t - m.t0), standing: t >= m.t1 };
    }
    const K = m.knots;
    if (t <= K[0][1]) return { move: m, R, s: K[0][0], standing: true };
    for (let i = 0; i < K.length - 1; i++) {
      const [s0, t0] = K[i], [s1, t1] = K[i + 1];
      if (t > t1) continue;
      const arrive = t1 - Math.min(DWELL, Math.max(0, t1 - t0 - driveTime(s1 - s0))); // (it stands DWELL s before the next departure where the time leaves it)
      return { move: m, R, s: s0 + along(s1 - s0, arrive - t0, t - t0), standing: t >= arrive };
    }
    return { move: m, R, s: K[K.length - 1][0], standing: true };
  }
}
