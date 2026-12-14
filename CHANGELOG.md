# Co je nového

Změny v každé verzi uzavřené alfy na [sim.8b.cz](https://sim.8b.cz/), od nejnovější. Verzi, kterou hrajete, uvádí
menu pod tlačítky (Verze alpha-N …), hra ukazuje tento seznam pod tlačítkem Co je nového. Čísla v závorkách jsou
úkoly v [repozitáři](https://github.com/jnd-cz/prague-transport-sim/issues). English: CHANGELOG.en.md.

<!-- help -->
## alpha-7 (koncept)

- **Celá síť:** volná jízda po celé tramvajové síti Prahy: start na kterékoli zastávce a ve kterémkoli směru, cíl a
  navigace k němu, výhybky se staví podle cesty (#1111, #1146, #1125), s kabinou, pultem, ovládáním a zvukem jako na
  lince (#1126).
- **Kterýkoli kurz dne:** spoj se vybírá podle linky, času nebo zastávky a vůz jede celý svůj oběh: z vozovny, přes
  konečné na další spoje a zpět (#985, #1184, #1185). Platí pravidla jako na lince: zastávky, návěstidla, překročení
  rychlosti a vykolejení, trest za jízdu mimo trasu i cesta zpět na ni, přeskočení čekání před odjezdem a závěrečná
  obrazovka (#1257, #1261). Po návratu do menu jde rozjetou jízdu navázat tam, kde skončila (#1263).
- **Tramvaje podle jízdního řádu** jezdí po celé síti: vyjíždějí z vozoven, objíždějí konečné, čekají na nich tak, aby
  se dvě T3 minuly, a dávají si přednost na křižovatkách (#35, #1162, #1272, #1284, #1285).
- **Návěstidla:** tramvajová návěstidla ukazují fáze svých křižovatek a naše i ostatní tramvaje je dodržují (#33,
  #1068, #1195); výhybky mají kontakty a značky (#1057) a výhybková návěstidla svítí podle postavené větve (#1252).
- **Auta** jezdí v jízdních pruzích podle vodorovného značení přečteného z ortofota a uhýbají z dosahu projíždějící
  tramvaje (#556, #1190, #1191).
- **Město po dlaždicích:** terén, budovy, stromy, koleje, trolej se stožáry, zastávky s nástupišti a přístřešky,
  pouliční vybavení a lampy v celé Praze se načítají podle toho, kudy jedete; v dálce panorama a dominanty (#715, #31,
  #1058, #1078, #1089, #1094, #1122).
- **Stavby:** mosty s kolejí, vozovkou a chodníky v jednom celku, tunely na Barrandově a v Třebenické, trakční stožáry
  podle zaměření i na mostech (#1018, #1152, #277, #1174).
- **Cestující** nastupují bez hluchých chvil u dveří a jdou k těm, které se uvolní nejdřív (#944, #945).
- **Zastávky:** názvy na označnících velkými písmeny a písmeno nástupiště (#674); česká hlášení zastávek pro celou síť
  (#894).
- **Jízdní řád** z nočního archivu na serveru: dny posledního měsíce i dny dopředu, čísla kurzů o víkendech, den
  s neúplnými daty je označený (#1201, #1204, #1210, #1299).
- **Menu** v záložkách a nad celým městem (#896, #1202); dotyk neztrácí tahy ani roztažení prsty (#1288).
- **Vozy:** adventní tramvaj a nátěry ve 4K pro vestavěnou T3 (#956).
- **Výkon:** hlášení o výkonu přímo ze hry (pauza, menu, konec jízdy) s rozpisem, kam jde čas snímku (#1225).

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
