# SPDX-License-Identifier: AGPL-3.0-or-later
"""The maintainer's stop signs as a line's build applies them (data/truth.json `stopSigns`, #258, #670, #685), and the
extract's tram stop positions (OSM).

The five lines' review of the stop signs (#258: cards in reports/review/stop-signs-N.json, a stop and the next one,
answered into `stopSigns`) has gone: its 64 answers are in data/truth.json, and the city's stop points are asked by
tools/city_stops_review.py (#967), whose answers go to the same section by place. What stays is read by others:
tools/build_line.py takes a line's sign fact by the stop and its next (or previous) one and states it against the sign
the sources give (`sign_state`) and whether its point is a pole on the platform (`pole`); tools/fact_review.py names a
confirmed DTM sign as these answers did (`BY_SOURCE`); tools/city_platforms.py and city_signs.py read the stop
positions (`stop_positions`). The module keeps its name, which those import and the facts' `source` names."""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import sources  # noqa: E402

# The answers a fact's `how` records: the sources a card had (#310) and, before #310, the pin or the GTFS point
BY_SOURCE = {"DTM": "the DTM sign (red)", "OSM": "OSM's stop position (blue)", "GTFS": "the timetable point, GTFS (orange)"}
OPTIONS = ["sign at the pin", "sign at the timetable point (GTFS)", "unsure"]
# The answers that said the sign the build takes was right (the card's pin was the DTM sign where it had one, else
# OSM's stop position): a fact with one confirms that source; the others (placed on the map, the GTFS point) correct
# it. A placed fact matches the DTM's sign within MATCH in the plane, and only the DTM's: OSM's stop position lies on
# the track's centre line, 2-3 m across from the pole (maintainer, #670: the sign's place on the platform matters for
# the picture, not only its place along the track; within 1 m at first, then 2 m on pictures of the signs 1.3-1.6 m
# from the DTM's, which looked right at Čechova čtvrť, Malostranské náměstí, Podolská vodárna and Národní divadlo. The
# DTM is the most accurate: only facts it matches retire, and where it has no sign the answer stays).
CONFIRMS = (OPTIONS[0], BY_SOURCE["DTM"], BY_SOURCE["OSM"])
MATCH = 2.0  # m
PLACED = "placed on the map"  # (a fact the user placed on the review page's map)
POLE_AT = 0.2  # m: a fact this near a DTM sign stands at that sign (its pin was the DTM's, or the user confirmed it);
# a source this near the card's pin is the one the user saw (the pins are kept to 0.1 m)


def pole(fact, dtm):
    """Whether a fact's point is a sign's pole on the platform: the user placed it, or it is a DTM sign's point (`dtm`:
    [(x, y)]). OSM's stop position lies on the track's centre line and the GTFS point anywhere: a sign there keeps
    the game's fixed place beside the track (#685)."""
    return fact["how"] == PLACED or any(math.hypot(fact["x"] - x, fact["y"] - y) <= POLE_AT for x, y in dtm)


def sign_state(fact, chain):
    """A stopSigns fact's state against the sign the build takes without it: `chain` (source, x, y) in the city frame,
    or None (sources.fact_state; `pin` is the card's pin, recorded with the answers imported since #670). A correction
    matches only the DTM's sign (MATCH). `at` and `src`: the fact's point and the source's, for the review of a match
    (tools/fact_review.py)."""
    near = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1]) <= MATCH  # noqa: E731
    now = (chain[1], chain[2]) if chain else None
    seen = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1]) <= POLE_AT  # noqa: E731
    state = sources.fact_state((fact["x"], fact["y"]), tuple(fact["pin"]) if fact.get("pin") else None, now, near,
                               confirms=fact["how"] in CONFIRMS, unchanged=seen)
    if state == "matches" and chain[0] != "dtmpoints":
        state = "holds"
    return {"id": sources.fact_id("stopSigns", fact), "state": state, "how": fact["how"], "now": chain[0] if chain else None,
            "off": round(math.hypot(fact["x"] - now[0], fact["y"] - now[1]), 2) if now else None,
            "at": [round(fact["x"], 2), round(fact["y"], 2)], "src": [round(now[0], 2), round(now[1], 2)] if now else None}


def stop_positions():
    """[(name, lat, lon, node id)] of the extract's tram stop positions"""
    import osmium
    from osm_local import is_stop_position
    out = []
    for n in osmium.FileProcessor(os.path.join(ROOT, "raw", "osm", "praha.osm.pbf"), osmium.osm.NODE):
        if n.tags and is_stop_position(n.tags):
            out.append((n.tags.get("name", ""), n.location.lat, n.location.lon, n.id))
    return out
