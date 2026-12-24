# The timetable's modern trams: what their models are drawn from (#1520)

The light exterior models of the 15T, the KT8D5R.N2P, the 14T and the 52T (`src/tramShapes.js`, built by
`src/tramTypes.js`, shown by `src/cityTramTypes.js` behind `?gfx=tramtypes`). They are the timetable's trams seen from
outside: no cab, no saloon, no physics of their own. The running gear is [articulated-trams.md](articulated-trams.md)'s,
the equipment [tram-equipment.md](tram-equipment.md)'s.

**Marks.** [S] stated by the cited source, [D] derived from stated figures, [M] measured on a drawing or judged by a
photo. The sources are private reference (#1007): figures leave them, pictures do not. No pixel of a photo is in the
repository. The liveries are plain coloured areas, without the operator's or the maker's marks.

## Dimensions the models use

Metres. `tools/test_tram_models.py` holds the geometry to these rows: `length` over the model's ends, `width` and
`height` of the body (its roof, without the equipment on it), `over` the highest equipment but the collector, `wheel` the new
diameter, `wheelbase`, `bogies` the bogies' centres from the front end, `doors` on the right side.

| type | figures |
|---|---|
| `15T` | `{"length":31.4,"width":2.46,"height":3.45,"wheel":0.666,"wheelbase":1.9,"bogies":[1.85,10.9,20.51,29.57],"doors":6}` |
| `KT8` | `{"length":31.34,"width":2.48,"height":3.12,"over":3.55,"wheel":0.7,"wheelbase":1.9,"bogies":[4.42,11.92,19.42,26.92],"doors":5}` |
| `14T` | `{"length":30.25,"width":2.46,"height":3.2,"over":3.37,"wheel":0.61,"wheelbase":1.88,"bogies":[4.525,15.125,25.725],"doors":6}` |
| `52T` | `{"length":31.99,"width":2.5,"height":3.45,"wheel":0.64,"wheelbase":1.8,"bogies":[2.25,11.56,20.43,29.74],"doors":5}` |

| figure | source |
|---|---|
| lengths | 15T 31.40 without its emergency couplers [S: Škoda's product sheet 2022, dpp.cz], 33.416 with them fitted [S: the type table]. KT8D5R.N2P 31.34 over couplers, body 30.30 [S: dpp.cz, the type table]. 14T 30.25 without couplers, 31.06 with them [S: dpp.cz, the type table]. 52T 31.99 [S: dpp.cz, urban-transport-magazine] |
| widths, heights, wheels | tram.mobilnitabla.cz type tables read 2026-12-03 [S]: 15T 2.46 / 3.45 / 0.666, KT8D5.RN2P 2.48 / 3.55 / 0.700, 14T 2.46 / 3.37 / 0.610, 52T 2.50 / – / 0.640. The KT8D5R.N2P's and the 14T's height is with the roof's equipment, their roofs at 3.12 and 3.20 [M: side views] |
| 52T height | 3.45 [M: side view; no table gives it] |
| bogies | 15T measured on Škoda's drawing ([articulated-trams.md](articulated-trams.md) § 3a). KT8D5R.N2P pivots 7.50 apart [S], equal ends [D]. 14T centres 10.60 apart [S: the type table], the middle one at the middle [D]: `tools/test_articulated.py` still has the earlier 11.0 [M: photos]. 52T [M: photos], wheelbase 1.80 [S] |
| joints | 15T and KT8D5R.N2P over their inner bogies [S]. 14T at 6.65, 12.98, 17.27, 23.60 and 52T at 9.38, 13.72, 18.27, 22.61 [M: the bellows' middles on side views] |
| doors | 15T six double sliding leaves, KT8D5R.N2P five folding ones a side, 14T four double and a single at each end (the front one for the driver, kept shut), 52T five double [S: tram-equipment.md § 2]; their places [M: side views, ±0.05] |
| windows, bands, noses, lamps, roof boxes, mirrors | [M]: side views at about 9.5 px a metre (±0.1), the maintainer's photos |
| collectors | 15T Stemmann Fb 800.25, KT8D5R.N2P the front of two raised, 14T Lekov, 52T a half pantograph [S: tram-equipment.md § 1.1]; all drawn as one half pantograph, its arms' lengths and places [M] |

## What the maintainer's photos show

Dates of the photos used, each looked at in full size:

| type | side or detail | photos of |
|---|---|---|
| 15T | front, by day | 2026-12-08, 2026-12-18, 2026-12-19 |
| | right side, doors open, the red leaf edges | 2026-12-19 |
| | left side, obliquely; the collector raised | 2026-12-19 |
| | rear, its lamps lit | 2026-11-08 |
| KT8D5R.N2P | front and sides, the grey and red livery | 2026-12-18 |
| | sides and ends, the red and white livery | 2026-10-31, 2026-12-19 |
| 14T | right side, all five sections | 2026-12-05 |
| | left side | 2026-12-06 |
| | front | 2026-10-23 |
| | rear at night, its lamps lit | 2026-12-12 |
| | collector | 2026-12-19 |
| 52T | left side, whole and close | 2026-12-04 |
| | front at night | 2026-11-11 |
| | right side at night, doors open | 2026-12-06 |
| | bellows and side | 2026-11-21 |

**No photo shows:** the roof of any of the four from above; the 15T's whole left side square on; the 52T's rear lamps
lit (the model's are placed by the operator's picture of both ends, kept private); the KT8D5R.N2P's rear end with the
front one of the same car (the two ends are alike by the drawing).

## Choices

- **Liveries.** The 15T has its first one, black over white and red. The KT8D5R.N2P has the red and white one: both are
  in service, and the side view that places its bands is of that one. The 14T and the 52T have the grey, black and red
  one.
- **Line number.** Seven-segment digits on the front, the rear and the sides, up to three figures. The destination is not
  drawn.
- **Night.** The game has no night yet, so its page never lights the windows (`TramTypes.night`). The lamps, their
  braking and indicators work by day.
- **Length.** The simulation keeps each tram at a T3 pair's 30.24 m for stopping, queueing and clearing a junction. The
  models reach past that: 15T 1.16, KT8D5R.N2P 1.10, 14T 0.01, 52T 1.75 m, inside the 2 m the next tram keeps.

## Which vehicle is which type

The timetable says only whether a trip's tram has a low floor (`trips.txt` `wheelchair_accessible`). A vehicle with a
low-floor trip takes a type by the shares seen on its line from its depot (`assets/trams/service.json`, written by
`tools/tram_types.py`): the car pages of tram.mobilnitabla.cz for 2026-11-09 to 2026-12-02, weighted to the fleet in
service by type and depot. The types are dealt along the runs in the shares' order, without chance. A T3R.PLF's share, a vehicle
without a low-floor trip and a single car stay T3s.

- The sample is thin for the 52T (6 of 41 cars) and the T3R.PLF (16 of 74), full for the KT8D5R.N2P and the 14T.
- The type of the car really on a run is in Golemio's `trip.vehicle_type` ([tram-operation-data.md](tram-operation-data.md));
  a day recorded from it would replace the shares.
