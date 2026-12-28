# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street's signal heads as drawn (src/streetLights.js, #908).

Usage: python -P -E tools/test_street_lights.py [--synthetic] [--pictures DIR]

Part 1 (no world data needed): the cars' and the walkers' heads in every aspect, turned three ways, against a mesh a
part in the same places and colours: the same picture; those out of reach and those whose ground is not known are not
drawn, and come as the camera and the ground do.
Part 2 (with the city's data): at the reference place each standing head within reach is drawn once, at its place, with
the lamps of its aspect, and none past it; the draw calls and the instances stay few; the mirror draws none.
"""
import argparse
import base64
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "city.lanes.json", "city.heads.json", "tram.gtfs.zip"]
# heads drawn at once at most: 38 cars' and 104 walkers' stand within 420 m of any car's head of the city (24 Dec 2026)
HEADS = 200

SYNTHETIC = r"""async () => {
  const THREE = await import('three'), { StreetLights, REACH } = await import('/src/streetLights.js');
  const W = 960, H = 540, canvas = document.createElement('canvas');
  const R = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true });
  R.setSize(W, H, false);
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(40, W / H, 0.1, 1000), sun = new THREE.DirectionalLight(0xffffff, 2);
  scene.background = new THREE.Color(0x9fb4c4); sun.position.set(3, 6, 5); scene.add(sun, new THREE.HemisphereLight(0xffffff, 0x665544, 1.5));
  camera.position.set(0, 2.2, 12); camera.lookAt(0, 2, 0);
  const pixels = () => { R.render(scene, camera); const g = R.getContext(), a = new Uint8Array(4 * W * H); g.readPixels(0, 0, W, H, g.RGBA, g.UNSIGNED_BYTE, a); return a; };
  const lambert = (c) => new THREE.MeshLambertMaterial({ color: c }), flat = (c) => new THREE.MeshBasicMaterial({ color: c });
  const cyl = (...a) => new THREE.CylinderGeometry(...a), box = (...a) => new THREE.BoxGeometry(...a);
  const SPEC = {
    car: { solid: [[cyl(0.06, 0.07, 3.3, 6), 1.65, 0, 0x6f7377], [box(0.34, 0.95, 0.24), 2.85, -0.02, 0x161616], [box(0.56, 1.18, 0.02), 2.85, -0.15, 0x101010]],
      lamp: new THREE.CircleGeometry(0.11, 12), at: [3.15, 2.85, 2.55], out: 0.105, colours: { red: [0xff2a1a, 0x2a1f04, 0x05220e], redamber: [0xff2a1a, 0xffb000, 0x05220e],
        amber: [0x2a0806, 0xffb000, 0x05220e], green: [0x2a0806, 0x2a1f04, 0x2bff6a], dark: [0x2a0806, 0x2a1f04, 0x05220e] } },
    walk: { solid: [[cyl(0.05, 0.06, 2.6, 6), 1.3, 0, 0x6f7377], [box(0.28, 0.62, 0.2), 2.3, 0.02, 0x161616]],
      lamp: new THREE.PlaneGeometry(0.2, 0.2), at: [2.45, 2.16], out: 0.125, colours: { red: [0xff2a1a, 0x05220e], green: [0x2a0806, 0x2bff6a], dark: [0x2a0806, 0x05220e] } },
  };
  const out = { kinds: {} };
  for (const [kind, S] of Object.entries(SPEC)) {
    const aspects = Object.keys(S.colours), heads = [];
    aspects.forEach((a, i) => { for (let k = 0; k < 3; k++) heads.push({ x: (i - (aspects.length - 1) / 2) * 1.9 + (k - 1) * 0.6, z: -k * 0.4, h: 0.1 * k, face: [0, 0.7, 2.6][k], a }); });
    const L = new StreetLights(heads, kind);
    scene.add(L.group);
    L.near(0, 12);
    heads.forEach((h, i) => L.set(i, h.a));
    const mine = pixels(), calls = R.info.render.calls, picture = canvas.toDataURL('image/png');
    scene.remove(L.group);
    const ref = new THREE.Group();
    for (const h of heads) {
      const g = new THREE.Group(); g.position.set(h.x, h.h, h.z); g.rotation.y = h.face;
      const put = (geo, y, z, m) => { const q = new THREE.Mesh(geo, m); q.position.set(0, y, z); g.add(q); };
      for (const [geo, y, z, c] of S.solid) put(geo, y, z, lambert(c));
      S.at.forEach((y, j) => put(S.lamp, y, S.out, flat(S.colours[h.a][j])));
      ref.add(g);
    }
    scene.add(ref);
    const own = pixels();
    scene.remove(ref);
    const none = pixels();
    let px = 0, apart = 0;
    for (let i = 0; i < own.length; i += 4) {
      const d = (a, b) => Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
      if (d(own, none) || d(mine, none)) { px++; if (d(own, mine) > 3) apart++; }
    }
    // the reach, and the ground that comes later
    const far = [{ x: 0, z: 0, h: null, face: 0 }, { x: 0, z: REACH + 60, h: 0, face: 0 }, { x: 5, z: 0, h: 0, face: 0 }], F = new StreetLights(far, kind), said = [];
    const now = () => said.push(F.shown.join());
    F.near(0, 0); now();
    F.set(0, 'green'); F.place(0, 3); F.near(0, 0); now();
    const c = F.lamps.instanceColor.array, y = F.solid.instanceMatrix.array[13], lit = [c[3 * (S.at.length - 1) + 1] > 0.9, c[0] < 0.1];
    F.near(0, 10); now(); F.near(0, 90); now(); F.near(0, 3 * REACH); now();
    out.kinds[kind] = { px, apart, calls, said, y, lit, gone: F.group.visible, picture, heads: heads.length };
  }
  return out;
}"""

# the city's page at the reference place with its traffic, held at one moment
CITY = r"""async () => {
  const page = window.perfTest.page, ctx = await page.day(), { cityReference } = await import('/src/perfTest.js');
  const { REACH } = await import('/src/streetLights.js');
  const covered = new Set(ctx.routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape));
  const ref = cityReference(ctx.day, covered, '17', 'Palackého náměstí', 8 * 3600);
  document.getElementById('optModel').value = 't3h';
  window.runSeed = 1;
  await window.cityPage.begin(`?trip=${encodeURIComponent(ref.id)}&stop=${ref.si}&traffic=medium&obstacles=off`);
  window.menu.back?.();
  const A = window.ride, frame = () => new Promise((ok) => requestAnimationFrame(ok));
  A.paused = true;
  const R = window.renderer, scene = A.mirror.source, V = A.traffic.view, T = A.traffic.traffic, groups = new Set([V.lights.group, V.pedLights.group]);
  const direct = R.renderBufferDirect, render = R.render, drawn = { main: 0, mirror: 0 };
  let where = null, eye = null;
  R.render = function (sc, cam) { where = sc !== scene ? null : cam === A.mirror.camera ? 'mirror' : 'main'; if (where) drawn[where] = 0; if (where === 'main') eye = cam.position; render.call(this, sc, cam); where = null; };
  R.renderBufferDirect = function (cam, sc, geo, mat, obj, grp) { if (where && groups.has(obj.parent)) drawn[where]++; return direct.call(this, cam, sc, geo, mat, obj, grp); };
  const look = () => {
    const c = eye, out = { draws: { ...drawn }, standing: 0, shown: 0, missing: 0, past: 0, wrong: 0, aspects: {}, all: 0, mirrored: A.mirror.stats.updates };
    for (const [L, heads, aspect] of [[V.lights, T.heads, (i) => T.lightAspect(T.headLights[i][1])], [V.pedLights, T.pedHeads, (i) => (T.pedLights[i][2].aspect(T.pedLights[i][1]) === 'green' ? 'green' : 'red')]]) {
      out.all += heads.length; out.shown += L.shown.length;
      const M = L.solid.instanceMatrix.array, B = L.lamps.instanceMatrix.array, C = L.lamps.instanceColor.array, n = L.kind.at.length;
      if (new Set(L.shown).size !== L.shown.length || L.solid.count !== L.shown.length || L.lamps.count !== n * L.shown.length) out.wrong++;
      heads.forEach((h, i) => {
        const d = Math.hypot(h.x - c.x, h.z - c.z), k = L.shown.indexOf(i);
        if (h.h !== null && d <= REACH) { out.standing++; if (k < 0) out.missing++; }
        if (k < 0) return;
        if (h.h === null || d > REACH + 45) out.past++;
        const a = aspect(i), on = L.kind.on[a];
        out.aspects[a] = (out.aspects[a] || 0) + 1;
        let ok = Math.hypot(M[16 * k + 12] - h.x, M[16 * k + 13] - h.h, M[16 * k + 14] - h.z) < 1e-3;
        for (let j = 0; j < n; j++) {
          const o = 16 * (k * n + j), colour = (on[j] ? L.lit : L.off)[j], q = 3 * (k * n + j);
          // (a lamp stands `out` before its pole, the way the head faces)
          ok &&= Math.abs((B[o + 12] - h.x) * Math.sin(h.face) + (B[o + 14] - h.z) * Math.cos(h.face) - L.kind.out) < 1e-3;
          ok &&= Math.abs(C[q] - colour.r) + Math.abs(C[q + 1] - colour.g) + Math.abs(C[q + 2] - colour.b) < 1e-4;
        }
        if (!ok) out.wrong++;
      });
    }
    return out;
  };
  const out = { at: [], ahead: 0 };
  // (as the tiles come, and as the lights change: three moments, 20 s of the ride apart)
  for (let m = 0; m < 3; m++) {
    A.step(1 / 60, m ? 1200 : 600);
    for (let i = 0; i < 400 && !(window.tileObjects?.settled && i > 60); i++) await new Promise((ok) => setTimeout(ok, 50));
    for (let i = 0; i < 12; i++) await frame();
    out.at.push(look());
  }
  R.render = render; R.renderBufferDirect = direct;
  return out;
}"""
READY = "() => window.perfTest && window.cityPage?.ride && !document.getElementById('menu').classList.contains('hidden')"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def synthetic(browser, base, pictures):
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    importmap = re.search(r'<script type="importmap">.*?</script>', html, re.S).group(0)
    page, errors = browser.new_page(viewport={"width": 960, "height": 540}), []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "THREE" in m.text else None)
    page.route(base + "/__lights.html", lambda route: route.fulfill(
        content_type="text/html", body=f"<!doctype html><html><head>{importmap}</head><body></body></html>"))
    page.goto(base + "/__lights.html")
    r = page.evaluate(SYNTHETIC)
    page.close()
    want = {f"no error {errors[:2]}": not errors}
    for kind, k in r["kinds"].items():
        if pictures:
            os.makedirs(pictures, exist_ok=True)
            with open(os.path.join(pictures, f"{kind}.png"), "wb") as f:
                f.write(base64.b64decode(k["picture"].split(",", 1)[1]))
        print(f"  {kind}: {k['heads']} heads, {k['px']} pixels, {k['apart']} of them unlike a mesh a part, {k['calls']} draw calls")
        want[f"{kind}: the picture of a mesh a part ({k['apart']} of {k['px']} pixels apart)"] = k["px"] > 5000 and k["apart"] <= 0.002 * k["px"]
        want[f"{kind}: two draw calls ({k['calls']})"] = k["calls"] == 2
        want[f"{kind}: drawn within reach and on known ground alone ({k['said']})"] = k["said"] == ["2", "0,2", "0,2", "0,1,2", ""] and not k["gone"]
        want[f"{kind}: a head stands on its ground when that comes, with the lamp it shows by then ({k['y']}, {k['lit']})"] = k["y"] == 3 and all(k["lit"])
    return want


def city(browser, base, pictures):
    page, errors = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1), []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{base}/?line=city", timeout=300000)
    page.wait_for_function(READY, timeout=300000)
    r = page.evaluate(CITY)
    if pictures:
        page.screenshot(path=os.path.join(pictures, "reference.png"))
    page.close()
    want = {f"no page error {errors[:2]}": not errors}
    for i, a in enumerate(r["at"]):
        print(f"  moment {i + 1}: {a['shown']} heads drawn of the city's {a['all']}, {a['standing']} standing within reach, {a['aspects']}, calls {a['draws']}")
        want[f"moment {i + 1}: every head within reach is drawn, none past it ({a['missing']}, {a['past']})"] = a["standing"] > 5 and not a["missing"] and not a["past"]
        want[f"moment {i + 1}: each at its place with its aspect's lamps ({a['wrong']} not)"] = a["wrong"] == 0
        want[f"moment {i + 1}: few of the city's {a['all']} ({a['shown']})"] = 0 < a["shown"] <= HEADS < a["all"]
        want[f"moment {i + 1}: at most four draw calls, none in the mirror ({a['draws']}, {a['mirrored']} mirror pictures)"] = (
            0 < a["draws"]["main"] <= 4 and a["draws"]["mirror"] == 0 and a["mirrored"] > 0)
    want["the lights changed meanwhile"] = len({str(sorted(a["aspects"].items())) for a in r["at"]}) > 1
    return want


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--synthetic", action="store_true", help="part 1 only (no world data needed)")
    ap.add_argument("--pictures", default="")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    faulthandler.dump_traceback_later(600, exit=True)  # the whole test: page.evaluate has no time limit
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
    print(f"street lights: {len(want) - len(fails)} of {len(want)} checks: {'FAIL' if fails else 'pass'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
