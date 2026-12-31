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
// tram's front passing the switch's receiver until its rear has left the frog (src/switchRadio.js, #1254): a tram's
// route request holds it (src/trackGraph.js Switch.lock) from the receiver on, and the tram over it (`over`) to its frog.
//
// Where tracks join at the fork's very node the graph has a switch for each way in and the street one set of points:
// one lamp (`lampOf`, tools/city_placement.py hang_lamps; Vinice's 639 hung twice, only one blinking, #1607). It shows
// the way in a tram holds, else the one that moved last.

import * as THREE from 'three';
import { makeSwitchIndicator, makeSpeedSwitchSignal, disposeModel, onePiece } from './models.js';
import { settle, still } from './settle.js';
import { MOVE } from './switchRadio.js';
import { lampNames } from './freeRide.js';

// m from the tram: a lamp drawn within NEAR, taken away past AWAY (its 0.62 m box is 3 px wide 200 m off at 1080p in
// the cab's 62 degrees; a depot's throat holds 40 lamps within 300 m)
const NEAR = 200, AWAY = 240;
const ON_SUPPORT = 4.5;         // m over the track a lamp beside it hangs (the wire's: 6.15, src/models.js)
const ON_WIRE = 6.15;           // m over the track one hung from the wire has its box at most (src/models.js), and
const UNDER_ROPE = 0.45;        // m under the rope it hangs from
const FACE_FROM = 15;           // m before the switch the point a lamp beside the track faces
const BLINK = 2.5;              // phases a second of a locked lamp's blink (src/game.js)

// a lamp taken away: its own geometry and materials freed (the faces' textures are shared, src/models.js keptTexture)
const drop = disposeModel;
const unit = (x, y) => { const l = Math.hypot(x, y) || 1; return [x / l, y / l]; };

export class CityLamps {
  // `records`: the placement's switches; `graph`: src/trackGraph.js; `z(edge, off)`: the track's height (NaN where not
  // known yet: the lamp waits for the next look); `rope(x, y)`: the height of the rope drawn there
  // (src/tileObjects.js ropeOver)
  constructor(records, graph, { z, rope = () => null } = {}) {
    this.graph = graph;
    this.z = z;
    this.rope = rope;
    this.group = still(new THREE.Group());
    this.drawn = new Map(); // record id -> { rec, sw, mesh, names, leg, moving, shown }
    this.recs = [];
    this.joined = new Map(); // a lamp's trunk -> the switches of the other ways in it stands for: [{ sw, shows }]
    for (const rec of records || []) {
      const sw = graph.switchAt(rec.trunk);
      if (sw && rec.lampOf !== undefined) {
        if (!this.joined.has(rec.lampOf)) this.joined.set(rec.lampOf, []);
        this.joined.get(rec.lampOf).push({ sw, shows: rec.lampShows });
        continue;
      }
      // (none: worked by hand, the maintainer's answer, or in a hall, `lamp` null)
      if (!sw || rec.lamp === null || !(rec.lamp || rec.indicator) || rec.lampShows === 'none') continue;
      const at = graph.pointAlong(rec.at[0], 0, rec.at[1]);
      // (mount: 0 a pole, 1 a wall, 2 the wire past the switch, beside the track; -1 the wire over the track before it,
      // a file of before)
      const p = rec.lamp ?? graph.pointAlong(rec.indicator[0], 0, rec.indicator[1]);
      // A three-way fork can represent two switches. They share the route and lock, but
      // each has its own support, face and single-letter plate (maintainer, #1252).
      const pair = rec.secondLamp && rec.secondNumber;
      this.recs.push({ rec, sw, x: p[0], y: p[1], at, mount: rec.lamp ? rec.lamp[2] : -1, turn: pair ? 'right' : null });
      if (pair) {
        const [x, y, mount] = rec.secondLamp;
        const left = { ...rec, id: rec.id + ':L', lamp: rec.secondLamp, number: rec.secondNumber };
        this.recs.push({ rec: left, sw, x, y, at, mount, turn: 'left' });
      }
    }
  }

  // the lamps within NEAR m of (x, y) made, those past AWAY m taken away
  look(x, y) {
    for (const r of this.recs) {
      const d = Math.hypot(r.x - x, r.y - y), id = r.rec.id, have = this.drawn.get(id);
      // (one hung before its tile was held: again, from the rope the tile draws)
      const again = have?.ropeless && this.rope(have.mesh.position.x, -have.mesh.position.z) !== undefined;
      if (have && (d > AWAY || again)) { this.group.remove(have.mesh); drop(have.mesh); this.drawn.delete(id); }
      if (have && !again || d > NEAR) continue;
      const made = this._make(r);
      if (made) { onePiece(made.mesh); this.group.add(settle(made.mesh)); this.drawn.set(id, made); }
    }
  }

