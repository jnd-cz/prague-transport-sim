# SPDX-License-Identifier: AGPL-3.0-or-later
"""The hosts' nightly timetable archives copied to every machine (#1471): python -P -E tools/test_timetable_archive.py

A fake host with the archive of two nights (packs of synthetic feeds, tools/test_timetable_pack.py): the pull copies what
is new and checks it by its name, never writes on the host and keeps a night only whole; the exchange with a store both
ways deletes and rewrites nothing; the merged index gives each day the pack players had on it; tools/serve.py serves a
copy only when asked; the headless checks take one for a trip's own day only; a day's trips against the built world.
"""
import contextlib
import datetime
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
import zipfile
import zlib
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedback  # noqa: E402
import repo_health  # noqa: E402
import serve  # noqa: E402
import test_timetable_pack as T  # noqa: E402
import timetable_archive as A  # noqa: E402
import timetable_pack  # noqa: E402


def cut_file(folder, start, end, text):
    """A cut as the host writes one: its zip in another order than its name's checksum is made in."""
    texts = {"routes.txt": "r\n", "trips.txt": text, "feed_info.txt": f"{start},{end}\n"}
    crc = zlib.crc32("\0".join(texts.values()).encode())
    name = f"{start}-{end}-{crc:08x}.zip"
    with zipfile.ZipFile(os.path.join(folder, name), "w", zipfile.ZIP_DEFLATED) as z:
        for n in ("feed_info.txt", "routes.txt", "trips.txt"):
            z.writestr(n, texts[n])
    order = name[:-4] + ".order.json"
    with open(os.path.join(folder, order), "w", encoding="utf-8") as fh:
        json.dump({"name": name, "day": start, "pieces": [["1_1_260101"]]}, fh)
    return {"name": name, "start": start, "end": end, "days": {start: "ab"}, "zip": True, "order": order}


class Host:
    """A host's timetables/ on disk: night() is its scheduled task, fetch() what the pull reads it with."""

    def __init__(self, folder):
        self.folder, self.versions, self.read, self.broken = folder, [], [], {}
        os.makedirs(folder)

    def night(self, day, minute=10):
        ymd = day.replace("-", "")
        src = os.path.join(self.folder, "..", "feed.zip")
        T.feed(src, start=ymd, end="20260111", tram_b_minute=minute)
        net, tm = timetable_pack.read_feed(src, datetime.date.fromisoformat(day), 5)
        network, timetable = timetable_pack.pack(net, {**tm, "runs": []}, self.folder, "x")  # (its trams' runs: the pack's own test)
        for v in self.versions:  # (pruned: the night before's cut goes, its order stays)
            if v["zip"]:
                os.remove(os.path.join(self.folder, v["name"]))
                v["zip"] = False
        self.versions.insert(0, cut_file(self.folder, ymd, "20260111", f"trip {minute}\n"))
        with open(os.path.join(self.folder, "index.json"), "w", encoding="utf-8") as fh:
            json.dump({"format": 1, "versions": self.versions, "updated": f"{day}T04:25:50+01:00",
                       "pack": {"network": network, "timetable": timetable, "first": ymd, "days": 5}}, fh)

    def fetch(self, name):
        self.read.append(name)
        path = os.path.join(self.folder, name)
        if not os.path.exists(path):
            return None
        with open(path, "rb") as fh:
            return self.broken.get(name, lambda b: b)(fh.read())


def files(folder):
    return {os.path.relpath(os.path.join(d, f), folder).replace(os.sep, "/"): (os.path.getmtime(os.path.join(d, f)), os.path.getsize(os.path.join(d, f)))
            for d, _, fs in os.walk(folder) for f in fs}


def read_bytes(*path):
    with open(os.path.join(*path), "rb") as fh:
        return fh.read()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.host = Host(os.path.join(self.tmp, "host"))
        self.pc, self.vps = os.path.join(self.tmp, "pc"), os.path.join(self.tmp, "vps")
        self.alpha = os.path.join(self.pc, "alpha")

    def pull(self):
        out = io.StringIO()
        n = A.pull(self.host.fetch, self.alpha, out=out)
        self.said = out.getvalue()
        return n


