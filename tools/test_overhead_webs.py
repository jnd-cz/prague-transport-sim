# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/overhead_webs.py: a junction's ropes as read, in the place of the rule's spans, and their heights (#1234)."""
import json
import math
import os
import sys
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overhead_webs as W  # noqa: E402

# two tracks along x, the first of two edges that meet at x 50; a third one at right angles far off
TRACK = [[(0.0, 0.0), (50.0, 0.0)], [(50.0, 0.0), (100.0, 0.0)], [(0.0, -3.0), (100.0, -3.0)], [(300.0, 0.0), (300.0, 50.0)]]
KNOWN = [(40.0, 8.0, False, {"sid": "ti:1", "source": "dtm-ti-wms", "label": "01 01"}), (60.0, 8.0, False, {"sid": "ti:2", "source": "dtm-ti-wms"})]


def pole(sid, x, y, *spans, source="dtm-ti-wms"):
    (e, m, side, lat), *more = spans
    return {"id": f"catenary_pole:{sid}", "kind": "catenary_pole", "x": x, "y": y, "mount": "ground", "source": source, "edge": e, "span": m,
            "side": side, "lat": lat, "style": "span", **({"also": [list(s) for s in more]} if more else {})}


def web(ropes, knots=(), posts=None):
    return {"id": "web@50,0", "name": "t", "source": "r", "knots": [list(k) for k in knots], "ropes": ropes, "posts": posts or {}, "none": []}


# a V: two poles hold the knot at (50, 5), whose rope runs on over both tracks to a post of the archive's
VEE = web([["ti:1", 0], ["ti:2", 0], [0, "dtmp:9"]], [(50.5, 5.0)], {"dtmp:9": [50.5, -9.0, "post"]})


