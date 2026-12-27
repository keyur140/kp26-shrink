#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
# Conducted independently; not an official Brunel University London project.
# SPDX-License-Identifier: AGPL-3.0-only
"""
kp26shrink — a small, common toolkit: pass it a photo, audio, video or any
file; it shrinks it into a sealed .kp26 container; unpack drives it back.

KP26 Method wrapper: the original is SHA-256 sealed before encoding, every
candidate strategy must pass a gate (exact hash match in --exact mode, or a
pre-set quality floor in --small/--tiny), the smallest passing candidate
wins, and the manifest recording all of this is sealed inside the container.

Usage:
  kp26shrink.py pack   <file> [--mode exact|small|tiny] [-o out.kp26]
  kp26shrink.py unpack <file.kp26> [-o output]
  kp26shrink.py info   <file.kp26>
  kp26shrink.py try    <file>          # try every strategy, show the table, keep nothing
"""
import argparse, hashlib, io, json, math, re, shutil, struct, subprocess, sys, tempfile, time, wave, zlib
from pathlib import Path

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff"}
AUDIO_EXT = {".wav", ".flac", ".mp3", ".opus", ".ogg", ".m4a", ".aac"}
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
VERSION = "0.5.6-intelligent"  # multi-objective optimiser, hardware profiles
SEGMENT_TOLERANCE_DB = 6.0  # worst segment may sit this far below the floor
MAX_AV_DRIFT_MS = 150.0
MAX_UNPACKED_BYTES = 4 * 1024**3  # same ceiling as the hostile-archive checks
IMAGE_FORMATS = ("WEBP", "PNG", "JPEG")           # what image payloads may be
AUDIO_DEMUXERS = {"flac": "flac", "opus": "ogg", "ogg": "ogg", "mp3": "mp3",
                  "wav": "wav"}                   # payload type -> ffmpeg demuxer

# ---------------- names that come from a container are untrusted ----------------
_SAFE_EXT = re.compile(r"[A-Za-z0-9]{1,16}\Z")

def safe_file_name(name, what="name"):
    """Return `name` unchanged if it is ONE plain file name, else raise
    ValueError. A manifest or a recipe is data written by someone else, so
    a name inside it may never choose a folder: no separator, no drive, no
    '.' or '..', no control character.
    The rule is written out here exactly as docs/CONTAINER_SPEC.md states it
    ("Names inside a container"). It does not ask pathlib what a name means,
    because pathlib's answer differs between Python versions (a drive prefix
    such as '1:' is one from Python 3.12 on and was not one before)."""
    if not isinstance(name, str) or not name or len(name) > 255:
        raise ValueError(f"{what} must be a plain file name of 1-255 characters")
    if (name in (".", "..") or "/" in name or "\\" in name
            or name[1:2] == ":"         # a drive, such as C:evil.txt
            or any(ord(c) < 32 or ord(c) == 127 for c in name)):
        raise ValueError(f"{what} is not a plain file name: {name!r}")
    return name

def check_manifest_names(m):
    """Refuse a manifest whose names could steer a write. Every item needs a
    plain original_name and a short letters-and-digits payload_ext."""
    if not isinstance(m, dict):
        raise ValueError("manifest is not a JSON object")
    bundle = m.get("format") in ("kp26shrink-bundle/1", "kp26shrink-bundle/2")
    items = m.get("items") if bundle else [m]
    if not isinstance(items, list):
        raise ValueError("bundle manifest has no item list")
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("manifest item is not a JSON object")
        safe_file_name(item.get("original_name"), "original_name")
        ext = item.get("payload_ext")
        if not isinstance(ext, str) or not _SAFE_EXT.match(ext):
            raise ValueError(f"payload_ext must be 1-16 letters or digits: {ext!r}")
        if "generated_filename" in item:
            safe_file_name(item["generated_filename"], "generated_filename")
    return items

def packable_name(path):
    """Refuse, before any work is done, a file whose name the container
    rules do not allow: packing it would make a container that every tool
    then refuses to open."""
    try:
        return safe_file_name(Path(path).name, "file name")
    except ValueError as e:
        sys.exit(f"PACK REFUSED: {e}. Rename the file, then pack it again.")

def shown(value):
    """Text from a manifest is data. In a one-line report, anything but a
    short plain word is quoted, so it cannot pose as part of the report or
    carry terminal control codes."""
    text = str(value)
    return text if re.fullmatch(r"[A-Za-z0-9._/+-]{1,64}", text) else repr(value)

# Strategies that store the original file itself, byte for byte.
BYTE_STRATEGIES = ("stored-raw", "zstd-19", "xz-9", "lzma-9", "bz2-9",
                   "brotli-11", "jxl-jpeg")

def is_byte_strategy(strategy):
    """True when the payload is the original file, stored or losslessly
    compressed as bytes (whatever its kind). The app writes 'gzip (browser)',
    this tool 'gzip-9': both are plain gzip."""
    return isinstance(strategy, str) and (
        strategy in BYTE_STRATEGIES or strategy.startswith("gzip"))

def default_out_name(m):
    """File name used when the caller gives none: '<stem>_back<type>'. It is
    built from the checked, plain original_name, so the output always lands
    in the folder the caller chose and never replaces a file that does not
    end in '_back'."""
    name = Path(safe_file_name(m["original_name"], "original_name"))
    kind = m.get("kind")
    if is_byte_strategy(m.get("strategy")):
        ext = name.suffix               # the original file itself comes back
    else:
        ext = (".png" if kind == "image" else ".wav" if kind == "audio"
               else f".{m['payload_ext']}" if kind == "video" else name.suffix)
    return name.stem + "_back" + ext

