// SPDX-License-Identifier: AGPL-3.0-or-later
// The city's page (#715, #32 "Next, on this"): `?line=city` without `review`, or an address that names no line. The
// game's menu stands over it wherever the player is (#1202, src/cityMenu.js): a ride or a run started from it begins on
// this page with no page loaded (driveCity makes the cab, the sound, the controls and the menu once; rideCity a ride,
// stopped as the next one begins), and "Back to menu" pauses the ride behind it. With no ride in the address the menu
// opens over the place the last ride left on this device (KEPT), else over a quiet stop (QUIET): our tram stands there,
// no timetable's trams round it. A ride in the address starts at once, as from the menu:
//
// `&at=x,y` for where it starts (the edge nearest to it; the city frame's origin without), `&place=edge,off` on that
// edge, that many metres along it (`&dir` the way). The player's tram stands on the city's track graph
// (src/freeRide.js), the ground's tiles stream round it, and at each switch it takes the leg the switch lies in:
// Tab throws the next one faced. The tram is the game's own (src/tram.js), its model the built-in car, and its cab
// the line game's (#1123), by the game's own modules: the cab's frame and the mirror (src/cabframe.js, src/mirror.js),
// the desk and the overlays (src/hud.js), the controls in both modes with the touch buttons and the gamepad
// (src/input.js, src/touch.js, src/gamepad.js) and the sound (src/audio.js: the built-in sounds, the frogs of the
// route's switches and crossings). What those read of a shift's game the ride gives them (src/rideGame.js). Along its
// route stand the city's stops and tram signals, and the desk shows the speed the track allows (src/rideLists.js).
// The route's tram signals are heads of the city's junctions (#1195, #33): each junction
// near the player runs one controller for every tram through it (src/cityJunctions.js), the heads show its aspects,
// and our tram and the timetable's obey them (src/rideGame.js, src/cityTrams.js); `&seed=` fixes the controllers'
// phases. On a run the stops are the run's with the line game's stop rules and points, and the autopilot (O) drives it (#1184).
// The address: `&controls=advanced` (or `arcade`) and `&assist=0` over what the menu kept on this device.
//
// From the menu (#1146, src/freeMenu.js): `&from=` a platform (a stop record's id of data/city.placement.json): the
// tram's front at its stop sign, facing the way trams pass it; `&to=` an end stop's name: the way there over the graph
// as a one-ended tram may drive it (src/ridePlan.js), followed by the guide (src/rideGuide.js): the way on the
// minimap, each facing switch's side on the desk's chips and the ride's line, a new way where the tram leaves it.
// The ride's "Back to menu" opens the game's menu over it, the free ride and its stops still picked (src/freeMenu.js).
//
// Coming back opens the menu (#1261): a ride begun takes its part out of the address, so a reload or a tab opened again
// has none and the menu opens over the place the last ride left. The last ride is kept on this device (KEPT, `keep`):
// where it stands, its address part, the clock and a run's state (src/rideGame.js saved), as the tram leaves each stop,
// every SAVE_EVERY s of a ride, at "Back to menu" and as the page is left. The menu's Continue (src/cityMenu.js) begins
// it again there, paused (`resume`); behind the menu still, it is that ride. An address that names a ride (a link, a
// tool's or a test's) begins it at once, as before.
//
// `&served=LINE` with `&from` and `&to` (a platform's id or a stop's name) and `&via=` the platforms passed between
// them (ids, commas): a ride named by its platforms (#1450, src/platformRide.js), the guide's ways from each to the
// next driven as a run with no timetable: the platforms named, and LINE's on the way between them, are its stops,
// served by the stop rules, none with a departure, and the autopilot drives it as any run. No trip of a day is its
// own; the trams round it are a weekend day's (QUIET_DAY; `&day=` names another), and it begins at 10:00 or at
// `&clock=HH:MM[:SS]`. `&intro=ride` is the first screen's "Take a ride" (src/welcome.js): begun on the autopilot in the outside view,
// a strip naming the two things to try (src/rideStrip.js), the desk away, no points until the player
// takes over; `&intro=drive` its "First drive": the player's from the start with the simple controls, no points at
// all, and the lesson's prompts one at a time (src/lesson.js, src/lessonPrompt.js) until it ends or is skipped.
//
// `&trip=` a trip of the day's timetable (its GTFS id, from the menu's run picker, #985 step 3) with `&day=` its day
// (YYYY-MM-DD; the timetable picked as the menu picks it, src/timetables.js dayTimetable): the tram starts at the trip's
// first stop, or with `&stop=` at the call the menu picked, and follows the trip and its vehicle's next trips one after
// another over the graph, round the termini's loops between them (src/cityRun.js); the clock starts LEAD s before it
// leaves there, the doors open and the boarding done, the stops before it passed (src/rideGame.js). The run's own tram is not
// among the timetable's others. Past the run's end (its pull-in, or a trip the graph does not cover) the ride goes on free.
// A trip done shows its card, and the run's end and a derailment the end screen (src/runEnd.js, #1261): Ride on free or
// Back on the rails, Drive again (the address's ride from its start), Back to menu. ✉ and F9 send a note with the ride's
// state (src/report.js), on a ride and over the end screen. A wrong switch on a run (src/rideGame.js `off`) offers the
// ways back on the same card (`offerWays`): to the next stop or the shortest way on (src/ridePlan.js PlayerWays, followed
// by a src/rideGame.js guide), back to the stop served before it (its kept state, `snaps`), the run from its start, or
// its end there. The dead-man pedal is the menu's option, as in the line game. A wait before a run's departure may be
// skipped (src/skipWait.js): the clock FAST times its pace under the autopilot, to SKIP_TO s before it. Inspect mode (the
// line game's dev tool, src/inspect.js; I or `?inspect`, #1266): its steps, its camera, the autopilot on a run. A frame
// between two steps draws our tram, the camera and the timetable's trams between them (drawnS, as src/main.js, #1267).
// How it runs on the player's machine (#1225 step 1b, as the line game's, src/perf.js): a ride's driving frames go into
// the frame-time log with their named parts, a note carries the log, the machine and the load times, and the menu's
// performance test drives the city's reference run (src/perfTest.js CityPerfTest); the menu's FPS overlay too.
//
// `&route=` puts the tram on a timetable's route instead (#1017): `route=L22V5` a shape of data/city.routes.json, or
// `route=22&dir=1` a line's name and its direction (0 or 1; `dir` then reads as the timetable's), the shape most trips
// run by. The tram starts at the route's first stop and asks the switches ahead for the route's legs; the ride's line
// says the line and its next stop. A switch thrown against it (Tab) or the route's end, and the ride goes on free.
//
// The timetable's other trams run round the player (#35): the day's vehicle runs of the pinned feed (data/tram.gtfs.zip,
// src/gtfsRuns.js) over the graph (src/cityRuns.js), out of their depots, round the termini's loops to their next trips
// and back in; the ones near the player on its edges (src/cityTrams.js). `&time=HH:MM` sets the clock (08:00 without),
// `&trams=0` leaves them out.
import * as THREE from 'three';
import { Tram, PANTO_FROM_FRONT, CAR_PITCH } from './tram.js';
import { makeT3, placeConsist, poseT3, setConsistLine, setConsistDetail, makeTramSignal, disposeModel, loadVehicle, vehicleAsked, makePerson, pickVehicle, CONTACT_WIRE, RAIL_TOP } from './models.js';
import { RunCrowd } from './runCrowd.js';
import { StopAccess } from './stopAccess.js';
import { soundsFor } from './vehicles.js';
import { RideLists } from './rideLists.js';
import { speedFacts, FROG } from './speedRules.js';
import { checkLimits } from './edgeLimits.js';
import { makeView, poseCamera, poseMirror, leadFront, lookMax } from './cameras.js';
import { FreeRide, depotEdges, nearestEdge, pickRoute } from './freeRide.js';
import { Ways, Fleet, carsOf } from './cityRuns.js';
import { fleetDealer, ourSet } from './vehicleMenu.js';
import { CityTrams, timetableDetail } from './cityTrams.js';
import { CityJunctions } from './cityJunctions.js';
import { CityLamps } from './cityLamps.js';
import { CityTrackSigns } from './cityTrackSigns.js';
import { runSeed, rng } from './random.js';
import { cityTraffic, readCarFiles, carModels, peopleModels } from './cityTraffic.js';
import { readRuns, provisional } from './runCards.js';
import { runRoute, runOf, tripAt, forward, startStop, runUrl } from './cityRun.js';
import { dayRoutes, matchDay } from './dayRoutes.js';
import { listTimetables, dayTimetable, archiveIndex, timetableBuffer, layoutsFor, quietDay, timetablePool } from './timetables.js';
import { feedDays } from './gtfsRuns.js';
import { RideGame, OFF_ROUTE, OTHER_PLATFORM, COARSE } from './rideGame.js';
import { Hud, showTrip } from './hud.js';
import { TramAudio } from './audio.js';
import { Controls } from './input.js';
import { TouchControls } from './touch.js';
import { Gamepad } from './gamepad.js';
import { CabFrame } from './cabframe.js';
import { Mirror } from './mirror.js';
import { signalsAt, tramLights } from './lamps.js';
import { initCityMenu } from './cityMenu.js';
import { keptRide } from './freeMenu.js';
import { cityPlatforms, PlayerWays, terminalWay } from './ridePlan.js';
import { RideGuide } from './rideGuide.js';
import { showWelcome, wantsWelcome, readWelcome, rideNames, keepLesson } from './welcome.js';
import { actionOf } from './keys.js';
import { createCityOverlay } from './cityOverlay.js';
import { t, onLangChange } from './i18n.js';
import { Reporter, canvasShot, place, addFacts, noteError, failNote } from './report.js';
import { RunEnd } from './runEnd.js';
import { playerMessage } from './deployState.js';
import { Autopilot } from './autopilot.js';
import { WEATHER_LOOK, fetchForecast, outdoorTemperature } from './weather.js';
import { Inspect } from './inspect.js';
import { SkipButton, waitFor, goesOn, mmss, FAST, BUDGET } from './skipWait.js';
import { fmtTime } from './game.js';
import { junctionTurns, indicating } from './indicators.js';
import { PerfLog, machine, frameParts as P, GpuPasses } from './perf.js';
import { CityPerfTest, PerfOverlay, offerPerf } from './perfTest.js';
import { PerfReport } from './perfReport.js';
import { PerfStrip } from './perfStrip.js';
import { GFX, setting } from './gfx.js';
import { AUTO, TrafficAuto, autoLevel, keepVerdict } from './trafficAuto.js';

const STEP = 1 / 60;  // s: the simulation's step
const FIRST = 250;    // m round the tram held before the page opens (tiles of 500 m: four at most)
const LEFT = { thrown: 'a switch thrown against it', end: 'its end passed' };
// where the last ride stood on this device: { build (the graph's), edge, off, dir (the way along it), x, y }
const KEPT = 'tram.cityPlace'; // (the last ride, `keep`: its place, and since #1261 what Continue begins)
const SAVE_EVERY = 10; // s of a ride between its records (and as the tram leaves each stop)
const OFF_LOOK = 12;   // a run's stops ahead looked at for the ways back to its route (#1261)
const OFF_NEAR = 300;  // m: the shortest way on is the earliest stop within this of the least detour (#1261, measured there)
const RIDE = ['from', 'to', 'trip', 'day', 'route', 'dir', 'at', 'place', 'stop', 'depot', 'watch', 'served', 'via', 'intro', 'clock']; // an address's ride; its other switches go on with each ride
const IDLE_MS = 250;  // ms between the draws behind the menu or a pause (src/main.js's, #149)
const LEAD = 20;      // s before its departure a run begins at its stop, the doors open (the user, 2026-12-11; the line game's 40)
const RIDE_CLOCK = 10 * 3600; // the clock a ride named by its platforms begins at (#1450): mid-morning, off the peak; `&clock=HH:MM[:SS]` names another
// The day whose trams run round a ride named by its platforms (S.day's key; readDay): a weekend day of the newest
// timetable the page has, src/timetables.js quietDay (the maintainer, 2026-12-21: a weekday's 10:00 has two of the
// timetable's trams at Národní divadlo's platform with ours). `&day=` names another.
const QUIET_DAY = 'quiet';
// The menu's first place on a device that kept none: a quiet one whose tiles load quickly (the user, 2026-12-11).
// Dědina A: of the 284 stops the fewest bytes of tiles round it, 0.70 MB within FIRST and 2.3 MB within the fog's
// 950 m (the median stop 2.4 and 9.7; the frame's origin, by Staroměstská, 3.0 and 20.7; data of 2026-12-11)
const QUIET = 'U554Z1P';
const $ = (id) => document.getElementById(id);
// (a stop's name into a message, which the desk writes as markup)
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

// the ride's own line over the desk: the graph's edge under the tram, the track's end (its place: index.html #rideBox);
// shown with the F8 overlay only (#1261)
function panel() {
  const d = document.createElement('div');
  d.id = 'rideBox';
  document.body.appendChild(d);
  return d;
}

