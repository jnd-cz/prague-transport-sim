<?php
// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable archive on the web host (#1201): tools/deploy.py uploads this as /timetable.php on every target, and
// the host's scheduled task runs it from the command line once a night, after PID publishes its feed (about 04:10):
//
//   php timetable.php update [--dir DIR] [--url URL] [--today YYYY-MM-DD]   download PID's zip, add its cut, prune
//   php timetable.php add FEED.zip [--dir DIR] [--today YYYY-MM-DD]          the same for a zip on disk
//   php timetable.php cut FEED.zip OUT.zip                                    only the trams' cut (the tests)
//   --dry-run (update, add): on a copy of the archive, the download taken even when unchanged; says what would be added
//   and removed, the time and the peak memory, and leaves the archive as it was. --data DIR: the site's data (runs).
//
// Over HTTP it answers only its keeper (#1210): GET timetable.php?key=<the contents of timetables/.key> runs an update,
// a dry run unless &run=1 (&today=YYYY-MM-DD for the window), and prints what the command line would; the feed from
// timetables/.url where the keeper put another address there (a test's local server). Without the key
// file (the maintainer puts it there; dot files are denied to the web) or with another key: 404, as before. The page
// reads the archive's files as they are (timetables/ beside it).
//   index.json              every version kept: its days, each day's signature (its trips and their stop times),
//                           whether its cut and its order are kept
//   <start>-<end>-<crc>.zip the trams' cut of a feed: src/tramFeed.js's rule and text, so the name is the one the page
//                           gives the same feed (src/timetables.js keepTimetable)
//   <name>.order.json       the feed's release day as rule 1 cuts it (src/gtfsRuns.js pieces): lists of trip ids.
//                           PID lays out run by run only the day type a feed is released on (#985): another day
//                           borrows its run order from the order holding the most of its trips (#1201).
//   network-<crc>.ttp, timetable-<first>-<days>-<crc>.ttp   the timetable pack (#1210, tools/timetable_pack.php): the
//                           month's timetable of every mode with the trams' runs, merged each night; index.json's `pack`
// Kept: the newest cut; the fewest further cuts that give every day of the last KEEP_DAYS days and later its own
// timetable (the newest version's signature of that day); the orders of the last KEEP_DAYS days, of every kept cut,
// and the newest one released on each day of the week. Only PHP's zlib and hash are used (no zip extension).

const URL_DEFAULT = 'https://data.pid.cz/PID_GTFS.zip';
const MAX_ZIP = 300000000;   // bytes of a download (PID's zip: 52 MB)
const KEEP_DAYS = 31;        // days back that keep their own timetable
const CHUNK = 1048576;
const FILES = ['feed_info.txt', 'agency.txt', 'routes.txt', 'trips.txt', 'stop_times.txt', 'stops.txt', 'calendar.txt',
  'calendar_dates.txt', 'shapes.txt'];  // (the cut zip's order, as tools/tram_feed.py and src/tramFeed.js write it)
const WEEKDAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];

date_default_timezone_set('Europe/Prague');
if (!defined('STDERR')) define('STDERR', fopen('php://output', 'w'));  // (over HTTP: errors go to the page)

function fail($what) {
  fwrite(STDERR, "timetable.php: $what\n");
  exit(1);
}

