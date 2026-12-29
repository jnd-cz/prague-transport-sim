# SPDX-License-Identifier: AGPL-3.0-or-later
"""The check of tools/city_placement.py (#1025, point 5): the five lines' own direction against their line files, and
the counts of their second direction.

    python -P -E tools/city_placement.py --check    # the table, and reports/city_placement.check.json with every difference

For each line its route over the graph (data/lineN.json `route.path`) is walked as the city's routes are, and what
the line file holds (`signals`, `stops`, `crossings`, at the line's s) is set beside what the city's file gives on the
same route (the signals read through their `ways` as the page reads them). A line's s and the walk's meet at the same
place on an edge (the line's drawn path runs 0.3-0.4 % longer or shorter than the graph's, tools/edge_lists.py).

Every difference has its case, the first that holds (of the inputs, those within WINDOW of it):
- `merged`: the line's walk alone gives the line's, the merged signal another (the walks through the junction decide
  differently and the record's ways do not tell this route's);
- `raw`: OSM's signals give the junction differently (its first signal or its middle over 3 m apart: the line projects
  them onto its fitted path within 30 m, the walk onto the graph's tracks);
- `stops`: a stop point or a platform's end before it differs (over 1 m, 2 m) or a stop is on one side only (the
  city's signs, platforms and stops bound per platform, tools/stop_points.py, against the line's build);
- `tram`: OSM's tram crossings, which the city reads everywhere and a line only where it has data/lineN.signals.json
  (line 17): the line's walk placed again without them gives the line's;
- `crossings`: a crossing over 2 m apart or on one side only;
- `roads`: a road's conflict over 1 m apart (the roads near the line's route against those over the graph's edges, the
  line's widened by its corridor's tram ways);
- `other`.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import city_placement as cp  # noqa: E402
import placement as pl  # noqa: E402

ROOT = cp.ROOT
CITY = os.path.join(ROOT, "reports", "city_placement.city.json")  # (the city's file as the check built it)
WINDOW = (-60.0, 120.0)   # m about a signal's s0 where its inputs are compared
SAME_AT = 0.5             # m: a stop's sign or point this near is the same (a signal's stop line: cp.PLACE_TOL, as merged)
PLAT_TOL = 2.0            # m: a platform's end this near is the same
CROSS_TOL = 2.0           # m: a crossing this near is the same


def line_pieces(data, key="path"):
    return [tuple(p) for p in data["route"][key]]


class LineMap:
    """A line's s to the walk's s, through the places of its route's pieces [edge, dir, from, to, s0, s1]."""

    def __init__(self, pieces, walk):
        self.p, self.w = pieces, walk
        self.s0 = [p[4] for p in pieces]

    def __call__(self, s):
        if s is None:
            return None
        import bisect
        k = max(0, min(bisect.bisect_right(self.s0, s) - 1, len(self.p) - 1))
        e, d, f, t, s0, s1 = self.p[k]
        u = (s - s0) / ((s1 - s0) or 1e-9)
        u = max(0.0, min(1.0, u))
        return self.w.s_of(e, f + (t - f) * u, d)


def resolve(rec, w, at=None):
    """The record as the route of walk w reads it: the way out its route takes, if listed; None where it has none. A
    signal is looked for by its s0 either way (or by the place `at`), a switch (`trunk`) by its fork the way it is faced."""
    ways = rec.get("ways")
    if not ways:
        return rec
    e, m = at or (rec["s0"] if "s0" in rec else rec["at"])
    seq = back = None
    for dd in ((rec["dir"], -rec["dir"]) if "trunk" in rec else (1, -1)):
        if any(min(w.pieces[k][2:4]) - 1e-6 <= m <= max(w.pieces[k][2:4]) + 1e-6 for k in w.on.get((e, dd), ())):
            # (up to the head's next pass: its lines, and the piece of the one this s0 speaks for)
            lines = [] if "trunk" in rec else [(*rec["at"], rec["dir"]), *map(tuple, rec.get("lines", ()))]
            s, near = w.s_of(e, m, dd), [(LINE_NEAR + 1e-6, None)]
            for le, lm, ld in lines:
                near += [(abs(w.pieces[k][4] + abs(lm - w.pieces[k][2]) - s), k) for k in w.on.get((le, ld), ())]
            own = {"lines": {(le, ld) for le, _, ld in lines}, "line": min(near, key=lambda q: q[0])[1]}
            seq, back = set(cp.ahead(w, e, dd, m, **own)), set(cp.behind(w, e, dd, m, **own))
            break
    for wy in ways:
        if "leg" in wy and (wy["leg"] is not None and seq and wy["leg"] in seq or wy["leg"] is None and not seq)                 or "from" in wy and back and wy["from"] in back:
            if wy.get("none"):
                return None
            return {**rec, **{k: v for k, v in wy.items() if k not in ("leg", "from")}}
    return rec


