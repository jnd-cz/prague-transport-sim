# SPDX-License-Identifier: AGPL-3.0-or-later
"""Main's regression baseline in the data store, and the machine's heavy-job lock (#157). Stdlib only:
tools/headless.py (--baseline --publish, --compare) and tools/autodeploy.py (the nightly measurement)
use it.

A baseline is named by what its counts depend on (MEASURED: the git trees of the game, the in-page
checks, the data manifest and the maintainer's facts in data/truth.json, which the game reads at run time),
hashed: `baselines/<key>.json` and `<key>.places.json` in the store. A
branch looks up the key of its merge base, so it gets main's numbers for exactly that code and data.

A world checkpoint's run is also stored under its name (`baselines/checkpoint-W1.json`, listed in
`baselines/checkpoints.json`, #282). What a seedless compare measures on demand at a merge base stays in this
machine's folder by the key (`measure_at`, `kept`, `keep`), not in the store: the key's name there means main's
full nightly run, and autodeploy would skip measuring it.

    python -I tools/baseline_store.py checkpoints        # the checkpoints in the store
    python -I tools/baseline_store.py rm-checkpoint NAME # remove one (a test's, or one to measure again)

Heavy jobs (headless.py, rebuild.py, frametime.py) queue for the machine with a ticket in the system temp
folder (`HeavyJob`, #280): a timing runs alone, count runs and builds side by side while their memory and
cores fit (#728); the nightly measurement does not start while any job waits or runs. A job holding its turn
watches itself (#815): far too long, over its memory, idle or orphaned, it ends with the reason, and everything it
started ends with it. Finished jobs go into a history beside the tickets, from which a job's expected time comes.
"""
import ctypes
import hashlib
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# (what the counts depend on: the game, the in-page checks, the data and the facts the game loads besides
# it (truth.json: track styles and rail offsets, #126); not the build tools, whose output the manifest
# covers, nor the harness)
MEASURED = ("src", "index.html", "tools/bench", "tools/lint.js", "tools/traffic_lint.js", "tools/autopilot.js",
            "data/MANIFEST.json", "data/truth.json")
LOCKS = os.path.join(tempfile.gettempdir(), "tram-heavy")


def git(*args, root=ROOT):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8")
    return r.stdout.strip() if r.returncode == 0 else None


def trees(rev, root=ROOT):
    """The git objects the checks depend on, at a commit."""
    return {p: git("rev-parse", f"{rev}:{p}", root=root) for p in MEASURED}


def dirty(root=ROOT):
    """Uncommitted changes to what a baseline is measured on ('' when none)."""
    return git("status", "--porcelain", "--", *MEASURED, root=root)


def key(t):
    return hashlib.sha256(json.dumps(t, sort_keys=True).encode()).hexdigest()


def _store():
    from snapshot import Store
    return Store(os.environ.get("TRAMDATA_STORE", "tramdata:store"))


def _tmp():
    # (sftp gets paths relative to the checkout: a temp folder on another drive has none)
    return tempfile.mkdtemp(prefix=".baseline-", dir=ROOT)


def _put(files):
    """Upload {name: object} to baselines/; a temporary name, then rename."""
    st, d = _store(), _tmp()
    try:
        cmds = [f'-mkdir "{st.dir}/baselines"']
        for name, obj in files.items():
            p = os.path.join(d, name)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
            r = os.path.relpath(p, ROOT).replace("\\", "/")
            cmds += [f'-rm "{st.dir}/baselines/{name}.part"', f'put "{r}" "{st.dir}/baselines/{name}.part"',
                     f'-rm "{st.dir}/baselines/{name}"', f'rename "{st.dir}/baselines/{name}.part" "{st.dir}/baselines/{name}"']
        st.run(cmds)
    finally:
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        os.rmdir(d)


def publish(k, base, places):
    """Upload one baseline (counts and places) under its key, beside the runs it already holds there: the nightly
    publishes the city's half and the line games' one after the other (#1512)."""
    held, held_places = fetch(k)
    _put({f"{k}.json": {**(held or {}), **base}, f"{k}.places.json": {**(held_places or {}), **places}})


def fetch(k):
    """(counts, places) of the published baseline with this key or name, or (None, None)."""
    st, d = _store(), _tmp()
    try:
        names = (f"{k}.json", f"{k}.places.json")
        st.run([f'-get "{st.dir}/baselines/{n}" "{os.path.relpath(os.path.join(d, n), ROOT).replace(chr(92), "/")}"'
                for n in names], check=False)
        out = []
        for n in names:
            p = os.path.join(d, n)
            out.append(json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None)
        return tuple(out)
    finally:
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        os.rmdir(d)


def halves(k):
    """Which halves of a night's baseline are published under this key: "city" (the routes on the city's page, `linecity…`)
    and "lines" (the line games', `line17-…`)."""
    return {"city" if name.startswith("linecity") else "lines" for name in fetch(k)[0] or {}}


WORLD = re.compile(r"W(\d+)$")  # (a world checkpoint; any other name is a test's and is never the latest)
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*$")


def checkpoints():
    """{name: {key, commit, time}} of the checkpoints in the store."""
    return fetch("checkpoints")[0] or {}


def latest_checkpoint(index):
    """The highest world checkpoint's name in an index, or None."""
    return max((n for n in index if WORLD.match(n)), key=lambda n: int(WORLD.match(n)[1]), default=None)


def publish_checkpoint(name, k, base, places, commit):
    """Store a run under the checkpoint's name and list it; `k` is the run's key."""
    if not NAME.match(name):
        raise ValueError(f"not a checkpoint name: {name!r}")
    index = checkpoints()
    index[name] = {"key": k, "commit": commit, "time": time.strftime("%Y-%m-%d %H:%M")}
    _put({f"checkpoint-{name}.json": base, f"checkpoint-{name}.places.json": places, "checkpoints.json": index})


def fetch_checkpoint(name):
    return fetch(f"checkpoint-{name}")


def remove_checkpoint(name):
    index = checkpoints()
    index.pop(name, None)
    st = _store()
    st.run([f'-rm "{st.dir}/baselines/checkpoint-{name}.json"', f'-rm "{st.dir}/baselines/checkpoint-{name}.places.json"'], check=False)
    _put({"checkpoints.json": index})


def _kept_dir():
    cache = os.environ.get("TRAMDATA_CACHE")
    return os.path.join(cache, "baselines") if cache else os.path.join(tempfile.gettempdir(), "tram-baselines")


def errored(v):
    """Whether a stored run ended in an error instead of its counts (tools/headless.py counts())."""
    return isinstance(v, dict) and bool((v.get("counts") or {}).get("error"))


def sound(counts, places):
    """(counts, places) without the runs that ended in an error: they measured nothing, and a comparison read the
    branch's counts against theirs ("crossingSlab None -> 2 worse", #735)."""
    counts = {j: v for j, v in (counts or {}).items() if not errored(v)}
    return counts, {j: v for j, v in (places or {}).items() if j in counts}


def kept(k):
    """(counts, places) this machine measured on demand under this key ({}, {} when none); a run that ended in an error
    is no measurement (kept as one before #735, it was every later comparison's)."""
    try:
        with open(os.path.join(_kept_dir(), f"{k}.json"), encoding="utf-8") as f:
            o = json.load(f)
        return sound(o["counts"], o["places"])
    except (OSError, ValueError, KeyError):
        return {}, {}


def keep(k, counts, places):
    """Add runs measured on demand to this machine's folder, for the next branch on the same base."""
    have, where = kept(k)
    have, where = {**have, **counts}, {**where, **places}
    d = _kept_dir()
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, f"{k}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"counts": have, "places": where}, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, os.path.join(d, f"{k}.json"))


def measure_at(rev, lines, checks, want, run=subprocess.run, out=None, seeds=None, pages=None, batch=None):
    """Main's runs at a commit: a pinned worktree with that commit's code and data, its own headless.py (which takes
    its turn in the heavy-job queue), removed afterwards. Seedless checks without `seeds`; seeded checks with the
    seeds to run (#709). pages: its --jobs where the comparison was given one (it opened 8 beside a run asked for 2, and
    held 25 GB, #735); batch: its --batch, the same way. Returns (counts, places) of the runs measured on exactly
    `want`, the commit's trees."""
    out = out or sys.stderr
    wt = tempfile.mkdtemp(prefix=f"{os.path.basename(ROOT)}-base-{rev[:7]}-", dir=os.path.dirname(ROOT))
    os.rmdir(wt)  # (git worktree add wants to create it)
    py = sys.executable
    try:
        seeded = ["--seeds", ",".join(str(s) for s in seeds)] if seeds else []
        print(f"measuring {','.join(checks)} of lines {','.join(lines)}" + (f", seeds {seeded[1]}," if seeds else "")
              + f" at {rev[:7]} in {wt}", file=out, flush=True)
        run(["git", "worktree", "add", "-q", "--detach", wt, rev], cwd=ROOT, check=True)
        run([py, "-I", "tools/snapshot.py", "data-fetch"], cwd=wt, check=True)
        # (exit 1 only says a check is over its threshold: the counts are stored all the same)
        run([py, "-P", "-E", "tools/headless.py", "--lines", ",".join(lines), "--checks", ",".join(checks),
             *seeded, *(["--jobs", str(pages)] if pages else []), *(["--batch", str(batch)] if batch else []),
             "--baseline", "--port", "0"], cwd=wt)
        counts, places = {}, {}
        for name, to in (("headless.json", counts), ("headless-places.json", places)):
            p = os.path.join(wt, "reports", "baseline", name)
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    to.update(json.load(f))
        wanted = {f"line{line}-{c}" + (f"-seed{s}" if seeds else "") for line in lines for c in checks for s in (seeds or [0])}
        counts = {j: v for j, v in counts.items() if j in wanted and v.get("measured_on") == want}
        failed = sorted(j for j, v in counts.items() if errored(v))
        if failed:
            print(f"note: main's {', '.join(failed)} at {rev[:7]} ended in an error: not taken as its baseline", file=out)
            counts = {j: v for j, v in counts.items() if j not in failed}
        return counts, {j: v for j, v in places.items() if j in counts}
    finally:
        if run(["git", "worktree", "remove", "--force", wt], cwd=ROOT, capture_output=True).returncode:
            print(f"note: {wt} was not removed", file=out)
        shutil.rmtree(wt, ignore_errors=True)
        run(["git", "worktree", "prune"], cwd=ROOT, capture_output=True)


