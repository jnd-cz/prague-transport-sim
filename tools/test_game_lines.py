# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/game_lines.py: one list of the line games for the build, the menu, the nightly and the checks a change needs.
python -I tools/test_game_lines.py"""
import json
import os
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import autodeploy  # noqa: E402
import game_lines as G  # noqa: E402
import rebuild  # noqa: E402
import review_sets  # noqa: E402
import tiers  # noqa: E402


class Lines(unittest.TestCase):
    def test_no_line_is_both(self):
        self.assertFalse(set(G.LINES) & set(G.RETIRED))

    def test_the_build_the_nightly_and_the_checks_take_the_same_lines(self):
        self.assertEqual(rebuild.ALL_LINES, G.LINES)
        self.assertEqual(autodeploy.LINES.split(","), list(G.LINES))
        self.assertFalse(set(rebuild.BUILD) - set(G.LINES))

    def test_a_retired_lines_files_do_not_bring_it_back(self):
        # (its last files stay in data/ and in the manifest: the city's build reads them)
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            with open(os.path.join(root, "data", "MANIFEST.json"), "w", encoding="utf-8") as f:
                json.dump({"files": {f"line{n}.json": {} for n in ("37", "9", "17")}}, f)
            with open(os.path.join(root, "data", "lines.json"), "w", encoding="utf-8") as f:
                json.dump([{"line": "9"}, {"line": "37"}], f)
            self.assertEqual(tiers.lines(root), ["9", "17"])
            self.assertEqual(review_sets.lines_of(root), ["9"])

    def test_the_menus_index_drops_it(self):
        self.assertEqual(G.listed([{"line": "9", "km": 1}, {"line": "37"}, {"line": 37}]), [{"line": "9", "km": 1}])


if __name__ == "__main__":
    unittest.main()
