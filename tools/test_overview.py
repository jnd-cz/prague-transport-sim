# SPDX-License-Identifier: AGPL-3.0-or-later
"""The project's overview (#826): the heavy queue's estimated times (baseline_store.schedule) worked out by hand for
alone, shared and mixed queues; the snapshot from a temp LOCKS with tickets and history and fake session logs of both
agents, with no text of a log in it; a running rebuild's steps from a made-up reports/rebuild (#1142); the upload only on change against a fake FTP; a deploy keeps overview.json.
python -P -E tools/test_overview.py"""
import datetime
import ftplib
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import baseline_store  # noqa: E402
import board  # noqa: E402
import deploy  # noqa: E402
import overview  # noqa: E402
from test_deploy import FakeFtp  # noqa: E402

NOW = 1_800_000_000.0
MARKER = "SECRET-PROMPT-TEXT-8c1f"


def job(pid, state, since=None, share=None, expect=None, kind="x.py", gb=None, t=None):
    return {"what": f"job{pid}", "root": f"/w/transport-game-{pid}", "pid": pid, "t": NOW - 1000 + pid if t is None else t,
            "state": state, "since": since if since is not None else NOW - 1000 + pid, "share": share, "kind": kind,
            "expect": expect, "gb": gb, "queue": baseline_store.QUEUE}


def times(jobs, **kw):
    out = baseline_store.schedule(jobs, NOW, kw.pop("records", []), **{"free": None, "cores": 8, "keep": 8.0, **kw})
    return {j["pid"]: (j["start"] and j["start"] - NOW, j["finish"] and j["finish"] - NOW, j["late"]) for j in out}


class Schedule(unittest.TestCase):
    def test_alone_one_after_another(self):
        got = times([job(1, "running", since=NOW - 600, expect=1200), job(2, "waiting", expect=300),
                     job(3, "waiting", kind="y.py --all")],
                    records=[{"kind": "y.py --all", "wall": 400.0, "rc": 0}, {"kind": "y.py --all", "wall": 500.0, "rc": 0},
                             {"kind": "y.py --all", "wall": 9000.0, "rc": 1}, {"kind": "y.py --all", "wall": 50.0, "rc": 0}])
        # (3's time: the median of its two full runs, 450 s; the failed run and the 50 s one left out)
        self.assertEqual(got, {1: (-600, 600, False), 2: (600, 900, False), 3: (900, 1350, False)})

    def test_shared_beside_each_other_while_cores_and_memory_fit(self):
        s = lambda gb, c: {"gb": gb, "cores": c}  # noqa: E731
        jobs = [job(1, "running", since=NOW - 60, share=s(6, 4), expect=660, gb=5.0),  # (ends +600)
                job(2, "waiting", share=s(6, 4), expect=300),  # (8 cores: fits now beside 1)
                job(3, "waiting", share=s(4, 2), expect=100),  # (cores full until 2 ends at +300)
                job(4, "waiting", share=s(10, 2), expect=100)]  # (memory: 20 free + 5 held - 8 kept = 17 GB)
        got = times(jobs, free=20.0)
        # 4 starts after 3 (queue order) at +300; beside 1 (6 GB) and 3 (4 GB) 10 more is 20 > 17: it waits for 3's end
        # at +400 (1 and 4: 16 GB, 6 cores)
        self.assertEqual(got, {1: (-60, 600, False), 2: (0, 300, False), 3: (300, 400, False), 4: (400, 500, False)})

    def test_mixed_alone_waits_for_all_and_shared_wait_for_it(self):
        s = {"gb": 2, "cores": 2}
        got = times([job(1, "running", since=NOW, share=s, expect=600), job(2, "waiting", expect=300),
                     job(3, "waiting", share=s, expect=500)])  # (1.5 × 500 ends after 1: in its turn)
        self.assertEqual(got, {1: (0, 600, False), 2: (600, 900, False), 3: (900, 1400, False)})

    def test_a_short_shared_job_goes_before_the_alone_ones(self):
        """Backfilling (#829), as on 2026-11-23: two alone jobs wait for a long shared one; the short shared jobs
        behind them run beside it, and the one too long for that keeps its turn."""
        s = {"gb": 4, "cores": 2}
        got = times([job(1, "running", since=NOW - 600, share=s, expect=4200), job(2, "waiting", expect=1380),
                     job(3, "waiting", expect=360), job(4, "waiting", share=s, expect=180),
                     job(5, "waiting", share=s, expect=360), job(6, "waiting", share=s, expect=3000)])
        # (3, alone and short, goes before 2, alone and longer: the short ones first, #851)
        self.assertEqual(got, {1: (-600, 3600, False), 2: (3960, 5340, False), 3: (3600, 3960, False),
                               4: (0, 180, False), 5: (0, 360, False), 6: (5340, 8340, False)})

    def test_a_short_shared_job_passes_one_of_no_known_time_behind_an_alone_one(self):
        """2 waits for 1 (alone); 3 (no known time) waits behind 2, so 4 passing it delays neither (#829)."""
        s = {"gb": 4, "cores": 2}
        got = times([job(1, "running", since=NOW, share=s, expect=3600), job(2, "waiting", expect=600),
                     job(3, "waiting", share=s, kind="new.py"), job(4, "waiting", share=s, expect=360)])
        self.assertEqual(got, {1: (0, 3600, False), 2: (3600, 4200, False), 3: (4200, None, False), 4: (0, 360, False)})

    def test_shared_with_nothing_running_starts_whatever_its_memory(self):
        got = times([job(1, "waiting", share={"gb": 64, "cores": 32}, expect=60)], free=4.0)
        self.assertEqual(got, {1: (0, 60, False)})

    def test_late_ends_now_and_unknown_leaves_the_rest_unknown(self):
        got = times([job(1, "running", since=NOW - 600, expect=60), job(2, "waiting", kind="new.py"),
                     job(3, "waiting", expect=60)])
        # (3, short, goes before 2, whose time is not known: #851; after 2 nothing would be known)
        self.assertEqual(got, {1: (-600, 0, True), 2: (60, None, False), 3: (0, 60, False)})

    def test_board_says_the_finish(self):
        j = baseline_store.schedule([job(1, "running", since=NOW - 60, expect=600), job(2, "waiting", expect=300)], NOW, [])
        self.assertEqual(board.eta(j[0], NOW), f", ends ~{board.clock(NOW + 540)}")
        self.assertEqual(board.eta(j[1], NOW), f", starts ~{board.clock(NOW + 540)}, ends ~{board.clock(NOW + 840)} (expected 5 min)")