def alive(pid):
    """Whether a process with this pid runs. One this process may not look at runs too: Codex runs its commands as other
    users (CodexSandboxOffline, …), whose processes may not open the maintainer's, and a queue() of theirs that read a
    refusal as an end deleted a running rebuild's ticket (#1237)."""
    if os.name == "nt":  # (os.kill(pid, 0) would send Ctrl+C there)
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = ctypes.c_void_p  # (a handle: a pointer, not the default int)
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ctypes.get_last_error() == 5  # ERROR_ACCESS_DENIED: it runs; 87, no such process: gone
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        k.CloseHandle(ctypes.c_void_p(h))
        return code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except PermissionError:
        pass  # (another user's process: it runs)
    except OSError:
        return False
    s = _stat(pid)
    return not (s and s[0] == "Z")  # (an ended process its parent has not reaped yet answers the signal too)


HELD = "TRAM_HEAVY_HELD"  # (set for a job's children: a step of a heavy job runs in its parent's turn)


def processes():
    """{pid: its parent's pid} of every process on the machine (Windows: a Toolhelp snapshot; elsewhere /proc); {} where
    neither answers."""
    parent = {}
    if os.name == "nt":
        class Entry(ctypes.Structure):  # (PROCESSENTRY32W)
            _fields_ = [("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong), ("th32ProcessID", ctypes.c_ulong),
                        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", ctypes.c_ulong),
                        ("cntThreads", ctypes.c_ulong), ("th32ParentProcessID", ctypes.c_ulong),
                        ("pcPriClassBase", ctypes.c_long), ("dwFlags", ctypes.c_ulong), ("szExeFile", ctypes.c_wchar * 260)]
        k = ctypes.windll.kernel32
        k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        snap = k.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
        if snap in (None, ctypes.c_void_p(-1).value):
            return parent
        try:
            e = Entry()
            e.dwSize = ctypes.sizeof(Entry)
            ok = k.Process32FirstW(ctypes.c_void_p(snap), ctypes.byref(e))
            while ok:
                parent[e.th32ProcessID] = e.th32ParentProcessID
                ok = k.Process32NextW(ctypes.c_void_p(snap), ctypes.byref(e))
        finally:
            k.CloseHandle(ctypes.c_void_p(snap))
    elif os.path.isdir("/proc"):
        for n in os.listdir("/proc"):
            if n.isdigit() and (s := _stat(int(n))):
                parent[int(n)] = int(s[1])
    return parent


def _stat(pid):
    """/proc/<pid>/stat's fields from the state on (0 state, 1 parent, 11 utime, 12 stime, 19 start, 21 rss pages)."""
    try:
        with open(f"/proc/{pid}/stat", encoding="ascii", errors="replace") as f:
            s = f.read().rsplit(")", 1)[1].split()
        return s if len(s) > 21 else None
    except (OSError, IndexError):
        return None


def _process(pid):
    """(started, CPU seconds so far, bytes of memory held) of one process; None where it cannot be read."""
    if os.name == "nt":
        class Counters(ctypes.Structure):  # (PROCESS_MEMORY_COUNTERS)
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong)] + [
                (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                               "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                               "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        k = ctypes.WinDLL("kernel32")  # (its own: the handle's type set here is not windll's for everyone)
        k.OpenProcess.restype = ctypes.c_void_p
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return None
        try:
            made, gone, kernel, user = (ctypes.c_ulonglong() for _ in range(4))  # (FILETIMEs: 100 ns)
            if not k.GetProcessTimes(ctypes.c_void_p(h), *(ctypes.byref(v) for v in (made, gone, kernel, user))):
                return None
            m = Counters()
            m.cb = ctypes.sizeof(m)
            held = m.WorkingSetSize if k.K32GetProcessMemoryInfo(ctypes.c_void_p(h), ctypes.byref(m), m.cb) else 0
            return made.value, (kernel.value + user.value) / 1e7, held
        finally:
            k.CloseHandle(ctypes.c_void_p(h))
    s = _stat(pid)
    if not s:
        return None
    try:
        return int(s[19]), (int(s[11]) + int(s[12])) / os.sysconf("SC_CLK_TCK"), int(s[21]) * os.sysconf("SC_PAGE_SIZE")
    except (ValueError, OSError):
        return None


def usage(pid, table=None, skip=()):
    """(CPU seconds so far, GB held now) of a process and of everything it started that still runs, without the pids in
    `skip` and what they started; None where the process cannot be read. The CPU of a child that has ended is gone
    from the sum: it can fall. (Windows keeps a dead parent's pid, which may be reused: a child older than its parent
    is not that process's.)"""
    table = processes() if table is None else table
    kids = {}
    for p, q in table.items():
        kids.setdefault(q, []).append(p)
    top = _process(pid)
    if top is None:
        return None
    cpu, held, seen, todo = top[1], top[2], {pid, *skip}, [(pid, top[0])]
    while todo and len(seen) < 4096:
        p, made = todo.pop()
        for c in kids.get(p, ()):
            if c in seen:
                continue
            seen.add(c)
            if (u := _process(c)) and u[0] >= made:
                cpu, held = cpu + u[1], held + u[2]
                todo.append((c, u[0]))
    return cpu, held / 1e9


def ancestors(pid=None):
    """The pids of this process's parent, its parent and so on (#585). A job whose ancestor holds a ticket runs in that
    turn even when HELD did not reach it (a child started with a clean environment): waiting would wait for itself."""
    pid = os.getpid() if pid is None else pid
    parent = {}
    if os.name == "nt":
        parent = processes()
    else:
        def ppid(p):
            s = _stat(p)
            try:
                return int(s[1]) if s else (os.getppid() if p == os.getpid() else None)
            except ValueError:
                return os.getppid() if p == os.getpid() else None
        q = pid
        while q and q not in parent and len(parent) < 64:
            parent[q] = ppid(q)
            q = parent[q]
    out, q = [], parent.get(pid)
    while q and q not in out and q != pid and len(out) < 64:  # (Windows keeps a dead parent's pid, which may be reused)
        out.append(q)
        q = parent.get(q)
    return out


def _free_gb():
    import sysinfo
    return sysinfo.available_gb()


ENDED = 86  # (the exit code of a job its own watch ended, #815)
NOLIMIT = "TRAM_HEAVY_NOLIMIT"  # (=1: a job's watch warns but ends nothing; heavy.py --no-limit)
DAY = "TRAM_HEAVY_DAY"  # (=1: a long job runs by day, on the maintainer's word; heavy.py --day, #851)
# (#851: heavy testing is left for the night's unattended runs)
NIGHT = (23, 7)  # (the night's hours, from 23:00 to 07:00: AGENTS.md, maintainer, 2026-11-23)
DAY_MAX = 1800.0  # (s: by day a job expected to run longer, or whose time is not known, waits for the night; the
# full suite with the page tests, ~41 min, runs by day as a kind of DAY_KINDS, #1019)
SHORT, PASS_MAX = 600.0, 7200.0  # (s: a waiting job this short goes before a longer one queued up to PASS_MAX earlier)


def night(t=None):
    """Whether `t` (epoch s, now when None) falls in the night's hours (NIGHT), or in a night the maintainer started early
    (early_night())."""
    t = time.time() if t is None else t
    h = time.localtime(t).tm_hour
    return h >= NIGHT[0] or h < NIGHT[1] or early_night(t) is not None


def night_since(t=None):
    """When the night `t` falls in began (epoch s): the maintainer's early start, else the last NIGHT[0] o'clock."""
    t = time.time() if t is None else t
    if e := early_night(t):
        return e["from"]
    lt = time.localtime(t)
    s = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, NIGHT[0], 0, 0, 0, 0, -1))
    return s if s <= t else time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday - 1, NIGHT[0], 0, 0, 0, 0, -1))


def _early_path():
    return os.path.join(LOCKS, "night.json")


def morning(t=None):
    """The next NIGHT[1] o'clock after `t` (epoch s)."""
    t = time.time() if t is None else t
    lt = time.localtime(t)
    m = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, NIGHT[1], 0, 0, 0, 0, -1))
    if m <= t:
        lt = time.localtime(t + 86400)
        m = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, NIGHT[1], 0, 0, 0, 0, -1))
    return m


