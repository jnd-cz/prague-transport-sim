# SPDX-License-Identifier: AGPL-3.0-or-later
"""Review mode on the city's tiles (?line=city&review, src/cityMain.js, #1107), at a place off every line:
python -P -E tools/test_review_city.py
(tools/serve.py's handler on a free port, its review answers in a temp folder; needs data/ with the city's tiles).
The page opens with no line's world, holds the ground's tiles round the card, draws the city's edges and the card's
own chart, and an answer goes to the `city` store under the card's id."""
import faulthandler
import json
import os
import shutil
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# (50.0768 N 14.4895 E, by Depo Hostivař: 520 m from line 22's route, the nearest of the five lines')
AT = (4673.84, -1830.48)
SET = {"schema": 1, "issue": 1107, "line": "city", "findings": [
    {"kind": "track radius", "id": "edge-radius-test", "x": AT[0], "y": AT[1], "mag": 300, "status": "review",
     "title": "a test place off every line", "options": ["hold 500 m", "keep as built", "unsure"], "info": "a card with its own chart",
     "chart": {"unit": "m along the edge", "x": [-4, -2, 0, 2, 4], "xy": [[AT[0] + d, AT[1]] for d in (-4, -2, 0, 2, 4)],
               "series": [{"key": "built", "name": "built", "color": "#48d5ff", "y": [233.1, 233.2, 233.3, 233.25, 233.2]},
                          {"key": "held", "name": "held to 500 m", "color": "#ff9e31", "dash": "4 3", "y": [233.1, 233.19, 233.26, 233.25, 233.2]},
                          {"key": "lidar", "name": "lidar ground", "color": "#bbbbbb", "dots": True, "y": [233.12, None, 233.2, 220.0, 233.1]}]}},
    {"kind": "track radius", "id": "edge-radius-other", "x": AT[0] + 40, "y": AT[1], "mag": 100, "status": "review",
     "options": ["hold 500 m", "keep as built", "unsure"], "info": "a card without a chart"}]}


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    if not os.path.exists(os.path.join(serve.ROOT, "data", "tiles.json")):
        print("no data/tiles.json: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    tmp = tempfile.mkdtemp()
    serve.REVIEWS = tmp
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []

    def answers(route):
        p = os.path.join(tmp, route.request.url.rsplit("/", 1)[-1].split("?")[0])
        if os.path.exists(p):
            route.fulfill(status=200, content_type="application/json", body=open(p, encoding="utf-8").read())
        else:
            route.fulfill(status=404, body="")

    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context(viewport={"width": 1100, "height": 800}).new_page()
            errors, asked = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda q: asked.append(q.url))
            page.route("**/test-city.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(SET)))
            page.route("**/reports/reviews/*.json", answers)
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&review=test-city.json", timeout=120000)
            page.wait_for_function("() => window.review", timeout=120000)
            r = page.evaluate("""async () => {
              const R = window.review, G = window.groundTiles;
              await R.ready;
              const wait = async (f) => { for (let i = 0; i < 150 && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
              const key = G.keyAt(R.T.x, R.T.y);
              const held = await wait(() => G.drawn.has(key) && G.lookups.has(key));
              await wait(() => Math.abs(R.T.z - 200) > 1);
              const f = R.list[R.cur], svg = document.getElementById('heightProfile');
              const series = [...document.querySelectorAll('#rvHeight [data-height-series]')].map((b) => b.dataset.heightSeries);
              // (a series switched off leaves the chart; a point off the lines' scale, the ground under a bridge, is not drawn)
              document.querySelector('#rvHeight [data-height-series="held"]').click();
              const heldShown = getComputedStyle(svg.querySelector('[data-series="held"]')).display;
              const dots = svg.querySelectorAll('[data-series="lidar"] circle').length;
              const rails = window.world.getObjectByName('cityRails');
              // (no rail at 0 m: a sample the heights' file has none for lies between its neighbours)
              const ry = rails.geometry.attributes.position.array;
              let low = Infinity;
              for (let i = 1; i < ry.length; i += 3) low = Math.min(low, ry[i]);
              return { head: document.querySelector('.rvHead b').textContent, held, tiles: G.drawn.size, index: G.tiles.size, z: R.T.z,
                       ground: R.ground.at(R.T.x, R.T.y), at: [R.T.x, R.T.y], card: f?.id, list: R.list.length, chart: !!svg, series, heldShown, dots,
                       rails: rails ? rails.geometry.index.count / 3 : 0, ribbon: R.trackLine ? R.trackLine.geometry.index.count / 3 : 0,
                       edges: R.data.tracks.length, low, route: R.route, buttons: [...document.querySelectorAll('#rvCard button[data-v]')].map((b) => b.textContent) };
            }""")
            # (every layer that needs no outside service, switched on and off: none of them needs a route or a line's survey)
            r["layers"] = page.evaluate("""async () => {
              const R = window.review, names = [];
              if (!R.$('rvLayers').offsetParent) R.$('rvLay').click();
              for (const b of document.querySelectorAll('#rvLayers [data-layer]')) {
                const n = b.dataset.layer;
                if (n === 'ortho' || n === 'flat' || n === 'sources') continue;
                b.click(); R._render(); await new Promise((ok) => setTimeout(ok, 150));
                b.click(); R._render(); await new Promise((ok) => setTimeout(ok, 50));
                names.push(n);
              }
              return names;
            }""")
            page.click('#rvCard button[data-v="1"]')
            page.wait_for_function("() => window.review.cur === 1", timeout=20000)
            r["second"] = page.evaluate("() => ({ chart: !!document.getElementById('heightProfile'), count: window.review.$('rvCount').textContent })")
            browser.close()
        saved = os.path.join(tmp, "city.json")
        store = json.load(open(saved, encoding="utf-8")) if os.path.exists(saved) else None
        line_files = [u for u in asked if "/data/line" in u and "lines.json" not in u]

        def check(ok, what):
            if not ok:
                fails.append(what)
        check(r["head"] == "Review · city", f"the panel's head: {r['head']!r}")
        check(r["route"] is None, "a route in the city's review")
        check(not line_files, f"a line's file read: {line_files[:3]}")
        check(r["held"] and r["tiles"] >= 1, f"the card's tile not drawn: {r['tiles']} tiles drawn of {r['index']}")
        check(r["index"] > 800, f"the city's tiles in the index: {r['index']}")
        check(abs(r["z"] - r["ground"]) < 0.01 and 150 < r["z"] < 400, f"the camera's target at {r['z']}, the ground {r['ground']}")
        check(abs(r["at"][0] - AT[0]) < 0.1 and abs(r["at"][1] - AT[1]) < 0.1, f"the first card's place: {r['at']}")
        check(r["edges"] > 2000 and r["rails"] > 10000 and r["ribbon"] > 5000, f"the city's edges: {r['edges']}, rails {r['rails']}, ribbon {r['ribbon']} triangles")
        check(r["low"] > 150, f"the lowest rail at {r['low']} m")
        check(r["chart"] and r["series"] == ["built", "held", "lidar"], f"the card's chart: {r['chart']}, {r['series']}")
        check(r["heldShown"] == "none", f"a series switched off: display {r['heldShown']}")
        check(r["dots"] == 3, f"the lidar's dots within the lines' scale: {r['dots']} (4 heights, one 13 m under)")
        check(r["buttons"] == ["1 · hold 500 m", "2 · keep as built", "3 · unsure"], f"the answers: {r['buttons']}")
        check(not r["second"]["chart"], "a chart on the card that carries none")
        check(store and store["meta"]["line"] == "city", f"the city's store: {store and store['meta']}")
        item = next(iter((store or {}).get("items", {}).values()), None)
        check(item and item["v"] == "keep as built" and item["id"] == "edge-radius-test", f"the answer saved: {item}")
        check(len(r["layers"]) >= 6, f"the layers tried: {r['layers']}")
        check(not errors, f"page errors: {errors[:3]}")
        print(json.dumps({k: v for k, v in r.items() if k not in ("buttons",)}))
    finally:
        server.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    for f in fails:
        print("FAIL", f)
    print("review on the city's tiles:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