def canonical_json(obj):
    """Canonical manifest bytes: same content -> same bytes -> same hash."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()

def merkle_root(entry_hashes):
    """Merkle root over {name: sha256hex}; leaf = sha256(name + NUL + hash)."""
    level = [hashlib.sha256(f"{name}\0{h}".encode()).digest()
             for name, h in sorted(entry_hashes.items())]
    if not level:
        return sha_bytes(b"")
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [hashlib.sha256(level[i] + level[i + 1]).digest()
                 for i in range(0, len(level), 2)]
    return level[0].hex()

# ---------------- the one layout of a container ----------------
# A .kp26 file is a ZIP archive, and a ZIP archive can be read from its front
# (entry after entry) or from its back (the list at the end). A file can be
# built so that the two ways find different entries, each set correctly
# sealed: one file, two contents, depending on the program that opens it.
# A container therefore has ONE layout (docs/CONTAINER_SPEC.md, "Layout"),
# and it is checked here before anything else in the file is believed:
#
#   entry, entry, ...   from the first byte, each stored as it is
#   the list            exactly those entries, in the same order
#   the end record      22 bytes, and the file ends with it
#
# Nothing stands before, between or after these parts, no entry is
# compressed, and no field of the ZIP format that could say otherwise is used.
MAX_ENTRIES = 10_000
MAX_CONTAINER_BYTES = 4 * 1024**3 - 1       # every size and place fits 32 bits
_ZIP_LOCAL = struct.Struct("<4s5H3I2H")     # 30 bytes in front of each entry
_ZIP_LISTED = struct.Struct("<4s6H3I5H2I")  # 46 bytes for each entry in the list
_ZIP_END = struct.Struct("<4s4H2IH")        # the 22 bytes that end the file
_ZIP_DATE = (0, 0x21)                       # no time is recorded: 1 January 1980
_ENTRY_NAME = re.compile(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*\Z")

class LayoutError(ValueError):
    """The file does not have the layout a container has."""

class NotAContainer(LayoutError):
    """The file does not even begin the way a container begins."""

def entry_name(raw):
    """The name of an entry, checked: plain ASCII letters, digits, '.', '_'
    and '-', in parts joined by '/', and no part that is '.' or '..'."""
    try:
        name = raw.decode("ascii")
    except UnicodeDecodeError:
        raise LayoutError("an entry name has characters outside plain ASCII")
    parts = name.split("/")
    if name.startswith("/") or "\\" in name or ".." in parts:
        raise LayoutError(f"path traversal entry {name!r}")
    if not 0 < len(name) <= 255 or not _ENTRY_NAME.match(name) or "." in parts:
        raise LayoutError(f"entry name {name!r} is not allowed")
    return name

def container_index(path):
    """Check the layout of the file at `path`, walking it from its first
    byte. Returns its entries in file order as (name, data_start, size,
    crc32) and raises LayoutError as soon as anything is out of place."""
    total = Path(path).stat().st_size
    if total > MAX_CONTAINER_BYTES:
        raise LayoutError("the file is 4 GiB or larger; a container is smaller")
    entries, seen, at = [], set(), 0
    with open(path, "rb") as f:
        def take(n, what):
            data = f.read(n)
            if len(data) != n:
                raise LayoutError(f"the file ends inside {what}")
            return data
        while True:
            f.seek(at)
            head = f.read(30)
            if head[:4] != b"PK\x03\x04":
                break
            if len(head) != 30:
                raise LayoutError("the file ends inside an entry header")
            (_, need, flags, method, time_, date, crc, packed, size, name_len,
             extra_len) = _ZIP_LOCAL.unpack(head)
            if len(entries) >= MAX_ENTRIES:
                raise LayoutError("too many entries")
            name = entry_name(take(name_len, "an entry name"))
            if method != 0 or packed != size:
                raise LayoutError(f"entry {name!r} is compressed; entries are stored as they are")
            if flags != 0 or extra_len != 0:
                raise LayoutError(f"entry {name!r} uses a ZIP feature a container does not have")
            if name in seen:
                raise LayoutError(f"duplicate entry names: {name!r} is there twice")
            seen.add(name)
            start = at + 30 + name_len
            if start + size > total:
                raise LayoutError(f"the file ends inside entry {name!r}")
            entries.append((name, start, size, crc, at, (need, time_, date)))
            at = start + size
        if not entries:
            raise NotAContainer("this file is not a .kp26 container")
        listed_at = at
        for name, start, size, crc, header_at, (need, time_, date) in entries:
            f.seek(at)
            rec = f.read(46)
            if len(rec) != 46 or rec[:4] != b"PK\x01\x02":
                raise LayoutError("the list of entries does not follow the last entry, "
                                  "or is shorter than the entries themselves")
            (_, _made, l_need, l_flags, l_method, l_time, l_date, l_crc, l_packed,
             l_size, l_name_len, l_extra, l_comment, l_disk, _internal, external,
             l_at) = _ZIP_LISTED.unpack(rec)
            l_name = take(l_name_len, "the list of entries")
            if (l_name != name.encode("ascii") or l_flags != 0 or l_method != 0
                    or (l_need, l_time, l_date) != (need, time_, date)
                    or l_crc != crc or l_packed != size or l_size != size
                    or l_extra != 0 or l_comment != 0 or l_disk != 0
                    or l_at != header_at):
                raise LayoutError(f"the list of entries says something else about {name!r} "
                                  "than the entry itself")
            if ((external >> 16) & 0o170000) == 0o120000:
                raise LayoutError(f"symlink entry {name!r}")
            at += 46 + l_name_len
        # Exactly 22 bytes may be left. That is asked before they are read:
        # whatever a file carries after its list is never loaded.
        f.seek(at)
        end = f.read(22) if total - at == 22 else b""
        if len(end) != 22 or end[:4] != b"PK\x05\x06":
            raise LayoutError("the end record does not follow the list of entries, "
                              "or something follows it")
        (_, disk, list_disk, here, count, list_size, list_at,
         comment) = _ZIP_END.unpack(end)
        if ((disk, list_disk, comment) != (0, 0, 0) or here != len(entries)
                or count != len(entries) or list_size != at - listed_at
                or list_at != listed_at):
            raise LayoutError("the end record does not describe this file")
    return [e[:4] for e in entries]

class Container:
    """A container whose layout has been checked. `names` are its entries in
    file order; read(name) returns the bytes of one, checked against the
    CRC-32 its header carries."""
    def __init__(self, path):
        self.path = Path(path)
        self._index = {e[0]: e for e in container_index(self.path)}
        self.names = list(self._index)

    def read(self, name):
        if name not in self._index:
            raise LayoutError(f"no entry {name!r} in this file")
        _, start, size, crc = self._index[name]
        with open(self.path, "rb") as f:
            f.seek(start)
            data = f.read(size)
        if len(data) != size or zlib.crc32(data) != crc:
            raise LayoutError(f"entry {name!r} does not match its CRC-32")
        return data

def write_layout(out_path, entries):
    """Write `entries` ({name: bytes}, in this order) as a container: each
    stored as it is from the first byte on, then the list, then the end
    record. Raises LayoutError, before anything is written, for a name or a
    size a container cannot have."""
    names = [(name.encode("ascii", "replace"), bytes(data)) for name, data in entries.items()]
    total = 22
    for raw, data in names:
        entry_name(raw)
        total += 30 + 46 + 2 * len(raw) + len(data)
    if len(names) > MAX_ENTRIES:
        raise LayoutError("too many entries")
    if total > MAX_CONTAINER_BYTES:
        raise LayoutError("a container is smaller than 4 GiB; this one would be larger")
    listed, at = [], 0
    with open(out_path, "wb") as f:
        for raw, data in names:
            crc = zlib.crc32(data)
            f.write(_ZIP_LOCAL.pack(b"PK\x03\x04", 20, 0, 0, *_ZIP_DATE, crc,
                                    len(data), len(data), len(raw), 0))
            f.write(raw)
            f.write(data)
            listed.append(_ZIP_LISTED.pack(b"PK\x01\x02", 20, 20, 0, 0, *_ZIP_DATE,
                                           crc, len(data), len(data), len(raw),
                                           0, 0, 0, 0, 0, at) + raw)
            at += 30 + len(raw) + len(data)
        the_list = b"".join(listed)
        f.write(the_list)
        f.write(_ZIP_END.pack(b"PK\x05\x06", 0, 0, len(names), len(names),
                              len(the_list), at, 0))

def write_container(out_path, manifest, payloads):
    """v2 container: canonical manifest.json + payloads + integrity.json
    holding the manifest hash and a Merkle root over every entry."""
    manifest = dict(manifest)
    check_manifest_names(manifest)      # never write what unpack would refuse
    manifest["tool_version"] = VERSION
    mbytes = canonical_json(manifest)
    hashes = {"manifest.json": sha_bytes(mbytes)}
    hashes.update({name: sha_bytes(data) for name, data in payloads.items()})
    integrity = {"format": "kp26shrink-integrity/1",
                 "manifest_sha256": hashes["manifest.json"],
                 "entry_hashes": hashes,
                 "merkle_root": merkle_root(hashes)}
    write_layout(out_path, {"manifest.json": mbytes, **payloads,
                            "integrity.json": canonical_json(integrity)})
    return manifest

def verify_container(container):
    """Check the layout of the file, then integrity.json (if present), the
    manifest hash, the Merkle root and every payload hash named in the
    manifest. Returns a report dict; raises ValueError on any mismatch.
    v1 containers (no integrity.json) are verified by payload hash only and
    reported as such.
    Entries are stored and the file is smaller than 4 GiB, so nothing can
    grow while it is read: the layout check is the guard against archives
    built to exhaust memory or disk."""
    c = Container(container)
    names = c.names
    if "manifest.json" not in names:
        raise ValueError("no manifest.json in this file")
    mbytes = c.read("manifest.json")
    m = json.loads(mbytes)
    check_manifest_names(m)
    report = {"format": m.get("format"), "entries": names,
              "integrity_file": "integrity.json" in names, "ok": False}
    if report["integrity_file"]:
        integ = json.loads(c.read("integrity.json"))
        actual = {n: sha_bytes(c.read(n)) for n in names
                  if n not in ("integrity.json", "signature.json")}
        if actual != integ["entry_hashes"]:
            raise ValueError(f"entry hashes mismatch: {actual} != "
                             f"{integ['entry_hashes']}")
        if sha_bytes(mbytes) != integ["manifest_sha256"]:
            raise ValueError("manifest hash mismatch")
        if merkle_root(actual) != integ["merkle_root"]:
            raise ValueError("Merkle root mismatch")
        if mbytes != canonical_json(m):
            raise ValueError("manifest is not canonical JSON")
        report["merkle_root"] = integ["merkle_root"]
    items = m["items"] if m.get("format") == "kp26shrink-bundle/2" or \
        m.get("format") == "kp26shrink-bundle/1" else [m]
    for item in items:
        payload_name = item.get("payload") or f"payload.{item['payload_ext']}"
        if not isinstance(payload_name, str) or payload_name not in names:
            raise ValueError(f"missing payload entry {payload_name!r}")
        payload = c.read(payload_name)
        if sha_bytes(payload) != item["payload_sha256"]:
            raise ValueError(f"payload seal broken for {payload_name}")
        if item.get("kind") == "recipe":
            # A recipe names the file it regenerates: that name is data too.
            try:
                recipe = json.loads(payload)
            except ValueError:
                raise ValueError("recipe payload is not JSON")
            if not isinstance(recipe, dict):
                raise ValueError("recipe payload is not a JSON object")
            if "filename" in recipe:
                safe_file_name(recipe["filename"], "recipe filename")
    report["ok"] = True
    return report


def sha_bytes(b): return hashlib.sha256(b).hexdigest()
def sha_file(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(cmd): subprocess.run(cmd, check=True, capture_output=True)
def psnr(a, b):
    import numpy as np
    a, b = a.astype(np.float64), b.astype(np.float64)
    mse = float(np.mean((a - b) ** 2))
    return float("inf") if mse == 0 else 10 * math.log10(255 ** 2 / mse)
def kind_of(p):
    e = Path(p).suffix.lower()
    return ("image" if e in IMAGE_EXT else "audio" if e in AUDIO_EXT
            else "video" if e in VIDEO_EXT else "file")

# ---------------- Ed25519 signing (authenticity, not just integrity) ----------------
def keygen(key_path, pub_path):
    run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(key_path)])
    run(["openssl", "pkey", "-in", str(key_path), "-pubout", "-out", str(pub_path)])
    return key_id(pub_path)

def key_id(pub_path):
    return sha_bytes(Path(pub_path).read_bytes())[:16]

def sign_container(container, key_path, pub_path=None):
    """Add signature.json: Ed25519 over the canonical manifest bytes.
    Integrity (hash/Merkle) proves contents match the manifest; the
    signature proves who committed to that manifest."""
    # A signature says "I stand behind this manifest". It is only given to a
    # container whose seal holds: otherwise a signature would end up on a
    # manifest that does not describe the payload beside it.
    try:
        verify_container(container)
    except LayoutError:
        raise
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        sys.exit(f"SIGN REFUSED: the seal of this container does not hold ({e}).")
    c = Container(container)
    entries = {n: c.read(n) for n in c.names}
    with tempfile.TemporaryDirectory() as td:
        msg = Path(td) / "manifest.bin"; msg.write_bytes(entries["manifest.json"])
        sig = Path(td) / "sig.bin"
        run(["openssl", "pkeyutl", "-sign", "-inkey", str(key_path),
             "-rawin", "-in", str(msg), "-out", str(sig)])
        signature = {"algorithm": "Ed25519", "signed": "manifest.json",
                     "signature_hex": sig.read_bytes().hex(),
                     "key_id": key_id(pub_path) if pub_path else None,
                     "tool_version": VERSION}
    entries["signature.json"] = canonical_json(signature)
    tmp_out = str(container) + ".tmp"
    write_layout(tmp_out, entries)
    Path(tmp_out).replace(container)
    return signature

def preservation_contract(mode, best=None):
    levels = {
        "exact": ("Level 1 — EXACT", "bit-identical reconstruction; "
                  "original SHA-256 must match; failure = refusal"),
        "small": ("Level 2 — PERCEPTUAL", "declared transformation; "
                  "30 dB average + 24 dB worst-segment floors; A/V drift "
                  "<=150 ms; hashes of original and payload recorded"),
        "tiny": ("Level 2 — PERCEPTUAL", "declared transformation; "
                 "24 dB average + 18 dB worst-segment floors"),
        "regenerative": ("Level 3 — REGENERATIVE", "deterministic recipe; "
                         "regenerated output must hash-match; R1 same-"
                         "environment reproducibility class"),
    }
    level, guarantee = levels.get(mode, (mode, ""))
    return {"level": level, "guarantee": guarantee,
            "semantic_level_4": "experimental, not claimed by this tool"}

def environment_record():
    import platform
    return {"python": platform.python_version(),
            "platform": platform.platform(),
            "tool_version": VERSION}

# ---------------- lifecycle inspection (digital twin for a container) ----------------
CODEC_LONGEVITY = {
    "hevc": "widely supported; patent-encumbered",
    "av1": "open, growing support",
    "h264": "universal support",
    "webp": "wide browser support",
    "opus": "open, wide support",
    "flac": "open, archival-grade",
    "zstd": "open, fast, wide adoption",
    "brotli": "open, web-standard",
    "xz": "open, long-lived",
    "stored-raw": "no codec risk",
    "recipe": "depends on generator version recorded in manifest",
}
def inspect_container(container):
    """Preservation digital twin + lifecycle report for one .kp26 file."""
    report = verify_container(container)
    c = Container(container)
    m = json.loads(c.read("manifest.json"))
    names = c.names
    strategy = m.get("strategy", "bundle")
    codec = next((v for k, v in CODEC_LONGEVITY.items()
                  if strategy.startswith(k)), "unknown codec")
    return {
        "object": str(container), "format": m.get("format"),
        "mode": m.get("mode"), "contract": m.get("contract"),
        "original_bytes": m.get("original_bytes"),
        "payload_bytes": m.get("payload_bytes"),
        "shrink_ratio": m.get("shrink_ratio"),
        "strategy": strategy, "codec_longevity": codec,
        "integrity": "verified" if report["ok"] else "DAMAGED",
        "signed": "signature.json" in names,
        "authenticity": ("signed; verify with kp26verify --pubkey"
                         if "signature.json" in names else
                         "unsigned: integrity only, authorship not proven"),
        "reconstruction": "available" if report["ok"] else "refused",
        "migration_recommended": codec == "unknown codec",
        "tool_version": m.get("tool_version"),
        "state": ["fingerprint recorded", "transformation recorded",
                  "integrity checked", "contract level declared",
                  "lifecycle inspected"],
    }

def semantic_invariants(path):
    """Level-4 experimental: declared properties of structured data.
    Never claims exact preservation; invariants are checked, not assumed."""
    data = Path(path).read_bytes()
    text = data.decode("utf-8", "ignore")
    inv = {"bytes": len(data), "sha256": sha_bytes(data)}
    try:
        obj = json.loads(text)
        inv["type"] = "json"
        inv["records"] = len(obj) if isinstance(obj, list) else None
        if isinstance(obj, list) and obj and isinstance(obj[0], dict):
            inv["keys"] = sorted(obj[0].keys())
    except Exception:
        lines = [l for l in text.splitlines() if l.strip()]
        if lines and "," in lines[0]:
            inv["type"] = "csv-like"
            inv["rows"] = len(lines)
            inv["columns"] = lines[0].count(",") + 1
            inv["header"] = lines[0].split(",")
        else:
            inv["type"] = "text/other"
            inv["lines"] = len(lines)
    return inv

# ---------------- universal content sniffing & analysis ----------------
def sniff_kind(path):
    """Decide kind by content, not filename. A photo renamed .bin is a photo."""
    with open(path, "rb") as f:
        data = f.read(64)
    if data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff" \
            or data[:4] == b"RIFF" and data[8:12] == b"WEBP" \
            or data[:6] in (b"GIF87a", b"GIF89a") or data[:2] == b"BM":
        return "image"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE" or data[:4] == b"fLaC" \
            or data[:3] == b"ID3" or data[:4] == b"OggS":
        return sound_or_video(path, "audio")
    if data[4:8] in (b"ftyp", b"moov", b"mdat") or data[:4] == b"\x1aE\xdf\xa3" \
            or data[:4] == b"RIFF" and data[8:12] == b"AVI ":
        return sound_or_video(path, "video")
    # Known extension next (ffprobe happily calls plain text "video").
    by_ext = kind_of(path)
    if by_ext != "file":
        return by_ext if by_ext == "image" else sound_or_video(path, by_ext)
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name", "-of", "csv=p=0",
                        str(path)], capture_output=True, text=True)
    rows = [line.split(",") for line in r.stdout.splitlines() if line]
    real = [r for r in rows if len(r) > 1 and r[1] not in
            ("ansi", "text", "bin_data", "unknown")]
    types = {r[0] for r in real}
    if "video" in types:
        return "video"
    if "audio" in types:
        return "audio"
    return "file"

def sound_or_video(path, guess):
    """Ogg, MP4, Matroska and other wrappers hold a film or only its sound,
    and neither the first bytes nor the file name says which. So the streams
    decide: a file with moving pictures is a video, a file with sound and no
    pictures is a sound. (Up to 0.5.2 an Ogg film counted as sound, and
    small mode stored its sound track alone.) A cover picture is not a film,
    and what ffprobe makes of plain text is not a stream."""
    real = [st for st in probe_streams(path) if st.get("codec_name") not in
            ("ansi", "text", "bin_data", "unknown", None)]
    if any(st.get("codec_type") == "video"
           and not (st.get("disposition") or {}).get("attached_pic") for st in real):
        return "video"
    if any(st.get("codec_type") == "audio" for st in real):
        return "audio"
    return guess

def content_analysis(path, kind):
    """Cheap, honest descriptors that order candidates and land in the
    manifest. Estimates guide; the gate decides."""
    data = Path(path).read_bytes()
    sample = data[:262144]
    counts = [0] * 256
    for b in sample:
        counts[b] += 1
    n = len(sample) or 1
    entropy = -sum((c / n) * math.log2(c / n) for c in counts if c)
    info = {"bytes": len(data), "sample_entropy_bits_per_byte": round(entropy, 3),
            "complexity": "low" if entropy < 4 else "medium" if entropy < 7 else "high"}
    if kind == "image":
        try:
            from PIL import Image
            import numpy as np
            with Image.open(path) as im:
                info["width"], info["height"] = im.size
                arr = np.asarray(im.convert("L"), dtype=np.float64)
            info["edge_energy"] = round(float(np.mean(np.abs(np.diff(arr, axis=1)))
                                              + np.mean(np.abs(np.diff(arr, axis=0)))), 3)
            info["texture"] = "smooth" if info["edge_energy"] < 2 else \
                "moderate" if info["edge_energy"] < 10 else "detailed"
        except Exception:
            pass
    if kind == "file":
        text = sample.decode("utf-8", "ignore")
        if text.strip().startswith(("{", "[")):
            try:
                obj = json.loads(Path(path).read_text())
                info["structure"] = "json"
                info["top_level"] = type(obj).__name__
                info["records"] = len(obj) if isinstance(obj, list) else None
            except Exception:
                pass
        elif "," in text[:2000] and "\n" in text[:2000]:
            lines = text.splitlines()
            info["structure"] = "csv-like"
            info["columns"] = lines[0].count(",") + 1 if lines else 0
            info["sample_rows"] = len(lines)
        elif text:
            words = text.split()
            info["structure"] = "text"
            info["word_repetition"] = round(
                1 - len(set(words)) / max(1, len(words)), 3)
    if kind in ("video", "audio"):
        info.update({k: v for k, v in _stream_durations(path).items()})
    info["guidance"] = {
        "low": "structured/repetitive: exact and recipe strategies promising",
        "medium": "mixed content: perceptual candidates likely to win",
        "high": "high-entropy/already compressed: expect modest shrink",
    }[info["complexity"]]
    return info

# ---------------- regenerative mode: recipe + seed -> exact output ----------------
def generate_from_recipe(recipe):
    """Deterministic generators only. Returns (filename, bytes).
    The recipe is the storage; regeneration must hash-match or refuse.
    The file name a recipe carries is checked to be one plain file name."""
    if not isinstance(recipe, dict):
        raise ValueError("recipe must be a JSON object")
    if "filename" in recipe:
        safe_file_name(recipe["filename"], "recipe filename")
    kind = recipe["generator"]
    # Hostile-recipe resource caps: a recipe must never allocate unboundedly.
    for field, cap in (("repeats", 1_000_000), ("count", 5_000_000),
                       ("width", 16384), ("height", 16384), ("seconds", 3600)):
        if field in recipe and float(recipe[field]) > cap:
            raise ValueError(f"recipe {field}={recipe[field]} exceeds cap {cap}")
    if len(str(recipe.get("text", ""))) > 1_000_000:
        raise ValueError("recipe text too large")
    if kind == "text-repeat":
        return recipe.get("filename", "generated.txt"), \
            (recipe["text"] * int(recipe["repeats"])).encode()
    if kind == "json-records":
        import random
        rng = random.Random(int(recipe["seed"]))
        rows = [{"id": i, "value": round(rng.random(), 6),
                 "group": rng.choice(["a", "b", "c"])}
                for i in range(int(recipe["count"]))]
        return recipe.get("filename", "records.json"), canonical_json(rows)
    if kind == "csv-series":
        import random
        rng = random.Random(int(recipe["seed"]))
        lines = ["t,value"] + [f"{i},{rng.random():.6f}"
                               for i in range(int(recipe["count"]))]
        return recipe.get("filename", "series.csv"), ("\n".join(lines) + "\n").encode()
    if kind == "gradient-image":
        from PIL import Image
        import numpy as np
        w, h = int(recipe["width"]), int(recipe["height"])
        x = np.linspace(0, 255, w)[None, :].repeat(h, 0)
        y = np.linspace(0, 255, h)[:, None].repeat(w, 1)
        img = np.stack([x, y, 255 - x], -1).astype(np.uint8)
        buf = io.BytesIO(); Image.fromarray(img).save(buf, format="PNG")
        return recipe.get("filename", "gradient.png"), buf.getvalue()
    if kind == "sine-audio":
        import numpy as np
        sr = int(recipe.get("sample_rate", 22050))
        t = np.arange(int(sr * float(recipe["seconds"]))) / sr
        samples = (np.sin(2 * math.pi * float(recipe["frequency"]) * t)
                   * 12000).astype(np.int16)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes(samples.tobytes())
        return recipe.get("filename", "tone.wav"), buf.getvalue()
    raise ValueError(f"unknown generator: {kind}")

def pack_recipe(src, out_path):
    src = Path(src); packable_name(src)
    recipe = json.loads(src.read_text())
    filename, generated = generate_from_recipe(recipe)
    payload = canonical_json(recipe)
    manifest = {
        "format": "kp26shrink/2", "original_name": src.name, "kind": "recipe",
        "mode": "regenerative", "profile": "smallest",
        "original_bytes": len(generated), "original_sha256": sha_bytes(generated),
        "canonical_sha256": sha_bytes(generated),
        "strategy": f"recipe:{recipe['generator']}", "payload_ext": "json",
        "payload_bytes": len(payload), "payload_sha256": sha_bytes(payload),
        "exact_reconstruction": True, "quality_db": None,
        "segment_min_db": None, "encode_seconds": 0.0, "checks": {},
        "generated_filename": filename,
        "contract": preservation_contract("regenerative"),
        "reproducibility": {"class": "R1", "environment": environment_record(),
                            "generator": recipe["generator"],
                            "seed": recipe.get("seed")},
        "shrink_ratio": shrink_ratio(len(generated), len(payload)),
        "decision": (f"regenerative: {len(payload)}-byte recipe regenerates "
                     f"{len(generated):,} bytes; output SHA-256 gate on unpack."),
        "all_candidates": [],
    }
    return write_container(out_path, manifest, {"payload.json": payload})

# ---------------- candidate strategies: each returns dicts ----------------
# ---------------- pictures, sound and video in small and tiny mode ----------------
# A picture, a sound or a video that is encoded again is no longer the file
# it was. Three things are therefore written down for every such candidate:
#   canonical_exact  True when the pixels or samples are exactly those of the
#                    original (a lossless encoding). The FILE is still a new one.
#   canonical_form   what "the pixels or samples of the original" means here:
#                    the form in which they are compared and given back.
#   reductions       in plain words, everything of the original that the new
#                    file does not carry.
# A candidate of the fixed set that cannot hold what a file has (sound with
# more than two channels in MP3, transparency in JPEG, an animation in a still
# picture) is not left out: it is recorded as "not tried" with the reason, or
# it fails the gate on a check that names what it lost.
PICTURE_MODES = ("1", "L", "LA", "P", "PA", "RGB", "RGBA")  # 8 bits a channel at most
SAMPLES_16_BIT = ("u8", "u8p", "s16", "s16p")
HDR_TRANSFERS = ("smpte2084", "arib-std-b67")

def not_tried(name, ext, reason):
    """A candidate of the fixed set that cannot be offered for this file. It
    is recorded with its reason like every failed candidate; it holds no
    data and can never be chosen."""
    return dict(strategy=name, ext=ext, data=b"", exact=False,
                canonical_exact=False, quality_db=None, segment_min_db=None,
                encode_seconds=None, checks={"not_tried": reason},
                reductions=[], canonical_sha=None, canonical_form=None)

def probe_streams(path, demuxer=None):
    """What ffprobe says about each stream of a media file ([] if it cannot
    read the file). Asked for as JSON: the short text forms change shape as
    soon as a stream carries side data such as a rotation. `demuxer` fixes
    the file type instead of letting the content choose it."""
    r = subprocess.run(["ffprobe", "-v", "error"] + (["-f", demuxer] if demuxer else [])
                       + ["-show_streams", "-of", "json", str(path)],
                       capture_output=True, text=True)
    try:
        streams = json.loads(r.stdout).get("streams", [])
    except ValueError:
        return []
    return [st for st in streams if isinstance(st, dict)]

def picture_quality(orig, recon):
    """(average dB, worst-part dB) between two pictures of the same shape,
    RGB or RGBA. The worst part is the worst of 16 tiles, so that an average
    cannot hide local damage. With transparency, colour is compared the way
    it is seen (each pixel weighted by how solid it is) and the transparency
    itself is compared as well; the lower of the two numbers counts."""
    import numpy as np
    if orig.shape[2] == 4:
        a_o = orig[..., 3:].astype(np.float64)
        a_r = recon[..., 3:].astype(np.float64)
        planes = [(orig[..., :3] * a_o / 255.0, recon[..., :3] * a_r / 255.0),
                  (a_o, a_r)]
    else:
        planes = [(orig, recon)]
    h, w = orig.shape[:2]
    sy, sx = max(1, h // 4), max(1, w // 4)
    tiles = [min(psnr(a[y:y + sy, x:x + sx], b[y:y + sy, x:x + sx]) for a, b in planes)
             for y in range(0, h, sy) for x in range(0, w, sx)]
    finite = [t for t in tiles if t != float("inf")]
    # Two pictures can differ only in the colour under fully transparent
    # pixels. Nothing that is seen differs then; that is written as 99 dB
    # (the app writes the same number for "no difference").
    return (round(min(99.0, min(psnr(a, b) for a, b in planes)), 2),
            round(min(finite), 2) if finite else None)

def image_candidates(src, mode, tmp):
    from PIL import Image, ImageOps
    import numpy as np
    names = [("webp-lossless", "WEBP", dict(lossless=True), "webp"),
             ("png", "PNG", {}, "png")]
    if mode in ("small", "tiny"):
        q = 80 if mode == "small" else 55
        names += [(f"webp-q{q}", "WEBP", dict(quality=q), "webp"),
                  (f"jpeg-q{q+5}", "JPEG", dict(quality=q + 5), "jpg")]
    try:
        with Image.open(src) as opened:
            frames = getattr(opened, "n_frames", 1)
            reason = (f"the picture has {frames} frames (an animation or several pages); "
                      "a still picture would keep only the first" if frames > 1 else
                      f"the picture is stored in mode {opened.mode}; these encodings hold "
                      "8 bits a channel in RGB" if opened.mode not in PICTURE_MODES else None)
            if reason:
                return [not_tried(name, ext, reason) for name, _, _, ext in names]
            reductions = ["tags such as camera data, date and place are not carried, nor is anything "
                          "else inside the file, such as the film of a motion photo"]
            if opened.getexif().get(0x0112, 1) not in (1, None):
                reductions.append("the picture is stored turned the way it is shown "
                                  "(its orientation tag is applied to the pixels)")
            # The picture as it is meant to be seen: turned as its orientation
            # tag says, with its transparency, and with its colour profile kept.
            icc = opened.info.get("icc_profile")
            im = ImageOps.exif_transpose(opened)
            alpha = im.mode in ("LA", "PA", "RGBA") or "transparency" in im.info
            if alpha:
                im = im.convert("RGBA")
                if int(np.asarray(im)[..., 3].min()) == 255:
                    alpha = False       # nothing in this picture is transparent
            im = im.convert("RGBA" if alpha else "RGB")
    except (OSError, ValueError, SyntaxError, EOFError, IndexError, struct.error,
            Image.DecompressionBombError) as e:
        # A file with the name of a picture that is none, a picture cut short,
        # or one too large for the picture library. It is not encoded again;
        # the file itself is still kept by the plain candidates.
        reason = ("the picture is too large for the picture library to open"
                  if isinstance(e, Image.DecompressionBombError) else
                  "the file cannot be read as a picture")
        return [not_tried(name, ext, reason) for name, _, _, ext in names]
    orig = np.asarray(im)
    form = {"kind": "pixels", "mode": im.mode, "width": im.width,
            "height": im.height, "bits": 8}
    canonical = sha_bytes(orig.tobytes())
    out = []
    for name, fmt, kw, ext in names:
        if alpha and fmt == "JPEG":
            out.append(not_tried(name, ext, "JPEG cannot hold transparency"))
            continue
        kw = dict(kw)
        if icc:
            kw["icc_profile"] = icc
        if alpha and kw.get("lossless"):
            kw["exact"] = True      # keep the colour under fully transparent pixels too
        t0 = time.monotonic()
        buf = io.BytesIO(); im.save(buf, format=fmt, **kw); data = buf.getvalue()
        seconds = round(time.monotonic() - t0, 3)
        with Image.open(io.BytesIO(data)) as back:
            recon = np.asarray(back.convert(im.mode))
        same = bool(np.array_equal(recon, orig))
        quality, seg = (None, None) if same else picture_quality(orig, recon)
        out.append(dict(strategy=name, ext=ext, data=data,
                        exact=False,     # a re-encoded picture is never the same file
                        canonical_exact=same, quality_db=quality,
                        segment_min_db=seg, encode_seconds=seconds, checks={},
                        reductions=list(reductions), canonical_sha=canonical,
                        canonical_form=form))
    return out

def sound_samples(path, rate, channels, demuxer=None):
    """Decode the first sound stream of a file to 16-bit samples at `rate`
    with `channels` channels. Returns an array of shape (frames, channels)."""
    import numpy as np
    cmd = ["ffmpeg", "-v", "error"] + (["-f", demuxer] if demuxer else []) + [
        "-i", str(path), "-map", "0:a:0", "-f", "s16le", "-c:a", "pcm_s16le",
        "-ar", str(rate), "-ac", str(channels), "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    flat = np.frombuffer(raw, dtype="<i2")
    return flat[:len(flat) - len(flat) % channels].reshape(-1, channels)

def ratio_db(signal, noise):
    """10 x log10(signal / noise) for two mean powers, held between -99 and
    99 so that it can always be written down: silence that came back as
    sound is -99, and no difference at all is 99."""
    if noise <= 0:
        return 99.0
    if signal <= 0:
        return -99.0
    # the two logarithms apart: their quotient could leave the range of a float
    return max(-99.0, min(99.0, 10 * (math.log10(signal) - math.log10(noise))))

def encoder_missing(error):
    """True when ffmpeg failed because it was built without an encoder of the
    fixed candidate set. That is a missing program, and it is an error."""
    said = error.stderr.decode("utf-8", "replace") if isinstance(error.stderr, bytes) \
        else str(error.stderr or "")
    return "Unknown encoder" in said or "Encoder not found" in said

def audio_candidates(src, mode, tmp):
    import numpy as np
    # ffmpeg reserves 8,192 empty bytes in every FLAC file for tags that may
    # be added later. A payload is never edited, so none are reserved.
    specs = [("flac-lossless", "flac", ["-metadata_header_padding", "0"], "flac")]
    if mode in ("small", "tiny"):
        opus, mp3, part = (48, 64, 0.45) if mode == "small" else (16, 64, 0.32)
        # A sound of few bits gets fewer still, by this fixed rule. The name
        # of the way says how many thousand bits a second it was given.
        seconds = _stream_durations(src).get("audio")
        own = int(src.stat().st_size * 8 / seconds / 1000) if seconds else 0
        if own:
            most = max(12, int(own * part))
            opus, mp3 = min(opus, most), min(mp3, max(16, most))
        specs += [(f"opus-{opus}k", "libopus", ["-b:a", f"{opus}k"], "opus"),
                  (f"mp3-{mp3}k", "libmp3lame", ["-b:a", f"{mp3}k"], "mp3")]
    everything = probe_streams(src)
    sounds = [st for st in everything if st.get("codec_type") == "audio"]
    try:
        channels, sr = int(sounds[0]["channels"]), int(sounds[0]["sample_rate"])
    except (IndexError, KeyError, TypeError, ValueError):
        channels = sr = 0
    if not (1 <= channels <= 64 and 1 <= sr <= 768000):
        reason = "no sound stream that ffmpeg can describe was found in the file"
        return [not_tried(name, ext, reason) for name, _, _, ext in specs]
    # A re-encode keeps one sound stream. A file that holds more is not
    # encoded again: no quality number would show the stream that is gone.
    subtitles = [st for st in everything if st.get("codec_type") == "subtitle"]
    reason = (f"the file holds {len(sounds)} sound streams; a re-encode would "
              "keep only one" if len(sounds) > 1 else
              f"the file holds {len(subtitles)} subtitle stream(s); a re-encode "
              "would drop them" if subtitles else None)
    if reason:
        return [not_tried(name, ext, reason) for name, _, _, ext in specs]
    fmt = sounds[0].get("sample_fmt")
    reductions = ["tags and cover pictures are not carried"]
    if fmt not in SAMPLES_16_BIT:
        reductions.append("the sound is taken as 16-bit samples "
                          f"(the original is stored as {shown(fmt)})")
    wav = tmp / "orig.wav"
    run(["ffmpeg", "-y", "-i", str(src), "-map", "0:a:0", "-c:a", "pcm_s16le",
         "-ar", str(sr), "-ac", str(channels), str(wav)])
    orig = sound_samples(wav, sr, channels)
    form = {"kind": "samples", "channels": channels, "sample_rate": sr,
            "bits": 16}
    canonical = sha_bytes(orig.tobytes())
    out = []
    for name, codec, extra, ext in specs:
        if codec == "flac" and fmt not in SAMPLES_16_BIT:
            out.append(not_tried(name, ext, "the original is not 16-bit sound "
                                 f"(it is {shown(fmt)}), so FLAC of its 16-bit "
                                 "form would not hold every sample"))
            continue
        enc = tmp / f"cand.{ext}"
        t0 = time.monotonic()
        try:
            run(["ffmpeg", "-y", "-i", str(wav), "-c:a", codec, *extra, str(enc)])
        except subprocess.CalledProcessError as e:
            if encoder_missing(e):
                raise
            out.append(not_tried(name, ext, "the encoder refused this sound"))
            continue
        seconds = round(time.monotonic() - t0, 3)
        made = [st for st in probe_streams(enc) if st.get("codec_type") == "audio"]
        all_channels = bool(made) and made[0].get("channels") == channels
        same, snr, seg = False, None, None
        if all_channels:
            got = sound_samples(enc, sr, channels)
            m = min(len(got), len(orig))
            same = bool(len(got) == len(orig) and np.array_equal(got, orig))
            err = orig[:m].astype(np.float64) - got[:m].astype(np.float64)
            if not same and np.any(err):
                # one number for all channels together, and the worst second
                # of the worst channel
                snr = round(ratio_db(float(np.mean(orig[:m].astype(np.float64) ** 2)),
                                     float(np.mean(err ** 2))), 2)
                vals = []
                for ch in range(channels):
                    for i in range(0, m, sr):
                        e, o = err[i:i + sr, ch], orig[i:i + sr, ch].astype(np.float64)
                        if np.any(e) and np.any(o):
                            vals.append(ratio_db(float(np.mean(o ** 2)), float(np.mean(e ** 2))))
                seg = round(min(vals), 2) if vals else None
        out.append(dict(strategy=name, ext=ext, data=enc.read_bytes(),
                        exact=False,     # a re-encoded sound is never the same file
                        canonical_exact=same, quality_db=snr, segment_min_db=seg,
                        encode_seconds=seconds, checks={"channels_kept": all_channels},
                        reductions=list(reductions), canonical_sha=canonical,
                        canonical_form=form))
    return out

def _stream_durations(path):
    """Durations of the first video and sound stream, and the size of the
    picture as it is shown (a quarter turn swaps width and height)."""
    out = {}
    for st in probe_streams(path):
        kind = st.get("codec_type")
        if kind not in ("video", "audio") or kind in out or \
                (st.get("disposition") or {}).get("attached_pic"):
            continue
        try:
            out[kind] = float(st["duration"])
        except (KeyError, TypeError, ValueError):
            pass
        if kind == "video":
            w, h = st.get("width"), st.get("height")
            if abs(stream_rotation(st)) % 180 == 90:
                w, h = h, w
            out["width"], out["height"] = w, h
    return out

def stream_rotation(st):
    """The turn, in degrees, that a player applies to a video stream."""
    for side in st.get("side_data_list") or []:
        if isinstance(side, dict) and "rotation" in side:
            try:
                return int(round(float(side["rotation"])))
            except (TypeError, ValueError):
                return 0
    try:
        return int((st.get("tags") or {}).get("rotate", 0))
    except (TypeError, ValueError):
        return 0

def spans_shown(path, picture, sound):
    """When the picture and the sound of a video start and end, in seconds
    from the start of the file: ((start, end), (start, end)). By the times of
    all packets that a player shows, because the head of a file may say
    nothing: Matroska names no length for its streams. None when one of the
    two streams has no packet."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "packet=stream_index,pts_time,duration_time,flags",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    spans = {}
    for line in r.stdout.splitlines():
        stream, start, length, flags = (line.split(",") + [""] * 4)[:4]
        try:
            stream, start = int(stream), float(start)
        except ValueError:
            continue                    # a packet without a time
        if "D" in flags:
            continue                    # only there for the decoder, never shown
        try:
            end = start + float(length)
        except ValueError:
            end = start
        a, b = spans.get(stream, (start, end))
        spans[stream] = min(a, start), max(b, end)
    if picture not in spans or sound not in spans:
        return None
    zero = min(spans[picture][0], spans[sound][0])
    return tuple((a - zero, b - zero) for a, b in (spans[picture], spans[sound]))

