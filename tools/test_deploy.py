# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/deploy.py against a fake FTP server in a temp folder: python -P -E tools/test_deploy.py"""
import base64
import ftplib
from functools import cache
import io
import itertools
import json
import os
import re
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

import brotli

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deploy  # noqa: E402
import review_sets  # noqa: E402
import reviews  # noqa: E402
import snapshot  # noqa: E402  (it sets up sys.stdout: before a test puts a StringIO there)

SOME = ["index.html", "src/main.js", "src/route.js", "data/MANIFEST.json"]
BUILD_REVIEW_INDEX = review_sets.build
TIMETABLE_INPUTS = deploy.TIMETABLE_INPUTS


class FakeFtp:
    """The FTP commands deploy.py uses, on a folder."""

    def __init__(self, root):
        self.root, self.log = root, []

    def _p(self, rel):
        return os.path.join(self.root, *rel.split("/"))

    def retrbinary(self, cmd, cb):
        self.log.append(("RETR", cmd.split(" ", 1)[1]))
        p = self._p(cmd.split(" ", 1)[1])
        if not os.path.exists(p):
            raise ftplib.error_perm("550 not found")
        cb(open(p, "rb").read())

    def storbinary(self, cmd, fh):
        rel = cmd.split(" ", 1)[1]
        if not os.path.isdir(os.path.dirname(self._p(rel))):
            raise ftplib.error_perm("550 no such directory")
        with open(self._p(rel), "wb") as out:
            shutil.copyfileobj(fh, out)
        self.log.append(("STOR", rel))

    def mkd(self, d):
        if os.path.isdir(self._p(d)):
            raise ftplib.error_perm("550 exists")
        os.mkdir(self._p(d))

    def delete(self, rel):
        if not os.path.exists(self._p(rel)):
            raise ftplib.error_perm("550 not found")
        os.remove(self._p(rel))
        self.log.append(("DELE", rel))

    def rename(self, a, b):
        if os.path.exists(self._p(b)):
            raise ftplib.error_perm("550 exists")  # (as some servers: the target goes first)
        os.rename(self._p(a), self._p(b))

    def rmd(self, d):
        os.rmdir(self._p(d))
        self.log.append(("RMD", d))

    def nlst(self, d):
        if not os.path.isdir(self._p(d)):
            raise ftplib.error_perm("550 no such directory")
        return [f"{d}/{n}" for n in os.listdir(self._p(d))]

    def quit(self):
        pass


def refusal(code, message):
    """The error a TLS handshake raises on a certificate OpenSSL refuses, as ssl fills it in."""
    e = ssl.SSLCertVerificationError(1, f"[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: {message}")
    e.verify_code, e.verify_message = code, message
    return e


class RefusedHost:
    """ftplib's own connection to a server whose certificate is refused: a socket pair in place of the network, and the
    handshake's answer given. `seen`: every command the server got; `hosts`: the name each handshake asked for."""

    def __init__(self, error):
        self.error, self.seen, self.hosts, self.contexts, self.threads = error, [], [], [], []

    def dial(self, *a, **kw):
        ours, theirs = socket.socketpair()
        self.threads.append(threading.Thread(target=self.serve, args=(theirs,), daemon=True))
        self.threads[-1].start()
        return ours

    def serve(self, sock):
        with sock, sock.makefile("rb") as lines:
            sock.sendall(b"220 ready\r\n")
            for line in lines:
                self.seen.append(line.decode().strip())
                sock.sendall(b"234 go on\r\n")

    def __enter__(self):
        def handshake(context, sock, *a, server_hostname=None, **kw):
            self.contexts.append(context)
            self.hosts.append(server_hostname)
            raise self.error

        self.patches = [mock.patch.object(ftplib.socket, "create_connection", self.dial),
                        mock.patch.object(ssl.SSLContext, "wrap_socket", handshake),
                        mock.patch.object(deploy.time, "sleep", side_effect=AssertionError("tried again"))]
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self.patches:
            p.stop()
        for t in self.threads:  # (each ends when the tool closes its connection)
            t.join(10)
            assert not t.is_alive(), "a connection left open"


MISMATCH = 62, "Hostname mismatch, certificate is not valid for 'ftp.example'."


class Stops(Exception):
    """The deploy dies here: its process or its machine, no answer to try again."""


