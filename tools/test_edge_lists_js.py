# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's lists at `s` from the city graph's edges (src/edgeLists.js, #34) against tools/edge_lists.py's:

    python -P -E tools/test_edge_lists_js.py           # the five lines, both directions
    python -P -E tools/test_edge_lists_js.py 17

On every line's route and opposite route (data/lineN.json `route.path`, `.pathBack`): the posted speeds every 5 m, the
curvature every metre and the bridges and tunnels the page reads are the tool's, the same numbers. The heights
(data/city.heights.json) and the cant (data/city.cant.json) read along the route are measured against the line file's
own (`heights.path` / `.pathBack`, `cant`) and printed: what the city's edges give a direction the line has no list for.
"""
import faulthandler
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import edge_lists as E  # noqa: E402
from game_lines import LINES  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RUN = """async ([line, key, n5, n1, nh, hstep, nc, cstep]) => {
  const L = await import('/src/edgeLists.js');
  const get = async (f) => (window.__city ||= {})[f] ||= await (await fetch(`/data/${f}`)).json();
  const [sp, cv, st, hz, ct] = await Promise.all(['city.speeds.json', 'city.curvature.json', 'city.structures.json',
    'city.heights.json', 'city.cant.json'].map(get));
  const data = await (await fetch(`/data/line${line}.json`)).json();
  const P = data.route[key];
  const h = L.samples(P, hz.z, hz.step, nh, hstep);
  const c = L.samples(P, ct.cant, ct.step, nc, cstep, true);
  return { speeds: L.speeds(P, sp.runs, n5, 5), curvature: L.curvature(P, cv.curvature, n1),
    bridges: L.intervals(P, st.bridges, 8), tunnels: L.intervals(P, st.tunnels, 3),
    heights: h.map((v) => v === null ? null : v / 1000), cant: c.map((v) => v === null ? null : v * ct.unit) };
}"""


def read(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def stats(a, b):
    """(n, max |a-b|, p95 |a-b|) over the samples both have."""
    d = sorted(abs(x - y) for x, y in zip(a, b) if x is not None and y is not None)
    if not d:
        return 0, 0.0, 0.0
    return len(d), d[-1], d[int(0.95 * (len(d) - 1))]


def main():
    lines = [a for a in sys.argv[1:] if a in LINES] or list(LINES)
    sp, cv, st = read("city.speeds.json"), read("city.curvature.json"), read("city.structures.json")
    faulthandler.dump_traceback_later(600, exit=True)
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails, rows = [], []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/README.md")
            for line in lines:
                d = read(f"line{line}.json")
                H, C = d["heights"], d["cant"]
                for key in ("path", "pathBack"):
                    P = d["route"].get(key)
                    if not P:
                        continue
                    length = P[-1][5]
                    n5, n1 = int(length // 5) + 1, int(length) + 1
                    own_h = H.get(key) or []
                    own_c = C["c"] if key == "path" else []
                    got = page.evaluate(RUN, [line, key, n5, n1, len(own_h) or int(length // H["step"]) + 1, H["step"],
                                              len(own_c) or int(length // C["step"]) + 1, C["step"]])
                    want = {"speeds": E.speeds(P, sp["runs"], n5), "curvature": E.curvature(P, cv["curvature"], n1),
                            "bridges": E.intervals(P, st["bridges"], 8), "tunnels": E.intervals(P, st["tunnels"], 3)}
                    for k, w in want.items():
                        g = got[k]
                        if k in ("bridges", "tunnels"):
                            bad = len(g) != len(w) or any(abs(x - y) > 0.051 for a, b in zip(g, w) for x, y in zip(a, b))
                        else:
                            bad = g != w
                        if bad:
                            diff = next((i for i, (x, y) in enumerate(zip(g, w)) if x != y), None)
                            fails.append(f"line {line} {key} {k}: the page's differs from the tool's (first at {diff}: "
                                         f"{g[diff] if diff is not None else len(g)} / {w[diff] if diff is not None else len(w)})")
                    hz = stats(got["heights"], own_h) if own_h else (0, 0, 0)
                    cz = stats(got["cant"], [v * C["unit"] for v in own_c]) if own_c else (0, 0, 0)
                    rows.append((line, key, len(want["speeds"]), len(want["curvature"]), len(want["bridges"]),
                                 len(want["tunnels"]), hz, cz))
            browser.close()
    finally:
        server.shutdown()
        faulthandler.cancel_dump_traceback_later()
    print("| line | route | speeds (5 m) | curvature (1 m) | bridges | tunnels | heights vs the line's: n, max, p95 (m) "
          "| cant vs the line's: n, max, p95 (m) |")
    print("|---|---|---|---|---|---|---|---|")
    for line, key, n5, n1, nb, nt, hz, cz in rows:
        print(f"| {line} | {key} | {n5} | {n1} | {nb} | {nt} | {hz[0]}, {hz[1]:.3f}, {hz[2]:.3f} | "
              f"{cz[0]}, {cz[1]:.4f}, {cz[2]:.4f} |")
    if errors:
        fails.append(f"page errors: {errors[:3]}")
    if fails:
        print("\n".join(fails[:40]))
        sys.exit(f"edge lists: {len(fails)} failing")
    print(f"edge lists: lines {', '.join(lines)}, both directions: the page's speeds, curvature, bridges and tunnels are "
          "tools/edge_lists.py's: pass")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    main()
