# SPDX-License-Identifier: AGPL-3.0-or-later
"""Does a build step give the same data on another machine? The step as it is here and on a machine that differs (#1618).

    python -P -E tools/other_machine.py city_heads.py                    # one step, its arguments in quotes with it
    python -P -E tools/other_machine.py "dtm.py --line 23 raw/dtm/…/ZPS_OPL.gpkg" city_heads.py --seeds 1,2
    python -P -E tools/other_machine.py city_heads.py --what tree        # one of the differences alone
    python -P -E tools/other_machine.py --versions                       # this machine's libraries, processor and BLAS, and what they answer

The same commit built on Windows and on Linux differed in 1,604 of 1,824 files. What differs between two machines with the
same code and sources, each made here on purpose (`--what`, by default all four; a seed chooses which way each goes):

- `proj`: the last bit of PROJ's results. Its geocentric step works at 6.4e6 m, where a double's last bit is 9.3e-10 m.
- `libm`: the last bit of sin, cos, tan, atan2, exp, log and numpy's hypot: each system's maths library rounds its own way.
- `tree`: the order of equal keys in a spatial index (shapely's STRtree, scipy's cKDTree), packed by the compiler's sort.
- `sort`: the order of equal keys in np.argsort with no kind named: numpy sorts by the processor's vector instructions.

The runs go side by side, each on the checkout's data by hard links in a folder of its own (reports/other-machine/) and with a
data cache of its own, so nothing kept hides a difference and the checkout's data stays. Exit 1 where a file the step wrote differs.
Each file's hash as this machine wrote it is printed first: the same command on another machine, on the same data, must print the same.
Not reached here: what C calls itself, a Python number's `**` (pow) and the sines and roots inside GEOS. Write a square as a
product (tools/track_profile.py _sq) and a length as tools/ties.py hypot; `--versions` tells whether two machines' pow agree.
A step passes alone when it reads what another machine would have read alike: check the steps before it too."""
import argparse
import collections
import concurrent.futures
import contextlib
import hashlib
import json
import math
import os
import shlex
import shutil
import subprocess
import sys
import sysconfig

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "other-machine")
WHAT = ("proj", "libm", "tree", "sort")
ENV = "TRAM_OTHER_MACHINE"     # (what differs in a child of run(), read by its sitecustomize)
METRE, DEGREE = 2.0 ** -30, 2.0 ** -46    # the last bit of a double at 6.4e6 (m), and at 50 or 14 degrees (its double)
LINKED = ("ortho-tiles", "city-terrain")  # the cache's folders a run takes as they are: fetched photos, the city's mesh


# ---------------------------------------------------------------- the other machine
def _way(a, k):
    """-1, 0 or 1 for each value, by its bits and k: the same value goes the same way each time."""
    import numpy as np
    with np.errstate(over="ignore"):
        x = np.atleast_1d(np.asarray(a, np.float64)).view(np.uint64) ^ np.uint64(k * 7919 + 1)
        for shift, by in ((29, 0x9E3779B97F4A7C15), (32, 0xBF58476D1CE4E5B9)):
            x = x * np.uint64(by)
            x ^= x >> np.uint64(shift)
    return ((x % np.uint64(3)).astype(np.int64) - 1).reshape(np.shape(a))


def _one(r, k, unit=None):
    """A lone number's way as _way's for an array, without one (a build asks for millions): off by the last bit, or by
    `unit`; a whole number stays: every library gives hypot(14, 0) as 14."""
    if r - r != 0 or r == int(r):
        return r
    s = (hash(r) ^ (k * 7919 + 1)) % 3 - 1
    return r + s * unit if unit else math.nextafter(r, s * math.inf) if s else r


def _proj(seed):
    import numpy as np
    import pyproj
    plain = pyproj.Transformer.transform

    def transform(self, *a, **k):
        out = []
        for i, v in enumerate(plain(self, *a, **k)):
            if isinstance(v, float):
                out.append(_one(v, seed + i, METRE if abs(v) > 1000 else DEGREE))
                continue
            w = np.asarray(v, float)
            w = w + _way(w, seed + i) * np.where(np.abs(w) > 1000, METRE, DEGREE)
            out.append(w if np.ndim(v) else float(w))
        return tuple(out)
    pyproj.Transformer.transform = transform


