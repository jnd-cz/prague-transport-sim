// SPDX-License-Identifier: AGPL-3.0-or-later
// The free ride's page (#715, #32 "Next, on this"): `?line=city` without `review`, `&at=x,y` for where it starts (the
// edge nearest to it; the city frame's origin without). The player's tram stands on the city's track graph
// (src/freeRide.js), the ground's tiles stream round it, and at each switch it takes the leg the switch lies in:
// Tab throws the next one faced. The tram is the game's own (src/tram.js, the arcade lever), its model the built-in
// car, the camera the game's two views (src/cameras.js). Along its route stand the city's stops and tram signals, and the
// panel says the speed the track allows (src/rideLists.js). No traffic, sound or timetable yet, and no signal shows an
// aspect: no junction controller runs here (#33).
//
// `&route=` puts the tram on a timetable's route instead (#1017): `route=L22V5` a shape of data/city.routes.json, or
// `route=22&dir=1` a line's name and its direction (0 or 1; `dir` then reads as the timetable's), the shape most trips
// run by. The tram starts at the route's first stop and asks the switches ahead for the route's legs; the panel says the
// line and its next stop. A switch thrown against it (Tab) or the route's end, and the ride goes on free.
//
// The timetable's other trams run round the player (#35): the day's vehicle runs of the pinned feed (data/tram.gtfs.zip,
// src/gtfsRuns.js) over the graph (src/cityRuns.js), out of their depots, round the termini's loops to their next trips
// and back in; the ones near the player on its edges (src/cityTrams.js). `&time=HH:MM` sets the clock (08:00 without),
// `&trams=0` leaves them out.
import * as THREE from 'three';
import { Tram } from './tram.js';
import { makeT3, placeConsist, makeStopSign, makeTramSignal } from './models.js';
import { RideLists } from './rideLists.js';
import { speedFacts } from './speedRules.js';
import { makeView, poseCamera } from './cameras.js';
import { FreeRide, nearestEdge, pickRoute } from './freeRide.js';
import { Ways, Fleet } from './cityRuns.js';
import { CityTrams } from './cityTrams.js';
import { readRuns } from './runCards.js';

const STEP = 1 / 60;  // s: the simulation's step
const FIRST = 250;    // m round the tram held before the page opens (tiles of 500 m: four at most)
const SIDES = { 2: ['left', 'right'], 3: ['left', 'middle', 'right'] };
const LEFT = { thrown: 'a switch thrown against it', end: 'its end passed' };

// the line game's panels, which this page has none of yet (the cab's frame, the desk, the mirror, the menu)
const GAME_PANELS = ['menu', 'cab', 'mirror', 'dash', 'help', 'action', 'pausePanel', 'assist', 'top', 'minimap', 'results'];

function panel() {
  for (const id of GAME_PANELS) { const e = document.getElementById(id); if (e) e.style.display = 'none'; }
  const d = document.createElement('div');
  d.id = 'rideBox';
  d.style.cssText = 'position:fixed;left:12px;bottom:12px;z-index:5;padding:8px 12px;border-radius:8px;background:rgba(20,22,26,.82);'
    + 'color:#e8eaee;font:13px/1.5 system-ui,sans-serif;pointer-events:none;white-space:pre';
  document.body.appendChild(d);
  return d;
}

