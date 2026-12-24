# SPDX-License-Identifier: AGPL-3.0-or-later
"""The hosts' nightly timetable archives on this machine (#1471), so a player's day can be driven here:

    python -P -E tools/timetable_archive.py                       # what is here: per site its nights, cuts and days
    python -P -E tools/timetable_archive.py --sync                # the data store's copies here, this machine's there
    python -P -E tools/timetable_archive.py --unplaced [--day YYYY-MM-DD | --all-days] [--site alpha]
                                                                  # the trips the built world has no route or stop for

Each host builds its archive at night (tools/timetable.php, docs/deployment.md "Timetable archive"): index.json, the
trams' cuts, the run orders and the pack's two .ttp files. `deploy.py --pull` copies what is new of it into
<timetables>/<site>/ (pull() below; <timetables> is beside the data cache, _dest(); never in git) and exchanges that
folder with store/timetables/<site>/, as feedback goes (tools/feedback.py exchange, #911). Nothing is deleted on a host,
here or in the store, so a day the host has dropped stays replayable.

Every file is written once, under a name with its checksum, and a copy is checked against it (whole()): a cut's is of
its texts, a pack file's of its sections. An order has its cut's name and is checked by its contents. The host rewrites
its index.json each night, so each night's is kept as index-<when it was updated>-<crc32>.json, copied only once every
file it names is here: a folder with an index always has that night whole.

A reader is given the folder as a host's timetables/ (give(): the headless checks' `--timetables`; tools/serve.py
`--timetables` for a page): the files as they are and one index.json made of the nights' (merged()), whose pack is the
one players had on the day asked for. A folder with a plain index.json, copied off a host by hand, serves as well.
"""
import argparse
import collections
import datetime
import json
import os
import re
import sys
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedback  # noqa: E402  (the exchange with the store, #911)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _dest():
    """$TRAM_TIMETABLES, else beside the machine's data cache ($TRAMDATA_CACHE/../timetables), so every checkout on the
    machine reads the same copies; else reports/timetables/ of this checkout."""
    if os.environ.get("TRAM_TIMETABLES"):
        return os.environ["TRAM_TIMETABLES"]
    if os.environ.get("TRAMDATA_CACHE"):
        return os.path.join(os.path.dirname(os.path.abspath(os.environ["TRAMDATA_CACHE"])), "timetables")
    return os.path.join(ROOT, "reports", "timetables")


DEST = _dest()
CUT = re.compile(r"(\d{8})-(\d{8})-([0-9a-f]{8})\.zip")
ORDER = re.compile(r"(\d{8}-\d{8}-[0-9a-f]{8})\.order\.json")
PACK = re.compile(r"(?:network|timetable-\d{8}-\d+)-([0-9a-f]{8})\.ttp")
INDEX = re.compile(r"index-(\d{8}-\d{6})-([0-9a-f]{8})\.json")
SYNCED = re.compile("|".join(f"(?:{p.pattern})" for p in (CUT, ORDER, PACK, INDEX)))
# the order a cut's texts are joined in for its name (tools/timetable.php tram_cut, src/tramFeed.js tramCut), not the zip's
TEXTS = ("routes.txt", "agency.txt", "trips.txt", "stop_times.txt", "stops.txt", "calendar.txt", "calendar_dates.txt",
         "shapes.txt", "feed_info.txt")


# ---------------------------------------------------------------- a file against its name
def as_index(raw):
    """A host's index.json from its bytes, None where they are none."""
    try:
        j = json.loads(raw)
    except ValueError:
        return None
    return j if isinstance(j, dict) and isinstance(j.get("versions"), list) else None


def index_name(raw):
    """The name one night's index is kept under: when the host updated it (its own clock) and the crc32 of its bytes."""
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)", str((as_index(raw) or {}).get("updated") or ""))
    return f"index-{''.join(m.groups()[:3])}-{''.join(m.groups()[3:])}-{zlib.crc32(raw):08x}.json" if m else None


