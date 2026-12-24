# Reading the tram junctions from orthophotos (#1505), December 2026

What was read, how far two readers agree, what the survey's own check of the car paths says, and what a picture from above
cannot tell. The readers' instructions: [junction-reading.md](junction-reading.md). The tools:
`tools/junction_reading.py` (set, pictures, records, agreement) and `tools/junction_paths.py` (the check, the way round a
kerb, the arrows brought to the lanes).

## The set

A junction is a junction area of the lanes' build (`tools/junction_areas.py`) that is no fork and no driveway's node, lies on the
ground and has a path a car drives. Its distance is the one from its hull to the nearest track of a timetabled route.

| m from a route's track | 0 | 5 | 10 | **15** | 20 | 30 | 45 | 60 |
|---|---|---|---|---|---|---|---|---|
| junctions | 807 | 892 | 947 | **1,010** | 1,074 | 1,201 | 1,422 | 1,708 |
| of them with three arms or more of streets | 647 | 711 | 728 | **749** | 764 | 806 | 903 | 1,061 |

15 m: up to there the count of street junctions levels off (the junctions the tram street itself has); past it the
parallel streets come in. 1,010 junctions with 7,648 paths.

## Two readers, twice

Round 1: 30 junctions (12 named awkward ones, 18 drawn by seed 1505). Round 2: 12 others (seed 1506) after the pictures and the
instructions were mended. Every junction by two readers who did not see each other's record.

| field | round 1 | round 2 |
|---|---|---|
| lanes in, an arm | 102 of 107 | 40 of 42 |
| lanes out | 96 of 107 | 40 of 42 |
| every lane's middle within 0.5 m, an arm and way | 153 of 214 | 75 of 84 |
| arrows (one a reader could not see is no difference) | 102 of 107 | 39 of 42 |
| which way is allowed | 312 of 318 | 107 of 110 |
| from which lanes | 212 of 222 | 67 of 71 |
| a left turn has its own lane | 67 of 68 | 18 of 18 |
| stop line there | 103 of 107 | 42 of 42 |
| signal seen | 96 of 107 | 42 of 42 |
| path of the build right | 266 of 289 | 82 of 87 |

**What these numbers are not.** Both readers are the same model and look at the same picture: they agree on a wrong reading as
readily as on a right one. The score is the second reader's agreement, not the street's. In round 1, 50 of the 60 readings were saved only
after the build's picture had been opened, so they also lean the same way; since then the first part is saved and checked before the build is
opened, and the order is looked up in the readers' tool calls. Round 2's junctions are smaller ones.

**What was mended after round 1.** I looked at the arms the two differed on (64 B and C, 108 A and B, 270 A, 447 C, 76 D): the whole
junction's picture has 13 to 20 px a metre, where a worn arrow or a BUS is not legible; at 22 px a metre and turned to the driver's view the lanes of
these arms are plain. Each arm has had such a close-up since. A one-way road without paint is one lane; a lane whose way is not
seen is "?"; a path that cannot be judged is "?".

**What a picture from above does not tell**: a one-way street with no arrow and no moving car (OSM's `oneway` stands); which arrow lies under a queue;
whether a signal is there where no mast or shadow shows (0 is "not seen"); a lowered kerb from a high one; the hours of a bus lane; signs.

## The paths held to the survey

`tools/junction_paths.py` `check`, in the lanes' build itself (`junction paths held to the survey`, per line and with places). On the junctions of
the tram network:

| | paths | over an obstacle | of a shape no car drives |
|---|---|---|---|
| main | 7,384 | 1,189 | 441 |
| #1497's division | 7,420 | 1,144 | 442 |

It was settled against the readers' verdicts of round 1 (289 paths). First it was wrong in: a car's side at 0.9 m from the middle (a car passing close by a kerb: now
0.65 m, half a cell of the 0.5 m surface less), paths with one lane on another level (now judged), paths that begin on a sidewalk (now judged), the sidewalk before a
bridge (now judged), a stop raised in the roadway (no obstacle), an S between two ends that lie aside of each other (now only past what the offset asks).
Then: 36 paths both fault, 14 the check alone, 5 the reader alone, 234 neither.

On round 2's junctions, which had no part in this, 89 paths: 14 both, the check alone 1, the reader alone 5 (C) and 4 (D).

- **The check right, the reader not** (11 of the 14; I looked at 9 of them on close-ups): a wheel over the kerb in a street's shade or under crowns, a refuge's
  edge. A reader sees half a metre at best.
- **The reader could not judge** (3): 597, where the survey's sidewalk runs on across a side street's mouth. Cars do cross such a sidewalk: the check counts
  them as faults, which they are not. Not mended: the surface does not tell it from a corner.
- **The reader right, the check blind** (4 of the 5; the fifth, 37 path 17, the readers differ on): 199 paths 3 and 12, corners rebuilt since the survey; 64 paths 1 and 12, a
  grassed track bed crossed where no crossing is. The same on round 2's 227 paths 3 and 8. The surface's road cells hold the tram's areas too, and the
  survey's areas of class `tram` hold the paved crossings with the grass (433 of the set's 7,541 paths run over one; of the 34 such read, both readers fault 11 and find
  the crossings at 108 and 230 right): only the reading tells them apart.

