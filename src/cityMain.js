// SPDX-License-Identifier: AGPL-3.0-or-later
// Review mode on the city's tiles, without a line's world (#1107): `?line=city&review=FILE&at=x,y`. The ground streams
// round the review camera from the city's tile files (src/groundFile.js fetchGroundTiles with no line: every tile of
// data/tiles.json), the city's track edges are drawn as rails (src/cityTracks.js), with the
// far ground and the landmarks. No route, no tram, no menu: a place off every line opens, and its answers go to the
// store `city` (src/review.js). Called from src/main.js before anything of a line is read.
// Without `review` the same world is the city's page (src/cityDrive.js): the player's tram on the graph, the game's
// menu over it (#1202); also for an address that names no line.
import * as THREE from 'three';
import { Sky, WEATHER_LOOK, WEATHER_UNIFORMS } from './weather.js';
import { GFX } from './gfx.js';
import { graphics, makeRenderer } from './graphics.js';
import { fetchGroundTiles, GroundTiles } from './groundFile.js';
import { attachGround, groundStyles } from './groundDraw.js';
import { fetchFar } from './farGround.js';
import { fetchLandmarks, LandmarkCopies, landmarkCorners } from './cityLandmarks.js';
import { Landmarks } from './landmarks.js';
import { cityTracks } from './cityTracks.js';
import { TrackGraph } from './trackGraph.js';
import { Review, parseAt } from './review.js';
import { driveCity } from './cityDrive.js';
import { TileObjects } from './tileObjects.js';
import { still } from './settle.js';
import { buildCityRails } from './cityRails.js';
import { credits } from './provenance.js';
import { fontsReady, loadFonts } from './fonts.js';
import { frameParts as P, watchCompiles } from './perf.js';

export const CITY = 'city'; // (the line's name in the address and the answers' store)
const FIRST = 250; // m round the first view held before the page opens (tiles of 500 m: four at most)
const FOG = [180, 950], FAR = 1.6;
const NONE = []; // (no tile objects: every landmark's copy shown)

// the ground as review mode reads it, from the tiles' lookups alone: a height where a tile is held, else the last
// height read there (the camera stands on something while a tile comes)
function cityGround(tiles) {
  const lk = tiles.lookup;
  let last = 200;
  const at = (x, y) => {
    const z = lk.height(x, y);
    if (z !== null && z !== undefined) last = z;
    return z ?? last;
  };
  return { at, surface: (x, y) => at(x, y) + 0.12, lookup: lk, tiles, dtm: null, profile: null, terrain: { height: at },
    later: (x, y, fn) => lk.g.later(x, y, fn), trackAt: at };
}

