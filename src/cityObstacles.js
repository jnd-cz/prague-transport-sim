// SPDX-License-Identifier: AGPL-3.0-or-later
// The menu's obstacles on the city's page (#1311): a car parked on the track, its driver away, and people stepping onto
// it, by the line game's rules (src/obstacles.js: the draws, the steps, what counts as driven into, the points), standing
// on the city's lanes and footways. How many, where and how soon a car goes are the city's own (CITY; the maintainer,
// 2026-12-25). Without the option, or with no traffic on the ride (its lanes and footways are the traffic's), none of this
// is made and nothing is drawn from any stream.
//
// - **How many:** between two stops of the route following each other (on a run of one trip) one is drawn as between two
//   stops of a line, at CITY.rate of the line's, and someone crossing on red at each way of a walkers' light over our track.
//   Each such gap has a stream of its own, by the run's seed and the stop's place in the run (off a run, by the two stops and
//   how often the ride has passed there), so the route made again has the same ones, and no other stream of the ride moves.
// - **In sight in time:** each stands where our driver sees them from far enough (`seenFrom`): a car from the tram's way
//   to stop at the speed allowed there (`stopWay`), a person from where the tram is as they set off.
// - **Where:** PLACE m ahead (a parked car PLACE_CAR m) they are put in the world, while the tiles' footways and the
//   traffic are held there: later ones would appear in sight. None nearer than NEAR m, but at the ride's start.
//   A parked car stands where cars drive on the rails or right beside them our way (data/city.lanes.json): a car does not
//   park on a track in a lawn. Its place between the stops is drawn as the line's, then taken among those stretches, the
//   nearest to it in sight; a gap with none has a person in its place (kept by the maintainer, 2026-12-25).
//   A person between two stops sets off from a footway beside the track (src/footways.js), sooner where it is farther than
//   the line's 6 m, to be at the track as soon, and CITY.apart m or more from a marked crossing: nearer one, people use it.
//   Someone crossing on red stands at a crossing with a walkers' light (data/city.heads.json) and goes while it is red for
//   them. Where there is no such place, there is no one. What was decided for each is in `log` (window.ride.obstacles), and
//   the next one on F8's line (`describe`).
// - **The others:** the traffic's cars and the timetable's trams stop for both (Traffic.things, src/traffic.js). A parked
//   car's driver comes back for our tram as in the line game, sets out as they hear the bell, and comes also where cars or a
//   timetable tram stand between, which kept ours from ever standing near enough. It drives off as a car of the traffic, on
//   its lane, and a person who is across goes on as one of the traffic's walkers. A person does not step out right before a
//   car or a timetable tram that could not stop.
import { AFTER_STOP as FROM, BEFORE_STOP as TO, HURRY, PACE, PARKED_LAT, POINTS, SEEN, SIDE, STOPS_FOR, atCrossing, betweenStops, clearOf, meets, newObstacle, setsOff, stepObstacle } from './obstacles.js';
import { LEVEL_APART, carPose, walkAt, walkPoint } from './traffic.js';
import { nearS } from './footways.js';
import { trackView } from './trackView.js';
import { rng } from './random.js';
import { t } from './i18n.js';

// The city's own rules, to be tuned (the maintainer, 2026-12-25: fewer than the line game's, and how far the bell is heard
// and how long a driver takes open to change): `&obst=rate:0.5,bell:80,heard:5-10,back:15-35` in the address changes them
// for a ride, `window.ride.obstacles.rules` as it drives.
export const CITY = {
  rate: 0.5,        // of the line game's: how likely one is between two stops
  light: 0.3,       // of that: someone crossing on red, at each crossing with a walkers' light
  apart: 50,        // m: a person steps out no nearer a marked crossing (they must use one within 50 m, 361/2000 Sb. § 54)
  bell: 80,         // m ahead the bell is heard
  heard: [5, 10],   // s from the bell until a driver who heard it drives off
  back: [15, 35],   // s from the tram's stand behind the car until its driver comes back by themselves
  early: true,      // (a driver sets out at the bell though the tram still comes)
};
// CITY with an address's changes: `rate:0.4,back:10-20`. What it does not know is left out, and said
export function rulesOf(text) {
  const out = { ...CITY };
  for (const part of (text || '').split(',').filter(Boolean)) {
    const [k, v = ''] = part.split(':'), n = v.split('-').map(Number), pair = Array.isArray(CITY[k]);
    if (!(k in CITY) || k === 'early' || v === '' || n.length > (pair ? 2 : 1) || n.some((x) => !(x >= 0)) || (n[1] ?? n[0]) < n[0]) { console.warn(`obstacles: "${part}" is no rule of theirs`); continue; }
    out[k] = pair ? [n[0], n[1] ?? n[0]] : n[0];
  }
  return out;
}