def _libm(seed):
    import numpy as np

    def off(r, k):
        s = _way(r, seed + k)
        exact = (s == 0) | (r == np.rint(r)) | ~np.isfinite(r)   # (a whole number: hypot(14, 0) is 14 everywhere)
        return np.where(exact, r, np.nextafter(r, np.where(s > 0, np.inf, -np.inf)))

    hypot = np.hypot

    class Off:    # (a ufunc's own attributes stay: np.hypot.reduce)
        def __init__(self, f, k):
            self.f, self.k = f, k

        def __call__(self, *a, **kw):
            r = self.f(*a, **kw)
            straight = self.f is hypot and (np.equal(a[0], 0) | np.equal(a[1], 0))    # (hypot(0, 0.5) is 0.5 everywhere)
            if isinstance(r, np.float64):
                return r if straight else np.float64(_one(float(r), seed + self.k))
            if "out" in kw or getattr(r, "dtype", None) != np.float64:
                return r
            return np.where(straight, r, off(r, self.k))

        def __getattr__(self, name):
            return getattr(self.f, name)
    for k, n in enumerate(("hypot", "arctan2", "sin", "cos", "tan", "exp", "log")):
        setattr(np, n, Off(getattr(np, n), k))
    for k, n in enumerate(("sin", "cos", "tan", "atan2", "exp", "log"), 20):
        f = getattr(math, n)
        setattr(math, n, lambda *a, _f=f, _k=seed + k: _one(_f(*a), _k))


def _sent_tree(geoms):
    """A spatial index as a worker process gets it: that process is the other machine too, with its own shapely.STRtree."""
    import shapely
    return shapely.STRtree(geoms)


def _sent_kd(data, leafsize):
    import scipy.spatial
    return scipy.spatial.cKDTree(data, leafsize)


def _tree(seed):
    import numpy as np
    import scipy.spatial
    import shapely
    import shapely.strtree
    mixed = lambda n: np.random.default_rng(seed).permutation(n)  # noqa: E731

    class STRtree(shapely.strtree.STRtree):
        """Made of the geometries in another order and answering in the caller's: only where keys are equal does it differ."""

        def __init__(self, geoms, node_capacity=10):
            own = np.array(geoms, dtype=object, copy=True).ravel()
            self._mix = mixed(len(own))
            self._seen = own[self._mix]
            super().__init__(self._seen, node_capacity)    # (it packs self.geometries)
            self._seen = own

        geometries = property(lambda self: self._seen)

        def _own(self, hits):
            hits = np.array(hits, copy=True)
            hits[-1 if hits.ndim == 2 else slice(None)] = self._mix[hits[-1] if hits.ndim == 2 else hits]
            return hits

        def query(self, *a, **k):
            return self._own(super().query(*a, **k))

        def query_nearest(self, geometry, max_distance=None, return_distance=False, exclusive=False, all_matches=True):
            hits, d = super().query_nearest(geometry, max_distance=max_distance, return_distance=True, exclusive=exclusive,
                                            all_matches=all_matches)
            return (self._own(hits), d) if return_distance else self._own(hits)

        def nearest(self, geometry):
            i = super().nearest(geometry)
            return None if i is None else self._mix[i]

        def __reduce__(self):
            return _sent_tree, (self._seen,)

    class cKDTree(scipy.spatial.cKDTree):
        def __init__(self, data, *a, **k):
            data = np.array(data, float)
            self._mix = mixed(len(data))
            super().__init__(data[self._mix], *a, **k)

        def __reduce__(self):
            return _sent_kd, (self.data[np.argsort(self._mix, kind="stable")], self.leafsize)

        def query(self, *a, **k):
            d, i = super().query(*a, **k)
            i = np.append(self._mix, self.n)[i]
            return d, i if np.ndim(i) else int(i)

        def query_ball_point(self, *a, **k):
            r = super().query_ball_point(*a, **k)
            if k.get("return_length"):
                return r
            back = lambda v: [int(self._mix[i]) for i in v]  # noqa: E731
            if isinstance(r, list):
                return back(r)
            out = np.empty(r.shape, object)
            for j in np.ndindex(r.shape):
                out[j] = back(r[j])
            return out

        def query_pairs(self, *a, **k):
            r = super().query_pairs(*a, **k)
            if isinstance(r, set):
                return {tuple(sorted((int(self._mix[i]), int(self._mix[j])))) for i, j in r}
            return np.sort(self._mix[r], axis=1)

        def query_ball_tree(self, other, *a, **k):
            out = [None] * self.n
            for i, v in enumerate(super().query_ball_tree(other, *a, **k)):
                out[self._mix[i]] = [int(other._mix[j]) for j in v]
            return out
    shapely.STRtree = shapely.strtree.STRtree = STRtree
    scipy.spatial.cKDTree = cKDTree