def early_night(t=None):
    """The night the maintainer started early (heavy.py --night, #851) as {"from", "until"} (epoch s) while `t` is in it,
    else None."""
    t = time.time() if t is None else t
    try:
        with open(_early_path(), encoding="utf-8") as f:
            e = json.load(f)
        return e if e["from"] <= t < e["until"] else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def start_night(now=None):
    """The night from now until the morning, on the maintainer's word (heavy.py --night): the jobs held for it take their
    turns, as at NIGHT[0] o'clock. Returns its {"from", "until"}."""
    now = time.time() if now is None else now
    e = {"from": now, "until": morning(now)}
    os.makedirs(LOCKS, exist_ok=True)
    tmp = _early_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(e, f)
    os.replace(tmp, _early_path())
    return e


def end_night():
    """The early night ended (heavy.py --night off); whether there was one."""
    try:
        os.remove(_early_path())
        return True
    except OSError:
        return False


def night_starts(t=None):
    """When the night starts next (epoch s): `t` itself at night, else that day's NIGHT[0] o'clock."""
    t = time.time() if t is None else t
    if night(t):
        return t
    lt = time.localtime(t)
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, NIGHT[0], 0, 0, 0, 0, -1))


def job_expect(j, records=None):
    """A ticket's expected seconds: its own, else the history's median of its kind (a single run enough), else None."""
    return j.get("expect") or (expected(j.get("kind"), records, least=1) if j.get("kind") else None)


QUEUE = 3  # (the version of the queue's rules a ticket was written by, #856: 0 first come first served, before #851;
# 1 the short ones first and the night's hold, #851; 2 with #854's fallback and the versions read; 3 a long job passed by
# the short ones queued within PASS_MAX of it, however long they wait, #735. Raise it with a rule that orders the waiting
# jobs otherwise)


def turn_key(jobs, now=None, records=None):
    """The key the waiting jobs take their turns by, over all of them (`jobs`, the asking one's own ticket too): the rule
    of the oldest queue version waiting, which every later one knows, so that two checkouts never each take themselves
    for the first (#856, #735). Version 0: the queue time alone; 1 and 2: rank_by_wait(); this one: rank(), a long job's
    place never before that of a long one queued earlier (held for the night, that one may count from a later time)."""
    records = history() if records is None else records
    waiting = [j for j in jobs if j["state"] == "waiting"]
    oldest = min((queue_version(j) for j in waiting), default=QUEUE)
    if oldest == 0:
        return lambda j: (j.get("t") or 0, j["pid"])
    if oldest < 3:
        return lambda j: rank_by_wait(j, now, records)
    longs = [(j.get("t") or 0, j["pid"], rank(j, records)[0]) for j in waiting if not is_short(j, records)]

    def key(j):
        place, t, pid = rank(j, records)
        if not is_short(j, records):
            place = max([place] + [p for t1, pid1, p in longs if (t1, pid1) < (t, pid)])
        return place, t, pid
    return key


def queue_version(j):
    """The queue rules' version that wrote ticket j (QUEUE): its own; without one, #851's (1) when it has "held", else 0."""
    return j.get("queue", 1 if "held" in j else 0)


def is_short(j, records=None):
    e = job_expect(j, records)
    return bool(e and e <= SHORT)


def rank_by_wait(j, now=None, records=None):
    """The place by the queue's versions 1 and 2 (#851): first the long jobs that have waited PASS_MAX, then the short
    ones, then the rest; in each, first come first."""
    now = time.time() if now is None else now
    short = is_short(j, records)
    cls = 0 if now - (j.get("t") or now) >= PASS_MAX and not short else 1 if short else 2
    return cls, j.get("t") or 0, j["pid"]


def rank(j, records=None):
    """A waiting job's own place among the waiting ones (#735; turn_key() orders by it), as a sortable tuple: its queue
    time, a long one's (over SHORT, or its time not known) taken PASS_MAX later. So a short job goes before every long
    one queued up to PASS_MAX before it, and keeps that place however long both wait; one queued later than that waits
    for the long one. Towards the short ones a job held for the night counts from the start of the night that first let
    it go (freed): till then it was in nobody's way, and by its own time it would pass them all at that moment. The
    place does not move with the clock: before, a long job took the first one the moment it had waited PASS_MAX, and
    four 1 min jobs queued before that would have waited out a 143 min rebuild."""
    t = j.get("t") or 0
    return (t if is_short(j, records) else max(t, j.get("freed") or 0) + PASS_MAX), t, j["pid"]


def history_path():
    return os.path.join(LOCKS, "history.jsonl")


def history(path=None):
    """The machine's finished heavy jobs, oldest first (#815): dicts with kind, what, root, t (when it started to run),
    wall and cpu (s), gb (the most its processes held at a look), commit (Windows: the Job Object's peak commit, GB),
    expect (s or None), rc (None: not known) and ended (why its watch ended it, or None)."""
    out = []
    try:
        with open(path or history_path(), encoding="utf-8") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass  # (a line cut by a crash)
    except OSError:
        pass
    return out


def _append(rec):
    os.makedirs(LOCKS, exist_ok=True)
    with open(history_path(), "a", encoding="utf-8", newline="\n") as f:  # (one write: appends do not interleave)
        f.write(json.dumps(rec) + "\n")


def expected(kind, records=None, last=10, least=3, shortest=60.0):
    """A job's expected wall time from the history: the median of the last `last` runs of the same kind that ran to
    their end (exit 0 or not known, not ended by a watch, at least `shortest` s: a heavy job's shorter run failed
    early); None with fewer than `least` of them."""
    walls = [r["wall"] for r in (history() if records is None else records)
             if r.get("kind") == kind and r.get("rc") in (0, None) and not r.get("ended") and r.get("wall", 0) >= shortest]
    walls = walls[-last:]
    return statistics.median(walls) if len(walls) >= least else None


def recent_ends(now=None, within=3600.0, records=None):
    """The jobs a watch ended in the last `within` s, oldest first (tools/board.py shows them)."""
    now = time.time() if now is None else now
    return [r for r in (history() if records is None else records)
            if r.get("ended") and now - (r.get("t", 0) + r.get("wall", 0)) <= within]


SCRIPTS = (".py", ".sh", ".js", ".ps1")


def kind_of(argv):
    """A command's kind in the history: the script it runs (else its program) and the names of its options, without
    their values or the positional arguments, e.g. 'ground_place.py --all --rings' (#815)."""
    argv = [str(a) for a in argv]
    at = next((i for i, a in enumerate(argv) if os.path.splitext(a)[1].lower() in SCRIPTS), None)
    head = os.path.basename(argv[at if at is not None else 0]) if argv else "?"
    if at is None and head.lower().endswith(".exe"):
        head = head[:-4]
    flags = sorted({a.split("=", 1)[0] for a in argv[(at if at is not None else 0) + 1:] if a.startswith("--") and len(a) > 2})
    return " ".join([head, *flags])


def seconds(text):
    """'90s', '20m', '1.5h' or plain minutes ('20') as seconds; None when it is none of them."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([smh]?)\s*", str(text))
    return float(m[1]) * {"s": 1, "m": 60, "": 60, "h": 3600}[m[2]] if m and float(m[1]) > 0 else None


def span(s):
    """Seconds as a reader takes them (#1019): '40 s', '12 min', '2 h 41 min'."""
    s = max(0.0, s)
    if s < 60:
        return f"{s:.0f} s"
    m = round(s / 60)
    return f"{m} min" if m < 60 else f"{m // 60} h" + (f" {m % 60} min" if m % 60 else "")


def say(out, text):
    """A queue line, its clock time first (#1019: a log read after the fact; the owner reads a job's output at its
    end)."""
    print(f"{time.strftime('%H:%M')} {text}", file=out, flush=True)


# (#1019: the check every branch runs before it is ready, ~41 min, runs by day though over DAY_MAX; the user,
# 2026-12-03: "let's do exception for this test before raising the limit wholesale". A kind is its script and the
# options it must have)
DAY_KINDS = (("test_all.py", "--browser"),)


def day_kind(kind):
    """Whether a job of this kind (kind_of()'s) runs by day whatever its time (DAY_KINDS)."""
    parts = (kind or "").split()
    return bool(parts) and any(parts[0] == k[0] and set(k[1:]) <= set(parts[1:]) for k in DAY_KINDS)


STATED = (1.5, 3, 10)  # (#1019: the history wins over a stated time it contradicts by this factor, from this many of
# the last this many runs that stated the same time. On 2026-12-03 test_all.py stated 24 min for --browser, its last
# 11 runs took 39.7-43.3; a time that a tool works out per run (headless.py, ground_place.py, rebuild.py) differs from
# run to run, and so its own runs are too few to overrule it)


def stated_or_history(kind, stated, records=None):
    """(the expected seconds, a line saying the history's were taken or "") for a job of `kind` that states `stated`
    s: the median of the last STATED[2] runs of its kind to their end that stated the same, when there are STATED[1] or
    more of them and it differs from the stated by STATED[0]× or more; else the stated time. Only for a kind that names
    its script (kind_of()): a bare program's ('bash', 'python') runs are any work at all."""
    if not stated or not kind or os.path.splitext(kind.split()[0])[1].lower() not in SCRIPTS:
        return stated, ""
    rs = [r for r in (history() if records is None else records)
          if r.get("kind") == kind and r.get("stated", r.get("expect")) == round(stated)]
    e = expected(kind, rs, last=STATED[2], least=STATED[1])
    if e is None or max(e / stated, stated / e) < STATED[0]:
        return stated, ""
    return e, (f"states {span(stated)}, the median of its last {min(len(rs), STATED[2])} runs that stated it is "
               f"{span(e)}: the history's taken")


def late_end(j, e, now, records=None):
    """When a running job past its expected time `e` (s) is taken to end (#1019, for backfills() and schedule()): at its
    kind's longest run over its median (heavy.py --history's spread) times `e`, once that has passed at the time its
    watch ends it (HeavyJob.time_end), once that has passed too (or it is not watched) None: not known."""
    start = j.get("since") or j.get("t") or now
    rs = [r["wall"] for r in (history() if records is None else records)
          if r.get("kind") == j.get("kind") and r.get("rc") in (0, None) and not r.get("ended") and r.get("wall", 0) >= 60]
    ends = []
    if j.get("kind") and len(rs) >= 3:
        ends.append(start + e * max(rs) / statistics.median(rs))
    if j.get("watch"):
        ends.append(start + max(HeavyJob.LATE[1] * e, e + HeavyJob.LATE[2]))
    return next((t for t in ends if t > now), None)


class _BasicLimits(ctypes.Structure):  # (JOBOBJECT_BASIC_LIMIT_INFORMATION)
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", ctypes.c_ulong), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", ctypes.c_ulong),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", ctypes.c_ulong), ("SchedulingClass", ctypes.c_ulong)]