export const GUESTS = 8;             // the walkers' slots kept for people across and gone on (Traffic.guestSlots)
const DRAW = 450, PLACE = 350, NEAR = 150, NEAR_START = 40; // m ahead: drawn, put in the world, no nearer than (at the start)
const PLACE_CAR = 220;               // m: a parked car later than a person: from PLACE on, 5 of 45 held the cars behind it over a minute before our tram came
const AGAIN = 25;                   // m on (or steps, standing at the start) before a place not ready is tried again
const EVERY = 5;                    // m between the places looked at for a parked car
const LANE_LEFT = 1, LANE_RIGHT = 4.5, LANE_ALONG = 0.94, LANE_END = 4; // m: a lane's middle this far left and right of the track's, along it (cosine), and not at its ends
const EDGE = STOPS_FOR + 0.1;       // m from the track's centre a person waits at its edge: outside what the autopilot stops for
const ACROSS = EDGE + 1.6;          // m from there until they are out of the tram's way (src/obstacles.js meets)
const WALK_NEAR = EDGE, WALK_FAR = 15, WALK_ASIDE = 4; // m from the track's centre a footway is looked for, and along it from the place
const LOOK = 100;                   // m either way another place with a footway is looked for between two stops
const CROWD = 12, CAR_BRAKE = 3, TRAM_BRAKE = 1; // a parked car is put no nearer a car or a tram than this (m), nor before one that could not stop for it (m/s²)
const TRAM_GAIN = 1;                // m/s²: a tram going counts as gathering speed: one just off its stop came into a person crossing before it (route 17 s 2062, seed 13)
const CARS_WAIT = 20;               // s a car stands behind one before its driver comes back for it: under a minute with CITY.back
const QUEUE = 200;                  // m behind it our tram may stand, cars between, for its driver to come back
const KEPT = 40;                    // m before our moving tram a person held back by the traffic no longer steps out
const LEFT = 60;                    // m behind our tail one is let go
const LOG = 60;                     // the decisions kept
const EYE = 2.3, OVER = 1;          // m over the rails: the driver's eye, and what of an obstacle is to be seen from there
const VIEW = 6;                     // m: one is taken as seen while the track between lies within this of the line of sight. Over 2,838 places of
                                    // the routes 9, 17, 22, 23 and 37 those so seen from 130 m were behind a building (IPR's, in plan) in 0.9 %, 9 % of all were
const VIEW_FAR = 250, VIEW_STEP = 10; // m: how far back it is looked, and in what steps
const REACT = 2, BRAKE = 1, SPARE = 8; // s, m/s², m: a driver's way to a stand behind a car: until the brakes are on, at service braking, short of it
const SPEED = 50, SPEED_BACK = 150; // km/h where no limit is known; m before the place the highest limit is taken over
const WAY_CELL = 40, WAY_STEP = 5, WAY_ONE = 15; // m: the lit ways' index, the steps our track is looked along for them, and those within this are one crossing

const AT = { x: 0, y: 0, hx: 0, hy: 0 }, Q = { x: 0, y: 0, hx: 0, hy: 0 }, W = walkPoint(), PLACES = [];
const hash = (text) => { let h = 0x811c9dc5; for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 0x01000193); return h | 0; };

export class CityObstacles {
  // `game`: src/rideGame.js; `ride`: src/freeRide.js; `rate`: obstacleRate(the menu's); `traffic`: the ride's
  // (src/traffic.js); `heads`: data/city.heads.json, or null: no one crosses on red; `rules`: CITY, or rulesOf the address's
  constructor({ game, ride, graph, rate, seed, traffic, heads = null, rules = CITY }) {
    Object.assign(this, { game, ride, rate, seed, traffic, rules });
    this.lit = litWays(heads);            // the walkers' ways with a light, in cells
    this.list = game.obstacles;           // those in the world (the autopilot's too)
    this.waiting = [];                    // drawn, not yet in the world
    this.way = trackView(graph, () => ride.route);
    this.gaps = [];                       // between the stops ahead: { key, no, a, b (m along the route), drawn }
    this.at = 0;                          // the first of them not behind us
    this.passes = new Map();              // off a run: how often each pair of stops was passed
    this.stops = null;                    // (the game's list of them the gaps were read from)
    this.start = ride.s; this.steps = 0;
    this.people = 0; this.made = 0;
    this.log = [];
    this.counts = { gaps: 0, between: 0, lights: 0, onRed: 0, parked: 0, pedestrian: 0, noLane: 0, hidden: 0, noWalk: 0, crowded: 0, tunnel: 0, late: 0, stayed: 0, edge: 0, drivenOn: 0, walkedOn: 0, hit: 0, bell: 0 };
    this.hf = (x, y) => traffic.ground.surface(x, y);
    traffic.things = this.list;
  }

