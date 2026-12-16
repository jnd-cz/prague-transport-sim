# The timetable pack: a network file and a month's timetable file of integer columns (#1210)

Status:
- **Chosen by the maintainer (#1210, 2026-12-10):**
  - a format of our own, not SQLite or an existing binary GTFS, documented here;
  - the page accepts both it and a GTFS zip;
  - built in PHP on the host;
  - shapes at 1 m;
  - **two files**: the network, and one timetable for the last month and the days ahead.
- **The layout below is version 1, as `tools/timetable_pack.py` writes and reads it** (the reference). The host's
  PHP writer and the page's JS reader follow it and are tested against it. A few things changed from the first
  design, each so that every language writes the same bytes; *Measured on the reference* gives the real sizes.

## What it replaces, measured

PID's feed of 2026-12-05, the week Mon 12-07 to Sun 12-13: every trip running in it and what it uses. The sizes are those of a prototype (not in the repo, #1210) of the model below.

| one week | every mode: 77,202 trips, 1.55 M stop times, 17,740 stops, 7,376 shapes (3.2 M points) | trams: 12,255 trips, 362 k stop times |
|---|---|---|
| GTFS text | 239.2 MB | 31.1 MB |
| … as zip (deflate 9) | 53.2 MB | 4.84 MB |
| SQLite, `stop_times` as rows | 72.5 MB; deflate 23.2; brotli 11.4 | 12.1; 4.64; 2.17 |
| SQLite, this model (patterns and profiles as blobs) | 30.9 MB; 6.02; 3.44 | 2.36; 0.41; 0.19 |
| **this model, integer columns** | **15.8 MB; 4.27; 2.60** | **1.02; 0.23; 0.12** |

**Why a format of our own** (#1210 lists the others):
- **No standard:** no binary form of static GTFS is a standard.
- **gtfs-proto, the nearest:** it needs protobuf and Zstandard in the page and has no run chains. Its ideas are taken over: itineraries, deltas, delta files.
- **SQLite:** in the page it means about 1 MB of WebAssembly, and it is 1.3–1.8× larger here (brotli to deflate, every mode and trams).
- **Reading:** the page, the tools and the host all read integer columns with what they have: typed arrays, `struct`, `unpack`.
- **Access pattern:** a page loads the timetable whole and indexes it in memory. Nothing queries it piecewise.

## What repeats in a timetable, measured

**Stop times.** GTFS lists every stop of every trip: one row each, 1.55 M rows for the week.
- **Grouped:** the trips ride 7,255 stop sequences with 11,959 time profiles. 5,386 of the sequences have one profile.
- **A variant against its sequence's most used profile:**
  - all modes: 1 running time or dwell differs in 23 % of the variants, 2 in 26 %, 3–4 in 24 %;
  - trams: 1 in 34 %, 2 in 28 %, 3–4 in 27 %.
- **Example:** tram 9's main sequence of 30 stops carries 352 trips in 7 profiles: 46 min for the day, 44 min for the shoulders, 42 min early and late, and 4 rare ones.

**Days.** The feed of 12-09, packed for 7 and for 14 days, costs 4.43 and 4.54 MB deflate. The second week holds the Christmas changes of the 18th, 19th and 21st. A trip that runs on several days is stored once with its day mask, so twice the days cost 2.5 %.

**Shapes** are most of the rest: 3.05 of the 4.43 MB. They do not grow with days.
- **Shared segments:** cut at the trips' stops, the 3.2 M points are 746 k in shared segments. The trams' are 12,883 of 169 k.
- **PID's precision:** 6 decimals, 0.11 m north and 0.07 m east.
- **Their real accuracy:** a tram shape point lies a median 1.52 m from the track graph's nearest track (99 %: 2.76 m). PID draws the middle of the double track. The points are 15 m apart (median).
- **So 1 m loses nothing real.** The game drives trams on the graph to the centimetre.

**Times** are whole minutes for trams, buses, trolleybuses, ferries and the funicular; whole 30 s for rail; 5 s for the metro.

**Delta of delta** (each step predicted from the last):
- shapes: −9 % deflate at 1 m, −13 % at 0.1 m;
- trip starts (headways): nothing, since deflate already catches a regular headway.

**Order:** shapes written in id order (a line's variants side by side) deflate to 2.96 MB, against 4.53 MB in the feed's order.

**Reading speed.** In headless Chromium on the 4-core build machine, the 14-day pack of every mode:
- inflates from 4.5 MB to 18.4 MB in about 115 ms (deflate-raw, `DecompressionStream`);
- decodes its 10.6 M varints in about 140 ms on one core.

The trams' GTFS cut alone takes 2.7 s to read today.

**Varints, not fixed-width arrays:** fixed width would skip the decode, but its raw size is 2–3× larger, so inflating and storing it cost more.

## The two files

| file | holds | changes | brotli, every mode |
|---|---|---|---|
| `network-<crc>.ttp` | agencies, routes, stops, and shapes as shared stop-to-stop segments | when a shape or stop is added (a diversion, a new line) | ~1.1–1.7 MB |
| `timetable-<first day>-<days>-<crc>.ttp` | the last month and the newest feed's days ahead: stop sequences, profiles, trips with day masks, run chains | each night | ~1.0–1.2 MB |

- **Index:** the host's `timetables/index.json` names the current pair; the timetable names its network by crc.
- **Caching:** each name follows its contents, so the browser keeps a network until it changes. A player who comes daily downloads the timetable (about 1 MB) and, rarely, a network.
- **Past days:** a day's own timetable is its bits in the day masks, so no separate versions are kept. These are the versions with changes that #1201 keeps as cuts.
- **GTFS stays an input:** the host keeps the newest GTFS cut for anyone who wants it, and the page still reads a GTFS zip a player loads, into the same model.

## The container

Both files, little-endian:

| field | type |
|---|---|
| magic | 4 bytes `TTPK` |
| format version | u16 (1) |
| kind | u16: 1 network, 2 timetable |
| sections | varint count, then per section: name (varint length + ASCII), compression (u8: 0 stored, 1 deflate-raw), raw length (varint), stored length (varint), crc32 of the raw bytes (u32) |
| bodies | in the directory's order |

**Compression:** each section on its own, deflate-raw at level 9 (window 15, memory level 8), stored instead where
that is no smaller. Every browser inflates it (`DecompressionStream`), as do PHP (zlib) and Python. The host also
serves the whole file brotli-compressed over HTTP, as it serves the data. In the page's storage it stays deflated.

**Names follow the contents:** `<crc>` is the crc32 of the sections' raw bytes in their order, not of the file. So the
name does not depend on which zlib compressed it. The network's `meta` holds nothing that changes nightly, so a
network keeps its name until its contents change.

**The encodings** of a column's values:
- `uv`: LEB128 varint;
- `sv`: zigzag varint;
- `d1`: zigzag delta of the previous value in the column (from 0, and on across a list's end into the next list);
- `d2`: zigzag delta of the previous delta (likewise);
- `s`: an index into the file's `strings` (an empty field is the empty string, which is a string like any other);
- `o`: 0 for none, else index + 1;
- `bytes`: a varint length, then the bytes.

A column is its varint count, then its values. A section is its columns in the order this note lists (the reference's
`COLUMNS`). A list per row (a sequence's stops, a shape's segments) is a count column and a flat column of all rows'
items.

**`meta`** is UTF-8 JSON with its keys sorted and no spaces, the one readable section:
- **both files:** kind, version, and each section's columns as `name:encoding`;
- **the network:** the coordinate lattice (100,000 to the degree);
- **the timetable:**
  - its first day (`YYYYMMDD`), the number of days and when it was made;
  - its network's crc;
  - each mode's time unit in seconds, the greatest common divisor of the mode's times in the window (PID: 60 for trams, buses, trolleybuses, ferries and the funicular; 30 for rail; 5 for the metro);
  - the sources: each feed's name, release day and the days taken from it, and the orders borrowed.

**Orders follow first use,** not sorts of tuples, so a writer in any language gets the same bytes:
- the network's tables are in id order (byte order of UTF-8);
- `strings` in byte order;
- stop sequences, profiles and calendars in the order the trips first use them;
- the trips by profile, start, then id.

**Coordinates and distances are rounded from their text, in integers:** degrees to 1e-5, half away from zero;
`shape_dist_traveled` (km) to whole metres. So no float rounding can differ between languages.

## The network file

| section | columns |
|---|---|
| `meta`, `strings` | as above; `strings` is a count, then each string as a varint byte length + UTF-8 |
| `agencies` | id `s`, name `s`, url `s`, timezone `s` |
| `routes` | id `s`, agency `o`, short name `s`, long name `s`, mode (`route_type`) `uv`, colour `uv` and text colour `uv` (24-bit), flags `uv` (1 night, 2 regional, 4 substitute), url `s` |
| `stops` | id `s`, name `s`, lat `d1` and lon `d1` (1e-5 degree), parent `o`, kind `uv` (location type × 4 + wheelchair), platform code `s`, zone `s`; PID's `asw_node_id` `o` and `asw_stop_id` `o` (the number itself + 1) |
| `segments` | points per segment `uv`; lat `d2` and lon `d2` of every point (1e-5 degree) |
| `shapes` | id `s`, its segment count `uv`, the segments' indices `d1` |

**A shape's segments:** the shape is cut at the first point at or past each of its trips' stops' distances
(`shape_dist_traveled`). Each segment holds both its end points, and a point repeated after rounding is dropped. A
segment met again, in any shape, is stored once; driven the other way it is another segment. Segments are numbered as
the shapes, in id order, first use them. A trip's distances along its shape are kept with its stop sequence, so the
cut loses nothing.

## The timetable file

| section | columns |
|---|---|
| `meta`, `strings` | as the network's |
| `calendars` | `masks` `bytes`: each distinct day mask, ⌈days / 8⌉ bytes, bit *i* (of byte *i* / 8, from the low bit) for the first day + *i* |
| `sequences` | route `uv` (a network index), shape `o`, stop count `uv`; then per stop: stop `d1` (a network index), flags `uv` (pickup + 4 × drop-off + 16 × `trip_operation_type`), stop headsign `s`, stop icons `s`, bikes `uv`, distance along the shape `d1` (m) |
| `profiles` | sequence `uv`; then the running time `sv` from each stop's departure to the next stop's arrival (stops − 1 of them) and each stop's dwell `sv`, in the mode's unit |
| `trips` | profile `d1`, start `d1` (the first stop's arrival in the mode's unit, from the service day's midnight; past 24:00 allowed), calendar `uv`, headsign `s`, block `s`, flags `uv` (direction + 2 × wheelchair + 8 × bikes + 32 × exceptional), headsign icons `s`, the id: kind `uv` (1: PID's `LINE_NUMBER_YYMMDD` as three numbers in `idLine`, `idNumber`, `idDate` `uv`; 0: the text in `idText` `s`) |
| `runs` | per chaining (the days chained alike, e.g. the trams' Monday, Tuesday–Friday and weekend): calendar `uv`, run count `uv`. Per run: mode `uv`, line group `s`, run number `uv`, depot `s`, digit `uv`, night `uv`, the order borrowed `s` (empty: the feed's own), rule 2's stitches `uv`, the depot evidence `s` (`out:op7 in:op8`), stretch count `uv`; per stretch its trip count `uv`, depot `s`, the depot it pulls in to `s` (empty: none at its end), digit `uv`; the trips' indices `d1` |

- **A trip's route and shape** are its sequence's. A trip refers to its profile alone, and the profile to its sequence.
- **A run's trip index** is the trip with that id that runs on every day of the chaining.
- **Profiles are stored whole.** Storing them as changes to their sequence's first saves 17 % of 0.13 MB, which does not pay for a second encoding.

The [shared city](2026-12-16-city-authority.md) adds an optional `transfers` section after `runs`.
It holds UTF-8 JSON with two lists keyed by GTFS IDs. `walk` rows are
`[fromStop, toStop, seconds]` for type 2 transfers and pathways (both directions when bidirectional).
`timed` rows are `[fromStop, toStop, fromTrip, toTrip, maxWaitingSeconds]` for type 1 trip pairs.
Merged packs keep the latest feed's table. Old packs read as two empty lists.

**What is left out of GTFS:** fares, other transfer rules, pathway geometry, levels, `route_stops`, `vehicle_*`, `route_sub_agencies`,
and the shapes' own `shape_dist_traveled`. They come in as sections when the game needs them.

**Times are exact:** a profile's running times and dwells, in the mode's unit, sum back to every stop time of the GTFS.

## Measured on the reference

`tools/timetable_pack.py`, every mode; sizes as written (deflate):

| feed, window | network | timetable | together | trips |
|---|---|---|---|---|
| 12-09, 14 days (Christmas changes in the second week), no runs | 1.60 MB | 0.75 MB | 2.35 MB | 90,939 |
| 12-09, 7 days, with the trams' runs (Sunday's order borrowed) | 1.60 MB | 0.73 MB | 2.33 MB | |
| pinned (2026-10-21), 4 days, with the trams' runs | 1.61 MB | 0.64 MB | 2.25 MB | 73,880 |

- **Against the prototype:** its single file for the same 14 days was 4.54 MB. The shared segments, the 1 m lattice and `d2` take the shapes from 3.1 MB to the network's segments.
- **Round trip:** every day's trips and stop times come back exactly, and so does the network; the trams' runs come back as `tools/vehicle_runs.py` gives them (`tools/test_timetable_pack.py`).
- **Python's times, as a scale only:** reading the 52 MB feed takes 55 s, packing 11 s, decoding 5.6 s. The page's decode was measured at about 0.26 s for 14 days (above).

## Building it (the host, `tools/timetable_pack.php`)

Each night, after the download and the cut (#1201), `tools/timetable.php` runs the packer (`ttp_nightly`):
1. **Stream the feed:** `stop_times.txt` and `shapes.txt` are grouped by trip and by shape (86,664 runs for 86,664
   trips; 8,466 for 8,466 shapes). The packer keeps a trip's stop times as one packed string until its trips are read,
   and cuts a shape into segments as its rows end.
2. **Network:** stops, routes and shapes into the network's tables. Shapes are cut into segments at their trips'
   stops; a segment met again is shared.
3. **Trips:** each trip's stops and times become a sequence and a profile, kept by their contents (md5) and added
   when new; a trip is a short list of numbers. The model holds every text once.
4. **Run chains:** the trams' rules 1–4 as `src/gtfsRuns.js` runs them (the page's tangent plane for distances; the
   reference runs `tools/vehicle_runs.py`, and `tools/test_gtfs_runs_js.py` holds the two alike), with the run order
   borrowed from the archive's order files (#1201). The depots come from the site's `data/truth.json` and
   `data/city.depots.json`; without them, no runs. Other modes: later.
5. **Merging into the month:** the last night's timetable is read back. Its days from the window's start (today less 31
   days) to the day before the new feed's first keep what they had: each such day's own timetable, from the feed
   released on it. The new feed's days take its trips and runs.
   - **Order:** the new feed's trips and chainings come first, then the old days', added into the same model.
   - **Same trip:** a trip alike in both (every field, its stops and times) keeps one row with its days joined.
   - **Shapes:** PID numbers a line's shapes anew in each feed (trip `9_30682_261012`: `L9V2` on 12-06, `L9V1` on 12-09), so an old shape takes the new feed's id of the same geometry. An id the new feed gives another geometry becomes `<id>~<crc32 of its geometry>`. Without this, 36,538 trips of the two feeds did not join and the timetable grew by 46 %.
6. **Write:** the two files, named by their contents' crc; `index.json`'s `pack` names them, and the previous files
   go. The network keeps its name while its contents stay.

**Measured** (the build machine, PHP 8.4, `memory_limit` 512M, every mode, with runs): the five December feeds
(12-02, 12-05, 12-06, 12-09, 12-14) added night by night give one timetable of 26 days, 12-02 to 12-27 (network
1.63 MB, timetable 1.01 MB). The last night takes ~50 s with the download and the cut, the pack ~44 s of it.
- **Peak memory, by step:** read 262 MB, runs 228, merge 329, write 303.
- **Freed memory goes back:** PHP keeps freed blocks and its `memory_limit` counts them; the packer gives them back
  between its steps (`gc_mem_caches`). Without that the same night reached 500 MB.
- **A later window:** a dry run three weeks on drops the days before it and the shapes only they used; five weeks
  on, the old cuts and orders too.

The PHP writer gives the reference's bytes on the synthetic feeds, on their merge, and on two days of the pinned feed
with the trams' runs (`tools/test_timetable_php.py`).

## Reading it

- **`src/timetablePack.js`**, in the timetable worker (`src/gtfsRunsWorker.js`, given `pack: { network, timetable }`
  in place of a zip): it inflates each section, checks its crc and decodes the columns. Then it gives the same answer
  as a GTFS zip's: the day's tram trips (rows, stops and departures), the day's runs as the host chained them (each
  stretch's depot, pull-in depot and digit), and `source` (the feed the day came from) and `layout` (the order
  borrowed). The page leaves the runs as they are: it does not chain them again or borrow an order.
- **Which day comes from it** (`src/timetables.js`): the archive's `index.json` names the pack (`archiveIndex`). A
  day it covers is read from it before any GTFS: the game's, the player's own, the archive's cuts. A day before the
  newest feed's first is marked as the archive's, with the feed it came from; a borrowed order is named. A day it does
  not cover, or no pack (offline, a host without one), is read as before. The browser keeps the two files in its HTTP
  cache; their names change with their contents.
- **Measured** (headless Chromium, the build machine, the pinned feed): a day from the pack in 0.34 s, from the zip
  2.9 s. That pack holds every mode; the trams' 7,286 trips, their stops and their 482 runs are the zip's, to the trip.
- **`tools/timetable_pack.py`** reads and writes the format for the tools and the tests.

**Tests:**
- `tools/test_timetable_pack.py`: GTFS → pack → model gives every day's trips, stop times and the network back, and
  the runs as `tools/vehicle_runs.py` gives them; the month's merge.
- `tools/test_timetable_php.py`: the PHP writer gives the reference's bytes (synthetic feeds and their merge; two
  days of the pinned feed with the runs).
- `tools/test_gtfs_runs_js.py`: the page's day from the pack is its day from the zip (synthetic; two days of the
  pinned feed); a day the archive's pack covers is read from it.

## Not decided here

- **Bus run numbers** against realtime: later (#1210). The runs section holds every mode from the start.
- **Graph edges instead of geometry:** where the city's graph covers a route (trams today, roads later), its edges may replace the segments. That would be a section of the network file, once the city's model reads it.
- **A player's GTFS zip into a pack in the page:** smaller in storage. Not needed while the GTFS reader stays.
- **The pack in the browser's own storage** (beside the kept timetables, for days offline): the HTTP cache serves it
  for now.
