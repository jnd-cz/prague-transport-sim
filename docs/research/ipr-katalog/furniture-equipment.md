# IPR Praha's furniture and equipment booklets: benches, lamps, fountains, chargers, parcel boxes (#1095)

Read 2026-12-06 from the text layers in `raw/reference/ipr-katalog/` (pdftotext). The pictures and drawings were read
as pages rendered locally by Firefox's built-in pdf.js (Playwright, network blocked); "figure only" marks a fact only a
picture holds. Heights read off a photo's scale bar are ±0.5 m. "p." is the PDF page. Our side at b92eed8b.

| file (`mobiliar-…`) | title | issuer | date / version | status | PDF pages |
|---|---|---|---|---|---|
| `novy-mestsky-mobiliar` | Nový městský mobiliář | IPR Praha, KVP (design Olgoj Chorchoj) | 2022 | working version of the catalogue | 32 |
| `pravidla-umistovani-lavicek` | Pravidla umisťování laviček | IPR Praha, Sekce detailu města, KVP | September 2022 | issued for comment | 12 |
| `vydejni-boxy` | Pravidla pro umisťování výdejních boxů | IPR Praha, KVP | 2022, update 2025 (v2.0) | annex 1 to a council resolution (number blank) | 24 |
| `zzdi-dobijeci-infrastruktura` | Zásady zřizování dobíjecí infrastruktury (ZZDI) | IPR Praha | 10/2022 update | annex 1 to council resolution 2838 of 31 Oct 2022 | 47 |
| `pomale-dobijecky` | Pomalé dobíječky (case study, Praha 6 Bubeneč) | IPR Praha | 04/2020 | working material for discussion | 12 |
| `ev-ready-lampa-zadani` | Zadání redesignu EV-Ready lampy pro Prahu | IPR Praha, KVP with KDI | 04/2020 cover, 04/2022 colophon | internal working material | 16 |
| `pitka` | Pítka: standard pražských pítek (above ground) | IPR Praha, with PVS's draft technical standard (RIPS projekt) | 30 Sep 2019 | working material | 28 |
| `bezpecnostni-zabrany-reserse` | Bezpečnostní opatření, Appendix I: foreign examples | IPR Praha (plug-in to the Manual) | undated | working; not for free distribution until photo rights are cleared | 16 |

Two facts from outside these eight bear on them and are cited where used: the 2022 catalogue booklet
(`katalog-2022-brozura.pdf` p. 42) and the tram track standards (`detaily-standardy-tramvajovych-trati.pdf` p. 111).

## New city furniture: what we do not use yet (`novy-mestsky-mobiliar`)

The booklet has no lamps and no placement rules; its summary table (p. 29) gives every element's size. Frames are
aluminium alloy, RAL 7021 matt; bench wood thermo-ash, dark, oiled; bin cladding perforated expanded steel 2 mm, RAL 7021.

| code | element | L × H × W (mm) | note |
|---|---|---|---|
| P.8 | shelter, two-sided | 4,040 × 2,455 × 3,420 | sides 1,080, citylight 1,350 |
| P.9 | shelter, shortened | 2,785 × 2,455 × 1,858 | perch seat, no side, no citylight |
| P.10 | shelter, mobile | 4,040 × 2,455 × 1,858 | on a precast slab 4,700 × 2,300 × 200 |
| UL.3 / UL.4 | bench, two legs, back (/ arms) | 1,800 × 870 × 575 | anchored 100 mm, 970 overall |
| UL.6 | bench, two legs, backless | 1,800 × 453 × 546 | 553 overall |
| UL.7 / UL.8 | picnic table / picnic bench | 2,000 × 740 × 890 / 2,000 × 453 × 546 | two legs each |
| UK.1 / UK.3 | large bin / sorted-waste bin, flat lid | 675 × 1,030 × 375 / 1,015 × 1,030 × 375 | UK.3 three containers |
| UK.6 / UK.7 | bin on a post, no lid / bag bin | 450 × 1,100 × 375 / 450 × 1,100 × 377 | |
| UK.8 | plastic bin | 545 × 673 × 303 | |
| US.1 / US.2 | dog-bag post / bag holder on a bin post | 165 × 1,500 × 110 / 186 × 550 × 165 | US.1 1,600 overall |
| US.3 | post (bollard) | 100 × 1,100 × 60 | flat section |

