# IPR Praha's tram track standards: what they give our track, stops and poles (#1095)

- **Title, issuer:** *Standardy tramvajových tratí hl. města Prahy* (part of the *Katalog doporučených prvků
  veřejných prostranství*), IPR Praha, Kancelář veřejného prostoru; authors and DPP/city consultants on p. 8.
- **Date, status:** September 2026, v1.00 (p. 1). A recommendation, not binding (pp. 7, 14), for DPP, the city and
  designers of new and rebuilt track; it defers to ČSN 28 0318, 73 6110, 73 6405, 73 6425-1, 73 4001 (p. 9).
- **Pages:** 320 in the text layer (blank pp. 2, 319 included). "(p. N)" is the PDF page, the Nth form-feed page.
- **Store:** `raw/reference/ipr-katalog/detaily-standardy-tramvajovych-trati.pdf` (76.7 MB) and its text layer
  `….txt` (pdftotext `-layout`), fetched 2026-12-06; the URL is in `raw/reference/SOURCES.md`.
- **Reading:** the text layer, our side at `main` 2fb1b20e. Dimension labels come through, often interleaved; no page
  could be rendered here, so "figure only" marks what only a picture holds. Drawings are in cm, this note in m.

## What it covers

| ch. | pp. | subject | ch. | pp. | subject |
|---|---|---|---|---|---|
| 00 | 3–10 | intro, norms | 05 | 143–226 | stops: islands and capes |
| 01 | 11–46 | the track's cover: 19 types, surfaces, maps | 06 | 227–242 | access ramps to islands |
| 02 | 47–66 | road vehicles across a reserved track | 07 | 243–266 | shelters, benches, bins |
| 03 | 67–90 | pedestrian crossings, waiting islands | 08 | 267–302 | railings, bollards |
| 04 | 91–142 | traction poles, wall fittings | 09 | 303–318 | departure displays |

**Not covered:** rails and their profiles, fastenings, sleepers, the layers under the surface, BKV panels, drainage,
vibration measures, curves and radii, the contact wire's height, pole spacing; noise only through the choice of
surface. Chapter 10, stop signs, is in the chapter list (p. 6) but not in v1.00.

## Findings

### The track's cover (ch. 01)

