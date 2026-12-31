// SPDX-License-Identifier: AGPL-3.0-or-later
// The Christmas greasing car (#1554): Prague's track greasing car 5572 goes round the city in lights in the Christmas
// season, on a way of its own through 238 stops, from Vozovna Pankrác and back there. The operator publishes its run
// sheets (src/greasingRun.json, written from them by tools/greasing_run.py: each stop's platform and the minutes of a
// working day's sheet and a weekend's). Here that is made a vehicle of the day like the timetable's (src/cityRuns.js
// Fleet), and nothing of it is fetched outside the season (src/cityDrive.js greasingOf). Pure: no DOM and no drawing
// (src/greasingCarModel.js).
//
// - **Its way:** the shortest forward over the city's graph from platform to platform (src/cityRuns.js Ways), cut into
//   trips where the sheets have it stand: its trips' ends are the termini's as any tram's, so it waits on the loop's
//   resting tracks in the queue there (Fleet `_rest`), not at the platform it came to: a choice, the sheets do not say
//   where in the loop it stands.
// - **Its times:** the sheets give one time to a stop it passes and two where it stands. It stops at none it passes. It
//   passes each within the minute the sheet gives, at an even pace between, never faster than the track's limits,
//   each held until its rear has left it (`paced`; src/cityRuns.js heldBehind). Held up, it makes its time up at those
//   limits (its `pace`, src/cityTrams.js step), having no stops to wait at.
// - **Its days** (`sheetOf`): every day of the season but 24 and 31 December, a working day's sheet on working days, the
//   weekend's on Saturdays, Sundays and the holidays. The sheets are dated 4 January 2027 (working
//   days; the page's of 23 December before it had other minutes) and 25 December 2026; that the season's other days, and
//   other seasons, run the same is assumed, and F8 says so. The operator's page (read 2026-12-31) has it out on every day
//   of the list but 31 December.
import { christmasSeason } from './season.js';
import { Ways, runProfile, heldBehind, VMAX } from './cityRuns.js';
import { T3 } from './tram.js';
import { nearestEdge } from './freeRide.js';
import { limitsAlong } from './edgeLimits.js';
import { patient } from './patient.js';

const REACH = 9000;   // m: the longest leg between two stops looked for (tools/greasing_run.py BOUND)
const EARLY = 10, LATE = 50; // s of its minute the car aims to pass a stop in
const BLEND = 60;     // m either side a change of its pace is spread over
const FIT = 6;        // times its pace is set by what came out of it (paced)
const ID = '5572';

// The sheet the car runs by on `date` ('YYYY-MM-DD' or 'YYYYMMDD'): 'workday', 'weekend', or null (not out); null too
// outside the season
export function sheetOf(date) {
  if (!christmasSeason(date)) return null;
  const [, y, m, d] = /^(\d{4})-?(\d{2})-?(\d{2})$/.exec(String(date)), day = `${m}-${d}`;
  if (day === '12-24' || day === '12-31') return null;
  const w = new Date(Date.UTC(+y, m - 1, +d)).getUTCDay();
  return w === 0 || w === 6 || day === '12-25' || day === '12-26' || day === '01-01' ? 'weekend' : 'workday';
}

// The car's pace: the evenest times at which it passes `gates` ([[x, lo, hi], ...], x the time a free run at the limits
// takes there, lo and hi the window it is to pass in) from (0, start), never faster than that run: the taut string
// through the windows. A window it cannot reach in time moves later with it. Returns the times, one a gate.
export function evenTimes(gates, start) {
  const n = gates.length, lo = [], hi = [];
  for (let i = 0, x = 0, t = start; i < n; i++) { t = Math.max(gates[i][1], t + gates[i][0] - x); x = gates[i][0]; lo[i] = t; }
  for (let i = n - 1; i >= 0; i--) hi[i] = Math.max(lo[i], Math.min(gates[i][2], i + 1 < n ? hi[i + 1] - (gates[i + 1][0] - gates[i][0]) : Infinity));
  const out = new Array(n);
  // (from each bend on: the next is where the tightest upper and lower slopes cross)
  for (let i = -1, x0 = 0, t0 = start; i < n - 1;) {
    let least = -Infinity, most = Infinity, a = i + 1, b = i + 1, to = -1, at = 0;
    for (let k = i + 1; k < n; k++) {
      const dx = Math.max(1e-9, gates[k][0] - x0), u = (lo[k] - t0) / dx, w = (hi[k] - t0) / dx;
      if (u > most) { to = b; at = hi[b]; break; }
      if (w < least) { to = a; at = lo[a]; break; }
      if (u >= least) { least = u; a = k; }
      if (w <= most) { most = w; b = k; }
    }
    if (to < 0) { to = n - 1; at = Math.max(lo[to], Math.min(hi[to], (lo[to] + hi[to]) / 2)); if ((at - t0) / Math.max(1e-9, gates[to][0] - x0) > most) { to = b; at = hi[b]; } else if ((at - t0) / Math.max(1e-9, gates[to][0] - x0) < least) { to = a; at = lo[a]; } }
    const dx = gates[to][0] - x0;
    for (let k = i + 1; k <= to; k++) out[k] = dx > 1e-9 ? t0 + (at - t0) * (gates[k][0] - x0) / dx : at;
    i = to; x0 = gates[to][0]; t0 = at;
  }
  return out;
}