Already used and matching the table: P.1–P.7, P.11, P.12 (`src/shelters.js` LAYOUTS: 4,040 or 7,080 long, depth 1,858,
P.12 1,438 with a 1,290 cantilever and marked for tram islands), the glass dot bands at 800–1,000 and 1,400–1,600 mm
(dots 50 mm, pitch 125 mm), Z.1–Z.14 and the printed Z.S panes, UK.2/UK.4/UK.5, US.4 (590 × 1,010 × 63).
Four-legged benches: UL.1/UL.2 1,800 × 900 × 660 (anchors 1,660 × 511), UL.5 1,800 × 457 × 548 (anchors 1,660 × 392).

## Bench placement (`pravidla-umistovani-lavicek`)

Bench depth x = 0.658 m, length 1.8 m. The rules follow ČSN 73 6110 and ČSN 73 6425-1.

- **Around a bench** (p. 4): 0.5 m free in front of it, measured from the edge of the clear walking strip; 0.8 m
  (better 1 m) to the next obstacle on at least one side, with 1.2 m depth there for a wheelchair or pram. No other
  furniture in that space.
- **Sidewalk along a carriageway** (p. 4–5): back to the road, 0.5 m from the kerb, facing the walk; 0.5 m legroom,
  then a clear walk of 1.5 m (2.2 m optimal). Sidewalk needed: 2.5 m + x ≈ 3.16 m; 2.75 m + x ≈ 3.41 m when the walk
  runs along a wall or fence (0.25 m off a fixed obstacle).
- **Stop platform or island** (p. 6): bench faces the track, its back 0.5 m from the road-side edge; free width in
  front 2.2 m (2.5 recommended), 1.7 m in tight places (2.0 recommended). Platform needed: 2.9 m.
- **Park paths** (p. 7): 1.5 m (2.2) walk + 0.5 m legroom + x + a margin to the lawn (one paving unit, or 0.2 m):
  2.9 m. On unbound park surfaces only on a drained pad at least 0.8 m wider than the bench.
- **Perpendicular to the street** (p. 9–10, in the tree strip, also used across a slope): 0.25 m + 1.5 m walk + bench
  length + 0.5 m to the kerb = 2.25 m + 1.8 m ≈ 4.05 m. In tight places a one-seat chair (VO3MO) instead.
- **Rows** (p. 8): single benches 0.8 m (1 m) apart, or butted with the end ones 0.8 m from obstacles; equal gaps.
- **Slopes** (p. 9): four-legged UL.1/UL.2/UL.5 up to 6° (10.5 %) along the slope, only the rear legs slightly sunk;
  two-legged UL.3/UL.4/UL.6 up to 7° (12.3 %), seat kept level and sunk: front edge 0.32 m at the low end, 0.422 m
  mid, 0.524 m at the high end. Photos p. 11: Čelakovského sady, 4.7–5.7° (figure only).
- Preferred spot: in the tree row, along or across the kerb, for shade, on level ground (p. 3).

## Parcel boxes (`vydejni-boxy`)

- **Order of preference** (p. 11–14): inside buildings (transit vestibules, arcades, shops, garages); built into a
  façade opening or a fence bay (front only exposed, not above the fence); against a suburban building without context
  (petrol station, supermarket); in a niche, a gable wall, a passage; free-standing last, easiest on a parking lot's
  island. New streets: always integrated into buildings; free-standing not wanted in compact districts at all.
- **Space** (p. 9, 12): 1.0 m to handle parcels and doors + 1.5 m clear passage to the next obstacle (kerb, parked car,
  façade). Operators call the resulting ~2.9 m too much (p. 23). Controls at most 1.4 m high.
- **Not allowed** (p. 9): near monuments or art in visual competition, in view axes, near significant trees, in the
  sight triangles of junctions; no supply by vehicles standing on sidewalks or in green (p. 8).
- **Slopes** (p. 14): at most 0.15 m height step (3 % over a 5 m box); no big levelling platforms.
- **Look** (p. 15–17): height to cornice 2.15 m; continuous plinth; no full-width canopy; logo at most 10 % of the
  door face, at most two colours. Palette RAL 1035, 7048, 9006 (metallic), 7044, 9002, 7004; default body RAL 7048,
  doors RAL 7044. Most boxes are solar-powered and bolted down or set on a precast base (p. 20).

## Charging (`zzdi-dobijeci-infrastruktura`, `pomale-dobijecky`)

