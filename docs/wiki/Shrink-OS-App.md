# KP26 Shrink OS App

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X

Installable PWA in `app/`: add photos, videos, audio and files; they
are sealed into `.kp26` containers on-device, stored in your library
(IndexedDB), and browsable with search, filters and previews. Open any
`.kp26` from the Python engine — seal verified before preview.
Nothing is uploaded anywhere. Hosted copy lives in `docs/` for
GitHub Pages.

## P0 verification and quality contract (v1.1.0, versionCode 13)

- Open / verify-all performs **full verification**: every entry hash
  recomputed and compared with `integrity.json`, Merkle root
  recomputed, manifest hash + canonical form + payload seal checked.
  Structured failures are named; tampered containers are refused.
- Image Smart/Max shrink is **PSNR-gated**: measured vs the original
  at output dimensions, Smart ≥30 dB, Max ≥24 dB, all trials recorded
  in the manifest; failing candidates are rejected and the file is
  held exact, declared.
- Video shrink is perceptual and declared, but video PSNR is **not
  measured in-app** (`quality_db: null`, `quality_measured: false`) —
  never claimed as measured.
- Exact (gzip) **Download file** restores the original bytes and
  original name, SHA-256 verified against `original_sha256` before
  download/share; mismatch is refused.
- Shrink-again records provenance (parent payload hash/strategy).
