# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's stops with no platform, and the stop points no source settles, for review (#967):
two review sets with a card a stop, keyed by the stop's ID, and their answers into data/truth.json
(docs/decisions/2026-12-01-world-and-service.md, "What is flagged").

    python -P -E tools/city_platforms.py               # first: data/city.platforms.json and data/city.stops.json
    python -P -E tools/city_stops_review.py            # reports/review/city-platforms.json, city-stop-points.json,
                                                       # city-platforms-undrawn.json
    python -P -E tools/city_stops_review.py --import   # the answers (reports/reviews/line*.json) into data/truth.json

**The stops with no platform** (city-platforms.json, kind "stop with no platform"; tools/city_platforms.py --flags):
pinned at the timetable's point (orange), with the stop's sign (red; yellow where the maintainer placed it), OSM's
stop position of its name on its track (blue) and the front a street-level stretch counts back from (white: the
stop's sign, else the timetable's point on the track). A card asks the stop's type and its platform (the maintainer,
2026-12-01): a platform OSM lacks, by its two ends placed on the map; a street-level stop with its sign on the sidewalk,
by its two ends or one to four T3 cars; the timetable's point wrong, by the stop's sign placed; or not built yet. The
nearest OSM platform is not shown: it is often the other direction's. The maintainer's word on a stop in
data/truth.json `stopPlaces` is on its card, with only the answers left (KNOWN); a stop it settles gets none.

A stop with a platform bound that gives it no ends along its track (data/city.placement.json: no `p0`; the bound
platform lies off its stop point) gets the same card, the bound platform's ends in blue (#1058).

**The stop points** (city-stop-points.json, kind "stop point"): which point is where the front stops, by class:
- `far`: the stop's point (the survey's sign, at Lazarská A the rule's) over stop_points.ASK m from its reference: a
  card each;
