// SPDX-License-Identifier: AGPL-3.0-or-later
// Our set's passengers drawn (#249 step 3): the people of the passenger core (src/passengers/consist.js) as records for
// the figures (src/people.js), drawing only: it reads the core and writes nothing back, so a seeded run counts the same
// with or without it. Only a model whose manifest names its saloon (`passengers`; today the hybrid T3's, assets/passengers/).
//
// The frames (the maintainer's rules for #249): a passenger on the car (its floor or its entry steps) is drawn in the
// car's own frame, a child of its model's node, so they sway, pitch and lean with the body and are hidden with it (the cab
// view) and shown with it (the mirror, the outside views); one on the platform is drawn in the world, on the car's frame
// without its lean (the platform does not lean with the body). The switch is at the platform's edge. The counted passengers
// (above the 105 places) are drawn only on the steps and outside. A boarder first seen at the queue walks there from one of
// the stop crowd's places (src/gameView.js crowdSpots), which then stays empty; a runner, or one who walked in while the tram
// stood (src/game.js runners, the boarder's `who`), is the same figure on: their key, look and place go on into the queue and
// inside (#249). One who alighted walks from where the core lets them go, two steps out of their door, to the stop's lane along the
// platform and on to its nearer end, and goes (at a Vienna-type stop across the car lane, and along the sidewalk: src/platformRules.js
// stopWalk). With the front door alone open (Dveře I), one sent there from the other car is the same figure on.
import * as THREE from 'three';
import { walkOff, walkOffStep } from './platformRules.js';
import { passengerPerson } from './passengers/consist.js';
import { buildOf, personRecord } from './people.js';
import { hyp } from './hypot.js';
import { SHIRTS } from './models.js';

// m/s from the crowd's place, or where a runner stopped, to the queue (only drawn: the core has them queued already): the offset
// closed in about EASE_T s, at least EASE and at most RUSH (a hurried run, those far from their door once the tram stands; the
// first of a door with nobody getting off is at its steps 2 s on, once the doors are open: src/game.js DOOR_OPEN_TIME); one on
// their way to the steps faster if need be, up to SPRINT (_due); at a run from RUN_V
const EASE = 1.3, EASE_T = 1.2, RUSH = 3.4, SPRINT = 5, RUN_V = 2.2;
const LEAVE = 3; // s an alighter walks on after the core lets them go, where the platform is not known
// Alighters without a footway: m short of the platform's end where they go (past it on a Vienna-type
// stop's sidewalk), m at least from where they start; s at most; turning speed (rad/s)
const OFF_SHORT = 0.3, OFF_PAST = 2, OFF_MIN = 3, OFF_MAX = 90, TURN_V = 4;
const TURN_BACK = new THREE.Matrix4().makeRotationY(Math.PI / 2); // (src/people.js multiplies a record's matrix by its TURN)
const UP = new THREE.Vector3(0, 1, 0);

// What is drawn of one passenger, written again each frame (#1495: made anew for each at every frame, 3 MB a second):
// the record with its matrix and pose, the matrix in the car's frame, where they stood last outside. An actor keeps theirs
// (`seen`), so does a ghost and one of a stop's crowd on their way.
function drawn() {
  const r = personRecord();
  r.m = new THREE.Matrix4();
  r.pax = { motion: 'Idle', phase: 0, entryYaw: null, blend: null, legPose: null, seated: false, floor: null, standing: false, fit: null, car: -1 };
  return r;
}
const doorOf = (layout, id) => { for (let i = 0; i < layout.doors.length; i++) if (layout.doors[i].id === id) return layout.doors[i]; return undefined; };
const seatOf = (layout, id) => { for (let i = 0; i < layout.seats.length; i++) if (layout.seats[i].id === id) return layout.seats[i]; return undefined; };

export class PassengerView {
  constructor() {
    this.game = null;
    this.frame = 0;
    this.seen = new Map(); // actor id -> { spot, off: Vector3 (world), walked, last world position, heading }
    this.ghosts = new Map(); // actor id -> an alighter walking off: { p, dir, n, shirt, t, walked }
    this.used = new Map(); // stop -> Set of the crowd places taken by boarders
    this.comers = new Map(); // one of a stop's crowd on their way to the doors (src/crowdWalk.js) -> { key, w, h, shirt, yaw, t, taken }
    this.recs = [];
    this._m = new THREE.Matrix4(); this._q = new THREE.Quaternion(); this._p = new THREE.Vector3(); this._s = new THREE.Vector3();
    this._ex = new THREE.Vector3(); this._ey = new THREE.Vector3(); this._ez = new THREE.Vector3(); this._o = new THREE.Vector3();
  }

