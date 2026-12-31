// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): a run of the timetable on the city's page driven by the autopilot through its first
// trip, counted as the line game's drive counts its checks (#1308), so that tools/headless.py judges and compares both
// alike. In a page opened on the run (`?line=city&trip=…&day=…&seed=N&temp=autumn&radio=0`, with `window.headless = true` set before
// it loads, so the ride begins with its frames stepping nothing, src/cityDrive.js):
//   const { run } = await import('/tools/bench/city_run.js'); await run({ seed: 1, checks: ['u3', 'redruns', 'stops'] })
// One drive serves the checks asked, as the line game's (tools/bench/u3.js `also`), each read by its watcher:
// - stops: the line game's own watcher (tools/bench/stops.js stopsWatch) on the ride's game (src/rideGame.js has the
//   line game's fields it reads);
// - u3: what of the line game's u3 the city's page has: our collisions with the timetable's trams (`hits`, each with its
//   place), our heads passed at stop (`signalPenalty`, the game's points), the facing switches ours passed (`switches`;
//   the timetable's trams take their ways, not switches: `theirs` stays 0), stuck; and the city's own problems,
//   `overlaps` (seconds two trams near stood or drove one inside another on one track, ours among them) and
//   `conflictsOpen` (seconds two conflicting groups of one controller were open together). A car driven into is one of
//   the `hits` (`with: 'car'`). Where the ride has cars, the line game's car counts too (tools/bench/u3.js carsWatch:
//   cars into junctions on red, amber, green; yielded, close cuts, inside our tram's body, in its way, the traffic's
//   chains and circles), on our track alone (`cars`: true; the city has no opposite route);
// - redruns: the timetable's trams passing a head at stop (`redRuns`, src/cityTrams.js redRuns; the line game's oncoming
//   and ahead trams both), ours (`ourSignalPenalty`), stuck.
// - load10, load90 (opts.load): the stops' watcher with the passengers held at that share of the capacity, as the line
//   game's (tools/bench/stops.js loadWatch).
// - traffic: the line game's own watcher (tools/traffic_lint.js trafficWatch) on the ride's cars and walkers (#1193,
//   src/cityTraffic.js: `window.ride.traffic`), the timetable's trams among the vehicles it looks at. The city has no
//   opposite route: the timetable trams' red runs are counted by redruns.
// - autumn, rain, winter (opts.weather: the ride begun in leaves, rain or snow, open()): the stops' watcher with what
//   the drive found (hits, signalPenalty), as the line game's (tools/bench/stops.js run, `full`). The temperature is
//   fixed at autumn on every drive so the cab's heating is independent of today's temperature in Prague.
// The cars and the walkers are the ride's at Low (`&traffic=low`, as the line game's benches, src/main.js startRun);
// between chunks of steps the tiles' network layers round the traffic's focus are settled (src/networkFeed.js sync,
// as tools/bench/u3.js), so a seed's cars and walkers are alike each run.
// giveway(): the line game's give-way bench (tools/bench/giveway.js) on the ride's lanes against our run's route.
// open(route, seed) begins the run tools/headless.py drives for a line game's drive (`city17`: line 17's): its trip 40
// as the pinned feed has it, through the run's trips to the line file's last stop (two on line 9), over the graph;
// `window.runSeed` the seed, as the menu's performance test sets it (src/perfTest.js). openTrip(trip, seed, { day })
// begins a run named by its trip of the pinned feed instead (`city@TRIP[@DAY]`), its first trip alone. A line game's
// numbers and the city's of one drive are set side by side by tools/headless.py beside_rows.
// Places are along the run's route from its start (`s`, `rel` in the page): `&at=` with the run's address and seed replays
// a run to one of them (replayTo, below; src/cityDrive.js).
import { stuckWatch } from './stuck.js';
import { stopsWatch } from './stops.js';
import { Autopilot } from '../../src/autopilot.js';
import { trafficWatch } from '../traffic_lint.js';
import { RAIL_OF } from '../../src/rail.js';
import { carsWatch } from './u3.js';

