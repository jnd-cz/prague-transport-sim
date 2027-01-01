# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable's trams far off, drawn as instances (src/farTrams.js, #908), against their own models.

Usage: python -P -E tools/test_far_trams.py [--synthetic] [--pictures DIR]

Part 1 (no world data needed; the T3 is in git): a set of two cars drawn by its own model and then by the instances, at
the size they take over (10 px a metre) and at 4 and 2, each a simpler body, from the front, the side and the rear, with its
doors shut and open, the collector low: the two pictures' difference over the tram's pixels, held to what its own model
differs from itself by half a pixel further; the light its brake lamps and indicators add at 30; the bodies' triangles; five draw calls at most for any number of sets, the mirror's own cars alone in its
picture; the switch from its own model with a gap between; a set back near is posed as it stands.
Part 2 (with the city's data): the reference place's draw calls stay under a budget with the instances, the state of the
trams is the same with and without them, and each set is drawn once.
--pictures: both pictures of every case side by side, five times enlarged, and the page's own at the reference place.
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
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]
# the difference allowed over a tram's pixels, its mean (of 255) and the share of them more than 48 apart: what the car's own
# model differs from itself by when the picture moves half a pixel, as it does in a frame or two of a drive, or these where
# that is less (the whole bodies at the instances' own look: at most 3.4 and 1.7 %, 24 Dec 2026)
MEAN, SHARE = 5.0, 0.03
# the triangles of a car's body at each level at most (whole: 50,476)
BODIES = (23000, 14000, 10000)
# and of the far trams at the reference place, main view and mirror: 656,000 and as many with the whole bodies (24 Dec 2026)
TRIANGLES = 300000
# the draw calls of the main draw at the reference place, where 26 sets stand: 1,244 with every set its own model, 539 so (24 Dec 2026)
CALLS = 600

