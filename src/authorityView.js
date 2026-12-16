// SPDX-License-Identifier: AGPL-3.0-or-later
// Follow a replicated tram in the normal streamed city. This view cannot step the world or request a signal.
import { startCity } from './cityMain.js';
import { GraphRoute } from './graphRoute.js';
import { makeT3, placeConsist, poseT3, makeTramSignal, disposeModel } from './models.js';

const note = document.querySelector('output');
const load = { get: (url) => fetch(url), plan() {}, begin() {} };
let cab = false;
document.querySelector('button').onclick = (e) => {
  cab = !cab;
  e.target.textContent = cab ? 'Chase' : 'Driver';
};

async function viewer({ graph, scene, camera, renderer, world, tiles, objects, tracks, step, draw }) {
  const file = await (await fetch('data/city.routes.json')).json();
  const routes = new Map(file.routes.filter((r) => r.status === 'covered').map((r) => [r.shape, r.edges]));
  const paths = new Map(), models = new Map(), heads = new Map();
  const heights = new Map(tracks.filter((t) => t.zs).map((t) => [t.e, t.zs]));
  function height(edge, off) {
    const z = heights.get(edge);
    if (!z?.length) return NaN;
    const f = Math.max(0, Math.min(z.length - 1, off / step)), i = Math.floor(f);
    return z[i] + ((z[i + 1] ?? z[i]) - z[i]) * (f - i);
  }
  function at(r, s) {
    const q = r.placeAt(Math.max(0, Math.min(r.length, s)));
    const [x, y] = graph.pointAlong(q.edge, 0, q.off);
    return [x, y, height(q.edge, q.off), 0];
  }
  function signal(h) {
    const a = graph.pointAlong(h.edge, 0, h.off - 1), b = graph.pointAlong(h.edge, 0, h.off + 1);
    const d = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const dx = (b[0] - a[0]) * h.dir / d, dy = (b[1] - a[1]) * h.dir / d;
    const obj = makeTramSignal();
    obj.position.set(h.x + dy * 2.4, height(h.edge, h.off), -(h.y - dx * 2.4));
    obj.rotation.y = Math.atan2(-dx, dy);
    world.add(obj);
    heads.set(h.key, obj);
    return obj;
  }
  let target, current, received, duration = 100, ready = false, loading = false;
  async function loadAround(x, y) {
    loading = true;
    await tiles.settle([[x, y]], 250, null, scene.fog.far);
    const start = performance.now();
    while (objects && performance.now() - start < 15000) {
      objects.tick();
      if (objects.settled) break;
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
    tiles.trim = true;
    ready = true;
    note.hidden = true;
  }
  window.showCity = (id, rows, msg, hello) => {
    if (!hello.version.startsWith(graph.build + '/')) { note.textContent = 'Different graph version'; return; }
    target = id;
    current = rows;
    received = performance.now();
    const seen = new Set(), aspects = new Map(msg.aspects);
    for (const h of hello.heads) {
      const aspect = aspects.get(h.key);
      if (!aspect) continue;
      const obj = heads.get(h.key) || signal(h);
      obj.userData.set(aspect, h);
      seen.add(h.key);
    }
    for (const [key, obj] of heads) if (!seen.has(key)) {
      world.remove(obj); disposeModel(obj); heads.delete(key);
    }
    duration = msg.player?.drive ? 50 : 100;
    for (const [key, row] of rows) {
      if (!routes.has(row.shape)) continue;
      if (!paths.has(row.shape)) paths.set(row.shape, new GraphRoute(graph, routes.get(row.shape)));
      const v = models.get(key);
      if (v && v.trip === row.trip) {
        v.from = v.to; v.to = row.s;
        continue;
      }
      if (v) { world.remove(v.model); disposeModel(v.model); }
      const model = makeT3({ line: row.line, cars: row.cars, dest: row.head, run: String(row.number || '') });
      models.set(key, { trip: row.trip, model, from: row.s, to: row.s, path: paths.get(row.shape) });
      world.add(model);
    }
    for (const [key, v] of models) if (!rows.get(key)?.shape) {
      world.remove(v.model); disposeModel(v.model); models.delete(key);
    }
  };
  const frame = (now) => {
    requestAnimationFrame(frame);
    const me = models.get(target);
    if (!me) return;
    const f = Math.min(1, Math.max(0, (now - received) / duration));
    const s = me.from + (me.to - me.from) * f;
    const [x, y, z] = at(me.path, s);
    if (!Number.isFinite(z)) return;
    if (!ready) {
      if (!loading) loadAround(x, y).catch((e) => { note.textContent = e.message; console.error(e); });
      return;
    }
    const a = at(me.path, s - 2), b = at(me.path, s + 2);
    const d = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const dx = (b[0] - a[0]) / d, dy = (b[1] - a[1]) / d;
    const back = cab ? -0.5 : 18 + 15 * current.get(target).cars;
    camera.position.set(x - back * dx, z + (cab ? 2.45 : 12), -y + back * dy);
    camera.lookAt(x + dx * 18, z + (cab ? 2.2 : 1), -y - dy * 18);
    camera.updateMatrixWorld();
    for (const [id, v] of models) {
      const q = v.from + (v.to - v.from) * f, p = at(v.path, q), row = current.get(id);
      v.model.visible = Number.isFinite(p[2]) && Math.hypot(x - p[0], y - p[1]) < 600 && (!cab || id !== target);
      if (!v.model.visible) continue;
      placeConsist(v.model, q, (u) => at(v.path, u));
      poseT3(v.model, { doors: +row.doors, front: +row.doors, braking: row.speed < 0.1, indicate: null });
    }
    tiles.tick(now, camera, null, 0, scene.fog.far);
    draw(now);
    renderer.render(scene, camera);
  };
  requestAnimationFrame(frame);
}
startCity(load, new URLSearchParams(), [], viewer).catch((e) => { note.textContent = e.message; console.error(e); });
