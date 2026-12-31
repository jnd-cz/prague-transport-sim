# SPDX-License-Identifier: AGPL-3.0-or-later
"""Source registry and provenance stamps: python -I tools/test_sources.py."""
import dataclasses
import fnmatch
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import snapshot  # noqa: E402
import sources as S  # noqa: E402

RAW = Path(__file__).resolve().parent.parent / 'raw'


class Registry(unittest.TestCase):
    def test_every_chain_names_known_sources_once(self):
        for layer, chain in S.LAYERS.items():
            self.assertTrue(chain, layer)
            self.assertEqual(len(set(chain)), len(chain), layer)
            for sid in chain:
                self.assertIn(sid, S.SOURCES, f"{layer}: {sid}")

    def test_sources_point_at_snapshot_groups_and_rules_have_none(self):
        groups = {g["name"] for g in snapshot.SOURCES}
        for sid, s in S.SOURCES.items():
            if sid.startswith("rule:"):
                self.assertIsNone(s.group, sid)
                self.assertEqual(s.attribution, "", sid)
            elif s.group:
                self.assertIn(s.group, groups, sid)
                self.assertIn(": ", s.attribution, sid)

    def test_every_source_has_a_licence_and_every_snapshot_group_a_raw_verdict(self):
        # #721: the licence table holds every source and group, so a new one cannot be published unweighed
        for sid, s in S.SOURCES.items():
            self.assertIn(s.licence, S.LICENCES, sid)
            if sid.startswith("rule:") or sid == "truth":
                self.assertEqual(s.licence, "project", sid)
        self.assertEqual(set(S.RAW), {g["name"] for g in snapshot.SOURCES})
        for g, (ok, why) in S.RAW.items():
            self.assertIn(ok, (True, False, None), g)
            self.assertTrue(why, g)
        self.assertIs(S.RAW["reference"][0], False)   # (manuals and recordings: private reference only)
        self.assertEqual(S.SOURCES["osm"].licence, "odbl-1.0")

    def test_what_may_be_published(self):
        provs = {"a.json": {"sources": {"osm": {}, "zps": {}}}, "b.json": None, "c.json": {"sources": {"zps": {}}}}
        self.assertEqual(S.used(provs), {"osm": 1, "zps": 2})
        self.assertEqual(S.unpublishable(provs), [])
        provs["d.json"] = {"sources": {"ipr-scheme": {}, "gone": {}}}
        # (the scheme's classes go out as IPR's other data: maintainer, #721, 2026-12-14)
        self.assertEqual([s for s, _ in S.unpublishable(provs)], ["gone"])
        waiting = dataclasses.replace(S.LICENCES["unstated"], built=None)   # (a licence still waiting for its answer)
        with mock.patch.dict(S.LICENCES, {"unstated": waiting}):
            self.assertEqual([s for s, _ in S.unpublishable(provs)], ["gone", "ipr-scheme"])
            self.assertIn("waits for the maintainer's answer", dict(S.unpublishable(provs))["ipr-scheme"])
            self.assertIn("built data may be published: **ask**", S.licence_table())

    def test_the_notice_credits_every_holder(self):
        text = S.notice({"a.json": {"sources": {"osm": {"date": "state 2026-11-04"}}}, "tiles/x.bin": None}, "alpha-7",
                        {"snapshot": "2026-12-14a", "built_at_commit": "d22ab5b6", "files": {"a.json": {}, "tiles/x.bin": {}}})
        self.assertIn("# Licences and attributions of the built data of alpha-7", text)
        self.assertIn("2 files of `data/`", text)
        self.assertIn("source snapshot 2026-12-14a, built at commit d22ab5b6", text)
        for s in S.SOURCES.values():
            if s.attribution:
                self.assertIn(s.attribution.partition(": ")[2], text, s.title)
        self.assertIn("| OpenStreetMap, Geofabrik extract | Map data: © OpenStreetMap contributors (ODbL) | "
                      "[Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | state 2026-11-04 | 1 |",
                      text)
        self.assertIn("1 of the files carry no provenance of their own yet", text)
        self.assertIn("ODbL 4.6.b", text)
        table = S.licence_table()
        self.assertIn("| `dtm-di` |", table)
        self.assertIn("dtm-di: **ask**", table)
        self.assertNotIn("built data may be published: **ask**", table)

    @unittest.skipUnless((RAW / 'dtm-di/provenance.json').exists(), 'fetch the snapshot: raw/dtm-di/')
    def test_snapshot_dates_resolve(self):
        for sid, s in S.SOURCES.items():
            self.assertTrue(S.dated(sid) or sid.startswith("rule:") or s.date_kind == "records", sid)

    def test_a_source_dated_per_record_dates_every_record(self):
        # the maintainer's facts have no snapshot date: each record names when and where it was said (#239)
        per_record = [sid for sid, s in S.SOURCES.items() if s.date_kind == "records"]
        self.assertEqual(per_record, ["truth"])
        self.assertEqual((S.SOURCES["truth"].group, S.SOURCES["truth"].date), (None, ""))
        truth = json.loads((RAW.parent / 'data/truth.json').read_text(encoding='utf-8'))
        undated = []

        def walk(v, path):
            if isinstance(v, list):
                for i, x in enumerate(v):
                    walk(x, f"{path}[{i}]")
            elif isinstance(v, dict):
                # a record: a fact's text, an answer or a value; it must carry its source
                if any(k in v for k in ("text", "answer", "value")) and not v.get("source"):
                    undated.append(path)
                for k, x in v.items():
                    walk(x, f"{path}.{k}")
        walk(truth, "")
        self.assertEqual(undated, [])


