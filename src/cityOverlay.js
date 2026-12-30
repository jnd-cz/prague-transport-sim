// SPDX-License-Identifier: AGPL-3.0-or-later
// The dev overlay on the city's page (F8, `?debug`; #1166): src/debugOverlay.js's markers, in its colours, from the city's
// files instead of a line's. Drawn over everything (no depth test) but the placeholders, which stand in the world.
//   along the ride's route (made again with it, src/rideLists.js):
//     magenta ball / bar   tram signal head / where the tram stops for it (s − 3)
//     white bar            a road, footway or crossing over the track (data/city.placement.json): its near edge
//     green bars / ball    platform start and end / where the tram front stops for passengers
//   every edge of the city's graph:
//     orange / olive /     track not from the current DTM (DI): OpenStreetMap / the archived DTMP axes / the
//       pink line          orthophoto (data/city.graph.json `src`), 0.4 m up
//     cyan / blue /        heights not measured on the track (data/city.heights.json `src`): the curve across a short
//       yellow / red line  hold / the maintainer's reviewed span / the lidar / the game's surface profile, 0.6 m up
//     red ball             a supplied height that is not used, where it would have the rail (`rejected`,
//                          tools/height_vertices.py, #1510)
//   on each tile the ground holds (the city's junction heads fetched with the first toggle):
//     cyan / yellow /      a car's stop line (data/city.heads.json `stopSrc`, on data/city.roads.json's edge): from an
//       white / blue /     OSM node / at the computed junction edge / at a zebra / a fact of data/truth.json /
//       green bar          back at the survey's signal before it (#1035)
//     yellow ball          a car's signal head (its pole)
//     upright line         what carries a signal head, a tram's, a car's or a walkers' (`carrier`, tools/signal_carriers.py,
//                          #1035; the ride does not draw it yet): white the survey's pole, blue the maintainer's, amber
//                          the rule's (orange: the survey has the junction and no signal there), red for review, up to the head's lower edge; from it the arm, magenta,
//                          and at the head a short green line the way it faces
//     lilac / white /      a road or footway over a track's tunnel (data/city.roads.json `over`, #449), no crossing
//       blue ball          there: on the survey's deck / on the ground over the tunnel / on a deck by a fact of
//                          data/truth.json; 1.5 m over the ground, 8 m where that is the floor under a deck
//     red line             a span's rope drawn to a wire it does not cross (src/tileOverhead.js `bent`, #1234)
//     posts, boxes         the feature kinds no model draws yet (src/features.js PLACEHOLDER), as the line's overlay
//     outlined strips      the carriageway's division (data/city.carriageway.json, tools/carriageway.py, #556; where the
//                          file is there): at each station of a road edge every strip's outline, half a station either
//                          way: white a driving lane, red one on the rails, amber a bus lane, green a cycle lane, blue
//                          parking (nobody drives there), grey a shoulder, violet the tram's space, dark green a median;
//                          a pink line across them a station divided as its street's picture was read, a short one where
//                          the reading weighs half (a guessed edge, deep shade), none where the rules divided it
//     lines along a lane   the city's lanes (data/city.lanes.json, tools/city_lanes.py, #1188; where the file is
//                          there): each lane's middle from station to station in its kind's colour (red where it lies
//                          on the rails), 0.35 m up; cyan curves the paths through the junctions (the build's, from a
//                          lane's end to the next lane's start), pink those from a lane whose arrow was read in the
//                          junction's picture (#1505), teal the joins where two edges meet
// Not here, the city's files having none yet: the lowered kerbs, OSM's stop-line nodes, what holds each standing car
// (the free ride has no traffic). The diagnostic speed boards are src/cityTrackSigns.js's, shown with this overlay.
import * as THREE from 'three';
import { PLACEHOLDER, yaw } from './features.js';
import { shelterOf } from './platforms.js';
import { PlacementAlong } from './placementAlong.js';
import { smoothPolyline } from './route.js';

