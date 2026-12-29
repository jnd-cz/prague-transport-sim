# Reading the bus routes' stops from pictures (#1603)

The instructions each reader of `tools/trolleybus_reading.py --bus`'s pictures has, as given. The readers know nothing of each other. The method is the
trolleybus stops' ([trolleybus-reading.md](trolleybus-reading.md), set H); what differs is marked in
[bus-stop-reading-2026-12.md](bus-stop-reading-2026-12.md), which also says what was found and how far it can be trusted.

## The task

You look at orthophoto pictures of bus stops in Prague and write down what is there. An honest gap is worth more than a guess.
Read the pictures yourself with the Read tool and read the metres off the rulers and the yellow dots (each 5 m) by eye, to 0.3 m or so. No scripts, no crops, no enlargements, no arithmetic on
pixels; do not look into the repository, nor for other sources. Open only the pictures named to you, this file and your own file.

`NNNNN.jpg` shows one stop twice: **April 2026 above** (sharper, trees mostly bare), **August 2026 below** (harder light, trees in leaf, shadows pointing another way, cars and buses elsewhere).
84 m of the street, 15 m to either side; the bus that calls here drives **to the right**, so its kerb, its bay and its shelter are normally **below** the middle. `u` is metres from the left edge (0 to 84), `v` metres up from the
middle (15 at the top, -15 at the bottom). The front end of the stop is usually somewhere between u 30 and u 70; its place is not marked, and the stop of the other way across the street (above the middle) is not asked for.
`NNNNN.lift.jpg`, where there is one, is April with the shade taken out (bluish, grainy): open it where April lies in shade.

**Which of the two photos.** Go by April. Use August to see what April hides (a parked bus, shade) and to tell a standing thing from a passing one. Where the stop itself differs between the two, look first whether one of them shows **works under way** at the stop: a fence, dug or bare ground, a pad without its shelter, machines, cones, the road closed, a post or a stop
set up beside for the time being. Then go by the **other** photo, which shows the stop whole, and write `changed` `works`: a post or a shelter moved aside for the works is not the stop's. Where both show a whole stop and August's is another
(the kerb, the bay, the shelter, the paint or the post was built, moved or taken away, or April has no stop yet), go by **August**: it is the later one, `changed` `yes`. `by` says which photo your numbers are read from.

