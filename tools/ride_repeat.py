# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether a recorded ride repeats in other browsers and on other machines, and where it parts (#1676):

    python -I tools/heavy.py --expect 15m "#1676 ride repeat" -- python -P -E tools/ride_repeat.py
    ... tools/ride_repeat.py --minutes 15            # the autopilot goes on after the keys, to this many minutes
    ... tools/ride_repeat.py --seed 2 --traffic medium
    ... tools/ride_repeat.py --ride FILE             # a recording made before, played again
    ... tools/ride_repeat.py --maths                 # and which maths function's result differs first
    ... tools/ride_repeat.py --near                  # and whether the ride repeats with their results rounded to 32 bits
    python -P -E tools/ride_repeat.py --browsers     # the browsers Playwright has here; it installs none

A ride is recorded in Chromium as tools/test_city_replay.py drives it (a run of the pinned feed's first day, seed 1, the
player's keys in uneven frames, the timetable's trams, cars and walkers) and its tape is played in Chromium, Firefox
and WebKit, and in Chromium as a phone (touch, Czech, no automation flag: the page's own differences). After every step
the state is summed in eight parts from the numbers' own bits (tools/bench/ride_repeat.js PARTS). Equal: every step's sums
are the recording's. Else the first step and second that differ, and each thing in it that does, with both values.
The recording and the results go to reports/ride_repeat/. Exit 1 where a browser parts.

On a machine without Playwright (a phone, another PC) in the same network:
1. Here, with the recording in reports/ride_repeat/ride.json: python tools/serve.py 8742 --lan
2. There, open http://ADDRESS:8742/tools/bench/ride_repeat.html (the address serve.py prints), leave the page open and the
   screen on until it says Done, press Copy, and send the text back.
The deployed sites have no tools/ (tools/make_dist.py), so the page is not there."""
import argparse
import json
import os
import struct
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "reports", "ride_repeat")
PARTS = ("clock", "tram", "game", "signals", "trams", "controllers", "cars", "walkers")  # (tools/bench/ride_repeat.js's)
ENGINES = ("chromium", "firefox", "webkit")
PHONE = "chromium as a phone"
LOOKS = 300  # steps between two looks at how far two plays are apart (5 s)
PAGE = "/tools/bench/ride_repeat.html?by=tool"
CALL = "async ([fn, ...a]) => (await import('/tools/bench/ride_repeat.js'))[fn](...a)"
# the maths calls kept by one browser's ride, made again in this one: per function { n, other, ulps (the most), first }
AGAIN = """(kept) => {
  const b = new BigInt64Array(1), f = new Float64Array(b.buffer), bits = (v) => { f[0] = v; return b[0]; };
  const out = {};
  for (const [name, { calls, results }] of Object.entries(kept)) {
    const R = out[name] = { n: calls.length, other: 0, ulps: 0, first: null };
    calls.forEach((a, i) => {
      const r = Math[name](...a), was = results[i];
      if (Object.is(r, was)) return;
      R.other++;
      const d = bits(r) - bits(was);
      R.ulps = Math.max(R.ulps, Number(d < 0n ? -d : d));
      R.first ??= [a, was, r];
    });
  }
  return out;
}"""
KEPT = """() => Object.fromEntries(Object.entries(window.rideMaths.kept).filter(([, k]) => k.calls.length)
  .map(([name, k]) => [name, { seen: k.seen, calls: k.calls, results: k.calls.map((a) => Math[name](...a)) }]))"""


# ---------------------------------------------------------------- the comparison (no page: tools/test_ride_repeat.py)
def parting(a, b):
    """None where two plays' sums are equal, else { step, second, parts }: the first step that differs, the second of the
    game it is in (1: the first) and the parts that differ there"""
    for k, (x, y) in enumerate(zip(a["steps"], b["steps"])):
        if x != y:
            return {"step": k, "second": next((i for i, s in enumerate(a["seconds"]) if s >= k), len(a["seconds"])),
                    "parts": [p for p, u, v in zip(PARTS, x, y) if u != v]}
    if len(a["steps"]) != len(b["steps"]):
        k = min(len(a["steps"]), len(b["steps"]))
        return {"step": k, "second": len(a["seconds"]), "parts": ["length"]}
    return None


def firsts(a, b):
    """{ part: the second of the game its sums first differ in, None where they never do }"""
    out = dict.fromkeys(PARTS)
    for k, (x, y) in enumerate(zip(a["steps"], b["steps"])):
        for p, u, v in zip(PARTS, x, y):
            if u != v and out[p] is None:
                out[p] = next((i for i, s in enumerate(a["seconds"]) if s >= k), len(a["seconds"]))
    return out


def apart(a, b):
    """How far two states are from each other: { tram (m along the way), points, cars, walkers (how many of them
    are over 1 m from where the other play has them, or there in one alone), of (how many there are) }"""
    def things(s, part):
        return {n: v for n, v in s.get(part, []) if "none" not in v}
    (_, u), (_, v) = a["tram"][0], b["tram"][0]
    out = {"tram": abs(u["s"] - v["s"]), "points": abs(a["game"][0][1].get("score", 0) - b["game"][0][1].get("score", 0)), "of": {}}
    for part, keys in (("cars", ("s", "d")), ("walkers", ("x", "y"))):
        x, y = things(a, part), things(b, part)
        out[part] = sum(n not in x or n not in y or any(abs((x[n].get(k) or 0) - (y[n].get(k) or 0)) > 1 for k in keys) for n in {*x, *y})
        out["of"][part] = len({*x, *y})
    return out


def drift(a, b, seconds):
    """Two plays' states by name at the same steps, { step: state }: (the second of the first where something is over 1 m apart
    or our tram or the points over a hundredth, or None; how far apart the last ones are)"""
    steps, seen = sorted(a, key=int), None
    for k in steps:
        d = apart(a[k], b[k])
        if d["tram"] > 0.01 or d["points"] > 0.01 or d["cars"] or d["walkers"]:
            seen = next((i for i, s in enumerate(seconds) if s >= int(k)), len(seconds))
            break
    return seen, apart(a[steps[-1]], b[steps[-1]])


def differences(a, b):
    """[(part, thing, field, its value in a, in b)] of two states by name, in the state's order"""
    out = []
    for part in PARTS:
        x, y = a.get(part, []), b.get(part, [])
        if [n for n, _ in x] != [n for n, _ in y]:
            out.append((part, "the list", "", len(x), len(y)))
            continue
        for (name, u), (_, v) in zip(x, y):
            out += [(part, name, k, u.get(k), v.get(k)) for k in dict.fromkeys([*u, *v]) if u.get(k) != v.get(k)]
    return out


