// SPDX-License-Identifier: AGPL-3.0-or-later
// The free ride's page (#715, #32 "Next, on this"): `?line=city` without `review`, `&at=x,y` for where it starts (the
// edge nearest to it; the city frame's origin without). The player's tram stands on the city's track graph
// (src/freeRide.js), the ground's tiles stream round it, and at each switch it takes the leg the switch lies in:
// Tab throws the next one faced. The tram is the game's own (src/tram.js, the arcade lever), its model the built-in
// car, the camera the game's two views (src/cameras.js). No stops, signals, traffic, sound or timetable yet.
import { Tram } from './tram.js';
import { makeT3, placeConsist } from './models.js';
import { makeView, poseCamera } from './cameras.js';
import { FreeRide, nearestEdge } from './freeRide.js';

const STEP = 1 / 60;  // s: the simulation's step
const FIRST = 250;    // m round the tram held before the page opens (tiles of 500 m: four at most)
const SIDES = { 2: ['left', 'right'], 3: ['left', 'middle', 'right'] };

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
export async function driveCity({ load, scene, camera, renderer, world, tiles, graph, tracks, step, at, draw }) {
  const tram = new Tram(1);
  const start = nearestEdge(graph, at ? at[0] : 0, at ? at[1] : 0);
  if (!start) throw new Error('the city\'s graph has no edge to stand a tram on');
  const ride = new FreeRide(graph, tracks, step, { ...start, dir: 1 }, tram.length);
  tram.place = ride.place;
  tram.eq.mode = 'arcade';
  const model = makeT3({ line: '', cars: 1 });
  world.add(model);
  const view = makeView();
  view.chase = true;
  const box = panel();

  const pose = () => placeConsist(model, ride.s, (q) => ride.at(q));
  // one step of the simulation: the tram on its place, held at the track's end
  const stepOnce = (h) => {
    const mid = ride.s - tram.length / 2;
    tram.update(h, { grade: ride.grade(mid), radius: ride.radiusAt(ride.s - 4) });
    if (ride.s >= ride.end - 0.5 && tram.v > 0) { tram.v = 0; tram.eq.setLever(-5); }
    ride.tend();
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
  const opened = { tiles: tiles.drawn.size, at: [x0, y0], edge: start.edge };
  console.log(`free ride: on edge ${start.edge}, ${start.d.toFixed(1)} m from the place asked for; opened on ${opened.tiles} tiles`);
  load.finish();

  let then = performance.now(), owed = 0, clock = 0;
  const text = () => {
    const n = ride.nextSwitch(), lever = tram.eq.lever;
    const sw = n ? `switch in ${n.dist.toFixed(0)} m: ${(SIDES[n.legs.length] || [])[n.set] ?? `leg ${n.set + 1} of ${n.legs.length}`}  (Tab throws it)` : 'no switch within 400 m';
    const end = ride.end - ride.s < 400 ? `\nthe track ends in ${(ride.end - ride.s).toFixed(0)} m` : '';
    return `${Math.abs(tram.kmh).toFixed(0)} km/h   lever ${lever > 0 ? `drive ${lever}` : lever < 0 ? `brake ${-lever}` : '0'}   edge ${ride.place.edge}\n${sw}${end}\n↑ ↓ lever · Space stop · C view`;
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
    poseCamera(camera, view, { model, s: ride.s, tram, route: ride, profile: ride, dt, t: clock });
    tiles.tick(now, camera, null, 0, scene.fog.far);
    box.textContent = text();
    draw();
    renderer.render(scene, camera);
  };
  // (for the page's test and the console: the ride, its tram, and steps of the simulation without the frames' clock)
  const api = { ride, tram, model, view, opened, paused: false, step: (h, n = 1) => { for (let i = 0; i < n; i++) stepOnce(h); pose(); } };
  window.ride = api;
  requestAnimationFrame(frame);
}