// ------------------------------------------------------------------ the zip, read with zlib alone
function zip_entries($path) {
  $f = fopen($path, 'rb');
  if (!$f) fail("cannot open $path");
  $size = filesize($path);
  $tail = min($size, 65557);
  fseek($f, $size - $tail);
  $buf = fread($f, $tail);
  $p = strrpos($buf, "PK\x05\x06");
  if ($p === false) fail("$path: not a zip file");
  $e = unpack('vdisk/vcdisk/vn_here/vn/Vcd_size/Vcd_at', substr($buf, $p + 4, 16));
  fseek($f, $e['cd_at']);
  $cd = fread($f, $e['cd_size']);
  $out = [];
  $q = 0;
  for ($i = 0; $i < $e['n']; $i++) {
    if (substr($cd, $q, 4) !== "PK\x01\x02") fail("$path: a broken zip directory");
    $h = unpack('vmethod', substr($cd, $q + 10, 2)) + unpack('Vcomp', substr($cd, $q + 20, 4))
      + unpack('vnlen/vxlen/vclen', substr($cd, $q + 28, 6)) + unpack('Vlocal', substr($cd, $q + 42, 4));
    $name = substr($cd, $q + 46, $h['nlen']);
    fseek($f, $h['local'] + 26);
    $l = unpack('vn/vx', fread($f, 4));
    $out[preg_replace('#^.*/#', '', $name)] = ['method' => $h['method'], 'at' => $h['local'] + 30 + $l['n'] + $l['x'],
      'comp' => $h['comp'], 'path' => $path];
    $q += 46 + $h['nlen'] + $h['xlen'] + $h['clen'];
  }
  fclose($f);
  return $out;
}

// a CSV line's fields (quotes only where a field has them; no line breaks inside a field, as in PID's feed)
function fields($line) {
  if (strpos($line, '"') === false) return explode(',', $line);
  $out = [];
  $cur = '';
  $q = false;
  $n = strlen($line);
  for ($i = 0; $i < $n; $i++) {
    $c = $line[$i];
    if ($q) {
      if ($c === '"') {
        if ($i + 1 < $n && $line[$i + 1] === '"') { $cur .= '"'; $i++; } else $q = false;
      } else $cur .= $c;
    } elseif ($c === '"') $q = true;
    elseif ($c === ',') { $out[] = $cur; $cur = ''; } else $cur .= $c;
  }
  $out[] = $cur;
  return $out;
}

// each row of a CSV entry, streamed: $fn(fields, columns by name, the line as written with its \r); $onHeader(fields).
// The same lines as src/gtfsRuns.js eachRow: blank ones skipped, a byte-order mark dropped.
function each_row($entries, $name, $fn, $onHeader = null) {
  if (!isset($entries[$name])) return false;
  $e = $entries[$name];
  $f = fopen($e['path'], 'rb');
  fseek($f, $e['at']);
  $inf = null;
  if ($e['method'] === 8) $inf = inflate_init(ZLIB_ENCODING_RAW);
  elseif ($e['method'] !== 0) fail("$name: compression {$e['method']}");
  $left = $e['comp'];
  $rest = '';
  $cols = null;
  $first = true;
  while (true) {
    $done = $left <= 0;
    $chunk = '';
    if (!$done) {
      $raw = fread($f, min(CHUNK, $left));
      if ($raw === false || $raw === '') fail("$name: cut short");
      $left -= strlen($raw);
      $chunk = $inf ? inflate_add($inf, $raw, $left <= 0 ? ZLIB_FINISH : ZLIB_SYNC_FLUSH) : $raw;
      if ($chunk === false) fail("$name: broken deflate");
    }
    if ($first && $chunk !== '') {
      if (strncmp($chunk, "\xEF\xBB\xBF", 3) === 0) $chunk = substr($chunk, 3);
      $first = false;
    }
    $text = $rest . $chunk;
    $lines = explode("\n", $text);
    $rest = $done ? '' : array_pop($lines);
    foreach ($lines as $raw) {
      $line = substr($raw, -1) === "\r" ? substr($raw, 0, -1) : $raw;
      if (trim($line) === '') continue;
      if ($cols === null) {
        $head = fields($line);
        $cols = array_flip($head);
        if ($onHeader) $onHeader($head);
        continue;
      }
      $fn(fields($line), $cols, $raw);
    }
    if ($done) break;
  }
  fclose($f);
  return true;
}

function col($r, $c, $name) {
  return isset($c[$name]) && isset($r[$c[$name]]) ? $r[$c[$name]] : null;
}

function seconds($hms) {
  $p = explode(':', $hms);
  return (int)$p[0] * 3600 + (int)$p[1] * 60 + (int)($p[2] ?? 0);
}