const MM = 1000;
const TRACK_SRC = { osm: 0xff8c00, dtmp: 0x9acd32, ortho: 0xff66cc };
const HEIGHT_SRC = { curve: 0x22e5e5, review: 0x3a6cff, lidar: 0xe0c020, surface: 0xff3030 };
const STOP_SRC = { osm: 0x00ffff, edge: 0xffee00, zebra: 0xffffff, fact: 0x3a6cff, survey: 0x30d158 };
// a street lamp's colour by the rule that chose its type (tools/lamp_types.py `lampBy`, #1089): known from a
// photo magenta, the archive's decorative code orange, a street's yellow, the inner city's green, a park's cyan, a second
// record of one lamp, not drawn, dark grey. Over a roadway (tools/lamp_wires.py): hung on a wire by a hook, the archive's code, the
// orthophoto's reading or a photo blue; left out with its light kept, a column in the roadway nobody has seen red, one with no house
// to hang from brown and one the reading saw stand a few metres off its point pink; left out and dark, no lamp there today by the
// reading, dark red
const LAMP_BY = { fact: 0xff40ff, code: 0xff8c00, street: 0xffe066, inner: 0x40e060, park: 0x40d0ff, same: 0x404040, hook: 0x3a6cff, wall: 0x3a6cff, read: 0x3a6cff, photo: 0x3a6cff, roadway: 0xff3030, gone: 0xa01818, nowire: 0x8a5a2a, off: 0xff9ab0 };
// the division's strips by kind (tools/carriageway.py KINDS), and a driving lane on the rails
const STRIP = { drive: 0xe8e8e8, bus: 0xffb000, cycle: 0x3ad15b, parking: 0x3e9dff, shoulder: 0x8a8f98, tram: 0xc04bff, median: 0x2f6f3a };
const ON_RAILS = 0xff5a36;
const AS_READ = 0xff2fa0;
const CARRIER = { survey: 0xffffff, fact: 0x3a6cff, rule: 0xffb000 }, DOUBT = 0xff7020, REVIEW = 0xff3030, ARM = 0xff40ff, FACES = 0x40e060;
const OVER = { deck: 0xc8a2ff, ground: 0xffffff, fact: 0x3a6cff };
const BENT = 0xff3030; // (a rope to a wire it does not cross)
const CONNECTOR = 0x22e5e5, JOIN = 0x1f8f8f;

// a road edge's points (m) from data/city.roads.json (flat mm, each point after the first the difference from the one
// before, as the track graph's: src/trackGraph.js)
export function roadPoints(roads, e) {
  const f = roads.edges.xy[e], out = [];
  let x = 0, y = 0;
  for (let i = 0; i < f.length; i += 2) { x += f[i]; y += f[i + 1]; out.push([x / MM, y / MM]); }
  return out;
}
// an edge's line where the build laid it on its street (tools/street_lay.py `laid`: [m, x, y, ...] cm, the first
// absolute, then differences): its points and the metres along OSM's line each is at; a place along the edge keeps its
// metres along OSM's line and lies on the laid line there
export function laidLine(f) {
  const pts = [], m = [];
  let a = 0, x = 0, y = 0;
  for (let i = 0; i < f.length; i += 3) { a += f[i]; x += f[i + 1]; y += f[i + 2]; m.push(a / 100); pts.push([x / 100, y / 100]); }
  pts.m = m;
  return pts;
}
// the point `d` m along points `p` (OSM's metres on a laid line), and the heading there
export function along(p, d) {
  const m = p.m;
  for (let i = 1; i < p.length; i++) {
    const [ax, ay] = p[i - 1], [bx, by] = p[i], l = Math.hypot(bx - ax, by - ay), dm = m ? m[i] - m[i - 1] : l;
    if (d <= dm || i === p.length - 1) {
      const u = dm ? Math.min(1, Math.max(0, d / dm)) : 0;
      return { x: ax + (bx - ax) * u, y: ay + (by - ay) * u, hx: l ? (bx - ax) / l : 1, hy: l ? (by - ay) / l : 0 };
    }
    d -= dm;
  }
  return null;
}

