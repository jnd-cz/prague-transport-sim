# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable's trams near the camera, drawn as instances (src/nearTrams.js, #908), against their own models.

Usage: python -P -E tools/test_near_trams.py [--synthetic] [--pictures DIR]

Part 1 (no world data needed; the T3 is in git): a set of two cars drawn by the instances and then by its own model, at
12, 40 and 160 px a metre, from the front, the side and the rear (its lamps from the front's other side too): standing, with its doors half open, braking, its
indicators lit and in their dark half, the collector low and high, another sign, in a curve, and before a second set: the
two pictures' difference over the trams' pixels, and eight draw calls at most. Each state is taken on while the model is
hidden, as on a ride. Then what is drawn from there and what is not: a livery, more sets than there is room for, a set
gone far, one no longer asked for, one only the mirror sees. Our own set in the mirror's picture: the same as its model's in as
many draws, its passenger there too, and nothing of it from here in the camera's.
Part 2 (with the city's data): at the reference place the near trams' own draw calls stay under a budget, each set is drawn
once, the mirror draws ours from here, and the trams' state is the same with and without the instances.
--pictures: both pictures of every case side by side, and the page's own at the reference place.
"""
import argparse
import faulthandler
import functools
import http.server
import os
import re
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402
from test_far_trams import NEEDS, READY, ROOT, Quiet, importmap, picture  # noqa: E402

# the difference allowed over the trams' pixels: its mean (of 255) and the share of them more than 48 apart. The geometry is
# the same to a hundredth of a millimetre, so what is left is the edges' antialiasing and the cards at half the size
# (24 Dec 2026: set before the first run, to be drawn in to what it measures)
MEAN, SHARE = 1.5, 0.01
# the draws of all near trams together, in one view: a material each (src/nearTrams.js)
CALLS = 8

SYNTHETIC = r"""async (pictures) => {
  const THREE = await import('three'), models = await import('/src/models.js'), vehicles = await import('/src/vehicles.js');
  const { loadRigged } = await import('/src/rigged.js'), { T3 } = await import('/src/tram.js');
  const { NearTrams, SETS } = await import('/src/nearTrams.js'), { CityTrams } = await import('/src/cityTrams.js'), { poseMirror } = await import('/src/cameras.js');
  await vehicles.loadRegistry();
  const man = vehicles.byId.get('t3h');
  const files = await Promise.all([man.model, man.rig].map(async (f) => {
    const r = await fetch('/' + vehicles.fileUrl(man, f));
    return { ok: r.ok, json: () => r.json(), arrayBuffer: () => r.arrayBuffer() };
  }));
  await loadRigged(man, files[0], files[1], T3, 5.34);
  const W = 960, H = 540, R = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  R.setSize(W, H, false);
  R.toneMapping = THREE.ACESFilmicToneMapping;
  const scene = new THREE.Scene(), world = new THREE.Group(), camera = new THREE.PerspectiveCamera(30, W / H, 0.5, 2000);
  scene.background = new THREE.Color(0x8fa0a8);
  scene.add(world, new THREE.HemisphereLight(0xdfe8f0, 0x6b665c, 2.2));
  const sun = new THREE.DirectionalLight(0xfff4e0, 2.4);
  sun.position.set(40, 60, 30);
  scene.add(sun);
  const near = new NearTrams(world, 't3h', R);
  // (the city's trams' own far(), _poseLook() and pose, on sets that need no graph; some km from the origin, as the city's stand)
  const trams = Object.assign(Object.create(CityTrams.prototype), { t: 0, turns: new WeakMap(), _st: {}, looks: (n) => n.show });
  const X = 5000, Y = 7000, straight = (y) => (s) => [X + s, Y + y, 0, 0];
  const bend = (s) => [X + 4.5 + 25 * Math.sin((s - 4.5) / 25), Y + 25 * (1 - Math.cos((s - 4.5) / 25)), 0.03 * (s - 4.5), 0];
  const pose = (n) => { models.placeConsist(n.model, n.posed, n.at); n.model.userData.moved = true; n.lookKey = undefined; trams._poseLook(n.model.userData.vehicle, n); };
  const make = (at) => {
    const model = models.makeT3({ line: '17', cars: 2, vehicle: 't3h', dest: 'Vozovna Kobylisy', run: '05' });
    model.userData.vehicle = { run: 0, cars: 2 };
    const n = { model, posed: 20, at, v: 0, doorU: 0, collector: 5.34, show: { braking: false, indicate: null } };
    world.add(model);
    pose(n);
    return n;
  };
  const n = make(straight(0)), beside = make(straight(3.6));
  world.remove(beside.model);
  const shot = () => {
    R.render(scene, camera);
    const c = document.createElement('canvas');
    c.width = W; c.height = H;
    const x = c.getContext('2d', { willReadFrequently: true });
    x.drawImage(R.domElement, 0, 0);
    return { c, d: x.getImageData(0, 0, W, H).data, calls: R.info.render.calls };
  };
  const compare = (a, b, bg) => {
    let px = 0, sum = 0, off = 0;
    const box = [W, H, 0, 0];
    for (let i = 0; i < a.length; i += 4) {
      const on = (q) => Math.abs(q[i] - bg[i]) + Math.abs(q[i + 1] - bg[i + 1]) + Math.abs(q[i + 2] - bg[i + 2]) > 12;
      if (!on(a) && !on(b)) continue;
      const e = (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2])) / 3, k = i / 4, x = k % W, y = (k - x) / W;
      px++; sum += e; if (e > 48) off++;
      box[0] = Math.min(box[0], x); box[1] = Math.min(box[1], y); box[2] = Math.max(box[2], x); box[3] = Math.max(box[3], y);
    }
    return { px, mean: sum / px, share: off / px, box };
  };
  const count = (d, f) => { let k = 0; for (let i = 0; i < d.length; i += 4) if (f(d[i], d[i + 1], d[i + 2])) k++; return k; };
  const amber = (r, g, b) => r > 200 && g > 90 && b < 90 && r - b > 150, red = (r, g, b) => r > 215 && g < 90 && b < 90;
  const REST = { doorU: 0, collector: 5.34, show: { braking: false, indicate: null }, at: straight(0), posed: 20 };
  const lit = (indicate) => ({ show: { braking: true, indicate } });
  const states = { standing: {}, 'doors half open': { doorU: 0.5 }, braking: lit(null), 'indicating left': lit('left'), 'indicating right': lit('right'),
    'the dark half of a blink': { ...lit('left'), t: 0.4 }, 'low wire': { collector: 4.4 }, 'high wire': { collector: 6 }, 'another sign': { sign: ['9', null] },
    'in a curve, a little on': { at: bend, posed: 20.4, doorU: 0.3 }, 'a second set beside': { two: true, doorU: 1 } };
  // (the set's cars run along map x from 20 m back; near by, the view is on one end or on the first car's doors)
  const mid = new THREE.Vector3(X + 4.5, 1.6, -Y), views = { front: [0.5, 12], side: [Math.PI / 2, 9], rear: [Math.PI - 0.5, -3.5], 'front left': [-0.5, 12] };
  const out = { cases: [], SETS };
  for (const px of [12, 40, 160]) for (const [view, [a, end]] of Object.entries(views)) for (const [state, s] of Object.entries(states)) {
    if (view === 'side' && s.show) continue; // (the lamps are at the ends)
    if (view === 'front left' && !s.show) continue; // (for the indicator of that side)
    const d = H / (2 * Math.tan(camera.fov * Math.PI / 360)) / px, look = px > 100 ? new THREE.Vector3(X + end, state.endsWith('wire') ? 4.2 : 1.6, -Y) : mid;
    camera.position.set(look.x + d * Math.cos(a), px > 100 ? 2.6 : 4, look.z + d * Math.sin(a));
    camera.lookAt(look);
    const sets = s.two ? [n, beside] : [n];
    if (s.two) world.add(beside.model);
    trams.t = s.t ?? 0; // (0: the indicators' lit half)
    for (const m of sets) {
      Object.assign(m, REST, { doorU: s.doorU ?? 0, collector: s.collector ?? 5.34, show: s.show ?? REST.show, posed: s.posed ?? 20, at: m === beside ? straight(3.6) : s.at ?? REST.at });
      models.setConsistLine(m.model, ...(s.sign ?? ['17', 'Vozovna Kobylisy']));
      pose(m); // (hidden still from the case before)
      if (!near.take(m)) throw new Error('a set not taken');
    }
    near.sync(camera);
    const inst = shot(), hidden = sets.every((m) => !m.model.visible);
    near.sync(camera); // (not asked for: given back)
    const own = shot(), shown = sets.every((m) => m.model.visible);
    world.visible = false; const bg = shot(); world.visible = true;
    const q = compare(own.d, inst.d, bg.d);
    let url = null;
    if (pictures) {
      const e = px === 12 ? 4 : px === 40 ? 2 : 1, [x0, y0, x1, y1] = [Math.max(0, q.box[0] - 4), Math.max(0, q.box[1] - 4), Math.min(W, q.box[2] + 5), Math.min(H, q.box[3] + 5)], w = x1 - x0, h = y1 - y0;
      const c = document.createElement('canvas');
      c.width = 2 * w * e + 10; c.height = h * e;
      const g = c.getContext('2d');
      g.imageSmoothingEnabled = false;
      g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
      g.drawImage(own.c, x0, y0, w, h, 0, 0, w * e, h * e);
      g.drawImage(inst.c, x0, y0, w, h, w * e + 10, 0, w * e, h * e);
      url = c.toDataURL('image/png');
    }
    out.cases.push({ scale: px, view, state, // (px in q: the pixels compared)
      name: `${px} px a metre, ${view}, ${state}`, ...q, calls: [own.calls, inst.calls], hidden, shown, picture: url,
      amber: [count(own.d, amber), count(inst.d, amber)], red: [count(own.d, red), count(inst.d, red)] });
    if (s.two) world.remove(beside.model);
  }
  // gone far and back near; a livery; more sets than there is room for
  Object.assign(n, REST); trams.t = 0; pose(n);
  camera.position.set(X + 20, 5, -Y + 40); camera.lookAt(mid);
  const seen = () => [n.model.visible, near.sets];
  near.take(n); near.sync(camera);
  out.levels = [seen()];
  trams.far(n, true); near.sync(camera); out.levels.push(seen());
  trams.far(n, false); out.levels.push(seen()); near.take(n); near.sync(camera); out.levels.push(seen());
  near.sync(camera); out.levels.push(seen());
  n.model.userData.dealt = { livery: 'one' }; out.livery = near.take(n); n.model.userData.dealt = null;
  // (drawn from here as its lights are hung on it: src/christmasTram.js is loaded after the first trams, #1547)
  near.take(n); near.sync(camera); out.festive = [seen()];
  n.model.userData.festive = 'single'; out.festive.push(near.take(n)); near.sync(camera); out.festive.push(seen());
  delete n.model.userData.festive;
  const many = Array.from({ length: SETS + 3 }, (_, i) => make(straight(4 * i)));
  const ask = () => many.filter((m) => near.take(m)).length;
  camera.position.set(X - 40, 60, -Y + 260); camera.lookAt(X, 0, -Y - 40);
  out.many = { taken: ask(), of: many.length };
  near.sync(camera);
  Object.assign(out.many, { sets: near.sets, cars: near.cars, drawn: near.drawn, own: many.filter((m) => m.model.visible).length });
  for (const m of many.filter((m) => m.model.visible)) world.remove(m.model);
  world.remove(n.model);
  R.render(scene, camera);
  out.many.calls = R.info.render.calls;
  const rear = camera.clone();
  camera.lookAt(X, 0, -Y + 2000);
  ask(); near.sync(camera); out.many.behind = near.drawn;
  ask(); near.sync(camera, rear); out.many.mirror = near.drawn;
  // our own set, in the mirror's picture alone, as the game's mirror sees it; a box on its car stands for a passenger
  for (const m of many) world.remove(m.model);
  const ours = make(straight(0)), back = new THREE.PerspectiveCamera(30, W / H, 0.3, 300);
  const rider = new THREE.Mesh(new THREE.BoxGeometry(2.8, 1.7, 0.4), new THREE.MeshLambertMaterial({ color: 0x20a040 }));
  rider.position.set(0, 1.8, 0);
  ours.model.userData.cars[1].userData.rig.full.add(rider);
  const view = camera.clone();
  out.ours = [];
  for (const [state, s] of Object.entries({ standing: {}, 'doors open': { doorU: 1 }, indicating: lit('right'), 'in a curve': { at: bend, posed: 20.4, doorU: 0.4 }, 'another sign': { sign: ['9', null] } })) {
    Object.assign(ours, REST, { doorU: s.doorU ?? 0, show: s.show ?? REST.show, posed: s.posed ?? 20, at: s.at ?? REST.at });
    models.setConsistLine(ours.model, ...(s.sign ?? ['17', 'Vozovna Kobylisy']));
    trams.t = 0; pose(ours);
    ours.model.updateMatrixWorld(true);
    poseMirror(back, ours.model); back.updateMatrixWorld(); // (as the game's mirror looks back along the set)
    near.sync(view, back, ours.model);
    camera.copy(back); camera.updateProjectionMatrix();
    const own = shot(), group = near.ours.group;
    const shown = [group.visible];
    near.mirrored(true); const inst = shot(); shown.push(group.visible); near.mirrored(false); shown.push(group.visible);
    const again = shot();
    ours.model.visible = false; const bg = shot(); ours.model.visible = true;
    rider.visible = false; near.mirrored(true); const empty = shot(); near.mirrored(false); rider.visible = true;
    out.ours.push({ state, ...compare(own.d, inst.d, bg.d), calls: [own.calls, inst.calls], again: compare(own.d, again.d, bg.d).mean, shown, rider: compare(inst.d, empty.d, bg.d).mean > 0,
      picture: pictures ? inst.c.toDataURL('image/png') : null, own: pictures ? own.c.toDataURL('image/png') : null });
  }
  near.dispose();
  out.gone = !world.children.includes(near.group) && !world.children.includes(near.ours.group) && many.every((m) => m.model.visible);
  return out;
}"""

# the city's page at the reference place, held at one moment: the near trams' draws, by drawing it with and without them
CITY = r"""async () => {
  const page = window.perfTest.page, ctx = await page.day(), { cityReference } = await import('/src/perfTest.js');
  const covered = new Set(ctx.routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape));
  const ref = cityReference(ctx.day, covered, '17', 'Palackého náměstí', 8 * 3600);
  document.getElementById('optModel').value = 't3h';
  window.runSeed = 1;
  await window.cityPage.begin(`?trip=${encodeURIComponent(ref.id)}&stop=${ref.si}&traffic=off`);
  window.menu.back?.();
  if (window.gfx) window.gfx.fixed = true;
  const A = window.ride;
  A.paused = true;
  A.step(1 / 60, 600);
  for (let i = 0; i < 400 && !(window.tileObjects?.settled && i > 60); i++) await new Promise((ok) => setTimeout(ok, 50));
  const R = window.renderer, scene = A.mirror.source, render = R.render, cams = {}, calls = {};
  const mine = window.world.getObjectByName('our tram in the mirror'), ours = {};
  R.render = function (sc, cam) { render.call(this, sc, cam); if (sc === scene) { const k = cam === A.mirror.camera ? 'mirror' : 'main'; cams[k] = cam; calls[k] = R.info.render.calls; ours[k] = !!mine?.visible; } };
  for (let i = 0; i < 12; i++) await new Promise((ok) => requestAnimationFrame(ok));
  R.render = render;
  const all = [...A.trams.near.values()], near = all.filter((n) => !n.far), group = window.world.getObjectByName('near trams');
  const worn = (n) => !!(n.model.userData.livery || n.model.userData.festive || n.model.userData.dealt?.livery), own = near.filter((n) => n.model.visible);
  // (one view drawn again with the near trams and without)
  const drawn = (cam) => { R.render(scene, cam); return R.info.render.calls; }, trams = {};
  for (const [k, cam] of Object.entries(cams)) {
    const whole = drawn(cam);
    for (const n of own) n.model.visible = false;
    if (group) group.visible = false;
    trams[k] = whole - drawn(cam);
    for (const n of own) n.model.visible = true;
    if (group) group.visible = true;
  }
  return { calls, trams, ours, all: all.length, near: near.length, own: own.length, worn: near.filter(worn).length, group: !!group,
    drawn: group ? group.children[0].count : 0, seen: near.filter((n) => n.model.visible).length,
    state: all.map((n) => `${n.model.userData.vehicle.line}/${n.model.userData.vehicle.run} ${n.place.s.toFixed(3)} ${n.v.toFixed(3)} ${n.doorU ?? 0}`).sort() };
}"""


def watched(page):
    """The page's errors, three.js's own among them: a shader that does not compile is only a line on the console."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text[:600]) if m.type == "error" and "THREE" in m.text or "drawn as their own models" in m.text else None)
    return errors