class Pull(Base):
    def test_a_night_is_copied_whole_and_once(self):
        self.host.night("2026-01-05")
        before = files(self.host.folder)
        self.assertEqual(self.pull(), 5)  # (the cut, its order, the pack's two, the index)
        self.assertEqual(files(self.host.folder), before, "the host is only read")
        got = os.listdir(self.alpha)
        self.assertEqual(sorted(n for n in got if not A.INDEX.fullmatch(n)), sorted(n for n in os.listdir(self.host.folder) if n != "index.json"))
        self.assertEqual([n[:21] for n in got if A.INDEX.fullmatch(n)], ["index-20260105-042550"])
        self.assertTrue(all(A.whole(os.path.join(self.alpha, n), n) for n in got))
        # nothing new: the index alone is asked for
        self.host.read.clear()
        self.assertEqual((self.pull(), self.host.read), (0, ["index.json"]))

    def test_what_the_host_pruned_stays_here(self):
        self.host.night("2026-01-05")
        self.pull()
        kept = files(self.alpha)
        self.host.night("2026-01-07", minute=12)
        self.pull()
        now = files(self.alpha)
        self.assertEqual({k: now[k] for k in kept}, kept)
        self.assertEqual(len([n for n in now if A.CUT.fullmatch(n)]), 2)
        self.assertEqual(len([n for n in os.listdir(self.host.folder) if A.CUT.fullmatch(n)]), 1)

    def test_a_file_cut_short_or_gone_leaves_the_night_for_the_next_pull(self):
        self.host.night("2026-01-05")
        pack = json.loads(read_bytes(self.host.folder, "index.json"))["pack"]
        for name, said in ((pack["timetable"], lambda b: b[:-20]), (self.host.versions[0]["name"], lambda b: b[: len(b) // 2]),
                           (self.host.versions[0]["order"], lambda b: b"<html>"), (pack["network"], lambda b: None)):
            with self.subTest(name):
                shutil.rmtree(self.alpha, ignore_errors=True)
                self.host.broken = {name: said}
                self.assertEqual(self.pull(), 3)
                self.assertIn(name, self.said)
                self.assertNotIn(name, os.listdir(self.alpha))
                self.assertFalse([n for n in os.listdir(self.alpha) if A.INDEX.fullmatch(n) or n.endswith(".part")])
                self.assertIsNone(A.merged(self.alpha))
                self.host.broken = {}
                self.assertEqual(self.pull(), 2)
                self.assertTrue(A.merged(self.alpha)["pack"])

    def test_no_archive_and_no_index_and_names_that_are_no_files_of_it(self):
        self.assertEqual(self.pull(), 0)
        self.assertFalse(os.path.exists(self.alpha))
        with open(os.path.join(self.host.folder, "index.json"), "w") as fh:
            fh.write("<html>")
        self.assertEqual(self.pull(), 0)
        self.assertIn("not an archive's index", self.said)
        index = {"versions": [{"name": "../x.zip", "zip": True, "order": ".key"}], "pack": {"network": "/etc/passwd", "timetable": None}}
        self.assertEqual(A.named(index), [])


class Store(Base):
    def setUp(self):
        super().setUp()
        self.store = os.path.join(self.tmp, "store")
        self.r = feedback.FolderRemote(self.store, A.SYNCED)

    def sync(self, dest):
        self.out = io.StringIO()
        return A.sync(dest, self.r, out=self.out)

    def test_another_machine_gets_the_nights_and_nothing_is_written_twice(self):
        self.host.night("2026-01-05")
        self.pull()
        self.assertEqual((self.sync(self.pc), self.sync(self.vps)), ((5, 0), (0, 5)))
        first = files(self.store)
        self.host.night("2026-01-07", minute=12)
        self.pull()
        up, _ = self.sync(self.pc)
        now = files(self.store)
        self.assertEqual({k: now[k] for k in first}, first, "what the store had is as it was")
        self.assertEqual(len(now), 5 + up)
        self.assertEqual(self.sync(self.vps), (0, up))
        self.assertEqual({k: v[1] for k, v in files(self.vps).items()}, {k: v[1] for k, v in files(self.pc).items()})
        self.assertEqual((self.sync(self.pc), self.sync(self.vps)), ((0, 0), (0, 0)))

    def test_a_broken_copy_does_not_come_nor_the_index_that_names_it(self):
        self.host.night("2026-01-05")
        self.pull()
        self.sync(self.pc)
        cut = self.host.versions[0]["name"]
        good = read_bytes(self.store, "alpha", cut)
        with open(os.path.join(self.store, "alpha", cut), "wb") as fh:
            fh.write(good[:100])
        self.assertEqual(self.sync(self.vps), (0, 3))
        self.assertIn("2 not whole (left there)", self.out.getvalue())
        self.assertIsNone(A.merged(os.path.join(self.vps, "alpha")))
        with open(os.path.join(self.store, "alpha", cut), "wb") as fh:
            fh.write(good)
        self.assertEqual(self.sync(self.vps), (0, 2))

    def test_the_index_goes_last(self):
        self.host.night("2026-01-05")
        self.pull()
        put = []
        with mock.patch.object(self.r, "put", put.extend):
            self.sync(self.pc)
        self.assertTrue(A.INDEX.fullmatch(put[-1][2]))
        self.assertFalse(any(A.INDEX.fullmatch(n) for _, _, n in put[:-1]))

    def test_the_stores_folder_and_names(self):
        ran = []

        class Sftp:
            dir = "store"

            def run(s, cmds, **kw):
                ran.append((cmds, kw))
                if cmds == ['-ls -1 "store/timetables"']:
                    return "store/timetables/alpha\n"
                return "store/timetables/alpha/notes.txt\nstore/timetables/alpha/network-0a0a0a0a.ttp\n" if cmds[0].startswith("-ls") else ""
        with mock.patch("snapshot.Store", lambda spec: Sftp()):
            r = A.remote()
        self.assertEqual(r.listing(), {"alpha": {"network-0a0a0a0a.ttp"}})
        ran.clear()
        path = os.path.join(self.tmp, "network-0b0b0b0b.ttp")
        open(path, "wb").close()
        r.put([(path, "alpha", "network-0b0b0b0b.ttp")])
        (cmds, kw), = ran
        self.assertEqual([c.split(" ")[0] for c in cmds], ["-mkdir", "-mkdir", "-rm", "put", "rename"])
        self.assertIn('-rm "store/timetables/alpha/network-0b0b0b0b.ttp.part"', cmds)  # (its own half file only)
        self.assertGreater(kw["limit"], 0)


class Read(Base):
    def setUp(self):
        super().setUp()
        for day, minute in (("2026-01-05", 10), ("2026-01-07", 12)):
            self.host.night(day, minute)
            self.pull()

    def test_a_day_gets_the_pack_its_players_had(self):
        first = lambda day: A.merged(self.alpha, day)["pack"]["first"]  # noqa: E731
        self.assertEqual(first("2026-01-05"), "20260105")  # made on the day
        self.assertEqual(first("2026-01-07"), "20260107")  # covered by both: the one made on it
        self.assertEqual(first("2026-01-06"), "20260105")  # no pack made on it or after has it: the one before
        self.assertEqual(first("2026-01-10"), "20260107")  # a day ahead: the last made
        self.assertEqual(first(None), "20260107")
        self.assertIsNone(A.merged(self.alpha, "2026-01-20")["pack"])

    def test_a_day_without_its_own_pack_takes_the_first_made_after_it(self):
        nights = [{"updated": f"2026-01-{d:02d}T04:25:50+01:00", "pack": {"network": "n", "timetable": "t", "first": "20260101", "days": 31}} for d in (4, 9, 12)]
        with mock.patch.object(A.os.path, "isfile", lambda p: True):
            self.assertEqual(A.pack_for("x", nights, "2026-01-06")["updated"][:10], "2026-01-09")

    def test_the_versions_say_what_is_here(self):
        v = A.merged(self.alpha)["versions"]
        self.assertEqual([(x["start"], x["zip"], bool(x["order"])) for x in v], [("20260107", True, True), ("20260105", True, True)])
        os.remove(os.path.join(self.alpha, v[1]["name"]))
        self.assertEqual([x["zip"] for x in A.merged(self.alpha)["versions"]], [True, False])

    def test_a_plain_copy_of_a_host_serves_too(self):
        self.assertEqual(A.merged(self.host.folder)["pack"]["first"], "20260107")
        self.assertEqual(A.folder_of(self.host.folder), os.path.abspath(self.host.folder))
        with mock.patch.object(A, "DEST", self.pc):
            self.assertEqual(A.folder_of("alpha"), os.path.abspath(self.alpha))
            with self.assertRaises(SystemExit):
                A.folder_of("beta")

    def test_only_the_archives_files_are_served(self):
        for name in ("../pc/alpha/index.json", ".key", "notes.txt", "", next(n for n in os.listdir(self.alpha) if A.INDEX.fullmatch(n))):
            self.assertIsNone(A.read(self.alpha, name), name)
        self.assertEqual(A.read(self.alpha, "index.json")[0], "json")

    def test_the_server_gives_a_copy_only_when_asked(self):
        def status(url):
            try:
                with urllib.request.urlopen(url, timeout=5) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                return e.code, b""
        import functools
        import threading

        class Quiet(serve.NoCache):
            def log_message(self, *args):
                pass
        for folder in (None, self.alpha):
            server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=self.tmp))
            server.identity, server.rate, server.lan = None, 0, True
            if folder:
                server.timetables = folder
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                base = f"http://127.0.0.1:{server.server_port}/timetables/"
                pack = A.merged(self.alpha)["pack"]["timetable"]
                if not folder:
                    self.assertEqual((status(base + "index.json")[0], status(base + pack)[0]), (404, 404))
                    continue
                code, body = status(base + "index.json")
                self.assertEqual((code, json.loads(body)["pack"]["timetable"]), (200, pack))
                self.assertEqual(status(base + pack), (200, read_bytes(self.alpha, pack)))
                self.assertEqual([status(base + n)[0] for n in (".key", "..%2f..%2findex.html", "x.zip")], [404, 404, 404])
            finally:
                server.shutdown()
                server.server_close()


