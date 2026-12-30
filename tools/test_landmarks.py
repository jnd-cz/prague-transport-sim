# SPDX-License-Identifier: AGPL-3.0-or-later
"""Landmarks past the fog (src/landmarks.js, #610): python -P -E tools/test_landmarks.py [--line 17]

Its own server on a free port; the line loaded in Chromium on the GPU (tools/gpu.py). Checks:
- the rule picked buildings, each LANDMARK_TALL m high or LANDMARK_HIGH m on high ground, and they are drawn in meshes of
  their own (userData.landmark, part 'buildings', still read by the lints as buildings);
- the camera's far plane and the landmarks' haze follow the weather's fog (dry 950 m, snow 480 m);
- the pass past the far plane draws: a frame from the start stop has more than the sky where the copy lies;
- it draws the city's landmarks and silhouette where the data has data/tiles/landmarks.bin (#715), else the line's.
Needs data/line<N>.json (python -I tools/snapshot.py data-fetch); skips without it.
"""
import argparse
import faulthandler
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


PROBE = r"""async () => {
  const lm = await import('/src/landmarks.js');
  // The left and right apartment blocks share two corners. Both roofs and foundations
  // repeat those plan positions. A lower annex shares them too, but must hide neither tower.
  const { landmarkCorners } = await import('/src/cityLandmarks.js');
  const { buildingArrays } = await import('/src/tileObjects.js');
  const block = [0,0,0, 0,10,0, 0,0,30, 0,0,30, 0,10,0, 0,10,30,
                 0,0,30, 0,10,30, 10,0,30, 10,0,30, 0,10,30, 10,10,30];
  const corner = [0,0,0, 0,10,0, 0,0,30, 0,10,30, 10,0,30, 10,10,30];
  const index = landmarkCorners({head:{q:1, ids:['b3d:left','b3d:right'], nv:[6,6], o:[-10,0,0,0,0,0]},
    v:[...corner,...corner]});
  const match = (x, z) => buildingArrays({q:1, o:[x,0,z], b:[12], c:[0]}, block, ['panel'],
    {panel:{w:3.6,h:2.8}}, false, index);
  const left = match(-10, 0), right = match(0, 0), lower = match(0, -10);
  if (left.found.join() !== '0' || right.found.join() !== '1' || lower.found.length ||
      right.lm.walls.panel?.pos.length !== 18 || right.lm.roof.pos.length !== 18 || lower.roof.pos.length !== 18)
    throw Error('shared corners must hide only the matching plain copy and keep both roofs and textured walls');
  // (walls set back under the eaves by the build give it corners the landmark has not, #984: it is the landmark still)
  const wall = [2,2,0, 8,2,0, 8,2,20, 2,2,0, 8,2,20, 2,2,20, 2,2,0, 2,8,0, 2,8,20, 2,2,0, 2,8,20, 2,2,20];
  const back = buildingArrays({q:1, o:[0,0,0], b:[24], c:[0]}, [...block, ...wall], ['panel'], {panel:{w:3.6,h:2.8}}, false, index);
  if (back.found.join() !== '1') throw Error('a landmark with its walls set back must stay one');
  // (the fields the build gives a cut building, #199: `seed` keeps its whole model's colours, `paint` a part's own, `k` 2 its glass)
  const many = (head) => { let s = ''; for (let i = 0; i < 12; i++) s += [...buildingArrays({q:1, o:[40*i,0,0], b:[12], c:[0], ...head?.(i)}, block, ['panel'],
    {panel:{w:3.6,h:2.8}}).walls.panel.col.slice(0, 3)].join(); return s; };
  const own = many(), middle = (i) => { let x = 0, y = 0; for (let k = 0; k < 36; k += 3) { x += block[k]; y += block[k + 1]; } return [Math.round((40 * i + x / 12) * 10), Math.round(y / 12 * 10)]; };
  if (many((i) => ({seed:{0:middle(i)}})) !== own) throw Error("a cut building's seed must draw its whole model's colours");
  if (many(() => ({seed:{0:[7,7]}})) === own) throw Error("a building's seed must be what its colours are drawn by");
  const parts = buildingArrays({q:1, o:[0,0,0], b:[3,3], c:[0,0], k:[1,2], paint:{0:'#ff0000'}}, [0,0,5, 9,0,5, 0,9,5, 0,0,8, 9,0,8, 0,9,8], ['panel'], {panel:{w:3.6,h:2.8}}, true);
  if (parts.roof.pos.length !== 9 || parts.glass.pos.length !== 9 || parts.roof.col[0] !== 1 || parts.roof.col[1] !== 0) throw Error('a painted part and a glass one');
  const L = window.landmarks, meshes = [];
  window.world.traverse((o) => { if (o.isMesh && o.userData.landmark) meshes.push({ part: o.userData.part, building: !!o.userData.building }); });
  // (the rule's buildings only: a structure the review made a landmark, dsm@E,N, is no building of the rule)
  const ruled = (L?.list ?? []).filter((_, i) => !L.ids || L.ids[i].startsWith('b3d:'));
  const out = { n: L?.list.length ?? 0, triangles: L?.triangles ?? 0, list: ruled.slice(0, 400), meshes: meshes.length,
    parts: [...new Set(meshes.map((m) => m.part))], buildings: meshes.every((m) => m.building), source: L?.source,
    passMeshes: L?.meshes ?? 0, occluders: L?.occluders ?? 0, rule: [lm.LANDMARK_TALL, lm.LANDMARK_HIGH, lm.LANDMARK_RISE], stretch: lm.LANDMARK_STRETCH,
    base: L?.base, tiles: !!window.tileObjects };
  out.dry = { far: Math.round(window.camera.far), fog: window.scene.fog.far, haze: lm.LANDMARK_UNIFORMS.uLandmarkFar.value };
  // the copy alone, drawn by the pass: pixels other than the sky's colour
  const r = window.renderer, cam = window.camera;
  window.landmarks.render(r, window.scene, cam);
  const gl = r.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, px = new Uint8Array(w * h * 4);
  gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
  let other = 0;
  for (let i = 0; i < px.length; i += 4) if (Math.abs(px[i] - px[0]) + Math.abs(px[i + 1] - px[1]) + Math.abs(px[i + 2] - px[2]) > 6) other++;
  out.passPixels = other;
  out.camera = [Math.round(cam.position.x), Math.round(-cam.position.z)];
  return out;
}"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--line", default="17")
    args = ap.parse_args()
    if not os.path.exists(os.path.join(ROOT, "data", f"line{args.line}.json")):
        print(f"(skipped: no data/line{args.line}.json; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(600, exit=True)  # the whole test: page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            # (preserveDrawingBuffer for the read of the pass's pixels)
            page.add_init_script("""{ const gc = HTMLCanvasElement.prototype.getContext;
              HTMLCanvasElement.prototype.getContext = function (t, o) { return gc.call(this, t, (t === 'webgl2' || t === 'webgl') ? { ...(o || {}), preserveDrawingBuffer: true } : o); }; }""")
            page.goto(f"http://127.0.0.1:{server.server_port}/?line={args.line}", timeout=300000)
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=300000)
            def shift(weather):
                page.evaluate(f"""(() => {{ const s = document.getElementById('selStop'); s.value = '16'; s.dispatchEvent(new Event('change'));
                  document.getElementById('optWeather').value = '{weather}'; }})()""")
                page.click("#btnStart")
                page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=180000)
                page.evaluate("window.game.paused = true")
                page.wait_for_timeout(1000)
            # (the weather is set when a shift starts)
            shift("snow")
            snow = page.evaluate("""async () => { const lm = await import('/src/landmarks.js');
              return { far: Math.round(window.camera.far), fog: window.scene.fog.far, haze: lm.LANDMARK_UNIFORMS.uLandmarkFar.value }; }""")
            page.evaluate("document.getElementById('btnToMenu').click()")
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=30000)
            shift("dry")
            r = page.evaluate(PROBE)
            r["snow"] = snow
            browser.close()
    finally:
        server.shutdown()
    print(json.dumps({k: v for k, v in r.items() if k != "list"}))
    tall, high, rise = r["rule"]
    fails = []
    # (the line's own buildings mark their landmarks' meshes; the tiles' buildings, the default since #1145, are drawn
    # by the tiles and the pass alone is the landmarks')
    if not r["n"] or (not r["tiles"] and not r["meshes"]):
        fails.append(f"no landmarks: {r['n']} buildings, {r['meshes']} meshes")
    # (the list's metres rounded: half a metre's slack)
    bad = [b for b in r["list"] if not (b[2] >= tall - 0.5 or (b[2] >= high - 0.5 and b[3] >= r["base"] + rise - 0.5))]
    if bad:
        fails.append(f"buildings outside the rule: {bad[:5]}")
    if not r["tiles"] and (r["parts"] != ["buildings"] or not r["buildings"]):
        fails.append(f"landmark meshes: parts {r['parts']}, read as buildings {r['buildings']}")
    for w, fog in (("dry", 950), ("snow", 480)):
        x = r[w]
        if x["fog"] != fog or not (fog < x["far"] <= fog * 1.05) or x["haze"] != fog * r["stretch"]:
            fails.append(f"{w}: far plane {x['far']}, fog {x['fog']}, haze {x['haze']}")
    if r["passPixels"] < 50:
        fails.append(f"the pass past the far plane drew {r['passPixels']} pixels besides the sky at {r['camera']}")
    # (the city's landmarks and silhouette where the data has the file, #715 stage D step 4; else the line's)
    city = os.path.exists(os.path.join(ROOT, "data", "tiles", "landmarks.bin"))
    if r["source"] != ("city" if city else "line"):
        fails.append(f"the pass draws the {r['source']}'s landmarks, the data has {'the city file' if city else 'none'}")
    if city and (r["n"] < 1000 or r["passMeshes"] < 20 or r["occluders"] < 20):
        fails.append(f"the city's landmarks: {r['n']} in {r['passMeshes']} meshes, the silhouette in {r['occluders']}")
    if fails:
        sys.exit("; ".join(fails))
    print(f"landmarks on line {args.line}: the {r['source']}'s {r['n']} by the rule ({r['triangles']:.0f} triangles in "
          f"{r['passMeshes']} meshes past the far plane), the world's in meshes of their own, far plane and haze by the "
          f"weather, the far pass draws ({r['passPixels']} pixels): pass")


if __name__ == "__main__":
    main()