def synthetic(browser, base, pictures):
    page = browser.new_page(viewport={"width": 960, "height": 540})
    errors = watched(page)
    page.route(base + "/__near.html", lambda route: route.fulfill(
        content_type="text/html", body=f"<!doctype html><html><head>{importmap()}</head><body></body></html>"))
    page.goto(base + "/__near.html")
    r = page.evaluate(SYNTHETIC, bool(pictures))
    page.close()
    want = {f"no page or shader error {errors[:2]}": not errors}
    for c in r["cases"]:
        print(f"  {c['name']}: {c['px']} pixels, {c['mean']:.2f} of 255 apart on average, {c['share']:.2%} over 48; calls {c['calls'][0]} -> {c['calls'][1]}; "
              f"amber {c['amber'][0]} / {c['amber'][1]}, red {c['red'][0]} / {c['red'][1]}")
        if pictures:
            picture(c["picture"], os.path.join(pictures, re.sub(r"[^a-z0-9]+", "-", c["name"].lower()) + ".png"))
        want[f"{c['name']}: like its own model ({c['mean']:.2f}, {c['share']:.2%})"] = c["mean"] <= MEAN and c["share"] <= SHARE
        want[f"{c['name']}: at most {CALLS} draw calls, its own model hidden meanwhile and shown after ({c['calls']})"] = (
            0 < c["calls"][1] <= CALLS < c["calls"][0] and c["hidden"] and c["shown"])
    # (the amber an indicator adds to the same view of the set only braking: its head lamps have some of their own)
    rest = {(c["scale"], c["view"]): c["amber"] for c in r["cases"] if c["state"] == "braking"}
    lamps = {s: [max(c["amber"][i] - rest[c["scale"], c["view"]][i] for c in r["cases"] if c["state"] == s) for i in (0, 1)]
             for s in ("indicating left", "indicating right", "the dark half of a blink")}
    want[f"an indicator lit is seen in both pictures, none in the dark half of its blink ({lamps})"] = (
        min(lamps["indicating left"] + lamps["indicating right"]) > 100 and max(lamps["the dark half of a blink"]) < 10)
    want[f"near, gone far, back, taken again, given back: its model shown and the sets drawn from here ({r['levels']})"] = (
        r["levels"] == [[False, 1], [False, 0], [True, 0], [False, 1], [True, 0]])
    m = r["many"]
    want["a set in a livery keeps its own model"] = not r["livery"]
    want[f"a set with lights of its own hung on it goes back to its own model in the same frame ({r['festive']})"] = r["festive"] == [[False, 1], False, [True, 0]]
    want[f"past {r['SETS']} sets their own models, the rest in {CALLS} calls ({m})"] = (
        m["taken"] == m["sets"] == r["SETS"] and m["own"] == m["of"] - r["SETS"] and 0 < m["drawn"] <= m["cars"] and 0 < m["calls"] <= CALLS)
    want[f"none drawn out of the view, the ones only the mirror sees drawn ({m})"] = m["behind"] == 0 and m["mirror"] == m["drawn"]
    for c in r["ours"]:
        print(f"  our own set in the mirror, {c['state']}: {c['px']} pixels, {c['mean']:.2f} of 255 apart on average, {c['share']:.2%} over 48; calls {c['calls'][0]} -> {c['calls'][1]}")
        if pictures:
            for k, name in (("own", "own-model"), ("picture", "instances")):
                picture(c[k], os.path.join(pictures, f"mirror-{c['state'].replace(' ', '-')}-{name}.png"))
        want[f"ours in the mirror, {c['state']}: like its own model ({c['mean']:.2f}, {c['share']:.2%})"] = c["px"] > 5000 and c["mean"] <= MEAN and c["share"] <= SHARE
        want[f"ours in the mirror, {c['state']}: at most {CALLS} draw calls and its passenger ({c['calls']})"] = 0 < c["calls"][1] <= CALLS + 1 < c["calls"][0]
        want[f"ours in the mirror, {c['state']}: from here in its picture alone, its model as before after ({c['shown']}, {c['again']:.2f})"] = c["shown"] == [False, True, False] and c["again"] == 0
    want["ours in the mirror: its passenger is seen in one picture at least"] = any(c["rider"] for c in r["ours"])
    want["taken out of the world at the ride's end, the models shown again"] = r["gone"]
    return want


