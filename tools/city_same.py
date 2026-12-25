# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's page of two checkouts, shown to be the same or where they part (#1495): for a change that must change nothing.

    python -P -E tools/city_same.py ../main-checkout                          # line 17, seeds 1 and 2, 90 s of the game each
    python -P -E tools/city_same.py ../main-checkout --routes 9,22 --seeds 3 --steps 1800
    python -P -E tools/city_same.py ../main-checkout --only cab,tiles

The first checkout against this one (or --after), each from its own server on a free port; both want the same built data.
drive: the autopilot's run with the medium traffic, the state of our tram, the cars, the walkers, the near trams, the
signals, the messages and every random draw hashed after each step, and every 30th step what is drawn: the trams, the
people, the riders, the cars, the desk, the minimap. cab: the cab frame's pixels at 360 poses. tiles: the buildings of
tiles spread over the city, and the bytes the page keeps between tiles for making them.

A hash says whether they are the same, not by how much they differ. Exit 1 where they part."""
import argparse
import json
import os
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = ("drive", "cab", "tiles")
# (src/random.js as served: each number drawn is counted and hashed, tools/bench/city_same.js `state`)
DRAWN = "    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;"
COUNT = "    const D = globalThis.cityDraws ??= { n: 0, h: 0 }; D.n++; D.h = Math.imul(D.h ^ r, 16777619);\n"
# (src/tileObjects.js as served, where it keeps its arrays: their bytes)
KEPT = "\nexport const buildingsKept = () => [...parts.values()].reduce((n, c) => n + c.keys.reduce((m, k) => m + c[k].byteLength, 0), 0);\n"


def counted(text):
    if text.count(DRAWN) != 1:
        raise SystemExit("src/random.js draws in another way than tools/city_same.py counts: change DRAWN here")
    return text.replace(DRAWN, COUNT + DRAWN)


def first(a, b):
    """the first index where two lists differ (the shorter's end where one goes on), None where they are the same"""
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


def compare(a, b):
    """(lines, whether all is the same) of two results of `measure`"""
    lines, same = [], True

    def say(label, x, y, more="", unit="step"):
        nonlocal same
        i = first(x, y)
        ok = i is None and len(x) > 0
        same &= ok
        lines.append(f"{'same' if ok else 'DIFFERS'}  {label}: " + (f"{len(x)} {unit}s{more}" if ok else "nothing compared" if i is None else f"from {unit} {i} on, of {len(x)} and {len(y)}"))

    for k in sorted(set(a) | set(b)):
        if k not in a or k not in b:
            lines.append(f"DIFFERS  {k}: in one only")
            same = False
            continue
        x, y = a[k], b[k]
        if k == "cab":
            say(k, x, y, f", {len(set(x))} of them different pictures", "pose")
        elif k == "tiles":
            say(k, x["tiles"], y["tiles"], f", {x['corners']} corners", "tile")
            lines.append("         kept between tiles, bytes: " + " → ".join("none told" if r["kept"] is None else str(r["kept"]) for r in (x, y)))
        else:
            say(f"{k} state", x["step"], y["step"], f", the last {x['step'][-1]:08x}" if x["step"] else "")
            for part in x["drawn"][0] if x["drawn"] else ():
                say(f"{k} drawn, {part}", [d[part] for d in x["drawn"]], [d.get(part) for d in y["drawn"]], unit="picture")
    return lines, same


def measure(root, parts=PARTS, routes=("17",), seeds=(1, 2), steps=5400, traffic="medium", tiles=80, nudge=None):
    """what the page of the checkout at `root` does: { 'line R seed S': { step, drawn, riders }, cab, tiles }"""
    from playwright.sync_api import sync_playwright
    sys.path.insert(0, HERE)  # (python -P leaves it out)
    import gpu
    import serve
    root = os.path.abspath(root)

    class Quiet(serve.NoCache):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=root, **k)

        def log_message(self, *a):
            pass

    def read(*p):
        with open(os.path.join(root, *p), encoding="utf-8") as f:
            return f.read()

    js = "text/javascript"
    objects = read("src", "tileObjects.js")
    if "const parts = new Map()" in objects:
        objects += KEPT
    server = serve.Server(("127.0.0.1", 0), Quiet)
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    out, errors = {}, []
    try:
        with sync_playwright() as p:
            browser, _ = gpu.launch(p)

            def page_of(seed):
                page = browser.new_context(viewport={"width": 1280, "height": 720}, locale="cs-CZ").new_page()
                page.set_default_timeout(600000)
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.route("**/tools/bench/city_same.js", lambda r: r.fulfill(path=os.path.join(HERE, "bench", "city_same.js"), content_type=js))
                page.route("**/src/random.js*", lambda r: r.fulfill(body=counted(read("src", "random.js")), content_type=js))
                page.route("**/src/tileObjects.js*", lambda r: r.fulfill(body=objects, content_type=js))
                page.add_init_script("window.headless = true;")
                page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&radio=0&seed={seed}", timeout=300000)
                page.wait_for_function("() => window.cityPage?.ride", timeout=300000)
                return page

            call = "async ([fn, o]) => (await import('/tools/bench/city_same.js'))[fn](o)"
            if "drive" in parts:
                for route in routes:
                    for seed in seeds:
                        page = page_of(seed)
                        out[f"line {route} seed {seed}"] = page.evaluate(call, ["drive", {"route": str(route), "seed": int(seed), "steps": steps, "traffic": traffic, "nudge": nudge}])
                        page.context.close()
            rest = [k for k in PARTS[1:] if k in parts]
            if rest:
                page = page_of(1)
                for k in rest:
                    out[k] = page.evaluate(call, [k, tiles])
            browser.close()
    finally:
        server.shutdown()
    if errors:
        raise SystemExit(f"the page of {root} failed: {errors[:3]}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("before", help="the other checkout")
    ap.add_argument("--after", default=ROOT, help="this one without")
    ap.add_argument("--only", default=",".join(PARTS))
    ap.add_argument("--routes", default="17")
    ap.add_argument("--seeds", default="1,2")
    ap.add_argument("--steps", type=int, default=5400, help="of 1/60 s")
    ap.add_argument("--traffic", default="medium")
    ap.add_argument("--json", default="", help="both results, written there")
    args = ap.parse_args(argv)
    parts = args.only.split(",")
    if set(parts) - set(PARTS):
        ap.error(f"--only takes {', '.join(PARTS)}")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a, b = (measure(r, parts, args.routes.split(","), args.seeds.split(","), args.steps, args.traffic) for r in (args.before, args.after))
    if args.json:
        with open(args.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump([a, b], f)
    lines, same = compare(a, b)
    print("\n".join(lines))
    print("the same" if same else "NOT the same")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
