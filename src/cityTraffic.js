// SPDX-License-Identifier: AGPL-3.0-or-later
// The cars and the walkers on the city's page (#1193; docs/decisions/2026-12-10-city-traffic.md §5, §7, §8): the line
// game's traffic (src/traffic.js) round our tram on the free ride and on a run, on the city's lanes (data/city.roads.json,
// data/city.lanes.json, the car heads of data/city.heads.json) and the tiles' footways, the menu's level applied.
//
// - **Where:** every lane of the city is read at the ride's start (no line's reach to keep to: the ride goes anywhere);
//   the cars and the walkers live round our tram's front, as on a line's route (Traffic.focus).
// - **The track:** our route is the ride's graph route, made again at each switch thrown, read by the track graph's
//   edges (src/trackView.js): the cars on our track and crossing it are found by (edge, offset) and read in the ride's s.
//   There is no route of the opposite way (the city has none, the maintainer, 2026-12-05) and the traffic drives no trams
//   of its own: the timetable's are src/cityTrams.js's. Their bodies are what no car drives into, as the line game's AI
//   trams' (Traffic.others), and each of them stands behind a car on its own track going its way and before a car or a
//   walker in its way across it (CityTrams.cars, Traffic.inWay: found by the tram's route's edges). The
//   cars and walkers do not give way at their crossings to such a tram yet (the line game's places are along our route
//   alone, #1193's next step).
// - **The ground:** the tiles' heights under the cars and the walkers, the lanes' own from the tiles' network layer
//   (src/roadHeights.js) and the walkers' footways (src/footways.js), both from the tiles within reach of the tram
//   (src/networkFeed.js): the page's frame asks for them without waiting (`draw`), as the line page's; a check stepping
//   the ride syncs the feed itself between its chunks of steps (feed.sync round traffic.focus(), as tools/bench/u3.js).
// - **The lights:** the city's junction controllers round the player (src/cityJunctions.js `traffic`): the lanes' car
//   groups and the footways' walkers' groups, the walkers pressing the buttons.
// - **The game:** what the traffic reads of a line game's (src/game.js) is given here from the ride's (src/rideGame.js):
//   our tram, the clock, the controllers; no stops, signals or platforms of the line's (its AI trams' and the opposite
//   route's), which the city's traffic has none of.
import { Traffic, tramBoxes } from './traffic.js';
import { TrafficView } from './trafficView.js';
import { trackView } from './trackView.js';
import { RoadHeights } from './roadHeights.js';
import { Footways } from './footways.js';
import { NetworkFeed } from './networkFeed.js';
import { CITY_CAR_FILES } from './lineFiles.js';
import { Cars, CAR_FILES, loadCars } from './cars.js';
import { People, PEOPLE_FILES, loadPeople } from './people.js';

// The cars' and the walkers' models (the line game's, src/cars.js, src/people.js), made once a page and shared by its
// rides: a promise of them, or of null where they are not read (the traffic's box cars and figures stay)
export const carModels = (load, scene) => (async () => {
  try { return new Cars(scene, await loadCars(await Promise.all(CAR_FILES.map((f) => load.get(f))))); }
  catch (e) { console.warn('city traffic: the car models not loaded, the box cars stay', e); return null; }
})();
export const peopleModels = (load, scene) => (async () => {
  try { return new People(scene, await loadPeople(await Promise.all(PEOPLE_FILES.map((f) => load.get(f))))); }
  catch (e) { console.warn('city traffic: the figures not loaded, the box figures stay', e); return null; }
})();

const REACH = 450; // m from the traffic's focus a timetable tram's body is one the cars see (past the traffic's reach)
const PL = {}, AT = { x: 0, y: 0, hx: 0, hy: 0 }, NEAR = { d: 0, s: 0 }; // (reused: the `out` of GraphRoute.placeAt, of a route view's at and nearest)

// (the line's own network: none on the city's page, the city's files in its place)
const NO_NETWORK = { roads: [], lanes: [], walks: [], doors: [], lights: [], lightSigs: [], heads: [], pedCross: [], pedHeads: [] };

