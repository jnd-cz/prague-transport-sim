# SPDX-License-Identifier: AGPL-3.0-or-later
"""Our collector at the wire's height on the city's page (#71): python -P -E tools/test_city_collector.py

tools/serve.py's handler on a free port, Chromium on the GPU (tools/gpu.py). The city's page at Výtoň (platform A,
without the timetable's trams), the tiles round it and their objects in. Checks:
- the held tiles' tracks carry the build's wire height (src/tileObjects.js wireAt): its lowest within 200 m of Výtoň is
  under the railway bridge, well under the normal 5.34 m;
- a free ride begun on that point: our tram's collector (the detailed model's rig) is posed at the wire the tiles give
  over its pantograph, not at the normal height.
"""
import faulthandler
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json"]
VYTON = "U878Z1P"  # Výtoň, platform A
LOW = 5.0          # m over the rail: the wire under the bridge is lower than this (the normal is 5.34 m)

READY = "() => window.cityPage?.ride && window.tileObjects?.settled && document.getElementById('loading').classList.contains('hidden')"

# the lowest wire of the held tiles' tracks within 200 m of the ride's start: its edge, metres along it, place, height
LOWEST = """() => { const O = window.tileObjects, [x0, y0] = window.ride.ride.at(window.ride.ride.s); let best = null;
  for (const byEdge of O.wires.values()) for (const [edge, list] of byEdge) for (const pc of list) for (let i = 0; i < pc.w.length; i++) {
    const p = pc.p[i];
    if (Math.hypot(p[0] - x0, p[1] - y0) > 200) continue;
    if (!best || pc.w[i] < best.w) best = { edge, m: pc.m[i], x: p[0], y: p[1], w: pc.w[i] };
  }
  return best; }"""

# our collector as posed, and the wire the tiles give over the pantograph
POSED = """async () => { const { PANTO_FROM_FRONT } = await import('/src/tram.js'); const R = window.ride, [e, off] = R.ride._on(R.ride.s - PANTO_FROM_FRONT);
  const rig = R.model.userData.cars?.[0]?.userData?.rig;
  return { vehicle: R.model.userData.vehicle, collector: rig ? rig.collector : null, wire: window.tileObjects.wireAt(e, off), edge: e, off }; }"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        print(f"(skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(600, exit=True)  # page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/?line=city&obstacles=off"
    fails = []
    try:
        with sync_playwright() as p:
            browser, name = gpu.launch(p)
            print(f"WebGL: {name}")
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.add_init_script("localStorage.setItem('tram.settings', JSON.stringify({ values: { optModel: 't3h' } }))")
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"{base}&from={VYTON}&trams=0", timeout=300000)
            page.wait_for_function(READY, timeout=300000)
            low = page.evaluate(LOWEST)
            print(f"the lowest wire within 200 m of Výtoň: {low}")
            if not low or low["w"] >= LOW:
                fails.append(f"no wire under {LOW} m near Výtoň in the held tiles: {low}")
            else:
                if abs(page.evaluate("([e, m]) => window.tileObjects.wireAt(e, m)", [low["edge"], low["m"]]) - low["w"]) > 0.01:
                    fails.append("wireAt does not give the tiles' height at the lowest point")
                # a free ride begun there (`at`: the nearest edge's point), its front 4.5 m past it: the pantograph over it
                page.evaluate("(u) => cityPage.begin(u).then(() => null)", f"?line=city&at={low['x']:.1f},{low['y']:.1f}&trams=0")
                page.wait_for_function(READY, timeout=300000)
                page.wait_for_timeout(500)
                got = page.evaluate(POSED)
                print(f"our collector: {got}")
                if got["vehicle"] != "t3h" or got["collector"] is None:
                    fails.append(f"not the detailed model's rig: {got}")
                elif got["wire"] is None or got["wire"] >= LOW or abs(got["collector"] - got["wire"]) > 0.01:
                    fails.append(f"the collector at {got['collector']} m, the tiles' wire over it {got['wire']} m")
            if errors:
                fails.append(f"page errors: {errors[:3]}")
            browser.close()
    finally:
        server.shutdown()
    if fails:
        sys.exit("; ".join(fails))
    print("city collector: our collector follows the tiles' wire height, under Výtoň's railway bridge too: pass")


if __name__ == "__main__":
    main()