def drift_between(was, now):
    """How far picture and sound of a copy are apart, in milliseconds, next to
    the original: how much sooner or later the sound ends, seen from the
    picture, or how much is missing at the beginning. A picture that starts
    later than its sound may be shown from the start in the copy: an MP4 is
    filled that way (see video_candidates), and both stay together."""
    moved = abs((now[1][1] - now[0][1]) - (was[1][1] - was[0][1]))
    missing = max(n[0] - w[0] for n, w in zip(now, was))
    return round(max(moved, missing) * 1000, 1)

def video_candidates(src, mode, tmp):
    streams = probe_streams(src)
    pictures = [st for st in streams if st.get("codec_type") == "video"
                and not (st.get("disposition") or {}).get("attached_pic")]
    sounds = [st for st in streams if st.get("codec_type") == "audio"]
    subtitles = [st for st in streams if st.get("codec_type") == "subtitle"]
    others = [st for st in streams if st.get("codec_type") in ("data", "attachment")]
    has_audio = bool(sounds)
    # Phone videos often carry a bogus r_frame_rate (e.g. 120) while really
    # averaging ~30 fps. Encoding/PSNR without fps normalisation misaligns
    # frames and the gate refuses good encodes (real crowd video,
    # 2026-12-24: >40 dB once normalised, gate-failed before).
    fps, average = 30, None
    try:
        num, den = str(pictures[0].get("avg_frame_rate", "")).split("/")
        if int(den):
            average = int(num) / int(den)
            fps = max(1, round(average))
    except (IndexError, ValueError):
        pass
    # (name, video codec, video args, audio args, container ext) — audio kept.
    # Small and tiny mode only: exact mode never re-encodes (see evaluate).
    crf_av1, crf_hevc, crf_h = (35, 28, 23) if mode == "small" else (48, 34, 32)
    abr = "64k" if mode == "small" else "32k"
    specs = [(f"hevc-crf{crf_hevc}+aac", "libx265",
              ["-crf", str(crf_hevc), "-preset", "faster", "-pix_fmt", "yuv420p",
               "-tag:v", "hvc1"],
              ["-c:a", "aac", "-b:a", "96k"] if has_audio else ["-an"], "mp4"),
             (f"av1-crf{crf_av1}+opus", "libsvtav1",
              ["-crf", str(crf_av1), "-preset", "8", "-pix_fmt", "yuv420p"],
              ["-c:a", "libopus", "-b:a", abr] if has_audio else ["-an"], "mkv"),
             (f"h264-crf{crf_h}+aac", "libx264",
              ["-crf", str(crf_h), "-preset", "veryfast", "-pix_fmt", "yuv420p"],
              ["-c:a", "aac", "-b:a", "96k"] if has_audio else ["-an"], "mp4")]
    # A re-encode keeps one picture stream and one sound stream. A file that
    # holds more than that, or a picture these encoders cannot carry, is not
    # encoded again: it would lose content that no quality number measures.
    reason = None
    if len(pictures) != 1:
        reason = f"the file holds {len(pictures)} video streams; a re-encode keeps exactly one"
    elif len(sounds) > 1:
        reason = f"the file holds {len(sounds)} sound streams; a re-encode would keep only one"
    elif subtitles:
        reason = f"the file holds {len(subtitles)} subtitle stream(s); a re-encode would drop them"
    elif pictures[0].get("color_transfer") in HDR_TRANSFERS:
        reason = ("the video is HDR; these encoders would store it as "
                  "ordinary 8-bit video without its HDR information")
    if reason:
        return [not_tried(name, ext, reason) for name, _, _, _, ext in specs]
    reductions = ["the video is encoded again; tags may not all be carried"]
    if stream_rotation(pictures[0]) % 360:
        reductions.append("the video is stored turned the way it is shown "
                          "(its rotation is applied to the frames)")
    if average is not None and abs(average - fps) > 1e-9:
        reductions.append(f"the frame rate is set to {fps} a second "
                          f"(the original averages {average:.3f})")
    pix = pictures[0].get("pix_fmt")
    if pix not in ("yuv420p", "yuvj420p"):
        reductions.append("colour is stored as 8-bit 4:2:0 "
                          f"(the original is {shown(pix)})")
    if has_audio:
        reductions.append("the sound is encoded again with a lossy codec; "
                          "its quality is not measured")
    if others:
        reductions.append(f"{len(others)} data stream(s) of the original are not carried")
    shown_size = _stream_durations(src)
    form = {"kind": "frames", "width": shown_size.get("width"),
            "height": shown_size.get("height"), "frames_per_second": fps}
    # Exactly the streams that were looked at above are encoded and compared,
    # whatever else the file holds (a cover picture, a data track).
    try:
        picture_at = int(pictures[0]["index"])
        sound_at = int(sounds[0]["index"]) if has_audio else None
    except (KeyError, TypeError, ValueError):
        return [not_tried(name, ext, "ffprobe did not number the streams of this file")
                for name, _, _, _, ext in specs]
    spans = spans_shown(src, picture_at, sound_at) if has_audio else None
    streams_kept = ["-map", f"0:{picture_at}"] + (["-map", f"0:{sound_at}"] if has_audio else [])
    # When the picture or the sound starts later than the other, an MP4 can
    # only say so in an "edit list", which Android 10 and older do not read:
    # there the two would come apart. So both start at once in an MP4, with
    # the first picture or with silence. This is asked for here, because older
    # versions of ffmpeg fill in the picture by themselves and newer ones do not.
    from_start = {"mp4": ["-vf", f"fps={fps}:start_time=0"]}
    if spans and spans[1][0] >= 0.1:
        from_start["mp4"] += ["-af", "aresample=async=1:first_pts=0"]
    out = []
    for name, codec, extra, audio_args, ext in specs:
        enc = tmp / f"cand_{name.replace('+','_')}.{ext}"
        t0 = time.monotonic()
        try:
            # Speed gate: a strategy that takes >240s on one file is recorded
            # as a failed candidate, not allowed to hang the toolkit.
            subprocess.run(["ffmpeg", "-y", "-i", str(src), *streams_kept,
                            *from_start.get(ext, ["-vf", f"fps={fps}"]),
                            "-c:v", codec, *extra, *audio_args, str(enc)],
                           check=True, capture_output=True, timeout=240)
        except subprocess.TimeoutExpired:
            out.append(dict(strategy=name + " (timeout>240s)", ext=ext, data=b"",
                            exact=False, canonical_exact=False, quality_db=None,
                            segment_min_db=None,
                            encode_seconds=round(time.monotonic() - t0, 2),
                            reductions=[], canonical_sha=sha_file(src),
                            canonical_form=None))
            continue
        encode_seconds = round(time.monotonic() - t0, 2)
        stats = tmp / f"psnr_{name.replace('+','_')}.log"
        r = subprocess.run(["ffmpeg", "-i", str(enc), "-i", str(src),
                            "-filter_complex",
                            f"[0:v:0]fps={fps}[a];[1:{picture_at}]fps={fps}[b];"
                            f"[a][b]psnr=stats_file={stats}",
                            "-f", "null", "-"],
                           capture_output=True, text=True)
        avg = [l for l in r.stderr.splitlines() if "average:" in l]
        q = None
        if avg:
            v = avg[-1].split("average:")[1].split()[0]
            q = None if v == "inf" else round(float(v), 2)
        seg = worst = None
        if stats.exists() and q is not None:
            per_frame = [float(m.group(1)) for m in
                         (re.search(r"psnr_avg:(\S+)", line)
                          for line in stats.read_text().splitlines())
                         if m and m.group(1) != "inf"]
            if per_frame:
                worst = round(min(per_frame), 2)
                segs = [sum(per_frame[i:i + fps]) / len(per_frame[i:i + fps])
                        for i in range(0, len(per_frame), fps)]
                seg = round(min(segs), 2)
        # A/V sync + geometry checks: whether picture and sound are still
        # together, the size of the picture as it is shown, and the number of
        # sound channels.
        orig_d, enc_d = shown_size, _stream_durations(enc)
        now = spans_shown(enc, 0, 1) if spans else None
        drift_ms = drift_between(spans, now) if now else None
        checks = {"fps_normalised": fps, "av_drift_ms": drift_ms,
                  "resolution_match": (orig_d.get("width"), orig_d.get("height"))
                  == (enc_d.get("width"), enc_d.get("height")),
                  "worst_frame_db": worst}
        if has_audio:
            made = [st for st in probe_streams(enc) if st.get("codec_type") == "audio"]
            checks["channels_kept"] = bool(made) and \
                made[0].get("channels") == sounds[0].get("channels") and \
                (spans is None or now is not None)  # an empty track is no sound
        held = [] if not now or spans[0][0] - now[0][0] < 0.1 else [
            f"the first picture is shown from the start (in the original it "
            f"comes {spans[0][0]:.1f} s after the sound begins)"]
        out.append(dict(strategy=name, ext=ext, data=enc.read_bytes(),
                        exact=False,    # a re-encoded video is never the same file
                        canonical_exact=False,
                        quality_db=q, segment_min_db=seg,
                        encode_seconds=encode_seconds, checks=checks,
                        reductions=reductions + held,
                        canonical_sha=sha_file(src), canonical_form=form))
    return out

