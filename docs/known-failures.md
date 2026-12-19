# Known failures

[Developer guide](../DEVELOPING.md)

Compare the same check, place, seed and conditions with the base. A nearby symptom alone is insufficient. Report new failures, unexpected moves and any difference in severity. Remove a row when its issue closes.

| check | line | symptom | issue |
|---|---|---|---|
| stops, load10, rain | 9 seed 2; 17 seed 1, `load10` seed 5, rain seed 5 | one brake-to-drive change with nothing in front, 1.1–1.7 m before the stop point (Klamovka s 6091; Strossmayerovo náměstí s 14589) | [#756](https://github.com/jnd-cz/prague-transport-sim/issues/756) |
| stops, rain, autumn, winter | 9 seeds 1, 4 and 5 at Low (4 and 5 at High; 2–4 before the lanes batch, #1291) | the autopilot stops 5.1–6.2 m short at Palackého náměstí (s 19868) with nothing in front. Where looked into (dry, seeds 1, 3 and 4 with #1414, #1442) it stands 3 m before a red signal whose stop line the build put 1.6 m before the stop sign. The surveyed pole is 4.3 m past the sign. The seed decides whether the signal clears in time. The fix is `past_signs` in `tools/city_placement.py`, branch 733-signals-past-sign | [#733](https://github.com/jnd-cz/prague-transport-sim/issues/733) |
| crossing | 17 | Originally three reported footways up to 29 mm above the rail head at (-2486,-8571), (-2524,-9070) and (-730,-2562). #1403 measured two obstructions on both revisions. Check the actual places | [#1219](https://github.com/jnd-cz/prague-transport-sim/issues/1219) |

## Optional sidecars

`src/lineFiles.js` tolerates missing survey and signal sidecars. Check `data/MANIFEST.json` before accepting a 404. The alpha-7 manifest includes DTM for all five lines and `line17.signals.json` only. A missing listed file such as `line9.dtm.json` warrants investigation.
