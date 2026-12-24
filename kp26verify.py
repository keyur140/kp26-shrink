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
"""
kp26verify — independent verifier for .kp26 containers.

Deliberately shares NO code with kp26shrink.py: canonical JSON, Merkle
root, hash checks and hostile-archive defences are re-implemented here
from docs/CONTAINER_SPEC.md, so a bug in the packer cannot make the
verifier agree incorrectly.

Usage:
  kp26verify.py archive.kp26 [--json] [--max-extracted-mb N]
                             [--max-entries N] [--pubkey key.pem]

Exit code 0 = verified, 1 = refused (reason printed / in JSON report).
"""
import argparse, hashlib, json, subprocess, sys, tempfile, zipfile
from pathlib import Path

MAX_ENTRIES = 10_000
MAX_EXTRACTED = 4 * 1024**3
MAX_RATIO = 10_000  # decompression-bomb guard: extracted/container

def sha(b):
    return hashlib.sha256(b).hexdigest()

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()

def merkle(entry_hashes):
    level = [hashlib.sha256(f"{n}\0{h}".encode()).digest()
             for n, h in sorted(entry_hashes.items())]
    if not level:
        return sha(b"")
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [hashlib.sha256(level[i] + level[i + 1]).digest()
                 for i in range(0, len(level), 2)]
    return level[0].hex()

class Refuse(Exception):
    pass

def hostile_checks(z, container_size, max_entries, max_extracted):
    infos = z.infolist()
    if len(infos) > max_entries:
        raise Refuse(f"too many entries: {len(infos)} > {max_entries}")
    names = [i.filename for i in infos]
    if len(set(names)) != len(names):
        raise Refuse("duplicate entry names")
    total = 0
    for i in infos:
        name = i.filename
        if name.startswith("/") or name.startswith("\\") or ".." in Path(name).parts:
            raise Refuse(f"path traversal entry: {name!r}")
        mode = (i.external_attr >> 16) & 0o170000
        if mode == 0o120000:
            raise Refuse(f"symlink entry: {name!r}")
        total += i.file_size
        if total > max_extracted:
            raise Refuse(f"extracted size exceeds limit {max_extracted}")
    if container_size and total / container_size > MAX_RATIO:
        raise Refuse(f"decompression ratio {total / container_size:.0f}x "
                     f"exceeds {MAX_RATIO}x (possible bomb)")
    return names

def verify_signature(manifest_bytes, signature, pubkey_path):
    """Ed25519 via OpenSSL. signature = dict from signature.json."""
    if signature.get("algorithm") != "Ed25519":
        raise Refuse(f"unsupported signature algorithm {signature.get('algorithm')}")
    with tempfile.TemporaryDirectory() as td:
        msg = Path(td) / "manifest.bin"; msg.write_bytes(manifest_bytes)
        sig = Path(td) / "sig.bin"
        sig.write_bytes(bytes.fromhex(signature["signature_hex"]))
        r = subprocess.run(
            ["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(pubkey_path),
             "-rawin", "-in", str(msg), "-sigfile", str(sig)],
            capture_output=True, text=True)
        if r.returncode != 0:
            raise Refuse("Ed25519 signature does not verify")
    return True

def verify(container, max_entries=MAX_ENTRIES, max_extracted=MAX_EXTRACTED,
           pubkey=None):
    container = Path(container)
    report = {"container": str(container), "ok": False, "checks": []}
    try:
        with zipfile.ZipFile(container) as z:
            names = hostile_checks(z, container.stat().st_size,
                                   max_entries, max_extracted)
            report["checks"].append("hostile-archive defences")
            if "manifest.json" not in names:
                raise Refuse("no manifest.json")
            mbytes = z.read("manifest.json")
            try:
                m = json.loads(mbytes)
            except Exception as e:
                raise Refuse(f"malformed manifest: {e}")
            if not str(m.get("format", "")).startswith("kp26shrink"):
                raise Refuse(f"unknown format {m.get('format')!r}")
            report["format"] = m["format"]
            report["mode"] = m.get("mode")
            if "integrity.json" in names:
                integ = json.loads(z.read("integrity.json"))
                actual = {n: sha(z.read(n)) for n in names
                          if n != "integrity.json" and n != "signature.json"}
                # signature.json is added after integrity; exclude it
                recorded = {k: v for k, v in integ["entry_hashes"].items()}
                if actual != recorded:
                    raise Refuse("entry hashes do not match integrity.json")
                report["checks"].append("entry hashes")
                if sha(mbytes) != integ["manifest_sha256"]:
                    raise Refuse("manifest hash mismatch")
                if merkle(actual) != integ["merkle_root"]:
                    raise Refuse("Merkle root mismatch")
                report["checks"].append("Merkle root")
                report["merkle_root"] = integ["merkle_root"]
                if mbytes != canonical(m):
                    raise Refuse("manifest is not canonical JSON")
                report["checks"].append("canonical manifest")
            items = m["items"] if "bundle" in m["format"] else [m]
            for item in items:
                payload_name = item.get("payload") or \
                    f"payload.{item['payload_ext']}"
                if payload_name not in names:
                    raise Refuse(f"missing payload {payload_name}")
                if sha(z.read(payload_name)) != item["payload_sha256"]:
                    raise Refuse(f"payload seal broken: {payload_name}")
            report["checks"].append("payload seals")
            if "signature.json" in names:
                sig = json.loads(z.read("signature.json"))
                report["signed"] = True
                report["signer_key_id"] = sig.get("key_id")
                if pubkey:
                    verify_signature(mbytes, sig, pubkey)
                    report["checks"].append("Ed25519 signature")
                else:
                    report["checks"].append(
                        "signature present (no pubkey given: authenticity "
                        "NOT established)")
            else:
                report["signed"] = False
        report["ok"] = True
    except Refuse as e:
        report["refusal"] = str(e)
    except (zipfile.BadZipFile, KeyError, OSError) as e:
        report["refusal"] = f"unreadable container: {e}"
    return report

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("container")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-entries", type=int, default=MAX_ENTRIES)
    ap.add_argument("--max-extracted-mb", type=int, default=MAX_EXTRACTED // 1024**2)
    ap.add_argument("--pubkey")
    a = ap.parse_args()
    report = verify(a.container, a.max_entries,
                    a.max_extracted_mb * 1024**2, a.pubkey)
    if a.json:
        print(json.dumps(report, indent=2))
    elif report["ok"]:
        print(f"VERIFIED {a.container} format={report['format']} "
              f"mode={report.get('mode')} signed={report['signed']} "
              f"checks: {', '.join(report['checks'])}")
    else:
        print(f"REFUSED {a.container}: {report['refusal']}")
    sys.exit(0 if report["ok"] else 1)

if __name__ == "__main__":
    main()