def on_walk(w, place, dirs=(1, -1)):
    """The walk's s at a place [edge, m], either way, or None."""
    if place is None:
        return None
    for dd in dirs:
        s = w.s_of(place[0], place[1], dd)
        if s is not None:
            return s
    return None


def walk_switches(w, switches):
    """The facing switches' records on the walk, read as its route reads them (src/placementAlong.js switches):
    [(s, record)] by s, where the walk leaves the fork's node by the record's trunk."""
    out = []
    for rec in switches:
        e, m = rec["at"]
        for k in w.on.get((e, rec["dir"]), ()):
            pe, pd, f, t = w.pieces[k][:4]
            if not (min(f, t) - 1e-6 <= m <= max(f, t) + 1e-6) or k == len(w.pieces) - 1:
                continue
            if pe * 2 + (1 if pd > 0 else 0) != rec["trunk"]:
                continue
            r = resolve(rec, w)
            if r is not None:
                out.append((w.pieces[k][4] + abs(m - f), r))
            break
    return sorted(out, key=lambda q: q[0])


# m: a head's s0 and the stop line it gives lie on one pass within this (src/placementAlong.js; 80 m apart at most on
# the timetable's routes): further, the line is another pass's
LINE_NEAR = 100.0


def walk_signals(w, signals):
    """The merged signals on the walk, read as its route reads them: [(s0, at, record)] by s0. A head stands for every
    route that passes its stop line its way (src/placementAlong.js signalRecords, the maintainer, 2026-12-24, #1607):
    where the walk's s0 speaks for no pass of it (past a fork, on another leg, or on another lap), it is read by its
    stop line, its s0 then that. `lines` are its stop lines on the other tracks that join at its fork
    (city_placement.one_head)."""
    out = []
    for rec in signals:
        s0 = on_walk(w, rec["s0"])
        own = sorted((v, (e, m)) for e, m, d in ([*rec["at"], rec["dir"]], *rec.get("lines", ()))
                     if (v := w.s_of(e, m, d)) is not None)
        given, decided = None, None

        def stands(r, s):   # (the stop line of the way read, on this pass; None: it has another)
            at = on_walk(w, r["at"])
            # (the record is for the way it was placed: the walk passes its stop line that way)
            return at if at is not None and abs(at - s) <= LINE_NEAR and w.s_of(r["at"][0], r["at"][1], r["dir"]) is not None else None
        if s0 is not None:
            line = min(own, key=lambda q: abs(q[0] - s0))[0] if own else None
            line = line if line is not None and abs(line - s0) <= LINE_NEAR else None
            r = resolve(rec, w)
            if r is None:
                decided = line
            else:
                given = stands(r, s0)
                if given is None and rec.get("lines"):
                    given = line    # (it comes by another of its lines: the head's there)
                if given is not None:
                    decided = line
                    out.append((s0, given, r))
        if own and own[0][0] != decided:
            s, place = own[0]
            r = resolve(rec, w, place)
            if r is not None and not r.get("drop"):
                at = stands(r, s)
                at = s if at is None else at
                if given is None or abs(at - given) > 0.05:
                    out.append((s, at, r))
    return sorted(out, key=lambda q: q[0])


