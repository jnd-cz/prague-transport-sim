# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the city's signs, signal heads and lamps cost a frame (#908; src/models.js onePiece, src/platforms.js
buildStopFurniture, src/settle.js).

Usage: python -P -E tools/test_sign_draws.py [--synthetic]

Part 1 (no world data needed): the plain parts drawn as one piece look as they did apart, pixel for pixel but for the
edges' rounding; a tile's stop signs are four draw calls and one more a sign; a signal's head at most four, its lenses lit as its
aspect says; what they share outlives one of them taken away.
Part 2 (with the city's data): at the reference place nothing that stands (the signs, the heads, the lamps, the tiles'
objects) has its world matrix made again each frame, and the hidden diagnostic boards are not in the scene.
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]

SYNTHETIC = r"""async () => {
  const THREE = await import('three'), M = await import('/src/models.js'), { buildStopFurniture } = await import('/src/platforms.js');
  const { settle } = await import('/src/settle.js');
  const W = 320, H = 320, R = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  R.setSize(W, H, false);
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(40, 1, 0.1, 200);
  scene.background = new THREE.Color(0x8fa0a8);
  scene.add(new THREE.HemisphereLight(0xdfe8f0, 0x6b665c, 2.2));
  const sun = new THREE.DirectionalLight(0xfff4e0, 2.4);
  sun.position.set(4, 6, 3);
  scene.add(sun);
  const shot = (o) => {
    scene.add(o);
    R.render(scene, camera);
    const calls = R.info.render.calls, d = new Uint8Array(W * H * 4), gl = R.getContext();
    gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, d);
    scene.remove(o);
    return { d, calls };
  };
  const apart = (a, b) => { let n = 0; for (let i = 0; i < a.d.length; i++) if (Math.abs(a.d[i] - b.d[i]) > 2) n++; return n; };
  const out = { pieces: [] };
  // plain parts of several colours, turned and moved, one hidden, one with a picture: apart, then as one
  const parts = () => {
    const g = new THREE.Group(), add = (geo, color, x, y, z, ry = 0) => { const m = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ color })); m.position.set(x, y, z); m.rotation.y = ry; g.add(m); return m; };
    add(new THREE.CylinderGeometry(0.05, 0.05, 2, 8), 0x6a6a6a, 0, 1, 0);
    add(new THREE.BoxGeometry(0.6, 0.5, 0.1), 0xc4161c, 0.1, 1.6, 0.06, 0.3);
    add(new THREE.PlaneGeometry(0.5, 0.5), 0x8a8a8a, 0, 0.8, -0.1, Math.PI);
    add(new THREE.BoxGeometry(2, 2, 2), 0x00ff00, 0, 1, 0).visible = false;
    const face = new THREE.Mesh(new THREE.PlaneGeometry(0.3, 0.3), new THREE.MeshLambertMaterial({ map: new THREE.DataTexture(new Uint8Array([255, 220, 0, 255]), 1, 1) }));
    face.material.map.needsUpdate = true; face.position.set(0, 0.6, 0.3); g.add(face);
    return g;
  };
  for (const [x, z] of [[1.5, 3], [-1.5, 3], [1, -3]]) {
    camera.position.set(x, 1.6, z); camera.lookAt(0, 1, 0);
    const a = parts(), b = parts();
    M.onePiece(b);
    const p = shot(a), q = shot(b);
    out.pieces.push({ off: apart(p, q), calls: [p.calls, q.calls] });
  }
  // a tile's stop signs: the same picture as each sign whole
  const signs = [0, 1, 2, 3, 4].map((i) => ({ id: `s${i}`, stop: `s${i}`, name: `Zastávka ${i}`, lines: ['17'], x: i * 1.2 - 2.4, y: 0, z: 0, h: Math.PI / 2 + i * 0.4 }));
  camera.position.set(0, 2, 7); camera.lookAt(0, 1.7, 0);
  const tile = new THREE.Group(), made = buildStopFurniture({ signs });
  for (const m of made) tile.add(m);
  const whole = new THREE.Group();
  for (const g of signs) {
    const o = M.makeStopSign(g.name, false, g.lines, null), like = made.find((m) => m.userData.stop === g.id);
    o.position.copy(like.position); o.rotation.y = like.rotation.y;
    whole.add(o);
  }
  // (a sign's own plate says what its record does: compared by its frame and common faces, the plates left out)
  const plates = (root) => root.traverse((o) => { if (o.isMesh && !o.isInstancedMesh && !o.userData.common) o.visible = false; });
  const all = shot(tile);
  plates(tile); plates(whole);
  const a = shot(tile), b = shot(whole);
  out.signs = { n: signs.length, calls: all.calls, off: apart(a, b), groups: made.filter((m) => m.userData.stop).length };
  // one tile's signs taken away: the next tile's are drawn the same
  for (const m of made) m.dispose?.();
  out.after = apart(shot(whole), b);
  // a signal's head: its calls, its lenses by aspect, and its pole apart where it can hang
  const lenses = (g) => { const m = g.children.find((x) => x.material?.isMeshBasicMaterial && x.material.vertexColors), C = m.geometry.attributes.color, P = m.geometry.attributes.position, n = C.count / 4;
    return [0, 1, 2, 3].filter((k) => C.getX(k * n) > 0.5).map((k) => { const x = P.getX(k * n), y = P.getY(k * n); return x < -0.1 ? 'L' : x > 0.1 ? 'R' : y < 3.8 ? 'B' : 'M'; }).sort().join(''); };
  out.heads = [true, false].map((full) => {
    const g = M.makeTramSignal({ whole: full });
    camera.position.set(1, 3.8, 3); camera.lookAt(0, 3.6, 0);
    const lit = {};
    for (const s of ['stop', 'go']) { g.userData.set(s, { goDir: 'straight' }); lit[s] = [lenses(g), g.userData.lit.length]; }
    return { calls: shot(g).calls, pole: !!g.userData.pole, lit };
  });
  // settled under a still root: its world matrix is left alone
  const still = settle(new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial()));
  scene.matrixAutoUpdate = false; scene.add(still); scene.updateMatrixWorld();
  still.matrixWorld.elements[12] = 7; scene.updateMatrixWorld();
  out.still = still.matrixWorld.elements[12];
  return out;
}"""

