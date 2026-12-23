#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Heavy jobs take turns (#280, #536): a command, or a tool run alone, waits for the machine's other heavy jobs
(baseline_store.HeavyJob, first come first served) and holds its turn while it runs.

    python -I tools/heavy.py "profile line_heights" -- python -P -E profile.py ...   # any command, in its turn
    python -I tools/heavy.py "#516 options" -- bash job.sh
    python -I tools/heavy.py --shared 4,2 "#707 pictures" -- bash shots.sh   # beside other counts and builds (#728)
    python -I tools/heavy.py --expect 20m "#812 trace" -- python -P -E trace.py   # its expected time (#815)
    python -I tools/heavy.py --day --expect 2h "#800 places" -- bash all.sh   # long, by day, on the maintainer's word (#851)
    python -I tools/heavy.py --stop PID      # asks a job of this checkout to end, with all it started
    python -I tools/heavy.py --alerts        # waits for news of this checkout's jobs: one line, then it exits
    python -I tools/heavy.py --history       # the finished jobs' times per kind: the time rule's calibration, stated against actual
    python -I tools/heavy.py --night         # the night from now until 07:00, on the maintainer's word (#851); --night off

A timing needs the machine to itself: the plain form, which waits for every other job and holds them. --shared GB,CORES
is for a command whose result does not depend on what runs beside it (pictures, counts, a build): its peak memory and
the cores it keeps busy, by which it runs beside the other shared jobs while they fit (HeavyJob has the rule).
What the command starts (rebuild.py, headless.py, a heavy step) runs in its turn and does not wait again. On Windows a
plain `bash` or `sh` runs Git Bash's, next to git (Windows finds WSL's bash.exe in System32 before it reads PATH, #645).
A tool that is a heavy job when run alone calls turn(what) at its start (docs/heavy-jobs.md lists them). tools/board.py shows the
queue; TRAM_HEAVY_NOWAIT=1 runs a job at once beside the others (it slows both).

