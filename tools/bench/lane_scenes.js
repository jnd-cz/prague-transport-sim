// SPDX-License-Identifier: AGPL-3.0-or-later
// Streets of several lanes a way before a junction, for the cars that change lane to reach their turn (#1508,
// src/laneChange.js): built in code in the city's format and driven on the traffic core, as tools/bench/scenes.js's
// scenes are (tools/test_lane_change.py plays them, each with the rules and with one of them taken out).
//
// The street runs east along y 0 to its stop line at x 0, 290 m of it, its lanes 3.2 m wide from the driver's left; past
// the junction one street goes on east (edge 1), one north, to the left (edge 2), and one south, to the right (edge 3).
import { build, addCar, run, state } from './scenes.js';
import { RoadHeights } from '../../src/roadHeights.js';

const START = -290, W = 3.2, AHEAD = 1, LEFT = 2, RIGHT = 3;

// `lanes`: how many; `turns`: per lane, from the left, the edges it leads into; `from`: per lane the x it begins at (null:
// the street's start), its strip's; `gap`: [x from, x to, m] an island between the first two lanes (the first moved left)
function street({ lanes = 2, turns = [[LEFT], [AHEAD]], from = [], gap = null } = {}) {
  const L = { edge: [], dir: [], i: [], kind: [], off: [], w: [], from: [], to: [] }, ends = [];
  const lane = (edge, i, p, len, off, begin = 0) => {
    L.edge.push(edge); L.dir.push(1); L.i.push(i); L.kind.push(0); L.off.push(off); L.w.push(W * 100); L.from.push(begin * 100); L.to.push(len * 100);
    const [[x0, y0], [x1, y1]] = p, hx = (x1 - x0) / len, hy = (y1 - y0) / len, o = (typeof off === 'number' ? off : off[off.length - 1]) / 100;
    ends.push({ edge, a: [x0 + hy * o, y0 - hx * o], b: [x1 + hy * o, y1 - hx * o], h: [hx, hy] });
  };
  const edges = [[[START, 0], [0, 0]], [[24, 0], [174, 0]], [[12, 12], [12, 112]], [[12, -12], [12, -112]]];
  const long = (p) => Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]);
  for (let i = 0; i < lanes; i++) {
    const off = Math.round((i - (lanes - 1) / 2) * W * 100);
    // (a figure per 10 m station, moved by the island's width between its ends)
    const wide = gap && i === 0 ? Array.from({ length: 30 }, (_, k) => off - (START + 10 * k >= gap[0] && START + 10 * k <= gap[1] ? gap[2] * 100 : 0)) : off;
    lane(0, i, edges[0], long(edges[0]), wide, from[i] == null ? 0 : from[i] - START);
  }
  for (let e = 1; e < 4; e++) for (let i = 0; i < 2; i++) lane(e, i, edges[e], long(edges[e]), Math.round((i - 0.5) * W * 100));
  const P = { a: [], b: [], c: [] };
  for (let i = 0; i < lanes; i++) {
    for (const e of turns[i]) {
      // (straight on into the lane before it, a left turn into the left lane, a right one into the right)
      const j = lanes + 2 * (e - 1) + (e === LEFT ? 0 : e === RIGHT ? 1 : Math.min(i, 1)), A = ends[i], B = ends[j];
      const d = (Math.hypot(B.a[0] - A.b[0], B.a[1] - A.b[1]) / 3) * 10;
      P.a.push(i); P.b.push(j); P.c.push(A.h[0] * d, A.h[1] * d, -B.h[0] * d, -B.h[1] * d, 1);
    }
  }
  const E = { a: [], b: [], way: [], length: [], xy: [], level: [], car: [] }, xy = [];
  edges.forEach((p, k) => {
    // (every edge from the junction's node, 1, or to it)
    E.a.push(k ? 1 : 0); E.b.push(k ? k + 1 : 1); E.way.push(k); E.length.push(Math.round(long(p) * 1000)); E.level.push(0); E.car.push(1);
    E.xy.push([p[0][0] * 1000, p[0][1] * 1000, (p[1][0] - p[0][0]) * 1000, (p[1][1] - p[0][1]) * 1000]);
  });
  xy.push(START * 1000, 0, 12000, 0, 174000, 0, 12000, 112000, 12000, -112000);
  return { R: { format: 1, build: 'scene', edges: E, nodes: { xy } },
    C: { format: 1, roads: 'scene', station: 10, kinds: ['drive', 'bus', 'cycle', 'parking'], lanes: L, connectors: P, joins: { a: [], b: [], c: [] },
      groups: [], group: [], stops: [], unlit: [], rails: [], crossings: [], over: [], local: [] } };
}

