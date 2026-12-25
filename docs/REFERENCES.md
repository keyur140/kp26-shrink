# KP26 Shrink — References

Author: Keyur Shaileshkumar Patel, KP26 Research Lab (independent).
ORCID: https://orcid.org/0009-0008-5261-043X
Conducted independently; not an official Brunel University London project.
Documents licence: CC BY-NC-ND 4.0 (`LICENSE-DOCS.md`).

Only verified links are listed. OSF registration approved 2026-12-24:
https://osf.io/sbda3/overview — DOI: [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3).
That is the OSF registration DOI. The Zenodo software DOI for
release v1.1.0 is [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748) (record https://zenodo.org/records/25616748;
concept DOI [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747) for all versions).
Release v1.2.0 gets its own DOI from Zenodo when it is archived; until that is
written here, the concept DOI leads to it.

## Foundation: KP26 Method / kp26kit

KP26 Shrink builds directly on the KP26 Method (kp26kit): preregistration,
SHA-256 sealing, known-answer gates, code-written numbers and honest
reporting of null/failed results. That method is the reference foundation
for this project's preservation contracts, sealing and verification design.

- KP26 Method / kp26kit — https://github.com/keyur140/kp26-method
- KP26 Research Lab — https://github.com/keyur140
- Author ORCID record — https://orcid.org/0009-0008-5261-043X

## Registration and archiving platforms

- KP26 Shrink OSF registration (approved 2026-12-24) —
  https://osf.io/sbda3/overview — DOI: [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3)
- Open Science Framework (OSF), preregistration and project hosting —
  https://osf.io (author profile: https://osf.io/user/e2k6f)
- KP26 Shrink v1.1.0, Zenodo software archive —
  https://zenodo.org/records/25616748 — DOI: [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748)
  (concept DOI [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747))
- Zenodo, research software archiving and DOIs for GitHub releases —
  https://zenodo.org
- GitHub, source hosting — https://github.com/keyur140/kp26-shrink

## Cryptography and integrity

- NIST FIPS 180-4, *Secure Hash Standard* (SHA-256) —
  https://csrc.nist.gov/pubs/fips/180-4/upd1/final
- RFC 6962, *Certificate Transparency* (Merkle tree construction) —
  https://www.rfc-editor.org/rfc/rfc6962
  Note: KP26's Merkle leaf preimage is project-specific; see
  `docs/CONTAINER_SPEC.md` for the exact construction.
- RFC 8032, *Edwards-Curve Digital Signature Algorithm (EdDSA)* (Ed25519) —
  https://www.rfc-editor.org/rfc/rfc8032
- OpenSSL (Ed25519 signing implementation used by the engine) —
  https://www.openssl.org

## Compression codecs and formats (baselines and candidates)

- Zstandard (zstd) — https://github.com/facebook/zstd
- XZ Utils (xz / LZMA2) — https://tukaani.org/xz/
- Brotli — https://github.com/google/brotli
- gzip / DEFLATE, RFC 1951 and RFC 1952 —
  https://www.rfc-editor.org/rfc/rfc1951 ·
  https://www.rfc-editor.org/rfc/rfc1952
- WebP image format — https://developers.google.com/speed/webp
- FFmpeg (media probing/transcoding in the Python engine) —
  https://ffmpeg.org

## Android / mobile

- Android MediaCodec API reference —
  https://developer.android.com/reference/android/media/MediaCodec
- Android MediaExtractor / MediaMuxer —
  https://developer.android.com/reference/android/media/MediaExtractor ·
  https://developer.android.com/reference/android/media/MediaMuxer
- Web App Manifest / installable PWAs —
  https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps
- IndexedDB —
  https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API

## Quality measurement

- Peak signal-to-noise ratio (PSNR) —
  https://en.wikipedia.org/wiki/Peak_signal-to-noise_ratio
- Wang, Z., Bovik, A. C., Sheikh, H. R. & Simoncelli, E. P. (2004).
  "Image Quality Assessment: From Error Visibility to Structural
  Similarity." *IEEE Transactions on Image Processing*, 13(4), 600–612.
  https://doi.org/10.1109/TIP.2003.819861

## Prior art acknowledged (not claimed as novel)

Content-defined chunking, content-addressed/deduplicated storage,
verified archives and reproducible generation have established prior art,
including restic, BorgBackup, IPFS, BagIt/OCFL and Nix. KP26 Shrink's
contribution is the combination under one explicit preservation contract
with measured gates and in-file proof; see `docs/RESULTS_2026-12-24.md`.

- restic — https://restic.net
- BorgBackup — https://www.borgbackup.org
- IPFS — https://ipfs.tech
- BagIt, RFC 8493 — https://www.rfc-editor.org/rfc/rfc8493
- OCFL (Oxford Common File Layout) — https://ocfl.io
- Nix — https://nixos.org

## Licences

- GNU Affero General Public License v3.0 (code, `LICENSE`) —
  https://www.gnu.org/licenses/agpl-3.0.html
- Creative Commons BY-NC-ND 4.0 (documents, `LICENSE-DOCS.md`) —
  https://creativecommons.org/licenses/by-nc-nd/4.0/
- Citation File Format (CITATION.cff) — https://citation-file-format.github.io