The job watches itself (#815, HeavyJob.verdict has the rules): past 2× its expected time it warns, past 4× and 30 min
over it ends; over its --shared memory it warns at 1.25× and ends at 2×; with its processes idle for 10 min, or the
process that started it gone, it ends. Ending stops the command with everything it started (on Windows a Job Object:
stopping heavy.py stops them too) and exits 86 with one line saying why. --expect DURATION (90s, 20m, 1.5h; plain:
minutes) gives its time; without it the median of the same command's last runs, which also wins over a stated time it
contradicts (baseline_store.stated_or_history, #1019). Every line it and the queue print starts with the clock time;
a wait is said once, with its estimated start (#1019). --no-limit keeps the warnings and ends
nothing, for a run the user lets go on. --stop PID ends a job that lost its owner (a stopped background task whose
command outlived it); a job of another checkout only with --force. --alerts [PID ...], started in the background beside
a job, exits with one line when a job of this checkout (or of those pids) gets a warning, holds up others while
warned, is ended by its watch, or is gone: its end wakes the session, which reads a job's own output only at its end.

By day (07:00-23:00) a job expected over 30 min, or whose time is not known, waits for the night (#851): it
stands ahead of no other job meanwhile, and the board shows it held. --day (or TRAM_HEAVY_DAY=1 for a tool that takes
its own turn) runs it by day, on the maintainer's word only. A waiting job of 10 min or less goes before a longer one
queued up to 2 h earlier, a held one counted from the first night's start (#735); long ones go by their queue time. --night starts the night now, on the maintainer's word
only (a machine left free by day): the held jobs take their turns as at 23:00, after the jobs running now, until 07:00
or --night off.
"""
import atexit
import os
import shutil
import statistics
import subprocess
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
SHELLS = ("bash", "sh")  # (a command's program by these plain names runs Git Bash's on Windows)
HELD = "TRAM_HEAVY_HELD"  # (baseline_store.HELD: set for a heavy job's children, the pid whose turn they run in)


def held():
    """Whether this process runs in another heavy job's turn: a step of rebuild.py, a command of this tool."""
    v = os.environ.get(HELD, "")
    return v.isdigit() and int(v) != os.getpid()


def turn(what, share=None, expect=None):
    """This process's turn among the heavy jobs, held until it exits: for a tool that is a heavy job when run alone
    (share: HeavyJob's, for one that may run beside others; expect: its expected seconds, else the history's). In
    another job's turn it does nothing: no ticket, and baseline_store is not imported (a build step's key holds the
    modules it imports, tools/stepcache.py; the queue's code is not what the step builds from)."""
    if held():
        return None
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    from baseline_store import HeavyJob
    job = HeavyJob(what, share=share, expect=expect)
    job.__enter__()
    atexit.register(job.__exit__)
    return job


def git_shell(name, git=None):
    """Git for Windows' `bash` or `sh`, found from git (git.exe lies in <Git>/cmd, <Git>/bin, <Git>/mingw64/bin or
    <Git>/ucrt64/bin); None without one. <Git>/bin/<name>.exe first: it puts Git's tools (sed, uname …) on PATH before it
    starts <Git>/usr/bin/<name>.exe, which run alone from PowerShell finds none of them."""
    git = git or shutil.which("git")
    if not git:
        return None
    d = os.path.dirname(os.path.abspath(git))
    for _ in range(3):
        for sub in ("bin", os.path.join("usr", "bin")):
            exe = os.path.join(d, sub, f"{name}.exe")
            if os.path.isfile(exe):
                return exe
        d = os.path.dirname(d)
    return None


def program(cmd, windows=os.name == "nt", git=None):
    """The command to run: on Windows a plain `bash` or `sh` (no directory) is Git Bash's. CreateProcess looks in
    System32 before PATH, so it would start WSL's bash.exe, which fails without a distribution (#645). Any other
    program, or a path, runs as given."""
    if not windows or not cmd or os.path.dirname(cmd[0]):
        return cmd
    name = cmd[0].lower()
    name = name[:-4] if name.endswith(".exe") else name
    exe = git_shell(name, git) if name in SHELLS else None
    return [exe, *cmd[1:]] if exe else cmd


def shared(text):
    """--shared's "GB,CORES" as HeavyJob's share; None when it is not two numbers."""
    try:
        gb, cores = text.split(",")
        return {"gb": float(gb), "cores": int(cores)}
    except ValueError:
        return None


def options(argv, seconds):
    """(--shared, --expect, --no-limit and --day before the job's name as HeavyJob's share, expect, limits and day; the
    rest), or (None, the rest) when one of them is wrong."""
    o = {"share": None, "expect": None, "limits": None, "day": None}
    while argv and argv[0].startswith("--") and argv[0] != "--":
        if argv[0] == "--no-limit":
            o["limits"], argv = False, argv[1:]
        elif argv[0] == "--day":
            o["day"], argv = True, argv[1:]
        elif argv[0] in ("--shared", "--expect") and len(argv) > 1:
            name, v = ("share", shared(argv[1])) if argv[0] == "--shared" else ("expect", seconds(argv[1]))
            if v is None:
                return None, argv
            o[name], argv = v, argv[2:]
        else:
            return None, argv
    return o, argv


def stop(pid, force=False, out=sys.stderr, wait=15.0):
    """Asks the job of that pid to end with everything it started (HeavyJob reads the request in its watch, and in its
    wait while it waits for its turn or the night, #1172): one of
    this checkout's, another's only with force. 0 once it has ended, 1 when it is not there, refused or still runs."""
    import baseline_store as b
    jobs = {j["pid"]: j for j in b.queue()}
    j = jobs.get(pid)
    if j is None:
        b.say(out, f"heavy.py: no heavy job has pid {pid} ({len(jobs)} in the queue: python -I tools/board.py)")
        return 1
    if os.path.normcase(os.path.normpath(j["root"])) != os.path.normcase(os.path.normpath(ROOT)) and not force:
        b.say(out, f"heavy.py: {b.describe(j)} is another checkout's job; --force asks it to end all the same")
        return 1
    if "stops" not in j:
        b.say(out, f"heavy.py: {b.describe(j)} does not watch itself (its checkout is from before #815): end process "
              f"{pid} and what it started by hand")
        return 1
    os.makedirs(b.LOCKS, exist_ok=True)
    with open(os.path.join(b.LOCKS, f"{pid}.stop"), "w", encoding="utf-8") as f:
        f.write(f"{os.getpid()} {time.time():.0f}\n")
    end = time.time() + wait
    while b.alive(pid) and time.time() < end:
        time.sleep(0.25)
    if b.alive(pid):
        b.say(out, f"heavy.py: {b.describe(j)} was asked to end and still runs after {wait:.0f} s")
        return 1
    b.say(out, f"heavy.py: {b.describe(j)} ended on request")
    return 0


def show_history(out=sys.stdout):
    """The finished jobs that ran to their end, per kind: how many, their median time, the median of the last 10 (the
    one a run is expected to take, baseline_store.expected), the spread the time rule must allow (HeavyJob.LATE), the
    most memory, and for a kind whose tool states its time, that time against the runs that stated it (#1019:
    test_all.py stated 24 min for --browser, its runs took 41); then the jobs a watch ended."""
    import baseline_store as b
    rs = b.history()
    by = {}
    for r in rs:
        if r.get("wall", 0) >= 60 and r.get("rc") in (0, None) and not r.get("ended"):
            by.setdefault(r["kind"], []).append(r)
    print("kind | runs | median min | last 10 median | longest / median | most GB | stated / actual min", file=out)
    for k, v in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        w = [r["wall"] for r in v]
        m = statistics.median(w)
        last = v[-b.STATED[2]:]
        said = [r.get("stated", r.get("expect")) for r in last]
        top = max(set(said) - {None}, key=said.count, default=None)  # (a tool's own time: the same on most runs)
        vs = (f"{top / 60:.0f} / {statistics.median(r['wall'] for r in last if r.get('stated', r.get('expect')) == top) / 60:.1f}"
              if top and said.count(top) >= b.STATED[1] else "-")
        print(f"{k} | {len(w)} | {m / 60:.1f} | {statistics.median(r['wall'] for r in last) / 60:.1f} | {max(w) / m:.1f} | "
              f"{max(r.get('gb') or 0 for r in v):.1f} | {vs}", file=out)
    for r in rs:
        if r.get("ended"):
            print(f"ended: {r['what']} ({r['kind']}) at {time.strftime('%Y-%m-%d %H:%M', time.localtime(r['t'] + r['wall']))}"
                  f" after {r['wall'] / 60:.0f} min: {r['ended']}", file=out)
    return 0


def same_root(a, b):
    return os.path.normcase(os.path.normpath(a or "")) == os.path.normcase(os.path.normpath(b or ""))


def kinds(warn):
    """A ticket's warning as the rules it breaks: {"time", "memory"} ("LATE ×2.4; 8 of 6 GB")."""
    return {"time" if w.startswith("LATE") else "memory" for w in (warn or "").split("; ") if w}


def alert(jobs, records, seen, start, now, root=ROOT, pids=()):
    """The line that tells the owner of this checkout's jobs (or of `pids`) what they need to know now, or None (#815).
    jobs: queued_turns()' turns; records: history(); seen: what alert() keeps between looks, {} at the first (what is
    so then is not news); start: when the watching began.

    News, in this order: a running job with a warning it did not have, or warned and now with other jobs waiting (it
    holds up the queue); a job its watch ended since `start`; none of these jobs left to run or wait, once one was
    seen or GRACE s after `start` (a job started beside it takes its ticket after its imports: test_all's after 3 s)."""
    import baseline_store as b
    first = "jobs" not in seen
    known = seen.setdefault("jobs", {})
    mine = [j for j in jobs if (j["pid"] in pids if pids else same_root(j.get("root"), root))]
    seen["had"] = seen.get("had") or bool(mine)
    out = None
    for j in mine:
        if j["state"] != "running":
            continue
        k = kinds(j.get("warn"))
        waits = [w for w in jobs if w["state"] == "waiting" and not w.get("held") and w["pid"] != j["pid"]]
        holds = bool(k and waits)
        k0, holds0 = (k, holds) if first else known.get(j["pid"], (set(), False))
        known[j["pid"]] = (k0 | k, holds0 or holds)
        if out is None and (k - k0 or (holds and not holds0)):
            behind = (f"; {len(waits)} job{'s' * (len(waits) != 1)} wait{'s' * (len(waits) == 1)} for the queue: "
                      + "; ".join(b.describe(w, now) for w in waits[:3]) + (" …" if len(waits) > 3 else "")) if waits else ""
            stops = ("It will be stopped automatically as its warning says, with everything it started, unless it ends "
                     "first" if "stopped" in (j.get("warn") or "") else
                     "Its watch stops nothing (--no-limit)" if j.get("watch") is False else
                     f"Its watch ends it past {b.HeavyJob.LATE[1]:.0f}× its time and {b.HeavyJob.LATE[2] / 60:.0f} min "
                     f"over, or at {b.HeavyJob.OVER[1]:.0f}× its memory")  # (a checkout's from before the warning said)
            out = (f"heavy jobs: {b.describe(j, now)} (pid {j['pid']}){behind}. {stops}; "
                   f"python -I tools/heavy.py --stop {j['pid']} ends it now")
    if out:
        return out
    ended = seen.setdefault("ended", set())
    for r in records:
        key = (r.get("pid"), r.get("t"), r.get("what"))
        if (r.get("ended") and r.get("t", 0) + r.get("wall", 0) >= start and key not in ended
                and (r.get("pid") in pids if pids else same_root(r.get("root"), root))):
            ended.add(key)
            return f"heavy jobs: {r['what']} was ended by its watch after {r['wall'] / 60:.0f} min: {r['ended']}"
    if not any(j["state"] in ("running", "waiting") for j in mine) and (seen["had"] or now - start >= GRACE):
        return ("heavy jobs: no heavy job of " + (f"pid {', '.join(map(str, pids))}" if pids
                                                  else os.path.basename(os.path.normpath(root))) + " runs or waits")
    return None


GRACE = 60.0  # (s --alerts waits for a job to take its ticket before it says there is none)


def alerts(pids=(), out=sys.stdout, poll=15.0, sleep=time.sleep, clock=time.time):
    """--alerts [PID ...]: waits for news of this checkout's heavy jobs, or of those pids (alert()), prints its one
    line and exits 0. Started in the background beside a job, its end is what wakes the session that owns the job: a
    background command's output is read when it ends, so a warning the job prints reaches nobody in time (#815).
    Started again after each line while the job runs."""
    import baseline_store as b
    seen, start = {}, clock()
    while not (line := alert(b.queued_turns(), b.history(), seen, start, clock(), pids=tuple(pids))):
        sleep(poll)
    b.say(out, line)
    return 0


def night(off=False, out=sys.stderr):
    """--night: the night from now until the morning, on the maintainer's word (#851); --night off ends it."""
    import baseline_store as b
    if off:
        b.say(out, "heavy.py: the early night ended" if b.end_night() else "heavy.py: no early night to end")
        return 0
    e = b.start_night()
    jobs = b.queued_turns()
    held = [j for j in jobs if j.get("held")]
    running = [j for j in jobs if j["state"] == "running"]
    b.say(out, f"heavy.py: the night starts now, until {time.strftime('%H:%M', time.localtime(e['until']))} (--night "
          f"off ends it): {len(held)} job{'s' * (len(held) != 1)} held for it take{'s' * (len(held) == 1)} their turns"
          + (f", after {'; '.join(b.describe(j) for j in running)}" if running else ""))
    return 0


def main(argv):
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    import baseline_store as b
    if argv == ["--history"]:
        return show_history()
    if argv[:1] == ["--night"] and argv[1:] in ([], ["off"]):
        return night(argv[1:] == ["off"])
    if argv[:1] == ["--alerts"] and all(a.isdigit() for a in argv[1:]):
        return alerts([int(a) for a in argv[1:]])
    if argv[:1] == ["--stop"]:
        ids = [a for a in argv[1:] if a != "--force"]
        if len(ids) == 1 and ids[0].isdigit():
            return stop(int(ids[0]), force="--force" in argv)
        argv = []
    o, argv = options(argv, b.seconds)
    if o is None or len(argv) < 3 or argv[1] != "--":
        print(__doc__.split("\n\n")[1].rstrip(), file=sys.stderr)
        return 2
    what, cmd = argv[0], program(argv[2:])
    with b.HeavyJob(what, share=o["share"], expect=o["expect"], kind=b.kind_of(cmd), limits=o["limits"], day=o["day"]) as job:
        b.say(sys.stderr, f"heavy.py: {what} starts")
        rc = subprocess.call(cmd)
        job.rc = rc
        b.say(sys.stderr, f"heavy.py: {what} {job.ended_line(rc)}")  # (#1019: as its record keeps it)
    return rc


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):  # (--history prints the jobs' names and end reasons: "idle: …" was cp1252 on a
        if s:                           # pipe, #891; the watch's "LATE ×2.0" goes to stderr)
            s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