class Readings(unittest.TestCase):
    """The project's own readings registered as sources (#1603): each with its group, its files and what its blind re-read found."""

    def test_a_reading_is_a_source_that_says_what_is_not_fit(self):
        groups = {g["name"]: g for g in snapshot.SOURCES}
        self.assertIn("bus-stops-read", S.READINGS)
        for sid, r in S.READINGS.items():
            s, g = S.SOURCES[sid], groups[S.SOURCES[sid].group]
            self.assertIs(S.RAW[s.group][0], True, sid)
            for path, (size, sha) in r["files"].items():      # (each file in its group's folder, with a size and a whole hash)
                self.assertTrue(any(fnmatch.fnmatch(path, pat) for pat in g["globs"]), path)
                self.assertGreater(size, 0, path)
                self.assertRegex(sha, r"^[0-9a-f]{64}$", path)
            for name, path in filter(None, (r["pack"], r.get("later"))):
                self.assertIn(path, r["files"], sid)
                self.assertIn(name, g["source"], sid)
            self.assertLessEqual(r.get("awaits", set()), set(r["files"]), sid)
            # what is not fit is said wherever a reader of the source looks first: the source's note and the snapshot's words on the group,
            # both naming where the re-read is written
            (pr,) = set(re.findall(r"PR #\d+", s.note))
            self.assertIn(pr, r["checked"], sid)
            self.assertIn(pr, g["source"], sid)
            self.assertTrue(r["unfit"], sid)
            for words in (s.note, g["source"]):
                self.assertRegex(words, "NOT FIT|EXCEPT", sid)
            for field, (bad, why) in r["unfit"].items():
                self.assertTrue(callable(bad) and why, f"{sid} {field}")
        for words in (S.SOURCES["bus-stops-read"].note, groups["bus-stop-reading"]["source"]):
            self.assertIn("a sign post read `low`", words)
            self.assertIn("a bus lane's `yes`", words)

        for words in (S.SOURCES["railways-read"].note, groups["railway-reading"]["source"]):
            for what in ("dwarf signal", "read `low`", "only one flight shows", "the reader alone has"):
                self.assertIn(what, words)

    def test_what_is_not_fit_is_named_for_each_list_of_the_railways(self):
        named = lambda **r: sorted(S.unfit("railways-read", r))  # noqa: E731
        track = lambda sure: [1.0, 2.0, "wood", "used", sure]  # noqa: E731
        self.assertEqual(named(tracks=[track("high"), track("medium")]), [])
        self.assertEqual(named(tracks=[track("high"), track("low")]), ["bed"])
        self.assertEqual(named(tracks=2, way="road", barrier="none"), [])      # (a crossing's count of tracks)
        self.assertEqual(named(k="mast", sure="low", at=[1.0, 2.0]), [])       # (a support)
        self.assertEqual(named(k="mast", sure="low", at=[1.0, 2.0], faces="?"), ["signal"])
        self.assertEqual(named(k="mast", sure="medium", at=[1.0, 2.0], faces="?"), [])
        self.assertEqual(named(k="dwarf", sure="high", at=[1.0, 2.0], faces="?"), ["signal"])
        self.assertEqual(named(id=1, node=[1.0, 2.0], at=None), [])             # (OSM's signal without a foot)
        self.assertEqual(named(k="plate", flights="both"), [])
        self.assertEqual(named(k="plate", flights="april"), ["plate"])
        # what later readers and OSM say of a weak record; where they say nothing the first reading's verdict stands
        low = [track("low"), track("high"), track("low")]
        self.assertEqual(named(tracks=low, settled=[True, None, True]), [])
        for no in (False, None):
            self.assertEqual(named(tracks=low, settled=[True, None, no]), ["bed"])
        self.assertEqual(named(k="dwarf", sure="medium", at=[1.0, 2.0], faces="?", osm=True, second=False), [])
        self.assertEqual(named(k="dwarf", sure="medium", at=[1.0, 2.0], faces="?", osm=False, second=True), ["signal"])
        self.assertEqual([named(k="plate", flights="april", seen=w) for w in (True, False, None)], [[], ["plate"], ["plate"]])
        self.assertEqual([named(k="plate", flights="both", seen=w) for w in (True, False, None)], [[], ["plate"], []])
        self.assertEqual(named(access=[{"kind": "stairs"}], access_read_alone=[]), [])
        self.assertEqual(named(access=[], access_read_alone=[{"kind": "ramp"}]), ["access_read_alone"])

    def test_later_words_hold_for_their_own_readings_only(self):
        pack = lambda doc: gzip.compress(json.dumps(doc).encode())  # noqa: E731
        raw = pack({"rows": [{"tracks": [[0, 0, "wood", "used", "low"]]}], "signals": [{"at": None}, {"at": [1, 2]}], "plates": [{"flights": "both"}]})
        words = {"of": hashlib.sha256(raw).hexdigest(), "beds": {"0": [True]}, "signals": {"1": {"osm": True, "second": None}}, "plates": [False]}
        doc = S.settled(raw, pack(words))
        self.assertEqual((doc["rows"][0]["settled"], doc["signals"][1]["osm"], "osm" in doc["signals"][0], doc["plates"][0]["seen"]), ([True], True, False, False))
        with self.assertRaises(ValueError):
            S.settled(raw, pack({**words, "of": "0" * 64}))
        with self.assertRaises(ValueError):
            S.settled(raw, pack({**words, "plates": []}))

    def test_what_is_not_fit_is_named_record_by_record(self):
        named = lambda **r: sorted(S.unfit("bus-stops-read", r))  # noqa: E731
        self.assertEqual(named(sign=[1.0, 2.0, "high"], buslane=["no", "?"]), [])
        self.assertEqual(named(sign=[1.0, 2.0, "medium"], buslane=["?", "?"]), [])
        self.assertEqual(named(sign=None, buslane=["no", "no"]), [])
        self.assertEqual(named(sign=[1.0, 2.0, "low"], buslane=["no", "no"]), ["sign"])
        self.assertEqual(named(sign=None, buslane=["yes", "no"]), ["buslane"])
        self.assertEqual(named(sign=[1.0, 2.0, "low"], buslane=["?", "yes"]), ["buslane", "sign"])
        self.assertIn("14 of 19", S.unfit("bus-stops-read", {"sign": [1.0, 2.0, "low"]})["sign"])
        with self.assertRaises(KeyError):      # (a source that was not read again blind has no verdict to pass for one)
            S.unfit("osm", {})

    def test_a_reading_is_held_to_its_files(self):
        # the files in raw/ (gathered or fetched) and the snapshot's list (once a snapshot pins them) are the ones registered
        listed = {f["path"]: f for g in S._snapshot()["groups"] for f in g["files"]}
        held = 0
        for sid, r in S.READINGS.items():
            for path, (size, sha) in r["files"].items():
                earlier = r.get("earlier", {}).get(path)      # (the snapshot pins the reading before this one: the next one takes these files)
                if path in listed and listed[path]["sha256"] != earlier:
                    self.assertEqual((listed[path]["size"], listed[path]["sha256"]), (size, sha), f"the snapshot's {path}")
                    held += 1
                if (RAW.parent / path).exists() and snapshot.sha256(RAW.parent / path) != earlier:
                    self.assertEqual(((RAW.parent / path).stat().st_size, snapshot.sha256(RAW.parent / path)), (size, sha), path)
                    held += 1
            of_group = {p for p, f in listed.items() if fnmatch.fnmatch(p, f"raw/{S.SOURCES[sid].group}/*")}
            if of_group:      # (a snapshot with the group has every file of it and no other, but for those named as registered ahead of it)
                self.assertLessEqual(of_group, set(r["files"]), sid)
                self.assertLessEqual(set(r["files"]) - of_group, r.get("awaits", set()), sid)
        if not held:
            self.skipTest("no reading's files in raw/ and no snapshot pins them yet")

    def test_what_is_not_fit_is_named_for_the_lamps(self):
        named = lambda **r: sorted(S.unfit("lamps-read", r))  # noqa: E731
        self.assertEqual(named(stands="none", readers=["none", "none"]), [])
        self.assertEqual(named(stands="none", readers=["none", "none", "none"]), [])
        self.assertEqual(named(stands="none", readers=["none"]), ["stands"])
        self.assertEqual(named(stands="none", readers=["none", "off"]), ["stands"])
        self.assertEqual(named(stands="none", readers=["none", "off"], third="gone"), [])
        self.assertEqual(named(stands="there", readers=["there"]), [])
        self.assertEqual([sorted(S.unfit("lamps-found", {"sure": s})) for s in ("high", "medium", "low")], [[], [], ["sure"]])
        self.assertEqual([sorted(S.unfit("lamps-found", {"sure": "low", "final": s})) for s in ("lamp", "open")], [[], ["sure"]])

    @unittest.skipUnless((RAW / "lamp-search/readers.json.gz").exists(), "gather or fetch raw/lamp-search/")
    def test_the_lamps_records_have_the_form_the_verdict_reads(self):
        load = lambda name: json.loads(gzip.decompress((RAW / name).read_bytes()))  # noqa: E731
        rows, found = load("lamp-reading/lamps.json.gz"), load("lamp-search/found.json.gz")
        self.assertEqual(load("lamp-reading/readers.json.gz")["lamps"], rows)      # (the hand-overs hold the very records)
        self.assertEqual(load("lamp-search/readers.json.gz")["found.json"], found)
        none = [r for r in rows["lamps"] if r["stands"] == "none"]
        self.assertEqual((len(none), sum(not S.unfit("lamps-read", r) for r in none)), (2081, 2079))      # (three of these farther than 150 m from a track, which nobody checked)
        self.assertEqual((len(found["found"]), sum(not S.unfit("lamps-found", f) for f in found["found"])), (3033, 3033))

    @unittest.skipUnless((RAW / "bus-stop-reading/readings.json.gz").exists() and (RAW / "bus-stop-reading/readers.json.gz").exists(),
                         "gather or fetch raw/bus-stop-reading/")
    def test_the_bus_stops_records_have_the_form_the_verdict_reads(self):
        load = lambda name: json.loads(gzip.decompress((RAW / "bus-stop-reading" / name).read_bytes()))  # noqa: E731
        doc = load("readings.json.gz")
        self.assertEqual(load("readers.json.gz")["readings"], doc)      # (the hand-over holds the very records by place)
        self.assertEqual(len(doc["stops"]), 3337)
        n = {"sign": 0, "buslane": 0}
        for r in doc["stops"]:
            self.assertTrue(r["sign"] is None or len(r["sign"]) == 3 and r["sign"][2] in ("high", "medium", "low"), r["stop"])
            self.assertTrue(len(r["buslane"]) == 2 and set(r["buslane"]) <= {"no", "yes", "?"}, r["stop"])
            for field in S.unfit("bus-stops-read", r):
                n[field] += 1
        self.assertEqual(n, {"sign": 638, "buslane": 185})      # (stop points whose post, or bus lane, no build takes from the reading)

    @unittest.skipUnless((RAW / "railway-reading/readings.json.gz").exists() and (RAW / "railway-reading/readers.json.gz").exists(),
                         "gather or fetch raw/railway-reading/")
    def test_the_railways_records_have_the_form_the_verdict_reads(self):
        load = lambda name: json.loads(gzip.decompress((RAW / "railway-reading" / name).read_bytes()))  # noqa: E731
        doc = load("readings.json.gz")
        self.assertEqual(load("readers.json.gz")["readings"], doc)      # (the hand-over holds the very records by place)
        lists = {k: v for k, v in doc.items() if isinstance(v, list)}
        self.assertEqual({k: len(v) for k, v in lists.items()}, {"platforms": 122, "rows": 2461, "supports": 4544, "over": 360, "crossings": 95, "signals": 2376,
                                                                 "plates": 1531, "markers": 1222})
        n = {}
        for name, them in lists.items():
            for r in them:
                for field in S.unfit("railways-read", r):
                    n[name, field] = n.get((name, field), 0) + 1
        self.assertEqual(n, {("rows", "bed"): 868, ("signals", "signal"): 412, ("plates", "plate"): 479, ("platforms", "access_read_alone"): 36})
        self.assertEqual(sum(t[-1] == "low" for r in doc["rows"] for t in r["tracks"]), 1828)

    @unittest.skipUnless(all((RAW / "railway-reading" / name).exists() for name in ("readings.json.gz", "settled.json.gz", "second-readers.json.gz")),
                         "gather or fetch raw/railway-reading/ with the later readers' files")
    def test_the_later_words_settle_the_railways_records(self):
        raw = lambda name: (RAW / "railway-reading" / name).read_bytes()  # noqa: E731
        doc = S.settled(raw("readings.json.gz"), raw("settled.json.gz"))
        n = {name: sum(field in S.unfit("railways-read", r) for r in doc[name]) for name, field in (("rows", "bed"), ("signals", "signal"), ("plates", "plate"))}
        self.assertEqual(n, {"rows": 462, "signals": 148, "plates": 269})
        low = [w for r in doc["rows"] for t, w in zip(r["tracks"], r.get("settled", [None] * len(r["tracks"]))) if t[-1] == "low"]
        self.assertEqual([low.count(w) for w in (True, False, None)], [1049, 365, 414])
        # the words are the ones the later readers' own file holds
        later = json.loads(gzip.decompress(raw("second-readers.json.gz")))
        self.assertEqual(sum(w["what"] == "bed" and w["confirmed"] is True for w in later["weak"]), 1049)
        self.assertEqual(sum(q.get("confirmed") is True for q in later["plates"]), sum(r["seen"] is True for r in doc["plates"]))


