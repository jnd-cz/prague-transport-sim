# SPDX-License-Identifier: AGPL-3.0-or-later
"""src/gtfsRuns.js (in its worker, src/gtfsRunsWorker.js) gives tools/vehicle_runs.py's runs (#985): on the synthetic
feeds of tools/test_vehicle_runs.py, and on the pinned feed (raw/PID_GTFS.zip) on a weekday and a Saturday, run by run:
its trips, number, depots, digit, vehicle stretches and stitches.

    python -P -E tools/test_gtfs_runs_js.py    (serves the checkout on a free port; the pinned feed's part needs raw/)
"""
import datetime as dt
import functools
import http.server
import json
import os
import sys
import tempfile
import threading
import unittest
import zipfile

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from game_lines import LINES  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
import test_vehicle_runs as T  # noqa: E402
import tram_feed  # noqa: E402
import vehicle_runs as V  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PINNED = os.path.join(ROOT, "raw", "PID_GTFS.zip")
LIMIT_MS = 30000  # the pinned feed in the worker (2.7 s on the 4-core Linux machine; #985 asks 5 s on the reference PC)

RUN_IN_WORKER = """async ([url, date, facts, layouts]) => {
  const buffer = await (await fetch(url)).arrayBuffer();
  const w = new Worker('/src/gtfsRunsWorker.js', { type: 'module' });
  const out = await new Promise((done) => { w.onmessage = (e) => done(e.data); w.postMessage({ id: 1, buffer, date, facts, layouts }, [buffer]); });
  w.terminate();
  return out;
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def python_runs(path, date, xy=None, facts=None, layouts=()):
    trips, stops, d = V.load(path, date)
    lay = V.choose_layout(trips, [(x["name"], x["pieces"]) for x in layouts])
    res, *_ = V.runs(trips, stops, xy if xy is not None else V.places(stops), facts or V.read_facts(),
                     layout=lay[1] if lay else None)
    return d, [norm({"group": r["group"], "number": r["number"], "numberBy": r["numberBy"], "night": r["night"],
                     "depot": r["depot"], "depotIn": r["depotIn"], "digit": r["digit"], "how": r["how"],
                     "trips": [t.id for t in r["trips"]], "stitched": [list(p) for p in r["stitched"]],
                     "vehicles": [{"trips": [t.id for t in v["trips"]], "depot": v["depot"], "depotIn": v["depotIn"],
                                   "digit": v["digit"]} for v in r["vehicles"]]}) for r in res]


def norm(r):
    keys = ("group", "number", "numberBy", "night", "depot", "depotIn", "digit", "how", "trips", "stitched", "vehicles")
    return {k: r[k] for k in keys}


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        cls.page.set_default_timeout(120000)
        cls.page.route("**/_feed/*", lambda route: route.fulfill(path=os.path.join(cls.tmp.name, route.request.url.rsplit("/", 1)[1])))
        cls.page.goto(f"http://127.0.0.1:{cls.server.server_port}/README.md")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def page_runs(self, url, date, facts, layouts=()):
        out = self.page.evaluate(RUN_IN_WORKER, [url, date.isoformat() if date else None, facts, list(layouts)])
        self.assertNotIn("error", out, out.get("error"))
        self.last_layout = out["layout"]
        return out["date"], [norm(r) for r in out["runs"]], out["ms"]

    def compare(self, name, py, js):
        self.assertEqual(len(js), len(py), f"{name}: runs")
        for k, (a, b) in enumerate(zip(py, js)):
            self.assertEqual(b, a, f"{name}: run {k} ({a['group']}/{a['number']})")

    def test_the_synthetic_feeds(self):
        cases = [("base", T.TRIPS, T.MONDAY), ("base", T.TRIPS, T.SATURDAY), ("base", T.TRIPS, None)]
        breaks = [("m1", "R1", "WK", "", [("DEP", 300, 7), ("A1", 310, 1), ("B1", 340, 1)]),
                  ("m2", "R1", "WK", "", [("B2", 350, 1), ("A1", 380, 1), ("DEP", 390, 8)]),
                  ("p1", "R1", "WK", "", [("DEP", 840, 7), ("A1", 850, 1), ("B1", 880, 1)]),
                  ("o1", "R2", "WK", "", [("A1", 300, 1), ("B1", 330, 1)]),
                  ("o2", "R2", "WK", "", [("B2", 460, 1), ("A1", 490, 1)]),
                  ("o3", "R9", "WK", "", [("A2", 1400, 1), ("C1", 1450, 1)])]
        cases.append(("breaks", breaks, T.MONDAY))
        # (and a depot by track for the run that has none: the table's first depot of its lines, #985 step 5)
        track = {**T.FACTS, "depots": T.FACTS["depots"] + [{"name": "Museum", "stop": "Beta", "digit": 6, "lines": ["23"]}],
                 "track": {"A2": {"out": [["Museum", 900], ["Depo", 1200]]}, "A1": {"in": [["Depo", 1000]]}}}
        cases.append(("base", T.TRIPS, T.MONDAY, track))
        # (a weekend's run order borrowed from a feed released on a Saturday, #1201: Saturday takes it, Monday keeps
        # its own; the Saturday comes back as one run without a stitch)
        sat = [{"name": "sat.order.json", "pieces": [["t1", "t7", "t8", "t4"]]}]
        cases += [("base", T.TRIPS, T.SATURDAY, T.FACTS, sat), ("base", T.TRIPS, T.MONDAY, T.FACTS, sat)]
        # (#1299: holes filled, nested pieces and near misses; an order holding 3 of Saturday's 4 trips not borrowed)
        cases += [("holes", T.HOLES, T.MONDAY), ("holes", T.HOLES, T.SATURDAY), ("waits", T.WAITS, T.SATURDAY)]
        for name, trips, date, *more in cases:
            facts = more[0] if more else T.FACTS
            layouts = more[1] if len(more) > 1 else ()
            path = os.path.join(self.tmp.name, f"{name}.zip")
            T.make_feed(path, trips)
            d, py = python_runs(path, date, T.XY, facts, layouts)
            jd, js, _ = self.page_runs(f"/_feed/{name}.zip", date, facts, layouts)
            self.assertEqual(jd, d.isoformat())
            self.compare(f"{name} {d}", py, js)
            self.assertTrue(py, name)
            if layouts:
                self.assertEqual(self.last_layout, "sat.order.json" if date == T.SATURDAY else None)
                if date == T.SATURDAY:
                    self.assertEqual([(r["trips"], r["stitched"]) for r in js], [(["t1", "t7", "t8", "t4"], [])])

    @unittest.skipUnless(os.path.exists(PINNED), "needs raw/PID_GTFS.zip (python -I tools/snapshot.py fetch)")
    def test_the_pinned_feed_on_a_weekday_and_a_saturday(self):
        facts = V.read_facts()
        first = V.first_day(PINNED)
        for date in (first, first + dt.timedelta((5 - first.weekday()) % 7 or 7)):
            _, py = python_runs(PINNED, date)
            _, js, ms = self.page_runs("/raw/PID_GTFS.zip", date, facts)
            print(f"  {date}: {len(js)} runs, {sum(len(r['stitched']) for r in js)} stitches, in the worker {ms} ms")
            # (#1299: the weekday is its feed's own, the Saturday stitched in pieces: provisional)
            trips, *_ = V.load(PINNED, date)
            guess = self.page.evaluate("""async ([runs, n]) => (await import('/src/runCards.js')).provisional({ runs, trips: { length: n } })""",
                                       [js, sum(t.active for t in trips)])
            self.assertEqual(guess["provisional"], date.weekday() == 5, guess)
            self.compare(str(date), py, js)
            self.assertLess(ms, LIMIT_MS)

    @unittest.skipUnless(os.path.exists(PINNED), "needs raw/PID_GTFS.zip (python -I tools/snapshot.py fetch)")
    def test_every_timetable_trip_of_the_built_lines_gets_its_card(self):
        # (the built lines' timetables are the pinned feed's of its first day, tools/build_line.py service_date)
        date = V.first_day(PINNED)
        trips, stops, _ = V.load(PINNED, date)
        res, *_ = V.runs(trips, stops, V.places(stops), V.read_facts())
        card = {t.id: (v["digit"] if v["digit"] is not None else r["digit"], r["number"])
                for r in res for v in r["vehicles"] for t in v["trips"]}
        got = self.page.evaluate("""async ([date, facts, lines]) => {
          const { cardsFor, readRuns } = await import('/src/runCards.js');
          const buffer = await (await fetch('/raw/PID_GTFS.zip')).arrayBuffer();
          const { trips, runs } = await readRuns(buffer, facts, date);
          const out = {};
          for (const n of lines) {
            const d = await (await fetch(`/data/line${n}.json`)).json();
            out[n] = cardsFor(trips, runs, d.line, d.stops[0].name, d.timetable).map((c) => c && [c.depot, c.run, c.trip]);
          }
          return out;
        }""", [date.isoformat(), V.read_facts(), list(LINES)])
        for line, cards in got.items():
            self.assertTrue(cards, line)
            self.assertNotIn(None, cards, f"line {line}: a timetable trip without its card")
            for depot, run, tid in cards:
                self.assertEqual((depot, run), card[tid], f"line {line} trip {tid}")
            print(f"  line {line}: {len(cards)} trips, runs {sorted({c[1] for c in cards})[:3]}…, "
                  f"depots {sorted({c[0] for c in cards})}")

    def cut_hashes_js(self, url):
        return self.page.evaluate("""async (url) => {
          const { tramCut, zipFiles } = await import('/src/tramFeed.js');
          const buffer = await (await fetch(url)).arrayBuffer();
          const { files, start, end } = await tramCut(buffer);
          const out = {};
          for (const [name, text] of files) {
            const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
            out[name] = [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('');
          }
          const zip = await zipFiles(files);
          window.cutZip = zip;
          return { out, start, end, size: zip.size };
        }""", url)

    def cut_hashes_py(self, src):
        import hashlib
        import zipfile
        import tram_feed
        dst = os.path.join(self.tmp.name, "cut-py.zip")
        tram_feed.cut(src, dst)
        with zipfile.ZipFile(dst) as z:
            return {n: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}

    def test_the_pages_cut_is_the_tools_and_its_zip_reads_back(self):
        path = os.path.join(self.tmp.name, "cut.zip")
        T.make_feed(path)
        js = self.cut_hashes_js("/_feed/cut.zip")
        self.assertEqual(js["out"], self.cut_hashes_py(path))
        self.assertEqual((js["start"], js["end"]), ("20260105", "20260111"))
        # the page's zip of the cut: Python reads it, and its runs are the whole feed's
        b64 = self.page.evaluate("""async () => { const b = new Uint8Array(await window.cutZip.arrayBuffer());
          let s = ''; for (const x of b) s += String.fromCharCode(x); return btoa(s); }""")
        import base64
        back = os.path.join(self.tmp.name, "back.zip")
        with open(back, "wb") as f:
            f.write(base64.b64decode(b64))
        for date in (T.MONDAY, T.SATURDAY):
            self.assertEqual(python_runs(back, date, T.XY, T.FACTS)[1], python_runs(path, date, T.XY, T.FACTS)[1])

    @unittest.skipUnless(os.path.exists(PINNED), "needs raw/PID_GTFS.zip (python -I tools/snapshot.py fetch)")
    def test_the_pages_cut_of_the_pinned_feed(self):
        js = self.cut_hashes_js("/raw/PID_GTFS.zip")
        self.assertEqual(js["out"], self.cut_hashes_py(PINNED))
        print(f"  the page's cut of the pinned feed: {js['size'] / 1e6:.1f} MB")
        first = V.first_day(PINNED)
        got = self.page.evaluate("""async ([facts, first]) => {
          const { readFeed, vehicleRuns } = await import('/src/gtfsRuns.js');
          const feed = await readFeed(await window.cutZip.arrayBuffer(), first);
          return vehicleRuns(feed, facts).map((r) => r.trips);
        }""", [V.read_facts(), first.isoformat()])
        trips, stops, _ = V.load(PINNED, first)
        res, *_ = V.runs(trips, stops, V.places(stops), V.read_facts())
        self.assertEqual(got, [[t.id for t in r["trips"]] for r in res])

    def test_the_browser_keeps_timetables_and_picks_the_newest_for_a_day(self):
        path = os.path.join(self.tmp.name, "keep.zip")
        T.make_feed(path)
        got = self.page.evaluate("""async () => {
          const T = await import('/src/timetables.js');
          for (const t of await T.listTimetables()) await T.removeTimetable(t.name);
          const buffer = await (await fetch('/_feed/keep.zip')).arrayBuffer();
          const a = await T.keepTimetable(buffer.slice(0));
          const again = await T.keepTimetable(buffer.slice(0));
          const list = await T.listTimetables();
          const back = await T.readTimetable(a.name);
          const older = { name: 'x', start: '20260101', end: '20260106' };
          const pick = (d) => T.timetableFor([...list, older], d)?.name;
          const days = [...T.daysOf([...list, older]).entries()].map(([d, t]) => `${d}:${t.name === 'x' ? 'old' : 'new'}`);
          await T.removeTimetable(a.name);
          return { same: a.name === again.name, n: list.length, name: a.name, back: back.byteLength > 0,
            on: [pick('2026-01-04'), pick('2026-01-06'), pick('2026-01-11'), pick('2026-01-12')], days,
            left: (await T.listTimetables()).length, can: T.canKeep() };
        }""")
        self.assertTrue(got["can"])
        self.assertTrue(got["same"])
        self.assertEqual(got["n"], 1)
        self.assertRegex(got["name"], r"^20260105-20260111-[0-9a-f]{8}\.zip$")
        self.assertTrue(got["back"])
        self.assertEqual(got["on"], ["x", got["name"], got["name"], None])  # (on the 6th both cover it: the newer)
        self.assertEqual(got["days"], ["2026-01-01:old", "2026-01-02:old", "2026-01-03:old", "2026-01-04:old"]
                         + [f"2026-01-{d:02d}:new" for d in range(5, 12)])
        self.assertEqual(got["left"], 0)

    def test_a_day_from_the_hosts_archive_borrows_its_run_order(self):
        # (#1201: tools/timetable.php's archive, made here by hand: A, a cut released on Monday 2026-01-05; B, only
        # the order of a feed released on Saturday 01-10, whose release day is that Saturday's own timetable; C, a newer
        # cut from 01-12. Saturday 01-10 is read from A (C does not cover it), marked as from the archive, and borrows
        # B's order: one run, no stitch; Monday 01-05 keeps A's own order)
        arch = os.path.join(self.tmp.name, "timetables")
        os.makedirs(arch, exist_ok=True)
        src = os.path.join(self.tmp.name, "arch-src.zip")
        T.make_feed(src)
        a = "20260105-20260111-0000000a.zip"
        tram_feed.cut(src, os.path.join(arch, a))
        days = {f"202601{d:02d}": "sat" if d in (10, 11) else "wk" for d in range(5, 12)}
        orders = {"a": [["t1", "t2", "t3", "t4"], ["t5", "t6"]], "b": [["t1", "t7", "t8", "t4"]]}
        for k, pcs in orders.items():
            with open(os.path.join(arch, f"{k}.order.json"), "w", encoding="utf-8") as f:
                json.dump({"pieces": pcs}, f)
        index = {"format": 1, "versions": [
            {"name": "20260112-20260118-0000000c.zip", "start": "20260112", "end": "20260118", "zip": True, "order": None,
             "days": {f"202601{d:02d}": "wk" for d in range(12, 19)}},
            {"name": "20260110-20260116-0000000b.zip", "start": "20260110", "end": "20260116", "zip": False,
             "order": "b.order.json", "days": {"20260110": "sat", "20260111": "sat"}},
            {"name": a, "start": "20260105", "end": "20260111", "zip": True, "order": "a.order.json", "days": days}]}
        with open(os.path.join(arch, "index.json"), "w", encoding="utf-8") as f:
            json.dump(index, f)
        self.page.route("**/timetables/*", lambda route: route.fulfill(
            path=os.path.join(arch, route.request.url.rsplit("/", 1)[1].split("?")[0])))
        try:
            got = self.page.evaluate("""async (facts) => {
              const T = await import('/src/timetables.js');
              const { readRuns } = await import('/src/runCards.js');
              const archive = await T.archiveVersions();
              const out = {};
              for (const date of ['2026-01-10', '2026-01-05']) {
                const { pick, archived } = T.dayTimetable([], null, date, archive);
                const layouts = await T.layoutsFor(date, archive, []);
                const day = await readRuns(await T.timetableBuffer(pick), facts, date, { layouts });
                out[date] = { pick: pick.name, archived, layouts: layouts.map((l) => l.name), layout: day.layout,
                  runs: day.runs.map((r) => [r.trips, r.stitched.length]) };
              }
              out.pool = T.timetablePool([], null, archive).map((v) => v.name);
              out.none = (await T.archiveVersions('/nowhere/')).length;
              return out;
            }""", T.FACTS)
        finally:
            self.page.unroute("**/timetables/*")
        b = "20260110-20260116-0000000b.zip"
        self.assertEqual(got["pool"], ["20260112-20260118-0000000c.zip", a])  # (B has no cut)
        self.assertEqual(got["none"], 0)
        sat, mon = got["2026-01-10"], got["2026-01-05"]
        self.assertEqual((sat["pick"], sat["archived"], sat["layouts"], sat["layout"]), (a, True, [b], b))
        self.assertEqual(sat["runs"], [[["t1", "t7", "t8", "t4"], 0]])
        # (Monday: A's order has the day's own timetable, and A's own release day holds it all: A's file order)
        self.assertEqual((mon["pick"], mon["archived"], mon["layouts"], mon["layout"]), (a, True, [a], None))
        self.assertEqual(mon["runs"], [[["t1", "t2", "t3", "t4"], 0], [["t5", "t6"], 0]])

    PACK_DAY = """async ([net, tt, date]) => {
      const { readRuns } = await import('/src/runCards.js');
      const get = async (u) => (await fetch(u)).arrayBuffer();
      const out = await readRuns({ network: await get(net), timetable: await get(tt) }, null, date, { calls: true, ids: true });
      return { ...out, calls: out.calls.map((c) => [...c]), callStops: out.callStops.map((c) => [...c]) };
    }"""

    def pack_case(self, src, dates, facts=None, xy=None):
        """the feed packed by tools/timetable_pack.py (with the trams' runs), each date read by the page's worker from
        the pack and from the GTFS zip: (the pack's day, the GTFS day, the reference's decoded runs of the day)"""
        import timetable_pack as P
        keep = V.read_facts, V.places
        if facts is not None:
            V.read_facts, V.places = (lambda *a: facts), (lambda stops: {k: xy[k] for k in stops})
        try:
            net, tm = P.read_feed(src, dates[0], (dates[-1] - dates[0]).days + 1)
            P.tram_runs(src, tm)
        finally:
            V.read_facts, V.places = keep
        out = os.path.join(self.tmp.name, "pack")
        names = P.pack(net, tm, out, "x")
        for n in names:
            os.replace(os.path.join(out, n), os.path.join(self.tmp.name, n))
        with open(os.path.join(self.tmp.name, names[0]), "rb") as f:
            net2 = P.decode_network(f.read())
        with open(os.path.join(self.tmp.name, names[1]), "rb") as f:
            tm2 = P.decode_timetable(f.read(), net2)
        got = []
        for d in dates:
            i = (d - dates[0]).days
            ref = [r for c in tm2["runs"] if c["days"] >> i & 1 for r in c["runs"]]
            pk = self.page.evaluate(self.PACK_DAY, [f"/_feed/{names[0]}", f"/_feed/{names[1]}", d.isoformat()])
            self.assertNotIn("error", pk, pk.get("error"))
            gt = self.page.evaluate(RUN_IN_WORKER.replace("facts, layouts }", "facts, layouts, calls: true, ids: true }"),
                                    [f"/_feed/{os.path.basename(src)}" if not src.startswith(ROOT) else "/" + os.path.relpath(src, ROOT),
                                     d.isoformat(), facts or V.read_facts(), []])
            got.append((pk, gt, ref))
        return got

    def same_day(self, pk, gt, ref):
        # the day's trips: the same rows, and the same stops and departures, as the GTFS reading gives
        self.assertEqual(pk["date"], gt["date"])
        self.assertEqual(sorted(map(tuple, pk["trips"])), sorted(map(tuple, gt["trips"])))
        stops = lambda d: {t[0]: [(d["names"][c[k]], c[k + 1], d["stopIds"][s]) for k, s in zip(range(0, len(c), 2), d["callStops"][i])]  # noqa: E731
                           for i, (t, c) in enumerate(zip(d["trips"], d["calls"]))}
        self.assertEqual(stops(pk), stops(gt))
        # the day's runs: as the reference packed them, and as the GTFS reading chains them
        self.assertEqual([(r["group"], r["number"], r["trips"], [(v["trips"], v["depot"], v["depotIn"], v["digit"]) for v in r["vehicles"]])
                          for r in pk["runs"]],
                         [(r["group"], r["number"], list(r["trips"]), [(list(r["trips"][sum(x[0] for x in r["stretches"][:j]):][:st[0]]),
                           st[1] or None, st[2] or None, st[3] or None) for j, st in enumerate(r["stretches"])]) for r in ref])
        self.assertEqual([(r["group"], r["number"], r["trips"]) for r in pk["runs"]],
                         [(r["group"], r["number"], r["trips"]) for r in gt["runs"]])

    def test_the_pack_gives_the_days_trips_and_runs(self):
        # (#1210: the synthetic feed packed with its runs: Monday and Saturday read from the pack = read from the zip)
        src = os.path.join(self.tmp.name, "packsrc.zip")
        T.make_feed(src)
        for pk, gt, ref in self.pack_case(src, [T.MONDAY, T.SATURDAY], T.FACTS, T.XY):
            self.same_day(pk, gt, ref)
            self.assertTrue(pk["pack"])
        self.assertEqual(len(pk["runs"]), 1)

    def test_both_readings_give_the_same_low_floor_flags(self):
        # (#1520: 1 named low-floor, 0 named not, None where the feed does not say: a 0, a blank or no column at all)
        plain, src = (os.path.join(self.tmp.name, n) for n in ("low0.zip", "low1.zip"))
        T.make_feed(plain)
        flag = {"t1": "1", "t2": "2", "t3": "0", "t4": "", "t5": "1", "t6": "2"}
        with zipfile.ZipFile(plain) as z, zipfile.ZipFile(src, "w") as out:
            for n in z.namelist():
                text = z.read(n).decode("utf-8")
                if n == "trips.txt":
                    head, *rows = text.splitlines()
                    text = "\n".join([head + ",wheelchair_accessible"] + [f"{r},{flag.get(r.split(',')[2], '')}" for r in rows]) + "\n"
                out.writestr(n, text)
        for feed, want in ((plain, dict.fromkeys(flag)),
                           (src, {"t1": 1, "t2": 0, "t3": None, "t4": None, "t5": 1, "t6": 0})):
            for pk, gt, ref in self.pack_case(feed, [T.MONDAY], T.FACTS, T.XY):
                self.same_day(pk, gt, ref)
                self.assertEqual({t[0]: t[8] for t in pk["trips"]}, want)

    def test_the_hosts_pack_comes_first_for_its_days(self):
        # (#1210: index.json names the pack; a day it covers is read from it, marked as the archive's before the newest
        # feed's first day; a day it does not cover falls back to the timetables as before)
        import timetable_pack as P
        src = os.path.join(self.tmp.name, "packidx.zip")
        T.make_feed(src)
        arch = os.path.join(self.tmp.name, "packarch")
        net, tm = P.read_feed(src, T.MONDAY, 7)
        keep = V.read_facts, V.places
        V.read_facts, V.places = (lambda *a: T.FACTS), (lambda stops: {k: T.XY[k] for k in stops})
        try:
            P.tram_runs(src, tm)
        finally:
            V.read_facts, V.places = keep
        names = P.pack(net, tm, arch, "x")
        with open(os.path.join(arch, "index.json"), "w", encoding="utf-8") as f:
            json.dump({"versions": [{"name": "20260108-20260114-0000000a.zip", "start": "20260108", "end": "20260114",
                                     "zip": False, "order": None, "days": {}}],
                       "pack": {"network": names[0], "timetable": names[1], "first": "20260105", "days": 7}}, f)
        self.page.route("**/timetables/*", lambda route: route.fulfill(
            path=os.path.join(arch, route.request.url.rsplit("/", 1)[1].split("?")[0])))
        try:
            got = self.page.evaluate("""async (facts) => {
              const T = await import('/src/timetables.js');
              const { readRuns } = await import('/src/runCards.js');
              const { versions, pack } = await T.archiveIndex();
              const out = { pack: pack && [pack.start, pack.end, pack.name] };
              for (const date of ['2026-01-05', '2026-01-10', '2026-02-01']) {
                const { pick, archived } = T.dayTimetable([], null, date, versions, pack);
                if (!pick) { out[date] = null; continue; }
                const day = await readRuns(await T.timetableBuffer(pick), facts, date, {});
                out[date] = { pack: !!pick.pack, archived, runs: day.runs.length, trips: day.trips.length, date: day.date };
              }
              return out;
            }""", T.FACTS)
        finally:
            self.page.unroute("**/timetables/*")
        self.assertEqual(got["pack"], ["20260105", "20260111", names[1]])
        self.assertEqual(got["2026-01-05"], {"pack": True, "archived": True, "runs": 2, "trips": 6, "date": "2026-01-05"})
        self.assertEqual(got["2026-01-10"]["trips"], 4)
        self.assertIsNone(got["2026-02-01"])   # (no timetable here covers it: no game's, no player's)

    @unittest.skipUnless(os.path.exists(PINNED), "needs raw/PID_GTFS.zip (python -I tools/snapshot.py fetch)")
    def test_the_pinned_feeds_pack_gives_its_days(self):
        for pk, gt, ref in self.pack_case(PINNED, [V.first_day(PINNED) + dt.timedelta(k) for k in (0, 1)]):
            self.same_day(pk, gt, ref)
            print(f"  {pk['date']} from the pack: {len(pk['trips'])} tram trips, {len(pk['runs'])} runs, in the worker {pk['ms']} ms "
                  f"(from the zip: {gt['ms']} ms)")

    def test_the_run_picker_marks_a_provisional_days_guessed_runs(self):
        # (#1299: on Saturday the weekday-released feed leaves t1, t7, t8, t4 in pieces that rule 2 joins; on a day
        # marked provisional their rows say so, on Monday (the file's own runs) and on a day not marked none do)
        path = os.path.join(self.tmp.name, "guess.zip")
        T.make_feed(path)
        got = self.page.evaluate("""async (facts) => {
          const { readRuns } = await import('/src/runCards.js');
          const P = await import('/src/runPicker.js');
          const out = {};
          for (const date of ['2026-01-05', '2026-01-10']) {
            const day = await readRuns(await (await fetch('/_feed/guess.zip')).arrayBuffer(), facts, date, { calls: true });
            const marked = (o) => P.tripRows(day, o).filter((r) => r.guessed).map((r) => r.id).sort();
            out[date] = { yes: marked({ provisional: true }), no: marked({ provisional: false }), plain: marked() };
          }
          return out;
        }""", T.FACTS)
        self.assertEqual(got["2026-01-05"], {"yes": [], "no": [], "plain": []})
        self.assertEqual(got["2026-01-10"], {"yes": ["t1", "t4", "t7", "t8"], "no": [], "plain": []})

    def test_the_run_picker_orders_and_places_the_days_trips(self):
        path = os.path.join(self.tmp.name, "pick.zip")
        T.make_feed(path)
        got = self.page.evaluate("""async (facts) => {
          const { readRuns } = await import('/src/runCards.js');
          const P = await import('/src/runPicker.js');
          const day = await readRuns(await (await fetch('/_feed/pick.zip')).arrayBuffer(), facts, '2026-01-05', { calls: true });
          const rows = P.tripRows(day);
          const ids = (mode, o = {}) => P.pickRows(rows, day, { mode, ...o }).map((r) => r.id);
          // this page drives line 1 from Alfa (its timetable: t5 at 06:00); line 2 from Alfa is built elsewhere
          const here = P.hereIndex('1', 'Alfa', [[360 * 60, 0]]);
          const built = [{ line: '2', from: 'Alfa', to: 'Beta' }];
          const where = Object.fromEntries(rows.map((r) => [r.id, P.whereDriven(r, here, built)]));
          // (the city's page: a trip whose shape the graph covers, also one of this line whose route leaves the drawn one)
          const t1 = rows.find((r) => r.id === 't1'), t5 = rows.find((r) => r.id === 't5'), graph = (s) => (s === 'S' ? null : 'not covered');
          const city = { t1: P.whereDriven({ ...t1, shape: 'S' }, here, built, () => null, graph), t1x: P.whereDriven({ ...t1, shape: 'X' }, here, built, () => null, graph),
            t5: P.whereDriven({ ...t5, shape: 'S' }, here, built, () => 'leaves it', graph), t5x: P.whereDriven({ ...t5, shape: 'X' }, here, built, () => 'leaves it', graph) };
          return { line: ids('line'), hour: ids('hour'), beta: ids('stop', { stop: 'Beta' }), one: ids('line', { line: '2' }),
            at: P.pickRows(rows, day, { mode: 'stop', stop: 'Beta' }).map((r) => P.hm(r.at)), where,
            t3: rows.find((r) => r.id === 't3'), names: P.stopNames(day), city };
        }""", T.FACTS)
        # (group "1" holds lines 1 and 2; run 1 = t1-t4, run 3 (the observed gap) = t5, t6)
        self.assertEqual(got["line"], ["t1", "t2", "t3", "t4", "t5", "t6"])
        self.assertEqual(got["hour"], ["t1", "t2", "t5", "t3", "t6", "t4"])
        self.assertEqual(got["beta"], ["t1", "t2", "t5", "t6", "t3", "t4"])  # (both of Beta's platforms)
        self.assertEqual(got["at"], ["05:40", "05:50", "06:30", "06:45", "07:00", "07:00"])
        self.assertEqual(got["one"], ["t3"])
        self.assertEqual(got["where"]["t5"], {"here": 0})
        self.assertEqual(got["where"]["t3"], {"line": "2"})
        self.assertEqual(got["where"]["t1"], {"not": True, "why": "the trip has no shape"})  # (line 1 from the depot: no built line starts there)
        self.assertEqual(got["city"], {"t1": {"city": True}, "t1x": {"not": True, "why": "not covered"},
                                       "t5": {"city": True}, "t5x": {"not": True, "why": "leaves it"}})
        self.assertEqual((got["t3"]["group"], got["t3"]["run"], got["t3"]["digit"], got["t3"]["nth"], got["t3"]["of"]),
                         ("1", 1, 3, 3, 4))
        self.assertEqual(got["names"], ["Alfa", "Beta", "Depo"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