def maths_parting(a, b):
    """The first step at which two plays' maths calls differ: (step, 'result') where the inputs were the same, (step,
    'inputs') where those differ already (step 0: the ride's making); None where none does"""
    for k, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return k, "result" if x[:2] == y[:2] else "inputs"
    return None


def other_results(a, b):
    """[(function, place, inputs, result in a, in b)] of two lists of a step's calls [function, inputs, result, place]"""
    was = {(c[0], json.dumps(c[1])): c for c in a}
    out = {}
    for name, args, r, _ in b:
        c = was.get((name, json.dumps(args)))
        if c and c[2] != r:
            out[name, json.dumps(args)] = (name, c[3], args, c[2], r)
    return list(out.values())


def ulps(a, b):
    """How many doubles lie between two (None: not two numbers)"""
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (a, b)):
        return None
    i, j = (struct.unpack("<q", struct.pack("<d", float(v)))[0] for v in (a, b))
    return abs(i - j) if (i < 0) == (j < 0) else None


def told(name, p, diffs, most=8):
    """A browser's answer in lines"""
    if not p:
        return [f"{name}: equal"]
    lines = [f"{name}: PARTS at step {p['step']}, second {p['second']}: {', '.join(p['parts'])}"]
    for part, thing, k, u, v in diffs[:most]:
        n = ulps(u, v)
        lines.append(f"    {thing} {k}: {u!r} -> {v!r}" + (f" ({n} last digits)" if n is not None and n < 1e6 else ""))
    if len(diffs) > most:
        lines.append(f"    and {len(diffs) - most} more")
    return lines


