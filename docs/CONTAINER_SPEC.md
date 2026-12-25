# .kp26 Container Specification v2

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X · CC BY-NC-ND 4.0 (see ../LICENSE-DOCS.md)

Status: draft. The container layout is version 2 and has not changed
since engine v0.4.0-trust (2026-12-24). Independent verifier:
`kp26verify.py` (shares no code with the packer).

Rules added 2026-12-25 (engine 0.5.1, app 1.1.1): numbers in the canonical
manifest, names inside a container, declared sizes and promises, payload
decoders. Added the same day with engine 0.5.2: what an exact copy is.
The container layout itself is unchanged: every container made before
still verifies, unless it breaks one of these rules.

## Layout
A `.kp26` file is a ZIP archive (stored, no compression) containing:

| Entry | Required | Purpose |
|---|---|---|
| `manifest.json` | yes | Canonical JSON preservation contract + evidence |
| `payload.<ext>` or `payloads/<i>.<ext>` | yes | Stored asset(s) |
| `integrity.json` | v2 | Manifest hash, per-entry hashes, Merkle root |
| `signature.json` | optional | Ed25519 signature over manifest bytes |

## Canonical manifest
UTF-8 JSON, keys sorted, separators `,` and `:` with no spaces,
`ensure_ascii=false`. Same content → same bytes → same SHA-256.
Required fields: `format` (`kp26shrink/2` or `kp26shrink-bundle/2`),
`mode`, `contract`, `original_bytes`, `original_sha256`,
`payload_bytes`, `payload_sha256`, `strategy`,
`exact_reconstruction`, `quality_db`, `segment_min_db`,
`all_candidates` (failures included), `decision`, `tool_version`.

**Numbers are kept as their maker wrote them.** Canonical form is a rule
about the text of the manifest: key order, separators and string
escapes. The Python engine writes a whole-number measurement as `30.0`;
a JavaScript tool writes `30`. Each is canonical where it was written,
and the manifest hash covers the bytes either way. A verifier therefore
checks key order and separators without re-writing numbers in its own
style. The app does this from v1.1.1 (up to v1.1.0 it re-wrote them, and
so refused every container the engine made). Known limit: the two
Python tools still compare against Python's own number style. That
agrees with JavaScript for whole numbers and short decimals, which are
the only numbers the app writes, but a number in exponent form such as
`1e-7` would be refused.

## Integrity
`integrity.json`: `{format, manifest_sha256, entry_hashes, merkle_root}`.
Leaf = `SHA256(name + NUL + sha256hex(entry))`; pairs hashed
concatenated; odd leaf duplicated. `signature.json` is excluded from
entry hashes (it is added after signing the manifest).

## Authenticity
`signature.json`: `{algorithm: "Ed25519", signed: "manifest.json",
signature_hex, key_id}`. Integrity proves contents match the manifest;
the signature proves who committed to it. A hash check alone never
establishes authenticity.

## Preservation contract levels
- **Level 1 EXACT** — bit-identical; original SHA-256 must match. The
  payload is the file's own bytes, stored or losslessly compressed.
- **Level 2 PERCEPTUAL** — declared transformation; average +
  worst-segment quality floors; A/V drift and resolution checks.
- **Level 3 REGENERATIVE** — deterministic recipe; regenerated output
  hash-gated. Reproducibility classes R1 (same environment, identical
  bytes) … R0 (failed). See `docs/PRESERVATION_CONTRACTS.md`.
- **Level 4 SEMANTIC** — experimental research only; never claimed
  by this tool.

## Hostile-archive rules (verifier must refuse)
Path traversal (`..`, absolute paths), symlink entries, duplicate
entry names, >10,000 entries, extracted size over limit (default
4 GiB), decompression ratio >10,000×, malformed/non-canonical
manifest, unknown format, missing payload, any hash/Merkle mismatch,
invalid signature when a public key is supplied. Recipe parameters
are capped (counts, dimensions, duration, text length); recipes are
data for named deterministic generators, never arbitrary code.

