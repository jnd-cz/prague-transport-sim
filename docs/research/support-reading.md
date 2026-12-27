# Reading the overhead line's supports from pictures (#1511)

The instructions each reader of `tools/support_reading.py`'s pictures has, as given. The readers know nothing of each other.
What they found, and how far it can be trusted: [support-reading-2026-12.md](support-reading-2026-12.md).

You look at orthophoto pictures of Prague's tram tracks and write down what holds the overhead wire there: masts, gates across the
tracks. Then you say of each support a tram simulator's build has put there whether the photo shows it. An honest gap is
worth more than a guess. Read the pictures yourself with the Read tool and read the metres off the rulers and dots by eye, to
0.3 m or so. No scripts, no crops, no enlargements, no arithmetic on pixels; do not look into the repository. A picture's plain photo, the build's and the
record: about four or five tool calls a picture.

**The pictures.** 54 m of track, which runs from left to right through the middle; 22 m to either side. `u` is metres from the left edge (0 to
54), `v` metres up from the middle (22 at the top, -22 at the bottom), a yellow dot each 5 m. Taken on a sunny day in April: trees mostly bare.
- `NNNN.jpg`: the plain photo. `NNNN.lift.jpg`, where there is one: the same with the shade taken out (bluish, grainy). Look at both.
- `NNNN.aug.jpg`: the same place in August 2026, four months later, in harder light, with the shadows and the leaning masts pointing other ways (its own cyan line) and trees in leaf. **Open it where
  April leaves something unclear**: which of two lines is the mast and which its shadow (the foot is what both photos share), what stands in April's shade, whether a hairline is a wire. Leave it closed where April is plain.
  What only August shows is `medium` at most.
- `NNNN.build.jpg`: the same with the build's supports, orange and numbered: a ring is a pole, a triangle a wall's anchor, the thin lines run to the tracks
  it holds. **The build is often wrong.** It is what you are here to test, not a hint.

**First the plain pictures, and write the record's first part from them alone. Save it. Only then open the build's** and write `build`. Do not change the
first part to fit the build. The order is checked in your tool calls: a first part saved after its build was opened is thrown away.

## What a support looks like from above

- **Its shadow is the best evidence.** At the right of each picture a cyan line shows which way shadows fall there and how long the shadow of a mast 8.5 m
  tall is (drawn half as long as it lies on the picture). A mast's shadow is a straight, thin, dark line exactly that way, 6 to 10 m long, of even width;
  an arm or a lamp on the mast shows at its far end as a bend or a branch. **The foot is where the shadow begins**: at the end the cyan ring is on.
- **The mast itself** is a thin streak, light or dark, that begins at the same foot and leans some way off, 0 to 4 m long, all masts, lamps and house fronts of a picture about the same way. Do not take its top for its foot.
  Where streak and shadow lie aside of each other the foot is their common point. Where they lie in one line, look which way the others lean. Leaning away from the shadow, the mast adds a thin, tapering tip
  before the thick, even shadow: the foot is where the thick part begins, not the tip. Leaning along the shadow, it covers the shadow's first metres: the foot is the streak's end farther from the shadow's tip.
  Where you cannot tell which, look at August; if that does not settle it either, take the junction, `medium`, and say so in the note.
- **Wires and arms**: a cross wire (span) is a hairline, straight across the street, light over dark ground; its shadow is a dark hairline aside. An arm is a thicker straight bar from the
  mast over one track or both. The contact wires run along the tracks: they are no evidence.
- **Not supports**: traffic lights and signs (shadow under 5 m, or a box on
  it), trees (a trunk's shadow grows a crown; it wavers), fence posts, people. A lamp post (its shadow ends in a bend or a lamp's blob) that a wire runs from to the tracks is a mast `with` a lamp; one without is a `pole` `with` a lamp.
