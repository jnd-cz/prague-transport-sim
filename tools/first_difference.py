# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where two versions' drives of one seed part, who differs first and what follows from it (#1442).

    python -P -E tools/first_difference.py --line 9 --seed 3                      # main (the merge base) against this checkout
    python -P -E tools/first_difference.py --line 9 --seed 3 --a origin/main --b 1188-pack3-footway-links
    python -P -E tools/first_difference.py --line 22 --seed 1 --to 1500 --a . --b .   # one version: no difference
    python -P -E tools/first_difference.py --line 9 --seed 4 --check autumn --b ../transport-game-1203s

A seeded compare (tools/headless.py --compare) says that a run changed. This says where and through whom. Both sides drive the
check's run (tools/bench/u3.js, as the compare's "drive" or a weather's) at the same time, each on its own page and server:
1. each step's state as one number per kind: the draws from the streams of random numbers, the walkers, the cars, the other
   trams, the signals, the passengers, the autopilot and our tram (tools/bench/driveSteps.js, which only reads);
2. both drive again as far as needed, and keep the rows themselves round the first step where each kind differs.
The report names the first difference, then the first step where each kind differs (the chain from one to our tram), how many
cars and walkers differ 10 s and 60 s after, the stops and the checks that fail on one side only, with the autopilot's way
into such a stop, and the addresses that replay the moment. It goes to reports/first_difference/ (.md, .json) and the screen.

A side is a checkout's directory (with its data) or a git revision (exported, with its published data). Where the two sides'
built data differ every place moves a little: they are then compared once a second with a tolerance (--tol, m), places and
speeds only (not the autopilot, the passengers, the signals' states or the draws). The first difference is not always what
causes a later fault: the five seeds of the compare judge a change.
It takes its turn in the heavy-job queue beside counts and builds (two pages).
"""
import argparse
import concurrent.futures
import contextlib
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "first_difference")
WATCHER = os.path.join(ROOT, "tools", "bench", "driveSteps.js")
HZ = 30  # the benches' steps a second (tools/bench/u3.js)
WEATHER = {"drive": None, "autumn": "leaves", "rain": "rain", "winter": "snow"}
TOL = 0.05  # m, m/s: what built data that moved by millimetres may differ by
AFTER = (10, 60)  # s after the first difference: how many cars and walkers differ
APPROACH = (150, 100, 60, 40, 20, 10)  # m before a stop that one side alone stands short of: the autopilot's way in
MOVED = 6  # a check's counts that differ, named at most
TIMEOUT = 1800  # s for a side's drive

# the order a step goes in (src/run.js step: the autopilot, the tram and the rules, then the traffic): of kinds that differ
# first in one step, the earlier may have led to the later
ORDER = ("pilot", "tram", "passengers", "signals", "draws", "walkers", "cars", "trams")
LABEL = {"pilot": "the autopilot", "tram": "our tram", "passengers": "the passengers", "signals": "the signals",
         "draws": "the random draws", "walkers": "the walkers", "cars": "the cars", "trams": "the other trams"}
# a kind's rows (tools/bench/driveSteps.js): the key, then these; those in PLACES are compared with the tolerance
FIELDS = {"draws": ("traffic's draws so far", "game's draws so far"),
          "walkers": ("x", "y", "along its way", "speed", "direction", "way", "why", "waits for", "at the kerb"),
          "cars": ("x", "y", "along its path", "speed", "lane", "why", "waits for", "yielding"),
          "trams": ("s", "speed", "why", "waits for"),
          "signals": ("state", "time in it"),
          "passengers": ("next stop", "waiting", "to get off", "aboard", "doors"),
          "pilot": ("stops for", "stops at", "target speed", "braking asked", "sand"),
          "tram": ("s", "speed", "pedal")}
PLACES = {"x", "y", "s", "speed"}
# the kinds without one, which a tolerance leaves out (of the signals it sees one that stands on one side only)
UNSEEN = tuple(k for k in ORDER if not PLACES & set(FIELDS[k]))
ONE = {"walkers": "walker", "cars": "car", "trams": "tram", "signals": "signal at s"}


# ------------------------------------------------------------------------------------------------- the comparison
def first_steps(a, b):
    """Per kind the first step where the two drives' numbers differ (a drive that ends before the other differs from its end
    on); kinds that never differ are left out."""
    out = {}
    for i, kind in enumerate(a["kinds"]):
        x, y = a["steps"][i], b["steps"][i]
        k = next((k for k, (p, q) in enumerate(zip(x, y)) if p != q), None)
        if k is None and len(x) != len(y):
            k = min(len(x), len(y))
        if k is not None:
            out[kind] = k
    return out


def unlike(kind, rows_a, rows_b, tol=0):
    """What differs between a kind's rows on the two sides: [(key, field, a, b)], a whole row's field None where one side alone
    has it. With a tolerance, the places and speeds further apart than it and the rows one side alone has."""
    a, b = {r[0]: r[1:] for r in rows_a}, {r[0]: r[1:] for r in rows_b}
    out = []
    for key in [*a, *(k for k in b if k not in a)]:
        if key not in a or key not in b:
            out.append((key, None, a.get(key), b.get(key)))
            continue
        for name, p, q in zip(FIELDS[kind], a[key], b[key]):
            if p == q:
                continue
            if tol:
                if name not in PLACES or (isinstance(p, (int, float)) and isinstance(q, (int, float)) and abs(p - q) <= tol):
                    continue
            out.append((key, name, p, q))
    return out


def first_samples(a, b, tol):
    """first_steps for drives on different data: the first sample where a kind's rows differ by more than the tolerance. The
    draws, and what a row says in words, are left out: they follow the places."""
    out = {}
    for (k, p), (_, q) in zip(a["samples"], b["samples"]):
        for kind in ORDER:
            if kind not in out and kind != "draws" and unlike(kind, p[kind], q[kind], tol):
                out[kind] = k
    return out


def first_draw(a, b):
    """(the index, a's draw, b's) of the first draw of a step that differs in its stream, value or who drew; None if alike."""
    for i in range(max(len(a), len(b))):
        x, y = a[i] if i < len(a) else None, b[i] if i < len(b) else None
        if x != y:
            return i, x, y
    return None


def said_draw(d):
    """first_draw's answer in words."""
    return f"draw {d[0] + 1} of the step is " + " on A and ".join(
        "none" if q is None else f"{q[1]:g} from the {q[0]}'s stream for `{q[2]}`" for q in d[1:]) + " on B"


