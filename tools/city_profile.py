# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the city page's time and garbage go (#1284): Chromium's CPU profiler and its sampling heap profiler (counting
the objects collected too), each over a window of a city ride, headless on the GPU, the heap read precisely.

Usage: python -I tools/heavy.py --shared 3,2 --expect 3m "city profile" -- python -P -E tools/city_profile.py
           [--mode drive|fast] [--trams 0] [--seconds 12] [--root DIR] [--json FILE] [--top 30]
       python -I tools/city_profile.py --compare BEFORE.json AFTER.json

drive: the city's reference drive (src/perfTest.js CityPerfTest: line 17's trip from Palackého náměstí, the autopilot,
the detailed model, the timetable's trams), from 5 s after its departure. fast: the same trip begun 15 min before its
departure, the wait skipped (src/skipWait.js: the clock 20 times its pace, the steps within 10 ms a frame), measured
while the skip runs. --trams 0: without the timetable's trams. --root: the checkout whose page is served (main's, to
compare a branch's change against it with this tool). Prints, for each window: the frames' intervals, the game clock's
pace, the frame's named parts (src/perf.js FrameParts, read at each frame's start), and the time or MB a second by
module, by the call under the frame's callback and by function (with the calls above it); the CPU profile's garbage
collector. --json writes it all; --compare prints two such files side by side. It takes no turn among the heavy jobs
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
  // (what the scene holds at the window's end: its meshes shown, the last draw's calls, the game's clock)
  const scene = () => { let root = window.world, n = 0; while (root.parent) root = root.parent;
    root.traverseVisible((o) => { if (o.isMesh) n++; });
    const c = window.cityPage.ride.game.clock;
    return { meshes: n, calls: window.renderer.info.render.calls, clock: `${Math.floor(c / 3600)}:${String(Math.floor(c % 3600 / 60)).padStart(2, '0')}` }; };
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
    for label, w in zip(("CPU window", "heap window"), out["windows"]):
        lines.append(f"{label}: {w['secs']:.1f} s, {w['frames']} frames ({w['fps']} fps), interval p50 {w['p50']} p90 {w['p90']} p99 {w['p99']} "
                     f"longest {w['max']} ms; the clock's pace {w['pace']} (×), at {w.get('clock')}; drove {w['drove']} m; trams near {w['trams']}; "
                     f"{w.get('meshes')} meshes shown, {w.get('calls')} draw calls")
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
    return "\n".join(lines)


def compare(a, b, top=25):
    """two profiles side by side: the windows, then each table's largest rows of either, before → after"""
    lines = [f"before {a.get('label', '')} | after {b.get('label', '')}"]
    for i, label in enumerate(("CPU window", "heap window")):
        wa, wb = a["windows"][i], b["windows"][i]
        lines.append(f"{label}: fps {wa['fps']} → {wb['fps']}, interval p50 {wa['p50']} → {wb['p50']}, p90 {wa['p90']} → {wb['p90']}, "
                     f"pace ×{wa['pace']} → ×{wb['pace']}, trams near {wa['trams']} → {wb['trams']}, at {wa.get('clock')} → {wb.get('clock')}, "
                     f"meshes shown {wa.get('meshes')} → {wb.get('meshes')}, draw calls {wa.get('calls')} → {wb.get('calls')}")
        parts = sorted(set(wa["parts"]) | set(wb["parts"]), key=lambda k: -max(wa["parts"].get(k, 0), wb["parts"].get(k, 0)))[:8]
        lines.append("  parts ms a frame: " + " · ".join(f"{k} {wa['parts'].get(k, 0)} → {wb['parts'].get(k, 0)}" for k in parts))
    for key, title in (("cpu", "CPU ms a second"), ("heap", "MB a second")):
        fa, fb = a[key], b[key]
        lines += ["", f"{title}: in all {fa['total']:.1f} → {fb['total']:.1f}"]
        for table, n in (("modules", 8), ("entries", 8), ("sites", top)):
            rows = sorted(set(fa[table]) | set(fb[table]), key=lambda k: -max(fa[table].get(k, 0), fb[table].get(k, 0)))[:n]
            lines.append(f"  by {'module' if table == 'modules' else 'the call under the frame' if table == 'entries' else 'function'}:")
            lines += [f"    {fa[table].get(k, 0):8.2f} → {fb[table].get(k, 0):8.2f}  {k}" for k in rows]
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
                page.evaluate(f"() => window.cityPage.begin('?trip={ref['id']}&stop={ref['si']}&time={hm}{tail}')")
                page.wait_for_function(f"() => window.cityPage.ride?.url?.includes('{ref['id']}') && document.getElementById('menu').classList.contains('hidden')",
                                       timeout=300000)
                page.wait_for_timeout(4000)  # (the ride's start: its tiles and trams)
                page.evaluate("() => window.cityPage.ride.skip()")
                page.wait_for_timeout(2000)
                out["ref"] = {**ref, "time": hm}
            page.evaluate(WATCH)
            page.wait_for_timeout(500)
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
            page.wait_for_timeout(args.seconds * 1000)
            hprof = cdp.send("HeapProfiler.stopSampling")["profile"]
            w2 = page.evaluate(READ)
            browser.close()
    finally:
        server.shutdown()
    out.update(errors=errors[:3], windows=[w1, w2], cpu=fold(cpu_items(cprof), w1["secs"]), heap=fold(heap_items(hprof), w2["secs"]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--mode", choices=("drive", "fast"), default="drive")
    ap.add_argument("--trams", choices=("0", "1"), default="1")
    ap.add_argument("--seconds", type=float, default=12)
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
