# SPDX-License-Identifier: AGPL-3.0-or-later
"""One ZPS month per district: CURRENT's snapshot, otherwise the newest local month (#113).

    python -P -E tools/dtm_packages.py --check     # DTM below against the rule (OSM district boundaries)
    python -I tools/dtm_packages.py --fetch        # missing OPL/KR pairs from the monthly index into raw/dtm/
    python -I tools/dtm_packages.py --fetch --index FILE   # the same from a saved copy of the index
    python -I tools/dtm_packages.py --fetch --refresh      # also newer months: the older pair leaves raw/dtm/
    python -I tools/dtm_packages.py --fetch --dmvs --districts 539678,547387,547409   # JVF pairs from ČÚZK's DMVS

**JVF from DMVS** (#715): the city's index lags with the GeoPackages (on 2026-12-02 the November month had none to
download), while ČÚZK's DMVS lists every district's state as JVF, `VS_CZ010_MOMC_<district>_<yyyymmdd>_ZPS_OPL.jvf.zip`
on the same download server (its public list of a region's state data: DMVS_LIST). `--dmvs` fetches the missing pairs
of the districts named (else DTM's) from its newest state. A district takes its GeoPackage pair where there is one and
its JVF pair otherwise (`select_packages`); tools/gpkg.py reads a JVF package through tools/zps_jvf.py.
"""
from dataclasses import dataclass
import glob
import json
import logging
from pathlib import Path
import re
import shutil
import sys
import urllib.request
import zipfile

CORRIDOR = 80.0  # m: the survey a line's build takes, around path and pathBack (tools/dtm.py)
# Districts by rule: every district the line's corridor touches (--check recomputes it). The hand-made
# lists before missed most of line 22 (Praha 1 and 6) and line 17's Troja and Libuš, with Trojský most (#125).
DTM = {
    "9": ["500054", "500089", "500097", "500143", "500208", "500224", "539694", "539899", "547174"],
    "17": ["500054", "500089", "500119", "500186", "500208", "547051", "547107", "547328"],
    "22": ["500054", "500089", "500143", "500178", "500186", "500224", "547174"],
    "23": ["500054", "500089", "500143", "500178", "500186", "500208"],
    "37": ["500097", "500208", "500216", "547361"],
}
# Lines whose survey is fetched but not built into the game yet, {line: why}: tools/rebuild.py skips their dtm
# step and says so. Lines 9, 23 and 37 were held until the track heights were staged (#119) and line 9's
# deadlock was traced (#152); both closed, they take their survey since #125 (maintainer: 22, and W2 in general,
# downloads and applies the survey first).
HOLD = {}
INDEX = "https://geoportalpraha.cz/api/get-dtm-download-metadata?code={}"  # sets 02 OPL, 03 KR (DATA.md)
BASE = "https://isdtmk.dtm-praha-sck.cz/api/istem/vydej/download/path/"
NAME = re.compile(r"VS_CZ010_MOMC_(\d{6})_(\d{8})_ZPS_(OPL|KR)\.(?:gpkg|jvf)(?:\.zip)?$")
DMVS = "https://dmvs.cuzk.gov.cz/api/rest/open-data/datove-sady/stavove/"   # (info, seznam-url: the portal's own calls)
REGION = "CZ010"   # Hlavní město Praha
LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Package:
    district: str
    date: str
    opl: Path
    kr: Path

    def path(self, kind):
        return {"OPL": self.opl, "KR": self.kr}[kind]


def snapshot_months(root):
    """A broken existing manifest must not silently become a newest-month fallback."""
    folder = Path(root) / "snapshots"
    current = folder / "CURRENT"
    if not current.exists():
        return {}
    sid = current.read_text(encoding="utf-8").strip()
    snap = json.loads((folder / f"{sid}.json").read_text(encoding="utf-8"))
    months = {}
    for group in snap["groups"]:
        if group["name"] != "dtm":
            continue
        for f in group["files"]:
            match = NAME.fullmatch(Path(f["path"]).name)
            if not match:
                continue
            district, date, _ = match.groups()
            if district in months and months[district] != date:
                raise ValueError(f"DTM district {district}: snapshot {sid} lists several months")
            months[district] = date
    return months