export const WEATHERS = { autumn: 'leaves', rain: 'rain', winter: 'snow' }; // (a check's weather, as the menu names it)

// The run's place along its route (m from its start, as the record's `s`)
const relOf = (A) => A.ride.s - A.ride.line.s0;
const clockOf = (t) => [Math.floor(t / 3600), Math.floor(t / 60) % 60, Math.floor(t) % 60].map((v) => String(v).padStart(2, '0')).join(':');

// The watchers of the checks asked, on the ride now: { name: { before, after, result } }
function watchers(A, checks, R, load) {
  const G = A.game, T = A.trams, J = A.junctions, out = {};
  if (checks.includes('stops')) out.stops = stopsWatch(G);
  if (load != null) {
    const hold = () => { A.tram.passengers = Math.round(load * A.tram.capacity); };
    out.load = { before: hold, after: hold, result: () => null };
  }
  if (checks.includes('u3') || checks.some((c) => WEATHERS[c])) {
    let hits = G.collisions || 0;
    // A collision sets v to zero in this step. For a car we have its exact instant, for
    // a timetable tram the speed entering the step (the ride handles that one itself).
    out.u3 = { before: () => A.tram.v, after: (v) => {
      if ((G.collisions || 0) > hits) {
        hits = G.collisions;
        R.hits.push({ s: Math.round(relOf(A)), kmh: Math.round((R.car?.v ?? v) * 3.6), with: R.car ? 'car' : T?.aheadOf ? `${T.aheadOf.line}/${T.aheadOf.run}` : null, ...(R.car ? { what: R.car.what } : {}) });
        R.car = null;
      }
    }, result: () => null };
  }
  if (checks.includes('u3') && A.traffic) out.cars = cityCarsWatch(A);
  if (checks.includes('traffic')) out.traffic = cityTrafficWatch(A);
  return out;
}

// u3's car counts (tools/bench/u3.js carsWatch) on the ride's cars, against our run's route as the traffic reads it
// (the ride's graph route, its s our tram's), the track's height along it; places in m from the run's start. The city
// has no opposite route: inPathBack is null, and inPath counts the cars in our own tram's way (the timetable's trams
// run on routes of their own)
function cityCarsWatch(A) {
  const X = A.traffic, ride = A.ride, s0 = ride.line?.s0 ?? 0;
  const w = carsWatch(X.traffic, { route: X.traffic.route, height: (s) => ride.height(s), tram: A.tram, crossing: () => A.game.carsCrossing, clock: () => A.game.clock },
    (s) => Math.round(s - s0));
  return { before: () => w.before(), after: () => w.after(), result: () => { const r = w.result(); if (!X.traffic.back) r.inPathBack = null; return r; } };
}

