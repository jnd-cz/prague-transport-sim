// SPDX-License-Identifier: AGPL-3.0-or-later
// One writer, whether hosted by a Worker or the server. No wall clock, display, socket or filesystem here.
import { Tram, T3, CAR_PITCH } from './tram.js';
import { CityRail } from './cityRail.js';
import { compare } from './cityService.js';
import { Passengers, pickup, drop } from './cityPassengers.js';

export const HZ = 60;
const DT = 1 / HZ, MESO = 6, LEASE = 10 * HZ;
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const order = (a, b) => compare(a.actor, b.actor) || a.seq - b.seq;
const capacity = { 1: 1000, 2: 400, 3: 90, 4: 40, 7: 100, 11: 100 };
const format = 1;

export const createWorld = (options) => new CityWorld(options);
export function restoreWorld(point, service) {
  if (point.format !== format || point.version !== service.version) throw Error('Incompatible city checkpoint');
  return new CityWorld({ service, seed: point.seed, point: structuredClone(point) });
}

class CityWorld {
  constructor({ service, seed = 37, startTime = 7 * 3600, point }) {
    this.service = service;
    this.seed = seed;
    this.tick = point?.tick ?? Math.round(startTime * HZ);
    if (!Number.isSafeInteger(this.tick) || this.tick < 0) throw Error('Invalid start time');
    this.rail = new CityRail(service, seed);
    this.passengers = new Passengers(seed);
    this.days = new Map();
    this.active = new Map();
    this.players = new Map();
    this.queue = [];
    this.events = [];
    this.wake = new Map();
    this.arrivals = new Map();
    this.trams = [];
    this.started = 0;
    this.completed = 0;
    if (point) {
      this.rail.restore(point.rail);
      this.passengers.restore(point.passengers);
      for (const [i, cursor] of point.days) this.days.set(i, { ...service.day(i), cursor });
      for (const v of point.vehicles) {
        v.trip = this.days.get(v.day).trips.get(v.trip);
        if (v.tram) {
          const tr = new Tram(v.cars);
          const mg = Object.assign(tr.eq.mg, v.tram.eq.mg), aux = Object.assign(tr.eq.aux, v.tram.eq.aux);
          const eq = Object.assign(tr.eq, v.tram.eq, { mg, aux });
          v.tram = Object.assign(tr, v.tram, { eq });
        }
        this.active.set(v.id, v);
      }
      for (const k of ['players', 'queue', 'wake', 'started', 'completed', 'arrivals']) this[k] = point[k];
      this.trams = point.trams.map((id) => this.active.get(id)).filter(Boolean);
    } else {
      this.calendar();
      this.startDue();
      this.trams = this.rail.plan(this.active, 0);
    }
  }

  get time() { return this.tick / HZ; }

  calendar() {
    for (const [key, at] of this.arrivals) if (at + 7200 < this.time) this.arrivals.delete(key);
    const bases = this.service.bases;
    const i = bases.findLastIndex((x) => x <= this.time);
    for (const k of [i - 1, i, i + 1]) {
      if (k < 0 || k >= bases.length || bases[k] > this.time + 4 * 3600 || this.days.has(k)) continue;
      this.days.set(k, { ...this.service.day(k), cursor: 0 });
    }
    for (const k of this.days.keys()) if (k < i - 1 && ![...this.active.values()].some((v) => v.day === k)) this.days.delete(k);
  }

  startDue() {
    for (const day of this.days.values()) {
      while (day.cursor < day.duties.length && day.duties[day.cursor].first <= this.time) {
        const d = day.duties[day.cursor++];
        if (d.last < this.time) continue;
        const t = d.trips.find((x) => x.last >= this.time);
        if (!t) continue;
        const v = { id: d.id, day: day.index, trip: t, cars: d.cars, length: T3.length + (d.cars - 1) * CAR_PITCH,
          capacity: t.mode === 0 ? T3.capacity * d.cars : capacity[t.mode] ?? 100, load: 0, alight: new Map(),
          driver: null, request: null, tram: null, tier: 'macro', delay: 0, limit: Infinity, signal: null };
        this.active.set(v.id, v);
        this.begin(v, t, true);
      }
    }
  }