// ------------------------------------------------------------------ the trams' cut (src/tramFeed.js tramCut)
// [files: name -> its text in a temporary stream, crc: of the texts joined by NUL (the page's name for the feed),
//  start, end, trips: id -> [service, dep, arr, sig] in the file's order (sig: a hash of its stop times),
//  services: service -> [calendar row or null, dates: YYYYMMDD -> 1 added / 2 removed]]
// The texts go to temporary files, not memory: the host's PHP may have little (the feed of 2026-12-09: 46 MB kept).
function tram_cut($zip) {
  $entries = zip_entries($zip);
  $files = [];
  $all = hash_init('crc32b');
  $keep = function ($name, $test) use ($entries, &$files, $all) {
    if (!isset($entries[$name])) return;
    $out = fopen('php://temp/maxmemory:1048576', 'w+b');
    $head = false;
    $buf = '';
    each_row($entries, $name, function ($r, $c, $raw) use ($test, $out, &$buf) {
      if (!$test($r, $c)) return;
      $buf .= $raw . "\n";
      if (strlen($buf) > CHUNK) { fwrite($out, $buf); $buf = ''; }
    }, function ($h) use ($out, &$head) { fwrite($out, implode(',', $h) . "\n"); $head = true; });
    fwrite($out, $buf);
    if (!$head) { fclose($out); return; }
    rewind($out);
    if ($files) hash_update($all, "\0");
    hash_update_stream($all, $out);
    $files[$name] = $out;
  };
  $routes = [];
  $agencies = [];
  $keep('routes.txt', function ($r, $c) use (&$routes, &$agencies) {
    if (col($r, $c, 'route_type') !== '0') return false;
    $routes[col($r, $c, 'route_id')] = true;
    $agencies[isset($c['agency_id']) ? (string)col($r, $c, 'agency_id') : ''] = true;
    return true;
  });
  $keep('agency.txt', function ($r, $c) use ($agencies) {
    return isset($agencies[isset($c['agency_id']) ? (string)col($r, $c, 'agency_id') : ''])
      || (count($agencies) === 1 && isset($agencies['']));
  });
  $trips = [];
  $services = [];
  $shapes = [];
  $keep('trips.txt', function ($r, $c) use ($routes, &$trips, &$services, &$shapes) {
    if (!isset($routes[col($r, $c, 'route_id')])) return false;
    $trips[col($r, $c, 'trip_id')] = [col($r, $c, 'service_id'), null, null, '', PHP_INT_MAX, -1];
    $services[col($r, $c, 'service_id')] = true;
    $shapes[isset($c['shape_id']) ? (string)col($r, $c, 'shape_id') : ''] = true;
    return true;
  });
  $stops = [];
  $keep('stop_times.txt', function ($r, $c, $raw = null) use (&$trips, &$stops) {
    $id = col($r, $c, 'trip_id');
    if (!isset($trips[$id])) return false;
    $stops[col($r, $c, 'stop_id')] = true;
    $t = &$trips[$id];
    $q = (int)col($r, $c, 'stop_sequence');
    if ($q < $t[4]) { $t[4] = $q; $t[1] = seconds(col($r, $c, 'departure_time')); }
    if ($q > $t[5]) { $t[5] = $q; $t[2] = seconds(col($r, $c, 'arrival_time')); }
    if ($t[3] === '') $t[3] = hash_init('crc32b');
    hash_update($t[3], implode(',', $r) . "\n");
    return true;
  });
  foreach ($trips as $id => $t) $trips[$id] = [$t[0], $t[1], $t[2], $t[3] === '' ? null : hash_final($t[3])];
  $parents = [];
  if (isset($entries['stops.txt'])) {
    each_row($entries, 'stops.txt', function ($r, $c) use ($stops, &$parents) {
      $p = col($r, $c, 'parent_station');
      if (isset($stops[col($r, $c, 'stop_id')]) && $p !== null && $p !== '') $parents[$p] = true;
    });
  }
  $keep('stops.txt', function ($r, $c) use ($stops, $parents) {
    $id = col($r, $c, 'stop_id');
    return isset($stops[$id]) || isset($parents[$id]);
  });
  $cal = [];
  $keep('calendar.txt', function ($r, $c) use ($services, &$cal) {
    $s = col($r, $c, 'service_id');
    if (!isset($services[$s])) return false;
    $row = ['start' => col($r, $c, 'start_date'), 'end' => col($r, $c, 'end_date')];
    foreach (WEEKDAYS as $w) $row[$w] = col($r, $c, $w) === '1';
    $cal[$s] = [$row, []];
    return true;
  });
  $keep('calendar_dates.txt', function ($r, $c) use ($services, &$cal) {
    $s = col($r, $c, 'service_id');
    if (!isset($services[$s])) return false;
    if (!isset($cal[$s])) $cal[$s] = [null, []];
    $cal[$s][1][col($r, $c, 'date')] = col($r, $c, 'exception_type') === '1' ? 1 : 2;
    return true;
  });
  $keep('shapes.txt', function ($r, $c) use ($shapes) { return isset($shapes[(string)col($r, $c, 'shape_id')]); });
  $start = $end = null;
  $keep('feed_info.txt', function ($r, $c) use (&$start, &$end) {
    $start = col($r, $c, 'feed_start_date') ?: null;
    $end = col($r, $c, 'feed_end_date') ?: null;
    return true;
  });
  return ['files' => $files, 'crc' => hash_final($all), 'start' => $start, 'end' => $end, 'trips' => $trips,
    'services' => $cal];
}

