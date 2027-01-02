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
// every ten seconds of a ride, at "Back to menu" and as the page is left. The menu's Continue (src/cityMenu.js) begins
// it again there, paused (`resume`); behind the menu still, it is that ride. An address that names a ride (a link, a
// tool's or a test's) begins it at once, as before.
//
// `&served=LINE` with `&from` and `&to` (a platform's id or a stop's name) and `&via=` the platforms passed between
// them (ids, commas): a ride named by its platforms (#1450, src/platformRide.js), the guide's ways from each to the
// next driven as a run with no timetable: the platforms named, and LINE's on the way between them, are its stops,
// served by the stop rules, none with a departure, and the autopilot drives it as any run. No trip of a day is its
// own; the trams round it are a weekend day's (S.quiet; `&day=` names another), and it begins at 10:00 or at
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
// ways back on the same card (src/cityStep.js `_offerWays`): to the next stop or the shortest way on (src/ridePlan.js PlayerWays, followed
// by a src/rideGame.js guide), back to the stop served before it (its kept state, `snaps`), the run from its start, or
// its end there. The dead-man pedal is the menu's option, as in the line game. A wait before a run's departure may be
// skipped (src/skipWait.js): the clock FAST times its pace under the autopilot, to SKIP_TO s before it. Inspect mode (the
// line game's dev tool, src/inspect.js; I or `?inspect`, #1266): its steps, its camera, the autopilot on a run. A frame
// between two steps draws our tram, the camera and the timetable's trams between them (drawnS, as src/main.js, #1267).
// The simulation is apart from the page (#37): src/cityStep.js owns a ride's step and its state. The page sends it commands
// (`send`: a control, a pause, a choice on a card) and does what its events say (`hear`: the sounds, the messages, the
// posts and heads round the tram, the cards, the ride kept); it still reads the ride's objects to draw them.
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
// `&trams=0` leaves them out. `&tramDecisions=0` goes back to their full search for trams ahead: the same decisions, slower (#1438).
//
// `&core=1` runs the junctions on the controller core with the build's plans (data/city.plans.json, src/coreProgram.js; #33,
// step 1 of docs/decisions/2026-12-23-junction-controller.md) instead of src/junction.js; without the plans of this build
// today's program runs, and the console says why. The menu then offers trams preference at every junction (optPreferAll).
import * as THREE from 'three';
import { Tram, PANTO_FROM_FRONT, CAR_PITCH } from './tram.js';
import { fontsMissing } from './fonts.js';
import { makeT3, placeConsist, poseT3, setNextStop, setConsistLine, setConsistDetail, makeTramSignal, disposeModel, loadVehicle, vehicleAsked, makePerson, pickVehicle, CONTACT_WIRE, RAIL_TOP } from './models.js';
import { RunCrowd } from './runCrowd.js';
import { StopAccess } from './stopAccess.js';
import { soundsFor } from './vehicles.js';
import { RideLists } from './rideLists.js';
import { speedFacts, FROG } from './speedRules.js';
import { turnsText } from './laneChange.js';
import { checkLimits } from './edgeLimits.js';
import { makeView, poseCamera, poseMirror, leadFront, lookMax } from './cameras.js';
import { FreeRide, depotEdges, nearestEdge, pickRoute } from './freeRide.js';
import { compileAhead } from './compileAhead.js';
import { Ways, Fleet, carsOf } from './cityRuns.js';
import { fleetDealer, ourSet } from './vehicleMenu.js';
import { CityTrams } from './cityTrams.js';
import { christmasSeason, lookDay } from './season.js';
import { FarTrams } from './farTrams.js';
import { NearTrams } from './nearTrams.js';
import { CityJunctions } from './cityJunctions.js';
import { CityLamps } from './cityLamps.js';
import { settle, still } from './settle.js';
import { CityTrackSigns } from './cityTrackSigns.js';
import { runSeed, rng } from './random.js';
import { cityTraffic, readCarFiles, carModels, peopleModels } from './cityTraffic.js';
import { readRuns, pragueToday, provisional } from './runCards.js';
import { runRoute, runOf, tripAt, forward, startStop } from './cityRun.js';
import { dayRoutes, matchDay } from './dayRoutes.js';
import { rideLegs } from './pidDepartures.js';
import { listTimetables, dayTimetable, archiveIndex, timetableBuffer, layoutsFor, quietDays, pickQuietDay, timetablePool } from './timetables.js';
import { feedDays } from './gtfsRuns.js';
import { CityStep, esc, soundEvents } from './cityStep.js';
import { Cab } from './cabCommands.js';
import { RideGame, OTHER_PLATFORM, COARSE } from './rideGame.js';
import { Hud, showTrip } from './hud.js';
import { TramAudio, takeSounds } from './audio.js';
import { patient } from './patient.js';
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
import { Reporter, canvasShot, place, addFacts } from './report.js';
import { graphics, onLost } from './graphics.js';
import { keepAwake } from './awake.js';
import { RunEnd } from './runEnd.js';
import { playerMessage } from './deployState.js';
import { WEATHER_LOOK, fetchForecast, outdoorTemperature } from './weather.js';
import { railFor } from './rail.js';
import { Inspect } from './inspect.js';
import { SkipButton, waitFor, mmss } from './skipWait.js';
import { fmtTime } from './game.js';
import { KEPT, keptWord, readRide as keptRec, writeRide } from './rideKeep.js';
import { junctionTurns, indicating } from './indicators.js';
import { PerfLog, machine, frameParts as P, GpuPasses } from './perf.js';
import { CityPerfTest, PerfOverlay, offerPerf } from './perfTest.js';
import { PerfReport } from './perfReport.js';
import { PerfStrip } from './perfStrip.js';
import { GFX, setting } from './gfx.js';
import { AUTO, TrafficAuto, autoLevel, keepVerdict } from './trafficAuto.js';

