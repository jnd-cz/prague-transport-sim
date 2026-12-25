# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/runs_answer_key.py on synthetic feeds (#1299): a day's own feed as the key, an earlier feed's guess.

    python -P -E tools/test_runs_answer_key.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import runs_answer_key as K  # noqa: E402
import test_vehicle_runs as T  # noqa: E402
import vehicle_runs as V  # noqa: E402

# (the weekend's t7 and t8 on line 2: on line 1 they would fill the hole key A leaves between t1 and t4, rule 2b)
TRIPS = {t[0]: (t[0], "R2", *t[2:]) if t[0] in ("t7", "t8") else t for t in T.TRIPS}


def released_on(path, ymd):
    """The feed at `path` rewritten as one released on `ymd` (its feed_info's first day)."""
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    info = files["feed_info.txt"].decode("utf-8-sig").splitlines()
    info[1] = info[1].replace("20260105", ymd)
    files["feed_info.txt"] = ("﻿" + "\n".join(info) + "\n").encode()
    with zipfile.ZipFile(path, "w") as z:
        for n, b in files.items():
            z.writestr(n, b)


class AnswerKey(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.facts = T.FACTS
        # the guess: the feed released on Monday, its Saturday in pieces (t1 | t7 t8 | t4) that rule 2 joins into one
        cls.guess = cls.path("guess.zip")
        T.make_feed(cls.guess, list(TRIPS.values()))
        # key A: released on Saturday, which ran t1 t4 as one run and t7 t8 as another (no stitch of its own)
        cls.key_a = cls.path("key_a.zip")
        T.make_feed(cls.key_a, [TRIPS[i] for i in ("t1", "t4", "t7", "t8", "t2", "t3", "t5", "t6", "b1")])
        released_on(cls.key_a, "20260110")
        # key B: released on Saturday, the guess's runs, t7 renamed (the key's feed numbered it anew)
        cls.key_b = cls.path("key_b.zip")
        T.make_feed(cls.key_b, [TRIPS["t1"], ("k7",) + TRIPS["t7"][1:], TRIPS["t8"], TRIPS["t4"]])
        released_on(cls.key_b, "20260110")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def path(cls, name):
        return os.path.join(cls.tmp.name, name)

    def setUp(self):
        # (the test's planar places, as tools/test_vehicle_runs.py: no map projection needed; the tool's facts)
        self.old = V.read_facts, V.places
        V.read_facts, V.places = (lambda *a, **k: self.facts), (lambda stops: T.XY)

    def tearDown(self):
        V.read_facts, V.places = self.old

    def measure(self, key, layouts=()):
        k = K.read_day(key, None, self.facts)
        return k, K.compare(k, K.read_day(self.guess, k[3], self.facts, layouts))

    def test_the_guessed_stitches_against_a_key_that_ran_otherwise(self):
        k, m = self.measure(self.key_a)
        self.assertEqual(str(k[3]), "2026-01-10")
        self.assertEqual([[t.id for t in r["trips"]] for r in k[1]], [["t1", "t4"], ["t7", "t8"]])
        # the guess: t1 -> t7 and t8 -> t4 stitched (both wrong), t7 -> t8 from its order (right); t1 -> t4 missed
        self.assertEqual(m["joins"], {"order": {"right": 1, "wrong": 0}, "stitched": {"right": 0, "wrong": 2}, "missed": 1})
        self.assertEqual((m["runs"], m["trips"]["byId"], m["keyStitches"]),
                         ({"key": 2, "guess": 1, "same": 0}, 4, 0))

    def test_a_trip_numbered_anew_is_matched_by_its_times_and_the_runs_agree(self):
        _, m = self.measure(self.key_b)
        self.assertEqual(m["trips"], {"key": 4, "guess": 4, "byId": 3, "bySignature": 1})
        self.assertEqual(m["joins"], {"order": {"right": 1, "wrong": 0}, "stitched": {"right": 2, "wrong": 0}, "missed": 0})
        self.assertEqual(m["runs"], {"key": 1, "guess": 1, "same": 1})
        self.assertEqual(m["numbers"]["same"], m["numbers"]["trips"])

    def test_a_borrowed_order_is_named_and_followed(self):
        # (an order of a Saturday-released feed holding the key's runs: the guess borrows it and gets every join)
        _, m = self.measure(self.key_a, [("sat.order.json", [["t1", "t4"], ["t7", "t8"]])])
        self.assertEqual(m["layout"], "sat.order.json")
        self.assertEqual(m["joins"], {"order": {"right": 2, "wrong": 0}, "stitched": {"right": 0, "wrong": 0}, "missed": 0})

    def test_the_command_writes_its_measures(self):
        orders = self.path("orders")
        os.makedirs(orders, exist_ok=True)
        with open(os.path.join(orders, "sat.order.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "sat.zip", "day": "20260103", "pieces": [["t1", "t4"], ["t7", "t8"]]}, f)
        # (and one released after the guess's first day, 2026-01-05: not borrowed by it, only with every order)
        with open(os.path.join(orders, "20260110-20260123-x.order.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "x.zip", "day": "20260110", "pieces": [["t1", "t7"], ["t8", "t4"]]}, f)
        out, js = io.StringIO(), self.path("m.json")
        with contextlib.redirect_stdout(out):
            K.main(["--key", self.key_a, "--guess", self.guess, "--orders", orders, "--variants", "--json", js])
        text = out.getvalue()
        self.assertIn("2026-01-10 Sat: the key key_a.zip, 4 tram trips, 2 runs", text)
        self.assertIn("guess.zip: order sat.order.json", text)
        self.assertIn("without a borrowed order", text)
        with open(js, encoding="utf-8") as f:
            got = json.load(f)["guesses"]["guess.zip"]
        self.assertEqual(got["ownOrder"]["joins"]["stitched"], {"right": 0, "wrong": 2})
        self.assertEqual((got["orders"], got["joins"]["missed"]), (1, 0))
        self.assertEqual(got["allOrders"]["layout"], "20260110-20260123-x.order.json")
        self.assertEqual(len(got["variants"]), len(K.VARIANTS))


if __name__ == "__main__":
    unittest.main(verbosity=2)
