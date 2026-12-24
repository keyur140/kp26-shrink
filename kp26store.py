#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""
kp26store — advanced storage layer for KP26 Shrink (v0.6/v0.7 slices).

Content-defined chunking, content-addressed deduplication store,
incremental snapshots, partial reconstruction, XOR parity repair,
archive health checks and a preservation digital-twin report.

Honest scope: single-parity (recover any ONE missing chunk per group),
local directory store, no cloud. The verifier decides: every chunk is
hash-checked on read, repair is recorded, nothing is silently fixed.
"""
import argparse, hashlib, json, sys, zlib
from pathlib import Path

VERSION = "0.6.0-store"
MIN_CHUNK, TARGET_MASK, MAX_CHUNK = 16 * 1024, (1 << 16) - 1, 256 * 1024
PARITY_GROUP = 8

def sha(b):
    return hashlib.sha256(b).hexdigest()

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()

def cdc_chunks(data, min_size=MIN_CHUNK, mask=TARGET_MASK, max_size=MAX_CHUNK):
    """Content-defined chunking via rolling polynomial hash (gear-like).
    Boundaries depend on content, so a small edit only re-chunks locally."""
    chunks, start, h = [], 0, 0
    for i, byte in enumerate(data):
        h = ((h << 1) + byte + 1) & 0xFFFFFFFF
        size = i - start + 1
        if size >= min_size and (h & mask) == 0 or size >= max_size:
            chunks.append(data[start:i + 1])
            start = i + 1
    if start < len(data) or not chunks:
        chunks.append(data[start:])
    return chunks

class Store:
    """Content-addressed chunk store: ID(chunk) = SHA256(chunk)."""
    def __init__(self, root):
        self.root = Path(root)
        (self.root / "chunks").mkdir(parents=True, exist_ok=True)
        (self.root / "snapshots").mkdir(parents=True, exist_ok=True)

    def _chunk_path(self, cid):
        return self.root / "chunks" / cid[:2] / cid

    def put_chunk(self, data):
        cid = sha(data)
        path = self._chunk_path(cid)
        if path.exists():
            return cid, False
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(zlib.compress(data, 9))
        return cid, True

    def get_chunk(self, cid):
        raw = zlib.decompress(self._chunk_path(cid).read_bytes())
        if sha(raw) != cid:
            raise ValueError(f"chunk {cid[:12]} hash mismatch: corrupted")
        return raw

    def has_chunk(self, cid):
        return self._chunk_path(cid).exists()

    def snapshot(self, files, name):
        """files: {arcname: bytes}. Returns manifest with dedup stats."""
        manifest = {"format": "kp26store/1", "name": name,
                    "tool_version": VERSION, "files": {}, "parity": []}
        new_bytes = total_bytes = 0
        all_chunk_ids = []
        for arcname, data in sorted(files.items()):
            ids = []
            for chunk in cdc_chunks(data):
                cid, is_new = self.put_chunk(chunk)
                ids.append(cid)
                all_chunk_ids.append(cid)
                total_bytes += len(chunk)
                if is_new:
                    new_bytes += len(chunk)
            manifest["files"][arcname] = {
                "bytes": len(data), "sha256": sha(data), "chunks": ids}
        # XOR parity: one parity chunk per group recovers any one loss.
        # Parity is computed over UNIQUE physical chunks only: a chunk
        # referenced twice (dedup) must enter the XOR once, otherwise
        # duplicate references cancel (x XOR x = 0) and repair breaks.
        unique_chunk_ids = list(dict.fromkeys(all_chunk_ids))
        for g in range(0, len(unique_chunk_ids), PARITY_GROUP):
            group = unique_chunk_ids[g:g + PARITY_GROUP]
            if len(group) < 2:
                continue
            parity = bytearray()
            for cid in group:
                raw = self.get_chunk(cid)
                if len(raw) > len(parity):
                    parity.extend(b"\0" * (len(raw) - len(parity)))
                for i, b in enumerate(raw):
                    parity[i] ^= b
            pid, _ = self.put_chunk(bytes(parity))
            manifest["parity"].append({
                "group": group, "parity_chunk": pid,
                "parity_bytes": len(parity),
                "chunk_lengths": {cid: len(self.get_chunk(cid))
                                  for cid in group}})
        # Physical accounting: actual compressed bytes on disk for every
        # chunk this snapshot references, parity included.
        referenced = set(all_chunk_ids) | {p["parity_chunk"]
                                           for p in manifest["parity"]}
        physical = sum(self._chunk_path(cid).stat().st_size
                       for cid in referenced if self.has_chunk(cid))
        manifest["stats"] = {
            "logical_bytes": total_bytes,
            "new_logical_bytes": new_bytes,
            "logical_dedup_ratio": round(total_bytes / max(1, new_bytes), 3),
            "physical_bytes_on_disk": physical,
            "physical_ratio": round(total_bytes / max(1, physical), 3),
            "chunks": len(all_chunk_ids),
            "unique_chunks": len(set(all_chunk_ids))}
        manifest["manifest_sha256"] = sha(canonical(
            {k: v for k, v in manifest.items() if k != "manifest_sha256"}))
        (self.root / "snapshots" / f"{name}.json").write_bytes(canonical(manifest))
        return manifest

    def load(self, name):
        m = json.loads((self.root / "snapshots" / f"{name}.json").read_text())
        recorded = m.get("manifest_sha256")
        actual = sha(canonical({k: v for k, v in m.items()
                                if k != "manifest_sha256"}))
        if recorded != actual:
            raise ValueError(f"snapshot {name} manifest hash mismatch: "
                             "metadata tampered or corrupted, refusing")
        return m

    def extract(self, name, arcname):
        """Partial reconstruction: one file, hash-verified."""
        m = self.load(name)
        entry = m["files"][arcname]
        data = b"".join(self.get_chunk(cid) for cid in entry["chunks"])
        if sha(data) != entry["sha256"]:
            raise ValueError(f"{arcname} reconstruction hash mismatch")
        return data

    def health(self, name):
        m = self.load(name)
        missing, corrupted = [], []
        ids = {cid for f in m["files"].values() for cid in f["chunks"]}
        ids |= {p["parity_chunk"] for p in m["parity"]}
        for cid in sorted(ids):
            if not self.has_chunk(cid):
                missing.append(cid)
            else:
                try:
                    self.get_chunk(cid)
                except Exception:
                    corrupted.append(cid)
        return {"snapshot": name, "chunks_checked": len(ids),
                "missing": missing, "corrupted": corrupted,
                "healthy": not missing and not corrupted,
                "manifest_sha256": m["manifest_sha256"]}

    def repair(self, name):
        """Recover missing/corrupted chunks from XOR parity where possible.
        Every repair is reported; unrecoverable losses are named."""
        m = self.load(name)
        report = self.health(name)
        bad = set(report["missing"]) | set(report["corrupted"])
        repaired, unrecoverable = [], []
        for cid in sorted(bad):
            done = False
            # A lost parity chunk itself can be recomputed from its
            # (unique) group when every group chunk is healthy.
            for p in m["parity"]:
                if cid == p["parity_chunk"] and all(
                        self.has_chunk(c) and c not in bad
                        for c in dict.fromkeys(p["group"])):
                    parity = bytearray()
                    for c in dict.fromkeys(p["group"]):
                        raw = self.get_chunk(c)
                        if len(raw) > len(parity):
                            parity.extend(b"\0" * (len(raw) - len(parity)))
                        for i, b in enumerate(raw):
                            parity[i] ^= b
                    if sha(bytes(parity)) == cid:
                        path = self._chunk_path(cid)
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(zlib.compress(bytes(parity), 9))
                        repaired.append(cid); done = True
                    break
            for p in m["parity"]:
                if cid in p["group"] and cid != p["parity_chunk"] \
                        and self.has_chunk(p["parity_chunk"]) \
                        and p["parity_chunk"] not in bad:
                    # unique others: legacy groups may repeat a chunk id
                    others = list(dict.fromkeys(
                        c for c in p["group"] if c != cid))
                    if all(self.has_chunk(c) and c not in bad for c in others):
                        parity = bytearray(self.get_chunk(p["parity_chunk"]))
                        for other in others:
                            raw = self.get_chunk(other)
                            for i, b in enumerate(raw):
                                parity[i] ^= b
                        length = p.get("chunk_lengths", {}).get(cid)
                        candidates = [length] if length is not None else \
                            range(len(parity), -1, -1)
                        for length in candidates:
                            if sha(bytes(parity[:length])) == cid:
                                path = self._chunk_path(cid)
                                path.parent.mkdir(parents=True, exist_ok=True)
                                path.write_bytes(zlib.compress(
                                    bytes(parity[:length]), 9))
                                repaired.append(cid)
                                done = True
                                break
                if done:
                    break
            if not done:
                unrecoverable.append(cid)
        return {"repaired": repaired, "unrecoverable": unrecoverable,
                "healthy_after": self.health(name)["healthy"]}

    def digital_twin(self, name):
        m = self.load(name)
        h = self.health(name)
        return {
            "object": name, "format": m["format"],
            "preservation_mode": "EXACT (chunked, content-addressed)",
            "logical_bytes": m["stats"]["logical_bytes"],
            "physical_bytes_on_disk": m["stats"].get("physical_bytes_on_disk"),
            "logical_dedup_ratio": m["stats"].get("logical_dedup_ratio"),
            "physical_ratio": m["stats"].get("physical_ratio"),
            "files": {k: {"bytes": v["bytes"], "sha256": v["sha256"],
                          "chunks": len(v["chunks"])}
                      for k, v in m["files"].items()},
            "integrity": "verified" if h["healthy"] else "DAMAGED",
            "reconstruction": "available" if h["healthy"] else "repair needed",
            "parity_groups": len(m["parity"]),
            "manifest_sha256": m["manifest_sha256"],
            "state": [
                "original fingerprints recorded",
                "content-defined chunks stored by hash",
                "deduplication measured",
                "XOR parity recorded per group",
                "health checked on demand; repair recorded",
            ],
        }

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", default="kp26-store")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("snapshot"); p.add_argument("name"); p.add_argument("files", nargs="+")
    p = sub.add_parser("extract"); p.add_argument("name"); p.add_argument("file")
    p.add_argument("-o", "--out")
    p = sub.add_parser("health"); p.add_argument("name")
    p = sub.add_parser("repair"); p.add_argument("name")
    p = sub.add_parser("twin"); p.add_argument("name")
    a = ap.parse_args()
    store = Store(a.store)
    if a.cmd == "snapshot":
        files = {Path(f).name: Path(f).read_bytes() for f in a.files}
        m = store.snapshot(files, a.name)
        print(json.dumps(m["stats"], indent=2))
    elif a.cmd == "extract":
        data = store.extract(a.name, a.file)
        if a.out:
            Path(a.out).write_bytes(data)
            print(f"extracted {a.file}: {len(data)} bytes, hash verified")
        else:
            sys.stdout.buffer.write(data)
    elif a.cmd == "health":
        print(json.dumps(store.health(a.name), indent=2))
    elif a.cmd == "repair":
        print(json.dumps(store.repair(a.name), indent=2))
    elif a.cmd == "twin":
        print(json.dumps(store.digital_twin(a.name), indent=2))

if __name__ == "__main__":
    main()
