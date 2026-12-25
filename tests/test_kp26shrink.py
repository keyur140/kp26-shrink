#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""Phase 1 test suite: measurement gates, container integrity, corruption.
Run: python3 -m unittest test_kp26shrink -v   (from this folder)"""
import io, json, os, subprocess, sys, tempfile, unittest, zipfile
from unittest import mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import kp26shrink as ks

def make_image(path, size=(320, 240)):
    from PIL import Image
    import numpy as np
    x = np.linspace(0, 255, size[0])[None, :].repeat(size[1], 0)
    y = np.linspace(0, 255, size[1])[:, None].repeat(size[0], 1)
    img = np.stack([x, y, 255 - x], -1).astype(np.uint8)
    img[40:90, 40:120] = (200, 30, 30)
    Image.fromarray(img).save(path, format="PNG")

def make_audio(path, seconds=3):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                    "-i", f"sine=frequency=440:duration={seconds}",
                    "-ac", "1", str(path)], check=True)

def make_video(path, vfr=False, seconds=3):
    # testsrc2 = moving pattern; VFR variant drops frames irregularly,
    # mimicking phone variable-frame-rate timing.
    vf = "fps=30" + (",select='not(mod(n\\,7))'" if vfr else "")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                    "-i", f"testsrc2=size=320x240:rate=30:duration={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=660:duration={seconds}",
                    "-map", "0:v", "-map", "1:a", "-vf", vf, "-fps_mode", "vfr" if vfr else "cfr",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", "-f", "mp4", str(path)], check=True)

class TestCanonicalAndMerkle(unittest.TestCase):
    def test_canonical_stable(self):
        a = ks.canonical_json({"b": 1, "a": [2, 3]})
        b = ks.canonical_json({"a": [2, 3], "b": 1})
        self.assertEqual(a, b)

    def test_merkle_detects_change(self):
        h1 = {"manifest.json": ks.sha_bytes(b"m"), "payload.mp4": ks.sha_bytes(b"x")}
        h2 = dict(h1, **{"payload.mp4": ks.sha_bytes(b"y")})
        self.assertNotEqual(ks.merkle_root(h1), ks.merkle_root(h2))

class TestGateLogic(unittest.TestCase):
    def cand(self, **kw):
        base = dict(strategy="t", ext="mp4", data=b"x" * 100, exact=False,
                    quality_db=40.0, segment_min_db=38.0, encode_seconds=1.0,
                    checks={"av_drift_ms": 10.0, "resolution_match": True},
                    canonical_sha="0" * 64)
        base.update(kw)
        return base

    def gate(self, c, mode="small"):
        # reuse evaluate's gate rules via a monkeypatched candidate fn
        orig = ks.video_candidates
        ks.video_candidates = lambda src, m, tmp: [c]
        try:
            with tempfile.TemporaryDirectory() as td:
                # Since 0.5.3 the ways of keeping the file itself are tried
                # on a video too, so evaluate needs a file that it can read.
                src = Path(td) / "x.mp4"
                src.write_bytes(b"stands for a video in this test")
                _, cands = ks.evaluate(src, mode)
        finally:
            ks.video_candidates = orig
        return next(k for k in cands if k["strategy"] == "t")["passes_gate"]

    def test_good_candidate_passes(self):
        self.assertTrue(self.gate(self.cand()))

    def test_average_hides_damage_fails(self):
        # 40 dB average but one segment at 20 dB: must fail small gate.
        self.assertFalse(self.gate(self.cand(segment_min_db=20.0)))

    def test_av_drift_fails(self):
        self.assertFalse(self.gate(self.cand(
            checks={"av_drift_ms": 900.0, "resolution_match": True})))

    def test_resolution_mismatch_fails(self):
        self.assertFalse(self.gate(self.cand(
            checks={"av_drift_ms": 0.0, "resolution_match": False})))

    def test_below_floor_fails(self):
        self.assertFalse(self.gate(self.cand(quality_db=29.0)))

class TestRoundTripsAndCorruption(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def pack(self, src, mode="small"):
        out = self.dir / (src.stem + ".kp26")
        m = ks.pack(src, mode, out)
        return out, m

    def test_image_roundtrip_and_verify(self):
        src = self.dir / "img.png"; make_image(src)
        out, m = self.pack(src)
        self.assertEqual(m["format"], "kp26shrink/2")
        self.assertIn("selected", m["decision"])
        report = ks.verify_container(out)
        self.assertTrue(report["ok"] and report["integrity_file"])
        _, back, exact = ks.unpack(out, self.dir / "back.png")
        self.assertTrue(back.exists())

    def test_text_exact_byte_identical(self):
        src = self.dir / "note.txt"
        src.write_bytes(b"KP26 preservation contract\n" * 200)
        out, m = self.pack(src, "exact")
        self.assertTrue(m["exact_reconstruction"])
        _, back, exact = ks.unpack(out, self.dir / "back.txt")
        self.assertTrue(exact)
        self.assertEqual(back.read_bytes(), src.read_bytes())

    def test_audio_roundtrip_segment_gate(self):
        src = self.dir / "tone.wav"; make_audio(src)
        out, m = self.pack(src)
        self.assertTrue(ks.verify_container(out)["ok"])
        for c in m["all_candidates"]:
            self.assertIn("segment_min_db", c)

    def test_video_roundtrip_sync_checks(self):
        src = self.dir / "clip.mp4"; make_video(src)
        out, m = self.pack(src)
        self.assertTrue(ks.verify_container(out)["ok"])
        self.assertTrue(m["checks"]["resolution_match"])
        self.assertIsNotNone(m["segment_min_db"])

    def test_vfr_video_measured_not_refused(self):
        # The 2026-12-24 bug class: VFR timing must be normalised so a
        # good encode is measured correctly, not gate-refused.
        src = self.dir / "vfr.mp4"; make_video(src, vfr=True)
        kind, cands = ks.evaluate(src, "small")
        self.assertTrue(any(c["passes_gate"] for c in cands),
                        f"all refused: {[(c['strategy'], c['quality_db']) for c in cands]}")

    def test_bundle_roundtrip(self):
        a = self.dir / "a.png"; make_image(a)
        b = self.dir / "b.txt"; b.write_bytes(b"bundle test " * 100)
        out = self.dir / "bundle.kp26"
        m = ks.pack_bundle([a, b], "small", out)
        self.assertEqual(m["format"], "kp26shrink-bundle/2")
        self.assertTrue(ks.verify_container(out)["ok"])
        _, out_dir, results = ks.unpack(out, self.dir / "bundle_back")
        self.assertEqual(len(results), 2)

    def _tamper(self, container, entry, fn):
        with zipfile.ZipFile(container) as z:
            entries = {n: z.read(n) for n in z.namelist()}
        entries[entry] = fn(entries[entry])
        bad = self.dir / "bad.kp26"
        with zipfile.ZipFile(bad, "w", zipfile.ZIP_STORED) as z:
            for n, d in entries.items():
                z.writestr(n, d)
        return bad

    def test_corrupted_payload_refused(self):
        src = self.dir / "img.png"; make_image(src)
        out, m = self.pack(src)
        payload = f"payload.{m['payload_ext']}"
        bad = self._tamper(out, payload,
                           lambda d: bytes([d[0] ^ 0xFF]) + d[1:])
        with self.assertRaises(ValueError):
            ks.verify_container(bad)
        with self.assertRaises(SystemExit):
            ks.unpack(bad, self.dir / "nope.png")

    def test_tampered_manifest_refused(self):
        src = self.dir / "img.png"; make_image(src)
        out, m = self.pack(src)
        def lie(d):
            man = json.loads(d); man["shrink_ratio"] = 99999
            return ks.canonical_json(man)
        bad = self._tamper(out, "manifest.json", lie)
        with self.assertRaises(ValueError):
            ks.verify_container(bad)

    def test_truncated_container_refused(self):
        src = self.dir / "img.png"; make_image(src)
        out, _ = self.pack(src)
        bad = self.dir / "trunc.kp26"
        bad.write_bytes(out.read_bytes()[:100])
        with self.assertRaises(Exception):
            ks.verify_container(bad)

    def test_v1_container_still_verifies(self):
        # Backward compatibility: v1 = manifest + payload, no integrity.
        src = self.dir / "note.txt"; src.write_bytes(b"v1 " * 300)
        kind, cands = ks.evaluate(src, "exact")
        best = min((c for c in cands if c["passes_gate"]),
                   key=lambda c: len(c["data"]))
        manifest = {"format": "kp26shrink/1", "original_name": src.name,
                    "kind": kind, "mode": "exact",
                    "original_bytes": src.stat().st_size,
                    "original_sha256": ks.sha_file(src),
                    "canonical_sha256": best["canonical_sha"],
                    "strategy": best["strategy"], "payload_ext": best["ext"],
                    "payload_bytes": len(best["data"]),
                    "payload_sha256": ks.sha_bytes(best["data"]),
                    "exact_reconstruction": True, "quality_db": None,
                    "shrink_ratio": 1.0, "all_candidates": []}
        out = self.dir / "v1.kp26"
        with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
            z.writestr("manifest.json", json.dumps(manifest, indent=2))
            z.writestr(f"payload.{best['ext']}", best["data"])
        report = ks.verify_container(out)
        self.assertTrue(report["ok"])
        self.assertFalse(report["integrity_file"])
        _, back, exact = ks.unpack(out, self.dir / "v1_back.txt")
        self.assertTrue(exact)

if __name__ == "__main__":
    unittest.main(verbosity=2)

class TestExactMeansTheSameFile(unittest.TestCase):
    """Exact mode promises the file itself, with the SHA-256 of the
    original. Until engine 0.5.2 a picture, a sound or a video was
    re-encoded with a lossless codec instead and still called exact: a
    stereo sound came back with one channel, a picture lost its
    transparency. These tests fail on that code."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def same_file_back(self, src):
        out = self.dir / (src.name + ".kp26")
        m = ks.pack(src, "exact", out)
        self.assertTrue(m["exact_reconstruction"])
        self.assertTrue(ks.is_byte_strategy(m["strategy"]), m["strategy"])
        self.assertTrue(all(ks.is_byte_strategy(c["strategy"])
                            for c in m["all_candidates"]), m["all_candidates"])
        self.assertEqual(m["original_sha256"], ks.sha_file(src))
        back = self.dir / ("back_" + src.name)
        _, back, exact = ks.unpack(out, back)
        self.assertTrue(exact)
        self.assertEqual(back.read_bytes(), src.read_bytes())
        return m

    def test_stereo_sound_keeps_both_channels(self):
        src = self.dir / "stereo.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error",
             "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
             "-f", "lavfi", "-i", "sine=frequency=880:duration=1",
             "-filter_complex", "[0:a][1:a]join=inputs=2:channel_layout=stereo[a]",
             "-map", "[a]", "-c:a", "pcm_s16le", str(src)], check=True)
        m = self.same_file_back(src)
        self.assertEqual(m["kind"], "audio")

    def test_picture_keeps_its_transparency(self):
        from PIL import Image
        import numpy as np
        a = np.zeros((48, 48, 4), dtype=np.uint8)
        a[..., 0] = 200
        a[..., 1] = np.arange(48)[None, :] * 5
        a[..., 3] = np.arange(48)[:, None] * 5          # see-through at the top
        src = self.dir / "alpha.png"
        Image.fromarray(a).save(src)                    # four channels: RGBA
        m = self.same_file_back(src)
        self.assertEqual(m["kind"], "image")
        with Image.open(self.dir / "back_alpha.png") as back:
            self.assertEqual(back.mode, "RGBA")

    def test_video_comes_back_as_the_same_file(self):
        src = self.dir / "clip.mp4"; make_video(src, seconds=1)
        m = self.same_file_back(src)
        self.assertEqual(m["kind"], "video")

    def test_empty_file(self):
        src = self.dir / "empty.txt"; src.write_bytes(b"")
        for mode in ("exact", "small"):
            out = self.dir / f"empty-{mode}.kp26"
            m = ks.pack(src, mode, out)
            self.assertEqual((m["payload_bytes"], m["shrink_ratio"]), (0, 1.0))
            _, back, exact = ks.unpack(out, self.dir / f"empty-{mode}.txt")
            self.assertTrue(exact)
            self.assertEqual(back.read_bytes(), b"")

    def test_exact_is_measured_when_packing(self):
        # A compressor that does not give the bytes back must fail its gate.
        src = self.dir / "note.txt"; src.write_bytes(b"measure me " * 400)
        real = ks.decompress_file
        def broken(strategy, payload, limit=ks.MAX_UNPACKED_BYTES):
            data = real(strategy, payload, limit)
            return data[:-1] + b"?" if strategy in ("brotli-11", "xz-9") else data
        ks.decompress_file = broken
        try:
            _, cands = ks.evaluate(src, "exact")
        finally:
            ks.decompress_file = real
        by_name = {c["strategy"]: c for c in cands}
        for name in ("brotli-11", "xz-9"):
            self.assertFalse(by_name[name]["exact"])
            self.assertFalse(by_name[name]["passes_gate"])
        for name in ("zstd-19", "gzip-9", "stored-raw"):
            self.assertTrue(by_name[name]["exact"] and by_name[name]["passes_gate"])

    def test_folder_in_exact_mode(self):
        folder = self.dir / "in"; folder.mkdir()
        make_image(folder / "a.png", size=(64, 48)); make_audio(folder / "b.wav", seconds=1)
        (folder / "c.txt").write_bytes(b"c" * 5000)
        out = self.dir / "bundle.kp26"
        m = ks.pack_bundle([folder], "exact", out)
        self.assertTrue(all(ks.is_byte_strategy(i["strategy"]) and
                            i["exact_reconstruction"] for i in m["items"]))
        _, out_dir, results = ks.unpack(out, self.dir / "out")
        self.assertEqual(len(results), 3)
        for item, back, exact in results:
            self.assertTrue(exact)
            self.assertEqual(Path(back).read_bytes(),
                             (folder / item["original_name"]).read_bytes())