def file_candidates(src, mode, tmp):
    import bz2, gzip, lzma
    data = Path(src).read_bytes(); out = []
    def add(name, ext, comp, secs):
        # "Exact" is measured, not assumed: the payload is undone again
        # here, and it must give back the very same bytes.
        try:
            exact = decompress_file(name, comp, len(data)) == data
        except Exception:
            exact = False
        out.append(dict(strategy=name, ext=ext, data=comp, exact=exact,
                        quality_db=None, segment_min_db=None,
                        encode_seconds=round(secs, 3),
                        canonical_sha=sha_bytes(data)))
    for name, cmd, ext in [("zstd-19", ["zstd", "-19", "-q", "-c"], "zst"),
                           ("xz-9", ["xz", "-9", "-c"], "xz")]:
        t0 = time.monotonic()
        comp = subprocess.run(cmd, input=data, capture_output=True, check=True).stdout
        add(name, ext, comp, time.monotonic() - t0)
    for name, ext, fn in [("lzma-9", "lzma", lambda d: lzma.compress(d, preset=9)),
                          ("bz2-9", "bz2", lambda d: bz2.compress(d, 9)),
                          ("gzip-9", "gz", lambda d: gzip.compress(d, 9, mtime=0))]:
        t0 = time.monotonic(); add(name, ext, fn(data), time.monotonic() - t0)
    try:
        import brotli
    except ImportError:
        # The set of candidates is fixed. One that cannot run here is not
        # left out without a word: it is recorded with the reason.
        out.append(not_tried("brotli-11", "br",
                             "the Python package brotli is not installed"))
    else:
        t0 = time.monotonic()
        add("brotli-11", "br", brotli.compress(data, quality=11),
            time.monotonic() - t0)
    if data[:2] == b"\xff\xd8":  # a JPEG: JPEG XL can repack it losslessly
        try:
            import pylibjxl
        except ImportError:
            out.append(not_tried("jxl-jpeg", "jxl",
                                 "the optional Python package pylibjxl is "
                                 "not installed (pip install "
                                 "'kp26-shrink[jxl]')"))
        else:
            t0 = time.monotonic()
            try:
                comp = pylibjxl.jpeg_to_jxl(data)
            except Exception as e:  # some JPEGs cannot be repacked
                out.append(not_tried("jxl-jpeg", "jxl",
                                     f"JPEG XL refused this JPEG: {e}"))
            else:
                # add() undoes it again: exact only if the original
                # JPEG comes back byte for byte, metadata included.
                add("jxl-jpeg", "jxl", comp, time.monotonic() - t0)
    out.append(dict(strategy="stored-raw", ext="bin", data=data, exact=True,
                    quality_db=None, segment_min_db=None, encode_seconds=0.0,
                    canonical_sha=sha_bytes(data)))
    return out