On the 48 largest street junctions (one reader, 951 paths): obstacle both 216, the check alone 51, the reader alone 47, neither 637; shape both 19, the
check alone 97, the reader alone 11. I looked at nine of each kind of difference on close-ups:

- **The reader alone, an obstacle** (nine): the reader is right in all nine. Two run over the grassed head of a track's bed (34 path 5, 36 path 15), three end on a lane that
  lies by the kerb (19 path 11, 30 path 14, 32 path 6: the check counts these as the lane's end, not the path's), two pass a refuge's nose with the car's side (1 path 15,
  29 path 10), one goes straight over a green of which the survey says nothing (62 path 6, more than 0.6 of it over neither road nor sidewalk: taken as
  not surveyed), and at 38 path 21 the survey's own area holds a paved corner as road.
- **The check alone, a shape** (nine): the kinks at 42 path 20 and 29 path 5 are drawn too tight at an end; three of the six s-bends (2 path 17, 9 path 2, 22 path 2) follow a road that itself bends one way and
  then the other, so the s-bend count holds bends that are right. It is a list to look at, not faults to bring to nothing.

**Tried and left out**: the survey's kerb lines (`city.zps.json`) beside its areas, for the corners the areas miss. Of the paths the check clears, those crossing two or more kerb
lines were right 96 times and wrong 21: the lines also run across side streets' mouths and along lowered crossings.

What the reader finds wrong in the build's 992 paths there: 421 right, 41 not to be judged; a lane it should not start or end on 147, an island 145, a way paint or a kerb
does not allow 106, the oncoming lane 93, a corner 75, a kerb 70, the tracks' bed 70, the shape 31. **So on the largest junctions more than half the paths have something wrong, and more of it is
which lane a path joins than its shape.**

## All 1,010 junctions

Read in the night of 24 December 2026: 90 junctions between 00:24 and 01:12 (the two calibrations and the 48 largest), the other 920 from 03:14 to 03:49, in 35 minutes by 105 readers' runs, up to 58 at once, nine to twelve junctions a run.
An independent check found the late runs no worse than the first (below). 1,001 junctions can be used, nine cannot (road works, a bridge over them, a
car park: 89, 117, 318, 406, 690, 703, 926, 994, 1006). 179 are clear, 822 partly (some of it in shade or under crowns). Of 3,551 arms 1,505 are clear, 1,970 partly, 76 cannot be read. Every
record is held to the rules, and in every reader's tool calls the first part was saved before the build's picture was opened.

**What a reader takes back.** The first part stays as it was read, so a reader who sees by the survey's kerbs in the build's picture that it was wrong can only say so. 38 junctions have such a statement (48 arms, 13 ways):
nothing is built from those (`withdrawn`). For 23 of them the field was filled afterwards from what the reader's note says.

**The random tenth.** 97 junctions outside the two calibrations, drawn by seed (1507, `draws.json`), read by a second reader too:

| field | agree | |
|---|---|---|
| lanes in, an arm | 299 of 321 | 93 % |
| lanes out | 302 of 321 | 94 % |
| every lane's middle within 0.5 m, an arm and way | 526 of 642 | 82 % |
| arrows | 293 of 321 | 91 % |
| which way is allowed | 779 of 862 | 90 % |
| from which lanes | 520 of 537 | 97 % |
| a left turn has its own lane | 153 of 157 | 97 % |
| stop line there | 319 of 321 | 99 % |
| signal seen | 312 of 321 | 97 % |
| zebra | 318 of 321 | 99 % |
| path of the build right | 635 of 667 | 95 % |
| path over an obstacle | 650 of 667 | 97 % |
| path of an unnatural shape | 659 of 667 | 99 % |

The same caveat as above: two readings by one model.