class TestNothingToShrink(unittest.TestCase):
    """The test without an effect (KP26 Method checklist, point 17): where
    there is nothing to find, nothing may be found. Random bytes cannot be
    shrunk. So in every mode the tool has to store them as they are, report
    a ratio of 1.0 and give the same bytes back. A tool that "shrinks"
    random bytes measures something else."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)
        import random
        self.data = random.Random(26).randbytes(50_000)
        self.src = self.dir / "random.bin"
        self.src.write_bytes(self.data)

    def tearDown(self):
        self.td.cleanup()

    def test_random_bytes_are_stored_as_they_are_in_every_mode(self):
        for mode in ("exact", "small", "tiny"):
            with self.subTest(mode=mode):
                out = self.dir / f"random-{mode}.kp26"
                m = ks.pack(self.src, mode, out)
                self.assertEqual(m["strategy"], "stored-raw")
                self.assertEqual(m["payload_bytes"], len(self.data))
                self.assertEqual(m["shrink_ratio"], 1.0)
                self.assertTrue(m["exact_reconstruction"])
                _, back, exact = ks.unpack(out, self.dir / f"random-{mode}.bin")
                self.assertTrue(exact)
                self.assertEqual(back.read_bytes(), self.data)

    def test_no_compressor_gets_random_bytes_smaller(self):
        _, cands = ks.evaluate(self.src, "exact")
        self.assertGreater(len(cands), 1)
        for c in cands:
            if c["strategy"] != "stored-raw":
                with self.subTest(strategy=c["strategy"]):
                    self.assertGreater(len(c["data"]), len(self.data))

class TestWhenSomethingIsMissing(unittest.TestCase):
    """The command line has to say in one line what is missing. These cases
    stopped with a traceback when the commands of the README were run on a
    machine without zstd (25 December 2026)."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)
        self.root = Path(ks.__file__).resolve().parent

    def tearDown(self):
        self.td.cleanup()

    def cli(self, *args, env=None):
        return subprocess.run([sys.executable, str(self.root / "kp26shrink.py"), *args],
                              capture_output=True, text=True, cwd=self.dir, env=env)

    def test_a_program_that_is_not_installed_is_named(self):
        # zstd, xz, ffmpeg and ffprobe are outside programs. The set of
        # candidates is fixed, so a missing one is an error. It is never
        # skipped quietly, and nothing is written.
        (self.dir / "notes.txt").write_bytes(b"the same line again\n" * 500)
        nothing = self.dir / "no-programs-here"; nothing.mkdir()
        r = self.cli("pack", "notes.txt", "--mode", "exact", "-o", "notes.kp26",
                     env={**os.environ, "PATH": str(nothing)})
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)
        self.assertRegex(r.stderr, r"the program (ffprobe|zstd|xz) is needed for this "
                                   r"and is not installed")
        self.assertFalse((self.dir / "notes.kp26").exists())
        with mock.patch.dict(os.environ, {"PATH": str(nothing)}):
            with self.assertRaises(FileNotFoundError) as caught:
                ks.file_candidates(self.dir / "notes.txt", "exact", self.dir)
        self.assertIn(caught.exception.filename, ks.PROGRAMS)

    def test_a_file_that_is_not_there_is_named(self):
        for cmd in ("pack", "try", "unpack", "info", "verify", "inspect"):
            with self.subTest(cmd=cmd):
                r = self.cli(cmd, "nothing.kp26")
                self.assertEqual(r.returncode, 1)
                self.assertNotIn("Traceback", r.stderr)
                self.assertIn("no such file: nothing.kp26", r.stderr)
        (self.dir / "plain.txt").write_bytes(b"this is no container\n")
        for cmd in ("info", "inspect"):
            with self.subTest(cmd=cmd, what="not a container"):
                r = self.cli(cmd, "plain.txt")
                self.assertEqual(r.returncode, 1)
                self.assertNotIn("Traceback", r.stderr)
                self.assertIn("not a .kp26 container", r.stderr)
        self.assertEqual(sorted(x.name for x in self.dir.iterdir()), ["plain.txt"])

    def test_the_collision_demo_runs_without_a_file(self):
        # `python3 kp26atom.py` used to look for a file from the author's
        # own test folder and stop with a traceback.
        atom = [sys.executable, str(self.root / "kp26atom.py")]
        r = subprocess.run(atom, capture_output=True, text=True, cwd=self.dir)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn('"collisions": 137450', r.stdout)
        self.assertIn("no file given", r.stdout)
        r = subprocess.run(atom + ["nothing.kp26"], capture_output=True, text=True,
                           cwd=self.dir)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("no such file", r.stderr)
        self.assertEqual(list(self.dir.iterdir()), [])