def named(index):
    """The files an index names: the cuts and orders it keeps, its pack's two. Names of another form are left out."""
    out = []
    for v in index["versions"]:
        out += [v.get("name") if v.get("zip") else None, v.get("order")]
    p = index.get("pack") or {}
    out += [p.get("network"), p.get("timetable")]
    return [n for n in dict.fromkeys(out) if isinstance(n, str) and SYNCED.fullmatch(n) and not INDEX.fullmatch(n)]


def cut_crc(path):
    """The checksum in a cut's name: the crc32 of its texts, joined by NUL."""
    crc = 0
    with zipfile.ZipFile(path) as z:
        have = set(z.namelist())
        for i, n in enumerate(n for n in TEXTS if n in have):
            if i:
                crc = zlib.crc32(b"\0", crc)
            with z.open(n) as f:
                while b := f.read(1 << 20):
                    crc = zlib.crc32(b, crc)
    return f"{crc:08x}"


def whole(path, name):
    """Whether the file at `path` is what `name` says."""
    try:
        if m := CUT.fullmatch(name):
            return cut_crc(path) == m.group(3)
        with open(path, "rb") as fh:
            raw = fh.read()
        if m := PACK.fullmatch(name):
            import timetable_pack
            return timetable_pack.contents_crc(list(timetable_pack.read_file(raw)[1].items())) == m.group(1)
        if m := ORDER.fullmatch(name):
            j = json.loads(raw)
            return j.get("name") == m.group(1) + ".zip" and isinstance(j.get("pieces"), list)
        return bool(INDEX.fullmatch(name)) and index_name(raw) == name
    except (OSError, ValueError, KeyError, IndexError, AttributeError, zlib.error, zipfile.BadZipFile):
        return False


def missing(folder, index):
    """The files an index names that the folder lacks."""
    return [n for n in named(index) if not os.path.isfile(os.path.join(folder, n))]


# ---------------------------------------------------------------- from a host, and the store
def pull(fetch, folder, out=sys.stdout):
    """What is new in a host's timetables/ copied into `folder`; `fetch(name)`: a file's bytes there, None where there is
    none. Each file is checked by its name before it takes it; the night's index goes last, only once all it names is
    here (a file the host pruned meanwhile, or cut short: the next pull tries again). The host's are only read.
    Returns the files copied."""
    raw = fetch("index.json")
    if raw is None:
        return 0  # (a host without an archive)
    index, name = as_index(raw), index_name(raw)
    if not index or not name:
        print("timetables/index.json: not an archive's index, skipped", file=out)
        return 0
    if os.path.isfile(os.path.join(folder, name)):
        return 0
    os.makedirs(folder, exist_ok=True)
    got, size, bad = 0, 0, []

    def put(n, body):
        nonlocal got, size
        part = os.path.join(folder, n + ".part")
        with open(part, "wb") as fh:
            fh.write(body)
        if not whole(part, n):
            os.remove(part)
            return False
        os.replace(part, os.path.join(folder, n))
        got, size = got + 1, size + len(body)
        return True

    for n in missing(folder, index):
        body = fetch(n)
        if body is None or not put(n, body):
            bad.append(n)
    if not bad:
        put(name, raw)
    print(f"timetables of {index.get('updated')}: {got} files copied ({size / 1e6:.1f} MB)"
          + (f"; missing or not whole on the host: {', '.join(bad)}; the night is not kept yet" if bad else ""), file=out)
    return got


def remote():
    """The store's timetables/ (TRAM_TIMETABLES_STORE=<folder>: a folder instead, a shared drive or a test)."""
    if os.environ.get("TRAM_TIMETABLES_STORE"):
        return feedback.FolderRemote(os.environ["TRAM_TIMETABLES_STORE"], SYNCED)
    return feedback.StoreRemote(folder="timetables", synced=SYNCED)


def sync(dest=None, store=None, out=sys.stdout):
    """What the store has and this machine lacks comes here, and the reverse goes there; nothing is deleted. The
    indexes go last each way, and one comes here only with its files. Returns (uploaded, downloaded)."""
    dest = dest or DEST

    def ok(path, site, name):
        if not whole(path, name):
            return False
        if not INDEX.fullmatch(name):
            return True
        with open(path, "rb") as fh:
            return not missing(os.path.join(dest, site), as_index(fh.read()))
    return feedback.exchange(dest, store or remote(), SYNCED, ok, key=lambda n: (bool(INDEX.fullmatch(n)), n), out=out,
                             what="timetables in the store")