  // one step, after our tram's (src/rideGame.js update)
  step(dt) {
    const G = this.game, tram = G.tram, s = this.ride.s, L = this.list;
    this.steps++;
    if (G.made === this.ride.made) {
      if (this.stops !== G.stops) this._route(s);
      this._ahead(s);
    }
    let n = 0;
    for (let i = 0; i < L.length; i++) {
      const ob = L[i];
      this._step(ob, s, tram, dt);
      if (ob.state === 'gone') { ob.there = false; ob.noted.end ??= 'gone'; continue; }
      L[n++] = ob;
    }
    L.length = n;
  }

  _step(ob, s, tram, dt) {
    const d = ob.s - s, parked = ob.type === 'parked', was = ob.state, G = this.game;
    if (was === 'idle') {
      if (d < -tram.length - LEFT) { this._letGo(ob); return; }
      if (!parked && setsOff(ob, d, tram.v) && (!this._clear(ob) || this._green(ob))) {
        ob.late = true;
        if (d < KEPT && tram.v > 1) { this.counts.stayed++; ob.noted.end = 'stayed'; this._letGo(ob); }
        return;
      }
    } else if (was === 'walking' && this._atEdge(ob, d, tram)) return;
    if (stepObstacle(ob, s, tram.v, dt, ob.rand, parked && was === 'idle' && this._held(ob, d, s, tram.v), this.rules) === 'heard') { this.counts.bell++; G.msg(t('msg.bellHeard'), 'info'); }
    if (parked && was !== 'leaving' && ob.state === 'leaving' && this._driveOn(ob)) return;
    if (meets(ob, s, tram.length, tram.v)) {
      ob.state = 'gone';
      this.counts.hit++;
      ob.noted.end = 'hit';
      G.collision(t(parked ? 'obj.parkedCar' : 'obj.pedestrian'), POINTS[ob.type]);
    } else if (ob.state === 'gone') { ob.noted.end = parked ? 'vanished' : 'across'; if (!parked) this._walkOn(ob, ob.far); }
    else if (ob.state === 'walking' || ob.state === 'leaving') this._pose(ob);
  }

  // whether a parked car's driver comes back for others than our tram near it: ours standing farther behind with cars between,
  // a timetable's tram standing for it, or a car that has stood behind it CARS_WAIT s
  _held(ob, d, s, v) {
    if (d >= SEEN && d < QUEUE && v < 0.1) for (const c of this.game.carsOnTrack) if (c.s > s && c.s < ob.s) return true;
    const T = this.traffic, trams = T._othersNow;
    if (trams) for (let i = 0; i < trams.length; i++) if (trams[i].by === ob && trams[i].v < 0.1) return true;
    for (let i = 0; i < T.cars.length; i++) { const c = T.cars[i]; if (c.active && c.waitFor === ob && c.stood >= CARS_WAIT) return true; }
    return false;
  }

  // whether the light of the one crossing on red is green for them now: then they are no jaywalker, and wait for the red
  _green(ob) { return !!ob.group && this.game.junctions?.walkGroup(ob.group)?.aspect(ob.group) === 'green'; }

  // whether a person may step out: no car and no timetable tram over their way, or so near it that it could not stop
  _clear(ob) {
    const T = this.traffic, p = this.way.at(ob.s, AT);
    for (let i = 0; i < T.cars.length; i++) {
      const c = T.cars[i];
      if (c.active && c.pose && comes(p, ob, c.pose, c.vNow ?? 0, c.half, 4)) return false;
    }
    const trams = T._othersNow || [];
    for (let i = 0; i < trams.length; i++) for (let k = 0; k < trams[i].boxes.length; k++) if (comes(p, ob, trams[i].boxes[k], trams[i].v, 7.2, TRAM_BRAKE, TRAM_GAIN)) return false;
    return true;
  }

  // whether a person coming to the track stops at its edge: our tram is alongside, or at the speed it has now it would be there
  // before they are across (3 m to spare). It need not brake for one who steps out after that, whatever the rails' grip.
  // Not one who comes there in the line's time (setsOff: 55 m and 2 s of the tram's way before SIDE, 2.6 s from there to
  // the edge, so 55 m less 0.7 s of its way are left): that is the line's walker, for whom the driver brakes. Only one held
  // back by the traffic (`late`), or before a tram that went faster since. They go on when it has passed or stands.
  // Decided once, as they come to the edge (`edge`: null before it): asked again, one already past it was drawn back to it
  _atEdge(ob, d, tram) {
    const lat = Math.abs(ob.lat), v = tram.v;
    if (ob.edge === false || ob.lat * ob.dir >= 0 || lat > EDGE || lat < EDGE - 0.5) return false;
    const stay = (d > -tram.length - 1 && d < Math.min(3 + (v * ACROSS) / (ob.rung ? HURRY : ob.speed), ob.late || ob.edge ? Infinity : 50 - 0.7 * v)) || (ob.edge === true && !this._clear(ob));
    if (stay && !ob.edge) this.counts.edge++;
    ob.edge = stay;
    ob.there = !stay; // (out of the others' way there)
    // (hurrying at the bell a step takes them 0.1 m past it: the autopilot then stood for them as they stood for it)
    if (stay) ob.lat = -ob.dir * EDGE;
    return stay;
  }