def select_packages(root, districts=None, sources=None):
    """Select OPL/KR pairs; explicit sources choose districts and prefer available snapshot dates.

    Inspect source siblings so a stale shell glob cannot override an available CURRENT pair. During
    a refresh, an unavailable pinned pair may be replaced by the newest local month after it, with a warning.
    Incomplete pairs fail, never mix months. Supports extracted folders and named .gpkg files.
    """
    root = Path(root)
    folders = {root / "raw" / "dtm"}
    if sources is not None:
        requested, folders = set(), set()
        for source in sources:
            pattern = Path(source)
            if not pattern.is_absolute():
                pattern = root / pattern
            paths = glob.glob(str(pattern))
            if not paths:
                raise FileNotFoundError(f"DTM source not found: {source}")
            for name in paths:
                path = Path(name)
                if path.name in ("ZPS_OPL.gpkg", "ZPS_KR.gpkg"):
                    path = path.parent
                match = NAME.fullmatch(path.name)
                if not match or not (path.suffix == ".gpkg" or path.name.endswith(".jvf.zip")):
                    raise ValueError(f"expected an extracted dated ZPS package or a JVF one: {name}")
                requested.add(match[1])
                folders.add(path.parent)
        if districts is not None:
            requested &= set(districts)
    else:
        requested = None if districts is None else set(districts)

    local, jvf = {}, {}
    for folder in sorted(folders):
        for entry in sorted(folder.iterdir()):
            match = NAME.fullmatch(entry.name)
            if not match:
                continue
            district, date, kind = match.groups()
            if requested is not None and district not in requested:
                continue
            key = (district, date, kind)
            if entry.name.endswith(".jvf.zip") and entry.is_file():
                jvf[key] = entry   # (taken where the GeoPackage is not there)
                continue
            if entry.suffix != ".gpkg":
                continue
            path = entry / f"ZPS_{kind}.gpkg" if entry.is_dir() else entry
            if not path.is_file():
                continue
            if key in local and local[key] != path:
                raise ValueError(f"ambiguous DTM package: {key}: {local[key]}, {path}")
            local[key] = path
    for key, path in jvf.items():
        local.setdefault(key, path)

    pinned = snapshot_months(root)
    requested = requested if requested is not None else {d for d, _, _ in local} | set(pinned)
    selected = []
    for district in sorted(requested):
        dates = sorted({date for d, date, _ in local if d == district})
        date = pinned.get(district)
        refresh_from = None
        if date is None:
            if not dates:
                raise FileNotFoundError(f"no extracted DTM packages for district {district}")
            date = dates[-1]
            if len(dates) > 1:
                LOG.warning("DTM district %s: no snapshot month; choosing newest %s from %s",
                            district, date, ", ".join(dates))
        elif not all((district, date, kind) in local for kind in ("OPL", "KR")) and dates and dates[-1] > date:
            # Refreshes rebuild before publish changes CURRENT. Both kinds must come from the new
            # month; never silently use an older local month when the pinned source is missing.
            refresh_from, date = date, dates[-1]
        paths = []
        for kind in ("OPL", "KR"):
            path = local.get((district, date, kind))
            if path is None:
                raise FileNotFoundError(f"DTM district {district}, month {date}: missing ZPS_{kind}; fetch the snapshot")
            paths.append(path)
        if refresh_from is not None:
            sid = (root / "snapshots/CURRENT").read_text(encoding="utf-8").strip()
            LOG.warning("DTM district %s: raw/ is ahead of snapshot %s (%s -> %s); "
                        "using the newer pair; rebuild/check and publish it",
                        district, sid, refresh_from, date)
        selected.append(Package(district, date, *paths))
    return selected


def check():
    """The table against the rule; prints the right one when they differ."""
    from dtm_di import districts
    rule = {line: [] for line in DTM}
    for d in districts(tuple(int(k) for k in DTM), CORRIDOR):
        for line in d["lines"]:
            rule[str(line)].append(d["code"])
    rule = {k: sorted(v) for k, v in rule.items()}
    if rule != {k: sorted(v) for k, v in DTM.items()}:
        print("DTM differs from the rule; it should be:\n" + json.dumps(rule, indent=1))
        return 1
    print(f"DTM matches the rule: {sum(map(len, DTM.values()))} line districts, {len(set(sum(DTM.values(), [])))} packages")
    return 0


