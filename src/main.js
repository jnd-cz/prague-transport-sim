// SPDX-License-Identifier: AGPL-3.0-or-later
import * as THREE from 'three';
import { compileAhead } from './compileAhead.js';
import { Route } from './route.js';
import { Terrain, Profile, makeGround, useGroundLookup, rockTunnels, bridgeModel, builtWays, DtmSurface, chainTunnels } from './terrain.js';
import { buildWorld, uploadWorld, worldParts } from './world.js';
import { buildStreetDetail } from './streets.js';
import { buildFurniture, loadFurniturePack } from './furniture.js';
import { groundStyles } from './groundDraw.js';
import { fetchGround, fetchGroundTiles, GroundTiles, windowPoints } from './groundFile.js';
import { fetchFar } from './farGround.js';
import { TileObjects } from './tileObjects.js';
import { RoadHeights } from './roadHeights.js';
import { NetworkFeed } from './networkFeed.js';
import { Footways } from './footways.js';
import { wireFromFile } from './wire.js';
import { Landmarks } from './landmarks.js';
import { fetchLandmarks } from './cityLandmarks.js';
import { Tram } from './tram.js';
import { fmtTime, fmtDev } from './game.js';
import { Hud, showTrip } from './hud.js';
import { TramAudio } from './audio.js';
import { makeT3, placeConsist, poseT3, setConsistLine, loadVehicle, vehicleAsked, pickVehicle, disposeModel, CONTACT_WIRE, RAIL_TOP } from './models.js';
import { loadRegistry, fileUrl, soundsFor } from './vehicles.js';
import { VehicleMenu, fleetDealer, ourSet } from './vehicleMenu.js';
import { Between } from './between.js';
import { Autopilot } from './autopilot.js';
import { createRun } from './run.js';
import { junctionTurns, indicating } from './indicators.js';
import { signalsAt } from './lamps.js';
import { Inspect } from './inspect.js';
import { Review, parseAt } from './review.js';
import { CITY, startCity } from './cityMain.js';
import { Reporter, canvasShot, place, noteError, failNote, addFacts } from './report.js';
import { PerfLog, machine, frameParts as P, GpuPasses, watchCompiles } from './perf.js';
import { PerfTest, PerfOverlay, offerPerf, REF_LINE } from './perfTest.js';
import { PerfReport } from './perfReport.js';
import { PerfStrip } from './perfStrip.js';
import { GFX, setting, setSetting } from './gfx.js';
import { AutoScale } from './autoscale.js';
import { TouchControls } from './touch.js';
import { Gamepad } from './gamepad.js';
import { runStreetBot, showBotPanel } from './streetbot.js';
import { t, getLang, setLang, applyStatic, onLangChange, setLine } from './i18n.js';
import { cardsFor } from './runCards.js';
import { runUrl } from './cityRun.js';
import { hereIndex } from './runPicker.js';
import { initRunPicker } from './runMenu.js';
import { Loader } from './loading.js';
import { createDebugOverlay, builtGeoJSON } from './debugOverlay.js';
import { runSeed } from './random.js';
import { trackStyles, loadHeightFacts } from './heights.js';
import { speedFacts } from './speedRules.js';
import { loadFigureFont, signFacts } from './speedSigns.js';
// the signs' fallback face (D-DIN) loads while the world does; the game waits for it before it draws them (#364)
const figureFont = loadFigureFont();
import { credits, logProvenance, fallbacks } from './provenance.js';
import { checkBuild } from './buildId.js';
import { initHelp } from './help.js';
import { initMenu } from './menu.js';
import { initFreeMenu, FREE } from './freeMenu.js';
import { initPackages } from './packagesMenu.js';
import { loadInstalled } from './packages.js';
import { Mirror } from './mirror.js';
import { CabFrame } from './cabframe.js';
import { CAB_FOV, makeView, poseCamera, leadFront, poseMirror, previewSpot, previewCamera, lookMax } from './cameras.js';
import { Controls, controlMode } from './input.js';
import { Sky, FAR_MARGIN, fetchForecast, outdoorTemperature } from './weather.js';
import { loadLine, CITY_TRACK_FILES, CITY_CAR_FILES } from './lineFiles.js';
import { GraphRoute } from './graphRoute.js';
import { People, PEOPLE_FILES, loadPeople } from './people.js';
import { PassengerView } from './passengerView.js';
import { Cars, CAR_FILES, loadCars } from './cars.js';

const $ = (id) => document.getElementById(id);

