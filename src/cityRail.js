// SPDX-License-Identifier: AGPL-3.0-or-later
// One controller program per physical junction. Occupancy outlives detector calls, cameras and driver leases.
import { CityJunctions } from './cityJunctions.js';
import { CityRoad } from './cityRoad.js';
import { Junction } from './junction.js';
import { MOVE } from './switchRadio.js';
import { rng } from './random.js';
import { compare } from './cityService.js';

const GAP = 2, LOOK = 180, RELEASE = 12;
const staticFields = new Set(['groups', 'byId', 'conf', 'sect', 'withs', 'stages', 'contacts', 'besideCars']);

export class CityRail {
  constructor(service, seed) {
    this.graph = service.graph;
    this.j = new CityJunctions(service.junctions, service.placement, this.graph, seed);
    this.j.activateAll(service.junctions);
    this.road = new CityRoad(service, this.j, seed);
    this.leaveAt = new Map();
    for (const rec of service.junctions.junctions) for (const section of rec.sections || []) {
      section.groups.forEach((g, i) => this.leaveAt.set(g, section.leave[i]));
    }
    this.locks = new Map();
    this.edges = new Map();
    this.settings = new Map();
    this.sections = [];
    for (const { J } of this.j.ctl.values()) if (J.sect.size) {
      J.occupied = new Set();
      this.sections.push(J);
    }
  }

  pass(v) {
    const t = v.trip;
    if (!t.route) return;
    this.j.pass(v.id, t.route, v.s, (a, b) => v.doors && v.s >= a && v.s <= b ? v.wait : 0, v.cars);
    for (const sig of this.j.bind(t.route).signals) {
      if (!sig.section || v.s < sig.s || v.s - v.length > sig.s + this.leaveAt.get(sig.g)) continue;
      const J = this.j.ctl.get(sig.ctl).J;
      J.occupied.add(sig.g);
    }
  }

  leave(v) {
    this.j.forget(v.id);
    for (const [k, l] of this.locks) if (l.id === v.id) this.locks.delete(k);
  }

  // Build once from the previous committed state. A long consist can straddle multiple short edges.
  prepare(vehicles) {
    this.edges.clear();
    for (const J of this.sections) J.occupied.clear();
    // At a cold start several GTFS trips can be at exactly the same platform. Admit a new body
    // only in free space. Existing bodies always have priority, even across a service-day change.
    for (const v of vehicles) {
      const r = v.trip.route;
      if (!v.admitted) {
        // A trip can begin just short of a switch. Starting between that switch and
        // its approaching owner would block each with the other indefinitely.
        let reserved = false;
        for (let i = r.index(v.s); i < r.pieces.length; i++) {
          const p = r.pieces[i];
          if (p.s1 > v.s + 45) break;
          if (this.locks.has(p.node)) { reserved = true; break; }
        }
        if (reserved) continue;
      }
      const body = [];
      let blocked = false;
      for (let i = r.index(v.s); i >= 0; i--) {
        const p = r.pieces[i];
        if (p.s1 < v.s - v.length) break;
        const a = p.from + (Math.max(p.s0, v.s - v.length) - p.s0) * p.k;
        const b = p.from + (Math.min(p.s1, v.s) - p.s0) * p.k;
        const lo = Math.min(a, b), hi = Math.max(a, b);
        if (!v.admitted && this.edges.get(p.edge)?.some((q) => q.lo < hi + GAP && q.hi > lo - GAP)) {
          blocked = true;
          break;
        }
        body.push({ id: v.id, edge: p.edge, lo, hi });
      }
      if (blocked) continue;
      v.admitted = true;
      this.pass(v);
      for (const piece of body) {
        if (!this.edges.has(piece.edge)) this.edges.set(piece.edge, []);
        this.edges.get(piece.edge).push(piece);
      }
    }
  }

