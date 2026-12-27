# SPDX-License-Identifier: AGPL-3.0-or-later
"""An issue's session started and finished (#727): python -I tools/test_session.py

The commands tools/session.py gives git and gh, on a fake runner: nothing is created or removed for real."""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session  # noqa: E402


class Fake:
    """A runner that records the commands and answers the reads."""

    def __init__(self, issue=None, branches="", prs=None, dirty="", stacked=None, worktrees="", merged_tree="other"):
        self.issue = issue or {"title": "Checks: the stops check rides with the drive", "state": "OPEN",
                               "labels": [{"name": "lane:tooling"}, {"name": "agent:claude"}]}
        self.ignored = []
        self.branches, self.prs, self.dirty, self.seen, self.stacked = branches, prs or [], dirty, [], stacked or []
        self.merged_tree = merged_tree  # (git merge-tree's answer; main's own tree is "main")
        self.worktrees = worktrees  # (git worktree list --porcelain)

    def __call__(self, *cmd, cwd=session.ROOT, check=True):
        self.seen.append(cmd)
        if cmd[:3] == ("gh", "issue", "view"):
            return json.dumps(self.issue), 0
        if cmd[:3] == ("git", "branch", "--list"):
            return self.branches, 0
        if cmd[:3] == ("git", "worktree", "list"):
            return self.worktrees, 0
        if cmd[:3] == ("gh", "pr", "merge"):
            for p in self.prs:
                p["state"] = "MERGED"
        if cmd[:3] == ("gh", "pr", "list"):
            return json.dumps(self.stacked if "--base" in cmd else self.prs), 0
        if cmd[:3] == ("git", "status", "--short"):
            return ("\n".join(f"!! {p}" for p in self.ignored) if "--ignored" in cmd else self.dirty), 0
        if cmd[:2] == ("git", "merge-tree"):
            return self.merged_tree, int(self.merged_tree.startswith("conflict"))
        if cmd[:2] == ("git", "rev-parse"):
            return "main", 0
        return "", 0

    def ran(self, *head):
        return [c for c in self.seen if c[:len(head)] == head]


class Slug(unittest.TestCase):
    def test_the_first_words_that_say_something(self):
        self.assertEqual(session.slug("Checks: the stops check rides with the drive"), "checks-stops-check")
        self.assertEqual(session.slug("The ground and the network as rebuild steps; one build ID"), "ground-network-rebuild")
        self.assertEqual(session.slug("dtm.py: a survey layer it does not know stops the build"), "dtm-py")
        self.assertEqual(session.slug("AGENTS.md to about 100 lines"), "agents-md-about")
        self.assertEqual(session.slug("…"), "work")


class Start(unittest.TestCase):
    def test_worktree_email_data_and_label_in_order(self):
        r, said = Fake(), []
        with mock.patch.object(session.os.path, "exists", return_value=False):
            wt, branch = session.start(708, name="stops-with-drive", run=r, out=said.append)
        self.assertEqual(branch, "708-stops-with-drive")
        self.assertTrue(wt.endswith("-708"))
        kinds = [c[:3] for c in r.seen]
        order = [("git", "worktree", "add"), ("git", "config", "user.email"), ("gh", "issue", "edit")]
        self.assertEqual([k for k in kinds if k in order], order)
        self.assertEqual(r.ran("git", "worktree", "add")[0][3:], ("-q", wt, "-b", branch, "origin/main"))
        self.assertTrue(any("data-fetch" in c for c in r.seen) and not any(c[-1] == "fetch" for c in r.seen))
        self.assertEqual(r.ran("gh", "issue", "edit")[0][-1], "agent:claude")
        self.assertIn("lane:tooling", said[0])

    def test_a_build_also_fetches_raw(self):
        r = Fake()
        with mock.patch.object(session.os.path, "exists", return_value=False):
            session.start(708, agent="codex", raw=True, run=r, out=lambda s: None)
        self.assertTrue(any(c[-1] == "fetch" for c in r.seen))
        self.assertEqual(r.ran("gh", "issue", "edit")[0][-1], "agent:codex")

    def test_refuses_a_closed_issue_an_existing_folder_or_branch(self):
        closed = Fake(issue={"title": "x", "state": "CLOSED", "labels": []})
        with self.assertRaises(SystemExit):
            session.start(1, run=closed)
        with mock.patch.object(session.os.path, "exists", return_value=True), self.assertRaises(SystemExit):
            session.start(708, run=Fake())
        r = Fake(branches="708-older-name")
        with mock.patch.object(session.os.path, "exists", return_value=False), self.assertRaises(SystemExit):
            session.start(708, run=r)
        self.assertFalse(r.ran("git", "worktree", "add"))