const load = new Loader();
applyStatic();
// line selection: ?line=N, else the last one played
let lines = [];
try { lines = await (await load.get('data/lines.json')).json(); } catch { /* single-line build */ }
const params = new URLSearchParams(location.search);
// The city's page (src/cityMain.js): `?line=city`, and an address that names no line, the menu then over the city where
// the player is (#1202); review mode on the city's tiles with `review` (#1107). This module's own start never runs then.
// (A line's review mode, its street bot and the performance test's reference run name their line, or take the last.)
if (params.get('line') === CITY || (!params.has('line') && !['review', 'bot', 'reftest'].some((k) => params.has(k)))) {
  await startCity(load, params, lines);
  await new Promise(() => {});
}
let lineId = params.get('line');
try { lineId = lineId || localStorage.getItem('tram.line'); } catch { /* storage unavailable */ }
if (!lineId || (lines.length && !lines.some((l) => l.line === lineId))) lineId = lines[0]?.line || '22';
// The city's tiles by default (#1145): their ground, and the objects on it as the window holds them, not built from
// the line's files at the start. `?ground=line`: the line's own world as before; `?objects=line`: the line's own
// objects on the tiles' ground (the checks compare them). (src/lineFiles.js reads the same two.)
if (!params.has('ground')) params.set('ground', 'tiles');
if (params.get('ground') === 'tiles' && !params.has('objects')) params.set('objects', 'tiles');
// The track drawn from the city's graph and its per-edge files by default (#715 stage D): the rails on the heights, beds
// and lean the tiles' ground was built with, the tram leaning as they do. `?tracks=line`: the line file's own tracks,
// which the line's own world (`?ground=line`) keeps.
if (!params.has('tracks')) params.set('tracks', params.get('ground') === 'line' ? 'line' : 'city');
// every file of the line at once (the optional ones may be missing); the T3 model alongside
const tiled = params.get('ground') === 'tiles'; // (the ground from the city's tile files, src/groundFile.js fetchGroundTiles)
const tileObjects = tiled && params.get('objects') === 'tiles';
// (with the tiles' objects the line's Geoportál files are read only where the build's wire file is an older one: src/lineFiles.js)
for (const f of ['json', ...(tileObjects ? [] : ['geo.json', 'bld.bin', 'features.json']), 'dtm.json', 'signals.json', 'ground.json', ...(tiled ? [] : ['ground.bin'])]) load.prefetch(`data/line${lineId}.${f}`);
if (tileObjects) { load.prefetch('data/city.wire.json'); load.prefetch('data/city.bridgeways.json'); }
if (tiled) load.prefetch('data/tiles.json');
if (params.get('tracks') !== 'line') for (const n of CITY_TRACK_FILES) load.prefetch(`data/city.${n}.json`); // (the city's track, src/lineFiles.js)
load.prefetch('data/city.graph.json'); // (the city's track graph the trams run on, src/lineFiles.js, #32)
if (params.get('cars') !== 'line') for (const n of CITY_CAR_FILES) load.prefetch(`data/city.${n}.json`); // (the city's lanes the cars drive on, #1190)
load.prefetch('data/city.routes.json'); // (the timetable's routes over it, src/routeFile.js)
load.prefetch('data/tiles/far.bin'); // (the city's far ground, src/farGround.js, #715 stage D; data before it has none)
load.prefetch('data/tiles/landmarks.bin'); // (the city's landmarks and silhouette, src/cityLandmarks.js; the same)
if (params.get('lists') !== 'line') load.prefetch('data/city.placement.json'); // (what stands on the track, src/cityLists.js)
if (params.get('lists') !== 'line' && params.get('junctions') !== '0') load.prefetch('data/city.junctions.json'); // (the junctions' controllers, src/lineJunctions.js)
// the tram models (assets/vehicles.json, #455): the ones loaded at start downloaded with the line
const vehicles = await loadRegistry((u) => load.get(u));
// the packages the player installed (#530, src/packages.js): checked and added after the repository's
try { await loadInstalled(); } catch (e) { console.warn('installed packages not read', e); }
for (const v of vehicles) if (v.preload) for (const f of v.files) load.prefetch(fileUrl(v, f.path), f.bytes);
// the pedestrians' figures (#251); ?boxpeople keeps the box figures
const figures = !params.has('boxpeople');
if (figures) for (const f of PEOPLE_FILES) load.prefetch(f);
// the street vehicles' models (#250); ?boxcars keeps the box cars
const carModels = !params.has('boxcars');
if (carModels) for (const f of CAR_FILES) load.prefetch(f);
// the T3's saloon the passengers use, whichever model is drawn (#249: tools/saloon.py --game; src/passengers/consist.js)
const SALOON = 'assets/passengers/t3-saloon.json';
load.prefetch(SALOON);
// (weights: the steps' usual milliseconds on line 17, measured with WORLD_PARTS' (src/world.js, #707: 2000, 500, 1500 and
// 300 before); the bar shares them with the downloads by time)
const PARTS = worldParts(tileObjects); // (the world's parts and their weights, the tiles' where they draw the objects)
load.plan([['terrain', 850], ['profile', 40], ['world', PARTS.reduce((a, p) => a + p[1], 0)], ['gpu', 300], ['tram', 120]]);
const { data, built, lineBuild } = await loadLine(load, lineId, params); // (the line's files: src/lineFiles.js)
const saloon = await (await load.get(SALOON)).json();
// wait for the rest before the build steps, which block the page
// the maintainer's facts (data/truth.json): track styles set how high top of rail stands over the surface
const truth = await loadHeightFacts();
// the prebuilt ground (tools/ground_mesh.py, #509): its tiles' lookups decoded in workers while the page goes on (#30).
// Every line has it: the layers the page built without it went, #510. ?keepgeo and ?bot keep every tile (the checks).
// (?ground=tiles: each tile from the city's tile files as the window asks for it, #715 stage D step 2)
const groundFile = tiled ? await fetchGroundTiles(load, lineId) : await fetchGround(load, lineId);
built[`line${lineId}.ground.json`] = groundFile.lineLayout || groundFile.layout;
checkBuild(lineId, lineBuild, built); // (a file of another build stops the load, naming the rebuild, #702)
// (the city's far ground: a file of another graph build than the line's route is not used, #702; the worker then makes
// the far ground from each tile as before)
let far = null;
try { far = await fetchFar(load); } catch (e) { console.warn('the city\'s far ground not read', e); }
if (far && data.route?.graph && far.graph !== data.route.graph) {
  console.warn(`data/tiles/far.bin: graph build ${far.graph}, the line's route ${data.route.graph}: not used`);
  far = null;
}
const groundTiles = new GroundTiles(groundFile, groundStyles(groundFile.layout), params.has('bot') || params.has('keepgeo'), far);
window.groundTiles = groundTiles; // (what is held: tools/bench/tiles.js)
groundTiles.onMade = (kind, key, ms) => P.event(kind, key, ms); // (the frame log's events: a hitch names them, #1225)
let previewS = null; // (the route position the menu shows: the ground's window holds the route ahead of it, #711)
// (the menu's window: its points, tools/test_loading.py)
window.menuWindow = () => (previewS === null ? null : windowPoints(previewSpot(route, previewS), route, previewS));
const groundLookups = groundTiles.loadLookups();
await Promise.all(vehicles.filter((v) => v.preload).flatMap((v) => v.files.map((f) => load.get(fileUrl(v, f.path)))));
await load.begin('terrain');
// (dev switch for comparing lint runs: ?notunnels)
data.allRoads = data.roads; // (the network's ways by their index: tools/network.py)
if (params.has('notunnels')) data.roads = data.roads.filter((r) => !r.t);
chainTunnels(data.roads); // road tunnels and bridges: heights between their real portals / abutments
// the track beyond both termini as the build walked it, so a two-car set standing at the first stop is on rails
const route = new Route(data.path, data.pathExt);
// the line's route over the city's track graph, which the trams' places run on (src/graphRoute.js, #32): the route
// file's for the timetable's shapes, along the drawn route's s (src/routeFile.js lineRoutes)
if (data.trackGraph) route.graphRoute = new GraphRoute(data.trackGraph, data.trackRoutes.path.pieces);
route.speedInfo = data.speed || null; // posted speeds and dedicated track (tools/osm_speeds.py)
// the curves' radius and the banked curves as the build worked them out (tools/cant.py, #478)
route.useBuilt(data.curvature.path, data.curvature.unit, data.cant, data.crossLevel && { ...data.crossLevel, c: data.crossLevel.path });
const terrain = new Terrain(data.terrain);
data.attribution = credits(built);
logProvenance(built);
// (the survey's ground level is the file's, through the file's lookup: its decks alone are triangulated here)
await groundLookups;
const groundLookup = groundTiles.lookup;
const dtm = data.dtm ? new DtmSurface(data.dtm, terrain, THREE, groundLookup) : null;
await load.begin('profile');
const styles = trackStyles(truth, data); // (the build's sections and lift, tools/track_styles.py, #479, #480)
const profile = new Profile(route, data, styles.lift, dtm, terrain, styles.liftBack); // (the built top of rail and structures, #197, #480)
const ground = makeGround(route, terrain, profile, dtm);
useGroundLookup(ground, groundLookup); // (src/terrain.js)
ground.tiles = groundTiles;
ground.styles = styles;
// the Mosty 3D decks anywhere (bridge ways off the route); with the tiles' models the decks the build found on them
ground.model = data.bridgeWays ? builtWays(data.bridgeWays) : bridgeModel(data.geo);
if (data.wire) ground.wire = wireFromFile(data.wire, data.tracks); // (the build's wire: no bridge model read for it, #1145)
window.lineStart = { wireFromFile: !!ground.wire?.fromFile, geo: !!data.geo, builtWays: !!ground.model?.fromBuild, features: !!data.features }; // (tools/test_line_tile_objects.py)
ground.rock = rockTunnels(terrain, route, profile); // our tunnels through rock
route.ground = ground;

// ------------------------------------------------------------------ renderer & scene
const canvas = $('gl');
// (GFX: the menu's drawing settings and the address's switches, src/gfx.js, #705)
const renderer = new THREE.WebGLRenderer({ canvas, antialias: GFX.antialias, logarithmicDepthBuffer: GFX.logDepth });
// (the programs compiled, from the first; the GPU's time per pass: src/perf.js, #1225 step 6)
watchCompiles(renderer.getContext());
const gpu = new GpuPasses(renderer.getContext());
window.gpuPasses = gpu;
// The render scale: the menu's setting, or what the automatic one chose so far on this page (src/autoscale.js);
// ?gfx=pr<n> draws at the ratio asked.
const autoScale = new AutoScale();
GFX.auto = autoScale.log;
let scaleSet = setting('scale');
// A change of the scale during a shift waits for the next frame's start (`rescale`, run in frame()): resizing the
// canvas clears it, and done after a frame's draw it showed that frame black (the tablet, #705).
let rescale = null;
function applyScale() {
  GFX.scale = GFX.fixed ? 1 : scaleSet === 'auto' ? autoScale.scale : +scaleSet;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, GFX.maxPixelRatio) * GFX.scale);
}
applyScale();
window.renderer = renderer; // (from the start, also in the menu: performance checks, tools/test_idle.py)
window.gfx = GFX; // (what the page draws with and what the automatic scale decided; a bench sets .fixed: no scale steps)
// Out of GPU memory (or the GPU reset), the browser drops the WebGL context. The world's geometry is no
// longer kept in JS after upload (uploadWorld), so it cannot be rebuilt here: say so and offer a reload
// instead of a frozen black screen.
// Leaving the page (another line from the menu, a reload, a link): the graphics memory goes back at once instead of
// whenever the browser collects the old page, and a page the browser kept for Back (its back/forward cache) loads
// afresh rather than resuming without it (#350). Not on a hidden tab: that is visibilitychange, and the world stays.
let leaving = false;
addEventListener('pagehide', () => {
  leaving = true;
  try { renderer.dispose(); renderer.forceContextLoss(); } catch { /* (already lost) */ }
});
addEventListener('pageshow', (e) => { if (e.persisted) location.reload(); });
canvas.addEventListener('webglcontextlost', (e) => {
  e.preventDefault();
  if (leaving) return; // (our own release above, not the browser's)
  // (window.game, not game: the context can be lost while the world uploads, before `let game` below
  // is reached, and reading it then threw instead of showing this card)
  if (window.game) window.game.paused = true;
  const card = $('resultsCard');
  card.innerHTML = `<h1>${t('gl.lost')}</h1><p>${t('gl.lostWhy')}</p><button class="primary" id="glReload">${t('gl.reload')}</button>`;
  $('results').classList.remove('hidden');
  $('glReload').onclick = () => location.reload();
  noteError('contextlost', 'WebGL context lost');
  failNote('contextlost', card);
});
const scene = new THREE.Scene();
const debugOverlay = createDebugOverlay(scene);
const sky = new THREE.Color('#b9cfe0');
scene.background = sky;
scene.fog = new THREE.Fog(sky, 180, 950);
// (CAB_FOV: src/cameras.js; its far plane follows the fog's end, src/weather.js Sky: past it everything is the sky's colour, #610)
const camera = new THREE.PerspectiveCamera(CAB_FOV, 1, 0.3, 950 * FAR_MARGIN);
const hemi = new THREE.HemisphereLight(0xdfe9f5, 0x6b6a5c, 1.6);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xfff1dc, 1.6);
sun.position.set(-300, 500, 200);
scene.add(sun);