def match(a, b, tol):
    """Pairs (i, j) of a and b (sorted numbers) nearest first within tol, and the unpaired of each."""
    pairs = sorted((abs(x - y), i, j) for i, x in enumerate(a) for j, y in enumerate(b) if abs(x - y) <= tol)
    ua, ub, out = set(range(len(a))), set(range(len(b))), []
    for _, i, j in pairs:
        if i in ua and j in ub:
            ua.discard(i)
            ub.discard(j)
            out.append((i, j))
    return out, sorted(ua), sorted(ub)


def signal_case(s0, line_in, walk_in, own_same, notram_same=False):
    """The case of a signal's difference at walk position s0 (the module's docstring)."""
    if own_same:
        return "merged"
    lo, hi = s0 + WINDOW[0], s0 + WINDOW[1]

    def inside(xs):
        return [x for x in xs if x is not None and lo <= x <= hi]
    la = [(s, c) for s, c in line_in["raw"] if s is not None and lo <= s <= hi]
    wa = [(s, c) for s, c in walk_in["raw"] if lo <= s <= hi]
    if len(la) != len(wa) or any(abs(a[0] - b[0]) > 3 or (a[1] is not None and abs(a[1] - b[1]) > 3) for a, b in zip(la, wa)):
        return "raw"
    lt, wt = inside(line_in["targets"]), inside(walk_in["targets"])
    lp, wp = inside(line_in["p0"]), inside(walk_in["p0"])
    if len(lt) != len(wt) or any(abs(a - b) > 1 for a, b in zip(lt, wt)) or len(lp) != len(wp) \
            or any(abs(a - b) > PLAT_TOL for a, b in zip(lp, wp)):
        return "stops"
    if line_in["tram"] is None and inside(walk_in["tram"]) and notram_same:
        return "tram"
    lc, wc = inside(line_in["cross"]), inside(walk_in["cross"])
    if len(lc) != len(wc) or any(abs(a - b) > CROSS_TOL for a, b in zip(lc, wc)):
        return "crossings"
    lr, wr = sorted(inside(line_in["roads"])), sorted(inside(walk_in["roads"]))
    if len(lr) != len(wr) or any(abs(a - b) > 1 for a, b in zip(lr, wr)):
        return "roads"
    return "other"


def same_signal(a, b):
    """(same stop line, same rule and flags) of two signals as dicts {at, rule, drop, demand, hang}."""
    flags = all(bool(a.get(k)) == bool(b.get(k)) for k in ("drop", "demand", "hang"))
    return abs(a["at"] - b["at"]) <= cp.PLACE_TOL and a.get("rule") == b.get("rule") and flags


