// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's trams as vehicles on the city's track graph (#35, #985): each vehicle of the day's runs
// (src/gtfsRuns.js vehicleRuns: a run's trips cut at its depot breaks) drives out of its depot, runs its trips over
// their routes (data/city.routes.json by the trip's shape, tools/graph_routes.py), at each terminus goes on round the
// loop onto a resting track and waits there for its next trip, and after its last trip drives into its depot.
// Pure: no DOM and no drawing (src/cityDrive.js draws the ones near the player).
//
// What the timetable does not say, and the rule taken here:
// - **The way between two trips, and into and out of a depot:** the shortest over the graph (Ways), forward over its
//   passes the way trams run on each edge (data/city.speeds.json `dir`), reversing only at a track's dead end (a
//   single track's end: a bidirectional tram) and in a depot's yard (tools/stop_depots.py: the graph's track ends
//   within YARD m of the depot's stop, reversing within REVERSE m of them; tools/graph_drive.py drives the same). A
//   way that needs a reversal elsewhere (a triangle's) is not found: the vehicle is listed with its reason.
// - **Which hall track:** the yard's track end the shortest way reaches; the feed has no hall tracks.
// - **Where it waits at a terminus** (#1161; the feed has no layover places): on a track of the loop
//   (data/city.rests.json, tools/loop_rests.py: its line's by the facts or the maintainer's rule, else the first stop
//   itself), behind the trams waiting there before it (GAP m apart, each its length: a single car or a pair, data/truth.json
//   singleCars), moving up as each before it leaves, and on to the first stop `approach` s before its departure (the
//   maintainer, #940). A line the facts give several tracks takes the emptiest of them (the user, #1161: line 19 at
//   Depo Hostivař). A dispatcher's choice where the line's track will not do: a tram that would wait behind one
//   leaving after it, or find the track full, takes another track of the loop that has neither; where there is none
//   it waits on its own (a single track: the one behind leaves after the one in front, late if it must; the
//   maintainer, #1161). A track a fact gives another line it takes only so as not to be held, "if it helps to depart in
//   time" (the maintainer, 2026-12-29, #1608), where it stands clear of the switches there, never for want of room
//   (`othersTracks`, #1608: line 17 stood on line 3's at Březiněveská for 31 of its 92 waits). The player's vehicle (`ours`)
//   keeps to its line's track wherever a fact names it, behind its own line if it must (the maintainer, 2026-12-24, #733),
//   but for a track the fact gives as its overflow where that is full. A fact may give a track the timetable's platform
//   does not lead to: the trip ends at that track's own platform (Vozovna Pankrác's 18, the maintainer, 2026-12-29, #1608).
//   A terminus the file does not know (another day's feed) or no way onto its tracks: the first stop.
// - **The tracks at a terminus** (#1161; the maintainer: each tram arriving on time leaves on time, keeping its run:
//   the run stays with the tram while it is out of its depot, and a terminus lets the trams pass each other by its
//   tracks): before the day is planned, the timetable's turns are played through in the order the trams arrive, each
//   onto the track of its terminus that, with the queues played on until it leaves, holds the fewest trams behind one
//   leaving after them (`_reshuffle`), the line's own among equals. That track is the plan's first choice. A platform
//   track whose trams wait behind their platform (`stop` in the file: they move onto it `approach` s before leaving,
//   the maintainer, #1161) frees its place as a loop track does; one whose trams wait at the stop, when they leave.
//   Where such a track runs out of room as the next tram comes, the ones waiting pull up onto the platform, to `pull`
//   (5 m short of the stop sign) or as far as the trams need to fit (the maintainer, #1161; `_pullUp`). A tram at its
//   last stop lets its passengers off before it needs its place: choosing a track, one leaving within SETTLE s does
//   not count against the room, and the newcomer waits at its stop for it (Dědina, Spořilov).
//   Where the turn's own tracks would hold a tram SPARE_GAIN s and more, it takes a spare (the file's `off`: another
//   line's track, the opposite loop, one of none's; the maintainer, #1161): its trip in leaves its route after the stop
//   before its last for the spare's platform (`alight`), its next trip starts at the platform it boards at (`board`)
//   and joins its route at its second stop (`_spareWay`, `_joinRoute`). So where it would stand across the way out of the
//   ones before it (`_wayOut`): it waits before that, in the street, and counts as held till the first of them leaves.
//   The vehicle the player drives (`ours`) takes no spare, which its chain of trips cannot follow: a tram it would stand
//   behind takes the spare instead (`_mine`, #1017).
//   Where every track is too full, the one the tram sticks out of least (`overfill`, #1017).
// - **Into the depot past the resting trams** (#1017): a pull-in goes round the track a tram rests on, by another track
//   of the terminus up to IN_ROUND m longer; where each has one, behind the one that leaves first (`_pullIn`).
// - **The times between stops:** the feed's departures (`calls`), whole minutes, a run of stops sharing one spread by
//   their metres; the tram stands DWELL s before each where the time leaves it, accelerating and braking at ACC up to
//   VMAX between. Where the feed's time is shorter than that, the tram runs late until the next slack gives it back,
//   and a late arrival delays the turn and the next trip. The depot runs drive at the track's limits, a pull-out
//   arriving RESERVE of its drive early (#1247); the loops and the moves on a terminus's tracks at SLOW.
import { endKey } from './trackGraph.js';
import { GraphRoute } from './graphRoute.js';
import { callsOn } from './cityRun.js';
import { limitsAlong } from './edgeLimits.js';
import { T3, COUPLING_GAP } from './tram.js';

export const YARD = 450;      // m: a depot's yard, the graph's track ends this near its stop (tools/stop_depots.py)
export const REVERSE = 150;   // m: reversing permitted at the graph's nodes this near a yard's track ends (the same)
export const SLOW = 20 / 3.6; // m/s: a non-service move (a loop, a depot run)
export const FAST = 40 / 3.6; // m/s: the fastest a turn drives where the layover is short
export const VMAX = 50 / 3.6; // m/s: the fastest a trip drives between its stops (the general limit, data/truth.json)
export const ACC = 1.0;       // m/s²: starting and braking
export const DWELL = 20;      // s a tram stands before a stop's departure
export const RESERVE = 0.15;  // a pull-out's time reserve for delays on its way, a share of its drive (_begin, #1247)
export const RESERVE_MAX = 300; // s: the most of it
const SETTLE = 120;           // s: a tram at its last stop lets its passengers off before it needs its place on the
                              // track: one leaving within it does not count against the room, the newcomer waiting at its
                              // stop for it (Dědina's 20/6 at 19:00 behind 20/3 leaving at 19:02, the maintainer, #1161)
const SPARE_GAIN = 60;         // s: a spare track (off the timetable's platforms) only where it saves a tram this long
const FOUL = 2.3;             // m between two tracks' centre lines under which a tram on one stands in the way of the other
                              // (src/cityTrams.js's)
const OUT_LOOK = 150;         // m of the next trip a tram queueing at a terminus keeps clear for those before it (_wayOut)
const NO_ROOM = 1e6;          // s: another line's track by a fact the tram would not fit on, so taken only where there is none else
const TURN_COST = 300;        // m a reversal costs in the search
const BOUND = 25000;          // m: the longest way searched
const SAME = 1;               // m: a goal this little behind the start is the same place (Ways.find; src/cityRun.js's too)
const IN_ROUND = 1500;        // m more than the shortest a pull-in drives round a track of the terminus another stands on
const OVER = 10;              // m: how far a queue overfills a track counts in steps this long (overfill)
const GAP = 3;                // m between two trams waiting one behind the other (tools/loop_rests.py QUEUE_GAP)
const SLACK = 1.8, EXTRA = 100; // a resting track is taken on a way up to SLACK times the plain turn + EXTRA m (the
                                // ways round tools/loop_rests.py found its tracks on)

