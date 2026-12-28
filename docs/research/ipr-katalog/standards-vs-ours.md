# The city's and the operator's standard dimensions against the numbers our code uses

Read 2026-12-07 on main `7669b271` (#1100): every `file:line` below is of that commit. Nothing was changed; the
rows that differ are for the sessions that own those files.

**The standards' side** is the notes in `docs/research/ipr-katalog/` and two sections of `docs/knowledge.md`; pages are
the source's, as each note cites them. Short names used below:

| short | note |
|---|---|
| TT | `docs/research/ipr-katalog/tram-track-standards.md` (IPR, *Standardy tramvajových tratí*, v1.00) |
| DR | `docs/research/ipr-katalog/drawings.md` (the numbers in the drawings; "≈" there is scaled off a drawing) |
| CK | `docs/research/ipr-katalog/catalogue-kerbs-grates.md` |
| SF | `docs/research/ipr-katalog/surfaces.md` |
| FE | `docs/research/ipr-katalog/furniture-equipment.md` |
| ST | `docs/research/ipr-katalog/surface-textures.md` (sizes of setts and pavers only) |
| KN-6110 | `docs/knowledge.md`, "Street design: ČSN 73 6110" |
| KN-6425 | `docs/knowledge.md`, "Tram stops: ČSN 73 6425-1 (2007)" |

**Our side:** `src/*.js`, `tools/*.py` (not the tests), `tools/street_furniture_models.js` and `data/truth.json`. Every
`file:line` was opened; values are metres unless named. Paths are relative to the checkout.

**How to read the verdicts.** `same`: the code's number is the standard's, or inside its range. `differs by X`: ours
less the standard's. `from data`: the code takes it from the survey, DI's geometry, OSM or the archive, no constant.
`not drawn`: the game draws no such thing (a flat colour, or nothing). A dimension the notes give no standard for is
not in the table: it is in section 4.

**One thing to know before reading the stop rows.** The page's own platform strips (edge 1.5 m, top 0.18 m) are drawn
only where the survey draws no platform, island or sidewalk. On the five lines' built data that is 15 of 338 platforms
(line 9: 1 of 95, 17: 4 of 75, 22: 6 of 85, 23: 3 of 43, 37: 1 of 40; `data/lineN.network.json` `platforms[].surveyed`),
and no stop of the five lines is a stand-in (`stops[].stand`: 0 of 174). The other 323 platforms take their shape and
height from the survey.

## 1. The table

81 rows: 20 same, 18 differs, 21 from data, 22 not drawn.

| # | dimension | the standard | ours | verdict |
|---|---|---|---|---|
| 1 | Track gauge | 1.435 m; the drawings' rails 143.5 cm apart (TT p. 76; DR p. 76) | drawn rails 0.72 m either side of the axis, 1.44 m apart: `const GAUGE_HALF = 0.72;` `src/world.js:25`, drawn at `src/world.js:373`; the same in `tools/track_beds.py:39`, `tools/bed_surface.py:31`, `tools/ground_partition.py:65`. The frog rule has `GAUGE = 1.435` (`src/graphRoute.js:22`, `tools/di_network.py:1724`), the wheel sound ±0.7175 (`src/audio.js:69`), the cross-level tool `GAUGE = 1.5` (`tools/cross_level.py:84`, "as the page's lean") | differs by +0.005 m as drawn (three values in the code: 1.435, 1.44, 1.5) |
| 2 | A rail's strip in the paving (head and groove) | ≈ 11.75 cm left unpaved per rail (DR p. 78, from the labels' remainder) | since #1407 a strip per rail (`src/railStrip.js`): head 55 mm, groove 40 mm and lip 22.5 mm, 11.75 cm, with a 12.5 mm seal either side | agrees |
| 3 | Rail type and groove | not covered by IPR (TT, "Not covered"); `data/truth.json:707` `rails-and-bed`: NT1 grooved rail, 49E1 on other sections (a thesis, Plzeňská) | since #1407 a grooved rail where the rails lie in their bed (embedded, setts, panels), a plain 70 mm head with its sides on grass and ballast (`src/railStrip.js`) | drawn |
| 4 | Track spacing, axis to axis, on a straight | 3.50 m; 4.00 m with a pole between (TT pp. 24–42, 76; KN-6110, the tram belt) | DI's geometry: plain double track lies 2.75–3.5 m apart (`tools/di_network.py:85`, comment of `ZONE = 2.7`) | from data |
| 5 | Track spacing widened in curves | not given (TT: curves not covered; ČSN 28 0318 named only) | DI's geometry | from data |
| 6 | A tram street's OSM ribbon, the room per track | 3.50 m a track (TT pp. 24–42) | `r.w += 3.2 * r.tram;` `src/streets.js:29` (double track tested at ±1.6 m, `src/streets.js:24`); only where the survey has no street | differs by −0.3 m a track |
| 7 | The band's edge from the axis, surveyed track | 1.75 m at a raised band (the 25 cm kerb's outer face; inner face 1.50 m), 2.00 m behind thresholds, 1.75 m least in the carriageway (TT pp. 24–39; DR p. 78; KN-6110: 1.50 m inner edge, 1.75 m raised kerb) | the survey's area of the track's style per side (`t.bed`, `tools/track_beds.py`), kept within `MIN, MAX = 1.0, 3.0` (`tools/track_beds.py:41`) | from data |
| 8 | The band's edge, embedded and setts track with no survey area | 1.75 m raised; 2.00 m behind thresholds (as row 7) | `WIDTH = {"embedded": 1.7, "setts": 1.7, "panels": 1.9, "grass": 2.0, "ballast": 2.5}` `tools/track_beds.py:50` (the survey's medians) | differs by −0.05 m (raised), −0.30 m (thresholds) |
| 9 | The band's edge, grass track with no survey area | 1.75 m (type 1_3/01); 2.95 m (1_3/02) (TT pp. 27–28) | 2.0 (`tools/track_beds.py:50`) | differs by +0.25 m / −0.95 m |
| 10 | The band's edge, ballast track with no survey area | 1.75 m, plus a 1.50 m service path off the street (TT pp. 40–42) | 2.5 (`tools/track_beds.py:50`) | differs by +0.75 m |
| 11 | The band's edge, a track with no bed data at all | 1.75 m (as row 7) | `: 1.35;` `src/world.js:50` (data built before #547); `RAIL = 1.35` `tools/track_beds.py:40` | differs by −0.40 m (old data only) |
| 12 | The street surface held at the track's level beyond the outer track | 1.75 m; 2.00 m behind thresholds (TT pp. 24–37) | `BED = 2.0` `tools/street_profile.py:460` | same (the 2.00 m type; +0.25 m against a raised band) |
| 13 | The whole band's width | 7.00 m least (7.50 at road level, 8.00 side or with a mast, 10.00 off the street) (TT pp. 24–42; KN-6110: 7.00, 6.00 in reconstructions, 5.70 tight) | the survey's tram areas | from data |
| 14 | A belt that counts as raised | over 7 cm (KN-6110, 3.1.18) | `raised-belt` 0.07 (`data/truth.json:735`), read as `RAISED_BED` (`tools/street_profile.py:430`) | same |
| 15 | The belt's kerb | separating kerb at most 9 cm over the carriageway (KN-6110, 7.3); kerbs OP3, 25 cm wide (TT pp. 24–36; DR p. 78) | the survey's heights; the surfaces check accepts a belt kerb to `BED_KERB = 0.30` (`tools/bench/surfaces.js:30`) | from data |
| 16 | Rail head against a paved track surface | level: the surface is drawn level with the rail heads (DR p. 208) | 0 for embedded, setts and panels (`data/truth.json:547`, `:556`); drawn head +0.012, bed −0.006 against flicker (`src/heights.js:33`, `:34`) | same |
| 17 | Rail head over ballast | ballast up to the sleepers' tops, no number (TT pp. 16–17) | 0.17 (`data/truth.json:574`, "rail and plate above sleeper tops") | same (TT judges it fits; the standard has no number) |
| 18 | BKV and other concrete panels | not in IPR's standard for new track; 180 mm thick, 0.7, 1.5, 3.0 and 6.0 m long, no width (ST §8, from prazsketramvaje.cz) | one colour, `panels: '#a3a097'` (`src/groundDraw.js:164`); no joints, no panel size; the default style of unmarked track (`src/world.js:347`, `tools/track_styles.py:412`) | not drawn |
| 19 | Setts in the track | 16 cm wide, 16–32 cm long, 16 deep; split 18 × 18 × 18; rows across the rails, measured row pitch 0.196–0.210 m; 132 cm between a track's rails, 195 between tracks, 72 to the kerb (TT pp. 16–17, 52; DR p. 78; ST §2) | one colour, `setts: '#7a7268'` (`src/groundDraw.js:164`) | not drawn |
| 20 | Ballast and sleepers | stone 32/64 mm; sleeper pitch 0.66 m, measured on a photo (TT p. 16; ST §10) | one colour, `ballast: '#6e6457'` (`src/groundDraw.js:164`) | not drawn |
| 21 | Longitudinal thresholds beside a band at road level | a double line at the band's edge, no width (DR pp. 30, 31, 37) | nothing | not drawn |
| 22 | Stop edge from the track's axis, surveyed platform | 1.35 m (TT pp. 154, 208; DR p. 208); the same in `data/truth.json:700` `platform-edge-offset` | the survey's outline; the platform's plane is looked for within `PLATFORM_BAND = 4.0` (`tools/ground_mesh.py:817`, whose comment cites 1.35) | from data |
| 23 | Stop edge from the axis, the page's strips (OSM platform the survey does not draw; stand-in) | 1.35 m (as row 22) | `const inner = 1.5, far = pl.far;` `src/platformRules.js:14`; the stand-in's `1.5, 4.1` `src/platforms.js:233` | differs by +0.15 m |
| 24 | Stop edge over the rail head, surveyed platform | 24 cm, from the track surface level with the rail heads (TT pp. 152–207; DR pp. 208–209); DPP 0.23–0.24 (`data/truth.json:698`); ČSN: at most 160 mm under a low floor (KN-6425, 7.3.6) | the survey's heights: a plane at the corners' 90th percentile over the rail (`PLATFORM_TOP = 90`, `tools/ground_mesh.py:823`), the kerb step kept within `PLATFORM = (0.08, 0.40)` (`tools/kerbs.py:53`); TT gives the surveyed median as 0.11 m | from data |
| 25 | Stop edge over the rail head, the page's strips | 24 cm (as row 24) | `top = zt + 0.18` `src/platforms.js:135`; `GAME_PLATFORM_Y = 0.18` `tools/saloon.py:176` | differs by −0.06 m |
| 26 | Stop edge length, OSM and surveyed platforms | 67.0 m for two trams, 35.3 m for one (TT pp. 152–207, 200; DR p. 154: 67.00 edge, 67.50 overall); ČSN: the two longest trains + 1 m, at most 67 m (KN-6425, 7.3.3) | OSM's platform along its track (`s0`, `s1`, `tools/placement.py` `place_platform`) and the survey's outline | from data |
| 27 | Stop edge length, stand-in | 35.3 m for one tram (TT p. 200); DPP 35 m (`data/truth.json:701`) | `const len = 30;` `src/platforms.js:227`; `STAND_LEN = 30` `tools/network.py:2724`. A coupled pair of T3 is 2 × 15.2 = 30.4 m (`CAR = 15.2`, `tools/city_platforms.py:66`) | differs by −5.3 m |
| 28 | Island width, surveyed | 2.50 / 3.00 / 3.75 m at 50 km/h, 2.38 / 2.85 / 3.60 m at 30 km/h (TT p. 150); ČSN free width 2.20 m (2.50), tight 1.70 m (2.00) (KN-6425, 7.3.5) | the survey's outline | from data |
| 29 | Island width, the page's strips | 2.38–3.75 m (as row 28) | an OSM line platform 2.4–3.5 m or its tagged width (`src/platformRules.js:15`); the stand-in 1.5–4.1 = 2.6 m (`src/platforms.js:233`) | same (inside the range) |
| 30 | Platform crossfall | 0.5–2 % (KN-6425, 6.2.2.3); ≈ 1.8 % towards the road (DR p. 208, scaled) | surveyed planes at most `PLATFORM_CROSS = 0.02` (`tools/ground_mesh.py:821`); a strip is level across (one `top` for both edges, `src/platforms.js:135`–`138`) | same (surveyed); a strip has 0 % |
| 31 | Island ends | a ramp 1:9 over 2.00 m from 24 cm to 2 cm, 25 cm kerb each end (2.50 m); 1:8 on a 50 ‰ grade; a 4.00 m crossing; nose R 1.25 m (TT pp. 230–239; DR pp. 154, 236, 238) | a strip ends in an upright kerb face (`end`, `src/platforms.js:123`); a surveyed platform's ramp is the survey's | differs (strips: a face, no ramp; surveyed ones from data) |
| 32 | The edge's kerb stone | OP3/35-40, 25 cm wide, 35–40 tall; OP1 32 × 32 at capes (DR p. 14; TT pp. 152–223) | a kerb face in one colour, `const TOP = 0xa7a197, KERB = 0x8e8a82;` `src/platforms.js:148`; no stone band on top | not drawn |
| 33 | Safety strip along the edge | 50 cm, dark grey: the 25 cm kerb and 4 rows of mosaic (TT p. 155; DR p. 154) | nothing; waiting people stand from 0.9 m in (`src/platformRules.js:97`) | not drawn |
| 34 | Tactile strips | signal strip 80 cm, warning strip 40 cm (30 cm in KBS), edging 25 × 40 cm; guidance at least 1.5 m, gaps at most 8 m (TT pp. 72, 82, 154; DR p. 154; SF KBS p. 11, joint booklet p. 22) | nothing | not drawn |
| 35 | The stop sign from the edge | 80 ± 20 cm (DR p. 154) | 0.8 m from the drawn edge: `-2.3` off the axis (`src/platforms.js:243`), `p.inner + 0.8` (`src/platforms.js:185`); a surveyed sign's pole is the data's (`sign`, `signOff`; the survey's median 2.5 m off the axis, `tools/city_platforms.py:67`) | same (0.80 m from our edge; 2.30 m from the axis against 1.35 + 0.80 = 2.15 m) |
| 36 | Shelter sizes | P.1–P.7 4,040 or 7,080 long, 2,455 high, 1,858 deep; P.12 1,438 deep (FE p. 29 and its "already used" paragraph) | `const HEIGHT = 2.455;` `src/shelters.js:6`, `const STANDARD_DEPTH = 1.858;` `:7`, `length: 4.040` `:15`, `length: 7.080` `:19`, `depth: 1.438` `:21` | same |
| 37 | Free passage between the edge and a shelter's fixed parts | at least 1.70 m (TT p. 155; KN-6425, IPR to the maintainer); a side wall may take 0.50 m of the free width (KN-6425, 7.3.5) | a rule's P.3: its middle 3.4 m off the axis at a stand-in (`src/platforms.js:247`), else its back 0.1 m inside the platform's outer edge (`src/platforms.js:193`, `:247`); its side wall ends 0.209 m behind its middle (`back = wall + .14`, `side: .58`, `src/shelters.js:15`, `:233`), so 2.11 m from the 1.5 m edge at a stand-in; no test of the platform's width | same at a stand-in (2.11 m, computed); on an OSM platform under 2.52 m wide it leaves under 1.70 m |
| 38 | Railing height | 1.10 m (TT p. 155; DR p. 208) | `height = 1.1` `tools/street_furniture_models.js:360`; the tubular ones 1.124 / 1.130 (`:393`) | same |
| 39 | Railing pieces and where they stand | 1 m and 2 m segments, about 3 m on and 3 m off, 4 m either side of a shelter, the line 50 cm from the road-side face (TT pp. 270–297; DR pp. 154, 208) | modules of 2.0 and 1.0 m (`RAIL_ALONG, RAIL_LONG, RAIL_SHORT = 1.0, 2.0, 1.0`, `tools/features.py:479`) laid along the survey's railings on platforms | from data |
| 40 | Departure display | 4 m (at worst 2 m) from a shelter, 13 m or 20 m from the sign, the screen from 2.60 m up (TT pp. 306–308) | nothing | not drawn |
| 41 | A bench on a platform | a platform of 2.9 m; the back 0.5 m from the road-side edge, facing the track (FE p. 6; KN-6425) | OSM's benches where they are, turned to the nearest way within `REACH = 15.0` (`tools/features.py:93`–`94`); the shelter's own seat | from data |
| 42 | A cape (boarding from the sidewalk) | a 24 cm edge in the existing 32 cm kerb line, 67.0 m (TT pp. 212–223) | the build's kerb offset (`pl.vienna`), the band from the kerb to `plat.kerb + 2` (`src/platformRules.js:38`) | from data |
| 43 | A plain kerb's height over the carriageway | no plain value in IPR's standard (CK §3); stones 20–24 cm tall; at least 6–8 cm at a raised cycle strip (DR, upstands); lowered is under 80 mm (KN-6110, Z1); measured median 10.4 cm (KN-6110) | `KERB = 0.10` `tools/kerbs.py:52` | same (inside the range; the number is the measured median) |
| 44 | Kerb at a crossing | ČSN: 0.02 m over the road along 4.00 m, ramps 1:8 (KN-6110; `data/truth.json:2611`); IPR's sheets: 0 cm, 2 cm only where drainage needs it (DR, upstands; SF KBS pp. 50–53) | `"kerb": 0.02`, `"width": 4.0`, `"ramp": 0.125` (`data/truth.json:2611`, read by `crossing_rule`, `tools/kerbs.py:70`); OSM `flush` gives 0.0 (`tools/kerbs.py:85`) | same (ČSN); differs by +0.02 m from IPR's sheets |
| 45 | Kerb at a driveway | ČSN: 2–5 cm, 7 where justified (KN-6110, Z1); IPR: a 1:3 bevel, at most 12 cm (OP1) or 8 cm (OP3) over 30 cm (DR pp. 9, 15) | no driveway kerb: the survey's driveway areas are road (CK §5, SF; the class table `tools/zps_layers.py:10`) | not drawn |
| 46 | Kerb at a bus stop | Kassel kerb 20 cm, lowered 16 cm (DR pp. 7–8, 13–14); ČSN bus edge 200 mm, 160 in reconstructions (KN-6425, 6.2.2.4) | no bus stop kerb of our own; the survey's heights | not drawn |
| 47 | Kerbs of a tram island | 24 cm on the track side, ≈ 10 cm on the road side (DR p. 208, the second scaled) | the platform's measured step, kept within `PLATFORM = (0.08, 0.40)` (`tools/kerbs.py:53`) | from data |
| 48 | Kerb cross-sections | OP1 32 × 24, OP2 30 × 20, OP3 25 × 20, OP6 15 × 25, OP7 12 × 25, park kerb 10 × 25 cm; chamfer 2 × 1 cm; pieces 80–160 cm (DR pp. 7–22; CK §3) | a kerb is an upright face in one colour, `const KERB_SIDE = '#8e8a82'` (`src/groundDraw.js:165`); no top band, no joints | not drawn |
| 49 | Kerb radii | corner rounding r 32 / 25 cm, corner pieces r 50 cm, segments for 1–25 m; a waiting island's nose R 1.30 m, a stop's R 1.25 m, a road crossing's R 0.78 m (DR pp. 9–16, 56, 82, 154) | the survey's outlines | from data |
| 50 | Pedestrian crossing over the track, width | at least 4 m, 5 m recommended, a 2.5 m cycle crossing beside (TT p. 70); ČSN 4.00 m, 3.00 m the least (`data/truth.json:2611`, basis) | the survey's crossing area (`src/pedestrianCrossings.js`); an OSM footway's ribbon is 2.5 m (`'footway': 2.5`, `tools/placement.py:458`) | from data |
| 51 | A painted crossing's width | 4.00 m, 3.00 m the least (as row 50) | 3 m: `nx = -hy * 1.5, ny = hx * 1.5` `src/streets.js:121` | differs by −1.0 m (at the norm's least) |
| 52 | A crossing's paving over the track | small grey setts 10/10 or new Prague normal 20–30 × 16 × 16 cm, over any band (TT pp. 72–77; DR p. 76) | the track style's colour under the survey's shape | not drawn |
| 53 | Waiting island | 2.60 m deep, nose R 1.30 m (DR pp. 82, 84) | the survey's island | from data |
| 54 | Road vehicles across a reserved band | 6.50–6.80 m between the band's kerbs (TT pp. 56–60; DR pp. 56, 58) | the survey's road area | from data |
| 55 | Traction pole, height over the ground | most often 8.5 m, 7.5–10.6 m by kind (TT pp. 97–131; DR, poles) | the top 7.14 m over the top of rail whatever the ground: `h = Math.max(3, z + 7.14 - zg)` `src/catenary.js:133`; the mesh `CylinderGeometry(0.12, 0.17, 7.4, 6)` `src/catenary.js:161` | differs by −1.4 m (ground at rail level) |
| 56 | Traction pole, thickness | tubes in steps, type C 324 / 245 / 168 mm; bottoms 220–339, tops 159–168 mm; the lowest step ≈ 3.3 m over the ground (TT pp. 116–131; DR) | a plain cone, radius 0.17 at the foot to 0.12 at the top, so 340 to 240 mm (`src/catenary.js:161`) | differs by +0.07 m at the top, +0.016 m at the foot; no steps |
| 57 | Traction pole from the kerb | 0.50 m behind the sidewalk kerb's face (TT pp. 24–31; DR, bands) | surveyed supports where the layer has them; the rule: 0.45 m past the first sample off the carriageway, sampled every 0.4 m (`return at(lat + 0.45)` `tools/catenary.py:235`; `src/catenary.js:53`) | same (0.45–0.85 m: within the rule's step) |
| 58 | A pole between the tracks | only with the axes 4.00 m apart, so 2.0 m from each (TT pp. 27, 33–36) | surveyed ones kept from `SURVEY_CLEAR = 1.0` off the route (`tools/catenary.py:55`); the rule stands none within `TRACK_CLEAR = 2.3` (`tools/catenary.py:48`) | from data |
| 59 | Wall fittings of the span wires | cast rosettes on bolt patterns 280 × 155 or 305 × 160 mm; strap hangers 215 × 80 mm (TT p. 136; DR) | a disc 0.32 m across, 0.12 m deep: `CylinderGeometry(0.16, 0.16, 0.12, 8)` `src/catenary.js:164` | differs (a round 0.32 m against about 0.31 × 0.16 m) |
| 60 | Contact wire over the rail | not in IPR (TT, "Not covered"); read off photos, ±0.5 m: the tram's wire at ~5.5 m, span wires at ~6–7 m (FE, lamps, pp. 8, 13) | `export const CONTACT_WIRE = 5.34;` `src/models.js:361`; the span `z + 6.74` `src/catenary.js:115` | same (inside the photos' ±0.5 m; no norm value in the notes, see section 4) |
| 61 | Road lamps | swan-neck 8.5–9.5 m, post-top about 8 m; the catalogue's 6–10 m class (FE, lamps, pp. 8, 13; CK, lighting) | no model; the dev overlay's post `light_on_pole: { h: 9, r: 0.09, … }` `src/features.js:25` | not drawn |
| 62 | Historic, park and wall lamps | historic 5–6 m (the under 6 m class), park 3.5–4 m, wall lanterns with no height (FE, lamps, p. 9; CK V51OR–V54MO) | no model; the overlay's `decorative_light_on_pole: { h: 5, … }` `src/features.js:25`, `light_on_building: { h: 7, … }` `src/features.js:26`; no park class | not drawn |
| 63 | Lamp spacing and place | no spacing in any booklet; at the kerb + 0.5 m in the tree and furniture axis (FE, ZZDI p. 34); measured nearest-lamp p50 19–23 m (#1089) | the archive's points, shown in the dev overlay only | not drawn |
| 64 | Gutter grate, size | 392 × 592 mm (older), 405 (430) × 530 mm; square 500 mm outside the reservation and zones (CK §4; DR, grates) | `PlaneGeometry(0.62, 0.36)` `src/streets.js:149` | differs by +0.028 m and −0.032 m |
| 65 | Gutter grate, which way it lies | the long side along the kerb (CK §4, the sheet's p. 2; DR) | the 0.36 m side lies along the record's heading, the nearest street's bearing (`src/streets.js:149`, `:160`; `along_streets`, `tools/features.py:377`) | differs (turned 90°) |
| 66 | Tree pit | unpaved at least 3 m², paved at least 10 m² (CK D019-D, D020-D); root zone 1.8 × 3.6 m (FE, ZZDI p. 36) | the survey's green area up to `PIT = 50.0` m² in a sidewalk, laid flush with it (`tools/ground_mesh.py:743`) | from data |
| 67 | Tree grille | the Prague segment grate 240 × 160 or 180 × 130 cm, 10 mm under the paving (CK D017-V) | nothing | not drawn |
| 68 | Bench sizes | UL.1/UL.2 1,800 × 900 × 660 mm, UL.5 1,800 × 457 × 548 mm (FE p. 29) | slats 1.8 m long (`BoxGeometry(1.8, .030, width)` `src/benches.js:81`); the traced end frame 0.863 high and 0.646 deep with a back (`src/benches.js:12`–`13`), 0.423 and 0.513 without (`src/benches.js:28`) | same (length; the frame's outline within 4 cm) |
| 69 | Where a bench stands | the back 0.5 m from the kerb, facing the walk; 0.8 m (1 m) to the next obstacle; a sidewalk of 3.16 m (FE pp. 4–8) | OSM's place; the front to the nearest way within `REACH = 15.0` (`tools/features.py:93`–`94`, `facing_ways` `:139`) | from data |
| 70 | Waste bin | UK.1 675 × 1,030 × 375 mm; UK.2, UK.4, UK.5 "matching the table" (FE p. 29 and its "already used" paragraph) | `'bin-large': { catalogue: 'UK.2', length: .675, depth: .375, rimY: .803, high: 1.015, base: .060 }` `tools/street_furniture_models.js:176` | same |
| 71 | Bicycle stand | US.4 590 × 1,010 × 63 mm; stands at least 1 m apart (FE "already used"; CK V23PR) | 0.590 wide and 0.063 deep (`leg = .2755`, `sweep(…, .0195, .0315, …)`, `tools/street_furniture_models.js:225`, `:256`), the top bar at 0.892; `const STAND_GAP = 1.0;` `src/furniture.js:14` | same |
| 72 | Bollard | US.3 100 × 1,100 × 60 mm, the oval's long axis across the kerb (FE p. 29; CK V26PR) | the pack's model, built from `barrier-lod.js`, which is not in the repo (`tools/pack_street_furniture.py:27`); its height for the near rule `size: 1.1` (`src/furniture.js:20`) | same (the height; its section could not be read here) |
| 73 | Drinking fountain | a column 0.9–1.5 m, about 0.3 m wide (FE, fountains pp. 4–5) | no model; the overlay's `fountain: { h: 1, r: 0.6, … }` `src/features.js:31` | not drawn |
| 74 | Parcel lockers, chargers, safety barriers | a locker 2.15 m to its cornice; a slow charger about 0.1 × 1.1 m (FE, boxes p. 15; ZZDI p. 15) | not read from any source (`OSM_KINDS`, `tools/features.py:77`) | not drawn |
| 75 | Lane width | 3.00 m lanes beside the band, 2.00 m parking, 1.50 m cycle facility (TT pp. 24–36) | an OSM ribbon: `int(t["lanes"].split(";")[0]) * 3.2` (`tools/placement.py:472`, `tools/city_osm.py:96`); a street's drive line `LANE = 1.75` off its centreline, half of 3.5 m (`tools/street_profile.py:409`); surveyed carriageways are the survey's | differs by +0.2 m a lane (OSM ribbons); +0.5 m (the drive line's lane) |
| 76 | Carriageway crossfall | 2.5 %, 2.0 % in reconstructions (KN-6110, 9.5) | `street-crossfall` 0.025 (`data/truth.json:730`) | same |
| 77 | Sidewalk crossfall | 0.5–2.0 % falling to the kerb (KN-6110, 9.5) | `sidewalk-crossfall` [0.005, 0.02] (`data/truth.json:733`) | same |
| 78 | Sidewalk width | no minimum in the catalogue (CK §7); a clear walk of 1.5 m (2.2 m); with a bench 3.16 m (FE pp. 4–5) | the survey's areas; an OSM footway's ribbon 2.5 m (`tools/placement.py:458`) | from data |
| 79 | Sidewalk paving units | cut mosaic 6 × 6 cm (a row ≈ 6.25 cm with its joint), split mosaic 5/7, concrete 20 × 20 × 8 cm with joints over 3 mm, tactile pavers 20 × 10 × 8 (DR, laying patterns; SF; ST §4–5) | one colour, `sidewalk: '#a39d90'` (`src/groundDraw.js:15`) | not drawn |
| 80 | Carriageway setts | large setts 16 × 16–30 × 16 cm, joints at most 15 mm, rows across the driving direction; small setts 8–12 cm, joints at most 10 mm, in rings or rows (DR, laying patterns; SF, materials) | one colour, `road: '#55565a'` (`src/groundDraw.js:15`); nothing reads a street's surface | not drawn |
| 81 | Facade border and bands of a sidewalk | a border of 6 × 6 granite, at least 3 rows, 0.2–0.4 m; a door zone of at least 25 cm; KBS's three bands (SF, BSE and KBS; DR) | nothing | not drawn |

## 2. Differs

Most visible from the cab first. "Strips" are the page's own platform strips: 15 of 338 platforms on the five lines,
and every platform of a place the survey does not cover.

1. **Row 55, 56: the overhead line's poles** (every pole of every line). They would stand about 1.4 m taller, in two or three steps instead of a cone, with a thinner top; with the catalogue's RAL 7021 they would be near black instead of grey-green `0x4b5a4f` (`src/catenary.js:161`). The span wire then hangs further under the pole's top.
2. **Row 51: painted crossings.** The zebra's bars would be 4 m long across the walk, not 3 m: each crossing the tram passes a third wider.
3. **Row 23: a strip's edge.** It would lie 1.35 m from the axis, not 1.5 m: the gap between the T3's body (1.25 m, `src/tram.js:14`) and the edge goes from 0.25 m to 0.10 m, which shows at the doors and in the mirror.
4. **Row 25: a strip's top.** 0.24 m over the rail head instead of 0.18 m: a taller kerb face beside the tram and a smaller step up into the car. The lab's people stand on `GAME_PLATFORM_Y` too (`tools/saloon.py:176`).
5. **Row 31: a strip's ends.** A 2 m ramp at 1:9 down to a crossing instead of an upright face.
6. **Row 27: a stand-in's length.** 35.3 m instead of 30 m: today's strip is 0.4 m shorter than a coupled pair of T3. No stop of the five lines is a stand-in.
7. **Row 6, 75: OSM ribbons** (only where the survey has no street). A tram street would be 0.3 m wider per track, and a street with tagged lanes 0.2 m narrower per lane.
8. **Row 8–11: the bed's edge where the survey has no area of the track's style.** Embedded and setts 5 cm wider (30 cm behind thresholds); grass and ballast would follow the type of band, which the code does not know. The band of the bed's colour beside the rails changes width.
9. **Row 65, 64: gutter grates.** Each would turn by 90° to lie along the kerb, and be 0.592 × 0.392 m (or 0.50 m square outside the reservation and zones). Seen only at walking speed near the track.
10. **Row 59: wall rosettes.** An upright cast plate about 0.31 × 0.16 m instead of a round disc.
11. **Row 2: the rails.** Done in #1407: the groove reads as part of each rail's strip.
12. **Row 44: kerbs at crossings, against IPR's sheets only.** Flush (0 cm) instead of 0.02 m; ČSN's 0.02 m is what the fact cites, so nothing changes unless IPR's sheets are to win.
13. **Row 1: the gauge.** 5 mm in the drawing, not visible. The three constants (1.435, 0.72 × 2, 1.5) are worth one name; `tools/cross_level.py:84`'s 1.5 turns a tilt into a cross-level (`c = np.clip(-sm * GAUGE, …)`, `:246`): read with 1.435 the same tilt gives 4.3 % less. Its comment says rail centres, which 1.5 m may well be; the fix session decides which is meant.

Not a size, but the same list would have it: unmarked track is drawn as panels (`src/world.js:347`), which IPR's
standard has for no new track (TT, "Against what we do"); the setts' colour `#7a7268` is browner than every measured
granite (ST §2).

## 3. Not drawn yet

What the standards would give each feature when it is made.

**Track surface detail (rows 3, 18–21, 52)**
- Setts: rows of 0.16 m plus a 1–4 cm joint across the rails, lengths 0.16–0.32 m, one lengthwise row along each rail; 1.32 m between a track's rails, 1.95 m between two tracks (DR p. 78; ST §2).
- Panels: joints across every 3.0 m (or 0.7, 1.5, 6.0 m), 180 mm thick; no width in any note (ST §8).
- Ballast: sleepers every 0.66 m, about 0.15 m of each top showing (ST §10, a photo).
- Crossings over grass or ballast track paved in grey setts 4–5 m wide (TT pp. 70–77).
- Thresholds: a line at the edge of a band at road level; the drawings give no width (DR pp. 30, 31, 37).
- Rails: no profile or groove in IPR's notes; `data/truth.json:707` names NT1 and 49E1.

**Stops (rows 32–34, 40)**
- The boarding stone: 0.25 m wide (OP3/35-40), 0.32 m at a cape (OP1) (DR p. 14).
- The safety strip: 0.50 m from the edge's face, dark grey (DR p. 154); ST §12 measures about six dark rows on a photo.
- Tactile: a signal strip 0.80 m wide at the boarding point between 0.25 m edgings, a warning strip 0.40 m, guidance at least 1.5 m with gaps of at most 8 m (DR p. 154).
- Ramps: 2.00 m at 1:9 from 0.24 m to 0.02 m; on a 50 ‰ grade 1.25 m and 2.95 m at 1:8 (DR pp. 236, 238).
- Departure display: 13 m (one tram) or 20 m (two) from the sign, 4 m from a shelter, the screen from 2.60 m up (TT pp. 306–308).
- Shelters not modelled: P.8 4,040 × 2,455 × 3,420, P.9 2,785 × 2,455 × 1,858, P.10 on a slab 4,700 × 2,300 × 200 mm (FE p. 29).

**Kerbs (rows 45, 46, 48)**
- A top band: 0.32 m (OP1, the old and compact city), 0.25 m (OP3, after 1945), 0.15 / 0.12 m at sunk kerbs (OP6 / OP7), 0.10 m in parks; a 2 × 1 cm chamfer; joints every 0.8–1.6 m (DR pp. 7–22).
- Driveways: a bevel falling at most 0.12 m (OP1) or 0.08 m (OP3) over 0.30 m, the sidewalk's level kept across (DR pp. 9, 15; SF KS2 p. 41); ČSN 2–5 cm (KN-6110).
- Bus stops: Kassel kerb 0.20 m, lowered 0.16 m, pieces of 1.00 m with a 0.15 m run-out at the foot (DR pp. 7–8).

**Street lamps (rows 61–63)**
- Heights by family: swan-neck road lamp 8.5–9.5 m with an arm of about 1.5–2 m, post-top road lamp about 8 m, historic 5–6 m, park 3.5–4 m, tall multi-arm 11–12 m (FE, lamps; photo scale ±0.5 m).
- Poles: about 0.25–0.35 m at the ground; RAL 7021, dark green in the reservation (FE; CK rule 5).
- Place: at the kerb + 0.5 m in the tree and furniture axis (FE, ZZDI p. 34). No spacing in any booklet.

**Sidewalk and carriageway paving (rows 79–81)**
- Mosaic rows of 6.25 cm; concrete 20 × 20 cm in half bond across the walk, joints 3–10 mm; large setts 16 × 16–30 cm across the driving direction, joints to 15 mm; small setts 8–12 cm in rings (DR, laying patterns).
- A facade border of three rows of 6 × 6 granite, 0.2–0.4 m; a door zone of at least 0.25 m (SF, BSE and KBS).
- Tactile at crossings: warning 0.30–0.40 m, signal 0.80 m, in 20 × 10 cm pavers (SF; DR).

**Street furniture and detail (rows 67, 73, 74)**
- Tree grille 2.4 × 1.6 m or 1.8 × 1.3 m, 10 mm under the paving (CK D017-V).
- Drinking fountain: a column 0.9–1.5 m, the tap at 0.75–1.0 m, a paved approach 1.5 m wide (FE, fountains).
- Parcel locker 2.15 m to its cornice, RAL 7048 / 7044; a slow charger about 0.1 m across and 1.1 m high, at most 1.7 m (FE).
- Unused catalogue pieces with sizes: benches UL.3/UL.4 1,800 × 870 × 575, UL.6 1,800 × 453 × 546; bins UK.1, UK.3, UK.6–UK.8; posts US.1, US.2 (FE p. 29).

## 4. Could not match

**Standards with no clear counterpart in the code**
- Mastic asphalt 4 cm thick in a stop, 2 × 4 cm where cars drive (TT pp. 16–17): a layer, nothing to draw.
- The inlet's shaft under a grate, ≈ 1.48 m deep (DR, grates p. 3); the grates' slot counts and sizes.
- Kerb locks and connectors (16 × 3 cm lock; connectors 64 / 60 / 50 cm) (DR pp. 7–18).
- Island layers (≈ 8 paving, 4 bedding, 20 concrete, 20 base cm) (DR p. 209).
- Pole foundations, flanges and the 0.30 m sleeve at the foot (DR, poles); the lamp variant's 60 mm top hole.
- The crossing marking's arc R 4.76 m at a road across the band (DR pp. 56, 58).
- The safety distance from a shelter or railing to the road, at least 0.25 m (TT p. 154): our railings and shelters are the survey's or a rule's with no such test.
- Bench slopes (to 6° four-legged, 7° two-legged) and rows (0.8–1 m gaps) (FE pp. 8–9): no placement rule of ours.
- Park path widths (3.5 m, 1.5–3 m, 2 m) and planting bands (SF, PRK): paths are the survey's or OSM's.
- Design speeds, grades and vertical radii (KN-6110, tables 2, 12–14): the radii are facts by OSM class in `data/truth.json` `streetGeometry` (measured, with the norm behind them), not a size anything draws.
- A stop's grade of at most 5 % and the edge running 0.50 m past its ends (KN-6425, 7.2, 7.3.1): the track's and the survey's.

**Constants in the code with no standard found in these notes (candidates for research)**

| what | the constant | where |
|---|---|---|
| Contact wire over the rail | `export const CONTACT_WIRE = 5.34;` (no source beside it; the notes have only photo readings of ~5.5 m) | `src/models.js:361` |
| The wire's lowest height and grade | `WIRE_MIN = 3.9` (the T3's collector), `WIRE_GRADE = 1 / 250` | `src/wire.js:14`, `:17` |
| The wire's zig-zag | none: the wire follows the track's axis | `src/catenary.js:17`–`27` |
| Span wire over the rail, pole top over it | `z + 6.74`; the top 0.4 m higher (`z + 7.14`) | `src/catenary.js:115`, `:133` |
| The delta hanger | `const DELTA_RISE = 0.45, DELTA_HALF = 1.0;` | `src/catenary.js:13` |
| Pole spacing | `s += 12 if R < 50 else 18 if R < 100 else 25` (calibrated on the surveyed spans' median 24–26 m; IPR gives none) | `tools/catenary.py:244`, `src/catenary.js:77` |
| A pole on a bridge | `BRIDGE_LAT = 8.4` | `tools/catenary.py:45`, `src/catenary.js:40` |
| No pole this near a track | `TRACK_CLEAR = 2.3` | `tools/catenary.py:48` |
| A bracket arm's reach | `ARM = 9.0` | `tools/catenary.py:54` |
| Panels' bed half width | `"panels": 1.9` (the survey's median; IPR has no panel band) | `tools/track_beds.py:50` |
| Rail over a grass track | `"metres": 0.04` ("design value: high grass variant") | `data/truth.json:565` |
| The drawn rail head's colour and the bed's old width | `'#c4c7cc'`; `BED = 2.7` | `src/railStrip.js`; `tools/track_styles.py:83` |
| Road widths by OSM class | `ROAD_WIDTH = {'motorway': 16, 'trunk': 14, 'primary': 12, 'secondary': 10, 'tertiary': 8, … 'residential': 6.5, … 'service': 4, 'pedestrian': 6, 'footway': 2.5}` | `tools/placement.py:456`, `tools/city_osm.py:35` |
| Width per OSM lane | `* 3.2` (IPR draws 3.00 m lanes; ČSN's lane widths are not in the notes) | `tools/placement.py:472`, `tools/city_osm.py:96` |
| A zebra's bars | 0.5 m on, 0.5 m off: `if (acc % 1.0 > 0.5 || acc < 0.4) continue;` | `src/streets.js:120` |
| OSM ribbons over the ground | `lift = r.f ? 0.16 : 0.12` | `src/streets.js:72` |
| Manhole cover | `CircleGeometry(0.32, 14)`, 0.64 m across (the catalogue's round Prague cover has no size, CK §5) | `src/streets.js:143` |
| Above-ground hydrant | `CylinderGeometry(0.11, 0.14, 0.85, 8)` | `src/streets.js:150` |
| A stand-in's width and its shelter | `1.5, 4.1`; the shelter's middle `-3.4`, whose back wall then stands 0.23 m past the strip's outer edge (3.4 + 0.929 against 4.1) | `src/platforms.js:233`, `:247` |
| A rule's shelter along the platform | `stop.target - 12`; `SHELTER_BACK = 12` | `src/platforms.js:250`; `tools/network.py:2725` |
| A platform given by its cars: its sign's pole | `POLE_OFF = 2.5` (the survey's median of 700 poles) | `tools/city_platforms.py:67` |
| An OSM line platform's width | `Math.max(2.4, Math.min(3.5, …))` | `src/platformRules.js:15` |
| Where waiting people stand | 0.9 m in from the edge, 1.6 m deep at most | `src/platformRules.js:97` |
| The stop sign's post | frame `W = 0.56`, rails 3.45 m tall (IPR's chapter 10, stop signs, is missing from v1.00) | `src/models.js:1103`, `:1106` |
| A traffic sign's pole | `CylinderGeometry(0.04, 0.04, poleH, 6)`, colour `0x6a6a6a` (the catalogue: RAL 7021) | `src/models.js:915` |
| Tree trunks | `CylinderGeometry(0.18, 0.25, 3, 5)`; crowns `CROWN = 2.6`; `TRACK_MIN = 2.2` | `src/trees.js:163`, `:26`, `:27` |
| Walkers and cars from a track | `const TRACK_CLEAR = 2.8;` | `src/traffic.js:31`, `tools/network.py:752` |
| The surveyed shelters' holes | `SINGLE, DOUBLE, HOLE_WIDTH = (3.7, 4.3), (7.5, 8.2), (1.2, 2.0)` (measured; the catalogue's double is 7.08 m) | `tools/features.py:418` |
| Dev-overlay posts with no model | `pole: { h: 8, … }`, `lattice_mast: { h: 14, … }`, `traffic_sign: { h: 2.6, … }`, `stop_sign: { h: 2.9, … }`, `clock: { h: 4.5, … }`, `advertising_column: { h: 3, r: 0.6, … }`, `bollard: { h: 0.9, r: 0.07, … }` (the catalogue's bollard is 1.10 m) | `src/features.js:27`–`35` |