class _Limits(ctypes.Structure):  # (JOBOBJECT_EXTENDED_LIMIT_INFORMATION)
    _fields_ = [("basic", _BasicLimits), ("io", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t)]


class _Accounting(ctypes.Structure):  # (JOBOBJECT_BASIC_ACCOUNTING_INFORMATION: times in 100 ns)
    _fields_ = [("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                ("TotalPageFaultCount", ctypes.c_ulong), ("TotalProcesses", ctypes.c_ulong),
                ("ActiveProcesses", ctypes.c_ulong), ("TotalTerminatedProcesses", ctypes.c_ulong)]


_JOB = None  # (Windows: the Job Object this process runs in with everything it starts, contain(); a handle)
_K32 = None


def _k32():
    global _K32
    if _K32 is None:
        k = ctypes.WinDLL("kernel32", use_last_error=True)  # (its own: the types set here are not windll's for everyone)
        k.CreateJobObjectW.restype = ctypes.c_void_p
        k.GetCurrentProcess.restype = ctypes.c_void_p
        for f in (k.SetInformationJobObject, k.QueryInformationJobObject):
            f.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong] + (
                [ctypes.c_void_p] if f is k.QueryInformationJobObject else [])
        k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        _K32 = k
    return _K32


def contain():
    """Puts this process, and so everything it starts from now on, in a Job Object that ends them all when its last
    handle closes: at this process's end, however it comes (#815: a stopped wrapper left its command running). Windows
    only, once a process; None elsewhere or where the system refuses it, and end_tree() then walks the process table."""
    global _JOB
    if _JOB is not None or os.name != "nt":
        return _JOB
    k = _k32()
    h = k.CreateJobObjectW(None, None)  # (not inherited: only this process holds it, so its end closes the job)
    if not h:
        return None
    lim = _Limits()
    lim.basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not (k.SetInformationJobObject(h, 9, ctypes.byref(lim), ctypes.sizeof(lim))  # JobObjectExtendedLimitInformation
            and k.AssignProcessToJobObject(h, k.GetCurrentProcess())):
        k.CloseHandle(ctypes.c_void_p(h))
        return None
    _JOB = h
    return _JOB


def job_totals():
    """(CPU seconds of every process the job has held, ended ones too; the job's peak commit in GB) of contain()'s Job
    Object; None without one."""
    if _JOB is None:
        return None
    k, acc, lim = _k32(), _Accounting(), _Limits()
    if not (k.QueryInformationJobObject(_JOB, 1, ctypes.byref(acc), ctypes.sizeof(acc), None)
            and k.QueryInformationJobObject(_JOB, 9, ctypes.byref(lim), ctypes.sizeof(lim), None)):
        return None
    return (acc.TotalUserTime + acc.TotalKernelTime) / 1e7, lim.PeakJobMemoryUsed / 1e9


def descendants(pid, table=None):
    """The pids of everything `pid` started that still runs, parents before their children (a child older than its
    parent is not that process's: Windows keeps a dead parent's pid, which may be reused)."""
    table = processes() if table is None else table
    kids = {}
    for p, q in table.items():
        kids.setdefault(q, []).append(p)
    top = _process(pid)
    out, seen, todo = [], {pid}, [(pid, top[0] if top else 0)]
    while todo and len(seen) < 4096:
        p, made = todo.pop(0)
        for c in kids.get(p, ()):
            if c in seen:
                continue
            seen.add(c)
            if (u := _process(c)) and u[0] >= made:
                out.append(c)
                todo.append((c, u[0]))
    return out


def end_tree(code):
    """Ends this process and everything it started with exit code `code`: the Job Object at once where contain() made
    one, else each process found under this one in the process table (children last first), then this one."""
    if _JOB is not None:
        _k32().TerminateJobObject(_JOB, code)  # (this process is in it: it ends here too)
    else:
        for pid in reversed(descendants(os.getpid())):
            try:
                os.kill(pid, getattr(signal, "SIGKILL", signal.SIGTERM))  # (Windows: TerminateProcess)
            except OSError:
                pass
    os._exit(code)


class Stuck(SystemExit):
    """A wait ended: the job ahead does nothing (HeavyJob.IDLE). Exits with its message and code 1 when not caught."""


