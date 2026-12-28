# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the city page's time and garbage go (#1284): Chromium's CPU profiler and its sampling heap profiler (counting
the objects collected too), each over a window of a city ride, headless on the GPU, the heap read precisely.

Usage: python -I tools/heavy.py --shared 3,2 --expect 3m "city profile" -- python -P -E tools/city_profile.py
           [--mode drive|fast] [--trams 0] [--seconds 12] [--heap 60] [--pauses 120] [--root DIR] [--json FILE] [--top 30]
       python -I tools/city_profile.py --compare BEFORE.json AFTER.json

drive: the city's reference drive (src/perfTest.js CityPerfTest: line 17's trip from Palackého náměstí, the autopilot,
the detailed model, the timetable's trams), from 5 s after its departure. fast: the same trip begun 15 min before its
departure, the wait skipped (src/skipWait.js: the clock 20 times its pace, the steps within 10 ms a frame), measured
while the skip runs. --trams 0: without the timetable's trams. --root: the checkout whose page is served (main's, to
compare a branch's change against it with this tool). Prints, for each window: the frames' intervals, the game clock's
pace, the frame's named parts (src/perf.js FrameParts, read at each frame's start), and the time or MB a second by
module, by the call under the frame's callback and by function (with the calls above it); the CPU profile's garbage
collector. The allocations also by layer (LAYERS: the walkers, the timetable's trams, the desk, the tiles and so on),
in kB a frame and, for what runs in the simulation's steps, kB a step (#1495: the frame rate moves the first alone).
--heap: the heap window's length where it should differ from the CPU's (tiles come and go over a minute, not seconds).
--pauses N: first N s with no profiler on, the collector's pauses read from Chromium's trace (young and full
collections, each one's stop of the page). --json writes it all; --compare prints two such files side by side. It takes no turn among the heavy jobs
by itself: run it through tools/heavy.py. The numbers move with the machine's load; compare runs made back to back.
"""
import argparse
import collections
import json
import os
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WATCH = """async () => {
  // (each frame's interval, and its named parts as the frame recorder held them at the next frame's start)
  const { frameParts: P } = await import('/src/perf.js');
  const W = window.__w = { t: [], parts: new Map(), frames: 0 };
  const drop = P.drop.bind(P);
  P.drop = () => { if (P.ms.size) { W.frames++; for (const [k, v] of P.ms) W.parts.set(k, (W.parts.get(k) || 0) + v); } drop(); };
  const loop = (t) => { W.t.push(t); requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
}"""
MARK = """() => { const W = window.__w, g = window.cityPage.ride.game;
  W.t.length = 0; W.parts.clear(); W.frames = 0; W.clock = g.clock; W.t0 = performance.now(); W.s = window.cityPage.ride.ride.s; }"""
READ = """() => {
  // (what the scene holds at the window's end: its meshes shown, the game's clock)
  const scene = () => { let root = window.world, n = 0; while (root.parent) root = root.parent;
    root.traverseVisible((o) => { if (o.isMesh) n++; });
    const c = window.cityPage.ride.game.clock;
    return { meshes: n, clock: `${Math.floor(c / 3600)}:${String(Math.floor(c % 3600 / 60)).padStart(2, '0')}` }; };
  const W = window.__w, g = window.cityPage.ride.game, d = [];
  for (let i = 1; i < W.t.length; i++) d.push(W.t[i] - W.t[i - 1]);
  d.sort((a, b) => a - b);
  const secs = (performance.now() - W.t0) / 1000, q = (p) => d.length ? +d[Math.min(d.length - 1, Math.floor(d.length * p))].toFixed(1) : null;
  return { secs, frames: d.length, fps: +(d.length / secs).toFixed(1), p50: q(0.5), p90: q(0.9), p99: q(0.99), max: d.length ? +d[d.length - 1].toFixed(1) : null,
    pace: +((g.clock - W.clock) / secs).toFixed(2), drove: +(window.cityPage.ride.ride.s - W.s).toFixed(0),
    parts: Object.fromEntries([...W.parts].sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, +(v / Math.max(1, W.frames)).toFixed(2)])),
    trams: window.cityPage.ride.game.trams?.near?.size ?? 0, ...scene() }; }"""
# the reference trip of the city's performance test, and the time 15 min before its departure
REFERENCE = """async () => {
  const { cityReference } = await import('/src/perfTest.js');
  const ctx = await window.perfTest.page.day();
  const r = cityReference(ctx.day, new Set(ctx.routes.routes.filter((x) => x.status === 'covered').map((x) => x.shape)));
  return r && { id: r.id, si: r.si, at: r.at };
}"""


def name(cf):
    """a call frame's name: function (file:line), and its file"""
    f = cf.get("functionName") or "(anonymous)"
    u = os.path.basename((cf.get("url") or "").split("?")[0]) or "(native)"
    return f"{f} ({u}:{cf.get('lineNumber', -1) + 1})", u


def entry_of(stack):
    """the call right under the page's frame callback (src/cityDrive.js `frame`), root first"""
    for i, c in enumerate(stack):
        if c.get("functionName") == "frame" and i + 1 < len(stack):
            return name(stack[i + 1])[0]
    return "(outside a frame)"


# The layers of the page's garbage, (layer, [(function, file)]): a stack belongs to the first row that has one of its
# calls, wherever it stands in the stack; None matches any function or file. The order says what is inside what: the
# walkers' step is within the cars', the trams' step reads the traffic's boxes and keeps their bytes.
LAYERS = [
    ("three.js: the draws", [("WebGLRenderer.render", None), ("updateMatrixWorld", None)]),
    ("timetable's trams: step", [("step", "cityTrams.js")]),
    ("timetable's trams: pose", [("pose", "cityTrams.js")]),
    ("walkers: step", [("_updateWalkers", "traffic.js")]),
    ("cars: step", [("step", "cityTraffic.js")]),
    ("walkers, passengers: drawn", [(None, "people.js"), (None, "mintPeople.js"), (None, "runCrowd.js"), (None, "passengerView.js")]),
    ("cars: drawn", [("draw", "cityTraffic.js"), (None, "trafficView.js"), (None, "cars.js")]),
    # (the step is src/cityStep.js, its events done by the page's `hear`; stepJunctions and stepOnce: a root before #37's stage 2)
    ("junctions: step", [("_junctions", "cityStep.js"), ("look", "cityDrive.js"), ("stepJunctions", None)]),
    ("our tram: step", [(None, "cityStep.js"), ("hear", "cityDrive.js"), ("stepOnce", None)]),
    ("desk, chips, minimap", [(None, "hud.js"), (None, "panel.js"), (None, "touch.js"), ("showRoute", None), ("text", "cityDrive.js"), (None, "chips.js")]),
    ("our tram: pose", [("pose", "cityDrive.js"), (None, "cabframe.js"), (None, "cameras.js")]),
    ("sound", [(None, "audio.js")]),
    ("tiles", [(None, f) for f in ("groundFile.js", "groundDraw.js", "tileObjects.js", "tileNetwork.js", "networkFeed.js", "tileOverhead.js",
                                   "features.js", "streets.js", "furniture.js", "platforms.js", "worldMesh.js", "railStrip.js", "cityLandmarks.js",
                                   "farGround.js", "footways.js", "roadHeights.js")]),
    ("the measuring", [(None, "perf.js"), (None, "perfTest.js"), (None, "perfStrip.js")]),
    ("the frame's rest", [("frame", "cityDrive.js")]),
]
STEPS = ("timetable's trams: step", "walkers: step", "cars: step", "junctions: step", "our tram: step")  # (run 60 times a second)


def layer_of(stack):
    """the layer a stack's bytes belong to (LAYERS)"""
    has = {(c.get("functionName") or "", name(c)[1]) for c in stack}
    for layer, rules in LAYERS:
        if any((f is None or f == fn) and (m is None or m == mod) for f, m in rules for fn, mod in has):
            return layer
    return "outside a frame"


def by_layer(items, window):
    """{layer: {mb_s, kb_frame, kb_step (steps only)}} of a heap window: its MB, its frames, its game seconds at 60 steps"""
    mb = collections.Counter()
    for stack, amt in items:
        mb[layer_of(stack)] += amt
    steps = 60 * window["pace"] * window["secs"]
    out = {}
    for layer, v in mb.most_common():
        out[layer] = {"mb_s": round(v / window["secs"], 3), "kb_frame": round(1000 * v / max(1, window["frames"]), 2)}
        if layer in STEPS and steps > 0:
            out[layer]["kb_step"] = round(1000 * v / steps, 2)
    return out


def layer_sites(items, window, top=8):
    """{layer: {function: MB a second}}: the largest of each layer, a native one with the page's function that called it"""
    by = {}
    for stack, amt in items:
        site, mod = name(stack[-1])
        if mod == "(native)":
            site += " < " + next((name(c)[0] for c in reversed(stack) if name(c)[1] != "(native)"), "")
        by.setdefault(layer_of(stack), collections.Counter())[site] += amt
    return {k: {s: round(v / window["secs"], 3) for s, v in c.most_common(top)} for k, c in by.items()}


def pauses(events, secs):
    """the collector's stops of the page in a trace's events, by kind: how many, ms in all, a second, the longest, and
    how many over 5 ms. MinorGC: the young generation's; MajorGC: a full collection's last stop. The page's process is
    the one that collected most (the browser's own pages and workers have theirs)"""
    of = {}
    for e in events:
        if e.get("name") in ("MinorGC", "MajorGC") and e.get("ph") == "X":
            of.setdefault((e.get("pid"), e.get("tid")), []).append((e["name"], e.get("dur", 0) / 1000))
    mine = max(of.values(), key=lambda v: sum(ms for _, ms in v), default=[])
    out = {"secs": round(secs, 1)}
    for kind, label in (("MinorGC", "young"), ("MajorGC", "full")):
        ms = sorted(d for k, d in mine if k == kind)
        out[label] = {"n": len(ms), "ms": round(sum(ms), 1), "ms_s": round(sum(ms) / secs, 2),
                      "p50": round(ms[len(ms) // 2], 2) if ms else None, "max": round(ms[-1], 2) if ms else None, "over5": sum(d > 5 for d in ms)}
    return out


def fold(items, secs):
    """[(stack root first, amount)] -> per second: total, by module, by the call under the frame, by function with the
    calls above it"""
    by_site, by_mod, by_entry, chains = collections.Counter(), collections.Counter(), collections.Counter(), {}
    total = 0
    for stack, amt in items:
        total += amt
        site, mod = name(stack[-1])
        by_site[site] += amt
        by_mod[mod] += amt
        by_entry[entry_of(stack)] += amt
        names = [name(c)[0] for c in stack if c.get("functionName") != "(root)"]
        chains.setdefault(site, collections.Counter())[" < ".join(reversed(names[-5:-1]))] += amt
    k = 1 / secs
    return {"total": total * k, "modules": {m: v * k for m, v in by_mod.most_common()}, "entries": {m: v * k for m, v in by_entry.most_common()},
            "sites": {m: v * k for m, v in by_site.most_common(120)},
            "chains": {m: {c: v * k for c, v in chains[m].most_common(2)} for m, _ in by_site.most_common(120)}}


def cpu_items(prof):
    """a CPU profile's samples as [(stack root first, ms of self time)]"""
    nodes = {n["id"]: n for n in prof["nodes"]}
    parent = {c: n["id"] for n in prof["nodes"] for c in n.get("children", [])}
    own = collections.Counter()
    for sid, dt in zip(prof["samples"], prof["timeDeltas"]):
        own[sid] += dt / 1000
    items = []
    for nid, ms in own.items():
        st, x = [], nid
        while x is not None:
            st.append(nodes[x]["callFrame"])
            x = parent.get(x)
        items.append((list(reversed(st)), ms))
    return items


def heap_items(prof):
    """a sampling heap profile as [(stack root first, MB)]"""
    items, todo = [], [(prof["head"], [])]
    while todo:
        node, stack = todo.pop()
        here = stack + [node["callFrame"]]
        if node.get("selfSize"):
            items.append((here, node["selfSize"] / 1e6))
        todo.extend((c, here) for c in node.get("children", []))
    return items


def show(out, top):
    """the profile as text"""
    lines = []
    if out.get("pauses"):
        w = out["pauses"]["window"]
        lines.append(f"no profiler, {w['secs']:.0f} s: {w['frames']} frames ({w['fps']} fps), interval p50 {w['p50']} p99 {w['p99']} longest {w['max']} ms; drove {w['drove']} m")
        for label in ("young", "full"):
            q = out["pauses"][label]
            lines.append(f"  {label} collections: {q['n']}, {q['ms']} ms in all, {q['ms_s']} ms a second, half under {q['p50']} ms, the longest {q['max']} ms, {q['over5']} over 5 ms")
    for label, w in zip(("CPU window", "heap window"), out["windows"]):
        lines.append(f"{label}: {w['secs']:.1f} s, {w['frames']} frames ({w['fps']} fps), interval p50 {w['p50']} p90 {w['p90']} p99 {w['p99']} "
                     f"longest {w['max']} ms; the clock's pace {w['pace']} (×), at {w.get('clock')}; drove {w['drove']} m; trams near {w['trams']}; "
                     f"{w.get('meshes')} meshes shown")
        lines.append(f"  parts ms a frame: {' · '.join(f'{k} {v}' for k, v in w['parts'].items())}")
    for key, title, unit in (("cpu", "CPU (ms a second of self time)", "ms a second"), ("heap", "allocations (MB a second)", "MB a second")):
        f = out[key]
        lines += ["", f"{title}:", f"  in all {f['total']:.1f} {unit}", "  by module:"]
        lines += [f"    {v:8.2f}  {m}" for m, v in list(f["modules"].items())[:12]]
        lines.append("  by the call under the frame's callback:")
        lines += [f"    {v:8.2f}  {m}" for m, v in list(f["entries"].items())[:14]]
        lines.append(f"  by function (the {top} largest), with the calls above it:")
        for m, v in list(f["sites"].items())[:top]:
            lines.append(f"    {v:8.2f}  {m}")
            lines += [f"               {cv:6.2f}  < {c}" for c, cv in f["chains"].get(m, {}).items()]
    if out.get("layers"):
        lines += ["", "allocations by layer:", "      MB/s  kB a frame  kB a step"]
        for k, v in out["layers"].items():
            lines.append(f"  {v['mb_s']:8.2f}  {v['kb_frame']:10.1f}  {v.get('kb_step', ''):>9}  {k}")
            lines += [f"{mb:>39.2f}  {site}" for site, mb in out.get("layer_sites", {}).get(k, {}).items() if mb >= 0.05]
    return "\n".join(lines)


def compare(a, b, top=25):
    """two profiles side by side: the windows, then each table's largest rows of either, before → after"""
    lines = [f"before {a.get('label', '')} | after {b.get('label', '')}"]
    for i, label in enumerate(("CPU window", "heap window")):
        wa, wb = a["windows"][i], b["windows"][i]
        lines.append(f"{label}: fps {wa['fps']} → {wb['fps']}, interval p50 {wa['p50']} → {wb['p50']}, p90 {wa['p90']} → {wb['p90']}, "
                     f"pace ×{wa['pace']} → ×{wb['pace']}, trams near {wa['trams']} → {wb['trams']}, at {wa.get('clock')} → {wb.get('clock')}, "
                     f"meshes shown {wa.get('meshes')} → {wb.get('meshes')}")
        parts = sorted(set(wa["parts"]) | set(wb["parts"]), key=lambda k: -max(wa["parts"].get(k, 0), wb["parts"].get(k, 0)))[:8]
        lines.append("  parts ms a frame: " + " · ".join(f"{k} {wa['parts'].get(k, 0)} → {wb['parts'].get(k, 0)}" for k in parts))
    for key, title in (("cpu", "CPU ms a second"), ("heap", "MB a second")):
        fa, fb = a[key], b[key]
        lines += ["", f"{title}: in all {fa['total']:.1f} → {fb['total']:.1f}"]
        for table, n in (("modules", 8), ("entries", 8), ("sites", top)):
            rows = sorted(set(fa[table]) | set(fb[table]), key=lambda k: -max(fa[table].get(k, 0), fb[table].get(k, 0)))[:n]
            lines.append(f"  by {'module' if table == 'modules' else 'the call under the frame' if table == 'entries' else 'function'}:")
            lines += [f"    {fa[table].get(k, 0):8.2f} → {fb[table].get(k, 0):8.2f}  {k}" for k in rows]
    if a.get("layers") and b.get("layers"):
        la, lb = a["layers"], b["layers"]
        lines += ["", "by layer: MB a second, kB a frame, kB a step"]
        for k in sorted(set(la) | set(lb), key=lambda k: -max(la.get(k, {}).get("mb_s", 0), lb.get(k, {}).get("mb_s", 0))):
            va, vb = la.get(k, {}), lb.get(k, {})
            step = f"  {va.get('kb_step', 0):7.1f} → {vb.get('kb_step', 0):7.1f}" if "kb_step" in va or "kb_step" in vb else " " * 19
            lines.append(f"    {va.get('mb_s', 0):7.2f} → {vb.get('mb_s', 0):7.2f}  {va.get('kb_frame', 0):7.1f} → {vb.get('kb_frame', 0):7.1f}{step}  {k}")
    if a.get("pauses") and b.get("pauses"):
        lines += ["", "the collector's stops with no profiler: number, ms a second, longest ms, over 5 ms"]
        for k in ("young", "full"):
            pa, pb = a["pauses"][k], b["pauses"][k]
            lines.append(f"    {k}: {pa['n']} → {pb['n']}, {pa['ms_s']} → {pb['ms_s']}, {pa['max']} → {pb['max']}, {pa['over5']} → {pb['over5']}")
    return "\n".join(lines)


def measure(args):
    from playwright.sync_api import sync_playwright
    sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves it out)
    import gpu
    import menu_ui
    import serve
    root = os.path.abspath(args.root)

    class Quiet(serve.NoCache):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=root, **k)

        def log_message(self, *a):
            pass

    server = serve.Server(("127.0.0.1", 0), Quiet)
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/?line=city"
    tail = "&trams=0" if args.trams == "0" else ""
    out = {"mode": args.mode, "trams": args.trams, "root": root, "label": f"{args.mode}, trams {'off' if args.trams == '0' else 'on'}"}
    errors = []
    try:
        with sync_playwright() as p:
            browser, out["gpu"] = gpu.launch(p, args=["--enable-precise-memory-info"])
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            # (the performance test's minute as long as all the windows: past it the ride is built again)
            page.add_init_script(f"window.perfTestMs = {int(1000 * (args.pauses + args.seconds + (args.heap or args.seconds) + 60))}")
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url, timeout=300000)
            page.wait_for_function("() => window.perfTest && window.cityPage?.ride && !document.getElementById('menu').classList.contains('hidden')",
                                   timeout=300000)
            if args.mode == "drive":
                page.evaluate(f"() => {{ const P = window.perfTest.page, b = P.begin; P.begin = (u, o) => b(u + '{tail}', o); }}")
                menu_ui.click(page, "#btnPerfTest")
                page.wait_for_function("() => window.perfTest.test?.phase === 'run'", timeout=300000)
                page.wait_for_timeout(5000)
            else:
                ref = page.evaluate(REFERENCE)
                at = ref["at"] - 900
                hm = f"{int(at // 3600):02d}:{int(at % 3600 // 60):02d}"
                page.evaluate("document.getElementById('optModel').value = 't3h'; window.runSeed = 1")
                page.evaluate(f"() => window.cityPage.begin('?trip={ref['id']}&stop={ref['si']}&time={hm}&obstacles=off{tail}').then(() => null)")
                page.wait_for_function(f"() => window.cityPage.ride?.url?.includes('{ref['id']}') && document.getElementById('menu').classList.contains('hidden')",
                                       timeout=300000)
                page.wait_for_timeout(4000)  # (the ride's start: its tiles and trams)
                page.evaluate("() => window.cityPage.ride.skip()")
                page.wait_for_timeout(2000)
                out["ref"] = {**ref, "time": hm}
            page.evaluate(WATCH)
            page.wait_for_timeout(500)
            if args.pauses:
                page.evaluate(MARK)
                browser.start_tracing(page=page, categories=["devtools.timeline", "v8", "disabled-by-default-v8.gc"])
                page.wait_for_timeout(args.pauses * 1000)
                w0 = page.evaluate(READ)
                out["pauses"] = {**pauses(json.loads(browser.stop_tracing())["traceEvents"], w0["secs"]), "window": w0}
            cdp = page.context.new_cdp_session(page)
            cdp.send("Profiler.enable")
            cdp.send("Profiler.setSamplingInterval", {"interval": 200})
            page.evaluate(MARK)
            cdp.send("Profiler.start")
            page.wait_for_timeout(args.seconds * 1000)
            cprof = cdp.send("Profiler.stop")["profile"]
            w1 = page.evaluate(READ)
            cdp.send("HeapProfiler.enable")
            page.evaluate(MARK)
            cdp.send("HeapProfiler.startSampling", {"samplingInterval": 16384, "includeObjectsCollectedByMajorGC": True,
                                                    "includeObjectsCollectedByMinorGC": True})
            page.wait_for_timeout((args.heap or args.seconds) * 1000)
            hprof = cdp.send("HeapProfiler.stopSampling")["profile"]
            w2 = page.evaluate(READ)
            browser.close()
    finally:
        server.shutdown()
    items = heap_items(hprof)
    out.update(errors=errors[:3], windows=[w1, w2], cpu=fold(cpu_items(cprof), w1["secs"]), heap=fold(items, w2["secs"]), layers=by_layer(items, w2),
               layer_sites=layer_sites(items, w2))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--mode", choices=("drive", "fast"), default="drive")
    ap.add_argument("--trams", choices=("0", "1"), default="1")
    ap.add_argument("--seconds", type=float, default=12)
    ap.add_argument("--heap", type=float, default=0, help="the heap window's seconds, --seconds without")
    ap.add_argument("--pauses", type=float, default=0, help="seconds with no profiler first, the collector's pauses from a trace")
    ap.add_argument("--root", default=ROOT, help="the checkout whose page is served")
    ap.add_argument("--json", default="")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"))
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.compare:
        a, b = (json.load(open(f, encoding="utf-8")) for f in args.compare)
        print(compare(a, b, args.top))
        return 0
    out = measure(args)
    print(f"{out['gpu']}; {out['label']} {out.get('ref', '')}; served from {out['root']}; page errors {out['errors']}")
    print(show(out, args.top))
    if args.json:
        with open(args.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=1)
    return 1 if out["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