## Names inside a container
Names written in a manifest or in a recipe are data from whoever made
the container. A tool that unpacks builds file names from them, so each
one must be ONE plain file name. A verifier must refuse the container
otherwise:

- `original_name` (of every item), `generated_filename` and a recipe's
  `filename`: text of 1 to 255 characters, with no `/` and no `\`, no
  drive prefix (a `:` as second character), not `.` or `..`, and no
  control characters.
- `payload_ext`: 1 to 16 ASCII letters or digits.

An unpacking tool never uses such a name as a path. With no output path
from the user it writes `<stem>_back<type>` in the current folder (in
the bundle's output folder for a bundle, numbering items that share a
name: `x_back.txt`, `x_back_2.txt`). A container can therefore not place
a file in another folder, and cannot replace a file whose name has no
`_back` in it. An output path given by the user is used exactly as given.

## Declared sizes and promises
A seal proves that the bytes are the ones their maker wrote. It does not
prove that what the manifest says about them is true, so a tool that
rebuilds a file checks these itself and refuses, writing nothing, when
one fails:

- `original_bytes` is a promise about the size of the rebuilt file. A
  tool stops decompressing as soon as the output passes it, so a few
  kilobytes cannot fill a disk or the memory of a phone. Whatever the
  manifest says, the Python engine stops at 4 GiB and the app at 2 GiB.
- A compressed payload that ends early is refused.
- `exact_reconstruction: true` is checked when the file is rebuilt. When
  the payload is the file's own bytes (strategy `stored-raw`, `zstd-19`,
  `xz-9`, `lzma-9`, `bz2-9`, `brotli-11`, or one that starts with
  `gzip`), the SHA-256 of the result must equal `original_sha256`: the
  same file comes back. Exact mode (Level 1) writes only such payloads.
  The engine does so from 0.5.2 on, and it measures the promise when it
  packs: each payload is undone again and compared before it may win.
  The app's Exact mode has always stored the file's own bytes.
- In small and tiny mode the engine may pick a lossless picture or sound
  format (`webp-lossless`, `png`, `flac-lossless`) and then also writes
  `exact_reconstruction: true`. There the words mean less: the decoded
  content equals `canonical_sha256` (the pixels as 8-bit RGB; the sound
  as one channel of 16-bit samples). The file itself is written anew,
  and what that reading leaves out is not kept: transparency, a second
  sound channel, tags. Known limit, listed in `ISSUES.md`.
- A container made in exact mode by engine 0.5.1 or older can hold such
  a re-encoded picture, sound or video (`h264-lossless+flac`). It still
  unpacks. For that video the promise was declared when packing and is
  not measured again when unpacking.
- The Python engine builds its output in a temporary folder and moves
  it to its final name only after these checks.

## Payload decoders
A payload is handed only to the decoder that its declared type names,
never to whatever a decoder library would guess from the content:

- byte strategies (`stored-raw`, `zstd-19`, `xz-9`, `lzma-9`, `bz2-9`,
  `brotli-11`, and `gzip…` as the app writes it) are undone as bytes,
  whatever `kind` says;
- picture payloads are opened as WebP, PNG or JPEG only;
- sound payloads are read by the FLAC, Ogg (Opus), MP3 or WAV reader
  that `payload_ext` names; any other sound type is refused.

A payload that is really a playlist, or any other format that can make
a decoder open further files, is refused for that reason.

## What the app opens
KP26 Shrink OS (the app) opens single-file containers (`kp26shrink/<n>`)
and checks every field of the manifest that it shows: text must be
text, sizes must be whole numbers, hashes must be 64 hex digits. It
restores `stored-raw` and `gzip` payloads itself. For any other strategy
it says so and points to `kp26shrink.py unpack`; a bundle is unpacked
with the Python engine. Nothing from a container is ever placed in the
page as markup.

## Compatibility
v1 containers (manifest + payload, no integrity.json) verify by
payload hash only and are reported as such.
