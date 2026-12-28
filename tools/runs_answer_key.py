# SPDX-License-Identifier: AGPL-3.0-or-later
"""What earlier feeds guessed of a day's tram runs, against that day's own feed (#1299).

    python -P -E tools/runs_answer_key.py --key ~/feeds/PID_GTFS-2026-12-23.zip \\
        --guess ~/feeds/PID_GTFS-2026-12-14.zip --orders ~/feeds/orders [--guess OTHER.zip] [--variants] [--json OUT]

PID's file lays out run by run only the day type a feed is released on (#985, #1201). The key's own release day
(`--date`, default the key feed's first day) is read with its own order: those runs are the answer key. Each `--guess`
feed reads the same day as the page would: the run order borrowed from the orders given (`--orders DIR` of
`*.order.json`, or `--layout FILE`, repeatable; tools/vehicle_runs.py choose_layout), the rest by rule 2's stitches.
Only the orders of feeds released by the guess's own first day are borrowed (what the page had when it guessed; an
order's day is its file name's first eight digits, else its "day"); `--variants` adds the guess with every order given.
Trips are matched by id, else by line, first and last stop and times (a feed may renumber a trip).

Reported per guess: trips shared, runs and vehicle stretches against the key's, runs identical, the joins (a trip's
next trip in its run) right, wrong and missed, split into those the borrowed order gave and those rule 2 stitched,
and the trips whose run number (group and number) is the key's. `--variants` reads each guess also without a borrowed
order (the feed's own pieces) and with rule 2's terminus radius and longest layover around tools/vehicle_runs.py's
RADIUS and GAP. (The holiday days of 2026-12 borrow an order holding 15-50 % of their trips, an ordinary day one of
97-100 %: on Sun 12-20 from the feed of 12-14 the borrowed order gave 670 wrong joins, its own pieces 141.)
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vehicle_runs as V  # noqa: E402

VARIANTS = [(r, g) for r in (250.0, 400.0, 600.0) for g in (1800, 3600, 5400)]


def sig(t):
    return (t.line, t.first, t.dep, t.last, t.arr)


def order_day(path):
    """The day an order was released on (YYYYMMDD): its file name's first eight digits, else its "day"."""
    b = os.path.basename(path)
    if b[:8].isdigit():
        return b[:8]
    with open(path, encoding="utf-8") as f:
        return str(json.load(f).get("day", ""))


def first_day(path):
    """A feed's first day (YYYYMMDD) from its feed_info.txt, '' without one."""
    with zipfile.ZipFile(path) as z:
        fd = V.feed_dates(z)
    return fd[0] if fd else ""


def read_day(path, date, facts, layouts=(), radius=V.RADIUS, gap=V.GAP):
    """A feed's runs on `date`: (trips active, runs, the layout's name or None)."""
    trips, stops, date = V.load(path, date)
    lay = V.choose_layout(trips, layouts) if layouts else None
    res = V.runs(trips, stops, V.places(stops), facts, radius=radius, gap=gap, layout=lay[1] if lay else None)[0]
    return [t for t in trips if t.active], res, lay[0] if lay else None, date


def joins(res, ids=lambda i: i):
    """{trip: its next trip in the run, None at the run's end} and the set of stitched joins, ids mapped by `ids`."""
    nxt, stitched = {}, set()
    for r in res:
        ts = [ids(t.id) for t in r["trips"]]
        for a, b in zip(ts, ts[1:] + [None]):
            nxt[a] = b
        stitched |= {(ids(a), ids(b)) for a, b in r["stitched"]}
    return nxt, stitched


def compare(key, guess):
    """key, guess: read_day's (trips, runs, layout, date). The measures as a dict."""
    ktrips, kres = key[0], key[1]
    gtrips, gres, glay = guess[0], guess[1], guess[2]
    kids = {t.id for t in ktrips}
    ksig = collections.defaultdict(list)
    for t in ktrips:
        ksig[sig(t)].append(t.id)
    to_key, by_id, by_sig = {}, 0, 0
    for t in gtrips:
        if t.id in kids:
            to_key[t.id], by_id = t.id, by_id + 1
        elif len(ksig.get(sig(t), ())) == 1:
            to_key[t.id], by_sig = ksig[sig(t)][0], by_sig + 1
    ids = lambda i: to_key.get(i, "?" + i)  # noqa: E731
    knext, kstitched = joins(kres)
    gnext, gstitched = joins(gres, ids)
    j = {"order": collections.Counter(), "stitched": collections.Counter()}
    for a, b in gnext.items():
        if b is None or a not in knext or b not in knext:
            continue
        j["stitched" if (a, b) in gstitched else "order"]["right" if knext[a] == b else "wrong"] += 1
    shared = {to_key[t.id] for t in gtrips if t.id in to_key}
    missed = sum(1 for a, b in knext.items() if b is not None and a in shared and b in shared and gnext.get(a) != b)
    kruns = {tuple(t.id for t in r["trips"]) for r in kres}
    same = sum(1 for r in gres if tuple(ids(t.id) for t in r["trips"]) in kruns)
    knum = {t.id: (r["group"], r["number"]) for r in kres for t in r["trips"]}
    gnum = {ids(t.id): (r["group"], r["number"]) for r in gres for t in r["trips"]}
    both = [i for i in gnum if i in knum]
    return {"layout": glay, "trips": {"key": len(ktrips), "guess": len(gtrips), "byId": by_id, "bySignature": by_sig},
            "runs": {"key": len(kres), "guess": len(gres), "same": same},
            "stretches": {"key": sum(len(r["vehicles"]) for r in kres), "guess": sum(len(r["vehicles"]) for r in gres)},
            "keyStitches": len(kstitched),
            "joins": {k: {"right": v["right"], "wrong": v["wrong"]} for k, v in j.items()} | {"missed": missed},
            "numbers": {"trips": len(both), "same": sum(1 for i in both if gnum[i] == knum[i])}}


