// SPDX-License-Identifier: AGPL-3.0-or-later
// The prebuilt ground (data/lineN.ground.bin + .json, tools/ground_mesh.py, #508): fetched with the line's files, in
// tiles of the S-JTSK grid (`layout.tile` m, tools/geo.py TILE, #30), each decoded on its own in a pool of workers
// (src/groundWorker.js). At load every tile's height lookup is decoded: the world is placed on it. Then only the tiles
// in the window keep their lookup, and only they are drawn in detail: within WINDOW_NEAR of the camera, and of the route
// ahead of the tram (WINDOW_AHEAD). Past them to the fog's end the far ground: each tile's own on a coarse grid. Start
// reads no lookup past the window: the network and the heights of what it places come from the build
// (data/lineN.network.json, tools/network.py, #658), and what stands off the track settles when its tile's lookup comes
// (later).
// With the city's far file (src/farGround.js, data/tiles/far.bin, #715 stage D step 3) the far ground comes from it,
// for every tile of the city within the fog's reach of the camera (past the line's own ground too), and no tile is
// decoded for it; without it, from each tile's lookup as it is decoded.
// `?keepgeo` and `?bot` keep every tile, lookup and meshes: the checks read the whole line.
// The lookup (GroundTiles.lookup) is one index of the drawn triangles that cars, walkers, stops, kerbs, the camera and
// the lints read (#509); where no tile is held it answers null, and the 10 m grid answers (src/terrain.js useGroundLookup).
import { farTile } from './farGround.js';
import { FAR_MARGIN } from './weather.js';
import { failed } from './deployState.js';
import { patient, patience, note } from './patient.js';

export const LOOKUP_CELL = 16; // m: a tile's lookup grid
export const WINDOW_NEAR = 400; // m: the detail round the camera and the route ahead; past it the far ground (#30)
export const COARSE_STEP = 20; // m: the far ground's grid (it divides the tile: its border points are the neighbour's)
export const WINDOW_AHEAD = 1000; // m of route ahead of the tram held, as round the camera (larger, not too greedy:
// maintainer, 2026-11-17)
export const WINDOW_STEP = 100; // m: the route ahead read this often
export const WINDOW_KEEP = 250; // m past the window a tile is dropped (so a tile at its edge is not loaded and dropped in turn)
export const WINDOW_EVERY = 250; // ms: the window looked at this often
export const RETRY_FIRST = 1000; // ms: a tile that failed is asked for again after this, doubling up to RETRY_MAX (#711)
export const RETRY_MAX = 60000;

// The ground from the city's tile files (data/tiles/NAME.ground.bin, tools/tile_file.py, #715 stage D step 2; the
// line's own ground file went, #1145): no file is fetched whole, each tile's when it is asked for. The tiles are the line's own
// (data/lineN.ground.json lists them: the world is still placed on every one at load, until its layers carry their
// heights from the build), their files the city's: a city tile holds every line's tracks and the survey whole. The
// classes' draw and area names are the index's (data/tiles.json), over every tile.
export async function fetchGroundTiles(load, lineId) {
  if (lineId === null) {
    // (no line: every tile of the city that has ground, review mode on the city's tiles, src/cityMain.js, #1107)
    const ir = await load.get('data/tiles.json');
    if (!ir.ok) throw new Error(`no tiles to stream (data/tiles.json ${ir.status})`);
    const index = await ir.json(), g = index.layers.ground;
    const tiles = index.tiles.filter((t) => t.ground).map((t) => ({ name: t.name, e: t.e, n: t.n, bytes: t.ground.bytes, digest: t.ground.digest }));
    return { layout: { tile: index.tile, origin: index.origin, unit: index.unit, classes: g.classes, draw: g.draw, area: g.area, track: g.track, tiles },
      lineLayout: null, buffer: null, graph: index.graph, index };
  }
  const [jr, ir] = await Promise.all([load.get(`data/line${lineId}.ground.json`), load.get('data/tiles.json')]);
  if (!jr.ok || !ir.ok) throw new Error(`line ${lineId}: no tiles to stream (data/line${lineId}.ground.json ${jr.status}, data/tiles.json ${ir.status})`);
  const line = await jr.json(), index = await ir.json(), g = index.layers.ground;
  const at = new Map(index.tiles.map((t) => [t.name, t]));
  const tiles = line.tiles.map((t) => {
    const c = at.get(t.name);
    if (!c?.ground) throw new Error(`line ${lineId}: the city has no ground tile ${t.name} (data/tiles.json): python -P -E tools/rebuild.py`);
    return { name: t.name, e: t.e, n: t.n, bytes: c.ground.bytes, digest: c.ground.digest };
  });
  const layout = { tile: index.tile, origin: index.origin, unit: index.unit, classes: g.classes, draw: g.draw, area: g.area, track: g.track, tiles };
  return { layout, lineLayout: line, buffer: null, graph: index.graph, index };
}