// The drive along a route of `length` m past `points` ([[s, the second its minute begins], ...], the first its start, the
// last its end) from `start`: { total, pos(τ), when(s), pace(s) (how much faster the limits let it go there, 1 and up) }
export function paced(lim, length, points, start) {
  const free = runProfile(lim, 0, length), P = points.slice(1);
  const T = evenTimes(P.map(([s, t]) => [free.when(s), t + EARLY, t + LATE]), start).map((t) => t - start);
  const n = Math.ceil(length) + 1, raw = new Float64Array(n + 1), F = new Float32Array(n), last = P.length - 1;
  const legs = P.map((_, k) => T[k] - (k ? T[k - 1] : 0)), slow = P.map(([s], k) => legs[k] / Math.max(1e-6, free.when(s) - (k ? free.when(P[k - 1][0]) : 0)));
  const pace = (s) => F[Math.max(0, Math.min(n - 1, Math.round(s)))], paceLim = { at: (s) => lim.at(s) / pace(s) };
  // (each leg's pace, blended into the next one's; the blending and its starts and brakings shift the times by some
  // seconds, so the legs' paces are set by what came out, FIT times over)
  let run = free;
  for (let fit = 0; fit < FIT; fit++) {
    for (let i = 0, k = 0; i < n; i++) { while (k < last && P[k][0] < i) k++; raw[i + 1] = raw[i] + Math.max(1, slow[k]); }
    for (let i = 0; i < n; i++) { const a = Math.max(0, i - BLEND), b = Math.min(n, i + BLEND + 1); F[i] = (raw[b] - raw[a]) / (b - a); }
    run = runProfile(paceLim, 0, length);
    P.forEach(([s], k) => { const had = run.when(s) - (k ? run.when(P[k - 1][0]) : 0); if (had > 1e-6) slow[k] = Math.max(1, slow[k] * legs[k] / had); });
  }
  return { ...run, pace };
}

