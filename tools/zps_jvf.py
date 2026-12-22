# SPDX-License-Identifier: AGPL-3.0-or-later
"""DTM Praha's ZPS packages in JVF, read as the GeoPackage ones are (#715).

    python -P -E tools/zps_jvf.py PACKAGE.jvf.zip ...                 # its layers and records, converted
    python -P -E tools/zps_jvf.py --compare JVF.zip PACKAGE.gpkg        # against a GeoPackage of the same district

The city's index (geoportalpraha.cz, tools/dtm_packages.py) offers a district's survey as a GeoPackage, and lags: on
2026-12-02 the November month had no GeoPackage to download for any district. ČÚZK's DMVS lists every district's
state as JVF, the DTM's exchange format (XML, JVF DTM 1.5.0.2): the same objects (`ZaznamObjektuRefV` in a block per
object type), the same attributes (their local names are the GeoPackage's columns), the same geometry. A JVF package
is converted once into a GeoPackage in the machine cache (TRAMDATA_CACHE/zps-jvf/, keyed by the package's bytes and
this file), and tools/gpkg.py reads that: every reader of the survey (dtm.py, zps_source.py, features.py,
ground_partition.py) reads a JVF package as it reads a GeoPackage.

What the GeoPackage has, the conversion writes:
- a layer per object type, named `Kategorie#Skupina#<code>_<Název>` with spaces as underscores and the name's first
  letter capital (the object type's `ObjektovyTypNazev` carries `code_base` and `code_suffix`);
- the attributes, every leaf under a record's `AtributyObjektu` by its local name: empty is None, the dates are their
  day (`DatumVkladu`, `DatumZmeny`), the identifiers, names and what the GeoPackage keeps as written (a point's number,
  a height's label) text as it stands (TEXT), true and false 1 and 0, the rest numbers where they read as one;
- the geometry: a point (`Bod3D`) and a line (`Linie3D`) in 3D, an area (`Plocha2D`) as a 2D polygon with its holes
  (the GeoPackage's areas are 2D; JVF's 3D outline of an area, `Obvod3D`, is left out as the GeoPackage leaves it).

Against the GeoPackage of the same district (Praha 13: October's GeoPackage, November's JVF from DMVS; `--compare`):
every layer by name (50 areas, 83 of lines and points); of the records unchanged between the two months (the same ID
and DatumZmeny: 23,125 areas, 70,068 lines and points) every geometry the same to 1 mm. The attributes the tools read
(UrovenUmisteniObjektuZPS, TridaPresnostiVyska) the same but where the GeoPackage has none: 132 points of water
mains' connections that JVF puts at level -1 (the tools read none as 0). Other differences, read by no tool: the
areas' `ZpusobPorizeniZPS` (not in JVF's areas), empty texts as '' or none, codes of `StavObjektu` and `Dimenze` on
some technical points.

**The GeoPackage's dates are a day early** (#63, Praha 1's detail points, set 1, both formats of the state 2026-11-30):
it holds the UTC day of a time that JVF writes in local time, so a date entered as midnight falls on the day before
(all 640,716 dates of 320,358 records follow that). The conversion keeps JVF's day, the true one; `--compare` takes a
GeoPackage's day one earlier as the same. No tool reads the survey's dates. Until 2026-12-22 `--compare` took such
records for changed ones and left them out: the Praha 13 counts above are of the records it kept.
"""
import argparse
import datetime
import hashlib
import os
import sqlite3
import struct
import sys
import zipfile
import xml.etree.ElementTree as ET

RECORDS = ("ZaznamObjektu", "ZaznamObjektuRefV")   # (tools/dtm_di.py RECORDS: JVF 1.4 and 1.5.0.2)
GEOM = {"Bod3D": "POINT", "Linie3D": "LINESTRING", "Plocha2D": "POLYGON"}
TEXT = {"IDZmeny", "ICS", "PopisObjektu", "IDEditora", "VkladOsoba", "ZmenaOsoba", "OznaceniCyklostezky",
        "CisloBodu", "VyskaNaTerenu"}   # (set 1, the detail points: '000000000000003' and '219.60' are no numbers, #63)
DATES = {"DatumVkladu", "DatumZmeny"}
SRS = 5514


