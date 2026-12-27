# SPDX-License-Identifier: AGPL-3.0-or-later
"""How many things to run at once: by cores and by free memory (the parallel tools cap themselves by it).

    from sysinfo import workers
    n = workers(gb_each=2.0, most=4)   # e.g. headless pages (~2 GB for line 17)
    with pool(n, initializer, big, data) as ex: ...   # each worker calls initializer(big, data) at its start
"""
from concurrent.futures import ProcessPoolExecutor
import ctypes
import os

MEMINFO = "/proc/meminfo"


def meminfo_available_gb(path=MEMINFO):
    """Linux's MemAvailable in GB, None where the file or the field is missing (Linux before 3.14, macOS). Not
    SC_AVPHYS_PAGES: that is MemFree, which leaves out the page cache the kernel gives back on demand, so after a
    build has read a few GB of raw/ it says 1-2 GB on a machine with 20+ GB to spare (#897)."""
    try:
        with open(path, encoding="ascii", errors="replace") as f:
            for row in f:
                if row.startswith("MemAvailable:"):
                    return int(row.split()[1]) * 1024 / 1e9  # (kB)
    except (OSError, ValueError, IndexError):
        pass
    return None


def available_gb():
    """Physical memory free now, in GB (None if unknown): what a new process could take without swapping (Windows'
    available physical memory counts the standby list; Linux's MemAvailable the page cache)."""
    try:
        if os.name == "nt":
            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(m)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return m.ullAvailPhys / 1e9
            return None
        gb = meminfo_available_gb()
        if gb is not None:
            return gb
        return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1e9
    except (OSError, ValueError, AttributeError):
        return None


def deploys_dir(root):
    """Where each deploy target's last deploy is recorded (tools/deploy.py writes TARGET.json, tools/overview.py reads
    it, #1142): $TRAM_DEPLOYS, else beside the machine's data cache ($TRAMDATA_CACHE/../deploys, as the feedback
    notes: a public target is deployed from a checkout of its own, removed afterwards), else root's reports/deploys."""
    if os.environ.get("TRAM_DEPLOYS"):
        return os.environ["TRAM_DEPLOYS"]
    if os.environ.get("TRAMDATA_CACHE"):
        return os.path.join(os.path.dirname(os.path.abspath(os.environ["TRAMDATA_CACHE"])), "deploys")
    return os.path.join(root, "reports", "deploys")


def city_path_jobs():
    """Budget for concurrent route and path steps at the start of a rebuild, before their own memory checks."""
    free = available_gb() or 0
    return max(1, min((os.cpu_count() or 2) // 2, 4 if free >= 46 else 3 if free >= 28 else 2 if free >= 20 else 1))


def city_street_cores():
    """Six workers on the eight-thread build machine. Leave a quarter of smaller machines free."""
    return max(1, min(6, (os.cpu_count() or 2) * 3 // 4))


def workers(gb_each, most=4, *, cores=None):
    """At most `cores` (default half), `most`, and what free memory holds at `gb_each` GB apiece (keeping 2 GB
    for the rest of the machine); at least 1."""
    n = min(most, cores if cores is not None else (os.cpu_count() or 2) // 2)
    free = available_gb()
    if free is not None:
        n = min(n, int((free - 2) // gb_each))
    return max(1, n)


def pool(n, initializer, *payload):
    """A process pool of n workers, each calling initializer(*payload) at its start, the payload pickled once into a
    temporary file (outside the checkout) that they load. A spawned worker gets its arguments pickled for it alone: the
    heights' staging gave 12 workers 115 MB that took 2.7 s each to pickle, one after another (#516). The file goes
    when the pool shuts down. (Not max_tasks_per_child: with it the executor stopped handing out tasks, Python 3.12.10,
    900 tasks over 8 workers of 25 each; a caller that wants fresh workers makes a pool a batch.)"""
    import pickle
    import tempfile
    fd, path = tempfile.mkstemp(prefix="pool-", suffix=".pickle")
    with os.fdopen(fd, "wb") as f:
        pickle.dump(payload, f, protocol=pickle.HIGHEST_PROTOCOL)
    return Pool(path, n, initializer=_load, initargs=(path, initializer))


def _load(path, initializer):
    import pickle
    with open(path, "rb") as f:
        payload = pickle.load(f)
    initializer(*payload)


class Pool(ProcessPoolExecutor):
    """pool()'s executor: it removes its payload's file when it shuts down."""

    def __init__(self, path, *a, **k):
        super().__init__(*a, **k)
        self.path = path

    def shutdown(self, *a, **k):
        super().shutdown(*a, **k)
        try:
            os.remove(self.path)
        except OSError:
            pass


if __name__ == "__main__":
    print(f"free {available_gb():.1f} GB, cores {os.cpu_count()}; headless pages {workers(4.0, 8)}, line builds {workers(2.5, 5)}")