// The traffic's watcher (tools/traffic_lint.js) on the city's ride: the line game's fields it reads, from the ride's
// (our front at the ride's s, the run's route as drawn, no signals of an opposite route); the timetable's
// trams near as vehicles of its look, each car of a set as its model stands; the traffic's models posed after each step,
// as the line game's run does
// (src/run.js stepTraffic), where the city's page poses them only in its frames
function cityTrafficWatch(A) {
  const X = A.traffic;
  if (!X) throw new Error('no traffic on this ride (&traffic=off, &cars=0, or no data/city.lanes.json): no traffic check');
  const ride = A.ride, at = (s) => { const q = ride.at(s); return { x: q[0], y: q[1] }; };
  const route = { at, heading(s, d = 3) {
    const a = at(s - d), b = at(s + d), l = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    return { hx: (b.x - a.x) / l, hy: (b.y - a.y) / l };
  }, ground: { profile: { height: (s) => ride.height(s) } } };
  const g = { route, signals: [], climate: A.game.climate, tram: { get s() { return ride.s; }, get cars() { return A.tram.cars || 1; } },
    get nextStop() { return A.game.nextStop; },
    // The traffic keeps the last 20 recoveries on its own game adapter, separate from the ride.
    get trafficCycles() { return X.traffic.game.trafficCycles; } };
  // (each car of a set as its model stands, posed after every step, src/cityDrive.js api.step: at its track's height, as
  // the line game's watcher reads the AI trams' models; a box at the ground's height under a track over a road's tunnel
  // put a car in the tunnel inside it)
  const ids = new WeakMap();
  let n = 0;
  const more = () => {
    const out = [];
    for (const [v, m] of A.trams?.near || []) {
      let id = ids.get(v);
      if (!id) ids.set(v, (id = `tt${++n}`));
      (m.model?.userData.cars || []).forEach((c, k) => {
        const p = c.position, ry = c.rotation.y;
        out.push({ id: `${id}/${k}`, group: id, kind: 'timetable tram', x: p.x, y: -p.z, z: p.y, hx: Math.sin(ry), hy: -Math.cos(ry), l: 7.0, w: 1.25 });
      });
    }
    return out;
  };
  const w = trafficWatch(g, X.traffic, { view: X.view, more, dt: 1 / 30 });
  // (its places at our front's s along the run, as the other checks' and `&at=` read it: the route's s less the run's start)
  const s0 = ride.line?.s0 ?? 0, rel = (s) => (s == null ? s : s - Math.round(s0));
  const result = (...a) => {
    const r = w.result(...a);
    for (const c of Object.values(r.checks)) {
      for (const p of c.places || []) p.s = rel(p.s);
      for (const q of c.at || []) q[2] = rel(q[2]);
    }
    return r;
  };
  return { before: w.before, after(m) { X.view.sync(null); w.after(m); }, result };
}

// One second's look at the trams and the controllers (city_signals.js's): two trams one inside another, conflicting
// groups open together
function secondly(A, R) {
  const T = A.trams, J = A.junctions, tr = A.tram;
  if (T) {
    const all = [...T.near.values()].map((n) => ({ R: n.R, s: n.place.s, l: n.place.length })).concat([{ R: A.ride.route, s: A.ride.s, l: tr.length }]);
    let hit = false;
    for (const a of all) for (const b of all) {
      if (a === b) continue;
      const f = T._sOn(T._along(a.R), b.R, b.s);
      if (f !== null && f > a.s - a.l + 0.3 && f < a.s - 0.3) hit = true;
    }
    if (hit) { R.overlaps++; if (R.overlapAt.length < 20) R.overlapAt.push({ s: Math.round(relOf(A)) }); }
  }
  if (J) for (const c of J.ctl.values()) for (const [a, m] of c.J.conf) for (const b of m.keys()) if (a < b && c.J.open(a) && c.J.open(b)) R.conflictsOpen++;
}

// Drive the ride now with the autopilot from where it stands, `h` s a step, until `until(A)` or the stuck watch; the
// watchers stepped with it. Returns the stuck place (m along the run) or null.
// (the feed loads nothing of its own meanwhile, src/networkFeed.js `auto`: a frame drawn between two chunks, once a
// second where the page draws, as a replay from the address does, would hand the sinks tiles at another step than the
// check's run, and its cars and walkers part from there)
// `pace()`: null, the steps one after another as fast as they go (a check); else the game's seconds a second of the
// wall's (0: none), the steps then spread over the page's frames, each drawn, the chunks and their syncs the same
// (watched, replayTo `watch`: a seed's run as its check drives it, at a pace to look at, #1193). The feed then loads the
// next chunk's tiles ahead (prefetch) without handing them over: a sync waits only where they are late.
async function drive(A, { h, chunk, limit, until, each = () => {}, pace = () => null }) {
  const G = A.game, F = A.traffic?.feed, auto = F?.auto;
  const stuck = stuckWatch(G);
  let steps = 0, lastSecond = -Infinity, stood = null, owed = 0, last = null;
  const one = () => {
    each('before');
    A.step(h);
    steps++;
    each('after');
    if (G.clock - lastSecond >= 1) { lastSecond = G.clock; each('second'); }
  };
  const frame = () => new Promise((r) => requestAnimationFrame(r));
  if (F) F.auto = false;
  try {
    await settled(A);
    for (;;) {
      for (let k = 0; k < chunk;) {
        if (until(A) || steps >= limit) return stood;
        const r = pace();
        if (r === null) { one(); k++; last = null; continue; }
        // (watched: the steps the frame's time owes at the pace, the chunk's end not passed; a second's worth at most)
        const t = await frame();
        owed = last === null ? 0 : Math.min(owed + ((t - last) / 1000) * r / h, r / h);
        last = t;
        while (owed >= 1 && k < chunk && !until(A) && steps < limit) { one(); k++; owed--; }
        if (k < chunk) prefetch(A);
      }
      if (stuck() !== null) { stood = Math.round(relOf(A)); return stood; }
      await settled(A);
      await new Promise((r) => setTimeout(r, 0));
    }
  } finally { if (F) F.auto = auto; }
}

