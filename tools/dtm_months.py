# SPDX-License-Identifier: AGPL-3.0-or-later
"""A newer month of the street survey against the one in raw/dtm/, before a refresh (#63): what came, went and moved,
whether the heights got better, and the places by the tracks where it shows.

    python -P -E tools/dtm_months.py --new DIR                       # DIR: the newer packages (.gpkg or .jvf.zip), outside raw/
    python -P -E tools/dtm_months.py --new DIR --districts 500054    # some of the districts
    python -P -E tools/dtm_months.py --new DIR --json reports/months.json --places 40

The survey's IDs are kept from month to month, so a record is compared with itself. A record gone and one come with the
same geometry in the same layer is a re-entry, no change of the place. Of the attributes only MEANT are compared: the
dates (tools/zps_jvf.py says why a day differs between the formats), the authors and the change's number say nothing
about the place, and JVF 1.5.0.2 left the areas' ZpusobPorizeniZPS out.

Heights: a line's or a point's record that keeps its plan and gets other heights (`heights`), its accuracy class before
and after (TridaPresnostiVyska, 1 best to 5, 9 unknown; vyhláška 393/2020), its vertices without a height (z 0), and
for the ground-level ones the distance from IPR's 1 m ground before and after. That judge is the lidar of 2023: it tells
a typing error from a height, not a rebuilt street from an old one.

The track axes (raw/dtm-di/, DI set 7) are compared the same way where the folder holds newer ones, every layer of the
set; most of their records have no height (z 0), so what matters there is a track that came, went, moved or got one.

By the tracks: records within NEAR m of a track of data/city.graph.json, joined into places (PLACE m), each named by
the nearest street and stop.
"""
import argparse
from collections import Counter, defaultdict
import json
import math
import os
import re
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpkg  # noqa: E402
from dtm_packages import NAME, select_packages  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEANT = ("UrovenUmisteniObjektuZPS", "TridaPresnostiVyska", "TridaPresnostiPoloha", "PrevazujiciPovrch",
         "TypPozemniKomunikace", "TypZdi", "TypStavby", "TypDopravniStavbyNeboPlochy", "TypNosiceTechnickehoZarizeni")
NEAR = 25.0     # m from a track's axis: the street the tram runs in
PLACE = 60.0    # m: changed records nearer than this to each other are one place
SAME = 0.005    # m: a coordinate moved less than this has not moved (the survey is in centimetres)
SPREADS = ("dz", "ground before", "ground after", "came off ground", "gone off ground")
KINDS = ("came", "gone", "moved", "heights", "attributes")
DI_MEANT = ("UrovenUmisteniObjektuDI", "TridaPresnostiVyska", "TridaPresnostiPoloha", "NeuplnaData")
DI_NAME = re.compile(r"VS_CZ010_MOMC_(\d+)_(\d{8})_DI\.jvf\.zip")


def shape(geom):
    """The geometry's plan (a tuple of rounded points, rings kept apart) and its heights in the same order."""
    kind, c = geom
    rings = [[c]] if kind == "Point" else [c] if kind == "LineString" else c if kind == "Polygon" else None
    if rings is None:   # (a collection: its parts one after another)
        rings = [r for part in c for r in ([[part[1]]] if part[0] == "Point" else [part[1]] if part[0] == "LineString" else part[1])]
    plan = tuple(tuple((round(p[0], 2), round(p[1], 2)) for p in r) for r in rings)
    z = [p[2] for r in rings for p in r if len(p) > 2]
    return plan, z


def read(path):
    """{layer: {ID: (plan, heights, {attribute: value})}} of a package."""
    out = {}
    for name in gpkg.layers(path):
        rows = out[name] = {}
        for f in gpkg.features(path, name):
            if f["geom"] is None:
                continue
            plan, z = shape(f["geom"])
            rows[f["ID"]] = (plan, z, {k: f[k] for k in MEANT if k in f})
    return out