// the cut's name, as the page names the same feed: <start>-<end>-<crc32 of the files' texts joined by NUL>.zip
function cut_name($cut) {
  return "{$cut['start']}-{$cut['end']}-{$cut['crc']}.zip";
}

// a zip of the files (deflated, dated 2000-01-01, in FILES' order), streamed from their temporary files
function zip_write($files, $out) {
  $f = fopen("$out.part", 'w+b');
  if (!$f) fail("cannot write $out");
  $central = '';
  $at = 0;
  $date = ((2000 - 1980) << 9) | (1 << 5) | 1;
  $n = 0;
  foreach (FILES as $name) {
    if (!isset($files[$name])) continue;
    $in = $files[$name];
    rewind($in);
    fwrite($f, str_repeat("\0", 30) . $name);  // (the local header, written again once its sizes are known)
    $def = deflate_init(ZLIB_ENCODING_RAW, ['level' => 9]);
    $crc = hash_init('crc32b');
    $size = $comp = 0;
    while (!feof($in)) {
      $data = fread($in, CHUNK);
      if ($data === '' || $data === false) break;
      hash_update($crc, $data);
      $size += strlen($data);
      $z = deflate_add($def, $data, ZLIB_NO_FLUSH);
      $comp += strlen($z);
      fwrite($f, $z);
    }
    $z = deflate_add($def, '', ZLIB_FINISH);
    $comp += strlen($z);
    fwrite($f, $z);
    $common = pack('vvvvvVVVvv', 20, 0, 8, 0, $date, hexdec(hash_final($crc)), $comp, $size, strlen($name), 0);
    fseek($f, $at);
    fwrite($f, "PK\x03\x04" . $common);
    fseek($f, 0, SEEK_END);
    $central .= "PK\x01\x02" . pack('v', 20) . $common . pack('vvvVV', 0, 0, 0, 0, $at) . $name;
    $at += 30 + strlen($name) + $comp;
    $n++;
  }
  fwrite($f, $central);
  fwrite($f, "PK\x05\x06" . pack('vvvvVVv', 0, 0, $n, $n, strlen($central), $at, 0));
  fclose($f);
  rename("$out.part", $out);
}