// The run over the graph: `file` src/greasingRun.json; `routes` data/city.routes.json (where the timetable's routes stop
// at a platform, its sign's place where none does); `dir` data/city.speeds.json `dir`; `limits` data/city.limits.json;
// `names`: data/city.stops.json `stops`; `date` the day. { sheet, date, vehicle() (a new record for a Fleet), routes (its
// trips'), status(fleet, t, near) } , `sheet` null and no vehicle on a day it is not out
export function greasingRun({ file, graph, routes, dir, limits, names, date }) {
  if (file.format !== 1) throw new Error(`src/greasingRun.json is of format ${file.format}, the page reads 1`);
  const sheet = sheetOf(date), own = sheet && file.sheets[sheet];
  if (!sheet) return { car: file.car, date, sheet, routes: [], vehicle: null, status: () => ({ out: false, text: `Christmas greasing car ${file.car}: not out on ${date}` }) };
  const col = sheet === 'workday' ? 1 : 3, rows = file.rows, nameOf = new Map(names.map((s) => [s.id, s.name]));
  for (const [id, p] of Object.entries(file.places)) nameOf.set(id, p.name);

  // where on the track each platform is
  const at = new Map(), want = new Set(rows.map((r) => r[0]).filter(Boolean));
  for (const r of routes.routes) if (r.status === 'covered') {
    let i = 0, s0 = 0;
    for (const [id, s] of r.stops) {
      while (i < r.edges.length - 1 && s0 + Math.abs(r.edges[i][3] - r.edges[i][2]) < s) { s0 += Math.abs(r.edges[i][3] - r.edges[i][2]); i++; }
      if (!want.has(id)) continue;
      const [edge, d, f, t] = r.edges[i], m = at.get(id) || at.set(id, new Map()).get(id);
      if (!m.has(`${edge},${d}`)) m.set(`${edge},${d}`, { edge, dir: d, off: f + Math.min(Math.abs(t - f), s - s0) * Math.sign(t - f) });
    }
  }
  const both = (edge, off) => (dir[edge] ? [dir[edge]] : [1, -1]).map((d) => ({ edge, dir: d, off }));
  const places = (id) => {
    if (at.has(id)) return [...at.get(id).values()];
    if (file.places[id]) { const e = nearestEdge(graph, ...file.places[id].at, 0); return both(e.edge, e.off); }
    const q = routes.signs?.[id];
    if (!q) throw new Error(`no place on the track for ${nameOf.get(id) ?? 'the stop'} ${id}`);
    return both(q[0], q[1]);
  };

  // the trips: from where it stands to where it stands next, of one way through all the stops. A row without a platform is
  // passed on the way round a loop; where only such follow the stand, the next trip starts where this one ended. A stand off
  // any platform (`file.places`: the loop at Těšnov, the sheets' Florenc) is a terminus's loop between two platforms: the
  // trip ends at the one before it and the next begins at the one after, so the car has its turn among the trams that wait there
  const ways = new Ways(graph, dir, [], { deadEnds: false, bound: REACH }), kept = rows.map((_, i) => i).filter((i) => rows[i][0]);
  const way = lay(ways, kept.map((i) => [rows[i][0], places(rows[i][0])]), nameOf), stands = (r) => r[2] > r[1] || r[4] > r[3];
  const trips = [], recs = [], off = (k) => k < kept.length && !!file.places[rows[kept[k]][0]];
  for (let k = 0, t0 = rows[0][col + 1]; k < kept.length - 1;) {
    let e = k + 1;
    while (e < kept.length - 1 && !stands(rows[kept[e]]) && !off(e + 1)) e++;
    const id = `${ID}/${trips.length + 1}`, stops = [[rows[kept[k]][0], 0]], points = [[0, t0 * 60]], edges = [];
    for (let j = k + 1, s = 0; j <= e; j++) {
      for (const p of way[j]) {
        const z = edges[edges.length - 1];
        if (z && z[0] === p[0] && z[1] === p[1] && Math.abs(z[3] - p[2]) <= 1) z[3] = p[3]; else edges.push(p.slice());
      }
      s = edges.reduce((x, p) => x + Math.abs(p[3] - p[2]), 0);
      stops.push([rows[kept[j]][0], s]);
      points.push([s, rows[kept[j]][col] * 60]);
    }
    recs.push({ route: 'M', shape: id, status: 'covered', edges, length: stops[stops.length - 1][1], stops });
    trips.push({ id, points });
    k = e;
    if (e === kept.length - 1) break;
    if (off(e + 1)) t0 = rows[kept[k = e + 2]][col];
    else if (stopOf(rows[kept[e + 1]][0], file) === stopOf(rows[kept[e]][0], file)) t0 = rows[kept[k = e + 1]][col];
    else { const last = kept[e + 1] - 1; t0 = rows[last][last === kept[e] ? col + 1 : col]; }
  }
  const lims = new Map();
  const vehicle = () => ({ run: 1, digit: 4, depot: file.depot, depotIn: file.depot, line: 'M', night: false, cars: 1, works: file.car,
    trips: trips.map(({ id, points }) => ({ i: -1, id, line: 'M', dep: points[0][1], arr: points[points.length - 1][1], head: null, shape: id,
      // (src/cityRuns.js _trip: its start and end alone are stands, and the drive between them is this one)
      drive(R, ready) {
        const start = Math.max(points[0][1], ready);
        if (!lims.has(id)) lims.set(id, heldBehind(limitsAlong(limits, R.pieces, R.length, { top: VMAX * 3.6 }), R.length, T3.length));
        return { start, run: (this.run = paced(lims.get(id), R.length, points, start)) };
      } })),
    t0: trips[0].points[0][1], t1: trips[trips.length - 1].points.at(-1)[1], plan: null, why: null });
  const assumed = !Object.values(file.sheets).includes(isoOf(date));
  const status = (fleet, t, near = null) => {
    const v = fleet.vehicles.find((x) => x.works), p = v && fleet.plan(v), head = `Christmas greasing car ${file.car}`;
    const by = `the ${sheet === 'workday' ? "working day's" : "weekend's"} sheet of ${own}${assumed ? ', assumed for this day' : ''}`;
    if (!p) return { out: false, sheet, assumed, text: `${head}: not driven: ${v?.why ?? 'not in the day'}` };
    const w = fleet.where(v, t);
    if (!w) return { out: false, sheet, assumed, text: `${head}: in its depot, out ${hm(p[0].t0)}-${hm(p[p.length - 1].t1)} (${by})` };
    const n = near?.get(v), m = n?.move ?? w.move, s = n ? n.place.s - n.off : w.s, late = n?.late ?? 0;
    const i = p.indexOf(m), on = m.kind === 'trip' ? m : p.slice(i).find((x) => x.kind === 'trip');
    const rec = on && recs.find((r) => r.shape === on.trip.id), k = rec ? (on === m ? rec.stops.findIndex((x) => x[1] > s + 1) : 0) : -1;
    const next = k >= 0 ? { id: rec.stops[k][0], name: nameOf.get(rec.stops[k][0]), at: on.trip.run.when(rec.stops[k][1]) + on.t0, m: on === m ? rec.stops[k][1] - s : null } : null;
    const q = w.R.placeAt(w.s), xy = q && graph.pointAlong(q.edge, 0, q.off);
    const doing = m.kind === 'rest' ? `stands at ${m.place}` : m.kind === 'out' ? 'on its way out' : m.kind === 'in' ? 'on its way in' : on === m && k === 0 ? 'stands' : 'drives';
    return { out: true, sheet, assumed, kind: m.kind, s, late, near: !!n, next, xy, text: `${head}: ${doing}${next ? `, next ${next.name} ${hm(next.at)}` : ''}${late > 30 ? `, ${Math.round(late / 60)} min late` : ''} (${by})` };
  };
  return { car: file.car, date, sheet, assumed, routes: recs, trips, vehicle, status };
}