  // the crowd places taken at a stop (src/gameView.js hides them)
  usedAt(stop) { return this.used.get(stop) || null; }

  // the records of our set's passengers for this frame (src/people.js sync's): { recs, cars: the car nodes }; model: our
  // set's model, posed for this frame; gameView: its crowd's places; shows: the model shows passengers (its manifest's
  // `passengers`: working doors, a saloon and the saloon's layout measured from it (assets/passengers/), accepted by the maintainer; docs/vehicles.md)
  sync(game, model, gameView, shows = true) {
    const recs = this.recs;
    recs.length = 0;
    if (game !== this.game) { this.game = game; this.seen.clear(); this.ghosts.clear(); this.used.clear(); this.comers.clear(); }
    const cars = shows && model?.userData?.rigged ? model.userData.cars.map((c) => c.userData.rig.full) : [];
    if (!game?.pax || !cars.length || cars.length !== game.pax.cars.length) return { recs, cars: [] };
    model.updateMatrixWorld(true);
    const t = game.clock, shown = model.visible, st = game.stops[game.nextStop];
    const fit = game.pax.cars[0].c.layout.fitProfile.scale, edge = game.pax.cars[0].c.layout.doors[0].platformEdgeZ ?? 1.33;
    const frame = ++this.frame; // (an actor's `frame`: the last one they were in the core)
    let changed = false, count = 0;
    for (let k = 0; k < game.pax.cars.length; k++) {
      const car = game.pax.cars[k], layout = car.c.layout, node = cars[k], level = this._level(node);
      for (const a of car.c.actors.values()) {
        // (the counted ones are drawn on the steps and outside only)
        if (a.counted && a.aboard && !a.legPose) continue;
        const on = a.z < edge || !!a.legPose;
        let s = this.seen.get(a.id);
        // (one sent from another car to the front door alone, Dveře I: the same figure on, consist.js gather's `from`)
        if (!s && a.from && this.seen.has(a.from)) { s = this.seen.get(a.from); this.seen.delete(a.from); this.seen.set(a.id, s); }
        if (!s) {
          const { key, n } = passengerPerson(k, a), [w, h] = buildOf(n);
          s = { spot: null, off: null, walked: 0, last: null, key, n, w, h, shirt: null, t, boarded: false, frame, r: drawn(), local: new THREE.Matrix4(), lastOut: null };
          this.seen.set(a.id, s);
        }
        s.frame = frame;
        const who = a.who || null;
        const r = s.r;
        r.key = s.key; r.parent = r.local = null; r.shown = true;
        // the car-local pose (the figure faces +X, as the saloon's frame; scaled to the saloon's fit, as the lab drew them)
        // Face the chosen door while waiting to get off, including those already by it. Keep the
        // reserved standing footprint unchanged. A seated or moving rider still follows the core.
        // A reserved exit starts with a rise frame even for someone already standing, held there
        // until their door opens. A rider coming from a seat still has a seat id during the last turn.
        const queue = !a.seatId && (a.stage === 'exit queue' || (a.exiting && a.stage === 'standing up'));
        const ready = (a.toAlight && a.stage === 'standing') || (a.readyPlace && a.stage === 'aligning with place');
        const door = (queue || ready) && doorOf(layout, queue ? a.doorId : a.doorBufferId ?? a.readyDoorId ?? a.doorId);
        this._q.setFromAxisAngle(UP, door ? Math.atan2(a.z - edge, door.x - a.x) : a.heading ?? 0);
        this._p.set(a.x, a.y, a.z);
        // The reservation trace keeps the rider over the cushion until upright, then
        // moves to the aisle. Draw that sideways step during the rise, reversing the
        // sit. Let the trace catch up as the rider turns, including early exits.
        let blend = a.poseBlend ?? null;
        const rising = a.stage === 'standing up';
        const stepping = a.seatId && Math.abs(a.z) > 0.43 && (
          (a.exiting && !a.placeReleased && a.stage === 'alighting') || (a.readyFrom?.seat && a.actionIndex === 1));
        if (a.seatId && (rising || stepping)) {
          const seat = seatOf(layout, a.seatId);
          // Exit reservations sample the pose at 20 Hz. The root height is already
          // interpolated between samples with the same easing as the pose.
          const start = seat.anchor.y - layout.fitProfile.localSeatHeight;
          const lift = layout.floorY - start;
          const weight = !rising ? 1 : Math.abs(lift) < 1e-5 ? blend?.weight ?? 0 :
            THREE.MathUtils.clamp((a.y - start) / lift, 0, 1);
          if (rising) blend = { from: 'Sit', to: 'Idle', weight };
          this._p.x += weight * (seat.anchor.x + seat.forward.x * 0.23 - a.x);
          this._p.z += weight * (Math.sign(seat.anchor.z) * Math.min(0.45, Math.abs(a.z)) - a.z);
        }
        const local = s.local.compose(this._p, this._q, this._s.set(fit.x, fit.y, fit.z));
        // (#942: one the core moves faster than a walk, a runner to the steps, runs)
        let motion = a.motion === 'Walk' && (a.speedMps ?? 0) > RUN_V ? 'Run' : a.motion || 'Idle', heading = null, extra = 0;
        if (stepping || rising) motion = 'Idle';
        if (on) {
          r.parent = node; r.local = local; r.shown = shown;
          r.m.multiplyMatrices(node.matrixWorld, local).multiply(TURN_BACK);
          s.off = null;
        } else {
          // on the platform: the car's frame without its lean; a boarder new at the queue walks from a crowd place
          const p = this._onLevel(level, a.x, a.y, a.z, this._o);
          if (!s.last && who && !a.aboard) this._fromWho(s, who, p);
          else if (!s.last && a.tag === st?.i && !a.runner && !a.aboard) {
            if (a.spot != null) this._ownSpot(s, st, gameView, a.spot);
            else this._fromSpot(s, st, gameView, p);
            if (s.spot) changed = true;
          }
          if (s.off) {
            // (one already on their way to the steps: the offset closed by the time they get there, running if need be)
            const d = s.off.length(), v = Math.max(EASE, Math.min(RUSH, d / EASE_T), Math.min(SPRINT, d / this._due(a, game)));
            const step = Math.min(d, v * Math.max(0, t - s.t));
            if (d - step < 0.05) s.off = null;
            else {
              s.off.multiplyScalar((d - step) / d);
              extra = step;
              p.add(s.off);
              heading = Math.atan2(s.off.z, -s.off.x); // (walking towards the queue: against the offset)
              motion = v > RUN_V ? 'Run' : 'Walk';
            }
          }
          const yaw = heading ?? level.yaw + (a.heading ?? 0); // (the world's, as an object's rotation about the up)
          this._q.setFromAxisAngle(UP, yaw);
          // Use the walker's build in the crowd and ease into the measured saloon fit over
          // the gap between the first queue row and the edge, before the first step.
          const u = THREE.MathUtils.smoothstep(a.z, edge, edge + 0.55);
          this._s.lerp(this._ex.set(s.w, s.h, s.w), u);
          r.m.compose(p, this._q, this._s).multiply(TURN_BACK);
          const o = s.lastOut ||= { p: new THREE.Vector3(), yaw: 0, egress: null };
          o.p.copy(p); o.yaw = yaw; o.egress = a.outsideAt != null ? a : null;
        }
        s.walked += extra;
        s.t = t;
        s.last = true;
        if (a.aboard) s.boarded = true;
        if (!s.shirt) {
          // (a runner's shirt their box figure's, src/models.js makePerson: by its model)
          s.shirt = who ? new THREE.Color(SHIRTS[who.model % SHIRTS.length]) : s.spot ? s.spot.shirt : new THREE.Color(SHIRTS[s.n % SHIRTS.length]);
        }
        r.n = s.n; r.shirt = s.shirt;
        const e = r.m.elements;
        r.x = e[12]; r.y = e[13]; r.z = e[14];
        const phase = motion === 'Walk' || motion === 'Run' ? ((a.distanceMetres ?? 0) + s.walked) / ((motion === 'Run' ? 2.15 : 16 / 15) * fit.x) : motion === 'Idle' ? t * 0.25 + (s.n % 97) * 0.13
          : motion === 'Sit' ? 0 : a.animationPhase ?? 0;
        // Gather both feet in the last fifth of a second before the door. The
        // core owns the path, the queue spacing and both targets on the steps.
        const action = a.actions?.[a.actionIndex];
        const prepare = action?.type === 'door' || (action?.type === 'stairs' && !a.legPose) ||
          (action?.type === 'walk' && a.actions[a.actionIndex + 1]?.type === 'door' &&
           hyp(action.x - a.x, action.z - a.z) < 0.2 * a.speedMps);
        const entryYaw = prepare ? (on ? 0 : level.yaw) + Math.PI : null;
        const x = r.pax;
        x.motion = motion; x.phase = phase; x.entryYaw = entryYaw; x.blend = blend; x.legPose = on ? a.legPose ?? null : null;
        x.seated = motion === 'Sit' && !blend; x.floor = layout.floorY;
        x.standing = a.stage === 'standing' && !door; x.fit = layout.fitProfile; x.car = k;
        recs[count++] = r;
      }
    }
    recs.length = count;
    // alighters the core let go: off the edge and along the platform to its nearer end, then gone
    for (const [id, s] of this.seen) {
      if (s.frame === frame) continue;
      if (s.lastOut?.egress && !this.ghosts.has(id)) this.ghosts.set(id, this._ghost(s, t));
      // (a boarder the doors closed on, or for whom there was no room: back to their place in the crowd)
      else if (s.spot && !s.boarded && this.used.get(s.spot.stop)?.delete(s.spot.i)) changed = true;
      this.seen.delete(id);
    }
    if (this._comers(game, gameView, t, recs)) changed = true;
    // The box crowd was synced before us. Clear the places just taken in this same frame,
    // otherwise one key draws both a bystander and a passenger until the next frame.
    if (changed) gameView?.syncCrowd?.(true);
    for (const [id, g] of this.ghosts) {
      if (t < g.t0 || !this._walkOff(g, t)) { this.ghosts.delete(id); continue; }
      this._q.setFromAxisAngle(UP, g.yaw);
      const r = g.r;
      r.key = g.key ?? id; r.x = g.p.x; r.y = g.p.y; r.z = g.p.z; r.shirt = g.shirt; r.n = g.n;
      r.m.compose(g.p, this._q, this._s.set(g.w, g.h, g.w)).multiply(TURN_BACK);
      r.pax.motion = 'Walk'; r.pax.phase = g.walked / ((16 / 15) * g.w);
      recs.push(r);
    }
    return { recs, cars };
  }