def city(browser, base, pictures):
    got = {}
    for name, query in (("instances", ""), ("own models", "&gfx=nonearinst")):
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        errors = watched(page)
        page.goto(f"{base}/?line=city{query}", timeout=300000)
        page.wait_for_function(READY, timeout=300000)
        got[name] = {**page.evaluate(CITY), "errors": errors}
        if pictures:
            os.makedirs(pictures, exist_ok=True)
            page.screenshot(path=os.path.join(pictures, f"reference-{name.replace(' ', '-')}.png"))
        page.close()
    a, b = got["instances"], got["own models"]
    for view in ("main", "mirror"):
        print(f"  the reference place, {view}: {b['calls'].get(view)} -> {a['calls'].get(view)} calls, the {a['near']} near trams' of them {b['trams'].get(view)} -> {a['trams'].get(view)}")
    return {
        f"no page or shader error {(a['errors'] + b['errors'])[:2]}": not a["errors"] and not b["errors"],
        f"every near tram drawn from here, but one in a livery or in lights ({a['near']} near of {a['all']}, {a['own']} their own models, {a['worn']} in one)":
            a["group"] and a["near"] > 0 and a["own"] == a["worn"],
        f"without them each its own model ({b['own']} of {b['near']})": not b["group"] and b["own"] == b["near"] == a["near"],
        "the trams' state is the same": a["state"] == b["state"],
        f"ours drawn from here in the mirror alone ({a['ours']}; own models {b['ours']})": a["ours"] == {"main": False, "mirror": True} and not any(b["ours"].values()),
        f"the mirror's calls fall by more than the near trams' ({b['calls']} -> {a['calls']})":
            b["calls"]["mirror"] - a["calls"]["mirror"] > b["trams"].get("mirror", 0) - a["trams"].get("mirror", 0) + 60,
        f"the near trams' draw calls stay within {CALLS} a view ({a['trams']}; own models {b['trams']})":
            0 < a["trams"]["main"] <= CALLS + 69 * a["worn"] and a["trams"]["main"] < b["trams"]["main"] and a["trams"].get("mirror", 0) <= CALLS + 69 * a["worn"],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--synthetic", action="store_true", help="part 1 only (no world data needed)")
    ap.add_argument("--pictures", default="")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    faulthandler.dump_traceback_later(900, exit=True)  # the whole test: page.evaluate has no time limit
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    want = {}
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            want.update(synthetic(browser, base, args.pictures))
            if missing and not args.synthetic:
                print(f"(part 2 skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
            elif not args.synthetic:
                want.update(city(browser, base, args.pictures))
            browser.close()
    finally:
        server.shutdown()
    faulthandler.cancel_dump_traceback_later()
    fails = [k for k, ok in want.items() if not ok]
    for k in fails:
        print("FAIL", k)
    print(f"near trams: {len(want) - len(fails)} of {len(want)} checks: {'FAIL' if fails else 'pass'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