CITY = r"""async () => {
  const page = window.perfTest.page, ctx = await page.day(), { cityReference } = await import('/src/perfTest.js');
  const covered = new Set(ctx.routes.routes.filter((r) => r.status === 'covered').map((r) => r.shape));
  const ref = cityReference(ctx.day, covered, '17', 'Palackého náměstí', 8 * 3600);
  window.runSeed = 1;
  await window.cityPage.begin(`?trip=${encodeURIComponent(ref.id)}&stop=${ref.si}&traffic=off&obstacles=off`);
  window.menu.back?.();
  if (window.gfx) window.gfx.fixed = true;
  const A = window.ride, frame = () => new Promise((ok) => requestAnimationFrame(ok));
  A.paused = true;
  A.step(1 / 60, 600);
  for (let i = 0; i < 400 && !(window.tileObjects?.settled && i > 60); i++) await new Promise((ok) => setTimeout(ok, 50));
  for (let i = 0; i < 6; i++) await frame();
  // every standing node's world matrix marked; a frame that makes one again wipes the mark
  const T = window.tileObjects, roots = [T.group, ...[...A.heads.values()], ...(A.trackSigns ? [A.trackSigns.group] : []), ...(A.switchLamps ? [A.switchLamps.group] : [])];
  const seen = [], kinds = {};
  for (const r of roots) r.traverse((o) => { if (!o.isLOD && !seen.includes(o)) seen.push(o); });
  const M = Math.PI * 1e-9;
  for (const o of seen) o.matrixWorld.elements[3] = M; // (never used by an affine matrix's readers, and 0 when made)
  for (let i = 0; i < 3; i++) await frame();
  for (const o of seen) {
    if (o.matrixWorld.elements[3] === M) { o.matrixWorld.elements[3] = 0; continue; }
    let r = o; while (r.parent && r.parent !== T.group && r.parent !== window.world) r = r.parent;
    const k = r.userData.part || r.name || o.type; kinds[k] = (kinds[k] || 0) + 1;
  }
  let boards = 0;
  window.world.traverse((o) => { if (o.userData.diagnostic) boards++; });
  return { nodes: seen.length, again: Object.values(kinds).reduce((a, b) => a + b, 0), kinds, heads: A.heads.size, signs: T.signs.size, boards };
}"""
READY = "() => window.perfTest && window.cityPage?.ride && !document.getElementById('menu').classList.contains('hidden')"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def synthetic(browser, base):
    page, errors = browser.new_page(), []
    page.on("pageerror", lambda e: errors.append(str(e)))
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    head = re.search(r'<script type="importmap">.*?</script>', html, re.S).group(0)
    page.route(base + "/__signs.html", lambda route: route.fulfill(content_type="text/html", body=f"<!doctype html>{head}"))
    page.goto(base + "/__signs.html")
    r = page.evaluate(SYNTHETIC)
    page.close()
    s = r["signs"]
    want = {f"no page error {errors[:2]}": not errors,
            f"one piece looks as its parts did ({r['pieces']})": all(p["off"] <= 40 for p in r["pieces"]) and all(p["calls"] == [4, 2] for p in r["pieces"]),
            f"a tile's {s['n']} stop signs: 4 calls and one a sign ({s['calls']})": s["calls"] <= 4 + s["n"] and s["groups"] == s["n"],
            f"drawn at once they look as each did ({s['off']} values apart)": s["off"] <= 40,
            f"a tile dropped leaves the others' signs ({r['after']})": r["after"] <= 40,
            f"a settled thing's world matrix is left alone ({r['still']})": r["still"] == 7}
    for g, name in zip(r["heads"], ("a head on its pole", "a head that can hang")):
        want[f"{name}: {g['calls']} calls"] = g["calls"] <= (4 if name.endswith("pole") else 5)
        want[f"{name}: its lenses as its aspect ({g['lit']})"] = g["lit"]["stop"] == ["LR", 2] and g["lit"]["go"] == ["BM", 2]
    want["the pole apart only where it can hang"] = [g["pole"] for g in r["heads"]] == [False, True]
    return want