// The city's files the cars read (data/city.roads.json, lanes, heads; and data/city.structures.json, the track's bridges
// and tunnels, for the level of a car's crossing of a timetable tram's track), or null with a warning where the build has
// none or they are of other builds
export async function readCarFiles(load) {
  const [r, l, h, st] = await Promise.all([...CITY_CAR_FILES, 'structures'].map((n) => load.get(`data/city.${n}.json`)));
  if (!r.ok || !l.ok) { console.warn('city traffic: no data/city.roads.json or data/city.lanes.json (tools/city_lanes.py): no cars'); return null; }
  const [roads, lanes, heads, structures] = await Promise.all([r.json(), l.json(), h.ok ? h.json() : null, st.ok ? st.json() : null]);
  if (lanes.roads !== roads.build) { console.warn(`city traffic: data/city.lanes.json is of roads ${lanes.roads}, data/city.roads.json is ${roads.build}: no cars`); return null; }
  return { roads, lanes, heads, structures };
}

// The far ground's height at (x, y) (data/tiles/far.bin, src/farGround.js: every tile's coarse grid, `step` m apart),
// between its four nearest points that have one; null off the file's tiles or with none of the four
export function farHeight(tiles, x, y) {
  const F = tiles.far;
  if (!F) return null;
  const T = tiles.T, e = Math.floor((x + tiles.E0) / T), n = Math.floor((y + tiles.N0) / T), k = F.at.get(`${e},${n}`);
  if (k === undefined) return null;
  const N = F.n, u = (x - (e * T - tiles.E0)) / F.step, v = (y - (n * T - tiles.N0)) / F.step;
  const i = Math.max(0, Math.min(N - 2, Math.floor(u))), j = Math.max(0, Math.min(N - 2, Math.floor(v))), fu = u - i, fv = v - j;
  let z = 0, w = 0;
  for (const [di, dj, wt] of [[0, 0, (1 - fu) * (1 - fv)], [1, 0, fu * (1 - fv)], [0, 1, (1 - fu) * fv], [1, 1, fu * fv]]) {
    const c = F.z[k * N * N + (j + dj) * N + i + di];
    if (c === F.none || wt <= 0) continue;
    z += wt * (F.base[k] + c * F.unit); w += wt;
  }
  return w > 0 ? z / w : null;
}

