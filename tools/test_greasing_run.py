# SPDX-License-Identifier: AGPL-3.0-or-later
"""The greasing car's run sheets read (tools/greasing_run.py, #1554): python -I tools/test_greasing_run.py
A made-up sheet's text out of a made-up PDF, the times over midnight and a sheet whose times run back; the platforms on a
made-up network: the shorter way, the lines' own track where two ways are about as long, a stop named again, the turn off
a stop's platforms, the last stop on the way into the depot. The file in the checkout: its form, its times, its platforms among the city's (needs data/), and the
same file again from the sheets (needs raw/reference/ and data/, else said and skipped)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import greasing_run as G  # noqa: E402

ROOT = G.ROOT


def pdf(shown):
    """a small PDF of one page: `shown` its content stream's lines, its font's codes A.. for the letters below"""
    letters = "Ab ě0123456789:"
    cmap = b"1 beginbfrange\n<41> <41> <0041>\nendbfrange\n%d beginbfchar\n" % (len(letters) - 1)
    cmap += b"".join(b"<%02X> <%04X>\n" % (0x41 + k, ord(c)) for k, c in enumerate(letters) if k) + b"endbfchar\n"
    code = {c: chr(0x41 + k) for k, c in enumerate(letters)}
    text = ("BT /F1 10 Tf\n" + "\n".join("[" + "".join(p if p.startswith("-") else "(" + "".join(code[c] for c in p) + ")" for p in line) + "] TJ" for line in shown) + "\nET").encode()
    parts = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
             b"<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>", None, b"<< /Type /Font /ToUnicode 6 0 R >>", None]
    out = b"%PDF-1.4\n"
    for i, x in enumerate(parts, 1):
        if x is None:
            z = zlib.compress(text if i == 4 else cmap)
            x = b"<< /Filter /FlateDecode /Length %d >>\nstream\n" % len(z) + z + b"\nendstream"
        out += b"%d 0 obj\n" % i + x + b"\nendobj\n"
    return out


class Sheet(unittest.TestCase):
    def test_a_sheets_text(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.pdf")
            with open(path, "wb") as f:
                f.write(pdf([["Ab", "-30", "ě", "-900", "15:08"], ["A", " ", "15:10", "-400", "15:12"], ["bb", " ", "0:01"]]))
            lines = G.pdf_lines(path)
        self.assertEqual(lines, ["Abě 15:08", "A 15:10 15:12", "bb 0:01"])
        self.assertEqual(G.rows(lines), [("Abě", 908, 908), ("A", 910, 912), ("bb", 1441, 1441)])

    def test_what_is_no_stop_and_a_sheet_running_back(self):
        self.assertEqual(G.rows(["Mazačka 5572", "A 1:00", "platí od", "B 1:02"]), [("A", 60, 60), ("B", 62, 62)])
        for bad in (["A 10:00", "B 9:59"], ["A 10:05 10:01", "B 10:06"], ["nothing here"]):
            with self.assertRaises(SystemExit):
                G.rows(bad)


class Toy:
    """A line of places by their metre, each stop's platforms one a direction; a way from a to b costs what `far` says,
    else the metres between them"""

    def __init__(self, stops, hops=(), far=None, into=None):
        self.byname, self.at, self.into = {}, {}, into or {}
        for name, ids in stops.items():
            self.byname[name] = list(ids)
            self.at.update(ids)
        self.hops, self.far = {h: {"1"} for h in hops}, far or {}

    def places(self, stop):
        return [(self.at[stop], 1, 0.0)]

    def near(self, x, y):
        return [(x, 1, 0.0)]

    def home(self, stop, depot):
        return self.into[stop, depot]

    def way(self, a, b):
        return self.far.get((a[0], b[0]), abs(a[0] - b[0]))


class Match(unittest.TestCase):
    def test_the_shorter_way_through_all_of_them(self):
        """B's second platform is nearer to A, and C lies 900 m from it: the first makes the shorter way of the three."""
        c = Toy({"A": {"A1": 0}, "B": {"B1": 300, "B2": 200}, "C": {"C1": 400}}, far={(200, 400): 900})
        self.assertEqual(G.match(["A", "B", "C"], c, {}), [("A1", 0.0), ("B1", 300), ("C1", 100)])

    def test_the_lines_own_track_where_two_ways_are_about_as_long(self):
        stops = {"A": {"A1": 0}, "B": {"B1": 300, "B2": 270}}
        self.assertEqual(G.match(["A", "B"], Toy(stops), {})[1][0], "B2")
        self.assertEqual(G.match(["A", "B"], Toy(stops, hops=[("A1", "B1")]), {})[1][0], "B1")

    def test_a_stop_named_again(self):
        """Twice: two platforms; three times: the middle one has none of its own."""
        c = Toy({"A": {"A1": 0}, "B": {"B1": 100, "B2": 200}, "C": {"C1": 300}})
        self.assertEqual([x[0] for x in G.match(["A", "B", "B", "C"], c, {})], ["A1", "B1", "B2", "C1"])
        self.assertEqual([x[0] for x in G.match(["A", "B", "B", "B", "C"], c, {})], ["A1", "B1", None, "B2", "C1"])

    def test_the_turn_off_a_stops_platforms(self):
        """Come from a stop and going back to it, it turns at the place the facts give; on the way to another, not."""
        c, places = Toy({"A": {"A1": 0, "A2": 10}, "B": {"B1": 100}, "C": {"C1": 300}}), {"B": ("loop", (150, 0))}
        self.assertEqual([x[0] for x in G.match(["A", "B", "B", "A"], c, places)][1:3], ["loop", None])
        self.assertEqual(G.match(["A", "B", "C"], c, places)[1][0], "B1")

    def test_its_day_ends_on_the_way_into_the_depot(self):
        """The last stop's nearer platform lies in the loop, 445 m from the depot; the other, 60 m further on, at its gate."""
        c = Toy({"A": {"A1": 0}, "B": {"B4": 100, "B6": 160}}, into={("B4", "D"): 445.0, ("B6", "D"): 111.0})
        self.assertEqual(G.match(["A", "B"], c, {})[-1][0], "B4")
        self.assertEqual(G.match(["A", "B"], c, {}, "D"), [("A1", 0.0), ("B6", 160)])

    def test_a_name_unknown_and_no_way(self):
        c = Toy({"A": {"A1": 0}, "B": {"B1": 100}}, far={(0, 100): None})
        for names in (["A", "X"], ["A", "B"]):
            with self.assertRaises(SystemExit):
                G.match(names, c, {})


class TheFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(G.OUT, encoding="utf-8") as f:
            cls.text = f.read()
        cls.doc = json.loads(cls.text)

    def test_its_form(self):
        d = self.doc
        self.assertEqual(G.text_of(d), self.text)
        self.assertEqual((d["format"], d["car"], len(d["rows"])), (1, 5572, 238))
        self.assertLess(len(self.text.encode()), 12000)
        with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
            facts = json.load(f)["greasingCar"]
        self.assertEqual(d["places"], {p["id"]: {"stop": p["stop"], "name": p["name"], "at": p["at"]} for p in facts["places"]})
        self.assertEqual((d["car"], d["depot"]), (facts["car"], facts["depot"]))

    def test_its_times(self):
        for col, out, back in ((1, "15:10", "23:32"), (3, "15:12", "23:05")):
            t = [x for r in self.doc["rows"] for x in r[col:col + 2]]
            self.assertEqual(t, sorted(t))
            self.assertEqual([f"{x // 60}:{x % 60:02d}" for x in (t[0], t[-1])], [out, back])
        self.assertTrue(all(len(r) == 5 for r in self.doc["rows"]))

    @unittest.skipUnless(os.path.exists(os.path.join(ROOT, "data", "city.stops.json")), "no data/city.stops.json (tools/snapshot.py data-fetch)")
    def test_its_platforms_are_the_citys(self):
        with open(os.path.join(ROOT, "data", "city.stops.json"), encoding="utf-8") as f:
            ids = {s["id"] for s in json.load(f)["stops"]}
        missing = [i + 1 for i, r in enumerate(self.doc["rows"]) if r[0] and r[0] not in ids and r[0] not in self.doc["places"]]
        self.assertEqual(missing, [])
        self.assertEqual([i + 1 for i, r in enumerate(self.doc["rows"]) if not r[0]], [50, 143, 169])

    @unittest.skipUnless(os.path.exists(os.path.join(ROOT, "data", "city.depots.json")), "no data/city.depots.json (tools/snapshot.py data-fetch)")
    def test_it_ends_at_the_platform_nearest_its_depot(self):
        """Not in the loop where line 18 waits (#1608): the greasing car stood on the waiting tram's tail there."""
        with open(os.path.join(ROOT, "data", "city.depots.json"), encoding="utf-8") as f:
            stops = json.load(f)["stops"]
        last = self.doc["rows"][-1][0]
        into = {k: dict(x.get("in", ())).get(self.doc["depot"]) for k, x in stops.items() if k.split("Z")[0] == last.split("Z")[0]}
        self.assertEqual(into[last], min(m for m in into.values() if m is not None), into)

    @unittest.skipUnless(os.path.isdir(G.RAW) and os.path.exists(os.path.join(ROOT, "data", "city.graph.json")), "no run sheets in raw/reference/ or no data/: the file not made again")
    def test_it_is_what_the_sheets_give(self):
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(ROOT, "tools", "greasing_run.py"), "--check"], capture_output=True, text=True, encoding="utf-8", timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