let needDraw = false; // (a resized canvas is cleared: the frame after it draws, idle or not)
function resize() {
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setSize(w, h, false);
  needDraw = true;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();

// ------------------------------------------------------------------ weather and the view
let world = null, landmarks = null, objects = null; // (objects: what the tiles draw, src/tileObjects.js)
// the sky, the light, the rain and the snow (src/weather.js)
const weather = new Sky({ scene, camera, sky, sun, hemi });
const view = makeView(); // (the cab's or the outside view, where the head is turned, the zoom: src/cameras.js)


// The world is built once (in the loading step 'world'); the weather only sets the sky, the light, the
// precipitation and the materials' state (src/weather.js): instant, so it could change during a shift.
async function buildCity() {
  await load.parts(PARTS);
  if (data.features || tileObjects) loadFurniturePack(); // (the tiles draw the furniture too, #1145)
  // (what the tiles of this build hold in the line's place: the bridge models where the build cut them for the tiles,
  // the zebras' paint and the survey's decks where the index names their layers; the street detail, furniture, shelters
  // and the overhead line over the tracks where the city's placement has the supports, the line's feature layer not
  // read, #1145; the tunnels stay the line's, #1152)
  const L = tileObjects ? groundFile.index.layers : {};
  const placed = tileObjects && !data.features && data.citySupports && L.features && L.tracks;
  const fromTiles = tileObjects && new Set(['buildings', ...(L.buildings?.bridges === 1 ? ['bridges'] : []), ...['zebras', 'decks'].filter((l) => l in L),
    ...(placed ? ['features', 'overhead'] : [])]);
  world = await buildWorld(scene, data, route, ground, (part) => load.partDone(part), { tileObjects: fromTiles });
  window.lineStart.spans = route.catenary?.length ?? 0; // (the spans the game hangs its signs from: tools/test_line_tile_objects.py)
  if (tileObjects) {
    // (the stops' platforms, signs and rule's shelters are the tiles' alone, #1058)
    const layers = ['buildings', 'trees', ...['zebras', 'decks'].filter((l) => fromTiles.has(l)), ...(L.platforms ? ['platforms'] : []), ...(placed ? ['features', 'tracks'] : [])];
    if (L.platforms?.furniture !== 1) console.warn('the tiles have no stop signs (built before #1058: python -P -E tools/tile_platforms.py): none is drawn');
    // (the city's lanes stand on their edges' heights from the tiles' network layer, src/roadHeights.js, #1190)
    const net = groundFile.index.layers.network, heights = net ? new RoadHeights(net) : null;
    ground.roadHeights = heights;
    // (and the walkers walk its footways, src/footways.js, #1192; `?walkers=line`: the line's own walks)
    const foot = net && params.get('walkers') !== 'line' ? new Footways(net) : null;
    ground.footways = window.footways = foot;
    // (both from the tiles within reach of the tram, settled at fixed steps of a run, not as the scenery's files arrive:
    // src/networkFeed.js; with them a seed's run walked otherwise each time, #1304)
    ground.network = window.networkFeed = heights ? new NetworkFeed(groundFile.index, [heights, ...(foot ? [foot] : [])]) : null;
    objects = window.tileObjects = new TileObjects(world, groundFile.index, groundTiles, { layers, lookup: groundTiles.lookup, rails: false, near: world.userData.near });
    objects.onMade = (key, ms, n) => P.event('objects', key, ms, n); // (the frame log's events, #1225)
    const setWeather = world.userData.setWeather;
    world.userData.setWeather = (w) => { setWeather(w); objects.setWeather(w); };
  }
  // (the ground's window before the first frame round the stop the menu shows first (fillTrips), where its preview's
  // camera stands, and the route ahead of it, #30, #711; the 'gpu' step uploads its tiles with the world)
  const t0 = performance.now(), s0 = data.stops[0].s + 6;
  await groundTiles.settle(windowPoints(previewSpot(route, s0), route, s0), groundTiles.reach(scene.fog.far), null, scene.fog.far);
  window.groundTimes = { ...groundTiles.times, window: Math.round(performance.now() - t0) }; // (the workers' ms, summed; the window's wait)
  if (objects && (params.has('bot') || params.has('keepgeo'))) await objects.whole(); // (the checks read the whole line)
  if (data.features) world.add(buildStreetDetail(data, ground, world.userData.near));
  // (IPR's benches, bins, bicycle stands and bollards on the layer's records, #889: its pack fetched while the world builds)
  if (data.features) world.add(await buildFurniture(data, ground, world.userData.near));
  window.nearBatches = world.userData.near; // (what the distance rules leave out: .log)
  // (the city's landmarks and silhouette past the far plane, #715 stage D step 4; data before the file: the line's)
  let city = null;
  try { city = await fetchLandmarks(load); } catch (e) { console.warn('the city\'s landmarks not read', e); }
  const lm = city || world.userData.landmarks;
  if (lm) {
    landmarks = window.landmarks = new Landmarks(lm.pos, lm.nor, lm.col, [hemi, sun], lm.list, lm.geoms, lm.occluders);
    landmarks.source = city ? 'city' : 'line';
    landmarks.base = city ? city.base : lm.baseMed; // (the ground the rule's "high" stands over)
    landmarks.ids = city?.ids || null; // (b3d:N a building of the rule, dsm@E,N a structure the review made one)
  }
  ground.dtm?.seal(); // (the survey's heights are final now: faster lookups for the simulation, #245)
  window.world = world; // read by the lints (tools/lint.js)
}

await load.begin('world');
await buildCity();
weather.apply('dry', world);
await load.begin('gpu');
uploadWorld(world, renderer, scene, camera, params.has('bot') || params.has('keepgeo')); // (src/world.js)
await load.begin('tram');
// a vehicle loaded (its files, its template) and credited once; one that fails stays out and makeT3 builds the
// first loaded one before it in the index (the built-in car loads always)
const credited = new Set();
async function useVehicle(id) {
  const v = vehicles.find((x) => x.id === id);
  if (!v) return;
  try { await loadVehicle(v, (u) => load.get(u)); }
  catch (e) { console.warn(`vehicle ${id} not loaded`, e); return; }
  if (v.licence.credit && !credited.has(id)) { credited.add(id); data.attribution += ` ${v.licence.credit}`; $('attrib').textContent = data.attribution; }
}
for (const v of vehicles) if (v.preload) await useVehicle(v.id);
let people = null;
if (figures) {
  try { people = new People(scene, await loadPeople(await Promise.all(PEOPLE_FILES.map((f) => load.get(f))))); }
  catch (e) { console.warn('pedestrian figures not loaded: the box figures stay', e); }
}
window.people = people;
// our set's passengers drawn by the figures (#249 step 3; src/passengerView.js), with them
const paxView = people ? new PassengerView() : null;
window.paxView = paxView;
let cars = null;
if (carModels) {
  try { cars = new Cars(scene, await loadCars(await Promise.all(CAR_FILES.map((f) => load.get(f))))); }
  catch (e) { console.warn('car models not loaded: the box cars stay', e); }
}
window.cars = cars;
// our tram's vehicle in the menu: the model, its set, livery and sounds (src/vehicleMenu.js)
const vehicleMenu = new VehicleMenu(vehicles, useVehicle);
// the T3 ran in two-car sets on most lines; line 23 is the single-car heritage line
const lineCars = data.line === '23' ? 1 : 2;
// The run number card behind the windscreen (maintainer, 2026-10-23): the depot's digit and the run's two
// digits (801 = depot 8, run 01); a tram keeps its run number for its whole time out in service;
// night and late-evening runs (single cars) are numbered from 51. Prepared for data the line files
// do not have yet: `data.runs[trip] = { depot, run }` (which run serves each timetable trip, from the
// PID GTFS or the run lists published by enthusiasts, e.g. pražské tramvaje / forums; a build tool to
// come). Until then a placeholder: depot 8, a day run (01-49) from the trip's place in the timetable.
function runNumber(trip) {
  const r = data.runs?.[trip];
  if (r) return `${r.depot}${String(r.run).padStart(2, '0')}`;
  return `8${String((trip % 49) + 1).padStart(2, '0')}`;
}
// (the destination card: the last stop until a shift says otherwise)
const lastStop = data.stops[data.stops.length - 1].name;
// (a T3SUCS, the tram the simulation drives with its TR 37 equipment, or the player's preferred set; AI trams are
// dealt the types and numbers of their vehicle's fleet: assets/*/vehicle.json `fleet`, src/vehicles.js FleetDealer)
let tramModel = makeT3({ line: data.line, cars: lineCars, vehicle: $('optModel').value, dest: lastStop, run: runNumber(0),
  dealt: ourSet(fleetDealer($('optModel').value, 0), $('optModel').value, lineCars) });
scene.add(tramModel);

const hud = new Hud();
const audio = new TramAudio();
let tram = new Tram();
let game = null;
let traffic = null;
let run = null; // the shift's run (src/run.js): its game, traffic, autopilot and tram, stepped each frame
let pilot = null; // autopilot driving the tram (watch the ride), or null
// our tram's lamps (#436): the indicators ('left', 'right', 'hazard' or none: the driver's switch, the autopilot's
// own while it drives), the high beams (latched on, or held for a flash); the line's junction turns and the
// stops where passengers cross a car lane, where the autopilot indicates (src/indicators.js)
const lamps = { indicate: null, high: false, held: false, lit: false, turns: [], kerb: [] };

// ------------------------------------------------------------------ menu
const selStop = $('selStop'), selTrip = $('selTrip');
function menuTexts() {
  $('routeName').textContent = t('menu.routeName', {
    from: data.stops[0].name, to: data.stops[data.stops.length - 1].name,
    km: (route.length / 1000).toFixed(1), stops: data.stops.length, trips: data.timetable.length,
  });
  $('help').innerHTML = t('help');
}
$('attrib').textContent = data.attribution;
// a deployed copy says which commit and data it is (tools/deploy.py writes version.json; not asked for
// on a local server, where it would only be a 404 in the console)
if (!['localhost', '127.0.0.1'].includes(location.hostname)) fetch('version.json').then((r) => (r.ok ? r.json() : null)).then((v) => {
  // (a tagged release by its name, as the changelog has it, #931)
  if (v) $('attrib').textContent += ` · Version ${v.tag ? `${v.tag}, ` : ''}${v.commit.slice(0, 7)} (${v.deployed.slice(0, 10)}), data ${v.data?.snapshot ?? '?'}.`;
  window.deployVersion = v; // (in each report, src/report.js)
}).catch(() => { /* not deployed */ });
$('line').textContent = data.line;
$('menuLine').textContent = data.line;
const selLine = $('selLine');
// (the built lines as legacy, under the free ride: the user, 2026-12-10, #1185)
const legacyLines = document.createElement('optgroup');
legacyLines.label = t('menu.legacyLines');
for (const l of lines.length ? lines : [{ line: data.line, from: data.stops[0].name, to: data.stops[data.stops.length - 1].name }]) {
  // a run that changes its number on the way: "9 → 10: Sídliště Řepy → Sídliště Řepy (via …)"
  const label = l.then ? `${l.line} → ${l.then}: ${l.from} → ${l.to} (${l.via})` : `${l.line}: ${l.from} → ${l.to}`;
  legacyLines.append(new Option(label, l.line));
}
selLine.append(legacyLines);
selLine.value = data.line;
// "Free ride" first in the list (#1146, src/freeMenu.js): its own form in the Drive tab; Start opens the ride
const freeMenu = initFreeMenu({ selLine, graph: data.trackGraph || null });
selLine.addEventListener('change', () => {
  freeMenu.toggle();
  if (selLine.value === FREE) return;
  try { localStorage.setItem('tram.line', selLine.value); } catch { /* storage unavailable */ }
  if (selLine.value !== String(data.line)) location.search = `?line=${selLine.value}`; // a different line loads a different world
});
applyStatic();
menuTexts();
$('optLang').value = getLang();
$('optLang').addEventListener('change', () => setLang($('optLang').value));
initHelp();
initPackages({ onChange: () => vehicleMenu.refresh() });
onLangChange(() => { legacyLines.label = t('menu.legacyLines'); menuTexts(); vehicleMenu.refresh(); const v = selTrip.value; fillTrips(); selTrip.value = v; touch.labels(); });
// on-screen controls on a phone or tablet (src/touch.js): buttons that send the keys
const touch = new TouchControls({ deadman: () => game?.opts.deadman, sheet: () => hud.panel.toggleSheet() });
// a gamepad (src/gamepad.js): its buttons and triggers send the keys too
const pad = new Gamepad({
  onConnect: (id) => game?.msg(t('msg.pad', { name: id.replace(/\s*\(.*$/, '') }), 'info', 4),
  onLook: (x) => { const m = lookMax(camera); view.lookTarget = -x * (x > 0 ? m.right : m.left); }, // (the right stick: as far as Q / E at its end)
});
data.stops.slice(0, -1).forEach((s, i) => selStop.add(new Option(`${i + 1}. ${s.name}`, i)));

function fillTrips() {
  const si = +selStop.value;
  selTrip.innerHTML = '';
  const now = new Date();
  const nowSec = now.getHours() * 3600 + now.getMinutes() * 60;
  let best = 0, bestD = Infinity;
  data.timetable.forEach((trip, i) => {
    selTrip.add(new Option(t('menu.tripOption', { dep: fmtTime(trip[si]).slice(0, 5), first: data.stops[0].name, t0: fmtTime(trip[0]).slice(0, 5) }), i));
    const d = trip[si] - nowSec;
    if (d >= 0 && d < bestD) { bestD = d; best = i; }
  });
  selTrip.value = best;
  previewAt(data.stops[si].s + 6);
}
selStop.addEventListener('change', fillTrips);
fillTrips();
// a trip asked for by the page's address (the run picker opening another line's world, #985): ?from=<stop>&dep=<s>
if (params.has('from')) {
  const si = data.stops.slice(0, -1).findIndex((st) => st.name === params.get('from'));
  if (si >= 0) { selStop.value = si; fillTrips(); }
}
if (params.has('dep')) {
  const k = data.timetable.findIndex((row) => row[0] === +params.get('dep'));
  if (k >= 0) selTrip.value = k;
}

// The run cards from the timetables (#985): the game's (data/tram.gtfs.zip, when the data has it) and those the player
// loaded, kept in this browser (src/runMenu.js); runNumber reads them for the line's trips (src/runCards.js) from the next
// shift. The run picker (src/runMenu.js, src/runPicker.js): one of this line's trips sets the start stop and trip, one
// of another built line opens its world, one the city's graph covers opens the city's page on it (src/cityRun.js; the
// day's timetable picked there as here).
// null where a shape's route (data/city.routes.json) runs along this line's drawn route, else why not (#32)
const offDrawnOf = new Map();
function offDrawn(shape) {
  if (!data.routeFile) return null;
  if (!offDrawnOf.has(shape)) {
    const e = data.routeFile.edgesOf([shape]), a = e.error ? e : data.routeFile.along(e.edges, data.route.path);
    offDrawnOf.set(shape, a.error ?? null);
  }
  return offDrawnOf.get(shape);
}
const picker = initRunPicker({
  vehicleRuns: truth.vehicleRuns, lines, routeFile: data.routeFile || null, graph: data.trackGraph || null, line: data.line,
  here: () => hereIndex(data.line, data.stops[0].name, data.timetable), offDrawn, stopName: () => data.stops[+selStop.value]?.name,
  onDay: (got) => {
    const cards = cardsFor(got.trips, got.runs, data.line, data.stops[0].name, data.timetable);
    data.runs = cards.map((c) => (c ? { depot: c.depot, run: c.run } : undefined));
    return { cards, found: cards.filter(Boolean).length, trips: data.timetable.length };
  },
  onNone: () => { data.runs = undefined; },
  onPick: (x, stop) => {
    if (x.w.here !== undefined) {
      const si = stop ? data.stops.slice(0, -1).findIndex((st) => st.name === stop) : 0;
      selStop.value = Math.max(0, si);
      fillTrips();
      selTrip.value = x.w.here;
    } else if (x.w.line) {
      try { localStorage.setItem('tram.line', x.w.line); } catch { /* storage unavailable */ }
      location.search = `?line=${encodeURIComponent(x.w.line)}&dep=${x.r.dep}${stop ? `&from=${encodeURIComponent(stop)}` : ''}`;
    } else if (x.w.city) location.search = runUrl(x.r.id, picker.day.date, x.r.si ?? 0); // (by a stop: from it, #1202)
  },
});

// The run's options from the menu (#226): what start() and src/run.js createRun read; a bench starts a run with its own
// over these (window.startRun), as clicking Start with the menu set that way
function menuOpts() {
  return {
    vehicle: $('optModel').value, sounds: $('optSounds').value,
    cars: $('optCars').value === 'auto' ? lineCars : +$('optCars').value,
    controls: controlMode(), weather: $('optWeather').value, temp: $('optTemp').value,
    trip: +selTrip.value, startStop: +selStop.value,
    assist: $('optAssist').checked, deadman: $('optDeadman').checked, autoSwitch: $('optAutoSwitch').checked,
    obstacles: $('optObst').value, autopilot: $('optAuto').checked, traffic: $('optTraffic').value,
  };
}
$('btnStart').addEventListener('click', () => { if (!freeMenu.on()) start(); else freeMenu.start(); });
// a bench's shift (#226): the menu's options with the bench's over them (seed, trip, startStop, weather, temp, obstacles,
// autopilot, ...), started as Start starts it; the run returned. The switches by their contacts unless the bench asks for
// the radio (autoSwitch): the menu's default since #1202 (the user, 2026-12-11), the checks still drive the contacts
// as main's baselines were driven; and at Low traffic unless the bench or the address (`?traffic=high`) asks for another:
// comparable to the line game's (maintainer, 2026-12-15; the decision record of #1140 §1, #1304)
window.startRun = async (opts = {}) => {
  const o = { ...menuOpts(), autoSwitch: false, traffic: params.get('traffic') || 'low', ...opts };
  // (a trip past the timetable as the menu took it: its select had no such option and read as trip 0. The drives ask
  // for trip 40; line 23 has 19 trips, so its drives have always run trip 0, and still do)
  if (!(o.trip >= 0 && o.trip < data.timetable.length)) o.trip = 0;
  await start({}, o);
  return run;
};

// extra: Game options over the menu's (the performance test's lead to the departure); o: the run's options (menuOpts)
async function start(extra = {}, o = menuOpts()) {
  // the loading screen painted before the shift's making blocks the page (#1315): 0.5 s for another shift and 1.1 s for
  // the first on the Arc A770 PC, with the menu standing frozen over it; the model's load named where it has files to read
  const fresh = !vehicleAsked(o.vehicle) && !!vehicles.find((x) => x.id === o.vehicle)?.files?.length;
  await load.show(t(fresh ? 'load.vehicle' : 'load.tram'));
  await useVehicle(o.vehicle);
  if (fresh) await load.show(t('load.tram'));
  audio.start();
  await figureFont;   // after audio.start: the click's activation unlocks the audio
  // the sound pack picked for the vehicle (#528, #636), the built-in sounds where none is
  try { await audio.usePack(soundsFor(pickVehicle(o.vehicle), o.sounds)); } catch (e) { console.warn('sound pack not loaded: the built-in sounds play', e); await audio.usePack(null); }
  const { cars, vehicle } = o;
  view.zoom = view.zoomTarget = 1;
  // the run's seed: the bench's, else ?seed=N, window.runSeed or a fresh one (src/random.js)
  const seed = o.seed ?? runSeed();
  const dealer = fleetDealer(vehicle, seed), ours = ourSet(dealer, vehicle, cars);
  if (tramModel.userData.cars.length !== cars || tramModel.userData.vehicle !== pickVehicle(vehicle)?.id
    || String(tramModel.userData.fleet) !== String(ours.numbers) || tramModel.userData.livery !== (ours.livery ?? null)) {
    scene.remove(tramModel);
    people?.detach(tramModel); // (the passengers' figures on its cars back to the people, #249)
    disposeModel(tramModel);
    tramModel = makeT3({ line: data.line, cars, vehicle, dest: lastStop, run: runNumber(0), dealt: ours });
    scene.add(tramModel);
  }
  if (run) { run.gameView.dispose(); run.trafficView.dispose(); }
  weather.apply(o.weather, world);
  sWas = null; carry = 0; between.clear(); // (the steps start afresh with the shift: fixedSteps, drawnS, src/between.js)
  run = createRun({ scene, data, route, ground, audio, saloon }, {
    ...o, seed, dealer, toutAt: outdoorTemperature(o.temp), extra,
    facts: { substations: truth.substations?.list, speedFacts: speedFacts(truth), signFacts: signFacts(truth) },
  });
  ({ game, traffic, tram } = run);
  // (the stop crowd's places the boarders walked from stay empty, #249: src/passengerView.js)
  if (paxView) run.gameView.usedSpots = (stop) => paxView.usedAt(stop);
  pilot = run.pilot;
  perfLog.reset({ line: data.line, model: tramModel.userData.vehicle, cars, weather: o.weather, controls: tram.eq.mode, autopilot: o.autopilot });
  // the line number shown on the tram, the top bar and in messages follows the run
  // (the line, and beside it the direction and the run where the timetable gives one: src/hud.js showTrip)
  const showLine = (l) => {
    $('line').textContent = l; setLine(l); setConsistLine(tramModel, l, game.destination, runNumber(game.opts.tripIndex));
    const r = data.runs?.[game.opts.tripIndex];
    showTrip(game.destination, r ? `${data.line}/${r.run}` : null); // (the run is its group's: 9 going on as 10 is 9's)
  };
  showLine(game.line);
  game.onLineChange = showLine;
  debugOverlay.reset();
  Object.assign(lamps, { indicate: null, high: false, held: false, turns: junctionTurns(route, game.switches), kerb: game.stops.filter((st) => st.vienna).map((st) => st.target) });
  game.lamps = lamps; // (the console and tests: the junction turns and kerb stops found, the lamps' state)
  controls.reset();
  window.run = run;
  window.hud = hud; // (its cost measured: tools/bench/hud.py)
  game.provenance = { files: built, fallbacks: () => fallbacks(built) }; // where each list came from (#10)
  game.mirror = mirror.stats;
  window.camera = camera;
  window.renderer = renderer; // performance checks from the console (renderer.info, the scene)
  window.scene = scene;
  window.traffic = traffic;
  // the compiled world as GeoJSON (docs/architecture.md §10.4), for the annotation editor
  window.exportBuiltGeoJSON = (save = true) => {
    const fc = builtGeoJSON(game, traffic, run.gameView);
    if (save) { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(fc)], { type: 'application/geo+json' })); a.download = `data-line${game.data.line}.built.geojson`; a.click(); }
    return fc;
  };
  window.tramModel = tramModel;
  // the ground's window round the tram and the route ahead in the scene before the shift shows (#711)
  previewS = null;
  const at = route.at(tram.s);
  await groundTiles.settle(windowPoints([at.x, at.y], route, tram.s), groundTiles.reach(scene.fog.far),
    (done, total) => load.wait(t('load.ground'), done / total), scene.fog.far);
  // (and the tiles' network layers round the tram, what the walkers walk and the lanes stand on: src/networkFeed.js,
  // #1192, #1304; a drive's checks settle them again at each chunk, tools/bench/u3.js)
  if (ground.network) await ground.network.sync(at.x, at.y);
  // the shift's programs compiled and its first frame drawn behind the screen, the mirror's too (its own target compiles
  // its own programs: 0.5 s): that frame took 0.86 s on the Arc A770 PC with the screen already closed, the picture
  // frozen (#1315)
  await compileAhead(renderer, scene, camera);
  updateCamera(0, performance.now() / 1000);
  drawWorld();
  $('mirror').classList.remove('hidden');
  await null; // (its box, kept by src/boxes.js, renewed by an observer: a microtask on)
  if (mirrorShown()) mirror.draw(performance.now(), true, poseOurMirror, tramModel);
  load.wait(null);
  $('menu').classList.add('hidden');
  // (the console's and the benches' game once its shift shows: made before its programs compile and the tiles' objects
  // come under the loading screen, #1315; a bench that took it at once sent its keys to a shift still behind the menu)
  window.game = game;
  touch.sync();
  $('results').classList.add('hidden');
  hud.show(true);
  $('mirror').classList.remove('hidden');
  game.msg(t('msg.shiftStart', { stop: game.stops[game.nextStop].name, time: fmtTime(game.stops[game.nextStop].sched).slice(0, 5) }), 'info', 7);
  if (params.has('bot')) streetBot();
  if (params.has('inspect')) inspect.toggle(true);
  if (params.has('debug')) debugOverlay.toggle(game, traffic, run.gameView);
}