// The bridges' and the tunnels' spans of the city's roads (data/city.roads.json, its edges' `level`), as the line game's
// (src/terrain.js way): a chain of the edges of one level's sign joined end to end, graded straight along its length
// between its two ends, a tunnel's at its portals (the lowest ground within PORTAL m out of each mouth: the ground at a
// mouth is the hill's face above it), a bridge's at its abutments. Before, every such lane stood on the ground's height:
// in the road tunnel under Vyšehrad by Výtoň the rock's top, 19-22 m over the road (#1308's check). `at` the ground's
// height, `held` the held tiles' alone (null where none is held): a span's ends are read again until held tiles answer
// them (read from the far ground's coarse grid, half on the hill, the lanes by Výtoň stood 3 m over their track: #1308's
// check). Returns way(line, isBridge, isTunnel) for the edge whose points `line` are.
const PORTAL = 12;
function spans(R, at, held) {
  const E = R.edges, lv = E.level || [];
  const pts = (e) => {
    const f = E.xy[e], out = [];
    let x = 0, y = 0;
    for (let i = 0; i < f.length; i += 2) { x += f[i]; y += f[i + 1]; out.push([x / 1000, y / 1000]); }
    return out;
  };
  const key = (p) => `${Math.round(p[0] * 100)},${Math.round(p[1] * 100)}`;
  const byEnds = new Map(), atNode = new Map();
  for (let e = 0; e < E.a.length; e++) {
    if (!lv[e]) continue;
    const P = pts(e);
    byEnds.set(`${key(P[0])}|${key(P[P.length - 1])}`, e);
    for (const n of [E.a[e], E.b[e]]) { if (!atNode.has(n)) atNode.set(n, []); atNode.get(n).push(e); }
  }
  const made = new Map(); // edge -> its chain's height function
  const make = (e0) => {
    const sign = Math.sign(lv[e0]), seen = new Set([e0]);
    let line = pts(e0);
    // (on from a node where exactly one other edge of the same sign meets it; its points turned to run on from there)
    const grow = (node, prepend) => {
      for (;;) {
        const next = (atNode.get(node) || []).filter((o) => !seen.has(o) && Math.sign(lv[o]) === sign);
        if (next.length !== 1) return;
        const o = next[0], P = pts(o), fromA = E.a[o] === node, Q = fromA ? P : [...P].reverse();
        seen.add(o);
        line = prepend ? [...[...Q].reverse().slice(0, -1), ...line] : [...line, ...Q.slice(1)];
        node = fromA ? E.b[o] : E.a[o];
      }
    };
    grow(E.b[e0], false);
    grow(E.a[e0], true);
    const acc = [0];
    for (let i = 1; i < line.length; i++) acc.push(acc[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]));
    const L = acc[acc.length - 1] || 1;
    let sure = true; // (every height of the ends read from a held tile)
    const read = (x, y) => { const z = held(x, y); if (z === null || z === undefined) { sure = false; return at(x, y); } return z; };
    const end = (p, q) => {
      if (sign > 0) return read(p[0], p[1]);
      const dx = p[0] - q[0], dy = p[1] - q[1], l = Math.hypot(dx, dy) || 1;
      let z = Infinity;
      for (let d = 0; d <= PORTAL; d += 3) z = Math.min(z, read(p[0] + (dx / l) * d, p[1] + (dy / l) * d));
      return z;
    };
    let ha = null, hb = null, kept = false; // (read when first asked, and again until held tiles gave them)
    const fn = (x, y) => {
      if (!kept) { sure = true; ha = end(line[0], line[1]); hb = end(line[line.length - 1], line[line.length - 2]); kept = sure; }
      let best = Infinity, s = 0;
      for (let i = 1; i < line.length; i++) {
        const a = line[i - 1], b = line[i], ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey || 1e-9;
        const t = Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / l2));
        const d = (a[0] + ex * t - x) ** 2 + (a[1] + ey * t - y) ** 2;
        if (d < best) { best = d; s = acc[i - 1] + (acc[i] - acc[i - 1]) * t; }
      }
      return ha + ((hb - ha) * s) / L;
    };
    for (const e of seen) made.set(e, fn);
    return fn;
  };
  return (line) => {
    const e = byEnds.get(`${key(line[0])}|${key(line[line.length - 1])}`);
    return e === undefined ? at : made.get(e) ?? make(e);
  };
}

