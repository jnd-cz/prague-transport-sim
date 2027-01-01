# The signs a Prague tram driver reads

For [#1521](https://github.com/jnd-cz/prague-transport-sim/issues/1521), 24 December 2026: each sign with its meaning, size,
mounting, what the game draws and from which data, whether the simulation acts on it, and which of the maintainer's photos
of October to December 2026 show it. The light signals (junctions, points, call signals) are not here: they are in
[signals.md](prazsketramvaje/signals.md) and [switches.md](prazsketramvaje/switches.md), with the sources of the looks.

Rules: DPP's regulation **D 1/2**, in force from 1 September 2025, part VIII. Its drawings carry no sizes; the sizes below
marked *est.* are read from the drawings' proportions, the family's stated 200 × 300 mm
([signals.md](prazsketramvaje/signals.md), Speed signs) and the photos.

**Drawn** says what a player sees: *yes* on the city's page as it is; *switch* as a plate only (`src/signPlates.js`,
faces of `assets/signs/atlas.png`), so not with `?gfx=nosigns` or the menu's tick off; *face* the face is in the atlas and
nothing places it yet; *no*. With the plates, the default, every sign that is *yes* comes from the atlas too.

**Acts** says what the simulation does: *limit* (the timetable's trams, the autopilot and the driver's score keep it),
*contact* (something happens there), *information* (nothing depends on it).

## Speed

| Sign (§) | Meaning for the driver | Size, mounting | Drawn, from which data | Acts | Photos (2026) |
|---|---|---|---|---|---|
| *Omezení rychlosti*, speed limit (49.13) | yellow, black number: at most that from the sign on; an arrow under it picks the branch | 200 × 300 mm; span wire or arm by one clamp, mast, a portal's wall | yes: OSM's posted speeds (`city.limits.json`); switch: photo facts | limit | 8, 15, 21 Nov, 6 Dec |
| *Pomalu*, slow (49.13) | the yellow plate with no number: 10 km/h with care | the same | face | – | none |
| *Ukončení omezené rychlosti*, end of the limit (49.14) | black diagonal: speed up once the whole train is past | the same | yes: OSM | limit (its end, by the rear) | 12 Dec |
| *Předzvěstní štít*, warning (49.15) | yellow triangle on its point, the coming limit in tens of km/h; at braking distance where the speed drops by 30 km/h or more | about 270 × 200 mm *est.*; as the plates | yes: by the rule from the limits | information | 31 Oct |
| *Místo s omezenou rychlostí*, point restriction (49.16) | yellow number over a black triangle: only the front must keep it, at that spot | 200 × 300 mm; span wire, arm | switch: photo facts (OSM posts such a spot as a few metres of limit, too short for a plate of its own) | limit, over 10 m | 15 Nov |
| *Rychlostník*, higher speed (49.17) | white number on black: more than the general 50 km/h is allowed | 200 × 300 mm; span wire, arm | yes: OSM, the maintainer's facts | limit | 8, 10, 13, 15 Nov |
| *Konec rychlostníku*, its end (49.18) | white diagonal on black | the same | yes: OSM | limit | 15 Nov |
| *Oblouk o malém poloměru*, the radius plate (49.19) | yellow "r" and an arrow: a curve under 25 m, 15 km/h over the whole of it; not set where another rule already slows | the same | yes: by the rule from the built radius; switch: photo facts | limit | 19 Dec |
| *Rychlost přes výhybku*, V (49.20) | 10 km/h into the diverging branch of the next facing switch | the same | switch: photo fact | limit, on that branch | 6 Dec |
| *Zóna s omezením rychlosti* and its end (49.21, 49.22) | a limit in the hours shown (22 to 6 h, against noise) | about 270 × 420 mm *est.*; span wire, arm | switch: the end by a photo fact. The zones themselves are known by words only (`truth.json` `operation`, 23 of them) and stay undrawn | information: no limit goes by the hour | 6, 18 Dec |
| speed switch's number, R 01 to R 09 (46.1) | white on black: the switch may be passed at its own higher speed | 400 × 300 mm *est.*; span wire | yes: `city.placement.json` | limit (#380) | none |