def is_jvf(path):
    return str(path).lower().endswith((".jvf.zip", ".jvf.xml"))


def local(tag):
    return tag.rsplit("}", 1)[-1]


def layer_name(kategorie, skupina, code, name):
    """The GeoPackage's layer name of an object type."""
    name = name[:1].upper() + name[1:]
    return "#".join(s.replace(" ", "_") for s in (kategorie, skupina, f"{code}_{name}"))


def value(tag, text):
    """An attribute's value as the GeoPackage holds it."""
    if text is None or text.strip() == "":
        return None
    if tag in TEXT:
        return text
    text = text.strip()
    if tag in DATES:
        return text[:10]
    if text in ("true", "false"):   # (xs:boolean: the GeoPackage's 1 and 0)
        return int(text == "true")
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def _coords(text, dim):
    v = [float(x) for x in text.split()]
    return [tuple(v[i:i + dim]) for i in range(0, len(v) - dim + 1, dim)]


def geometry(el):
    """A record's GeometrieObjektu as (type, coords): ("Point", (x, y, z)), ("LineString", [(x, y, z), ...]),
    ("Polygon", [[(x, y), ...], ...]) (the exterior first), or None."""
    for g in el:
        kind = local(g.tag)
        if kind == "Bod3D":
            pos = next((e for e in g.iter() if local(e.tag) == "pos"), None)
            return ("Point", _coords(pos.text, 3)[0]) if pos is not None else None
        if kind == "Linie3D":
            pl = next((e for e in g.iter() if local(e.tag) == "posList"), None)
            return ("LineString", _coords(pl.text, 3)) if pl is not None else None
        if kind == "Plocha2D":
            rings = []
            for part in ("exterior", "interior"):
                for e in g.iter():
                    if local(e.tag) == part:
                        pl = next((x for x in e.iter() if local(x.tag) == "posList"), None)
                        if pl is not None:
                            rings.append(_coords(pl.text, int(pl.get("srsDimension") or 2)))
            return ("Polygon", [[p[:2] for p in r] for r in rings]) if rings else None
    return None


def read(path):
    """A JVF package's layers: {layer: {"type": POINT | LINESTRING | POLYGON, "rows": [(attributes, geometry)]}}, in
    the file's order. Read as a stream, each record let go once read (a district's lines run to 200 MB of XML)."""
    if str(path).lower().endswith(".zip"):
        z = zipfile.ZipFile(path)
        name = next(n for n in z.namelist() if n.lower().endswith(".xml"))
        stream = z.open(name)
    else:
        z, stream = None, open(path, "rb")
    out, head, stack = {}, {}, []
    try:
        for ev, el in ET.iterparse(stream, events=("start", "end")):
            tag = local(el.tag)
            if ev == "start":
                stack.append(el)
                continue
            stack.pop()
            if tag == "ObjektovyTypNazev":
                head = {"code": (el.get("code_base") or "") + (el.get("code_suffix") or ""), "name": (el.text or "").strip()}
            elif tag in ("KategorieObjektu", "SkupinaObjektu"):
                head[tag] = (el.text or "").strip()
            elif tag in RECORDS:
                attrs, geom = {}, None
                for part in el:
                    p = local(part.tag)
                    if p == "AtributyObjektu":
                        for leaf in part.iter():
                            if len(leaf) == 0 and leaf is not part:
                                attrs[local(leaf.tag)] = value(local(leaf.tag), leaf.text)
                    elif p == "GeometrieObjektu":
                        geom = geometry(part)
                lname = layer_name(head.get("KategorieObjektu", ""), head.get("SkupinaObjektu", ""), head.get("code", ""), head.get("name", ""))
                kind = {"Point": "POINT", "LineString": "LINESTRING", "Polygon": "POLYGON"}.get(geom[0]) if geom else None
                layer = out.setdefault(lname, {"type": kind, "rows": []})
                if layer["type"] is None:
                    layer["type"] = kind
                layer["rows"].append((attrs, geom))
                if stack:
                    stack[-1].remove(el)   # (the record is read: let it go)
    finally:
        stream.close()
        if z is not None:
            z.close()
    return out


