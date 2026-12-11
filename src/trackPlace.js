// SPDX-License-Identifier: AGPL-3.0-or-later
// A tram's place on the city's track graph (#32; docs/decisions/2026-11-29-city-data-model.md §2): the edge it is on,
// the metres along it from the edge's first node and the way it runs, held with the piece of its route (src/graphRoute.js)
// it is on. Its route position `s` is a view, so what reads `s` reads it as before. While the tram drives, `s` is
// added up from the metres driven as before (#32): recomputed from the edge's metres it differed by ~1e-12 m, enough to
// flip a threshold a frame early and move whole runs (line 17 seeds 4 and 5). The place's metres match it to rounding.
//
// Driving on (`advance`) goes over the graph: at a node with a switch faced, the tram takes the leg the switch lies in.
// Where that is not the route's leg the tram stops at the switch's tip (`blocked`, counted as `wrong`): the game decides
// what follows (src/game.js, the wrong switch). A switch trailed through is pushed over to the leg the tram came by. The
// switches under the tram's body are held (a request waits until it has left them). Moving back retraces the route. A
// repositioning (`seek`: the start, a reset after a wrong switch) goes along the route without the graph's switches.
//
// Past the route's ends (the run-in and run-out the line file draws beyond its termini, `pathExt`, which its route
// pieces do not cover) the place has no edge: `edge` is null and `s` runs on.

export class TrackPlace {
  // `route`: GraphRoute; `s`: where it starts; `length`: the tram's (m), for the switches it holds; `locking`: its route
  // requests hold the switches for it until it has passed them (#35: the city's trams and the free ride; trackGraph.js
  // Switch.request), else they hold nothing (the line game)
  constructor(route, s = 0, length = 0, locking = false) {
    this.route = route;
    this.length = length;
    this.locks = locking ? new Set() : null; // the switches its requests hold
    this.log = { passed: 0, onRoute: 0, wrong: 0 }; // facing switches driven over: in the leg the route asked for, not
    this.blocked = null;  // the route's piece (its index) ending at a switch set against it, while the tram stands at its tip
    this.held = [];       // [switch, s of its node]: the switches under the tram
    this.seek(s);
  }

  get edge() { return this.beyond ? null : this.route.pieces[this.i].edge; }
  get dir() { return this.route.pieces[this.i].dir; }
  get s() { return this._s; }

  _sync() {
    const p = this.route.pieces[this.i];
    if (this.beyond) this._s = (this.beyond < 0 ? p.s0 : p.s1) + this.beyond;
    else this._s = p.k ? p.s0 + (this.off - p.from) / p.k : p.s0;
  }

  // to route position s along the route, past no switch (the place is put there)
  seek(s) {
    const R = this.route, P = R.pieces;
    this._release(true);
    this.unlock();
    this.blocked = null;
    this.i = R.index(s);
    const p = P[this.i];
    this.beyond = 0;
    if (s < p.s0) { this.beyond = s - p.s0; this.off = p.from; }
    else if (s > p.s1) { this.beyond = s - p.s1; this.off = p.to; }
    else this.off = p.from + (s - p.s0) * p.k;
    this._sync();
    return this._s;
  }

  // drive ds m (route metres) on: forward over the graph, back along the route. Returns s.
  advance(ds) {
    if (ds < 0) return this._back(-ds);
    const want = this._s + ds;
    const P = this.route.pieces, last = P.length - 1;
    while (ds > 0) {
      if (this.beyond < 0) { const t = Math.min(ds, -this.beyond); this.beyond += t; ds -= t; continue; }
      if (this.beyond > 0 || (this.i === last && this.off === P[last].to)) { this.beyond += ds; break; }
      const p = P[this.i], rem = p.k ? (p.to - this.off) / p.k : 0;
      if (ds < rem) { this.off += ds * p.k; break; }
      ds -= rem;
      this.off = p.to;
      if (this.i === last) { this.beyond = ds; break; }
      // the node at the piece's end: the switch faced decides, the one trailed is pushed over
      const sw = p.facing;
      if (sw) {
        if (sw.set !== p.leg) {
          if (this.blocked !== this.i) this.log.wrong++;
          this.blocked = this.i;
          break;
        }
        this.log.passed++;
        if (sw.lock === this) { sw.lock = null; this.locks.delete(sw); }
        this.log.onRoute++;
        this._hold(sw, p.s1);
      }
      if (p.trailing) { p.trailing.set = p.exit; this._hold(p.trailing, p.s1); }
      this.blocked = null;
      this.i++;
      this.off = P[this.i].from;
    }
    this._sync();
    if (this.blocked === null) this._s = want;
    this._release();
    return this._s;
  }

  _back(ds) {
    const want = this._s - ds;
    const P = this.route.pieces;
    while (ds > 0) {
      if (this.beyond > 0) { const t = Math.min(ds, this.beyond); this.beyond -= t; ds -= t; continue; }
      if (this.beyond < 0 || (this.i === 0 && this.off === P[0].from)) { this.beyond -= ds; break; }
      const p = P[this.i], rem = p.k ? (this.off - p.from) / p.k : 0;
      if (ds < rem) { this.off -= ds * p.k; break; }
      ds -= rem;
      this.off = p.from;
      if (this.i === 0) { this.beyond = -ds; break; }
      this.i--;
      this.off = P[this.i].to;
    }
    this.blocked = null;
    this._sync();
    this._s = want;
    this._release();
    return this._s;
  }

  // A route request: the route's leg asked of every switch it faces within `reach` m ahead. The route position of the
  // first one that stays against it (a tram over it), or null.
  requestAhead(reach) {
    const P = this.route.pieces;
    if (this.beyond) return null;
    for (let i = this.i; i < P.length - 1; i++) {
      const p = P[i];
      if (p.s1 - this._s > reach) break;
      if (p.facing && !p.facing.request(p.leg, this.locks ? this : null)) return p.s1;
    }
    return null;
  }

  // let go of the switches its requests hold further than `reach` m ahead (a tram came between it and them, #1195:
  // src/cityTrams.js; they were asked for within `within` m)
  unlockBeyond(reach, within) {
    if (!this.locks?.size || this.beyond) return;
    const P = this.route.pieces;
    for (let i = this.i; i < P.length - 1; i++) {
      const p = P[i], d = p.s1 - this._s;
      if (d > within) break;
      if (d > reach && p.facing?.lock === this) { p.facing.lock = null; this.locks.delete(p.facing); }
    }
  }

  // let go of the switches its requests hold (a place left, a repositioning)
  unlock() {
    if (!this.locks) return;
    for (const sw of this.locks) if (sw.lock === this) sw.lock = null;
    this.locks.clear();
  }

  _hold(sw, at) { sw.over++; this.held.push([sw, at]); }

  // let go of the switches the tram's rear has left (all of them: `all`)
  _release(all = false) {
    if (!this.held.length) return;
    this.held = this.held.filter(([sw, at]) => {
      const keep = !all && this._s - this.length <= at + 0.5 && this._s >= at - 0.5;
      if (!keep) sw.over--;
      return keep;
    });
  }
}
