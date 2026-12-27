// SPDX-License-Identifier: AGPL-3.0-or-later
// A PID board and its two opposing faces (#1572). The platforms tile owns the stop's position
// and heading. truth.json names the installations and estimates the mast offset along the island.
import * as THREE from 'three';
import { DIM, StopKit, SWITCH } from './stopModels.js';
import { matrixSurface } from './matrixSurface.js';
import { WIDTH, HEIGHT, drawBoard, boardTime } from './pidDisplay.js';
import { nextDepartures } from './pidDepartures.js';

function faces(g, site, state, centre, turn) {
  const [w, h, base] = DIM.board;
  const lod = new THREE.LOD(), pair = new THREE.Group(), frame = new Uint8Array(WIDTH * HEIGHT);
  lod.name = 'PID ' + g.id;
  lod.position.copy(centre);
  lod.position.y += base + h / 2;
  lod.rotation.y = turn;
  lod.addLevel(pair, 0);
  lod.addLevel(new THREE.Object3D(), SWITCH);
  Object.assign(lod.userData, { stop: g.id, name: g.name, code: g.code, site, rows: [] });
  // Only an in-range face in view reads the clock. Both sides share the departure calculation.
  const seen = new WeakMap(); // The tiles can outlive a ride. Never retain the previous game.
  let last = '';
  function refresh(scene) {
    const game = state.game, second = Math.floor(game?.clock ?? 0);
    const previous = seen.get(game);
    if (!game || (previous?.second === second && previous.day === state.day)) return;
    const day = state.day;
    seen.set(game, { second, day });
    const rows = nextDepartures(day?.boards?.get(g.id) ?? [], g.id, site, game, state.lineTrips?.[game.opts.tripIndex]?.trip);
    const clock = state.date || day?.date;
    const stamp = clock ? boardTime(clock, second) : { date: '', time: '' };
    Object.assign(lod.userData, stamp, { rows });
    for (const mesh of pair.children) mesh.userData.setNight(scene.userData.lamps ?? 0);
    const key = JSON.stringify([stamp, ...rows.map((r) => [r.line, r.destination, r.low, r.arrow, Math.floor(r.seconds / 60)])]);
    if (key === last) return;
    last = key;
    drawBoard(lod.userData, frame);
    for (const mesh of pair.children) mesh.userData.setMatrix(frame);
  }
  for (const side of [1, -1]) {
    const width = Math.min(w * 0.83, 2 * h - 0.14);
    const mesh = matrixSurface({ width: WIDTH, height: HEIGHT, family: 'pid', w: width, h: width / 2 });
    mesh.position.z = side * 0.077;
    if (side < 0) mesh.rotation.y = Math.PI;
    const before = mesh.onBeforeRender;
    mesh.onBeforeRender = function (renderer, scene, ...args) {
      refresh(scene);
      before.call(this, renderer, scene, ...args);
    };
    pair.add(mesh);
  }
  // Level selection changes visibility, and departure updates change texels.
  // The pole, faces and empty far level keep their transforms for the whole tile.
  lod.traverse((node) => { node.updateMatrix(); node.matrixAutoUpdate = false; });
  lod.dispose = () => { for (const mesh of pair.children) mesh.userData.releaseMatrix(); };
  return lod;
}

export function boardThings(signs, state, near, lookup) {
  const kit = new StopKit(), out = [];
  for (const g of signs) {
    const site = state.sites[g.id], c = Math.cos(g.h), s = Math.sin(g.h);
    const x = g.x - c * site.back + s * site.right, y = g.y - s * site.back - c * site.right;
    const z = lookup?.height(x, y);
    const mast = DIM.board[0] / 2 - 0.08; // right end towards the road
    const centre = new THREE.Vector3(x - s * mast, z ?? g.z, -y - c * mast);
    const turn = Math.atan2(-c, s);
    kit.put('board', centre, turn);
    out.push(faces(g, site, state, centre, turn));
  }
  out.push(...kit.meshes({ near }));
  for (const m of out) m.userData.part = 'platforms';
  return out;
}
