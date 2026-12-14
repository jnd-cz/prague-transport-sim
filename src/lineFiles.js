// SPDX-License-Identifier: AGPL-3.0-or-later
// The line's files as the page loads them (src/main.js's until #421): data/lineN.json and the files beside it, the
// optional ones where the line has them. `built` names every file loaded, for the credits, the provenance log and the
// build's check (src/buildId.js checkBuild; tools/build_id.py FILES, which test_build_id holds to this list and main.js's).
import { cityTracks } from './cityTracks.js';
import { checkBuiltRoute } from './route.js';
import { widenTramStreets } from './streets.js';
import { readFeatures } from './features.js';
import { setLine } from './i18n.js';
import { crc32 } from './buildId.js';
import { TrackGraph, checkGraph } from './trackGraph.js';
import { RouteFile, lineRoutes } from './routeFile.js';
import { applyCityLists } from './cityLists.js';
import { checkLimits } from './edgeLimits.js';
import { samples } from './edgeLists.js';

// the city's per-edge files the track is drawn from (src/cityTracks.js), in the order loadLine reads them; main.js
// asks for them at the start
export const CITY_TRACK_FILES = ['heights', 'beds', 'styles', 'crosslevel', 'cant'];
// the city's files the cars drive on (#1190), in the order loadLine reads them; main.js asks for them at the start
export const CITY_CAR_FILES = ['roads', 'lanes', 'heads'];

// data.cant and data.crossLevel (the shapes tools/cant.py and tools/cross_level.py write: every `step` m of the drawn
// route, + = the left rail lower as the tram runs) from the city's edges along the routes' pieces; `cantBack` for the
// other direction's route, which the line build gave none
function routeLean(data, ca, cl) {
  const n = (k) => Math.ceil(lengthOf(data[k]) / 2) + 1;
  const read = (k, file, list) => {
    const pieces = data.trackRoutes[k]?.pieces;
    return pieces ? samples(pieces, list, file.step, n(k), 2, true).map((v) => Math.round(v ?? 0)) : null;
  };
  data.cant = { step: 2, unit: ca.unit, c: read('path', ca, ca.cant) };
  const back = data.pathBack?.length > 1 ? read('pathBack', ca, ca.cant) : null;
  data.cantBack = back && { step: 2, unit: ca.unit, c: back };
  data.crossLevel = { step: 2, unit: cl.unit, path: read('path', cl, cl.crossLevel), pathBack: data.pathBack?.length > 1 ? read('pathBack', cl, cl.crossLevel) : null, from: 'city' };
}
const lengthOf = (L) => { let a = 0; for (let i = 1; i < (L?.length || 0); i++) a += Math.hypot(L[i][0] - L[i - 1][0], L[i][1] - L[i - 1][1]); return a; };

