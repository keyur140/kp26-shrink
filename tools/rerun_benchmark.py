#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""Run benchmark v1 again and compare it with the saved results.

  python3 tools/rerun_benchmark.py            run, compare, print
  python3 tools/rerun_benchmark.py --write    also save the comparison as
                                              benchmark/RERUN_<today>_engine-<version>.json

benchmark.py writes its results next to itself. So it is run here in a
temporary copy, and nothing in the repository changes unless --write is given
(and then only the one new file). A saved run is a dated record: --write
never replaces a file that is already there.

Two questions are answered, each with numbers that this tool measures:

  1. What reproduces? Every row of the saved benchmark/RESULTS.json is set
     beside the same row of the new run: same test file, same strategy, same
     stored size? Rows that use ffmpeg or a picture library can differ from
     machine to machine, because another version of a codec writes other bytes.
  2. Would a plain compressor have been smaller? Up to engine 0.5.2, small
     mode tried picture, sound and video codecs on such files, but no byte
     compressor (benchmark/RERUN_2026-12-25.json shows what that cost). Since
     0.5.3 the engine tries the byte compressors on every file, so its choice
     can no longer be larger than the smallest of them. This tool does not
     take that on trust: it runs zstd, xz, LZMA, bzip2, gzip and Brotli on
     every test file itself and sets the engine's choice beside them, on the
     picture, sound and video files, and on the three held-out files of
     experiment_adaptive.py against zstd-19.

