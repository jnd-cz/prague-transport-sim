# Co je nového

Změny v každé verzi uzavřené alfy na [sim.8b.cz](https://sim.8b.cz/), od nejnovější. Verzi, kterou hrajete, uvádí
menu pod tlačítky (Verze alpha-N …), hra ukazuje tento seznam pod tlačítkem Co je nového. Čísla v závorkách jsou
úkoly v [repozitáři](https://github.com/jnd-cz/prague-transport-sim/issues). English: CHANGELOG.en.md.

<!-- help -->
## alpha-10 (31. 12. 2026)

- **Povrch tratě:** dlažba, panely a asfalt v kolejích podle leteckých snímků na dalších 17 km tratí; u Nádraží
  Modřany je zpět štěrk (#1545, #1553, #1620, #1637).
- **Návěstidla:** stopčáry stojí zase u svých návěstidel, návěstidlo přijme výzvu každé tramvaje, která jeho stopčáru
  míjí, a každá výhybka má jednu návěst; auta se řídí světly na dalších 615 pruzích (#1035, #1607, #1160).
- **Auta:** tramvaj už nezůstane navždy stát za autem, které se nehne; auta mají deset druhů ve skutečných
  rozměrech, od malých vozů po autobusy a nákladní (#1160, #864).
- **Konečné:** tramvaje odstavené na konečné stojí na koleji své linky a opožděná zůstane vzadu (#1608).
- **Domy:** dům, kterým něco prochází, si nechá přízemí; zdi stojí na obrysu z mapy, okna běží po celé stěně
  (#199, #984, #732).
- **Mosty a podjezdy:** zábradlí, parapety a lampy na devíti mostech; silnice a chodník v podjezdu se už nekreslí
  přes ulici, koleje nebo most nad ním (#1573, #1638).
- **Tramvaje:** vnější linkové tabule a šestiřádkové odjezdové tabule PID; u T3 spojená podlaha s podvozkem a
  volný přední nástup (#1572, #1250).
- **Zastávky:** nové vybavení svítí po setmění (střechy přístřešků, názvy, označníky) a přístřešek se obrací
  ke své silnici (#1557, #889).
- **Jízda:** autopilot už nezůstane stát před kontaktem ve stoupání; první stupeň čelisťové brzdy podle měření
  (13 kN); jízda městem nově hodnotí pohodlí cestujících (#1623, #1488, #1308).
- **Jízdní řád:** doplněné mezery v pořadích a tramvaje, které hledají cestu před sebou ze svých míst (#1299, #1438).
- **Spolehlivost:** hra přečká uspání počítače, ztrátu grafiky i pomalé zvuky; ztracený soubor si vyžádá znovu a
  skript, který neodpovídá, ji už nezdrží (#1605, #1590).
- **Písmo:** panel a tabule vypadají na každém systému stejně, písmem, které si hra přináší (#1600).
- **Trolej:** dráty držící vzdušné uzly se svažují od výšky k výšce (#1234).
- **Menu:** zkušební přepínače kreslení jsou zaškrtávací políčka na kartě Grafika; odkaz na prohlížeč modelů
  (#1583, #726).
- **Na zkoušku, přepínačem v adrese:** `&lanechange=1` auta se před křižovatkou řadí do pruhu pro svůj směr (#1508).
- **Jízda ve městě:** Pokračovat už nezdvojí cestující a karta po výpadku grafiky řekne po pravdě,
  jestli a odkdy je jízda uložená. **Dveře:** když je během pohybu otočíte, neskočí, a za opakované zavření se tentýž
  cestující nepočítá dvakrát. Po srážce už neubývají body za pohodlí, když tramvaj stojí (#1652).
- **Návěsti pro řidiče:** ve městě mají uchycení a je jich víc druhů: úsekové děliče, přijímače rádiového
  signálu a návěsti doplněné podle fotografií. Kreslí se bez nastavování, na kartě Grafika je lze vypnout (#1521).
- **Vánoční ozdoby na lampách** se ve dne řídí obdobím, bez vlastního políčka (#1089).
- **Známé chyby:** nízké stropy hluboko v halách vozoven; zářezy v chodníku u Divadelní, prohlubeň v Legerově a
  několik jamek u kolejí linek 17 a 37 (#199, #1638).

## alpha-9 (26. 12. 2026)

- **Výkon:** na slabém počítači asi dvojnásobek snímků (zkušební Intel N100: z 12 na 24 za sekundu) a žádné dlouhé
  záseky; ostatní tramvaje, značky, návěstidla a lampy se kreslí společně (#908, #1006, #1481, #1495).
- **První spuštění:** úvodní obrazovka se třemi volbami: První jízda s krátkou lekcí, Svezte se (tramvaj jede sama,
  převezmete ji, kdy chcete) a Jízda podle pořadí. Obě jízdy zůstávají v menu (#1450).
- **Obrazovka při jízdě** je přehlednější: méně hlášek najednou, ovládání na požádání klávesou F1 (#1469).
- **Mosty:** mostovky s vozovkou, chodníky a kolejemi jako ulice, kolejový svršek podle leteckých snímků; hrb
  v Nádražní ulici je pryč (#733, #1510, #1114).
- **Vánoce:** do 6. ledna jezdí několik souprav se světelnými řetězy a mazací tramvaj 5572 po své skutečné trase
  (#1547, #1554).
- **Den a noc:** světlo se řídí hodinami hry a dnešním datem: soumrak, po setmění pouliční lampy, okna a naše
  světlomety. Novinka na zkoušku: když je po setmění hra pomalá, zvolte v menu Světlo → den. Stav kolejnic se nově
  volí zvlášť, nezávisle na počasí (#1557).
- **Vykolejení:** tramvaj jedoucí povolenou rychlostí už nevykolejí těsně za obloukem (#1475).
- **Trolej:** stožáry ve svahu a za zdí ukazují jen to, co z nich vyčnívá (#1234).
- **Aktualizace:** hra oznámí, když je na serveru nová verze nebo se právě nahrává (#1459).
- **Na zkoušku, přepínačem v adrese** (`&gfx=` a názvy oddělené čárkou): `lamps` pouliční lampy, `stops` vybavení
  zastávek, `signs` návěsti pro řidiče, `supports` trolejové podpěry, `tramtypes` nízkopodlažní typy vozů;
  `&historic=1` historické vozy (#1089, #889, #1521, #1234, #1520, #1519).

## alpha-8 (20. 12. 2026)

- **Spoje** jedou vlastní trasou a správným směrem i podle novějšího jízdního řádu (#1017).
- **Výkon:** provoz „automaticky“: slabší počítač si ho po 20 sekundách sám sníží; zrcátko na pomalém stroji
  v každém druhém snímku, méně výpočtů pro auta a chodce (#705, #908).
- **Výhled** ze stanoviště se na rovné trati nehoupe (#705).
- **Pedály:** Logitech G29 funguje sám, jiné zkalibrujete v Ovládání → Fyzické pedály (#592).
- **Špatná odbočka na konečné:** jiné nástupiště můžete obsloužit za 30 bodů místo 150 (#1261).
- **Mapa:** F2 nebo ťuknutí na minimapu ukáže celý spoj; minimapa ukazuje 1,2 km dopředu (#1261).
- **Návěstidla a výhybky:** návěsti výhybek souhlasí se signály a nezakrývají se; na pěti místech se už nezastavuje
  kus před označníkem (#1252, #1399, #733).
- **Chodci a auta:** lidé po chodnících, ne po kolejích; auta v tunelech a lidé v podchodech pod zemí; ke dveřím
  se jde po nástupišti (#1189, #1244, #556, #1203).
- **Hlášení:** přestup na metro a vlak, výstup do vozovky; opravená výslovnost (#894).
- **Koleje** nemizí pod ložem a mají žlábek (#1407); **pult** je na širokém monitoru souvislý (#734).

## alpha-7 (17. 12. 2026)

- **Volná jízda po celé Praze** z libovolné zastávky, s cílem a cestou; pět původních linek zůstává (#1111, #1146,
  #1125, #1126, #1183).
- **Jízda podle jízdního řádu:** spoj podle linky, času nebo zastávky, celý kurz od vozovny po zatažení, přerušenou
  jízdu obnovíte z menu (#985, #1184, #1185, #1257, #1261, #1263, #1382).
- **Provoz:** ostatní tramvaje podle jízdního řádu, auta v pruzích, chodci na chodnících a přechodech; silný provoz
  je zkušební (#35, #1190, #1191, #1192, #1193, #1284, #1285).
- **Chodci a cestující:** nové animované postavy, které si cestou do vozu drží vzhled; nástup je vidět v zrcátku
  (#944, #945, #1203, #1342, #1382).
- **Návěstidla a výhybky:** tramvaje se řídí signály na křižovatkách; čísla výhybek a tabulky návěstidel (#33,
  #1057, #1068, #1195, #1252, #1382).
- **Počasí a topení:** delší brzdná dráha za deště, na listí a na náledí; za zimu nebo horko v salonu se ztrácejí
  body (#1310).
- **Řízení T3:** brzdová světla, směrová klika a couvání do 10 km/h (#640).
- **Telefon a tablet:** brzda vlevo, jízda vpravo, STOP podržením, zrcátko zvětšíte klepnutím (#661, #1288).
- **Zvuk a vzhled:** zvuk ze salonu T2R 6004, zvonek z vozu 6003, adventní tramvaj a nátěry ve 4K (#50, #956).
- **Město** se načítá za jízdy; mosty s chodníky, stožáry podle zaměření, tři tunely (#715, #1018, #1078, #1152,
  #1174, #1378).
- **Zastávky:** název a písmeno nástupiště na označníku, české hlášení na celé síti (#674, #894).
- **Jízdní řády** z nočního archivu: poslední měsíc i dny dopředu (#1201, #1204, #1210, #1299).
- **Menu** se záložkami kdekoli ve městě; hlášení o výkonu lze odeslat z menu (#896, #1202, #1225).

## alpha-6 (29. 11. 2026)

- **Zastávky:** přístřešky podle katalogu IPR na místech ze zaměření i ve výklencích chodníků (místo dosavadní
  skleněné krabice), lavičky, koše, stojany na kola, sloupky a skleněné zábradlí podél nástupišť (#889).
- **Ulice:** poklopy, mříže vpustí, hydranty a šoupata v jejich skutečných rozměrech; trakční stožáry a růžice na
  fasádách stojí tam, kam je staví stavba trati (#14).
- **Hlášení zastávek** česky na lince 17, zatím na zkoušku (#894).
- **Trolej** pod nízkými mosty a konstrukcemi klesá a sběrač ji sleduje (#71).
- **Cestující:** nastupující čekají u svých dveří, vystupující jdou rovnou ven a drží se nástupiště; když jsou
  otevřené jen přední dveře (Dveře I), čekající jdou k nim a z prvního vozu se jimi vystupuje; výchozí konečná
  začíná s prázdným vozem (#249).
- **Auta** nevjedou na koleje, kde by na nich musela stát: počkají, až bude za nimi místo (#602).
- **Terén:** všechny linky znovu postavené: zdi, schody, chodníky u zdí, rampy, trávníky, ostrůvky, mosty u předmostí
  a pod ulicemi (#757, #653, #13, #742, #770, #638, #867, #824), výška koleje na travnatém svršku (#876).
- **Výkon a obraz:** v menu měřítko vykreslování a vyhlazování hran (zapnuté), žádný černý snímek při změně kvality,
  test výkonu řekne, kam jde čas snímku, i bez časovače grafické karty (#705).
- **Verze** v menu uvádí vydání a přibyl tento seznam (#931).

## alpha-5 (25. 11. 2026)

- Cestující v naší soupravě: nastupují a vystupují dveřmi, sedí i stojí (#249); chodci se v záběru pohybují (#251).
- Pět druhů silničních vozidel (#250), která dávají přednost na kolejích (#602).
- Terén se načítá po dlaždicích z předem postaveného modelu (#30, #509); zdi, schody, terasy, dlážděné dvory a
  nástupiště podle zaměření (#757, #697, #447, #776).
- Pult a kabina řidiče podle vozu 6921 (#246); zvukový balíček T2R 6004 (#636).
- Jednoduché ovládání s pérovanou pákou (#837); jízda nezávislá na snímkové frekvenci (#722).

## alpha-4 (15. 11. 2026)

- Hra drží skutečný čas i pod 20 snímky za sekundu (#609); dohlednost podle mlhy a velikosti (#610).
- Autopilot jezdí blíž časům skutečné jízdy (#502).
- Balíčky vozidel, nátěry, vozové parky a zvukové balíčky (#530, #529, #527, #528).
- Ovládání gamepadem (#592); pohled z kabiny a zvenku (#597, #541).
- Kolejový svršek podle druhu (#52, #547, #548), snížené obrubníky u přechodů (#303), povrchy ulic (#512).

## alpha-3 (11. 11. 2026)

- Telefon: celá obrazovka, na šířku, ovládání pod oběma palci (#485).
- Vzdálenost k omezení rychlosti v celých metrech (#486); verze v menu se správnou diakritikou (#487).

## alpha-2 (11. 11. 2026)

- Test výkonu měří od odjezdu, srovnávací jízda z Palackého náměstí (#350).

## alpha-1 (11. 11. 2026)

- První uzavřená alfa na sim.8b.cz (#350).
<!-- /help -->
