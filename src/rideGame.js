// SPDX-License-Identifier: AGPL-3.0-or-later
// What the game's cab reads of a shift, given by the free ride (#1123): the desk and the overlays (src/hud.js,
// src/panel.js), the controls (src/input.js) and the sound (src/audio.js) are built round a shift's game
// (src/game.js), which the ride on the city's graph (src/freeRide.js, src/rideLists.js) has none of. This is the
// ride's side of what they read and call: the tram and its step, the doors, the bell, the heating's switches, the
// switch iron, the limit under the tram and the next lower one, the stops and the switch ahead, the messages.
//
// The rules here are the game's, as far as the ride has what they act on: the doors' times and the switch iron's walk
// (src/game.js DOOR_OPEN_TIME, crowbar), the limit under the whole tram and the limit ahead that needs braking soonest
// (limitUnder, nextLimitChange). Not here: a timetable, passengers, points, signals' aspects, the climate's
// temperatures (the switches turn and load the line, nothing warms), other trams, obstacles.
//
// With an end stop (#1146, src/rideGuide.js `guide`) a facing switch's required leg is the way's, not the one it lies
// in: the desk's chip says the side to take and whether the switch lies so, the minimap shows the way and each
// switch's state, and the contact in the wire ahead says to draw current or coast for the way's leg (src/cityDrive.js
// works the switch at it as the pantograph passes).
import { t } from './i18n.js';
import { PANTO_FROM_FRONT } from './tram.js';

const DOOR_OPEN_TIME = 2.0, DOOR_CLOSE_TIME = 3.0; // s (src/game.js)
const IRON_REACH = 40;  // m ahead the driver walks to a switch with the iron (src/game.js crowbar)
const COARSE = 10;      // m between the points of our route on the minimap

export class RideGame {
  // ride: FreeRide; lists: RideLists or null (the data has no placement: no stops, the general speed nowhere);
  // tram: Tram; audio: TramAudio; lamps: the page's (src/input.js); tracks: the city's track records (the minimap's);
  // opts: { assist }
  constructor({ ride, lists, tram, audio, lamps, tracks, guide = null, opts = {} }) {
    Object.assign(this, { ride, lists, tram, audio, lamps, guide });
    this.opts = { assist: true, deadman: false, autoIrc: false, ...opts };
    this.data = { line: 'city', tracks };
    this.line = '';
    this.profile = ride; // (its height(s))
    this.messages = [];
    this.score = 0;
    this.penalties = {};
    this.log = [];
    this.finished = false;
    this.paused = false;
    this.autopilot = false;
    const now = new Date();
    this.clock = now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds(); // (the day's time: no timetable sets one)
    this.doorState = 'closed';
    this.doorTimer = 0;
    this.frontOnly = false;
    this.frontAhead = false;
    this.ironWait = null;
    this.action = null;
    this.climate = { saloon: 0, cab: 0, flap: false, tout: 12, tin: 13, tcab: 13 };
    this.weather = 'dry';
    this.overspeed = false;
    this.deadmanWarn = false;
    this.latAcc = 0;
    this.signals = []; // (no junction controller runs on the ride: no aspect to show, #33)
    this.stops = [];
    this.switches = [];
    this.nextStop = 0;
    this.stopsMade = 0; // (the stops are another list after each remake of the route: the panel's timetable)
    this.made = -1;
    this.guided = -1; // (the guide's way the switches' states were read for)
    this.sync();
  }

  // After the ride's route was made again (and its lists): the stops, the switches and the frogs along it, our route
  // for the minimap. True when it was.
  sync() {
    const R = this.ride, L = this.lists, G = this.guide;
    if (this.made === R.made && (!L || L.made === R.made)) {
      if (!G || this.guided === G.made) return false;
      this.guided = G.made;
      this._switches();
      this._planAnnouncements();
      return true;
    }
    this.made = R.made;
    this.guided = G ? G.made : -1;
    this.stopsMade++;
    this.stops = L ? L.stops : [];
    this.stops.forEach((st, i) => { st.i = i; });
    this._switches();
    const coarse = [];
    for (let s = 0; s <= R.route.length; s += COARSE) { const p = R.at(s); coarse.push([p[0], p[1]]); }
    this.route = {
      coarse,
      at: (s) => { const p = R.at(s); return { x: p[0], y: p[1] }; },
      heading: (s) => { const h = R.heading(s); return { hx: h[0], hy: h[1] }; },
    };
    this._next();
    this._planAnnouncements();
    return true;
  }

