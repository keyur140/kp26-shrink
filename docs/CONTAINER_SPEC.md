# .kp26 Container Specification v2

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X · CC BY-NC-ND 4.0 (see ../LICENSE-DOCS.md)

Status: draft. The format is version 2: the entries of a container and
what they mean have not changed since engine v0.4.0-trust (2026-12-24).
Independent verifier: `kp26verify.py` (shares no code with the packer).

Rules added 2026-12-25 (engine 0.5.1, app 1.1.1): numbers in the canonical
manifest, names inside a container, declared sizes and promises, payload
decoders. Added the same day with engine 0.5.2: what an exact copy is.
Added with engine 0.5.3 and app 1.1.2: the one layout of the file
("Layout"), and the fields that say how much of the original comes back
("What comes back"). Every container that the engine or the app ever
wrote still verifies, unless it breaks one of these rules; the one known
case is a container with an entry of 2 GiB or more written by engine
0.5.2 or older (see "Layout").

## Entries
A `.kp26` file is a ZIP archive that contains:

| Entry | Required | Purpose |
|---|---|---|
| `manifest.json` | yes | Canonical JSON preservation contract + evidence |
| `payload.<ext>` or `payloads/<i>.<ext>` | yes | Stored asset(s) |
| `integrity.json` | v2 | Manifest hash, per-entry hashes, Merkle root |
| `signature.json` | optional | Ed25519 signature over manifest bytes |

## Layout
A ZIP archive can be read from its front, entry after entry, or from its
back, through the list at its end. A file can be built so that the two
ways find different entries, each set with a correct seal: one file, two
contents, depending on the program that opens it. A container therefore
has ONE layout, and a tool checks it before it believes anything else in
the file:

```
entry, entry, ...    from the first byte, each stored as it is
the list             exactly those entries, in the same order
the end record       22 bytes, and the file ends with it
```

A tool must refuse a file unless all of this holds:

- The first entry starts at byte 0. Each entry is a 30-byte header, its
  name, and its bytes. The next entry, or the list, starts at the byte
  after them. Nothing stands before, between or after the parts.
- Every entry is stored as it is: method 0, packed size equal to size,
  no flag bits, no extra field (so no data descriptor and no ZIP64).
- An entry name is 1 to 255 bytes of ASCII letters, digits, `.`, `_`
  and `-`, in parts joined by `/`. No part is `.` or `..`, and no name
  occurs twice.
- There are at most 10,000 entries, and the file is smaller than 4 GiB.
- The list (the ZIP central directory) has one record for each entry, in
  the same order. A record repeats what the entry's header says (version
  needed, flags, method, time, date, CRC-32, both sizes, the name) and
  points at that header. It has no extra field and no comment, names
  disk 0, and is not a symbolic link. Three fields of a record say
  nothing about the content and are not compared: the program that made
  the file, and the two attribute fields (apart from the mark of a
  symbolic link).
- The end record follows the list at once and ends the file. It has no
  comment, names one disk, and its counts, the size of the list and the
  place of the list describe exactly this file.
- The bytes of an entry match the CRC-32 in its header when it is read.

The engine and the app walk the file from its first byte; the second
checker (`kp26verify.py`) starts from the end record. All three must
come to the same answer for every file. The tests build the file that
shows two contents, more than fifty other departures from the layout,
and every single-byte change of a small container, and ask all three
each time (`tests/test_layout.py`).

The engine writes time 0 and the date 1 January 1980. Any time and date
are accepted, as long as the header and the list agree.

What this refuses that older tools accepted: a compressed entry, a
comment, an extra field, anything in front of the first entry or behind
the end record. Python's `zipfile`, which wrote every container up to
engine 0.5.2, and the app have always written this layout, with one
exception: `zipfile` adds ZIP64 fields to an entry of 2 GiB or more.
Such a container is refused now; pack the file again.

