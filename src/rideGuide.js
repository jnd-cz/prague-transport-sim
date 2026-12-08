// SPDX-License-Identifier: AGPL-3.0-or-later
// The free ride's navigation help (#1146): the way to the end stop the menu named (src/ridePlan.js PlayerWays, the
// shortest a one-ended tram may drive), followed as the tram drives. The player sets the switches (Tab, the switch
// iron, the contact in the wire); the guide says the leg each facing switch on the way must lie in (src/rideGame.js
// gives it to the desk's chips and the minimap), and where the tram leaves the way it finds a new one from there.
// Pure: no DOM.
import { endKey } from './trackGraph.js';

const ARRIVE = 15;  // m before the end stop's stop point (or past it) the tram has arrived
const AHEAD = 8;    // pieces of the way looked through for the tram's edge after it left the one it was on
const COARSE = 10;  // m between the points of the way drawn on the minimap

export class RideGuide {
  // `ride`: src/freeRide.js FreeRide; `ways`: PlayerWays; `goals`: the end stop's platforms (cityPlatforms); `name`: its name
  constructor(ride, ways, goals, name) {
    Object.assign(this, { ride, ways, goals, name, way: null, k: 0, made: 0, why: null, arrived: false, plans: 0, tried: null, coarse: null });
    this.plan();
  }

  // where the tram's front is: { edge, dir, off }
  here() {
    const R = this.ride, p = R.route.pieces[R.route.index(R.s)];
    const [edge, off] = R._on(R.s);
    return { edge, dir: p.dir, off };
  }

  // a new way from where the tram is; false where there is none (`why`)
  plan() {
    const at = this.here(), r = this.ways.to(at, this.goals);
    this.tried = `${at.edge}:${at.dir}`;
    this.plans++;
    this.made++;
    if (r.why) { this.way = null; this.why = r.why; this.coarse = null; return false; }
    this.way = r;
    this.why = null;
    this.k = 0;
    const g = this.ride.graph, c = [];
    for (const [e, d, a, b] of r.pieces) {
      const n = Math.max(1, Math.ceil(Math.abs(b - a) / COARSE));
      for (let i = 0; i <= n; i++) c.push(g.pointAlong(e, 0, a + (b - a) * i / n));
    }
    this.coarse = c;
    return true;
  }

  // after each step: 'arrived', 'new' (the tram left the way and a new one was found), 'lost' (left it, none found) or null
  update() {
    if (this.arrived) return null;
    const at = this.here();
    if (!this.way) {
      // (no way from where it was: tried again on each edge the tram enters)
      if (`${at.edge}:${at.dir}` === this.tried) return null;
      return this.plan() ? 'new' : null;
    }
    const P = this.way.pieces, on = (j) => P[j][0] === at.edge && P[j][1] === at.dir;
    if (!on(this.k)) {
      let j = this.k + 1;
      while (j < P.length && j <= this.k + AHEAD && !on(j)) j++;
      if (j < P.length && j <= this.k + AHEAD) this.k = j;
      else return this.plan() ? 'new' : 'lost';
    }
    if (this.left <= ARRIVE) { this.arrived = true; this.made++; return 'arrived'; }
    return null;
  }

  // m along the way from the tram's front to the end stop's stop point
  get left() {
    if (!this.way) return Infinity;
    const P = this.way.pieces, p = P[this.k], { off } = this.here();
    let m = (p[3] - off) * p[1];
    for (let j = this.k + 1; j < P.length; j++) m += Math.abs(P[j][3] - P[j][2]);
    return m;
  }

  // the leg (an end key) the way takes from the switch faced from end key `trunk`, or null where the way does not face it
  need(trunk) {
    if (!this.way || this.arrived) return null;
    const P = this.way.pieces;
    for (let j = this.k; j < P.length - 1; j++) if (endKey(P[j][0], P[j][1] > 0 ? 1 : 0) === trunk) return endKey(P[j + 1][0], P[j + 1][1] > 0 ? 0 : 1);
    return null;
  }
}
