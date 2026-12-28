# The bus routes' stops read from the orthophoto: what is there, and how far it can be trusted (#1603)

Records for later, asked by the maintainer on 28 December 2026. **No build reads them, and none should before an independent blind re-read**.
Read from 28 December 2026 on, from IPR Praha's two flights of 7 and 8 April and 12 and 13 August 2026, by the method the trolleybus reading calibrated for its 145 stops
([trolleybus-reading-2026-12.md](trolleybus-reading-2026-12.md), #1543). Tool: `tools/trolleybus_reading.py --bus`. What each reader was told: [bus-stop-reading.md](bus-stop-reading.md).

**This note is being written while the reading runs: the results follow.**

## The set

Stop points of the pinned timetable (feed of 21 October 2026) in the tariff zones P, 0 and B, which lie in Prague, at which a line of route type 3 (bus) calls.

| | Stop points |
|---|---|
| with a bus | 3,469 |
| of them with a trolleybus too: read by #1543, not read again (`held` in the plan) | 132 |
| **left, each with one picture** | **3,337** |
| of them with a tram too (`tram`) | 114 |
| of them with substitute lines alone (`passing`) | 96 |

- #1543's estimate was 3,463 with a bus and 3,331 left: six fewer. That count's rule is not recorded; this one's is `timetable(kinds=("3",), zones=BUS_ZONES)`.
- **The tram's readings hold no stop.** They read the wire's supports (#1511), the junctions (#1505) and the track's styles. So the 114 stop points where a tram calls too are read here and marked `tram`.
- The 13 trolleybus stop points without a bus are #1543's as well.
- Every bus line counts: the city's, the regional ones that call in Prague, night lines, school lines and the substitute lines of the feed's weeks.
