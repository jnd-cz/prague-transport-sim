# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/junction_pairs.py: the sheets' rows, what a reader's file may say, which word holds, how two readers agree (#1505).

    python -P -E tools/test_junction_pairs.py          # no data needed
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junction_pairs as jp  # noqa: E402

INDEX = {"sheet-001.jpg": [[3, "A"], [3, "B"]], "sheet-002.jpg": [[4, "A"]]}
GOOD = {"reader": "Y", "batch": "001", "sheets": ["sheet-001.jpg"], "arms": [[3, "A", "same", "", ""], [3, "B", "changed", "works", "a fence in the left lane"]]}


class Sheets(unittest.TestCase):
    def test_rows_and_sheets_are_filled_in_order(self):
        self.assertEqual(jp.laid([], 476), [])
        self.assertEqual(jp.laid([700, 700, 700], 476), [[[0, 1], [2]]])
        self.assertEqual(jp.laid([1500] * 4, 476), [[[0], [1], [2]], [[3]]])

    def test_one_wider_than_a_sheet_has_a_row_of_its_own(self):
        self.assertEqual(jp.laid([400, 2000, 400], 476), [[[0], [1], [2]]])


class Words(unittest.TestCase):
    def refused(self, arms, word, sheets=("sheet-001.jpg",)):
        got = jp.problems({**GOOD, "sheets": list(sheets), "arms": arms}, INDEX)
        self.assertTrue(any(word in x for x in got), got)

    def test_a_good_file(self):
        self.assertEqual(jp.problems(GOOD, INDEX), [])

    def test_every_arm_once_and_none_else(self):
        self.refused(GOOD["arms"][:1], "missing: (3, 'B')")
        self.refused([*GOOD["arms"], GOOD["arms"][0]], "twice: (3, 'A')")
        self.refused([*GOOD["arms"], [4, "A", "same", "", ""]], "not on the sheets: (4, 'A')")
        self.refused(GOOD["arms"], "no sheet sheet-009.jpg", ("sheet-001.jpg", "sheet-009.jpg"))

    def test_a_change_says_why_and_what(self):
        for arm in ([3, "B", "changed", "", "x"], [3, "B", "changed", "works", ""], [3, "B", "cannot", "", ""], [3, "B", "maybe", "", "x"], [3, "B", "same", "works", ""]):
            self.refused([GOOD["arms"][0], arm], "wrong:")

    def test_the_later_file_holds_and_goes_into_the_draws(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "pairs", "read"))

            def put(name, arms):
                with open(os.path.join(d, "pairs", "read", name), "w", encoding="utf-8") as f:
                    json.dump({"arms": arms}, f)
            put("Y-001.json", [[3, "A", "cannot", "", "black"], [3, "B", "same", "", ""]])
            put("Y-002.json", [[3, "A", "same", "", ""]])
            put("Z-001.json", [[3, "B", "changed", "repainted", "a new line"]])
            with open(os.path.join(d, "draws.json"), "w", encoding="utf-8") as f:
                json.dump({"kept": 1}, f)
            self.assertEqual(jp.agreement(jp.words("Y", d), jp.words("Z", d)), (1, 0, 0, 1))
            with contextlib.redirect_stdout(io.StringIO()):
                jp.main(["--out", d, "--words", "Y", "Z"])
            with open(os.path.join(d, "draws.json"), encoding="utf-8") as f:
                doc = json.load(f)
            self.assertEqual(doc["kept"], 1)
            self.assertEqual(doc[jp.COMPARED]["Y"], [[3, "A", "same", "", ""], [3, "B", "same", "", ""]])


if __name__ == "__main__":
    unittest.main()
