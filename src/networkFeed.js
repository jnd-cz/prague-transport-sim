// SPDX-License-Identifier: AGPL-3.0-or-later
// The tiles' `network` layers as the simulation reads them (#1192, #1304): the walkers' footways (src/footways.js) and
// the lanes' heights (src/roadHeights.js) get the layers of the tiles within REACH m of a place, and only those. Before,
// they came with the tiles the scenery loads round the camera, as each file arrived: which footways a walker had at a
// step was a matter of the network's timing, and one seed's run differed from the next (line 22 seed 1 in autumn on the
// second pack: late 779 s, then 286 s, the walkers parting at 171 s, the tiles held at 110 s at Low).
//
// sync(x, y) settles the set: it loads what is missing (the tile's objects file, its `network` layer) and then hands the
// sinks each tile come into reach and each one gone, in the tiles' order, so the set at a step depends only on where
// sync was called. The checks call it at fixed steps (the run's start, each chunk of a drive: tools/bench/u3.js); the page
// calls it each frame without waiting (`auto`), its tiles coming as they arrive, which no check reads.
import { readObjects } from './tileObjects.js';
import { readNetwork } from './tileNetwork.js';
import { patient } from './patient.js';

export const REACH = 700; // m round the place: the traffic's reach (420 m) and what a drive's chunk moves the tram (13 s)
const AHEAD = 450; // m past REACH loaded ahead (prefetch): a chunk of a check's drive, 20 s, at 80 km/h and more

export class NetworkFeed {
  // `index`: data/tiles.json as read; `sinks`: [{ set(key, layer or null) }]; `ground`: the ground's tiles
  // (src/groundFile.js GroundTiles) whose lookups the simulation reads, held round the same place (hold), or null
  constructor(index, sinks, ground = null) {
    this.sinks = sinks;
    this.network = index.layers?.network;
    this.ground = ground;
    this.tiles = new Map(index.tiles.filter((t) => t.network && t.objects).map((t) => [`${t.e},${t.n}`, t]));
    this.held = new Map();   // key -> layer: what the sinks have
    this.loaded = new Map(); // key -> layer: loaded, not handed yet or kept for a while
    this.pending = new Map(); // key -> its load under way (prefetch)
    this.auto = true;
    this.busy = 0;     // (syncs asked and not done)
    this.chain = null;
    this.counts = { files: 0, bytes: 0, syncs: 0 };
  }

  // the tiles whose box comes within REACH of (x, y), in their order
  want(x, y, r = REACH) {
    const out = [];
    for (const [key, t] of this.tiles) {
      const [x0, y0, x1, y1] = t.box, dx = Math.max(x0 - x, 0, x - x1), dy = Math.max(y0 - y, 0, y - y1);
      if (dx * dx + dy * dy <= r * r) out.push(key);
    }
    return out.sort();
  }

  async _load(key) {
    const t = this.tiles.get(key);
    const r = await patient(`data/tiles/${t.name}.objects.bin?d=${t.objects.digest}`);
    if (!r.ok) throw new Error(`${t.name}.objects.bin: HTTP ${r.status}`);
    const buf = r.bytes.buffer, f = readObjects(buf);
    this.counts.files++; this.counts.bytes += buf.byteLength;
    return f.layers.includes('network') ? readNetwork(f.layer('network'), t, this.network) : null;
  }

  // the set round (x, y): every tile in reach loaded, then handed over, the ones out of reach taken back
  async sync(x, y) {
    const keys = this.want(x, y), go = async () => {
      const missing = keys.filter((k) => !this.held.has(k) && !this.loaded.has(k));
      const got = await Promise.all(missing.map((k) => this.pending.get(k) ?? this._load(k)));
      missing.forEach((k, i) => this.loaded.set(k, got[i]));
      const keep = new Set(keys);
      for (const k of [...this.held.keys()].sort()) if (!keep.has(k)) { this.held.delete(k); for (const s of this.sinks) s.set(k, null); }
      for (const k of keys) {
        if (this.held.has(k)) continue;
        const layer = this.loaded.get(k);
        this.loaded.delete(k);
        this.held.set(k, layer);
        if (layer) for (const s of this.sinks) s.set(k, layer);
      }
      if (this.ground) await this.ground.hold([...this.ground.near([[x, y]], REACH)]);
      this.counts.syncs++;
    };
    // (one at a time, in the order asked: a frame's and a check's never interleave)
    const p = (this.chain || Promise.resolve()).then(go);
    this.chain = p.catch(() => {});
    this.busy = (this.busy || 0) + 1;
    try { await p; } finally { this.busy--; }
  }

  // ahead of the next sync (a check's drive watched on the page, tools/bench/city_run.js replayTo): the tiles within
  // REACH + AHEAD of (x, y) loaded and their ground lookups decoded, none handed over or held, so nothing the simulation
  // reads changes; the sync then waits only for what is late. Once the place has moved 50 m
  prefetch(x, y) {
    if (this.pre && Math.hypot(x - this.pre[0], y - this.pre[1]) < 50) return;
    this.pre = [x, y];
    const want = new Set(this.want(x, y, REACH + AHEAD));
    for (const k of [...this.loaded.keys()]) if (!want.has(k)) this.loaded.delete(k); // (behind: let go)
    for (const k of want) {
      if (this.held.has(k) || this.loaded.has(k) || this.pending.has(k)) continue;
      const p = this._load(k);
      this.pending.set(k, p);
      p.then((l) => { if (!this.held.has(k)) this.loaded.set(k, l); }, (e) => console.warn('the network feed ahead', e)).finally(() => this.pending.delete(k));
    }
    const G = this.ground;
    if (G) for (const k of G.near([[x, y]], REACH + AHEAD)) if (!G.lookups.has(k)) G._want(k, false);
  }

  // the page's frame: a sync round (x, y) started when none runs and the place has moved a tile's tenth (not awaited)
  frame(x, y) {
    if (!this.auto || this.busy) return;
    if (this.last && Math.hypot(x - this.last[0], y - this.last[1]) < 50) return;
    this.last = [x, y];
    this.sync(x, y).catch((e) => console.warn('the network feed', e));
  }
}