- **Kinds** (ZZDI p. 13): slow ≤ 22 kW per point (long stays, a street furniture item); fast > 22 kW, only in
  buildings, hubs, petrol stations and lots, never in the street network.
- **Sizes** (p. 15, 17–18, 44): slow post ideally bollard-like (~0.1 m diameter, ~1.1 m); limits 0.2 m³, 1.7 m high,
  0.6 m largest plan side; sockets only (no fixed cables) on mixed-use streets; cabinet ≤ 0.6 × 0.4 m, none
  free-standing in the PPR or the old grown districts; battery store ≤ 5.0 × 2.2 × 2.2 m, only on a parking space.
  Matt RAL 7021 on ≥ 90 % of the surface, edges rounded ≥ 5 mm, no ads (p. 14). Wheel stop 0.5 m before a post in
  perpendicular parking (1.5 m at a disabled space); no protective posts or coloured paint (p. 18).
- **Where** (p. 20–22, 31–39): in buildings first, then lots, then streets, where EV-ready lamps come first and a
  free post only in justified cases such as a street lit by span wires. Not in: two-way streets under 12 m, one-way under 10.5 m,
  streets with current or planned trams (unless trams run apart from cars), squares, monument forecourts, pedestrian
  zones and lively high streets. In a bay: on the island between spaces, ≥ 1.5 m wide, or in a 2.5 m space. On a
  sidewalk only over 5 m wide.
- **Clearances** (p. 34–35): in line with existing furniture and signs; in a tree row in the tree axis (on a grass
  strip at the first or last tree by the corner); otherwise 0.5 m from the kerb. Passage ≥ 2 m (two 0.75 m modules +
  0.25–0.5 m offsets), 1.75 m beside greenery; an EV lamp replacing a wide-based lamp may keep the old 1.0–1.5 m.
  Cycle route on a sidewalk keeps 4 m. Out of sight triangles and away from entrances.
- **Trees** (p. 8, 36): stable root plate radius 1.5 × trunk diameter (≥ 0.5 m); critical root zone 7 × diameter, or
  1.8 × 3.6 m for street trees under 0.45 m in paving; ducts there ≥ 0.8 m deep, sleeves 1.5 m past the tree axis.
- **Street types** (p. 21–28): a standard compact-city street is 18–19 m between façades. Four building types: grown
  (PPR-like), block (incl. hybrid, heterogeneous), family houses (village, garden city), modernist (incl. campuses).
- **Bubeneč study** (pomalé p. 2–3; plans p. 4–12): in 18–19 m streets only slim socket posts fit, the electrics in a
  backless bench block 1.5–2 × 0.45 × 0.45 m under a street tree; cable reach ~10 m; posts at the kerb for parallel
  parking, in the bays for perpendicular. Most studied streets are lit by span wires, no lamp poles in the profile.
  Profiles (figure only): Charlese de Gaulla 3.40 + 7.05 + 3.40 m, Verdunská 3.00 + 7.50 + 3.45 m.

## Drinking fountains (`pitka`)

- **Two types** (p. 4–5): bottle-filling (stream down) on a metal column 0.9–1.5 m, tap at 0.75–1.0 m in brass or
  stainless contrasting with the body, button 0.6–1.2 m, an overflow bowl for animals; drinking (stream up) 0.75–1.1 m
  with a bowl, 0.7 m clear under it for a wheelchair. Both: pictogram plus Braille, a paved approach 1.5 m wide.
- **Colour** (p. 5): that of the furniture round it; RAL 7021 in the compact city, RAL 7004 (or galvanised, stainless)
  in garden, modernist and mixed districts; dark green in the PPR, where the cast-iron historicist types fit.
- **Where** (p. 7): small squares, nooks, widened corners (outside the basic street profile), parks, near playgrounds
  but outside the play area (misters inside).
- **Existing** (p. 6, 10–15): a list of 81 places (one, vrch sv. Kříže, with 7), mostly Prague 1–3 and 5–8;
  surveyed in Sept 2019: Old Town 8, New Town ~15, many historicist hydrants with a tap and shell, stone bowls, art.
- **PVS's concept** (p. 17–28): all stainless above ground; water 1 Apr–31 Oct, removed for winter; push-button with a
  time limit; a two-chamber precast shaft (each 1.0 × 0.8 m, 1.65/1.8 m high) under or near it (drawings p. 23–28).

