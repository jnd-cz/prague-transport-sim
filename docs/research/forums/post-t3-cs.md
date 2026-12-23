# The post for k-report about the T3's open points

Written 23 December 2026 for [#1488](https://github.com/jnd-cz/prague-transport-sim/issues/1488). The maintainer posts it.

- **Where:** [Tramvaje Tatra typů T a K](https://www.k-report.net/discus/messages/48/24410.html), last post 30 November 2026.
- **Rules** ([forum help](https://www.k-report.net/cgi-bin/discus/discus.pl?pg=instructions)): only registered users may post in this board;
  a post can be edited for 30 minutes.
- **Second place:** [Otázky a odpovědi k technologii v tramvaji](https://tram-forum.prazsketramvaje.cz/viewtopic.php?f=14&t=548) on Tram-fórum,
  quieter, but workshop people and drivers have answered there. It needs an account too.

## Text

> Dobrý den, pracuji na počítačovém simulátoru pražských tramvají a chci, aby se T3SUCS s výzbrojí TR 37 chovala co nejvěrněji. Mám prostudované schéma a popis od ČKD, učebnici DPP, Ivanovovu knihu o T-3 i starší diskuse tady a na Tram-fóru. Pár věcí tam ale není, nebo si prameny odporují. Poradí někdo, kdo T3 se zrychlovačem řídí nebo opravuje?
>
> 1. Když na rovině nechám brzdu na 3. nebo 4. stupni, zastaví vůz úplně, nebo se bude dál plazit? Podle textu ČKD čelisti dobrzdí už od 3. stupně, podle schématu naplno až na 5.
> 2. Jaký sklon udrží samotný první stupeň čelisťové brzdy (odparkováno, jízda ještě nezadaná), prázdný a plný vůz? Couvne vůz při rozjezdu do kopce?
> 3. Jak vypadá běžné zastavení ze 40–50 km/h: které stupně a kdy? A na kterém stupni se s plným vozem jede dolů třeba Trojskou?
> 4. Smí se brzda povolit z vyššího stupně rovnou na nižší, nebo se musí přes nulu? Ivanov varuje před opálením palců zrychlovače.
> 5. Kolik proudu ukazuje ampérmetr při výběhu ve 30, 50 a 60 km/h? Našel se tu údaj 35 A i 200 A. A kolik rychlosti vůz výběhem na rovině ztratí, třeba ze 40 km/h na 200 metrech?
> 6. Jak dlouho v praxi necháváte vůz běžet mezi jízdou a brzdou, a co udělá, když se na brzdu šlápne hned?
> 7. K čemu jsou na pultu T3 tlačítka „Funkce ČB“ a „Světelná výstraha“?
>
> Stačí odpověď i na jedinou otázku, klidně jen podle zkušenosti. Uveďte prosím, zda jde o pražský vůz. Předem děkuji.

## Why these seven

| question | why it is open |
|---|---|
| 1 | ČKD's part 24 p. 15 says step 3, part 16 p. 6 and the drawing say past step 4. A reader of the same drawing has the first shoe stage come in on steps 3 and 4 ([Tram-fórum](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=141489#p141489)). Nobody describes it from a car |
| 2 | One post says the first stage "must" hold the tram ([Tram-fórum](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=86599#p86599)), no gradient. The game's 9.2 kN is assumed |
| 3 | Asked on k-report in 2012 and answered with a link to a manual. Trojská: 20–25 km/h and never one steady step ([Tram-fórum](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73211#p73211)), the steps not named |
| 4 | Ivanov p. 98 (192) forbids it, neither forum mentions it. The game's autopilot does it all the time |
| 5 | 35, 40–60, 100, 200 A and more in the two forums, at different speeds and wheel wear. No run-out figures anywhere |
| 6 | ČKD's manual says 2–3 s; no driver's account |
| 7 | "Funkce ČB" is explained for the T3R.P only; "Světelná výstraha" nowhere |

**Not asked, because the forums settle it:** the brake steps 140 / 170 / 210 / 250 / 340 A and drive step 1 at 220 A
([a workshop technician](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=91697#p91697)), what the rescue button applies, the closing warning, the buzzer at section insulators.
