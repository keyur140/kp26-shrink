#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# SPDX-License-Identifier: AGPL-3.0-only
"""Files for android/test_on_phone.mjs.

    python3 android/make_test_files.py make FOLDER     writes them
    python3 android/make_test_files.py videos FOLDER   checks the videos that the phone made smaller
"""
import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import kp26shrink as ks                     # noqa: E402
from test_app import base_manifest          # noqa: E402
from test_security import seal              # noqa: E402
from test_video_timestamps import cut_film, film, flash_and_beep    # noqa: E402

# "seen" is the size of the new picture as a person sees it. In "late" the picture starts 1.5 seconds after the sound.
# From "cut" the first 1.3 seconds were cut away: its pictures are still in the file, with a note not to show them.
VIDEOS = [{"file": "wide.mp4", "turn": 0, "seen": [1280, 720], "lasts": 4},
          {"file": "upright.mp4", "turn": 90, "seen": [720, 1280], "lasts": 4},
          {"file": "late.mp4", "seen": [640, 360], "lasts": 5, "flash": True},
          {"file": "cut.mp4", "seen": [640, 360], "lasts": 3.7, "flash": True}]
# Made with settings from the Advanced page. The upright video is stored lying on its side: 400 x 1000 at most must
# give 400 x 712, and not 224 x 400.
OWN = [
    {"file": "own-wide.mp4", "from": "wide.mp4", "seen": [640, 360], "lasts": 4, "fps": 10,
     "settings": {"width": 640, "height": 640, "fps": 10, "vbit": 900}},
    {"file": "own-upright.mp4", "from": "upright.mp4", "seen": [400, 712], "lasts": 4, "fps": 30,
     "settings": {"width": 400, "height": 1000, "vbit": 1200}},
    {"file": "own-limit.mp4", "from": "wide.mp4", "seen": [640, 640], "lasts": 4, "fps": 30, "most": 1000000,
     "settings": {"fit": "stretch", "width": 640, "height": 640, "limit": "on", "target": 1, "vbit": 20000}},
]


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-y", *map(str, args)], check=True,
                          capture_output=True, text=True).stderr


def make(folder):
    folder.mkdir(parents=True, exist_ok=True)
    version = re.search(r'^const APP_VERSION="([\d.]+)";$', (ROOT / "app/app.js").read_text("utf-8"), re.M)[1]
    dice = random.Random(26)
    text = b"".join(b"%d;%d\n" % (i, dice.randrange(999)) for i in range(400000))
    source = folder / "table.csv"
    source.write_bytes(text)
    containers = {}
    other = folder / "other.csv"
    other.write_bytes(text[::-1])
    # xz-9 and lzma-9 are one format. With the same contents the app would
    # rightly take the second for a file it has, so that one gets other contents.
    for c in [c for f in (source, other) for c in ks.file_candidates(f, "exact", folder)
              if (c["strategy"] == "lzma-9") == (f is other)]:
        way = c["strategy"]
        text = (other if way == "lzma-9" else source).read_bytes()
        name = f"table-{way}.csv"
        seal(folder / f"{way}.kp26",
             base_manifest(c["data"], original_name=name, original_bytes=len(text),
                           original_sha256=ks.sha_bytes(text), strategy=way, payload_ext=c["ext"]),
             {"payload." + c["ext"]: c["data"]})
        containers[f"{way}.kp26"] = {"name": name, "sha256": ks.sha_bytes(text)}
    if len(containers) < 7:
        raise SystemExit(f"only {sorted(containers)}: zstd or brotli is missing here")
    for n in (1, 2, 3):
        ffmpeg("-f", "lavfi", "-i", f"testsrc2=s={n}20x90", "-frames:v", 1, folder / f"picture{n}.png")
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=200x200", "-frames:v", 1, folder / "it's ünï.png")
    # One video names its colours, as phones do, and one does not.
    for v in VIDEOS[:2]:
        flat = folder / "flat.mp4"
        named = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                 "-color_range", "tv"] if v["turn"] else []
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=4", "-f", "lavfi", "-i", "sine=440:d=4",
               "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-b:v", "12M", *named,
               "-c:a", "aac", flat)
        ffmpeg("-display_rotation", v["turn"], "-i", flat, "-c", "copy", folder / v["file"])
    # AC-3 is the sound of many films. A phone may read it and still have no way to write it.
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=3", "-f", "lavfi", "-i", "sine=440:d=3", "-c:v", "libx264",
           "-preset", "veryfast", "-pix_fmt", "yuv420p", "-b:v", "6M", "-c:a", "ac3", folder / "strange.mp4")
    film(folder / "late.mp4", picture_from=1.5, size="640x360")
    cut_film(folder / "cut.mp4", size="640x360")
    for v in OWN:
        shutil.copyfile(folder / v["from"], folder / v["file"])
    ffmpeg("-f", "lavfi", "-i", "sine=f=330:d=5:r=48000", "-f", "lavfi", "-i", "sine=f=2200:d=5:r=48000",
           "-filter_complex", "[0]tremolo=f=3:d=0.6[a];[1]tremolo=f=5:d=0.8,volume=0.4[b];[a][b]join=inputs=2:channel_layout=stereo",
           "-c:a", "pcm_s16le", folder / "sound.wav")
    (folder / "expected.json").write_text(json.dumps(
        {"version": version, "containers": containers, "videos": VIDEOS, "own": OWN}), encoding="utf-8")