## Safety barriers (`bezpecnostni-zabrany-reserse`)

Photos only, no dimensions (figure only, p. 4–16): fixed granite or concrete blocks matching the paving; barriers that
are benches, planters, tree plinths, lettering or sculptures; retractable bollards (shallow or deep foundation); a
turntable with bollards; mobile concrete blocks (interlocking, cones). Czech temporary "City" and "Delta" blocks are
named as the disruptive kind. For us: the categories, nothing to measure.

## Lamps, pulled together

What the booklets say about Prague's street lighting (none gives spacing; #1089 measured nearest-lamp p50 19–23 m):

| family | luminaire height | pole | colour, where | source |
|---|---|---|---|---|
| road lamp, swan-neck arm ~1.5–2 m | 8.5–9.5 m | stepped steel; 0.25 m to 1.2–1.35 m, collar 0.42–0.50 m at ground | dark green (photo) | lamp p. 8 (figure) |
| the same as a joint pole carrying tram span wires | ~9.5 m | as above, wires at ~6–7 m | dark green | lamp p. 8 right |
| post-top road lamp | ~8 m | grey, 0.30 m at ground; tram wire at ~5.5 m | grey | lamp p. 13 |
| tall multi-arm pole (three luminaires) | ~11–12 m | grey galvanised, 0.35 m; carries signals | grey, in the PPR | lamp p. 12 |
| crook-top pole carrying traffic signals | > 8 m (signals at ~6.5–7.5 m) | slim, dark | anthracite | lamp p. 6–7 |
| historic: ornamental cast base on a tall pole that also carries wires, bracket lantern | ~6 m | base 0.66 m at ground, 0.33 at 1.63 m, 0.15 at 2.5 m | green | lamp p. 9 |
| historic candelabra (background) | ~5–6 m | ornamental cast iron | dark | lamp p. 9 |
| park post-top lamp | ~3.5–4 m | ~0.09 m shaft | dark green | lamp p. 9 |
| span wire across the street | - | none in the profile | - | pomalé p. 2; ZZDI p. 21 |
| octagonal traction pole made for lighting (OS … VO) | - | 10–11 m long, 12–32 kN | - | tram standards p. 111 |

- **Colour**: lamp poles, traction poles, signals and metal furniture are RAL 7021 throughout Prague; another colour
  only by a written decision (brochure p. 42). The PPR uses a dark green (pitka p. 5); the photos show both and
  galvanised grey poles.
- **EV-ready lamp** (lamp p. 3–11): Design 0, today's: a square housing of certified modules and a wallbox bolted to a
  standard pole, ~1.3 × 0.40 × 0.65 m, pole ≤ 0.15 m; cheap, opposed by the heritage bodies. V1: round metal base,
  0.62 m at the foot tapering to 0.48 m, 1.4 m high, wallbox up to 1.85 m, RAL 7021 anti-graffiti; "a lamp from
  50 m"; accepted in heritage zones, not in the PPR. V2: a thick round pole 0.30–0.35 m up to 2.55 m, then 0.15 m;
  socket module at ≤ 1.85 m; only on poles ≥ 6 m. ZZDI: span-wire lighting must not be removed for EV lamps (p. 21).

## Against what we do

| ours | where | the booklets | difference |
|---|---|---|---|
| bench heading: toward the nearest footway or carriageway point within 15 m | `tools/features.py` `facing_ways` | on a sidewalk the back is to the road, facing the walk; at a stop it faces the track | a bench whose nearest way is the carriageway faces the road |
| bench placement "clear of walking and boarding paths", no numbers | #889 | 3.16 m sidewalk (3.41 by a wall), 2.9 m platform, 0.8 m sides, ≤ 6°/7° slopes | numbers to check against |
| bench variants called UL.1–UL.3 | `src/benches.js` header, ASSETS.md | the three are four-legged: UL.1, UL.2, UL.5; UL.3 is two-legged | labels |
| every waste basket is UK.2 | `src/furniture.js` KINDS | eight bins; no rule which goes where | none to take from here |
| lamp placeholders 9 m (pole), 5 m (decorative), 7 m (wall) | `src/features.js` PLACEHOLDER | road 8–9.5 m, historic 5–6 m, park 3.5–4 m | close; no park class |
| fountain placeholder 1 m, radius 0.6 m | `src/features.js` | column 0.9–1.5 m, ~0.3 m wide; 81 listed places vs our 155 survey points | the survey's code may include ornamental fountains |
| furniture metal 0x35383a | `tools/street_furniture_models.js`, `src/benches.js` | RAL 7021 matt everywhere | matches within a shade |
| shelter dot bands, P.12 depth, Z.S print | `src/shelters.js`, pack | p. 10–11, 17, 29 | match |
| no chargers, parcel boxes, fountains or barriers drawn | `tools/features.py` OSM_KINDS | sizes, colours and places above | not read from OSM |