// debugging (?bot): drive and walk every street in the surveyed DTM areas, list what looks wrong
async function streetBot() {
  game.paused = true;
  window.freeCam = true;
  hud.show(false);
  const css = document.createElement('style');
  css.textContent = '#pausePanel, #mirror, #action, #cab { display: none !important }';
  document.head.appendChild(css);
  const result = await runStreetBot({ world, traffic, ground, route, progress: (m) => game.msg(`street bot: ${m}`, 'info', 3) });
  window.streetBot = result;
  console.log('street bot', result.stats);
  const label = (P) => {
    const n = route.nearest(P.x, P.y);
    const st = n ? data.stops.reduce((a, b) => (Math.abs(b.s - n.s) < Math.abs(a.s - n.s) ? b : a)) : null;
    return `${st ? st.name : '?'} · ${n ? Math.round(n.d) : '?'} m from track · (${P.x.toFixed(0)}, ${P.y.toFixed(0)})`;
  };
  window.botPanel = showBotPanel(result, { scene, camera, label });
}

function showResults() {
  hud.show(false);
  $('mirror').classList.add('hidden');
  const served = game.log.filter((l) => l.dev !== undefined);
  const avg = served.length ? served.reduce((a, l) => a + Math.abs(l.dev), 0) / served.length : 0;
  const pen = Object.entries(game.penalties).filter(([, v]) => v >= 0.5)
    .map(([k, v]) => `<tr><td>${t(`pen.${k}`)}</td><td>−${Math.round(v)}</td></tr>`).join('');
  const rows = game.log.map((l) => `<tr><td>${l.name}</td><td>${l.dev !== undefined ? fmtDev(l.dev) : l.skipped ? t('res.requestPassed') : t('res.missed')}</td></tr>`).join('');
  $('resultsCard').innerHTML = `
    <h1><span>${data.line}</span>${t(game.failed ? 'res.derailed' : 'res.end')}</h1>
    <div class="sub">${game.stops[game.stops.length - 1].name} · ${fmtTime(game.clock)}</div>
    <div style="font-size:34px;font-weight:800;margin:6px 0">${t('res.points', { n: Math.round(game.score) })}</div>
    <div>${t('res.avgDev')} <b>${fmtDev(avg).slice(1)}</b></div>
    ${pen ? `<h3>${t('res.penalties')}</h3><table class="res">${pen}</table>` : ''}
    <h3>${t('res.stops')}</h3><table class="res">${rows}</table>
    <div id="perfAsk" class="sub" style="margin:10px 0"></div>
    <button class="primary" id="again">${t('res.again')}</button>`;
  $('results').classList.remove('hidden');
  $('again').onclick = () => { $('results').classList.add('hidden'); $('menu').classList.remove('hidden'); };
  offerPerf($('perfAsk'), perfLog, data.line, perfReport);
}

