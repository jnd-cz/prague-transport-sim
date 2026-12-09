// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's trams round the player on the free ride's page (#35): every vehicle of the day has a place by the
// timetable (src/cityRuns.js Fleet.where); the ones within NEAR m of the player are on the graph's edges, each a
// src/trackPlace.js place driven on to where the timetable has it: it asks the switches it faces within REQUEST m for
// its route's leg, which then hold for it until it has passed them (src/trackGraph.js Switch.request's lock, as an
// interlocking holds a route), and the ones under it; it waits at one another tram or the player holds (`behind`, m).
// Drawn as the game's T3 with its line and run.
//
// Each a single car or a pair as the facts say (src/cityRuns.js `cars`), standing at a terminus where the Fleet queues it.
//
// Not yet: they do not see each other or the player (no following, no signals; src/traffic.js has the line game's), and
// a reversal is a jump to the other end of the tram's way (a bidirectional tram's cab, a backing move).
import { TrackPlace } from './trackPlace.js';
import { makeT3, placeConsist } from './models.js';
import { REQUEST } from './freeRide.js';

export const NEAR = 800;  // m round the player the trams drive on the graph and are drawn
const LEAVE = 900;        // m at which a near one goes back to the timetable alone
const LOOK = 0.5;         // s between the checks which are near

export class CityTrams {
  // `fleet`: src/cityRuns.js Fleet; `graph`: TrackGraph; `z(edge, off)`: the top of rail there; `world`: the scene's
  // group the models go in; `length(cars)`: a tram's of that many cars (m)
  constructor(fleet, graph, z, world, length) {
    Object.assign(this, { fleet, graph, z, world, length });
    this.near = new Map();   // vehicle -> { place, R, move, model, behind }
    this.models = new Map(); // vehicle -> its model, kept while it is away
    this.looked = -Infinity;
    this.count = 0;          // vehicles on the way at the last look
  }

  // one step at timetable time t (s of the service day), the player's front at (x, y)
  step(t, x, y) {
    if (t - this.looked >= LOOK || t < this.looked) {
      this.looked = t;
      const on = this.fleet.at(t);
      this.count = on.length;
      for (const v of on) {
        if (this.near.has(v)) continue;
        const w = this.fleet.where(v, t);
        if (w && this._dist(w.R, w.s, x, y) < NEAR) this._add(v, w);
      }
    }
    for (const [v, n] of this.near) {
      const w = this.fleet.where(v, t);
      if (!w || this._dist(n.R, n.place.s, x, y) > LEAVE) { this._drop(v, n); continue; }
      if (w.R !== n.R || w.move !== n.move) { // (the next move: another way, a reversal)
        n.place._release(true);
        n.place.unlock();
        Object.assign(n, { place: new TrackPlace(w.R, w.s, this.length(v.cars ?? 1), true), R: w.R, move: w.move, behind: 0 });
        continue;
      }
      n.place.requestAhead(REQUEST);
      if (w.s > n.place.s) n.place.advance(w.s - n.place.s);
      n.behind = Math.max(0, w.s - n.place.s);
    }
  }

  _add(v, w) {
    let model = this.models.get(v);
    if (!model) {
      const trip = v.trips[0];
      model = makeT3({ line: v.line, cars: v.cars ?? 1, run: `${v.digit ?? ''}${String(v.run).padStart(2, '0')}`, dest: trip.head || null });
      model.userData.vehicle = v;
      this.models.set(v, model);
    }
    this.world.add(model);
    this.near.set(v, { place: new TrackPlace(w.R, w.s, this.length(v.cars ?? 1), true), R: w.R, move: w.move, model, behind: 0 });
  }

  _drop(v, n) {
    n.place._release(true);
    n.place.unlock();
    this.world.remove(n.model);
    this.near.delete(v);
  }

  _at(R, q) {
    const s = Math.max(0, Math.min(R.length, q)), p = R.pieces[R.index(s)], off = p.from + (s - p.s0) * p.k;
    const [x, y] = this.graph.pointAlong(p.edge, 0, off);
    return [x, y, this.z(p.edge, off), 0];
  }

  _dist(R, s, x, y) { const p = this._at(R, s); return Math.hypot(p[0] - x, p[1] - y); }

  // the near ones' models where their places are (each frame)
  pose() {
    for (const n of this.near.values()) placeConsist(n.model, n.place.s, (q) => this._at(n.R, q));
  }
}