class Headless(Base):
    def test_only_a_trip_on_its_day_and_no_baseline(self):
        import headless
        self.host.night("2026-01-05")
        self.pull()
        good = "city@1_1_260101@2026-01-05"
        for args, said in ((["--lines", "17"], "not 17"), (["--lines", f"{good},city17"], "not city17"), (["--lines", "city@1_1_260101"], "not city@1_1_260101"),
                           (["--lines", good, "--compare"], "no baseline of it"), (["--lines", good, "--baseline"], "no baseline of it")):
            with self.subTest(args), mock.patch.object(sys, "argv", ["headless.py", "--checks", "u3", "--timetables", self.alpha, *args]), \
                    contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
                headless.main()
            self.assertIn(said, err.getvalue())

    def test_the_page_is_given_the_days_own(self):
        for day in ("2026-01-05", "2026-01-07"):
            self.host.night(day)
            self.pull()
        routes = {}

        class Page:
            def route(self, pattern, fn):
                routes[pattern] = fn

        class Route:
            def __init__(self, name):
                self.request, self.got = mock.Mock(url=f"http://127.0.0.1:1/timetables/{name}?x=1"), None

            def fulfill(self, **kw):
                self.got = kw
        A.give(Page(), self.alpha, "2026-01-05")
        (fn,) = routes.values()
        r = Route("index.json")
        fn(r)
        pack = json.loads(r.got["body"])["pack"]
        self.assertEqual(pack["first"], "20260105")
        r = Route(pack["network"])
        fn(r)
        self.assertEqual(r.got, {"path": os.path.join(self.alpha, pack["network"])})
        r = Route("other.ttp")
        fn(r)
        self.assertEqual(r.got, {"status": 404})