// The page round every ride, made once: the sound, the desk, the controls in both modes with the touch buttons and the
// gamepad, the cab's frame and the mirror, and the menu (src/cityMenu.js), whose Start begins a ride here. `draw()`: the
// tiles' objects' frame; `sky()`: the sky and the landmarks past the far plane (src/landmarks.js render), or null;
// `objects`: the tiles' objects (src/tileObjects.js) or null; `files`:
// data/city.graph.json and data/city.heights.json as read; `lines`: data/lines.json's (the menu's line games);
// `attribution`: the city's files' credits; `origin`: the city frame's (data/tiles.json layout), for a note's lat/lon
export async function driveCity({ load, scene, camera, renderer, world, tiles, graph, tracks, step, draw, sky = null, weather = null, objects = null, files = {}, lines = [], attribution = '',
  origin = null, index = null }) {
  // the world drawn over the sky and the landmarks without clearing its colour, as the line game's (src/main.js
  // drawWorld); the city's page never drew them before: its call named a method Landmarks does not have
  const underSky = (render) => {
    if (!sky) return render();
    const bg = scene.background;
    scene.background = null;
    renderer.autoClearColor = false;
    try { return render(); } finally { renderer.autoClearColor = true; scene.background = bg; }
  };
  const audio = new TramAudio();
  const lamps = { indicate: null, high: false, held: false, lit: false, turns: [], kerb: [] };
  const view = makeView();
  const box = panel();
  const hud = new Hud();
  hud.panel.foldKey = false; // (Tab is the ride's switch key)
  let cur = null; // the ride now (rideCity's), null before the first
  // (what the game's controls read of the page: the ride's game and tram; the autopilot they set)
  const page = {
    get game() { return cur?.game ?? null; }, get tram() { return cur?.tram ?? null; }, traffic: null, run: { gameView: null }, pilot: null,
    reporter: null, inspect: null,
  };
  // inspect mode (#1266): the ride's track (rideCity's `inspectTrack`) and tram; on a run the autopilot drives (off one
  // the ride has none: the tram goes on as the driver left it)
  page.inspect = new Inspect({
    camera, canvas: renderer.domElement, getGame: () => cur?.game ?? null, getTramModel: () => cur.model, track: () => cur.inspectTrack,
    onToggle: (on) => {
      const g = cur.game;
      if (on && !page.pilot && g.onRun) { page.pilot = new Autopilot(); g.autopilot = true; }
      if (on) { g.paused = false; cur.unskip(); }
      hud.show(!on);
    },
  });
  window.inspect = page.inspect; // (the console and tools/test_city_inspect.py, as on the line game's page)
  // (the ride paused while a note or a report is written: with no argument, returning whether it was)
  const pause = (on) => {
    const g = cur?.game;
    if (!g) return false;
    if (on !== undefined) { g.paused = on; return on; }
    const was = g.paused;
    g.paused = true;
    return was;
  };
  // ✉ Feedback (F9, #138, #350; on this page #1261): the ride's state as the ride gives it (`facts`), the camera and a
  // picture of the frame
  page.reporter = new Reporter({
    shot: () => canvasShot(renderer.domElement, () => { draw(); sky?.(); underSky(() => renderer.render(scene, camera)); }),
    pause,
    state: () => {
      const d = new THREE.Vector3(), c = camera.position, r = (v, k = 1) => Math.round(v * k) / k;
      camera.getWorldDirection(d);
      const deg = (v) => Math.round((v * 180) / Math.PI), cam = { x: r(c.x, 10), y: r(-c.z, 10), z: r(c.y, 10), yaw: deg(Math.atan2(d.x, -d.z)), pitch: deg(Math.asin(d.y)) };
      const f = cur ? cur.facts() : { line: 'city' };
      return { ...f, camera: cam, ...(origin && f.tram ? place(f.tram.x, f.tram.y, origin) : {}),
        review: `?line=city&review&at=${(c.x + d.x * 20).toFixed(1)},${(-c.z - d.z * 20).toFixed(1)},${cam.yaw},45,60`,
        url: location.href, viewport: `${innerWidth}x${innerHeight}@${devicePixelRatio}`, ua: navigator.userAgent };
    },
  });
  const ends = new RunEnd(); // (the end screen and the trip's card, #1261)
  // the ride's own keys (Tab; the autopilot's, off a run), heard before the game's controls: a key sent to the window,
  // as the touch buttons and the pad send theirs, is heard in the order the listeners were set
  addEventListener('keydown', (e) => cur?.key(e), true);
  // (a skipped wait: its button; the desk's and the touch buttons' controls end it, as any key does, #1261)
  const skipBtn = new SkipButton(() => cur?.skip());
  // (what the player drives with now, for a prompt's controls: the touch buttons shown, a gamepad connected)
  const device = () => ({ touch: !!touch?.on, pad: !!pad?.active });
  // The first rides' own modules (#1450): the ride by its platforms, "Take a ride"'s strip of the two things to try,
  // "First drive"'s lesson and its prompt. Read as the first such ride begins, not with the page: 8.8 kB of the
  // first load (gzip, five requests) that a player who drives a shift never needs.
  const firstRides = () => (S.firstMods ??= Promise.all([import('./platformRide.js'), import('./rideStrip.js'), import('./lesson.js'), import('./lessonPrompt.js')])
    .then(([p, s, l, lp]) => {
      S.strip = new s.RideStrip(device);
      S.lessonPrompt = new lp.LessonPrompt(() => cur?.skipLesson(), device);
      return { platformRide: p.platformRide, Lesson: l.Lesson, readLesson: l.readLesson };
    }, (e) => { S.firstMods = null; throw e; }));
  addEventListener('pointerdown', (e) => { if (e.target.closest?.('#dash, #touch')) cur?.unskip('taken'); }, true);
  const controls = new Controls(page, { view, lamps, audio, camera, canvas: renderer.domElement, debugOverlay: { toggle: () => cur?.overlay.toggle() } });
  const touch = new TouchControls({ deadman: () => !!cur?.game.opts.deadman, city: true });
  hud.touch = touch;
  onLangChange(() => touch.labels());
  const pad = new Gamepad({
    onPedals: (sample) => controls.physicalPedals(sample),
    onConnect: (id) => cur?.game.msg(t('msg.pad', { name: id.replace(/\s*\(.*$/, '') }), 'info', 4),
    onLook: (x) => { const m = lookMax(camera); view.lookTarget = -x * (x > 0 ? m.right : m.left); },
  });
  const cabFrame = new CabFrame($('cabFrame'));
  const mirror = new Mirror(renderer, scene, $('mirror'));
  // the sound starts with the player's first key or touch (a page may not sound before one)
  const wake = () => { audio.start(); audio.ctx?.resume?.(); removeEventListener('keydown', wake, true); removeEventListener('pointerdown', wake, true); };
  addEventListener('keydown', wake, true);
  addEventListener('pointerdown', wake, true);
  // The last ride, kept on this device: where it stands, for the menu's next opening over it, and what Continue begins
  // there (rideCity `record`). A ride the page opened under the menu (`backdrop`) keeps nothing.
  const keep = () => {
    if (!cur || cur.backdrop || cur.benchmark) return;
    try { localStorage.setItem(KEPT, JSON.stringify({ ...cur.record(), build: graph.build, saved: Date.now() })); } catch { /* storage unavailable */ }
  };
  // the kept ride Continue begins, or null (none, or only a place kept before #1261)
  const keptRec = () => { try { const k = JSON.parse(localStorage.getItem(KEPT) || 'null'); return k && typeof k.url === 'string' ? k : null; } catch { return null; } };
  addEventListener('pagehide', keep);
  // Leaving the page: the graphics memory goes back at once, and a page the browser kept for Back loads afresh rather
  // than resuming without it; out of GPU memory (or the GPU reset), the browser drops the WebGL context: a card says so
  // and offers a reload, not a frozen black screen (as the line game's, src/main.js, #350; on this page #1313)
  let leaving = false;
  addEventListener('pagehide', () => {
    leaving = true;
    try { renderer.dispose(); renderer.forceContextLoss(); } catch { /* (already lost) */ }
  });
  addEventListener('pageshow', (e) => { if (e.persisted) location.reload(); });
  renderer.domElement.addEventListener('webglcontextlost', (e) => {
    e.preventDefault();
    if (leaving) return; // (our own release above, not the browser's)
    if (cur) cur.game.paused = true;
    const card = $('resultsCard');
    card.innerHTML = `<h1>${t('gl.lost')}</h1><p>${t('gl.lostWhy')}</p><button class="primary" id="glReload">${t('gl.reload')}</button>`;
    $('results').classList.remove('hidden');
    $('glReload').onclick = () => location.reload();
    noteError('contextlost', 'WebGL context lost');
    failNote('contextlost', card);
  });
  fetchForecast(); // the outdoor temperature by the timetable clock (src/weather.js)
  // (the address's other switches, `trams`, `time`, `seed`, `controls`, `debug` …, go on with each ride from the menu)
  const address = new URLSearchParams(location.search);
  const switches = () => { const q = new URLSearchParams(address); for (const k of RIDE) q.delete(k); q.set('line', 'city'); return q; };
  // our tram as the Vehicles tab has it (src/vehicleMenu.js): its model's files and its sounds, each read once a page
  // (the built-in car or sounds where they do not load); the model's credit in About, as the line game's (src/main.js)
  const ours = async () => {
    const list = await menu.vehicles, v = list.find((x) => x.id === $('optModel').value) ?? list[0];
    if (!v) return null;
    if (!S.first && !vehicleAsked(v.id)) await load.show(t('load.vehicle'));
    try { await loadVehicle(v, (u) => load.get(u)); } catch (e) { console.warn(`vehicle ${v.id} not loaded: the built-in car`, e); return null; }
    try { await audio.usePack(soundsFor(v, $('optSounds').value)); } catch (e) { console.warn('sound pack not loaded: the built-in sounds play', e); await audio.usePack(null); }
    if (v.licence?.credit && !$('attrib').textContent.includes(v.licence.credit)) $('attrib').textContent += ` ${v.licence.credit}`;
    return v;
  };
  // How the page runs (#1225 step 1b): the frame-time log of the rides' driving frames, the facts every note carries, the
  // menu's FPS overlay (src/perfTest.js PerfOverlay)
  const perfLog = new PerfLog();
  window.perfLog = perfLog;
  document.addEventListener('visibilitychange', () => { perfLog.last = 0; }); // no driving interval across a hidden tab
  tiles.onFail = () => perfLog.tileFailed(); // (a ground tile that failed to decode, asked again later: #711)
  // (a hitch's record, #1225 step 2: the renderer's counts, the tram's place and tile, the tiles and objects made)
  perfLog.watch(renderer, () => { if (!cur) return null; const [x, y] = cur.ride.at(cur.ride.s); return { x, y, tile: tiles.keyAt(x, y) }; },
    (d) => { d[0] = tiles.busy.size; d[1] = tiles.ready.length; d[2] = objects?.busy.size ?? 0; });
  // (each tile's way, timed: step 4)
  tiles.onWay = (w) => perfLog.tileWay('ground', w);
  if (objects) objects.onWay = (w) => perfLog.tileWay('objects', w);
  tiles.onMade = (kind, key, ms) => P.event(kind, key, ms);
  if (objects) objects.onMade = (key, ms, n) => P.event('objects', key, ms, n);
  const perfStrip = new PerfStrip(); // (the last minute's frames on the F8 overlay)
  addFacts(() => ({ machine: machine(renderer), load: window.loadTimes || null, perf: perfLog.summary() }));
  const perfOverlay = new PerfOverlay(renderer, renderer.domElement, () => setting('scale'));
  // the player's report of how the ride runs (src/perfReport.js): the pause panel's and the menu's button, a run's end
  const perfReport = new PerfReport({ log: () => perfLog, renderer, line: () => 'city', pause, live: () => !!cur && !cur.backdrop && !cur.game.ended });
  const S = { load, scene, camera, renderer, world, tiles, graph, tracks, step, draw, sky, underSky, weather, objects, files, audio, lamps, view, box, hud, page, controls,
    touch, pad, cabFrame, mirror, ours, ends, first: true, days: new Map(), draws: 0, set: (R) => { cur = R; controls.reset(); },
    toMenu: () => toMenu(), keep: () => keep(), rides: 0, index, carFiles: null,
    skipBtn, strip: null, lessonPrompt: null, firstRides, device, deviceWas: '', again: () => begin(cur.url), canAgain: () => !!cur && !cur.backdrop, // (Drive again: the ride from its own start)
    back: (rec) => begin(rec.url, { resume: { ...rec, same: true } }), // (back to a stop: a kept state of this ride)
    // (the day's timetable by its date, '' the game's first day: read once a page)
    day: (k = '') => {
      if (!S.days.has(k)) S.days.set(k, readDay(load, graph, k || null).catch((e) => { S.days.delete(k); throw e; }));
      return S.days.get(k);
    },
    perfLog, perfOverlay, perfReport, perfStrip, perfTest: null, rescale: null,
    gpu: new GpuPasses(renderer.getContext()) }; // (the GPU's time per pass, src/perf.js, #1225 step 6)
  window.gpuPasses = S.gpu; // (rescale: a change of the drawing's size at the next frame's start)
  // the menu's performance test (src/perfTest.js CityPerfTest): the city's reference run
  S.perfTest = new CityPerfTest({ data: { line: 'city' }, params: null, renderer, canvas: renderer.domElement, perfLog, hud,
    get game() { return cur?.game ?? null; }, get tram() { return cur?.tram ?? null; }, get traffic() { return cur?.api.traffic?.traffic; },
    begin: (url, replay) => begin(url, { benchmark: true, replay }),
    release: () => { if (cur?.benchmark) release(); },
    day: async () => { if (!S.days.has('')) { window.menu.back(); await load.show(t('load.day')); } return S.day(''); },
    autopilot: () => { cur.api.pilot = new Autopilot(); },
    failed: (why) => { load.wait(null); menu.open(why); },
    // (opened from a line game's menu, `&reftest=` that line: its "Back to the menu" goes back to it, #1308)
    back: () => { const from = address.get('reftest'); if (from && from !== 'city') location.search = `?line=${encodeURIComponent(from)}`; else toMenu(); } });
  window.perfTest = S.perfTest; // (tools/test_city_perf.py)
  let menu = null;
  const release = () => {
    if (!cur) return;
    if (cur.benchmark) S.perfTest.cancel();
    cur.stop();
    cur = null;
    // No next frame to clear the last draw's objects on the results screen.
    renderer.renderLists.dispose();
  };
  // A ride begun: the one before stopped, the next made from its address part (`?line=city&from=…`, src/freeMenu.js
  // rideUrl; `&trip=…&day=…`, src/cityRun.js runUrl) and the page's switches, while the loading screen says so; the
  // address then keeps the switches alone (a reload opens the menu, #1261). One that fails opens the menu with why.
  // `resume`: the kept ride it continues (keptRec, with `same`: of this graph build); `backdrop`: under the menu as the
  // page opened.
  const begin = async (url, { resume = null, backdrop = false, benchmark = false, replay = false } = {}) => {
    const q = switches();
    for (const [k, v] of new URLSearchParams(url)) q.set(k, v);
    // (painted before the ride's making blocks the page, #1315; each stage after names itself: the day's timetable, the
    // model, the trams' planning, the ground, the objects)
    if (!S.first) { window.menu.back(); await load.show(t(replay ? 'pt.lowRun' : 'load.tram')); }
    ends.hide();
    ends.trip(null);
    if (cur) { keep(); release(); }
    try { await rideCity(S, q, resume, backdrop, benchmark); } catch (e) {
      release();
      if (S.first) throw e;
      console.error('the ride not started', e);
      load.wait(null);
      // (a host updating or serving another commit since: the player's message in place of the developer's, #1459)
      const msg = await playerMessage(e, 'ride').catch(() => null);
      menu.open(msg || t('menu.startFailed', { err: String(e?.message || e) }));
      return null;
    }
    S.first = false;
    history.replaceState(null, '', `${location.pathname}?${switches()}`);
    return cur;
  };
  // Continue (the menu's card): the ride behind the menu where it is the kept one, else the kept ride begun again where
  // it was left (of another graph build: a run at the stop it was to leave next, a free ride at the point nearest), its
  // clock and a run's points with it; paused until the player goes on
  const resume = async () => {
    const k = keptRec();
    if (!k) return;
    if (cur && cur.id === k.id) { window.menu.back(); cur.game.paused = true; return; }
    const same = k.build === graph.build;
    const R = await begin(same ? k.url : k.fallback || k.url, { resume: { ...k, same } });
    if (R) R.game.paused = true;
  };
  $('btnResume').addEventListener('click', () => { if (cur) cur.game.paused = false; });
  // Keep one playable ride for instant Continue. A completed run keeps only its free-ride save.
  const toMenu = () => {
    if (cur) cur.game.paused = true;
    ends.hide();
    ends.trip(null);
    keep();
    if (cur && (cur.benchmark || cur.game.ended || cur.game.derailed)) release();
    menu.open();
    history.replaceState(null, '', `${location.pathname}?${switches()}`);
  };
  $('btnToMenu').addEventListener('click', toMenu);
  menu = initCityMenu({ load, audio, graph, lines, attribution, renderer, start: (url) => begin(url), kept: keptRec, resume, perfTest: () => S.perfTest.start() });
  S.menu = menu; // (its automatic render scale, stepped by the rides' driving frames, #1313)
  // (for the page's tests and the console: the ride now, a ride begun as the menu begins one, the draws so far)
  let welcome = null; // (the first screen, while it is shown)
  window.cityPage = { get ride() { return cur; }, begin, resume, kept: keptRec, keep, menu, get draws() { return S.draws; },
    get welcome() { return { shown: !!welcome, kept: readWelcome() }; } };
  // the ride the address asks for, else the menu over the place the last ride left (its tiles likely still in the
  // browser's cache from then, the user, 2026-12-11; no timetable's trams: the menu opens sooner), else over the free
  // ride's kept start stop, else over a quiet one (QUIET)
  // (`&at=S` or `&at=HH:MM[:SS]` with a run's `&trip` and its `&seed`: the run as tools/headless.py drives it, to S m
  // along its route or to that clock, then handed over paused in inspect mode, as the line game's ?seed=&at=, #1308;
  // `&watch=P` too: the check's drive going on from there, drawn, at P times the game's pace, `&watch` alone 1, without
  // `&at` from the run's start: what the check saw, watched, #1193)
  const watch = address.has('trip') && address.has('watch') ? Math.max(0.1, +address.get('watch') || 1) : 0;
  const upto = address.has('trip') && /^(\d+(\.\d+)?|\d{1,2}:\d{2}(:\d{2})?)$/.test(address.get('at') || '') ? address.get('at') : watch ? '0' : null;
  const replay = upto ? await import('../tools/bench/city_run.js') : null;
  if (RIDE.some((k) => k !== 'dir' && address.has(k))) { await begin(location.search); replay?.replayTo(upto, { watch }); return; }
  let kept = null;
  try { kept = JSON.parse(localStorage.getItem(KEPT) || 'null'); } catch { /* storage unavailable */ }
  const from = keptRide().from, way = kept?.dir === -1 ? -1 : 1;
  // (on the same graph its very edge; on a graph built since, the edge nearest to its point)
  await begin(kept?.build === graph.build && Number.isInteger(kept.edge) ? `?place=${kept.edge},${kept.off}&dir=${way}&trams=0`
    : kept && Number.isFinite(kept.x) && Number.isFinite(kept.y) ? `?at=${kept.x},${kept.y}&dir=${way}&trams=0`
      : `?from=${encodeURIComponent(from || QUIET)}&trams=0`, { backdrop: true });
  cur.game.paused = true;
  menu.open();
  // the first screen (#1450, src/welcome.js): once, over the menu; a ride chosen there begins as from the menu
  if (wantsWelcome() && !address.has('reftest')) {
    welcome = showWelcome({ names: rideNames((u) => load.get(u)), choose: (kind) => { welcome = null; if (kind !== 'shift') void menu.first(kind); } });
  }
  if (address.has('reftest')) S.perfTest.start(); // (the reference run, opened from a line game's menu, #1308)
}

// The objects of the ground's drawn tiles all made (src/tileObjects.js), `progress(done, total)` as they come; at most
// `most` ms (a tile that keeps failing is asked again later, as in a frame)
async function objectsIn(objects, progress = null, most = 20000) {
  const t0 = performance.now();
  let total = 0;
  for (;;) {
    objects.tick();
    const left = objects.busy.size;
    total = Math.max(total, left);
    if (objects.settled || performance.now() - t0 > most) return;
    if (progress && total) progress(total - left, total);
    await new Promise((r) => setTimeout(r, 50));
  }
}

// A ride on the page (S: driveCity's), from its address part `q` (URLSearchParams, the header's): made, shown, its
// frames begun; S.set(it) makes it the page's ride, `stop()` ends it ({ ride, tram, game, overlay, api, stop })
async function rideCity(S, q, resume = null, backdrop = false, benchmark = false) {
  const { load, scene, camera, renderer, world, tiles, graph, tracks, step, draw, sky, underSky, weather, objects, files, audio, lamps, view, box, hud, page, controls,
    touch, pad, cabFrame, mirror } = S;
  const at0 = (q.get('at') || '').split(',').map(Number), at = at0.length >= 2 && at0.every(Number.isFinite) ? at0 : null, dir = +q.get('dir') || 0;
  // (the ride's own part of the address, to begin it again: Drive again, the kept ride; its id, the kept ride's)
  const rideUrl = new URLSearchParams([...q].filter(([k]) => RIDE.includes(k))).toString(), id = `${Date.now()}.${++S.rides}`;
  // a timetable's route asked for (`&route=`): its record and its stops' names
  const asked = q.get('route');
  let routes = null, line = null, names = null;
  const readRoutes = async () => {
    if (routes) return routes;
    const rr = await load.get('data/city.routes.json');
    if (!rr.ok) throw new Error(`data/city.routes.json: ${rr.status}`);
    const r = await rr.json();
    if (r.graph !== graph.build) throw new Error(`data/city.routes.json is of graph build ${r.graph}, data/city.graph.json is ${graph.build}`);
    return (routes = r.routes);
  };
  // a run of the day's timetable asked for (`&trip=`, `&day=`): the day read before the ride, its trams with it
  const q0 = q, tripId = q0.get('trip');
  let dayCtx = null, run = null, first = 0;
  const wantTrams = q0.get('trams') !== '0';
  if (tripId || wantTrams) {
    // (a day read once a page: the next ride on it starts sooner)
    const dayKey = q0.get('day') || (q0.get('served') ? QUIET_DAY : '');
    if (!S.first && !S.days.has(dayKey)) await load.show(t('load.day'));
    try { dayCtx = await S.day(dayKey); } catch (e) { console.warn('free ride: the day\'s timetable not read', e); }
  }
  if (tripId) {
    try {
      if (!dayCtx) throw new Error('no timetable read');
      // (the turns by its vehicle's plan, as the timetable's trams have theirs, where that has no reversal; else as a
      // one-ended car drives them: forward only, #1247)
      const at = runOf(dayCtx.day, tripId), v0 = at?.vehicle.trips[0], F = dayFleet(dayCtx, v0), fv = at && F.vehicles.find((v) => v.trips[0].id === v0);
      run = runRoute(dayCtx.day, new Map(dayCtx.routes.routes.map((r) => [r.shape, r])), forward(Ways, graph, dayCtx.speeds.dir), tripId, Infinity, fv ? F.plan(fv) : null,
        { depot: q0.get('depot') === '1' });
      if (run.error) throw new Error(run.error);
      line = run.rec;
      first = startStop(run.rec, +q0.get('stop') || 0); // (`&stop=`: the call of the trip it begins at, the menu's, #1202)
      // (a stop the city's files have not, of a route matched in the page: the timetable's name, #1017)
      names = new Map([...Object.entries(dayCtx.day.stopNames || {}), ...dayCtx.stops.stops.map((st) => [st.id, st.name])]);
      console.log(`free ride: trip ${tripId} of ${dayCtx.day.date}${run.run ? `, run ${run.run.group}/${run.run.number}` : ''}: ${run.trips.length} trips over the graph, ` +
        `${(run.rec.length / 1000).toFixed(1)} km; then free (${run.why})`);
      for (const x of run.trips) if (x.byStops) console.warn(`free ride: trip ${x.id}'s route is the shortest way its stops make, its own not known: ${x.byStops} (#1017)`);
    } catch (e) {
      if (!S.first) throw e; // (picked in the menu: the menu again, saying why)
      console.warn(`free ride: trip ${tripId} not driven, the ride is free`, e); run = null; line = null;
    }
  }
  if (asked && !line) {
    try {
      line = pickRoute(await readRoutes(), asked, dir === 1 ? 1 : 0);
      if (!line) console.warn(`free ride: no route ${asked} (direction ${dir === 1 ? 1 : 0}) the graph covers in data/city.routes.json; the ride is free`);
      const sr = line && await load.get('data/city.stops.json');
      if (sr?.ok) names = new Map((await sr.json()).stops.map((st) => [st.id, st.name]));
    } catch (e) { console.warn('free ride: the route not read, the ride is free', e); line = null; }
  }
  // a platform and an end stop from the menu (`&from`, `&to`): the city's platforms, read once
  const params0 = q, fromId = params0.get('from'), toName = params0.get('to');
  let placement = null, platforms = null, platform = null;
  const readPlacement = async () => {
    if (placement) return placement;
    const r = await load.get('data/city.placement.json');
    if (!r.ok) throw new Error(`data/city.placement.json: ${r.status}`);
    return (placement = await r.json());
  };
  if ((fromId || toName) && !line) {
    try {
      const sr = await load.get('data/city.stops.json');
      if (!sr.ok) throw new Error(`data/city.stops.json: ${sr.status}`);
      platforms = cityPlatforms(await readPlacement(), await sr.json(), null, graph);
      platform = fromId ? platforms.byId.get(fromId) || null : null;
      if (fromId && !platform) console.warn(`free ride: no platform ${fromId} in data/city.placement.json; the ride starts at the place asked for`);
    } catch (e) { console.warn('free ride: the city\'s platforms not read', e); }
  }
  // a ride named by its platforms (`&served`, #1450): the way from `from` to `to` as a run with no timetable
  const servedLine = params0.get('served'), intro = servedLine ? params0.get('intro') : null;
  let mods = null; // (the first rides' modules, S.firstRides)
  if (servedLine && fromId && toName && !line) {
    try {
      if (!platforms) throw new Error('the city\'s platforms not read');
      let sp = dayCtx?.speeds;
      if (!sp) {
        const r = await load.get('data/city.speeds.json');
        if (!r.ok) throw new Error(`data/city.speeds.json: ${r.status}`);
        sp = await r.json();
        if (sp.graph !== graph.build) throw new Error(`data/city.speeds.json is of graph build ${sp.graph}, data/city.graph.json is ${graph.build}`);
      }
      const ck = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(params0.get('clock') || '');
      const rideClock = ck ? +ck[1] * 3600 + +ck[2] * 60 + +(ck[3] || 0) : RIDE_CLOCK;
      mods = await S.firstRides();
      const made = mods.platformRide(S.ways ??= new PlayerWays(graph, sp.dir), platforms, { from: fromId, via: (params0.get('via') || '').split(',').filter(Boolean), to: toName, line: servedLine, dep: rideClock + LEAD });
      if (made.error) throw new Error(made.error);
      run = made;
      line = run.rec;
      names = new Map(platforms.list.map((p) => [p.id, p.name]));
      console.log(`free ride: line ${servedLine} from ${platform.name} to ${run.trips[0].to} by its platforms: ${line.stops.length} stops, ${(line.length / 1000).toFixed(1)} km, no timetable`);
    } catch (e) {
      if (!S.first) throw e; // (from the menu or the first screen: the menu again, saying why)
      console.warn('free ride: the ride by its platforms not made, the ride is free', e); run = null; line = null;
    }
  }
  const alternative = (rec, choice) => terminalWay(rec, S.ways ??= new PlayerWays(graph, dayCtx.speeds.dir),
    platforms ??= cityPlatforms(placement, dayCtx.stops, null, graph), dayCtx.routes.routes, choice);
  if (run && resume?.same && resume.changes?.length) {
    await readPlacement();
    for (const change of resume.changes) {
      const alt = alternative(line, change);
      if (!alt) throw new Error('The saved terminal route is unavailable');
      line = run.rec = alt.rec;
    }
    run.trips = line.trips;
  }
  // (`&place=edge,off`: the front on an edge, metres along it, as the page kept where the last ride stood, #1202)
  const [pe, po] = (q.get('place') || '').split(',').map(Number), placed = Number.isInteger(pe) && pe >= 0 && pe < graph.edgeCount && Number.isFinite(po);
  // (a run continued on the graph it was kept on: where it was left along its route, #1261)
  const start = line ? { edge: line.edges[0][0], off: line.edges[0][2], d: 0, stop: first, at: run && resume?.same && resume.kind === 'run' ? resume.rel : null }
    : platform ? { edge: platform.edge, off: platform.off, d: 0 } : placed ? { edge: pe, off: Math.max(0, Math.min(graph.length[pe], po)), d: 0 }
      : nearestEdge(graph, at ? at[0] : 0, at ? at[1] : 0);
  if (!start) throw new Error('the city\'s graph has no edge to stand a tram on');
  // The way the trams run on the start's edge: the way the timetable's routes take it (data/city.routes.json, by their
  // trips), as the stops and signals stand for that way; an edge no route takes, from its first node on. `dir` in the
  // address (1 or -1) says otherwise.
  // (the build's facts of the edges, tools/edge_drive.py, where the data has them: the way, the radii, the switches' sides)
  let drive = null;
  try {
    const dr = await load.get('data/city.drive.json');
    if (dr.ok) { drive = await dr.json(); if (drive.graph !== graph.build) { console.warn('free ride: data/city.drive.json is of another graph build, not read'); drive = null; } }
  } catch (e) { console.warn('free ride: the edges\' driving facts not read', e); }
  let way = line ? line.edges[0][1] : platform ? platform.dir : dir === 1 || dir === -1 ? dir : drive ? drive.dir[start.edge] || 1 : 0;
  if (!way) {
    try {
      for (const r of await readRoutes()) for (const e of r.edges) if (e[0] === start.edge) way += e[1] * (r.trips || 1);
    } catch (e) { console.warn('free ride: the routes not read, the start runs from its edge\'s first node on', e); }
    way = way < 0 ? -1 : 1;
  }
  // our tram's cars (#1285 point 5): on a run its vehicle's, on a route its line's, by the timetable trams' rule (src/cityRuns.js
  // carsOf); a free ride's one. Before, always one
  const lineOf = run?.vehicle ? dayCtx.day.trips.find((x) => x[0] === run.vehicle.trips[0])?.[1] ?? line.route : line?.route;
  // (a run's set is its own, by its line and the night, #1285 point 5; a free ride's the menu's Set where it names one,
  // else its route's as a run's, else one car, #1312)
  const set = $('optCars').value;
  const carCount = !run && set !== 'auto' ? +set : line ? carsOf(dayCtx?.truth?.singleCars ?? null, lineOf, !!run?.run?.night) : 1;
  const tram = new Tram(carCount, $('optWiring').value);
  // (a run from its depot, #1247: its front a tram's length into the way out of the yard, its whole body on it)
  if (line?.pullOut && start.at === null) start.at = tram.length + 1;
  const ride = new FreeRide(graph, tracks, step, { ...start, dir: way }, tram.length, drive, line, names);
  tram.place = ride.place;
  // (the depots' and sidings' track, off the edges the timetable's routes run on: there Tab throws one switch at a
  // time; elsewhere a junction's corner is set as one, src/freeRide.js GROUP, depotEdges)
  try {
    const on = new Set();
    for (const r of await readRoutes()) if (r.status === 'covered') for (const e of r.edges) on.add(e[0]);
    ride.yard = depotEdges(graph, on);
  } catch (e) { console.warn('free ride: the timetable\'s routes not read, every switch is thrown by itself', e); }
  // the controls and the helpers as the menu has them (kept on this device: src/menu.js), or as the address says
  const params = q;
  // (the lesson is taught on the simple controls, whatever the menu has; the menu's own choice is back as the ride ends)
  const controlsWas = $('optControls').value, lessonRide = params.get('served') && params.get('intro') === 'drive';
  const mode = !lessonRide && (params.get('controls') || $('optControls').value) === 'advanced' ? 'advanced' : 'arcade';
  tram.eq.mode = mode;
  $('optControls').value = mode; // (src/input.js controlMode reads the menu's)
  const assist = params.has('assist') ? params.get('assist') !== '0' : $('optAssist').checked;
  // (the switches by radio, the menu's automatic switches: src/rideGame.js _radio; the contacts in the wire then set none)
  const radio = params.has('radio') ? params.get('radio') !== '0' : $('optAutoSwitch').checked;
  // (its fleet numbers dealt first by the ride's dealer, the menu's preferred set where it has one, and held the ride
  // through; the timetable's trams are dealt the rest as they come near, src/cityTrams.js _model, #1285 point 6)
  const vehicle = (await S.ours())?.id ?? null, dealer = fleetDealer(vehicle, runSeed());
  const model = makeT3({ line: line ? line.route : '', cars: tram.cars, vehicle, dealt: ourSet(dealer, vehicle, tram.cars) });
  world.add(model);
  // what stands along the route (src/rideLists.js), where the build's placement and the facts are there
  let lists = null;
  try {
    // (the placement as the menu read it, #1146; the limits' file per edge and direction, #1056)
    const [tr, lm] = await Promise.all(['truth.json', 'city.limits.json'].map((f) => load.get(`data/${f}`)));
    if (tr.ok && lm.ok) lists = new RideLists(ride, await readPlacement(), speedFacts(await tr.json()), await lm.json());
  } catch (e) { console.warn('free ride: the stops, signals and limits not read', e); }
  // the junctions' controllers (#1195): the build's records, where the data has them and the placement
  let junctions = null;
  if (lists) try {
    const jr = await load.get('data/city.junctions.json');
    if (!jr.ok) throw new Error(`data/city.junctions.json: ${jr.status}`);
    junctions = new CityJunctions(await jr.json(), placement, graph, runSeed());
    console.log(`free ride: ${junctions.recs.length} junctions with a tram head (${junctions.byHead.size} heads)`);
  } catch (e) { console.warn('free ride: the junctions not read, no signal shows an aspect', e); }
  const posts = new THREE.Group();
  world.add(posts);
  // The tram heads (#1195): with the junctions read, every head of theirs within HEADS_NEAR m of the tram, on whatever
  // track, each at its stop line on the right of its own way; without them, the route's own, unlit
  const heads = new Map(); // a head's key -> its model
  const headGroup = new THREE.Group();
  world.add(headGroup);
  // the facing switches' lamps (#1252): each within src/cityLamps.js NEAR m of the tram, lit for the leg its switch
  // lies in, on whatever track
  const switchLamps = placement?.switches ? new CityLamps(placement.switches, graph, { z: (e, m) => ride._z(e, m) }) : null;
  if (switchLamps) world.add(switchLamps.group);
  // (the ride's switch chip and Tab name an answered switch's ways as its lamp shows them: src/freeRide.js nextSwitch)
  if (!lists && placement?.switches) ride.lampShows = new Map(placement.switches.filter((r) => r.lampShows).map((r) => [r.trunk, r.lampShows]));
  // the track signs (#1314, src/cityTrackSigns.js): the boards, the switches' contact or radio signs, the speed switches'
  // elements near the tram; the route's distant signals
  const trackSigns = new CityTrackSigns(graph, { z: (e, m) => ride._z(e, m), limits: lists?.limits, switches: placement?.switches, radio,
    supports: placement?.supports, speeds: load.get('data/city.speeds.json').then((r) => (r.ok ? r.json() : null)) });
  world.add(trackSigns.group);
  const HEADS_NEAR = 500, HEADS_AWAY = 600;
  const lookHeads = (x, y) => {
    for (const h of junctions.heads) {
      const d = Math.hypot(h.x - x, h.y - y), m = heads.get(h.key);
      if (m && d > HEADS_AWAY) { headGroup.remove(m); disposeModel(m); heads.delete(h.key); }
      if (m || d > HEADS_NEAR) continue;
      const a = graph.pointAlong(h.edge, 0, Math.max(0, h.off - 1)), b = graph.pointAlong(h.edge, 0, h.off + 1);
      const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, hx = (b[0] - a[0]) / l * h.dir, hy = (b[1] - a[1]) / l * h.dir;
      const o = makeTramSignal(), lat = -2.4;
      o.position.set(h.pole?.[0] ?? h.x - hy * lat, ride._z(h.edge, h.off), -(h.pole?.[1] ?? h.y + hx * lat));
      o.rotation.y = Math.atan2(-hx, hy);
      o.userData.head = h;
      headGroup.add(o);
      heads.set(h.key, o);
    }
  };
  // a stop's post where the front stops, a signal's head at its stop line, on the track's right
  const stand = (obj, s, lateral, lift) => {
    const o = ride.offset(s, lateral);
    obj.position.set(o.x, o.z + lift, -o.y);
    obj.rotation.y = Math.atan2(-o.hx, o.hy);
    posts.add(obj);
  };
  // (a platform's sign: its letter and the lines of the regular network stopping there, not the depot runs alone where
  // others stop, as the line game's signs: data/city.stops.json, tools/city_platforms.py, tools/platform_match.py tram_lines)
  let platformOf = new Map();
  try {
    const cs = dayCtx?.stops ?? await (await load.get('data/city.stops.json')).json();
    platformOf = new Map(cs.stops.map((x) => [x.id, x]));
  } catch (e) { console.warn('free ride: the platforms\' lines not read, the signs show none', e); }
  const setPosts = () => {
    disposeModel(posts);
    posts.clear();
    // (every stop's sign and rule's shelter, of whatever track, are the tiles': src/tileObjects.js _platforms,
    // tools/tile_platforms.py, #1058; the route's stops whose platform has lines, for the page's test)
    const own = lists.stops.filter((st) => !st.pass);
    posts.userData.signs = { stops: own.length, lined: own.filter((st) => platformOf.get(st.id)?.lines?.length).length };
    // (a signal the build dropped stands no head, as in the line game: src/game.js `live`)
    const heads = new Set(); // (one head a signal: a run's later passes read it again, #1285)
    if (!junctions) for (const g of lists.signals) if (!g.drop && !heads.has(g.key)) { heads.add(g.key); stand(makeTramSignal(), g.s, -2.4, 0); }
  };
  if (lists) setPosts();

  // the timetable's trams: the feed's day (its first), the ways over the graph, the clock
  const hm = /^(\d{1,2}):(\d{2})$/.exec(q.get('time') || '');
  // (a ride continued: its clock, but for a run begun again at a stop on another graph build: that stop's time)
  let time = resume && (resume.same || resume.kind === 'free') ? resume.clock
    : hm ? +hm[1] * 3600 + +hm[2] * 60 : run ? (line.pullOut ? line.pullOut.t0 : line.stops[first][3] ?? run.trips[0].dep) - LEAD : 8 * 3600;
  let trams = null;
  // (m to where our tram would stand next, or Infinity: the head at stop, or on a run its next stop, #1285 point 8. The
  // others' right of way reads it)
  const sigRoom = () => {
    const G = gameRef.game, g = G?.signals.find((x) => x.s > ride.s);
    return Math.min(g && g.state === 'stop' ? g.s - ride.s : Infinity, G?.stopRoom?.() ?? Infinity);
  };
  const gameRef = { game: null };
  // (the trams' planning, src/edgeLimits.js loopsOn among it: 2.5 s of a blocked page on the Arc A770 PC, #1315)
  if (wantTrams && dayCtx && !S.first) await load.show(t('load.plan'));
  if (wantTrams && dayCtx) try { const one = new Tram(1).length, pair = new Tram(2).length; trams = timetableTrams(dayCtx, graph, ride, world, (cars) => (cars > 1 ? pair : one), run?.run,
    { junctions, dealer, vehicle, player: () => ({ route: ride.route, s: ride.s, length: tram.length, v: tram.v, sigRoom: sigRoom() }),
      wire: (e, off) => (objects?.wireAt(e, off) ?? CONTACT_WIRE) - RAIL_TOP }); } catch (e) { console.warn('free ride: the timetable\'s trams not read', e); }

  // the way to the end stop (`&to`, #1146): the guide, or why there is none
  let guide = null;
  if (toName && !line) {
    try {
      const goals = platforms?.byName.get(toName);
      if (!goals) throw new Error(`no stop named ${toName} in data/city.placement.json`);
      const sp = await load.get('data/city.speeds.json');
      if (!sp.ok) throw new Error(`data/city.speeds.json: ${sp.status}`);
      const speeds = await sp.json();
      if (speeds.graph !== graph.build) throw new Error(`data/city.speeds.json is of graph build ${speeds.graph}, data/city.graph.json is ${graph.build}`);
      guide = new RideGuide(ride, new PlayerWays(graph, speeds.dir), goals, toName);
    } catch (e) { console.warn('free ride: no way to the end stop', e); }
  }

  // ---------------------------------------------------------------- the game's cab round the ride (#1123)
  // (the page's sound, lamps, desk and controls: driveCity's; the lamps off for the new tram, no autopilot yet)
  Object.assign(lamps, { indicate: null, night: true, high: false, held: false, lit: false, turns: [], kerb: [] });
  page.pilot = null;
  // (the game's clock is the timetable's the trams run by; on a run, its stops and the stop rules, #1184)
  const sky0 = q.get('weather') || $('optWeather').value, look = WEATHER_LOOK[sky0] ? sky0 : 'dry';
  // A seeded check and its replay use the same fixed autumn day as the line game's checks (tools/bench/u3.js):
  // the heater draws current at contacts, so today's forecast could change a drive.
  const bench = window.headless || Number.isFinite(window.runSeed) || (q.has('seed') && q.has('at'));
  const toutAt = outdoorTemperature(q.get('temp') || (bench ? 'autumn' : $('optTemp').value));
  // (a run's passengers, #1203: the T3's saloon they use, src/main.js SALOON; loaded once)
  const saloon = run ? (S.saloon ??= await (await load.get('assets/passengers/t3-saloon.json')).json()) : null;
  const game = new RideGame({ ride, lists, tram, audio, lamps, tracks, guide, run, clock: time, junctions, saloon, seed: runSeed(),
    opts: { assist, autoIrc: radio, deadman: $('optDeadman').checked, weather: look, toutAt, scoring: !(run && intro) } });
  if (run && resume?.kind === 'run' && resume.game) game.restore(resume.game, resume.same); // (a run continued: its points, its stops)
  else if (run && game.onRun) { // (a run begun: the shift's start, as src/main.js says it; from the depot's yard, #1247, #1309)
    const st = game.stops[game.nextStop], out = ride.line?.rec.pullOut;
    if (st && st.sched != null) {
      const time = fmtTime(st.sched).slice(0, 5);
      game.msg(out && !st.arrived ? t('msg.shiftStartDepot', { depot: out.depot, stop: st.name, time }) : t('msg.shiftStart', { stop: st.name, time }), 'info', 7);
    }
  }
  // (the menu's "Autopilot from the start", as the line game's: on a run, the only ride the autopilot drives, #1312)
  // (not the lesson's ride: "First drive" is the player's from the start, whatever the box says, #1450)
  if (run && $('optAuto').checked && intro !== 'drive') { page.pilot = new Autopilot(); game.autopilot = true; }
  // "Take a ride" (#1450): on the autopilot from the start in the outside view (the V key's own, behind the tram: the
  // maintainer, 2026-12-21), the strip naming what to try, the desk away (`body.watching`); the
  // player's from the takeover (`taken`), the desk back, with points from there.
  // "First drive": the lesson (src/lesson.js), stepped with the game and read through its one reader; a ride
  // continued has it where the device kept none ended. `prompted`: what its prompt or the strip says, which the desk's
  // chips and messages then leave out (src/hud.js, src/input.js)
  let taken = false;
  const touring = run && intro === 'ride' && game.onRun, chase0 = view.chase;
  if (touring) {
    page.pilot = new Autopilot(); game.autopilot = true;
    view.chase = true; document.body.classList.add('chase');
    if (!backdrop) { S.strip.show({ line: run.trips[0].line, to: run.trips[0].to }); document.body.classList.add('watching'); game.prompted = new Set(['autopilot']); }
  }
  let lesson = run && intro === 'drive' && !backdrop && game.onRun && (!resume || !readWelcome()?.lesson) ? new mods.Lesson() : null;
  const showLesson = () => {
    const p = lesson?.prompt ?? null;
    game.prompted = p ? new Set(p.hides) : null;
    S.lessonPrompt?.show(p);
    if (!lesson || lesson.state === 'on') return;
    // (ended: kept on the device, said once; the run ended or left under it: nothing kept)
    if (lesson.state === 'finished') { keepLesson('finished'); game.msg(t('lesson.done', { to: esc(run.trips[0].to) }), 'good', 10); }
    if (lesson.state === 'skipped') { keepLesson('skipped'); game.msg(t('lesson.skipped'), 'info', 6); }
    lesson = null;
  };
  const skipLesson = () => { if (lesson) { lesson.skip(); showLesson(); } };
  // (the lesson begins with the boarding done, the maintainer, 2026-12-21: those who waited at the first stop are
  // aboard and nobody else comes, so "Close the doors" shuts them on no one)
  if (lesson && !resume) {
    const st = game.stops[game.nextStop];
    if (st?.arrived && game.pax) {
      tram.passengers = game.pax.load(st.waiting || 0);
      Object.assign(st, { waiting: 0, boarders: 0, come: 0, comeRate: 0, nextCome: Infinity });
    }
  }
  if (lesson) { lesson.step(mods.readLesson(game)); showLesson(); }
  const chaseWas = view.chase;
  const takenOver = () => {
    if (!touring || taken) return;
    if (view.chase !== chaseWas) S.strip.done('view');
    if (page.pilot) return;
    taken = true;
    S.strip.show(null);
    // (the stops kept before the takeover are the player's too: "back to stop" does not hand the ride back to the
    // autopilot; and the points count from here wherever the tram is: set back on the track or back at a stop)
    for (const b of snaps) { b.url = own(b.url); if (b.fallback) b.fallback = own(b.fallback); }
    game.scoring = true;
    document.body.classList.remove('watching');
    game.prompted = null;
    // (the run ended or the tram off its route under the autopilot: nothing to take over)
    if (!game.onRun || game.derailed) return;
    $('score').style.display = '';
    game.msg(t('intro.taken'), 'good', 8);
  };
  game.trams = trams;
  // the cars and the walkers round our tram (#1193, src/cityTraffic.js): the city's lanes, read once a page, at the
  // menu's level (`&traffic=` over it; `off` or `&cars=0`: none)
  let traffic = null;
  // ("automatic": Medium, or Low where this device holds a verdict; a ride at Medium is judged as it drives, the
  // frame below. A seeded or headless ride is Medium and never judged: src/trafficAuto.js)
  const levelAsked = q.get('traffic') || $('optTraffic').value, auto = levelAsked === AUTO ? autoLevel({ bench }) : null;
  let level = auto ? auto.level : levelAsked;
  const judge = auto && !bench && level === 'medium' ? new TrafficAuto() : null;
  if (level !== 'off' && q.get('cars') !== '0') {
    try {
      const files = await (S.carFiles ??= readCarFiles(load));
      if (files) {
        traffic = cityTraffic({ scene: world, graph, ride, game, tiles, index: S.index, files, junctions, rand: rng(runSeed() ^ 0x1193), level, dealer, trams });
        traffic.traffic.trafficScan = GFX.trafficScan;
        page.traffic = traffic.traffic; // (F8's overlay: the line game's traffic markers)
        if (game.pax) game.stopAccess = new StopAccess(traffic.traffic, game); // (a run's comers and alighters on the footways, #1203)
      }
    } catch (e) { tiles.cancelLater(ride); console.warn('free ride: no traffic', e); traffic = null; }
  }
  // (their models, once a page: `&boxcars`, `&boxpeople` keep the traffic's boxes. The page's one People draws the
  // traffic's walkers and a run's stop crowds and passengers, #1203: made for whichever the ride has; ?boxpeople: none,
  // the walkers' boxes and no crowd drawn)
  const [cars, people] = await Promise.all([traffic && !q.has('boxcars') ? (S.cars ??= carModels(load, world)) : null,
    (traffic || run) && !q.has('boxpeople') ? (S.people ??= peopleModels(load, world)) : null]);
  // (a run's stop crowds and passengers drawn, #1203 step 2: src/runCrowd.js)
  const crowd = run && people ? new RunCrowd(world, game) : null;
  // the menu's weather drawn (the address's `weather` over it): the sky, the light, the fog and the far plane, the rain or
  // the snow, the materials' wet, snow and autumn, the trees and the fallen leaves (src/weather.js Sky)
  weather?.apply(look, world);
  gameRef.game = game;
  // the junctions near the tram made (looked for twice a second), then stepped with the simulation
  let lookedAt = -Infinity;
  const stepJunctions = (h) => {
    if (Math.abs(time - lookedAt) >= 0.5) {
      lookedAt = time;
      const q = ride.at(ride.s);
      switchLamps?.look(q[0], q[1]);
      trackSigns.look(q[0], q[1]);
      if (junctions) { junctions.look(q[0], q[1]); lookHeads(q[0], q[1]); }
    }
    if (junctions && h > 0) junctions.step(h);
  };
  stepJunctions(0);
  // Tab: the switch ahead to its next leg, at once (the game's switch iron, X, needs the tram standing by the switch;
  // the radio sets a guided way's by itself; else a contact in the wire works as the pantograph passes under it, below)
  // (set before the game's controls, and heard before them: off a run the ride has no autopilot, so its key is not
  // theirs to act on; a key sent to the window, as the touch buttons send theirs, is heard in the order the listeners
  // were set)
  // A facing switch's overhead contact (the build's, src/rideLists.js; #1057): the pantograph passing under it with
  // current throws a two-way switch to its diverging leg, coasting to its straight one (src/game.js, D 1/2 § 25)
  const contactAhead = () => (lists && lists.made === ride.made ? lists.switches.find((w) => w.contact != null && w.contact > ride.s - PANTO_FROM_FRONT - 0.01) : null);
  const work = (w, current) => {
    const n = ride.nextSwitch(80);
    if (!n || Math.abs(n.s - w.s) > 1 || n.legs.length !== 2 || !!w.routeDiverging === current) return;
    if (game.radioLocked(n.sw)) return; // (a speed switch registered at its receiver is locked by radio: src/rideGame.js)
    ride.throwNext(1 - n.set, 400, true); // (the contact sets its own switch alone)
  };
  const worked = []; // (the contacts passed: { s, current }, for the page's test; api.contacts false: Tab alone)
  // (the page hears them for the ride now, driveCity; none of them while the menu is over the page)
  const onTab = (e) => {
    if (!$('menu').classList.contains('hidden') || page.inspect.active) return; // (inspecting: its keys, src/input.js)
    // (a wait skipped: its key, T; any other but a modifier, F8 and F9 gives the tram back at ×1, and does its own)
    const act = actionOf(e.key);
    if (act === 'skipWait') { e.stopImmediatePropagation(); if (!e.repeat && !game.paused) skip(); return; }
    if (fast && !['Shift', 'Control', 'Alt', 'Meta'].includes(e.key) && act !== 'debug' && act !== 'report') unskip('taken');
    if (actionOf(e.key) === 'autopilot' && !game.onRun) { e.stopImmediatePropagation(); return; } // (on a run its controls turn it on, #1184)
    if (e.code !== 'Tab' && e.key !== 'Tab') return;
    if (e.target.closest?.('input, textarea, select')) return;
    e.preventDefault();
    if (!e.repeat && !game.paused) { game.throwSwitch(); remade(); }
  };
  // the dev overlay (F8, `?debug`): the line game's markers from the city's files (src/cityOverlay.js, #1166)
  const overlay = createCityOverlay(scene, { ride, graph, tiles, objects, load, graphFile: files.graph, heights: files.heights,
    get lists() { return lists; }, get placement() { return placement; } });
  const poseOurMirror = (cam) => poseMirror(cam, model);
  const mirrorShown = () => !view.chase && view.mirrorOn;
  // the frogs the axles sound over: the route's facing and trailing switches and its crossings (src/rideLists.js)
  const track = () => { if (lists) audio.setTrack({ switches: lists.switches, trailing: lists.trackwork.trailing, crossings: lists.trackwork.crossings }, FROG); };
  track();
  // The autopilot's indicators (src/indicators.js, as the line game's, src/main.js; #1309): the junction turns along the
  // route (each facing switch with the build's turn, else the route's own bend past it) and the stops where passengers
  // cross a car lane (`vienna`), the run's own where it is on one
  const blinks = () => {
    const hd = { heading: (s, span) => { const h = ride.heading(s, span); return { hx: h[0], hy: h[1] }; } };
    lamps.turns = lists ? junctionTurns(hd, lists.switches) : [];
    // A placement has the kerb offset or null. A run's platformOf turns that into true or false.
    const street = (st) => st.vienna === true || Number.isFinite(st.vienna);
    const kerb = new Set((lists?.stops || []).filter(street).map((st) => st.id));
    lamps.kerb = game.stops.filter((st) => street(st) || kerb.has(st.id)).map((st) => st.target);
  };
  blinks();
  // the route made again: its lists, the posts along it, the game's view of them and the frogs
  const remade = () => {
    if (lists?.refresh()) setPosts();
    if (game.sync()) { track(); blinks(); }
  };

  // the contact wire's height over the rail above our collector, as the held tiles' tracks carry it (lower under a
  // structure, where the tiles hang the wire too: src/tileOverhead.js, #71); the normal height where no held tile has it
  const wireOver = (s) => {
    const [edge, off] = ride._on(s - PANTO_FROM_FRONT);
    return objects?.wireAt(edge, off) ?? CONTACT_WIRE;
  };
  // our tram's model at `s` (where it is drawn: the frame's drawnS, below)
  const pose = (s = ride.s) => {
    placeConsist(model, s, (q) => ride.at(q));
    const lights = tramLights(tram, lamps);
    if (page.pilot) lamps.indicate = indicating(lamps.turns, lamps.kerb, s, tram.v, lights.braking); // (src/main.js placeTram)
    poseT3(model, { doors: game.otherDoorsOpenness, front: game.frontDoorOpenness, ...lights,
      collector: wireOver(s) - RAIL_TOP, indicate: lamps.indicate, clock: game.clock });
    // the indicators' relay ticks in the cab as they go on and off (src/main.js placeTram)
    const sig = signalsAt(lamps.indicate, game.clock), lit = sig.left || sig.right;
    if (lamps.indicate && lit !== lamps.lit) audio.emit(lit ? 'indicator.tick' : 'indicator.tock');
    lamps.lit = lit;
    switchLamps?.update(game.clock, game.speedNumbers());
    trackSigns.update(game, ride, lists, overlay.on);
  };
  // (#1261) a trip done: its card, until the tram moves off; the run's end or a derailment: the end screen, the ride
  // paused behind it and the autopilot let go. The run's end is shown once (Ride on free goes on without it); a derailed
  // tram's screen again whenever the ride comes back to it, until the tram is back on the rails
  let endSeen = null, stubSaid = false, logged = game.log.length, served = game.serves;
  // A wait skipped (src/skipWait.js, #1261 step 6): `fast` { n (the stop's index in the route's stops), pilot (the
  // autopilot drove before), sim and real (s stepped and s of frames, the pace shown) }; the frame steps FAST times its
  // time while it lasts, the autopilot driving
  let fast = null;
  const skip = () => {
    if (fast) return unskip('taken');
    const st = waitFor(game, ride);
    if (!st) return;
    fast = { n: st.n, pilot: !!page.pilot, sim: 0, real: 0, pace: FAST };
    if (!page.pilot) { page.pilot = new Autopilot(); game.autopilot = true; }
  };
  // `why`: 'taken' (a control), 'done' (SKIP_TO s before the departure), or null (the run's stop passed, ended, paused)
  const unskip = (why = null) => {
    if (!fast) return;
    const had = fast.pilot;
    owed = Math.min(owed, STEP);
    fast = null;
    if (!had && page.pilot) { page.pilot = null; game.autopilot = false; controls.takeOver(); }
    // (ended on a terminus's resting track: the plan moves it on now, the player pulls up to the stop, #1247)
    const st = game.stops[game.nextStop];
    if (why === 'done' && st && st.target - ride.s > 3) game.msg(t('skip.pullUp', { stop: st.name }), 'info', 6);
    else if (why) game.msg(t(`skip.${why}`), 'info', 5);
  };
  // (a run's state as each stop is served, the last few: "back a stop" after a wrong switch, #1261)
  const snaps = [];
  // (a ride's address as the player's own: "Take a ride" taken over, #1450)
  const own = (u) => new URLSearchParams([...new URLSearchParams(u)].filter(([k]) => k !== 'intro')).toString();
  let triangleGoal = null;
  // The ways back to a run's route after a wrong switch (#1261 step 4; rideGame `off`): from where the tram is, forward
  // only (src/ridePlan.js PlayerWays), to each of the run's next OFF_LOOK stops: the next stop's way, and the shortest way
  // on (the earliest stop within OFF_NEAR m of the least detour over the route's own way there; the stops between
  // missed); back to the stop served before the switch, its kept state and the penalty; the run from its start; its end.
  const offerWays = (e) => {
    const L = ride.line, p = ride.route.pieces[ride.place.i], here = { edge: ride.place.edge, dir: p.dir, off: ride.place.off };
    const ways = S.ways ??= new PlayerWays(graph, dayCtx.speeds.dir);
    const later = L.stops.filter((st) => L.rec.stops[st.n][1] > e.rel + 1 && !game.runStops.get(st.n)?.done).slice(0, OFF_LOOK);
    const opts = [];
    let why = null;
    for (const [k, st] of later.entries()) {
      const x = L.rec.stops[st.n][1], g = ride.recPlace(x);
      if (!g) continue;
      const goal = { ...g, id: st.id, name: st.name }, w = ways.to(here, [goal]);
      if (w.why) { why ??= w.why; continue; }
      opts.push({ st, k, goal, length: w.length, extra: w.length - (x - e.rel) });
    }
    const next = opts.find((o) => o.k === 0) ?? null, least = Math.min(...opts.map((o) => o.extra));
    const best = opts.find((o) => o.extra <= least + OFF_NEAR) ?? null;
    const take = (o) => { guide = new RideGuide(ride, ways, [o.goal], o.st.name); game.guide = guide; game.sync(); S.ends.trip(null); };
    const km = (m) => (m / 1000).toFixed(1);
    const buttons = [], long = [];
    const fork = L.at.findIndex((x) => Math.abs(x - e.rel) < 0.01);
    const entry = ride.route.pieces[ride.place.i - 1]?.facing;
    const st = later[0], choice = { fork, leg: p.entry, n: st?.n };
    const alt = st && placement && dayCtx && alternative(L.rec, choice);
    if (alt && (!next || alt.distance < next.length)) {
      const stop = [alt.platform.name, alt.platform.code, alt.departure?.code].filter(Boolean).join(' · ');
      buttons.push({ label: t('off.platform', { stop, m: Math.round(alt.distance), pts: OTHER_PLATFORM }), on: () => {
        if (!ride.takePlatform(alt.rec, fork)) { game.msg(t('off.past'), 'warn'); return; }
        line = run.rec = alt.rec;
        run.trips = line.trips;
        game.off = null;
        S.ends.trip(null);
        remade();
      } });
    }
    const route = (o, label) => {
      const far = o.length > 10000;
      (far ? long : buttons).push({ label: far ? t('off.long', { way: label }) : label, on: () => take(o) });
    };
    if (next) route(next, t('off.next', { stop: next.st.name, km: km(next.length) }));
    if (best && best !== next) route(best, t('off.shortest', { stop: best.st.name, km: km(best.length), n: best.k }));
    const goal = st && ride.recPlace(L.rec.stops[st.n][1]);
    const triangle = !next && goal && ways.triangle(here, goal, tram.length);
    const shunt = (plan) => {
      ride.shunt = { fork, triangle: plan, entry: [entry, p.entry] };
      if (plan) triangleGoal = { goal, name: st.name };
      S.ends.trip(null);
    };
    if (triangle) buttons.push({ label: t('off.triangle'), on: () => shunt(triangle) });
    if (entry && fork > 0 && !next) buttons.push({ label: t('off.reverse'), on: () => shunt(null) });
    const b = backSnap();
    if (b) buttons.push({ label: t('off.back', { stop: b.label.at ?? b.label.stop }), on: () => S.back(withPenalty(b)) });
    buttons.push(...long);
    buttons.push({ label: t('off.restart'), on: () => S.again() }, { label: t('off.end'), on: () => { S.ends.trip(null); game.endHere(); } });
    const note = opts.length || alt || triangle ? null : fork > 0 ? t('off.noForward') : t('off.none', { why: t(`guide.why.${why ?? 'apart'}`) });
    S.ends.offer({ title: t('off.title', { stop: e.stop ?? '' }), sub: t('off.sub'), note, buttons });
  };
  // the state kept as the last stop before the switch was served, and with the penalty for leaving the route
  const backSnap = () => {
    const at = game.off ? game.off.rel : ride.line ? ride.s - ride.line.s0 : Infinity;
    for (let i = snaps.length - 1; i >= 0; i--) if (snaps[i].rel <= at + 1) return snaps[i];
    return null;
  };
  const withPenalty = (b) => ({ ...b, game: { ...b.game, score: b.game.score - OFF_ROUTE,
    penalties: { ...b.game.penalties, offRoute: (b.game.penalties.offRoute || 0) + OFF_ROUTE } }, label: { ...b.label, score: b.label.score - OFF_ROUTE } });
  const ending = () => {
    const E = S.ends;
    if (game.tripEnd) {
      const e = game.tripEnd, tr = line?.trips?.[e.trip];
      game.tripEnd = null;
      // (a run whose chain the day's timetable leaves to rule 2's guess: its next trip may not be the tram's, #1299)
      const guessed = run?.run && dayCtx && provisional(dayCtx.day).provisional && (run.run.stitched?.length ?? run.run.stitches ?? 0) > 0;
      E.trip({ title: t('res.tripDone', { k: e.trip + 1, n: line.trips.length }),
        sub: (tr ? `${tr.line} → ${tr.head || tr.to}` : '') + (guessed && e.trip + 1 < line.trips.length ? ` · ${t('res.nextGuessed')}` : ''),
        score: e.score, total: game.score, log: e.log, penalties: e.penalties,
        buttons: [{ label: t('res.nextTrip'), on: () => E.trip(null) }, { label: t('pause.menu'), on: S.toMenu }] });
    } else if (E.tripShown && tram.v > 0.5) E.trip(null);
    if (game.offEvent) { const e = game.offEvent; game.offEvent = null; offerWays(e); }
    if (triangleGoal && !ride.shunt) {
      if (game.off) {
        guide = game.guide = new RideGuide(ride, S.ways, [triangleGoal.goal], triangleGoal.name);
        game.sync();
      }
      triangleGoal = null;
    }
    // (on the route again: the ways and the run's guide gone, the route's own requests set its switches)
    if (!game.off && (E.offShown || (run && guide))) { if (E.offShown) E.trip(null); guide = null; game.guide = null; game.sync(); }
    if (game.serves !== served) { served = game.serves; if (game.onRun) { snaps.push(record()); if (snaps.length > 6) snaps.shift(); } }
    if (E.shown || !$('menu').classList.contains('hidden') || page.reporter?.isOpen) return;
    const kind = game.derailed ? 'derailed' : game.ended && game.ended !== endSeen ? game.ended.why : null;
    if (!kind) return;
    if (!game.derailed) endSeen = game.ended;
    if (page.pilot) { page.pilot = null; game.autopilot = false; controls.takeOver(); }
    game.paused = true;
    const go = () => { E.hide(); game.paused = false; };
    const buttons = [game.derailed ? { label: t('res.rerail'), on: () => { game.rerail(); go(); } } : { label: t('res.rideOn'), on: go }];
    if (S.canAgain()) buttons.push({ label: t('res.again'), on: () => S.again() });
    buttons.push({ label: t('pause.menu'), on: S.toMenu });
    const L = ride.line, tr = run && L ? tripAt(L.rec, ride.s - L.s0) : null, at = game.ended?.stop ?? game.stops[game.nextStop]?.name ?? '';
    const title = kind === 'derailed' ? t('res.derailedRide') : kind === 'left' ? t('res.leftRoute', { stop: at }) : t('res.runEnd');
    const sub = [kind !== 'left' ? at : null, clockOf(game.clock).slice(0, 5), kind === 'end' && run?.endAt ? t('run.stubEnd', { at: run.endAt }) : null];
    // (the offer of a performance report of the ride, as a shift's end offers it, src/perfTest.js offerPerf, #1225)
    const extra = document.createElement('div');
    extra.className = 'sub';
    offerPerf(extra, S.perfLog, 'city', S.perfReport);
    E.show({ kind, line: tr?.line ?? line?.route ?? null, title, sub: sub.filter(Boolean).join(' · '), score: run && game.scoring ? game.score : null,
      log: game.log, penalties: game.penalties, buttons, extra });
  };
  // The ride as the page keeps it (driveCity `keep`, #1261): where it stands, the clock, and what begins it again there.
  // A run (on its route still, not ended): its address part, its place along its route (`rel`) and its state, and for a
  // graph of another build the trip and stop it was to leave next (`fallback`); a free ride, or a run ended: the place
  // with the end stop the guide had. `label`: what the menu's Continue says of it.
  const record = () => {
    const R = ride, [x, y] = R.at(R.s), p = R.route.pieces[R.place.i], L = R.line;
    const base = { id, edge: R.place.edge, off: +(R.place.off ?? 0).toFixed(2), dir: p?.dir === -1 ? -1 : 1, x: +x.toFixed(1), y: +y.toFixed(1), clock: game.clock };
    const number = run?.run ? `${run.run.group}/${run.run.number}` : null;
    // (off the route past a wrong switch: the run back at the stop served before it, the penalty kept, #1261; a switch
    // thrown against it still ahead: on its route, where it is)
    if (run && !game.ended && game.off) { const b = backSnap(); if (b) return { ...withPenalty(b), id }; }
    if (L && run && !game.ended && (game.onRun || R.left?.why === 'thrown')) {
      const tr = tripAt(L.rec, R.s - L.s0), nx = L.stops.find((x) => !game.runStops.get(x.n)?.done) ?? L.stops[L.stops.length - 1];
      const x0 = L.rec.stops[nx.n], next = L.rec.trips[x0[4]] ?? tr, at = [...L.stops].reverse().find((x) => game.runStops.get(x.n)?.served);
      // ("Take a ride" taken over is kept as the player's: Continue does not hand it back to the autopilot, #1450)
      const url = taken ? own(rideUrl) : rideUrl;
      return { ...base, kind: 'run', url, rel: +(R.s - L.s0).toFixed(2), game: game.saved(), changes: L.rec.changes,
        fallback: servedLine ? url : runUrl(next.id, dayCtx.day.date, x0[5] ?? 0),
        label: { run: number, line: tr.line, head: tr.head || tr.to, k: L.rec.trips.indexOf(tr) + 1, n: L.rec.trips.length, stop: nx.name,
          dep: nx.dep ?? null, score: Math.round(game.score), at: at?.name ?? null, first: !game.scoring } };
    }
    const to = guide && !guide.arrived ? guide.name : null, toq = to ? `&to=${encodeURIComponent(to)}` : '';
    return { ...base, kind: 'free', url: `place=${base.edge},${base.off}&dir=${base.dir}${toq}`, fallback: `at=${base.x},${base.y}&dir=${base.dir}${toq}`,
      label: { to, run: run && game.ended ? number : null, score: run && game.ended ? Math.round(game.score) : null } };
  };
  // the ride's state for a note (src/report.js, #1261): the route or the run and its trip now, the tram on the graph
  const facts = () => {
    const [x, y, z] = ride.at(ride.s), p = ride.route.pieces[ride.place.i], L = ride.line, r = (v, k = 1) => Math.round(v * k) / k;
    const tr = run && L ? tripAt(L.rec, ride.s - L.s0) : null;
    return {
      line: 'city', route: L ? L.rec.shape : null, following: ride.following, left: ride.left?.why ?? null,
      run: run ? { trip: tripId, date: dayCtx?.day.date ?? null, number: run.run ? `${run.run.group}/${run.run.number}` : null, why: run.why,
        now: tr ? { id: tr.id, line: tr.line, k: L.rec.trips.indexOf(tr) + 1, of: L.rec.trips.length } : null } : null,
      from: platform?.id ?? null, to: toName || null, nextStop: game.stops[game.nextStop]?.name ?? null, clock: clockOf(game.clock),
      score: run ? r(game.score) : null, derailed: game.derailed, ended: game.ended?.why ?? null, mode: page.pilot ? 'autopilot' : 'driving',
      tram: { s: r(ride.s, 10), kmh: r(tram.v * 3.6, 10), notch: tram.notch, a: r(tram.a, 100), edge: ride.place.edge, off: r(ride.place.off ?? 0, 10),
        dir: p?.dir ?? null, x: r(x, 10), y: r(y, 10), z: r(z, 100) },
    };
  };
  // one step of the simulation: the held pedal key, the tram on its place (held at the track's end), the doors
  const stepOnce = (h) => {
    controls.hold(h);
    controls.input.deadman = controls.shiftHeld || pad.active; // (the dead-man pedal: Shift held, or a gamepad, src/main.js)
    // (a contact the pantograph passes under in this step works its switch, by the current the tram draws there)
    lists?.refresh();
    const w = contactAhead(), p0 = ride.s - PANTO_FROM_FRONT;
    // (the autopilot drives a run: src/autopilot.js on the ride's game, as src/run.js steps it on a line's; off the
    // run's route it lets go)
    if (page.pilot && !game.onRun) { page.pilot = null; game.autopilot = false; controls.takeOver(); }
    P.begin('junctions'); stepJunctions(h); P.end();
    P.begin('game');
    if (page.pilot && !game.paused && !game.finished) page.pilot.step(game, h);
    // (our requests of the switches reach to the tram ahead, or to where we wait for one on another track)
    if (trams) { ride.tramAhead = trams.roomAhead(ride.route, ride.s, tram.v) ?? Infinity; ride.lead = Math.min(ride.tramAhead, trams.yieldAhead(ride.s) ?? Infinity); }
    game.update(h, page.pilot ? page.pilot.input : controls.input);
    P.end();
    // (the current as the line game counts it: the drive, the switch button or the heating, src/rideGame.js contactCurrent)
    if (api.contacts && !radio && w && p0 < w.contact && ride.s - PANTO_FROM_FRONT >= w.contact) { const c = game.contactCurrent(); worked.push({ s: w.s, current: c }); work(w, c); }
    remade();
    // (the guide follows the tram along the way: a new way where it left it, the end stop reached)
    const ev = guide?.update();
    if (ev === 'arrived') game.msg(t('guide.arrived', { to: esc(guide.name) }), 'good', 8);
    else if (ev === 'new') game.msg(t('guide.new', { to: esc(guide.name), km: (guide.left / 1000).toFixed(1) }), 'warn', 5);
    else if (ev === 'lost') game.msg(t('guide.lost', { to: esc(guide.name) }), 'bad', 6);
    if (ev && game.sync()) track();
    time += h;
    if (trams) { const q = ride.at(ride.s); P.begin('trams'); trams.step(time, q[0], q[1]); P.end(); }
    if (traffic) {
      const test = S.perfTest.test;
      P.begin('traffic'); traffic.step(h, test?.game === game ? test.trafficClock : null); P.end();
    }
    if (run?.endAt && !stubSaid && ride.following && ride.line.s1 - ride.s < 800) { stubSaid = true; game.msg(t('run.stubEnd', { at: esc(run.endAt) }), 'warn', 12); }
    if (game.log.length !== logged) { logged = game.log.length; S.keep(); } // (the ride kept as the tram leaves each stop)
    takenOver();
    if (lesson?.step(mods.readLesson(game))) showLesson();
    ending();
  };
  // the game's panels round the ride: the desk, the top bar (no line number; passengers and points on a run, #1203), the
  // minimap, the mirror
  $('line').style.display = 'none';
  $('pax').style.display = run ? '' : 'none';
  $('score').style.display = run && game.scoring ? '' : 'none'; // (a run's points shown; a first ride's none, #1450)
  // The top bar as the line game's (src/main.js showLine): on a timetable's route its line, beside it the direction and
  // the run, and the tram's boards with them; on a run the trip's (in a terminus's turn the next one's); free, none, but
  // guided to an end stop its name and the way's length there (the ride's line over the desk is F8's since #1261)
  let tripKey = null;
  const guideSub = () => (guide.arrived ? t('guide.why.same') : !guide.way ? t(`guide.why.${guide.why}`)
    : `${(guide.left / 1000).toFixed(guide.left < 10000 ? 2 : 1)} km`);
  const showRoute = () => {
    const L = ride.following ? ride.line : null;
    let line = null, dir = null;
    if (L && run) {
      const tr = tripAt(L.rec, ride.s - L.s0), nx = L.rec.trips[L.rec.trips.indexOf(tr) + 1];
      const now = ride.s - L.s0 > tr.s1 + 1 && nx ? nx : tr;
      line = now.line; dir = now.head || now.to;
    } else if (L) { line = L.rec.route; dir = L.stops[L.stops.length - 1].name; }
    const number = run?.run ? `${run.run.group}/${run.run.number}` : null;
    const key = `${line}|${dir}`;
    if (!L && guide) showTrip(guide.name, null, guideSub());
    else showTrip(dir, line ? number : null);
    if (key === tripKey) return;
    tripKey = key;
    $('line').style.display = line ? '' : 'none';
    if (line) $('line').textContent = line;
    const digit = run?.vehicle?.digit ?? run?.run?.digit;
    if (line) setConsistLine(model, line, dir, run?.run && digit != null ? `${digit}${String(run.run.number).padStart(2, '0')}` : undefined);
  };
  // (warn at startup only if the selected trip itself reaches the track's end, as in the picker, #1382)
  if (run?.endAt && run.trips.length === 1) game.msg(t('run.stubEnd', { at: esc(run.endAt) }), 'warn', 12);
  hud.show(true);
  $('mirror').classList.remove('hidden');
  document.body.classList.add('shift');
  touch.sync();

  const [x0, y0] = ride.at(ride.s);
  // (the frame-time log from here: what the ride drives, for the summary a note carries, #1225; the tiles of its start
  // counted with their ways, step 4)
  S.perfLog.reset({ line: 'city', weather: look, model: model.userData.vehicle ?? null, run: tripId ?? null, route: line ? line.shape : null, from: platform?.id ?? null,
    trams: !!trams, traffic: traffic ? level : 'off', controls: mode });
  // (a ride after the first: the ground round its start streamed in while the loading screen counts it, as Start's in
  // the line game, src/main.js)
  await tiles.settle([[x0, y0]], FIRST, S.first ? null : (done, total) => load.wait(t('load.ground'), done / total), scene.fog.far);
  // and the objects of those tiles, the buildings, trees and the wire with them: the screen closed on the bare ground
  // before, and they came in over the first seconds of the ride (#1315)
  if (objects) await objectsIn(objects, S.first ? null : (done, total) => load.wait(t('load.objects'), done / total));
  tiles.trim = true;
  pose();
  // (the camera at the tram before the first frame: from the frame's origin it trailed in over a second, and the
  // tiles' window loaded what lies round the origin first)
  view.orbit.drag = 0.5;
  poseCamera(camera, view, { model, s: ride.s, tram, route: ride, profile: ride, dt: 0, t: 0 });
  const opened = { tiles: tiles.drawn.size, at: [x0, y0], edge: start.edge, off: start.off, dir: way, drive: !!drive, route: line ? line.shape : null, asked,
    run: run ? { trip: tripId, served: servedLine ?? null, intro, date: dayCtx?.day.date ?? null, dep: run.trips[0].dep, stop: { id: line.stops[first][0], call: line.stops[first][5], dep: line.stops[first][3] }, endAt: run.endAt, group: run.run?.group ?? null, number: run.run?.number ?? null, trips: run.trips.map((x) => x.id), byStops: run.trips.filter((x) => x.byStops).map((x) => [x.id, x.byStops]), length: run.rec.length, why: run.why } : null,
    from: platform ? { id: platform.id, name: platform.name, code: platform.code } : null, to: toName, way: guide ? (guide.way ? { length: guide.way.length, switches: guide.way.switches } : { why: guide.why }) : null };
  console.log(line ? `free ride: on route ${line.shape} (line ${line.route}, direction ${line.direction}), at its first stop; opened on ${opened.tiles} tiles`
    : platform ? `free ride: at platform ${platform.id} (${platform.name} ${platform.code}), edge ${start.edge}${guide ? `; to ${toName}: ${guide.way ? `${(guide.way.length / 1000).toFixed(1)} km, ${guide.way.switches} facing switches` : `no way (${guide.why})`}` : ''}; opened on ${opened.tiles} tiles`
    : `free ride: on edge ${start.edge}, ${start.d.toFixed(1)} m from the place asked for; opened on ${opened.tiles} tiles`);
  if (S.first) load.finish(); else load.wait(null);
  if (params.has('debug')) overlay.toggle();

  // the driver out with the switch iron (src/rideGame.js _ironOut: out along the tram's side from its front door, at the
  // points, back), as src/gameView.js _driver draws the line game's (#1313)
  let driver = null;
  function poseDriver() {
    const a = game.action;
    if (!a?.driver) { if (driver) { world.remove(driver); disposeModel(driver); driver = null; } return; }
    if (!driver) {
      driver = makePerson(4);
      driver.name = 'driver'; // (tools/test_free_ride.py)
      driver.children[1].material.color.set(0xff7a1a); // (the torso: a high-visibility vest)
      world.add(driver);
    }
    const el = a.total - a.t, back = a.total - a.walk;
    let along, lat = -1.7, crouch = 1;
    if (el < a.walk) along = a.door + (a.at - a.door) * (el / a.walk);
    else if (el < back) { along = a.at; lat = -0.6; crouch = 0.7 + 0.08 * Math.sin(el * 5); }
    else along = a.at - (a.at - a.door) * Math.min(1, (el - back) / a.walk);
    const o = ride.offset(along, lat);
    driver.position.set(o.x, o.z + 0.05, -o.y);
    driver.scale.y = crouch;
  }
  let then = performance.now(), owed = 0, clock = 0, hudTimer = 0, live = true, lastDraw = -Infinity, inMenu = null, keptAt = 0;
  // Where our tram is drawn (#1267; src/main.js drawnS, #722): between its place before the frame's last step (`sWas`, on
  // the route as it was made then) and after it, by the time owed since that step. A frame takes 0, 1 or 2 steps at a
  // rate other than 60 Hz; drawn where the steps leave it, the tram moved unevenly from frame to frame, and against the
  // outside view's eased camera it jittered by up to a step's way (0.23 m at 50 km/h). None across a jump over 5 m, a
  // remade route, inspect's steps or a skipped wait (their steps are their own). `between()`: how far, 0 to 1.
  let sWas = null, madeWas = -1;
  const between = () => (sWas === null || madeWas !== ride.made || fast || page.inspect.active || Math.abs(ride.s - sWas) > 5 ? 1 : Math.min(1, owed / STEP));
  const drawnS = () => { const u = between(); return u < 1 ? sWas + (ride.s - sWas) * u : ride.s; };
  // the ride's line: on a timetable's route the line, where it goes and its next stop (off it, why); the clock and the
  // timetable's trams; the graph's edge, the track's end
  const text = () => {
    let head = '';
    if (ride.line && run) {
      const L = ride.line, tr = tripAt(L.rec, ride.s - L.s0), k = L.rec.trips.indexOf(tr), nx = L.rec.trips[k + 1];
      const turn = ride.s - L.s0 > tr.s1 + 1 && nx;
      head = !ride.following ? `off ${L.rec.shape}: ${ride.left.why === 'end' ? `its end passed (${run.why})` : LEFT[ride.left.why]}, the ride is free\n`
        : turn ? `${L.rec.shape}, trip ${k + 2} of ${L.rec.trips.length}: to line ${nx.line}'s first stop ${nx.from}, leaving ${clockOf(nx.dep)}\n`
          : `${L.rec.shape}, trip ${k + 1} of ${L.rec.trips.length}: line ${tr.line} → ${tr.head || tr.to}, ${clockOf(tr.dep)}–${clockOf(tr.arr)}\n`;
    } else if (ride.line) {
      const L = ride.line, to = L.stops[L.stops.length - 1].name;
      head = ride.following ? `line ${L.rec.route} → ${to}  (${L.rec.shape})\n`
        : `off line ${L.rec.route}'s route: ${LEFT[ride.left.why]}, the ride is free\n`;
    } else if (asked) head = `no route ${asked} in the timetable's routes: the ride is free\n`;
    if (run?.endAt && ride.following && ride.line.s1 - ride.s < 800) head += `${t('run.stubEnd', { at: run.endAt })}\n`;
    const st = ride.line && ride.following ? ride.lineStops(lists, ride.s)[0] : null;
    if (st) head += `next stop ${st.name}: ${Math.max(0, st.target - ride.s).toFixed(0)} m\n`;
    if (guide) head += guideText();
    // (a facing switch's contact in the wire ahead: what the pantograph under it does, #1057)
    const n = ride.nextSwitch(), c = contactAhead();
    const under = c && n && Math.abs(c.s - n.s) < 1 ? `switch in ${n.dist.toFixed(0)} m, its contact in ${Math.max(0, c.contact - (ride.s - PANTO_FROM_FRONT)).toFixed(0)} m (under it drawing current: diverging, coasting: straight)\n` : '';
    // (the clock is the top bar's, the game's: the timetable's the trams run by)
    const clockText = trams ? `${trams.count} trams on the way, ${trams.near.size} near\n` : '';
    // (F8: the next signal's controller, its stage and calls)
    const sg = overlay.on && junctions ? game.signals.find((x) => x.s > ride.s) : null;
    const sigText = sg ? `signal in ${(sg.s - ride.s).toFixed(0)} m: ${junctions.describe(sg.jn)}\n` : '';
    return `${head}${clockText}${sigText}${under}${t('ride.edge', { e: ride.place.edge })}${ride.end - ride.s < 400 ? ` · ${t('ride.end', { d: (ride.end - ride.s).toFixed(0) })}` : ''}`;
  };
  // the guide's lines: the end stop and how far, the next switch on the way and whether it lies so
  const guideText = () => {
    if (guide.arrived) return `${t('guide.at', { to: guide.name })}\n`;
    if (!guide.way) return `${t('guide.none', { to: guide.name, why: t(`guide.why.${guide.why}`) })}\n`;
    let s = `${t('guide.to', { to: guide.name, km: (guide.left / 1000).toFixed(2) })}\n`;
    const sw = game.nextSwitch();
    if (sw && sw.need >= 0 && sw.s - ride.s < 400) {
      const side = t(`dirShort.${sw.sideNeed}`), ok = sw.need === sw.set;
      const how = ok ? t('guide.lies') : radio ? t('guide.radio') : contactAhead() && game.nextContact() ? t(game.nextContact().required === 'diverging' ? 'guide.byPower' : 'guide.byCoast') : t('guide.throw');
      s += `${t('guide.switch', { d: Math.round(sw.s - ride.s), side })}: ${how}\n`;
    }
    return s;
  };
  const frame = (now) => {
    if (!live) return; // (the ride stopped: the next one's frames go on)
    requestAnimationFrame(frame);
    // (a dev tool steps the ride itself, tools/bench/city_run.js: drawn once a second, none with headlessDraw false, as
    // src/main.js; the frame steps nothing then, #1308)
    if (window.headless && api.paused && (window.headlessDraw === false || now - lastDraw < 1000)) return;
    // (the page's own time in this frame, of it the steps and the draws, and its named parts: src/perf.js, #1225)
    const began = performance.now();
    let simMs = 0, drawMs = 0, simmed = 0, logged = null;
    P.drop();
    if (S.rescale) { const turn = S.rescale; S.rescale = null; turn(); } // (the performance test's size, before the draw)
    if (S.perfOverlay.on) S.perfOverlay.update(now);
    S.perfReport.sync(); // (its buttons once the log holds enough)
    S.perfStrip.update(now, overlay.on, S.perfLog);
    // The first frame's timestamp can predate the ride's performance.now(). Inspect steps this span directly.
    const previous = then, dt = Math.max(0, Math.min(0.1, (now - then) / 1000));
    then = now;
    // (the menu over the ride: the desk, the cab's frame, the mirror and the touch buttons hidden, the world behind)
    const menuOn = !$('menu').classList.contains('hidden');
    if (menuOn !== inMenu) {
      inMenu = menuOn;
      hud.show(!menuOn && !page.inspect.active);
      $('mirror').classList.toggle('hidden', menuOn);
      document.body.classList.toggle('shift', !menuOn);
    }
    // (the ride's line over the desk, a developer's: with the F8 overlay only, the user, 2026-12-13, #1261; what a player
    // needs of it is on the top bar, the desk's chips and the messages)
    box.classList.toggle('hidden', menuOn || !overlay.on);
    S.lessonPrompt?.cover(menuOn || S.ends.shown || page.inspect.active);
    // (inspecting: its steps, faster or slower or none, src/inspect.js; the menu over the page ends it)
    if (menuOn && page.inspect.active) page.inspect.toggle(false);
    const insp = page.inspect.active;
    if (fast && (api.paused || game.paused || menuOn || insp)) unskip();
    audio.setActive(!game.paused && !menuOn && !fast && !(insp && page.inspect.paused)); // (no sound while a wait is skipped)
    if (!api.paused && !game.paused && !menuOn && insp) {
      for (const h of page.inspect.steps(dt)) { stepOnce(h); clock += h; }
      if (clock - keptAt >= SAVE_EVERY) { keptAt = clock; S.keep(); }
    } else if (!api.paused && !game.paused && !menuOn) {
      // (a wait skipped: FAST frames' worth of steps, within BUDGET ms; what is left over is let go, the pace then lower)
      const t0 = performance.now(), c0 = clock;
      owed += dt * (fast ? FAST : 1);
      P.begin('ride'); // (the steps' own work round the game's, the trams' and the junctions')
      // During a skip use the 50 ms ticks of test_run_end. The scene
      // draws once per batch. A control ends the batch before ordinary driving resumes.
      const h = fast ? 3 * STEP : STEP;
      while (owed >= h) {
        sWas = ride.s; madeWas = ride.made;
        stepOnce(h); owed -= h; clock += h;
        if (!fast) continue;
        if (!goesOn(game, fast.n)) unskip(game.onRun && !game.ended && !game.derailed ? 'done' : null);
        else if (performance.now() - t0 > BUDGET) { owed = 0; break; }
      }
      P.end();
      simMs = performance.now() - t0; simmed = clock - c0;
      if (fast) { fast.sim += clock - c0; fast.real += dt; if (fast.real > 1) { fast.pace = fast.sim / fast.real; fast.sim = fast.real = 0; } }
      if (clock - keptAt >= SAVE_EVERY) { keptAt = clock; S.keep(); } // (the ride kept every SAVE_EVERY s of it, #1261)
    }
    // (the skip's button: offered where a wait may be skipped, its pace and the time left while it runs)
    const ws = fast ? game.stops[game.nextStop] : menuOn || backdrop || insp ? null : waitFor(game, ride);
    S.skipBtn.show(fast ? t('skip.on', { pace: Math.round(fast.pace), left: mmss(ws.sched - game.clock) })
      : ws ? t('skip.offer', { left: mmss(ws.sched - game.clock) }) : null, !!fast);
    controls.leverClicks();
    remade();
    const ds = drawnS();
    P.begin('pose'); pose(ds); P.end();
    model.visible = view.chase || insp; // (the cab view draws its frame, not the car round the eye)
    P.begin('trams pose'); trams?.pose(between()); P.end();
    if (traffic) { P.begin('traffic pose'); traffic.draw(camera); P.end(); }
    // (the heads' aspects, where a controller runs)
    // (a head of our route shows the way our route takes past it)
    if (junctions) for (const m of heads.values()) { const sh = junctions.face(m.userData.head, game); m.userData.set(sh.aspect, sh); }
    poseDriver();
    P.begin('camera');
    if (insp) page.inspect.update(dt);
    else poseCamera(camera, view, { model, s: ds, tram, route: ride, profile: ride, dt, t: clock });
    // Cars beside the doors and people on the steps need the same two views for detail and culling.
    const rear = mirrorShown() && !insp ? (poseOurMirror(mirror.camera), mirror.camera) : null;
    P.end();
    if (traffic) { P.begin('cars'); cars?.sync(camera, traffic.view, traffic.gameView, rear); P.end(); }
    // (the timetable's trams' small parts by their size on screen, the set's nearer end: src/t3simple.js detailSimple, #705)
    if (trams) {
      P.begin('trams pose');
      const k = renderer.domElement.height / (2 * Math.tan(camera.fov * Math.PI / 360)), c = camera.position;
      const trial = GFX.tramDetail && trams.vehicle === 't3h';
      // In the cab the cameras are a few metres apart. Protect both with the larger pixel scale.
      const rearK = trial && mirrorShown() && !insp ? mirror.target.height / (2 * Math.tan(mirror.camera.fov * Math.PI / 360)) : 0;
      for (const n of trams.near.values()) {
        const cars = n.model.userData.cars, a = cars[0].position, b = cars[cars.length - 1].position;
        const distance = Math.min(Math.hypot(a.x - c.x, a.z - c.z), Math.hypot(b.x - c.x, b.z - c.z));
        if (trial && n.model.userData.rigged) timetableDetail(n, Math.max(k, rearK) / Math.max(1, distance - CAR_PITCH / 2));
        else setConsistDetail(n.model, k / Math.max(1, distance));
      }
      P.end();
    }
    if (view.chase || insp) hud.panel.setLook(0);
    else {
      P.begin('cab');
      cabFrame.draw(camera, model.userData.cars[0], leadFront(model), game.frontDoorOpenness, mirrorShown() ? $('mirror') : null);
      hud.panel.setLook(view.look, lookMax(camera));
      P.end();
    }
    P.begin('weather'); weather?.update(dt, now / 1000); P.end();
    // (the traffic's walkers, the stop crowds and our set's passengers in one sync: src/people.js, src/runCrowd.js; those
    // on the cars hidden with it in the cab view. Without a run the traffic's stand-in game gives the models the clock)
    if (people) {
      P.begin('people');
      const pax = crowd ? crowd.sync(model, !!pickVehicle(model.userData.vehicle)?.passengers) : undefined;
      people.sync(camera, traffic?.view ?? null, crowd ?? traffic?.gameView ?? null, rear, pax);
      P.end();
    }
    P.begin('sound'); audio.update(tram, game.currentLimit, dt); P.end();
    hudTimer -= dt;
    if (hudTimer <= 0 && !menuOn) {
      hudTimer = 1 / 30; P.begin('desk'); hud.update(game, game.opts); showRoute(); box.textContent = text();
      // (the touch buttons turned on or off, a gamepad connected: the prompts name the controls of now)
      const d = S.device(), dev = `${d.touch}${d.pad}`;
      if (dev !== S.deviceWas) { S.deviceWas = dev; S.strip?.draw(); S.lessonPrompt?.draw(); }
      P.end();
    }
    $('pausePanel').classList.toggle('show', game.paused && !menuOn && !S.ends.shown);
    P.begin('tiles'); tiles.tick(now, camera, null, 0, scene.fog.far); P.end();
    overlay.update();
    // (behind the menu or a pause the page draws IDLE_MS apart, as the line game's: the GPU rests, #149)
    if ((menuOn || game.paused) && now - lastDraw < IDLE_MS) return;
    lastDraw = now;
    S.draws++;
    draw(); // (the tiles' objects: src/cityMain.js, its part named there)
    // (the scene's matrices updated here, as the render would at its start, to name their time apart: #1225)
    // (driving frames only, as the line game's: not behind the menu or a pause, inspecting or skipping a wait; the
    // performance test's stretches after its minute in their own logs or none. Their GPU times so, #1225 step 6)
    const test = S.perfTest, from = performance.now(), driving = !menuOn && !game.paused && !insp && !fast && !api.paused;
    S.gpu.frame(driving ? test.log(S.perfLog) : null, !test.test);
    P.begin('matrices'); scene.updateMatrixWorld(); P.end();
    scene.matrixWorldAutoUpdate = false;
    if (sky) { S.gpu.pass('landmarks'); P.begin('landmarks'); sky(); P.end(); }
    S.gpu.pass('main');
    P.begin('draw');
    try { underSky(() => renderer.render(scene, camera)); } finally { scene.matrixWorldAutoUpdate = true; }
    P.end();
    S.gpu.end();
    S.gpu.wait(now, from); // (no GPU timer: the draw waited for, once a second)
    test.drawn(from); // (a performance test's stretch of draws waited for)
    drawMs = performance.now() - from;
    if (driving) {
      const log = test.log(S.perfLog);
      logged = log?.frame(now, ride.s, renderer.info.render, simmed, previous) ? log : null;
      // (the automatic render scale reads the same frames, but a performance test's: it measures at one scale, #1313)
      if (!test.test) { const turn = S.menu?.autoScale(now); if (turn) S.rescale = turn; }
      // (the automatic traffic level: Medium overloads this machine, the ride goes on at Low and the device keeps it)
      const v = judge && traffic && !test.test ? judge.frame(now, simMs) : null;
      if (v && traffic.traffic.lowerLevel(v.level)) {
        level = v.level;
        keepVerdict(v);
        S.perfLog.meta.traffic = level; S.perfLog.meta.trafficAuto = { from: 'medium', at: Math.round(clock), ...v };
        game.msg(t('traffic.lowered'), 'info', 10);
      }
    }
    if (mirrorShown() && !insp) {
      const m0 = performance.now();
      P.begin('mirror'); S.gpu.pass('mirror'); mirror.draw(now, !game.paused, poseOurMirror, model); S.gpu.end(mirror.drew); P.end();
      const ms = performance.now() - m0;
      drawMs += ms;
      logged?.mirror(mirror.drew, ms);
    }
    if (test.test) test.step(now);
    if (logged) logged.spent(performance.now() - began, simMs, drawMs, P);
  };
  // (for the page's test and the console: the ride, its tram, and steps of the simulation without the frames' clock)
  // (`paused`: the frames step nothing, a test steps; the player's pause is game.paused)
  const api = { get taken() { return taken; }, get lesson() { return lesson; }, skipLesson, ride, tram, model, view, opened, lists, posts, trams, junctions, traffic, crowd, people, get heads() { return heads; }, switchLamps, trackSigns, worked, contacts: true, game, hud, audio, controls, lamps, mirror, pad, touch, guide, platform, overlay, paused: false,
    get time() { return time; }, set time(v) { time = v; game.clock = v; },
    // (what the menu's traffic level became: asked, the level now, why, and the judge's last window and verdict)
    get trafficAuto() { return { asked: levelAsked, level: traffic ? level : 'off', why: auto?.why ?? 'chosen', seen: judge?.seen ?? null, verdict: judge?.verdict ?? null }; },
    get pilot() { return page.pilot; }, set pilot(v) { page.pilot = v; game.autopilot = !!v; },
    step: (h, n = 1) => { for (let i = 0; i < n; i++) stepOnce(h); sWas = null; pose(); trams?.pose(); poseDriver(); }, // (drawn where they stop)
    skip, get fast() { return fast; } };
  // The ride ended (the next begins): its frames, the F8 overlay, the timetable's trams and our tram off the graph
  // (their requests of the switches let go: the switches stay as they lie), what it stood in the world
  const stop = () => {
    live = false;
    if (page.inspect.active) page.inspect.toggle(false);
    audio.setActive(false);
    hud.releaseRide();
    box.classList.add('hidden');
    $('mirror').classList.add('hidden');
    document.body.classList.remove('shift');
    fast = null;
    S.skipBtn.show(null);
    S.strip?.show(null);
    S.lessonPrompt?.show(null);
    document.body.classList.remove('watching');
    // ("Take a ride" only watched: the view the player had before it is back for the next ride)
    if (touring && !taken && view.chase && !chase0) { view.chase = false; document.body.classList.remove('chase'); }
    // (the lesson's simple controls: the menu's own choice back, unless the player has picked one there since)
    if (lessonRide && controlsWas !== mode && $('optControls').value === mode) $('optControls').value = controlsWas;
    if (overlay.on) overlay.toggle();
    trams?.clear();
    tiles.cancelLater(ride);
    traffic?.dispose();
    page.traffic = null;
    cars?.sync(camera, null, null);
    ride.place._release(true);
    ride.place.unlock();
    // (the figures off our cars, the walkers and the crowds gone with the ride)
    if (crowd) { people.detach(model); crowd.dispose(); }
    people?.sync(camera, null, null);
    for (const root of [model, posts, headGroup, driver, switchLamps?.group, trackSigns.group]) {
      if (!root) continue;
      world.remove(root);
      disposeModel(root);
    }
    page.pilot = null;
    if (window.ride === api) window.ride = null;
  };
  if (run) snaps.push(record()); // (the run as it begins: "back a stop" before the first stop served)
  // the ride's track as inspect reads it (src/inspect.js `track`, #1266): the nearest point of our route to (x, y) by the
  // minimap's points (every COARSE m along it, src/rideGame.js), then to half a metre. A run's route passes the same
  // track again and again (its trips there and back): of each pass's nearest point (the distances' least along it)
  // within TIE m of the nearest one's distance, the one nearest the tram along the route
  const TIE = 20;
  let dd = null; // (the points' squared distances, kept between frames)
  const inspectTrack = {
    nearest: (x, y) => {
      const C = game.route?.coarse, n = C?.length ?? 0;
      if (!n) return null;
      if (dd?.length !== n) dd = new Float64Array(n);
      let min = Infinity;
      for (let i = 0; i < n; i++) { dd[i] = (C[i][0] - x) ** 2 + (C[i][1] - y) ** 2; if (dd[i] < min) min = dd[i]; }
      const lim = (Math.sqrt(min) + TIE) ** 2, at = ride.s / COARSE;
      let i0 = 0, off = Infinity;
      for (let i = 0; i < n; i++) {
        if (dd[i] > lim || (i > 0 && dd[i] > dd[i - 1]) || (i < n - 1 && dd[i] > dd[i + 1]) || Math.abs(i - at) >= off) continue;
        off = Math.abs(i - at); i0 = i;
      }
      let s = i0 * COARSE, best = dd[i0];
      for (let q = (i0 - 1) * COARSE; q <= (i0 + 1) * COARSE; q += 0.5) { const p = ride.at(q), d = (p[0] - x) ** 2 + (p[1] - y) ** 2; if (d < best) { best = d; s = q; } }
      return { s, d: Math.sqrt(best) };
    },
    offset: (s, d) => ride.offset(s, d),
    at: (s) => { const p = ride.at(s); return { x: p[0], y: p[1] }; },
    height: (s) => ride.height(s),
  };
  S.set({ ride, tram, game, overlay, api, stop, skipLesson, key: onTab, facts, record, id, url: rideUrl, backdrop, benchmark, skip, unskip, model, inspectTrack });
  if (params.has('inspect') && !backdrop && !page.inspect.active) page.inspect.toggle(true); // (`?inspect`: begun in it)
  window.ride = api;
  requestAnimationFrame(frame);
}

const clockOf = (t) => [Math.floor(t / 3600), Math.floor(t / 60) % 60, Math.floor(t) % 60].map((v) => String(v).padStart(2, '0')).join(':');

// The day's timetable over the graph: the files the runs are planned with and the day's vehicle runs. `date`
// (YYYY-MM-DD, the address's `day`) read from the timetable the menu would read it from (the player's kept ones and
// the game's, src/timetables.js dayTimetable); without one, the game's (data/tram.gtfs.zip) on its first day.
async function readDay(load, graph, date) {
  const get = async (u) => { const r = await load.get(u); if (!r.ok) throw new Error(`${u}: ${r.status}`); return r; };
  const [rs, sp, tr, dp, st, zip, lm] = await Promise.all(['data/city.routes.json', 'data/city.speeds.json', 'data/truth.json',
    'data/city.depots.json', 'data/city.stops.json', 'data/tram.gtfs.zip', 'data/city.limits.json'].map(get));
  const [routes, speeds, truth, depots, stops, limits] = await Promise.all([rs, sp, tr, dp, st, lm].map((r) => r.json()));
  checkLimits(limits, graph.build);
  for (const [u, d] of [['city.routes.json', routes], ['city.speeds.json', speeds], ['city.depots.json', depots]]) {
    if (d.graph !== graph.build) throw new Error(`data/${u} is of graph build ${d.graph}, data/city.graph.json is ${graph.build}`);
  }
  // (a depot's place: its stop's platforms in the city's stops, by the name the facts give, tools/stop_depots.py)
  const places = truth.vehicleRuns.depots.map((d) => {
    const q = stops.stops.filter((x) => x.name === d.stop);
    return q.length ? { name: d.name, x: q.reduce((a, x) => a + x.q[0], 0) / q.length, y: q.reduce((a, x) => a + x.q[1], 0) / q.length } : null;
  }).filter(Boolean);
  // (a copy: the worker takes the one it is given, and the loader keeps the file for the page's next day, #1202)
  let buffer = (await zip.arrayBuffer()).slice(0), on = null, layouts = [];
  if (date) {
    // (the archive's too, and the run order the day borrows, as the menu reads it: src/timetables.js, #1201)
    const game = { ...(await feedDays(buffer)), buffer }, kept = await listTimetables().catch(() => []);
    const { versions: archive, pack } = await archiveIndex(); // (the host's archive and its pack, #1201, #1210)
    if (date === QUIET_DAY) { // (none there: no day covers the name, and the game's first day is read)
      const quiet = quietDay([...timetablePool(kept, game, archive), ...(pack ? [pack] : [])]);
      if (quiet) date = quiet;
    }
    const { pick, date: d } = dayTimetable(kept, game, date, archive, pack);
    if (pick && pick !== game) buffer = await timetableBuffer(pick, game);
    on = d;
    if (d !== date) console.warn(`free ride: no timetable covers ${date}; ${d} read instead`);
    if (d && !pick?.pack) layouts = await layoutsFor(d, archive, kept);
  }
  const day = await readRuns(buffer, { ...truth.vehicleRuns, track: depots.stops }, on, { calls: true, ids: true, shapes: true, layouts });
  if (day.layout) console.log(`free ride: ${day.date}'s run order from the timetable ${day.layout} (#1201)`);
  // (the day's routes, #1017: the file's that calls at a shape's trips' stops and runs its way, under whatever ID, the
  // others matched over the graph in the page; where that cannot be, the file's by the stops alone, else a stand-in that
  // says why)
  const own = await matchDay(day, routes, graph, speeds.dir).catch((e) => { console.warn('free ride: the day\'s shapes not matched', e); return dayRoutes(day, routes.routes); });
  const w = own.report;
  if (own.matched) console.log(`free ride: ${day.date}'s timetable: ${w.kept} shapes (${w.trips.kept} trips) on data/city.routes.json's routes, ` +
    `${w.matched} (${w.trips.matched} trips) matched over the graph in ${(w.ms / 1000).toFixed(1)} s, ${w.covered} of them covered (${w.trips.covered} trips)` +
    `${w.byStops ? `, ${w.byStops} of these by their stops alone (${w.trips.byStops} trips)` : ''} (#1017)`);
  else if (w.other || w.none) console.warn(`free ride: ${day.date}'s timetable: ${w.same + w.renamed} shapes (${w.trips.same + w.trips.renamed} trips) on data/city.routes.json's routes; ` +
    `${w.other} (${w.trips.other} trips) stop elsewhere than its routes of their IDs, ${w.none} (${w.trips.none} trips) have none there: not driven (#1017)`);
  // (where they wait at the termini, tools/loop_rests.py; without it, each at its next trip's first stop)
  let rests = null;
  const rr = await fetch('data/city.rests.json').catch(() => ({ ok: false, status: 'unreachable' }));  // (optional: not the loader's bar)
  if (rr.ok) {
    rests = await rr.json();
    if (rests.graph !== graph.build) { console.warn(`free ride: data/city.rests.json is of graph build ${rests.graph}: the trams wait at the first stops`); rests = null; }
  } else console.warn(`free ride: no data/city.rests.json (${rr.status}): the trams wait at the first stops`);
  return { routes: { ...routes, routes: own.routes }, speeds, truth, depots, stops, day, rests, limits, ways: new Ways(graph, speeds.dir, places) };
}

// the day's vehicles over the graph (src/cityRuns.js), planned once a day with the player's among them (#1247: its run
// takes its vehicle's turns, and the others plan their tracks with it there; planned again for the player's vehicle,
// `ours` by its first trip, where the plan gave that one a spare track: Fleet's `ours`, #1017)
function dayFleet(ctx, ours = null) {
  const spare = (F) => F.vehicles.some((v) => v.trips[0].id === ours && F.plan(v)?.some((m) => m.spare));
  if (ctx.fleet && (!ours || ctx.fleet.ours === ours || !spare(ctx.fleet))) return ctx.fleet;
  if (!ctx.fleet && ours) { dayFleet(ctx); return dayFleet(ctx, ours); }
  const { routes, truth, day, rests, ways, limits } = ctx;
  // (the limits: the trams drive at the track's and wait at the stops for their departures, #1195)
  const fleet = new Fleet(ways, routes.routes, day, { rests, single: truth.singleCars, limits, ours });
  const t0 = performance.now(), w = fleet.restStats().all;
  console.log(`free ride: ${fleet.vehicles.length} vehicles of ${day.date}'s timetable (read in ${day.ms} ms, planned in ${Math.round(performance.now() - t0)} ms); ` +
    `${w.stands} waits on the termini's tracks: ${w.preferred} on their line's, ${w.moved} moved to another, ${w.held} held behind one leaving later ` +
    `(${Math.round(w.heldS / 60)} min), ${w.over} stopped short behind a queue past the track (${w.short} on another), ${w.plain} at the first stop`);
  return (ctx.fleet = fleet);
}

// the near ones of the day's vehicles driven (src/cityTrams.js); `mine`: the player's run (its vehicles are the
// player's tram, not among these)
function timetableTrams(ctx, graph, ride, world, length, mine = null, opts = {}) {
  const fleet = dayFleet(ctx), ids = new Set(mine ? mine.vehicles.map((v) => v.trips[0]) : []);
  const skip = new Set(fleet.vehicles.filter((v) => ids.has(v.trips[0].id)));
  return new CityTrams(fleet, graph, (e, off) => ride._z(e, off), world, length, { ...opts, skip });
}