  // Each lock covers a physical switch or crossing, regardless of which route requested it.
  limits(v, dt) {
    const r = v.trip.route, s = v.s;
    let limit = Infinity;
    v.blocker = null;
    v.signal = null;
    const signals = this.j.bind(r).signals;
    for (const sig of signals) {
      if (sig.s < s - 0.01) continue;
      const d = sig.s - s;
      if (d > LOOK) break;
      const aspect = this.j.aspect(sig);
      v.signal ??= { key: sig.key, aspect, distance: d };
      if (d < 15 && v.speed < 0.1) this.j.stand(sig, v.id, dt);
      if (aspect === 'stop' || (aspect === 'warn' && d >= v.speed ** 2 / 1.8)) {
        const stop = v.trip.metres[v.i + 1];
        if (sig.s - 3 < limit) v.blocker = 'signal/' + sig.key;
        limit = Math.min(limit, Math.max(s, stop <= sig.s && stop >= sig.s - 3 ? stop : sig.s - 3));
      } else if (d < v.speed ** 2 / 1.8 + 1 && v.speed > 0) this.j.hold(sig);
    }
    for (let i = r.index(s); i < r.pieces.length; i++) {
      const p = r.pieces[i];
      if (p.s0 > Math.min(s + LOOK, limit)) break;
      if (p.k && this.road.shared.has(p.edge)) {
        const road = this.road.limit(p, s, signals, limit);
        if (road < limit) v.blocker = 'road/' + p.edge;
        limit = road;
      }
      for (const b of this.edges.get(p.edge) || []) {
        if (b.id === v.id || !p.k) continue;
        const a = p.s0 + ((p.dir > 0 ? b.lo : b.hi) - p.from) / p.k;
        const z = p.s0 + ((p.dir > 0 ? b.hi : b.lo) - p.from) / p.k;
        if (z >= s && a <= p.s1 && z >= p.s0 && a - GAP < limit) {
          v.blocker = 'tram/' + b.id;
          limit = Math.max(s, a - GAP);
        }
      }
      if (p.node == null || p.s1 < s || p.s1 > Math.min(s + 45, limit)) continue;
      if (!p.facing && !p.trailing && this.graph.nodeKind[p.node] !== 'crossing') continue;
      let lock = this.locks.get(p.node);
      if (!lock) {
        const sw = p.facing || p.trailing, leg = p.facing ? p.leg : p.exit;
        const prior = this.settings.get(p.node);
        const until = sw && prior !== leg ? this.j.clock + MOVE : this.j.clock;
        this.settings.set(p.node, leg);
        lock = { id: v.id, release: p.s1 + v.length + RELEASE, until };
        this.locks.set(p.node, lock);
      }
      if ((lock.id !== v.id || lock.until > this.j.clock) && p.s1 - GAP < limit) {
        v.blocker = 'lock/' + lock.id;
        limit = Math.max(s, p.s1 - GAP);
      }
    }
    return limit;
  }

  plan(active, dt) {
    for (const [node, l] of this.locks) {
      const v = active.get(l.id);
      if (!v || v.s > l.release) this.locks.delete(node);
    }
    const trams = [...active.values()].filter((v) => v.trip.route && !v.rest);
    trams.sort((a, b) => b.admitted - a.admitted || a.trip.first - b.trip.first || compare(a.id, b.id));
    this.prepare(trams);
    const present = trams.filter((v) => v.admitted);
    this.road.approach.fill(0);
    for (const v of present) v.limit = this.limits(v, dt);
    return present;
  }

  save() {
    const controllers = [];
    for (const [id, c] of this.j.ctl) {
      const state = {};
      for (const k of Object.keys(c.J)) if (!staticFields.has(k)) state[k] = c.J[k];
      controllers.push([id, state, c.rand.state(), c.since, c.walk]);
    }
    return { controllers, clock: this.j.clock, seen: this.j.seen, locks: this.locks, settings: this.settings, road: this.road.save() };
  }

  restore(data) {
    this.road.restore(data.road);
    this.locks = data.locks;
    this.settings = data.settings;
    this.j.clock = data.clock;
    this.j.seen = data.seen;
    for (const [id, state, seed, since, walk] of data.controllers) {
      const c = this.j.ctl.get(id);
      if (!(c?.J instanceof Junction)) throw Error('Unknown junction ' + id);
      Object.assign(c.J, state);
      Object.assign(c, { rand: rng(seed), since, walk });
      if (walk) this.j.walks.set(id, walk);
    }
  }
}
