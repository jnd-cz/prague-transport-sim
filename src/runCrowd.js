// SPDX-License-Identifier: AGPL-3.0-or-later
// A run's stop crowds and passengers drawn on the city's page (#1203 step 2), as the line game draws its own (src/gameView.js
// syncCrowd, src/passengerView.js, src/people.js): the people waiting on the platform of the stop ahead and of the one just
// passed, where each stands (src/platformRules.js crowdPlaces, the stop's own stream: they stand where they stood); the
// boarders walking from their places to the doors and in, those getting off walking off along the platform. The line game's
// own methods on the run's game (src/rideGame.js: its route's `offset`, its stops' `band` and `walk`), so the city's page
// and the line game draw them by one rule. One People on the page (S.people, src/cityDrive.js): the city's walkers join it
// (#1193). Those coming while the tram stands walk in to their doors as the line game's runners (src/gameView.js _runners:
// their box figures, the people's place, #1203 step 3). Drawing only: nothing here is read by the run's steps, so a seeded
// run counts the same with or without it.
import * as THREE from 'three';
import { GameView } from './gameView.js';
import { disposeModel, makeCrowd } from './models.js';
import { PassengerView } from './passengerView.js';

// what src/people.js reads of a game's view (its crowd, its runners' and obstacles' figures, the driver)
export class RunCrowd {
  constructor(scene, game) {
    this.scene = scene;
    this.game = game;
    this.crowd = makeCrowd(120); // (the people waiting at the stop ahead and the one just passed: syncCrowd)
    scene.add(this.crowd);
    this.driver = null;
    this.objects = new THREE.Group(); // (the runners' box figures: src/people.js draws its people in their place)
    scene.add(this.objects);
    this.runners = new Map();
    this.obstacles = null; // (src/cityDrive.js sets it with the menu's obstacles)
    this.pax = new PassengerView();
    this.usedSpots = (stop) => this.pax.usedAt(stop); // (the places the boarders walked from stay empty)
  }

  meshOf(o) { return this.runners.get(o) || this.obstacles?.get(o) || null; } // (a runner's box figure, or an obstacle's: src/cityObstaclesView.js, #1311)

  // after the steps, before drawing: the crowd's places, and our set's passengers for src/people.js sync (model: our set's,
  // posed for this frame; shows: its model shows passengers, its manifest's `passengers`)
  sync(model, shows) {
    if (!this.game.stops?.length) { this.crowd.count = 0; return null; }
    this._runners();
    this.syncCrowd();
    return this.pax.sync(this.game, model, this, shows);
  }

  dispose() {
    this.scene.remove(this.crowd, this.objects);
    disposeModel(this.objects);
    this.runners.clear();
    this.crowd.geometry.dispose();
    this.crowd.material.dispose();
  }
}

// (the line game's: src/gameView.js)
for (const k of ['syncCrowd', '_crowdCount', '_stand', 'crowdSpots', '_runners']) RunCrowd.prototype[k] = GameView.prototype[k];