// ------------------------------------------------------------------ how it ran (#350)
// Every drawn frame of a shift goes into the frame-time log (src/perf.js); a note carries its summary, the
// machine and the load times, and a shift's end offers to send the summary (src/perfTest.js offerPerf).
const perfLog = new PerfLog();
window.perfLog = perfLog;
groundTiles.onFail = () => perfLog.tileFailed(); // (a ground tile that failed to decode, asked again later: #711)
// (a hitch's record, #1225 step 2: the renderer's counts and the tram's place and tile)
perfLog.watch(renderer, () => { if (!game) return null; const p = route.at(tram.s); return { x: p.x, y: p.y, tile: groundTiles.keyAt(p.x, p.y) }; },
  (d) => { d[0] = groundTiles.busy.size; d[1] = groundTiles.ready.length; d[2] = objects?.busy.size ?? 0; });
// (each tile's way, timed: step 4; set here, the log made: the load's tiles come before it)
groundTiles.onWay = (w) => perfLog.tileWay('ground', w);
if (objects) objects.onWay = (w) => perfLog.tileWay('objects', w);
const perfStrip = new PerfStrip(); // (the last minute's frames on the F8 overlay)
addFacts(() => ({ machine: machine(renderer), load: window.loadTimes || null, perf: perfLog.summary() }));
// the performance test (the menu, src/perfTest.js)
const perfTest = new PerfTest({
  data, params, renderer, canvas, perfLog, hud, selStop, selTrip, fillTrips, start, applyScale, resize,
  get game() { return game; }, get tram() { return tram; }, set rescale(f) { rescale = f; },
});
// the player's report of how the shift runs (src/perfReport.js, #1225): the pause panel's and the menu's button, a
// shift's end; the game paused while it is open
const perfReport = new PerfReport({ log: () => perfLog, renderer, line: () => data.line,
  pause: (on) => { if (!game) return true; if (on !== undefined) { game.paused = on; return on; } const was = game.paused; game.paused = true; return was; },
  live: () => !!game && !game.finished });