def write_log(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for d in lines:
            f.write(json.dumps(d) + "\n")
    os.utime(path, (NOW - 120, NOW - 120))


class Fixture(unittest.TestCase):
    """A temp LOCKS with two tickets (this process and its parent: alive) and a history, a temp home with the logs
    of both agents, a worktree folder, and the board's rows and GitHub's answers made up."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        locks = os.path.join(self.tmp, "locks")
        os.makedirs(locks)
        me, parent = os.getpid(), os.getppid()
        for pid, d in ((parent, {"state": "running", "since": NOW - 300, "share": None, "kind": "rebuild.py --parallel",
                                 "expect": None, "gb": 3.0}),
                       (me, {"state": "waiting", "since": NOW - 100, "share": {"gb": 4, "cores": 2},
                             "kind": "headless.py --checks", "expect": 180.0})):
            with open(os.path.join(locks, f"{pid}.lock"), "w", encoding="utf-8") as f:
                json.dump({"what": f"w{pid}", "root": os.path.join(self.tmp, "transport-game-9"), "pid": pid,
                           "t": NOW - 400 + (pid == me), "warn": "", **d}, f)
        with open(os.path.join(locks, "history.jsonl"), "w", encoding="utf-8") as f:
            for w in (3000, 3600, 4200):
                f.write(json.dumps({"kind": "rebuild.py --parallel", "what": "rebuild", "root": "x", "t": NOW - 90000,
                                    "wall": w, "rc": 0, "ended": None}) + "\n")
            f.write(json.dumps({"kind": "ground_place.py --all", "what": "ground places", "root": "/w/transport-game-447",
                                "t": NOW - 7200, "wall": 1500, "rc": 86, "ended": "idle 10 min"}) + "\n")
        self.wt = os.path.join(self.tmp, "www", "Claude", "transport-game-801")
        self.main = os.path.join(self.tmp, "www", "Claude", "transport-game")
        for d in (self.wt, self.main):
            os.makedirs(d)
        self.home = os.path.join(self.tmp, "home")
        text = {"type": "user", "cwd": self.main, "message": {"content": MARKER}, "timestamp": "2026-11-23T08:00:00Z"}
        # a Claude Code session started in the main checkout working on #801 (its PR linked), one in the worktree
        # itself, a Codex session in the worktree, and a session of another project
        write_log(os.path.join(self.home, ".claude", "projects", "p", "a.jsonl"),
                  [text, {"type": "pr-link", "prNumber": 810, "prRepository": overview.REPO, "prUrl": MARKER},
                   {"type": "last-prompt", "lastPrompt": MARKER}, {"type": "custom-title", "customTitle": MARKER}])
        write_log(os.path.join(self.home, ".claude", "projects", "p", "b.jsonl"), [{**text, "cwd": self.wt}])
        write_log(os.path.join(self.home, ".codex", "sessions", "2026", "11", "23", "rollout-c.jsonl"),
                  [{"type": "session_meta", "payload": {"cwd": os.path.join(self.wt, "tools"), "base_instructions": MARKER}},
                   {"type": "response_item", "payload": {"content": [{"text": MARKER}]}}])
        write_log(os.path.join(self.home, ".claude", "projects", "q", "other.jsonl"), [{**text, "cwd": self.tmp}])
        old = os.path.join(self.home, ".claude", "projects", "p", "old.jsonl")
        write_log(old, [{**text, "cwd": self.wt}])
        os.utime(old, (NOW - 3 * 86400, NOW - 3 * 86400))
        self.rows = [
            {"worktree": self.main, "branch": "main", "head": "a" * 40, "missing": False, "issue": None, "issueTitle": None,
             "agents": [], "lane": None, "label": False, "pr": None, "asks": [], "behind": 0, "ahead": 0, "files": [],
             "rebuilds": [], "recheck": [], "dirty": [], "touched": NOW - 50, "main": True, "flags": []},
            {"worktree": self.wt, "branch": "801-thing", "head": "b" * 40, "missing": False, "issue": 801,
             "issueTitle": "A thing", "agents": ["claude"], "lane": "tooling", "label": False,
             "pr": {"number": 810, "state": "OPEN", "draft": False, "mergeable": "MERGEABLE", "title": "A thing (#801)", "updated": None},
             "asks": [("Questions for the user", ["Which way?"])], "behind": 1, "ahead": 2, "files": ["tools/a.py"],
             "rebuilds": [], "recheck": [], "dirty": ["x"], "touched": NOW - 30, "main": False, "flags": ["asks", "ready"]},
        ]
        self.github = ([], [{"number": 810, "headRefName": "801-thing", "state": "OPEN"}],
                       [{"number": 801, "title": "A thing", "labels": [{"name": "lane:tooling"}, {"name": "agent:claude"}]},
                        {"number": 802, "title": "Asks", "labels": [{"name": "needs-user"}, {"name": "lane:world"}]},
                        {"number": 803, "title": "Free", "labels": [{"name": "lane:sim"}], "blockedBy": {"nodes": []}}])
        self.patches = [mock.patch.object(baseline_store, "LOCKS", locks), mock.patch.object(board, "rows", lambda *a, **k: self.rows),
                        mock.patch.object(board, "ROOT", self.main)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def snap(self, **kw):
        # (no deploy target read here: the machine's own would be, and a public one asked for its version; Sites holds them)
        # (no claim of the machine's own: Chats gives them)
        return overview.snapshot(NOW, github=self.github, home=self.home, free=30.0,
                                 **{"sites_of": lambda now, state=None: [], "claims": [], **kw})


class Snapshot(Fixture):
    def test_the_snapshot(self):
        s = self.snap()
        me, parent = os.getpid(), os.getppid()
        jobs = {j["pid"]: j for j in s["heavy"]["jobs"]}
        self.assertEqual(list(jobs), [parent, me])
        self.assertEqual((jobs[parent]["expect"], jobs[parent]["expectFrom"], jobs[parent]["finish"]), (3600, "history", NOW + 3300))
        self.assertEqual((jobs[me]["start"], jobs[me]["finish"]), (NOW + 3300, NOW + 3480))  # (shared, after the alone one)
        self.assertEqual(jobs[me]["root"], "transport-game-9")
        self.assertEqual([e["ended"] for e in s["heavy"]["ended"]], ["idle 10 min"])
        self.assertEqual(s["heavy"]["freeGb"], 30.0)
        ss = {(x["agent"], x["folder"]): x for x in s["sessions"]}
        self.assertEqual(set(ss), {("claude", "Claude/transport-game"), ("claude", "Claude/transport-game-801"),
                                   ("codex", "Claude/transport-game-801/tools")})  # (not another project's, not one 3 days old)
        self.assertEqual([(x["issue"], x["pr"] and x["pr"]["number"]) for x in s["sessions"]], [(801, 810)] * 3)
        self.assertEqual(s["waiting"]["questions"], [{"pr": 810, "title": "A thing (#801)", "issue": 801,
                                                     "sections": [{"title": "Questions for the user", "items": ["Which way?"]}]}])
        self.assertEqual(s["waiting"]["needsUser"], [{"number": 802, "title": "Asks"}])
        self.assertEqual(s["waiting"]["openPrs"], [{"pr": 810, "title": "A thing (#801)", "issue": 801, "draft": False}])
        self.rows[-1]["pr"]["draft"], self.rows[-1]["flags"] = True, ["asks"]   # (a draft is listed too, #1142)
        self.assertEqual(self.snap()["waiting"]["openPrs"], [{"pr": 810, "title": "A thing (#801)", "issue": 801, "draft": True}])
        rows = {r["name"]: r for r in s["board"]["rows"]}
        self.assertEqual((rows["#801"]["worktree"], rows["#801"]["files"], rows["#801"]["dirty"]), ("transport-game-801", "tools 1", 1))
        self.assertEqual([i["number"] for i in s["board"]["ready"]["sim"]["issues"]], [803])
        self.assertEqual(json.loads(json.dumps(s)), s)

    def test_the_chats_that_signed_and_the_chat_to_answer_in(self):
        """#1473: a claim joined to its branch's row gives who holds the issue and PR, how to open it and its stage; a
        PR's questions name that chat; a question marked answered is no question."""
        me = overview.session.machine_name()
        mine = {"issue": 801, "branch": "801-thing", "machine": me, "agent": "claude", "time": NOW - 4000, "title": "The thing",
                "link": "claude://claude.ai/epitaxy/local_1", "waits": "its answer"}
        far = {"issue": 803, "branch": "803-free", "machine": "host-b", "agent": "codex", "time": NOW - 3 * 86400, "resume": "codex resume abc"}
        s = self.snap(claims=[mine, far])
        a, b = s["chats"]
        self.assertEqual((a["title"], a["machine"], a["link"], a["issue"], a["pr"], a["stage"], a["detail"], a["questions"], a["waits"]),
                         ("The thing", me, "claude://claude.ai/epitaxy/local_1", 801, {"number": 810, "state": "OPEN", "draft": False},
                          "you", "1 question in PR #810", 1, "its answer"))
        self.assertEqual(a["last"], NOW - 30)  # (the branch was touched after the claim: its row's, and the logs' here)
        self.assertEqual((b["agent"], b["machine"], b["resume"], b["issue"], b["pr"], b["stage"]), ("codex", "host-b", "codex resume abc", 803, None, "lapsed"))
        self.assertEqual(s["waiting"]["questions"][0]["chat"], {"agent": "claude", "machine": me, "title": "The thing",
                                                                "link": "claude://claude.ai/epitaxy/local_1"})
        # answered: gone from the queue; the PR then waits for its merge word (it is ready)
        self.rows[-1]["asks"] = [("Questions for the user", ["Answered (2026-12-21): this way.", "~~Which colour?~~ blue", "**Answered**: yes"])]
        s = self.snap(claims=[mine])
        self.assertEqual((s["waiting"]["questions"], s["chats"][0]["stage"], s["chats"][0]["detail"]), ([], "merge", "PR #810 is ready"))
        # a draft with nothing asked, by what it does: a heavy job in its worktree, working, stopped; then merged: done
        row = self.rows[-1]
        row["flags"], row["asks"] = [], []
        job = {"what": "five lines", "root": "transport-game-801", "state": "waiting"}
        st = lambda last, jobs=(): overview.stage(row, list(jobs), last, NOW)[:2]  # noqa: E731
        self.assertEqual([st(NOW - 30, [job]), st(NOW - 30), st(NOW - 3000), st(NOW - 3 * 86400)],
                         [("job", "five lines (waiting)"), ("working", ""), ("idle", ""), ("lapsed", "")])
        row["pr"]["state"] = "MERGED"
        self.assertEqual(st(NOW - 30), ("done", "PR #810 merged"))

    def test_no_text_of_a_log_gets_in(self):
        text = json.dumps(self.snap())
        self.assertNotIn(MARKER, text)
        self.assertNotIn(self.tmp.replace("\\", "\\\\"), text)  # (no full path: the user's name stays off the page)

    def test_a_log_read_from_its_end_only(self):
        p = os.path.join(self.tmp, "big.jsonl")
        write_log(p, [{"cwd": "/first", "type": "user"}] + [{"type": "assistant", "x": "y" * 1000}] * 300
                  + [{"cwd": "/last", "type": "user"}, {"type": "pr-link", "prNumber": 5, "prRepository": overview.REPO}])
        reads = []
        real = open

        class Spy:
            def __init__(self, f):
                self.f = f

            def __enter__(self):
                return self

            def __exit__(self, *a):
                self.f.close()

            def read(self, n=-1):
                reads.append(n)
                return self.f.read(n)

            def __getattr__(self, k):
                return getattr(self.f, k)
        with mock.patch("builtins.open", lambda *a, **k: Spy(real(*a, **k))):
            self.assertEqual(overview.read_log(p, chunk=4096), ("/last", 5))
        self.assertEqual(reads, [4096])
        # (another repository's PR is not this one's; a cwd only in the first line is found there)
        write_log(p, [{"type": "session_meta", "payload": {"cwd": "/w"}}] + [{"type": "x", "y": "z" * 1000}] * 30
                  + [{"type": "pr-link", "prNumber": 6, "prRepository": "someone/else"}])
        self.assertEqual(overview.read_log(p, chunk=4096, most=8192), ("/w", None))


class Upload(Fixture):
    def setUp(self):
        super().setUp()
        self.server = os.path.join(self.tmp, "httpdocs")
        os.makedirs(self.server)
        self.cfg = os.path.join(self.tmp, "deploy.local.json")
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump({"host": "ftp.example", "user": "u", "dir": "/httpdocs",
                       "targets": {"alpha": {"public": True}}}, f)
        for p in (mock.patch.object(overview, "OUT", os.path.join(self.tmp, "overview.json")),
                  mock.patch.object(overview, "STATE", os.path.join(self.tmp, "state.json")),
                  mock.patch.object(overview, "CACHE", os.path.join(self.tmp, "cache.json")),
                  mock.patch.dict(os.environ, {"TRAM_DEPLOY_PASSWORD": "x"})):
            p.start()
            self.patches.append(p)
        self.log = open(os.path.join(self.tmp, "log.txt"), "w", encoding="utf-8")
        self.connects = 0
        self.refuse = False

    def tearDown(self):
        self.log.close()
        super().tearDown()

    def connect(self, cfg, pw):
        self.connects += 1
        if self.refuse:
            raise ftplib.error_perm("530 Login incorrect")
        self.assertEqual((cfg["name"], cfg.get("public")), ("test", None))
        self.ftp = FakeFtp(self.server)
        return self.ftp

    def run_once(self, t):
        code = overview.once(self.log, NOW + t, self.connect, self.cfg, github=self.github, home=self.home, free=30.0)
        self.assertEqual(code, 0)
        return self.connects

    def test_only_on_change_or_after_the_heartbeat(self):
        self.assertEqual(self.run_once(0), 1)
        with open(os.path.join(self.server, "overview.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["time"], NOW)
        self.assertEqual(self.run_once(60), 1)  # (the same snapshot a minute later: no upload)
        self.github[2].append({"number": 804, "title": "New", "labels": [{"name": "needs-user"}]})
        self.assertEqual(self.run_once(120), 2)  # (changed)
        self.assertEqual(self.run_once(120 + overview.HEARTBEAT - 1), 2)
        self.assertEqual(self.run_once(120 + overview.HEARTBEAT), 3)  # (unchanged, but the page must see the PC is on)
        with open(overview.OUT, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["time"], NOW + 120 + overview.HEARTBEAT)

    def test_a_refused_login_waits_an_hour(self):
        self.refuse = True
        self.assertEqual(self.run_once(0), 1)
        self.github[2].append({"number": 804, "title": "New", "labels": [{"name": "needs-user"}]})
        self.assertEqual(self.run_once(60), 1)  # (changed, but no second try within the hour)
        self.refuse = False
        self.assertEqual(self.run_once(overview.RETRY), 2)
        self.assertTrue(os.path.exists(os.path.join(self.server, "overview.json")))

    def test_a_run_stopped_before_the_login_is_logged_and_waits_an_hour(self):
        # (deploy.connect's refused certificate, deploy.password's missing one: a SystemExit, which main() does not log)
        def connect(cfg, pw):
            self.connects += 1
            raise SystemExit('"host" in deploy.local.json must be the server\'s own name')

        with mock.patch.object(self, "connect", connect):
            self.assertEqual(self.run_once(0), 1)
            self.github[2].append({"number": 804, "title": "New", "labels": [{"name": "needs-user"}]})
            self.assertEqual(self.run_once(60), 1)
        with open(self.log.name, encoding="utf-8") as f:
            self.assertEqual(f.read().count("must be the server's own name; next try in 60 min"), 1)
        self.assertEqual(self.run_once(overview.RETRY), 2)
        self.assertTrue(os.path.exists(os.path.join(self.server, "overview.json")))

    def test_never_a_public_target(self):
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump({"host": "ftp.example", "user": "u", "public": True}, f)
        with self.assertRaises(SystemExit):
            overview.once(self.log, NOW, self.connect, self.cfg, github=self.github, home=self.home, free=30.0)
        self.assertEqual(self.connects, 0)


class RebuildProgress(unittest.TestCase):
    """A running rebuild's steps from its checkout's reports/rebuild (#1142)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="overview-progress-")
        self.d = os.path.join(self.tmp, "wt", "reports", "rebuild")
        self.cache = os.path.join(self.tmp, "cache")
        self.home = os.path.join(self.tmp, "home", "someone")
        os.makedirs(self.d)
        os.makedirs(os.path.join(self.cache, "steps"))
        self.since = NOW - 3000

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def log(self, name, at, text=""):
        p = os.path.join(self.d, name)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.utime(p, (at, at))

    def timeline(self, rows, at=None):
        self.log("timeline.jsonl", at or NOW, "".join(json.dumps(r) + "\n" for r in rows))

    def record(self, name, secs):
        with open(os.path.join(self.cache, "steps", name), "w", encoding="utf-8") as f:
            json.dump([{"secs": secs}, {"secs": 1}], f)

    def progress(self):
        return overview.rebuild_progress(os.path.join(self.tmp, "wt"), self.since, self.cache, self.home)

    def test_the_citys_steps_one_after_another(self):
        s = self.since
        self.timeline([{"where": "city", "step": "track_graph", "args": [], "start": s + 1, "secs": 0.2, "exit": "skip"},
                       {"where": "city", "step": "osm_speeds", "args": ["--graph"], "start": s + 2, "secs": 100, "exit": 0},
                       {"where": "city", "step": "zps_source", "args": ["--city"], "start": s + 102, "secs": 200, "exit": 0}])
        self.log("track_graph.log", s + 1.1, "restored\n")
        self.log("graph_speeds.log", s + 101, "done\n")
        self.log("city_zps.log", s + 301.9, "wrote data\n")   # (its last line just before its row: not running)
        self.log("city_features.log", NOW - 30, f"reading {self.home}\\x\n  400 of 900 shelters\n\n")
        self.log("old_step.log", s - 4000, "an earlier run's\n")
        self.log("city.summary.log", NOW, "x")
        self.record("city.features.0123456789.json", 329.1)
        p = self.progress()
        self.assertEqual((p["ran"], p["skipped"], p["failed"]), (2, 1, []))
        self.assertEqual([(r["step"], r["secs"], r["end"]) for r in p["last"]], [("osm_speeds", 100, s + 102), ("zps_source", 200, s + 302)])
        self.assertEqual(p["running"], [{"step": "city_features", "out": NOW - 30, "tail": "400 of 900 shelters", "expect": 329.1,
                                         "since": s + 302, "least": False}])

    def test_steps_side_by_side_by_their_start_lines(self):
        """#1157: the city's steps run side by side; a step's line as it starts says what runs now and since when."""
        s = self.since
        self.timeline([{"where": "city", "step": "track_graph", "args": [], "start": s + 1, "exit": "start"},
                       {"where": "city", "step": "track_graph", "args": [], "start": s + 1, "secs": 60, "exit": 0},
                       {"where": "city", "step": "tram_feed", "args": [], "start": s + 1.5, "secs": 0.1, "exit": "skip"},
                       {"where": "city", "step": "features", "args": ["--city"], "start": s + 61, "exit": "start"},
                       {"where": "city", "step": "dtm", "args": ["--city"], "start": s + 62, "exit": "start"},
                       {"where": "city", "step": "city_terrain", "args": [], "start": s + 70, "exit": "start"}])
        self.log("track_graph.log", s + 60, "done\n")
        self.log("city_features.log", NOW - 30, "  400 of 900 shelters\n")
        self.log("city_dtm.log", NOW - 5, "reading\n")
        self.record("city.features.0123456789.json", 329.1)
        p = self.progress()
        self.assertEqual((p["ran"], p["skipped"], p["failed"]), (1, 1, []))
        self.assertEqual([(r["step"], r["secs"]) for r in p["last"]], [("track_graph", 60)])
        self.assertEqual(p["running"], [
            {"step": "city_features", "out": NOW - 30, "tail": "400 of 900 shelters", "expect": 329.1, "since": s + 61, "least": False},
            {"step": "city_dtm", "out": NOW - 5, "tail": "reading", "expect": None, "since": s + 62, "least": False},
            {"step": "city_terrain", "out": s + 70, "tail": "", "expect": None, "since": s + 70, "least": False}])   # (no log yet)

    def test_the_lines_side_by_side_and_a_failed_step(self):
        s = self.since
        self.timeline([{"where": "city", "step": "junctions", "args": [], "start": s + 1, "secs": 9, "exit": 0},
                       {"where": "line9", "step": "build_line", "args": ["--line", "9"], "start": s + 10, "secs": 50, "exit": 0},
                       {"where": "line17", "step": "build_line", "args": ["--line", "17"], "start": s + 10, "secs": 70, "exit": 1}])
        self.log("junctions.log", s + 9, "x\n")
        self.log("line9.build_line.log", s + 59, "x\n")
        self.log("line17.build_line.log", s + 79, "Traceback\n")
        self.log("line9.platforms.log", s + 61, "")
        self.log("line9.bed_surface.log", NOW - 700, f"C:/x\rtile 3 of 9 in {self.home.replace(os.sep, '/')}/cache\r")
        self.log("line9.log", NOW, "a line's summary\n")
        self.record("line9.bed_surface.aaaaaaaaaa.json", 40.0)
        p = self.progress()
        self.assertEqual((p["ran"], p["skipped"], p["failed"]), (2, 0, ["line17 build_line"]))
        self.assertEqual([(e["step"], e["tail"], e["expect"], e["since"], e["least"]) for e in p["running"]],
                         [("line9.bed_surface", "tile 3 of 9 in ~/cache", 40.0, s + 60, True), ("line9.platforms", "", None, s + 60, True)])
        self.assertNotIn("someone", json.dumps(p))

    def test_after_the_heights_every_step_runs_alone(self):
        # (the heights phase: a line's steps between the city's. A city step's start is the end of the line's step before
        # it, not of the last city step: 26 min of a 2 min step were shown, maintainer on PR #1143's page)
        s = self.since
        rows = [{"where": "city", "step": "ipr_pits", "args": [], "start": s + 1, "secs": 9, "exit": 0},
                {"where": "heights", "step": "line_heights", "args": ["9"], "start": s + 10, "secs": 90, "exit": 0},
                {"where": "line9", "step": "deck_fit", "args": ["--line", "9"], "start": s + 100, "secs": 900, "exit": 0}]
        self.timeline(rows)
        self.log("line9.deck_fit.log", s + 999, "x")
        self.log("city_deck_fit.log", s + 1000.05, "")
        p = self.progress()
        self.assertEqual([(e["step"], e["since"], e["least"]) for e in p["running"]], [("city_deck_fit", s + 1000, False)])
        self.log("city_deck_fit.log", s + 1001, "")
        os.remove(os.path.join(self.d, "city_deck_fit.log"))
        self.log("line9.line_structures.log", s + 1001, "")   # (a line's step now: its start known too)
        self.assertEqual([(e["step"], e["since"], e["least"]) for e in self.progress()["running"]], [("line9.line_structures", s + 1000, False)])

    def test_no_timeline_of_this_run(self):
        self.assertIsNone(self.progress())
        self.timeline([{"where": "city", "step": "track_graph", "start": self.since - 900, "secs": 5, "exit": 0}], at=self.since - 800)
        self.assertIsNone(self.progress())   # (the run before's: this one has not opened its own)
        self.timeline([])
        self.assertEqual(self.progress(), {"ran": 0, "skipped": 0, "failed": [], "last": [], "running": []})

    def test_every_city_step_names_its_log(self):
        import rebuild
        for st, log, _ in rebuild.CITY + rebuild.CITY_AFTER:
            self.assertEqual(overview.log_names({"where": "city", "step": st[0][:-3]}), {log})
        self.assertEqual(overview.log_names({"where": "city", "step": "edge_new"}), {"edge_new.log", "city_edge_new.log"})
        self.assertEqual(overview.log_names({"where": "heights", "step": "line_heights"}), {"heights.log"})

    def test_a_running_rebuilds_job_carries_it(self):
        s = self.since
        self.timeline([{"where": "city", "step": "track_graph", "start": s + 1, "secs": 5, "exit": 0}])
        jobs = [dict(job(1, "running", s, kind="rebuild.py --parallel", expect=6000), root=os.path.join(self.tmp, "wt")),
                dict(job(2, "waiting", kind="rebuild.py"), root=os.path.join(self.tmp, "wt")), job(3, "running", s, share={"gb": 1, "cores": 1})]
        with mock.patch.object(baseline_store, "ticket_parents", lambda *a, **k: {}):
            got = {j["pid"]: j for j in overview.heavy(NOW, [], jobs, 30.0)["jobs"]}
        self.assertEqual(got[1]["progress"]["ran"], 1)
        self.assertEqual(got[1]["root"], "wt")
        self.assertNotIn("progress", got[2])
        self.assertNotIn("progress", got[3])


class Sites(unittest.TestCase):
    """Each deploy target's last deploy and the snapshots (#1142)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="overview-sites-")
        self.cfg = os.path.join(self.tmp, "deploy.local.json")
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump({"host": "ftp.example", "user": "someone", "dir": "/httpdocs", "url": "https://test.example/",
                       "targets": {"alpha": {"user": "other", "netrc": "alpha.example", "url": "https://alpha.example/", "public": True}}}, f)
        self.records = os.path.join(self.tmp, "deploys")
        os.makedirs(self.records)
        self.asked = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def get(self, url):
        self.asked.append(url)
        return {"commit": "c" * 40, "tag": "alpha-6", "subject": "A release", "by": "Someone Named",
                "data": {"snapshot": "2026-11-18"}, "deployed": "2026-11-29T20:07:54+01:00"}

    def sites(self, now=NOW, auto=None, state=None, get=None):
        return {s["name"]: s for s in overview.sites(now, self.cfg, self.records, auto or {}, state, get or self.get)}

    def test_without_records(self):
        st = {}
        s = self.sites(auto={"deployed": "a" * 40, "at": NOW - 60, "failed": "b" * 40, "failed_at": NOW - 5}, state=st)
        self.assertEqual((s["test"]["commit"], s["test"]["at"], s["test"]["bytes"], s["test"]["from"], s["test"]["public"]),
                         ("a" * 40, NOW - 60, None, "autodeploy", False))
        self.assertEqual(s["test"]["failed"], {"commit": "b" * 40, "at": NOW - 5})
        a = s["alpha"]
        self.assertEqual((a["commit"], a["tag"], a["data"], a["public"], a["bytes"], a["from"]), ("c" * 40, "alpha-6", "2026-11-18", True, None, "version.json"))
        self.assertEqual(a["at"], datetime.datetime(2026, 11, 29, 19, 7, 54, tzinfo=datetime.timezone.utc).timestamp())
        self.assertEqual(self.asked, ["https://alpha.example/"])
        self.sites(now=NOW + 600, state=st)        # (asked once an hour)
        self.assertEqual(len(self.asked), 1)
        s = self.sites(now=NOW + 3700, state=st, get=lambda url: None)   # (no answer: what it said before stands)
        self.assertEqual(s["alpha"]["tag"], "alpha-6")
        text = json.dumps(s)
        for word in ("someone", "other", "ftp.example", "Someone Named", "httpdocs"):
            self.assertNotIn(word, text)

    def test_a_deploys_record_wins(self):
        for name in ("test", "alpha"):
            with open(os.path.join(self.records, f"{name}.json"), "w", encoding="utf-8") as f:
                json.dump({"target": name, "commit": "d" * 40, "tag": None, "subject": "S", "data": "2026-12-07c", "at": NOW - 9,
                           "files": 3367, "bytes": 912000000, "uploaded": 10, "uploadedBytes": 400000, "deleted": 0, "check": "ok"}, f)
        s = self.sites(auto={"deployed": "a" * 40, "at": NOW - 60})
        self.assertEqual([(x["commit"], x["bytes"], x["files"], x["uploaded"], x["from"]) for x in s.values()], [("d" * 40, 912000000, 3367, 10, "record")] * 2)
        self.assertEqual(self.asked, [])
        self.assertNotIn("failed", s["test"])

    def test_no_config_no_sites(self):
        self.assertEqual(overview.sites(NOW, os.path.join(self.tmp, "none.json"), self.records, {}), [])

    def test_the_snapshots(self):
        os.makedirs(os.path.join(self.tmp, "data"))
        os.makedirs(os.path.join(self.tmp, "snapshots"))
        self.assertEqual(overview.stores(self.tmp), {"data": None, "sources": None})
        with open(os.path.join(self.tmp, "data", "MANIFEST.json"), "w", encoding="utf-8") as f:
            json.dump({"snapshot": "2026-12-07c", "built_at_commit": "929b7e05", "published": "2026-12-08 06:41", "note": "batch M",
                       "files": {"a.json": {"size": 10, "sha256": "x"}, "b.bin": {"size": 32, "sha256": "y"}}}, f)
        with open(os.path.join(self.tmp, "snapshots", "CURRENT"), "w", encoding="utf-8") as f:
            f.write("2026-12-08a\n")
        with open(os.path.join(self.tmp, "snapshots", "2026-12-08a.json"), "w", encoding="utf-8") as f:
            json.dump({"id": "2026-12-08a", "created": "2026-12-08 15:20", "note": "one more", "groups": [], "files": 7441, "bytes": 12144000000}, f)
        self.assertEqual(overview.stores(self.tmp), {
            "data": {"id": "2026-12-07c", "when": "2026-12-08 06:41", "note": "batch M", "builtAt": "929b7e05", "files": 2, "bytes": 42},
            "sources": {"id": "2026-12-08a", "when": "2026-12-08 15:20", "note": "one more", "files": 7441, "bytes": 12144000000}})


class Deploy(unittest.TestCase):
    def test_a_deploy_keeps_the_overview(self):
        up, gone = deploy.plan({"index.html": "1"}, {"index.html": "0", "old.js": "2", "overview.json": "3"})
        self.assertEqual((up, gone), (["index.html"], ["old.js"]))

    def test_the_page_is_no_public_targets(self):
        for f in ("overview.html", "src/overview.js"):
            self.assertTrue(f.startswith(deploy.REVIEW_TOOLS), f)
        bad = deploy.public_ok("https://x/", get=lambda url, p: 200 if p in ("", "version.json", "asset-viewer.html", "overview.html") else
                               403 if p.endswith("/") else 404)
        self.assertEqual(bad, ["/overview.html answers 200, wants 404"])


if __name__ == "__main__":
    unittest.main()
