#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""One layout: a container means the same thing to every program that opens it.

A .kp26 file is a ZIP archive. A ZIP archive can be read from its front
(entry after entry) or from its back (the list at the end), and a file can be
built so that the two ways find different entries, each set correctly
sealed. Until engine 0.5.3 and app 1.1.2 the app read from the front and the
Python tools from the back, so one file could show two contents.

docs/CONTAINER_SPEC.md ("Layout") now allows one arrangement only. It is
checked three times, by three pieces of code that share nothing: the engine
(walks the file from its first byte), the independent verifier (reads it
from its end) and the app (JavaScript). These tests build files by hand, byte
by byte, and ask all three the same question.

Run: python3 -m unittest discover -s tests -v   (from the repository root)"""
import base64, json, os, struct, subprocess, sys, tempfile, unittest, zipfile, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import kp26shrink as ks
import kp26verify as kv
from test_security import seal
from test_app import in_app, base_manifest, OPEN_ALL


# ---------------- a ZIP file written by hand ----------------
def head(name, data, *, need=20, flags=0, method=0, date=(0, 0x21), crc=None,
         packed=None, size=None, extra=b""):
    """The 30 bytes in front of an entry, its name and its extra field."""
    raw = name if isinstance(name, bytes) else name.encode("utf-8")
    return struct.pack("<4s5H3I2H", b"PK\x03\x04", need, flags, method, date[0], date[1],
                       zlib.crc32(data) if crc is None else crc,
                       len(data) if packed is None else packed,
                       len(data) if size is None else size, len(raw), len(extra)) + raw + extra


def line(name, data, at, *, made=20, need=20, flags=0, method=0, date=(0, 0x21), crc=None,
         packed=None, size=None, extra=b"", comment=b"", disk=0, internal=0, external=0):
    """One record of the list at the end of the file."""
    raw = name if isinstance(name, bytes) else name.encode("utf-8")
    return struct.pack("<4s6H3I5H2I", b"PK\x01\x02", made, need, flags, method, date[0], date[1],
                       zlib.crc32(data) if crc is None else crc,
                       len(data) if packed is None else packed,
                       len(data) if size is None else size, len(raw), len(extra), len(comment),
                       disk, internal, external, at) + raw + extra + comment


def end(count, list_size, list_at, *, disk=0, list_disk=0, here=None, comment=b"",
        comment_len=None):
    """The record that ends the file."""
    return struct.pack("<4s4H2IH", b"PK\x05\x06", disk, list_disk,
                       count if here is None else here, count, list_size, list_at,
                       len(comment) if comment_len is None else comment_len) + comment


class Built:
    """A file put together from its parts, so that a test can move, change
    or add any one of them. Left alone it is a correct container."""

    def __init__(self, entries):
        self.entries = [dict(name=n, data=d) for n, d in entries.items()]
        self.listed = None          # by default the list repeats the entries
        self.prefix = self.before_list = self.before_end = self.tail = b""
        self.end = {}

    def bytes(self):
        out = bytearray(self.prefix)
        for e in self.entries:
            out += e.get("gap", b"")
            e["at"] = len(out) - len(self.prefix)
            out += head(e["name"], e["data"], **e.get("head", {})) + e.get("body", e["data"])
        out += self.before_list
        list_at = len(out) - len(self.prefix)
        listed = self.entries if self.listed is None else self.listed
        lines = b"".join(line(e.get("listed_name", e["name"]), e["data"],
                              e["listed_at"] if "listed_at" in e else e["at"],
                              **e.get("line", {}))
                         for e in listed)
        out += lines + self.before_end
        said = dict(count=len(listed), list_size=len(lines), list_at=list_at)
        said.update(self.end)
        return bytes(out + end(**said) + self.tail)


def sealed(payload, **manifest):
    """The entries of a correctly sealed container for `payload`: canonical
    manifest, entry hashes, Merkle root."""
    m = base_manifest(payload, **manifest)
    mbytes = ks.canonical_json(m)
    hashes = {"manifest.json": ks.sha_bytes(mbytes), "payload.bin": ks.sha_bytes(payload)}
    integrity = {"format": "kp26shrink-integrity/1", "manifest_sha256": hashes["manifest.json"],
                 "entry_hashes": hashes, "merkle_root": ks.merkle_root(hashes)}
    return {"manifest.json": mbytes, "payload.bin": payload,
            "integrity.json": ks.canonical_json(integrity)}


def read_from_the_front(blob):
    """What a reader finds that walks the entries from the first byte and
    stops at the first thing that is not an entry (the app up to 1.1.1)."""
    found, at = {}, 0
    while blob[at:at + 4] == b"PK\x03\x04":
        packed, _, name_len, extra_len = struct.unpack("<IIHH", blob[at + 18:at + 30])
        name = blob[at + 30:at + 30 + name_len].decode()
        start = at + 30 + name_len + extra_len
        found[name] = blob[start:start + packed]
        at = start + packed
    return found


def read_from_the_back(path):
    """What a reader finds that trusts the list at the end (Python's zipfile,
    which the engine and the verifier used up to 0.5.2)."""
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist()}


def is_sealed(entries):
    """True if `entries` are a complete, correctly sealed container."""
    try:
        integ = json.loads(entries["integrity.json"])
        actual = {n: kv.sha(d) for n, d in entries.items()
                  if n not in ("integrity.json", "signature.json")}
        m = json.loads(entries["manifest.json"])
        return (actual == integ["entry_hashes"] and kv.merkle(actual) == integ["merkle_root"]
                and kv.sha(entries["payload." + m["payload_ext"]]) == m["payload_sha256"])
    except (KeyError, ValueError):
        return False


class ThreeCheckers(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)
        self.old_cwd = os.getcwd()
        self.work = self.dir / "work"
        self.work.mkdir()
        os.chdir(self.work)

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.td.cleanup()

    def engine(self, path):
        """(accepted, reason) from the engine."""
        try:
            return bool(ks.verify_container(path)["ok"]), ""
        except (ValueError, KeyError, TypeError) as e:
            return False, f"{type(e).__name__}: {e}"

    def verifier(self, path):
        report = kv.verify(path)
        return report["ok"], report.get("refusal", "")

    def app(self, paths):
        """{path: (accepted, reason)} from the app's own code, run under Node."""
        got = in_app(self, OPEN_ALL, {"files": [str(p) for p in paths]})
        return {p: (bool(got[str(p)].get("opened") and got[str(p)].get("ok")),
                    got[str(p)].get("error") or "; ".join(got[str(p)].get("failures") or []))
                for p in paths}

    def verdicts(self, files):
        """{name: {"engine": (ok, why), "verifier": ..., "app": ...}}"""
        paths = {}
        for name, blob in files.items():
            paths[name] = self.dir / (name.replace(" ", "_").replace("/", "_") + ".kp26")
            paths[name].write_bytes(blob)
        app = self.app(list(paths.values()))
        return {name: {"engine": self.engine(p), "verifier": self.verifier(p), "app": app[p]}
                for name, p in paths.items()}, paths