  // a stop's crowd on its way to the doors along the platform (src/crowdWalk.js), each from the first step off their place until
  // the core's figure of them is drawn: theirs, where the simulation has them. True where a place in the crowd was left
  _comers(game, gameView, t, recs) {
    const walks = game.crowdWalk?.at, live = new Set();
    let left = false;
    if (!walks?.size && !this.comers.size) return left;
    const inCore = new Set(recs.map((r) => r.key));
    for (const [st, c] of walks) {
      for (const p of c.list) {
        live.add(p);
        let s = this.comers.get(p);
        if (s?.taken || (!s && !p.walked && p.state === 'come')) continue;
        if (!s) {
          const [w, h] = buildOf(p.person.n);
          this.comers.set(p, s = { w, h, shirt: gameView?.crowdSpots?.(st)?.[p.j]?.shirt ?? new THREE.Color(SHIRTS[p.person.n % SHIRTS.length]), yaw: null, t, taken: false, r: drawn() });
        }
        if (inCore.has(p.person.key)) { s.taken = true; continue; }
        let used = this.used.get(st);
        if (!used) { used = new Set(); this.used.set(st, used); }
        if (!used.has(p.j)) { used.add(p.j); left = true; }
        // (the way they go, or facing the track; a yaw as _walkOff's)
        const o = game.route.offset(p.along, p.lat), h = game.route.heading(p.along, 3), [ds, dl] = p.way ?? [0, 1];
        const yaw = Math.atan2(ds * h.hy + dl * h.hx, ds * h.hx - dl * h.hy);
        let d = yaw - (s.yaw ?? yaw);
        d -= Math.round(d / (2 * Math.PI)) * 2 * Math.PI;
        const turn = TURN_V * Math.max(0, t - s.t);
        s.yaw = s.yaw === null ? yaw : s.yaw + Math.max(-turn, Math.min(turn, d));
        s.t = t;
        const motion = !p.way ? 'Idle' : p.pace > RUN_V ? 'Run' : 'Walk', at = this._o.set(o.x, game.profile.height(p.along) + 0.18, -o.y);
        this._q.setFromAxisAngle(UP, s.yaw);
        const r = s.r;
        r.key = p.person.key; r.x = at.x; r.y = at.y; r.z = at.z; r.shirt = s.shirt; r.n = p.person.n;
        r.m.compose(at, this._q, this._s.set(s.w, s.h, s.w)).multiply(TURN_BACK);
        r.pax.motion = motion; r.pax.standing = motion === 'Idle';
        r.pax.phase = motion === 'Idle' ? t * 0.25 + (p.person.n % 97) * 0.13 : p.walked / ((motion === 'Run' ? 2.15 : 16 / 15) * s.w);
        recs.push(r);
      }
    }
    for (const p of this.comers.keys()) if (!live.has(p)) this.comers.delete(p);
    return left;
  }

