# Data: source snapshots and built game data

Git holds the code, the tools and small hand-made data (`data/truth.json`). Everything large lives in
the **data store** and is fetched by `tools/snapshot.py`, checked by SHA-256:

| what | in git | in the store | needed for |
|---|---|---|---|
| raw sources (`raw/`): OSM, GTFS, street survey, Geoportál, terrain, imagery | `snapshots/<id>.json` (manifest), `snapshots/CURRENT` | `store/sources/<sha256>` | building the world |
| built game data (`data/`, except `truth.json`) | `data/MANIFEST.json` | `store/builds/<sha256>` | playing, tuning the engine, lints |
| players' feedback notes, screenshots and their states (#911) | nothing | `store/feedback/<site>/<id>.json`, `.jpg`, `.<time>-<machine>.event.json` | every machine's view of the notes (`tools/feedback.py --sync`) |

Files are stored by their hash, so one that did not change between snapshots or builds is stored once. Feedback files
are stored by their own names instead: each is written once and never changed, so a sync only copies what one side lacks.

## Why snapshots

Most sources keep no history: PID GTFS, the Geoportál services and ČÚZK's terrain service always serve
today's state, Geofabrik keeps dated OSM files only for a while, and newer district packages replace the
DTM ones. A **snapshot** pins the exact input files, with where and when each came from
(`snapshots/<id>.json`: per group `source`, `licence`, `refresh`, per file `path`, `size`, `sha256`), so
every computer builds the same world. The OSM data is the snapshot's extract (`raw/osm/`), not Overpass
queries.

## One-time setup on a computer

1. **SSH key** for the store (Windows 10/11 has OpenSSH; Git Bash or PowerShell):
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/tramdata_ed25519 -C "tramdata@<computer-name>"
   ```
   Send the `.pub` line to the store's admin: it goes into the `tramdata` account's
   `authorized_keys` (one line per computer; delete the line to revoke it).
2. **SSH config** (`~/.ssh/config`). The store's address, port and host key are not public: the
   maintainer shares them privately with each contributor who gets access.
   ```
   Host tramdata
       HostName <store host>
       Port <store port>
       User tramdata
       IdentityFile ~/.ssh/tramdata_ed25519
       IdentitiesOnly yes
       PasswordAuthentication no
   ```
   Check the server's key on first connection against the fingerprint you were given.
   Test: `sftp tramdata` then `ls store` lists `sources` and `builds`.
3. **Git identity** in the clone: `git config user.email "2506000+jnd-cz@users.noreply.github.com"`.
4. **Python** 3.12+; the OSM tools need pyosmium (`python -m pip install --user osmium`) and run with
   `python -P -E` (`-I` hides the user site-packages); the build tools need pyproj, shapely, numpy, SciPy
   (`python -m pip install --user scipy`), Pillow,
   and `tools/city_terrain.py` pydelatin 0.4.0 (`python -m pip install --user pydelatin==0.4.0`);
   the headless checks need Playwright (`python -m pip install --user playwright`, then
   `python -m playwright install chromium`).
5. **Machine cache** (optional; worth it from the second checkout on, e.g. several agents or worktrees):
   one folder of store files that every checkout on this computer shares. Set the user environment
   variable once, then open a new terminal:
   ```bash
   setx TRAMDATA_CACHE C:\tramdata\cache
   ```
   (Windows: or System Properties → Environment Variables → User variables; elsewhere `export
   TRAMDATA_CACHE=…` in the shell profile; per command `--cache DIR`, or `--no-cache`.) Put it on the
   same drive as the checkouts. Then `fetch` and `data-fetch` download into the cache and hard-link the
   files into `raw/` and `data/`: an extra checkout costs no disk space and fetches without the
   network. The cached files deny writing their data (Windows: an ACL entry, `icacls … /deny
   <user>:(WD,AD)`; elsewhere read-only), through every link: a tool writing such a file in place fails
   with PermissionError instead of changing every checkout's copy. The tools write whole files
   (`tools/atomic.py`: temp + rename), which replaces only the checkout's own link.
   - Not set: files are copied into the checkout, as before.
   - Set but not usable (can't be created or written): a note, then the same as not set.
   - On another drive than the checkout: hard links can't cross drives, so files are copied out of the
     cache (still no download).
   - A cached file that has all the links its disk allows (NTFS: 1,024) is copied alone. One geoportal
     cell's bytes sit at 421 paths of snapshot 2026-12-07b, so three checkouts fill its links; until #1101
     that failure made the rest of the fetch copy, ~15 GB per `--fetch-raw` worktree.
   - `python -I tools/snapshot.py relink [CHECKOUT ...] [--dry-run]` swaps copies of cached files in
     checkouts (default: every worktree) for links, after a byte-for-byte compare; it leaves a checkout
     running a heavy job, and a file in use, as they are.
   - `python -I tools/snapshot.py cache-prune [--dry-run]` removes cached files that no checkout links
     any more (after deleting a checkout or moving to a new snapshot).

## Everyday use

```bash
python -I tools/snapshot.py data-fetch     # data/ for this commit (data/MANIFEST.json)
                                           # (it removes from data/tiles/ what the manifest does not name, and says how many)
