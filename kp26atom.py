#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""
kp26atom — Keyur's atomic shrinking test (2026-12-24):
one code, one infrastructure, shrink applied up to 26 times in ONE go,
stopping automatically at the floor (or 1 byte if it ever got there).
Each pass is hash-sealed; the hash chain is recorded.

Also tests the end-point idea honestly: store ONLY one hash number
(32 bytes) and try to drive the data back from that hash alone.
"""
import hashlib, io, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).parent

def sha(b): return hashlib.sha256(b).hexdigest()

def atom_pack(src, passes=26):
    """Shrink in one go, up to `passes` times, stop at the floor."""
    cur = Path(src); chain = []
    for i in range(1, passes + 1):
        out = ROOT / "atom" / f"pass_{i:02d}.kp26"
        out.parent.mkdir(exist_ok=True)
        r = subprocess.run([sys.executable, str(ROOT / "kp26shrink.py"), "pack",
                            str(cur), "--mode", "exact", "-o", str(out)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            # In exact mode "stored as it is" always passes, so this is not a
            # gate that refused: the pack command itself failed. Say why.
            why = (r.stderr.strip().splitlines() or ["no message"])[-1]
            chain.append({"pass": i, "result": "pack failed: " + why, "bytes": None})
            break
        size = out.stat().st_size
        chain.append({"pass": i, "bytes": size, "sha256": sha(out.read_bytes())})
        if size >= cur.stat().st_size:
            chain[-1]["result"] = "floor reached, auto-stop"
            break
        if size <= 1:
            chain[-1]["result"] = "1 byte reached"
            break
        cur = out
    return chain

def hash_only_test():
    """Can one hash number give the data back? Counting + collision demo."""
    # A 32-byte hash has 2^256 possible values. Files are unlimited, so by
    # counting alone, many different files must share hashes in principle,
    # and a hash cannot encode which file it came from. Small demo with a
    # 2-byte hash (65,536 values): generate 200,000 tiny files, count how
    # many collide on the same hash -> retrieval from hash alone is ambiguous.
    seen = {}
    collisions = 0
    for i in range(200_000):
        h = hashlib.sha256(f"file-{i}".encode()).digest()[:2]
        if h in seen:
            collisions += 1
        else:
            seen[h] = i
    return {"hash_values_2byte": 65536, "files_tried": 200_000,
            "distinct_hashes_seen": len(seen), "collisions": collisions}

if __name__ == "__main__":
    if len(sys.argv) > 1:
        src = sys.argv[1]
        if not Path(src).is_file():
            sys.exit(f"kp26atom: no such file: {src}")
        print(f"ATOM PACK: {src} ({Path(src).stat().st_size:,} bytes), up to 26 passes, one go")
        chain = atom_pack(src)
        for c in chain:
            print(" ", c)
        final = [c for c in chain if c.get("bytes")]
        orig = Path(src).stat().st_size
        if final and min(c["bytes"] for c in final) < orig:
            print(f"smallest reached: {min(c['bytes'] for c in final):,} bytes "
                  f"at pass {min(final, key=lambda c: c['bytes'])['pass']}")
        else:
            print(f"smallest reached: {orig:,} bytes (the original itself; "
                  f"shrinking only grew it, floor is pass 0)")
    else:
        print("ATOM PACK: no file given, so this part is left out. "
              "To run it: python3 kp26atom.py <file>")
    print("\nHASH-ONLY RETRIEVAL TEST:")
    print(" ", json.dumps(hash_only_test()))
    print("  A 32-byte SHA-256 is an address/fingerprint, not a container:")
    print("  it can verify or look up data stored somewhere, it cannot")
    print("  regenerate data that was never stored.")