class BuiltWorld(Base):
    NAMES = {"A": "Ohrada", "B": "Biskupcova", "C": "Želivského", "D": "Olšanská"}

    def test_a_trip_is_placed_by_its_stops(self):
        w = {"ways": {("9", ("A", "C", "D"))}, "stops": {"A", "C", "D"}, "hops": {("A", "C"), ("C", "D")}}
        r = A.unplaced([("9", ("A", "C", "D")), ("10", ("A", "C", "D")), ("9", ("C", "D")),   # a route; its stretches, by another line and in part
                        ("9", ("A", "B", "C")), ("9", ("A", "B", "C")), ("11", ("A", "D"))],  # a stop, a stretch the world has not
                       self.NAMES, w)
        self.assertEqual((r["trips"], r["other"], r["unplaced"], r["lines"]), (6, 2, 3, {"9": 2, "11": 1}))
        self.assertEqual(r["stops"], {"Biskupcova": 2})
        self.assertEqual(r["hops"], {("Biskupcova", "Želivského"): 2, ("Ohrada", "Biskupcova"): 2, ("Ohrada", "Olšanská"): 1})

    def test_the_newest_copy_in_the_health_report(self):
        root = os.path.join(self.tmp, "checkout")
        os.makedirs(os.path.join(root, "data"))
        self.assertIsNone(A.health(root, self.pc))
        self.assertIn("no copy", A.said(None))
        for day in ("2026-01-05", "2026-01-07"):
            self.host.night(day)
            self.pull()

        def routes(*stops):
            with open(os.path.join(root, "data", "city.routes.json"), "w") as fh:
                json.dump({"routes": [{"route": "1", "status": "covered", "stops": [[s, 0, 0] for s in st]} for st in stops]}, fh)
        with zipfile.ZipFile(os.path.join(root, "data", "tram.gtfs.zip"), "w") as z:
            z.writestr("feed_info.txt", "\ufefffeed_start_date,feed_end_date\r\n20251021,20251103\r\n")
        routes(("A", "B", "C"), ("C", "B", "A"))
        h = A.health(root, self.pc)
        self.assertEqual((h["site"], h["day"], h["unplaced"]), ("alpha", "2026-01-07", 0))
        self.assertGreater(h["trips"], 0)
        self.assertNotIn("#1436", A.said(h))
        routes(("A", "B", "C"))
        h = A.health(root, self.pc)
        self.assertGreater(h["unplaced"], 0)
        self.assertIn("(2025-10-21–2025-11-03, #1436) is behind the network", A.said(h))
        text = repo_health.markdown({"date": "2026-01-07", "commit": "x", "sizes": {"src": {}, "srcTotal": 0, "tools": {}, "toolFiles": 0, "testFiles": 0, "docs": {}},
                                     "work": {"prs": [], "issues": 0, "lanes": {}, "halfDone": [], "parked": 0, "needsUser": 0, "rebuildLabel": []},
                                     "reviews": {"sets": 0, "findings": 0, "issueClosed": []}, "leftovers": {"worktreesDone": [], "worktreesStale": [], "branches": []},
                                     "knownFailuresClosed": [], "dated": [], "ci": {"runs": 0, "median_s": 0, "max_s": 0, "failed": 0}, "timetable": A.said(h)})
        self.assertIn("behind the network", text)


if __name__ == "__main__":
    unittest.main()
