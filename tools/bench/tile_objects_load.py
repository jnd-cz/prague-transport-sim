# SPDX-License-Identifier: AGPL-3.0-or-later
"""A tile's objects on the city's page (#1149): the requests a tile brings and the time from the tile asked for to its
objects in the scene, in headless Chromium on the GPU.

    python -I tools/heavy.py --expect 6m "#1149 objects' load" -- python -P -E tools/bench/tile_objects_load.py [--at X,Y] [--runs 5] [--latency 0,50] [--over DIR] [--json OUT]

Opens the free ride (?line=city&at=X,Y&trams=0) on its own server on a free port, a fresh page a run, and waits until
the tiles' objects are settled (src/tileObjects.js `settled`). A script in the page times each tile's load in the
loader (`_load`: from the window reaching the tile, asked for, to its meshes in the scene); the files come from the
page's Resource Timing entries (each request of data/tiles/, its start, its end and its bytes as sent: the server
compresses nothing). Per run: every tile with objects of the opening view (loaded beside the page's own start), then
the tile at --at (default: the junction by the Černokostelecká depot, tools/test_free_ride.py) loaded --again times
more on the page at rest and dropped each time; the medians over the runs. --latency MS[,MS]: the server waits that long before it answers a request of data/ (a host's round trip; the
browser holds six connections to a host). --over DIR: the files under DIR stand in for the checkout's of the same
path (DIR/src/tileObjects.js, DIR/data/tiles.json, DIR/data/tiles/...): another loader and layout on the same page.
"""
import argparse
import json
import os
import statistics
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))

AT = (4673.84, -1830.48)   # (the junction by the Černokostelecká depot: tools/test_free_ride.py)

# (the loader as the page makes it: each tile's load timed from its call to its meshes in the scene's group)
NOTE = """(() => {
  performance.setResourceTimingBufferSize(20000);
  const T = window.__tileLoad = { asked: {}, held: {} };
  let O;
  Object.defineProperty(window, 'tileObjects', { configurable: true, get: () => O, set: (v) => {
    O = v;
    if (!v) return;
    const load = v._load.bind(v);
    v._load = (key) => { T.asked[key] ??= performance.now(); return load(key).then((ms) => { T.held[key] ??= performance.now(); return ms; }); };
  } });
})()"""

READ = """() => {
  const O = window.tileObjects, T = window.__tileLoad;
  const files = performance.getEntriesByType('resource').filter((e) => /\\/data\\/tiles\\/[^/]+\\.bin/.test(e.name))
    .map((e) => [new URL(e.name).pathname.split('/').pop(), e.startTime, e.responseEnd, e.encodedBodySize || e.decodedBodySize || 0]);
  return { files, asked: T.asked, held: T.held, names: Object.fromEntries([...O.at].map(([k, t]) => [k, t.name])) };
}"""

# (one tile again on the page at rest: fetched, built and in the scene, then dropped; `n` times)
AGAIN = """async ([name, n]) => {
  const O = window.tileObjects, key = [...O.at].find(([, t]) => t.name === name)[0], out = [];
  for (let i = 0; i < n; i++) {
    await new Promise((ok) => setTimeout(ok, 150));
    performance.clearResourceTimings();
    const t0 = performance.now(), ms = await O._load(key), t1 = performance.now();
    await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
    const files = performance.getEntriesByType('resource').filter((e) => e.name.includes(`/data/tiles/${name}.`));
    out.push({ ms: t1 - t0, requests: files.length, fetch: Math.max(...files.map((e) => e.responseEnd)) - Math.min(...files.map((e) => e.startTime)), meshes: ms.length });
    O._drop(ms);
  }
  return out;
}"""


def per_tile(r):
    """{tile name: {requests, bytes, asked, held, ms}} of a run's reading: the tile's files but its ground."""
    out = {}
    for key, name in r["names"].items():
        if key not in r["held"]:
            continue
        mine = [f for f in r["files"] if f[0].startswith(name + ".") and not f[0].endswith(".ground.bin")]
        out[name] = {"requests": len(mine), "bytes": sum(f[3] for f in mine), "asked": r["asked"][key], "held": r["held"][key],
                     "ms": r["held"][key] - r["asked"][key]}
    return out


