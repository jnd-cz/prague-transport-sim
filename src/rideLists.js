// SPDX-License-Identifier: AGPL-3.0-or-later
// What the free ride meets along its route (#715, #32): the stops and the tram signals of the city's placement
// (data/city.placement.json, read along the route by src/placementAlong.js as a line's are, src/cityLists.js), and the
// speed the track allows, by the game's own rules (src/speedRules.js with the facts of data/truth.json, src/route.js
// _designSpeed): a curve's by its radius, a switch faced or trailed, a crossing. Made again with the route.
//
// Not here: a posted speed (the city's placement has none yet, `speeds`), the cant's credit in a curve, the loops' and
// the places' rules; a signal's aspect (no junction controller runs on this page yet, #33).
import { PlacementAlong } from './placementAlong.js';
import { trackworkStretches } from './speedRules.js';
import { SMALL_RADIUS } from './speedSigns.js';

const CURVE_AHEAD = 5; // m before a curve its speed holds from (src/route.js)
const BEHIND = 60;     // m behind the tram's front the limits are kept for (its length and a little)

export class RideLists {
  // `ride`: src/freeRide.js FreeRide; `placement`: data/city.placement.json; `facts`: speedRules.speedFacts(truth)
  constructor(ride, placement, facts) {
    if (placement.graph !== ride.graph.build) throw new Error(`data/city.placement.json is of graph build ${placement.graph}, data/city.graph.json is ${ride.graph.build}: tools/rebuild.py's city phase`);
    Object.assign(this, { ride, placement, facts, made: -1, stops: [], signals: [], from: 0, limit: new Float32Array(0) });
    this.refresh();
  }

  // made again where the ride's route was (src/freeRide.js `made`); true when it was
  refresh() {
    const R = this.ride;
    if (this.made === R.made) return false;
    this.made = R.made;
    const along = new PlacementAlong(R.route);
    this.stops = along.stops(this.placement.stops).map((st) => ({ ...st, target: st.sign ?? st.s }));
    this.signals = along.signals(this.placement.signals);
    // the limits, a metre each from BEHIND m behind the front to the route's end
    const F = this.facts, a = Math.max(0, Math.floor(R.s - BEHIND)), n = Math.max(1, Math.ceil(R.route.length) - a + 1);
    const curve = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      // (the build's stretch of a curve's speed where the data has them, tools/edge_drive.py; else the rule on the radius)
      if (R.speeds) { curve[i] = R.curveSpeedOf(a + i) ?? F.general; continue; }
      const r = R.radiusOf(a + i);
      curve[i] = Math.min(F.general, r < SMALL_RADIUS ? F.smallRadius : Math.max(F.smallRadius, Math.floor(Math.sqrt(F.curveAccel * r) * 3.6)));
    }
    const limit = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      let v = F.general;
      for (let j = Math.max(0, i - F.past); j <= Math.min(n - 1, i + CURVE_AHEAD); j++) v = Math.min(v, curve[j]);
      limit[i] = v;
    }
    const at = (s) => { const p = R.at(s); return { x: p[0], y: p[1] }; };
    this.switches = R.route.facing(at);
    // (each facing switch's overhead contact, indicator and turn where the build placed them: data/city.placement.json
    // `switches`, tools/city_placement.py, #1057; the free ride works the switch at its contact, src/cityDrive.js)
    const built = along.switches(this.placement.switches || []);
    for (const w of this.switches) {
      const b = built.find((x) => Math.abs(x.s - w.s) < 1);
      if (b) Object.assign(w, { contact: b.contact, indicator: b.indicator, turn: b.turn ?? null });
    }
    this.trackwork = R.route.trackwork(at);
    for (const e of trackworkStretches(this.switches, this.trackwork, F)) {
      for (let m = Math.max(a, Math.floor(e.from)); m <= Math.min(a + n - 1, Math.floor(e.to)); m++) limit[m - a] = Math.min(limit[m - a], e.v);
    }
    this.from = a;
    this.limit = limit;
    return true;
  }

  // km/h at route position s
  limitAt(s) { return this.limit[Math.max(0, Math.min(this.limit.length - 1, Math.floor(s) - this.from))]; }

  // the next lower limit within `reach` m ahead of s: { v, dist }, or null
  lowerAhead(s, reach = 300) {
    const now = this.limitAt(s);
    for (let d = 1; d <= reach; d++) { const v = this.limitAt(s + d); if (v < now) return { v, dist: d }; if (Math.floor(s + d) - this.from >= this.limit.length - 1) break; }
    return null;
  }

  // the next stop whose stop point lies ahead of s (the front may stand `slack` m past it): its record, or null
  nextStop(s, slack = 3) { return this.stops.find((st) => st.target >= s - slack) || null; }
  nextSignal(s) { return this.signals.find((g) => g.s >= s) || null; }
}