// The same geometry in F8 and the network review. A gap marks the first point after a missing station.
export function laneLine(ed, L, ln) {
  const off = L.off[ln];
  const at = (d, o) => { const q = along(ed.pts, d); return q && [q.x + (q.hy * o) / 100, q.y - (q.hx * o) / 100]; };
  let lo = (L.from?.[ln] ?? 0) / 100, hi = (L.to?.[ln] ?? ed.len * 100) / 100;
  const pts = [];
  if (Array.isArray(off)) {
    // (its stations where it is there, between its two ends; a lane that begins along its edge begins half
    // a station before its first)
    const n = off.length, st = (k) => ((k + 0.5) * ed.len) / n, have = [], m = ed.pts.m;
    for (let k = 0; k < n; k++) if (off[k] !== null && off[k] !== undefined) have.push(k);
    if (have.length) {
      if (have[0] > 0) lo = Math.max(lo, st(have[0]) - ed.len / n / 2);
      if (have[have.length - 1] < n - 1) hi = Math.min(hi, st(have[have.length - 1]) + ed.len / n / 2);
      const offAt = (d) => {
        let i = 0;
        while (i < have.length - 1 && st(have[i + 1]) < d) i++;
        const k0 = have[i], k1 = have[Math.min(i + 1, have.length - 1)];
        // (a lane of a laid street goes on past its first and last station as through its two nearest:
        // tools/city_lanes.py `lane_span`)
        if (m && have.length > 1 && (d < st(have[0]) || d > st(have[have.length - 1]))) {
          const j = d < st(have[0]) ? 0 : have.length - 2, h0 = have[j], h1 = have[j + 1];
          return [off[h0] + ((off[h1] - off[h0]) * (d - st(h0))) / (st(h1) - st(h0)), j ? h1 : h0];
        }
        if (d <= st(k0) || k1 === k0) return [off[k0], k0];
        if (d >= st(k1)) return [off[k1], k1];
        const u = (d - st(k0)) / (st(k1) - st(k0));
        return [off[k0] + (off[k1] - off[k0]) * u, u < 0.5 ? k0 : k1];
      };
      if (hi - lo >= 0.5) {
        const [o0, k0] = offAt(lo), [o1, k1] = offAt(hi);
        pts.push({ p: at(lo, o0), k: k0, d: lo });
        for (const k of have) if (st(k) > lo + 0.01 && st(k) < hi - 0.01) pts.push({ p: at(st(k), off[k]), k, d: st(k) });
        // (a laid line's own points between the stations: its curve)
        if (m) for (const d of m) if (d > lo + 0.01 && d < hi - 0.01) { const [o, k] = offAt(d); pts.push({ p: at(d, o), k, d }); }
        if (m) pts.sort((u, v) => u.d - v.d);
        pts.push({ p: at(hi, o1), k: k1 });
      }
    }
  } else if (hi - lo >= 0.5) {
    pts.push({ p: at(lo, off), k: 0 });
    let d = 0;
    for (let i = 1; i < ed.pts.length - 1; i++) {
      d = ed.pts.m ? ed.pts.m[i] : d + Math.hypot(ed.pts[i][0] - ed.pts[i - 1][0], ed.pts[i][1] - ed.pts[i - 1][1]);
      if (d > lo + 0.01 && d < hi - 0.01) pts.push({ p: at(d, off), k: 0 });
    }
    pts.push({ p: at(hi, off), k: 0 });
  }
  let line = pts;
  if (L.smooth && pts.length > 2 && pts.every((q) => q.p)) {
    // (each smoothed point keeps the station and the gap of the line's piece it came from; its ends stay)
    const raw = pts.map((q) => q.p), cum = [0];
    for (let i = 1; i < raw.length; i++) cum.push(cum[i - 1] + Math.hypot(raw[i][0] - raw[i - 1][0], raw[i][1] - raw[i - 1][1]));
    const sm = smoothPolyline(raw, L.smooth[0], L.smooth[1]);
    let j = 0;
    line = sm.pts.map((q, i) => {
      while (j < raw.length - 2 && cum[j + 1] < sm.s[i]) j++;
      return { p: q, k: pts[j + 1].k, gap: pts[j + 1].k - pts[j].k > 1 };
    });
  }
  return line;
}

export function junctionLine(A, B, h, kn) {
  let p0, p1;
  if (h) { p0 = A[h[4] & 1 ? 1 : 0]; p1 = B[h[4] & 2 ? 1 : 0]; } else {
    let best = null;
    for (const p of A) for (const q of B) { const d = Math.hypot(p[0] - q[0], p[1] - q[1]); if (!best || d < best[0]) best = [d, p, q]; }
    [, p0, p1] = best;
  }
  if (Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) <= 0.3) return [];
  // (its pieces: [start, control, control, end]; one, or one between each two of its knots)
  const pieces = [];
  if (h && kn) {
    let a = p0, ca = [p0[0] + h[0] / 10, p0[1] + h[1] / 10];
    for (let j = 0; j < kn.length; j += 6) {
      const q = [kn[j] / 100, kn[j + 1] / 100];
      pieces.push([a, ca, [q[0] - kn[j + 2] / 10, q[1] - kn[j + 3] / 10], q]);
      a = q; ca = [q[0] + kn[j + 4] / 10, q[1] + kn[j + 5] / 10];
    }
    pieces.push([a, ca, [p1[0] + h[2] / 10, p1[1] + h[3] / 10], p1]);
  } else pieces.push([p0, h ? [p0[0] + h[0] / 10, p0[1] + h[1] / 10] : p0, h ? [p1[0] + h[2] / 10, p1[1] + h[3] / 10] : p1, p1]);
  const N = h ? 8 : 1;
  const points = [p0];
  for (const [b0, c1, c2, b1] of pieces) {
    for (let k = 1; k <= N; k++) {
      const u = k / N, v = 1 - u;
      const q = [v * v * v * b0[0] + 3 * v * v * u * c1[0] + 3 * v * u * u * c2[0] + u * u * u * b1[0],
        v * v * v * b0[1] + 3 * v * v * u * c1[1] + 3 * v * u * u * c2[1] + u * u * u * b1[1]];
      points.push(q);
    }
  }
  return points;
}

