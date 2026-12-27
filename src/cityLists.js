// SPDX-License-Identifier: AGPL-3.0-or-later
// The game on the city's lists (#32 step 2): what stands on the track, from data/city.placement.json read along the
// line's route (src/placementAlong.js), in place of the line file's own `signals`, `stops` and `crossings`, which the rest
// of the game reads as before. The line file's order stays, so what points into it holds:
// - signals: each line signal the city has takes the city's place, rule and flags, keeping its index, to which the
//   network binds the car lanes (data/lineN.network.json `lights`, src/traffic.js _loadSignals; the cars stop at their
//   lanes' own stop lines, read only the signal's state). The city has it where its stop line is within MATCH m (the
//   rule may differ: the line files were built without OSM's tram crossings, #1026 `tram`), or, of those left, the next
//   one along within JUNCTION m with no other signal between (one junction's signal, placed apart: #1026 `merged`,
//   `roads`); one left where the city drops a signal for the maintainer's answer on its approach takes that answer's
//   head before it (`answered`). A line signal the city lacks stays as it was, cars stopping at it (until the road network binds them,
//   #1035); a city signal the line lacks comes after the line's, with no car lanes. Each listed in data.cityLists.
//   A signal's head (the stop it hangs by) is the city's stop id, turned into the line's stop index by the stop's name.
//   Its way out (`goDir`), distant signal (`distant`, its s or null) and the opposite track's crossing (`backCross`, read
//   along the line's back route) are the city's where the build placed them (#1057; src/game.js takes them).
// - stops: each line stop (by name, its stop point within STOP_NEAR m) takes the city's stop point (`sign`, where the
//   front stops), its platform's ends (p0, p1) and the sign's offset; the timetable's point (`s`) stays; and its
//   platform's widths, kind, band, walk lanes, sign's pole and rule's shelter (`city`, #1058). A terminus
//   the route's pieces stop short of keeps the line's (listed).
// - crossings: the city's, every place merged as the line file's were.
// - switches (#1057): the facing switches' contacts, indicators and speed switches the city places, read along the
//   route (data.citySwitches; src/game.js _initSwitches takes them by their fork). Data built before them: none. The
//   city's stop points along the route (data.cityStopPoints), which the game's contact rule keeps clear of.
// - the overhead line's spans along the route (data.citySupports, #1145).
// - the platforms of both directions (data.cityPlatforms: the stops the route and the back route pass, #1058;
//   src/platformRules.js platformsOf).
// ?lists=line keeps the line file's lists for comparison. Only the city has the overhead supports (#1145).
import { GraphRoute } from './graphRoute.js';
import { PlacementAlong } from './placementAlong.js';

// m: a city signal whose stop line is this near a line signal's is that signal (test_placement_along)
export const MATCH = 3;
// m: of the signals left, a line's and a city's with no other between, this near, are one junction's (the most measured
// apart: 17 m, line 9 s 25717, two walks through the junction deciding differently; tools/test_city_lists.py)
export const JUNCTION = 20;
// m: a line signal left beside an answer's dropped signals takes the answer's head this near at most (the most on the
// five lines: 42 m, Palackého náměstí from Výtoň, #1234)
export const ANSWERED = 60;
// m: a city stop of the line stop's name whose stop point is this near the line's is that stop
const STOP_NEAR = 30;
const FIELDS = ['s0', 's', 'cross', 'edge', 'farEdge', 'demand', 'drop', 'hang', 'rule', 'goDir', 'distant', 'backCross', 'key'];

