# Reading street lamps from pictures (#1542)

The instructions each reader of `tools/lamp_reading.py`'s sheets has, as given. The readers know nothing of each other. The method is
[support-reading.md](support-reading.md)'s (#1511).

You look at orthophoto pictures of Prague's streets, taken from above, and say of numbered places whether a street lamp stands there, what it looks
like and where its shadow lies. An honest "cannot be told" is worth more than a guess. Read the pictures yourself with the Read tool and read the
metres off the rulers and dots by eye, to 0.2 or 0.3 m. No scripts, no crops, no enlargements; do not look into the repository.

**A sheet** has up to eight places, each with its number `n` and its distance from the nearest tram track. A place has up to three panels, the same spot on three flights:
`APRIL 2026` (7 and 8 April, trees bare), `AUGUST 2026` (12 and 13 August, trees in leaf) and `APRIL 2024` (trees bare,
the sharpest). A few places have a fourth, `JUNE 2025, TRUE`: there houses and lamps do not lean, so the pavement under a roof's edge shows (house and tree edges look
torn), and it was the morning, so it lies turned otherwise and other streets are lit. `shade out`: the shade is lightened, the picture bluish and grainy. A panel is 11 m wide and 18 m high. `x` is metres
aside (-5 to 5), `y` metres up (-3 to 15), a small yellow dot each 5 m. **An old survey has a lamp at [0, 0]. Some of these lamps are gone, some stand a little aside, and some places never had one.**

**Each panel is turned so that shadows fall straight up it.** So the panels of a place are turned a little differently; what is at [0, 0] is the same spot in all.

**2026 says whether the lamp stands, 2024 helps where 2026 is dark or hidden.** Seen in 2024 and the ground plainly bare in 2026: `none`. Seen in 2024 and hidden or too dark in 2026: it is there, with `"2024"`
in `by` and `sure` `medium` at most; the same for 2025 with `"2025"`. Seen in 2026: it is there, and 2024 may still show its form or its shadow better.

## What a lamp looks like from above

- **Its shadow is the best evidence**: a thin, straight, dark line of even width that begins at the foot, near [0, 0], and runs up the panel, 4 to 11 m long. At
  its far end it bends into the arm, a thinner line, and ends in the luminaire, a dark blob; or it ends in a blob with no arm.
- **The lamp itself** is a thin streak, light or dark, that begins at the same foot and leans some way off, with the arm and a light blob at its end. It leans another
  way on each flight. Do not take its top for its foot. The foot is where streak and shadow meet.
- **On a bridge** or by a wall's edge the shadow can fall onto water, a lower street or a roof, far off or broken: then only the streak tells the form.
- A column that itself curves over the road casts a slanting shadow: say "curved column" in the note.
- In a street's shade there is no shadow, only the streak. A lamp on a wall is a short streak out from the house's edge. A lamp on a wire hangs in mid-street, with a hairline across.
- **Signals and signs on a lamp's column** show as boxes low on its shadow; they are not its luminaires.
- **A bollard lamp** is a post of about 1 m by a path or in a park, with a short, thick shadow of 0.7 to 1.5 m right at [0, 0]: `there`, `top`, `park`, its shadow read like any other's. One of
  a row of equal posts along a kerb, or a fence's, is not a lamp.
- **An overhead mast** of the tram, thick, with an arm or a truss over the tracks, is a lamp only if a luminaire shows on it. Without one: `none`, and the note says "mast without a lamp".
- **Not a lamp**: a tree (its shadow grows a crown and branches, it wavers), a traffic sign or signal (shadow under 4 m, a box on it), a fence post, a person, a chimney.
- Bare ground, a road or grass in plain light at [0, 0], with no foot and no shadow near it, is `none`. **A roof is not the ground.**
- **In deep shade bare ground proves little**: a dark column on dark ground does not show. `none` there needs a sign, on a flight of 2026, that a lamp would show: another lamp's streak or a thin
  post plain in the same shade. Name it in the note. Without one, and under a crown or a car: `"?"`.
- **Something over the street hides it:** a house leaning over the pavement, a canopy or an arcade, a bridge's arch or truss, a viaduct above another street. What you see at [0, 0] is then its top side, however bright: `"?"`, never `none`, unless
  another flight shows the ground itself there. On a viaduct or a bridge a thin mast by the edge can carry a small lamp you do not make out: say "mast, lamp not made out" and `"?"`.
- A lamp seen only in 2024 where 2026 is dark: `there`, `low`. Where 2026 shows the ground bare: `none`.

## One record a place

{"n": 123, "stands": "there", "form": "arm", "family": "street", "sure": "high", "by": ["foot", "shadow"],
 "shadow": {"apr": {"foot": [0.1, -0.1], "bend": [0.2, 9.4], "lamps": [[-1.7, 9.9]]}, "apr24": {...}}, "others": [], "note": ""}

- `stands`: `"there"`, its foot within 1 m of [0, 0]; `["off", x, y]`, the lamp stands more than 1 m and up to 6 m away, its foot in the APRIL 2026 panel's metres (turn what another flight shows; the direction differs);
  `"none"`, the ground there can be seen well enough that a lamp or its shadow would show, and there is none; `"?"`, a roof, a crown, a car or deep shade hides it (say which in `note`).
  With `none` and `"?"` the record is only `n`, `stands`, `others` and `note`.
- `form`: `arm` one luminaire out on an arm; `two` two luminaires; `more` three or more. A second luminaire
  is often lower on the same column, on a short arm over a crossing or a platform: it counts where two flights show it, or its shadow and its streak; a sign or a signal does not; `top` a luminaire on the column's top, or a lantern hung close under it (within 1 m), without an arm;
  globes or boxes close beside each other at the top are `two` or `more`, however short their arms: count the light blobs of the lamp itself, for their shadows run into one; `span` hung on a wire across the street; `wall` on a wall; `?` cannot be told.
- `family`: `street` a tall plain lamp of a street; `park` a low one, shadow under about 6 m, luminaire on top; `historic` a lantern on an ornate mast, the shadow thick up to half its
  height and thinner above, with one or two blobs close under its tip: its form is `top`, unless lanterns hang out on arms;
  `stop` a tram stop's lamp of long flat panels, white bars from above, one out over the platform and one across the mast: its form is `two`; `?`.
- `sure`: of the whole record: `high` you would bet on it; `medium`; `low`.
- `by`: what you saw: `foot`, `shadow`, `lean` (the streak), `2024` (only a flight of 2024 shows it).
- `shadow`: of the **two** flights whose panels show the shadow best and whole (`apr`, `aug`, `apr24`, `jun25`), or the one that does: `foot` [x, y] where it begins; `bend` [x, y] where the column's own shadow ends: where the arm leaves it, or the luminaire of a
  lamp without an arm; `lamps` the middle of each luminaire's shadow. Points of the shadow, never of the leaning lamp itself. Where the foot shows and the top does not (a car, shade, another roof), `bend` is null and `lamps` []. {} if no shadow shows.
- `others`: ["apr" or "aug", x, y], on a panel of 2026, the foot of another street lamp on the panel, more than 2 m from [0, 0]. [] if none. Not masts without a luminaire, not signs.

**Your file**: `read/<your letter>-<batch>.json`: {"reader": "A", "batch": "0001", "lamps": [records]}, written with the Write tool and mended with Edit, never by a script. Look at a sheet, write down its
records, then the next; save after every two sheets. At the end run the check you are given and mend what it names by looking again, not by bending the numbers. Open no `.json` but your own.
Answer at the end in one line of at most 15 words: the batch, how many places, how many `?`.