- `none`: a stop on a platform with no point (one with no platform is the first set's);
- `osm`, `rule`: no sign along the platform, so OSM's stop position, else the rule's point at the platform's front end:
  by rule and sample (#729), SAMPLE cards a class chosen by the stop's ID, the rest following the rule; one answer
  against a class's rule asks every stop of the class, and so does the maintainer's word (ASK_ALL: both classes);
- `track`: a point on the track with no place of the sign beside it (a pin or the timetable's point answered in the
  five lines' review, a survey sign within 1.5 m of the track's centre): every stop, the sign placed where it stands.
A card offers the survey's sign, OSM's stop position, the timetable's point on the track and the platform's front
end where it has them, and a mark placed on the map.

**The platforms the survey does not draw** (city-platforms-undrawn.json, kind "platform the survey does not draw",
#1058): a card for each stop whose own platform OSM draws while the survey has no platform, island or sidewalk at its
middle (data/city.placement.json `strip`, tools/stop_platform.py: the build would lay a raised strip there), pinned at
the timetable's point with the ends of OSM's platform (blue). It asks what is there: a raised platform, the ground
beside the track, or a street-level stop; the answer is a fact of data/truth.json `stopPlatforms`, which
tools/city_placement.py reads, and the stop gets no card again.

**The import** takes each card's newest answer, wherever it was saved (the sets open on line LINE's page; an answer is
found by its kind and the stop's ID in every line's answers); unsure ones, those whose points were not all placed and
those given on a card whose pin has moved since (MOVED) are held. A note goes with the fact. It writes, each fact
citing its answer:
- a stop point: `stopSigns` by place (`x`, `y`, `how`; `id`, `stop`, `code`: the stop asked for; `class`; what the
  sources said there: `gtfs`, `osm_node`, `pin`, `pinFrom`), which tools/stop_points.py takes as a placed sign;
- a platform: `cityPlatforms` (`ends`, or `front` and `cars`; `type` "platform" or "street"; `feed`), which
  tools/city_platforms.py reads as a platform of the world beside OSM's;
- a misplaced stop or one not built: `stopPlaces` by the stop's ID (the service's key), with the timetable's point
  then (`feed`); a misplaced stop's sign into `stopSigns` too, unless a point of the world stands within SAME m.
An answer replaces the facts its card's set wrote for that stop before.
"""
import argparse
import glob
import hashlib
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISSUE = 967
# the page the sets open on: the review page shows a line's world, and a city card off it shows the orthophoto (Layers)
# and its marks on the line's terrain at its edge; line 17 runs through the centre, north to south
LINE = "17"
SETS = {"platforms": "city-platforms.json", "points": "city-stop-points.json", "undrawn": "city-platforms-undrawn.json"}
KIND = {"platforms": "stop with no platform", "points": "stop point", "undrawn": "platform the survey does not draw"}
ISSUES = {"undrawn": 1058}   # (a set of another issue than ISSUE)
SAMPLE = 10     # cards a class of the stop points by rule (#729: 10-20)
MOVED = 0.5     # m: an answer given on a card whose pin lies this far from the card's now is held (another build's)
SAME = 2.0      # m: a misplaced stop's placed sign this near a point of the world is that point (tools/stop_points.py SAME)
OSM_C, GTFS_C, FRONT_C, SIGN_C, PLACED_C = "#3e9dff", "#ff9e31", "#ffffff", "#ff3b30", "#ffd60a"

# the stops with no platform: the answers, and how many points each places on the map
PLATFORM2 = "a platform OSM lacks: place its two ends"
STREET2 = "street-level, its sign on the sidewalk: place its two ends"
CARS = {f"street-level, {n} T3 car{'s' if n > 1 else ''} back from the white mark": n for n in (1, 2, 3, 4)}
MISPLACED = "the timetable's point is wrong: place the stop's sign"
NOT_BUILT = "not built yet"
UNSURE = "unsure"
PLACES = {PLATFORM2: 2, STREET2: 2, MISPLACED: 1}
EVERY = [PLATFORM2, STREET2, *CARS, MISPLACED, NOT_BUILT, UNSURE]
# the maintainer's word in data/truth.json stopPlaces: what a card says, and the answers it leaves (none: no card)
KNOWN = {"new": ("built, not in OSM yet", [PLATFORM2, UNSURE]),
         "street": ("on the road, no platform", [STREET2, *CARS, UNSURE]),
         "diversion": ("a diversion's stop", EVERY),
         "misplaced": ("the timetable's point is wrong", None),
         "not built": ("not built yet", None),
         "osm": ("OSM's platform is misdrawn, corrected there", None)}

# the platforms the survey does not draw: the answers, and the kind each says (data/truth.json stopPlatforms)
RAISED = "a raised platform where OSM draws it (between the blue marks)"
GROUND = "no platform of its own: the sidewalk or paving beside the track is the platform"
STREET = "street-level: boarding from the road, across a lane"
UNDRAWN = {RAISED: "platform", GROUND: "ground", STREET: "street"}

# the stop points: the answers, and the source each names (`how` in the fact)
SIGN = "the survey's sign (red)"
OSM = "OSM's stop position (blue)"
GTFS = "the timetable's point (orange)"
FRONT = "the platform's front end (white)"
OWN = "my own mark: place it on the map"
HOW = {SIGN: "the survey's sign", OSM: "OSM's stop position", GTFS: "the timetable's point", FRONT: "the platform's front end",
       OWN: "placed on the map"}
RULES = {"far": "the survey's sign is taken up to 5 m from the stop's reference (the maintainer, 2026-12-01); farther, asked",
         "none": "no point along the stop's platform: asked",
         "osm": "no survey sign along the platform: OSM's stop position on its track is where the front stops",
         "rule": "neither a survey sign nor OSM's stop position along the platform: the front stops 0.5 m inside its front end",
         "track": "a point on the track with no sign's place beside it (a pin or the timetable's point answered in the five "
                  "lines' review, a survey sign within 1.5 m of the track's centre): asked, the sign placed where it stands"}
CONFIRMS = {"osm": OSM, "rule": FRONT}   # the answer that keeps a class's rule
# classes asked stop by stop though their sample keeps the rule: a point on the track, OSM's stop position or the rule's
# (the maintainer, 2026-12-01, #967: "let me show those 24 stops in reviews too", after own marks 0.4-3.8 m from OSM's
# at the ten sampled; OSM's and the timetable's points are on the track, the survey's sign has its place beside it, and
# the sign is to be placed where it stands on the platform or the sidewalk)
ASK_ALL = {"osm", "rule"}


def rounded(p):
    return [round(float(p[0]), 2), round(float(p[1]), 2)]


def load(root=ROOT):
    """(the world's file, the stops' file, the tracks, Beside) of one build of the graph."""
    import city_platforms as C
    import track_paths
    docs = {}
    for name in ("city.platforms.json", "city.stops.json", "city.graph.json", "city.speeds.json"):
        with open(os.path.join(root, "data", name), encoding="utf-8") as f:
            docs[name] = json.load(f)
    W, S, g, sp = docs.values()
    if not W["graph"] == S["graph"] == sp["graph"] == g["build"]:
        sys.exit("data/city.platforms.json, city.stops.json and city.speeds.json are not of the graph's build: "
                 "tools/city_platforms.py first")
    T = track_paths.Tracks(g, sp["dir"])
    return W, S, T, C.Beside(T)


def named_positions(frame):
    """{name: [(x, y, OSM node)]}: the extract's tram stop positions."""
    from stop_signs_review import stop_positions
    out = {}
    for name, lat, lon, nid in stop_positions():
        x, y = (float(v) for v in frame.xy(lat, lon))
        out.setdefault(name, []).append((x, y, nid))
    return out


def track(st, W, T, beside):
    """(path, lo, hi, s0, s1) a stop is measured along, as tools/stop_points.py bind does: its platform's (s0, s1 its
    ends), else its point's track, else the track nearest its point; None off every track."""
    import platform_match as pm
    import shapely
    import stop_points as sp
    pl = W["platforms"][st["platform"]] if st["platform"] is not None else None
    on = pm.nearest_path([q[:2] for q in pl["p"]], beside) if pl else None
    if on:
        rt, (_, s0, s1, _) = on
        return rt, s0 - sp.BACK - sp.ALONG, s1 + pm.AHEAD + sp.ALONG, s0, s1
    if st.get("point") is not None:
        rt = T.path(W["points"][st["point"]]["edge"])[0]
    else:
        near = T.near([st["q"]], 10.0)
        if not near:
            return None
        rt = T.path(min(near, key=lambda e: T.lines[e].distance(shapely.Point(st["q"]))))[0]
    g0, _ = rt.nearest(*st["q"])
    return None if g0 is None else (rt, g0 - sp.NAMED, g0 + sp.NAMED, None, None)


def sources_at(st, W, T, beside, named):
    """What a card of the stop shows: {gtfs: the timetable's point on its track, osm: (x, y, node) of OSM's stop position
    of its name on the track nearest that, front: the platform's front end, rule: the rule's point, point: its point};
    None off every track."""
    import stop_points as sp
    tr = track(st, W, T, beside)
    if tr is None:
        return None
    rt, lo, hi, s0, s1 = tr
    gs, _ = sp.nearest_in(rt, *st["q"], lo, hi)
    if gs is None:
        return None
    osm = None
    for x, y, nid in named.get(st["name"], ()):
        s, d = sp.nearest_in(rt, x, y, lo, hi)
        if s is not None and d < sp.ON_TRACK and abs(s - gs) < sp.NAMED and (osm is None or abs(s - gs) < osm[0]):
            osm = (abs(s - gs), x, y, nid)
    out = {"gtfs": rounded(rt.at(gs)), "osm": osm and (round(osm[1], 2), round(osm[2], 2), osm[3]),
           "point": W["points"][st["point"]] if st.get("point") is not None else None}
    if s1 is not None:
        out["front"], out["rule"] = rounded(rt.at(s1)), rounded(rt.at(max(s0, s1 - sp.END)))
    return out


def point_mark(p):
    """A stop's point as a mark: (x, y, label, colour), at its pole where a source gives one."""
    x, y = p.get("at") or p["on"]
    label, color = {"truth": ("your placed sign (data/truth.json)", PLACED_C), "dtm": ("the survey's sign", SIGN_C),
                    "osm": ("OSM's stop position", OSM_C), "rule": ("the platform's front end (the rule)", FRONT_C)}[p["src"]]
    return {"x": x, "y": y, "label": label, "color": color}


def platform_card(st, at, known, bound=None):
    """A card for a stop with no platform: its type and its platform (KNOWN: the maintainer's word on it). `bound`: the
    OSM platform bound to it that gives it no ends along its track (#1058): its two ends are shown, and the card says so."""
    word, opts = KNOWN.get(known.get("kind"), (None, EVERY)) if known else (None, EVERY)
    marks = [{"x": st["q"][0], "y": st["q"][1], "label": "the timetable's point", "color": GTFS_C}]
    if at["point"]:
        marks.append(point_mark(at["point"]))
    if at["osm"] and not (at["point"] and at["point"]["src"] == "osm"):
        marks.append({"x": at["osm"][0], "y": at["osm"][1], "label": "OSM's stop position", "color": OSM_C})
    front = at["point"]["on"] if at["point"] else at["gtfs"]
    if any(o in CARS for o in opts):
        marks.append({"x": front[0], "y": front[1], "label": "the front a street-level stretch counts back from", "color": FRONT_C})
    said = f" The maintainer: {word} ({known['source'].split(':')[0]})." if word else ""
    why = "the timetable's stop has no OSM platform beside its track."
    if bound:
        a, b = max(((q, r) for q in bound["p"] for r in bound["p"]), key=lambda e: math.dist(e[0][:2], e[1][:2]))
        marks += [{"x": q[0], "y": q[1], "label": "the OSM platform bound to it, an end", "color": OSM_C} for q in (a, b)]
        why = (f"the OSM platform bound to it (way {bound.get('way')}, blue) does not lie along its stop point, so the stop "
               f"has no platform ends along its track.")
    # (the question as the card's answers put it)
    ask = [text for have, text in ((PLATFORM2 in opts, "A platform OSM lacks: place its two ends."),
                                   (STREET2 in opts, "Street-level, its sign on the sidewalk: its two ends, or its length "
                                                     "in T3 cars back from the white mark."),
                                   (MISPLACED in opts, "The timetable's point wrong: place the stop's sign.")) if have]
    return {"kind": KIND["platforms"], "id": st["id"], "title": f"{st['name']} {st['code']}", "x": st["q"][0], "y": st["q"][1], "stop": st["name"],
            "code": st["code"], "lines": st["lines"], "status": "review", "mag": 1, "pick": True, "marks": marks,
            "options": opts, "place_options": {o: n for o, n in PLACES.items() if o in opts}, "front": rounded(front),
            # (a page before #967 reads one answer that places a point, `place_option`)
            **({"place_option": MISPLACED} if MISPLACED in opts else {}),
            "info": f"{st['name']} {st['code']} ({st['id']}; lines {', '.join(st['lines'])}): {why}{said} "
                    f"{'What kind of stop is it? ' if len(ask) > 1 else ''}{' '.join(ask)}"
                    + ("" if bound else " (The nearest OSM platform is not shown: it is often the other direction's.)")}


def point_card(st, at, cls, members):
    """A card for a stop's point: which source is where the front stops."""
    p = at["point"]
    pts, marks = {}, []
    if p and p["src"] == "dtm":
        pts[SIGN] = rounded(p.get("at") or p["on"])
        marks.append({"x": pts[SIGN][0], "y": pts[SIGN][1], "label": "the survey's sign", "color": SIGN_C})
    osm = (*p["on"], None) if p and p["src"] == "osm" else at["osm"]
    node = at["osm"][2] if at["osm"] and osm and math.dist(osm[:2], at["osm"][:2]) < 1.0 else None
    if osm:
        pts[OSM] = rounded(osm[:2])
        marks.append({"x": pts[OSM][0], "y": pts[OSM][1], "label": "OSM's stop position", "color": OSM_C})
    pts[GTFS] = at["gtfs"]
    marks.append({"x": at["gtfs"][0], "y": at["gtfs"][1], "label": "the timetable's point (on the track)", "color": GTFS_C})
    if "rule" in at:
        pts[FRONT] = at["rule"]
        marks.append({"x": at["rule"][0], "y": at["rule"][1], "label": "the platform's front end", "color": FRONT_C})
    pin = rounded(p["on"]) if p else at["gtfs"]
    src_now = ("your answer in the five lines' review, at a pin on the track" if p and p["src"] == "truth"
               else "the survey's sign, within 1.5 m of the track's centre")
    if cls == "track":   # (no source to pick: the sign's place is what is asked)
        pts = {}
        marks.insert(0, {"x": pin[0], "y": pin[1], "label": "the point now, on the track",
                         "color": PLACED_C if p["src"] == "truth" else SIGN_C})
    now = p and {"dtm": "the survey's sign (red)", "osm": "OSM's stop position (blue)",
                 "rule": "the rule's point at the platform's front end (white)"}.get(p["src"])
    why = {"far": f"its point, {now}, lies {st.get('far')} m along the track from "
                  f"{'OSM' if st.get('ref') == 'osm' else 'the timetable'}'s point: rebuilt since 2024, or another stop's?",
           "none": "no point stands along its platform.",
           "osm": f"no survey sign along its platform, so OSM's stop position (blue) by rule: one of a sample of the "
                  f"class's {members}; is that where the front stops?",
           "rule": f"neither a survey sign nor OSM's stop position along its platform, so the rule's point 0.5 m inside its "
                   f"front end (white): one of a sample of the class's {members}; is that where the front stops?",
           "track": f"its point lies on the track ({src_now}), with no place of the sign beside it. Place the sign where it "
                    f"stands, on the platform or the sidewalk."}[cls]
    return {"kind": KIND["points"], "id": st["id"], "title": f"{st['name']} {st['code']}", "x": pin[0], "y": pin[1],
            "stop": st["name"], "code": st["code"],
            "lines": st["lines"], "class": cls, "status": "review", "mag": st.get("far", 1), "pick": True, "marks": marks,
            "options": [*pts, OWN, UNSURE], "place_options": {OWN: 1}, "place_option": OWN, "points": pts, "feed": st["q"],
            "pinFrom": p["src"] if p else "gtfs", **({"osm_node": node} if node else {}),
            "info": f"{st['name']} {st['code']} ({st['id']}; lines {', '.join(st['lines'])}): {why}"
                    + ("" if cls == "track" else " Pick the point that is right, or place your own mark.")}


def keeps(f, cls, st, W, T, beside, named):
    """Whether a sample's answer keeps its class's rule: it names the rule's point, or its point lies within
    stop_points.ASK m of it along the stop's track (the maintainer's own marks beside OSM's stop position, 0.4-3.8 m
    along it at all nine of the first sample, 2026-12-01: within the 5 m the survey's sign is taken without asking)."""
    import stop_points as sp
    if f["how"] == HOW[CONFIRMS[cls]]:
        return True
    at = sources_at(st, W, T, beside, named) if st else None
    ref = at and (at["osm"][:2] if cls == "osm" and at["osm"] else at.get("rule") if cls == "rule" else None)
    if not ref:
        return False
    rt = track(st, W, T, beside)[0]
    s_f, s_r = rt.nearest(f["x"], f["y"])[0], rt.nearest(*ref)[0]
    return s_f is not None and s_r is not None and abs(s_f - s_r) <= sp.ASK


def sampled(stops):
    """The stops in a fixed order of their IDs' hashes: a sample that stays as it was when the timetable changes."""
    return sorted(stops, key=lambda s: hashlib.sha1(s["id"].encode()).hexdigest())


def undrawn_cards(W, S, placement, truth):
    """A card for each stop whose own platform OSM draws and the survey does not (data/city.placement.json `strip`,
    tools/stop_platform.py: the page would draw a strip of its own there), unless the maintainer said what it is
    (data/truth.json stopPlatforms). A stop with no platform bound is the first set's."""
    said = {f["id"] for f in truth.get("stopPlatforms", {}).get("stops", [])}
    by = {st["id"]: st for st in S["stops"]}
    out = []
    for rec in placement.get("stops", []):
        st = by.get(rec["id"])
        if "strip" not in rec or st is None or st.get("platform") is None or st["id"] in said:
            continue
        pl = W["platforms"][st["platform"]]
        a, b = max(((p, q) for p in pl["p"] for q in pl["p"]), key=lambda e: math.dist(e[0][:2], e[1][:2]))
        marks = [{"x": st["q"][0], "y": st["q"][1], "label": "the timetable's point", "color": GTFS_C},
                 *({"x": q[0], "y": q[1], "label": "OSM's platform, an end", "color": OSM_C} for q in (a, b))]
        out.append({"kind": KIND["undrawn"], "id": st["id"], "title": f"{st['name']} {st['code']}", "x": st["q"][0], "y": st["q"][1],
                    "stop": st["name"], "code": st["code"], "lines": st["lines"], "status": "review", "mag": 1, "pick": True,
                    "marks": marks, "options": [*UNDRAWN, UNSURE], "way": pl.get("way"),
                    "width": [rec["strip"][2], rec["strip"][3]],
                    "info": f"{st['name']} {st['code']} ({st['id']}; lines {', '.join(st['lines'])}): OSM draws a platform here "
                            f"(way {pl.get('way')}), and the survey has no platform, island or sidewalk at its middle. The build "
                            f"would lay a raised strip {rec['strip'][2]}-{rec['strip'][3]} m right of the track along it. What "
                            f"is there?"})
    return out


def cards(W, S, T, beside, truth, named, no_ends=()):
    """(the stops with no platform's cards, the stop points' cards, the stop points' classes). `no_ends`: the IDs of
    the stops whose record has no platform ends (data/city.placement.json, no `p0`): one with a platform bound gets a
    card of the first set too (#1058: 4 on graph dc3f5662, Bílá Hora C, Královka G, Nádraží Braník D, Divoká Šárka C)."""
    places = {f["id"]: f for f in truth.get("stopPlaces", {}).get("stops", [])}
    given = {f["id"] for f in truth.get("cityPlatforms", {}).get("platforms", [])}
    signs = [f for f in truth.get("stopSigns", {}).get("signs", []) if f.get("id")]
    answered = {f["id"] for f in signs}
    a, b, by = [], [], {"far": [], "none": [], "osm": [], "rule": [], "track": []}
    for st in S["stops"]:
        k = places.get(st["id"], {}).get("kind")
        if k and KNOWN.get(k, (None, None))[1] is None:
            continue   # (settled by the maintainer's word)
        if st["platform"] is None:
            if st["id"] in given:
                print(f"  ! {st['name']} {st['code']} ({st['id']}): its platform is given (cityPlatforms) and binds no stop")
            elif (at := sources_at(st, W, T, beside, named)) is not None:
                a.append(platform_card(st, at, places.get(st["id"])))
            continue
        if st["id"] in no_ends and st["id"] not in given and (at := sources_at(st, W, T, beside, named)) is not None:
            a.append(platform_card(st, at, places.get(st["id"]), W["platforms"][st["platform"]]))
        p = W["points"][st["point"]] if st.get("point") is not None else None
        cls = ("far" if "far" in st else "none" if p is None else p["src"] if p["src"] in ("osm", "rule")
               else "track" if not p.get("at") else None)
        if cls and st["id"] not in answered:
            by[cls].append(st)
    classes = []
    stops = {s["id"]: s for s in S["stops"]}
    for cls, members in by.items():
        done = [f for f in signs if f.get("class") == cls]
        against = [f for f in done if cls in CONFIRMS and not keeps(f, cls, stops.get(f["id"]), W, T, beside, named)]
        ask = members if cls not in CONFIRMS or against or cls in ASK_ALL else sampled(members)[:max(0, SAMPLE - len(done))]
        for st in ask:
            at = sources_at(st, W, T, beside, named)
            if at is not None:
                b.append(point_card(st, at, cls, len(members) + len(done)))
        classes.append({"class": cls, "rule": RULES[cls], "stops": len(members) + len(done), "answered": len(done),
                        "against": len(against), "cards": len(ask)})
    return a, b, classes


def write_sets(root=ROOT):
    from geo import Frame
    W, S, T, beside = load(root)
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    pp = os.path.join(root, "data", "city.placement.json")
    placement = json.load(open(pp, encoding="utf-8")) if os.path.exists(pp) else {}
    if placement.get("graph") not in (None, S["graph"]):
        sys.exit("data/city.placement.json is not of the graph's build: tools/city_placement.py first")
    no_ends = {r["id"] for r in placement.get("stops", []) if "band" in r and r.get("p0") is None}
    a, b, classes = cards(W, S, T, beside, truth, named_positions(Frame()), no_ends)
    u = undrawn_cards(W, S, placement, truth)
    for key, found, extra in (("platforms", a, {}), ("points", b, {"classes": classes}), ("undrawn", u, {})):
        path = os.path.join(root, "reports", "review", SETS[key])
        if not found:   # (no set without a card)
            if os.path.exists(path):
                os.remove(path)
            print(f"{SETS[key]}: no card")
            continue
        title = {"platforms": "The city's stops with no platform: their type and platform",
                 "points": "The city's stop points: where the front stops",
                 "undrawn": "The platforms OSM draws and the survey does not: what is there"}[key]
        with replacing(path, "w", encoding="utf-8", newline="\n") as fh:   # (LF on every system, as the repository keeps it)
            json.dump({"schema": 1, "issue": ISSUES.get(key, ISSUE), "line": LINE, "graph": S["graph"], "title": title, **extra,
                       "findings": found}, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        print(f"{SETS[key]}: {len(found)} cards: " + ", ".join(f"{c['stop']} {c['code']}" for c in found))
    for c in classes:
        print(f"  {c['class']}: {c['stops']} stops, {c['answered']} answered ({c['against']} against the rule), {c['cards']} cards")


def write_section(p, key, section):
    """data/truth.json's `key` section, the rest of the file as it is (as tools/stairs_review.py write_truth)."""
    with open(p, encoding="utf-8") as f:
        text = f.read()
    before = json.loads(text)
    k = f'\n "{key}": '
    body = json.dumps(section, ensure_ascii=False, indent=1).replace("\n", "\n ")
    if k in text:
        i = text.index(k) + len(k)
        text = text[:i] + body + text[json.JSONDecoder().raw_decode(text, i)[1]:]
    else:
        text = text.rstrip()[:-1].rstrip() + "," + k + body + "\n}\n"
    after = json.loads(text)
    assert after[key] == section
    assert {a: v for a, v in after.items() if a != key} == {a: v for a, v in before.items() if a != key}
    with replacing(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def newest_answers(folder, kind, found):
    """{stop ID: the newest answer} of the cards `found` ({ID: card}) in every line's answers."""
    out = {}
    for path in sorted(glob.glob(os.path.join(folder, "line*.json"))):
        with open(path, encoding="utf-8") as f:
            a = json.load(f)
        items = a.get("items", a) if isinstance(a, dict) else a
        for r in (items.values() if isinstance(items, dict) else items):
            if r.get("kind") == kind and r.get("id") in found and r.get("v"):
                if r["id"] not in out or r.get("t", 0) > out[r["id"]].get("t", 0):
                    out[r["id"]] = r
    return out


def facts_of(key, card, r, world_points=()):
    """{section: [facts]} of one answer, or a str: why it is held."""
    v, day = r["v"], time.strftime("%Y-%m-%d", time.gmtime(r["t"] / 1000)) if r.get("t") else "?"
    if v == UNSURE or v not in card["options"]:
        return "unsure" if v == UNSURE else f"not one of the card's answers ({v})"
    if math.dist((r.get("x", card["x"]), r.get("y", card["y"])), (card["x"], card["y"])) > MOVED:
        return "given on another build's card (its pin moved): ask again"
    placed = [rounded((r[f"px{s}"], r[f"py{s}"])) for s in ("", "2") if f"px{s}" in r]
    if PLACES.get(v, 1 if v == OWN else 0) > len(placed):
        return "its points were not all placed"
    source = f"maintainer, review reports/review/{SETS[key]}, {day} (#{ISSUES.get(key, ISSUE)}): {v}" + (f"; note: {r['note']}" if r.get("note") else "")
    stop = {"id": card["id"], "stop": card["stop"], "code": card["code"]}
    if key == "undrawn":
        return {"stopPlatforms": [{**stop, "kind": UNDRAWN[v], "way": card.get("way"),
                                   "survey": "no platform, island or sidewalk at the platform's middle", "source": source}]}
    if key == "points":
        x, y = placed[0] if v == OWN else card["points"][v]
        return {"stopSigns": [{"x": x, "y": y, "how": HOW[v], **stop, "class": card["class"], "gtfs": card["feed"],
                               **({"osm_node": card["osm_node"]} if card.get("osm_node") else {}),
                               "pin": [card["x"], card["y"]], "pinFrom": card["pinFrom"], "source": source}]}
    if v in (PLATFORM2, STREET2):
        return {"cityPlatforms": [{"ends": placed[:2], "type": "platform" if v == PLATFORM2 else "street", **stop,
                                   "feed": [card["x"], card["y"]], "osm": "no platform beside the stop's track",
                                   "source": source}]}
    if v in CARS:
        return {"cityPlatforms": [{"front": card["front"], "cars": CARS[v], "type": "street", **stop,
                                   "feed": [card["x"], card["y"]], "osm": "no platform beside the stop's track",
                                   "source": source}]}
    if v == NOT_BUILT:
        return {"stopPlaces": [{**stop, "kind": "not built", "feed": [card["x"], card["y"]], "source": source}]}
    out = {"stopPlaces": [{**stop, "kind": "misplaced", "at": placed[0], "feed": [card["x"], card["y"]], "source": source}]}
    if not any(math.dist(placed[0], p.get("at") or p["on"]) <= SAME for p in world_points):
        out["stopSigns"] = [{"x": placed[0][0], "y": placed[0][1], "how": HOW[OWN], **stop, "gtfs": [card["x"], card["y"]],
                             "pin": [card["x"], card["y"]], "pinFrom": "gtfs", "source": source}]
    return out


NOTES = {
    "stopPlatforms": "What stands at a stop whose platform OSM draws and the survey does not, as the maintainer said in the "
                     "review (tools/city_stops_review.py, #1058), by the timetable's stop ID; tools/city_placement.py reads "
                     "it (tools/stop_platform.py). `kind`: platform (raised, where OSM draws it: the build lays its strip), "
                     "ground (no platform of its own: the sidewalk or paving beside the track is the platform, no strip), "
                     "street (boarding from the road across a lane: a Vienna-type stop, stopTypes). `way`: OSM's platform; "
                     "`survey`: what the survey had there.",
    "cityPlatforms": "Platforms OSM lacks, as the maintainer gave them in the review of the city's stops with no platform "
                     "(tools/city_stops_review.py, #967); tools/city_platforms.py reads each as a platform of the world beside "
                     "OSM's. By place: `ends` its two ends, or `front` (the point on the track the stretch counts back from) and "
                     "`cars` T3s back along the track the way trams run (15.2 m a car, src/tram.js); x, y in the city frame "
                     "(tools/geo.py). `type`: platform (raised), or street (boarding from the road, the sign on the sidewalk: "
                     "stopTypes). `id`, `stop`, `code`: the timetable's stop it was asked for, a label (the platform is the "
                     "world's); `feed`: that stop's timetable point then; `osm`: what OSM had there.",
    "stopPlaces": "The timetable's tram stops as the maintainer knows them where the data cannot tell, by the timetable's "
                  "stop ID (the service's key: docs/decisions/2026-12-01-world-and-service.md, decision 5). `misplaced`: the "
                  "timetable's point is wrong and the stop stands at `at` (x, y in the city frame, tools/geo.py), where "
                  "tools/city_platforms.py binds it; `not built`: no platform yet; `osm`: OSM's platform is misdrawn and "
                  "corrected there; `new` (built, not in OSM yet), `street` (on the road, no platform) and `diversion` only "
                  "say so on the stop's review card (tools/city_stops_review.py). `feed`: the timetable's point when the fact "
                  "was recorded, so a timetable that moves the stop is told apart.",
}


def do_import(root=ROOT, reviews=None):
    """Each card's newest answer into data/truth.json."""
    folder = reviews or os.path.join(root, "reports", "reviews")
    truth_p = os.path.join(root, "data", "truth.json")
    with open(truth_p, encoding="utf-8") as f:
        truth = json.load(f)
    try:
        with open(os.path.join(root, "data", "city.platforms.json"), encoding="utf-8") as f:
            world_points = json.load(f)["points"]
    except OSError:
        world_points = []
    lists = {"stopSigns": truth["stopSigns"]["signs"], "cityPlatforms": truth.get("cityPlatforms", {}).get("platforms", []),
             "stopPlaces": truth.get("stopPlaces", {}).get("stops", []),
             "stopPlatforms": truth.get("stopPlatforms", {}).get("stops", [])}
    changed, n = set(), 0
    for key in ("platforms", "points", "undrawn"):
        path = os.path.join(root, "reports", "review", SETS[key])
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            found = {c["id"]: c for c in json.load(f)["findings"]}
        for i, r in sorted(newest_answers(folder, KIND[key], found).items()):
            got = facts_of(key, found[i], r, world_points)
            c = found[i]
            if isinstance(got, str):
                print(f"  held: {c['stop']} {c['code']} ({i}): {got}")
                continue
            for sec in lists:   # (the facts this set wrote for the stop before)
                keep = [f for f in lists[sec] if not (f.get("id") == i and SETS[key] in f.get("source", ""))]
                if len(keep) != len(lists[sec]) or sec in got:
                    changed.add(sec)
                lists[sec][:] = keep + got.get(sec, [])
            n += 1
            print(f"  {c['stop']} {c['code']} ({i}): {r['v']}")
    order = lambda f: (f.get("stop", ""), f.get("code", ""), f.get("id", ""))  # noqa: E731
    for sec in sorted(changed):
        if sec == "stopSigns":   # (the five lines' facts, keyed by the stop and its neighbour, first as they were)
            facts = [f for f in lists[sec] if not f.get("id")] + sorted((f for f in lists[sec] if f.get("id")), key=order)
            write_section(truth_p, sec, {**truth["stopSigns"], "signs": facts})
        else:
            items = "platforms" if sec == "cityPlatforms" else "stops"
            write_section(truth_p, sec, {"note": truth.get(sec, {}).get("note", NOTES[sec]), items: sorted(lists[sec], key=order)})
    print(f"data/truth.json: {n} answers imported ({', '.join(sorted(changed)) or 'nothing changed'})")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--import", dest="imp", action="store_true", help="the answers into data/truth.json")
    ap.add_argument("--reviews", default=None, help="the answers' folder (default reports/reviews)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.imp:
        do_import(reviews=a.reviews)
    else:
        write_sets()
    return 0


if __name__ == "__main__":
    sys.exit(main())