At the right of each photo a cyan line shows which way shadows fall there and how long the shadow of a mast 8.5 m tall is (drawn half as long as it lies on the picture; the ring is its foot). Where the picture says the
shadows' way is not measured, take it from the lamp posts and trees on the photo itself.
`sure` is always one of: `high` you would bet on it and on its place within half a metre; `medium` it is there, its place within a metre and a half; `low` likely.
`q` is `clear`; `partly` (say in `why` what is hidden and where); `unreadable` (you would have to guess; `why` says what hides it: a roof, a bridge, a tunnel's mouth, crowns over everything).

Where there are two stops for buses that drive to the right (one behind the other, at a terminal, or an island beside the pavement), read the one whose front end lies nearest u 50 and say in the note that there is another and where.
A stop is found by something of its own: its paint, a shelter, a ribbed strip at the kerb, a pocket, or a post that stands where one of these is. A bare kerb with lamp posts is none.
Where you find no stop for buses that drive to the right at all, write `stand` `?`, everything else null or [], and say so in the note: do not take the stop across the street instead.

## One record a picture

{"n": 10012, "q": "clear", "why": "", "by": "april", "changed": "no", "stand": "bay", "bay": [6, 18, 44, 55, "high"], "kerb": [-5.2, "high"], "paint": [16, 48, "high"], "shelters": [[30.5, -9.6, 34.6, -8.0, "high"]], "sign": [46.2, -6.0, "low"], "buslane": ["no", "no"], "note": ""}

- `by`: `april` or `august`, the photo your numbers are read from.
- `changed`: `no` the stop is the same in both; `yes` both show a whole stop and it differs (say in the note what: "bay built by August", "shelter gone"); `works` one of them shows works under way at the stop and `by` is the other
  (say in the note which and what: "August: the platform fenced, a post set aside at u 47"); `?` one of the two does not show it.
- `stand`, where the bus stands: `lane` in the running lane at the kerb; `bay` in a pocket beside the running lane; `buslane` at the kerb in a bus lane; `island` at a platform between lanes or beside tram tracks; `road` on a loop, terminal or station of its own for buses, off the street; `?`.
  - A **pocket** is there where the kerb at the stop is set back by a metre or more from its line before or after the stop, however shallow beyond that, or where the bus stands in a strip of its own beside the running lane that a line marks off (the kerb may then be straight). It is often paved in setts or concrete, paler than the lane's asphalt: such a pale strip between the lane and the pavement, as long as a bus or two, is the pocket and not the pavement.
  - In a street say `lane`, `bay`, `buslane` or `island` by where the bus stands, also where the whole street is for buses; `road` is for a turning loop, a terminal or a station.
- `bay`: with `bay` only, else null: [where the pocket begins to open, where it is full deep, where it stops being full deep, where it has closed, sure], growing u. A pocket that runs on into a junction or past the picture's edge ends at 0 or 84: say so in the note.
- `kerb`: [v, sure] of the edge passengers board from, at the stop; null if not seen. A reddish or pale ribbed strip along an edge, 0.4 m wide and a bus long, lies on the platform right at that edge.
- `paint`: [from u, to u, sure] of the stop's own marking on the road (yellow zigzag, a yellow or white box, BUS written in it); null if none is seen.
- `shelters`: each roof you see on the stop's own platform: [u from, v from, u to, v to, sure], the box of its ROOF, smaller number first. From above: a pale, grey, green or glassy rectangle 1.2 to 3 m deep and 3 to 15 m long with a shadow of its own, close to the kerb. Kiosks, cars, house canopies and roofs over stairs or a subway's mouth are none. [] if none is seen.
- `sign`: [u, v, sure] the FOOT of the stop's post: a thin pole with a shadow of 2.5 to 4 m, often with a red top, by the kerb near the front end of the stop. Where you see the stop's front end and one or more such thin posts within some 8 m of it
  but cannot tell which is the stop's, give the likeliest as `low`: a guess with its place is worth more than none. null only where no such post is seen there, or the front end itself is not in the picture or not found.
- `buslane`: [before the stop, after it]: `yes` a lane with BUS painted or a bus lane's broad line on the way the bus comes from / goes to within the picture; `no` you see the lane and it is an ordinary one; `?`.

## A second picture (numbers from 15001)

Only for the batches named R. The first picture of such a stop did not show it, cut it at an edge, or its reader took another stop. The title of each photo says where the timetable has this stop's point (`u`, `v`): **go by it**.
The stop to read is the one at that point:
- the point may lie some tens of metres behind or before the stop's post on the same kerb. Where nothing marks a stop at the point itself and a stop with paint, a shelter or a pocket lies along the point's kerb in the picture, that is the stop: read it,
  and say in the note how far the point lies from its front end. Where the title says the picture lies further on or back, the first picture cut that stop at its edge, and the point lies well behind or before it;
- also where it lies above the middle: the bus may then drive there the other way than the picture says. Read that stop's kerb, shelter, paint and post all the same, and say so in the note;
- also where nothing but a post marks it. At a bare kerb write `lane` (or what the kerb shows) and give the likeliest thin post within some 10 m of the point as `low`; `paint` null, `shelters` [].
Write `stand` `?` only where the point lies at no road's edge, or where a roof, a bridge or crowns hide the place in both photos (then `q` is `unreadable`). Everything else is as above.

## Your file

`read/<letter>-<batch>.json` in the pictures' folder: {"reader": "A", "batch": "H001", "pictures": [records]}, written with the Write tool and mended with Edit (not by a program). Work in turns of three or four pictures and
save after each turn. At the end hold it to the rules with the check named to you and mend what it names by looking again, not by bending the numbers.
Answer at the end in one line of at most 15 words: the batch, how many pictures, how many unreadable. What you trust least belongs in the records' notes.