// The tiles' network layers round the traffic's focus loaded (src/networkFeed.js sync), before a chunk of steps: what
// the walkers walk and the lanes stand on is the same at each step of a seed's runs (as tools/bench/u3.js); at once
// where the ride has no traffic
function settled(A) {
  const X = A.traffic;
  if (!X?.feed) return Promise.resolve();
  const [x, y] = X.traffic.focus();
  return X.feed.sync(x, y).catch((e) => console.warn('the network feed', e));
}
// (watched: the tiles of the next sync loaded ahead round the focus now, handed over only by it)
function prefetch(A) {
  const X = A.traffic;
  if (X?.feed?.prefetch) X.feed.prefetch(...X.traffic.focus());
}

// The track can end while the tram is still braking, or short of the last door exchange. RideGame keeps
// each stop's state across route updates. The page consumes tripEnd inside the same step that sets it.
// `trips`: the call ending the run's first that many trips (open: a line game's drive takes two on line 9)
function terminus(G, trips = 1) {
  const ends = G.stops.filter((st) => st.last && !st.skipped), last = ends[Math.min(trips, ends.length) - 1];
  if (!last) throw new Error('no terminal call on this run');
  return last;
}

// The run on the page driven through its first trip by the autopilot; per check asked its result, as the line game's.
// `secs`: of the game's time at most (a run not done then says so, `done` false)
export async function run({ seed = null, checks = ['u3', 'redruns', 'stops'], load = null, h = 1 / 30, chunk = 600, limit = 1e6, secs = Infinity, trips = 1 } = {}) {
  const A = window.ride, G = A?.game, L = A?.ride.line;
  if (!L || !G.onRun) throw new Error('no run on this page: open it as ?line=city&trip=…&day=…');
  window.headless = true;
  A.paused = true;
  A.pilot = new Autopilot();
  G.pilot = A.pilot; // (for the watchers: what it stops for, tools/bench/stops.js)
  const tr0 = L.rec.trips[0], last = terminus(G, trips), t0 = G.clock, wall = performance.now();
  const R = { hits: [], overlaps: 0, overlapAt: [], conflictsOpen: 0, car: null };
  const weather = checks.find((c) => WEATHERS[c]);
  const W = watchers(A, weather ? [...checks, 'stops'] : checks, R, load), ws = Object.values(W);
  // (a car driven into: the ride's collision with what the traffic names, src/rideGame.js collision, for u3's `with`)
  const collision = G.collision;
  if (collision) G.collision = (what) => { R.car = { what, v: A.tram.v }; return collision.call(G, what); };
  let mem = [], stuck;
  try {
    stuck = await drive(A, { h, chunk, limit,
      until: () => last.done || !G.onRun || G.finished || G.clock - t0 >= secs,
      each: (when) => {
        if (when === 'before') mem = ws.map((w) => w.before());
        else if (when === 'after') ws.forEach((w, i) => w.after(mem[i]));
        else secondly(A, R);
      } });
  } finally { if (collision) G.collision = collision; }
  const done = last.done && last.served, T = A.trams;
  const at = { trip: tr0.id, line: tr0.line, from: tr0.from, to: tr0.to, trips: L.rec.trips.slice(0, trips).map((x) => x.id), s: Math.round(relOf(A)), km: +((A.ride.s - L.s0) / 1000).toFixed(2),
    minutes: +((G.clock - t0) / 60).toFixed(1), done, wallS: Math.round((performance.now() - wall) / 1000), seed };
  const out = {};
  if (W.stops) out.stops = { ...W.stops.result(seed, stuck), ...at };
  if (W.traffic) {
    const r = W.traffic.result(seed, stuck, null);
    r.stats.finished = stuck === null && done; // (a run cut short by `secs` did not get through either)
    out.traffic = { ...r, ...at };
  }
  // (the weather's stress test: the stops' result with what the drive found, as tools/bench/stops.js run `full`; the
  // weather it ran in read from the rail)
  if (weather) out[weather] = { ...out.stops, hits: R.hits.length, collisions: R.hits, signalPenalty: G.penalties.signal || 0,
    signalEvents: G.signalsPassed.slice(0, 20), collisionPenalty: Math.round(G.penalties.collision || 0),
    weather: Object.keys(RAIL_OF).find((w) => RAIL_OF[w] === G.rail.now), requestedWeather: WEATHERS[weather] };
  if (W.u3) {
    const place = A.ride.place;
    out.u3 = { ...(W.cars ? W.cars.result() : {}), ...at, stuck, hits: R.hits.length, collisions: R.hits, signalPenalty: G.penalties.signal || 0, collisionPenalty: Math.round(G.penalties.collision || 0),
      signalEvents: G.signalsPassed.slice(0, 20), overlaps: R.overlaps, overlapAt: R.overlapAt, conflictsOpen: R.conflictsOpen,
      switches: place?.log ? { ours: { ...place.log }, theirs: { passed: 0, onRoute: 0, wrong: 0, waits: 0 } } : null, cars: !!W.cars };
  }
  if (checks.includes('redruns')) {
    out.redruns = { ...at, stuck, redRuns: T ? T.redRuns.length : 0, avoidable: null, warnPasses: null, holds: null, aheadRedRuns: 0,
      ourSignalPenalty: G.penalties.signal || 0, red: T ? T.redRuns.slice(0, 20) : [] };
  }
  return out;
}