def chain(firsts):
    """The kinds by the step they first differ in, those of one step in the order a step goes."""
    return sorted(firsts.items(), key=lambda q: (q[1], ORDER.index(q[0])))


def windows_for(firsts, coarse=0):
    """The steps to keep the rows of: round each kind's first difference (from `coarse` steps before it where only every
    coarse-th was compared), and AFTER the first of all."""
    if not firsts:
        return []
    first = min(firsts.values())
    want = [[max(0, k - max(1, coarse)), k + 1] for k in sorted(set(firsts.values()))] + [[first + s * HZ] * 2 for s in AFTER]
    return [w for i, w in enumerate(want) if w not in want[:i]]


def short_stops(stops):
    """{the stop's place: its record} of those our tram stood more than 3 m short of with nothing in front (as the stops
    check counts them)."""
    return {q["s"]: q for q in stops if q["err"] > 3 and not q["behind"]}


def stop_errors(a, b):
    """The stops short on one side only: [(the stop's name, s, a's metres short, b's)]."""
    sa, sb = short_stops(a), short_stops(b)
    every = [{q["s"]: q for q in r} for r in (a, b)]
    out = []
    for s in sorted(set(sa) ^ set(sb)):
        q = sa.get(s) or sb.get(s)
        out.append((q["stop"], s, *((e.get(s) or {}).get("err") for e in every)))
    return out


def approach(trace, s, short):
    """The autopilot's way into a stop at s: {m before it: the trace's first row there}, for each of APPROACH it came by, and
    where it stood, `short` m before it (the key None)."""
    near = [r for r in trace if s - APPROACH[0] - 5 <= r[1] <= s + 5]
    stood = next((r for r in near if r[2] < 0.05 and short is not None and abs(s - short - r[1]) < 1), None)
    out = {m: next((r for r in near if r[1] >= s - m and (stood is None or r[0] < stood[0])), None) for m in APPROACH}
    return {m: r for m, r in out.items() if r} | ({None: stood} if stood else {})


