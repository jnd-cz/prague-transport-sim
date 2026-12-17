// SPDX-License-Identifier: AGPL-3.0-or-later
// A tram set's passengers (#249 step 2): the passenger lab's boarding controller (boarding-state.js) for each car, on the game's T3
// saloon (assets/passengers/t3-saloon.json, tools/saloon.py --game: 24 seats and 81 standing places, the maintainer's 105 shown a car), behind the
// game's counts (src/game.js). Everything here is in the cars' own frames, never the world's; nothing is drawn (step 3 draws it).
//
// The maintainer's rules (#249):
// - about one boarder in five wishes to stand though seats are free (STAND_SHARE, a trait drawn from the game's seeded stream);
// - who alights: the passengers nearest a door by walking (boarding-state.js alight's nearest), the counted ones first;
// - a seat come free by a door whose exchange is over goes to the nearest standing passenger who does not wish to stand, walking at
//   RESEAT_SPEED round the others, also while the tram drives;
// - above the places shown, up to the car's declared capacity (the crush load), passengers are counted only: they climb the steps
//   like the others and join the count at their head, and leave first, from the doorways, through the doors in turn.
// - (2026-11-26) those alighting at a stop get ready as the tram comes near it: to their doors' doorway places (ready).
// - (2026-11-29) those boarding wait beside their door, in rows along the platform as deep as it allows (ASIDE, waitDepth), and
//   step in front of it when their turn comes: the doorway is kept for those getting off, who go straight out of it.
// - (2026-11-26, Dveře I: only the first car's front door, by the driver; those waiting walk to it and get on there, those to alight
//   leave through it) with the front door alone open, everyone bound for another door goes to it: onlyDoor, gather.
// - (2026-11-30, #942) no dead time at the doors: a door's boarders step up once its last alighter's foot is off the steps, straight
//   from where they wait; the doors are passable from 80 % open (src/game.js DOOR_PASSABLE) and those alighting walk to the landing
//   while the leaves open; the doors may start closing once the doorway is clear (clear: everyone past the leaves' line, not the
//   steps; on a low-floor car they would be on the saloon floor at once); one who walked or ran in joins from where they are at
//   their own pace (approach), a runner at their run.
// A passenger is aboard from the head of the entry steps in to their foot out (a.aboard): the counts change there, which is where
// the game's crossings are (update's list) and what the autopilot waits for.
import { createBoardingController } from './boarding-state.js';
import { GAME_PACE } from './exit-flow.js';
import { createSaloonNavigator } from './saloon-navigation.js';

export const STAND_SHARE = 0.2; // (the maintainer's rule, #249; revisited with journeys, #40)
export const RESEAT_SPEED = 0.8; // m/s: a slow walk to a seat inside
// (#249 step 4) the stop this near (m), those alighting there get up and go to their door's doorway places, one a door every
// READY_GAP s at READY_SPEED (a walk in a moving tram, as RESEAT_SPEED): src/game.js. The distance as the maintainer asked it measured
// (2026-11-26: how far out they set off with the tram coming at 50 km/h and braking on the highest step): getting ready takes at most about 10 s (two cars, 38 % alighting, the most the game draws: 8.2-9.9 s at 100 aboard,
// less below and above, where the doorways are full); the set braking on step 5 from 50 km/h covers 69-84 m in its last 10 s
// and 97-112 m in its last 12 s (empty to full). It was 120 m: those 12 s at the hardest braking; with the autopilot (lines 17 and 22,
// 69 stops) the tram stood 15.9 s after at the soonest, everyone at the doors after 8.1 s at most. 100 m since the maintainer's
// word of 2026-11-29 ("the passengers getting ready to get off to go to the doors at 100 meters before the stop"; #249).
export const READY_DIST = 100;
export const READY_SPEED = 0.8;
export const READY_GAP = 0.8;
const RESEAT_EVERY = 1; // s between the looks for free seats
const RESEAT_TRIES = 3; // ways looked for a look and a car (saloon-navigation.js: about a millisecond each)
// (2026-11-29) where those boarding wait (src/passengers/boarding-state.js aside, in the cars' frame: z m right of the car's middle,
// x along it): rows 0.57, 1.17 and 1.77 m out from the platform's edge (1.33 m), no deeper than the stop allows (waitDepth); the
// nearest 0.95 m from the door's middle (its leaves 0.73 m, those getting off 0.34 m either side of it, 0.28 m each of their
// width), then every 0.6 m (the body outline's 0.56 m); 1.95 m along at most beside a door with none of the car's own beyond; each
// in turn steps to 2.0 m out in front of their stream, then up to the steps; from where they stood at the stop (src/game.js) and
// on to the door's front at a brisk 1.3 m/s (the lab's queue moves up at 0.85, as they do within 0.7 m of their place; the lab's
// boarders walk to the steps at 0.95: at a stop where our tram stood 35 m short of the sign, behind another, those waiting by the
// sign walked up to 30 m back to it)
const ASIDE = { rows: [1.9, 2.5, 3.1], first: 0.95, step: 0.6, cap: 1.95, front: 2.0, approach: 1.3 };