// A day's trips over the graph, read once a page and day: { date, trips: [[id, line, first, dep, last, arr, head, shape],
// ...] }. `date` (YYYY-MM-DD) null: the pinned feed's first day, the line game's service date (tools/build_line.py
// SERVICE_DATE). A day: of the timetable the page reads it from, the pinned feed's unless the page is given a host's
// archive (tools/headless.py --timetables, #1471; tools/bench/city_day.js); a day neither has is refused. An archive's
// trips are not held against data/city.routes.json here: PID numbers the shapes anew in each feed, and the page finds or
// makes their routes itself (src/dayRoutes.js); one it cannot drive begin() refuses.
const json = async (u) => { const r = await fetch(u); if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); };
function dayTrips(date = null) {
  const days = (window._cityDays ??= new Map()), k = date || '';
  if (!days.has(k)) {
    days.set(k, (async () => {
      const got = date ? await (await import('./city_day.js')).readDay(date) : null;
      if (got?.archive) return { date, trips: got.day.trips };
      const { readRuns } = await import('../../src/runCards.js');
      const [routes, depots, truth] = await Promise.all(['/data/city.routes.json', '/data/city.depots.json', '/data/truth.json'].map(json));
      const day = got?.day ?? await readRuns(await (await fetch('/data/tram.gtfs.zip')).arrayBuffer(), { ...truth.vehicleRuns, track: depots.stops }, null, { calls: true, ids: true });
      const covered = new Set(routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape));
      return { date: day.date, trips: day.trips.filter((t) => covered.has(t[7])) };
    })().catch((e) => { days.delete(k); throw e; }));
  }
  return days.get(k);
}