def check_line(line, res, ex, ex_back):
    """The line's comparison: {signals, stops, crossings, back} with the differences listed."""
    data = json.load(open(os.path.join(ROOT, "data", f"line{line}.json"), encoding="utf-8"))
    w = ex["walk"]
    lm = LineMap(line_pieces(data), w)
    tram_xy = pl.osm_tram_signals(line)
    # the line's own inputs, as tools/placement.py read them (its build's conflicts again from its roads)
    d2 = dict(data, signals=data.get("signalsRaw") or data["signals"])
    placed, targets, _, C, R, _ = pl.place(d2, tram_xy)
    road_c = pl.route_conflicts(R, pl.widened(data.get("roads", []), data.get("tracks", [])), [], None, [], [])
    line_in = {"raw": [(lm(d["s"]), lm(d["cross"])) for d in d2["signals"]],
               "targets": [lm(t) for t in targets], "p0": [lm(st.get("p0")) for st in data["stops"] if st.get("p0") is not None],
               "tram": None if tram_xy is None else [lm(s) for s in (R.nearest(x, y)[0] for x, y in tram_xy) if s is not None],
               "cross": [lm(s) for s in data["crossings"]], "roads": [lm(c["start"]) for c in road_c]}
    wroad = cp.walk_conflicts(w, res["hits"], res["roads"], [], None, [])
    walk_in = {"raw": [(d["s"], d["cross"]) for d in ex["raw"]], "targets": list(ex["targets"]),
               "p0": [st["p0"] for st in ex["stops"] if "p0" in st],
               "tram": [s for s in (w.R.nearest(x, y)[0] for x, y in res["tram"]) if s is not None],
               "cross": list(ex["cross"]), "roads": [c["start"] for c in wroad]}
    # (the walk again without OSM's tram crossings where the line was built without them)
    if tram_xy is None:
        notram = [{"s0": d["s0"], "at": d["s"], **{k: d.get(k) for k in ("rule", "drop", "demand", "hang")}}
                  for d in res["again"](w, dict(res["ins"], tram=None))[0]]
    else:
        notram = []
    rebuilt_same = sum(1 for a, b in zip(placed, data["signals"]) if abs(a["s"] - b["s"]) < 0.05) == len(data["signals"]) == len(placed)
    # signals: the line file's against the merged file's on its route
    ls = [{"s0": lm(d.get("s0", d["s"])), "at": lm(d["s"]), "rule": d.get("rule"), "drop": d.get("drop"),
           "demand": d.get("demand"), "hang": d.get("hang"), "line_s0": d.get("s0", d["s"])} for d in data["signals"]]
    ls = [d for d in ls if d["s0"] is not None and d["at"] is not None]
    cs = [{"s0": s0, "at": at, **{k: r.get(k) for k in ("rule", "drop", "demand", "hang", "id", "ways")}}
          for s0, at, r in walk_signals(w, res["signals"])]
    own = [{"s0": d["s0"], "at": d["s"], **{k: d.get(k) for k in ("rule", "drop", "demand", "hang")}} for d in ex["signals"]]
    pairs, only_l, only_c = match([d["s0"] for d in ls], [d["s0"] for d in cs], cp.SAME)
    opairs = dict((i, j) for i, j in match([d["s0"] for d in ls], [d["s0"] for d in own], cp.SAME)[0])
    npairs = dict((i, j) for i, j in match([d["s0"] for d in ls], [d["s0"] for d in notram], cp.SAME)[0])

    def nt(i):
        return i is not None and i in npairs and same_signal(ls[i], notram[npairs[i]])
    sig = Counter()
    diffs = []
    for i, j in pairs:
        a, b = ls[i], cs[j]
        if same_signal(a, b):
            sig["same"] += 1
            continue
        own_same = i in opairs and same_signal(a, own[opairs[i]])
        case = signal_case(a["s0"], line_in, walk_in, own_same, nt(i))
        kind = "rule" if a.get("rule") != b.get("rule") else "flags" if not all(
            bool(a.get(k)) == bool(b.get(k)) for k in ("drop", "demand", "hang")) else "moved"
        sig[f"{kind}:{case}"] += 1
        diffs.append({"what": kind, "case": case, "line_s": round(a["line_s0"], 1), "line": {k: a[k] for k in ("at", "rule")},
                      "city": {k: b.get(k) for k in ("at", "rule", "id")}, "dat": round(b["at"] - a["at"], 2)})
    for i in only_l:
        a = ls[i]
        own_same = i in opairs and same_signal(a, own[opairs[i]])
        case = signal_case(a["s0"], line_in, walk_in, own_same, nt(i))
        sig[f"line only:{case}"] += 1
        diffs.append({"what": "line only", "case": case, "line_s": round(a["line_s0"], 1), "rule": a["rule"]})
    for j in only_c:
        b = cs[j]
        # (a signal the walk has only with the tram crossings: none of the walk's without them is near)
        alone = bool(notram) and not any(abs(x["s0"] - b["s0"]) <= cp.SAME for x in notram)
        case = signal_case(b["s0"], line_in, walk_in, False, alone)
        sig[f"city only:{case}"] += 1
        diffs.append({"what": "city only", "case": case, "walk_s": round(b["s0"], 1), "rule": b["rule"], "id": b["id"]})
    # stops: the line's against the city's of the same name along the route
    by_id = {s["id"]: s for s in res["stops"]}
    wst = ex["stops"]
    stc, sdiffs = Counter(), []
    used = set()
    for k, st in enumerate(data["stops"]):
        ref = lm(st.get("sign", st["s"]))
        cand = [(abs((c.get("sign", c["s"])) - ref), n) for n, c in enumerate(wst)
                if n not in used and c["name"] == st["name"] and ref is not None]
        if not cand or min(cand)[0] > 60:
            stc["line only"] += 1
            sdiffs.append({"what": "line only", "stop": st["name"], "line_s": st["s"]})
            continue
        n = min(cand)[1]
        used.add(n)
        c = wst[n]
        rec = by_id.get(c["id"])
        got = []
        tgt_l = lm(pl.stop_points([st], 1e9)[0])
        tgt_c = ex["targets"][n]
        if (st.get("sign") is None) != ("sign" not in c) or "sign" in c and abs(lm(st["sign"]) - c["sign"]) > SAME_AT:
            got.append(("sign", st.get("signSrc"), c.get("signSrc"),
                        None if st.get("sign") is None or "sign" not in c else round(c["sign"] - lm(st["sign"]), 2)))
        if tgt_l is None or abs(tgt_l - tgt_c) > SAME_AT:
            # (`end`: the line's stop point held 2 m inside its route's end, the walk's at its own)
            end = st.get("sign") is not None and st["sign"] > lm.p[-1][5] - 2 - 0.05
            got.append(("point (end)" if end else "point", None if tgt_l is None else round(tgt_c - tgt_l, 2)))
        for e in ("p0", "p1"):
            if (st.get(e) is None) != (e not in c) or e in c and abs(lm(st[e]) - c[e]) > PLAT_TOL:
                got.append((e, None if st.get(e) is None or e not in c else round(c[e] - lm(st[e]), 1)))
        if rec is not None and (st.get("vienna") is None) != (rec["vienna"] is None):
            got.append(("vienna", st.get("vienna"), rec["vienna"]))
        if bool(st.get("request")) != bool(c["request"]):
            got.append(("request", st.get("request"), c["request"]))
        if st.get("side") != c["side"]:
            got.append(("side", st.get("side"), c["side"]))
        if rec is None:
            got.append(("record", "the merged file gives this stop another walk's", None))
        if not got:
            stc["same"] += 1
        for g in got:
            stc[g[0]] += 1
        if got:
            sdiffs.append({"stop": st["name"], "id": c["id"], "line_s": st["s"], "diff": got})
    names = {st["name"] for st in data["stops"]}
    for n, c in enumerate(wst):
        if n not in used:
            # (a platform on the route's track the line does not call at: another line's, or the stop's other one)
            what = "city only (the stop's other platform)" if c["name"] in names else "city only (other lines' stop)"
            stc[what] += 1
            sdiffs.append({"what": what, "stop": c["name"], "id": c["id"], "walk_s": round(c.get("sign", c["s"]), 1)})
    # crossings: the line's against the walk's, and the city's records on the route
    lc = [lm(s) for s in data["crossings"]]
    pairs_c, only_lc, only_cc = match([x for x in lc if x is not None], list(ex["cross"]), CROSS_TOL)
    rec_s = sorted(s for c in res["crossings"] for p in c["on"] for s in [on_walk(w, p)] if s is not None)
    covered = sum(1 for x in lc if x is not None and any(abs(x - y) <= CROSS_TOL for y in rec_s))
    cross = {"line": len(lc), "walk": len(ex["cross"]), "same": len(pairs_c), "line only": len(only_lc),
             "city only": len(only_cc), "in the city's records": covered, "unmapped": sum(1 for x in lc if x is None)}
    # the second direction
    wb = ex_back["walk"]
    back = {"signals": len(walk_signals(wb, res["signals"])),
            "stops": sum(1 for s in res["stops"] if wb.s_of(s["point"][0], s["point"][1], s["dir"]) is not None),
            "crossings": len(pl.merged_crossings([s for c in res["crossings"] for p in c["on"]
                                                  for s in [on_walk(wb, p)] if s is not None])),
            "walk signals": len([d for d in ex_back["signals"] if not d.get("drop")]),
            "line pathBack stops (timetable)": None}
    return {"line": line, "rebuilt": rebuilt_same,
            "signals": {"line": len(ls), "city": len(cs), **sig}, "signal diffs": diffs,
            "stops": {"line": len(data["stops"]), "walk": len(wst), **stc}, "stop diffs": sdiffs,
            "crossings": cross, "back": back}