# ---------------------------------------------------------------- read as a host's timetables/
def indexes(folder):
    """The nights' indexes of a folder, oldest first (a plain index.json among them)."""
    out = []
    for n in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if n == "index.json" or INDEX.fullmatch(n):
            with open(os.path.join(folder, n), "rb") as fh:
                j = as_index(fh.read())
            if j:
                out.append(j)
    return sorted(out, key=lambda j: str(j.get("updated") or ""))


def span(pack):
    """(first, last) day of a pack, YYYYMMDD."""
    a = datetime.datetime.strptime(pack["first"], "%Y%m%d")
    return pack["first"], (a + datetime.timedelta(days=int(pack["days"]) - 1)).strftime("%Y%m%d")


def pack_for(folder, nights, day=None):
    """The night's index whose pack serves `day` (YYYY-MM-DD): the last one made on that day, which the players had;
    else the first made after it, which has the day as it was; else the last one before it. Without a day the newest.
    Only a night whose pack covers the day and is here; None where there is none."""
    ymd = day.replace("-", "") if day else None
    has = [j for j in nights if j.get("pack") and all(os.path.isfile(os.path.join(folder, str(j["pack"].get(k)))) for k in ("network", "timetable"))]
    has = [j for j in has if not ymd or span(j["pack"])[0] <= ymd <= span(j["pack"])[1]]
    if not has or not ymd:
        return has[-1] if has else None
    made = lambda j: str(j.get("updated") or "")[:10].replace("-", "")  # noqa: E731
    return next((j for j in reversed(has) if made(j) == ymd), None) or next((j for j in has if made(j) > ymd), None) or has[-1]


def merged(folder, day=None):
    """One index.json of the folder's nights, as the page reads a host's (src/timetables.js archiveIndex): every version
    whose cut or order is here, the pack of `day` (pack_for). None where the folder has no index."""
    nights = indexes(folder)
    if not nights:
        return None
    here = lambda n: bool(n) and os.path.isfile(os.path.join(folder, n))  # noqa: E731
    versions = {}
    for j in nights:
        for v in j["versions"]:
            if CUT.fullmatch(str(v.get("name"))):
                order = v["name"][:-4] + ".order.json"
                versions[v["name"]] = {**v, "zip": here(v["name"]), "order": order if here(order) else None}
    night = pack_for(folder, nights, day)
    return {"format": 1, "updated": (night or nights[-1]).get("updated"),
            "versions": sorted((v for v in versions.values() if v["zip"] or v["order"]), key=lambda v: (v["start"], v["end"], v["name"]), reverse=True),
            "pack": night["pack"] if night else None}


def folder_of(arg):
    """The folder a `--timetables` names: a path, or a site's name for this machine's copy of it (alpha). Stops where
    there is no archive in it."""
    path = arg if os.path.isdir(arg) or not feedback.SITE.fullmatch(arg) else os.path.join(DEST, arg)
    if not indexes(path):
        raise SystemExit(f"no timetable archive in {path} (python -P -E tools/timetable_archive.py --sync brings the hosts' copies)")
    return os.path.abspath(path)


def read(folder, name, day=None):
    """A file of the folder as the host would serve it at timetables/<name>: ("json", bytes) for the merged index, ("file",
    path), or None (404)."""
    if name == "index.json":
        j = merged(folder, day)
        return ("json", json.dumps(j, ensure_ascii=False).encode()) if j else None
    path = os.path.join(folder, name)
    return ("file", path) if SYNCED.fullmatch(name) and not INDEX.fullmatch(name) and os.path.isfile(path) else None


def give(page, folder, day=None):
    """A Playwright page's requests for timetables/ answered from the folder (None: there is no archive)."""
    def route(r):
        got = read(folder, r.request.url.split("/timetables/", 1)[1].split("?")[0], day) if folder else None
        if not got:
            return r.fulfill(status=404)
        return r.fulfill(path=got[1]) if got[0] == "file" else r.fulfill(status=200, content_type="application/json", body=got[1])
    page.route("**/timetables/*", route)


