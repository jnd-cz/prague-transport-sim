# The timetable pack: a network file and a month's timetable file of integer columns (#1210)

Status:
- **Chosen by the maintainer (#1210, 2026-12-10):**
  - a format of our own, not SQLite or an existing binary GTFS, documented here;
  - the page accepts both it and a GTFS zip;
  - built in PHP on the host;
  - shapes at 1 m;
  - **two files**: the network, and one timetable for the last month and the days ahead.
- **The layout below is the design.** The packer's PR measures it, and changes this note where it must.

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

**Compression:** each section on its own, deflate-raw. Every browser inflates it (`DecompressionStream`), as do PHP (zlib) and Python. The host also serves the whole file brotli-compressed over HTTP, as it serves the data. In the page's storage it stays deflated.

**The encodings** a column can have:
- `uv`: LEB128 varint;
- `sv`: zigzag varint;
- `d1`: zigzag delta of the previous value in the column;
- `d2`: zigzag delta of the previous delta;
- `str`: an index into the file's `strings`;
- `opt`: 0 for none, else index + 1;
- `bits`: packed flags, one byte.

Each column is its count, then its values. A section is its columns in a fixed order, which this note lists.

**`meta`** is UTF-8 JSON, the one readable section. It holds:
- kind and version, and when it was made;
- the first day and the number of days;
- the time unit of each mode, in seconds;
- the coordinate lattice (1e-5 degree);
- the sources: each feed's name, release day and crc, and the days taken from it;
- a timetable's network crc;
- for each section, its column names and encodings, so a reader can check them.

## The network file

| section | columns |
|---|---|
| `strings` | count, then each: varint byte length + UTF-8. Sorted (byte order), so shared prefixes sit together |
| `agencies` | id `str`, name `str`, url `str`, timezone `str` |
| `routes` | id `str`, agency `uv`, short name `str`, long name `str`, mode (`route_type`) `uv`, colour and text colour `uv` (24-bit), flags `bits` (night, regional, substitute), url `str` |
| `stops` | in id order: id `str`, name `str`, lat and lon `d1` (1e-5 degree), parent `opt`, location type and wheelchair `bits`, platform code `str`, zone `str`; PID's `asw_node_id` and `asw_stop_id` `d1` |
| `segments` | the shared stop-to-stop polylines in shape-id order of first use: per segment its point count, then lat and lon `d2` (1e-5 degree) |
| `shapes` | id `str`, segment count `uv`, segment indices `d1` |

**A segment** runs from one stop's point on a shape to the next stop's, in the direction of travel; driven the other way, it is another segment. The stop's point is the shape point at its `shape_dist_traveled`. A trip's distances along the shape are kept with its stop sequence, so nothing is lost by the cut.

## The timetable file

| section | columns |
|---|---|
| `strings` | as the network's: headsigns, block ids, trip ids that are not PID's numbers, icons |
| `calendars` | the distinct day masks: count, then each ⌈days / 8⌉ bytes, bit *i* for the first day + *i* |
| `sequences` | per stop sequence: route `uv` and shape `uv` (indices into the network), stop count, stop indices `d1`, per stop a `bits` byte (pickup 2 bits, drop-off 2, `trip_operation_type` 4), stop headsign and stop icons as a sparse list (stop, `str`), distance along the shape `d1` (m) |
| `profiles` | per profile: its sequence `uv`, then per stop the running time from the stop before and the dwell, `uv` in the mode's unit. A profile that is not its sequence's first is stored as changes to it: count, then (stop `d1`, running time `sv` change, dwell `sv` change) |
| `trips` | sorted by sequence, profile, start: sequence `d1`, profile `d1`, start `d1` (the mode's unit, from the service day's midnight, past 24:00 allowed), calendar `uv`, headsign `str`, block `opt`, direction, wheelchair, bikes and exceptional `bits`, headsign icons `opt`, id: PID's `LINE_NUMBER_YYMMDD` as three `uv`, else 0 and a `str` |
| `runs` | per chaining, one for each group of days chained alike (the trams' week: Monday, Tuesday–Friday, the weekend): its calendar `uv`, its run count. Per run: mode `uv`, line group `str`, run number `uv`, depot `opt` and its digit `uv`, night `bits`, how it was chained (0 the feed's own order, 1 an order borrowed from source *k* + 1, plus the count of rule 2's stitches), vehicle stretch lengths, the trips' indices `d1` |

**What is left out of GTFS:** fares, transfers, pathways, levels, `route_stops`, `vehicle_*` and `route_sub_agencies`. They come in as sections when the game needs them.

**Times are exact in each mode's unit:** a profile's times sum back to every stop time of the GTFS.

## Building it (the host, `tools/timetable.php`)

Each night, after the download (#1201):
1. **Stream the feed:** `stop_times.txt` and `shapes.txt` are grouped by trip and by shape (86,664 runs for 86,664 trips; 8,466 for 8,466 shapes), so the packer holds one trip and one shape at a time.
2. **Network:** stops, routes and shapes into the network's tables. Shapes are cut into segments at their trips' stops; a segment met again is shared.
3. **Trips:** each trip's stops and times become a sequence and a profile, looked up by their keys and added when new.
4. **Run chains:** rules 1–4 of `tools/vehicle_runs.py`, with the run order borrowed from the saved release orders (#1201). Trams and every mode filed by vehicle; rail by its `block_id`.
5. **Merging into the month:** read the last timetable file. Days before the feed's first keep what they had: each such day's own timetable, from the feed released on it. Days from the feed's first on take the new feed's trips and runs. A trip that is the same in both, by id, sequence, profile and start, keeps one row with its masks joined. Days older than the archive's window drop out.
6. **Write:** the two files, their names from their crc. The network keeps its name when its contents did not change. Update `index.json`, then remove a file nothing names.

Expected cost: the parse is today's 16 s and 112 MB (the feed of 12-09); estimated 30–60 s in all. The packer's PR measures it.

## Reading it

- **`src/timetablePack.js`**, in the timetable worker: it fetches `index.json` and the two files, and keeps them by name in the browser's storage, as #1201 keeps the cuts. It inflates each section and decodes the columns into typed arrays. Then it gives the worker the same model as a GTFS zip read today: a day's trips (its calendar bits), their stops and times, and the day's runs from `runs`.
- **`tools/timetable_pack.py`** reads and writes the format for the tools and the tests.

**Tests:**
- GTFS → pack (PHP) → model (Python, JS) gives the same trips, stop times and runs as the GTFS read directly.
- A month of merged nights gives each past day the timetable of the feed released on it.
- The sizes and times above are checked again.

## Not decided here

- **Bus run numbers** against realtime: later (#1210). The runs section holds every mode from the start.
- **Graph edges instead of geometry:** where the city's graph covers a route (trams today, roads later), its edges may replace the segments. That would be a section of the network file, once the city's model reads it.
- **A player's GTFS zip into a pack in the page:** smaller in storage. Not needed while the GTFS reader stays.