export function applyCityLists(data, placement, { supportsOnly = false } = {}) {
  if (placement.format !== 1) throw new Error(`data/city.placement.json is of format ${placement.format}, the page reads 1`);
  if (placement.graph !== data.trackGraph.build) throw new Error(`data/city.placement.json is of graph build ${placement.graph}, data/city.graph.json is ${data.trackGraph.build}: tools/rebuild.py's city phase`);
  const along = new PlacementAlong(new GraphRoute(data.trackGraph, data.trackRoutes.path.pieces));
  // Signs hang from the city's overhead spans even on the line file's lists (src/catenary.js).
  if (placement.supports) data.citySupports = along.supports(placement.supports);
  if (supportsOnly) return null;
  const out = { signals: { matched: 0, moved: [], lineOnly: [], cityOnly: [], answered: [] }, stops: { matched: 0, lineOnly: [] }, crossings: {} };
  // stops first: the signals' heads point to them
  const cityStops = along.stops(placement.stops);
  const byId = new Map();
  for (const [i, st] of data.stops.entries()) {
    const at = st.sign ?? st.s + 6;
    const c = cityStops.filter((x) => x.name === st.name && Math.abs(x.s - at) <= STOP_NEAR)
      .sort((a, b) => Math.abs(a.s - at) - Math.abs(b.s - at))[0];
    if (!c) { out.stops.lineOnly.push(st.name); continue; }
    byId.set(c.id, i);
    st.sign = c.sign ?? c.s;
    if (c.signOff !== undefined) st.signOff = c.signOff;
    if (c.signSrc) st.signSrc = c.signSrc;
    // (a platform end past the route's own is null: the line's ends stay)
    if (c.p0 != null && c.p1 != null) { st.p0 = Math.min(c.p0, c.p1); st.p1 = Math.max(c.p0, c.p1); }
    // (its platform as the build measured it, #1058: src/platformRules.js stopOf reads it)
    if (c.band) st.city = c;
    out.stops.matched++;
  }
  // signals: the city's records as this route reads them (the opposite track's crossing at the back route's s)
  const back = data.trackRoutes.pathBack ? new PlacementAlong(new GraphRoute(data.trackGraph, data.trackRoutes.pathBack.pieces)) : null;
  const city = along.signals(placement.signals).map((c) => {
    const r = { ...c, head: c.head !== undefined ? byId.get(c.head) : undefined };
    // (the first of the opposite tracks, nearest first, that the back route passes)
    if (c.backCross !== undefined) r.backCross = back ? c.backCross.map((q) => back.sEither(q)).find((v) => v !== null) : undefined;
    return r;
  });
  const lines = data.signals || [], used = new Set(), pair = new Map(); // line index -> city index
  const take = (i, k) => { pair.set(i, k); used.add(k); };
  // (a record the city drops for the maintainer's answer on its approach, `approach` its id, is paired last, below:
  // the OSM signals the answer drops stand among the junction's own, nearer a line signal than its partner, line 17's
  // at s 10731 and 13144)
  const ans = new Set(city.flatMap((c, j) => (c.drop && c.approach !== undefined ? [j] : [])));
  const taken = (j) => used.has(j) || ans.has(j);
  for (const [i, d] of lines.entries()) {
    const k = nearest(city, d.s, MATCH, taken);
    if (k >= 0) take(i, k);
  }
  // (of those left, one junction's placed apart: the next along, nothing between)
  const between = (a, b) => lines.some((x) => x.s > a && x.s < b) || city.some((x, j) => !ans.has(j) && x.s > a && x.s < b);
  for (const [i, d] of lines.entries()) {
    if (pair.has(i)) continue;
    const k = nearest(city, d.s, JUNCTION, taken);
    if (k >= 0 && !between(Math.min(d.s, city[k].s), Math.max(d.s, city[k].s))) take(i, k);
  }
  // (a line signal left where the city drops a signal for the maintainer's answer on its approach, within JUNCTION m,
  // nothing between: one of the junction's signals the answer's heads stand for. Its car lanes go with it: it takes the
  // answer's head on this route nearest it that none has taken. Palackého náměstí from Výtoň: line 17's at s 10096,
  // the head 42 m before; line 22's at s 12490, the second of two heads 21 m past it, #1234. Where other line signals
  // have taken them all it stays the line's own, cars stopping at it: a dropped signal has no state for its lanes,
  // src/traffic.js _loadSignals)
  for (const [i, d] of lines.entries()) {
    if (pair.has(i)) continue;
    const k = nearest(city, d.s, JUNCTION, (j) => !ans.has(j));
    if (k < 0 || between(Math.min(d.s, city[k].s), Math.max(d.s, city[k].s))) continue;
    const h = nearest(city, d.s, ANSWERED, (j) => used.has(j) || city[j].drop || city[j].approach !== city[k].approach);
    if (h >= 0) { take(i, h); out.signals.answered.push(i); }
  }
  for (const [i, d] of lines.entries()) {
    if (!pair.has(i)) { out.signals.lineOnly.push({ i, s: Math.round(d.s), rule: d.rule }); continue; }
    const c = city[pair.get(i)];
    if (Math.abs(c.s - d.s) > MATCH || c.rule !== d.rule) out.signals.moved.push({ i, s: Math.round(d.s), rule: d.rule, to: Math.round(c.s), as: c.rule, id: c.id });
    for (const f of FIELDS) { if (c[f] !== undefined) d[f] = c[f]; else delete d[f]; }
    if (c.head !== undefined) d.head = c.head; else delete d.head;
    d.id = c.id;
    out.signals.matched++;
  }
  city.forEach((c, j) => {
    if (used.has(j)) return;
    const d = { id: c.id };
    for (const f of FIELDS) if (c[f] !== undefined) d[f] = c[f];
    if (c.head !== undefined) d.head = c.head;
    data.signals.push(d);
    out.signals.cityOnly.push({ i: data.signals.length - 1, s: Math.round(c.s), rule: c.rule, id: c.id });
  });
  // the facing switches' contacts and signs; every city stop point the route passes, served or not (a contact keeps
  // clear of them all: src/game.js _contactPos, tools/city_placement.py passed_points)
  if (placement.switches) data.citySwitches = along.switches(placement.switches);
  data.cityStopPoints = cityStops.map((c) => c.s);
  out.switches = data.citySwitches?.length ?? null;
  data.cityPlatforms = { route: cityStops, back: back ? back.stops(placement.stops) : [] };
  // crossings
  const before = data.crossings.length;
  data.crossings = along.crossings(placement.crossings);
  out.crossings = { line: before, city: data.crossings.length };
  data.cityLists = out;
  data.placementSignals = placement.signals; // (the back route reads them too: its junctions, src/lineJunctions.js)
  return out;
}

// the index in list of the signal nearest s within r m not taken (taken(j)), else -1
function nearest(list, s, r, taken) {
  let k = -1;
  list.forEach((c, j) => { if (!taken(j) && Math.abs(c.s - s) <= r && (k < 0 || Math.abs(c.s - s) < Math.abs(list[k].s - s))) k = j; });
  return k;
}