const isoOf = (date) => String(date).replace(/^(\d{4})-?(\d{2})-?(\d{2})$/, '$1-$2-$3');
const hm = (t) => `${Math.floor(t / 3600)}:${String(Math.floor(t / 60) % 60).padStart(2, '0')}`;
// the stop a platform is of, by its ID ('U473Z2P' -> 'U473'), a place's own key
const stopOf = (id, file) => (file.places[id] ? id : id.replace(/Z.*$/, ''));

// The shortest way through `calls` ([[id, its places], ...]) in their order: each call's pieces from the one before
// ([[edge, dir, from, to], ...], the first's none)
function lay(ways, calls, nameOf) {
  let best = calls[0][1].map((q) => ({ q, m: 0, segs: [], up: null }));
  for (let i = 1; i < calls.length; i++) {
    const next = [];
    for (const q of calls[i][1]) {
      let top = null;
      for (const a of best) {
        const w = ways.find(a.q, q);
        if (!w || w.length !== 1) continue;
        const m = a.m + w[0].reduce((x, p) => x + Math.abs(p[3] - p[2]), 0);
        if (!top || m < top.m) top = { q, m, segs: w[0], up: a };
      }
      if (top) next.push(top);
    }
    if (!next.length) throw new Error(`no way forward from ${nameOf.get(calls[i - 1][0])} to ${nameOf.get(calls[i][0])}`);
    best = next;
  }
  const chain = [];
  for (let b = best.reduce((x, y) => (y.m < x.m ? y : x)); b; b = b.up) chain.push(b.segs);
  return chain.reverse();
}

// The day's car, its run fetched: `ctx`'s parts as src/cityDrive.js greasingOf gives them
export async function greasingCar(ctx) {
  const r = await patient(new URL('./greasingRun.json', import.meta.url).href);
  if (!r.ok) throw new Error(`src/greasingRun.json: ${r.status}`);
  return greasingRun({ ...ctx, file: r.json() });
}
