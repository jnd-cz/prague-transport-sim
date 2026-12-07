// SPDX-License-Identifier: AGPL-3.0-or-later
// The free ride's page (#715, #32 "Next, on this"): `?line=city` without `review`, `&at=x,y` for where it starts (the
// edge nearest to it; the city frame's origin without). The player's tram stands on the city's track graph
// (src/freeRide.js), the ground's tiles stream round it, and at each switch it takes the leg the switch lies in:
// Tab throws the next one faced. The tram is the game's own (src/tram.js), its model the built-in car, and its cab
// the line game's (#1123), by the game's own modules: the cab's frame and the mirror (src/cabframe.js, src/mirror.js),
// the desk and the overlays (src/hud.js), the controls in both modes with the touch buttons and the gamepad
// (src/input.js, src/touch.js, src/gamepad.js) and the sound (src/audio.js: the built-in sounds, the frogs of the
// route's switches and crossings). What those read of a shift's game the ride gives them (src/rideGame.js). Along its
// route stand the city's stops and tram signals, and the desk shows the speed the track allows (src/rideLists.js).
// No traffic, passengers or timetable yet, and no signal shows an aspect: no junction controller runs here (#33).
// The address: `&controls=advanced` (or `arcade`) and `&assist=0` over what the menu kept on this device.
import * as THREE from 'three';
import { Tram } from './tram.js';
import { makeT3, placeConsist, poseT3, makeStopSign, makeTramSignal, CONTACT_WIRE, RAIL_TOP } from './models.js';
import { RideLists } from './rideLists.js';
import { speedFacts, FROG } from './speedRules.js';
import { makeView, poseCamera, poseMirror, leadFront, lookMax } from './cameras.js';
import { FreeRide, nearestEdge } from './freeRide.js';
import { RideGame } from './rideGame.js';
import { Hud } from './hud.js';
import { TramAudio } from './audio.js';
import { Controls } from './input.js';
import { TouchControls } from './touch.js';
import { Gamepad } from './gamepad.js';
import { CabFrame } from './cabframe.js';
import { Mirror } from './mirror.js';
import { signalsAt } from './lamps.js';
import { keptValue } from './menu.js';
import { actionOf } from './keys.js';
import { t } from './i18n.js';

const STEP = 1 / 60;  // s: the simulation's step
const FIRST = 250;    // m round the tram held before the page opens (tiles of 500 m: four at most)
const $ = (id) => document.getElementById(id);

// the ride's own line over the desk: the graph's edge under the tram, the track's end
function panel() {
  const d = document.createElement('div');
  d.id = 'rideBox';
  d.style.cssText = 'position:fixed;left:12px;bottom:calc(var(--dashH) + 46px);z-index:5;padding:4px 10px;border-radius:8px;background:rgba(20,22,26,.82);'
    + 'color:#e8eaee;font:12px/1.5 system-ui,sans-serif;pointer-events:none;white-space:pre';
  document.body.appendChild(d);
  return d;
}