  _planAnnouncements() {
    if (!this.audio.announcements) return;
    const line = this.ride.following ? this.ride.line : null;
    this.announcementStops = line ? this.ride.lineStops(this.lists, -Infinity) : this.stops;
    const ahead = this.announcementStops.findIndex(stop => stop.target >= this.tram.s - 3);
    this.announcementIndex = ahead < 0 ? this.announcementStops.length : ahead;
    const terminus = line?.stops.at(-1)?.id ?? this.guide?.way?.goal.id;
    this.audio.announcements.prepareRide(this.announcementStops, this.announcementIndex, terminus);
  }

  _announce() {
    const stops = this.announcementStops;
    if (!stops) return;
    const i = this.announcementIndex;
    const stop = stops[i];
    if (!stop) return;
    const distance = stop.target - this.tram.s;
    if (distance < -3) {
      this.announcementIndex++;
      this.audio.announcements.preload(i + 2);
      return;
    }
    const at = Math.abs(distance) <= 3 && Math.abs(this.tram.v) < 0.2;
    this.audio.announcements.approach(i, distance, at);
    if (at) this.audio.announcements.preload(i + 1);
  }

  // the facing switches along the route for the minimap: as they lie, or (guided) whether they lie in the way's leg
  _switches() {
    const P = this.ride.route.pieces;
    this.switches = (this.lists ? this.lists.switches : []).map((w) => {
      const p = P[w.pieces[0]], need = this.guide?.need(p.exit) ?? null;
      return { s: w.s, pos: 'set', required: need === null || need === p.facing.set ? 'set' : 'other' };
    });
  }

  _next() {
    const s = this.tram.s, i = this.stops.findIndex((st) => st.target >= s - 3);
    this.nextStop = i < 0 ? this.stops.length : i;
  }

  // ------------------------------------------------------------------ what the desk and the overlays read
  msg(text, kind = 'info', ttl = 4) {
    this.messages.push({ text, kind, ttl, t: 0 });
    if (this.messages.length > 5) this.messages.shift();
  }

  // the lowest limit under the tram, a metre each along its length (src/game.js limitUnder)
  get currentLimit() {
    const L = this.lists;
    if (!L) return 99;
    let v = 99;
    for (let s = this.tram.s - this.tram.length; s <= this.tram.s + 0.1; s += 1) v = Math.min(v, L.limitAt(s));
    return v;
  }

  // the lower limit ahead that needs braking soonest (src/game.js nextLimitChange)
  nextLimitChange() {
    const L = this.lists;
    if (!L) return null;
    const cur = this.currentLimit;
    let best = null, bestNeed = Infinity;
    for (let d = 1; d < 300; d += 1) {
      const v = L.limitAt(this.tram.s + d);
      if (v >= cur) continue;
      const need = Math.sqrt((v / 3.6) ** 2 + 2 * 0.7 * d);
      if (need < bestNeed) { bestNeed = need; best = { v, d }; }
    }
    return best;
  }

  // The switch faced next, as the game's lists name one: `pos` 'straight' or 'diverging', `divSide` the side its other
  // leg leads to; at a junction's corner (src/freeRide.js) the corner's way out the switches lie in, `curSide` and
  // `needSide` its name and the one required (the desk's chip reads them: a corner may lie left and need right). Free,
  // the way it lies in is the one required; guided, the way's (`need`: its index in the corner's ways, `legs` of them).
  nextSwitch() {
    const n = this.ride.nextSwitch();
    if (!n) return null;
    const name = n.paths.map((q) => q.name), at = Math.max(0, n.at), pos = name[at] === 'straight' ? 'straight' : 'diverging';
    // (the way out the guide's way takes: each of its switches in the way's leg)
    const G = this.guide, need = G ? n.paths.findIndex((q) => q.steps.every(([w, leg]) => G.need(w.trunk) === leg)) : -1;
    const required = need < 0 ? pos : name[need] === 'straight' ? 'straight' : 'diverging';
    const divSide = pos === 'diverging' ? name[at] : required === 'diverging' ? name[need] : name.find((x) => x !== 'straight') ?? 'left';
    // (its contact in the wire not passed yet: the chip offers no switch iron, the contact sets it)
    const c = this._contactOf(n.s);
    return { s: n.s, pos, required, divSide, curSide: name[at], needSide: need < 0 ? name[at] : name[need], auto: false, passedContact: !c,
      legs: n.paths.length, set: at, need, sideNeed: need < 0 ? null : name[need], corner: n.corner };
  }

