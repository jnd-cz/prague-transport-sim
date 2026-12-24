#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Nightly backup of what only this machine holds (#1504): scratch reports, recordings, unpublished builds, the git mirror.

    python -I tools/backup.py                 # one run: new and changed files, the scrub's slice, the git mirrors
    python -I tools/backup.py --plan          # reads the sources and the index only, writes nothing: what a run would do
    python -I tools/backup.py --plan --fast   # the same without reading a file: duplicates by name and size
    python -I tools/backup.py --status        # the last run's time, age and final line; exit 1 when it failed or is 36 h old
    python -I tools/backup.py --reindex       # the local index again from the destination (after a lost disk)
    Options: --config PATH (default $TRAM_BACKUP, else beside the machine cache: $TRAMDATA_CACHE/../backup/backup.json);
    -v prints each file's line (a run keeps them in its log).

Where things are on a machine is not the repository's business: the config is a JSON file outside git.

    {"destination": "D:\\\\backup\\\\tram",            (must exist: a missing share never becomes a local folder)
     "scrub_gb": 2,                                 (read again on the destination each run, oldest check first; 0: none)
     "settle_seconds": 60,                          (a file changed more recently waits for the next run)
     "exclude": ["__pycache__", "*.pyc", "Thumbs.db"],                                  (for every set)
     "sets": [
       {"name": "reports", "mode": "reports", "root": "D:\\\\work", "exclude": ["rebuild/cache/"], "unreadable": ["vendor-*"]},
       {"name": "raw", "mode": "tree", "root": "D:\\\\work\\\\tram\\\\raw"},
       {"name": "data", "mode": "tree", "root": "D:\\\\work\\\\tram\\\\data"},
       {"name": "data-local", "mode": "local", "root": "D:\\\\work", "skip": ["tram"], "exclude": ["truth.json", "MANIFEST.json"]},
       {"name": "raw-local", "mode": "local", "folder": "raw", "root": "D:\\\\work", "skip": ["tram"]},
       {"name": "uncommitted", "mode": "work", "root": "D:\\\\work"},
       {"name": "cache-kept", "mode": "tree", "root": "%TRAMDATA_CACHE%", "include": ["ortho-tiles/", "kept/"]},
       {"name": "transcripts", "mode": "tree", "root": "~\\\\.assistant\\\\projects", "include": ["*tram*/"], "history": false},
       {"name": "releases", "mode": "release", "root": "D:\\\\work\\\\tram"},
       {"name": "repo", "mode": "git", "root": "D:\\\\work\\\\tram"}]}

