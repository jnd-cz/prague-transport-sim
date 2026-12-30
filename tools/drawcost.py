# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a frame of the city's page costs at a set frame rate, by place, and which layer of the world costs it (#908).

Usage: python -I tools/heavy.py --expect 8m "draw cost" -- python -P -E tools/drawcost.py [--places ref,junction,open]
           [--traffic low,medium] [--cpu 1,2] [--hz 30] [--seconds 20] [--size 1920x1080] [--layers] [--params gfx=noaa]
           [--root DIR] [--browser firefox] [--json FILE]
       python -I tools/drawcost.py --compare BEFORE.json AFTER.json

Each place is a run of the game's first day begun at a stop near 8:00 and driven by the autopilot, seed 1, the detailed
model (tools/bench/drawcost.js). The page's frame is given a clock that moves 1/hz s each time, so every frame holds the
same steps and two checkouts or processor rates draw the same moments; tools/cityframe.py's real clock lets a slowed page
step more in each frame. The figures are the page's own time a frame, to be read against 1000 / hz ms, with the split
into simulation, scene update, matrices, main draw and mirror, the slowest frames and what they held, the collector's
drops, the page's layout and style time and the GPU's.
--layers: at the drive's end the scene is held and each layer of the world taken out in turn: what it costs in matrices,
main draw and mirror, with its draw calls, triangles, meshes and materials.
--root: the checkout whose page is served (main's), with this bench. --compare: two --json files side by side.
--cpu slows the page's processor (Chromium's throttle, its rate nominal: docs/performance.md says which stands for the
N100). Headless on the GPU; Firefox opens a window and has no throttle. It takes no turn among the heavy jobs by itself.
"""
import argparse
import faulthandler
import json
import os
import subprocess
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves it out)
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]
# the city's reference test's place; a large junction under its overhead line; a line in its own track bed among gardens
PLACES = {"ref": ("17", "Palackého náměstí"), "junction": ("22", "Karlovo náměstí"), "open": ("17", "Belárie")}
BENCH = "const b = await import('/tools/bench/drawcost.js');"
READY = "() => window.perfTest && window.cityPage?.ride && !document.getElementById('menu').classList.contains('hidden')"
GROUPS = ["simulation", "scene update", "matrices", "main draw", "mirror", "HUD, sound, rest"]


def one(br, url, place, level, cpu, hz, seconds, size, moving, rounds, chromium):
    """one place, traffic level and processor rate on a page of its own"""
    line, stop = place
    page, errors = br.new_page(viewport={"width": size[0], "height": size[1]}, device_scale_factor=1), []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url, timeout=300000)
    page.wait_for_function(READY, timeout=300000)
    ref = page.evaluate("async (o) => { " + BENCH + " return await b.begin(o); }", {"line": line, "stop": stop, "traffic": level})
    if not ref:
        raise SystemExit(f"no trip of line {line} calls at {stop} in the day's timetable that the graph covers")
    cdp = page.context.new_cdp_session(page) if chromium else None
    if cdp:
        cdp.send("Performance.enable")
        if cpu != 1:
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": cpu})

    def spent():
        return {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]} if cdp else {}

    score = page.evaluate("async () => (await import('/src/perf.js')).cpuScore()")
    m0 = spent()
    r = page.evaluate("async (o) => { " + BENCH + " return await b.drive(o); }", {"hz": hz, "seconds": seconds, "moving": moving})
    m1 = spent()
    n = max(1, r["frames"] + r["waited"] + 2 * hz)
    r["page"] = {k: round((m1[f"{k}Duration"] - m0[f"{k}Duration"]) * 1000 / n, 2) for k in ("Layout", "RecalcStyle", "Script", "Task")} if m1 else None
    if rounds:
        r["layers"] = page.evaluate("async (o) => { " + BENCH + " return await b.layers(o); }", {"rounds": rounds})
    page.close()
    r.update(line=line, stop=stop, trip=ref["id"], cpuScore=score, errors=errors[:3])
    return r


def measure(places=("ref",), traffic=("low",), cpus=(1,), hz=30, seconds=20, size=(1920, 1080), layers=False, params="", root=ROOT,
            browser="chromium", rounds=12, moving=True):
    from playwright.sync_api import sync_playwright
    import gpu
    import serve
    root = os.path.abspath(root)

    class Quiet(serve.NoCache):
        def translate_path(self, path):
            # (the bench is this checkout's whatever page is measured)
            at = path.split("?", 1)[0]
            return os.path.join(ROOT, *at.strip("/").split("/")) if at == "/tools/bench/drawcost.js" else super().translate_path(path)

        def log_message(self, *a):
            pass

    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=root, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/?line=city" + "".join(f"&{q}" for q in params.split("&") if q)
    head = subprocess.run(["git", "-C", root, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    rows = []
    try:
        with sync_playwright() as p:
            if browser == "firefox":
                br, name = gpu.in_english(p.firefox.launch(headless=False)), "Firefox"
            else:
                br, name = gpu.launch(p, args=["--enable-precise-memory-info"])
            for place in places:
                for level in traffic:
                    for cpu in cpus:
                        r = one(br, url, PLACES[place], level, cpu, hz, seconds, size, moving, rounds if layers else 0, browser != "firefox")
                        r.update(place=place, traffic=level, cpu=cpu, size=list(size), commit=head, params=params, browser=name)
                        rows.append(r)
            br.close()
    finally:
        server.shutdown()
    return rows


def label(r):
    return f"{r['place']}, {r['traffic']}, {r['cpu']:g} x"


def table(rows):
    lines = ["| place, traffic, processor | own ms a frame: mean / p50 / p95 / p99 / worst | frames over the budget | without the simulation: mean / p95 / p99 | "
             + " | ".join(GROUPS) + " | GPU main / mirror | calls main / mirror | triangles | collector | score |", "|---" * (len(GROUPS) + 9) + "|"]
    for r in rows:
        o, w, g = r["own"], r["noSim"], r.get("gpu") or {}
        over = next(iter(r["over"].values()))
        gp = " / ".join(str((g.get(k) or {}).get("ms", "-")) for k in ("main", "mirror"))
        lines.append(f"| {label(r)} | {o['mean']} / {o['p50']} / {o['p95']} / {o['p99']} / {o['max']} | {over} of {r['frames']} | {w['mean']} / {w['p95']} / {w['p99']} | "
                     + " | ".join(str(r["groups"][k]["mean"]) for k in GROUPS)
                     + f" | {gp} | {r['calls']} / {r['rearCalls']} | {r['triangles']:,} | {r['gc']['drops']}, {r['gc']['mb']} MB | {r['cpuScore']} |")
    return "\n".join(lines)


def details(rows):
    out = []
    for r in rows:
        out.append(f"\n{label(r)}: line {r['line']} from {r['stop']}, {r['metres']} m driven, {r['size'][0]} x {r['size'][1]}, {r['browser']}, {r['commit']} {r['params']}")
        out.append("  parts, mean / p95 / worst: " + " · ".join(f"{k} {v['mean']} / {v['p95']} / {v['max']}" for k, v in r["parts"].items() if v["max"] >= 0.3))
        if r.get("page"):
            out.append("  the page a frame, the start's too: " + " · ".join(f"{k} {v} ms" for k, v in r["page"].items()))
        for w in r["worst"][:5]:
            out.append(f"  {w['own']} ms at {w['at']} m, over the medians: " + ", ".join(f"{k} {v}" for k, v in w["over"].items())
                       + (f"; made {w['made'][0]} geometries, {w['made'][1]} textures, {w['made'][2]} programs" if any(w["made"]) else "")
                       + (f"; collected {w['gc']} MB" if w["gc"] else "") + ("; " + ", ".join(w["events"]) if w["events"] else ""))
        if r["errors"]:
            out.append(f"  page errors: {r['errors']}")
        if r.get("layers"):
            a = r["layers"]["all"]
            out.append(f"\n  the whole scene: matrices {a['matrices']}, main draw {a['draw']}, mirror {a['mirror']} ms; {a['calls']} and {a['rear']} calls; GPU {a.get('gpu')} ms")
            out.append("| layer | ms: all | matrices | main draw | mirror | calls main / mirror | triangles | GPU ms | nodes / meshes / shown | materials |\n" + "|---" * 10 + "|")
            for k, v in sorted(r["layers"]["layers"].items(), key=lambda q: -(q[1]["matrices"] + q[1]["draw"] + q[1]["mirror"])):
                out.append(f"| {k} | {v['matrices'] + v['draw'] + v['mirror']:.2f} | {v['matrices']} | {v['draw']} | {v['mirror']} | {v['calls']} / {v['rear']} | {v['triangles']:,} | "
                           f"{v.get('gpu')} | {v['nodes']} / {v['meshes']} / {v['shown']} | {v['materials']} |")
    return "\n".join(out)


def compare(a, b):
    """two runs side by side, the rows of the same place, traffic and rate"""
    by = {label(r): r for r in b}
    lines = ["| place, traffic, processor | own p50 | p95 | p99 | worst | without the simulation p50 | p95 | p99 | matrices | main draw | mirror | calls main / mirror |", "|---" * 12 + "|"]
    picks = [("own", k) for k in ("p50", "p95", "p99", "max")] + [("noSim", k) for k in ("p50", "p95", "p99")]
    for r in a:
        s = by.get(label(r))
        if s:
            cells = [f"{r[q][k]} → {s[q][k]}" for q, k in picks] + [f"{r['groups'][k]['mean']} → {s['groups'][k]['mean']}" for k in ("matrices", "main draw", "mirror")]
            lines.append(f"| {label(r)} | " + " | ".join(cells) + f" | {r['calls']} / {r['rearCalls']} → {s['calls']} / {s['rearCalls']} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--places", default="ref", help=f"of {', '.join(PLACES)}")
    ap.add_argument("--traffic", default="low")
    ap.add_argument("--cpu", default="1")
    ap.add_argument("--hz", type=float, default=30)
    ap.add_argument("--seconds", type=float, default=20)
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--layers", action="store_true")
    ap.add_argument("--rounds", type=int, default=12)
    ap.add_argument("--params", default="", help="added to the page's address, e.g. gfx=tramdetail")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--browser", choices=("chromium", "firefox"), default="chromium")
    ap.add_argument("--json", default="")
    ap.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"))
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.compare:
        print(compare(*(json.load(open(f, encoding="utf-8")) for f in args.compare)))
        return
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(args.root, "data", f))]
    if missing:
        sys.exit(f"no data/{missing[0]}: python -I tools/snapshot.py data-fetch")
    faulthandler.dump_traceback_later(3000, exit=True)  # page.evaluate has no time limit
    rows = measure(args.places.split(","), args.traffic.split(","), [float(c) for c in args.cpu.split(",")], args.hz, args.seconds,
                   tuple(int(v) for v in args.size.split("x")), args.layers, args.params, args.root, args.browser, args.rounds)
    faulthandler.cancel_dump_traceback_later()
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(rows, f, indent=1, ensure_ascii=False)
    print(table(rows))
    print(details(rows))
    if any(r["errors"] for r in rows):
        sys.exit(1)


if __name__ == "__main__":
    main()