// ------------------------------------------------------------------ days, signatures, the release day's order
function ymd_days($start, $end) {
  $out = [];
  $d = DateTime::createFromFormat('!Ymd', $start, new DateTimeZone('UTC'));
  $last = DateTime::createFromFormat('!Ymd', $end, new DateTimeZone('UTC'));
  for ($i = 0; $i < 400 && $d <= $last; $i++, $d->modify('+1 day')) $out[] = $d->format('Ymd');
  return $out;
}

function active_services($services, $ymd) {
  $wd = WEEKDAYS[(int)DateTime::createFromFormat('!Ymd', $ymd, new DateTimeZone('UTC'))->format('w')];
  $out = [];
  foreach ($services as $s => [$row, $dates]) {
    $on = $row !== null && $row['start'] <= $ymd && $ymd <= $row['end'] && $row[$wd];
    if (isset($dates[$ymd])) $on = $dates[$ymd] === 1;
    if ($on) $out[$s] = true;
  }
  return $out;
}

// each day of the feed: [signature, trips] (signature: a hash of its active trips with their stop times' hashes)
function day_signatures($cut) {
  $out = [];
  foreach (ymd_days($cut['start'], $cut['end']) as $ymd) {
    $on = active_services($cut['services'], $ymd);
    $ids = [];
    foreach ($cut['trips'] as $id => $t) if (isset($on[$t[0]]) && $t[3] !== null) $ids[] = "$id:{$t[3]}";
    sort($ids, SORT_STRING);
    $out[$ymd] = [hash('crc32b', implode("\n", $ids)), count($ids)];
  }
  return $out;
}

// rule 1 on the release day (src/gtfsRuns.js pieces): the active trips in file order, cut where time goes back or an
// inactive trip lies between; lists of trip ids
function release_order($cut) {
  $on = active_services($cut['services'], $cut['start']);
  $out = [];
  $cur = [];
  $last = null;
  $broken = false;
  foreach ($cut['trips'] as $id => $t) {
    if (!isset($on[$t[0]]) || $t[3] === null) { $broken = true; continue; }
    if ($cur && ($broken || $t[1] < $last)) { $out[] = $cur; $cur = []; }
    $broken = false;
    $cur[] = (string)$id;
    $last = $t[2];
  }
  if ($cur) $out[] = $cur;
  return $out;
}

// ------------------------------------------------------------------ the archive
function read_index($dir) {
  $p = "$dir/index.json";
  if (!is_file($p)) return ['format' => 1, 'source' => null, 'versions' => []];
  $j = json_decode(file_get_contents($p), true);
  if (!is_array($j) || !isset($j['versions'])) fail("$p: not an index");
  return $j;
}

function write_json($path, $value) {
  file_put_contents("$path.part", json_encode($value, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT) . "\n");
  rename("$path.part", $path);
}

function newest_first($a, $b) {
  return strcmp($b['start'], $a['start']) ?: strcmp($b['end'], $a['end']) ?: strcmp($b['name'], $a['name']);
}

// add a feed (a zip on disk) to the archive in $dir: its cut, its order, its days; returns its entry
function add_feed($dir, $zip, $meta = []) {
  $cut = tram_cut($zip);
  if (!isset($cut['files']['trips.txt']) || !$cut['start'] || !$cut['end']) fail("$zip: no trams or no feed_info.txt");
  $name = cut_name($cut);
  if (!is_file("$dir/$name")) zip_write($cut['files'], "$dir/$name");
  $order = substr($name, 0, -4) . '.order.json';
  if (!is_file("$dir/$order")) write_json("$dir/$order", ['name' => $name, 'day' => $cut['start'], 'pieces' => release_order($cut)]);
  $days = [];
  $trips = [];
  foreach (day_signatures($cut) as $ymd => [$sig, $n]) { $days[$ymd] = $sig; $trips[$ymd] = $n; }
  return ['name' => $name, 'start' => $cut['start'], 'end' => $cut['end'], 'bytes' => filesize("$dir/$name"),
    'added' => date('c'), 'days' => $days, 'trips' => $trips, 'zip' => true, 'order' => $order] + $meta;
}

