# SPDX-License-Identifier: AGPL-3.0-or-later
"""Does a build step give the same data on another machine? The step as it is here and on a machine that differs (#1618).

    python -P -E tools/other_machine.py city_heads.py                    # one step, its arguments in quotes with it
    python -P -E tools/other_machine.py "dtm.py --line 23 raw/dtm/…/ZPS_OPL.gpkg" city_heads.py --seeds 1,2
    python -P -E tools/other_machine.py city_heads.py --what tree        # one of the differences alone
    python -P -E tools/other_machine.py --versions                       # this machine's libraries, processor and BLAS, and what they answer
    python -P -E tools/other_machine.py --build [CHECKOUT]               # a build's data/ against the published: what is the machine's
    python -P -E tools/other_machine.py --build --against main --list    # against main's data, every file by name (or a folder)

The same commit built on Windows and on Linux differed in 1,604 of 1,824 files. What differs between two machines with the
same code and sources, each made here on purpose (`--what`, by default all seven; a seed chooses which way each goes):

- `proj`: the last bit of PROJ's results. Its geocentric step works at 6.4e6 m, where a double's last bit is 9.3e-10 m.
- `libm`: the last bit of sin, cos, tan, atan2, exp, log and numpy's hypot: each system's maths library rounds its own way.
- `tree`: the order of equal keys in a spatial index (shapely's STRtree, scipy's cKDTree), packed by the compiler's sort.
- `sort`: the order of equal keys in np.argsort with no kind named: numpy sorts by the processor's vector instructions.
- `geos`: the last bit of a point's place along a line (shapely's project): GEOS takes its lengths from the system's maths library.
- `parts`: the order of the parts of what two shapes share, join or leave (intersection, union, difference): the points where two
  tracks cross come in another order from GEOS on Windows and on Linux. It moved the rail heights by 20 mm.
- `blas`: the order in which OpenBLAS adds up a product or a solve: its kernel for a processor without AVX (on x86). Two
  processors with AVX2 run one kernel, so this PC and the laptop differ by OpenBLAS's build alone.

The runs go side by side, each on the checkout's data by hard links in a folder of its own (reports/other-machine/) and with a
data cache of its own, so nothing kept hides a difference and the checkout's data stays. Exit 1 where a file the step wrote differs.
Each file's hash as this machine wrote it is printed first: the same command on another machine, on the same data, must print the same.
Not reached here: what C calls itself, a Python number's `**` (pow) and GEOS's other sines and roots. Write a square as a
product (tools/track_profile.py _sq) and a length as tools/ties.py hypot; `--versions` tells whether two machines' pow agree.
A step passes alone when it reads what another machine would have read alike: check the steps before it too.

`--build` sorts a build's files against the published ones (data/MANIFEST.json, from the machine's cache) into three: the same;
the machine's alone, every difference of a kind no change of the sources or tools makes by itself (KINDS: the line ends, an
archive's headers, digits beyond a micrometre, records or triangles in another order, a stated rounding at the half, the build
ids and sizes that follow from another file); and content, with what differs in it. It reads only. Exit 1 where content differs.
What it calls content can still be a machine's: a rule that took another way at a threshold moves metres. Such a cause has to
be fixed in its tool, and the simulated machine above finds it."""
import argparse
import collections
import concurrent.futures
import contextlib
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import sysconfig

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
OUT = os.path.join(ROOT, "reports", "other-machine")
WHAT = ("proj", "libm", "tree", "sort", "geos", "parts", "blas")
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


def _geos(seed):
    """A place along a line off by the last bit, a whole number too: it is a sum of roots. The line's two ends stay."""
    import numpy as np
    import shapely
    import shapely.linear
    plain = shapely.line_locate_point

    def locate(line, other, normalized=False, **k):
        r = plain(line, other, normalized=normalized, **k)
        s = _way(r, seed + 40)
        end = (np.equal(r, 0) | np.equal(r, 1.0 if normalized else shapely.length(line)) | ~np.isfinite(r))
        v = np.where(end | (s == 0), r, np.nextafter(r, np.where(s > 0, np.inf, -np.inf)))
        return v if np.ndim(r) else np.float64(v)
    shapely.line_locate_point = shapely.linear.line_locate_point = locate