def aims(r, s):
    """What the autopilot stops for at a row of the trace, and how far before the stop point that is."""
    if r is None:
        return "–"
    far = None if r[5] is None else s - r[5]
    at = "" if far is None or abs(far) < 0.5 or abs(far) > APPROACH[0] else f", {abs(far):.1f} m {'before' if far > 0 else 'past'} the stop point"
    return f"{r[2] * 3.6:.1f} km/h, pedal {show(r[3])}, for {r[4] or 'nothing'}{at}"


# ------------------------------------------------------------------------------------------------- the report
def clock(side, k):
    """The run's clock at step k, h:mm:ss, and the seconds since its start."""
    t = side["clock0"] + k / HZ
    return f"{int(t // 3600) % 24}:{int(t // 60) % 60:02d}:{int(t % 60):02d}, {k / HZ:.1f} s into the run"


def tram_at(side, k):
    """Our tram's row of the trace at or before step k."""
    row = None
    for r in side["trace"]:
        if r[0] > k:
            break
        row = r
    return row


def show(v):
    return "–" if v is None else "yes" if v is True else "no" if v is False else f"{v:.10g}" if isinstance(v, (int, float)) else str(v)


def say(kind, found, most=4):
    """What differs, in words: one part per row, the first few rows."""
    by = {}
    for key, name, p, q in found:
        by.setdefault(key, []).append((name, p, q))
    parts = []
    for key, fs in list(by.items())[:most]:
        who = f"{ONE[kind]} {str(key).removeprefix('tram ')}" if kind in ONE else ""
        if fs[0][0] is None:
            here = fs[0][1] if fs[0][1] is not None else fs[0][2]
            what = ", ".join(f"{n} {show(v)}" for n, v in zip(FIELDS[kind], here) if v not in (None, False))
            parts.append(f"{who} only in {'A' if fs[0][1] is not None else 'B'} ({what})")
        else:
            parts.append((who + ": " if who else "") + ", ".join(f"{n} {show(p)} → {show(q)}" for n, p, q in fs))
    more = len(by) - most
    return "; ".join(parts) + (f"; and {more} more" if more > 0 else "") if parts else "the same rows in another order"


def share_unlike(wa, wb, tol=0):
    """(how many cars and walkers differ, of how many) at one step: in place, or on one side only."""
    n = of = 0
    for kind in ("walkers", "cars"):
        keys = {r[0] for r in wa[kind]} | {r[0] for r in wb[kind]}
        of += len(keys)
        n += len({q[0] for q in unlike(kind, wa[kind], wb[kind], tol) if q[1] is None or q[1] in ("x", "y")})
    return n, of


def refined(a, b, firsts, tol):
    """The kinds' first steps within the windows kept, where a tolerance compared every second only."""
    out = {}
    for kind, k in firsts.items():
        ks = [int(w) for w in a["windows"] if w in b["windows"] and int(w) <= k + 1]
        hit = [w for w in sorted(ks) if w > k - HZ - 1 and unlike(kind, a["windows"][str(w)][kind], b["windows"][str(w)][kind], tol)]
        out[kind] = hit[0] if hit else k
    return out