Needs what the benchmark needs: numpy, Pillow, brotli, ffmpeg, zstd, xz.
"""
import argparse, datetime, hashlib, json, platform, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAVED = ROOT / "benchmark" / "RESULTS.json"
MEDIA = (".png", ".jpg", ".wav", ".mp4")


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def first_line(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        text = (out.stdout or out.stderr).strip().splitlines()
        return text[0].strip() if text else "no output"
    except (OSError, subprocess.SubprocessError) as e:
        return f"not found ({e.__class__.__name__})"


def environment(engine):
    import brotli, numpy, PIL
    return {"python": platform.python_version(), "platform": platform.platform(),
            "ffmpeg": first_line(["ffmpeg", "-version"]),
            "zstd": first_line(["zstd", "--version"]),
            "xz": first_line(["xz", "--version"]),
            "brotli": brotli.__version__, "Pillow": PIL.__version__,
            "numpy": numpy.__version__, "engine": engine.VERSION,
            "benchmark_py_sha256": sha_file(ROOT / "benchmark.py"),
            "kp26shrink_py_sha256": sha_file(ROOT / "kp26shrink.py")}


def rerun(work):
    """Run benchmark.py in `work`, a folder that holds only the two files it
    needs. Returns the rows it wrote and the folder of its test files."""
    for name in ("benchmark.py", "kp26shrink.py"):
        shutil.copy(ROOT / name, work / name)
    done = subprocess.run([sys.executable, "benchmark.py"], cwd=work,
                          capture_output=True, text=True)
    if done.returncode != 0:
        sys.exit("benchmark.py failed in the scratch copy:\n" + done.stderr[-2000:])
    rows = json.loads((work / "benchmark" / "RESULTS.json").read_text())
    return rows, work / "benchmark" / "corpus"


def compare(saved, new):
    new = {r["file"]: r for r in new}
    rows = []
    for old in saved:
        now = new.get(old["file"])
        keep = ("original_bytes", "payload_bytes", "strategy", "quality_db",
                "segment_min_db", "verify_ok")
        row = {"file": old["file"], "split": old["split"],
               "saved": {k: old.get(k) for k in keep},
               "rerun": {k: now.get(k) for k in keep} if now else None}
        row["same_test_file"] = bool(now) and \
            old.get("original_sha256") == now.get("original_sha256")
        row["same_strategy"] = bool(now) and old.get("strategy") == now.get("strategy")
        row["same_stored_bytes"] = row["same_strategy"] and \
            old.get("payload_bytes") == now.get("payload_bytes")
        rows.append(row)
    return rows


def gives_back(engine, row):
    """What a person gets back from the strategy the engine chose."""
    if engine.is_byte_strategy(row["strategy"]):
        return "the same file"
    # Since 0.5.3 "exact" is said only of the same file, and a lossless
    # picture or sound is marked with a field of its own.
    if row.get("canonical_exact") or (row.get("canonical_exact") is None and row["exact"]):
        return "the same pixels or samples in a new file"
    return "a lossy copy"


def plain_compressors(corpus, new, engine):
    """Every byte compressor on every test file that is not a recipe."""
    new = {r["file"]: r for r in new}
    out = []
    with tempfile.TemporaryDirectory() as td:
        for path in sorted(corpus.iterdir()):
            if path.name.endswith(".recipe.json"):
                continue
            cands = engine.file_candidates(path, "exact", Path(td))
            sizes = {c["strategy"]: len(c["data"]) for c in cands
                     if c["exact"] and c["strategy"] != "stored-raw"}
            best = min(sizes, key=sizes.get)
            chosen = new[path.name]
            out.append({"file": path.name, "split": chosen["split"],
                        "media": path.suffix in MEDIA,
                        "original_bytes": path.stat().st_size,
                        "engine_strategy": chosen["strategy"],
                        "engine_bytes": chosen["payload_bytes"],
                        "engine_gives_back": gives_back(engine, chosen),
                        "plain_bytes": sizes, "smallest_plain": best,
                        "smallest_plain_bytes": sizes[best],
                        "plain_is_smaller": sizes[best] < chosen["payload_bytes"],
                        "zstd19_is_smaller":
                            sizes["zstd-19"] < chosen["payload_bytes"]})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--write", action="store_true",
                    help="save the comparison as "
                         "benchmark/RERUN_<today>_engine-<version>.json")
    a = ap.parse_args()
    sys.path.insert(0, str(ROOT))
    import kp26shrink as engine
    saved = json.loads(SAVED.read_text())
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    out = ROOT / "benchmark" / f"RERUN_{today}_engine-{engine.VERSION.split('-')[0]}.json"
    if a.write and out.exists():
        sys.exit(f"{out.relative_to(ROOT)} is already there. A saved run is a dated "
                 "record and is not replaced; move it away first if it is yours to redo.")
    with tempfile.TemporaryDirectory() as td:
        new, corpus = rerun(Path(td))
        rows = compare(saved, new)
        plain = plain_compressors(corpus, new, engine)
    media = [p for p in plain if p["media"]]
    held = [p for p in plain if p["split"] == "held-out"]
    summary = {"rows": len(rows),
               "same_test_file": sum(r["same_test_file"] for r in rows),
               "same_strategy": sum(r["same_strategy"] for r in rows),
               "same_stored_bytes": sum(r["same_stored_bytes"] for r in rows),
               "media_files": len(media),
               "media_files_where_a_plain_compressor_is_smaller":
                   sum(p["plain_is_smaller"] for p in media),
               "held_out_files": len(held),
               "held_out_files_where_the_engine_beats_zstd19":
                   sum(not p["zstd19_is_smaller"] for p in held),
               "held_out_engine_total_bytes": sum(p["engine_bytes"] for p in held),
               "held_out_zstd19_total_bytes":
                   sum(p["plain_bytes"]["zstd-19"] for p in held)}
    report = {"what": "Benchmark v1 run again on another machine, set beside the "
                      "saved benchmark/RESULTS.json. Exploratory: it tests no hypothesis.",
              "made_by": "tools/rerun_benchmark.py", "date": today,
              "environment": environment(engine), "summary": summary,
              "rows": rows, "plain_compressors": plain}

    print(f"{'file':28} {'saved':>9} {'rerun':>9}  strategy")
    for r in rows:
        now = r["rerun"] or {}
        mark = "same" if r["same_stored_bytes"] else \
            "same strategy, other size" if r["same_strategy"] else "DIFFERENT"
        print(f"{r['file']:28} {r['saved']['payload_bytes']:>9,} "
              f"{now.get('payload_bytes', 0):>9,}  {r['saved']['strategy']:22} {mark}")
    print(f"\n{summary['same_stored_bytes']} of {summary['rows']} rows give the same "
          f"stored size; {summary['same_strategy']} of {summary['rows']} choose the "
          f"same strategy; {summary['same_test_file']} of {summary['rows']} test "
          "files are byte-identical to the saved run's.")
    print("\nPlain compressors on the picture, sound and video test files:")
    for p in media:
        print(f"  {p['file']:18} engine {p['engine_bytes']:>8,} ({p['engine_strategy']}, "
              f"{p['engine_gives_back']}); smallest plain {p['smallest_plain_bytes']:>8,} "
              f"({p['smallest_plain']}, the same file)"
              + ("  <- plain is smaller" if p["plain_is_smaller"] else ""))
    print("\nThe held-out files of experiment_adaptive.py, against zstd-19 really run:")
    for p in held:
        print(f"  {p['file']:18} engine {p['engine_bytes']:>8,} ({p['engine_strategy']}, "
              f"{p['engine_gives_back']}); zstd-19 {p['plain_bytes']['zstd-19']:>8,} "
              "(the same file)" + ("  <- zstd-19 is smaller" if p["zstd19_is_smaller"] else ""))
    print(f"  totals: engine {summary['held_out_engine_total_bytes']:,} bytes, zstd-19 "
          f"{summary['held_out_zstd19_total_bytes']:,} bytes; the engine is smaller on "
          f"{summary['held_out_files_where_the_engine_beats_zstd19']} of "
          f"{summary['held_out_files']}")
    if a.write:
        out.write_text(json.dumps(report, indent=2) + "\n")
        print(f"\nwrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
