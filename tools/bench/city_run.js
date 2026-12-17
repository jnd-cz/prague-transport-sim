// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): a run of the timetable on the city's page driven by the autopilot through its first
// trip, counted as the line game's drive counts its checks (#1308), so that tools/headless.py judges and compares both
// alike. In a page opened on the run (`?line=city&trip=…&day=…&seed=N&radio=0`, with `window.headless = true` set before
// it loads, so the ride begins with its frames stepping nothing, src/cityDrive.js):
//   const { run } = await import('/tools/bench/city_run.js'); await run({ seed: 1, checks: ['u3', 'redruns', 'stops'] })
// One drive serves the checks asked, as the line game's (tools/bench/u3.js `also`), each read by its watcher:
// - stops: the line game's own watcher (tools/bench/stops.js stopsWatch) on the ride's game (src/rideGame.js has the
//   line game's fields it reads);
// - u3: what of the line game's u3 the city's page has: our collisions with the timetable's trams (`hits`, each with its
//   place), our heads passed at stop (`signalPenalty`, the game's points), the facing switches ours passed (`switches`;
//   the timetable's trams take their ways, not switches: `theirs` stays 0), stuck; and the city's own problems,
//   `overlaps` (seconds two trams near stood or drove one inside another on one track, ours among them) and
//   `conflictsOpen` (seconds two conflicting groups of one controller were open together). No cars or walkers on the
//   city's page yet (cars #1190, walkers #1192): u3's car counts are absent;
// - redruns: the timetable's trams passing a head at stop (`redRuns`, src/cityTrams.js redRuns; the line game's oncoming
//   and ahead trams both), ours (`ourSignalPenalty`), stuck.
// - load10, load90 (opts.load): the stops' watcher with the passengers held at that share of the capacity, as the line
//   game's (tools/bench/stops.js loadWatch).
// open(route, seed) begins the run tools/headless.py drives for a line game's route (`city17`: line 17's), as
// tools/bench/city_signals.py picks it: of the pinned feed's first day, the trip of that line from the line game's
// first stop to its last leaving nearest 08:00 (a line with no such trip: of the trips from its first stop, the
// longest), over the graph; `window.runSeed` the seed, as the menu's performance test sets it (src/perfTest.js).
// Places are along the run's route from its start (`s`, `rel` in the page): `&at=` with the run's address and seed replays
// a run to one of them (replayTo, below; src/cityDrive.js).
import { stuckWatch } from './stuck.js';
import { stopsWatch } from './stops.js';
import { Autopilot } from '../../src/autopilot.js';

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
  if (checks.includes('u3')) {
    let hits = G.collisions || 0;
    out.u3 = { before: () => null, after: () => {
      if ((G.collisions || 0) > hits) { hits = G.collisions; R.hits.push({ s: Math.round(relOf(A)), kmh: Math.round(A.tram.v * 3.6), with: T?.aheadOf ? `${T.aheadOf.line}/${T.aheadOf.run}` : null }); }
    }, result: () => null };
  }
  return out;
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

