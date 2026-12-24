# KP26 Shrink v1.1.0 — Release notes (published 2026-12-24)

Author: Keyur Shaileshkumar Patel · KP26 Research Lab (independent) ·
ORCID https://orcid.org/0009-0008-5261-043X
Conducted independently; not an official Brunel University London project.

**OSF registration:** https://osf.io/sbda3/overview (approved 2026-12-24,
public; DOI: [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3)).
Repository public; this GitHub Release is archived on Zenodo:
[10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748) (record https://zenodo.org/records/25616748; concept DOI
[10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747) for all versions).

## What this is
Verifiable adaptive storage & reconstruction: exact, perceptual and
regenerative preservation contracts, measured quality gates, sealed
`.kp26` containers (canonical manifest + Merkle integrity), independent
verifier, Ed25519 signing, chunked dedup store with parity repair, and
KP26 Shrink OS app v1.1.0 (Android versionCode 13, zero dependency).

## Measured (exploratory, not confirmatory)
- Device test 2026-12-24: 6 items 139.18 MB -> 5.93 MB (x23.47
  library, 133.25 MB saved); video 58.51 -> 1.69 MB (x34.69,
  perceptual, declared not identical).
- Real crowd video: small x4.17 at 40.32 dB; tiny x9.29 at 37.37 dB.
- Benchmark v1 synthetic: recipe records x15,897 exact; text x1,564;
  random bytes x1.0 stored-raw honest floor.
- Tests: 44/44 passing (incl. Node app full-Merkle verify + gzip
  exact restore). Confirmatory benchmark v2 is preregistered on OSF,
  not yet run.

## Honest limits
Shrink comes from codecs/recipes; KP26 is the seal/gate/verify wrapper.
App video PSNR is not measured in-app (declared, never claimed).
Exact mode is bit-identical and hash-proven; Smart/Max are perceptual.

## Release assets attached
| File | Bytes | SHA-256 |
|---|---:|---|
| `KP26-Shrink-OS.apk` | 41,516 | `fb2f48221ea35a8aedcbee757102b32f671b8bca4e6dd3ff783515b8fd47430d` |
| `KP26_Shrink_Report_2026-12-24.pdf` | 28,149 | `49e7c5e35c428a3c8d3578455eea5ef4c11f81bc3697dee3eb9ab7aa96981802` |
| `OSF_Registration_KP26_Shrink.pdf` | 22,038 | `eb384efcd6980deeb134631ffdf02eeb39bf9d4c72cf35971fad27615003f9e7` |

Licences: code AGPL-3.0-only or commercial; documents CC BY-NC-ND 4.0 or commercial. Foundation reference: KP26 Method/kp26kit https://github.com/keyur140/kp26-method — full references in docs/REFERENCES.md.