## Canonical manifest
UTF-8 JSON, keys sorted, separators `,` and `:` with no spaces,
`ensure_ascii=false`. Same content → same bytes → same SHA-256.
Required fields: `format` (`kp26shrink/2` or `kp26shrink-bundle/2`),
`mode`, `contract`, `original_bytes`, `original_sha256`,
`payload_bytes`, `payload_sha256`, `strategy`,
`exact_reconstruction`, `quality_db`, `segment_min_db`,
`all_candidates` (failures included), `decision`, `tool_version`.
Optional since engine 0.5.3 and app 1.1.2: `canonical_exact`,
`canonical_form`, `reductions`, `fallback_to_exact` (see "What comes
back").
Optional since app 1.3.2, written only for a file that was added on the
app's Advanced page: `advanced_settings`, an object with the settings
that count for that kind of file, and `original_modified_at`, the date
that the person wanted to keep, as ISO 8601 text in UTC. Both only say
something about the past. No tool acts on them.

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
  worst-segment quality floors; A/V drift and resolution checks; every
  sound channel kept. What the stored copy does not carry is listed in
  `reductions`.
- **Level 3 REGENERATIVE** — deterministic recipe; regenerated output
  hash-gated. Reproducibility classes R1 (same environment, identical
  bytes) … R0 (failed). See `docs/PRESERVATION_CONTRACTS.md`.
- **Level 4 SEMANTIC** — experimental research only; never claimed
  by this tool.

## Hostile-archive rules (verifier must refuse)
Any departure from the layout above, path traversal (`..`, absolute
paths), symlink entries, duplicate entry names, >10,000 entries, a file
of 4 GiB or more, extracted size over the limit the caller sets (default
4 GiB), malformed/non-canonical manifest, unknown format, missing
payload, any hash/Merkle mismatch, invalid signature when a public key
is supplied. Up to engine 0.5.2 a decompression ratio above 10,000× was
refused as well. Entries are stored as they are now, so the contents of
a container are never larger than the file, and that rule has nothing
left to catch. A payload that grows when it is decoded is bounded by
"Declared sizes and promises". Recipe parameters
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
  `xz-9`, `lzma-9`, `bz2-9`, `brotli-11`, `jxl-jpeg` (a JPEG repacked
  losslessly with JPEG XL by the Python tool), or one that starts with
  `gzip`), the SHA-256 of the result must equal `original_sha256`: the
  same file comes back. Exact mode (Level 1) writes only such payloads.
  The engine does so from 0.5.2 on, and it measures the promise when it
  packs: each payload is undone again and compared before it may win.
  The app's Exact mode has always stored the file's own bytes.
- `canonical_exact: true` is checked the same way against
  `canonical_sha256` (see "What comes back").
- The Python engine builds its output in a temporary folder, checks the
  promise there, and moves the file to its final name only afterwards.
  A container that breaks its promise writes nothing.

## What comes back
One of three things comes back from a container, and the manifest says
which. Engine 0.5.3 and app 1.1.2 write it like this:

| What comes back | `exact_reconstruction` | `canonical_exact` | Payload |
|---|---|---|---|
| The original file, byte for byte | `true` | absent | the file's own bytes (a byte strategy), or a recipe |
| The same pixels or samples as the original, in a new file | `false` | `true` | a lossless picture or sound encoding (`webp-lossless`, `png`, `flac-lossless`) |
| A smaller version of the original | `false` | `false` | a lossy picture, sound or video encoding |

- `exact_reconstruction` is `true` only when the file itself comes back.
  A picture, a sound or a video that was encoded again is a new file
  with another SHA-256, also when the encoding is lossless.
- `canonical_form` is written for every re-encoded payload. It says in
  which form "the pixels or samples of the original" are compared and
  given back, and `canonical_sha256` is the SHA-256 of the original in
  that form:
  - `{"kind":"pixels","mode":"RGB"|"RGBA","width":W,"height":H,"bits":8}`:
    the picture as it is shown (turned as its orientation tag says), 8
    bits a channel, with its transparency when it has any;
  - `{"kind":"samples","channels":N,"sample_rate":R,"bits":16}`: every
    channel of the first sound stream, as 16-bit samples (1 to 64
    channels, a sample rate of 1 to 768,000);
  - `{"kind":"frames","width":W,"height":H,"frames_per_second":F}`: a
    video, as it is shown. A video payload never has
    `canonical_exact: true`: the engine has no lossless video encoding.
