# Departure boards read from the orthophoto (#1572)

Read on 31 December 2026 to find out which tram platforms have a PID departure board and where on the platform it stands, by its shadow from above (the maintainer's idea).
First a blind trial on 60 platforms, then all the others. Tool: `tools/board_reading.py`. What each reader was told: [board-reading.md](board-reading.md). No build reads the readings themselves: the 96 places taken from them are facts in `data/truth.json` (see "What the maintainer settled").

# The whole city

**96 platforms have a board: 20 of the 28 known and 76 that the game did not draw.** 379 show none, and 149 cannot be told from the photos. 10 more have no ends in the data and could not be framed.

## How it was read

- 624 of the 634 platforms on both flights: the trial's 60, and 564 more in 1,128 pictures. Each of the 564 had one reader a flight, and neither knew of the other (114 batches, 12.4 million tokens).
- Where the two differed (124 platforms) both pictures went to readers who had not seen them (26 batches, 3.0 million tokens). All readers were Opus 5.6 at high effort. All 140 files pass the check.
- The 33 tiles that were missing came from IPR Praha on the maintainer's word of 31 December 2026: 21.6 MB, none refused. They are in the machine's cache, not pinned.
- Afterwards every board found was looked at again on April's and August's photo side by side, with the readings known. That look is kept apart from the readings (`look.json`).

## What the readings are worth

| First pass, 564 platforms | |
|---|---|
| none on both flights | 303 |
| a board on both, at one place | 43 |
| not to be told on both | 94 |
| read again: one of the two could not tell | 106 |
| read again: a board on one flight and none on the other | 17 |
| read again: a board on both, at two places | 1 (Sídliště Libuš C, which has two boards 18.8 m apart) |

- Of the 33 boards seen by only one of the first two readers, or at two places, 29 were read again at the same place. Over the whole city the readings of one board lie 0.2 m apart in the middle, 1.2 m at most.
- **False finds**: of the 83 platforms outside the 28 with two readings at one place, 75 hold on the later look, 2 are something else (Depo Hostivař A a lamp, Geologická E a lattice mast's shadow) and 6 stay doubtful.
  Six of these eight were seen on one flight only. **So a board seen on one flight alone needs the later look, however well two readers of that photo agree.**
- **Missed boards**: 20 of the 28 known were found. Of the eight others six are hidden, and two show no board on either day (see the trial below).
- **OSM contradicts at 13 platforms**: it has a display where the photos show no board. Eight disputed platforms were looked at whole: seven show no such mast, and Hodkovičky A was a building site in August and is now among those not to be told.
  A display under a shelter's roof or on a wall cannot be seen from above. So `none` means **no board on a mast of its own on that day**, not that the platform has no display.
  Nádraží Vysočany H is one of the 13, and has e-paper displays on the stop's sign and no board (the maintainer, 31 December 2026). **That is another kind of thing, not a PID board**, and may be what OSM's tag means at the other 12 too. Not checked there.

## What was found

- **76 new**: 51 on both flights, 21 in August alone, 4 in April alone (Florenc A and Divadlo Gong A, where the later look finds it in August too; Karlínské náměstí A and Strossmayerovo náměstí C, whose place a roof and a shadow hide in August).
  Malostranská A and B are among them, as are both platforms at Ciolkovského, Sídliště Na Dědině, Divoká Šárka, Vlastina, Karlovy lázně, Hradčanská, Pražský hrad and Veletržní palác.
- **14 were put up between April and August 2026**, as far as the photos can say: at 13 two readers called April's platform bare, at Strossmayerovo náměstí B one did. More will have followed since.
- Three have another form, a panel held out from the mast on two bars: Holyně A, Slivenec A, Náměstí Olgy Scheinpflugové A. The game's model has the panel at the mast.

## Where the masts stand

Against `board_place`, 95 masts (for Libuš C the rule finds no room): 4.1 m apart in the middle and 31.4 m at most, within 3 m along the platform at 30.
They stand 3 to 38 m behind the stop's post, 12 m in the middle, and 0.5 m further from the track than the rule. The trial's answer holds: no distance from the post fits, only a place read.

## What OSM and the timetable say

| | Platforms in the city | Of 96 with a board | Of 379 without | Of 149 not to be told |
|---|---|---|---|---|
| OSM says there is a live display | 61 | 34 | 13 | 14 |
| OSM says there is none | 68 | 5 | 49 | 14 |
| a metro within 150 m | 58 | 14 | 26 | 18 |
| 300 tram departures a day or more | 332 | 57 | 183 | 92 |
| 500 or more | 118 | 32 | 52 | 34 |
| 600 or more | 45 | 20 | 11 | 14 |

OSM has 34 of the 96 boards, and where the photos can answer its yes is right at 34 of 47. The trial's "never against the photos" came of its small number. How busy a stop is does not tell.

## What is left

- **149 not to be told**: 6 of the 28, and 143 others. Worth asking about are **20**: the 11 where the later look stayed in doubt or found a building site, and 9 others where OSM names a display.
## What the maintainer settled

On 31 December 2026: "Platform H doesn't have the pid style departure board, only e-paper stop sign displays. 1 - Replace the 28 estimates with read positions where available."

- **Nádraží Vysočany H** left `pidBoards` for `pidBoardsAbsent`, which keeps the observation of 17 January 2025 as the value overridden. The counts on this page still say 28 known, as they were when it was read.
- **20 boards stand where they were read** (`at`), by `tools/tile_platforms.py` `board_read`. They move 3.9 m in the middle, from 0.3 m (Kobylisy B) to 17.9 m (Želivského C). The other 7 keep their estimate.
- **The 76 new ones are in `pidBoards`** at their places, each citing its flights: "add the 76 boards, list the doubtful ones." (the maintainer, the same day). With them 103 platforms have a board, 96 at the place read.
- Sídliště Libuš C has two boards and the data holds one a platform. August's is `at`, the one drawn. April's, 18.8 m from it, is kept beside it as `also`, which nothing draws yet.
- Seven of the 20 have their foot at or past the far edge of the band the platform is drawn with, at most by 3.6 m (Nádraží Vysočany I): the real sidewalk is wider. So have 20 of the 76. The build accepts that, and refuses one in the trams' way or past the platform's end.

## The doubtful six

Two readers named a place and the later look could not confirm it. None is in `pidBoards`. The pictures are in the PR.

| Platform | Its stop | Place read | Why in doubt |
|---|---|---|---|
| Arbesovo náměstí A | `U4Z1P` | -1390.43, -1083.91 | April: a line and a shadow 5 m long, longer than a board's. August: hidden by an umbrella |
| Nuselská radnice A | `U503Z1P` | 1107.96, -2905.36 | only the head of a shadow outside the building's shade |
| Olšanská B | `U586Z2P` | 3052.25, -861.56 | a shadow with a small round head, and no line from above |
| Radlická C | `U957Z3P` | -2698.64, -2830.05 | April: a dark slab beside a glass roof. August: a person there |
| Vinohradská vodárna B | `U851Z2P` | 1845.57, -1609.31 | April: a short line at a shade's edge. August: a tree's crown |
| Vychovatelna B | `U870Z2P` | 3519.10, 3089.81 | a pale panel turned about 30 degrees from the track: a panel, but not like the others |

## Files

`reports/board-reading/` of the branch's worktree: `plan.json`, `batches.json`, `pictures/` and `read/` of the trial, the same in `rest/`, then `look.json`, `boards.json` (every platform's answer) and `proposal.json`.
All but the pictures in one file, to be pinned if they become a source: `board-reading-laptop-2026-12-31c.json.gz`, 139,212 bytes, sha256 `1e0fc3da72f5958a1f9c0b64b63aa314ec6e862fec8585135564d26c6ba33f9c`.

# The trial

**Two blind readers found 20 of the 28 known boards, each at one place on both flights.**

## What was read in the trial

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

## Where the trial's masts stand

| The 20 known boards that were read, against `tools/tile_platforms.py` `board_place` | |
|---|---|
| behind the stop's post, read | 3 to 26 m, 13 m in the middle (the rule: 7, 8, or 15 and more behind a shelter) |
| along the platform, read against the rule | 3.8 m apart in the middle, within 3 m at 6 of 20 |
| the two places | 3.9 m apart in the middle, 17.9 m at most (Želivského C) |
| across | 0.5 m further from the track than the rule |

The same mast read on the two flights is 0.2 m apart in the middle and 1.1 m at most, at 22 platforms. No rule by distance from the post fits: the masts have no common setback.
At Královský letohrádek B the mast was read 14.4 m behind the post, and the rule has it at 15: that board stands in the game where it stands in the street.
`--compare` prints each platform.

## What OSM and the timetable say of the trial's 60

| | Platforms in the city | Of the 28 | Of the 11 others read | Of the 21 others not read |
|---|---|---|---|---|
| OSM says there is a live display | 61 | 13 | 5 | 0 |
| OSM says there is none | 68 | 1 (Lazarská B) | 0 | 0 |
| a metro within 150 m | 58 | 7 | 5 | 2 |
| 300 tram departures a day or more | 332 | 20 | 10 | 14 |
| 500 or more | 118 | 13 | 8 | 9 |

- **OSM's yes is good and incomplete**: it is never against the photos here, and it has 18 of the 39 boards. Objects are matched to platforms by OSM's own `ref:PID`, else by place within 8 m of the platform's track (`--sources`).
- **How busy a stop is does not tell it**: at 500 departures a day the rule names 118 platforms, misses 18 of the 39 boards and takes in 9 where no board was read. Sídliště Libuš D has a board with 122 departures a day.

## What was not tested

- No platform is known to have no board, so false finds are known only from the later look at the photos, not from the street.
- The masts' places were not held against a measurement on the ground.
- Older amber displays, and boards on a wall or under a shelter's roof, look different and were not described to the readers.