def report(o, a, b, firsts, judged, tol=0):
    """The report's text (Markdown). o: line, seed, check, params, names [A, B]; a, b: the sides' records with the windows;
    judged: {check: ((ok, said) on A, on B, its counts on A, on B)}."""
    L = [f"# Line {o['line']}, {o['check']}, seed {o['seed']}: where two drives part", "",
         f"A: {o['names'][0]}", "", f"B: {o['names'][1]}", ""]
    if tol:
        L += [f"The two sides' built data differ: places and speeds are compared to {tol:g} m and m/s, once a second.", ""]
    if not firsts:
        return "\n".join(L + [f"**No difference** in {min(len(a['steps'][0]), len(b['steps'][0]))} steps."]) + "\n"
    order = chain(firsts)
    k = order[0][1]
    at = tram_at(a, k)
    L += ["## The first difference", "", f"At {clock(a, k)} (step {k}), our tram at s {at[1]:.0f}." if at else f"At {clock(a, k)} (step {k}).", ""]
    wa, wb = a["windows"].get(str(k)), b["windows"].get(str(k))
    if wa and wb:
        for kind in [n for n, s in order if s == k]:
            if kind == "draws":
                continue
            L.append(f"- {LABEL[kind]}: {say(kind, unlike(kind, wa[kind], wb[kind], tol), 8)}")
        d = None if tol else first_draw(wa["drawn"], wb["drawn"])
        if d:
            L.append(f"- the random draws: {said_draw(d)}")
        elif not tol:
            L.append(f"- the random draws of the step are the same on both sides ({len(wa['drawn'])}): what differs is what was made of them")
    L += ["", "## What follows", "", "| First differs | After | Our tram at s | What |", "|---|---:|---:|---|"]
    for kind, s in order:
        p, q, at = a["windows"].get(str(s)), b["windows"].get(str(s)), tram_at(a, s)
        what = say(kind, unlike(kind, p[kind], q[kind], tol), 2) if p and q else "one drive has ended"
        if kind == "draws" and p and q and (d := first_draw(p["drawn"], q["drawn"])):
            what = said_draw(d)
        L.append(f"| {LABEL[kind]} | {(s - k) / HZ:.1f} s | {at[1]:.0f} | {what} |" if at else f"| {LABEL[kind]} | {(s - k) / HZ:.1f} s | – | {what} |")
    same = [LABEL[n] for n in ORDER if n not in firsts and not (tol and n in UNSEEN)]
    if same:
        L += ["", f"The same to the end: {', '.join(same)}."]
    if tol:
        L += ["", f"Not compared where the data differ: {', '.join(LABEL[n] + ("' states" if n == 'signals' else '') for n in UNSEEN)}."]
    spread = []
    for s in AFTER:
        p, q = a["windows"].get(str(k + s * HZ)), b["windows"].get(str(k + s * HZ))
        if p and q:
            n, of = share_unlike(p, q, tol)
            spread.append(f"{n} of {of} after {s} s")
    if spread:
        L += ["", f"Cars and walkers in another place or on one side only: {', '.join(spread)}."]
    L += ["", "## The checks", "", "| Check | A | B | What moved |", "|---|---|---|---|"]
    for check, (x, y, p, q) in judged.items():
        moved = [f"{n} {show(p.get(n))} → {show(q.get(n))}" for n in [*p, *(n for n in q if n not in p)] if p.get(n) != q.get(n)]
        L.append(f"| {check} | " + " | ".join("pass" if ok else "FAIL: " + str(said).split(" · ")[0].replace("|", "/") for ok, said in (x, y))
                 + f" | {', '.join(moved[:MOVED]) or '–'}{f', and {len(moved) - MOVED} more' if len(moved) > MOVED else ''} |")
    stops = stop_errors(a["stops"], b["stops"])
    if stops:
        L += ["", "## Stops more than 3 m short on one side only", ""]
        for name, s, ea, eb in stops:
            ways = [approach(rec["trace"], s, e) for rec, e in ((a, ea), (b, eb))]
            L += [f"**{name}**, s {s}: {show(ea)} m short on A, {show(eb)} m on B.", "", "| To the stop | A | B |", "|---|---|---|"]
            for m in (*APPROACH, None):
                if any(m in w for w in ways):
                    L.append(f"| {f'{m} m' if m else 'stood'} | " + " | ".join(aims(w.get(m), s) for w in ways) + " |")
            L.append("")
    extra = "&" + o["params"].lstrip("&?") if o.get("params") else ""
    L += ["", "## To see it", "", f"On either side's page, a second before: `index.html?line={o['line']}&replay={o['check']}&seed={o['seed']}&t={max(0, k / HZ - 1):.1f}{extra}`"]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------- the drives
def call(check, opts):
    """The page-side call: the check's own drive with the steps' watcher along. opts: to (s), upto (s of the run), steps
    (driveSteps's options)."""
    o = json.dumps(opts)
    ends = f"const o = {o}; const ends = {{ ...(o.to != null ? {{ stopAt: o.to }} : {{}}), ...(o.upto != null ? {{ stopT: o.upto }} : {{}}) }};"
    head = ("const { run } = await import('/tools/bench/u3.js'); const { stopsWatch } = await import('/tools/bench/stops.js');"
            "const { driveSteps } = await import('/tools/bench/driveSteps.js');" + ends)
    if WEATHER[check]:
        return head + (f"const r = await run(SEED, {{ also: [stopsWatch, driveSteps(o.steps)], weather: '{WEATHER[check]}', ...ends }});"
                       "const [stops, steps] = r.also; delete r.also;"
                       f"return {{ steps, checks: {{ {check}: {{ ...stops, hits: r.hits, collisions: r.collisions, signalPenalty: r.signalPenalty }} }} }};")
    return head + ("const { redrunsWatch } = await import('/tools/bench/redruns.js'); const { trafficWatch } = await import('/tools/traffic_lint.js');"
                   "const r = await run(SEED, { also: [redrunsWatch, stopsWatch, trafficWatch, driveSteps(o.steps)], ...ends });"
                   "const [redruns, stops, traffic, steps] = r.also; delete r.also;"
                   "return { steps, checks: { u3: r, redruns, stops, traffic } };")


def drive(root, line, seed, check, params, opts, timeout=TIMEOUT):
    """One side's drive in a process of its own: its checkout's server, a fresh page as the checks load it, this checkout's
    watcher. {steps, checks} or an error."""
    import headless
    from playwright.sync_api import sync_playwright
    p, url = headless.serve(0, root=root)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=headless.ARGS)
            try:
                page, errors, load = headless.load_page(browser, url, line, timeout, {"params": params})
                page.route("**/tools/bench/driveSteps.js", lambda r: r.fulfill(path=WATCHER, content_type="text/javascript"))
                headless.CALLS["first_difference"] = call(check, opts)
                r, _ = headless.run_one(page, errors, "first_difference", seed, timeout, load, line)
                return r
            finally:
                browser.close()
    finally:
        headless.stop_server(p)


