// SPDX-License-Identifier: AGPL-3.0-or-later
// The facing switches' lamps in the city (#1252): every facing switch's indicator where the build placed it
// (data/city.placement.json `switches[].indicator`, tools/city_placement.py, #1057), hung over the track as the line
// game hangs its own (src/gameView.js), drawn within NEAR m of the tram and taken away past AWAY m as the tram heads
// are (src/cityDrive.js lookHeads). A speed switch shows its own signal at its frog in its place.
//
// What a lamp shows is the leg its switch lies in, named as the free ride names a switch's ways (src/freeRide.js
// nextSwitch: the way most in line straight, the others left or right of it). It blinks while the switch is locked
// for a tram, as the line game's (src/game.js _updateSwitches): from the tram's pantograph passing the contact (a
// radio switch: its front 8 m before the switch) until its rear has left it. In the city a tram's route request holds
// the switch (src/trackGraph.js Switch.lock) until its front passes; then the tram over it (`over`) holds it.

import * as THREE from 'three';
import { makeSwitchIndicator, makeSpeedSwitchSignal } from './models.js';
import { PANTO_FROM_FRONT } from './tram.js';

// m from the tram: a lamp drawn within NEAR, taken away past AWAY (its 0.62 m box is 3 px wide 200 m off at 1080p in
// the cab's 62 degrees; a depot's throat holds 40 lamps within 300 m)
const NEAR = 200, AWAY = 240;
const LEG_LOOK = 14;            // m along a leg for where it leads (src/freeRide.js LEG_LOOK)
const RADIO_LOCK = 8;           // m before a radio switch its lock starts (src/game.js _updateSwitches)
const BLINK = 2.5;              // phases a second of a locked lamp's blink (src/game.js)
const HOLDER_PIECES = 12;       // the holder's route pieces looked through for the switch it holds

// a lamp taken away: its own geometry and materials freed (the faces' textures are shared, src/models.js keptTexture)
const drop = (mesh) => mesh.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
const unit = (x, y) => { const l = Math.hypot(x, y) || 1; return [x / l, y / l]; };

export class CityLamps {
  // `records`: the placement's switches; `graph`: src/trackGraph.js; `z(edge, off)`: the track's height (NaN where not
  // known yet: the lamp waits for the next look); `radio()`: our tram's switches are set by radio (no contacts);
  // `ours()`: our tram's place
  constructor(records, graph, { z, radio = () => false, ours = () => null } = {}) {
    this.graph = graph;
    this.z = z;
    this.radio = radio;
    this.ours = ours;
    this.group = new THREE.Group();
    this.drawn = new Map(); // record id -> { rec, sw, mesh, names, back, shown }
    this.recs = [];
    for (const rec of records || []) {
      const sw = graph.switchAt(rec.trunk);
      if (!sw || !rec.indicator) continue;
      const at = graph.pointAlong(rec.at[0], 0, rec.at[1]);
      const p = graph.pointAlong(rec.indicator[0], 0, rec.indicator[1]);
      // (the contact's distance before the switch: a tram's pantograph passing it locks the switch)
      const c = rec.contact ? graph.pointAlong(rec.contact[0], 0, rec.contact[1]) : null;
      this.recs.push({ rec, sw, x: p[0], y: p[1], at, back: c ? Math.hypot(c[0] - at[0], c[1] - at[1]) : null });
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
    const g = this.graph, { rec, sw } = r, [e, m] = rec.indicator;
    // the track's heading at the lamp, the way the trams come to the switch
    const a = g.pointAlong(e, 0, Math.max(0, m - 1)), b = g.pointAlong(e, 0, m + 1);
    let [hx, hy] = unit(b[0] - a[0], b[1] - a[1]);
    if (hx * (r.at[0] - r.x) + hy * (r.at[1] - r.y) < 0) { hx = -hx; hy = -hy; }
    const names = this._names(sw);
    let x = r.x, y = r.y, ze = e, zm = m, lat = -0.4;
    if (rec.speed) {
      // (a speed switch: its signal beside the track at the frog, on the straight leg: src/gameView.js _speedSwitch)
      const straight = sw.legs.find((leg) => names.get(leg) === 'straight') ?? sw.legs[0], f = rec.speed.frog ?? 0;
      const p = g.pointAlong(straight >> 1, straight & 1, f);
      x = p[0]; y = p[1]; ze = straight >> 1; zm = (straight & 1) ? g.length[ze] - f : f; lat = -2.6;
    }
    const z = this.z(ze, zm);
    if (!Number.isFinite(z)) return null;
    const mesh = rec.speed ? makeSpeedSwitchSignal() : makeSwitchIndicator();
    // (hung over the track a little right of its middle, its face to the tram: src/gameView.js, src/platforms.js place)
    mesh.position.set(x - hy * lat, z, -(y + hx * lat));
    mesh.rotation.y = Math.atan2(-hx, hy);
    mesh.userData.lamp = rec.id;
    return { rec, sw, mesh, names, back: r.back, shown: null };
  }

  // each leg's name as the lamp shows it: the leg most in line 'straight', the others 'left' or 'right' of the way in
  _names(sw) {
    const g = this.graph, here = [g.nodeX[sw.node], g.nodeY[sw.node]];
    const t = sw.trunk, back = g.pointAlong(t >> 1, t & 1, 3);
    const [hx, hy] = unit(here[0] - back[0], here[1] - back[1]);
    const turn = (leg) => { const p = g.pointAlong(leg >> 1, leg & 1, LEG_LOOK), vx = p[0] - here[0], vy = p[1] - here[1]; return Math.atan2(hx * vy - hy * vx, hx * vx + hy * vy); };
    const a = sw.legs.map(turn), k = a.reduce((best, v, i) => (Math.abs(v) < Math.abs(a[best]) ? i : best), 0);
    return new Map(sw.legs.map((leg, i) => [leg, i === k ? 'straight' : a[i] > a[k] ? 'left' : 'right']));
  }

  // locked for a tram: one over it, or the tram whose request holds it past the contact (a radio switch: 8 m before)
  _locked(l) {
    const sw = l.sw;
    if (sw.over > 0) return true;
    const h = sw.lock;
    if (!h || !h.route) return false;
    const P = h.route.pieces;
    for (let i = h.i, n = 0; i < P.length && n < HOLDER_PIECES; i++, n++) {
      if (P[i].facing !== sw) continue;
      const d = P[i].s1 - h.s, radio = h === this.ours() && this.radio();
      return radio || l.back === null ? d < RADIO_LOCK : d < l.back - PANTO_FROM_FRONT;
    }
    return false;
  }

  // the lamps lit for their switches' legs (blinking while locked) at the game's clock
  update(clock) {
    const off = Math.floor(clock * BLINK) % 2 === 1;
    for (const l of this.drawn.values()) {
      const locked = this._locked(l), dir = l.names.get(l.sw.set) ?? 'straight';
      l.shown = { dir, locked };
      l.mesh.userData.set(dir, locked && off);
    }
  }

  // what each drawn lamp shows (for the page's test): [{ id, trunk, dir, locked, x, y }]
  list() {
    return [...this.drawn.values()].map((l) => ({ id: l.rec.id, trunk: l.rec.trunk, dir: l.shown?.dir ?? null, locked: !!l.shown?.locked,
      x: l.mesh.position.x, y: -l.mesh.position.z }));
  }
}