## Gradients

| Sign (§) | Meaning for the driver | Size, mounting | Drawn, from which data | Acts | Photos (2026) |
|---|---|---|---|---|---|
| *Nebezpečné stoupání*, dangerous climb, and its end (49.9, 49.10) | red ‰ in a white pentagon on its foot: no entry behind another train that could roll back | about 400 × 400 mm *est.*; mast | yes: the maintainer's places | information | 8 Nov |
| *Nebezpečné klesání*, dangerous descent, and its end (49.11, 49.12) | the pentagon on its point: a car with an accelerator stops at once when the power fails | the same | yes: the same | information | 8 Nov |

## The overhead wire

There is **no lowering of the pantograph** at a section insulator in Prague: the sign there tells the driver to pass with every
pantograph up and no current drawn. *Stáhni sběrač* is another sign, for an obstacle on the wire.

| Sign (§) | Meaning for the driver | Size, mounting | Drawn, from which data | Acts | Photos (2026) |
|---|---|---|---|---|---|
| *Úsekový dělič*, section insulator (49.23) | green diamond, four white dots: every pantograph up, no traction current | at least 300 mm across; over the wire on the span or the arm at the insulator, one between two tracks or one for each | switch: the supports labelled `ÚD` in the city's survey (`city.features.json`), on the tracks their spans cross or, in a junction's web, their ropes hold, and photo facts | information: the simulation has no insulator to coast under yet | 25 photos from 31 Oct to 12 Dec |
| *Diodový úsekový dělič*, diode insulator (49.27) | the diamond with a white bar: may be passed drawing current | the same | switch: a photo fact says which `ÚD` is one | information | 8 Nov, 6, 12 Dec |
| *Stáhni sběrač*, lower (49.24); *Zvedni sběrač*, raise (49.25); *Změna sběrače*, change (49.26) | dots in a V, in an inverted V, in a ring | the same | no: no place known; the change is for cars with two cabs | – | none |

## Points and requests

| Sign (§) | Meaning for the driver | Size, mounting | Drawn, from which data | Acts | Photos (2026) |
|---|---|---|---|---|---|
| *Přijímač rádiového signálu*, receiver (45.1) | a dot over three arcs: here the points take the radio's command | 300 × 300 mm *est.*; span wire, arm | yes: 40 m before the fork with `radio=1`; switch: 20 m before the tip, where the simulation's receiver is | contact | 30, 31 Oct, 21, 22 Nov, 4, 6 Dec |
| trolley contact's sign | here the contact in the wire sets the points | 300 × 300 mm *est.*; over the wire | yes: `city.placement.json` (without the radio) | contact | – |
| *Číselné označení výhybky*, the points' number (45.9) | which points the signal above it belongs to | on the points' signal | yes, with the signal (`src/models.js`) | information | 18 photos from 30 Oct to 18 Dec |
| *Mimo provoz*, out of service (45.8) | a cross over the points' signal: set by hand | on the points' signal | no: a passing state | – | 31 Oct, 14, 22 Nov, 6 Dec |
| *Uzamykatelná výhybka*, lockable points (47.1); sprung points (48) | red U or Z on yellow: check by eye, or the way the spring gives | 200 × 300 mm; mast by the points | face | – | 8 Nov (U) |

## Right of way, stops, the rest

