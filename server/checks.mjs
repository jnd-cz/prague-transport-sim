// SPDX-License-Identifier: AGPL-3.0-or-later
// node server/checks.mjs <timetable.ttp> [--bench seconds players]. Use the two October weekdays in the decision.
import assert from 'node:assert/strict';
import { serialize, deserialize } from 'node:v8';
import { readService, persistentHost } from './city.mjs';
import { createWorld, restoreWorld, HZ } from '../src/cityWorld.js';
import { CityHost } from '../src/cityHost.js';
import { origin } from '../src/cityService.js';
import { itinerary, pickup, drop } from '../src/cityPassengers.js';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const service = await readService(process.argv[2]);
const advance = (w, n) => { for (let i = 0; i < n; i++) w.step(); };

if (process.argv[3] === '--bench') {
  const seconds = Number(process.argv[4] || 60), n = Number(process.argv[5] || 32);
  const world = createWorld({ service }), host = new CityHost(world);
  const trams = world.trams.filter((v) => v.doors && v.i + 1 < v.trip.n);
  if (process.argv.includes('--cluster')) trams.sort((a, b) => distance(a) - distance(b));
  function distance(v) {
    const { lon, lat } = world.view(v);
    return Math.hypot(lon - 1442000, lat - 5008000);
  }
  let bytes = 0, seq = 2;
  for (let i = 0; i < n; i++) {
    const actor = 'client' + i, vehicle = trams[i % trams.length].id;
    host.join(actor, (msg) => { if (msg.type === 'state') bytes += Buffer.byteLength(JSON.stringify(msg)); });
    host.input(actor, { type: 'view', lon: 1442000, lat: 5008000, vehicle });
    if (i < 32) host.input(actor, { type: 'command', seq: 1, kind: 'claim', vehicle });
  }
  const sample = [], start = performance.now(), cpu = process.cpuUsage();
  let peak = 0, queued = 0, overlapSamples = 0;
  const standing = new Map(), stalled = new Set();
  bytes = 0;
  for (let tick = 0; tick < seconds * HZ; tick++) {
    if (tick % HZ === 0) {
      for (const actor of host.clients.keys()) {
        const v = world.active.get(world.players.get(actor)?.drive);
        if (v?.tram?.eq.mr) {
          host.input(actor, { type: 'command', kind: 'lever', value: 0, seq: seq++ });
        } else if (v?.tram && !v.doors && v.tram.eq.lever === 0) {
          host.input(actor, { type: 'command', kind: 'lever', value: 4, seq: seq++ });
        } else if (v?.doors && !v.wait) {
          host.input(actor, { type: 'command', kind: 'depart', seq: seq++ });
          host.input(actor, { type: 'command', kind: 'lever', value: 4, seq: seq++ });
        } else if (tick % (4 * HZ) === 0) host.input(actor, { type: 'command', kind: 'heartbeat', seq: seq++ });
      }
    }
    const a = performance.now();
    host.step();
    sample.push(performance.now() - a);
    if (tick % HZ === 0) {
      peak = Math.max(peak, process.memoryUsage().rss);
      queued = Math.max(queued, [...world.active.values()].filter((v) => !v.admitted && !v.rest).length);
      for (const list of world.rail.edges.values()) for (let i = 0; i < list.length; i++) {
        const a = list[i];
        for (let j = 0; j < i; j++) {
          const b = list[j];
          if (a.id !== b.id && a.hi > b.lo + 0.01 && b.hi > a.lo + 0.01) overlapSamples++;
        }
      }
      for (const v of world.trams) {
        if (v.doors || v.speed > 0.05) { standing.delete(v.id); continue; }
        if (!standing.has(v.id)) standing.set(v.id, tick);
        if (tick - standing.get(v.id) >= 300 * HZ) stalled.add(v.id);
      }
      for (const id of standing.keys()) {
        const v = world.active.get(id);
        if (!v?.admitted || v.rest || !v.trip.route) standing.delete(id);
      }
    }
  }
  const elapsed = performance.now() - start;
  const causes = new Map(), tails = new Map();
  for (const [id, since] of standing) {
    if (world.tick - 7 * 3600 * HZ - since < 300 * HZ) continue;
    const seen = new Set();
    let node = world.active.get(id), why = 'ended';
    while (node) {
      if (seen.has(node.id)) { why = 'cycle/' + [...seen].slice([...seen].indexOf(node.id)).sort().join(','); break; }
      seen.add(node.id);
      why = node.blocker || 'free';
      if (!/^(tram|lock)\//.test(why)) break;
      node = world.active.get(why.slice(5));
    }
    const type = why.split('/')[0];
    causes.set(type, (causes.get(type) || 0) + 1);
    tails.set(why, (tails.get(why) || 0) + 1);
  }
  console.log('Still stopped', Object.fromEntries(causes), [...tails].sort((a, b) => b[1] - a[1]).slice(0, 8));
  if (process.argv.includes('--detail')) {
    for (const [why] of [...tails].sort((a, b) => b[1] - a[1]).slice(0, 8)) for (const v of world.trams) {
      if (why !== v.blocker && !why.includes(v.id) && !(why === 'free' && !v.blocker && standing.has(v.id))) continue;
      console.log(v.id, v.trip.line, v.s, v.trip.route.placeAt(v.s), v.blocker, v.signal, v.speed, v.limit, v.trip.metres[v.i + 1],
        v.tram && { lever: v.tram.eq.lever, mr: v.tram.eq.mr });
      if (v.blocker?.startsWith('road/')) for (const q of world.rail.road.shared.get(+v.blocker.slice(5))) {
        const { g, J } = world.rail.road.lanes[q.i];
        console.log(g, J.aspect(g), world.rail.road.counts[q.i], world.rail.road.approach[q.i]);
      }
    }
  }
  const onboard = [...world.active.values()].reduce((n, v) => n + v.load, 0);
  const waiting = [...world.passengers.queues.values()].reduce((n, q) => n + q.waiting, 0);
  assert.equal(world.passengers.arrived, world.passengers.finished + waiting + onboard);
  sample.sort((a, b) => a - b);
  const used = process.cpuUsage(cpu);
  console.log({ seconds, n, drivers: world.trams.filter((v) => v.driver).length, active: world.active.size,
    micro: world.trams.filter((v) => v.tier === 'micro').length, peakMiB: peak / 1048576,
    maxQueued: queued, completed: world.completed, cpuCores: (used.user + used.system) / 1e6 / seconds,
    overlapSamples, stalledFiveMinutes: stalled.size, onboard, waiting,
    realtime: seconds * 1000 / elapsed, p95: sample[Math.floor(sample.length * 0.95)],
    p99: sample[Math.floor(sample.length * 0.99)], worst: sample.at(-1),
    overBudget: sample.filter((ms) => ms > 1000 / HZ).length, KiBperClientSecond: bytes / 1024 / Math.max(1, n) / seconds });
} else {
  assert.equal(origin('2026-03-29') - origin('2026-03-28'), 23 * 3600);
  assert.equal(origin('2026-10-25') - origin('2026-10-24'), 25 * 3600);
  const w = createWorld({ service }), day = w.days.get(0);
  assert.equal(day.trips.size, 51710);
  assert.equal(day.duties.flatMap((v) => v.trips).length, day.trips.size);
  assert.equal([...day.trips.values()].filter((t) => t.route).length, 7286);
  assert.equal(w.rail.j.ctl.size, service.junctions.junctions.length);
  assert.equal(new Set([...day.trips.values()].map((t) => t.mode)).size, 7);
  for (const list of w.rail.edges.values()) for (const a of list) for (const b of list) {
    if (a.id !== b.id) assert(a.hi <= b.lo || b.hi <= a.lo, 'overlapping bodies at startup');
  }
  const views = [{ lon: 1442000, lat: 5008000 }, { lon: 1442050, lat: 5008020 }];
  const [left, right] = views.map((view) => new Map(w.snapshot(view).aspects));
  assert(left.size > 50);
  let shared = 0;
  for (const [k, aspect] of left) if (right.has(k)) { shared++; assert.equal(aspect, right.get(k)); }
  assert(shared > 50);
  const road = w.rail.road;
  assert.equal(road.counts.length, 2385);
  const lane = road.lanes.findIndex(({ J, g }) => J.aspect(g) === 'green');
  assert(lane >= 0);
  road.counts[lane] = 16;
  road.second(2);
  assert.equal(road.counts[lane], 15);
  // A road stop on the following link must not project its position beyond the shared
  // interval. A car that arrives after the tram queues behind it even on a long red.
  const short = road.shared.get(495)[0];
  assert(short.stop > short.b);
  const piece = { edge: 495, from: short.u, k: -1, dir: -1, s0: 0, s1: 21 };
  road.counts[short.i] = 4;
  assert.equal(road.limit(piece, 0, [], Infinity), 0);
  assert.equal(road.approach[short.i], 1);
  for (let i = 1; i < 100; i += 2) road.second(i);
  assert.equal(road.counts[short.i], 4);
  const v = w.trams.find((x) => x.doors && pickup(x.trip, x.i) && drop(x.trip, x.i + 1));
  assert(v);
  const actor = 'a', vehicle = v.id, stop = v.trip.stops[v.i], to = v.trip.stops[v.i + 1];
  assert(itinerary(w, stop, to)?.length);
  const before = v.load;
  const identity = [v.id, v.trip.duty.number, v.delay, v.s];
  assert.equal(v.tier, 'meso');
  w.enqueue({ actor: 'b', seq: 1, kind: 'claim', vehicle });
  w.enqueue({ actor, seq: 1, kind: 'claim', vehicle });
  w.enqueue({ actor: 'p', seq: 1, kind: 'start', stop });
  w.enqueue({ actor: 'p', seq: 2, kind: 'board', vehicle, to });
  w.step();
  assert.equal(v.driver, actor);
  assert.equal(v.tier, 'micro');
  assert.deepEqual([v.id, v.trip.duty.number, v.delay, v.s], identity);
  assert.equal(v.load, before + 1);
  assert.equal(w.players.get('p').ride, v.id);
  w.enqueue({ actor: 'p', seq: 2, kind: 'board', vehicle, to });
  w.enqueue({ actor: 'b', seq: 2, kind: 'lever', value: 5 });
  w.enqueue({ actor, seq: 2, kind: 'lever', value: 500 });
  assert.deepEqual(w.step().map((e) => e.ok), [false, false]);
  assert.equal(v.load, before + 1);
  advance(w, 6);
  const point = deserialize(serialize(w.checkpoint()));
  assert.throws(() => restoreWorld({ ...point, version: 'different' }, service));
  const other = restoreWorld(point, service);
  for (const x of [w, other]) {
    const driver = x.active.get(vehicle);
    while (driver.wait > 0 && x.tick < 25209 * HZ) x.step();
    x.enqueue({ actor, seq: 3, kind: 'depart' });
    x.enqueue({ actor, seq: 4, kind: 'lever', value: 4 });
    assert.deepEqual(x.step().map((e) => e.ok), [true, true]);
  }
  const old = v.s;
  for (let i = 0; i < 180; i++) {
    if (i % 6 === 0) w.snapshot({ lon: 1442000 + i * 10, lat: 5008000 });
    w.step(); other.step();
  }
  assert(v.s > old);
  assert.deepEqual(w.snapshot({ all: true }), other.snapshot({ all: true }));
  assert.deepEqual(w.rail.save(), other.rail.save());
  advance(w, 10 * HZ);
  assert.equal(v.driver, null);
  assert.equal(v.tier, 'meso');
  assert.equal(v.trip.duty.number, identity[1]);
  // An actual timed connection holds long enough to cross the stop, never beyond its cap.
  const timed = [...day.trips.values()].find((t) => t.holds?.some((h) => h.until > w.time + 10 && h.walk));
  const rule = timed.holds.find((h) => h.until > w.time + 10 && h.walk);
  const key = rule.source.key + '/' + rule.i;
  w.arrivals.set(key, w.time);
  const test = { trip: timed, i: rule.j, id: 'check' };
  assert(w.holding(test));
  assert.equal(test.due, Math.min(rule.until, w.time + rule.walk + 3));
  w.arrivals.delete(key);
  const watch = new CityHost(restoreWorld(point, service));
  const got = [];
  watch.join('spectator', (msg) => got.push(msg));
  assert(got.at(-1).full && got.at(-1).changed.length);
  for (let i = 0; i < 12; i++) watch.step();
  assert(got.some((m) => !m.full && m.delta?.length));
  watch.input('spectator', { type: 'view', lon: 1e99, lat: 1e99 });
  assert.equal(watch.clients.get('spectator').sub.lon, views[0].lon);
  const eligible = watch.world.trams.filter((t) => t.doors && t.i + 1 < t.trip.n && !t.driver && !t.request);
  assert(eligible.length >= 32);
  // The earlier drive lease is still live. The 32nd additional request must lose.
  for (let i = 0; i < 127; i++) {
    const name = 'test-' + i;
    watch.join(name, () => {});
    if (i < 32) watch.input(name, { type: 'command', seq: 1, kind: 'claim', vehicle: eligible[i].id });
  }
  assert.throws(() => watch.join('overflow', () => {}), /City full/);
  for (let i = 0; i < 6; i++) watch.step();
  assert.equal(watch.world.trams.filter((t) => t.driver).length, 32);
  // The new trip would otherwise materialise between a switch and its owner.
  const first = [...day.trips.values()].find((t) => t.route?.pieces[0]?.edge === 1668 && t.route.pieces[0].s1 < 3);
  const node = first.route.pieces[0].node;
  assert(node != null);
  const spawn = { id: 'joining', trip: first, admitted: false, s: 0, cars: 1, length: 15 };
  w.rail.locks.clear();
  w.rail.locks.set(node, { id: 'approaching' });
  w.rail.prepare([spawn]);
  assert.equal(spawn.admitted, false);
  w.rail.locks.clear();
  w.rail.prepare([spawn]);
  assert.equal(spawn.admitted, true);
  const J = w.rail.sections[0], [a, b] = J.sect.keys();
  J.occupied.add(a);
  J.inside.get(a).push(['parked', J.clock - 241]);
  J.update(1 / HZ);
  assert.equal(J.blocked(b), true);
  const night = createWorld({ service, startTime: 86399 });
  advance(night, 120);
  assert([...night.active.values()].some((v) => v.day === 0));
  assert(night.days.has(1));
  const dir = mkdtempSync(join(tmpdir(), 'city-replay-'));
  try {
    const h = persistentHost(service, dir);
    h.host.join('driver', () => {});
    h.host.input('driver', { type: 'command', seq: 1, actor: 'spoof', kind: 'claim', vehicle });
    for (let i = 0; i < HZ; i++) { h.host.step(); h.record(); }
    const recovered = persistentHost(service, dir);
    assert.deepEqual(recovered.host.world.snapshot({ all: true }), h.host.world.snapshot({ all: true }));
    assert.equal(recovered.host.world.active.get(vehicle).driver, 'driver');
  } finally { rmSync(dir, { recursive: true }); }
  console.log('OK · seven modes, graph, roles, passengers, physics, replay, leases, occupancy, midnight and restart');
}
