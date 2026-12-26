<?php
// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable pack on the host (#1210, docs/decisions/2026-12-10-timetable-pack.md): a GTFS feed as the network and
// timetable files of integer columns, written as tools/timetable_pack.py (the reference) writes them, to the byte;
// tools/test_timetable_php.py holds the two together. tools/timetable.php runs it after each night's download.
//
//   php timetable_pack.php pack FEED.zip --out DIR [--first YYYY-MM-DD] [--days N] [--layout ORDER.json ...]
//       [--into OLD_TIMETABLE.ttp --today YYYY-MM-DD] [--created ISO] [--data DIR] [--no-runs]
//
// It holds little in memory, as a web host's PHP may have little: a trip's stop times as one packed string, a shape cut
// into its segments as it is read (shapes.txt is grouped by shape), sequences and profiles by their content.

if (PHP_SAPI !== 'cli' && realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === realpath(__FILE__)) {
  http_response_code(404);  // (over HTTP it is timetable.php's, with its key)
  exit;
}
require_once __DIR__ . '/timetable.php';  // (zip_entries, each_row, col, fail)

const TTP_MAGIC = 'TTPK';
const TTP_VERSION = 1;
const TTP_NETWORK = 1;
const TTP_TIMETABLE = 2;
const TTP_LATTICE = 100000;
const TTP_KEEP_DAYS = 31;
const TTP_MAX_DAYS = 62;  // (a day mask is a PHP integer)
const TTP_COLUMNS = [
  TTP_NETWORK => [
    'agencies' => [['id', 's'], ['name', 's'], ['url', 's'], ['timezone', 's']],
    'routes' => [['id', 's'], ['agency', 'o'], ['short', 's'], ['long', 's'], ['mode', 'uv'], ['color', 'uv'],
      ['textColor', 'uv'], ['flags', 'uv'], ['url', 's']],
    'stops' => [['id', 's'], ['name', 's'], ['lat', 'd1'], ['lon', 'd1'], ['parent', 'o'], ['kind', 'uv'],
      ['platform', 's'], ['zone', 's'], ['aswNode', 'o'], ['aswStop', 'o']],
    'segments' => [['points', 'uv'], ['lat', 'd2'], ['lon', 'd2']],
    'shapes' => [['id', 's'], ['segments', 'uv'], ['segment', 'd1']],
  ],
  TTP_TIMETABLE => [
    'calendars' => [['masks', 'bytes']],
    'sequences' => [['route', 'uv'], ['shape', 'o'], ['stops', 'uv'], ['stop', 'd1'], ['flags', 'uv'],
      ['headsign', 's'], ['icons', 's'], ['bikes', 'uv'], ['dist', 'd1']],
    'profiles' => [['sequence', 'uv'], ['run', 'sv'], ['dwell', 'sv']],
    'trips' => [['profile', 'd1'], ['start', 'd1'], ['calendar', 'uv'], ['headsign', 's'], ['block', 's'],
      ['flags', 'uv'], ['icons', 's'], ['idKind', 'uv'], ['idLine', 'uv'], ['idNumber', 'uv'], ['idDate', 'uv'],
      ['idText', 's']],
    'runs' => [['calendar', 'uv'], ['runs', 'uv'], ['mode', 'uv'], ['group', 's'], ['number', 'uv'], ['depot', 's'],
      ['digit', 'uv'], ['night', 'uv'], ['order', 's'], ['stitches', 'uv'], ['evidence', 's'], ['stretches', 'uv'],
      ['stretchTrips', 'uv'], ['stretchDepot', 's'], ['stretchDepotIn', 's'], ['stretchDigit', 'uv'], ['trip', 'd1']],
  ],
];
define('TTP_KX', 6371008.8 * cos(50.08 * M_PI / 180) * M_PI / 180);  // (m per degree east at Prague, src/gtfsRuns.js)
define('TTP_KY', 6371008.8 * M_PI / 180);
const TTP_GATE = 750;        // m: tools/vehicle_runs.py's rules and numbers (src/gtfsRuns.js the same)
const TTP_RADIUS = 400;
const TTP_GAP = 3600;
const TTP_USUAL = 2700;      // s: the longest layover a stitch takes first (#1299)
const TTP_MIN_LAYOVER = 180;
const TTP_HELD = [4, 5];     // an order is borrowed from this share of the day's trips on (#1299)
const TTP_WEEKDAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];

// ------------------------------------------------------------------ varints and columns
function ttp_uv(&$b, $v) {
  if ($v < 0) fail("uv of $v");
  while (true) {
    $x = $v & 0x7F;
    $v >>= 7;
    if ($v) $b .= chr($x | 0x80);
    else { $b .= chr($x); return; }
  }
}

function ttp_zz($v) {
  return $v >= 0 ? $v << 1 : ((-$v) << 1) - 1;
}

class TtpWriter {
  public $b = '';
  private $spec, $k = 0, $strings;
  function __construct($spec, $strings) { $this->spec = $spec; $this->strings = $strings; }
  function col($name, $values) {
    [$want, $enc] = $this->spec[$this->k];
    if ($name !== $want) fail("column $name where $want goes");
    $this->k++;
    ttp_uv($this->b, count($values));
    if ($enc === 'bytes') {
      foreach ($values as $v) { ttp_uv($this->b, strlen($v)); $this->b .= $v; }
      return;
    }
    $prev = $dprev = 0;
    foreach ($values as $v) {
      switch ($enc) {
        case 's':
          if (!isset($this->strings[$v])) fail("string not in the table: $v");
          ttp_uv($this->b, $this->strings[$v]);
          break;
        case 'uv': ttp_uv($this->b, $v); break;
        case 'o': ttp_uv($this->b, $v === null ? 0 : $v + 1); break;
        case 'sv': ttp_uv($this->b, ttp_zz($v)); break;
        case 'd1': ttp_uv($this->b, ttp_zz($v - $prev)); $prev = $v; break;
        case 'd2': $d = $v - $prev; ttp_uv($this->b, ttp_zz($d - $dprev)); $prev = $v; $dprev = $d; break;
        default: fail("encoding $enc");
      }
    }
  }
  function done() {
    if ($this->k !== count($this->spec)) fail('columns missing');
    return $this->b;
  }
}

// the file's strings, sorted by their bytes: [the section, string => index]
function ttp_strings($list) {
  $set = [];
  foreach ($list as $s) $set[(string)$s] = true;
  $ordered = array_map('strval', array_keys($set));
  sort($ordered, SORT_STRING);
  $b = '';
  ttp_uv($b, count($ordered));
  foreach ($ordered as $s) { ttp_uv($b, strlen($s)); $b .= $s; }
  return [$b, array_flip($ordered)];
}

function ttp_deflate($raw) {
  $z = deflate_init(ZLIB_ENCODING_RAW, ['level' => 9, 'memory' => 8, 'window' => 15, 'strategy' => ZLIB_DEFAULT_STRATEGY]);
  return deflate_add($z, $raw, ZLIB_FINISH);
}

// the container: sections [[name, raw]] in order, each deflated unless that is no smaller
function ttp_file($kind, $sections) {
  $head = TTP_MAGIC . pack('vv', TTP_VERSION, $kind);
  ttp_uv($head, count($sections));
  $bodies = '';
  foreach ($sections as [$name, $raw]) {
    $z = ttp_deflate($raw);
    [$comp, $body] = strlen($z) < strlen($raw) ? [1, $z] : [0, $raw];
    ttp_uv($head, strlen($name));
    $head .= $name . chr($comp);
    ttp_uv($head, strlen($raw));
    ttp_uv($head, strlen($body));
    $head .= pack('V', hexdec(hash('crc32b', $raw)));
    $bodies .= $body;
  }
  return $head . $bodies;
}

// the name's crc: of the sections' raw bytes in order
function ttp_crc($sections) {
  $h = hash_init('crc32b');
  foreach ($sections as [, $raw]) hash_update($h, $raw);
  return hash_final($h);
}

