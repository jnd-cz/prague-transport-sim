# SPDX-License-Identifier: AGPL-3.0-or-later
"""Survey selection for track height bins: python -I tools/test_height_survey.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import height_survey as hs  # noqa: E402
import stepcache  # noqa: E402


class Selection(unittest.TestCase):
    def test_traced_height_step_rechecks_the_window_and_rejects_an_extra_read(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ):
            root = Path(d)
            (root / "tools").mkdir()
            (root / "data").mkdir()
            for module in (stepcache, hs):
                shutil.copy(module.__file__, root / "tools")
            tool = root / "tools/line_heights.py"
            survey = root / stepcache.HEIGHT_SURVEY
            a = {"r": [[0, 0, 1], [1, 0, 1], [0, 1, 1]], "l": 0, "c": "road"}
            far = dict(a, r=[[300, 0, 0], [300, 1, 0], [301, 1, 0]])
            script = """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import height_survey
p = Path("data/city.dtm.json")
height_survey.read(p, [(0, 0)], ["road"], [])
"""
            cache = stepcache.Cache(d, str(root / "cache"))
            for extra in ("", "p.read_bytes()"):
                tool.write_text(script + extra)
                survey.write_text(json.dumps({"areas": [a]}))
                tmp = cache.tmp_record("test")
                subprocess.run(cache.command([sys.executable, "-I"], tool.name, [], tmp), cwd=root, check=True)
                rec = cache.save("test", tmp)
                self.assertEqual("height_window" in rec, not extra)
                survey.write_text(json.dumps({"areas": [a, far]}))
                self.assertEqual(bool(cache.match("test")[0]), not extra)
                survey.write_text(json.dumps({"areas": [far]}))
                self.assertIsNone(cache.match("test")[0])

    def test_cells_cover_a_ring_with_no_vertex_near_the_bin(self):
        window = {"rows": hs.cells([(-0.2, 0), (50, 25)]), "surface": ["road"], "under": ["paved"]}
        self.assertEqual(window["rows"], [[0, [-1]], [1, [2]]])
        a = {"r": [[-100, -100, 1], [100, 0, 2], [0, 100, 3]], "l": 0, "c": "road"}
        b = dict(a, l=-1, c="paved")
        self.assertEqual(hs.select([a, dict(a, l=1), b, dict(a, l=-1)], window), [a, b])

    def test_changed_surface_hole_order_or_new_nearby_area_invalidates(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / stepcache.HEIGHT_SURVEY
            path.parent.mkdir()
            a = {"c": "road", "l": 0, "r": [[0, 0, 1], [0, 10, 1], [10, 0, 1]]}
            b = dict(a, r=[[0, 0, 3], [0, 5, 3], [5, 0, 3]])
            far = dict(a, r=[[300, 0, 0], [300, 1, 0], [301, 1, 0]])

            def write(areas):
                path.write_text(json.dumps({"areas": areas}))

            write([a, b])
            t = stepcache._Tracer(d, "unused")
            with patch.object(stepcache, "_TRACERS", [t]):
                self.assertEqual(hs.read(path, [(0, 0)], ["road"], []), [a, b])
            write([far, a, b])
            self.assertTrue(hs.matches(path, t.height_window))
            for areas in ([b, a], [a], [a, b, b], [dict(a, h=[b["r"]]), b]):
                write(areas)
                self.assertFalse(hs.matches(path, t.height_window))
            path.write_text("{")
            self.assertFalse(hs.matches(path, t.height_window))


if __name__ == "__main__":
    unittest.main()