SYNTHETIC = r"""async () => {
  const THREE = await import('three'), models = await import('/src/models.js'), vehicles = await import('/src/vehicles.js');
  const { loadRigged } = await import('/src/rigged.js'), { T3 } = await import('/src/tram.js');
  const { FarTrams, FAR_PX, NEAR_PX, MAX } = await import('/src/farTrams.js'), { CityTrams } = await import('/src/cityTrams.js');
  await vehicles.loadRegistry();
  const man = vehicles.byId.get('t3h');
  const files = await Promise.all([man.model, man.rig].map(async (f) => {
    const r = await fetch('/' + vehicles.fileUrl(man, f));
    return { ok: r.ok, json: () => r.json(), arrayBuffer: () => r.arrayBuffer() };
  }));
  await loadRigged(man, files[0], files[1], T3, 5.34);
  const W = 640, H = 360, R = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  R.setSize(W, H, false);
  R.toneMapping = THREE.ACESFilmicToneMapping;
  const scene = new THREE.Scene(), world = new THREE.Group(), camera = new THREE.PerspectiveCamera(30, W / H, 0.5, 2000);
  scene.background = new THREE.Color(0x8fa0a8);
  scene.add(world, new THREE.HemisphereLight(0xdfe8f0, 0x6b665c, 2.2));
  const sun = new THREE.DirectionalLight(0xfff4e0, 2.4);
  sun.position.set(40, 60, 30);
  scene.add(sun);
  const far = new FarTrams(world, 't3h');
  // (the city's trams' own far(), _poseLook() and pose, on sets that need no graph)
  const trams = Object.assign(Object.create(CityTrams.prototype), { t: 0, turns: new WeakMap(), _st: {}, looks: (n) => n.show });
  const make = (at) => {
    const model = models.makeT3({ line: '17', cars: 2, vehicle: 't3h', dest: 'Vozovna Kobylisy', run: '05' }), v = { run: 0, cars: 2 };
    model.userData.vehicle = v;
    const n = { model, posed: 20, at, v: 0, doorU: 0, collector: 5.34, show: { braking: false, indicate: null } };
    models.placeConsist(model, n.posed, n.at);
    world.add(model);
    trams._poseLook(v, n);
    return n;
  };
  const n = make((s) => [s, 0, 0, 0]);
  const shot = () => {
    scene.updateMatrixWorld();
    far.sync([n], camera, H / (2 * Math.tan(camera.fov * Math.PI / 360)));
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
  // (the light a lamp adds to the picture without it, in whole pixels of red: the seats are as red as the lamps)
  const added = (d, off) => { let k = 0; for (let i = 0; i < d.length; i += 4) k += Math.max(0, d[i] - off[i]) + Math.max(0, d[i + 1] - off[i + 1]); return k / 255; };
  const out = { cases: [], FAR_PX, NEAR_PX, MAX };
  const states = { shut: {}, open: { doorU: 1 }, braking: { show: { braking: true, indicate: null } }, left: { show: { braking: true, indicate: 'left' } },
    right: { show: { braking: true, indicate: 'right' } }, 'low wire': { collector: 4.6 } };
  // (the set's middle at the origin of the view: its cars run along map x from 20 m back)
  const mid = new THREE.Vector3(4.5, 1.6, 0), views = { front: 0.5, side: Math.PI / 2, rear: Math.PI - 0.5, 'other side': -Math.PI / 2, 'front left': -0.5 };
  const pick = (view, state) => view === 'rear' || (state === 'shut' || state === 'open' || state === 'low wire' ? true : view === 'front');
  let off = {}; // (the pictures at 30 px a metre before these lamps came on)
  for (const px of [30, FAR_PX, 4, 2]) for (const [view, a] of Object.entries(views)) for (const [state, s] of Object.entries(states)) {
    const lamps = ['braking', 'left', 'right'].includes(state);
    if (px === 30 ? !(lamps || state === 'shut') || view.includes('side') : view === 'front left' || !pick(view, state) || (px < FAR_PX && state !== 'shut' && state !== 'open')) continue;
    const d = H / (2 * Math.tan(camera.fov * Math.PI / 360)) / px;
    camera.position.set(mid.x + d * Math.cos(a), 4, mid.z + d * Math.sin(a));
    camera.lookAt(mid);
    Object.assign(n, { doorU: 0, collector: 5.34, show: { braking: false, indicate: null } }, s);
    trams.t = 0; // (the indicators' lit half)
    const seen = [];
    let own, inst;
    trams.far(n, false); n.lookKey = undefined; trams._poseLook(n.model.userData.vehicle, n);
    n.model.userData.moved = true;
    own = shot();
    camera.setViewOffset(W, H, 0.5, 0, W, H); const moved = shot(); camera.clearViewOffset();
    trams.far(n, true); n.lookKey = undefined; trams._poseLook(n.model.userData.vehicle, n);
    inst = shot();
    world.visible = false; const bg = shot(); world.visible = true;
    const q = compare(own.d, inst.d, bg.d), half = compare(own.d, moved.d, bg.d);
    // (both side by side, enlarged about the tram)
    const [x0, y0, x1, y1] = [Math.max(0, q.box[0] - 4), Math.max(0, q.box[1] - 4), Math.min(W, q.box[2] + 5), Math.min(H, q.box[3] + 5)], w = x1 - x0, h = y1 - y0, e = 5;
    const c = document.createElement('canvas');
    c.width = 2 * w * e + 10; c.height = h * e;
    const g = c.getContext('2d');
    g.imageSmoothingEnabled = false;
    g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
    g.drawImage(own.c, x0, y0, w, h, 0, 0, w * e, h * e);
    g.drawImage(inst.c, x0, y0, w, h, w * e + 10, 0, w * e, h * e);
    out.cases.push({ name: `${px} px a metre, ${view}, ${state}`, ...q, half, calls: [own.calls, inst.calls], picture: c.toDataURL('image/png'),
      light: px === 30 && lamps ? [added(own.d, off.own), added(inst.d, off.inst)] : null });
    if (px === 30 && (state === 'shut' || state === 'braking')) off = { own: own.d, inst: inst.d }; // (the indicators' states brake too)
  }
  // the levels: a gap between them; back near, posed where it stands now
  Object.assign(n, { doorU: 0, collector: 5.34, show: { braking: false, indicate: null } });
  trams.far(n, false); n.lookKey = undefined; trams._poseLook(n.model.userData.vehicle, n);
  out.levels = [11, 9, 11, 12.5, 11].map((px) => { trams.far(n, far.wants(n, px)); far.asked = 0; return !!n.far; });
  trams.far(n, true);
  n.posed = 60; models.placeConsist(n.model, n.posed, n.at); n.doorU = 1; trams._poseLook(n.model.userData.vehicle, n);
  const gear = n.model.userData.cars[0].userData.rig, before = gear.doors;
  trams.far(n, false);
  out.back = { visible: n.model.visible, level: n.model.userData.level, doors: [before, gear.doors], moved: n.model.userData.moved };
  // one far off that gets lights of its own hung on it, as src/christmasTram.js does (#1547): its own model from then on
  trams.far(n, far.wants(n, 5));
  const was = !!n.far;
  n.model.userData.festive = 'single';
  trams.far(n, far.wants(n, 5)); far.asked = 0;
  out.festive = [was, !!n.far, n.model.visible];
  delete n.model.userData.festive;
  out.bodies = { whole: far.whole, levels: far.levels.map((l) => l.triangles) };
  // many sets: five draws at most, none lost past the most drawn
  const many = [n, ...Array.from({ length: 95 }, (_, i) => make((s) => [s, 4 * (i + 1), 0, 0]))];
  camera.position.set(0, 60, 260); camera.lookAt(0, 0, -100);
  let asked = 0;
  for (const m of many) { const w = far.wants(m, 5); trams.far(m, w); if (w) asked += 2; }
  // (a mirror's camera that sees the first few alone)
  const k = H / (2 * Math.tan(camera.fov * Math.PI / 360)), back = new THREE.PerspectiveCamera(30, 0.8, 0.5, 300);
  back.position.set(60, 4, 3); back.lookAt(0, 1.6, 0);
  far.sync(many, camera, k, back, k);
  scene.updateMatrixWorld(); R.render(scene, camera);
  out.many = { asked, cars: far.cars, own: many.filter((m) => m.model.visible).length, sets: many.length, drawn: far.drawn };
  for (const m of many.filter((m) => m.model.visible)) world.remove(m.model);
  R.render(scene, camera);
  Object.assign(out.many, { calls: R.info.render.calls, rear: far.drawnRear, triangles: R.info.render.triangles });
  far.mirrored(true); R.render(scene, camera); out.many.rearTriangles = R.info.render.triangles; far.mirrored(false);
  // out of the view: nothing drawn
  camera.position.set(0, 5, 500); camera.lookAt(0, 5, 900); far.sync(many, camera, k);
  out.many.behind = far.drawn;
  far.dispose();
  out.gone = !world.children.includes(far.group);
  return out;
}"""