class StopHost:
    """A host held in memory ({path: bytes}) that takes the deploy with it at its write number `stop`: before it, or half
    way through a file. `drop`: a write that is done, but whose answer is lost with the connection (#861)."""

    def __init__(self, files, stop=None, half=False, drop=None, watch=None):
        self.files, self.stop, self.half, self.drop, self.watch = files, stop, half, drop, watch
        self.writes, self.stors = 0, []

    def step(self, op, rel, do, part=None):
        self.writes += 1
        if self.writes == self.stop:
            if self.half and part:
                part()
            raise Stops(f"write {self.writes}: {op} {rel}")
        if self.watch:
            self.watch(op, rel, self.files)
        do()
        if self.writes == self.drop:
            raise EOFError()

    def retrbinary(self, cmd, cb):
        rel = cmd.split(" ", 1)[1]
        if rel not in self.files:
            raise ftplib.error_perm("550 not found")
        cb(self.files[rel])

    def storbinary(self, cmd, fh):
        rel, body = cmd.split(" ", 1)[1], fh.read()
        self.stors.append(rel)
        self.step("STOR", rel, lambda: self.files.update({rel: body}), lambda: self.files.update({rel: body[:len(body) // 2]}))

    def mkd(self, d):
        self.step("MKD", d, lambda: None)

    def delete(self, rel):
        if rel not in self.files:
            raise ftplib.error_perm("550 not found")
        self.step("DELE", rel, lambda: self.files.pop(rel))

    def rename(self, a, b):
        if a not in self.files or b in self.files:
            raise ftplib.error_perm("550 not found, or in the way")
        self.step("RNTO", b, lambda: self.files.update({b: self.files.pop(a)}))

    def nlst(self, d):
        return [r for r in self.files if r.startswith(d + "/")]

    def close(self):
        pass

    quit = close


class DeployTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # All these uploads read the same checkout (#1385). Share its Git metadata and compressed manifest,
        # never a fake host, the mutable timetable inputs, or the Git repository of test_git_reads_utf8.
        root, git, pack = deploy.ROOT, deploy.git, deploy.pack
        metadata, compressed = cache(git), cache(pack)

        def read_git(*args):
            return metadata(*args) if deploy.ROOT == root else git(*args)

        def packed(rels):
            if deploy.ROOT == root and rels == ["data/MANIFEST.json"]:
                return compressed(tuple(rels)).copy()
            return pack(rels)

        # (the code's packs: two small files here and the checkout's page. The real ones: CodePacks below)
        def small(root):
            with open(os.path.join(root, "index.html"), "rb") as fh:
                return {"index.html": fh.read(), f"src/pack-start.{'a' * 10}.js": b"start", f"src/pack-game.{'a' * 10}.js": b"game"}
        cls.enterClassContext(mock.patch.object(deploy.pack_code, "build", small))
        cls.enterClassContext(mock.patch.object(deploy, "git", read_git))
        cls.enterClassContext(mock.patch.object(deploy, "pack", packed))

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.server = os.path.join(self.tmp, "httpdocs")
        os.mkdir(self.server)
        cfg = os.path.join(self.tmp, "deploy.local.json")
        json.dump({"host": "ftp.example", "user": "u", "dir": "/httpdocs"}, open(cfg, "w"))
        # (the checkout's data as its manifest names it: a branch's unpublished rebuild stopped 9-11 of these, #891;
        # test_data_that_differs_from_its_manifest_stops_a_deploy holds the refusal)
        # The small SOME site omits the timetable inputs. Their tests stage both from local fixtures.
        # patch.dict on the real Windows environment drops empty GIT_CONFIG_VALUE_n keys on restore.
        env = dict(os.environ, TRAM_DEPLOY_PASSWORD="x", TRAM_DEPLOYS=os.path.join(self.tmp, "deploys"))
        self.patches = [mock.patch.object(deploy, "TIMETABLE_INPUTS", {}),
                        mock.patch.object(deploy, "CONFIG", cfg), mock.patch.object(deploy, "files", lambda: iter(SOME)),
                        mock.patch.object(deploy, "data_matches", lambda: True),
                        # (each target's last deploy is recorded for the overview, #1142: not in the machine's folder)
                        mock.patch.object(os, "environ", env)]
        for p in self.patches:
            p.start()
        # The index has its own tests. Fake-FTP cases use a stable, local index file.
        self.enterContext(mock.patch.object(review_sets, "build", return_value={"sets": [], "questions": []}))

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp)

    @mock.patch.object(deploy, "tag", lambda commit: "")  # the untagged fixture also runs on a release
    def test_a_deploy_records_itself_for_the_overview(self):
        self.run_deploy("--dry-run")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "deploys")))
        self.run_deploy()
        rec = json.load(open(os.path.join(self.tmp, "deploys", "test.json"), encoding="utf-8"))
        on = [os.path.join(b, f) for b, _, fs in os.walk(self.server) for f in fs if f != deploy.MANIFEST]
        self.assertEqual((rec["target"], rec["public"], rec["tag"], rec["deleted"]), ("test", False, None, 0))
        self.assertEqual((rec["files"], rec["bytes"]), (len(on), sum(os.path.getsize(p) for p in on)))
        self.assertEqual((rec["uploaded"], len(rec["commit"])), (rec["files"], 40))   # (a first deploy sends every file)
        self.assertEqual(rec["data"], json.load(open(os.path.join(self.server, "version.json"), encoding="utf-8"))["data"]["snapshot"])
        self.assertNotIn("ftp.example", json.dumps(rec))
        first = rec["bytes"]
        self.run_deploy()   # (nothing changed: version.json alone goes up, the site's size stays)
        rec = json.load(open(os.path.join(self.tmp, "deploys", "test.json"), encoding="utf-8"))
        self.assertEqual((rec["uploaded"], rec["uploadedBytes"]), (1, 0))
        self.assertLess(abs(rec["bytes"] - first), 8)

    def run_deploy(self, *args):
        self.ftp = FakeFtp(self.server)
        deploy.main(["--dirty", *args], connect=lambda cfg, pw: self.ftp)
        up = [r for op, r in self.ftp.log if op == "STOR"]
        # (a replaced file is deleted before its .part is renamed: not a removal)
        return up, [r for op, r in self.ftp.log if op == "DELE" and r + ".part" not in up]

    def test_password_from_netrc_by_its_own_name(self):
        # two users on one FTP host (the test site and the alpha, #350): each reads its own .netrc machine
        rc = os.path.join(self.tmp, "netrc")
        with open(rc, "w", newline="\n") as fh:
            fh.write("machine ftp.example login u password test-site\nmachine sim.8b.cz login a password alpha\n")
        real = deploy.netrc.netrc
        with mock.patch.dict(os.environ, {"TRAM_DEPLOY_PASSWORD": ""}), \
                mock.patch.object(deploy.netrc, "netrc", lambda: real(rc)):
            self.assertEqual(deploy.password({"host": "ftp.example", "user": "u"}), "test-site")
            self.assertEqual(deploy.password({"host": "ftp.example", "user": "a", "netrc": "sim.8b.cz"}), "alpha")
            # (a login that doesn't match the entry is not given its password)
            with mock.patch.object(deploy.sys, "stdin", None), self.assertRaises(SystemExit) as e:
                deploy.password({"host": "ftp.example", "user": "a"})
            self.assertIn("machine ftp.example login a", str(e.exception))
            # (the test site too: its host the server's own name, its password still under the old machine)
            conf = {"host": "srv1.hosting.example", "user": "u", "netrc": "ftp.example"}
            self.assertEqual(deploy.password(deploy.target(conf, None)), "test-site")

    def test_the_login_comes_after_the_certificate_and_its_name_are_checked(self):
        calls = []

        class Tls:
            def __init__(s, host, timeout, context):
                calls.append(host)
                self.assertEqual((context.verify_mode, context.check_hostname), (ssl.CERT_REQUIRED, True))

            def __getattr__(s, name):
                return lambda *a: calls.append((name, *a))

        with mock.patch.object(deploy.ftplib, "FTP_TLS", Tls):
            deploy.connect({"host": "ftp.example", "user": "u", "dir": "/httpdocs"}, "x")
        self.assertEqual(calls, ["ftp.example", ("auth",), ("login", "u", "x"), ("prot_p",), ("cwd", "/httpdocs")])

    def test_a_refused_certificate_stops_before_the_login_and_says_what_to_change(self):
        base = {"host": "ftp.example", "user": "u"}
        name = '"host" in deploy.local.json must be the server\'s own name, which its certificate covers'
        cases = [("no netrc", base, None, MISMATCH, [name, 'add "netrc": "ftp.example" to the top level'], ["stays"]),
                 ("netrc", {**base, "netrc": "site.example"}, None, MISMATCH, [name, '"netrc": "site.example" stays'], ["add"]),
                 ("a named target", {**base, "netrc": "site.example", "targets": {"b": {"user": "b"}}}, "b", MISMATCH,
                  [name, 'add "netrc": "ftp.example" to the target b'], ["stays"]),
                 ("an address", base, None, (64, "IP address mismatch, certificate is not valid for '192.0.2.1'."), [name], []),
                 # (not the name: the config is not what to change)
                 ("the issuer", base, None, (20, "unable to get local issuer certificate"),
                  ["unable to get local issuer certificate", "root certificates"], ["must be", "netrc"])]
        for what, conf, target, error, said, unsaid in cases:
            with self.subTest(what), RefusedHost(refusal(*error)) as host:
                with self.assertRaises(SystemExit) as e:
                    deploy.connect(deploy.target(conf, target), "secret")
                self.assertEqual((host.seen, host.hosts), (["AUTH TLS"], ["ftp.example"]), "no USER, no PASS")
                self.assertEqual((host.contexts[0].verify_mode, host.contexts[0].check_hostname), (ssl.CERT_REQUIRED, True))
                for s in said:
                    self.assertIn(s, str(e.exception))
                for s in unsaid:
                    self.assertNotIn(s, str(e.exception))
                self.assertNotIn("secret", str(e.exception))

    def test_every_run_of_the_tool_stops_on_a_refused_certificate(self):
        # each opens one connection per target (RefusedHost: a wait to try again fails the test)
        cfg = json.load(open(deploy.CONFIG))
        json.dump({**cfg, "targets": {"alpha": self.ALPHA}}, open(deploy.CONFIG, "w"))
        name = "reports/review/a.json"
        ours = {"sets": [{"file": name}], "questions": []}
        synced = []
        for args, n in ((["--dirty"], 1), (["--dirty", "--dry-run"], 1), (["--review-set", name], 1), (["--pull"], 2)):
            with self.subTest(args), RefusedHost(refusal(*MISMATCH)) as host, \
                    mock.patch.object(review_sets, "build", return_value=ours if "--review-set" in args else {"sets": [], "questions": []}), \
                    mock.patch.object(deploy, "digest", return_value="0" * 64), \
                    mock.patch("sys.stdout", new_callable=io.StringIO) as out, self.assertRaises(SystemExit) as e:
                deploy.main(args, sync=lambda: synced.append(1))
            self.assertEqual(host.seen, ["AUTH TLS"] * n)
            said = out.getvalue() if "--pull" in args else str(e.exception)
            self.assertEqual(said.count("must be the server's own name"), n)
        self.assertEqual((e.exception.code, synced), (1, [1]), "--pull: each target said, the store still synced")

    def test_a_certificate_refused_on_the_way_is_no_dropped_connection(self):
        def wait(s):
            waits.append(s)

        class Lost(FakeFtp):  # (the host drops it; closed, it answers as ftplib's does)
            closed = False

            def storbinary(s, cmd, fh):
                raise EOFError()

            def close(s):
                s.closed = True

            def quit(s):
                if s.closed:
                    ftplib.FTP().quit()

        class DataRefused(FakeFtp):
            def storbinary(s, cmd, fh):
                raise refusal(*MISMATCH)

        def again(cfg, pw):
            connects.append(1)
            if len(connects) > 1:
                raise SystemExit(deploy.untrusted(cfg, refusal(*MISMATCH)))
            return first(self.server)

        for first, n, said in ((Lost, 2, "must be the server's own name"), (DataRefused, 1, "on the data connection was refused")):
            connects, waits = [], []
            with self.subTest(first.__name__), mock.patch.object(deploy.time, "sleep", wait), \
                    mock.patch("sys.stdout", new_callable=io.StringIO), self.assertRaises(SystemExit) as e:
                deploy.main(["--dirty"], connect=again)
            self.assertIn(said, str(e.exception))
            self.assertEqual((len(connects), len(waits)), (n, n - 1))

    def test_first_then_unchanged_then_changed(self):
        up, _ = self.run_deploy()
        for rel in SOME:
            name = rel + deploy.PACKED_SUFFIX if deploy.packed(rel) else rel
            with open(os.path.join(self.server, *name.split("/")), "rb") as a, open(os.path.join(deploy.ROOT, *rel.split("/")), "rb") as b:
                self.assertEqual(brotli.decompress(a.read()) if deploy.packed(rel) else a.read(), b.read(), rel)
        self.assertTrue(os.path.exists(os.path.join(self.server, ".htaccess")))
        self.assertFalse([f for _, _, fs in os.walk(self.server) for f in fs if f.endswith(".part")], "no .part left")
        self.assertEqual(up[-1], deploy.MANIFEST + ".part", "the manifest is written last")
        self.assertLess(up.index("data/MANIFEST.json.brotli.part"), up.index("index.html.part"), "data before the page")
        # nothing changed: only the version and the manifest go up
        up, gone = self.run_deploy()
        self.assertEqual(sorted(up), sorted(["version.json.part", deploy.MANIFEST + ".part"]))
        self.assertEqual(gone, [])
        # one file changed on the server's record, one file no longer in the site
        man = os.path.join(self.server, deploy.MANIFEST)
        m = json.load(open(man))
        m["src/route.js"] = "0" * 64
        m["src/old.js"] = "1" * 64
        json.dump(m, open(man, "w"))
        open(os.path.join(self.server, "src", "old.js"), "w").write("x")
        up, gone = self.run_deploy()
        self.assertIn("src/route.js.part", up)
        self.assertNotIn("src/main.js.part", up)
        self.assertEqual(gone, ["src/old.js"])
        self.assertNotIn("src/old.js", json.load(open(man)))

    def test_the_data_heavy_packs_go_up_only_compressed(self):
        for rel in ("data/line17.bld.bin", "data/line17.json", "data/MANIFEST.json", "assets/t3/t3.bin", "assets/t3/t3.gltf", "assets/t3h/t3h.glb", "lib/three-0.188.0/build/three.core.js"):
            self.assertTrue(deploy.packed(rel), rel)
        for rel in ("index.html", "reviews.html", "src/main.js", "README.md", "assets/t3/t3_color.jpg", "assets/t3/LICENCE.txt", "reports/review/a.json", "version.json", "lib/three-0.188.0/LICENSE", "viewer/lib/three-0.188.0/build/three.core.js"):
            self.assertFalse(deploy.packed(rel), rel)
        self.run_deploy()
        self.assertTrue(os.path.exists(os.path.join(self.server, "data", "MANIFEST.json.brotli")))
        self.assertFalse(os.path.exists(os.path.join(self.server, "data", "MANIFEST.json")), "no plain copy beside it")
        # the server's rule hands that file to a request for the plain name
        h = open(os.path.join(self.server, ".htaccess")).read()
        self.assertIn(f"AddEncoding br {deploy.PACKED_SUFFIX}", h)
        self.assertIn(f"RewriteRule ^(.*)$ $1{deploy.PACKED_SUFFIX} [L]", h)

    def with_timetable(self):
        # The test suite also runs in a data-free clone. Replace the packer's input files there.
        self.enterContext(mock.patch.object(deploy, "TIMETABLE_INPUTS", TIMETABLE_INPUTS))
        from test_vehicle_runs import FACTS
        raw = {"data/truth.json": json.dumps({"vehicleRuns": FACTS}).encode(),
               "data/city.depots.json": b'{"stops":{"U1":"A"}}'}
        pack = deploy.pack

        def packed(rels):
            return {**pack(rels), **{p + ".brotli": brotli.compress(b, quality=1) for p, b in raw.items()}}

        self.enterContext(mock.patch.object(deploy, "pack", packed))
        return raw

    def test_php_inputs_follow_the_browser_copies_and_keep_the_archive(self):
        raw = self.with_timetable()
        root = Path(self.server)
        self.run_deploy()
        index = root / "timetables/index.json"
        index.write_bytes(b'{"versions":[]}')
        for rel, value in raw.items():
            self.assertEqual((root / rel).read_bytes(), value)
            self.assertEqual(brotli.decompress((root / (rel + ".brotli")).read_bytes()), value)
        # Alpha-7 had manual plain copies outside the deployment manifest.
        manifest = root / deploy.MANIFEST
        saved = json.loads(manifest.read_bytes())
        for rel in raw:
            del saved[rel]
            (root / rel).write_bytes(b"stale")
        manifest.write_text(json.dumps(saved), encoding="utf-8")
        self.run_deploy()
        for rel, value in raw.items():
            self.assertEqual((root / rel).read_bytes(), value)
            self.assertEqual(json.loads(manifest.read_bytes())[rel], deploy.digest(value))
        up, gone = self.run_deploy()
        self.assertEqual([p for p in up if p.startswith("data/")], [])
        self.assertEqual(gone, [])
        for rel in raw:
            raw[rel] += b"\n"
            up, gone = self.run_deploy()
            self.assertCountEqual([p for p in up if p.startswith("data/")], [rel + ".part", rel + ".brotli.part"])
            self.assertEqual((root / rel).read_bytes(), raw[rel])
            self.assertEqual(brotli.decompress((root / (rel + ".brotli")).read_bytes()), raw[rel])
        self.assertEqual(index.read_bytes(), b'{"versions":[]}')

    def test_missing_or_unusable_php_input_stops_before_upload(self):
        raw = self.with_timetable()
        for rel, field in TIMETABLE_INPUTS.items():
            good = raw.pop(rel)
            with self.assertRaisesRegex(SystemExit, rel):
                self.run_deploy()
            raw[rel] = b"{}"
            with self.assertRaisesRegex(SystemExit, field):
                self.run_deploy()
            raw[rel] = good
        self.assertEqual(os.listdir(self.server), [])

    @unittest.skipUnless(shutil.which("php"), "PHP required to run the deployed timetable job")
    def test_staged_timetable_packs_tram_runs(self):
        import timetable_pack
        from test_timetable_php import feed
        self.with_timetable()
        self.run_deploy()
        src = Path(self.tmp) / "feed.zip"
        feed(src, "20260105", "20260111")
        job = subprocess.run(["php", "timetable.php", "add", str(src), "--today", "2026-01-05"],
                             cwd=self.server, capture_output=True, text=True, timeout=60)
        self.assertEqual(job.returncode, 0, job.stdout + job.stderr)
        archive = Path(self.server) / "timetables"
        pack = json.loads((archive / "index.json").read_bytes())["pack"]
        network = timetable_pack.decode_network((archive / pack["network"]).read_bytes())
        tt = timetable_pack.decode_timetable((archive / pack["timetable"]).read_bytes(), network)
        self.assertTrue(any(c["runs"] for c in tt["runs"]))

    def test_a_site_with_plain_data_loses_it_after_the_compressed_copy_is_up(self):
        self.run_deploy()
        man = os.path.join(self.server, deploy.MANIFEST)
        m = json.load(open(man))
        m["data/MANIFEST.json"] = "0" * 64  # (as the deploys before #275 left it)
        json.dump(m, open(man, "w"))
        open(os.path.join(self.server, "data", "MANIFEST.json"), "w").write("{}")
        _, gone = self.run_deploy()
        self.assertEqual(gone, ["data/MANIFEST.json"])
        self.assertFalse(os.path.exists(os.path.join(self.server, "data", "MANIFEST.json")))
        self.assertTrue(os.path.exists(os.path.join(self.server, "data", "MANIFEST.json.brotli")))

    def test_retired_generated_file_is_removed_from_the_site(self):
        retired = "data/line17.fine.json"
        remote = retired + deploy.PACKED_SUFFIX
        self.run_deploy()
        manifest = os.path.join(self.server, deploy.MANIFEST)
        with open(manifest, encoding="utf-8") as fh:
            hashes = json.load(fh)
        hashes[remote] = "0" * 64
        with open(manifest, "w", encoding="utf-8") as fh:
            json.dump(hashes, fh)
        remote_path = os.path.join(self.server, remote)
        with open(remote_path, "wb") as fh:
            fh.write(b"old build")

        with mock.patch.object(deploy, "files", lambda: iter([*SOME, "data/truth.json", retired])):
            up, gone = self.run_deploy()
        self.assertIn("data/truth.json.brotli.part", up)
        self.assertNotIn(remote + ".part", up)
        self.assertEqual(gone, [remote])
        self.assertFalse(os.path.exists(remote_path))

    def test_data_that_differs_from_its_manifest_stops_a_deploy(self):
        with mock.patch.object(deploy, "data_matches", lambda: False), self.assertRaises(SystemExit) as e:
            self.run_deploy()
        self.assertIn("data/ differs from data/MANIFEST.json", str(e.exception))
        self.assertEqual([e for e in self.ftp.log if e[0] != "RETR"], [], "nothing went up")

    def test_dry_run_writes_nothing(self):
        self.run_deploy("--dry-run")
        self.assertEqual([e for e in self.ftp.log if e[0] != "RETR"], [])
        self.assertEqual(os.listdir(self.server), [])

    def test_version(self):
        self.run_deploy()
        v = json.load(open(os.path.join(self.server, "version.json"), encoding="utf-8"))
        self.assertEqual(len(v["commit"]), 40)
        self.assertIn("snapshot", v["data"])
        # (a machine whose git has no user.name, as CI's runner: the deploy goes on, "by" empty, #891)
        real = deploy.git

        def nameless(*args):
            if args == ("config", "user.name"):
                raise subprocess.CalledProcessError(1, ["git", *args])
            return real(*args)
        with mock.patch.object(deploy, "git", nameless):
            self.run_deploy()
        self.assertEqual(json.load(open(os.path.join(self.server, "version.json"), encoding="utf-8"))["by"], "")

    def test_git_reads_utf8(self):
        # (version.json said "Jan TichavskÃ½": git's UTF-8 read as cp1252, #487)
        with tempfile.TemporaryDirectory() as repo:
            run = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, check=True)  # noqa: E731
            run("init", "-q")
            run("config", "user.name", "Jan Tichavský")
            run("config", "user.email", "t@example.com")
            run("commit", "-q", "--allow-empty", "-m", "Palackého náměstí, Výtoň")
            with mock.patch.object(deploy, "ROOT", repo):
                self.assertEqual(deploy.git("log", "-1", "--format=%s"), "Palackého náměstí, Výtoň")
                self.assertEqual(deploy.git("config", "user.name"), "Jan Tichavský")

    def test_version_stays_after_a_second_deploy(self):
        # the server's manifest lists version.json from the first deploy on (#207)
        self.run_deploy()
        self.assertIn("version.json", json.load(open(os.path.join(self.server, deploy.MANIFEST))))
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.run_deploy("--dry-run")
        self.assertNotIn("del version.json", out.getvalue())
        self.run_deploy()
        self.assertTrue(os.path.exists(os.path.join(self.server, "version.json")))
        self.assertIn("version.json", json.load(open(os.path.join(self.server, deploy.MANIFEST))))

    def test_review_php_and_pull(self):
        self.run_deploy()
        self.assertTrue(os.path.exists(os.path.join(self.server, "review.php")))
        self.assertEqual(open(os.path.join(self.server, "reviews", ".htaccess")).read().strip(), "Require all denied")
        # answers on the host (as review.php leaves them) and older and newer ones here
        host = {"meta": {"line": 17}, "items": {"a": {"v": "x", "t": 5}, "b": {"v": "new", "t": 9}}}
        json.dump(host, open(os.path.join(self.server, "reviews", "line17.json"), "w"))
        dest = os.path.join(self.tmp, "pulled")
        reviews.save(os.path.join(dest, "line17.json"), {"items": {"b": {"v": "old", "t": 3}, "c": {"v": "here", "t": 1}}})
        deploy.pull_reviews(FakeFtp(self.server), dest)
        got = reviews.load(os.path.join(dest, "line17.json"))["items"]
        self.assertEqual({k: v["v"] for k, v in got.items()}, {"a": "x", "b": "new", "c": "here"})
        # a report: fetched once, the screenshot as a file beside it
        jpg = "data:image/jpeg;base64," + base64.b64encode(b"JPEG bytes").decode()
        rep = {"meta": {"report": True}, "items": {"report-1": {"kind": "other", "note": "a bump", "line": 17, "shot": jpg}}}
        json.dump(rep, open(os.path.join(self.server, "reviews", "report-20261031-120000-ab12.json"), "w"))
        deploy.pull_reviews(FakeFtp(self.server), dest)
        self.assertEqual(open(os.path.join(dest, "report-20261031-120000-ab12.jpg"), "rb").read(), b"JPEG bytes")
        self.assertEqual(reviews.load(os.path.join(dest, "report-20261031-120000-ab12.json"))["items"]["report-1"]["shot"],
                         "report-20261031-120000-ab12.jpg")
        ftp = FakeFtp(self.server)
        deploy.pull_reviews(ftp, dest)
        self.assertNotIn("report-20261031-120000-ab12.json", str(ftp.log), "a report is fetched once")
        # the answers stay on the host through the next deploy
        self.run_deploy()
        self.assertTrue(os.path.exists(os.path.join(self.server, "reviews", "line17.json")))

    # ------------------------------------------------------------------ the public target (the closed alpha, #350)
    ALPHA = {"user": "a", "netrc": "sim.8b.cz", "public": True}

    def alpha(self, *args, tags="alpha-1"):
        """A deploy to the alpha target from HEAD, as if tagged `tags`; the site's files include the review tools."""
        cfg = json.load(open(deploy.CONFIG))
        json.dump({**cfg, "targets": {"alpha": self.ALPHA}}, open(deploy.CONFIG, "w"))
        some = [*SOME, "reviews.html", "reports/review/track-heights.json"]
        with mock.patch.object(deploy, "files", lambda: iter(some)), mock.patch.object(deploy, "tag", lambda c: tags), \
                mock.patch.object(deploy, "checks", lambda dirty, public=False: deploy.git("rev-parse", "HEAD")), \
                mock.patch.object(deploy, "unchecked", lambda commit: list(self.unchecked_says)):
            return self.run_deploy_target("alpha", *args)

    unchecked_says = ()  # (what GitHub's check runs say against the commit: nothing, they passed)

    def test_public_target_only_from_a_commit_whose_check_runs_passed(self):
        # #721: an alpha whose CI failed or still runs is no release; a dry run says so and goes on
        self.unchecked_says = ["tools: failure"]
        with self.assertRaises(SystemExit) as e:
            self.alpha()
        self.assertIn("no passed check run: tools: failure", str(e.exception))
        self.assertFalse(os.path.exists(os.path.join(self.server, "version.json")))
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            self.alpha("--dry-run")
        self.assertIn("has no passed check run (tools: failure): a deploy would stop here", out.getvalue())
        self.unchecked_says = []
        self.alpha()
        self.assertTrue(os.path.exists(os.path.join(self.server, "version.json")))

    def test_check_runs(self):
        def api(runs):
            return lambda path: {"check_runs": runs}
        ok = {"name": "tools", "status": "completed", "conclusion": "success"}
        self.assertEqual(deploy.unchecked("abc", api([ok])), [])
        self.assertEqual(deploy.unchecked("abc", api([ok, {"name": "names-its-issue", "status": "completed", "conclusion": "skipped"}])), [])
        self.assertEqual(deploy.unchecked("abc", api([])), ["no check run 'tools'"])
        self.assertEqual(deploy.unchecked("abc", api([{**ok, "conclusion": "failure"}])), ["tools: failure"])
        self.assertEqual(deploy.unchecked("abc", api([{**ok, "status": "in_progress", "conclusion": None}])), ["tools is in_progress"])
        self.assertEqual(deploy.unchecked("abc", api([ok, {"name": "other", "status": "completed", "conclusion": "cancelled"}])),
                         ["other: cancelled"])
        asked = []
        deploy.unchecked("f00", lambda path: asked.append(path) or {"check_runs": [ok]})
        self.assertEqual(asked, ["repos/jnd-cz/prague-transport-sim/commits/f00/check-runs?per_page=100"])

    def test_a_draft_section_is_no_release(self):
        root = os.path.join(self.tmp, "drafts")
        os.makedirs(root)
        for name, head in (("CHANGELOG.md", "## alpha-7 (koncept)"), ("CHANGELOG.en.md", "## alpha-7 (draft)")):
            open(os.path.join(root, name), "w", encoding="utf-8").write(f"# x\n\n<!-- help -->\n{head}\n\n- y\n\n## alpha-6 (29. 11. 2026)\n")
        self.assertEqual(deploy.unlisted("alpha-7", root), ["CHANGELOG.md", "CHANGELOG.en.md"])
        self.assertEqual(deploy.unlisted("alpha-6", root), [])
        dated = {"CHANGELOG.md": "## alpha-7 (15. 12. 2026)\n", "CHANGELOG.en.md": "## alpha-7 (2026-12-15)\n"}
        self.assertEqual(deploy.unlisted("alpha-7", read=dated.get), [])

    def test_every_site_has_the_licences_of_its_data(self):
        site = deploy.site(deploy.git("rev-parse", "HEAD"), github=False)
        text = site["data/LICENCES.md"].decode("utf-8")
        self.assertIn("Open Database License (ODbL) 1.0", text)
        self.assertIn("datový podklad © IPR Praha", text)
        self.assertIn("data/LICENCES.md", deploy.site(deploy.git("rev-parse", "HEAD"), github=False, public=True))

    def run_deploy_target(self, name, *args):
        self.ftp = FakeFtp(self.server)
        deploy.main(["--target", name, *args], connect=lambda cfg, pw: self.ftp)
        return [r for op, r in self.ftp.log if op == "STOR"]

    def test_target_takes_the_top_level_keys_it_does_not_set(self):
        conf = {"host": "ftp.example", "user": "u", "dir": "/httpdocs", "netrc": "test-name", "targets": {"alpha": self.ALPHA}}
        a = deploy.target(conf, "alpha")
        self.assertEqual((a["host"], a["user"], a["dir"], a["netrc"], a["name"], a["public"]),
                         ("ftp.example", "a", "/httpdocs", "sim.8b.cz", "alpha", True))
        t = deploy.target(conf, None)
        self.assertEqual((t["user"], t["name"], t.get("public"), "targets" in t), ("u", "test", None, False))
        self.assertEqual(t["netrc"], "test-name")
        # (a target without its own netrc name reads the host's entry, not the test site's name)
        self.assertIsNone(deploy.target({**conf, "targets": {"b": {"user": "b"}}}, "b")["netrc"])
        with self.assertRaises(SystemExit):
            deploy.target(conf, "beta")

    def test_public_target_has_no_review_tools_and_is_not_indexed(self):
        self.alpha()
        on = {os.path.relpath(os.path.join(b, f), self.server).replace(os.sep, "/") for b, _, fs in os.walk(self.server) for f in fs}
        for p in ("review.php", "reviews.html", "reviews/.htaccess", "reports/review/track-heights.json", "reports/review/index.json"):
            self.assertNotIn(p, on)
        for p in ("index.html", "feedback.php", "feedback/.htaccess", "submit.php", "submissions/.htaccess", "robots.txt", "version.json",
                  "timetable.php", "timetable_pack.php", "timetables/.htaccess"):
            self.assertIn(p, on)
        self.assertIn("X-Robots-Tag", open(os.path.join(self.server, ".htaccess")).read())
        # (#1027: framed only by the site's own pages, on the alpha and the test site; a meta tag cannot say it)
        frame = """Header set Content-Security-Policy "frame-ancestors 'self'\""""
        self.assertIn(frame, open(os.path.join(self.server, ".htaccess")).read())
        self.assertIn(frame, deploy.site(deploy.git("rev-parse", "HEAD"), github=False)[".htaccess"].decode())
        self.assertEqual(open(os.path.join(self.server, "robots.txt")).read(), "User-agent: *\nDisallow: /\n")
        self.assertEqual(json.load(open(os.path.join(self.server, "version.json"), encoding="utf-8"))["tag"], "alpha-1")
        # the test site keeps them, and takes feedback too
        site = deploy.site(deploy.git("rev-parse", "HEAD"), github=False)
        self.assertTrue({"review.php", "reports/review/index.json", "feedback.php"} <= set(site))
        self.assertNotIn("robots.txt", site)

    def test_public_target_only_from_a_tag_without_reports(self):
        with self.assertRaises(SystemExit) as e:
            self.alpha(tags="")
        self.assertIn("no tag", str(e.exception))
        self.alpha("--dry-run", tags="")  # (a dry run shows what would go up)
        with self.assertRaises(SystemExit):
            self.alpha("--reports")
        with self.assertRaises(SystemExit):
            deploy.checks(True, public=True)

    def test_public_target_only_with_its_release_in_the_changelogs(self):
        with self.assertRaises(SystemExit) as e:
            self.alpha(tags="alpha-999")
        self.assertIn("CHANGELOG.md, CHANGELOG.en.md", str(e.exception))
        self.alpha("--dry-run", tags="alpha-999")
        root = os.path.join(self.tmp, "logs")
        os.makedirs(root)
        open(os.path.join(root, "CHANGELOG.md"), "w", encoding="utf-8").write("# Co je nového\n\n## alpha-7 (1. 12. 2026)\n\n- x\n")
        self.assertEqual(deploy.unlisted("alpha-7", root), ["CHANGELOG.en.md"])
        self.assertEqual(deploy.unlisted("x, alpha-7", root), ["CHANGELOG.en.md"])  # (one of the commit's tags will do)
        self.assertEqual(deploy.unlisted("alpha-70", root), ["CHANGELOG.md", "CHANGELOG.en.md"])
        # (the repository's own: every alpha tag so far has its section in both)
        self.assertEqual([t for t in ("alpha-1", "alpha-2", "alpha-3", "alpha-4", "alpha-5") if deploy.unlisted(t)], [])

    def test_public_ok(self):
        right = {"": 200, "version.json": 200, "asset-viewer.html": 200, "feedback/": 403, "submissions/": 403, "review.php": 404, "reviews.html": 404, "reports/review/index.json": 404,
                 "overview.html": 404, "overview.json": 404}
        self.assertEqual(deploy.public_ok("https://sim", lambda u, p: right[p]), [])
        self.assertEqual(deploy.public_ok("https://sim", lambda u, p: 404 if p == "feedback/" else right[p]), [])
        bad = deploy.public_ok("https://sim", lambda u, p: 200)
        self.assertEqual(len(bad), 7)
        self.assertIn("/review.php answers 200, wants 404", bad)
        self.assertEqual(deploy.public_ok("https://sim", lambda u, p: 404 if p == "asset-viewer.html" else right[p]), ["/asset-viewer.html answers 404, wants 200"])

    # ------------------------------------------------------------------ the asset viewer alone (--viewer, #726)
    def viewer(self, *args, against=(), target="alpha"):
        """What a --viewer run stores and deletes on the host."""
        cfg = json.load(open(deploy.CONFIG))
        json.dump({**cfg, "targets": {"alpha": self.ALPHA}}, open(deploy.CONFIG, "w"))
        self.ftp = FakeFtp(self.server)
        with mock.patch.object(deploy, "viewer_commit", lambda public: ("f" * 40, list(against))), mock.patch.object(deploy, "tag", lambda c: ""):
            deploy.main(["--viewer", *(["--target", target] if target else []), *args], connect=lambda cfg, pw: self.ftp)
        up = [r for op, r in self.ftp.log if op == "STOR"]
        return up, [r for op, r in self.ftp.log if op == "DELE" and r + ".part" not in up]

    def on_host(self):
        return {p.relative_to(self.server).as_posix(): p.read_bytes() for p in Path(self.server).rglob("*") if p.is_file()}

    def test_the_viewer_alone_leaves_the_game_as_it_was(self):
        self.alpha()
        game = self.on_host()
        up, gone = self.viewer()
        now = self.on_host()
        self.assertEqual({p: b for p, b in now.items() if not p.startswith("viewer/")}, game)
        self.assertEqual(gone, [])
        # (just what the page asks for, under the names it asks by, its version and this folder's own manifest)
        want = {"viewer/index.html" if r == "asset-viewer.html" else f"viewer/{r}" for r in deploy.viewer_files()} | {"viewer/version.json"}
        self.assertEqual({p for p in now if p.startswith("viewer/")}, want | {"viewer/" + deploy.MANIFEST})
        self.assertFalse([p for p in want if p.startswith(("viewer/data", "viewer/src/main", "viewer/src/city"))])
        self.assertEqual(now["viewer/index.html"], Path(deploy.ROOT, "asset-viewer.html").read_bytes())
        self.assertEqual(up[-2:], ["viewer/index.html.part", f"viewer/{deploy.MANIFEST}.part"])   # (the page after what it loads)
        v = json.loads(now["viewer/version.json"])
        self.assertEqual((v["commit"], v["alone"], "tag" in v), ("f" * 40, True, False))
        # the site's next deploy leaves the folder alone
        self.alpha()
        self.assertEqual({p: b for p, b in self.on_host().items() if p.startswith("viewer/")}, {p: b for p, b in now.items() if p.startswith("viewer/")})
        self.assertFalse([r for r in self.ftp.log if r[1].startswith("viewer/")])

    def test_the_viewer_again_sends_what_changed(self):
        self.viewer()
        up, gone = self.viewer()
        self.assertEqual((up, gone), (["viewer/version.json.part", f"viewer/{deploy.MANIFEST}.part"], []))
        # (a module the page no longer loads goes; a name outside the folder in its manifest does not)
        path = os.path.join(self.server, "viewer", deploy.MANIFEST)
        m = json.load(open(path))
        json.dump({**m, "viewer/src/gone.js": "0", "index.html": "0", "viewer/src/gfx.js": "0"}, open(path, "w"))
        for f in ("viewer/src/gone.js", "index.html"):
            open(os.path.join(self.server, *f.split("/")), "w").write("x")
        up, gone = self.viewer()
        self.assertEqual((up[:2], gone), ([f"viewer/{deploy.MANIFEST}.part", "viewer/src/gfx.js.part"], ["viewer/src/gone.js"]))
        self.assertTrue(os.path.exists(os.path.join(self.server, "index.html")))
        self.assertNotIn("index.html", json.load(open(path)))

    def test_the_viewer_alone_only_from_a_checked_commit_of_main(self):
        with self.assertRaises(SystemExit) as e:
            self.viewer(against=["tools: failure"])
        self.assertIn("not sent to alpha: tools: failure", str(e.exception))
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            self.viewer("--dry-run", against=["tools: failure"])
        self.assertIn("a deploy would stop here: tools: failure", out.getvalue())
        self.assertIn("up  viewer/index.html", out.getvalue())
        self.assertEqual(self.on_host(), {})
        for more in ("--dirty", "--reports", "--pull", "--review-set"):
            with self.assertRaises(SystemExit, msg=more):
                self.viewer(more)
        self.viewer(target=None)   # (the test site, for a look first)
        self.assertIn("viewer/index.html", self.on_host())

    def test_the_viewer_is_asked_for_after_it_is_sent(self):
        asked = []
        for public, answer, good in ((True, 200, True), (True, 404, False), (False, 401, True), (False, 200, False)):
            cfg = {"name": "x", "host": "h", "user": "u", "url": "https://sim.example/", "public": public}
            with mock.patch.object(deploy, "viewer_commit", lambda public: ("f" * 40, [])), mock.patch.object(deploy, "tag", lambda c: ""), \
                    mock.patch.object(deploy, "status", lambda url, path="", answer=answer: asked.append(path) or answer):
                if good:
                    deploy.viewer_up(cfg, lambda cfg, pw: FakeFtp(self.server))
                else:
                    with self.assertRaises(SystemExit):
                        deploy.viewer_up(cfg, lambda cfg, pw: FakeFtp(self.server))
        self.assertEqual(asked, ["viewer/"] * 4)

    def test_the_viewer_on_a_host_that_stays_away_says_so(self):
        class Lost(FakeFtp):
            def storbinary(s, cmd, fh):
                raise EOFError()

        connects = []

        def connect(cfg, pw):
            connects.append(1)
            if len(connects) > 1:
                raise ConnectionRefusedError("away")
            return Lost(self.server)
        with mock.patch.object(deploy, "viewer_commit", lambda public: ("f" * 40, [])), mock.patch.object(deploy, "tag", lambda c: ""), \
                mock.patch.object(deploy.time, "sleep"), self.assertRaises(SystemExit) as e:
            deploy.viewer_up({"name": "x", "host": "h", "user": "u"}, connect)
        self.assertIn("run the deploy again", str(e.exception))
        self.assertEqual(len(connects), deploy.TRIES)

    def test_whose_viewer_goes_up(self):
        says = {("status", "--porcelain", "--untracked-files=no"): "", ("rev-parse", "HEAD"): "a" * 40, ("merge-base", "a" * 40, "origin/main"): "a" * 40}
        with mock.patch.object(deploy, "git", lambda *a: says[a]), mock.patch.object(deploy, "unchecked", lambda c: []):
            self.assertEqual(deploy.viewer_commit(True), ("a" * 40, []))
            says["merge-base", "a" * 40, "origin/main"] = "b" * 40
            self.assertEqual(deploy.viewer_commit(True)[1], ["aaaaaaa is not on origin/main as fetched here"])
            self.assertEqual(deploy.viewer_commit(False)[1], [])   # (the test site takes a branch's)
            says["status", "--porcelain", "--untracked-files=no"] = " M src/gfx.js"
            with self.assertRaises(SystemExit):
                deploy.viewer_commit(False)

    def test_pull_moves_the_notes_off_the_host(self):
        self.run_deploy()
        d = os.path.join(self.server, "feedback")
        jpg = "data:image/jpeg;base64," + base64.b64encode(b"JPEG bytes").decode()
        note = {"id": "fb-20261111-120000-0000abcd", "kind": "driving", "note": "a bump", "line": "17", "shot": jpg}
        json.dump(note, open(os.path.join(d, note["id"] + ".json"), "w"))
        open(os.path.join(d, "fb-20261111-120001-0000abce.json"), "w").write("{half")
        json.dump({"id": "other"}, open(os.path.join(d, "fb-20261111-120002-0000abcf.json"), "w"))
        dest = os.path.join(self.tmp, "fb", "test")
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(deploy.pull_feedback(FakeFtp(self.server), dest), 1)
        self.assertEqual(open(os.path.join(dest, note["id"] + ".jpg"), "rb").read(), b"JPEG bytes")
        self.assertEqual(json.load(open(os.path.join(dest, note["id"] + ".json"), encoding="utf-8"))["note"], "a bump")
        # (taken off the host once saved; what is not a note stays there to be looked at)
        self.assertEqual(sorted(os.listdir(d)), [".htaccess", "fb-20261111-120001-0000abce.json", "fb-20261111-120002-0000abcf.json"])

    def test_pull_moves_the_submissions_off_the_host(self):
        self.run_deploy()
        d = os.path.join(self.server, "submissions")
        packs = {"sub-20261116-120000-0000abcd": b"PK\x03\x04 a zip", "sub-20261116-120001-0000abce": None}
        for sid, pack in packs.items():
            os.makedirs(os.path.join(d, sid))
            json.dump({"id": sid, "host": False, "packages": [{"id": "a.b", "version": "1.0.0", "kind": "vehicle"}],
                       **({} if pack else {"url": "https://example.org/a/package.json"})}, open(os.path.join(d, sid, "meta.json"), "w"))
            if pack:
                open(os.path.join(d, sid, "pack.zip"), "wb").write(pack)
        os.makedirs(os.path.join(d, "sub-20261116-120002-0000abcf"))
        json.dump({"id": "other"}, open(os.path.join(d, "sub-20261116-120002-0000abcf", "meta.json"), "w"))
        dest = os.path.join(self.tmp, "subs", "test")
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(deploy.pull_submissions(FakeFtp(self.server), dest), 2)
        self.assertEqual(open(os.path.join(dest, "sub-20261116-120000-0000abcd", "pack.zip"), "rb").read(), b"PK\x03\x04 a zip")
        self.assertFalse(os.path.exists(os.path.join(dest, "sub-20261116-120001-0000abce", "pack.zip")))
        # (taken off the host once saved; what is not a submission stays there)
        self.assertEqual(sorted(os.listdir(d)), [".htaccess", "sub-20261116-120002-0000abcf"])

    def test_pull_reads_a_missing_folder_as_empty_on_550_and_450(self):
        # (the alpha answers 450 for submissions/, which came after its last deploy: the hourly pull failed on it, #650)
        class Ftp450(FakeFtp):
            def nlst(self, d):
                if not os.path.isdir(self._p(d)):
                    raise ftplib.error_temp(f"450 {d}: No such file or directory")
                return super().nlst(d)

        dest = os.path.join(self.tmp, "pulled")
        for cls in (FakeFtp, Ftp450):
            with self.subTest(cls.__name__):
                ftp = cls(self.server)
                self.assertIsNone(deploy.pull_reviews(ftp, dest))
                self.assertEqual(deploy.pull_feedback(ftp, dest), 0)
                self.assertEqual(deploy.pull_submissions(ftp, dest), 0)
        self.assertFalse(os.path.exists(dest))

        # another temporary refusal (the connection, the server's load) still fails the pull, to be retried
        class Busy(FakeFtp):
            def nlst(self, d):
                raise ftplib.error_temp("421 too many connections")

        with self.assertRaises(ftplib.error_temp):
            deploy.pull_feedback(Busy(self.server), dest)

    def test_hosted_packs_go_up_and_a_missing_one_stops_the_deploy(self):
        cat, folder = os.path.join(self.tmp, "catalogue.json"), os.path.join(self.tmp, "hosted")
        os.makedirs(folder)
        json.dump({"packages": [{"id": "a.b", "url": "hosted/a.b-1.0.0.zip"}, {"id": "c.d", "url": "https://example.org/c.zip"}]},
                  open(cat, "w"))
        with self.assertRaises(SystemExit) as e:
            deploy.hosted(cat, folder)
        self.assertIn("hosted/a.b-1.0.0.zip", str(e.exception))
        open(os.path.join(folder, "a.b-1.0.0.zip"), "wb").write(b"PK")
        self.assertEqual(deploy.hosted(cat, folder), {"hosted/a.b-1.0.0.zip": os.path.join(folder, "a.b-1.0.0.zip")})
        json.dump({"packages": [{"id": "x", "url": "hosted/../deploy.local.json"}]}, open(cat, "w"))
        with self.assertRaises(SystemExit):
            deploy.hosted(cat, folder)

    def test_pull_every_target(self):
        cfg = json.load(open(deploy.CONFIG))
        json.dump({**cfg, "targets": {"alpha": self.ALPHA}}, open(deploy.CONFIG, "w"))
        for who, n in (("u", 1), ("a", 2)):  # (the two FTP users' folders)
            os.makedirs(os.path.join(self.tmp, who, "feedback"))
            json.dump({"id": f"fb-20261111-120000-0000000{n}", "note": who},
                      open(os.path.join(self.tmp, who, "feedback", f"fb-20261111-120000-0000000{n}.json"), "w"))
        os.makedirs(os.path.join(self.tmp, "u", "reviews"))
        dest = os.path.join(self.tmp, "fb")
        with mock.patch.object(deploy.feedback, "DEST", dest), mock.patch("sys.stdout", new_callable=io.StringIO), \
                mock.patch.object(deploy, "pull_reviews", lambda ftp: pulled.append(ftp.root)):
            pulled = []
            store = os.path.join(self.tmp, "store")
            deploy.main(["--pull"], connect=lambda cfg, pw: FakeFtp(os.path.join(self.tmp, cfg["user"])),
                        sync=lambda: deploy.feedback.sync(store=deploy.feedback.FolderRemote(store)))
        self.assertEqual(sorted(os.listdir(os.path.join(dest, "test"))), ["fb-20261111-120000-00000001.json"])
        self.assertEqual(sorted(os.listdir(os.path.join(dest, "alpha"))), ["fb-20261111-120000-00000002.json"])
        self.assertEqual(pulled, [os.path.join(self.tmp, "u")])  # (no review verdicts on the public target)
        # (#911: what was pulled went on to the data store, for every machine)
        self.assertEqual({s: sorted(os.listdir(os.path.join(store, s))) for s in sorted(os.listdir(store))},
                         {"alpha": ["fb-20261111-120000-00000002.json"], "test": ["fb-20261111-120000-00000001.json"]})

    def test_a_dry_run_of_a_pull_is_refused_before_any_connection(self):
        # it pulled for real: the notes moved off every host, and on to the data store
        did = []
        for flag in ("--pull", "--pull-reviews"):
            with self.subTest(flag=flag), mock.patch.object(deploy, "pull", lambda cfg, connect: did.append(cfg["name"])), \
                    self.assertRaisesRegex(SystemExit, "--pull has no dry run"):
                deploy.main([flag, "--dry-run"], connect=lambda cfg, pw: did.append("connected"), sync=lambda: did.append("synced"))
        self.assertEqual(did, [])

    def test_pull_copies_the_hosts_timetable_archive_and_leaves_it_there(self):
        # #1471: the public host's nights go to this machine and the store; the test site has no archive yet
        import test_timetable_archive
        cfg = json.load(open(deploy.CONFIG))
        json.dump({**cfg, "targets": {"alpha": self.ALPHA}}, open(deploy.CONFIG, "w"))
        os.makedirs(os.path.join(self.tmp, "u"))
        os.makedirs(os.path.join(self.tmp, "a"))
        host = test_timetable_archive.Host(os.path.join(self.tmp, "a", "timetables"))
        host.night("2026-01-05")
        open(os.path.join(host.folder, ".key"), "w").close()
        before, logs = test_timetable_archive.files(host.folder), []
        archive = deploy.timetable_archive
        dest, store = (os.path.join(self.tmp, n) for n in ("tt", "store"))

        def connect(cfg, pw):
            logs.append(FakeFtp(os.path.join(self.tmp, cfg["user"])))
            return logs[-1]

        def fails():
            raise SystemExit("sftp failed (255)")

        def pull(notes):
            with mock.patch.object(archive, "DEST", dest), mock.patch.object(deploy.feedback, "DEST", os.path.join(self.tmp, "fb")), \
                    mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                deploy.main(["--pull"], connect=connect, sync=lambda: deploy.sync_store((("feedback", notes), ("the timetable archives", lambda: archive.sync(
                    store=deploy.feedback.FolderRemote(store, archive.SYNCED))))))
            return out.getvalue()
        said = pull(fails)  # (the notes' exchange failing does not keep the timetables here)
        self.assertIn("feedback to the data store failed: sftp failed", said)
        self.assertEqual(test_timetable_archive.files(host.folder), before)
        self.assertEqual({op for ftp in logs for op, _ in ftp.log}, {"RETR"}, "the host is only read")
        self.assertEqual(os.listdir(dest), ["alpha"])
        self.assertEqual(len(os.listdir(os.path.join(dest, "alpha"))), 5)
        self.assertEqual(sorted(os.listdir(os.path.join(store, "alpha"))), sorted(os.listdir(os.path.join(dest, "alpha"))))
        logs.clear()
        pull(lambda: None)
        self.assertEqual([r for ftp in logs for op, r in ftp.log], ["timetables/index.json"], "nothing new: the index alone")

    def on_server(self):
        """{name: sha256} of the files on the fake host, the manifest and .part files left out."""
        out = {}
        for d, _, fs in os.walk(self.server):
            for f in fs:
                rel = os.path.relpath(os.path.join(d, f), self.server).replace(os.sep, "/")
                if rel != deploy.MANIFEST and not rel.endswith(".part"):
                    out[rel] = deploy.digest(os.path.join(d, f))
        return out

    def test_a_dropped_connection_is_opened_again_and_the_step_tried_again(self):
        # #861: the alpha's host closed the connection twice after ~130 files (EOFError); the deploy stopped there
        many = SOME + ["src/" + f for f in sorted(os.listdir(os.path.join(deploy.ROOT, "src"))) if f.endswith(".js")][:8]

        class Drops(FakeFtp):
            def __init__(s, root):
                super().__init__(root)
                s.stors, s.renames, s.connects = 0, 0, 0

            def storbinary(s, cmd, fh):
                s.stors += 1
                if s.stors == 4:
                    raise EOFError()
                return super().storbinary(cmd, fh)

            def rename(s, a, b):
                s.renames += 1
                if s.renames == 7:  # (after the old file was deleted: the .part goes up again)
                    raise ftplib.error_temp("421 timeout")
                return super().rename(a, b)

            def close(s):
                pass

        ftp = Drops(self.server)

        def connect(cfg, pw):
            ftp.connects += 1
            return ftp

        with mock.patch.object(deploy, "files", lambda: iter(many)), mock.patch.object(deploy, "PAUSE", 0):
            deploy.main(["--dirty"], connect=connect)
        self.assertEqual(ftp.connects, 3, "opened, then again after each drop")
        man = json.load(open(os.path.join(self.server, deploy.MANIFEST)))
        self.assertEqual(self.on_server(), man, "every file up, as the manifest says")
        stors = [r for op, r in ftp.log if op == "STOR" and r not in (deploy.MANIFEST + ".part", "version.json.part")]
        self.assertEqual(len(stors), len(set(stors)) + 1, "only the file whose rename dropped went up twice")
        self.assertNotIn("updating", json.load(open(os.path.join(self.server, "version.json"))), "the mark replaced (#1459)")

    def test_a_reconnect_that_fails_is_tried_again_too(self):
        # the host drops the connection and is away for a while: each new connection that fails is one of the TRIES
        class Lost(FakeFtp):
            closed = False

            def storbinary(s, cmd, fh):
                if s.closed:
                    ftplib.FTP().storbinary(cmd, fh)  # (ftplib's own answer on a closed connection: an AttributeError)
                raise EOFError()

            def close(s):
                s.closed = True

        for away, up in ((2, True), (99, False)):
            connects, waits = [], []

            def connect(cfg, pw, away=away, connects=connects):
                connects.append(1)
                if 1 < len(connects) <= 1 + away:
                    raise ConnectionRefusedError("away")
                return (Lost if len(connects) == 1 else FakeFtp)(self.server)

            with self.subTest(away=away), mock.patch.object(deploy.time, "sleep", waits.append), \
                    mock.patch("sys.stdout", new_callable=io.StringIO):
                if up:
                    deploy.main(["--dirty"], connect=connect)
                    self.assertEqual(self.on_server(), json.load(open(os.path.join(self.server, deploy.MANIFEST))))
                else:
                    with self.assertRaises(SystemExit) as e:
                        deploy.main(["--dirty"], connect=connect)
                    self.assertIn("run the deploy again", str(e.exception))
                self.assertEqual(len(connects), deploy.TRIES)
                self.assertEqual(waits, [deploy.PAUSE * k for k in range(1, deploy.TRIES)])

    def test_a_deploy_that_stops_is_resumed(self):
        many = SOME + ["src/" + f for f in sorted(os.listdir(os.path.join(deploy.ROOT, "src"))) if f.endswith(".js")][:8]

        class Dead(FakeFtp):
            stors = 0

            def storbinary(s, cmd, fh):
                Dead.stors += 1
                if Dead.stors > 10:  # (the host gone for good; the first two are the manifest, #1654, and the update mark, #1459)
                    raise EOFError()
                return super().storbinary(cmd, fh)

            def close(s):
                pass

        with mock.patch.object(deploy, "files", lambda: iter(many)), mock.patch.object(deploy, "PAUSE", 0), \
                mock.patch.object(deploy, "MANIFEST_EVERY", 3), self.assertRaises(SystemExit) as e:
            deploy.main(["--dirty"], connect=lambda cfg, pw: Dead(self.server))
        self.assertIn("run the deploy again", str(e.exception))
        man = json.load(open(os.path.join(self.server, deploy.MANIFEST)))
        left = {r for r, h in man.items() if h == deploy.UNCERTAIN}  # (#1654: named before the first file went up)
        man = {r: h for r, h in man.items() if r not in left}
        self.assertEqual(len(man), 6, "the record of the first 6 files, written after them")
        have = self.on_server()
        self.assertTrue(all(have.get(r) == h for r, h in man.items()), "the record says what is on the host")
        # (#1459: the host stays marked as updating, and the next run clears the mark)
        mark = json.load(open(os.path.join(self.server, "version.json")))
        self.assertEqual(set(mark), {"updating"}, "a first deploy that stopped: an empty version, marked")
        # the next run sends only the rest
        with mock.patch.object(deploy, "files", lambda: iter(many)):
            up, _ = self.run_deploy()
        self.assertFalse({r + ".part" for r in man} & set(up), "nothing recorded as up goes up again")
        self.assertEqual({r + ".part" for r in left} - set(up), set(), "what was uncertain does")
        self.assertEqual(self.on_server(), json.load(open(os.path.join(self.server, deploy.MANIFEST))))
        self.assertEqual(up[:2], [deploy.MANIFEST + ".part", "version.json.part"], "marked again first, as something was left to send")
        self.assertNotIn("updating", json.load(open(os.path.join(self.server, "version.json"))), "the mark cleared")

    # two versions of a site: a file that stays, some that change, some only in the one or the other
    VERSIONS = {v: {"index.html": f"page {v}", "src/main.js": f"main {v}", "src/route.js": f"route {v}", "src/same.js": "same",
                    f"src/only{v}.js": f"only {v}", f"src/new{v}/x.js": f"x {v}", f"reports/review/{v}.json": f"set {v}",
                    "reports/review/index.json": json.dumps({"sets": [{"file": f"reports/review/{v}.json", "issue": 1}]}, indent=1),
                    "version.json": json.dumps({"commit": v * 40})} for v in "ab"}

    def branched(self, files):
        """The host with a set beside main's, as a branch's --review-set leaves it: its file, and its entry in the index."""
        index = json.loads(files["reports/review/index.json"])
        index["sets"].append({"file": "reports/review/branch.json", "issue": 2, "branch": "2-x", "issueInfo": None, "waitsForInfo": None})
        return {**files, "reports/review/branch.json": b"a branch's set", "reports/review/index.json": json.dumps(index, indent=1).encode()}

    def off(self, files, v, viewer, start=None):
        """What is not as it should be on a host after a deploy of v that ended: against v itself, its own manifest, and the
        same deploy with no stop before it."""
        whole = dict(start or {})
        self.send(v, StopHost(whole), viewer)
        folder = "viewer/" if viewer else ""
        man = json.loads(files.get(folder + deploy.MANIFEST, b"{}"))
        said = {folder + r: b.encode() for r, b in self.VERSIONS[v].items() if viewer or r != "reports/review/index.json"}
        return sorted({r for r in {*files, *whole} if files.get(r) != whole.get(r)} | {r for r, b in said.items() if files.get(r) != b}
                      | {r for r, h in man.items() if r not in files or deploy.digest(files[r]) != h})

    def send(self, v, host, viewer=False):
        """Version v deployed onto a StopHost."""
        files = {r: b.encode() for r, b in self.VERSIONS[v].items()}
        with mock.patch.object(deploy, "site", lambda *a, **k: files), mock.patch.object(deploy, "PAUSE", 0), \
                mock.patch.object(deploy, "viewer_commit", lambda public: (v * 40, [])), \
                mock.patch.object(deploy.review_sets, "issues", lambda numbers: {}), \
                mock.patch.object(deploy, "viewer_site", lambda commit: {"viewer/" + r: b for r, b in files.items()}), \
                mock.patch("sys.stdout", new_callable=io.StringIO):
            deploy.main(["--viewer"] if viewer else ["--dirty"], connect=lambda cfg, pw: host)

    def stopped(self, start, v, viewer, **how):
        """The host after each deploy of v onto `start` that stops, one for every write and for every file half sent."""
        for half in (False, True):
            for k in range(1, 1000):
                files = dict(start)
                try:
                    self.send(v, StopHost(files, stop=k, half=half, **how), viewer)
                except Stops as e:
                    yield f"{e}{', half way' if half else ''}", files
                else:
                    self.assertGreater(k, 4)
                    break

    def test_a_restart_after_any_stop_ends_with_exactly_one_version(self):
        # a deploy that stops leaves the host's record behind what is on it: a rollback skipped the files replaced since,
        # and left the new ones (the record went up every 20 files and at the end)
        for viewer in (False, True):
            a = {}
            self.send("a", StopHost(a), viewer)
            starts = {"nothing": {}, "a": a, **({} if viewer else {"a and a branch's set": self.branched(a)})}
            for (first, start), every in itertools.product(starts.items(), (3, 20)):
                wrong, n = [], 0
                with mock.patch.object(deploy, "MANIFEST_EVERY", every):
                    for at, files in self.stopped(start, "b", viewer):
                        for to in "ab":
                            n += 1
                            host = dict(files)
                            self.send(to, StopHost(host), viewer)
                            if bad := self.off(host, to, viewer, start):
                                wrong.append(f"{at}; then {to}: {', '.join(bad)}")
                with self.subTest(viewer=viewer, first=first, every=every):
                    self.assertEqual(wrong, [], f"{len(wrong)} of {n} restarts end with other files")

    def test_the_served_versions_packs_stay_one_deploy_longer(self):
        # (#1682: a page open on version a asks for its later pack after b went up; with c it goes)
        packs = {v: f"src/pack-later.{v * 10}.js" for v in "abcde"}
        sites = {v: {"index.html": f"page {v}", packs[v] + ".brotli": f"later {v}", "src/main.js": "main", "version.json": json.dumps({"commit": v * 40, "packs": v * 10})} for v in "abcde"}
        there = lambda host: sorted(r.split(".")[1][0] for r in host if r.startswith("src/pack-"))  # noqa: E731
        host = {}
        with mock.patch.object(self.__class__, "VERSIONS", {v: {**f, "reports/review/index.json": '{"sets": []}'} for v, f in sites.items()}):
            for v, want in (("a", "a"), ("b", "ab"), ("b", "b"), ("a", "ab"), ("c", "ac")):
                self.send(v, StopHost(host))
                self.assertEqual("".join(there(host)), want, v)
                self.assertEqual({r for r in json.loads(host[deploy.MANIFEST]) if r.startswith("src/pack-")}, {r for r in host if r.startswith("src/pack-")})
            # one that stopped: its packs go with the next and c's stay, or its own once its version.json was up
            served = set()
            for at, files in self.stopped(host, "d", False):
                self.send("e", StopHost(files))
                served.add("".join(there(files)))
            self.assertEqual(served, {"ce", "de"})

    def test_a_second_stop_and_a_dropped_answer_leave_the_record_whole_too(self):
        # the record itself is replaced by a delete and a rename: it is never the only copy while it is written over
        for viewer in (False, True):
            a = {}
            self.send("a", StopHost(a), viewer)
            start = a if viewer else self.branched(a)
            wrong, n = [], 0
            ends = [(f"dropped after {d}, {at}", files) for d in range(1, 45) for at, files in self.stopped(start, "b", viewer, drop=d)]
            ends += [(f"{one}; {two}", files) for one, left in self.stopped(start, "b", viewer) for two, files in self.stopped(left, "a", viewer)]
            seen = set()
            for at, files in ends:
                key = tuple(sorted(files.items()))
                if key in seen:  # (the same host as after another stop)
                    continue
                seen.add(key)
                for to in "ab":
                    n += 1
                    host = dict(files)
                    self.send(to, StopHost(host), viewer)
                    if bad := self.off(host, to, viewer, start):
                        wrong.append(f"{at}; then {to}: {', '.join(bad)}")
            with self.subTest(viewer=viewer):
                self.assertEqual(wrong[:5], [], f"{len(wrong)} of {n} restarts end with other files")

    def test_a_review_set_that_stops_loses_no_other_branchs_set(self):
        # (the host's index is the only list of the branches' sets: the checkout cannot make it again)
        host, wt = {}, os.path.join(self.tmp, "wt")
        self.send("a", StopHost(host))
        host = self.branched(host)
        os.makedirs(os.path.join(wt, "reports", "review"))
        for n in ("mine", "third"):
            with open(os.path.join(wt, "reports", "review", n + ".json"), "w") as fh:
                fh.write(n)
        ours = {"sets": [{"file": f"reports/review/{n}.json", "issue": 3} for n in ("mine", "third")], "questions": []}

        def put(name, host):
            with mock.patch.object(deploy, "ROOT", wt), mock.patch.object(deploy, "git", lambda *a: "3-y"), mock.patch.object(deploy, "PAUSE", 0), \
                    mock.patch.object(review_sets, "build", return_value=ours), mock.patch("sys.stdout", new_callable=io.StringIO):
                deploy.main(["--review-set", f"reports/review/{name}.json"], connect=lambda cfg, pw: host)

        def lists(files):
            return {s["file"].rsplit("/", 1)[-1] for s in json.loads(files["reports/review/index.json"])["sets"]}
        for k in range(1, 20):
            files = dict(host)
            try:
                put("mine", StopHost(files, stop=k))
            except Stops as e:
                for what, then in (("another set", lambda h: put("third", h)), ("a deploy", lambda h: self.send("a", h)), ("the next version", lambda h: self.send("b", h))):
                    left = dict(files)
                    then(StopHost(left))
                    with self.subTest(at=str(e), then=what):
                        self.assertIn("branch.json", lists(left))
                        self.assertNotIn("reports/review/index.json.part", left)
            else:
                self.assertEqual(lists(files), {"a.json", "branch.json", "mine.json"})
                break
        self.assertGreater(k, 5)

    def test_the_record_says_what_is_uncertain_before_anything_changes(self):
        for viewer, folder in ((False, ""), (True, "viewer/")):
            host, seen = {}, []
            self.send("a", StopHost(host), viewer)
            before = json.loads(host[folder + deploy.MANIFEST])

            def watch(op, rel, files, folder=folder, seen=seen):
                if deploy.MANIFEST not in rel and op != "MKD" and not seen:
                    seen.append(json.loads(files[folder + deploy.MANIFEST]))
            self.send("b", StopHost(host, watch=watch), viewer)
            after = json.loads(host[folder + deploy.MANIFEST])
            changing = {r for r in {*before, *after} if before.get(r) != after.get(r)}
            with self.subTest(viewer=viewer):
                self.assertEqual({r for r in {*before, *seen[0]} if before.get(r) != seen[0].get(r)}, changing)
                self.assertFalse([r for r in changing if seen[0].get(r, before.get(r)) in (None, before.get(r), after.get(r))])
            # nothing to change: the version and the record go up, once each, as ever
            again = StopHost(host)
            self.send("b", again, viewer)
            with self.subTest(viewer=viewer, again=True):
                self.assertEqual(again.stors, [folder + "version.json.part", folder + deploy.MANIFEST + ".part"])

    def test_the_update_mark_names_what_the_host_serves(self):
        # #1459: before the first file, the host's own version.json with "updating"; the new one last, without it
        served = {"commit": "a" * 40, "subject": "the old one", "deployed": "2026-12-01T10:00:00+01:00", "by": "Ö"}
        with open(os.path.join(self.server, "version.json"), "w", encoding="utf-8") as fh:
            json.dump(served, fh, ensure_ascii=False)
        stored = []

        class Keeps(FakeFtp):
            def storbinary(s, cmd, fh):
                body = fh.read()
                if cmd.endswith(" version.json.part"):
                    stored.append(json.loads(body))
                return super().storbinary(cmd, io.BytesIO(body))

        self.ftp = Keeps(self.server)
        deploy.main(["--dirty"], connect=lambda cfg, pw: self.ftp)
        up = [r for op, r in self.ftp.log if op == "STOR"]
        self.assertEqual(up[:2], [deploy.MANIFEST + ".part", "version.json.part"], "the mark before any file, after the manifest (#1654)")
        self.assertEqual(up[-2], "version.json.part", "the new version last, before the manifest")
        self.assertEqual(len(stored), 2)
        mark, final = stored
        commit = final["commit"]
        self.assertEqual({k: mark[k] for k in served}, served, "the mark still names what the host serves")
        self.assertEqual(mark["updating"]["to"], commit)
        self.assertRegex(mark["updating"]["since"], r"^\d{4}-\d\d-\d\dT")
        self.assertNotIn("updating", final)
        self.assertEqual(json.load(open(os.path.join(self.server, "version.json"), encoding="utf-8")), final)
        # nothing to change: no mark, the version alone
        stored.clear()
        self.ftp = Keeps(self.server)
        deploy.main(["--dirty"], connect=lambda cfg, pw: self.ftp)
        self.assertEqual(len(stored), 1)
        self.assertNotIn("updating", stored[0])

    def test_a_mark_left_by_a_stopped_deploy_keeps_its_time(self):
        since = "2026-12-20T21:00:00+01:00"
        left = json.dumps({"commit": "b" * 40, "updating": {"to": "c" * 40, "since": since}}).encode()
        mark = json.loads(deploy.updating(left, "d" * 40, now="2026-12-20T22:00:00+01:00"))
        self.assertEqual(mark, {"commit": "b" * 40, "updating": {"to": "d" * 40, "since": since}})
        for served in (None, b"", b"not json", b"[1]"):
            self.assertEqual(json.loads(deploy.updating(served, "d" * 40, now="t")), {"updating": {"to": "d" * 40, "since": "t"}})
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            self.run_deploy("--dry-run")
        self.assertFalse(os.path.exists(os.path.join(self.server, "version.json")), "a dry run marks nothing")

    def host_index(self):
        with open(os.path.join(self.server, "reports", "review", "index.json"), encoding="utf-8") as fh:
            return {s["file"].rsplit("/", 1)[-1]: s for s in json.load(fh)["sets"]}

    def branch_set(self, branch, name, issue):
        """deploy.py --review-set run in a branch's worktree that has one set, name."""
        wt = os.path.join(self.tmp, branch)
        os.makedirs(os.path.join(wt, "reports", "review"))
        with open(os.path.join(wt, "reports", "review", name), "w", encoding="utf-8") as fh:
            json.dump({"issue": issue, "title": name, "findings": [{"x": 1, "y": 2, "line": 17}]}, fh)
        ftp = FakeFtp(self.server)
        with mock.patch.object(deploy, "ROOT", wt), mock.patch.object(deploy, "git", lambda *a: branch):
            deploy.main(["--review-set", f"reports/review/{name}"], connect=lambda cfg, pw: ftp)
        return [r for op, r in ftp.log if op == "STOR"]

    def test_a_branch_set_joins_the_hosts_index_and_a_deploy_of_main_keeps_it(self):
        # #1076: each upload by hand replaced the whole index, and each deploy of main dropped the branches' sets
        # (#447, and twice on 2026-12-05)
        state = {715: "OPEN", 1068: "OPEN"}
        for p in (mock.patch.object(review_sets, "build", BUILD_REVIEW_INDEX),
                  mock.patch.object(review_sets, "issues", lambda ns: {n: {"title": "t", "state": state.get(n, "OPEN")} for n in ns}),
                  mock.patch.object(review_sets, "questions", lambda: [])):
            p.start()
            self.addCleanup(p.stop)
        self.run_deploy()
        mains = set(self.host_index())
        man = open(os.path.join(self.server, deploy.MANIFEST), "rb").read()
        self.assertEqual(self.branch_set("715-landmarks", "landmarks.json", 715),
                         ["reports/review/landmarks.json.part", "reports/review/index.json.part"])
        # (a branch's worktree has no deploy.local.json: the deploy checkout's is read)
        with mock.patch.object(deploy, "DEPLOY_CHECKOUT_CONFIG", deploy.CONFIG), \
                mock.patch.object(deploy, "CONFIG", os.path.join(self.tmp, "none.json")):
            self.branch_set("1068-signals", "signals.json", 1068)
        idx = self.host_index()
        self.assertEqual(set(idx), mains | {"landmarks.json", "signals.json"}, "the second upload kept the first")
        self.assertEqual((idx["landmarks.json"]["branch"], idx["signals.json"]["branch"]), ("715-landmarks", "1068-signals"))
        self.assertEqual(open(os.path.join(self.server, deploy.MANIFEST), "rb").read(), man, "the manifest left alone")
        # a deploy of main keeps both; the sets' files stay
        up, gone = self.run_deploy()
        self.assertEqual(set(self.host_index()), mains | {"landmarks.json", "signals.json"})
        self.assertFalse({r for r in gone if "review" in r})
        # its issue closed, a set leaves the index; a file gone from the host takes its set along
        state[1068] = "CLOSED"
        os.remove(os.path.join(self.server, "reports", "review", "landmarks.json"))
        self.run_deploy()
        self.assertEqual(set(self.host_index()), mains)
        # not a set, or another target: refused
        with self.assertRaises(SystemExit):
            deploy.main(["--review-set", "reports/review/nothing.json"], connect=lambda cfg, pw: FakeFtp(self.server))
        with self.assertRaises(SystemExit):
            deploy.main(["--review-set", "--target", "alpha"], connect=lambda cfg, pw: FakeFtp(self.server))

    def test_merge_newer_wins(self):
        out = reviews.merge({"meta": {"a": 1}, "items": {"k": {"v": 1, "t": 5}}},
                            {"meta": {"b": 2}, "items": {"k": {"v": 2, "t": 4}, "j": {"v": 3, "t": 1}, 7: "bad"}})
        self.assertEqual(out, {"meta": {"a": 1, "b": 2}, "items": {"k": {"v": 1, "t": 5}, "j": {"v": 3, "t": 1}}})


