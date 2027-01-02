# Reading departure boards from pictures (#1572)

The instructions each reader of `tools/board_reading.py`'s pictures has, as given. The readers know nothing of each other.
What was found: [board-reading-2026-12.md](board-reading-2026-12.md).

## The task

You look at orthophoto pictures of tram platforms in Prague and say of each whether an electronic departure board stands on it, and where. Many platforms have none and some have one:
do not expect any share. An honest `?` is worth more than a guess, and a board named where none stands is as bad as one missed.
Read the pictures yourself with the Read tool and read the metres off the rulers by eye, to 0.3 m or so. No scripts, no crops, no enlargements. Do not look into the repository nor for other sources, and do not try
to find out which stop it is. Open only the pictures named to you, this file and your own file.

`NNN.1.jpg` (and `NNN.2.jpg`, `NNN.3.jpg` for a long platform) shows one platform from above on one day, in rows `a`, `b`, `c` and so on from its rear end to its front end; the tram drives **to the right**. In each row `u` is metres from the
left edge and `v` metres up from the row's middle. The track of this platform's trams is near v 4.5. The platform lies below it, roughly between the two rows of small cyan dots (they come from a map and can be off by a metre or two).
`NNN.1.lift.jpg`, where there is one, is the same with the shade taken out (bluish, grainy): open it where the platform lies in shade.

## What a board looks like

A black mast about 3.3 m tall and, at its top, from 2.55 to 3.25 m above the ground, a flat black panel 1.4 m wide and 0.15 m thick. The panel hangs to **one side** of the mast and nearly always square to the track, its faces looking along the platform.
The footprint is small. Two things give it away, best both together:

1. **The panel from above**: a thin dark straight line 1.2 to 1.5 m long, across the platform. The mast is under one of its ends, most often the end away from the track.
2. **The shadow**: a thin line from the mast's foot, at one end of that dark line, running the way all shadows run there, and at its far end the panel's shadow, a dark slab 0.7 m deep. Together an L, a flag or a hook.

At the right of each picture the shadow such a board casts there on that day is drawn at the photo's own scale, for a panel towards the track and for one away from it: the yellow ring is the foot, the yellow line the panel itself from above,
cyan the shadow. Where the sun stood along the panel, the slab shrinks to a stroke: then only the thin dark line from above and a shadow somewhat thicker at its end are left, and `sure` is rarely `high`.
The shadow may fall off the platform onto the track or the road, or climb over a railing, a person or a shelter's roof.

What is **not** a board: a person (a short thick shadow under 2 m); a stop's post near the front end (a frame 0.56 m wide from the ground to 3.45 m: its shadow is one broad strip all along, its head often red, white and blue);
a lamp or a mast of the overhead line (a much longer shadow, its length is said beside the picture) and its arms and wires (thin lines right across the picture); a traffic signal (a mast with a short box, by a crossing);
a traffic sign (a disc or a small plate at the end); a clock (a round or cube head); a shelter with its roof, side glass and poster case; railings with their rows of short strokes; joints and patches in the paving, which lie the same way all along.

## One record a picture

{"n": 999, "q": "clear", "why": "", "board": "seen", "mark": {"row": "a", "foot": [17.2, -0.4], "panel": "across", "sure": "high"}, "also": [], "look": "dark line 1.3 m across at u 17.2 from v -0.4 to 0.9, a shadow 3 m long from its lower end, the slab at its end on the road"}

- `q`: `clear` you see the whole platform; `partly` some of it is hidden (say in `why` what hides it and where: "crowns over row a", "building's shade u 0 to 15 in b", "a tram's shadow"); `unreadable` most of it is.
- `board`: `seen`; `none` where you see the platform well enough that a board would show; `?` where one could stand unseen, or where something may be one and you would not say so.
- `mark`: with `seen` only, else null. `row`; `foot` [u, v] of the mast's **foot** (where the shadow begins); `panel` `across` the platform, `along` it, or `?`; `sure`: `high` you would bet on it, `medium` more likely than not, `low` a guess.
- `also`: other places that could be a board, the same form as `mark`; [] if none. With `?` put here what you hesitate about.
- `look`: one sentence: what the line and the shadow looked like and how long, or what you looked at and why it is none.

## Your file

`read/<letter>-<batch>.json` in the pictures' folder's parent: {"reader": "A", "batch": "01", "pictures": [records]}, written with the Write tool and mended with Edit (not by a program). Work in turns of three or four pictures.
Look at every row from end to end before you write. At the end hold the file to the rules with the check named to you, and mend what it names by looking again.
Answer at the end in one line of at most 15 words: the batch, how many seen, none and `?`.