// JSON as the reference writes it: keys sorted, no spaces, unicode and slashes as they are
function ttp_json($v) {
  return json_encode(ttp_sorted($v), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
}

function ttp_sorted($v) {
  if (!is_array($v)) return $v;
  if (array_is_list($v)) return array_map('ttp_sorted', $v);
  $out = [];
  foreach ($v as $k => $x) $out[(string)$k] = ttp_sorted($x);
  ksort($out, SORT_STRING);
  return (object)$out;
}

// ------------------------------------------------------------------ the feed's text, as the reference reads it
function ttp_fixed($text, $digits) {
  $text = trim((string)($text ?? '0'));
  if ($text === '') $text = '0';
  $neg = $text[0] === '-';
  $t = ltrim($text, '+-');
  $p = strpos($t, '.');
  [$a, $b] = $p === false ? [$t, ''] : [substr($t, 0, $p), substr($t, $p + 1)];
  $v = (int)($a === '' ? '0' : $a) * (10 ** $digits) + (int)(substr($b . str_repeat('0', $digits), 0, $digits) ?: '0');
  return $neg ? -$v : $v;
}

function ttp_round_div($v, $q) {
  return $v >= 0 ? intdiv($v + intdiv($q, 2), $q) : -intdiv(-$v + intdiv($q, 2), $q);
}

function ttp_lattice($text) {
  return ttp_round_div(ttp_fixed($text, 7), 100);
}

function ttp_int($v, $default = 0) {
  $v = trim((string)($v ?? ''));
  return preg_match('/^[+-]?\d+$/', $v) ? (int)$v : $default;
}

function ttp_color($v) {
  return ($v !== null && $v !== '' && ctype_xdigit($v)) ? hexdec($v) : 0;
}

function ttp_secs($hms) {
  [$h, $m, $s] = explode(':', $hms);
  return (int)$h * 3600 + (int)$m * 60 + (int)$s;
}

function ttp_date($ymd) {
  return DateTime::createFromFormat('!Ymd', $ymd, new DateTimeZone('UTC'));
}

// the services' day masks over the window (days from $first, a DateTime)
function ttp_masks($entries, $first, $days) {
  $ymd = [];
  $wd = [];
  for ($i = 0; $i < $days; $i++) {
    $d = (clone $first)->modify("+$i day");
    $ymd[$i] = $d->format('Ymd');
    $wd[$i] = TTP_WEEKDAYS[(int)$d->format('N') - 1];
  }
  $at = array_flip($ymd);
  $mask = [];
  each_row($entries, 'calendar.txt', function ($r, $c) use (&$mask, $ymd, $wd, $days) {
    $s = col($r, $c, 'service_id');
    for ($i = 0; $i < $days; $i++) {
      if (col($r, $c, 'start_date') <= $ymd[$i] && $ymd[$i] <= col($r, $c, 'end_date') && col($r, $c, $wd[$i]) === '1') {
        $mask[$s] = ($mask[$s] ?? 0) | (1 << $i);
      }
    }
  });
  each_row($entries, 'calendar_dates.txt', function ($r, $c) use (&$mask, $at) {
    $i = $at[col($r, $c, 'date')] ?? null;
    if ($i === null) return;
    $s = col($r, $c, 'service_id');
    if (col($r, $c, 'exception_type') === '1') $mask[$s] = ($mask[$s] ?? 0) | (1 << $i);
    else $mask[$s] = ($mask[$s] ?? 0) & ~(1 << $i);
  });
  return $mask;
}

// A call packed: stop, arrival, departure, pickup, drop-off, operation type, stop headsign, icons, bikes, distance (m)
const TTP_CALL = 'Nseq/Nstop/Narr/Ndep/Cpickup/Cdrop/Cop/Nheadsign/Nicons/Cbikes/ldist';
const TTP_CALL_PACK = 'NNNNCCCNNCl';
const TTP_CALL_BYTES = 32;  // (4 + 4 + 4 + 4 + 1 + 1 + 1 + 4 + 4 + 1 + 4)

class TtpIntern {
  public $list = [], $ix = [];
  function id($s) {
    $s = (string)$s;
    if (!isset($this->ix[$s])) { $this->ix[$s] = count($this->list); $this->list[] = $s; }
    return $this->ix[$s];
  }
}

// The timetable model, compact for a host's memory:
//   text    a TtpIntern of every id and text (stops, routes, shapes, trips, headsigns, icons, blocks)
//   seqs    content key (md5, raw) => packed sequence: route, shape, stop count (N each), then per stop its stop,
//           flags, headsign, icons (N each), bikes (C), distance (l, m)
//   profs   content key => its sequence's key (16 bytes) . running times and dwells (l each, s)
//   trips   a list of [id, sequence key, profile key, start (s), headsign, block, direction, wheelchair, bikes,
//           exceptional, icons, days] (texts as text ids, days a mask over the window)
//   runs    the trams' chainings [days, runs]; sources; first (DateTime), days
const TTP_T_ID = 0, TTP_T_SEQ = 1, TTP_T_PROF = 2, TTP_T_START = 3, TTP_T_HEAD = 4, TTP_T_BLOCK = 5, TTP_T_DIR = 6,
  TTP_T_WHEEL = 7, TTP_T_BIKES = 8, TTP_T_EXC = 9, TTP_T_ICONS = 10, TTP_T_DAYS = 11;

function ttp_new_model($first, $days) {
  $text = new TtpIntern();
  $text->id('');
  return ['first' => $first, 'days' => $days, 'text' => $text, 'seqs' => [], 'profs' => [], 'trips' => [], 'runs' => [],
    'sources' => []];
}

// a sequence unpacked: [route, shape, [[stop, flags, headsign, icons, bikes, dist], ...]] (texts as strings)
function ttp_seq($tm, $key) {
  $p = $tm['seqs'][$key];
  $L = $tm['text']->list;
  [, $route, $shape, $n] = unpack('N3', $p);
  $calls = [];
  for ($i = 0; $i < $n; $i++) {
    $x = unpack('Nstop/Nflags/Nhead/Nicons/Cbikes/ldist', $p, 12 + 21 * $i);
    $calls[] = [$L[$x['stop']], $x['flags'], $L[$x['head']], $L[$x['icons']], $x['bikes'], $x['dist']];
  }
  return [$L[$route], $L[$shape], $calls];
}

function ttp_seq_route($tm, $key) {
  return $tm['text']->list[unpack('N', $tm['seqs'][$key])[1]];
}

// a profile unpacked: [sequence key, running times, dwells] (s)
function ttp_prof($tm, $key) {
  $p = $tm['profs'][$key];
  $n = unpack('N', $tm['seqs'][substr($p, 0, 16)], 8)[1];
  $v = $n ? array_values(unpack('l*', substr($p, 16))) : [];
  return [substr($p, 0, 16), array_slice($v, 0, $n - 1), array_slice($v, $n - 1)];
}

// a trip into the model: $calls [[stop, arr, dep, flags, headsign, icons, bikes, dist], ...] (texts as strings),
// $f its fields [id, route, shape, headsign, block, direction, wheelchair, bikes, exceptional, icons, days]
function ttp_add_trip(&$tm, $f, $calls) {
  $T = $tm['text'];
  $seq = pack('NNN', $T->id($f[1]), $T->id($f[2]), count($calls));
  foreach ($calls as $c) $seq .= pack('NNNNCl', $T->id($c[0]), $c[3], $T->id($c[4]), $T->id($c[5]), $c[6], $c[7]);
  $skey = md5($seq, true);
  if (!isset($tm['seqs'][$skey])) $tm['seqs'][$skey] = $seq;
  $prof = $skey;
  for ($i = 1; $i < count($calls); $i++) $prof .= pack('l', $calls[$i][1] - $calls[$i - 1][2]);
  foreach ($calls as $c) $prof .= pack('l', $c[2] - $c[1]);
  $pkey = md5($prof, true);
  if (!isset($tm['profs'][$pkey])) $tm['profs'][$pkey] = $prof;
  $tm['trips'][] = [$T->id($f[0]), $skey, $pkey, $calls[0][1], $T->id($f[3]), $T->id($f[4]), $f[5], $f[6], $f[7], $f[8],
    $T->id($f[9]), $f[10]];
}

// A feed's window of days: [network, timetable model]. Without $first, the feed's first day; without $days, to its
// last. Beside it, for the trams' runs: the file's tram trips in order (`tramOrder`: id => service), the stops any of
// them uses (`tramStops`) and the release day (`released`, feed_info's first day).
function ttp_read_feed($zip, $first = null, $days = null) {
  $e = zip_entries($zip);
  $info = [];
  each_row($e, 'feed_info.txt', function ($r, $c) use (&$info) { if (!$info) $info = ['start' => col($r, $c, 'feed_start_date'), 'end' => col($r, $c, 'feed_end_date')]; });
  $f0 = (string)($info['start'] ?? '');
  $f1 = (string)($info['end'] ?? '');
  $first = $first ? ttp_date(str_replace('-', '', $first)) : ttp_date($f0);
  if ($days === null) $days = (int)$first->diff(ttp_date($f1))->days + 1;
  if ($days > TTP_MAX_DAYS) fail("$days days: at most " . TTP_MAX_DAYS);
  $mask = ttp_masks($e, $first, $days);
  $routes = [];
  each_row($e, 'routes.txt', function ($r, $c) use (&$routes) {
    $routes[(string)col($r, $c, 'route_id')] = ['agency' => (string)(col($r, $c, 'agency_id') ?? ''),
      'short' => (string)(col($r, $c, 'route_short_name') ?? ''), 'long' => (string)(col($r, $c, 'route_long_name') ?? ''),
      'mode' => ttp_int(col($r, $c, 'route_type')), 'color' => ttp_color(col($r, $c, 'route_color')),
      'textColor' => ttp_color(col($r, $c, 'route_text_color')),
      'flags' => ttp_int(col($r, $c, 'is_night')) | ttp_int(col($r, $c, 'is_regional')) << 1
        | ttp_int(col($r, $c, 'is_substitute_transport')) << 2,
      'url' => (string)(col($r, $c, 'route_url') ?? '')];
  });
  $tm = ttp_new_model($first, $days);
  $T = $tm['text'];
  $trips = [];   // id => [route, shape, headsign, block, direction, wheelchair, bikes, exceptional, icons, days, calls]
  $trams = [];   // the tram trips of the file, in its order: id => service (for the runs)
  each_row($e, 'trips.txt', function ($r, $c) use (&$trips, &$trams, $routes, $mask) {
    $id = (string)col($r, $c, 'trip_id');
    $route = (string)col($r, $c, 'route_id');
    if (!isset($routes[$route])) return;
    $svc = (string)col($r, $c, 'service_id');
    if ($routes[$route]['mode'] === 0) $trams[$id] = $svc;
    $m = $mask[$svc] ?? 0;
    if (!$m) return;
    $trips[$id] = [$route, (string)(col($r, $c, 'shape_id') ?? ''), (string)(col($r, $c, 'trip_headsign') ?? ''),
      (string)(col($r, $c, 'block_id') ?? ''), ttp_int(col($r, $c, 'direction_id')),
      ttp_int(col($r, $c, 'wheelchair_accessible')), ttp_int(col($r, $c, 'bikes_allowed')),
      ttp_int(col($r, $c, 'exceptional')), (string)(col($r, $c, 'headsign_icons') ?? ''), $m, ''];
  });
  $cuts = [];
  $tramStops = [];
  each_row($e, 'stop_times.txt', function ($r, $c) use (&$trips, &$cuts, &$tramStops, $trams, $T) {
    $id = (string)col($r, $c, 'trip_id');
    if (isset($trams[$id])) $tramStops[(string)col($r, $c, 'stop_id')] = true;
    if (!isset($trips[$id])) return;
    $dist = ttp_fixed(col($r, $c, 'shape_dist_traveled'), 6);
    $trips[$id][10] .= pack(TTP_CALL_PACK, (int)col($r, $c, 'stop_sequence'), $T->id(col($r, $c, 'stop_id')),
      ttp_secs(col($r, $c, 'arrival_time')), ttp_secs(col($r, $c, 'departure_time')), ttp_int(col($r, $c, 'pickup_type')),
      ttp_int(col($r, $c, 'drop_off_type')), ttp_int(col($r, $c, 'trip_operation_type'), 1),
      $T->id(col($r, $c, 'stop_headsign') ?? ''), $T->id(col($r, $c, 'stop_icons') ?? ''),
      ttp_int(col($r, $c, 'bikes_allowed')), ttp_round_div($dist, 1000));
    if ($trips[$id][1] !== '') $cuts[$trips[$id][1]][$dist] = true;
  });
  // the trips with their stop times, in the file's order
  $usedStops = $usedRoutes = $usedShapes = [];
  foreach (array_keys($trips) as $id) {
    $t = $trips[(string)$id];
    $trips[(string)$id] = null;
    $n = intdiv(strlen($t[10]), TTP_CALL_BYTES);
    if (!$n) continue;
    $calls = [];
    for ($i = 0; $i < $n; $i++) $calls[] = unpack(TTP_CALL, $t[10], $i * TTP_CALL_BYTES);
    usort($calls, fn($a, $b) => $a['seq'] <=> $b['seq']);
    $c = [];
    foreach ($calls as $x) {
      $sid = $T->list[$x['stop']];
      $usedStops[$sid] = true;
      $c[] = [$sid, $x['arr'], $x['dep'], $x['pickup'] | $x['drop'] << 2 | $x['op'] << 4, $T->list[$x['headsign']],
        $T->list[$x['icons']], $x['bikes'], $x['dist']];
    }
    ttp_add_trip($tm, [(string)$id, $t[0], $t[1], $t[2], $t[3], $t[4], $t[5], $t[6], $t[7], $t[8], $t[9]], $c);
    $usedRoutes[$t[0]] = true;
    if ($t[1] !== '') $usedShapes[$t[1]] = true;
  }
  unset($trips);
  $tm['sources'] = [['first' => $first->format('Ymd'), 'last' => (clone $first)->modify('+' . ($days - 1) . ' day')->format('Ymd'),
    'name' => basename($zip), 'released' => $f0]];
  // stops: the used ones and their parents
  $all = [];
  $tm['places'] = [];  // (every tram stop's place for the runs, on src/gtfsRuns.js's tangent plane: name, x, y)
  each_row($e, 'stops.txt', function ($r, $c) use (&$all, &$tm, $tramStops) {
    $sid = (string)col($r, $c, 'stop_id');
    $la = (string)(col($r, $c, 'stop_lat') ?? '');
    if (isset($tramStops[$sid]) && $la !== '') {
      $tm['places'][$sid] = [(string)(col($r, $c, 'stop_name') ?? ''), ((float)col($r, $c, 'stop_lon') - 14.42) * TTP_KX,
        ((float)$la - 50.08) * TTP_KY];
    }
    $all[$sid] = ['name' => (string)(col($r, $c, 'stop_name') ?? ''),
      'lat' => ttp_lattice(col($r, $c, 'stop_lat')), 'lon' => ttp_lattice(col($r, $c, 'stop_lon')),
      'parent' => (string)(col($r, $c, 'parent_station') ?? ''),
      'kind' => ttp_int(col($r, $c, 'location_type')) << 2 | ttp_int(col($r, $c, 'wheelchair_boarding')),
      'platform' => (string)(col($r, $c, 'platform_code') ?? ''), 'zone' => (string)(col($r, $c, 'zone_id') ?? ''),
      'aswNode' => (string)(col($r, $c, 'asw_node_id') ?? '') !== '' ? ttp_int(col($r, $c, 'asw_node_id')) : null,
      'aswStop' => (string)(col($r, $c, 'asw_stop_id') ?? '') !== '' ? ttp_int(col($r, $c, 'asw_stop_id')) : null];
  });
  foreach (array_keys($usedStops) as $s) {
    $p = $all[(string)$s]['parent'] ?? '';
    if ($p !== '') $usedStops[$p] = true;
  }
  $net = ['agencies' => [], 'routes' => [], 'stops' => [], 'shapes' => []];
  foreach (array_keys($usedStops) as $s) {
    if (isset($all[(string)$s])) $net['stops'][(string)$s] = $all[(string)$s];  // (a stop stops.txt lacks: left out)
  }
  unset($all);
  foreach (array_keys($usedRoutes) as $r) $net['routes'][(string)$r] = $routes[(string)$r];
  // shapes: each cut into its segments as its rows end (the file holds a shape's rows together)
  $cur = null;
  $pts = [];
  $seen = [];  // (each distinct segment once: the shapes share its string)
  $flush = function () use (&$cur, &$pts, &$net, &$cuts, &$seen) {
    if ($cur !== null) {
      $segs = ttp_cut_shape($pts, array_keys($cuts[$cur] ?? []));
      foreach ($segs as $i => $g) { $h = md5($g, true); if (isset($seen[$h])) $segs[$i] = $seen[$h]; else $seen[$h] = $g; }
      $net['shapes'][$cur] = $segs;
      unset($cuts[$cur]);
    }
    $cur = null;
    $pts = [];
  };
  each_row($e, 'shapes.txt', function ($r, $c) use (&$cur, &$pts, &$net, $usedShapes, $flush) {
    $id = (string)col($r, $c, 'shape_id');
    if (!isset($usedShapes[$id])) return;
    if ($id !== $cur) {
      if ($cur !== null) $flush();
      if (isset($net['shapes'][$id])) fail("shapes.txt: shape $id's rows are not together");
      $cur = $id;
    }
    $pts[] = [(int)col($r, $c, 'shape_pt_sequence'), ttp_lattice(col($r, $c, 'shape_pt_lat')),
      ttp_lattice(col($r, $c, 'shape_pt_lon')), ttp_fixed(col($r, $c, 'shape_dist_traveled'), 6)];
  });
  $flush();
  unset($seen, $cuts);
  $ags = [];
  foreach ($net['routes'] as $r) $ags[$r['agency']] = true;
  each_row($e, 'agency.txt', function ($r, $c) use (&$net, $ags) {
    $id = (string)(col($r, $c, 'agency_id') ?? '');
    if (isset($ags[$id])) $net['agencies'][$id] = ['name' => (string)(col($r, $c, 'agency_name') ?? ''),
      'url' => (string)(col($r, $c, 'agency_url') ?? ''), 'timezone' => (string)(col($r, $c, 'agency_timezone') ?? '')];
  });
  $tm['tramOrder'] = $trams;
  $tm['released'] = $f0;
  $tm['feed'] = $zip;
  return [$net, $tm];
}

// A shape's points [sequence, lat, lon, dist] as its stop-to-stop segments: cut at the first point at or past each of
// its trips' stops' distances (the running maximum of the distances, so one pass), both ends in each segment, a point
// repeated after rounding dropped. A segment is a string of packed points (its key).
function ttp_cut_shape($pts, $cuts) {
  usort($pts, fn($a, $b) => $a[0] <=> $b[0]);
  sort($cuts);
  $n = count($pts);
  $idx = [];
  $k = 0;
  $max = PHP_INT_MIN;
  for ($i = 0; $i < $n && $k < count($cuts); $i++) {
    $max = max($max, $pts[$i][3]);
    while ($k < count($cuts) && $cuts[$k] <= $max) { $idx[$i] = true; $k++; }
  }
  $bounds = [0];
  foreach (array_keys($idx) as $i) if ($i > 0 && $i < $n - 1) $bounds[] = $i;
  $bounds[] = $n - 1;
  $segs = [];
  for ($s = 0; $s + 1 < count($bounds); $s++) {
    $seg = '';
    $last = null;
    for ($i = $bounds[$s]; $i <= $bounds[$s + 1]; $i++) {
      $p = pack('ll', $pts[$i][1], $pts[$i][2]);
      if ($p !== $last) { $seg .= $p; $last = $p; }
    }
    $segs[] = $seg;
  }
  if (!$segs && $n) $segs[] = pack('ll', $pts[0][1], $pts[0][2]);
  return $segs;
}

// ------------------------------------------------------------------ encoding
function ttp_ids($map) {
  $ids = array_map('strval', array_keys($map));
  sort($ids, SORT_STRING);
  return $ids;
}

function ttp_encode_network($net) {
  $ag = ttp_ids($net['agencies']);
  $rt = ttp_ids($net['routes']);
  $st = ttp_ids($net['stops']);
  $sh = ttp_ids($net['shapes']);
  $strings = [''];
  foreach ($ag as $a) array_push($strings, $a, ...array_values($net['agencies'][$a]));
  foreach ($rt as $r) { $x = $net['routes'][$r]; array_push($strings, $r, $x['short'], $x['long'], $x['url']); }
  foreach ($st as $s) { $x = $net['stops'][$s]; array_push($strings, $s, $x['name'], $x['platform'], $x['zone']); }
  array_push($strings, ...$sh);
  [$sbytes, $six] = ttp_strings($strings);
  $spec = TTP_COLUMNS[TTP_NETWORK];
  $w = new TtpWriter($spec['agencies'], $six);
  $w->col('id', $ag);
  foreach (['name', 'url', 'timezone'] as $c) $w->col($c, array_map(fn($a) => $net['agencies'][$a][$c], $ag));
  $agencies = $w->done();
  $aix = array_flip($ag);
  $w = new TtpWriter($spec['routes'], $six);
  $w->col('id', $rt);
  $w->col('agency', array_map(fn($r) => $aix[$net['routes'][$r]['agency']] ?? null, $rt));
  foreach (['short', 'long', 'mode', 'color', 'textColor', 'flags', 'url'] as $c) $w->col($c, array_map(fn($r) => $net['routes'][$r][$c], $rt));
  $routes = $w->done();
  $stix = array_flip($st);
  $w = new TtpWriter($spec['stops'], $six);
  $w->col('id', $st);
  foreach (['name', 'lat', 'lon'] as $c) $w->col($c, array_map(fn($s) => $net['stops'][$s][$c], $st));
  $w->col('parent', array_map(fn($s) => $net['stops'][$s]['parent'] === '' ? null : ($stix[$net['stops'][$s]['parent']] ?? null), $st));
  foreach (['kind', 'platform', 'zone', 'aswNode', 'aswStop'] as $c) $w->col($c, array_map(fn($s) => $net['stops'][$s][$c], $st));
  $stops = $w->done();
  $segIx = [];
  $segs = [];
  $refs = [];
  foreach ($sh as $s) {
    $r = [];
    foreach ($net['shapes'][$s] as $seg) {
      if (!isset($segIx[$seg])) { $segIx[$seg] = count($segs); $segs[] = $seg; }
      $r[] = $segIx[$seg];
    }
    $refs[] = $r;
  }
  $w = new TtpWriter($spec['segments'], $six);
  $w->col('points', array_map(fn($g) => intdiv(strlen($g), 8), $segs));
  $lat = $lon = [];
  foreach ($segs as $g) foreach (array_chunk(array_values(unpack('l*', $g)), 2) as [$a, $o]) { $lat[] = $a; $lon[] = $o; }
  $w->col('lat', $lat);
  $w->col('lon', $lon);
  $segments = $w->done();
  $w = new TtpWriter($spec['shapes'], $six);
  $w->col('id', $sh);
  $w->col('segments', array_map('count', $refs));
  $w->col('segment', array_merge(...array_merge([[]], $refs)));
  $shapes = $w->done();
  $meta = ['kind' => 'network', 'version' => TTP_VERSION, 'lattice' => TTP_LATTICE, 'columns' => ttp_column_names(TTP_NETWORK)];
  return [['meta', ttp_json($meta)], ['strings', $sbytes], ['agencies', $agencies], ['routes', $routes], ['stops', $stops],
    ['segments', $segments], ['shapes', $shapes]];
}

function ttp_column_names($kind) {
  $out = [];
  foreach (TTP_COLUMNS[$kind] as $k => $cols) $out[$k] = array_map(fn($c) => "$c[0]:$c[1]", $cols);
  return $out;
}

function ttp_trip_id($id) {
  $p = explode('_', $id);
  if (count($p) === 3) {
    $ok = true;
    foreach ($p as $x) if (!ctype_digit($x) || ($x !== '0' && $x[0] === '0') || strlen($x) > 18) $ok = false;
    if ($ok) return [1, (int)$p[0], (int)$p[1], (int)$p[2], ''];
  }
  return [0, 0, 0, 0, $id];
}

function ttp_gcd($a, $b) {
  $a = abs($a); $b = abs($b);
  while ($b) [$a, $b] = [$b, $a % $b];
  return $a;
}

// the timetable's sections; $net the network it refers to (its ids in order are the indices)
function ttp_encode_timetable($tm, $net, $netCrc, $created) {
  $L = $tm['text']->list;
  $rix = array_flip(ttp_ids($net['routes']));
  $six = array_flip(ttp_ids($net['stops']));
  $shx = array_flip(ttp_ids($net['shapes']));
  $modeOf = fn($skey) => $net['routes'][ttp_seq_route($tm, $skey)]['mode'];
  // each mode's unit: the gcd of its trips' times (a trip's start, its profile's running times and dwells)
  $g = [];
  $profG = [];
  foreach ($tm['trips'] as $t) {
    $m = $modeOf($t[TTP_T_SEQ]);
    if (!isset($profG[$t[TTP_T_PROF]])) {
      [, $runs, $dwells] = ttp_prof($tm, $t[TTP_T_PROF]);
      $x = 0;
      foreach ($runs as $v) $x = ttp_gcd($x, $v);
      foreach ($dwells as $v) $x = ttp_gcd($x, $v);
      $profG[$t[TTP_T_PROF]] = $x;
    }
    $g[$m] = ttp_gcd(ttp_gcd($g[$m] ?? 0, $t[TTP_T_START]), $profG[$t[TTP_T_PROF]]);
  }
  $units = [];
  foreach ($g as $m => $v) $units[$m] = $v ?: 1;
  // sequences and profiles in the order the trips first use them; the trips by profile, start, id
  $seqIx = $profIx = $seqList = $profList = $rows = [];
  foreach ($tm['trips'] as $k => $t) {
    if (!isset($seqIx[$t[TTP_T_SEQ]])) { $seqIx[$t[TTP_T_SEQ]] = count($seqList); $seqList[] = $t[TTP_T_SEQ]; }
    if (!isset($profIx[$t[TTP_T_PROF]])) { $profIx[$t[TTP_T_PROF]] = count($profList); $profList[] = $t[TTP_T_PROF]; }
    $rows[] = [$profIx[$t[TTP_T_PROF]], intdiv($t[TTP_T_START], $units[$modeOf($t[TTP_T_SEQ])]), $L[$t[TTP_T_ID]], $k];
  }
  usort($rows, fn($a, $b) => $a[0] <=> $b[0] ?: $a[1] <=> $b[1] ?: strcmp($a[2], $b[2]));
  $cals = [];
  foreach ($rows as $r) $cals[$tm['trips'][$r[3]][TTP_T_DAYS]] = true;
  foreach ($tm['runs'] as $c) $cals[$c['days']] = true;
  $calList = array_keys($cals);
  $calIx = array_flip($calList);
  $seqs = array_map(fn($sk) => ttp_seq($tm, $sk), $seqList);
  $set = ['' => true];
  foreach ($seqs as $q) foreach ($q[2] as $c) { $set[$c[2]] = true; $set[$c[3]] = true; }
  foreach ($rows as $r) {
    $t = $tm['trips'][$r[3]];
    $set[$L[$t[TTP_T_HEAD]]] = $set[$L[$t[TTP_T_BLOCK]]] = $set[$L[$t[TTP_T_ICONS]]] = $set[ttp_trip_id($r[2])[4]] = true;
  }
  foreach ($tm['runs'] as $ch) foreach ($ch['runs'] as $r) {
    $set[$r['group']] = $set[$r['depot']] = $set[$r['evidence']] = $set[$r['order']] = true;
    foreach ($r['stretches'] as $x) $set[$x[1]] = $set[$x[2]] = true;
  }
  [$sbytes, $sx] = ttp_strings(array_keys($set));
  unset($set);
  $spec = TTP_COLUMNS[TTP_TIMETABLE];
  $nb = intdiv($tm['days'] + 7, 8);
  $w = new TtpWriter($spec['calendars'], $sx);
  $w->col('masks', array_map(fn($m) => substr(pack('P', $m), 0, $nb), $calList));
  $calendars = $w->done();
  $w = new TtpWriter($spec['sequences'], $sx);
  $w->col('route', array_map(fn($q) => $rix[$q[0]], $seqs));
  $w->col('shape', array_map(fn($q) => $q[1] === '' ? null : $shx[$q[1]], $seqs));
  $w->col('stops', array_map(fn($q) => count($q[2]), $seqs));
  $cols = [[], [], [], [], [], []];
  foreach ($seqs as $q) foreach ($q[2] as $c) for ($i = 0; $i < 6; $i++) $cols[$i][] = $c[$i];
  $w->col('stop', array_map(fn($x) => $six[$x], $cols[0]));
  foreach (['flags' => 1, 'headsign' => 2, 'icons' => 3, 'bikes' => 4, 'dist' => 5] as $c => $i) $w->col($c, $cols[$i]);
  unset($cols, $seqs);
  gc_mem_caches();
  $sequences = $w->done();
  $w = new TtpWriter($spec['profiles'], $sx);
  $sq = $run = $dwell = [];
  foreach ($profList as $pk) {
    [$skey, $runs, $dwells] = ttp_prof($tm, $pk);
    $sq[] = $seqIx[$skey];
    $u = $units[$modeOf($skey)];
    foreach ($runs as $v) $run[] = intdiv($v, $u);
    foreach ($dwells as $v) $dwell[] = intdiv($v, $u);
  }
  $w->col('sequence', $sq);
  $w->col('run', $run);
  $w->col('dwell', $dwell);
  $profiles = $w->done();
  $w = new TtpWriter($spec['trips'], $sx);
  $c = array_fill(0, 12, []);
  foreach ($rows as $r) {
    $t = $tm['trips'][$r[3]];
    $c[0][] = $r[0];
    $c[1][] = $r[1];
    $c[2][] = $calIx[$t[TTP_T_DAYS]];
    $c[3][] = $L[$t[TTP_T_HEAD]];
    $c[4][] = $L[$t[TTP_T_BLOCK]];
    $c[5][] = $t[TTP_T_DIR] | $t[TTP_T_WHEEL] << 1 | $t[TTP_T_BIKES] << 3 | $t[TTP_T_EXC] << 5;
    $c[6][] = $L[$t[TTP_T_ICONS]];
    $id = ttp_trip_id($r[2]);
    for ($i = 0; $i < 5; $i++) $c[7 + $i][] = $id[$i];
  }
  foreach (['profile', 'start', 'calendar', 'headsign', 'block', 'flags', 'icons', 'idKind', 'idLine', 'idNumber', 'idDate', 'idText'] as $i => $name) $w->col($name, $c[$i]);
  unset($c);
  $trips = $w->done();
  // runs: a trip by its index among those with its id that run on every day of the chaining
  $byId = [];
  foreach ($rows as $k => $r) $byId[$r[2]][] = [$tm['trips'][$r[3]][TTP_T_DAYS], $k];
  $w = new TtpWriter($spec['runs'], $sx);
  $all = [];
  foreach ($tm['runs'] as $ch) foreach ($ch['runs'] as $r) $all[] = [$ch, $r];
  $w->col('calendar', array_map(fn($ch) => $calIx[$ch['days']], $tm['runs']));
  $w->col('runs', array_map(fn($ch) => count($ch['runs']), $tm['runs']));
  foreach (['mode', 'group', 'number', 'depot', 'digit', 'night', 'order', 'stitches', 'evidence'] as $name) $w->col($name, array_map(fn($x) => $x[1][$name], $all));
  $w->col('stretches', array_map(fn($x) => count($x[1]['stretches']), $all));
  foreach (['stretchTrips' => 0, 'stretchDepot' => 1, 'stretchDepotIn' => 2, 'stretchDigit' => 3] as $name => $i) {
    $v = [];
    foreach ($all as $x) foreach ($x[1]['stretches'] as $st) $v[] = $st[$i];
    $w->col($name, $v);
  }
  $v = [];
  foreach ($all as [$ch, $r]) foreach ($r['trips'] as $tid) {
    $found = null;
    foreach ($byId[$tid] ?? [] as [$m, $k]) if (($m & $ch['days']) === $ch['days']) { $found = $k; break; }
    if ($found === null) fail("trip $tid runs on none of a chaining's days");
    $v[] = $found;
  }
  $w->col('trip', $v);
  $runs = $w->done();
  $u = [];
  foreach ($units as $m => $x) $u[(string)$m] = $x;
  $meta = ['kind' => 'timetable', 'version' => TTP_VERSION, 'first' => $tm['first']->format('Ymd'), 'days' => $tm['days'],
    'created' => $created, 'network' => $netCrc, 'units' => $u, 'sources' => $tm['sources'],
    'columns' => ttp_column_names(TTP_TIMETABLE)];
  return [['meta', ttp_json($meta)], ['strings', $sbytes], ['calendars', $calendars], ['sequences', $sequences],
    ['profiles', $profiles], ['trips', $trips], ['runs', $runs]];
}


// ------------------------------------------------------------------ the trams' runs (src/gtfsRuns.js, ported)
// Each day's tram runs by tools/vehicle_runs.py's rules 1-4, as src/gtfsRuns.js runs them (the page's tangent plane),
// the run order borrowed from $layoutPaths (order files) where one holds more of the day's trips than the feed's own
// release day and at least four fifths of them (#1299): into $tm['runs'] as chainings, alike days together. $dataDir: the site's data (truth.json's vehicleRuns,
// city.depots.json's depots by track).
function ttp_tram_runs(&$tm, $net, $layoutPaths, $dataDir) {
  $truth = json_decode(file_get_contents("$dataDir/truth.json"), true);
  if (!$truth || !isset($truth['vehicleRuns'])) fail("$dataDir/truth.json: no vehicleRuns");
  $facts = $truth['vehicleRuns'];
  $facts['track'] = is_file("$dataDir/city.depots.json") ? (json_decode(file_get_contents("$dataDir/city.depots.json"), true)['stops'] ?? []) : [];
  $layouts = [];
  foreach ($layoutPaths as $p) $layouts[] = [basename($p), json_decode(file_get_contents($p), true)['pieces']];
  $rel = $tm['released'] !== '' ? ttp_masks(zip_entries($tm['feed']), ttp_date($tm['released']), 1) : [];
  $L = $tm['text']->list;
  $info = [];   // the window's tram trips: id => [fields, days]
  foreach ($tm['trips'] as $t) {
    $route = ttp_seq_route($tm, $t[TTP_T_SEQ]);
    $r = $net['routes'][$route];
    if ($r['mode'] !== 0) continue;
    [, , $calls] = ttp_seq($tm, $t[TTP_T_SEQ]);
    [, $runs, $dwells] = ttp_prof($tm, $t[TTP_T_PROF]);
    $n = count($calls);
    $arr = $t[TTP_T_START] + array_sum($runs) + array_sum(array_slice($dwells, 0, $n - 1));
    $info[$L[$t[TTP_T_ID]]] = [['id' => $L[$t[TTP_T_ID]], 'line' => $r['short'], 'block' => $L[$t[TTP_T_BLOCK]],
      'night' => (bool)($r['flags'] & 1), 'dep' => $t[TTP_T_START] + $dwells[0], 'arr' => $arr, 'first' => $calls[0][0],
      'last' => $calls[$n - 1][0], 'op0' => $calls[0][1] >> 4, 'op1' => $calls[$n - 1][1] >> 4], $t[TTP_T_DAYS]];
  }
  $depots = ttp_depots($facts, $tm['places']);
  $by = [];
  for ($i = 0; $i < $tm['days']; $i++) {
    $trips = [];
    foreach ($tm['tramOrder'] as $id => $svc) {
      $id = (string)$id;
      $x = $info[$id] ?? null;
      $t = $x && ($x[1] >> $i & 1) ? $x[0] + ['active' => true] : ['id' => $id, 'active' => false];
      $t['release'] = (bool)(($rel[$svc] ?? 0) & 1);
      $trips[] = $t;
    }
    $lay = ttp_choose_layout($trips, $layouts);
    $runs = [];
    foreach (ttp_vehicle_runs($trips, $tm['places'], $facts, $depots, $lay ? $lay[1] : null) as $r) {
      $runs[] = ['mode' => 0, 'group' => (string)$r['group'], 'number' => (int)$r['number'], 'depot' => (string)($r['depot'] ?? ''),
        'digit' => (int)($r['digit'] ?? 0), 'night' => $r['night'] ? 1 : 0, 'order' => $lay ? $lay[0] : '',
        'stitches' => count($r['stitched']), 'evidence' => $r['how'],
        'stretches' => array_map(fn($v) => [count($v['trips']), (string)($v['depot'] ?? ''), (string)($v['depotIn'] ?? ''),
          (int)($v['digit'] ?? 0)], $r['vehicles']),
        'trips' => $r['trips']];
    }
    $key = md5(serialize($runs), true);
    if (!isset($by[$key])) $by[$key] = ['days' => 0, 'runs' => $runs];
    $by[$key]['days'] |= 1 << $i;
  }
  $tm['runs'] = array_values($by);
  foreach ($layouts as [$n]) $tm['sources'][] = ['layout' => true, 'name' => $n];
}

function ttp_group($line, $facts) {
  foreach ($facts['groups'] ?? [] as $g) if (in_array($line, $g['lines'], true)) return $g['lines'][0];
  return $line;
}

// the depots: where each is (its stop's platforms), its digit, the gate a stop is (within TTP_GATE), the nearest by track
function ttp_depots($facts, $places) {
  $place = $digit = [];
  foreach ($facts['depots'] as $d) {
    $sx = $sy = 0.0;
    $n = 0;
    foreach ($places as [$name, $x, $y]) if ($name === $d['stop']) { $sx += $x; $sy += $y; $n++; }
    if ($n) { $place[$d['name']] = [$sx / $n, $sy / $n]; $digit[$d['name']] = $d['digit']; }
  }
  $only = [];
  foreach ($facts['depots'] as $d) if (!empty($d['lines'])) $only[$d['name']] = array_flip($d['lines']);
  return ['place' => $place, 'digit' => $digit, 'only' => $only, 'track' => $facts['track'] ?? [], 'places' => $places, 'memo' => []];
}

function ttp_gate(&$D, $stop) {
  if (array_key_exists($stop, $D['memo'])) return $D['memo'][$stop];
  $s = $D['places'][$stop] ?? null;
  $best = null;
  $bd = INF;
  if ($s) {
    foreach ($D['place'] as $name => $p) {
      $d = hypot($s[1] - $p[0], $s[2] - $p[1]);
      if ($d < $bd || ($d == $bd && strcmp($name, $best) < 0)) { $bd = $d; $best = $name; }
    }
  }
  return $D['memo'][$stop] = $bd <= TTP_GATE ? $best : null;
}

function ttp_by_track($D, $stop, $way, $lines) {
  foreach ($D['track'][$stop][$way] ?? [] as $x) {
    $name = $x[0];
    if (!isset($D['place'][$name])) continue;
    if (isset($D['only'][$name])) {
      $ok = true;
      foreach ($lines as $l => $_) if (!isset($D['only'][$name][$l])) $ok = false;
      if (!$ok) continue;
    }
    return $name;
  }
  return null;
}

// rule 1: the active trips cut where time goes back or an inactive trip lies between
function ttp_pieces($trips) {
  $out = $cur = [];
  $broken = false;
  foreach ($trips as $t) {
    if (!$t['active']) { $broken = true; continue; }
    if ($cur && ($broken || $t['dep'] < $cur[count($cur) - 1]['arr'])) { $out[] = $cur; $cur = []; }
    $broken = false;
    $cur[] = $t;
  }
  if ($cur) $out[] = $cur;
  return $out;
}

// the order a day borrows: of the layouts [name, pieces], the one holding the most of the day's active trips, if more
// than the feed's own release day and at least TTP_HELD of the day (#1299); else null
function ttp_choose_layout($trips, $layouts) {
  $act = [];
  $own = 0;
  foreach ($trips as $t) if ($t['active']) { $act[$t['id']] = true; if ($t['release']) $own++; }
  $best = null;
  $bn = $own;
  foreach ($layouts as $l) {
    $n = 0;
    foreach ($l[1] as $p) foreach ($p as $id) if (isset($act[(string)$id])) $n++;
    if ($n > $bn) { $best = $l; $bn = $n; }
  }
  return $bn * TTP_HELD[1] >= count($act) * TTP_HELD[0] ? $best : null;
}

// rule 1 with a borrowed order: its pieces with the day's active trips, cut where time goes back; then the rest
function ttp_borrowed_pieces($trips, $order) {
  $byId = [];
  foreach ($trips as $t) if ($t['active']) $byId[$t['id']] = $t;
  $out = [];
  $used = [];
  foreach ($order as $ids) {
    $cur = [];
    foreach ($ids as $id) {
      $id = (string)$id;
      $t = $byId[$id] ?? null;
      if (!$t || isset($used[$id])) continue;
      if ($cur && $t['dep'] < $cur[count($cur) - 1]['arr']) { $out[] = $cur; $cur = []; }
      $cur[] = $t;
      $used[$id] = true;
    }
    if ($cur) $out[] = $cur;
  }
  $cur = [];
  $broken = false;
  foreach ($trips as $t) {
    if (!$t['active'] || isset($used[$t['id']])) { $broken = true; continue; }
    if ($cur && ($broken || $t['dep'] < $cur[count($cur) - 1]['arr'])) { $out[] = $cur; $cur = []; }
    $broken = false;
    $cur[] = $t;
  }
  if ($cur) $out[] = $cur;
  return $out;
}

// rule 2b (#1299): the open pieces that fit a hole inside another piece, put there (src/gtfsRuns.js fillHoles):
// [the pieces left, [id of the trip before a join => true]]
function ttp_fill_holes($pcs, $places) {
  $near = function ($a, $b) use ($places) {
    $p = $places[$a] ?? null;
    $q = $places[$b] ?? null;
    return $p && $q && hypot($p[1] - $q[1], $p[2] - $q[2]) <= TTP_RADIUS;
  };
  $free = $holes = [];
  foreach ($pcs as $i => $p) {
    $m = count($p);
    if ($p[0]['op0'] !== 7 && $p[$m - 1]['op1'] !== 8) $free[$p[0]['line']][] = [$p[0]['dep'], $i];
    for ($k = 0; $k + 1 < $m; $k++) {
      if ($p[$k + 1]['dep'] - $p[$k]['arr'] > TTP_GAP && $p[$k]['op1'] !== 8 && $p[$k + 1]['op0'] !== 7) $holes[] = [$p[$k]['arr'], $i, $k];
    }
  }
  foreach ($free as $l => $_) sort($free[$l]);
  sort($holes);
  $put = $gone = $joins = [];
  $fits = fn($w) => $w >= TTP_MIN_LAYOVER && $w <= TTP_GAP;
  foreach ($holes as [$arr, $i, $k]) {
    $a = $pcs[$i][$k];
    $b = $pcs[$i][$k + 1];
    foreach ($free[$a['line']] ?? [] as $n => [$dep, $j]) {
      $e = $pcs[$j][count($pcs[$j]) - 1];
      if (!$fits($dep - $arr) || !$fits($b['dep'] - $e['arr']) || !$near($a['last'], $pcs[$j][0]['first']) || !$near($e['last'], $b['first'])) continue;
      unset($free[$a['line']][$n]);
      $put[$i][$k] = $j;
      $gone[$j] = true;
      $joins[$a['id']] = $joins[$e['id']] = true;
      break;
    }
  }
  $whole = function ($i) use (&$whole, $pcs, $put) {
    if (!isset($put[$i])) return $pcs[$i];
    $out = [];
    foreach ($pcs[$i] as $k => $t) {
      $out[] = $t;
      if (isset($put[$i][$k])) foreach ($whole($put[$i][$k]) as $u) $out[] = $u;
    }
    return $out;
  };
  $out = [];
  foreach ($pcs as $i => $_) if (!isset($gone[$i])) $out[] = $whole($i);
  return [$out, $joins];
}

// rule 2: open piece ends joined to open piece starts at the same terminus, waits up to TTP_USUAL first, then what is
// left up to TTP_GAP (#1299): [end piece => start piece]
function ttp_stitch($pcs, $places) {
  $nxt = [];
  foreach ([TTP_USUAL, TTP_GAP] as $longest) $nxt += ttp_stitch_up_to($pcs, $places, $longest, $nxt);
  return $nxt;
}
function ttp_stitch_up_to($pcs, $places, $longest, $done) {
  $followed = array_flip($done);
  $arrivals = $departures = [];
  foreach ($pcs as $i => $p) {
    $e = $p[count($p) - 1];
    if ($e['op1'] !== 8 && !isset($done[$i])) $arrivals[] = [$e['arr'], $i];
    if ($p[0]['op0'] !== 7 && !isset($followed[$i])) $departures[] = [$p[0]['dep'], $i];
  }
  $byTime = fn($a, $b) => $a[0] <=> $b[0] ?: $a[1] <=> $b[1];
  usort($arrivals, $byTime);
  usort($departures, $byTime);
  $nxt = $waiting = [];
  $k = 0;
  foreach ($departures as [$dep, $j]) {
    while ($k < count($arrivals) && $arrivals[$k][0] <= $dep) $waiting[] = $arrivals[$k++][1];
    $s = $pcs[$j][0];
    $sp = $places[$s['first']] ?? null;
    $best = -1;
    $bk = null;
    foreach ($waiting as $i) {
      if ($i === $j) continue;
      $p = $pcs[$i][count($pcs[$i]) - 1];
      $ep = $places[$p['last']] ?? null;
      $block = $s['block'] !== '' && $p['block'] === $s['block'];
      $d = $sp && $ep ? hypot($ep[1] - $sp[1], $ep[2] - $sp[2]) : INF;
      if (!(($block || (TTP_MIN_LAYOVER <= $dep - $p['arr'] && $dep - $p['arr'] <= $longest)) && $d <= TTP_RADIUS)) continue;
      $key = [($p['block'] !== $s['block'] || $s['block'] === '') ? 1 : 0, $p['line'] !== $s['line'] ? 1 : 0, $p['arr'], $i];
      if ($bk === null || $key < $bk) { $best = $i; $bk = $key; }
    }
    if ($best >= 0) { array_splice($waiting, array_search($best, $waiting, true), 1); $nxt[$best] = $j; }
  }
  return $nxt;
}

// rule 4: a run's trips cut at its depot breaks
function ttp_vehicles($ts) {
  $out = [];
  $cur = [$ts[0]];
  for ($i = 1; $i < count($ts); $i++) {
    $a = $ts[$i - 1];
    $b = $ts[$i];
    if ($a['op1'] === 8 || $b['op0'] === 7 || $b['dep'] - $a['arr'] > TTP_GAP) { $out[] = $cur; $cur = []; }
    $cur[] = $b;
  }
  $out[] = $cur;
  return $out;
}

// rules 1-4: the day's runs in file order (src/gtfsRuns.js vehicleRuns)
function ttp_vehicle_runs($trips, $places, $facts, &$D, $layout = null) {
  [$pcs, $joins] = ttp_fill_holes($layout ? ttp_borrowed_pieces($trips, $layout) : ttp_pieces($trips), $places);
  $nxt = ttp_stitch($pcs, $places);
  $followed = array_flip(array_values($nxt));
  $out = [];
  for ($s = 0; $s < count($pcs); $s++) {
    if (isset($followed[$s])) continue;
    $c = [$s];
    while (isset($nxt[$c[count($c) - 1]])) $c[] = $nxt[$c[count($c) - 1]];
    $ts = [];
    foreach ($c as $i) foreach ($pcs[$i] as $t) $ts[] = $t;
    $count = [];
    foreach ($ts as $t) { $g = ttp_group($t['line'], $facts); $count[$g] = ($count[$g] ?? 0) + 1; }
    $top = max($count);
    $group = null;
    foreach ($ts as $t) if ($count[ttp_group($t['line'], $facts)] === $top) { $group = ttp_group($t['line'], $facts); break; }
    $place = $c[0];
    foreach ($c as $i) if (count($pcs[$i]) > count($pcs[$place]) || (count($pcs[$i]) === count($pcs[$place]) && $i < $place)) $place = $i;
    $first = $ts[0];
    $last = $ts[count($ts) - 1];
    $outD = ttp_gate($D, $first['first']);
    $inD = ttp_gate($D, $last['last']);
    $how = implode(' ', array_filter([$outD ? 'out:' . ($first['op0'] === 7 ? 'op7' : 'gate') : '', $inD ? 'in:' . ($last['op1'] === 8 ? 'op8' : 'gate') : ''])) ?: 'none';
    $lines = [];
    foreach ($ts as $t) $lines[$t['line']] = true;
    $outT = $inT = null;
    if (!$outD && !$inD) {
      $outT = ttp_by_track($D, $first['first'], 'out', $lines);
      $inT = ttp_by_track($D, $last['last'], 'in', $lines);
      $how = implode(' ', array_filter([$outT ? 'out:track' : '', $inT ? 'in:track' : ''])) ?: 'none';
    }
    $depot = $outD ?: $inD ?: $outT ?: $inT;
    $vs = [];
    foreach (ttp_vehicles($ts) as $v) {
      $vo = ttp_gate($D, $v[0]['first']);
      $vi = ttp_gate($D, $v[count($v) - 1]['last']);
      $vd = $vo ?: $vi ?: $depot ?: ttp_by_track($D, $v[0]['first'], 'out', $lines) ?: ttp_by_track($D, $v[count($v) - 1]['last'], 'in', $lines);
      $vs[] = ['trips' => array_column($v, 'id'), 'depot' => $vd, 'depotIn' => $vi ?: $vo];
    }
    $any = $all = false;
    $all = true;
    foreach ($ts as $t) { if ($t['night']) $any = true; else $all = false; }
    $stitched = [];
    for ($k = 1; $k < count($c); $k++) $joins[$pcs[$c[$k - 1]][count($pcs[$c[$k - 1]]) - 1]['id']] = true;
    for ($k = 1; $k < count($ts); $k++) if (isset($joins[$ts[$k - 1]['id']])) $stitched[] = [$ts[$k - 1]['id'], $ts[$k]['id']];
    $out[] = ['group' => $group, 'place' => $place, 'trips' => array_column($ts, 'id'), 'vehicles' => $vs, 'depot' => $depot,
      'how' => $how, 'night' => $any && !$all, 'stitched' => $stitched];
  }
  usort($out, fn($a, $b) => $a['place'] <=> $b['place']);
  $seq = [];
  foreach ($out as $k => $r) { $seq[$r['group']] = ($seq[$r['group']] ?? 0) + 1; $out[$k]['order'] = $seq[$r['group']]; }
  $observed = [];
  foreach ($facts['observed'] ?? [] as $o) {
    $nums = array_map('intval', array_keys($o['runs']));
    sort($nums);
    if (!isset($observed[$o['group']]) && count($nums) === ($seq[$o['group']] ?? -1)) $observed[$o['group']] = $nums;
  }
  foreach ($out as $k => $r) {
    $nums = $observed[$r['group']] ?? null;
    $out[$k]['number'] = $nums ? $nums[$r['order'] - 1] : $r['order'];
    $out[$k]['digit'] = $D['digit'][$r['depot']] ?? null;
    foreach ($r['vehicles'] as $vi => $v) $out[$k]['vehicles'][$vi]['digit'] = $D['digit'][$v['depot']] ?? null;
  }
  return $out;
}

// ------------------------------------------------------------------ reading a pack back, and the month's merge
class TtpReader {
  public $d, $p = 0;
  private $spec, $k = 0, $strings;
  function __construct($data, $spec, $strings) { $this->d = $data; $this->spec = $spec; $this->strings = $strings; }
  function v() {
    $v = $s = 0;
    do { $b = ord($this->d[$this->p++]); $v |= ($b & 0x7F) << $s; $s += 7; } while ($b & 0x80);
    return $v;
  }
  function col($name) {
    [$want, $enc] = $this->spec[$this->k];
    if ($name !== $want) fail("column $name where $want is");
    $this->k++;
    $n = $this->v();
    $out = [];
    if ($enc === 'bytes') {
      for ($i = 0; $i < $n; $i++) { $m = $this->v(); $out[] = substr($this->d, $this->p, $m); $this->p += $m; }
      return $out;
    }
    $prev = $dprev = 0;
    for ($i = 0; $i < $n; $i++) {
      $v = $this->v();
      switch ($enc) {
        case 's': $out[] = $this->strings[$v]; break;
        case 'uv': $out[] = $v; break;
        case 'o': $out[] = $v === 0 ? null : $v - 1; break;
        case 'sv': $out[] = ($v & 1) ? -(($v + 1) >> 1) : $v >> 1; break;
        case 'd1': $prev += ($v & 1) ? -(($v + 1) >> 1) : $v >> 1; $out[] = $prev; break;
        case 'd2': $dprev += ($v & 1) ? -(($v + 1) >> 1) : $v >> 1; $prev += $dprev; $out[] = $prev; break;
      }
    }
    return $out;
  }
  function all() {
    $out = [];
    foreach ($this->spec as [$name]) $out[$name] = $this->col($name);
    return $out;
  }
}

// [kind, name => raw bytes] of a pack, each section's crc checked
function ttp_read_file($data) {
  if (substr($data, 0, 4) !== TTP_MAGIC) fail('not a timetable pack');
  [, $version, $kind] = unpack('v2', $data, 4);
  if ($version !== TTP_VERSION) fail("pack version $version");
  $r = new TtpReader($data, [], []);
  $r->p = 8;
  $heads = [];
  for ($n = $r->v(), $i = 0; $i < $n; $i++) {
    $m = $r->v();
    $name = substr($data, $r->p, $m);
    $r->p += $m;
    $comp = ord($data[$r->p++]);
    $raw = $r->v();
    $stored = $r->v();
    $crc = unpack('V', $data, $r->p)[1];
    $r->p += 4;
    $heads[] = [$name, $comp, $raw, $stored, $crc];
  }
  $out = [];
  $p = $r->p;
  foreach ($heads as [$name, $comp, $rawLen, $stored, $crc]) {
    $body = substr($data, $p, $stored);
    $p += $stored;
    $raw = $comp === 1 ? inflate_add(inflate_init(ZLIB_ENCODING_RAW), $body, ZLIB_FINISH) : $body;
    if (strlen($raw) !== $rawLen || hexdec(hash('crc32b', $raw)) !== $crc) fail("section $name: broken");
    $out[$name] = $raw;
  }
  return [$kind, $out];
}

function ttp_read_strings($raw) {
  $r = new TtpReader($raw, [], []);
  $out = [];
  for ($n = $r->v(), $i = 0; $i < $n; $i++) { $m = $r->v(); $out[] = substr($raw, $r->p, $m); $r->p += $m; }
  return $out;
}

// a network file as the model ttp_read_feed gives
function ttp_decode_network($data) {
  [$kind, $sec] = ttp_read_file($data);
  if ($kind !== TTP_NETWORK) fail('not a network pack');
  $S = ttp_read_strings($sec['strings']);
  $spec = TTP_COLUMNS[TTP_NETWORK];
  $a = (new TtpReader($sec['agencies'], $spec['agencies'], $S))->all();
  $r = (new TtpReader($sec['routes'], $spec['routes'], $S))->all();
  $s = (new TtpReader($sec['stops'], $spec['stops'], $S))->all();
  $g = (new TtpReader($sec['segments'], $spec['segments'], $S))->all();
  $h = (new TtpReader($sec['shapes'], $spec['shapes'], $S))->all();
  $net = ['agencies' => [], 'routes' => [], 'stops' => [], 'shapes' => []];
  foreach ($a['id'] as $i => $x) $net['agencies'][$x] = ['name' => $a['name'][$i], 'url' => $a['url'][$i], 'timezone' => $a['timezone'][$i]];
  foreach ($r['id'] as $i => $x) {
    $net['routes'][$x] = ['agency' => $r['agency'][$i] === null ? '' : $a['id'][$r['agency'][$i]]];
    foreach (['short', 'long', 'mode', 'color', 'textColor', 'flags', 'url'] as $c) $net['routes'][$x][$c] = $r[$c][$i];
  }
  foreach ($s['id'] as $i => $x) {
    $net['stops'][$x] = ['name' => $s['name'][$i], 'lat' => $s['lat'][$i], 'lon' => $s['lon'][$i],
      'parent' => $s['parent'][$i] === null ? '' : $s['id'][$s['parent'][$i]], 'kind' => $s['kind'][$i],
      'platform' => $s['platform'][$i], 'zone' => $s['zone'][$i], 'aswNode' => $s['aswNode'][$i], 'aswStop' => $s['aswStop'][$i]];
  }
  $segs = [];
  $p = 0;
  foreach ($g['points'] as $n) {
    $seg = '';
    for ($i = $p; $i < $p + $n; $i++) $seg .= pack('ll', $g['lat'][$i], $g['lon'][$i]);
    $segs[] = $seg;
    $p += $n;
  }
  $p = 0;
  foreach ($h['id'] as $i => $x) {
    $net['shapes'][$x] = array_map(fn($k) => $segs[$k], array_slice($h['segment'], $p, $h['segments'][$i]));
    $p += $h['segments'][$i];
  }
  return $net;
}

// a timetable file into $tm (a model, maybe holding trips already: alike ones join their days), its days as of $start;
// $keep(DateTime) says which of its days to take. Returns its meta.
function ttp_decode_timetable_into(&$tm, &$index, $data, $net, $start, $keep, $rename = []) {
  [$kind, $sec] = ttp_read_file($data);
  if ($kind !== TTP_TIMETABLE) fail('not a timetable pack');
  $meta = json_decode($sec['meta'], true);
  $S = ttp_read_strings($sec['strings']);
  $spec = TTP_COLUMNS[TTP_TIMETABLE];
  $first = ttp_date($meta['first']);
  $shift = ttp_shifter($first, $meta['days'], $start, $tm['days'], $keep);
  $cal = array_map(fn($b) => unpack('P', str_pad($b, 8, "\0"))[1], (new TtpReader($sec['calendars'], $spec['calendars'], $S))->all()['masks']);
  $q = (new TtpReader($sec['sequences'], $spec['sequences'], $S))->all();
  $pr = (new TtpReader($sec['profiles'], $spec['profiles'], $S))->all();
  $tr = (new TtpReader($sec['trips'], $spec['trips'], $S))->all();
  $ru = (new TtpReader($sec['runs'], $spec['runs'], $S))->all();
  $rt = ttp_ids($net['routes']);
  $st = ttp_ids($net['stops']);
  $sh = ttp_ids($net['shapes']);
  // (sequences and profiles as offsets into their columns: a trip's stops are built when it is read)
  $seqAt = [];
  $p = 0;
  foreach ($q['stops'] as $i => $n) { $seqAt[$i] = $p; $p += $n; }
  $profAt = [];
  $rp = $dp = 0;
  foreach ($pr['sequence'] as $pi => $si) { $n = $q['stops'][$si]; $profAt[$pi] = [$rp, $dp]; $rp += $n - 1; $dp += $n; }
  $units = $meta['units'];
  $idOf = fn($k) => $tr['idKind'][$k] === 1 ? "{$tr['idLine'][$k]}_{$tr['idNumber'][$k]}_{$tr['idDate'][$k]}" : $tr['idText'][$k];
  foreach ($tr['profile'] as $k => $pi) {
    $days = $shift($cal[$tr['calendar'][$k]]);
    if (!$days) continue;
    $si = $pr['sequence'][$pi];
    $route = $rt[$q['route'][$si]];
    $shape = $q['shape'][$si] === null ? '' : $sh[$q['shape'][$si]];
    $shape = $rename[$shape] ?? $shape;
    $u = $units[(string)$net['routes'][$route]['mode']];
    [$rp, $dp] = $profAt[$pi];
    $t = $tr['start'][$k] * $u;
    $calls = [];
    for ($i = 0, $n = $q['stops'][$si], $j = $seqAt[$si]; $i < $n; $i++, $j++) {
      if ($i) $t += $pr['run'][$rp + $i - 1] * $u;
      $arr = $t;
      $t += $pr['dwell'][$dp + $i] * $u;
      $calls[] = [$st[$q['stop'][$j]], $arr, $t, $q['flags'][$j], $q['headsign'][$j], $q['icons'][$j], $q['bikes'][$j], $q['dist'][$j]];
    }
    $f = $tr['flags'][$k];
    ttp_merge_trip($tm, $index, [$idOf($k), $route, $shape, $tr['headsign'][$k], $tr['block'][$k], $f & 1, $f >> 1 & 3, $f >> 3 & 3,
      $f >> 5 & 1, $tr['icons'][$k], $days], $calls);
  }
  unset($q, $pr, $seqAt, $profAt);
  $ri = $si = $ti = 0;
  foreach ($ru['calendar'] as $c => $ci) {
    $runs = [];
    for ($j = 0; $j < $ru['runs'][$c]; $j++, $ri++) {
      $stretches = [];
      for ($x = 0; $x < $ru['stretches'][$ri]; $x++, $si++) $stretches[] = [$ru['stretchTrips'][$si], $ru['stretchDepot'][$si],
        $ru['stretchDepotIn'][$si], $ru['stretchDigit'][$si]];
      $m = array_sum(array_column($stretches, 0));
      $ids = [];
      for ($x = 0; $x < $m; $x++, $ti++) $ids[] = $idOf($ru['trip'][$ti]);
      $r = ['stretches' => $stretches, 'trips' => $ids];
      foreach (['mode', 'group', 'number', 'depot', 'digit', 'night', 'order', 'stitches', 'evidence'] as $name) $r[$name] = $ru[$name][$ri];
      $runs[] = ['mode' => $r['mode'], 'group' => $r['group'], 'number' => $r['number'], 'depot' => $r['depot'], 'digit' => $r['digit'],
        'night' => $r['night'], 'order' => $r['order'], 'stitches' => $r['stitches'], 'evidence' => $r['evidence'],
        'stretches' => $stretches, 'trips' => $ids];
    }
    $days = $shift($cal[$ci]);
    if ($days) $tm['runs'][] = ['days' => $days, 'runs' => $runs];
  }
  return $meta;
}

// [old shape id => its id in the merged network]: the new feed's id of the same geometry (the first in id order); an
// id the new feed gives another geometry becomes "<id>~<crc32 of its geometry>"; else it stays
function ttp_shape_rename($oldNet, $net) {
  $byGeo = [];
  foreach (ttp_ids($net['shapes']) as $sid) {
    $g = implode('', array_map(fn($x) => pack('N', strlen($x)) . $x, $net['shapes'][$sid]));
    if (!isset($byGeo[$g])) $byGeo[$g] = $sid;
  }
  $out = [];
  foreach ($oldNet['shapes'] as $sid => $segs) {
    $sid = (string)$sid;
    $g = implode('', array_map(fn($x) => pack('N', strlen($x)) . $x, $segs));
    if (isset($byGeo[$g])) {
      if ($byGeo[$g] !== $sid) $out[$sid] = $byGeo[$g];
    } elseif (isset($net['shapes'][$sid])) {
      $text = implode(';', array_map(fn($seg) => implode(',', array_values(unpack('l*', $seg))), $segs));
      $out[$sid] = explode('~', $sid)[0] . '~' . hash('crc32b', $text);
    }
  }
  return $out;
}

// a function: a mask over $n0 days from $first as one over $n days from $start, the days $keep takes only
function ttp_shifter($first, $n0, $start, $n, $keep) {
  $map = [];
  for ($i = 0; $i < $n0; $i++) {
    $d = (clone $first)->modify("+$i day");
    $j = (int)$start->diff($d)->format('%r%a');
    if ($j >= 0 && $j < $n && $keep($d)) $map[$i] = $j;
  }
  return function ($m) use ($map) {
    $out = 0;
    foreach ($map as $i => $j) if ($m >> $i & 1) $out |= 1 << $j;
    return $out;
  };
}

// a trip's identity: every field but its days (its profile holds its sequence, stops and times)
function ttp_trip_key($t) {
  return md5(pack('N', $t[TTP_T_ID]) . $t[TTP_T_PROF] . pack('NNNNNNNN', $t[TTP_T_START], $t[TTP_T_HEAD], $t[TTP_T_BLOCK],
    $t[TTP_T_DIR], $t[TTP_T_WHEEL], $t[TTP_T_BIKES], $t[TTP_T_EXC], $t[TTP_T_ICONS]), true);
}

// a trip into the merged model: one alike (every field, its stops and times) joins its days
function ttp_merge_trip(&$tm, &$index, $f, $calls) {
  $n = count($tm['trips']);
  ttp_add_trip($tm, $f, $calls);
  $t = $tm['trips'][$n];
  $key = ttp_trip_key($t);
  if (isset($index[$key])) {
    array_pop($tm['trips']);
    $tm['trips'][$index[$key]][TTP_T_DAYS] |= $t[TTP_T_DAYS];
  } else $index[$key] = $n;
}

// The month: the old timetable's days from the window's start (today less TTP_KEEP_DAYS) to the day before the new
// feed's first, then the new feed's days; the network the new feed's with what only the kept old trips use. The old
// days are added into the new feed's model ($tm, taken), after its own trips and chainings: one model in memory.
function ttp_merge($oldNet, $oldData, $net, &$tm, $today) {
  $oldMeta = json_decode(ttp_read_file($oldData)[1]['meta'], true);
  $oldFirst = ttp_date($oldMeta['first']);
  $from = (clone $today)->modify('-' . TTP_KEEP_DAYS . ' day');
  $start = max($from, $oldFirst);
  if ($tm['first'] < $start) $start = clone $tm['first'];
  $end = (clone $tm['first'])->modify('+' . ($tm['days'] - 1) . ' day');
  $n = (int)$start->diff($end)->days + 1;
  if ($n > TTP_MAX_DAYS) fail("a merged window of $n days: at most " . TTP_MAX_DAYS);
  $off = (int)$start->diff($tm['first'])->days;
  $upto = $tm['first'];
  $m = &$tm;  // (in place: a copy would hold the model twice)
  $m['first'] = $start;
  $m['days'] = $n;
  $index = [];
  foreach ($m['trips'] as $k => $t) {
    $m['trips'][$k][TTP_T_DAYS] = $t[TTP_T_DAYS] << $off;
    $index[ttp_trip_key($m['trips'][$k])] = $k;
  }
  foreach ($m['runs'] as $k => $c) $m['runs'][$k]['days'] = $c['days'] << $off;
  $newSources = $m['sources'];
  // (PID numbers a line's shapes anew in each feed: an old shape is the new feed's of the same geometry)
  $rename = ttp_shape_rename($oldNet, $net);
  $shapes = [];
  foreach ($oldNet['shapes'] as $k => $v) $shapes[$rename[(string)$k] ?? (string)$k] = $v;
  ttp_decode_timetable_into($m, $index, $oldData, $oldNet, $start, fn($d) => $d < $upto, $rename);
  unset($index);
  gc_mem_caches();
  $oldNet['shapes'] = $shapes;
  unset($shapes);
  $m['sources'] = array_merge(array_values(array_filter($oldMeta['sources'], fn($x) => empty($x['layout']))), $newSources);
  // the network: what the merged trips use, the new feed's where both have it
  $used = ['routes' => [], 'shapes' => [], 'stops' => []];
  $ML = $m['text']->list;
  foreach ($m['seqs'] as $key => $_) {
    [$route, $shape, $calls] = ttp_seq($m, $key);
    $used['routes'][$route] = true;
    if ($shape !== '') $used['shapes'][$shape] = true;
    foreach ($calls as $c) $used['stops'][$c[0]] = true;
  }
  $mnet = ['agencies' => [], 'routes' => [], 'stops' => [], 'shapes' => []];
  foreach (['routes', 'shapes', 'stops'] as $part) {
    foreach ([$oldNet, $net] as $src) foreach ($src[$part] as $k => $v) {
      if (isset($used[$part][(string)$k]) || ($part === 'stops' && isset($net['stops'][(string)$k]))) $mnet[$part][(string)$k] = $v;
    }
  }
  foreach ($mnet['stops'] as $k => $v) {
    $p = $v['parent'];
    if ($p !== '' && !isset($mnet['stops'][$p])) $mnet['stops'][$p] = $net['stops'][$p] ?? $oldNet['stops'][$p];
  }
  $parents = [];
  foreach ($mnet['stops'] as $v) if ($v['parent'] !== '') $parents[$v['parent']] = true;
  foreach (array_keys($mnet['stops']) as $k) if (!isset($used['stops'][(string)$k]) && !isset($parents[(string)$k])) unset($mnet['stops'][$k]);
  $ags = [];
  foreach ($mnet['routes'] as $r) $ags[$r['agency']] = true;
  foreach ([$oldNet, $net] as $src) foreach ($src['agencies'] as $k => $v) if (isset($ags[(string)$k])) $mnet['agencies'][(string)$k] = $v;
  return [$mnet, $m];
}

// The night's pack in the archive's folder: the feed (its whole window) with the trams' runs (the archive's orders to
// borrow; none where the site's data lacks truth.json), merged into the last night's timetable when there is one; the
// previous files removed. Returns index.json's `pack` entry.
function ttp_nightly($dir, $zip, $prev, $today, $data = null) {
  // (the whole feed: ~260 MB of PHP's own, measured on PID's of 2026-12-09; the host's limit may be 512 MB)
  $lim = trim((string)ini_get('memory_limit'));
  $bytes = (int)$lim * (['g' => 1 << 30, 'm' => 1 << 20, 'k' => 1 << 10][strtolower(substr($lim, -1))] ?? 1);
  if ($bytes > 0 && $bytes < 512 << 20) @ini_set('memory_limit', '512M');
  $t0 = microtime(true);
  gc_collect_cycles();
  gc_mem_caches();  // (what the cut and the archive's step before held)
  $mem = [];
  $at = function ($what) use (&$mem) {
    gc_collect_cycles();
    gc_mem_caches();  // (PHP keeps freed blocks, and its memory_limit counts them: give them back between the steps)
    $p = memory_get_peak_usage(true);
    $GLOBALS['ttp_peak'] = max($GLOBALS['ttp_peak'] ?? 0, $p);  // (the run's highest, for timetable.php's last line)
    $mem[] = sprintf('%s %.0f', $what, $p / 1e6);
    if (function_exists('memory_reset_peak_usage')) memory_reset_peak_usage();
  };
  $at('before');
  [$net, $tm] = ttp_read_feed($zip);
  $at('read');
  $data = $data ?? __DIR__ . '/data';
  if (is_file("$data/truth.json")) ttp_tram_runs($tm, $net, glob("$dir/*.order.json") ?: [], $data);
  else fwrite(STDERR, "timetable.php: no $data/truth.json: the pack has no tram runs\n");
  $at('runs');
  if ($prev && is_file("$dir/{$prev['timetable']}") && is_file("$dir/{$prev['network']}")) {
    $old = file_get_contents("$dir/{$prev['timetable']}");
    $oldNet = ttp_decode_network(file_get_contents("$dir/{$prev['network']}"));
    [$net, $tm] = ttp_merge($oldNet, $old, $net, $tm, ttp_date(str_replace('-', '', $today)));
    unset($old, $oldNet);
    $at('merge');
  }
  [$n, $t] = ttp_pack($net, $tm, $dir, date('c'));
  $at('write');
  foreach (array_merge(glob("$dir/network-*.ttp") ?: [], glob("$dir/timetable-*.ttp") ?: []) as $f) {
    if (!in_array(basename($f), [$n, $t], true)) @unlink($f);
  }
  $out = ['network' => $n, 'timetable' => $t, 'first' => $tm['first']->format('Ymd'), 'days' => $tm['days'],
    'bytes' => filesize("$dir/$n") + filesize("$dir/$t"), 'seconds' => round(microtime(true) - $t0, 1),
    'memory' => (int)max($GLOBALS['ttp_peak'] ?? 0, memory_get_peak_usage(true))];  // (the run's highest, as printed)
  echo "pack: $n, $t ({$out['bytes']} bytes, {$out['seconds']} s; peak MB by step: " . implode(', ', $mem) . ")\n";
  return $out;
}

// both files into $dir: their names
function ttp_pack($net, $tm, $dir, $created) {
  $ns = ttp_encode_network($net);
  $ncrc = ttp_crc($ns);
  $nname = "network-$ncrc.ttp";
  $ts = ttp_encode_timetable($tm, $net, $ncrc, $created);
  $tname = 'timetable-' . $tm['first']->format('Ymd') . "-{$tm['days']}-" . ttp_crc($ts) . '.ttp';
  if (!is_dir($dir) && !mkdir($dir, 0755, true)) fail("cannot make $dir");
  foreach ([[$nname, $ns, TTP_NETWORK], [$tname, $ts, TTP_TIMETABLE]] as [$name, $secs, $kind]) {
    file_put_contents("$dir/$name.part", ttp_file($kind, $secs));
    rename("$dir/$name.part", "$dir/$name");
  }
  return [$nname, $tname];
}

function ttp_main($argv) {
  $args = [];
  $opts = ['layout' => [], 'today' => date('Y-m-d'), 'created' => date('c'), 'data' => __DIR__ . '/data'];
  for ($i = 1; $i < count($argv); $i++) {
    $a = $argv[$i];
    if ($a === '--no-runs') { $opts['no-runs'] = true; continue; }
    if (strncmp($a, '--', 2) === 0) {
      $v = $argv[++$i] ?? fail("$a needs a value");
      if ($a === '--layout') $opts['layout'][] = $v; else $opts[substr($a, 2)] = $v;
    } else $args[] = $a;
  }
  if (($args[0] ?? '') !== 'pack' || count($args) !== 2 || !isset($opts['out'])) {
    fwrite(STDERR, "usage: php timetable_pack.php pack FEED.zip --out DIR [--first YYYY-MM-DD] [--days N] [--layout ORDER.json ...] [--into OLD.ttp --today YYYY-MM-DD] [--created ISO] [--data DIR] [--no-runs]\n");
    exit(2);
  }
  [$net, $tm] = ttp_read_feed($args[1], $opts['first'] ?? null, isset($opts['days']) ? (int)$opts['days'] : null);
  if (empty($opts['no-runs'])) ttp_tram_runs($tm, $net, $opts['layout'], $opts['data']);
  if (isset($opts['into'])) {
    $old = file_get_contents($opts['into']);
    $meta = json_decode(ttp_read_file($old)[1]['meta'], true);
    $oldNet = ttp_decode_network(file_get_contents(dirname($opts['into']) . "/network-{$meta['network']}.ttp"));
    [$net, $tm] = ttp_merge($oldNet, $old, $net, $tm, ttp_date(str_replace('-', '', $opts['today'])));
  }
  foreach (ttp_pack($net, $tm, $opts['out'], $opts['created']) as $n) echo "$n: " . filesize("{$opts['out']}/$n") . " bytes\n";
}

if (isset($argv[0]) && realpath($argv[0]) === realpath(__FILE__)) ttp_main($argv);
