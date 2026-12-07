// SPDX-License-Identifier: AGPL-3.0-or-later
// Review mode on the city's tiles, without a line's world (#1107): `?line=city&review=FILE&at=x,y`. The ground streams
// round the review camera from the city's tile files (src/groundFile.js fetchGroundTiles with no line: every tile of
// data/tiles.json), the city's track edges are drawn as rails (src/cityTracks.js), with the
// far ground and the landmarks. No route, no tram, no menu: a place off every line opens, and its answers go to the
// store `city` (src/review.js). Called from src/main.js before anything of a line is read.
// Without `review` the same world is the free ride's (src/cityDrive.js): the player's tram on the graph.
import * as THREE from 'three';
import { GFX } from './gfx.js';
import { fetchGroundTiles, GroundTiles } from './groundFile.js';
import { attachGround, groundStyles } from './groundDraw.js';
import { fetchFar } from './farGround.js';
import { fetchLandmarks } from './cityLandmarks.js';
import { Landmarks } from './landmarks.js';
import { cityTracks } from './cityTracks.js';
import { TrackGraph } from './trackGraph.js';
import { Review, parseAt } from './review.js';
import { driveCity } from './cityDrive.js';
import { TileObjects } from './tileObjects.js';

export const CITY = 'city'; // (the line's name in the address and the answers' store)
const FIRST = 250; // m round the first view held before the page opens (tiles of 500 m: four at most)
const GAUGE = 1.435, FOG = [180, 950], FAR = 1.6;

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

// the edges as two rails each: thin dark boxes along the track's heights (review mode needs to see where the track
// lies and how high; the line's world draws the real rails and beds, src/world.js)
function rails(tracks) {
  const pos = [], idx = [];
  const W = 0.07, H = 0.05;
  for (const t of tracks) {
    if (!t.zs || t.p.length < 2) continue;
    const acc = [0];
    for (let i = 1; i < t.p.length; i++) acc.push(acc[i - 1] + Math.hypot(t.p[i][0] - t.p[i - 1][0], t.p[i][1] - t.p[i - 1][1]));
    const zAt = (s) => { const f = Math.min(t.zs.length - 1.001, Math.max(0, s / 2)), i = Math.floor(f); return t.zs[i] + (t.zs[i + 1] - t.zs[i]) * (f - i); };
    for (const side of [-1, 1]) {
      let prev = null;
      for (let i = 0; i < t.p.length; i++) {
        const a = t.p[Math.max(0, i - 1)], b = t.p[Math.min(t.p.length - 1, i + 1)];
        const d = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, nx = -(b[1] - a[1]) / d, ny = (b[0] - a[0]) / d;
        const x = t.p[i][0] + nx * side * GAUGE / 2, y = t.p[i][1] + ny * side * GAUGE / 2, z = zAt(acc[i]);
        const base = pos.length / 3;
        pos.push(x - nx * W / 2, z + H, -(y - ny * W / 2), x + nx * W / 2, z + H, -(y + ny * W / 2));
        if (prev !== null) idx.push(prev, prev + 1, base, prev + 1, base + 1, base);
        prev = base;
      }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ color: '#3a3a3c', side: THREE.DoubleSide }));
  m.name = 'cityRails';
  return m;
}

export async function startCity(load, params) {
  const $ = (id) => document.getElementById(id);
  load.plan([['terrain', 300], ['world', 300]]);
  const file = await fetchGroundTiles(load, null);
  let far = null;
  try { far = await fetchFar(load); } catch (e) { console.warn('the city\'s far ground not read', e); }
  const tiles = new GroundTiles(file, groundStyles(file.layout), params.has('keepgeo'), far);
  window.groundTiles = tiles;
  await load.begin('terrain');
  const canvas = $('gl');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: GFX.antialias, logarithmicDepthBuffer: GFX.logDepth });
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
  const world = new THREE.Group();
  scene.add(world);
  attachGround(world, tiles);
  const ground = cityGround(tiles);
  // (what stands on a tile comes and goes with it: the buildings and trees of the tiles' files, where the build has them)
  const objects = file.index.layers.buildings && !params.has('bare') ? new TileObjects(world, file.index, tiles) : null;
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
  world.add(rails(tracks));
  console.log(`city review: ${tracks.length} edges drawn; ${tiles.tiles.size} tiles in the index`);
  let landmarks = null;
  try {
    const lm = await fetchLandmarks(load);
    if (lm) landmarks = window.landmarks = new Landmarks(lm.pos, lm.nor, lm.col, [hemi, sun], lm.list, lm.geoms, lm.occluders);
  } catch (e) { console.warn('the city\'s landmarks not read', e); }
  if (!params.has('review')) {
    window.world = world;
    const at = (params.get('at') || '').split(',').map(Number);
    await driveCity({ load, scene, camera, renderer, world, tiles, graph: new TrackGraph(graph), tracks, step: heights.step,
      at: at.length >= 2 && at.every(Number.isFinite) ? at : null, draw: () => { objects?.tick(); if (landmarks) landmarks.draw?.(renderer, camera, scene); } });
    return;
  }
  // (the streets along the tracks and the city's quarters by name, tools/city_names.py; data before it names no place)
  let called = { streets: [], places: [] };
  try {
    const r = await load.get('data/city.names.json');
    if (r.ok) called = await r.json();
  } catch (e) { console.warn('the city\'s names not read', e); }
  const data = { line: CITY, frame: { origin: file.layout.origin }, roads: called.streets, allRoads: [], places: called.places, tracks, stops: [],
    trackGraph: new TrackGraph(graph), city: true };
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
    requestAnimationFrame(frame);
    const dt = Math.min(0.1, (now - then) / 1000);
    then = now;
    review.update(dt);
    tiles.tick(now, camera, null, 0, scene.fog.far);
    objects?.tick(now);
    if (landmarks) landmarks.draw?.(renderer, camera, scene);
    const ortho = review.views?.ortho;
    renderer.render(scene, ortho || camera);
  };
  requestAnimationFrame(frame);
}