python -I tools/snapshot.py fetch          # raw/ for snapshots/CURRENT (~4.3 GB; unpacks the DTM packages)
python -I tools/snapshot.py status         # local raw/ and data/ against the manifests
```

After pulling a commit that changed `data/MANIFEST.json` or `snapshots/CURRENT`, fetch again (only
changed files are downloaded, or linked from the machine cache). Merging main into a branch's worktree is the same:
git moves only the manifests, the files stay the old ones, and a tool run there measures the old data (#447,
2026-11-23: a ground-places comparison ran a branch on the data from before ground batch D and was rerun). Fetch both
there before measuring, until `status` lists no file as missing or changed; a `new` file is one the manifests don't
name, a tool's own output or an input not yet in a snapshot. `status` calls a file `stale` when an earlier
`data/MANIFEST.json` in git names it (the build before the merge) and `changed` when none does (the branch's own
build). `headless.py`, `ground_place.py`, `stairs_review.py` and `shot.py` stop on a stale file before
they start (#835); `TRAM_STALE_DATA=1` runs them anyway with a warning.

Tools write `data/` and `raw/` files whole, via `tools/atomic.py` (`with replacing(path, "w") as fh:`),
never in place: a file there may be a protected link into the machine cache.

## Publishing

**Built data** (after rebuilding lines):
```bash
python -I tools/snapshot.py data-publish --note "line 17 rebuilt: …"
python -I tools/snapshot.py verify         # all in the store, the new files fetched back and hashed
git add data/MANIFEST.json && git commit
```
The manifest records the snapshot the build used and the commit it was built at. Commit it together with
the tool changes that produced it.
`data-publish` refuses when `raw/` differs from that snapshot (a changed input, or an input file in no
snapshot): the build would not come from the snapshot it names. Publish a snapshot with the new files first;
`--allow-drift` overrides it on purpose and writes the difference into the note. The build tools read only the
snapshot: `geoportal.py`, `city_terrain.py` and `build_line.py` (its 10 m terrain grid, also when the cached grid
covers less than half of its margin around the route) stop at an answer, tile or grid missing from `raw/` and name it,
and download it only with `--fetch` (#223).

**Tiles** (#715 stage D): the city's tiles as the page fetches them, two files a tile in `data/tiles/` (maintainer,
2026-12-08, #1149): `TILE.ground.bin`, the base everything stands on, and `TILE.objects.bin`, every other layer of
the tile (a tile of the ground alone has no second file). A file is a small JSON header, then its payload 8-byte
aligned (`tools/tile_file.py`). The objects file's header lists its layers as `sections` (`[layer, offset, bytes]`,
the offsets from the payload's start), and its payload is the layers' own files one after another, each as its step
wrote it and read alone by its entry of the table; a new layer is one more section, and a third file a tile needs a
decision. The ground's payload is the mesh (`tools/ground_mesh.py` `encode`), and after it the **track pattern**
(#1407): which rows of stones, joints or sleepers each triangle shows and where its corners lie on their track, (d, s)
in mm. Its format is written once, in `tools/track_pattern.py`; the ground's layout says `track` where a tile has it (a
tile without tracks says `kinds: 0`), a reader that does not know it reads the mesh as before, and the index's
`layers.ground.track` says that every tile has it. The index `data/tiles.json` holds every tile's box, the bytes and digest of its two files (`ground`,
`objects`) and each layer's own bytes, digest and count. A rebuild of every line writes the
ground's (`city_ground.py --city --build --changed --publish`), then the layers on that ground (`tile_objects.py`:
the buildings, their walls on the survey's outline (`tile_walls.py`, from `raw/dtm/`), trees and retaining walls, each
object in the tile of its middle, its heights from the build;
`tile_tracks.py`, `tile_features.py`, `tile_zebras.py`, `tile_tunnels.py`, `tile_decks.py`, `tile_platforms.py`;
`tile_network.py`, what walkers and cars read in a tile: the footway graph's runs with heights and sidewalks, the
crossings, doors, platforms' accesses and the roads' heights, #1189, read by `src/tileNetwork.js`; then `bridge_ways.py`
on the models). The layers' steps are cached steps (#1243, `rebuild.PACKERS`): they start from the
index as the ground left it, the layers' parts dropped (`tile_file.ground_only`), and each adds its own, so a rebuild
with nothing changed skips them all and a change runs the first layer it reaches and those after it. `tile_objects.py`,
`tile_decks.py` and `tile_zebras.py` are keyed by tile within that (`tools/layer_keys.py`): each builds the tiles whose
inputs changed (the objects' within 100 m, a deck area's with what lies within 10 m of it, a tile's bars) and writes the
others' files as it built them last, from the machine cache (`--plan` says which and why, `--all` builds every one). A layer's step writes
its files into the build's own folder (`reports/tile-layers/TILE.LAYER.bin`, not published) and ends by packing the
objects files (`tile_file.pack_objects`): a layer whose digest is the index's comes from that folder, one not built
in this checkout from the tile's objects file as it stands, and a tile whose file would be the bytes its index entry
already names is not written, so a step that changed one layer rewrites the tiles whose layer changed and no others. `python -I
tools/tile_file.py` packs them again by itself (data of a file per layer, from before #1149: packed and the layers'
files removed from `data/tiles/`), `--check` says whether every file is its index entry's.
`python -P -E tools/bench/tile_files.py` counts the files and their bytes, raw and as the host's brotli. The manifest
lists them as `tiles/NAME`
(`snapshot.DATA_DIRS`), so publish, fetch and deploy take them as any other built file. Two files there are the city's
whole, loaded at Start: `far.bin`, every tile's far ground (`city_ground.py`), and `landmarks.bin`, the landmarks and
the terrain's silhouette past the far plane (`city_landmarks.py --build`, a city step of `rebuild.py`; it reads the
whole Budovy 3D layer, the surface and terrain rasters and `truth.json` `landmarks`).

**A new source snapshot** (new OSM, GTFS, survey packages, …), a deliberate step:
1. Refresh the inputs in `raw/` (each group's `refresh` in the manifest; OSM: download Geofabrik's
   `czech-republic-latest.osm.pbf` + `.md5`, `python -P -E tools/osm_local.py cut <file>`, remove the old
   files; GTFS: `https://data.pid.cz/PID_GTFS.zip`, and adjust `SERVICE_DATE` in `tools/build_line.py`).
   For a DTM refresh, remove the superseded month's ZIPs and extracted package folders for the replaced
   districts from `raw/dtm/` before rebuilding; an available snapshot pair keeps priority over a newer one.