  begin(v, t, initial = false) {
    this.started++;
    v.trip = t;
    v.i = 0;
    v.s = t.metres[0];
    v.speed = 0;
    v.signal = null;
    v.limit = Infinity;
    v.rest = this.time < t.first;
    v.doors = false;
    v.tier = t.route ? 'meso' : 'macro';
    v.admitted = !t.route;
    v.moved = this.tick;
    v.due = t.first;
    if (v.rest) { this.schedule(v, t.first); return; }
    if (initial) while (v.i + 1 < t.n && t.times[v.i * 2 + 2] <= this.time) v.i++;
    const i = v.i;
    v.s = t.metres[i];
    if (initial && i + 1 < t.n && t.times[2 * i + 1] < this.time) {
      v.departed = t.times[2 * i + 1];
      v.due = t.times[2 * i + 2];
      const speed = (t.metres[i + 1] - v.s) / Math.max(1, v.due - v.departed);
      v.s += (this.time - v.departed) * speed;
      v.speed = Math.min(14, speed);
      if (!t.route) this.schedule(v, v.due);
    } else this.arrive(v);
  }

  // Macro vehicles wake only for real service events. Scheduled times may be equal at adjacent stops.
  schedule(v, at) {
    const tick = Math.max(this.tick + 1, Math.ceil(at * HZ));
    if (!this.wake.has(tick)) this.wake.set(tick, []);
    this.wake.get(tick).push(v.id);
  }

  arrive(v) {
    const t = v.trip, i = v.i, now = this.time;
    if (t.connections?.has(i)) this.arrivals.set(t.key + '/' + i, now);
    v.s = t.metres[i];
    v.speed = 0;
    v.rest = false;
    v.doors = true;
    if (v.tram) { v.tram.s = v.s; v.tram.v = 0; v.tram.eq.setLever(0); }
    v.delay = Math.max(0, now - t.times[i * 2]);
    for (const p of this.players.values()) if (p.ride === v.id && (p.to === t.stops[i] || i === t.n - 1)) this.alight(p, v);
    const exchange = this.passengers.exchange(v, now);
    v.due = Math.max(t.times[2 * i + 1], now + (t.route ? 5 + Math.min(25, exchange * 0.4) : 3));
    v.wait = v.due - now;
    if (v.request && t.route && i + 1 < t.n) this.handover(v);
    if (!t.route) this.schedule(v, v.due);
  }

  // Recheck a late feeder once per second. Its recorded arrival survives the end of its duty.
  holding(v) {
    let until = this.time;
    for (const rule of v.trip.holds || []) {
      if (rule.j !== v.i || rule.until <= this.time) continue;
      const { source, i } = rule;
      const at = this.arrivals.get(source.key + '/' + i);
      const other = this.active.get(source.duty.id);
      if (at == null && (!other || other.trip.order > source.order || (other.trip === source && other.i > i))) continue;
      const ready = at == null ? this.time + 1 : at + rule.walk + 3;
      until = Math.max(until, Math.min(ready, rule.until));
    }
    if (until <= this.time) return false;
    v.due = until;
    v.wait = until - this.time;
    if (!v.trip.route) this.schedule(v, until);
    return true;
  }

  depart(v) {
    const t = v.trip;
    if (this.holding(v)) return false;
    v.doors = false;
    v.departed = this.time;
    v.delay = Math.max(0, this.time - t.times[2 * v.i + 1]);
    if (v.i + 1 === t.n) {
      this.completed++;
      if (t.route) this.rail.leave(v);
      const next = t.duty.trips[t.order + 1];
      if (next) {
        if (!next.route) this.release(v);
        this.begin(v, next);
      } else {
        this.release(v);
        this.active.delete(v.id);
      }
      return;
    }
    // Recover a small part of a delay on a long hop, never teleport after a late departure.
    const run = t.times[2 * v.i + 2] - t.times[2 * v.i + 1];
    v.due = Math.max(this.time + Math.max(1, run * 0.9), t.times[2 * v.i + 2]);
    if (!t.route) this.schedule(v, v.due);
    return true;
  }

