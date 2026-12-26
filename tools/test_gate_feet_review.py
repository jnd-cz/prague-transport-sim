# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/gate_feet_review.py: a card a pole the maintainer placed that a gate would move far, and the answers into
data/truth.json `supportGates` `placed` (#1234).

    python -P -E tools/test_gate_feet_review.py
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_feet_review as G  # noqa: E402
import support_fit as S  # noqa: E402

TRACK = [[(x, 0.0) for x in range(0, 201, 5)]]
POINTS = [(x, y, False, {"sid": f"{x},{y}", "source": s}) for x, y, s in
          ((50, 5, "dtm-ti-wms"), (52, -5.4, "truth"), (80, 5, "dtm-ti-wms"), (80, -5, "dtm-ti-wms"), (82.5, 5.2, "truth"))]
GATES = {"note": "n", "stretches": [{"kind": "portal", "name": "here", "line": [[0, 0], [200, 0]]}]}


class Feet(unittest.TestCase):
    def fit(self, gates):
        return S.fit(POINTS, TRACK, [[]], None, gates)

    def test_a_card_a_pole_until_it_is_answered(self):
        c = G.cards(POINTS, self.fit(GATES)[1]["held"])
        self.assertEqual([(q["x"], q["y"]) for q in c], [(82.5, 5.2), (52, -5.4)])
        self.assertEqual([(m["x"], m["y"]) for m in c[1]["marks"][:2]], [(52, -5.4), (50, -5.2)])
        placed = [{"x": 82.5, "y": 5.2, "fit": False}]
        self.assertEqual(len(G.cards(POINTS, self.fit({**GATES, "placed": placed})[1]["held"], placed)), 1)

    def test_the_marks_stand_at_the_rails_height(self):
        c = G.on_deck(G.cards(POINTS, self.fit(GATES)[1]["held"]), TRACK, {"step": 2, "z": [[200000 + 10 * k for k in range(101)]]})
        self.assertEqual([(q["z"], q["marks"][0]["z"]) for q in c], [(200.41, 200.41), (200.26, 200.26)])

    def test_the_answers_let_a_pole_go_or_hold_it_and_unsure_writes_nothing(self):
        cards = G.cards(POINTS, self.fit(GATES)[1]["held"])
        with tempfile.TemporaryDirectory() as d:
            for p in ("data", "reports/review", "reports/reviews"):
                os.makedirs(os.path.join(d, p))
            truth = os.path.join(d, "data", "truth.json")

            def write(p, o):
                with open(os.path.join(d, p), "w", encoding="utf-8") as fh:
                    json.dump(o, fh, indent=1)

            def answer(*v):
                write("reports/reviews/city.json", {"items": {str(k): {"kind": G.KIND, "id": c["id"], "v": a, "t": k, "d": "2026-12-24"}
                                                              for k, (c, a) in enumerate(zip(cards, v))}})
                n = G.do_import(d)
                with open(truth, encoding="utf-8") as fh:
                    return n, json.load(fh)["supportGates"]
            write("data/truth.json", {"supportGates": GATES, "z": 1})
            write(G.SET, {"findings": cards})
            self.assertEqual(answer(G.UNSURE, G.UNSURE), (0, GATES))
            n, sec = answer(G.FIT, G.STAYS)
            self.assertEqual((n, [(q["x"], q["fit"]) for q in sec["placed"]]), (2, [(52, False), (82.5, True)]))
            out, rep = self.fit(sec)
            self.assertEqual((rep["twice"], out[1][:2], len(out)), ([4], (52, -5.4), 4))


if __name__ == "__main__":
    unittest.main()