def read_di(path):
    """read() for a DI package, JVF 1.4.3 or 1.5.0.2 (tools/dtm_di.py's records)."""
    import xml.etree.ElementTree as ET
    import zipfile
    import dtm_di
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith(".xml"))))
    out = {}
    for layer in root.iter():
        if not layer.tag.startswith("{objtyp}") or layer.tag.endswith(("}JVFDTM", "}DataJVFDTM", "}Data")):
            continue
        rows = out[layer.tag.split("}")[1]] = {}
        for r in dtm_di.records(layer):
            plan, z = [], []
            for el, n in _positions(r):
                v = [float(t) for t in el.text.split()]
                plan.append(tuple((round(v[i], 2), round(v[i + 1], 2)) for i in range(0, len(v), n)))
                z += v[2::3] if n == 3 else []
            if plan:
                at = {k: r.findtext(".//atr:" + k, namespaces=dtm_di.NS) for k in DI_MEANT}
                rows[int(r.findtext(".//atr:ID", namespaces=dtm_di.NS))] = (
                    tuple(plan), z, {k: {"true": "1", "false": "0"}.get(v, v) for k, v in at.items()})
    return out


def _positions(el, n=None):
    """The position lists under an element with their dimension: their own srsDimension or the shape's round them."""
    n = el.get("srsDimension") or n
    if el.tag.rsplit("}", 1)[-1] in ("posList", "pos") and el.text:
        if n is None:
            raise ValueError("a position list without a dimension")
        yield el, int(n)
    for c in el:
        yield from _positions(c, n)


def heights_of(rows):
    """Of a layer's records with a height slot: how many have every height, some, none."""
    c = Counter()
    for _, z, _ in rows.values():
        if z:
            n = sum(1 for v in z if v)
            c["all" if n == len(z) else "some" if n else "none"] += 1
    return c


