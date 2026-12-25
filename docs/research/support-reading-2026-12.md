# The overhead line's supports read from the orthophoto: how, and how far it can be trusted (#1511)

What holds the overhead wire along the whole tram network, read picture by picture from IPR Praha's leaf-off orthophoto of 7 and
8 April 2026 (7 cm a pixel), with the flight of 12 and 13 August 2026 beside it where April leaves something unclear (the maintainer's
advice, 2026-12-24: its light has more contrast). Tool: `tools/support_reading.py`. What each reader was told:
[support-reading.md](support-reading.md).

## The pictures

54 m of track to a picture, 22 m to either side, the way running to the right: 3,346 of them show 346.1 km of the network's
track. 18.3 km lie in tunnels and halls and have none; 0.2 km are on no picture. Each has the bare photo, its shade taken out where
much of it lies in shade, the photo of August, and the build's supports over it. A reader saves what the bare photos show before
opening the build's; the order was checked in every reader's tool calls.

**The sun.** A mast's shadow is the best evidence of it: 6 to 10 m long, thin, straight, all of a picture parallel. The direction
is measured, not computed from an hour nobody states: at each of DPP's surveyed poles the darkest ray is looked for, and the
median of the 15 nearest clear ones is the place's. It lies between 6 degrees west and 26 degrees east of north (the middle 80 %) in April,
between 16 and 44 in August; neighbours differ by 2 degrees in the middle. Azimuth and date give the sun's height, so the length: 8.1 to
9.3 m for a mast of 8.5 m in April. Every picture has it drawn at its side.

**The ray** is the same evidence without a reader: how much darker the ground is along the shadow's ray than on both sides. Over a threshold that
0.7 % of 763 places without a pole pass, it finds 65 % of DPP's poles and 51 % of the maintainer's, and 7 % of the rule's. That is
the first sign that most of the rule's poles are not where they stand; the readers' word below is the second.

**The second photo's date.** The service's own description says 8 June 2024, and these readings were first made under that name. Its picture is IPR's
archive layer of 2026 (`ort_hist_2026`, 12 and 13 August), pixel for pixel at six places, and differs from the archive's 2024 by 32 to 60 of 255 in the mean (found by #1234's
session). So both photos show one year. In the calibration the length drawn for August's shadows was June's, about a quarter short.

## The calibration