def _sort(seed):
    import numpy as np
    plain = np.argsort

    def argsort(a, axis=-1, kind=None, order=None, **k):
        a = np.asarray(a)
        if kind is not None or order is not None or k.get("stable") or a.ndim != 1:
            return plain(a, axis=axis, kind=kind, order=order, **k)
        mix = np.random.default_rng(seed).permutation(len(a))
        return mix[plain(a[mix], kind="stable")]
    np.argsort = argsort


def become(what):
    """This process on the other machine: `what` "proj,tree:2" (what differs, the seed). Before any tool is imported."""
    names, _, seed = what.partition(":")
    for n in names.split(","):
        {"proj": _proj, "libm": _libm, "tree": _tree, "sort": _sort}[n](int(seed or 1))


# ---------------------------------------------------------------- the runs
def python(folder):
    """A Python that becomes the other machine as ENV says, and so does each child it starts: a virtual environment over
    this one, whose sitecustomize runs once the packages are on the path."""
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", "--system-site-packages", folder], check=True)
    exe = os.path.join(folder, *(("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")))
    site = sysconfig.get_path("purelib", "venv", {"base": folder, "platbase": folder})
    with open(os.path.join(site, "sitecustomize.py"), "w", encoding="utf-8") as f:
        f.write(f"import os, sys\nif os.environ.get({ENV!r}):\n    import importlib.util as u\n"
                f"    s = u.spec_from_file_location('other_machine', {os.path.abspath(__file__)!r})\n"
                f"    m = sys.modules['other_machine'] = u.module_from_spec(s)\n    s.loader.exec_module(m)\n    m.become(os.environ[{ENV!r}])\n")
    return exe


def link(a, b):
    """Folder b as a's: a symbolic link, on Windows a junction (which needs no rights)."""
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(a, b)
    else:
        os.symlink(a, b, target_is_directory=True)


def files(folder):
    """{path under folder: (inode, size, time of change)}"""
    out = {}
    for base, _, names in os.walk(folder):
        for n in names:
            p = os.path.join(base, n)
            st = os.stat(p)
            out[os.path.relpath(p, folder).replace(os.sep, "/")] = (st.st_ino, st.st_size, st.st_mtime_ns)
    return out


def copy(folder, root=ROOT):
    """The checkout in `folder`: its files and folders linked, tools/ copied (many tools resolve their own path, and through a
    link they would write into the checkout itself), data/ a folder of hard links (a tool writes a file whole and
    puts it in the old one's place, tools/atomic.py), reports/ empty."""
    os.makedirs(os.path.join(folder, "reports"))
    for n in os.listdir(root):
        a, b = os.path.join(root, n), os.path.join(folder, n)
        if n in ("data", "reports", ".git"):
            continue
        if n == "tools":
            shutil.copytree(a, b, ignore=shutil.ignore_patterns("__pycache__"))
            continue
        link(a, b) if os.path.isdir(a) else shutil.copy2(a, b)
    if os.path.isdir(review := os.path.join(root, "reports", "review")):    # (the answered cards, which some steps read)
        shutil.copytree(review, os.path.join(folder, "reports", "review"))
    for f in files(os.path.join(root, "data")):
        b = os.path.join(folder, "data", f)
        os.makedirs(os.path.dirname(b), exist_ok=True)
        os.link(os.path.join(root, "data", f), b)


def run(exe, folder, steps, what, cache, root=ROOT):
    """The steps in `folder`, one after another, on the machine `what` ("": this one). The files they wrote, or None."""
    copy(folder, root)
    os.makedirs(cache)
    for n in LINKED if os.environ.get("TRAMDATA_CACHE") else ():
        if os.path.isdir(a := os.path.join(os.environ["TRAMDATA_CACHE"], n)):
            link(a, os.path.join(cache, n))
    env = {"OPENBLAS_NUM_THREADS": "1", **os.environ, "TRAMDATA_CACHE": cache, "PYTHONIOENCODING": "utf-8", ENV: what}
    was = files(os.path.join(folder, "data"))
    for st in steps:
        tool, *args = shlex.split(st)
        with open(os.path.join(folder, "reports", tool + ".log"), "a", encoding="utf-8") as log:
            r = subprocess.run([exe, "-P", "-E", os.path.join(folder, "tools", tool), *args], cwd=folder, env=env, stdout=log, stderr=log)
        if r.returncode:
            print(f"{what or 'as it is'}: {st} ended with {r.returncode}, see {log.name}", flush=True)
            return None
    now = files(os.path.join(folder, "data"))
    return sorted(f for f in now if now[f] != was.get(f))


