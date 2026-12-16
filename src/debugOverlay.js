// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev overlay (?debug, toggled with F8): markers for what the signal and traffic logic decided, drawn
// over everything (no depth test). Rebuilt on each toggle (the data does not move during a shift).
//   magenta ball / bar   tram signal head / where the tram stops for it (s − 3)
//   cyan / yellow bar    car stop line from an OSM node / at the computed junction edge (white: short lane)
//   yellow ball          car signal head
//   red dot              raw OSM stop-line node (data.osmSignals.stop)
//   white bar            conflict on the route (street, footway or crossing): its near edge
//   green bars / ball    platform start and end / where the tram front stops for passengers
//   orange / olive line  track not from the current DTM (DI): OpenStreetMap / the archived DTMP axes (#20)
//   cyan / blue / yellow route height not measured on it (#197): the curve across a short hold / the maintainer's reviewed
//     / red line,         span / the lidar where nothing else had a height (#202) / the game's surface profile (no
//     0.6 m up            assembled height: fill, a hold over 60 m)
//   cyan / green / blue  kerb lowered at a crossing (tools/kerbs.py, #303): an untagged crossing end (the norm's 2 cm) /
//     / orange dot        OSM kerb=lowered / kerb=flush / a crossing end OSM tags kerb=raised (kept)
//   orange / yellow /    over a standing car (live): what holds it: the car, tram or walker ahead / a junction's rule
//     red / green dot,   / a tram it gives way to / a red light; the white line to the head of its chain (#560)
//     white line
//   posts, boxes         the feature layer's records of kinds no model draws yet (src/features.js PLACEHOLDER, #14):
//                        lamps yellow, poles grey, signals red, sign carriers blue, stop signs green, shelters cyan boxes;
//                        OSM's benches brown boxes, waste baskets green, bicycle parking violet, bollards dark grey; a
//                        shelter's footprint red where no shelter stands on it. The line's feature layer where the
//                        page read it (?objects=line), else the records of the city's tiles held when the overlay is
//                        built (src/tileObjects.js feats, #1145), each on the ground the build found under it (`gz`)
import * as THREE from 'three';
import { PLACEHOLDER, yaw } from './features.js';
import { shelterOf } from './platforms.js';
import { findKerbs } from './review.js';
import { chainHead } from './waits.js';