const made = (T) => ({ ...T.turns.counts, refused: { ...T.turns.counts.refused } });
const make = (o = {}) => build({ given: street(o), laneChange: o.laneChange ?? true, seed: o.seed ?? 1, ...(o.track ? { track: o.track, tram: o.tram } : {}), ...(o.back ? { back: o.back } : {}) });
// a car in lane `sel` at x, bold or not
function put(T, { sel, x, v = 10, id, bold = false }) {
  const c = addCar(T, { road: 0, sel, s: x - START, v, vNow: v, id });
  c.bold = bold;
  return c;
}
// the car's way set to the one into edge e, as if it had drawn it
function aim(T, c, e) {
  const U = T.turns, w = (U.step(c), c.want), g = U.of(c.lane);
  w.way = g.end.ways.find((x) => x.key === `${e}|1`);
  w.n = U.need(c.lane, w.way);
  w.side = U.side(c.lane, w.way);
  return c;
}
// what became of car c, step by step: its way, when it signalled, when and where it went over, its slowest before the line
// and the least room to any other car on the lane it went to when it began (cut: to a faster one behind it)
function follow(T, c) {
  const o = { took: null, blink: null, began: null, beganAt: null, room: null, cut: null, tram: null, slowest: Infinity, over: null };
  return { o, each: (_, clock) => {
    if (o.blink === null && c.blink && !c.conn && c.lane.k === 0) o.blink = clock;
    if (o.began === null && c.change) {
      o.began = clock; o.beganAt = Math.round(T.carPoint(c).x);
      const B = c.change.to;
      for (const x of T.cars) {
        if (x === c || !x.active || x.path !== B.path) continue;
        const gap = Math.abs(x.s - c.s) - x.half - c.half;
        o.room = Math.min(o.room ?? Infinity, gap);
        if (x.s < c.s && x.vNow > c.vNow) o.cut = Math.min(o.cut ?? Infinity, gap);
      }
      o.tram = T.carPoint(c).x - c.half - T.route.at(T.game.tram.s).x;
    }
    if (o.over === null && o.began !== null && c.lane.sel !== o.sel0) o.over = clock;
    if (c.lane.k === 0 && !c.conn) o.slowest = Math.min(o.slowest, c.vNow ?? c.v);
    if (o.took === null && c.lane.k !== 0) o.took = c.lane.k;
  } };
}
const RAIL = 1.6; // (the left lane of two, y)
const track = (y) => [[-400, y], [300, y]];

// The left strip exists only on the middle 190 m, in either driving direction.
// Passing with both switches off must respect the real ends even if the lane file's
// from/to cover the entire edge.
export function passingRoom(dir) {
  const given = street({ turns: [[], []] }), L = given.C.lanes;
  L.dir[0] = L.dir[1] = dir;
  L.off[0] = Array.from({ length: 29 }, (_, k) => k < 5 || k >= 24 ? null : -160 * dir);
  L.off[1] = 160 * dir;
  const T = build({ given }), c = addCar(T, { road: 0, dir, sel: 1, s: 0, v: 10, vNow: 10, id: 1 });
  return [40, 100, 250].map(m => {
    c.s = c.lane.sOf(m);
    c.toEnd = c.path.length - c.s;
    return !!T._wantChange(c, { vNow: 0 }, 15, [c]);
  });
}