## Proposals

- Bench facing: where the nearest way is a carriageway, turn the bench's back to it; on a platform face the track
  (bench booklet p. 4, 6); measure on the 52 tagged benches again. `lane:world` #14
- Bench clearance check: keep an OSM bench only where the kerb-to-walk strip fits 0.5 + 0.66 + 0.5 m and 1.5 m of walk
  remains, 2.9 m on a platform; log the rest in the F8 overlay. `lane:assets` #889
- Benches on slopes over 6° stand two-legged with the sunk-leg rule, over 7° are logged. `lane:assets` #889
- Rename the bench variants UL.1, UL.2, UL.5 in `src/benches.js` and ASSETS.md. `lane:assets` #734
- Lamp models: five families from the table (swan-neck road, post-top road, joint traction pole, historic
  candelabra, park post-top), RAL 7021, dark green in the PPR. `lane:assets` #734
- Lamp family by the archive's code and place: 606570 as historic candelabra, 606560 by street class (park paths
  3.5–4 m), 606561 as a wall bracket; logged as a heuristic. `lane:world` #1089
- Spacing-rule fallback: put a lamp at kerb + 0.5 m in the tree and furniture axis (ZZDI p. 34; ČSN 73 6110 offset),
  not at a fixed offset from the way's axis. `lane:world` #1089
- Span-wire streets: a lit residential street with no archive pole along it (the Bubeneč case) gets span-wire lamps,
  beside the hook-hung ones of #734. `lane:world` #1089
- Calibrate the survey's 155 fountain points (408170) against the 2019 list of 81 places before modelling them as
  drinking fountains. `lane:world` #1089
- Drinking-fountain model: a 1.2 m column, tap, bowl, RAL 7021 / 7004 / PPR green by district. `lane:assets` #734
- Parcel lockers (OSM `amenity=parcel_locker`) as a kind: a 2.15 m box against a wall or fence, RAL 7048 / 7044.
  `lane:world` #14
- Rows of bollards (OSM ways) as US.3-like posts, 1.1 m. `lane:world` #14
- Unused catalogue pieces into the pack when a source asks for them: P.8, P.9, P.10, UL.3/4/6/7/8, UK.1/3/6/7/8,
  US.1/2. `lane:assets` #734

## For newly built areas (the user's idea, #1095 point 4)

A district the survey does not yet show (#986's newer buildings, #1089's 211 km of unsurveyed streets) could be
furnished by these rules from its street layout alone, each object marked as generated (F8 overlay):

1. **Street type** from the ZZDI typology (block, family houses, modernist) and its width: 18–19 m façade to façade
   in the compact city; sidewalks from the bench widths (≥ 3.16 m for a sidewalk bench).
2. **Lamps**: in the tree and furniture axis, kerb + 0.5 m, at the measured 19–23 m (#1089 by street class), the
   swan-neck road family at 8.5–9.5 m on roads, post-top 3.5–4 m on paths, RAL 7021; EV-ready V1/V2 lamps at the
   parking bays of family-house and modernist streets only, never along a tram street.
3. **Trees** in the same axis, kept clear of their 1.8 × 3.6 m root zones by everything else.
4. **Benches** in the tree strip, back to the kerb, only where the sidewalk passes 3.16 m; in parks along paths
   (2.9 m); 0.8–1 m gaps in rows.
5. **Stops**: P.1–P.4 on sidewalks, P.12 on tram islands, a bench only where the platform reaches 2.9 m.
6. **Bins** beside benches and stops (a heuristic: the booklets set none).
7. **Fountains** on small squares, widened corners and by playgrounds, with a 1.5 m paved approach.
8. **Parcel boxes and chargers** inside buildings (the rule for new streets), so none drawn outside; at most posts on
   parking islands in modernist and family-house streets.
9. **Paving** round them from the surface families (`surfaces.md`), e.g. P032 mosaic or P038 concrete block (boxes p. 12).