// What the rules decided at run time, as the compiled-world GeoJSON of docs/architecture.md §10.4
// In S-JTSK (EPSG:5514): game metres plus the city origin (data.frame, docs/decisions/2026-10-29-city-frame-and-tiles.md).
// From the console during a shift: window.exportBuiltGeoJSON() saves data-lineN.built.geojson.
// (view: the game as drawn, src/gameView.js: the stop posts' and the tram signals' heads where they stand)
export function builtGeoJSON(game, traffic, view) {
  const [e0, n0] = game.data.frame.origin;
  const ll = (x, y) => [+(e0 + x).toFixed(2), +(n0 + y).toFixed(2)];
  const R = game.route, line = String(game.data.line), out = [];
  const feat = (geometry, p) => out.push({ type: 'Feature', geometry, properties: { line, ...p } });
  const pt = (x, y) => ({ type: 'Point', coordinates: ll(x, y) });
  const across = (s, half = 1.6) => { const q = R.at(s); return { type: 'LineString', coordinates: [ll(q.x + q.hy * half, q.y - q.hx * half), ll(q.x - q.hy * half, q.y + q.hx * half)] }; };
  const v = new THREE.Vector3(), worldPt = (o) => { o.getWorldPosition(v); return pt(v.x, -v.z); };
  const r1 = (s) => Math.round(s * 10) / 10;
  for (const st of game.stops) {
    const q = R.at(st.target);
    feat(pt(q.x, q.y), { id: `tram_stop_point:${line}:${st.name}`, type: 'tram_stop_point', stop: st.name, s: r1(st.target) });
    const post = view?.meshOf(st);
    if (post) feat(worldPt(post), { id: `stop_post:${line}:${st.name}`, type: 'stop_post', stop: st.name, s: r1(st.target) });
  }
  for (const sg of game.signals) {
    const id = `tram_signal:${line}:sig@${Math.round(sg.s0 ?? sg.s)}`;
    const head = view.meshOf(sg);
    feat(worldPt(head), { id, type: 'tram_signal', s: r1(sg.s), stopAt: r1(sg.s - 3), mount: sg.head ? 'platform_head' : head.userData.hung ? 'span' : 'kerb', rule: sg.demand ? 'onDemand' : sg.head ? 'platformEnd' : 'junctionEdge' });
    feat(across(sg.s - 3), { id: `tram_signal_stop:${line}:sig@${Math.round(sg.s0 ?? sg.s)}`, type: 'tram_signal_stop', signal: id, s: r1(sg.s - 3) });
  }
  for (const c of game._routeConflicts()) { const q = R.at(c.start); feat(pt(q.x, q.y), { id: `conflict:${line}:@${Math.round(c.start)}`, type: 'conflict', s: r1(c.start), car: c.car }); }
  if (traffic) {
    for (const l of traffic.lightLanes || []) {
      const q = l.path.at(l.path.length - l.light.back), a = ll(q.x + q.hy * 1.5, q.y - q.hx * 1.5), b = ll(q.x - q.hy * 1.5, q.y + q.hx * 1.5);
      feat({ type: 'LineString', coordinates: [a, b] }, { id: `car_stop_line:${line}:lane${l.id}`, type: 'car_stop_line', heading: Math.round((Math.atan2(q.hx, q.hy) * 180) / Math.PI + 360) % 360, junction: l.light.sig ? `sig@${Math.round(l.light.sig.cross)}` : l.light.group, source: l.light.src, rule: l.light.src === 'osm' ? 'osmNode' : l.light.src });
    }
    (traffic.heads || []).forEach((h, i) => feat(pt(h.x, -h.z), { id: `car_signal_head:${line}:${i}`, type: 'car_signal_head' }));
  }
  return { type: 'FeatureCollection', crs: { type: 'name', properties: { name: 'urn:ogc:def:crs:EPSG::5514' } }, properties: { line, build: `runtime ${new Date().toISOString().slice(0, 10)}`, origin: [e0, n0] }, features: out };
}

// the feature records of the city's tiles the page holds (src/tileObjects.js feats), read as one layer: kinds(), of(kind);
// null where the page draws no tiles' objects
function heldFeatures() {
  const held = [...(window.tileObjects?.feats?.values() || [])];
  if (!held.length) return null;
  return { kinds: () => [...new Set(held.flatMap((f) => f.kinds()))], of: (kind) => held.flatMap((f) => f.of(kind)) };
}

