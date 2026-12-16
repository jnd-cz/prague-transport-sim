# SPDX-License-Identifier: AGPL-3.0-or-later
"""A line's world with its buildings and trees from the city's tiles (#1145; src/main.js `?ground=tiles&objects=tiles`,
src/tileObjects.js): python -P -E tools/test_line_tile_objects.py [LINE]
(tools/serve.py's handler on a free port; needs data/ with the line and the city's tiles' buildings and trees).
The line (23, the shortest to load) is opened with the switch: the page builds no tree and of the buildings only the
bridge models, the tiles' objects are held for the tiles the ground draws and for every tile to the fog's end round
the camera, each tree of the held tiles' files is drawn once, and the trees take the weather (another colour in
autumn, thinner in winter, their own again when dry). Then a shift starts and the dev overlay (F8) shows a placeholder
for every record of the held tiles of each kind no model draws (src/debugOverlay.js, #1145: the line's feature layer is
not read)."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
import tile_file  # noqa: E402


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


# the held tiles' records of each kind the overlay stands a placeholder for, and the placeholders it shows
FEATS = """async () => {
  const { PLACEHOLDER } = await import('/src/features.js'), want = {};
  for (const f of window.tileObjects.feats.values()) for (const k of f.kinds()) if (PLACEHOLDER[k]) want[k] = (want[k] || 0) + f.of(k).length;
  return want;
}"""
SHOWN = """() => { const shown = {}; window.scene.traverse((o) => { if (o.isInstancedMesh && o.name.startsWith('placeholder:')) shown[o.name.slice(12)] = o.count; }); return shown; }"""

STATE = """async () => {
  const O = window.tileObjects;
  const wait = async (f) => { for (let i = 0; i < 600 && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
  await wait(() => O && O.held.size && O.settled);
  const crowns = () => { const out = [];
    for (const ms of O.held.values()) for (const m of ms) if (m.userData.trees) for (let i = 0; i < m.count; i++) {
      const a = m.instanceMatrix.array, c = m.instanceColor.array;
      out.push([a[i * 16 + 12], -a[i * 16 + 14], a[i * 16 + 5], c[i * 3], c[i * 3 + 1], c[i * 3 + 2]]); }
    return out; };
  let lineBuildings = 0, bridgeOnly = true, lineTrees = 0;
  window.world.traverse((o) => {
    if (o.userData.building && !o.userData.own) lineBuildings++;
    if (o.userData.trees && !O.group.children.includes(o)) lineTrees++;
  });
  const dry = crowns();
  window.world.userData.setWeather('leaves');
  const leaves = crowns();
  // (the fallen leaves: a tile a tick, for the tiles the ground draws in detail that have trees)
  const leafy = () => [...window.groundTiles.drawn.keys()].filter((k) => O.held.get(k)?.some((m) => m.userData.trees));
  await wait(() => leafy().every((k) => O.littered.has(k)));
  const lit = [];
  for (const ms of O.held.values()) for (const m of ms) if (m.userData.litter) lit.push([m.count, m.visible]);
  window.world.userData.setWeather('snow');
  const snow = crowns();
  window.world.userData.setWeather('dry');
  const again = crowns();
  const litHidden = [], decks = [0, 0];
  for (const ms of O.held.values()) for (const m of ms) if (m.userData.part === 'decks') { decks[0]++; if (m.userData.surface === 'dtm') decks[1]++; }
  for (const ms of O.held.values()) for (const m of ms) if (m.userData.litter) litHidden.push(m.visible);
  return { settled: O.settled, held: [...O.held.keys()], drawn: [...window.groundTiles.drawn.keys()], want: [...(O.want || [])],
    wireFromFile: !!window.lineStart?.wireFromFile, geo: !!window.lineStart?.geo, builtWays: !!window.lineStart?.builtWays,
    lineFeatures: !!window.lineStart?.features, spans: window.lineStart?.spans ?? 0,
    tileFeatures: O.fetched.features, tilePoles: O.fetched.poles, tileSpans: O.fetched.spans,
    railsDrawn: [...O.held.values()].flat().filter((m) => m.userData.part === 'rail').length,
    layers: O.layers && [...O.layers], fetched: O.fetched, times: window.worldTimes, lineBuildings, lineTrees, treeLog: !!window.world.userData.treeLog,
    dry, leaves, snow, again, lit, litHidden, decks, leafy: leafy().length, patches: O.fetched.litter || 0, fog: window.scene ? window.scene.fog.far : null };
}"""


def tile_trees(root, index, keys):
    """The tree records of the tiles `keys` ("e,n"), as the page draws them: kinds 0, 1, 4, 5 on the tile's ground."""
    out = []
    for t in index["tiles"]:
        if f"{t['e']},{t['n']}" not in keys or not t.get("trees"):
            continue
        out += [r for r in tile_file.read(t["name"], "trees", root)[0]["trees"] if r[3] is not None and r[2] in (0, 1, 4, 5)]
    return out


def main():
    faulthandler.dump_traceback_later(420, exit=True)
    line = sys.argv[1] if len(sys.argv) > 1 else "23"
    path = os.path.join(serve.ROOT, "data", "tiles.json")
    index = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    layers = index.get("layers") or {}
    if not ("buildings" in layers and "trees" in layers) or not os.path.exists(os.path.join(serve.ROOT, "data", f"line{line}.json")):
        print("no tiles' buildings and trees in data/tiles.json, or no line: python -P -E tools/rebuild.py (skipped)")
        return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails, errors, fetched = [], [], []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context(viewport={"width": 900, "height": 600}).new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda q: fetched.append(q.url))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line={line}&seed=1&ground=tiles&objects=tiles", timeout=120000)
            page.wait_for_function("() => window.world && window.worldTimes && window.tileObjects", timeout=240000)
            r = page.evaluate(STATE)
            page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden')", timeout=240000)
            page.evaluate("async () => { window.headless = true; const { startShift } = await import('/tools/bench/shift.js'); await startShift(); }")
            page.wait_for_function("() => window.tileObjects.settled", timeout=120000)
            page.wait_for_timeout(2000)   # (the shift's start drops the overlay, src/main.js debugOverlay.reset: a key before it is lost)
            want_ph = page.evaluate(FEATS)
            page.keyboard.press("F8")
            page.wait_for_timeout(1500)
            shown_ph = page.evaluate(SHOWN)
            browser.close()
    finally:
        server.shutdown()

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what)
        if not ok:
            fails.append(what)
    if want_ph or not r["layers"] or "features" in r["layers"]:
        check(bool(want_ph) and shown_ph == want_ph, f"the overlay's placeholders, the held tiles' records: {shown_ph} of {want_ph}")
    held, drawn, want = set(r["held"]), set(r["drawn"]), set(r["want"])
    has = {f"{t['e']},{t['n']}" for t in index["tiles"] if t.get("buildings") or t.get("trees")}
    # (the zebras' paint and the survey's decks too where the build's index names their layers, batch N on; the placed
    # objects and the overhead line over the tracks' layer where the city's placement has the supports, #1145; no
    # tunnels, no rails: those stay the line's)
    with open(os.path.join(serve.ROOT, "data", "city.placement.json"), encoding="utf-8") as fh:
        placed = "supports" in json.load(fh)
    more = [x for x in ("zebras", "decks", "platforms") if x in index["layers"]] + (["features", "tracks"] if placed and "features" in index["layers"] else [])
    check(r["settled"] and r["layers"] == ["buildings", "trees", *more], f"the tiles' buildings, trees and {more or 'no more'}, settled ({r['layers']})")
    t = r["times"]
    for layer, part in (("zebras", "zebras"), ("decks", "DTM streets")):
        if layer in more:
            # (the decks' part held the wire's scan under the bridge models too, 107 ms on line 23, until the wire was
            # the city's file's: with the decks built here the part took 614 ms, batch N's data, 2026-12-08)
            wired = r["wireFromFile"]
            check(t[part] < (250 if layer == "decks" and not wired else 80 if layer == "decks" else 20),
                  f"the page builds no {layer} of its own: '{part}' {t[part]:.0f} ms")
    with open(os.path.join(serve.ROOT, "data", "city.wire.json"), encoding="utf-8") as fh:
        wire_file = json.load(fh)
    if "low" in wire_file:   # (a build with the wire's low points, #1145: the line's Geoportál files are not read)
        check(r["wireFromFile"] and not r["geo"], f"the wire is the build's file's and the line's geo.json is not read: {r['wireFromFile']}, {r['geo']}")
        check(not [u for u in fetched if u.endswith((".geo.json", ".bld.bin"))], f"nor fetched: {[u for u in fetched if u.endswith(('.geo.json', '.bld.bin'))]}")
    if "features" in more:
        check(not r["lineFeatures"] and not [u for u in fetched if u.endswith(".features.json")],
              "the line's feature layer is not read: the tiles draw the placed objects and the overhead line")
        check(r["tileFeatures"] > 0 and r["tilePoles"] > 0 and r["tileSpans"] > 0,
              f"the tiles' placed objects ({r['tileFeatures']}), poles ({r['tilePoles']}) and spans ({r['tileSpans']})")
        check(r["railsDrawn"] == 0, f"no rails of the tiles' ({r['railsDrawn']} meshes): the line's own")
        check(r["spans"] > 0, f"the spans the game hangs its signs from, from the city's supports: {r['spans']}")
    if os.path.exists(os.path.join(serve.ROOT, "data", "city.bridgeways.json")):
        # (the ways on bridges on the decks the build found on the tiles' models, tools/bridge_ways.py, #1145)
        check(r["builtWays"], "the ways on bridges take the build's decks (data/city.bridgeways.json)")
    if index["layers"].get("buildings", {}).get("bridges") == 1:
        check(t["buildings"] < 50 and r["lineBuildings"] == 0, f"nor a bridge model: 'buildings' {t['buildings']:.0f} ms, {r['lineBuildings']} meshes")
    if "decks" in more:   # (what carries the rails on a bridge, to the checks: tools/lint.js railSupport)
        check(r["decks"][0] > 0 and r["decks"][0] == r["decks"][1], f"the tiles' decks are surveyed surfaces to the checks: {r['decks'][1]} of {r['decks'][0]} meshes marked")
    check(r["times"]["trees"] == 0 and not r["treeLog"] and r["lineTrees"] == 0, f"the page builds no tree ({r['times']['trees']} ms, {r['lineTrees']} of its own meshes)")
    check((drawn & has) <= held, f"every tile the ground draws has its objects: missing {sorted((drawn & has) - held)[:4]}")
    check(want <= held and len(held) > len(drawn & has), f"and every tile to the fog's end round the camera: {len(held)} held, {len(drawn & has)} of them drawn in detail")
    print("     the world's parts, ms: " + ", ".join(f"{k} {v:.0f}" for k, v in r["times"].items() if isinstance(v, (int, float))), flush=True)
    f = r["fetched"]
    # (the tracks' layer by the overhead line's spans over it: its rails are the line's own; the platforms' by the stops'
    # signs, every tile near a track has one, the strips are few, #1058)
    got = {x: f[{"tracks": "spans", "platforms": "signs"}.get(x, x)] for x in ("zebras", "decks", "platforms", "features", "tracks")}
    check(f["buildings"] > 0 and f["trees"] > 0 and not f["tunnels"]
          and all(got[x] > 0 for x in more) and not any(v for x, v in got.items() if x not in more),
          f"buildings, trees and {more or 'no more'} fetched, no other layer: {f['buildings']} buildings, {f['trees']} plants, "
          f"{f['zebras']} zebra bars, {f['decks']} deck triangles, {f['features']} placed objects, {f['spans']} spans in {f['tiles']} tiles")
    recs = tile_trees(serve.ROOT, index, held)
    # (a crown's place is a 32-bit float's: each within 5 cm of a record no other crown took)
    cells = {}
    for t in recs:
        cells.setdefault((round(t[0]), round(t[1])), []).append(t)
    lone = 0
    for c in r["dry"]:
        near = [t for i in (-1, 0, 1) for j in (-1, 0, 1) for t in cells.get((round(c[0]) + i, round(c[1]) + j), ())
                if abs(t[0] - c[0]) < 0.05 and abs(t[1] - c[1]) < 0.05]
        if near:
            cells[(round(near[0][0]), round(near[0][1]))].remove(near[0])
        else:
            lone += 1
    check(len(r["dry"]) == len(recs) and not lone, f"each tree of the held tiles' files drawn once: {len(r['dry'])} crowns, {len(recs)} records, {lone} crowns with none")
    n = len(r["dry"])
    turned = sum(1 for a, b in zip(r["dry"], r["leaves"]) if max(abs(a[i] - b[i]) for i in (3, 4, 5)) > 0.02)
    check(n and turned > 0.5 * n, f"the crowns turn in autumn: {turned} of {n} another colour")
    thin = sum(1 for a, b in zip(r["dry"], r["snow"]) if abs(b[2] / a[2] - 0.8) < 0.01)
    check(n and thin == n, f"and stand thinner in winter: {thin} of {n} at 0.8 of their height")
    back = sum(1 for a, b in zip(r["dry"], r["again"]) if max(abs(a[i] - b[i]) for i in (2, 3, 4, 5)) < 1e-6)
    check(back == n, f"and are their own again when dry: {back} of {n}")
    check(r["lit"] and len(r["lit"]) <= r["leafy"] and all(v for _, v in r["lit"]) and r["patches"] == sum(n for n, _ in r["lit"]) and not any(r["litHidden"]),
          f"fallen leaves under the trees of the tiles drawn in detail, in autumn only: {r['patches']} patches in {len(r['lit'])} of {r['leafy']} tiles with trees")
    check(not errors, f"no page errors: {errors[:3]}")
    print(f"{len(fails)} failed" if fails else "all passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