def _within(data, limit, finished=True):
    if len(data) > limit:
        raise ValueError("payload expands beyond the size its manifest "
                         "declares (possible decompression bomb)")
    if not finished:
        raise ValueError("compressed payload is cut short")
    return data

def _run_capped(cmd, payload, limit):
    """Run an external decompressor and read at most limit+1 bytes from it."""
    with tempfile.TemporaryFile() as src:
        src.write(payload); src.seek(0)
        proc = subprocess.Popen(cmd, stdin=src, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
        try:
            data = proc.stdout.read(limit + 1)
            if len(data) > limit:
                proc.kill()
        finally:
            proc.stdout.close()
            status = proc.wait()
    _within(data, limit)
    if status != 0:
        raise ValueError(f"{cmd[0]} could not decompress the payload")
    return data

def decompress_file(strategy, payload, limit=MAX_UNPACKED_BYTES):
    """Undo a lossless file strategy. `limit` is the largest output allowed;
    unpack passes the size the manifest declares. A payload that grows past
    it is stopped while it expands, so a small hostile payload cannot fill
    memory or disk."""
    import bz2, lzma, zlib
    if strategy == "zstd-19":
        return _run_capped(["zstd", "-d", "-q", "-c"], payload, limit)
    if strategy == "xz-9":
        return _run_capped(["xz", "-d", "-c"], payload, limit)
    gzip_like = isinstance(strategy, str) and strategy.startswith("gzip")
    if strategy in ("lzma-9", "bz2-9") or gzip_like:
        d = (lzma.LZMADecompressor() if strategy == "lzma-9" else
             bz2.BZ2Decompressor() if strategy == "bz2-9" else
             zlib.decompressobj(31))            # 31 = gzip wrapper
        data = d.decompress(payload, limit + 1)
        return _within(data, limit, d.eof)
    if strategy == "jxl-jpeg":
        try:
            import pylibjxl
        except ImportError:
            raise ValueError("this container holds a JPEG XL repack of "
                             "the original JPEG; install the optional "
                             "extra to restore it: pip install "
                             "'kp26-shrink[jxl]'")
        return _within(pylibjxl.jxl_to_jpeg(payload), limit)
    if strategy == "brotli-11":
        import brotli
        d = brotli.Decompressor()
        try:
            data = d.process(payload, output_buffer_limit=limit + 1)
        except TypeError:                       # brotli before 1.2: no limit
            data = d.process(payload)
        return _within(data, limit, d.is_finished())
    return _within(payload, limit)

FLOORS = {"exact": None, "small": 30.0, "tiny": 24.0}  # dB quality floor for lossy

PROFILES = ("smallest", "quality", "fast", "balanced")
# The "balanced" profile takes the smallest lossy candidate whose quality is
# within this many dB of the best lossy candidate.
BALANCED_WITHIN_DB = 3.0
HARDWARE_PROFILES = {
    # name: (candidate budget multiplier note, max encode seconds per candidate)
    "mobile-low-power": 60, "desktop": 240, "workstation": 600,
    "server": 1200, "edge-constrained": 30,
}

def kept(c):
    """How much of the original a candidate keeps: 2 = the file itself,
    1 = the same pixels or samples in a new file, 0 = a lossy version."""
    return 2 if c["exact"] else 1 if c.get("canonical_exact") else 0

def loses_nothing(c):
    """True for a candidate that gives back the file itself, or exactly its
    pixels or samples in a new file."""
    return kept(c) > 0

def pareto_frontier(cands):
    """Non-dominated passing candidates over (bytes, -quality, seconds). A
    candidate that loses nothing ranks above every measured quality."""
    passing = [c for c in cands if c["passes_gate"]]
    def key(c):
        return (len(c["data"]),
                -(math.inf if loses_nothing(c) else c["quality_db"] or 0),
                c.get("encode_seconds") or 0)
    front = []
    for c in passing:
        kc = key(c)
        if not any(all(a <= b for a, b in zip(key(o), kc)) and
                   any(a < b for a, b in zip(key(o), kc))
                   for o in passing if o is not c):
            front.append(c["strategy"])
    return front

def select_best(cands, profile="smallest", max_seconds=None, min_quality=None,
                original_bytes=None):
    passing = [c for c in cands if c["passes_gate"]]
    # Hard constraints are hard: if nothing satisfies them, selection
    # fails (None) and packing refuses — never silently relax them.
    if max_seconds is not None:
        passing = [c for c in passing
                   if (c.get("encode_seconds") or 0) <= max_seconds]
    if min_quality is not None:
        # a candidate that loses nothing meets every quality that is asked for
        passing = [c for c in passing
                   if loses_nothing(c) or (c["quality_db"] or 0) >= min_quality]
    if not passing:
        return None
    # Of two candidates of the same size, the one that keeps more wins.
    smallest = lambda group: min(group, key=lambda c: (len(c["data"]), -kept(c)))
    if profile == "quality":
        return max(passing, key=lambda c: (kept(c), c["quality_db"] or 999,
                                           -len(c["data"])))
    if profile == "fast":
        # The candidate that is made in the shortest time AND makes the file
        # smaller. For a picture, a sound or a video its own encodings are
        # looked at first, the plain compressors only when none of those is
        # smaller. Keeping the file as it is takes no time at all, so it is
        # the answer only when nothing makes the file smaller. (Up to 0.5.2
        # the rule was the shortest time alone: every file that a compressor
        # needs a millisecond for was kept as it is, at x1.0.)
        if original_bytes is None:
            original_bytes = next((len(c["data"]) for c in cands
                                   if c.get("strategy") == "stored-raw"), None)
        smaller = [c for c in passing
                   if original_bytes is None or len(c["data"]) < original_bytes]
        own = [c for c in smaller if c.get("canonical_form") is not None]
        if not smaller:
            return smallest(passing)
        return min(own or smaller, key=lambda c: (c.get("encode_seconds") or 0,
                                                  len(c["data"]), -kept(c)))
    if profile == "balanced":
        # The lossy candidates are compared with each other: the smallest of
        # those within BALANCED_WITHIN_DB of the best of them. A candidate
        # that loses nothing and is no larger than that one is taken instead.
        # (Up to 0.5.2 a candidate that loses nothing counted as 60 dB in
        # this comparison, so nothing lossy was ever "within 3 dB" of the
        # best and this profile chose the same as "quality".)
        lossy = [c for c in passing if not kept(c) and c["quality_db"] is not None]
        lossless = [c for c in passing if kept(c)]
        if not lossy:
            return smallest(lossless or passing)
        best_q = max(c["quality_db"] for c in lossy)
        pick = smallest([c for c in lossy
                         if c["quality_db"] >= best_q - BALANCED_WITHIN_DB])
        no_larger = [c for c in lossless if len(c["data"]) <= len(pick["data"])]
        return smallest(no_larger) if no_larger else pick
    return smallest(passing)

def evaluate(src, mode):
    kind = sniff_kind(src) if Path(src).exists() else kind_of(src)
    # A photo, a sound or a video kept as it is keeps its own file type.
    own_ext = Path(src).suffix.lstrip(".")
    own_ext = own_ext if _SAFE_EXT.match(own_ext) else "bin"
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        if mode == "exact":
            # Exact means the file itself comes back, byte for byte, with
            # the SHA-256 of the original. A picture, sound or video codec
            # cannot promise that, not even a lossless one: it returns the
            # same pixels or samples in a new file, and it drops what it
            # does not carry (a second sound channel, transparency, tags).
            # So in exact mode every file is treated as bytes.
            cands = file_candidates(src, mode, tmp)
            if kind != "file":
                for c in cands:
                    if c["strategy"] == "stored-raw":
                        c["ext"] = own_ext
        else:
            # In small and tiny mode a picture, a sound or a video gets the
            # candidates of its kind AND every way of keeping the file itself
            # (the plain compressors and the file as it is). So a shrink mode
            # can never end larger than exact mode would, and the payload can
            # never exceed the original size. (Up to 0.5.2 the plain
            # compressors were not tried here: a sound that xz packs to a few
            # kilobytes exactly was stored as a larger, lossy Opus file.)
            cands = []
            if kind != "file":
                fn = {"image": image_candidates, "audio": audio_candidates,
                      "video": video_candidates}[kind]
                cands = fn(src, mode, tmp)
            as_itself = file_candidates(src, mode, tmp)
            if kind != "file":
                for c in as_itself:
                    if c["strategy"] == "stored-raw":
                        c["ext"] = own_ext
            cands += as_itself
    floor = FLOORS[mode]
    for c in cands:
        c.setdefault("segment_min_db", None)
        c.setdefault("encode_seconds", None)
        c.setdefault("checks", {})
        c.setdefault("canonical_exact", False)
        c.setdefault("reductions", [])
        c.setdefault("canonical_form", None)
        seg = c["segment_min_db"]
        drift = c["checks"].get("av_drift_ms")
        # A lossless candidate passes because nothing is lost. A lossy one
        # must reach the floor on average and in its worst part, stay in
        # sync, keep the size of the picture and keep every sound channel.
        c["passes_gate"] = bool("not_tried" not in c["checks"] and (
            c["exact"] or c["canonical_exact"] or (
                floor is not None and c["quality_db"] is not None
                and c["quality_db"] >= floor
                and (seg is None or seg >= floor - SEGMENT_TOLERANCE_DB)
                and (drift is None or drift <= MAX_AV_DRIFT_MS)
                and c["checks"].get("resolution_match", True)
                and c["checks"].get("channels_kept", True))))
        c["gate"] = {"floor_db": floor,
                     "segment_floor_db": None if floor is None
                     else floor - SEGMENT_TOLERANCE_DB,
                     "max_av_drift_ms": MAX_AV_DRIFT_MS}
    return kind, cands

def shrink_ratio(original_bytes, payload_bytes):
    """Original size divided by stored size, to two decimals. An empty file
    is stored as nothing: that is a ratio of 1, not a division by zero."""
    return round(original_bytes / payload_bytes, 2) if payload_bytes else 1.0

def candidate_summary(cands):
    keys = ("strategy", "exact", "canonical_exact", "quality_db",
            "segment_min_db", "encode_seconds", "passes_gate", "checks", "gate")
    return [{k: c.get(k) for k in keys} | {"bytes": len(c["data"])}
            for c in cands]

def fell_back_to_exact(best, cands, mode, kind):
    """True when a shrink mode (small, tiny) was asked to shrink a picture,
    a sound or a video and ended with a candidate that loses nothing because
    no lossy candidate passed the gate. The registered plan counts a SILENT
    fallback of this kind as a defect, so it is never silent: it is written
    into the manifest as a field of its own and said in the decision text."""
    return bool(mode in ("small", "tiny") and kind in ("image", "audio", "video")
                and loses_nothing(best)
                and not any(c["passes_gate"] and not loses_nothing(c) for c in cands))

def decision_explanation(best, cands, orig_bytes, mode, kind=None, profile="smallest"):
    passing = [c for c in cands if c["passes_gate"]]
    pct = round(100 * (1 - len(best["data"]) / orig_bytes), 1) if orig_bytes else 0
    if best["exact"]:
        q = "exact reconstruction"
    elif best.get("canonical_exact"):
        q = "the same pixels or samples in a new file"
    else:
        q = f"{best['quality_db']} dB average" + (
            f", worst segment {best['segment_min_db']} dB"
            if best.get("segment_min_db") is not None else "")
    how = "smallest" if profile == "smallest" else f"chosen by the {profile} profile"
    text = (f"{best['strategy']} selected in {mode} mode: {how} of "
            f"{len(passing)} passing candidate(s), {pct}% smaller than the "
            f"original, {q}. Failed candidates are recorded, not hidden.")
    if mode in ("small", "tiny") and loses_nothing(best):
        if kind not in ("image", "audio", "video"):
            text += (" This kind of file has no lossy candidates: "
                     f"{mode} mode keeps it exact.")
        elif fell_back_to_exact(best, cands, mode, kind):
            text += (f" No lossy candidate passed the gate, so {mode} mode "
                     "fell back to a candidate that loses nothing.")
        else:
            text += (" It loses nothing. Lossy candidates passed the gate "
                     "as well and were not chosen.")
    return text

def kept_fields(best, cands, mode, kind):
    """What the manifest says about how much of the original comes back."""
    out = {"exact_reconstruction": bool(best["exact"])}
    if best.get("canonical_form") is not None:
        # a picture, sound or video payload: never the same file
        out["canonical_exact"] = bool(best.get("canonical_exact"))
        out["canonical_form"] = best["canonical_form"]
        out["reductions"] = list(best.get("reductions") or [])
    if mode in ("small", "tiny"):
        out["fallback_to_exact"] = fell_back_to_exact(best, cands, mode, kind)
    return out

def pack_bundle(sources, mode, out_path, profile='smallest', max_seconds=None,
                min_quality=None):
    """One sealed container for many files (a folder / single input bundle).
    The limits `max_seconds` and `min_quality` hold for every file in it."""
    files = []
    for s in sources:
        s = Path(s)
        files += sorted(p for p in s.rglob("*") if p.is_file()) if s.is_dir() else [s]
    items, payloads = [], {}
    for f in files:
        packable_name(f)
    for i, f in enumerate(files):
        kind, cands = evaluate(f, mode)
        best = select_best(cands, profile, max_seconds, min_quality, f.stat().st_size)
        if best is None:
            sys.exit(f"No strategy passed the {mode} gate for {f.name}; nothing stored.")
        payloads[f"payloads/{i}.{best['ext']}"] = best["data"]
        items.append({
            "original_name": f.name, "kind": kind,
            "original_bytes": f.stat().st_size, "original_sha256": sha_file(f),
            "canonical_sha256": best["canonical_sha"], "strategy": best["strategy"],
            "payload": f"payloads/{i}.{best['ext']}", "payload_ext": best["ext"],
            "payload_bytes": len(best["data"]),
            "payload_sha256": sha_bytes(best["data"]),
            **kept_fields(best, cands, mode, kind), "quality_db": best["quality_db"],
            "shrink_ratio": shrink_ratio(f.stat().st_size, len(best["data"])),
            "profile": profile, "contract": preservation_contract(mode),
            "content_analysis": content_analysis(f, kind),
            "decision": decision_explanation(best, cands, f.stat().st_size, mode,
                                             kind, profile),
            "pareto_frontier": pareto_frontier(cands),
            "all_candidates": candidate_summary(cands)})
    manifest = {"format": "kp26shrink-bundle/2", "mode": mode, "items": items,
                "original_bytes": sum(i["original_bytes"] for i in items),
                "payload_bytes": sum(i["payload_bytes"] for i in items)}
    manifest["shrink_ratio"] = shrink_ratio(manifest["original_bytes"],
                                            manifest["payload_bytes"])
    return write_container(out_path, manifest, payloads)

def pack(src, mode, out_path, profile='smallest', max_seconds=None, min_quality=None):
    src = Path(src); packable_name(src)
    kind, cands = evaluate(src, mode)
    best = select_best(cands, profile, max_seconds, min_quality, src.stat().st_size)
    if best is None:
        sys.exit(f"No strategy passed the {mode} gate for {src.name}; nothing stored.")
    manifest = {
        "format": "kp26shrink/2", "original_name": src.name, "kind": kind,
        "mode": mode, "original_bytes": src.stat().st_size,
        "original_sha256": sha_file(src), "canonical_sha256": best["canonical_sha"],
        "strategy": best["strategy"], "payload_ext": best["ext"],
        "payload_bytes": len(best["data"]), "payload_sha256": sha_bytes(best["data"]),
        **kept_fields(best, cands, mode, kind), "quality_db": best["quality_db"],
        "shrink_ratio": shrink_ratio(src.stat().st_size, len(best["data"])),
        "segment_min_db": best.get("segment_min_db"),
        "encode_seconds": best.get("encode_seconds"),
        "checks": best.get("checks", {}),
        "profile": profile, "contract": preservation_contract(mode),
        "content_analysis": content_analysis(src, kind),
        "decision": decision_explanation(best, cands, src.stat().st_size, mode,
                                         kind, profile),
        "pareto_frontier": pareto_frontier(cands),
        "all_candidates": candidate_summary(cands),
    }
    return write_container(out_path, manifest,
                           {f"payload.{best['ext']}": best["data"]})

def unpack_bundle(container, out_dir):
    out_dir = Path(out_dir or (Path(container).stem + "_back"))
    out_dir.mkdir(parents=True, exist_ok=True)
    c = Container(container)
    with tempfile.TemporaryDirectory() as td:
        m = json.loads(c.read("manifest.json"))
        results, taken = [], set()
        for n, item in enumerate(m["items"]):
            payload = c.read(item.get("payload") or
                             f"payload.{item['payload_ext']}")
            if sha_bytes(payload) != item["payload_sha256"]:
                sys.exit(f"SEAL BROKEN for {item['original_name']!r}. Refusing.")
            single = {"format": "kp26shrink/2", **item,
                          "payload": f"payload.{item['payload_ext']}"}
            # The temporary container is numbered: it never takes a name
            # from the manifest, and it lives outside the output folder.
            tmp_c = Path(td) / f"item_{n}.kp26"
            write_layout(tmp_c, {"manifest.json": json.dumps(single).encode(),
                                 f"payload.{item['payload_ext']}": payload})
            _, out, exact_now = unpack(tmp_c, out_dir / default_out_name(item),
                                       derived=True, taken=taken)
            results.append((item, out, exact_now))
    return m, out_dir, results

def _free_name(path, taken):
    """Inside one bundle, two items may share a name: number the later ones
    ('x_back.txt', 'x_back_2.txt') so that none silently replaces another."""
    if taken is None:
        return path
    candidate, k = path, 1
    while str(candidate) in taken:
        k += 1
        candidate = path.with_name(f"{path.stem}_{k}{path.suffix}")
    taken.add(str(candidate))
    return candidate

def packed_as(m):
    """The end of the line that pack prints: what was kept."""
    words = f"exact={m['exact_reconstruction']}, quality={m['quality_db']} dB"
    if m.get("canonical_exact"):
        words += " (the same pixels or samples, in a new file)"
    if m.get("fallback_to_exact"):
        words += " [no lossy candidate passed the gate: fell back to losing nothing]"
    return words

def came_back(m, same_file):
    """In plain words, what unpack gave back for the manifest `m`."""
    if same_file:
        return "the original file, byte for byte"
    if m.get("canonical_exact") is True or (
            m.get("canonical_form") is None and m.get("exact_reconstruction") is True):
        return "the same pixels or samples as the original, in a new file"
    return "a smaller version of the original, as its manifest declares"

def unpack(container, out_path, derived=False, taken=None):
    """Drive a container back to a file. `out_path` given by the caller is
    used exactly as given. With no `out_path` the name is derived as
    '<stem>_back<type>' in the current folder; `derived=True` says the
    caller derived it the same way (bundles do).
    Returns (manifest, path of the file, same_file). `same_file` is True
    only when the file that came back IS the original, byte for byte,
    measured against original_sha256. A picture, sound or video payload is
    a new file: for it `same_file` is False even when it gives back exactly
    the same pixels or samples (came_back() puts the difference in words)."""
    try:
        verify_container(container)
    except NotAContainer:
        raise                       # reported as "not a .kp26 container"
    except LayoutError as e:
        sys.exit(f"LAYOUT REFUSED: {e}. Refusing.")
    except (ValueError, KeyError, TypeError) as e:
        sys.exit(f"SEAL BROKEN: {e}. Refusing.")
    c = Container(container)
    m = json.loads(c.read("manifest.json"))
    if m.get("format") in ("kp26shrink-bundle/1", "kp26shrink-bundle/2"):
        return unpack_bundle(container, out_path)
    payload = c.read(f"payload.{m['payload_ext']}")
    if sha_bytes(payload) != m["payload_sha256"]:
        sys.exit("SEAL BROKEN: payload hash does not match manifest. Refusing.")
    kind, strategy = m.get("kind"), m.get("strategy")
    as_bytes = kind != "recipe" and (is_byte_strategy(strategy) or
                                     kind not in ("image", "audio", "video"))
    if (kind == "recipe" or as_bytes) and not isinstance(m.get("original_sha256"), str):
        sys.exit("MANIFEST REFUSED: original_sha256 is missing.")
    claims_exact = m.get("exact_reconstruction") is True
    if not out_path:
        out_path, derived = default_out_name(m), True
    out_path = Path(out_path)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td); p = tmp / f"payload.{m['payload_ext']}"; p.write_bytes(payload)
        if kind == "recipe":
            try:
                filename, generated = generate_from_recipe(json.loads(payload))
            except (ValueError, KeyError, TypeError) as e:
                sys.exit(f"RECIPE REFUSED: {e}.")
            if sha_bytes(generated) != m["original_sha256"]:
                sys.exit("REGENERATION MISMATCH: output hash differs. Refusing.")
            if derived:
                # A derived name ends in the recipe file's own type (.json).
                # Give the output its real type instead. Only the stem and
                # the suffix of the checked, plain recipe file name are used,
                # and the folder stays the one that was already chosen.
                gen = Path(filename)
                out_path = out_path.parent / (gen.stem + "_back" + gen.suffix)
            out_path = _free_name(out_path, taken)
            out_path.write_bytes(generated)
            return m, out_path, True
        out_path = _free_name(out_path, taken)
        # The file is rebuilt in the temporary folder, checked there, and
        # only moved to its place when it keeps the manifest's promise.
        made = tmp / ("made" + out_path.suffix)
        if as_bytes:
            # The payload is the original file itself, stored or losslessly
            # compressed, whatever its kind (the app stores photos, audio and
            # video this way in Exact mode).
            declared = m.get("original_bytes")
            if not isinstance(declared, int) or isinstance(declared, bool) \
                    or not 0 <= declared <= MAX_UNPACKED_BYTES:
                sys.exit("PAYLOAD REFUSED: original_bytes must be a size "
                         f"from 0 to {MAX_UNPACKED_BYTES} bytes.")
            if m.get("canonical_form") is not None or m.get("canonical_exact") is True:
                sys.exit("MANIFEST REFUSED: canonical_form and canonical_exact "
                         "describe a picture, sound or video that was encoded "
                         "again; this payload is the file itself, stored as bytes.")
            try:
                data = decompress_file(strategy, payload, declared)
            except Exception as e:
                sys.exit(f"PAYLOAD REFUSED: {e}.")
            made.write_bytes(data)
            exact_now = sha_bytes(data) == m["original_sha256"]
        else:
            # A picture, sound or video payload is a new file made from the
            # original. It can give back the same pixels or samples, never
            # the same file. `canonical_form` (written since 0.5.3) says in
            # which form they are compared; a container without it is read
            # the way 0.5.2 wrote it (RGB pixels, sound mixed to one channel,
            # and "exact_reconstruction" standing for "the same pixels or
            # samples").
            form = m.get("canonical_form")
            if form is not None and not isinstance(form, dict):
                sys.exit("MANIFEST REFUSED: canonical_form is not an object.")
            if form is not None and claims_exact:
                sys.exit("MANIFEST REFUSED: the manifest promises the original "
                         f"file itself, but the payload is a re-encoded {shown(kind)}.")
            promised = claims_exact if form is None else m.get("canonical_exact") is True
            def keeps_its_promise(same):
                # checked before anything is written for the caller
                if promised and not same:
                    sys.exit("RECONSTRUCTION MISMATCH: the manifest promises the same "
                             "pixels or samples as the original, but the rebuilt data "
                             "has a different hash. Refusing.")
            def cannot_write(what, give, error=None):
                sys.exit(f"OUTPUT REFUSED: this {what} cannot be written as a "
                         f"{shown(out_path.suffix or 'file without a type')} file"
                         + (f" ({error})" if error else "") + f". Give a name ending in {give}.")
            if kind == "image":
                from PIL import Image
                import numpy as np
                mode = "RGB" if form is None else form.get("mode")
                if mode not in ("RGB", "RGBA"):
                    sys.exit("MANIFEST REFUSED: canonical_form.mode must be RGB or RGBA.")
                try:
                    # Only the formats this tool and the app write: a payload
                    # cannot pick another decoder by its content.
                    im = Image.open(p, formats=IMAGE_FORMATS).convert(mode)
                except Exception as e:
                    sys.exit(f"PAYLOAD REFUSED: not a WebP, PNG or JPEG image ({e}).")
                if form is not None and (form.get("width"), form.get("height")) != im.size:
                    sys.exit("PAYLOAD REFUSED: the picture is "
                             f"{im.size[0]} x {im.size[1]}; its manifest says "
                             f"{shown(form.get('width'))} x {shown(form.get('height'))}.")
                keeps_its_promise(sha_bytes(np.asarray(im).tobytes()) == m.get("canonical_sha256"))
                try:
                    profile = im.info.get("icc_profile")
                    im.save(made, **({"icc_profile": profile} if profile else {}))
                except (OSError, ValueError, KeyError) as e:
                    cannot_write("picture", ".png", e)
            elif kind == "audio":
                demuxer = AUDIO_DEMUXERS.get(m["payload_ext"].lower())
                if demuxer is None:
                    sys.exit("PAYLOAD REFUSED: unknown audio payload type "
                             f"{m['payload_ext']!r}.")
                # The demuxer is fixed by the payload type, so a payload
                # cannot pose as a playlist that pulls in other files.
                plain = tmp / "plain.wav"
                try:
                    if form is None:
                        run(["ffmpeg", "-y", "-f", demuxer, "-i", str(p), "-ac", "1", str(plain)])
                        with wave.open(str(plain)) as w:
                            keeps_its_promise(sha_bytes(w.readframes(w.getnframes()))
                                              == m.get("canonical_sha256"))
                    else:
                        channels, rate = form.get("channels"), form.get("sample_rate")
                        for value, top in ((channels, 64), (rate, 768000)):
                            if not isinstance(value, int) or isinstance(value, bool) \
                                    or not 1 <= value <= top:
                                sys.exit("MANIFEST REFUSED: canonical_form must give "
                                         "channels (1-64) and sample_rate (1-768000).")
                        held = [st.get("channels") for st in probe_streams(p, demuxer)
                                if st.get("codec_type") == "audio"]
                        if held[:1] != [channels]:
                            sys.exit("PAYLOAD REFUSED: the sound has "
                                     f"{shown(held[0]) if held else 'no'} channel(s); "
                                     f"its manifest says {channels}.")
                        keeps_its_promise(sha_bytes(sound_samples(p, rate, channels, demuxer)
                                                    .tobytes()) == m.get("canonical_sha256"))
                        # every channel and the sample rate of the original come back
                        run(["ffmpeg", "-y", "-f", demuxer, "-i", str(p), "-map", "0:a:0",
                             "-c:a", "pcm_s16le", "-ar", str(rate), "-ac", str(channels),
                             str(plain)])
                except subprocess.CalledProcessError:
                    sys.exit("PAYLOAD REFUSED: the audio payload could not be decoded.")
                if made.suffix.lower() == ".wav":
                    shutil.copy(plain, made)
                else:
                    try:
                        run(["ffmpeg", "-y", "-i", str(plain), str(made)])
                    except subprocess.CalledProcessError:
                        cannot_write("sound", ".wav")
            else:
                # Re-encoded video is handed back as stored. It never has the
                # same frames as the original, and a promise that cannot be
                # checked here is not accepted.
                if form is not None and promised:
                    sys.exit("MANIFEST REFUSED: a video payload cannot promise "
                             "the same frames as the original.")
                shutil.copy(p, made)
            exact_now = False           # a new file, whatever it holds
        if as_bytes and claims_exact and not exact_now:
            sys.exit("RECONSTRUCTION MISMATCH: the manifest promises an exact "
                     "copy, but the rebuilt data has a different hash. Refusing.")
        shutil.move(str(made), str(out_path))
    return m, out_path, exact_now

