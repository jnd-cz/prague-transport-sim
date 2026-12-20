// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): a vehicle's whole day driven by the autopilot on the city's page, trip after trip
// round the termini's loops, among the timetable's trams alone (no cars, no walkers; the passengers at the stops board
// as on any run) (#1017). tools/city_shifts.py opens the page and runs it:
//   const { shift } = await import('/tools/bench/city_shift.js'); await shift({ run: '31/10', date: '2026-12-18' })
// The day is read as the menu reads it (src/timetables.js dayTimetable: the host's pack where it has the day), so a trip's
// route is the one the player would get (src/dayRoutes.js). The run begins at the vehicle's first trip, in its depot's
// yard where the plan has its pull-out, and goes on until the chain ends. Where it ends early (a track's end for a one-ended
// car, a trip with no route, the tram stuck or off its route), that is written down and the drive begins again at the
// vehicle's next trip, so one fault does not hide the rest of the day.
//
// What it counts, each with its clock, trip and place ([x, y] in the city's frame):
// - `trips`: each trip's route (its length, calls named by the timetable and those found on it, why where it is made of
//   its stops alone), how the turn before it was found, its first departure's and its arrival's seconds behind the
//   timetable, the most a stop's departure was behind, the stops missed, the points lost by kind;
// - `stands`: our tram standing over STAND s with the timetable not asking for it (not at a stop before its departure,
//   not on a resting track), by what the autopilot stopped for, with the signal and the tram ahead;
// - `collisions`, `passed` (our heads passed at stop), `redRuns` (the timetable's trams'), `derailed`, `off`;
// - `overlaps`: pairs of trams one inside another on one track, with the seconds; `conflicts`: conflicting groups of a
//   controller open together, with the seconds;
// - `others`: the timetable's trams held over HELD s at one place, by why; `late`: the most one was behind;
// - `jams`: the circles of trams that each wait for the next, which nothing ends: who, where, and each one's last PAST s.
import { Autopilot } from '../../src/autopilot.js';
import { readRuns } from '../../src/runCards.js';
import { archiveIndex, dayTimetable, timetableBuffer } from '../../src/timetables.js';
import { feedDays } from '../../src/gtfsRuns.js';

const STAND = 60;    // s of a stand before it is written down
const HELD = 300;    // s another tram is held before it is
const STUCK = 900;   // s our tram stands past its departure before the drive gives up on the trip
const JAM = 30;      // s a circle of trams each waiting for the next lasts before it is written down
const TRACE = 40;    // half seconds of our driving kept with a collision
const PAST = 90;     // s of each tram's way kept with a circle
const MAX = 400;     // of a list at most
const N = 3;         // steps between two looks (each poses what is near once, src/cityDrive.js api.step)

const json = async (u) => { const r = await fetch(u); if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); };
export const hms = (t) => [Math.floor(t / 3600), Math.floor(t / 60) % 60, Math.floor(t) % 60].map((v) => String(v).padStart(2, '0')).join(':');
const r1 = (v) => Math.round(v * 10) / 10;

// the day as the menu reads it: { date, trips, runs, calls, ... } (src/runCards.js readRuns), once a page
async function dayOf(date) {
  window._shiftDays ??= new Map();
  if (!window._shiftDays.has(date)) window._shiftDays.set(date, (async () => {
    const [depots, truth, zip, { versions, pack }] = await Promise.all([json('/data/city.depots.json'), json('/data/truth.json'),
      fetch('/data/tram.gtfs.zip').then((r) => r.arrayBuffer()), archiveIndex()]);
    const game = { ...(await feedDays(zip)), buffer: zip, size: zip.byteLength };
    const { pick, date: day } = dayTimetable([], game, date, versions, pack);
    if (day !== date) throw new Error(`no timetable of ${date} here (the nearest: ${day})`);
    return readRuns(await timetableBuffer(pick, game), { ...truth.vehicleRuns, track: depots.stops }, date, { calls: true, ids: true });
  })());
  return window._shiftDays.get(date);
}