const TILE_MAGIC = 0x4c544754; // 'TGTL' (tools/tile_file.py)

// A tile's file read: { bytes: the payload, layout: its header's }
export function readTile(buffer, name) {
  const dv = new DataView(buffer);
  if (dv.getUint32(0, true) !== TILE_MAGIC || dv.getUint32(4, true) !== 1) throw new Error(`ground tile ${name}: not a tile's file of version 1`);
  const hlen = dv.getUint32(8, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 12, hlen)));
  return { bytes: buffer.slice(12 + hlen), layout: head.layout, graph: head.graph };
}

// the window's points: where the camera is (x, y), then the route ahead of s every WINDOW_STEP to WINDOW_AHEAD
export function windowPoints(at, route, s) {
  const pts = [at];
  if (route) for (let d = 0; d <= WINDOW_AHEAD; d += WINDOW_STEP) { const p = route.at(Math.min(route.length, s + d)); pts.push([p.x, p.y]); }
  return pts;
}

// A few workers, each job to the least busy (src/groundWorker.js). One that broke, whose script did not come, or that has
// jobs and says nothing for `patience.work` s (#1590: the system may end a worker without a word, and its jobs were waited
// for in vain) is replaced, and its jobs fail as `again`: a tile's is done once more (_want)
class Pool {
  constructor(n, init) {
    this.wait = new Map();
    this.id = 0;
    this.init = init;
    this.replaced = 0;
    this.ws = Array.from({ length: n }, () => this.hire());
  }
  hire() {
    const w = new Worker(new URL('./groundWorker.js', import.meta.url), { type: 'module' });
    w.busy = 0;
    w.quiet = 0; // (ms since its last answer while it has jobs)
    w.onmessage = ({ data }) => { const j = this.wait.get(data.id); if (!j) return; this.wait.delete(data.id); w.busy--; w.quiet = 0; j.res(data); };
    w.onerror = (e) => { e.preventDefault?.(); w.dead = true; if (w.busy) this.replace(w, e.message || 'its script did not come'); };
    w.postMessage({ init: this.init });
    if (this.pattern) w.postMessage({ pattern: this.pattern });
    return w;
  }
  // the look the tiles' track pattern is laid out for from now on (src/trackPattern.js), told to each worker and to those hired later
  lay(pattern) {
    this.pattern = pattern;
    for (const w of this.ws) if (!w.dead) w.postMessage({ pattern });
  }
  replace(w, why) {
    const i = this.ws.indexOf(w);
    if (i < 0) return;
    w.terminate();
    this.ws[i] = { busy: 0, dead: true }; // (the next job hires: run)
    this.replaced++;
    note('src/groundWorker.js', why, this.replaced);
    for (const [id, j] of this.wait) if (j.w === w) { this.wait.delete(id); j.rej(Object.assign(new Error(`the ground's worker: ${why}`), { again: true })); }
  }
  // (a look counts 2 s at the most, as the files' clock: the page's own work is not the worker's silence)
  watch() {
    if (this.clock) return;
    let last = performance.now();
    this.clock = setInterval(() => {
      const now = performance.now(), dt = Math.min(now - last, 2000);
      last = now;
      if (!this.wait.size) { clearInterval(this.clock); this.clock = null; return; }
      for (const w of [...this.ws]) if (w.busy && (w.quiet += dt) > 1000 * patience.work) this.replace(w, `no answer for ${patience.work} s`);
    }, 1000);
  }
  run(msg, transfer) {
    let w = this.ws.reduce((a, b) => (b.busy < a.busy ? b : a));
    if (w.dead) w = this.ws[this.ws.indexOf(w)] = this.hire();
    if (!w.busy++) w.quiet = 0;
    this.watch();
    msg.id = ++this.id;
    return new Promise((res, rej) => { this.wait.set(msg.id, { res, rej, w }); w.postMessage(msg, transfer); });
  }
}

