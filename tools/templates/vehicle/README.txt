ČESKY

Vlastní model
- tram.glb nahraďte svým modelem (.glb, nebo .gltf s jeho soubory). Metry, osa Y nahoru, počátek v rovině kolejnic
  uprostřed mezi podvozky, čelo na +Z (nebo napište do `forward`, kam míří: +X, -X, -Z). Kola stojí na y = 0.
- Jeden vůz má nejvýš 100 000 trojúhelníků a 100 vykreslovacích volání.
- `fleet` jsou evidenční čísla vašich vozů. Model s pohyblivými díly potřebuje ještě soubor rig.json.

Potom
- V package.json změňte `id` (vaše jméno.název, malými písmeny), `names`, `description`, `licence` a při každé další
  verzi `version`. Do LICENSE.txt napište licenci, pod kterou soubory dáváte.
- Velikosti a otisky souborů nepište. Doplní je: python -P -E tools/pack_package.py SLOŽKA
  Vznikne .zip, který prošel kontrolou hry. Nainstalujete ho v menu na kartě Vozidla a doplňky.
- Nástroje a docs/ jsou v repozitáři hry: https://github.com/jnd-cz/prague-transport-sim


ENGLISH

Your own model
- Replace tram.glb with your model (.glb, or a .gltf with its files). Metres, Y up, the origin on the rail plane midway
  between the bogies, the front at +Z (or say in `forward` where it points: +X, -X, -Z). The wheels stand on y = 0.
- One car has at most 100,000 triangles and 100 draw calls.
- `fleet` holds your cars' fleet numbers. A model with moving parts also needs a rig.json.

Then
- In package.json change `id` (your name.its name, in lower case), `names`, `description`, `licence`, and `version` each
  time you publish again. Write the licence you give the files under into LICENSE.txt.
- Do not write the files' sizes and hashes. This does: python -P -E tools/pack_package.py FOLDER
  It makes a .zip that has passed the game's own check. Install it on the menu's Vehicles and add-ons tab.
- The tools and docs/ are in the game's repository: https://github.com/jnd-cz/prague-transport-sim