  // the build's contact in the wire for the facing switch at route s, not yet passed by the pantograph, or null
  _contactOf(s) {
    const L = this.lists;
    if (!L || L.made !== this.ride.made) return null;
    return L.switches.find((w) => Math.abs(w.s - s) < 1 && w.contact != null && w.contact > this.ride.s - PANTO_FROM_FRONT - 0.01) || null;
  }

  // The contact ahead of a facing switch the way takes (guided only): `required` 'diverging' where the pantograph must
  // pass under it drawing current to set the way's leg, 'straight' where coasting (src/cityDrive.js work: drawing
  // current sets the leg the route as it lies does not turn off by, coasting the other)
  nextContact() {
    if (!this.guide) return null;
    const n = this.ride.nextSwitch(200), c = n && this._contactOf(n.s);
    const leg = c ? this.guide.need(n.sw.trunk) : null;
    if (leg === null || n.legs.length !== 2) return null;
    const div = leg === n.sw.set ? !!c.routeDiverging : !c.routeDiverging;
    return { s: n.s, contact: c.contact, required: div ? 'diverging' : 'straight' };
  }
  contactCurrent() { return this.tram.drawing; }
  heatingDraws() { return this.climate.saloon > 0 || this.climate.cab > 1; }
  tramAheadGap() { return null; }
  doorwayClear() { return false; }
  get atPlatform() { return false; }

  // ------------------------------------------------------------------ the doors (src/game.js: Dveře II, Dveře I)
  get doorOpenness() {
    const d = this.doorState;
    return d === 'open' ? 1 : d === 'closed' ? 0 : d === 'opening' ? 1 - this.doorTimer / DOOR_OPEN_TIME : this.doorTimer / DOOR_CLOSE_TIME;
  }
  get frontDoorOpenness() { return this.frontAhead ? 1 : this.doorOpenness; }
  get otherDoorsOpenness() { return this.frontOnly ? 0 : this.doorOpenness; }

  toggleDoors() {
    if (this.doorState === 'closed' || this.doorState === 'closing' || this.frontOnly) this._openDoors(false);
    else this._closeDoors();
  }

  toggleFrontDoor() {
    if (this.doorState === 'closed' || this.doorState === 'closing') this._openDoors(true);
    else if (this.frontOnly) this._closeDoors();
  }

  _openDoors(front) {
    if (Math.abs(this.tram.v) > 0.3) { this.audio.emit('warning'); this.msg(t('msg.noOpenMoving'), 'warn'); return; }
    this.frontAhead = !front && this.frontOnly && this.doorState === 'open';
    if (this.doorState !== 'opening') { this.doorState = 'opening'; this.doorTimer = DOOR_OPEN_TIME; }
    this.frontOnly = front;
    this.audio.emit('door.open');
  }

  _closeDoors() {
    this.frontAhead = false;
    this.doorState = 'closing';
    this.doorTimer = DOOR_CLOSE_TIME;
    this.audio.emit('door.buzzer');
    this.audio.emit('door.close');
  }

  ringBell() { this.audio.emit('bell'); }

  setHeating(which) {
    const c = this.climate;
    if (which === 'saloon') c.saloon = (c.saloon + 1) % 3;
    if (which === 'cab') c.cab = (c.cab + 1) % 4;
    if (which === 'flap') c.flap = !c.flap;
    this.audio.emit('heating');
    const key = { saloon: `msg.heatSaloon${c.saloon}`, cab: `msg.heatCab${c.cab}`, flap: c.flap ? 'msg.flapOpen' : 'msg.flapClosed' }[which];
    this.msg(t(key), 'info', 2.5);
  }