# the city's page at the reference place, held at one moment: its draws and its trams' state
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
  const R = window.renderer, scene = A.mirror.source, render = R.render;
  const calls = {}, triangles = {}, group = window.world.getObjectByName('far trams');
  R.render = function (sc, cam) {
    render.call(this, sc, cam);
    if (sc !== scene) return;
    const view = cam === A.mirror.camera ? 'mirror' : 'main';
    calls[view] = R.info.render.calls;
    triangles[view] = 0;
    if (group) for (const g of group.children) if (g.visible) for (const m of g.children) triangles[view] += m.count * m.geometry.index.count / 3;
  };
  for (let i = 0; i < 12; i++) await new Promise((ok) => requestAnimationFrame(ok));
  R.render = render;
  const near = [...A.trams.near.values()];
  return { calls, triangles, near: near.length, far: near.filter((n) => n.far).length, hidden: near.filter((n) => !n.model.visible).length,
    group: !!group,
    state: near.map((n) => `${n.model.userData.vehicle.line}/${n.model.userData.vehicle.run} ${n.place.s.toFixed(3)} ${n.v.toFixed(3)} ${n.doorU ?? 0}`).sort() };
}"""
READY = "() => window.perfTest && window.cityPage?.ride && !document.getElementById('menu').classList.contains('hidden')"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def importmap():
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    return re.search(r'<script type="importmap">.*?</script>', html, re.S).group(0)


def picture(url, path):
    import base64
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(base64.b64decode(url.split(",", 1)[1]))


def synthetic(browser, base, pictures):
    page, errors = browser.new_page(viewport={"width": 960, "height": 540}), []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route(base + "/__far.html", lambda route: route.fulfill(
        content_type="text/html", body=f"<!doctype html><html><head>{importmap()}</head><body></body></html>"))
    page.goto(base + "/__far.html")
    r = page.evaluate(SYNTHETIC)
    page.close()
    want = {f"no page error {errors[:2]}": not errors}
    for c in r["cases"]:
        light = f"; light added {c['light'][0]:.1f} / {c['light'][1]:.1f}" if c["light"] else ""
        print(f"  {c['name']}: {c['px']} pixels, {c['mean']:.1f} of 255 apart on average, {c['share']:.1%} over 48 (its own model moved half a pixel: {c['half']['mean']:.1f}, {c['half']['share']:.1%}); calls {c['calls'][0]} -> {c['calls'][1]}{light}")
        if pictures:
            picture(c["picture"], os.path.join(pictures, re.sub(r"[^a-z0-9]+", "-", c["name"].lower()) + ".png"))
        near = c["name"].startswith("30 px")  # (nearer than they are ever drawn: only so that the lamps can be counted)
        if not near:
            most = max(MEAN, c["half"]["mean"]), max(SHARE, c["half"]["share"])
            want[f"{c['name']}: like its own model ({c['mean']:.1f}, {c['share']:.1%}; at most {most[0]:.1f}, {most[1]:.1%})"] = c["mean"] <= most[0] and c["share"] <= most[1]
        want[f"{c['name']}: three draw calls ({c['calls'][1]})"] = c["calls"][1] == 3
        if c["light"]:
            own, inst = c["light"]
            want[f"{c['name']}: its lamps as bright as its own model's ({own:.1f}, {inst:.1f})"] = abs(own - inst) <= max(1, 0.35 * max(own, inst))
    # each lamp from where it is seen, and an indicator not from the other side
    lit = {c["name"].removeprefix("30 px a metre, "): c["light"][1] for c in r["cases"] if c["light"]}
    want[f"the brake lamps are seen from behind, each indicator from its own side ({ {k: round(v, 1) for k, v in lit.items()} })"] = (
        lit["rear, braking"] > 1 and lit["front, right"] > 3 and lit["front left, left"] > 3 and lit["front, left"] < lit["front, right"] / 2)
    want[f"the levels change with a gap between ({r['levels']})"] = r["levels"] == [False, True, True, False, False]
    want[f"a tram with lights of its own on it is its own model far off too ({r['festive']})"] = r["festive"] == [True, False, True]
    b, m, q = r["back"], r["many"], r["bodies"]
    print(f"  a car's body: {q['whole']:.0f} triangles whole, {' / '.join(str(round(t)) for t in q['levels'])} by level")
    want[f"the bodies' triangles stay under {BODIES} ({q})"] = len(q["levels"]) == len(BODIES) and all(0 < t <= most for t, most in zip(q["levels"], BODIES))
    want[f"back near, posed as it stands ({b})"] = b["visible"] and b["level"] == "full" and b["doors"] == [0, 1] and b["moved"]
    want[f"many sets: at most five calls, the ones past {r['MAX']} cars their own models ({m})"] = (
        m["asked"] == m["cars"] == r["MAX"] and m["own"] == m["sets"] - r["MAX"] // 2 and m["calls"] <= 5 and 0 < m["drawn"] <= m["cars"] and m["behind"] == 0)
    want[f"the mirror draws the cars in its own view ({m['rear']} of {m['drawn']})"] = 0 < m["rear"] < m["drawn"] / 2 and 0 < m["rearTriangles"] < m["triangles"]
    want["taken out of the world at the ride's end"] = r["gone"]
    return want


def city(browser, base, pictures):
    got = {}
    # (the nearer ones as their own models in both: src/nearTrams.js hides those too, tools/test_near_trams.py)
    for name, query in (("instances", "&gfx=nonearinst"), ("own models", "&gfx=nofartrams,nonearinst")):
        page, errors = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1), []
        page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
        page.goto(f"{base}/?line=city{query}", timeout=300000)
        page.wait_for_function(READY, timeout=300000)
        got[name] = {**page.evaluate(CITY), "errors": errors}
        if pictures:
            os.makedirs(pictures, exist_ok=True)
            page.screenshot(path=os.path.join(pictures, f"reference-{name.replace(' ', '-')}.png"))
        page.close()
    a, b = got["instances"], got["own models"]
    print(f"  the reference place, {a['near']} trams near, {a['far']} far: main {b['calls'].get('main')} -> {a['calls'].get('main')} calls, "
          f"mirror {b['calls'].get('mirror')} -> {a['calls'].get('mirror')}; the far trams' triangles {a['triangles']}")
    return {
        f"no page error {(a['errors'] + b['errors'])[:2]}": not a["errors"] and not b["errors"],
        f"most of the {a['near']} near trams are far ({a['far']}), each hidden while the instances draw it ({a['hidden']})": a["far"] >= 10 and a["hidden"] == a["far"],
        f"the far trams' triangles stay under {TRIANGLES} ({a['triangles']})": 0 < a["triangles"]["main"] < TRIANGLES and a["triangles"]["mirror"] < TRIANGLES,
        "without them none is": b["far"] == b["hidden"] == 0 and not b["group"],
        "the trams' state is the same": a["state"] == b["state"],
        f"the main draw's calls stay under {CALLS} ({a['calls'].get('main')}; own models {b['calls'].get('main')})": a["calls"]["main"] < CALLS < b["calls"]["main"],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--synthetic", action="store_true", help="part 1 only (no world data needed)")
    ap.add_argument("--pictures", default="")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    faulthandler.dump_traceback_later(900, exit=True)  # the whole test: page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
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
    print(f"far trams: {len(want) - len(fails)} of {len(want)} checks: {'FAIL' if fails else 'pass'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