**Types** (p. 15): a placement (centre raised 1, centre at road level 2, side raised 3, side at road level 4, in the
carriageway 5, off the street's profile 6) crossed with a surface (poured 1, setts 2, vegetation 3, open ballast 4).
Drawn: 1_1–1_4, 2_1–2_3, 3_1–3_4, 4_1, 5_1, 5_2, 6_2–6_4 (pp. 24–42). A raised band is separated by its height, one
at road level by longitudinal thresholds (podélné prahy); type 5 is driven over by all traffic. Centre raised 1_1,
1_2 and 1_4 need a street of 30 m or more (pp. 24–29).

**Where each surface goes** (the paragraph each type repeats, pp. 24–42):

- **Poured (mastic asphalt, P.037):** the compact city without special heritage protection, an important street, or
  where noise is to be cut. Type 5 also takes it on streets with many cyclists and no room for a cycle lane (p. 38).
- **Setts:** the compact or historic city under heritage protection. A street track in the historic centre (type 5)
  takes granite setts laid flat with narrow joints, the "new Prague normal", for noise and for cycling. The same setts
  serve crossings (p. 39).
- **Vegetation:** the garden and modernist city, and car-heavy streets that need not look representative. It is
  planted with dry-loving plants and grasses (p. 27).
- **Open ballast:** the outskirts of the garden and modernist city (pp. 29, 36, 42).

**Materials** (pp. 16–17, again pp. 52–53). Mastic asphalt 4 cm thick in a stop, 2 × 4 cm where cars and emergency
vehicles drive. Large granite setts 16 cm wide, 16–32 cm long, 16 cm deep, hand-dressed (Prague normal, P.012) or sawn
on five sides (new Prague normal, P.013); split new setts 18 × 18 × 18 cm (P.016, p. 52). Ballast 32/64 mm, quality
B1, up to the sleepers' tops. Intensive lawn (P.020), extensive lawn (P.021) or extensive sedum (P.022); the extensive
kinds change colour through the year, need no upkeep and can run through a stop (p. 27). Turning loops: unbound
hoggin, crushed stone with fines rolled into its top (p. 17).

**The catalogue app's element table** (`tabulky/listing_povrchy.json`, P012–P027) adds: setts are laid in rows with
the joints across the rails; Prague normal (P012) is barred from junctions, pedestrian routes, crossings and cycle
routes; split setts (P016) are for bands no one drives on (Letná); compacted asphalt (P017) suits straight track, not
curves nor places where rails are often changed. BKV panels (P023) only "locally (bridges)", large panels (P024) where
buses are heaviest (Vypich, Vítězné náměstí), cement concrete (P025) at Podbaba and Bohemians. Each entry names its
class in the city's track surface concept KPTT (A2, B1, B2, C1, D2, E2 …).

**Uniformity** (p. 14). A surface stays the same through one public space; a change of colour or texture must be
deliberate design. Surfaces are replaced in whole street sections, so that a street does not end up fragmented. The
target surface of each street comes from KPTT and from the heritage reserve's surface concept (KZDP PPR).

**Widths.** Our table of the drawings' labels. "Edge" is a track's axis to the band's edge, "axes" the distance between
the two tracks' axes; all in m.

| type | band | edge | axes | also drawn | p. |
|---|---|---|---|---|---|
| 1_1, 1_2/01, 1_4 centre raised | min 7.00 | 1.75 | 3.50 | lanes 3.00, parking 2.00; poles 0.50 behind the sidewalk's kerb | 24, 25, 29 |
| 1_2/02, one band per track | 3.53 each | 1.80 out, 1.73 in | 8.80 | middle strip of poles and trees 5.34; mountable kerb | 26 |
| 1_3/01 centre raised green | 7.50 | 1.75 | 4.00 | pole between the tracks; cycle facility 1.50 | 27 |
| 1_3/02 centre raised green | 9.40 | 2.95 | 3.50 | 2.30 strips of poles and trees beside it (labels only) | 28 |
| 2_1, 2_2 centre, road level | 7.50 | 2.00 | 3.50 | thresholds; poles 0.50 behind the kerb | 30, 31 |
| 2_3 centre, road level, green | min 14.55 overall | 1.75 | figure only | sett strips on both sides | 32 |
| 3_1–3_4 side raised | 8.00 | 2.00 | 4.00 | pole between the tracks; lanes 3.00 | 33–36 |
| 4_1 side, road level | 7.50 | 2.00 | 3.50 | threshold to the lane | 37 |
| 5_1, 5_2 in the carriageway | min 7.00 kerb to kerb | min 1.75 | 3.50 | no separation | 38, 39 |
| 6_2–6_4 off the street | 10.00 | 1.75 | 3.50 | service paths 1.50, railings; pole 0.50 outside | 40–42 |

The 3.50 m spacing cites ČSN 73 6110 table 3, the edge distance its clause 8.3.1. A pole between the tracks puts the
axes 4.00 m apart.

**Network maps (figure only).** p. 18: the network's surfaces and rebuilds as of 2025-12-31, a schematic. pp. 20–21:
the recommended surface of every section, citywide (an agreement on a section overrides it). Only its legend and place
names are text, and the legend's codes are not the chapter's: in the carriageway poured or setts; separate in the
centre poured, setts or green; at the side setts, green or open; off the profile setts, green or open; in a tunnel
open. Neither scheme has panels. p. 22: the network now and as planned (existing, proposed, reserve, to be removed or
rebuilt) over a layer whose legend reads TRAD, SIDL, KRAJINA, RUB (likely kinds of public space).

### Road vehicles across a reserved track (ch. 02)

Paving follows the track's cover (p. 50): grey cut 6×6 mosaic or split setts (PŘE-01-K), or asphalt (-A). The way
is 6.50–6.80 m between the band's 25 cm kerbs (OP3), radius kerbs at its corners, across a 7.00 or 9.60 m band
(pp. 56–60).

### Pedestrian crossings and waiting islands (ch. 03)

- **Crossings:** at least 4 m wide, 5 m recommended, an optional 2.5 m cycle crossing beside (p. 70). Across the
  track small split granite setts 10/10, grey (D7), or new Prague normal 20–30 × 16 × 16 cm (D8) (pp. 72, 74, 76–77).
  The drawings' rails: gauge 1.435 m, the two tracks' inner rails 2.07 m apart, i.e. axes 3.50 m (p. 76).
- **Tactile strips:** signal 80 cm, warning 40 cm, flat 25 × 40 cm stone edging (pp. 72, 82; decree 398/2009, ČSN 73
  4001). An unmarked crossing place (PŘ) is for tight places or quiet track (pp. 78–79).
- **Waiting islands:** kerb radius 1.30 m at the crossing; depth figure only (a 2.60 m label, pp. 82–85). Cut
  limestone or split granite 6×6 mosaic; mastic asphalt is not preferred, judged case by case (p. 73).

### Traction poles and wall fittings (ch. 04)

- **Kinds** (pp. 97–131), every one RAL 7021, black grey (p. 94); H is the height over the foundation, most often
  8.5 m:

  | kind | length | H |
  |---|---|---|
  | HEB I-beam, top rounded at r 160–180 mm | 9–10 m | 7.5–8.5 m |
  | octagonal | 10–11 m | 8.5–9.5 m |
  | tube in two or three steps | 9–11 m | 7.5–9.5 m |
  | flanged (bolted to a base) | 8.5–11 m | 8.1–10.6 m |

- **Tubes:** bottom 220–339 mm, middle 159–245 mm, top 159–168 mm across (type C: 324 / 245 / 168). Each kind has a
  variant carrying a street lamp through a 60 mm hole in its top. Not given: spacing, span or contact wire heights.
- **Wall fittings** (p. 136): galvanised strap hangers 215 × 80 mm (20 kN); bronze-coloured cast replica rosettes,
  3 × 20 kN, on 280 × 155 or 305 × 160 mm bolt patterns.

### Stops (ch. 05) and their ramps (ch. 06)

- **Kinds:** islands (O) and capes (M, boarding from the sidewalk), drawn straight only; in a curve the kerb follows
  ČSN 28 0318's clearance gauge. Sizes are minima in whole rows of paving, grown by whole modules (p. 146).
- **Islands** (p. 150), widths in m:

  | id | width at 50 km/h | at 30 km/h | furniture |
  |---|---|---|---|
  | O-01 | 2.50 | 2.38 | basic shelter A7-02 (no walls or bench); for tight places only (p. 152) |
  | O-02 | 3.00 | 2.85 | shelter A1-04 (walls, bench) |
  | O-03 | 3.75 | 3.60 | A1-04 and a bench |
  | O-04 | 3.00 | – | A1-04 |

  The 30 km/h variants are 12–15 cm narrower: the safety distance to the road follows the speed (ČSN 73 6110 table 4,
  at least 0.25 m to a railing or shelter, p. 154).
- **Boarding edge** (pp. 152–207): 24 cm high, 67.0 m long (O-04: 35.3 m, p. 200), 1.35 m from the track's axis
  after ČSN 28 0318 (pp. 154, 208), in a raised 25 × 35–40 cm kerb (OP3/35-40; kerb standard p. 14). Every island
  drawn serves trams and buses ("TB"); the key's tram-only "T" has no drawing.
- **Cross-section** (pp. 155, 208–209): a 50 cm safety strip in dark grey mosaic (4 rows) along the edge, the rest
  grey; a pattern keeps a 60 cm plain band from it (p. 146). At least 1.70 m of free passage to any shelter; railings
  1.10 m high. Each end: a 4 m crossing, kerb radius 1.25 m; tactile guidance 1.5 m or more, gaps 8 m at most (p. 154).
- **Capes** (pp. 212–223): the existing 32 cm kerb (OP1), a 24 cm edge 67.0 m long, the safety strip in the sidewalk.
- **Materials** (pp. 148–149): cut limestone mosaic 6×6 (or 4/6) in grey, the safety strip dark grey; split granite
  mosaic or mastic asphalt (not preferred) as alternatives; tactile parts in Medialine.
- **Ramps** (pp. 230–239): on a level stop, 1:9 over 2.00 m from 24 cm down to 2 cm, plus 0.25 m of edging (2.50 m
  in all). On the steepest permitted grade, 50 ‰ (ČSN 73 6425-1), 1:8 over 1.25 m at one end and 2.95 m at the other.

### Furniture (ch. 07–09)

Read in full on 24 December 2026: sizes and pages are in [ipr-catalogue.md](../ipr-catalogue.md), these lines are the
first skim.

- **Shelters** (p. 246): A7-02, A1-04, A1-02 by Olgoj Chorchoj, placed also by PID's standards. Bollard EVO at capes
  and Vienna-type stops (p. 271).
- **Railings** (pp. 270, 272, 297): 1 m and 2 m segments in RAL 7021, about 3 m on and 3 m off so that a full tram
  empties fast; 4 m either side of a shelter and along every ramp; spray screens only where the lane drains towards
  the island; DPP's tube railing in bays of at most 2 m.
- **Departure display (SOP)** (pp. 306–308): across the track, 4 m (at worst 2 m) from a shelter, 8 m or more from the
  sign: 20 m on a two-tram island, about 13 m on a one-tram one. On another support its screen starts 2.60 m up.

## Against what we do

- **Styles.** Ours: `embedded`, `setts`, `panels`, `grass`, `ballast` (`tools/track_styles.py`), unmarked track
  `panels` (`track_styles.py` :412, `src/world.js` :347). IPR's four are four of ours (poured = embedded, vegetation =
  grass, open = ballast) without panels, which the element table keeps for bridges and heavy bus loads. The default
  describes today's network, which IPR does not, so it stays for surveyed track; it is wrong for new-built track.
