# Known failures

[Developer guide](../DEVELOPING.md)

Compare the same check, place, seed and conditions with the base. A nearby symptom alone is insufficient. Report new failures, unexpected moves and any difference in severity. Remove a row when its issue closes.

| check | line | symptom | issue |
|---|---|---|---|
| stops, load10, rain | 9 seed 2; 17 seed 1, `load10` seed 5, rain seed 5 | one brake-to-drive change with nothing in front, 1.1–1.7 m before the stop point (Klamovka s 6091; Strossmayerovo náměstí s 14589) | [#756](https://github.com/jnd-cz/prague-transport-sim/issues/756) |
|| stops, rain, autumn, winter | 9 seeds 1, 4 and 5 at Low (4 and 5 at High; 2–4 before the lanes batch, #1291) | the autopilot stops 5.1–6.2 m short at Palackého náměstí (s 19868) with nothing in front | [#733](https://github.com/jnd-cz/prague-transport-sim/issues/733) |
 | crossing | 17 | Originally three reported footways up to 29 mm above the rail head at (-2486,-8571), (-2524,-9070) and (-730,-2562). #1403 measured two obstructions on both revisions. Check the actual places | [#1219](https://github.com/jnd-cz/prague-transport-sim/issues/1219) |
| `test_people.py` in `test_all.py --browser --jobs 2` | city | "the run differs with the figures and without them", once in the matrix of 30 December on the rebuilt data; 1 of 1 passes alone on the same checkout and data | [#735](https://github.com/jnd-cz/prague-transport-sim/issues/735) |
| `test_lost_code.py` in `test_all.py --browser --jobs 2` | 17 | `test_silent_matrix_does_not_hold_the_line_shift`: the page shows "Cannot start" because nothing arrived for the test's 3 s of start-up patience (`boot: 3`), once in the candidate's matrix of 30 December; 11 of 11 pass alone. The module that case holds back is not in the page's start-up chain | [#735](https://github.com/jnd-cz/prague-transport-sim/issues/735) |
| `ground_place.py --all --rings` sections | 37, 17, 9, 23, 22 | Five of 130 sections fail the same way on the data published from f8f4730b and on the trial batch of 27 December (df4b0f80), by `(measured, limit)` m: ballast-bed-off-the-route "from the track's axis across its bed's edge" largest step (0.18, 0.12); vystaviste-flush-parking "from the bay across its edge onto the sidewalk" largest step (0.1, 0.04); stairs-beside-a-building "up the flight's middle, foot to top" off the chord (0.35, 0.3); kralovka-lawn-at-a-sidewalk "from the lawn south-east onto the sidewalk" largest step (0.14, 0.1); ramp-down-to-an-underpass "across the ramp's floor from wall to wall" off the chord (0.17, 0.15). The other 125 hold and every place's locality passes. Since the data of 1 January 2027 (#1671) a sixth fails: ohrada-cutting-walls "along the west wall's foot, 24 m on the ledge from (3397.5, 2.9) south-west" sloping (1.01, 1.0), a 3.6 m lip where #1662's rule raised six corners of the ledge's edge and left the rest 0.2 m low (its comment 8272951935), until the rule raises a stretch whole or leaves it. A seventh section, another place or a larger figure is new. | #732, #1662 |

## Optional sidecars

`src/lineFiles.js` tolerates missing survey and signal sidecars. Check `data/MANIFEST.json` before accepting a 404. The alpha-7 manifest includes DTM for all five lines and `line17.signals.json` only. A missing listed file such as `line9.dtm.json` warrants investigation.
