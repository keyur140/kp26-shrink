#!/usr/bin/env python3
# ============================================================================
# KP26 Shrink — Verifiable Adaptive Storage & Reconstruction Engine
# Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent)
# ORCID: https://orcid.org/0009-0008-5261-043X
# GitHub: https://github.com/keyur140/kp26-shrink
# Contact: kp26.research.lab@gmail.com
# Affiliations: (1) MSc Artificial Intelligence student, Brunel University
# London, UK; (2) KP26 Research Lab, London, UK. Conducted independently;
# not an official Brunel University London project. KP26 Research Lab is
# the author's personal research name; it is not a registered company.
# Copyright (C) 2026 KEYUR SHAILESHKUMAR PATEL. Sole author and sole
# copyright holder. Code licence: GNU AGPL-3.0-only (see LICENSE), or a
# commercial licence (see COMMERCIAL.md). Documents: CC BY-NC-ND 4.0
# (see LICENSE-DOCS.md).
# AI assistance disclosure: developed with AI assistance (Claude / Muse)
# under the author's direction; AI tools are not authors.
# ============================================================================
"""KP26Shrink benchmark corpus v1: deterministic synthetic assets across
classes + held-out split. Publishes hashes, sizes, ratios, quality,
segment minima, encode times and failures. Run: python3 benchmark.py"""
import json, math, random, subprocess, time
from pathlib import Path
import kp26shrink as ks

ROOT = Path(__file__).parent / "benchmark"
CORPUS = ROOT / "corpus"

def gen():
    CORPUS.mkdir(parents=True, exist_ok=True)
    from PIL import Image
    import numpy as np
    rng = np.random.default_rng(26)
    # images: gradient (low), photo-like noise+structure (high), flat graphic
    x = np.linspace(0, 255, 640)[None, :].repeat(480, 0)
    y = np.linspace(0, 255, 480)[:, None].repeat(640, 1)
    Image.fromarray(np.stack([x, y, 255 - x], -1).astype(np.uint8)).save(
        CORPUS / "img-gradient.png")
    photo = np.clip(np.stack([x, y, 255 - x], -1) +
                    rng.normal(0, 18, (480, 640, 3)), 0, 255).astype(np.uint8)
    Image.fromarray(photo).save(CORPUS / "img-noisy.jpg", quality=92)
    flat = np.full((480, 640, 3), 240, np.uint8)
    flat[100:300, 100:400] = (20, 90, 200); flat[320:420, 450:600] = (220, 40, 40)
    Image.fromarray(flat).save(CORPUS / "img-flat.png")
    # audio: sine (low), noise (high), chirp
    for name, src in [("aud-sine.wav", "sine=frequency=440:duration=4"),
                      ("aud-noise.wav", "anoisesrc=duration=4:seed=26"),
                      ("aud-chirp.wav", "sine=frequency=200:duration=4")]:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                        "-i", src, "-ac", "1", str(CORPUS / name)], check=True)
    # video: low-motion testsrc, high-motion mandelbrot zoom-ish pattern
    for name, src in [("vid-testsrc.mp4", "testsrc2=size=426x240:rate=30:duration=4"),
                      ("vid-mandel.mp4", "mandelbrot=size=426x240:rate=30")]:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", src,
                        "-f", "lavfi", "-i", "sine=frequency=330:duration=4",
                        "-map", "0:v", "-map", "1:a", "-t", "4",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        str(CORPUS / name)], check=True)
    # structured files
    (CORPUS / "doc-text.txt").write_bytes(
        b"KP26 preservation contract benchmark line.\n" * 2000)
    r = random.Random(26)
    (CORPUS / "data-records.json").write_bytes(ks.canonical_json(
        [{"id": i, "v": round(r.random(), 6)} for i in range(3000)]))
    (CORPUS / "code-sample.py").write_bytes(
        Path(__file__).read_bytes() * 3)
    (CORPUS / "bin-random.bin").write_bytes(rng.bytes(200_000))
    # recipes (regenerative class)
    (CORPUS / "recipe-records.recipe.json").write_text(json.dumps(
        {"generator": "json-records", "seed": 26, "count": 20000}))
    (CORPUS / "recipe-gradient.recipe.json").write_text(json.dumps(
        {"generator": "gradient-image", "width": 1920, "height": 1080}))

def main():
    gen()
    results = []
    for i, f in enumerate(sorted(CORPUS.iterdir())):
        split = "held-out" if i % 3 == 2 else "dev"
        t0 = time.monotonic()
        try:
            out = ROOT / (f.stem + ".kp26")
            if f.name.endswith(".recipe.json"):
                m = ks.pack_recipe(f, out); mode = "regenerative"
            else:
                mode = "small"; m = ks.pack(f, mode, out)
            verify = ks.verify_container(out)
            results.append({
                "file": f.name, "split": split, "mode": mode,
                "original_sha256": m["original_sha256"],
                "original_bytes": m["original_bytes"],
                "payload_bytes": m["payload_bytes"],
                "shrink_ratio": m["shrink_ratio"], "strategy": m["strategy"],
                "quality_db": m["quality_db"],
                "segment_min_db": m.get("segment_min_db"),
                "exact": m["exact_reconstruction"],
                "verify_ok": verify["ok"],
                "wall_seconds": round(time.monotonic() - t0, 2),
                "candidates": m.get("all_candidates", []),
                "decision": m["decision"]})
            print(f"{f.name:28} x{m['shrink_ratio']:<8} {m['strategy']}")
        except SystemExit as e:
            results.append({"file": f.name, "split": split, "failure": str(e)})
            print(f"{f.name:28} FAILED: {e}")
    (ROOT / "RESULTS.json").write_text(json.dumps(results, indent=2))
    # Learning benchmark database: append-only structured history.
    import datetime, platform
    with open(ROOT / "history.jsonl", "a") as fh:
        for r in results:
            fh.write(json.dumps({**r, "candidates": len(r.get("candidates", [])),
                                 "run_at": datetime.datetime.now(
                                     datetime.timezone.utc).isoformat(),
                                 "tool_version": ks.VERSION,
                                 "platform": platform.platform()}) + "\n")
    lines = ["# KP26Shrink benchmark v1 (deterministic synthetic corpus)",
             "", "| File | Split | Mode | Original | Payload | Ratio | Strategy | Quality dB | Segment min | Verify |",
             "|---|---|---|---:|---:|---:|---|---:|---:|---|"]
    for r in results:
        if "failure" in r:
            lines.append(f"| {r['file']} | {r['split']} | - | - | - | - | FAILED: {r['failure']} | - | - | - |")
        else:
            lines.append(f"| {r['file']} | {r['split']} | {r['mode']} | "
                         f"{r['original_bytes']:,} | {r['payload_bytes']:,} | "
                         f"x{r['shrink_ratio']} | {r['strategy']} | "
                         f"{r['quality_db']} | {r['segment_min_db']} | {r['verify_ok']} |")
    lines += ["", "Hashes, candidates, failures and decisions: RESULTS.json. "
              "Synthetic corpus — real-media numbers live in real-video-test/."]
    (ROOT / "RESULTS.md").write_text("\n".join(lines) + "\n")
    print(f"\nwrote {ROOT/'RESULTS.md'} and RESULTS.json")

if __name__ == "__main__":
    main()
