# How the wires hang over junctions, read on orthophotos (2026-12-24, #1234)

Over a junction the contact wires hang from a net of ropes, not from spans across the track. The maintainer saw the ropes on
the orthophotos and asked for more junctions to be read, on several years' photos, and for what they teach (2026-12-24).
This page has the method, the strategies and the figures. The readings themselves are `data/truth.json` `overheadWebs`, and
`tools/overhead_webs.py` puts them into the build in the place of the rule's spans.

![Dvorce and Chotkovy sady: the photo, the rule's spans, the web as read](../reviews/1234/webs-dvorce-chotkovy.jpg)

*Yellow: ropes. Blue: where a wire is held. Pink: knots in the air. White rings: poles. Photo © IPR Praha, CC BY 4.0,
contrast raised. Red rings: poles our rule had put up.* More: [Palmovka north and Hradčanská](../reviews/1234/webs-palmovka-north-hradcanska.jpg),
[Ke Stírce and Starý Hloubětín](../reviews/1234/webs-ke-stirce-hloubetin.jpg), [Palmovka south and Balabenka east](../reviews/1234/webs-palmovka-balabenka.jpg)

## Method

- **Photos**: IPR Praha's orthophoto archive, services `ort_hist_YEAR_mimoveget` (flights without leaves, 2021 to 2026) and
  `ort_hist_YEAR` (summer) on `gp-dc.iprpraha.cz`, 5 cm a pixel, CC BY 4.0, read on 2026-12-24. The repository
  has only the small evidence pictures of them.
- **What a rope looks like**: a thin bright line (sun on the wire) or a thin dark one (its shadow, moved by the sun). A rope
  hangs about 6 m up, so it leans on the photo as a pole's top does. What is raised moves from year to year, what is painted
  does not: two to four years of one square side by side tell them apart. Spring 2022 to 2025 read best, and which year is
  best differs by junction. The photo of 12–13 August 2026 is
  the best at Želivského and at Dvorce, where the track was rebuilt since, and weak elsewhere. Lihovar was rebuilt too: only the
  photos of 2026 show today's track there.
- **Readers**: agents, one a junction, each with the surveyed poles and our tracks marked and a sureness of 1 to 3 per rope.
  Three junctions were read twice, apart: 96 % of one reader's ropes at sureness 3 (114 of 119) are in the other's reading,
  83 % at sureness 2 (88 of 106), 23 % by chance. So one reader a junction is enough, and ropes at sureness 1 are left out.
- **What cannot be read**: 4 of the 37 junctions, whose readings are not in the build. At I. P. Pavlova, Palackého náměstí and
  Malostranská sunlit setts hide the ropes in the middle in every year (3 to 11 pieces of rope there at sureness 3), at Vltavská the flyovers do.

## Strategies

1. **A fan inside the curve.** A pole in a curve's inner corner sends three to ten ropes outwards, each square across both
   of the curve's wires, 4 to 8 m apart (Chotkovy sady, Dvorce, Prašný most, Starý Hloubětín, both sides at Palmovka north).
2. **Knots in the open middle.** Outside the curve there is mostly no pole. The ropes end in knots in the air in the middle
   of the triangle, where the webs of two curves pull against each other, often along a chain of knots or one long rope from
   pole to pole (Balabenka, Karlovo náměstí, Prašný most). At Hradčanská one rope ties three knots in a row through the middle, at Ke
   Stírce six ropes meet in one knot.
3. **A V outside the last wire.** A knot 1.5 to 3 m outside the outermost wire, held by two poles, so that the rope crosses
   the tracks square though no pole stands opposite (Palmovka south, Vítězné náměstí). Where a curve's wire leaves the straight one the two
   ropes are long (Střelničná, Balabenka west, Průběžná, Červený Vrch), and three such Vs make the whole of Brusnice south.
4. **A back rope along the road or the curve** with knots on it, where the kerb has no room for poles (Karlovo náměstí, Dvorce). It lies
   2 to 4 m from the wire, its knots 4 to 9 m apart and each tied to the wire by a short rope (Hlubočepy, Nádraží Holešovice, Výstaviště,
   the bridge at Nábřeží Kapitána Jaroše).
5. **A slanting rope to the nearer wire**, with a short tie on to the next wire, and stays of 10 to 17 m along the track.
6. **Long spans that frame the triangle**, 30 to 50 m from pole to pole, or the diagonal from corner to corner (Starý Hloubětín,
   Lihovar).
7. **Throats**: spans over all the wires of an arm, 5 to 9 m apart, against 25 to 33 m on the open line.
8. **Between houses** nearly every rope starts at a wall (Albertov), and at Malovanka and Průběžná walls and lamp posts carry
   what no tram pole does. Over a crossing a curve is pulled from the opposite corner, by ropes of 17 to 23 m that pass over the straight
   tracks (Palackého náměstí).
9. **A span whose end splits in two** before it reaches the kerb, to two poles over the road (Vozovna Žižkov).
10. **At the wire** every pull is outwards from the curve, by a holder of 1.3 to 2 m along the rope.

## Figures

1,397 ropes seen at the 33 junctions read whole. The build has 1,272 of them: a rope is left out where one of its ends was not seen.

| What | lower quarter | middle | upper quarter |
|---|---|---|---|
| a rope's length, m | 8.4 | 12.9 | 19.0 |
| between two holds of a wire, curves under 25 m radius | 4.8 | 5.5 | 6.7 |
| curves of 25 to 40 m | 4.3 | 5.7 | 7.1 |
| curves of 40 to 80 m | 3.5 | 5.0 | 7.0 |
| straight, by the switches | 4.4 | 6.6 | 9.3 |
| angle between a rope and the wire it holds, degrees | 63 | 82 | 87 |
| from a knot to the nearest wire, m | 1.6 | 2.4 | 3.1 |
| bend of a rope at a knot of two, degrees | 22 | 35 | 57 |

A rope passes over two wires as a rule (409), over one (229), three (104) or four (111); 534 go over none, from a pole to a knot or
from knot to knot. 320 of 502 supports carry two ropes or more, 71 carry four to ten. Two ropes meet at 211 knots, three at 139, four
at 49, five or six at 16.

**What carries the ropes.** DPP's surveyed poles for the most part: 434 of the 501 its list has in the 33 squares read. Our rule had
82 of the 501 in no use, and 66 of those carry a rope. Of the archive's posts that DPP's list has not, 9 of 108 carry one, of its
lamp posts 21 of 306. (The archive has most of DPP's poles too: a post within 0.6 m of one is that pole.) Of the 75 poles our rule
had added there none is a tram pole: at 71 nothing stands, 3 are a lamp post or a signal's, 1 cannot be seen.

**Poles of DPP's list that stand elsewhere**, by the photos of four years: 216 38 at Malovanka 2.3 m to the north, 216 01 there 2.9 m to the
south, 143 43 at Ke Stírce 6.3 m to the north-west. The webs carry their places (`moved`).

## In the build

The way along the track to the nearest place where the wire is held, within 35 m of the junction (metres: median / 90 % / most):

| Junction | ropes | knots | by the rule | with the web |
|---|---|---|---|---|
| Albertov | 28 | 6 | 3.8 / 7.7 / 14.1 | 1.7 / 4.4 / 8.3 |
| Balabenka east | 43 | 18 | 4.7 / 9.0 / 13.9 | 2.1 / 8.1 / 13.7 |
| Balabenka west | 33 | 12 | 4.5 / 9.1 / 13.6 | 1.9 / 6.5 / 11.0 |
| Brusnice north | 40 | 15 | 4.9 / 9.8 / 15.7 | 2.9 / 6.9 / 11.3 |
| Brusnice south | 14 | 2 | 6.0 / 12.9 / 19.7 | 3.2 / 7.7 / 12.6 |
| Chotkovy sady | 42 | 13 | 3.8 / 8.2 / 11.8 | 1.8 / 3.7 / 7.2 |
| Červený Vrch | 35 | 14 | 4.0 / 7.4 / 11.8 | 2.4 / 5.6 / 8.6 |
| Dvorce | 39 | 13 | 3.8 / 8.3 / 11.6 | 1.8 / 5.2 / 11.2 |
| Hlubočepy | 35 | 2 | 3.7 / 8.5 / 12.4 | 1.8 / 4.6 / 7.7 |
| Hradčanská | 32 | 12 | 4.7 / 9.7 / 12.8 | 2.0 / 5.0 / 9.1 |
| Karlovo náměstí | 32 | 9 | 4.2 / 9.8 / 13.5 | 2.2 / 5.8 / 10.5 |
| Ke Stírce | 53 | 23 | 3.3 / 7.1 / 15.0 | 1.9 / 5.5 / 16.8 |
| Kotorská | 27 | 8 | 3.9 / 7.5 / 12.5 | 2.3 / 5.8 / 8.3 |
| Kubánské náměstí | 32 | 7 | 4.7 / 10.8 / 15.1 | 1.8 / 4.5 / 8.8 |
| Lihovar | 22 | 5 | 3.5 / 7.7 / 11.9 | 2.0 / 5.6 / 9.5 |
| Malovanka | 40 | 8 | 3.8 / 8.3 / 12.7 | 2.8 / 8.1 / 15.1 |
| Nábřeží Kapitána Jaroše | 24 | 11 | 4.3 / 8.7 / 11.4 | 3.4 / 9.5 / 17.6 |
| Nádraží Holešovice | 42 | 18 | 3.6 / 8.0 / 11.6 | 2.3 / 6.2 / 10.2 |
| Nákladové nádraží Žižkov | 30 | 8 | 3.2 / 8.7 / 12.6 | 2.4 / 6.1 / 8.9 |
| Ohrada | 33 | 6 | 3.8 / 8.4 / 14.2 | 3.0 / 10.3 / 16.2 |
| Otakarova | 28 | 8 | 4.0 / 9.0 / 13.0 | 2.0 / 5.3 / 9.2 |
| Palmovka north | 87 | 37 | 3.8 / 10.4 / 18.3 | 1.8 / 6.6 / 13.6 |
| Palmovka south | 59 | 21 | 3.3 / 7.2 / 11.7 | 2.0 / 5.5 / 12.4 |
| Prašný most | 36 | 7 | 3.6 / 8.2 / 11.1 | 2.2 / 5.4 / 10.6 |
| Průběžná | 42 | 16 | 5.1 / 10.3 / 13.8 | 2.1 / 4.7 / 7.9 |
| Sídliště Barrandov | 33 | 9 | 3.8 / 7.8 / 9.7 | 1.9 / 5.0 / 8.6 |
| Starý Hloubětín | 53 | 21 | 3.7 / 9.1 / 13.8 | 1.8 / 6.5 / 14.4 |
| Střelničná | 51 | 16 | 4.3 / 11.3 / 15.8 | 2.1 / 4.9 / 7.7 |
| Vítězné náměstí | 42 | 9 | 3.5 / 7.1 / 10.1 | 2.2 / 6.0 / 9.2 |
| Vozovna Žižkov | 42 | 12 | 3.9 / 8.9 / 13.1 | 1.7 / 4.1 / 10.2 |
| Výstaviště | 52 | 17 | 3.2 / 6.7 / 9.2 | 2.0 / 5.3 / 11.1 |
| Výtoň | 29 | 7 | 4.6 / 8.7 / 13.8 | 2.3 / 7.9 / 13.8 |
| Želivského | 42 | 16 | 6.3 / 13.1 / 18.3 | 2.0 / 9.0 / 18.3 |

Over all of them: 4.0 / 9.0 / 19.7 by the rule, 2.1 / 6.2 / 18.3 with the webs, and 0.9 % of the wire is further than 12 m from a hold,
against 2.3 %. The longest stretch grew at seven junctions where part of the net was not seen, by 6 m at Nábřeží Kapitána Jaroše and by 2.4 m
or less at the others. Nothing is made up there.

- A web replaces the rule's spans within 10 m along the track of a wire it holds. Further out the rule goes on.
- A surveyed pole at which no rope was read keeps its own span or arm. Where its span went to a pole of the rule's that is gone,
  it stands with none.
- A pole of the rule's where the photos show nothing goes, and a real post within 8 m that carries ropes takes its spans.
- Ropes are tied 6.74 m over the rail. A wire hangs 0.30 m under its rope, a knot settles where its ropes pull it, no rope is steeper
  than 30 %.
- A rope is drawn straight from end to end and holds our track's middle, not the place the photo shows: the median difference in
  curves is 0.13 m, the real wire's own zig-zag.
- The holder at each wire (strategy 9) is not drawn yet.

## The rule at the junctions not read

The city has 63 junctions with three or more ways; 26 are not read. A rule made from the strategies above (a fan, knots, two-legged
ropes) was tried on the first 13 junctions read: it hangs about the right number of ropes and holds the wires as often as they are held, but only
two in five of its ropes are there in reality. Today's rule does better on that count (three in five) with a quarter of the ropes. So the
rule stays as it is, and a reading is worth more than a better rule.
