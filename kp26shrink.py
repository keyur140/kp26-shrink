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
import argparse, hashlib, io, json, math, re, shutil, subprocess, sys, tempfile, time, wave, zipfile
from pathlib import Path

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff"}
AUDIO_EXT = {".wav", ".flac", ".mp3", ".opus", ".ogg", ".m4a", ".aac"}
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
VERSION = "0.5.2-intelligent"  # multi-objective optimiser, hardware profiles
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
                   "brotli-11")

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
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_STORED) as z:
        z.writestr("manifest.json", mbytes)
        for name, data in payloads.items():
            z.writestr(name, data)
        z.writestr("integrity.json", canonical_json(integrity))
    return manifest

def verify_container(container):
    """Verify integrity.json (if present), manifest hash, Merkle root and
    every payload hash named in the manifest. Returns a report dict;
    raises ValueError on any mismatch. v1 containers (no integrity.json)
    are verified by payload hash only and reported as such."""
    with zipfile.ZipFile(container) as z:
        names = z.namelist()
        if len(names) > 10_000:
            raise ValueError("too many entries")
        if len(set(names)) != len(names):
            raise ValueError("duplicate entry names")
        total_extracted = 0
        for info in z.infolist():
            if info.filename.startswith("/") or ".." in Path(info.filename).parts:
                raise ValueError(f"path traversal entry {info.filename!r}")
            if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                raise ValueError(f"symlink entry {info.filename!r}")
            total_extracted += info.file_size
        # Same hostile limits as the independent verifier, enforced at
        # the unpack boundary itself.
        if total_extracted > 4 * 1024**3:
            raise ValueError("extracted size exceeds 4 GiB limit")
        container_size = Path(container).stat().st_size
        if container_size and total_extracted / container_size > 10_000:
            raise ValueError("decompression ratio exceeds 10000x (possible bomb)")
        mbytes = z.read("manifest.json")
        m = json.loads(mbytes)
        check_manifest_names(m)
        report = {"format": m.get("format"), "entries": names,
                  "integrity_file": "integrity.json" in names, "ok": False}
        if report["integrity_file"]:
            integ = json.loads(z.read("integrity.json"))
            actual = {n: sha_bytes(z.read(n)) for n in names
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
            with zipfile.ZipFile(container) as zz:
                payload = zz.read(payload_name)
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
    with zipfile.ZipFile(container) as z:
        entries = {n: z.read(n) for n in z.namelist()}
    if "manifest.json" not in entries:
        sys.exit("cannot sign: no manifest.json")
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
    with zipfile.ZipFile(tmp_out, "w", zipfile.ZIP_STORED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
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
    with zipfile.ZipFile(container) as z:
        m = json.loads(z.read("manifest.json"))
        names = z.namelist()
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
    data = Path(path).read_bytes()[:64]
    if data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff" \
            or data[:4] == b"RIFF" and data[8:12] == b"WEBP" \
            or data[:6] in (b"GIF87a", b"GIF89a") or data[:2] == b"BM":
        return "image"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE" or data[:4] == b"fLaC" \
            or data[:3] == b"ID3" or data[:4] == b"OggS":
        return "audio"
    if data[4:8] in (b"ftyp", b"moov", b"mdat") or data[:4] == b"\x1aE\xdf\xa3" \
            or data[:4] == b"RIFF" and data[8:12] == b"AVI ":
        return "video"
    # Known extension next (ffprobe happily calls plain text "video").
    by_ext = kind_of(path)
    if by_ext != "file":
        return by_ext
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
def image_candidates(src, mode, tmp):
    from PIL import Image
    import numpy as np
    im = Image.open(src).convert("RGB"); orig = np.asarray(im)
    cands = [("webp-lossless", "WEBP", dict(lossless=True), "webp"),
             ("png", "PNG", {}, "png")]
    if mode in ("small", "tiny"):
        q = 80 if mode == "small" else 55
        cands += [(f"webp-q{q}", "WEBP", dict(quality=q), "webp"),
                  (f"jpeg-q{q+5}", "JPEG", dict(quality=q + 5), "jpg")]
    out = []
    for name, fmt, kw, ext in cands:
        buf = io.BytesIO(); im.save(buf, format=fmt, **kw); data = buf.getvalue()
        recon = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))
        exact = bool(np.array_equal(recon, orig))
        seg = None
        if not exact:  # worst 4x4 tile: averages must not hide local damage
            h, w = orig.shape[:2]
            tiles = [psnr(orig[y:y + max(1, h // 4), x:x + max(1, w // 4)],
                          recon[y:y + max(1, h // 4), x:x + max(1, w // 4)])
                     for y in range(0, h, max(1, h // 4))
                     for x in range(0, w, max(1, w // 4))]
            seg = round(min(t for t in tiles if t != float("inf")), 2) \
                if any(t != float("inf") for t in tiles) else None
        out.append(dict(strategy=name, ext=ext, data=data, exact=exact,
                        quality_db=None if exact else round(psnr(orig, recon), 2),
                        segment_min_db=seg,
                        canonical_sha=sha_bytes(orig.tobytes())))
    return out

def audio_candidates(src, mode, tmp):
    import numpy as np
    wav = tmp / "orig.wav"
    run(["ffmpeg", "-y", "-i", str(src), "-ac", "1", str(wav)])
    with wave.open(str(wav)) as w:
        sr, n = w.getframerate(), w.getnframes()
        orig = np.frombuffer(w.readframes(n), dtype=np.int16)
    specs = [("flac-lossless", "flac", [], "flac")]
    if mode in ("small", "tiny"):
        br = "48k" if mode == "small" else "16k"
        specs += [(f"opus-{br}", "libopus", ["-b:a", br], "opus"),
                  ("mp3-64k", "libmp3lame", ["-b:a", "64k"], "mp3")]
    out = []
    for name, codec, extra, ext in specs:
        enc = tmp / f"cand.{ext}"
        run(["ffmpeg", "-y", "-i", str(wav), "-c:a", codec, *extra, str(enc)])
        dec = tmp / "dec.wav"
        run(["ffmpeg", "-y", "-i", str(enc), "-ar", str(sr), "-ac", "1", str(dec)])
        with wave.open(str(dec)) as w:
            got = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        m = min(len(got), len(orig))
        exact = bool(len(got) == len(orig) and np.array_equal(got, orig))
        err = orig[:m].astype(np.float64) - got[:m].astype(np.float64)
        snr = None if exact or not np.any(err) else round(
            10 * math.log10(np.mean(orig[:m].astype(np.float64) ** 2) / np.mean(err ** 2)), 2)
        seg = None
        if snr is not None:  # worst 1-second segment
            vals = []
            for i in range(0, m, sr):
                e, o = err[i:i + sr], orig[i:i + sr].astype(np.float64)
                if np.any(e) and np.any(o):
                    vals.append(10 * math.log10(np.mean(o ** 2) / np.mean(e ** 2)))
            seg = round(min(vals), 2) if vals else None
        out.append(dict(strategy=name, ext=ext, data=enc.read_bytes(), exact=exact,
                        quality_db=snr, segment_min_db=seg,
                        canonical_sha=sha_bytes(orig.tobytes())))
    return out

def _stream_durations(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,duration,width,height", "-of", "json",
                        str(path)], capture_output=True, text=True)
    try:
        streams = json.loads(r.stdout).get("streams", [])
    except Exception:
        return {}
    out = {}
    for st in streams:
        if st.get("duration"):
            out[st["codec_type"]] = float(st["duration"])
        if st["codec_type"] == "video":
            out["width"], out["height"] = st.get("width"), st.get("height")
    return out

def video_candidates(src, mode, tmp):
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a",
                            "-show_entries", "stream=index", "-of", "csv=p=0", str(src)],
                           capture_output=True, text=True).stdout.strip()
    has_audio = bool(probe)
    # Phone videos often carry a bogus r_frame_rate (e.g. 120) while really
    # averaging ~30 fps. Encoding/PSNR without fps normalisation misaligns
    # frames and the gate refuses good encodes (real crowd video,
    # 2026-12-24: >40 dB once normalised, gate-failed before).
    fps_probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=avg_frame_rate", "-of", "csv=p=0", str(src)],
        capture_output=True, text=True).stdout.strip()
    fps = 30
    if "/" in fps_probe:
        num, den = fps_probe.split("/")
        if int(den):
            fps = max(1, round(int(num) / int(den)))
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
    out = []
    for name, codec, extra, audio_args, ext in specs:
        enc = tmp / f"cand_{name.replace('+','_')}.{ext}"
        t0 = time.monotonic()
        try:
            # Speed gate: a strategy that takes >240s on one file is recorded
            # as a failed candidate, not allowed to hang the toolkit.
            subprocess.run(["ffmpeg", "-y", "-i", str(src), "-vf", f"fps={fps}",
                            "-c:v", codec, *extra, *audio_args, str(enc)],
                           check=True, capture_output=True, timeout=240)
        except subprocess.TimeoutExpired:
            out.append(dict(strategy=name + " (timeout>240s)", ext=ext, data=b"",
                            exact=False, quality_db=None, segment_min_db=None,
                            encode_seconds=round(time.monotonic() - t0, 2),
                            canonical_sha=sha_file(src)))
            continue
        encode_seconds = round(time.monotonic() - t0, 2)
        stats = tmp / f"psnr_{name.replace('+','_')}.log"
        r = subprocess.run(["ffmpeg", "-i", str(enc), "-i", str(src),
                            "-filter_complex",
                            f"[0:v]fps={fps}[a];[1:v]fps={fps}[b];"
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
        # A/V sync + geometry checks: duration drift and resolution.
        orig_d, enc_d = _stream_durations(src), _stream_durations(enc)
        drift_ms = None
        if has_audio and "audio" in orig_d and "audio" in enc_d \
                and "video" in orig_d and "video" in enc_d:
            drift_ms = round(abs((enc_d["audio"] - enc_d["video"]) -
                                 (orig_d["audio"] - orig_d["video"])) * 1000, 1)
        checks = {"fps_normalised": fps, "av_drift_ms": drift_ms,
                  "resolution_match": (orig_d.get("width"), orig_d.get("height"))
                  == (enc_d.get("width"), enc_d.get("height")),
                  "worst_frame_db": worst}
        out.append(dict(strategy=name, ext=ext, data=enc.read_bytes(),
                        exact=False,    # a re-encoded video is never the same file
                        quality_db=q, segment_min_db=seg,
                        encode_seconds=encode_seconds, checks=checks,
                        canonical_sha=sha_file(src)))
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
        t0 = time.monotonic()
        add("brotli-11", "br", brotli.compress(data, quality=11),
            time.monotonic() - t0)
    except ImportError:
        pass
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
HARDWARE_PROFILES = {
    # name: (candidate budget multiplier note, max encode seconds per candidate)
    "mobile-low-power": 60, "desktop": 240, "workstation": 600,
    "server": 1200, "edge-constrained": 30,
}

def pareto_frontier(cands):
    """Non-dominated passing candidates over (bytes, -quality, seconds)."""
    passing = [c for c in cands if c["passes_gate"]]
    def key(c):
        return (len(c["data"]), -(c["quality_db"] or 60),
                c.get("encode_seconds") or 0)
    front = []
    for c in passing:
        kc = key(c)
        if not any(all(a <= b for a, b in zip(key(o), kc)) and
                   any(a < b for a, b in zip(key(o), kc))
                   for o in passing if o is not c):
            front.append(c["strategy"])
    return front

def select_best(cands, profile="smallest", max_seconds=None, min_quality=None):
    passing = [c for c in cands if c["passes_gate"]]
    # Hard constraints are hard: if nothing satisfies them, selection
    # fails (None) and packing refuses — never silently relax them.
    if max_seconds is not None:
        passing = [c for c in passing
                   if (c.get("encode_seconds") or 0) <= max_seconds]
    if min_quality is not None:
        passing = [c for c in passing
                   if c["exact"] or (c["quality_db"] or 0) >= min_quality]
    if not passing:
        return None
    if profile == "quality":
        return max(passing, key=lambda c: (c["exact"],
                                           c["quality_db"] or 999,
                                           -len(c["data"])))
    if profile == "fast":
        return min(passing, key=lambda c: (c.get("encode_seconds") or 0,
                                           len(c["data"])))
    if profile == "balanced":
        # smallest among candidates within 3 dB of the best quality
        cap = lambda c: min(c["quality_db"] or 60, 60)
        best_q = max(cap(c) for c in passing)
        near = [c for c in passing if cap(c) >= best_q - 3]
        return min(near, key=lambda c: len(c["data"]))
    return min(passing, key=lambda c: len(c["data"]))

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
            fn = {"image": image_candidates, "audio": audio_candidates,
                  "video": video_candidates, "file": file_candidates}[kind]
            cands = fn(src, mode, tmp)
            # Never-grow guarantee: storing the original untouched is always
            # a candidate, so the payload can never exceed the original size.
            if kind != "file" and Path(src).exists():
                data = Path(src).read_bytes()
                cands.append(dict(strategy="stored-raw", ext=own_ext,
                                  data=data, exact=True, quality_db=None,
                                  segment_min_db=None, encode_seconds=0.0,
                                  checks={}, canonical_sha=sha_bytes(data)))
    floor = FLOORS[mode]
    for c in cands:
        c.setdefault("segment_min_db", None)
        c.setdefault("encode_seconds", None)
        c.setdefault("checks", {})
        seg = c["segment_min_db"]
        drift = c["checks"].get("av_drift_ms")
        c["passes_gate"] = c["exact"] or (
            floor is not None and c["quality_db"] is not None
            and c["quality_db"] >= floor
            and (seg is None or seg >= floor - SEGMENT_TOLERANCE_DB)
            and (drift is None or drift <= MAX_AV_DRIFT_MS)
            and c["checks"].get("resolution_match", True))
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
    keys = ("strategy", "exact", "quality_db", "segment_min_db",
            "encode_seconds", "passes_gate", "checks", "gate")
    return [{k: c.get(k) for k in keys} | {"bytes": len(c["data"])}
            for c in cands]

def decision_explanation(best, cands, orig_bytes, mode):
    passing = [c for c in cands if c["passes_gate"]]
    pct = round(100 * (1 - len(best["data"]) / orig_bytes), 1) if orig_bytes else 0
    q = "exact reconstruction" if best["exact"] else \
        f"{best['quality_db']} dB average" + (
            f", worst segment {best['segment_min_db']} dB"
            if best.get("segment_min_db") is not None else "")
    return (f"{best['strategy']} selected in {mode} mode: smallest of "
            f"{len(passing)} passing candidate(s), {pct}% smaller than the "
            f"original, {q}. Failed candidates are recorded, not hidden.")

def pack_bundle(sources, mode, out_path, profile='smallest'):
    """One sealed container for many files (a folder / single input bundle)."""
    files = []
    for s in sources:
        s = Path(s)
        files += sorted(p for p in s.rglob("*") if p.is_file()) if s.is_dir() else [s]
    items, payloads = [], {}
    for f in files:
        packable_name(f)
    for i, f in enumerate(files):
        kind, cands = evaluate(f, mode)
        best = select_best(cands, profile)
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
            "exact_reconstruction": best["exact"], "quality_db": best["quality_db"],
            "shrink_ratio": shrink_ratio(f.stat().st_size, len(best["data"])),
            "profile": profile, "contract": preservation_contract(mode),
            "content_analysis": content_analysis(f, kind),
            "decision": decision_explanation(best, cands, f.stat().st_size, mode),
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
    best = select_best(cands, profile, max_seconds, min_quality)
    if best is None:
        sys.exit(f"No strategy passed the {mode} gate for {src.name}; nothing stored.")
    manifest = {
        "format": "kp26shrink/2", "original_name": src.name, "kind": kind,
        "mode": mode, "original_bytes": src.stat().st_size,
        "original_sha256": sha_file(src), "canonical_sha256": best["canonical_sha"],
        "strategy": best["strategy"], "payload_ext": best["ext"],
        "payload_bytes": len(best["data"]), "payload_sha256": sha_bytes(best["data"]),
        "exact_reconstruction": best["exact"], "quality_db": best["quality_db"],
        "shrink_ratio": shrink_ratio(src.stat().st_size, len(best["data"])),
        "segment_min_db": best.get("segment_min_db"),
        "encode_seconds": best.get("encode_seconds"),
        "checks": best.get("checks", {}),
        "profile": profile, "contract": preservation_contract(mode),
        "content_analysis": content_analysis(src, kind),
        "decision": decision_explanation(best, cands, src.stat().st_size, mode),
        "pareto_frontier": pareto_frontier(cands),
        "all_candidates": candidate_summary(cands),
    }
    return write_container(out_path, manifest,
                           {f"payload.{best['ext']}": best["data"]})

def unpack_bundle(container, out_dir):
    out_dir = Path(out_dir or (Path(container).stem + "_back"))
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(container) as z, tempfile.TemporaryDirectory() as td:
        m = json.loads(z.read("manifest.json"))
        results, taken = [], set()
        for n, item in enumerate(m["items"]):
            payload = z.read(item.get("payload") or
                             f"payload.{item['payload_ext']}")
            if sha_bytes(payload) != item["payload_sha256"]:
                sys.exit(f"SEAL BROKEN for {item['original_name']!r}. Refusing.")
            single = {"format": "kp26shrink/2", **item,
                          "payload": f"payload.{item['payload_ext']}"}
            # The temporary container is numbered: it never takes a name
            # from the manifest, and it lives outside the output folder.
            tmp_c = Path(td) / f"item_{n}.kp26"
            with zipfile.ZipFile(tmp_c, "w", zipfile.ZIP_STORED) as zz:
                zz.writestr("manifest.json", json.dumps(single))
                zz.writestr(f"payload.{item['payload_ext']}", payload)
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

def unpack(container, out_path, derived=False, taken=None):
    """Drive a container back to a file. `out_path` given by the caller is
    used exactly as given. With no `out_path` the name is derived as
    '<stem>_back<type>' in the current folder; `derived=True` says the
    caller derived it the same way (bundles do)."""
    try:
        verify_container(container)
    except (ValueError, KeyError, TypeError, zipfile.BadZipFile) as e:
        sys.exit(f"SEAL BROKEN: {e}. Refusing.")
    with zipfile.ZipFile(container) as z:
        m = json.loads(z.read("manifest.json"))
        if m.get("format") in ("kp26shrink-bundle/1", "kp26shrink-bundle/2"):
            return unpack_bundle(container, out_path)
        payload = z.read(f"payload.{m['payload_ext']}")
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
            try:
                data = decompress_file(strategy, payload, declared)
            except Exception as e:
                sys.exit(f"PAYLOAD REFUSED: {e}.")
            made.write_bytes(data)
            exact_now = sha_bytes(data) == m["original_sha256"]
        elif kind == "image":
            from PIL import Image
            import numpy as np
            try:
                # Only the formats this tool and the app write: a payload
                # cannot pick another decoder by its content.
                im = Image.open(p, formats=IMAGE_FORMATS).convert("RGB")
            except Exception as e:
                sys.exit(f"PAYLOAD REFUSED: not a WebP, PNG or JPEG image ({e}).")
            im.save(made)
            exact_now = sha_bytes(np.asarray(im).tobytes()) == m.get("canonical_sha256")
        elif kind == "audio":
            demuxer = AUDIO_DEMUXERS.get(m["payload_ext"].lower())
            if demuxer is None:
                sys.exit("PAYLOAD REFUSED: unknown audio payload type "
                         f"{m['payload_ext']!r}.")
            try:
                # The demuxer is fixed by the payload type, so a payload
                # cannot pose as a playlist that pulls in other files.
                run(["ffmpeg", "-y", "-f", demuxer, "-i", str(p), "-ac", "1", str(made)])
            except subprocess.CalledProcessError:
                sys.exit("PAYLOAD REFUSED: the audio payload could not be decoded.")
            with wave.open(str(made)) as w:
                exact_now = sha_bytes(w.readframes(w.getnframes())) == m.get("canonical_sha256")
        else:
            # Re-encoded video is handed back as stored. Whether it is exact
            # was measured when it was packed; it cannot be measured again
            # here without the original, so the declared value is reported.
            shutil.copy(p, made); exact_now = claims_exact
        if claims_exact and not exact_now:
            sys.exit("RECONSTRUCTION MISMATCH: the manifest promises an exact "
                     "copy, but the rebuilt data has a different hash. Refusing.")
        shutil.move(str(made), str(out_path))
    return m, out_path, exact_now

def show_table(src, kind, cands):
    orig = Path(src).stat().st_size
    print(f"{Path(src).name}  ({kind}, {orig:,} bytes)")
    for c in sorted(cands, key=lambda c: len(c["data"])):
        gate = "PASS" if c["passes_gate"] else "fail gate"
        q = "exact" if c["exact"] else f"{c['quality_db']} dB" + (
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
    except zipfile.BadZipFile:
        sys.exit("kp26shrink: this file is not a .kp26 container.")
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
        p.add_argument("--mode", choices=["exact", "small", "tiny", "regenerative"],
                       default="small")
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
        if a.mode == "regenerative":
            out = a.out or (Path(a.file[0]).stem + ".kp26")
            m = pack_recipe(a.file[0], out)
            print(f"packed recipe {m['original_name']}: regenerates "
                  f"{m['original_bytes']:,} bytes from {m['payload_bytes']} "
                  f"(x{m['shrink_ratio']}) -> {out}")
        elif len(a.file) > 1 or Path(a.file[0]).is_dir():
            out = a.out or "bundle.kp26"
            m = pack_bundle(a.file, a.mode, out, a.profile)
            for i in m["items"]:
                print(f"  {i['original_name']}: {i['original_bytes']:,} -> "
                      f"{i['payload_bytes']:,} bytes (x{i['shrink_ratio']}) via "
                      f"{i['strategy']}, exact={i['exact_reconstruction']}, "
                      f"quality={i['quality_db']} dB")
            print(f"packed bundle: {m['original_bytes']:,} -> {m['payload_bytes']:,} "
                  f"bytes (x{m['shrink_ratio']}) -> {out}")
        else:
            out = a.out or (Path(a.file[0]).stem + ".kp26")
            budget = a.max_seconds or (HARDWARE_PROFILES[a.hardware] if a.hardware else None)
            m = pack(a.file[0], a.mode, out, a.profile, budget, a.min_quality)
            print(f"packed {m['original_name']}: {m['original_bytes']:,} -> "
                  f"{m['payload_bytes']:,} bytes (x{m['shrink_ratio']}) via "
                  f"{m['strategy']}, exact={m['exact_reconstruction']}, "
                  f"quality={m['quality_db']} dB -> {out}")
    elif a.cmd == "unpack":
        res = unpack(a.file, a.out)
        if res[0].get("format") in ("kp26shrink-bundle/1", "kp26shrink-bundle/2"):
            m, out_dir, results = res
            for item, out, exact_now in results:
                print(f"  {shown(item['original_name'])} -> {out} "
                      f"(seal OK, exact: {exact_now}, "
                      f"strategy {shown(item.get('strategy'))})")
            print(f"unpacked bundle -> {out_dir}/")
        else:
            m, out, exact_now = res
            print(f"unpacked -> {out}  (seal OK, exact reconstruction: {exact_now}, "
                  f"strategy was {shown(m.get('strategy'))})")
    elif a.cmd == "inspect":
        print(json.dumps(inspect_container(a.file), indent=2))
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
        except (ValueError, KeyError, TypeError, AttributeError,
                zipfile.BadZipFile) as e:
            sys.exit(f"VERIFY FAILED: {e}")
        print(f"verify OK: {a.file} format={shown(report['format'])} "
              f"integrity_file={report['integrity_file']} "
              f"merkle_root={report.get('merkle_root', 'n/a (v1 container)')}")
    elif a.cmd == "info":
        with zipfile.ZipFile(a.file) as z:
            try:
                raw = z.read("manifest.json")
            except KeyError:
                sys.exit("INFO FAILED: no manifest.json in this file.")
        try:    # printed as JSON text again, so control codes arrive escaped
            print(json.dumps(json.loads(raw), indent=2))
        except ValueError:
            sys.exit("INFO FAILED: manifest.json is not valid JSON.")

if __name__ == "__main__":
    main()