def fetch(root, index=None, refresh=False, opener=urllib.request.urlopen):
    """Missing OPL/KR pairs of DTM's districts, the index's newest month; each checked against the
    index's size and as a ZIP, written whole, with its URL and state in raw/dtm/provenance.json.
    index: a saved copy, {"02": [format entries], "03": [...]}, for when the API turns scripts away
    (2026-10-31: 502 to scripts for hours while a browser read it).
    refresh: also every district whose local month is older than the index's newest. Once a district's
    newer pair is complete, the older one (its ZIPs, unzipped packages and provenance) leaves raw/dtm/,
    so a snapshot published from it holds one month per district; the older stays in the store and in
    its snapshots (#63: the October 2026 state, the last before the JVF 1.5.0.2 switch)."""
    from atomic import replacing
    root, have = Path(root), {}
    folder = root / "raw" / "dtm"
    for f in folder.glob("*.gpkg.zip"):
        m = NAME.fullmatch(f.name)
        have.setdefault(m[1], {}).setdefault(m[3], set()).add(m[2])
    prov_path = folder / "provenance.json"
    prov = json.loads(prov_path.read_text(encoding="utf-8")) if prov_path.exists() else {"packages": {}}
    districts = sorted({d for ds in DTM.values() for d in ds})
    newest = {}  # (district, kind) -> the index's newest month
    for code, kind in (("02", "OPL"), ("03", "KR")):
        if index:
            formats = json.loads(Path(index).read_text(encoding="utf-8"))[code]
        else:
            with opener(INDEX.format(code), timeout=120) as r:
                formats = [f for row in json.load(r) for f in row["formats"]]
        for district in districts:
            local = have.get(district, {}).get(kind, set())
            if local and not refresh:
                continue
            entries = [f for f in formats if f["obec_kod"] == district and f["format"] == "GPKG"]
            if not entries:
                raise ValueError(f"district {district}: no GPKG in index set {code}")
            e = max(entries, key=lambda e: e["platnost"])
            name = e["soubor_nazev"]
            if not (m := NAME.fullmatch(name)) or m[1] != district or m[3] != kind or not name.endswith(".zip"):
                raise ValueError(f"district {district}: unexpected package name {name}")
            newest[(district, kind)] = m[2]
            url = BASE + e["kod_stazeni"]
            record = {"url": url, "index": INDEX.format(code) + (" (saved copy)" if index else ""), "state": e["platnost"],
                      "size": int(e["velikost"])}
            if m[2] in local:
                # (fetched by a run that stopped before writing the provenance: the server refused the
                # 28th of 34 downloads, 2026-11-05; recorded once its size is the index's)
                if name not in prov["packages"] and (folder / name).stat().st_size == record["size"]:
                    prov["packages"][name] = record
                    write(prov_path, prov, replacing)
                continue
            if local and max(local) > m[2]:
                continue  # (newer than the index: never back to an older month)
            with opener(url, timeout=600) as r:
                content = r.read()
            if len(content) != record["size"]:
                raise ValueError(f"{name}: {len(content)} bytes, the index says {e['velikost']}")
            with replacing(folder / name, "wb") as f:
                f.write(content)
            with zipfile.ZipFile(folder / name) as z:
                if z.testzip():
                    raise ValueError(f"{name}: corrupt ZIP")
            prov["packages"][name] = record
            write(prov_path, prov, replacing)  # (after each package: a run that stops keeps what it fetched)
            have.setdefault(district, {}).setdefault(kind, set()).add(m[2])
            print(f"{name}: {len(content):,} bytes", flush=True)
    if refresh:  # (only a complete newer pair replaces the older: selection never mixes months)
        for district in districts:
            new = {newest.get((district, k)) for k in ("OPL", "KR")}
            if len(new) != 1 or None in new or not all(new <= have.get(district, {}).get(k, set()) for k in ("OPL", "KR")):
                continue
            date = new.pop()
            for kind in ("OPL", "KR"):
                for old in sorted(d for d in have[district][kind] if d < date):
                    stem = f"VS_CZ010_MOMC_{district}_{old}_ZPS_{kind}.gpkg"
                    for p in (folder / f"{stem}.zip", folder / stem):
                        if p.is_dir():
                            shutil.rmtree(p)
                        elif p.exists():
                            p.unlink()
                    prov["packages"].pop(f"{stem}.zip", None)
                    print(f"{stem}.zip: replaced by {date}", flush=True)
    write(prov_path, prov, replacing)