def _wkb(geom):
    """ISO WKB, little-endian: PointZ, LineStringZ, Polygon (2D)."""
    kind, c = geom
    if kind == "Point":
        return struct.pack("<BI3d", 1, 1001, *c)
    if kind == "LineString":
        return struct.pack("<BII", 1, 1002, len(c)) + struct.pack(f"<{3 * len(c)}d", *(v for p in c for v in p))
    body = struct.pack("<BII", 1, 3, len(c))
    for r in c:
        body += struct.pack("<I", len(r)) + struct.pack(f"<{2 * len(r)}d", *(v for p in r for v in p))
    return body


def blob(geom):
    """A GeoPackage geometry blob: the GP header (little-endian, no envelope) and the WKB."""
    return None if geom is None else b"GP\x00\x01" + struct.pack("<i", SRS) + _wkb(geom)


def write_gpkg(layers, dst):
    """The layers as a GeoPackage at dst (written whole: a temporary name, then renamed)."""
    tmp = f"{dst}.{os.getpid()}.tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    c = sqlite3.connect(tmp)
    c.executescript("""
        create table gpkg_spatial_ref_sys (srs_name text not null, srs_id integer primary key, organization text not null,
            organization_coordsys_id integer not null, definition text not null, description text);
        create table gpkg_contents (table_name text primary key, data_type text not null, identifier text unique,
            description text default '', last_change text, min_x double, min_y double, max_x double, max_y double,
            srs_id integer);
        create table gpkg_geometry_columns (table_name text not null, column_name text not null,
            geometry_type_name text not null, srs_id integer not null, z tinyint not null, m tinyint not null,
            primary key (table_name, column_name));
    """)
    c.execute("insert into gpkg_spatial_ref_sys values ('S-JTSK / Krovak East North', ?, 'EPSG', ?, 'undefined', 'from JVF')", (SRS, SRS))
    for name, layer in layers.items():
        cols = []
        for attrs, _ in layer["rows"]:
            for k in attrs:
                if k not in cols:
                    cols.append(k)

        def sqltype(k, rows=layer["rows"]):
            vals = [a.get(k) for a, _ in rows if a.get(k) is not None]
            if vals and all(isinstance(v, int) for v in vals):
                return "INTEGER"
            if vals and all(isinstance(v, (int, float)) for v in vals):
                return "REAL"
            return "TEXT"
        kind = layer["type"] or "GEOMETRY"
        c.execute(f'create table "{name}" (object_id integer primary key, shape blob'
                  + "".join(f', "{k}" {sqltype(k)}' for k in cols) + ")")
        c.execute("insert into gpkg_contents (table_name, data_type, identifier, srs_id) values (?, 'features', ?, ?)", (name, name, SRS))
        c.execute("insert into gpkg_geometry_columns values (?, 'shape', ?, ?, ?, 0)", (name, kind, SRS, 0 if kind == "POLYGON" else 1))
        c.executemany(f'insert into "{name}" values (?, ?' + ", ?" * len(cols) + ")",
                      [(i + 1, blob(g), *(a.get(k) for k in cols)) for i, (a, g) in enumerate(layer["rows"])])
    c.commit()
    c.close()
    os.replace(tmp, dst)


def cache_dir():
    root = os.environ.get("TRAMDATA_CACHE")
    if not root:
        import tempfile
        root = os.path.join(tempfile.gettempdir(), "tramdata-cache")
    return os.path.join(root, "zps-jvf")


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gpkg_of(path):
    """The GeoPackage a JVF package converts to, in the machine cache (converted on first use)."""
    with open(__file__, "rb") as f:
        code = hashlib.sha256(f.read()).hexdigest()[:8]
    base = os.path.basename(str(path))
    for ext in (".jvf.zip", ".jvf.xml"):
        if base.lower().endswith(ext):
            base = base[: -len(ext)]
    dst = os.path.join(cache_dir(), f"{base}.{_sha(path)[:16]}.{code}.gpkg")
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        write_gpkg(read(path), dst)
    return dst


