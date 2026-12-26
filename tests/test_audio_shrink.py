#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Audio shrink: Exact/Smart/Max across formats and paths."""
import json, shutil, subprocess, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
def read(p): return (ROOT / p).read_text()
class TestAudioShrinkPaths(unittest.TestCase):
    def test_app_smart_max_audio_recode(self):
        s = read("app/app.js")
        self.assertIn("async function shrinkAudio(file,mode", s)
        self.assertIn("shrinkAudio(file,packMode", s)
        self.assertIn("audio-recode-", s)
        self.assertIn("finishAudioShrink", s)
        self.assertIn("encodeAacAdts", s)
        self.assertIn("encodeAudioRecorder", s)
        self.assertIn("audioQuality", s)
        for ext in ("mp3","wav","opus","flac","m4a","aac","ogg","amr","wma","aiff"):
            self.assertIn(ext, s.split("function kindOf")[1].split("}")[0])
    def test_android_audio_transcoder(self):
        s = read("android/app/src/main/java/lab/kp26/shrink/AudioTranscoder.java")
        self.assertIn("MIMETYPE_AUDIO_AAC", s)
        self.assertIn("AACObjectLC", s)
        self.assertIn("class Resampler", s)
        self.assertIn("finishAudioShrink", read("android/app/src/main/java/lab/kp26/shrink/MainActivity.java"))
    def test_modes_cover_audio_image_video(self):
        s = read("app/app.js")
        for kind in ("image","video","audio"):
            self.assertIn(kind, s)
        for mode in ("exact","smart","max"):
            self.assertIn(mode, read("app/app.js"))
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not available")
    def test_python_all_audio_formats_shrink(self):
        import sys; sys.path.insert(0, str(ROOT))
        import kp26shrink as k
        formats = [("mp3","libmp3lame"),("wav","pcm_s16le"),("flac","flac"),("ogg","libvorbis"),("opus","libopus"),("m4a","aac"),("aac","aac"),("amr","libopencore_amrnb"),("wma","wmav2"),("aiff","pcm_s16le")]
        with tempfile.TemporaryDirectory() as d:
            for ext, codec in formats:
                src = Path(d) / f"tone.{ext}"
                r = subprocess.run(["ffmpeg","-y","-f","lavfi","-i","sine=frequency=440:duration=3:sample_rate=44100","-ac","2","-c:a",codec,str(src)], capture_output=True)
                if r.returncode != 0: continue
                cands = k.audio_candidates(src, "small", Path(d))
                self.assertTrue(cands, ext)
                sizes=[len(c["data"]) for c in cands if c.get("data")]
                self.assertTrue(sizes, ext); self.assertLess(min(sizes), src.stat().st_size, ext)
if __name__ == "__main__": unittest.main()
