// SPDX-License-Identifier: AGPL-3.0-or-later
// What the free ride meets along its route (#715, #32): the stops and the tram signals of the city's placement
// (data/city.placement.json, read along the route by src/placementAlong.js as a line's are, src/cityLists.js), and the
// speed the track allows: the build's limits per edge and direction (data/city.limits.json, tools/edge_limits.py,
// #1056) read along the route as a line's are (src/edgeLimits.js): the curves with their cant, the posted speeds, the
// switches faced or trailed, the crossings, the loops and the places' rules. Made again with the route.
//
// Not here: a signal's aspect, which is its junction's (src/cityJunctions.js, #1195).
import { PlacementAlong } from './placementAlong.js';
import { checkLimits, limitsAlong } from './edgeLimits.js';
import { T3 } from './tram.js';
import { lampNames } from './freeRide.js';

export class RideLists {
  // `ride`: src/freeRide.js FreeRide; `placement`: data/city.placement.json; `facts`: speedRules.speedFacts(truth);
  // `limits`: data/city.limits.json
  constructor(ride, placement, facts, limits) {
    if (placement.graph !== ride.graph.build) throw new Error(`data/city.placement.json is of graph build ${placement.graph}, data/city.graph.json is ${ride.graph.build}: tools/rebuild.py's city phase`);
    checkLimits(limits, ride.graph.build);
    Object.assign(this, { ride, placement, facts, limits, made: -1, stops: [], signals: [], lim: null, end: 0 });
    ride.lampShows = new Map((placement.switches || []).filter((r) => r.lampShows).map((r) => [r.trunk, r.lampShows]));
    this.refresh();
  }

  // made again where the ride's route was (src/freeRide.js `made`); true when it was
  refresh() {
    const R = this.ride;
    if (this.made === R.made) return false;
    this.made = R.made;
    const along = new PlacementAlong(R.route, { passes: true }); // (a run's trips pass the same stops again, #1285)
    this.stops = along.stops(this.placement.stops).map((st) => ({ ...st, target: st.sign ?? st.s }));
    this.signals = along.signals(this.placement.signals);
    this.crossings = along.crossings(this.placement.crossings || []); // pedestrian crossings, where the rails ice over
    // the limits along the route, a metre each (under the car's top speed)
    this.lim = limitsAlong(this.limits, R.route.pieces, R.route.length, { top: T3.vMax * 3.6 });
    // (and as a driver with time in hand takes them: the autopilot's, src/game.js gentleLimits)
    this.gentle = limitsAlong(this.limits, R.route.pieces, R.route.length, { top: T3.vMax * 3.6, gentle: true });
    this.end = Math.ceil(R.route.length);
    this.limit = this.lim.values; // (the 5 m bins, each its lowest: the panel's and the tests' view)
    // (the frogs the axles sound over and the switches' contacts; their speeds are in the build's limits)
    const at = (s) => { const p = R.at(s); return { x: p[0], y: p[1] }; };
    this.switches = R.route.facing(at);
    // (each facing switch's overhead contact, indicator and turn where the build placed them: data/city.placement.json
    // `switches`, tools/city_placement.py, #1057; the free ride works the switch at its contact, src/cityDrive.js)
    const built = along.switches(this.placement.switches || []);
    for (const w of this.switches) {
      const b = built.find((x) => Math.abs(x.s - w.s) < 1);
      if (b) Object.assign(w, { contact: b.contact, indicator: b.indicator, turn: b.turn ?? null, speed: b.speed ?? null });
      // The tip and the actual contact must agree on which leg is straight. For a left/right lamp
      // the indication alone says nothing about the wiring, so keep the contact's geometric rule.
      const p = R.route.pieces[w.pieces[0]], shows = R.lampShows.get(p.exit);
      if (shows === 'other' || shows === 'rule') w.routeDiverging = lampNames(R.graph, p.facing, shows).get(p.leg) !== 'straight';
    }
    this.trackwork = R.route.trackwork(at);
    return true;
  }

  // km/h at route position s
  limitAt(s) { return this.lim.at(s); }

  // the next lower limit within `reach` m ahead of s: { v, dist }, or null
  lowerAhead(s, reach = 300) {
    const now = this.limitAt(s);
    for (let d = 1; d <= reach && s + d <= this.end; d++) { const v = this.limitAt(s + d); if (v < now) return { v, dist: d }; }
    return null;
  }

  // the next stop whose stop point lies ahead of s (the front may stand `slack` m past it): its record, or null
  nextStop(s, slack = 3) { return this.stops.find((st) => st.target >= s - slack) || null; }
  nextSignal(s) { return this.signals.find((g) => g.s >= s) || null; }
}