class DataMatches(unittest.TestCase):
    def test_data_matches_when_status_finds_no_difference(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            self.assertFalse(deploy.data_matches(root), "no manifest")
            open(os.path.join(root, "data", "MANIFEST.json"), "w").close()
            # (10 differences: the printed "data: 10 differences" held "0 differences" and passed, #891)
            for diff, want in (([], True), ([("new", "a.bin")], True),
                               ([("changed", f"line{n}.json") for n in range(10)], False),
                               ([("new", "a.bin"), ("missing", "line17.json")], False),
                               ([("stale", "line17.json")], False)):
                with mock.patch.object(snapshot, "data_diff", lambda r, d=diff: d if r == root else None):
                    self.assertIs(deploy.data_matches(root), want, diff)


class CodePacks(unittest.TestCase):
    def test_a_site_starts_the_checkouts_own_packs(self):
        made = deploy.pack_code.build(deploy.ROOT)
        fresh = {"src/pack-game.0000000000.js", "src/main.js", "index.html"}
        with mock.patch.object(deploy, "files", lambda: iter(sorted(fresh - {"src/pack-game.0000000000.js"}))), mock.patch.object(deploy, "TIMETABLE_INPUTS", {}), \
                mock.patch.object(deploy, "hosted", dict), mock.patch.object(review_sets, "build", return_value={"sets": []}):
            site = deploy.site(deploy.git("rev-parse", "HEAD"), github=False)
        self.assertEqual(site["index.html"], made["index.html"])
        packs = {r for r in site if r.startswith("src/pack-")}
        self.assertEqual(packs, {r + deploy.PACKED_SUFFIX for r in made if r != "index.html"})
        for r in packs:
            self.assertEqual(brotli.decompress(site[r]), made[r.removesuffix(deploy.PACKED_SUFFIX)], r)
        self.assertEqual(json.loads(site["version.json"])["packs"], deploy.pack_code.hash_of(made))
        self.assertIn("src/main.js", site)  # (the plain modules go beside them)
        # the page and its packs go up in this order: no page before what it starts
        up, _ = deploy.plan({r: "1" for r in site}, {})
        self.assertLess(max(up.index(r) for r in packs), up.index("index.html"))

    def test_a_pack_left_on_disk_never_goes_up(self):
        import make_dist
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "src"))
            for f in ("main.js", "pack-game.0123456789.js", "pack-game.0123456789.js.map", "packages.js"):
                open(os.path.join(root, "src", f), "w").close()
            self.assertEqual(sorted(make_dist.files(root)), ["src/main.js", "src/packages.js"])

    def test_the_host_may_keep_a_pack_for_good_and_nothing_else(self):
        rule = re.search(r'<FilesMatch "([^"]+)">\n  <IfModule mod_headers.c>\n    Header set Cache-Control "public, max-age=31536000, immutable"', deploy.HTACCESS)
        for name, kept in (("pack-game.0123456789.js.brotli", True), ("pack-groundWorker.0123456789.js.map.brotli", True), ("packages.js", False), ("main.js", False), ("pack-game.js", False), ("index.html", False)):
            self.assertEqual(bool(re.search(rule[1], name)), kept, name)