**A solid line closes nothing.** A way a reader calls closed by an arrow or a kerb is not driven; one closed by a solid line was at first treated the same. Of the statements the second reader could bear out, those that close a way the
build drives: arrow 10 confirmed, 2 contradicted, 1 not spoken of; island 14, 0, 5; line 0, 1, 2 (each reader's statements held to the other's, so a pair counts twice). Shining rails and lines broken in the shade are read as solid ones: four of the 34 such
lines were taken back by their own reader. So the line is out of the rule (`CLOSED_BY`), and 55 such statements stay in the records.

**An arrow closes only what the arrows read bear out** (`arrows_close`): one read on every car lane in of the arm, and none that leads that way by the arms' directions. 93 of the 116 ways given as closed by an arrow held; 23 did not: in 19 a lane's arrow
is hidden or was not there (806 B→C, given for a solid line, and 47 C→D and C→E, a queue on the third lane, among them), in 4 an arrow leads that way (1 J→B, 460 A→B, 461 A→B, 475 A→C).

Those 22 arms were then read again by five readers who were not told the first answer, on pictures twice as large and with the summer flight beside the April one, where other cars stand (`again` in the records). An arrow then seen on every lane and none leading there closes the way after all:

- **closed, 12**: 17 B→D, 18 F→A, 28 D→C, 47 C→D and C→E (the hidden lane turns right), 108 B→C, 125 B→C, 183 A→B, 206 E→B, 333 A→B, 369 C→A, 630 A→B;
- **open, 11**: the second reader has 33 D→C and 316 C→D open and leaves 460 A→B, 461 A→B and 475 A→C undecided; has 1 J→B and 806 B→C closed by an island, not by an arrow (for 806 its note says that no sign or line shows it); has 67 A→B, 183 B→C, 200 C→D and 304 B→C closed, but one lane has no arrow it could read.

Those 11 were then read by a third reader, alone and on both flights. Closed, 6: 67 A→B, 183 B→C, 200 C→D, 304 B→C, and by an island 1 J→B and 806 B→C. Open, 2: 33 D→C (a slip road) and 316 C→D (the arrow has left in it). Left to OSM, 3: 460 A→B,
461 A→B and 475 A→C. So of the 116, 111 close their way. (With the arms read again, below, the readings hold 110 such statements, and 106 close their way.)

Before that third look, by street edges 201 ways are closed, 219 before the rule; the build drives 99 of them, 103 before. The reader asked about 645 C sees no BUS on its outgoing track: that lane counts as a guess.

**Lanes made out by guess are not handed on.** Of the 7,344 lanes read, 1,437 have no paint, kerb, rails or car to go by, mostly on streets without paint; 656 of the 3,419 arms read have no other. `read_mouths` gives the street division only lanes that were seen, and says with each street end how many more were guessed:
2,918 street ends instead of 3,627 (244 instead of 302 on the first 60 junctions), 194 of them with a guessed lane left out. The arms whose ruler lies under a bridge (1 D, 5 E, 62 A, 101 E, 164 B, 199 C, 453 C) hand on nothing; 640 A has one lane its reader saw a car in.

(These are the counts of the first reading; "The arms read again" below has those of now.)

**Tracks are the network's to say, not the reader's** (`tracks_at`): gathering notes where the tracks cross each arm's ruler. They cross 1,555 arms. At 126 a track runs inside a lane read as a plain car lane (67 B and C among them): those lanes are handed on as lanes on the rails. The readers' other words
for a tracks' bed (a BUS lane, hatching, a median) are no contradiction. At 21 arms a reader saw tracks where the network has none: 28 E, 31 A, 93 D, 181 E, 206 A, 259 D, 303 D, 311 A, 351 D, 464 B, 608 A, 610 A, 635 D, 667 A and B, 815 C, 859 B, 881 B and C, 940 B, 961 B. Nothing built uses those.