// The lanes on the rails (data/city.lanes.json `rails`: [lane, cm from, cm to along its road edge, track edge, mm from,
// mm to]) stand on their track's height (`trackZ(edge, m)`: the ride's, src/freeRide.js _z): a car shares the rails'
// level with the trams there, as in the tunnel through the rock at Výtoň (the maintainer, 2026-12-15: "Under Vyšehrad, the
// tunnel lanes are shared between cars and trams"), where the ground at its mouths is the hill's face over the road
// (#1308's check: the lanes there 3-7 m over the track). Returns { has(e), height(e, x, y) }: NaN off a stretch on the
// rails (1 m past its ends at most) or where the track has no height.
function railsHeights(R, C, trackZ) {
  const E = R.edges, by = new Map();
  for (const [ln, c0, c1, te, m0, m1] of C.rails || []) {
    const e = C.lanes.edge[ln];
    if (!by.has(e)) by.set(e, { line: null, acc: null, list: [] });
    const r = by.get(e), lo = Math.min(c0, c1) / 100, hi = Math.max(c0, c1) / 100;
    if (!r.list.some((x) => x[0] === lo && x[1] === hi && x[2] === te)) r.list.push([lo, hi, te, (c0 <= c1 ? m0 : m1) / 1000, (c0 <= c1 ? m1 : m0) / 1000]);
  }
  const lineOf = (r, e) => {
    if (r.line) return;
    const f = E.xy[e], P = [];
    let x = 0, y = 0;
    for (let i = 0; i < f.length; i += 2) { x += f[i]; y += f[i + 1]; P.push([x / 1000, y / 1000]); }
    const acc = [0];
    for (let i = 1; i < P.length; i++) acc.push(acc[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]));
    r.line = P; r.acc = acc;
  };
  return {
    has: (e) => by.has(e),
    height(e, x, y) {
      const r = by.get(e);
      if (!r) return NaN;
      lineOf(r, e);
      const P = r.line, acc = r.acc;
      let best = Infinity, m = 0;
      for (let i = 1; i < P.length; i++) {
        const a = P[i - 1], b = P[i], ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey || 1e-9;
        const t = Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / l2)), d = (a[0] + ex * t - x) ** 2 + (a[1] + ey * t - y) ** 2;
        if (d < best) { best = d; m = acc[i - 1] + (acc[i] - acc[i - 1]) * t; }
      }
      for (const [lo, hi, te, t0, t1] of r.list) {
        if (m < lo - 1 || m > hi + 1) continue;
        const u = hi > lo ? Math.max(0, Math.min(1, (m - lo) / (hi - lo))) : 0;
        return trackZ(te, t0 + (t1 - t0) * u);
      }
      return NaN;
    },
  };
}

// The ground as the traffic reads it on the city's page: the tiles' heights (`tiles`: src/groundFile.js GroundTiles) of
// those the network feed holds round the traffic's focus (heldHeight, src/networkFeed.js), else the far ground's
// (farHeight), else the tram's own (the last read anywhere stood the lanes along a run away from its start 170 m over
// their track, #1308's check); the lanes' and footways' layers, our route's height by the ride. Not the tiles the camera
// has loaded: a drawn page's cars stood on whatever ground it held by then, a check's on the far ground, and one seed's
// runs parted (#1308's check, city17 by 7 km). The far grid alone was too coarse: walkers 1.1 m off the drawn ground at
// p90, 3.5 m at p99 (Čechův most), against 0.13 and 0.14 on the tiles.
function cityGround(tiles, ride, heights, foot, roads, lanes) {
  const lk = tiles.lookup, held = (x, y) => (tiles.heldHeight ? tiles.heldHeight(x, y) : null);
  const at = (x, y) => held(x, y) ?? farHeight(tiles, x, y) ?? ride.height(ride.s);
  const way = spans(roads, at, held);
  return {
    surface: (x, y) => at(x, y) + 0.12,
    // (a bridge's or a tunnel's span, its chain's: spans; the traffic stands its cars 0.12 m over it, as the line game's
    // over its ways)
    way: (line) => way(line),
    later: (x, y, fn) => lk.g.later(x, y, fn, ride),
    trackAt: (x, y) => at(x, y),
    dtm: null,
    profile: { height: (s) => ride.height(s), overBridge: () => false },
    roadHeights: heights,
    footways: foot,
    railsZ: railsHeights(roads, lanes, (e, m) => ride._z(e, m)),
  };
}

// (the piece of `pieces`, in order of their s0, that s lies on)
function pieceAt(pieces, s) {
  let lo = 0, hi = pieces.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (pieces[m].s0 <= s) lo = m; else hi = m - 1; }
  return lo;
}