// The run of a line game's own drive (`route`: its number; tools/headless.py `cityN`, the nightly's five) begun on the
// page with the seed, paused for run(): the line game's trip 40 (tools/bench/u3.js; 0 where the line has fewer, line
// 23) as the pinned feed has it (lineGameTrip), driven through the run's trips to the line file's last stop: one on
// four of the five lines, two on line 9, whose line file is a round trip out as 9_30679_261012 and back as line 10's
// 10_16921_261012, the run's next trip (the user's word, 2026-12-21: the matrix on the line games' own trips; before,
// the trip from the first stop to the last leaving nearest 08:00, another trip at another hour). Returns { trip, line,
// whole (the trips end at the line file's last stop), trips (how many run() drives), dep, date }.
// `weather`: the menu's (dry, rain, leaves, snow); `traffic`: its level (low, medium, high, off), both in the run's
// address over the menu's
// A route with no line file (NO_LINE_FILE: 8, 10 and 31 of `--lines city`) is driven by its busiestTrip, `whole` null.
export async function open(route, seed, { weather = 'dry', traffic = 'low' } = {}) {
  if (NO_LINE_FILE.has(String(route))) return openTrip(await busiestTrip(route), seed, { weather, traffic });
  const [day, L] = await Promise.all([dayTrips(), json(`/data/line${route}.json`)]);
  const trip = await lineGameTrip(route);
  if (!trip) throw new Error(`no trip of the pinned feed's ${day.date} is line ${L.line}'s drive in the line game (its trip 40, or 0), the graph covering it`);
  await begin(trip, day.date, seed, weather, traffic);
  // (the line file's last stop at the end of the run's first trip, or of its second: a round trip; not found there, the
  // first trip alone and `whole` false, not a vehicle's day)
  const last = L.stops[L.stops.length - 1].name, ends = window.ride.game.stops.filter((st) => st.last && !st.skipped);
  const k = ends.slice(0, 2).findIndex((st) => st.name === last);
  return { trip, line: String(L.line), whole: k >= 0, trips: k >= 0 ? k + 1 : 1, dep: day.trips.find((t) => t[0] === trip)[3], date: day.date,
    weather, traffic, cars: !!window.ride.traffic };
}

// The routes the city's checks drive without a line's file (#1436; tools/headless.py CITY_ROUTES), each with the way it is
// driven (data/city.routes.json `direction`): 31 from Spojovací over Krejcárek, as the retired line 37 drove there.
export const NO_LINE_FILE = new Map([['8', 0], ['10', 0], ['31', 1]]);
const NOON = 43200;

// The trip of line `route` to drive where no line file says which: on the feed's first day, of the shape with the most trips
// that way (the first by name of two alike), the one leaving nearest noon. A new timetable keeps the rule, not the trip.
export async function busiestTrip(route, way = NO_LINE_FILE.get(String(route)) ?? 0) {
  const [day, routes] = await Promise.all([dayTrips(), json('/data/city.routes.json')]);
  const that = new Set(routes.routes.filter((r) => r.route === String(route) && r.direction === way).map((r) => r.shape));
  const by = new Map();
  for (const t of day.trips) if (that.has(t[7])) by.set(t[7], [...(by.get(t[7]) ?? []), t]);
  const mine = [...by].sort((a, b) => b[1].length - a[1].length || (a[0] < b[0] ? -1 : 1))[0]?.[1];
  if (!mine) throw new Error(`no trip of line ${route} that way on ${day.date} the graph covers`);
  return mine.reduce((a, b) => (Math.abs(b[3] - NOON) < Math.abs(a[3] - NOON) ? b : a))[0];
}

// A run named by its trip (#1308: tools/headless.py `city@TRIP[@DAY]`): the timetable's trip `trip` (its trip_id) on
// `day` (YYYY-MM-DD, dayTrips; null: the pinned feed's first day, as open() takes it) begun on the page with the seed, paused for run();
// as open() returns, `whole` null (no line game's route to be whole of). Line 17's trip 40 in the line game
// (tools/bench/u3.js) is `17_39061_261007`: its numbers and this run's are of one trip, at one hour, among the same trams.
export async function openTrip(trip, seed, { day = null, weather = 'dry', traffic = 'low' } = {}) {
  const d = await dayTrips(day), t = d.trips.find((x) => x[0] === trip);
  if (!t) throw new Error(`no trip ${trip} on ${d.date} the graph covers (the pinned feed's trips of that day, their shapes covered in data/city.routes.json; with --timetables the host's)`);
  await begin(trip, d.date, seed, weather, traffic);
  return { trip, line: String(t[1]), whole: null, dep: t[3], date: d.date, weather, traffic, cars: !!window.ride.traffic };
}