export function createDebugOverlay(scene) {
  let group = null, shown = null; // shown: the game view whose diagnostic speed boards are on with the overlay (#389)
  const diag = (view, on) => { if (view?.diagBoards) view.diagBoards.visible = on; };
  const mats = {}, lineMats = {};
  const mat = (c) => (mats[c] ||= new THREE.MeshBasicMaterial({ color: c, depthTest: false, transparent: true, opacity: 0.9 }));
  const geo = { ball: new THREE.SphereGeometry(0.9, 10, 8), dot: new THREE.SphereGeometry(0.6, 8, 6), bar: new THREE.BoxGeometry(3, 0.2, 0.6), wide: new THREE.BoxGeometry(5, 0.25, 0.6) };

  function build(game, traffic, view) {
    const g = new THREE.Group(), R = game.route, P = game.profile;
    const add = (shape, color, x, y, z, ry = 0) => { const m = new THREE.Mesh(geo[shape], mat(color)); m.position.set(x, y, z); m.rotation.y = ry; m.renderOrder = 999; g.add(m); };
    const across = (s, shape, color, lift = 0.3) => { const q = R.at(s); add(shape, color, q.x, P.height(s) + lift, -q.y, Math.atan2(-q.hx, q.hy)); };
    for (const s of game.signals) {
      const p = new THREE.Vector3();
      view.meshOf(s).getWorldPosition(p);
      add('ball', 0xff00ff, p.x, p.y + 1.5, p.z);
      across(s.s - 3, 'wide', 0xff00ff);
    }
    for (const c of game._routeConflicts()) across(c.start, 'wide', 0xffffff, 0.15);
    // track geometry not from DI (the line data's track chains, tools/di_tracks.py)
    for (const t of game.data.tracks || []) {
      if (!t.src || t.src === 'di' || !t.smooth || !t.z) continue;
      const pts = t.smooth.map(([x, y], i) => new THREE.Vector3(x, t.z[i] + 0.4, -y));
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),
        lineMats[t.src] ||= new THREE.LineBasicMaterial({ color: t.src === 'osm' ? 0xff8c00 : 0x9acd32, depthTest: false }));
      line.renderOrder = 999;
      line.userData.dispose = () => line.geometry.dispose();
      g.add(line);
    }
    // route heights not measured where they are (the profile's source per sample, tools/line_heights.py)
    const HEIGHT_SRC = { curve: 0x22e5e5, review: 0x3a6cff, lidar: 0xe0c020, surface: 0xff3030 }; // (lidar: #202)
    for (let i = 0; P.source && i < P.n; i++) {
      const c = HEIGHT_SRC[P.source[i]];
      if (!c) continue;
      let j = i;
      while (j + 1 < P.n && P.source[j + 1] === P.source[i]) j++;
      const pts = [];
      for (let k = i; k <= Math.min(P.n - 1, j + 1); k++) { const q = R.at(k * P.step); pts.push(new THREE.Vector3(q.x, P.z[k] + 0.6, -q.y)); }
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),
        lineMats[P.source[i]] ||= new THREE.LineBasicMaterial({ color: c, depthTest: false }));
      line.renderOrder = 999;
      line.userData.dispose = () => line.geometry.dispose();
      g.add(line);
      i = j;
    }
    for (const st of game.stops) {
      if (st.p0 !== undefined) { across(st.p0, 'wide', 0x22cc55, 0.5); across(st.p1, 'wide', 0x22cc55, 0.5); }
      const q = R.at(st.target);
      add('ball', 0x22cc55, q.x, P.height(st.target) + 2.5, -q.y);
    }
    if (traffic) {
      const surf = (x, y) => traffic.ground.surface(x, y);
      for (const l of traffic.lightLanes || []) {
        const q = l.path.at(l.path.length - l.light.back);
        add('bar', l.light.src === 'osm' ? 0x00ffff : l.light.src === 'short' ? 0xffffff : 0xffee00, q.x, surf(q.x, q.y) + 0.3, -q.y, Math.atan2(-q.hx, q.hy));
      }
      for (const h of traffic.heads || []) add('ball', 0xffee00, h.x, h.h + 3.2, h.z);
      for (const o of game.data.osmSignals?.stop || []) add('dot', 0xff2020, o.x, surf(o.x, o.y) + 1, -o.y);
      // the lowered kerbs and where their height came from (the survey's kerb report, tools/kerbs.py)
      const LOW = { crossing: 0x00e5ff, 'osm kerb=lowered': 0x22cc55, 'osm kerb=rolled': 0x22cc55, 'osm kerb=flush': 0x3a6cff,
        'osm kerb=no': 0x3a6cff, 'osm kerb=raised': 0xff8c00 };
      for (const k of findKerbs(game.data.dtm?.provenance)?.lowered?.stretches || []) add('dot', LOW[k.src] ?? 0xffffff, k.x, surf(k.x, k.y) + 0.8, -k.y);
      // the feature layer's kinds no model draws yet (#14): a placeholder per record, standing in the world (depth
      // tested, unlike the markers), one instanced mesh a kind
      const feats = game.data.features || heldFeatures(), m = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
      for (const kind of feats?.kinds() || []) {
        const ph = PLACEHOLDER[kind], list = ph ? feats.of(kind) : [];
        if (!list.length) continue;
        const box = ph.r === undefined; // (a footprint or a box: its length across its front, its width along it)
        const shape = (box ? new THREE.BoxGeometry(1, 1, 1) : new THREE.CylinderGeometry(1, 1, 1, 6)).translate(0, 0.5, 0);
        // (a shelter's footprint by what the page made of it, src/platforms.js shelterOf: drawn cyan, rejected red)
        const byShelter = kind === 'shelter';
        const mesh = new THREE.InstancedMesh(shape, new THREE.MeshBasicMaterial({ color: byShelter ? 0xffffff : ph.color, transparent: box, opacity: box ? 0.6 : 1 }), list.length);
        list.forEach((o, i) => {
          q.setFromAxisAngle(up, o.heading === undefined ? 0 : yaw(o.heading));
          m.compose(new THREE.Vector3(o.x, o.gz ?? surf(o.x, o.y), -o.y), q, box ? new THREE.Vector3(o.length ?? ph.l, ph.h, o.width ?? ph.w) : new THREE.Vector3(ph.r, ph.h, ph.r));
          mesh.setMatrixAt(i, m);
          if (byShelter) { const k = shelterOf(o); mesh.setColorAt(i, new THREE.Color(k.reject ? 0xff3030 : ph.color)); }
        });
        mesh.name = `placeholder:${kind}`;
        mesh.computeBoundingSphere();
        mesh.userData.dispose = () => { shape.dispose(); mesh.material.dispose(); };
        g.add(mesh);
      }
    }
    return g;
  }

  // The waits-for graph live (#560, src/waits.js), redrawn each frame while the overlay is on: over each standing car a
  // dot by what holds it (orange: the car, tram or walker ahead; yellow: a junction's rule; red: a tram it gives way to;
  // green: a red light; grey: else) and a white line from it to the head of its chain where that is another
  let holds = null;
  const HOLD = { lead: 0xff8c00, junction: 0xffee00, tram: 0xff2020, light: 0x22cc55 };
  const MAX_LINES = 64;
  function dropHolds() {
    if (!holds) return;
    holds.line.geometry.dispose();
    scene.remove(holds.group);
    holds = null;
  }
  function updateHolds(game, traffic) {
    if (!holds) {
      holds = { group: new THREE.Group(), balls: [] };
      const geom = new THREE.BufferGeometry();
      geom.setAttribute('position', new THREE.BufferAttribute(new Float32Array(MAX_LINES * 6), 3));
      holds.line = new THREE.LineSegments(geom, new THREE.LineBasicMaterial({ color: 0xffffff, depthTest: false }));
      holds.line.renderOrder = 999;
      holds.line.frustumCulled = false;
      holds.group.add(holds.line);
      scene.add(holds.group);
    }
    const tram = game.tram;
    // (where an agent stands, in the scene's frame: x, a little over it, −y)
    const at = (a) => {
      if (a === tram) { const q = game.route.at(tram.s); return [q.x, game.profile.height(tram.s) + 4, -q.y]; }
      if (a.kind === 'road') return a.pose ? [a.pose.x, a.pose.z + 2.4, -a.pose.y] : null;
      if (a.walk !== undefined) return a.x === undefined ? null : [a.x, (a.z ?? 0) + 2.2, -a.y];
      const b = a.boxes?.[0];
      return b ? [b.x, b.z + 4, -b.y] : null;
    };
    const standing = traffic.cars.filter((c) => c.kind === 'road' && c.active && c.why);
    while (holds.balls.length < standing.length) {
      const m = new THREE.Mesh(geo.dot, mat(0x888888));
      m.renderOrder = 999;
      holds.group.add(m);
      holds.balls.push(m);
    }
    const pos = holds.line.geometry.attributes.position.array;
    let n = 0;
    holds.balls.forEach((m, i) => {
      const c = standing[i], p = c && at(c);
      m.visible = !!p;
      if (!p) return;
      m.material = mat(HOLD[c.why] ?? 0x888888);
      m.position.set(p[0], p[1], p[2]);
      const h = chainHead(c, tram), q = h.head !== c && at(h.head);
      if (q && n < MAX_LINES) { pos.set([p[0], p[1], p[2], q[0], q[1], q[2]], n * 6); n++; }
    });
    holds.line.geometry.setDrawRange(0, n * 2);
    holds.line.geometry.attributes.position.needsUpdate = true;
  }

  return {
    get on() { return !!group; },
    toggle(game, traffic, view) {
      if (group) { group.traverse((o) => o.userData.dispose?.()); scene.remove(group); group = null; dropHolds(); diag(shown, false); shown = null; return false; }
      if (!game) return false;
      group = build(game, traffic, view);
      scene.add(group);
      diag((shown = view), true);
      return true;
    },
    // each frame while on: what holds each standing car, and its chain's head (#560)
    update(game, traffic) { if (group && game && traffic) updateHolds(game, traffic); },
    // a new shift (new game / traffic objects): drop the old markers
    reset() { if (group) { group.traverse((o) => o.userData.dispose?.()); scene.remove(group); group = null; } dropHolds(); diag(shown, false); shown = null; },
  };
}
