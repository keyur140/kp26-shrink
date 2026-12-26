#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# SPDX-License-Identifier: AGPL-3.0-only
"""Picture and sound of a video stay together when it is encoded again.

The films made here show a white flash and sound a beep at the same moment.
In some of them the picture starts later than the sound, or the sound later
than the picture, or a first part was cut away. In every copy the flash and
the beep must still come together. Engine 0.5.5 moved each of the two to zero
by itself, so they came 1.5 seconds apart in such a film, and its check did
not see it because it compared lengths only.

`film` and `flash_and_beep` are also used by android/make_test_files.py for
the test on virtual phones.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import kp26shrink as ks                     # noqa: E402

NEEDED = ("ffmpeg", "ffprobe")
JAVA = ROOT / "android/app/src/main/java/lab/kp26/shrink/EditList.java"
FLASH_AT = 3.0


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-y", *map(str, args)], check=True,
                          capture_output=True, text=True)


def film(path, picture_from=0.0, sound_from=0.0, seconds=5, size="320x240", video="6M", codec="libx264"):
    """A moving picture with a white flash and a beep, both from 3.0 to 3.2 s.
    Picture and sound start where they are told to; what comes later keeps its time."""
    ffmpeg("-f", "lavfi", "-i", f"testsrc2=s={size}:r=30:d={seconds},noise=alls=16:allf=t,"
           f"drawbox=c=white:t=fill:enable='between(t,{FLASH_AT},{FLASH_AT + 0.2})'",
           "-f", "lavfi", "-i", f"sine=f=1000:d={seconds}:r=48000,"
           f"volume='between(t,{FLASH_AT},{FLASH_AT + 0.2})':eval=frame",
           "-vf", f"trim=start={picture_from}", "-af", f"atrim=start={sound_from}",
           "-c:v", codec, "-preset", "veryfast", "-g", 60, "-sc_threshold", 0, "-b:v", video, "-pix_fmt", "yuv420p",
           "-c:a", "aac", path)
    return path


def cut_film(path, away=1.3, **how):
    """A film whose first part was cut away without encoding it again. The
    pictures before the cut are still in the file, with a note not to show them."""
    whole = path.with_name("whole-" + path.name)
    film(whole, **how)
    ffmpeg("-ss", away, "-i", whole, "-c", "copy", path)
    whole.unlink()
    return path


def flash_and_beep(path, *options):
    """The moments, in seconds, at which the white flash and the beep of a film come."""
    seen = ffmpeg("-copyts", *options, "-i", path, "-map", "0:v:0", "-vf", "scale=8:8,format=gray,showinfo",
                  "-f", "null", "-").stderr
    flash = next(float(m[1]) for m in re.finditer(r"pts_time:([\d.-]+).*?mean:\[(\d+)", seen) if int(m[2]) > 215)
    heard = ffmpeg("-copyts", *options, "-i", path, "-map", "0:a:0", "-af",
                   "aformat=channel_layouts=mono,asetnsamples=n=240:p=0,astats=metadata=1:reset=1,"
                   "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-", "-f", "null", "-").stdout
    parts = re.findall(r"pts_time:([\d.-]+)\s+\S*RMS_level=([\d.-]+|-?inf|nan)", heard)
    beep = next(float(t) for t, level in parts if level[-1].isdigit() and float(level) > -30)
    return flash, beep


def ways(*films):
    """For each film the three ways of encoding it again, judged by the gate."""
    with mock.patch.object(ks, "file_candidates", lambda *a: []):   # the plain compressors take long, and are not asked here
        with ThreadPoolExecutor(4) as pool:
            return [found for _, found in pool.map(lambda src: ks.evaluate(src, "tiny"), films)]


def packet_times(path, kind, *options):
    """The first times of a stream ("v:0" or "a:0"), in microseconds."""
    said = subprocess.run(["ffprobe", "-v", "error", *options, "-select_streams", kind,
                           "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(path)],
                          capture_output=True, text=True, check=True).stdout.split()
    return [round(float(t.rstrip(",")) * 1e6) for t in said if t[0] in "-0123456789"]


@unittest.skipUnless(all(map(shutil.which, NEEDED)), "ffmpeg is not available")
class TestPictureAndSound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.tmp = Path(cls.folder.name)
        cls.films = {"together": film(cls.tmp / "together.mp4"),
                     "picture later": film(cls.tmp / "picture.mp4", picture_from=1.5),
                     "sound later": film(cls.tmp / "sound.mp4", sound_from=1.5),
                     "first part cut away": cut_film(cls.tmp / "cut.mp4")}

    def test_every_way_of_storing_a_video_keeps_them_together(self):
        for (name, src), cands in zip(self.films.items(), ways(*self.films.values())):
            flash, beep = flash_and_beep(src)
            self.assertAlmostEqual(flash, beep, delta=0.04, msg=name)
            self.assertEqual(len(cands), 3)
            for c in cands:
                with self.subTest(name, way=c["strategy"]):
                    copy = self.tmp / f"copy.{c['ext']}"
                    copy.write_bytes(c["data"])
                    now = flash_and_beep(copy)
                    self.assertAlmostEqual(now[1] - now[0], beep - flash, delta=0.03)
                    if c["ext"] == "mp4":   # also on a phone that does not read an "edit list"
                        now = flash_and_beep(copy, "-ignore_editlist", 1)
                        self.assertAlmostEqual(now[1] - now[0], beep - flash, delta=0.06)
                    self.assertLess(c["checks"]["av_drift_ms"], 60)
                    self.assertTrue(c["passes_gate"], c["checks"])
                    # An MP4 shows the first picture until the second one is due. That is said.
                    held = any("first picture" in line for line in c["reductions"])
                    self.assertEqual(held, name == "picture later" and c["ext"] == "mp4")

    def test_the_check_sees_what_engine_0_5_5_did(self):
        """Each of the two is moved to zero by itself: the lengths stay right, the moments do not."""
        for name, src in self.films.items():
            moved = self.tmp / "moved.mp4"
            ffmpeg("-i", src, "-vf", "fps=30,setpts=PTS-STARTPTS", "-af", "asetpts=PTS-STARTPTS",
                   "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-avoid_negative_ts", "make_zero", moved)
            flash, beep = flash_and_beep(moved)
            drift = ks.drift_between(ks.spans_shown(src, 0, 1), ks.spans_shown(moved, 0, 1))
            with self.subTest(name):
                if "later" in name:
                    self.assertGreater(abs(beep - flash), 1.4)
                    self.assertAlmostEqual(drift, 1500, delta=60)
                else:
                    self.assertAlmostEqual(beep, flash, delta=0.04)
                    self.assertLess(drift, 60)

    def test_the_check_sees_a_missing_part(self):
        src = self.films["together"]
        was = ks.spans_shown(src, 0, 1)
        for name, change in (("the sound starts too late", ("-af", "atrim=start=1")),
                             ("the sound ends too soon", ("-af", "atrim=end=4")),
                             ("the picture ends too soon", ("-vf", "trim=end=4"))):
            copy = self.tmp / "part.mkv"
            ffmpeg("-i", src, *change, "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", copy)
            with self.subTest(name):
                self.assertAlmostEqual(ks.drift_between(was, ks.spans_shown(copy, 0, 1)), 1000, delta=60)

    def test_a_copy_without_its_sound_is_refused(self):
        """A track that is there but empty has the right number of channels, and is no sound."""
        src = self.films["together"]
        was = ks.spans_shown(src, 0, 1)
        with mock.patch.object(ks, "spans_shown", lambda path, *streams: was if path == src else None):
            cands, = ways(src)
        self.assertEqual([c["checks"]["channels_kept"] for c in cands], [False] * 3)
        self.assertFalse(any(c["passes_gate"] for c in cands))

    @unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "no Java here")
    def test_the_android_app_reads_when_a_track_starts(self):
        """Android 10 and older give the times of an MP4 file without its note about the start. EditList.java
        reads it. ffprobe can leave the note out too, so it says what is stored and what is meant."""
        (self.tmp / "Try.java").write_text(
            "package lab.kp26.shrink; public class Try { public static void main(String[] a) {"
            " for (int i = 0; i < a.length; i += 3) System.out.println(EditList.missing("
            "new java.io.File(a[i]), a[i + 1], Long.parseLong(a[i + 2]))); } }", encoding="utf-8")
        subprocess.run(["javac", "-d", self.tmp / "java", JAVA, self.tmp / "Try.java"], check=True, capture_output=True)
        mkv, damaged = self.tmp / "note.mkv", self.tmp / "damaged.mp4"
        ffmpeg("-i", self.films["picture later"], "-c", "copy", mkv)
        damaged.write_bytes(self.films["picture later"].read_bytes()[:-200])
        asked, wanted = [], []
        for name, src in self.films.items():
            for kind, stream in (("vide", "v:0"), ("soun", "a:0")):
                stored = packet_times(src, stream, "-ignore_editlist", "1")
                meant = packet_times(src, stream)
                # The last packet is never hidden, so it tells how far all of them are moved.
                add = max(meant) - max(stored)
                asked += [src, kind, stored[0], src, kind, stored[0] + add]
                wanted += [add, 0]                  # Android 10 and older; Android 11 and newer
        for other in (mkv, damaged, JAVA):
            asked += [other, "vide", 0]
            wanted.append(0)
        said = subprocess.run(["java", "-cp", self.tmp / "java", "lab.kp26.shrink.Try", *map(str, asked)],
                              check=True, capture_output=True, text=True).stdout.split()
        self.assertEqual(len(said), len(wanted))
        for got, want, what in zip(map(int, said), wanted, asked[::3]):
            self.assertAlmostEqual(got, want, delta=40, msg=str(what))
        self.assertGreater(max(wanted), 1400000)
        self.assertLess(min(wanted), -1300000)


if __name__ == "__main__":
    unittest.main()
