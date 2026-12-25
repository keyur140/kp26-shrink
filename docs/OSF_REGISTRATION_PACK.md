# KP26 Shrink — OSF Registration Pack (APPROVED 2026-12-24)

Author: Keyur Shaileshkumar Patel · KP26 Research Lab (independent) ·
ORCID: https://orcid.org/0009-0008-5261-043X
Affiliations: (1) MSc Artificial Intelligence student, Department of
Computer Science, Brunel University London, UK; (2) Independent
researcher. Conducted independently; not an official Brunel
University London project.
Licence: CC BY-NC-ND 4.0 (see ../LICENSE-DOCS.md)

**Status: submitted to OSF on 2026-12-24 as an OSF Preregistration
(Study Plan), public immediately, and approved:
https://osf.io/sbda3/overview — DOI:
[10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3).
Both PDFs (this pack and the report) were uploaded to
OSF Storage and verified listed. The confirmatory benchmark v2 has
NOT been run; everything measured so far remains exploratory.**

> **Note added 2026-12-25.** The text below is the registered text. It is not changed. Three remarks:
>
> - The background sentence "adaptive won 3/3 held-out synthetic assets (42,045 B vs 368,572 B ...)" **does not hold as a comparison.** For the sound and the picture, the baseline was the unchanged file: zstd was never run on them, and the tool's result there was not the same file. With zstd really run on the same three files, the tool's choice is smaller on 1 of 3, and zstd is smaller in total (18,254 bytes against 42,349). The hypotheses H1 to H5 do not rest on this sentence. It is recorded as note N3 in [`DEVIATIONS.md`](https://github.com/keyur140/kp26-shrink/blob/main/DEVIATIONS.md), and the full account is on the wiki page [Benchmarks and evidence](https://github.com/keyur140/kp26-shrink/wiki/Benchmarks-and-Evidence).
> - "Repo is private during development" was true when this was written. The repository is public since 24 December 2026.
> - The number of tests (44) is that of the day. The record of the registration, with the SHA-256 of both PDFs and the list of what the plan still asks before the run, is [`OSF_REGISTRATION.md`](https://github.com/keyur140/kp26-shrink/blob/main/OSF_REGISTRATION.md).

## Why register, and why now is the right stage

OSF preregistration freezes the plan before confirmatory data are
touched, so results — including null and failed ones — cannot be
cherry-picked afterwards. Everything measured so far is
**exploratory / development evidence**, explicitly NOT confirmatory:

- Engine + app tests 44/44 passing; CI green.
- Synthetic benchmark corpus v1 (14 assets, dev/held-out split).
- Adaptive-vs-fixed experiment: adaptive won 3/3 held-out synthetic
  assets (42,045 B vs 368,572 B vs zstd+raw baseline) — encouraging,
  far too small for a general claim.
- Real crowd video: ×4.17 at 40.32 dB (small), ×9.29 at 37.37 dB
  (tiny); bundle ×9.13 seal-verified.
- Device test, KP26 Shrink OS v1.1.0, author's phone, 2026-12-24:
  6 items, 139.18 MB → 5.93 MB, ×23.47 library, 133.25 MB saved;
  video 58.51 MB → 1.69 MB (×34.69); perceptual, declared, not
  bit-identical. Single device, single user, no quality gate
  measured in-app.

P0 gaps from external audit (2026-12-24) fixed before public launch:
app recomputes full Merkle root + all entry hashes (structured
verification); image Smart/Max are PSNR-gated (>=30 / >=24 dB,
trials recorded); kp26store parity is over unique physical chunks
(duplicate/missing/corrupt repair tested); gzip exact download
restores original bytes + name with SHA-256 check; shrink-again
records provenance. Remaining declared gaps: video PSNR is not
measured in-app (quality_db null, declared unmeasured contract);
large-file handling is not streaming.

## Proposed registration title

KP26 Shrink: Verifiable Adaptive Preservation — Does Multi-Strategy
Selection Under Explicit Preservation Contracts Beat Fixed Baselines?

## Research questions and hypotheses

RQ1 (adaptive selection): Under identical preservation contracts,
does KP26 multi-strategy selection produce smaller physical storage
than the best fixed baseline?
- H1: On held-out assets, adaptive total physical bytes < best
  fixed baseline total, with every selected candidate passing its
  contract gate. Null: no difference or adaptive larger.

RQ2 (exact preservation): Is exact restoration bit-identical?
- H2: 100% of Exact-mode held-out assets restore with SHA-256
  equal to original. Any single mismatch falsifies H2 as stated.

RQ3 (perceptual contracts): Do Smart/Max candidates satisfy
declared quality floors, including worst segment?
- H3: ≥95% of perceptual candidates meet average floor AND
  worst-segment floor (average − 6 dB); failures are refused, not
  silently accepted. Report exact rate either way.

RQ4 (regenerative): Can recipe-representable assets be stored as
recipe+residual and regenerated bit-identically?
- H4: 100% hash-gated regeneration success on held-out recipe
  assets; ratio reported descriptively, no superiority claim.

RQ5 (recovery): Does chunk store + parity recover declared damage?
- H5: Single-chunk loss per parity group recovers hash-verified in
  100% of trials, including duplicate-chunk cases (after parity
  fix). Multi-chunk loss reported descriptively.

RQ6 (honest floors): Incompressible data never grows beyond
declared overhead and is reported as stored-raw.

## Design

- Benchmark v2 corpus, six families: (1) real multimedia,
  (2) scientific data, (3) structured information (JSON/CSV/text),
  (4) software artefacts, (5) regenerative assets,
  (6) adversarial/difficult (random, noise, malformed archives,
  duplicate chunks, decompression bombs within limits).
- Dev set for tuning; held-out set sealed by SHA-256 manifest
  before any confirmatory run; held-out never used for tuning.
- Corpus manifest: every asset name, bytes, SHA-256, family,
  split, licence/source. Hashes frozen in registration.
- Code freeze: git commit hash + SHA256SUMS of engine/verifier/
  store/app recorded in registration before run.
- Environment record: OS, CPU/RAM, Python/ffmpeg/codec versions,
  Android device model + SDK for device arm.
- One master seed; all randomness derived and recorded.

## Baselines (equivalent contracts)

Fixed zstd-19, xz-9, brotli-11, gzip-9, stored-raw (exact arm);
best single media codec per kind (HEVC/H.264/AV1 video, WebP/JPEG
image, Opus/MP3 audio) at matched quality floor (perceptual arm);
recipe-only where genuinely applicable. Baselines get same inputs,
same quality floors, same time budget class.

## Metrics

Physical bytes stored (payload + manifest + parity + index),
ratio, exactness (hash equality), PSNR/SSIM average + worst
segment/tile, A/V drift, encode/decode/restore time, peak RAM,
failure/refusal rate, recovery success, candidate count and every
failed candidate recorded. No metric dropped after seeing results.

## Quality floors (freeze before run)

- Exact: hash equality, no tolerance.
- Smart perceptual: image/video average PSNR ≥ 30 dB, worst
  segment ≥ 24 dB; audio SNR ≥ 30 dB avg / ≥ 24 dB worst segment.
- Max perceptual: average ≥ 24 dB, worst segment ≥ 18 dB,
  declared more permissive; never relabelled as Smart.
- Resolution/frame-rate reductions declared in manifest.

## Failure criteria

Candidate failing any gate is refused and recorded. Run is
reported even if H1–H5 fail. App verification claim is withdrawn
until full Merkle + entry-hash verification ships and passes
hostile-archive tests. Any silent fallback to exact in shrink mode
counts as a defect, not a result.

## Analysis plan

Primary: paired per-asset physical bytes, adaptive vs best fixed
baseline on held-out set; report total, median ratio, win/loss/
tie counts, and bootstrap 95% interval for median log-ratio.
Secondary: per-family breakdown, quality distributions, time/RAM,
failure rates. No post-hoc family exclusion; adversarial family
reported separately and included in totals. Exploratory analyses
labelled exploratory.

## Stopping rules

Fixed corpus, fixed candidate sets, fixed time budget per asset
(declared per hardware profile). No optional stopping, no adding
assets after seeing held-out results. Timeouts recorded as
failures with budget stated.

## Deviations

Any deviation from this plan is logged with date, reason, and
whether it occurred before/after seeing affected results, in the
repo and in the OSF registration update. Undocumented deviation =
result downgraded to exploratory.

## Data and code availability

Repo is private during development
(https://github.com/keyur140/kp26-shrink). Plan: at registration,
either (a) public registration with private repo + frozen hashes,
repo made public at results deposit, or (b) embargoed registration
(OSF embargo up to 4 years) released with results. Corpus assets
that cannot be redistributed are represented by hashes + generation
recipes + source pointers. Results deposit includes RESULTS.md,
raw JSON, candidate logs, failures.

## Timeline options (author's pace, no pressure)

Option A: fix P0 app verification + parity + restore, then
register, then benchmark v2. Option B: register now with gaps
declared as limitations and confirmatory scope limited to Python
engine only; app arm registered later as amendment/second
registration. Option C: embargoed registration now, public later.
Recommended: A for strongest claim; B acceptable if scope is
honest.

## Checklist — author must approve/decide before registering

- [ ] Title and hypotheses wording approved
- [ ] Public vs embargoed registration chosen
- [ ] Confirmatory scope: engine only, or engine + app
- [x] P0 fixes done (2026-12-24) or declared as limitations (video PSNR unmeasured; non-streaming large files)
- [ ] Corpus v2 assembled; dev/held-out split; corpus SHA-256
      manifest frozen
- [ ] Code freeze commit hash + SHA256SUMS recorded
- [ ] Quality floors and time budgets frozen
- [ ] Baselines and versions frozen
- [ ] Analysis plan approved as written
- [ ] Author name/affiliation/ORCID checked: Keyur Shaileshkumar
      Patel, ORCID 0009-0008-5261-043X, independent lab
- [x] Explicit go-ahead given; submitted and approved on OSF
      2026-12-24 (https://osf.io/sbda3/overview; DOI:
      [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3))