- **Colours** (`src/groundDraw.js` `STYLE_BED_HEX`). Our setts `#7a7268` are grey-brown; IPR's are granite, in rows
  across the rails. Our grass is one green; IPR prefers sedum, whose colour changes through the year. Embedded
  `#55565a` fits mastic asphalt.
- **Bed half widths** (`tools/track_beds.py` `WIDTH`, the survey's medians, 2026-11-13), in m:

  | style | ours | IPR |
  |---|---|---|
  | embedded, setts | 1.7 | 1.75 raised; 2.00 behind thresholds |
  | grass | 2.0 | 1.75 (1_3/01); 2.95 (1_3/02) |
  | panels | 1.9 | – |
  | ballast | 2.5 | 1.75, plus a 1.50 m service path off the street |

  Embedded and setts agree with IPR's raised band to 5 cm, grass lies between IPR's two green types: an independent
  check of the calibration. Vlastina's tracks (8.80 m apart) are no pair under `PAIR` (2–6 m), rightly (trees between).
- **Axis spacing.** The track is DI's geometry: plain double track lies 2.75–3.5 m apart (`tools/di_network.py` :85,
  :1407). IPR's 3.50 m, or 4.00 m with poles between, is the standard for new track (`docs/knowledge.md` already has
  it from ČSN 73 6110). Most of Prague's track is older and narrower.