  // a car's frame without its lean: its origin, its forward (+X) and right (+Z) level with the world's up, the up
  _level(node) {
    const e = node.matrixWorld.elements, L = node.userData.paxLevel || (node.userData.paxLevel = { o: new THREE.Vector3(), x: new THREE.Vector3(), y: new THREE.Vector3(), z: new THREE.Vector3(), yaw: 0 });
    L.o.set(e[12], e[13], e[14]);
    L.x.set(e[0], e[1], e[2]).normalize();
    L.z.crossVectors(L.x, UP).normalize(); // (forward x up: the right, level)
    if (L.z.dot(this._ez.set(e[8], e[9], e[10])) < 0) L.z.negate();
    L.y.crossVectors(L.z, L.x).normalize(); // (up along the car's pitch)
    L.yaw = Math.atan2(-L.x.z, L.x.x);
    return L;
  }

  _onLevel(L, x, y, z, out) {
    return out.copy(L.o).addScaledVector(L.x, x).addScaledVector(L.y, y).addScaledVector(L.z, z);
  }

  // a runner's or a walker's boarder (src/game.js runners): their figure walks on from where it stood (gameView's box figure there:
  // on the track's profile, 0.18 m up) to the queue, its offset from p in the world
  _fromWho(s, who, p) {
    const g = this.game, o = g.route.offset(who.s, who.lat);
    const off = new THREE.Vector3(o.x - p.x, g.profile.height(who.s) + 0.18 - p.y, -o.y - p.z);
    if (off.length() > 20) return; // (not near: no walk)
    s.off = off;
    s.t = g.clock;
  }