  // ------------------------------------------------------------------ the switch ahead
  // thrown to its next way out (the ride's own key), or to way `to`: at once, as by radio, the corner's switches together
  throwSwitch(to = null) {
    if (!this.ride.throwNext(to)) { this.audio.emit('warning'); this.msg(t('ride.noThrow'), 'warn', 2.5); return false; }
    this.audio.emit('switch.radio');
    this._thrown();
    return true;
  }

  _thrown() {
    const sw = this.nextSwitch();
    if (sw) this.msg(t('msg.switchManual', { dir: t(`dirShort.${sw.curSide}`) }), 'info');
  }

  // The switch iron (src/game.js crowbar): the tram standing within 40 m of the switch, the driver out by the front
  // door (shut, it opens by itself and shuts behind them), 1.6 m/s to the switch and back, 2 s over the points, 9 s
  // at least
  crowbar() {
    if (this.action || this.ironWait) return;
    const n = this.ride.nextSwitch(IRON_REACH);
    if (!n || n.dist <= 0) { this.msg(t('msg.noSwitch'), 'warn'); return; }
    if (this.tram.v > 0.05) { this.msg(t('msg.stopFirst'), 'warn'); return; }
    if (this.frontDoorOpenness >= 1) { this._ironOut(false); return; }
    const auto = this.doorState === 'closed' || this.doorState === 'closing';
    if (auto) this._openDoors(true);
    this.ironWait = { auto };
  }

  _ironOut(auto) {
    const n = this.ride.nextSwitch(IRON_REACH + 20);
    if (!n) return;
    const walk = (n.dist - 0.6 + 1.5) / 1.6, total = Math.max(9, 2 * walk + 2);
    this.action = {
      label: t('msg.crowbar'), t: total, total,
      done: () => {
        if (this.ride.throwNext(null, IRON_REACH + 20, true)) { this.audio.emit('switch.iron'); this._thrown(); }
        if (auto && this.frontOnly && this.doorState === 'open') this._closeDoors();
      },
    };
  }

  // ------------------------------------------------------------------ a step
  // input: what is held (src/input.js: sand, cutout, switchBtn)
  update(dt, input = {}) {
    if (this.paused) return;
    const tram = this.tram, R = this.ride;
    this.clock += dt;
    if (this.action) {
      this.action.t -= dt;
      tram.forcedStop = true;
      if (this.action.t <= 0) { const a = this.action; this.action = null; a.done(); }
    } else tram.forcedStop = false;
    tram.loadW = ([0, 3000, 10000][this.climate.saloon] * tram.cars + [0, 0, 2000, 4000][this.climate.cab]) * (input.cutout ? 0 : 1);
    tram.buttonA = input.switchBtn && tram.eq.buttonLive ? tram.voltage / 5.5 : 0;
    const radius = R.radiusAt(tram.s - 4);
    tram.update(dt, { grade: R.grade(tram.s - tram.length / 2), radius, sandKey: !!input.sand, doorsOpen: this.doorState !== 'closed' });
    // held at the track's end
    if (tram.s >= R.end - 0.5 && tram.v > 0) {
      tram.v = 0;
      if (tram.eq.mode === 'arcade') tram.eq.setLever(-5); else tram.eq.pressTo(-5);
    }
    R.tend();
    if (this.doorState === 'opening' || this.doorState === 'closing') {
      this.doorTimer -= dt;
      if (this.doorTimer <= 0) { this.doorState = this.doorState === 'opening' ? 'open' : 'closed'; this.frontAhead = false; }
    }
    if (this.ironWait) {
      const w = this.ironWait;
      if (this.frontDoorOpenness >= 1) { this.ironWait = null; this._ironOut(w.auto); }
      else if (this.doorState === 'closing' || this.doorState === 'closed' || Math.abs(tram.v) > 0.05) this.ironWait = null;
    }
    this.overspeed = tram.kmh > this.currentLimit + 3;
    this.latAcc = (tram.v * tram.v) / Math.max(10, radius);
    this._next();
    if (this.made === R.made) this._announce();
    for (const m of this.messages) m.t += dt;
    this.messages = this.messages.filter((m) => m.t < m.ttl);
  }
}