fetchForecast(); // (the outdoor temperature: src/weather.js)

// ------------------------------------------------------------------ pause panel
// The pause screen offers to continue or to leave the shift for the menu (pick another line,
// trip, weather...). The abandoned shift stays paused behind the menu until a new one starts.
$('btnResume').addEventListener('click', () => { if (game) game.paused = false; });
$('btnToMenu').addEventListener('click', () => {
  if (!game) return;
  game.paused = true;
  pilot = null;
  hud.show(false);
  $('mirror').classList.add('hidden');
  $('menu').classList.remove('hidden');
});

// ------------------------------------------------------------------ input (src/input.js)
// what the controls read of the page now; the autopilot they also set
const page = {
  get game() { return game; }, get tram() { return tram; }, get run() { return run; }, get traffic() { return traffic; },
  get pilot() { return pilot; }, set pilot(p) { pilot = p; }, get reporter() { return reporter; }, get inspect() { return inspect; },
};
const cabFrame = new CabFrame($('cabFrame'));
const mirrorShown = () => game && !view.chase && view.mirrorOn && !window.freeCam && !window.headless;
const controls = new Controls(page, { view, lamps, audio, camera, canvas, debugOverlay });
const { input } = controls;

// ------------------------------------------------------------------ camera & loop
// the contact wire's height over the rails above a set's first car (src/wire.js)
function wireOverCar(model) {
  const W = ground.wire, c = model.userData.cars?.[0]?.position;
  return W && W.low.length && c ? W.over(c.x, -c.z, c.y) : CONTACT_WIRE;
}
// the menu's preview over the route at s (src/cameras.js), our tram standing there
function previewAt(s) {
  previewCamera(camera, route, profile, s);
  previewS = s;
  placeTram(s);
}

function placeTram(s) {
  // each car rests on its two bogies, so it follows curves and pitches with the gradient
  placeConsist(tramModel, s, (q) => { const p = route.at(q); return [p.x, p.y, profile.height(q), route.rollAt(q)]; });
  if (!game) return;
  // the doors, the brake lamps and the track-brake shoes from the game; the collector on the wire (over the first car,
  // lower under a structure: ground.wire, src/wire.js, #71); the indicators and the high beams
  const braking = tram.brake > 500, clock = game.clock;
  if (pilot) lamps.indicate = indicating(lamps.turns, lamps.kerb, tram.s, tram.v, braking);
  poseT3(tramModel, { doors: game.otherDoorsOpenness, front: game.frontDoorOpenness, braking, track: tram.trackMagnets, collector: wireOverCar(tramModel) - RAIL_TOP,
    indicate: lamps.indicate, clock, highBeam: lamps.high || lamps.held });
  // the indicators' relay ticks in the cab as they go on and off
  const sig = signalsAt(lamps.indicate, clock), lit = sig.left || sig.right;
  if (lamps.indicate && lit !== lamps.lit) audio.emit(lit ? 'indicator.tick' : 'indicator.tock');
  lamps.lit = lit;
}

// the cameras (src/cameras.js): our tram placed where it is drawn, the camera posed by the view
function updateCamera(dt, t) {
  const s = drawnS();
  placeTram(s);
  if (window.freeCam) { tramModel.visible = true; return; } // debugging: camera set from the console
  tramModel.visible = view.chase;
  poseCamera(camera, view, { model: tramModel, s, tram, route, profile, dt, t });
  if (view.chase) { hud.panel.setLook(0); return; }
  // the cab's frame where the eye sees it, the panel's band turned with the head
  cabFrame.draw(camera, tramModel.userData.cars[0], leadFront(tramModel), game ? game.frontDoorOpenness : 0, mirrorShown() ? $('mirror') : null);
  hud.panel.setLook(view.look, lookMax(camera));
}

// ✉ Feedback (F9, #138, #350): a note with the moment's state and a screenshot, to feedback.php
const reporter = new Reporter({
  shot: () => canvasShot(canvas, drawWorld),
  pause: (on) => { if (on !== undefined) { game.paused = on; return on; } const was = game.paused; game.paused = true; return was; },
  state: () => {
    const g = game, p = route.at(tram.s), d = new THREE.Vector3(), c = camera.position, r = (v, k = 1) => Math.round(v * k) / k;
    camera.getWorldDirection(d);
    const yaw = Math.atan2(d.x, -d.z), deg = (v) => Math.round((v * 180) / Math.PI);
    const cam = { x: r(c.x, 10), y: r(-c.z, 10), z: r(c.y, 10), yaw: deg(yaw), pitch: deg(Math.asin(d.y)) };
    // (the place in review mode: the camera's target on the ground, seen from above at its heading)
    const tx = c.x + d.x * 20, ty = -c.z - d.z * 20;
    return {
      line: g.line, dataLine: data.line, trip: g.opts.tripIndex, startStop: g.opts.startStop, nextStop: g.stops[g.nextStop]?.name,
      clock: fmtTime(g.clock), weather: g.opts.weather, seed: g.runSeed, obstacles: g.opts.obstacles,
      mode: inspect.active ? 'inspect' : pilot ? 'autopilot' : 'driving',
      tram: { s: r(tram.s, 10), kmh: r(tram.v * 3.6, 10), notch: tram.notch, a: r(tram.a, 100), passengers: tram.passengers,
              x: r(p.x, 10), y: r(p.y, 10), z: r(profile.height(tram.s), 100) },
      camera: cam, ...place(cam.x, cam.y, data.frame.origin),
      review: `?line=${data.line}&review&at=${tx.toFixed(1)},${ty.toFixed(1)},${cam.yaw},45,60`,
      url: location.href, viewport: `${innerWidth}x${innerHeight}@${devicePixelRatio}`, ua: navigator.userAgent,
    };
  },
});

// dev inspect mode: the autopilot drives, time faster or slower, a mouse camera (src/inspect.js)
const inspect = new Inspect({
  camera, canvas, getGame: () => game, getTramModel: () => tramModel,
  onToggle: (on) => {
    if (on && !pilot) { pilot = new Autopilot(); game.autopilot = true; }
    if (on) game.paused = false;
    hud.show(!on);
  },
});
window.inspect = inspect; // (the console and tools/test_free_camera.py, as window.game)

// The landmarks past the far plane first (with the sky), then the world over them without clearing the colour (#610)
function drawWorld() {
  // (a review page's section is drawn through its own side camera, without the landmarks: src/reviewView.js, #1020)
  const ortho = review?.views.ortho;
  if (ortho) { renderer.render(scene, ortho); return; }
  // (the scene's matrices updated here, as the render would at its start, to name their time apart: #1225)
  P.begin('matrices'); scene.updateMatrixWorld(); P.end();
  scene.matrixWorldAutoUpdate = false;
  try {
    if (!landmarks) { gpu.pass('main'); renderer.render(scene, camera); return; }
    gpu.pass('landmarks');
    P.begin('landmarks'); landmarks.render(renderer, scene, camera); P.end();
    gpu.pass('main');
    const bg = scene.background;
    scene.background = null;
    renderer.autoClearColor = false;
    try { renderer.render(scene, camera); } finally { renderer.autoClearColor = true; scene.background = bg; }
  } finally { scene.matrixWorldAutoUpdate = true; }
}

