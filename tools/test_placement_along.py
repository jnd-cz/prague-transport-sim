# SPDX-License-Identifier: AGPL-3.0-or-later
"""What stands on the track read along a route on the page (src/placementAlong.js, #32 step 2) against the tools'
reading and against the line files:

    python -P -E tools/test_placement_along.py           # the five lines, both directions
    python -P -E tools/test_placement_along.py 17

data/city.placement.json (tools/city_placement.py, #1025) is read along each line's route and opposite route
(data/lineN.json `route.path`, `.pathBack`):
- **the same as the tools:** the signal records the page reads (each with the way out or in its route takes) are
  tools/city_placement_check.py `walk_signals`'s on the same pieces, in the same order: id, rule and stop line; the
  facing switches' records (#1057) `walk_switches`'s: id and contact;
- **against the line file** (its own direction, printed, as #1026's check): the signals by their stop line within
  3 m and rule, the stops by name and stop point within 3 m (the line's beside its sign, else 6 m past its timetable point), the crossings within 1 m; the second direction's counts.

Skipped where data/city.placement.json is not there (it is published with the batch's rebuild, #757).
"""
import faulthandler
import functools
import http.server
import json
import os
import sys
import threading
import unittest
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves tools/ out)
LINES = ("9", "17", "22", "23", "37")
PLACEMENT = os.path.join(ROOT, "data", "city.placement.json")

RUN = """async ([line, key]) => {
  const { TrackGraph } = await import('/src/trackGraph.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const { PlacementAlong } = await import('/src/placementAlong.js');
  const graph = window.__graph ||= new TrackGraph(await (await fetch('/data/city.graph.json')).json());
  const pl = window.__placement ||= await (await fetch('/data/city.placement.json')).json();
  const data = await (await fetch(`/data/line${line}.json`)).json();
  const along = new PlacementAlong(new GraphRoute(graph, data.route[key]));
  return {
    records: along.signalRecords(pl.signals).map(({ r }) => [r.id, r.rule, r.at]),
    switches: along.switches(pl.switches || []).map((w) => [w.id, w.s, w.contact]),
    signals: along.signals(pl.signals), stops: along.stops(pl.stops), crossings: along.crossings(pl.crossings),
    roads: along.roads(pl.roads).length,
  };
}"""