// The run on the page driven through its first trip by the autopilot; per check asked its result, as the line game's.
// `secs`: of the game's time at most (a run not done then says so, `done` false)
export async function run({ seed = null, checks = ['u3', 'redruns', 'stops'], load = null, h = 1 / 30, chunk = 600, limit = 1e6, secs = Infinity } = {}) {
  const A = window.ride, G = A?.game, L = A?.ride.line;
  if (!L || !G.onRun) throw new Error('no run on this page: open it as ?line=city&trip=…&day=…');
  window.headless = true;
  A.paused = true;
  A.pilot = new Autopilot();
  G.pilot = A.pilot; // (for the watchers: what it stops for, tools/bench/stops.js)
  const tr0 = L.rec.trips[0], goal = L.s0 + tr0.s1 - 1, t0 = G.clock, wall = performance.now();
  const R = { hits: [], overlaps: 0, overlapAt: [], conflictsOpen: 0 };
  const W = watchers(A, checks, R, load), ws = Object.values(W);
  let mem = [];
  const stuck = await drive(A, { h, chunk, limit,
    until: () => A.ride.s >= goal || !G.onRun || G.finished || G.clock - t0 >= secs,
    each: (when) => {
      if (when === 'before') mem = ws.map((w) => w.before());
      else if (when === 'after') ws.forEach((w, i) => w.after(mem[i]));
      else secondly(A, R);
    } });
  const done = A.ride.s >= goal || G.finished, T = A.trams;
  const at = { trip: tr0.id, line: tr0.line, from: tr0.from, to: tr0.to, s: Math.round(relOf(A)), km: +((A.ride.s - L.s0) / 1000).toFixed(2),
    minutes: +((G.clock - t0) / 60).toFixed(1), done, wallS: Math.round((performance.now() - wall) / 1000), seed };
  const out = {};
  if (W.stops) out.stops = { ...W.stops.result(seed, stuck), ...at };
  if (W.u3) {
    const place = A.ride.place;
    out.u3 = { ...at, stuck, hits: R.hits.length, collisions: R.hits, signalPenalty: G.penalties.signal || 0, collisionPenalty: Math.round(G.penalties.collision || 0),
      signalEvents: G.signalsPassed.slice(0, 20), overlaps: R.overlaps, overlapAt: R.overlapAt, conflictsOpen: R.conflictsOpen,
      switches: place?.log ? { ours: { ...place.log }, theirs: { passed: 0, onRoute: 0, wrong: 0, waits: 0 } } : null, cars: null };
  }
  if (checks.includes('redruns')) {
    out.redruns = { ...at, stuck, redRuns: T ? T.redRuns.length : 0, avoidable: null, warnPasses: null, holds: null, aheadRedRuns: 0,
      ourSignalPenalty: G.penalties.signal || 0, red: T ? T.redRuns.slice(0, 20) : [] };
  }
  return out;
}

// The day's trips over the graph, read once a page: { date, trips: [[id, line, first, dep, last, arr, head, shape], ...] }
const json = async (u) => { const r = await fetch(u); if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); };
function dayTrips() {
  window._cityDay ??= (async () => {
    const { readRuns } = await import('../../src/runCards.js');
    const [routes, depots, truth] = await Promise.all(['/data/city.routes.json', '/data/city.depots.json', '/data/truth.json'].map(json));
    const zip = await (await fetch('/data/tram.gtfs.zip')).arrayBuffer();
    const day = await readRuns(zip, { ...truth.vehicleRuns, track: depots.stops }, null, { calls: true, ids: true });
    const covered = new Set(routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape));
    return { date: day.date, trips: day.trips.filter((t) => covered.has(t[7])) };
  })().catch((e) => { window._cityDay = null; throw e; });
  return window._cityDay;
}

// The trip over a line game's route (`route`: its number), as tools/bench/city_signals.py pick: [trip, whole]
export function pick(trips, line, first, last, at = 8 * 3600) {
  const mine = trips.filter((t) => String(t[1]) === line && t[2] === first), near = (a, b) => (Math.abs(a[3] - at) <= Math.abs(b[3] - at) ? a : b);
  const full = mine.filter((t) => t[4] === last);
  if (full.length) return [full.reduce(near), true];
  if (!mine.length) return [null, false];
  const longest = Math.max(...mine.map((t) => t[5] - t[3]));
  return [mine.filter((t) => t[5] - t[3] >= longest - 60).reduce(near), false];
}

// The run over a line game's route begun on the page with the seed, paused for run(): { trip, line, whole, dep, date }
export async function open(route, seed, { at = 8 * 3600 } = {}) {
  const [day, L] = await Promise.all([dayTrips(), json(`/data/line${route}.json`)]);
  const [trip, whole] = pick(day.trips, String(L.line), L.stops[0].name, L.stops[L.stops.length - 1].name, at);
  if (!trip) throw new Error(`no trip of line ${L.line} from ${L.stops[0].name} the graph covers`);
  window.headless = true;
  window.runSeed = seed >>> 0;
  const R = await window.cityPage.begin(`?trip=${encodeURIComponent(trip[0])}&day=${day.date}`);
  if (!R) throw new Error(`the run of trip ${trip[0]} not begun`);
  window.ride.paused = true; // (before the page's next frame: run() steps it)
  return { trip: trip[0], line: String(L.line), whole, dep: trip[3], date: day.date };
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
  const drew = window.headlessDraw, goal = L.s0 + L.rec.trips[0].s1 - 1;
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
      until: () => (watch ? A.ride.s >= goal : there()) || !G.onRun || G.finished || (watch && window.watchedRun?.stop?.()),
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