class Claim(unittest.TestCase):
    """#1473: a session signs its issue's branch in the machine's sessions folder; every machine's are read."""

    def test_signed_changed_read_and_taken_away(self):
        with tempfile.TemporaryDirectory() as d:
            a = session.claim(708, "708-stops", "claude", root=d, by="pc", now=100, title="  Stops  with drive ", link="claude://x/local_1")
            self.assertEqual(a, {"issue": 708, "branch": "708-stops", "machine": "pc", "time": 100, "agent": "claude",
                                 "title": "Stops with drive", "link": "claude://x/local_1"})
            # (given again: what is named changes, the rest stays; "" takes a field off)
            b = session.claim(708, "708-stops", root=d, by="pc", now=200, waits="the night's checks", link="")
            self.assertEqual(b, {"issue": 708, "branch": "708-stops", "machine": "pc", "time": 200, "agent": "claude",
                                 "title": "Stops with drive", "waits": "the night's checks"})
            session.claim(9, "9-far", "codex", root=d, by="host-b", now=300, resume="codex resume abc")
            with open(os.path.join(d, "pc", "broken.json"), "w", encoding="utf-8") as f:
                f.write("{")
            self.assertEqual([(c["machine"], c["branch"]) for c in session.claims(d)], [("host-b", "9-far"), ("pc", "708-stops")])
            self.assertEqual(sorted(os.listdir(os.path.join(d, "pc"))), ["708-stops.json", "broken.json"])  # (no temp file left)
            self.assertTrue(session.unclaim("708-stops", root=d, by="pc"))
            self.assertFalse(session.unclaim("708-stops", root=d, by="pc"))
            self.assertEqual([c["branch"] for c in session.claims(d)], ["9-far"])
        self.assertEqual(session.claims(os.path.join(d, "none")), [])

    def test_the_folder_and_the_command(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"TRAM_SESSIONS": d, "TRAM_MACHINE": "My PC"}):
            self.assertEqual((session.sessions_dir(), session.machine_name()), (d, "my-pc"))
            with mock.patch.object(session, "branch_of", lambda n, run=None, named=None: named or "708-stops"), \
                    mock.patch("builtins.print") as said:
                session.main(["claim", "708", "--agent", "codex", "--title", "Stops", "--waits", "an answer"])
            self.assertIn("#708 708-stops signed on my-pc: agent codex, title Stops, waits an answer", said.call_args[0][0])
            self.assertEqual(session.claims(d)[0]["title"], "Stops")
        with mock.patch.dict(os.environ, {"TRAMDATA_CACHE": os.path.join("x", "cache")}, clear=False):
            os.environ.pop("TRAM_SESSIONS", None)
            self.assertEqual(session.sessions_dir(), os.path.join(os.path.abspath("x"), "sessions"))


