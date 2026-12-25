#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""Security tests: a container is data from somewhere else.

A correctly sealed container can still be hostile: the seal proves that the
bytes are the ones its maker wrote, not that its maker is a friend. These
tests build such containers by hand (valid hashes, valid Merkle root, valid
canonical manifest) and check that neither tool lets a name inside them
choose where a file is written.

Run: python3 -m unittest discover -s tests -v   (from the repository root)"""
import json, os, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import kp26shrink as ks
import kp26verify as kv

# Names that must never be accepted as a file name from a container.
HOSTILE_NAMES = [
    "../escape.txt", "../../escape.txt", "sub/escape.txt", "/tmp/kp26-escape.txt",
    "..\\escape.txt", "sub\\escape.txt", "C:escape.txt", "C:\\escape.txt",
    "1:escape.txt", "..", ".", "", "nul\x00byte.txt", "line\nbreak.txt",
    "tab\tname.txt", "del\x7fname.txt", "x" * 256,
]
# Ordinary names that must keep working.
PLAIN_NAMES = [
    "notes.txt", "records.json", ".hidden", "name with spaces.txt",
    "ünïcödé.txt", "नोट.txt", "ab:c.txt", "2026-12-24T23h55.log",
    "no_extension", "two.dots.tar.gz", "x" * 255,
]
HOSTILE_EXTS = ["", "a/b", "json/..", "../x", "a b", "é", "x" * 17, "a.b", "a\\b"]


def seal(path, manifest, payloads):
    """Write a correctly sealed v2 container with NO check of its content:
    canonical manifest, entry hashes, Merkle root. This is what someone
    hostile would do. The tools' own writer refuses such names, so the tests
    cannot use it to build them."""
    mbytes = ks.canonical_json(manifest)
    hashes = {"manifest.json": ks.sha_bytes(mbytes)}
    hashes.update({name: ks.sha_bytes(data) for name, data in payloads.items()})
    integrity = {"format": "kp26shrink-integrity/1",
                 "manifest_sha256": hashes["manifest.json"],
                 "entry_hashes": hashes, "merkle_root": ks.merkle_root(hashes)}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        z.writestr("manifest.json", mbytes)
        for name, data in payloads.items():
            z.writestr(name, data)
        z.writestr("integrity.json", ks.canonical_json(integrity))
    return manifest


def sealed_recipe(path, filename=None, original_name="recipe.json",
                  payload_ext="json", extra=None):
    """Write a correctly sealed regenerative container. `filename` is what the
    recipe says its output is called; nothing in the seal depends on it being
    a safe name, which is exactly the point of these tests."""
    recipe = {"generator": "text-repeat", "text": "kp26 ", "repeats": 10}
    _, generated = ks.generate_from_recipe(recipe)
    if filename is not None:
        recipe["filename"] = filename
    payload = ks.canonical_json(recipe)
    manifest = {
        "format": "kp26shrink/2", "original_name": original_name,
        "kind": "recipe", "mode": "regenerative",
        "original_bytes": len(generated),
        "original_sha256": ks.sha_bytes(generated),
        "strategy": "recipe:text-repeat", "payload_ext": payload_ext,
        "payload_bytes": len(payload), "payload_sha256": ks.sha_bytes(payload),
        "exact_reconstruction": True, "quality_db": None,
    }
    manifest.update(extra or {})
    seal(path, manifest, {f"payload.{payload_ext}": payload})
    return generated


class Sandbox(unittest.TestCase):
    """Each test runs inside  <tmp>/outer/work  . A file that escapes its
    folder shows up in <tmp>/outer or in <tmp>, where the test looks for it."""
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.top = Path(self.td.name)
        self.box = self.top / "containers"; self.box.mkdir()
        self.outer = self.top / "outer"; self.outer.mkdir()
        self.work = self.outer / "work"; self.work.mkdir()
        self.old_cwd = os.getcwd()
        os.chdir(self.work)

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.td.cleanup()

    def assert_nothing_escaped(self):
        self.assertEqual(sorted(p.name for p in self.top.iterdir()),
                         ["containers", "outer"], "a file escaped to the top folder")
        self.assertEqual([p.name for p in self.outer.iterdir()], ["work"],
                         "a file was written outside the working folder")

    def assert_both_refuse(self, container, *reasons):
        """Both verifiers refuse, each naming one of the expected reasons,
        and unpack writes nothing at all."""
        with self.assertRaises(ValueError) as cm:
            ks.verify_container(container)
        self.assertTrue(any(r in str(cm.exception) for r in reasons), str(cm.exception))
        report = kv.verify(container)
        self.assertFalse(report["ok"], report)
        self.assertTrue(any(r in report["refusal"] for r in reasons), report["refusal"])
        with self.assertRaises(SystemExit):
            ks.unpack(container, None)
        self.assertEqual(list(self.work.iterdir()), [], "unpack left a file behind")
        self.assert_nothing_escaped()


class TestNameRule(unittest.TestCase):
    def test_both_tools_apply_the_same_rule(self):
        for name in HOSTILE_NAMES:
            with self.assertRaises(ValueError, msg=repr(name)):
                ks.safe_file_name(name)
            self.assertFalse(kv.plain_name(name), repr(name))
        for name in PLAIN_NAMES:
            self.assertEqual(ks.safe_file_name(name), name)
            self.assertTrue(kv.plain_name(name), repr(name))

    def test_names_that_are_not_text_are_refused(self):
        for bad in (None, 5, 1.5, True, ["a.txt"], {"a": 1}, b"a.txt"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                ks.safe_file_name(bad)
            self.assertFalse(kv.plain_name(bad), repr(bad))


class TestRecipeNames(Sandbox):
    def test_recipe_file_name_cannot_leave_the_folder(self):
        for i, name in enumerate(HOSTILE_NAMES):
            if name == "":
                continue  # an empty name is covered by the rule test; JSON keeps it
            c = self.box / f"hostile_{i}.kp26"
            sealed_recipe(c, filename=name)
            with self.subTest(name=name):
                self.assert_both_refuse(c, "plain file name")

    def test_generate_from_recipe_refuses_a_hostile_name(self):
        for name in HOSTILE_NAMES:
            with self.assertRaises(ValueError, msg=repr(name)):
                ks.generate_from_recipe({"generator": "text-repeat", "text": "a",
                                         "repeats": 1, "filename": name})

    def test_default_output_stays_in_the_working_folder(self):
        c = self.box / "ok.kp26"
        generated = sealed_recipe(c, filename="records.txt")
        self.assertTrue(ks.verify_container(c)["ok"])
        self.assertTrue(kv.verify(c)["ok"])
        _, out, exact = ks.unpack(c, None)
        self.assertTrue(exact)
        self.assertEqual(out.name, "records_back.txt")
        self.assertEqual([p.name for p in self.work.iterdir()], ["records_back.txt"])
        self.assertEqual(out.read_bytes(), generated)
        self.assert_nothing_escaped()

    def test_output_path_given_by_the_user_is_used_exactly(self):
        # Before the fix a path ending in "_back.json" was silently replaced by
        # the recipe's own file name, written in the current folder.
        c = self.box / "ok.kp26"
        generated = sealed_recipe(c, filename="records.txt")
        chosen = self.box / "chosen_back.json"
        _, out, exact = ks.unpack(c, chosen)
        self.assertTrue(exact)
        self.assertEqual(Path(out), chosen)
        self.assertEqual(chosen.read_bytes(), generated)
        self.assertEqual(list(self.work.iterdir()), [])
        self.assert_nothing_escaped()

    def test_recipe_cannot_replace_an_existing_file(self):
        # The output is always "<stem>_back<type>": a recipe that names an
        # existing file (here the tool's own name) cannot overwrite it.
        victim = self.work / "kp26shrink.py"
        victim.write_text("print('the real tool')\n")
        c = self.box / "ok.kp26"
        sealed_recipe(c, filename="kp26shrink.py")
        _, out, _ = ks.unpack(c, None)
        self.assertEqual(out.name, "kp26shrink_back.py")
        self.assertEqual(victim.read_text(), "print('the real tool')\n")

    def test_command_line_refuses_and_writes_nothing(self):
        c = self.box / "hostile.kp26"
        sealed_recipe(c, filename="../escape.txt")
        r = subprocess.run([sys.executable, str(ROOT / "kp26shrink.py"), "unpack", str(c)],
                           capture_output=True, text=True, cwd=self.work)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Refusing", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        r = subprocess.run([sys.executable, str(ROOT / "kp26shrink.py"), "verify", str(c)],
                           capture_output=True, text=True, cwd=self.work)
        self.assertNotEqual(r.returncode, 0)
        r = subprocess.run([sys.executable, str(ROOT / "kp26verify.py"), str(c)],
                           capture_output=True, text=True, cwd=self.work)
        self.assertEqual(r.returncode, 1)
        self.assertIn("REFUSED", r.stdout)
        self.assertEqual(list(self.work.iterdir()), [])
        self.assert_nothing_escaped()


class TestManifestNames(Sandbox):
    def test_hostile_original_name_refused_by_both(self):
        for i, name in enumerate(HOSTILE_NAMES):
            c = self.box / f"name_{i}.kp26"
            sealed_recipe(c, filename="out.txt", original_name=name)
            with self.subTest(name=name):
                self.assert_both_refuse(c, "original_name")

    def test_hostile_payload_ext_refused_by_both(self):
        for i, ext in enumerate(HOSTILE_EXTS):
            c = self.box / f"ext_{i}.kp26"
            sealed_recipe(c, filename="out.txt", payload_ext=ext)
            with self.subTest(ext=ext):
                # "json/.." is already stopped one step earlier, as a path
                # traversal entry of the archive itself.
                self.assert_both_refuse(c, "payload_ext", "path traversal", "entry name", "outside plain ASCII")

    def test_hostile_generated_filename_refused_by_both(self):
        c = self.box / "gen.kp26"
        sealed_recipe(c, filename="out.txt", extra={"generated_filename": "../x.txt"})
        self.assert_both_refuse(c, "generated_filename")

    def test_wrong_types_are_refused_not_crashed(self):
        for i, bad in enumerate((None, 7, ["a"], {"a": 1})):
            c = self.box / f"type_{i}.kp26"
            sealed_recipe(c, filename="out.txt", original_name=bad)
            with self.subTest(bad=bad):
                self.assert_both_refuse(c, "original_name")

    def test_manifest_that_is_not_an_object_is_refused(self):
        c = self.box / "list.kp26"
        with zipfile.ZipFile(c, "w", zipfile.ZIP_STORED) as z:
            z.writestr("manifest.json", b"[1,2,3]")
            z.writestr("payload.bin", b"x")
        with self.assertRaises(ValueError):
            ks.verify_container(c)
        self.assertFalse(kv.verify(c)["ok"])
        with self.assertRaises(SystemExit):
            ks.unpack(c, None)
        self.assert_nothing_escaped()


class TestBundleNames(Sandbox):
    def _bundle(self, names):
        """A correctly sealed bundle whose items carry the given names."""
        items, payloads = [], {}
        for i, name in enumerate(names):
            data = f"item {i}\n".encode() * 20
            payloads[f"payloads/{i}.txt"] = data
            items.append({
                "original_name": name, "kind": "file",
                "original_bytes": len(data), "original_sha256": ks.sha_bytes(data),
                "strategy": "stored-raw", "payload": f"payloads/{i}.txt",
                "payload_ext": "txt", "payload_bytes": len(data),
                "payload_sha256": ks.sha_bytes(data),
                "exact_reconstruction": True, "quality_db": None})
        manifest = {"format": "kp26shrink-bundle/2", "mode": "exact", "items": items}
        c = self.box / "bundle.kp26"
        seal(c, manifest, payloads)
        return c, payloads

    def test_hostile_item_name_refused_by_both(self):
        for name in ("../escape.txt", "/tmp/kp26-escape.txt", "sub/x.txt", "C:x.txt"):
            c, _ = self._bundle(["fine.txt", name])
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    ks.verify_container(c)
                self.assertFalse(kv.verify(c)["ok"])
                with self.assertRaises(SystemExit):
                    ks.unpack(c, self.work / "out")
                self.assertFalse((self.work / "out").exists())
                self.assert_nothing_escaped()

    def test_items_that_share_a_name_do_not_replace_each_other(self):
        c, payloads = self._bundle(["same.txt", "same.txt", "same.txt"])
        self.assertTrue(ks.verify_container(c)["ok"])
        _, out_dir, results = ks.unpack(c, self.work / "out")
        names = sorted(p.name for p in out_dir.iterdir())
        self.assertEqual(names, ["same_back.txt", "same_back_2.txt", "same_back_3.txt"])
        got = sorted(Path(out).read_bytes() for _, out, _ in results)
        self.assertEqual(got, sorted(payloads.values()))
        self.assertTrue(all(exact for _, _, exact in results))

    def test_bundle_leaves_no_temporary_files(self):
        c, _ = self._bundle(["a.txt", "b.txt"])
        _, out_dir, _ = ks.unpack(c, self.work / "out")
        self.assertEqual(sorted(p.name for p in out_dir.iterdir()),
                         ["a_back.txt", "b_back.txt"])
        self.assert_nothing_escaped()

    def test_recipe_inside_a_bundle_stays_in_the_bundle_folder(self):
        recipe = {"generator": "text-repeat", "text": "kp26 ", "repeats": 10,
                  "filename": "regenerated.txt"}
        _, generated = ks.generate_from_recipe(recipe)
        payload = ks.canonical_json(recipe)
        item = {"original_name": "recipe.json", "kind": "recipe",
                "original_bytes": len(generated),
                "original_sha256": ks.sha_bytes(generated),
                "strategy": "recipe:text-repeat", "payload": "payloads/0.json",
                "payload_ext": "json", "payload_bytes": len(payload),
                "payload_sha256": ks.sha_bytes(payload),
                "exact_reconstruction": True, "quality_db": None}
        c = self.box / "bundle.kp26"
        seal(c, {"format": "kp26shrink-bundle/2", "mode": "exact",
                               "items": [item]}, {"payloads/0.json": payload})
        _, out_dir, results = ks.unpack(c, self.work / "out")
        self.assertEqual([p.name for p in out_dir.iterdir()], ["regenerated_back.txt"])
        self.assertEqual(sorted(p.name for p in self.work.iterdir()), ["out"])
        self.assertEqual(Path(results[0][1]).read_bytes(), generated)
        self.assert_nothing_escaped()


class TestPayloadBombs(Sandbox):
    """A few kilobytes that expand to a huge file must be stopped while they
    expand: the manifest declares the size, and unpack allows no more."""
    BIG = 64 * 1024 * 1024

    def _sealed_file(self, strategy, ext, payload, declared, original=b"x"):
        manifest = {
            "format": "kp26shrink/2", "original_name": "data.bin", "kind": "file",
            "mode": "exact", "original_bytes": declared,
            "original_sha256": ks.sha_bytes(original), "strategy": strategy,
            "payload_ext": ext, "payload_bytes": len(payload),
            "payload_sha256": ks.sha_bytes(payload),
            "exact_reconstruction": True, "quality_db": None}
        c = self.box / f"{strategy}.kp26"
        seal(c, manifest, {f"payload.{ext}": payload})
        return c

    def _compressors(self):
        import bz2, gzip, lzma, shutil
        zeros = bytes(self.BIG)
        out = {"lzma-9": ("lzma", lzma.compress(zeros, preset=1)),
               "bz2-9": ("bz2", bz2.compress(zeros, 1)),
               "gzip-9": ("gz", gzip.compress(zeros, 1, mtime=0))}
        for name, cmd, ext in (("zstd-19", ["zstd", "-1", "-q", "-c"], "zst"),
                               ("xz-9", ["xz", "-1", "-c"], "xz")):
            if shutil.which(cmd[0]):
                out[name] = (ext, subprocess.run(cmd, input=zeros, capture_output=True,
                                                 check=True).stdout)
        try:
            import brotli
            if "output_buffer_limit" in (brotli.Decompressor.process.__doc__ or ""):
                out["brotli-11"] = ("br", brotli.compress(zeros, quality=1))
        except ImportError:
            pass
        return out

    def test_payload_that_outgrows_its_declared_size_is_refused(self):
        for strategy, (ext, payload) in self._compressors().items():
            self.assertLess(len(payload), self.BIG // 100)
            c = self._sealed_file(strategy, ext, payload, declared=100)
            target = self.work / "bomb_back.bin"
            with self.subTest(strategy=strategy):
                self.assertTrue(ks.verify_container(c)["ok"])   # the seal is fine
                with self.assertRaises(SystemExit) as cm:
                    ks.unpack(c, target)
                self.assertIn("expands beyond", str(cm.exception))
                self.assertFalse(target.exists())

    def test_honest_payload_of_the_declared_size_still_unpacks(self):
        for strategy, (ext, payload) in self._compressors().items():
            original = bytes(self.BIG)
            c = self._sealed_file(strategy, ext, payload, declared=self.BIG,
                                  original=original)
            target = self.work / f"{ext}_back.bin"
            with self.subTest(strategy=strategy):
                _, out, exact = ks.unpack(c, target)
                self.assertTrue(exact)
                self.assertEqual(out.stat().st_size, self.BIG)
                out.unlink()

    def test_cut_short_payload_is_refused(self):
        import gzip
        whole = gzip.compress(b"kp26 " * 5000, 9, mtime=0)
        c = self._sealed_file("gzip-9", "gz", whole[:len(whole) // 2], declared=25000)
        with self.assertRaises(SystemExit) as cm:
            ks.unpack(c, self.work / "cut_back.bin")
        self.assertIn("cut short", str(cm.exception))
        self.assertEqual(list(self.work.iterdir()), [])

    def test_declared_size_must_be_a_sane_number(self):
        for bad in (None, -1, "100", 1.5, True, 5 * 1024**3):
            c = self._sealed_file("stored-raw", "bin", b"abc", declared=bad)
            with self.subTest(declared=bad):
                with self.assertRaises(SystemExit) as cm:
                    ks.unpack(c, self.work / "x_back.bin")
                self.assertIn("original_bytes", str(cm.exception))
        self.assertEqual(list(self.work.iterdir()), [])


class TestPackRefusesWhatUnpackWouldRefuse(Sandbox):
    """A name the container rules forbid is refused when packing, before any
    work, so nobody ends up with a container that no tool will open."""
    LEGAL_ON_LINUX = ["line\nbreak.txt", "1:30 notes.txt", "back\\slash.txt",
                      "tab\tname.txt"]

    def test_pack_refuses_such_a_file_name(self):
        for name in self.LEGAL_ON_LINUX:
            src = self.work / name
            src.write_bytes(b"kp26 " * 200)
            out = self.box / "out.kp26"
            with self.subTest(name=name):
                with self.assertRaises(SystemExit) as cm:
                    ks.pack(src, "exact", out)
                self.assertIn("PACK REFUSED", str(cm.exception))
                with self.assertRaises(SystemExit) as cm:
                    ks.pack_bundle([src], "exact", out)
                self.assertIn("PACK REFUSED", str(cm.exception))
                self.assertFalse(out.exists())
            src.unlink()
            out.unlink(missing_ok=True)   # so one failure is not counted again for the next name

    def test_the_writer_itself_refuses_hostile_names(self):
        base = {"format": "kp26shrink/2", "kind": "file", "payload_ext": "bin",
                "original_name": "ok.txt"}
        for field, bad in (("original_name", "../x.txt"), ("payload_ext", "a/b"),
                           ("generated_filename", "sub/x.txt")):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    ks.write_container(self.box / "w.kp26", {**base, field: bad},
                                       {"payload.bin": b"x"})
                self.assertFalse((self.box / "w.kp26").exists())


class TestAppMadeContainers(Sandbox):
    """The app stores the original file itself (as it is, or gzipped) for
    photos, audio, video and files alike. The Python tool must give those
    bytes back whatever the kind, under the original file type."""
    def _app_style(self, name, kind, original, gz):
        import gzip
        payload = gzip.compress(original, 6, mtime=0) if gz else original
        ext = "gz" if gz else name.rsplit(".", 1)[-1].lower()
        manifest = {
            "format": "kp26shrink/2", "original_name": name, "kind": kind,
            "mode": "exact", "original_bytes": len(original),
            "original_sha256": ks.sha_bytes(original),
            "strategy": "gzip (browser)" if gz else "stored-raw",
            "payload_ext": ext, "payload_bytes": len(payload),
            "payload_sha256": ks.sha_bytes(payload), "exact_reconstruction": True,
            "quality_db": None, "segment_min_db": None, "quality_measured": False,
            "tool_version": "kp26-shrink-os/1.1.0"}
        c = self.box / (name + ".kp26")
        seal(c, manifest, {f"payload.{ext}": payload})
        return c

    def test_every_kind_comes_back_byte_for_byte(self):
        cases = [("photo.jpg", "image", False), ("song.m4a", "audio", True),
                 ("clip.mov", "video", False), ("notes.txt", "file", True),
                 ("archive.bin", "file", False)]
        for name, kind, gz in cases:
            original = (name.encode() + b" kp26 app-made ") * 300
            c = self._app_style(name, kind, original, gz)
            with self.subTest(name=name):
                self.assertTrue(ks.verify_container(c)["ok"])
                self.assertTrue(kv.verify(c)["ok"])
                _, out, exact = ks.unpack(c, None)
                stem, suffix = name.rsplit(".", 1)
                self.assertEqual(out.name, f"{stem}_back.{suffix}")
                self.assertTrue(exact)
                self.assertEqual(out.read_bytes(), original)
        self.assert_nothing_escaped()


class TestExactPromise(Sandbox):
    """'Exact' is a promise the manifest makes. When the rebuilt data does not
    keep it, nothing is written."""
    def test_wrong_bytes_are_not_written(self):
        payload = b"these are not the promised bytes"
        manifest = {
            "format": "kp26shrink/2", "original_name": "report.txt", "kind": "file",
            "mode": "exact", "original_bytes": len(payload),
            "original_sha256": ks.sha_bytes(b"the promised bytes"),
            "strategy": "stored-raw", "payload_ext": "bin",
            "payload_bytes": len(payload), "payload_sha256": ks.sha_bytes(payload),
            "exact_reconstruction": True}
        c = self.box / "promise.kp26"
        seal(c, manifest, {"payload.bin": payload})
        for target in (None, self.work / "chosen.txt"):
            with self.subTest(target=target):
                with self.assertRaises(SystemExit) as cm:
                    ks.unpack(c, target)
                self.assertIn("RECONSTRUCTION MISMATCH", str(cm.exception))
                self.assertEqual(list(self.work.iterdir()), [])

    def test_wrong_pixels_are_not_written(self):
        import io
        from PIL import Image
        buf = io.BytesIO(); Image.new("RGB", (8, 8), (10, 20, 30)).save(buf, "PNG")
        manifest = {
            "format": "kp26shrink/2", "original_name": "photo.png", "kind": "image",
            "mode": "exact", "original_bytes": 999, "original_sha256": "0" * 64,
            "canonical_sha256": "f" * 64, "strategy": "png", "payload_ext": "png",
            "payload_bytes": len(buf.getvalue()),
            "payload_sha256": ks.sha_bytes(buf.getvalue()), "exact_reconstruction": True}
        c = self.box / "pixels.kp26"
        seal(c, manifest, {"payload.png": buf.getvalue()})
        with self.assertRaises(SystemExit) as cm:
            ks.unpack(c, None)
        self.assertIn("RECONSTRUCTION MISMATCH", str(cm.exception))
        self.assertEqual(list(self.work.iterdir()), [])


class TestPayloadDecoders(Sandbox):
    """A payload is handed only to the decoder its type names."""
    def _media(self, kind, ext, payload, strategy):
        manifest = {
            "format": "kp26shrink/2", "original_name": "media." + ext, "kind": kind,
            "mode": "small", "original_bytes": 1000, "original_sha256": "0" * 64,
            "canonical_sha256": "0" * 64, "strategy": strategy, "payload_ext": ext,
            "payload_bytes": len(payload), "payload_sha256": ks.sha_bytes(payload),
            "exact_reconstruction": False, "quality_db": 40.0}
        c = self.box / f"{kind}_{ext}.kp26"
        seal(c, manifest, {f"payload.{ext}": payload})
        return c

    def test_image_payload_must_be_webp_png_or_jpeg(self):
        import io
        from PIL import Image
        gif = io.BytesIO(); Image.new("RGB", (4, 4)).save(gif, "GIF")
        eps = b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 10 10\nshowpage\n"
        for label, payload in (("gif", gif.getvalue()), ("eps", eps), ("text", b"hello")):
            c = self._media("image", "webp", payload, "webp-q80")
            with self.subTest(payload=label):
                with self.assertRaises(SystemExit) as cm:
                    ks.unpack(c, None)
                self.assertIn("PAYLOAD REFUSED", str(cm.exception))
                self.assertEqual(list(self.work.iterdir()), [])

    def test_audio_payload_cannot_be_a_playlist(self):
        secret = self.box / "secret.wav"            # a file elsewhere on the disk
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                        "sine=frequency=440:duration=1", "-ac", "1", str(secret)],
                       check=True)
        playlists = {
            "hls": f"#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1.0,\n{secret}\n#EXT-X-ENDLIST\n",
            "concat": f"ffconcat version 1.0\nfile '{secret}'\n",
        }
        for label, text in playlists.items():
            for ext in ("opus", "flac", "mp3", "wav"):
                c = self._media("audio", ext, text.encode(), "opus-48k")
                with self.subTest(playlist=label, ext=ext):
                    with self.assertRaises(SystemExit) as cm:
                        ks.unpack(c, None)
                    self.assertIn("PAYLOAD REFUSED", str(cm.exception))
                    self.assertEqual(list(self.work.iterdir()), [])
        c = self._media("audio", "m3u8", playlists["hls"].encode(), "opus-48k")
        with self.assertRaises(SystemExit) as cm:
            ks.unpack(c, None)
        self.assertIn("unknown audio payload type", str(cm.exception))
        self.assert_nothing_escaped()

    def test_real_audio_payloads_still_unpack(self):
        wav = self.box / "tone.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                        "sine=frequency=440:duration=1", "-ac", "1", str(wav)], check=True)
        for ext, args in (("flac", ["-c:a", "flac"]), ("opus", ["-c:a", "libopus"]),
                          ("mp3", ["-c:a", "libmp3lame"])):
            enc = self.box / f"tone.{ext}"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), *args, str(enc)],
                           check=True)
            c = self._media("audio", ext, enc.read_bytes(), "test-" + ext)
            with self.subTest(ext=ext):
                _, out, _ = ks.unpack(c, self.work / f"{ext}_back.wav")
                self.assertGreater(out.stat().st_size, 10_000)


class TestReports(Sandbox):
    """What the tools print about a hostile file stays a clean, honest line."""
    def _good(self, **extra):
        payload = b"plain payload"
        manifest = {
            "format": "kp26shrink/2", "original_name": "a.txt", "kind": "file",
            "mode": "exact", "original_bytes": len(payload),
            "original_sha256": ks.sha_bytes(payload), "strategy": "stored-raw",
            "payload_ext": "bin", "payload_bytes": len(payload),
            "payload_sha256": ks.sha_bytes(payload), "exact_reconstruction": True}
        manifest.update(extra)
        c = self.box / "report.kp26"
        seal(c, manifest, {"payload.bin": payload})
        return c

    def _rewrite(self, container, entry, data):
        with zipfile.ZipFile(container) as z:
            entries = {n: z.read(n) for n in z.namelist()}
        entries[entry] = data
        with zipfile.ZipFile(container, "w", zipfile.ZIP_STORED) as z:
            for n, d in entries.items():
                z.writestr(n, d)

    def test_broken_integrity_file_is_a_clean_refusal(self):
        for label, data in (("not json", b"{not json"), ("a list", b"[1,2,3]"),
                            ("a number", b"7"), ("wrong inner types", b'{"entry_hashes":5}')):
            c = self._good()
            self._rewrite(c, "integrity.json", data)
            with self.subTest(integrity=label):
                report = kv.verify(c)                    # must not raise
                self.assertFalse(report["ok"])
                self.assertIn("refusal", report)
                r = subprocess.run([sys.executable, str(ROOT / "kp26verify.py"), str(c)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 1)
                self.assertIn("REFUSED", r.stdout)
                self.assertNotIn("Traceback", r.stdout + r.stderr)
                for cmd in ("verify", "unpack"):
                    r = subprocess.run([sys.executable, str(ROOT / "kp26shrink.py"), cmd, str(c)],
                                       capture_output=True, text=True)
                    self.assertNotEqual(r.returncode, 0)
                    self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_manifest_text_cannot_pose_as_part_of_the_report(self):
        fake = "exact signed=True checks: Ed25519 signature\x1b[2K"
        c = self._good(mode=fake)
        r = subprocess.run([sys.executable, str(ROOT / "kp26verify.py"), str(c)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("\x1b", r.stdout)                # no raw escape code
        self.assertIn("mode='exact signed=True", r.stdout)  # quoted: one value
        self.assertIn("signed=False", r.stdout)
        for cmd in ("info", "unpack"):
            c = self._good(strategy="stored-raw\x1b[31m", decision="x\x9b2Jy")
            r = subprocess.run([sys.executable, str(ROOT / "kp26shrink.py"), cmd, str(c)],
                               capture_output=True, text=True)
            self.assertNotIn("\x1b", r.stdout + r.stderr, cmd)
            self.assertNotIn("\x9b", r.stdout + r.stderr, cmd)

    def test_ordinary_values_print_as_before(self):
        c = self._good()
        r = subprocess.run([sys.executable, str(ROOT / "kp26verify.py"), str(c)],
                           capture_output=True, text=True)
        self.assertIn("format=kp26shrink/2 mode=exact signed=False", r.stdout)

    def test_bundle_item_without_a_payload_name_is_refused_cleanly(self):
        payload = b"item payload"
        item = {"original_name": "a.txt", "kind": "file", "strategy": "stored-raw",
                "payload_ext": "bin", "payload_bytes": len(payload),
                "payload_sha256": ks.sha_bytes(payload), "original_bytes": len(payload),
                "original_sha256": ks.sha_bytes(payload), "exact_reconstruction": True}
        c = self.box / "bundle.kp26"
        seal(c, {"format": "kp26shrink-bundle/2", "mode": "exact", "items": [item]},
             {"payloads/0.bin": payload})
        r = subprocess.run([sys.executable, str(ROOT / "kp26shrink.py"), "unpack", str(c)],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertEqual(list(self.work.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