  macro(v) {
    if (v.rest) this.arrive(v);
    else if (v.doors) this.depart(v);
    else { v.i++; this.arrive(v); }
  }

  enqueue(c) {
    if (!c || typeof c.actor !== 'string' || !c.actor || c.actor.length > 80 || !Number.isSafeInteger(c.seq) ||
        c.seq < 1 || typeof c.kind !== 'string' || this.queue.length >= 4096) return false;
    this.queue.push({ ...c });
    return true;
  }

  release(v) {
    const p = this.players.get(v.driver || v.request);
    if (p) p.drive = null;
    v.tram = v.driver = v.request = null;
  }

  handover(v) {
    v.driver = v.request;
    v.request = null;
    v.tram = new Tram(v.cars);
    v.tram.s = v.s;
    v.tier = 'micro';
  }

  alight(p, v) {
    p.stop = v.trip.stops[v.i];
    p.ready = this.time + (this.service.minimum.get(p.stop) || 0);
    p.ride = p.to = null;
    v.load--;
  }

  apply(c, p) {
    const v = this.active.get(c.vehicle);
    const mine = this.active.get(p.drive);
    if (c.kind === 'heartbeat') return true;
    if (c.kind === 'leave') {
      if (mine) this.release(mine);
      if (p.ride) {
        const ride = this.active.get(p.ride);
        if (ride) ride.load--;
      }
      this.players.delete(c.actor);
      return true;
    }
    if (c.kind === 'release' && mine) { this.release(mine); return true; }
    if (c.kind === 'claim' && v?.trip.route && v.admitted && !v.driver && !v.request && !p.ride && !mine && !p.walk &&
        v.i + 1 < v.trip.n && [...this.players.values()].filter((x) => x.drive).length < 32) {
      p.drive = v.id;
      v.request = c.actor;
      if (v.doors && v.speed === 0) this.handover(v);
      return true;
    }
    if (mine?.driver === c.actor && !mine.rest && mine.admitted) {
      if (c.kind === 'lever' && Number.isInteger(c.value) && c.value >= -6 && c.value <= 5 && (!mine.doors || c.value <= 0)) {
        mine.tram.eq.setLever(c.value);
        return true;
      }
      if (c.kind === 'depart' && mine.doors && mine.i + 1 < mine.trip.n && this.time >= mine.due) {
        return this.depart(mine);
      }
    }
    if (mine || p.walk) return false;
    if (c.kind === 'watch' && !p.ride) {
      p.stop = null;
      p.ready = 0;
      return true;
    }
    if (c.kind === 'start' && !p.ride && p.stop == null && Number.isInteger(c.stop) && this.service.stops.id[c.stop]) {
      p.stop = c.stop;
      return true;
    }
    if (c.kind === 'walk' && !p.ride) {
      const seconds = this.service.links.get(p.stop)?.get(c.stop);
      if (seconds == null) return false;
      p.walk = { stop: c.stop, until: this.time + seconds };
      return true;
    }
    if (c.kind === 'board' && !p.ride && !(p.ready > this.time) && v?.doors && v.admitted && v.trip.stops[v.i] === p.stop &&
        pickup(v.trip, v.i) && v.load < v.capacity) {
      const i = v.trip.stops.indexOf(c.to, v.i + 1);
      if (i < 0 || !drop(v.trip, i)) return false;
      p.ride = v.id;
      p.to = c.to;
      p.stop = null;
      v.load++;
      return true;
    }
    if (c.kind === 'alight' && v?.doors && p.ride === v.id && drop(v.trip, v.i)) { this.alight(p, v); return true; }
    return false;
  }