class HeavyJob:
    """with HeavyJob('frametime'): ... waits its turn among the machine's heavy jobs, then runs (#280).

    Two kinds (#728: count runs and builds may share the machine when memory allows, the rule of #516 stays for
    timings):
    - alone (no `share`): a timing, or a job of unknown size. It waits for every job queued before it and every job
      running, and every job queued after it waits for it: two side by side would spoil each other's times.
    - shared (`share={"gb": its peak memory, "cores": the cores it keeps busy}`): a count run or a build, which gives
      the same result beside another job, only later. It waits for the alone jobs queued before it or running and for
      the shared ones queued before it; then it runs beside the shared jobs running while its cores fit beside theirs
      and its memory fits in what is free, less what they declared and do not hold yet, less KEEP. With no other job
      running it starts whatever the memory. `room()` says what it may take, `claim()` what it then takes.
    A ticket in LOCKS says what waits or runs, where, since when and its share; tools/board.py shows the queue. A
    ticket without a share (an older checkout's too) is a job alone. A job that runs as a step in another's turn (HELD,
    or an ancestor holds a ticket) names that job in its ticket's "in", and the queue counts it as that job's (turns(),
    #844): a step of a shared chain does not make it a job alone. TRAM_HEAVY_NOWAIT=1 runs a job at once beside the
    others (it still shows in the queue). A job that waits IDLE s behind a running one whose processes use no CPU
    ends with an error (Stuck) instead of waiting for good (#585: a night lost behind a job waiting for its own
    child).

    A job in its own turn (not a step in another's) watches itself from the start of its run, so that one
    misbehaving process does not hold up the queue (#815). Every EVERY s it reads its process tree
    and the machine (verdict() has the rules: time against its expected time, memory against its share, idle,
    orphaned); a warning goes on its ticket and once to `out`, a breach ends it with one line saying what, how long
    and how much, and everything it started ends with it (contain(), end_tree(), exit ENDED). A request from
    `heavy.py --stop PID` ends it the same way. TRAM_HEAVY_NOLIMIT=1 (limits=False) keeps the warnings and ends
    nothing. Its end, with its time, CPU and peak memory, goes into history(), from which expected() gives the next
    run of the same kind its time."""
    POLL = 5.0
    # (a wait is said once, and again when the jobs ahead change or its estimated start moves SLIP s; NAMES jobs ahead
    # named at most. Before #1019 every 300 s: on 2026-12-03 `dtm 9` printed 32 nearly equal lines of 300+ characters
    # in 161 min)
    SLIP, NAMES = 600.0, 3
    KEEP = 8.0  # (GB left free beside shared jobs: city_terrain.py stops itself under 6, ground_mesh.py under 4)
    IDLE, IDLE_CPU, LOOK = 600.0, 2.0, 60.0  # (a job ahead does nothing: under IDLE_CPU s of CPU in IDLE s, read every LOOK s)
    CORES = os.cpu_count() or 2
    FREE = staticmethod(_free_gb)  # (the machine's free memory in GB, None if unknown: a test's own)
    WATCH = True  # (a job in its own turn watches itself; a test's own may not)
    EVERY, TICK = 60.0, 5.0  # (its tree read every EVERY s; a stop request looked for every TICK s)
    LATE = (2.0, 4.0, 1800.0)  # (warns past 2× its expected time; ends past 4× and at least 30 min over it…)
    # (…calibrated on the history of 2026-11-22 to 12-02, #815: of 831 runs with an expected time the median ran 0.87×
    # it, 99 % under 2.1×, 4 over 4×, and one of those 30 min over, a run its owner had already killed (rc 143). The
    # slowest that ended well: 2.9× (a rebuild, 141 min against 50) and 3.4× (a suite, 48 against 14))
    TIME_ENDS = True
    OVER = (1.25, 2.0)  # (warns over 1.25× its declared memory; ends over 2×, or over 1× with the machine short)
    TWICE = 2  # (a memory breach ends the job when seen at this many looks in a row: not a moment's peak)
    RECORD = 60.0  # (a run this long or longer goes into the history; shorter ones only when their watch ended them)
    # (a shared job goes before the alone jobs waiting ahead of it when BACKFILL× its expected time ends before the jobs
    # running now are expected to: the alone ones could not start sooner. On 2026-11-23 three shared jobs of 3-6 min
    # waited an hour behind two test_all runs that themselves waited for a shared ground_place run, #829)
    BACKFILL = 1.5
    DAY_MAX = DAY_MAX  # (a test's own)
    STALL = 120.0  # (s with jobs waiting and none running before the waiting ones take first come first served, #854)

    def __init__(self, what, wait=None, out=None, share=None, expect=None, kind=None, limits=None, day=None):
        self.path = os.path.join(LOCKS, f"{os.getpid()}.lock")
        self.what = what
        self.share = None if share is None else {"gb": float(share.get("gb", 0)), "cores": int(share.get("cores", 1))}
        parent = os.environ.get(HELD, "")
        self.nested = parent.isdigit() and int(parent) != os.getpid() and alive(int(parent))
        self.within = int(parent) if self.nested else None  # (the job whose turn it runs in: its ticket's "in", #844)
        self.wait = (os.environ.get("TRAM_HEAVY_NOWAIT") != "1" and not self.nested) if wait is None else wait
        self.out = out or sys.stderr
        self.t = None
        self.state, self.since = None, None
        self.why = ""  # (what a shared job waits for beside the jobs running: "memory …", "cores …")
        self.held = None  # (HELD as __enter__ found it, put back by __exit__: a nested job's end must not end its parent's turn)
        self.kind = kind or kind_of(sys.argv)
        self.expect_s = expect  # (s; None: from the history when the run starts)
        self.stated = expect  # (s: the time its tool or owner stated, which the history may overrule: stated_or_history)
        self.limits = os.environ.get(NOLIMIT) != "1" if limits is None else limits
        self.day = os.environ.get(DAY) == "1" if day is None else day  # (may run long by day: the maintainer's word, #851)
        self.parked = ""  # (why it waits for the night, "" when it does not)
        self.freed = None  # (the start of the night that first let it go: rank())
        self.still, self.told_still = None, False  # (since when nothing ran while it waited; said once, #854)
        self._said = None  # (the wait last said: (the jobs ahead, its estimated start or None), wait_line())
        self.own = False  # (holds a turn of its own: watched, recorded)
        self.warn, self.gb, self.peak, self.cpu = "", None, 0.0, 0.0
        self.mark, self.over = None, 0  # (idle: (when, CPU) when the CPU last moved; memory: looks in a row over)
        self.parent, self.parent_made = None, None
        me = _process(os.getpid())
        self.made = me[0] if me else None  # (when this process started: its pid may be another's after it, queue())
        self.ended, self.rc = None, None
        self.lock = threading.RLock()  # (the ticket is written by the job and by its watch)
        self.done = threading.Event()
        self.thread = None

    def _write(self, state):
        with self.lock:
            if state != self.state:
                self.state, self.since = state, time.time()
            tmp = f"{self.path}.{state}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                # (held for the night, its ticket says it was queued at the night's start: a checkout from before #851
                # orders by it, and so does not wait for it; its own place comes back when it is let go)
                json.dump({"what": self.what, "root": ROOT, "pid": os.getpid(),
                           "t": night_starts() if self.parked else self.t, "state": state,
                           "since": self.since, "share": self.share, "kind": self.kind, "expect": self.expect_s,
                           "warn": self.warn, "gb": self.gb, "watch": bool(self.thread) and self.limits,
                           "stops": bool(self.thread) or state == "waiting", "in": self.within, "held": bool(self.parked), "queue": QUEUE,
                           "freed": self.freed, "made": self.made, "day": self.day}, f)
                # (watch: it ends itself; stops: heavy.py --stop reaches it; in: the job whose turn it runs in, #844)
            for wait in (0.05, 0.2, 0.5, 1, 2, 0):  # (Windows refuses while a queue() in another process reads the
                try:                                # ticket; measured 2026-11-06: a check run died at its turn, #282)
                    os.replace(tmp, self.path)
                    return
                except PermissionError:
                    if not wait:
                        raise
                    time.sleep(wait)

    def expect(self, secs):
        """A job says how long it expects to run, once it has sized itself (headless.py: its batches' times)."""
        self.stated = float(secs) if secs else None
        self._take_stated()
        if self.state:
            self._write(self.state)

    def _take_stated(self, records=None):
        """The expected time from the stated one, or from the history where that contradicts it (stated_or_history),
        said in one line."""
        self.expect_s, note = stated_or_history(self.kind, self.stated, records)
        if note:
            say(self.out, f"heavy jobs: {self.what} {note}")

    def ended_line(self, rc, now=None):
        """'done in 90 min (expected 95), exit 0, peak 11 GB, CPU 140 min' (#1019): the run as its record keeps it."""
        now = time.time() if now is None else now
        totals = job_totals()
        cpu = totals[0] if totals else self.cpu
        return (f"done in {span(now - (self.since or self.t or now))}"
                + (f" (expected {span(self.expect_s)})" if self.expect_s else "") + f", exit {rc}"
                + (f", peak {self.peak:.0f} GB" if self.peak >= 10 else f", peak {self.peak:.1f} GB" if self.peak else "")
                + (f", CPU {span(cpu)}" if cpu else ""))

    def verdict(self, now, cpu, gb, free, orphan):
        """(warnings, why the job ends or None) at `now`, from its tree's CPU seconds and GB, the machine's free GB
        (None: unknown) and whether the process that started it is gone. Moves the idle mark and the memory count.

        | rule   | warns                         | ends                                                          |
        | time   | past LATE[0]× expected        | past LATE[1]× and LATE[2] s over it (TIME_ENDS)               |
        | memory | over OVER[0]× its share's GB  | over OVER[1]×, or over 1× under KEEP / 2 free (TWICE in a row) |
        |        | alone: under KEEP free        | alone: under KEEP / 2 free (TWICE in a row)                   |
        | idle   | -                             | under IDLE_CPU s of CPU in IDLE s                             |
        | orphan | -                             | the process that started it is gone                           |
        Without limits the warnings stay and nothing ends."""
        warns, ends, run = [], [], now - self.since
        if self.expect_s:
            x = run / self.expect_s
            if x > self.LATE[0]:
                # (the warning says when the job will be stopped, so that its owner and those waiting know: the
                # maintainer agreed to the time rule on that condition, #815)
                warns.append((f"LATE ×{x:.0f}" if x >= 10 else f"LATE ×{x:.1f}")
                             + (f", stopped at {self.time_end() / 60:.0f} min" if self.TIME_ENDS and self.limits else ""))
                if self.TIME_ENDS and x > self.LATE[1] and run - self.expect_s >= self.LATE[2]:
                    ends.append(f"time: running {run / 60:.0f} min, expected {self.expect_s / 60:.0f}")
        mine = self.share["gb"] if self.share else 0.0
        short = free is not None and free < self.KEEP / 2
        breach = None
        if mine:
            if gb > self.OVER[0] * mine:
                warns.append(f"{gb:.0f} of {mine:.0f} GB" + (f", stopped over {self.OVER[1] * mine:.0f} GB" if self.limits else ""))
            if gb > self.OVER[1] * mine or (short and gb > mine):
                breach = (f"memory: {gb:.1f} GB held, {mine:.0f} declared"
                          + (f", {free:.1f} GB left free on the machine" if short else ""))
        elif not self.share and free is not None and free < self.KEEP:
            warns.append(f"{free:.0f} GB free" + (f", stopped under {self.KEEP / 2:.0f} GB free" if self.limits else ""))
            if short:
                breach = f"memory: {free:.1f} GB left free on the machine, {gb:.1f} GB held by this job, which runs alone"
        self.over = self.over + 1 if breach else 0
        if breach and self.over >= self.TWICE:
            ends.append(breach)
        m = self.mark
        if m is None or cpu - m[1] >= self.IDLE_CPU or cpu < m[1]:
            self.mark = (now, cpu)  # (a fall: a child ended and took its CPU from the sum)
        elif now - m[0] >= self.IDLE:
            ends.append(f"idle: {cpu - m[1]:.1f} s of CPU in {(now - m[0]) / 60:.0f} min")
        if orphan:
            ends.append(f"orphan: the process that started it (pid {self.parent}) is gone")
        return warns, (ends[0] if ends and self.limits else None)

    def time_end(self):
        """The running time in s at which the time rule stops the job: past LATE[1]× its expected time and LATE[2] s
        over it."""
        return max(self.LATE[1] * self.expect_s, self.expect_s + self.LATE[2])

    def _orphan(self):
        """Whether the process that started this one is gone (Windows keeps its pid as this one's parent: the pid
        no longer runs, or another process took it; an ended process whose handle another holds still reads)."""
        if os.name != "nt":
            return os.getppid() != self.parent
        if self.parent_made is None:
            return False  # (not readable at the start: not watched)
        p = _process(self.parent)
        return p is None or p[0] != self.parent_made or not alive(self.parent)

    def stop_path(self, pid=None):
        return os.path.join(LOCKS, f"{pid or os.getpid()}.stop")

    def _kept(self, always=False):
        """Writes the running job's ticket again where it is gone (another's look took it for a dead job's of the same
        pid, #735), or `always`; never once the job has ended, whose ticket goes."""
        with self.lock:
            if not self.done.is_set() and not self.ended and (always or not os.path.exists(self.path)):
                self._write("running")

    def _watch(self):
        last, told = time.time(), set()
        while not self.done.wait(self.TICK):
            now = time.time()
            self._kept()
            if os.path.exists(self.stop_path()):
                self._end("stopped on request (heavy.py --stop)", hint=False)
            if now - last < self.EVERY:
                continue
            last = now
            u = usage(os.getpid())
            if u is None:
                continue
            self.cpu, self.gb = max(self.cpu, u[0]), round(u[1], 2)
            self.peak = max(self.peak, u[1])
            warns, why = self.verdict(now, u[0], u[1], self.FREE(), self._orphan())
            if why:
                self._end(why)
            kinds = {"time" if w.startswith("LATE") else "memory" for w in warns}
            if kinds - told:  # (said once a rule: the owner reads it with the job's output)
                told |= kinds
                ran = f"running {(now - self.since) / 60:.0f} min"
                exp = f", expected {self.expect_s / 60:.0f}" if self.expect_s else ""
                mine = f", declared {self.share['gb']:.0f} GB" if self.share else ""
                say(self.out, f"heavy jobs: {self.what} warns: {'; '.join(warns)} ({ran}{exp}{mine})"
                    + (". It will be stopped automatically as said, with everything it started, unless it ends first"
                       if self.limits and any("stopped" in w for w in warns) else ""))
            self.warn = "; ".join(warns)
            self._kept(always=True)  # (the board reads its warning and memory from the ticket)

    def _end(self, why, hint=True):
        """Ends the job and all it started: one line on `out`, its record, its ticket gone, exit ENDED."""
        with self.lock:
            if self.ended or self.done.is_set():
                return
            self.ended = why
        now = time.time()
        say(self.out, f"heavy jobs: {self.what} ended by its watch after {(now - self.since) / 60:.0f} min: {why}. It "
            f"and everything it started are stopped (exit {ENDED})"
            + ("; TRAM_HEAVY_NOLIMIT=1 or heavy.py --no-limit lets a job run past its limits." if hint else "."))
        self._close(now)
        end_tree(ENDED)

    def _close(self, now):
        """The job's record in the history (a run of RECORD s or more, or one its watch ended), its files gone."""
        totals = job_totals()
        wall = now - self.since
        if self.ended or wall >= self.RECORD:
            try:
                _append({"kind": self.kind, "what": self.what, "root": ROOT, "pid": os.getpid(), "t": round(self.since, 1),
                         "wall": round(wall, 1), "cpu": round(totals[0] if totals else self.cpu, 1),
                         "gb": round(self.peak, 2), "commit": round(totals[1], 2) if totals else None,
                         "expect": self.expect_s and round(self.expect_s), "stated": self.stated and round(self.stated),
                         "rc": self.rc, "ended": self.ended})
            except OSError:
                pass  # (a record lost is a run the expected time does not know)
        for p in (self.path, self.stop_path()):
            try:
                os.remove(p)
            except OSError:
                pass

    def room(self, jobs=None):
        """What a shared job may take beside the shared jobs running now: {"gb", "cores"}. The free memory less KEEP
        and less what each of them declared and does not hold yet; the machine's cores less theirs."""
        jobs = queued_turns() if jobs is None else jobs
        free, table = self.FREE(), None
        gb, cores = (1e9 if free is None else free) - self.KEEP, self.CORES
        for j in jobs:
            if own_turn(j) or j["state"] != "running" or not j.get("share"):
                continue  # (a step's room is in its parent's turn: its parent's share is its own)
            table = processes() if table is None else table
            used = usage(j["pid"], table)
            gb -= max(0.0, j["share"]["gb"] - (used[1] if used else 0.0))
            cores -= j["share"]["cores"]
        return {"gb": gb, "cores": cores}

    def claim(self, gb=None, cores=None):
        """A shared job says what it takes, once it has sized itself (headless.py: its pages)."""
        if self.share is None:
            return
        self.share = {"gb": self.share["gb"] if gb is None else float(gb),
                      "cores": self.share["cores"] if cores is None else int(cores)}
        if self.state:
            self._write(self.state)

    def night_hold(self, now=None, records=None):
        """Why this job waits for the night, or "" (#851): by day (outside NIGHT) a job expected to run over DAY_MAX, or
        whose time is not known, unless it has the maintainer's word (day) or is of a kind that runs by day (DAY_KINDS)."""
        now = time.time() if now is None else now
        if self.day or night(now) or day_kind(self.kind):
            return ""
        e = self.expect_s or expected(self.kind, records, least=1)
        if e is None:
            return "its time is not known (heavy.py --expect, or --day on the user's word)"
        if e > self.DAY_MAX:
            return f"expected {e / 60:.0f} min, over {self.DAY_MAX / 60:.0f} by day (--day on the user's word)"
        return ""

    def ahead(self):
        """The jobs this one waits for. Alone: every ticket before it, and any job running now. Shared: the alone jobs
        among those and the shared ones queued before it, but when it backfills (backfills()) the waiting alone ones and
        the shared ones queued behind the first of those;
        with none, the shared jobs running while its cores or its memory do not fit beside them (self.why says which)."""
        now, records = time.time(), history()
        jobs = queued_turns()  # (a step in another job's turn is that job's, #844)
        others = [j for j in jobs if not own_turn(j) and not j.get("held")]  # (held for the night: ahead of none, #851)
        # (this job's own ticket among them: each job orders the same set by the same rule, #856, #735)
        mine = {"t": self.t, "pid": os.getpid(), "expect": self.expect_s, "kind": self.kind, "freed": self.freed,
                "state": "waiting", "queue": QUEUE}
        key = turn_key([*others, mine], now, records)
        me = key(mine)
        self.why = ""
        # (nothing runs and this job still waits: from STALL s on it waits only for the jobs queued before it by their
        # time, the order every version of the queue keeps. A checkout's queue of another version orders otherwise, and
        # the two would wait for each other for good: on 2026-11-25 three jobs did so for hours, #854)
        if any(j["state"] == "running" for j in others):
            self.still = None
        else:
            self.still = self.still or now
            if now - self.still >= self.STALL:
                if not self.told_still:
                    self.told_still = True
                    say(self.out, f"heavy jobs: {self.what}: nothing has run for {self.STALL / 60:.0f} min with jobs "
                        f"waiting; first come first served until one runs (#854)")
                return [j for j in others if (j["t"], j["pid"]) < (self.t, os.getpid())]

        def first(j):  # (a running job counts below; the waiting ones by key)
            return j["state"] == "waiting" and key(j) < me
        if not self.share:
            return [j for j in others if first(j) or j["state"] == "running"]
        turn = [j for j in others if (first(j) or j["state"] == "running") and (not j.get("share") or j["state"] == "waiting")]
        beside = [j for j in others if j["state"] == "running"]
        alone = [key(j) for j in turn if not j.get("share") and j["state"] == "waiting"]
        if alone and backfills(self.expect_s or expected(self.kind, least=1), beside, self.BACKFILL):
            # (the waiting alone jobs, and the shared ones queued behind the first of them: none of those starts
            # before the jobs running now end, and this one ends sooner)
            turn = [j for j in turn if j["state"] == "running" or (j.get("share") and key(j) < min(alone))]
        if turn or not beside:
            return turn
        room = self.room(jobs)
        if room["cores"] < self.share["cores"]:
            self.why = f"cores ({max(0, room['cores'])} of {self.CORES} free, {self.share['cores']} needed)"
        elif room["gb"] < self.share["gb"]:
            self.why = f"memory ({max(0.0, room['gb']):.0f} GB free to share, {self.share['gb']:.0f} needed)"
        return beside if self.why else []

    def _takes(self):
        """Says on its ticket that this waiting job runs, then looks once more: True when it may. Where a job it may not
        run beside says the same, both read the queue as nobody's and wrote (one before, one after a ticket that changes
        the order went: an older version's last one, turn_key()). Each writes before it looks, so at least one sees the
        other; whoever does waits again, and on the same tickets one of them is first (#735). A checkout from before
        this does not look twice: this one then gives way to it when it wrote first."""
        since = self.since
        self._write("running")
        if not any(j["state"] == "running" and not (self.share and j.get("share")) for j in queued_turns() if not own_turn(j)):
            return True
        with self.lock:
            self.state, self.since = "waiting", since
            self._write("waiting")
        return False

    def _key(self, ahead):
        """What a wait is said again for: the first job it waits for, and what a shared job waits for beside them. The
        jobs behind the first come and go (on 2026-12-03 23:38-23:42 a session's short jobs, one after another, changed
        the set four times in 4 min, the estimate the same): what they change shows in the estimate."""
        return (ahead[0]["pid"] if ahead else None), self.why[:5]

    def start_estimate(self, now=None):
        """When this waiting job is estimated to start (epoch s, None: not known): schedule()'s, as the board shows it."""
        jobs = queue()
        mine = [j for j in schedule(jobs, now, free=self.FREE(), parents=ticket_parents(jobs)) if j["pid"] == os.getpid()]
        return mine[0]["start"] if mine else None

    def wait_line(self, ahead, start, now):
        """The line that says whom this job waits for, or None when it was said (#1019: once, not every 5 min). Said
        again when the first job it waits for changes, what a shared job waits for beside them changes (_key), or the
        estimated start moves SLIP s or more. At most NAMES jobs are named; then 'and N more'."""
        key = self._key(ahead)
        # (not known, or the estimate says now: the jobs ahead are due, which is no news)
        soon = start is None or start <= now + self.POLL
        if self._said and self._said[0] == key and (
                soon or (self._said[1] is not None and abs(start - self._said[1]) < self.SLIP)):
            return None
        self._said = (key, None if soon else start)
        names = "; ".join(describe(j, now) for j in ahead[:self.NAMES])
        more = len(ahead) - self.NAMES
        return (f"heavy jobs: {self.what} waits for {self.why + ' beside ' if self.why else ''}{names}"
                + (f" and {more} more" if more > 0 else "")
                + (f"; starts ~{time.strftime('%H:%M', time.localtime(start))}" if start and not soon
                   else "; starts when they end" if start else "; its start is not known"))

    def _idle(self, ahead, marks, now):
        """The running job ahead that does nothing, as (job, its CPU seconds since, the seconds watched), or None.
        marks: {pid: (when, CPU)} of each job when first seen or when its CPU last moved (or fell: a child ended).
        A job that watches itself ends itself after IDLE s (#815): it is given twice that before this wait ends."""
        table = processes()
        for j in ahead:
            if j["state"] != "running" or not (u := usage(j["pid"], table, skip=(os.getpid(),))):
                continue
            at = marks.get(j["pid"])
            if at is None or u[0] - at[1] >= self.IDLE_CPU or u[0] < at[1]:
                marks[j["pid"]] = (now, u[0])
            elif now - at[0] >= self.IDLE * (2 if j.get("watch") else 1):
                return j, u[0] - at[1], now - at[0]
        return None

    def __enter__(self):
        os.makedirs(LOCKS, exist_ok=True)
        self.t = time.time()
        self.own = not self.nested
        if self.wait and (up := set(ancestors())) and (theirs := [j for j in queue() if j["pid"] in up]):
            say(self.out, f"heavy jobs: {self.what} runs in the turn of {describe(theirs[0])}, a process that started it")
            self.wait, self.own, self.within = False, False, theirs[0]["pid"]
        self._take_stated()
        self._write("waiting" if self.wait else "running")
        marks, looked, start, guessed = {}, 0.0, None, None
        while self.wait:
            now = time.time()
            if os.path.exists(self.stop_path()):  # (its watch reads it once it runs; till then its wait, #1172)
                for p in (self.path, self.stop_path()):
                    try:
                        os.remove(p)
                    except OSError:
                        pass
                say(self.out, f"heavy jobs: {self.what} ended on request (heavy.py --stop) after waiting "
                              f"{span(now - self.t)} for its turn; nothing of it ran (exit {ENDED})")
                raise SystemExit(ENDED)
            if parked := self.night_hold(now):
                if parked != self.parked:
                    say(self.out, f"heavy jobs: {self.what} waits for the night ({NIGHT[0]}:00): {parked}")
                    self.parked = parked
                    self._write("waiting")
                time.sleep(self.POLL)
                continue
            if self.parked:
                self.parked, self.freed = "", self.freed or night_since(now)  # (the first night: a second does not start again)
                self._write("waiting")
                self._said = None
            if not os.path.exists(self.path):  # (removed for a dead job's of the same pid between a look and its end, #735)
                self._write("waiting")
            if not (ahead := self.ahead()):
                if self._takes():
                    break
                time.sleep(self.POLL)
                continue
            if guessed is None or now - guessed >= self.LOOK or self._key(ahead) != (self._said or (None,))[0]:
                start, guessed = self.start_estimate(now), now  # (the board's estimate, #826)
            if line := self.wait_line(ahead, start, now):
                say(self.out, line)
            if now - looked >= self.LOOK:
                looked = now
                if idle := self._idle(ahead, marks, now):
                    j, cpu, secs = idle
                    try:
                        os.remove(self.path)
                    except OSError:
                        pass
                    raise Stuck(f"{time.strftime('%H:%M')} heavy jobs: {self.what} ends its wait after "
                                f"{span(now - self.t)}: {describe(j, now)} (pid {j['pid']}) and what it started used "
                                f"{cpu:.1f} s of CPU in {span(secs)}. It does nothing: look at it, end it, and start "
                                f"this job again.")
            time.sleep(self.POLL)
        if self.wait and self._said:
            say(self.out, f"heavy jobs: {self.what} starts after {span(time.time() - self.t)}")
        if self.own and self.WATCH:
            self.parent = os.getppid()
            p = _process(self.parent) if os.name == "nt" else None
            self.parent_made = p[0] if p else None
            if self.expect_s is None:
                self.expect_s = expected(self.kind)
            contain()
            self.thread = threading.Thread(target=self._watch, name="heavy-job watch", daemon=True)
        self._write("running")
        if self.thread:
            self.thread.start()
        self.held = os.environ.get(HELD)
        os.environ[HELD] = str(os.getpid())
        return self

    def __exit__(self, *exc):
        """exc: a with statement's (type, value, traceback), or none from atexit (heavy.turn) or a direct call."""
        if os.environ.get(HELD) == str(os.getpid()):
            if self.held is None:
                del os.environ[HELD]
            else:
                os.environ[HELD] = self.held
        with self.lock:
            self.done.set()
        if self.rc is None and exc:
            e = exc[1]
            self.rc = 0 if exc[0] is None else (e.code if isinstance(e, SystemExit) and isinstance(e.code, int)
                                                 else 0 if isinstance(e, SystemExit) and e.code is None else 1)
        if self.own and self.since and self.state == "running":
            self._close(time.time())
        else:
            try:
                os.remove(self.path)
            except OSError:
                pass


