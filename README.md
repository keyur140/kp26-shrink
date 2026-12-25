# KP26 Shrink

**Verifiable adaptive storage & reconstruction engine** — KP26 Research Lab.

Author: Keyur Shaileshkumar Patel · ORCID [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X) · GitHub [@keyur140](https://github.com/keyur140)

Status: research prototype — engine v0.5.1-intelligent + kp26store, **KP26 Shrink OS app v1.1.1** on `main` and on the website (2026-12-25, safety fixes: see [CHANGELOG.md](CHANGELOG.md)). The archived release is still **v1.1.0** (2026-12-24); its APK and its Zenodo copy do not have these fixes yet. **OSF registration approved 2026-12-24:** [https://osf.io/sbda3/overview](https://osf.io/sbda3/overview) — DOI: [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3). **Release v1.1.0 published** and archived on Zenodo: [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748) (record [https://zenodo.org/records/25616748](https://zenodo.org/records/25616748); concept DOI [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747) for all versions).

![KP26 Shrink banner](assets/banner.svg)

![Python](https://img.shields.io/badge/python-3.10%20to%203.14-blue) ![Tests](https://img.shields.io/badge/tests-94%20passing-brightgreen) ![Container](https://img.shields.io/badge/container-.kp26%20v2-teal) ![Integrity](https://img.shields.io/badge/integrity-SHA--256%20%2B%20Merkle-gold) ![Status](https://img.shields.io/badge/status-research%20prototype-orange) ![Licence](https://img.shields.io/badge/licence-AGPL--3.0--only-blue) ![App](https://img.shields.io/badge/app-v1.1.1-purple) [![OSF DOI](https://img.shields.io/badge/OSF%20DOI-10.17605%2FOSF.IO%2FSBDA3-teal)](https://doi.org/10.17605/OSF.IO/SBDA3) [![Zenodo DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25616748.svg)](https://doi.org/10.5281/zenodo.25616748)

## At a glance

| | |
|---|---|
| **Modes** | exact · small (30 dB) · tiny (24 dB) · regenerative |
| **Profiles** | smallest · quality · fast · balanced |
| **Media** | video (HEVC/AV1/H.264) · image (WebP/PNG/JPEG) · audio (FLAC/Opus/MP3) |
| **Any file** | zstd · xz · lzma · bz2 · gzip · brotli · stored-raw |
| **Gates** | average + worst-segment quality, A/V drift, resolution, hash |
| **Container** | canonical manifest + payloads + integrity.json (Merkle root) |
| **Guarantee** | payload never grows; failures recorded, never hidden |
| **Tests** | 94 passing, incl. corruption, hostile archives, hostile names and sizes inside correctly sealed containers, signatures, chunk store, duplicate-chunk parity repair, and the app's own code and service worker run under Node (manifest rules, containers crossing between app and engine, update list) |
| **Trust** | independent verifier (`kp26verify.py`, no shared code) + Ed25519 signing |
| **Store** | `kp26store.py`: content-defined chunking, dedup, incremental, parity repair, digital twin |
| **Results** | [docs/RESULTS_2026-12-24.md](docs/RESULTS_2026-12-24.md) · [Report PDF](docs/KP26_Shrink_Report_2026-12-24.pdf) |
| **OSF registration** | [https://osf.io/sbda3/overview](https://osf.io/sbda3/overview) — approved 2026-12-24, **DOI [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3)** · pack: [docs/OSF_REGISTRATION_PACK.md](docs/OSF_REGISTRATION_PACK.md) · [PDF](docs/OSF_Registration_KP26_Shrink.pdf) (both PDFs uploaded to OSF Storage) |
| **Zenodo archive** | v1.1.0 [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748) · concept [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747) · [record](https://zenodo.org/records/25616748) |
| **App** | **KP26 Shrink OS** (`app/`, hosted copy in `docs/` for GitHub Pages): installable PWA library — add photos/videos/files, sealed on-device, browse/search/preview, open single-file .kp26 containers (also ones made by the Python engine) with seal verification; you decide when it updates |
| **Wiki** | [docs/wiki](docs/wiki/Home.md) — contracts, format, app, benchmarks, security, roadmap |

![Architecture](assets/architecture.svg)

```mermaid
flowchart LR
    A[Any file] --> B[Sniff + analyse]
    B --> C{Candidates}
    C --> D[Gate: avg + segment + sync]
    D -->|pass| E[Sealed .kp26 + Merkle]
    D -->|fail| F[Recorded in manifest]
    E --> G[Verify / unpack / regenerate]
```

## Benchmark v1

![Benchmark chart](assets/benchmark-chart.svg)

| Asset class | Example | Ratio | Quality |
|---|---|---:|---|
| Regenerative records | 20,000 JSON records from 52-byte recipe | **×15,897** | exact, hash-gated |
| Structured text | repeated document | **×1,564** | exact |
| Flat graphic | shapes on flat background | **×18.2** | exact |
| Clean audio | sine tone | **×12.1** | 43.0 dB, segment ≥41.7 |
| Code / JSON | source + records | ×8.9 / ×6.5 | exact |
| Synthetic video | mandelbrot / testsrc | ×2.3 / ×1.4 | 33.5 / 37.9 dB |
| Noisy photo | JPEG + noise | ×1.73 | 33.2 dB, segment ≥32.5 |
| Random bytes | incompressible | ×1.0 | stored raw, honest floor |

## Device test (author's phone, KP26 Shrink OS v1.1.0, 2026-12-24)

6 items: **139.18 MB → 5.93 MB (×23.47 library, 133.25 MB saved)**;
video 58.51 MB → 1.69 MB (×34.69), video 21.00 MB → 2.39 MB (×8.79),
image ×25.88. Smart shrink is perceptual (declared, not identical);
Exact mode is bit-identical. Diagnostics all true, echo-ok, no shrink
error. Detail: [docs/RESULTS_2026-12-24.md](docs/RESULTS_2026-12-24.md).

## Real-world test (author's own footage, 2026-12-24)

| Input | Mode | Result | Quality |
|---|---|---:|---|
| Crowd video 22,014,970 B, 2320×1080 | small | **×4.17** HEVC CRF28 | 40.32 dB |
| Same video | tiny | **×9.29** HEVC CRF34 | 37.37 dB |
| Video + screenshot + audio bundle | tiny | **×9.13**, seal-verified unpack | gated |
| Real photo | small | ×2.37 WebP | 41.1 dB |


Pass it a photo, audio, video, document, dataset or any file — renamed or
not, content is sniffed, not trusted by extension. It decides how the
information should be preserved, shrinks it into a sealed `.kp26`
container, and proves what can and cannot be recovered.

**Preservation contract:** tell it what must survive — exactly,
perceptually, or by regeneration — and it stores the minimum it can
prove satisfies that contract, with the proof inside the file.

## Use
```bash
python3 kp26shrink.py try    photo.jpg                 # every strategy, table, keep nothing
python3 kp26shrink.py pack   photo.jpg                 # small mode, smallest profile
python3 kp26shrink.py pack   song.wav --mode exact
python3 kp26shrink.py pack   clip.mp4 --mode tiny --profile balanced
python3 kp26shrink.py pack   records.recipe.json --mode regenerative
python3 kp26shrink.py pack   folder/                   # one sealed bundle
python3 kp26shrink.py verify archive.kp26              # integrity + Merkle + seals
python3 kp26shrink.py unpack archive.kp26              # drives it back, verifies first
python3 kp26shrink.py info   archive.kp26              # the sealed manifest
python3 -m unittest discover -s tests -v                 # 94 tests
python3 benchmark.py                                   # corpus v1 + RESULTS.md
```

## Modes (the preservation contract)
- `exact` — lossless only; reconstruction must hash-match.
- `small` — perceptual, 30 dB average floor **and** worst-segment floor
  (24 dB), A/V drift ≤150 ms, resolution must match.
- `tiny` — perceptual, 24 dB average / 18 dB segment floors.
- `regenerative` — store a deterministic recipe (generator + seed +
  parameters); unpack regenerates and hash-gates the output. Generators:
  text-repeat, json-records, csv-series, gradient-image, sine-audio.

Profiles (Pareto selection): `smallest` (default), `quality`, `fast`
(least encode time), `balanced` (smallest within 3 dB of best quality).

## How it decides
Content sniffing (magic bytes → extension → ffprobe) + content analysis
(entropy/complexity, dimensions, durations) recorded in the manifest.
Candidates: image WebP-lossless/PNG/WebP-q/JPEG; audio FLAC/Opus/MP3;
video HEVC+AAC / SVT-AV1+Opus / H.264+AAC with fps normalisation and a
240 s speed gate; any file zstd/xz/lzma/bz2/gzip/brotli/raw.
**Never-grow guarantee:** stored-raw is always a candidate, so the
payload never exceeds the original. Every candidate — failures included —
is recorded with size, quality, worst-segment quality, encode seconds,
checks and gate thresholds, plus a plain-language decision explanation.

Segment gates: video = worst 1-second PSNR segment (+ worst frame),
image = worst 4×4 tile, audio = worst 1-second SNR segment. Averages
cannot hide local damage.

## Container v2
Canonical JSON manifest (same content → same bytes → same hash) +
payloads + `integrity.json` (manifest SHA-256, per-entry hashes, Merkle
root). `verify` and `unpack` refuse corrupted payloads, tampered
manifests and truncated containers. v1 containers still verify/unpack.

## Measured (2026-12-24)
- Real crowd video 22,014,970 B: small ×4.17 (HEVC CRF28, 40.32 dB),
  tiny ×9.29 (HEVC CRF34, 37.37 dB); bundle with screenshot+audio ×9.13,
  unpack seal-verified. See `docs/REAL_VIDEO_TEST.md`.
- Benchmark corpus v1 (14 deterministic assets, dev/held-out split):
  recipe-records ×15,897, text ×1,564, flat graphic ×18.2, sine ×12.1,
  noisy photo ×1.73, random bytes ×1.0 (stored raw — honest floor).
  See `benchmark/RESULTS.md`.
- Shrink-26 / atomic test: repeated shrinking converges to a floor
  (~66 KB image by gen ~14; bundle bottomed at pass 1), it does not
  reach 1 KB/1 bit for real content. A hash is an address, not a
  container (2-byte hash demo: 137,450 collisions in 200,000 files).

## Honest limits
- Shrink comes from codecs/recipes; KP26 is the seal/gate/verify wrapper.
  Dedup, chunking, verified archives and reproducible generation have
  prior art (restic/borg, IPFS, BagIt/OCFL, Nix); the contribution is
  the combination under one preservation contract with measured gates.
- Real camera media shrinks modestly; generated/structured content
  enormously. Exact shrink of arbitrary real footage is not on offer.
- Packing real video is slow (minutes at full resolution); candidate
  pruning is the next speed work.
- App image shrink is PSNR-gated (Smart ≥30 dB, Max ≥24 dB measured
  vs original at output dimensions; failing candidates rejected, held
  exact declared). App video shrink is perceptual and declared, but
  video PSNR is **not measured in-app** (`quality_db: null`, never
  claimed). Full codec candidate search stays in the Python engine.
- App open/verify-all recomputes every entry hash and the Merkle root
  against `integrity.json` (full verification, structured failures).
  Exact (gzip) downloads restore the original bytes and name,
  SHA-256 checked before download.
- Signing is Ed25519 via OpenSSL; key rotation/revocation and trusted
  timestamps are not implemented yet.


## Downloads

**Release v1.1.0 is published** (APK versionCode 13 + report and OSF
PDFs): https://github.com/keyur140/kp26-shrink/releases/tag/v1.1.0 —
archived on Zenodo as [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748) (concept DOI
[10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747)). OSF registration is approved
(DOI [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3), above).

**Since v1.1.0, on `main` and not yet a release:** app 1.1.1 and engine
0.5.1 close two faults found on 2026-12-25. In the app, text inside a
`.kp26` file could become part of the page; in the Python tool, a name
inside a `.kp26` file could choose where the unpacked file was written.
Both needed a `.kp26` file made by someone hostile. The hosted app
already has the fix. The v1.1.0 APK and the v1.1.0 Python files do not:
until a new release is made, use them only with `.kp26` files you made
yourself, or take the Python files from `main`. Details: [CHANGELOG.md](CHANGELOG.md).

| Platform | Get it |
|---|---|
| **Android phone** | Release APK: https://github.com/keyur140/kp26-shrink/releases/tag/v1.1.0 — or build `KP26-Shrink-OS.apk` from source with `android/build-apk.sh`; signing password is supplied via the `KP26_KEYSTORE_PASSWORD` environment variable, never committed |
| **Any browser / iPhone / desktop** | KP26 Shrink OS PWA in `app/` (hosted copy in `docs/` for GitHub Pages) — installable, offline |
| **Python (Windows/macOS/Linux)** | clone this repo: `kp26shrink.py`, `kp26verify.py`, `kp26store.py` |
| **Rebuild the APK** | `KP26_KEYSTORE_PASSWORD=... android/build-apk.sh` (aapt2 + javac + d8, no Gradle) |

## Storage engine (`kp26store.py`)

Content-defined chunking, content-addressed dedup store, incremental
snapshots, partial reconstruction, XOR parity repair, health checks
and a preservation digital twin:

```bash
python3 kp26store.py --store my-store snapshot snap1 photo.jpg video.mp4
python3 kp26store.py --store my-store health snap1
python3 kp26store.py --store my-store repair snap1
python3 kp26store.py --store my-store twin snap1
python3 kp26store.py --store my-store extract snap1 photo.jpg -o photo.jpg
```

Accounting is physical: `physical_bytes_on_disk` counts actual
compressed chunk bytes including parity; `logical_dedup_ratio` is the
logical deduplication measure. Snapshot manifests are hash-validated
on every load.

## References

Full list with verified links: [docs/REFERENCES.md](docs/REFERENCES.md).
Foundation reference: **KP26 Method / kp26kit**
(https://github.com/keyur140/kp26-method) — preregistration, SHA-256
sealing, known-answer gates and honest null reporting, by Keyur
Shaileshkumar Patel ([ORCID 0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X)).
Also cited there: OSF and Zenodo (registration/archiving), FIPS 180-4
(SHA-256), RFC 6962 (Merkle), RFC 8032 (Ed25519), zstd/xz/brotli/gzip,
WebP, Android MediaCodec, PSNR/SSIM, acknowledged prior art
(restic/Borg/IPFS/BagIt/OCFL/Nix) and the AGPL-3.0 / CC BY-NC-ND 4.0
licences. OSF registration: https://osf.io/sbda3/overview (approved 2026-12-24; DOI
[10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3)).
Zenodo software archive v1.1.0: [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748)
(concept DOI [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747)).

## Author

| | |
|---|---|
| **Author** | **Keyur Shaileshkumar Patel** |
| **Lab** | KP26 Research Lab (independent) |
| **ORCID** | [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X) |
| **GitHub** | [@keyur140](https://github.com/keyur140) |
| **Affiliation** | MSc Artificial Intelligence, Brunel University London |
| **Contact** | kp26.research.lab@gmail.com |

AI assistance disclosure: developed with AI assistance (Claude / Muse)
under the author's direction. Research ideas, design decisions and
responsibility are the author's; AI tools are not authors. See
`NOTICE.md`. Code: AGPL-3.0-only (`LICENSE`) or commercial licence
(`COMMERCIAL.md`). Documents: CC BY-NC-ND 4.0 (`LICENSE-DOCS.md`).
