# Reading the trolleybus routes from pictures (#1543)

The instructions each reader of `tools/trolleybus_reading.py`'s pictures has, as given: the common part and the part of its own set. The readers know
nothing of each other. What they found, and how far it can be trusted: [trolleybus-reading-2026-12.md](trolleybus-reading-2026-12.md).
The routes' junctions are read by [junction-reading.md](junction-reading.md), unchanged.

## For every set

You look at orthophoto pictures of streets in Prague that trolleybuses use and write down what is there. An honest gap is worth more than a guess.
Read the pictures yourself with the Read tool and read the metres off the rulers and the yellow dots (each 5 m) by eye, to 0.3 m or so. No scripts, no crops, no enlargements, no arithmetic on
pixels; do not look into the repository, nor for other sources. Open only the pictures named to you and your own file.

Two flights: **April 2026** (sharper, trees mostly bare) and **August 2026** (harder light, trees in leaf, shadows and leaning masts pointing another way).
Which of the two is named first in your task is the one to go by. On some streets the trolley wire was only finished in June 2026: there August is first, and April shows the building site.

At the right of each photo a cyan line shows which way shadows fall there and how long the shadow of a mast 8.5 m tall is (drawn half as long as it lies on the picture; the ring is its foot).
`sure` is always one of: `high` you would bet on it and on its place within half a metre; `medium` it is there, its place within a metre and a half; `low` likely.
`q` is `clear`; `partly` (say in `why` what is hidden and where); `unreadable` (you would have to guess; `why` says what hides it).

**The trolley wire**: for each way of driving a PAIR of hairlines 0.6 m apart over the lane, along the street, light over dark ground, their shadow a pair of dark hairlines aside. With both ways wired there are two pairs. A tram's contact
wire is a single one over each track. Hairlines are often seen only over dark, even ground; cables between lamp posts are single and hang in a bow. Where a pair is not seen but masts with arms over the lane stand
on both sides of the spot, the wire goes on.

**Your file**: `read/<letter>-<batch>.json` in the pictures' folder: {"reader": "A", "batch": "W01", "pictures": [records]}, written with the Write tool and mended with Edit (not by a program). Work in turns of three or four pictures and
save after each turn. At the end hold it to the rules with the check named to you and mend what it names by looking again, not by bending the numbers.
Answer at the end in one line of at most 15 words: the batch, how many pictures, how many unreadable. What you trust least belongs in the records' notes.

## The wire's supports (set W)

`NNNN.jpg`: 54 m of a street, the route running from left to right near the middle; 22 m to either side. `u` is metres from the left edge (0 to 54), `v` metres up from the middle (22 at the top, -22 at the
bottom). `NNNN.other.jpg` is the other flight. `NNNN.lift.jpg`, where there is one, is the first flight with the shade taken out (bluish, grainy). Open the other flight wherever something is unclear: the foot is what both photos share. A pole that stands in only one of the two flights: write what the flight named first shows and say so in the note.

What a support looks like from above:
- **Its shadow is the best evidence**: a straight, thin, dark line exactly the cyan line's way, 6 to 10 m long, of even width; an arm or a lamp shows at its far end as a bend or a branch. **The foot is where the shadow begins.**
- **The mast itself** is a thin streak, light or dark, that begins at the same foot and leans some way off, 0 to 4 m long, all masts, lamps and house fronts of a picture about the same way. Do not take its top for its foot. Where streak and shadow lie aside of each other the foot
  is their common point. Where they lie in one line, look which way the others lean, or at the other flight.
