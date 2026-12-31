// SPDX-License-Identifier: AGPL-3.0-or-later
// The player's run on the city's page (#985 step 3, #1183): a trip of the day's timetable picked in the menu
// (src/runPicker.js) and the trips its vehicle drives after it, one after another, as one route over the city's graph.
// Each trip's route is its shape's (data/city.routes.json, tools/graph_routes.py); between two trips the way from the
// last one's end to the next one's start, round the terminus's loop, is the shortest a one-ended car may drive
// (src/cityRuns.js Ways without reversing at a track's dead end: forward the way trams run on each edge, `forward`). The
// chain stops at the vehicle's last trip (its pull-in, a depot break) or where it cannot go on: a trip whose shape the
// graph does not cover, or a turn with no way forward. There the track ends at the terminus for two-way trams (Libuš and
// Pankrác, the maintainer, 2026-12-10, #1185): the one-ended car has no way back and driving in reverse is not
// implemented, so the run ends there for the player (`endAt`, the stop's name, for the warning). `why` says which; the
// ride goes on free past the chain's end (src/freeRide.js).
// Pure: no DOM. The record has the form of a route of data/city.routes.json, so src/freeRide.js follows it as it does
// one, with the trips along it (`trips`, each its stretch [s0, s1] of the record) and each stop's departure in the
// timetable and trip (`stops` [[id, s, metres aside, departure or null, trip's index in `trips`, the call's place in its
// trip or null], ...]; a route's
// stops are [[id, s, metres aside], ...], tools/graph_routes.py).

// The feed's calls of trip `i` (its index in day.trips; the worker's answer with ids: stopIds, callStops, calls)
// matched in order to a route's stops ([[stop id, s], ...]): [[k (the route stop's index), departure s, c (the call's
// place in the trip)], ...]. A call whose stop the route does not have next is skipped, as a route stop no call names
// (src/cityRuns.js _knots reads it too).
export function callsOn(day, i, stops) {
  const ids = day.stopIds, calls = day.callStops?.[i], times = day.calls?.[i], out = [];
  if (!ids || !calls || !times) return out;
  let j = 0;
  for (let c = 0; c < calls.length; c++) {
    const id = ids[calls[c]];
    let k = j;
    while (k < stops.length && stops[k][0] !== id) k++;
    if (k < stops.length) { out.push([k, times[2 * c + 1], c]); j = k + 1; }
  }
  return out;
}

// The PID feed uses paired letters (tools/announcements.py). Retain them only
// in the display state, leaving names used for navigation and speech untouched.
export function withTransfer(name, icons) {
  if (!name || !icons) return name;
  const metro = [...icons.matchAll(/M([a-d])/g)].map(m => m[1].toUpperCase()).join('');
  return name + (/Ra|Sb/.test(icons) ? ' [R]' : '') + (metro ? ' [' + metro + ']' : '');
}

// Match displayed calls to positions once per trip. Skipped calls and unmapped
// stops must not advance every subsequent label by one.
export function signCalls(day, trip, stops) {
  if (!day?.names || !stops || !trip) return [];
  return callsOn(day, trip.i, stops).map(([k, , c]) => ({
    s: stops[k][1], name: withTransfer(day.names[day.calls[trip.i][2 * c]], day.signIcons?.get(stops[k][0])),
  })).filter((q) => q.name);
}

// the trip `id`'s run in `day` (src/runCards.js readRuns with ids): { run, vehicle, k (its place in the vehicle) } or null
export function runOf(day, id) {
  for (const run of day.runs) for (const vehicle of run.vehicles) {
    const k = vehicle.trips.indexOf(id);
    if (k >= 0) return { run, vehicle, k };
  }
  return null;
}

// The ways a one-ended car may take between two trips: src/cityRuns.js Ways forward only (no reversing at a track's
// dead end, nor in a depot's yard: no yards given). `graph`: TrackGraph; `dir`: data/city.speeds.json `dir`
export const forward = (Ways, graph, dir) => new Ways(graph, dir, [], { deadEnds: false });

// The plan's way between trip `a`'s move and trip `b`'s in a vehicle's moves (src/cityRuns.js Fleet `plan`): the one
// route it drives from a's end onto its resting track or round its loop to b's start, with the rest's move where it has
// one ({ R, rest }); null where the plan has a reversal there (a dead end's track, more than one route) or no such trips
function planWay(plan, a, b) {
  const i = plan.findIndex((m) => m.kind === 'trip' && m.trip.id === a), j = plan.findIndex((m) => m.kind === 'trip' && m.trip.id === b);
  if (i < 0 || j !== i + 2 && j !== i + 1) return null;
  if (j === i + 1) return { R: null, rest: null }; // (it leaves from where it arrived: no turn)
  const m = plan[i + 1];
  return m.segs.length === 1 ? { R: m.segs[0], rest: m.kind === 'rest' ? m : null } : null;
}