export const SCENES = {
  // a free road: a car in the right lane that wants to the left goes over and turns left
  free() {
    const T = make(), c = aim(T, put(T, { sel: 1, x: -200, id: 1 }), LEFT), f = follow(T, c);
    return { T, t: 40, each: f.each, report: () => ({ ...f.o, counts: made(T) }) };
  },
  // the same with a car in the left lane that turns left too, coming from behind at 13 m/s, 12 m back
  behind() {
    const T = make(), c = aim(T, put(T, { sel: 1, x: -140, v: 7, id: 1 }), LEFT), f = follow(T, c);
    aim(T, put(T, { sel: 0, x: -160, v: 13, id: 2 }), LEFT); // (it wants no lane but its own)
    return { T, t: 40, each: f.each, report: () => ({ ...f.o, counts: made(T) }) };
  },
  // a full left lane, its cars 7 m apart, standing: no room, the car takes its own lane's way and never stands
  full() {
    const T = make();
    for (let i = 0; i < 14; i++) { const o = put(T, { sel: 0, x: -6 - 11 * i, v: 0, id: 10 + i }); o.next = undefined; }
    const c = aim(T, put(T, { sel: 1, x: -170, id: 1 }), LEFT), f = follow(T, c);
    return { T, t: 60, each: f.each, report: () => ({ ...f.o, counts: made(T) }) };
  },
  // a car standing in its own lane (`other`: in the left one) close ahead for 15 s: it does not go over round its corner, nor
  // halt across both lanes behind it
  queue({ other = false, gap = null, speed = 2 } = {}) {
    const T = make(), lead = aim(T, put(T, { sel: other ? 0 : 1, x: -60, v: 0, id: 2 }), other ? LEFT : AHEAD), c = aim(T, put(T, { sel: 1, x: other ? -71.5 : -68, v: speed, id: 1 }), LEFT), f = follow(T, c);
    if (gap !== null) c.s = lead.s - lead.half - c.half - gap;
    c.want.since = -10; // (it has signalled)
    T.switchedOff = new Set(['change']); // (no passing the one that stands, #1191: that is not for its turn)
    let across = 0, stopped = null;
    return { T, t: 60, each: (_, clock) => {
      f.each(_, clock);
      if (clock > 15) { lead.v = 10; c.v = 10; }
      if (c.vNow < 0.1 && (c.change || Math.abs(c.d) + c.halfW > W / 2)) {
        across++;
        stopped ??= { d: c.d, gap: lead.s - c.s - lead.half - c.half };
      }
    }, report: () => ({ ...f.o, across, stopped, counts: made(T) }) };
  },
  // Five metres left on this edge but another 100 m before the junction. At 2.5 m/s
  // it can reach halfway in 4 m only if it holds its speed until handover.
  shortEdge() {
    const T = make(), c = aim(T, put(T, { sel: 1, x: -5, v: 2.5, id: 1 }), LEFT);
    T.turns.of(c.lane).run = 100;
    c.want.since = -10;
    c.v = 12;
    let began = false, countedAtStart = null, transferred = false;
    return { T, t: 3, each: () => {
      if (c.change) { began = true; countedAtStart ??= T.turns.counts.made; }
      if (c.lane.k === 0 && c.lane.sel === 0) transferred = true;
    }, report: () => ({ began, countedAtStart, transferred, counts: made(T) }) };
  },
  // a car standing in its strip, half over from the lane on its left, for 15 s, and it wants to the right: it waits behind that
  // one and goes over once it is gone, not round it
  half() {
    const T = make({ lanes: 3, turns: [[LEFT], [AHEAD], [RIGHT]] }), o = aim(T, put(T, { sel: 0, x: -67, v: 0, id: 2 }), LEFT);
    o.d = 2.8; // (1.4 m of the car's width in its way, 8 m on: over at 1 m in 8 it is not past that in time)
    const c = aim(T, put(T, { sel: 1, x: -80, v: 8, id: 1 }), RIGHT), f = follow(T, c);
    c.want.since = -10; // (it has signalled)
    T.switchedOff = new Set(['change']);
    return { T, t: 60, each: (_, clock) => { f.each(_, clock); if (clock > 15) o.v = 10; }, report: () => ({ ...f.o, counts: made(T) }) };
  },
  // an island between the two lanes from x -160 to -80, 2 m wide: it goes over past it
  island() {
    const T = make({ gap: [-160, -80, 2] }), c = aim(T, put(T, { sel: 1, x: -170, id: 1 }), LEFT), f = follow(T, c);
    let worst = -Infinity; // (m between the strips where it stood while it went over)
    return { T, t: 40, each: (_, clock) => { f.each(_, clock); if (c.change) worst = Math.max(worst, T.turns.between(c.lane, c.change.to, c.s)); },
      report: () => ({ ...f.o, worst, counts: made(T) }) };
  },
  // our tram on the left lane's rails, `behind` m behind the car, both at 8 m/s; a calm driver lets it by where the bold
  // one goes; `beside`: the tram's front 5 m ahead of the car's
  tram({ behind = 30, bold = false } = {}) {
    const x = -140, T = make({ track: track(RAIL), tram: { s: 400 + x - 2.2 - behind, v: 8 } }), c = aim(T, put(T, { sel: 1, x, v: 8, id: 1, bold }), LEFT), f = follow(T, c);
    return { T, t: 50, tram: 8, each: f.each, report: () => ({ ...f.o, counts: made(T) }) };
  },
  // a stop with no platform on the left lane at x -90 to -60, our tram standing in it: no car goes onto that lane before it
  stop() {
    const T = make({ track: track(RAIL + 3.2), tram: { s: 340, v: 0 } }), left = T.laneList.find((l) => l.k === 0 && l.sel === 0);
    const H = new RoadHeights({ step: 10, roads: T.city.roads });
    H.setStops('scene', [[1, left.ln, (-90 - START) * 100, (-60 - START) * 100, 320]], 'scene');
    T.ground = { ...T.ground, roadHeights: H };
    const st = { target: 340, i: 0, arrived: true, departClock: null };
    T.game.stops = [st]; T.game.nextStop = 0;
    const c = aim(T, put(T, { sel: 1, x: -170, v: 10, id: 1 }), LEFT), f = follow(T, c);
    return { T, t: 40, each: f.each, report: () => ({ ...f.o, counts: made(T) }) };
  },
  // three lanes, a car on either side side by side, both for the middle one
  middle() {
    const T = make({ lanes: 3, turns: [[LEFT], [AHEAD], [RIGHT]] });
    const a = aim(T, put(T, { sel: 0, x: -150, id: 1 }), AHEAD), b = aim(T, put(T, { sel: 2, x: -150, id: 2 }), AHEAD), f = follow(T, a), h = follow(T, b);
    return { T, t: 40, each: (_, clock) => { f.each(_, clock); h.each(_, clock); }, report: () => ({ a: f.o, b: h.o, counts: made(T) }) };
  },
  // a turn lane that begins 60 m before the line, no lane leading into it: cars every 3 s on the other; how many went where
  pocket({ on = true, seed = 1, every = 3, t = 240, reverse = false } = {}) {
    const T = make({ laneChange: on, seed, from: [-60] });
    T.switchedOff = new Set(['change']); // (no passing: what goes over goes for its turn)
    let last = -Infinity, id = 1, stood = 0;
    const seen = new Map(), went = { 1: 0, 2: 0, 3: 0 };
    return { T, t, each: (_, clock) => {
      if (clock - last >= every && !T.cars.some((c) => c.active && c.lane.k === 0 && c.s < 25)) { last = clock; put(T, { sel: 1, x: START + 5, v: 11, id: id++ }); if (reverse) T.cars.unshift(T.cars.pop()); }
      for (const c of T.cars) {
        if (!c.active) continue;
        if (c.lane.k !== 0 && !seen.has(c.id)) { seen.set(c.id, c.lane.k); went[c.lane.k]++; }
        if (c.lane.k === 0 && (c.vNow ?? c.v) < 0.3) stood++;
      }
    }, report: () => ({ fed: id - 1, went, stood, counts: T.turns ? made(T) : null, game: T.game.laneTurns }) };
  },
  // a real approach whose turn lane was read on the orthophoto (tools/bench/lane_place.json, `doc`): cars every `every` s on
  // the lane that is fed; by the build's edges, how many went where
  place({ doc, on = true, seed = 1, every = 4, t = 240 }) {
    const T = build({ given: doc, laneChange: on, seed }), fed = T.laneList.find((l) => l.k === 0 && l.dir === 1 && l.sel === 1);
    let last = -Infinity, id = 1;
    const seen = new Set(), went = {}, between = [];
    return { T, t, each: (_, clock) => {
      if (clock - last >= every && !T.cars.some((c) => c.active && c.path === fed.path && c.s < 20)) { last = clock; addCar(T, { road: 0, sel: 1, s: 4, v: 9, vNow: 9, id: id++ }); }
      for (const c of T.cars) {
        if (c.active && c.change) between.push(T.turns.between(c.lane, c.change.to, c.s));
        if (c.active && c.lane.k !== 0 && !seen.has(c.id)) { seen.add(c.id); const e = doc.edges[c.lane.k]; went[e] = (went[e] || 0) + 1; }
      }
    }, report: () => ({ fed: id - 1, went, gap: Math.max(...between), there: between.every((g) => g === g), counts: T.turns ? made(T) : null }) };
  },
};

export function play(name, args) {
  const sc = SCENES[name](args), r = run(sc.T, { t: sc.t, tram: sc.tram ?? null, each: sc.each });
  return { hits: r.hits, overlaps: r.overlaps, ...sc.report() };
}
// every step's state of a scene, as one text each
export function states(name, args) {
  const sc = SCENES[name](args), out = [];
  run(sc.T, { t: sc.t, tram: sc.tram ?? null, each: (T, clock) => { sc.each(T, clock); out.push(JSON.stringify(state(T))); } });
  return out;
}