# ---------------------------------------------------------------- the comparison
def walk(a, b, st, at=""):
    """What differs between two JSON values, into st: numbers (and the largest step), the rest, the first places."""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)  # noqa: E731
    if type(a) is type(b) and a == b:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(a.keys() ^ b.keys()):
            st["other"] += 1
            st["at"].append(f"{at}/{k} on one side")
        for k in a.keys() & b.keys():
            walk(a[k], b[k], st, f"{at}/{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            st["other"] += 1
            st["at"].append(f"{at} {len(a)} / {len(b)} entries")
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, st, f"{at}/{i}")
    elif num(a) and num(b):
        if a != b:
            st["numbers"] += 1
            st["most"] = max(st["most"], abs(a - b))
            st["at"].append(f"{at} {a} / {b}")
    else:
        st["other"] += 1
        st["at"].append(f"{at} {str(a)[:40]!r} / {str(b)[:40]!r}")


def differs(p, q):
    """How file q differs from p, in words; "" when they are the same bytes."""
    if not (os.path.exists(p) and os.path.exists(q)):
        return "written on one side alone"
    with open(p, "rb") as f, open(q, "rb") as g:
        a, b = f.read(), g.read()
    if hashlib.sha256(a).digest() == hashlib.sha256(b).digest():
        return ""
    if not p.endswith(".json"):
        return f"{len(a):,} / {len(b):,} bytes, not the same"
    st = collections.Counter(numbers=0, other=0)
    st["most"], st["at"] = 0.0, []
    walk(json.loads(a), json.loads(b), st)
    return (f"{st['numbers']} numbers (the most by {st['most']:.3g}) and {st['other']} others: " + "; ".join(v[:110] for v in st["at"][:4])
            if st["at"] else "the same values, written another way")


def versions():
    """What of this machine enters the build: {name: version}, for two machines side by side."""
    import importlib.metadata as md
    import platform
    out = {"python": sys.version.split()[0], "system": platform.platform(), "libc": " ".join(platform.libc_ver()),
           "processor": platform.processor() or platform.machine(), "cores": os.cpu_count()}
    with contextlib.suppress(OSError, StopIteration), open("/proc/cpuinfo", encoding="utf-8") as f:
        out["processor"] = next(ln.split(":", 1)[1].strip() for ln in f if ln.startswith("model name"))
    for n in ("numpy", "scipy", "shapely", "pyproj", "pydelatin", "Pillow", "osmium", "brotli"):
        with contextlib.suppress(md.PackageNotFoundError):
            out[n] = md.version(n)
    import numpy as np
    import pyproj
    import shapely
    simd = np.show_config(mode="dicts")
    out.update(geos=shapely.geos_version_string, proj=pyproj.proj_version_str, simd=" ".join(simd["SIMD Extensions"].get("found", [])),
               blas=" ".join(str(v) for k, v in simd["Build Dependencies"]["blas"].items() if k in ("name", "version")))
    return out