def read(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def tool_records(pieces, signals):
    """tools/city_placement_check.py walk_signals on the route's pieces (s in the graph's metres: only the order and
    the records are compared)."""
    import city_placement as cp
    import city_placement_check as cpc
    w = cp.Walk.__new__(cp.Walk)
    w.pieces, s = [], 0.0
    for e, d, f, t, _, _ in pieces:
        w.pieces.append((e, d, f, t, s, s + abs(t - f)))
        s += abs(t - f)
    w.starts = [p[4] for p in w.pieces]
    w.on = defaultdict(list)
    for k, p in enumerate(w.pieces):
        w.on[(p[0], p[1])].append(k)
    return [[r["id"], r["rule"], list(r["at"])] for _, _, r in cpc.walk_signals(w, signals)]


def tool_switches(pieces, switches):
    """tools/city_placement_check.py walk_switches on the route's pieces: [id, s, contact's s] (s in the graph's metres,
    as the page's GraphRoute measures them)."""
    import city_placement_check as cpc
    w = walk_of(pieces)
    return [[r["id"], scaled(w, s), scaled(w, cpc.on_walk(w, r["contact"]))] for s, r in cpc.walk_switches(w, switches)]


def scaled(w, s):
    """A walk's s (its piece's s0 plus the edge metres in) as the page's GraphRoute gives it: the metres in scaled by
    the piece's (s1 - s0) / |to - from|, which the file's rounding leaves off 1 (0.04 m on a long piece of line 23)."""
    if s is None:
        return None
    for _, _, f, t, s0, s1 in w.pieces:
        if s0 - 1e-6 <= s <= s0 + abs(t - f) + 1e-6:
            return s0 + (s - s0) * ((s1 - s0) / abs(t - f) if abs(t - f) > 1e-9 else 1.0)
    return s


def walk_of(pieces):
    """The route's pieces as a walk, measured as the page's GraphRoute measures them: by the line file's s0/s1 where
    it has them (|to - from| summed drifts from those by the file's rounding, 0.1 m over line 9's 20 km)."""
    import city_placement as cp
    w = cp.Walk.__new__(cp.Walk)
    w.pieces, s = [], 0.0
    for e, d, f, t, s0, s1 in pieces:
        if s0 is None:
            s0, s1 = s, s + abs(t - f)
        w.pieces.append((e, d, f, t, s0, s1))
        s = s1
    w.starts = [p[4] for p in w.pieces]
    w.on = defaultdict(list)
    for k, p in enumerate(w.pieces):
        w.on[(p[0], p[1])].append(k)
    return w


def pairs(a, b, tol):
    """How many of the sorted numbers a and b pair within tol, nearest first."""
    cand = sorted((abs(x - y), i, j) for i, x in enumerate(a) for j, y in enumerate(b) if abs(x - y) <= tol)
    ua, ub, n = set(), set(), 0
    for _, i, j in cand:
        if i not in ua and j not in ub:
            ua.add(i)
            ub.add(j)
            n += 1
    return n


@unittest.skipUnless(os.path.exists(PLACEMENT), "needs data/city.placement.json (tools/city_placement.py; published with the batch's rebuild)")
class Along(unittest.TestCase):
    def test_the_page_reads_the_tools_records_and_the_line_files_places(self):
        from playwright.sync_api import sync_playwright
        import gpu  # (Chromium on the GPU where it has one, #463)
        lines = [a for a in sys.argv[1:] if a in LINES] or list(LINES)
        pl = read("city.placement.json")
        faulthandler.dump_traceback_later(600, exit=True)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        rows, fails = [], []
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/README.md")
                for line in lines:
                    d = read(f"line{line}.json")
                    got = {k: page.evaluate(RUN, [line, k]) for k in ("path", "pathBack") if d["route"].get(k)}
                    for k, g in got.items():
                        want_sw = tool_switches(d["route"][k], pl.get("switches") or [])
                        got_sw = g["switches"]
                        def off(x, y):
                            return x is None or y is None or x[0] != y[0] or abs(x[1] - y[1]) > 0.01 or (
                                (x[2] is None) != (y[2] is None)) or (x[2] is not None and abs(x[2] - y[2]) > 0.01)
                        bad = [(x, y) for x, y in zip(got_sw + [None], want_sw + [None]) if (x or y) and off(x, y)]
                        if bad:
                            fails.append(f"line {line} {k}: the page's switches differ from the tool's: {len(got_sw)} / "
                                         f"{len(want_sw)}, {len(bad)} apart, first {bad[0]}")
                        want = tool_records(d["route"][k], pl["signals"])
                        if g["records"] != want:
                            i = next((i for i, (x, y) in enumerate(zip(g["records"], want)) if x != y), min(len(want), len(g["records"])))
                            fails.append(f"line {line} {k}: the page's signal records differ from the tool's at {i} of "
                                         f"{len(g['records'])} / {len(want)}: {g['records'][i:i + 1]} / {want[i:i + 1]}")
                    # (a stop's platform as the build measured it, #1058: each stop read has it, its pole by its stop point)
                    if any("band" in st for st in pl["stops"]):
                        for k, g in got.items():
                            bad = [st["name"] for st in g["stops"] if not (len(st.get("band") or ()) == 2 and "lane" in st and "wait" in st)
                                   or ("post" in st and abs(st["post"][0] - st.get("sign", st["s"])) > 2)
                                   or ("shelter" in st and not -40 < st["shelter"][0] - st["s"] < 0)]
                            if bad:
                                fails.append(f"line {line} {k}: stops read without their platform's fields or with them off their stop point: {bad[:5]}")
                    g = got["path"]
                    ls, cs = d["signals"], [x for x in g["signals"]]
                    same_sig = sum(1 for x in ls if any(abs(x["s"] - y["s"]) <= 3 and x.get("rule") == y["rule"] for y in cs))
                    lst = d["stops"]
                    # (the line's stop point: beside its sign, else STOP_AHEAD past the timetable's point, as the city's)
                    same_stop = sum(1 for x in lst if any(x["name"] == y["name"] and abs(x.get("sign", x["s"] + 6.0) - y["s"]) <= 3
                                                          for y in g["stops"]))
                    same_x = pairs(sorted(d["crossings"]), g["crossings"], 1.0)
                    b = got.get("pathBack")
                    rows.append((line, len(ls), len(cs), same_sig, len(lst), len(g["stops"]), same_stop,
                                 len(d["crossings"]), len(g["crossings"]), same_x,
                                 (len(b["signals"]), len(b["stops"]), len(b["crossings"])) if b else None))
                browser.close()
        finally:
            server.shutdown()
            faulthandler.cancel_dump_traceback_later()
        print("\n| line | signals line / city | same (3 m, rule) | stops line / city | same (name, 3 m) | crossings line / city "
              "| same (1 m) | 2nd direction: signals, stops, crossings |")
        print("|---|---|---|---|---|---|---|---|")
        for r in rows:
            print(f"| {r[0]} | {r[1]} / {r[2]} | {r[3]} | {r[4]} / {r[5]} | {r[6]} | {r[7]} / {r[8]} | {r[9]} | "
                  f"{', '.join(map(str, r[10])) if r[10] else '-'} |")
        self.assertEqual(errors, [])
        self.assertEqual(fails, [], "\n".join(fails[:20]))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
