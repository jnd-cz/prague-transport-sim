# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/heavy.py: a command in its turn among the heavy jobs, a tool's turn held until it exits, and the tools that are
heavy jobs when run alone taking it (#536). python -I tools/test_heavy.py"""
import ast
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import baseline_store  # noqa: E402
import heavy  # noqa: E402

# (a job of its own that holds its turn until a file appears)
HOLD = ("import os, sys, time; sys.path.insert(0, sys.argv[1]); import baseline_store as b\n"
        "with b.HeavyJob(sys.argv[2], wait=False):\n"
        "    print('in', flush=True)\n"
        "    while not os.path.exists(sys.argv[3]):\n"
        "        time.sleep(0.05)\n")


class Queue(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        # (a queue of the test's own: baseline_store.LOCKS lies in the temp directory)
        self.env = {**os.environ, "TMP": self.tmp.name, "TEMP": self.tmp.name, "TMPDIR": self.tmp.name}
        self.env.pop(heavy.HELD, None)
        self.env.pop("TRAM_HEAVY_NOWAIT", None)
        self.env["TRAM_HEAVY_DAY"] = "1"  # (the turns, not the hour: a job of unknown time is not held for the night, #851)
        self.locks = os.path.join(self.tmp.name, "tram-heavy")

    def tearDown(self):
        self.tmp.cleanup()

    def states(self):
        out = []
        for n in os.listdir(self.locks) if os.path.isdir(self.locks) else []:
            if n.endswith(".lock"):
                try:
                    with open(os.path.join(self.locks, n), encoding="utf-8") as f:
                        j = json.load(f)
                except (OSError, ValueError):
                    continue
                out.append((j["what"], j["state"]))
        return sorted(out)

    def heavy(self, *args, **kw):
        return [sys.executable, "-I", str(TOOLS / "heavy.py"), *args]

    def py(self, code, *args):
        return subprocess.run([sys.executable, "-I", "-c", code, str(TOOLS), *args], env=self.env, capture_output=True,
                              text=True, timeout=60)

    def test_the_command_runs_in_its_turn_and_its_exit_code_comes_back(self):
        code = "import os, sys; print(os.environ.get('TRAM_HEAVY_HELD') == str(os.getppid())); sys.exit(3)"
        r = subprocess.run(self.heavy("a job", "--", sys.executable, "-I", "-c", code), env=self.env,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (3, "True"), r.stderr)
        # (#1019: each line with its clock time; the end as its record keeps it)
        self.assertRegex(r.stderr, r"(?m)^\d\d:\d\d heavy.py: a job starts$")
        self.assertRegex(r.stderr, r"(?m)^\d\d:\d\d heavy.py: a job done in \d+ s, exit 3")
        self.assertEqual(self.states(), [])

    def test_the_command_waits_for_the_job_running(self):
        release, marker = os.path.join(self.tmp.name, "release"), os.path.join(self.tmp.name, "ran")
        a = subprocess.Popen([sys.executable, "-I", "-c", HOLD, str(TOOLS), "a", release], env=self.env,
                             stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(a.stdout.readline().strip(), "in")
            b = subprocess.Popen(self.heavy("b", "--", sys.executable, "-I", "-c", f"open({marker!r}, 'w').close()"),
                                 env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            t = time.time()
            while ("b", "waiting") not in self.states() and time.time() - t < 30:
                time.sleep(0.1)
            self.assertEqual(self.states(), [("a", "running"), ("b", "waiting")])
            time.sleep(0.5)
            self.assertFalse(os.path.exists(marker))
        finally:
            open(release, "w").close()
            a.wait(timeout=30)
            a.stdout.close()
        out, err = b.communicate(timeout=60)
        self.assertEqual(b.returncode, 0, err)
        self.assertTrue(os.path.exists(marker))
        self.assertIn("heavy jobs: b waits for a in", err)

    def test_usage_without_a_command(self):
        r = subprocess.run(self.heavy("a job"), env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2)
        self.assertIn("tools/heavy.py", r.stderr)

    def test_a_shared_command_runs_beside_a_shared_job_and_a_plain_one_waits(self):
        """#728: --shared GB,CORES for a count run or a build; the plain form is a timing, alone."""
        release = os.path.join(self.tmp.name, "release")
        hold = HOLD.replace("wait=False", "wait=False, share={'gb': 1, 'cores': 1}")
        a = subprocess.Popen([sys.executable, "-I", "-c", hold, str(TOOLS), "a", release], env=self.env,
                             stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(a.stdout.readline().strip(), "in")
            code = ("import json, os, sys; d = sys.argv[1]\n"
                    "print(sorted((j['what'], j['state'], j['share']) for j in (json.load(open(os.path.join(d, n), encoding='utf-8'))"
                    " for n in os.listdir(d) if n.endswith('.lock')))[1])")
            r = subprocess.run(self.heavy("--shared", "0.5,1", "b", "--", sys.executable, "-I", "-c", code, self.locks),
                               env=self.env, capture_output=True, text=True, timeout=60)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "('b', 'running', {'gb': 0.5, 'cores': 1})"), r.stderr)
            b = subprocess.Popen(self.heavy("timing", "--", sys.executable, "-I", "-c", "pass"), env=self.env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            t = time.time()
            while ("timing", "waiting") not in self.states() and time.time() - t < 30:
                time.sleep(0.1)
            self.assertEqual(self.states(), [("a", "running"), ("timing", "waiting")])
        finally:
            open(release, "w").close()
            a.wait(timeout=30)
            a.stdout.close()
        _, err = b.communicate(timeout=60)
        self.assertEqual(b.returncode, 0, err)

    def test_shared_takes_two_numbers(self):
        self.assertEqual(heavy.shared("4,2"), {"gb": 4.0, "cores": 2})
        self.assertIsNone(heavy.shared("4"))
        r = subprocess.run(self.heavy("--shared", "lots", "a job", "--", sys.executable, "-I", "-c", "pass"), env=self.env,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2)

    def test_a_tools_turn_held_until_it_exits(self):
        r = self.py("import os, sys; sys.path.insert(0, sys.argv[1]); import heavy, baseline_store as b\n"
                    "heavy.turn('a tool')\n"
                    "print(os.environ['TRAM_HEAVY_HELD'] == str(os.getpid()), [(j['what'], j['state']) for j in b.queue()])")
        self.assertEqual(r.stdout.strip(), "True [('a tool', 'running')]", r.stderr)
        self.assertEqual(self.states(), [])

    def test_in_a_jobs_turn_a_tool_adds_nothing_and_imports_no_queue(self):
        self.env[heavy.HELD] = str(os.getpid())  # (this test is the job its step runs in)
        r = self.py("import sys; sys.path.insert(0, sys.argv[1]); import heavy\n"
                    "print(heavy.turn('a step'), 'baseline_store' in sys.modules)")
        self.assertEqual(r.stdout.strip(), "None False", r.stderr)
        self.assertEqual(self.states(), [])

    def test_the_same_variable_as_the_queue(self):
        self.assertEqual(heavy.HELD, baseline_store.HELD)

    def test_night_starts_early_and_ends(self):
        """#851: heavy.py --night on the maintainer's word, --night off."""
        on = subprocess.run([sys.executable, "-I", str(TOOLS / "heavy.py"), "--night"], env=self.env, capture_output=True,
                            text=True, timeout=60)
        self.assertEqual(on.returncode, 0, on.stderr)
        self.assertRegex(on.stderr, r"the night starts now, until 07:00 .*0 jobs held for it")
        self.assertTrue(os.path.exists(os.path.join(self.locks, "night.json")))
        off = subprocess.run([sys.executable, "-I", str(TOOLS / "heavy.py"), "--night", "off"], env=self.env,
                             capture_output=True, text=True, timeout=60)
        self.assertIn("the early night ended", off.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.locks, "night.json")))

    def test_options_before_the_name(self):
        """#815: --expect DURATION and --no-limit beside --shared, in any order."""
        self.assertEqual(heavy.options(["--expect", "20m", "--no-limit", "--shared", "4,2", "x", "--", "c"], baseline_store.seconds),
                         ({"share": {"gb": 4.0, "cores": 2}, "expect": 1200.0, "limits": False, "day": None}, ["x", "--", "c"]))
        self.assertEqual(heavy.options(["--day", "--expect", "2h", "x", "--", "c"], baseline_store.seconds),
                         ({"share": None, "expect": 7200.0, "limits": None, "day": True}, ["x", "--", "c"]))  # (#851)
        self.assertEqual(heavy.options(["x", "--", "c", "--no-limit"], baseline_store.seconds)[0],
                         {"share": None, "expect": None, "limits": None, "day": None})  # (the command's own options stay its own)
        for bad in (["--expect", "soon", "x"], ["--expect"], ["--fast", "x"]):
            self.assertIsNone(heavy.options(bad, baseline_store.seconds)[0], bad)

    def test_the_command_kind_and_expected_time_go_on_the_ticket_and_into_the_history(self):
        code = ("import json, os, sys; d = sys.argv[1]\n"
                "j, = (json.load(open(os.path.join(d, n), encoding='utf-8')) for n in os.listdir(d) if n.endswith('.lock'))\n"
                "print(j['kind'], j['expect'], j['watch'], j['stops'])")
        r = subprocess.run(self.heavy("--expect", "90s", "--no-limit", "k", "--", sys.executable, "-I", "-c", code, self.locks),
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "python 90.0 False True"), r.stderr)  # (no limits: no ends)
        with open(os.path.join(self.locks, "history.jsonl"), "w", encoding="utf-8") as f:
            for w in (100, 200, 300):
                f.write(json.dumps({"kind": "python", "what": "k", "t": 0, "wall": w, "rc": 0, "ended": None, "gb": 1}) + "\n")
            f.write(json.dumps({"kind": "python", "what": "k", "t": 0, "wall": 99, "rc": None, "ended": "idle: …"}) + "\n")
        r = subprocess.run(self.heavy("k", "--", sys.executable, "-I", "-c", code, self.locks), env=self.env,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), "python 200 True True", r.stderr)  # (the median of the full runs)
        r = subprocess.run(self.heavy("--history"), env=self.env, capture_output=True, encoding="utf-8", timeout=60)
        self.assertIn("python | 3 | 3.3 | 3.3 | 1.5 | 1.0 | -", r.stdout)  # (#1019: the last 10's median; none stated)
        self.assertRegex(r.stdout, r"ended: k \(python\) at .* after 2 min: idle: …")

    def test_stop_refuses_what_is_not_this_checkouts_job(self):
        r = subprocess.run(self.heavy("--stop", "4242424"), env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn("no heavy job has pid 4242424", r.stderr)
        other = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(60)"])
        self.addCleanup(lambda: (other.kill(), other.wait()))
        os.makedirs(self.locks)
        ticket = {"what": "theirs", "root": "C:/x/transport-game-1", "pid": other.pid, "t": 0, "state": "running",
                  "since": time.time(), "stops": True, "queue": baseline_store.QUEUE}
        with open(os.path.join(self.locks, f"{other.pid}.lock"), "w", encoding="utf-8") as f:
            json.dump(ticket, f)
        r = subprocess.run(self.heavy("--stop", str(other.pid)), env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn("theirs in transport-game-1, running 0 min is another checkout's job; --force", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.locks, f"{other.pid}.stop")))
        with open(os.path.join(self.locks, f"{other.pid}.lock"), "w", encoding="utf-8") as f:  # (an older checkout's)
            json.dump({k: v for k, v in ticket.items() if k != "stops"} | {"root": str(ROOT)}, f)
        r = subprocess.run(self.heavy("--stop", str(other.pid)), env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not watch itself (its checkout is from before #815)", r.stderr)


def ticket(pid, state="running", warn="", root=str(ROOT), **kw):
    return {"what": f"job{pid}", "root": root, "pid": pid, "t": 0, "state": state, "since": 0, "expect": 300,
            "warn": warn, "queue": baseline_store.QUEUE, **kw}


class Alerts(unittest.TestCase):
    """heavy.py --alerts: the owner of a misbehaving job hears of it while it runs (#815)."""
    def test_news_is_a_new_warning_not_one_there_at_the_start(self):
        seen = {}
        self.assertIsNone(heavy.alert([ticket(1, warn="LATE ×2.1")], [], seen, 0, 600))  # (the first look: not news)
        self.assertIsNone(heavy.alert([ticket(1, warn="LATE ×2.5")], [], seen, 0, 660))  # (the same rule)
        line = heavy.alert([ticket(1, warn="LATE ×2.6; 8 of 6 GB")], [], seen, 0, 720)
        self.assertRegex(line, r"^heavy jobs: job1 in \S+, running 12 min, expected 5: LATE ×2.6; 8 of 6 GB \(pid 1\)\. "
                               r"Its watch ends it past 4× its time and 30 min over, or at 2× its memory; "
                               r"python -I tools/heavy.py --stop 1 ends it now$")  # (a ticket from before #815's follow-up)
        self.assertIsNone(heavy.alert([ticket(1, warn="LATE ×2.6; 8 of 6 GB")], [], seen, 0, 780))  # (said once)
        # (the warning says when the job will be stopped, and the line that it will be: the maintainer's condition, #815)
        line = heavy.alert([ticket(1, warn="LATE ×2.6"), ticket(2, warn="LATE ×3.1, stopped at 35 min")], [], seen, 0, 780)
        self.assertRegex(line, r"^heavy jobs: job2 in \S+, running 13 min, expected 5: LATE ×3.1, stopped at 35 min \(pid 2\)\. "
                               r"It will be stopped automatically as its warning says, with everything it started, unless "
                               r"it ends first; python -I tools/heavy.py --stop 2 ends it now$")
        line = heavy.alert([ticket(3, warn="LATE ×2.2", watch=False)], [], seen, 0, 780)  # (--no-limit)
        self.assertIn("(pid 3). Its watch stops nothing (--no-limit); python", line)

    def test_a_warned_job_that_others_wait_behind_holds_up_the_queue(self):
        seen = {}
        late, other = ticket(1, warn="LATE ×2.1"), ticket(9, root="C:/x/transport-game-979")
        self.assertIsNone(heavy.alert([late, other], [], seen, 0, 600))
        held = ticket(8, state="waiting", root="C:/x/transport-game-979", held=True)  # (waits for the night, not for it)
        self.assertIsNone(heavy.alert([late, other, held], [], seen, 0, 660))
        line = heavy.alert([late, other, held, ticket(7, state="waiting", root="C:/x/transport-game-979")], [], seen, 0, 720)
        self.assertIn("(pid 1); 1 job waits for the queue: job7 in transport-game-979, waiting 12 min.", line)
        self.assertIsNone(heavy.alert([late, ticket(7, state="waiting")], [], seen, 0, 780))  # (said once)
        seen = {}
        self.assertIsNone(heavy.alert([ticket(1)], [], seen, 0, 600))
        self.assertIsNone(heavy.alert([ticket(1), ticket(7, state="waiting")], [], seen, 0, 660))  # (no warning: its turn)

    def test_a_job_its_watch_ended_and_then_none_left(self):
        seen = {}
        self.assertIsNone(heavy.alert([ticket(1)], [], seen, 100, 600))
        rs = [{"what": "old", "root": str(ROOT), "pid": 3, "t": 0, "wall": 50, "ended": "idle: …"},  # (before the start)
              {"what": "theirs", "root": "C:/x/tg", "pid": 4, "t": 0, "wall": 500, "ended": "idle: …"},
              {"what": "job1", "root": str(ROOT), "pid": 1, "t": 0, "wall": 3000, "ended": "time: running 50 min, expected 5"}]
        self.assertEqual(heavy.alert([], rs, seen, 100, 3000),
                         "heavy jobs: job1 was ended by its watch after 50 min: time: running 50 min, expected 5")
        self.assertEqual(heavy.alert([], rs, seen, 100, 3000), f"heavy jobs: no heavy job of {ROOT.name} runs or waits")
        seen = {}  # (none seen yet: a job started beside it takes its ticket a few seconds later)
        self.assertIsNone(heavy.alert([ticket(5, root="C:/x/tg")], [], seen, 0, 0))
        self.assertIsNone(heavy.alert([ticket(5, root="C:/x/tg")], [], seen, 0, heavy.GRACE - 1))
        self.assertEqual(heavy.alert([ticket(5, root="C:/x/tg")], [], seen, 0, heavy.GRACE),
                         f"heavy jobs: no heavy job of {ROOT.name} runs or waits")
        self.assertEqual(heavy.alert([ticket(5, root="C:/x/tg")], rs, {}, 100, 0, pids=(4,)),
                         "heavy jobs: theirs was ended by its watch after 8 min: idle: …")  # (a pid of any checkout)
        self.assertIsNone(heavy.alert([ticket(5, root="C:/x/tg")], [], {}, 0, 0, pids=(5,)))

    def test_alerts_waits_for_a_real_tickets_warning(self):
        q = Queue("setUp")
        q.setUp()
        self.addCleanup(q.tearDown)
        release = os.path.join(q.tmp.name, "release")
        a = subprocess.Popen([sys.executable, "-I", "-c", HOLD, str(TOOLS), "a", release], env=q.env,
                             stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (open(release, "w").close(), a.wait(30), a.stdout.close()))
        self.assertEqual(a.stdout.readline().strip(), "in")
        path = os.path.join(q.locks, f"{a.pid}.lock")
        looks = []

        def look(_):  # (the watch's pause: its second look finds the job warned)
            looks.append(1)
            with open(path, encoding="utf-8") as f:
                j = json.load(f)
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(j | {"warn": "LATE ×2.2"}, f)
            os.replace(path + ".tmp", path)
        out = io.StringIO()
        with mock.patch.object(baseline_store, "LOCKS", q.locks):
            self.assertEqual(heavy.alerts(out=out, sleep=look), 0)
        self.assertEqual(len(looks), 1)
        self.assertRegex(out.getvalue(), rf"^\d\d:\d\d heavy jobs: a in \S+, running 0 min: LATE ×2.2 \(pid {a.pid}\)\. ")
        clock, out = iter(range(0, 1000, 15)), io.StringIO()  # (no such job: said after GRACE s)
        with mock.patch.object(baseline_store, "LOCKS", q.locks):
            self.assertEqual(heavy.alerts([4242424], out=out, sleep=lambda s: None, clock=lambda: next(clock)), 0)
        self.assertRegex(out.getvalue(), r"^\d\d:\d\d heavy jobs: no heavy job of pid 4242424 runs or waits\n$")
        with mock.patch.object(heavy, "alerts", lambda pids: pids):
            self.assertEqual(heavy.main(["--alerts", "12", "34"]), [12, 34])
            self.assertEqual(heavy.main(["--alerts"]), [])


def queuing(path):
    """Whether a tool takes a turn among the heavy jobs: it enters a HeavyJob or calls heavy.turn."""
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
            if name == "HeavyJob" or (name == "turn" and isinstance(f, ast.Attribute)
                                      and isinstance(f.value, ast.Name) and f.value.id == "heavy"):
                return True
    return False


class Tools(unittest.TestCase):
    def test_the_heavy_tools_take_their_turn(self):
        """#536: the steps over a minute or with workers, run alone, and the whole test suite."""
        for name in ("build_line.py", "dtm.py", "line_heights.py", "import_track_heights.py", "test_all.py"):
            self.assertTrue(queuing(TOOLS / name), name)

    def test_documented_self_queuing_tools_match_the_code(self):
        guide = (ROOT / "docs" / "heavy-jobs.md").read_text(encoding="utf-8")
        start, end = "<!-- self-queuing tools -->", "<!-- end self-queuing tools -->"
        for marker in (start, end):
            self.assertEqual(guide.count(marker), 1, marker)
        section = guide.split(start)[1].split(end)[0]
        listed = set(re.findall(r"`(\w+\.py)`", section))
        tools = {p.name for p in TOOLS.glob("*.py") if not p.name.startswith("test_")
                 and p.name not in ("baseline_store.py", "heavy.py") and queuing(p)}
        self.assertIn("rebuild.py", tools)
        self.assertEqual(listed, tools | {"test_all.py"})


def git_cmd(paths):
    """The first Git for Windows with a Bash wrapper. A bundled git.exe may have no bash.exe (#1385)."""
    for folder in paths:
        git = Path(folder, "git.exe")
        if not git.is_file():
            continue
        bash = heavy.git_shell("bash", git)
        if bash:
            cmd = Path(bash).parents[1] / "cmd"
            if (cmd / "git.exe").is_file():
                return str(cmd)
    return None


class Shell(unittest.TestCase):
    """#645: on Windows a plain `bash` or `sh` is Git Bash's, not WSL's (System32 comes before PATH)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, where, wrappers=True):
        """A Git for Windows layout of empty files: git.exe in `where` (under <Git>), bash.exe and sh.exe in usr/bin and
        (with `wrappers`) in bin."""
        g = Path(self.tmp.name, "Git")
        for f in [where + "/git.exe", "usr/bin/bash.exe", "usr/bin/sh.exe"] + (["bin/bash.exe", "bin/sh.exe"] if wrappers else []):
            (g / f).parent.mkdir(parents=True, exist_ok=True)
            (g / f).touch()
        return str(g / where / "git.exe"), str(g / ("bin" if wrappers else "usr/bin"))

    def test_a_plain_bash_or_sh_is_git_bash_wherever_git_lies(self):
        for where in ("cmd", "bin", "mingw64/bin", "ucrt64/bin"):
            git, shells = self.git(where)
            for name, exe in (("bash", "bash.exe"), ("BASH.EXE", "bash.exe"), ("sh", "sh.exe")):
                self.assertEqual(heavy.program([name, "job.sh", "a"], windows=True, git=git),
                                 [os.path.join(shells, exe), "job.sh", "a"], (where, name))

    def test_usr_bin_when_git_has_no_wrapper(self):
        git, shells = self.git("cmd", wrappers=False)
        self.assertEqual(heavy.program(["bash", "x.sh"], windows=True, git=git), [os.path.join(shells, "bash.exe"), "x.sh"])

    def test_other_commands_run_as_given(self):
        git, _ = self.git("cmd")
        for cmd in (["python", "-I", "x.py"], [r"C:\Windows\System32\bash.exe", "x.sh"], ["/usr/bin/bash", "x.sh"],
                    ["bashful"], []):
            self.assertEqual(heavy.program(cmd, windows=True, git=git), cmd)
        self.assertEqual(heavy.program(["bash", "x.sh"], windows=False, git=git), ["bash", "x.sh"])
        # (no Git for Windows next to git: as given)
        self.assertEqual(heavy.program(["bash", "x.sh"], windows=True, git=os.path.join(self.tmp.name, "git.exe")),
                         ["bash", "x.sh"])

    def test_selects_full_git_when_another_git_and_wsl_come_first(self):
        system = Path(self.tmp.name, "System32")
        bundled = Path(self.tmp.name, "bundled", "cmd")
        system.mkdir()
        bundled.mkdir(parents=True)
        (system / "bash.exe").touch()
        (bundled / "git.exe").touch()
        git, _ = self.git("cmd")
        cmd = os.path.dirname(git)
        self.assertEqual(git_cmd([system, bundled, cmd]), cmd)
        self.assertIsNone(git_cmd([system, bundled]))

    @unittest.skipUnless(os.name == "nt", "Windows with Git for Windows")
    def test_heavy_runs_a_bash_script_with_plain_bash(self):
        """As from PowerShell: only <Git>/cmd of Git's directories on PATH. The script finds Git's tools (uname)."""
        cmd = git_cmd(os.get_exec_path())
        if not cmd:
            self.skipTest("no Git for Windows with Bash on PATH")
        # Keep System32 ahead of Git as on Windows, but leave no second Git ahead of the one with Bash.
        path = os.pathsep.join([os.path.join(os.environ["SystemRoot"], "System32"), cmd])
        env = {**os.environ, "TMP": self.tmp.name, "TEMP": self.tmp.name, "TMPDIR": self.tmp.name,
               "PATH": path}
        env.pop(heavy.HELD, None)
        env.pop("TRAM_HEAVY_NOWAIT", None)
        env["TRAM_HEAVY_DAY"] = "1"  # (not held for the night by day, #851)
        r = subprocess.run([sys.executable, "-I", str(TOOLS / "heavy.py"), "a script", "--", "bash", "-c",
                            'echo "$BASH_VERSION $(uname -s)"; exit 4'], env=env, capture_output=True, text=True, timeout=60)
        bash = heavy.git_shell("bash", os.path.join(cmd, "git.exe"))
        detail = f"{bash}, PATH={path}\n{r.stdout}{r.stderr}"
        self.assertEqual(r.returncode, 4, detail)
        self.assertRegex(r.stdout.strip(), r"^\d+\.\d+\S* (MINGW|MSYS)", detail)


if __name__ == "__main__":
    unittest.main()