  // an alighter let go, two steps out of their door: along our track (its s, the lateral, their height over the track's profile)
  // to the nearer end of the stop's platform (src/game.js platformEnds) in its lane (src/platformRules.js stopWalk: on the platform,
  // behind those waiting at the doors; at a Vienna-type stop across the car lane and along the sidewalk past it), and gone there
  // (the maintainer, 2026-11-29: "they should keep walking within the platform or sidewalk area"); without the stop near, on the
  // way they faced for a few seconds
  _ghost(s, t) {
    const g = { key: s.key, p: s.lastOut.p, yaw: s.lastOut.yaw, n: s.n, w: s.w, h: s.h, shirt: s.shirt, t0: t, t, walked: s.walked, along: null, before: 0, dy: 0, r: drawn() };
    const game = this.game, route = game.route;
    // At a footway the simulation walks this person to the access and hands them to traffic (#1203).
    if (s.lastOut.egress.walkOff) {
      g.along = s.lastOut.egress.walkOff;
      g.before = g.walked;
      g.dy = g.p.y - game.profile.height(g.along.s);
      return g;
    }
    const q = route.nearest(g.p.x, -g.p.z);
    if (!q || q.d > 8) return g;
    // (the stop ahead, or the one just left: one let go after the tram has gone on)
    const st = [game.stops[game.nextStop], game.stops[game.nextStop - 1]].find((x) => {
      if (!x?.arrived || !x.walk) return false;
      const [lo, hi] = game.platformEnds(x);
      return q.s > lo - 15 && q.s < hi + 15;
    });
    if (!st) return g;
    const o = route.at(q.s), [lo, hi] = game.platformEnds(st), w = st.walk;
    const dir = hi - q.s < q.s - lo ? 1 : -1;
    const end = w.vienna ? (dir > 0 ? Math.max(hi + OFF_PAST, q.s + 2 * OFF_MIN) : Math.min(lo - OFF_PAST, q.s - 2 * OFF_MIN))
      : dir > 0 ? Math.max(hi - OFF_SHORT, q.s + OFF_MIN) : Math.min(lo + OFF_SHORT, q.s - OFF_MIN);
    g.along = walkOff(st, q.s, -o.hy * (g.p.x - o.x) + o.hx * (-g.p.z - o.y), s.n, dir, end);
    g.dy = g.p.y - game.profile.height(q.s);
    return g;
  }

