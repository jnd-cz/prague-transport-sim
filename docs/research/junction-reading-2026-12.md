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

## The random tenth of the full reading

97 of the junctions outside the two calibrations are drawn by seed (1507, `draws.json`) and read by a second reader as well. Of the ways a reader calls closed by an arrow, a line or a
kerb and the build drives (the ones the rule acts on), none was contradicted in the 50 junctions read twice by 03:20 on 24 December: 4 statements confirmed, 1 the other says nothing of. Few, so the
closed ways stay listed in the file.