  commands() {
    for (const c of this.queue.sort(order)) {
      let p = this.players.get(c.actor);
      if (!p) {
        if (this.players.size >= 128) continue;
        p = { seq: 0, stop: null, ride: null, drive: null };
        this.players.set(c.actor, p);
      }
      if (c.seq <= p.seq) continue;
      p.seq = c.seq;
      p.last = this.tick;
      const ok = this.apply(c, p);
      this.events.push({ actor: c.actor, seq: c.seq, ok, tick: this.tick });
    }
    this.queue.length = 0;
    for (const [actor, p] of this.players) {
      if (p.walk && p.walk.until <= this.time) { p.stop = p.walk.stop; p.walk = null; p.ready = this.time; }
      if (this.tick - p.last >= LEASE) this.apply({ actor, kind: 'leave' }, p);
    }
  }

  tiers() {
    const drivers = [];
    for (const v of this.trams) {
      const t = v.trip, q = t.route.placeAt(v.s);
      if (!q) continue;
      const xy = this.service.graph.pointAlong(q.edge, 0, q.off);
      v.x = xy[0]; v.y = xy[1];
      if (v.driver) drivers.push(v);
    }
    for (const v of this.trams) {
      const r = v.tier === 'micro' ? 900 : 800;
      v.tier = v.driver || drivers.some((d) => (v.x - d.x) ** 2 + (v.y - d.y) ** 2 <= r * r) ? 'micro' : 'meso';
    }
  }

  move(v, dt) {
    const t = v.trip;
    if (v.doors) {
      // The equipment still steps while boarding. Otherwise a forced stop can leave
      // the line contactor closed at speed until the first tick of the next departure.
      if (v.tram) {
        v.tram.update(dt, { doorsOpen: true });
        v.tram.s = v.s;
        v.tram.v = v.tram.vw = 0;
      }
      v.wait = Math.max(0, v.due - this.time);
      if (!v.wait && (!v.driver || v.i === t.n - 1)) this.depart(v);
      return;
    }
    const next = t.metres[v.i + 1], end = Math.min(next, v.limit);
    if (v.tram) {
      const tr = v.tram;
      tr.passengers = v.load;
      tr.forcedStop = v.limit <= v.s + 0.01;
      tr.update(dt);
      v.speed = Math.max(0, tr.v);
      v.s = Math.max(v.s, Math.min(tr.s, end));
      if (v.s >= end) v.speed = 0;
      tr.s = v.s;
      tr.v = v.speed;
    } else {
      const dist = Math.max(0, end - v.s);
      const due = t.times[2 * v.i + 2] - this.time;
      const target = Math.min(50 / 3.6, Math.sqrt(2 * dist), due > 1 ? Math.max(3, (next - v.s) / due) : Infinity);
      v.speed = clamp(target, Math.max(0, v.speed - 1.2 * dt), v.speed + dt);
      v.s += Math.min(dist, dt * v.speed);
      if (v.s >= end) v.speed = 0;
    }
    v.delay = Math.max(0, this.time - t.times[2 * v.i + 2], v.delay - dt);
    if (v.s >= next - 1e-6) { v.i++; this.arrive(v); }
  }

  step() {
    this.events.length = 0;
    this.tick++;
    if (this.tick % (HZ * 60) === 0) this.calendar();
    if (this.tick % HZ === 0) this.startDue();
    this.commands();
    const due = this.wake.get(this.tick);
    if (due) {
      this.wake.delete(this.tick);
      for (const id of due) {
        const v = this.active.get(id);
        if (v) this.macro(v);
      }
    }
    if (this.tick % MESO === 0) {
      // Commit aspect changes, detectors, queue discharge and movement limits together.
      // A cab never sees a red while its last movement limit is still for the green.
      this.rail.j.step(MESO * DT);
      if (this.tick % HZ === 0) this.rail.road.second(this.time);
      this.trams = this.rail.plan(this.active, MESO * DT);
      this.tiers();
    }
    for (const v of this.trams) {
      if (v.rest || !v.trip.route || !v.admitted || !this.active.has(v.id)) continue;
      if (v.tier === 'micro' || this.tick % MESO === 0) {
        const elapsed = Math.min(MESO, this.tick - v.moved);
        v.moved = this.tick;
        this.move(v, elapsed * DT);
      }
    }
    return this.events;
  }