  _make(r) {
    const g = this.graph, { rec, sw } = r, t = sw.trunk;
    // the way the trams come to the switch; a lamp beside the track faces a point FACE_FROM m before it, back over a
    // short trunk the build's (`lampFaces`: tools/city_placement.py face_point; a lamp hung beside another faces the
    // first switch's way in, #1252)
    const b = rec.lampFaces ?? g.pointAlong(t >> 1, t & 1, FACE_FROM);
    let [hx, hy] = unit(r.at[0] - b[0], r.at[1] - b[1]);
    const side = !rec.speed && (r.mount === 0 || r.mount === 1);
    if (!rec.speed && r.mount >= 0) [hx, hy] = unit(r.x - b[0], r.y - b[1]);
    const names = this._names(sw, rec.lampShows);
    // P diverts right and L diverts left. For the other turn this switch stays straight.
    const ways = [{ sw, names }, ...(this.joined.get(t) || []).map((j) => ({ sw: j.sw, names: this._names(j.sw, j.shows) }))];
    if (r.turn) for (const w of ways) for (const [leg, name] of w.names) if (name !== r.turn) w.names.set(leg, 'straight');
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
    const rope = rec.speed || side ? null : this.rope(x - hy * lat, y + hx * lat);
    const mesh = rec.speed ? makeSpeedSwitchSignal() : side ? makeSwitchIndicator({ y: ON_SUPPORT, hang: false, number }) : makeSwitchIndicator({ number, ...(rope ? { y: Math.min(ON_WIRE, rope - z - UNDER_ROPE), hang: rope - z } : {}) });
    // (its face to the tram; one of before hung over the track a little right of its middle: src/gameView.js)
    mesh.position.set(x - hy * lat, z, -(y + hx * lat));
    mesh.rotation.y = Math.atan2(-hx, hy);
    if (side && rec.lampArm) {
      // (hung beside another lamp off its support's place: an arm over its box to that lamp, `lampArm` where it
      // meets it, tools/city_placement.py lamps_beside; in the mesh's own frame)
      const f = mesh.rotation.y, dx = rec.lampArm[0] - x, dy = rec.lampArm[1] - y;
      const lx = dx * Math.cos(f) + dy * Math.sin(f), lz = dx * Math.sin(f) - dy * Math.cos(f), len = Math.hypot(lx, lz);
      const arm = new THREE.Mesh(new THREE.BoxGeometry(len, 0.05, 0.05), new THREE.MeshLambertMaterial({ color: 0x333333 }));
      arm.position.set(lx / 2, ON_SUPPORT + 0.27, lz / 2);
      arm.rotation.y = Math.atan2(-lz, lx);
      mesh.add(arm);
    }
    mesh.userData.lamp = rec.id;
    return { rec, sw, ways, mesh, names, leg: sw.set, moving: 0, shown: null, ropeless: rope === undefined };
  }

  // each leg's name as the lamp shows it: the leg most in line 'straight', the others 'left' or 'right' of the way in;
  // where the maintainer answered (data/truth.json switchLamps, `shows`): 'sides' left and right with no straight,
  // 'other' the other of two legs straight
  _names(sw, shows) {
    return lampNames(this.graph, sw, shows);
  }

  // locked for a tram: one over it, or one whose request holds it (from its receiver on)
  _locked(l) { return l.sw.over > 0 || !!l.sw.lock; }

  // the lamps lit for their switches' legs at the game's clock: the middle dot for MOVE s once the switch has moved to
  // another leg, then that leg's, blinking while locked
  // (`numbers`: a speed switch's number by trunk while our tram is in its circuits, registered: src/rideGame.js speedNumbers)
  update(clock, numbers = null) {
    const off = Math.floor(clock * BLINK) % 2 === 1;
    for (const l of this.drawn.values()) {
      if (l.ways.length > 1) {
        const w = l.ways.find((x) => this._locked(x)) ?? l.ways.reduce((a, b) => (b.sw.until > a.sw.until ? b : a));
        l.sw = w.sw; l.names = w.names;
      }
      if (l.sw.set !== l.leg) {
        if (l.names.get(l.sw.set) !== l.names.get(l.leg)) l.moving = clock + MOVE;
        l.leg = l.sw.set;
      }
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