def show_table(src, kind, cands):
    orig = Path(src).stat().st_size
    print(f"{Path(src).name}  ({kind}, {orig:,} bytes)")
    tried = lambda c: "not_tried" not in c.get("checks", {})
    for c in sorted(cands, key=lambda c: (not tried(c), len(c["data"]))):
        if not tried(c):
            print(f"  {c['strategy']:24} not tried: {c['checks']['not_tried']}")
            continue
        gate = "PASS" if c["passes_gate"] else "fail gate"
        q = "exact" if c["exact"] else "lossless" if c.get("canonical_exact") else \
            f"{c['quality_db']} dB" + (
            f" seg>={c['segment_min_db']}" if c.get("segment_min_db") is not None else "")
        ratio = orig / len(c["data"]) if c["data"] else 0
        print(f"  {c['strategy']:24} {len(c['data']):>10,} bytes  "
              f"x{ratio:<8.2f} {q:10} {gate}")

# Outside programs this tool starts. All of them are needed: the set of
# candidates is fixed, so a missing one is an error and is never skipped.
PROGRAMS = ("ffmpeg", "ffprobe", "zstd", "xz", "openssl")

def main():
    """The command line. A file that is not there, a file that is no
    container, or an outside program that is missing or fails gives one
    clear line and exit code 1, not a traceback."""
    try:
        _main()
    except FileNotFoundError as e:
        if e.filename in PROGRAMS and shutil.which(e.filename) is None:
            sys.exit(f"kp26shrink: the program {e.filename} is needed for "
                     "this and is not installed.")
        sys.exit(f"kp26shrink: no such file: {shown(e.filename)}")
    except ImportError as e:
        sys.exit(f"kp26shrink: the Python package {shown(e.name)} is needed "
                 "for this and is not installed.")
    except NotAContainer:
        sys.exit("kp26shrink: this file is not a .kp26 container.")
    except LayoutError as e:
        sys.exit(f"kp26shrink: this file does not have the layout of a "
                 f".kp26 container: {e}.")
    except subprocess.CalledProcessError as e:
        program = e.cmd[0] if isinstance(e.cmd, (list, tuple)) and e.cmd else e.cmd
        said = e.stderr.decode("utf-8", "replace") if isinstance(e.stderr, bytes) \
            else (e.stderr or "")
        last = (said.strip().splitlines() or [""])[-1][:200]
        sys.exit(f"kp26shrink: {shown(program)} stopped with an error "
                 f"(exit code {e.returncode})" + (f": {last!r}" if last else "."))
    except OSError as e:
        sys.exit(f"kp26shrink: cannot use {shown(e.filename)}: {e.strerror}")