// which cuts and orders stay (see the top); removes the others' files; returns the versions left
function prune($dir, $versions, $today) {
  usort($versions, 'newest_first');
  if (!$versions) return [];
  $from = (new DateTime($today))->modify('-' . KEEP_DAYS . ' days')->format('Ymd');
  // each day's own timetable: the newest version covering it
  $truth = [];
  foreach ($versions as $v) foreach ($v['days'] as $d => $sig) if ($d >= $from && !isset($truth[$d])) $truth[$d] = $sig;
  ksort($truth);
  $keep = [$versions[0]['name'] => true];
  $ok = [];
  foreach ($truth as $d => $sig) if (($versions[0]['days'][$d] ?? null) === $sig) $ok[$d] = true;
  $days = array_keys($truth);
  foreach ($days as $i => $d) {
    if (isset($ok[$d])) continue;
    $best = null;
    $bn = -1;
    foreach ($versions as $v) {  // (newest first: a tie keeps the newer)
      if (!$v['zip'] || ($v['days'][$d] ?? null) !== $truth[$d]) continue;
      $n = 0;
      for ($k = $i; $k < count($days) && ($v['days'][$days[$k]] ?? null) === $truth[$days[$k]]; $k++) $n++;
      if ($n > $bn) { $bn = $n; $best = $v; }
    }
    if (!$best) continue;  // (a day only a removed cut gave: not to be had again)
    $keep[$best['name']] = true;
    foreach ($best['days'] as $e => $sig) if (($truth[$e] ?? null) === $sig) $ok[$e] = true;
  }
  $weekday = [];
  $out = [];
  foreach ($versions as $v) {
    $zip = $v['zip'] && isset($keep[$v['name']]);
    $wd = DateTime::createFromFormat('!Ymd', $v['start'], new DateTimeZone('UTC'))->format('w');
    $order = $v['order'] && ($zip || $v['start'] >= $from || !isset($weekday[$wd]));
    if ($v['order']) $weekday[$wd] = true;
    if ($v['zip'] && !$zip) @unlink("$dir/{$v['name']}");
    if ($v['order'] && !$order) @unlink("$dir/{$v['order']}");
    if (!$zip && !$order) continue;
    $v['zip'] = $zip;
    $v['order'] = $order ? $v['order'] : null;
    $out[] = $v;
  }
  return $out;
}

function add_and_prune($dir, $zip, $today, $meta, $source = null, $data = null) {
  if (!is_dir($dir) && !mkdir($dir, 0755, true)) fail("cannot make $dir");
  $lock = fopen("$dir/.lock", 'c');
  if (!$lock || !flock($lock, LOCK_EX)) fail('lock');
  $index = read_index($dir);
  $v = add_feed($dir, $zip, $meta);
  $versions = array_values(array_filter($index['versions'], function ($x) use ($v) { return $x['name'] !== $v['name']; }));
  $old = null;
  foreach ($index['versions'] as $x) if ($x['name'] === $v['name']) $old = $x;
  if ($old) $v['added'] = $old['added'];
  $versions[] = $v;
  $index['versions'] = prune($dir, $versions, $today);
  // the timetable pack (#1210): the feed's days with the trams' runs, merged into the month's timetable
  require_once __DIR__ . '/timetable_pack.php';
  $index['pack'] = ttp_nightly($dir, $zip, $index['pack'] ?? null, $today, $data);
  if ($source !== null) $index['source'] = $source;
  $index['updated'] = date('c');
  write_json("$dir/index.json", $index);
  $kept = array_sum(array_map(function ($x) { return $x['zip'] ? 1 : 0; }, $index['versions']));
  echo "{$v['name']}: " . count($v['days']) . " days, " . count(json_decode(file_get_contents("$dir/{$v['order']}"), true)['pieces'])
    . " pieces on {$v['start']}; the archive keeps $kept cuts, " . count($index['versions']) . " versions\n";
  flock($lock, LOCK_UN);
}