// The same figure from the street or the stop's crowd, through a change of car and on to the
// footway at the destination. Someone first seen inside takes the car and actor's original look.
export function passengerPerson(k, a) {
  return a.person ?? a.who?.person ?? { key: a.who ?? a.id,
    n: a.who?.look ?? ((Math.imul(k + 1, 0x9e3779b1) ^ Math.imul(a.index, 0x85ebca6b)) >>> 0) };
}

// layout: the saloon; cars; crush: a car's declared capacity (src/tram.js T3.crushCapacity); rand: the game's seeded stream for the
// passengers (src/random.js); onDepart(car, actor): the core has finished their walk out of the doorway
export function createConsist(layout, { cars, crush, rand, onDepart = null }) {
  const shown = layout.seats.length + layout.standing.places.length, extra = Math.max(0, crush - shown);
  const set = [], platform = [], crossings = [];
  const tally = { start: 0, in: 0, out: 0 };
  let reseatT = 0;
  const actorsOf = (car) => car.c.actors.values();
  // (aboard: on the floor, the counted ones with them; incoming: boarders not yet up the steps; outgoing: aboard and to alight)
  const aboard = (car) => { let n = car.counted; for (const a of actorsOf(car)) if (a.aboard) n++; return n; };
  const incoming = (car) => { let n = 0; for (const a of actorsOf(car)) if (!a.aboard && !a.exiting) n++; return n; };
  const outgoing = (car) => { let n = 0; for (const a of actorsOf(car)) if (a.aboard && (a.exiting || a.stage === 'exit queue' || a.alightOnArrive)) n++; return n; };
  let readied = null; // (#249 step 4: who alights at the stop ahead, chosen when it came near: { n, cars: [{ ids, counted }] })
  const room = (car) => crush - aboard(car) - incoming(car) + outgoing(car);
  // (the ways round the others to a freed seat, one grid for the cars: its ids are the cars' own)
  const navigator = layout.navigation ? createSaloonNavigator(layout) : null;
  for (let k = 0; k < cars; k++) {
    // Riders above the visible capacity leave the steps and return there when alighting.
    const car = { k, hidden: [], get counted() { return this.hidden.length; }, flight: 0 };
    car.c = createBoardingController(layout, {
      vehicleId: `car${k + 1}`, exitPace: GAME_PACE, prepareStops: false, keepEvents: false, navigator, aside: ASIDE,
      // (a boarder with no place left: counted, if nobody is still to leave the car and its count has room)
      overflow: () => { if (outgoing(car) > 0 || car.counted + car.flight >= extra) return false; car.flight++; return true; },
      onEvent: (type, a) => {
        if (type === 'board-door-clear') { tally.in++; crossings.push({ dir: 'in', tag: a.tag, car: k, lane: a.channel }); }
        else if (type === 'exit-door-clear') { tally.out++; crossings.push({ dir: 'out', car: k, lane: a.channel }); }
        else if (type === 'departed') onDepart?.(k, a);
        else if (type === 'counted') { car.flight--; car.hidden.push(passengerPerson(k, a)); }
      },
    });
    set.push(car);
  }
  const stands = () => rand() < STAND_SHARE;

  // n of those aboard and not yet leaving: the nearest to a door in the whole set by walking, the counted ones first (in the
  // doorways), one car after another. Per car: { ids, counted }
  function choose(n) {
    const pick = [];
    for (const car of set) {
      for (let i = 0; i < car.counted; i++) pick.push({ car, d: -1, i });
      for (const a of actorsOf(car)) if ((a.stage === 'seated' || a.stage === 'standing') && !a.counted) pick.push({ car, d: car.c.doorDistance(a), i: a.index, id: a.id });
    }
    pick.sort((x, y) => x.d - y.d || x.i - y.i || x.car.k - y.car.k);
    const out = set.map(() => ({ ids: new Set(), counted: 0 }));
    for (const p of pick.slice(0, n)) { if (p.d < 0) out[p.car.k].counted++; else out[p.car.k].ids.add(p.id); }
    return out;
  }

  // (#249, Dveře I: the one door open, { car, door, spacing: m between the cars' middles }, else null: all of them)
  let only = null;

  // the boarders not yet given a car go to the one with the most room (the fewest coming, then the front first); one who walked or
  // ran in while the tram stood to the door they came to (src/game.js _spawnWalker); one of the stop's crowd to the door the game
  // chose near them (soft: to the car with the most room if theirs has none), from where they stand (x, z in their car's frame,
  // the cars' middles `pitch` apart: in another car's frame, moved by it); with one door open, to it
  function assign() {
    const most = () => set.filter((c) => room(c) > 0).sort((x, y) => room(y) - room(x) || incoming(x) - incoming(y) || x.k - y.k)[0];
    for (let i = 0; i < platform.length;) {
      const b = platform[i];
      const car = only ? (room(set[only.car]) > 0 ? set[only.car] : null) : b.car != null ? (room(set[b.car]) > 0 ? set[b.car] : b.soft ? most() : null)
        : most();
      if (!car) { i++; continue; }
      const door = only ? only.door : car.k === b.car ? b.door : null;
      const at = b.x != null ? { x: b.x - (car.k - b.car) * b.pitch, z: b.z } : null;
      car.c.enqueue(1, null, door, { waitForPlace: true, extra: { tag: b.tag, stands: b.stands, runner: b.car != null && !b.soft, who: b.who, person: b.person, spot: b.spot ?? null, approach: b.approach ?? undefined, from: b.from ?? undefined, ...at } });
      platform.splice(i, 1);
    }
  }

  // (#249, Dveře I) with one door open, those bound for the others go to it: in its car the boarders not yet on the steps and the
  // alighters not yet set off (boarding-state.js redirect); the boarders of the other cars leave them and queue at it, from where
  // they stand (in its car's frame: the cars' middles `spacing` apart, on a straight platform), with who they were (`from`: their
  // figure walks on, src/passengerView.js). The alighters of the other cars stay aboard: no way through to it
  function gather() {
    const to = set[only.car];
    to.c.redirect(() => true, only.door);
    for (const car of set) {
      if (car === to) continue;
      for (const a of car.c.abandon()) {
        if (a.counted) car.flight--;
        to.c.enqueue(1, null, only.door, { waitForPlace: true, extra: { tag: a.tag, stands: a.stands, runner: a.runner, who: a.who, person: passengerPerson(car.k, a), from: a.id, spot: a.spot ?? null, approach: a.approach,
          x: a.x - (car.k - to.k) * only.spacing, y: a.y, z: a.z, heading: a.heading, distanceMetres: a.distanceMetres } });
      }
    }
  }

  return {
    cars: set, shown, extra,
    // n passengers on board at the start, spread over the cars; the number now on board
    load(n) {
      for (let k = 0; k < cars; k++) {
        const car = set[k], m = Math.floor(n / cars) + (k < n % cars ? 1 : 0), placed = car.c.seatAboard(m, { rand, stands });
        car.hidden.length += Math.min(extra, m - placed);
      }
      tally.start = this.aboard;
      return tally.start;
    },
    get aboard() { return set.reduce((n, car) => n + aboard(car), 0); },
    // Crossings at the doors, counted separately even when one boards as another steps off (tools/bench/stops.js).
    get boarded() { return tally.in; },
    get alighted() { return tally.out; },
    // passengers still to alight (scheduled, not yet down the steps), and boarders of a stop's tag not yet up them
    get toAlight() { return set.reduce((n, car) => n + outgoing(car), 0); },
    waiting(tag) {
      let n = platform.filter((b) => b.tag === tag).length;
      for (const car of set) for (const a of actorsOf(car)) if (!a.aboard && !a.exiting && a.tag === tag) n++;
      return n;
    },
    // n boarders of a stop (tag) on the platform; car and door for one who came while the tram stood there (walking or running), and who
    // they were (src/game.js: their figure walks on as the boarder, src/passengerView.js; queued at once, so that it does in the
    // same step); for one of the stop's crowd (#249) the door near them (soft), where they stand (x, z in that car's frame; pitch: m
    // between the cars' middles) and their place in the crowd (spot: src/platformRules.js crowdPlaces, the figure drawn there)
    // (#942: approach, m/s: one who walked or ran in goes on to the steps at their own pace, a runner at their run)
    // (#945: from, one taken off a door by takeWaiting and bound again: the same figure on, src/passengerView.js)
    board(n, tag, { car = null, door = null, who = null, person = null, soft = false, x = null, z = null, spot = null, pitch = 0, approach = null, from = null } = {}) {
      for (let i = 0; i < n; i++) platform.push({ tag, car, door, who, person, soft, x, z, spot, pitch, approach, from, stands: stands() });
      if (who) assign();
    },
    // (#945) the stop's crowd still on the platform (not those who walked or ran in), taken off their doors to be bound again from
    // where they stand: [{ car, x, z (in that car's frame), spot, id }]; the places they held are freed
    takeWaiting(tag) {
      const out = [];
      for (const car of set) for (const a of car.c.abandon((a) => a.tag === tag && !a.who)) { if (a.counted) car.flight--; out.push({ car: car.k, x: a.x, z: a.z, spot: a.spot ?? null, person: passengerPerson(car.k, a), id: a.id }); }
      return out;
    },
    // n of those aboard and not yet leaving alight: the nearest to a door in the whole set by walking, the counted ones first
    // (in the doorways), one car after another; the number scheduled
    // (the ones chosen when the stop came near, if it was this many: ready)
    alight(n) {
      const chosen = readied?.n === n ? readied.cars : choose(n);
      readied = null;
      let total = 0;
      for (const car of set) {
        const { ids, counted } = chosen[car.k];
        total += car.c.alight(ids.size, { nearest: true, counted, people: car.hidden.splice(0, counted), ids });
      }
      return total;
    },
    // (#249 step 4: those getting off at the stop made ready to go once the doors open) the stop ahead near: the n who will alight there chosen now, as alight would choose them, and those of them who can
    // go to a free doorway place of their door (boarding-state.js ready); alight(n) at the stop takes the same ones. The number
    // setting off
    ready(n) {
      readied = { n, cars: choose(n) };
      let moving = 0;
      for (const car of set) moving += car.c.ready(readied.cars[car.k].ids, { speed: READY_SPEED, gap: READY_GAP });
      return moving;
    },
    // the boarders of a stop not yet on the steps go home (the tram leaves the stop without them); the number
    // (out: an array for who those gone were, src/game.js: one who walked or ran in goes back to the platform)
    abandon(tag, out = null) {
      let n = 0;
      for (let i = platform.length - 1; i >= 0; i--) if (platform[i].tag === tag) { if (platform[i].who) out?.push(platform[i].who); platform.splice(i, 1); n++; }
      for (const car of set) for (const a of car.c.abandon((a) => a.tag === tag)) { n++; if (a.counted) car.flight--; if (a.who) out?.push(a.who); }
      return n;
    },
    // the boarders of a stop at the doors and not yet on the steps, left where they are (the doors closed on them: they wait at
    // them and get on when they open again, #249); the passengers
    outside(tag) { return set.flatMap((car) => car.c.outside((a) => a.tag === tag)); },
    // boarders waiting on the platform with no room in any car they can get into and nobody left to alight there
    get full() { return platform.length > 0 && (only ? [set[only.car]] : set).every((c) => room(c) <= 0 && outgoing(c) === 0); },
    // (#249, 2026-11-29) those boarding wait no deeper than z m right of the cars' middle (the stop's platform, src/platformRules.js
    // stopWalk): its rows that fit, the first always
    waitDepth(z) { for (const car of set) car.c.waitDepth(z); },
    // (#945) the set moved dx m on: the boarders on the platform stay where they stand in the world (boarding-state.js shift)
    shift(dx) { for (const b of platform) if (b.x != null) b.x -= dx; for (const car of set) car.c.shift(dx); },
    // (#945) nobody let onto the steps while v (the crowd bound as the tram rolls in, until the stop's alighters are set)
    hold(v) { for (const car of set) car.c.hold(v); },
    // (#945) the way the set has still to go to where it will stand: those beside the doors make for the places beside them there
    lead(d) { for (const car of set) car.c.setLead(d); },
    // (#249, Dveře I) the first car's door `door` alone open (the others shut; spacing: m between the cars' middles), or with null all
    // of them: those bound for the others go to it (gather), from now until all open
    onlyDoor(door, spacing = 0) { only = door ? { car: 0, door, spacing } : null; },
    get only() { return only; },
    // those of a stop still on the platform stay there (the set is full); the number
    leaveFull(tag) {
      let n = 0;
      for (let i = platform.length - 1; i >= 0; i--) if (platform[i].tag === tag) { platform.splice(i, 1); n++; }
      return n;
    },
    // (#942) the boarders of a stop not yet past the leaves' line (queued, approaching, or on the steps above the lowest step's inner
    // edge): those the doors would close on; the passengers
    shutOn(tag) { return set.flatMap((car) => car.c.atDoor((a) => a.tag === tag)); },
    // (#942) the doorway clear of a stop's exchange: nobody of the stop still to board or not yet past the leaves' line, nobody
    // alighting not yet past it outward (the maintainer, 2026-11-30: the doors may start closing then; those past the line finish
    // their way while they close)
    clear(tag) { return !platform.some((b) => b.tag === tag) && set.every((car) => car.c.atDoor((a) => a.tag === tag).length === 0 && car.c.leaving().length === 0); },
    // a step of dt s; open: the doors are open with the tram standing at the stop (new crossings only then): true, false, or per car
    // its doors' ({ Front: true }: that one alone; a car left out: none); opening (#942): likewise, the doors on their way open and
    // not yet passable (the alighters walk to the landing and wait). The crossings in it:
    // [{ dir: 'in' | 'out', tag, car, lane (the door's stream, as 'Front:1') }]
    update(dt, open, opening = false) {
      crossings.length = 0;
      if (only) gather();
      assign();
      for (const car of set) car.c.update(dt, { doorsOpen: typeof open === 'boolean' ? open : open[car.k] ?? false, doorsOpening: typeof opening === 'boolean' ? opening : opening[car.k] ?? false });
      if ((reseatT += dt) >= RESEAT_EVERY) {
        reseatT = 0;
        for (const car of set) car.c.reseat({ speed: RESEAT_SPEED, tries: RESEAT_TRIES });
      }
      return crossings;
    },
    // what is wrong with the counts and places (nothing: []): the count from the start and the crossings against the passengers on
    // board, every place's holder there and holding it, every settled passenger's place theirs, the counted ones within the car's room
    check() {
      const bad = [], total = this.aboard;
      if (tally.start + tally.in - tally.out !== total) bad.push(`count ${tally.start} + ${tally.in} in - ${tally.out} out != ${total} aboard`);
      for (const car of set) {
        const { actors, ledger, standingLedger } = car.c;
        for (const [l, key] of [[ledger, 'seatId'], [standingLedger, 'standingId']]) {
          for (const p of l.seats) {
            if (p.status === 'free') continue;
            const a = actors.get(p.passengerId);
            if (!a) bad.push(`car ${car.k + 1}: ${p.id} held by ${p.passengerId}, who is not there`);
            else if (a[key] !== p.id && a.reseatFrom !== p.id && a.readyPlace !== p.id) bad.push(`car ${car.k + 1}: ${p.id} held by ${a.id}, whose place is ${a[key]}`);
          }
        }
        for (const a of actors.values()) {
          if (a.counted || (a.stage !== 'seated' && a.stage !== 'standing')) continue;
          const p = (a.seatId ? ledger : standingLedger).seats.find((s) => s.id === (a.seatId ?? a.standingId));
          if (!p || p.passengerId !== a.id || p.status !== 'occupied') bad.push(`car ${car.k + 1}: ${a.id} ${a.stage} at ${a.seatId ?? a.standingId}, not theirs`);
        }
        if (car.counted < 0 || car.flight < 0 || car.counted + car.flight > extra) bad.push(`car ${car.k + 1}: counted ${car.counted}, coming ${car.flight}`);
        if (aboard(car) > crush) bad.push(`car ${car.k + 1}: ${aboard(car)} aboard, over ${crush}`);
      }
      return bad;
    },
  };
}
