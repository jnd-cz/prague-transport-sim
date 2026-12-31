# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned source snapshots and built game data, kept in the data store (not in git). See DATA.md.

The world is built from raw sources (OSM, PID GTFS, the Prague street survey, Geoportál, terrain) that
change or disappear upstream, so every computer builds from the same files: a **snapshot**. Its manifest
(`snapshots/<id>.json`, in git) lists every input file with its size and SHA-256 and where it came
from; the files themselves live in the data store under their hash (`store/sources/<sha256>`), so a
file that did not change between snapshots is stored once. `snapshots/CURRENT` names the snapshot the
build uses.

The **built game data** (`data/`, except the hand-made `truth.json`) travels the same way:
`data/MANIFEST.json` (in git) lists the files of the build that goes with this commit,
`store/builds/<sha256>` holds them.

Usage (python -I is enough; the store is reached with the system's `sftp`, ssh config host `tramdata`):
    python -I tools/snapshot.py fetch              # raw/ for snapshots/CURRENT (checks every hash; removes what it replaced)
    python -I tools/snapshot.py data-fetch         # data/ for data/MANIFEST.json
    python -I tools/snapshot.py data-fetch --release [alpha-N]   # the same from the tag's public release, no login
                                                   # (#721; default the tag at HEAD; --from URL: a copy of its files)
    python -I tools/snapshot.py status             # what differs locally
    python -I tools/snapshot.py publish 2026-12-02a --note "new OSM and GTFS"  # raw/ -> new snapshot (the day's first: a)
    python -I tools/snapshot.py data-publish --note "line 17 rebuilt"        # data/ -> MANIFEST (raw/ must match the snapshot;
                                                   # the branch's issue holds the `rebuild` label, #280)
    python -I tools/snapshot.py verify [--base main]   # after a publish: all in the store, new files intact
    python -I tools/snapshot.py cache-prune [--dry-run]   # drop cached files no checkout links any more
    python -I tools/snapshot.py relink [CHECKOUT ...] [--dry-run]  # copies of cached files in checkouts (default:
                                                   # every worktree) swapped for links (#1101)
Options: --store HOST:DIR (default tramdata:store, or $TRAMDATA_STORE); --cache DIR (default
$TRAMDATA_CACHE; none: files are copied into the checkout only) or --no-cache.

The machine cache (#77, class Cache): every checkout on a computer shares one folder of store files,
hard-linked into raw/ and data/ and protected against writing in place; see DATA.md.

A new snapshot is a deliberate step: refresh the inputs (instructions per source group below and in
DATA.md), check the build, then `publish`. The Overpass API is not a source any more.
"""
import errno
import filecmp
import glob
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib

if sys.stdout:  # (None under pythonw: the nightly baseline imports Store, #195)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I leaves it out)
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAPDIR = os.path.join(ROOT, "snapshots")
DATA_MANIFEST = os.path.join(ROOT, "data", "MANIFEST.json")
DATA_KEEP = {"truth.json", "MANIFEST.json"}  # in git, not in the store
# built files no build writes any more, left in data/ by earlier ones: not published, removed by data-fetch (the line's
# Geoportál and feature files, its own world's: the city's tiles draw it, #1145)
RETIRED = re.compile(r"line\d+\.(geo\.json|bld\.bin|features\.json)")
DATA_NOTICE = "LICENCES.md"  # the licences and credits that go with data/ (#721): written with it, in no manifest

# The input groups of a snapshot: which files, where they come from, how to refresh them.
SOURCES = [
    {"name": "osm", "globs": ["raw/osm/*.osm.pbf", "raw/osm/*.osm.pbf.md5"],
     "source": "Geofabrik extract europe/czech-republic (download.geofabrik.de), cut to Prague by tools/osm_local.py",
     "licence": "ODbL, © OpenStreetMap contributors",
     "refresh": "download czech-republic-latest.osm.pbf (+ .md5), python -P -E tools/osm_local.py cut <file>, delete the old files"},
    {"name": "gtfs", "globs": ["raw/PID_GTFS.zip"],
     "source": "PID open data, https://data.pid.cz/PID_GTFS.zip",
     "licence": "CC BY 4.0, ROPID",
     "refresh": "download the zip; tools/build_line.py's SERVICE_DATE must fall inside the feed"},
    {"name": "dtm", "globs": ["raw/dtm/*.zip", "raw/dtm/provenance.json"], "unzip": True,
     "source": "Prague digital technical map, ZPS district packages (isdtmk.dtm-praha-sck.cz, OPL + KR)",
     "licence": "CC BY 4.0, datový podklad © IPR Praha / DTM Praha",
     "refresh": "DATA.md, Regional DTM monthly downloads (the monthly index, then tools/dtm_schema.py --compare); fetch unzips them"},
    {"name": "dtm-di", "globs": ["raw/dtm-di/*.jvf.zip", "raw/dtm-di/*.json",
                                  "raw/dtm-di/terms.pdf", "raw/dtm-di/access.html"],
     "source": "Prague DTM DI set 7 public JVF district packages; exact URLs, state dates and hashes in raw/dtm-di/provenance.json",
     "licence": "CC BY 4.0, datový podklad © IPR Praha; download-service terms I.8 (raw/dtm-di/terms.pdf); catalogue openData=false retained",
     "refresh": "python -P -E tools/dtm_di.py --fetch; review access/licence evidence before publishing; ZIPs read directly"},
    {"name": "geoportal", "globs": ["raw/geoportal/**/*"],
     "source": "Geoportál Praha services: Budovy 3D, Mosty 3D (I3S), opěrné zdi, stromy (tools/geoportal.py caches)",
     "licence": "CC BY 4.0, datový podklad © IPR Praha",
     "refresh": "delete raw/geoportal/lineN and raw/geoportal/cells and run python -P -E tools/geoportal.py --line N --fetch; "
                "the whole Mosty 3D layer: python -I tools/mosty3d.py fetch; the whole Budovy 3D layer (raw/geoportal/budovy3d): "
                "python -I tools/budovy3d.py fetch"},
    {"name": "dem", "globs": ["raw/dem/*.tif", "raw/terrain*.tif", "raw/terrain*.json", "raw/line*/terrain*.tif",
                              "raw/line*/terrain*.json", "raw/run*/terrain*.tif", "raw/run*/terrain*.json"],
     "source": "ČÚZK DMR 5G ImageServer exports (the city mesh's fallback and IPR's datum check: tools/city_terrain.py; line grids: build_line.py)",
     "licence": "CC BY 4.0, ČÚZK",
     "refresh": "delete the tiles / terrain.* and rerun the tools"},
    {"name": "ipr-dtm", "globs": ["raw/ipr-dtm/DTM.zip", "raw/ipr-dtm/*.json"], "unzip": True,
     "source": "IPR Praha, Digitální model terénu - rastr (1 m, lidar 2023), opendata.geoportalpraha.cz item "
               "97d2c9c11aa9478cb21b469b8a4f820e; URLs, date and hashes in raw/ipr-dtm/provenance.json",
     "licence": "CC BY 4.0, datový podklad © IPR Praha",
     "refresh": "python -P -E tools/ipr_dtm.py --fetch (2 GB); fetch unzips it; the city mesh's build checks the datum (dmr5g.datum_check)"},
    {"name": "ipr-dsm", "globs": ["raw/ipr-dsm/DSM.zip", "raw/ipr-dsm/*.json"], "unzip": True,
     "source": "IPR Praha, Digitální model povrchu - 1m (photogrammetric, aerial images of spring 2026), ArcGIS item "
               "a6120ef1652e4df2b1202c1a8ad4e0c7 of opendatapraha; URLs, date and hashes in raw/ipr-dsm/provenance.json",
     "licence": "CC BY (the item states no version), datový podklad © IPR Praha",
     "refresh": "python -P -E tools/ipr_dsm.py --fetch (1.8 GB); fetch unzips it"},
    {"name": "ipr-layers", "globs": ["raw/ipr-layers/*.json.gz", "raw/ipr-layers/provenance.json"],
     "source": "IPR Praha, hosted layers of its planning data (mp.iprpraha.cz/arcgis/rest/services/Hosted/<name>/FeatureServer/0), "
               "each whole: storeys and roof kind per building (URK_SS_PODLAZNOST_P), a building's period (URK_STARIZASTAVBY_P), "
               "the localities (URK_LOKALITYSTAV_P), the built-up area by year (URK_VYVOJZASTAVBY_P), noise walls with heights "
               "(HM_HLUKOCHR_BARIERY_L), fences and barriers (URK_SS_PREKPROST_L), no build reads them yet (#1113); and TSK's "
               "layers there (#556, tools/carriageway.py): the paid zones' parking sections (DOP_ZPS_USEKY_P), reserved "
               "stalls (DOP_ZPS_ZAS_P, _SPEC_P, _ZTP_SDR_P, _ZTP_RZ_P), no-parking sections (DOP_ZPS_ZM_P) and street "
               "sections with their road class (DOP_TSK_ULICUSPAKOM_L); addresses, dates, counts and hashes in "
               "raw/ipr-layers/provenance.json",
     "licence": "CC BY as each layer's portal item states it (no version); IPR's open-data page: CC BY with "
                "„datový podklad © IPR Praha“",
     "refresh": "python -I tools/ipr_layers.py --fetch NAME (a layer again), or --fetch (those not held); the maintainer approves a run"},
    {"name": "dtmpoints", "globs": ["raw/dtmpoints/*.json"],
     "source": "Archivní DTM Prahy – povrchové znaky (DTMP_CUR_TMISZNAK_B FeatureServer, state 2024-06-30), tools/dtm_points.py",
     "licence": "CC BY 4.0, datový podklad © IPR Praha",
     "refresh": "python -I tools/dtm_points.py N --refresh; python -P -E tools/city_points.py --fetch (--railway, --prague: "
                "the whole city, #1089)"},
    {"name": "dtm-ti-wms", "globs": ["raw/dtm-ti-wms/*.json", "raw/dtm-ti-wms/*.zip"], "unzip": True,
     "source": "DTM kraje - WMS technická infrastruktura (veřejná část), CZ-70883858-DTMK-dtm_ti_ver: the supports at the "
               "archive's poles and the dots of its drawing in the archive's gaps (GetFeatureInfo answers, tools/ti_supports.py); "
               "the drawings and answers along the tram, trolleybus and railway, the network's stations and the cables' "
               "drawings (tools/ti_scan.py: scan.json; drawings.zip, stations.zip, cables.zip of PNGs, unzipped by fetch)",
     "licence": "CC BY 4.0, datový podklad © IPR Praha (map viewing services, rules I.8)",
     "refresh": "python -P -E tools/ti_supports.py --ask --minutes N (resumable), then --gaps --ask; python -P -E tools/ti_scan.py "
                "--run --extras small,stations,cables, then zip each PNG folder flat; the maintainer approves a run"},
    {"name": "dtmp-tracks", "globs": ["raw/dtmp-tracks/*.json"],
     "source": "Archived DTMP tram track axes, CTMTP_KOD=55010, https://gs-pub.praha.eu/arcgis/rest/services/dtmp/dtmp/MapServer/10; query batches, dates and hashes in provenance.json",
     "licence": "CC BY 4.0, datový podklad © IPR Praha; download-service terms I.8, retained in raw/dtm-di/terms.pdf",
     "refresh": "python -P -E tools/dtmp_tracks.py --fetch --acquire-only; inspect offline with tools/dtmp_tracks.py before snapshot publication"},
    {"name": "dtmp-lines", "globs": ["raw/dtmp-lines/*.json"],
     "source": "Archived DTMP street lines at the city's bridges (road and path edges, railings, barriers, bridge lines: the "
               "codes of tools/dtmp_lines.py CODES), https://gs-pub.praha.eu/arcgis/rest/services/dtmp/dtmp/MapServer/10; "
               "the boxes asked in places.json, query batches, date and hashes in provenance.json",
     "licence": "CC BY 4.0, datový podklad © IPR Praha; download-service terms I.8, retained in raw/dtm-di/terms.pdf",
     "refresh": "python -P -E tools/dtmp_lines.py --fetch (on the maintainer's word; --places prints what it would ask)"},
    {"name": "ortho", "globs": ["raw/ortho/*"],
     "source": "IPR Praha orthophoto, leaf-off flight 2026 (ImageServer): six tiles of the lane-marking pilot on line 17 "
               "(#309); no build reads them. tools/lane_marks.py keeps its tiles outside the snapshot",
     "licence": "CC BY 4.0, IPR Praha", "refresh": "none (kept as fetched)"},
    {"name": "ortho-tiles", "globs": ["raw/ortho-tiles/*/*.jpg", "raw/ortho-tiles/provenance.json"],
     "source": "IPR Praha's orthophoto under the streets tools/lane_marks.py read (#556): tiles of 100 m of the city frame "
               "at 0.05 m a pixel, as the ImageServer sent them (ort/mimovegetacni_letecke_snimkovani: the leaf-off "
               "flight of 7 and 8 April 2026 at 7 cm, by IPR's archive layer of 2026; no day per sheet is stated). "
               "Kept in the store on the maintainer's word (2026-12-11), never in the repository; the service, the "
               "flight's days, the days fetched and the counts in raw/ortho-tiles/provenance.json",
     "licence": "CC BY 4.0, datový podklad © IPR Praha",
     "refresh": "python -P -E tools/lane_marks.py --priority main (fetches what the cache lacks; the maintainer approves a "
                "run), then --priority main --to-raw"},
    {"name": "lane-marks", "globs": ["raw/lane-marks/*"],
     "source": "The painted lines along the streets, read by tools/lane_marks.py from IPR Praha's leaf-off orthophoto "
               "(gs-pub.praha.eu/imgs/rest/services/ort/mimovegetacni_letecke_snimkovani/ImageServer, 0.05 m a pixel): "
               "the reading only, per OSM way and place (the tiles it read are the group ortho-tiles). The flight, the day read and "
               "the counts in raw/lane-marks/provenance.json (#556)",
     "licence": "CC BY 4.0, datový podklad © IPR Praha",
     "refresh": "python -P -E tools/lane_marks.py --priority main (2.1 GB of tiles into the machine's cache, 1.5 h; the "
                "maintainer approves a run)"},
    {"name": "support-reading", "globs": ["raw/support-reading/*"],
     "source": "The overhead line's supports along the tram network read picture by picture (tools/support_reading.py) from IPR Praha's "
               "leaf-off orthophoto of 7 and 8 April 2026 (gs-pub.praha.eu/imgs/rest/services/ort/mimovegetacni_letecke_snimkovani/"
               "ImageServer): masts, gates and tall poles with their feet, what holds the wire, the verdicts of a build's supports; the "
               "reading only: by place (readings.json.gz) and every reader's own records with the plan (readers.json.gz; #1511)",
     "licence": "CC BY 4.0, datový podklad © IPR Praha",
     "refresh": "python -P -E tools/support_reading.py --plan, --order, --pictures, readers by docs/research/support-reading.md, --gather "
                "(some 50 million tokens of readers; the maintainer approves a run)"},
    {"name": "lamp-reading", "globs": ["raw/lamp-reading/*"],
     "source": "The street lamps within 150 m of a tram track read place by place (tools/lamp_reading.py) from IPR Praha's orthophotos of 7 and 8 "
               "April 2026 and 12 and 13 August 2026 at the lamp points of its Archivní DTM: which stand, form, family, height, arms; the reading "
               "only: by lamp (lamps.json.gz) and every reader's own records with the plan (readers.json.gz: the hand-over "
               "lamp-reading-laptop-2026-12-31f.json.gz, byte for byte; #1542). 254 places judged again blind (PR #1656): fit to build from, EXCEPT a "
               "lamp gone for one reader only (tools/sources.py READINGS, unfit())",
     "licence": "CC BY 4.0, datový podklad © IPR Praha",
     "refresh": "python -P -E tools/lamp_reading.py --plan, --order, --tiles --ask, --sheets, readers by docs/research/lamp-reading.md, --gather "
                "(the maintainer approves a run)"},
    {"name": "lamp-search", "globs": ["raw/lamp-search/*"],
     "source": "Street lamps the city's archive has not, looked for in 36 m windows along lit streets, paths and rebuilt places within 600 m of a tram track "
               "(tools/lamp_search.py) in IPR Praha's orthophotos of 7 and 8 April 2026 and 12 and 13 August 2026, on 30 and 31 December 2026; the reading "
               "only: the finds (found.json.gz) and every reader's own with the plan (readers.json.gz: the hand-over "
               "lamp-search-laptop-2026-12-31d.json.gz, byte for byte; #1542). The plan's windows follow local OSM's streets (ODbL). 66 finds judged again blind "
               "(PR #1656): fit to build from, EXCEPT a find marked `low` (tools/sources.py READINGS, unfit())",
     "licence": "CC BY 4.0, datový podklad © IPR Praha; the plan's street names ODbL, © OpenStreetMap contributors",
     "refresh": "python -P -E tools/lamp_search.py --plan, --tiles --ask, --sheets, readers by docs/research/lamp-reading.md, --pair, --third (the maintainer "
                "approves a run)"},
    {"name": "bus-stop-reading", "globs": ["raw/bus-stop-reading/*"],
     "source": "The bus routes' stops in Prague read picture by picture (tools/trolleybus_reading.py --bus, #1604) from IPR Praha's orthophotos of 7 and "
               "8 April 2026 (gs-pub.praha.eu/imgs/rest/services/ort/mimovegetacni_letecke_snimkovani/ImageServer) and of 12 and 13 August 2026 "
               "(.../ort/letecke_snimkovani/ImageServer), on 28 and 29 December 2026: how the bus stands, the bay, the kerb, the stop's paint, "
               "shelters, the sign post, a bus lane before and after; the reading only: by place (readings.json.gz) and every reader's own with "
               "the plan (readers.json.gz: the hand-over bus-stop-reading-laptop-2026-12-29a.json.gz, byte for byte; #1603). Read again blind at "
               "100 stops (PR #1628): fit to build from, EXCEPT a sign post read `low` and a bus lane's `yes` (tools/sources.py READINGS, unfit())",
     "licence": "CC BY 4.0, datový podklad © IPR Praha",
     "refresh": "python -P -E tools/trolleybus_reading.py --bus --plan, --draws --batches, --tiles --fetch, --await, readers by "
                "docs/research/bus-stop-reading.md, --again, --changed, --gather (some 36 million tokens of readers and 6.4 GB of tiles; the "
                "maintainer approves a run), then a blind re-read by docs/research/bus-stop-reading-2026-12.md"},
    {"name": "railway-reading", "globs": ["raw/railway-reading/*"],
     "source": "Prague's railways read picture by picture (tools/railway_reading.py, tools/railway_marks.py, #1621) from IPR Praha's orthophotos of 7 and "
               "8 April 2026 (gs-pub.praha.eu/imgs/rest/services/ort/mimovegetacni_letecke_snimkovani/ImageServer) and of 12 and 13 August 2026 "
               "(.../ort/letecke_snimkovani/ImageServer), on 29 December 2026: platforms, tracks with their sleepers, the contact wire's supports, "
               "level crossings, signals' feet, yellow plates, fouling point markers; the reading only: by place (readings.json.gz) and every "
               "reader's own with the plan (readers.json.gz: the hand-over railway-reading-laptop-2026-12-29a.json.gz, byte for byte; #1619). The "
               "plan holds local OSM's platforms, signals and ways (extract of 4 November 2026, ODbL). Read again blind at 180 pictures and 144 "
               "turnouts (PR #1621): fit to build from, EXCEPT dwarf signals, signals and sleepers read `low`, plates only one flight shows and "
               "ways onto a platform the reader alone has. 97 later readers and OSM's signals on 31 December settled part of those: their word on each record "
               "(settled.json.gz) and all their answers (second-readers.json.gz: the hand-over railway-reading-second-laptop-2026-12-31a.json.gz, byte "
               "for byte) (tools/sources.py READINGS, settled(), unfit())",
     "licence": "CC BY 4.0, datový podklad © IPR Praha; the plan's and the signals' OSM data ODbL, © OpenStreetMap contributors",
     "refresh": "python -P -E tools/railway_reading.py --plan, --draws --batches, --tiles --fetch, --pictures, readers by "
                "docs/research/railway-reading.md, tools/railway_marks.py, --gather (some 19 million tokens of readers and 4.1 GB of tiles; the "
                "maintainer approves a run), then a blind re-read by tools/railway_blind.py and --confirm --settled"},
    {"name": "proj", "globs": ["raw/proj/*.tif"],
     "source": "ČÚZK correction grid ETRS89 -> S-JTSK (cdn.proj.org/cz_cuzk_table_-y-x_3_v1710.tif), used by tools/geo.py",
     "licence": "CC BY 4.0, ČÚZK (PROJ-data)",
     "refresh": "only if PROJ-data publishes a new version: download it and update tools/geo.py's GRID"},
    {"name": "reference", "globs": ["raw/reference/**/*"],
     "source": "reference documents: DPP T3 driver's textbook, the user's stop research, the research sessions' downloads "
               "(ČKD TR 37 manuals, DP Praha tests, theses, papers, saved web pages); per file: raw/reference/SOURCES.md",
     "licence": "for private reference only, no licence cleared", "refresh": "by hand"},
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def crc32(path):
    c = 0
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            c = zlib.crc32(b, c)
    return c


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


# ---------------------------------------------------------------- the store (sftp)
# (a session's limits, #1212. ssh's own probes end one whose connection is dead after ALIVE[0] * ALIVE[1] s. A download
# is ended when no byte arrives for QUIET s. An upload or a listing may take BASE s and its bytes at RATE, a fifteenth
# of the 0.3 MB/s of 2026-12-10's publish: what it sends cannot be seen from here. POLL: how often a session is looked at)
ALIVE, QUIET, BASE, RATE, POLL = (15, 4), 120.0, 300.0, 20e3, 2.0
SFTP = ["sftp", "-q", "-o", "BatchMode=yes", "-o", f"ServerAliveInterval={ALIVE[0]}", "-o", f"ServerAliveCountMax={ALIVE[1]}"]


def _bytes(folder):
    """The bytes of the files in folder now, a file being written as far as it is: each asked for itself, since Windows
    keeps a folder's entry at the size the file had when it was opened until it is closed."""
    n = 0
    try:
        for name in os.listdir(folder):
            try:
                n += os.stat(os.path.join(folder, name)).st_size
            except OSError:
                pass
    except OSError:
        pass
    return n


def _end(p):
    """End a session and what it started (sftp runs ssh as its child, which Windows leaves running)."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    try:
        p.kill()
    except OSError:
        pass


class Store:
    def __init__(self, spec):
        self.host, _, self.dir = spec.partition(":")
        self.dir = self.dir or "store"

    def run(self, cmds, check=True, watch=None, limit=None):
        """One sftp session running cmds (a command prefixed with '-' may fail). A session that stalls is ended with
        what it started (#1212: one hung for 51 min after 14 of 589 files, 2026-12-10): `watch`, a folder it fetches
        into, where no byte arrives for QUIET s; `limit`, the seconds it may take in all. Ended so, it fails (check),
        or says so and returns what it printed, for the caller to fetch again what is missing."""
        with tempfile.NamedTemporaryFile("w", suffix=".sftp", delete=False, encoding="utf-8") as f:
            f.write("\n".join(cmds) + "\n")
            batch = f.name
        stalled = None
        try:
            p = subprocess.Popen([*SFTP, "-b", batch, self.host], cwd=ROOT, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
            t0 = last = time.monotonic()
            size = _bytes(watch) if watch else None
            while True:
                try:
                    out, err = p.communicate(timeout=POLL)
                    break
                except subprocess.TimeoutExpired:
                    now = time.monotonic()
                    if watch and (s := _bytes(watch)) != size:
                        size, last = s, now
                    if watch and now - last > QUIET:
                        stalled = f"nothing arrived for {QUIET:.0f} s"
                    elif limit is not None and now - t0 > limit:
                        stalled = f"not done in {limit:.0f} s"
                    if stalled:
                        _end(p)
                        try:  # (what it printed; not waited for where a child of its own still holds the pipe)
                            out, err = p.communicate(timeout=10)
                        except subprocess.TimeoutExpired:
                            out, err = "", ""
                        break
        finally:
            os.remove(batch)
        if stalled:
            if check:
                raise SystemExit(f"sftp stalled ({stalled}): the session was ended")
            print(f"  the session stalled ({stalled}): ended", flush=True)
            return out
        if check and p.returncode:
            raise SystemExit(f"sftp failed ({p.returncode}): {err.strip()[:500]}")
        return out

    def listing(self, kind):
        out = self.run([f'ls -1 "{self.dir}/{kind}"'], limit=BASE)
        names = set()
        for line in out.splitlines():
            n = line.strip().rsplit("/", 1)[-1]
            if len(n) == 64 and all(c in "0123456789abcdef" for c in n):
                names.add(n)
        return names

    def upload(self, kind, files):
        """files: [(local path, sha)]; put under a temporary name, then rename (no half files)."""
        if not files:
            return
        cmds = []
        for path, h in files:
            tmp = f"{self.dir}/{kind}/{h}.part"
            cmds += [f'-rm "{tmp}"', f'put "{rel(path)}" "{tmp}"', f'rename "{tmp}" "{self.dir}/{kind}/{h}"']
        total = sum(os.path.getsize(p) for p, _ in files)
        print(f"uploading {len(files)} files, {total / 1e6:.0f} MB ...", flush=True)
        t0 = time.time()
        self.run(cmds, limit=BASE + total / RATE)
        print(f"  done in {time.time() - t0:.0f} s ({total / 1e6 / max(1, time.time() - t0):.1f} MB/s)")

    def download(self, kind, items, cache=None):
        """items: [(sha, final local path)]: fetched to a temporary file, checked, then put in place
        (through the machine cache when there is one)."""
        if cache:  # (what the cache already has is only linked)
            here = [(h, p) for h, p in items if cache.has(kind, h)]
            for h, p in here:
                cache.place(kind, h, p)
            if here:
                print(f"{len(here)} files from the cache {cache.root}")
            items = [(h, p) for h, p in items if not cache.has(kind, h)]
        if not items:
            return
        # (inside the project: sftp gets relative paths, and a temp folder on another drive has none)
        tmpdir = tempfile.mkdtemp(prefix=".snap-", dir=ROOT)
        try:
            want = sorted({h for h, _ in items})
            print(f"downloading {len(want)} files ...", flush=True)
            t0 = time.time()
            # (in sessions of 200 files, each retried for what is missing or cut off: one session of 1117
            # files was reset by the server on 2026-10-29)
            good = set()
            for i in range(0, len(want), 200):
                for attempt in range(4):
                    todo = [h for h in want[i:i + 200] if h not in good]
                    if not todo:
                        break
                    if attempt:
                        print(f"  retrying {len(todo)} files", flush=True)
                        time.sleep(5 * attempt)
                    self.run([f'get "{self.dir}/{kind}/{h}" "{rel(os.path.join(tmpdir, h))}"' for h in todo], check=False,
                             watch=tmpdir)
                    for h in todo:
                        p = os.path.join(tmpdir, h)
                        if os.path.exists(p) and sha256(p) == h:
                            good.add(h)
                        elif os.path.exists(p):
                            os.remove(p)  # (cut off: fetched again)
            if bad := [h for h in want if h not in good]:
                raise SystemExit(f"{len(bad)} files not fetched intact from the store (e.g. {kind}/{bad[0]})")
            for h in want:
                if cache:
                    cache.add(kind, h, os.path.join(tmpdir, h))
            if cache:
                cache.protect(os.path.join(cache.root, kind))
            for h, dst in items:
                if cache:
                    cache.place(kind, h, dst)
                else:
                    put(os.path.join(tmpdir, h), dst)
            print(f"  done in {time.time() - t0:.0f} s")
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


# ---------------------------------------------------------------- a public data release (#721)
RELEASES = "https://github.com/jnd-cz/prague-transport-sim/releases/download/{tag}/"
TRIES, PAUSE = 4, 5.0  # (a release's download tried again on a dropped connection, after PAUSE s, 2 PAUSE …)


class Release:
    """The built data of an alpha tag over HTTPS, with no login (#721; tools/data_release.py makes it): its release.json
    names the zips that hold data/NAME, their sizes and hashes, and each file's hash. Read like the store: `download`
    fetches the zips that hold the files wanted, checks each zip and then each file by its hash, and places them
    through the machine cache when there is one."""

    def __init__(self, base, tag=None):
        self.base = base if base.endswith("/") else base + "/"
        self.tag = tag or base.rstrip("/").rsplit("/", 1)[-1]
        self._index = None

    def get(self, name, dst=None):
        """A file of the release: its bytes, or written to dst (a stall of QUIET s ends a try)."""
        url = self.base + urllib.parse.quote(name)
        last = None
        for k in range(TRIES):
            if k:
                print(f"  ({name}: {last}; again in {PAUSE * k:.0f} s)", flush=True)
                time.sleep(PAUSE * k)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "prague-transport-sim data-fetch"})
                with urllib.request.urlopen(req, timeout=QUIET) as r:
                    if dst is None:
                        return r.read()
                    with open(dst + ".part", "wb") as fh:
                        shutil.copyfileobj(r, fh, 1 << 20)
                os.replace(dst + ".part", dst)
                return dst
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    raise SystemExit(f"{url}: not there (404): is {self.tag} a release with its data? "
                                     "https://github.com/jnd-cz/prague-transport-sim/releases") from e
                last = f"HTTP {e.code}"
            except OSError as e:
                reason = e.reason if isinstance(e, urllib.error.URLError) else e
                if isinstance(reason, ssl.SSLCertVerificationError):
                    raise SystemExit(f"{url}: certificate verification failed ({reason}). "
                                     "Check the system clock and the trusted CA certificates available to Python.") from e
                last = str(e)
        raise SystemExit(f"{url}: {last} ({TRIES} tries)")

    def index(self):
        if self._index is None:
            self._index = json.loads(self.get("release.json"))
        return self._index

    def notice(self, data_dir):
        """The release's LICENCES.md into data/, beside the data it goes with (ODbL 4.2)."""
        with replacing(os.path.join(data_dir, DATA_NOTICE), "wb") as fh:
            fh.write(self.get(self.index().get("notice", DATA_NOTICE)))

    def download(self, kind, items, cache=None):
        if kind != "builds":
            raise SystemExit("a data release holds the built data only (data-fetch)")
        if cache:
            here = [(h, p) for h, p in items if cache.has(kind, h)]
            for h, p in here:
                cache.place(kind, h, p)
            if here:
                print(f"{len(here)} files from the cache {cache.root}")
            items = [(h, p) for h, p in items if not cache.has(kind, h)]
        if not items:
            return
        where = {}
        for a in self.index()["archives"]:
            for name, h in a["files"].items():
                where.setdefault(h, (a, f"data/{name}"))
        lacking = [p for h, p in items if h not in where]
        if lacking:
            raise SystemExit(f"the release {self.tag} lacks {len(lacking)} of the files data/MANIFEST.json names "
                             f"({rel(lacking[0])}): it is another build. Its data is its tag's: fetch it in a checkout of "
                             f"the tag (git checkout {self.tag}).")
        want = sorted({h for h, _ in items})
        tmpdir = tempfile.mkdtemp(prefix=".release-", dir=ROOT)
        try:
            t0 = time.time()
            for a in self.index()["archives"]:
                mine = [h for h in want if where[h][0] is a]
                if not mine:
                    continue
                zp = os.path.join(tmpdir, a["name"])
                print(f"downloading {a['name']} ({a['size'] / 1e6:.0f} MB) for {len(mine)} files ...", flush=True)
                self.get(a["name"], zp)
                if os.path.getsize(zp) != a["size"] or sha256(zp) != a["sha256"]:
                    raise SystemExit(f"{a['name']} did not arrive intact (size or hash): run data-fetch again")
                with zipfile.ZipFile(zp) as z:
                    for h in mine:
                        t = os.path.join(tmpdir, h)
                        with z.open(where[h][1]) as src, open(t, "wb") as dst:
                            shutil.copyfileobj(src, dst, 1 << 20)
                        if sha256(t) != h:
                            raise SystemExit(f"{where[h][1]} in {a['name']} is not the file the manifest names")
                os.remove(zp)
            for h in want:
                if cache:
                    cache.add(kind, h, os.path.join(tmpdir, h))
            if cache:
                cache.protect(os.path.join(cache.root, kind))
            for h, dst in items:
                if cache:
                    cache.place(kind, h, dst)
                else:
                    put(os.path.join(tmpdir, h), dst)
            print(f"  done in {time.time() - t0:.0f} s")
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


def head_tag(root=ROOT):
    """The checkout's alpha tag at HEAD (any tag there if none is an alpha's), or None."""
    tags = subprocess.run(["git", "tag", "--points-at", "HEAD"], cwd=root, capture_output=True, text=True).stdout.split()
    return next((t for t in tags if t.startswith("alpha-")), tags[0] if tags else None)


def put(src, dst):
    """A copy of src at dst, written whole (dst may be a protected link into a cache: replaced, not written), on the
    disk before its rename: a PC restart after the rename left a copy of the full size with other contents (#829)."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = f"{dst}.{os.getpid()}.part"
    with open(src, "rb") as a, open(tmp, "wb") as b:
        shutil.copyfileobj(a, b, 1 << 20)
        b.flush()
        os.fsync(b.fileno())
    os.replace(tmp, dst)


# ---------------------------------------------------------------- the machine's store cache (#77)
NTFS_LINKS = 1024  # (the most links one file may have on NTFS; other disks allow more)


def link_limit(e):
    """Whether os.link failed because the file has all the links its disk allows (#1101)."""
    return e.errno == errno.EMLINK or getattr(e, "winerror", None) == 1142  # (ERROR_TOO_MANY_LINKS)


class Cache:
    """A folder every checkout on this computer shares, laid out like the store: sources/<sha256>,
    builds/<sha256>, and unzipped/<zip sha256>/ for the unzipped archives (DTM packages, terrain). Set it with TRAMDATA_CACHE (or
    --cache DIR); without one, files are copied into each checkout as before.

    Its files are hard-linked into the checkouts' raw/ and data/, so an extra checkout costs no space
    and fetches locally. Each cached file denies writing its data (Windows: an ACL entry for this user,
    `icacls /deny user:(WD,AD)`; elsewhere: read-only mode), and that holds through every link: a tool
    writing a linked file in place fails loudly instead of changing every checkout's copy, while the
    tools' temp + rename (tools/atomic.py) replaces only its own link. Linking needs the same volume;
    on another one the files are copied out of the cache (no download, no saving of space). A file that has
    all the links its disk allows (NTFS: 1,024) is copied alone: one geoportal cell sits at 421 paths of a
    snapshot, so three checkouts fill it, and taking that for another volume copied ~9 GB into each (#1101)."""

    def __init__(self, root):
        self.root = root
        self.copies = False  # (set once linking failed: another volume)
        self.full = 0  # (files copied because their cached file has no links left)

    @staticmethod
    def open(spec):
        if not spec:
            return None
        root = os.path.abspath(os.path.expanduser(spec))
        try:
            os.makedirs(root, exist_ok=True)
            probe = os.path.join(root, f".probe-{os.getpid()}")
            open(probe, "w").close()
            os.remove(probe)
        except OSError as e:
            print(f"note: the cache {root} is not usable ({e.strerror}): files go into the checkout only")
            return None
        return Cache(root)

    def path(self, kind, h):
        return os.path.join(self.root, kind, h)

    def has(self, kind, h):
        return os.path.isfile(self.path(kind, h))

    def add(self, kind, h, src):
        """A checked file into the cache (copied: src stays where it is)."""
        dst = self.path(kind, h)
        if not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            put(src, dst)

    def adopt(self, kind, h, path):
        """A checkout's own file (just built) into the cache, linked when it can be: the checkout keeps
        it, now protected like any cached file."""
        dst = self.path(kind, h)
        if os.path.exists(dst):
            self.place(kind, h, path)  # (the same bytes are cached already: link to those)
            return
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            os.link(path, dst)
        except OSError:
            put(path, dst)

    def place(self, kind, h, dst, src=None):
        """The cached file at dst: a hard link (or a copy on another volume), replacing what was there."""
        src = src or self.path(kind, h)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst) and os.path.samefile(src, dst):
            return
        tmp = f"{dst}.{os.getpid()}.part"
        if not self.copies:
            try:
                os.link(src, tmp)
            except OSError as e:
                if link_limit(e):  # (this file only: the next one links again)
                    self.full += 1
                    if self.full == 1:
                        print(f"note: the cached file of {rel(dst)} has all the links the disk allows: copied, "
                              "as any more like it")
                else:
                    self.copies = True
                    print(f"note: no hard links from {self.root} to {rel(os.path.dirname(dst))} ({e.strerror}): copying")
            else:
                try:
                    os.replace(tmp, dst)
                except OSError:
                    os.remove(tmp)
                    raise
                return
        put(src, dst)

    def holds(self, kind, h, p):
        """Whether checkout file p is this cached file: a link (no need to hash it), or a copy of a cached file
        that has no links left (placing it again would only copy it again)."""
        c = self.path(kind, h)
        if not (os.path.exists(p) and os.path.exists(c)):
            return False
        if os.path.samefile(p, c):
            return True
        st = os.stat(c)
        return st.st_nlink >= NTFS_LINKS and os.path.getsize(p) == st.st_size and sha256(p) == h

    def protect(self, folder):
        """Deny writing the data of every file in folder (idempotent; one call per folder)."""
        if not os.path.isdir(folder):
            return
        if os.name == "nt":
            user = os.environ.get("USERNAME") or os.getlogin()
            subprocess.run(["icacls", os.path.join(folder, "*"), "/deny", f"{user}:(WD,AD)", "/Q"],
                           capture_output=True)
        else:
            for f in os.listdir(folder):
                p = os.path.join(folder, f)
                if os.path.isfile(p):
                    os.chmod(p, 0o444)

    def unzipped(self, zh, zpath):
        """The folder with zip zh's members (unzipped once per cache)."""
        d = os.path.join(self.root, "unzipped", zh)
        if not os.path.isdir(d):
            part = f"{d}.{os.getpid()}.part"
            shutil.rmtree(part, ignore_errors=True)
            os.makedirs(part)
            with zipfile.ZipFile(zpath) as zf:
                for n in zf.namelist():
                    if not n.endswith("/"):
                        with zf.open(n) as src, open(os.path.join(part, os.path.basename(n)), "wb") as dst:
                            shutil.copyfileobj(src, dst, 1 << 20)
                            dst.flush()
                            os.fsync(dst.fileno())  # (on the disk before the folder's rename, as put)
            os.replace(part, d)
            self.protect(d)
        return d

    def prune(self, dry):
        """Remove what no checkout links any more (a file with one link is only the cache's)."""
        n = size = 0
        for kind in ("sources", "builds"):
            d = os.path.join(self.root, kind)
            for f in os.listdir(d) if os.path.isdir(d) else []:
                p = os.path.join(d, f)
                st = os.stat(p)
                if st.st_nlink == 1:
                    n, size = n + 1, size + st.st_size
                    if not dry:
                        os.remove(p)
        u = os.path.join(self.root, "unzipped")
        for z in os.listdir(u) if os.path.isdir(u) else []:
            d = os.path.join(u, z)
            files = [os.path.join(d, f) for f in os.listdir(d)]
            if all(os.stat(p).st_nlink == 1 for p in files):
                n, size = n + len(files), size + sum(os.path.getsize(p) for p in files)
                if not dry:
                    shutil.rmtree(d)
        print(f"cache {self.root}: {n} files, {size / 1e6:.0f} MB linked by no checkout"
              + (" (dry run: nothing removed)" if dry else ": removed"))


# ---------------------------------------------------------------- sources
def source_paths(g):
    return sorted({p for pat in g["globs"] for p in glob.glob(os.path.join(ROOT, pat), recursive=True) if os.path.isfile(p)})


def scan_sources():
    groups = []
    for g in SOURCES:
        files = []
        for p in source_paths(g):
            st = os.stat(p)
            files.append({"path": rel(p), "size": st.st_size, "sha256": sha256(p),
                          "modified": time.strftime("%Y-%m-%d", time.localtime(st.st_mtime))})
        groups.append({k: g[k] for k in ("name", "source", "licence", "refresh")} | {"unzip": bool(g.get("unzip")), "files": files})
    return groups


def current_id():
    p = os.path.join(SNAPDIR, "CURRENT")
    if not os.path.exists(p):
        raise SystemExit("no snapshots/CURRENT")
    return open(p, encoding="utf-8").read().strip()


def load_snapshot(sid):
    p = os.path.join(SNAPDIR, f"{sid}.json")
    if not os.path.exists(p):
        raise SystemExit(f"no snapshot manifest {rel(p)}")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# a new snapshot's id: its date and a letter, the day's first a, then b … (2026-12-02a; snapshots/README.md, #963; older
# ids may lack it); any other word was taken for one, `publish --help` included, which wrote snapshots/--help.json and
# set CURRENT to it (#424)
SNAPSHOT_ID = re.compile(r"\d{4}-\d{2}-\d{2}[a-z]")


def publish(store, sid, note):
    if not SNAPSHOT_ID.fullmatch(sid):
        raise SystemExit(f"snapshot id {sid!r}: a date and a letter, the day's first a, then b ... (2026-12-02a, 2026-12-02b)")
    if os.path.exists(os.path.join(SNAPDIR, f"{sid}.json")):
        raise SystemExit(f"snapshot {sid} exists: choose a new id")
    print("hashing raw/ ...", flush=True)
    groups = scan_sources()
    have = store.listing("sources")
    todo = {}
    for g in groups:
        for f in g["files"]:
            if f["sha256"] not in have:
                todo[f["sha256"]] = os.path.join(ROOT, f["path"])
    store.upload("sources", [(p, h) for h, p in todo.items()])
    os.makedirs(SNAPDIR, exist_ok=True)
    snap = {"id": sid, "created": time.strftime("%Y-%m-%d %H:%M"), "note": note, "groups": groups,
            "files": sum(len(g["files"]) for g in groups), "bytes": sum(f["size"] for g in groups for f in g["files"])}
    # (committed text: LF on Windows too, as .gitattributes commits it, so the working copy matches the commit, #829)
    with replacing(os.path.join(SNAPDIR, f"{sid}.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
    with replacing(os.path.join(SNAPDIR, "CURRENT"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sid + "\n")
    print(f"snapshot {sid}: {snap['files']} files, {snap['bytes'] / 1e6:.0f} MB ({len(todo)} new in the store); "
          f"snapshots/{sid}.json and CURRENT written: commit them")


def is_current(cache, kind, h, size, p):
    """Whether checkout file p holds store file h. With a cache, only a link to the cached file counts (a
    matching copy is swapped for the link), and a matching file the cache lacks is taken into it: a
    checkout fetched before the cache existed fills it without downloading (and its file is protected)."""
    if cache and cache.has(kind, h):
        return cache.holds(kind, h, p)
    ok = os.path.exists(p) and os.path.getsize(p) == size and sha256(p) == h
    if ok and cache:
        cache.adopt(kind, h, p)
    return ok


def drop_replaced(sid):
    """Remove what snapshot sid replaced from raw/: files it does not list, at a path and with bytes an older snapshot
    holds (here a link to the machine cache; the store keeps the file). Left by an earlier fetch, they stop data_publish:
    599 after 2026-11-06b moved the Geoportál answers (#332). A file in no snapshot, or with other bytes, may be a new
    input being staged: it stays, and data_publish still refuses on it."""
    listed = {f["path"] for g in load_snapshot(sid)["groups"] for f in g["files"]}
    held = {}
    for name in os.listdir(SNAPDIR):
        if name.endswith(".json") and name[:-5] < sid:
            for g in load_snapshot(name[:-5])["groups"]:
                for f in g["files"]:
                    held.setdefault(f["path"], set()).add(f["sha256"])
    n = 0
    for g in SOURCES:
        for p in source_paths(g):
            r = rel(p)
            if r not in listed and r in held and sha256(p) in held[r]:
                os.remove(p)
                n += 1
                if g.get("unzip") and p.endswith(".zip") and os.path.isdir(p[:-4]):
                    shutil.rmtree(p[:-4])  # (what fetch unzipped from it)
    if n:
        print(f"removed from raw/: {n} files of older snapshots that {sid} does not list")


def fetch(store, sid, cache=None):
    snap = load_snapshot(sid)
    need, unzip = [], []
    for g in snap["groups"]:
        for f in g["files"]:
            p = os.path.join(ROOT, f["path"])
            if not is_current(cache, "sources", f["sha256"], f["size"], p):
                need.append((f["sha256"], p))
            if g.get("unzip") and p.endswith(".zip"):  # (a group's records beside its archives stay as they are)
                unzip.append((f["sha256"], p))
    print(f"snapshot {sid}: {sum(len(g['files']) for g in snap['groups'])} files, {len(need)} to fetch")
    if cache:
        cache.protect(os.path.join(cache.root, "sources"))  # (files taken in from the checkout)
    store.download("sources", need, cache)
    for zh, z in unzip:  # (the street survey: the tools read the .gpkg; the terrain raster's .tif)
        # into a folder named after the package (every district's package holds the same generic
        # ZPS_KR.gpkg / ZPS_OPL.gpkg; tools/dtm.py takes these folders)
        folder = z[:-4] if z.endswith(".zip") else z + ".d"
        os.makedirs(folder, exist_ok=True)
        if cache:  # (unzipped once per cache, linked like the rest)
            d = cache.unzipped(zh, z)
            for n in os.listdir(d):
                cache.place(None, None, os.path.join(folder, n), src=os.path.join(d, n))
            continue
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                out = os.path.join(folder, os.path.basename(n))
                if not os.path.exists(out):
                    print("  unzip", rel(out))
                    with zf.open(n) as src, replacing(out, "wb") as dst:
                        shutil.copyfileobj(src, dst, 1 << 20)
                        dst.flush()
                        os.fsync(dst.fileno())
    drop_replaced(sid)


def relink(cache, roots, busy=(), dry=False, out=print):
    """In each checkout of roots, a copy of a file the cache holds is swapped for a link to it (#1101): the files of
    the checkout's own snapshot and what was unzipped from them, compared byte for byte first. For checkouts fetched
    while the cache's links ran out (or by a snapshot.py from before #1101). A checkout running a heavy job (busy) is
    left alone, and so is a file in use or with other links. Returns the bytes freed (dry: that would be)."""
    busy = {os.path.normcase(os.path.abspath(r)) for r in busy}
    total = 0
    for root in roots:
        name = os.path.basename(os.path.abspath(root))
        if os.path.normcase(os.path.abspath(root)) in busy:
            out(f"{name}: a heavy job runs there: left as it is")
            continue
        try:
            with open(os.path.join(root, "snapshots", "CURRENT"), encoding="utf-8") as f:
                sid = f.read().strip()
            with open(os.path.join(root, "snapshots", f"{sid}.json"), encoding="utf-8") as f:
                snap = json.load(f)
        except OSError:
            out(f"{name}: no snapshot: left as it is")
            continue
        pairs = []  # (cached file, checkout file, its sha256: None for an unzipped member, compared with the cache's)
        for g in snap["groups"]:
            for f in g["files"]:
                p = os.path.join(root, f["path"])
                pairs.append((cache.path("sources", f["sha256"]), p, f["sha256"]))
                if g.get("unzip") and p.endswith(".zip"):
                    d = cache.path("unzipped", f["sha256"])
                    for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                        pairs.append((os.path.join(d, n), os.path.join(p[:-4], n), None))
        n = freed = 0
        left = []
        for c, p, h in pairs:
            if not (os.path.isfile(c) and os.path.isfile(p)) or os.path.samefile(c, p):
                continue
            st, sc = os.stat(p), os.stat(c)
            if st.st_nlink > 1 or st.st_size != sc.st_size:  # (shared already; other bytes: a change)
                continue
            if sc.st_nlink >= NTFS_LINKS:  # (no links left: it stays a copy, as fetch leaves it)
                continue
            if not (sha256(p) == h if h else filecmp.cmp(c, p, shallow=False)):
                continue
            if dry:
                n, freed = n + 1, freed + st.st_size
                continue
            tmp = f"{p}.{os.getpid()}.part"
            try:
                os.link(c, tmp)
            except OSError as e:
                if not link_limit(e):  # (a file with no links left stays a copy, as fetch leaves it)
                    left.append((os.path.relpath(p, root), e.strerror))
                continue
            try:
                os.replace(tmp, p)
            except OSError as e:  # (in use)
                os.remove(tmp)
                left.append((os.path.relpath(p, root), e.strerror))
                continue
            n, freed = n + 1, freed + st.st_size
        total += freed
        out(f"{name}: {n} copies {'would be ' if dry else ''}linked to the cache, {freed / 1e9:.2f} GB"
            + (f"; {len(left)} left as they are, e.g. {left[0][0]} ({left[0][1]})" if left else ""))
    return total


def worktrees():
    """The repository's checkouts (git worktree list)."""
    lines = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=ROOT, capture_output=True, text=True,
                           check=True).stdout.splitlines()
    return [os.path.normpath(ln[9:]) for ln in lines if ln.startswith("worktree ")]


def unzipped_drift(z):
    """What fetch unzipped from archive z against the archive's own record of each member: its size and CRC-32.
    The snapshot lists only the archive; a copy cut by a PC restart (2026-11-22, raw/ipr-dtm/DTM/dtm_1m.tif: its
    2,123,252,560 bytes with other contents) passed status and failed ipr_dtm (#829)."""
    folder = z[:-4]
    bad = []
    with zipfile.ZipFile(z) as zf:
        for i in zf.infolist():
            if i.is_dir():
                continue
            out = os.path.join(folder, os.path.basename(i.filename))
            if not os.path.exists(out):
                bad.append(("missing", rel(out)))
            elif os.path.getsize(out) != i.file_size or crc32(out) != i.CRC:
                bad.append(("changed", rel(out)))
    return bad


def raw_drift(sid):
    """raw/ against snapshot sid: [(missing|changed, path)], [paths of input files in no group's list]. The files
    unzipped from a listed archive count too."""
    snap = load_snapshot(sid)
    listed = set()
    bad = []
    for g in snap["groups"]:
        for f in g["files"]:
            listed.add(f["path"])
            p = os.path.join(ROOT, f["path"])
            if not os.path.exists(p):
                bad.append(("missing", f["path"]))
            elif os.path.getsize(p) != f["size"] or sha256(p) != f["sha256"]:
                bad.append(("changed", f["path"]))
            elif g.get("unzip") and p.endswith(".zip"):
                bad += unzipped_drift(p)
    extra = [g2["path"] for g2 in [f for g in scan_sources() for f in g["files"]] if g2["path"] not in listed]
    return bad, extra


def status(sid):
    bad, extra = raw_drift(sid)
    for k, p in bad:
        print(f"{k:8} {p}")
    for p in extra:
        print(f"new      {p}")
    print(f"snapshot {sid}: {len(bad)} missing/changed, {len(extra)} new input files"
          + ("" if bad or extra else ": raw/ matches"))
    data_status()


# ---------------------------------------------------------------- built data
LINE_STEPS = ("heights", "platforms", "speed", "clearances", "signalsRaw")   # keys the steps after build_line.py write (tools/rebuild.py)


DATA_DIRS = ("tiles",)   # data/'s folders of built files, listed as "tiles/NAME" (the tiles' files, tools/tile_file.py)


def data_names(d):
    """The built files of data folder `d` and its DATA_DIRS, excluding DATA_KEEP, DATA_NOTICE and RETIRED."""
    out = [f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))
           and f not in DATA_KEEP and f != DATA_NOTICE and not RETIRED.fullmatch(f)]
    for sub in DATA_DIRS:
        s = os.path.join(d, sub)
        out += [f"{sub}/{f}" for f in os.listdir(s) if os.path.isfile(os.path.join(s, f))] if os.path.isdir(s) else []
    return sorted(out)


def data_files():
    return data_names(os.path.join(ROOT, "data"))


def incomplete_lines(folder=None):
    """{file: [keys]}: line files without what the steps after build_line.py write. build_line.py alone writes a line
    file with no heights, platforms, speeds or clearances: #237 published all five so, and every check still passed."""
    folder = folder or os.path.join(ROOT, "data")
    out = {}
    for f in sorted(os.listdir(folder)):
        if re.fullmatch(r"line\d+\.json", f):
            with open(os.path.join(folder, f), encoding="utf-8") as fh:
                d = json.load(fh)
            lacking = [k for k in LINE_STEPS if not d.get(k)]
            if lacking:
                out[f] = lacking
    return out


def data_publish(store, note, sid=None, cache=None, allow_drift=False):
    lacking = incomplete_lines()
    if lacking:
        f = next(iter(lacking))
        raise SystemExit(f"{len(lacking)} line files are not a full build ({f} has no {', '.join(lacking[f])}): "
                         "rebuild with tools/rebuild.py, not build_line.py alone.")
    # the build must come from the snapshot it names (#223): a changed or new input file means it did not
    sid = sid or (current_id() if os.path.exists(os.path.join(SNAPDIR, "CURRENT")) else None)
    if sid:
        bad, extra = raw_drift(sid)
        drift = [p for k, p in bad if k == "changed"] + extra
        missing = sum(k == "missing" for k, _ in bad)
        if missing:
            print(f"note: {missing} files of snapshot {sid} are not in raw/ (lines not rebuilt here?)")
        if drift and not allow_drift:
            raise SystemExit(f"raw/ differs from snapshot {sid}: {len(drift)} changed or new input files ({drift[0]}"
                             f"{', …' if len(drift) > 1 else ''}; tools/snapshot.py status lists them). fetch removes"
                             " what older snapshots left; publish a snapshot with the rest first, or pass --allow-drift"
                             " with a --note saying why.")
        if drift:
            note = f"{note} [raw/ differs from snapshot {sid}: {len(drift)} files]".strip()
    files = {}
    for f in data_files():
        p = os.path.join(ROOT, "data", f)
        files[f] = {"size": os.path.getsize(p), "sha256": sha256(p)}
    have = store.listing("builds")
    store.upload("builds", [(os.path.join(ROOT, "data", f), m["sha256"]) for f, m in files.items() if m["sha256"] not in have])
    if cache:  # (other checkouts then fetch this build locally)
        for f, m in files.items():
            cache.adopt("builds", m["sha256"], os.path.join(ROOT, "data", f))
        cache.protect(os.path.join(cache.root, "builds"))
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    man = {"snapshot": sid or (current_id() if os.path.exists(os.path.join(SNAPDIR, "CURRENT")) else None),
           "built_at_commit": head, "published": time.strftime("%Y-%m-%d %H:%M"), "note": note, "files": files}
    with replacing(DATA_MANIFEST, "w", encoding="utf-8", newline="\n") as f:  # (LF, as committed: #829)
        json.dump(man, f, ensure_ascii=False, indent=1)
    print(f"data: {len(files)} files, {sum(m['size'] for m in files.values()) / 1e6:.0f} MB; data/MANIFEST.json written: commit it")


def data_fetch(store, cache=None):
    if not os.path.exists(DATA_MANIFEST):
        raise SystemExit("no data/MANIFEST.json")
    man = json.load(open(DATA_MANIFEST, encoding="utf-8"))
    need = []
    for f, m in man["files"].items():
        p = os.path.join(ROOT, "data", f)
        if not is_current(cache, "builds", m["sha256"], m["size"], p):
            need.append((m["sha256"], p))
    print(f"data (snapshot {man.get('snapshot')}, built at {man.get('built_at_commit')}): {len(man['files'])} files, {len(need)} to fetch")
    if cache:
        cache.protect(os.path.join(cache.root, "builds"))
    store.download("builds", need, cache)
    # a tiles' folder keeps only what the build names (#1149): files of an older layout would be deployed and published
    # again. After the download, so a fetch that failed has removed nothing.
    for sub in DATA_DIRS:
        d = os.path.join(ROOT, "data", sub)
        old = [f for f in (os.listdir(d) if os.path.isdir(d) else ())
               if f"{sub}/{f}" not in man["files"] and os.path.isfile(os.path.join(d, f))]
        for f in old:
            os.remove(os.path.join(d, f))
        if old:
            print(f"data/{sub}: {len(old)} files the build does not name removed ({old[0]}{', …' if len(old) > 1 else ''})")
    gone = [f for f in os.listdir(os.path.join(ROOT, "data")) if RETIRED.fullmatch(f) and f not in man["files"]]
    for f in gone:
        os.remove(os.path.join(ROOT, "data", f))
    if gone:
        print(f"data: {len(gone)} files no build writes removed ({gone[0]}{', …' if len(gone) > 1 else ''})")


def verify(store, sid, base="main"):
    """Check a publish without a fresh checkout (#107): every file of the snapshot and of data/MANIFEST.json
    is listed in the store, and only the new ones (in no earlier snapshot; for builds, not in base's
    manifest) are downloaded to a temporary folder and hashed. A full restore to check 20 new files fetched
    1,137 store objects (#61)."""
    snap = load_snapshot(sid)
    others = set()
    for p in glob.glob(os.path.join(SNAPDIR, "*.json")):
        if os.path.basename(p)[:-5] < sid:  # (ids sort by date: a later one may share this one's new files)
            others |= {f["sha256"] for g in json.load(open(p, encoding="utf-8"))["groups"] for f in g["files"]}
    files = {"sources": {f["sha256"]: f["size"] for g in snap["groups"] for f in g["files"]}}
    old = {"sources": others, "builds": set()}
    if os.path.exists(DATA_MANIFEST):
        files["builds"] = {m["sha256"]: m["size"] for m in json.load(open(DATA_MANIFEST, encoding="utf-8"))["files"].values()}
        r = subprocess.run(["git", "show", f"{base}:data/MANIFEST.json"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        if r.returncode == 0:
            old["builds"] = {m["sha256"] for m in json.loads(r.stdout)["files"].values()}
    bad = 0
    for kind, want in files.items():
        missing = set(want) - store.listing(kind)
        new = sorted(set(want) - old[kind] - missing)
        print(f"{kind}: {len(want)} files, {len(missing)} missing in the store, "
              f"{len(new)} new to check ({sum(want[h] for h in new) / 1e6:.0f} MB)")
        for h in sorted(missing):
            print(f"  missing {kind}/{h}")
        bad += len(missing)
        if new:
            tmp = tempfile.mkdtemp(prefix=".verify-", dir=ROOT)
            try:  # (download checks every hash and stops on a file it cannot fetch intact)
                store.download(kind, [(h, os.path.join(tmp, h)) for h in new])
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
    if bad:
        raise SystemExit(f"{bad} files missing in the store")
    print(f"snapshot {sid} and data/MANIFEST.json: in the store, new files intact")


def earlier_builds(root, versions=40):
    """{file: hashes} of the last `versions` data/MANIFEST.json in the checkout's git history."""
    def git(*a):
        return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, encoding="utf-8").stdout
    seen = {}
    for c in git("log", "--format=%H", f"-{versions}", "--", "data/MANIFEST.json").split():
        try:
            files = json.loads(git("show", f"{c}:data/MANIFEST.json"))["files"]
        except ValueError:
            continue
        for f, m in files.items():
            seen.setdefault(f, set()).add(m["sha256"])
    return seen


def data_diff(root=ROOT):
    """data/ against the checkout's MANIFEST (#835): (kind, file), kind new, missing, changed (the branch's own
    build) or stale (a build an earlier manifest names: git moved the manifest, the file stayed, as after a merge). A file
    written after the manifest is the branch's own build, whatever an earlier manifest names: a rebuild may return a
    file to an earlier build's bytes (#735)."""
    with open(os.path.join(root, "data", "MANIFEST.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    d = os.path.join(root, "data")
    here, moved = data_names(d), os.path.getmtime(os.path.join(d, "MANIFEST.json"))
    diff, earlier = [], None
    for f in sorted(set(man["files"]) | set(here)):
        p = os.path.join(d, f)
        m = man["files"].get(f)
        if not m:
            diff.append(("new", f))
        elif not os.path.exists(p):
            diff.append(("missing", f))
        elif os.path.getsize(p) != m["size"] or sha256(p) != m["sha256"]:
            if earlier is None:
                earlier = earlier_builds(root)
            stale = sha256(p) in earlier.get(f, ()) and os.path.getmtime(p) <= moved
            diff.append(("stale" if stale else "changed", f))
    return diff


def stale_data(root=ROOT):
    """The files a tool must not measure on: those of an earlier build (#835). A missing file is not one: it fails where
    it is read, and a checkout without data (CI) runs the tools' tests on mocks."""
    if not os.path.exists(os.path.join(root, "data", "MANIFEST.json")):
        return []
    return [(k, f) for k, f in data_diff(root) if k == "stale"]


def require_current_data(root=ROOT):
    """Stop a measuring tool on data older than its commit (#835; #447 reran a 2 h comparison measured on the data
    from before a batch). TRAM_STALE_DATA=1 runs on it with a warning."""
    bad = stale_data(root)
    if not bad:
        return
    msg = (f"{os.path.join(root, 'data')} is older than its MANIFEST.json ({len(bad)} files):\n"
           + "".join(f"  {k:8} data/{f}\n" for k, f in bad[:12]) + (f"  … and {len(bad) - 12} more\n" if len(bad) > 12 else "")
           + f"fetch them: python -I tools/snapshot.py data-fetch (in {root}); TRAM_STALE_DATA=1 runs on them anyway")
    if os.environ.get("TRAM_STALE_DATA") == "1":
        print("warning: " + msg, file=sys.stderr)
        return
    raise SystemExit(msg)


def data_status():
    if not os.path.exists(DATA_MANIFEST):
        print("data: no MANIFEST.json")
        return
    diff = data_diff()
    for k, f in diff:
        print(f"{k:8} data/{f}")
    print(f"data: {len(diff)} differences to data/MANIFEST.json" + ("" if diff else ": matches"))


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:
        print(__doc__)
        raise SystemExit(0)
    opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d  # noqa: E731
    store = Store(opt("--store", os.environ.get("TRAMDATA_STORE", "tramdata:store")))
    cache = None if "--no-cache" in args else Cache.open(opt("--cache", os.environ.get("TRAMDATA_CACHE")))
    cmd = args[0] if args else ""
    if cmd == "fetch":
        fetch(store, opt("--snapshot") or current_id(), cache)
    elif cmd == "publish" and len(args) > 1:
        publish(store, args[1], opt("--note", ""))
    elif cmd == "status":
        status(opt("--snapshot") or current_id())
    elif cmd == "data-publish":
        note = opt("--note", "")
        if "--without-rebuild-label" in args:
            note = f"{note} [published without the rebuild label]".strip()
        else:
            from board import check_rebuild_label
            check_rebuild_label("data-publish")  # (one branch rebuilds and publishes at a time, #280)
        data_publish(store, note, opt("--snapshot"), cache, "--allow-drift" in args)
    elif cmd == "verify":
        verify(store, opt("--snapshot") or current_id(), opt("--base", "main"))
    elif cmd == "data-fetch" and ("--release" in args or "--from" in args):
        # (an alpha's public release, no login: #721. --release [TAG], default the tag at HEAD; --from URL, its folder)
        i = args.index("--release") if "--release" in args else -1
        tag = args[i + 1] if 0 <= i < len(args) - 1 and not args[i + 1].startswith("--") else head_tag()
        if not tag and not opt("--from"):
            raise SystemExit("name the release: --release alpha-N (HEAD has no tag; a release's data is its tag's: "
                             "git checkout alpha-N first)")
        release = Release(opt("--from") or RELEASES.format(tag=tag), tag)
        data_fetch(release, cache)
        release.notice(os.path.join(ROOT, "data"))
    elif cmd == "data-fetch":
        data_fetch(store, cache)
    elif cmd == "cache-prune":
        if not cache:
            raise SystemExit("no cache: set TRAMDATA_CACHE or pass --cache DIR")
        cache.prune("--dry-run" in args)
    elif cmd == "relink":
        if not cache:
            raise SystemExit("no cache: set TRAMDATA_CACHE or pass --cache DIR")
        valued = {"--cache", "--store"}
        roots = [a for i, a in enumerate(args[1:], 1) if not a.startswith("--") and args[i - 1] not in valued]
        import baseline_store  # (the heavy queue: a checkout running a job is left alone)
        me = {os.getpid(), os.getppid()}  # (relink in its own turn, heavy.py its parent: not a job in the way)
        busy = [j["root"] for j in baseline_store.queue() if j.get("state") == "running" and j["pid"] not in me]
        total = relink(cache, roots or worktrees(), busy, "--dry-run" in args)
        print(f"{total / 1e9:.2f} GB {'would be ' if '--dry-run' in args else ''}freed")
    else:
        print(__doc__)
