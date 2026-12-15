# SPDX-License-Identifier: AGPL-3.0-or-later
"""The switch numbers' review: which fork a row of the site's register is (tools/switch_numbers_review.py, #1252), and
its answers read by tools/city_placement.py number_switches: python -P -E tools/test_switch_numbers_review.py"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import city_placement as cp  # noqa: E402
import switch_numbers_review as S  # noqa: E402
from test_city_placement import graph  # noqa: E402

ROW = """<tr><td align="center"><span class="text1b">{n}</span></td><td><span class="texteov">{place}</span></td>
<td><span class="texteov">pružné jazyky, uzamykatelná</span></td><td><span class="texteov">ne / nezřízen</span></td></tr>"""


class Frame:
    """lat, lon a thousandth of the metres."""
    def xy(self, la, lo):
        return la * 1000.0, lo * 1000.0

    def ll(self, x, y):
        return x / 1000.0, y / 1000.0


def cards(numbered=()):
    g = graph()
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "reg.html"
        p.write_text("<table>" + ROW.format(n="806", place="Újezd od Národního divadla")
                     + ROW.format(n="999", place="Nikde od Nikam")
                     + ROW.replace('<td align="center">', '<td bgcolor="#ff0000" align="center">', 1).format(n="515", place="Újezd") + "</table>",
                     encoding="utf-8")
        rows = S.register(p)
    sw = [{"id": "switch:1", "trunk": 1, "dir": 1, "at": [0, 500.0], **({"number": "806"} if "806" in numbered else {})}]
    stops = [{"name": "Újezd", "q": [480.0, 5.0]}]
    streets = [("Vítězná", [[0.0, 3.0], [480.0, 3.0]])]
    return rows, S.cards(rows, sw, cp.Net(g), g, Frame(), stops, streets, [{"n": "806", "reason": "a guess"}])


class Cards(unittest.TestCase):
    def test_the_register_and_a_card_per_row_with_forks_near_its_place(self):
        rows, (found, none) = cards()
        self.assertEqual([(r["n"], r["cancelled"]) for r in rows], [("806", False), ("999", False), ("515", True)])
        (c,) = found
        self.assertEqual((c["id"], c["number"], c["cands"][0]["switch"]), ("switchnumber:806", "806", "switch:1"))
        self.assertEqual(c["options"], ["A: the red fork", S.OFF, S.UNSURE])
        self.assertIn("Vítězná", c["info"])     # (its way in named)
        self.assertIn("a guess", c["info"])
        self.assertEqual([r["n"] for r in none], ["999"])
        self.assertEqual(cards({"806"})[1][0], [])   # (a number a fork carries: no card)

    def test_an_answer_is_a_fact_the_build_reads(self):
        import geo
        _, (found, _) = cards()
        (c,) = found
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "review").mkdir()
            (t / "reviews").mkdir()
            (t / "review" / S.SET).write_text(json.dumps({"findings": [c]}), encoding="utf-8")
            (t / "reviews" / "city.json").write_text(json.dumps({"items": {"a": {"id": c["id"], "kind": S.KIND, "v": c["options"][0], "t": 1}}}),
                                                     encoding="utf-8")
            (t / "truth.json").write_text(json.dumps({"note": "", "readers": {}}, indent=1) + "\n", encoding="utf-8")
            S.do_import(str(t / "reviews"), t / "truth.json", t / "review")
            truth = json.loads((t / "truth.json").read_text(encoding="utf-8"))
        (f,) = truth["switchNumbers"]["places"]
        self.assertEqual(f["number"], "806")
        self.assertIn("switchNumbers", truth["readers"])
        g = graph()
        recs = [{"id": "switch:1", "trunk": 1, "dir": 1, "at": [0, 500.0]}]
        real = geo.Frame
        geo.Frame = Frame
        try:
            cp.number_switches(recs, cp.Net(g), [], facts=truth["switchNumbers"]["places"])
        finally:
            geo.Frame = real
        self.assertEqual(recs[0]["number"], "806")


if __name__ == "__main__":
    unittest.main()