  // ------------------------------------------------------------------ the gaps between the stops, along the route as made
  _route(s) {
    const stops = this.game.stops, old = this.gaps, run = stops[0]?.n !== undefined, seen = new Map();
    for (let i = this.at; i < old.length; i++) if (old[i].b <= s) this._passed(old[i]);
    const kept = new Map(old.slice(this.at).map((g) => [g.key, g]));
    this.stops = stops; this.gaps = []; this.at = 0;
    for (let i = 0; i + 1 < stops.length; i++) {
      const p = stops[i], q = stops[i + 1];
      if (q.target <= s || (run && p.trip !== q.trip)) continue;
      const pair = `${p.id}>${q.id}`, k = run ? p.n : (this.passes.get(pair) || 0) + (seen.get(pair) || 0), key = run ? `run ${p.n}` : `${pair} ${k}`;
      seen.set(pair, (seen.get(pair) || 0) + 1);
      const g = kept.get(key) || { key, pair: run ? null : pair, no: run ? p.n + 1 : hash(key), a: 0, b: 0, from: p.name, to: q.name, drawn: false };
      g.a = p.target; g.b = q.target;
      this.gaps.push(g);
    }
    // (those drawn, where their gap lies now, or none of the route's any more; those in the world, where they still are on it)
    const on = new Set(this.gaps);
    this.waiting = this.waiting.filter((ob) => on.has(ob.gap));
    for (const ob of this.waiting) ob.s = ob.gap.a + ob.rel;
    for (const ob of this.list) {
      const p = this.way.at(ob.s, AT);
      if (Math.abs(p.x - ob.tx) + Math.abs(p.y - ob.ty) > 1) this._letGo(ob);
    }
  }
  _passed(g) { if (g.pair) this.passes.set(g.pair, (this.passes.get(g.pair) || 0) + 1); }

  _ahead(s) {
    const gaps = this.gaps;
    while (this.at < gaps.length && gaps[this.at].b <= s) this._passed(gaps[this.at++]);
    for (let i = this.at; i < gaps.length && gaps[i].a - s < DRAW; i++) if (!gaps[i].drawn) this._draw(gaps[i]);
    if (!this.waiting.length) return;
    // (at the start those near the tram too: nothing was drawn before them. Standing there, tried again by the steps: the
    // footways' tiles come in with the first frames)
    const fresh = s - this.start < 5, least = fresh ? NEAR_START : NEAR;
    let n = 0;
    for (let i = 0; i < this.waiting.length; i++) {
      const ob = this.waiting[i], d = ob.s - s;
      if (d < least) { this.counts.late++; this._note(ob, 'too near'); continue; }
      if (d <= ob.tryAt || (fresh && d <= (ob.type === 'parked' ? PLACE_CAR : PLACE) && this.steps % AGAIN === 1)) {
        const put = this._place(ob, d - AGAIN < least && !fresh);
        if (put === null) continue;
        if (put) { this._enter(ob); continue; }
        ob.tryAt = d - AGAIN;
      }
      this.waiting[n++] = ob;
    }
    this.waiting.length = n;
  }

  // what is between two stops: the line game's draws, on the gap's own stream
  _draw(g) {
    const G = this.game, N = this.counts, U = this.rules, rate = this.rate * U.rate, rand = rng((this.seed ^ 0x1311 ^ Math.imul(g.no, 0x9e3779b1)) | 0);
    const near = (s) => clearOf(s, G.switches, G.signals);
    g.drawn = true;
    N.gaps++;
    const take = (ob, kind) => { const o = this._made(ob, kind, g, rand); this.waiting.push(o); return o; };
    let one = betweenStops(rand, rate, g.a + FROM, g.b - TO, near, g.no & 0xffffff);
    if (one) {
      N.between++;
      let why = 'between';
      if (one.type === 'parked') {
        PLACES.length = 0;
        for (let s = g.a + FROM; s < g.b - TO; s += EVERY) if (!near(s) && this._laneAt(s)) PLACES.push(s);
        const n = PLACES.length, i = Math.floor(((one.s - g.a - FROM) / (g.b - TO - g.a - FROM)) * n);
        let s;
        for (let k = 0; k < 2 * n && s === undefined; k++) { // (the drawn one, then those nearest to it)
          const q = PLACES[i + (k % 2 ? -(k + 1) / 2 : k / 2)];
          if (q !== undefined && this.seenFrom(q, PARKED_LAT) >= stopWay(this._speed(q))) s = q;
        }
        if (s === undefined) { if (n) N.hidden++; else N.noLane++; one = newObstacle('pedestrian', one.model, one.s, -SIDE); why = n ? 'no lane in sight' : 'no car lane'; } else one.s = s;
      }
      take(one, why);
    }
    for (const w of this._litOver(g.a, g.b)) {
      N.lights++;
      const ob = atCrossing(rand, rate, w.s, this.traffic._trackLevel(this.ride.route, w.s) !== 0, U.light);
      if (ob) { N.onRed++; take(ob, 'on red').group = w.group; }
    }
  }