def packets(path, kind):
    """(time in seconds, contents) of the packets of a stream that a player uses."""
    said = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", kind, "-show_data_hash", "md5", "-show_packets", "-of", "json", str(path)],
        check=True, capture_output=True, text=True).stdout)["packets"]
    return [(float(p["pts_time"]), p["data_hash"]) for p in said]


def videos(folder):
    """The small video shows the same pictures, the same way up, for as long, together with the same sound."""
    bad = 0

    def ok(what, good, *seen):
        nonlocal bad
        bad += not good
        print("ok   " if good else "FAIL ", what, *seen)

    for v in VIDEOS + OWN:
        small, first, name = folder / ("small-" + v["file"]), folder / v["file"], v["file"]
        seen = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(small)],
            check=True, capture_output=True, text=True).stdout)
        kinds = sorted(s["codec_type"] for s in seen["streams"])
        lasts, size = float(seen["format"]["duration"]), (first.stat().st_size, small.stat().st_size)
        ok(name + ": a picture and a sound, as long as the original, and smaller",
           kinds == ["audio", "video"] and abs(lasts - v["lasts"]) < 0.3 and size[1] < min(size[0], v.get("most", size[0])),
           kinds, lasts, "s", *size)
        # The sound is copied as it is: the same packets up to the last one. Only what lies before the start may be
        # missing. On Android 11 and newer the app once left all of it out, and only the empty track was there.
        was, now = packets(first, "a:0"), packets(small, "a:0")
        shown = sum(at >= 0 for at, _ in was)
        same = len(now) >= shown and [x for _, x in now] == [x for _, x in was][-len(now):]
        ok(name + ": the sound is the same, packet for packet", same, len(now), "of", len(was))
        if not same:
            continue
        # The same packet in both files says how far the whole video has moved. The pictures must have moved with it:
        # they are compared with those that the original shows at that moment.
        moved = now[-1][0] - was[-1][0]
        pictures = [at for at, _ in packets(small, "v:0")]
        ok(name + ": the first picture is there from the start", abs(min(pictures)) < 0.001 and abs(moved) < 0.06, min(pictures), moved)
        own = "settings" in v
        if own:
            # The size and the pictures a second are the ones that were set.
            picture = next(s for s in seen["streams"] if s["codec_type"] == "video")
            turned = any(abs(d.get("rotation", 0)) == 90 for d in picture.get("side_data_list", []))
            is_size = [picture["width"], picture["height"]][::-1 if turned else 1]
            ok(name + ": comes out as it was set",
               is_size == v["seen"] and 0.9 * 4 * v["fps"] <= len(pictures) <= 4 * v["fps"] + 1, is_size, "at", len(pictures), "pictures in 4 s")
        size = ":".join(map(str, v["seen"]))
        # With fewer pictures, each is compared with the one of the original that was shown at that moment.
        rate, then = ("", ",setpts=PTS-0.005/TB") if own else (",fps=30", ",fps=30")
        # ffmpeg turns both pictures upright before they are compared. The graphics
        # of the virtual phones read every video with the colours of BT.601, also one
        # that is marked BT.709 (measured on 25 December 2026). Newer versions of
        # Android then write the copy as BT.709, so the copy is also compared with
        # the original read that way. A cut, turned or moved picture fails both.
        psnr = {}
        for read, change in (("as it is", ""), ("read as BT.601", ":in_color_matrix=bt601:out_color_matrix=bt709")):
            said = ffmpeg("-copyts", "-i", small, "-i", first, "-lavfi",
                          f"[0:v]setpts=PTS-({moved})/TB,scale={size}{rate}[a];[1:v]scale={size}{change}{then}[b];[a][b]psnr",
                          "-f", "null", "-")
            psnr[read] = float(re.search(r"average:([\d.]+|inf)", said)[1])
        ok(name + ": shows the same pictures at the same moments", max(psnr.values()) > (28 if own else 30), "PSNR", psnr)
        if "flash" in v:
            (flash, beep), (flash_was, beep_was) = flash_and_beep(small), flash_and_beep(first)
            ok(name + ": flash and beep come together", abs((beep - flash) - (beep_was - flash_was)) < 0.05, flash, beep)
    return bad


if __name__ == "__main__":
    action, where = sys.argv[1], Path(sys.argv[2])
    sys.exit(make(where) if action == "make" else videos(where))