def line(name, m):
    j, n = m["joins"], m["numbers"]
    pct = lambda a, b: f"{100 * a / b:.0f} %" if b else "-"  # noqa: E731
    return (f"{name}: order {m['layout'] or 'its own'}; trips {m['trips']['guess']} (matched {m['trips']['byId']} by id, "
            f"{m['trips']['bySignature']} by times) of the key's {m['trips']['key']}; runs {m['runs']['guess']} vs "
            f"{m['runs']['key']} ({m['runs']['same']} the same), stretches {m['stretches']['guess']} vs "
            f"{m['stretches']['key']}; joins from the order {j['order']['right']} right, {j['order']['wrong']} wrong; "
            f"stitched {j['stitched']['right']} right, {j['stitched']['wrong']} wrong "
            f"({pct(j['stitched']['right'], j['stitched']['right'] + j['stitched']['wrong'])}); missed {j['missed']}; "
            f"run numbers {n['same']} of {n['trips']} trips ({pct(n['same'], n['trips'])})")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--key", required=True, help="the day's own feed (a PID zip or the archive's tram cut)")
    ap.add_argument("--guess", action="append", required=True, help="an earlier feed (repeatable)")
    ap.add_argument("--date", type=dt.date.fromisoformat, help="the day (default: the key feed's first, its release day)")
    ap.add_argument("--orders", help="a folder of run orders (*.order.json, the host archive's) the guesses may borrow")
    ap.add_argument("--layout", action="append", default=[], help="a run order to borrow (.order.json or a zip; repeatable)")
    ap.add_argument("--variants", action="store_true", help="rule 2's radius and layover around the defaults")
    ap.add_argument("--json", help="write the measures to this file (outside the checkout or in reports/)")
    a = ap.parse_args(argv)
    facts = V.read_facts()
    paths = a.layout + (sorted(glob.glob(os.path.join(a.orders, "*.order.json"))) if a.orders else [])
    layouts = [(order_day(p), V.read_layout(p)) for p in paths]
    key = read_day(a.key, a.date, facts)
    date = key[3]
    released = sum(t.release for t in key[0])
    print(f"{date} {date:%a}: the key {os.path.basename(a.key)}, {len(key[0])} tram trips, {len(key[1])} runs, "
          f"{len(joins(key[1])[1])} joins of its own stitched"
          + ("" if released == len(key[0]) else f" (not its release day: {released} of its trips run on it)"))
    out = {"date": date.isoformat(), "key": os.path.basename(a.key), "guesses": {}}
    for g in a.guess:
        then = [lay for day, lay in layouts if day <= first_day(g)]
        m = compare(key, read_day(g, date, facts, then))
        m["orders"] = len(then)
        out["guesses"][os.path.basename(g)] = m
        print(line(os.path.basename(g), m))
        if a.variants and then:
            m["ownOrder"] = compare(key, read_day(g, date, facts))
            print("  " + line("without a borrowed order", m["ownOrder"]))
        if a.variants and len(then) < len(layouts):
            m["allOrders"] = compare(key, read_day(g, date, facts, [lay for _, lay in layouts]))
            print("  " + line(f"with all {len(layouts)} orders", m["allOrders"]))
        if a.variants:
            m["variants"] = []
            for radius, gap in VARIANTS:
                v = compare(key, read_day(g, date, facts, then, radius, gap))
                s = v["joins"]["stitched"]
                m["variants"].append({"radius": radius, "gap": gap, **s, "missed": v["joins"]["missed"],
                                      "runs": v["runs"]["guess"]})
                print(f"  radius {radius:.0f} m, layover up to {gap // 60} min: stitched {s['right']} right, "
                      f"{s['wrong']} wrong, missed {v['joins']['missed']}, runs {v['runs']['guess']}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print(f"wrote {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