def summary(runs, tile):
    """The medians over the runs. The opening view: its tiles with objects, their requests and bytes, a tile's ms from
    asked to in the scene (the median tile's and the longest), and the ms from the first asked to the last in the
    scene. The tile again at rest (every load of every run): its requests, its ms, and its files' ms from the first
    one's start to the last one's end."""
    med = lambda v: statistics.median(v) if v else None  # noqa: E731
    T = [per_tile(r) for r in runs]
    again = [g for r in runs for g in r["again"]]
    return {"runs": len(runs), "tile": tile,
            "tile requests": med([g["requests"] for g in again]), "tile ms": med([g["ms"] for g in again]),
            "tile fetch ms": med([g["fetch"] for g in again]), "tile loads": len(again),
            "tile ms, all": sorted(round(g["ms"], 1) for g in again),
            "tile bytes": med([t[tile]["bytes"] for t in T if tile in t]),
            "tiles": med([len(t) for t in T]), "requests": med([sum(o["requests"] for o in t.values()) for t in T]),
            "bytes": med([sum(o["bytes"] for o in t.values()) for t in T]),
            "ms a tile, median": med([statistics.median(o["ms"] for o in t.values()) for t in T if t]),
            "ms a tile, longest": med([max(o["ms"] for o in t.values()) for t in T if t]),
            "ms first asked to all drawn": med([max(o["held"] for o in t.values()) - min(o["asked"] for o in t.values()) for t in T if t])}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--at", default=f"{AT[0]},{AT[1]}")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--again", type=int, default=10, help="loads of the tile a run, on the page at rest")
    ap.add_argument("--latency", default="0", help="ms the server waits before answering a data/ request; several: each measured")
    ap.add_argument("--over", help="a folder whose files stand in for the checkout's of the same path")
    ap.add_argument("--json")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    import gpu
    import serve
    over = os.path.abspath(a.over) if a.over else None
    wait = [0.0]

    class Handler(serve.NoCache):
        def log_message(self, *args):
            pass

        def translate_path(self, path):
            p = super().translate_path(path)
            if over:
                q = os.path.join(over, os.path.relpath(p, ROOT))
                if os.path.isfile(q):
                    return q
            return p

        def send_head(self):
            if wait[0] and self.path.startswith("/data/"):
                time.sleep(wait[0])
            return super().send_head()
    server = serve.Server(("127.0.0.1", 0), lambda *x, **k: Handler(*x, directory=ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    x, y = (float(v) for v in a.at.split(","))
    with open(os.path.join(over or ROOT, "data", "tiles.json"), encoding="utf-8") as f:
        index = json.load(f)
    tile = next(t["name"] for t in index["tiles"] if t["box"][0] <= x < t["box"][2] and t["box"][1] <= y < t["box"][3])
    out = {"at": [x, y], "over": a.over, "latency": {}}
    try:
        with sync_playwright() as p:
            browser, name = gpu.launch(p)
            out["renderer"] = name
            for ms in [float(v) for v in a.latency.split(",")]:
                wait[0] = ms / 1000
                runs = []
                for _ in range(a.runs):
                    ctx = browser.new_context(viewport={"width": 1100, "height": 800})
                    page = ctx.new_page()
                    page.add_init_script(NOTE)
                    page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&at={x},{y}&trams=0", timeout=180000)
                    page.wait_for_function("() => window.ride && window.tileObjects && window.tileObjects.held.size && window.tileObjects.settled", timeout=180000)
                    page.wait_for_function("() => window.groundTiles.settled !== false", timeout=60000)
                    page.wait_for_timeout(1500)   # (the page at rest: the opening's work done)
                    r = page.evaluate(READ)
                    r["again"] = page.evaluate(AGAIN, [tile, a.again])
                    runs.append(r)
                    ctx.close()
                s = out["latency"][f"{ms:g}"] = summary(runs, tile)
                print(f"latency {ms:g} ms, {s['runs']} runs (medians): tile {tile} at rest, {s['tile loads']} loads: {s['tile requests']:g} requests, "
                      f"{s['tile bytes'] / 1e6:.2f} MB, {s['tile ms']:.0f} ms asked to drawn (its files {s['tile fetch ms']:.0f} ms); the opening view's "
                      f"{s['tiles']:g} tiles with objects: {s['requests']:g} requests, {s['bytes'] / 1e6:.1f} MB, a tile {s['ms a tile, median']:.0f} ms "
                      f"(the longest {s['ms a tile, longest']:.0f}), first asked to all drawn {s['ms first asked to all drawn']:.0f} ms", flush=True)
            browser.close()
    finally:
        server.shutdown()
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
