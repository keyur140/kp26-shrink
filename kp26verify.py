#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""
kp26verify — independent verifier for .kp26 containers.

Deliberately shares NO code with kp26shrink.py: the layout of the file,
canonical JSON, Merkle root, hash checks and hostile-archive defences are
re-implemented here from docs/CONTAINER_SPEC.md, so a bug in the packer
cannot make the verifier agree incorrectly. It does not use a ZIP library
either: the layout is checked byte by byte, from the end of the file
towards its start (kp26shrink.py walks it from the start).

Usage:
  kp26verify.py archive.kp26 [--json] [--max-extracted-mb N]
                             [--max-entries N] [--pubkey key.pem]

Exit code 0 = verified, 1 = refused (reason printed / in JSON report).
"""
import argparse, binascii, hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path

MAX_ENTRIES = 10_000
MAX_EXTRACTED = 4 * 1024**3
MAX_CONTAINER = 4 * 1024**3     # a container is smaller than this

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

def shown(value):
    """Text from a manifest is data. In the one-line report, anything but a
    short plain word is quoted, so it cannot pose as part of the report or
    carry terminal control codes."""
    text = str(value)
    return text if re.fullmatch(r"[A-Za-z0-9._/+-]{1,64}", text) else repr(value)

EXT_RULE = re.compile(r"[A-Za-z0-9]{1,16}\Z")

def plain_name(name):
    """True if `name` is ONE plain file name: text of 1-255 characters with
    no folder separator, no drive, no '.' or '..' and no control character.
    Written here on its own from docs/CONTAINER_SPEC.md, "Names inside a
    container"."""
    if not isinstance(name, str) or not 0 < len(name) <= 255:
        return False
    if name in (".", "..") or "/" in name or "\\" in name:
        return False
    if name[1:2] == ":":            # a drive, such as C:evil.txt
        return False
    return not any(ord(ch) < 32 or ord(ch) == 127 for ch in name)

def name_checks(m):
    """Names inside a manifest are data from somewhere else. A tool that
    unpacks the container builds file names from them, so they must be
    plain. Returns the list of items (one for a single container)."""
    items = m.get("items") if "bundle" in m["format"] else [m]
    if not isinstance(items, list):
        raise Refuse("bundle manifest has no item list")
    for item in items:
        if not isinstance(item, dict):
            raise Refuse("manifest item is not a JSON object")
        if not plain_name(item.get("original_name")):
            raise Refuse(f"original_name is not a plain file name: "
                         f"{item.get('original_name')!r}")
        ext = item.get("payload_ext")
        if not isinstance(ext, str) or not EXT_RULE.match(ext):
            raise Refuse(f"payload_ext must be 1-16 letters or digits: {ext!r}")
        if "generated_filename" in item and \
                not plain_name(item["generated_filename"]):
            raise Refuse(f"generated_filename is not a plain file name: "
                         f"{item['generated_filename']!r}")
    return items