def tracks_report(folder, tracks, only=None):
    """The DI packages of raw/dtm-di/ against the folder's: per district and layer, what differs."""
    raw, near, rep = os.path.join(ROOT, "raw", "dtm-di"), [], {}
    old = {m[1]: (m[2], f) for f in sorted(os.listdir(raw)) if (m := DI_NAME.fullmatch(f))}
    new = {m[1]: (m[2], f) for f in sorted(os.listdir(folder)) if (m := DI_NAME.fullmatch(f))}
    total = defaultdict(Counter)
    for code in sorted(set(old) & set(new)):
        if only and code not in only:
            continue
        a, b = read_di(os.path.join(raw, old[code][1])), read_di(os.path.join(folder, new[code][1]))
        for name in sorted(set(a) | set(b)):
            o, n = a.get(name, {}), b.get(name, {})
            changed = compare(o, n)
            c = Counter(k for k, *_ in changed)
            had, has = heights_of(o), heights_of(n)
            rep[f"{code} {name}"] = {"month": [old[code][0], new[code][0]], "before": len(o), "after": len(n),
                                     "kinds": dict(c), "heights before": dict(had), "heights after": dict(has)}
            t = total[name]
            t.update({"before": len(o), "after": len(n), **c})
            t.update({f"{k} before": v for k, v in had.items()})
            t.update({f"{k} after": v for k, v in has.items()})
            t["got heights"] += sum(1 for k, _, p, q in changed if k == "heights" and not any(p[1]) and any(q[1]))
            geoms = [tracks.local((r[3] or r[2])[0]) for r in changed if r[0] != "re-entered"]
            near += [(k, name, g) for (k, *_), g, d in zip([r for r in changed if r[0] != "re-entered"], geoms, tracks.distance(geoms))
                     if d <= NEAR]
    print("\n| DI layer | records | came | gone | re-entered | moved | heights | attributes | with heights: all, some, none |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for name, t in sorted(total.items(), key=lambda q: -q[1]["after"]):
        print(f"| {name} | {t['before']} → {t['after']} | " + " | ".join(str(t[k]) for k in ("came", "gone", "re-entered", "moved", "heights", "attributes"))
              + " | " + " → ".join(f"{t['all ' + w]}, {t['some ' + w]}, {t['none ' + w]}" for w in ("before", "after")) + " |")
    return rep, near


def compare(old, new):
    """What differs between two months of a layer's records {ID: (plan, z, attributes)}: [(kind, ID, before, after)],
    kind of KINDS or "re-entered"; a moved record is only "moved", whatever else changed with it."""
    out = []
    gone = {i: r for i, r in old.items() if i not in new}
    came = {i: r for i, r in new.items() if i not in old}
    by_plan = defaultdict(list)
    for i, r in gone.items():
        by_plan[r[0]].append(i)
    for i, r in came.items():
        twins = by_plan.get(r[0])
        if twins:
            j = twins.pop()
            out.append(("re-entered", i, gone.pop(j), r))
        else:
            out.append(("came", i, None, r))
    out += [("gone", i, r, None) for i, r in gone.items()]
    for i, a in old.items():
        b = new.get(i)
        if b is None:
            continue
        if a[0] != b[0]:
            out.append(("moved", i, a, b))
        elif len(a[1]) == len(b[1]) and any(abs(p - q) > SAME for p, q in zip(a[1], b[1])):
            out.append(("heights", i, a, b))
        elif any(a[2].get(k) != b[2].get(k) for k in set(a[2]) & set(b[2])):   # (an attribute the new schema lacks is no change)
            out.append(("attributes", i, a, b))
    return out


def better(before, after):
    """Of an accuracy class: 1 where it got better, -1 worse, 0 the same or not to be told (none in one of them)."""
    if before is None or after is None or before == after:
        return 0
    return 1 if after < before else -1


class Tracks:
    """How far from a track, and what a place is called."""
    def __init__(self, root=ROOT):
        import track_graph
        from geo import Frame
        self.F = Frame()
        with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as fh:
            g = json.load(fh)
        lines = [shapely.LineString(np.asarray(track_graph.edge_points(g, i), float)[:, :2]) for i in range(len(g["edges"]["a"]))]
        self.tree = shapely.STRtree(lines)
        self.lines = lines
        with open(os.path.join(root, "data", "city.names.json"), encoding="utf-8") as fh:
            st = [s for s in json.load(fh)["streets"] if len(s["p"]) > 1]
        self.names, self.streets = [s["n"] for s in st], shapely.STRtree([shapely.LineString(s["p"]) for s in st])
        with open(os.path.join(root, "data", "city.stops.json"), encoding="utf-8") as fh:
            stops = json.load(fh)["stops"]
        self.stops, self.at = [s["name"] for s in stops], shapely.STRtree([shapely.Point(s["q"]) for s in stops])

    def local(self, plan):
        """The plan as one geometry in the city frame."""
        pts = [np.asarray(r, float) - (self.F.E0, self.F.N0) for r in plan]
        parts = [shapely.Point(p[0]) if len(p) == 1 else shapely.LineString(p) for p in pts]
        return parts[0] if len(parts) == 1 else shapely.GeometryCollection(parts)

    def distance(self, geoms):
        """Each geometry's distance from the nearest track, m."""
        g = np.asarray(geoms, object)
        out = np.full(len(g), np.inf)
        if len(g):
            (i, _), d = self.tree.query_nearest(g, return_distance=True, all_matches=False)
            out[i] = d
        return out

    def name(self, x, y):
        p = shapely.Point(x, y)
        return self.names[self.streets.nearest(p)], self.stops[self.at.nearest(p)]


def places(rows, tracks):
    """The changed records near the tracks joined into places: [{x, y, street, stop, kinds, layers}], the most changed
    first. rows: [(kind, layer, geometry in the city frame)]."""
    if not rows:
        return []
    import scipy.sparse
    import scipy.sparse.csgraph
    g = np.asarray([r[2] for r in rows], object)
    i, j = shapely.STRtree(g).query(g, predicate="dwithin", distance=PLACE)
    n, label = scipy.sparse.csgraph.connected_components(scipy.sparse.coo_matrix((np.ones(len(i)), (i, j)), shape=(len(g), len(g))))
    c = shapely.centroid(g)
    xy = np.column_stack([shapely.get_x(c), shapely.get_y(c)])
    out = []
    for k in range(n):
        m = np.flatnonzero(label == k)
        x, y = np.median(xy[m], axis=0)
        street, stop = tracks.name(x, y)
        out.append({"x": round(float(x)), "y": round(float(y)), "street": street, "stop": stop, "records": len(m),
                    "kinds": dict(Counter(rows[q][0] for q in m)),
                    "layers": dict(Counter(rows[q][1].split("#")[-1].split("_", 1)[-1] for q in m).most_common(4))})
    return sorted(out, key=lambda p: -p["records"])


def off_ground(record, ipr):
    """How far each of a record's heights is from IPR's ground, m (a vertex without a height left out)."""
    pts = np.asarray([p for r in record[0] for p in r], float)
    if len(pts) != len(record[1]):
        return []
    g = np.asarray(ipr.sample(pts[:, 0], pts[:, 1]), float)
    return [abs(z - v) for z, v in zip(record[1], g) if z and math.isfinite(v)]


def district(old, new, tracks, ipr):
    """The two months of one package kind: the counts, the heights, and the changed records near the tracks."""
    a, b = read(old), read(new)
    s = {"before": 0, "after": 0, "kinds": Counter(), "near": Counter(), "classes": Counter(), "layers": Counter(),
         "height class": Counter(), "class before": Counter(), "class after": Counter(), "attributes": Counter(),
         "class came": Counter(), "class gone": Counter(), "came off ground": [], "gone off ground": [],
         "no height before": 0, "no height after": 0, "dz": [], "ground before": [], "ground after": [],
         "layers gone": sorted(set(a) - set(b)), "layers new": sorted(set(b) - set(a))}
    near = []
    for name in sorted(set(a) | set(b)):
        o, n = a.get(name, {}), b.get(name, {})
        s["before"] += len(o)
        s["after"] += len(n)
        for rows, when in ((o, "before"), (n, "after")):
            for _, z, at in rows.values():
                if z:
                    s["no height " + when] += sum(1 for v in z if not v)
                s["class " + when][at.get("TridaPresnostiVyska")] += 1
        for i in set(o) & set(n):
            v = better(o[i][2].get("TridaPresnostiVyska"), n[i][2].get("TridaPresnostiVyska"))
            s["height class"][{1: "better", -1: "worse", 0: "same"}[v]] += 1
        changed = compare(o, n)
        if not changed:
            continue
        geoms = [tracks.local((r[3] or r[2])[0]) for r in changed]
        close = tracks.distance(geoms) <= NEAR
        for (kind, _, before, after), g, by in zip(changed, geoms, close):
            s["kinds"][kind] += 1
            s["layers"][name.split("#")[-1].split("_", 1)[-1]] += kind != "re-entered"
            if by:
                s["near"][kind] += 1
                if kind != "re-entered":
                    near.append((kind, name, g))
            if kind in ("came", "gone") and (after or before)[1]:
                r = after or before
                s["class " + kind][r[2].get("TridaPresnostiVyska")] += 1
                if ipr is not None and not (r[2].get("UrovenUmisteniObjektuZPS") or 0):
                    s[kind + " off ground"] += off_ground(r, ipr)
            if kind == "attributes":
                s["attributes"].update(k for k in set(before[2]) & set(after[2]) if before[2][k] != after[2][k])
            if kind == "heights":
                s["dz"] += [q - p for p, q in zip(before[1], after[1]) if p and q and abs(q - p) > SAME]
                if ipr is not None and not (after[2].get("UrovenUmisteniObjektuZPS") or 0):
                    s["ground before"] += off_ground(before, ipr)
                    s["ground after"] += off_ground(after, ipr)
    return s, near


def newer(folder):
    """{(district, kind): path} of the packages in a folder, the newest month where there are several."""
    out = {}
    for f in sorted(os.listdir(folder)):
        m = NAME.fullmatch(f)
        if not m or not (f.endswith(".jvf.zip") or f.endswith(".gpkg")):
            continue
        path = os.path.join(folder, f)
        if os.path.isdir(path):
            path = os.path.join(path, f"ZPS_{m[3]}.gpkg")
        if (m[1], m[3]) not in out or out[m[1], m[3]][0] < m[2]:
            out[m[1], m[3]] = (m[2], path)
    return out


def spread(v):
    return {"n": len(v), "median": round(float(np.median(v)), 3), "p90": round(float(np.percentile(v, 90)), 3)} if v else {"n": 0}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--new", required=True, metavar="DIR")
    ap.add_argument("--districts", help="comma separated codes (all of raw/dtm/ without)")
    ap.add_argument("--json")
    ap.add_argument("--places", type=int, default=25)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from ipr_dtm import IprDtm
    tracks, ipr, fresh = Tracks(), IprDtm(fills=None), newer(a.new)
    rep, near = {}, []
    total = {q: Counter() for q in ("counts", "kinds", "near", "height class", "class before", "class after", "class came", "class gone",
                                    "attributes", "layers")} | {q: [] for q in SPREADS}
    print("| district | kind | month | records | came | gone | re-entered | moved | heights | attributes | by the tracks | height class better / worse |")
    print("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for p in select_packages(ROOT, districts=a.districts.split(",") if a.districts else None):
        for kind in ("OPL", "KR"):
            if (p.district, kind) not in fresh:
                print(f"| {p.district} | {kind} | no newer package in {a.new} |")
                continue
            date, path = fresh[p.district, kind]
            s, rows = district(p.path(kind), path, tracks, ipr)
            near += rows
            k = s["kinds"]
            print(f"| {p.district} | {kind} | {p.date} → {date} | {s['before']} → {s['after']} | "
                  + " | ".join(str(k[q]) for q in ("came", "gone", "re-entered", "moved", "heights", "attributes"))
                  + f" | {sum(v for q, v in s['near'].items() if q != 're-entered')} | {s['height class']['better']} / {s['height class']['worse']} |", flush=True)
            for q in ("kinds", "near", "height class", "class before", "class after", "class came", "class gone", "attributes", "layers"):
                total[q].update(s[q])
            for q in SPREADS:
                total[q] += s[q]
                s[q] = spread([abs(v) for v in s[q]])
            for q in ("before", "after", "no height before", "no height after"):
                total["counts"][q] += s[q]
            rep[f"{p.district} {kind}"] = {"month": [p.date, date], **{q: dict(v) if isinstance(v, Counter) else v for q, v in s.items()}}
    print("\nall: " + "; ".join(f"{q} {dict(v)}" for q, v in total.items() if isinstance(v, Counter) and q != "layers"))
    print("layers: " + ", ".join(f"{k} {n}" for k, n in total["layers"].most_common(15)))
    print("heights, m: " + "; ".join(f"{q} {spread([abs(v) for v in total[q]])}" for q in SPREADS))
    found = places(near, tracks)
    print(f"\n{len(near)} changed records within {NEAR:.0f} m of a track, in {len(found)} places; the most changed:")
    for q in found[:a.places]:
        print(f"- {q['street']} by {q['stop']} ({q['x']}, {q['y']}): {q['records']}, "
              + ", ".join(f"{k} {n}" for k, n in q["kinds"].items()) + "; " + ", ".join(f"{k} {n}" for k, n in q["layers"].items()))
    di, moved = tracks_report(a.new, tracks, a.districts.split(",") if a.districts else None)
    rows = places(moved, tracks)
    print(f"\n{len(moved)} changed DI records within {NEAR:.0f} m of a track, in {len(rows)} places; the most changed:")
    for q in rows[:a.places]:
        print(f"- {q['street']} by {q['stop']} ({q['x']}, {q['y']}): " + ", ".join(f"{k} {n}" for k, n in q["kinds"].items())
              + "; " + ", ".join(f"{k} {n}" for k, n in q["layers"].items()))
    if a.json:
        from atomic import replacing
        with replacing(a.json, "w", encoding="utf-8") as fh:
            json.dump({"packages": rep, "places": found, "di": di, "di places": rows}, fh, ensure_ascii=False, indent=1, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
