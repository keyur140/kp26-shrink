#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Video timestamp rebasing: audio must not start a duration before picture."""
import json, shutil, subprocess, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
def read(p): return (ROOT / p).read_text()
class TestTimestampRebase(unittest.TestCase):
    def test_android_rebases_all_stages(self):
        s = read("android/app/src/main/java/lab/kp26/shrink/VideoTranscoder.java")
        self.assertIn("scaler.pass(Math.max(0L, time - firstFrameUs))", s)
        self.assertIn("rebase(info.presentationTimeUs, firstEncoderUs, lastEncoderUs)", s)
        self.assertIn("rebase(vTime, baseUs, lastVideoUs)", s)
        self.assertIn("rebase(aTime, baseUs, lastAudioUs)", s)
        self.assertIn("Math.min(firstVideoUs, firstAudioUs)", s)
        self.assertNotIn("info.presentationTimeUs = vTime;", s)
        self.assertNotIn("info.presentationTimeUs = aTime;", s)
    def test_python_ffmpeg_rebases(self):
        s = read("kp26shrink.py")
        self.assertIn("fps={fps},setpts=PTS-STARTPTS", s)
        self.assertIn("asetpts=PTS-STARTPTS", s)
        self.assertIn("avoid_negative_ts", s)
    def test_js_fallback_starts_at_zero(self):
        for p in ("app/app.js", "android/app/src/main/assets/app.js"):
            s = read(p)
            self.assertLess(s.index("video.currentTime=0"), s.index("rec.start(500)"), p)
            self.assertLess(s.index("ctx.drawImage(video,0,0,canvas.width,canvas.height);\n        rec.start(500)"), s.index("await video.play()"), p)
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not available")
    def test_offset_video_rebases_to_zero(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = f"{d}/src.mp4", f"{d}/out.mp4"
            subprocess.run(["ffmpeg","-y","-f","lavfi","-i","testsrc=duration=2:size=160x120:rate=10","-f","lavfi","-i","sine=duration=2","-vf","setpts=PTS+2/TB","-map","0:v","-map","1:a","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",src], check=True, capture_output=True)
            subprocess.run(["ffmpeg","-y","-i",src,"-map","0:v:0","-map","0:a:0","-vf","fps=10,setpts=PTS-STARTPTS","-af","asetpts=PTS-STARTPTS","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-avoid_negative_ts","make_zero",out], check=True, capture_output=True)
            probe = json.loads(subprocess.check_output(["ffprobe","-v","quiet","-show_entries","stream=codec_type,start_time","-of","json",out]))
            starts = {s["codec_type"]: float(s["start_time"]) for s in probe["streams"]}
            self.assertLess(abs(starts["video"] - starts["audio"]), 0.5)
            self.assertLess(starts["video"], 0.5)
if __name__ == "__main__": unittest.main()