class Apply(unittest.TestCase):
    def test_a_rope_holds_the_wires_it_crosses(self):
        out = {o["id"]: o for o in W.apply([], [VEE], TRACK, KNOWN)}
        self.assertEqual(out["catenary_rope:web@50,0:2"]["holds"], [[1, 0.5, 5.0, 1], [2, 50.5, 8.0, 1]])
        self.assertEqual([out[f"catenary_rope:web@50,0:{i}"]["holds"] for i in (0, 1)], [[], []])
        self.assertEqual([out[f"catenary_rope:web@50,0:{i}"]["tied"] for i in (0, 2)], [["pole", "knot"], ["knot", "pole"]])
        # (the supports the rule had not: DPP's with their label, the archive's post)
        self.assertEqual((out["catenary_pole:ti:1"]["label"], out["catenary_pole:dtmp:9"]["source"]), ("01 01", "dtmpoints"))
        self.assertEqual({o.get("web") for o in out.values()}, {"web@50,0"})

    def test_a_post_read_on_a_surveyed_pole_is_that_pole(self):
        # (the archive has most of DPP's poles as posts of its own: 66 of the first readings' 98 lay on one, #1234)
        for y, sid in ((8.3, "ti:1"), (8.0 + W.ONE + 0.1, "dtmp:5")):
            with self.subTest(sid):
                out = W.apply([], [web([["dtmp:5", [40.0, -1.0, "wire"]]], posts={"dtmp:5": [40.0, y, "lamp"]})], TRACK, KNOWN)
                self.assertEqual([o["id"] for o in out if o["kind"] == "catenary_pole"], ["catenary_pole:" + sid])
                self.assertEqual([o["ends"][0] for o in out if o["kind"] == W.KIND], ["catenary_pole:" + sid])

    def test_a_track_along_the_rope_and_a_switchs_two_tongues(self):
        pts = [[(0, 0), (50, 0)], [(0, 0.1), (50, 0.1)], [(20, -5), (22, 15)]]
        holds = W.Tracks(pts).holds((20.5, -6), (20.5, 6))
        self.assertEqual([(e, round(d, 1)) for e, _, d in holds], [(0, 6.0)])   # (the third runs along the rope)

    def test_an_end_at_a_wire_lies_on_the_track(self):
        out = [o for o in W.apply([], [web([["ti:1", [41.0, 0.9, "wire"]]])], TRACK, KNOWN) if o["kind"] == W.KIND]
        self.assertEqual((out[0]["line"], out[0]["holds"], out[0]["tied"]), ([40.0, 8.0, 41.0, 0.0], [[0, 41.0, 8.06, 1]], ["pole", "wire"]))

    def test_the_rules_spans_near_a_hold_go(self):
        far = 50.5 - W.REACH - 1.0
        recs = [pole("rule:a", 45, 6, (0, 45.0, 1, 6.0), source="rule:placement"), pole("rule:b", 45, -9, (0, 45.0, -1, 9.0), source="rule:placement"),
                pole("rule:c", far, 13, (0, far, 1, 13.0), (0, 46.0, 1, 13.0), source="rule:placement"),
                pole("ti:1", 40, 8, (0, 44.0, 1, 8.0)), pole("ti:7", 47, 5, (0, 47.0, 1, 5.0)), pole("ti:8", 48, 5, (0, 45.0, 1, 5.0))]
        log = Counter()
        # (a web far off is no neighbour of a pole left with no span)
        off = {**web([["dtmp:5", [300.0, 20.0, "wire"]]], posts={"dtmp:5": [305.0, 20.0, "lamp"]}), "id": "web@300,20"}
        out = {o["id"]: o for o in W.apply(recs, [off, VEE], TRACK, KNOWN, log)}
        self.assertNotIn("catenary_pole:rule:a", out)
        self.assertNotIn("catenary_pole:rule:b", out)
        c = out["catenary_pole:rule:c"]
        self.assertEqual((c["edge"], c["span"], c.get("also")), (0, far, None))
        self.assertIsNone(out["catenary_pole:ti:1"].get("edge"))    # (the web's own: its ropes hold)
        self.assertEqual(out["catenary_pole:ti:7"]["span"], 47.0)   # (a surveyed pole no rope was read at keeps its arm)
        # (its span was with one of the rule's: it stands, with none)
        self.assertEqual((out["catenary_pole:ti:8"].get("edge"), out["catenary_pole:ti:8"]["web"]), (None, "web@50,0"))
        self.assertEqual(log["the rule's supports gone"], 2)
        self.assertEqual(recs[0]["span"], 45.0)                     # (the records given are as they were)

    def test_a_support_no_source_has_leaves_its_rope_out(self):
        log = Counter()
        self.assertEqual(W.apply([], [web([["ti:99", "ti:1"]])], TRACK, KNOWN, log)[1:], [])
        self.assertEqual(log["ropes left out, their support not known"], 1)

    def test_a_surveyed_pole_goes_where_the_reading_saw_it(self):
        out = W.moved(KNOWN, [VEE, {**VEE, "moved": {"ti:2": [62.0, 9.5]}}])
        self.assertEqual(out, [KNOWN[0], (62.0, 9.5, *KNOWN[1][2:])])
        self.assertEqual(W.moved(KNOWN, [VEE]), KNOWN)

    def test_a_pole_of_the_rule_at_a_place_seen_empty_goes_with_its_spans(self):
        recs = [pole("rule:1", 5, 9, (0, 5.0, 1, 9.0), (2, 5.0, 1, 12.0), source="rule:placement"),
                pole("ti:7", 5, -9, (0, 5.0, -1, 9.0), (2, 5.0, -1, 6.0), (0, 1.0, -1, 9.0))]
        out = {o["id"]: o for o in W.apply(recs, [{**VEE, "none": [[5.5, 9.0]]}], TRACK, KNOWN)}
        self.assertNotIn("catenary_pole:rule:1", out)
        self.assertEqual(W.spans_of(out["catenary_pole:ti:7"]), [[0, 1.0, -1, 9.0]])

    def test_a_post_read_near_an_empty_place_takes_its_spans(self):
        recs = [pole("rule:1", 56, -8, (1, 40.0, -1, 8.0), source="rule:placement")]
        for none, sid in (([], "rule:1"), ([[56.0, -8.0]], "dtmp:9")):
            out = {o["id"]: o for o in W.apply(recs, [{**VEE, "none": none}], TRACK, KNOWN)}
            self.assertEqual([i for i, o in out.items() if [1, 40.0, -1, 8.0] in W.spans_of(o)], [f"catenary_pole:{sid}"])

    def test_a_pole_of_the_rule_beside_a_post_read_is_that_post(self):
        recs = [pole("rule:1", 52, -8, (1, 40.0, -1, 8.0), (1, 2.0, -1, 8.0), source="rule:placement")]
        out = {o["id"]: o for o in W.apply(recs, [VEE], TRACK, KNOWN)}
        self.assertNotIn("catenary_pole:rule:1", out)
        self.assertEqual(W.spans_of(out["catenary_pole:dtmp:9"]), [[1, 40.0, -1, 8.0]])    # (the one near the web's own hold gone)

    def test_no_web_no_change(self):
        recs = [pole("ti:1", 40, 8, (0, 44.0, 1, 8.0))]
        self.assertIs(W.apply(recs, [], TRACK, KNOWN), recs)