// load: the page's Loader (src/loading.js), its files asked for already; params: the page's address's
export async function loadLine(load, lineId, params) {
  const lineFile = await load.get(`data/line${lineId}.json`);
  const data = await lineFile.json();
  const lineBuild = crc32(lineFile.bytes); // (the line's build ID: every file of the line carries it, src/buildId.js, #702)
  data.line = String(data.line);
  checkBuiltRoute(data); // (the track as the build draws it: its curves, the run past the termini, radius and cant: #477, #478)
  const built = { [`line${lineId}.json`]: data }; // every built file, for the credits and the provenance log
  // ?profile=<name>: a trial height profile over the line's own, to drive and compare (reports/review/profiles/, #358)
  if (params.has('profile')) {
    const name = params.get('profile'), res = await fetch(`reports/review/profiles/line${lineId}-${encodeURIComponent(name)}.json`);
    if (res.ok) {
      const p = await res.json();
      data.heights = p.heights;
      data.heightSource = p.heightSource;
      data.tracks.forEach((t, i) => { if (p.zs[i]) t.zs = p.zs[i]; else delete t.zs; });
      const tag = document.createElement('div');
      tag.textContent = `height profile: ${name}`;
      tag.style.cssText = 'position:fixed;left:50%;top:2px;transform:translateX(-50%);z-index:50;padding:1px 8px;font:12px monospace;color:#fff;background:#0009;pointer-events:none';
      document.body.appendChild(tag);
    } else console.warn(`no height profile ${name} for line ${lineId}: ${res.status}`);
  }
  // the city's track graph (data/city.graph.json, tools/track_graph.py), which the line's route (`route`) runs over and
  // the trams' places are on (#32); line data built before the city's routes (#715 step 2) has no route over it
  if (data.route) {
    const g = await load.get('data/city.graph.json');
    if (!g.ok) throw new Error(`line ${lineId}: no data/city.graph.json (tools/track_graph.py), which its route runs over`);
    const graphJson = await g.json();
    data.trackGraph = new TrackGraph(graphJson);
    checkGraph(data, data.trackGraph);
    // The tracks drawn from the city's edges and their heights, beds and styles, in place of the line file's own
    // records (src/cityTracks.js, #715 stage D): the heights the city's ground tiles were built with. `?tracks=line`:
    // the line file's own tracks, as before.
    let lean = null;
    if (params.get('tracks') !== 'line') {
      const [h, bd, st, cl, ca] = await Promise.all(CITY_TRACK_FILES.map(async (n) => {
        const r = await load.get(`data/city.${n}.json`);
        if (!r.ok) throw new Error(`line ${lineId}: no data/city.${n}.json (tools/rebuild.py), which the city's track is drawn from (?tracks=line: the line file's)`);
        return r.json();
      }));
      const own = data.tracks.length;
      data.tracks = cityTracks(graphJson, h, bd, st, data.tracks, cl, ca);
      lean = { cl, ca };
      console.log(`line ${lineId}: the city's tracks: ${data.tracks.length} edges in the line's tiles (the line file's own: ${own})`);
    }
    // the routes the trams drive: the timetable's shapes' routes (data/city.routes.json, src/routeFile.js), along the
    // drawn route's s; where the route file does not give the drawn route, its own pieces (logged)
    const rs = await load.get('data/city.routes.json');
    if (!rs.ok) throw new Error(`line ${lineId}: no data/city.routes.json (tools/graph_routes.py), the routes its trams drive`);
    data.routeFile = new RouteFile(await rs.json(), data.trackGraph);
    data.trackRoutes = lineRoutes(data.routeFile, data);
    // the speed limits per edge and direction (data/city.limits.json, tools/edge_limits.py, #1056), read along the routes
    const lm = await load.get('data/city.limits.json');
    if (!lm.ok) throw new Error(`line ${lineId}: no data/city.limits.json (tools/edge_limits.py), the speed limits along its track`);
    data.cityLimits = checkLimits(await lm.json(), data.trackGraph.build);
    for (const [k, r] of Object.entries(data.trackRoutes)) if (r.from !== 'routes') console.warn(`line ${lineId} ${k}: the line file's route, not the route file's: ${r.why}`);
    // the tram leans as the rails drawn under it (#715): with the city's track, the route's cant and cross level are its
    // edges' (data/city.cant.json, data/city.crosslevel.json) read along the route's pieces, not the line build's
    // (tools/cant.py, tools/cross_level.py), which stood up to 9 cm of cross level off the rails on line 9
    if (lean) routeLean(data, lean.ca, lean.cl);
    // what stands on the track: the city's placement read along the route (data/city.placement.json,
    // tools/city_placement.py; src/cityLists.js, #32), in place of the line file's lists; ?lists=line keeps the line's
    if (params.get('lists') !== 'line') {
      const pl = await load.get('data/city.placement.json');
      if (!pl.ok) throw new Error(`line ${lineId}: no data/city.placement.json (tools/city_placement.py), what stands on its track (?lists=line: the line file's)`);
      const c = applyCityLists(data, await pl.json());
      console.log(`line ${lineId}: the city's lists: signals ${c.signals.matched} the line's (${c.signals.lineOnly.length} the line's alone: ${c.signals.lineOnly.map((x) => `s ${x.s} ${x.rule}`).join(', ') || 'none'}; ${c.signals.cityOnly.length} the city's alone, no car lanes), stops ${c.stops.matched} of ${data.stops.length}, crossings ${c.crossings.line} → ${c.crossings.city}`);
      // the junctions' controllers (data/city.junctions.json, tools/junctions.py; #33): a signal of one runs on its
      // program (src/lineJunctions.js); without the file, or ?junctions=0, every signal keeps its own fixed cycle
      if (params.get('junctions') !== '0') {
        const jr = await load.get('data/city.junctions.json');
        const J = jr.ok ? await jr.json() : null;
        if (!J) console.warn(`line ${lineId}: no data/city.junctions.json (tools/junctions.py): the signals keep their own cycles`);
        else if (J.graph !== data.trackGraph.build) console.warn(`line ${lineId}: data/city.junctions.json is of graph build ${J.graph}, data/city.graph.json is ${data.trackGraph.build}: the signals keep their own cycles`);
        else data.junctions = J.junctions;
      }
    }
  }
  // the cars on the city's lanes (#1190): data/city.roads.json, data/city.lanes.json (tools/city_lanes.py) and the car
  // heads of data/city.heads.json, where the build has them and the lanes are of the roads file's build (src/traffic.js
  // _loadCityLanes); without them, or ?cars=line, on the line network's lanes (data/lineN.network.json)
  if (params?.get('cars') !== 'line') {
    try {
      const [r, l, h] = await Promise.all(CITY_CAR_FILES.map((n) => load.get(`data/city.${n}.json`)));
      if (r.ok && l.ok) {
        const [R, C, H] = await Promise.all([r.json(), l.json(), h.ok ? h.json() : null]);
        if (C.roads !== R.build) console.warn(`line ${lineId}: data/city.lanes.json is of roads ${C.roads}, data/city.roads.json is ${R.build}: the cars on the line network's lanes`);
        else Object.assign(data, { cityRoads: R, cityLanes: C, cityHeads: H });
      } else console.warn(`line ${lineId}: no data/city.lanes.json (tools/city_lanes.py): the cars on the line network's lanes`);
    } catch (e) { console.warn('the city\'s lanes not read', e); }
  }
  setLine(data.line);
  // (`?ground=tiles&objects=tiles`, #1145: the buildings, the trees and the bridge models are the tiles', the wire
  // under the bridges the build's, data/city.wire.json with its low points, and the ways on bridges on the decks the
  // build found on the tiles' models, data/city.bridgeways.json; the line's Geoportál files are then not read. A build
  // before the file held them reads the line's as before.)
  if (params?.get('ground') === 'tiles' && params.get('objects') === 'tiles') {
    try {
      const w = await load.get('data/city.wire.json');
      const file = w.ok ? await w.json() : null;
      if (file?.low && file.roofs) data.wire = file;
    } catch (e) { console.warn('the city\'s wire not read', e); }
    try {
      const b = await load.get('data/city.bridgeways.json');
      if (b.ok) data.bridgeWays = await b.json();
    } catch (e) { console.warn('the city\'s bridge ways not read', e); }
  }
  // optional Geoportál Praha import (tools/geoportal.py): LOD2 buildings, retaining walls, trees
  if (!data.wire) try {
    const geoRes = await load.get(`data/line${lineId}.geo.json`);
    if (geoRes.ok) {
      data.geo = await geoRes.json();
      const bin = await load.get(`data/${data.geo.buildings.file}`);
      if (bin.ok) data.geo.buildings.arr = new Int16Array(await bin.arrayBuffer());
      built[`line${lineId}.geo.json`] = data.geo;
    }
  } catch (e) { console.warn('no Geoportál data', e); }
  widenTramStreets(data); // street widths include the tram tracks running down the middle
  // optional surveyed streets (Prague DTM, tools/dtm.py) for the districts imported so far
  try {
    const r = await load.get(`data/line${lineId}.dtm.json`);
    if (r.ok) { data.dtm = await r.json(); built[`line${lineId}.dtm.json`] = data.dtm; }
  } catch { /* not imported for this line */ }
  // optional OSM traffic signals (stop lines, signalled crossings; .claude/tools/osm_signals.py for now)
  try {
    const r = await load.get(`data/line${lineId}.signals.json`);
    if (r.ok) { data.osmSignals = await r.json(); built[`line${lineId}.signals.json`] = data.osmSignals; }
  } catch { /* none for this line */ }
  // the feature layer (#14, tools/features.py): the line's placed objects, each with its source's id, kind, place,
  // heading and mount (the archive survey's covers, lamps, poles and signs; the surveyed shelter footprints). With the
  // tiles' objects and the city's placement holding the overhead line's supports the tiles draw them, and the game reads
  // the supports and the shelters from the placement (#1145): not read.
  if (!(params?.get('ground') === 'tiles' && params.get('objects') === 'tiles' && data.citySupports)) try {
    const r = await load.get(`data/line${lineId}.features.json`);
    if (r.ok) {
      const j = await r.json();
      data.features = readFeatures(j);
      if (data.features) built[`line${lineId}.features.json`] = j;
    }
  } catch { /* none for this line */ }
  // the network the build made (tools/network.py, #658): the traffic's roads, lanes, footways and doors, the signals
  // bound to the lanes, what the platforms read of the survey, the heights of what Start places. Start builds none of it.
  {
    const r = await load.get(`data/line${lineId}.network.json`);
    if (!r.ok) throw new Error(`line ${lineId}: no network file (data/line${lineId}.network.json, tools/network.py): ${r.status}`);
    data.network = await r.json();
    if (!(data.network.version >= 4)) throw new Error(`line ${lineId}: the network file has no crossings over a bridge (built before #823): python -P -E tools/network.py --lines ${lineId}`);
    built[`line${lineId}.network.json`] = data.network;
  }
  return { data, built, lineBuild };
}