def _parts(seed):
    """The parts of a set operation's result in another order; points, lines and areas stay apart, as GEOS gives them."""
    import numpy as np
    import shapely
    from shapely.geometry.base import BaseGeometry

    def mix(g):
        if g is None or g.geom_type not in ("MultiPoint", "MultiLineString", "MultiPolygon", "GeometryCollection") or len(g.geoms) < 2:
            return g
        parts = list(g.geoms)
        by = np.random.default_rng(seed + len(parts)).permutation(len(parts))
        return type(g)([parts[i] for i in sorted(range(len(parts)), key=lambda i: (-shapely.get_dimensions(parts[i]), by[i]))])

    def mixed(f):
        def g(*a, **k):
            r = f(*a, **k)
            if r is None or isinstance(r, BaseGeometry):
                return mix(r)
            out = np.empty(r.shape, object)
            for i in np.ndindex(r.shape):
                out[i] = mix(r[i])
            return out
        return g
    for n in ("intersection", "union", "difference", "symmetric_difference"):    # (a shape's own method goes past shapely's function)
        setattr(BaseGeometry, n, mixed(getattr(BaseGeometry, n)))
        setattr(shapely, n, mixed(getattr(shapely, n)))
    for n in ("union_all", "unary_union", "intersection_all"):
        setattr(shapely, n, mixed(getattr(shapely, n)))


def become(what):
    """This process on the other machine: `what` "proj,tree:2" (what differs, the seed). Before any tool is imported."""
    names, _, seed = what.partition(":")
    for n in names.split(","):
        if n != "blas":    # (OpenBLAS reads its kernel's name as it loads: run())
            {"proj": _proj, "libm": _libm, "tree": _tree, "sort": _sort, "geos": _geos, "parts": _parts}[n](int(seed or 1))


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
    if "blas" in what.partition(":")[0].split(","):
        env["OPENBLAS_CORETYPE"] = "Nehalem"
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


# ---------------------------------------------------------------- a build against the published data
# what two machines make otherwise from the same sources and code, each with the words the report says it in
KINDS = {"ends": "line ends", "archive": "the archive's headers", "digits": "last digits", "order": "the order", "half": "rounded at the half",
         "ids": "build ids and sizes that follow from other files", "time": "how long the build took"}
ID = re.compile(r"[0-9a-f]{8,64}(\.[0-9a-f]+)?")      # (a CRC-32, a digest, a key with the place's own)
FOLLOW = {"bytes", "offset", "digest"}               # (a packed file's table: it follows what is packed)
DIGITS = 1e-6                                        # m: what PROJ's last bit moves is 1e-8 m at most
# A stored whole number that stands on a rounded place, where two machines may fall on either side of the half by one
# (docs/knowledge.md, #1618): OSM's nodes in mm (about 0.7 of 1.2 million a build) and the edges' lengths from them.
HALF = {"city.footways.json": re.compile(r"/(nodes/xy|edges/(length|xy))(/\d+)+"), "city.roads.json": re.compile(r"/(nodes/xy|edges/(length|xy))(/\d+)+")}