  view(v) {
    const t = v.trip, i = v.i;
    const d = t.metres[i + 1] - t.metres[i];
    const f = v.doors || v.rest || i + 1 === t.n ? 0 : t.route ?
      (v.s - t.metres[i]) / Math.max(0.001, d) : (this.time - v.departed) / Math.max(1, v.due - v.departed);
    const [lon, lat] = this.service.position(t, i, clamp(f, 0, 1));
    const speed = !t.route && !v.doors && !v.rest && d > 0 ? d / Math.max(1, v.due - v.departed) : v.speed;
    return { id: v.id, trip: t.key, number: t.duty.number, line: t.line, mode: t.mode, head: t.head,
      lat: Math.round(lat), lon: Math.round(lon), driver: !!v.driver, reserved: !!v.request, drivable: !!t.route,
      shape: t.route ? t.shapeId : null, cars: v.cars,
      tier: v.tier, delay: Math.round(v.delay), load: v.load, capacity: v.capacity, doors: v.doors,
      stop: t.stops[i], next: t.stops[i + 1], index: i, speed, s: t.route ? v.s : null,
      lever: v.tram?.eq.lever, relay: !!v.tram?.eq.mr, signal: v.signal, wait: v.doors ? Math.max(0, v.due - this.time) : 0 };
  }

  snapshot({ actor, vehicle, stop, lon, lat, radius = 1500, all = false } = {}) {
    const p = this.players.get(actor), focus = p?.drive || p?.ride || vehicle;
    const target = this.active.get(focus);
    if (target) ({ lon, lat } = this.view(target));
    else if (p?.stop != null || stop != null) {
      const i = p?.stop ?? stop;
      lon = this.service.stops.lon[i]; lat = this.service.stops.lat[i];
    }
    const vehicles = [], aspects = new Map();
    if (!all && (!Number.isFinite(lon + lat) || Math.abs(lon) > 18000000 || Math.abs(lat) > 9000000 ||
        !Number.isFinite(radius) || radius > 2500)) throw Error('Invalid subscription');
    const add = (h) => aspects.set(h.key, this.rail.j.aspect(h));
    if (all) for (const list of this.rail.road.cells.values()) for (const h of list) add(h);
    else this.rail.road.eachHead(lon, lat, Math.min(650, radius), add);
    if (this.imageTick !== this.tick) {
      this.images = [...this.active.values()].map((v) => [v, this.view(v)]);
      this.imageTick = this.tick;
    }
    for (const [v, row] of this.images) {
      if ((v.rest || !v.admitted) && p?.drive !== v.id) continue;
      // A display window in the timetable's 1e-5 degree lattice. Track distances are always graph metres.
      if (!all && v.id !== focus && ((row.lon - lon) * 0.72) ** 2 + ((row.lat - lat) * 1.11) ** 2 > radius ** 2) continue;
      vehicles.push({ ...row, signal: row.signal && { ...row.signal } });
      if (v.id === focus && v.trip.route) {
        for (const sig of this.rail.j.bind(v.trip.route).signals) {
          if (sig.s >= v.s - 50 && sig.s <= v.s + 500) aspects.set(sig.key, this.rail.j.aspect(sig));
        }
      }
    }
    return { tick: this.tick, time: this.time, total: this.active.size, completed: this.completed,
      player: p && structuredClone(p), vehicles, aspects: [...aspects] };
  }

  checkpoint() {
    const vehicles = [...this.active.values()].map((v) => ({ ...v, trip: v.trip.id }));
    return structuredClone({ format, version: this.service.version, tick: this.tick, seed: this.seed,
      days: [...this.days].map(([i, d]) => [i, d.cursor]), vehicles, trams: this.trams.map((v) => v.id),
      players: this.players, wake: this.wake, arrivals: this.arrivals, queue: this.queue, started: this.started, completed: this.completed,
      passengers: this.passengers.save(), rail: this.rail.save() });
  }
}