# ---------------------------------------------------------------- a copied day against the built world
def world(root=ROOT):
    """What the built world runs the trams on: { ways: {(line, stop IDs)}, stops: {IDs}, hops: {(ID, next ID)} } of
    data/city.routes.json's covered routes, the pinned feed's. None without the file."""
    path = os.path.join(root, "data", "city.routes.json")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as fh:
        routes = [(str(r["route"]), tuple(s[0] for s in r["stops"])) for r in json.load(fh)["routes"] if r["status"] == "covered"]
    return {"ways": set(routes), "stops": {s for _, st in routes for s in st}, "hops": {h for _, st in routes for h in zip(st, st[1:])}}


def pinned(root=ROOT):
    """The pinned feed's first and last day (data/tram.gtfs.zip), YYYYMMDD, or None."""
    try:
        with zipfile.ZipFile(os.path.join(root, "data", "tram.gtfs.zip")) as z:
            head, row = z.read("feed_info.txt").decode("utf-8-sig").splitlines()[:2]
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return None
    f = dict(zip(head.split(","), row.split(",")))
    return f.get("feed_start_date"), f.get("feed_end_date")


class Month:
    """The trams' trips of a night's pack, by day: trips(day) -> [(line, stop IDs)]."""

    def __init__(self, folder, night):
        import timetable_pack

        def body(k):
            with open(os.path.join(folder, night["pack"][k]), "rb") as fh:
                return fh.read()
        net = timetable_pack.decode_network(body("network"))
        tm = timetable_pack.decode_timetable(body("timetable"), net)
        self.first, self.n, self.updated = tm["first"], tm["days"], night.get("updated")
        self.names = {k: v["name"] for k, v in net["stops"].items()}
        self.all = [(t["days"], net["routes"][t["route"]]["short"], tuple(c["stop"] for c in t["calls"]))
                    for t in tm["trips"] if net["routes"][t["route"]]["mode"] == 0]

    def days(self):
        return [(self.first + datetime.timedelta(days=i)).isoformat() for i in range(self.n)]

    def trips(self, day):
        k = (datetime.date.fromisoformat(day) - self.first).days
        return [(line, stops) for mask, line, stops in self.all if 0 <= k < self.n and mask >> k & 1]


def unplaced(trips, names, w):
    """The trips [(line, stop IDs)] the world `w` has no route or stop for: { trips, other, unplaced, lines: {line: trips},
    stops: {name: trips}, hops: {(from, to): trips} }. A trip with a built route's line and stops is placed. Another way
    over stretches between stops that built routes run is `other`: the page puts it together (src/dayRoutes.js matchDay).
    `unplaced` calls at a stop no built route has, or runs between two stops as none does: the page still makes its route
    from the track graph and drives it (seen on 9_26298_261219, #1471); the built route and the stops' records are missing."""
    out = {"trips": len(trips), "other": 0, "unplaced": 0}
    lines, stops_, hops = collections.Counter(), collections.Counter(), collections.Counter()
    for line, st in trips:
        if (line, st) in w["ways"]:
            continue
        new = {h for h in zip(st, st[1:]) if h not in w["hops"]}
        if not new and all(s in w["stops"] for s in st):
            out["other"] += 1
            continue
        out["unplaced"] += 1
        lines[line] += 1
        stops_.update({names.get(s, s) for s in st if s not in w["stops"]})
        hops.update({(names.get(a, a), names.get(b, b)) for a, b in new})
    by = lambda c: dict(sorted(c.items(), key=lambda kv: (-kv[1], str(kv[0]))))  # noqa: E731
    return {**out, "lines": by(lines), "stops": by(stops_), "hops": by(hops)}


def newest(dest=None):
    """(site, folder, its newest night) over the sites' copies, or None."""
    got = [(str(j.get("updated")), s, d, j) for s, d in feedback.sites(dest or DEST).items() if (j := pack_for(d, indexes(d)))]
    return max(got, key=lambda x: x[:2])[1:] if got else None