// The ride's traffic: `files` readCarFiles's; `index` data/tiles.json as read (its network layer); `game` the ride's
// (src/rideGame.js); `junctions` src/cityJunctions.js's or null; `rand` the run's stream; `level` the menu's Traffic.
// `laneChange`: the cars change lane to reach their turn (#1508, src/laneChange.js; `&lanechange=1`).
// Returns { traffic, view, feed, step(h), draw(camera), dispose() }.
export function cityTraffic({ scene, graph, ride, game, tiles, index, files, junctions, rand, level, dealer = null, trams = null, laneChange = false, compactQueue = false }) {
  const net = index?.layers?.network || null;
  const heights = net ? new RoadHeights(net) : null, foot = net ? new Footways(net) : null;
  const feed = net ? new NetworkFeed(index, [heights, ...(foot ? [foot] : [])], tiles.hold ? tiles : null) : null;
  const ground = cityGround(tiles, ride, heights, foot, files.roads, files.lanes);
  // (every track of the graph, for the walkers' distance to the nearest: one piece an edge, in a view of its own)
  const all = { pieces: [] };
  for (let e = 0, s = 0; e < graph.edgeCount; e++) {
    const L = graph.length[e];
    all.pieces.push({ edge: e, from: 0, to: L, k: 1, s0: s, s1: s + L, dir: 1 });
    s += L + 10;
  }
  const tracks = trackView(graph, () => all);
  // our route: the ride's graph route, by the edges (its drawn point, heading and length the graph's)
  const route = trackView(graph, () => ride.route);
  route.distance = (x, y) => route.nearest(x, y)?.d ?? Infinity;
  route.rollAt = () => 0;
  const placed = junctions ? junctions.traffic(files.heads) : 0;
  // what the traffic reads of a line game's, from the ride's
  const G = {
    get tram() { return game.tram; },
    get clock() { return game.clock; },
    // (#1203: the street stop the run is serving, in the ride's metres. The same edge may come round again on
    // another trip: use the next call's own platform, not the nearest projection onto the whole run.)
    stopStart(id) {
      const st = game.onRun && game.stops[game.nextStop];
      return st && st.id === id && st.departClock == null ? game.platformEnds(st)[0] : null;
    },
    // (the nearest track; none where it lies more than `apart` m over or under the walker's height z, #449: a tunnel's under
    // a street's or a deck's walkers, who turned back before it)
    walkerTrackDist(x, y, reach, z = NaN, apart = Infinity) {
      const n = tracks.nearest(x, y, NEAR, reach);
      if (!n) return Infinity;
      if (z !== z) return n.d;
      const p = all.pieces[pieceAt(all.pieces, n.s)];
      return Math.abs(ride._z(p.edge, n.s - p.s0) - z) > apart ? Infinity : n.d;
    },
    data: { line: 'city', stops: [] },
    line: '',
    opts: { traffic: level, dealer, laneChange, compactQueue, speedFacts: { general: 50 / 3.6 } },
    junctions,
    backRoute: null, stops: [], signals: [], switches: [], segments: [], platforms: [], gauntlets: [], nextStop: 0,
    limits: null, aiSwitchLog: { waits: 0 },
    carsOnTrack: [], carsCrossing: [],
    keepClear: () => null,
    // (a car driven into: the ride's collision with what it names, as with a tram ahead)
    _collision: (what) => game.collision?.(what),
  };
  const data = { line: 'city', trackGraph: graph, network: NO_NETWORK, cityRoads: files.roads, cityLanes: files.lanes, cityHeads: files.heads,
    cityArea: null, cityStructures: files.structures || null, roads: [], stops: [] };
  const t0 = performance.now();
  const traffic = new Traffic(data, route, ground, G, rand);
  const view = new TrafficView(scene, traffic);
  let cars = null, walkers = null; // lazily shared until the next traffic step
  // the timetable's trams (src/cityTrams.js) and the cars: each route read by its edges (one view a route), the trams
  // within the traffic's reach of its focus
  const views = new WeakMap(), viewOf = (R) => {
    let v = views.get(R);
    if (!v) views.set(R, (v = trackView(graph, () => R)));
    return v;
  };
  if (trams) {
    // (each the same object while it is near, as the traffic's agents are: what a car waits for, by a number of its own)
    const others = [], mine = new WeakMap();
    let ids = 0, on = null;
    // (a point of the track under tram `on`, for its bodies' boxes: tramBoxes)
    const bodyOn = (q, at = [0, 0, 0, 0]) => {
      const a = on.view.at(q, AT), pl = on.R.placeAt(q, PL), z = pl ? ride._z(pl.edge, pl.off) : NaN;
      at[0] = a.x; at[1] = a.y; at[2] = Number.isFinite(z) ? z : ground.trackAt(a.x, a.y); at[3] = 0;
      return at;
    };
    traffic.others = () => {
      others.length = 0;
      const [fx, fy] = traffic.focus();
      for (const [v, n] of trams.near) {
        const R = viewOf(n.R), p = R.at(n.place.s, AT);
        if (Math.abs(p.x - fx) > REACH || Math.abs(p.y - fy) > REACH) continue;
        let o = mine.get(v);
        if (!o) mine.set(v, (o = { id: 900000 + ++ids, kind: 'tram', run: `${v.line}/${v.run}`, alpha: 1, cars: v.cars ?? 1, v: 0, s: 0, length: 0, boxes: null,
          stop: { why: null }, by: null, waitFor: null, R: null, view: null }));
        // (its route and its view: the cars give way to it at their crossings of its track as to ours, Traffic._theirCrossings)
        o.v = n.v; o.s = n.place.s; o.length = n.place.length; o.stop.why = n.why; o.by = n.by; o.R = n.R; o.view = R;
        // (at the track's own height, the ride's for that edge where it has it: at the ground's, a body on a bridge stood
        // under it, and the cars on the rails there drove into a standing one from behind, its level another, #1193)
        on = o;
        o.boxes = tramBoxes(o.s, o.cars, bodyOn, o.boxes || []);
        others.push(o);
      }
      // (whom each waits for, as the traffic's circles through a tram read it, Traffic._tramCircles: the car or the walker
      // in its way, the timetable's tram it stands behind or gives way to, ours; a signal or a stop is no one)
      for (const o of others) {
        const b = o.by;
        o.waitFor = !b ? null : b === 'us' ? game.tram : b.kind === 'road' || b.walk !== undefined ? b : mine.get(b) ?? null;
      }
      return others;
    };
    // Our side of the same graph. A tram across our way can be waiting for a car held by
    // our tail (Balabenka, city9 seed 3). Name the vehicle the ride gives way to, in the same
    // objects as traffic.others, even when its front is behind ours on another track.
    G.tramWait = () => {
      const d = game.tramAheadGap();
      if (d === null || d >= 30) return null;
      const a = mine.get(trams.yieldAhead(game.tram.s) === d ? trams.meYield.to : trams.aheadOf);
      return a && others.includes(a) ? { d, a } : null;
    };
    trams.cars = (R, s0, look) => traffic.inWay(viewOf(R), s0, look, cars ||= traffic.tramCars(), walkers ||= traffic.tramWalkers(),
      (s) => { const p = R.placeAt(s, PL); return p ? ride._z(p.edge, p.off) : NaN; });
  }
  console.log(`city traffic: ${traffic.laneList.length} lanes, ${traffic.heads.length} car heads, ${traffic.pedHeads.length} walkers' heads; ` +
    `${placed} controllers of cars and walkers alone; level ${level}; ${Math.round(performance.now() - t0)} ms`);
  // (what the cars' and the walkers' models read of a line game's view, src/gameView.js: its clock, no parked cars,
  // crossings' cars, runners or obstacles of its own)
  const gameView = { game: { get clock() { return game.clock; }, obstacles: [], signals: [], runners: [] }, crowd: null, driver: null, meshOf: () => null };
  return {
    traffic, view, feed, game: G, gameView, viewOf,
    // one step: the traffic stepped round our tram's front; what it found on our track handed to the ride's game
    step(h, clock = null) {
      cars = walkers = null;
      traffic.update(h, traffic.focus(), clock?.cars(h), clock?.walkers(h));
      game.carsOnTrack = G.carsOnTrack;
      game.carsCrossing = G.carsCrossing || [];
    },
    // the page's frame: the tiles' layers round the tram asked for (as they come), the models posed for drawing (after
    // the frame's last step)
    draw(camera) {
      const f = traffic.focus();
      feed?.frame(f[0], f[1]);
      view.sync(camera);
    },
    dispose() { view.dispose(); if (trams) trams.cars = null; },
  };
}
