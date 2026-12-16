// SPDX-License-Identifier: AGPL-3.0-or-later
// Transport-independent command boundary. The actor is assigned by the host, never by the message.
import { itinerary, drop } from './cityPassengers.js';
import { HZ } from './cityWorld.js';
import { origin } from './cityService.js';

export const PROTOCOL = 1;
const commands = new Set(['claim', 'release', 'lever', 'depart', 'start', 'watch', 'walk', 'board', 'alight', 'heartbeat']);
const initial = { lon: 1442000, lat: 5008000, radius: 1100 };
const fields = ['id', 'trip', 'line', 'mode', 'head', 'number', 'lat', 'lon', 'driver', 'reserved', 'drivable',
  'tier', 'delay', 'load', 'capacity', 'doors', 'stop', 'next', 'index', 'speed', 's', 'lever', 'signal', 'wait', 'shape', 'cars', 'relay'];

export function introduce(world) {
  const { stops, days, bases, version } = world.service;
  const pairs = new Map();
  for (const day of world.days.values()) for (const t of day.trips.values()) {
    if (t.mode !== 0 && t.mode !== 1) continue;
    for (let i = 1; i < t.n; i++) {
      const a = t.stops[i - 1], b = t.stops[i];
      pairs.set(a + '/' + b, [a, b, t.mode]);
    }
  }
  return { type: 'hello', protocol: PROTOCOL, fields, days, bases, version, lines: [...pairs.values()], heads: world.rail.j.heads,
    poles: world.rail.road.heads, epoch: origin(days[0]),
    stops: stops.id.map((_, i) => [stops.name[i], stops.lon[i], stops.lat[i], stops.platform[i]]) };
}

export class CityHost {
  constructor(world, journal = null) {
    this.world = world;
    this.journal = journal;
    this.clients = new Map();
    this.hello = introduce(world);
  }

  join(actor, send) {
    if (this.clients.size >= 128 || this.clients.has(actor)) throw Error('City full');
    const c = { send, seq: this.world.players.get(actor)?.seq ?? 0, sub: { ...initial, actor },
      lastPlan: -Infinity, phase: this.clients.size % 6, serial: 0 };
    this.clients.set(actor, c);
    send(this.hello);
    this.publish(c);
  }

  input(actor, msg) {
    const c = this.clients.get(actor), w = this.world;
    if (!c || !msg || typeof msg !== 'object') return;
    if (msg.type === 'view') {
      const { lon, lat, vehicle, stop } = msg;
      if (vehicle != null && typeof vehicle !== 'string') return;
      if (stop != null && (!Number.isInteger(stop) || !w.service.stops.id[stop])) return;
      if (!Number.isFinite(lon) || !Number.isFinite(lat) || Math.abs(lon) > 18000000 || Math.abs(lat) > 9000000) return;
      c.sub = { actor, lon, lat, stop, vehicle, radius: Math.max(200, Math.min(2500, Number(msg.radius) || initial.radius)) };
      c.prev = null;
    } else if (msg.type === 'plan') {
      if (w.tick - c.lastPlan < HZ || !Number.isInteger(msg.from) || !Number.isInteger(msg.to) ||
          !w.service.stops.id[msg.from] || !w.service.stops.id[msg.to]) return;
      c.lastPlan = w.tick;
      c.send({ type: 'plan', legs: itinerary(w, msg.from, msg.to) });
    } else if (msg.type === 'command') {
      const { kind, seq, vehicle, value, stop, to } = msg;
      if (!commands.has(kind) || !Number.isSafeInteger(seq) || seq <= c.seq ||
          (vehicle != null && typeof vehicle !== 'string') || [value, stop, to].some((x) => x != null && !Number.isInteger(x))) return;
      const command = { actor, kind, seq, vehicle, value, stop, to };
      if (!w.enqueue(command)) return;
      this.journal?.(w.tick + 1, command);
      c.seq = seq;
    }
  }

  leave(actor) {
    const c = this.clients.get(actor);
    if (!c) return;
    this.clients.delete(actor);
    // Expiry in the core keeps the AI takeover deterministic, including during journal replay.
  }

  publish(c) {
    const { vehicles, ...state } = this.world.snapshot(c.sub);
    const seen = new Map(), changed = [], delta = [];
    const focus = state.player?.drive || state.player?.ride || c.sub.vehicle;
    for (const v of vehicles) {
      const old = c.prev?.get(v.id);
      // Only the cab needs sub-metre distances to a signal. Quantisation here never feeds the rules.
      if (v.id !== focus) { v.signal = null; v.wait = Math.ceil(v.wait); }
      if (v.s != null) v.s = Math.round(v.s * 100) / 100;
      v.speed = Math.round(v.speed * 100) / 100;
      const row = fields.map((f) => v[f] ?? null);
      const id = old?.id ?? ++c.serial;
      if (old) {
        const values = [];
        let bits = 0;
        for (let i = 1; i < fields.length; i++) if (row[i] !== old.row[i]) {
          bits |= 1 << i;
          values.push(row[i]);
        }
        if (bits) delta.push([id, bits, ...values]);
      } else changed.push([id, ...row]);
      seen.set(v.id, { id, row });
    }
    const selected = this.world.active.get(focus);
    const trip = selected?.trip;
    const calls = trip ? [...trip.stops].slice(selected.i + 1).filter((_, j) => drop(trip, selected.i + 1 + j)) : [];
    const remove = c.prev ? [...c.prev.keys()].filter((id) => !seen.has(id)) : [];
    const walks = [...(this.world.service.links.get(state.player?.stop) || [])];
    const signals = new Map(state.aspects);
    if (c.prev) {
      state.aspects = state.aspects.filter(([id, aspect]) => c.signals.get(id) !== aspect);
      for (const id of c.signals.keys()) if (!signals.has(id)) state.aspects.push([id, null]);
    }
    c.signals = signals;
    const msg = { type: 'state', ...state, full: !c.prev, changed, delta, remove, calls, walks };
    c.prev = c.send(msg) === false ? null : seen;
  }

  step() {
    const w = this.world;
    for (const e of w.step()) this.clients.get(e.actor)?.send({ type: 'ack', seq: e.seq, ok: e.ok, tick: e.tick });
    for (const c of this.clients.values()) {
      const every = w.players.get(c.sub.actor)?.drive ? 3 : 6;
      if ((w.tick + c.phase) % every === 0) this.publish(c);
    }
  }
}

// Both hosts use elapsed monotonic time only to count ticks. A slow frame never changes dt.
export function pump(host, now, clock, rate = 1) {
  clock.owed += Math.max(0, now - clock.last) * HZ * rate / 1000;
  clock.last = now;
  if (!rate) return;
  const n = Math.min(30, Math.floor(clock.owed));
  for (let i = 0; i < n; i++) host.step();
  clock.owed -= n;
}
