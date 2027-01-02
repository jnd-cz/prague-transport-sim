# Tatra T3 — pražské tramvaje

**Česky** · [English](README.en.md) · [Pro vývojáře](DEVELOPING.md) · [Vlastní vozidla](docs/vehicles.cs.md)

Řízení tramvaje Tatra T3 v 3D Praze postavené ze skutečných dat: pořadí z jízdního řádu dne a volné jízdy po
celé tramvajové síti. Data: OpenStreetMap (kolejová síť, silnice, zeleň), Digitální technická mapa Prahy
(zaměřené ulice, dopravní vrstva DI pro koleje), 3D budovy a mosty IPR Praha, lidarový terén a jízdní řád
PID GTFS.

## Spuštění

```bash
python tools/serve.py 8742
```

Otevřete http://localhost:8742. Nic se nesestavuje: jsou to prosté moduly ES, knihovna Three.js se načítá z CDN.

Čerstvý klon nejdřív potřebuje herní data: [Set up](DEVELOPING.md#set-up).

<!-- help -->

## Hra

### Vaše směna

- Poprvé hra přivítá třemi volbami: **První jízda** (krátká lekce na lince 17 z Podolské vodárny přes Výtoň na
  Palackého náměstí: jedna výzva po druhé, dveře, rozjezd, výběh, brzdění, zastávka, první návěstidlo, výhybka, nižší rychlost a auto v cestě;
  bez jízdního řádu a bez bodů, s jednoduchým ovládáním, lekci lze přeskočit), **Projížďka** (linka 22 z Národního divadla na Pohořelec: tramvaj jede sama, díváte se zvenku,
  pruh nad pultem nabízí změnu pohledu a převzetí řízení; body se počítají až od převzetí) a **Jet směnu** (menu).
  Obě jízdy pak zůstávají v menu na kartě Jízda; po Obnovit výchozí (Data) hra přivítá znovu.
- Hra se otevře s menu nad městem, tam, kde jste naposledy jeli (poprvé na klidné zastávce Dědina, jejíž okolí se
  načte rychle). Pořadí z jízdního řádu
  nebo volná jízda z menu začne hned na místě, bez načítání stránky; „Zpět do menu“ jízdu pozastaví a menu ukáže
  nad ní. Hry na pěti postavených linkách zůstávají v seznamu linek jako starší režim: každá načítá vlastní svět.
  Jejich označníky uvádějí denní linky, které na zastávce staví; tramvaje těchto linek jedou před vámi.
- **Volná jízda** (první v seznamu linek v menu): celá síť, bez jízdního řádu. Napište název výchozí zastávky (klidně
  bez diakritiky), vyberte nástupiště podle zastávek, které po něm následují, a Zahájit: tramvaj stojí u toho
  nástupiště čelem tím směrem. Výhybky stavíte sami: Tab jako rádio postaví křižovatku před vozem do dalšího směru,
  vlevo, rovně nebo vpravo, všechny výhybky toho rohu najednou; v depu přestaví jen výhybku před vozem, jednu po
  druhé. Stavěcí klíč a kontakty v troleji přestavují po jedné výhybce; s automatickými výhybkami (výchozí) staví
  cestu k cílové zastávce rádio samo a kontakty nestaví nic. Zadáte-li i cílovou zastávku, menu ukáže cestu
  (km a výhybky proti hrotu), nebo proč žádná nevede (plánovač hledá cestu vpřed); za
  jízdy je cesta modře na mapě a před každou výhybkou proti hrotu obrazovka řekne, kam jet a zda výhybka tak leží.
  Sjedete-li z cesty, najde se nová z místa, kde jste. Autopilot volnou jízdu zatím neřídí. Volba volné jízdy zůstává
  uložená v tomto zařízení.
- Zastávky mají skutečné časy odjezdů. Otevřete dveře, počkejte na nástup a odjeďte včas; předčasný odjezd
  stojí nejvíc bodů. Zastávky na znamení (✋) můžete projet, když nikdo nečeká.
- Zastávku obsloužíte, když tramvaj stojí v místě určeném podle čela vozu:
  - **U nástupiště dlouhého aspoň 15 m,** je-li v datech: celá souprava stojí podél něj, konec soupravy nejvýše
    3 m před začátkem nástupiště a čelo nejvýše 4 m za jeho koncem. Za první soupravou tak může obsloužit
    zastávku druhá, na delším nástupišti i dvě soupravy 2×T3 za sebou (asi tři čtvrtiny zastávek). U nástupiště
    kratšího než souprava stačí čelo od 8 m před jeho koncem do 4 m za ním. Čelo u označníku (od 2,5 m před ním do
    3 m za ním) zastávku obslouží vždy, i když konec delší soupravy stojí mimo nástupiště: cestující nastupují
    dveřmi podél nástupiště.
  - **Jinde:** čelo od 20 m před označníkem do 12 m za ním.
- Bod zastavení je označník, pro každou soupravu a bez ohledu na návěstidla: do 3 m od něj získáte bonus 15 bodů za přesnost. Zastavit o kousek dál se stává
  i ve skutečnosti a cestující přesto nastoupí a vystoupí, proto do 4 m za označníkem hra nic nestrhne; přejetí
  o více než 4 m stojí 20 bodů, i když zastávku obsloužíte. Zastavení dál vzadu v povoleném místě se netrestá.
- Cestující: počítadlo ve voze (běžná obsaditelnost 110, nejvýše 160 na vůz). Poptávka se řídí denní dobou:
  ranní (7–9:30) a odpolední (15:30–17:30) špička přivádí davy, v noci je klid; při plném vozu zůstanou cestující
  čekat na další spoj. Na první zastávce linky je vůz prázdný a cestující jen nastupují. Kdo čeká na jiné linky,
  stojí jen na zastávkách, kde nějaké jiné linky jezdí. Dokud tramvaj v zastávce stojí, přicházejí další z obou konců
  nástupiště, tolik, kolik jich za interval linky podle jízdního řádu přijde, a nastoupí, když dojdou ke dveřím
  ještě otevřeným. Kdo vidí, že by chůzí odjezd nestihl, ale během ano, rozběhne se. Na ty, kdo jdou, řidič
  nečeká; na ty, kdo běží ve chvíli, kdy je tramvaj připravená odjet, počkat může: každý z nich, kdo nastoupí,
  dá 5 bodů, ale zpoždění body bere. Kdo tramvaj nestihne, zůstane na zastávce bez trestu. Kdo vystoupil, odchází
  k bližšímu konci nástupiště. Kdo přijde nebo přiběhne, je jedna postava od nástupiště až po místo ve voze.
- Nástup a výstup trvají tak dlouho, jak cestujícím trvá projít dveřmi: každé dveře mají dva proudy, nejdřív
  vystoupí ti, kdo stojí nebo sedí nejblíž dveřím, pak nastoupí čekající a jdou si sednout nebo stoupnout. Kdo
  vystupuje, vstane už při příjezdu k zastávce a postaví se ke dveřím, takže vyjde hned, jak se otevřou. Ve voze
  je 24 sedadel a 81 míst k stání; kdo nastoupí nad těchto 105, toho vůz jen počítá (až do 160). Asi pětina
  nastupujících zůstane stát, i když je volno; uvolněná sedadla zaberou stojící, kteří chtějí sedět, i za jízdy. Kdo už je na schodech,
  když zavřete dveře, projde; ostatní počkají u dveří a nastoupí, když je znovu otevřete (zavřít jim dveře před nosem
  stojí 15 bodů za každého); když odjedete, zůstanou na zastávce. Kdo nestihl vystoupit, vystoupí na další.
  Klávesou `U` (Dveře I) otevřete jen přední dveře u řidiče: tudy řidič vystupuje se stavěcím klíčem a tudy
  pustíte toho, kdo přiběhne zepředu. Čekající k nim dojdou a nastoupí, z prvního vozu se jimi vystupuje, z druhého
  vozu se vystoupit nedá, dokud klávesou `D` neotevřete všechny dveře.
  S podrobným modelem tramvaje (výchozím) jsou cestující vidět: okny sedí a stojí ve voze, po schodech vystupují a
  nastupují, čekající jdou z nástupiště ke dveřím a v pravém zrcátku uvidíte, kdo ještě nastupuje. Ty nad 105 vůz jen
  počítá a vidět jsou jen na schodech a venku.
- Změna linky: spoj může na trase linky a na konečné změnit číslo (linka 9 pokračuje na Nákladovém nádraží Žižkov jako 10):
  cestující mohou zůstat ve voze, vystoupí jen ti, kdo tu vystupují i jinak; přepnou se směrové tabule i údaje na obrazovce
  a tramvaj odjíždí jako 10.

### Klávesy

| klávesa | co dělá |
|---|---|
| `W` / `↑` | k jízdě (stupně J1–J5; jednoduché: hned o stupeň, držením o další dva za sekundu, puštěná páka je na nule jako po N; pokročilé: ťuknutí o stupeň, držením dál) |
| `S` / `↓` | k brzdě (B1–B5, stejně) |
| `Mezerník` | nouzová a kolejnicové brzdy (držet) |
| `N` nebo `0` | obě šlapky volné (výběh) |
| `1`–`5` | jízdní stupeň; se `Shift` brzdný |
| `R` | zabrzdit a odbrzdit zajišťovací brzdu (pokročilé ovládání) |
| `End` / `Insert` / `Home` | vypínač řízení 0 / 1 / 2. Směna začíná se zapnutým řízením. Po vypnutí nastartujte přes 2, po uvolnění se přepínač vrátí na 1. |
| `Page Up` / `Delete` / `Page Down` | směrová klika vpřed / 0 / vzad. V nule vůz jede výběhem bez dynamické brzdy. Před změnou na opačný směr zastavte. Vzad lze jet po projeté trase do 10 km/h. |
| `Backspace` | záchranná brzda na panelu. Obnovte řízení polohou 2. |
| `J` | vnější osvětlení den / noc. V poloze noc svítí i obrysová a koncová světla. |
| `A` | pískování (držet) |
| `D` | dveře (Dveře II: všechny) |
| `U` | jen přední dveře u řidiče (Dveře I) |
| `B` | zvonec |
| `Y` | tlačítko **Výhybka**: proud přes kontakt (držet) |
| `C` | odpojení topení (držet pod kontaktem, pro průjezd bez proudu) |
| `X` | přestavit výhybku stavěcím klíčem (stojící vůz; přední dveře se řidiči otevřou a zavřou samy) |
| `H` / `K` / `F` | topení sedaček v salónu / kalorifer / klapka odpadního tepla |
| `Q` / `E` nebo `←` / `→` | pohled z levého / pravého okna (držet) |
| `G` | přiblížit pohled ze stanoviště třikrát, jako když se řidič zahledí do dálky: přečtete návěst na 75 m (držet, i v pauze) |
| `Z` | pravé zrcátko zapnout a vypnout |
| `Tab` | postavit křižovatku před vozem do dalšího směru, jako rádio (ve hře na lince: panel řidiče složit do úzkého pruhu a rozložit) |
| `,` / `.` | směrovky vlevo / vpravo (znovu: vypnout); dávají se před odbočením na křižovatce a v zastávce, kde cestující přecházejí jízdní pruh (vpravo, od brzdění do rozjezdu) |
| `/` (na české klávesnici `-`) | výstražná světla |
| `L` | dálková světla: držením problik, se `Shift` zapnout a vypnout |
| `V` | pohled ze stanoviště řidiče nebo zvenku |
| `O` | autopilot zapnout a vypnout |
| `T` | město, pořadí: přeskočit čekání před odjezdem (jede autopilot, do minuty před odjezdem) |
| `F1` | ovládání nakreslené na zařízení, které právě používáte (klávesnice, gamepad, dotyk), nejdřív to nejnutnější. Jízda se pozastaví. Zavřete klávesou `F1` nebo `Esc`. Prvních 15 sekund jízdy klávesu připomíná malá nápověda nad pultem. |
| `F2` | mapa aktuálního spoje od konečné ke konečné (také klepnutím na minimapu). Jízda se pozastaví. Mapu zavřete klávesou `F2` nebo `Esc`. Minimapa ukazuje fialově posledních 200 m a červeně až 1 200 m před tramvají. |
| `M` | zvuk zapnout a vypnout |
| `P` / `Esc` | pauza |
| `F9` | napsat nám (zpětná vazba) |

Bdělostní pedál, je-li v menu zapnutý, je držený `Shift`.

### Jízda

- **Výzbroj TR 37 vozu T3:** dvě šlapky bez aretace. Jízdní stupeň (J1–J5) nastaví proud, který zrychlovač
  drží postupem přes svých 99 poloh (odporníky do 75, šuntování při 80–95); brzdný stupeň (B1–B5) nastaví
  brzdný proud; elektrodynamická brzda slábne pod ≈6 km/h, kde nastupují čelisťové brzdy (částečně na
  stupních 3–4, plně od stupně 5 nebo se zajišťovací brzdou); konec zdvihu brzdové šlapky přidá kolejnicové brzdy.
  Otevřené dveře nebo brzdová šlapka mimo nulu vypínají trakci. Hned po jízdě se brzda buduje pomalu a stupeň
  5 pak přivede čelisti za jízdy: mezi jízdou a brzdou vyčkejte 2–3 s kvůli vrácení zrychlovače do základní
  polohy. Sloupec šlapek na panelu řidiče ukazuje šlapku (jízda nahoru, brzda dolů, P zabrzděno) a zrychlovač.
- **Zrychlovač** (žlutý sloupec vedle šlapek, dole poloha 1, nahoře 99) se točí jen svým řídicím motorkem, nejvýš
  asi 20 poloh za sekundu, a řídí ho omezovací relé podle proudu: při jízdě vyřazuje odpory, tím rychleji, čím
  vyšší je stupeň. Po puštění šlapky drží malý proud přípravy, takže se s klesající rychlostí vrací (asi 31 při
  20 km/h, 50 při 30 km/h) a při jízdě ze svahu zase stoupá; při brzdění drží proud stupně: čím vyšší stupeň,
  tím níž stojí. Při jízdě znamená vysoko málo odporu, při brzdění naopak hodně.
- **Napájení:** napětí v troleji klesá s vaším odběrem, se vzdáleností od měnírny a s odběrem jiných tramvají na
  stejném napájení (odpory vedení jsou odhad, pozice měníren z OSM). Na odporech to sílu nezmění, jen zrychlovač
  stojí výš; nad nimi slabá trolej znamená menší tah a nižší nejvyšší rychlost. Elektrodynamické brzdě je jedno.
  Motorgenerátor s oběma ventilátory je na jedné hřídeli a jeho sériový motor se točí podle napětí: proto
  tón klesne, když se rozjíždíte, a klesne i přidržením čelistí na dynamu; palubních 26 V regulátor drží.
  Informační panel ukazuje napětí, měnírnu, palubní napětí a otáčky.
- **Ovládání** (menu): *Jednoduché* posouvá páku po stupních a šlapky ovládá jako řidič, stojící vůz samo
  zabrzdí. Páka je na pružině: W/S ji hned posune o stupeň a držené o další dva za sekundu (za 2 s je na
  stupni 5), puštěná je hned na nule jako po N (šlapka se zvedne za necelou půl sekundy), takže ťuknutí
  dá stupeň jen na chvilku; 1–5 a Shift+1–5 nastaví stupeň, který zůstane; *Pokročilé* ovládá přímo šlapky (ťuknutí o stupeň, držením dál rychlostí
  20°/s; držené klávesy se zastaví na brzdném stupni 5) a R zabrzdí a odbrzdí zajišťovací brzdu; po
  zabrzdění se čelisti plně uvolní až jízdní šlapkou. Mezerník je v obou nouzová brzda; v jednoduchém je
  puštěný páka na nule, a kdo chce brzdit dál, drží při puštění S nebo brzdový pedál: pak je na brzdném stupni 5.
- Prázdný vůz zrychluje podle stupně 0,6–1,8 m/s², plný pomaleji; gravitace na sklonech (Chotkova ~7 %),
  odpor v obloucích, couvání po uvolnění brzdy v kopci, boční pohodlí v obloucích.
- Adhezi určuje, co leží na kolejnici: sucho, mokro, mokro s listím, sníh s ledem. Déšť a sníh ji snižují.
  Zvlášť kluzká jsou místa s rozježděným listím na podzim a namrzlé přechody pro chodce v zimě. Příliš velký proud
  protočí kola, příliš silná brzda je zablokuje (ploché body). Pískujte držením A; nouzová brzda pískuje sama a její
  magnetické kolejnicové brzdy na adhezi nezávisí.
- Rychlosti: 50 km/h, pokud traťová rychlost neříká jinak, nejvýše 65 km/h tramvaje T3. Každý oblouk dovolí √(a·R)
  s nevyrovnaným bočním zrychlením 0,8 m/s², nejméně 15 km/h, není-li trať značena níž. Výhybka proti hrotu je 15 km/h
  od jazyků po srdcovku, ať je postavená kamkoli, dokud ji nemine zadní čelo vlaku. Ve smyčce je 15 km/h od výhybky
  do smyčky po výhybku ze smyčky. Označník zastávky, kde vlak nestaví, projede čelo nejvýše 30 km/h (místo s omezenou
  rychlostí: vlak smí zrychlit, jakmile ho čelo mine). Oblouky na vlastním tělese jsou
  převýšené (do 100 mm, u zastávek a konečných bez převýšení); tramvaj i pohled se do nich naklánějí.
- Soupravy: většina linek jezdí dvouvozovými soupravami T3 (2 × 15,2 m přes spřáhla, oba vozy poháněné, šest
  dveří); na lince 23 jezdí sólo historický vůz. Pořadí z jízdního řádu jede se soupravou své linky, volná jízda
  s jedním vozem nebo s tolika, kolik určí „Souprava“ v menu. Každý vůz sleduje kolej na vlastních podvozcích.

### Výhybky

- Každá rozjezdová výhybka (pojížděná proti hrotům) má pracovní trolejový kontakt (žlutý štítek, bílá tabulka s černým trojúhelníkem),
  který ovládá sběrač: projeďte pod ním s proudem pro odbočení, nebo bez proudu pro jízdu rovně — i hned za
  zastávkou, u návěstidla nebo do kopce (odhadnout to patří k umění řidiče).
- Proud teče i při tlačítku **Výhybka** (Y, jako na T3SUCS: jen bez jízdy a se zrychlovačem do polohy 30, tedy
  asi do 20 km/h) a — v zimě — topením, pokud při průjezdu pod
  kontaktem bez proudu nedržíte odpojení topení (C).
- Kontakty jsou ~22 m před výhybkou, nikdy však tam, kde tramvaj stojí se sběračem u zastávky nebo návěstidla.
  Sjezdové výhybky (pojížděné po hrotech, kde se koleje spojují) nic nepotřebují; kolejová křížení nejsou výhybky.
- Červené LED návěstidlo před každou výhybkou ukazuje postavení jazyků (šipka vlevo či vpravo, svislý pruh rovně)
  a bliká, když je výhybka uzamčená. Když to nevyjde, zastavte a použijte stavěcí klíč (X).
- Rychlostní výhybky R07 (Kotlářka, linka 9) a R09 (Podolské nábřeží, linka 17) mají svá návěstidla: číselnou
  tabulku, výzvové návěstidlo, vjezdové pražcové návěstidlo a bílou LED šipku nad číslem. S automatickými výhybkami
  se tramvaj přihlásí sama, když čelo míjí číselnou tabulku (přijímač): výhybka se postaví a zamkne, výzvové
  návěstidlo na 5 s rozsvítí směr a v obvodu svítí pod šipkou číslo, rychlost, kterou se pak výhybka smí projet
  (R09 rovně 30, R07 rovně 50, odbočkou 35 km/h; směr za 15 km/h číslo nemá, s jednoduchým ovládáním ukáže 15).
  Bez přihlášení číslo nesvítí a výhybka se projíždí jako ostatní, 15 km/h. Ve městě bez automatických výhybek
  nastaví Tab před číselným označením volič rádia (první stisk směr, kudy vede trasa, další stisky další směry).

### Návěstidla

- Pražská tramvajová návěstidla (čtyři světla: tři nahoře, jedno dole): dvě krajní horní = stůj; horní
  prostřední + dolní = volno rovně; horní levé nebo pravé + dolní = volno vlevo nebo vpravo; blikající volno
  znamená, že končí. Volbou v menu (karta Hra) ohlásí konec volna výzvové návěstidlo: bliká pod svítícím
  volnem, jak to má předpis DPP D 1/2.
- Výzvové návěstidlo pod ním má tři LED pruhy (\ | /): pruh směru, kterým pojedete, se rozsvítí žlutě, jakmile
  je tramvaj zjištěna, a těsně před volnem bliká. Předvěsti se žlutým štítkem „P“ stojí před návěstidly
  skrytými za obloukem.
- Křižovatky: každé návěstidlo patří k řadiči křižovatky, který pouští postupně tramvaje, auta a chodce. Tramvaj se
  mu přihlásí sběračem pod kontaktem v troleji před křižovatkou a má přednost; řídí se jím i ostatní tramvaje.
  Zůstane-li výzvové návěstidlo tmavé, zastavte těsně před návěstidlem: když tramvaj stojí 10 s, přihlásí ji řidič ručně.
  Příčná doprava jede skutečnou příčnou ulicí a stojí u své čáry, dokud má tramvaj volno.
- Splítka v Letenské (pod budovou u Malostranského náměstí): oba směry sdílejí ~65 m koleje. Návěstidla na obou
  koncích pouštějí do úseku vždy jeden směr, za vjíždějící tramvají se vrátí na stůj a druhou stranu drží, dokud
  se úsek neuvolní, a ještě pár sekund poté. Řídí se jimi i protijedoucí tramvaje.

### Topení

Topení je podle příručky DPP k T3SUCS: sedačky v salónu 0/1/2 (H: tři sedačky vpravo i vlevo / všechny),
kalorifer na stanovišti řidiče 0–3 (K: vypnuto / neohřátý vzduch / polovina topnic / plný výkon) a klapka, která pouští odpadní
teplo z odporníků zrychlovače do salónu (F). Informační panel ukazuje teplotu venku, v salónu a na stanovišti.
Venkovní teplota: Praha teď nebo pevný zimní / podzimní / letní den (menu). Prochladlí cestující (< 12 °C)
a horko, které jste způsobili, stojí body; otevřenými dveřmi teplo uniká; v létě si cestující otevírají okna.

### Panel řidiče

Pult je pult vozu 6921: jeho ovladače v jeho pořadí a s jeho štítky (v angličtině přeložené). Šedý lak je tramvaj,
tmavé sklo je hra.

- **Přístroje:** rychloměr 0–80 km/h s počítadlem, ampérmetr 0–600 A (jízda i brzda), voltmetr baterie 0–40 V
  a doutnavka NAPĚTÍ V TROLEJI (T3 nemá voltmetr trakčního napětí). S asistencí ukazuje červená značka na
  rychloměru nejvyšší dovolenou rychlost. Žlutá značka upozorňuje na nižší limit před vozem.
  Od 150 m postupně zesiluje a od 60 m svítí naplno. Žlutý oblouk k ručičce ukazuje, o kolik ještě zpomalit.
- **Kontrolky** jako na voze: směrovky (zelené), V (VÝSTUP, zelená: cestující zmáčkl znamení řidiči, aby
  vystoupil v příští zastávce na znamení; svítí do otevření dveří), DVEŘE (zelená, když jsou **všechny zavřené**),
  BRZDY I, BRZDY II a VLAK (červené při zabrzděných čelisťových brzdách, VLAK u druhého vozu), ZRYCHLOVAČ
  (oranžová, dokud jsou zařazeny odpory), TOPENÍ ZRCÁTKA.
- **Ovladače** jdou stisknout myší nebo prstem a pošlou klávesu hry (s asistencí je na nich napsaná). Ty, které
  hra zatím neumí (mycí stroj, stěrače, vnitřní osvětlení, havarijní pojezd a další), jsou nakreslené a nic nedělají.
  Najetí myší na ovladač řekne, co dělá.
- **Pomůcky hry** ve skle vpravo: sloupec šlapek se zrychlovačem; s asistencí pomocné kontrolky (rychlost,
  otevřené dveře, proud kontaktem, odjezd, skluz, kolejnicová brzda, písek, bdělost); při pohledu z okna rychlost.
  Informační obrazovka je vlevo, kde má 6921 palubní počítač.
- Pult roste s oknem prohlížeče. Ve hře na lince ho **Tab** složí do úzkého pruhu a zase rozloží.

### Rozhlížení

- Sedíte tam, kde má T3 sedačku řidiče: 0,32 m vlevo od osy vozu a 1,2 m za čelem. Levý sloupek čelního okna
  proto stojí v pohledu vpřed.
- Držením Q / E (nebo ← / →) se díváte levým oknem až k zadní stěně kabiny, která okno přetíná, pravým přes
  přední dveře. S hlavou se otáčí rám stanoviště (sloupky se zaoblenými rohy oken, zadní stěna, dveře) i pult:
  vlevo je bočnice se směrovým přepínačem, kaloriferem, topením, odpojením topení a pískováním, vpravo křídlo
  pultu s osvětlením a jízdním řádem pořadí.
- Pravé zpětné zrcátko (Z zapíná a vypíná) ukazuje bok soupravy a dveře a nic kromě nabídek ho nezakryje. Roste
  s oknem prohlížeče a zorné pole se nemění.
- **Pohled zvenku** (V): kamera obíhá kolem tramvaje. Tažením ji otáčíte a nakláníte, kolečkem nebo dvěma prsty
  přibližujete, dvojklik ji vrátí za tramvaj. Listí stromů mezi kamerou
  a tramvají se nekreslí, takže ji ve stromořadí vidíte.

### Provoz

- Ostatní tramvaje jezdí podle jízdního řádu dne: každá jede své pořadí, ráno z vozovny a nakonec zase do ní, staví
  na svých zastávkách a před červenou, a když ji něco zdrží, má zpoždění. Od tramvaje před sebou držte odstup.
- Od první adventní neděle do Tří králů nosí ve městě několik tramvají jízdního řádu světelné řetězy, jako
  skutečné vánoční tramvaje; které to jsou, určuje seznam pořadí, který dopravce pro ten den zveřejnil, jinak
  den (stejné pro všechny hráče). Kde si nevyberete pořadí určitého dne, řídí se dnešním datem, takže v prosinci
  jezdí i v obyčejné volné jízdě, třebaže jízdní řád dodaný se hrou je říjnový.
- V téže době objíždí odpoledne a večer město i osvětlený mazací vůz 5572, po své skutečné trase a podle vozového
  jízdního řádu dopravce (ne 24. a 31. prosince); zastávkami jen projíždí. Den se pro něj bere stejně jako pro
  vánoční tramvaje. Kde právě je, ukáže F8.
- Auta jezdí v pruzích podél kolejí po skutečném tvaru silnic a v jednosměrkách i po okolní silniční síti, přes
  křižovatky pokračují dál. Na křižovatkách dávají přednost, drží odstup, řadí se za tramvají na společné koleji
  a staví chodcům; tramvaje staví za auty na své koleji.
- Chodci chodí po chodnících a mimo koleje. Vše se plynule objevuje a mizí.
- Provoz (Hra v nabídce): automaticky, slabý, střední nebo silný (zkušební); kolik aut a chodců je kolem tramvaje podle délky pruhů
  a chodníků v okruhu 420 m: slabý 2 auta na km pruhu (nejvýš 30) a 4 chodci na km chodníku (nejvýš 90), jako ve hře
  na lince, střední 5 (100) a 20 (500), silný 10 (200) a 30 (800). Silný je zkušební: ukáže, jak se provoz chová
  v hustém městě, i se zácpami, které se ještě ladí. Automaticky znamená střední; když ho počítač při jízdě městem
  nestíhá (pod 30 snímků za sekundu a simulace bere přes čtvrtinu času), hra po 20 sekundách přejde na slabý, oznámí
  to a na tomto zařízení už slabým začíná. Nabídka ukazuje, co automaticky právě znamená; vlastní volba platí vždy.
  Zpět na střední vrátí Obnovit výchozí nastavení (Data) nebo test výkonu, který počítač zvládne.
- Překážky: zaparkovaná auta zasahující do průjezdného průřezu (zazvoňte) a přecházející chodci.

### Město

- Terén: povrch podle zaměření města a lidaru; opěrné zdi ze zaměření a z dat města jsou jeho součástí
  (Chotkova, nábřeží pod Letnou), Most Legií na mostovce s pilíři.
- Značky: klasické červené pražské označníky; rychlostní návěsti podle předpisu D 1/2 (omezení rychlosti černým
  číslem na žluté, rychlostník bílým na černé, předzvěstní trojúhelník, „r“ oblouku o malém poloměru, nebezpečné
  stoupání a klesání), dvakrát větší než skutečné, aby se daly přečíst na obrazovce. Tabulky
  kontaktů. Přechody
  jsou namalované tam, kde jsou zmapované (ne přes koleje). Návěstidla a značky stojí mimo vozovku: na trakčních
  stožárech, zavěšené na příčných lanech vedle troleje nebo u obrubníku — ne na nástupištích.
- Trolejové vedení: příčná lana kotvená na stožárech u obrubníku (mezi vozovkou a chodníkem), na růžicích ve zdi,
  kde stojí blízko budova, nebo výložník, kde na jedné straně není místo; v obloucích hustěji. Stromy v ulicích
  jsou prořezané tak, aby nezasahovaly do žádné koleje.
- Budovy mají textury podle typu (starý činžák, panelák, kostel, průmyslová hala, prosklená kancelář). Skutečné 3D
  mosty určují výšku mostovky a podjezdnou výšku pod konstrukcemi (i pod zastřešením stanic).

### Volby v menu

Menu se otevře na kartě **Jízda** (pořadí z jízdního řádu, volná jízda a hry na linkách); Zahájit směnu a Nápověda
zůstávají dole a jazyk nahoře, ať je otevřená kterákoli karta. Při návratu do hry (znovu načtená stránka, znovu
otevřená karta) se menu otevře nad místem, kde jste skončili, a nahoře v něm **Pokračovat** rozjede poslední jízdu tam,
kde zůstala: pořadí i s časem, body a zastávkami, volnou jízdu i s cílem; pozastavenou, dokud nepokračujete. Hra si ji
ukládá v tomto zařízení při odjezdu z každé zastávky, každých 10 s jízdy a při odchodu ze stránky. Zahájit směnu přes
uložené pořadí s body se nejdřív zeptá; První jízda a Projížďka ho nechají uložené a neptají se. **Jet pořadí z jízdního řádu** ukáže všechny
tramvajové spoje dne (dnešního, pokrývá-li ho jízdní řád) s jejich pořadím, podle času (výchozí), podle linky a
pořadí nebo podle zastávky (všechny linky, které jí projíždějí), i nepravidelné (zkrácené, výjezdy a zátahy). V menu
nad městem je vybraný spoj, který podle hodin zařízení odjíždí nejdřív, dokud nevyberete jiný nebo volnou jízdu;
**Výchozí zastávka** pod seznamem ho rozjede z pozdější zastávky jeho spoje (výchozí je první) a Zahájit směnu (nebo
Enter či dvojklik v seznamu) ho tam rozjede 20 s před odjezdem, s otevřenými dveřmi a hotovým nástupem, body se
počítají až odtud; vedle tlačítka je napsáno, co se spustí. Na konečné každého spoje ukáže karta jeho body a
zastávky (a body pořadí zatím) a zmizí, když se tramvaj rozjede. Konec pořadí, sjetí z jeho trasy a vykolejení ukážou
výsledky: Jet dál volně (po vykolejení Zpět na koleje, body za vykolejení zůstávají a pořadí jede dál), Jet znovu
nebo Zpět do menu. Výhybku přehozenou proti trase pořadí hra ohlásí; přehozenou zpět, než k ní tramvaj dojede, se nic
nestane. Projetá je **sjetí z trasy** (−150) a karta nabídne cestu zpět: do další zastávky, nejkratší cestu dál (vynechané
zastávky se počítají jako projeté), zpět do zastávky obsloužené před výhybkou, pořadí znovu, nebo jeho konec; vybranou
cestu ukazuje horní lišta, minimapa a štítky výhybek, a kde tramvaj na trasu najede, pořadí pokračuje.
Na konečné můžete zvolit jiné nabízené nástupiště pro výstup či nástup. Po zastavení a otevření dveří se srážka
sníží ze 150 na **30 bodů**. Objížďky nad 10 km najdete za kratšími možnostmi. Kde není cesta vpřed, můžete
vycouvat před výhybku. Na trojúhelníku jeďte nejdřív celým vlakem za výhybku, podle pokynů zacouvejte na druhou
kusou kolej a pokračujte vpřed. Před změnou směru vždy zastavte (Page Down vzad, Page Up vpřed).

Body na pořadí
stojí i jízda s otevřenými dveřmi (100), samovolný pohyb proti zvolenému směru (30), ploché body z zablokovaných kol (40) a bdělostní pedál, je-li v menu
zapnutý (50). Stojí-li tramvaj na pořadí před odjezdem z konečné (nebo z jiné zastávky) déle než minutu a půl,
nabídne tlačítko pod horní lištou a klávesa **T** čekání přeskočit: čas běží 20× rychleji, řídí autopilot (popojíždí za
odjíždějícími tramvajemi a zastaví v zastávce s otevřenými dveřmi) a minutu před odjezdem vrátí tramvaj řidiči.
Kterýkoli ovladač vrátí čas na ×1 dřív. Čeká-li na konečné před vámi jiná tramvaj, uvádí horní lišta s nápovědou při
jízdě její linku a pořadí a kdy odjíždí. Kde je známo, která kolej smyčky patří které lince, stojí vaše tramvaj na koleji
své linky, i když tam čeká za jinou tramvají téže linky; kde má linka známou i náhradní kolej (18 ve Vozovně Pankrác),
jede na ni, když je ta její plná. Ve hře
na lince nastaví spoj této linky zastávku a spoj a spoj, který síť pokrývá, otevře stránku města; spoj jiné postavené
linky otevře její svět, ostatní ukážou, že jejich trasa zatím postavená není. Ostatní karty drží nastavení, uložená
v tomto zařízení:

- **Hra:** nápověda při jízdě, autopilot, bdělostní pedál, automatické výhybky, konec volna na výzvovém návěstidle,
  překážky, počasí, kolejnice, světlo a venkovní teplota. **Počasí** určuje, co je vidět; **Kolejnice**, po čem se jede: podle počasí (výchozí), nebo suché, mokré,
  mokré s listím, se sněhem a ledem v jakémkoli počasí. Kolejnice i každá její změna jsou v záznamu jízdy, takže
  Pokračovat a opakovaná jízda mají stejnou. **Světlo** jde podle hodin hry a dnešního data, u jízdy vybrané na
  určitý den podle toho dne (výchozí): v prosinci se kolem čtvrté stmívá a asi ve tři čtvrtě na pět se rozsvítí
  pouliční lampy, okna a vánoční ozdoby; na silnici a kolejnice svítí i vaše světlomety, dálková (`Shift+L`) dál.
  Kdo chce jezdit pořád za světla nebo pořád v noci, zvolí den nebo noc.
- **Grafika:** rozlišení obrazu, vyhlazování hran, kreslení na zkoušku, přehled výkonu, Test výkonu (jízda
  linky 17 od Palackého náměstí; ve hře na lince té linky) a během jízdy hlášení o tom, jak běží.
- **Zvuk:** hlasitost a ztlumení (i `M`), hlášení zastávek.
- **Vozidla a doplňky** zahrnují model tramvaje, evidenční číslo, nátěr, zvuky, soupravu a balíčky.
  Volba **Zapojení TR 37 při reverzu v nule** platí pro celou vaši soupravu. U výchozího T3SU / SUCS
  zůstane zrychlovač na místě. U staršího T3 sjede k začátku a při opětovné volbě směru za jízdy
  může vůz prudce zabrzdit. Zapojení volíte nezávisle na vzhledu a evidenčním čísle vozu.
- **Ovládání:** Jednoduché nebo Pokročilé, všechny klávesy, gamepad nakreslený s tím, co které tlačítko dělá,
  dotyková tlačítka.
- **Data:** uložit nastavení v tomto zařízení; souhrn výkonu po směně (zeptat se, vždy, nikdy); obnovit výchozí
  nastavení (jazyk a linka zůstanou); jízdní řád pro pořadí: zip PID (data.pid.cz/PID_GTFS.zip, jak si ho stáhnete,
  nebo starší), uložený v prohlížeči; den se čte z nejnovějšího, který ho pokrývá, jinak z jízdního řádu hry. Web hry
  navíc každou noc ukládá jízdní řád PID do archivu (dny posledního měsíce s jejich změnami a dny dopředu): den ze
  staršího jízdního řádu má v nabídce značku *(archiv)* a pořadí vozů si vezme z jízdního řádu vydaného ve stejný
  typ dne (PID řadí spoje podle pořadí jen pro typ dne, kdy jízdní řád vydal). Trasy spojů každého jízdního řádu
  hra položí na koleje města sama, i ty, které jízdní řád hry nezná (odklony, nové linky); spoj, jehož trasa po
  kolejích města nevede, má v seznamu poznámku proč.
- **O hře:** verze, autoři a licence, co je nového, zdrojový kód.

Za jízdy otevře **Nastavení** na panelu pauzy (P) tytéž karty: grafika, zvuk a data platí hned, volby samotné směny
(linka, tramvaj, počasí…) jsou zašedlé do další směny a Zpět do směny (nebo Esc) do ní vrátí.

Podrobně:

- Automatické výhybky, výchozí zapnuté (palubní počítač staví každou výhybku rádiem místo trolejových kontaktů; ve
  městě výhybky trasy spoje a cesty k cílové zastávce); přehled výkonu
  (FPS, doba snímku, volání kreslení, trojúhelníky, paměť JS); Test výkonu (minuta autopilotu na pevném
  úseku, [Testování](#testování)). Při středním nebo silném provozu test zopakuje prvních 15 sekund jízdy
  se slabým provozem. Rozlišení a vyhlazování hran zůstanou stejné.
- Hra ve výchozím nastavení drží rozlišení na 100 %. V menu lze zvolit 75 %, 50 % nebo automatické snížení
  při pomalém vykreslování. Vyhlazování hran jde vypnout (stránka se znovu načte). Prohlížeč si obě volby pamatuje.
- Návěsti pro řidiče mají ve městě i uchycení a je jich víc druhů: úsekové děliče, přijímače rádiového signálu
  a návěsti doplněné podle fotografií. Na kartě Grafika je lze vypnout, hra pak ukáže dřívější tabule.
- Hra potřebuje WebGL 2; když ho prohlížeč nemá, hra při načítání řekne, co zkusit. Když prohlížeč za jízdy odebere hře
  grafickou kartu (na telefonu nejčastěji pro nedostatek paměti), jízda se zastaví a karta nabídne Načíst znovu: ve
  městě pak v jízdě pokračujete tlačítkem Pokračovat, hra na lince má v menu nastavený stejný spoj od další zastávky.
  Když se jízdu ve městě nepodařilo uložit (třeba je plné úložiště prohlížeče), karta řekne, odkdy budete pokračovat,
  nebo že jízda načtením skončí. Po špatném odbočení pokračujete z místa před ním, i to karta řekne.
- **Na zkoušku** (menu, karta Grafika): nehotové kreslení, které si můžete zapnout: vybavení zastávek, trolejové
  podpěry, nízkopodlažní tramvaje a pouliční lampy ve dne. Lampy
  stojí po celém městě podle svých typů, po setmění i bez této volby; od první adventní neděle do 6. ledna visí
  na některých stožárech vánoční ozdoby, ve dne i po setmění. Hra na lince má jen zastávky a podpěry. Změna znovu
  načte stránku, rozjetou jízdu pak vrátí Pokračovat. Prohlížeč si volby pamatuje. Adresa s `gfx=`
  platí místo nich (`?gfx=stops,supports`; prázdné `?gfx=` nezapne nic) a hlášení o výkonu uvede, s čím se kreslilo.
- Model tramvaje: podrobný a pohyblivý (spojení „Tatra T3“ od SimonStrikesBack, CC BY 4.0, a „Tatra T3“ od
  Jakuba Váji (conflig), CC BY-NC 4.0, obojí na Sketchfabu; celek CC BY-NC 4.0): dveře, sběrač, brzdová světla
  a čelisti kolejnicových brzd se řídí hrou, druhý vůz soupravy visí na spřáhle; podrobný klasický (samotný model
  od conflig, CC BY-NC 4.0, stáhne se při výběru); nebo vestavěný jednoduchý, s rozměry a nátěrem podle
  typového výkresu T3, bez interiéru a nehybný, nejlehčí na výkon. S ním jezdí cizí soupravy jako T3 (stříbrný
  nárazník s červenými proužky), T3SUCS i T3M (T3M s bednou odporníků na střeše a zeleným číslem linky), každý typ
  tak často, jak dlouhá je jeho řada evidenčních čísel.
- Evidenční číslo: souprava, kterou jezdíte vy, třeba historické 6892 + 6921, 7269 + 7290 nebo 8080 + 8074,
  nebo jedno číslo (druhý vůz dostane číslo stejného typu); hra si volbu pamatuje pro každý model.
  „Libovolné“ přidělí číslo jako ostatním. Žádné číslo nejezdí po ulici dvakrát a vaše nedostane žádná cizí
  souprava.
- Nátěr: jen u modelu, který má kromě původního i jiné nátěry (zatím žádný): původní, některý z nich, nebo
  „Libovolný“, přidělený jako ostatním; hra si volbu pamatuje pro každý model. Nátěry nosí i část cizích souprav.
- V nabídce **Zvuky** mají všechny tři modely T3 jako výchozí **T2R 6004 · zvuk ze salonu 1.4**.
  Jan Tichavský nahrál dveře a stykače ve voze 6004 a zvonek ve voze 6003. Zvuk pohonu vychází z měření ve voze 7290.
  Pro čistě syntetický zvuk zvolte **Vestavěné**. Hra si volbu pamatuje pro každý model zvlášť a použije ji
  od příští jízdy. Když se balíček nenačte, hra použije vestavěné zvuky. Na nahrávky čeká začátek jízdy nejvýš 8 sekund:
  co do té doby nedorazí, zní zatím vestavěně, hra to jednou oznámí a nahrávka zvuk převezme, jakmile dorazí.
  Když pro zvolený model nainstalujete jeden zvukový balíček, hra ho pro příští jízdu rovnou vybere.
- Hlášení zastávek: vyberte hlas Aoede, Algieba či Sulafat nebo dostupný český hlas prohlížeče a nastavte jeho
  hlasitost. Hlášení zazní na začátku směny a pak 100 m nebo 50 m před označníkem či po zastavení. Hra stáhne
  celý soubor vybraného hlasu a jednotlivé nahrávky z něj připravuje místně. Hlášení je slyšet i v kabině.
  Když nahrávka nedorazí do 3 sekund od chvíle, kdy má zaznít, nebo se nenačte, řekne hlášení český hlas prohlížeče,
  pokud ho zařízení má. Bez něj se na nahrávku čeká.
  Podle nástupiště řekne také přestup na metro nebo vlak, pokud v tu dobu jezdí, a výstup do vozovky (ten ne ve výchozí zastávce).
  [Jak vytvořit vlastní hlas hlášení](docs/announcement-packs.md).
- Balíčky (Vozidla a doplňky): od jiných autorů (tramvaj, nátěr, zvuky nebo vozový park), instalované ze souboru .zip, ze
  složky nebo z adresy, i celý komplet v jednom archivu. Hra každý před nabídnutím zkontroluje (soubory, licenci,
  rozměry modelu a jeho náročnost); odmítnutý ukáže s důvody. Instalované zůstávají jen v tomto prohlížeči a jdou
  vypnout nebo odebrat; nová tramvaj se objeví v menu Model tramvaje. Dole je seznam přihlášených balíčků a
  formulář, kterým autor svůj balíček (soubor .zip nebo jeho adresu) pošle projektu k posouzení; hra ho napřed
  zkontroluje a pošle jen takový, který projde. Formulář začíná tím, jak začít: odkazy na průvodce pro
  přispěvatele, pravidla pro přispěvatele a AI agenty (AGENTS.md) a pravidla balíčků.

### Na telefonu nebo tabletu

Dotykové ovládání se zapne samo. Tlačítko 🎮 v menu volbu uloží pro toto zařízení a při vypnutém
ovládání ho najdete i za jízdy.

- Vlevo je brzda B1–B5, vpravo jízda J1–J5. Přiložte prst rovnou na stupeň nebo po pedálu posouvejte
  prst. Dole je první stupeň. Zvednutím prstu pedál pustíte. Brzda zruší jízdu, pro další rozjezd se
  znovu dotkněte pravého pedálu. Pro nouzové brzdění držte STOP. V pokročilém řízení nejdřív odjistěte brzdu.
- Na pultu jsou dveře, zvonec, směrovky (levá a pravá polovina přepínače) a písek (držet).
  Klepnutím na údaj o stupni vrátíte řízení na nulu. U kontaktu se objeví tlačítko Výhybka,
  při odběru topení i jeho odpojení. Obojí se drží. Ve volné jízdě volíte směr tlačítkem Směr.
- Tažením po čelním skle se rozhlédnete i nahoru a dolů, roztažením dvou prstů přiblížíte pohled.
  Po puštění se výhled vrátí dopředu. Klepnutím na zrcátko ho zvětšíte nebo zmenšíte.
- **Pult → Hra** nabízí pohled zvenku, mapu, zrcátko, autopilota, zvuk, zpětnou vazbu a volbu
  rozložení pultu. Střed skutečného pultu se zobrazí, kde se vejde. Nízký pult nechá víc místa
  pro výhled. Další záložky zpřístupní ostatní ovladače v kabině.

**Co je které tlačítko** ukáže obrázek ovládání: ťukněte na **?** pod tlačítkem pauzy v prvních 15 sekundách jízdy, nebo kdykoli
v pauze na **Ovládání**.

**Celá obrazovka** funguje na výšku i na šířku. Hra se zeptá v menu při prvním spuštění.
Tlačítko ⛶ najdete v menu i v pauze (dvě svislé čárky vlevo nahoře). Na iPhonu v Safari použijte
Sdílet → Přidat na plochu a hru spouštějte z této ikony.

**Displej při jízdě nezhasne**, ani když řídí autopilot a nikdo se obrazovky nedotýká. V menu, v pauze a po konci jízdy
už zase platí nastavení zařízení. Umí to Chrome a Edge od verze 84, Safari od 16.4 (z ikony na ploše iPhonu od iOS 18.4)
a Firefox od 126. V jiném prohlížeči, nebo když to zařízení kvůli úspoře baterie odmítne, displej zhasne jako obvykle:
prodlužte si v nastavení zařízení dobu do zhasnutí.

### S herním ovladačem

Ovladač Xbox nebo PlayStation v Chrome, Edge nebo Firefoxu; prohlížeč ho hře ukáže po prvním stisknutém tlačítku.
Ovladač posílá klávesy klávesnice, takže klávesy fungují vedle něj. Je-li ovladač připojený, bdělostní pedál se počítá jako držený.
V pokročilém ovládání spoušť dá šlapku rovnou na svůj stupeň: jak rychle přejdete z jednoho stupně na druhý, je na
vašem prstu. Vůz stojí na zajišťovací brzdě: Y ji odbrzdí, teprve pak jízdní spoušť pohne šlapkou.

| ovladač | co dělá |
|---|---|
| pravá spoušť | jízdní stupeň 1–5 podle toho, jak hluboko je stisknutá |
| levá spoušť | brzdný stupeň 1–5 podle toho, jak hluboko je stisknutá (přebije pravou); obě puštěné: obě šlapky volné |
| křížový ovladač ↑ / ↓ | k jízdě / k brzdě, držet (jako `W` / `S`) |
| křížový ovladač ← / → | směrovky vlevo / vpravo |
| A / ✕ | dveře |
| B / ○ | zvonec |
| X / □ | pískování (držet) |
| Y / △ | zajišťovací brzda zabrzdit a odbrzdit (pokročilé ovládání) |
| LB / L1 | nouzová a kolejnicové brzdy (držet) |
| RB / R1 | přiblížit pohled (držet) |
| pravá páčka ← / → | otáčí hlavou vlevo / vpravo tolik, kolik je vychýlená, na doraz z bočního okna |
| Back / Share | pohled ze stanoviště nebo zvenku |
| Start / Options | pauza |
| L3 | zrcátko |

### S fyzickými pedály

V nabídce zvolte **Pokročilé** ovládání a ruční řízení. Připojte G29 přes USB, stiskněte tlačítko na volantu
a nechte oba pedály nejdřív uvolněné. Podpora vychází z rozložení naměřeného ve Firefoxu ve Windows 11.

U jiné sady nebo jiného rozložení G29 vyberte zařízení v **Ovládání → Fyzické pedály**. Zaznamenejte klidovou
polohu, plný plyn, plnou brzdu, oba pedály současně a návrat do klidu. Prohlížeč musí vidět dvě samostatné osy
na jednom zařízení. Po kalibraci se toto zařízení používá jen pro pedály. Před rozjezdem uvolněte parkovací brzdu
klávesou `R`. Stejnou klávesou vůz zase zaparkujete.

Plný rozsah každého pedálu odpovídá 40° řadiče HG 14 ve voze T3. Na konci brzdového pedálu se přidá
kolejnicová brzda na zadním podvozku od 92,5 % rozsahu a na obou podvozcích od 98,75 %.
Po pauze nebo opětovném připojení nejprve oba pedály uvolněte.

## Autopilot

Zaškrtněte v menu „Autopilot — jen se dívat na jízdu“ nebo na pořadí z jízdního řádu stiskněte **O** (volnou jízdu
zatím neřídí). Plánuje rychlost podle
omezení, zastávek, návěstidel, překážek a tramvaje před sebou, volí sílu potřebnou na sklonu a nechává výzbroj
ovládat šlapky jako pečlivý řidič (pokročilý model: na rovině rozjíždí na stupních 1–3, brzdí po stupních, do zastávky
jednou křivkou a bez návratu na jízdní šlapku, pokud před ním nestojí tramvaj, ve stání zabrzdí zajišťovací brzdou, stupně
1–4 jen do 2,5 s po jízdě), obsluhuje dveře, odjíždí včas, zvoní, pískuje na kluzké koleji a pod kontakty odebírá proud
pro odbočení (přepínačem výhybek, když jede dost pomalu, jinak krátkým impulsem jízdní šlapky) nebo jede bez proudu (rovně),
dává směrovky před odbočením na křižovatce a v zastávkách, kde cestující přecházejí jízdní pruh.
Klávesou **V** přepnete na pohled zvenku. Řízení převezme
kterákoli klávesa kontroléru nebo dveří (W/S/mezerník/N/D/R, 0–5), v ovládání zvoleném v menu; O je předá zpět
autopilotu.

## Jazyk

Rozhraní i tato nápověda jsou česky nebo anglicky (Jazyk nahoře v menu; prohlížeč si volbu pamatuje).

## Vlastní model do ulice

Kreslíte pro hru lampu, návěstidlo nebo stožár? Prohlédněte si je sami v prohlížeči modelů na
[sim.8b.cz/viewer](https://sim.8b.cz/viewer/). Vede na něj i odkaz v menu na kartě Vozidla a doplňky, v části Přihlásit
balíček do projektu (na vlastním počítači `http://localhost:8742/asset-viewer.html`). Město se při tom nenačítá.

- **Soubor:** přetáhněte na stránku `.glb`, nebo `.gltf` i s jeho soubory, případně ho vyberte z disku. Zůstane ve
  vašem prohlížeči, nic se neodesílá.
- **Srovnání:** model stojí na ulici vedle našeho, který vyberete ze seznamu (lampy, návěstidla a semafory, podpěry
  trolejového vedení), ve stejném měřítku, s latí 1,8 m a na přání i s vozem T3. Posuvník mění denní dobu ve světle
  hry; po setmění svítí pouliční lampy. Návěstidlo tu stojí tak, jak ho hra kreslí, tedy jednodušší a většinou větší;
  volbou **Velikost** ho přepnete na skutečnou velikost.
- **Ke kontrole:** stránka napíše, co na modelu nesedí: počátek mimo patu, model ležící na boku, jiné jednotky než
  metry, komprese, kterou hra nečte. Vedle toho ukáže trojúhelníky, vykreslovací volání, materiály, textury a rozměry.
- **Víc modelů v jednom souboru:** stránka je vypíše i s rozměry a počtem trojúhelníků. Vyberte jeden ze seznamu, nebo na
  něj klikněte v obrázku, a uvidíte ho samotný s jeho vlastními čísly. Adresa stránky ho pak pojmenuje, takže na něj
  můžete poslat odkaz; soubor si k němu každý otevře sám, neposílá se nikam. **Otevřít mobiliář ze hry** ukáže koše,
  stojan, sloupek a zábradlí, které hra staví do ulic.
- **Díly:** každý uzel a materiál jde skrýt nebo nechat svítit vlastní barvou. Poznáte tak, jestli jsou sklo a žárovka
  samostatné díly. **Uložit obrázek** uloží pohled, který můžete k modelu přiložit.
- **Shrnutí k předání:** nálezy i čísla stojí pod tabulkou ještě jednou jako prostý text. **Zkopírovat shrnutí** ho
  vloží do schránky, třeba pro AI pomocníka, se kterým model děláte.
- **Celá složka:** než modely pošlete, zkontrolujte celou složku najednou. Patří do ní modely, soubor `LICENSE.txt` s názvem
  licence (třeba CC BY 4.0), `CREDITS.txt` s řádkem „Autor: Vaše jméno“ a případně poznámky. Stránka řekne, co opravit a co
  stojí za pohled, stejnými slovy jako u jednoho modelu, a **Uložit zprávu** to uloží česky i anglicky. Nic ze složky
  se nespouští.

## Testování

Hra je v alfa verzi: celá jde projet, ale svět i jízda se teprve dodělávají. Nejvíc nám pomůže, jak na vás
působí řízení a provoz.

- **Na co se ptáme:** jak se ovládá kontrolér, rozjezd, výběh a brzdění; zastávky a jízdní řád; návěsti,
  výhybky a pravidla; které pojmy nezní jako u řidičů tramvají; co vás při jízdě vytrhne.
- **Jak psát:** ✉ Zpětná vazba (**F9**, na telefonu v Pultu, záložka Hra) zastaví hru a otevře poznámku. Přiloží místo, kde
  jste, stav tramvaje, verzi hry a případně obrázek obrazovky, takže stačí napsat, co vidíte a jak by to mělo
  být. Když se hra nespustí nebo grafika přestane pracovat, tlačítko „Poslat chybu autorům“ pošle, co se stalo.
- **Plynulost:** Test výkonu v menu nechá minutu jet autopilota a ukáže, jak hra stíhá; výsledek můžete poslat.
  Prosíme o něj aspoň jednou: je to vždy stejná jízda linky 17 centrem s podrobným modelem, takže jde porovnat mezi
  počítači (ve hře na lince změří tu linku). Po směně
  se hra zeptá, jestli poslat její souhrn výkonu. Když hra během jízdy škube nebo se zasekává, pozastavte ji (`Esc`)
  a stiskněte Hlášení o výkonu (nebo v menu Grafika): uvidíte, co se pošle, a můžete připsat, kde a při čem se to
  stalo; bez vašeho Odeslat neodejde nic. Nahrát 30 s tamtéž vás vrátí do jízdy a 30 s nahrává každý snímek; pak
  ukáže totéž hlášení se záznamem.
- **Zatím nehodnoťte:** terén a obrubníky, budovy a mobiliář (přijdou v dalších vrstvách světa), zjednodušená
  auta a chodce, syntetizovaný zvuk a výkon po stupních místo proudu přes zrychlovač.
- **Co se odesílá:** jen to, co odešlete vy: poznámka a k ní místo, nastavení a verze hry, prohlížeč, grafická
  karta, velikost obrazovky a chyby. Žádné jméno, účet ani adresa.

## Licence

Hra běží na [sim.8b.cz](https://sim.8b.cz/), její zdrojový kód je na [GitHubu](https://github.com/jnd-cz/prague-transport-sim).

Kód a vlastní modely projektu (vestavěná tramvaj, chodci): GNU AGPL v3 ([LICENSE](https://github.com/jnd-cz/prague-transport-sim/blob/main/LICENSE)). Kdo hru upraví a nabídne ji lidem přes síť, musí jim nabídnout i svůj zdrojový kód. Ostatní modely a textury: [ASSETS.md](https://github.com/jnd-cz/prague-transport-sim/blob/main/ASSETS.md) (podrobné modely T3 jsou CC BY-NC 4.0). Zdroje dat a jejich uvedení: [NOTICE.md](https://github.com/jnd-cz/prague-transport-sim/blob/main/NOTICE.md).

Data © přispěvatelé OpenStreetMap (ODbL); jízdní řád PID GTFS, data.pid.cz (CC BY 4.0);
terén ČÚZK DMR 5G (CC BY 4.0); 3D budovy, opěrné zdi a stromy: datový podklad © IPR Praha (CC BY 4.0).

U připravovaných modelů pražských přístřešků, laviček a košů uvádíme jako autory designu
**studio Olgoj Chorchoj, spolupráce Aleš Boem**. **Datový podklad © IPR Praha**.

<!-- /help -->