def answers():
    """What this machine's libraries answer to the same questions, a short hash each: {name: hash}. A hash the same on two
    machines clears that cause; one that is not names it."""
    import numpy as np
    import pyproj
    import scipy.linalg
    import scipy.spatial
    import shapely
    sha = lambda *a: hashlib.sha256(b"".join(np.ascontiguousarray(v).tobytes() for v in a)).hexdigest()[:12]  # noqa: E731
    r = np.random.Generator(np.random.PCG64(1618))
    x, y, a = r.uniform(-20000, 20000, 20000), r.uniform(-20000, 20000, 20000), r.uniform(-3, 3, 20000)
    out = {}
    for n in ("sin", "cos", "tan", "exp", "atan2", "hypot", "pow"):
        f, two = getattr(math, n), n in ("atan2", "hypot", "pow")
        # (C's pow, a Python number's **: squares, cubes and fourth powers, as the tools take them)
        first, second = (np.abs(x), 2.0 + np.arange(len(x)) % 3) if n == "pow" else (x, y)
        out["math." + n] = sha(np.array([f(p, q) for p, q in zip(first.tolist(), second.tolist())] if two else [f(v) for v in a.tolist()]))
        if n == "pow":
            continue   # (numpy's of a whole array is its own product)
        f = getattr(np, "arctan2" if n == "atan2" else n)
        out["numpy." + n] = sha(f(x, y) if n in ("atan2", "hypot") else f(a))
    out["PROJ"] = sha(*pyproj.Transformer.from_crs(4326, 5514, always_xy=True).transform(14.42 + x / 1e5, 50.08 + y / 1e5))
    g = shapely.points(np.round(x / 2000), np.round(y / 2000))      # (many at one place: equal keys)
    out["STRtree order"] = sha(shapely.STRtree(g).query(shapely.box(-3, -3, 3, 3)).astype("<i8"))
    out["cKDTree order"] = sha(scipy.spatial.cKDTree(shapely.get_coordinates(g)).query(np.zeros((1, 2)), 50)[1].astype("<i8"))
    out["argsort of ties"] = sha(np.argsort(np.round(x / 2000)).astype("<i8"))
    m = r.normal(size=(300, 300))
    out["BLAS product"], out["LAPACK solve"] = sha(m @ m.T), sha(np.linalg.solve(m, m[0]))
    band = np.vstack([np.full(5000, -1.0), 4 + np.abs(a[:5000])])
    out["banded solve"] = sha(scipy.linalg.solveh_banded(band, x[:5000]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("steps", nargs="*", help='build steps as tools/rebuild.py runs them, each in quotes: "dtm.py --city …"')
    ap.add_argument("--what", default=",".join(WHAT), help="what differs, comma separated (%(default)s)")
    ap.add_argument("--seeds", default="1", help="other machines to try, comma separated numbers (%(default)s)")
    ap.add_argument("--share", default="5,1", help="GB,cores each run takes in the heavy queue (%(default)s)")
    ap.add_argument("--expect", default=None, help="its time for the queue, e.g. 5m")
    ap.add_argument("--versions", action="store_true", help="this machine's libraries, processor and BLAS, and a hash of what each answers")
    a = ap.parse_args(argv)
    if a.versions:
        for k, v in {**versions(), **answers()}.items():
            print(f"{k:16} {v}")
        return 0
    if not a.steps or not set(a.what.split(",")) <= set(WHAT):
        ap.error(f"name a step; --what takes {', '.join(WHAT)}")
    from baseline_store import HeavyJob, seconds
    seeds = a.seeds.split(",")
    gb, cores = (float(v) * (1 + len(seeds)) for v in a.share.split(","))    # (the runs go side by side)
    with HeavyJob("other machine: " + " + ".join(shlex.split(s)[0][:-3] for s in a.steps), share={"gb": gb, "cores": int(cores)},
                  expect=seconds(a.expect) if a.expect else None):
        shutil.rmtree(OUT, ignore_errors=True)
        before, bad = files(os.path.join(ROOT, "data")), 0
        exe = python(os.path.join(OUT, "python"))
        with concurrent.futures.ThreadPoolExecutor(1 + len(seeds)) as ex:
            own, *got = ex.map(lambda n: run(exe, os.path.join(OUT, n), a.steps, "" if n == "own" else f"{a.what}:{n}",
                                             os.path.join(OUT, n + "-cache")), ["own", *seeds])
        if None in got:
            own = None
        for f in own or ():
            with open(os.path.join(OUT, "own", "data", f), "rb") as g:
                print(f"here    data/{f}: {hashlib.sha256(g.read()).hexdigest()[:16]}", flush=True)
        for seed, g in zip(seeds, got) if own is not None else ():
            for f in sorted({*own, *g}):
                how = differs(os.path.join(OUT, "own", "data", f), os.path.join(OUT, seed, "data", f))
                bad += bool(how)
                print(f"seed {seed}  data/{f}: {how or 'the same'}", flush=True)
        if files(os.path.join(ROOT, "data")) != before:
            print("a step wrote into the checkout's own data: it writes a file in place (tools/atomic.py)")
            own = None
    if own is None:
        return 2
    print(f"{len(own)} files written, {bad} differ on another machine ({a.what}, seeds {a.seeds})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    sys.exit(main())
