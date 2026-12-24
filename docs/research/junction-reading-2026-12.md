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

Read in the night of 24 December 2026, in batches of nine to twelve, largest street junctions first: 1,001 can be used, nine cannot (road works, a bridge over them, a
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

**The build's 7,648 paths as the readers judge them**: 4,339 right, 446 not to be judged, 2,863 (37 %) with something wrong: a lane it should not start or end on 1,341, an island 543, a way not allowed 509, a kerb 362, the tracks' bed 324, a corner 269,
the oncoming lane 238, a shape 135, a platform 27. 107 ways have no path at all.

**The survey's check against them**: an obstacle both 753, the reader alone 306, the check alone 330, neither 5,724; a shape both 92, the reader alone 39, the check alone 326.

## The arms against their streets

Of 3,551 arms the build's lanes and the junction's reading can be compared at 3,411: the same lanes at 1,467. Another count of lanes in at 643, out at 594; the rest lie more than the tolerance aside. Where the street's own reading (#1497) reaches the junction too (1,078 arms), it and
the junction's reading give the same lanes at 660, and at 178 of those the build has something else: both readings against it. 157 of them, where the build also
differs from the junction's reading, are listed with their places in [junction-arms-2026-12.tsv](junction-arms-2026-12.tsv).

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