Seventy pictures with independent evidence, each read twice. First forty: the places of the maintainer's photos, gates, the two first rides'
settled fitting plans (#1490), poles placed by hand, bridges. The findings changed the instructions, and thirty fresh pictures,
drawn at random among those with two or more of DPP's poles, tested them.

| Of the inner part of each picture | First 40 | Fresh 30, April alone | Fresh 30, with August |
|---|---|---|---|
| DPP's poles read | 60 % (104 of 174, two readers) | 85 % (75 of 88) | **91 % (80 of 88)** |
| Their place, median and 90 % | 0.31 and 1.00 m | 0.20 and 0.48 m | **0.21 and 0.45 m** |
| DPP's poles in the build called "none" | 5 of 154 | 1 of 84 | **0 of 82** |
| The rule's poles in the build called "there" | 0 of 66 | 0 of 8 | **0 of 8** |

- **Two readers have the same support**: of the 104 masts and gates either had in the first round one alone had 10, none of them `high`; in the second 8 of 79. The place of one lies 0.14 m from
  the other's in the middle, 0.36 to 0.44 m at 90 %. What a mast holds (an arm, a span, both) is the same at 122 of 135. Whether it is a `mast` or a
  `pole`, that is, whether a wire from it was seen, differs at 21 of 221.
- **Hardly a mast read stands on nothing.** Of 313 masts and gates read with `high` or `medium` (each reader's counted), 11 have no pole of any source within 2 m, and nine of
  those are real ones read 2.4 to 2.9 m off (two pictures where mast and shadow lie in one line, one bridge). 19 stand on a **lamp
  post of the city's archive** that holds the tram's wire and is in none of the build's sources of supports, 0.1 to 0.6 m from the archive's point.
- **What stays unread is hidden.** All eight poles missed with both photos stand in a house's deep shade or in crowns, and the reader said so.

What the first round changed:

- **Walls are not read.** Of 60 known wall anchors the readers had two. A cross wire that runs to a front is recorded as a wire with a loose end;
  the build's anchors are not judged.
- **The foot.** The error lies along the shadow (0.79 m, against 0.23 m aside of it): where the leaning mast and its shadow lie in one line, their
  common point is not the foot. The instructions now say how to tell; the second photo, whose masts lean another way, settles it.
  A built support counts as off its place only over 1.5 m aside of the shadow or 2.5 m along it.
- **Moving a read foot to the clearest ray made it worse** (0.47 m against 0.31): the ray slides along the shadow. It is not done.
- **On a deck the photo is off.** It is laid on the ground's height, so a bridge's masts appear 1 to 2.5 m aside (#1234 found it by the survey, this
  reading by the readers, who had every mast there off the same way). A reading there (`deck`) says that a support stands, not where; there `off` counts from 3.5 m.
- **A cheaper model is no saving.** Sonnet used as many tokens as Opus, had 35 of 55 of DPP's poles against 49, at 0.41 m against 0.21.

## The network

Read on 24 December 2026: 1,729 of the 3,346 pictures. One reader had all 1,435 with something in doubt (a pole of the rule's, a bent rope, a gate, a long gap) and the calibration's; a second,
who knew nothing of the first, had a random tenth of all (328) and the pictures of 28 long gaps #1234 named. The build is #1234's of that morning (the `build` hash in the hand-over).

**How far the two agree.** On the tenth's 152 pictures both read: the same word for 798 of 849 built supports (94 %); 346 masts and 18 gates both have, 14 masts one alone, 4 of them `high`; 0.14 m apart in the middle, 0.41 m at 90 %.
Over all they had, a lamp post that is in no source of supports holds a wire or not by the same word at 248 of 266; where one says `high`, the other has a mast too at 56 of 65.

**Against what is known**, on the doubtful pictures, which are the harder ones: 3,067 of DPP's 3,555 poles read (86 %), 0.23 m off in the middle and 0.59 m at 90 %; 231 of the 257 placed by hand, 0.44 and 1.16 m.

### The rule's poles

| Of the rule's poles read, each once | All | There, within a reading's error | A real support 1.5 to 6 m off | Absent | Cannot be told | Readers at odds |
|---|---|---|---|---|---|---|
| On track a line uses | 1,392 | 130 (9 %) | 191 (14 %) | **905 (65 %)** | 137 | 29 |
| On other track, depot yards mostly | 552 | 63 | 119 | 312 | 39 | 19 |

A look at 24 of the absent ones drawn at random, on both flights: 22 on bare road, pavement or grass, two with something about 2 m off. Of 12 `there` 11 have a mast or a lamp at the mark, one a signal's post.

### What the build lacks

947 supports read `high` or `medium` are in no source the build takes: 676 on track lines use, 271 in the yards.

| Lacking on track lines use | 676 |
|---|---|
| on a **lamp post** of the city's archive | **487** |
| on another pole of the archive | 82 |
| on a signal's post | 7 |
| on a surveyed point the build leaves out | 5 |
| in no source | 95 |

So the tram's wire hangs from street lamps along much of the network and the build does not know it. **Not every lamp does**: of 2,348 lamp posts read that no source of supports has, a wire or an arm is seen at 722, 3 in 10. A rule that took every lamp
beside a track would be wrong more often than right; the reading says which. The ones in no source are good where they are `high`; the `medium` ones lie in shade and are mostly known by their wire alone.

### The sources

- **DPP's map holds.** Of its 3,511 poles read 3,156 are there, 26 off, 49 absent, 280 cannot be told or are at odds. I looked at 68 the first reader denies or moves by 2 m and more, on both flights: nearly all right. They stand on bare ground, on building sites, or are a cabinet
  with a post of 4 to 5 m, no mast; most of these have no number in the map. By number (the bridge at Krejcárek left out, where the photo is off and not the map): 23 absent of 2,714 with one, 15 of 226 without.
- **The poles placed by hand**: of 228 read 209 there, 1 off, 9 absent, 9 at odds. Four of the nine absent ones are among
  the eight marks #1234 took out on the maintainer's word the same day, which this reading did not know; the readers have nothing at the other five either.

### The long gaps

28 gaps of 37 to 86 m between real poles that #1234 named, read by both. A wire hangs between the rows at 11 (lamp masts, a mast with an arm, wires from house to house, a node); lamp posts or poles stand there with no wire seen at 10 more; one, on clear ground, is bare (edge 1652); the other six lie in deep
shade or under a bridge, where no wire shows over what is lit and more cannot be said.

### The pictures not read

1,617 pictures hold surveyed or placed poles only. The tenth had 176 of their kind: 402 of 459 of DPP's poles there, 31 not to be told, 21 off, 12 of them on bridges, 5 absent (three of them in one street's deep shade). No reason to read the rest for the poles they hold. They would show more masts the build
lacks: 14 on those 176, 11 of them on a pole of the archive, so some 130 on the rest.

### By line

A pole counts for each line on its track; walls are not judged. "Lacking" has 16 gates too, all of them frames over the stops of the Barrandov line and beside them.

| Line | Poles | Read | There | Rule's, off | Rule's, absent | A source's, off | A source's, absent | Cannot tell | Lacking | ... on an archive pole |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1014 | 463 | 343 | 7 | 73 | 0 | 6 | 34 | 41 | 35 |
| 2 | 1135 | 579 | 383 | 21 | 85 | 3 | 10 | 77 | 34 | 27 |
| 3 | 1329 | 614 | 391 | 18 | 138 | 4 | 8 | 55 | 70 | 60 |
| 4 | 2316 | 1093 | 696 | 30 | 179 | 8 | 20 | 160 | 111 | 99 |
| 5 | 875 | 555 | 389 | 19 | 94 | 3 | 8 | 42 | 59 | 27 |
| 6 | 782 | 476 | 283 | 15 | 97 | 3 | 5 | 73 | 37 | 27 |
| 7 | 921 | 533 | 318 | 18 | 105 | 3 | 9 | 80 | 121 | 89 |
| 8 | 920 | 437 | 268 | 12 | 90 | 2 | 11 | 54 | 38 | 33 |
| 9 | 814 | 556 | 275 | 32 | 179 | 2 | 6 | 62 | 213 | 183 |
| 10 | 855 | 564 | 284 | 33 | 175 | 1 | 7 | 64 | 201 | 170 |
| 11 | 1653 | 982 | 575 | 54 | 194 | 6 | 13 | 140 | 142 | 134 |
| 12 | 2028 | 1155 | 716 | 56 | 266 | 7 | 15 | 95 | 258 | 206 |
| 13 | 1492 | 817 | 472 | 52 | 163 | 6 | 14 | 110 | 137 | 130 |
| 15 | 1044 | 609 | 389 | 31 | 123 | 3 | 6 | 57 | 70 | 45 |
| 17 | 2345 | 1230 | 823 | 50 | 237 | 7 | 19 | 94 | 134 | 91 |
| 18 | 1478 | 750 | 463 | 26 | 125 | 4 | 18 | 114 | 72 | 59 |
| 19 | 544 | 333 | 206 | 30 | 62 | 2 | 1 | 32 | 55 | 53 |
| 20 | 1647 | 762 | 508 | 29 | 158 | 5 | 13 | 49 | 79 | 72 |
| 21 | 2093 | 1196 | 783 | 72 | 225 | 8 | 12 | 96 | 206 | 174 |
| 22 | 1355 | 800 | 509 | 29 | 165 | 4 | 7 | 86 | 119 | 115 |
| 23 | 566 | 376 | 216 | 14 | 70 | 4 | 6 | 66 | 25 | 22 |
| 24 | 1176 | 535 | 357 | 13 | 76 | 1 | 5 | 83 | 42 | 38 |
| 25 | 1451 | 848 | 560 | 20 | 179 | 1 | 12 | 76 | 111 | 100 |
| 26 | 1302 | 717 | 482 | 22 | 139 | 3 | 12 | 59 | 108 | 99 |
| 30 | 646 | 302 | 248 | 3 | 28 | 1 | 5 | 17 | 15 | 14 |
| 31 | 678 | 336 | 260 | 2 | 47 | 3 | 8 | 16 | 25 | 21 |
| 37 | 564 | 306 | 218 | 5 | 53 | 2 | 7 | 21 | 26 | 22 |
| 90 | 594 | 271 | 223 | 3 | 22 | 1 | 4 | 18 | 13 | 12 |
| 91 | 1638 | 879 | 559 | 46 | 164 | 6 | 12 | 92 | 116 | 105 |
| 92 | 1488 | 696 | 462 | 17 | 147 | 6 | 11 | 53 | 69 | 60 |
| 93 | 1070 | 617 | 388 | 28 | 105 | 0 | 11 | 85 | 75 | 58 |
| 94 | 1331 | 718 | 499 | 25 | 112 | 3 | 13 | 66 | 74 | 42 |
| 95 | 1154 | 682 | 410 | 44 | 136 | 5 | 8 | 79 | 104 | 96 |
| 96 | 1242 | 643 | 408 | 15 | 118 | 3 | 6 | 93 | 51 | 45 |
| 97 | 1787 | 1017 | 650 | 35 | 208 | 4 | 10 | 110 | 142 | 139 |
| 98 | 1866 | 1220 | 703 | 87 | 303 | 7 | 11 | 109 | 324 | 267 |
| 99 | 1561 | 1025 | 560 | 72 | 276 | 5 | 4 | 108 | 284 | 255 |
| no line | 1360 | 1139 | 604 | 119 | 312 | 3 | 5 | 96 | 271 | 89 |

## The hand-over

`raw/support-reading/readings.json.gz`, in the city's frame, build-time only and not yet in the snapshot:

- `supports`: `at`; `to`, a gate's other foot; `k` mast, gate or pole; `hold` arm, both, span, arm+span, beam or ?; `by` what was seen; `sure`; `with` lamp, signal, sign; `ray`, how clear its shadow is by measurement; `read` [how many readers have it, of how many]; `pictures`; `deck` where the photo is off;
  `survey`, `placed`, `archive`: the id of the point within 1.2 m of it.
- `built`: for every support of the build read, by id, each reader's word: `there`, `none`, `?`, or `["off", x, y]`.
- `loose`: cross wires with an end that runs to no support seen. `nodes`: `[x, y, sure]`, where such a wire hangs in the air.

It is one source for #1234's placement, taken in the order: the maintainer's answer, DPP's map, the reading, the rule. A support on an archive point stands at that point, not at the read place. `readers.json.gz` beside it holds every reader's file, from which `--unpack` and `--gather` make it again.

**Nothing is to be built from it before an independent blind re-read of a sample.**

Not settled: 137 of the rule's poles on track lines use lie dark on both photos. IPR's flight of 30 June 2025 (`ort_hist_2025_true`) has morning light and shows masts there; it was tried at a few places only. Walls and rosettes are not read at all.
