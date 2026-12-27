// SPDX-License-Identifier: AGPL-3.0-or-later
// The rear view has a separate texture cadence. Its cached picture must still be composited after
// every main draw, or the main scene wipes it on the frames between updates (#79).
import * as THREE from 'three';
import { rectOf } from './boxes.js';

const PERIOD = 1000 / 30, FAR = 300;
// The scene's fog (180-950 m) is thin at 300 m: buildings would vanish at the far plane behind the tram.
const FOG_NEAR = FAR * 0.4;
// A machine whose frames come slower than the mirror's 30 Hz drew the mirror's picture in every frame: a second walk
// of the scene, 46 % of the main draw's time on the processor (the city's page, the CPU slowed four times, #705).
// There it draws in every other frame, while the frames come under SLOW ms apart (a picture older than that is
// drawn anew whatever the last frame did). SLOW was 100 ms until 2026-12-20: the tester's N100 draws 9 to 11 frames
// a second, right at that limit, and drew the mirror in about four frames of five (8.0 ms a frame of 9.9 ms a
// picture, #705). At 250 ms the rule holds down to 4 frames a second, where the mirror shows 2 pictures a second.
const SLOW = 250;

export class Mirror {
  constructor(renderer, scene, element, hidden = []) {
    Object.assign(this, { renderer, scene, element, hidden });
    this.camera = new THREE.PerspectiveCamera(30, 150 / 190, 0.3, FAR);
    // The canvas smooths the quad's outline only. Its image needs multisampling on the target itself.
    const aa = renderer.getContext().getContextAttributes()?.antialias;
    const samples = aa ? Math.min(4, renderer.capabilities.maxSamples) : 0;
    this.target = new THREE.WebGLRenderTarget(240, 304, { samples });
    this.scene = new THREE.Scene();
    this.view = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const g = new THREE.PlaneGeometry(2, 2), uv = g.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setX(i, 1 - uv.getX(i));
    this.scene.add(new THREE.Mesh(g, new THREE.MeshBasicMaterial({ map: this.target.texture })));
    this.source = scene;
    this.last = null;
    this.drew = false; // (the last frame drew the mirror's picture, at `drewAt` ms)
    this.stats = { updates: 0, presents: 0, far: FAR, maxHz: 30, excluded: hidden.length };
  }

  draw(now, active, pose, model) {
    const R = this.renderer, box = rectOf(this.element); // (kept between the changes that move it, #706)
    if (box.width <= 12 || box.height <= 12) return;
    const th = Math.round(Math.max(120, Math.min(640, (box.height - 12) * R.getPixelRatio())));
    const resized = th !== this.target.height;
    if (resized) this.target.setSize(Math.round(th * 150 / 190), th);
    const due = this.last === null || now - this.last >= PERIOD - .01;
    const again = this.drew && now - this.drewAt < SLOW; // (the last frame drew it: this one shows that picture)
    this.drew = false;
    if (resized || this.last === null || active && due && !again) {
      pose(this.camera);
      const visibility = this.hidden.map(o => o.visible), vis = model.visible;
      const target = R.getRenderTarget(), fog = this.source.fog, near = fog?.near, far = fog?.far;
      const auto = this.source.matrixWorldAutoUpdate;
      try {
        for (const o of this.hidden) o.visible = false;
        model.visible = true;
        // (the scene's own fog drawn nearer, not another Fog put in its place: three.js makes every material's program
        // parameters anew when the scene's fog is another object, twice a frame here, #1006)
        if (fog) { fog.near = FOG_NEAR; fog.far = FAR; }
        R.setRenderTarget(this.target);
        // Both games draw the world first, including the matrices of the hidden player car.
        // Visibility and fog change here, but only the separate rear camera needs a new pose.
        this.source.matrixWorldAutoUpdate = false;
        R.render(this.source, this.camera);
      } finally {
        this.source.matrixWorldAutoUpdate = auto;
        R.setRenderTarget(target);
        if (fog) { fog.near = near; fog.far = far; }
        model.visible = vis;
        this.hidden.forEach((o, i) => { o.visible = visibility[i]; });
      }
      // Keep the cadence's phase across 60/120/144 Hz and slow frames; never catch up with a burst.
      this.last = this.last === null || resized ? now :
        this.last + Math.max(1, Math.floor((now - this.last + .01) / PERIOD)) * PERIOD;
      this.stats.updates++;
      this.drew = true; this.drewAt = now;
    }
    const viewport = R.getViewport(new THREE.Vector4()), scissor = R.getScissor(new THREE.Vector4());
    const clipping = R.getScissorTest(), clear = R.autoClear;
    try {
      R.setViewport(box.left + 6, innerHeight - box.bottom + 6, box.width - 12, box.height - 12);
      R.setScissor(box.left + 6, innerHeight - box.bottom + 6, box.width - 12, box.height - 12);
      R.setScissorTest(true);
      R.autoClear = false;
      R.render(this.scene, this.view);
      this.stats.presents++;
    } finally {
      R.autoClear = clear;
      R.setScissorTest(clipping);
      R.setScissor(scissor);
      R.setViewport(viewport);
    }
  }
}
