// SPDX-License-Identifier: AGPL-3.0-or-later
// The facing switches' lamps in the city (#1252): every facing switch's lamp where the build hung it
// (data/city.placement.json `switches[].lamp`, tools/city_placement.py hang_lamps: past the switch beside the track on
// the closest free support right of its ways, else from the wire beside it; null: none, the track in a hall or no
// room; a file built before it: `indicator`, over the track before the switch as the line
// game hangs its own, src/gameView.js), drawn within NEAR m of the tram and taken away past AWAY m as the tram heads are
// (src/cityDrive.js lookHeads). A speed switch shows its own signal at its frog. A switch's number (`number`, OSM's
// ref) on a plate under its lamp, as on the street (src/models.js makeSwitchIndicator).
//
// What a lamp shows is the leg its switch lies in, named as the free ride names a switch's ways (src/freeRide.js
// nextSwitch: the way most in line straight, the others left or right of it). A switch moving to another leg shows
// the middle dot for MOVE s first (the maintainer, #1252). It blinks while the switch is locked for a tram: from the
// tram's front RECEIVER m before it, where the radio's receiver hears the tram (the maintainer, #1252: 6 to 10 m),
// until its rear has left it. In the city a tram's route request holds the switch (src/trackGraph.js Switch.lock)
// until its front passes; then the tram over it (`over`) holds it.

import * as THREE from 'three';
import { makeSwitchIndicator, makeSpeedSwitchSignal } from './models.js';

// m from the tram: a lamp drawn within NEAR, taken away past AWAY (its 0.62 m box is 3 px wide 200 m off at 1080p in
// the cab's 62 degrees; a depot's throat holds 40 lamps within 300 m)
const NEAR = 200, AWAY = 240;
const LEG_LOOK = 14;            // m along a leg for where it leads (src/freeRide.js LEG_LOOK)
const RECEIVER = 8;             // m before the switch the tram's front is when the receiver locks it
const MOVE = 0.5;               // s a switch takes to move to another leg, its lamp showing the middle dot
const ON_SUPPORT = 4.5;         // m over the track a lamp beside it hangs (the wire's: 6.15, src/models.js)
const FACE_FROM = 15;           // m before the switch the point a lamp beside the track faces
const BLINK = 2.5;              // phases a second of a locked lamp's blink (src/game.js)
const HOLDER_PIECES = 12;       // the holder's route pieces looked through for the switch it holds

// a lamp taken away: its own geometry and materials freed (the faces' textures are shared, src/models.js keptTexture)
const drop = (mesh) => mesh.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
const unit = (x, y) => { const l = Math.hypot(x, y) || 1; return [x / l, y / l]; };

export class CityLamps {
  // `records`: the placement's switches; `graph`: src/trackGraph.js; `z(edge, off)`: the track's height (NaN where not
  // known yet: the lamp waits for the next look)
  constructor(records, graph, { z } = {}) {
    this.graph = graph;
    this.z = z;
    this.group = new THREE.Group();
    this.drawn = new Map(); // record id -> { rec, sw, mesh, names, leg, moving, shown }
    this.recs = [];
    for (const rec of records || []) {
      const sw = graph.switchAt(rec.trunk);
      // (none: worked by hand, the maintainer's answer, or in a hall, `lamp` null)
      if (!sw || rec.lamp === null || !(rec.lamp || rec.indicator) || rec.lampShows === 'none') continue;
      const at = graph.pointAlong(rec.at[0], 0, rec.at[1]);
      // (mount: 0 a pole, 1 a wall, 2 the wire past the switch, beside the track; -1 the wire over the track before it,
      // a file of before)
      const p = rec.lamp ?? graph.pointAlong(rec.indicator[0], 0, rec.indicator[1]);
      this.recs.push({ rec, sw, x: p[0], y: p[1], at, mount: rec.lamp ? rec.lamp[2] : -1 });
    }
  }

  // the lamps within NEAR m of (x, y) made, those past AWAY m taken away
  look(x, y) {
    for (const r of this.recs) {
      const d = Math.hypot(r.x - x, r.y - y), id = r.rec.id, have = this.drawn.get(id);
      if (have && d > AWAY) { this.group.remove(have.mesh); drop(have.mesh); this.drawn.delete(id); }
      if (have || d > NEAR) continue;
      const made = this._make(r);
      if (made) { this.group.add(made.mesh); this.drawn.set(id, made); }
    }
  }