class Hub:
    """GitHub as tell and wait ask it: the open PRs, and each issue's or PR's comments (posted ones are added)."""

    def __init__(self, prs=(), comments=None, down=False):
        self.prs, self.comments, self.down, self.seen, self.clock = list(prs), comments or {}, down, [], 0

    def __call__(self, *cmd, cwd=None, check=True):
        self.seen.append(cmd)
        if cmd[:3] == ("gh", "pr", "list"):
            return json.dumps(self.prs), 0
        if cmd[:2] == ("gh", "api") and "POST" in cmd:
            at = int(cmd[4].split("/")[-2])
            body = next(c for c in cmd if c.startswith("body="))[5:]
            self.comments.setdefault(at, []).append(self.said(self.clock, body))
            return "", 0
        if cmd[:2] == ("gh", "api"):
            if self.down:
                return "", 1
            return json.dumps(self.comments.get(int(cmd[2].split("/")[-2]), [])), 0
        return "", 0

    @staticmethod
    def said(t, body, user="jnd-cz"):
        return {"created_at": session.time.strftime("%Y-%m-%dT%H:%M:%SZ", session.time.gmtime(t)), "body": body,
                "user": {"login": user}, "html_url": f"https://x/c{t}"}


class Notes(unittest.TestCase):
    """#1473: a note for an issue's session goes on its open PR and wakes the session that waits."""
    PRS = [{"number": 720, "headRefName": "708-stops"}, {"number": 5, "headRefName": "7080-other"}]

    def test_a_note_goes_on_the_open_pr_else_on_the_issue(self):
        hub, said = Hub(self.PRS), []
        self.assertEqual(session.tell(708, " keep the times ", "answer", "Director on pc", run=hub, out=said.append), 720)
        post = hub.seen[-1]
        self.assertEqual(post[:5], ("gh", "api", "-X", "POST", "repos/{owner}/{repo}/issues/720/comments"))
        body = hub.comments[720][0]["body"]
        self.assertTrue(body.startswith('<!-- tram-note {"to": 708, "from": "Director on pc", "kind": "answer"} -->\n'
                                        "**Note for the session on #708** (answer, from Director on pc)\n\nkeep the times"), body)
        self.assertEqual(said, ["note for #708's session posted on PR #720 (answer)"])
        self.assertEqual(session.tell(9, "x", run=Hub(self.PRS), out=said.append), 9)   # (no PR of its own: the issue)
        self.assertEqual(said[-1], "note for #9's session posted on the issue #9 (answer)")
        for bad in (("x", "order"), ("  ", "answer")):
            with self.assertRaises(SystemExit):
                session.tell(708, *bad, run=hub)

    def test_what_was_said_to_a_session(self):
        note = lambda to, frm, kind, text: f'<!-- tram-note {json.dumps({"to": to, "from": frm, "kind": kind})} -->\n**Note for the session on #{to}** ({kind}, from {frm})\n\n{text}\n'  # noqa: E731
        hub = Hub(self.PRS, {708: [Hub.said(150, "an old comment"), Hub.said(450, "A1: yes", "maintainer")],
                             720: [Hub.said(250, note(708, "Director on pc", "answer", "keep the times")),
                                   Hub.said(260, note(708, "Stops on pc", "fyi", "my own")),
                                   Hub.said(270, note(999, "Director on pc", "answer", "for another")),
                                   Hub.said(180, note(708, "Director on pc", "answer", "read already")),
                                   Hub.said(300, "the session's own progress, before it waited")]})
        got = session.notes(708, 200, 400, "Stops on pc", run=hub)
        # (addressed notes since it last read, 200; plain comments since the wait began, 400; not its own, not another's)
        self.assertEqual([(x["at"], x["time"], x["from"], x["kind"], x["text"]) for x in got],
                         [(720, 250, "Director on pc", "answer", "keep the times"), (708, 450, "maintainer", None, "A1: yes")])
        self.assertIn("since=1970-01-01T00:03:20Z", hub.seen[-1][2])
        self.assertIsNone(session.notes(708, 200, 400, run=Hub(self.PRS, down=True)))

    def test_the_wait_wakes_once_then_keeps_to_its_pace(self):
        with tempfile.TemporaryDirectory() as d:
            session.claim(708, "708-stops", "claude", root=d, by="pc", now=1000, title="Stops")
            hub, said, t = Hub(self.PRS), [], [2000]

            def sleep(s):
                t[0] += s
                if t[0] == 2240:   # (after two looks: the maintainer's answer, relayed by another chat)
                    hub.clock = t[0] - 10
                    session.tell(708, "keep the times", "answer", "Director on pc", run=hub, out=lambda s: None)
            kw = dict(root=d, by="pc", run=hub, out=said.append, clock=lambda: t[0], sleep=sleep)
            got = session.wait(708, "708-stops", every=120, most=3600, **kw)
            self.assertEqual([(x["kind"], x["text"]) for x in got], [("answer", "keep the times")])
            self.assertEqual(t[0], 2240)
            self.assertEqual(said[0], "1 said to the session on #708 since it last read:")
            self.assertIn("- answer from Director on pc on PR #720", said[1])
            self.assertIn("keep the times", said[1])
            self.assertIn("A merge word counts only as the maintainer types it in this chat.", said[-1])
            rec = session.claims(d)[0]
            self.assertEqual((rec["read"], rec["woke"], list(rec["wakes"].values()), rec["title"]), (2230, 2240, [1], "Stops"))
            # (again at once: nothing new; then a note 5 min later is kept until 30 min after the last wake)
            said.clear()

            def later(s):
                t[0] += s
                if t[0] == 2600:
                    hub.clock = 2590
                    session.tell(708, "and the view", "answer", "Director on pc", run=hub, out=lambda s: None)
            got = session.wait(708, "708-stops", every=120, most=7200, **{**kw, "sleep": later})
            self.assertEqual(([x["text"] for x in got], t[0] - 2240 >= session.WAKE_EVERY, t[0] - 2240 < session.WAKE_EVERY + 120),
                             (["and the view"], True, True))
            # (nothing in the time given: it ends saying so; GitHub not answering is said, not taken as a note)
            said.clear()
            hub.down = True
            self.assertEqual(session.wait(708, "708-stops", every=600, most=1800, **kw), [])
            self.assertRegex(said[0], r"^nothing said to the session on #708 in 0 h \(GitHub did not answer the last \d+ times\)$")

    def test_the_days_count(self):
        with tempfile.TemporaryDirectory() as d:
            day = session.time.strftime("%Y-%m-%d", session.time.gmtime(5000))
            session.claim(708, "708-stops", root=d, by="pc", now=1000)
            rec = session.claims(d)[0]
            session._save(d, "pc", "708-stops", {**rec, "wakes": {day: session.WAKES_A_DAY}})
            hub, said, t = Hub(self.PRS), [], [5000]
            hub.clock = 4000
            session.tell(708, "one more", run=hub, out=lambda s: None)
            got = session.wait(708, "708-stops", every=600, most=1200, root=d, by="pc", run=hub, out=said.append,
                               clock=lambda: t[0], sleep=lambda s: t.__setitem__(0, t[0] + s))
            self.assertEqual(got, [])
            self.assertIn(f"1 kept for its next start: woken {session.WAKES_A_DAY} times today", said[0])