// route R's pieces on from the place [edge, dir, from, to]'s end lies on it ([[edge, dir, from, to], ...]) and where on
// R that is, or null where R does not pass it
function onFrom(R, z) {
  for (const [i, p] of R.pieces.entries()) {
    if (p.edge !== z[0] || p.dir !== z[1] || z[3] < Math.min(p.from, p.to) - 0.5 || z[3] > Math.max(p.from, p.to) + 0.5) continue;
    const s = p.s0 + Math.abs(z[3] - p.from);
    return { s, pieces: [[p.edge, p.dir, z[3], p.to], ...R.pieces.slice(i + 1).map((q) => [q.edge, q.dir, q.from, q.to])] };
  }
  return null;
}

// The route the player drives from trip `id` on: { rec, run, vehicle, trips, why, endAt } or { error }. `day`: the
// worker's answer (trips [[id, line, first, dep, last, arr, head, shape], ...]); `byShape`: Map(shape -> route of
// data/city.routes.json); `ways`: `forward` (null: the first trip alone); `max`: the most trips chained. `endAt`: the
// stop where the chain ends at a turn with no way forward, else null. `plan`: the vehicle's moves as the timetable's
// trams are planned (src/cityRuns.js Fleet, #1247): each turn takes the plan's way onto its resting track, where that
// has no reversal; else the shortest way forward. The record's `turns` say which, one a turn: { after (the trip's index
// in `trips`), how ('plan' | 'forward'), place, track (a rest's), s (where on the record its way begins), rest (its
// move) }. With the plan, a chain that reaches the vehicle's last trip goes on into its depot's yard by the plan's
// pull-in, to the hall track's end the way reaches or where it reverses (the record's `pullIn`: { s0, depot, reverses }).
// `depot` (with the plan, the vehicle's first trip): the run begins in its depot's yard, on the plan's pull-out from
// where it leaves the hall track (or reverses) to the first trip's start, at the plan's time: the first departure worked
// back over the way at the yard's speed, as the timetable's tram leaves (the record's `pullOut`: { s1 (where the first
// trip begins), depot, t0, reverses }).
const byId = new WeakMap(); // a day's trips and their indices by their id, made once a day
export function runRoute(day, byShape, ways, id, max = Infinity, plan = null, { depot = false } = {}) {
  if (!byId.has(day)) byId.set(day, { trip: new Map(day.trips.map((t) => [t[0], t])), index: new Map(day.trips.map((t, i) => [t[0], i])) });
  const { trip, index } = byId.get(day);
  const t0 = trip.get(id);
  if (!t0) return { error: `no trip ${id} in the timetable of ${day.date}` };
  const at = runOf(day, id);
  const ids = at ? at.vehicle.trips.slice(at.k) : [id];
  const edges = [], stops = [], trips = [], turns = [];
  let length = 0, why = null, endAt = null, pullOut = null;
  const add = (pieces) => {
    for (const p of pieces) {
      const q = p.slice(0, 4), z = edges[edges.length - 1];
      // (a piece going on where the last one ends, on its edge and way: one piece)
      if (z && z[0] === q[0] && z[1] === q[1] && Math.abs(z[3] - q[2]) < 1) { length += Math.abs(q[3] - z[3]); z[3] = q[3]; continue; }
      edges.push(q);
      length += Math.abs(q[3] - q[2]);
    }
  };
  // (its pull-out, #1247: the plan's last way out of the yard, past any reversal there, where it ends at the first trip's start)
  const outs = depot && plan && at?.k === 0 ? plan.filter((m) => m.kind === 'out') : [], R0 = outs.length ? outs[outs.length - 1].segs[0] : null;
  const r0 = byShape.get(t0[7]), e0 = r0?.edges[0], z0 = R0?.pieces[R0.pieces.length - 1];
  if (z0 && e0 && z0.edge === e0[0] && z0.dir === e0[1] && Math.abs(z0.to - e0[2]) < 1) {
    add(R0.pieces.map((q) => [q.edge, q.dir, q.from, q.to]));
    pullOut = { s1: length, depot: at.vehicle.depot, t0: outs[outs.length - 1].t0, reverses: outs.length > 1 };
  }
  for (const [k, tid] of ids.entries()) {
    const t = trip.get(tid), r = t && byShape.get(t[7]);
    if (!r || r.status !== 'covered') {
      why = !t ? `trip ${tid} is not in the day's trips` : `trip ${tid} (line ${t[1]}): ${r ? `its route ${r.shape} is ${r.status}` : `its shape ${t[7] || '–'} is no route over the graph`}`;
      if (!k) return { error: why };
      break;
    }
    if (k >= max) { why = `the first ${max} trips`; break; }
    if (k) { // (the turn from the last trip's end to this one's start: the plan's, else the shortest forward)
      const z = edges[edges.length - 1], e0 = r.edges[0];
      const pw = plan && planWay(plan, ids[k - 1], tid), on = pw?.R ? onFrom(pw.R, z) : null, last = on?.pieces[on.pieces.length - 1];
      const turn = { after: trips.length - 1, how: 'forward', place: pw?.rest?.place ?? null, track: pw?.rest?.track ?? null, s: length, rest: null };
      if (pw && !pw.R && z[0] === e0[0] && z[1] === e0[1] && Math.abs(z[3] - e0[2]) < 1) turn.how = 'plan';
      else if (on && last[0] === e0[0] && last[1] === e0[1] && Math.abs(last[3] - e0[2]) < 1) {
        // (its rest's places along the plan's route: the record's own from where that route begins)
        Object.assign(turn, { how: 'plan', s: length - on.s, rest: pw.rest });
        add(on.pieces);
      } else {
        const segs = ways ? ways.find({ edge: z[0], dir: z[1], off: z[3] }, { edge: e0[0], dir: e0[1], off: e0[2] }) : null;
        if (!segs || segs.length !== 1) {
          endAt = trips[trips.length - 1].to;
          why = `the track ends at ${endAt}: no way forward from trip ${ids[k - 1]}'s end to trip ${tid}'s start`;
          break;
        }
        add(segs[0]);
      }
      turns.push(turn);
    }
    // (its plan ends it at another platform than the timetable's, that of its line's own resting track by a fact: Vozovna
    // Pankrác's 18 at D, #1608)
    const s0 = length, ends = plan?.find((m) => m.kind === 'trip' && m.trip.id === tid)?.ends ?? null;
    add(ends ? ends.R.pieces.map((q) => [q.edge, q.dir, q.from, q.to]) : r.edges);
    // (each stop with its departure in the timetable where a call names it, its trip's place in the chain and the
    // call's place in its trip: the menu's start stop, #1202)
    const calls = new Map(callsOn(day, index.get(tid), r.stops).map(([q, d, c]) => [q, [d, c]]));
    r.stops.forEach(([sid, s, aside = null], q) => stops.push([...(ends && q === r.stops.length - 1 ? [ends.stop ?? sid, s0 + ends.R.length] : [sid, s0 + s]), aside, calls.get(q)?.[0] ?? null, trips.length, calls.get(q)?.[1] ?? null]));
    trips.push({ id: tid, line: t[1], from: t[2], dep: t[3], to: t[4], arr: t[5], head: t[6], shape: t[7], s0, s1: length,
      byStops: r.by === 'stops' ? r.why : null }); // (why its route is made of its stops' order alone, src/routeMatch.js wayOf)
  }
  let pullIn = null;
  if (!why && at) {
    why = 'the vehicle\'s last trip';
    // (its pull-in, #1247: the plan's way into its depot's yard on from the last trip's end, up to a reversal there)
    const inn = plan ? plan.filter((m) => m.kind === 'in') : [], on = inn.length ? onFrom(inn[0].segs[0], edges[edges.length - 1]) : null;
    if (on) {
      pullIn = { s0: length, depot: at.vehicle.depotIn || at.vehicle.depot, reverses: inn.length > 1 };
      add(on.pieces);
      why = `into depot ${pullIn.depot}`;
    }
  }
  const run = at?.run ?? null;
  const rec = { shape: run ? `run ${run.group}/${run.number}` : `trip ${id}`, route: t0[1], direction: 0, status: 'covered',
    length, edges, stops, trips, turns, pullIn, pullOut };
  return { rec, run, vehicle: at?.vehicle ?? null, trips, why, endAt };
}