  _make(r) {
    const g = this.graph, { rec, sw } = r, t = sw.trunk;
    // the way the trams come to the switch; a lamp beside the track faces a point FACE_FROM m before it
    const b = g.pointAlong(t >> 1, t & 1, FACE_FROM);
    let [hx, hy] = unit(r.at[0] - b[0], r.at[1] - b[1]);
    const side = !rec.speed && (r.mount === 0 || r.mount === 1);
    if (!rec.speed && r.mount >= 0) [hx, hy] = unit(r.x - b[0], r.y - b[1]);
    const names = this._names(sw, rec.lampShows);
    let x = r.x, y = r.y, ze = rec.at[0], zm = rec.at[1], lat = r.mount === -1 ? -0.4 : 0;
    if (r.mount === -1) [ze, zm] = rec.indicator;
    if (rec.speed) {
      // (a speed switch: its signal beside the track at the frog, on the straight leg: src/gameView.js _speedSwitch)
      const straight = sw.legs.find((leg) => names.get(leg) === 'straight') ?? sw.legs[0], f = rec.speed.frog ?? 0;
      const p = g.pointAlong(straight >> 1, straight & 1, f);
      x = p[0]; y = p[1]; ze = straight >> 1; zm = (straight & 1) ? g.length[ze] - f : f; lat = -2.6;
    }
    const z = this.z(ze, zm);
    if (!Number.isFinite(z)) return null;
    // (its number on a plate under it, where OSM has one: data/city.placement.json `number`)
    const number = rec.number ?? null;
    const mesh = rec.speed ? makeSpeedSwitchSignal() : side ? makeSwitchIndicator({ y: ON_SUPPORT, hang: false, number }) : makeSwitchIndicator({ number });
    // (its face to the tram; one of before hung over the track a little right of its middle: src/gameView.js)
    mesh.position.set(x - hy * lat, z, -(y + hx * lat));
    mesh.rotation.y = Math.atan2(-hx, hy);
    mesh.userData.lamp = rec.id;
    return { rec, sw, mesh, names, leg: sw.set, moving: 0, shown: null };
  }

  // each leg's name as the lamp shows it: the leg most in line 'straight', the others 'left' or 'right' of the way in;
  // where the maintainer answered (data/truth.json switchLamps, `shows`): 'sides' left and right with no straight,
  // 'other' the other of two legs straight
  _names(sw, shows) {
    const g = this.graph, here = [g.nodeX[sw.node], g.nodeY[sw.node]];
    const t = sw.trunk, back = g.pointAlong(t >> 1, t & 1, 3);
    const [hx, hy] = unit(here[0] - back[0], here[1] - back[1]);
    const turn = (leg) => { const p = g.pointAlong(leg >> 1, leg & 1, LEG_LOOK), vx = p[0] - here[0], vy = p[1] - here[1]; return Math.atan2(hx * vy - hy * vx, hx * vx + hy * vy); };
    const a = sw.legs.map(turn);
    let k = a.reduce((best, v, i) => (Math.abs(v) < Math.abs(a[best]) ? i : best), 0);
    if (a.length === 2 && shows === 'sides') return new Map(sw.legs.map((leg, i) => [leg, a[i] > a[1 - i] ? 'left' : 'right']));
    if (a.length === 2 && shows === 'other') k = 1 - k;
    return new Map(sw.legs.map((leg, i) => [leg, i === k ? 'straight' : a[i] > a[k] ? 'left' : 'right']));
  }

  // locked for a tram: one over it, or the tram whose request holds it with its front within RECEIVER m
  _locked(l) {
    const sw = l.sw;
    if (sw.over > 0) return true;
    const h = sw.lock;
    if (!h || !h.route) return false;
    const P = h.route.pieces;
    for (let i = h.i, n = 0; i < P.length && n < HOLDER_PIECES; i++, n++) {
      if (P[i].facing !== sw) continue;
      return P[i].s1 - h.s < RECEIVER;
    }
    return false;
  }

  // the lamps lit for their switches' legs at the game's clock: the middle dot for MOVE s once the switch has moved to
  // another leg, then that leg's, blinking while locked
  // (`numbers`: a speed switch's number by trunk while our tram is in its circuits, registered: src/rideGame.js speedNumbers)
  update(clock, numbers = null) {
    const off = Math.floor(clock * BLINK) % 2 === 1;
    for (const l of this.drawn.values()) {
      if (l.sw.set !== l.leg) { l.leg = l.sw.set; l.moving = clock + MOVE; }
      if (l.moving && clock >= l.moving) l.moving = 0;
      const locked = this._locked(l), dir = l.moving ? 'undetermined' : l.names.get(l.leg) ?? 'straight';
      l.shown = { dir, locked };
      const blank = l.moving ? !!l.rec.speed : locked && off; // (a speed switch's chevrons: dark meanwhile)
      // (its number blinks with the dart)
      l.shown.number = l.rec.speed && !blank ? numbers?.get(l.rec.trunk) ?? null : null;
      l.mesh.userData.set(dir, blank, l.shown.number);
    }
  }

  // what each drawn lamp shows (for the page's test): [{ id, trunk, dir, locked, number, x, y }]
  list() {
    return [...this.drawn.values()].map((l) => ({ id: l.rec.id, trunk: l.rec.trunk, dir: l.shown?.dir ?? null, locked: !!l.shown?.locked, number: l.shown?.number ?? null,
      x: l.mesh.position.x, y: -l.mesh.position.z }));
  }
}
