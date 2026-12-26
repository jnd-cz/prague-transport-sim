# Co je nového

Změny v každé verzi uzavřené alfy na [sim.8b.cz](https://sim.8b.cz/), od nejnovější. Verzi, kterou hrajete, uvádí
menu pod tlačítky (Verze alpha-N …), hra ukazuje tento seznam pod tlačítkem Co je nového. Čísla v závorkách jsou
úkoly v [repozitáři](https://github.com/jnd-cz/prague-transport-sim/issues). English: CHANGELOG.en.md.

<!-- help -->
## alpha-9 (koncept)

- **Výkon:** na slabém počítači asi dvojnásobek snímků (zkušební Intel N100: z 12 na 24 za sekundu) a žádné dlouhé
  záseky; ostatní tramvaje, značky, návěstidla a lampy se kreslí společně (#908, #1006, #1481, #1495).
- **První spuštění:** úvodní obrazovka se třemi volbami: První jízda s krátkou lekcí, Svezte se (tramvaj jede sama,
  převezmete ji, kdy chcete) a Jízda podle pořadí. Obě jízdy zůstávají v menu (#1450).
- **Obrazovka při jízdě** je přehlednější: méně hlášek najednou, ovládání na požádání klávesou F1 (#1469).
- **Mosty:** mostovky s vozovkou, chodníky a kolejemi jako ulice, kolejový svršek podle leteckých snímků; hrb
  v Nádražní ulici je pryč (#733, #1510, #1114).
- **Vánoce:** do 6. ledna jezdí několik souprav se světelnými řetězy a mazací tramvaj 5572 po své skutečné trase
  (#1547, #1554).
- **Vykolejení:** tramvaj jedoucí povolenou rychlostí už nevykolejí těsně za obloukem (#1475).
- **Trolej:** stožáry ve svahu a za zdí ukazují jen to, co z nich vyčnívá (#1234).
- **Aktualizace:** hra oznámí, když je na serveru nová verze nebo se právě nahrává (#1459).
- **Na zkoušku, přepínačem v adrese** (`&gfx=` a názvy oddělené čárkou): `lamps` pouliční lampy, `stops` vybavení
  zastávek, `signs` návěsti pro řidiče, `supports` trolejové podpěry, `tramtypes` nízkopodlažní typy vozů;
  `&historic=1` historické vozy (#1089, #889, #1521, #1234, #1520, #1519).

## alpha-8 (20. 12. 2026)

- **Spoje jedou svou trasou a správným směrem.** S novějším jízdním řádem začínala řada spojů na opačné konečné
  nebo jela trasou jiné linky: linka 12 na Barrandov vyjížděla z Barrandova, linka 24 ze Spořilova stála u vozovny
  Kobylisy. Každý spoj teď dostane vlastní trasu podle svých zastávek, ať je jízdní řád jakkoli nový (#1017).
- **Plynulejší jízda na slabších počítačích.** Provoz je nově nastaven na „automaticky“. Když počítač střední
  provoz nestíhá, hra ho asi po 20 sekundách jízdy sama sníží na slabý, oznámí to a příště tak rovnou začne.
  Vlastní volba v záložce Hra platí dál. Auta a chodci zaberou méně výpočtů, zrcátko se na pomalém stroji
  kreslí v každém druhém snímku a po předchozí jízdě nebo testu výkonu hra uvolní paměť (#705, #908).
- **Klidný výhled ze stanoviště.** Na rovné trati se už stanoviště uměle nehoupe. Náklon v oblouku, změny sklonu,
  rozjezd a brzdění jsou znát dál (#705).
- **Fyzické pedály.** Logitech G29 funguje v pokročilém ovládání sám. Jiné pedály zkalibrujete v záložce
  Ovládání → Fyzické pedály (#592).
- **Špatná odbočka na konečné.** Když na konečné zajedete k jinému nástupišti pro cestující, můžete ho obsloužit
  a přijdete celkem o 30 bodů místo 150. Couvání zpět a dlouhé objížďky stojí 150 bodů jako dřív (#1261).
- **Mapa.** F2 nebo ťuknutí na minimapu ukáže právě jetý spoj od konečné po konečnou. Minimapa ve stanovišti
  ukazuje trasu 1,2 km dopředu, bez pozdějších průjezdů stejným místem (#1261).
- **Návěstidla a výhybky.** Na jedenácti zkontrolovaných rozjezdech souhlasí návěst výhybky se signálem
  pro tramvaje. Návěsti sousedních výhybek visí vedle sebe a nezakrývají se. Návěstidlo společné pro dva směry
  stojí před rozjezdem a zdvojená návěstidla se kreslí jednou. Na Palackého náměstí a čtyřech dalších místech
  už tramvaje nezastavují u návěstidla kus před označníkem (#1252, #1399, #733).
- **Chodci a auta.** V ulicích s tramvají chodí lidé po chodnících, ne po kolejích. Auta v tunelech a chodci
  v podchodech a vestibulech metra jsou pod zemí. Přes nástupiště Želivského a Trojská už auta nejezdí.
  Lidé na zastávce jdou ke dveřím po nástupišti, ne vozovkou (#1189, #1244, #556, #1203).
- **Hlášení.** Při volné jízdě i jízdě podle jízdního řádu zazní „Přestup na metro“, „Přestup na vlak“
  a „Výstup do vozovky“. Opravená je výslovnost několika názvů a Nákladové nádraží Žižkov v Olšanské ulici
  se hlásí podle nástupiště (#894).
- **Koleje** už místy nemizí pod svým ložem a kolejnice mají žlábek (#1407).
- **Široké monitory.** Pult stanoviště je na ultraširoké obrazovce souvislý, bez mezer a uříznutých panelů (#734).

## alpha-7 (17. 12. 2026)

- **Volná jízda po celé Praze.** Vyberte si zastávku a směr. Když zadáte cíl, hra ukáže cestu a může za vás
  stavět výhybky. V nabídce zůstává i pět původních linek (#1111, #1146, #1125, #1126, #1183).
- **Jízda podle jízdního řádu.** Najděte spoj podle linky, času nebo zastávky. Můžete odjet celý kurz od výjezdu
  z vozovny až po zatažení. Čekání před odjezdem lze zkrátit a přerušenou jízdu obnovit z menu. Upozornění na
  ukončení jízdy v zastávce Libuš se týká jen spojů, které tam končí (#985, #1184, #1185, #1257, #1261, #1263, #1382).
- **Provoz kolem tramvaje.** Ostatní tramvaje jezdí podle jízdního řádu a dávají si přednost na křižovatkách.
  Auta se řadí do pruhů a chodci používají chodníky a přechody. Výchozí provoz je střední. Silný je zkušební
  a mohou při něm vznikat zácpy (#35, #1190, #1191, #1192, #1193, #1284, #1285).
- **Chodci a cestující** mají nové animované postavy s texturami. Cestou z chodníku až do vozu si zachovají
  vzhled i oblečení. Vybírají si volné dveře a před výstupem se k nim otočí. Nástup uvidíte i ve zpětném zrcátku
  (#944, #945, #1203, #1342, #1382).
- **Návěstidla a výhybky.** Tramvaje se řídí signály na křižovatkách. Na Palackého náměstí ukazuje návěstidlo
  za nástupištěm volno rovně nebo vpravo. Přibyla čísla výhybek a každé návěstidlo z dvojice P a L má vlastní
  tabulku (#33, #1057, #1068, #1195, #1252, #1382).
- **Počasí a topení.** Na celé síti počítejte s delší brzdnou dráhou za deště, na spadaném listí a na náledí.
  Topení ovlivňuje teplotu na stanovišti i v salonu. Za zimu nebo horko v salonu můžete ztratit body (#1310).
- **Řízení T3.** Na všech třech modelech fungují brzdová světla a směrová klika. Po zastavení můžete po projeté
  trase couvat rychlostí až 10 km/h (#640).
- **Na telefonu a tabletu** ovládáte brzdu vlevo a jízdu vpravo. Stupeň zvolíte dotykem nebo tahem po pedálu.
  Podržením STOP nouzově brzdíte. Klepnutím na zrcátko ho zvětšíte (#661, #1288).
- **Zvuk a vzhled vozů.** Všechny tři T3 mají ve výchozím nastavení zvuk ze salonu T2R 6004 s nahrávkami dveří
  a stykačů. Zvonek pochází z vozu 6003. Přibyla adventní tramvaj a nátěry ve 4K pro vestavěnou T3 (#50, #956).
- **Město** se načítá postupně za jízdy. Přibyly mosty s chodníky, trakční stožáry podle zaměření a tunely
  na Barrandově, v Třebenické a pod Vyšehradem. Fasády už nepřekrývají jednobarevné stěny a nastavení vyhlazování
  platí i pro zrcátko (#715, #1018, #1078, #1152, #1174, #1378).
- **Zastávky** mají na označníku název velkými písmeny a písmeno nástupiště. České hlášení funguje na celé síti
  (#674, #894).
- **Jízdní řády** z nočního archivu pokrývají poslední měsíc i dny dopředu. Najdete v nich čísla víkendových
  kurzů a upozornění na neúplná data (#1201, #1204, #1210, #1299).
- **Menu** má záložky a otevřete ho kdekoli ve městě. Hlášení o výkonu s rozpisem času na snímek můžete odeslat
  z menu, při pauze i po skončení jízdy (#896, #1202, #1225).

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