// `lines`: data/lines.json's (the menu's line games)
export async function startCity(load, params, lines = []) {
  const $ = (id) => document.getElementById(id);
  load.plan([['terrain', 300], ['world', 300]]);
  loadFonts();
  const file = await fetchGroundTiles(load, null);
  let far = null;
  try { far = await fetchFar(load, (f) => { tiles.far = f; }); } catch (e) { console.warn('the city\'s far ground not read', e); }
  const tiles = new GroundTiles(file, groundStyles(file.layout), params.has('keepgeo'), far);
  window.groundTiles = tiles;
  await load.begin('terrain');
  const canvas = $('gl');
  const renderer = makeRenderer(canvas, { antialias: GFX.antialias, logarithmicDepthBuffer: GFX.logDepth });
  watchCompiles(renderer.getContext()); // (the programs compiled, from the first: src/perf.js, #1225 step 6)
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, GFX.maxPixelRatio));
  window.renderer = renderer;
  const scene = new THREE.Scene(), sky = new THREE.Color('#b9cfe0');
  scene.background = sky;
  scene.fog = new THREE.Fog(sky, FOG[0], FOG[1]);
  const camera = new THREE.PerspectiveCamera(60, 1, 0.3, FOG[1] * FAR);
  const hemi = new THREE.HemisphereLight(0xdfe9f5, 0x6b6a5c, 1.6), sun = new THREE.DirectionalLight(0xfff1dc, 1.6);
  sun.position.set(-300, 500, 200);
  scene.add(hemi, sun);
  const resize = () => { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); };
  addEventListener('resize', resize);
  resize();
  await fontsReady(); // (the signs, the boards and the plates are drawn once, src/fonts.js)
  // (neither ever moves: nothing below them is multiplied again for their sake, src/settle.js)
  const world = still(new THREE.Group());
  still(scene).add(world);
  attachGround(world, tiles);
  const ground = cityGround(tiles);
  // (what stands on a tile comes and goes with it: the buildings and trees of the tiles' files, where the build has them)
  const objects = (file.index.layers.buildings || file.index.layers.tracks || file.index.layers.features) && !params.has('bare') ? new TileObjects(world, file.index, tiles, { lookup: tiles.lookup }) : null;
  window.tileObjects = objects;
  await load.begin('world');
  // every edge of the city (2,393: one mesh of two rails each)
  const names = ['graph', 'heights', 'beds', 'styles', 'crosslevel', 'cant'];
  const [graph, heights, beds, styles, crossLevel, cant] = await Promise.all(names.map(async (n) => {
    const r = await load.get(`data/city.${n}.json`);
    if (!r.ok) throw new Error(`no data/city.${n}.json (tools/rebuild.py), which the city's review draws the track from`);
    return r.json();
  }));
  const tracks = cityTracks(graph, heights, beds, styles, null, crossLevel, cant, [-Infinity, -Infinity, Infinity, Infinity]);
  // (a sample the heights' file has none for, data before #1105: the line between its neighbours that have one, not
  // 0 m; an edge with none at all is not drawn)
  let bridged = 0;
  for (const t of tracks) {
    const z = heights.z[t.e];
    if (!t.zs || !z.some((v) => v === null)) continue;
    const known = z.map((v, i) => (v === null ? -1 : i)).filter((i) => i >= 0);
    if (!known.length) { delete t.zs; continue; }
    t.zs = z.map((v, i) => {
      if (v !== null) return v / 1000;
      bridged++;
      const b = known.find((k) => k > i), a = [...known].reverse().find((k) => k < i);
      if (a === undefined) return z[b] / 1000;
      if (b === undefined) return z[a] / 1000;
      return (z[a] + (z[b] - z[a]) * (i - a) / (b - a)) / 1000;
    });
  }
  if (bridged) console.log(`city review: ${bridged} samples without a height drawn on the line between their neighbours`);
  for (const t of tracks) if (t.zs) t.zStep = heights.step; // (m between the samples: the review's track sources lie on them, #1168)
  // (?bed=: the beds' surface and the rails' shine, a prototype, #1407; before the first tile is made)
  if (params.has('bed')) {
    const { dressTracks, BED_LOOK } = await import('./trackSurface.js');
    if (BED_LOOK) console.log('track surface (ms)', JSON.stringify(await dressTracks(tiles, tracks, graph, objects, sky)));
  }
  // (the rails: the tiles' own where the build has them, tools/tile_tracks.py; else every edge's made here)
  if (!objects?.hasTracks) world.add(buildCityRails(tracks, heights.step));
  console.log(`city review: ${tracks.length} edges drawn; ${tiles.tiles.size} tiles in the index`);
  let landmarks = null, copies = null;
  const stand = (lm) => {
    landmarks = window.landmarks = new Landmarks(lm.pos, lm.nor, lm.col, [hemi, sun], lm.list, lm.geoms, lm.occluders);
    // (and nearer than the far plane: their copies in the world, each hidden while a held tile draws its building, #1320)
    if (lm.file) copies = window.landmarkCopies = new LandmarkCopies(lm.file, world);
  };
  try {
    // (late ones, #1590: the tiles made before them are asked first which of their buildings they draw)
    const lm = await fetchLandmarks(load, async (late) => { if (late.file) await objects?.landmarksCame(landmarkCorners(late.file)); stand(late); });
    if (lm) stand(lm);
    if (lm?.file && objects) objects.landmarkCorners = landmarkCorners(lm.file);
  } catch (e) { console.warn('the city\'s landmarks not read', e); }
  // (the historic trams standing and running by the Castle, a prototype: loaded only when asked for, #1519)
  const trackGraph = new TrackGraph(graph);
  if (objects) {
    objects.pid.graph = trackGraph;
    let placement;
    objects.pid.placement = () => placement ??= load.get('data/city.placement.json').then((r) => r.json());
    // On the review page there is no ride to supply installation facts.
    if (params.has('review')) {
      const facts = await load.get('data/truth.json');
      if (facts.ok) objects.pid.sites = (await facts.json()).pidBoards;
    }
  }
  if (params.has('historic')) import('./historicShow.js').then((m) => m.startHistoric({ load, params, scene, camera, renderer, graph: trackGraph, tracks, step: heights.step, objects }))
    .then((show) => { window.historic = show; }, (e) => console.warn('the historic trams not shown', e));
  if (!params.has('review')) {
    window.world = world;
    // the weather (#1312): the sky, the light, the fog, the far plane (the line game's: the fog's end, src/weather.js
    // FAR_MARGIN), the rain and the snow, each ride's as the menu sets it (src/cityDrive.js); the materials' wet, snow and
    // autumn by the shared uniforms (src/world.js setWeather's), the tiles' trees and fallen leaves by their objects
    world.userData.setWeather = (w) => {
      const look = WEATHER_LOOK[w] || WEATHER_LOOK.dry;
      WEATHER_UNIFORMS.uWet.value = look.wet;
      WEATHER_UNIFORMS.uSnow.value = look.snow;
      WEATHER_UNIFORMS.uAutumn.value = look.autumn;
      objects?.setWeather(w);
    };
    const weather = window.weather = new Sky({ scene, camera, sky, sun, hemi });
    // (the ride the address asks for, or the menu: src/cityDrive.js reads the address)
    await driveCity({ load, scene, camera, renderer, world, tiles, graph: trackGraph, tracks, step: heights.step, objects, files: { graph, heights }, weather,
      lines, attribution: credits({ graph, tiles: file.index }), origin: file.layout.origin, index: file.index,
      // (their parts of a frame named for the frame-time log, src/perf.js, #1225)
      draw: () => { P.begin('objects'); objects?.tick(); objects?.eye(camera, renderer.domElement.height, scene.fog.far, renderer); copies?.update(objects?.landmarksDrawn() ?? NONE, camera); P.end(); },
      sky: { get on() { return !!landmarks; }, draw: () => landmarks.render(renderer, scene, camera) } });
    return;
  }
  // (the streets along the tracks and the city's quarters by name, tools/city_names.py; data before it names no place)
  let called = { streets: [], places: [] };
  try {
    const r = await load.get('data/city.names.json');
    if (r.ok) called = await r.json();
  } catch (e) { console.warn('the city\'s names not read', e); }
  const data = { line: CITY, frame: { origin: file.layout.origin }, roads: called.streets, allRoads: [], places: called.places, tracks, stops: [],
    trackGraph, city: true };
  window.world = world;
  const review = new Review({ scene, camera, canvas, data, route: null, ground, world, url: params.get('review'), at: parseAt(params.get('at')), renderer });
  window.review = review;
  // (the loading bar stays until the first view's place is known, the address's or the first card's, and the tiles
  // round it are in, four at most: the camera opens on its ground; the window's other tiles arrive behind it,
  // maintainer, 2026-12-07)
  await review.ready;
  await tiles.settle([[review.T.x, review.T.y]], FIRST, null, scene.fog.far);
  tiles.trim = true;
  if (review.cur < 0) review.T.z = ground.at(review.T.x, review.T.y);
  review.opened = { tiles: tiles.drawn.size, z: review.T.z }; // (what the page opened on, for its test)
  console.log(`city review: opened on ${tiles.drawn.size} tiles, the view's ground at ${review.T.z.toFixed(1)} m`);
  load.finish();
  let then = performance.now();
  const frame = (now) => {
    if (graphics.lost !== null) return; // (src/graphics.js)
    requestAnimationFrame(frame);
    const dt = Math.min(0.1, (now - then) / 1000);
    then = now;
    review.update(dt);
    tiles.tick(now, camera, null, 0, scene.fog.far);
    objects?.tick(now);
    objects?.eye(camera, renderer.domElement.height, scene.fog.far, renderer);
    copies?.update(objects?.landmarksDrawn() ?? NONE, camera);
    const ortho = review.views?.ortho;
    if (!landmarks || ortho) { renderer.render(scene, ortho || camera); return; }
    // (the sky and the landmarks past the far plane, the world over them without clearing its colour: src/main.js drawWorld)
    landmarks.render(renderer, scene, camera);
    const bg = scene.background;
    scene.background = null;
    renderer.autoClearColor = false;
    try { renderer.render(scene, camera); } finally { renderer.autoClearColor = true; scene.background = bg; }
  };
  requestAnimationFrame(frame);
}