- `reductions` is a list of plain sentences: everything of the original
  that the stored copy does not carry (tags, a size made smaller, sound
  encoded again, channels mixed down, and so on). The quality numbers
  are measured on what is kept; this list is where the rest is said. The
  list is text for a person: a tool shows it and decides nothing by it.
  The app refuses a list of more than 64 sentences, or a sentence of
  more than 400 characters; the engine writes six at most.
- `fallback_to_exact` is written in small and tiny mode (in the app:
  Smart and Max). It is `true` when a picture, a sound or a video was
  kept without loss because no lossy candidate passed the gate (or none
  could be tried). The registered plan counts a silent fallback as a
  defect, so it is never silent: it is this field, and a sentence in
  `decision`.

The contract level follows the mode that was asked for. A container made
in small or tiny mode says Level 2 also when the stored copy loses
nothing: the contract is the least that is promised, and these fields
say what really comes back.

A tool that rebuilds a file must refuse, writing nothing:

- a byte payload whose manifest has `canonical_form` or
  `canonical_exact: true`;
- a re-encoded payload whose manifest has both `canonical_form` and
  `exact_reconstruction: true`;
- a picture whose size is not the one `canonical_form` gives, or a sound
  whose number of channels is not the one it gives;
- `canonical_exact: true` when the decoded pixels or samples do not have
  the SHA-256 in `canonical_sha256`;
- a video payload with `canonical_form` and `canonical_exact: true`.

**Containers from engine 0.5.2 or older** have no `canonical_form`. They
are read the way they were written: a picture as 8-bit RGB, a sound
mixed to one channel, and `exact_reconstruction: true` on a re-encoded
payload standing for "the same pixels or samples". `unpack` words the
result accordingly. A container made in exact mode by engine 0.5.1 or
older can hold a re-encoded video (`h264-lossless+flac`); it still
unpacks, and its promise was declared when packing and is not measured
again.

## Payload decoders
A payload is handed only to the decoder that its declared type names,
never to whatever a decoder library would guess from the content:

- byte strategies (`stored-raw`, `zstd-19`, `xz-9`, `lzma-9`, `bz2-9`,
  `brotli-11`, `jxl-jpeg`, and `gzip…` as the app writes it) are undone as bytes,
  whatever `kind` says;
- picture payloads are opened as WebP, PNG or JPEG only;
- sound payloads are read by the FLAC, Ogg (Opus), MP3 or WAV reader
  that `payload_ext` names; any other sound type is refused.

A payload that is really a playlist, or any other format that can make
a decoder open further files, is refused for that reason.

## What the app opens
KP26 Shrink OS (the app) opens containers of one file and, since app
1.2.0, bundles. It checks every field of the manifest that it shows, for
every file of a bundle: text must be text, sizes must be whole numbers,
hashes must be 64 hex digits, and the fields of "What comes back" must
have their types and must not contradict each other. In a bundle every
file must have a payload entry of its own.

The app undoes `stored-raw`, `gzip`, `zstd-19`, `xz-9`, `lzma-9`, `bz2-9`
and `brotli-11` itself, never past `original_bytes` and up to 2 GiB, and
hands out an original only when its SHA-256 is `original_sha256`. It does
not undo `jxl-jpeg` yet: for that payload it points to the Python tool
with its optional `jxl` extra. An
xz payload must use the LZMA2 filter alone, and a zstd payload must need
no dictionary: that is what the engine writes. For a recipe the app
points to `kp26shrink.py unpack`. It checks `signature.json` with a
public key the person gives it. Nothing from a container is ever placed
in the page as markup.

## Compatibility
v1 containers (manifest + payload, no integrity.json) verify by
payload hash only and are reported as such.

A container written by engine 0.5.2 or older, or by app 1.1.1 or older,
has the layout of "Layout" and is accepted, unless one of its entries is
2 GiB or larger (see there). Its manifest has none of the fields of
"What comes back" beyond `exact_reconstruction`, and is read as that
section says.

The other way round: the format name stays `kp26shrink/2`, so engine
0.5.2 and older still open a container written by engine 0.5.3. They
read it their own way. Unpacking with such an engine gives back a
picture without its transparency and a sound mixed down to one channel,
also when the container holds both. Unpack with engine 0.5.3 or newer.