const FIRST = 250;    // m round the tram held before the page opens (tiles of 500 m: four at most)
const LEFT = { thrown: 'a switch thrown against it', end: 'its end passed' };
const RIDE = ['from', 'to', 'trip', 'day', 'route', 'dir', 'at', 'place', 'stop', 'depot', 'watch', 'served', 'via', 'intro', 'clock']; // an address's ride; its other switches go on with each ride
const IDLE_MS = 250;  // ms between the draws behind the menu or a pause (src/main.js's, #149)
const LEAD = 20;      // s before its departure a run begins at its stop, the doors open (the user, 2026-12-11; the line game's 40)
const RIDE_CLOCK = 10 * 3600; // the clock a ride named by its platforms begins at (#1450): mid-morning, off the peak; `&clock=HH:MM[:SS]` names another
// The day whose trams run round a ride named by its platforms: a weekend day of the newest timetable the page has (the
// maintainer, 2026-12-21: a weekday's 10:00 has two of the timetable's trams at Národní divadlo's platform with ours),
// one on which its own platforms are served at its hour (src/timetables.js pickQuietDay, #1665). `&day=` names another.
// Which day it is and what was passed over: `game.quietDay`, F8.
const PLATFORM_ID = /^U\d+Z\d+P$/;
// the clock (s) an address of a ride by its platforms names, or RIDE_CLOCK
const clockAsked = (q) => {
  const ck = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(q.get('clock') || '');
  return ck ? +ck[1] * 3600 + +ck[2] * 60 + +(ck[3] || 0) : RIDE_CLOCK;
};
// The menu's first place on a device that kept none: a quiet one whose tiles load quickly (the user, 2026-12-11).
// Dědina A: of the 284 stops the fewest bytes of tiles round it, 0.70 MB within FIRST and 2.3 MB within the fog's
// 950 m (the median stop 2.4 and 9.7; the frame's origin, by Staroměstská, 3.0 and 20.7; data of 2026-12-11)
const QUIET = 'U554Z1P';
const $ = (id) => document.getElementById(id);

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
// tiles' objects' frame; `sky`: the sky and the landmarks past the far plane (src/landmarks.js render), `on` once they are there, draw();
// `objects`: the tiles' objects (src/tileObjects.js) or null; `files`:
// data/city.graph.json and data/city.heights.json as read; `lines`: data/lines.json's (the menu's line games);
// `attribution`: the city's files' credits; `origin`: the city frame's (data/tiles.json layout), for a note's lat/lon
export async function driveCity({ load, scene, camera, renderer, world, tiles, graph, tracks, step, draw, sky = null, weather = null, objects = null, files = {}, lines = [], attribution = '',
  origin = null, index = null }) {
  // the world drawn over the sky and the landmarks without clearing its colour, as the line game's (src/main.js
  // drawWorld); the city's page never drew them before: its call named a method Landmarks does not have
  const underSky = (render) => {
    if (!sky?.on) return render();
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
    get game() { return cur?.game ?? null; }, get tram() { return cur?.tram ?? null; }, traffic: null, run: { gameView: null },
    get pilot() { return cur?.core.pilot ?? null; }, reporter: null, inspect: null,
  };
  const cab = new Cab(); // (the driver's hand on the ride's tram: its host the ride's step, src/cityStep.js)
  // inspect mode (#1266): the ride's track (rideCity's `inspectTrack`) and tram; on a run the autopilot drives (off one
  // the ride has none: the tram goes on as the driver left it)
  page.inspect = new Inspect({
    camera, canvas: renderer.domElement, getGame: () => cur?.game ?? null, getTramModel: () => cur.model, track: () => cur.inspectTrack,
    onToggle: (on) => {
      if (on && !page.pilot && cur.game.onRun) cur.send('pilot', true);
      if (on) { cur.send('pause', false); cur.send('unskip'); }
      hud.show(!on);
    },
  });
  window.inspect = page.inspect; // (the console and tools/test_city_inspect.py, as on the line game's page)
  // (the ride paused while a note or a report is written: with no argument, returning whether it was)
  const pause = (on) => {
    const g = cur?.game;
    if (!g) return false;
    const was = g.paused;
    cur.send('pause', on ?? true);
    return on ?? was;
  };
  // ✉ Feedback (F9, #138, #350; on this page #1261): the ride's state as the ride gives it (`facts`), the camera and a
  // picture of the frame
  page.reporter = new Reporter({
    shot: () => canvasShot(renderer.domElement, () => { draw(); if (sky?.on) sky.draw(); underSky(() => renderer.render(scene, camera)); }),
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
  const skipBtn = new SkipButton(() => cur?.send('skip'));
  // (what the player drives with now, for a prompt's controls: the touch buttons shown, a gamepad connected)
  const device = () => ({ touch: !!touch?.on, pad: !!pad?.active });
  // The first rides' own modules (#1450): the ride by its platforms, "Take a ride"'s strip of the two things to try,
  // "First drive"'s lesson and its prompt. Read as the first such ride begins, not with the page: 8.8 kB of the
  // first load (gzip, five requests) that a player who drives a shift never needs.
  const firstRides = () => (S.firstMods ??= Promise.all([import('./platformRide.js'), import('./rideStrip.js'), import('./lesson.js'), import('./lessonPrompt.js')])
    .then(([p, s, l, lp]) => {
      S.strip = new s.RideStrip(device);
      S.lessonPrompt = new lp.LessonPrompt(() => cur?.send('skipLesson'), device);
      return { platformRide: p.platformRide, Lesson: l.Lesson, readLesson: l.readLesson };
    }, (e) => { S.firstMods = null; throw e; }));
  addEventListener('pointerdown', (e) => { if (cur?.core.fast && e.target.closest?.('#dash, #touch')) cur.send('unskip', 'taken'); }, true);
  const controls = new Controls(page, { view, lamps, audio, camera, canvas: renderer.domElement, debugOverlay: { toggle: () => cur?.overlay.toggle() },
    cab, send: (name, ...args) => { if (cur) cur.send(name, ...args); else cab[name](...args); } });
  const touch = new TouchControls({ deadman: () => !!cur?.game.opts.deadman, city: true });
  hud.touch = touch;
  hud.setPause = (on, game) => { if (cur && cur.game === game) cur.send('pause', on); };
  onLangChange(() => touch.labels());
  const pad = new Gamepad({
    onPedals: (sample) => controls.physicalPedals(sample),
    onConnect: (id) => cur?.send('say', t('msg.pad', { name: id.replace(/\s*\(.*$/, '') }), 'info', 4),
    onLook: (x) => { const m = lookMax(camera); view.lookTarget = -x * (x > 0 ? m.right : m.left); },
  });
  const cabFrame = new CabFrame($('cabFrame'));
  const mirror = new Mirror(renderer, scene, $('mirror'));
  // the sound starts with the player's first key or touch (a page may not sound before one)
  const wake = () => { audio.start(); audio.ctx?.resume?.(); removeEventListener('keydown', wake, true); removeEventListener('pointerdown', wake, true); };
  addEventListener('keydown', wake, true);
  addEventListener('pointerdown', wake, true);
  // The last ride, kept on this device: where it stands, for the menu's next opening over it, and what Continue begins
  // there (src/cityStep.js `record`). A ride the page opened under the menu (`backdrop`) keeps nothing. A ride begun as
  // a first ride (`guest`, #1450) leaves another kept run with points as it is, so Continue still begins that run:
  // the first rides are tried beside a shift, they do not end one (the maintainer's report of 2026-12-26).
  // Returns the record where it is kept now (src/rideKeep.js), else null.
  const keep = (rec = null) => {
    if (!cur || cur.backdrop || cur.benchmark) return null;
    const k = cur.guest ? keptRec() : null;
    if (k?.kind === 'run' && k.label?.score && k.id !== cur.id) return null;
    try {
      const r = { ...(rec ?? cur.record()), build: graph.build, saved: Date.now() };
      return writeRide(r) ? r : null;
    } catch { return null; } // (a ride that cannot say where it is does not hold up the next one, or the menu)
  };
  addEventListener('pagehide', () => keep());
  // a lost graphics context (src/graphics.js): the ride stands and is kept now, not only as the page goes (a phone short
  // of memory may end the page first), and after the reload the menu's Continue goes on with it. The card says so only
  // where it was kept; else from when Continue goes on, or that this ride ends (#1652)
  onLost(() => {
    keepAwake(false);
    audio.setActive(false);
    if (!cur || cur.backdrop) return null;
    cur.send('pause', true);
    return { say: keptWord(cur.ids, keep(), cur.game.clock) };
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
    await takeSounds(audio, soundsFor(v, $('optSounds').value));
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
    touch, pad, cabFrame, mirror, ours, ends, first: true, days: new Map(), quiets: new Map(), draws: 0, cab, set: (R) => { cur = R; cab.host = R.core; cab.asked = null; controls.tell(); R.send('pad', pad.active); R.send('foot', cab.shiftHeld); controls.reset(); },
    toMenu: () => toMenu(), keep: (rec) => keep(rec), rides: 0, index, carFiles: null,
    skipBtn, strip: null, lessonPrompt: null, firstRides, device, deviceWas: '', again: () => begin(cur.url), canAgain: () => !!cur && !cur.backdrop, // (Drive again: the ride from its own start)
    back: (rec) => begin(rec.url, { resume: { ...rec, same: true } }), // (back to a stop: a kept state of this ride)
    // (the day's timetable by its date, '' the game's first day: read once a page)
    day: (k = '') => {
      if (!S.days.has(k)) S.days.set(k, readDay(load, graph, k || null).catch((e) => { S.days.delete(k); throw e; }));
      return S.days.get(k);
    },
    // (a quiet day for a ride past `stops` from `clock` on, once a page and ride: { got (S.day's), date, tried })
    quiet: (stops, clock) => {
      const k = `${stops}@${clock}`, had = new Set(S.days.keys());
      if (!S.quiets.has(k)) S.quiets.set(k, (async () => {
        const { kept, game, archive, pack } = await timetablesHere(load);
        const Q = await pickQuietDay(quietDays([...timetablePool(kept, game, archive), ...(pack ? [pack] : [])]), stops, clock, S.day);
        for (const { date } of Q?.tried ?? []) if (date !== Q.date && !had.has(date)) S.days.delete(date); // (a day read only to be passed over is not kept)
        if (Q?.tried.length > 1) console.log(`free ride: the trams of ${Q.date}; passed over ${Q.tried.filter((x) => x.date !== Q.date).map((x) => `${x.date} (no tram at ${x.without.join(', ')})`).join(', ')} (#1665)`);
        return Q ?? { got: await S.day(''), date: null, tried: [] }; // (no weekend day in it: the game's first day)
      })().catch((e) => { S.quiets.delete(k); throw e; }));
      return S.quiets.get(k);
    },
    perfLog, perfOverlay, perfReport, perfStrip, perfTest: null, rescale: null,
    gpu: new GpuPasses(renderer.getContext()) }; // (the GPU's time per pass, src/perf.js, #1225 step 6)
  window.gpuPasses = S.gpu; // (rescale: a change of the drawing's size at the next frame's start)
  // the menu's performance test (src/perfTest.js CityPerfTest): the city's reference run
  S.perfTest = new CityPerfTest({ data: { line: 'city' }, params: null, renderer, canvas: renderer.domElement, perfLog, hud,
    get game() { return cur?.game ?? null; }, get tram() { return cur?.tram ?? null; }, get traffic() { return cur?.api.traffic?.traffic; },
    send: (name, ...args) => cur?.send(name, ...args),
    begin: (url, replay) => begin(url, { benchmark: true, replay }),
    release: () => { if (cur?.benchmark) release(); },
    day: async () => { if (!S.days.has('')) { window.menu.back(); await load.show(t('load.day')); } return S.day(''); },
    autopilot: () => { cur.send('pilot', true); },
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
    cab.host = null;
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
    // (the ids a ride's record may stand under: a ride begun again has a new one, and its first write may fail, #1652)
    if (resume) resume = { ...resume, ids: cur?.ids?.includes(resume.id) ? cur.ids : [resume.id] };
    if (cur) { keep(); release(); }
    // (a ride finds the switches as a page just opened has them, not as the last ride left them: the same seed gave
    // another run on a page that had driven one, its route past the timetable's end another too, #735. One continued
    // keeps them as they lie)
    if (!resume) graph.reset();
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
    if (cur && cur.id === k.id) { window.menu.back(); cur.send('pause', true); return; }
    const same = k.build === graph.build;
    const R = await begin(same ? k.url : k.fallback || k.url, { resume: { ...k, same } });
    if (R) R.send('pause', true);
  };
  $('btnResume').addEventListener('click', () => cur?.send('pause', false));
  // Keep one playable ride for instant Continue. A completed run keeps only its free-ride save.
  const toMenu = () => {
    cur?.send('pause', true);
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
  window.cityPage = { get ride() { return cur; }, begin, resume, kept: keptRec, keep, menu, get draws() { return S.draws; }, get compiled() { return S.compiledAhead; },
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
  cur.send('pause', true);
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
  let dayCtx = null, quietDay = null, run = null, first = 0;
  const wantTrams = q0.get('trams') !== '0';
  if (tripId || wantTrams) {
    // (a day read once a page: the next ride on it starts sooner)
    const dayKey = q0.get('day') || '', quiet = !dayKey && q0.get('served');
    if (!S.first && (quiet || !S.days.has(dayKey))) await load.show(t('load.day'));
    try {
      if (quiet) {
        quietDay = await S.quiet([q0.get('from'), ...(q0.get('via') || '').split(','), q0.get('to')].filter((id) => PLATFORM_ID.test(id)), clockAsked(q0));
        dayCtx = quietDay.got;
      } else dayCtx = await S.day(dayKey);
    } catch (e) { console.warn('free ride: the day\'s timetable not read', e); }
  }
  // A seeded check, its replay and the menu's performance test keep to fixed days: the same autumn day's cold as the
  // line game's checks (tools/bench/u3.js: the heater draws current at contacts, so today's forecast could change a
  // drive), and the timetable's day for the look, which else follows the day picked or today (src/season.js lookDay)
  const bench = window.headless || Number.isFinite(window.runSeed) || (q.has('seed') && q.has('at'));
  // (so does a page a program drives, navigator.webdriver: a page test's ride must be the same in July, at Christmas
  // and after dark, and four of the tests there were had 5572 among their trams in the season, #1554. A test that
  // wants a player's browser hides the flag: tools/test_christmas_tram.py PLAYER)
  const dayFixed = bench || benchmark || navigator.webdriver === true;
  const lookDate = lookDay({ asked: q.get('day'), day: dayCtx?.day.date, standIn: dayCtx?.standIn, fixed: dayFixed });
  await objects?.dress(christmasSeason(lookDate));
  const greasing = dayCtx && wantTrams ? await greasingOf(dayCtx, lookDate, graph) : null;
  if (tripId) {
    try {
      if (!dayCtx) throw new Error('no timetable read');
      // (the turns by its vehicle's plan, as the timetable's trams have theirs, where that has no reversal; else as a
      // one-ended car drives them: forward only, #1247)
      const at = runOf(dayCtx.day, tripId), v0 = at?.vehicle.trips[0], F = dayFleet(dayCtx, greasing, v0), fv = at && F.vehicles.find((v) => v.trips[0].id === v0);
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
  // Keep this closure local to the ride. Tiles outlive it and have their own reader in cityMain (#1572).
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
      const rideClock = clockAsked(params0);
      mods = await S.firstRides();
      const made = mods.platformRide(S.ways ??= new PlayerWays(graph, sp.dir), platforms, { from: fromId, via: (params0.get('via') || '').split(',').filter(Boolean), to: toName, line: servedLine, dep: rideClock + LEAD });
      if (made.error) throw new Error(made.error);
      run = made;
      line = run.rec;
      run.legs = rideLegs(line.stops.map((st) => st[0]), dayCtx?.day); // (its expected times on the platforms' boards)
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
  if (objects && dayCtx?.truth.pidBoards) objects.pid.sites = dayCtx.truth.pidBoards;
  let lists = null;
  try {
    // (the placement as the menu read it, #1146; the limits' file per edge and direction, #1056)
    const [tr, lm] = await Promise.all(['truth.json', 'city.limits.json'].map((f) => load.get(`data/${f}`)));
    const truth = tr.ok ? await tr.json() : null;
    if (objects && truth?.pidBoards) objects.pid.sites = truth.pidBoards;
    if (truth && lm.ok) lists = new RideLists(ride, await readPlacement(), speedFacts(truth), await lm.json());
  } catch (e) { console.warn('free ride: the stops, signals and limits not read', e); }
  // the junctions' controllers (#1195): the build's records, where the data has them and the placement
  let junctions = null;
  if (lists) try {
    const jr = await load.get('data/city.junctions.json');
    if (!jr.ok) throw new Error(`data/city.junctions.json: ${jr.status}`);
    // (`core=1`: the controller core on the build's plans, where they are of this junction file; else today's program, #33)
    const plans = async () => { const r = await load.get('data/city.plans.json'); return r.ok ? r.json().catch(() => ({})) : null; };
    const asked = q.get('core') === '1' ? { plans: await plans().catch(() => null), bytes: jr.bytes, preferAll: $('optPreferAll').checked } : null;
    junctions = new CityJunctions(await jr.json(), placement, graph, runSeed(), {}, asked);
    junctions.callBar = $('optCallBar').checked;
    console.log(`free ride: ${junctions.recs.length} junctions with a tram head (${junctions.byHead.size} heads)${junctions.plans ? ', run by the controller core (core=1)' : ''}`);
    if (junctions.program.why) console.warn(`core=1: today's signal program runs, ${junctions.program.why}`);
  } catch (e) { console.warn('free ride: the junctions not read, no signal shows an aspect', e); }
  const posts = new THREE.Group();
  world.add(posts);
  // The tram heads (#1195): with the junctions read, every head of theirs within HEADS_NEAR m of the tram, on whatever
  // track, each at its stop line on the right of its own way; without them, the route's own, unlit
  const heads = new Map(); // a head's key -> its model
  const headGroup = still(new THREE.Group());
  world.add(headGroup);
  // the facing switches' lamps (#1252): each within src/cityLamps.js NEAR m of the tram, lit for the leg its switch
  // lies in, on whatever track
  // (the rope a sign or a lamp hangs from, as the tiles draw it, #1234)
  const rope = (x, y) => (objects ? objects.ropeOver(x, y) : null);
  const switchLamps = placement?.switches ? new CityLamps(placement.switches, graph, { z: (e, m) => ride._z(e, m), rope }) : null;
  if (switchLamps) world.add(switchLamps.group);
  // (the ride's switch chip and Tab name an answered switch's ways as its lamp shows them: src/freeRide.js nextSwitch)
  if (!lists && placement?.switches) ride.lampShows = new Map(placement.switches.filter((r) => r.lampShows).map((r) => [r.trunk, r.lampShows]));
  // the track signs (#1314, src/cityTrackSigns.js): the boards, the switches' contact or radio signs, the speed switches'
  // elements near the tram; the route's distant signals
  const trackSigns = new CityTrackSigns(graph, { z: (e, m) => ride._z(e, m), limits: lists?.limits, switches: placement?.switches, radio, rope,
    supports: placement?.supports, speeds: load.get('data/city.speeds.json').then((r) => (r.ok ? r.json() : null)) });
  world.add(trackSigns.group);
  // (#1521: the signs as plates of one atlas; with gfx=nosigns, the menu's tick off, nothing of theirs is read)
  if (GFX.signs) {
    import('./signPlates.js').then((m) => m.signPlates(trackSigns, load))
      .then((p) => { trackSigns.plates = p; trackSigns.group.add(p.group); })
      .catch((e) => console.warn('the signs\' plates not drawn, the boards drawn one by one', e));
  }
  const HEADS_NEAR = 500, HEADS_AWAY = 600;
  const lookHeads = (x, y) => {
    for (const h of junctions.heads) {
      const d = Math.hypot(h.x - x, h.y - y), m = heads.get(h.key);
      if (m && d > HEADS_AWAY) { headGroup.remove(m); disposeModel(m); heads.delete(h.key); }
      if (m || d > HEADS_NEAR) continue;
      const a = graph.pointAlong(h.edge, 0, Math.max(0, h.off - 1)), b = graph.pointAlong(h.edge, 0, h.off + 1);
      const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, hx = (b[0] - a[0]) / l * h.dir, hy = (b[1] - a[1]) / l * h.dir;
      const o = makeTramSignal({ whole: true }), lat = -2.4;
      o.position.set(h.pole?.[0] ?? h.x - hy * lat, ride._z(h.edge, h.off), -(h.pole?.[1] ?? h.y + hx * lat));
      o.rotation.y = Math.atan2(-hx, hy);
      o.userData.head = h;
      headGroup.add(settle(o));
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
  const clock0 = resume && (resume.same || resume.kind === 'free') ? resume.clock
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
  // (the low-floor ones as their own types, #1520, `?gfx=tramtypes`: their module and shares loaded only then)
  const wireTop = (e, off) => (objects?.wireAt(e, off) ?? CONTACT_WIRE) - RAIL_TOP;
  const types = GFX.tramTypes && wantTrams && dayCtx ? await import('./cityTramTypes.js').then((m) => m.TramTypes.load(world, { wire: wireTop })).catch((e) => { console.warn('free ride: the trams\' types not built', e); return null; }) : null;
  if (wantTrams && dayCtx) try { const one = new Tram(1).length, pair = new Tram(2).length; trams = timetableTrams(dayCtx, graph, ride, world, (cars) => (cars > 1 ? pair : one), run?.run,
    { look: lookDate, greasing, junctions, dealer, vehicle, tramDecisions: q.get('tramDecisions') !== '0',
      player: () => ({ route: ride.route, s: ride.s, length: tram.length, v: tram.v, sigRoom: sigRoom() }),
      wire: wireTop, types }); } catch (e) { console.warn('free ride: the timetable\'s trams not read', e); }

  // the way to the end stop (`&to`, #1146): the guide, or why there is none
  let guide = null; // (the first: a run's way back is another, src/cityStep.js `guide`)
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
  // (the page's sound, lamps, desk and controls: driveCity's; the lamps off for the new tram)
  Object.assign(lamps, { indicate: null, night: true, high: false, held: false, lit: false, turns: [], kerb: [] });
  // (the game's clock is the timetable's the trams run by; on a run, its stops and the stop rules, #1184)
  const sky0 = q.get('weather') || $('optWeather').value, look = WEATHER_LOOK[sky0] ? sky0 : 'dry';
  // what lies on the rail (src/rail.js, #1557): the address's `rail`, else the menu's; an address that names its weather
  // means the rail by it too, whatever the menu keeps (a link, a seeded check)
  const rail = railFor(q.get('rail') || (q.get('weather') ? 'auto' : $('optRail').value), look);
  // (a seeded check's fixed autumn day: `bench` above)
  const toutAt = outdoorTemperature(q.get('temp') || (bench ? 'autumn' : $('optTemp').value));
  // (a run's passengers, #1203: the T3's saloon they use, src/main.js SALOON; loaded once)
  const saloon = run ? (S.saloon ??= await (await load.get('assets/passengers/t3-saloon.json')).json()) : null;
  const events = []; // (what the simulation says to the page, in order: src/cityStep.js)
  const game = new RideGame({ ride, lists, tram, audio: soundEvents(events), lamps, tracks, guide, run, clock: clock0, junctions, saloon, seed: runSeed(),
    opts: { assist, autoIrc: radio, deadman: $('optDeadman').checked, rail, toutAt, scoring: !(run && intro) } });
  if (run && resume?.kind === 'run' && resume.game) game.restore(resume.game, resume.same); // (a run continued: its points, its stops)
  else if (run && game.onRun) { // (a run begun: the shift's start, as src/main.js says it; from the depot's yard, #1247, #1309)
    const st = game.stops[game.nextStop], out = ride.line?.rec.pullOut;
    if (st && st.sched != null) {
      const time = fmtTime(st.sched).slice(0, 5);
      game.msg(out && !st.arrived ? t('msg.shiftStartDepot', { depot: out.depot, stop: st.name, time }) : t(document.body.classList.contains('touch') ? 'msg.shiftStartTouch' : 'msg.shiftStart', { stop: st.name, time }), 'info', 7);
    }
  }
  // "Take a ride" (#1450): on the autopilot from the start in the outside view (the V key's own, behind the tram: the
  // maintainer, 2026-12-21), the strip naming what to try, the desk away (`body.watching`); the
  // player's from the takeover (src/cityStep.js `taken`), the desk back, with points from there.
  // "First drive": the lesson (src/lesson.js), stepped with the simulation and read through its one reader; a ride
  // continued has it where the device kept none ended. `prompted`: what its prompt or the strip says, which the desk's
  // chips and messages then leave out (src/chips.js, src/cabCommands.js)
  const touring = !!run && intro === 'ride' && game.onRun, chase0 = view.chase;
  if (touring) {
    view.chase = true; document.body.classList.add('chase');
    if (!backdrop) { S.strip.show({ line: run.trips[0].line, to: run.trips[0].to }); document.body.classList.add('watching'); game.prompted = new Set(['autopilot']); }
  }
  const lesson = run && intro === 'drive' && !backdrop && game.onRun && (!resume || !readWelcome()?.lesson) ? new mods.Lesson() : null;
  // (the lesson begins with the boarding done, the maintainer, 2026-12-21: those who waited at the first stop are
  // aboard and nobody else comes, so "Close the doors" shuts them on no one)
  if (lesson && !resume) {
    const st = game.stops[game.nextStop];
    if (st?.arrived && game.pax) {
      tram.passengers = game.pax.load(st.waiting || 0);
      Object.assign(st, { waiting: 0, boarders: 0, come: 0, comeRate: 0, nextCome: Infinity });
    }
  }
  const chaseWas = view.chase;
  game.trams = trams;
  game.bridgeEdges = objects?.bridgeEdges;
  if (quietDay) game.quietDay = { date: quietDay.date, tried: quietDay.tried };
  if (objects) game.pidBoards = objects.pid.placements;
  if (objects) Object.assign(objects.pid, { game, day: dayCtx?.day, date: lookDate });
  // (the timetable's hybrid T3s far off in five draws, #908; without them each draws itself at any distance)
  let farTrams = null;
  if (trams && GFX.farTrams && trams.vehicle === 't3h') try { farTrams = new FarTrams(world, trams.vehicle); } catch (e) { console.warn('the far trams drawn as their own models', e); }
  // (the nearer ones as instances too, their doors and gear moving: src/nearTrams.js)
  let nearTrams = null;
  if (trams && GFX.nearTrams && trams.vehicle === 't3h') try { nearTrams = new NearTrams(world, trams.vehicle, renderer); } catch (e) { console.warn('the near trams drawn as their own models', e); }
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
        traffic = cityTraffic({ scene: world, graph, ride, game, tiles, index: S.index, files, junctions, rand: rng(runSeed() ^ 0x1193), level, dealer, trams,
          laneChange: q.get('lanechange') === '1', compactQueue: q.get('compactqueue') === '1' });
        game.laneTurns = traffic.game.laneTurns; // (what the cars' lane changes for a turn came to, #1508)
        traffic.traffic.trafficScan = GFX.trafficScan;
        page.traffic = traffic.traffic; // (F8's overlay: the line game's traffic markers)
        mirror.hidden = [traffic.view.lights.group, traffic.view.pedLights.group]; // (the street's signals: those ahead alone, #908)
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
  // the light by the game's clock (#1557, src/daylight.js): the address's `light` (auto, day, night) over the menu's; a
  // seeded check, a performance test, a page a program drives and the menu's backdrop keep the day's, whose picture is
  // the page's without it
  const lightAsked = q.get('light') || (dayFixed ? 'day' : $('optLight').value);
  const daylight = weather && !backdrop && ['auto', 'night'].includes(lightAsked) ? new (await import('./daylight.js')).Daylight({
    mode: lightAsked, date: lookDate, sky: weather, objects, renderer, scene, camera, targets: [null, mirror.target] }) : null;
  await daylight?.start(clock0);
  gameRef.game = game;
  game.fonts = fontsMissing; // (our own faces that are not there: their text is in the system's, #1600)
  // the simulation's step and all it changes (#37): the page sends it commands (`send`) and hears its events (`hear`)
  const core = new CityStep({ ride, tram, game, lists, junctions, trams, traffic, guide, run, line, radio, cab: S.cab, events, clock: clock0, url: rideUrl, id, date: dayCtx?.day.date ?? null,
    touring, lesson, readLesson: mods?.readLesson ?? null, served: !!servedLine, // (the first rides', #1450)
    ways: () => (S.ways ??= new PlayerWays(graph, dayCtx.speeds.dir)), alternative: (rec, choice) => placement && dayCtx && alternative(rec, choice),
    keeps: !backdrop && !benchmark, taping: !!window.tape, // (window.tape: a test's, set before the ride begins)
    parts: P, now: () => performance.now() });
  const send = (name, ...args) => { core.send(name, ...args); core.take(); hear(); };
  audio.watchEquipment(tram.eq, true);
  // (the menu's "Autopilot from the start", as the line game's: on a run, the only ride the autopilot drives, #1312)
  // (not the lesson's ride: "First drive" is the player's from the start, whatever the box says, #1450)
  if (touring || (run && $('optAuto').checked && intro !== 'drive')) core.apply('pilot', [true]);
  // Tab: the switch ahead to its next leg, at once (the game's switch iron, X, needs the tram standing by the switch;
  // the radio sets a guided way's by itself; else a contact in the wire works as the pantograph passes under it,
  // src/cityStep.js contactAhead)
  // (set before the game's controls, and heard before them: off a run the ride has no autopilot, so its key is not
  // theirs to act on; a key sent to the window, as the touch buttons send theirs, is heard in the order the listeners
  // were set)
  // (the page hears them for the ride now, driveCity; none of them while the menu is over the page)
  const onTab = (e) => {
    if (!$('menu').classList.contains('hidden') || page.inspect.active) return; // (inspecting: its keys, src/input.js)
    // (a wait skipped: its key, T; any other but a modifier, F8 and F9 gives the tram back at ×1, and does its own)
    const act = actionOf(e.key);
    if (act === 'skipWait') { e.stopImmediatePropagation(); if (!e.repeat && !game.paused) send('skip'); return; }
    if (core.fast && !['Shift', 'Control', 'Alt', 'Meta'].includes(e.key) && act !== 'debug' && act !== 'report') send('unskip', 'taken');
    if (actionOf(e.key) === 'autopilot' && !game.onRun) { e.stopImmediatePropagation(); return; } // (on a run its controls turn it on, #1184)
    if (e.code !== 'Tab' && e.key !== 'Tab') return;
    if (e.target.closest?.('input, textarea, select')) return;
    e.preventDefault();
    if (!e.repeat && !game.paused) send('throw');
  };
  // the dev overlay (F8, `?debug`): the line game's markers from the city's files (src/cityOverlay.js, #1166)
  const overlay = createCityOverlay(scene, { ride, graph, tiles, objects, load, graphFile: files.graph, heights: files.heights,
    get lists() { return lists; }, get placement() { return placement; } });
  const poseOurMirror = (cam) => poseMirror(cam, model);
  const mirrorShown = () => !view.chase && view.mirrorOn;
  // the frogs the axles sound over: the route's facing and trailing switches and its crossings (src/rideLists.js)
  const track = () => { if (lists) audio.setTrack({ switches: lists.switches, trailing: lists.trackwork.trailing, crossings: lists.trackwork.crossings }, FROG); };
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
  track();
  blinks();
  // What the simulation's events have the page do, in their order (src/cityStep.js); `said`: the messages shown, five at
  // most, each for its time of the game's
  let said = [], verdict = null;
  const lasting = (aged) => said.filter((m) => aged - m.at < m.ttl);
  const HEARD = {
    sound: ({ e, o }) => audio.emit(e, o),
    voice: ({ call, args }) => audio.announcements?.[call](...args),
    contactor: ({ edge }) => audio.contactor(edge),
    message: (m) => { said = [...lasting(m.at), m].slice(-5); },
    // (what stands round the tram, looked for again: the switches' lamps, the track signs, the tram heads)
    look: ({ x, y }) => {
      P.begin('junctions');
      switchLamps?.look(x, y);
      trackSigns.look(x, y);
      if (junctions) lookHeads(x, y);
      P.end();
    },
    route: (r) => { if (r.posts) setPosts(); if (r.track) track(); if (r.turns) blinks(); },
    keep: ({ rec }) => S.keep(rec),
    trip: (e) => tripCard(e),
    offer: (e) => offerCard(e),
    offerOver: () => { if (S.ends.offShown) S.ends.trip(null); },
    end: (e) => endScreen(e),
    // ("Take a ride" taken over, #1450: the strip gone, the desk back, the points shown where there is a run to drive)
    taken: ({ ok }) => { S.strip?.show(null); document.body.classList.remove('watching'); if (ok) $('score').style.display = ''; },
    // (the lesson's prompt now; ended: kept on the device, src/welcome.js)
    lesson: ({ prompt, state, to }) => {
      S.lessonPrompt?.show(prompt);
      if (state === 'finished') S.lessonPrompt?.say('lesson.done', { to }, 10);
      if (state === 'finished' || state === 'skipped') keepLesson(state);
    },
    // (the ride goes on at the lower level and the device keeps the verdict: src/trafficAuto.js)
    level: ({ name }) => {
      level = name;
      keepVerdict(verdict);
      S.perfLog.meta.traffic = level; S.perfLog.meta.trafficAuto = { from: 'medium', at: Math.round(core.clock), ...verdict };
    },
  };
  const hear = () => {
    for (const e of core.drain()) HEARD[e.type](e);
    const a = core.stopAhead(), voice = a && audio.announcements;
    if (voice) { voice.approach(a.i, a.m, a.at); if (a.next >= 0) voice.preload(a.next); }
    if (S.ends.tripShown && tram.v > 0.5) S.ends.trip(null); // (a trip's card, until the tram moves off, #1261)
  };
  hud.said = () => (said = lasting(core.aged));
  // what the page alone knows and a step asks, sent before the steps where it changed: the menu's controls, a gamepad,
  // the end screen, the menu or the feedback form up, the offer's card closed
  const tell = () => {
    controls.tell();
    if (pad.active !== S.cab.padOn) send('pad', pad.active);
    const busy = !!S.ends.shown || !$('menu').classList.contains('hidden') || !!page.reporter?.isOpen;
    if (busy !== core.busy) send('busy', busy);
    if (S.ends.offShown !== core.offered) send('offered', S.ends.offShown);
  };
  hear(); // (what the ride's making said: the announcements to fetch, what stands round the start)

  // the contact wire's height over the rail above our collector, as the held tiles' tracks carry it (lower under a
  // structure, where the tiles hang the wire too: src/tileOverhead.js, #71); the normal height where no held tile has it
  const wireOver = (s) => {
    const [edge, off] = ride._on(s - PANTO_FROM_FRONT);
    return objects?.wireAt(edge, off) ?? CONTACT_WIRE;
  };
  // our tram's model at `s` (where it is drawn: the frame's drawnS, below)
  let headsOn = 0; // (our headlights: 0 off, 1 dipped, 2 full, for their light on the street after dark)
  const pose = (s = ride.s) => {
    placeConsist(model, s, (q) => ride.at(q));
    const lights = tramLights(tram, lamps);
    headsOn = lights.highBeam ? 2 : lights.head ? 1 : 0;
    if (core.pilot) lamps.indicate = indicating(lamps.turns, lamps.kerb, s, tram.v, lights.braking); // (src/main.js placeTram)
    setNextStop(model, game.stops[game.nextStop]?.name ?? null);
    poseT3(model, { doors: game.otherDoorsOpenness, front: game.frontDoorOpenness, ...lights,
      collector: wireOver(s) - RAIL_TOP, indicate: lamps.indicate, clock: game.clock });
    // the indicators' relay ticks in the cab as they go on and off (src/main.js placeTram)
    const sig = signalsAt(lamps.indicate, game.clock), lit = sig.left || sig.right;
    if (lamps.indicate && lit !== lamps.lit) audio.emit(lit ? 'indicator.tick' : 'indicator.tock');
    lamps.lit = lit;
    switchLamps?.update(game.clock, game.speedNumbers());
    trackSigns.update(game, ride, lists, overlay.on);
  };
  // (#1261) a trip done: its card, until the tram moves off
  const tripCard = (e) => {
    // (a run whose chain the day's timetable leaves to rule 2's guess: its next trip may not be the tram's, #1299)
    const guessed = run?.run && dayCtx && provisional(dayCtx.day).provisional && (run.run.stitched?.length ?? run.run.stitches ?? 0) > 0;
    S.ends.trip({ title: t('res.tripDone', { k: e.k + 1, n: e.n }),
      sub: (e.line !== null ? `${e.line} → ${e.head}` : '') + (guessed && e.k + 1 < e.n ? ` · ${t('res.nextGuessed')}` : ''),
      score: e.score, total: e.total, log: e.log, penalties: e.penalties,
      buttons: [{ label: t('res.nextTrip'), on: () => S.ends.trip(null) }, { label: t('pause.menu'), on: S.toMenu }] });
  };
  // the ways back to a run's route after a wrong switch, as the simulation found them (src/cityStep.js _offerWays): each a
  // button; a choice goes back to it by its place in the list, but for another ride begun
  const offerCard = (e) => {
    const km = (m) => (m / 1000).toFixed(1), long = (c, way) => (c.far ? t('off.long', { way }) : way);
    const label = {
      platform: (c) => t('off.platform', { stop: c.stop, m: Math.round(c.m), pts: OTHER_PLATFORM }),
      next: (c) => long(c, t('off.next', { stop: c.stop, km: km(c.length) })),
      shortest: (c) => long(c, t('off.shortest', { stop: c.stop, km: km(c.length), n: c.n })),
      triangle: () => t('off.triangle'), reverse: () => t('off.reverse'), back: (c) => t('off.back', { stop: c.stop }), restart: () => t('off.restart'), end: () => t('off.end'),
    };
    const does = { back: (c) => S.back(c.rec), restart: () => S.again() };
    S.ends.offer({ title: t('off.title', { stop: e.stop }), sub: t('off.sub'),
      note: e.none ? (e.none.fork ? t('off.noForward') : t('off.none', { why: t(`guide.why.${e.none.why}`) })) : null,
      buttons: e.choices.map((c, i) => ({ label: label[c.kind](c), on: does[c.kind] ? () => does[c.kind](c) : () => send('way', i) })) });
  };
  // the run's end or a derailment: the end screen, the ride paused behind it
  const endScreen = (e) => {
    const E = S.ends, go = () => { E.hide(); send('pause', false); };
    const buttons = [e.kind === 'derailed' ? { label: t('res.rerail'), on: () => { send('rerail'); go(); } } : { label: t('res.rideOn'), on: go }];
    if (S.canAgain()) buttons.push({ label: t('res.again'), on: () => S.again() });
    buttons.push({ label: t('pause.menu'), on: S.toMenu });
    const title = e.kind === 'derailed' ? t('res.derailedRide') : e.kind === 'left' ? t('res.leftRoute', { stop: e.at }) : t('res.runEnd');
    const sub = [e.kind !== 'left' ? e.at : null, clockOf(e.clock).slice(0, 5), e.kind === 'end' && e.endAt ? t('run.stubEnd', { at: e.endAt }) : null];
    // (the offer of a performance report of the ride, as a shift's end offers it, src/perfTest.js offerPerf, #1225)
    const extra = document.createElement('div');
    extra.className = 'sub';
    offerPerf(extra, S.perfLog, 'city', S.perfReport);
    E.show({ kind: e.kind, line: e.line, title, sub: sub.filter(Boolean).join(' · '), score: e.score, log: e.log, penalties: e.penalties, buttons, extra });
  };
  // the ride's state for a note (src/report.js, #1261): the route or the run and its trip now, the tram on the graph
  const facts = () => {
    const [x, y, z] = ride.at(ride.s), p = ride.route.pieces[ride.place.i], L = ride.line, r = (v, k = 1) => Math.round(v * k) / k;
    const tr = run && L ? tripAt(L.rec, ride.s - L.s0) : null;
    return {
      line: 'city', route: L ? L.rec.shape : null, following: ride.following, left: ride.left?.why ?? null,
      lookDay: lookDate, run: run ? { trip: tripId, date: dayCtx?.day.date ?? null, quiet: quietDay && { date: quietDay.date, tried: quietDay.tried }, number: run.run ? `${run.run.group}/${run.run.number}` : null, why: run.why,
        now: tr ? { id: tr.id, line: tr.line, k: L.rec.trips.indexOf(tr) + 1, of: L.rec.trips.length } : null } : null,
      from: platform?.id ?? null, to: toName || null, nextStop: game.stops[game.nextStop]?.name ?? null, clock: clockOf(game.clock),
      weather: look, rail: String(game.rail), light: daylight ? lightAsked : 'day', score: run ? r(game.score) : null, derailed: game.derailed, ended: game.ended?.why ?? null, mode: core.pilot ? 'autopilot' : 'driving',
      tram: { s: r(ride.s, 10), kmh: r(tram.v * 3.6, 10), notch: tram.notch, a: r(tram.a, 100), edge: ride.place.edge, off: r(ride.place.off ?? 0, 10),
        dir: p?.dir ?? null, x: r(x, 10), y: r(y, 10), z: r(z, 100) },
    };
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
  const guideSub = (guide) => (guide.arrived ? t('guide.why.same') : !guide.way ? t(`guide.why.${guide.why}`)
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
    if (!L && core.guide) showTrip(core.guide.name, null, guideSub(core.guide));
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
  S.perfLog.reset({ line: 'city', weather: look, rail: String(game.rail), light: daylight ? lightAsked : 'day', model: model.userData.vehicle ?? null, run: tripId ?? null, route: line ? line.shape : null, from: platform?.id ?? null,
    trams: !!trams, traffic: traffic ? level : 'off', controls: mode });
  // (a ride after the first: the ground round its start streamed in while the loading screen counts it, as Start's in
  // the line game, src/main.js)
  await tiles.settle([[x0, y0]], FIRST, S.first ? null : (done, total) => load.wait(t('load.ground'), done / total), scene.fog.far);
  // and the objects of those tiles, the buildings, trees and the wire with them: the screen closed on the bare ground
  // before, and they came in over the first seconds of the ride (#1315)
  if (objects) await objectsIn(objects, S.first ? null : (done, total) => load.wait(t('load.objects'), done / total));
  tiles.trim = true;
  hear();
  pose();
  // (the camera at the tram before the first frame: from the frame's origin it trailed in over a second, and the
  // tiles' window loaded what lies round the origin first)
  view.orbit.drag = 0.5;
  poseCamera(camera, view, { model, s: ride.s, tram, route: ride, profile: ride, dt: 0, t: 0 });
  // (every program of the world compiled behind the loading screen, the hidden and the unseen objects' and the mirror's
  // too: each compiled in the frame its material first showed in, 11 to 41 ms of it at half this processor's rate, #908;
  // the samples: the walkers' and the tiles' that are not in the scene yet)
  const compiled = performance.now(), samples = new THREE.Group();
  for (const m of [...(await objects?.samples() ?? []), ...(people?.samples() ?? [])]) samples.add(m);
  const board = await objects?.pidSample();
  if (board) samples.add(board);
  if (daylight) daylight.samples = samples;
  await compileAhead(renderer, scene, camera, 5000, [null, mirror.target], samples);
  S.compiledAhead = { ms: Math.round(performance.now() - compiled), programs: renderer.info.programs.length };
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
  let then = performance.now(), hudTimer = 0, live = true, lastDraw = -Infinity, inMenu = null;
  // Where our tram is drawn (#1267; src/main.js drawnS, #722): between its place before the frame's last step (`sWas`, on
  // the route as it was made then) and after it, by the time owed since that step. A frame takes 0, 1 or 2 steps at a
  // rate other than 60 Hz; drawn where the steps leave it, the tram moved unevenly from frame to frame, and against the
  // outside view's eased camera it jittered by up to a step's way (0.23 m at 50 km/h). None across a jump over 5 m, a
  // remade route, inspect's steps or a skipped wait (their steps are their own). `between()`: how far, 0 to 1.
  const between = () => (page.inspect.active ? 1 : core.between());
  const drawnS = () => { const u = between(); return u < 1 ? core.sWas + (ride.s - core.sWas) * u : ride.s; };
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
    if (core.guide) head += guideText(core.guide);
    if (greasing && trams) head += `${greasing.status(trams.fleet, trams.t ?? core.time, trams.near).text}\n`;
    // (a facing switch's contact in the wire ahead: what the pantograph under it does, #1057)
    const n = ride.nextSwitch(), c = core.contactAhead();
    const under = c && n && Math.abs(c.s - n.s) < 1 ? `switch in ${n.dist.toFixed(0)} m, its contact in ${Math.max(0, c.contact - (ride.s - PANTO_FROM_FRONT)).toFixed(0)} m (under it drawing current: diverging, coasting: straight)\n` : '';
    // (the clock is the top bar's, the game's: the timetable's the trams run by)
    const clockText = trams ? `${trams.count} trams on the way, ${trams.near.size} near\n${overlay.on ? trams.types?.text(camera.position) ?? '' : ''}` : '';
    // (F8: the next signal's controller, its stage and calls)
    const sg = overlay.on && junctions ? game.signals.find((x) => x.s > ride.s) : null;
    const sigText = sg ? `signal in ${(sg.s - ride.s).toFixed(0)} m: ${junctions.describe(sg.jn)}\n` : '';
    // (F8: a ride by its platforms: the day its trams are of, and those passed over, #1665)
    const qd = overlay.on ? game.quietDay : null, over = qd?.tried.filter((x) => x.date !== qd.date);
    if (qd) head += `the trams of ${qd.date ?? dayCtx.day.date}${over.length ? `; passed over: ${over.map((x) => `${x.date}, no tram at ${x.without.join(', ')}`).join('; ')}` : ''}\n`;
    const lt = overlay.on ? game.laneTurns : null, lanes = lt ? `${turnsText(lt)}\n` : ''; // (F8: `&lanechange=1`, #1508)
    return `${head}${clockText}${sigText}${lanes}${under}${t('ride.edge', { e: ride.place.edge })}${ride.end - ride.s < 400 ? ` · ${t('ride.end', { d: (ride.end - ride.s).toFixed(0) })}` : ''}`;
  };
  // the guide's lines: the end stop and how far, the next switch on the way and whether it lies so
  const guideText = (guide) => {
    if (guide.arrived) return `${t('guide.at', { to: guide.name })}\n`;
    if (!guide.way) return `${t('guide.none', { to: guide.name, why: t(`guide.why.${guide.why}`) })}\n`;
    let s = `${t('guide.to', { to: guide.name, km: (guide.left / 1000).toFixed(2) })}\n`;
    const sw = game.nextSwitch();
    if (sw && sw.need >= 0 && sw.s - ride.s < 400) {
      const side = t(`dirShort.${sw.sideNeed}`), ok = sw.need === sw.set;
      const how = ok ? t('guide.lies') : radio ? t('guide.radio') : core.contactAhead() && game.nextContact() ? t(game.nextContact().required === 'diverging' ? 'guide.byPower' : 'guide.byCoast') : t('guide.throw');
      s += `${t('guide.switch', { d: Math.round(sw.s - ride.s), side })}: ${how}\n`;
    }
    return s;
  };
  const frame = (now) => {
    if (!live || graphics.lost !== null) return; // (the ride stopped: the next one's frames go on; no graphics: none do)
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
    if (core.fast && (api.paused || game.paused || menuOn || insp)) send('unskip');
    keepAwake(!game.paused && !menuOn && !S.ends.shown && !(insp && page.inspect.paused)); // (a ride that runs: src/awake.js)
    audio.setActive(!game.paused && !menuOn && !core.fast && !(insp && page.inspect.paused)); // (no sound while a wait is skipped)
    if (!api.paused && !game.paused && !menuOn && insp) {
      tell();
      core.steps(page.inspect.steps(dt));
      hear();
    } else if (!api.paused && !game.paused && !menuOn) {
      const t0 = performance.now();
      P.begin('ride'); // (the steps' own work round the game's, the trams' and the junctions', and what their events do)
      tell();
      simmed = core.advance(dt);
      hear();
      P.end();
      simMs = performance.now() - t0;
    }
    const { fast, clock } = core;
    // (the skip's button: offered where a wait may be skipped, its pace and the time left while it runs)
    const ws = fast ? game.stops[game.nextStop] : menuOn || backdrop || insp ? null : waitFor(game, ride);
    S.skipBtn.show(fast ? t('skip.on', { pace: Math.round(fast.pace), left: mmss(ws.sched - game.clock) })
      : ws ? t('skip.offer', { left: mmss(ws.sched - game.clock) }) : null, !!fast);
    core.settle();
    hear();
    if (touring && !core.taken && view.chase !== chaseWas) S.strip?.done('view'); // (the view changed: the strip's first thing tried)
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
    objects?.sight(camera, view.chase && !insp ? model : null);
    // Cars beside the doors and people on the steps need the same two views for detail and culling.
    const rear = mirrorShown() && !insp ? (poseOurMirror(mirror.camera), mirror.camera) : null;
    P.end();
    if (traffic) { P.begin('cars'); cars?.sync(camera, traffic.view, traffic.gameView, rear, renderer.domElement.height, mirror.target.height, daylight?.dusk); P.end(); }
    // (the timetable's trams' small parts by their size on screen, the set's nearer end: src/t3simple.js detailSimple, #705)
    if (trams) {
      P.begin('trams pose');
      const k = renderer.domElement.height / (2 * Math.tan(camera.fov * Math.PI / 360)), c = camera.position;
      // In the cab the cameras are a few metres apart. Protect both with the larger pixel scale.
      const rearK = farTrams && mirrorShown() && !insp ? mirror.target.height / (2 * Math.tan(mirror.camera.fov * Math.PI / 360)) : 0;
      for (const n of trams.near.values()) {
        const cars = n.model.userData.cars, a = cars[0].position, b = cars[cars.length - 1].position;
        const distance = Math.min(Math.hypot(a.x - c.x, a.z - c.z), Math.hypot(b.x - c.x, b.z - c.z));
        const px = Math.max(k, rearK) / Math.max(1, distance - CAR_PITCH / 2);
        if (farTrams) { trams.far(n, farTrams.wants(n, px)); if (n.far) continue; }
        if (nearTrams?.take(n)) continue;
        setConsistDetail(n.model, k / Math.max(1, distance));
      }
      farTrams?.sync(trams.near.values(), camera, k, rear, rearK);
      nearTrams?.sync(camera, rear, model); // (ours in the mirror's picture as one of them)
      trams.types?.night(daylight?.lit ?? 0);
      trams.types?.sync(camera, k);
      P.end();
    }
    if (view.chase || insp) hud.panel.setLook(0);
    else {
      P.begin('cab');
      cabFrame.draw(camera, model.userData.cars[0], leadFront(model), game.frontDoorOpenness, mirrorShown() ? $('mirror') : null);
      hud.panel.setLook(view.look, lookMax(camera));
      P.end();
    }
    P.begin('weather'); daylight?.update(game.clock); weather?.update(dt, now / 1000); P.end();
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
    daylight?.beam(model.userData.cars[0], leadFront(model), headsOn);
    draw(); // (the tiles' objects: src/cityMain.js, its part named there)
    // (the scene's matrices updated here, as the render would at its start, to name their time apart: #1225)
    // (driving frames only, as the line game's: not behind the menu or a pause, inspecting or skipping a wait; the
    // performance test's stretches after its minute in their own logs or none. Their GPU times so, #1225 step 6)
    const test = S.perfTest, from = performance.now(), driving = !menuOn && !game.paused && !insp && !fast && !api.paused;
    S.gpu.frame(driving ? test.log(S.perfLog) : null, !test.test);
    P.begin('matrices'); scene.updateMatrixWorld(); P.end();
    scene.matrixWorldAutoUpdate = false;
    if (sky?.on) { S.gpu.pass('landmarks'); P.begin('landmarks'); sky.draw(); P.end(); }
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
      if (v) { verdict = v; send('level', v.level); }
    }
    if (mirrorShown() && !insp) {
      const m0 = performance.now();
      P.begin('mirror'); S.gpu.pass('mirror'); farTrams?.mirrored(true); nearTrams?.mirrored(true);
      mirror.draw(now, !game.paused, poseOurMirror, model); farTrams?.mirrored(false); nearTrams?.mirrored(false); S.gpu.end(mirror.drew); P.end();
      const ms = performance.now() - m0;
      drawMs += ms;
      logged?.mirror(mirror.drew, ms);
    }
    if (test.test) test.step(now);
    if (logged) logged.spent(performance.now() - began, simMs, drawMs, P);
  };
  // (for the page's test and the console: the ride, its tram, and steps of the simulation without the frames' clock)
  // (`paused`: the frames step nothing, a test steps; the player's pause is game.paused)
  const api = { get taken() { return core.taken; }, get lesson() { return core.lesson; }, skipLesson: () => send('skipLesson'), ride, tram, model, view, opened, lists, posts, trams, junctions, traffic, crowd, people, get heads() { return heads; }, switchLamps, trackSigns, lookDay: lookDate, daylight, worked: core.worked, core, get contacts() { return core.contacts; }, set contacts(v) { core.contacts = v; }, game, hud, audio, controls, lamps, mirror, pad, touch, guide, platform, overlay, paused: false,
    get time() { return core.time; }, set time(v) { core.time = v; game.clock = v; },
    // (what the menu's traffic level became: asked, the level now, why, and the judge's last window and verdict)
    get trafficAuto() { return { asked: levelAsked, level: traffic ? level : 'off', why: auto?.why ?? 'chosen', seen: judge?.seen ?? null, verdict: judge?.verdict ?? null }; },
    // (the next signal's controller: the program it runs, its phase, and with `core=1` every group's wait and what was
    // assumed, src/cityJunctions.js report, #33; null past the last)
    get signal() { const sg = junctions && game.signals.find((x) => x.s > ride.s); return sg ? { in: sg.s - ride.s, ...junctions.report(sg.jn) } : null; },
    // (the season's greasing car: whether it is out, where and what is next, or null outside the season, #1554)
    get greasing() { return greasing && trams ? greasing.status(trams.fleet, trams.t ?? core.time, trams.near) : null; },
    // (the timetable's trams drawn together, or null: src/farTrams.js, src/nearTrams.js, #908)
    farTrams, nearTrams,
    get pilot() { return core.pilot; }, set pilot(v) { core.pilot = v; game.autopilot = !!v; },
    step: (h, n = 1) => { for (let i = 0; i < n; i++) { tell(); core.tick(h); hear(); } core.sWas = null; pose(); trams?.pose(); poseDriver(); }, // (drawn where they stop)
    skip: () => send('skip'), get fast() { return core.fast; } };
  // The ride ended (the next begins): its frames, the F8 overlay, the timetable's trams and our tram off the graph
  // (their requests of the switches let go: the switches stay as they lie), what it stood in the world
  const stop = () => {
    live = false;
    keepAwake(false);
    if (page.inspect.active) page.inspect.toggle(false);
    audio.setActive(false);
    hud.releaseRide();
    box.classList.add('hidden');
    $('mirror').classList.add('hidden');
    document.body.classList.remove('shift');
    core.fast = null;
    core.close();
    hud.said = null;
    S.skipBtn.show(null);
    S.strip?.show(null);
    S.lessonPrompt?.show(null);
    document.body.classList.remove('watching');
    // ("Take a ride" only watched: the view the player had before it is back for the next ride)
    if (touring && !core.taken && view.chase && !chase0) { view.chase = false; document.body.classList.remove('chase'); }
    // (the lesson's simple controls: the menu's own choice back, unless the player has picked one there since)
    if (lessonRide && controlsWas !== mode && $('optControls').value === mode) $('optControls').value = controlsWas;
    if (overlay.on) overlay.toggle();
    trams?.clear();
    daylight?.stop();
    farTrams?.dispose();
    nearTrams?.dispose();
    tiles.cancelLater(ride);
    traffic?.dispose();
    page.traffic = null;
    mirror.hidden = [];
    cars?.sync(camera, null, null);
    ride.place._release(true);
    ride.place.unlock();
    // (the figures off our cars, the walkers and the crowds gone with the ride)
    if (crowd) { people.detach(model); crowd.dispose(); }
    people?.sync(camera, null, null);
    for (const root of [model, posts, headGroup, driver, switchLamps?.group, trackSigns.group, trackSigns.diag]) { // (diag: in no group while F8's overlay is off)
      if (!root) continue;
      root.removeFromParent();
      disposeModel(root);
    }
    if (objects?.pid.game === game) Object.assign(objects.pid, { game: null, day: null });
    if (window.ride === api) window.ride = null;
  };
  core.begun();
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
  S.set({ ride, tram, game, overlay, api, stop, key: onTab, facts, guest: !!(run && intro), record: () => core.record(), skip: () => send('skip'), core, send, id, ids: [id, ...(resume?.ids ?? [])], url: rideUrl, backdrop, benchmark, model, inspectTrack });
  if (params.has('inspect') && !backdrop && !page.inspect.active) page.inspect.toggle(true); // (`?inspect`: begun in it)
  if (!backdrop && audio.tellLate()) send('say', t('msg.soundsLate'), 'info', 7);
  window.ride = api;
  requestAnimationFrame(frame);
}

const clockOf = (t) => [Math.floor(t / 3600), Math.floor(t / 60) % 60, Math.floor(t) % 60].map((v) => String(v).padStart(2, '0')).join(':');

// The timetables a day may be read from: the player's kept ones, the game's own (data/tram.gtfs.zip, with its days and its
// bytes, a copy: the worker takes the one it is given, and the loader keeps the file for the page's next day, #1202), the
// host's archive and its pack (#1201, #1210)
async function timetablesHere(load) {
  const r = await load.get('data/tram.gtfs.zip');
  if (!r.ok) throw new Error(`data/tram.gtfs.zip: ${r.status}`);
  const buffer = (await r.arrayBuffer()).slice(0), game = { ...(await feedDays(buffer)), buffer }, kept = await listTimetables().catch(() => []);
  const { versions: archive, pack } = await archiveIndex();
  return { game, kept, archive, pack };
}

// The day's timetable over the graph: the files the runs are planned with and the day's vehicle runs. `date`
// (YYYY-MM-DD, the address's `day`) read from the timetable the menu would read it from (the player's kept ones and
// the game's, src/timetables.js dayTimetable); without one, the game's (data/tram.gtfs.zip) on its first day.
async function readDay(load, graph, date) {
  const get = async (u) => { const r = await load.get(u); if (!r.ok) throw new Error(`${u}: ${r.status}`); return r; };
  const [rs, sp, tr, dp, st, lm] = await Promise.all(['data/city.routes.json', 'data/city.speeds.json', 'data/truth.json',
    'data/city.depots.json', 'data/city.stops.json', 'data/city.limits.json'].map(get));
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
  let buffer = null, on = null, layouts = [], standIn = null;
  if (!date) buffer = (await (await get('data/tram.gtfs.zip')).arrayBuffer()).slice(0);
  else {
    // (the archive's too, and the run order the day borrows, as the menu reads it: src/timetables.js, #1201)
    const { game, kept, archive, pack } = await timetablesHere(load);
    const { pick, date: d } = dayTimetable(kept, game, date, archive, pack);
    buffer = pick && pick !== game ? await timetableBuffer(pick, game) : game.buffer;
    on = d;
    if (d !== date) console.warn(`free ride: no timetable covers ${date}; ${d} read instead`);
    // (the day read for a date none covers, where today is one: src/season.js lookDay)
    const now = pragueToday(), its = dayTimetable(kept, game, now, archive, pack).date;
    if (its !== now) standIn = its;
    if (d && !pick?.pack) layouts = await layoutsFor(d, archive, kept);
  }
  const day = await readRuns(buffer, { ...truth.vehicleRuns, track: depots.stops }, on, { calls: true, ids: true, shapes: true, layouts, boardStops: Object.keys(truth.pidBoards ?? {}) });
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
  const rr = await patient('data/city.rests.json').catch(() => ({ ok: false, status: 'unreachable' }));  // (optional: not the loader's bar)
  if (rr.ok) {
    rests = rr.json();
    if (rests.graph !== graph.build) { console.warn(`free ride: data/city.rests.json is of graph build ${rests.graph}: the trams wait at the first stops`); rests = null; }
  } else console.warn(`free ride: no data/city.rests.json (${rr.status}): the trams wait at the first stops`);
  return { routes: { ...routes, routes: own.routes }, speeds, truth, depots, stops, day, standIn, rests, limits, network: routes, ways: new Ways(graph, speeds.dir, places) };
}

// The season's greasing car on its own run sheet (#1554), of the day the ride's look follows (`look`, src/season.js
// lookDay), or null outside the season: its run, its sheet and its model are fetched on such a day alone. It is a tram
// among the day's, so the fleet planned with it is kept with it, apart from the day's own (dayFleet): a ride of
// fixed days (rideCity `dayFixed`) has the day's own fleet whatever ride went before it on the page, and an ordinary one
// after it the greasing car's.
async function greasingOf(ctx, look, graph) {
  if (!christmasSeason(look)) return null;
  if (ctx.greasing?.date === look) return ctx.greasing;
  try {
    const { greasingCar } = await import('./greasingCar.js');
    const g = await greasingCar({ graph, routes: ctx.network, dir: ctx.speeds.dir, limits: ctx.limits, names: ctx.stops.stops, date: look });
    if (g.sheet) g.make = (await import('./greasingCarModel.js')).makeGreasingCar;
    return (ctx.greasing = g);
  } catch (e) { console.warn('free ride: no Christmas greasing car:', e); return null; }
}

// the day's vehicles over the graph (src/cityRuns.js), planned once a day with the player's among them (#1247: its run
// takes its vehicle's turns, and the others plan their tracks with it there; planned again for the player's vehicle,
// `ours` by its first trip, where the plan gave that one a spare track or one not its line's by a fact: Fleet's `ours`, #1017, #1608)
function dayFleet(ctx, greasing, ours = null) {
  const G = greasing?.make ? greasing : null, kept = G ?? ctx;
  const other = (F) => F.vehicles.some((v) => v.trips[0].id === ours && F.plan(v)?.some((m) => m.spare || m.whose?.by === 'fact' && !m.whose.own));
  if (kept.fleet && (!ours || kept.fleet.ours === ours || !other(kept.fleet))) return kept.fleet;
  if (!kept.fleet && ours) { dayFleet(ctx, G); return dayFleet(ctx, G, ours); }
  const { routes, truth, day, rests, ways, limits } = ctx;
  // (the limits: the trams drive at the track's and wait at the stops for their departures, #1195)
  const fleet = new Fleet(ways, G ? routes.routes.concat(G.routes) : routes.routes, day, { rests, single: truth.singleCars, limits, ours, works: G && { ...G.vehicle(), make: G.make } });
  const t0 = performance.now(), w = fleet.restStats().all;
  console.log(`free ride: ${fleet.vehicles.length} vehicles of ${day.date}'s timetable (read in ${day.ms} ms, planned in ${Math.round(performance.now() - t0)} ms); ` +
    `${w.stands} waits on the termini's tracks: ${w.preferred} on their line's, ${w.moved} moved to another, ${w.held} held behind one leaving later ` +
    `(${Math.round(w.heldS / 60)} min), ${w.over} stopped short behind a queue past the track (${w.short} on another), ${w.plain} at the first stop`);
  return (kept.fleet = fleet);
}

// the near ones of the day's vehicles driven (src/cityTrams.js); `mine`: the player's run (its vehicles are the
// player's tram, not among these)
function timetableTrams(ctx, graph, ride, world, length, mine = null, { look = ctx.day.date, greasing = null, ...opts } = {}) {
  const fleet = dayFleet(ctx, greasing), ids = new Set(mine ? mine.vehicles.map((v) => v.trips[0]) : []);
  const skip = new Set(fleet.vehicles.filter((v) => ids.has(v.trips[0].id)));
  const trams = new CityTrams(fleet, graph, (e, off) => ride._z(e, off), world, length, { ...opts, skip });
  // (from the first Sunday of Advent to 6 January a few of the day's trams wear strings of lights, #1547: their module
  // is fetched on such a day alone, and only draws. `look`: the day the ride's look follows, src/season.js lookDay:
  // the day picked, else today's; a seeded ride's is the timetable's)
  if (christmasSeason(look)) {
    import('./christmasTram.js').then((m) => {
      trams.wear(m.festive(fleet.vehicles.filter((v) => !skip.has(v) && !v.works), look));
      console.log(`free ride: Christmas trams of ${look}${look === ctx.day.date ? '' : ` (the timetable's day is ${ctx.day.date})`}: ${trams.festive.runs.join(', ')} (#1547)`);
    }).catch((e) => console.warn('free ride: no Christmas trams:', e));
  }
  return trams;
}