def tell(a, b, st, name="", at=""):
    """walk() by kind: the differences of two JSON values into st, by KINDS and `content`, with the first places of content."""
    if type(a) is type(b) and a == b:
        return
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)  # noqa: E731
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(a.keys() ^ b.keys()):
            if ID.fullmatch(k):
                st["ids"] += 1
            else:
                _content(st, f"{at}/{k} on one side")
        for k in sorted(a.keys() & b.keys()):
            if k in FOLLOW and a[k] != b[k] and not isinstance(a[k], (dict, list)):
                st["ids"] += 1
            elif k == "seconds" and a[k] != b[k]:
                st["time"] += 1
            else:
                tell(a[k], b[k], st, name, f"{at}/{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) == len(b) and a and isinstance(a[0], (dict, list)):
            one, two = ([json.dumps(v, sort_keys=True) for v in w] for w in (a, b))
            if sorted(one) == sorted(two):
                st["order"] += sum(x != y for x, y in zip(one, two))
                return
        if len(a) != len(b):
            _content(st, f"{at} {len(a)} / {len(b)} entries")
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                tell(x, y, st, name, f"{at}/{i}")
    elif num(a) and num(b):
        if a == b:    # (1 and 1.0)
            return
        if abs(a - b) < DIGITS:
            st["digits"] += 1
        elif isinstance(a, int) and isinstance(b, int) and abs(a - b) == 1 and name in HALF and HALF[name].fullmatch(at):
            st["half"] += 1
        else:
            st["numbers"] += 1
            st["most"] = max(st["most"], abs(a - b))
            _content(st, f"{at} {a} / {b}")
    elif isinstance(a, str) and isinstance(b, str) and ID.fullmatch(a) and ID.fullmatch(b):
        st["ids"] += 1
    else:
        _content(st, f"{at} {str(a)[:40]!r} / {str(b)[:40]!r}")


def _content(st, what):
    st["content"] += 1
    if len(st["at"]) < 4:
        st["at"].append(what[:110])


def _ground(a, b, st):
    """Two tiles' ground, each (bytes, layout): the same triangles in another order, or how many differ and how far the
    vertices at one place lie apart."""
    import numpy as np
    import network
    sides = []
    for p, layout in (a, b):
        V, tris, area = network.decode_tile(p, layout)
        V, rows = np.rint(V * 1000).astype(np.int64), []
        for i, (c, f) in enumerate(sorted(tris.items())):
            T = V[f].reshape(-1, 3, 3)
            turn = np.argsort(T[:, :, 0] * 10 ** 9 + T[:, :, 1], axis=1, kind="stable")    # (a triangle is the same from any corner)
            names, under = np.unique(np.append(area[c].astype(str), "") if c in area else [""], return_inverse=True)
            ids = np.array([int(hashlib.sha256(n.encode()).hexdigest()[:12], 16) for n in names])[under][:len(T)] if c in area else np.zeros(len(T), np.int64)
            rows.append(np.column_stack([np.full(len(T), i), ids, np.take_along_axis(T, turn[:, :, None], 1).reshape(-1, 9)]))
        rows = np.ascontiguousarray(np.vstack(rows))
        sides.append((collections.Counter(rows.view(f"V{rows.shape[1] * 8}").ravel().tolist()), {(x, y): z for x, y, z in V.tolist()}))
    (ta, za), (tb, zb) = sides
    if ta == tb:
        st["order"] += 1
        return
    up = [abs(z - zb[k]) for k, z in za.items() if k in zb and zb[k] != z]
    st["most"] = max(st["most"], max(up, default=0) / 1000)
    _content(st, f"{sum((ta - tb).values())} / {sum((tb - ta).values())} triangles, {len(up)} vertices higher or lower, by {max(up, default=0)} mm at most")


def _packed(a, b, st, name):
    """Two packed files of one kind (tile_file.pack), each layer in them on its own: its header by tell(), its payload as bytes."""
    import tile_file
    (ha, pa), (hb, pb) = tile_file.unpack(a), tile_file.unpack(b)
    if ha.get("layer") == "ground":
        tell({k: v for k, v in ha.items() if k != "layout"}, {k: v for k, v in hb.items() if k != "layout"}, st, name)
        if pa != pb or ha["layout"] != hb["layout"]:
            _ground((pa, ha["layout"]), (pb, hb["layout"]), st)
        return
    if "sections" in ha and "sections" in hb:
        tell(*({k: v for k, v in h.items() if k != "sections"} for h in (ha, hb)), st, name)
        la, lb = tile_file.sections(a), tile_file.sections(b)
        for k in sorted(la.keys() | lb.keys()):
            if k not in la or k not in lb:
                _content(st, f"{k} on one side")
            elif la[k] != lb[k]:
                was = st["content"]
                _packed(la[k], lb[k], st, name)
                if st["content"] > was:
                    st["layers"].append(k)
        return
    tell(ha, hb, st, name, "/" + str(ha.get("layer", "")))
    if pa != pb:
        _content(st, f"{ha.get('layer')}: {len(pa):,} / {len(pb):,} bytes")


def _line_ground(a, b, st, one, two):
    """Two lines' ground files by their layouts (lineN.ground.json), tile by tile."""
    ta, tb = ({v["name"]: (bytes_[v["offset"]:v["offset"] + v["bytes"]], v["layout"]) for v in layout["tiles"]} for bytes_, layout in ((a, one), (b, two)))
    for n in sorted(ta.keys() ^ tb.keys()):
        _content(st, f"{n} on one side")
    for n in sorted(ta.keys() & tb.keys()):
        if ta[n] != tb[n]:
            was = len(st["at"])
            _ground(ta[n], tb[n], st)
            st["at"][was:] = [f"{n}: {v}" for v in st["at"][was:]]


def _streets(a, b, st, one, two):
    """Two street surfaces by their indexes (*.streets.json): the cells that are higher, lower or in another mask."""
    import zlib
    import numpy as np
    cells = apart = 0
    sq = [{(s["i"], s["j"]): s for s in v["squares"]} for v in (one, two)]
    for k in sorted(sq[0].keys() ^ sq[1].keys()):
        _content(st, f"square {k} on one side")
    for k in sorted(sq[0].keys() & sq[1].keys()):
        parts = [buf[s[k]["offset"]:s[k]["offset"] + s[k]["bytes"]] for buf, s in ((a, sq[0]), (b, sq[1]))]
        if parts[0] == parts[1]:
            continue
        z = []
        for part, s, v in zip(parts, sq, (one, two)):
            n = v["side"] ** 2
            nb, raw = (n + 7) // 8, zlib.decompress(part)
            mask = np.unpackbits(np.frombuffer(raw, np.uint8, 2 * nb)).reshape(2, -1)[:, :n].astype(bool)
            h = np.full((2, n), np.nan)
            h[mask] = np.cumsum(np.frombuffer(raw, np.int16, int(mask.sum()), 2 * nb).astype(np.int64)) * s[k]["scale"] + s[k]["base"]
            z.append(h)
        d = np.abs(z[0] - z[1])
        mask = np.isnan(z[0]) != np.isnan(z[1])
        cells, apart = cells + int((d > 1e-4).sum()), apart + int(mask.sum())
        st["most"] = max(st["most"], float(np.nanmax(np.append(d, 0))))
    if cells or apart:
        _content(st, f"{cells:,} cells higher or lower, {apart:,} on one side alone")
        st["content"] = cells + apart
    else:
        st["ids"] += 1    # (the heights by another base or scale)


def sort_out(p, q, name, sides=None):
    """File q (a build's) against p (the published), into a Counter by KINDS and `content` ({} for the same bytes), with `at`
    (the first places of content), `most` (the largest step of a number in it) and `layers` (a tile's with content). `sides`:
    the two files that say how this one is packed."""
    st = collections.Counter()
    with open(p, "rb") as f, open(q, "rb") as g:
        a, b = f.read(), g.read()
    if a == b:
        return st
    st["most"], st["at"], st["layers"] = 0.0, [], []
    if name.endswith(".json"):
        if a.replace(b"\r\n", b"\n") == b.replace(b"\r\n", b"\n"):
            st["ends"] += 1
            return st
        st["ends"] += (b"\r\n" in a) != (b"\r\n" in b)
        tell(json.loads(a), json.loads(b), st, name)
        if not any(st[k] for k in (*KINDS, "content")):
            _content(st, "the same values, written another way")
    elif name.endswith(".zip"):
        import zipfile
        with zipfile.ZipFile(p) as x, zipfile.ZipFile(q) as y:
            one, two = ([(i.filename, i.CRC, i.file_size, i.date_time) for i in z.infolist()] for z in (x, y))
        if one == two:
            st["archive"] += 1
        else:
            _content(st, f"members {sorted({v[0] for v in set(one) ^ set(two)})[:6]}")
    elif name.startswith("tiles/"):
        _packed(a, b, st, name)
    elif sides:
        two = []
        for s in sides:
            with open(s, encoding="utf-8") as f:
                two.append(json.load(f))
        (_line_ground if name.endswith("ground.bin") else _streets)(a, b, st, *two)
    else:
        _content(st, f"{len(a):,} / {len(b):,} bytes, not read further")
    return st


PACKED = re.compile(r"(line\d+\.ground|(line\d+|city)\.streets)\.bin")    # (read by the .json beside it)


def _sorted_out(job):
    return job[2], sort_out(*job)


def build(folder, against=None, everything=False, jobs=4):
    """Print a build's data/ (a checkout's) against the published; the number of files with other content."""
    import data_reference as dr
    import snapshot
    plain = os.path.join(against, "data") if against and os.path.isdir(os.path.join(against, "data")) else against if against and os.path.isdir(against) else None
    data = os.path.join(folder, "data")
    mine = set(snapshot.data_names(data))
    if plain:
        theirs, where = set(snapshot.data_names(plain)), lambda n: os.path.join(plain, n)
    else:
        man = dr.manifest(folder, against)
        theirs = set(man["files"])

        def where(n):
            return str(dr.published(folder, n, man))
    todo, res, lost = [], {}, []
    for n in sorted(mine & theirs):
        q = os.path.join(data, n)
        if not plain and os.path.getsize(q) == man["files"][n]["size"] and dr.digest(q) == man["files"][n]["sha256"]:
            res[n] = collections.Counter()
            continue
        try:
            todo.append((where(n), q, n))
        except FileNotFoundError:
            lost.append(n)
    todo = [(*j, (where(j[2][:-3] + "json"), j[1][:-3] + "json")) if PACKED.fullmatch(j[2]) else j for j in todo]
    with concurrent.futures.ProcessPoolExecutor(jobs) as ex:
        res.update(ex.map(_sorted_out, sorted(todo, key=lambda j: -os.path.getsize(j[1]))))    # (the largest first)
    groups = collections.defaultdict(list)
    for n, st in res.items():
        groups["tiles/*" + n[n.index("."):] if n.startswith("tiles/") else n].append((n, st))
    say, count = lambda st: ", ".join(f"{w} {st[k]:,}" if k not in ("ends", "archive") else w for k, w in KINDS.items() if st[k]), collections.Counter()  # noqa: E731
    out = {"content": [], "machine": []}
    for g, rows in sorted(groups.items()):
        kinds = [("content" if st["content"] else "machine" if st else "same") for _, st in rows]
        count.update(kinds)
        if len(rows) == 1 or everything:
            for (n, st), k in zip(rows, kinds):
                if k != "same":
                    also = say(st)
                    out[k].append(f"  {n}: " + (also if k == "machine" else f"{st['content']:,} differences of content (the largest step of a number {st['most']:.3g})"
                                                + (f"; besides, {also}" if also else "") + "\n      " + "; ".join(st["at"])))
            continue
        for k in ("machine", "content"):
            part = [st for (_, st), v in zip(rows, kinds) if v == k]
            if not part:
                continue
            both = collections.Counter()
            for st in part:
                both.update({x: bool(st[x]) for x in KINDS})
                both.update("in " + x for x in set(st["layers"]))
            what = ", ".join(f"{w} in {both[x]:,}" for x, w in KINDS.items() if both[x])
            layers = ", ".join(f"{x[3:]} {v:,}" for x, v in both.most_common() if x.startswith("in "))
            out[k].append(f"  {g}: {len(part):,} of {len(rows):,} files" + (f"; layers {layers}" if layers else "") + (f"; {what}" if what else "")
                          + (f"; the largest step {max(st['most'] for st in part):.3g}" if k == "content" and max(st["most"] for st in part) else ""))
    for n in sorted(mine ^ theirs):
        out["content"].append(f"  {n}: {'only in this build' if n in mine else 'only in the published data'}")
    print(f"{os.path.abspath(folder)} against {against or 'data/MANIFEST.json'}: {len(res):,} files compared")
    print(f"the same: {count['same']:,}")
    print(f"the machine's alone: {count['machine']:,}", *out["machine"], sep="\n")
    print(f"content differs: {count['content'] + len(mine ^ theirs):,}", *out["content"], sep="\n")
    if lost:
        print(f"not compared, the published file is not in the cache: {len(lost):,} ({', '.join(lost[:4])})")
    return count["content"] + len(mine ^ theirs) + len(lost)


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
    ap.add_argument("--folder", default=os.path.basename(OUT), help="the runs' folder in reports/ (%(default)s): another for each of several at once")
    ap.add_argument("--versions", action="store_true", help="this machine's libraries, processor and BLAS, and a hash of what each answers")
    ap.add_argument("--build", nargs="?", const=ROOT, metavar="CHECKOUT", help="a checkout's data/ against the published (default: this one)")
    ap.add_argument("--against", help="with --build: a git revision whose manifest to take, or a checkout or data folder (default: the checkout's own manifest)")
    ap.add_argument("--list", action="store_true", help="with --build: every tile's file by name")
    a = ap.parse_args(argv)
    if a.build:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        return 1 if build(a.build, a.against, a.list) else 0
    if a.versions:
        for k, v in {**versions(), **answers()}.items():
            print(f"{k:16} {v}")
        return 0
    if not a.steps or not set(a.what.split(",")) <= set(WHAT):
        ap.error(f"name a step; --what takes {', '.join(WHAT)}")
    if not re.fullmatch(r"other-machine[\w-]*", a.folder):    # (it is emptied first)
        ap.error("--folder takes a name that begins with other-machine")
    from baseline_store import HeavyJob, seconds
    out = os.path.join(ROOT, "reports", a.folder)
    seeds = a.seeds.split(",")
    gb, cores = (float(v) * (1 + len(seeds)) for v in a.share.split(","))    # (the runs go side by side)
    with HeavyJob("other machine: " + " + ".join(shlex.split(s)[0][:-3] for s in a.steps), share={"gb": gb, "cores": int(cores)},
                  expect=seconds(a.expect) if a.expect else None):
        shutil.rmtree(out, ignore_errors=True)
        before, bad = files(os.path.join(ROOT, "data")), 0
        exe = python(os.path.join(out, "python"))
        with concurrent.futures.ThreadPoolExecutor(1 + len(seeds)) as ex:
            own, *got = ex.map(lambda n: run(exe, os.path.join(out, n), a.steps, "" if n == "own" else f"{a.what}:{n}",
                                             os.path.join(out, n + "-cache")), ["own", *seeds])
        if None in got:
            own = None
        for f in own or ():
            with open(os.path.join(out, "own", "data", f), "rb") as g:
                print(f"here    data/{f}: {hashlib.sha256(g.read()).hexdigest()[:16]}", flush=True)
        for seed, g in zip(seeds, got) if own is not None else ():
            for f in sorted({*own, *g}):
                how = differs(os.path.join(out, "own", "data", f), os.path.join(out, seed, "data", f))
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
    sys.exit(main())