def city(browser, base):
    page, errors = browser.new_page(viewport={"width": 1280, "height": 720}), []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/?line=city", timeout=300000)
    page.wait_for_function(READY, timeout=300000)
    r = page.evaluate(CITY)
    page.close()
    print(f"  the reference place: {r['nodes']} standing nodes, {r['again']} made again each frame {r['kinds']}; {r['heads']} heads, {r['signs']} stop signs")
    return {f"no page error in the city {errors[:2]}": not errors,
            f"the place has its signs and heads ({r['signs']}, {r['heads']})": r["signs"] >= 5 and r["heads"] >= 3,
            f"nothing that stands is multiplied again ({r['again']} of {r['nodes']}: {r['kinds']})": r["again"] == 0,
            f"the hidden diagnostic boards are not in the scene ({r['boards']})": r["boards"] == 0}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--synthetic", action="store_true", help="part 1 only (no world data needed)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    faulthandler.dump_traceback_later(600, exit=True)  # the whole test: page.evaluate has no time limit
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            want = synthetic(browser, base)
            if missing and not args.synthetic:
                print(f"(part 2 skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
            elif not args.synthetic:
                want.update(city(browser, base))
            browser.close()
    finally:
        server.shutdown()
    faulthandler.cancel_dump_traceback_later()
    fails = [k for k, ok in want.items() if not ok]
    for k in fails:
        print("FAIL", k)
    print(f"sign draws: {len(want) - len(fails)} of {len(want)} checks: {'FAIL' if fails else 'pass'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