| Sign (§) | Meaning for the driver | Size, mounting | Drawn, from which data | Acts | Photos (2026) |
|---|---|---|---|---|---|
| *Stůj*, stop (49.1) | red plate: the front stops before it | 200 × 300 mm; span wire over a closed track | face: a passing state | – | 30 Oct, 9, 29 Nov |
| *Přejezd s předností*, the warning before a crossing (49.2) | green plate, at braking distance before a level crossing where the tram has priority. The regulation has no other warning before a crossing | 200 × 300 mm; arm | switch: photo facts | information | 8 Nov |
| *Bezpečnostní zastavení*, safety stop (49.3) | green border and diagonal: every train stops before it | 200 × 300 mm | face: `truth.json` `operation` names 9 stops, not the plates' places | – | none |
| *Přednost* and *Dej přednost před protijedoucí tramvají*, and their ends (49.4 to 49.7) | red and green halves: green on the driver's right goes first, red on the right gives way; "T-KT" under it says which cars may not meet | 200 × 300 mm, the strip under it 160 mm *est.*; span wire | switch: a photo fact (Národní divadlo) | information here; the ban on meeting there is its own fact | 22 Nov |
| *Zákaz vjezdu vlaků určeného typu*, no entry by type (49.8) | that type may not take that branch | – | no: no place known | – | none |
| *Úsek zvýšeného rizika*, raised accident risk (49.28) | blue plate, "!!!" and the length in metres | about 600 × 590 mm *est.*; two straps to a span wire or arm | switch: photo facts | information | 3, 12 Dec |
| *Námezník*, clearance mark (49.29) | white bar painted between a fork's two tracks: up to it a tram is clear of the other track | painted on the bed | no: paint, not a plate; it could be drawn at every fork from the tracks' spacing | – | none |
| *Zúžený průjezdný průřez*, narrow clearance (49.30) | yellow and black stripes | narrow upright board on what stands close | face | – | none |
| where the front stops | the regulation has no marker for it: the front stops at the stop's post | the post (*zastávkový sloupek*) | yes: the stop furniture | the stop's place | – |

## Counts on the built city (graph dc3f5662)

294 speed and gradient boards, 5 of them only by a photo; 254 insulator diamonds; 755 receiver's signs (the radio); 10 signs only a
photo shows. Along the most frequent route of a line there and back (`python -P -E tools/track_plates.py --lines`):

| Line | Limits, slow curves | Ends | Higher, end | Warnings | Gradients | Insulators (diode) | Receivers | Other |
|---|---|---|---|---|---|---|---|---|
| 9 | 8 (1 by photo) | 5 | 4 | 2 | – | 27 (1) | 18 | risk 1 |
| 17 | 20 | 12 | 28 | 4 | 4 | 40 (1) | 36 | priority crossing 2 |
| 22 | 10 (1 by photo) | 4 | 4 | 3 | – | 33 (1) | 38 | risk 1 |
| 23 | 10 | 6 | 4 | 5 | – | 17 (1) | 24 | risk 1 |
| 37 | 6 (1 by photo) | 2 | 8 | – | – | 15 | 22 | risk 1 |

## OSM's plates against the photos

The photos decide 15 speed and gradient plates; 11 agree with the build in value and place within 57 m, 4 are missing from OSM.
A photo settles a place it shows and nothing else: the other plates on these routes are neither confirmed nor refuted.

| Line | Plates from OSM's speeds, there and back | of them seen on a photo, all agreeing | Seen on a photo, not in OSM |
|---|---|---|---|
| 9 | 16 | 0 | 1: 10 km/h at U Bulhara |
| 17 | 61 | 2, and the 2 gradient boards at Nad Trojou | 0 |
| 22 | 15 | 0 | 1: "r" at Náměstí Míru |
| 23 | 21 | 0 | 0 (the V in the Královka loop is off its usual route) |
| 37 | 12 | 5 | 0 (the 25 at Krejcárek is in OSM; the build drew no plate for it) |

What the four would change in a drive, by a plain run at 1 m/s² each way: U Bulhara **+20 s** on line 9 towards Hlavní nádraží (and
every line through the underpass that way), Náměstí Míru +5 s on line 22 that way, Štvanice under 0.1 s (a curve and the stop
already slow the tram there), Královka none on a regular route. Lines 17, 23 and 37 do not change.