def fetch_dmvs(root, districts=None, opener=urllib.request.urlopen):
    """Missing OPL/KR pairs of `districts` (else DTM's) as JVF, from DMVS's newest state of the region: its list of
    the region's state data (DMVS_LIST), each package checked as a ZIP and written whole, with its URL and state in
    raw/dtm/provenance.json. A district that has a pair of either format is left as it is."""
    from atomic import replacing
    root = Path(root)
    folder = root / "raw" / "dtm"
    folder.mkdir(parents=True, exist_ok=True)
    have = {}
    for f in folder.iterdir():
        if (m := NAME.fullmatch(f.name)) and (f.name.endswith(".zip") or f.is_dir()):
            have.setdefault(m[1], set()).add(m[3])
    want = sorted(set(districts) if districts else {d for ds in DTM.values() for d in ds})
    todo = [d for d in want if not {"OPL", "KR"} <= have.get(d, set())]
    if not todo:
        print("every district named has a pair: nothing to fetch")
        return
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/plain", "User-Agent": "tram-game-prototype/0.1"}

    def post(what, body):
        req = urllib.request.Request(DMVS + what, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        with opener(req, timeout=120) as r:
            return r.read().decode("utf-8")
    info = json.loads(post("info", {"isDtmk": [REGION]}))
    dates = [s["vyhotoveno"][:10] for r in info.get("isDtmk", []) if r["isDtmk"]["kod"] == REGION for s in r["datoveSady"]]
    if not dates:
        raise ValueError(f"DMVS lists no state data of {REGION}")
    date = max(dates)
    urls = post("seznam-url", {"isDtmk": [REGION], "vyhotoveno": date, "datumOd": date, "datumDo": None, "obsah": None,
                               "momc": None, "obce": None}).split()
    prov_path = folder / "provenance.json"
    prov = json.loads(prov_path.read_text(encoding="utf-8")) if prov_path.exists() else {"packages": {}}
    for district in todo:
        for kind in ("OPL", "KR"):
            url = next((u for u in urls if (m := NAME.fullmatch(u.rsplit("/", 1)[-1])) and m[1] == district and m[3] == kind
                        and u.endswith(".jvf.zip")), None)
            if url is None:
                raise ValueError(f"district {district}: DMVS lists no ZPS_{kind} JVF of {date}")
            name = url.rsplit("/", 1)[-1]
            with opener(urllib.request.Request(url, headers={"User-Agent": headers["User-Agent"]}), timeout=600) as r:
                content = r.read()
            with replacing(folder / name, "wb") as f:
                f.write(content)
            with zipfile.ZipFile(folder / name) as z:
                if z.testzip():
                    raise ValueError(f"{name}: corrupt ZIP")
            prov["packages"][name] = {"url": url, "index": DMVS + "seznam-url (ČÚZK DMVS, public state data of " + REGION + ")",
                                      "state": date, "size": len(content)}
            write(prov_path, prov, replacing)
            print(f"{name}: {len(content):,} bytes", flush=True)


def write(path, prov, replacing):
    with replacing(path, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if "--check" in sys.argv:
        sys.exit(check())
    if "--fetch" in sys.argv and "--dmvs" in sys.argv:
        fetch_dmvs(Path(__file__).resolve().parent.parent,
                   sys.argv[sys.argv.index("--districts") + 1].split(",") if "--districts" in sys.argv else None)
    elif "--fetch" in sys.argv:
        fetch(Path(__file__).resolve().parent.parent, sys.argv[sys.argv.index("--index") + 1] if "--index" in sys.argv else None,
              refresh="--refresh" in sys.argv)
    else:
        print(__doc__)