def compare(jvf, gpkg_path):
    """A JVF package against a GeoPackage of the same district (another month, maybe): per layer the records of each,
    those with an ID in both, of them unchanged (the same IDZmeny and DatumZmeny, _same_day) and of those how many have
    the same attributes (_same_value) and the same geometry (to 1 mm); and how many of them differ in each attribute."""
    import gpkg
    a, b = gpkg_of(jvf), gpkg_path
    la, lb = gpkg.layers(a), gpkg.layers(b)
    rows, differ, tot = [], {}, {"layers": 0, "jvf": 0, "gpkg": 0, "both": 0, "unchanged": 0, "same attributes": 0, "same geometry": 0}
    for name in sorted(set(la) | set(lb)):
        fa = {f["ID"]: f for f in gpkg.features(a, name)} if name in la else {}
        fb = {f["ID"]: f for f in gpkg.features(b, name)} if name in lb else {}
        both = set(fa) & set(fb)
        same_t = [i for i in both if fa[i].get("IDZmeny") == fb[i].get("IDZmeny")
                  and _same_day(fa[i].get("DatumZmeny"), fb[i].get("DatumZmeny"))]
        attrs = geoms = 0
        for i in same_t:
            x, y = dict(fa[i]), dict(fb[i])
            gx, gy = x.pop("geom"), y.pop("geom")
            x.pop("object_id", None)
            y.pop("object_id", None)
            names = [k for k in sorted(set(x) | set(y)) if not _same_value(k, x.get(k), y.get(k))]
            for k in names:
                differ[k] = differ.get(k, 0) + 1
            attrs += not names
            geoms += _same_geom(gx, gy)
        rows.append((name, len(fa), len(fb), len(both), len(same_t), attrs, geoms, la.get(name, {}).get("type"), lb.get(name, {}).get("type")))
        tot["layers"] += 1
        for k, v in zip(("jvf", "gpkg", "both", "unchanged", "same attributes", "same geometry"), rows[-1][1:7]):
            tot[k] += v
    return rows, tot, differ


def _same_day(jvf, gpkg):
    """A date of the JVF and of the GeoPackage: the same day, or the GeoPackage's one earlier (it holds the UTC day)."""
    if not jvf or not gpkg:
        return (jvf or None) == (gpkg or None)
    return (datetime.date.fromisoformat(jvf[:10]) - datetime.date.fromisoformat(gpkg[:10])).days in (0, 1)


def _same_value(tag, jvf, gpkg):
    """An attribute alike in both: a date by _same_day, an empty text as none."""
    if tag in DATES:
        return _same_day(jvf, gpkg)
    return (None if jvf == "" else jvf) == (None if gpkg == "" else gpkg)


def _same_geom(a, b, tol=0.001):
    if a is None or b is None:
        return a is b
    if a[0] != b[0]:
        return False

    def flat(c):
        if isinstance(c, tuple) and c and isinstance(c[0], (int, float)):
            return [c]
        out = []
        for p in c:
            out.extend(flat(p))
        return out
    pa, pb = flat(a[1]), flat(b[1])
    return len(pa) == len(pb) and all(len(p) == len(q) and all(abs(u - v) <= tol for u, v in zip(p, q)) for p, q in zip(pa, pb))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("packages", nargs="*")
    ap.add_argument("--compare", nargs=2, metavar=("JVF", "GPKG"))
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    if a.compare:
        rows, tot, differ = compare(*a.compare)
        print("| layer | JVF | GeoPackage | ID in both | unchanged | same attributes | same geometry |\n|---|---|---|---|---|---|---|")
        for name, na, nb, both, same_t, attrs, geoms, ta, tb in rows:
            if na != nb or same_t != attrs or same_t != geoms or ta != tb:
                print(f"| {name} | {na} {ta or ''} | {nb} {tb or ''} | {both} | {same_t} | {attrs} | {geoms} |")
        print(f"all {tot['layers']} layers: JVF {tot['jvf']} records, GeoPackage {tot['gpkg']}, an ID in both {tot['both']}, "
              f"unchanged {tot['unchanged']}, of them the same attributes {tot['same attributes']}, the same geometry {tot['same geometry']}")
        if differ:
            print("attributes that differ, in how many records: " + ", ".join(f"{k} {n}" for k, n in sorted(differ.items(), key=lambda d: -d[1])))
        return 0
    import gpkg
    for p in a.packages:
        g = gpkg_of(p)
        L = gpkg.layers(g)
        n = sum(sum(1 for _ in gpkg.features(g, t)) for t in L)
        print(f"{os.path.basename(p)}: {len(L)} layers, {n} records -> {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
