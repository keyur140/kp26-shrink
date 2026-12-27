"""JPEG XL Exact candidate and Studio UI (History/Trash/Restore OG)."""
import sys, types, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import kp26shrink as engine

JPEG = b"\xff\xd8\xff\xe0" + bytes(range(256)) * 40 + b"\xff\xd9"
ROOT = Path(__file__).resolve().parent.parent

class FakeJxl(types.ModuleType):
    def jpeg_to_jxl(self, data): return b"JXL" + data[::-1]
    def jxl_to_jpeg(self, data): return data[3:][::-1]

class TestJxlCandidate(unittest.TestCase):
    def test_candidate_is_exact_and_restores_og(self):
        with mock.patch.dict(sys.modules, {"pylibjxl": FakeJxl("pylibjxl")}):
            cands = engine.file_candidates.__wrapped__ if hasattr(engine.file_candidates, "__wrapped__") else None
            import tempfile
            with tempfile.TemporaryDirectory() as d:
                src = Path(d) / "photo.jpg"; src.write_bytes(JPEG)
                cands = engine.file_candidates(src, "exact", Path(d))
            jxl = next(c for c in cands if c["strategy"] == "jxl-jpeg")
            self.assertTrue(jxl["exact"])
            self.assertEqual(engine.decompress_file("jxl-jpeg", jxl["data"], len(JPEG)), JPEG)
            self.assertTrue(engine.is_byte_strategy("jxl-jpeg"))

    def test_missing_extra_is_recorded_not_silent(self):
        import tempfile
        with mock.patch.dict(sys.modules, {"pylibjxl": None}):
            with tempfile.TemporaryDirectory() as d:
                src = Path(d) / "photo.jpg"; src.write_bytes(JPEG)
                cands = engine.file_candidates(src, "exact", Path(d))
        jxl = next(c for c in cands if c["strategy"] == "jxl-jpeg")
        self.assertFalse(jxl["exact"])
        self.assertIn("kp26-shrink[jxl]", str(jxl))
        self.assertTrue(any(c["exact"] for c in cands))  # fallback stays

    def test_non_jpeg_gets_no_jxl_candidate(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "note.txt"; src.write_bytes(b"hello " * 100)
            cands = engine.file_candidates(src, "exact", Path(d))
        self.assertNotIn("jxl-jpeg", [c["strategy"] for c in cands])

    def test_restore_without_extra_says_how(self):
        with mock.patch.dict(sys.modules, {"pylibjxl": None}):
            with self.assertRaises(ValueError) as cm:
                engine.decompress_file("jxl-jpeg", b"JXLx", 10)
        self.assertIn("kp26-shrink[jxl]", str(cm.exception))

class TestStudioUi(unittest.TestCase):
    def test_studio_views_and_restore_og_present(self):
        html = (ROOT / "app/index.html").read_text()
        js = (ROOT / "app/app.js").read_text()
        for text in ("Restore OG from .kp26", "History", "Trash · kept 30 days"):
            self.assertIn(text, html)
        for text in ("TRASH_KEEP_MS=30*", "Restore from Trash",
                     "shrunk twice", "jxl-jpeg"):
            self.assertIn(text, js)

if __name__ == "__main__":
    unittest.main()
