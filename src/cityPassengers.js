// SPDX-License-Identifier: AGPL-3.0-or-later
// Passenger decisions use the very same stop calls that advance the service. Coordinates are never stop IDs.
import { rng } from './random.js';

export const pickup = (t, i) => (t.flags[i] & 3) !== 1 && i + 1 < t.n;
export const drop = (t, i) => ((t.flags[i] >> 2) & 3) !== 1;

// Timetable rounds. Each round adds at most one ride and the walks at its end.
// For an already running trip use the last observed delay. Replan on a missed connection.
export function itinerary(world, from, to, now = world.time) {
  const best = new Map(), service = world.service;
  const relax = (stop, time, legs) => {
    if (time >= (best.get(stop)?.time ?? Infinity)) return;
    best.set(stop, { time, legs });
    for (const [b, seconds] of service.links.get(stop) || []) {
      const end = time + seconds;
      if (end < (best.get(b)?.time ?? Infinity)) best.set(b, { time: end, legs: [...legs, { from: stop, to: b, end }] });
    }
  };
  relax(from, now, []);
  const trips = [];
  for (const day of world.days.values()) for (const t of day.trips.values()) {
    const v = world.active.get(t.duty.id);
    if (v && t.order < v.trip.order) continue;
    const delay = v ? v.delay : 0;
    if (t.last + delay < now || t.first + delay > now + 4 * 3600) continue;
    trips.push([t, delay, v?.trip === t ? v.i + (v.doors ? 0 : 1) : 0]);
  }
  for (let round = 0; round < 4; round++) {
    const prev = new Map(best);
    for (const [t, late, first] of trips) {
      let board = null;
      for (let i = first; i < t.n; i++) {
        const s = t.stops[i], at = t.times[2 * i] + late;
        if (board && drop(t, i) && at < (best.get(s)?.time ?? Infinity)) {
          relax(s, at, [...board.legs, { trip: t.key, line: t.line, from: board.from, at: board.at, to: s, end: at }]);
        }
        const reach = prev.get(s), dep = t.times[2 * i + 1] + late;
        if (!board && reach && pickup(t, i)) {
          const transfer = reach.legs.at(-1)?.trip ? service.minimum.get(s) || 0 : 0;
          if (reach.time + transfer <= dep) board = { from: s, at: dep, legs: reach.legs };
        }
      }
    }
  }
  return best.get(to)?.legs ?? null;
}

export class Passengers {
  constructor(seed) {
    this.random = rng(seed);
    this.queues = new Map();
    this.arrived = 0;
    this.finished = 0;
  }

  // Aggregate demand arrives in the headway since the last vehicle. One count per destination call.
  exchange(v, time) {
    const t = v.trip, i = v.i;
    const off = v.alight.get(i) || 0;
    v.alight.delete(i);
    v.load -= off;
    this.finished += off;
    if (!pickup(t, i)) return off;
    const key = t.stops[i] + '/' + t.routeIndex + '/' + t.stops[i + 1];
    const q = this.queues.get(key) || { last: time - 300, waiting: 0 };
    const seconds = Math.max(0, Math.min(1800, time - q.last));
    const rate = time % 86400 < 18000 ? 0.003 : 0.016;
    const come = Math.floor(seconds * rate + this.random());
    this.arrived += come;
    q.last = time;
    q.waiting += come;
    this.queues.set(key, q);
    const count = Math.min(q.waiting, v.capacity - v.load);
    if (!count) return off;
    const destinations = [];
    for (let k = i + 1; k < t.n; k++) if (drop(t, k)) destinations.push(k);
    if (!destinations.length) return off;
    for (let n = 0; n < count; n++) {
      const k = destinations[Math.floor(this.random() * destinations.length)];
      v.alight.set(k, (v.alight.get(k) || 0) + 1);
    }
    v.load += count;
    q.waiting -= count;
    return off + count;
  }

  save() {
    return { queues: this.queues, arrived: this.arrived, finished: this.finished, seed: this.random.state() };
  }

  restore(data) {
    Object.assign(this, data, { random: rng(data.seed) });
  }
}
