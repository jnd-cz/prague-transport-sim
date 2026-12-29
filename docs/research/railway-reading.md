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
open it where April leaves something open (a train in the way, deep shade, a mast's foot), and wherever April shows works on the tracks, the platform or the masts (dug or bare ground, new masts beside old ones, machines, a track taken up).
**`by`**, `april` or `august`: the photo the numbers of a row (set T) or a platform (set P) are read from. It is `april` but where April shows works and August the finished state: then `august`, and the note says what was built. Where both show works go by August and say so.

At the right of each row a cyan line shows which way shadows fall there and how long the shadow of a mast 8.5 m tall is (drawn half as long as it lies on the picture; the ring is its foot). Where the picture says the
shadows' way is not measured, take it from the lamp posts and trees on the photo itself.
`sure` is always one of: `high` you would bet on it and on its place within half a metre; `medium` it is there, its place within a metre and a half; `low` likely.
`q` is `clear`; `partly` (say in `why` what is hidden and where); `unreadable` (you would have to guess; `why` says what hides it: a hall, a bridge, a tunnel, crowns over everything).

**Your file**: `read/<letter>-<batch>.json` in the pictures' folder: {"reader": "A", "batch": "T001", "pictures": [records]}, written with the Write tool and mended with Edit (not by a program). Work in turns of three or four pictures and
save after each turn. At the end hold it to the rules with the check named to you and mend what it names by looking again, not by bending the numbers.
Answer at the end in one line of at most 15 words: the batch, how many pictures, how many unreadable. What you trust least belongs in the records' notes.

## Main tracks (set T, numbers from 1001)

Rows of 120 m along the main line, the tracks running from left to right near the middle, 17 m to either side.

{"n": 1012, "rows": {"a": {"q": "clear", "why": "", "by": "april", "tracks": [[2.1, "concrete", "used", "high"], [-2.0, "wood", "used", "medium"]], "wire": "yes", "supports": [["mast", 12.4, 5.2, "high"], ["portal", 66.0, 7.1, 66.3, -6.8, "medium"]], "over": [[40, 52, "bridge"]], "signals": [["mast", 31.0, -4.6, 5.0, "?", "high"]], "note": ""}, "b": {...}, "c": {...}}, "note": ""}

- `tracks`: every railway track that crosses the line u 60 (the row's middle), from the top down: [v of its middle between the rails, what it lies on, whether in use, sure].
  - What it lies on, by the sleepers' **shape and evenness, not by their colour alone**, as dust and rust brown concrete too:
    `concrete`: each sleeper like the next, equally long, its ends in one straight line, the tint the same from one to the next, be it white, grey or beige; mostly paler than the ballast.
    `wood`: they differ from one to the next: some darker, some paler, ends not in one line, some hardly seen; mostly as dark as the ballast or darker. Under turnouts wood is common beside concrete in the track.
    `slab` a plain pale slab without sleepers; `paved` rails set flush in asphalt, setts or panels; `?` where the sleepers cannot be told one from another (sand, dirt, shade). Not sure between the first two: the likelier one, `low`. The `sure` of a track is that of its sleepers.
  - `used`: clear ballast, the rails' heads bright or evenly dark; `unused`: grown over with grass or bushes, a gap in it, or things lying on it; `?`.
  - Where u 60 is hidden (a bridge, a train, crowns), take the nearest place where the tracks are seen and say so in the note.
- `wire`: a contact wire over the main tracks: `yes`, by its supports or its hairlines; `part` it begins or ends in this row (say where in the note); `no` none of the row's tracks has one; `?`.
- `supports`: everything that stands on the ground and holds the contact wire, from left to right:
  - `["mast", u, v, sure]`: a single mast at the side of the tracks or between them, with an arm out over one track or two. The place is its FOOT.
  - `["portal", u, v, u, v, sure]`: two feet and a beam straight across the tracks between them (a lattice, or one bent tube); the upper foot first. A foot that lies outside the picture is `null, null`: ["portal", null, null, 36.0, -7.6, "high"]. `sure` is that of the feet given.
    **A beam that runs on past a foot to a third one** is a portal for each two feet next to each other, the middle foot in both. Two beams or two poles side by side within 2 m (an anchor's) are ONE portal or mast, its foot between them: say "double at u 41" in the note.
  - From above a mast is a thin pale or grey streak that begins at its foot and leans some way off, all of a picture about the same way, and its shadow a straight dark line exactly the cyan line's way, 6 to 12 m long. **The foot is where streak and shadow meet.**
    A portal's beam is a straight, pale lattice or tube right across the tracks, and its shadow the same again beside it. **The beam lies high up: on the photo it stands aside of its feet by a metre or more**, and so does an arm. Take the feet, not the beam's ends.
  - Masts stand 40 to 70 m apart, those of two tracks often facing each other. **Never write one because one is due by that spacing.**
  - **Not supports**: lamp posts (a small head, no arm over a track), signals (a short pole beside the track, 4 to 6 m, often with a ladder or a cabinet) and signals' gantries (broad and white, boxes on the beam), signs, trees, a power line's pylons, the anchors' guy wires.
- `over`: what covers the tracks: [from u, to u, what]: `bridge` a road, path or railway on a bridge over these tracks; `roof` a hall or a platform's roof; `tunnel` a tunnel's or gallery's mouth and all beyond it; `other`. [] if none. The tracks' own bridge is not one; say "on a bridge" in the note.
- `signals`: each light signal of the railway, from left to right: [kind, u, v, long, faces, sure]; [] if none is seen, as on many rows. Look at both months for them.
  - kind: `mast` on a post of its own beside a track or between two: a head (dark or pale, 0.5 to 1 m, often with a ladder, and a cabinet at the foot) 4 to 7 m up. It holds no wire and has no arm over a track. `gantry` a head on a beam or a bracket
    over the tracks (a broad, pale beam, often with railings and cages): one entry for each head you can tell apart. `dwarf` a small box on the ground or a short post, under 1.5 m, its shadow hardly longer than itself: most of them cannot be told; write only what you are sure is one.
  - u, v: the FOOT on the ground (mast, dwarf), where the streak and the shadow meet; of a head on a gantry where the head appears.
  - long: metres of its shadow, or null. faces: which way its lights point, where the head, its hoods, the ladder or the shadow show it: `left` (towards u 0) or `right`; mostly `?`. Never infer it from the side of the track it stands on.
  - Not signals: supports, lamp posts (a small head on a thin tall post, 8 m and more), boards and signs, cabinets alone. The yellow plates and striped bars on the ground are read by another way: leave them out.
- `note`: short. Which things on the row a later reader should know: a train in the way, works, a track that ends, a signal's gantry.

### The signals alone (batches G and SG)

Main tracks read before the signals were asked for. Write `signals` and nothing else of the row, by the words above: {"n": 1012, "rows": {"a": {"signals": [["mast", 31.0, -4.6, 5.0, "?", "high"]], "note": ""}, "b": {"signals": [], "note": ""}, "c": {...}}, "note": ""}.
Open both months of every picture.

## Sidings and yards (set Y, numbers from 2001)

Rows of 120 m through sidings, yards, works' tracks and spurs: write the same records by the same words as for the main tracks (set T, above). What is different here:

- `tracks`: all of them that cross the line u 60 inside the picture, also where there are eight or more. A track whose rails you cannot see between standing wagons or under grass is still written if both ends of it are seen, with `?` for what is not.
- `wire`: many of these tracks have none, though a main line beside them has. `yes` where any track that crosses the line u 60 inside the picture has one; say in the note which ones have it when not all do.
- `supports`: a wire hung across many tracks from two tall masts on **ropes** and not on a beam is a `portal` too: say "ropes" in the note.
- Yards have tall lighting masts, with a ring or a row of lamps and nothing over the tracks: no supports. Cranes, loading gauges and buffer stops are none either.

## Platforms (set P, numbers from 1)

Rows of 136 m along **one platform**, 15 m to either side: the platform asked for lies under the middle line. Row `b` goes on where `a` ends (the last 6 m of a row are the first 6 m of the next). Other platforms beside it are not asked for.

{"n": 12, "q": "clear", "why": "", "by": "april", "from": ["a", 16.2, "high"], "to": ["b", 88.0, "high"], "edges": ["a", 60.0, -3.1, 3.2, "high", ["track", "track"]], "surface": "paving", "roofs": [["a", 44.0, 3.2, 53.5, 5.8, "high"]], "access": [["b", 20.5, 0.4, "stairs", "medium"]], "note": ""}

- `from`, `to`: the platform's left and right end, [row, u, sure]: where the surface people stand on ends, a ramp down from it not counted. null where it is not seen.
- `edges`: [row, u, lower v, upper v, sure, [what lies below it, what lies above it]]: the platform's two long edges at one place that is clear and typical, best near its middle: the edge along the track (often with a pale or yellow line half a metre to a metre in from it), and at the other side the other track's edge, or the fence, wall,
  slope or grass where the platform ends. `track`: a track runs along that edge, `none`: no track, `?`. null where neither is seen.
- `surface`: what most of it is: `paving` slabs or small paving, pale and even or with joints; `asphalt` dark grey, even; `gravel` loose, brownish or grey, uneven; `grass`; `?`.
- `roofs`: each roof on this platform: [row, u from, v from, u to, v to, sure], the smaller number first: a shelter (3 to 15 m long), a long roof over the platform's middle, a station building's canopy where it covers the platform. A roof that runs over two rows is one entry in each. Not the station building itself. [] if none.
- `access`: each way by which people come onto this platform, one entry where it meets the platform: [row, u, v of that place, what, sure]: `stairs` a stairwell in the platform (a dark or stepped opening with walls) or steps at its edge; `ramp` a slope, down into an opening or down from the platform's end or side to the ground or street;
  `lift` a small square tower with a flat roof; `level` a path that comes onto it without a slope, over the tracks at the rails' height or from a street or forecourt beside it; `?` a gap in the fence or an opening whose kind you cannot tell. Only what you see an opening, a slope or a path of: no guesses here. [] if none is seen.
- `note`: short: a second platform behind it, works, a train that hides an edge, an old platform beside the new one.
- Where no platform is there at all: `from`, `to` and `edges` null, and the note says what is there instead.

## Level crossings (set X, numbers from 3001)

One place 60 m along the tracks and 36 m across, April above and August below. The tracks run from left to right, a road or a path crosses them near u 30.
Where a path runs beside the road (its pavement), read the road and say in the note that there is a path, on which side and whether it has a barrier of its own.

{"n": 3012, "q": "clear", "why": "", "way": "road", "tracks": 2, "barrier": "half", "deck": "panels", "wide": [26.0, 33.0, "high"], "posts": [[24.6, 6.2, "barrier", "medium"]], "note": ""}

- `way`: `road` a carriageway for cars; `foot` a path for people or bicycles; `none` nothing crosses here any more; `?`.
- `tracks`: how many tracks it crosses.
- `barrier`: `none` no barrier; `half` barriers that shut one half of the road each side; `full` barriers over the whole way; `gate` a gate or a zigzag of railings; `?` you cannot tell. An open barrier stands upright: a mast's shadow 4 to 8 m long, often striped, from a thick short post beside the road; a shut one lies across it, red and white.
- `deck`: what lies between the rails: `asphalt`; `panels` rubber or concrete slabs, dark or pale, with even joints; `planks`; `gravel`; `?`.
- `wide`: [from u, to u, sure] of the road or path where it crosses the tracks; null if not seen.
- `posts`: [u, v, `barrier` / `light` / `sign` / `?`, sure] the foot of each barrier's post and each warning light's or cross's pole beside the way. [] if none is seen.
