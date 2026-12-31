# The bus routes' stops read from the orthophoto: what is there, and how far it can be trusted (#1603)

Records for later, asked by the maintainer on 28 December 2026. **No build reads them, and none should before an independent blind re-read**.
Read from 28 December 2026 on, from IPR Praha's two flights of 7 and 8 April and 12 and 13 August 2026, by the method the trolleybus reading calibrated for its 145 stops
([trolleybus-reading-2026-12.md](trolleybus-reading-2026-12.md), #1543). Tool: `tools/trolleybus_reading.py --bus`. What each reader was told: [bus-stop-reading.md](bus-stop-reading.md).

Read on 28 and 29 December 2026. Every one of the 3,337 stop points has a record; the pack is in the store's hand-off folder ([the files](#the-files)).

## The set

Stop points of the pinned timetable (feed of 21 October 2026) in the tariff zones P, 0 and B, which lie in Prague, at which a line of route type 3 (bus) calls.

| | Stop points |
|---|---|
| with a bus | 3,469 |
| of them with a trolleybus too: read by #1543, not read again (`held` in the plan) | 132 |
| **left, each with one picture** | **3,337** |
| of them with a tram too (`tram`) | 114 |
| of them with substitute lines alone (`passing`) | 96 |

- #1543's estimate was 3,463 with a bus and 3,331 left: six fewer. That count's rule is not recorded; this one's is `timetable(kinds=("3",), zones=BUS_ZONES)`.
- **The tram's readings hold no stop.** They read the wire's supports (#1511), the junctions (#1505) and the track's styles. So the 114 stop points where a tram calls too are read here and marked `tram`.
- The 13 trolleybus stop points without a bus are #1543's as well.
- Every bus line counts: the city's, the regional ones that call in Prague, night lines, school lines and the substitute lines of the feed's weeks.
- **3,337 stop points are 2,773 places.** The feed has most of the others twice at the very same spot, once under a number with P at its end. From batch H050 on such a point is not read again: 395 stop points take the record of the
  point at their place (`same` names its picture). Before that, 91 such pairs were read from two frames without anyone knowing: a second reading of its own kind ([below](#two-readers)).

## What was read

| | Pictures | Stop points |
|---|---|---|
| a record of its own | 2,942 | 2,942 |
| ... read from a second picture (`again`) | 559 | |
| ... looked at again for works (`first`) | 139 | |
| the record of the point at its place (`same`) | | 395 |
| clear / partly hidden / unreadable | 2,029 / 875 / 38 | 2,329 / 965 / 43 |

| Of the 2,942 records | |
|---|---|
| how the bus stands | bay 1,317, running lane 1,284, road of its own 140, island 101, bus lane 54, not to be told 46 |
| shelter seen | at 1,515 (1,594 shelters); 4.1 m long in the middle, 80 % between 3.1 and 7.9 m |
| bay, taper to taper | 56 m in the middle (33 to 76 m); 703 of the 1,317 run on past the frame's edge |
| the stop's paint on the road | at 1,459; 25 m long in the middle |
| the post's place | at 2,505: 996 `high`, 930 `medium`, 579 `low` |
| a bus lane before or after | at 166; not to be told on one side or both at 241 |
| the flight gone by | April 2,729, August 213 |
| the two flights | the same 2,597; another stop by August (`yes`) 88; works in one of them (`works`) 72; one does not show it 185 |

**Which flight.** April, sharper and with bare trees, unless the stop itself differs: then August, the later one. That was the whole rule until the maintainer looked at Vychovatelna (picture 12900) on the street: there August shows works on
the platform and the post set aside for them, and all four calibration readers had taken that post. So every picture a reader had marked as changed, 139, was read anew (reader E, batches V) with the rule the brief now has: where one flight
shows works under way, go by the other and say `works`. Of the 139, 51 are `works` (35 go by April, 29 of which had gone by August; 16 by August, where April shows the works), 78 stay `yes`, 9 are `no` (the paint made anew in its place) and one cannot be told. E has the first reader's post
within 1.5 m at 108 of the 124 where both wrote one. The second pictures' reader had the new rule from the start.

**A second picture** for 559 stops, by what the first reader wrote: no stop told in the frame (264), nothing read that marks a stop (47), the stop runs past the frame's edge with no post read (92: these lie 30 m further along), the post read
lies over 25 m from the timetable's point (94), the point lies at the frame's edge or outside it (43), the post read is another stop point's on the same kerb (19). The title of a second picture says where the timetable has the point, and its
record stands for the first one's. Of the 559: 300 clear, 253 partly hidden, 6 unreadable; a post at 400 (186 of them `low`); no stop at 15.
Most of the 264 are stops that nothing but a post marks at a bare kerb, which the first brief did not count as a stop found.

**Frames.** A stop's frame lies along the timetable's shape. From picture 10470 on, 360 frames are moved across the street until the point lies no more than 10 m below the middle line: the first 272 records had shown stops cut by the frame where the point lay far to the side.

**The brief** changed five times, each time for something measured: what a pocket is (after the calibration's first round, 17 of 19); a doubtful post is written `low` and not left out (second round, 15 of 20 on a post written or none);
the second picture's section; `works`; how far the timetable's point may lie from the post (before the second pictures were read). Batches K, H and S had it as of commit 87e1bd82, without `works` and the last section; R and V had it as it stands.

## How far it can be trusted

### Two readers

Two readers of one model on the same picture: agreement, not proof. The 20 calibration stops (seed 1603 + 2) were read by two readers of each model; a random tenth of the others, drawn with the same seed after them, by a second reader of the first reader's model.

| | Calibration, the brief as used: Fable 5.2 twice / Opus 5.6 twice | The tenth with the calibration, 352 pictures |
|---|---|---|
| how the bus stands | 17 of 19 / 17 of 19 | 291 of 302 |
| a bay or not; an island or not | 18 of 19 / 17 of 19 | 296 of 302; 300 of 302 |
| the stop's paint seen or not | 20 of 20 / 19 of 20 | 343 of 347 |
| a shelter or none; as many | 20 and 20 of 20 / 20 and 20 of 20 | 341 and 338 of 347 |
| a shelter's length within 1 m | 11 of 11 / 10 of 10 | 181 of 184 (0.1 m in the middle, 0.3 m at 90 %) |
| a post written or none | 19 of 20 / 20 of 20 | 320 of 347 |
| the same post within 1.5 m, where both wrote one | 16 of 16 / 17 of 17 | 238 of 244 (0.1 m, 0.5 m) |
| a bus lane before / after | 18 of 18, 17 of 17 / 17 of 17 twice | 281 of 281 / 280 of 281 |
| the flight gone by | 20 of 20 / 20 of 20 | 335 of 347 |
| the two flights differ or not | 19 of 19 / 19 of 19 | 298 of 306 |
| a bay's four places along, 90 % | 2.5 m / 2.2 m | 2.5 m |

- **Between the models**, on the calibration: how the bus stands 16 to 18 of 19, the same post 14 or 15 of 16, shelters 19 or 20 of 20. On 24 stops of the tenth that Fable read first and Opus second: how the bus stands 21 of 22, the same post 16 of 18.
- **The calibration against my own look**, made before I opened any file: how the bus stands 16 to 18 of 18, shelters 19 or 20 of 20. The post: 8 and 9 of 14 for the Opus readers, under the limit of 80 %. A third Opus reader at high effort, given only
  enlarged pictures and the written rule, had the two readers' post at 12 of 14 (14 of 14 where a reader had said `medium` or `high`); my own look was the weak side, eleven of its fourteen posts being `low`. The comparison per stop is in the pull request.
- **What the 20 did not test**: islands and bus lanes. On the tenth both readers say island at 9, one says island and the other a road of its own at 2; both say bus lane at 3. Both have a bus lane before the stop or after it at 20 sides, one alone at 4.
- **Where two readers differ** on how the bus stands, of the 302 where both tell it: bay or lane (6); lane, island or a road of its own (5). At 12 more one finds no stop where the other reads a lane (10) or a bay (2).
- **Stop points at one place read from two frames** (91 pairs, before H050): how the bus stands 84 of 84, a shelter or none 82 of 84, the same post 67 of 68.
- **A low post is a guess.** Where the first reader wrote `low` the second has the same post at 38 of 53, another at 4, none at 11. For `medium` it is 100, 2 and 7; for `high` 100, none and 1.

### Against what the readers were not shown

- **The city's archive technical map** (30 June 2024) has 1,203 stop signs, few of them at bus stops. Where one lies within 8 m of a post read, the post is within 1.5 m of it at 89 of 96 `high`, 69 of 78 `medium` and 22 of 37 `low`.
- **Local OSM's shelter tag** on the stop's node: where it says yes a shelter is read at 1,106 of 1,355 pictures, where it says no none is read at 756 of 853. Shelters under crowns are missed, and the tag is not always right: neither side was looked into further.
- **Local OSM's bus lanes**: where a road with a bus lane's tag runs along the picture, a bus lane is read at 112 of 169. Of four misses looked at, two are a bay that OSM tags as a lane, one lies in deep shade, one is a real miss
  (11158: a broad dashed line alone marks the lane). **So a `no` for the bus lane is weak evidence.**
- **The timetable's stop point is no place for the post**: 5.7 m from the post read in the middle, 19 m at 90 %, over 10 m at 29 %, over 25 m at 126 posts even after the second pictures. On picture 15013 it lies 50 m behind the post of the only stop there.
- **The post stands at the front end of the stop's paint**: 0.4 m behind it in the middle, where both are read (1,027).

### A second reader for every record, a third where they differ (31 December 2026)

Read after the hand-over and the pin, on the maintainer's word of 31 December for the orthophoto readers; the pinned records are not changed by it. No new picture, no tile and no new field: the brief as it stands, the pictures as drawn.

- **Second reader** (D, Opus 5.6, medium effort; batches T): the 2,665 pictures whose record counts and that had no second reader: 2,410 in a random order (seed 1603 + 3); then the 114 whose record is E's; then the 141 with a bus lane's `yes`,
  once #1628's readers had saved their own look at the lane there. 2,665 pictures, 223 runs, 21.4 million tokens. With the tenth, **each of the 2,942 pictures whose record counts has a second reader**, and so has each of the 3,337 stop points.
- **Third reader** (F, Opus 5.6, high effort; batches U): the 319 pictures where the second reader differs from the record that counts in a word: how the bus stands (both telling it), how many shelters, the stop's paint seen or not,
  whether the flights differ (both telling it), a bus lane's `yes` against `no`. Not for the post alone: by the decision of 29 December a `low` post is not read again. 28 runs, 2.8 million tokens.

| The second reader against the record that counts | All 2,942 pictures | The tenth with the calibration, 352 |
|---|---|---|
| how the bus stands | 2,732 of 2,847 | 291 of 302 |
| a bay or not; an island or not | 2,771 and 2,829 of 2,847 | 296 and 300 of 302 |
| the stop's paint seen or not | 2,849 of 2,895 | 343 of 347 |
| a shelter or none; as many | 2,813 and 2,794 of 2,895 | 341 and 338 of 347 |
| a shelter's length within 1 m | 1,482 of 1,513 | 181 of 184 |
| a post written or none | 2,684 of 2,895 | 320 of 347 |
| the same post within 1.5 m, where both wrote one | 2,252 of 2,391 (0.1 m in the middle, 0.6 m at 90 %) | 238 of 244 |
| a bus lane before / after | 2,633 of 2,650 / 2,659 of 2,674 | 281 of 281 / 280 of 281 |
| the two flights differ or not | 2,602 of 2,682 | 298 of 306 |
| a bay's four places along, 90 % | 3.0 m | 2.5 m |
| unreadable to one or both | 47 | 5 |

- **The post by its sureness**: where the record says `high` the second reader has the same post at 991 of 996; `medium` 874 of 930 (another at 35, none at 21); `low` 387 of 577 (another at 101, none at 89). Where the record has no post, the second
  reader writes one at 99 of 392. So a `low` post is the same guess twice at two in three, as the tenth and the blind re-read had it.
- **Shelters**: where the record has none the second reader sees one at 40 of 1,380; where it has one the second sees none at 42 of 1,515.
- **A bus lane's `yes`** in the record: the second reader says `yes` too at 111 of 130 before the stop (`no` at 10, not to be told at 9) and at 87 of 107 after it (`no` 10, not to be told 10). A `no` in the record: `yes` at 7 of 2,615 and 5 of 2,651.
- **Works**: on the 114 pictures looked at again for works the second reader, who had the word `works` too, says `works` at 29 of E's 39 and sees no change at 19 of the 67 where E says the stop changed. A `no` for a change stays weak.

| A word in dispute, and whose the third reader has | Pictures | The record's | The second reader's | Neither's, or not to be told |
|---|---|---|---|---|
| how the bus stands | 115 | 54 | 57 | 4 |
| how many shelters | 101 | 45 | 52 | 4 |
| the stop's paint seen or not | 46 | 19 | 27 | 0 |
| whether the flights differ | 80 | 36 | 41 | 3 |
| a bus lane | 28 | 8 | 13 | 7 |
| all | 370 | 162 | 190 | 18 |

**Where two readers differ, neither is the better one.** The third reader, at higher effort, has the record's word at 162 of 370 and the second reader's at 190. So a word in dispute is doubtful whoever wrote it, and the record that counts is no
more than the one read first. What stands is agreement: how the bus stands is undisputed at 96 % of the pictures, a shelter or none at 97 %. A user who needs a disputed word has two against one in the readers' files; no rule that settles
them is written, and the records by place are as they were but for `read` (the letters of all who read the picture) and `agree`.

**The night's files**: `store/handoff/bus-stop-reading-laptop-2026-12-31a.json.gz`, 1,574,545 bytes, SHA-256 `41e82246075f892e8c0744701d9f322a52f45b77d9b7a4a5f4510c22e5baaf0d`: all 600 readers' files, the plan, the batches and the journal;
`--bus --same FILE` gets the same 3,337 records back from it, here and from the copy fetched back from the store. Not pinned and not registered: the pinned `raw/bus-stop-reading/` is the reading of 29 December, and the readings by place gathered from
this pack differ from it in `read` at 3,051 stop points and in `agree` at 3,014, and in nothing else. The night's readers: 251 runs, 24.1 million tokens, 2,984 picture readings in 35 minutes; no tile was asked for.

## What could not be read

- **38 pictures, 43 stop points**: under the roofs of Kačerov, Černý Most, Palmovka, Roztyly and Anděl; under road and railway bridges (Florenc, Na Hůrce, Peluněk, Záběhlice, Lihovar, Odra); in the deep shade of tall houses in both flights
  (Bořislavka, Bílá labuť, Jiřího z Poděbrad, Ohrada, Ortenovo náměstí, Osadní, Štěpánská, Zelená liška, Želivského and others); under crowns (Dvorce, Moravanská, Nemocnice Bohnice, Pod Nouzovem, Lánská).
- **Nine more have no stop** though the picture is clear: the timetable's point lies at no road's edge (a meadow at Drazdecká, a park at Kobyliská střelnice, a wood at Vozovna Kobylisy, a roof at Terminál 2, the middle of a junction at Sarajevská).
- **The post at 437 pictures** (485 stop points), 391 of them with a stop told; and 579 more are `low`.
- **A bus lane** on one side or both at 241, mostly where the frame ends in a junction or under crowns.
- **Whether the stop changed** at 185: one of the flights does not show it.
- **Where a bay ends** at 703 of 1,317: it runs on past the frame, and its record ends at 0 or 84.
- Nothing was asked about platforms' height, tactile strips' kind, timetables' cases, benches or bins.

## What a later user must know

1. **A stop marked `works` may look different today.** Its record is the flight without the works: the last whole state seen (44 stops, April) or the first after them (28, August). At 12170, 12238, 12239 and 10953 August shows only the bare pad of a shelter taken away; the record keeps April's shelter.
2. **`low` posts are guesses**: six in ten hold against the archive map, and a second reader has the same one at seven in ten. `medium` and `high` hold at nine in ten against the archive map.
3. **Do not move a post to the timetable's point, nor the other way.** Each stop point has a post of its own, also where two share a kerb (Přední Kopanina: one for getting off in the middle, one for boarding at the end, as the maintainer saw on the street). 142 stop points share a kerb so.
4. **A `no` for the bus lane, and an empty `shelters`, are weak.** A `yes` and a shelter read are strong.
5. **Two models read.** Fable 5.2 has 352 stop points (reader A: the first 468 pictures, less those read again), Opus 5.6 the other 2,985 (C, and E for the stops looked at again for works). Each record says its `reader` and `model`; each run's model, effort and tokens are in the journal.
6. **The second picture's record replaces the first one's**, and the stop looked at again for works has E's record; the first readers' files are all in the pack, and `read` and `agree` on a record say who else read the picture and how they agree.
7. **The shadows' way** is drawn beside a picture only within 2 km of a pole whose shadow #1543 measured; elsewhere the picture says that it is not measured, and the reader went by the lamp posts.

## Before any use: a blind re-read

An independent session, on a machine with the tiles or the right to fetch them:

```
python -P -E tools/trolleybus_reading.py --bus --unpack bus-stop-reading-laptop-2026-12-29a.json.gz --blind   # the plan and the draws, no reading
python -P -E tools/trolleybus_reading.py --bus --sample SEED            # a seed of its own, chosen before it looks at anything
python -P -E tools/trolleybus_reading.py --bus --tiles --fetch --only …   # the numbers it printed
python -P -E tools/trolleybus_reading.py --bus --pictures --only …
```

The sample is 100 stops that neither the calibration nor the second reader had, each by the picture whose record counts: the second one where a stop has one (about a quarter of a sample), and no stop point that takes another's record. Its readers get
[bus-stop-reading.md](bus-stop-reading.md) and nothing else. Read them, save the reading with its hash, and only then unpack without `--blind` and compare (`--agree`). The blind unpack still holds `again.json` and the plan's `why`, which say why a
stop has a second picture (for instance that its first reader found no stop): the session that draws the sample should not open them, and its readers never see them.
A check of the post that does not rest on the photo at all would be better still: the maintainer's two looks on the street settled more than three readers had.

## The files

`store/handoff/bus-stop-reading-laptop-2026-12-29a.json.gz`, 1,270,466 bytes, SHA-256 `9c9bbd6f7a4fffe1455478be259d42fd30b157307650ab18c6e5861b296bc916`: all 349 readers' files (the calibration's first two rounds and my own look under `calibration/`),
the plan, the draws, the batches, the journal and the readings by place. `--bus --same FILE` unpacks it into an empty folder and gets the same 3,337 records back; it did so here and again on the copy fetched back from the store.
`--bus --unpack`, then `--bus --gather`, make on another machine:

- `raw/bus-stop-reading/readings.json.gz`, city frame, m; `stops`: `stop` (the timetable's number), `name`, `code`, `lines`, `picture`, `heading`, `point` (the timetable's), `q`, `why`, `stand`, `bay` (four places and how sure), `kerb`, `paint`, `shelters` (the roof's four corners), `sign`, `buslane`, `by`, `changed`, `note`, `reader`, `model`, and where they apply `again`, `same`, `first`, `read`, `agree`, `tram`, `passing`.
- Not registered in `tools/sources.py` and not in the data snapshot: that waits for the maintainer's word and the blind re-read.

Orthophoto: IPR Praha, CC BY 4.0. 8,953 tiles asked for, 6.44 GB, one request at a time under the cache's lock, from 28 December 20:22 to 29 December 01:39; no refusal. They stay in the machine's cache.

| | #1544's estimate | Used |
|---|---|---|
| tiles | about 8,000, 6 GB | 8,953, 6.44 GB |
| readers' tokens | about 26 million (6,800 a stop) | 36.1 million in 347 runs (10,800 a stop point), and 0.3 million for the blind look at the calibration's posts |

Where the tokens went: the first reading 25.6 million (244 batches of 12, about 100,000 a batch with Opus 5.6 at medium effort and 130,000 with Fable 5.2), the second reader's tenth 2.9, the second pictures 4.8, the stops looked at again for works 1.2,
the calibration's three rounds and its Opus readers 1.6. A run's tokens are counted as the harness reports them: its last context and answer.
