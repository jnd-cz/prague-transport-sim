// SPDX-License-Identifier: AGPL-3.0-or-later
// The asset viewer's words in English and Czech (#726, src/assetViewer.js), apart from the game's own (src/i18n.js), which a
// player loads. The language is the game's: the same setting, kept in the browser.
import { getLang } from './i18n.js';

const WORDS = {
  en: {
    title: 'Asset viewer', lead: 'Your model beside the game\'s own, at one scale.',
    summary: 'Summary to hand on', summaryHelp: 'Copy the text below to your AI assistant or into a message: it says what to fix and how the model stands beside ours.',
    copy: 'Copy the summary', copied: 'Copied.', copyFailed: 'Copying failed: select the text and copy it by hand.',
    's.head': 'Prague tram simulator, asset viewer: report on {file} ({size})', 's.beside': 'Compared with the game\'s own model: {ours}', 's.fix': 'To fix:', 's.numbers': 'Numbers (the game\'s own model → yours):',
    's.expects': 'What the game expects of a model: glTF 2.0 (.glb) in metres, Y up, the origin at the foot where the model stands on the ground (a part that hangs on a mast has it where it is fixed), no Draco, meshopt or KTX2 compression, glass by plain transparency (alpha blend) and not by transmission, no lights in the file, one scene. Every material is drawn by itself: few materials help more than few triangles.',
    pick: 'Choose a file…', drop: 'or drop a .glb here; a .gltf together with its files. It stays in this browser, nothing is sent.', dropNow: 'Drop the model here',
    loading: 'Reading {file}…', none: 'No model yet.', noGl: 'This browser gives the page no WebGL: nothing can be drawn.', language: 'Česky',
    ours: 'Ours (left)', yours: 'Yours (right)', beside: 'Beside it', shows: 'Shows', 'kind.lamp': 'Street lamps', 'kind.signal': 'Signals', 'kind.support': 'Overhead line supports',
    tram: 'T3 beside it', turn: 'Turn yours by 90°', reset: 'Whole view', save: 'Save picture', time: 'Time of day',
    light: '{clock}, sun {height}°, street lamps {lamps}', on: 'on', off: 'off',
    help: 'Drag: turn. Wheel or two fingers: closer. Right button, or Shift and drag: move. The staff is 1.8 m in bands of 0.5 m, the paving in squares of 1 m. The light is of 21 March.',
    report: 'Numbers', warnings: 'To check', fine: 'Nothing odd found.', parts: 'Parts', nodes: 'Nodes', materials: 'Materials', shown: 'Shown', lit: 'Lit',
    partsHelp: 'Untick Shown to hide a part. Untick Lit to draw it in its own colour whatever the light, as the game draws a burning lamp: a lens or a bulb that is a part of its own can then shine alone.',
    'r.file': 'File', 'r.triangles': 'Triangles', 'r.vertices': 'Vertices', 'r.calls': 'Draw calls', 'r.materials': 'Materials', 'r.textures': 'Textures',
    'r.size': 'Width × height × depth', 'r.y': 'Lowest, highest point', 'r.unread': 'not read', noName: '(no name, {n})', noMaterial: '(no material)',
    'w.packed': 'The file is compressed with {what}. Neither this page nor the game has a loader for it: export it without compression.',
    'w.packedCopy': 'The {what} copy in the file is not read. Its uncompressed copy is shown.',
    'w.missing': 'The .gltf needs files that did not come with it: {files}. Choose or drop them all together, or export one .glb.',
    'w.notGltf': 'This is not a glTF file: it has neither a .glb header nor readable JSON.',
    'w.old': 'This is glTF version 1. The game reads version 2: export it again.',
    'w.cut': 'The file ends too early: its copy or download was cut short.',
    'w.broken': 'The file could not be read: {why}',
    'w.noModel': 'There is no .glb or .gltf among the files.',
    'w.empty': 'The file has no mesh to draw.',
    'w.large': 'It is {m} m at its largest, far from the size of a street object in metres.',
    'w.largeUnits': 'It is {m} m at its largest, far from the size of a street object in metres. Divided by {by} it would be {then} m: was it exported in {unit}?',
    'w.small': 'It is only {m} m at its largest, far from the size of a street object in metres.',
    'w.smallUnits': 'It is only {m} m at its largest, far from the size of a street object in metres. Multiplied by {by} it would be {then} m: was the scale applied twice?',
    'w.lying': 'It seems to lie on its side: {long} m along {axis} and only {high} m high. In glTF Y points up, and a file exported with Z up lies like this. (An arm or a rail that is meant to lie is fine.)',
    'w.sunk': 'The origin is not at the foot: {m} m of the model is under the street. Put the origin where the model stands on the ground. (A part that hangs on a mast has it where it is fixed.)',
    'w.floating': 'The origin is not at the foot: the model hangs {m} m over the street. Put the origin where the model stands on the ground. (A part that hangs on a mast has it where it is fixed.)',
    'w.aside': 'The origin is not at the foot: the foot stands {m} m to the side of it. The game puts the origin at the place on the map.',
    'w.pictureMissing': 'Textures that did not come with the file: {files}.',
    'w.pictureBroken': 'Textures that could not be read: {files}.',
    'w.scenes': 'Scenes in the file: {n}. Only the default one is shown, as in the game.',
    'w.transmission': 'Materials that let light through by transmission: {what}. With one in sight three.js draws the whole street a second time. Use plain transparency (alpha blend) for glass.',
    'w.lights': 'Lights in the file: {n}. They are off here: the game lights the street by itself.',
    'w.unknown': 'The file requires {what}, which is not supported: what it describes is missing here.',
    'unit.cm': 'centimetres', 'unit.mm': 'millimetres', 'unit.in': 'inches', 'unit.ft': 'feet',
    'lamp.crook': 'swan-neck lamp on its own column', 'lamp.level': 'lamp with a level arm', 'lamp.lantern': 'historic lantern on a stepped mast', 'lamp.park': 'park and platform lamp',
    'lamp.head': 'one luminaire on an overhead mast', 'lamp.twin': 'two luminaires on an overhead mast', 'lamp.quad': 'four luminaires on an overhead mast', 'lamp.lantern-head': 'the lantern on an overhead mast', 'lamp.span': 'luminaire on a wire across the street',
    'signal.tram-new': 'tram signal, black board with a white band, call signal under it', 'signal.tram-old': 'tram signal, white board with cut corners', 'signal.distant': 'distant signal with its P plate',
    'signal.car': 'car signal 3 × 200 mm on its post', 'signal.car-arrow': 'car signal with a green arrow and an amber walker', 'signal.car-arm': 'arm mast: 300 mm over the carriageway, 200 mm on the mast',
    'signal.shared': 'arm mast shared with the tram signal', 'signal.walk': 'walkers\' signal with its push button', 'signal.cycle': 'cyclists\' signal 3 × 100 mm',
    'support.three-step': 'three-step mast C', 'support.three-step-light': 'lighter three-step mast B', 'support.two-step': 'two-step mast D', 'support.octagon': 'octagonal mast', 'support.heb': 'mast of a rolled section, HEB 320',
    'support.arm': 'mast with a bracket arm over one track', 'support.gate:arch': 'arch of the Barrandov line', 'support.gate:twin': 'twin arch of the Barrandov line', 'support.gate:portal': 'portal of the bridge below Krejcárek',
    'support.rosette': 'wall rosette, on a piece of wall 1.5 m up',
    'a.red': 'red', 'a.redamber': 'red and amber', 'a.amber': 'amber', 'a.green': 'green', 'a.dark': 'dark', 'a.stop': 'stop', 'a.straight': 'straight on', 'a.left': 'left', 'a.right': 'right', 'a.call': 'call signal lit', 'a.arrow': 'arrow', 'a.walker': 'walker',
  },
  cs: {
    title: 'Prohlížeč modelů', lead: 'Váš model vedle modelu ze hry, ve stejném měřítku.',
    summary: 'Shrnutí k předání', summaryHelp: 'Text níže zkopírujte svému AI pomocníkovi nebo do zprávy: říká, co opravit a jak si model stojí vedle našeho.',
    copy: 'Zkopírovat shrnutí', copied: 'Zkopírováno.', copyFailed: 'Zkopírovat se nepodařilo: označte text a zkopírujte ho ručně.',
    's.head': 'Simulátor pražských tramvají, prohlížeč modelů: zpráva o souboru {file} ({size})', 's.beside': 'Porovnáno s modelem ze hry: {ours}', 's.fix': 'Opravit:', 's.numbers': 'Čísla (model ze hry → váš):',
    's.expects': 'Co hra od modelu čeká: glTF 2.0 (.glb) v metrech, osa Y nahoru, počátek v patě, kde model stojí na zemi (díl zavěšený na stožáru ho má v místě uchycení), bez komprese Draco, meshopt a KTX2, sklo obyčejnou průhledností (alpha blend), ne přes transmission, žádná světla v souboru, jedna scéna. Každý materiál se kreslí zvlášť: málo materiálů pomůže víc než málo trojúhelníků.',
    pick: 'Vybrat soubor…', drop: 'nebo sem přetáhněte .glb; .gltf i s jeho soubory. Zůstane v tomto prohlížeči, nic se neodesílá.', dropNow: 'Pusťte model sem',
    loading: 'Čte se {file}…', none: 'Zatím žádný model.', noGl: 'Prohlížeč stránce neposkytl WebGL: nejde nic vykreslit.', language: 'English',
    ours: 'Náš (vlevo)', yours: 'Váš (vpravo)', beside: 'Vedle něj', shows: 'Svítí', 'kind.lamp': 'Pouliční lampy', 'kind.signal': 'Návěstidla a semafory', 'kind.support': 'Podpěry trolejového vedení',
    tram: 'Vedle i T3', turn: 'Otočit váš o 90°', reset: 'Celý pohled', save: 'Uložit obrázek', time: 'Denní doba',
    light: '{clock}, slunce {height}°, pouliční lampy {lamps}', on: 'svítí', off: 'nesvítí',
    help: 'Tažení: otáčení. Kolečko nebo dva prsty: přiblížení. Pravé tlačítko nebo Shift a tažení: posun. Lať má 1,8 m v pruzích po 0,5 m, dlažba čtverce po 1 m. Světlo je z 21. března.',
    report: 'Čísla', warnings: 'Ke kontrole', fine: 'Nic zvláštního jsme nenašli.', parts: 'Díly', nodes: 'Uzly', materials: 'Materiály', shown: 'Vidět', lit: 'Osvětlit',
    partsHelp: 'Bez zaškrtnutí Vidět se díl skryje. Bez zaškrtnutí Osvětlit se kreslí vlastní barvou při každém světle, jako ve hře rozsvícená lampa: sklo nebo žárovka, které jsou samostatným dílem, pak můžou svítit samy.',
    'r.file': 'Soubor', 'r.triangles': 'Trojúhelníky', 'r.vertices': 'Vrcholy', 'r.calls': 'Vykreslovací volání', 'r.materials': 'Materiály', 'r.textures': 'Textury',
    'r.size': 'Šířka × výška × hloubka', 'r.y': 'Nejnižší, nejvyšší bod', 'r.unread': 'nepřečteno', noName: '(beze jména, {n})', noMaterial: '(bez materiálu)',
    'w.packed': 'Soubor je komprimovaný ({what}). Tato stránka ani hra ho neumí načíst: vyexportujte ho bez komprese.',
    'w.packedCopy': 'Kopie v kompresi {what} se nečte. Zobrazuje se nekomprimovaná kopie ze souboru.',
    'w.missing': 'K souboru .gltf chybí další soubory: {files}. Vyberte nebo přetáhněte je všechny najednou, nebo vyexportujte jeden .glb.',
    'w.notGltf': 'Tohle není soubor glTF: nemá hlavičku .glb ani čitelný JSON.',
    'w.old': 'Soubor je ve verzi 1 formátu glTF. Hra čte verzi 2: vyexportujte ho znovu.',
    'w.cut': 'Soubor končí předčasně: kopírování nebo stahování se nedokončilo.',
    'w.broken': 'Soubor se nepodařilo přečíst: {why}',
    'w.noModel': 'Mezi soubory není žádný .glb ani .gltf.',
    'w.empty': 'V souboru není žádná síť k vykreslení.',
    'w.large': 'Největší rozměr je {m} m, daleko od velikosti pouličního předmětu v metrech.',
    'w.largeUnits': 'Největší rozměr je {m} m, daleko od velikosti pouličního předmětu v metrech. Po vydělení {by} by to bylo {then} m: nebyl export v jednotkách {unit}?',
    'w.small': 'Největší rozměr je jen {m} m, daleko od velikosti pouličního předmětu v metrech.',
    'w.smallUnits': 'Největší rozměr je jen {m} m, daleko od velikosti pouličního předmětu v metrech. Po vynásobení {by} by to bylo {then} m: nepoužilo se měřítko dvakrát?',
    'w.lying': 'Model nejspíš leží na boku: podél osy {axis} má {long} m a na výšku jen {high} m. V glTF míří nahoru osa Y a soubor vyexportovaný s osou Z nahoru leží právě takhle. (U výložníku nebo zábradlí, které ležet mají, je to v pořádku.)',
    'w.sunk': 'Počátek není v patě: {m} m modelu je pod ulicí. Dejte počátek tam, kde model stojí na zemi. (Díl zavěšený na stožáru ho má v místě uchycení.)',
    'w.floating': 'Počátek není v patě: model visí {m} m nad ulicí. Dejte počátek tam, kde model stojí na zemi. (Díl zavěšený na stožáru ho má v místě uchycení.)',
    'w.aside': 'Počátek není v patě: pata stojí {m} m stranou od něj. Hra klade počátek na místo v mapě.',
    'w.pictureMissing': 'Textury, které k souboru chybí: {files}.',
    'w.pictureBroken': 'Textury, které se nepodařilo přečíst: {files}.',
    'w.scenes': 'Scény v souboru: {n}. Zobrazuje se jen výchozí, stejně jako ve hře.',
    'w.transmission': 'Materiály, které propouštějí světlo přes transmission: {what}. Dokud je takový v záběru, kreslí three.js celou ulici ještě jednou. Pro sklo použijte obyčejnou průhlednost (alpha blend).',
    'w.lights': 'Světla v souboru: {n}. Tady jsou vypnutá: ulici osvětluje hra sama.',
    'w.unknown': 'Soubor vyžaduje {what}, což neumíme: co popisuje, tu chybí.',
    'unit.cm': 'cm', 'unit.mm': 'mm', 'unit.in': 'palce', 'unit.ft': 'stopy',
    'lamp.crook': 'lampa s labutím krkem na vlastním sloupu', 'lamp.level': 'lampa s vodorovným výložníkem', 'lamp.lantern': 'historická lucerna na odstupňovaném stožáru', 'lamp.park': 'parková a nástupištní lampa',
    'lamp.head': 'jedno svítidlo na trakčním stožáru', 'lamp.twin': 'dvě svítidla na trakčním stožáru', 'lamp.quad': 'čtyři svítidla na trakčním stožáru', 'lamp.lantern-head': 'lucerna na trakčním stožáru', 'lamp.span': 'svítidlo na laně přes ulici',
    'signal.tram-new': 'tramvajové návěstidlo na černé desce, pod ním výzvové', 'signal.tram-old': 'tramvajové návěstidlo na bílé desce se zkosenými rohy', 'signal.distant': 'předvěst se štítkem P',
    'signal.car': 'semafor pro auta 3 × 200 mm na sloupku', 'signal.car-arrow': 'semafor pro auta se zelenou šipkou a žlutým chodcem', 'signal.car-arm': 'stožár s výložníkem: 300 mm nad vozovkou, 200 mm dole',
    'signal.shared': 'stožár s výložníkem a tramvajovým návěstidlem', 'signal.walk': 'semafor pro chodce s tlačítkem', 'signal.cycle': 'semafor pro cyklisty 3 × 100 mm',
    'support.three-step': 'třístupňový stožár C', 'support.three-step-light': 'lehčí třístupňový stožár B', 'support.two-step': 'dvoustupňový stožár D', 'support.octagon': 'osmihranný stožár', 'support.heb': 'stožár z válcovaného profilu HEB 320',
    'support.arm': 'stožár s výložníkem nad jednou kolejí', 'support.gate:arch': 'oblouk barrandovské trati', 'support.gate:twin': 'dvojitý oblouk barrandovské trati', 'support.gate:portal': 'portál mostu pod Krejcárkem',
    'support.rosette': 'nástěnná růžice, na kusu zdi ve výšce 1,5 m',
    'a.red': 'červená', 'a.redamber': 'červená a žlutá', 'a.amber': 'žlutá', 'a.green': 'zelená', 'a.dark': 'nic', 'a.stop': 'stůj', 'a.straight': 'rovně', 'a.left': 'vlevo', 'a.right': 'vpravo', 'a.call': 'výzva svítí', 'a.arrow': 'šipka', 'a.walker': 'chodec',
  },
};
export const LANGS = WORDS; // (tools/test_asset_viewer.py: the same words in both)

// the words for `key`, {placeholders} filled; a key without words (a new type of ours) stands for itself
export function say(key, facts = {}) {
  const s = WORDS[getLang()]?.[key] ?? WORDS.en[key] ?? key.replace(/^(lamp|signal|support)\./, '');
  return s.replace(/\{(\w+)\}/g, (_, k) => facts[k] ?? '');
}
export const number = (v, digits = 0) => v.toLocaleString(getLang(), { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const metres = (v) => { const a = Math.abs(v); return number(v, a >= 100 ? 0 : a >= 0.1 || a < 0.0005 ? 2 : 3); };

// a finding of src/assetReport.js as a sentence
export function sentence({ code, unit, ...facts }) {
  const shown = Object.fromEntries(Object.entries(facts).map(([k, v]) => [k, Array.isArray(v) ? v.join(', ') : typeof v !== 'number' ? v : Number.isInteger(v) && k !== 'm' ? number(v) : k === 'by' ? number(v, 2) : metres(v)]));
  return say(`w.${code}`, { ...shown, unit: unit && say(`unit.${unit}`) });
}
