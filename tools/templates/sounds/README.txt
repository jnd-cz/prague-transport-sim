ČESKY

Vlastní zvuky
- Soubory .wav nahraďte svými nahrávkami (44,1 nebo 48 kHz). Ticho před zvukem ořízněte.
- `events` říká, který soubor zazní při které události, `loops` co hraje pořád dokola. Celý seznam je v docs/vehicles.md.
- `refSpeed` je rychlost v m/s, při které byla smyčka nahraná. Jinou rychlostí ji hra hraje výš nebo níž.
- Každý soubor musí být ve `files`. Menší soubory Ogg a MP3 z nich udělá tools/sound_encode.py.

Potom
- V package.json změňte `id` (vaše jméno.název, malými písmeny), `names`, `description`, `licence` a při každé další
  verzi `version`. Do LICENSE.txt napište licenci, pod kterou soubory dáváte.
- Velikosti a otisky souborů nepište. Doplní je: python -P -E tools/pack_package.py SLOŽKA
  Vznikne .zip, který prošel kontrolou hry. Nainstalujete ho v menu na kartě Vozidla a doplňky.
- Nástroje a docs/ jsou v repozitáři hry: https://github.com/jnd-cz/prague-transport-sim


ENGLISH

Your own sounds
- Replace the .wav files with your recordings (44.1 or 48 kHz). Trim the silence before the sound.
- `events` says which file is heard at which event, `loops` what plays round and round. docs/vehicles.md lists them all.
- `refSpeed` is the speed in m/s at which the loop was recorded. At another speed the game plays it higher or lower.
- Every file has to be in `files`. tools/sound_encode.py makes smaller Ogg and MP3 files of them.

Then
- In package.json change `id` (your name.its name, in lower case), `names`, `description`, `licence`, and `version` each
  time you publish again. Write the licence you give the files under into LICENSE.txt.
- Do not write the files' sizes and hashes. This does: python -P -E tools/pack_package.py FOLDER
  It makes a .zip that has passed the game's own check. Install it on the menu's Vehicles and add-ons tab.
- The tools and docs/ are in the game's repository: https://github.com/jnd-cz/prague-transport-sim