  // m/s: the highest speed allowed our tram coming to s
  _speed(s) {
    const L = this.game.lists;
    let v = 0;
    if (L) for (let d = 0; d <= SPEED_BACK && s - d >= 0; d += 10) v = Math.max(v, L.limitAt(s - d) || 0);
    return (v || SPEED) / 3.6;
  }

  // the ways of the walkers' lights that run over our track from a to b: [{ s, group }], one of those within WAY_ONE m
  _litOver(a, b) {
    const out = [], J = this.game.junctions;
    if (!J) return out;
    let p = this.way.at(a, AT), x = p.x, y = p.y;
    for (let s = a + WAY_STEP; s <= b; s += WAY_STEP) {
      p = this.way.at(s, AT);
      const cell = this.lit.get(`${Math.floor(p.x / WAY_CELL)},${Math.floor(p.y / WAY_CELL)}`);
      if (cell && !(out.length && s - out[out.length - 1].s < WAY_ONE)) for (const w of cell) if (over(x, y, p.x, p.y, w) && J.walkGroup(w.group)) { out.push({ s: s - WAY_STEP / 2, group: w.group }); break; }
      x = p.x; y = p.y;
    }
    return out;
  }

  // whether a marked crossing (a zebra or lights), over the road or the track, lies within CITY.apart m of a point
  _marked(x, y) {
    const r = this.rules.apart;
    for (const t of this.traffic.foot.byTile.values()) for (const c of t.crossings) if ((c.control === 'zebra' || c.control === 'signals') && Math.abs(c.x - x) < r && Math.hypot(c.x - x, c.y - y) < r) return true;
    return false;
  }

  // (what the city's have besides the rules' own fields, in one order; `walk`: a person is told from a car by it, src/waits.js)
  _made(ob, kind, gap, rand) {
    Object.assign(ob, { gap, rel: ob.s - gap.a, rand, kind, plate: 50000 + this.made++, tryAt: ob.type === 'parked' ? PLACE_CAR : PLACE, there: false, x: 0, y: 0, z: NaN, hx: 1, hy: 0, tx: 0, ty: 0, zx: Infinity, zy: 0,
      pose: { z: 0, pitch: 0, roll: 0 }, level: 0, noted: null, lane: null, laneS: 0, laneD: 0, near: null, far: null, group: null, edge: null, late: false, person: null, from: null, moved: 0, age: 0 });
    if (ob.type === 'pedestrian') { ob.walk = null; ob.person = { key: `obstacle ${++this.people}`, n: (hash(`${gap.key} ${kind}`) ^ ob.model) >>> 0 }; }
    return ob;
  }

  // one put at s on the route now, where it can stand there (the page's test and the console): it, or null
  put(type, s, { kind = 'put', model = 0, lat = -SIDE, seed = 1, group = null } = {}) {
    const ob = this._made(newObstacle(type, model, s, type === 'parked' ? PARKED_LAT : lat, this.people), kind, { key: `put ${s}`, a: s - LOOK - FROM, b: s + LOOK + TO, from: null, to: null }, rng(seed));
    ob.group = group;
    if (!this._place(ob, true)) return null;
    this._enter(ob);
    return ob;
  }

  // how far back along our way (m, at most VIEW_FAR) one at s, `lat` m left of the track, is in sight without a break: the track's
  // own bend and crest say it, as the buildings stand along it
  seenFrom(s, lat = 0) {
    const R = this.ride, p = this.way.at(s, AT), x = p.x - p.hy * lat, y = p.y + p.hx * lat, z = R.height(s) + OVER;
    for (let d = VIEW_STEP; d <= VIEW_FAR && s - d >= 0; d += VIEW_STEP) {
      const e = this.way.at(s - d, AT), ex = e.x, ey = e.y, ez = R.height(s - d) + EYE, len = Math.hypot(x - ex, y - ey) || 1, ux = (x - ex) / len, uy = (y - ey) / len;
      for (let k = VIEW_STEP; k < d; k += VIEW_STEP) {
        const q = this.way.at(s - k, AT), qx = q.x - ex, qy = q.y - ey;
        if (Math.abs(qx * uy - qy * ux) > VIEW || R.height(s - k) > ez + ((z - ez) * (d - k)) / d) return d - VIEW_STEP;
      }
    }
    return Math.min(VIEW_FAR, Math.floor(s / VIEW_STEP) * VIEW_STEP);
  }

