# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game on the city's lists (src/cityLists.js, #32 step 2), as src/lineFiles.js applies them, on each line:

    python -P -E tools/test_city_lists.py           # the five lines
    python -P -E tools/test_city_lists.py 17

- every line signal is the city's (its stop line within MATCH m, or one junction's placed apart within JUNCTION m)
  or listed as the line's alone, and keeps its index, to which the network binds the car lanes
  (data/lineN.network.json `lights`); each the city moved over MATCH m or gave another rule is listed as moved;
- no line signal is left beside a city signal in use within JUNCTION m, nothing between: the tram would meet one
  junction's signal twice, each on its own cycle;
- one left where the city drops a signal for the maintainer's answer on its approach takes that answer's head, within
  ANSWERED m, live;
- every signal the network binds is there and not dropped; the city's alone come after the line's;
- every line stop but a terminus (where the route's pieces may stop short of it) is the city's, its platform's ends
  round its stop point; every signal's head is a stop.

Prints each line's signals the line has alone and the city has alone (the PR's list, against #1026's cases).
Skipped where data/city.placement.json is not there (it is published with the batch's rebuild, #757).
"""
import faulthandler
import functools
import http.server
import os
import sys
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves tools/ out)
from game_lines import LINES  # noqa: E402
PLACEMENT = os.path.join(ROOT, "data", "city.placement.json")

RUN = """async (line) => {
  const { TrackGraph } = await import('/src/trackGraph.js');
  const { RouteFile, lineRoutes } = await import('/src/routeFile.js');
  const { applyCityLists, MATCH, JUNCTION, ANSWERED } = await import('/src/cityLists.js');
  const get = async (f) => (await fetch(f)).json();
  const graph = window.__graph ||= new TrackGraph(await get('/data/city.graph.json'));
  const routes = window.__routes ||= await get('/data/city.routes.json');
  const pl = window.__placement ||= await get('/data/city.placement.json');
  const data = await get(`/data/line${line}.json`);
  data.line = String(data.line);
  data.trackGraph = graph;
  data.routeFile = new RouteFile(routes, graph);
  data.trackRoutes = lineRoutes(data.routeFile, data);
  const before = JSON.parse(JSON.stringify({ signals: data.signals, stops: data.stops }));
  const out = applyCityLists(data, pl);
  const net = await get(`/data/line${line}.network.json`);
  return { MATCH, JUNCTION, ANSWERED, before, out, signals: data.signals, stops: data.stops, bound: [...new Set(net.lights.map((L) => L.sig))] };
}"""


@unittest.skipUnless(os.path.exists(PLACEMENT), "needs data/city.placement.json (tools/city_placement.py; published with the batch's rebuild)")
class CityLists(unittest.TestCase):
    def test_every_line_signal_and_stop_holds_on_the_citys_lists(self):
        from playwright.sync_api import sync_playwright
        import gpu  # (Chromium on the GPU where it has one, #463)
        import serve
        lines = [a for a in sys.argv[1:] if a in LINES] or list(LINES)
        faulthandler.dump_traceback_later(600, exit=True)
        server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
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
                    g = page.evaluate(RUN, line)
                    fails += check(line, g)
                    rows.append((line, g))
                browser.close()
        finally:
            server.shutdown()
            faulthandler.cancel_dump_traceback_later()
        print("\n| line | signals: the city's / the line's | moved or another rule (s, rule → s, rule) | the line's alone (s, rule) "
              "| the city's alone (s, rule, id) | stops | crossings line → city |")
        print("|---|---|---|---|---|---|---|")
        for line, g in rows:
            o = g["out"]
            lo = ", ".join(f"{x['s']} {x['rule']}" for x in o["signals"]["lineOnly"]) or "none"
            co = ", ".join(f"{x['s']} {x['rule']} {x['id']}" for x in o["signals"]["cityOnly"]) or "none"
            so = f" ({', '.join(o['stops']['lineOnly'])} the line's)" if o["stops"]["lineOnly"] else ""
            mv = ", ".join(f"{x['s']} {x['rule']} → {x['to']} {x['as']}" for x in o["signals"]["moved"]) or "none"
            print(f"| {line} | {o['signals']['matched']} / {len(g['before']['signals'])} | {mv} | {lo} | {co} | "
                  f"{o['stops']['matched']} / {len(g['before']['stops'])}{so} | {o['crossings']['line']} → {o['crossings']['city']} |")
        self.assertEqual(errors, [])
        self.assertEqual(fails, [], "\n".join(fails[:20]))


def check(line, g):
    """What does not hold of one line's lists, as text."""
    fails, o, m = [], g["out"], g["MATCH"]
    old, new = g["before"]["signals"], g["signals"]
    if o["signals"]["matched"] + len(o["signals"]["lineOnly"]) != len(old):
        fails.append(f"line {line}: {o['signals']['matched']} signals the city's and {len(o['signals']['lineOnly'])} "
                     f"the line's alone, of {len(old)}")
    if len(new) != len(old) + len(o["signals"]["cityOnly"]):
        fails.append(f"line {line}: {len(new)} signals after, {len(old)} the line's and {len(o['signals']['cityOnly'])} the city's alone")
    moved, answered = {x["i"] for x in o["signals"]["moved"]}, set(o["signals"]["answered"])
    for i, (a, b) in enumerate(zip(old, new)):
        if (abs(a["s"] - b["s"]) > m or a.get("rule") != b.get("rule")) and i not in moved:
            fails.append(f"line {line} signal {i}: s {a['s']:.1f} {a.get('rule')} became s {b['s']:.1f} {b.get('rule')}, not listed")
        # (one left by an answer's dropped signals takes the answer's head: #1234)
        if i in answered and (b.get("drop") or b.get("rule") != "placedHead" or abs(b["s"] - a["s"]) > g["ANSWERED"]):
            fails.append(f"line {line} signal {i}: s {a['s']:.1f} answered by s {b['s']:.1f}, {b.get('rule')}, drop {b.get('drop')}")
        elif abs(a["s"] - b["s"]) > g["JUNCTION"] and i not in answered:
            fails.append(f"line {line} signal {i}: s {a['s']:.1f} moved to {b['s']:.1f}")
    ss = sorted(x["s"] for x in new)
    for x in o["signals"]["lineOnly"]:
        for c in o["signals"]["cityOnly"]:
            if new[c["i"]].get("drop"):    # (none the tram meets: an answer's dropped OSM signal by one no head took)
                continue
            if abs(x["s"] - c["s"]) <= g["JUNCTION"] and not any(min(x["s"], c["s"]) + 0.5 < s < max(x["s"], c["s"]) - 0.5 for s in ss):
                fails.append(f"line {line}: the line's signal at s {x['s']} beside the city's at {c['s']}")
    if any(x["i"] < len(old) for x in o["signals"]["cityOnly"]):
        fails.append(f"line {line}: a signal the city has alone took a line signal's index")
    for i in g["bound"]:
        if i >= len(old):
            fails.append(f"line {line}: the network binds signal {i}, the line has {len(old)}")
        elif new[i].get("drop"):    # (the page then has no such signal: src/traffic.js _loadSignals)
            fails.append(f"line {line}: the network binds signal {i}, which the city drops ({new[i].get('rule')})")
    stops = g["stops"]
    ends = {stops[0]["name"], stops[-1]["name"]}
    if [n for n in o["stops"]["lineOnly"] if n not in ends]:
        fails.append(f"line {line}: stops not the city's, not a terminus: {o['stops']['lineOnly']}")
    for st in stops:
        if "p0" in st and not st["p0"] - 1 <= st["sign"] <= st["p1"] + 1:
            fails.append(f"line {line} {st['name']}: stop point {st['sign']:.1f} off its platform {st['p0']:.1f}-{st['p1']:.1f}")
    for i, s in enumerate(new):
        if s.get("head") is not None and not 0 <= s["head"] < len(stops):
            fails.append(f"line {line} signal {i}: head {s['head']}, {len(stops)} stops")
    return fails


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