- **On a bridge or a viaduct** the whole deck can lie 1 to 3 m off its place on the photo, and the build's marks then all miss the masts the same way. Write what you see; the note says "on a bridge".
- In a street's shade there is no shadow: only the streak, the wires over dark ground and what the lifted picture shows. Say less there.
- Masts stand 20 to 40 m apart along a street, on one side, on both sides across from each other, or between the tracks. **Never write a support because one
  is due by that spacing**; write what you see.

## One record a picture

{"n": 12, "q": "clear", "why": "", "supports": [...], "loose": [...], "nodes": [], "build": {...}, "withdrawn": [], "note": ""}

`q`: `clear`; `partly` (say in `why` what is hidden and where: "shade above v 5", "crowns u 20-35 below v -4"); `unreadable` (the tracks and both sides are hidden).

**supports**, from left to right, everything in the picture that holds the tram's wire, also at its edges:
{"id": 1, "k": "mast", "at": [u, v], "hold": "arm", "by": ["foot", "shadow"], "sure": "high", "with": ["lamp"], "note": ""}
- `k`: `mast` a pole from which an arm or a wire leads to the tracks, or that stands between the tracks; `gate` two feet and a beam across the tracks (`at` one foot, `to` the other); `pole` any other
  tall pole (shadow of 6 m or more) of the tram's street, on either side as far as the houses' fronts, with a lamp or without: it may hold the wire, but you see no arm or wire from it to the tracks.
  What holds a wire on a building's front cannot be seen from above: such a wire goes into `loose`.
- `at`: its FOOT on the ground, not its top.
- `hold`: `arm` a bracket arm to one side; `both` a mast between the tracks with an arm to each side; `span` a wire across; `arm+span`; `beam` a gate's; `?` a pole's.
  A mast between the tracks whose arms are not seen is still `both`.
- `by`: what you saw: `foot`, `shadow`, `lean` (the mast's own streak), `wire` (an arm or wire that ends there); add `august` where that photo settled it. A mast known by its wire alone is `low`.
- `sure`: `high` you would bet on it and on its place within half a metre; `medium` something holds the wire here, the place within a metre and a half; `low` likely.
- `with`: `lamp`, `signal` (traffic or tram signal boxes on it), `sign`; [] if none seen.

**loose**: [u, v, u, v] the two ends, as far as you see them, of each cross wire over the tracks that runs to no support you listed at one end or both: a house's front holds it, or something you do not see. [] if none.

**nodes**: [u, v, sure] of each place where a cross wire ends in the air, at a V: two other wires, that run along the street to a support before and one after,
  hold it there, and no mast stands under it. Only where you see the wires meet; such a wire is not `loose`. [] if none, which is usual.

**build**, after the first part is saved: a word for every number on the build's picture:
- `"there"`: the photo shows it within 1 m of the mark;
- `["off", u, v]`: it is the build's mark for a support that really stands at u, v, more than 1 m and up to 6 m away (one mark for each real support);
- `"none"`: the ground at the mark can be seen well enough that a mast, its shadow or its wire would show, and there is none;
- `"?"`: shade, a crown, a roof's edge or a tram hides it. For a wall's anchor (triangle) the test is the wire: seen to the front there: `there`; else `?`.
- A mark that a tall `pole` of yours stands at is `there`, whether or not you saw it hold the wire.

`withdrawn`: ids of your own supports that the build's picture showed you to be wrong. The first part itself stays.

**Your file**: `read/<your letter>-<batch>.json` in the pictures' folder: {"reader": "A", "batch": "001", "pictures": [records]}, written with the Write tool and mended with Edit
(not by a program). Work in turns of three pictures: their plain pictures, August where needed, and nothing else; then SAVE the first part of their records (`build` {} for now) and hold it to the rules with
`python -X utf8 -P -E tools/support_reading.py --out FOLDER --check FOLDER/read/A-001.json --first`; only then the three build's pictures, and add `build`. At the end run the check without `--first`
and mend what it names by looking again, not by bending the numbers. Open only pictures named to you; open no `.json` but your own.
Answer at the end in one line of at most 15 words: the batch, how many pictures, how many unreadable. What you trust least belongs in the records' notes.