  // ------------------------------------------------------------------ in the world
  // the lane our way on the rails or right beside them at s, nearest where a parked car stands: { lane, s, d }, or null
  _laneAt(s) {
    const T = this.traffic, p = this.way.at(s, AT), c = T.cell, z = this.ride.height(s);
    let best = null, off = Infinity;
    for (let i = Math.floor((p.x - 21) / c); i <= Math.floor((p.x + 21) / c); i++) for (let j = Math.floor((p.y - 21) / c); j <= Math.floor((p.y + 21) / c); j++) {
      const cell = T.index.get(`${i},${j}`);
      if (cell) for (const [kind, k] of cell) {
        if (kind !== 'r') continue;
        for (const lane of T.roads[k].lanes) {
          if (lane === best?.lane || lane.twin) continue; // (twin: one lane between the kerbs for both ways)
          const q0 = nearS(lane.path, p.x, p.y), q = lane.path.at(q0, Q), lat = (q.y - p.y) * p.hx - (q.x - p.x) * p.hy;
          if (q0 < LANE_END || lane.path.length - q0 < LANE_END || lat > LANE_LEFT || lat < -LANE_RIGHT || q.hx * p.hx + q.hy * p.hy < LANE_ALONG || Math.abs(lat - PARKED_LAT) >= off) continue;
          if (Math.abs((lane.road.hf ? lane.road.hf(q.x, q.y) : this.hf(q.x, q.y)) - z) > LEVEL_APART) continue;
          off = Math.abs(lat - PARKED_LAT); best = { lane, s: q0 };
        }
      }
    }
    return best;
  }

  // the footway nearest the track at s on one side (1: left): { walk, s, side (the walker's), lat, along (m on from s), x, y }, null with none
  // there, undefined with no footway held anywhere round it yet
  _footway(s, side) {
    const T = this.traffic, F = T.foot, p = this.way.at(s, AT), c = T.cell;
    let best = null, any = false;
    for (let i = Math.floor((p.x - 35) / c); i <= Math.floor((p.x + 35) / c); i++) for (let j = Math.floor((p.y - 35) / c); j <= Math.floor((p.y + 35) / c); j++) {
      const cell = F.cellAt(i, j);
      if (cell) for (const [walk] of cell) {
        any = true;
        if (walk.gone || walk.under || walk.plat || walk.cross) continue;
        const q = nearS(walk.path, p.x, p.y);
        for (let k = walk.offAt ? -1 : 1; k <= 1; k += 2) {
          const as = { walk, side: walk.offAt ? 0.3 * k : 0, carry: null, walked: 0 }, w = walkAt(as, q, W), dx = w.x - p.x, dy = w.y - p.y;
          const lat = dy * p.hx - dx * p.hy, along = dx * p.hx + dy * p.hy, away = lat * side;
          if (away < WALK_NEAR || away > WALK_FAR || Math.abs(along) > WALK_ASIDE || (best && away >= Math.abs(best.lat))) continue;
          best = { walk, s: q, side: as.side, lat, along, x: w.x, y: w.y };
        }
      }
    }
    return best || (any ? null : undefined);
  }

  // put it where it stands: true; false: not yet (the tiles are not held, a car is there); null: not at all. `last`: no
  // more tries
  _place(ob, last) {
    const T = this.traffic, N = this.counts;
    ob.level = T._trackLevel(this.ride.route, ob.s);
    if (ob.type === 'parked') {
      const L = this._laneAt(ob.s), p = this.way.at(ob.s, AT);
      if (!L) { N.noLane++; this._note(ob, 'the lane is gone'); return null; } // (the route went another way since)
      const x = p.x - p.hy * ob.lat, y = p.y + p.hx * ob.lat;
      if (this._crowd(x, y, L.lane, ob.half)) { if (last) { N.crowded++; this._note(ob, 'no room among the cars'); return null; } return false; }
      const s = nearS(L.lane.path, x, y), q = L.lane.path.at(s, Q);
      ob.lane = L.lane; ob.laneS = s; ob.laneD = (x - q.x) * q.hy - (y - q.y) * q.hx;
      ob.from = 'lane';
      return true;
    }
    if (ob.level < 0) { N.tunnel++; this._note(ob, 'in a tunnel'); return null; }
    // (the line's side first, then the other; between two stops then the places round it. At a light they stay at it)
    const side = Math.sign(ob.lat), G = this.game, g = ob.gap, stays = ob.kind === 'on red' || ob.kind === 'put';
    let f = null, no = 'no footway there';
    for (let k = 0; k <= (stays ? 0 : LOOK / 10) && !f; k++) for (let b = k ? 2 : 1; b > 0 && !f; b--) {
      const s = ob.s + (b === 2 ? -10 : 10) * k;
      if (k && (s < g.a + FROM || s > g.b - TO || s - this.ride.s < (this.ride.s - this.start < 5 ? NEAR_START : NEAR) || clearOf(s, G.switches, G.signals))) continue;
      for (let o = 1; o >= -1 && !f; o -= 2) {
        f = this._footway(s, side * o);
        if (f === undefined && !last) return false;
      }
      if (!f) continue;
      if (!stays && this._marked(f.x, f.y)) { f = null; no = 'a crossing near'; continue; }
      if (ob.kind !== 'put' && this.seenFrom(s) < setOff(this._speed(s))) { f = null; no = 'not in sight'; continue; }
      ob.moved = s - ob.s; ob.s = s;
    }
    if (!f) { N.noWalk++; this._note(ob, no); return null; }
    if (ob.kind !== 'on red') { ob.s += f.along; ob.moved += f.along; } // (level with it; at a light they stay at the crossing)
    ob.near = f; ob.lat = f.lat;
    ob.far = this._footway(ob.s, -Math.sign(f.lat)) || null;
    if (ob.far) ob.past = Math.abs(ob.far.lat);
    ob.lead = (Math.abs(f.lat) - SIDE) / PACE;
    ob.turn = f.lat < 0 ? Math.PI / 2 : -Math.PI / 2;
    ob.from = 'footway';
    return true;
  }