def _main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("pack", "try"):
        p = sub.add_parser(name)
        p.add_argument("file", nargs="+" if name == "pack" else None)
        # a recipe is packed, it has no candidates to try
        p.add_argument("--mode", default="small", choices=["exact", "small", "tiny"]
                       + (["regenerative"] if name == "pack" else []))
        p.add_argument("--profile", choices=list(PROFILES), default="smallest")
        p.add_argument("--max-seconds", type=float,
                       help="hard constraint: max encode seconds per candidate")
        p.add_argument("--min-quality", type=float,
                       help="hard constraint: minimum quality dB")
        p.add_argument("--hardware", choices=list(HARDWARE_PROFILES),
                       help="hardware profile (sets max-seconds budget)")
        if name == "pack": p.add_argument("-o", "--out")
    p = sub.add_parser("unpack"); p.add_argument("file"); p.add_argument("-o", "--out")
    p = sub.add_parser("info"); p.add_argument("file")
    p = sub.add_parser("verify"); p.add_argument("file")
    p = sub.add_parser("keygen"); p.add_argument("key"); p.add_argument("pub")
    p = sub.add_parser("inspect"); p.add_argument("file")
    p = sub.add_parser("sign"); p.add_argument("file")
    p.add_argument("--key", required=True); p.add_argument("--pub")
    a = ap.parse_args()
    if a.cmd == "try":
        kind, cands = evaluate(a.file, a.mode); show_table(a.file, kind, cands)
    elif a.cmd == "pack":
        # a limit that was typed counts, also when it is 0
        budget = a.max_seconds if a.max_seconds is not None else (
            HARDWARE_PROFILES[a.hardware] if a.hardware else None)
        if a.mode == "regenerative":
            out = a.out or (Path(a.file[0]).stem + ".kp26")
            m = pack_recipe(a.file[0], out)
            print(f"packed recipe {m['original_name']}: regenerates "
                  f"{m['original_bytes']:,} bytes from {m['payload_bytes']} "
                  f"(x{m['shrink_ratio']}) -> {out}")
        elif len(a.file) > 1 or Path(a.file[0]).is_dir():
            out = a.out or "bundle.kp26"
            m = pack_bundle(a.file, a.mode, out, a.profile, budget, a.min_quality)
            for i in m["items"]:
                print(f"  {i['original_name']}: {i['original_bytes']:,} -> "
                      f"{i['payload_bytes']:,} bytes (x{i['shrink_ratio']}) via "
                      f"{i['strategy']}, {packed_as(i)}")
            print(f"packed bundle: {m['original_bytes']:,} -> {m['payload_bytes']:,} "
                  f"bytes (x{m['shrink_ratio']}) -> {out}")
        else:
            out = a.out or (Path(a.file[0]).stem + ".kp26")
            m = pack(a.file[0], a.mode, out, a.profile, budget, a.min_quality)
            print(f"packed {m['original_name']}: {m['original_bytes']:,} -> "
                  f"{m['payload_bytes']:,} bytes (x{m['shrink_ratio']}) via "
                  f"{m['strategy']}, {packed_as(m)} -> {out}")
            for line in m.get("reductions", []):
                print(f"  not carried: {line}")
    elif a.cmd == "unpack":
        res = unpack(a.file, a.out)
        if res[0].get("format") in ("kp26shrink-bundle/1", "kp26shrink-bundle/2"):
            m, out_dir, results = res
            for item, out, exact_now in results:
                print(f"  {shown(item['original_name'])} -> {out} "
                      f"(seal OK, {came_back(item, exact_now)}, "
                      f"strategy {shown(item.get('strategy'))})")
            print(f"unpacked bundle -> {out_dir}/")
        else:
            m, out, exact_now = res
            print(f"unpacked -> {out}  (seal OK, {came_back(m, exact_now)}, "
                  f"strategy was {shown(m.get('strategy'))})")
            reductions = m.get("reductions")
            for line in reductions if isinstance(reductions, list) else []:
                print(f"  not carried: {shown(line)}")
    elif a.cmd == "inspect":
        try:
            report = inspect_container(a.file)
        except LayoutError:
            raise                   # said by main(), like for every command
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            sys.exit(f"INSPECT FAILED: {e}")
        print(json.dumps(report, indent=2))
    elif a.cmd == "keygen":
        kid = keygen(a.key, a.pub)
        print(f"Ed25519 keypair written: {a.key} (private, keep secret) "
              f"{a.pub} (public) key_id={kid}")
    elif a.cmd == "sign":
        sig = sign_container(a.file, a.key, a.pub)
        print(f"signed {a.file} Ed25519 key_id={sig['key_id']}")
    elif a.cmd == "verify":
        try:
            report = verify_container(a.file)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            sys.exit(f"VERIFY FAILED: {e}")
        print(f"verify OK: {a.file} format={shown(report['format'])} "
              f"integrity_file={report['integrity_file']} "
              f"merkle_root={report.get('merkle_root', 'n/a (v1 container)')}")
    elif a.cmd == "info":
        c = Container(a.file)       # the layout is checked; the seal is not
        if "manifest.json" not in c.names:
            sys.exit("INFO FAILED: no manifest.json in this file.")
        raw = c.read("manifest.json")
        try:    # printed as JSON text again, so control codes arrive escaped
            print(json.dumps(json.loads(raw), indent=2))
        except ValueError:
            sys.exit("INFO FAILED: manifest.json is not valid JSON.")

if __name__ == "__main__":
    main()