// a route's first and last place as a Ways end
const head = (r) => { const e = r.edges[0]; return { edge: e[0], dir: e[1], off: e[2] }; };
const tail = (r) => { const e = r.edges[r.edges.length - 1]; return { edge: e[0], dir: e[1], off: e[3] }; };
// how far `m` metres of trams reach past a track's room, in steps of OVER, 0 where they fit. (A yes or no before: Kotlářka's
// outer track, 2.8 m short for a two-car set, stood empty while the inner one took four, the fourth across the switch to the
// stop; a player arriving waited 8 to 11 min before it, 18 December 2026, #1017)
const overfill = (m, room) => Math.max(0, Math.ceil((m - room) / OVER));
// a before b, compared element by element
const before = (a, b) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i]; return false; };
// route R from `s` on, then route C (which starts where R ends), as one route (and src/cityTrams.js's way on, #1272)
export function joined(g, R, s, C) {
  const i = R.index(s), p = R.pieces[i];
  const ps = [[p.edge, p.dir, p.from + (s - p.s0) * p.k, p.to], ...R.pieces.slice(i + 1).map((q) => [q.edge, q.dir, q.from, q.to])];
  for (const q of C.pieces) {
    const z = ps[ps.length - 1];
    if (z[0] === q.edge && z[1] === q.dir) z[3] = q.to; else ps.push([q.edge, q.dir, q.from, q.to]);
  }
  return new GraphRoute(g, ps.filter((q, k, all) => all.length === 1 || Math.abs(q[3] - q[2]) > 1e-6));
}
// route R up to `s`, then route C (which starts where R is at s), as one route
function upTo(g, R, s, C) {
  const ps = [];
  for (const p of R.pieces) {
    if (p.s0 >= s - 1e-6) break;
    ps.push([p.edge, p.dir, p.from, p.s1 > s ? p.from + (s - p.s0) * p.k : p.to]);
  }
  for (const q of C.pieces) {
    const z = ps[ps.length - 1];
    if (z && z[0] === q.edge && z[1] === q.dir && Math.abs(z[3] - q.from) < 0.5) z[3] = q.to; else ps.push([q.edge, q.dir, q.from, q.to]);
  }
  return new GraphRoute(g, ps.filter((q, k, all) => all.length === 1 || Math.abs(q[3] - q[2]) > 1e-6));
}
// a place [edge, dir, offset] of the file as a way's end
const pt = (x) => ({ edge: x[0], dir: x[1], off: x[2] });
// a resting track's place on the graph, whichever terminus names it
const trackKey = (tr) => `${tr.edge}.${tr.dir}.${Math.round(tr.front)}`;

