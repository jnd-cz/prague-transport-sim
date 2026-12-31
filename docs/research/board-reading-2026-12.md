# Departure boards read from the orthophoto: a blind trial (#1572)

Read on 31 December 2026 to find out whether the PID departure boards on tram platforms can be told from above, by their shadow (the maintainer's idea).
**They can.** Tool: `tools/board_reading.py`. What each reader was told: [board-reading.md](board-reading.md). No build reads any of this.

## What was read

- **60 platforms**: the 28 of `data/truth.json` `pidBoards`, and 32 others: 14 opposite one of the 28, 9 large ones (both of Malostranská among them) and 9 with one or two lines.
  Nobody has said of any of the 32 that it has no board: they are unknown, not negatives.
- **Two flights of IPR Praha**: 7 and 8 April 2026 (7 cm a pixel, trees bare) and 12 and 13 August 2026 (10 cm a pixel, trees in leaf). Both are drawn from tiles asked at 5 cm.
- **Two readers**, both Opus 5.6 at high effort, 12 batches of 10 pictures each: 240 records, 2.59 million tokens, 1 to 2 minutes a batch.
  A platform's April and August had unrelated numbers and were never in one batch. A reader was not told the stop, nor that a board is known there, nor how many to expect.
- Beside each picture the shadow a board casts there on that day is drawn at the photo's scale, from the board's size and the sun (`board_shadow`).
  The way shadows fall comes from the surveyed poles (`tools/support_reading.py --sun`). A board's shadow is 3.1 to 3.6 m long in April and 2.3 to 3.0 m in August.

The brief's description of a board from above was written after looking at two of the 28, Palackého náměstí I and Vodičkova B. Those two are in the counts below.

## What a board looks like from above

A thin dark line 1.2 to 1.5 m long, square to the track, which is the panel seen from its edge. The mast is under the end away from the track.
Its shadow leaves from that end and carries the panel's shadow at its far end, a slab 0.7 m deep: an L or a flag. Lamps, stop posts, people and signals have none.

## How many were found

| | The 28 known | The 32 others |
|---|---|---|
| found by reader A / by reader B on some flight | 19 / 20 | 11 / 11 |
| found by either | 20 | 11 |
| found on April / on August | 14 / 20 | 8 / 11 |
| found on both flights | 14 | 8 |

- **Two readers, one flight** (120 pictures): both saw a board at 51 and had it at the same place, within 1.5 m, at all 51. Nowhere did one see a board where the other said there was none. One saw a board where the other could not tell at 2.
  Both readers are one model, so this is agreement and not proof.
- **One reader, two flights** (120 pairs): a board on both at 43, at the same place at all 43. The photo, the shadow's way and the picture's number all differ between the two, so this is the stronger evidence.
- **A board on one flight and none on the other**: 7 pairs at 4 platforms, always none in April and a board in August: Královský letohrádek B, Nádraží Libeň A, Strossmayerovo náměstí B, Malostranská B.
  April shows bare paving at all four spots (looked at side by side). **These boards were put up between April and August 2026.**

### The eight known ones that were not found

| Platform | Why |
|---|---|
| Lazarská B, Muzeum B, Náměstí Republiky A | a building's shade or roof over the whole platform on both flights |
| Hlavní nádraží B, Královský letohrádek A | trees over the platform |
| Muzeum A | deep shade in April, works and containers on the platform in August |
| Kobylisy A | seen whole and in the sun on both flights, no board. The maintainer saw it on 27 November 2026, after both |
| Nádraží Vysočany H | seen nearly whole on both flights, no board. The maintainer saw it on 17 January 2025 |

So shade and trees hide a board, and the readers then said that they could not tell. **A `none` holds for the day of the flight only**: boards are still being put up.
A `none` in partial shade is weaker: Muzeum A in August and Královský letohrádek A in April were called `none` once a part of the platform was hidden.

### The eleven others with a board

Seen on both flights: Anděl C, Jindřišská A, Malostranská A, Moráň F, Náměstí Republiky B, Palackého náměstí J, Sídliště Libuš D, Vodičkova A.
Seen in August alone: Hradčanská A, Malostranská B, Masarykovo nádraží C. The first and the last lay in shade or were not to be told in April.
Both of Malostranská have one. The maintainer looked for them there in the game, and the data has none.

## Where the masts stand

| The 20 known boards that were read, against `tools/tile_platforms.py` `board_place` | |
|---|---|
| behind the stop's post, read | 3 to 26 m, 13 m in the middle (the rule: 7, 8, or 15 and more behind a shelter) |
| along the platform, read against the rule | 3.8 m apart in the middle, within 3 m at 6 of 20 |
| the two places | 3.9 m apart in the middle, 17.9 m at most (Želivského C) |
| across | 0.5 m further from the track than the rule |

The same mast read on the two flights is 0.2 m apart in the middle and 1.1 m at most, at 22 platforms. No rule by distance from the post fits: the masts have no common setback.
At Královský letohrádek B the mast was read 14.4 m behind the post, and the rule has it at 15: that board stands in the game where it stands in the street.
`--compare` prints each platform.

## What OSM and the timetable say

| | Platforms in the city | Of the 28 | Of the 11 others read | Of the 21 others not read |
|---|---|---|---|---|
| OSM says there is a live display | 61 | 13 | 5 | 0 |
| OSM says there is none | 68 | 1 (Lazarská B) | 0 | 0 |
| a metro within 150 m | 58 | 7 | 5 | 2 |
| 300 tram departures a day or more | 332 | 20 | 10 | 14 |
| 500 or more | 118 | 13 | 8 | 9 |

- **OSM's yes is good and incomplete**: it is never against the photos here, and it has 18 of the 39 boards. Objects are matched to platforms by OSM's own `ref:PID`, else by place within 8 m of the platform's track (`--sources`).
- **How busy a stop is does not tell it**: at 500 departures a day the rule names 118 platforms, misses 18 of the 39 boards and takes in 9 where no board was read. Sídliště Libuš D has a board with 122 departures a day.

## What the whole city would take

- 634 platforms, of which 10 have no ends in the data and cannot be framed yet, and 60 are read. **564 are left: 1,128 pictures, 113 batches a reader.**
- One reader on each flight costs about 12 million tokens at the trial's 108,000 a batch. A second reader adds little where both flights show the board at one place.
  It is worth its cost where the flights differ, where a board was seen on one alone and where the first could not tell.
- Tiles: April needs 781, 756 are pinned, 2 are nowhere on the machine. August needs 781, none is pinned, 31 are not on the machine. The 33 are about 22 MB and lie under 34 platforms.
- About one platform in six was not to be told on either flight (10 of the 60). Those are the ones to ask about on cards.

## What was not tested

- No platform is known to have no board, so how often a board is seen where none stands was not measured. Agreement of the two flights is what speaks against it.
- The masts' places were not held against a measurement on the ground.
- Older amber displays, and boards on a wall or under a shelter's roof, look different and were not described to the readers.

## Files

`reports/board-reading/` of the branch's worktree: `plan.json`, `batches.json`, `pictures/`, `read/` (each reader's 12 files as written).
All answers with the plan in one file, to be pinned later if they become a source: `board-reading-laptop-2026-12-31a.json.gz`, 18,647 bytes, sha256 `2fecd749602e06847618c30497292346f6ff574109e043d865514e411bd3f2a5`.