def drop(p, text):
    """Removes ticket `p`, read as `text` and found a dead job's, unless it reads otherwise by now: a new job on the same
    pid may have written its own there since (#735)."""
    try:
        if ticket_text(p) == text:
            os.remove(p)
            return True
    except OSError:
        pass
    return False


def ticket_text(p):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None  # (gone, or not this user's to read)


def queue():
    """The machine's heavy jobs, first come first: dicts with what, root, pid, t (queued at), state
    (waiting / running), since and share (None or absent: a job alone). Tickets of dead processes are removed, and those
    whose pid is another process's now (its start is not the ticket's `made`: #735); a
    lock in the older format ("what root" text) counts as running since its file's time."""
    out = []
    if not os.path.isdir(LOCKS):
        return out
    for n in os.listdir(LOCKS):
        p = os.path.join(LOCKS, n)
        if not n.endswith((".lock", ".stop")):
            continue
        try:
            pid = int(n.split(".")[0])
        except ValueError:
            continue
        if n.endswith(".stop"):  # (a stop request, heavy.py --stop: dropped once its job is gone)
            if not alive(pid):
                try:
                    os.remove(p)
                except OSError:
                    pass
            continue
        text = ticket_text(p)  # (read before its process is looked at: drop() compares)
        if not alive(pid):
            drop(p, text)
            continue
        if text is None:
            continue  # (removed while being read: that job just ended)
        try:
            mtime = os.path.getmtime(p)
        except OSError:
            continue
        try:
            j = json.loads(text)
            if j.get("made") and (now := _process(pid)) and now[0] != j["made"]:
                if drop(p, text):
                    try:
                        os.remove(p[:-len(".lock")] + ".stop")
                    except OSError:
                        pass
                continue
        except ValueError:
            what, _, root = text.partition(" ")
            j = {"what": what, "root": root, "pid": pid, "t": mtime, "state": "running", "since": mtime}
        out.append(j)
    return sorted(out, key=lambda j: (j["t"] or 0, j["pid"]))