// `at`: [x, y] or null; `ground`: src/cityMain.js cityGround; `tick(now)`: the tiles' and landmarks' frame
export async function driveCity({ load, scene, camera, renderer, world, tiles, graph, tracks, step, at, dir = 0, draw }) {
  const tram = new Tram(1);
  const start = nearestEdge(graph, at ? at[0] : 0, at ? at[1] : 0);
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
  let way = dir === 1 || dir === -1 ? dir : drive ? drive.dir[start.edge] || 1 : 0;
  if (!way) {
    try {
      const rr = await load.get('data/city.routes.json');
      if (rr.ok) for (const r of (await rr.json()).routes) for (const e of r.edges) if (e[0] === start.edge) way += e[1] * (r.trips || 1);
    } catch (e) { console.warn('free ride: the routes not read, the start runs from its edge\'s first node on', e); }
    way = way < 0 ? -1 : 1;
  }
  const ride = new FreeRide(graph, tracks, step, { ...start, dir: way }, tram.length, drive);
  tram.place = ride.place;
  // the controls and the helpers as the menu kept them on this device, or as the address says
  const params = new URLSearchParams(location.search);
  const mode = (params.get('controls') || keptValue('optControls')) === 'advanced' ? 'advanced' : 'arcade';
  tram.eq.mode = mode;
  $('optControls').value = mode; // (src/input.js controlMode reads the menu's)
  const assist = params.has('assist') ? params.get('assist') !== '0' : keptValue('optAssist') !== false;
  const model = makeT3({ line: '', cars: 1 });
  world.add(model);
  const view = makeView();
  const box = panel();
  // what stands along the route (src/rideLists.js), where the build's placement and the facts are there
  let lists = null;
  try {
    const [pl, tr] = await Promise.all([load.get('data/city.placement.json'), load.get('data/truth.json')]);
    if (pl.ok && tr.ok) lists = new RideLists(ride, await pl.json(), speedFacts(await tr.json()));
  } catch (e) { console.warn('free ride: the stops, signals and limits not read', e); }
  const posts = new THREE.Group();
  world.add(posts);
  // a stop's post where the front stops, a signal's head at its stop line, on the track's right
  const stand = (obj, s, lateral, lift) => {
    const o = ride.offset(s, lateral);
    obj.position.set(o.x, o.z + lift, -o.y);
    obj.rotation.y = Math.atan2(-o.hx, o.hy);
    posts.add(obj);
  };
  const setPosts = () => {
    posts.clear();
    for (const st of lists.stops) stand(makeStopSign(st.name, st.request, [], null), st.target, st.signOff ?? (st.side === 'left' ? 2.3 : -2.3), 0.18);
    for (const g of lists.signals) stand(makeTramSignal(), g.s, -2.4, 0);
  };
  if (lists) setPosts();

  // ---------------------------------------------------------------- the game's cab round the ride (#1123)
  const audio = new TramAudio();
  const lamps = { indicate: null, high: false, held: false, lit: false, turns: [], kerb: [] };
  const game = new RideGame({ ride, lists, tram, audio, lamps, tracks, opts: { assist } });
  const hud = new Hud();
  hud.panel.foldKey = false; // (Tab is the ride's switch key)
  const page = {
    game, tram, traffic: null, run: { gameView: null }, pilot: null,
    reporter: { isOpen: false, open() {} }, inspect: { active: false, key() { return false; }, toggle() {} },
  };
  // Tab: the switch ahead to its next leg, at once (the game's switch iron, X, needs the tram standing by the switch;
  // its contacts in the wire and the radio the ride has none of)
  // (set before the game's controls, and heard before them: the ride has no autopilot yet, so its key is not theirs
  // to act on; a key sent to the window, as the touch buttons send theirs, is heard in the order the listeners were set)
  addEventListener('keydown', (e) => {
    if (actionOf(e.key) === 'autopilot') { e.stopImmediatePropagation(); return; }
    if (e.code !== 'Tab' && e.key !== 'Tab') return;
    if (e.target.closest?.('input, textarea, select')) return;
    e.preventDefault();
    if (!e.repeat && !game.paused) { game.throwSwitch(); remade(); }
  }, true);
  const controls = new Controls(page, { view, lamps, audio, camera, canvas: renderer.domElement, debugOverlay: { toggle() {} } });
  const touch = new TouchControls({ deadman: () => false, sheet: () => hud.panel.toggleSheet() });
  const pad = new Gamepad({
    onConnect: (id) => game.msg(t('msg.pad', { name: id.replace(/\s*\(.*$/, '') }), 'info', 4),
    onLook: (x) => { const m = lookMax(camera); view.lookTarget = -x * (x > 0 ? m.right : m.left); },
  });
  const cabFrame = new CabFrame($('cabFrame'));
  const mirror = new Mirror(renderer, scene, $('mirror'));
  const poseOurMirror = (cam) => poseMirror(cam, model);
  const mirrorShown = () => !view.chase && view.mirrorOn;
  // the sound starts with the player's first key or touch (a page may not sound before one)
  const wake = () => { audio.start(); audio.ctx?.resume?.(); removeEventListener('keydown', wake, true); removeEventListener('pointerdown', wake, true); };
  addEventListener('keydown', wake, true);
  addEventListener('pointerdown', wake, true);
  // the frogs the axles sound over: the route's facing and trailing switches and its crossings (src/rideLists.js)
  const track = () => { if (lists) audio.setTrack({ switches: lists.switches, trailing: lists.trackwork.trailing, crossings: lists.trackwork.crossings }, FROG); };
  track();
  // the route made again: its lists, the posts along it, the game's view of them and the frogs
  const remade = () => {
    if (lists?.refresh()) setPosts();
    if (game.sync()) track();
  };

  const pose = () => {
    placeConsist(model, ride.s, (q) => ride.at(q));
    poseT3(model, { doors: game.otherDoorsOpenness, front: game.frontDoorOpenness, braking: tram.brake > 500, track: tram.trackMagnets,
      collector: CONTACT_WIRE - RAIL_TOP, indicate: lamps.indicate, clock: game.clock, highBeam: lamps.high || lamps.held });
    // the indicators' relay ticks in the cab as they go on and off (src/main.js placeTram)
    const sig = signalsAt(lamps.indicate, game.clock), lit = sig.left || sig.right;
    if (lamps.indicate && lit !== lamps.lit) audio.emit(lit ? 'indicator.tick' : 'indicator.tock');
    lamps.lit = lit;
  };
  // one step of the simulation: the held pedal key, the tram on its place (held at the track's end), the doors
  const stepOnce = (h) => {
    controls.hold(h);
    game.update(h, controls.input);
    remade();
  };
  $('btnResume').addEventListener('click', () => { game.paused = false; });
  $('btnToMenu').addEventListener('click', () => { location.search = ''; }); // (the line game's menu)
  // the game's panels round the ride: the desk, the top bar (no line number, passengers or points), the minimap, the mirror
  // (the pause's Settings open the menu, which this page never builds)
  for (const id of ['line', 'pax', 'score', 'btnSettings']) $(id).style.display = 'none';
  $('help').textContent = `${t('help')} · ${t('ride.keys')}`;
  hud.show(true);
  $('mirror').classList.remove('hidden');
  document.body.classList.add('shift');
  touch.sync();

  const [x0, y0] = ride.at(ride.s);
  await tiles.settle([[x0, y0]], FIRST, null, scene.fog.far);
  tiles.trim = true;
  pose();
  // (the camera at the tram before the first frame: from the frame's origin it trailed in over a second, and the
  // tiles' window loaded what lies round the origin first)
  view.orbit.drag = 0.5;
  poseCamera(camera, view, { model, s: ride.s, tram, route: ride, profile: ride, dt: 0, t: 0 });
  const opened = { tiles: tiles.drawn.size, at: [x0, y0], edge: start.edge, dir: way, drive: !!drive };
  console.log(`free ride: on edge ${start.edge}, ${start.d.toFixed(1)} m from the place asked for; opened on ${opened.tiles} tiles`);
  load.finish();

  let then = performance.now(), owed = 0, clock = 0, hudTimer = 0;
  const text = () => `${t('ride.edge', { e: ride.place.edge })}${ride.end - ride.s < 400 ? ` · ${t('ride.end', { d: (ride.end - ride.s).toFixed(0) })}` : ''}`;
  const frame = (now) => {
    requestAnimationFrame(frame);
    const dt = Math.min(0.1, (now - then) / 1000);
    then = now;
    audio.setActive(!game.paused);
    if (!api.paused && !game.paused) {
      owed += dt;
      while (owed >= STEP) { stepOnce(STEP); owed -= STEP; clock += STEP; }
    }
    controls.leverClicks();
    remade();
    pose();
    model.visible = view.chase; // (the cab view draws its frame, not the car round the eye)
    poseCamera(camera, view, { model, s: ride.s, tram, route: ride, profile: ride, dt, t: clock });
    if (view.chase) hud.panel.setLook(0);
    else {
      cabFrame.draw(camera, model.userData.cars[0], leadFront(model), game.frontDoorOpenness, mirrorShown() ? $('mirror') : null);
      hud.panel.setLook(view.look, lookMax(camera));
    }
    audio.update(tram, game.currentLimit, dt);
    hudTimer -= dt;
    if (hudTimer <= 0) { hudTimer = 1 / 30; hud.update(game, game.opts); box.textContent = text(); }
    $('pausePanel').classList.toggle('show', game.paused);
    tiles.tick(now, camera, null, 0, scene.fog.far);
    draw();
    renderer.render(scene, camera);
    if (mirrorShown()) mirror.draw(now, !game.paused, poseOurMirror, model);
  };
  // (for the page's test and the console: the ride, its tram, and steps of the simulation without the frames' clock)
  // (`paused`: the frames step nothing, a test steps; the player's pause is game.paused)
  const api = { ride, tram, model, view, opened, lists, posts, game, hud, audio, controls, lamps, mirror, pad, touch, paused: false,
    step: (h, n = 1) => { for (let i = 0; i < n; i++) stepOnce(h); pose(); } };
  window.ride = api;
  requestAnimationFrame(frame);
}