// The draw names per class: '' first (a tile that names none of a class's triangles draws them as '', its index 0)
function drawNames(layout) {
  const out = {};
  for (const name of Object.keys(layout.classes)) out[name] = ['', ...(layout.draw?.[name] || []).filter((d) => d !== '')];
  return out;
}

// The ground's tiles: which are held, their lookups and meshes. `make(meshes, box)` (src/groundDraw.js attachGround) turns a
// tile's mesh arrays into the scene's meshes and returns them, `drop(meshes)` takes them out; `makeCoarse(coarse, box)`
// makes a tile's far ground (#30), kept for every tile and hidden while its detail is drawn (the road tunnels' mouths are
// in the file, tools/ground_mesh.py fit_mouths, #682). A tile's meshes wait in `ready` and
// join the scene one a frame (flush), nearest first, so their uploads to the GPU fall in different frames.
export class GroundTiles {
  constructor(file, styles, keep = false, far = null) {
    const L = (this.layout = file.layout);
    this.bytes = file.buffer ? new Uint8Array(file.buffer) : null; // (null: each tile from its own file, fetchGroundTiles)
    this.graph = file.graph || null;
    this.files = new Map(); // key -> the promise of a tile's file { bytes, layout } (the city's tile files)
    this.fetched = { tiles: 0, bytes: 0 }; // (what streamed: tools/bench/ground_tiles.py)
    this.keep = keep;
    this.far = far; // (the city's far file, src/farGround.js readFar, or null)
    this.styles = styles;
    this.T = L.tile;
    [this.E0, this.N0] = L.origin;
    this.tiles = new Map(L.tiles.map((t) => [`${t.e},${t.n}`, t]));
    this.lookups = new Map(); // key -> GroundLookup
    this.waiting = new Map(); // key -> what waits for that tile's lookup (later)
    this.drawn = new Map(); // key -> the scene's meshes
    this.coarse = new Map(); // key -> the far ground's mesh (or, before the world is built, its arrays)
    this.ready = []; // [key, mesh arrays]: made one a frame
    this.busy = new Map(); // key -> the job's promise
    this.failed = new Map(); // key -> { n, next, error }: a tile whose job failed, not asked for again before `next` (#711)
    this.onFail = null; // (key, failed): told of each failure (src/main.js: the performance log)
    this.onMade = null; // (kind 'tile' or 'far', key, ms): told of each tile's meshes made here (the frame log's events, #1225)
    // (#1225 step 4) each tile's way, timed as it is made: { key, fetch (ms from asked to its files in hand: its own and its
    // neighbours', fetched or kept), worker (the worker's own decoding), queue (back from the worker less that: the wait for
    // a free worker and the message), wait (in `ready` for its frame), make, total (asked to made) }; `way` holds the times of
    // the tiles on their way (asked, files, back, the worker's ms)
    this.onWay = null;
    this.way = new Map();
    this.pool = new Pool(Math.max(1, Math.min(4, (navigator.hardwareConcurrency || 4) - 1)),
      { styles, names: drawNames(L), cell: LOOKUP_CELL, unit: L.unit, tile: L.tile });
    this.lookup = new TiledLookup(this);
    this.times = { decode: 0, lookup: 0, meshes: 0, jobs: 0, make: 0, makeMax: 0 }; // (ms: the workers', the page thread's)
    this.make = this.drop = this.makeCoarse = null;
    this.trim = false; // (set once the world is built and placed: from then on the window drops tiles)
    this.last = -Infinity;
  }
  keyAt(x, y) { return `${Math.floor((x + this.E0) / this.T)},${Math.floor((y + this.N0) / this.T)}`; }
  box(t) { return [t.e * this.T - this.E0, t.n * this.T - this.N0]; }
  boxOf(key) { const [e, n] = key.split(',').map(Number); return [e * this.T - this.E0, n * this.T - this.N0]; }
  // a tile's blob and layout, a copy to hand to a worker: sliced from the line's file, or its own file fetched (once:
  // kept while the window holds the tile or a neighbour, update; the digest in the address, so a browser's copy of a
  // tile a batch did not change still serves)
  blob(t) {
    if (this.bytes) return Promise.resolve({ bytes: this.bytes.slice(t.offset, t.offset + t.bytes).buffer, layout: t.layout });
    const key = `${t.e},${t.n}`;
    if (!this.files.has(key)) {
      const p = patient(`data/tiles/${t.name}.ground.bin?d=${t.digest}`).then((r) => {
        if (!r.ok) throw new Error(`data/tiles/${t.name}.ground.bin: HTTP ${r.status}`);
        const f = readTile(r.bytes.buffer, t.name);
        if (this.graph && f.graph !== this.graph) throw new Error(`ground tile ${t.name}: graph build ${f.graph}, the index's ${this.graph}`);
        this.fetched.tiles++;
        this.fetched.bytes += t.bytes;
        return f;
      });
      p.catch(() => this.files.delete(key)); // (asked for again at the next try)
      this.files.set(key, p);
    }
    return this.files.get(key).then((f) => ({ bytes: f.bytes.slice(0), layout: f.layout }));
  }
  // the detail's reach: WINDOW_NEAR, or the fog's end when nearer (past it nothing is seen)
  reach(fog) { return Math.min(WINDOW_NEAR, fog); }
  // a tile's lookup (the first time with its far ground) and (`meshes`) its meshes, with its neighbours' blobs for the
  // normals on its border
  async _job(key, meshes) {
    const t = this.tiles.get(key), lookup = !this.lookups.has(key), around = [], w = meshes && this.onWay ? { ask: performance.now() } : null;
    if (meshes) {
      for (let de = -1; de <= 1; de++) for (let dn = -1; dn <= 1; dn++) {
        const r = (de || dn) && this.tiles.get(`${t.e + de},${t.n + dn}`);
        if (r) around.push(r);
      }
    }
    const [own, ...ring] = await Promise.all([t, ...around].map((r) => this.blob(r)));
    if (w) w.files = performance.now();
    const coarse = lookup && !this.keep && !this.far && !this.coarse.has(key) ? COARSE_STEP : 0;
    return this.pool.run({ bytes: own.bytes, layout: own.layout, box: this.box(t), ring, lookup, meshes, coarse },
      [own.bytes, ...ring.map((r) => r.bytes)]).then((r) => {
      for (const k of ['decode', 'lookup', 'meshes']) this.times[k] += r.times[k];
      this.times.jobs++;
      if (r.lookup) {
        const lk = new GroundLookup(r.lookup);
        this.lookups.set(key, lk);
        const w = this.waiting.get(key);
        this.waiting.delete(key);
        for (const { fn } of w || []) fn();
      }
      if (r.coarse) this._coarse(key, r.coarse);
      if (r.meshes) {
        if (w) { w.back = performance.now(); w.work = r.times.decode + r.times.lookup + r.times.meshes; this.way.set(key, w); }
        if (r.patterned) r.meshes.patterned = true; // (src/groundDraw.js attachGround)
        this.ready.push([key, r.meshes]);
      }
    });
  }
  _coarse(key, c) {
    if (!this.makeCoarse || !c.idx.length) { this.coarse.set(key, c); return; }
    const t0 = performance.now(), m = this.makeCoarse(c, this.boxOf(key));
    m.visible = !this.drawn.has(key);
    this.coarse.set(key, m);
    this.onMade?.('far', key, performance.now() - t0);
  }
  // The far ground from the city's far file: each of its tiles within `r` of `at` (the camera; r the fog's end, taken
  // to the far plane past it: src/weather.js FAR_MARGIN) a far mesh, made here from the file's grid (src/farGround.js
  // farTile), those past r + WINDOW_KEEP dropped once the world is placed (trim). Nothing past the far plane is drawn:
  // the landmarks' own pass is (src/landmarks.js). A tile drawn in detail keeps its far mesh hidden (_make, update).
  farUpdate(at, r) {
    if (!this.far || this.keep) return;
    r *= FAR_MARGIN;
    const has = (k) => this.far.at.has(k);
    for (const k of this.near([at], r, has)) {
      if (this.coarse.has(k)) continue;
      const c = farTile(this.far, k, this.styles);
      if (c && c.idx.length) this._coarse(k, c);
    }
    if (!this.trim) return;
    const hold = this.near([at], r + WINDOW_KEEP, has);
    for (const [k, c] of this.coarse) {
      if (hold.has(k)) continue;
      if (c.isObject3D && this.drop) this.drop([c]);
      this.coarse.delete(k);
    }
  }
  // the far ground's arrays that came before the world was built (src/groundDraw.js attachGround)
  flushCoarse() { for (const [k, c] of this.coarse) if (c.idx) this._coarse(k, c); }
  _make(key, ms) {
    if (this.drawn.has(key) || !this.make) return;
    const t0 = performance.now(), box = this.box(this.tiles.get(key));
    this.drawn.set(key, this.make(ms, box));
    const c = this.coarse.get(key);
    if (c && c.isObject3D) c.visible = false;
    const dt = performance.now() - t0;
    this.times.make += dt;
    this.times.makeMax = Math.max(this.times.makeMax, dt);
    this.onMade?.('tile', key, dt);
    const w = this.way.get(key);
    if (w) {
      this.way.delete(key);
      this.onWay?.({ key, fetch: w.files - w.ask, worker: w.work, queue: Math.max(0, w.back - w.files - w.work), wait: t0 - w.back, make: dt, total: t0 + dt - w.ask });
    }
  }
  // one tile's meshes into the scene (each frame); drain(): all that are ready (the load, the benches)
  flush() { if (this.ready.length) this._make(...this.ready.shift()); }
  drain() { while (this.ready.length) this._make(...this.ready.shift()); }
  // a tile's job; it resolves when the job fails too: the tile is noted in `failed`, its far ground stays drawn, and the
  // window asks for it again only after a pause that doubles with each failure (it was asked for every 250 ms, #711)
  _want(key, meshes) {
    if (this.busy.has(key)) return this.busy.get(key);
    const p = this._job(key, meshes).catch((e) => { if (e.again) return this._job(key, meshes); throw e; }).then(() => { this.failed.delete(key); }, (e) => this._fail(key, e))
      .finally(() => this.busy.delete(key));
    this.busy.set(key, p);
    return p;
  }
  _fail(key, e) {
    const f = this.failed.get(key) || { n: 0 };
    f.n++;
    f.next = performance.now() + Math.min(RETRY_MAX, RETRY_FIRST * 2 ** (f.n - 1));
    f.error = String(e?.message || e);
    this.failed.set(key, f);
    console.warn(`ground tile ${key} failed (${f.n}×), asked again in ${Math.round(f.next - performance.now())} ms:`, f.error);
    if (this.onFail) this.onFail(key, f);
    failed('tile'); // (the host read again, #1459: at the next pause when a ride is driven)
  }
  // every tile's lookup (the world is placed on it) and its far ground; a tile that fails stops the load (the world
  // would stand on the 10 m grid there)
  async loadLookups() {
    await Promise.all([...this.tiles.keys()].map((k) => this._want(k, false)));
    if (this.failed.size) {
      const [k, f] = this.failed.entries().next().value;
      throw new Error(`ground tile ${k} (${this.failed.size} failed): ${f.error}`);
    }
  }
  // The simulation's tiles (src/networkFeed.js sync, #1193): their lookups decoded and kept whatever the window drops, the
  // set taken once all are in. heldHeight reads only those: what the city's cars and walkers stand on at a step then depends
  // on where the feed was synced, not on what the camera had loaded (a drawn page's run and a check's of one seed parted,
  // city17 by 7 km, #1308's check)
  async hold(keys) {
    const want = new Set(keys.filter((k) => this.tiles.has(k)));
    await Promise.all([...want].map((k) => (this.lookups.has(k) ? null : this._want(k, false))));
    this.pinned = want;
  }
  heldHeight(x, y) {
    const k = this.keyAt(x, y);
    if (!this.pinned?.has(k)) return null;
    const lk = this.lookups.get(k);
    return lk ? lk.height(x, y, true) : null;
  }
  // fn() now where (x, y)'s tile holds its lookup, else once it comes (the window reaches it); where the file has no tile
  // there, now (the 10 m grid answers). What Start places off the track settles on the drawn ground this way, without
  // reading a lookup past the window (#658)
  later(x, y, fn, owner = null) {
    const k = this.keyAt(x, y);
    if (this.lookups.has(k) || !this.tiles.has(k)) { fn(); return; }
    if (!this.waiting.has(k)) this.waiting.set(k, []);
    this.waiting.get(k).push({ fn, owner });
  }
  // Off-route tiles may never load. Their signal placements would keep an entire ride alive.
  cancelLater(owner) {
    for (const [k, list] of this.waiting) {
      let n = 0;
      for (const entry of list) if (entry.owner !== owner) list[n++] = entry;
      if (n) list.length = n;
      else this.waiting.delete(k);
    }
  }
  // the tiles whose square comes within `r` of a point, nearest the first point first; `has`: which tiles there are (the
  // ground file's, or the far file's)
  near(points, r, has = (k) => this.tiles.has(k)) {
    const out = new Map(), [x0, y0] = points[0] || [0, 0];
    for (const [x, y] of points) {
      const e0 = Math.floor((x - r + this.E0) / this.T), e1 = Math.floor((x + r + this.E0) / this.T);
      const n0 = Math.floor((y - r + this.N0) / this.T), n1 = Math.floor((y + r + this.N0) / this.T);
      for (let e = e0; e <= e1; e++) for (let n = n0; n <= n1; n++) {
        const k = `${e},${n}`;
        if (out.has(k) || !has(k)) continue;
        const bx = e * this.T - this.E0, by = n * this.T - this.N0;
        const dx = Math.max(bx - x, 0, x - bx - this.T), dy = Math.max(by - y, 0, y - by - this.T);
        if (dx * dx + dy * dy <= r * r) out.set(k, Math.hypot(bx + this.T / 2 - x0, by + this.T / 2 - y0));
      }
    }
    return new Set([...out].sort((a, b) => a[1] - b[1]).map((e) => e[0]));
  }
  // The window: the tiles within `r` of the points held with their lookup and meshes; with `trim`, those past
  // r + WINDOW_KEEP dropped (their far ground shown again). Resolves when the window's tiles are ready (made by flush).
  // (#657 kept every lookup while Start read the survey along the whole line, 48-120 MB; it reads none since #658)
  // each(): after each tile's job (settle's progress)
  update(points, r, each = null) {
    const want = this.keep ? new Set(this.tiles.keys()) : this.near(points, r), jobs = [], queued = new Set(this.ready.map((e) => e[0]));
    const now = performance.now();
    for (const k of want) {
      if (this.drawn.has(k) || queued.has(k) || this.failed.get(k)?.next > now) continue;
      const p = this._want(k, true);
      jobs.push(each ? p.then(each) : p);
    }
    if (this.trim && !this.keep) {
      const hold = this.near(points, r + WINDOW_KEEP);
      this.ready = this.ready.filter((e) => hold.has(e[0]) || (this.way.delete(e[0]), false));
      for (const [k, ms] of this.drawn) {
        if (hold.has(k) || this.busy.has(k)) continue;
        this.drop(ms);
        this.drawn.delete(k);
        const c = this.coarse.get(k);
        if (c && c.isObject3D) c.visible = true;
      }
      for (const k of this.lookups.keys()) if (!hold.has(k) && !this.busy.has(k) && !this.pinned?.has(k)) this.lookups.delete(k);
      // (a tile's file is kept a tile farther: the window's tiles read their neighbours' for the normals on their border)
      if (this.files.size) { const keep = this.near(points, r + WINDOW_KEEP + this.T); for (const k of this.files.keys()) if (!keep.has(k) && !this.busy.has(k)) this.files.delete(k); }
    }
    return Promise.all(jobs);
  }
  // each frame (src/main.js): a tile's meshes into the scene; every WINDOW_EVERY ms the window round the camera and the
  // route ahead of the tram, within the detail's reach
  tick(now, camera, route, s, fog) {
    this.flush();
    if (now - this.last < WINDOW_EVERY) return;
    this.last = now;
    this.update(windowPoints([camera.position.x, -camera.position.z], route, s), this.reach(fog)).catch((e) => console.error('ground tiles', e));
    this.farUpdate([camera.position.x, -camera.position.z], fog);
  }
  // the window's tiles in the scene: their jobs waited for and all their meshes made at once (the load, Start, #711);
  // progress(done, total) after each job; `fog`: the far ground's reach round the first point (the city's far file).
  // Returns the tiles asked for
  async settle(points, r, progress = null, fog = 0) {
    if (fog && points.length) this.farUpdate(points[0], fog);
    let done = 0, total = 0;
    const p = this.update(points, r, () => { done++; if (progress) progress(done, total); });
    total = this.busy.size;
    if (progress && total) progress(0, total);
    await p;
    this.drain();
    return total;
  }
  // what is held now (the window's measure, tools/bench/ground_tiles.py)
  held() {
    const size = (ms) => {
      let tris = 0, bytes = 0;
      for (const m of ms) {
        const g = m.geometry;
        tris += g.index.count / 3;
        for (const a of Object.values(g.attributes)) bytes += a.count * a.itemSize * 4;
        bytes += g.index.count * 4;
      }
      return [tris, bytes];
    };
    let tris = 0, bytes = 0, ctris = 0, cbytes = 0;
    for (const ms of this.drawn.values()) { const [t, b] = size(ms); tris += t; bytes += b; }
    const coarse = [...this.coarse.values()].filter((c) => c.isObject3D);
    [ctris, cbytes] = size(coarse);
    let lk = 0;
    for (const l of this.lookups.values()) for (const k of ['start', 'tris', 'tv', 'ta', 'tk', 'vx', 'vy', 'vz']) lk += l[k].byteLength;
    return { fetched: this.fetched.tiles, fetchedMB: this.fetched.bytes / 1e6, files: this.files.size, tiles: this.tiles.size, drawn: this.drawn.size, lookups: this.lookups.size, triangles: tris, meshMB: bytes / 1e6, lookupMB: lk / 1e6,
      coarse: coarse.length, coarseShown: coarse.filter((c) => c.visible).length, coarseTriangles: ctris, coarseMB: cbytes / 1e6 };
  }
}