2. Rebuild with `tools/rebuild.py` and check the lines (lints, benches). `build_line.py` alone leaves a line without
   heights, platforms, speeds and clearances; `data-publish` refuses such a file.
3. `python -I tools/snapshot.py publish <YYYY-MM-DD><letter> --note "what changed"` (the day's first `a`, then `b`
   …: [snapshots/README.md](snapshots/README.md)): uploads the new files,
   writes `snapshots/<id>.json` and sets `snapshots/CURRENT`. Add its row at the top of
   [snapshots/README.md](snapshots/README.md).
4. `data-publish`, then commit `snapshots/` and `data/MANIFEST.json` together.
5. `python -I tools/fact_status.py`: the maintainer's facts in `data/truth.json` that override a source, by their state in
   the new build (#670). One the new sources now match is retired on the maintainer's answer to its review card
   (`tools/fact_review.py`, below), in a PR that names the snapshot (git keeps the fact). One that changed (the source gives neither the
   value recorded with the fact nor the fact's) or moved (a source the maintainer confirmed has left it) is looked at again.
   A DTM refresh's stop signs come before OSM's (`sources.LAYERS` signs) and are reviewed like any new data
   (`tools/stop_signs_review.py`; maintainer, 2026-11-18).

**Checking a publish:** `python -I tools/snapshot.py verify` (#107). It lists the store once and fetches
back only what this publish added: source files no earlier snapshot in `snapshots/` has, built files not in
`main`'s `data/MANIFEST.json` (`--base REF` for another). Files an earlier snapshot had were checked when
it was published. Don't restore the whole snapshot into a fresh checkout to check a publish: on
2026-10-29c that is 1,117 store objects (~2 GB) against 147 for `verify` (35 s).

**Facts over a source** (#670): each tool that applies a `data/truth.json` fact over a source states it in the
`provenance.facts` of the file it writes: holds (still needed), matches (the build without it gives the same: it can
be retired), changed, and for a fact that confirmed a source agrees or moved (`tools/sources.py` `fact_state`;
`sources.OVERRIDES` names the sections, where their facts are and their stable ids). `tools/fact_status.py` lists them
across the built lines; the weekly housekeeping pass posts those to retire or look at again, and `tools/rebuild.py`
prints the counts. A fact that corrects a source records what the source said when it was recorded (`postedSpeeds`
`osm`, a stop sign's `pin`, a stepped-curve answer's `step`: its card's radii, #672), so a later change of the source can show as changed, and a source that still gives
what it gave then holds, however near the fact: the maintainer saw that value and set theirs apart (#685).

Each match is reviewed before it retires, so that each fact is replaced properly (maintainer, 2026-11-18):
`python -P -E tools/fact_review.py` writes a card per match with a point
(`reports/review/fact-matches-N.json`: the maintainer's fact and the source's over the orthophoto), and `--import` applies
the answers. A retired stop sign becomes a confirmation of the DTM's sign (the build takes the same sign, its card stays
answered, a DTM refresh that moves it shows as moved); any other retired fact is cut out of `truth.json`. A placed
stop sign matches the DTM's sign within 2 m in the plane, never OSM's stop position, which lies on the track's centre
line (`tools/stop_signs_review.py` `MATCH`). A match without a point (a speed, a structure, a style answer) is retired
by hand in a PR that quotes it.

Derived files in `raw/` (the OSM answers `build_line.py` caches in `raw/lineN/`, unpacked `.gpkg`) are
not part of a snapshot; they are recomputed from it (each OSM answer is keyed by the extract, its query
and the code of `tools/osm_local.py` and `tools/geo.py`, and recomputed when any of them changes). So are the
extract's index beside the machine cache (`TRAMDATA_CACHE/osm-index/<extract>-<code>/`, [world build](docs/world-build.md)), DI's and the
archive's parsed tracks and DI's network (`TRAMDATA_CACHE/kept/`, keyed by the sources' provenance hashes and the code
that reads them; `tools/dtmp_tracks.py` `kept`) and the rebuild's step records with the outputs they name
(`TRAMDATA_CACHE/stepcache/`; `reports/rebuild/cache/` of the checkout without a machine cache).

## Public data releases

Each alpha tag's built data is public, without a login (#721): GitHub's release of the tag
(`https://github.com/jnd-cz/prague-transport-sim/releases/tag/alpha-N`) holds
- `data-alpha-N.zip`: `data/NAME` for every file the tag's `data/MANIFEST.json` names, and `data/LICENCES.md`
  (`data-alpha-N-1.zip`, `-2` … where the data passes 1.8 GB: GitHub takes a file under 2 GiB);
- `MANIFEST.json`, the tag's, byte for byte; `LICENCES.md`, the licence and every source's credit;
- `release.json`: per zip its size, hash and the hash of each file in it.

`python -I tools/snapshot.py data-fetch --release [alpha-N]` takes `data/` from it in a checkout of the tag
(`snapshot.Release`: the zips that hold the files the checkout lacks, each checked by its size and hash, then each file
by the manifest's hash, through the machine cache where there is one; `--from URL` reads a copy of the release's files
elsewhere). `tools/data_release.py build` makes the release in a checkout of the tag (`reports/data-release/alpha-N/`),
`upload` puts it on GitHub's release with `gh`; `tools/deploy.py --target alpha --tag alpha-N` runs both with the
alpha's [deployment](docs/deployment.md#the-closed-alpha).

**What goes out** ([the decision](docs/decisions/2026-12-14-public-data-release.md)): the built data, as a whole under
the ODbL 1.0, its contents from the CC BY sources keeping their credits. `python -I tools/sources.py --licences` prints
the licence table: per source its licence and whether its raw snapshot may be public, per licence what the built data
owes it (`sources.LICENCES`, `sources.RAW`). `build` refuses data whose provenance names a source whose built data may
not be published, or not yet (a licence that waits for the maintainer's answer). The raw snapshots stay in the private
store; `reference/` never leaves it. `data/LICENCES.md` (`sources.notice`) goes with the data wherever it goes: in the
zip, beside a fetched release's files, and on every deployed site; it is in no manifest, and `status` does not list it.

## Regional DTM monthly downloads and JVF transition (#63)

**Status 2026-12-23:** the index gives every package of the state 2026-11-30 a download code, JVF 1.5.0.2 included, and
the reader reads it: Praha 1's sets 1 to 3 are the same in JVF and GeoPackage. The formats compared, what each set holds
and which to pin: [DTM download formats](docs/research/dtm-download-formats.md). What November changes against the pinned
packages: [the refresh assessed](docs/research/dtm-refresh-2026-11.md), measured with `tools/dtm_months.py`. It comes in
with the next full rebuild (maintainer, 2026-12-23). Every other entry of
the Geoportál: [the open data, entry by entry](docs/research/geoportal-open-data-2026-12.md). The tram lines being built,
their stops and where each is known from: [planned tracks](docs/research/planned-tracks-2026-12.md) (#1499).
Fetch sets 1 to 4 and 7 only: sets 6 and 8 have codes in the index, but the provider describes them as containing
non-public data. Of two SHP links take the one without `_tmp`; the other expires.

**Status 2026-11-05:** the two live ZPS indexes list all **57 Prague districts** at state **2026-10-31**
only, in all four formats (GPKG, JVF, SHP, DGN); the 2026-09-30 packages are no longer listed (ours stay
in the store and in snapshots up to `2026-11-05`). October is the last state published before the JVF
1.5.0.2 freeze (2026-11-10 22:00). **Snapshot `2026-11-05b` pins it** for the 17 districts of the five
lines (maintainer, 2026-11-05). Its schema is September's:
`tools/dtm_schema.py --compare` of all 34 packages finds 24 identical and 10 that differ only in which
classes a district has objects of (layers new or gone in that district), each class with the same
columns as in other districts' September packages; the one of them our tools read, the tree pits
(`Vegetační mísa`), is unchanged. Built data stays on September until the next rebuild of all lines
(W1, ROADMAP.md).

The [regional distribution page](https://portal.dtm-praha-sck.cz/poskytovani-dat) links to Geoportál's
monthly public ZPS packages. [Provider guidance](https://portal.dtm-praha-sck.cz/poskytovani-dat/zpusoby-poskytovani-prazskych-dat-dtm)
lists JVF, DGN, SHP and GPKG; the same four formats are present in both current ZPS indexes.
The [provider's announcement](https://portal.dtm-praha-sck.cz/archiv-zprav?typ=Praha) says monthly
packages have the state of the last calendar day of the month. The month in a filename is the
**data-state date**, not necessarily the export/publication date.

| Set | Content | Catalogue / download page | Website JSON index |
|---|---|---|---|
| 2 | ZPS_OPL, derived surface polygons | [ZPS Sada 2](https://geoportalpraha.cz/data-a-sluzby/225F0FAF-C041-439D-A3B5-B2BADA225683), [downloads](https://geoportalpraha.cz/data-a-sluzby/ke-stazeni/225F0FAF-C041-439D-A3B5-B2BADA225683) | `https://geoportalpraha.cz/api/get-dtm-download-metadata?code=02` |
| 3 | ZPS_KR, drawing lines and points | [ZPS Sada 3](https://geoportalpraha.cz/data-a-sluzby/28A24EB4-5EE8-436E-B0BB-357025258211), [downloads](https://geoportalpraha.cz/data-a-sluzby/ke-stazeni/28A24EB4-5EE8-436E-B0BB-357025258211) | `https://geoportalpraha.cz/api/get-dtm-download-metadata?code=03` |

**When the index or the download server fails** (2026-10-31: both answered 502 for hours, the download
server for every client): wait, or read the index in a browser and save the entries
(`tools/dtm_packages.py --fetch --index FILE`, #125). Requests are never disguised as a browser's.

**Finding each month's UUID:** these are the working JSON endpoints used by the website, rather than
a promised, versioned public API. Each response is an array of districts (`obec`), each containing
`formats`. Select records by `obec_kod`, `format` and `platnost`; use the **returned** `kod_stazeni`,
which contains both UUID and filename. Prepend
`https://isdtmk.dtm-praha-sck.cz/api/istem/vydej/download/path/`. Do not guess the UUID or replace
the month in an older URL. `soubor_nazev` and `velikost` give the expected filename and byte count.
Current pattern: `VS_CZ010_MOMC_<district>_<yyyymmdd>_ZPS_OPL|KR.gpkg.zip`.

`python -I tools/dtm_packages.py --fetch` does this for every district in `DTM` that lacks a pair in
`raw/dtm/`: the index's newest month, the size checked against `velikost`, the ZIP tested, and the URL
and state recorded in `raw/dtm/provenance.json` (in the `dtm` group) after each package. Packages
pinned before #125 have no recorded URL.

**JVF from ČÚZK's DMVS** (#715): the index lags with the GeoPackages (on 2026-12-02 the November month listed
`kod_stazeni` for its GeoPackages empty in every district), while DMVS (`https://dmvs.cuzk.gov.cz`, Výdej dat DTM,
Veřejné datové sady: state data of Hlavní město Praha) lists every district's survey as JVF on the same download
server, `VS_CZ010_MOMC_<district>_<yyyymmdd>_ZPS_OPL.jvf.zip` and `_KR`. `python -I tools/dtm_packages.py --fetch
--dmvs [--districts A,B]` fetches the missing pairs of DMVS's newest state into `raw/dtm/` with their URL and state in
`provenance.json`. A district takes its GeoPackage pair where it has one and its JVF pair otherwise; the tools read
a JVF package through `tools/zps_jvf.py`, which converts it once into a GeoPackage in the machine cache. Against the
GeoPackage of the same district (Praha 13) every layer and every unchanged record's geometry is the same
(`python -P -E tools/zps_jvf.py --compare`); the differences are listed in the tool.

**A new month:** first `python -I tools/dtm_packages.py --dates`: the month `raw/dtm/` holds and the newest one the
index and DMVS offer. The GeoPackages are taken unless DMVS is ahead and that month is wanted (maintainer, 2026-12-23).
`python -P -E tools/dtm_months.py --new DIR` says from packages held outside `raw/` whether the month is worth it: what
changed, the heights, the places by the tracks. Then `python -I tools/dtm_packages.py --fetch --refresh` (JVF: `--fetch
--dmvs --refresh`) takes every district of `raw/dtm/` and of `DTM` whose month is older; once a district's newer pair is
complete, the older one, GeoPackage or JVF, leaves `raw/dtm/` (ZIPs, unzipped packages, provenance), so the snapshot
published from it holds one month per district. Then `tools/dtm_schema.py --compare` per package, `snapshot.py publish`,
`verify`, and `snapshot.py fetch` (it unzips the new packages). The download server closes the connection after
a few dozen packages (2026-11-05: at 27 and 29 of 34): a rerun 5 minutes later fetches the rest and
records what the stopped run had fetched.

**Other checkouts after such a snapshot:** `snapshot.py fetch` adds what the snapshot lists and removes what it
replaced: a file in `raw/` the snapshot does not list, at a path and with bytes an older snapshot holds, with the
folder unzipped from it (#332). These are links to the machine cache, and the store and the older snapshots keep
the files. A file in no snapshot, or with other bytes, stays: `status` lists it as a new input file and
`data-publish` refuses on it.

For example (PowerShell; the same two requests work with `curl`), stage the latest advertised Praha 2
GPKG and matching JVF header reference **outside raw/** before deciding whether to replace pinned
sources:

```powershell
$dtmStage = 'reports/rebuild/dtm-transition'
New-Item -ItemType Directory -Force -Path $dtmStage | Out-Null
foreach ($dtmSet in @('02', '03')) {
    $dtmRows = Invoke-RestMethod "https://geoportalpraha.cz/api/get-dtm-download-metadata?code=$dtmSet"
    foreach ($dtmFormat in @('GPKG', 'JVF')) {
        $dtmPackage = $dtmRows.formats |
            Where-Object { $_.obec_kod -eq '500089' -and $_.format -eq $dtmFormat } |
            Sort-Object platnost -Descending | Select-Object -First 1
        if (-not $dtmPackage) { throw "No Praha 2 $dtmFormat package in set $dtmSet" }
        $dtmUrl = 'https://isdtmk.dtm-praha-sck.cz/api/istem/vydej/download/path/' + $dtmPackage.kod_stazeni
        $dtmFile = Join-Path $dtmStage $dtmPackage.soubor_nazev
        Invoke-WebRequest $dtmUrl -OutFile $dtmFile
        if ((Get-Item -LiteralPath $dtmFile).Length -ne [long]$dtmPackage.velikost) { throw 'Download size mismatch' }
        Get-FileHash -Algorithm SHA256 -LiteralPath $dtmFile
    }
}
```

ZPS catalogue records advertise **WMS** map services (`dtm_zps_plochy_seda` and
`dtm_zps_linie_body` under `https://isdtmk.dtm-praha-sck.cz/api/wms/v1/…/service.svc/get`).
The checked provider pages/catalogue records do not identify a public **WFS** download endpoint;
the verified vector-data route here is the package index above. This is not a claim that no WFS
exists elsewhere. E-výdej provides registered, area-specific exports (125 ha free limit); it is not
needed to fetch the public monthly packages. See [access guidance](https://portal.dtm-praha-sck.cz/poskytovani-dat/zpusoby-poskytovani-prazskych-dat-dtm).

**What our tools rely on** in these packages (file and folder names, layer names and type codes,
`UrovenUmisteniObjektuZPS`, geometry types, EPSG:5514) and the measured pre-transition baseline of
the 16 pinned packages: `docs/knowledge.md`, "Regional DTM ZPS packages". The comparison below checks
exactly those.

**Schema inspector and comparison:** stdlib-only, read-only inputs; ZIPs are inspected through
temporary copies. Full names, type codes, columns/types/defaults, geometry declarations/dimensions
and CRS definitions go to the JSON report. Human output groups repeated attribute sets as A1, A2,
etc. XML/JVF input reports its explicit header separately. Exit codes: 0 inspection/identical schema,
1 schema differences, 2 invalid input. Feature contents, hashes and data-state/write dates are
reported separately and do not create false schema differences.

```powershell
python -I tools/dtm_schema.py 'raw/dtm/*500089*.gpkg.zip' --output reports/dtm-praha2-before.json
python -I tools/dtm_schema.py OLD_OPL.gpkg.zip NEW_OPL.gpkg.zip --compare --output reports/dtm-opl-diff.json
python -I tools/dtm_schema.py OLD_KR.gpkg.zip NEW_KR.gpkg.zip --compare --output reports/dtm-kr-diff.json
python -I tools/dtm_schema.py NEW_OPL.jvf.zip NEW_KR.jvf.zip --output reports/dtm-jvf-headers.json
python -I tools/test_dtm_schema.py
```

**The switch:** the [2026-09-29 provider notice](https://portal.dtm-praha-sck.cz/archiv-zprav?typ=Praha)
stops accepting updates **2026-11-10 22:00** and resumes **2026-11-18 23:59**, accepting only JVF
**1.5.0.2** afterwards (Prague local time). This is a submission-format notice; it does not establish
that monthly GPKG schemas change or that downloads stop during the submission freeze.

After the switch, fetch the first genuinely **newly generated** Praha 2 OPL/KR export and its JVF
companions. A download made on 19 November can still be an old export; check `platnost`, the filename,
`DatumZapisu` and `VerzeJVFDTM`. With monthly publication the first relevant package may arrive later.
Compare both GPKGs against the pinned September archives and record the exact differences and new
header version in #63 and here. If a consumed name, code, attribute, encoding or CRS changes, open a
tool-change issue with the diff. If there are no differences, record that **only for the tested new
exports**. Done for set 1 (Praha 1, 2026-12-22); sets 2 and 3 wait for the same comparison.

**2026-11-26, after the switch: no new export yet.** Both indexes list all 57 districts at state
**2026-09-30** only, in all four formats; October (listed 2026-11-05) is gone from them again. Praha 2's
four packages from the index (OPL and KR, GPKG and JVF) are byte for byte the pre-switch September ones:
SHA-256 `e9dce755…` and `dd7e0fe5…` as pinned in snapshot `2026-10-23`, and the JVF companions
`ba86e8f6…` and `3384bf02…` of 2026-10-30, header `1.4.3`, `DatumZapisu` 2026-10-01. The first state that
can be a JVF 1.5.0.2 export is 2026-11-30's, expected in the first days of December; look again after
2026-12-08 (#63).

## Source groups

The snapshots and what each one added: [snapshots/README.md](snapshots/README.md). How some groups
are acquired:

### Transport infrastructure (DI set 7)

Acquisition and offline inspection: `python -P -E tools/dtm_di.py --fetch`, then
`python -P -E tools/dtm_di.py`. It selects every district the city's tram ways cross (OSM's, depots and sidings
included: the track graph is the whole network's, #715) and both route directions of the five built lines, by the
snapshot's OSM district boundaries: 20 districts. `--fetch` takes only the districts not held, at the index's newest
state, and keeps the index it read as `catalogue-<date>.json`; the held packages stay as they are, so two states can
stand side by side: in snapshot `2026-11-30` Praha 15, Slivenec, Štěrboholy and Zličín are at 2026-09-30, the other 16
at 2026-10-31 (on 2026-11-30 the index listed only 2026-09-30 and October's paths answered 404; all 20 are JVF 1.4.3;
the four's tram records are all `NeuplnaData`, last changed 2026-07-24, while October changed 2,526 of the 16's 23,464:
the next refresh brings all 20 to one state, #63). Sources go to `raw/dtm-di/`, separately from the
ZPS street survey: public **JVF ZIPs**, catalogue, exact download provenance and provider terms.
The snapshot scanner includes them; the report reads the ZIPs directly, without unpacking or
altering generated line data. [Access/licence distinction and measurements](docs/decisions/2026-10-27-track-source.md#district-acquisition-2026-10-30-61).
The first acquisition is published in snapshot `2026-10-30` (#61), the state 2026-10-31 in `2026-11-03b` (#209); the
old records it keeps beside their re-entries: [knowledge](docs/knowledge.md#di-track-geometry).

**JVF 1.5.0.2** (#980): the first export in it (state 2026-11-30, written 2026-12-01) holds DI's objects and attributes
as before, in other elements: a record is `ZaznamObjektuRefV` (was `ZaznamObjektu`) with no `cmn:ZapisObjektu`, its
attribute groups are in the object type's namespace (`osktra:SpolecneAtributy…`, were `atr:`), its geometry is wrapped
in `cmn:Linie3D`, and it gains `atr:IDRDTI`. `dtm_di.records` reads both (`dtm_di.py`, `dtmp_tracks.py`); a tram layer
read as empty raises. `dtm_schema.py --compare` also compares each object type's element paths, so a change like this
one is a schema difference. Praha 1, 2 and 7 read alike in both: 1,661 / 1,660, 1,177 / 1,174 and 828 / 828 tram track
axes, none of the kept ones moved. On 2026-12-02 the index listed the month but gave JVF no download code; the
packages came from the provider's download paths.

### IPR 1 m terrain

`python -P -E tools/ipr_dtm.py --fetch` downloads `DTM.zip` (2.05 GB, one BigTIFF) with its catalogue
records and writes `raw/ipr-dtm/provenance.json` (URLs, date, sizes, SHA-256); `fetch` unzips it into
`raw/ipr-dtm/DTM/`. `python -P -E tools/ipr_dtm.py` checks the file's layout and prints a few heights. The
build reads only the tiles it needs. Its datum and what was measured: [source per
layer](docs/decisions/2026-10-30-source-per-layer.md).

### IPR 1 m surface

`python -P -E tools/ipr_dsm.py --fetch` downloads `DSM.zip` (1.80 GB; #1052) with its catalogue record and writes
`raw/ipr-dsm/provenance.json`; `fetch` unzips it into `raw/ipr-dsm/DSM/`. The zip holds one BigTIFF,
`DSM_1m_voda.tif` (35,000 x 26,000 float32 cells of 1 m, uncompressed, tiled 256 x 256, no-data NaN), a world file and
IPR's metadata. The catalogue states no cell size, coordinate system or datum; the file's GeoKeys say "S-JTSK / Krovak
East North + Baltic 1977 height", and its cells' edges lie on whole metres (the top-left centre is (-757499.5,
-1034000.5)). Its lineage names the 2026 spring flight (`DSM2026`, `Jaro_DSM`), copied on 2026-11-25.
`python -P -E tools/ipr_dsm.py` checks the file's layout and prints a few heights.

### The track surfaces by IPR's network scheme

`python -P -E tools/ipr_track_scheme.py` reads what every track is laid in off the network scheme in IPR's track
standards (*Standardy tramvajových tratí*, pp. 18-19, the network at 2025-12-31; https://iprpraha.cz/page/4141) onto
the track graph and writes `data/city.scheme.json`: per edge, runs of the scheme's eleven classes with whether the rails
are 49E1 (#1112; the maintainer, 2026-12-07: the baseline of the track styles where no fact says). The drawing's
strokes were dumped once with pdf.js into `raw/reference/ipr-katalog/derived/` (`raw/reference/SOURCES.md`); the PDF
and the strokes stay in the private store, with no licence stated by IPR, and the built data carries only the class
per stretch of track. A new edition of the standards is a new dump by hand and a look at the fit the tool prints
(`--calibrate`: against the styles, the maintainer's answers, OSM and the lidar;
[what was measured](docs/research/track-surface-sources.md)).

### IPR's planning layers

`python -I tools/ipr_layers.py --fetch` asks IPR's portal for six hosted layers of its planning data, each whole
(#1113; the maintainer, 2026-12-07): the storeys and roof kind of every building (`URK_CUR_URK_SS_PODLAZNOST_P`), a
building's period (`URK_CUR_URK_STARIZASTAVBY_P`), the localities with their structure type
(`URK_CUR_URK_LOKALITYSTAV_P`), the built-up area by year (`URK_CUR_URK_VYVOJZASTAVBY_P`), the noise walls with their
heights (`HM_CUR_HM_HLUKOCHR_BARIERY_L`) and the fences and other barriers by kind (`URK_CUR_URK_SS_PREKPROST_L`). A
layer is asked for by object id, as many records an answer as it gives (2,000), one request at a time; a fetch cut
short goes on from the pages kept in `reports/ipr-layers/`, and a layer is written only when as many records came
as the service counts. Each is `raw/ipr-layers/<name>.json.gz` (the layer's description and every record as served,
the geometry in WGS 84), with its address, the licence its portal item states ("CC BY", no version), its last edit,
the counts and the hash in `raw/ipr-layers/provenance.json`. The bare command lists what is held. No build reads
them yet: they wait for the buildings' types (#55, #986), a place's character (#1097) and the placed objects (#14).
What each holds and what was measured on it: `docs/research/prague-building-attributes.md` and
`docs/research/prague-geodata-2026-12.md` (#1100).

**TSK's layers** on the same portal are fetched the same way (#556; the maintainer, 2026-12-10), 11.3 MB in all, each
"CC BY" by its portal item: the paid zones' parking sections, a polygon per stretch of kerb with its stall count
(`DOP_CUR_DOP_ZPS_USEKY_P`, 16,876, last edited 2026-09-07), the reserved stalls (`…_ZPS_ZAS_P` deliveries 1,145,
`…_ZPS_SPEC_P` special 1,079, `…_ZPS_ZTP_SDR_P` and `…_ZPS_ZTP_RZ_P` disabled 1,456 and 2,037), the no-parking sections
(`…_ZPS_ZM_P`, 13,141) and the street sections with their road class (`DOP_CUR_DOP_TSK_ULICUSPAKOM_L`, 51,361 lines,
`tridamk` 1 to 4 for MK I to IV, 0 where none; last edited 2026-12-02). `tools/carriageway.py` reads the parking
sections, the reserved stalls and the classes (`tools/sources.py` `tsk-parking`, `tsk-streets`; layers `parking` and
`roadclass`); the no-parking sections are held and not read (gaps of a few metres inside a stretch of parking:
`docs/research/profily-ulic/rules.md`).

### Archived DTMP track heights

`python -P -E tools/dtmp_tracks.py --fetch --acquire-only` acquires the archived tram-axis layer
(`CTMTP_KOD=55010`, MapServer layer 10), preserving the feature-ID inventory, metadata, complete
3D query batches and provenance in `raw/dtmp-tracks/`. `python -P -E tools/dtmp_tracks.py` compares
it offline with DI in the same 16 district export polygons and on both paths of all five lines.
The city-wide archive is only about 15 MB; the assessment clips it to the DI area. Results and the
matching/structure checks are documented in [the fallback assessment](docs/decisions/2026-10-30-track-height-fallback.md).

### Archived DTMP street lines at the bridges

`python -P -E tools/dtmp_lines.py --fetch` (on the maintainer's word; `--places` prints what it would ask) takes the
archive's street lines from the same layer (MapServer layer 10) where a deck may be built from them: road and path
edges, railings, barriers, retaining walls and bridge lines (`dtmp_lines.CODES`), each with its heights and its record's
dates. The layer holds 1.56 million lines of these codes over the city, so they are asked only in boxes 30 m round the
ways OSM tags a bridge (the city's roads and footways, the tram ways) and round the decks the build made itself; the
boxes go into the snapshot (`raw/dtmp-lines/places.json`) with the ID inventory, the query batches and their hashes
(`provenance.json`). `python -P -E tools/dtmp_lines.py` reports the snapshot offline; `dtmp_lines.lines()` reads it,
checked against the hashes. The current survey comes first: a line is evidence only where the survey draws no deck.
`tools/deck_fit.py` reads them where the checkout's snapshot has them: a deck the fit makes takes its carriageway and
sidewalks from them (`zps_decks._across`); in a checkout without them it is its way's band, and the step's counts say
so (`checks.deckFit.lines` 0). The acquisition of 2026-12-07 is published in snapshot `2026-12-07d`.

## The store (admin)

An SFTP-only account `tramdata` on the storage server, chrooted to its folder (`store/sources`,
`store/builds`), keys only. Setup: `ChrootDirectory` owned by root, `ForceCommand internal-sftp`,
`PasswordAuthentication no` in a `Match User tramdata` block of `sshd_config`. Other hosts: pass
`--store HOST:DIR` or set `TRAMDATA_STORE`.

Licences of the stored sources are listed per group in each snapshot manifest; the game's attribution
line repeats them, and `python -I tools/sources.py --licences` says per source whether its raw files may be public. The
store is private: `reference/` (the DPP textbook, the ČKD manuals, the other research downloads and the maintainer's ride recordings, per file in
its `SOURCES.md`) is for private reference only, with no licence cleared, and is not served with the game.
