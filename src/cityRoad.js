// SPDX-License-Identifier: AGPL-3.0-or-later
// One queue per signalled lane. Demand is synthetic, discharge and requests use the real shared controllers.
import { rng } from './random.js';
import { toLatLon } from './geo.js';

const SPACING = 6, MAX = 16;

export class CityRoad {
  constructor(service, junctions, seed) {
    this.random = rng(seed ^ 0x726f6164);
    const road = service.road, groups = new Map(), index = new Map(), stops = new Map(road.stops);
    for (const [ctl, { J }] of junctions.ctl) for (const g of J.groups) groups.set(g.id, { ctl, J });
    this.lanes = road.group.map(([lane, gi], i) => {
      const g = road.groups[gi];
      index.set(lane, i);
      return { ...groups.get(g), g };
    });
    this.counts = new Uint8Array(this.lanes.length);
    this.approach = new Uint8Array(this.lanes.length);
    this.shared = new Map();
    for (const [lane, a, b, edge, u, v] of road.rails) {
      const i = index.get(lane), stop = stops.get(lane);
      if (i == null || stop == null || a === b || u === v) continue;
      const dir = road.dir[lane];
      if (!this.shared.has(edge)) this.shared.set(edge, []);
      // Lanes use cm along a road, stop lines and rail offsets use mm.
      this.shared.get(edge).push({ i, dir, way: Math.sign(v - u) * dir,
        a: a / 100, b: b / 100, u: u / 1000, k: (v - u) / (10 * (b - a)), stop: stop / 1000 });
    }
    // A spectator can see signals even when no tram is close enough to make a call.
    this.cells = new Map();
    this.heads = [];
    const add = (key, ctl, g, kind, x, y) => {
      const [lat, lon] = toLatLon(x, y, service.origin).map((a) => Math.round(a * 1e5));
      const cell = Math.floor(lon / 1000) * 10000 + Math.floor(lat / 1000);
      if (!this.cells.has(cell)) this.cells.set(cell, []);
      this.cells.get(cell).push({ ctl, g, key, lon, lat });
      this.heads.push([key, lon, lat, kind]);
    };
    for (const h of junctions.heads) add(h.key, h.ctl, h.g, 'tram', h.x, h.y);
    for (const pole of service.poles) add(...pole);
  }

  eachHead(lon, lat, r, fn) {
    for (let x = Math.floor((lon - r / 0.72) / 1000); x <= Math.floor((lon + r / 0.72) / 1000); x++) {
      for (let y = Math.floor((lat - r / 1.11) / 1000); y <= Math.floor((lat + r / 1.11) / 1000); y++) {
        for (const h of this.cells.get(x * 10000 + y) || []) {
          if (((lon - h.lon) * 0.72) ** 2 + ((lat - h.lat) * 1.11) ** 2 <= r * r) fn(h);
        }
      }
    }
  }

  second(time) {
    const rate = time % 86400 < 18000 ? 0.025 : 0.12;
    for (let i = 0; i < this.lanes.length; i++) {
      const { J, g } = this.lanes[i];
      // Once a tram approaches, new cars can only join behind it. The bounded demand
      // model ends at the edge of the approach. Inserting them ahead can starve the tram.
      if (this.random() < rate && !this.approach[i] && this.counts[i] < MAX) this.counts[i]++;
      if (this.counts[i] && time % 2 === 0 && J.aspect(g) === 'green') this.counts[i]--;
    }
  }

  // A queue across a shared track is cleared by the same car phase as in the line game.
  limit(p, s, signals, limit) {
    for (const row of this.shared.get(p.edge) || []) {
      const n = this.counts[row.i];
      if (row.way !== p.dir) continue;
      const at = (x) => p.s0 + (row.u + (x - row.a) * row.k - p.from) / p.k;
      // The stop line can be on the next road. Never extrapolate the track projection
      // past this interval (a short crossing can span a long stretch of curved track).
      const front = at(Math.min(row.b, Math.max(row.a, row.stop)));
      const back = at(Math.min(row.b, Math.max(row.a, row.stop - row.dir * MAX * SPACING)));
      if (front > s && back < front && back <= Math.min(p.s1, s + 120)) this.approach[row.i] = 1;
      if (!n) continue;
      const tail = row.stop - row.dir * n * SPACING;
      const from = Math.max(row.a, Math.min(tail, row.stop)), to = Math.min(row.b, Math.max(tail, row.stop));
      if (from >= to) continue;
      const a = at(row.dir > 0 ? from : to), b = at(row.dir > 0 ? to : from);
      if (a > p.s1 || b < p.s0 || b <= s || a > Math.min(limit, s + 120)) continue;
      const { ctl, J, g } = this.lanes[row.i];
      const sig = signals.find((h) => h.ctl === ctl && h.s >= s && h.s - s <= 180);
      if (sig) J.flush(sig.g, g);
      limit = Math.min(limit, Math.max(s, a - 2));
    }
    return limit;
  }

  save() { return { counts: this.counts, approach: this.approach, seed: this.random.state() }; }
  restore(data) {
    this.counts = data.counts;
    this.approach.set(data.approach || []);
    this.random = rng(data.seed);
  }
}
