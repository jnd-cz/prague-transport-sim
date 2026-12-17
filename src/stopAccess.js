// SPDX-License-Identifier: AGPL-3.0-or-later
// A run's stops and the city's walkers (#1203 step 3; docs/decisions/2026-12-10-city-traffic.md §6): the ways onto each run
// stop's platform, the accesses of the tiles' `network` layer (tools/tile_network.py: a walked edge within 5 m of a
// platform's outline, at its point nearest it) held by the traffic's footways (src/footways.js accesses). A walker whose way
// ends at one joins the stop's crowd; one getting off becomes a walker at the one nearest their door (src/rideGame.js
// _comeOnFoot, walkerOut).
//
// A stop's are those whose place lies along its platform (src/game.js platformEnds, MATCH_ALONG m past either end) on the
// platform's side of the track, up to its band's outer edge and ACCESS_REACH m on (the build's reach, the platform's own
// outline); the stop record does not name its platform (data/city.placement.json), so the place is what joins them. Those
// on the outline first (d 0), then the nearer. Read again as the tiles' footways change (Footways.version).
import { RAILS } from './traffic.js';

const MATCH_ALONG = 8;   // m past the platform's ends along the track
const ACCESS_REACH = 5;  // m: the build's reach from a platform's outline (tools/tile_network.py ACCESS_REACH)
const INSIDE = 1;        // m nearer the track than the band's inner edge (a platform's outline drawn to the kerb)

export class StopAccess {
  // traffic: the city's (src/traffic.js, its footways `foot`); game: the run's (src/rideGame.js: route, platformEnds)
  constructor(traffic, game) {
    this.traffic = traffic;
    this.game = game;
    this.version = -1;
    this.byStop = new Map();
    this.all = null;
  }

  // the accesses of a run stop: [{ walk, s (on it), x, y, d, along (the route's s), lat (m left of the track) }], or []
  of(st) {
    const foot = this.traffic.foot;
    if (!foot || !st.band) return [];
    if (foot.version !== this.version) { this.version = foot.version; this.byStop.clear(); this.all = null; }
    let out = this.byStop.get(st);
    if (!out) { out = this._match(st, (this.all ??= foot.accesses())); this.byStop.set(st, out); }
    // On a track crossing inside RAILS a walker goes on rather than waiting for the tram (#683).
    // At Lazarská that sent alighters straight back through their tram. Keep the platform match cached,
    // but check which crossings the actual set stands over each time (its length and stopping point vary).
    const { s, length } = this.game.tram;
    return out.filter((a) => !(a.walk.cross?.trk && -a.lat < RAILS && a.along >= s - length && a.along <= s));
  }

  // the stop's access nearest s along the route, or null
  near(st, s) {
    let best = null;
    for (const a of this.of(st)) if (!best || Math.abs(a.along - s) < Math.abs(best.along - s)) best = a;
    return best;
  }

  _match(st, all) {
    const route = this.game.route, [lo, hi] = this.game.platformEnds(st), mid = route.offset((lo + hi) / 2, 0);
    const far = (hi - lo) / 2 + MATCH_ALONG + st.band[1] + ACCESS_REACH, out = [];
    for (const a of all) {
      if (Math.hypot(a.x - mid.x, a.y - mid.y) > far) continue;
      // (its place along the track: the nearest of every metre, then of every 10 cm round it)
      let bs = lo, bd = Infinity;
      const near = (s) => { const p = route.offset(s, 0), d = (a.x - p.x) ** 2 + (a.y - p.y) ** 2; if (d < bd) { bd = d; bs = s; } };
      for (let s = lo - MATCH_ALONG; s <= hi + MATCH_ALONG; s += 1) near(s);
      for (let s = bs - 1; s <= bs + 1; s += 0.1) near(s);
      if (bs < lo - MATCH_ALONG || bs > hi + MATCH_ALONG) continue;
      const p = route.offset(bs, 0), lat = -(a.x - p.x) * p.hy + (a.y - p.y) * p.hx;
      // (the platform right of the track, as its crowd stands: src/game.js _spawnWalker's lat)
      if (-lat < st.band[0] - INSIDE || -lat > st.band[1] + ACCESS_REACH) continue;
      out.push({ walk: a.walk, s: a.s, x: a.x, y: a.y, d: a.d, along: bs, lat, platform: a.platform });
    }
    // (one access a walk and platform: the edge's runs in two tiles overlap, and an access is listed in its platform's tile)
    const seen = new Set();
    return out.sort((u, v) => u.d - v.d || u.along - v.along).filter((a) => {
      const k = `${a.platform},${Math.round(a.x * 10)},${Math.round(a.y * 10)}`;
      if (seen.has(k)) return false;
      seen.add(k);
      return true;
    });
  }
}
