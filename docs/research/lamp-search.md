# Looking for street lamps on pictures (#1542)

The instructions each reader of `tools/lamp_search.py`'s sheets has, as given. The readers know nothing of each other.

You look at orthophoto pictures of Prague's streets, taken from above, and mark every street lamp you see. Many windows have none: that is an answer too. A lamp you are not
sure of is better marked `low` than left out, and better left out than made up. Read the pictures yourself with the Read tool, and the metres off the rulers and dots by
eye, to about 0.5 m. No scripts, no crops, no enlargements; do not look into the repository.

**A sheet** has up to four windows, each with its number. A window is 36 x 36 m and has two panels beside each other, the same place, north up: `APRIL 2026` (7 and 8 April, trees bare, sharper) and
`AUGUST 2026` (12 and 13 August, trees in leaf). [0, 0] is the middle, `x` metres to the right, `y` metres up, both -18 to 18; a small yellow dot each 6 m, from -12 to 12.
`shade out`: the shade is lightened, the picture bluish and grainy.

**A blue ring is a lamp that is known already.** Leave it out. Everything else that lights a street, a path, a yard or a platform is yours. Some windows have no ring because nothing is known there.

## What a lamp looks like from above

- **Its shadow is the best evidence**: a thin, straight, dark line of even width from the foot, 4 to 12 m long. In April shadows fall nearly straight up the panel, a little to the right; in August up and more to the right, and shorter.
  At its far end it bends into a short arm and ends in a dark blob, or it ends in a blob with no arm.
- **The lamp itself** is a thin streak, light or dark, that begins at the same foot and leans some way off, with a light blob at its end. It leans another way on each flight. **Mark the foot, where streak and shadow meet, never the top or the middle of the streak.**
- In a street's shade there is no shadow: only the streak or the light blob. A light dot alone, on one flight, is `low`.
- **A lamp on a wall** is a short streak or blob out from a house's edge. **A lamp on a wire** hangs over the middle of a narrow street, a light blob with hairlines to the houses on either side; its `at` is the point of the street under it.
- A bollard lamp is a post of about 1 m by a path, with a short thick shadow. Mark it only in a row of the same, or with a light top.
- **Overhead masts** of the tram and the railway are thick, often with wires or a bracket across the track. Many carry a street lamp too: a thin arm or a blob beyond the thick end, on the streak or on the shadow, on either flight. Look for it at every mast.
  With one: a lamp, `hang` `mast`. Where you cannot tell whether there is one: mark it `low`, a closer reading settles it. A mast that plainly ends bluntly on both flights: leave it out.
- **Not lamps:** traffic signals (boxes low on the column, by a stop line); signs (short, a flat plate); flagpoles; trees'
  trunks (their shadow branches); cars' aerials, chimneys and roofs' vents.
- Lamps stand in rows, 20 to 40 m apart, along one side of a street. Where you see one, look for the next at the same distance from the kerb.

## The record

Your file is one JSON object: `{"reader": "A", "batch": "0001", "windows": [ ... ]}`, one entry for each window, those without a lamp too:

```
{"window": 123, "lamps": [
  {"at": [4.5, -7.0], "hang": "column", "form": "arm", "family": "street", "ground": "street", "sure": "high",
   "by": ["foot", "shadow", "lean"], "flights": ["apr", "aug"], "tip": [6.0, 2.5], "on": "apr", "note": ""}],
 "note": ""}
```

- `at`: the foot, in metres from the window's middle. The same spot on both panels; read it where it shows better.
- `hang`: `column` its own post; `mast` a tram's, a railway's or another mast that carries it; `wall`; `span` on a wire; `?`.
- `form`: `arm` one luminaire out on an arm; `top` on the column's top without an arm; `two`; `more`; `?`.
- `family`: `street` a tall lamp of 7 to 12 m; `park` a low one of 3 to 6 m; `historic` a lantern; `stop` a tram or bus stop's own; `other` a floodlight, a railway's or a car park's high mast; `?`.
- `ground`: what it lights: `street`; `path` in a park or between houses; `yard` a car park, a petrol station, a works or a private yard; `rail` a platform or a yard of the railway; `?`.
- `sure`: `high` foot and shadow or streak plain, on both flights or beyond doubt on one; `medium` one of them plain; `low` something is there that may be a lamp.
- `by`: what you saw: `foot`, `shadow`, `lean` (the streak or the blob). `flights`: on which you saw it.
- `tip`: the end of the luminaire's shadow, with `on` the flight it was read from; both `null` where it does not show or falls on a car, a roof or a tree.
- `note`: a few words where something is unusual. Leave it empty otherwise.

Do not mark a lamp whose foot lies outside the window. Work window by window, both panels, first along the kerbs and paths, then the yards. Write the file with the Write tool, run the check your task names, mend what it says, and look at the picture again where it doubts a record.