// download $url into $dir/.incoming.zip unless it is the one last added (by its Last-Modified, ETag, then hash)
function download($dir, $url, $source) {
  $head = ['User-Agent: prague-transport-sim timetable archive'];
  if (!empty($source['lastModified'])) $head[] = "If-Modified-Since: {$source['lastModified']}";
  if (!empty($source['etag'])) $head[] = "If-None-Match: {$source['etag']}";
  $ctx = stream_context_create(['http' => ['header' => implode("\r\n", $head), 'timeout' => 120, 'ignore_errors' => true]]);
  $in = @fopen($url, 'rb', false, $ctx);
  if (!$in) fail("cannot reach $url");
  $meta = stream_get_meta_data($in);
  $headers = $meta['wrapper_data'] ?? [];
  $status = 0;
  $lm = $etag = null;
  foreach ($headers as $h) {
    if (preg_match('#^HTTP/\S+\s+(\d+)#', $h, $m)) $status = (int)$m[1];
    elseif (stripos($h, 'Last-Modified:') === 0) $lm = trim(substr($h, 14));
    elseif (stripos($h, 'ETag:') === 0) $etag = trim(substr($h, 5));
  }
  if ($status === 304) { fclose($in); return null; }
  if ($status !== 200) fail("$url: HTTP $status");
  if (!is_dir($dir) && !mkdir($dir, 0755, true)) fail("cannot make $dir");
  $out = fopen("$dir/.incoming.zip", 'wb');
  $n = stream_copy_to_stream($in, $out, MAX_ZIP + 1);
  fclose($in);
  fclose($out);
  if ($n === false || $n > MAX_ZIP) fail("$url: no zip or over " . MAX_ZIP . " bytes");
  $sha = hash_file('sha256', "$dir/.incoming.zip");
  $src = ['url' => $url, 'lastModified' => $lm, 'etag' => $etag, 'sha256' => $sha, 'bytes' => $n, 'fetched' => date('c')];
  if (!empty($source['sha256']) && $source['sha256'] === $sha) return [null, $src];
  return ["$dir/.incoming.zip", $src];
}

// a dry run's copy of the archive (its own folder inside it, a dot one: hidden from the web)
function dry_copy($dir) {
  $work = "$dir/.dry-" . getmypid();
  if (!is_dir($work) && !mkdir($work, 0755, true)) fail("cannot make $work");
  foreach (is_dir($dir) ? scandir($dir) : [] as $f) {
    if ($f[0] === '.' || !is_file("$dir/$f")) continue;
    if (!copy("$dir/$f", "$work/$f")) fail("cannot copy $f");
  }
  return $work;
}

// what a dry run would have done: the files it would add and remove; then its copy goes
function dry_report($dir, $work) {
  $list = fn($d) => array_values(array_filter(is_dir($d) ? scandir($d) : [], fn($f) => $f[0] !== '.' && is_file("$d/$f")));
  $before = $list($dir);
  $after = $list($work);
  foreach (array_diff($after, $before) as $f) echo "would add    $f (" . filesize("$work/$f") . " bytes)\n";
  foreach (array_diff($before, $after) as $f) echo "would remove $f\n";
  foreach (array_intersect($after, $before) as $f) if (md5_file("$work/$f") !== md5_file("$dir/$f")) echo "would change $f\n";
  foreach ($list($work) as $f) unlink("$work/$f");
  foreach (scandir($work) as $f) if ($f !== '.' && $f !== '..') @unlink("$work/$f");
  rmdir($work);
  echo "dry run: the archive is as it was\n";
}