// The held tiles' lookups as one (GroundLookup's answers; null where no tile is held)
class TiledLookup {
  // (missed: the reads where the file has a tile but its lookup is not held, answered by the 10 m grid or the layers
  // instead: what a player's streamed page reads that the checks' ?keepgeo page does not, tools/headless.py --player, #710)
  constructor(g) { this.g = g; this.hitZ = 0; this.missed = { reads: 0, tiles: new Set(), at: [] }; }
  _at(x, y) {
    const k = this.g.keyAt(x, y), lk = this.g.lookups.get(k);
    if (lk) return lk;
    if (this.g.tiles.has(k)) {
      const m = this.missed;
      m.reads++;
      if (!m.tiles.has(k)) { m.tiles.add(k); if (m.at.length < 20) m.at.push([Math.round(x), Math.round(y)]); }
    }
    return null;
  }
  height(x, y) { const lk = this._at(x, y); if (!lk) return null; const z = lk.height(x, y); this.hitZ = lk.hitZ; return z; }
  survey(x, y) { const lk = this._at(x, y); if (!lk) return null; const v = lk.survey(x, y); this.hitZ = lk.hitZ; return v; }
  kind(x, y) { const lk = this._at(x, y); if (!lk) return null; const v = lk.kind(x, y); this.hitZ = lk.hitZ; return v; }
  bedOffSurvey(x, y) { const lk = this._at(x, y); return lk ? lk.bedOffSurvey(x, y) : null; }
  covered(x, y) { const lk = this._at(x, y); return lk ? lk.covered(x, y) : false; }
  surveyNear(x, y, r, fn) { for (const k of this.g.near([[x, y]], r)) this.g.lookups.get(k)?.surveyNear(x, y, r, fn); }
  // the held tiles' own lookups (the lints, the mouths)
  parts() { return [...this.g.lookups.values()]; }
}