class TestUniversal(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(); self.dir = Path(self.td.name)
    def tearDown(self): self.td.cleanup()

    def test_sniff_photo_renamed_bin(self):
        src = self.dir / "photo.bin"; make_image(src)
        self.assertEqual(ks.sniff_kind(src), "image")

    def test_sniff_video_renamed_dat(self):
        src = self.dir / "clip.dat"; make_video(src)
        self.assertEqual(ks.sniff_kind(src), "video")

    def test_universal_file_strategies_exact(self):
        src = self.dir / "data.log"
        src.write_bytes(b"2026-12-24 INFO kp26 universal shrink test line\n" * 500)
        out = self.dir / "data.kp26"
        m = ks.pack(src, "exact", out)
        names = [c["strategy"] for c in m["all_candidates"]]
        for expected in ("zstd-19", "xz-9", "lzma-9", "bz2-9", "gzip-9"):
            self.assertIn(expected, names)
        self.assertIn("content_analysis", m)
        _, back, exact = ks.unpack(out, self.dir / "back.log")
        self.assertTrue(exact and back.read_bytes() == src.read_bytes())

    def test_profiles_select_differently(self):
        cands = [
            dict(strategy="small-lowq", data=b"x" * 100, exact=False,
                 quality_db=31.0, encode_seconds=5.0, passes_gate=True),
            dict(strategy="big-highq", data=b"x" * 900, exact=False,
                 quality_db=45.0, encode_seconds=1.0, passes_gate=True),
        ]
        self.assertEqual(ks.select_best(cands, "smallest")["strategy"], "small-lowq")
        self.assertEqual(ks.select_best(cands, "quality")["strategy"], "big-highq")
        self.assertEqual(ks.select_best(cands, "fast")["strategy"], "big-highq")
        self.assertEqual(ks.select_best(cands, "balanced")["strategy"], "big-highq")

    def test_recipe_regenerative_exact(self):
        recipe = {"generator": "json-records", "seed": 26, "count": 5000,
                  "filename": "records.json"}
        src = self.dir / "records.recipe.json"
        src.write_text(json.dumps(recipe))
        out = self.dir / "records.kp26"
        m = ks.pack_recipe(src, out)
        self.assertGreater(m["shrink_ratio"], 50)
        self.assertTrue(ks.verify_container(out)["ok"])
        _, back, exact = ks.unpack(out, self.dir / "records_back.json")
        self.assertTrue(exact)
        self.assertEqual(ks.sha_file(back), m["original_sha256"])

    def test_recipe_gradient_image(self):
        recipe = {"generator": "gradient-image", "width": 800, "height": 600}
        src = self.dir / "grad.recipe.json"; src.write_text(json.dumps(recipe))
        out = self.dir / "grad.kp26"
        m = ks.pack_recipe(src, out)
        _, back, exact = ks.unpack(out, self.dir / "grad_back.png")
        self.assertTrue(exact and back.exists())

class TestV04Trust(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(); self.dir = Path(self.td.name)
    def tearDown(self): self.td.cleanup()

    def _packed(self):
        src = self.dir / "note.txt"; src.write_bytes(b"trust test " * 300)
        out = self.dir / "note.kp26"; m = ks.pack(src, "exact", out)
        return src, out, m

    def test_contract_in_manifest(self):
        _, _, m = self._packed()
        self.assertIn("EXACT", m["contract"]["level"])

    def test_independent_verifier_agrees(self):
        _, out, _ = self._packed()
        r = subprocess.run([sys.executable, str(Path(__file__).parent.parent
                           / "kp26verify.py"), str(out), "--json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(json.loads(r.stdout)["ok"])

    def test_hostile_traversal_refused_by_both(self):
        _, out, _ = self._packed()
        bad = self.dir / "bad.kp26"
        with zipfile.ZipFile(out) as z:
            entries = {n: z.read(n) for n in z.namelist()}
        entries["../evil.txt"] = b"pwned"
        with zipfile.ZipFile(bad, "w") as z:
            for n, d in entries.items(): z.writestr(n, d)
        with self.assertRaises(ValueError):
            ks.verify_container(bad)
        r = subprocess.run([sys.executable, str(Path(__file__).parent.parent
                           / "kp26verify.py"), str(bad)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("REFUSED", r.stdout)

    def test_duplicate_entries_refused(self):
        bad = self.dir / "dup.kp26"
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("manifest.json", b"{}"); z.writestr("manifest.json", b"{}")
        r = subprocess.run([sys.executable, str(Path(__file__).parent.parent
                           / "kp26verify.py"), str(bad)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    def test_sign_and_verify_ed25519(self):
        _, out, _ = self._packed()
        key, pub = self.dir / "k.pem", self.dir / "k.pub"
        ks.keygen(key, pub)
        sig = ks.sign_container(out, key, pub)
        self.assertTrue(sig["key_id"])
        self.assertTrue(ks.verify_container(out)["ok"])
        r = subprocess.run([sys.executable, str(Path(__file__).parent.parent
                           / "kp26verify.py"), str(out), "--pubkey", str(pub)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # wrong key must refuse
        key2, pub2 = self.dir / "k2.pem", self.dir / "k2.pub"
        ks.keygen(key2, pub2)
        r = subprocess.run([sys.executable, str(Path(__file__).parent.parent
                           / "kp26verify.py"), str(out), "--pubkey", str(pub2)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    def test_recipe_caps_refuse_bomb(self):
        with self.assertRaises(ValueError):
            ks.generate_from_recipe({"generator": "json-records",
                                     "seed": 1, "count": 999_999_999})

    def test_pareto_frontier(self):
        cands = [
            dict(strategy="a", data=b"x" * 100, exact=False, quality_db=31.0,
                 encode_seconds=5.0, passes_gate=True),
            dict(strategy="b", data=b"x" * 900, exact=False, quality_db=45.0,
                 encode_seconds=1.0, passes_gate=True),
            dict(strategy="c", data=b"x" * 950, exact=False, quality_db=44.0,
                 encode_seconds=2.0, passes_gate=True),
        ]
        front = ks.pareto_frontier(cands)
        self.assertIn("a", front); self.assertIn("b", front)
        self.assertNotIn("c", front)  # dominated by b on every axis

class TestStoreAdvanced(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(); self.dir = Path(self.td.name)
        sys.path.insert(0, str(Path(__file__).parent.parent))
        import kp26store
        self.store_mod = kp26store
        self.store = kp26store.Store(self.dir / "store")
    def tearDown(self): self.td.cleanup()

    def _data(self, seed=1, n=400_000):
        import random
        rng = random.Random(seed)
        block = bytes(rng.randrange(256) for _ in range(4096))
        return (block * (n // len(block) + 1))[:n]

    def test_cdc_local_edit_only_rechunks_locally(self):
        import random
        rng = random.Random(7)
        data = bytearray(rng.randrange(256) for _ in range(400_000))
        kw = dict(min_size=1024, mask=(1 << 12) - 1, max_size=16384)
        before = [self.store_mod.sha(c)
                  for c in self.store_mod.cdc_chunks(bytes(data), **kw)]
        data[200_000] ^= 0xFF
        after = [self.store_mod.sha(c)
                 for c in self.store_mod.cdc_chunks(bytes(data), **kw)]
        shared = len(set(before) & set(after))
        self.assertGreater(shared, len(before) // 2)

    def test_snapshot_dedup_and_partial_extract(self):
        data = self._data()
        m1 = self.store.snapshot({"a.bin": data, "b.bin": data}, "snap1")
        self.assertGreater(m1["stats"]["logical_dedup_ratio"], 1.5)
        self.assertEqual(self.store.extract("snap1", "b.bin"), data)

    def test_incremental_snapshot_stores_only_new(self):
        data = self._data()
        self.store.snapshot({"a.bin": data}, "s1")
        m2 = self.store.snapshot({"a.bin": data, "c.bin": self._data(2, 50_000)}, "s2")
        self.assertLess(m2["stats"]["new_logical_bytes"],
                        m2["stats"]["logical_bytes"] // 2)

    def test_health_repair_and_twin(self):
        data = self._data()
        m = self.store.snapshot({"a.bin": data}, "snap")
        victim = m["files"]["a.bin"]["chunks"][0]
        self.store._chunk_path(victim).unlink()
        self.assertFalse(self.store.health("snap")["healthy"])
        result = self.store.repair("snap")
        self.assertIn(victim, result["repaired"])
        self.assertTrue(result["healthy_after"])
        self.assertEqual(self.store.extract("snap", "a.bin"), data)
        twin = self.store.digital_twin("snap")
        self.assertEqual(twin["integrity"], "verified")

class TestCliSmoke(unittest.TestCase):
    def test_pack_verify_inspect_cli(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "note.txt"; src.write_bytes(b"cli smoke " * 200)
            out = Path(td) / "note.kp26"
            root = Path(__file__).parent.parent
            for args in (["pack", str(src), "--mode", "exact",
                          "--hardware", "desktop", "-o", str(out)],
                         ["verify", str(out)], ["inspect", str(out)],
                         ["info", str(out)]):
                r = subprocess.run([sys.executable, str(root / "kp26shrink.py")]
                                   + args, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, args[0] + r.stdout + r.stderr)

class TestReviewFixes(unittest.TestCase):
    def test_hard_constraints_are_hard(self):
        cands = [dict(strategy="slow", data=b"x" * 10, exact=False,
                      quality_db=40.0, encode_seconds=99.0, passes_gate=True)]
        self.assertIsNone(ks.select_best(cands, "smallest", max_seconds=1.0))
        self.assertIsNone(ks.select_best(cands, "smallest", min_quality=50.0))
        self.assertIsNotNone(ks.select_best(cands, "smallest", max_seconds=100.0))

    def test_snapshot_manifest_tamper_refused(self):
        with tempfile.TemporaryDirectory() as td:
            sys.path.insert(0, str(Path(__file__).parent.parent))
            import kp26store
            store = kp26store.Store(Path(td) / "store")
            store.snapshot({"a.txt": b"hello " * 5000}, "snap")
            path = Path(td) / "store" / "snapshots" / "snap.json"
            m = json.loads(path.read_text())
            m["files"]["a.txt"]["bytes"] = 1
            path.write_text(json.dumps(m))
            with self.assertRaises(ValueError):
                store.load("snap")

    def test_physical_accounting_includes_parity(self):
        with tempfile.TemporaryDirectory() as td:
            sys.path.insert(0, str(Path(__file__).parent.parent))
            import kp26store, random
            rng = random.Random(3)
            data = bytes(rng.randrange(256) for _ in range(300_000))
            store = kp26store.Store(Path(td) / "store")
            m = store.snapshot({"a.bin": data}, "snap")
            self.assertGreater(m["stats"]["physical_bytes_on_disk"], 0)
            self.assertIn("physical_ratio", m["stats"])

class TestStoreDuplicateParity(unittest.TestCase):
    """P0: parity over unique physical chunks (duplicates must not cancel)."""
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(); self.dir = Path(self.td.name)
        sys.path.insert(0, str(Path(__file__).parent.parent))
        import kp26store
        self.store = kp26store.Store(self.dir / "store")
    def tearDown(self): self.td.cleanup()

    def _files(self):
        import random
        rng = random.Random(11)
        a = bytes(rng.randrange(256) for _ in range(300_000))
        b = bytes(rng.randrange(256) for _ in range(200_000))
        # a.bin and copy.bin are identical: every chunk is referenced twice
        return {"a.bin": a, "copy.bin": a, "b.bin": b}

    def test_parity_groups_have_unique_chunks(self):
        m = self.store.snapshot(self._files(), "dup")
        for p in m["parity"]:
            self.assertEqual(len(p["group"]), len(set(p["group"])),
                             "parity group repeats a chunk id")

    def test_duplicate_chunk_missing_repaired(self):
        files = self._files()
        m = self.store.snapshot(files, "dup")
        victim = m["files"]["a.bin"]["chunks"][0]
        self.assertIn(victim, m["files"]["copy.bin"]["chunks"])
        self.store._chunk_path(victim).unlink()
        result = self.store.repair("dup")
        self.assertIn(victim, result["repaired"])
        self.assertTrue(result["healthy_after"])
        self.assertEqual(self.store.extract("dup", "a.bin"), files["a.bin"])
        self.assertEqual(self.store.extract("dup", "copy.bin"), files["a.bin"])

    def test_duplicate_chunk_corrupt_repaired(self):
        files = self._files()
        m = self.store.snapshot(files, "dup")
        victim = m["files"]["b.bin"]["chunks"][0]
        path = self.store._chunk_path(victim)
        path.write_bytes(b"corrupted-not-zlib")
        self.assertIn(victim, self.store.health("dup")["corrupted"])
        result = self.store.repair("dup")
        self.assertIn(victim, result["repaired"])
        self.assertEqual(self.store.extract("dup", "b.bin"), files["b.bin"])

    def test_parity_chunk_loss_recomputed(self):
        files = self._files()
        m = self.store.snapshot(files, "dup")
        pid = m["parity"][0]["parity_chunk"]
        self.store._chunk_path(pid).unlink()
        result = self.store.repair("dup")
        self.assertIn(pid, result["repaired"])
        self.assertTrue(result["healthy_after"])

class TestAppJsP0(unittest.TestCase):
    """App P0 logic exercised in Node: full Merkle verification,
    tamper refusal, gzip exact restore with SHA check."""
    def test_app_full_verify_and_gzip_restore(self):
        import shutil
        if not shutil.which("node"):
            self.skipTest("node not available")
        root = Path(__file__).parent.parent
        html = (root / "app" / "app.js").read_text()   # the app's script (it was inside index.html until 1.1.0)
        seg1 = html[html.index("const CRC_TABLE"):html.index("/* ---------- library")]
        seg2 = html[html.index("async function merkleRoot"):html.index("async function packFile")]
        seg3 = html[html.index("async function openKp26"):html.index("/* ---------- UI")]
        script = seg1 + seg2 + seg3 + r"""
(async()=>{
  const enc=new TextEncoder();
  const original=enc.encode("hello exact world ".repeat(500));
  const gzStream=new Blob([original]).stream().pipeThrough(new CompressionStream("gzip"));
  const payload=new Uint8Array(await new Response(gzStream).arrayBuffer());
  const manifest={format:"kp26shrink/2",original_name:"note.txt",kind:"file",
    mode:"exact",original_bytes:original.length,
    original_sha256:await sha256hex(original),strategy:"gzip (browser)",
    payload_ext:"gz",payload_bytes:payload.length,
    payload_sha256:await sha256hex(payload),exact_reconstruction:true,
    quality_db:null,quality_measured:false,tool_version:"kp26-shrink-os/1.1.0"};
  const mb=enc.encode(canonicalDeep(manifest));
  const entryHashes={"manifest.json":await sha256hex(mb),"payload.gz":manifest.payload_sha256};
  const integrity={format:"kp26shrink-integrity/2",
    manifest_sha256:entryHashes["manifest.json"],entry_hashes:entryHashes,
    merkle_root:await merkleRoot(entryHashes)};
  const container=zipStore([{name:"manifest.json",data:mb},
    {name:"payload.gz",data:payload},
    {name:"integrity.json",data:enc.encode(canonicalDeep(integrity))}]);
  const opened=await openKp26(container);
  if(!opened.verification.ok)throw new Error("full verify failed: "+opened.verification.failures);
  if(!opened.verification.merkleOk||!opened.verification.entryHashesOk)
    throw new Error("merkle/entry flags not true");
  if(opened.verification.entriesChecked!==2)throw new Error("entriesChecked");
  const restored=await restorePayload(opened);
  if(restored.name!=="note.txt")throw new Error("restore name "+restored.name);
  if(!restored.exactVerified)throw new Error("restore not SHA verified");
  if(new TextDecoder().decode(restored.data)!==new TextDecoder().decode(original))
    throw new Error("restore bytes differ");
  // tamper payload byte inside container -> full verification must fail
  const buf=new Uint8Array(await container.arrayBuffer());
  let idx=-1;for(let i=0;i<buf.length-1;i++){if(buf[i]===0x1f&&buf[i+1]===0x8b){idx=i+15;break;}} buf[idx]^=0xFF;
  let tamperOk=false;
  try{const bad=await openKp26(new Blob([buf]));tamperOk=bad.verification.ok;}
  catch(e){tamperOk=false;}
  if(tamperOk)throw new Error("tampered container passed verification");
  console.log("APP_P0_OK");
})().catch(e=>{console.error(e);process.exit(1);});
"""
        with tempfile.TemporaryDirectory() as td:
            js = Path(td) / "app_p0_test.js"; js.write_text(script)
            r = subprocess.run(["node", str(js)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("APP_P0_OK", r.stdout)

    def test_app_quality_gate_and_honest_video_contract_present(self):
        root = Path(__file__).parent.parent
        html = (root / "app" / "app.js").read_text()
        self.assertIn("imagePsnrDb", html)
        self.assertIn('packMode==="max"?24:30', html)
        self.assertIn("quality_measured:false", html)  # video unmeasured
        self.assertIn("never claimed", html)