def routes_read(res):
    """How the merged file gives each route its own walk's signals back, read as the page reads them (resolve): the
    same decision, another (`differ`), none; by walks and by the trips over them."""
    net, out = res["net"], Counter()
    for wi, recs in res["found"].items():
        w = res["walks"][wi]
        if w.core is not None:
            continue
        got = walk_signals(w, res["signals"])
        for (e, d, m), rec in recs:
            s0 = w.s_of(e, m, d)
            near = [r for s, _, r in got if abs(s - s0) <= cp.SAME]
            k = "same" if any(cp.same_decision(r, rec, net) for r in near) else "differ" if near else "none"
            out[k] += 1
            out[k + " (trips)"] += w.trips
    return out


def table(rows):
    out = ["| line | signals: line / city | same | differ (case) | stops: line / city | same | differ (field) | "
           "crossings: line / walk | same | second direction: signals, stops, crossings |", "|" + "---|" * 10]
    for r in rows:
        s, st, c, b = r["signals"], r["stops"], r["crossings"], r["back"]
        sd = ", ".join(f"{k} {v}" for k, v in sorted(s.items()) if k not in ("line", "city", "same"))
        std = ", ".join(f"{k} {v}" for k, v in sorted(st.items()) if k not in ("line", "walk", "same") and v)
        out.append(f"| {r['line']} | {s['line']} / {s['city']} | {s.get('same', 0)} | {sd or '-'} | {st['line']} / {st['walk']} | "
                   f"{st.get('same', 0)} | {std or '-'} | {c['line']} / {c['walk']} | {c['same']} | "
                   f"{b['signals']}, {b['stops']}, {b['crossings']} |")
    return "\n".join(out)


