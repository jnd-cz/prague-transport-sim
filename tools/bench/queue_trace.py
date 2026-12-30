# SPDX-License-Identifier: AGPL-3.0-or-later
"""What holds a city run's tram on its way to one stop: which car, on which lane and connector, what it waits for and at
which light (#556: city 23 before Újezd). tools/bench/queue_trace.js in headless Chromium (own free-port server), on the
drive the `stops` check makes of the seed, so its held seconds are the check's.

    python -I tools/heavy.py --shared 20,10 --expect 5m "#556 queue" -- python -P -E tools/bench/queue_trace.py --seeds 1-5 --pages 5 --json OUT
    python -P -E tools/bench/queue_trace.py [--route 23] [--seeds 1-5] [--before Újezd] [--secs 1350] [--json OUT]
    python -I tools/bench/queue_trace.py --read OUT [--against OTHER]      # the tables again, of files written before

It drives the data of the checkout it is run in. To hold one build against another, run it in each checkout with
--json, then --read the one --against the other: per seed the seconds held by cars in each, and the first second at which
a car came in that the other drive has not, which is where the two part.

A second is listed under the head of its chain of waits: the first that waits for no one, or that moves. A head that
stands at a light, at a full exit ("exit full") or on a lane for both ways (`twin`) is named with it. A circle has no head.
"""
import argparse
import faulthandler
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def seeds_of(text):
    """'1-5,8' as [1, 2, 3, 4, 5, 8]."""
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def one(url, route, seed, before, secs, timeout):
    """One seed's trace, in a browser of its own (drives that share a page can differ, #1500)."""
    from playwright.sync_api import sync_playwright
    import gpu
    from headless import ARGS, load_page
    faulthandler.dump_traceback_later(timeout + 60, exit=True)
    with sync_playwright() as pw:
        browser = gpu.in_english(pw.chromium.launch(args=ARGS))   # (as the checks' own, tools/headless.py)
        page, errors, load = load_page(browser, url, f"city{route}", timeout)
        if isinstance(load, dict):
            r = {"error": f"the page did not load: {load['error']}"}
        else:
            page.set_default_timeout(timeout * 1000)
            page.evaluate("""(o) => { window._t = {}; import('/tools/bench/queue_trace.js').then((m) => m.trace(o))
                .then((r) => { window._t.r = r; }, (e) => { window._t.r = { error: String(e?.stack || e) }; }); }""",
                          {"route": route, "seed": seed, "before": before, "secs": secs})
            page.wait_for_function("() => window._t.r", polling=500)
            r = page.evaluate("() => window._t.r")
        browser.close()
    faulthandler.cancel_dump_traceback_later()
    return {**r, "seed": seed, **({"pageErrors": errors[:10]} if errors else {})}


def measure(route, seeds, before, secs, pages, timeout=1500, log=print):
    from concurrent.futures import ProcessPoolExecutor
    from headless import serve, stop_server
    server, url = serve(0)
    out = {"route": route, "before": before, "secs": secs, "runs": []}
    try:
        with ProcessPoolExecutor(pages) as ex:
            for r in ex.map(one, *zip(*((url, route, s, before, secs, timeout) for s in seeds))):
                out["runs"].append(r)
                log("\n".join(said(r)))
    finally:
        stop_server(server)
    return out


def place(a):
    """Where an agent of a chain stands, in words: its lane and edge, the connector, what is ahead of it."""
    if not a or "lane" not in a:
        return ""
    ln = a["lane"] or {}
    say = [f"edge {ln.get('edge')} lane {ln.get('id')}"] if ln else []
    say += [f"on connector {a['conn']}"] if a.get("conn") else []
    say += [f"next lane {a['next']['id']} (edge {a['next']['edge']})"] if a.get("next") else []
    say += ["on a lane for both ways"] if ln.get("twin") is not None else []
    say += ["into a lane for both ways"] if (a.get("next") or {}).get("twin") is not None else []
    say += [f"light {a['light']}"] if a.get("light") else []
    say += [f"held at the junction by {a['jBlock']}"] if a.get("jBlock") is not None else []
    return ", ".join(say)


def why_of(head, a):
    """Why the head `a` of a chain stands as it noted it; without a note whether it moves."""
    return head["why"] or ("moving" if a and (a.get("v") or 0) >= 0.3 else "unknown")


def head_of(second):
    """(who, why, where) of the head of a second's chain; a chain cut off or in a circle says so."""
    h = second.get("head")
    if not h:
        return "nothing on the track ahead", second["why"], ""
    if h["circle"]:
        return "a circle", h["why"], " > ".join(a["who"] for a in second["chain"])
    a = next((a for a in second["chain"] if a["who"] == h["who"]), None)
    return h["who"], why_of(h, a), place(a)


