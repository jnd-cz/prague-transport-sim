ČESKY

Vlastní nátěr
- body.png nahraďte svým obrázkem (PNG, JPEG nebo WebP, strany mocniny dvou). U podrobné T3 běží jeho šířka podél vozu,
  výška nehraje roli. Evidenční číslo kreslí hra přes nátěr: místo pod ním nechte jednobarevné.
- `colours.band` je barva pásu, `numbers.colour` barva evidenčních čísel, `share` podíl cizích tramvají v tomto nátěru.
- Jiné vozidlo napište do `requires`; sloty, které má, jsou v jeho assets/<id>/vehicle.json.

Potom
- V package.json změňte `id` (vaše jméno.název, malými písmeny), `names`, `description`, `licence` a při každé další
  verzi `version`. Do LICENSE.txt napište licenci, pod kterou soubory dáváte.
- Velikosti a otisky souborů nepište. Doplní je: python -P -E tools/pack_package.py SLOŽKA
  Vznikne .zip, který prošel kontrolou hry. Nainstalujete ho v menu na kartě Vozidla a doplňky.
- Nástroje a docs/ jsou v repozitáři hry: https://github.com/jnd-cz/prague-transport-sim


ENGLISH

Your own livery
- Replace body.png with your picture (PNG, JPEG or WebP, its sides powers of two). On the detailed T3 its width runs
  along the car and its height does not matter. The game draws the fleet number over it: keep that place plain.
- `colours.band` is the band's colour, `numbers.colour` the fleet numbers', `share` the part of the other trams that wear it.
- For another vehicle change `requires`; the slots it has are in its assets/<id>/vehicle.json.

Then
- In package.json change `id` (your name.its name, in lower case), `names`, `description`, `licence`, and `version` each
  time you publish again. Write the licence you give the files under into LICENSE.txt.
- Do not write the files' sizes and hashes. This does: python -P -E tools/pack_package.py FOLDER
  It makes a .zip that has passed the game's own check. Install it on the menu's Vehicles and add-ons tab.
- The tools and docs/ are in the game's repository: https://github.com/jnd-cz/prague-transport-sim