def run(d, ins, areas, flags, lines=cp.LINES):
    extra = []
    for line in lines:
        data = json.load(open(os.path.join(ROOT, "data", f"line{line}.json"), encoding="utf-8"))
        if data.get("route", {}).get("graph") != d["graph"]["build"]:
            print(f"line {line}: its route is of graph {data.get('route', {}).get('graph')}, not {d['graph']['build']}: left out")
            continue
        extra.append((f"line {line}", [p[:4] for p in line_pieces(data)]))
        extra.append((f"line {line} back", [p[:4] for p in line_pieces(data, "pathBack")]))
    res = cp.build(d, ins, areas, flags, extra=extra)
    res["roads"], res["tram"], res["ins"] = ins["roads"], ins["tram"], ins
    cp.write(res, d["graph"], CITY)
    rows = []
    for k in range(0, len(res["extra"]), 2):
        line = res["extra"][k]["walk"].name.split()[1]
        rows.append(check_line(line, res, res["extra"][k], res["extra"][k + 1]))
    print(table(rows))
    rt = routes_read(res)
    print(f"every route's own signals as the merged file gives them back to it: {dict(rt)}")
    for r in rows:
        print(f"line {r['line']}: the line file's signals {'are' if r['rebuilt'] else 'are NOT'} its placement's again; "
              f"crossings {r['crossings']}")
    os.makedirs(os.path.dirname(cp.REPORT), exist_ok=True)
    with replacing(cp.REPORT, "w", encoding="utf-8") as fh:
        json.dump({"graph": d["graph"]["build"], "lines": rows, "routes": rt}, fh, ensure_ascii=False, indent=1)
    print(f"wrote {os.path.relpath(cp.REPORT, ROOT)}")
    return rows