// `at`: [x, y] or null; `ground`: src/cityMain.js cityGround; `tick(now)`: the tiles' and landmarks' frame
export async function driveCity({ load, scene, camera, renderer, world, tiles, graph, tracks, step, at, dir = 0, draw }) {
  const tram = new Tram(1);
  // a timetable's route asked for (`&route=`): its record and its stops' names
  const asked = new URLSearchParams(location.search).get('route');
  let routes = null, line = null, names = null;
  const readRoutes = async () => {
    if (routes) return routes;
    const rr = await load.get('data/city.routes.json');
    if (!rr.ok) throw new Error(`data/city.routes.json: ${rr.status}`);
    const r = await rr.json();
    if (r.graph !== graph.build) throw new Error(`data/city.routes.json is of graph build ${r.graph}, data/city.graph.json is ${graph.build}`);
    return (routes = r.routes);
  };
  if (asked) {
    try {
      line = pickRoute(await readRoutes(), asked, dir === 1 ? 1 : 0);
      if (!line) console.warn(`free ride: no route ${asked} (direction ${dir === 1 ? 1 : 0}) the graph covers in data/city.routes.json; the ride is free`);
      const sr = line && await load.get('data/city.stops.json');
      if (sr?.ok) names = new Map((await sr.json()).stops.map((st) => [st.id, st.name]));
    } catch (e) { console.warn('free ride: the route not read, the ride is free', e); line = null; }
  }
  const start = line ? { edge: line.edges[0][0], off: line.edges[0][2], d: 0 } : nearestEdge(graph, at ? at[0] : 0, at ? at[1] : 0);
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
  let way = line ? line.edges[0][1] : dir === 1 || dir === -1 ? dir : drive ? drive.dir[start.edge] || 1 : 0;
  if (!way) {
    try {
      for (const r of await readRoutes()) for (const e of r.edges) if (e[0] === start.edge) way += e[1] * (r.trips || 1);
    } catch (e) { console.warn('free ride: the routes not read, the start runs from its edge\'s first node on', e); }
    way = way < 0 ? -1 : 1;
  }
  const ride = new FreeRide(graph, tracks, step, { ...start, dir: way }, tram.length, drive, line, names);
  tram.place = ride.place;
  tram.eq.mode = 'arcade';
  const model = makeT3({ line: line ? line.route : '', cars: 1 });
  world.add(model);
  const view = makeView();
  view.chase = true;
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

  // the timetable's trams: the feed's day (its first), the ways over the graph, the clock
  const hm = /^(\d{1,2}):(\d{2})$/.exec(new URLSearchParams(location.search).get('time') || '');
  let time = hm ? +hm[1] * 3600 + +hm[2] * 60 : 8 * 3600;
  let trams = null;
  if (new URLSearchParams(location.search).get('trams') !== '0') try { trams = await timetableTrams(load, graph, ride, world, tram.length); } catch (e) { console.warn('free ride: the timetable\'s trams not read', e); }

  const pose = () => placeConsist(model, ride.s, (q) => ride.at(q));
  // one step of the simulation: the tram on its place, held at the track's end
  const stepOnce = (h) => {
    const mid = ride.s - tram.length / 2;
    tram.update(h, { grade: ride.grade(mid), radius: ride.radiusAt(ride.s - 4) });
    if (ride.s >= ride.end - 0.5 && tram.v > 0) { tram.v = 0; tram.eq.setLever(-5); }
    ride.tend();
    time += h;
    if (trams) { const p = ride.at(ride.s); trams.step(time, p[0], p[1]); }
  };
  const keys = { ArrowUp: 1, KeyW: 1, ArrowDown: -1, KeyS: -1 };
  addEventListener('keydown', (e) => {
    if (e.code === 'Tab') { e.preventDefault(); if (!e.repeat) ride.throwNext(); return; }
    if (e.code === 'KeyC' && !e.repeat) { view.chase = !view.chase; return; }
    if (e.code === 'Space') { e.preventDefault(); tram.eq.emergency(true); return; }
    const dir = keys[e.code];
    if (dir) { e.preventDefault(); if (!e.repeat) tram.eq.press(dir); }
  });
  addEventListener('keyup', (e) => {
    if (e.code === 'Space') tram.eq.emergency(false);
    else if (keys[e.code] && tram.eq.held === keys[e.code]) tram.eq.press(0);
  });
  addEventListener('blur', () => { if (tram.eq.held) tram.eq.press(0); });

  const [x0, y0] = ride.at(ride.s);
  await tiles.settle([[x0, y0]], FIRST, null, scene.fog.far);
  tiles.trim = true;
  pose();
  // (the camera at the tram before the first frame: from the frame's origin it trailed in over a second, and the
  // tiles' window loaded what lies round the origin first)
  view.orbit.drag = 0.5;
  poseCamera(camera, view, { model, s: ride.s, tram, route: ride, profile: ride, dt: 0, t: 0 });
  const opened = { tiles: tiles.drawn.size, at: [x0, y0], edge: start.edge, dir: way, drive: !!drive, route: line ? line.shape : null, asked };
  console.log(line ? `free ride: on route ${line.shape} (line ${line.route}, direction ${line.direction}), at its first stop; opened on ${opened.tiles} tiles`
    : `free ride: on edge ${start.edge}, ${start.d.toFixed(1)} m from the place asked for; opened on ${opened.tiles} tiles`);
  load.finish();

  let then = performance.now(), owed = 0, clock = 0;
  const text = () => {
    const n = ride.nextSwitch(), lever = tram.eq.lever;
    const sw = n ? `switch in ${n.dist.toFixed(0)} m: ${(SIDES[n.legs.length] || [])[n.set] ?? `leg ${n.set + 1} of ${n.legs.length}`}  (Tab throws it)` : 'no switch within 400 m';
    let more = '', head = '';
    // (on a timetable's route: the line, where it goes and its next stop; off it, why)
    if (ride.line) {
      const L = ride.line, to = L.stops[L.stops.length - 1].name;
      head = ride.following ? `line ${L.rec.route} → ${to}  (${L.rec.shape})\n`
        : `off line ${L.rec.route}'s route: ${LEFT[ride.left.why]}, the ride is free\n`;
    } else if (asked) head = `no route ${asked} in the timetable's routes: the ride is free\n`;
    const lineStop = ride.following ? ride.lineStops(lists, ride.s)[0] || null : undefined;
    if (lineStop && !lists) more = `\nnext stop ${lineStop.name}: ${Math.max(0, lineStop.target - ride.s).toFixed(0)} m`;
    if (lists) {
      const v = lists.limitAt(ride.s), low = lists.lowerAhead(ride.s), st = lineStop === undefined ? lists.nextStop(ride.s) : lineStop, g = lists.nextSignal(ride.s);
      more = `\nlimit ${v.toFixed(0)} km/h${Math.abs(tram.kmh) > v + 3 ? '  TOO FAST' : ''}${low ? `   ${low.v.toFixed(0)} in ${low.dist} m` : ''}`
        + `\n${st ? `next stop ${st.name}${st.request ? ' (on request)' : ''}: ${Math.max(0, st.target - ride.s).toFixed(0)} m` : 'no stop on the route ahead'}`
        + (g && g.s - ride.s < 400 ? `   signal in ${(g.s - ride.s).toFixed(0)} m` : '');
    }
    const end = ride.end - ride.s < 400 ? `\nthe track ends in ${(ride.end - ride.s).toFixed(0)} m` : '';
    const clockText = `${clockOf(time)}${trams ? `   ${trams.count} trams on the way, ${trams.near.size} near` : ''}\n`;
    return `${head}${clockText}${Math.abs(tram.kmh).toFixed(0)} km/h   lever ${lever > 0 ? `drive ${lever}` : lever < 0 ? `brake ${-lever}` : '0'}   edge ${ride.place.edge}\n${sw}${more}${end}\n↑ ↓ lever · Space stop · C view`;
  };
  const frame = (now) => {
    requestAnimationFrame(frame);
    const dt = Math.min(0.1, (now - then) / 1000);
    then = now;
    if (!api.paused) {
      owed += dt;
      while (owed >= STEP) { stepOnce(STEP); owed -= STEP; clock += STEP; }
    }
    pose();
    trams?.pose();
    if (lists?.refresh()) setPosts();
    poseCamera(camera, view, { model, s: ride.s, tram, route: ride, profile: ride, dt, t: clock });
    tiles.tick(now, camera, null, 0, scene.fog.far);
    box.textContent = text();
    draw();
    renderer.render(scene, camera);
  };
  // (for the page's test and the console: the ride, its tram, and steps of the simulation without the frames' clock)
  const api = { ride, tram, model, view, opened, lists, posts, trams, paused: false, get time() { return time; }, set time(t) { time = t; },
    step: (h, n = 1) => { for (let i = 0; i < n; i++) stepOnce(h); pose(); trams?.pose(); } };
  window.ride = api;
  requestAnimationFrame(frame);
}