- **Ballast height.** The rail stands 0.17 m over the deck (`data/truth.json` `rail-above-deck-ballast`), which fits
  IPR's ballast up to the sleepers' tops.
- **Platforms.**

  | | ours | IPR |
  |---|---|---|
  | edge from the axis | 1.5 m (`src/platformRules.js` `across`, `src/platforms.js` `buildStop`) | 1.35 m |
  | top over the rail | drawn 0.18 m (`platformStrip` :102); surveyed a median 0.11 m | 24 cm |
  | stand-in strip | 30 m long, 2.6 m wide | edge 35.3 m (one tram), 67.0 m (two); 2.38–3.75 m wide |
  | ends | kerb faces | 1:9 ramps down to a crossing |

  `docs/knowledge.md` (platforms) says no fact gives a platform's height over the rail top. The 24 cm is for new and
  rebuilt stops; IPR does not say from what it is measured (p. 208 draws it at the track-side kerb), while ČSN 73
  6425-1 (2007, 7.3.6, p. 28) limits the step from the edge up to a low floor to 160 mm, no height over the rail
  ([norms-streets-stops.md](../norms-streets-stops.md)); the two do not conflict.
- **Poles.**

  | | ours (`src/catenary.js` :161) | IPR |
  |---|---|---|
  | height | 7.4 m | 8.5 m typical, 7.5–10.6 m |
  | thickness | radius 0.17 m tapering to 0.12 m | diameter 324 mm stepping down to 168 mm |
  | colour | greenish grey `0x4b5a4f` | near black (RAL 7021) |

  Our spacing (25 / 18 / 12 m, `tools/catenary.py` :244) has nothing in IPR to compare with. IPR draws centre poles
  only with the axes 4.00 m apart; `SURVEY_CLEAR`'s note puts surveyed centre poles 1–2.3 m off an axis, which fits.