// The pinned feed's trip the line game drives as its trip `index` of line `route` (tools/bench/u3.js asks for 40,
// src/main.js startRun takes 0 past the timetable's end): on the feed's first day, the line's service date, the trip of
// that line from the line file's first stop leaving at that trip's first time, the one to its last stop where there
// are two; null where the graph covers none. Line 17's 40: `17_39061_261007`. Line 9's file is a round trip (Sídliště
// Řepy and back, 60 calls): its trip is the way out, `9_30679_261012` to Nákladové nádraží Žižkov, 30 calls; the run's
// next trip, line 10's `10_16921_261012`, is its way back (open drives both).
export async function lineGameTrip(route, index = 40) {
  const [day, L] = await Promise.all([dayTrips(), json(`/data/line${route}.json`)]);
  const times = L.timetable[index >= 0 && index < L.timetable.length ? index : 0], first = L.stops[0].name, last = L.stops[L.stops.length - 1].name;
  const from = day.trips.filter((t) => String(t[1]) === String(L.line) && t[2] === first && t[3] === times[0]);
  return (from.find((t) => t[4] === last) ?? from[0])?.[0] ?? null;
}

// The run of `trip` on `date` begun as the menu's performance test begins one (src/perfTest.js: the seed in
// window.runSeed), the page's frames stepping nothing (window.headless), the ride paused before its next frame: run()
// steps it. Refused where the page begins another ride (a trip it could not drive is a free ride, src/cityDrive.js)
async function begin(trip, date, seed, weather, traffic) {
  window.headless = true;
  window.runSeed = seed >>> 0;
  const R = await window.cityPage.begin(`?trip=${encodeURIComponent(trip)}&day=${date}&temp=autumn&weather=${weather}&traffic=${traffic}`);
  if (!R) throw new Error(`the run of trip ${trip} not begun`);
  window.ride.paused = true; // (before the page's next frame: run() steps it)
  const on = window.ride.ride.line?.rec?.trips?.[0]?.id;
  if (!window.ride.game.onRun || on !== trip) throw new Error(`the page began ${on ? `trip ${on}` : 'a free ride'}, not the run of trip ${trip}`);
}

// The line game's give-way bench (tools/bench/giveway.js, #602) on the ride's lanes against our run's route as it stands
// at the run's start (seedless: what the lanes and the track are, not a drive). A way's level is the city's files', along
// the whole route (the user, 2026-12-15, #1355): its road edge's (data/city.roads.json `level`: 1 a bridge, -1 a tunnel,
// 0 the ground's; a connector's, of either lane it joins) against our track's where the way comes to it (its edge's
// bridges and tunnels, data/city.structures.json, LEVEL_END m past their ends still on them), as tools/city_lanes.py
// reads them for the lanes it lays on the rails. Not by the heights: past the tiles held round the run's start the page
// has only the far ground's coarse grid.
const LEVEL_END = 2.0; // (tools/city_lanes.py's)
export async function giveway() {
  const A = window.ride;
  if (!A?.traffic) throw new Error('no traffic on this ride: no lanes to read');
  const [{ run: give }, roads, S] = await Promise.all([import('./giveway.js'), json('/data/city.roads.json'), json('/data/city.structures.json')]);
  const roadLevel = roads.edges.level, route = A.ride.route;
  const trackLevel = (s) => {
    const p = route.placeAt(s);
    if (!p) return 0;
    for (const [runs, lev] of [[S.bridges[p.edge], 1], [S.tunnels[p.edge], -1]]) {
      for (const [a, b] of runs || []) if (p.off >= a - LEVEL_END && p.off <= b + LEVEL_END) return lev;
    }
    return 0;
  };
  const levelOf = (lane) => (roadLevel ? roadLevel[lane.k] ?? 0 : 0);
  const level = (piece, s) => {
    const t = trackLevel(s);
    if (piece.lane) return levelOf(piece.lane) !== t;
    if (piece.cn) return levelOf(piece.cn.from) !== t && levelOf(piece.cn.to) !== t;
    return false;
  };
  const r = give(A.traffic.traffic, { tram: { cars: A.tram.cars || 1 }, line: 'city' }, { level });
  return { ...r, routeKm: +(A.traffic.traffic.route.length / 1000).toFixed(2) };
}

