# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street network in city review, #1366. python -P -E tools/test_network_review.py"""
import faulthandler
import os
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import serve  # noqa: E402


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def main():
    faulthandler.dump_traceback_later(240, exit=True)
    if not Path(serve.ROOT, "data", "city.lanes.json").exists():
        print("No city data, network review skipped")
        return
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = gpu.launch(pw)[0]
            page = browser.new_page(viewport={"width": 1300, "height": 830})
            errors = []
            page.on("pageerror", lambda e: (errors.append(str(e)), print(str(e), flush=True)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&review&network", timeout=90000)
            page.wait_for_function("() => window.review?.network?.error || window.review?.network?.area", timeout=90000)
            assert not page.evaluate("review.network.error"), page.evaluate("review.network.error")
            page.wait_for_function("() => tileObjects.settled && review.network.pins.length", timeout=60000)
            page.wait_for_timeout(500)
            stats = page.evaluate("""() => {
              const n = review.network;
              return [n.area.lines, n.results].map((rows) => rows.reduce((a, v) => {
                const k = v.type || v.kind; a[k] = (a[k] || 0) + 1; return a;
              }, {}));
            }""")
            print("Jugoslavska", stats, flush=True)
            assert all(stats[0].get(k) for k in ("road", "lane", "turn", "walk", "rail"))
            assert stats[1]
            # Parking is an independent layer. It has no junction paths, and its ends are not faults.
            assert stats[0].get("parking"), stats
            assert not page.evaluate("review.network.results.some(f => f.id.startsWith('Parking strip'))")
            lanes = "review.network.hits.filter(([, l]) => l.type === 'lane').map(([, l]) => l.id)"
            before = page.evaluate(lanes)
            parking = page.get_by_role("button", name="Parking", exact=True)
            parking.click()
            page.wait_for_function("() => !review.network.hits.some(([, l]) => l.type === 'parking')")
            assert before and page.evaluate(lanes) == before
            parking.click()
            page.wait_for_function("() => review.network.hits.some(([, l]) => l.type === 'parking')")
            # Deliberately separate endpoints, a right angle, a shared route and a mapped crossing.
            cases = page.evaluate("""async () => {
              const { inspectNetwork } = await import('./src/networkChecks.js');
              const lookup = { kind: () => 'terrain', survey: () => ({ c: 'road' }) };
              const walk = (id, p, a, b, opts) => ({ id, p, type:'walk', nodes:[a,b], level:0, ...opts });
              const lines = [
                walk('end', [[-10,0],[0,0]], 1,2, { ends:[false,true] }),
                walk('across', [[2,-5],[2,5]], 3,4, { crossing:{} }),
                walk('bridge', [[1,-5],[1,5]], 5,6, { level:1 }),
                walk('bend', [[10,10],[20,10],[20,20]], 7,8, { on:2 }),
                { type:'lane', id:'car', p:[[30,0],[45,0]], level:0, moving:true, e:1 },
                { type:'rail', id:'tram', p:[[30,1],[45,1]] },
              ];
              const obstacles = [{ p:[15,10.2], name:'tree' }];
              return inspectNetwork({ lines, notes:[], obstacles }, [0,0], 60, lookup).map(f => [f.id, f.kind, f.to]);
            }""")
            assert ["end", "gap", [2, 0]] in cases, cases
            assert all([i, k, None] in cases for i, k in (("end", "end"), ("end", "road"), ("bend", "bend"),
                                                         ("bend", "shared"), ("car", "overlap"))), cases
            assert any(row[:2] == ["bend", "object"] for row in cases), cases
            assert not any(row[0] in ("bridge", "across") for row in cases), cases
            page.get_by_role("button", name="Walks", exact=True).click()
            page.wait_for_function("() => !review.network.hits.some(([, l]) => l.type === 'walk')")
            page.get_by_role("button", name="Walks", exact=True).click()
            page.locator("#networkReview select").select_option(next(iter(stats[1])))
            assert page.evaluate("new URLSearchParams(location.search).get('check')") == next(iter(stats[1]))
            page.locator(".netList button").first.click()
            page.wait_for_function("() => review.network.selected && review.dist <= 52")
            point = page.evaluate("review.network.selected.p")
            page.locator(".netModes button").nth(1).click()
            page.wait_for_function("() => !review.network.topDown && review.network.heights")
            assert page.evaluate("[review.T.x, review.T.y]") == point
            # A refused photo must leave the markers usable, and Scene must restore the world.
            page.route("**/exportImage?*", lambda route: route.abort())
            page.locator(".netModes button").nth(2).click()
            page.wait_for_function("() => review.layers.ortho && review.layers.flat && review.credit.classList.contains('err')")
            page.locator(".netModes button").first.click()
            assert page.evaluate("!review.layers.ortho && review.world.visible && review.network.topDown")
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_function("() => review.box.offsetHeight <= innerHeight * 0.53")
            assert page.evaluate("review.box.scrollWidth <= innerWidth")
            # A different group of streamed tiles, well away from the original neighbourhood.
            page.locator("#networkReview input").fill("4674, -1830")
            page.locator("#networkReview input").press("Enter")
            page.wait_for_function("""() => review.network.center?.[0] === 4674 && tileObjects.settled &&
              review.network.model.walks.byTile.has(groundTiles.keyAt(4674, -1830)) &&
              review.network.area.lines.some(l => l.type === 'walk')""", timeout=60000)
            assert not errors, errors[:3]
            browser.close()
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
