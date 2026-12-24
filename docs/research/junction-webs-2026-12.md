# How the wires hang over junctions, read on orthophotos (2026-12-24, #1234)

Over a junction the contact wires hang from a net of ropes, not from spans across the track. The maintainer saw the ropes on
the orthophotos and asked for more junctions to be read, on several years' photos, and for what they teach (2026-12-24).
This page has the method, the strategies and the figures. The readings themselves are `data/truth.json` `overheadWebs`, and
`tools/overhead_webs.py` puts them into the build in the place of the rule's spans.

![Dvorce and Chotkovy sady: the photo, the rule's spans, the web as read](../reviews/1234/webs-dvorce-chotkovy.jpg)

*Yellow: ropes. Blue: where a wire is held. Pink: knots in the air. White rings: poles. Photo © IPR Praha, CC BY 4.0,
contrast raised.* [Palmovka and Balabenka](../reviews/1234/webs-palmovka-balabenka.jpg)

## Method

- **Photos**: IPR Praha's orthophoto archive, services `ort_hist_YEAR_mimoveget` (flights without leaves, 2021 to 2026) and
  `ort_hist_YEAR` (summer) on `gp-dc.iprpraha.cz`, 5 cm a pixel, CC BY 4.0, read on 2026-12-24. The repository
  has only the small evidence pictures of them.
- **What a rope looks like**: a thin bright line (sun on the wire) or a thin dark one (its shadow, moved by the sun). A rope
  hangs about 6 m up, so it leans on the photo as a pole's top does. What is raised moves from year to year, what is painted
  does not: two to four years of one square side by side tell them apart. Spring 2022 to 2025 read best, and which year is
  best differs by junction. The photo of 12–13 August 2026 is
  the best at Želivského and at Dvorce, where the track was rebuilt since, and weak elsewhere.
- **Readers**: agents, one a junction, each with the surveyed poles and our tracks marked and a sureness of 1 to 3 per rope.
  Three junctions were read twice, apart: 96 % of one reader's ropes at sureness 3 (114 of 119) are in the other's reading,
  83 % at sureness 2 (88 of 106), 23 % by chance. So one reader a junction is enough, and ropes at sureness 1 are left out.
- **What cannot be read**: 4 of the 17 junctions, whose readings are not in the build. At I. P. Pavlova, Palackého náměstí and
  Malostranská sunlit setts hide the ropes in the middle in every year (3 to 11 pieces of rope there at sureness 3), at Vltavská the flyovers do.

## Strategies

1. **A fan inside the curve.** A pole in a curve's inner corner sends three to ten ropes outwards, each square across both
   of the curve's wires, 4 to 8 m apart (Chotkovy sady, Dvorce, Prašný most).
2. **Knots in the open middle.** Outside the curve there is mostly no pole. The ropes end in knots in the air in the middle
   of the triangle, where the webs of two curves pull against each other, often along a chain of knots or one long rope from
   pole to pole (Balabenka, Karlovo náměstí, Prašný most).
3. **A V outside the last wire.** A knot 1.5 to 3 m outside the outermost wire, held by two poles, so that the rope crosses
   the tracks square though no pole stands opposite (Palmovka, Vítězné náměstí).
4. **A back rope along the road** with knots on it, where the kerb has no room for poles (Karlovo náměstí, Dvorce).
5. **A slanting rope to the nearer wire**, with a short tie on to the next wire, and stays of 10 to 17 m along the track.
6. **Long spans that frame the triangle**, 30 to 50 m from pole to pole.
7. **Throats**: spans over all the wires of an arm, 5 to 9 m apart, against 25 to 33 m on the open line.
8. **Between houses** nearly every rope starts at a wall (Albertov). Over a crossing a curve is pulled from the opposite corner, by
   ropes of 17 to 23 m that pass over the straight tracks (Palackého náměstí).
9. **At the wire** every pull is outwards from the curve, by a holder of 1.3 to 2 m along the rope.

## Figures

521 ropes seen at the 13 junctions read whole. The build has 481 of them: a rope is left out where one of its ends was not seen.

| What | lower quarter | middle | upper quarter |
|---|---|---|---|
| a rope's length, m | 9.9 | 14.5 | 20.4 |
| between two holds of a wire, curves under 25 m radius | 4.4 | 5.0 | 5.6 |
| curves of 25 to 40 m | 4.6 | 5.8 | 7.0 |
| curves of 40 to 80 m | 4.1 | 4.9 | 6.0 |
| straight, by the switches | 4.3 | 6.5 | 8.9 |
| angle between a rope and the wire it holds, degrees | 63 | 82 | 88 |
| from a knot to the nearest wire, m | 1.6 | 2.4 | 3.1 |
| bend of a rope at a knot of two, degrees | 22 | 38 | 51 |

A rope passes over two wires as a rule (167), over one (84), three (34) or four (52); 181 go over none, from a pole to a knot or
from knot to knot. 125 of 191 supports carry two ropes or more, 25 carry four to ten. Two ropes meet at 76 knots, three at 40, four at 22.

**What carries the ropes.** DPP's surveyed poles, nearly all of those round a junction. Posts of the city's archive that
DPP's list has not: two in five of those near carry ropes, one at Balabenka six. Lamp posts seldom, 1 in 20. Of the poles our rule
had added round ten junctions, 22, the photos confirm none.

## In the build

The way along the track to the nearest place where the wire is held, within 35 m of the junction (metres: median / 90 % / most):

| Junction | ropes | knots | by the rule | with the web |
|---|---|---|---|---|
| Palmovka | 59 | 21 | 4.5 / 9.5 / 12.5 | 2.0 / 6.5 / 14.1 |
| Chotkovy sady | 42 | 13 | 3.8 / 8.2 / 11.8 | 1.8 / 3.7 / 7.2 |
| Vítězné náměstí | 42 | 9 | 5.3 / 13.7 / 18.8 | 2.2 / 6.0 / 9.2 |
| Dvorce | 39 | 13 | 3.9 / 9.2 / 12.6 | 1.7 / 5.2 / 11.2 |
| Výtoň | 29 | 7 | 4.6 / 8.7 / 13.8 | 2.3 / 7.9 / 13.8 |
| Albertov | 28 | 6 | 3.8 / 8.2 / 14.1 | 1.7 / 4.4 / 8.3 |
| Karlovo náměstí | 32 | 9 | 4.2 / 9.8 / 13.5 | 2.2 / 5.8 / 10.5 |
| Kotorská | 27 | 8 | 3.9 / 7.5 / 12.5 | 2.3 / 5.8 / 8.3 |
| Nákladové nádraží Žižkov | 30 | 8 | 4.1 / 10.6 / 14.5 | 2.4 / 5.9 / 8.9 |
| Želivského | 42 | 16 | 6.3 / 13.1 / 18.3 | 2.0 / 9.0 / 18.3 |
| Kubánské náměstí | 32 | 7 | 5.4 / 13.8 / 19.6 | 1.8 / 4.5 / 8.8 |
| Balabenka | 43 | 18 | 4.7 / 9.0 / 13.9 | 2.1 / 8.1 / 13.7 |
| Prašný most | 36 | 7 | 4.1 / 8.4 / 12.4 | 2.2 / 5.4 / 10.6 |

- A web replaces the rule's spans within 10 m along the track of a wire it holds. Further out the rule goes on.
- A surveyed pole at which no rope was read keeps its own span or arm. Where its span went to a pole of the rule's that is gone,
  it stands with none.
- Ropes are tied 6.74 m over the rail. A wire hangs 0.30 m under its rope, a knot settles where its ropes pull it, no rope is steeper
  than 30 %.
- A rope is drawn straight from end to end and holds our track's middle, not the place the photo shows: the median difference in
  curves is 0.13 m, the real wire's own zig-zag.
- The holder at each wire (strategy 9) is not drawn yet.

## The rule at the junctions not read

The city has 63 junctions with three or more ways; 46 are not read. A rule made from the strategies above (a fan, knots, two-legged
ropes) was tried on the junctions read: it hangs about the right number of ropes and holds the wires as often as they are held, but only
two in five of its ropes are there in reality. Today's rule does better on that count (three in five) with a quarter of the ropes. So the
rule stays as it is, and a reading is worth more than a better rule.
