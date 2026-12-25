# KP26 Shrink / Sealed Retrieval — Project Vision and Roadmap

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X · CC BY-NC-ND 4.0 (see ../LICENSE-DOCS.md)

> **Note added 2026-12-25.** This page is a record of 24 December 2026. It is left as it was written. Since then the repository became public (24 December 2026), the plan was registered on OSF ([10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3)) and release v1.1.0 was archived on Zenodo ([10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748)). The numbers ×66,818, ×1,583 and ×1,749 come from first experiments in a private work folder. No result file for them is in this repository, so they cannot be checked here ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), B6). Where the project stands now: the [README](https://github.com/keyur140/kp26-shrink#where-it-stands) and the wiki page [Roadmap](https://github.com/keyur140/kp26-shrink/wiki/Roadmap).

*Written 2026-12-24. Now in the private kp26-shrink repository;
not published publicly or submitted anywhere. Keyur framed this work hypothetically
as potentially his second-biggest research project so far, after the KP26
Method itself, **if** he one day chooses to publish it publicly under his
name (Keyur Shaileshkumar Patel). That is his decision, not made yet. This
document exists so the idea, the evidence, and the honest limits are recorded
in one place before any such decision.*

Sources for every number below: tonight's experiment
(`~/workspace/kp26-shrink-experiment-2026-12-24/RESULTS.md`, protocol
SHA-256-sealed before running) and the toolkit's verified round-trips
(`~/workspace/kp26-shrink-toolkit/README.md`). No other numbers are used,
and none are invented.

---

## 1. What it is, in one paragraph

Imagine you have a photo, a song, a video, or a whole folder, and you want
to store it in much less space — and later get it back and *know* it came
back correctly. This toolkit does three things together: it tries several
shrinking methods and keeps the smallest one that passes a quality check you
set in advance; it seals the original with a SHA-256 fingerprint before
shrinking, so any change or damage is detectable; and it writes a manifest
(a receipt) inside the shrunk file recording what was tried, what won, what
failed, and whether the result is exact or only close. For content that was
*generated* — like a lesson, a diagram, or synthetic media made from
instructions — it can go further and store the recipe (the instructions)
instead of the finished file, then rebuild the file from the recipe on
retrieval and verify it against the seal. Zip makes files smaller; this
makes files smaller **with proof**, and for generated content, sometimes
dramatically smaller.

## 2. Capability map — what shrinks well, modestly, or badly

Grounded only in tonight's measured numbers. "Exact" means the
reconstruction matched the original pixel-for-pixel / sample-for-sample /
byte-for-byte. Quality in dB: higher is closer to the original.

### Shrinks extremely well: generated / structured / predictable content

| Content (tonight's test) | Method | Original → stored | Shrink | Exact? |
|---|---|---:|---:|---|
| Synthetic photo + audio + video together | Recipe only (seed + parameters, regenerate) | 11,425,896 B → 171 B | ×66,818 | ✅ exact |
| Synthetic video (3 s, 320×240) | AV1 | 10,374,766 B → 6,553 B | ×1,583 | ❌ 52.0 dB |
| Synthetic video (toolkit demo) | AV1 | 10,374,766 B → 5,931 B | ×1,749 | ❌ 51.2 dB |
| Synthetic photo (512×512) | WebP lossless | 786,486 B → 6,490 B | ×121 | ✅ exact |
| Synthetic photo | PNG lossless | 786,486 B → 11,413 B | ×69 | ✅ exact |
| Synthetic video | H.264 | 10,374,766 B → 13,313 B | ×779 | ❌ 50.3 dB |

Why: flat colours, repeated frames, smooth gradients and known generating
rules contain very little *surprise* (entropy), so codecs — and especially
recipes — have a lot to work with.

### Shrinks well: clean audio, ordinary structured files

| Content | Method | Original → stored | Shrink | Exact? |
|---|---|---:|---:|---|
| Audio (3 s sweep) | Opus 32k | 264,644 B → 17,889 B | ×14.8 | ❌ SNR 39.4 dB |
| Audio (toolkit demo) | Opus 48k | 264,644 B → 24,209 B | ×10.9 | ❌ 40.1 dB |
| Audio | MP3 64k | 264,644 B → 24,494 B | ×10.8 | ❌ SNR 26.0 dB |
| Audio | FLAC lossless | 264,644 B → 56,835 B | ×4.7 | ✅ exact |
| Text file | zstd | 3,063 B → 1,649 B | ×1.86 | ✅ byte-identical |

### Shrinks modestly: real camera media that is already compressed

| Content | Method | Original → stored | Shrink | Exact? |
|---|---|---:|---:|---|
| Real photo, already JPEG 55,571 B (toolkit demo) | WebP q80 | 55,571 B → 23,468 B | ×2.37 | ❌ 41.1 dB |
| Real photo 640×640, already JPEG 55,571 B (experiment) | WebP q85 | 55,571 B → 28,202 B | ×2 vs JPEG | ❌ lossy |

A real photo is already squeezed by JPEG; a newer codec (WebP) can squeeze
roughly twice as far again at good quality. That is a real, useful win —
but it is ×2, not ×100, and anyone claiming ×100 on arbitrary real photos
losslessly is claiming something physics does not allow (see §3).

### Shrinks badly or not at all: noise and already-lossless real media

| Content | Method | Result |
|---|---|---|
| Synthetic photo + sensor-like noise | PNG lossless | 786,486 B → 607,482 B, only ×1.3 (was ×69 without noise) |
| Real photo | PNG lossless | 274,258 B — **bigger** than its 55,571 B JPEG |

Noise is pure surprise; there is nothing predictable to exploit. This is
the entropy wall, measured tonight rather than guessed: adding noise
collapsed lossless shrink from ×69 to ×1.3.

### One surprise worth keeping

On flat synthetic graphics, WebP *lossless* (6,490 B) beat WebP *lossy* q85
(9,992 B). Lossy is not automatically smaller — which is exactly why the
toolkit tries several strategies and gates each one instead of assuming.

## 3. What is genuinely new vs zip/codecs — and what is not

### Not new (say this plainly, always)

- **The shrinking itself.** WebP, PNG, FLAC, Opus, MP3, H.264, AV1, zstd
  and xz do the compression. They are other people's mature codecs; this
  project invents no new codec and beats no codec at its own game.
- **Entropy limits.** Arbitrary real photos/video cannot be shrunk
  losslessly by large factors. Tonight's noise control (×69 → ×1.3) and
  real-photo PNG (bigger than the JPEG) are that limit, measured.
- **Zip-style containers.** The `.kp26` file is currently a zip container
  holding a payload plus a JSON manifest. The container format is not the
  contribution.
- **Hashing.** SHA-256 seals are standard practice.

There is no breakthrough claim here, and the project must never be described
as one. In particular: "1 GB becomes a few MB, exact, for any content" is
false, and tonight's own numbers disprove it for real media.

### Genuinely distinctive (the actual contribution, if developed)

1. **Seal → gate → manifest as one discipline.** The original is
   SHA-256-sealed *before* encoding; every candidate strategy must pass a
   pre-set gate (exact hash match, or a quality floor fixed in advance:
   30 dB in `small` mode, 24 dB in `tiny` mode); nothing is stored if no
   strategy passes; and the manifest records **all** candidates, failures
   included. Zip records none of this. This is the KP26 Method applied to
   storage: preregistered gate, known-answer check, honest failure record.
2. **Strategy competition instead of a fixed codec.** The toolkit tries
   several codecs per file and keeps the smallest that passes the gate —
   which is how it caught lossless beating lossy on flat graphics. The
   user states the guarantee they want (exact / small / tiny); the tool
   proves which method delivered it.
3. **Recipe storage as a first-class strategy.** For generated content,
   storing seed + parameters (171 bytes for three media files tonight,
   ×66,818, exact) instead of encoded bytes. Recipe ideas exist elsewhere
   (procedural generation, demo-scene intros), but packaging recipe +
   residual + seal + gate into a general storage toolkit, with the
   reconstruction verified against the seal, is the distinctive angle —
   especially for generated educational content, where the "file" is
   produced by a known engine in the first place.
4. **Retrieval as verification, not just extraction.** Unpack checks the
   payload seal and refuses on mismatch ("SEAL BROKEN"), and reports
   whether reconstruction was exact. The guarantee travels with the file.

Honest summary: the novelty is a *method and packaging* contribution
(sealed, gated, receipted storage with recipe mode), built on existing
codecs — the same relationship the KP26 Method has to the tools it wraps.

## 4. Design sketches (next builds, not yet implemented unless stated)

### 4.1 Recipe + residual

For content that is *mostly* generated but not perfectly (a generated
lesson with a real photo inside it; a synthetic video with a noisy patch):

1. Store the recipe (engine name + version, seed, parameters) — tiny.
2. Regenerate the content at pack time; compute the **residual** =
   difference between the regenerated version and the true original.
3. Compress the residual with the existing gated strategies (it should be
   small and structured if the recipe is good; if it is not, the gate
   fails and the toolkit falls back to plain codec storage — recorded in
   the manifest, not hidden).
4. Seal original, recipe, and residual. On unpack: regenerate, add
   residual, verify against the original seal. Exact mode requires the
   final hash to match; lossy modes gate on measured quality.

Design questions to settle before building: recipe format per engine
(start with one engine, e.g. a lesson/diagram generator, not a universal
recipe language); engine version pinning (a recipe is only as stable as
the generator that interprets it — the manifest must record engine
version and the regenerated output's hash at pack time); residual encoding
per media type.

### 4.2 Encryption layer (sealed + encrypted container)

Sealing proves integrity; it does not hide content. Sketch:

- Derive a key from a user passphrase (e.g. Argon2id) or use a random
  container key wrapped for the recipient; encrypt payload + manifest with
  an authenticated cipher (e.g. XChaCha20-Poly1305 or AES-GCM), so
  tampering is detected by the cipher as well as by the seal.
- Keep a small unencrypted header: format version, key-derivation
  parameters, and nothing about the content. The manifest (filenames,
  hashes, sizes) goes *inside* the encryption, since filenames and hashes
  themselves leak information.
- Unpack order: decrypt → verify payload seal → reconstruct → verify
  reconstruction. Wrong passphrase and corrupted file must both fail
  closed, with no partial output.
- Key management is the hard part, not the cipher: lost passphrase =
  lost data, by design, and the docs must say so in plain language.
  No home-grown cryptography; use a maintained library.

This is a sketch only. Nothing encrypted exists in the toolkit today, and
no security claim should be made until it is built on standard primitives
and reviewed.

### 4.3 Bundle / folder (implemented tonight)

`pack` accepts multiple files or a directory and produces one sealed
bundle container (`kp26shrink-bundle/1`): each item gets its own strategy
competition, gate, seal and manifest entry; unpack restores each item and
verifies each seal. Known gaps: nested directory structure is flattened to
filenames, duplicate filenames are not yet handled, and there is no
cross-file deduplication (identical files are stored twice — an obvious
future win, since a bundle manifest already holds every item's hash).

### 4.4 Speed gates (implemented tonight)

A strategy that takes too long is a failed strategy, not a hang: video
candidates have a 150-second timeout, recorded in the manifest as
`timeout>150s` with the gate failed. Tonight this mattered in practice —
AV1 on a high-frame-rate real video ran over ten minutes before the gate
existed. Future refinement: per-mode time budgets, progress reporting,
and ordering candidates fastest-first so a passing result exists early.

## 5. Roadmap to a publishable GitHub project

*Hypothetical throughout. Publishing is Keyur's decision; nothing here is
published, and no step below should be taken online without his explicit
go-ahead for that step. If published, it would be under his name,
Keyur Shaileshkumar Patel, consistent with his other public work.*

### Phase 0 — Make it correct and boring (local)

- Known-answer tests: fixed small inputs with known seals and known
  expected outputs, covering pack/unpack round-trips for every media type
  and mode, seal-broken refusal, gate-failure refusal (nothing stored),
  bundle round-trip, and timeout recording. Tests must run offline and
  deterministically, KP26 style.
- Fix known limits or document them as limits: ~1.1 KB manifest overhead
  per container (wasteful for tiny files); video exact mode is
  H.264-lossless only; audio is downmixed to mono in the audio path;
  bundle flattening/dedup gaps above. (Note: the README still says the
  video audio track is dropped; the current code keeps it — README to be
  brought current.)
- A clear licence choice, checked against the licences of the codecs it
  shells out to (ffmpeg and friends), and a README that leads with the
  honest capability map in §2, not with the ×66,818 headline alone.

### Phase 1 — Benchmarks that could prove the claims (local, then public data)

- Benchmark against the obvious baselines on **public** datasets (so
  anyone can rerun): zip and zstd for general files; the single best
  codec per media type (WebP/Opus/AV1 alone) to show what the
  strategy-competition + gate adds over just using one codec; and a
  generated-content set where recipe mode is the claim.
- Report per content type, failures included: shrink ratio, exact-or-dB
  verdict, pack/unpack time, container overhead. Pre-register the
  benchmark protocol (datasets, modes, gates, metrics) before running —
  OSF preregistration is an option here, consistent with how KP26
  projects already work, and it is what would make the numbers credible
  rather than cherry-picked.
- The claim to test is narrow and defensible: *sealed, gated,
  multi-strategy storage with recipe mode*, with measured wins on
  generated/structured content and honest ×2-ish wins on real media.
  Not: a new compression breakthrough.

### Phase 2 — Recipe mode as the research core

- Implement recipe + residual (§4.1) for one real generator first
  (generated lessons are the natural fit), with engine-version pinning
  and seal verification on regeneration.
- Measure where recipe+residual beats codec-only and where it loses;
  publish both.

### Phase 3 — Encryption layer (§4.2), only on standard primitives

- Authenticated encryption, passphrase key derivation, fail-closed
  unpack, plain-language key-loss warning, and an explicit "not yet
  security-reviewed" statement until it has been.

### Phase 4 — Publication package (only if Keyur decides)

- Public GitHub repo under his name: code, known-answer tests, benchmark
  scripts + preregistration link, capability-map README, honest limits
  section. Versioned releases with sealed benchmark results.
- Paper angle, if the benchmarks hold up: not "new codec" but
  *checkable storage* — preregistered quality gates, sealed manifests
  with failure records, and recipe+residual storage for generated
  content, evaluated against zip/zstd/single-codec baselines on public
  data. That fits the KP26 Method paper line (checkable by construction)
  and is a claim the evidence can actually carry.
- External validation to seek: someone outside the lab rerunning the
  benchmark from the repo alone. Until that happens, say so.

## 6. Risks and limits

- **Overclaim risk (the biggest one).** The ×66,818 recipe number is
  real but only for generated content; quoted without that context it
  becomes a false promise. Every public surface must carry the capability
  map (§2) next to any headline number.
- **Entropy wall.** Real camera media: modest wins only (×2-ish over
  JPEG tonight); noisy content: almost nothing (×1.3). No roadmap item
  changes this.
- **Codec dependence.** Shrink quality, speed and format support are
  inherited from ffmpeg/WebP/Opus/AV1/zstd/xz, including their licences,
  vulnerabilities and platform availability. AV1 encode speed already
  bit tonight (ten-minute run before the speed gate).
- **Recipe fragility.** A recipe is worthless if the generating engine
  changes or disappears. Engine version pinning and pack-time
  regeneration hashes mitigate but do not eliminate this; long-term
  archival should prefer codec payloads, with recipe as an accelerator.
- **Manifest overhead.** ~1.1 KB per container makes tiny files grow;
  bundles amortise this, single small files do not.
- **Quality metrics are proxies.** PSNR/SNR dB gates (30/24 dB) are
  measurable and preregisterable, but they are not human perception;
  a passing gate is not a promise that a person sees no difference.
- **Encryption is unbuilt and easy to get wrong.** Until §4.2 is built on
  standard primitives and reviewed, the container provides integrity
  (seal), not confidentiality. The two must never be conflated in docs.
- **Mono audio, flattened bundles, no dedup, H.264-only exact video** —
  current stated limits (§5 Phase 0), to fix or keep documented.
- **Single-author, single-machine evidence so far.** Tonight's numbers
  come from one experiment and one toolkit demo, on synthetic media plus
  one real photo. They are a starting point for benchmarks, not a result
  that generalises yet.

---

*Status: vision document in private repo. Hypothetical publication framing
recorded at Keyur's request; the decision, timing and form of any public
release are his.*