class SiteFiles(unittest.TestCase):
    def test_tram_led_font_ships_only_with_the_game(self):
        import make_dist
        font = {"src/tramMatrix.js", "src/tramGlyphs.js"}
        self.assertTrue(font.issubset(make_dist.files()))
        self.assertTrue(font.isdisjoint(make_dist.viewer_files()))

    def test_build_only_files_stay_home(self):
        import make_dist
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            for f in ("line17.json", "line17.streets.bin", "line17.streets.json", "line17.ground.bin", "line17.ground.json"):
                open(os.path.join(root, "data", f), "w").close()
            self.assertEqual(sorted(make_dist.files(root)), ["data/line17.ground.bin", "data/line17.ground.json", "data/line17.json"])


class Done:
    def __init__(self, code=0):
        self.returncode = code


class TagRelease(unittest.TestCase):
    """--tag: an alpha released in one command (#721), git, GitHub and the steps faked."""
    T, C = "alpha-7", "c0ffee" * 6 + "abcd"
    OK = {"name": "tools", "status": "completed", "conclusion": "success"}
    LOGS = {"CHANGELOG.md": "## alpha-7 (15. 12. 2026)\n", "CHANGELOG.en.md": "## alpha-7 (2026-12-15)\n"}

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        cfg = os.path.join(self.tmp, "deploy.local.json")
        json.dump({"host": "ftp.example", "user": "u", "targets": {"alpha": {"user": "a", "url": "https://sim.example/", "public": True}}},
                  open(cfg, "w"))
        self.wt = os.path.join(self.tmp, f"tg-{self.T}")
        self.tags, self.remote, self.runs, self.logs, self.ran = {self.T: self.C}, {self.T: self.C}, [self.OK], dict(self.LOGS), []
        for p in (mock.patch.object(deploy, "CONFIG", cfg), mock.patch.object(deploy, "git", self.git),
                  mock.patch.object(deploy, "git_show", lambda c, n: self.logs.get(n, "") if c == self.C else ""),
                  mock.patch.object(deploy, "worktree_for", lambda t: self.wt),
                  mock.patch.object(deploy, "checkout_state", lambda wt: self.state)):
            p.start()
            self.addCleanup(p.stop)

    def git(self, *a):
        if a[:2] == ("tag", "-l"):
            return a[2] if a[2] in self.tags else ""
        if a[:3] == ("rev-parse", "--verify", "--quiet"):
            return self.tags[a[3].split("^")[0]]
        if a[0] == "ls-remote":
            return "\n".join(f"{c}\trefs/tags/{t}" for t, c in self.remote.items())
        if a[:2] == ("worktree", "add"):
            os.makedirs(a[3])
            self.ran.append(["git", *a])
            return ""
        raise AssertionError(a)

    def step(self, cmd, cwd=None, **kw):
        self.ran.append(cmd)
        if cmd[:3] == ["git", "worktree", "remove"]:
            shutil.rmtree(cmd[-1])
        return Done(self.fails if any(self.failing in c for c in cmd) else 0)

    fails, failing, state = 1, "nothing fails", (C, False)   # (a checkout of the tag already there: clean, at it)

    def release(self, *args, answer="y", tty=True):
        a = deploy.argparse.Namespace(tag=self.T, target="alpha", yes="--yes" in args, no_data="--no-data" in args)
        stdin = mock.Mock(isatty=lambda: tty)
        with mock.patch.object(deploy.sys, "stdin", stdin), mock.patch("sys.stdout", io.StringIO()) as out:
            try:
                deploy.release(a, json.load(open(deploy.CONFIG)), run=self.step, api=lambda path: {"check_runs": self.runs},
                               ask=lambda q: answer)
            finally:
                self.out = out.getvalue()

    def steps(self):
        """What ran, by name."""
        names = []
        for c in self.ran:
            s = " ".join(c)
            names.append("worktree add" if "worktree add" in s else "worktree remove" if "worktree remove" in s else
                         "data-fetch" if "snapshot.py data-fetch" in s else "release build" if "data_release.py build" in s else
                         "release upload" if "data_release.py upload" in s else "dry run" if "--dry-run" in s else
                         "deploy" if "deploy.py" in s else s)
        return names

    def test_tag_reads_the_deploy_checkouts_config(self):
        # A release checkout beside tg-deploy has no config of its own.
        with mock.patch.object(deploy, "DEPLOY_CHECKOUT_CONFIG", deploy.CONFIG), \
                mock.patch.object(deploy, "CONFIG", os.path.join(self.tmp, "runner", "deploy.local.json")), \
                mock.patch.object(deploy, "release") as release:
            deploy.main(["--target", "alpha", "--tag", self.T])
            args, conf = release.call_args.args
            self.assertEqual(args.tag, self.T)
            self.assertEqual(deploy.target(conf, args.target)["url"], "https://sim.example/")
            with self.assertRaisesRegex(SystemExit, "no deploy.local.json"):
                deploy.main(["--target", "alpha", "--dry-run"])

    def test_a_release_in_one_command(self):
        self.release()
        self.assertEqual(self.steps(), ["worktree add", "data-fetch", "release build", "dry run", "deploy", "release upload",
                                        "worktree remove"])
        dep = next(c for c in self.ran if "deploy.py" in " ".join(c) and "--dry-run" not in c)
        self.assertEqual(dep[-3:], ["tools/deploy.py", "--target", "alpha"])   # (the tag's own deploy.py, the normal deploy)
        build = next(c for c in self.ran if "build" in c)
        self.assertEqual(build[-4:], ["--root", self.wt, "--tag", self.T])
        self.assertFalse(os.path.exists(self.wt))
        self.assertIn("alpha-7 released", self.out)

    def test_without_the_data_release(self):
        self.release("--no-data")
        self.assertEqual(self.steps(), ["worktree add", "data-fetch", "dry run", "deploy", "worktree remove"])

    def test_it_asks_and_a_no_stops_after_the_dry_run(self):
        with self.assertRaises(SystemExit) as e:
            self.release(answer="n")
        self.assertEqual(str(e.exception), "not deployed")
        self.assertEqual(self.steps()[-1], "dry run")
        self.ran = []
        with self.assertRaises(SystemExit) as e:   # (nobody to ask: --yes says it; the checkout at the tag is reused)
            self.release(tty=False)
        self.assertIn("with --yes", str(e.exception))
        self.assertEqual(self.steps(), ["data-fetch", "release build", "dry run"])
        self.ran = []
        self.release("--yes", tty=False)
        self.assertIn("deploy", self.steps())

    def test_a_step_that_fails_stops_it_and_keeps_the_checkout(self):
        self.failing = "data_release.py"
        with self.assertRaises(SystemExit) as e:
            self.release()
        self.assertIn("the data release, built failed", str(e.exception))
        self.assertNotIn("deploy", self.steps())
        self.assertTrue(os.path.exists(self.wt))

    def test_refusals_before_anything_runs(self):
        cases = [("tags", {}, "no tag alpha-7 here"), ("remote", {}, "is not on GitHub"),
                 ("remote", {self.T: "beef" * 10}, "is not on GitHub"),
                 ("runs", [], "no passed check run: no check run 'tools'"),
                 ("runs", [{**self.OK, "conclusion": "failure"}], "no passed check run: tools: failure"),
                 ("logs", {"CHANGELOG.md": "## alpha-7 (koncept)\n", "CHANGELOG.en.md": self.LOGS["CHANGELOG.en.md"]},
                  "or a draft ('(koncept)', '(draft)'), in CHANGELOG.md")]
        for attr, value, said in cases:
            with self.subTest(said):
                saved = getattr(self, attr)
                setattr(self, attr, value)
                try:
                    with self.assertRaises(SystemExit) as e:
                        self.release()
                    self.assertIn(said, str(e.exception))
                    self.assertEqual(self.ran, [])
                finally:
                    setattr(self, attr, saved)

    def test_a_checkout_there_at_another_commit_is_not_taken(self):
        os.makedirs(self.wt)
        for state in (("deadbeef" * 5, False), (self.C, True)):
            self.state = state
            with self.assertRaises(SystemExit) as e:
                self.release()
            self.assertIn("not clean at alpha-7", str(e.exception))
            self.assertEqual(self.ran, [])


if __name__ == "__main__":
    unittest.main()