def turns(jobs, parents=None):
    """queue()'s jobs as the turns they hold (#844): a step that runs in another job's turn (its ticket's "in", a tool
    that takes its own turn started by a chain) is that job's, not a job of its own. It is folded into the job at the
    top of its "in"s, listed in its "steps" ({pid, what}); a shared job's share becomes the larger of its own and its
    steps' (a step that declares none, a job alone run as a step, adds nothing: the chain's share stands for it). A
    step whose parent's ticket is gone stands as a job of its own. The order is queue()'s. parents: {pid: its
    parent's pid} for tickets that name none, an older checkout's steps (ticket_parents()).

    (2026-11-24: #800's chain queued shared at 6 GB and 12 cores; each street_profile step inside it wrote a ticket
    without a share, a job alone running, and #843's three ground places, shared at 3.5 GB and a core, waited 22 min
    beside it with room free.)"""
    by = {j["pid"]: j for j in jobs}

    def up(j):
        return j.get("in") or (parents or {}).get(j["pid"])

    def top(j):
        seen = {j["pid"]}
        while up(j) in by and up(j) not in seen:
            j = by[up(j)]
            seen.add(j["pid"])
        return j
    out = {}
    for j in jobs:
        if top(j) is j:
            out[j["pid"]] = dict(j, steps=[])
    for j in jobs:
        t = top(j)
        if t is j:
            continue
        o = out[t["pid"]]
        o["steps"] = o["steps"] + [{"pid": j["pid"], "what": j["what"]}]
        s, p = j.get("share"), o.get("share")
        if s and p:
            o["share"] = {"gb": max(p["gb"], s["gb"]), "cores": max(p["cores"], s["cores"])}
    return [out[j["pid"]] for j in jobs if j["pid"] in out]


