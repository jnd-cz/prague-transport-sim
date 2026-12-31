// SPDX-License-Identifier: AGPL-3.0-or-later
// A PID mast and its two opposing faces (#1572). New platforms tiles carry the whole
// placement. truth.json identifies the installation and its departure arrow observations.
import * as THREE from 'three';
import { DIM, StopKit, SWITCH } from './stopModels.js';
import { matrixSurface } from './matrixSurface.js';
import { WIDTH, HEIGHT, drawBoard, boardTime } from './pidDisplay.js';
import { nextDepartures } from './pidDepartures.js';

// Retire with the last tiles without header.boards. Use the same rule as
// tools/tile_platforms.py board_read and board_place, with the game's graph and stop placement.
function legacyDeck({ header, at, buf, end }, x, y, top) {
  const [ox, oy, oz] = header.o, points = new Float32Array(buf, at, (end - at) >> 2);
  const ray = new THREE.Ray(new THREE.Vector3(x - ox, y - oy, top + 1 - oz), new THREE.Vector3(0, 0, -1));
  const a = new THREE.Vector3(), b = a.clone(), c = a.clone(), hit = a.clone();
  let start = 0, best;
  header.runs.forEach(([n], i) => {
    if (['platform', 'sidewalk', 'island', 'paved'].includes(header.classes[i])) {
      for (let k = start; k < start + n * 3; k += 9) {
        if (!ray.intersectTriangle(a.fromArray(points, k), b.fromArray(points, k + 3), c.fromArray(points, k + 6), false, hit)) continue;
        const z = hit.z + oz;
        if (Math.abs(z - top) <= 1 && (best == null || Math.abs(z - top) < Math.abs(best - top))) best = z;
      }
    }
    start += n * 3;
  });
  return best;
}

function legacyHeight(g, x, y, lookup, decks) {
  let z = lookup?.height(x, y);
  if (decks && (!Number.isFinite(z) || Math.abs(z - g.z) > 1)) z = legacyDeck(decks, x, y, g.z);
  return Number.isFinite(z) && Math.abs(z - g.z) <= 1 ? +z.toFixed(2) : g.z;
}

function legacyRead(g, graph, st, [x, y], lookup, decks) {
  const way = (e, m) => {
    const [ax, ay] = graph.pointAlong(e, 0, m - 3), [bx, by] = graph.pointAlong(e, 0, m + 3);
    return Math.atan2((by - ay) * st.dir, (bx - ax) * st.dir);
  };
  let best; // the nearest point of the platform's edges
  for (const e of new Set([st.point[0], st.p0[0], st.p1[0]])) {
    const p = graph.points(e), at = graph.lengths(e);
    for (let k = 1; k < p.length; k++) {
      const [ax, ay] = p[k - 1], ex = p[k][0] - ax, ey = p[k][1] - ay, l2 = ex * ex + ey * ey;
      const u = l2 > 0 ? Math.max(0, Math.min(1, ((x - ax) * ex + (y - ay) * ey) / l2)) : 0;
      const far = Math.hypot(ax + ex * u - x, ay + ey * u - y);
      if (!best || far < best.far) best = { e, far, m: at[k - 1] + (at[k] - at[k - 1]) * u, x: ax + ex * u, y: ay + ey * u };
    }
  }
  let h = way(best.e, best.m);
  if (best.e !== st.point[0] && Math.cos(h - way(...st.point)) < 0) h = Math.atan2(-Math.sin(h), -Math.cos(h)); // drawn the other way
  const c = Math.cos(h), s = Math.sin(h), [[pe, pm]] = st.post, [px, py] = graph.pointAlong(pe, 0, pm);
  return { ...g, x: +x.toFixed(2), y: +y.toFixed(2), z: legacyHeight(g, x, y, lookup, decks), h: +h.toFixed(4), read: true,
    across: +((x - best.x) * s - (y - best.y) * c).toFixed(2), back: +((px - best.x) * c + (py - best.y) * s).toFixed(1) };
}

function legacyMast(g, graph, { stops, shelters }, lookup, decks, at) {
  const st = stops.find((s) => s.id === g.id);
  if (!st?.post || !st.band) throw new Error(g.id + ': no platform for PID board');
  if (at) return legacyRead(g, graph, st, at, lookup, decks);
  const [[e, m]] = st.post, d = st.dir, [inner, outer] = st.band;
  const across = +Math.max(inner + 1.5, Math.min(4, outer - 1)).toFixed(2);
  if (across + 0.16 > outer || st.point[0] !== e) throw new Error(g.id + ': check PID board clearance or post edge');
  for (let back = st.shelter ? 7 : 8; ; back = Math.max(15, back + 1)) {
    const t = m - d * back;
    if (t < 0 || t > graph.length[e] || (st.p0[0] === e && d * (t - st.p0[1]) < 0.16) ||
      (st.p1[0] === e && d * (st.p1[1] - t) < 0.16)) throw new Error(g.id + ': no room for PID board');
    const [x0, y0] = graph.pointAlong(e, 0, t);
    const [ax, ay] = graph.pointAlong(e, 0, t - 3), [bx, by] = graph.pointAlong(e, 0, t + 3);
    const h = Math.atan2((by - ay) * d, (bx - ax) * d), c = Math.cos(h), s = Math.sin(h);
    if (shelters.some(([sx, sy]) => {
      const dx = sx - x0, dy = sy - y0, diff = dx * s - dy * c - across;
      return Math.abs(dx * c + dy * s) < 5 && diff > -2.5 && diff < 1.4;
    })) continue;
    const x = x0 + s * across, y = y0 - c * across;
    return { ...g, x: +x.toFixed(2), y: +y.toFixed(2), h: +h.toFixed(4), across, back, z: legacyHeight(g, x, y, lookup, decks) };
  }
}

