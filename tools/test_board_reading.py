# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/board_reading.py: a platform's way and rows, the shadow drawn beside them, the trial's draw and the rules of a record (#1572).

    python -P -E tools/test_board_reading.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import board_reading as B  # noqa: E402

bad = 0


def check(ok, what):
    global bad
    bad += not ok
    print(("ok    " if ok else "FAIL  ") + what)


# two edges end to end, 40 m and 50 m to the east; the second runs the other way
def line_of(e):
    return (40.0, lambda m: (m, 0.0)) if e == 0 else (50.0, lambda m: (90.0 - m, 0.0))


way = B.platform_way({"p0": [0, 10.0], "p1": [0, 35.0]}, line_of)
check(way[0] == (10.0, 0.0) and way[-1] == (35.0, 0.0), "a platform on one edge runs from its rear to its front")
way = B.platform_way({"p0": [0, 20.0], "p1": [1, 20.0]}, line_of)
check(way[0] == (20.0, 0.0) and way[-1] == (70.0, 0.0) and abs(B.length(way) - 50) < 1e-6, "over two edges it takes the ends that meet")
check(B.platform_way({"p0": [0, 20.0], "p1": [1, 20.0]}, lambda e: line_of(e) if e == 0 else (50.0, lambda m: (200.0 + m, 0.0))) is None, "... and is none where they do not")

rs = B.rows(way)
check(len(rs) == 2 and rs[0][0] == -B.ENDS and abs(rs[-1][1] - 50 - B.ENDS) < 1e-6 and all(b - a <= B.ROW for a, b, _ in rs), "its rows hold it whole, none over ROW")
v = rs[0][2]
check(max(abs(p - q) for p, q in zip(v.uv(20.0, 0.0), (B.ENDS, 4.5))) < 1e-6, "the track lies at v 4.5, the platform's rear end ENDS m in")
x, y = v.place(12.0, 0.5)     # 4 m right of the track (south), 40 m behind the front
check(B.to_platform(way, x, y) == (40.0, 4.0), "a place read goes back to metres behind the front and right of the track")
check(B.to_platform(way, 75.0, 1.0) == (-5.0, -1.0), "... also past the front and left of the track")

# the sun at 45 degrees in the south: shadows fall north, up on a picture whose right is east
mast, panel = B.board_shadow(0.0, 45.0, 90.0)
check(abs(mast[1][0]) < 1e-9 and abs(mast[1][1] - B.TOP) < 1e-6 and abs(B.bar(0.0, 90.0)) < 1e-9, "with the sun along the panel the shadow has no bar")
mast, panel = B.board_shadow(90.0, 45.0, 90.0)
check(abs(mast[1][0] - B.TOP) < 1e-6 and abs(panel[2][1] - B.PANEL) < 1e-6 and abs(B.bar(90.0, 90.0) - B.PANEL) < 1e-9, "with the sun along the track the bar is the panel's width, towards the track")
check(B.board_shadow(90.0, 45.0, 90.0, -1)[1][2][1] < 0, "... or away from it")

stops = [{"id": f"{n}{c}", "name": n, "q": [i * 100, j * 10], "lines": ["1"] * (1 + i % 12)} for i, n in enumerate(map(str, range(60))) for j, c in enumerate("AB")]
stops.append({"id": "M", "name": B.NAMED[0], "q": [0, 0], "lines": ["12"]})
known = {f"{n}A": {} for n in range(20)}
usable = {s["id"] for s in stops}
got = B.chosen(stops, known, usable)
kinds = B.Counter(got.values())
check(kinds == {"known": 20, **B.CONTROLS} and got["M"] == "large", "the trial takes every known platform and the controls asked for, the named one among them")
check(got == B.chosen(stops, known, usable) and "3B" not in B.chosen(stops, known, usable - {"3B"}), "... the same each time, and none that cannot be drawn")
pictures, batches = B.shuffled(got)
check(sorted(n for b in batches.values() for n in b) == sorted(pictures) and len(pictures) == 2 * len(got), "each platform has a picture of each flight, each in one batch")
check(all(len({pictures[n][0] for n in b}) == len(b) for b in batches.values()), "no batch holds a platform twice")

good = {"n": 1, "q": "clear", "why": "", "board": "seen", "mark": {"row": "b", "foot": [3.0, 1.0], "panel": "across", "sure": "high"}, "also": [], "look": "x"}
check(not B.problems(good, 2), "a whole record passes")
for change, what in (({"mark": None}, "seen without a place"), ({"board": "none"}, "a place without a board"), ({"q": "partly"}, "hidden without a reason"),
                     ({"mark": {**good["mark"], "row": "c"}}, "a row the picture has not"), ({"mark": {**good["mark"], "foot": [3.0, 20.0]}}, "a foot off the picture"), ({"look": ""}, "no word on what was seen")):
    check(bool(B.problems({**good, **change}, 2)), f"... {what} does not")

one, near, far = (10.0, 5.0), (10.6, 5.8), (14.0, 5.0)
check(B.verdict([("april", "seen", one), ("august", "seen", near)])[0] == "board", "two readings at one place are a board")
check(B.verdict([("april", "seen", one), ("august", "seen", far)])[0] == "one" and B.unsettled([("april", "seen", one), ("august", "seen", far)]), "... at two places they are not settled")
check(B.verdict([("april", "none", None), ("august", "seen", one)])[0] == "one" and B.verdict([("april", "none", None), ("august", "seen", one), ("august", "seen", near)])[0] == "board",
      "a board of August alone wants a second reader")
check(B.verdict([("april", "seen", one), ("april", "seen", one), ("august", "seen", far), ("august", "seen", far)])[1][0][0] == "august", "of two boards read as often August's counts")
check(B.verdict([("april", "?", None), ("august", "none", None)])[0] == "none" and B.verdict([("april", "none", None), ("august", "?", None)])[0] == "?", "none is August's word: one may have been put up since April")
check(not B.unsettled([("april", "none", None), ("august", "none", None)]) and B.unsettled([("april", "none", None), ("august", "?", None)]), "readings that differ are read again")

check([B.osm_word(t) for t in ({"departures_board": "realtime"}, {"passenger_information_display": "yes"}, {"departures_board": "timetable"}, {"passenger_information_display": "no"}, {})]
      == ["yes", "yes", "no", "no", None], "OSM's timetable case is no display")
check(math.isclose(B.length([(0, 0), (3, 4)]), 5.0), "a way's length")
sys.exit(1 if bad else 0)
