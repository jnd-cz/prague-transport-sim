# The post for k-report about the T3's open points

Written 23 December 2026 for [#1488](https://github.com/jnd-cz/prague-transport-sim/issues/1488), after both forums were read. The maintainer posts it.

- **Where:** [Tramvaje Tatra typů T a K](https://www.k-report.net/discus/messages/48/24410.html), last post 30 November 2026.
- **Rules** ([forum help](https://www.k-report.net/cgi-bin/discus/discus.pl?pg=instructions)): only registered users may post in this board;
  a post can be edited for 30 minutes.
- **Second place:** [Otázky a odpovědi k technologii v tramvaji](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=14&t=548) on Tram-fórum:
  drivers and workshop people answered there within a day or two in January 2025 and March 2026. It needs an account too.

## Text

> Dobrý den, pracuji na počítačovém simulátoru pražských tramvají a chci, aby se T3SUCS se zrychlovačem (výzbroj TR 37) chovala co nejvěrněji. Prošel jsem dokumentaci ČKD, učebnici DPP, starší diskuse tady i na Tram-fóru a změřil jednu jízdu s T2R 6003 na lince 23. Pár věcí mi ale pořád chybí. Poradí někdo, kdo T3 se zrychlovačem řídil nebo opravoval?
>
> 1. Na záznamu z jízdy s T2R je vidět, že brzda těsně před zastavením, asi od 12 km/h, zesílí zhruba o polovinu. To řidič došlápne hlouběji, nebo čelisti zaberou samy?
> 2. Když na rovině nechám brzdu jen na 3. stupni, zastaví vůz úplně, nebo se bude dál plazit?
> 3. Jaký sklon udrží samotný první stupeň čelisťové brzdy (odparkováno, jízda ještě nezadaná), prázdný a plný vůz?
> 4. Na kterém stupni se s plným vozem brzdí dolů třeba Trojskou?
> 5. Je červený otočný knoflík „Světelná výstraha“ na pultu spínač výstražných blinkrů, nebo něco jiného?
>
> Stačí odpověď i na jedinou otázku, klidně jen podle zkušenosti. Uveďte prosím, zda jde o pražský vůz. Předem děkuji.

## Why these five

| question | why it is open |
|---|---|
| 1 | Seen in 11 of 18 stops of [the ride of 5 December](../t3-ride-2026-12-05.md); 5 others brake level to the standstill. We take it for the driver's foot |
| 2 | ČKD's part 24 p. 15 says the shoes finish the stop from step 3, part 16 p. 6 and the drawing say past step 4. One reader of the drawing has the first shoe stage on steps 3 and 4 ([2011](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=141489#p141489)), and had it never in braking ([2008](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91847#p91847)). Nobody describes it from a car |
| 3 | One post says the first stage "must" hold the tram ([Tram-fórum](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=86599#p86599)), no gradient. The game's 9.2 kN is assumed |
| 4 | 20–25 km/h and never one steady step ([Tram-fórum](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73211#p73211)); the steps are not named |
| 5 | No document or post explains it. Hazard flashers is our guess ([t3-cab.md](../prazsketramvaje/t3-cab.md)) |

## Not asked, because the reading or the ride settled it

- **Speed lost in coasting, and the seconds between drive and brake:** measured on [the ride of 5 December](../t3-ride-2026-12-05.md):
  about 0.10 m/s² on the level, and 2 s at the shortest.
- **Easing the brake from a higher to a lower step:** the recommended way to stop. Begin higher, only come down, finish low, hold step 1 for a moment
  ([former driver, 2010](https://www.k-report.net/discus/archiv2010/48/4424-archiv-12.html#POST1804235)). The warning about burnt fingers is about drive
  ([TR 36's description, 2020](https://www.k-report.net/diskuse/archiv2020/48/513-archiv-8.html#POST4169674)).
- **The coasting current:** about 35 A with the electronic regulator, usually 60–80 A, and up to about 200 A above 50 km/h, where the accelerator is at its end
  ([2010](https://www.k-report.net/discus/archiv2010/48/24410-archiv-1.html#POST1702134)). It differs by car.
- **"Funkce ČB":** releases the shoe brakes on a T3R.P ([Tram-fórum](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=86363#p86363)).
- **Brake steps 140 / 170 / 210 / 250 / 340 A** ([a workshop technician](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91697#p91697)); drive step 1 is selectable at 220, 232, 244 or 256 A
  ([Prague workshop, 2010](https://www.k-report.net/discus/archiv2010/48/24410-archiv-1.html#POST1703354)).
- What the rescue button applies, the closing warning, the buzzer at section insulators.