function faces(g, site, state, centre, turn, placement) {
  const [w, h, base] = DIM.board;
  const lod = new THREE.LOD(), pair = new THREE.Group(), frame = new Uint8Array(WIDTH * HEIGHT);
  lod.name = 'PID ' + g.id;
  lod.position.copy(centre);
  lod.position.y += base + h / 2;
  lod.rotation.y = turn;
  // The model changes level at SWITCH. Both sides retain the same luminous
  // surface throughout. matrixSurface fades it to the last mip at distance.
  lod.addLevel(pair, 0);
  Object.assign(lod.userData, { stop: g.id, name: g.name, code: g.code, site, placement, rows: [] });
  const width = Math.min(w * 0.83, 2 * h - 0.14);
  const a = matrixSurface({ width: WIDTH, height: HEIGHT, family: 'pid', w: width, h: width / 2 });
  const b = new THREE.Mesh(a.geometry, a.material);
  b.name = a.name;
  a.position.z = 0.077;
  b.position.z = -a.position.z;
  b.rotation.y = Math.PI;
  pair.add(a, b);

  const seen = new WeakMap(); // Tiles can outlive a ride. Never retain the previous game.
  let last = '';
  const position = new THREE.Vector3();
  a.onBeforeRender = b.onBeforeRender = function (renderer, scene, camera) {
    a.userData.setNight(scene.userData.lamps ?? 0);
    const { game, day } = state, second = Math.floor(game?.clock ?? 0);
    const previous = seen.get(game);
    if (previous?.day === day && previous?.second === second) return;
    if (!game && last === 'review') return;
    if (previous && camera && position.setFromMatrixPosition(camera.matrixWorld).distanceToSquared(lod.position) > SWITCH ** 2) return;
    if (game) seen.set(game, { second, day });
    const rows = game ? nextDepartures(day?.boards?.get(g.id) ?? [], g.id, site, game, state.lineTrips?.[game.opts.tripIndex]?.trip) : [];
    const clock = state.date || day?.date;
    const stamp = game && clock ? boardTime(clock, second) : { date: '', time: '' };
    Object.assign(lod.userData, stamp, { rows });
    const key = game ? JSON.stringify([stamp, ...rows.map((r) => [r.line, r.destination, r.low, r.arrow, Math.floor(r.seconds / 60)])]) : 'review';
    if (key === last) return;
    last = key;
    a.userData.setMatrix(drawBoard(lod.userData, frame));
  };
  lod.traverse((node) => { node.updateMatrix(); node.matrixAutoUpdate = false; });
  lod.dispose = () => {
    if (state.placements.get(g.id) === placement) state.placements.delete(g.id);
    a.userData.releaseMatrix();
    lod.dispose = null;
  };
  return lod;
}

export async function boardThings(records, state, near, lookup, decks) {
  const kit = new StopKit(), out = [];
  state.placements ??= new Map();
  // Check all legacy positions before registering any faces or near batches.
  const source = records.some((r) => r.across == null) ? await state.placement() : null;
  const placed = records.map((r) => r.across == null ? legacyMast(r, state.graph, source, lookup, decks, state.sites?.[r.id]?.at) : r);
  for (const [i, g] of placed.entries()) {
    const legacy = records[i].across == null, site = state.sites?.[g.id] ?? {};
    const { x, y, z, h, back, across } = g, c = Math.cos(h), s = Math.sin(h);
    const mast = DIM.board[0] / 2 - 0.08; // right end towards the road
    const centre = new THREE.Vector3(x - s * mast, z, -y - c * mast);
    const turn = Math.atan2(-c, s);
    const placement = { x, y, z, h, back, across, source: site.source, estimated: !g.read, legacy,
      reason: g.read ? 'read on the orthophoto' : back > 8 ? 'clear of surveyed shelter' : back === 7 ? 'ahead of rule shelter' : 'standard setback',
      glyphs: 'reconstructed PID lettering and accents' };
    state.placements.set(g.id, placement);
    kit.put('board', centre, turn);
    out.push(faces(g, site, state, centre, turn, placement));
  }
  out.push(...kit.meshes({ near }));
  for (const m of out) m.userData.part = 'platforms';
  return out;
}