// `&at=S` with a run's address and its seed (src/cityDrive.js): the run driven as run() drives it, to S m along its route,
// then handed over paused with the inspector on, as the line game's ?seed=&at= (src/main.js replayTo).
// `watch` (`&watch=P`, the user, 2026-12-15, #1193): not handed over at S; the check's drive goes on from there to the
// trip's end, drawn, P times the game's own pace (`&watch` alone: 1; without `&at`: from the run's start). One drive to
// S and past it: the steps, the chunks and their syncs are the check's, so what is seen is what the check saw. The
// player's pause (P, the menu) holds it; the end, or the stuck watch, hands the ride over paused as at S.
export async function replayTo(at, { h = 1 / 30, chunk = 600, watch = 0 } = {}) {
  const A = window.ride, G = A?.game, L = A?.ride.line;
  if (!L || !G.onRun) { console.warn('replay: no run on this page'); return; }
  A.paused = true;
  A.pilot = new Autopilot();
  G.pilot = A.pilot;
  const t0 = performance.now(), [hh, mm, ss] = String(at).split(':').map(Number);
  // (S m along the route, or HH:MM[:SS] of the game's clock)
  const clock = mm === undefined ? null : hh * 3600 + mm * 60 + (ss || 0), m = clock === null ? +at : null;
  const there = () => (clock === null ? relOf(A) >= m : G.clock >= clock);
  // (the frames draw nothing meanwhile, as in the check's run, tools/headless.py: a frame drawn loads the scenery's tiles
  // round the camera, whose heights the cars read where they are held, src/cityTraffic.js cityGround, and the replay would
  // part from the run it replays; city17 seed 1 between 3 and 7 km. Its progress in the page's title)
  const drew = window.headlessDraw, last = watch && terminus(G);
  let seen = false;
  const watching = () => {
    if (!watch || !(seen ||= there())) return false;
    if (window.headless) { window.headless = false; window.headlessDraw = drew; G.msg(`Watching the check's drive, seed ${new URLSearchParams(location.search).get('seed')}, from s ${Math.round(relOf(A))}`, 'info', 6); }
    return true;
  };
  window.headless = true;
  window.headlessDraw = false;
  window.watchedRun = watch ? { get watching() { return seen; }, stop: null } : null; // (stop: a test's end, tools/test_city_watch.py)
  try {
    await drive(A, { h, chunk, limit: 1e6,
      until: () => (watch ? last.done : there()) || !G.onRun || G.finished || (watch && window.watchedRun?.stop?.()),
      pace: () => (watching() ? (G.paused ? 0 : watch) : null),
      each: (when) => {
        if (when === 'second') document.title = `${seen ? 'Watching' : 'Replay'}: s ${Math.round(relOf(A))}, ${clockOf(G.clock)}${seen ? '' : ` (to ${at})`}`;
      } });
  } finally { window.headlessDraw = drew; }
  window.headless = false;
  document.title = `Replay: s ${Math.round(relOf(A))}, ${clockOf(G.clock)}`;
  A.paused = false;
  window.inspect?.toggle(true); // (it sets the game running: paused after it, as src/main.js replayTo)
  if (window.inspect) window.inspect.paused = true;
  G.paused = true;
  G.msg(`Replay, seed ${new URLSearchParams(location.search).get('seed')}: s ${Math.round(relOf(A))}, ${clockOf(G.clock)} after ${((performance.now() - t0) / 1000).toFixed(0)} s`, 'info', 10);
}