- **Crossings.** `src/pedestrianCrossings.js` takes the survey's shape and lifts its surface to the rails; the ground
  under it is whatever the track style is. IPR paves a crossing over any band, grass and ballast included, in grey setts
  4–5 m wide with tactile strips. `track_styles.py`'s `HOLE` already breaks grass and ballast 3 m past a footway.

## Proposals

- The 24 cm edge and its 1.35 m offset into `docs/knowledge.md`, for new stops, not existing ones: lane:world, #776.
- Stand-in platforms 1.35 m off the axis, 35.3 m long, calibrated on surveyed edges first: lane:world, #1058.
- Platform strips ending in a 1:9 ramp down to a crossing instead of a kerb face: lane:world, #1058.
- Platform paving from the cab: grey limestone mosaic, a 50 cm dark grey strip at the edge: lane:assets, #1058.
- The setts style granite grey, textured as 16 × 16–32 cm setts in rows across the rails: lane:assets, #574.
- A sedum variant of the grass style, its colour following the season: lane:assets, new (#734's list).
- Crossings over grass or ballast track in grey setts, tactile strips at their ends: lane:world, #683.
- Poles 8.5 m over the ground, stepped 324 / 245 / 168 mm, RAL 7021, checked on photos first: lane:assets, #1060.
- Centre poles where a reserved band's tracks lie 3.9–4.1 m apart, calibrated on surveyed poles: lane:world, #1060.
- Railings 1.10 m, 3 m on / 3 m off, 4 m beside a shelter; the display 13 or 20 m from the sign: lane:assets, #889.
- IPR as the independent source in `track_beds.WIDTH`'s comment (1.75 / 2.00 m): lane:world, #732's list.
- The coloured lines of the maps on pp. 18, 20–21 from the PDF's vector content, matched to the track graph as review
  candidates for styles (a PDF reader in the page, as for the ČKD scans): lane:world, new.
- Ask IPR whether KPTT (behind pp. 20–21) exists as a GIS layer, every section's target surface: lane:world, new.

## For newly built areas

The idea (#1095, point 4): draw a new line by these standards until a survey describes it. It needs:

1. **A marker** on the track graph's edges: built after the survey's date, from the timetable or OSM's
   `start_date`. Unsurveyed new track takes the rules below; everything else keeps today's chain.
2. **The band's placement** (1–6), from the street's width between building lines (30 m or more for centre raised
   bands), OSM's lanes beside the track, and whether the track has a corridor of its own (type 6).
3. **The surface,** from the kind of place: setts (new Prague normal) in the heritage reserve, mastic asphalt in the
   compact city, sedum or lawn in the garden city, the modernist city and the housing estates, ballast on the
   outskirts. Junctions, crossings and stops are paved. The kind could come from the public-space layer under the
   p. 22 map. Never panels.
4. **Widths** from the table above: axes 3.50 m, or 4.00 m with centre poles; edge 1.75 m (raised) or 2.00 m (behind
   thresholds); kerbs 25 cm (OP3); side poles 0.50 m behind the kerb.
5. **Stops:** an island template by the width left (2.50 / 3.00 / 3.75 m). Its edge is 1.35 m off the axis, 24 cm
   high, and 35.3 or 67.0 m long by the trams stopping there. 1:9 ramps and 4 m crossings with tactile strips at both
   ends; shelter and railings as above. A cape where passengers board from the sidewalk.
6. **Crossings and poles:** crossings 4–5 m wide in grey setts; road vehicles across a reserved band 6.5–6.8 m
   between kerbs. Poles RAL 7021, 8.5 m high, at our rule's spacing (IPR gives none).
7. **Still open:** curves, stops on grades over 50 ‰, rails and their profile (#86's rule stands), the contact wire.
   A drawn new area is a guess by these rules and logs that it is one, like any heuristic (AGENTS.md).
