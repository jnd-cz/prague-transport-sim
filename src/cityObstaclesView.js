// SPDX-License-Identifier: AGPL-3.0-or-later
// The city's obstacles drawn (#1311; src/cityObstacles.js): a box car or a box figure where each stands, as the traffic's
// (src/trafficView.js), in whose place src/cars.js and src/people.js draw their models. Nothing here is read by a step.
import * as THREE from 'three';
import { disposeModel, fitCar, makeCar, makePerson, setOpacity } from './models.js';

const FADE = 1.5; // s a car fades in over, put on the track ahead

export class ObstacleView {
  constructor(scene, obstacles) {
    Object.assign(this, { scene, obstacles, meshes: new Map(), group: new THREE.Group(), clock: null });
    scene.add(this.group);
  }

  get(o) { return this.meshes.get(o); }

  // after the frame's steps, before the models are posed; clock: the game's
  sync(clock) {
    const list = this.obstacles.list, dt = this.clock === null ? 0 : Math.max(0, clock - this.clock);
    this.clock = clock;
    for (const [ob, m] of this.meshes) {
      if (list.includes(ob)) continue;
      this.group.remove(m); disposeModel(m); this.meshes.delete(ob);
    }
    for (const ob of list) {
      const car = ob.type === 'parked';
      let m = this.meshes.get(ob);
      if (!m) {
        m = car ? makeCar(ob.model) : makePerson(ob.model);
        if (car) { fitCar(m, ob.carType); m.rotation.order = 'YXZ'; }
        this.group.add(m); this.meshes.set(ob, m);
      }
      // (a person by the line's rule, on no footway, shows once they walk, as the line game's)
      m.visible = car || ob.state === 'walking' || !!ob.near;
      m.position.set(ob.x, ob.z, -ob.y);
      m.rotation.y = Math.atan2(ob.hx, -ob.hy);
      if (!car) continue;
      m.rotation.x = -ob.pose.pitch; m.rotation.z = ob.pose.roll;
      if (ob.age < FADE) { ob.age += dt; m.userData.alpha = Math.min(1, ob.age / FADE); setOpacity(m, m.userData.alpha); }
    }
  }

  dispose() {
    this.scene.remove(this.group);
    disposeModel(this.group);
    this.meshes.clear();
  }
}
