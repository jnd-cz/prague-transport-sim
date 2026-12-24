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
