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
import re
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
    {"kind": "track radius", "id": "edge-radius-other", "x": AT[0] + 40, "y": AT[1], "z": 240.0, "mag": 100, "status": "review",
     "options": ["hold 500 m", "keep as built", "unsure"], "info": "a card without a chart"}]}
# (#1168: a card 2 km off, whose tiles are not held when the page opens: its marks, one of them with its own height, and
# a mark of the address there)
FAR = (AT[0] - 2000, AT[1] + 300)
MARKS = {"schema": 1, "issue": 1168, "line": "city", "findings": [
    {"kind": "loop track", "id": "here", "x": AT[0], "y": AT[1], "mag": 2, "options": ["a", "b"]},
    {"kind": "loop track", "id": "far", "x": FAR[0], "y": FAR[1], "mag": 1, "options": ["a", "b"],
     "marks": [{"x": FAR[0] + 3, "y": FAR[1], "label": "a", "color": "#e8452c"},
               {"x": FAR[0] - 3, "y": FAR[1], "z": 250.0, "label": "b", "color": "#2c7be8"}]}]}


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
              // (the card names its place: the street and the quarter where the names are built, the edge and the metres along it)
              const placed = document.getElementById('rvPlace')?.textContent || '';
              const panel = document.getElementById('review').getBoundingClientRect(), listBox = R.$('rvList').getBoundingClientRect();
              // (the rails: the tiles' own, tools/tile_tracks.py, or every edge's made at load where the data has no such layer)
              const TO = window.tileObjects, tileRails = !!TO?.hasTracks;
              if (TO) await wait(() => TO.settled);
              const rails = tileRails ? { children: TO.group.children.filter((m) => m.userData.part === 'rail'), userData: { edges: TO.fetched.pieces } } : window.world.getObjectByName('cityRails');
              // (no rail at 0 m: a sample the heights' file has none for lies between its neighbours)
              let low = Infinity, railTris = 0;
              for (const m of rails.children) {
                const ry = m.geometry.attributes.position.array;
                railTris += ry.length / 9;
                for (let i = 1; i < ry.length; i += 3) low = Math.min(low, ry[i]);
              }
              // (each pin on its place's height: the ground's once its tile is in, the card's own where it carries one)
              await wait(() => !R.pinsSoon);
              const pin = new Float32Array(16), pins = [];
              for (let i = 0; i < R.list.length; i++) { R.markers.getMatrixAt(i, { fromArray: (a, o) => pin.set(a.subarray ? a.subarray(o, o + 16) : a.slice(o, o + 16)) }); pins.push(pin[13]); }
              return { pins, opened: R.opened, head: document.querySelector('.rvHead b').textContent, held, tiles: G.drawn.size, index: G.tiles.size, z: R.T.z,
                       ground: R.ground.at(R.T.x, R.T.y), at: [R.T.x, R.T.y], card: f?.id, list: R.list.length, chart: !!svg, series, heldShown, dots,
                       rails: railTris, railEdges: rails.userData.edges, tileRails, ribbon: R.trackLine ? R.trackLine.geometry.index.count / 3 : 0,
                       edges: R.data.tracks.length, low, placed, names: R.data.roads.length, panel: [panel.height, innerHeight, listBox.bottom], route: R.route, buttons: [...document.querySelectorAll('#rvCard button[data-v]')].map((b) => b.textContent) };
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
            # (the street panorama beside the map, pano.html in a frame: without a key in this browser it asks for one and
            # loads nothing of Mapy.com's; the next card moves it; its button closes it)
            page.click('#rvCard button[data-pano]')
            page.wait_for_selector('#rvPano iframe', timeout=10000)
            page.wait_for_function("() => (document.querySelector('#rvPano iframe')?.contentWindow?.location.href || '').includes('pano.html')", timeout=10000)
            frame = next(f for f in page.frames if 'pano.html' in f.url)
            frame.wait_for_function("() => window.pano", timeout=10000)
            r["pano"] = {"src": frame.url.split("/")[-1], "first": frame.evaluate("() => window.pano.state()"),
                         "links": page.evaluate("() => [...document.querySelectorAll('#rvCard a.btn')].map((a) => a.textContent)")}
            page.evaluate("() => window.review.select(1)")
            frame.wait_for_function("(lon) => Math.abs(window.pano.state().at.lon - lon) > 1e-5", arg=r["pano"]["first"]["at"]["lon"], timeout=10000)
            r["pano"]["second"] = frame.evaluate("() => window.pano.state()")
            page.evaluate("() => window.review.select(0)")
            page.click('#rvCard button[data-pano]')
            r["pano"]["closed"] = page.evaluate("() => !document.getElementById('rvPano')")
            r["pano"]["mapy"] = [u for u in asked if "mapy.c" in u]
            page.click('#rvCard button[data-v="1"]')
            page.wait_for_function("() => window.review.cur === 1", timeout=20000)
            r["second"] = page.evaluate("() => ({ chart: !!document.getElementById('heightProfile'), count: window.review.$('rvCount').textContent })")
            # (#1168: the far card's marks, and the address's mark there, on their tiles' ground once the tiles come)
            page.route("**/test-marks.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(MARKS)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&review=test-marks.json&mark={FAR[0] + 6},{FAR[1]}:there", timeout=120000)
            page.wait_for_function("() => window.review", timeout=120000)
            r["marks"] = page.evaluate("""async () => {
              const R = window.review, G = window.groundTiles;
              await R.ready;
              const wait = async (f) => { for (let i = 0; i < 300 && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
              const far = R.list.find((f) => f.id === 'far'), k = G.keyAt(far.x, far.y), before = G.lookups.has(k);
              R.select(R.list.indexOf(far));
              const held = await wait(() => G.lookups.has(k) && !R.hlSoon && !R.views.marksSoon);
              await new Promise((ok) => setTimeout(ok, 200));
              const pins = R.hl.children.filter((o) => o.geometry?.type === 'CylinderGeometry').map((o) => [o.position.x, -o.position.z, o.position.y]);
              const view = (R.views.markGroup || R.views.group).children.filter((o) => o.isPoints).map((o) => { const a = o.geometry.attributes.position.array; return [a[0], -a[2], a[1]]; });
              const ground = (p) => G.lookup.height(p[0], p[1]);
              // (the track sources' layer on the rails' own heights, an edge 2 km off included: its first point 0.3 m over its rail)
              R._trackSources();
              const a = R.sourceLines.geometry.attributes.position.array, t0 = R.data.tracks[0];
              return { before, held, pins: pins.map((p) => [p[2], ground(p)]), view: view.map((p) => [p[2], ground(p)]), card: [far.z, ground([far.x, far.y])],
                       sources: [a[1], t0.zs?.[0]] };
            }""")
            # (a set named without its folder is read from the review folder; one that is not there says so on the card)
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&review=city-track-radius.json", timeout=120000)
            page.wait_for_function("() => window.review", timeout=120000)
            r["short"] = page.evaluate("async () => { await window.review.ready; return window.review.list.length; }")
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&review=no-such-set.json", timeout=120000)
            page.wait_for_function("() => window.review", timeout=120000)
            page.wait_for_timeout(1500)
            r["missing"] = page.evaluate("async () => { await window.review.ready; return document.getElementById('rvCard').textContent; }")
            browser.close()
        saved = os.path.join(tmp, "city.json")
        store = json.load(open(saved, encoding="utf-8")) if os.path.exists(saved) else None
        line_files = [u for u in asked if "/data/line" in u and "lines.json" not in u]

        def check(ok, what):
            if not ok:
                fails.append(what)
        check(r["head"] == "Review · city", f"the panel's head: {r['head']!r}")
        m = r["marks"]
        check(not m["before"] and m["held"] and len(m["pins"]) == 2 and abs(m["pins"][0][0] - m["pins"][0][1]) < 0.1 and m["pins"][1][0] == 250.0
              and abs(m["card"][0] - m["card"][1]) < 0.1, f"the far card's marks on their tile's ground (want the first on it, the second at its own 250 m): {m}")
        check(m["sources"][1] is not None and abs(m["sources"][0] - m["sources"][1] - 0.3) < 0.01, f"the track sources' first point {m['sources'][0]} over its rail {m['sources'][1]}")
        check(len(m["view"]) == 1 and abs(m["view"][0][0] - m["view"][0][1]) < 0.1, f"the address's mark on its tile's ground: {m['view']}")
        check(r["route"] is None, "a route in the city's review")
        check(not line_files, f"a line's file read: {line_files[:3]}")
        check(r["held"] and r["tiles"] >= 1, f"the card's tile not drawn: {r['tiles']} tiles drawn of {r['index']}")
        check(1 <= r["opened"]["tiles"] <= 4 and 150 < r["opened"]["z"] < 400, f"the page opened on {r['opened']}: the first view's tiles (four at most) and its ground")
        check(abs(r["pins"][0] - r["ground"]) < 0.02 and abs(r["pins"][1] - 240.0) < 0.001, f"the pins at {r['pins']}: the ground {r['ground']} and the second card's own 240 m")
        check(r["index"] > 800, f"the city's tiles in the index: {r['index']}")
        check(abs(r["z"] - r["ground"]) < 0.01 and 150 < r["z"] < 400, f"the camera's target at {r['z']}, the ground {r['ground']}")
        check(abs(r["at"][0] - AT[0]) < 0.1 and abs(r["at"][1] - AT[1]) < 0.1, f"the first card's place: {r['at']}")
        check(r["edges"] > 2000 and r["rails"] > (500 if r["tileRails"] else 10000) and r["ribbon"] > 5000, f"the city's edges: {r['edges']}, rails {r['rails']}, ribbon {r['ribbon']} triangles")
        check(r["low"] > 150, f"the lowest rail at {r['low']} m")
        # (an edge's number is the graph build's: batch N's graph of 2,582 edges numbers this one 2103, batch M's 1971)
        check(re.search(r"edge \d+, \d+ m along it", r["placed"]), f"the card's place: {r['placed']!r}")
        check(not r["names"] or "Hostiva" in r["placed"] or "Stra" in r["placed"] or "·" in r["placed"].split("edge")[0], f"no street or quarter in {r['placed']!r} with {r['names']} names")
        check(abs(r["panel"][0] - r["panel"][1]) < 1 and r["panel"][2] > r["panel"][1] - 2, f"the panel and its list do not reach the window's foot: {r['panel']}")
        check(r["chart"] and r["series"] == ["built", "held", "lidar"], f"the card's chart: {r['chart']}, {r['series']}")
        check(r["heldShown"] == "none", f"a series switched off: display {r['heldShown']}")
        check(r["dots"] == 3, f"the lidar's dots within the lines' scale: {r['dots']} (4 heights, one 13 m under)")
        check(r["buttons"] == ["1 · hold 500 m", "2 · keep as built", "3 · unsure"], f"the answers: {r['buttons']}")
        check(not r["second"]["chart"], "a chart on the card that carries none")
        check(store and store["meta"]["line"] == "city", f"the city's store: {store and store['meta']}")
        item = next(iter((store or {}).get("items", {}).values()), None)
        check(item and item["v"] == "keep as built" and item["id"] == "edge-radius-test", f"the answer saved: {item}")
        check(len(r["layers"]) >= 6, f"the layers tried: {r['layers']}")
        po = r["pano"]
        check(po["src"].startswith("pano.html?lat=50.0767") and "lon=14.4895" in po["src"], f"the panorama's frame: {po['src']}")
        check(po["first"]["asking"] and not po["first"]["key"], f"the panorama without a key: {po['first']}")
        check(po["second"]["at"]["lon"] > po["first"]["at"]["lon"], f"the panorama moved with the card: {po['first']['at']} -> {po['second']['at']}")
        check(po["closed"], "the panorama's frame left open by its button")
        check(not po["mapy"], f"Mapy.com asked without a key: {po['mapy'][:2]}")
        check(po["links"] == ["Mapy.com aerial", "Street View", "Mapillary", "Panoramax"], f"the card's links: {po['links']}")
        check(r["short"] >= 1, f"a set named without its folder: {r['short']} cards")
        check("could not read no-such-set.json" in r["missing"], f"a set that is not there: {r['missing']!r}")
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