// The drawn ground at (x, y): the triangle holding the point (the highest where several do: a kerb's top at its edge),
// its plane's height there and the survey's class under it (src/terrain.js DtmSurface asks it for its ground level).
export class GroundLookup {
  constructor(lk) {
    Object.assign(this, lk);
    this.coverSet = new Set(lk.cover);
    this.hitZ = 0;
  }
  // Traffic repeatedly samples the same dense 16 m cells. Mark the 4 x 4 subcells
  // each triangle can touch in two bytes, only for cells traffic actually visits.
  _mask(k, i, j) {
    const { start, vx, vy, tv, tris } = this, first = start[k], n = start[k + 1] - first;
    const masks = new Uint16Array(n), scale = 4 / this.cell;
    // Include a millimetre at each edge, more than two negative barycentric
    // weights of 1e-7 across even a full 500 m tile. Keep original triangle order.
    for (let s = 0; s < n; s++) {
      const t = 3 * tris[first + s], a = tv[t], b = tv[t + 1], c = tv[t + 2];
      const x0 = Math.max(0, Math.floor((Math.min(vx[a], vx[b], vx[c]) - 0.001) * scale) - i * 4);
      const x1 = Math.min(3, Math.floor((Math.max(vx[a], vx[b], vx[c]) + 0.001) * scale) - i * 4);
      const y0 = Math.max(0, Math.floor((Math.min(vy[a], vy[b], vy[c]) - 0.001) * scale) - j * 4);
      const y1 = Math.min(3, Math.floor((Math.max(vy[a], vy[b], vy[c]) + 0.001) * scale) - j * 4);
      const row = (2 << x1) - (1 << x0);
      for (let y = y0; y <= y1; y++) masks[s] |= row << (4 * y);
    }
    return masks;
  }
  // (the triangle, its height in this.hitZ; -1 off the ground)
  _find(x, y, traffic = false) {
    const px = x - this.x0, py = y - this.y0, i = Math.floor(px / this.cell), j = Math.floor(py / this.cell);
    if (i < 0 || j < 0 || i >= this.nx || j >= this.ny) return -1;
    const { vx, vy, vz, tv, tris } = this, k = j * this.nx + i;
    let best = -1, bz = 0;
    const first = this.start[k], end = this.start[k + 1];
    let mask, bit;
    if (traffic && end - first >= 24) {
      const cells = this.masks ||= [];
      mask = cells[k] ||= this._mask(k, i, j);
      bit = 1 << ((Math.floor(px * 4 / this.cell) & 3) + 4 * (Math.floor(py * 4 / this.cell) & 3));
    }
    for (let s = first; s < end; s++) {
      if (mask && !(mask[s - first] & bit)) continue;
      const t = 3 * tris[s], a = tv[t], b = tv[t + 1], c = tv[t + 2];
      const ax = vx[a], ay = vy[a], bx = vx[b], by = vy[b], cx = vx[c], cy = vy[c];
      const d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
      if (!d) continue;
      const w0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / d, w1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / d;
      const w2 = 1 - w0 - w1, eps = -1e-7;
      if (w0 < eps || w1 < eps || w2 < eps) continue;
      const z = w0 * vz[a] + w1 * vz[b] + w2 * vz[c];
      if (best < 0 || z > bz) { best = tris[s]; bz = z; }
    }
    this.hitZ = bz;
    return best;
  }
  height(x, y, traffic = false) { return this._find(x, y, traffic) < 0 ? null : this.hitZ; }
  // the survey at (x, y): { z, c } (its class: 'road', 'sidewalk', …), null where the ground is not the survey's
  survey(x, y) {
    const t = this._find(x, y);
    return t < 0 || !this.ta[t] ? null : { z: this.hitZ, c: this.areas[this.ta[t]] };
  }
  // the file's class at (x, y) ('terrain', 'survey', 'bed', 'plot'), its height in this.hitZ; null off the ground
  kind(x, y) {
    const t = this._find(x, y);
    return t < 0 ? null : this.kinds[this.tk[t]];
  }
  // the height of a track's bed at (x, y) where the ground there is a bed off the survey, else null
  bedOffSurvey(x, y) {
    const t = this._find(x, y);
    return t >= 0 && !this.ta[t] && this.kinds[this.tk[t]] === 'bed' ? this.hitZ : null;
  }
  // each survey triangle with a corner within r of (x, y), once: fn(class, [x, y, z] × 3) (review's class layer)
  surveyNear(x, y, r, fn) {
    const { vx, vy, vz, tv, ta, tris, start } = this, px = x - this.x0, py = y - this.y0, r2 = r * r, seen = new Set();
    const i0 = Math.max(0, Math.floor((px - r) / this.cell)), i1 = Math.min(this.nx - 1, Math.floor((px + r) / this.cell));
    const j0 = Math.max(0, Math.floor((py - r) / this.cell)), j1 = Math.min(this.ny - 1, Math.floor((py + r) / this.cell));
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const k = j * this.nx + i;
      for (let s = start[k], e = start[k + 1]; s < e; s++) {
        const t = tris[s];
        if (!ta[t] || seen.has(t)) continue;
        seen.add(t);
        const c = [tv[3 * t], tv[3 * t + 1], tv[3 * t + 2]];
        if (!c.some((v) => (vx[v] - px) ** 2 + (vy[v] - py) ** 2 <= r2)) continue;
        fn(this.areas[ta[t]], c.map((v) => [vx[v] + this.x0, vy[v] + this.y0, vz[v]]));
      }
    }
  }
  // whether the survey describes the street in (x, y)'s 10 m cell at all (src/terrain.js TriIndex.covered)
  covered(x, y) { return this.coverSet.has(Math.floor(x / 10) * 100003 + Math.floor(y / 10)); }
}