def both(roots, line, seed, check, params, opts, timeout=TIMEOUT):
    """The two sides' drives at the same time. opts: one for both, or a pair."""
    pair = opts if isinstance(opts, (list, tuple)) else (opts, opts)
    with concurrent.futures.ProcessPoolExecutor(2) as pool:
        jobs = [pool.submit(drive, r, line, seed, check, params, o, timeout) for r, o in zip(roots, pair)]
        got = [j.result() for j in jobs]
    for side, r in zip("AB", got):
        if "error" in r or "steps" not in r:
            raise SystemExit(f"side {side}: {r.get('error') or 'no steps came back'} {r.get('pageErrors') or ''}")
    return got


def data_of(root):
    """What a side's built data are: the manifest's hash."""
    with open(os.path.join(root, "data", "MANIFEST.json"), "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def expected(root, line, seed, check, to=None):
    """About how long the two drives of a comparison take, in s: this machine's times of the check's runs (headless.py keeps
    them), a half more for the steps kept and the two sides at once; with `to`, the share of the line as far as there."""
    import headless
    t = headless.load_timings()
    share = 1
    if to is not None:
        with open(os.path.join(root, "data", f"line{line}.json"), encoding="utf-8") as f:
            share = min(1, to / max(1, max(st["s"] for st in json.load(f)["stops"])))
    return 60 + 2 * (headless.load_of(line, t) + 1.5 * share * headless.estimate((line, check, seed), t))


def compare(roots, o, to=None, tol=None, poke=None, timeout=TIMEOUT):
    """(the report's text, the record) of the two sides' drives. poke: B draws one random number more at that step (the
    tool's own test, and how far one draw spreads)."""
    import headless
    if tol is None:
        tol = TOL if data_of(roots[0]) != data_of(roots[1]) else 0
    coarse = HZ if tol else 0
    args = (o["line"], o["seed"], o["check"], o.get("params", ""))

    def opts(windows, upto=None):
        one = {"to": to, "upto": upto, "steps": {"windows": windows, "every": coarse if not windows else 0}}
        return one, {**one, "steps": {**one["steps"], **({"poke": poke} if poke is not None else {})}}

    a, b = both(roots, *args, opts([]), timeout)
    sa, sb = a["steps"], b["steps"]
    firsts = first_samples(sa, sb, tol) if tol else first_steps(sa, sb)
    if firsts:
        want = windows_for(firsts, coarse)
        wa, wb = both(roots, *args, opts(want, (max(w[1] for w in want) + 2) / HZ), timeout)
        for s, w in ((sa, wa), (sb, wb)):
            s["windows"] = w["steps"]["windows"]
            n = len(w["steps"]["steps"][0])
            if [q[:n] for q in s["steps"]] != [q[:len(s["steps"][0])] for q in w["steps"]["steps"]]:
                raise SystemExit("a side's second drive is not its first: the seed does not repeat (tools/test_repeat.py)")
        if tol:
            firsts = refined(sa, sb, firsts, tol)
    judged = {c: (*(headless.judge(c, r["checks"][c]) for r in (a, b)), *(headless.counts(c, r["checks"][c]) for r in (a, b))) for c in a["checks"]}
    text = report(o, sa, sb, firsts, judged, tol)
    return text, {**o, "tol": tol, "firsts": firsts, "judged": judged,
                  "sides": [{"windows": s["windows"], "trace": s["trace"], "stops": s["stops"], "steps": len(s["steps"][0])} for s in (sa, sb)]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--line", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--a", help="a checkout's directory or a git revision (default: where this branch left origin/main)")
    ap.add_argument("--b", default=ROOT, help="the other side (default: this checkout)")
    ap.add_argument("--check", default="drive", choices=sorted(WEATHER), help="the check whose run: drive (u3, redruns, stops, traffic) or a weather")
    ap.add_argument("--to", type=float, help="end both drives where our tram reaches this route s (m)")
    ap.add_argument("--params", default="", help="added to the page's address as the check's had it, e.g. traffic=high")
    ap.add_argument("--tol", type=float, help=f"m and m/s the places and speeds may differ by (default 0, {TOL:g} where the built data differ)")
    ap.add_argument("--poke", type=int, help="B draws one random number more at this step: how far one draw spreads")
    ap.add_argument("--out", default=OUT)
    o = ap.parse_args(argv)
    if not o.line.isdigit():
        ap.error("the line game's lines only (the city's page: #1308)")
    import data_reference
    from baseline_store import HeavyJob
    root = data_reference.ROOT
    a = o.a or data_reference.git(root, "merge-base", "HEAD", "origin/main")
    with contextlib.ExitStack() as stack:
        sides = {}
        for ref in (a, o.b):
            if ref not in sides:
                sides[ref] = str(stack.enter_context(data_reference.checkout(root, ref, line=int(o.line))))
        names = [f"{ref} ({data_reference.git(root if not os.path.isdir(ref) else ref, 'log', '-1', '--format=%h %s', 'HEAD' if os.path.isdir(ref) else ref)})"
                 for ref in (a, o.b)]
        stack.enter_context(HeavyJob("first_difference", share={"gb": 14, "cores": 4}, expect=expected(root, o.line, o.seed, o.check, o.to)))
        text, rec = compare([sides[a], sides[o.b]], {"line": o.line, "seed": o.seed, "check": o.check, "params": o.params, "names": names},
                            o.to, o.tol, o.poke)
    os.makedirs(o.out, exist_ok=True)
    stem = os.path.join(o.out, f"line{o.line}-{o.check}-seed{o.seed}" + (f"-poke{o.poke}" if o.poke is not None else ""))
    for end, body in ((".md", text), (".json", json.dumps(rec, ensure_ascii=False, separators=(",", ":")))):
        with open(stem + end, "w", encoding="utf-8", newline="\n") as f:
            f.write(body)
    print(text)
    print(f"wrote {os.path.relpath(stem, ROOT)}.md and .json")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