def heads(run):
    """[(seconds, who, why, where at its last second, its first sight)] of a run, the longest first. A head is one row whatever it does:
    a car that stands at a light, then in a full exit has one for each `why`."""
    n, where, born = Counter(), {}, {}
    for q in run["seconds"]:
        who, why, at = head_of(q)
        n[who, why] += 1
        where[who, why] = at
        born[who, why] = next((a.get("born") for a in q["chain"] if a["who"] == who), None)
    return [(m, *k, where[k], born[k]) for k, m in sorted(n.items(), key=lambda x: (-x[1], x[0]))]


def edges(runs):
    """Counter of the seconds each road edge had a head of the queue on it, over the runs: where the hold is, not who."""
    n = Counter()
    for r in runs:
        for q in r.get("seconds", ()):
            h = q.get("head")
            a = h and next((a for a in q["chain"] if a["who"] == h["who"]), None)
            if a and a.get("lane"):
                n[a["lane"]["edge"], why_of(h, a)] += 1
    return n


def said(run, rows=6):
    """A run's table, as lines."""
    if "error" in run:
        return [f"seed {run['seed']}: {run['error']}"]
    held = ", ".join(f"{k} {v:.0f} s" for k, v in sorted(run["held"].items(), key=lambda x: -x[1])) or "nothing"
    out = [f"seed {run['seed']} (trip {run['trip']}, {run['minutes']} min driven{', STUCK' if run['stuck'] is not None else ''}): held before {run['before']}: {held}"]
    own = Counter()
    for q in run["own"]:
        own.update(q)
    if any(abs(own[k] - run["held"].get(k, 0)) > 1.5 for k in {*own, *run["held"]}):
        out.append(f"  the stops check counted otherwise on this drive: {dict(own)}")
    for n, who, why, at, born in heads(run)[:rows]:
        came = f"; first seen {born['t']:.0f} s on edge {born['edge']} lane {born['lane']}" if born else ""
        out.append(f"  {n:4d} s  {who}: {why}{', ' + at if at else ''}{came}")
    return out


def parts(one, two):
    """The first second (of the game's clock) at which two drives of a seed did not come to see the same cars, and the road edges
    of those one alone has, and the other: (t, edges, edges); None where they never part. By the edge a car was first seen
    on, not its place: a lane that lies elsewhere in the other build is no other car."""
    a, b = (Counter((c["t"], c["edge"]) for c in r["cars"].values()) for r in (one, two))
    here, there = a - b, b - a
    if not here and not there:
        return None
    t = min(k[0] for k in [*here, *there])
    return t, sorted(e for k, e in here if k == t), sorted(e for k, e in there if k == t)


def compared(one, two):
    """The table of one trace against another, as lines. The road edges' numbers are each build's own (the same where the roads file is)."""
    other = {r["seed"]: r for r in two["runs"] if "error" not in r}
    out = ["seed   here   there   the drives part at"]
    sums = defaultdict(float)
    for r in one["runs"]:
        o = other.get(r["seed"])
        if "error" in r or not o:
            continue
        x, y = r["held"].get("car", 0), o["held"].get("car", 0)
        sums["n"], sums["x"], sums["y"] = sums["n"] + 1, sums["x"] + x, sums["y"] + y
        p = parts(r, o)
        first = f"{p[0]:.0f} s: a car on edge {p[1][:3] or 'none'} here, {p[2][:3] or 'none'} there" if p else "never"
        out.append(f"{r['seed']:4d} {x:6.0f} {y:7.0f}   {first}")
    if sums["n"]:
        out.append(f"mean {sums['x'] / sums['n']:6.1f} {sums['y'] / sums['n']:7.1f}   s held by cars, {sums['n']:.0f} seeds")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--route", default="23")
    ap.add_argument("--seeds", default="1-5")
    ap.add_argument("--before", default="Újezd", help="the stop on the way to which the holds are traced")
    ap.add_argument("--secs", type=float, default=1350, help="s of the game's time a run is driven")
    ap.add_argument("--pages", type=int, help="seeds driven side by side (default: as the cores and the free memory hold, headless.py's rule)")
    ap.add_argument("--json", help="where the whole trace is written, each held second")
    ap.add_argument("--read", help="a trace written before, instead of a drive")
    ap.add_argument("--against", help="with --read: the same seeds' trace of another build")
    a = ap.parse_args(argv)
    if a.read:
        with open(a.read, encoding="utf-8") as f:
            out = json.load(f)
        for r in out["runs"]:
            print("\n".join(said(r)))
    else:
        from headless import PAGE_GB, PAGES
        import sysinfo
        seeds = seeds_of(a.seeds)
        out = measure(a.route, seeds, a.before, a.secs, a.pages or sysinfo.workers(PAGE_GB, most=min(PAGES, len(seeds))), log=lambda s: print(s, flush=True))
    print("the queue's head, by road edge: " + (", ".join(f"{e} ({why}) {n} s" for (e, why), n in edges(out["runs"]).most_common(8)) or "none"))
    if a.against:
        with open(a.against, encoding="utf-8") as f:
            print("\n".join(compared(out, json.load(f))))
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f)
            f.write("\n")
    return 1 if any("error" in r or r.get("pageErrors") for r in out["runs"]) else 0


if __name__ == "__main__":
    sys.exit(main())
