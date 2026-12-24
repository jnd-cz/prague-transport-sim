# SPDX-License-Identifier: AGPL-3.0-or-later
"""The review directory's index (#288): which files are sets, their issue and lines: python -I tools/test_review_sets.py"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import review_sets  # noqa: E402

LINES = ["9", "17", "22", "23", "37"]


class Index(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = os.path.join(self.tmp.name, "reports", "review")
        os.makedirs(self.folder)

    def write(self, name, doc):
        with open(os.path.join(self.folder, name), "w", encoding="utf-8") as f:
            json.dump(doc, f)

    def sets(self):
        return {os.path.basename(s["file"]): s for s in review_sets.sets(self.folder, LINES)}

    def test_issue_and_lines_from_the_file_then_findings_then_the_name(self):
        self.write("stop-signs-17.json", {"issue": 258, "findings": [{"x": 1.0, "y": 2.0}]})
        self.write("crossings.json", {"issue": 146, "title": "Crossings", "findings": [{"x": 1, "y": 2, "line": 17}]})
        self.write("radius.json", {"issue": 197, "findings": [{"x": 1, "y": 2, "lines_near": [23, 9]}, {"x": 3, "y": 4, "lines_near": [23]}]})
        self.write("sources.json", {"issue": 20, "line": "17", "about": "Track sources", "findings": [{"x": 0, "y": 0}]})
        s = self.sets()
        self.assertEqual(s["stop-signs-17.json"]["lines"], ["17"])
        self.assertEqual((s["crossings.json"]["lines"], s["crossings.json"]["title"]), (["17"], "Crossings"))
        self.assertEqual(s["radius.json"]["lines"], ["9", "23"])
        self.assertEqual((s["sources.json"]["title"], s["sources.json"]["waitsFor"]), ("Track sources", 237))  # (#20 closed into #237)
        self.assertTrue(all(not x["unknown"] for x in s.values()))

    def test_a_span_queue_and_a_file_without_findings_are_not_sets(self):
        self.write("heights.json", {"span_file": "reports/review/spans.json", "findings": [{"x": 1, "y": 2, "kind": "trackheight", "id": "a"}]})
        self.write("spans.json", {"spans": [{"x": 1, "y": 2}]})
        self.write("calibration.json", {"groups": {"a": 1}})
        self.write("index.json", {"sets": [{"x": 1, "y": 2}]})
        self.assertEqual(sorted(self.sets()), ["heights.json"])

    def test_known_fills_what_a_tool_does_not_write_and_the_rest_is_listed_unknown(self):
        self.write("track-z.json", {"about": "Archived heights", "findings": [{"x": 1, "y": 2}]})
        self.write("mystery.json", {"findings": [{"x": 1, "y": 2}]})
        with mock.patch.dict(review_sets.KNOWN, {"track-z.json": {"issue": 106, "lines": ["17"]}}, clear=True):
            s = self.sets()
        self.assertEqual((s["track-z.json"]["issue"], s["track-z.json"]["lines"], s["track-z.json"]["title"]), (106, ["17"], "Archived heights"))
        self.assertEqual(s["mystery.json"]["unknown"], ["issue", "lines"])

    def test_a_set_by_rule_carries_its_classes_and_what_its_rules_decide(self):
        # (#729, tools/review_rule.py: the split class has no cards of its own; its parts' byRule add up)
        classes = [{"class": "c", "rule": "r", "members": 30, "answered": 1, "against": 1, "splitBy": "d", "into": ["c/a", "c/b"]},
                   {"class": "c/a", "parent": "c", "rule": "r", "members": 10, "answered": 1, "against": 1, "cards": 9, "byRule": 0},
                   {"class": "c/b", "parent": "c", "rule": "r", "members": 20, "answered": 0, "against": 0, "cards": 10, "byRule": 10}]
        self.write("ruled.json", {"issue": 1, "line": "9", "classes": classes, "findings": [{"x": 1, "y": 2, "class": "c/a"}]})
        self.write("wrong.json", {"issue": 1, "line": "9", "classes": [{"class": "c", "members": 5, "answered": 0, "cards": 1, "byRule": 1}],
                                  "findings": [{"x": 1, "y": 2, "class": "c"}]})
        self.write("plain.json", {"issue": 1, "line": "9", "findings": [{"x": 1, "y": 2}]})
        s = self.sets()
        self.assertEqual((s["ruled.json"]["classes"], s["ruled.json"]["byRule"], s["ruled.json"].get("problems")), (2, 10, None))
        self.assertEqual(len(s["wrong.json"]["problems"]), 1)
        self.assertNotIn("classes", s["plain.json"])

    def test_a_file_with_no_finding_left_is_a_stub(self):
        self.write("empty.json", {"issue": 1, "findings": []})
        self.write("spans.json", {"spans": []})
        self.write("a-9.json", {"issue": 1, "findings": [{"x": 1, "y": 2}]})
        self.assertEqual(review_sets.stubs(self.folder), ["empty.json"])

    def test_a_card_settled_on_the_photos_is_no_finding(self):
        settled = [{"x": 5, "y": 6, "v": "right", "by": "photo"}]
        self.write("a-9.json", {"issue": 1, "findings": [{"x": 1, "y": 2}], "settled": settled})
        self.write("all.json", {"issue": 1, "findings": [], "settled": settled})
        self.assertEqual(self.sets()["a-9.json"]["findings"], 1)
        self.assertEqual(review_sets.stubs(self.folder), ["all.json"])

    def test_build_without_github(self):
        self.write("a-9.json", {"issue": 1, "findings": [{"x": 1, "y": 2}, {"x": 3, "y": 4}]})
        with mock.patch.object(review_sets, "lines_of", return_value=LINES):
            index = review_sets.build(self.tmp.name, github=False)
        self.assertEqual([(s["file"], s["findings"], s["lines"]) for s in index["sets"]], [("reports/review/a-9.json", 2, ["9"])])
        self.assertEqual((index["lines"], index["questions"]), (LINES, []))

    def test_the_same_tree_builds_the_same_index_a_minute_later(self):
        # (#386: the index carried its build time, so every deploy uploaded it again)
        import time
        self.write("a-9.json", {"issue": 1, "findings": [{"x": 1, "y": 2}]})
        with mock.patch.object(review_sets, "lines_of", return_value=LINES):
            first = json.dumps(review_sets.build(self.tmp.name, github=False))
            with mock.patch.object(time, "strftime", return_value="a minute later"):
                self.assertEqual(json.dumps(review_sets.build(self.tmp.name, github=False)), first)


class KerbLists(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        os.makedirs(os.path.join(self.tmp.name, "data"))

    def survey(self, line, review):
        doc = {"areas": [], "provenance": {"areas": {"checks": {"kerbs": {"platformSteps": [], "review": review, "notKerb": {}}}}}}
        with open(os.path.join(self.tmp.name, "data", f"line{line}.dtm.json"), "w", encoding="utf-8") as f:
            json.dump(doc, f)

    def build(self, state=None):
        info = {review_sets.KERB_ISSUE: {"title": "Kerbs", "state": state}} if state else {}
        with mock.patch.object(review_sets, "lines_of", return_value=LINES), mock.patch.object(review_sets, "issues", return_value=info), \
                mock.patch.object(review_sets, "questions", return_value=[]):
            return review_sets.build(self.tmp.name, github=bool(state))["sets"]

    ROW = {"c": "sidewalk", "line": "foot", "x": -2319.8, "y": 7.0, "kerb": 40, "terrainOff": 0.2, "basis": "terrain"}

    def test_a_line_with_a_list_is_a_set_under_the_issue_keyed_as_review_mode_keys_it(self):
        self.survey("17", [self.ROW, {**self.ROW, "c": "island", "line": "top", "x": 5.0}])
        s = self.build()
        self.assertEqual([(x["file"], x["lines"], x["issue"], x["findings"], x["unknown"]) for x in s],
                         [("data/line17.dtm.json", ["17"], review_sets.KERB_ISSUE, 2, [])])
        self.assertEqual(s[0]["ids"], ["kerbs|sidewalk foot|-2319.8,7.0", "kerbs|island top|5.0,7.0"])

    def test_no_survey_file_or_an_empty_list_is_no_set(self):
        self.survey("17", [])
        self.assertEqual(self.build(), [])

    def test_it_leaves_the_directory_when_the_issue_closes(self):
        self.survey("17", [self.ROW])
        self.assertEqual(len(self.build("OPEN")), 1)
        self.assertEqual(self.build("CLOSED"), [])


class Committed(unittest.TestCase):
    def test_every_committed_set_names_its_issue_and_lines(self):
        unknown = [s["file"] for s in review_sets.sets() if s["unknown"]]
        self.assertEqual(unknown, [], "give the set's tool an issue and lines to write, or a KNOWN entry")

    def test_no_committed_set_is_an_empty_stub(self):
        # (#729: a tool whose set has no card left deletes the file)
        self.assertEqual(review_sets.stubs(), [])

    def test_every_committed_set_by_rule_adds_up(self):
        self.assertEqual({os.path.basename(s["file"]): s["problems"] for s in review_sets.sets() if s.get("problems")}, {})

    def test_every_known_entry_is_a_set(self):
        names = {os.path.basename(s["file"]) for s in review_sets.sets()}
        self.assertEqual(sorted(set(review_sets.KNOWN) - names), [])

    def test_every_answer_that_places_points_is_written_as_the_page_reads_it(self):
        # (#1068: tram-signals.json wrote the page's own name `placeOptions`, which src/reviewFindings.js does not
        # read from a file: its placing answers were saved at once with no point, and the page went on to the next card)
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        bad = {}

        def walk(o, name):
            if isinstance(o, list):
                for v in o:
                    walk(v, name)
            elif isinstance(o, dict):
                if isinstance(o.get("x"), (int, float)) and isinstance(o.get("y"), (int, float)):
                    wrong = sorted({"placeOptions", "placeOption"} & set(o))
                    opts = o.get("options") or []
                    lost = [a for a in [*(o.get("place_options") or {}), *([o["place_option"]] if "place_option" in o else [])]
                            if opts and a not in opts]
                    if wrong or lost:
                        bad.setdefault(name, f"{o.get('id', (o['x'], o['y']))}: {wrong or ''} {lost or ''}".strip())
                for v in o.values():
                    walk(v, name)
        for s in review_sets.sets():
            if s["file"].endswith(".json"):
                with open(os.path.join(root, s["file"]), encoding="utf-8") as f:
                    walk(json.load(f), os.path.basename(s["file"]))
        self.assertEqual(bad, {}, "write `place_options` / `place_option`, each an answer among the card's `options`")

    def test_a_set_a_build_reads_is_named_by_those_tools_and_marked(self):
        # (#416: track-heights.json was proposed for deletion once #202 closed, though the height build reads it)
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for name, tools in review_sets.READ_BY.items():
            for t in tools:
                with open(os.path.join(root, t), encoding="utf-8") as f:
                    self.assertIn(f"reports/review/{name}", f.read(), f"{t} no longer reads {name}: drop it from READ_BY")
        marked = {os.path.basename(s["file"]): s.get("readBy") for s in review_sets.sets()}
        self.assertEqual({n: marked.get(n) for n in review_sets.READ_BY}, review_sets.READ_BY)


def entry(name, issue=1, **kw):
    return {"file": f"reports/review/{name}", "issue": issue, "waitsFor": issue, "findings": 3, **kw}


class SharedIndex(unittest.TestCase):
    """The test host's index shared by main and the branches (#1076)."""
    KERB = {"file": "data/line9.dtm.json", "issue": 142, "waitsFor": 142, "ids": ["k"]}

    def test_a_branch_adds_or_replaces_only_its_sets(self):
        host = {"commit": "main1", "lines": LINES, "sets": [entry("a.json"), entry("other.json", branch="715-x"), self.KERB],
                "questions": []}
        ours = {"commit": "br1", "lines": LINES, "sets": [entry("a.json", findings=9), entry("mine.json"), entry("c.json"), self.KERB],
                "questions": [{"pr": 5}]}
        out = review_sets.with_sets(host, ours, {"reports/review/a.json", "reports/review/mine.json"}, "1076-x",
                                    {"reports/review/a.json": "h1", "reports/review/mine.json": "h2"})
        self.assertEqual([s["file"].rsplit("/", 1)[-1] for s in out["sets"]],
                         ["a.json", "other.json", "line9.dtm.json", "mine.json"], "c.json not sent: not listed")
        self.assertEqual((out["sets"][0]["findings"], out["sets"][0]["branch"], out["sets"][0]["sha256"]), (9, "1076-x", "h1"))
        self.assertEqual(out["sets"][1]["branch"], "715-x", "another branch's set stays")
        self.assertEqual((out["commit"], out["questions"]), ("main1", [{"pr": 5}]))
        # (a host without an index: ours with only the sets sent and the kerb lists)
        first = review_sets.with_sets(None, ours, {"reports/review/mine.json"}, "b", {"reports/review/mine.json": "h"})
        self.assertEqual([s["file"] for s in first["sets"]], ["data/line9.dtm.json", "reports/review/mine.json"])

    def test_main_keeps_the_sets_on_the_host_it_lacks_without_the_closed_ones(self):
        main = {"commit": "m2", "sets": [entry("a.json"), entry("b.json"), self.KERB]}
        host = {"commit": "m1", "sets": [
            entry("a.json"),                                          # main's own: main's entry
            entry("b.json", branch="1046-x", sha256="old"),           # a branch's b.json, main's not sent: the branch's
            entry("new.json", issue=715, branch="715-x"),             # a branch's set, on the host: kept
            entry("signals.json", issue=1068),                        # uploaded by hand before #1076: kept the same
            entry("gone.json", issue=715),                            # its file is not on the host: dropped
            entry("closed.json", issue=600, branch="600-x"),          # its issue closed: dropped
            {"file": "data/line17.dtm.json", "issue": 142}]}          # not a file in reports/review/: main's to list
        on_host = {"a.json", "b.json", "new.json", "signals.json", "closed.json", "index.json"}
        asked = []

        def info(ns):
            asked.append(ns)
            return {600: {"title": "t", "state": "CLOSED"}, 715: {"title": "World", "state": "OPEN"}}
        out, keep, closed = review_sets.kept(main, host, on_host, set(), {"reports/review/b.json": "main"}, info=info)
        names = [s["file"].rsplit("/", 1)[-1] for s in out["sets"]]
        self.assertEqual(names, ["a.json", "b.json", "line9.dtm.json", "new.json", "signals.json"])
        self.assertEqual(out["sets"][1]["branch"], "1046-x")
        self.assertEqual(out["sets"][3]["issueInfo"], {"title": "World", "state": "OPEN"})
        self.assertEqual(keep, ["reports/review/b.json", "reports/review/new.json", "reports/review/signals.json"])
        self.assertEqual(closed, ["reports/review/closed.json"])
        self.assertEqual(asked, [{1, 600, 715, 1068}])
        self.assertEqual(out["commit"], "m2")
        # main sends b.json again, or its b.json is the branch's: main's entry
        for sent, shas in (({"reports/review/b.json"}, {"reports/review/b.json": "main"}), (set(), {"reports/review/b.json": "old"})):
            out, keep, _ = review_sets.kept(main, host, on_host, sent, shas, info=info)
            self.assertNotIn("branch", out["sets"][1])
            self.assertNotIn("reports/review/b.json", keep)
        # GitHub not reachable: the host's last answer stays, nothing dropped for it
        out, _, closed = review_sets.kept(main, {"sets": [entry("new.json", issueInfo={"state": "OPEN"})]}, on_host, set(), {},
                                          info=lambda ns: {})
        self.assertEqual((out["sets"][-1]["issueInfo"], closed), ({"state": "OPEN"}, []))
        # a host without an index, or a broken one: main's
        for h in (None, {"sets": "x"}, [1]):
            self.assertEqual(review_sets.kept(main, h, on_host, set(), {}, info=info)[0], main)


if __name__ == "__main__":
    unittest.main()