class Heights(unittest.TestCase):
    def heights(self, w, under=None, foot=None):
        recs = W.apply([], [w], TRACK, KNOWN)
        return W.heights(recs, lambda e, m: 200.0, lambda e, m: 5.34, under, foot)

    def test_the_ropes_lie_over_their_wires_and_the_knot_hangs_between(self):
        lines, tops = self.heights(VEE)
        self.assertEqual(set(tops.values()), {206.74})
        p, hung = lines["catenary_rope:web@50,0:2"]
        self.assertEqual([h[:3] for h in hung], [[1, 1, 0.5], [2, 2, 50.5]])
        z = p[2::3]
        self.assertEqual((z[1], z[3]), (205.64, 206.74))
        self.assertTrue(205.64 < z[0] < 206.74, z)                 # (the knot between its poles and the wire)
        for i in (0, 1):                                            # (the same height at each rope's end there)
            self.assertEqual(lines[f"catenary_rope:web@50,0:{i}"][0][-1], z[0])
        q = [(p[k], p[k + 1], p[k + 2]) for k in range(0, len(p), 3)]
        self.assertTrue(all(abs(b[2] - a[2]) <= W.SLOPE * math.dist(a[:2], b[:2]) + 0.02 for a, b in zip(q, q[1:])))

    def test_a_wire_under_a_structure_is_not_held(self):
        lines, _ = self.heights(VEE, under=lambda e, m: e == 2)
        self.assertEqual([h[1] for h in lines["catenary_rope:web@50,0:2"][1]], [1])

    def test_a_pole_on_a_slope_ties_its_ropes_over_its_foot(self):
        _, tops = self.heights(VEE, foot={"catenary_pole:ti:1": 207.0, "catenary_pole:ti:2": float("nan")})
        self.assertEqual((tops["catenary_pole:ti:1"], tops["catenary_pole:ti:2"]), (208.0, 206.74))
        _, tops = self.heights(VEE, foot={"catenary_pole:ti:1": 206.4, "catenary_pole:ti:2": 206.5})   # (clear of the wall's top, and not)
        self.assertEqual((tops["catenary_pole:ti:1"], tops["catenary_pole:ti:2"]), (206.74, 207.5))
        import tile_features
        self.assertEqual((W.CLEAR, W.RISE, W.SPAN_OVER), (tile_features.CLEAR, tile_features.RISE, tile_features.SPAN_OVER))

    def test_a_knot_close_to_a_pole_hangs_no_steeper(self):
        lines, _ = self.heights(web([["dtmp:9", 0], [0, [50.5, 0.0, "wire"]], [0, [52.0, 0.0, "wire"]]], [(50.5, 2.5)], {"dtmp:9": [50.5, 3.5, "post"]}))
        x0, y0, z0, x1, y1, z1 = lines["catenary_rope:web@50,0:0"][0]
        self.assertAlmostEqual((z0 - z1) / math.hypot(x1 - x0, y1 - y0), W.SLOPE, delta=0.011)

    def test_an_end_at_a_wire_is_one_point(self):
        lines, _ = self.heights(web([["ti:1", [41.0, 0.0, "wire"]]]))
        p, hung = lines["catenary_rope:web@50,0:0"]
        self.assertEqual((len(p), [h[0] for h in hung]), (6, [1]))


class Truth(unittest.TestCase):
    def test_every_web_read_is_whole(self):
        webs = W.read()
        self.assertEqual(len({w["id"] for w in webs}), len(webs))
        for w in webs:
            with self.subTest(w["id"]):
                self.assertIn("orthophoto", w["source"])
                for rope in w["ropes"]:
                    self.assertEqual(len(rope), 2)
                    self.assertNotEqual(rope[0], rope[1])
                    for end in rope:
                        if isinstance(end, int):
                            self.assertLess(end, len(w["knots"]))
                        elif isinstance(end, str):
                            self.assertTrue(end in w["posts"] or end.startswith(("ti:", "dtmp:", "placed:")), end)
                        else:
                            self.assertIn(end[2], ("wall", "wire"))
                self.assertEqual({v[2] for v in w["posts"].values()} - set(W.WHAT), set())
                place = [[w["knots"][e] if isinstance(e, int) else w["posts"].get(e) if isinstance(e, str) else e for e in rope] for rope in w["ropes"]]
                self.assertEqual([r for r, (a, b) in zip(w["ropes"], place) if a and b and math.dist(a[:2], b[:2]) < 0.5], [])
                # (a knot holds only where ropes pull it apart: two at least)
                n = Counter(e for r in w["ropes"] for e in r if isinstance(e, int))
                self.assertEqual([k for k in range(len(w["knots"])) if n[k] < 2], [])
        json.dumps(webs)


if __name__ == "__main__":
    unittest.main()
