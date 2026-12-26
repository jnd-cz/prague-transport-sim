# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable's low-floor trams as their own types on the city's page (#1520, ?gfx=tramtypes):
python -P -E tools/test_city_tram_types.py (tools/serve.py's handler on a free port; needs data/ with the city's tiles and
data/tram.gtfs.zip)

One free ride of one seed, on fresh pages without the switch and with it, stepped 90 s: every tram near is at the same place at the
same speed each second, held by the same, its simulated length the same (the types are looks only). Without the switch none
of their files is loaded. With it: the day's vehicles have types and reasons, each near one its dealt model, its front at
the tram's front, at most eight draw calls, a row a tram, F8's text names them; the T3s stay.

    python -P -E tools/test_city_tram_types.py --pictures reports/1520/city       # each type at a stop by day and by
                                                                    # night, in a tight curve and over points
"""
import argparse
import base64
import faulthandler
import os
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

AT, TIME = (4673.84, -1830.48), "08:00"  # (the junction by Vozovna Strašnice, as tools/test_city_trams.py)
NEEDS = ("tiles.json", "tram.gtfs.zip", "city.routes.json", "city.speeds.json", "city.depots.json", "city.stops.json", "city.rests.json")
TYPES = ("15T", "KT8", "14T", "52T")
# (m ahead of the front, m to its right, m over the rail, m behind the front looked at)
CAMS = {"stop": [(9, 7, 2.4, 6), (7, -8, 3.0, 8)],
        "curve": [(7, 0, 17, 15), (11, 3.5, 5, 10), (11, -3.5, 5, 10)],
        "points": [(7, 0, 17, 15), (11, 3.5, 5, 10), (11, -3.5, 5, 10)]}
fails = []


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails.append(what)


def call(page, name, *args):
    return page.evaluate("async ([n, a]) => (await import('/tools/bench/city_tram_types.js'))[n](...a)", [name, list(args)])


# (the ride paused as the page publishes it: window.headless stops no frame from stepping it, and how many had run before
# the bench paused it was the load's own, so that no two pages began at the same moment. Its seed fixed: without one each
# page deals the junctions' lights other phases, src/random.js runSeed, and the same page twice is 100 m apart in 90 s)
PAUSED = """{ let r = null; Object.defineProperty(window, 'ride', { configurable: true, get: () => r,
  set(v) { if (v) v.paused = true; r = v; } }); }"""


def open_page(browser, base, query, errors, paused=True, seed=1):
    page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
    page.set_default_timeout(300_000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.add_init_script("window.headless = true;" + (f" window.runSeed = {seed};" if seed is not None else ""))
    if paused:
        page.add_init_script(PAUSED)
    page.goto(f"{base}/?line=city&traffic=off&radio=0{query}", timeout=300_000)
    if not call(page, "ready"):
        raise SystemExit(f"no trams on the page: {errors[:3]}")
    return page


def compare(browser, base):
    errors, got = [], {}
    for name, extra in (("off", ""), ("on", "&gfx=tramtypes")):
        page = open_page(browser, base, f"&at={AT[0]},{AT[1]}&time={TIME}{extra}", errors)
        got[name] = {"drive": call(page, "drive"), "state": call(page, "state")}
        page.close()
    off, on = got["off"], got["on"]
    a, b = off["drive"]["log"], on["drive"]["log"]
    differ = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)
    check(len(a) == len(b) == 90 and differ is None and a[-1], f"{off['drive']['near']} trams near, each second of 90 alike with the switch and without"
          + ("" if differ is None else f": second {differ}: {a[differ][:300]} | {b[differ][:300]}"))
    print(f"     a step {off['drive']['median']:.3f} ms without, {on['drive']['median']:.3f} with (poses among them every 20th; not a measurement of a quiet machine)")
    check(off["state"]["types"] is None and not off["state"]["modules"], f"without the switch no type is made and none of the files loaded: {off['state']}")
    s = on["state"]
    t = s["types"]
    check(all(t["day"].get(k, 0) > 0 for k in (*TYPES, "T3")), f"the day's vehicles: {t['day']}")
    check(0 < t["draws"] <= 8 and s["rows"] == sum(1 for n in s["near"] if n["type"]) and s["rows"] + s["free"] == 128, f"{s['rows']} near ones in {t['draws']} draw calls, {t['triangles']} triangles ({t['near']} near, {t['far']} far level)")
    check(all(n["type"] == n["dealt"] for n in s["near"]) and any(n["type"] is None for n in s["near"]), f"each near one has its dealt model, T3s among them: {[(n['run'], n['type']) for n in s['near']]}")
    # (the model's place is its first section's middle, 1.6 to 5.8 m behind the front in a straight line)
    apart = [((n["at"][0] - n["node"][0]) ** 2 + (n["at"][1] - n["node"][1]) ** 2) ** 0.5 for n in s["near"] if n["type"]]
    check(all(2.9 < d < 6.5 for d in apart), f"their fronts at the trams' fronts: first sections' middles {[round(d, 1) for d in apart]} m behind")
    check("types near" in s["text"] and "low floor" in s["text"], f"F8: {s['text'].strip()}")
    check(not errors, f"no page error: {errors[:3]}")


def pictures(browser, base, out, only):
    out.mkdir(parents=True, exist_ok=True)
    errors = []
    page = open_page(browser, base, f"&at={AT[0]},{AT[1]}&time={TIME}&gfx=tramtypes", errors)
    picks = {(t, k): call(page, "pick", t, k) for t in only for k in CAMS}
    page.close()
    for (t, kind), p in picks.items():
        if not p:
            check(False, f"{t} {kind}: no place found")
            continue
        clock = int(p["t"]) - (75 if kind == "stop" else 20)
        page = open_page(browser, base, f"&at={p['from'][0]:.2f},{p['from'][1]:.2f}&time={clock // 3600:02d}:{clock // 60 % 60:02d}&gfx=tramtypes", errors)
        for night in (False, True) if kind == "stop" else (False,):
            r = call(page, "picture", p["run"], kind, CAMS[kind], {"night": night, "most": 40 if night else 6000})
            for i, data in enumerate(r.get("pictures", [])):
                (out / f"{t}-{kind}{'-night' if night else ''}-{i + 1}.jpg").write_bytes(base64.b64decode(data.split(",", 1)[1]))
            print(f"{t} {kind}{' night' if night else ''}: run {p['run']} at {clock // 3600}:{clock // 60 % 60:02d}, planned radius {p['r'] or 0:.0f} m, drawn at {r.get('r')}, {r.get('stats')} {r.get('error', '')}", flush=True)
        page.close()
    check(not errors, f"no page error: {errors[:3]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pictures", type=Path, help="take the pictures into this folder instead of the test")
    ap.add_argument("--types", default=",".join(TYPES))
    args = ap.parse_args()
    faulthandler.dump_traceback_later(1500 if args.pictures else 600, exit=True)
    for f in NEEDS:
        if not os.path.exists(os.path.join(serve.ROOT, "data", f)):
            print(f"no data/{f}: python -I tools/snapshot.py data-fetch (skipped)")
            return 0
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            if args.pictures:
                pictures(browser, base, args.pictures, args.types.split(","))
            else:
                compare(browser, base)
            browser.close()
    finally:
        server.shutdown()
    print("PASS" if not fails else f"FAIL: {len(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
