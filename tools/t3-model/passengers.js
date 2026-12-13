// SPDX-License-Identifier: AGPL-3.0-or-later
import * as THREE from 'three';
import { People, PEOPLE_FILES, loadPeople } from '../../src/people.js';
import { PassengerView } from '../../src/passengerView.js';
import { createConsist } from '../../src/passengers/consist.js';
import { rng } from '../../src/random.js';

export async function passengerPreview(scene, variant) {
  const asset = name => fetch(new URL('../../' + name, import.meta.url));
  const [layout, assets] = await Promise.all([
    asset('assets/passengers/t3-' + variant + '-saloon.json').then(r => {
      if (!r.ok) throw new Error('Missing floor plan for ' + variant);
      return r.json();
    }),
    Promise.all(PEOPLE_FILES.map(asset)).then(loadPeople),
  ]);
  const frame = new THREE.Group();
  frame.name = 'Passenger_frame';
  frame.rotation.y = -Math.PI / 2;
  scene.add(frame);
  frame.updateMatrixWorld(true);
  const people = new People(scene, assets), view = new PassengerView();
  let game;
  return {
    show(mode) {
      const pax = createConsist(layout, {cars: 1, crush: layout.capacity.shown, rand: mode === 'seats' ? () => .5 : rng(249)});
      game = {pax, stops: [], clock: 0};
      if (mode === 'seats') pax.load(layout.capacity.seats);
      if (mode === 'board') pax.board(pax.shown, 0);
      if (mode === 'full' || mode === 'alight') pax.load(pax.shown);
      if (mode === 'alight') pax.alight(pax.aboard);
    },
    update(dt, camera, doorFractions) {
      const doorsOpen = Object.fromEntries(layout.doors.map((door,i) => [door.id, doorFractions[i] >= 1]));
      game.pax.onlyDoor(doorsOpen.Front && doorFractions[1] === 0 && doorFractions[2] === 0 ? 'Front' : null);
      game.pax.update(dt, [doorsOpen]);
      game.clock += dt;
      people.sync(camera, null, null, null, view.syncCars(game, [frame], true));
      return game.pax.aboard;
    },
  };
}