const clockOf = (t) => [Math.floor(t / 3600), Math.floor(t / 60) % 60, Math.floor(t) % 60].map((v) => String(v).padStart(2, '0')).join(':');

// the day's vehicles of the pinned feed over the graph (src/cityRuns.js), the near ones driven (src/cityTrams.js)
async function timetableTrams(load, graph, ride, world, length) {
  const get = async (u) => { const r = await load.get(u); if (!r.ok) throw new Error(`${u}: ${r.status}`); return r; };
  const [rs, sp, tr, dp, st, zip] = await Promise.all(['data/city.routes.json', 'data/city.speeds.json', 'data/truth.json',
    'data/city.depots.json', 'data/city.stops.json', 'data/tram.gtfs.zip'].map(get));
  const [routes, speeds, truth, depots, stops] = await Promise.all([rs, sp, tr, dp, st].map((r) => r.json()));
  for (const [u, d] of [['city.routes.json', routes], ['city.speeds.json', speeds], ['city.depots.json', depots]]) {
    if (d.graph !== graph.build) throw new Error(`data/${u} is of graph build ${d.graph}, data/city.graph.json is ${graph.build}`);
  }
  // (a depot's place: its stop's platforms in the city's stops, by the name the facts give, tools/stop_depots.py)
  const places = truth.vehicleRuns.depots.map((d) => {
    const q = stops.stops.filter((x) => x.name === d.stop);
    return q.length ? { name: d.name, x: q.reduce((a, x) => a + x.q[0], 0) / q.length, y: q.reduce((a, x) => a + x.q[1], 0) / q.length } : null;
  }).filter(Boolean);
  const day = await readRuns(await zip.arrayBuffer(), { ...truth.vehicleRuns, track: depots.stops }, null, { calls: true, ids: true });
  const fleet = new Fleet(new Ways(graph, speeds.dir, places), routes.routes, day);
  console.log(`free ride: ${fleet.vehicles.length} vehicles of ${day.date}'s timetable (read in ${day.ms} ms)`);
  return new CityTrams(fleet, graph, (e, off) => ride._z(e, off), world, length);
}