function main($argv) {
  $t0 = microtime(true);
  $args = [];
  $opts = ['dir' => __DIR__ . '/timetables', 'url' => URL_DEFAULT, 'today' => date('Y-m-d'), 'data' => __DIR__ . '/data'];
  for ($i = 1; $i < count($argv); $i++) {
    if ($argv[$i] === '--dry-run') $opts['dry-run'] = true;
    elseif (strncmp($argv[$i], '--', 2) === 0) $opts[substr($argv[$i], 2)] = $argv[++$i] ?? fail("{$argv[$i]} needs a value");
    else $args[] = $argv[$i];
  }
  $cmd = $args[0] ?? '';
  $dry = !empty($opts['dry-run']);
  $real = $opts['dir'];
  if ($dry && ($cmd === 'add' || $cmd === 'update')) $opts['dir'] = dry_copy($real);
  if ($cmd === 'cut' && count($args) === 3) {
    $cut = tram_cut($args[1]);
    zip_write($cut['files'], $args[2]);
    echo cut_name($cut), "\n";
  } elseif ($cmd === 'add' && count($args) === 2) {
    add_and_prune($opts['dir'], $args[1], $opts['today'], [], null, $opts['data']);
  } elseif ($cmd === 'update' && count($args) === 1) {
    $index = read_index($opts['dir']);
    $got = download($opts['dir'], $opts['url'], $dry ? [] : ($index['source'] ?? []));  // (a dry run takes it anyway)
    if ($got === null) { echo "unchanged (304)\n"; return; }
    [$zip, $src] = $got;
    if ($zip === null) {
      $index['source'] = $src;
      write_json("{$opts['dir']}/index.json", $index);
      echo "unchanged (the same zip)\n";
      return;
    }
    printf("downloaded %.1f MB in %.1f s\n", $src['bytes'] / 1e6, microtime(true) - $t0);
    add_and_prune($opts['dir'], $zip, $opts['today'], ['released' => $src['lastModified']], $src, $opts['data']);
    @unlink($zip);
  } else {
    fwrite(STDERR, "usage: php timetable.php update|add FEED.zip|cut FEED.zip OUT.zip [--dir DIR] [--url URL] [--today YYYY-MM-DD] [--data DIR] [--dry-run]\n");
    exit(2);
  }
  if ($cmd === 'add' || $cmd === 'update') printf("done in %.1f s, peak memory %.0f MB (PHP's memory_limit %s)\n", microtime(true) - $t0,
    max(memory_get_peak_usage(true), $GLOBALS['ttp_peak'] ?? 0) / 1e6, ini_get('memory_limit'));
  if ($dry && ($cmd === 'add' || $cmd === 'update')) dry_report($real, $opts['dir']);
}

// over HTTP: only with the key in timetables/.key (see the top), a dry run unless &run=1
function web_main() {
  $dir = __DIR__ . '/timetables';
  $key = is_file("$dir/.key") ? trim((string)file_get_contents("$dir/.key")) : '';
  if ($key === '' || !hash_equals($key, (string)($_GET['key'] ?? ''))) {
    http_response_code(404);
    exit;
  }
  header('Content-Type: text/plain; charset=utf-8');
  header('Cache-Control: no-store');
  header('X-Accel-Buffering: no');
  @set_time_limit(0);
  ignore_user_abort(true);
  while (ob_get_level()) ob_end_flush();
  ob_implicit_flush(true);
  $argv = ['timetable.php', 'update'];
  if (empty($_GET['run'])) $argv[] = '--dry-run';
  $url = is_file("$dir/.url") ? trim((string)file_get_contents("$dir/.url")) : '';  // (the keeper's other source: a test's)
  if ($url !== '') array_push($argv, '--url', $url);
  if (preg_match('/^\d{4}-\d{2}-\d{2}$/', (string)($_GET['today'] ?? ''))) array_push($argv, '--today', $_GET['today']);
  echo 'timetable.php ' . implode(' ', array_slice($argv, 1)) . ' (PHP ' . PHP_VERSION . ")\n";
  main($argv);
}

// (run as a script, or asked for over HTTP; tools/timetable_pack.php loads this file for its zip and CSV reading)
if (PHP_SAPI === 'cli') {
  if (isset($argv[0]) && realpath($argv[0]) === realpath(__FILE__)) main($argv);
} elseif (realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === realpath(__FILE__)) {
  web_main();
}
