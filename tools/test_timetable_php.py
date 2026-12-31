# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/timetable.php, the host's timetable archive (#1201), run under the command-line `php`.

    python -P -E tools/test_timetable_php.py

On a synthetic feed (tools/test_vehicle_runs.py's): its cut is the text tools/tram_feed.py writes and the name the page
gives it (src/timetables.js keepTimetable); its order is rule 1 on the release day (tools/vehicle_runs.py pieces);
the archive keeps the cuts that give each day its own timetable and the orders it should; `update` downloads (a local
server), and a second run finds the zip unchanged; over HTTP the script answers nothing. On the pinned feed (when
raw/ is there): the cut is data/tram.gtfs.zip's text. Without `php` on PATH the test skips (CI has it).
"""
import datetime as dt
import functools
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import serve  # noqa: E402
import tram_feed  # noqa: E402
import vehicle_runs as V  # noqa: E402
from test_vehicle_runs import TRIPS, make_feed  # noqa: E402

PHP = shutil.which("php")
SCRIPT = os.path.join(HERE, "timetable.php")
# the page's order of the cut's files when it names a feed (src/tramFeed.js: the order it keeps them in)
PAGE_ORDER = ["routes.txt", "agency.txt", "trips.txt", "stop_times.txt", "stops.txt", "calendar.txt", "calendar_dates.txt",
              "shapes.txt", "feed_info.txt"]


def php(*args, check=True):
    r = subprocess.run([PHP, "-d", "memory_limit=128M", SCRIPT, *args], capture_output=True, text=True, timeout=600)
    if check and r.returncode:
        raise AssertionError(f"php {' '.join(args)}: {r.returncode}\n{r.stdout}{r.stderr}")
    return r


def feed(path, start, end, trips=TRIPS, change=None):
    """test_vehicle_runs's feed, released on `start` (YYYYMMDD) and covering to `end`, its services to the 31st;
    `change`: (old, new) replaced in its stop times"""
    make_feed(path, trips)
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n).decode("utf-8") for n in z.namelist()}
    files["feed_info.txt"] = files["feed_info.txt"].replace("20260105,20260111", f"{start},{end}")
    files["calendar.txt"] = files["calendar.txt"].replace(",20260111", ",20260131")
    if change:
        files["stop_times.txt"] = files["stop_times.txt"].replace(*change)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, text in files.items():
            z.writestr(n, text)


def texts(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist()}


def page_name(t, start, end):
    return f"{start}-{end}-{zlib.crc32(b'\0'.join(t[n] for n in PAGE_ORDER if n in t)):08x}.zip"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(PHP, "no php on PATH: the host's PHP scripts are not run (CI runs them)")
class Archive(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "timetables")

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, name):
        return os.path.join(self.tmp.name, name)

    def index(self):
        with open(os.path.join(self.dir, "index.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_the_cut_is_the_tools_text_with_the_pages_name(self):
        src, out, ref = self.path("feed.zip"), self.path("cut.zip"), self.path("ref.zip")
        feed(src, "20260105", "20260111")
        name = php("cut", src, out).stdout.strip()
        tram_feed.cut(src, ref)
        got, want = texts(out), texts(ref)
        self.assertEqual(list(got), list(want))  # (the same files in the same order)
        self.assertEqual(got, want)
        self.assertNotIn(b"b1,", got["trips.txt"] + got["stop_times.txt"])  # (the bus is left out)
        self.assertEqual(name, page_name(got, "20260105", "20260111"))
        with zipfile.ZipFile(out) as z:
            self.assertIsNone(z.testzip())

    def test_the_order_is_rule_1_on_the_release_day(self):
        src = self.path("feed.zip")
        feed(src, "20260105", "20260111")
        php("add", src, "--dir", self.dir, "--today", "2026-01-05")
        v = self.index()["versions"][0]
        with open(os.path.join(self.dir, v["order"]), encoding="utf-8") as f:
            order = json.load(f)
        trips, _, _ = V.load(src, dt.date(2026, 1, 5))
        self.assertEqual(order["pieces"], [[t.id for t in p] for p in V.pieces(trips)])
        self.assertEqual(order["pieces"], [["t1", "t2", "t3", "t4"], ["t5", "t6"]])
        self.assertEqual(order["day"], "20260105")
        self.assertEqual(sorted(v["days"]), [f"202601{d:02d}" for d in range(5, 12)])
        self.assertEqual(v["trips"]["20260105"], 6)   # (weekday: t1-t6)
        self.assertEqual(v["trips"]["20260110"], 4)   # (Saturday: t1, t4, t7, t8)
        self.assertEqual(v["days"]["20260105"], v["days"]["20260106"])
        self.assertNotEqual(v["days"]["20260105"], v["days"]["20260110"])

    def test_the_archive_keeps_what_gives_each_day_its_timetable(self):
        a, b, c, d = (self.path(f"{x}.zip") for x in "abcd")
        feed(a, "20260105", "20260111")
        feed(b, "20260108", "20260114")                       # (the same timetable, released 3 days later)
        feed(c, "20260112", "20260118", change=("t2,06:20:00,06:20:00", "t2,06:21:00,06:21:00"))  # (t2 a minute late)
        feed(d, "20260119", "20260125")
        php("add", a, "--dir", self.dir, "--today", "2026-01-05")
        php("add", b, "--dir", self.dir, "--today", "2026-01-08")
        names = {v["start"]: v for v in self.index()["versions"]}
        # a's days 5-7 are b's too only from the 8th: a's cut stays for them, b's as the newest
        self.assertEqual({k: v["zip"] for k, v in names.items()}, {"20260105": True, "20260108": True})
        php("add", c, "--dir", self.dir, "--today", "2026-01-12")
        vs = {v["start"]: v for v in self.index()["versions"]}
        self.assertNotEqual(vs["20260112"]["days"]["20260112"], vs["20260108"]["days"]["20260112"])
        # days 5-11: a gives 5-7 and its 8-11 equal b's, so b's cut goes; c (newest) gives 12-18
        self.assertEqual({k: v["zip"] for k, v in vs.items()}, {"20260105": True, "20260108": False, "20260112": True})
        self.assertTrue(all(v["order"] for v in vs.values()))  # (every order of the last 31 days)
        self.assertFalse(os.path.exists(os.path.join(self.dir, vs["20260108"]["name"])))
        self.assertTrue(os.path.exists(os.path.join(self.dir, vs["20260108"]["order"])))
        # two months on: only the newest cut; the orders: the newest of each day of the week (d Monday, b Thursday)
        php("add", d, "--dir", self.dir, "--today", "2026-03-20")
        vs = {v["start"]: v for v in self.index()["versions"]}
        self.assertEqual({k: (v["zip"], bool(v["order"])) for k, v in vs.items()},
                         {"20260119": (True, True), "20260108": (False, True)})
        left = sorted(os.listdir(self.dir))
        pack = self.index()["pack"]   # (the night's timetable pack, #1210: the old window's days gone by now)
        self.assertEqual(left, sorted([".lock", "index.json", vs["20260119"]["name"], vs["20260119"]["order"],
                                       vs["20260108"]["order"], pack["network"], pack["timetable"]]))
        self.assertRegex(pack["timetable"], r"^timetable-20260119-7-[0-9a-f]{8}\.ttp$")

    def test_update_downloads_then_finds_the_zip_unchanged(self):
        site = self.path("site")
        os.makedirs(site)
        feed(os.path.join(site, "PID_GTFS.zip"), "20260105", "20260111")
        handler = functools.partial(Quiet, directory=site)
        server = serve.Server(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/PID_GTFS.zip"
            first = php("update", "--dir", self.dir, "--url", url, "--today", "2026-01-05").stdout
            self.assertIn("20260105-20260111-", first)
            ix = self.index()
            self.assertEqual(ix["source"]["url"], url)
            self.assertEqual(len(ix["versions"]), 1)
            self.assertFalse(os.path.exists(os.path.join(self.dir, ".incoming.zip")))
            again = php("update", "--dir", self.dir, "--url", url, "--today", "2026-01-05").stdout
            self.assertIn("unchanged", again)
            self.assertEqual(len(self.index()["versions"]), 1)
            bad = php("update", "--dir", self.dir, "--url", url + ".missing", check=False)
            self.assertEqual(bad.returncode, 1)
            self.assertIn("HTTP 404", bad.stderr)
        finally:
            server.shutdown()
            server.server_close()

    def test_a_dry_run_says_what_it_would_do_and_leaves_the_archive(self):
        a, b = self.path("a.zip"), self.path("b.zip")
        feed(a, "20260105", "20260111")
        feed(b, "20260108", "20260114")
        php("add", a, "--dir", self.dir, "--today", "2026-01-05")
        before = {n: open(os.path.join(self.dir, n), "rb").read() for n in os.listdir(self.dir) if not n.startswith(".")}
        out = php("add", b, "--dir", self.dir, "--today", "2026-01-08", "--dry-run").stdout
        self.assertIn("would add    20260108-20260114-", out)
        self.assertIn("would change index.json", out)
        self.assertRegex(out, r"done in [0-9.]+ s, peak memory \d+ MB")
        self.assertIn("dry run: the archive is as it was", out)
        after = {n: open(os.path.join(self.dir, n), "rb").read() for n in os.listdir(self.dir) if not n.startswith(".")}
        self.assertEqual(after, before)
        self.assertEqual(sorted(n for n in os.listdir(self.dir) if n.startswith(".dry")), [])

    def test_over_http_only_its_keeper_runs_it(self):
        site = self.path("site")
        os.makedirs(os.path.join(site, "timetables"))
        for f in ("timetable.php", "timetable_pack.php"):
            shutil.copy(os.path.join(HERE, f), site)
        src = self.path("src")
        os.makedirs(src)
        feed(os.path.join(src, "PID_GTFS.zip"), "20260105", "20260111")
        # (the feed from a server of its own: php -S answers one request at a time, its own script's among them)
        server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=src))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with socket.socket() as s_:
            s_.bind(("127.0.0.1", 0))
            port = s_.getsockname()[1]
        with open(os.path.join(site, "timetables", ".url"), "w") as f:
            f.write(f"http://127.0.0.1:{server.server_port}/PID_GTFS.zip")
        p = subprocess.Popen([PHP, "-S", f"127.0.0.1:{port}", "-t", site], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(200):
                try:
                    socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                    break
                except OSError:
                    time.sleep(0.05)
            def get(q):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/{q}", timeout=600) as r:
                        return r.status, r.read().decode()
                except urllib.error.HTTPError as e:
                    return e.code, ""
            self.assertEqual(get("timetable.php?key=x")[0], 404)       # (no key file yet)
            with open(os.path.join(site, "timetables", ".key"), "w") as f:
                f.write("sesame\n")
            self.assertEqual(get("timetable.php")[0], 404)
            self.assertEqual(get("timetable.php?key=wrong")[0], 404)
            self.assertEqual(get("timetable_pack.php")[0], 404)
            code, body = get("timetable.php?key=sesame&today=2026-01-05")
            self.assertEqual(code, 200, body)
            self.assertIn("timetable.php update --dry-run --url ", body)
            self.assertIn("--today 2026-01-05", body)
            self.assertIn("dry run: the archive is as it was", body)
            self.assertEqual(sorted(os.listdir(os.path.join(site, "timetables"))), [".key", ".url"])
            code, body = get("timetable.php?key=sesame&run=1&today=2026-01-05")
            self.assertEqual(code, 200, body)
            self.assertIn("20260105-20260111-", body)
            self.assertIn("index.json", os.listdir(os.path.join(site, "timetables")))
        finally:
            p.terminate()
            p.wait(timeout=10)

    def test_over_http_it_answers_nothing(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        p = subprocess.Popen([PHP, "-S", f"127.0.0.1:{port}", "-t", HERE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(200):  # (up to 10 s for php -S to listen)
                try:
                    socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                    break
                except OSError:
                    time.sleep(0.05)
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/timetable.php?update", timeout=10)
            self.assertEqual(e.exception.code, 404)
        finally:
            p.terminate()
            p.wait(timeout=10)

    @unittest.skipUnless(os.path.exists(tram_feed.GTFS_ZIP) and os.path.exists(tram_feed.OUT), "raw/ or data/ not fetched")
    def test_the_pinned_feeds_cut_is_the_games(self):
        out = self.path("cut.zip")
        name = php("cut", tram_feed.GTFS_ZIP, out).stdout.strip()
        got, want = texts(out), texts(tram_feed.OUT)
        self.assertEqual(got, want)
        with zipfile.ZipFile(tram_feed.GTFS_ZIP) as z:
            first, last = V.feed_dates(z)
        self.assertTrue(name.startswith(f"{first}-{last}-"), name)
        self.assertEqual(name, page_name(got, first, last))



PACK_PHP = os.path.join(HERE, "timetable_pack.php")


def same_files(test, a, b):
    """the two folders hold the same files, byte for byte"""
    test.assertEqual(sorted(os.listdir(a)), sorted(os.listdir(b)))
    for n in os.listdir(a):
        with open(os.path.join(a, n), "rb") as fa, open(os.path.join(b, n), "rb") as fb:
            test.assertTrue(fa.read() == fb.read(), f"{n} differs")


@unittest.skipUnless(PHP, "no php on PATH: the host's PHP scripts are not run (CI runs them)")
class Pack(unittest.TestCase):
    """tools/timetable_pack.php writes what tools/timetable_pack.py (the reference) writes, to the byte (#1210)."""

    def pack(self, lang, *args):
        if lang == "php":
            cmd = [PHP, "-d", "memory_limit=1G", PACK_PHP, "pack", *args, "--data", os.path.join(ROOT, "data")]
        else:
            cmd = [sys.executable, "-P", "-E", os.path.join(HERE, "timetable_pack.py"), "pack", *args]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_feed_and_a_nights_merge_are_the_references_bytes(self):
        import test_timetable_pack as TP
        with tempfile.TemporaryDirectory() as tmp:
            old, new = os.path.join(tmp, "old.zip"), os.path.join(tmp, "new.zip")
            TP.feed(old)
            TP.feed(new, start="20260108", end="20260114", tram_b_minute=12,
                    extra=[("R1", "WK", "1_9_260108", "Cé", "S1", [("A", "10:00:00", "10:00:00"), ("B", "10:10:00", "10:10:00"),
                                                                  ("C", "10:20:00", "10:20:00")])])
            for lang in ("php", "py"):
                self.pack(lang, old, "--out", os.path.join(tmp, lang, "a"), "--no-runs", "--created", "X")
                into = [n for n in os.listdir(os.path.join(tmp, lang, "a")) if n.startswith("timetable-")][0]
                self.pack(lang, new, "--out", os.path.join(tmp, lang, "b"), "--no-runs", "--created", "X",
                          "--into", os.path.join(tmp, lang, "a", into), "--today", "2026-01-08")
            for d in ("a", "b"):
                same_files(self, os.path.join(tmp, "php", d), os.path.join(tmp, "py", d))

    @unittest.skipUnless(os.path.exists(tram_feed.GTFS_ZIP), "raw/ not fetched")
    def test_the_pinned_feeds_days_with_the_trams_runs_are_the_references_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            for lang in ("php", "py"):
                self.pack(lang, tram_feed.GTFS_ZIP, "--out", os.path.join(tmp, lang), "--first", "2026-10-23", "--days", "2",
                          "--created", "X")
            same_files(self, os.path.join(tmp, "php"), os.path.join(tmp, "py"))


if __name__ == "__main__":
    unittest.main()