  // whether a car or a tram is within CROWD m of a point on `lane` where a car half long would stand, or comes to it too near to
  // stop: along the lane, or straight on
  _crowd(x, y, lane, half) {
    const T = this.traffic, at = nearS(lane.path, x, y);
    const near = (b, v, l, brake, along = null) => {
      const dx = x - b.x, dy = y - b.y, u = along ?? dx * b.hx + dy * b.hy;
      return Math.hypot(dx, dy) < CROWD || (u > 0 && u - l - half < 2 + v + (v * v) / (2 * brake) && (along !== null || Math.abs(dy * b.hx - dx * b.hy) < 3));
    };
    if (T.cars.some((c) => c.active && c.pose && near(c.pose, c.vNow ?? 0, c.half, CAR_BRAKE, c.path === lane.path ? at - c.s : null))) return true;
    return (T._othersNow || []).some((o) => o.boxes.some((b) => near(b, o.v, 7.2, TRAM_BRAKE)));
  }

  _enter(ob) {
    const p = this.way.at(ob.s, AT);
    ob.tx = p.x; ob.ty = p.y; // (the track there: the route made again passes there still, or it does not)
    this.counts[ob.type]++;
    this._pose(ob);
    this.list.push(ob);
    this._note(ob, null);
  }

  // where it is now: x, y, z, its heading; `there`: in the way of the others
  _pose(ob) {
    const p = this.way.at(ob.s, AT), c = Math.cos(ob.turn), n = Math.sin(ob.turn);
    ob.x = p.x - p.hy * ob.lat; ob.y = p.y + p.hx * ob.lat;
    ob.hx = p.hx * c - p.hy * n; ob.hy = p.hy * c + p.hx * n;
    if (ob.state === 'leaving') { ob.tx = p.x; ob.ty = p.y; } // (it drives on by the line's rule)
    if (ob.type === 'parked') {
      ob.there = true;
      if (ob.lane && ob.state !== 'leaving') { const q = ob.lane.path.at(ob.laneS, Q); ob.hx = q.hx; ob.hy = q.hy; }
      carPose(ob.lane?.road.hf || this.hf, ob.x, ob.y, ob.hx, ob.hy, ob.carType.wheelbase / 2, ob.carType.track / 2, ob.pose);
      ob.z = ob.pose.z;
      return;
    }
    ob.there = ob.state === 'walking';
    if (Math.abs(ob.x - ob.zx) + Math.abs(ob.y - ob.zy) < 0.3) return; // (the ground's height again after 0.3 m, as the walkers')
    ob.zx = ob.x; ob.zy = ob.y;
    // (on the rails their height, off them the ground's; on a bridge or in a tunnel the track's all the way)
    const h = this.ride.height(ob.s), k = Math.max(0, Math.min(1, Math.abs(ob.lat) / 1.5 - 1));
    ob.z = !ob.level && k > 0 ? h + (this.hf(ob.x, ob.y) - h) * k : h;
  }

  // ------------------------------------------------------------------ on into the traffic
  // a parked car driven off by its driver: a car of the traffic; false where it stands on no lane
  _driveOn(ob) {
    if (!ob.lane) return false;
    this.traffic.carAt(ob.lane, ob.laneS, ob.laneD, ob.model, ob.carType, ob.rand);
    ob.state = 'gone';
    ob.noted.end ??= 'drove on';
    this.counts.drivenOn++;
    return true;
  }
  // a person across, or staying where they stood: one of the traffic's walkers on that footway, from where they are
  _walkOn(ob, f) {
    const T = this.traffic;
    ob.state = 'gone';
    if (!f || f.walk.gone) return;
    const w = T.walkerAt(f.walk, f.s, ob.rand() < 0.5 ? 1 : -1, null, 1, ob.person, ob.rand);
    if (!w) return;
    w.side = f.side;
    w.carry = [ob.x - f.x, ob.y - f.y]; w.carryAt = 0;
    this.counts.walkedOn++;
  }
  _letGo(ob) {
    ob.noted.end ??= 'not met';
    if (ob.type === 'parked') this._driveOn(ob); else this._walkOn(ob, ob.near);
    ob.state = 'gone';
  }

