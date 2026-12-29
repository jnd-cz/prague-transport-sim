# Reading the railways from pictures (#1619)

The instructions each reader of `tools/railway_reading.py`'s pictures has, as given: the common part and the part of its own set. The readers know
nothing of each other. The method is the trolleybus routes' ([trolleybus-reading.md](trolleybus-reading.md)) and the bus stops'
([bus-stop-reading.md](bus-stop-reading.md)). What they found, and how far it can be trusted: [railway-reading-2026-12.md](railway-reading-2026-12.md).

## For every set

You look at orthophoto pictures of railways in Prague and write down what is there. An honest gap is worth more than a guess.
Read the pictures yourself with the Read tool and read the metres off the rulers and the yellow dots (each 5 m) by eye, to 0.3 m or so. No scripts, no crops, no enlargements, no arithmetic on
pixels; do not look into the repository, nor for other sources. Open only the pictures named to you, this file and your own file.

A picture has one to four **rows**, `a` at the top, then `b`, `c`, `d`: each row is a photo of its own with its own rulers. `u` is metres from the row's left edge, `v` metres up from its middle line (below it negative).
`NNNN.jpg` is **April 2026** (sharper, trees mostly bare): go by it. `NNNN.other.jpg` is **August 2026** (harder light, shadows and leaning masts pointing another way, trees in leaf, trains elsewhere):
open it only where April leaves something open (a train in the way, deep shade, a mast's foot).

At the right of each row a cyan line shows which way shadows fall there and how long the shadow of a mast 8.5 m tall is (drawn half as long as it lies on the picture; the ring is its foot). Where the picture says the
shadows' way is not measured, take it from the lamp posts and trees on the photo itself.
`sure` is always one of: `high` you would bet on it and on its place within half a metre; `medium` it is there, its place within a metre and a half; `low` likely.
`q` is `clear`; `partly` (say in `why` what is hidden and where); `unreadable` (you would have to guess; `why` says what hides it: a hall, a bridge, a tunnel, crowns over everything).

**Your file**: `read/<letter>-<batch>.json` in the pictures' folder: {"reader": "A", "batch": "T001", "pictures": [records]}, written with the Write tool and mended with Edit (not by a program). Work in turns of three or four pictures and
save after each turn. At the end hold it to the rules with the check named to you and mend what it names by looking again, not by bending the numbers.
Answer at the end in one line of at most 15 words: the batch, how many pictures, how many unreadable. What you trust least belongs in the records' notes.

## Main tracks (set T, numbers from 1001)

Rows of 120 m along the main line, the tracks running from left to right near the middle, 17 m to either side.

{"n": 1012, "rows": {"a": {"q": "clear", "why": "", "tracks": [[2.1, "concrete", "used", "high"], [-2.0, "wood", "used", "medium"]], "wire": "yes", "supports": [["mast", 12.4, 5.2, "high"], ["portal", 66.0, 7.1, 66.3, -6.8, "medium"]], "over": [[40, 52, "bridge"]], "note": ""}, "b": {...}, "c": {...}}, "note": ""}

- `tracks`: every railway track that crosses the line u 60 (the row's middle), from the top down: [v of its middle between the rails, what it lies on, whether in use, sure].
  - What it lies on: `concrete` pale, even, sharp sleepers; `wood` dark or brown sleepers, often uneven, that hardly stand out from the ballast; `slab` a plain pale slab without sleepers; `paved` rails set flush in asphalt, setts or panels; `?`.
    A few pale ones among dark ones are `wood`; go by most of them over the row.
  - `used`: clear ballast, the rails' heads bright or evenly dark; `unused`: grown over with grass or bushes, a gap in it, or things lying on it; `?`.
  - Where u 60 is hidden (a bridge, a train, crowns), take the nearest place where the tracks are seen and say so in the note.
- `wire`: a contact wire over the main tracks: `yes`, by its supports or its hairlines; `part` it begins or ends in this row (say where in the note); `no` none of the row's tracks has one; `?`.
- `supports`: everything that stands on the ground and holds the contact wire, from left to right:
  - `["mast", u, v, sure]`: a single mast at the side of the tracks or between them, with an arm out over one track or two. The place is its FOOT.
  - `["portal", u, v, u, v, sure]`: two feet and a beam straight across the tracks between them; the upper foot first. A foot that lies outside the picture: put it at the picture's edge (v 17 or -17) and write the portal `low`.
  - From above a mast is a thin pale or grey streak that begins at its foot and leans some way off, all of a picture about the same way, and its shadow a straight dark line exactly the cyan line's way, 6 to 12 m long. **The foot is where streak and shadow meet.**
    A portal's beam is a straight, pale lattice or tube right across the tracks, and its shadow the same again beside it. **The beam lies high up: on the photo it stands aside of its feet by a metre or more**, and so does an arm. Take the feet, not the beam's ends.
  - Masts stand 40 to 70 m apart, those of two tracks often facing each other. **Never write one because one is due by that spacing.**
  - **Not supports**: lamp posts (a small head, no arm over a track), signals (a short pole beside the track, 4 to 6 m, often with a ladder or a cabinet), signs, trees, a power line's pylons, the anchors' guy wires.
- `over`: what covers the tracks: [from u, to u, what]: `bridge` a road, path or railway on a bridge over these tracks; `roof` a hall or a platform's roof; `tunnel` a tunnel's or gallery's mouth and all beyond it; `other`. [] if none. The tracks' own bridge is not one; say "on a bridge" in the note.
- `note`: short. Which things on the row a later reader should know: a train in the way, works, a track that ends, a signal's gantry.

## Platforms (set P, numbers from 1)

Rows of 136 m along **one platform**, 15 m to either side: the platform asked for lies under the middle line. Row `b` goes on where `a` ends (the last 6 m of a row are the first 6 m of the next). Other platforms beside it are not asked for.

{"n": 12, "q": "clear", "why": "", "from": ["a", 16.2, "high"], "to": ["b", 88.0, "high"], "edges": ["a", 60.0, -3.1, 3.2, "high", ["track", "track"]], "surface": "paving", "roofs": [["a", 44.0, 3.2, 53.5, 5.8, "high"]], "access": [["b", 20.5, 0.4, "stairs", "medium"]], "note": ""}

- `from`, `to`: the platform's left and right end, [row, u, sure]: where the surface people stand on ends, a ramp down from it not counted. null where it is not seen.
- `edges`: [row, u, lower v, upper v, sure, [what lies below it, what lies above it]]: the platform's two long edges at one place that is clear and typical, best near its middle: the edge along the track (often with a pale or yellow line half a metre to a metre in from it), and at the other side the other track's edge, or the fence, wall,
  slope or grass where the platform ends. `track`: a track runs along that edge, `none`: no track, `?`. null where neither is seen.
- `surface`: what most of it is: `paving` slabs or small paving, pale and even or with joints; `asphalt` dark grey, even; `gravel` loose, brownish or grey, uneven; `grass`; `?`.
- `roofs`: each roof on this platform: [row, u from, v from, u to, v to, sure], the smaller number first: a shelter (3 to 15 m long), a long roof over the platform's middle, a station building's canopy where it covers the platform. A roof that runs over two rows is one entry in each. Not the station building itself. [] if none.
- `access`: each way up, down or across that ends on this platform: [row, u, v of its middle, what, sure]: `stairs` a stairwell (a dark or stepped opening with walls, or a roof over one), `ramp`, `lift` a small square tower with a flat roof, `level` a path over the tracks at the rails' height, `?`. [] if none is seen.
- `note`: short: a second platform behind it, works, a train that hides an edge, an old platform beside the new one.
- Where no platform is there at all: `from`, `to` and `edges` null, and the note says what is there instead.

## Level crossings (set X, numbers from 3001)

One place 60 m along the tracks and 36 m across, April above and August below. The tracks run from left to right, a road or a path crosses them near u 30.

{"n": 3012, "q": "clear", "why": "", "way": "road", "tracks": 2, "barrier": "half", "deck": "panels", "wide": [26.0, 33.0, "high"], "posts": [[24.6, 6.2, "barrier", "medium"]], "note": ""}

- `way`: `road` a carriageway for cars; `foot` a path for people or bicycles; `none` nothing crosses here any more; `?`.
- `tracks`: how many tracks it crosses.
- `barrier`: `none` no barrier; `half` barriers that shut one half of the road each side; `full` barriers over the whole way; `gate` a gate or a zigzag of railings; `?` you cannot tell. An open barrier stands upright: a mast's shadow 4 to 8 m long, often striped, from a thick short post beside the road; a shut one lies across it, red and white.
- `deck`: what lies between the rails: `asphalt`; `panels` rubber or concrete slabs, dark or pale, with even joints; `planks`; `gravel`; `?`.
- `wide`: [from u, to u, sure] of the road or path where it crosses the tracks; null if not seen.
- `posts`: [u, v, `barrier` / `light` / `sign` / `?`, sure] the foot of each barrier's post and each warning light's or cross's pole beside the way. [] if none is seen.