// `ctx`: { ride (src/freeRide.js), lists (src/rideLists.js, or null), placement (data/city.placement.json, or null), graph
// (src/trackGraph.js), graphFile and heights (data/city.graph.json and data/city.heights.json as read), tiles (the
// ground's GroundTiles), objects (src/tileObjects.js, or null), load (the page's loader: `get(url)`) }
export function createCityOverlay(scene, ctx) {
  const mats = {}, lineMats = {};
  const mat = (c) => (mats[c] ||= new THREE.MeshBasicMaterial({ color: c, depthTest: false, transparent: true, opacity: 0.9 }));
  const lineMat = (c) => (lineMats[c] ||= new THREE.LineBasicMaterial({ color: c, depthTest: false }));
  const geo = { ball: new THREE.SphereGeometry(0.9, 10, 8), bar: new THREE.BoxGeometry(3, 0.2, 0.6), wide: new THREE.BoxGeometry(5, 0.25, 0.6) };
  const { ride, graph, tiles } = ctx;
  let root = null, route = null, routeMade = -1, junctions = null, asked = false;
  // ground tile key -> { group, feats: whether its features were drawn, short: the file's tiles not held when it was drawn
  // under a marker of its own that reaches over the seam, left out for want of a height there }
  const perTile = new Map();
  // (what is drawn, by layer: the route's and the edges' as last made, the tiles' summed over the tiles drawn)
  let routeN = {}, edgeN = {};

  const dispose = (g) => g.traverse((o) => o.userData.dispose?.());
  const add = (g, shape, color, x, y, z, ry = 0) => {
    const m = new THREE.Mesh(geo[shape], mat(color));
    m.position.set(x, y, z);
    m.rotation.y = ry;
    m.renderOrder = 999;
    g.add(m);
  };
  // (a colour's polylines as one set of segments: one draw each, not one a stretch)
  const segments = (g, byColor) => {
    for (const [c, a] of byColor) {
      const line = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(a, 3)), lineMat(+c));
      line.renderOrder = 999;
      line.frustumCulled = false;
      line.userData.dispose = () => line.geometry.dispose();
      g.add(line);
    }
  };

  // what the ride's route meets: its signals, the roads and crossings over it, its stops
  function buildRoute() {
    const g = new THREE.Group(), L = ctx.lists, n = { signal: 0, conflict: 0, stop: 0 };
    const across = (s, shape, color, lift) => {
      const [x, y, z] = ride.at(s), [hx, hy] = ride.heading(s, 3);
      add(g, shape, color, x, z + lift, -y, Math.atan2(-hx, hy));
    };
    for (const sg of L?.signals || []) {
      const o = ride.offset(sg.s, -2.4); // (the head the page stands there, src/cityDrive.js setPosts)
      add(g, 'ball', 0xff00ff, o.x, o.z + 1.5, -o.y);
      across(sg.s - 3, 'wide', 0xff00ff, 0.3);
      n.signal++;
    }
    if (ctx.placement) {
      const A = new PlacementAlong(ride.route, { passes: true });
      for (const r of A.roads(ctx.placement.roads)) { across(r.s - (r.half || 1.5), 'wide', 0xffffff, 0.15); n.conflict++; }
      for (const s of A.crossings(ctx.placement.crossings)) { across(s - 2, 'wide', 0xffffff, 0.15); n.conflict++; }
    }
    for (const st of L?.stops || []) {
      if (st.p0 !== undefined && st.p0 !== null) across(st.p0, 'wide', 0x22cc55, 0.5);
      if (st.p1 !== undefined && st.p1 !== null) across(st.p1, 'wide', 0x22cc55, 0.5);
      const [x, y, z] = ride.at(st.target);
      add(g, 'ball', 0x22cc55, x, z + 2.5, -y);
      n.stop++;
    }
    routeN = n;
    return g;
  }

  // every edge's track not from DI, and its heights not measured on it
  function buildEdges() {
    const g = new THREE.Group(), src = ctx.graphFile?.edges.src || [], H = ctx.heights, n = { track: 0, height: 0 }, byColor = new Map();
    // (a stretch of an edge, a point each 2 m at the track's height and `lift` over it, as segments of its colour)
    const stretch = (e, from, to, lift, c) => {
      const a = byColor.get(c) || byColor.set(c, []).get(c), k = Math.max(1, Math.ceil((to - from) / 2));
      let prev = null, any = false;
      for (let i = 0; i <= k; i++) {
        const off = from + ((to - from) * i) / k, [x, y] = graph.pointAlong(e, 0, off), z = ride._z(e, off);
        const q = Number.isFinite(z) ? [x, z + lift, -y] : null;
        if (prev && q) { a.push(...prev, ...q); any = true; }
        prev = q;
      }
      return any;
    };
    for (let e = 0; e < src.length; e++) {
      const c = TRACK_SRC[src[e]];
      if (c === undefined) continue;
      if (stretch(e, 0, graph.length[e], 0.4, c)) n.track++;
    }
    for (let e = 0; H?.src && e < H.src.length; e++) {
      for (const [from, to, s] of H.src[e] || []) {
        const c = HEIGHT_SRC[s];
        if (c === undefined) continue;
        if (stretch(e, from, Math.min(to, graph.length[e]), 0.6, c)) n.height++;
      }
    }
    for (const [x, y, z] of H?.rejected || []) { add(g, 'ball', HEIGHT_SRC.surface, x, z, -y); n.rejected = (n.rejected || 0) + 1; }
    segments(g, byColor);
    edgeN = n;
    return g;
  }

  // the junction heads and the roads their stop lines lie on: fetched once, with the first toggle
  async function readJunctions() {
    asked = true;
    try {
      const [h, r] = await Promise.all(['data/city.heads.json', 'data/city.roads.json'].map(async (u) => {
        const res = await ctx.load.get(u);
        if (!res.ok) throw new Error(`${u}: ${res.status}`);
        return res.json();
      }));
      if (h.graph !== graph.build) throw new Error(`data/city.heads.json is of graph build ${h.graph}, data/city.graph.json is ${graph.build}`);
      if (h.roads && r.build !== h.roads) console.warn(`debug overlay: data/city.heads.json is of roads ${h.roads}, data/city.roads.json is ${r.build}: the stop lines may stand off their roads`);
      // (each car head by the ground tile of its pole and of its stop line)
      const byTile = new Map(), put = (key, rec) => { if (!byTile.has(key)) byTile.set(key, []); byTile.get(key).push(rec); };
      for (const hd of h.heads) {
        if (hd.carrier) { const at = hd.carrier.pole || hd.pole; put(tiles.keyAt(at[0], at[1]), { carrier: hd.carrier, at }); }
        if (hd.kind !== 'car') continue;
        if (hd.pole) put(tiles.keyAt(hd.pole[0], hd.pole[1]), { pole: hd.pole });
        if (hd.stop && r.edges.xy[hd.stop[0]]) {
          const q = along(roadPoints(r, hd.stop[0]), hd.stop[1] / MM);
          if (q) put(tiles.keyAt(q.x, q.y), { stop: q, src: hd.stopSrc });
        }
      }
      // (the roads and footways over a track's tunnel; none in a file of before #449)
      for (const o of r.over || []) put(tiles.keyAt(o.xy[0] / MM, o.xy[1] / MM), { over: o.by, x: o.xy[0] / MM, y: o.xy[1] / MM });
      // (the carriageway's division, where the build has written it: each station's strips by its ground tile)
      try {
        const res = await ctx.load.get('data/city.carriageway.json');
        const c = res.ok ? await res.json() : null;
        if (c && c.roads !== r.build) console.warn(`debug overlay: data/city.carriageway.json is of roads ${c.roads}, data/city.roads.json is ${r.build}: not drawn`);
        else if (c) {
          for (const ed of c.edges) {
            const pts = ed.laid ? laidLine(ed.laid) : roadPoints(r, ed.e), len = r.edges.length[ed.e] / MM;
            for (let k = 0; k < ed.n; k++) {
              const q = along(pts, ((k + 0.5) * len) / ed.n);
              if (!q) continue;
              const strips = [];
              for (const [kind, , , a, b, extra] of ed.strips) {
                if (a[k] === null || a[k] === undefined) continue;
                strips.push(extra?.[k] === '1' && c.kinds[kind] === 'drive' ? ON_RAILS : STRIP[c.kinds[kind]] ?? 0xffffff, a[k] / 100, b[k] / 100);
              }
              if (strips.length) put(tiles.keyAt(q.x, q.y), { at: q, half: len / ed.n / 2, strips, read: Number(ed.read?.[k] || 0) });
            }
          }
        }
      } catch (e) { console.warn('debug overlay: the division of the carriageway not read', e); }
      // (the city's lanes, where the build has written them: each lane's middle over its span and each path through a
      // junction as the build's curve, a piece by the ground tile of its first point; tools/city_lanes.py `lane_span`,
      // smoothed as a car drives it where the file says how: `drive_line`, the lanes' `smooth`)
      try {
        const res = await ctx.load.get('data/city.lanes.json');
        const c = res.ok ? await res.json() : null;
        if (c && c.roads !== r.build) console.warn(`debug overlay: data/city.lanes.json is of roads ${c.roads}, data/city.roads.json is ${r.build}: not drawn`);
        else if (c) {
          const L = c.lanes, held = new Map(), ends = [], laid = new Map();
          for (let i = 0; i < (c.laid?.edge.length || 0); i++) laid.set(c.laid.edge[i], c.laid.p[i]);
          for (let ln = 0; ln < L.edge.length; ln++) {
            const e = L.edge[ln], on = L.on[ln], kind = c.kinds[L.kind[ln]];
            let ed = held.get(e);
            if (!ed) held.set(e, ed = { pts: laid.has(e) ? laidLine(laid.get(e)) : roadPoints(r, e), len: r.edges.length[e] / MM });
            const line = laneLine(ed, L, ln);
            ends.push(line.length > 1 ? [line[0].p, line[line.length - 1].p] : null);
            for (let i = 1; i < line.length; i++) {
              const a = line[i - 1], b = line[i];
              if (!a.p || !b.p || (b.gap ?? b.k - a.k > 1)) continue; // (the lane is not there between them)
              put(tiles.keyAt(a.p[0], a.p[1]), { seg: [...a.p, ...b.p], color: on?.[b.k] === '1' ? ON_RAILS : STRIP[kind] ?? 0xffffff, what: 'lane' });
            }
          }
          // (a path: the cubic curve from its lane's end to the next lane's, the build's two handles in dm from them
          // and which end of each lane: `c` [x, y, x, y, ends] a path; without them, a file of before, the chord. A
          // path with knots, `k` [path, x, y, ix, iy, ox, oy, ...] (cm, the handles into and out of each knot in dm):
          // the cubic pieces from the lane's end through them, `c` the first piece's handle and the last's)
          // (pink: a path from a lane whose arrow was read in the junction's picture, `read`, #1505)
          const read = new Set(c.lanes.read || []);
          for (const [list, colorOf, what] of [[c.connectors, (a) => (read.has(a) ? AS_READ : CONNECTOR), 'connector'], [c.joins, () => JOIN, 'join']]) {
            const knots = new Map((list?.k || []).map((k) => [k[0], k.slice(1)]));
            for (let i = 0; i < (list?.a.length || 0); i++) {
              const A = ends[list.a[i]], B = ends[list.b[i]], h = list.c?.slice(5 * i, 5 * i + 5);
              if (!A || !B || !A[0] || !B[0] || !A[1] || !B[1]) continue;
              const line = junctionLine(A, B, h, knots.get(i)), color = colorOf(list.a[i]);
              for (let k = 1; k < line.length; k++) {
                // (a path's pieces all in its first point's tile; only its first counts as the path)
                put(tiles.keyAt(...line[0]), { seg: [...line[k - 1], ...line[k]], color, what: k === 1 ? what : 'piece' });
              }
            }
          }
        }
      } catch (e) { console.warn('debug overlay: the city\'s lanes not read', e); }
      junctions = byTile;
      for (const [k, t] of perTile) { dispose(t.group); root?.remove(t.group); perTile.delete(k); } // (drawn again with them)
    } catch (e) { console.warn('debug overlay: the city\'s junction heads not read', e); junctions = new Map(); }
  }

  // a ground tile's markers: its car heads and stop lines, and its placeholders where the tile's objects are read
  function buildTile(key) {
    const g = new THREE.Group(), short = new Set();
    const ground = (x, y) => {
      const z = tiles.lookup.height(x, y);
      if (z === null || z === undefined) { const k = tiles.keyAt(x, y); if (tiles.tiles.has(k) && !tiles.lookups.has(k)) short.add(k); }
      return z;
    };
    const n = { carHead: 0, carStop: 0, carrier: 0, arm: 0, review: 0, over: 0, placeholder: 0, strip: 0, asRead: 0, lane: 0, connector: 0, join: 0, rope: 0 };
    const outlines = new Map();
    const lines = (color) => outlines.get(color) || outlines.set(color, []).get(color);
    for (const j of junctions?.get(key) || []) {
      if (j.carrier) { // (a head's pole, its arm and the way it faces, at the head's height over the ground at the pole)
        const c = j.carrier, [x, y] = j.at, z = ground(x, y), [hx, hy] = c.hang || j.at, a = (c.face * Math.PI) / 180;
        if (z === null || z === undefined) continue;
        lines(c.kind === 'none' ? REVIEW : c.doubt ? DOUBT : CARRIER[c.src]).push(x, z, -y, x, z + c.h, -y);
        if (c.hang) { lines(ARM).push(x, z + c.h, -y, hx, z + c.h, -hy); n.arm++; }
        lines(FACES).push(hx, z + c.h, -hy, hx + Math.sin(a), z + c.h, -(hy + Math.cos(a)));
        n[c.kind === 'none' ? 'review' : 'carrier']++;
      } else if (j.strips) { // (a station's strips: each one's outline on the ground, 0.1 m in from its edges)
        const { x, y, hx, hy } = j.at, h = j.half * 0.96;
        for (let i = 0; i < j.strips.length; i += 3) {
          const c = j.strips[i], a = j.strips[i + 1] + 0.1, b = Math.max(a, j.strips[i + 2] - 0.1);
          const corner = (off, sg) => {
            const px = x + hy * off + hx * h * sg, py = y - hx * off + hy * h * sg, z = ground(px, py);
            return z === null || z === undefined ? null : [px, z + 0.25, -py];
          };
          const q = [corner(a, -1), corner(b, -1), corner(b, 1), corner(a, 1)];
          if (q.some((v) => !v)) continue;
          const arr = lines(c);
          for (let m = 0; m < 4; m++) arr.push(...q[m], ...q[(m + 1) % 4]);
          n.strip++;
        }
        if (j.read) { // (across all its strips, or the middle half of them)
          let lo = Infinity, hi = -Infinity;
          for (let i = 0; i < j.strips.length; i += 3) { lo = Math.min(lo, j.strips[i + 1]); hi = Math.max(hi, j.strips[i + 2]); }
          if (j.read < 2) [lo, hi] = [lo + (hi - lo) / 4, hi - (hi - lo) / 4];
          const ends = [lo, hi].map((off) => [x + hy * off, y - hx * off]), zs = ends.map((p) => ground(...p));
          if (zs.every((z) => z !== null && z !== undefined)) {
            const arr = outlines.get(AS_READ) || outlines.set(AS_READ, []).get(AS_READ);
            ends.forEach((p, i) => arr.push(p[0], zs[i] + 0.3, -p[1]));
            n.asRead++;
          }
        }
      } else if (j.seg) { // (a piece of a lane's middle, or of a path's curve)
        const [x1, y1, x2, y2] = j.seg, z1 = ground(x1, y1), z2 = ground(x2, y2);
        if (z1 === null || z1 === undefined || z2 === null || z2 === undefined) continue;
        const arr = lines(j.color);
        arr.push(x1, z1 + 0.35, -y1, x2, z2 + 0.35, -y2);
        if (j.what !== 'piece') n[j.what]++;
      } else if (j.pole) {
        const z = ground(j.pole[0], j.pole[1]);
        if (z === null || z === undefined) continue;
        add(g, 'ball', 0xffee00, j.pole[0], z + 3.2, -j.pole[1]);
        n.carHead++;
      } else if (j.over) {
        const z = ground(j.x, j.y);
        if (z === null || z === undefined) continue;
        add(g, 'ball', OVER[j.over] ?? 0xffffff, j.x, z + (j.over === 'ground' ? 1.5 : 8), -j.y);
        n.over++;
      } else {
        const q = j.stop, z = ground(q.x, q.y);
        if (z === null || z === undefined) continue;
        add(g, 'bar', STOP_SRC[j.src] ?? 0xffffff, q.x, z + 0.3, -q.y, Math.atan2(-q.hx, q.hy));
        n.carStop++;
      }
    }
    for (const { P, bent } of ctx.objects?.ropes?.get(key) || []) {
      if (!bent) continue;
      const arr = outlines.get(BENT) || outlines.set(BENT, []).get(BENT);
      for (let i = 1; i < P.length; i++) arr.push(...P[i - 1].toArray(), ...P[i].toArray());
      n.rope++;
    }
    segments(g, outlines);
    const feats = ctx.objects?.feats?.get(key);
    const m = new THREE.Matrix4(), rot = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
    for (const kind of feats?.kinds() || []) {
      const ph = PLACEHOLDER[kind], list = ph ? feats.of(kind) : [];
      if (!list.length) continue;
      const box = ph.r === undefined; // (a footprint or a box: its length across its front, its width along it)
      const shape = (box ? new THREE.BoxGeometry(1, 1, 1) : new THREE.CylinderGeometry(1, 1, 1, 6)).translate(0, 0.5, 0);
      const byShelter = kind === 'shelter'; // (src/platforms.js shelterOf: drawn cyan, rejected red)
      const byLamp = list.some((o) => o.lampBy !== undefined); // (a street lamp in its rule's colour: LAMP_BY above)
      const mesh = new THREE.InstancedMesh(shape, new THREE.MeshBasicMaterial({ color: byShelter || byLamp ? 0xffffff : ph.color, transparent: box, opacity: box ? 0.6 : 1 }), list.length);
      list.forEach((o, i) => {
        rot.setFromAxisAngle(up, o.heading === undefined ? 0 : yaw(o.heading));
        const z = o.gz ?? ground(o.x, o.y) ?? 0;
        m.compose(new THREE.Vector3(o.x, z, -o.y), rot, box ? new THREE.Vector3(o.length ?? ph.l, ph.h, o.width ?? ph.w) : new THREE.Vector3(ph.r, ph.h, ph.r));
        mesh.setMatrixAt(i, m);
        if (byLamp) mesh.setColorAt(i, new THREE.Color(LAMP_BY[o.lampBy] ?? ph.color));
        if (byShelter) { const k = shelterOf(o); mesh.setColorAt(i, new THREE.Color(k.reject ? 0xff3030 : ph.color)); }
      });
      mesh.name = `placeholder:${kind}`;
      mesh.computeBoundingSphere();
      mesh.userData.dispose = () => { shape.dispose(); mesh.material.dispose(); };
      g.add(mesh);
      n.placeholder += list.length;
    }
    return { group: g, feats: !!feats, short: [...short], n };
  }

  // whether a tile's markers stand as the tiles held now give them: its features drawn where they are read, no marker
  // left out for ground that has come since (its count then hung on the order the tiles came in, #735)
  const whole = (t, key) => (t.feats || !ctx.objects?.feats?.has(key)) && !t.short.some((k) => tiles.lookups.has(k));

  // each frame while on: the route's markers where the route was made again, a tile's where it came or went
  function update() {
    if (!root) return;
    const made = ctx.lists ? ctx.lists.made : ride.made;
    if (made !== routeMade) {
      if (route) { dispose(route); root.remove(route); }
      route = buildRoute();
      root.add(route);
      routeMade = made;
    }
    if (!junctions) return; // (until the heads are read: the tiles' markers come with them)
    for (const key of tiles.drawn.keys()) {
      const t = perTile.get(key);
      if (t && whole(t, key)) continue;
      if (t) { dispose(t.group); root.remove(t.group); }
      const n = buildTile(key);
      root.add(n.group);
      perTile.set(key, n);
    }
    for (const [key, t] of perTile) if (!tiles.drawn.has(key)) { dispose(t.group); root.remove(t.group); perTile.delete(key); }
  }

  const api = {
    get on() { return !!root; },
    // what is drawn, by layer (for the page's test and the console: window.ride.overlay.counts)
    get counts() {
      if (!root) return {};
      const out = { ...edgeN, ...routeN, carHead: 0, carStop: 0, carrier: 0, arm: 0, review: 0, over: 0, placeholder: 0, strip: 0, asRead: 0, lane: 0, connector: 0, join: 0, rope: 0, tiles: perTile.size };
      for (const t of perTile.values()) for (const [k, v] of Object.entries(t.n)) out[k] += v;
      return out;
    },
    // whether every drawn tile has its markers, whole: the counts then move no more until a tile comes or goes
    get settled() {
      return !!root && !!junctions && [...tiles.drawn.keys()].every((k) => perTile.has(k) && whole(perTile.get(k), k));
    },
    toggle() {
      if (root) {
        dispose(root);
        scene.remove(root);
        root = route = null;
        routeMade = -1;
        perTile.clear();
        return false;
      }
      root = new THREE.Group();
      root.add(buildEdges());
      scene.add(root);
      if (!asked) api.ready = readJunctions();
      update();
      return true;
    },
    update,
    ready: Promise.resolve(),
  };
  return api;
}
