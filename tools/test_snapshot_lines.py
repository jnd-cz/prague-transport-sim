# SPDX-License-Identifier: AGPL-3.0-or-later
"""A line file from build_line.py alone is no full build: python -I tools/test_snapshot_lines.py"""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import snapshot  # noqa: E402


class Incomplete(unittest.TestCase):
    def write(self, folder, name, **keys):
        with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
            json.dump(keys, f)

    def test_a_line_without_the_later_steps_is_listed(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "line17.json", path=[1], heights={"a": 1}, platforms=[1], speed=[1], signalsRaw=[1])
            self.assertEqual(snapshot.incomplete_lines(d), {"line17.json": ["clearances"]})

    def test_a_line_without_placement_is_listed(self):
        # (tools/placement.py, #22: the signals as build_line found them beside the placed ones)
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "line17.json", heights={"a": 1}, platforms=[1], speed=[1], clearances=[1])
            self.assertEqual(snapshot.incomplete_lines(d), {"line17.json": ["signalsRaw"]})

    def test_a_full_line_and_a_sidecar_are_not(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "line17.json", heights={"a": 1}, platforms=[1], speed=[1], clearances=[1], signalsRaw=[1])
            self.write(d, "line17.geo.json", path=[1])
            self.assertEqual(snapshot.incomplete_lines(d), {})

    def test_the_retired_files_are_not_built_files(self):
        # (the line's Geoportál and feature files, no build writes them since #1145: not published from an old data/)
        with tempfile.TemporaryDirectory() as d:
            for f in ("line17.json", "line17.geo.json", "line17.bld.bin", "line17.features.json", "line17.dtm.json", "city.geo.json"):
                self.write(d, f)
            self.assertEqual(snapshot.data_names(d), ["city.geo.json", "line17.dtm.json", "line17.json"])


if __name__ == "__main__":
    unittest.main()