- **An arm** is a thicker straight bar from the mast out over the lane, often over both ways of driving. **A cross wire** (span) is a hairline straight across the street from mast to mast or to a house front.
- **Not supports**: traffic lights and signs (shadow under 5 m), trees (the shadow grows a crown), fence posts, people. A lamp post (its shadow ends in a bend or a lamp's blob) that a wire or an arm runs from to the trolley wire is a mast `with` a lamp; one without is a `pole` `with` a lamp.
- On a bridge the deck lies 1 to 3 m off its place on the photo. Write what you see; the note says "on a bridge".
- In deep shade there is no shadow: say less there. Masts stand 20 to 40 m apart. **Never write a support because one is due by that spacing.** Where a tram runs in the same street, its masts and gates count when a wire or arm of the trolleybus's may hang on them; say in the note which wire you saw on them.

One record a picture:

{"n": 12, "q": "clear", "why": "", "wire": [[0, 54, "both"]], "ends": [], "supports": [...], "loose": [...], "nodes": [], "note": ""}

- `wire`: the picture from u 0 to 54 without gaps, [from, to, over which ways]: `both` ways of driving; `along` only the way that drives to the right (it lies below the middle, the lower lane); `against` only the way that drives to the left; `none` no trolley wire; `?` you cannot tell. A street that runs one way has `along` or `against`.
  Say by the wire itself, its shadow or the masts' arms; what you went by in the note where it is not the wire.
- `ends`: [u, v, what, sure] where the pair visibly begins or stops: `start` it begins there for a trolleybus driving that way (a board or a funnel under the wire may show), `end` it stops, `gap` a short break, `branch` it forks (a frog) or another pair crosses. [] if none, which is usual.
- `supports`, from left to right, everything that holds the trolley wire, and every other tall pole of the street: {"id": 1, "k": "mast", "at": [u, v], "hold": "arm", "by": ["foot", "shadow"], "sure": "high", "with": ["lamp"], "note": ""}
  - `k`: `mast` a pole from which an arm or a wire leads to the trolley wire; `gate` two feet and a beam across (`at` one foot, `to` the other); `pole` any other tall pole (shadow of 6 m or more) as far as the houses' fronts: no wire or arm to the trolley wire seen.
  - `at`: its FOOT on the ground, not its top.
  - `hold`: `arm` a bracket arm; `both` a mast between the ways with an arm to each side; `span` a wire across; `arm+span`; `beam` a gate's; `?` a pole's.
  - `by`: what you saw: `foot`, `shadow`, `lean` (the mast's own streak), `wire` (an arm or a wire that ends there); add `august` where the OTHER flight settled it, whichever that is. A mast known by its wire alone is `low`.
  - `with`: `lamp`, `signal`, `sign`; [] if none seen.
- `loose`: [u, v, u, v] the two ends, as far as you see them, of each cross wire over the street that runs to no support you listed at one end or both: a house's front holds it, or something you do not see. [] if none.
- `nodes`: [u, v, sure] where a cross wire ends in the air on two other wires. [] if none, which is usual.

## What a mast holds (set M)

`holds/MNNN.jpg` is one mast, in a magenta ring round its foot, on both flights side by side; `MNNN.lift.jpg`, where there is one, is the same with the shade taken out (bluish, grainy). It shows 20 m along the street, 34 m across it. One question: **how does this mast hold the trolley wire?**

- `arm`: a bracket arm. A straight bar from the mast's top out over the lane, thicker and more even than any wire, 3 to 9 m long, and **it ends over the road**: past the last pair of trolley wires nothing goes on. A thin stay may run above it to the same end. Its shadow is a bar too, that branches off the far end of the mast's shadow.
- `span`: a cross wire. A hairline from the mast's top **right across the road**, past the trolley wires, to a mast or a house front on the other side. No bar.
- `both`: a mast between the two ways with an arm to each side. `arm+span`: an arm and, besides, a wire from the mast's own top that goes on across, or slantwise to another mast (a fan of thin wires at a bend or a junction). A wire that only passes by the mast is not its own: see that it starts at the top.
- `none`: the mast is seen well and nothing leads from it to the trolley wire. `?`: you cannot tell. Both with a note.

The mast leans on the photo, away from its foot: the arm or the wire starts from its **top**, up to 4 m from the ring. Follow it from there to its other end and say what is at that end: that decides between `arm` and `span`, not how it looks at the mast. A lamp's arm is short (1 to 3 m), ends in a lamp and holds no wire.
Look at both flights; where they differ, the clearer one counts. Neither answer is the usual one: do not lean on what the masts before were. A neighbour's picture may show the same wire: judge each mast by its own picture, and say in the note where a neighbour's says otherwise. A traffic light's post with nothing to the trolley wire is `none`.

`{"reader": "M", "batch": "M01", "masts": [{"m": 12, "hold": "arm", "sure": "high", "note": "ends over the far lane"}]}` into `holds/read/<letter>-<batch>.json`. `sure`: `high` the bar or the wire is seen to its other end; `medium` its kind is seen, not its end; `low` a guess.

## Streets thought to have no wire (set N)

`NNNN.jpg` holds up to three rows, `a` at the top, `b`, `c`: 125 m of a route each, from left to right, 16 m to either side. Trolleybuses are thought to run on their batteries here. Is that so? Look along each row for a pair of hairlines or their shadows and for masts with an arm out over the lane.

{"n": 1003, "rows": {"a": {"q": "clear", "why": "", "wire": [], "masts": [], "note": ""}, "b": {...}, "c": {...}}, "note": ""}

- `wire`: [from u, to u, sure] of each stretch with a trolley wire; [] where there is none. Say in the note what you went by.
- `masts`: [u, v, sure] the foot of each mast that holds a trolley wire. No lamp posts, no tram's masts without a trolley wire: a word in the note is enough for those. [] if none, which is what is expected, and no reason to write it unseen.

## Stops (set H)

`NNNN.jpg` shows one stop twice: the flight to go by above, the other below. 84 m of the street, 15 m to either side; the bus that calls here drives **to the right**, so its kerb, its bay and its shelter are normally **below** the middle. `u` is metres from the left edge, `v` metres up from the middle. The front end of the stop is somewhere between u 35 and u 70;
its place is not marked, and the stop of the other way across the street (above the middle) is not asked for. Where there are two stops for buses that drive to the right (at a terminal, or an island beside the pavement), read the one nearer the middle and say in the note that there is another and where. `NNNN.lift.jpg`: the first flight with the shade taken out.

{"n": 2012, "q": "clear", "why": "", "stand": "bay", "bay": [6, 18, 44, 55, "high"], "kerb": [-5.2, "high"], "paint": [16, 48, "high"], "shelters": [[30.5, -9.6, 34.6, -8.0, "high"]], "sign": [46.2, -6.0, "low"], "buslane": ["no", "no"], "wire": "yes", "note": ""}

- `stand`, where the bus stands: `lane` in the running lane at the kerb; `bay` in a pocket set back from the running lane; `buslane` at the kerb in a bus lane; `island` at a platform between lanes or beside tram tracks; `road` on a road or loop of its own for buses; `?`.
- `bay`: with `bay` only, else null: [where the pocket begins to open, where it is full deep, where it stops being full deep, where it has closed, sure], growing u. A pocket that runs on into a junction or past the picture's edge ends at 0 or 84: say so in the note.
- `kerb`: [v, sure] of the edge passengers board from, at the stop; null if not seen.
- `paint`: [from u, to u, sure] of the stop's own marking on the road (yellow zigzag, a yellow or white box, BUS written in it); null if none is seen.
- `shelters`: each roof you see on the stop's own platform: [u from, v from, u to, v to, sure], the box of its ROOF, smaller number first. From above: a pale, grey, green or glassy rectangle 1.2 to 3 m deep and 3 to 15 m long with a shadow of its own, close to the kerb. Kiosks, cars and house canopies are none. [] if none is seen.
- `sign`: [u, v, sure] the FOOT of the stop's post: a thin pole with a shadow of 2.5 to 4 m, by the kerb near the front end of the stop. Often it cannot be told from other posts: then null, or `low`.
- `buslane`: [before the stop, after it]: `yes` a lane with BUS painted or a bus lane's broad line on the way the bus comes from / goes to within the picture; `no` you see the lane and it is an ordinary one; `?`.
- `wire`: a trolley wire along the whole stop, over the bus's place or over the lane right beside it, so that a bus standing there can keep its poles up: `yes`; `part` it begins or ends within the stop; `no`; `?`.

## Loops and terminals (set L)

`NNNN.jpg` and `NNNN.other.jpg`: 130 x 110 m where trolleybus trips begin or end, NORTH UP; `u` metres from the left edge (0 to 130), `v` metres up from the middle (55 at the top, -55 at the bottom).

{"n": 3004, "q": "clear", "why": "", "form": "loop", "in": [12, -40], "out": [20, 38], "way": [[12, -40], [30, -20], ...], "stands": [[40, -10, 58, -4, 3.2, "high"]], "platforms": [...], "shelters": [...], "masts": [[44, -13, "high"]], "wire": "yes", "note": ""}

- `form`: `loop` a turning road of its own; `stands` a bus station with several stands side by side or behind one another; `street` buses turn or end in the ordinary street; `roundabout`; `block` they go round a block of houses; `yard` a depot or closed yard; `?`.
- `in`, `out`: where the buses' way comes into the loop or the stands from the street and where it leaves them; null where there is none or it lies outside the picture.
- `way`: the middle of the way a bus drives through from `in` to `out`, a point each 10 to 20 m and at every bend. [] where the picture does not show which way.
- `stands`: each place where buses stand: one entry for each MARKED bay, and one for each stretch of kerb where they stand without marks between them, the whole stretch as one however long: do not divide it into bus lengths.
  [u, v, u, v the two ends of its middle line, m wide, sure]. `high` only where a mark, a bay or a standing bus shows it. A stop in the ordinary street counts, a tram's platform with no bus at it does not.
- `platforms`: each raised or paved platform for passengers: the same form. `shelters`: each roof on them: the same form, the ends of the roof's middle line and its depth.
- `masts`: [u, v, sure] the foot of each mast that holds a trolley wire here, as far as you see them; one that you cannot tell from a tram's or a lamp's is `low`.
- `wire`: over the stands and the way through: `yes`, `part` (say in the note which), `no`, `?`.