ENTRY_NAME_RULE = re.compile(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*\Z")

def number(data, at, width):
    return int.from_bytes(data[at:at + width], "little")

def entry_name_of(raw):
    """An entry name as text, or a refusal: plain ASCII letters, digits,
    '.', '_' and '-', in parts joined by '/', no part being '.' or '..'."""
    try:
        name = raw.decode("ascii")
    except UnicodeDecodeError:
        raise Refuse("an entry name has characters outside plain ASCII")
    pieces = name.split("/")
    if name[:1] in ("/", "\\") or "\\" in name or ".." in pieces:
        raise Refuse(f"path traversal entry: {name!r}")
    if not 0 < len(name) <= 255 or not ENTRY_NAME_RULE.match(name) or "." in pieces:
        raise Refuse(f"entry name is not allowed: {name!r}")
    return name

def layout(f, size, max_entries, max_extracted):
    """Check the one layout a container may have (docs/CONTAINER_SPEC.md,
    "Layout") and return {name: (where its bytes start, how many, CRC-32)}
    in file order. The file is read from its END: the 22-byte end record,
    then the list it points to, then every entry the list names. A file is
    refused unless the entries lie one after another from the first byte,
    each stored as it is, the list repeats exactly what each entry says about
    itself, and nothing stands before, between or after these parts. One file
    can then never show two different contents to two readers."""
    if size >= MAX_CONTAINER:
        raise Refuse("the file is 4 GiB or larger; a container is smaller")
    if size < 22:
        raise Refuse("not a .kp26 container")
    f.seek(size - 22)
    end = f.read(22)
    if end[:4] != b"PK\x05\x06":
        f.seek(0)
        if f.read(4) != b"PK\x03\x04":
            raise Refuse("not a .kp26 container")
        raise Refuse("the file does not end with the end record of a container")
    if number(end, 4, 2) or number(end, 6, 2) or number(end, 20, 2):
        raise Refuse("the end record uses a ZIP feature a container does not have")
    count = number(end, 10, 2)
    list_size, list_at = number(end, 12, 4), number(end, 16, 4)
    if number(end, 8, 2) != count or list_at + list_size + 22 != size:
        raise Refuse("the end record does not describe this file")
    if count == 0:
        raise Refuse("not a .kp26 container: it has no entries")
    if count > max_entries:
        raise Refuse(f"too many entries: {count} > {max_entries}")
    # A name has at most 255 bytes, so the list has a largest size. That is
    # asked before the list is read: a file cannot have gigabytes loaded by
    # calling them its list.
    if list_size > count * (46 + 255):
        raise Refuse("the list of entries is longer than its entries can make it")
    f.seek(list_at)
    listing = f.read(list_size)
    entries, records, at, next_entry, total = {}, [], 0, 0, 0
    for _ in range(count):
        rec = listing[at:at + 46]
        if len(rec) != 46 or rec[:4] != b"PK\x01\x02":
            raise Refuse("the list of entries is shorter than the end record says")
        name_len = number(rec, 28, 2)
        raw = listing[at + 46:at + 46 + name_len]
        if len(raw) != name_len:
            raise Refuse("the list of entries is cut short")
        name = entry_name_of(raw)
        packed, full = number(rec, 20, 4), number(rec, 24, 4)
        if number(rec, 10, 2) != 0 or packed != full:
            raise Refuse(f"entry is compressed; entries are stored as they are: {name!r}")
        if number(rec, 8, 2) or number(rec, 30, 2) or number(rec, 32, 2) \
                or number(rec, 34, 2):
            raise Refuse(f"entry uses a ZIP feature a container does not have: {name!r}")
        if (number(rec, 38, 4) >> 16) & 0o170000 == 0o120000:
            raise Refuse(f"symlink entry: {name!r}")
        if name in entries:
            raise Refuse(f"duplicate entry names: {name!r}")
        if number(rec, 42, 4) != next_entry:
            raise Refuse("the entries do not lie one after another from the first byte")
        total += full
        if total > max_extracted:
            raise Refuse(f"extracted size exceeds limit {max_extracted}")
        entries[name] = (next_entry + 30 + name_len, full, number(rec, 16, 4))
        records.append((next_entry, rec[6:30], raw))
        next_entry += 30 + name_len + full
        at += 46 + name_len
    if at != len(listing):
        raise Refuse("the list of entries holds more than the end record counts")
    if next_entry != list_at:
        raise Refuse("something stands between the last entry and the list of entries")
    for where, said, raw in records:
        f.seek(where)
        head = f.read(30 + len(raw))
        # The 24 bytes from "version needed" to "length of the name" come in
        # the same order in front of an entry and in the list.
        if len(head) != 30 + len(raw) or head[:4] != b"PK\x03\x04" \
                or head[4:28] != said or head[28:30] != b"\0\0" or head[30:] != raw:
            raise Refuse("the list of entries says something else about "
                         f"{raw.decode('ascii')!r} than the entry itself")
    return entries

def entry(f, entries, name):
    """The bytes of one entry, checked against the CRC-32 it carries."""
    start, size, crc = entries[name]
    f.seek(start)
    data = f.read(size)
    if len(data) != size or binascii.crc32(data) != crc:
        raise Refuse(f"entry does not match its CRC-32: {name!r}")
    return data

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
        with open(container, "rb") as f:
            entries = layout(f, container.stat().st_size, max_entries, max_extracted)
            names = list(entries)
            report["checks"].append("container layout")
            report["checks"].append("hostile-archive defences")
            if "manifest.json" not in names:
                raise Refuse("no manifest.json")
            mbytes = entry(f, entries, "manifest.json")
            try:
                m = json.loads(mbytes)
            except Exception as e:
                raise Refuse(f"malformed manifest: {e}")
            if not isinstance(m, dict):
                raise Refuse("manifest is not a JSON object")
            if not str(m.get("format", "")).startswith("kp26shrink"):
                raise Refuse(f"unknown format {m.get('format')!r}")
            report["format"] = m["format"]
            report["mode"] = m.get("mode")
            items = name_checks(m)
            report["checks"].append("plain names")
            if "integrity.json" in names:
                integ = json.loads(entry(f, entries, "integrity.json"))
                actual = {n: sha(entry(f, entries, n)) for n in names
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
            for item in items:
                payload_name = item.get("payload") or \
                    f"payload.{item['payload_ext']}"
                if payload_name not in names:
                    raise Refuse(f"missing payload {payload_name}")
                payload = entry(f, entries, payload_name)
                if sha(payload) != item.get("payload_sha256"):
                    raise Refuse(f"payload seal broken: {payload_name}")
                if item.get("kind") == "recipe":
                    # A recipe names the file it regenerates; check it too.
                    try:
                        recipe = json.loads(payload)
                    except Exception:
                        raise Refuse("recipe payload is not JSON")
                    if not isinstance(recipe, dict):
                        raise Refuse("recipe payload is not a JSON object")
                    if "filename" in recipe and \
                            not plain_name(recipe["filename"]):
                        raise Refuse(f"recipe filename is not a plain file "
                                     f"name: {recipe['filename']!r}")
            report["checks"].append("payload seals")
            if "signature.json" in names:
                sig = json.loads(entry(f, entries, "signature.json"))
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
    except (KeyError, OSError) as e:
        report["refusal"] = f"unreadable container: {e}"
    except Exception as e:
        # Anything else a hostile file can provoke (wrong types, broken JSON
        # in integrity.json or signature.json) is a refusal, never a pass.
        report["refusal"] = f"malformed container: {type(e).__name__}: {e}"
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
        print(f"VERIFIED {a.container} format={shown(report['format'])} "
              f"mode={shown(report.get('mode'))} signed={report['signed']} "
              f"checks: {', '.join(report['checks'])}")
    else:
        print(f"REFUSED {a.container}: {report['refusal']}")
    sys.exit(0 if report["ok"] else 1)

if __name__ == "__main__":
    main()
