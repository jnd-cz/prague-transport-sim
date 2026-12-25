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

**The seventy were read again** by fresh readers with August beside April, since the first reading of them had April alone. On the
same pictures they have 150 of DPP's 175 poles against 126, 0.22 m off in the middle and 0.60 m at 90 % (0.23 and 0.84 m before). Their word counts there in the first reader's place.

## The network

Read on 24 and 25 December 2026: 1,910 of the 3,346 pictures. One reader had all 1,435 with something in doubt (a pole of the rule's, a bent rope, a gate, a long gap), the calibration's and 181 of the others ([below](#the-pictures-not-read)); a second,
who knew nothing of the first, had a random tenth of all (328) and the pictures of 28 long gaps #1234 named. The build is #1234's of that morning (the `build` hash in the hand-over).

**How far the two agree.** On the tenth's 152 pictures both read: the same word for 798 of 849 built supports (94 %); 346 masts and 18 gates both have, 14 masts one alone, 4 of them `high`; 0.14 m apart in the middle, 0.41 m at 90 %.
Over all they had, a lamp post that is in no source of supports holds a wire or not by the same word at 248 of 266; where one says `high`, the other has a mast too at 56 of 65.

**Against what is known**, on the doubtful pictures, which are the harder ones: 3,067 of DPP's 3,555 poles read (86 %), 0.23 m off in the middle and 0.59 m at 90 %; 231 of the 257 placed by hand, 0.44 and 1.16 m.

### The blind re-read

A reviewer outside this work read 40 pictures drawn at random from three kinds (seed 20261224) and saved the reading before opening any record ([the comment on the PR](https://github.com/jnd-cz/prague-transport-sim/pull/1517#issuecomment-8045554702)).
Its word is the readers' at 209 of 233 (90 %), and at 219 (94 %) when only "a mast at the mark, none, cannot tell" is asked. **At none of the 37 marks sampled that were called absent does a mast stand.** It found the first count too sure in four ways, and
the count here is made anew with each of them mended:

1. **"Absent" and "off" are one answer for the rule's poles: no mast at the mark.** Which of the two a reader said often hung on the picture's edge. The real mast's place is given only where it was read more than 6 m inside a picture, or by two readers.
2. **No pole of a source goes on a reader's "none".** Each one denied, moved or at odds was looked at on both flights: 99 of them, `looked.json`.
3. **The second reader's places count only where the first reader or the August flight has them too.** Their feet were sometimes put at the wrong end of a leaning mast.
4. **The vote.** A place within a reading's error is "there" before anything else is counted; "off" goes before "none"; a "none" within 1.5 m of a picture's edge says nothing.

### The rule's poles

| Of the rule's poles read, each once | All | No mast at the mark | ... the real one's place known | There, within a reading's error | Cannot be told | Readers at odds |
|---|---|---|---|---|---|---|
| On track a line uses | 1,392 | **1,111 (80 %)** | 180 | 137 (10 %) | 141 | 3 |
| On other track, depot yards mostly | 552 | 439 (80 %) | 127 | 66 | 41 | 6 |

Of the 1,111 on track lines use, 767 rest on one reader's word. A look at 24 of those first called absent, drawn at random, on both flights: 22 on bare road, pavement or grass, two with something about 2 m off. Of 12 `there` 11 have a mast or a lamp at the mark, one a signal's post.

### What the build lacks

983 supports read `high` or `medium` are in no source the build takes: 712 on track lines use, 271 in the yards. **They are tall posts by the track from which a reader saw a wire or an arm go to it, not posts proven to hold it**: where a post stands is much surer than
what kind it is. Of 43 posts the blind re-read called lamp posts the readers have 10 as masts, and of 19 it called masts they have 6 as mere poles.

| Lacking on track lines use | 712 |
|---|---|
| on a **lamp post** of the city's archive | **510** |
| on another pole of the archive | 89 |
| on a signal's post | 7 |
| on a surveyed point the build leaves out | 7 |
| in no source | 99 |

So street lamps carry the tram's wire along much of the network and the build does not know it. **Not every lamp does**: of 2,362 lamp posts read by 24 December that no source of supports has, a wire or an arm is seen at 723, 3 in 10. A rule that took every lamp
beside a track would be wrong more often than right; the reading says which. 484 of the 712 are `high`; the `medium` ones lie in shade and are mostly known by their wire alone.

### The sources

- **DPP's map holds.** Of its 3,953 poles read 3,573 are there, 325 cannot be told, 23 marks have another kind of post (a traffic signal's mostly, often with a cabinet), 19 marks lie 2 to 6 m off their mast and **13 have bare ground**. The first count called 49 absent. Looked at one by one
  they are 21 other posts, 11 bare, 10 with a mast after all, 5 that cannot be told and 2 off. 15 of the 23 with another post have no number in the map.
- **The poles placed by hand**: of 242 read 234 there, 5 bare, 1 another post, 2 that cannot be told. Four of the first count's nine absent ones are among
  the eight marks #1234 took out on the maintainer's word the same day, which this reading did not know.

### The long gaps

28 gaps of 37 to 86 m between real poles that #1234 named, read by both. A wire hangs between the rows at 11 (lamp masts, a mast with an arm, wires from house to house, a node); lamp posts or poles stand there with no wire seen at 10 more; one, on clear ground, is bare (edge 1652); the other six lie in deep
shade or under a bridge, where no wire shows over what is lit and more cannot be said.

### Where the rule's poles go

With the rule's poles of the photo's "no mast at the mark" gone and the masts read put in, 227 stretches of track lines use (one of two tracks side by side) have lost a support between the two that remain:

| Between the supports that remain | Stretches |
|---|---|
| under 36 m: nothing is needed | 136 |
| longer, lamp posts read in it from which no wire was seen | 68 |
| longer, no post in it (one has a node in the air on the photo) | 23 |

At 12 of the 23 masts stand between the tracks at both ends, 44 to 52 m apart (Modřanská), and the photo shows nothing between them. On Palackého most the photo shows air nodes half way between the masts, 36 m apart: short cross wires that hang from wires along the bridge. Over the whole network readers saw 243 such nodes.

**The maintainer's answers (2026-12-25):** the wire may be hung from the archive's lamp posts where a reader saw a wire or an arm on them, tried on places first; the rule's poles with no mast on the photo go, with air nodes where they leave a gap. Asked and still open: whether the 68 stretches hang from the lamp posts in them,
and whether masts between the tracks stand 47 to 52 m apart with no node.

### The pictures not read

1,617 pictures hold surveyed or placed poles only. The tenth had 176 of their kind: 402 of 459 of DPP's poles there, 31 not to be told, 21 off, 12 of them on bridges, 5 absent (three of them in one street's deep shade). They show few masts the build lacks: 14 on those 176.
On the maintainer's word 181 more were read on 25 December, those already drawn where the build's supports stand over 30 m apart or a lamp post of the archive within 6 m of a track, from April's photo alone: 30 more masts the build lacks, 25 of them on a pole of the archive, and four of DPP's marks off (looked at: three by 1.8 m, one is right).
1,436 stay unread. 334 of them have both a gap over 30 m and such a lamp post.

### By line

A pole counts for each line on its track; walls are not judged. "A source's, no mast there" is bare ground or a mark off its mast. "Lacking" has 16 gates too, all of them frames over the stops of the Barrandov line and beside them.

| Line | Poles | Read | There | Rule's, no mast at the mark | ... a real one's place known | A source's, no mast there | A source's, another post | Cannot tell | Lacking | ... on an archive pole |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1014 | 495 | 380 | 79 | 7 | 1 | 4 | 31 | 55 | 49 |
| 2 | 1135 | 628 | 422 | 107 | 19 | 7 | 3 | 89 | 36 | 27 |
| 3 | 1329 | 730 | 491 | 158 | 19 | 4 | 2 | 75 | 74 | 64 |
| 4 | 2316 | 1204 | 780 | 211 | 30 | 12 | 6 | 195 | 115 | 100 |
| 5 | 875 | 559 | 397 | 113 | 18 | 5 | 1 | 43 | 59 | 27 |
| 6 | 782 | 478 | 285 | 114 | 14 | 3 | 5 | 71 | 37 | 27 |
| 7 | 921 | 576 | 354 | 124 | 16 | 5 | 1 | 92 | 124 | 92 |
| 8 | 920 | 455 | 280 | 105 | 14 | 4 | 6 | 60 | 40 | 35 |
| 9 | 814 | 695 | 402 | 212 | 27 | 4 | 3 | 74 | 223 | 191 |
| 10 | 855 | 669 | 383 | 208 | 30 | 1 | 4 | 73 | 212 | 179 |
| 11 | 1653 | 1061 | 639 | 251 | 53 | 9 | 3 | 159 | 143 | 134 |
| 12 | 2028 | 1359 | 892 | 323 | 49 | 11 | 3 | 130 | 275 | 218 |
| 13 | 1492 | 928 | 570 | 218 | 51 | 9 | 4 | 127 | 139 | 131 |
| 15 | 1044 | 671 | 447 | 156 | 26 | 5 | 1 | 62 | 77 | 49 |
| 17 | 2345 | 1431 | 1016 | 291 | 48 | 11 | 6 | 107 | 152 | 107 |
| 18 | 1478 | 845 | 536 | 151 | 23 | 11 | 3 | 144 | 74 | 59 |
| 19 | 544 | 343 | 217 | 92 | 30 | 1 | 1 | 32 | 56 | 54 |
| 20 | 1647 | 857 | 588 | 189 | 25 | 10 | 5 | 65 | 87 | 77 |
| 21 | 2093 | 1321 | 895 | 300 | 67 | 10 | 3 | 113 | 209 | 176 |
| 22 | 1355 | 902 | 601 | 196 | 28 | 6 | 4 | 95 | 121 | 116 |
| 23 | 566 | 461 | 289 | 83 | 14 | 7 | 0 | 82 | 26 | 22 |
| 24 | 1176 | 561 | 376 | 90 | 11 | 2 | 1 | 92 | 42 | 38 |
| 25 | 1451 | 897 | 615 | 201 | 21 | 2 | 10 | 69 | 124 | 113 |
| 26 | 1302 | 772 | 540 | 166 | 19 | 8 | 6 | 52 | 110 | 102 |
| 30 | 646 | 303 | 255 | 31 | 3 | 0 | 2 | 15 | 15 | 14 |
| 31 | 678 | 392 | 314 | 49 | 3 | 4 | 3 | 22 | 25 | 21 |
| 37 | 564 | 310 | 227 | 60 | 7 | 1 | 4 | 18 | 26 | 22 |
| 90 | 594 | 274 | 232 | 25 | 3 | 0 | 1 | 16 | 13 | 12 |
| 91 | 1638 | 898 | 577 | 212 | 43 | 9 | 7 | 93 | 120 | 108 |
| 92 | 1488 | 838 | 588 | 164 | 17 | 8 | 3 | 75 | 73 | 64 |
| 93 | 1070 | 677 | 452 | 137 | 26 | 4 | 4 | 80 | 88 | 70 |
| 94 | 1331 | 743 | 519 | 139 | 25 | 6 | 4 | 75 | 74 | 42 |
| 95 | 1154 | 743 | 471 | 180 | 43 | 7 | 2 | 83 | 107 | 98 |
| 96 | 1242 | 652 | 417 | 135 | 14 | 3 | 6 | 91 | 53 | 47 |
| 97 | 1787 | 1086 | 710 | 246 | 33 | 5 | 7 | 118 | 144 | 140 |
| 98 | 1866 | 1394 | 870 | 392 | 79 | 10 | 3 | 119 | 338 | 278 |
| 99 | 1561 | 1155 | 678 | 350 | 66 | 4 | 4 | 119 | 298 | 266 |
| no line | 1360 | 1142 | 616 | 439 | 127 | 6 | 1 | 80 | 271 | 89 |

## The hand-over

`raw/support-reading/readings.json.gz`, in the city's frame, build-time only and not yet in the snapshot:

- `supports`: `at`; `to`, a gate's other foot; `k` mast, gate or pole; `hold` arm, both, span, arm+span, beam or ?; `by` what was seen; `sure`; `with` lamp, signal, sign; `ray`, how clear its shadow is by measurement; `read` [how many readers have it, of how many]; `pictures`; `deck` where the photo is off;
  `survey`, `placed`, `archive`: the id of the point within 1.2 m of it.
- `loose place` marks a support whose place only the second reader has, from April alone: that one stands, and its place is not to be used.
- `built`: for every support of the build read, by id, each reader's words: `word`, the `reader`, the `picture`, how far from its `edge` the mark lies, and of an "off" the place, `at`, and whether it is `backed`.
- `verdicts`: what those words come to, by id: `mark` is `there`, `none`, `off`, `?` or `at odds`, `at` the real one's place where it may be used. A source's pole that was denied has what looking at it gave (`there`, `another post`, `bare`, `off`, `?`), what the readers `said` and a `note`.
- `loose`: cross wires with an end that runs to no support seen. `nodes`: `[x, y, sure]`, where such a wire hangs in the air.

It is one source for #1234's placement, taken in the order: the maintainer's answer, DPP's map, the reading, the rule. A support on an archive point stands at that point, not at the read place. `readers.json.gz` beside it holds every reader's file, from which `--unpack` and `--gather` make it again.

**What to know before using a record:**

- **A place is the foot as the reader judged it.** Where a mast's lean lies along its shadow the foot can be 2 to 7 m off, at the wrong end, and the note may say so while the place does not. Picture 802 kept that fault in the re-reading: the August photo lies 2.9 m aside of April's there and could not settle it. So a read support
  within 4 m of a surveyed or placed pole, with no other near, is that pole and no new one.
- **"None" means that no mast is seen at the mark.** It does not mean that none stands near.
- **Mast or lamp post is a guess more often than the place is.**

By the blind re-read the reading may drive a change of the placement on a set of places, under the four conditions above.

Not settled: 141 of the rule's poles on track lines use cannot be told, most of them dark on both photos. IPR's flight of 30 June 2025 (`ort_hist_2025_true`) has morning light and shows masts there; it was tried at a few places only. Walls and rosettes are not read at all.