// A terminus's tracks (a place of data/city.rests.json) a line's trams rest on, by index: its own, by a fact, the
// maintainer's rule or as the only one its platform leads to (`by`); none where the file does not know the line. `overflow`:
// the ones a fact lets it take where its own is full (Vozovna Pankrác's 18, the maintainer, 2026-12-29, #1608)
const tracksOf = (x) => x.tracks || (x.track === undefined ? [] : [x.track]);
const ownTracks = (p, line) => tracksOf(p.lines?.[line] || {}), overflowTracks = (p, line) => p.lines?.[line]?.overflow || [];
// the tracks a fact gives other lines there and not this one
function othersTracks(p, line) {
  const own = ownTracks(p, line), out = new Set();
  for (const [l, x] of Object.entries(p.lines || {})) if (l !== line && x.by === 'fact') for (const k of tracksOf(x)) if (!own.includes(k)) out.add(k);
  return out;
}
// what a tram of `line` standing on track k is told by (window.game's restTrack, tools/bench/terminus_tracks.js): { line, by
// ('fact', 'rule', 'only' or null: how its own track is known), own (whether k is one), overflow (k is the one it takes where
// its own is full; else not there), tracks (its own ones' names), theirs
// (the lines a fact gives track k, where it is not this one's) }
function whoseTrack(p, line, k) {
  const own = ownTracks(p, line), at = own.includes(k);
  return { line, by: p.lines?.[line]?.by ?? null, own: at, ...(overflowTracks(p, line).includes(k) ? { overflow: true } : {}), tracks: own.map((q) => p.tracks[q].name),
    theirs: at ? [] : Object.entries(p.lines || {}).filter(([l, x]) => l !== line && x.by === 'fact' && tracksOf(x).includes(k)).map(([l]) => l) };
}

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

  // `from`: { edge, dir, off } or { yard: depot }; `to`: { edge, dir, off } or { yard: depot }; `avoid`: a Set of edges
  // not to pass
  find(from, to, avoid = null) {
    const g = this.g, L = g.length;
    // (a goal up to SAME m behind the start is where it stands: two lines' routes end and begin at one stop a few cm
    // apart. Read as behind it, line 5's trams going on as line 6 at Nádraží Holešovice went 4.3 km round the block for
    // 4 cm, and line 9's as line 10 at Nákladové nádraží Žižkov 8.9 km for 2 cm: 240 turns of 18 December 2026, 9 to
    // 13 min late each, #1017)
    if (from.edge !== undefined && to.edge === from.edge && to.dir === from.dir && (to.off - from.off) * from.dir >= -SAME) {
      return [[[from.edge, from.dir, from.off, (to.off - from.off) * from.dir > 0 ? to.off : from.off]]];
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
      for (const y of g.next(x)) if (this._allowed(y, n) && !avoid?.has(y >> 1)) enter(y, c, p, false);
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

// A day's vehicles as moves over the graph: { kind: 'out' | 'trip' | 'turn' | 'rest' | 'in', segs: [GraphRoute ...], t0, t1,
// trip, knots: [[s, t], ...] (a trip's: where the tram departs from at the time), legs (a rest's: [{ t0, t1, s0, s1 }],
// where it drives between its stands) }. The day is planned at once, in the order the trams arrive at their termini, so
// that each finds the ones waiting there before it.
// A stretch driven at the track's limits from a stand to a stand (#1195; the maintainer on its PR, 2026-12-10: the
// timetable's trams keep close to their speed limit and wait at the stop for their departure): `lim.at(s)` km/h along
// the route, the speed up and down by ACC. { total (s), pos(τ): m from s0 at time τ, when(s): the time it is there }, a metre a step.
export function runProfile(lim, s0, s1) {
  const n = Math.max(1, Math.ceil(s1 - s0)), ds = (s1 - s0) / n;
  const v = new Float32Array(n + 1), T = new Float32Array(n + 1);
  for (let i = 1; i < n; i++) v[i] = Math.min(lim.at(s0 + i * ds) / 3.6, Math.sqrt(v[i - 1] * v[i - 1] + 2 * ACC * ds));
  for (let i = n - 1; i > 0; i--) v[i] = Math.min(v[i], Math.sqrt(v[i + 1] * v[i + 1] + 2 * ACC * ds));
  for (let i = 0; i < n; i++) T[i + 1] = T[i] + (2 * ds) / Math.max(0.2, v[i] + v[i + 1]);
  return { total: T[n], when(s) { const x = Math.max(0, Math.min(n, (s - s0) / ds)), i = Math.min(n - 1, Math.floor(x)); return T[i] + (T[i + 1] - T[i]) * (x - i); }, pos(tau) {
    if (tau <= 0) return 0;
    if (tau >= T[n]) return s1 - s0;
    let lo = 0, hi = n;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (T[mid] <= tau) lo = mid; else hi = mid; }
    // (within the metre the speed changes evenly: from v[lo] by a = (v[hi]² - v[lo]²) / 2 ds)
    const a = (v[hi] * v[hi] - v[lo] * v[lo]) / (2 * ds), u = tau - T[lo];
    return Math.min((lo + 1) * ds, lo * ds + v[lo] * u + 0.5 * a * u * u);
  } };
}

// The limits `lim` along a route of `length` m as a tram `len` m long keeps them: at front s the lowest a metre each
// from its rear to its front, as our tram's (src/rideGame.js limitUnder): a restriction holds from the front's entry
// until the rear has left it (data/truth.json restriction-start-end, D 1/2 § 25.1). Read at the front alone, a tram of
// line 6 sped up to 30 and then 50 km/h with both cars still on Strossmayerovo náměstí's switches (a player's note
// fb-20261219-084023, #733)
export function heldBehind(lim, length, len) {
  const n = Math.ceil(length) + 1, back = Math.max(0, Math.ceil(len)), out = new Float32Array(n), q = new Int32Array(n);
  let a = 0, b = 0; // (the metres that may yet be the lowest, their limits rising: q[a..b))
  for (let m = 0; m < n; m++) {
    const v = lim.at(m);
    while (b > a && lim.at(q[b - 1]) >= v) b--;
    q[b++] = m;
    while (q[a] < m - back) a++;
    out[m] = lim.at(q[a]);
  }
  return { at: (s) => out[Math.max(0, Math.min(n - 1, Math.floor(s)))] };
}

// A vehicle's cars (data/truth.json singleCars): one where the fact names its first trip's line or it is a run going
// into or out of the night, else two; one without the fact. The timetable's trams and ours (src/cityDrive.js, #1285
// point 5) by the one rule
export function carsOf(single, line, night = false) {
  return !single || (night && single.nightRuns) || (single.lines || []).some((l) => String(l) === String(line)) ? 1 : 2;
}

export class Fleet {
  // `ways`: Ways; `routes`: data/city.routes.json `routes`; `day`: the worker's answer (src/runCards.js readRuns with
  // calls and ids): `runs`, `trips` [[id, line, first, dep, last, arr, head, shape, low floor], ...], `callStops`, `stopIds`, `calls`;
  // `rests`: data/city.rests.json (null: each tram waits at its next trip's first stop); `single`: data/truth.json
  // singleCars (null: every tram a single car); `ours`: the first trip of the vehicle the player drives, which keeps to its
  // line's track where a fact names it (`_open`) and takes no spare track: its run keeps its trips' platforms (src/cityRun.js), so a spare's platform was another's place, and
  // 26/18 drove behind 26/20 all day, 8 to 18 min late (#1017)
  // `limits`: data/city.limits.json (null: a trip's stretch spread evenly over its time in the timetable, as before #1195)
  // `works`: a vehicle of the day the timetable does not have, on its own sheet (src/greasingCar.js: a record as below, its
  // trips with their `drive`, its routes among `routes`), planned among the others; null: none
  constructor(ways, routes, day, { rests = null, single = null, limits = null, ours = null, works = null } = {}) {
    this.limits = limits;
    this.ours = ours;
    this.lims = new WeakMap();  // a route -> by a tram's cars, its limits along it as that tram keeps them (heldBehind)
    this.runs = new WeakMap();  // a route -> Map(`s0|s1|cars` -> its stretch's profile)
    this.runBy = new WeakMap(); // (_runOf)
    this.ways = ways;
    this.g = ways.g;
    this.shapes = new Map(routes.filter((r) => r.status === 'covered').map((r) => [r.shape, r]));
    this.trip = new Map();
    day.trips.forEach((t, i) => this.trip.set(t[0], { i, id: t[0], line: t[1], dep: t[3], arr: t[5], head: t[6], shape: t[7], low: t[8] }));
    this.day = day;
    this.vehicles = [];
    for (const r of day.runs) for (const v of r.vehicles) {
      const trips = v.trips.map((id) => this.trip.get(id)).filter(Boolean);
      if (!trips.length) continue;
      const cars = carsOf(single, trips[0].line, r.night);
      this.vehicles.push({ run: r.number, digit: v.digit ?? r.digit, depot: v.depot, depotIn: v.depotIn || v.depot, line: trips[0].line,
        night: !!r.night, cars, trips, t0: trips[0].dep, t1: trips[trips.length - 1].arr, plan: null, why: null });
    }
    if (works) this.vehicles.push(works);
    this.cache = new Map(); // the ways between shapes and depots, by their ends
    this.rests = rests;
    this.restAt = new Map(); // `ARR>DEP` (the arriving route's last stop, the departing one's first) -> { p, i, cand, spare }
    rests?.places.forEach((p, i) => {
      for (const [k, cand] of Object.entries(p.turns)) this.restAt.set(k, { p, i, cand, spare: p.off?.[k] || null });
    });
    this.queues = new Map(); // a track (trackKey: termini may share one) -> its stands in the order the trams came
    this.stats = new Map();  // place's name -> what the rule decided there (`restStats`)
    this.planned = false;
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

  // a vehicle's moves, or null with `why`
  plan(v) {
    this.planAll();
    return v.plan;
  }

  // every vehicle's moves: each to its first terminus, then the turns in the order the trams arrive
  planAll() {
    if (this.planned) return;
    this.planned = true;
    this._reshuffle();
    const heap = new Heap();
    const key = (v) => v._end + (v.trips[v._i + 1]?.dep ?? 0) * 1e-7; // (arriving together: the one leaving first first)
    for (const v of this.vehicles) if (this._begin(v)) heap.push(key(v), v);
    while (heap.size) {
      const [, v] = heap.pop();
      if (this._next(v)) heap.push(key(v), v);
    }
  }

  _fail(v, why) { v.why = why; v.plan = null; v._moves = null; return false; }

  // The tracks at the termini (the module's header): the timetable's turns in the order the trams arrive, each onto the
  // track of its terminus that, with the queues played on until it leaves, holds the fewest trams behind one leaving
  // after them; v._hint (its arriving trip's index -> the track)
  _reshuffle() {
    this._mine = []; // (the player's rests: { key, arr, leave }, _rest)
    if (!this.rests) return;
    const A = this.rests.approach, len = (v) => (v.cars === 1 ? this.rests.single : this.rests.double), evs = [];
    for (const v of this.vehicles) {
      v._hint = new Map();
      v._deep = null;
      for (let i = 0; i < v.trips.length - 1; i++) {
        const r = this.shapes.get(v.trips[i].shape), nx = this.shapes.get(v.trips[i + 1].shape);
        const at = r && nx && this.restAt.get(`${r.stops[r.stops.length - 1][0]}>${nx.stops[0][0]}`);
        if (!at) continue;
        const { p } = at, line = String(v.trips[i + 1].line), own = ownTracks(p, line);
        evs.push({ v, i, turn: `${r.stops[r.stops.length - 1][0]}>${nx.stops[0][0]}`, arr: v.trips[i].arr, leave: v.trips[i + 1].dep - A, len: len(v),
          opts: this._open(v, at, line).map((k) => ({ k, key: trackKey(p.tracks[k]), room: p.tracks[k].room + (p.tracks[k].pull || 0) })),
          own, theirs: othersTracks(p, line) });
      }
    }
    evs.sort((a, b) => a.arr - b.arr || a.leave - b.leave);
    // (a dead-end track, the last in leaving first: a tram goes deep where one coming in after it leaves, at the first
    // stop, `approach` s before it must move; the maintainer, #1161, Libuš)
    for (let j = 0; j < evs.length; j++) {
      const e = evs[j], k = e.opts.length === 1 ? e.opts[0] : null, tr = k && this.restAt.get(e.turn).p.tracks[k.k];
      if (!tr?.stub) continue;
      for (let q = j + 1; q < evs.length && evs[q].arr < e.leave; q++) {
        const o = evs[q];
        if (o.opts.length === 1 && o.opts[0].key === k.key && o.leave + A <= e.leave) { (e.v._deep ??= new Set()).add(e.i); break; }
      }
    }
    // (an option o for turn e on queue L [{ leave, len }]: the wait it would stand past its own leaving, then whether a
    // fact gives the track another line, whether it overfills the track, the line's own, the least slack to the last one leaving before it (the closest fit), the room)
    const rank = (e, o, L) => {
      let last = -Infinity, used = 0;
      for (const q of L) if (q.leave > e.arr) { last = Math.max(last, q.leave); if (q.leave > e.arr + SETTLE) used += q.len + GAP; }
      const mine = e.own.includes(o.k);
      const barred = e.theirs.has(o.k) && used + e.len > o.room + 0.5 ? NO_ROOM : 0;
      return [Math.max(0, last - e.leave) + barred, e.theirs.has(o.k) ? 1 : 0, overfill(used + e.len, o.room), mine ? 0 : 1, e.leave - last, -o.room, o.k];
    };
    const lanes = new Map(), lane = (st, key) => (st.has(key) ? st.get(key) : lanes.get(key) || []); // (a copy reads through)
    const onto = (st, key, e) => st.set(key, [...lane(st, key).filter((q) => q.leave > e.arr), { leave: e.leave, len: e.len }]);
    // (the waits of the turns after j that arrive before `until` and share a queue of st, each taking its best option
    // by rank alone, played on st)
    const roll = (st, j, until) => {
      let h = 0;
      for (let q = j; q < evs.length && evs[q].arr < until; q++) {
        const e = evs[q];
        if (!e.opts.some((o) => st.has(o.key))) continue; // (another terminus's)
        let b = null;
        for (const o of e.opts) { const r = rank(e, o, lane(st, o.key)); if (!b || before(r, b.r)) b = { o, r }; }
        h += b.r[0];
        onto(st, b.o.key, e);
      }
      return h;
    };
    for (let j = 0; j < evs.length; j++) {
      const e = evs[j];
      let best = null;
      for (const o of e.opts) {
        const r = rank(e, o, lane(lanes, o.key));
        let ahead = 0;
        if (e.opts.length > 1) { // (the queues played on until it leaves: the waits this choice brings on)
          const st = new Map(e.opts.map((x) => [x.key, lane(lanes, x.key)]));
          onto(st, o.key, e);
          ahead = roll(st, j + 1, e.leave);
        }
        const R = [r[0] + ahead, ...r.slice(1)];
        if (!best || before(R, best.R)) best = { o, R };
      }
      e.v._hint.set(e.i, best.o.k);
      if (e.v.trips[0].id === this.ours) this._mine.push({ key: best.o.key, arr: e.arr, leave: e.leave });
      onto(lanes, best.o.key, e);
    }
  }

  // the tracks vehicle v may rest on at the terminus `at` (restAt's) before a trip of `line`: all its turn leads to, but
  // the player's its line's own alone where a fact names it (the maintainer, 2026-12-24, #733), and the one the fact gives
  // as its overflow (2026-12-29, #1608); not one its next trip would start from at another platform, which its chain of
  // trips cannot follow (src/cityRun.js)
  _open(v, at, line) {
    if (v.trips[0].id !== this.ours || at.p.lines?.[line]?.by !== 'fact') return at.cand;
    const may = [...ownTracks(at.p, line), ...overflowTracks(at.p, line)], only = at.cand.filter((k) => may.includes(k) && !at.spare?.[k]?.board);
    return only.length ? only : at.cand;
  }

  // out of the depot and the first trip; true while a turn follows
  _begin(v) {
    v._recs = v.trips.map((t) => this.shapes.get(t.shape));
    const k = v._recs.findIndex((r) => !r);
    if (k >= 0) return this._fail(v, `trip ${v.trips[k].id}: its shape ${v.trips[k].shape} is no route over the graph`);
    const r0 = v._recs[0], out = this._way(`${v.depot}>${r0.shape}`, { yard: v.depot }, head(r0));
    if (!out) return this._fail(v, `no way out of depot ${v.depot} to ${r0.shape}'s start`);
    v._moves = [];
    // (it arrives RESERVE of its drive early, up to RESERVE_MAX, for the delays on its way, but not before the trams
    // leaving its first stop ahead of it have left: it would stand in their way at the platform)
    const drive = out.reduce((x, R) => x + this._depotTime(R, v.cars), 0), dep = v.trips[0].dep, prev = this._depBefore(r0.stops[0][0], dep);
    let t = Math.min(dep - DWELL, Math.max(dep - DWELL - Math.min(RESERVE_MAX, RESERVE * drive), prev + DWELL / 2)) - drive;
    for (const R of out) { const T = this._depotTime(R, v.cars); v._moves.push({ kind: 'out', segs: [R], t0: t, t1: t + T }); t += T; }
    v._i = 0;
    v.late = 0;  // s: the latest it ends a trip past the timetable's arrival
    v.held = 0;  // s: how long it waited behind a tram leaving after it (a single track's order)
    return this._trip(v, t);
  }

  // trip v._i from `ready` (when the tram can start it: a late one later than its departure); true: a turn or its way
  // into the depot follows
  _trip(v, ready) {
    const trip = v.trips[v._i], r = v._recs[v._i];
    let K = this._knots(trip, r, v.cars, ready), R = this._tripRoute(r);
    if (v._board && v._board.i === v._i) { // (from a spare track's platform onto its route past its first stop)
      const J = this._joinRoute(r, v._board.at);
      v._board = null;
      const K1 = [[0, K[0][1]], ...K.filter(([x]) => x >= J.s2 - 0.5).map(([x, u]) => [x - J.s2 + J.wl, u])];
      for (let i = 0; i + 1 < K1.length; i++) K1[i + 1][1] = Math.max(K1[i + 1][1], K1[i][1] + this._stretchTime(J.R, K1[i][0], K1[i + 1][0], v.cars));
      K = K1;
      R = J.R;
    }
    const end = K[K.length - 1][1];
    const m = { kind: 'trip', segs: [R], t0: K[0][1], t1: end, trip, knots: K };
    v._moves.push(m);
    v._last = m;
    v.late = Math.max(v.late, end - trip.arr);
    v._end = end;
    return true;
  }

  // after its last trip, into its depot: its plan is made
  _home(v) {
    const r = v._recs[v._i];
    let t = v._end + DWELL;
    const inn = this._pullIn(v, r, t);
    if (!inn) return this._fail(v, `no way from ${r.shape}'s end into depot ${v.depotIn}`);
    for (const R of inn) { const T = this._depotTime(R, v.cars); v._moves.push({ kind: 'in', segs: [R], t0: t, t1: t + T }); t += T; }
    v.plan = v._moves;
    v._moves = null;
    return false;
  }

  // The way from trip route r's end into the depot: the shortest, but where a tram stands on a resting track along it as
  // this one leaves (at t), the shortest round that track, where one is no more than IN_ROUND m longer: a terminus lets
  // the trams pass each other by its tracks. Before, Spořilov's 24/6, 11/9 and 1/5 stood 49, 38 and 26 min into the
  // night behind a tram resting an hour on the inner track, the outer one free (#1017)
  _pullIn(v, r, t) {
    const to = { yard: v.depotIn }, inn = this._way(`${r.shape}>${v.depotIn}`, tail(r), to);
    if (!inn) return null;
    // (where the others stand as this one leaves, and how long yet; on its own last track it stays behind one)
    const own = r.edges[r.edges.length - 1][0], held = [];
    for (const q of this.queues.values()) for (const s of q) {
      if (s.gone <= t + SETTLE || s.move.t0 > t) continue;
      let x = 0;
      for (const g of s.move.legs) if (g.t0 <= t) x = g.s1;
      const z = s.move.segs[0].placeAt(x);
      if (z && z.edge !== own) held.push({ edge: z.edge, dir: z.dir, off: z.off, s: s.gone - t });
    }
    const on = (w) => held.filter((h) => w[0].pieces.some((p) => p.s0 < 1000 && p.edge === h.edge && p.dir === h.dir && Math.min(p.from, p.to) - 1 < h.off && h.off < Math.max(p.from, p.to) + 1));
    const wait = (w) => Math.max(0, ...on(w).map((h) => h.s)), len = (w) => w.reduce((x, q) => x + q.length, 0);
    // (round all of them, else round the one that stays longest, as each way found meets others)
    const avoid = new Set();
    let best = inn, least = wait(inn);
    for (let w = inn; w && avoid.size < 4;) {
      const by = on(w).sort((a, b) => b.s - a.s)[0];
      if (!by) break;
      avoid.add(by.edge);
      const key = `${r.shape}>${v.depotIn}!${[...avoid].sort((a, b) => a - b)}`;
      if (!this.cache.has(key)) {
        const segs = this.ways.find(tail(r), to, avoid), x = segs && segs.map((g) => new GraphRoute(this.g, g));
        this.cache.set(key, x && len(x) <= len(inn) + IN_ROUND ? x : null);
      }
      w = this.cache.get(key);
      if (w && wait(w) < least) { best = w; least = wait(w); }
    }
    return best;
  }

  // the turn after trip v._i: onto a resting track where the terminus has one, else round to the next trip's first stop;
  // after the last, into the depot (in the order the trams arrive too: the tracks it passes are full or free by then)
  _next(v) {
    if (v._i === v._recs.length - 1) return this._home(v);
    const r = v._recs[v._i], nx = v._recs[v._i + 1], trip = v.trips[v._i + 1];
    const stand = this.rests ? this._rest(v, r, nx, trip) : null;
    let ready;
    if (stand) ready = stand.ready;
    else {
      ready = this._turn(v, r, nx, trip);
      if (ready === null) return false;
    }
    v._i++;
    const more = this._trip(v, ready);
    if (stand) { stand.gone = v._last.t0; if (stand.platform) stand.free = stand.gone; } // (when it departs the first stop)
    return more;
  }

  // round the loop to the next trip's first stop, standing there until it departs: the time it can start it, or null
  _turn(v, r, nx, trip) {
    const end = v._end, turn = this._way(`${r.shape}>${nx.shape}`, tail(r), head(nx));
    if (!turn) { this._fail(v, `no way from ${r.shape}'s end to ${nx.shape}'s start without reversing off a dead end or a yard`); return null; }
    // (from its arrival, at SLOW where the layover leaves the time, else as fast as it does up to FAST; it stands at
    // the next trip's first stop until that departs. Where even FAST does not fit, the next trip starts late from it:
    // `late` s, and the plan's next move begins before this one ends)
    const d = turn.reduce((x, R) => x + R.length, 0);
    if (d < 0.5) return end;
    const T = this._driveTime(d, trip.dep - DWELL - end);
    let tt = end;
    for (const R of turn) { const dt = T * R.length / d; v._moves.push({ kind: 'turn', segs: [R], t0: tt, t1: tt + dt }); tt += dt; }
    return tt;
  }

  // the latest departure from stop `id` before time t, any trip's (the feed's calls), or -Infinity
  _depBefore(id, t) {
    if (!this._deps) {
      this._deps = new Map();
      const D = this.day, ids = D.stopIds;
      if (ids && D.callStops && D.calls) {
        D.callStops.forEach((cs, i) => cs?.forEach((c, j) => { const k = ids[c]; let a = this._deps.get(k); if (!a) this._deps.set(k, (a = [])); a.push(D.calls[i][2 * j + 1]); }));
        for (const a of this._deps.values()) a.sort((x, y) => x - y);
      }
    }
    const a = this._deps.get(id);
    let lo = 0, hi = a ? a.length : 0;
    while (lo < hi) { const m = (lo + hi) >> 1; if (a[m] < t) lo = m + 1; else hi = m; }
    return lo ? a[lo - 1] : -Infinity;
  }

  // A depot run's way R (out of the yard to the first trip, or into it): driven at the track's limits from a stand to a
  // stand (data/city.limits.json, the yard's tracks with their own), as the trips' stretches are; at SLOW without the
  // limits. Before, every depot run went at SLOW (20 km/h) the whole way, up to 20 km out of Vokovice, #1247
  _depotTime(R, cars) { return this._run(R, 0, R.length, cars)?.total ?? slowTime(R.length); }

  // at SLOW where `room` s leave the time, else as fast as they do up to FAST
  _driveTime(d, room) { return slowTime(d) <= room ? slowTime(d) : Math.max(room, d / FAST + FAST / ACC); }

  // The way from route r's end onto a terminus's track k (place index pi) and on to route nx's start: { pre (the
  // GraphRoutes before a reversal), C (the last one and on to nx's start, one route), sFront (where on C the first
  // waiting tram's front stands), d (m) }, or null
  _restWay(r, nx, pi, k, tr) {
    const key = `${r.shape}>${pi}.${k}>${nx.shape}`;
    if (!this.cache.has(key)) {
      const front = { edge: tr.edge, dir: tr.dir, off: tr.front }, s1 = this.ways.find(tail(r), front), s2 = s1 && this.ways.find(front, head(nx));
      let got = null;
      if (s1 && s2 && s2.length === 1) {
        const a = s1[s1.length - 1].map((p) => p.slice()), b = s2[0].map((p) => p.slice()), x = a[a.length - 1], y = b[0];
        if (x[0] === y[0] && x[1] === y[1]) { x[3] = y[3]; b.shift(); } // (the front lies inside one piece of the two)
        const len = (ps) => ps.reduce((s, p) => s + Math.abs(p[3] - p[2]), 0);
        const C = new GraphRoute(this.g, a.concat(b).filter((p, i, all) => all.length === 1 || Math.abs(p[3] - p[2]) > 1e-6));
        got = { pre: s1.slice(0, -1).map((s) => new GraphRoute(this.g, s)), C, sFront: Math.min(C.length, len(s1[s1.length - 1])),
          d: s1.reduce((t, s) => t + len(s), 0) + len(s2[0]) };
      }
      this.cache.set(key, got);
    }
    return this.cache.get(key);
  }

  // The way onto spare track k (rec: the file's `off` record) and on: as _restWay's, with `arr` ({ sPrev, R }: the
  // arriving trip's route from its stop before the last on to the spare's platform, where it lets its passengers off)
  // and `board` (it takes them on at the spare's platform, its next trip from there: _joinRoute); `atBoard` where that
  // platform lies along the track's room, the tram standing at it. Null where a way is wanting.
  _spareWay(r, nx, pi, k, tr, rec) {
    const key = `${r.shape}>${pi}.${k}~>${nx.shape}`;
    if (!this.cache.has(key)) this.cache.set(key, this._spareWay0(r, nx, k, tr, rec));
    return this.cache.get(key);
  }

  _spareWay0(r, nx, k, tr, rec) {
    const g = this.g, len = (ps) => ps.reduce((x, q) => x + Math.abs(q[3] - q[2]), 0);
    let from = tail(r), arr = null;
    if (rec.alight) {
      const R0 = this._tripRoute(r), sPrev = r.stops.length > 1 ? r.stops[r.stops.length - 2][1] : 0, q = R0.placeAt(sPrev);
      const segs = q && this.ways.find(q, pt(rec.alight));
      if (!segs || segs.length !== 1 || len(segs[0]) > R0.length - sPrev + 400) return null;
      arr = { sPrev, R: upTo(g, R0, sPrev, new GraphRoute(g, segs[0])) };
      from = pt(rec.alight);
    }
    if (rec.board && !this._joinRoute(nx, rec.board)) return null;
    const to = rec.board ? pt(rec.board) : head(nx), front = { edge: tr.edge, dir: tr.dir, off: tr.front };
    let s1 = this.ways.find(from, front), s2 = s1 && this.ways.find(front, to), atBoard = false;
    if (!s2 || s2.length !== 1 || len(s2[0]) > 300) { // (its platform behind the front: it stands at it)
      if (!rec.board) return null;
      s1 = this.ways.find(from, to);
      s2 = null;
      atBoard = true;
    }
    if (!s1) return null;
    const a = s1[s1.length - 1].map((q) => q.slice()), b = s2 ? s2[0].map((q) => q.slice()) : [];
    if (b.length) {
      const x = a[a.length - 1], y = b[0];
      if (x[0] === y[0] && x[1] === y[1]) { x[3] = y[3]; b.shift(); }
    }
    const C = new GraphRoute(g, a.concat(b).filter((q, i, all) => all.length === 1 || Math.abs(q[3] - q[2]) > 1e-6));
    const sFront = atBoard ? C.length : Math.min(C.length, len(s1[s1.length - 1]));
    return { pre: s1.slice(0, -1).map((x) => new GraphRoute(g, x)), C, sFront, d: s1.reduce((t, x) => t + len(x), 0) + (s2 ? len(s2[0]) : 0),
      arr, board: !!rec.board, atBoard };
  }

  // route nx's trip from [edge, dir, offset] `at` (a spare's platform) onto its route at its second stop and on with it:
  // { R, s2 (where on the route it joins), wl (the metres to there) }, or null
  _joinRoute(nx, at) {
    const key = `${nx.shape}<${at.join(',')}`;
    if (!this.cache.has(key)) {
      const R = this._tripRoute(nx), s2 = nx.stops.length > 1 ? nx.stops[1][1] : R.length, q = R.placeAt(s2);
      const segs = q && this.ways.find(pt(at), q);
      let got = null;
      if (segs && segs.length === 1) {
        const W = new GraphRoute(this.g, segs[0]);
        if (W.length <= s2 + 400) got = { R: upTo(this.g, W, W.length, joined(this.g, R, s2, { pieces: [] })), s2, wl: W.length };
      }
      this.cache.set(key, got);
    }
    return this.cache.get(key);
  }

  // Where the way into a terminus's track runs over the way out of it: [[from, to], ...] in m along `w.C` (below 0: the
  // arriving trip's way `R0` before its end), the stretches before the waiting trams' front within FOUL of the way on from
  // there and OUT_LOOK m into route nx. One queueing with its body there keeps in the very ones it waits for: Vozovna
  // Pankrác's second on the inner track stood with its tail over the loop's mouth, the first could not leave and line 18
  // stood for good from 9:18 (#1608)
  _wayOut(key, R0, w, nx) {
    const k = `out ${key}`;
    if (!this.cache.has(k)) {
      const g = this.g, xy = (R, s) => { const q = R.placeAt(Math.max(0, Math.min(R.length, s))); return g.pointAlong(q.edge, 0, q.off); };
      const N = this._tripRoute(nx), outs = [], got = [], back = Math.min(R0.length, 200);
      for (let s = w.sFront + 1; s <= w.C.length; s++) outs.push([xy(w.C, s), s]);
      for (let s = 0; s <= Math.min(N.length, OUT_LOOK); s++) outs.push([xy(N, s), w.C.length + s]);
      for (let s = -back; s < w.sFront - 1; s++) {
        const p = s < 0 ? xy(R0, R0.length + s) : xy(w.C, s);
        // (not the track's own next metres)
        if (!outs.some(([q, u]) => u - s > 40 && (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 < FOUL * FOUL)) continue;
        const z = got[got.length - 1];
        if (z && s - z[1] <= 1) z[1] = s; else got.push([s, s]);
      }
      this.cache.set(k, got);
    }
    return this.cache.get(k);
  }

  // where a tram `len` m long stands on w.C that would wait with its front at x, clear of the `mouths` (_wayOut): there, or
  // before the first one its body would lie across
  _clearOf(mouths, x, len) {
    for (let i = mouths.length - 1; i >= 0; i--) if (x > mouths[i][0] - 1 && x - len < mouths[i][1] + 1) x = mouths[i][0] - GAP;
    return x;
  }

  _stat(name) {
    if (!this.stats.has(name)) this.stats.set(name, { stands: 0, preferred: 0, moved: 0, held: 0, heldS: 0, over: 0, short: 0, plain: 0, pulled: 0, deep: 0, spare: 0, settled: 0 });
    return this.stats.get(name);
  }

  // The turn after a trip onto a resting track of the terminus (data/city.rests.json; the module's header): the stand
  // made ({ ready, free, platform, ... }), or null where the terminus has none for it (another feed's stop, no way)
  _rest(v, r, nx, trip) {
    const at = this.restAt.get(`${r.stops[r.stops.length - 1][0]}>${nx.stops[0][0]}`);
    if (!at) return null;
    const { p, i: pi, spare } = at, tracks = p.tracks, S = this._stat(p.name);
    let end = v._end;
    const plain = this._way(`${r.shape}>${nx.shape}`, tail(r), head(nx));
    const direct = plain ? plain.reduce((x, R) => x + R.length, 0) : Infinity;
    if (direct < 0.5) return null; // (it leaves from where it arrived: a line's number changes at the stop, at once)
    const len = v.cars === 1 ? this.rests.single : this.rests.double, L0 = trip.dep - this.rests.approach;
    const line = String(trip.line), want = p.lines?.[line]?.track, own = ownTracks(p, line), theirs = othersTracks(p, line);
    const hint = v._hint?.get(v._i); // (the track the runs' order gave it: `_reshuffle`)
    // (the metres the ones before it still fill when it drives in, SETTLE s on; how far a queue may pull up: to its stop)
    const room = (ahead) => ahead.reduce((x, s) => x + (s.free > end + SETTLE ? s.len + GAP : 0), 0);
    const pullAll = (q) => (q.stop !== undefined ? Math.abs(q.stop - q.front) : 0);
    const mouthsOf = (k, w) => (w.pre.length || tracks[k].stub ? [] : this._wayOut(`${r.shape}>${pi}.${k}>${nx.shape}`, w.arr ? w.arr.R : v._last.segs[0], w, nx));
    // (one that would wait in the street, before the way out of those before it, or whose place at a spare's platform is
    // taken, is held till the first of them leaves: the s to that, 0 within SETTLE)
    const till = (ahead) => { const s = Math.min(...ahead.filter((a) => a.free > end).map((a) => a.free)) - end; return s > SETTLE ? s : 0; };
    let best = null;
    for (const k of this._open(v, at, line)) {
      // (a track the facts give the line which the timetable's platform does not lead to: its trip ends at that track's
      // own, #1608; Vozovna Pankrác's 18 at D on the outer track, the timetable's B on the inner)
      const via = spare?.[k] || null, w = via ? this._spareWay(r, nx, pi, k, tracks[k], via) : this._restWay(r, nx, pi, k, tracks[k]);
      if (!w || w.d > direct * SLACK + EXTRA) continue; // (a way round the block again, or the other way round the city)
      // (the trams before it there: still waiting, or gone on to the first stop and not yet departed from it)
      const ahead = (this.queues.get(trackKey(tracks[k])) || []).filter((s) => s.gone > end);
      const used = ahead.reduce((x, s) => x + (s.free > end ? s.len + GAP : 0), 0);
      const x = w.sFront - used, wait = Math.max(0, ...ahead.map((s) => s.free - L0), this._clearOf(mouthsOf(k, w), x, len) < x ? till(ahead) : 0);
      // (the least wait behind trams leaving later; then no track a fact gives another line; then the one the runs' order gave it, which keeps a track free for
      // the ones coming to leave sooner, even where the queue reaches back past it for a while: Radlická's 4/5 behind
      // 4/3 at 18:08, both long, the inner track for 4/1 and 4/4; then a track with room for it on its way in; the
      // line's own, the emptiest of its own; the most room)
      const full = overfill(room(ahead) + len, Math.min(tracks[k].room, w.sFront) + pullAll(tracks[k])), mine = own.includes(k);
      const barred = theirs.has(k) && room(ahead) + len > tracks[k].room + pullAll(tracks[k]) + 0.5 ? NO_ROOM : 0;
      const o = { k, w, ahead, used, via, rank: [wait + barred, theirs.has(k) ? 1 : 0, k === hint ? 0 : 1, full, mine ? 0 : 1, mine ? used : 0, -tracks[k].room, k] };
      if (!best || before(o.rank, best.rank)) best = o;
    }
    // (a spare track, off the timetable's platforms, only where the turn's own would hold it SPARE_GAIN s and more: the
    // maintainer, #1161: another line's track of the terminus, the opposite loop, a track of none)
    // (nor may the player's take one, so a tram it would stand behind does: 26/20 rested before 26/18 at both ends of line 26
    // and left 8 min after it, all day of 18 December 2026, #1017)
    if (spare && best && v.trips[0].id !== this.ours) {
      for (const o of this._mine) if (o.key === trackKey(tracks[best.k]) && o.arr > end && o.arr < L0) best.rank[0] = Math.max(best.rank[0], L0 - o.leave);
    }
    if (spare && !v.works && v.trips[0].id !== this.ours && (!best || best.rank[0] > SPARE_GAIN)) {
      for (const [ks, rec] of Object.entries(spare)) {
        const k = +ks, w = at.cand.includes(k) ? null : this._spareWay(r, nx, pi, k, tracks[k], rec);
        if (!w) continue; // (no way, or one of its own above)
        const ahead = (this.queues.get(trackKey(tracks[k])) || []).filter((s) => s.gone > end);
        const used = ahead.reduce((x, s) => x + (s.free > end ? s.len + GAP : 0), 0);
        const wait = Math.max(0, ...ahead.map((s) => s.free - L0), used > w.sFront && w.arr && !w.atBoard ? till(ahead) : 0);
        const full = overfill(room(ahead) + len, Math.min(tracks[k].room, w.sFront) + pullAll(tracks[k]));
        const o = { k, w, ahead, used, spare: rec, rank: [wait + SPARE_GAIN, 0, 1, full, 1, 0, -tracks[k].room, k] };
        if (!best || before(o.rank, best.rank)) best = o;
      }
    }
    if (!best) { S.plain++; return null; }
    const { k, w } = best, tr = tracks[k], key = trackKey(tr);
    if (best.spare || best.via) {
      if (best.spare) S.spare++;
      if (w.arr) { // (its trip leaves its route before its last stop, its passengers off at the spare's platform)
        const m = v._last, K0 = m.knots, sP = w.arr.sPrev;
        let j = K0.length - 1;
        while (j > 0 && K0[j][0] > sP + 0.5) j--;
        const sLast = r.stops[r.stops.length - 1][1], tLast = (K0.find(([x]) => Math.abs(x - sLast) < 0.5) || K0[K0.length - 1])[1];
        const K1 = K0.slice(0, j + 1).map((x) => x.slice());
        K1.push([w.arr.R.length, Math.max(tLast, K1[j][1] + driveTime(w.arr.R.length - K1[j][0]))]);
        m.segs = [w.arr.R];
        if (best.via) m.ends = { R: w.arr.R, stop: best.via.stop ?? null }; // (the player's run ends there too, src/cityRun.js)
        m.knots = K1;
        m.t1 = K1[K1.length - 1][1];
        v.late = Math.max(v.late, m.t1 - m.trip.arr);
        v._end = end = m.t1;
      }
      if (w.board) v._board = { i: v._i + 1, at: (best.spare || best.via).board };
    }
    let { ahead, used } = best;
    // (a dead end: one going deep stands a pair's length back of the front; one coming in after a deep one that leaves
    // before that one must move passes in front of it, the deep one not before it)
    const deep = !!(tr.stub && v._deep?.has(v._i)), DEEP = this.rests.double + GAP;
    if (tr.stub && !deep) {
      ahead = ahead.filter((a) => !(a.deep && trip.dep <= a.free));
      used = ahead.reduce((x, a) => x + (a.free > end ? a.len + GAP + (a.deep ? DEEP : 0) : 0), 0);
    }
    if (deep) S.deep++;
    S.stands++;
    if (own.includes(k)) S.preferred++; else if (want !== undefined) S.moved++;
    // onto the track: the moves before a reversal, then the stand on C
    let t = end;
    for (const R of w.pre) { v._moves.push({ kind: 'turn', segs: [R], t0: t, t1: t + slowTime(R.length) }); t += slowTime(R.length); }
    // (a queue reaching back past where it comes onto the way: it stops short on its trip's route behind the last one
    // waiting, before its last stop if need be, as a tram waits to pull into a full terminus, but past the stop before
    // that; `over` counts them, `short` the ones still too long)
    // (where the queue runs out of room, the ones waiting on a platform track behind their platform pull up onto it, but
    // not completely to the stop sign: `pull` m at most, the maintainer, #1161; `S` the queue's pull when it is in)
    // (to 5 m short of the stop sign, `pull`, or as far as the trams need to fit, the maintainer, #1161)
    const S0 = Math.max(0, ...ahead.filter((a) => a.free > t).map((a) => a.pull));
    const need = used + len - Math.min(tr.room, w.sFront);
    let Sq = need > S0 + 0.5 ? Math.min(pullAll(tr), Math.max(need, tr.pull || 0)) : S0;
    if (deep) Sq = -DEEP;
    else if (Sq > S0 + 0.5) {
      const ups = ahead.filter((a) => a.free > t && Sq - a.pull > 1e-6).map((a) => [a, this._pullUp(a, t, Sq)]);
      if (ups.every(([, l]) => l)) { for (const [a, l] of ups) { a.move.legs = l; a.pull = Sq; } S.pulled++; } else Sq = S0;
    } else Sq = S0;
    let C = w.C, pre = 0;
    // (behind others it waits before the way out of them, its body not across it: `clear`, its front at x or further back)
    const cuts = !best.spare || !!w.arr && !w.atBoard, mouths = cuts && ahead.length ? mouthsOf(k, w) : []; // (cuts: whether its trip may end short)
    const clear = (x) => this._clearOf(mouths, x, len);
    const back = used > 0 ? w.sFront - clear(w.sFront + Sq - used) + Sq : 0; // (m behind the front it comes to stand)
    if (back - Sq > w.sFront + 1e-6 && cuts) {
      S.over++;
      const K = v._last.knots, R0 = v._last.segs[0], sLast = w.arr ? R0.length : r.stops[r.stops.length - 1][1];
      let j = K.length - 1;
      while (j > 0 && K[j][0] > sLast - 1) j--;
      const cut = Math.max(K[j][0] + 1, R0.length - (back - Sq - w.sFront));
      const z = R0.pieces[R0.pieces.length - 1], c = w.C.pieces[0];   // (C goes on from the trip's end: no reversal between)
      if (cut < R0.length - 0.5 && !w.pre.length && z.edge === c.edge && z.dir === c.dir && Math.abs(z.to - c.from) < 0.5) {
        K.splice(j + 1, K.length, [cut, K[K.length - 1][1]]); C = joined(this.g, R0, cut, w.C); pre = R0.length - cut;
        // (its trip ends there too, so that it drives on over the join, src/cityTrams.js _onward: with the trip's whole way
        // kept, the rest's did not go on from its end, and the tram was taken off the track there until its place was free,
        // 228 of the day's waits, #1608)
        v._last.segs = [upTo(this.g, R0, cut, { pieces: [] })];
      }
      if (back - Sq - w.sFront - pre > 1) S.short++;
    }
    const sStop = C.length, sFront = w.sFront + pre;
    // (where it may stand at time τ with the queue pulled up S m: behind the ones still waiting before it, short of the
    // front while it waits, and behind all before it that have not yet departed, packed up to the stop)
    const L = Math.max(L0, ...ahead.map((a) => a.free));
    const raw = (tau, S) => {
      let q = 0, g = 0;
      for (const a of ahead) { if (a.free > tau) q += a.len + GAP + (a.deep ? DEEP : 0); if (a.gone > tau) g += a.len + GAP; }
      const x = Math.min(sStop - g, tau >= L ? sStop : sFront + S - q);
      return q || g ? clear(x - pre) + pre : x;
    };
    const target = (tau, S) => Math.max(0, raw(tau, S));
    const times = [...new Set([L, ...ahead.flatMap((a) => [a.free, a.gone])])].filter((u) => u > t).sort((u, z) => u - z);
    // (its moves from time t1 on, standing at x then: up as each before it leaves, at SLOW, one move after another, and
    // on to the stop from L)
    const legsFrom = (t1, x, S) => {
      const out = [];
      let cur = t1;
      for (const u of [t1, ...times.filter((z) => z > t1)]) {
        const to = target(Math.max(u, cur), S);
        if (to - x > 1e-6) { const t0 = Math.max(u, cur), T = slowTime(to - x); out.push({ t0, t1: t0 + T, s0: x, s1: to }); x = to; cur = t0 + T; }
      }
      if (sStop - x > 1e-6) { const t0 = Math.max(L, cur), T = slowTime(sStop - x); out.push({ t0, t1: t0 + T, s0: x, s1: sStop }); cur = t0 + T; }
      return { out, cur };
    };
    // (where its place would reach back past the track's room onto the way in, it waits at its stop up to SETTLE s for
    // the ones leaving to make room; the trams there now decide where it stands, the ones staying past SETTLE s which
    // track it takes)
    // (else, its place on the way in still behind where it stands, until its place comes)
    const sBack = sFront - Math.min(tr.room, w.sFront), past = (u) => target(u, Sq) - len < sBack - 0.5;
    let t1 = t;
    if (!deep && (past(t) || raw(t, Sq) < 0)) {
      const zs = ahead.map((a) => a.free).filter((z) => z > t && z <= t + SETTLE).sort((a, b) => a - b);
      const u = zs.find((z) => !past(z)) ?? zs.find((z) => raw(z, Sq) >= 0);
      if (u !== undefined) { t1 = u; S.settled++; }
    }
    const x = target(t1, Sq);
    const ta = t1 + this._driveTime(x, trip.dep - DWELL - t1 - slowTime(sStop - sFront));
    const rest = legsFrom(ta, x, Sq), legs = [{ t0: t1, t1: ta, s0: 0, s1: x }, ...rest.out];
    const cur = rest.cur;
    const held = Math.max(L, ta) - Math.max(L0, ta);
    if (held > 1) { S.held++; S.heldS += held; v.held += held; }
    const ready = Math.max(cur, ta);
    v._moves.push({ kind: 'rest', segs: [C], t0: t, t1: ready, legs, place: p.name, track: tr.name, whose: whoseTrack(p, line, k), ...(best.spare ? { spare: best.spare.miss } : {}) });
    // (`free`: when it leaves the track, the first stop's own when it departs; `gone`: when it departs, set with its trip)
    // (a platform track whose trams wait behind the platform, `stop` its stop: as a loop track, free as it moves on; a
    // spare whose platform lies along its room: as a platform's)
    const atStop = (tr.name === 'platform' && tr.stop === undefined) || !!w.atBoard;
    const stand = { v, len, free: atStop ? Infinity : Math.max(L, ta), gone: Infinity, platform: atStop, ready,
      pull: Sq, move: v._moves[v._moves.length - 1], sStop, pullMax: pullAll(tr), legsFrom, deep };
    if (!this.queues.has(key)) this.queues.set(key, []);
    this.queues.get(key).push(stand);
    return stand;
  }

  // a stand's tram with its queue pulled up S m from time t on (a move under way at t first ends): its legs, planned
  // again from then; null where its leaving would come later than planned
  _pullUp(a, t, S) {
    const legs = a.move.legs, last = legs[legs.length - 1];
    if (S > a.pullMax + 1e-6 || Math.abs(last.s1 - a.sStop) > 1e-6) return null;
    let i = 0;
    while (i < legs.length && legs[i].t1 <= t) i++;
    if (i >= legs.length - 1 && legs[legs.length - 1].t0 < t + 1e-6) return null; // (on its way to the stop)
    const keep = legs.slice(0, legs[i].t0 < t ? i + 1 : i);
    const t1 = keep.length ? Math.max(t, keep[keep.length - 1].t1) : t, x = keep.length ? keep[keep.length - 1].s1 : 0;
    const { out } = a.legsFrom(t1, x, S), end = out[out.length - 1];
    if (!end || Math.abs(end.s1 - a.sStop) > 1e-6 || end.t1 > last.t1 + 1e-6) return null;
    return keep.concat(out);
  }

  // what the resting rule decided over the day: { stands, preferred (on the line's own track), moved (to another of the
  // loop's), held (behind a tram leaving after it), heldS, over (a queue past the track's way in: stopped short on its
  // trip), short (and still too long: standing on another), plain (no track: at the first stop as before) } in all and
  // per terminus
  restStats() {
    this.planAll();
    const all = { stands: 0, preferred: 0, moved: 0, held: 0, heldS: 0, over: 0, short: 0, plain: 0 };
    for (const s of this.stats.values()) for (const k in all) all[k] += s[k];
    return { all, places: Object.fromEntries(this.stats) };
  }

  // the stretch s0..s1 of route R driven at the limits by a tram of `cars`: its profile, or null without the limits' file
  _run(R, s0, s1, cars) {
    if (!this.limits || s1 - s0 < 0.5) return null;
    let m = this.runs.get(R);
    if (!m) this.runs.set(R, (m = new Map()));
    const k = `${s0.toFixed(1)}|${s1.toFixed(1)}|${cars}`;
    let p = m.get(k);
    if (!p) {
      let by = this.lims.get(R);
      if (!by) this.lims.set(R, (by = { all: limitsAlong(this.limits, R.pieces, R.length, { top: VMAX * 3.6 }) }));
      const lim = (by[cars] ??= heldBehind(by.all, R.length, T3.length * cars + COUPLING_GAP * (cars - 1)));
      m.set(k, (p = runProfile(lim, s0, s1)));
    }
    return p;
  }

  // (`where`'s: _run by the knot or the move that asks for it, kept once the day is planned. A knot and a move are one
  // vehicle's, whose cars never change, so they stand for `cars` too)
  _runOf(of, R, s0, s1, cars) {
    let p = this.runBy.get(of);
    if (p === undefined) this.runBy.set(of, (p = this._run(R, s0, s1, cars)));
    return p;
  }

  // the shortest time route R's stretch s0..s1 is driven in between two stands
  _stretchTime(R, s0, s1, cars) {
    return this._run(R, s0, s1, cars)?.total ?? driveTime(s1 - s0);
  }

  _tripRoute(r) {
    if (!this.cache.has(r.shape)) this.cache.set(r.shape, new GraphRoute(this.g, r.edges.map((e) => e.slice(0, 4))));
    return this.cache.get(r.shape);
  }

  // [[s, departure], ...]: the trip's calls (the feed's stops and departures) matched in order to its route's stops,
  // from the route's start to its end, none sooner than the tram can drive it (from `ready` on)
  _knots(trip, r, cars, ready = -Infinity) {
    const R = this._tripRoute(r);
    if (trip.drive) { // (a works car's: it stands at its ends alone and is driven between them as its sheet has it)
      const { start, run } = trip.drive(R, ready), K = [[0, start], [R.length, start + run.total]];
      this.runBy.set(K[0], { total: run.total, pos: (u) => Math.min(K[1][0], run.pos(u)) }); // (K cut short by a full terminus, _rest)
      return K;
    }
    const out = callsOn(this.day, trip.i, r.stops).map(([k, t]) => [r.stops[k][1], t]);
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
    if (out[0][0] > 0.5) out.unshift([0, out[0][1] - this._stretchTime(R, 0, out[0][0], cars)]);
    const z = out[out.length - 1];
    if (r.length - z[0] > 0.5) out.push([r.length, z[1] + this._stretchTime(R, z[0], r.length, cars)]);
    out[0][1] = Math.max(out[0][1], ready);
    for (let i = 0; i + 1 < out.length; i++) out[i + 1][1] = Math.max(out[i + 1][1], out[i][1] + this._stretchTime(R, out[i][0], out[i + 1][0], cars));
    return out;
  }

  // Where vehicle v is at time t: { move, R (the GraphRoute it is on), s, standing, until? (a trip's stand at a stop: the
  // departure it waits for) } or null (in its depot). With the limits' file a trip's stretch is driven at the track's
  // limits and the tram stands at the stop until its departure; without, the stretch is spread over its time.
  // `out`: an answer given before, written over (`until` undefined where there is none)
  where(v, t, out = null) {
    const p = this.plan(v);
    if (!p || t < p[0].t0 || t > p[p.length - 1].t1) return null;
    let m = p[0];
    for (let i = 0; i < p.length && p[i].t0 <= t; i++) m = p[i];
    const R = m.segs[0], o = out || { move: null, R: null, s: 0, standing: false, until: undefined };
    o.move = m; o.R = R; o.until = undefined;
    if (m.kind === 'rest') { // (on its resting track: driving its legs, standing between them)
      let s = 0;
      for (const g of m.legs) {
        if (t < g.t0) break;
        if (t < g.t1) { o.s = g.s0 + along(g.s1 - g.s0, g.t1 - g.t0, t - g.t0); o.standing = false; return o; }
        s = g.s1;
      }
      o.s = s; o.standing = true;
      return o;
    }
    if (m.kind !== 'trip') {
      const T = m.t1 - m.t0, run = m.kind === 'out' || m.kind === 'in' ? this._runOf(m, R, 0, R.length, v.cars) : null; // (a depot run at the limits: _depotTime)
      o.s = run ? run.pos(t - m.t0) : along(R.length, T, t - m.t0); o.standing = t >= m.t1;
      return o;
    }
    const K = m.knots;
    if (t <= K[0][1]) { o.s = K[0][0]; o.standing = true; o.until = K[0][1]; return o; }
    for (let i = 0; i < K.length - 1; i++) {
      const a = K[i], b = K[i + 1], t1 = b[1];
      if (t > t1) continue;
      const s0 = a[0], t0 = a[1], s1 = b[0], run = this._runOf(a, R, s0, s1, v.cars);
      if (run) {
        o.standing = t - t0 >= run.total;
        o.s = o.standing ? s1 : s0 + run.pos(t - t0);
        if (o.standing) o.until = t1;
        return o;
      }
      const arrive = t1 - Math.min(DWELL, Math.max(0, t1 - t0 - driveTime(s1 - s0))); // (it stands DWELL s before the next departure where the time leaves it)
      o.s = s0 + along(s1 - s0, arrive - t0, t - t0); o.standing = t >= arrive;
      return o;
    }
    o.s = K[K.length - 1][0]; o.standing = true;
    return o;
  }
}
