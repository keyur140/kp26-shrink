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
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import kp26shrink as ks                     # noqa: E402
from test_app import base_manifest          # noqa: E402
from test_security import seal              # noqa: E402

VIDEOS = [{"file": "wide.mp4", "turn": 0}, {"file": "upright.mp4", "turn": 90}]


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
    for v in VIDEOS:
        flat = folder / "flat.mp4"
        named = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                 "-color_range", "tv"] if v["turn"] else []
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=4", "-f", "lavfi", "-i", "sine=440:d=4",
               "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-b:v", "12M", *named,
               "-c:a", "aac", flat)
        ffmpeg("-display_rotation", v["turn"], "-i", flat, "-c", "copy", folder / v["file"])
    (folder / "expected.json").write_text(json.dumps(
        {"version": version, "containers": containers, "videos": VIDEOS}), encoding="utf-8")


def videos(folder):
    """The small video shows the same pictures, the same way up, for as long, with its sound."""
    bad = 0
    for v in VIDEOS:
        small, first = folder / ("small-" + v["file"]), folder / v["file"]
        seen = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(small)],
            check=True, capture_output=True, text=True).stdout)
        kinds = sorted(s["codec_type"] for s in seen["streams"])
        size = "720:1280" if v["turn"] else "1280:720"
        # ffmpeg turns both pictures upright before they are compared.
        said = ffmpeg("-i", small, "-i", first, "-lavfi",
                      f"[0:v]scale={size},fps=30[a];[1:v]scale={size},fps=30[b];[a][b]psnr", "-f", "null", "-")
        print("     ", re.search(r"PSNR y:.*", said)[0], [
            [s.get(k) for k in ("codec_type", "start_time", "nb_frames", "color_range", "color_space")]
            for s in seen["streams"]])
        psnr = float(re.search(r"average:([\d.]+|inf)", said)[1])
        for shift in (-1, 1):     # one picture early or late: only to explain a low number
            moved = ffmpeg("-i", small, "-i", first, "-lavfi",
                           f"[0:v]setpts=PTS+{shift}/30/TB,scale={size},fps=30[a];[1:v]scale={size},fps=30[b];"
                           "[a][b]psnr", "-f", "null", "-")
            print("      moved by", shift, re.search(r"PSNR y:.*", moved)[0])
        good = (kinds == ["audio", "video"] and abs(float(seen["format"]["duration"]) - 4) < 0.3
                and small.stat().st_size < first.stat().st_size and psnr > 30)
        bad += not good
        print("ok   " if good else "FAIL ", v["file"], first.stat().st_size, "->", small.stat().st_size,
              "bytes,", kinds, seen["format"]["duration"], "s, PSNR", psnr)
    return bad


if __name__ == "__main__":
    action, where = sys.argv[1], Path(sys.argv[2])
    sys.exit(make(where) if action == "make" else videos(where))