**The independent check** ([on the pull request](https://github.com/jnd-cz/prague-transport-sim/pull/1507#issuecomment-8019012610)): another session of the same model read 24 of the 1,001 again without seeing the records. Lanes in agreed at 25 of 32 arms of the first 60 junctions and 52 of 56 of the later ones; of nine differences a second look settled, seven went for the record.

**The build's 7,648 paths as the readers judge them**: 4,339 right, 446 not to be judged, 2,863 (37 %) with something wrong: a lane it should not start or end on 1,341, an island 543, a way not allowed 509, a kerb 362, the tracks' bed 324, a corner 269,
the oncoming lane 238, a shape 135, a platform 27. 107 ways have no path at all.

**The survey's check against them**: an obstacle both 753, the reader alone 306, the check alone 330, neither 5,724; a shape both 92, the reader alone 39, the check alone 326.

## What the readings change in the build

The city's lanes built with all the readings on #1497's division (24 December, 14:12, with the arms read again and without those under road works), the tram junctions' paths held to the survey:

| | main | #1497 | paths led round | and all the readings |
|---|---|---|---|---|
| over an obstacle | 1,189 | 1,144 | 802 | 785 |
| of an unnatural shape | 441 | 442 | 439 | 427 |
| s-bends | 115 | 112 | 135 | 131 |

550 approaches take their arrows from the picture: at 198 OSM has none, at 297 it says the same, at 46 something else, at 9 it counts other lanes. 70 ways are no longer driven; 27 more that a reader has closed are kept, as the approach has no other way on. Whole city: paths with no line 1,196 → 1,192, approaches with no way
out 149 both times, the lanes themselves unchanged. The gain is small beside the way round, because what readers fault most is the lane a path begins or ends on, and that is the division's.
For the same reason the 1,123 arms read again hardly move the build: 548 → 569 approaches with their arrows read, 550 without the arms under road works, paths over an obstacle 785 each time. They count once the division takes the lanes `read_mouths` hands over.

## The arms read again, alone and on two flights

On 24 December, up to 10:25, 1,123 arms were read again by readers who did not know there was a first answer: the 656 whose lanes were all a guess, 132 unreadable, 325 partly guessed and 10 with a way still open. Each arm had its own picture, 48 m long,
the leaf-off flight of April 2026 beside the summer flight, then taken for one of June 2024 (`junction_reading.py --arms`). IPR's public service has only these two. The tiles of the summer flight are about 700 MB.

| arms | first reading | now |
|---|---|---|
| every lane seen | 2,400 | **3,028** |
| some lanes seen, some a guess | 325 | 132 |
| every lane a guess | 656 | **300** |
| no lane read | 142 | 91 |
| lanes read, of them a guess | 7,344, 1,438 | 7,455, 726 |
| street ends handed to the division | 2,918 | **3,385** |
| of them whole: no lane left out, every way told | 2,518 | **2,919** |

(3,228 and 2,901 since road works and lanes against a one-way street are left out: next section.)

(Before: 1,001 junctions, 3,523 arms. Now the nine that were unreadable as a whole are in with the arms seen since: 3,551. "No lane read" counts arms with no car lane too.)

**The 656 guessed arms**: at 330 every lane is now seen, at 56 some, at 270 still none. What is left is mostly no matter of the picture: of the 456 arms still without all their lanes for a reason the reader named, 316 are streets seen from kerb to kerb with nothing painted, 75 in shade, 28 under crowns, 27 under a bridge. No other
flight can help the 316; there the rule decides. By the readers' word 1,003 of the 1,123 were read on both flights together, 103 on the leaf-off one alone, 17 on the summer one.

**A second reader** had 112 of the arms, a random tenth: the same class (seen, partly, why not) at 98, the same count of lanes at 197 of 212 arms and ways, and at 98 of the 106 where both saw every lane. Of 115 lanes both saw, 107 lie within 0.5 m. Again one model on one picture.

**Where the two readings see a lane otherwise**, a third reader decided. At 72 arms the first had seen a lane that the second did not have there. The third bore out the second at 40 and the first at 2; at 30 it agreed with neither, and what the first reader had called seen there is a guess now. So a
"seen" of the first reading, on an arm it could read only in part, was often wrong. The arms it saw whole were not read again, but for ten.

**Against evidence no reader had.** OSM's one-way streets: at 657 arms whose lanes were replaced, the ways in and out are OSM's at 535, before at 466. And the streets' own readings (#1497), where they reach a junction: of 160 arms whose lanes are all seen now, 101 have the street's lanes; the first reading had them at 82.

**The way of a street's only lane is OSM's.** At 35 of the replaced arms OSM has both ways and the reader one, mostly a single lane between parked cars, its way taken from how they stand. That shows a habit, not a rule of the road. `read_mouths` hands such a lane on as going both ways, as the streets' division does: 334 street ends.
The left turns' table does not know OSM's ways: 23 left turns are not in it for this reason. 57 more went that OSM's one-way streets do not allow either.

## Road works, and lanes against a one-way street

The reading of 30 junctions beyond the tram streets (PR #1524) showed two kinds of lanes that were handed to the division as if they were the street's own. Counted on the tram's 1,010 junctions, of 3,385 street ends:

| | street ends |
|---|---|
| handed over before | 3,385 |
| read under road works or temporary marking: not handed over | 126 |
| read as a two-way road, or the other way only, where OSM has one way: not handed over | 31 |
| **handed over now** | **3,228** |
| of them whole: no lane left out as a guess, every way told | 2,901 (2,919 before) |
| kept, without the lanes that run against the one way | 63 |

**Road works.** Readers wrote them in a record's words (`why`, an arm's note), and `gather` dropped `why`. It now keeps it, and marks the arm (`works`): 124 arms at 62 junctions, and three more by hand since (23 A, 311 B, 420 A: [lanes shut by works](junction-reading-beyond-2026-12.md#lanes-shut-by-works)). New records have a field for it; the older ones are held to their words (`under_works`). That errs to the side of leaving out: works on the
sidewalk count too, and where `why` names no arm all the junction's arms do. Works that only the summer flight shows do not count: the lanes are April's. 28 of the marked arms have a painted arrow; those arrows, and the ways such an arm has closed, no longer go into the lanes' build either.

**Against the one way.** At 98 street ends a seen lane ran against OSM's one-way street. A lane of the carriageway or street beside it, or on the tram's other track, is left out and the rest handed over (63). Where such a lane touches the street's own and the street's line lies between them, the reader saw this very road as two-way: neither half is its lane, so
nothing is handed over. The same where the only lane was seen the other way. Whether OSM or the picture is right there is not settled; OSM's `oneway` stands ("One-way streets the readers see otherwise", below). At 6 of the 31 the lane against it was only a guess. A cycle strip against the one way stays. An only lane whose way was not told, or read as both ways, has OSM's one way (106 ends).

What this does not see: a lane of the street beside it that runs the *same* way is still handed over with the street's own (2007 D of PR #1524).

## The arms against their streets

Of 3,551 arms the build's lanes and the junction's reading can be compared at 3,454: the same lanes at 1,582 (1,467 of 3,411 before the arms were read again). Another count of lanes in at 609, out at 562; the rest lie more than the tolerance aside. Where the street's own reading (#1497) reaches the junction too (1,089 arms), it and
the junction's reading give the same lanes at 673, and at 180 of those the build has something else: both readings against it. 157 of them, where the build also
differs from the junction's reading, are listed with their places in [junction-arms-2026-12.tsv](junction-arms-2026-12.tsv). Two more were read under road works and are not listed. At 152 of the 157 the junction's reader guessed no lane, at 5 every one: the table says how many of each row's.

## One-way streets the readers see otherwise

OSM's `oneway` stands and the readings do not change it. At 26 junctions the build drives a way a reader calls against a one-way street. Letters are the arms in the pictures, the place is the junction's:

| junction | place | ways driven | reading |
|---|---|---|---|
| 65 | 50.11127, 14.50254 | A→B, D→B, E→B | clear |
| 281 | 50.10733, 14.49022 | A→D, C→D | clear |
| 496 | 50.00346, 14.41581 | C→A | clear |
| 715 | 50.08704, 14.33935 | A→B | clear |
| 1 | 50.08661, 14.43740 | B→C | partly |
| 4 | 50.09074, 14.42748 | G→F, B→F, C→F | partly |
| 84 | 50.07963, 14.40474 | E→A, E→D | partly |
| 237 | 50.07709, 14.43170 | B→A | partly |
| 257 | 50.09233, 14.32110 | B→D | partly |
| 296 | 50.10821, 14.47218 | A→C, B→C | partly |
| 297 | 50.13256, 14.47908 | C→A | partly |
| 314 | 50.07578, 14.43024 | C→B | partly |
| 374 | 50.10208, 14.50158 | B→A, C→A | partly |
| 473 | 50.10455, 14.47890 | B→A, D→A | partly |
| 522 | 50.03445, 14.37836 | A→B, B→A | partly |
| 609 | 50.07767, 14.50403 | B→A, C→A | partly |
| 624 | 50.05712, 14.44032 | A→B, C→B | partly |
| 667 | 50.05059, 14.44046 | B→C | partly |
| 814 | 50.10517, 14.53293 | B→A | partly |
| 877 | 50.07697, 14.44265 | C→B | partly |
| 885 | 50.09406, 14.45141 | C→A | partly |
| 886 | 50.06815, 14.46376 | A→C | partly |
| 892 | 50.08315, 14.47144 | A→C | partly |
| 894 | 50.11399, 14.47075 | A→B | partly |
| 902 | 50.09257, 14.48839 | B→A | partly |
| 932 | 50.10427, 14.39515 | B→A | partly |