Further keys: "state" (the folder of the local index, lock and logs; default the config's own), "cache" (default
$TRAMDATA_CACHE), "links" (true or false instead of trying the destination), "gone_runs" and "gone_hours" (2 and 20),
"patience" (3), "fsck_days" (7: how often a mirror's objects are checked), "keep_out" (the names of logins, below). A path may name environment variables (%NAME%, $NAME, ~).
A set's mode:
  tree     the folder `root`, stored as current/<set>/<path>. Where some of its files are links into the machine
           cache (the main checkout's raw/), the table counts those that are not: they exist nowhere else. A root
           that is itself a junction or a link is followed: the config named it;
  reports  the reports/ of every checkout under `root`: a folder there with tools/ and reports/, found on each run
           (worktrees come and go), stored as current/<set>/<checkout>/<path>; `skip` leaves checkouts out by name,
           "depth": 2 finds them one folder deeper (stored as <folder>+<checkout>). A file there that is a link
           into the machine cache is left out and counted (a clone kept under reports/ links its raw/ and data/);
  local    the data/ (or the `folder` named: "raw") of every checkout under `root`, or of `root`, a checkout itself:
           only the files that are not links into the machine cache, so what a checkout built and did not publish,
           or readings not yet in a snapshot. A link is known by the file's identity (the same file as one under
           the cache's sources/, builds/ or unzipped/), without reading it;
  work     what a lost disk would cost between pushes, of every checkout under `root` (a folder with .git): its
           changes against HEAD as current/<set>/<checkout>/uncommitted.patch (`git diff-index -p --binary HEAD`,
           which never writes the checkout's index), its first line naming the commit, and the untracked files git
           does not ignore under .../untracked/. A clean checkout has none;
  release  the files of the newest release of the checkout `root`'s GitHub repository (`gh`, pre-releases too), once
           per tag as current/<set>/<tag>/<file>. Without `gh` or the network the set is skipped, not failed;
  git      a bare mirror of the repository `root` in git/<set>.git, fetched without pruning, its reflogs kept: a
           branch that was never pushed, deleted or rewritten survives there. Each worktree's HEAD is kept as
           refs/worktree-heads/<worktree> (a detached worktree's commits are on no branch, and its patch names
           one), each stash as refs/stashes/<commit>.
`include` and `exclude` are globs: one without "/" is a name at any depth ("*.pyc", "__pycache__"), one with "/" a path
from the set's folder ("kept/", "rebuild/cache/*.bin"); a folder that matches goes with all in it.
Logins are kept out of every set by name, and counted in the table: auth, auth.* (not authority.png), *.key, *token*,
.credentials*, .env*, *.pem, id_*, .netrc, *.pfx. An assistant's folder holds its tokens beside its transcripts, an
untracked .env lies in a checkout. "keep_out" in the config replaces the list.
"unreadable" names folders this user may not list (another user's): they are named in the table as expected, and
do not fail the run as any other folder that cannot be read does.
A symbolic link or a junction is never followed, in any mode (a worktree's raw/ that is a junction to another
checkout's would be copied once per worktree): it is written down instead, with where it points, in LINKS.txt at
the top of its checkout's or set's folder, so that a restore can make it again.
A name Windows cannot show (nul, aux.txt, a trailing dot or space) is stored escaped (%nul, name%2E, name%20) and
counted; a name that is not valid Unicode is not copied and fails the run's exit code.
"history": false is for large files that grow every day (session transcripts): a file that only grew replaces the
backup's copy and no earlier state is kept. It only grew when it is at least as long and its start, as long as the
earlier copy, has that copy's recorded hash (taken while it is copied: nothing is read twice). A file that became
shorter, or other at its start (truncated by a crash, rewritten), sends the earlier copy to history like any set's,
and so does a file deleted at the source.

The destination holds plain files, readable with no tool (RESTORE.md there says how each set goes back):
  current/<set>/...        each set as it was at the last run
  history/<day>/<set>/...  what a file held before it changed or went, moved there on that day (again that day: name.2)
  git/<set>.git, logs/<day>.log, index.sqlite and config.json (the index and config of the last run), RESTORE.md
The tool deletes nothing there, writes no file in place, and writes nothing into a source.

A run finds changes by size and modification time against the local index (sqlite: path, size, time, SHA-256, when
copied, when last verified): an ordinary night lists and reads nothing of the destination but the scrub's slice.
- A copy is written beside its place as name.part-<pid> while hashed, flushed, read back once and compared, given the
  source's time, then renamed: a killed run leaves no half file under a real name, and the next run removes the part.
- Content the backup holds already under another path is hard-linked there where the destination can (tried once a
  run), else copied and counted as held twice; a linked path shows the time of the first copy. A file with other
  links is read once per run, however many paths it has.
- A source is opened with delete sharing and read whole from its own disk into a local spool before anything goes
  to the destination. On Windows it is read under a read-handle oplock (Guarded): a job that renames a new file
  over it (tools/atomic.py's write), which Windows refuses over any open file, waits a moment instead; the backup
  lets go of the file at once and takes it at the next run. Where no oplock is granted (a network source, a writer
  inside, another system) the file is read without one.
- An error nobody expected fails its file, or at most its set, and the run goes on to the other sets, the scrub
  and the mirrors; only the destination going away or the index failing ends a run.
- A file that changes or goes while it is read is tried once more, then left for the next run (skipped); one that
  cannot be read is reported and fails the run's exit code, not the run. A file skipped so at "patience" runs in a
  row (a log written all day) is copied at the last of them as it is read, and at every run after.
- A source that is not there or cannot be listed (an unplugged disk, an empty mount) is reported and nothing of it is
  read as deleted. A checkout that went has its files moved to history at the second run without it, 20 h on.
- The index never names content a path does not hold: its row is saved before a changed file is renamed into place,
  a path is linked to only after its file is looked at (size and time; read, where those cannot say), and --reindex
  marks what it did not read as unverified: the scrub takes those first, and nothing is linked to them before.
- A destination that stops answering ends the run: a file not found there while the destination itself is not
  there is not a missing file, and nothing is recorded of what could not be done.
- The scrub hashes the files verified longest ago up to its budget (always one, however large; linked paths once,
  and each other name of the link looked at: there, and the same file or the same content). history/ is in the
  index and in the scrub's turn too; it has no source, so damage there is reported the night it is found and
  counted after. A mirror's objects are checked with `git fsck --connectivity-only` every "fsck_days".
  A mismatch or a missing file is reported and copied again when the source still has the indexed size and time and
  the recorded hash; else it stays reported, and the exit code 1, until the source's next version replaces it.
Exit code: 0 clean; 1 a file failed, a scrub finding remains or another run holds the lock; 2 usage or config;
3 the destination is not there (nothing created).
"""
import argparse
import collections
import contextlib
import ctypes
import fnmatch
import hashlib
import heapq
import json
import os
import pathlib
import re
import shutil
import sqlite3
import stat as stat_
import subprocess
import sys
import tempfile
import time
import traceback

CHUNK = 1 << 20
# (what holds a login, by name, kept out of every set: a config's "keep_out" replaces it. auth and auth.*, not auth*:
# reports/authority-37.png is a picture)
KEEP_OUT = ("auth", "auth.*", "*.key", "*token*", ".credentials*", ".env*", "*.pem", "id_*", ".netrc", "*.pfx")
# (a name Windows opens as a device, or strips, unless the path is in its \\?\ form; no file manager shows it)
RESERVED = re.compile(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", re.I)
ODD = re.compile(r"(^|/)(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.[^/]*)?(/|$)|[. ](/|$)", re.I)
SPOOL = 64 << 20  # (bytes of a source kept in memory between its reading and its writing; a longer one in a local file)
PATIENCE = 3  # (runs in a row a file may be skipped as changing; at the last it is copied as it is read)
PART = re.compile(r"\.part-\d+$")  # (a copy under way; such a name in a source is some tool's, and is left out)
CACHE_CONTENT = ("sources", "builds", "unzipped")  # (the cache's folders whose files checkouts link: tools/snapshot.py)
FOLDER = {"reports": "reports", "local": "data"}  # (the folder such a mode takes of each checkout, unless one is named)
MODES = ("tree", "reports", "local", "work", "release", "git")
PATCH = "uncommitted.patch"
LINKS = "LINKS.txt"  # (the links of a checkout or a set that were not followed, and where they point)
STALE = 36 * 3600  # (s after which --status calls the last run old: a night missed)
DETAIL = 2000  # (a set's lines of one kind in the log; the rest are counted)
NAME = 26  # (a set's name in the table: its column)
SHOWN = 20  # (a set's problem lines on the screen; all are in the log)
LOCK_AT = 1 << 30  # (the byte the run locks: far from the lock's text, which another run reads)
# (a commit named by its hash is asked of the local repository: a worktree's detached HEAD, a stash, are on no ref)
UPLOAD = "git -c uploadpack.allowAnySHA1InWant=true upload-pack"
MIRROR = (("core.logAllRefUpdates", "always"), ("gc.reflogExpire", "never"), ("gc.reflogExpireUnreachable", "never"),
          ("gc.pruneExpire", "never"), ("fetch.unpackLimit", "1"))  # (nothing a fetch replaced is ever pruned)
QUIET = {"GIT_OPTIONAL_LOCKS": "0"}  # (git reads a checkout without refreshing its index file: nothing is written there)
SCHEMA = """
CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, size INTEGER NOT NULL, mtime INTEGER NOT NULL,
    sha256 TEXT NOT NULL, copied REAL NOT NULL, verified REAL NOT NULL, lid INTEGER, bad TEXT, linked INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS files_sha ON files(sha256);
CREATE INDEX IF NOT EXISTS files_size ON files(size);
CREATE INDEX IF NOT EXISTS files_verified ON files(verified);
CREATE TABLE IF NOT EXISTS gone(aset TEXT, unit TEXT, first REAL, runs INTEGER, PRIMARY KEY(aset, unit));
CREATE TABLE IF NOT EXISTS late(path TEXT PRIMARY KEY, runs INTEGER);
CREATE TABLE IF NOT EXISTS hist(path TEXT PRIMARY KEY, size INTEGER NOT NULL, sha256 TEXT, moved REAL NOT NULL,
    verified REAL NOT NULL, bad TEXT);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value);
"""
# (hist: what was moved to history/, by its path from there; sha256 NULL: not known when it was moved or found, the
# scrub's first reading records it. meta: "history" once history/ was listed into hist, "fsck/<set>" a mirror's
# last check. Both tables are made on an index that lacks them: nothing else of an earlier index changes)
# (verified 0: taken from an index that was not checked against the file, --reindex; linked: the path was made by a
# link, so its file has the time of the first copy, not this row's)
Row = collections.namedtuple("Row", "path size mtime sha copied verified lid bad linked")
COLUMNS = "path, size, mtime, sha256, copied, verified, lid, bad, linked"


class Usage(Exception):
    """A config or a command line the tool cannot act on (exit 2)."""


class Unavailable(Exception):
    """A source that cannot be read now: reported, and nothing of it is read as deleted."""


class NoCache(Unavailable):
    """The machine cache is not there: a link into it cannot be told from a checkout's own file."""


class Busy(Exception):
    """A file that changed or went while it was read: left for the next run."""


class Wanted(Busy):
    """Another program wants the file out of its way while it is read (Guarded): let go at once, for the next run."""


class Dest(Exception):
    """The destination refused an operation."""


class Away(Exception):
    """The destination is not there any more: the run ends."""


@contextlib.contextmanager
def dest():
    """What is done to the destination inside: its refusal is the destination's, not the source's."""
    try:
        yield
    except OSError as e:
        raise Dest(f"{e.strerror or e}" + (f" ({e.filename})" if e.filename else "")) from e


def lp(path):
    """The path as Windows takes it whatever its length and names: its \\\\?\\ form, in which nothing is normalised,
    so that a name the plain form cannot say (nul, aux.txt, a trailing dot or space) is the file of that name, and a
    path of over 260 characters is a path. The form needs the path absolute and clean, as every path here is: the
    config's are made so, the rest are joined to them (os.path.abspath would turn ...\\nul into the device)."""
    if os.name != "nt" or path.startswith("\\\\?\\"):
        return path
    path = (path if os.path.isabs(path) else os.path.abspath(path)).replace("/", "\\")
    return "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path


def stored(rel):
    """A path as the backup holds it: a name Windows cannot show is escaped (%nul, name%2E, name%20), so that the
    backup stays readable with a file manager."""
    out = []
    for name in rel.split("/"):
        if name[-1:] in (".", " "):
            name = name[:-1] + ("%2E" if name[-1] == "." else "%20")
        out.append("%" + name if RESERVED.fullmatch(name) else name)
    return "/".join(out)


def unstored(rel):
    """stored()'s path as its source has it."""
    out = []
    for name in rel.split("/"):
        if name.startswith("%") and RESERVED.fullmatch(name[1:]):
            name = name[1:]
        if name.endswith(("%2E", "%20")):
            name = name[:-3] + ("." if name.endswith("%2E") else " ")
        out.append(name)
    return "/".join(out)


def reading(path):
    """A file opened to be read, refusing others as little as Windows lets it. Python's open there shares reading and
    writing but not deleting: while the backup read a file, a job's os.remove or rename of it failed with
    PermissionError (the review of #1506). With delete sharing both go through, and the reader still reads the file
    it opened to its end. A rename OVER a file that is open (os.replace: tools/atomic.py's write) Windows refuses
    whatever the sharing, and atomic.py does not try again: so no source is held open for longer than it takes to
    read it from its own disk (Backup.copy reads it into a local spool before anything goes to the destination)."""
    path = lp(path)
    if os.name != "nt":
        return open(path, "rb")
    import msvcrt
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                              ctypes.c_uint32, ctypes.c_void_p]
    # (GENERIC_READ; FILE_SHARE_READ | WRITE | DELETE; OPEN_EXISTING; FILE_FLAG_SEQUENTIAL_SCAN)
    h = k.CreateFileW(path, 0x80000000, 1 | 2 | 4, None, 3, 0x08000000, None)
    if h is None or h == ctypes.c_void_p(-1).value:
        code = ctypes.get_last_error()
        raise OSError(0, ctypes.FormatError(code).strip(), path, code)  # (its class by the code: not found, no access)
    try:
        return os.fdopen(msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY), "rb")
    except BaseException:
        k.CloseHandle(ctypes.c_void_p(h))
        raise


class _Overlapped(ctypes.Structure):
    _fields_ = [("internal", ctypes.c_void_p), ("internal_high", ctypes.c_void_p), ("offset", ctypes.c_uint32),
                ("offset_high", ctypes.c_uint32), ("event", ctypes.c_void_p)]


class _OplockAsk(ctypes.Structure):  # (REQUEST_OPLOCK_INPUT_BUFFER)
    _fields_ = [("version", ctypes.c_uint16), ("length", ctypes.c_uint16), ("level", ctypes.c_uint32), ("flags", ctypes.c_uint32)]


_KERNEL = []


def _kernel():
    """kernel32 with the types of the calls Guarded makes, loaded once."""
    if not _KERNEL:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = k.CreateEventW.restype = ctypes.c_void_p
        k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                                  ctypes.c_uint32, ctypes.c_void_p]
        k.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
        k.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
                                      ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
        k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        _KERNEL.append(k)
    return _KERNEL[0]


class Guarded:
    """A source read under a read-handle oplock, held on a second handle that reads nothing (the second review of
    #1506: its measurement, and its patch in the main). Windows tells the holder of such an oplock when another
    program needs the file out of its way (a rename over it: tools/atomic.py's write, a removal, a write), and makes
    that program wait for the holder instead of refusing it. read() looks first: once the oplock is broken the file
    is closed at once and Wanted says so; nothing of it has reached the destination (copy() reads into a local spool),
    it is not tried again in this run (the other program's rename is still on its way), and the next run takes it.
    Where no oplock is granted (another system, a network source, a writer inside) the file is read as reading()
    gives it. A reader that hangs between two reads would hold the other program for the system's own limit, 35 s."""

    def __init__(self, path):
        self.path, self.f, self.lock, self.event = path, reading(path), None, None
        if os.name != "nt":
            return
        try:
            k = self.k = _kernel()
            # (FILE_READ_ATTRIBUTES; every sharing; OPEN_EXISTING; FILE_FLAG_OVERLAPPED: the request stays pending)
            h = k.CreateFileW(lp(path), 0x80, 1 | 2 | 4, None, 3, 0x40000000, None)
            if h is None or h == ctypes.c_void_p(-1).value:
                return
            event = k.CreateEventW(None, 1, 0, None)
            self.ov = _Overlapped(None, None, 0, 0, event)
            self.ask = _OplockAsk(1, 12, 1 | 2, 1)  # (version 1, its length, CACHE_READ | CACHE_HANDLE, a request)
            self.out = ctypes.create_string_buffer(64)
            # (FSCTL_REQUEST_OPLOCK; it is held while the call is pending: ERROR_IO_PENDING, 997)
            ok = k.DeviceIoControl(h, 0x00090240, ctypes.byref(self.ask), 12, self.out, 64, None, ctypes.byref(self.ov))
            if ok or ctypes.get_last_error() != 997 or not event:
                k.CloseHandle(h)
                if event:
                    k.CloseHandle(event)
                return
            self.lock, self.event = h, event
        except BaseException:
            self.f.close()
            raise

    def read(self, n=-1):
        if self.lock is not None and self.k.WaitForSingleObject(self.event, 0) == 0:
            self.close()
            raise Wanted("another program wants it out of the way")
        return self.f.read(n)

    def close(self):
        self.f.close()  # (the reading handle first: it is what stands in the other program's way)
        if self.lock is not None:
            self.k.CloseHandle(self.lock)  # (and this lets the other program go on)
            self.k.CloseHandle(self.event)
            self.lock = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def part_of(dst):
    """The name of a copy under way beside dst. A name too long to take the suffix as well (255 in all) gets a short
    one of its hash: such a file failed at every run."""
    d, name = os.path.split(dst)
    tail = f".part-{os.getpid()}"
    if len(name.encode("utf-8", "surrogatepass")) + len(tail) > 255:
        name = hashlib.sha256(name.encode("utf-8", "surrogatepass")).hexdigest()[:32]
    return os.path.join(d, name + tail)


def fold(text):
    """A name as the file system compares it: without case on Windows."""
    return text.lower() if os.name == "nt" else text


def size(n):
    for unit, d, places in (("GB", 1e9, 2), ("MB", 1e6, 1), ("kB", 1e3, 1)):
        if n >= d:
            return f"{n / d:.{places}f} {unit}"
    return f"{n} B"


def lasted(s):
    return f"{s:.0f} s" if s < 120 else f"{s / 60:.0f} min" if s < 7200 else f"{s / 3600:.1f} h" if s < 172800 else f"{s / 86400:.0f} d"


def link_target(path):
    """Where a folder or file points that is a symbolic link or, on Windows, a junction (os.path.islink does not
    know those); None for a real one."""
    try:
        if not (os.path.islink(path) or os.path.isjunction(path)):
            return None
        to = os.readlink(path)
    except OSError as e:
        return f"? ({e.strerror or e})"
    return to[4:] if to.startswith("\\\\?\\") else to


def links_text(found):
    """LINKS.txt of the links found: [(path, target)]."""
    return ("# Links in the source (junctions, symbolic links): not followed and not copied. Path, tab, where it points;\n"
            "# \".\" is the folder itself. On Windows `mklink /J PATH TARGET` makes a folder's junction again.\n"
            + "".join(f"{p or '.'}\t{to}\n" for p, to in sorted(found))).encode("utf-8", "backslashreplace")


def made_of(data):
    """A file that is made, not found, as do_set takes it: its size, hash and what writes it."""
    def make(to=None):
        if to:
            with open(to, "wb") as f:
                f.write(data)
        return len(data), hashlib.sha256(data).hexdigest()
    return (*make(), make)


def sha_of(path, guard=False):
    """The file's hash; guard: a source, read so that a job's write over it is not refused (Guarded: Wanted)."""
    h = hashlib.sha256()
    with (Guarded(path) if guard else reading(path)) as f:
        while b := f.read(CHUNK):
            h.update(b)
    return h.hexdigest()


class Globs:
    """A set's include or exclude patterns: one without "/" is a name at any depth, one with "/" a path from the set's
    folder; a folder that matches takes all in it (the walk asks each entry once, from the top down)."""

    def __init__(self, patterns=()):
        pats = [fold(p.replace("\\", "/")) for p in patterns]
        self.names = [p for p in pats if "/" not in p]
        self.paths = [p.strip("/") for p in pats if "/" in p]

    def __bool__(self):
        return bool(self.names or self.paths)

    def hit(self, rel, name):
        rel, name = fold(rel), fold(name)
        return (any(fnmatch.fnmatchcase(name, p) for p in self.names)
                or any(fnmatch.fnmatchcase(rel, p) for p in self.paths))

    def takes(self, rel):
        """Whether a path matches by itself or by a folder above it (for a list of paths, not walked from the top)."""
        parts = rel.split("/")
        return any(self.hit("/".join(parts[:i + 1]), parts[i]) for i in range(len(parts)))

    def below(self, rel):
        """Whether something under the folder rel may match: a name can anywhere, a path where its literal start
        agrees (the cache's "kept/" is not looked for through the 90,000 files of its other folders)."""
        if self.names:
            return True
        parts = fold(rel).split("/")
        for p in self.paths:
            for a, b in zip(p.split("/"), parts):
                if any(c in a for c in "*?["):
                    return True
                if a != b:
                    break
            else:
                return True
        return False


def walk(root, include, exclude, avoid=(), lost=None, parts=None, links=None, secret=None, hidden=None):
    """(path from root with "/", full path, os.stat) of every regular file under root that the globs take, in order.
    Links and junctions are not followed. A folder that cannot be listed, or a file that cannot be looked at, goes to
    `lost` (its path from root, and why): what the index holds beneath is not gone. A root that cannot be listed: Unavailable.
    os.stat, not the listing's own: on Windows the listing has no identity, and a hard link's size and time there
    may be an earlier state's. `parts`: the copies under way found (left out as files); `links`: the links and
    junctions found, with where they point; `hidden`: what the `secret` globs kept out (logins, by name)."""
    stack = [("", not include)]
    while stack:
        d, inside = stack.pop()
        folder = os.path.join(root, *d.split("/")) if d else root
        try:
            with os.scandir(lp(folder)) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError as e:
            if not d:
                raise Unavailable(f"{root} cannot be listed ({e.strerror or e})") from e
            if lost is not None:
                lost.append((d, e.strerror or str(e)))
            continue
        folders = []
        for e in entries:
            rel = f"{d}/{e.name}" if d else e.name
            path = os.path.join(folder, e.name)
            try:
                if secret and secret.hit(rel, e.name):
                    if hidden is not None:
                        hidden.append(rel)
                    continue
                if e.is_symlink() or e.is_junction():
                    if links is not None and not exclude.hit(rel, e.name):
                        links.append((rel, link_target(path)))
                    continue
                if e.is_dir(follow_symlinks=False):
                    if exclude.hit(rel, e.name) or os.path.normcase(os.path.abspath(path)) in avoid:
                        continue
                    within = inside or include.hit(rel, e.name)
                    if within or include.below(rel):
                        folders.append((rel, within))
                    continue
                if not e.is_file(follow_symlinks=False) or exclude.hit(rel, e.name):
                    continue
                if PART.search(e.name):
                    if parts is not None:
                        parts.append(path)
                    continue
                if not (inside or include.hit(rel, e.name)):
                    continue
                st = os.stat(lp(path))
            except FileNotFoundError:
                continue  # (gone since the listing)
            except OSError as e:
                if lost is not None:
                    lost.append((rel, e.strerror or str(e)))
                continue
            yield rel, path, st
        stack.extend(reversed(folders))


def polite():
    """Below-normal priority for this process (best effort): the backup yields to whatever else the machine does."""
    try:
        if os.name == "nt":
            k = ctypes.WinDLL("kernel32")
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)  # BELOW_NORMAL_PRIORITY_CLASS
        else:
            os.nice(10)
    except (OSError, AttributeError):
        pass


def lock(path):
    """(the held lock's descriptor, None), or (None, what the holding run wrote). The operating system holds the lock
    for the process and drops it with it, however it ends: a dead run's lock file is simply taken again, and no pid
    is asked whether it lives (a pid is reused; os.kill(pid, 0) ends a process on Windows)."""
    fd = os.open(path, os.O_RDWR | os.O_CREAT)
    try:
        if os.name == "nt":
            import msvcrt
            os.lseek(fd, LOCK_AT, 0)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.lseek(fd, 0, 0)
        who = os.read(fd, 100).decode("utf-8", "replace").strip()
        os.close(fd)
        return None, who or "another run"
    os.lseek(fd, 0, 0)
    os.ftruncate(fd, 0)
    os.write(fd, f"pid {os.getpid()} since {time.strftime('%Y-%m-%d %H:%M')}\n".encode())
    return fd, None


def default_config():
    if os.environ.get("TRAM_BACKUP"):
        return os.environ["TRAM_BACKUP"]
    if os.environ.get("TRAMDATA_CACHE"):
        return os.path.join(os.path.dirname(os.path.abspath(os.environ["TRAMDATA_CACHE"])), "backup", "backup.json")
    return None


class Config:
    """The config file, checked: Usage says what is wrong with it."""

    def __init__(self, path):
        self.path = os.path.abspath(path)
        try:
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
        except OSError as e:
            raise Usage(f"no config at {self.path} ({e.strerror}): --config PATH, or see the tool's docstring") from e
        except ValueError as e:
            raise Usage(f"{self.path} is not JSON: {e}") from e
        if not isinstance(raw, dict) or not isinstance(raw.get("sets"), list) or not raw.get("destination"):
            raise Usage(f'{self.path}: needs "destination" and a list of "sets"')
        self.dest = self.place(raw["destination"])
        self.state = self.place(raw["state"]) if raw.get("state") else os.path.dirname(self.path)
        cache = raw.get("cache") or os.environ.get("TRAMDATA_CACHE")
        self.cache = self.place(cache) if cache else None
        try:
            self.settle = float(raw.get("settle_seconds", 60))
            self.scrub = int(float(raw.get("scrub_gb", 2)) * 1e9)
            self.fsck = float(raw.get("fsck_days", 7)) * 86400
            self.gone_runs, self.gone_hours = int(raw.get("gone_runs", 2)), float(raw.get("gone_hours", 20))
            self.patience = int(raw.get("patience", PATIENCE))
        except (TypeError, ValueError) as e:
            raise Usage(f"{self.path}: {e}") from e
        self.links = raw.get("links")
        if self.links not in (None, True, False):
            raise Usage(f'{self.path}: "links" is true, false or left out')
        everywhere = self.globs(raw, "exclude", "the config")
        secret = Globs(self.globs(raw, "keep_out", "the config") if "keep_out" in raw else KEEP_OUT)
        self.sets = []
        for s in raw["sets"]:
            if not isinstance(s, dict) or not re.fullmatch(r"[A-Za-z0-9][\w.-]*", str(s.get("name", ""))):
                raise Usage(f'{self.path}: a set needs a "name" of letters, digits, ".", "_" and "-"')
            name = s["name"]
            if RESERVED.fullmatch(name) or name.endswith("."):  # (a folder of the destination: Windows has no such one)
                raise Usage(f"{self.path}: a set cannot be named {name}: no folder on Windows has that name")
            if s.get("mode") not in MODES or not s.get("root"):
                raise Usage(f'{self.path}: set {name} needs a "root" and a "mode" of {", ".join(MODES)}')
            if fold(name) in {fold(o.name) for o in self.sets}:
                raise Usage(f"{self.path}: two sets are named {name}")
            if s.get("history", True) not in (True, False):
                raise Usage(f'{self.path}: "history" of {name} is true or false')
            folder = s.get("folder", FOLDER.get(s["mode"]))
            if (folder is not None and s["mode"] not in FOLDER) or not re.fullmatch(r"[\w.-]+", str(folder or "x")):
                raise Usage(f'{self.path}: "folder" of {name} is one folder\'s name, for the modes {", ".join(FOLDER)}')
            depth = s.get("depth", 1)
            if depth not in (1, 2, 3):
                raise Usage(f'{self.path}: "depth" of {name} is 1, 2 or 3 folders down to the checkouts')
            self.sets.append(argparse.Namespace(
                name=name, mode=s["mode"], root=self.place(s["root"]), history=s.get("history", True), folder=folder,
                depth=depth, secret=secret, unreadable=Globs(self.globs(s, "unreadable", name)),
                include=Globs(self.globs(s, "include", name)), skip=Globs(self.globs(s, "skip", name)),
                exclude=Globs(self.globs(s, "exclude", name) + everywhere)))
        self.by_name = {s.name: s for s in self.sets}

    def place(self, text):
        p = os.path.expanduser(os.path.expandvars(str(text)))
        if re.search(r"%\w+%|\$\w+|\$\{", p):
            raise Usage(f"{self.path}: {text} names an environment variable that is not set")
        return os.path.abspath(p)

    def globs(self, where, key, name):
        v = where.get(key, [])
        if not isinstance(v, list) or not all(isinstance(p, str) and p for p in v):
            raise Usage(f'{self.path}: "{key}" of {name} is a list of patterns')
        return v


class Gh:
    """The newest release of a checkout's GitHub repository, through the `gh` command (the repository is the
    checkout's origin). Unavailable says why it cannot: the set is then skipped. The tests give a fetcher of their own."""

    def run(self, root, *args):
        gh = shutil.which("gh")
        if not gh:
            raise Unavailable("gh is not on PATH")
        try:
            r = subprocess.run([gh, *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=1800, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Unavailable(f"gh did not answer ({e})") from e
        if r.returncode:
            raise Unavailable(f"gh refused ({(r.stderr.strip().splitlines() or ['no reason given'])[-1]})")
        return r.stdout

    def latest(self, root):
        """(tag, [(file name, size)]) of the newest release, a pre-release too (`gh release view` alone knows only
        a full release, and the alphas are none); (None, []) while the repository has no release."""
        try:
            tags = json.loads(self.run(root, "release", "list", "--limit", "1", "--exclude-drafts", "--json", "tagName"))
            if not tags:
                return None, []
            o = json.loads(self.run(root, "release", "view", tags[0]["tagName"], "--json", "tagName,assets"))
            return o["tagName"], [(a["name"], a["size"]) for a in o["assets"]]
        except (ValueError, KeyError, TypeError) as e:
            raise Unavailable(f"gh's answer was not understood ({e})") from e

    def download(self, root, tag, folder):
        self.run(root, "release", "download", tag, "--dir", folder)


def restore_text(cfg, when):
    """RESTORE.md: how each set goes back by hand."""
    out = ["# Restoring from this backup", "",
           f"Written by `tools/backup.py` of the Prague tram simulator at each run (this one: {when}).",
           "Everything here is plain files: copy them back with the file manager. Nothing needs the tool.", "",
           "- `current/<set>/`: each set as it was at the last run.",
           "- `history/<day>/<set>/`: what a file held before it changed or went, moved here on that day (a second",
           "  time that day: `name.2`). A file the nightly check found damaged is kept as `name.corrupt`.",
           "- `git/<set>.git`: a bare mirror of the repository, never pruned.",
           "- A name Windows cannot show is stored escaped: `%nul` for `nul`, `name%2E` for `name.`, `name%20` for a",
           "  trailing space. Rename it back where the restored file must have its own name.",
           f"- `{LINKS}` at the top of a set's or a checkout's folder: the junctions and symbolic links that were there,",
           "  with where they pointed. They were not followed; `mklink /J PATH TARGET` makes a folder's junction again.",
           "- `logs/<day>.log`: what each run did. `index.sqlite` and `config.json`: the tool's index and the config",
           "  of the last run (the sets and where they came from).", "",
           "For an earlier state of a file look through `history/` from the day wanted onwards: the first copy found",
           "is what the file held then; none there means `current/` has it unchanged.", "",
           "## The sets", ""]
    for s in cfg.sets:
        if s.mode == "tree":
            out += [f"- **{s.name}**: copy `current/{s.name}/` back to `{s.root}`."
                    + ("" if s.history else " Only the last state of a changed file is kept (no history).")]
        elif s.mode == "git":
            out += [f"- **{s.name}**: `git clone git/{s.name}.git` gives the repository of `{s.root}` with its branches;",
                    f"  `git --git-dir=git/{s.name}.git for-each-ref` lists every ref the machine had (other clones'",
                    "  remote branches, stashes), `git reflog` there what a ref held before a fetch replaced it.",
                    "  `refs/worktree-heads/<worktree>` is the commit each worktree stood on (a detached worktree's is on",
                    "  no branch) and `refs/stashes/<commit>` each stash: in a clone, `git fetch origin",
                    "  \"+refs/worktree-heads/*:refs/worktree-heads/*\" \"+refs/stashes/*:refs/stashes/*\"` brings them.",
                    "  A stash comes back with `git stash apply <commit>` (`git stash list` is empty in a clone); a",
                    "  worktree with `git worktree add <folder> <commit>`, before its patch is applied.",
                    "  Point the clone's `origin` back at GitHub afterwards (`git remote set-url origin URL`)."]
        elif s.mode == "release":
            out += [f"- **{s.name}**: `current/{s.name}/<tag>/` holds a release's files as GitHub published them."]
        elif s.mode == "work":
            out += [f"- **{s.name}** (uncommitted work of the checkouts under `{s.root}`): in a checkout at the commit",
                    f"  the first line of `current/{s.name}/<checkout>/{PATCH}` names, `git apply {PATCH}`",
                    "  brings the changes back; copy what is under `untracked/` into the checkout's root. The commit of",
                    "  a detached worktree is in the mirror as `refs/worktree-heads/<worktree>`. Files named like logins",
                    "  (`.env`, `auth.json`, keys) and what git ignores are not here."]
        else:
            what = "a checkout's own files, not links into the machine cache" if s.mode == "local" else "each checkout's scratch"
            out += [f"- **{s.name}** ({what}): copy `current/{s.name}/<checkout>/` into that checkout's",
                    f"  `{s.folder}/` under `{s.root}`. A checkout that is gone has its files under `history/`."]
    out += ["", "## raw/ and data/ into a checkout", "",
            "1. Copy the set holding `raw/` into the checkout as `raw/` and the one holding `data/` as `data/`. Keep the",
            "   checkout's own `data/truth.json` and `data/MANIFEST.json`: they are in git.",
            "2. `python -I tools/snapshot.py status` compares every file with the checkout's snapshot and manifest. It",
            "   ends in `raw/ matches` and `data: 0 differences` when the checkout is at the commit the files go with;",
            "   what it lists otherwise belongs to another commit or was a local build.",
            "3. With the machine cache set up again (`TRAMDATA_CACHE`), `python -I tools/snapshot.py fetch` and",
            "   `python -I tools/snapshot.py data-fetch` take the matching files into it without downloading them and",
            "   fetch only what differs; `python -I tools/snapshot.py relink` swaps the copies in other checkouts for links.", "",
            "## The tool's own index", "",
            "After a lost disk, put `config.json` back where the tool looks for it (its docstring says where) and run",
            "`python -I tools/backup.py --reindex`: it takes `index.sqlite` from here and checks it against `current/`,",
            "so the next run copies only what changed.", ""]
    return "\n".join(out)


class Backup:
    """One run or plan. links: whether the destination hard-links (None: tried there once); fetch: where a release
    comes from (Gh); clock and today: the time and the day's name, for the tests."""

    def __init__(self, cfg, out=None, plan=False, fast=False, verbose=False, links=None, fetch=None, clock=time.time,
                 today=None):
        self.cfg, self.out, self.plan, self.fast, self.verbose = cfg, out or sys.stdout, plan, fast, verbose
        self.links = cfg.links if links is None else links
        self.fetch = fetch or Gh()
        self.clock, self.start = clock, clock()
        self.day = today or time.strftime("%Y-%m-%d", time.localtime(self.start))
        self.current = os.path.join(cfg.dest, "current")
        self.avoid = {os.path.normcase(cfg.dest), os.path.normcase(cfg.state)}  # (never a source: itself, its state)
        self.tables, self.t = [], None
        self.db = self.log = None
        self.seen = {}      # (a file with other links, by identity, size and time: its hash, read once a run)
        self.made = set()   # (the destination's folders made this run)
        self.ids = None     # (the identities of the cache's files, once a run)
        self.cands = []     # (a plan's files to copy, judged together at its end)
        self.where = {}     # ((set, checkout): its folder, as this run found it)
        self.changes, self.saved = 0, self.start
        self.dest_fails = 0
        self.sure = set()   # (the paths of the backup read this run before something was linked to them)

    # ------------------------------------------------------------------ saying
    def say(self, line):
        print(line, file=self.out)
        if self.log:
            self.log.write(f"{time.strftime('%H:%M:%S')} {line}\n")

    def detail(self, kind, line):
        """A file's line: in the log (a set's first DETAIL of a kind), on the screen with -v."""
        n = self.t["lines"][kind] = self.t["lines"].get(kind, 0) + 1
        if self.verbose:
            print(f"  {kind} {line}", file=self.out)
        if self.log and n <= DETAIL:
            self.log.write(f"{time.strftime('%H:%M:%S')}   {kind} {line}\n" if n < DETAIL else
                           f"{time.strftime('%H:%M:%S')}   {kind}: more lines of {self.t['name']} are counted only\n")

    def problem(self, line):
        """A failure's line: counted, in the log, and a set's first SHOWN on the screen."""
        self.t["fail"] += 1
        if self.log:
            self.log.write(f"{time.strftime('%H:%M:%S')}   FAILED {line}\n")
        if self.t["fail"] <= SHOWN or self.verbose:
            print(f"  FAILED {line}" if self.t["fail"] < SHOWN or self.verbose else
                  f"  … more failures of {self.t['name']} are in the log", file=self.out)

    def table(self, name):
        self.t = dict.fromkeys(("files", "bytes", "copy", "copy_b", "link", "link_b", "dup", "dup_b", "hist", "same",
                                "skip", "wait", "fail", "verified", "verified_b", "repaired", "cached", "own", "own_b",
                                "left", "secret", "odd", "denied"), 0)
        self.t.update(name=name, lines={})
        self.tables.append(self.t)
        return self.t

    def header(self):
        a, b = ("to copy", "duplicates") if self.plan else ("copied", "linked")
        same, bad = ("already there", "unreadable") if self.plan else ("same", "failed")
        self.say(f"{'set':<{NAME}}{'files':>8}{'size':>10}  {a:>18}  {b:>18}  {'to history':>10}  {same:>13}  {'skipped':>7}  {bad:>10}")

    def line(self, t):
        both = lambda n, b: f"{t[n]:>7} {size(t[b]):>10}"  # noqa: E731
        notes = [f"{t['wait']} of checkouts that went: to history at a later run"] * bool(t["wait"])
        if t["cached"]:
            notes.append(f"{t['own']} files, {size(t['own_b'])}, are not links into the machine cache: they exist nowhere else")
        notes += [f"{t['left']} links into the machine cache left out"] * bool(t["left"])
        notes += [f"{t['secret']} kept out as logins, by name"] * bool(t["secret"])
        notes += [f"{t['odd']} names Windows cannot show are stored escaped"] * bool(t["odd"])
        notes += [f"{t['denied']} folders cannot be read, as the config expects"] * bool(t["denied"])
        self.say(f"{t['name']:<{NAME}}{t['files']:>8}{size(t['bytes']):>10}  {both('copy', 'copy_b')}  {both('link', 'link_b')}  "
                 f"{t['hist']:>10}  {t['same']:>13}  {t['skip']:>7}  {t['fail']:>10}" + "".join(f"  ({n})" for n in notes))

    # ------------------------------------------------------------------ the index
    def open_index(self):
        path = os.path.join(self.cfg.state, "index.sqlite")
        if not self.plan:
            self.db = sqlite3.connect(path)
            self.db.executescript(SCHEMA)
        elif os.path.exists(path):  # (a plan writes nothing: the index is opened for reading only)
            self.db = sqlite3.connect(pathlib.Path(path).as_uri() + "?mode=ro", uri=True)
            try:
                self.db.execute("SELECT 1 FROM files, gone LIMIT 1").fetchall()
            except sqlite3.Error as e:
                raise Usage(f"the index {path} cannot be read ({e}): --reindex sets it aside and makes it again") from e
        else:
            self.db = sqlite3.connect(":memory:")
            self.db.executescript(SCHEMA)

    def rows(self, name):
        """{path: Row} of a set: its paths start with "<name>/" ("0" is the character after "/")."""
        q = self.db.execute(f"SELECT {COLUMNS} FROM files WHERE path >= ? AND path < ?", (name + "/", name + "0"))
        return {r[0]: Row(*r) for r in q}

    def tick(self):
        """The index is committed every 200 changes or 5 s: a killed run loses at most that, and finds those files
        in the destination again (put_once's adoption) instead of copying them."""
        self.changes += 1
        if self.changes >= 200 or self.clock() - self.saved >= 5:
            self.db.commit()
            self.changes, self.saved = 0, self.clock()

    def record(self, key, st, sha, lid=None, verified=None, linked=0, size=None):
        now = self.clock()
        self.db.execute(f"INSERT OR REPLACE INTO files({COLUMNS}) VALUES(?,?,?,?,?,?,?,NULL,?)",
                        (key, st.st_size if size is None else size, st.st_mtime_ns, sha, now,
                         now if verified is None else verified, lid, linked))
        self.tick()

    def holder(self, sha, n, key, look=True):
        """A path of the backup that holds this content, to link to: not found damaged, not taken unread from an
        index (verified 0), the copied ones first and the newest (it has the fewest links). look: its file is read
        first, once a run: a row may name what the path no longer holds (bytes that changed in the destination under
        the same size and time; the second review of #1506). A path that does not hold its row's content is marked
        for the scrub, which copies it again. None when no path holds the content for sure."""
        q = self.db.execute(f"SELECT {COLUMNS}, rowid FROM files WHERE sha256=? AND size=? AND bad IS NULL AND verified>0 "
                            "AND path<>? ORDER BY linked, copied DESC LIMIT 3", (sha, n, key)).fetchall()
        for r in q:
            row = Row(*r[:9])
            if not look or row.path in self.sure:
                return row, r[9]
            try:
                if os.stat(lp(self.cur(row.path))).st_size != row.size:
                    continue
                if sha_of(self.cur(row.path)) == sha:
                    self.sure.add(row.path)
                    return row, r[9]
            except OSError:
                continue
            self.db.execute("UPDATE files SET bad='mismatch' WHERE path=?", (row.path,))
            self.detail("damaged", f"{row.path} does not hold what its row says: nothing is linked to it, the scrub mends it")
        return None

    # ------------------------------------------------------------------ the destination's files
    def cur(self, key):
        return os.path.join(self.current, *key.split("/"))

    def folder_for(self, path):
        """The folder of a file of the destination, made once a run; never the destination itself: a share that
        dropped must not come back as a local folder."""
        d = os.path.dirname(path)
        if d not in self.made:
            if not os.path.isdir(lp(self.cfg.dest)):
                raise Dest("the destination is not there")
            with dest():
                os.makedirs(lp(d), exist_ok=True)
            self.made.add(d)

    def flight(self, part):
        """The copy under way, named in the state folder before it exists: the next run removes a dead run's."""
        with open(os.path.join(self.cfg.state, "inflight"), "w", encoding="utf-8") as f:
            f.write(part)
        return part

    def clean_parts(self):
        note = os.path.join(self.cfg.state, "inflight")
        try:
            with open(note, encoding="utf-8") as f:
                part = f.read().strip()
        except OSError:
            return
        inside = os.path.normcase(os.path.abspath(part)).startswith(os.path.normcase(self.cfg.dest) + os.sep)
        if PART.search(part) and inside and os.path.lexists(lp(part)):
            with contextlib.suppress(OSError):
                os.remove(lp(part))
                self.say(f"removed the part an earlier run left: {os.path.relpath(part, self.cfg.dest)}")
        with contextlib.suppress(OSError):
            os.remove(note)

    def drop_part(self, part):
        with contextlib.suppress(OSError):
            os.remove(lp(part))

    def probe(self):
        """Whether the destination hard-links: tried in a folder of its own, removed again."""
        d = os.path.join(self.cfg.dest, f".probe-{os.getpid()}")
        a, b = os.path.join(d, "a"), os.path.join(d, "b")
        try:
            os.mkdir(d)
            with open(a, "wb") as f:
                f.write(b"link?")
            os.link(a, b)
            return os.path.samefile(a, b)
        except OSError:
            return False
        finally:
            for p in (b, a):
                with contextlib.suppress(OSError):
                    os.remove(p)
            with contextlib.suppress(OSError):
                os.rmdir(d)

    def history_path(self, key, corrupt=False):
        p = os.path.join(self.cfg.dest, "history", self.day, *key.split("/")) + (".corrupt" if corrupt else "")
        q, n = p, 1
        while os.path.lexists(lp(q)):  # (the day's earlier one keeps the name)
            n += 1
            q = f"{p}.{n}"
        return q

    def retire(self, key, dst, dst_st, row):
        """What the destination holds at dst goes to history before its place is taken, and out of the index of
        current/ into that of history, with its hash where the index was sure of it (else the scrub's first reading
        of it there records one)."""
        if dst_st is not None:
            with dest():
                q = self.history_path(key, corrupt=bool(row and row.bad == "mismatch"))
                self.folder_for(q)
                os.replace(lp(dst), lp(q))
            known = row is not None and not row.bad and row.verified > 0 and row.size == dst_st.st_size
            self.db.execute("INSERT OR REPLACE INTO hist(path, size, sha256, moved, verified, bad) VALUES(?,?,?,?,?,NULL)",
                            (os.path.relpath(q, os.path.join(self.cfg.dest, "history")).replace(os.sep, "/"), dst_st.st_size,
                             row.sha if known else None, self.clock(), row.verified if known else 0))
            self.t["hist"] += 1
            self.detail("history", f"{key} -> {os.path.relpath(q, self.cfg.dest)}")
        elif row and not row.bad:
            self.detail("missing", f"{key} was not in the destination any more")
        if row:
            self.db.execute("DELETE FROM files WHERE path=?", (key,))

    def make_way(self, key, dst, dst_st, row, grown=False):
        """Before a new version takes dst: the earlier one to history, or, where it only grew in a set without
        history, left for the rename to replace. The index is saved before the rename, so that it never names the
        earlier content at a path that holds the new (a run killed between the two linked a later file to it)."""
        if grown:
            self.db.execute("DELETE FROM files WHERE path=?", (key,))
        else:
            self.retire(key, dst, dst_st, row)
        if row is not None:
            self.db.commit()

    def copy(self, src, part, head=None, guard=True):
        """src into part, hashed as it is read; flushed to the disk before it is closed. (its hash, its length as
        read, the hash of its first `head` bytes: None when it is shorter or none was asked). The source is read
        whole into a local spool and closed before the destination is opened: the destination may be a slow share,
        and a source let go of half read (Guarded: Wanted) has left nothing there. guard False: a file taken as it
        is read, whose own writer must not end every copy of it."""
        h, n, first = hashlib.sha256(), 0, None
        with tempfile.SpooledTemporaryFile(max_size=SPOOL, dir=self.cfg.state) as spool:
            with (Guarded(src) if guard else reading(src)) as f:
                while b := f.read(CHUNK):
                    if head is not None and first is None and n + len(b) >= head:
                        start = h.copy()
                        start.update(b[:head - n])
                        first = start.hexdigest()
                    h.update(b)
                    n += len(b)
                    spool.write(b)
            spool.seek(0)
            with dest():
                g = open(lp(part), "wb")
            try:
                while b := spool.read(CHUNK):
                    with dest():
                        g.write(b)
                with dest():
                    g.flush()
                    os.fsync(g.fileno())
            finally:
                with dest():
                    g.close()
        return h.hexdigest(), n, hashlib.sha256().hexdigest() if head == 0 else first

    def source_sha(self, src, st):
        """The source's hash, read at the size and time of st: Busy when it changed meanwhile."""
        sha = sha_of(src, guard=True)
        now = os.stat(lp(src))
        if (now.st_size, now.st_mtime_ns) != (st.st_size, st.st_mtime_ns):
            raise Busy("changed while it was read")
        return sha

    def store(self, key, src, st, dst, dst_st, row, sha, loose=False):
        """The file into the backup at dst: linked to its content where the backup has it, else copied; what dst held
        goes to history first. loose: a file that changes at every run is taken as it is read. "link" or "copy"."""
        s = self.cfg.by_name.get(key.split("/", 1)[0])
        # (a set without history: the earlier copy needs none where the new file only adds to it, copy() says)
        grows = s is not None and not s.history and row is not None and not row.bad and dst_st is not None
        other = self.holder(sha, st.st_size, key, look=bool(self.links)) if sha and st.st_size else None
        part = part_of(dst)
        if other and self.links:
            self.flight(part)
            self.folder_for(dst)
            try:
                os.link(lp(self.cur(other[0].path)), lp(part))
            except OSError:  # (all the links its disk allows, or the file is not there: a copy instead)
                pass
            else:
                try:
                    self.make_way(key, dst, dst_st, row)
                    with dest():
                        os.replace(lp(part), lp(dst))
                except Dest:
                    self.drop_part(part)
                    raise
                lid = other[0].lid if other[0].lid is not None else other[1]
                self.db.execute("UPDATE files SET lid=? WHERE rowid=?", (lid, other[1]))
                # (the content was not read again: its last check stands)
                self.record(key, st, sha, lid, other[0].verified, linked=1)
                return "link"
        self.flight(part)
        self.folder_for(dst)
        try:
            got, n, start = self.copy(src, part, row.size if grows else None, not loose)
            if not loose:
                now = os.stat(lp(src))
                if (now.st_size, now.st_mtime_ns) != (st.st_size, st.st_mtime_ns) or (sha and got != sha):
                    raise Busy("changed while it was copied")
            with dest():
                if sha_of(part) != got:  # (read back on the length that was copied)
                    raise OSError("the copy read back differs from what was written")
                os.utime(lp(part), ns=(st.st_atime_ns, st.st_mtime_ns))
            self.make_way(key, dst, dst_st, row, grown=grows and n >= row.size and start == row.sha)
            with dest():
                os.replace(lp(part), lp(dst))
        except BaseException:
            self.drop_part(part)
            raise
        if st.st_nlink > 1 and st.st_ino and not loose:
            self.seen[(st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)] = got
        if other:
            self.t["dup"] += 1
            self.t["dup_b"] += n
        self.record(key, st, got, size=n)
        return "copy"

    def dest_stat(self, dst, expected=False):
        """os.stat of a file of the destination; None when it is not there. expected: the index says it is. Then a
        destination that is itself not there (a share that dropped) has no missing file: Away ends the run, and
        nothing is recorded of a file that could not be looked at."""
        try:
            with dest():
                return os.stat(lp(dst))
        except Dest as e:
            if not isinstance(e.__cause__, (FileNotFoundError, NotADirectoryError)):
                raise
        if expected and not os.path.isdir(lp(self.current)):
            raise Away("the destination does not answer any more")
        return None

    def put_once(self, key, src, st, row, loose=False):
        dst = self.cur(key)
        dst_st = self.dest_stat(dst, expected=row is not None)
        if loose:
            return self.store(key, src, st, dst, dst_st, row, None, loose=True)
        ident = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) if st.st_nlink > 1 and st.st_ino else None
        sha = self.seen.get(ident)
        # (a file the destination has at the source's size and time, unknown to the index or known otherwise: copied
        # by a run that was killed before its index was saved, or the index was rebuilt. Read there, not copied again)
        adopt = (dst_st is not None and dst_st.st_size == st.st_size and abs(dst_st.st_mtime - st.st_mtime) <= 2
                 and (row is None or row.bad is None))
        if sha is None and (adopt or (row and row.size == st.st_size) or
                            self.db.execute("SELECT 1 FROM files WHERE size=? LIMIT 1", (st.st_size,)).fetchone()):
            sha = self.source_sha(src, st)  # (only where the same size is known: a new size is hashed by its copy)
            if ident:
                self.seen[ident] = sha
        if sha and dst_st is not None:
            known = row is not None and row.sha == sha and not row.bad
            if known and row.verified:  # (touched: the same content at a new time)
                self.db.execute("UPDATE files SET size=?, mtime=? WHERE path=?", (st.st_size, st.st_mtime_ns, key))
                self.tick()
                return "same"
            if adopt or known:  # (known from an index that was not checked: the file says)
                with dest():
                    there = sha_of(dst)
                if there == sha:
                    self.record(key, st, sha)
                    return "same"
        return self.store(key, src, st, dst, dst_st, row, sha)

    def put(self, key, src, st, row, loose=False):
        """One new or changed file: "copy", "link" or "same". Busy when it changed or went twice while read; loose:
        it is taken as it is read (do_set: it changed at every run)."""
        for again in (False, True):
            try:
                return self.put_once(key, src, st, row, loose)
            except (Busy, FileNotFoundError) as e:
                if again or isinstance(e, Wanted):  # (wanted by another program: not opened again under its hands)
                    raise Busy(str(e) if isinstance(e, Busy) else "went while it was read") from e
                try:
                    st = os.stat(lp(src))
                except OSError:
                    raise Busy("went while it was read") from e

    def attempt(self, key, n, action):
        """One file's step with its outcome counted, and returned: "copy", "link", "same"; "busy" (left for the next
        run) or "fail"."""
        t = self.t
        try:
            what = action()
        except (Busy, Unavailable) as e:
            t["skip"] += 1
            self.detail("busy", f"{key} {e}: next run")
            return "busy"
        except Dest as e:
            self.refused(key, e)
        except OSError as e:
            self.problem(f"{key}: cannot be read ({e.strerror or e})")
        except (Away, sqlite3.Error):
            raise
        except Exception as e:  # (what nobody expected of one file fails that file, not the run: the second review)
            self.problem(f"{key}: {type(e).__name__}: {e}")
            if self.log:
                self.log.write(traceback.format_exc())
        else:
            t[what] += 1
            if what != "same":
                t[what + "_b"] += n
                self.detail(what, key)
            return what
        return "fail"

    def refused(self, key, e):
        """The destination refused a file: counted; a destination that went (a share dropped) ends the run instead
        of failing every file after it."""
        self.problem(f"{key}: the destination: {e}")
        self.dest_fails += 1
        if self.dest_fails >= 10 or not os.path.isdir(lp(self.cfg.dest)):
            raise Away("the destination does not answer any more") from e

    # ------------------------------------------------------------------ the sets
    def units(self, s):
        """[(unit, folder)] of a set: ("", root) for a tree; else each checkout by its name, with its reports/ or
        data/, or itself for its uncommitted work. The checkouts are the folders `depth` levels under the root (2:
        named <folder>+<checkout>), or the root itself where it is one."""
        if not os.path.isdir(lp(s.root)):
            raise Unavailable(f"{s.root} is not there")
        if s.mode == "tree":
            return [("", s.root)]
        sub, mark = s.folder or "", "tools" if s.folder else ".git"
        if os.path.exists(os.path.join(s.root, mark)):
            found = [(os.path.basename(s.root), s.root)]
        else:
            found = [("", s.root)]
            for _ in range(s.depth):
                below = []
                for name, folder in found:
                    try:
                        with os.scandir(lp(folder)) as it:
                            names = sorted(e.name for e in it if e.is_dir(follow_symlinks=False) and not e.is_junction())
                    except OSError as e:
                        if not name:
                            raise Unavailable(f"{s.root} cannot be listed ({e.strerror or e})") from e
                        continue
                    below += [(f"{name}+{n}" if name else n, os.path.join(folder, n)) for n in names]
                found = below
        out = []
        for name, folder in found:
            if (not s.skip.hit(name, name) and os.path.exists(os.path.join(folder, mark))
                    and os.path.isdir(os.path.join(folder, sub))):
                self.where[(s.name, name)] = folder
                out.append((name, os.path.join(folder, sub) if sub else folder))
        return out

    def published(self, st):
        """Whether a checkout's file is a link into the machine cache: the same file as one there, by identity
        (more links alone do not say whose). The cache's files are looked at once a run."""
        if st.st_nlink < 2:
            return False
        if self.ids is None:
            if not self.cfg.cache or not os.path.isdir(self.cfg.cache):
                raise NoCache(f"the machine cache ({self.cfg.cache or 'TRAMDATA_CACHE is not set'}) is not there: "
                              "a link into it cannot be told from a local file")
            self.ids = set()
            for sub in CACHE_CONTENT:
                d = os.path.join(self.cfg.cache, sub)
                if os.path.isdir(d):
                    self.ids.update((c.st_dev, c.st_ino) for _, _, c in walk(d, Globs(), Globs()))
        return (st.st_dev, st.st_ino) in self.ids

    def work(self, s, unit, root, entries, gen, links, hidden):
        """A checkout's uncommitted work into the scan: its untracked files that git does not ignore, as files; and
        its changes against HEAD as a patch that is made, not found (gen: its size, hash and maker). Nothing is
        written in the checkout: `git diff` would refresh its index file, also for a plan and with
        GIT_OPTIONAL_LOCKS=0 (a file touched and not changed makes it), so the patch is diff-index's, which reads."""
        git = shutil.which("git")
        if not git:
            raise Unavailable("git is not on PATH")
        env = {**os.environ, **QUIET}
        try:
            r = subprocess.run([git, "-C", root, "ls-files", "--others", "--exclude-standard", "-z"], capture_output=True,
                               env=env, timeout=900, stdin=subprocess.DEVNULL)
            head = subprocess.run([git, "-C", root, "rev-parse", "HEAD", "--abbrev-ref", "HEAD"], capture_output=True,
                                  env=env, timeout=60, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Unavailable(f"git did not answer in {root} ({e})") from e
        if r.returncode or head.returncode:
            why = (r.stderr or head.stderr).decode("utf-8", "replace").strip().splitlines() or ["no reason given"]
            raise Unavailable(f"git refused in {root} ({why[-1]})")
        targets = {}  # (a folder of the checkout: where it points when it is a link, else None)
        for rel in r.stdout.decode("utf-8", "surrogateescape").split("\0"):
            if not rel or s.exclude.takes(rel) or (s.include and not s.include.takes(rel)):
                continue
            if s.secret.takes(rel):
                hidden.append(rel)
                continue
            parts = rel.rstrip("/").split("/")
            for i in range(1, len(parts) + 1):  # (git walks through a junction as through a folder: the backup does not)
                at = "/".join(parts[:i])
                if at not in targets:
                    targets[at] = link_target(os.path.join(root, *parts[:i]))
                if targets[at] is not None:
                    if (at, targets[at]) not in links:
                        links.append((at, targets[at]))
                    break
            else:
                path = os.path.join(root, *parts)
                with contextlib.suppress(OSError):
                    if stat_.S_ISREG(os.lstat(lp(path)).st_mode) and not PART.search(rel):
                        entries[f"{s.name}/{unit}/untracked/{rel}"] = (path, os.stat(lp(path)))
        first = ("# git diff-index -p --binary HEAD at " + " ".join(head.stdout.decode("utf-8", "replace").split()) + "\n").encode()

        def make(to=None):
            """(size, hash) of the patch, written to `to` when given; (0, None) for no change."""
            p = subprocess.Popen([git, "-C", root, "diff-index", "-p", "--binary", "--no-color", "--no-ext-diff", "HEAD"],
                                 env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            h, n, f = hashlib.sha256(first), len(first), None
            try:
                b = p.stdout.read(CHUNK)
                if not b:
                    n = 0
                elif to:
                    f = open(to, "wb")
                    f.write(first)
                while b:
                    h.update(b)
                    n += len(b)
                    if f:
                        f.write(b)
                    b = p.stdout.read(CHUNK)
            finally:
                if f:
                    f.close()
                p.stdout.close()
                if p.wait():
                    raise Unavailable(f"git diff-index HEAD failed in {root}")
            return n, h.hexdigest() if n else None

        n, sha = make()
        if n:
            gen[f"{s.name}/{unit}/{PATCH}"] = (n, sha, make)

    def cache_known(self):
        """Whether there is a machine cache to tell a link into it by (a tree's count of its own files needs none)."""
        return self.ids is not None or bool(self.cfg.cache and os.path.isdir(self.cfg.cache))

    def source_of(self, key):
        """Where the file of an index path lies in its source, by the config and the checkouts this run found; None
        when there is no such file (a set no longer in the config, a checkout that went, a patch, a release's file)."""
        name, _, rest = key.partition("/")
        s = self.cfg.by_name.get(name)
        if s is None or s.mode in ("git", "release"):
            return None
        rest = unstored(rest)
        if s.mode == "tree":
            return os.path.join(s.root, *rest.split("/"))
        unit, _, rel = rest.partition("/")
        base = self.where.get((name, unit))
        if base is None:
            return None
        if s.mode == "work":
            return os.path.join(base, *rel.split("/")[1:]) if rel.startswith("untracked/") else None
        return os.path.join(base, s.folder, *rel.split("/"))

    def vanished(self, name, unit):
        """Whether a checkout that is not there any more is gone for good: at its gone_runs-th run without it, and
        gone_hours after the first (a worktree being moved, a parent listed while a disk came up, are back by then)."""
        now = self.clock()
        r = self.db.execute("SELECT first, runs FROM gone WHERE aset=? AND unit=?", (name, unit)).fetchone()
        first, runs = (r[0], r[1] + 1) if r else (now, 1)
        gone = runs >= self.cfg.gone_runs and now - first >= self.cfg.gone_hours * 3600
        if not self.plan:
            if gone:
                self.db.execute("DELETE FROM gone WHERE aset=? AND unit=?", (name, unit))
            else:
                self.db.execute("INSERT OR REPLACE INTO gone VALUES(?,?,?,?)", (name, unit, first, runs))
        return gone

    def do_set(self, s):
        t = self.table(s.name)
        rows = self.rows(s.name)
        entries, gen, lost = {}, {}, []
        try:
            units = self.units(s)
            for unit, folder in units:
                under, links, hidden = [], [], []
                at = f"{s.name}/{unit}/" if unit else f"{s.name}/"
                try:
                    if s.mode == "work":
                        self.work(s, unit, folder, entries, gen, links, hidden)
                    elif unit and link_target(folder) is not None:
                        # (a checkout's raw/ or data/ that is a junction to another checkout's: that one's own)
                        links.append(("", link_target(folder)))
                    else:
                        for rel, path, st in walk(folder, s.include, s.exclude, self.avoid, under, links=links,
                                                  secret=s.secret, hidden=hidden):
                            # (a link into the machine cache is the store's file: no checkout's own, a clone's under
                            # reports/ neither. A reports set without a cache takes all it finds)
                            if s.mode != "tree" and (s.mode == "local" or self.cache_known()) and self.published(st):
                                t["left"] += s.mode == "reports"  # (said for reports: a local set is nothing else)
                                continue
                            entries[at + rel] = (path, st)
                            if s.mode == "tree" and self.cache_known():
                                own = not self.published(st)
                                t["own" if own else "cached"] += 1
                                t["own_b"] += st.st_size * own
                except NoCache:
                    raise  # (every checkout of the set is judged by the cache)
                except Unavailable as e:
                    if not unit:
                        raise
                    under.append(("", str(e)))  # (a checkout that cannot be read: its files are not gone)
                if links and at + LINKS not in entries:
                    gen[at + LINKS] = made_of(links_text(links))
                t["secret"] += len(hidden)
                for d in hidden:
                    self.detail("kept out", at + d)
                for d, why in under:
                    lost.append(f"{unit}/{d}".strip("/"))
                    if d and s.unreadable.takes(d):  # (another user's folder: the config says so, and it is said here)
                        t["denied"] += 1
                        (self.say if self.plan else lambda ln: self.detail("unreadable", ln.strip()))(
                            f"  {s.name}/{lost[-1]} cannot be read ({why}), as the config expects: left out")
                    else:
                        self.problem(f"{s.name}/{lost[-1]} cannot be read ({why}): what the backup holds of it is left as it is")
            if s.mode == "tree" and rows and not entries and not os.listdir(lp(s.root)):
                raise Unavailable(f"{s.root} is empty while the backup holds {len(rows)} files of it (a disk that is "
                                  "not mounted reads so)")
        except Unavailable as e:
            self.problem(f"{s.name}: {e}: nothing of it is changed")
            return
        for key in [k for k in entries if not k.isascii()]:
            try:
                key.encode("utf-8")
            except UnicodeEncodeError:  # (a lone surrogate: no index, log or screen takes the name; the run goes on)
                del entries[key]
                self.problem(f"{key.encode('utf-8', 'backslashreplace').decode()}: its name is not valid Unicode: not copied")
        for key in [k for k in entries if ODD.search(k)]:
            if stored(key) not in entries:
                entries[stored(key)] = entries.pop(key)
                t["odd"] += 1
                self.detail("escaped", f"{key!r} is stored as {stored(key)}")
        late = {} if self.plan and not rows else dict(self.db.execute(
            "SELECT path, runs FROM late WHERE path >= ? AND path < ?", (s.name + "/", s.name + "0")))
        now, todo, made = self.clock(), [], []
        for key, (path, st) in entries.items():
            t["files"] += 1
            t["bytes"] += st.st_size
            row = rows.get(key)
            # (skipped at the runs before: this time it is taken as it is read, whatever it does meanwhile)
            loose = late.get(key, 0) + 1 >= self.cfg.patience
            if row and row.size == st.st_size and row.mtime == st.st_mtime_ns:
                t["same"] += 1
            elif 0 <= now - st.st_mtime < self.cfg.settle and not loose:
                t["skip"] += 1
                self.detail("recent", f"{key} changed in the last {self.cfg.settle:.0f} s: next run")
                self.later(key)
            else:
                todo.append((key, path, st, row, loose))
        for key, (n, sha, make) in gen.items():  # (a patch is known by its content: it has no file to look at)
            t["files"] += 1
            t["bytes"] += n
            row = rows.get(key)
            if row and row.sha == sha and not row.bad:
                t["same"] += 1
            elif self.plan:
                t["copy"] += 1
                t["copy_b"] += n
                self.detail("copy", key)
            else:
                made.append((key, n, make, row))
        live, went, gone = {u for u, _ in units}, {}, []
        for key in rows:
            if key in entries or key in gen:
                continue
            rest = key[len(s.name) + 1:]
            if any(not d or rest == d or rest.startswith(d + "/") for d in lost):
                continue
            unit = rest.split("/", 1)[0]
            if s.mode != "tree" and unit not in live:
                went.setdefault(unit, []).append(key)
            else:
                gone.append(key)
        for unit, keys in went.items():
            if self.vanished(s.name, unit):
                gone += keys
            else:
                t["wait"] += len(keys)
        if s.mode != "tree" and not self.plan:
            self.db.executemany("DELETE FROM gone WHERE aset=? AND unit=?", [(s.name, u) for u in live])
        if self.plan:
            self.cands += [(t, *c[:4]) for c in todo]
            t["hist"] += len(gone)
            for key in gone:
                self.detail("history", key)
            return
        self.db.executemany("DELETE FROM late WHERE path=?", [(k,) for k in late if k not in entries])
        for key, path, st, row, loose in todo:
            got = self.attempt(key, st.st_size, lambda: self.put(key, path, st, row, loose))  # noqa: B023 (called at once)
            if got == "busy":
                self.later(key)
            elif key in late and not loose and got != "fail":  # (a file once taken as it is read stays so)
                self.db.execute("DELETE FROM late WHERE path=?", (key,))
        staged = os.path.join(self.cfg.state, f"staged-{os.getpid()}")
        for key, n, make, row in made:
            def patch():
                make(staged)  # noqa: B023 (called at once)
                dst = self.cur(key)  # noqa: B023
                return self.store(key, staged, os.stat(staged), dst, self.dest_stat(dst, row is not None), row, None)  # noqa: B023
            try:
                self.attempt(key, n, patch)
            finally:
                with contextlib.suppress(OSError):
                    os.remove(staged)
        lower = {k.lower() for k in entries} if gone else ()
        for key in gone:
            dst = self.cur(key)
            try:
                with dest():
                    if key.lower() in lower:
                        # (renamed in its letters' case only: where the destination does not tell the two apart, the
                        # file under the new name is this one, and stays)
                        new = next(k for k in entries if k.lower() == key.lower())
                        if os.path.exists(lp(self.cur(new))) and os.path.samefile(lp(dst), lp(self.cur(new))):
                            self.db.execute("DELETE FROM files WHERE path=?", (key,))
                            continue
                # (not there while the destination itself is not: Away, and the row stays for the run that can move it)
                self.retire(key, dst, self.dest_stat(dst, expected=True), rows[key])
                self.tick()
            except Dest as e:
                self.refused(key, e)
        self.db.commit()
        self.line(t)

    def later(self, key):
        """A file left for the next run, counted: at its `patience`-th run in a row it is copied as it is read."""
        if not self.plan:
            self.db.execute("INSERT INTO late VALUES(?, 1) ON CONFLICT(path) DO UPDATE SET runs = runs + 1", (key,))

    def release(self, s):
        """The newest release's files, once per tag: asked of GitHub only while the index lacks one of them."""
        t = self.table(s.name)
        rows = self.rows(s.name)
        if self.plan:
            held = sorted({k.split("/")[1] for k in rows})
            self.say(f"{s.name:<{NAME}}the newest release of {s.root}: asked by a run (held: {', '.join(held) or 'none'})")
            return
        tmp = os.path.join(self.cfg.state, f"release-{os.getpid()}")
        try:
            tag, files = self.fetch.latest(s.root)
            if tag is None:
                self.say(f"{s.name:<{NAME}}the repository has no release")
                return
            folder = re.sub(r"[^\w.-]", "_", tag)
            need = [(n, z) for n, z in files if (r := rows.get(f"{s.name}/{folder}/{n}")) is None or r.size != z or r.bad]
            t["files"], t["bytes"] = len(files), sum(z for _, z in files)
            t["same"] = len(files) - len(need)
            if need:
                self.fetch.download(s.root, tag, tmp)
            for n, _ in need:
                key, path = f"{s.name}/{folder}/{n}", os.path.join(tmp, n)
                self.attempt(key, os.path.getsize(path), lambda: self.put(key, path, os.stat(path), rows.get(key)))  # noqa: B023
        except (Unavailable, OSError) as e:  # (no gh, no network, a refusal: the night's backup does not fail for it)
            t["skip"] += 1
            self.say(f"{s.name:<{NAME}}skipped: {e}")
            return
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.db.commit()
        self.line(t)

    def judge_plan(self):
        """A plan's files to copy, told apart without a destination: a file is a duplicate when its content is in the
        index or in an earlier file of the plan. Only files that share their size with another can be, and only
        those are read (once per file, however many links it has); --fast reads none and goes by name and size."""
        by = {}
        for c in self.cands:
            by.setdefault(c[3].st_size, []).append(c)
        read = 0
        for n, group in by.items():
            idents = [(st.st_dev, st.st_ino) if st.st_nlink > 1 and st.st_ino else key for _, key, _, st, _ in group]
            known = {r[0]: r[1] for r in self.db.execute("SELECT sha256, path FROM files WHERE size=? AND bad IS NULL", (n,))}
            names = {p.rsplit("/", 1)[-1].lower() for p in known.values()}
            compare = n > 0 and (len(set(idents)) > 1 or known)
            shas, have = {}, set(known)
            for (t, key, path, st, row), ident in zip(group, idents):
                self.t = t
                name = key.rsplit("/", 1)[-1].lower()
                if compare and not self.fast and ident not in shas:
                    try:
                        shas[ident] = sha_of(path, guard=True)
                        read += st.st_size
                    except Busy as e:  # (a run would leave it for the next: so does the plan)
                        t["skip"] += 1
                        self.detail("busy", f"{key} {e}")
                        continue
                    except OSError:
                        shas[ident] = None
                sha = shas.get(ident)
                if sha is None:  # (not read: the same file by identity, or with --fast the same name at this size)
                    dup = n > 0 and (ident in have or (self.fast and name in names))
                    have.add(ident)
                    names.add(name)
                else:
                    if row and row.sha == sha and not row.bad:
                        t["same"] += 1
                        continue
                    dup = sha in have
                    have.add(sha)
                kind = "link" if dup else "copy"
                t[kind] += 1
                t[kind + "_b"] += n
                self.detail("duplicate" if dup else "copy", key)
        return read

    # ------------------------------------------------------------------ the scrub
    def scrub(self):
        t = self.table("(scrub)")
        get = lambda where, *a: [Row(*r) for r in self.db.execute(f"SELECT {COLUMNS} FROM files WHERE {where}", a)]  # noqa: E731
        bad = get("bad IS NOT NULL ORDER BY path")
        todo, old, used, groups = [], [], 0, set()

        def firsts():
            for r in get("bad IS NULL AND verified < ? ORDER BY verified, path", self.start):
                if r.lid is not None:  # (paths linked to one file in the destination: read once)
                    if (r.lid, r.sha) in groups:
                        continue
                    groups.add((r.lid, r.sha))
                yield r.verified, 0, r.size, r

        if self.cfg.scrub > 0:
            past = self.db.execute("SELECT verified, 1, size, path, sha256 FROM hist WHERE bad IS NULL AND verified < ? "
                                   "ORDER BY verified, path", (self.start,)).fetchall()
            # (current/ and history/ in one turn: whichever was read longest ago)
            for _, kind, n, *r in heapq.merge(firsts(), past, key=lambda x: x[:2]):
                if (todo or old) and used + n > self.cfg.scrub:
                    break
                if kind:
                    old.append((n, *r))
                else:
                    todo.append(r[0])
                used += n
        for r in todo:
            try:
                with dest():
                    got = sha_of(self.cur(r.path))
            except Dest as e:
                if not isinstance(e.__cause__, (FileNotFoundError, NotADirectoryError)):
                    self.refused(r.path, e)
                    continue
                if not os.path.isdir(lp(self.current)):  # (the destination went: none of its files is "missing")
                    raise Away("the destination does not answer any more") from e
                got = None
            same = [r] if r.lid is None else get("lid=? AND sha256=? AND bad IS NULL", r.lid, r.sha)
            t["verified"] += 1
            t["verified_b"] += r.size
            if got == r.sha:
                fine, lost = self.names(r, same) if len(same) > 1 else ([r], [])
                self.db.executemany("UPDATE files SET verified=? WHERE path=?", [(self.clock(), m.path) for m in fine])
                for m, why in lost:
                    self.db.execute("UPDATE files SET bad=? WHERE path=?", (why, m.path))
                    bad.append(m._replace(bad=why))
                continue
            why = "mismatch" if got else "missing"
            for m in (same if got else [r]):  # (a damaged file is damaged under each of its names; a missing name is one)
                self.db.execute("UPDATE files SET bad=? WHERE path=?", (why, m.path))
                bad.append(m._replace(bad=why))
        for r in bad:
            why = "does not hold what was copied" if r.bad == "mismatch" else "is missing in the destination"
            try:
                mended, said = self.repair(r)
            except (Away, sqlite3.Error):
                raise
            except Exception as e:
                mended, said = False, f"copying it again failed ({getattr(e, 'strerror', None) or e})"
            if mended:
                t["repaired"] += 1
                self.say(f"  {r.path} {why}: {said}")
            else:
                self.problem(f"{r.path} {why}: {said}")
        read = lost = 0
        for n, path, sha in old:
            try:
                with dest():
                    got = sha_of(os.path.join(self.cfg.dest, "history", *path.split("/")))
            except Dest as e:
                if not isinstance(e.__cause__, (FileNotFoundError, NotADirectoryError)):
                    self.refused("history/" + path, e)
                    continue
                if not os.path.isdir(lp(self.cfg.dest)):
                    raise Away("the destination does not answer any more") from e
                got = None
            read += n
            if got is not None and sha in (None, got):  # (None: not known when it was moved; this reading is its record)
                self.db.execute("UPDATE hist SET sha256=?, verified=? WHERE path=?", (got, self.clock(), path))
                continue
            # (history has no source: said the night it is found, counted in the run's last line after)
            lost += 1
            self.db.execute("UPDATE hist SET bad=? WHERE path=?", ("mismatch" if got else "missing", path))
            self.problem(f"history/{path} " + ("does not hold what was moved there" if got else "is missing in the destination")
                         + ": history has no source to copy it from again")
        self.db.commit()
        if todo or bad or old:
            self.say(f"scrub: {t['verified']} files ({size(t['verified_b'])}) read again in the destination, "
                     f"{len(bad)} damaged or missing, {t['repaired']} copied again"
                     + (f"; of history {len(old)} files ({size(read)}), {lost} damaged or missing" if old else ""))

    def names(self, r, same):
        """The other names of a link group, after r's file was read and holds its content: each is looked at, since
        a name deleted in the destination was called verified with the rest (the second review of #1506). A name is
        fine when it is r's file (its identity) or holds the content itself. ([the rows that are], [(row, why not)])."""
        fine, lost = [r], []
        try:
            with dest():
                ref = os.stat(lp(self.cur(r.path)))
        except Dest:
            ref = None
        for m in same:
            if m.path == r.path:
                continue
            try:
                st = self.dest_stat(self.cur(m.path), expected=True)
                if st is None:
                    lost.append((m, "missing"))
                    continue
                if ref is not None and st.st_ino and (st.st_dev, st.st_ino, st.st_size) == (ref.st_dev, ref.st_ino, ref.st_size):
                    fine.append(m)
                    continue
                with dest():
                    got = sha_of(self.cur(m.path))
            except Dest as e:
                self.refused(m.path, e)
                continue
            if got == m.sha:
                fine.append(m)
            else:
                lost.append((m, "mismatch"))
        return fine, lost

    def history_known(self, again=False):
        """history/ listed into the index: once, for a destination written before the index knew history, and again
        by --reindex. The files found are taken unread (the scrub reads them first, and that reading is their
        record); with `again` the rows whose file is not there are dropped. How many were taken."""
        if not again and self.db.execute("SELECT 1 FROM meta WHERE key='history'").fetchone():
            return 0
        root, new, lost = os.path.join(self.cfg.dest, "history"), 0, []
        known = dict(self.db.execute("SELECT path, size FROM hist"))
        try:
            for rel, _, st in walk(root, Globs(), Globs(), lost=lost) if os.path.isdir(lp(root)) else ():
                if known.pop(rel, None) != st.st_size:
                    self.db.execute("INSERT OR REPLACE INTO hist(path, size, sha256, moved, verified, bad) VALUES(?,?,NULL,?,0,NULL)",
                                    (rel, st.st_size, self.clock()))
                    new += 1
        except (Unavailable, OSError):
            lost.append(("", ""))
        if again:
            self.db.executemany("DELETE FROM hist WHERE path=?", [(p,) for p in known
                                                                   if not any(not d or p == d or p.startswith(d + "/") for d, _ in lost)])
        if not lost:  # (else at the next run again)
            self.db.execute("INSERT OR REPLACE INTO meta VALUES('history', 1)")
        self.db.commit()
        return new

    def held(self):
        """(files, bytes, damaged) of history/, by the index."""
        with contextlib.suppress(sqlite3.Error):
            if self.db:
                return self.db.execute("SELECT COUNT(*), COALESCE(SUM(size), 0), COALESCE(SUM(bad IS NOT NULL), 0) FROM hist").fetchone()
        return 0, 0, 0

    def repair(self, r):
        """(whether a damaged or missing file is whole again, how or why not). It is copied again when its source is
        still the one that was copied: the indexed size and time, and the recorded hash. A file called missing that
        is there after all (the destination was away when it was looked for) is read, and nothing is copied."""
        dst = self.cur(r.path)
        dst_st = self.dest_stat(dst, expected=True)
        if r.bad == "missing" and dst_st is not None and dst_st.st_size == r.size:
            with dest():
                there = sha_of(dst)
            if there == r.sha:
                self.db.execute("UPDATE files SET bad=NULL, verified=? WHERE path=?", (self.clock(), r.path))
                return True, "it is there after all, and holds what was copied"
        src = self.source_of(r.path)
        try:
            st = os.stat(lp(src)) if src else None
        except OSError:
            st = None
        if st is None or (st.st_size, st.st_mtime_ns) != (r.size, r.mtime):
            return False, "its source has changed or gone since, so it is only reported"
        if self.source_sha(src, st) != r.sha:
            return False, "its source does not hold the recorded content either"
        self.store(r.path, src, st, dst, dst_st, r, r.sha)
        return True, "copied again from its unchanged source"

    # ------------------------------------------------------------------ git
    def mirror(self, s):
        self.table(s.name)
        git = shutil.which("git")
        if not git or not os.path.exists(os.path.join(s.root, ".git")):
            self.problem(f"{s.name}: {'git is not on PATH' if not git else s.root + ' is no checkout'}: no mirror fetched")
            return
        if self.plan:
            self.say(f"{s.name:<{NAME}}git mirror of {s.root}: fetched by a run")
            return
        dst, t0 = os.path.join(self.cfg.dest, "git", s.name + ".git"), self.clock()
        # (safe.directory on these command lines only: a share's files are not this user's, and git refuses them)
        there = [git, "-c", "safe.directory=*", "-C", dst]
        run = lambda cmd, check=True: subprocess.run(  # noqa: E731
            cmd, check=check, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600,
            stdin=subprocess.DEVNULL, env={**os.environ, **QUIET})
        try:
            if not os.path.isfile(os.path.join(dst, "HEAD")):
                self.folder_for(dst)
                run([git, "init", "--bare", "--quiet", dst])
                for k, v in MIRROR:
                    run(there + ["config", k, v])
                head = run([git, "-C", s.root, "symbolic-ref", "-q", "HEAD"], check=False)
                if head.returncode == 0 and head.stdout.strip():
                    run(there + ["symbolic-ref", "HEAD", head.stdout.strip()])
            # (what is on no ref, by its hash: each worktree's HEAD, since a detached worktree's commits are on no
            # branch and its uncommitted patch names one; each stash, of which refs/stash is only the newest)
            extra, names = [], set()
            for block in run([git, "-C", s.root, "worktree", "list", "--porcelain"], check=False).stdout.split("\n\n"):
                at = dict(ln.split(" ", 1) for ln in block.splitlines() if " " in ln)
                if re.fullmatch(r"[0-9a-f]{40,64}", at.get("HEAD", "")) and at.get("worktree"):
                    name = base = re.sub(r"[^\w.-]|\.\.|\.lock$|^\.|\.$", "_", os.path.basename(os.path.normpath(at["worktree"])))
                    n = 1
                    while name.lower() in names:
                        n += 1
                        name = f"{base}-{n}"
                    names.add(name.lower())
                    extra.append(f"+{at['HEAD']}:refs/worktree-heads/{name}")
            stashes = run([git, "-C", s.root, "reflog", "show", "--format=%H", "refs/stash"], check=False)
            extra += [f"+{h}:refs/stashes/{h}" for h in dict.fromkeys(stashes.stdout.split()) if re.fullmatch(r"[0-9a-f]{40,64}", h)]
            try:
                run(there + ["fetch", "--quiet", "--upload-pack", UPLOAD, s.root, "+refs/*:refs/*", *extra])
            except subprocess.CalledProcessError as e:
                if not extra:
                    raise
                run(there + ["fetch", "--quiet", s.root, "+refs/*:refs/*"])  # (the refs at least, and the failure said)
                self.problem(f"{s.name}: the worktrees' HEADs and the stashes were not fetched: {(e.stderr or '').strip()[-300:]}")
                return
        except subprocess.CalledProcessError as e:
            self.problem(f"{s.name}: git {e.cmd[5] if len(e.cmd) > 5 else 'init'} failed: {(e.stderr or e.stdout or '').strip()[-300:]}")
        except (subprocess.TimeoutExpired, OSError, Dest) as e:
            self.problem(f"{s.name}: the mirror's fetch failed: {e}")
        else:
            took = lasted(self.clock() - t0)
            self.say(f"{s.name:<{NAME}}git mirror fetched in {took}: {len(names)} worktrees' HEADs, "
                     f"{len(extra) - len(names)} stashes beside the refs" + self.fsck(s, there, run))

    def fsck(self, s, there, run):
        """A mirror's objects, all there and connected (`git fsck --connectivity-only`: no object's content is read
        again, 2 s on this repository), every "fsck_days": nothing else reads a mirror again. What to say of it."""
        key = f"fsck/{s.name}"
        last = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        if self.cfg.fsck <= 0 or (last and self.clock() - float(last[0]) < self.cfg.fsck):
            return ""
        try:
            r = run(there + ["fsck", "--connectivity-only", "--no-dangling", "--no-progress"], check=False)
        except (subprocess.TimeoutExpired, OSError) as e:
            self.problem(f"{s.name}: the mirror's check (git fsck) did not end: {e}")
            return ""
        if r.returncode:
            self.problem(f"{s.name}: git fsck finds the mirror damaged: {(r.stderr or r.stdout or '').strip()[-300:]}")
            return ""
        self.db.execute("INSERT OR REPLACE INTO meta VALUES(?, ?)", (key, self.clock()))
        return "; its objects are all there (git fsck)"

    # ------------------------------------------------------------------ a run
    def put_file(self, src, name):
        """A file of the tool's own (the index, the config, a log) into the destination's root, whole."""
        dst = os.path.join(self.cfg.dest, *name.split("/"))
        part = self.flight(part_of(dst))
        try:
            self.folder_for(dst)
            self.copy(src, part)
            with dest():
                os.replace(lp(part), lp(dst))
        except BaseException:
            self.drop_part(part)
            raise

    def remember(self, code=None, line=None):
        """The run's end for --status; without a code its start: a run that has a start and no end was killed, and
        --status says so instead of showing the run before it."""
        os.makedirs(self.cfg.state, exist_ok=True)
        path = os.path.join(self.cfg.state, "last-run.json")
        now = {"started": self.start, "ended": self.clock(), "exit": code, "line": line}
        if code is None:
            try:
                with open(path, encoding="utf-8") as f:
                    now = {**json.load(f), "running": {"started": self.start, "pid": os.getpid()}}
            except (OSError, ValueError, TypeError):
                now = {"running": {"started": self.start, "pid": os.getpid()}}
        tmp = f"{path}.{os.getpid()}.part"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(now, f)
        os.replace(tmp, path)

    def total(self, key):
        return sum(t[key] for t in self.tables)

    def damaged(self):
        with contextlib.suppress(sqlite3.Error):
            return self.db.execute("SELECT COUNT(*) FROM files WHERE bad IS NOT NULL").fetchone()[0] if self.db else 0
        return 0

    def run(self):
        """A run or a plan; its exit code."""
        t0 = time.time()
        cfg = self.cfg
        there = os.path.isdir(lp(cfg.dest))
        if self.plan:
            return self.run_plan(t0, there)
        if not there:
            line = f"backup: the destination {cfg.dest} is not there: nothing done"
            self.remember(3, line)
            print(line, file=self.out)
            return 3
        os.makedirs(cfg.state, exist_ok=True)
        held, who = lock(os.path.join(cfg.state, "backup.lock"))
        if held is None:
            print(f"backup: another run holds the lock ({who}): nothing done", file=self.out)
            return 1
        stopped, code = "", 1
        try:
            self.remember()
            os.makedirs(os.path.join(cfg.state, "logs"), exist_ok=True)
            self.log = open(os.path.join(cfg.state, "logs", f"{self.day}.log"), "a", encoding="utf-8", newline="\n",
                            errors="backslashreplace")
            self.say(f"backup: run of {time.strftime('%Y-%m-%d %H:%M', time.localtime(self.start))} to {cfg.dest}")
            self.open_index()
            self.clean_parts()
            if taken := self.history_known():
                self.say(f"history/: {taken} files of earlier runs taken into the index unread: the scrub reads them first")
            if self.links is None:
                self.links = self.probe()
            self.say("content the backup holds already is " + ("linked" if self.links else "copied: the destination makes no hard links"))
            self.header()
            try:
                for s in cfg.sets:
                    if s.mode != "git":
                        self.step(s.name, lambda: self.release(s) if s.mode == "release" else self.do_set(s))  # noqa: B023
                self.step("(scrub)", self.scrub)
                for s in cfg.sets:
                    if s.mode == "git":
                        self.step(s.name, lambda: self.mirror(s))  # noqa: B023
                self.step("(end)", self.finish)
            except Away as e:
                stopped = f"; stopped: {e}"
        except sqlite3.DatabaseError as e:
            stopped = (f"; stopped: the local index cannot be used ({e}): where it is damaged, --reindex sets it aside "
                       "and makes it again from the destination")
            if self.log:
                self.log.write(traceback.format_exc())
        except Exception as e:  # (said in the log and the status, not a traceback on a scheduler's hidden screen only)
            stopped = f"; stopped by {type(e).__name__}: {e}"
            if self.log:
                self.log.write(traceback.format_exc())
        finally:
            if self.db:
                with contextlib.suppress(sqlite3.Error):
                    self.db.commit()
            bad, (past, past_b, past_bad) = self.damaged(), self.held()
            line = (f"backup: copied {self.total('copy')} files ({size(self.total('copy_b'))}), linked {self.total('link')} "
                    f"({size(self.total('link_b'))}), {self.total('hist')} to history, {self.total('skip')} skipped, verified "
                    f"{self.total('verified')} ({size(self.total('verified_b'))}), {self.total('fail')} failed"
                    + (f", {size(self.total('dup_b'))} held twice (no links there)" if self.total("dup_b") else "")
                    + (f", {bad} damaged in the destination" if bad else "")
                    + f", in {lasted(time.time() - t0)}"
                    + (f"; history holds {past} files ({size(past_b)})" + (f", {past_bad} of them damaged" if past_bad else "")
                       if past else "") + stopped)
            code = 1 if stopped or bad or self.total("fail") else 0
            self.say(line)
            self.remember(code, line)
            if self.log:
                self.log.close()
                self.log = None
                with contextlib.suppress(Dest, OSError):  # (the day's log beside the backup, whatever the run's end)
                    self.put_file(os.path.join(cfg.state, "logs", f"{self.day}.log"), f"logs/{self.day}.log")
            with contextlib.suppress(OSError):
                os.remove(os.path.join(cfg.state, "inflight"))
            if self.db:
                self.db.close()
            os.close(held)
        return code

    def step(self, name, action):
        """A set, the scrub, a mirror or the run's end. An error nobody expected fails it, and the run goes on with
        the next: one file's odd time ended every night's run before its later sets, its scrub and its mirrors (the
        second review of #1506). A destination that went, or an index that fails, still ends the run."""
        try:
            action()
        except (Away, sqlite3.Error):
            raise
        except Exception as e:
            if self.t is None or self.t["name"] != name:
                self.table(name)
            self.problem(f"{name}: stopped by {type(e).__name__}: {e}; the run goes on")
            if self.log:
                self.log.write(traceback.format_exc())
            self.db.commit()

    def finish(self):
        """RESTORE.md, the config and the index beside the backup: what a restore without this machine needs."""
        self.table("(end)")
        cfg = self.cfg
        tmp = os.path.join(cfg.state, f"index.copy-{os.getpid()}")
        try:
            text = os.path.join(cfg.state, "RESTORE.md")
            with open(text, "w", encoding="utf-8", newline="\n") as f:
                f.write(restore_text(cfg, time.strftime("%Y-%m-%d %H:%M", time.localtime(self.start))))
            self.put_file(text, "RESTORE.md")
            self.put_file(cfg.path, "config.json")
            self.db.commit()
            with contextlib.closing(sqlite3.connect(tmp)) as copy:
                self.db.backup(copy)
            self.put_file(tmp, "index.sqlite")
        except (Dest, OSError, sqlite3.Error) as e:
            self.problem(f"the index, config or RESTORE.md did not reach the destination: {e}")
        finally:
            with contextlib.suppress(OSError):
                os.remove(tmp)

    def run_plan(self, t0, there):
        self.open_index()
        try:
            self.say(f"backup: plan against {self.cfg.dest}" + ("" if there else " (not there now: a run would end at once)")
                     + "; nothing is written")
            for s in self.cfg.sets:
                if s.mode not in ("git", "release"):
                    self.do_set(s)
            scanned = time.time() - t0
            read = self.judge_plan()
            self.header()
            for t in list(self.tables):
                self.line(t)
            for s in self.cfg.sets:
                if s.mode == "release":
                    self.release(s)
                elif s.mode == "git":
                    self.mirror(s)
            copy, dup = self.total("copy_b"), self.total("link_b")
            self.say(f"backup: plan: to copy {self.total('copy')} files ({size(copy)}), duplicates "
                     f"{'by name and size' if self.fast else 'by content'} {self.total('link')} ({size(dup)}: linked where the "
                     f"destination can, else copied too), {self.total('hist')} to history, {self.total('same')} already "
                     f"there, {self.total('skip')} skipped, {self.total('fail')} unreadable; scanned in {lasted(scanned)}"
                     + (f", {size(read)} read to compare in {lasted(time.time() - t0 - scanned)}" if not self.fast else ""))
            return 0
        finally:
            self.db.close()

    # ------------------------------------------------------------------ the index again
    def reindex(self):
        """The local index made again from the destination: its own copy of the index where the local one is lost,
        then current/ listed against it. A file the index does not know, or knows at another size, is read and
        hashed; a path whose file is not there is dropped. Parts that dead runs left are removed. What is taken
        from the index unread is marked unverified (verified 0): the index copy may be older than current/ (a run
        killed before its end), so the scrub reads those first, and nothing is linked to them or taken on their
        word before (holder, put_once)."""
        cfg = self.cfg
        if not os.path.isdir(lp(cfg.dest)):
            print(f"backup: the destination {cfg.dest} is not there: nothing done", file=self.out)
            return 3
        os.makedirs(cfg.state, exist_ok=True)
        held, who = lock(os.path.join(cfg.state, "backup.lock"))
        if held is None:
            print(f"backup: another run holds the lock ({who}): nothing done", file=self.out)
            return 1
        try:
            local, theirs = os.path.join(cfg.state, "index.sqlite"), os.path.join(cfg.dest, "index.sqlite")
            if os.path.exists(local):  # (a damaged one is set aside, never removed: the run's message sends here)
                try:
                    with contextlib.closing(sqlite3.connect(local)) as db:
                        whole = db.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok"
                except sqlite3.DatabaseError:
                    whole = False
                if not whole:
                    aside, n = f"{local}.damaged-{self.day}", 1
                    while os.path.exists(aside):
                        n += 1
                        aside = f"{local}.damaged-{self.day}.{n}"
                    os.replace(local, aside)
                    print(f"backup: the local index is damaged: set aside as {os.path.basename(aside)}", file=self.out)
            took = not os.path.exists(local) and os.path.isfile(theirs)
            if took:
                shutil.copyfile(theirs, local)
            self.open_index()
            self.table("(reindex)")
            self.db.execute("UPDATE files SET verified=0")
            known = {r[0]: r[1] for r in self.db.execute("SELECT path, size FROM files")}
            parts, lost, links, kept, read = [], [], {}, 0, 0
            now = self.clock()
            for rel, path, st in walk(self.current, Globs(), Globs(), lost=lost, parts=parts) if os.path.isdir(self.current) else ():
                if known.pop(rel, None) == st.st_size:
                    kept += 1
                    continue
                ident = (st.st_dev, st.st_ino) if st.st_nlink > 1 and st.st_ino else None
                sha, lid = links.get(ident, (None, None))
                if sha is None:
                    sha = sha_of(path)
                    read += 1
                self.db.execute(f"INSERT OR REPLACE INTO files({COLUMNS}) VALUES(?,?,?,?,?,?,?,NULL,?)",
                                (rel, st.st_size, st.st_mtime_ns, sha, st.st_mtime, now, lid, int(lid is not None)))
                if ident and ident not in links:  # (the destination's own links: one group, read once)
                    lid = self.db.execute("SELECT rowid FROM files WHERE path=?", (rel,)).fetchone()[0]
                    self.db.execute("UPDATE files SET lid=? WHERE path=?", (lid, rel))
                    links[ident] = (sha, lid)
                self.tick()
            for p in parts:
                with contextlib.suppress(OSError):
                    os.remove(lp(p))
            dropped = [p for p in known if not any(p == d or p.startswith(d + "/") for d, _ in lost)]
            self.db.executemany("DELETE FROM files WHERE path=?", [(p,) for p in dropped])
            past = self.history_known(again=True)
            self.db.commit()
            self.db.close()
            print(f"backup: index {'taken from the destination and ' if took else ''}checked against current/: {kept} files "
                  f"as indexed (unverified: the scrub reads them first), {read} read and hashed, {len(dropped)} paths dropped (not there), {len(parts)} parts removed"
                  + (f", {past} files of history/ taken unread" if past else "")
                  + (f", {len(lost)} folders could not be listed" if lost else ""), file=self.out)
            return 1 if lost else 0
        finally:
            os.close(held)


def status(cfg, out=None, now=None):
    """--status: the last run's time, age and final line; 1 when it failed, is STALE old, or no run is known. A run
    that started and did not end (killed, the machine went down) is a failed run, whatever the one before it was;
    one that is going now (it holds the lock) is said, with the last that ended."""
    out, now = out or sys.stdout, now or time.time()
    when = lambda t: time.strftime("%Y-%m-%d %H:%M", time.localtime(t))  # noqa: E731
    try:
        with open(os.path.join(cfg.state, "last-run.json"), encoding="utf-8") as f:
            last = json.load(f)
        going = float(last["running"]["started"]) if last.get("running") else None
        ended = (float(last["ended"]), int(last["exit"]), str(last["line"])) if "ended" in last else None
    except (OSError, ValueError, KeyError, TypeError):
        print(f"backup: no run is recorded in {cfg.state}", file=out)
        return 1
    if going is not None:
        held, who = lock(os.path.join(cfg.state, "backup.lock"))
        if held is not None:  # (nothing holds the lock: that run is dead)
            os.close(held)
            print(f"backup: the run started {when(going)} did not end (killed, or the machine went down): a failed run"
                  + (f"; the last that ended, {when(ended[0])}: exit {ended[1]}" if ended else ""), file=out)
            return 1
        print(f"backup: a run started {when(going)} is going ({who})", file=out)
        if ended is None:
            return 0
    age = now - ended[0]
    old = age > STALE
    print(f"backup: last run {when(ended[0])}, {lasted(age)} ago" + (f" (over {STALE // 3600} h: a night was missed)" if old else "")
          + f", exit {ended[1]}: {ended[2]}", file=out)
    return 1 if ended[1] or old else 0


def main(argv=None, out=None, **kw):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], usage=__doc__.split("\n\n")[1])
    ap.add_argument("--config")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--reindex", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    out = out or sys.stdout
    try:
        if a.plan + a.status + a.reindex > 1 or (a.fast and not a.plan):
            raise Usage("one of --plan, --status, --reindex; --fast goes with --plan")
        path = a.config or default_config()
        if not path:
            raise Usage("no config: --config PATH, or set TRAM_BACKUP or TRAMDATA_CACHE (the tool's docstring has an example)")
        cfg = Config(path)
        if a.status:
            return status(cfg, out)
        job = Backup(cfg, out, plan=a.plan, fast=a.fast, verbose=a.verbose, **kw)
        polite()  # (a plan too: it reads what shares a size to compare, 21 GB of the first one)
        return job.reindex() if a.reindex else job.run()
    except Usage as e:
        print(f"backup: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if s:  # (None under pythonw; file names are not cp1252)
            s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