class Stamp(unittest.TestCase):
    def test_counts_must_cover_the_chain(self):
        with self.assertRaises(ValueError):
            S.entry("terrain", [1, 2])
        with self.assertRaises(KeyError):
            S.single("terrain", "osm", 3)

    def test_tools_writing_one_file_add_their_lists(self):
        p = S.stamp("a.py", {"terrain": S.single("terrain", "coarse", 100, "cells")})
        p = S.stamp("b.py", {"clearances": S.entry("clearances", [3, 2])}, p)
        self.assertEqual(set(p["lists"]), {"terrain", "clearances"})
        self.assertEqual(p["lists"]["terrain"]["tool"], "a.py")
        self.assertEqual(p["lists"]["clearances"]["levels"], ["osm", "rule:assumed"])
        self.assertEqual(list(p["sources"]), ["coarse", "osm", "rule:assumed"])
        self.assertNotIn("attribution", p["sources"]["rule:assumed"])

    def test_facts_are_kept_per_section_and_dropped_when_none_applies(self):
        p = S.stamp("a.py", {"clearances": S.entry("clearances", [3, 2])})
        self.assertNotIn("facts", p)  # no tool stated one: the provenance is as before #670
        f = [{"id": "b", "state": "holds"}, {"id": "a", "state": "matches"}]
        p = S.stamp("speeds.py", {}, p, facts={"postedSpeeds": f})
        p = S.stamp("signs.py", {}, p, facts={"stopSigns": [{"id": "s", "state": "agrees"}]})
        self.assertEqual(p["facts"]["postedSpeeds"], {"tool": "speeds.py", "facts": sorted(f, key=lambda e: e["id"])})
        self.assertEqual(set(p["facts"]), {"postedSpeeds", "stopSigns"})
        self.assertEqual(set(p["lists"]), {"clearances"})
        p = S.stamp("speeds.py", {}, p, facts={"postedSpeeds": []})
        self.assertEqual(set(p["facts"]), {"stopSigns"})
        with self.assertRaises(ValueError):
            S.stamp("x.py", {}, facts={"postedSpeeds": [{"id": "a", "state": "fine"}]})

    def test_fact_states(self):
        st = S.fact_state
        self.assertEqual([st(65, 60, 60), st(65, 60, 65), st(65, 60, 70), st(65, 60, None)],
                         ["holds", "matches", "changed", "changed"])
        self.assertEqual([st(65, None, 70), st(65, None, None)], ["holds", "holds"])  # nothing recorded: no change seen
        near = lambda a, b: abs(a - b) <= 1  # noqa: E731
        self.assertEqual([st(10, 3, 10.8, near), st(10, 3, 3.5, near), st(10, 3, 6, near)], ["matches", "holds", "changed"])
        # the source as when the maintainer answered holds, even within the fact's tolerance: they set theirs apart from it
        self.assertEqual([st(10, 9.5, 9.5, near), st(10, 9.5, 9.6, near), st(10, 9.5, 9.6, near, unchanged=near)],
                         ["holds", "matches", "holds"])
        self.assertEqual([st(10, 10, 10.5, near, confirms=True), st(10, 10, 12, near, confirms=True),
                          st(10, 10, None, confirms=True)], ["agrees", "moved", "moved"])

    def test_a_level_with_no_features_is_not_a_source(self):
        p = S.stamp("c.py", {"blocks": S.entry("terrain", [5, 0, 0], "blocks", {"x": 1})})
        self.assertEqual(list(p["sources"]), ["ipr-dtm"])
        self.assertEqual(p["lists"]["blocks"]["checks"], {"x": 1})

    def test_credits_once_per_source(self):
        a = S.stamp("a.py", {"roads": S.single("streets", "osm", 1), "green": S.single("areas", "osm", 1)})
        b = S.stamp("b.py", {"stop": S.single("signals", "osm", 1)})
        self.assertEqual(S.attribution(a, b), "Map data: © OpenStreetMap contributors (ODbL).")
        c = S.stamp("c.py", {"t": S.single("trees", "trees", 1), "w": S.single("walls", "walls", 1)})
        self.assertEqual(S.attribution(c), "Trees, Retaining walls: datový podklad © IPR Praha (CC BY 4.0).")


if __name__ == "__main__":
    unittest.main()