def health(root=ROOT, dest=None):
    """For tools/repo_health.py: the day the newest copy was made on against the built world, { site, updated, day,
    pinned, trips, other, unplaced, lines, stops, hops }; None without a copy or the built data."""
    n, w = newest(dest), world(root)
    if not n or not w:
        return None
    site, folder, night = n
    month, day = Month(folder, night), str(night["updated"])[:10]
    got = unplaced(month.trips(day), month.names, w)
    return {"site": site, "updated": night["updated"], "day": day, "pinned": pinned(root), **got,
            "hops": [[*k, v] for k, v in got["hops"].items()]}


def said(h):
    """health() in one line."""
    if not h:
        return "no copy of a host's archive here (python -P -E tools/timetable_archive.py --sync)"
    head = f"{h['day']} on {h['site']} (copied {h['updated']}): "
    if not h["unplaced"]:
        return head + f"the built world has a way for each of the {h['trips']} tram trips"
    pin = "–".join(f"{d[:4]}-{d[4:6]}-{d[6:]}" for d in h["pinned"]) if h["pinned"] and all(h["pinned"]) else "?"
    lines, hops = list(h["lines"].items()), [f"{a} → {b}" for a, b, _ in h["hops"] if a != b]
    return (head + f"{h['unplaced']} of {h['trips']} tram trips run where the built world has no route or stop: lines "
            + ", ".join(f"{k} ({v})" for k, v in lines[:8]) + (f" and {len(lines) - 8} more ({sum(v for _, v in lines[8:])})" if lines[8:] else "")
            + f"; the page makes their routes itself, but the world's pin ({pin}, #1436) is behind the network" + (f"; most of them over {', '.join(hops[:4])}" if hops else ""))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sync", action="store_true", help="the data store both ways")
    ap.add_argument("--unplaced", action="store_true", help="a day's tram trips the built world has no route or stop for")
    ap.add_argument("--day", help="with --unplaced: YYYY-MM-DD (default: the day the newest copy was made on)")
    ap.add_argument("--all-days", action="store_true", help="with --unplaced: a row for each day of the newest pack")
    ap.add_argument("--site", help="one site's copy, or a folder")
    a = ap.parse_args(argv)
    if a.sync:
        sync()
        return 0
    if a.unplaced:
        w = world()
        if not w:
            raise SystemExit("no data/city.routes.json here (python -I tools/snapshot.py data-fetch)")
        n = newest()
        if not a.site and not n:
            raise SystemExit(said(None))
        folder = folder_of(a.site) if a.site else n[1]
        night = pack_for(folder, indexes(folder), a.day)
        if not night:
            raise SystemExit(f"no pack{f' covering {a.day}' if a.day else ''} in {folder}")
        month = Month(folder, night)
        for d in month.days() if a.all_days else [a.day or str(night["updated"])[:10]]:
            r = unplaced(month.trips(d), month.names, w)
            print(f"{d}: {r['trips']} trips, {r['other']} another way over built stretches, {r['unplaced']} with no route or stop"
                  + (": " + ", ".join(f"{k} ({v})" for k, v in r["lines"].items()) if r["lines"] else ""))
            if not a.all_days:
                for (x, y), v in r["hops"].items():
                    print(f"  {v:5} trips {x} → {y}")
                for x, v in r["stops"].items():
                    print(f"  {v:5} trips call at {x}, on no built route")
        return 0
    found = feedback.sites(DEST)
    for s, d in found.items():
        nights = indexes(d)
        if not nights:
            continue
        spans = [span(j["pack"]) for j in nights if j.get("pack")]
        size = sum(e.stat().st_size for e in os.scandir(d) if e.is_file())
        print(f"{s}: {len(nights)} nights, the newest {nights[-1].get('updated')}; {sum(1 for f in os.listdir(d) if CUT.fullmatch(f))} cuts, "
              f"{size / 1e6:.1f} MB; days {min(x for x, _ in spans)} to {max(y for _, y in spans)}" if spans else f"{s}: {len(nights)} nights, no pack")
    if not found:
        print(said(None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