# ---------------------------------------------------------------- the pages
class Pages:
    """A server of this checkout and the browsers asked for, each page a fresh one of its own context"""
    def __init__(self, pw):
        sys.path.insert(0, HERE)
        import gpu
        import serve

        class Quiet(serve.NoCache):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=ROOT, **k)

            def log_message(self, *a):
                pass
        self.pw, self.gpu, self.open, self.errors = pw, gpu, {}, []
        self.server = serve.Server(("127.0.0.1", 0), Quiet)
        self.server.identity, self.server.rate, self.server.lan = None, 0, False
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def browser(self, engine):
        if engine not in self.open:
            self.open[engine] = self.gpu.launch(self.pw)[0] if engine == "chromium" else self.gpu.in_english(getattr(self.pw, engine).launch())
        return self.open[engine]

    def page(self, name, more=""):
        phone = name == PHONE
        kw = {"viewport": {"width": 390, "height": 760}, "has_touch": True, "is_mobile": True, "device_scale_factor": 3, "locale": "cs-CZ"} if phone \
            else {"viewport": {"width": 640, "height": 400}}
        page = self.browser("chromium" if phone else name).new_context(**kw).new_page()
        page.set_default_timeout(1800000)
        if phone:
            page.add_init_script("Object.defineProperty(Navigator.prototype, 'webdriver', { get: () => false });")
        page.on("pageerror", lambda e: self.errors.append(f"{name}: {e}"))
        page.goto(self.base + PAGE + more)
        page.wait_for_function("() => window.cityPage?.ride", timeout=300000)
        return page

    def call(self, name, fn, *args, more="", then=None):
        """A function of tools/bench/ride_repeat.js on a fresh page of that browser; `then`: an expression read after it"""
        page = self.page(name, more)
        try:
            got = page.evaluate(CALL, [fn, *args])
            return (got, page.evaluate(then)) if then else got
        finally:
            page.context.close()

    def close(self):
        for b in self.open.values():
            b.close()
        self.server.shutdown()


def record(P, minutes=None, seed=1, traffic="low", end=None):
    """The ride of tools/test_city_replay.py recorded; `minutes`: that long instead, the autopilot on from its last key;
    `end`: that many steps (the test's)"""
    from test_city_replay import DEPARTS, END, KEYS, LOOK, time_before
    from test_run_end import PICK
    page = P.page("chromium")
    pick = page.evaluate(PICK)
    url = f"?trams=1&traffic={traffic}&temp=autumn&weather=dry&radio=0&controls=arcade&day={pick['date']}&trip={pick['first']}&stop=0"
    url += time_before(page.evaluate(DEPARTS, [url]))
    page.context.close()
    commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip() or None
    return P.call("chromium", "record", {"url": url, "seed": seed, "keys": KEYS, "end": end or max(END, int((minutes or 0) * 3600)), "look": LOOK, "commit": commit})


def compare(P, ride, names):
    """{ name: { parted, diffs, firsts, seen, ended, final, sum, s } }: the ride played in each, held against the recording; where it
    parts, both plays' states every LOOKS steps too"""
    out, got, last = {}, {}, len(ride["steps"]) - 1
    looks = [*range(0, last, LOOKS), last]
    for name in names:
        got[name] = P.call(name, "play", ride, {"named": looks})
        out[name] = {"parted": parting(ride, got[name]), "diffs": [], "final": got[name]["final"], "sum": got[name]["sum"],
                     "s": round(got[name]["ms"] / 1000), "browser": got[name]["browser"]}
        print("\n".join(told(name, out[name]["parted"], [])), f"({out[name]['s']} s)", flush=True)
    steps = sorted({r["parted"]["step"] for r in out.values() if r["parted"] and "length" not in r["parted"]["parts"]})
    if steps: # (what the recording's browser has at the steps where the others part)
        was = P.call("chromium", "play", ride, {"named": [*steps, *looks]})["named"]
        for name, r in out.items():
            if r["parted"] and got[name]["parted"]:
                r["diffs"] = differences(was[str(r["parted"]["step"])], got[name]["parted"]["state"])
                r["firsts"] = firsts(ride, got[name])
                r["seen"], r["ended"] = drift({str(k): was[str(k)] for k in looks}, got[name]["named"], ride["seconds"])
    return out


def maths(P, ride, names):
    """Where the maths functions' results part from Chromium's: { name: { at, calls, functions } }, and the places in the code
    that Chromium's ride calls them from"""
    (base, kept) = P.call("chromium", "play", ride, {"sitesEvery": 50}, more="&maths=log", then=KEPT)
    out = {"places": base["sites"], "calls": {k: v["seen"] for k, v in kept.items()}, "browsers": {}}
    for name in names:
        if name in ("chromium", PHONE):
            continue
        got = P.call(name, "play", ride, more="&maths=log")
        at = maths_parting(base["maths"], got["maths"])
        r = out["browsers"][name] = {"at": at, "calls": []}
        if at:
            a, b = (P.call(n, "play", {**ride, "at": [k for k in ride["at"] if k < at[0]] + [max(1, at[0])]}, {"wanted": at[0]}, more="&maths=log")["calls"] for n in ("chromium", name))
            r["calls"] = other_results(a, b)
        page = P.page(name)
        r["functions"] = page.evaluate(AGAIN, {k: {"calls": v["calls"], "results": v["results"]} for k, v in kept.items()})
        page.context.close()
    return out