// the vehicles of run `run` ('31/10') on `date`: [{ ids, depot, depotIn }]
export async function vehicles(run, date) {
  const day = await dayOf(date), of = day.runs.find((r) => `${r.group}/${r.number}` === run);
  if (!of) throw new Error(`no run ${run} on ${date}`);
  return of.vehicles.map((v) => ({ ids: v.trips, depot: v.depot, depotIn: v.depotIn }));
}

// { hits: the pairs of trams near, ours among them, one inside another on one track }
function inside(A) {
  const T = A.trams, out = [];
  const all = [...T.near].map(([v, n]) => ({ id: `${n.move.trip?.line ?? v.line}/${v.run}`, R: n.R, s: n.place.s, l: n.place.length, n }))
    .concat([{ id: 'ours', R: A.ride.route, s: A.ride.s, l: A.tram.length }]);
  for (const a of all) for (const b of all) {
    if (a === b) continue;
    const f = T._sOn(T._along(a.R), b.R, b.s);
    if (f !== null && f > a.s - a.l + 0.3 && f < a.s - 0.3) out.push([a, b, r1(f - (a.s - a.l))]);
  }
  return out;
}

export async function shift({ run, date, vehicle = 0, seed = 1, from = 0, to = Infinity, h = 1 / 30, chunk = 600, progress = null } = {}) {
  const V = (await vehicles(run, date))[vehicle], day = await dayOf(date), wall = performance.now();
  if (!V) throw new Error(`no vehicle ${vehicle} in run ${run}`);
  const tripOf = new Map(day.trips.map((t, i) => [t[0], { t, i }]));
  const ids = V.ids.slice(0, Math.min(V.ids.length, to));
  const R = { run, date, vehicle, seed, depot: V.depot, depotIn: V.depotIn, planned: V.ids.length, trips: [], begins: [], stands: [], collisions: [], passed: [], redRuns: [],
    overlaps: [], conflicts: [], others: [], bad: [], jams: [], late: { s: 0 }, derailed: 0, off: 0, km: 0, steps: 0 };
  const put = (list, x) => { if (list.length < MAX) list.push(x); else R.cut = true; return x; };
  window.headless = true;
  window.runSeed = seed >>> 0;
  for (let k = from; k < ids.length;) {
    const url = `?trip=${encodeURIComponent(ids[k])}&day=${date}&temp=autumn&weather=dry&traffic=off${k === 0 ? '&depot=1' : ''}`;
    let begun = null;
    try { begun = await window.cityPage.begin(url); } catch (e) { begun = null; R.error = String(e); }
    if (!begun) {
      const t = tripOf.get(ids[k])?.t;
      put(R.begins, { k, trip: ids[k], failed: document.getElementById('menuMsg')?.textContent || 'the run not begun' });
      put(R.trips, { k, trip: ids[k], line: t?.[1], from: t?.[2], to: t?.[4], dep: t && hms(t[3]), driven: false });
      k++;
      continue;
    }
    const A = window.ride, G = A.game, L = A.ride.line, T = A.trams, J = A.junctions, rec = L.rec;
    A.paused = true;
    A.pilot = new Autopilot();
    G.pilot = A.pilot;
    const base = k, first = { k, trip: ids[k], at: hms(G.clock), chained: rec.trips.length, pullOut: !!rec.pullOut, pullIn: rec.pullIn?.depot ?? null };
    put(R.begins, first);
    const rel = () => A.ride.s - L.s0;
    const here = () => { const [x, y] = A.ride.at(A.ride.s); return [Math.round(x), Math.round(y)]; };
    const now = () => { let n = 0; rec.trips.forEach((t, i) => { if (rel() >= t.s0 - 1) n = i; }); return n; };
    const at = () => { const n = now(), tr = rec.trips[n]; return { k: base + n, line: tr.line, turn: rel() > tr.s1 + 1 || undefined, clock: hms(G.clock), xy: here(), rel: Math.round(rel()), next: G.stops[G.nextStop]?.name ?? null }; };
    // each trip's route, before it is driven
    const rows = rec.trips.map((t, n) => {
      const { i } = tripOf.get(t.id), calls = day.callStops[i].length, stops = rec.stops.filter((x) => x[4] === n);
      const turn = rec.turns[n - 1];
      return put(R.trips, { k: base + n, trip: t.id, line: t.line, from: t.from, to: t.to, dep: hms(t.dep), arr: hms(t.arr), km: r1((t.s1 - t.s0) / 1000), shape: t.shape,
        calls, stops: stops.length, named: stops.filter((x) => x[3] !== null).length, byStops: t.byStops ?? undefined,
        turn: turn ? { how: turn.how, m: Math.round(t.s0 - rec.trips[n - 1].s1), track: turn.track, rest: !!turn.rest } : null, driven: null });
    });
    const collision = G.collision, msg = G.msg, jhits = { n: G.collisions || 0 }, conf = new Map(), over = new Map(), held = new Map(),
      past = new Map(), circles = new Map(), trace = [], name = (v) => (!v ? null : v === 'us' ? 'ours' : v.line !== undefined ? `${v.line}/${v.run}` : '?');
    let lastHalf = -Infinity;
    G.msg = function (text, kind, ...a) { if (kind === 'bad') put(R.bad, { ...at(), text: String(text).slice(0, 160), ...(R.bad.length < 40 ? { trace: trace.slice(-16) } : {}) }); return msg.call(this, text, kind, ...a); };
    let red = T.redRuns.length, passed = G.signalsPassed.length, stand = null, lastSecond = -Infinity, steps = 0, stop = null, logged = 0;
    const second = () => {
      const tr = A.tram, p = A.pilot, st = G.stops[G.nextStop], rest = G.restHold();
      // our tram standing with the timetable not asking for it
      const waits = (st?.arrived && !st.done && st.sched !== null && G.clock < st.sched + 5) || (rest && rest.until !== Infinity && Math.abs(rest.s - A.ride.s) < 30);
      if (Math.abs(tr.v) < 0.1 && !waits) {
        if (!stand) {
          const sig = G.signals.find((x) => x.s > A.ride.s);
          stand = { ...at(), s: 0, over: 0, why: p?.stopWhy ?? null, doors: G.doorState, atStop: st?.arrived && !st.done ? st.name : undefined, sig: sig && sig.s - A.ride.s < 60 ? { key: sig.key, d: r1(sig.s - A.ride.s), state: sig.state, xy: undefined } : null };
        }
        stand.s++;
        if (!(G.clock < (st?.sched ?? -Infinity) + 5)) stand.over++; // (behind a tram at a terminus till its own departure: no fault)
        if (stand.s === STAND) put(R.stands, stand);
        if (stand.s >= STAND && stand.s % 60 === 0) {
          const g = G.tramAheadGap(), u = T.aheadOf, n = u && T.near.get(u);
          stand.now = { why: p?.stopWhy ?? null, gap: g === null ? null : r1(g), yield: T.meYield ? { d: r1(T.meYield.at - A.ride.s), to: T.meYield.to?.line ? `${T.meYield.to.line}/${T.meYield.to.run}` : String(T.meYield.to) } : null,
            ahead: n ? { id: `${u.line}/${u.run}`, kind: n.move.kind, why: n.why, v: r1(n.v), late: Math.round(n.late || 0) } : null, doors: G.doorState, waiting: st?.waiting, alight: st?.alight };
        }
        if (stand.over >= STUCK) stop = 'stuck';
      } else stand = null;
      // trams one inside another, and conflicting groups open together
      for (const [a, b, d] of inside(A)) {
        const key = `${a.id}|${b.id}`, o = over.get(key);
        if (o && G.clock - o.last < 5) { o.o.s++; o.last = G.clock; o.o.deep = Math.max(o.o.deep, Math.min(d, a.l - d)); }
        else {
          const [x, y] = T._xy(a.R, a.s), w = (q) => (q.n ? { kind: q.n.move.kind, why: q.n.why, v: r1(q.n.v) } : { v: r1(tr.v) });
          over.set(key, { last: G.clock, o: put(R.overlaps, { a: a.id, b: b.id, clock: hms(G.clock), k: base + now(), xy: [Math.round(x), Math.round(y)], s: 1, deep: Math.min(d, a.l - d), as: w(a), bs: w(b) }) });
        }
      }
      if (J) for (const [id, c] of J.ctl) for (const [a, m] of c.J.conf) for (const b of m.keys()) if (a < b && c.J.open(a) && c.J.open(b)) {
        const key = `${id}|${a}|${b}`, o = conf.get(key);
        if (o && G.clock - o.last < 5) { o.o.s++; o.last = G.clock; }
        else conf.set(key, { last: G.clock, o: put(R.conflicts, { ctl: id, groups: [a, b], clock: hms(G.clock), k: base + now(), s: 1 }) });
      }
      // the timetable's trams held at one place
      for (const [v, n] of T.near) {
        if ((n.late || 0) > R.late.s) R.late = { s: Math.round(n.late), who: `${v.line}/${v.run}`, kind: n.move.kind, why: n.why, clock: hms(G.clock) };
        const free = n.v > 0.1 || (n.stopUntil != null && n.stopUntil > G.clock) || n.move.kind === 'rest';
        let o = held.get(v);
        if (free) { if (o) held.delete(v); continue; }
        if (!o) held.set(v, (o = { s: 0, o: null }));
        if (++o.s === HELD) {
          const [x, y] = T._xy(n.R, n.place.s);
          o.o = put(R.others, { id: `${v.line}/${v.run}`, trip: n.move.trip?.line, kind: n.move.kind, xy: [Math.round(x), Math.round(y)], clock: hms(G.clock), near: at().next, s: 0 });
        }
        if (o.o) { o.o.s = o.s; o.o.why = n.why; o.o.by = n.by?.line ? `${n.by.line}/${n.by.run}` : n.by ? 'ours' : null; o.o.late = Math.round(n.late || 0); }
      }
      // the circles of trams each waiting for the next: every tram's last look, and whom it waits for
      const us = T.meYield?.to ?? T.aheadOf, by = (v) => (v === 'us' ? (stand && G.tramAheadGap() < 30 ? us : null) : T.near.get(v)?.by ?? null);
      for (const v of ['us', ...T.near.keys()]) {
        const n = v === 'us' ? null : T.near.get(v), [x, y] = n ? T._xy(n.R, n.place.s) : A.ride.at(A.ride.s), w = by(v);
        const h = past.get(v) || past.set(v, []).get(v);
        h.push([hms(G.clock), r1(x), r1(y), r1(n ? n.v : tr.v), n ? n.why : p?.stopWhy ?? null, name(w), n ? (n.yieldAt == null ? null : r1(n.yieldAt - n.place.s)) : T.meYield ? r1(T.meYield.at - A.ride.s) : null, Math.round(n ? n.late || 0 : 0)]);
        if (h.length > PAST) h.shift();
      }
      for (const v of past.keys()) if (v !== 'us' && !T.near.has(v)) past.delete(v);
      const met = new Set();
      for (const v of past.keys()) {
        const chain = [];
        for (let u = v; u && !chain.includes(u) && (u === 'us' || T.near.has(u)) && (u === 'us' ? tr.v : T.near.get(u).v) < 0.1; u = by(u)) chain.push(u);
        const back = chain.length > 1 && by(chain[chain.length - 1]) === v; // (v is in the circle itself)
        if (!back) continue;
        const key = chain.map(name).sort().join(' ');
        if (met.has(key)) continue;
        met.add(key);
        const c = circles.get(key) || circles.set(key, { s: 0, o: null }).get(key);
        if (++c.s === JAM) c.o = put(R.jams, { ...at(), circle: chain.map(name), s: 0, past: Object.fromEntries(chain.map((u) => [name(u), past.get(u).map((q) => q.slice())])) });
        if (c.o) c.o.s = c.s;
      }
      for (const key of circles.keys()) if (!met.has(key)) circles.delete(key);
      // (the trips as they are done: the log of their stops)
      for (; logged < G.log.length; logged++) {
        const x = G.log[logged], row = rows[x.trip];
        if (!row) continue;
        if (x.missed) (row.missed ??= []).push(x.name);
        else if (x.dev !== undefined) { row.depLate ??= Math.round(x.dev); row.worst = Math.max(row.worst ?? -Infinity, Math.round(x.dev)); row.early = Math.min(row.early ?? Infinity, Math.round(x.dev)); }
        else if (x.arr !== undefined) { row.arrLate = Math.round(x.arr - rec.trips[x.trip].arr); row.driven = true; }
      }
      progress?.(`${run} trip ${base + now() + 1}/${V.ids.length} ${hms(G.clock)}`);
    };
    const pen0 = new Map();
    let cur = 0;
    const s0 = A.ride.s;
    drive: for (;;) {
      for (let i = 0; i < chunk; i += N) {
        A.step(h, N);
        steps += N;
        if (G.clock - lastHalf >= 0.5) {
          lastHalf = G.clock;
          const g = G.tramAheadGap(), tr = A.tram, sg = G.signals.find((x) => x.s > tr.s - 3);
          trace.push([r1(G.clock % 60), r1(tr.v * 3.6), r1(tr.a), tr.notch, g === null ? null : r1(g), A.pilot?.stopWhy ?? null, Math.round(G.profile.grade(tr.s - 7) * 1000), Math.round(G.currentLimit), Math.round(tr.mass / 100) / 10, sg && sg.s - tr.s < 200 ? `${sg.state} ${r1(sg.s - tr.s)}` : null]);
          if (trace.length > TRACE) trace.shift();
        }
        if ((G.collisions || 0) > jhits.n) {
          jhits.n = G.collisions;
          const u = T.aheadOf, n = u && T.near.get(u);
          put(R.collisions, { ...at(), with: n ? { id: `${u.line}/${u.run}`, kind: n.move.kind, why: n.why, v: r1(n.v) } : null, trace: trace.slice() });
        }
        for (; red < T.redRuns.length; red++) put(R.redRuns, { ...T.redRuns[red], k: base + now() });
        for (; passed < G.signalsPassed.length; passed++) put(R.passed, { ...at(), key: G.signalsPassed[passed].key, trace: trace.slice() });
        const n = now();
        if (n !== cur || G.ended) {
          const pen = {};
          for (const [key, v] of Object.entries(G.penalties)) { const was = pen0.get(key) || 0; if (v - was >= 0.5) pen[key] = Math.round(v - was); pen0.set(key, v); }
          if (Object.keys(pen).length) rows[cur].penalties = pen;
          cur = n;
        }
        if (G.clock - lastSecond >= 1) { lastSecond = G.clock; second(); }
        if (G.derailed) { R.derailed++; stop = 'derailed'; }
        else if (G.ended) stop = `ended: ${G.ended.why} at ${G.ended.stop}`;
        else if (!G.onRun) { R.off++; stop = `off its route: ${A.ride.left?.why}`; }
        if (stop) break drive;
        // (the next trip may begin a few cm before the last one's last stop: the last one's arrival first, 5/19:6)
        if (base + now() >= to && (rows[to - 1 - base]?.driven || rel() > rec.trips[to - 1 - base].s1 + 30)) { stop = 'asked'; break drive; }
      }
      await new Promise((r) => setTimeout(r, 0));
    }
    second();
    G.msg = msg;
    if (collision) G.collision = collision;
    R.steps += steps;
    R.km = r1(R.km + (A.ride.s - s0) / 1000);
    const last = now();
    Object.assign(first, { stop, until: at(), why: G.run?.why ?? null });
    rows.forEach((x, i) => { if (i > last || (x.driven === null && i < last)) x.driven ??= false; });
    k = stop === 'asked' ? to : Math.max(base + 1, base + (/^ended: end/.test(stop) ? rec.trips.length : last + 1));
    for (const x of rows) if (x.k >= k) R.trips.splice(R.trips.indexOf(x), 1); // (begun again from there)
  }
  R.wallS = Math.round((performance.now() - wall) / 1000);
  R.done = R.trips.filter((x) => x.driven).length;
  return R;
}