// The menu's warning: Map(trip id -> the stop's name) for just the trip that reaches a turn with no way forward.
// Earlier trips of its chain may even leave that same stop (#1382). Chain again from the trip after each such end.
export function runEnds(day, byShape, ways) {
  const out = new Map();
  for (const run of day.runs) for (const v of run.vehicles) {
    for (let k = 0; k < v.trips.length;) {
      const x = runRoute(day, byShape, ways, v.trips[k]);
      if (x.error) { k++; continue; }
      if (x.endAt) out.set(x.trips.at(-1).id, x.endAt);
      k += x.trips.length;
    }
  }
  return out;
}

// the trip of the record under route position s (the record's own s: the ride's minus its s0): the last one begun
export function tripAt(rec, s) {
  let out = rec.trips[0];
  for (const t of rec.trips) if (s >= t.s0 - 1) out = t;
  return out;
}

// the run's address on the city's page: the trip and its day; `stop`, the call of the trip it begins at (the first: none);
// `depot`: from its depot's yard, the vehicle's first trip (#1247)
export const runUrl = (id, date, stop = 0, depot = false) => `?line=city&trip=${encodeURIComponent(id)}${date ? `&day=${date}` : ''}${stop > 0 ? `&stop=${stop}` : ''}${depot ? '&depot=1' : ''}`;
// the route stop of record `rec` a run begins at: the first of its first trip whose call is `call` or after it, else 0
export const startStop = (rec, call) => (call > 0 ? Math.max(0, rec.stops.findIndex((x) => x[4] === 0 && x[5] != null && x[5] >= call)) : 0);
