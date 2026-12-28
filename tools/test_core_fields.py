# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/core_fields.py: the properties a source reads of the simulation's objects, on made-up sources and on the
checkout's own page-side modules (#37).

    python -I tools/test_core_fields.py
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core_fields as cf  # noqa: E402


class Reads(unittest.TestCase):
    def test_reads_calls_writes_and_chains(self):
        src = """
          // game.hidden is a comment's
          const v = tram.v * 3.6, late = game.clock - game.stops[game.nextStop].sched;
          /* tram.gone */
          game.msg('x'); game.paused = true; if (game.ended === null) hud.show(tram.eq.lever, tram.eq.setLever(1));
          const url = 'https://example.org/game.html'; other.game.inner; mygame.no; eq.Ib += 1; game.score >= 3;
        """
        r = cf.reads(src)
        self.assertEqual(r["game"], {"clock": {""}, "stops": {""}, "nextStop": {""}, "msg": {"()"}, "paused": {"="},
                                     "ended": {""}, "html": {""}, "score": {""}})
        self.assertEqual(r["tram"], {"v": {""}, "eq": {""}})
        self.assertEqual(r["tram.eq"], {"lever": {""}, "setLever": {"()"}})
        self.assertEqual(r["eq"], {"Ib": {"="}})

    def test_page_side_is_three_or_document(self):
        self.assertTrue(cf.page_side("import * as THREE from 'three';"))
        self.assertTrue(cf.page_side("import { X } from 'three/addons/x.js';"))
        self.assertTrue(cf.page_side("const e = document.getElementById('a');"))
        self.assertFalse(cf.page_side("// document.title in a comment\nexport const a = 1;"))

    def test_files_named_and_who_writes(self):
        with tempfile.TemporaryDirectory() as root:
            os.mkdir(os.path.join(root, "src"))
            for name, text in (("view.js", "import * as THREE from 'three';\nx = game.clock; game.paused = true;"),
                               ("desk.js", "document.title = game.clock; game.msg('a');"),
                               ("core.js", "export const f = (game) => game.secret;")):
                with open(os.path.join(root, "src", name), "w", encoding="utf-8") as f:
                    f.write(text)
            res = cf.scan(root=root)
            self.assertEqual(res, {"game": {"clock": {"src/desk.js": "", "src/view.js": ""}, "msg": {"src/desk.js": "()"},
                                            "paused": {"src/view.js": "="}}})
            # (a file named is read whether page-side or not)
            self.assertEqual(cf.scan(["src/core.js"], root=root), {"game": {"secret": {"src/core.js": ""}}})
            self.assertEqual(cf.table(res), ["game: 3 properties, 3 read outside src/cityDrive.js",
                                             "  clock                    desk.js, view.js", "  msg                      desk.js()",
                                             "  paused                   view.js="])

    def test_the_checkout(self):
        res = cf.scan()
        # (the desk reads the game; the step's own modules are not page-side)
        self.assertIn("src/hud.js", res["game"]["clock"])
        files = {f for d in res.values() for by in d.values() for f in by}
        self.assertNotIn("src/traffic.js", files)
        self.assertNotIn("src/tram.js", files)
        self.assertIn(cf.HOST, files)


if __name__ == "__main__":
    unittest.main()