def ticket_parents(jobs, table=None, made=None):
    """{pid: the pid of the ticket's job it runs in} for the running tickets without an "in": a step from a checkout
    older than #844, found in the process table as a descendant of another ticket's process. A newer ticket always
    says ("in" None: a turn of its own, though a ticket's process may have started it before its own turn). The parent
    counts only when it started before the step: Windows keeps a dead parent's pid, which a later process may take.
    table: processes()'; made: pid -> when it started (_process's), for tests."""
    held = {j["pid"] for j in jobs}
    table = processes() if table is None else table
    made = made or (lambda pid: (p := _process(pid)) and p[0])
    out = {}
    for j in jobs:
        if "in" in j or j["state"] != "running":
            continue
        q, seen = table.get(j["pid"]), {j["pid"]}
        while q and q not in seen and len(seen) < 64:
            seen.add(q)
            if q in held:
                a, b = made(q), made(j["pid"])
                if a and b and a <= b:
                    out[j["pid"]] = q
                break
            q = table.get(q)
    return out


def queued_turns():
    """The machine's heavy jobs now as the turns they hold: turns() of queue(), with older checkouts' steps found in
    the process table (ticket_parents())."""
    jobs = queue()
    return turns(jobs, ticket_parents(jobs))


def own_turn(j):
    """Whether turns()'s job j is this process's turn: its own ticket, or the job whose turn it runs in as a step."""
    me = os.getpid()
    return j["pid"] == me or any(s["pid"] == me for s in j.get("steps") or ())


def describe(j, now=None):
    """'frametime in transport-game-268, running 12 min'; a shared job: '…, running 12 min (shared: 16 GB, 8 cores)';
    one that knows its time and has a warning (#815): '…, running 100 min, expected 5 (shared: 6 GB, 4 cores): LATE
    ×20; 17 of 6 GB'; a turn with steps running in it (turns()): '…, its step street_profile running'"""
    mins = max(0.0, ((now or time.time()) - j["since"]) / 60)  # (a ticket written after `now` was read: "-0 min")
    s = j.get("share")
    steps = [st["what"] for st in j.get("steps") or ()]
    return (f"{j['what']} in {os.path.basename(os.path.normpath(j['root']))}, {j['state']} {mins:.0f} min"
            + (f", expected {j['expect'] / 60:.0f}" if j.get("expect") and j["state"] == "running" else "")
            + (f" (shared: {s['gb']:.0f} GB, {s['cores']} core{'s' * (s['cores'] != 1)})" if s else "")
            + (f", its step{'s' * (len(steps) > 1)} {', '.join(steps)} running" if steps else "")
            + (", held for the night" if j.get("held") else "")
            + (", its queue code is older (merge main)" if queue_version(j) < QUEUE else "")
            + (f": {j['warn']}" if j.get("warn") else ""))


def backfills(mine, running, margin=HeavyJob.BACKFILL, now=None, records=None):
    """Whether a shared job of `mine` s expected goes before the alone jobs waiting ahead of it: margin × mine ends
    before every job `running` (queue() dicts) is expected to end, as an alone job needs. A running job past its time is
    taken to end at late_end() (#1019: before, at no time, and so a 12 min job waited 106 min behind two suites that ran
    over). Nothing running (the alone job starts now), its own time or a running job's end not known: no."""
    if not mine or not running:
        return False
    now = time.time() if now is None else now
    records = history() if records is None else records
    ends = []
    for j in running:
        e = j.get("expect") or (expected(j.get("kind"), records, least=1) if j.get("kind") else None)
        if not e:
            return False
        end = (j.get("since") or j.get("t") or now) + e
        if end <= now and (end := late_end(j, e, now, records)) is None:
            return False
        ends.append(end)
    return now + margin * mine <= max(ends)


def schedule(jobs, now=None, records=None, free=None, cores=None, keep=None, parents=None):
    """The queue's expected times and estimated starts and finishes (#826), as queue()'s dicts (in its order) with
    expect (s or None), expectFrom ("ticket", "history" or None), start and finish (epoch s; None: not known) and late
    (a running job past its expected time: its finish is late_end()'s, else now).

    A job's expected time is its ticket's (the job stated it, or its run took it from the history), else the history's
    median of its kind over its runs to their end (expected() with a single run enough: an estimate, not a watch's
    limit). The jobs start as HeavyJob.ahead() lets them, in queue order: a job alone once nothing runs; a shared one
    once no job alone runs and its cores and GB fit beside the shared ones running, or before the alone jobs placed
    ahead of it when BACKFILL× its time ends before the jobs running now end (backfills()). The memory to share is the free
    memory now (`free` GB, None: unknown, no limit) plus what the running jobs hold now (their tickets' gb), less KEEP;
    a running shared job takes the larger of its share and its hold. A job after one with no known end has none.
    Steps in another job's turn are that job's (turns(); parents: ticket_parents()'s): they are left out of the list."""
    jobs = turns(jobs, parents)
    now = time.time() if now is None else now
    records = history() if records is None else records
    cores = HeavyJob.CORES if cores is None else cores
    keep = HeavyJob.KEEP if keep is None else keep
    inf = float("inf")
    run = [j for j in jobs if j["state"] == "running"]
    room = (inf if free is None else free + sum(j.get("gb") or 0.0 for j in run)) - keep
    out, ivals = [], []  # (ivals: [start, end, its share or None (alone), GB it takes])

    def est(j):
        if j.get("expect"):
            return float(j["expect"]), "ticket"
        e = expected(j.get("kind"), records, least=1) if j.get("kind") else None
        return e, "history" if e else None

    def fits(j, t):
        on = [iv for iv in ivals if iv[0] <= t < iv[1]]
        if not j.get("share"):
            return not on
        if any(iv[2] is None for iv in on):
            return False
        return not on or (sum(iv[2]["cores"] for iv in on) + j["share"]["cores"] <= cores
                          and sum(iv[3] for iv in on) + j["share"]["gb"] <= room)

    for j in run:
        e, src = est(j)
        start = j.get("since") or j.get("t") or now
        end = start + e if e else inf
        late = end < now
        if late:  # (#1019: at its kind's spread or its watch's end, as backfills() takes it; neither known: now)
            end = late_end(j, e, now, records) or now
        s = j.get("share")
        ivals.append([start, end, s, max(s["gb"], j.get("gb") or 0.0) if s else 0.0])
        out.append({**j, "expect": e, "expectFrom": src, "start": start, "finish": None if end == inf else max(end, now),
                    "late": late})
    # (after: the latest start placed so far, none starts before it in its turn; bf: the latest start of a shared job
    # before the first alone one waiting, or of one that went before it: a backfilling job starts no sooner)
    after = bf = now
    alone = False
    backfill = bool(run) and all(est(j)[0] for j in run) and max(iv[1] for iv in ivals)
    # (the waiting ones as HeavyJob.ahead() takes them: by rank(), the ones held for the night last and from its start)
    key = turn_key([j for j in jobs if not j.get("held")], now, records)  # (as HeavyJob.ahead() takes them, #856)
    for j in sorted((j for j in jobs if j["state"] != "running"), key=lambda j: (bool(j.get("held")), key(j))):
        e, src = est(j)
        frm = max(after, night_starts(now)) if j.get("held") else after
        if j.get("share") and alone and e and backfill and bf + HeavyJob.BACKFILL * e <= backfill:
            frm = bf  # (ends before the jobs running now: the ones ahead behind an alone job could not start sooner)
        start = next((t for t in sorted({frm} | {iv[1] for iv in ivals if frm < iv[1] < inf}) if fits(j, t)), inf)
        went = frm < after and start + HeavyJob.BACKFILL * e <= backfill
        if frm < after and not went:  # (it fits only later: in its turn after all)
            start = next((t for t in sorted({after} | {iv[1] for iv in ivals if after < iv[1] < inf}) if fits(j, t)), inf)
        end = start + e if e and start < inf else inf
        after = max(after, start)
        if j.get("share") and (not alone or went):
            bf = max(bf, start)
        alone = alone or not j.get("share")
        s = j.get("share")
        ivals.append([start, end, s, s["gb"] if s else 0.0])
        out.append({**j, "expect": e, "expectFrom": src, "start": None if start == inf else start,
                    "finish": None if end == inf else end, "late": False})
    order = {j["pid"]: i for i, j in enumerate(jobs)}
    return sorted(out, key=lambda j: order[j["pid"]])


def busy():
    """The other heavy jobs on this machine now, waiting or running, as 'what root' (the nightly
    measurement does not start while there are any)."""
    return [f"{j['what']} {j['root']}" for j in queue() if j["pid"] != os.getpid()]


if __name__ == "__main__":
    cmd = sys.argv[1:] or ["checkpoints"]
    if cmd[0] == "checkpoints":
        idx = checkpoints()
        for n, v in sorted(idx.items()):
            print(f"{n}: {v['commit']} {v['time']} {v['key'][:12]}")
        print(f"latest: {latest_checkpoint(idx)}")
    elif cmd[0] == "rm-checkpoint" and len(cmd) == 2:
        remove_checkpoint(cmd[1])
    else:
        raise SystemExit(__doc__)
