# Known failures

[Developer guide](../DEVELOPING.md)

Compare the same check, place, seed and conditions with the base. A nearby symptom alone is insufficient. Report new failures, unexpected moves and any difference in severity. Remove a row when its issue closes.

| check | line | symptom | issue |
|---|---|---|---|
| stops, load10, rain | 9 seed 2; 17 seed 1, `load10` seed 5, rain seed 5 | one brake-to-drive change with nothing in front, 1.1–1.7 m before the stop point (Klamovka s 6091; Strossmayerovo náměstí s 14589) | [#756](https://github.com/jnd-cz/prague-transport-sim/issues/756) |
| stops, rain, autumn, winter | 9 seeds 1, 4 and 5 at Low (4 and 5 at High; 2–4 before the lanes batch, #1291) | the autopilot stops 5.1–6.2 m short at Palackého náměstí (s 19868) with nothing in front | [#733](https://github.com/jnd-cz/prague-transport-sim/issues/733) |
| crossing | 17 | Originally three reported footways up to 29 mm above the rail head at (-2486,-8571), (-2524,-9070) and (-730,-2562). #1403 measured two obstructions on both revisions. Check the actual places | [#1219](https://github.com/jnd-cz/prague-transport-sim/issues/1219) |
| `ground_place.py --all --rings` sections | 37, 17, 9, 23, 22 | Five of 130 sections fail the same way on the data published from f8f4730b and on the trial batch of 27 December (df4b0f80), by `(measured, limit)` m: ballast-bed-off-the-route "from the track's axis across its bed's edge" largest step (0.18, 0.12); vystaviste-flush-parking "from the bay across its edge onto the sidewalk" largest step (0.1, 0.04); stairs-beside-a-building "up the flight's middle, foot to top" off the chord (0.35, 0.3); kralovka-lawn-at-a-sidewalk "from the lawn south-east onto the sidewalk" largest step (0.14, 0.1); ramp-down-to-an-underpass "across the ramp's floor from wall to wall" off the chord (0.17, 0.15). The other 125 hold and every place's locality passes. A sixth section, another place or a larger figure is new. | #732 |
| `test_panel.py`, the meters' figures in the page's font | 17, on a system whose labels draw in a font with a box over 1.30 of its size (Linux with Noto Sans: 1.362; by its published box Segoe UI too, 1.330) | the amp and volt touch meters' top figures `600` and `40` are 0.31 px above their plate (bound 0.05); nothing is cut on the screen. [The sum](decisions/2026-12-28-text-fonts.md#the-touch-desks-meters-the-fonts-box-not-its-width) | [#1600](https://github.com/jnd-cz/prague-transport-sim/issues/1600) |
| `test_drive_screen.py`, a phone on its side | the city's reference ride, on a system whose page text is at least as wide as Noto Sans (Linux) | the overlays cover 22.37 % of the screen at the ride's start (bound 20): the start's message stands in two lines. [The measurement](decisions/2026-12-28-text-fonts.md#the-drives-screen-on-a-phone-on-its-side) | [#1600](https://github.com/jnd-cz/prague-transport-sim/issues/1600) |

## Optional sidecars

`src/lineFiles.js` tolerates missing survey and signal sidecars. Check `data/MANIFEST.json` before accepting a 404. The alpha-7 manifest includes DTM for all five lines and `line17.signals.json` only. A missing listed file such as `line9.dtm.json` warrants investigation.
