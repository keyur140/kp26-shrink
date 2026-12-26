#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""What small and tiny mode keep of a picture, a sound or a video, and what
the container says about it.

Up to engine 0.5.2 these modes lost things that no quality number showed: a
second sound channel, transparency, the turn of a photo taken sideways, a
colour profile, every frame of an animation but the first, the picture of an
Ogg film. A lossless re-encoding was called "exact", although the file that
came back was a new one. And the plain compressors were not tried on
pictures, sound and video, so "the smallest candidate" was not the smallest.

Every test in this file fails on engine 0.5.2.
Run: python3 -m unittest tests.test_what_is_kept -v   (from the repository)"""
import io, json, subprocess, sys, tempfile, unittest, wave
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import kp26shrink as ks
import kp26verify as kv

ENGINE = str(ROOT / "kp26shrink.py")
SAME_FILE = "the original file, byte for byte"
SAME_CONTENT = "the same pixels or samples as the original, in a new file"
SMALLER = "a smaller version of the original, as its manifest declares"
PICTURE_WAYS = ("webp-lossless", "png", "webp-q80", "jpeg-q85")
SOUND_WAYS = ("flac-lossless", "opus-48k", "mp3-64k")
VIDEO_WAYS = ("hevc-crf28+aac", "av1-crf35+opus", "h264-crf23+aac")

_all_ways_of_keeping_the_file = ks.file_candidates

def only_stored_as_it_is(src, mode, tmp):
    """Stands in for file_candidates when a test wants a re-encoded candidate
    to win, so that it can unpack one: of the ways that keep the file itself,
    only "store it as it is" is offered."""
    return [c for c in _all_ways_of_keeping_the_file(src, mode, tmp)
            if c["strategy"] == "stored-raw"]

def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, args)], check=True)

def picture(size=(96, 64)):
    """Smooth colour with one sharp block, as an array of height x width x 3."""
    import numpy as np
    w, h = size
    x = np.linspace(0, 255, w)[None, :].repeat(h, 0)
    y = np.linspace(0, 255, h)[:, None].repeat(w, 1)
    a = np.stack([x, y, 255 - x], -1).astype(np.uint8)
    a[h // 4:h // 2, w // 4:w // 2] = (200, 30, 30)
    return a

def see_through():
    """A 64 x 64 picture that fades in from the left, with a band that is
    fully clear (and has colour under it) and a band that is fully solid."""
    import numpy as np
    a = np.dstack([picture((64, 64)), np.zeros((64, 64), np.uint8)])
    a[..., 3] = np.linspace(0, 255, 64).astype(np.uint8)[None, :]
    a[:16, :, 3] = 0
    a[48:, :, 3] = 255
    return a

def textured(size=(320, 240)):
    """The same picture with a fine grain, like a photo: the plain
    compressors do badly on it, and a lossy way stays far above the floor."""
    import numpy as np
    grain = np.random.default_rng(26).normal(0, 4, (size[1], size[0], 3))
    return (picture(size) + grain).round().clip(0, 255).astype(np.uint8)

def flat_picture(path):
    """Three flat colours: lossless WebP is the smallest way to store it."""
    import numpy as np
    from PIL import Image
    a = np.zeros((64, 64, 3), np.uint8)
    a[:32] = (200, 30, 30); a[32:, :32] = (20, 90, 200); a[32:, 32:] = (250, 250, 250)
    Image.fromarray(a).save(path)
    return a

def tones(path, pitches, rate=16000, seconds=1.0, loud=9000, noise=0):
    """A 16-bit WAV file with one tone for each channel. Returns its samples
    as an array of frames x channels."""
    import numpy as np
    t = np.arange(int(rate * seconds)) / rate
    rng = np.random.default_rng(26)
    x = np.stack([np.sin(2 * np.pi * f * t) * loud +
                  (rng.normal(0, noise, t.size) if noise else 0) for f in pitches], -1)
    x = x.round().clip(-32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(len(pitches)); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(x.tobytes())
    return x

def film(path, sound=True, *more):
    """One second of a moving test pattern, 160 x 120, ten frames a second."""
    args = ["-f", "lavfi", "-i", "testsrc2=size=160x120:rate=10:duration=1"]
    if sound:
        args += ["-f", "lavfi", "-i", "sine=frequency=660:duration=1"]
    ffmpeg(*args, "-c:v", "libx264", "-pix_fmt", "yuv420p",
           *(["-c:a", "aac", "-shortest"] if sound else []), *more, path)

def pitch_of_each_channel(samples, rate):
    """The strongest pitch in each channel, in Hz."""
    import numpy as np
    return [float(np.argmax(np.abs(np.fft.rfft(samples[:, ch].astype(np.float64))))
                  * rate / len(samples)) for ch in range(samples.shape[1])]

def wav_samples(path):
    """(channels, rate, samples as frames x channels) of a 16-bit WAV file."""
    import numpy as np
    with wave.open(str(path)) as w:
        channels, rate = w.getnchannels(), w.getframerate()
        frames = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    return channels, rate, frames.reshape(-1, channels)

class Case(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def pack(self, src, mode="small", re_encoded=False, **more):
        """Pack `src`; returns (manifest, container). With `re_encoded`, the
        plain compressors stay out, so that a re-encoded candidate wins."""
        box = self.tmp / (Path(src).name + ".kp26")
        if re_encoded:
            with mock.patch.object(ks, "file_candidates", only_stored_as_it_is):
                m = ks.pack(src, mode, box, **more)
            self.assertIn("canonical_form", m, "a re-encoded candidate was to win here")
        else:
            m = ks.pack(src, mode, box, **more)
        self.assertTrue(kv.verify(box)["ok"])       # the second checker agrees
        return m, box

    def tried(self, cands, names):
        """The candidates of `names`, each one tried and not left out."""
        by_name = {c["strategy"]: c for c in cands}
        for name in names:
            self.assertIn(name, by_name)
        return [by_name[name] for name in names]

    def not_tried(self, cands, names, *words):
        """Every candidate of `names` is recorded as not tried, for a reason
        that has all of `words`, holds no data and cannot be chosen."""
        for c in self.tried(cands, names):
            with self.subTest(c["strategy"]):
                reason = c["checks"]["not_tried"]
                for word in words:
                    self.assertIn(word, reason)
                self.assertEqual(c["data"], b"")
                self.assertFalse(c["passes_gate"])

    def comes_back_as_it_was(self, src, mode="small"):
        """Pack and unpack: the very same bytes come back, the container says
        "exact", and it says that small mode fell back to that."""
        m, box = self.pack(src, mode)
        self.assertIs(m["exact_reconstruction"], True)
        self.assertIs(m["fallback_to_exact"], True)
        self.assertNotIn("canonical_form", m)
        self.assertIn("fell back", m["decision"])
        m, out, same_file = ks.unpack(box, self.tmp / ("back_" + Path(src).name))
        self.assertIs(same_file, True)
        self.assertEqual(out.read_bytes(), Path(src).read_bytes())
        return m

    def refused(self, box, *words, to="refused.png"):
        """Unpacking `box` stops with a message that has all of `words`, and
        writes nothing."""
        out = self.tmp / to
        with self.assertRaises(SystemExit) as stop:
            ks.unpack(box, out)
        for word in words:
            self.assertIn(word, str(stop.exception))
        self.assertFalse(out.exists(), "a refused container must not write a file")

    def by_hand(self, payload, name="hand.kp26", **fields):
        """A container sealed correctly around `payload`, with a manifest
        that says what the test wants it to say."""
        m = {"format": "kp26shrink/2", "original_name": "original.bin", "kind": "image",
             "mode": "small", "original_bytes": 1, "original_sha256": "0" * 64,
             "strategy": "webp-lossless", "payload_ext": "webp",
             "payload_bytes": len(payload), "payload_sha256": ks.sha_bytes(payload),
             "exact_reconstruction": False, "quality_db": None}
        m.update(fields)
        box = self.tmp / name
        ks.write_container(box, m, {f"payload.{m['payload_ext']}": payload})
        return box


class TestPictures(Case):
    def test_a_photo_taken_sideways_is_stored_the_way_it_is_shown(self):
        import numpy as np
        from PIL import Image, ImageOps
        src = self.tmp / "photo.jpg"
        exif = Image.Exif(); exif[0x0112] = 6    # "show it turned a quarter to the right"
        Image.fromarray(picture()).save(src, quality=95, exif=exif)
        shown = np.asarray(ImageOps.exif_transpose(Image.open(src)).convert("RGB"))
        self.assertEqual(shown.shape[:2], (96, 64))         # upright: taller than wide
        _, cands = ks.evaluate(src, "small")
        for c in self.tried(cands, PICTURE_WAYS):
            with self.subTest(c["strategy"]):
                got = np.asarray(Image.open(io.BytesIO(c["data"])).convert("RGB"))
                self.assertEqual(got.shape, shown.shape)
                self.assertGreaterEqual(ks.psnr(shown, got), 30)
                self.assertTrue(any("orientation" in line for line in c["reductions"]))
                self.assertEqual((c["canonical_form"]["width"],
                                  c["canonical_form"]["height"]), (64, 96))
        m, box = self.pack(src, re_encoded=True)
        self.assertTrue(any("orientation" in line for line in m["reductions"]))
        _, out, _ = ks.unpack(box, self.tmp / "back.png")
        back = np.asarray(Image.open(out).convert("RGB"))
        self.assertEqual(back.shape, shown.shape)
        self.assertGreaterEqual(ks.psnr(shown, back), 30)

    def test_transparency_is_kept(self):
        import numpy as np
        from PIL import Image
        a = see_through()
        src = self.tmp / "glass.png"
        Image.fromarray(a).save(src)
        _, cands = ks.evaluate(src, "small")
        self.not_tried(cands, ["jpeg-q85"], "transparency")
        for c in self.tried(cands, ["webp-lossless", "png", "webp-q80"]):
            with self.subTest(c["strategy"]):
                self.assertEqual(c["canonical_form"]["mode"], "RGBA")
                got = np.asarray(Image.open(io.BytesIO(c["data"])).convert("RGBA"))
                if c["strategy"] == "webp-q80":
                    self.assertGreaterEqual(ks.psnr(a[..., 3], got[..., 3]), 30)
                else:       # lossless: every pixel, also the colour nobody sees
                    self.assertTrue(np.array_equal(got, a))
                    self.assertIs(c["canonical_exact"], True)
        m, box = self.pack(src, re_encoded=True)
        self.assertEqual(m["canonical_form"]["mode"], "RGBA")
        _, out, _ = ks.unpack(box, self.tmp / "back.png")
        back = Image.open(out)
        self.assertEqual(back.mode, "RGBA")
        average, _ = ks.picture_quality(a, np.asarray(back))
        self.assertTrue(np.array_equal(np.asarray(back), a) or average >= 30)

    def test_a_picture_with_transparency_cannot_be_written_as_a_jpeg(self):
        from PIL import Image
        src = self.tmp / "glass.png"
        Image.fromarray(see_through()).save(src)
        _, box = self.pack(src, re_encoded=True)
        out = self.tmp / "back.jpg"
        with self.assertRaises(SystemExit) as stop:
            ks.unpack(box, out)
        self.assertIn("OUTPUT REFUSED", str(stop.exception))
        self.assertIn(".png", str(stop.exception))
        self.assertFalse(out.exists())

    def test_the_quality_number_sees_transparency(self):
        a = see_through()
        solid = a.copy(); solid[..., 3] = 255               # the transparency is gone
        average, worst = ks.picture_quality(a, solid)
        self.assertLess(average, ks.FLOORS["tiny"])
        self.assertLess(worst, ks.FLOORS["tiny"] - ks.SEGMENT_TOLERANCE_DB)
        hidden = a.copy(); hidden[:16, :, :3] = 255 - hidden[:16, :, :3]
        # only colour under fully clear pixels differs: nothing that is seen
        self.assertEqual(ks.picture_quality(a, hidden), (99.0, None))
        # and a picture without transparency is measured as it always was
        rgb, other = picture(), picture()
        other[10:20, 10:20] //= 2
        self.assertEqual(ks.picture_quality(rgb, other)[0], round(ks.psnr(rgb, other), 2))

    def test_the_colour_profile_travels_with_the_picture(self):
        from PIL import Image
        try:
            from PIL import ImageCms
            profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        except ImportError:         # Pillow built without LittleCMS: any bytes will do
            profile = bytes(range(256)) * 2
        src = self.tmp / "profiled.png"
        Image.fromarray(textured()).save(src, icc_profile=profile)
        _, cands = ks.evaluate(src, "small")
        for c in self.tried(cands, PICTURE_WAYS):
            with self.subTest(c["strategy"]):
                with Image.open(io.BytesIO(c["data"])) as held:
                    self.assertEqual(held.info.get("icc_profile"), profile)
        _, box = self.pack(src, re_encoded=True)
        _, out, _ = ks.unpack(box, self.tmp / "back.png")
        with Image.open(out) as back:
            self.assertEqual(back.info.get("icc_profile"), profile)

    def test_an_animation_is_not_turned_into_a_still_picture(self):
        import numpy as np
        from PIL import Image
        frames = [Image.fromarray(np.full((32, 32, 3), v, np.uint8)) for v in (0, 120, 250)]
        for name in ("moving.gif", "moving.png", "moving.webp"):
            with self.subTest(name):
                src = self.tmp / name
                frames[0].save(src, save_all=True, append_images=frames[1:],
                               duration=80, loop=0, **({"lossless": True}
                                                       if name.endswith("webp") else {}))
                with Image.open(src) as made:
                    self.assertEqual(made.n_frames, 3)
                kind, cands = ks.evaluate(src, "small")
                self.assertEqual(kind, "image")
                self.not_tried(cands, PICTURE_WAYS, "3 frames")
                self.comes_back_as_it_was(src)

    def test_a_picture_with_more_than_8_bits_is_not_cut_down(self):
        import numpy as np
        from PIL import Image
        deep = self.tmp / "deep.png"
        Image.fromarray((np.arange(64 * 64).reshape(64, 64) * 16).astype(np.uint16)).save(deep)
        print_colours = self.tmp / "print.jpg"
        Image.fromarray(picture()).convert("CMYK").save(print_colours, quality=95)
        for src, mode in ((deep, "I;16"), (print_colours, "CMYK")):
            with self.subTest(src.name):
                with Image.open(src) as made:
                    self.assertEqual(made.mode, mode)
                _, cands = ks.evaluate(src, "small")
                self.not_tried(cands, PICTURE_WAYS, mode)
                self.comes_back_as_it_was(src)


class TestSound(Case):
    def test_stereo_stays_stereo(self):
        src = self.tmp / "two.wav"
        x = tones(src, (440, 1000))
        _, cands = ks.evaluate(src, "small")
        for c in self.tried(cands, ["flac-lossless", "opus-48k"]):
            with self.subTest(c["strategy"]):
                self.assertIs(c["checks"]["channels_kept"], True)
                self.assertEqual(c["canonical_form"],
                                 {"kind": "samples", "channels": 2,
                                  "sample_rate": 16000, "bits": 16})
                held = self.tmp / ("candidate." + c["ext"])
                held.write_bytes(c["data"])
                got = pitch_of_each_channel(ks.sound_samples(held, 16000, 2), 16000)
                self.assertAlmostEqual(got[0], 440, delta=5)    # each channel
                self.assertAlmostEqual(got[1], 1000, delta=5)   # is its own tone
        m, box = self.pack(src, re_encoded=True)
        self.assertEqual(m["canonical_form"]["channels"], 2)
        _, out, _ = ks.unpack(box, self.tmp / "back.wav")
        channels, rate, back = wav_samples(out)
        self.assertEqual((channels, rate), (2, 16000))
        got = pitch_of_each_channel(back, 16000)
        self.assertAlmostEqual(got[0], 440, delta=5)
        self.assertAlmostEqual(got[1], 1000, delta=5)
        if m["canonical_exact"]:
            self.assertEqual(back.tobytes(), x.tobytes())

    def test_a_way_that_cannot_hold_every_channel_fails_the_gate(self):
        src = self.tmp / "six.wav"
        tones(src, (200, 300, 400, 500, 600, 700))
        _, cands = ks.evaluate(src, "small")
        mp3, = self.tried(cands, ["mp3-64k"])           # MP3 holds two channels at most
        self.assertIs(mp3["checks"]["channels_kept"], False)
        self.assertFalse(mp3["passes_gate"])
        _, box = self.pack(src)
        _, out, _ = ks.unpack(box, self.tmp / "back.wav")
        self.assertEqual(wav_samples(out)[0], 6)

    def test_the_gate_refuses_a_candidate_that_lost_a_channel(self):
        src = self.tmp / "any.wav"
        tones(src, (440,))
        lost = dict(strategy="t", ext="opus", data=b"x" * 10, exact=False,
                    quality_db=60.0, segment_min_db=60.0, canonical_sha="0" * 64)
        for kept in (True, False):
            with mock.patch.object(ks, "audio_candidates", lambda *a: [
                    dict(lost, checks={"channels_kept": kept})]):
                _, cands = ks.evaluate(src, "small")
            self.assertIs(next(c for c in cands if c["strategy"] == "t")["passes_gate"], kept)

    def test_sound_that_is_not_16_bit_gets_no_lossless_label(self):
        src = self.tmp / "deep.wav"
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:a", "pcm_s24le", src)
        _, cands = ks.evaluate(src, "small")
        self.not_tried(cands, ["flac-lossless"], "16-bit")
        opus, = self.tried(cands, ["opus-48k"])
        self.assertTrue(any("16-bit" in line for line in opus["reductions"]))
        self.assertFalse(any(c["canonical_exact"] for c in cands))
        _, box = self.pack(src)
        m, out, same_file = ks.unpack(box, self.tmp / "back.wav")
        self.assertTrue(same_file or not m["canonical_exact"])

    def test_a_file_with_two_sound_streams_is_kept_whole(self):
        src = self.tmp / "two_streams.ogg"
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=1",
               "-f", "lavfi", "-i", "sine=frequency=880:duration=1",
               "-map", "0", "-map", "1", "-c:a", "flac", src)
        kind, cands = ks.evaluate(src, "small")
        self.assertEqual(kind, "audio")
        self.not_tried(cands, SOUND_WAYS, "2 sound streams")
        self.comes_back_as_it_was(src)

    def test_lossless_sound_is_a_new_file_and_says_so(self):
        src = self.tmp / "hiss.wav"
        x = tones(src, (440,), rate=8000, loud=6000, noise=3000)    # no lossy way passes
        _, cands = ks.evaluate(src, "small")
        # 128,000 bits a second in the original: MP3 gets 45 % of them.
        flac, opus, mp3 = self.tried(cands, ("flac-lossless", "opus-48k", "mp3-57k"))
        self.assertFalse(opus["passes_gate"] or mp3["passes_gate"])
        self.assertIs(flac["exact"], False)
        self.assertIs(flac["canonical_exact"], True)
        # Up to 0.5.2 every FLAC candidate carried 8,192 empty bytes, and was
        # larger here than the WAV file it was made from.
        self.assertLess(len(flac["data"]), src.stat().st_size)
        m, box = self.pack(src, re_encoded=True)
        self.assertEqual(m["strategy"], "flac-lossless")
        self.assertIs(m["exact_reconstruction"], False)
        self.assertIs(m["canonical_exact"], True)
        self.assertIs(m["fallback_to_exact"], True)
        self.assertIn("fell back", m["decision"])
        m, out, same_file = ks.unpack(box, self.tmp / "back.wav")
        self.assertIs(same_file, False)
        self.assertEqual(ks.came_back(m, same_file), SAME_CONTENT)
        channels, rate, back = wav_samples(out)
        self.assertEqual((channels, rate), (1, 8000))
        self.assertEqual(back.tobytes(), x.tobytes())


class TestVideo(Case):
    def test_reading_the_turn_of_a_video(self):
        self.assertEqual(ks.stream_rotation({"side_data_list": [{"rotation": -90}]}), -90)
        self.assertEqual(ks.stream_rotation({"side_data_list": [
            {"side_data_type": "Display Matrix", "displaymatrix": "...", "rotation": 90}]}), 90)
        self.assertEqual(ks.stream_rotation({"tags": {"rotate": "270"}}), 270)
        for nothing in ({}, {"side_data_list": None}, {"tags": {"rotate": "sideways"}},
                        {"side_data_list": [{"rotation": "?"}]}):
            self.assertEqual(ks.stream_rotation(nothing), 0)
        coded = {"codec_type": "video", "width": 1920, "height": 1080, "duration": "2.5",
                 "side_data_list": [{"rotation": -90}]}
        with mock.patch.object(ks, "probe_streams", lambda path, demuxer=None: [coded]):
            self.assertEqual(ks._stream_durations("phone.mp4"),
                             {"video": 2.5, "width": 1080, "height": 1920})

    def test_a_video_filmed_upright_can_be_packed(self):
        flat, src = self.tmp / "flat.mp4", self.tmp / "upright.mp4"
        film(flat, False)
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-display_rotation", "90",
                            "-i", str(flat), "-c", "copy", str(src)], capture_output=True)
        if r.returncode or not any(ks.stream_rotation(st) for st in ks.probe_streams(src)):
            self.skipTest("this ffmpeg cannot write a rotation into a file")
        kind, cands = ks.evaluate(src, "small")     # 0.5.2 stopped here with an error
        self.assertEqual(kind, "video")
        for c in self.tried(cands, VIDEO_WAYS):
            with self.subTest(c["strategy"]):
                self.assertIs(c["checks"]["resolution_match"], True)
                self.assertTrue(c["passes_gate"])
                self.assertEqual((c["canonical_form"]["width"],
                                  c["canonical_form"]["height"]), (120, 160))
                self.assertTrue(any("turned" in line for line in c["reductions"]))
        _, box = self.pack(src, re_encoded=True)
        _, out, _ = ks.unpack(box, self.tmp / "back.mkv")
        self.assertFalse(any(ks.stream_rotation(st) for st in ks.probe_streams(out)))
        shown = ks._stream_durations(out)
        self.assertEqual((shown["width"], shown["height"]), (120, 160))

    def test_a_video_with_more_than_one_sound_or_with_subtitles_is_kept_whole(self):
        base = self.tmp / "base.mp4"
        film(base)
        two = self.tmp / "two_sounds.mkv"
        ffmpeg("-i", base, "-f", "lavfi", "-i", "sine=frequency=880:duration=1",
               "-map", "0:v", "-map", "0:a", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", two)
        words = self.tmp / "words.srt"
        words.write_text("1\n00:00:00,000 --> 00:00:01,000\nhello\n")
        titled = self.tmp / "with_words.mkv"
        ffmpeg("-i", base, "-i", words, "-map", "0", "-map", "1", "-c", "copy", "-c:s", "srt", titled)
        for src, word in ((two, "2 sound streams"), (titled, "subtitle")):
            with self.subTest(src.name):
                kind, cands = ks.evaluate(src, "small")
                self.assertEqual(kind, "video")
                self.not_tried(cands, VIDEO_WAYS, word)
                self.comes_back_as_it_was(src)

    def test_the_streams_decide_between_sound_and_video(self):
        from PIL import Image
        ogg_film = self.tmp / "film.ogv"            # begins like every Ogg sound file
        made = False
        for codec in ("libtheora", "libvpx"):
            r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                                "testsrc2=size=160x120:rate=10:duration=1", "-f", "lavfi",
                                "-i", "sine=frequency=440:duration=1", "-c:v", codec,
                                "-c:a", "libvorbis", str(ogg_film)], capture_output=True)
            made = made or r.returncode == 0
            if made:
                break
        if not made:
            self.skipTest("this ffmpeg cannot write an Ogg film")
        self.assertEqual(ogg_film.read_bytes()[:4], b"OggS")
        self.assertEqual(ks.sniff_kind(ogg_film), "video")
        only_sound = self.tmp / "song.m4a"          # begins like every MP4 video
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:a", "aac", only_sound)
        self.assertEqual(only_sound.read_bytes()[4:8], b"ftyp")
        self.assertEqual(ks.sniff_kind(only_sound), "audio")
        cover = self.tmp / "cover.png"
        Image.fromarray(picture()).save(cover)
        with_cover = self.tmp / "song.mp3"          # a cover picture is not a film
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-i", cover,
               "-map", "0:a", "-map", "1:v", "-c:a", "libmp3lame", "-c:v", "png",
               "-disposition:v:0", "attached_pic", "-id3v2_version", "3", with_cover)
        self.assertEqual(ks.sniff_kind(with_cover), "audio")
        text = self.tmp / "notes.mp4"               # by its name, as before
        text.write_text("only words\n" * 20)
        self.assertEqual(ks.sniff_kind(text), "video")
        # Up to 0.5.2 small mode stored the sound track of the Ogg film alone.
        kind, cands = ks.evaluate(ogg_film, "small")
        self.assertEqual(kind, "video")
        self.assertFalse({c["strategy"].split("-")[0] for c in cands} & {"flac", "opus", "mp3"})
        _, box = self.pack(ogg_film)
        _, out, _ = ks.unpack(box, self.tmp / "back.ogv")
        self.assertIn("video", [st.get("codec_type") for st in ks.probe_streams(out)])

    def test_the_sound_of_a_video_keeps_its_channels(self):
        src = self.tmp / "stereo.mp4"
        film(src, True, "-ac", "2")
        _, cands = ks.evaluate(src, "small")
        for c in self.tried(cands, VIDEO_WAYS):
            with self.subTest(c["strategy"]):
                self.assertIs(c["checks"]["channels_kept"], True)
                self.assertTrue(any("not measured" in line for line in c["reductions"]))
                self.assertIs(c["canonical_exact"], False)


class TestWhatTheContainerSays(Case):
    def test_exact_is_said_only_of_the_same_file(self):
        import numpy as np
        from PIL import Image
        src = self.tmp / "flat.png"
        a = flat_picture(src)
        m, box = self.pack(src)                     # every candidate competes
        self.assertEqual(m["strategy"], "webp-lossless")
        self.assertIs(m["exact_reconstruction"], False)     # 0.5.2 wrote true here
        self.assertIs(m["canonical_exact"], True)
        self.assertEqual(m["canonical_form"], {"kind": "pixels", "mode": "RGB",
                                                "width": 64, "height": 64, "bits": 8})
        self.assertIs(m["fallback_to_exact"], False)        # lossy ways passed as well
        self.assertIn("Lossy candidates passed the gate as well", m["decision"])
        chosen = next(c for c in m["all_candidates"] if c["strategy"] == "webp-lossless")
        self.assertEqual((chosen["exact"], chosen["canonical_exact"]), (False, True))
        m, out, same_file = ks.unpack(box, self.tmp / "back.png")
        self.assertIs(same_file, False)
        self.assertEqual(ks.came_back(m, same_file), SAME_CONTENT)
        self.assertTrue(np.array_equal(np.asarray(Image.open(out).convert("RGB")), a))

    def test_a_file_that_is_no_picture_sound_or_video_says_why_it_is_exact(self):
        src = self.tmp / "words.txt"
        src.write_text("the same line again and again\n" * 200)
        m, box = self.pack(src)
        self.assertIs(m["exact_reconstruction"], True)
        self.assertIs(m["fallback_to_exact"], False)
        self.assertNotIn("canonical_form", m)
        self.assertNotIn("canonical_exact", m)
        self.assertIn("no lossy candidates", m["decision"])
        m, out, same_file = ks.unpack(box, self.tmp / "back.txt")
        self.assertIs(same_file, True)
        self.assertEqual(ks.came_back(m, same_file), SAME_FILE)

    def test_the_command_line_says_what_came_back(self):
        from PIL import Image
        flat, words, photo = self.tmp / "flat.png", self.tmp / "words.txt", self.tmp / "photo.png"
        flat_picture(flat)
        words.write_text("the same line again and again\n" * 200)
        Image.fromarray(textured()).save(photo)
        for src, said, loses in ((words, SAME_FILE, False), (flat, SAME_CONTENT, True),
                                 (photo, SMALLER, True)):
            with self.subTest(src.name):
                box = self.tmp / (src.name + ".kp26")
                r = subprocess.run([sys.executable, ENGINE, "pack", str(src), "--mode", "small",
                                    "-o", str(box)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual("not carried:" in r.stdout, loses)
                r = subprocess.run([sys.executable, ENGINE, "unpack", str(box), "-o",
                                    str(self.tmp / ("back_" + src.stem + ".png"))],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn(said, r.stdout)
                self.assertEqual("not carried:" in r.stdout, loses)

    def test_a_promise_that_does_not_hold_is_refused(self):
        import numpy as np
        from PIL import Image
        def webp(array):
            buf = io.BytesIO(); Image.fromarray(array).save(buf, format="WEBP", lossless=True)
            return buf.getvalue()
        a = picture((64, 64))
        other = a.copy(); other[0, 0] = (1, 2, 3)
        form = {"kind": "pixels", "mode": "RGB", "width": 64, "height": 64, "bits": 8}
        sha = ks.sha_bytes(a.tobytes())
        good = self.by_hand(webp(a), "good.kp26", canonical_exact=True, canonical_form=form,
                            canonical_sha256=sha)
        m, out, same_file = ks.unpack(good, self.tmp / "good.png")
        self.assertEqual(ks.came_back(m, same_file), SAME_CONTENT)
        # other pixels than promised
        self.refused(self.by_hand(webp(other), canonical_exact=True, canonical_form=form,
                                  canonical_sha256=sha), "RECONSTRUCTION MISMATCH")
        # "the file itself" said of a picture that was encoded again
        self.refused(self.by_hand(webp(a), exact_reconstruction=True, canonical_form=form,
                                  canonical_sha256=sha), "MANIFEST REFUSED", "re-encoded")
        # another size than the manifest declares
        self.refused(self.by_hand(webp(a), canonical_form=dict(form, width=32)),
                     "PAYLOAD REFUSED", "64 x 64")
        for bad in ([1, 2], "RGB", dict(form, mode="CMYK"), dict(form, mode=None)):
            with self.subTest(form=bad):
                self.refused(self.by_hand(webp(a), canonical_form=bad), "MANIFEST REFUSED")
        # a payload that is the file itself has no "same pixels" to promise
        for extra in ({"canonical_exact": True}, {"canonical_form": form}):
            with self.subTest(extra=extra):
                self.refused(self.by_hand(b"the file itself", kind="file",
                                          strategy="stored-raw", payload_ext="bin",
                                          original_bytes=15,
                                          original_sha256=ks.sha_bytes(b"the file itself"),
                                          exact_reconstruction=True, **extra),
                             "MANIFEST REFUSED", to="refused.bin")

    def test_a_promise_about_sound_or_video_that_does_not_hold_is_refused(self):
        src = self.tmp / "hiss.wav"
        x = tones(src, (440, 1000), rate=8000, loud=6000, noise=3000)
        flac = self.tmp / "p.flac"
        ffmpeg("-i", src, "-c:a", "flac", flac)
        form = {"kind": "samples", "channels": 2, "sample_rate": 8000, "bits": 16}
        said = dict(kind="audio", strategy="flac-lossless", payload_ext="flac")
        good = self.by_hand(flac.read_bytes(), "good.kp26", **said, canonical_exact=True,
                            canonical_form=form, canonical_sha256=ks.sha_bytes(x.tobytes()))
        m, out, same_file = ks.unpack(good, self.tmp / "good.wav")
        self.assertEqual(ks.came_back(m, same_file), SAME_CONTENT)
        self.assertEqual(wav_samples(out)[2].tobytes(), x.tobytes())
        self.refused(self.by_hand(flac.read_bytes(), **said, canonical_exact=True,
                                  canonical_form=form, canonical_sha256="1" * 64),
                     "RECONSTRUCTION MISMATCH", to="refused.wav")
        # the payload has two channels: a manifest that says one or six is wrong
        for channels in (1, 6):
            with self.subTest(channels=channels):
                self.refused(self.by_hand(flac.read_bytes(), **said,
                                          canonical_form=dict(form, channels=channels)),
                             "PAYLOAD REFUSED", "channel", to="refused.wav")
        for bad in (dict(form, channels=0), dict(form, channels="2"),
                    dict(form, channels=True), dict(form, channels=10 ** 9),
                    dict(form, sample_rate=0), dict(form, sample_rate=None)):
            with self.subTest(form=bad):
                self.refused(self.by_hand(flac.read_bytes(), **said, canonical_form=bad),
                             "MANIFEST REFUSED", to="refused.wav")
        clip = self.tmp / "clip.mp4"
        film(clip, False)
        self.refused(self.by_hand(clip.read_bytes(), kind="video", strategy="h264-crf23+aac",
                                  payload_ext="mp4", canonical_exact=True,
                                  canonical_form={"kind": "frames", "width": 160,
                                                  "height": 120, "frames_per_second": 10}),
                     "MANIFEST REFUSED", "video", to="refused.mp4")

    def test_containers_written_before_0_5_3_still_unpack(self):
        import numpy as np
        from PIL import Image
        a = picture((64, 64))
        buf = io.BytesIO(); Image.fromarray(a).save(buf, format="WEBP", lossless=True)
        # As 0.5.2 wrote it: "exact" stood for "the same RGB pixels".
        old = self.by_hand(buf.getvalue(), "old.kp26", exact_reconstruction=True,
                           canonical_sha256=ks.sha_bytes(a.tobytes()))
        m, out, same_file = ks.unpack(old, self.tmp / "old.png")
        self.assertIs(same_file, False)             # it never was the same file
        self.assertEqual(ks.came_back(m, same_file), SAME_CONTENT)
        self.assertTrue(np.array_equal(np.asarray(Image.open(out).convert("RGB")), a))
        self.refused(self.by_hand(buf.getvalue(), exact_reconstruction=True,
                                  canonical_sha256="1" * 64), "RECONSTRUCTION MISMATCH")
        # sound: 0.5.2 mixed it to one channel and hashed that
        src = self.tmp / "one.wav"
        x = tones(src, (440,), rate=8000, loud=6000, noise=3000)
        flac = self.tmp / "p.flac"
        ffmpeg("-i", src, "-c:a", "flac", flac)
        old = self.by_hand(flac.read_bytes(), "old_sound.kp26", kind="audio",
                           strategy="flac-lossless", payload_ext="flac",
                           exact_reconstruction=True,
                           canonical_sha256=ks.sha_bytes(x.tobytes()))
        m, out, same_file = ks.unpack(old, self.tmp / "old.wav")
        self.assertIs(same_file, False)
        self.assertEqual(ks.came_back(m, same_file), SAME_CONTENT)
        self.assertEqual(wav_samples(out)[2].tobytes(), x.tobytes())
        # a lossy one says so
        lossy = self.by_hand(buf.getvalue(), "lossy.kp26", strategy="webp-q80")
        m, out, same_file = ks.unpack(lossy, self.tmp / "lossy.png")
        self.assertEqual(ks.came_back(m, same_file), SMALLER)

    def test_a_bundle_says_the_same_for_each_of_its_files(self):
        from PIL import Image
        flat, words, photo = self.tmp / "flat.png", self.tmp / "words.txt", self.tmp / "photo.png"
        flat_picture(flat)
        words.write_text("the same line again and again\n" * 200)
        Image.fromarray(textured()).save(photo)
        box = self.tmp / "all.kp26"
        m = ks.pack_bundle([flat, words, photo], "small", box)
        self.assertTrue(kv.verify(box)["ok"])
        by_name = {i["original_name"]: i for i in m["items"]}
        self.assertEqual([(by_name[n]["exact_reconstruction"], by_name[n].get("canonical_exact"),
                           by_name[n]["fallback_to_exact"]) for n in
                          ("words.txt", "flat.png", "photo.png")],
                         [(True, None, False), (False, True, False), (False, False, False)])
        self.assertTrue(by_name["photo.png"]["reductions"])
        _, _, results = ks.unpack(box, self.tmp / "all_back")
        self.assertEqual({item["original_name"]: ks.came_back(item, same)
                          for item, _, same in results},
                         {"words.txt": SAME_FILE, "flat.png": SAME_CONTENT,
                          "photo.png": SMALLER})


class TestPlainCompressorsCompete(Case):
    def test_a_sound_that_packs_exactly_to_less_is_stored_exactly(self):
        src = self.tmp / "tone.wav"
        tones(src, (440,))                          # a pure tone: xz and Brotli do well
        _, cands = ks.evaluate(src, "small")
        opus, = self.tried(cands, ["opus-48k"])
        self.assertTrue(opus["passes_gate"])        # a lossy way passes ...
        m, box = self.pack(src)
        self.assertTrue(ks.is_byte_strategy(m["strategy"]))     # ... and is not the smallest
        self.assertLess(m["payload_bytes"], len(opus["data"]))
        self.assertIs(m["exact_reconstruction"], True)
        self.assertIs(m["fallback_to_exact"], False)
        self.assertIn("Lossy candidates passed the gate as well", m["decision"])
        m, out, same_file = ks.unpack(box, self.tmp / "back.wav")
        self.assertIs(same_file, True)
        self.assertEqual(out.read_bytes(), src.read_bytes())

    def test_a_shrink_mode_is_never_larger_than_exact_mode_or_than_the_file(self):
        import numpy as np
        from PIL import Image
        photo, sound, clip = self.tmp / "photo.png", self.tmp / "hiss.wav", self.tmp / "clip.mp4"
        Image.fromarray(picture()).save(photo)
        tones(sound, (440,), rate=8000, loud=6000, noise=3000)
        film(clip, False)
        noise = self.tmp / "noise.png"
        Image.fromarray(np.random.default_rng(26).integers(
            0, 256, (48, 48, 3), dtype=np.uint8)).save(noise)
        for src in (photo, sound, clip, noise):
            exact, _ = self.pack(src, "exact")
            for mode in ("small", "tiny"):
                with self.subTest(src.name, mode=mode):
                    m, _ = self.pack(src, mode)
                    self.assertLessEqual(m["payload_bytes"], exact["payload_bytes"])
                    self.assertLessEqual(m["payload_bytes"], src.stat().st_size)
                    names = {c["strategy"] for c in m["all_candidates"]}
                    self.assertTrue({"stored-raw", "zstd-19", "xz-9", "gzip-9"} <= names)

    def test_a_fall_back_to_exact_is_written_down(self):
        import numpy as np
        from PIL import Image
        src = self.tmp / "noise.png"
        Image.fromarray(np.random.default_rng(26).integers(
            0, 256, (48, 48, 3), dtype=np.uint8)).save(src)
        _, cands = ks.evaluate(src, "small")
        for c in self.tried(cands, ["webp-q80", "jpeg-q85"]):
            self.assertFalse(c["passes_gate"])      # noise: no lossy way reaches 30 dB
        m, _ = self.pack(src)
        self.assertIs(m["fallback_to_exact"], True)
        self.assertIn("fell back", m["decision"])
        self.assertTrue(m["exact_reconstruction"] or m["canonical_exact"])

    def test_when_a_fall_back_is_a_fall_back(self):
        lossy = dict(strategy="lossy", exact=False, canonical_exact=False, passes_gate=True)
        failed = dict(lossy, passes_gate=False)
        same_file = dict(strategy="zstd-19", exact=True, canonical_exact=False, passes_gate=True)
        same_content = dict(strategy="png", exact=False, canonical_exact=True, passes_gate=True)
        fell = ks.fell_back_to_exact
        for best in (same_file, same_content):
            self.assertTrue(fell(best, [best, failed], "small", "image"))
            self.assertTrue(fell(best, [best], "tiny", "video"))
            self.assertFalse(fell(best, [best, lossy], "small", "audio"))   # a choice
            self.assertFalse(fell(best, [best, failed], "exact", "image"))  # asked for
            self.assertFalse(fell(best, [best], "small", "file"))   # nothing lossy exists
        self.assertFalse(fell(lossy, [lossy, same_file], "small", "image"))


class TestProfiles(Case):
    def cands(self, *rows):
        return [dict(strategy=name, data=b"x" * size, exact=kept == 2,
                     canonical_exact=kept == 1, quality_db=db, encode_seconds=secs,
                     passes_gate=True)
                for name, size, kept, db, secs in rows]

    def test_balanced_compares_the_lossy_ways_with_each_other(self):
        cands = self.cands(("rough", 100, 0, 31.0, 1.0), ("fine", 900, 0, 45.0, 9.0),
                           ("middle", 500, 0, 43.0, 5.0), ("itself", 5000, 2, None, 0.0))
        pick = lambda profile, c=cands: ks.select_best(c, profile)["strategy"]
        self.assertEqual(pick("smallest"), "rough")
        self.assertEqual(pick("quality"), "itself")
        # the smallest within 3 dB of the best lossy way; 0.5.2 chose "itself"
        self.assertEqual(ks.BALANCED_WITHIN_DB, 3.0)
        self.assertEqual(pick("balanced"), "middle")
        # a way that loses nothing and is no larger takes its place
        more = cands + self.cands(("lossless", 500, 1, None, 2.0))
        self.assertEqual(pick("balanced", more), "lossless")
        larger = cands + self.cands(("lossless", 501, 1, None, 2.0))
        self.assertEqual(pick("balanced", larger), "middle")
        # nothing lossy passed: the smallest way that loses nothing
        none = self.cands(("itself", 5000, 2, None, 0.0), ("lossless", 700, 1, None, 2.0))
        self.assertEqual(pick("balanced", none), "lossless")

    def test_fast_is_the_quickest_way_that_makes_the_file_smaller(self):
        """Keeping a file as it is takes no time. Up to 0.5.2 `fast` asked
        for the shortest time alone, so it kept every file as it is."""
        itself = dict(strategy="stored-raw", data=b"x" * 5000, exact=True, canonical_exact=False,
                      quality_db=None, encode_seconds=0.0, passes_gate=True, canonical_form=None)
        plain = self.cands(("quick", 4000, 2, None, 0.2), ("tight", 300, 2, None, 3.0))
        pick = lambda c, **more: ks.select_best(c, "fast", **more)["strategy"]
        self.assertEqual(pick([itself] + plain), "quick")
        self.assertEqual(pick(plain, original_bytes=5000), "quick")     # the size, given or read
        # a picture, a sound, a video: its own encodings first, also when a
        # plain compressor is quicker
        own = self.cands(("rough", 100, 0, 31.0, 1.0), ("fine", 900, 0, 45.0, 9.0))
        for c in own:
            c["canonical_form"] = {"kind": "pixels"}
        self.assertEqual(pick([itself] + plain + own), "rough")
        # none of its own encodings is smaller than the file: the plain ones
        large = [dict(c, data=b"x" * 6000) for c in own]
        self.assertEqual(pick([itself] + plain + large), "quick")
        # nothing at all is smaller: the file as it is, and nothing larger
        self.assertEqual(pick([itself] + large + self.cands(("puffed", 5001, 2, None, 0.1))),
                         "stored-raw")
        # of two that take the same time, the smaller one
        same = self.cands(("a", 700, 2, None, 0.5), ("b", 600, 2, None, 0.5))
        self.assertEqual(pick([itself] + same), "b")
        # and on real files it shrinks: a text and a photo
        from PIL import Image
        words, photo = self.tmp / "words.txt", self.tmp / "photo.png"
        words.write_text("".join(f"line {i} of a longer text\n" for i in range(40000)))
        Image.fromarray(textured()).save(photo)
        for src in (words, photo):
            with self.subTest(src.name):
                m, _ = self.pack(src, "small", profile="fast")
                self.assertNotEqual(m["strategy"], "stored-raw")
                self.assertLess(m["payload_bytes"], m["original_bytes"])
                self.assertIn("chosen by the fast profile", m["decision"])
        self.assertIn("canonical_form", m)      # the photo: one of its own encodings

    def test_of_two_candidates_of_one_size_the_one_that_keeps_more_wins(self):
        cands = self.cands(("lossy", 100, 0, 40.0, 1.0), ("lossless", 100, 1, None, 1.0),
                           ("itself", 100, 2, None, 1.0))
        self.assertEqual(ks.select_best(cands)["strategy"], "itself")
        self.assertEqual(ks.select_best(cands[:2])["strategy"], "lossless")
        self.assertEqual(ks.select_best(cands, "quality")["strategy"], "itself")
        self.assertEqual(ks.select_best(cands[:2], "quality")["strategy"], "lossless")

    def test_a_candidate_that_loses_nothing_meets_any_quality_asked_for(self):
        cands = self.cands(("lossy", 100, 0, 35.0, 1.0), ("lossless", 400, 1, None, 1.0))
        self.assertEqual(ks.select_best(cands, min_quality=40)["strategy"], "lossless")
        self.assertEqual(ks.select_best(cands, min_quality=30)["strategy"], "lossy")
        self.assertIsNone(ks.select_best(cands[:1], min_quality=40))
        self.assertEqual(ks.pareto_frontier(cands), ["lossy", "lossless"])

    def test_every_candidate_is_timed(self):
        from PIL import Image
        photo, sound = self.tmp / "photo.png", self.tmp / "tone.wav"
        Image.fromarray(picture()).save(photo)
        tones(sound, (440,))
        for src, names in ((photo, PICTURE_WAYS), (sound, SOUND_WAYS)):
            _, cands = ks.evaluate(src, "small")
            for c in self.tried(cands, names):      # 0.5.2 timed only video
                with self.subTest(c["strategy"]):
                    self.assertIsInstance(c["encode_seconds"], float)


class TestHardening(Case):
    def broken_seal(self):
        """A container with the right layout whose payload was changed."""
        src = self.tmp / "words.txt"
        src.write_text("the same line again and again\n" * 200)
        _, box = self.pack(src, "exact")
        c = ks.Container(box)
        entries = {name: c.read(name) for name in c.names}
        payload = next(n for n in entries if n.startswith("payload."))
        entries[payload] = entries[payload][:-1] + bytes([entries[payload][-1] ^ 1])
        ks.write_layout(box, entries)
        return box

    def test_a_container_with_a_broken_seal_is_not_signed(self):
        box = self.broken_seal()
        key, pub = self.tmp / "k.pem", self.tmp / "k.pub"
        ks.keygen(key, pub)
        before = box.read_bytes()
        with self.assertRaises(SystemExit) as stop:
            ks.sign_container(box, key, pub)
        self.assertIn("SIGN REFUSED", str(stop.exception))
        self.assertEqual(box.read_bytes(), before)
        self.assertNotIn("signature.json", ks.Container(box).names)

    def test_inspect_says_in_one_line_that_a_seal_is_broken(self):
        r = subprocess.run([sys.executable, ENGINE, "inspect", str(self.broken_seal())],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "")
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1)
        self.assertTrue(r.stderr.startswith("INSPECT FAILED: "))

    def test_a_compressor_that_cannot_run_is_recorded_and_not_left_out(self):
        src = self.tmp / "words.txt"
        src.write_text("the same line again and again\n" * 200)
        with mock.patch.dict(sys.modules, {"brotli": None}):    # as if not installed
            _, cands = ks.evaluate(src, "exact")
            self.not_tried(cands, ["brotli-11"], "brotli", "not installed")
            m, box = self.pack(src, "exact")
        listed = next(c for c in m["all_candidates"] if c["strategy"] == "brotli-11")
        self.assertIn("not installed", listed["checks"]["not_tried"])
        self.assertNotEqual(m["strategy"], "brotli-11")
        _, out, same_file = ks.unpack(box, self.tmp / "back.txt")
        self.assertIs(same_file, True)

    def test_a_file_named_as_a_picture_that_is_none_is_kept_as_it_is(self):
        """Up to 0.5.2: "cannot use None: None", and nothing was packed."""
        from PIL import Image
        import random
        whole = io.BytesIO()
        Image.fromarray(textured()).save(whole, format="PNG")
        files = {"noise.png": random.Random(26).randbytes(3000), "empty.png": b"",
                 "words.jpg": b"this is a text, whatever its name says\n" * 20,
                 "cut.png": whole.getvalue()[:len(whole.getvalue()) // 2]}
        for name, data in files.items():
            with self.subTest(name):
                src = self.tmp / name
                src.write_bytes(data)
                _, cands = ks.evaluate(src, "small")
                self.not_tried(cands, PICTURE_WAYS, "cannot be read as a picture")
                m = self.comes_back_as_it_was(src)
                self.assertEqual(m["kind"], "image")
        # and on the command line: one line that says what was done
        r = subprocess.run([sys.executable, ENGINE, "pack", str(self.tmp / "noise.png"),
                            "--mode", "small", "-o", str(self.tmp / "n.kp26")],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        self.assertIn("fell back to losing nothing", r.stdout)

    def test_a_quality_number_can_always_be_written_down(self):
        self.assertEqual(ks.ratio_db(4.0, 4.0), 0.0)
        self.assertAlmostEqual(ks.ratio_db(1000.0, 1.0), 30.0)
        self.assertEqual(ks.ratio_db(0.0, 5.0), -99.0)      # silence came back as sound
        self.assertEqual(ks.ratio_db(5.0, 0.0), 99.0)
        self.assertEqual(ks.ratio_db(0.0, 0.0), 99.0)
        self.assertEqual(ks.ratio_db(1e300, 1e-300), 99.0)
        self.assertEqual(ks.ratio_db(1e-300, 1e300), -99.0)
        # a silent sound: packed without an error, and it comes back as it was
        silent = self.tmp / "silent.wav"
        with wave.open(str(silent), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
            w.writeframes(b"\0\0" * 16000)
        m, box = self.pack(silent)
        json.dumps(m, allow_nan=False)                      # no Infinity, no NaN in it
        _, out, same_file = ks.unpack(box, self.tmp / "silent_back.wav")
        self.assertIs(same_file, True)

    def test_a_folder_keeps_the_limits_that_were_asked_for(self):
        """Up to 0.5.2 --min-quality, --max-seconds and --hardware were read
        and then not used when more than one file was packed."""
        from PIL import Image
        folder = self.tmp / "folder"
        folder.mkdir()
        Image.fromarray(textured()).save(folder / "photo.png")
        (folder / "words.txt").write_text("the same line again and again\n" * 200)
        free = ks.pack_bundle([folder], "small", self.tmp / "free.kp26")
        held = ks.pack_bundle([folder], "small", self.tmp / "held.kp26", min_quality=99.0)
        photo = lambda m: next(i for i in m["items"] if i["original_name"] == "photo.png")
        self.assertIs(photo(free).get("canonical_exact"), False)       # a lossy way wins
        self.assertTrue(photo(held)["exact_reconstruction"] or photo(held)["canonical_exact"])
        with self.assertRaises(SystemExit) as stop:                    # a limit nothing can meet
            ks.pack_bundle([folder], "small", self.tmp / "none.kp26", max_seconds=-1.0)
        self.assertIn("No strategy passed", str(stop.exception))
        self.assertFalse((self.tmp / "none.kp26").exists())
        # the command line hands the limits on, also a limit of 0
        for limit, expect in ((["--min-quality", "99"], "the same pixels or samples"),
                              (["--max-seconds", "-1"], "No strategy passed")):
            r = subprocess.run([sys.executable, ENGINE, "pack", str(folder), "--mode", "small",
                                "-o", str(self.tmp / "cli.kp26")] + limit,
                               capture_output=True, text=True)
            with self.subTest(limit=limit):
                self.assertNotIn("Traceback", r.stderr)
                self.assertIn(expect, r.stdout + r.stderr)
        zero = subprocess.run([sys.executable, ENGINE, "pack", str(folder / "words.txt"),
                               "--mode", "exact", "--max-seconds", "0",
                               "-o", str(self.tmp / "zero.kp26")], capture_output=True, text=True)
        self.assertEqual(zero.returncode, 0, zero.stderr)
        made = json.loads(ks.Container(self.tmp / "zero.kp26").read("manifest.json"))
        self.assertEqual(made["encode_seconds"], 0.0)

    def test_try_shows_candidates_and_a_recipe_has_none(self):
        """Up to 0.5.2: a traceback that ended in KeyError: 'regenerative'."""
        src = self.tmp / "words.txt"
        src.write_text("the same line again and again\n" * 200)
        r = subprocess.run([sys.executable, ENGINE, "try", str(src), "--mode", "regenerative"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("invalid choice", r.stderr)
        ok = subprocess.run([sys.executable, ENGINE, "try", str(src), "--mode", "tiny"],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("stored-raw", ok.stdout)

    def test_a_missing_python_package_is_said_in_one_line(self):
        from PIL import Image
        src = self.tmp / "photo.png"
        Image.fromarray(picture()).save(src)
        # -S: start Python without the packages that were installed for it
        r = subprocess.run([sys.executable, "-S", ENGINE, "pack", str(src), "--mode", "small",
                            "-o", str(self.tmp / "p.kp26")], capture_output=True, text=True,
                           env={k: v for k, v in __import__("os").environ.items()
                                if k != "PYTHONPATH"})
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1)
        self.assertIn("Python package", r.stderr)
        self.assertIn("not installed", r.stderr)
        self.assertFalse((self.tmp / "p.kp26").exists())


if __name__ == "__main__":
    unittest.main()