  // what was decided for one: of which gap, its kind, where it stands and by what (a car lane, a footway, the line's rule), or
  // `no`: why it is not there; how far `ahead` it was put, from how far back it is in sight (`seen`), and how it ended (`end`:
  // drove on, across, hit, stayed (held back by the traffic), not met (let go behind us or off our way), vanished)
  _note(ob, no) {
    const L = this.ride.line, r = (v) => Math.round(v * 10) / 10;
    this.log.push({ from: ob.gap.from, to: ob.gap.to, type: ob.type, why: ob.kind, at: r(ob.s - (this.game.onRun && L ? L.s0 : 0)), moved: r(ob.moved), lat: r(ob.lat), by: ob.from, x: r(ob.x), y: r(ob.y), no,
      ahead: r(ob.s - this.ride.s), seen: no ? null : this.seenFrom(ob.s, ob.type === 'parked' ? ob.lat : 0), end: null });
    ob.noted = this.log[this.log.length - 1];
    if (this.log.length > LOG) this.log.shift();
  }
  // F8's line: the next one ahead
  describe() {
    let o = null;
    for (const ob of this.list) if (ob.s > this.ride.s && (!o || ob.s < o.s)) o = ob;
    if (!o) return `obstacles: none within ${PLACE} m, ${this.waiting.length} drawn farther on\n`;
    return `${o.type === 'parked' ? 'a parked car' : 'a person'} in ${Math.round(o.s - this.ride.s)} m: ${o.state}${o.rung ? ', the bell heard' : ''}; ${o.kind}, from a ${o.from}, in sight from ${o.noted.seen} m\n`;
  }
}

// m a tram going v m/s needs to stand behind a car its driver sees; and m from a walker at which they set off (src/obstacles.js setsOff)
const stopWay = (v) => REACT * v + (v * v) / (2 * BRAKE) + SPARE;
const setOff = (v) => 55 + 2 * v;

// the walkers' ways with a light of data/city.heads.json (each a stretch from kerb to kerb), in cells of WAY_CELL m: { group, x, y, u, v }
function litWays(file) {
  const cells = new Map();
  for (const h of file?.heads || []) {
    if (h.kind !== 'walk' || !h.stop || !h.faces || h.stop[0] > h.faces[0]) continue; // (each way's two heads have its two ends)
    const w = { group: h.group, x: h.stop[0], y: h.stop[1], u: h.faces[0], v: h.faces[1] }, c = (z) => Math.floor(z / WAY_CELL);
    for (let i = c(Math.min(w.x, w.u) - WAY_STEP); i <= c(Math.max(w.x, w.u) + WAY_STEP); i++) for (let j = c(Math.min(w.y, w.v) - WAY_STEP); j <= c(Math.max(w.y, w.v) + WAY_STEP); j++) {
      const k = `${i},${j}`;
      if (!cells.has(k)) cells.set(k, []);
      cells.get(k).push(w);
    }
  }
  return cells;
}
// whether the stretch from (ax, ay) to (bx, by) of our track meets the way w
function over(ax, ay, bx, by, w) {
  const side = (px, py, qx, qy, x, y) => (qx - px) * (y - py) - (qy - py) * (x - px);
  return side(ax, ay, bx, by, w.x, w.y) * side(ax, ay, bx, by, w.u, w.v) <= 0 && side(w.x, w.y, w.u, w.v, ax, ay) * side(w.x, w.y, w.u, w.v, bx, by) <= 0;
}

// whether a body (its middle and heading in b, half its length, v m/s, braking at `brake`) is over the way of `ob` across the
// track at p, or comes to it too near to stop, or (`gain`: going, and faster by that much) before they are past it
function comes(p, ob, b, v, half, brake, gain = 0) {
  const along = b.hx * p.hx + b.hy * p.hy;
  if (Math.abs(along) < 0.3) return false;
  const u = ((p.x - b.x) * p.hx + (p.y - b.y) * p.hy) / along; // (m along its heading to that way)
  if (u < -half - 0.5) return false;
  const lat = (b.y + u * b.hy - p.y) * p.hx - (b.x + u * b.hx - p.x) * p.hy, dir = ob.lat < 0 ? 1 : -1;
  const t = gain && v > 0.3 ? (Math.abs(lat - ob.lat) + 2) / PACE : 0; // (s until they are past it)
  if (u - half > 1 + Math.max(v + (v * v) / (2 * brake), v * t + (gain * t * t) / 2)) return false;
  return (lat - ob.lat) * dir > -1 && lat * dir < ob.past + 1;
}
