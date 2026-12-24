#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""Experiment: does adaptive selection beat a fixed strategy on held-out
assets? Fixed baseline = zstd-19 for files / smallest-profile default
candidate order. Adaptive = full candidate set + gate + profile.
Reports wins/losses honestly, failures included."""
import json, tempfile
from pathlib import Path
import kp26shrink as ks
import benchmark as bench

def main():
    corpus = bench.gen() or bench.CORPUS
    rows = []
    for i, path in enumerate(sorted(corpus.iterdir())):
        if path.suffix == ".json" and "recipe" in path.name:
            continue
        kind, cands = ks.evaluate(path, "small")
        adaptive = ks.select_best(cands, "smallest")
        fixed_pool = [c for c in cands if c["strategy"] in
                      ("zstd-19", "stored-raw") and c["passes_gate"]]
        fixed = min(fixed_pool, key=lambda c: len(c["data"])) if fixed_pool else None
        rows.append({
            "asset": path.name, "split": "held-out" if i % 3 == 2 else "dev",
            "original": path.stat().st_size,
            "adaptive_bytes": len(adaptive["data"]) if adaptive else None,
            "adaptive_strategy": adaptive["strategy"] if adaptive else None,
            "fixed_bytes": len(fixed["data"]) if fixed else None,
            "adaptive_wins": bool(adaptive and fixed and
                                  len(adaptive["data"]) < len(fixed["data"])),
        })
    held = [r for r in rows if r["split"] == "held-out"]
    summary = {"assets": len(rows), "held_out": len(held),
               "adaptive_wins_held_out": sum(r["adaptive_wins"] for r in held),
               "adaptive_total_held_out": sum(r["adaptive_bytes"] or 0 for r in held),
               "fixed_total_held_out": sum(r["fixed_bytes"] or 0 for r in held),
               "rows": rows}
    out = Path(__file__).parent / "benchmark" / "ADAPTIVE_EXPERIMENT.json"
    out.write_text(json.dumps(summary, indent=2))
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=2))

if __name__ == "__main__":
    main()