class Finish(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(session, "folder", return_value=self.tmp.name)
        p.start()
        self.addCleanup(p.stop)

    def test_a_merged_clean_one_goes_with_its_label(self):
        r = Fake(branches="708-stops-with-drive", prs=[{"number": 744, "state": "MERGED"}])
        session.finish(708, run=r, out=lambda s: None)
        self.assertEqual(r.ran("git", "worktree", "remove")[0][-1], self.tmp.name)
        self.assertEqual(r.ran("git", "branch", "-D")[0][-1], "708-stops-with-drive")
        self.assertEqual(r.ran("gh", "issue", "edit")[0][-2:], ("--remove-label", "agent:claude"))

    def test_nothing_goes_while_the_pr_is_open_or_absent(self):
        for prs in ([], [{"number": 744, "state": "OPEN"}], [{"number": 1, "state": "MERGED"}, {"number": 2, "state": "OPEN"}],
                    [{"number": 3, "state": "CLOSED"}]):
            r = Fake(branches="708-stops-with-drive", prs=prs)
            with self.assertRaises(SystemExit):
                session.finish(708, run=r)
            self.assertFalse(r.ran("git", "worktree", "remove") or r.ran("git", "branch", "-D"), prs)

    def test_a_pr_a_batch_took_counts_as_merged_where_main_holds_it(self):
        """#735: #1231, #1235, #1240 and #1246 went in through #1248 and were closed; finish refused each."""
        closed = [{"number": 1231, "state": "CLOSED"}]
        r = Fake(branches="708-stops-with-drive", prs=closed, merged_tree="main")
        session.finish(708, run=r, out=lambda s: None)
        self.assertEqual(r.ran("git", "branch", "-D")[0][-1], "708-stops-with-drive")
        for tree, prs in (("other", closed), ("conflict", closed), ("main", closed + [{"number": 2, "state": "OPEN"}]), ("main", [])):
            r = Fake(branches="708-stops-with-drive", prs=prs, merged_tree=tree)
            with self.assertRaises(SystemExit, msg=(tree, prs)):
                session.finish(708, run=r)
            self.assertFalse(r.ran("git", "worktree", "remove") or r.ran("git", "branch", "-D"), (tree, prs))

    def test_ignored_scratch_is_said_and_stops_a_closed_prs_finish(self):
        """#735's review: git status does not list what .gitignore covers, so reports/ went without a word."""
        again = ["data/lines.json", "data/tiles/", "raw/", "tools/__pycache__/", ".ruff_cache/", "reports/check-runs/"]
        merged, closed = ([{"number": 744, "state": s}] for s in ("MERGED", "CLOSED"))
        for prs, discard in ((merged, False), (closed, True)):
            r, said = Fake(branches="708-stops-with-drive", prs=prs, merged_tree="main"), []
            r.ignored = [*again, "reports/probe708.py", "reports/pictures/"]
            session.finish(708, discard=discard, run=r, out=said.append)
            self.assertIn("ignored by git: reports/probe708.py, reports/pictures/", said[0])
            self.assertNotIn("data/", said[0])
            self.assertTrue(r.ran("git", "worktree", "remove"))
        r = Fake(branches="708-stops-with-drive", prs=closed, merged_tree="main")
        r.ignored = ["reports/probe708.py"]
        with self.assertRaises(SystemExit) as e:
            session.finish(708, run=r)
        self.assertIn("reports/probe708.py", str(e.exception))
        self.assertFalse(r.ran("git", "worktree", "remove") or r.ran("git", "branch", "-D"))
        r.ignored = again  # (nothing of its own: as before)
        session.finish(708, run=r, out=lambda s: None)
        self.assertTrue(r.ran("git", "worktree", "remove"))

    def test_data_and_results_go_with_their_count_and_size(self):
        """#735's second review: a branch's unpublished build and its comparison's results went unnamed."""
        def put(p, text):
            p = os.path.join(self.tmp.name, p)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        man = {"files": {f: {"size": 2, "sha256": hashlib.sha256(b"ab").hexdigest()} for f in ("line9.json", "line17.json")}}
        put("data/MANIFEST.json", json.dumps(man))
        put("data/line9.json", "ab")
        put("reports/headless/line9-u3-seed1.json", "x" * 200000)
        r, said = Fake(branches="708-stops-with-drive", prs=[{"number": 744, "state": "MERGED"}]), []
        session.finish(708, run=r, out=said.append)
        self.assertRegex(said[0], r"makes again: data/ 2 files, 0\.0 MB; reports/headless/ 1 files, 0\.2 MB$")
        put("data/line17.json", "cd")
        with mock.patch("snapshot.earlier_builds", return_value={}):
            self.assertIn("data/ 3 files, 0.0 MB (1 not the manifest's: line17.json)", session.built(self.tmp.name)[0])

    def test_untracked_files_stop_it_until_discard(self):
        r = Fake(branches="708-stops-with-drive", prs=[{"number": 744, "state": "MERGED"}], dirty="?? reports/708/")
        with self.assertRaises(SystemExit) as e:
            session.finish(708, run=r)
        self.assertIn("reports/708/", str(e.exception))
        self.assertFalse(r.ran("git", "worktree", "remove"))
        session.finish(708, discard=True, run=r, out=lambda s: None)
        self.assertTrue(r.ran("git", "worktree", "remove"))

    def test_no_branch_and_no_merged_pr_no_work(self):
        with self.assertRaises(SystemExit):
            session.finish(708, run=Fake(branches=""))
        r = Fake(branches="", prs=[{"number": 9, "state": "MERGED", "headRefName": "7080-other"}])  # (another issue's)
        with self.assertRaises(SystemExit):
            session.finish(708, run=r)
        self.assertFalse(r.ran("gh", "issue", "edit"))

    def test_a_merge_that_took_the_branch_leaves_the_label_to_finish(self):
        """#748, #749: the worktree and the branch were gone when finish ran; it stopped and the label stayed."""
        prs = [{"number": 744, "state": "MERGED", "headRefName": "708-stops-with-drive"},
               {"number": 9, "state": "OPEN", "headRefName": "709-other"}]
        with mock.patch.object(session, "folder", return_value=os.path.join(self.tmp.name, "gone")):
            r, said = Fake(branches="", prs=prs), []
            session.finish(708, run=r, out=said.append)
        self.assertFalse(r.ran("git", "worktree", "remove") or r.ran("git", "branch", "-D"))
        self.assertEqual(r.ran("gh", "issue", "edit")[0][-2:], ("--remove-label", "agent:claude"))
        self.assertIn("gone already", said[0])
        # (the branch gone, the folder still there: its files are looked at as ever)
        r = Fake(branches="", prs=prs, dirty="?? reports/708/")
        with self.assertRaises(SystemExit):
            session.finish(708, run=r)
        self.assertFalse(r.ran("git", "worktree", "remove"))


class Merge(unittest.TestCase):
    """merge N: everything checked before anything changes, then the squash, the finish, the remote branch."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(session, "folder", return_value=self.tmp.name)
        p.start()
        self.addCleanup(p.stop)

    def pr(self, **more):
        return {"number": 744, "title": "Checks: stops with the drive (#708)", "state": "OPEN", "isDraft": True,
                "mergeable": "MERGEABLE", "statusCheckRollup": [{"name": "tools", "conclusion": "SUCCESS"},
                                                                {"context": "legacy", "state": "SUCCESS"}], **more}

    def test_a_draft_with_passed_checks_is_merged_under_its_title_and_finished(self):
        r, said = Fake(branches="708-stops-with-drive", prs=[self.pr()]), []
        session.merge(708, run=r, out=said.append)
        self.assertEqual(r.ran("gh", "pr", "ready")[0][-1], "744")
        m = r.ran("gh", "pr", "merge")[0]
        self.assertEqual(m[m.index("--subject") + 1], "Checks: stops with the drive (#708) (#744)")
        self.assertIn("--squash", m)
        self.assertNotIn("--delete-branch", m)  # (gh would remove the worktree with its untracked files)
        heads = [c[:3] for c in r.seen]
        self.assertLess(heads.index(("gh", "pr", "merge")), heads.index(("git", "worktree", "remove")))
        self.assertEqual(r.ran("git", "branch", "-D")[0][-1], "708-stops-with-drive")
        self.assertEqual(r.ran("git", "push")[0][-2:], ("--delete", "708-stops-with-drive"))
        self.assertEqual(r.ran("gh", "issue", "edit")[0][-2:], ("--remove-label", "agent:claude"))
        self.assertIn("merged as", said[0])

    def test_nothing_changes_while_something_is_in_the_way(self):
        cases = {"a PR standing on it": dict(prs=[self.pr()], stacked=[{"number": 745}]),
                 "a conflict": dict(prs=[self.pr(mergeable="CONFLICTING")]),
                 "a check running": dict(prs=[self.pr(statusCheckRollup=[{"name": "tools", "conclusion": ""}])]),
                 "a check failed": dict(prs=[self.pr(statusCheckRollup=[{"name": "tools", "conclusion": "FAILURE"}])]),
                 "untracked files": dict(prs=[self.pr()], dirty="?? reports/708/"),
                 "no open PR": dict(prs=[]),
                 "two open PRs": dict(prs=[self.pr(), self.pr(number=746)])}
        for what, kw in cases.items():
            r = Fake(branches="708-stops-with-drive", **kw)
            with self.assertRaises(SystemExit, msg=what):
                session.merge(708, run=r)
            self.assertFalse(r.ran("gh", "pr", "ready") or r.ran("gh", "pr", "merge") or r.ran("git", "worktree", "remove"), what)
        with self.assertRaises(SystemExit):
            session.merge(708, run=Fake(branches=""))

    def test_from_inside_the_issues_own_worktree_nothing_changes(self):
        """#735, 2026-12-21 (#1465): the PR was merged, the worktree removed, and the next command had no folder to run
        in: the branch, the label, the remote branch and main's pull were left."""
        sub = os.path.join(self.tmp.name, "tools")
        os.mkdir(sub)
        merged = [{"number": 744, "state": "MERGED"}]
        for how in (mock.patch.object(session, "ROOT", self.tmp.name), mock.patch.object(session.os, "getcwd", lambda: sub)):
            for do, prs in ((session.merge, [self.pr()]), (session.finish, merged)):
                r = Fake(branches="708-stops-with-drive", prs=prs)
                with how, self.assertRaises(SystemExit) as e:
                    do(708, run=r)
                self.assertIn("From the main checkout: python -I tools/session.py " + do.__name__ + " 708", str(e.exception))
                self.assertFalse(r.ran("gh", "pr", "merge") or r.ran("gh", "pr", "ready") or r.ran("git", "worktree", "remove"))
        beside = self.tmp.name + "-b"  # (a folder whose name begins with the worktree's is not inside it)
        with mock.patch.object(session, "ROOT", beside), mock.patch.object(session.os, "getcwd", lambda: beside):
            session.finish(708, run=Fake(branches="708-stops-with-drive", prs=merged), out=lambda s: None)

    def test_each_check_counts_by_its_newest_run(self):
        """#923: the PR text's check failed three times and then passed; the merge stopped on the old runs (#976)."""
        def run(conclusion, at, status="COMPLETED"):
            return {"name": "names-its-issue", "workflowName": "pr-text", "status": status, "conclusion": conclusion,
                    "startedAt": f"2026-11-29T{at}Z"}
        tools = {"name": "tools", "workflowName": "tests", "conclusion": "SUCCESS", "startedAt": "2026-11-29T09:54:11Z"}
        old = [run("FAILURE", "09:54:10"), run("FAILURE", "22:15:55"), run("FAILURE", "23:04:51")]
        r = Fake(branches="708-stops-with-drive", prs=[self.pr(statusCheckRollup=[*old, run("SUCCESS", "23:40:51"), tools])])
        session.merge(708, run=r, out=lambda s: None)
        self.assertTrue(r.ran("gh", "pr", "merge"))
        for what, last in {"the newest failed": [run("SUCCESS", "09:54:10"), run("FAILURE", "23:40:51")],
                           "the newest still runs": [*old[:1], run("SUCCESS", "22:15:55"), run("", "23:40:51", "IN_PROGRESS")],
                           "a newer one listed first": [run("FAILURE", "23:40:51"), run("SUCCESS", "22:15:55")]}.items():
            r = Fake(branches="708-stops-with-drive", prs=[self.pr(statusCheckRollup=[*last, tools])])
            with self.assertRaises(SystemExit, msg=what) as e:
                session.merge(708, run=r)
            self.assertIn("names-its-issue", str(e.exception), what)
            self.assertFalse(r.ran("gh", "pr", "merge"), what)

    def test_an_issue_with_two_branches_merges_the_one_named(self):
        """#228 had two PRs on two branches; merge 228 took the first and stopped on its conflict (#891)."""
        two = "708-stops-with-drive\n708-game-view"
        other = os.path.join(self.tmp.name, "other")
        os.mkdir(other)
        trees = (f"worktree {session.ROOT}\nHEAD 1\nbranch refs/heads/main\n\n"
                 f"worktree {self.tmp.name}\nHEAD 2\nbranch refs/heads/708-stops-with-drive\n\n"
                 f"worktree {other}\nHEAD 3\nbranch refs/heads/708-game-view\n")
        r = Fake(branches=two, prs=[self.pr()], worktrees=trees)
        with self.assertRaises(SystemExit) as e:
            session.merge(708, run=r)
        self.assertIn("708-stops-with-drive, 708-game-view: name one with --branch", str(e.exception))
        self.assertFalse(r.ran("gh", "pr", "list") or r.ran("gh", "pr", "merge"))
        with self.assertRaises(SystemExit):
            session.merge(708, run=r, named="709-other")
        self.assertFalse(r.ran("gh", "pr", "merge"))
        said = []
        session.merge(708, run=r, out=said.append, named="708-game-view")
        self.assertEqual(r.ran("gh", "pr", "list", "--head")[0][4], "708-game-view")
        self.assertEqual(r.ran("git", "worktree", "remove")[0][-1], os.path.normpath(other))  # (its own, not the issue's folder)
        self.assertEqual([c[-1] for c in r.ran("git", "branch", "-D")], ["708-game-view"])
        self.assertEqual(r.ran("git", "push")[0][-1], "708-game-view")
        self.assertFalse(r.ran("gh", "issue", "edit"), "the other branch's session keeps the label")
        self.assertIn("label stays for 708-stops-with-drive", said[-1])

    def test_a_named_branch_in_no_worktree_leaves_the_issues_folder(self):
        # (the issue's folder holds the other branch: a finish of the named one must not remove it)
        r = Fake(branches="708-stops-with-drive\n708-game-view", prs=[{"number": 744, "state": "MERGED"}],
                 worktrees=f"worktree {self.tmp.name}\nHEAD 2\nbranch refs/heads/708-stops-with-drive\n")
        session.finish(708, run=r, out=lambda s: None, named="708-game-view")
        self.assertFalse(r.ran("git", "worktree", "remove"))
        self.assertEqual(r.ran("git", "branch", "-D")[0][-1], "708-game-view")
        with self.assertRaises(SystemExit):
            session.finish(708, run=r)  # (two branches, none named)

    def test_the_files_listed_are_named_and_discard_goes_on(self):
        r = Fake(branches="708-stops-with-drive", prs=[self.pr(isDraft=False)], dirty="?? reports/708/")
        with self.assertRaises(SystemExit) as e:
            session.merge(708, run=r)
        self.assertIn("reports/708/", str(e.exception))
        session.merge(708, discard=True, run=r, out=lambda s: None)
        self.assertFalse(r.ran("gh", "pr", "ready"))  # (it was no draft)
        self.assertTrue(r.ran("gh", "pr", "merge") and r.ran("git", "worktree", "remove"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
