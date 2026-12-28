ČESKY

Vlastní vozový park
- `types` jsou čísla vozů podle typu: `ranges` od–do, `except` díry v nich, nebo `list` jednotlivě.
- `sets` jsou dvojice, které jezdí spolu. Čísla, která v nich nejsou, si hra spojí sama.
- `liveries` může dát číslu nátěr: { "9105": "author.t3-livery" }.
- Jiné vozidlo napište do `requires`; typy, které má, jsou v jeho assets/<id>/vehicle.json.

Potom
- V package.json změňte `id` (vaše jméno.název, malými písmeny), `names`, `description`, `licence` a při každé další
  verzi `version`. Do LICENSE.txt napište licenci, pod kterou soubory dáváte.
- Velikosti a otisky souborů nepište. Doplní je: python -P -E tools/pack_package.py SLOŽKA
  Vznikne .zip, který prošel kontrolou hry. Nainstalujete ho v menu na kartě Vozidla a doplňky.
- Nástroje a docs/ jsou v repozitáři hry: https://github.com/jnd-cz/prague-transport-sim


ENGLISH

Your own fleet
- `types` holds the cars' numbers by type: `ranges` from and to, `except` the holes in them, or a `list` one by one.
- `sets` are the pairs that run together. The game pairs the numbers that are in none.
- `liveries` can give a number its livery: { "9105": "author.t3-livery" }.
- For another vehicle change `requires`; the types it has are in its assets/<id>/vehicle.json.

Then
- In package.json change `id` (your name.its name, in lower case), `names`, `description`, `licence`, and `version` each
  time you publish again. Write the licence you give the files under into LICENSE.txt.
- Do not write the files' sizes and hashes. This does: python -P -E tools/pack_package.py FOLDER
  It makes a .zip that has passed the game's own check. Install it on the menu's Vehicles and add-ons tab.
- The tools and docs/ are in the game's repository: https://github.com/jnd-cz/prague-transport-sim