  // an alighter's step to t (_ghost): to their lane, along it, turned towards the way they go at TURN_V; false once past the
  // platform's end
  _walkOff(g, t) {
    const dt = Math.max(0, t - g.t), a = g.along;
    g.t = t;
    if (!a) {
      if (t - g.t0 > LEAVE) return false;
      g.p.x += Math.cos(g.yaw) * 1.2 * dt; g.p.z -= Math.sin(g.yaw) * 1.2 * dt; g.walked += 1.2 * dt;
      return true;
    }
    if (a.access ? a.done : t - g.t0 > OFF_MAX || (a.dir > 0 ? a.s >= a.end : a.s <= a.end)) return false;
    if (dt === 0) return true;
    const game = this.game, route = game.route, h = route.heading(a.s, 3);
    if (a.access) g.walked = g.before + a.walked;
    else g.walked += walkOffStep(a, dt);
    const ds = a.ds, side = a.across, o = route.offset(a.s, a.lat);
    g.p.set(o.x, game.profile.height(a.s) + g.dy, -o.y);
    // (the way: ds along the track, side to its right; a yaw as the world's rotation about the up, x = cos, -z = sin)
    const wx = ds * h.hx + side * h.hy, wy = ds * h.hy - side * h.hx;
    let d = Math.atan2(wy, wx) - g.yaw;
    d -= Math.round(d / (2 * Math.PI)) * 2 * Math.PI;
    g.yaw += Math.max(-TURN_V * dt, Math.min(TURN_V * dt, d));
    return true;
  }

  // s until a boarder on their way reaches the steps (src/passengers/boarding-state.js planBoard: their walks at 0.95 m/s, then the
  // door; the doors still to open, src/game.js: the rest of their opening, 2 s if not yet asked); Infinity for one still waiting
  _due(a, game) {
    if (!a.actions) return Infinity;
    let d = 0, x = a.x, z = a.z, i = a.actionIndex;
    for (; i < a.actions.length && a.actions[i].type === 'walk'; i++) { const w = a.actions[i]; d += Math.hypot(w.x - x, w.z - z); x = w.x; z = w.z; }
    const door = a.actions[i]?.type === 'door' && game.doorState !== 'open' ? (game.doorState === 'opening' ? game.doorTimer : 2) : 0;
    return Math.max(0.1, d / 0.95 + door - 0.1);
  }

  // (#249) one of the stop's crowd boarding, from where they came to (src/crowdWalk.js: the core walks them on from there), or their place:
  // that place empty from now, their look its person's
  _ownSpot(s, st, gameView, k) {
    const q = gameView?.crowdSpots?.(st)?.[k];
    if (!q) return;
    let used = this.used.get(st);
    if (!used) { used = new Set(); this.used.set(st, used); }
    used.add(k);
    s.spot = { ...q, stop: st, i: k };
  }

  // the nearest crowd place of the stop not yet taken: the boarder walks from there (its offset from p, in the world); at the
  // stop a run starts at, they are at the doors already (the run's first drawn frame)
  _fromSpot(s, st, gameView, p) {
    const spots = gameView?.crowdSpots?.(st);
    if (!spots?.length) return;
    let used = this.used.get(st);
    if (!used) { used = new Set(); this.used.set(st, used); }
    // (not the places of those boarding from them: src/crowdWalk.js gives the first st.boarders their own)
    let best = -1, bd = Infinity;
    for (let i = Math.min(st.boarders ?? 0, spots.length); i < spots.length; i++) {
      if (used.has(i)) continue;
      const d = (spots[i].x - p.x) ** 2 + (spots[i].z - p.z) ** 2;
      if (d < bd) { bd = d; best = i; }
    }
    if (best < 0) return;
    used.add(best);
    const q = spots[best];
    s.spot = { ...q, stop: st, i: best };
    if (st.i === this.game.opts?.startStop) return;
    s.off = new THREE.Vector3(q.x - p.x, q.y - p.y, q.z - p.z);
    s.t = this.game.clock;
  }
}