let last = performance.now(), hudTimer = 0, lastDraw = 0;
// The game's steps (#722): each STEP long, the benches' and the checks' step, as many as the real time since the last
// frame needs, the rest carried to the next frame. So a seed and the same inputs give the same run at any frame rate
// (before: the frame's time cut into equal parts of at most 50 ms, 16.7 ms steps at 60 fps against the checks' 33 ms).
// Up to SPAN_MAX a frame: past that (a stall, a hidden tab coming back, a breakpoint) the game slows rather than run
// seconds at once; the game keeps real time down to 4 fps (#609: the 50 ms cap alone ran the maintainer's 16 fps perftests
// of 2026-11-15 at 74-80 % of real time). A frame between two steps draws our tram and the camera between them
// (drawnS), and the cars, the other trams and the game's movers too (src/between.js: recorded after the frame's last
// two steps, put back after the draw); the walkers are drawn as the last step left them.
const STEP = 1 / 30, STEP_MAX = 0.05, SPAN_MAX = 0.25;
let carry = 0, sWas = null;
const between = new Between();
window.between = between; // (tools/test_frame_rate.py)
// after a step the page draws from: where what it moved stands (a step the traffic did not take, paused or the shift
// over, moved none of it)
function recordStep(moved) {
  if (moved) between.record([...run.trafficView.movers(), ...run.gameView.movers()]);
  else between.hold();
}
function fixedSteps(span) {
  carry += span;
  const n = Math.floor(carry / STEP + 1e-9);
  carry = Math.max(0, carry - n * STEP);
  return new Array(n).fill(STEP);
}
// where our tram is drawn: between its place before the last step and after it, by the time carried since that step
// (none across a jump, a new shift or in inspect mode, whose steps are its own)
function drawnS() {
  if (sWas === null || inspect.active || Math.abs(tram.s - sWas) > 5) return tram.s;
  return sWas + (tram.s - sWas) * Math.min(1, carry / STEP);
}
// An idle page draws 4 frames a second (#149): the menu, a pause, the results, and review mode with its
// camera at rest. Driving, inspect mode and a moving review camera draw every frame; a hidden tab draws
// nothing (requestAnimationFrame stops). The GPU was busy on an idle tab at full frame rate.
const IDLE_MS = 250;
function idle() {
  if (review) return review.resting();
  if (!$('menu').classList.contains('hidden')) return true;
  return !!game && !inspect.active && (game.paused || game.finished);
}
window.drawCount = 0; // (draws so far: tools/test_idle.py)

function frame(now) {
  requestAnimationFrame(frame); // first, so an exception in one frame can't stop the loop
  // (the page's own time in this frame, and of it the game's steps and the draws' calls, for the frame log: src/perf.js)
  const began = performance.now();
  let logged = null, simMs = 0, drawMs = 0;
  P.drop(); // (the frame's named parts, src/perf.js FrameParts: #1225)
  if (rescale) { const turn = rescale; rescale = null; turn(); }
  const span = Math.max(0, Math.min(SPAN_MAX, (now - last) / 1000));
  const dt = Math.min(STEP_MAX, span); // (the camera, weather, sound and HUD: one step a frame)
  let simmed = 0;
  last = now;
  // window.headless: a dev tool steps the game itself (tools/traffic_lint.js); only draw
  if (game && !window.headless) {
    const inMenu = !$('menu').classList.contains('hidden');
    // (the tiles' network layers round the tram as it goes, as they come: no check reads a frame's, src/networkFeed.js)
    if (ground.network) { const q = route.at(tram.s); ground.network.frame(q.x, q.y); }
    const sounding = !inMenu && !game.paused && !game.finished && !(inspect.active && inspect.paused);
    audio.setActive(sounding, !inMenu && !game.paused && game.finished && !(inspect.active && inspect.paused));
    // (inspecting: several game steps per frame, or none while paused)
    const steps = inspect.active ? inspect.steps(span) : fixedSteps(span);
    input.deadman = controls.shiftHeld || pad.active;
    between.back(); // (the last draw's poses are gone before anything steps: the steps read some of them)
    if (inspect.active) between.clear(); // (its steps are its own, drawn as they leave the world)
    let step = null; // (the frame's last step's game half: its traffic's focus, src/run.js)
    const stepsFrom = performance.now();
    steps.forEach((h, i) => {
      const lastStep = i === steps.length - 1, drawn = i >= steps.length - 2;
      sWas = tram.s;
      controls.hold(h);
      if (!game.paused && !game.finished) simmed += h;
      P.begin('game'); step = run.stepGame(h, input, pilot); P.end();
      // (the traffic steps with the tram, as in the checks; posed for drawing on the frame's last two steps, the
      // last of which outside inspect mode runs after the camera has moved, below)
      if (inspect.active || !lastStep) {
        P.begin('traffic'); run.stepTraffic(step, camera, inspect.active ? lastStep : drawn); P.end();
        if (!inspect.active && drawn) recordStep(step.go);
      }
    });
    simMs = performance.now() - stepsFrom;
    controls.leverClicks();
    P.begin('crowd'); run.gameView.syncCrowd(); P.end();
    P.begin('camera'); updateCamera(dt, now / 1000); P.end();
    if (inspect.active) inspect.update(dt);
    P.begin('weather'); weather.update(dt, now / 1000); P.end();
    if (!inspect.active && step) {
      const from = performance.now();
      P.begin('traffic'); run.stepTraffic(step, camera); P.end();
      recordStep(step.go);
      simMs += performance.now() - from;
    }
    // The shift may have finished during game.update().
    if (game.finished) audio.setActive(false, !inMenu && !game.paused && !(inspect.active && inspect.paused));
    P.begin('sound'); audio.update(tram, game.currentLimit, dt); P.end();
    hudTimer -= dt;
    if (hudTimer <= 0 && !inMenu) { hudTimer = 1 / 30; P.begin('desk'); hud.update(game, game.opts); P.end(); }
    $('action').style.visibility = inMenu ? 'hidden' : '';
    document.body.classList.toggle('shift', !inMenu && !game.finished);
    $('pausePanel').classList.toggle('show', game.paused && !game.finished && !inMenu);
    if (game.finished && !game.resultsShown) {
      game.resultsShown = true;
      const ended = game;
      setTimeout(() => { if (game === ended) showResults(); }, 1500); // not if a new shift started meanwhile
    }
  }
  if (review) review.update(dt);
  P.begin('tiles'); if (world) groundTiles.tick(now, camera, route, previewS ?? tram.s, scene.fog.far); P.end();
  // (what stands on the tiles to the fog's end round the camera, as the line's own world stood)
  P.begin('objects'); objects?.tick(now, [camera.position.x, -camera.position.z], scene.fog.far); P.end();
  // (headless, once a second: every frame, the city drawn in software WebGL took most of a check's CPU,
  // about 9 cores for one page; nothing the checks read depends on drawing, #104)
  const lazy = idle();
  const draw = window.headless ? now - lastDraw > 1000 : !lazy || needDraw || now - lastDraw > IDLE_MS;
  if (draw) {
    needDraw = false;
    // (the movers between the last two steps, as our tram; back where the steps left them after the draw, below)
    if (game && !inspect.active && !window.headless) between.show(Math.min(1, carry / STEP));
    // (the right mirror's camera, posed for this frame while the mirror is shown: the people it shows near the tram are
    // animated too, and its cars are the near model, with their indicators and brake lamps: src/people.js, src/cars.js)
    const mirrorCam = game && mirrorShown() ? (poseOurMirror(mirror.camera), mirror.camera) : null;
    // (our set's passengers where its model shows them: its manifest's `passengers`, docs/vehicles.md)
    P.begin('people');
    if (people && game) people.sync(camera, run.trafficView, run.gameView, mirrorCam,
      paxView.sync(game, tramModel, run.gameView, !!pickVehicle(tramModel.userData.vehicle)?.passengers));
    P.end();
    P.begin('cars'); if (cars && game) cars.sync(camera, run.trafficView, run.gameView, mirrorCam); P.end();
    if (debugOverlay.on) debugOverlay.update(game, traffic); // (what holds each standing car, #560)
    placeLive?.tick(); // (F8's place watch, Alt+click: tools/bench/placeWatch.js, #1338)
    // (window.headlessDraw false: what a draw does for the checks, the world matrices the lints read, without its
    // pixels; the software draw took 5-12 cores of a page once a second, #411)
    // (driving only: the menu, a pause and the results draw 4 frames a second, #149; its GPU times into the log this
    // frame goes to, #1225 step 6)
    const driving = game && !lazy && !window.headless && !game.paused && !game.finished && !inspect.active;
    gpu.frame(driving ? perfTest.log(perfLog) : null, !perfTest.test);
    if (window.headless && window.headlessDraw === false) { scene.updateMatrixWorld(); camera.updateMatrixWorld(); }
    else {
      // (a refill redraws the mirror's cached picture too: paused at a shift's start it kept the first frame's, without
      // the trees then around the cab)
      P.begin('near');
      if (world?.userData.near?.update(camera, renderer.domElement.height, scene.fog.far) && window.mirror) window.mirror.last = null;
      P.end();
      const from = performance.now();
      P.begin('draw'); drawWorld(); P.end();
      gpu.end();
      gpu.wait(now, from); // (no GPU timer: the draw waited for, once a second)
      // (a performance test's stretch of draws waited for, counted from the draw's first call)
      perfTest.drawn(from);
      drawMs = performance.now() - from;
    }
    lastDraw = now; window.drawCount++;
    if (driving) {
      // (a performance test's stretches after its minute: the waited draws in no log, the windows in theirs)
      const log = perfTest.log(perfLog);
      logged = log?.frame(now, tram.s, renderer.info.render, simmed) ? log : null;
      // (the automatic render scale reads the same frames, but a performance test's: it measures at one scale)
      if (scaleSet === 'auto' && !GFX.fixed && !perfTest.test && autoScale.frame(now) !== null) rescale = () => { applyScale(); resize(); };
    }
  }
  if (perfTest.test) perfTest.step(now);
  if (perfOverlay.on) perfOverlay.update(now);
  perfReport.sync(); // (its buttons once the log holds enough)
  perfStrip.update(now, debugOverlay.on, perfLog);
  // Present the cached picture even on idle redraws; only active driving refreshes its texture.
  if (draw && mirrorShown()) {
    const from = performance.now();
    P.begin('mirror'); gpu.pass('mirror'); mirror.draw(now, !lazy, poseOurMirror, tramModel); gpu.end(mirror.drew); P.end();
    drawMs += performance.now() - from;
  }
  between.back();
  if (logged) logged.spent(performance.now() - began, simMs, drawMs, P);
}