class TestOneLayout(ThreeCheckers):
    PAYLOAD_A = b"the content that one reader would be shown\n"
    PAYLOAD_B = b"and the other content, for the other reader\n"

    def test_containers_from_every_writer_are_accepted_by_all_three(self):
        files = {}
        # by hand, exactly as the specification describes it
        files["written by hand"] = Built(sealed(self.PAYLOAD_A)).bytes()
        # by Python's zipfile, which wrote every container up to engine 0.5.2
        seal(self.dir / "zipfile.kp26", base_manifest(self.PAYLOAD_A), {"payload.bin": self.PAYLOAD_A})
        files["written by zipfile"] = (self.dir / "zipfile.kp26").read_bytes()
        # by the engine as it is now, plain and signed
        src = self.dir / "notes.txt"
        src.write_bytes(self.PAYLOAD_A * 40)
        ks.pack(src, "exact", self.dir / "engine.kp26")
        files["written by the engine"] = (self.dir / "engine.kp26").read_bytes()
        ks.keygen(self.dir / "k.pem", self.dir / "k.pub")
        ks.sign_container(self.dir / "engine.kp26", self.dir / "k.pem", self.dir / "k.pub")
        files["signed by the engine"] = (self.dir / "engine.kp26").read_bytes()
        # by the app
        made = in_app(self, r'''
const{container}=await packFile(new File([Buffer.from(input.text)],"notes.txt"));
return Buffer.from(await container.arrayBuffer()).toString("base64");''',
                      {"text": (self.PAYLOAD_A * 40).decode()})
        files["written by the app"] = base64.b64decode(made)
        got, _ = self.verdicts(files)
        for name, said in got.items():
            for who, (ok, why) in said.items():
                with self.subTest(file=name, checker=who):
                    self.assertTrue(ok, why)

    def test_the_engine_writes_exactly_this_layout(self):
        entries = sealed(self.PAYLOAD_A)
        out = self.dir / "w.kp26"
        ks.write_layout(out, entries)
        self.assertEqual(out.read_bytes(), Built(entries).bytes())
        self.assertEqual(read_from_the_back(out), read_from_the_front(out.read_bytes()))
        self.assertEqual(ks.Container(out).names, list(entries))
        # a name or a size a container cannot have is refused before anything is written
        for bad in ("../x", "/x", "a\\b", "a b", "é", "", "a//b", "./a", "a/.", "x" * 256):
            with self.subTest(name=bad):
                target = self.dir / "never.kp26"
                with self.assertRaises(ks.LayoutError):
                    ks.write_layout(target, {"manifest.json": b"{}", bad: b"x"})
                self.assertFalse(target.exists())
        with self.assertRaises(ks.LayoutError):
            ks.write_layout(self.dir / "never.kp26",
                            {f"e/{i}": b"" for i in range(ks.MAX_ENTRIES + 1)})
        self.assertFalse((self.dir / "never.kp26").exists())

    def two_contents(self):
        """One file that holds container A at its front and container B at
        its back: A's entries, A's list and end record, then B's entries
        (at their true places in the file), B's list and B's end record."""
        a = Built(sealed(self.PAYLOAD_A, original_name="a.txt")).bytes()
        b = Built(sealed(self.PAYLOAD_B, original_name="b.txt"))
        b.prefix = a
        whole = bytearray(b.bytes())
        # B's list and end record give places counted from the start of the file
        b_entries = sealed(self.PAYLOAD_B, original_name="b.txt")
        at, lines = len(a), b""
        for name, data in b_entries.items():
            lines += line(name, data, at)
            at += 30 + len(name) + len(data)
        tail = lines + end(len(b_entries), len(lines), at)
        whole[len(whole) - len(tail):] = tail
        return bytes(whole)

    def test_one_file_cannot_show_two_contents(self):
        blob = self.two_contents()
        path = self.dir / "two.kp26"
        path.write_bytes(blob)
        # The trick is real: each way of reading finds a complete, correctly
        # sealed container, and they are not the same one.
        front, back = read_from_the_front(blob), read_from_the_back(path)
        self.assertTrue(is_sealed(front) and is_sealed(back))
        self.assertEqual(front["payload.bin"], self.PAYLOAD_A)
        self.assertEqual(back["payload.bin"], self.PAYLOAD_B)
        got, _ = self.verdicts({"two contents": blob})
        for who, (ok, why) in got["two contents"].items():
            with self.subTest(checker=who):
                self.assertFalse(ok, "one file, two contents, was accepted")
        self.assertIn("something follows it", got["two contents"]["engine"][1])
        self.assertIn("lie one after another from the first byte", got["two contents"]["verifier"][1])
        self.assertIn("not laid out as a .kp26 container", got["two contents"]["app"][1])
        # and the command line says so in one line and writes nothing
        for cmd, word in (("unpack", "LAYOUT REFUSED"), ("verify", "VERIFY FAILED"),
                          ("info", "layout"), ("inspect", "layout")):
            r = subprocess.run([sys.executable, str(ROOT / "kp26shrink.py"), cmd, str(path)],
                               capture_output=True, text=True)
            with self.subTest(cmd=cmd):
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertNotIn("Traceback", r.stderr)
                self.assertIn(word, r.stderr)
        self.assertEqual(list(self.work.iterdir()), [])

    def cases(self):
        E = sealed(self.PAYLOAD_A)
        deflate = zlib.compressobj(9, zlib.DEFLATED, -15)
        squeezed = deflate.compress(E["manifest.json"]) + deflate.flush()

        def built(change):
            b = Built(E)
            change(b)
            return b.bytes()

        def descriptor(b):
            e = b.entries[1]
            crc = zlib.crc32(e["data"])
            e["head"] = dict(flags=8, crc=0, packed=0, size=0)
            e["body"] = e["data"] + struct.pack("<4sIII", b"PK\x07\x08", crc, len(e["data"]), len(e["data"]))
            e["line"] = dict(flags=8)

        def hidden_signature(b):
            b.listed = list(b.entries)
            b.entries.append(dict(name="signature.json", data=b'{"algorithm":"Ed25519"}'))

        def alias(b):
            second = 30 + len("manifest.json") + len(b.entries[0]["data"])
            b.listed = b.entries + [dict(name="payload.bim", data=b.entries[1]["data"],
                                         listed_at=second)]

        zip64 = (struct.pack("<4sQHHIIQQQQ", b"PK\x06\x06", 44, 45, 45, 0, 0, 3, 3, 0, 0)
                 + struct.pack("<4sIQI", b"PK\x06\x07", 0, 0, 1))
        cases = {
            "bytes after the end record": lambda b: setattr(b, "tail", b"\0"),
            "a second file after the end record": lambda b: setattr(b, "tail", b"PK\x03\x04tail"),
            "bytes before the first entry": lambda b: setattr(b, "prefix", b"#!/bin/sh\n"),
            "a comment in the end record": lambda b: b.end.update(comment=b"hello"),
            "a comment length without a comment": lambda b: b.end.update(comment_len=4),
            "an entry that is deflated": lambda b: b.entries[0].update(
                head=dict(method=8, packed=len(squeezed)), body=squeezed,
                line=dict(method=8, packed=len(squeezed))),
            "an entry with a data descriptor": descriptor,
            "an entry that the list does not name": hidden_signature,
            "a list that names an entry twice": alias,
            "a list in another order": lambda b: setattr(b, "listed", b.entries[::-1]),
            "a list that is shorter": lambda b: setattr(b, "listed", b.entries[:2]),
            "bytes between two entries": lambda b: b.entries[1].update(gap=b"\0\0\0\0"),
            "bytes between the entries and the list": lambda b: setattr(b, "before_list", b"junk"),
            "bytes between the list and the end record": lambda b: setattr(b, "before_end", b"junk"),
            "ZIP64 records before the end record": lambda b: setattr(b, "before_end", zip64),
            "an extra field in front of an entry": lambda b: b.entries[0].update(
                head=dict(extra=b"\xfe\xca\0\0")),
            "an extra field in the list": lambda b: b.entries[0].update(line=dict(extra=b"\xfe\xca\0\0")),
            "a comment on an entry in the list": lambda b: b.entries[0].update(line=dict(comment=b"hi")),
            "a list with another CRC": lambda b: b.entries[1].update(line=dict(crc=1)),
            "a list with another size": lambda b: b.entries[1].update(line=dict(packed=1, size=1)),
            "a list with another name": lambda b: b.entries[1].update(listed_name="payload.bim"),
            "a list with another date": lambda b: b.entries[1].update(line=dict(date=(1, 0x21))),
            "a list with another version": lambda b: b.entries[1].update(line=dict(need=10)),
            "a list with another place": lambda b: b.entries[1].update(listed_at=1),
            "a list with a flag the entry has not": lambda b: b.entries[1].update(line=dict(flags=0x800)),
            "an entry on another disk": lambda b: b.entries[1].update(line=dict(disk=1)),
            "a CRC that is not the CRC of the data": lambda b: b.entries[1].update(
                head=dict(crc=7), line=dict(crc=7)),
            "stored, but two different sizes": lambda b: b.entries[1].update(
                head=dict(size=len(b.entries[1]["data"]) + 1),
                line=dict(size=len(b.entries[1]["data"]) + 1)),
            "a symbolic link": lambda b: b.entries[1].update(line=dict(external=0o120777 << 16, made=0x0314)),
            "an end record for another disk": lambda b: b.end.update(disk=1),
            "an end record with the list on another disk": lambda b: b.end.update(list_disk=1),
            "an end record that counts one more": lambda b: b.end.update(count=4),
            "an end record that counts one less here": lambda b: b.end.update(here=2),
            "an end record with another list size": lambda b: b.end.update(list_size=1),
            "an end record with another list place": lambda b: b.end.update(list_at=0),
        }
        files = {name: built(change) for name, change in cases.items()}
        for label, name in (("a name with a space", "pay load.bin"), ("a name with a backslash", "a\\b.bin"),
                            ("a name that climbs", "../payload.bin"), ("a name from the root", "/payload.bin"),
                            ("a name with a dot part", "./payload.bin"), ("a name with an empty part", "a//b.bin"),
                            ("a name that ends in a slash", "payloads/"), ("a name of nothing", ""),
                            ("a name of 256 characters", "x" * 256)):
            files[label] = Built({**E, name: b"x"}).bytes()
        utf8 = Built({**E, "é.bin": b"x"})
        utf8.entries[-1].update(head=dict(flags=0x800), line=dict(flags=0x800))
        files["a name outside ASCII"] = utf8.bytes()
        twice = Built(E)
        twice.entries.append(dict(name="payload.bin", data=b"another"))
        files["the same name twice"] = twice.bytes()
        whole = Built(E).bytes()
        files["cut off in the last record"] = whole[:-1]
        files["cut off in the list"] = whole[:-40]
        files["cut off in an entry"] = whole[:60]
        files["cut off in the first header"] = whole[:10]
        files["nothing at all"] = b""
        files["not a ZIP file"] = b"this is no container\n" * 8
        files["only an end record"] = end(0, 0, 0)
        # what an ordinary ZIP program writes when it compresses
        z = self.dir / "ordinary.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
            for name, data in E.items():
                f.writestr(name, data)
        files["saved again by an ordinary ZIP program"] = z.read_bytes()
        files["more than 10,000 entries"] = Built(
            {**E, **{f"e/{i}": b"" for i in range(ks.MAX_ENTRIES - 2)}}).bytes()
        return files

    def test_every_departure_from_the_layout_is_refused_by_all_three(self):
        files = self.cases()
        self.assertGreaterEqual(len(files), 50)
        got, paths = self.verdicts(files)
        for name, said in got.items():
            for who, (ok, why) in said.items():
                with self.subTest(file=name, checker=who):
                    self.assertFalse(ok, "accepted")
                    self.assertTrue(why, "refused without a reason")
        # and unpack writes nothing for any of them
        for name, path in paths.items():
            with self.subTest(file=name, what="unpack"):
                with self.assertRaises((SystemExit, ks.LayoutError)):
                    ks.unpack(path, None)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_exactly_10000_entries_are_still_a_container(self):
        E = sealed(self.PAYLOAD_A)
        blob = Built({**E, **{f"e/{i}": b"" for i in range(ks.MAX_ENTRIES - 3)}}).bytes()
        path = self.dir / "full.kp26"
        path.write_bytes(blob)
        self.assertEqual(len(ks.container_index(path)), ks.MAX_ENTRIES)
        with open(path, "rb") as f:
            self.assertEqual(len(kv.layout(f, len(blob), kv.MAX_ENTRIES, kv.MAX_EXTRACTED)), kv.MAX_ENTRIES)
        got = in_app(self, 'return Object.keys(await zipRead(new Blob([require("fs").readFileSync(input.f)]))).length;',
                     {"f": str(path)})
        self.assertEqual(got, ks.MAX_ENTRIES)

    def test_no_single_changed_byte_splits_the_three_checkers(self):
        # Every byte of a small container is changed in three ways, one at a
        # time. Whatever the change, the three checkers must give the same
        # answer: a file that one of them accepts and another refuses is how
        # two programs come to see two different things.
        blob = Built(sealed(b"kp26", original_name="n.txt")).bytes()
        files = {}
        for i, byte in enumerate(blob):
            for k, value in enumerate({byte ^ 0x01, byte ^ 0x80, 0xFF if byte != 0xFF else 0x00}):
                files[f"{i:04d}-{k}"] = blob[:i] + bytes([value]) + blob[i + 1:]
        got, _ = self.verdicts(files)
        split = {name: {who: v for who, v in said.items()} for name, said in got.items()
                 if len({ok for ok, _ in said.values()}) != 1}
        self.assertEqual(split, {}, f"{len(split)} of {len(files)} changes split the checkers")
        accepted = sorted(name for name, said in got.items() if said["engine"][0])
        # Accepted changes can only sit in the few fields that say nothing
        # about the content: who made the file, and file attributes.
        list_at = blob.index(b"PK\x01\x02")
        for name in accepted:
            i = int(name[:4])
            with self.subTest(byte=i):
                self.assertGreaterEqual(i, list_at)
                rel = (i - list_at)
                # walk the three records of the list
                at = 0
                for entry_name in ("manifest.json", "payload.bin", "integrity.json"):
                    size = 46 + len(entry_name)
                    if at <= rel < at + size:
                        field = rel - at
                        self.assertTrue(4 <= field < 6 or 36 <= field < 42,
                                        f"byte {field} of a list record was changed and accepted")
                        break
                    at += size
                else:
                    self.fail("a change outside the list records was accepted")
        self.assertTrue(accepted, "the test changed nothing harmless; it needs another look")
        self.assertLess(len(accepted), len(files) // 10)

    def test_a_file_of_4_gib_is_refused_before_it_is_read(self):
        big = self.dir / "big.kp26"
        try:
            with open(big, "wb") as f:
                f.write(Built(sealed(self.PAYLOAD_A)).bytes())
                f.truncate(4 * 1024**3)
        except OSError:
            self.skipTest("this file system cannot hold a sparse 4 GiB file")
        if big.stat().st_blocks * 512 > 64 * 1024 * 1024:
            self.skipTest("this file system does not store the file sparsely")
        with self.assertRaises(ks.LayoutError) as cm:
            ks.container_index(big)
        self.assertIn("4 GiB", str(cm.exception))
        self.assertIn("4 GiB", kv.verify(big)["refusal"])

    def test_what_a_file_holds_beyond_its_parts_is_never_loaded(self):
        """Two files of almost 4 GiB. One is a whole container with a long
        tail; in the other the end record calls nearly all of the file its
        list of entries. Both are refused, and neither tool loads the
        gigabytes to find that out."""
        import tracemalloc
        whole = Built(sealed(self.PAYLOAD_A)).bytes()
        size = 4 * 1024**3 - 4096
        end = bytearray(whole[-22:])
        struct.pack_into("<II", end, 12, size - 23, 1)      # "the list": byte 1 up to the end record
        tail, wide = self.dir / "tail.kp26", self.dir / "wide.kp26"
        try:
            with open(tail, "wb") as f:
                f.write(whole)
                f.truncate(size)
            with open(wide, "wb") as f:
                f.write(whole[:-22])
                f.seek(size - 22)
                f.write(end)
        except OSError:
            self.skipTest("this file system cannot hold a sparse 4 GiB file")
        for path in (tail, wide):
            if path.stat().st_blocks * 512 > 64 * 1024 * 1024:
                self.skipTest("this file system does not store the file sparsely")
        for path in (tail, wide):
            with self.subTest(file=path.name):
                tracemalloc.start()
                try:
                    with self.assertRaises(ks.LayoutError):
                        ks.container_index(path)
                    report = kv.verify(path)
                    peak = tracemalloc.get_traced_memory()[1]
                finally:
                    tracemalloc.stop()
                self.assertFalse(report["ok"])
                self.assertLess(peak, 64 * 1024 * 1024, "the tools loaded what they refuse")
        self.assertIn("longer than its entries can make it", kv.verify(wide)["refusal"])


if __name__ == "__main__":
    unittest.main()
