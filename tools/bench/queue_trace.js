// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): what the tram waits for on its way to one stop of a city run (#556: line 23 before
// Újezd). The run is the check's own (tools/bench/city_run.js run, the same watchers and steps), so a seed's cars are the
// ones the `stops` check drove among; this watcher only reads. tools/bench/queue_trace.py runs it and sums it up.
//   const { trace } = await import('/tools/bench/queue_trace.js'); await trace({ route: '23', seed: 1, before: 'Újezd', secs: 1350 })
// A second is noted where the `stops` check counts it as held: moved off the stop before, under 1.5 m/s, the autopilot
// stopping for something other than the stop itself (tools/bench/stops.js, `held`). For each: the tram, the first car or
// tram on our track ahead, the chain of what each one waits for (src/waits.js) with its place, lane, connector and
// light, and where each car of it was first seen.
import { open, run } from './city_run.js';
import { chainHead } from '../../src/waits.js';

const r1 = (x) => (Number.isFinite(x) ? +x.toFixed(1) : null);
const SLOW = 1.5, AHEAD = 120, LONG = 20; // m/s and m as the stops' watcher and the autopilot have them; agents of a chain

const lane = (l) => (l ? { id: l.id, edge: l.k, dir: l.dir, n: l.sel, w: r1(Array.isArray(l.w) ? l.w[0] : l.w), len: r1(l.path.length), twin: l.twin?.id ?? null } : null);
const name = (o, ours) => (!o ? null : o === ours ? 'our tram' : o.kind === 'road' ? `car${o.id}` : o.walk !== undefined ? 'walker' : `tram ${o.run ?? o.id}`);

// One agent of a chain. born: { id: where and when each car was first seen }
export function agent(a, T, ours, born) {
  const out = { who: name(a, ours), for: name(a.waitFor, ours) };
  if (a === ours) return { ...out, why: a.why ?? null, v: r1(a.v), s: r1(a.s) };
  if (a.kind !== 'road') return { ...out, why: a.walk !== undefined ? a.why ?? null : a.stop?.why ?? null, v: r1(a.v), s: r1(a.s) };
  const p = a.path?.at(a.s), L = a.lane?.light;
  return { ...out, why: a.why ?? null, v: r1(a.vNow ?? 0), at: p ? [r1(p.x), r1(p.y)] : null, lane: lane(a.lane), toEnd: r1(a.toEnd),
    conn: a.conn ? `${a.conn.from?.id}>${a.conn.to?.id}` : null, next: lane(a.next), next2: a.next2?.id ?? null, jBlock: a.jBlock ?? null,
    light: L ? T.lightAspect(L) : null, exitFull: a.jBlock === 'exit full', yielding: !!a.yielding, keepClear: !!a.keepClear,
    seen: a.seen?.car ? name(a.seen.car, ours) : null, born: born?.get(a.id) ?? null };
}

// The chain of waits from one agent, itself first; its head as src/waits.js finds it
export function chain(a, T, ours, born) {
  const out = [], been = new Set();
  for (let x = a; x && !been.has(x) && out.length < LONG; x = x.waitFor) { been.add(x); out.push(agent(x, T, ours, born)); }
  const h = chainHead(a, ours);
  return { chain: out, head: { who: name(h.head, ours), kind: h.kind, why: h.why, length: h.length, circle: h.circle } };
}

// The run's watcher (city_run.js run `watcher`): A the ride, before: the stop's name
export function queueWatch(A, before) {
  const G = A.game, X = A.traffic;
  if (!X) throw new Error('no traffic on this ride: nothing to trace');
  const T = X.traffic, born = new Map(), held = {}, seconds = [];
  let to = null, moved = false, clock = null, last = -Infinity;
  return {
    before: () => null,
    after() {
      const dt = clock === null ? 0 : G.clock - clock;
      clock = G.clock;
      for (const c of T.cars) {
        if (c.active && c.kind === 'road' && c.id !== undefined && !born.has(c.id)) {
          const p = c.path?.at(c.s);
          born.set(c.id, { t: r1(G.clock), at: p ? [r1(p.x), r1(p.y)] : null, edge: c.lane?.k ?? null, lane: c.lane?.id ?? null });
        }
      }
      const st = G.stops[G.nextStop], next = st && st.served ? G.stops[G.nextStop + 1] : st;
      if (next !== to) { to = next; moved = false; }
      if (!to || to.name !== before) return;
      const tr = G.tram, p = G.pilot;
      if (tr.v > 0.3) moved = true;
      if (!moved || tr.v >= SLOW || !(dt > 0 && dt < 1)) return;
      const why = p?.stopWhy ?? 'none';
      if (why === 'stop' && p?.stopAtS != null && Math.abs(p.stopAtS - to.target) < 1 && to.target - tr.s < 30) return;
      held[why] = (held[why] || 0) + dt;
      if (G.clock - last < 1) return;
      last = G.clock;
      // (the nearest on or across our track ahead, as the traffic's own note of our wait takes it, further on)
      const ahead = [...(G.carsOnTrack || []), ...(G.carsCrossing || [])].filter((c) => c.s > tr.s - 1 && c.s - tr.s < AHEAD).sort((a, b) => a.s - b.s);
      const wait = X.game.tramWait?.(), first = wait && (!ahead.length || wait.d < ahead[0].s - tr.s) ? { a: wait.a, d: wait.d } : ahead.length ? { a: ahead[0].car, d: ahead[0].s - tr.s } : null;
      const at = A.ride.at(A.ride.s);
      seconds.push({ t: r1(G.clock), s: r1(tr.s), at: [r1(at[0]), r1(at[1])], v: r1(tr.v), why, toStop: r1(to.target - tr.s), stopAt: p?.stopAtS == null ? null : r1(p.stopAtS - tr.s),
        first: first ? { who: name(first.a, tr), d: r1(first.d) } : null, onTrack: [...new Set(ahead.map((c) => c.car))].filter((c) => (c.vNow ?? 0) < 0.3).length,
        ...(first ? chain(first.a, T, tr, born) : { chain: [], head: null }) });
    },
    result: () => ({ before, held: Object.fromEntries(Object.entries(held).map(([k, v]) => [k, r1(v)])), seconds, cars: Object.fromEntries(born) }),
  };
}

export async function trace({ route = '23', seed = 1, before = 'Újezd', secs = 1350 } = {}) {
  const o = await open(route, seed);
  let w = null;
  const r = await run({ seed, secs, checks: ['u3', 'redruns', 'stops', 'traffic'], watcher: (A) => (w = queueWatch(A, before)) });
  const { cars, ...out } = w.result();
  // (the check's own count of the same seconds beside ours: another drive if they differ)
  const own = (r.stops.stretches || []).filter((q) => q.to === before).map((q) => q.held);
  // (how the traffic began: where the first cars of the run were seen, for the first difference from another build)
  return { ...out, seed, trip: o.trip, line: o.line, date: o.date, minutes: r.stops.minutes, stuck: r.u3.stuck, own, cars };
}