// Right-hand rear-view mirror (by the front door): a small camera outside the cab looking back
// along the side of the set, rendered to a texture and shown mirrored in the frame at the right.
const mirrorHidden = [];
world.traverse(o => {
  // (the overhead wires stay: near the tram they show in a real T3 mirror, and lines are cheap)
  if (o.userData.mirrorDetail) mirrorHidden.push(o);
});
const mirror = new Mirror(renderer, scene, $('mirror'), mirrorHidden);
window.mirror = mirror; // cadence, target and excluded geometry are inspectable without changing the simulation
const poseOurMirror = (cam) => poseMirror(cam, tramModel); // (fixed to the lead car's body: src/cameras.js)

load.finish();
// What Start places from the network (data/lineN.network.json, tools/network.py, #658) stands on the heights the build
// read from the ground file (tools/network.py heights, #682): from here the bridges' and road tunnels' ways run between
// the build's heights at their chains' ends (during the load each read its own); the heads and the platforms read theirs
// from their records. The window drops the lookups past it, and Start reads none of them.
for (const [k, a, b] of data.network.ways) { const w = data.allRoads[k].way; if (w) ground.wayEnds.set(w, [a / 100, b / 100]); }
groundTiles.trim = true; // (the world is placed: from here the window drops the tiles past it)
// review mode (?review, src/review.js): the checks' findings on the map, no shift
let review = null;
if (params.has('review')) {
  review = new Review({ scene, camera, canvas, data, route, ground, world, url: params.get('review'), at: parseAt(params.get('at')), renderer });
  window.review = review;
} else if (params.has('seed') && (params.has('at') || params.has('t'))) {
  replayTo(params.get('replay') || 'drive', +params.get('seed'), { at: +(params.get('at') ?? Infinity), t: +(params.get('t') ?? Infinity) });
}
else {
  $('menu').classList.remove('hidden');
  if (params.has('reftest') && String(data.line) === REF_LINE) perfTest.start(true); // (the reference run, opened from another line)
}
requestAnimationFrame(frame);

// ?replay=CHECK&seed=N&at=S (or &t=T, the run's game seconds): a seeded check's run (tools/headless.py CHECKS) with
// that seed, stepped without drawing as the check steps it until our tram reaches s or the run's clock t, then handed
// over paused with the inspector on: a stuck scene or a reported moment of such a run, as it was (#157, #1338). u3,
// redruns, stops and traffic are one drive (`drive`, the default); the weathers and the loads the same drive with
// theirs. Its level the run's: the address's ?traffic= as the check's page had it, else startRun's. Each check's
// own watchers only read, so the drive is the check's (tools/test_repeat.py holds the replay to the check's state).
const REPLAY_WEATHER = { autumn: 'leaves', rain: 'rain', winter: 'snow' }, REPLAY_LOAD = { load10: 0.1, load90: 0.9 };
async function replayTo(check, seed, { at = Infinity, t = Infinity } = {}) {
  const { run } = await import('../tools/bench/stops.js');
  const t0 = performance.now();
  try {
    await run(seed, { weather: REPLAY_WEATHER[check], load: REPLAY_LOAD[check], stopAt: at, stopT: t, progress: (msg) => { document.title = msg; } });
  } finally { window.headless = false; }
  const g = window.game, where = `s ${Math.round(g.tram.s)}, ${Math.round(g.clock - window._u3.t0)} s in`;
  document.title = `Replay: ${check}, seed ${seed}, ${where}`;
  inspect.toggle(true); // (it starts the game running: paused after it)
  inspect.paused = true;
  g.paused = true;
  g.msg(`Replay of ${check}, seed ${seed}: ${where}, after ${((performance.now() - t0) / 1000).toFixed(0)} s`, 'info', 10);
}
window.replayTo = replayTo; // (tools/test_repeat.py: the replay against the check's own run)

// F8's place watch (#1338): with the overlay on, Alt+click on the ground watches the place within 60 m of it as the run
// goes: every car, walker and tram there, each lane's queue and what heads it, the lights (tools/bench/placeWatch.js, the
// same record and picture as tools/place_watch.py writes headless), the picture in a panel, renewed every 2 s; its
// links save the record and the picture. Another Alt+click moves it; × ends it. It only reads: the run is as it was.
let placeLive = null;
canvas.addEventListener('click', async (e) => {
  if (!e.altKey || !debugOverlay.on || !game) return;
  e.preventDefault();
  const r = canvas.getBoundingClientRect(), ray = new THREE.Raycaster();
  ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), camera);
  // (the ray met with the ground's surface, from the tram's height on: the tiles' meshes keep no arrays to raycast once
  // on the GPU, #710)
  const surf = traffic?.ground?.surface, p = new THREE.Vector3(), down = Math.max(1e-3, -ray.ray.direction.y);
  let h = game.profile.height(game.tram.s);
  for (let k = 0; k < 6; k++) {
    ray.ray.at(Math.max(0, (camera.position.y - h) / down), p);
    const g = surf ? surf.call(traffic.ground, p.x, -p.z) : null;
    if (!Number.isFinite(g)) break;
    h = g;
  }
  const { placeWatch, lanesOf, drawSvg } = await import('../tools/bench/placeWatch.js');
  placeLive?.end();
  const x = Math.round(p.x * 10) / 10, y = Math.round(-p.z * 10) / 10, w = placeWatch({ x, y, r: 60 })(game, traffic);
  const panel = document.createElement('div');
  Object.assign(panel.style, { position: 'fixed', right: '8px', top: '8px', width: '820px', maxHeight: '92vh', overflow: 'auto', zIndex: 60,
    background: '#fff', color: '#222', border: '1px solid #888', borderRadius: '6px', font: '12px system-ui, sans-serif', padding: '4px' });
  const bar = document.createElement('div'), img = document.createElement('img'), close = document.createElement('button');
  bar.textContent = `place watch ${x}, ${y} (60 m) `;
  close.textContent = '×';
  const save = (name, text, type) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.textContent = name; return a; };
  img.style.width = '100%';
  panel.append(bar, img);
  bar.append(close);
  document.body.appendChild(panel);
  let last = 0;
  const title = () => `line ${game.data.line} seed ${game.runSeed}: ${x},${y} within 60 m`;
  const draw = () => {
    const rec = w.result(), ids = new Set();
    for (const S of rec.samples) for (const c of S.cars) if (c[1] >= 0) ids.add(c[1]);
    const out = { ...rec, lanes: lanesOf(traffic, ids) }, svg = drawSvg(out, title());
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    bar.querySelectorAll('a').forEach((a) => a.remove());
    const stem = `place-line${game.data.line}-seed${game.runSeed}-${Math.round(x)}_${Math.round(y)}`;
    bar.append(' ', save(stem + '.json', JSON.stringify(out), 'application/json'), ' ', save(stem + '.svg', svg, 'image/svg+xml'));
  };
  placeLive = {
    tick() { w.after(); const now = performance.now(); if (now - last > 2000) { last = now; draw(); } },
    end() { panel.remove(); placeLive = null; },
  };
  close.addEventListener('click', () => placeLive?.end());
  window.placeLive = placeLive; // (the console and tools/test_place_watch.py)
});

// ------------------------------------------------------------------ performance overlay (src/perfTest.js)
const perfOverlay = new PerfOverlay(renderer, canvas, () => scaleSet);
// The menu's drawing settings (src/gfx.js, #705): the render scale applies at once; the antialiasing is the canvas's,
// given when the page loads, so its change loads the page again (not where the browser keeps no settings: the
// page would load as it was).
$('optScale').value = scaleSet;
$('optScale').addEventListener('change', () => { scaleSet = $('optScale').value; setSetting('scale', scaleSet); applyScale(); resize(); });
$('optAA').checked = setting('aa') === 'on';
$('optAA').addEventListener('change', () => {
  const want = $('optAA').checked ? 'on' : 'off';
  setSetting('aa', want);
  if (setting('aa') === want) location.reload(); else $('optAA').checked = !$('optAA').checked;
});
// ------------------------------------------------------------------ the menu's tabs and kept settings (#896)
// last: a kept setting is put back through its control's own change handler, every one of them set by now
initMenu({ audio });