def near(P, ride, names):
    """Each browser's play with the maths results rounded to 32 bits, held against Chromium's own such play"""
    got = {name: P.call(name, "play", {**ride, "steps": None}, more="&maths=near") for name in names if name != PHONE}
    return {name: parting(got["chromium"], g) for name, g in got.items()}


def have(pw):
    """{ engine: its version, or why it does not start }"""
    sys.path.insert(0, HERE)
    import gpu
    out = {}
    for n in ENGINES:
        try:
            b = gpu.in_english(getattr(pw, n).launch())
            out[n] = b.version
            b.close()
        except Exception as e:  # noqa: BLE001 (not installed, or a library of the system missing: said)
            out[n] = f"not here: {str(e).strip().splitlines()[0]}"
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--browsers", action="store_true", help="only say which browsers Playwright has")
    ap.add_argument("--ride", help="a recording made before")
    ap.add_argument("--minutes", type=float, help="the ride's length, at least the keys' own")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--traffic", default="low", choices=("low", "medium", "high"))
    ap.add_argument("--only", default=",".join((*ENGINES, PHONE)), help="the browsers to play it in")
    ap.add_argument("--maths", action="store_true")
    ap.add_argument("--near", action="store_true")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        here = have(pw)
        print("\n".join(f"{k} {v}" for k, v in here.items()), flush=True)
        if args.browsers:
            return 0
        names = [n for n in args.only.split(",") if not here.get(n, "").startswith("not here")]
        P = Pages(pw)
        try:
            if args.ride:
                with open(args.ride, encoding="utf-8") as f:
                    ride = json.load(f)
            else:
                ride = record(P, args.minutes, args.seed, args.traffic)
                write(os.path.join(args.out, "ride.json"), ride)
            print(f"the ride of {ride['commit']}: {len(ride['steps']) - 1} steps, {len(ride['seconds']) - 1} s of the game, {len(ride['tape'])} entries on the tape", flush=True)
            result = {"browsers": here, "ride": {k: ride[k] for k in ("commit", "url", "seed", "final", "sum")}, "plays": compare(P, ride, names)}
            for name, r in result["plays"].items():
                if r["parted"]:
                    print("\n".join(told(name, r["parted"], r["diffs"])), flush=True)
                if r.get("ended"):
                    e = r["ended"]
                    print("    first second that differs: " + ", ".join(f"{p} {s}" for p, s in r["firsts"].items() if s is not None))
                    print(f"    apart to be seen: {'never' if r['seen'] is None else 'by second ' + str(r['seen'])}")
                    print(f"    at the end: our tram {e['tram']:.3g} m apart, {e['points']:.3g} points, over 1 m apart {e['cars']} of {e['of']['cars']} cars and {e['walkers']} of {e['of']['walkers']} walkers", flush=True)
            if args.maths:
                result["maths"] = M = maths(P, ride, names)
                for name, r in M["browsers"].items():
                    where = "nowhere" if not r["at"] else "in the ride's making" if not r["at"][0] else f"in step {r['at'][0]}"
                    print(f"{name}: the maths calls part {where}")
                    for fn, place, a, u, v in r["calls"][:6]:
                        print(f"    {fn}({', '.join(map(repr, a))}) at {place}: {u!r} -> {v!r} ({ulps(u, v)} last digits)")
                    for fn, q in r["functions"].items():
                        print(f"    {fn}: {q['other']} of {q['n']} results differ, by {q['ulps']} last digits at most ({M['calls'][fn]} calls in the ride)")
                print("places in the code, drawing and making included, every 50th step: " + ", ".join(f"{fn} {n}" for fn, n in places(M["places"]).items()))
            if args.near:
                result["near"] = near(P, ride, names)
                for name, p in result["near"].items():
                    print("rounded to 32 bits, " + told(name, p, [])[0])
            write(os.path.join(args.out, "result.json"), result)
        finally:
            P.close()
        if P.errors:
            raise SystemExit(f"a page failed: {P.errors[:3]}")
    return 1 if any(r["parted"] for r in result["plays"].values()) else 0


def places(sites):
    """{ function: how many places of the code called it } from { 'function place': calls }"""
    out = {}
    for k in sites:
        out[k.split(" ")[0]] = out.get(k.split(" ")[0], 0) + 1
    return dict(sorted(out.items(), key=lambda x: -x[1]))


def write(path, what):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8", newline="\n") as f:
        json.dump(what, f, ensure_ascii=False)
    os.replace(path + ".part", path)


if __name__ == "__main__":
    sys.exit(main())
