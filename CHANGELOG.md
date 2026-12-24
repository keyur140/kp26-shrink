## OSF registration approved + public launch (2026-12-24)
- OSF Preregistration (Study Plan) submitted and approved 2026-12-24,
  public: https://osf.io/sbda3/overview — DOI: [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3).
- Both PDFs uploaded to OSF Storage and verified listed:
  `OSF_Registration_KP26_Shrink.pdf`,
  `KP26_Shrink_Report_2026-12-24.pdf`.
- Repository made public; author connected it to Zenodo. GitHub
  Release v1.1.0 (APK versionCode 13 + PDFs) published and archived
  on Zenodo: [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748) (record https://zenodo.org/records/25616748;
  concept DOI [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747)).
- References added (KP26 Method/kp26kit foundation, ORCID, standards,
  codecs, prior art) in `docs/REFERENCES.md`, README, CITATION.cff
  and report PDF. 44/44 tests.

## P0 perfection pass (2026-12-24, app v1.1.0, versionCode 13)
- Removed the hardcoded Android signing password from
  `android/build-apk.sh`: credentials now come only from environment
  variables (`KP26_KEYSTORE_PASSWORD`, optional `KP26_KEY_PASSWORD`,
  `KP26_KEY_ALIAS`, `KP26_KEYSTORE`) with a clear error if unset.
  The old password exists in earlier private git history, so the
  signing keystore/password must be rotated before public launch.
- `.gitignore` hardened: keystores, APKs and `.idsig` files ignored.
- README Downloads wording corrected: no public Release/APK exists yet.
- Added colourful author PDFs: `docs/KP26_Shrink_Report_2026-12-24.pdf`
  and `docs/OSF_Registration_KP26_Shrink.pdf` (at that stage an OSF
draft; submitted later the same day, see entry above).
- P0 fixes: app full Merkle verification (entry hashes + Merkle root
  + manifest + payload seal, structured failures; verify-all counts
  full verification); image PSNR gate (Smart >=30 dB, Max >=24 dB,
  trials recorded, failing candidates rejected/held exact); video
  quality honest null/unmeasured declared contract; kp26store parity
  over unique physical chunks (duplicate/missing/corrupt/parity-loss
  repair tests); exact gzip restore (original bytes + name, SHA-256
  checked before download/share); shrink-again provenance recorded.
- Licence/author/version audit across repo; 44/44 tests (incl. Node
  tests of app verify/restore).

## App v1.1.0 compatibility pass (2026-12-24, same version)
- Responsive any-device/screen: small phone/tablet/desktop/landscape
  breakpoints, safe-area insets, no horizontal overflow (diagnostics
  wrap), 44px touch targets, auto-fit grid, scrollable detail sheet,
  progress bar no longer overlaps content, reduced-motion + contrast.
- Android: resizeable/large-screen/foldable config, supports-screens,
  safer WebView settings, openable file picker. minSdk 26 kept.
- PWA: orientation any, maskable icon, theme/background, categories.
- Device-test numbers recorded in README + RESULTS (×23.47 library).
- versionName stays 1.1.0; versionCode 12 so it installs over v1.1.0 (P0 pass: versionCode 13).

## App v1.1.0 (2026-12-24)
- Exact/Smart/Max shrink levels, image multi-quality trials, video bitrate tiers.
- Library intelligence: total saved, biggest win, sort, multi-select bulk download/remove, duplicate SHA-256 detection.
- Shrink-again, native share, copy SHA, verify-all vault health, diagnostics, onboarding hint, cancel.
- Fixed unwired mode buttons + missing progress element. Zero dependency.

# Changelog

## Review fixes + wiki + hosted app — 2026-12-24
- Hard constraints are hard (selection refuses, never relaxes).
- Hostile limits enforced at unpack boundary, not only in verifier.
- Store accounting physical (compressed bytes incl. parity) +
  logical dedup ratio named honestly.
- Snapshot manifest hash validated on every load.
- Parity chunk lengths stored; repair is O(1) lookup.
- Docs synchronised (README/NOTICE/vision); wiki pages in docs/wiki/;
  hosted Shrink OS copy in docs/ for GitHub Pages. 38 tests.

## KP26 Shrink OS app v1 — 2026-12-24
- Installable PWA (`app/`): on-device library (IndexedDB), add/drop
  photos/videos/audio/files, sealed .kp26 packing in browser (image
  WebP shrink, other media exact), browse/search/filter/preview,
  contract detail view, open Python-made .kp26 with seal check.
- Cross-compatibility tested both ways: JS-packed container verified
  by kp26verify.py; Python-packed container opened in JS, seal OK.
- CLI smoke test added (35 tests); fixed --hardware/--max-seconds wiring.

## 0.5.0-intelligent + kp26store 0.6.0 — 2026-12-24
- Pareto frontier recorded; hard constraints --max-seconds/--min-quality;
  hardware profiles; content features; benchmark history database.
- kp26store: content-defined chunking, content-addressed dedup store,
  incremental snapshots, partial reconstruction, XOR parity repair,
  health checks, preservation digital twin, lifecycle inspect.
- Adaptive-vs-fixed experiment on held-out assets (adaptive 3/3).
- 34 tests. Results: docs/RESULTS_2026-12-24.md.

## 0.4.0-trust — 2026-12-24
- Independent verifier `kp26verify.py` (no shared code with packer).
- Ed25519 signing (`keygen`/`sign`, OpenSSL), authenticity vs integrity.
- Hostile-archive defence: traversal, symlinks, duplicates, entry/size/
  ratio limits, recipe resource caps.
- Formal container spec + preservation contracts (Levels 1-4, R0-R4).
- Pareto frontier, content features, benchmark history database.
- 30 tests.

## 0.3.0-universal — 2026-12-24
- Segment-level quality gates (video/image/audio), A/V drift and
  resolution checks, VFR measurement fix.
- Container v2: canonical manifest, integrity.json, Merkle root,
  verify command, corruption refusal, v1 backward compatibility.
- Universal content sniffing, content analysis, Pareto profiles
  (smallest/quality/fast/balanced), decision explanations.
- Universal file strategies (zstd/xz/lzma/bz2/gzip/brotli/raw),
  never-grow stored-raw candidate.
- Regenerative mode: deterministic recipe generators, hash-gated.
- 23 tests; benchmark corpus v1 (14 assets, dev/held-out).

## 0.2.0-phase1 — 2026-12-24
- Measurement & verification foundation.

## 0.1.0 — 2026-12-24
- First kp26shrink toolkit: pack/try/unpack/info, sealed .kp26
  containers, exact/small/tiny gates, bundles, atomic shrink test.

## App v0.7.0 (2026-12-24)
- Download wiring fix, .kp26 open-in-app, persistent storage.

### App v0.9.0 (2026-12-24)
- Native Android video transcoding (MediaCodec AVC, 720p max, ~35% bitrate capped 1.5 Mbps, audio passthrough, rotation preserved) via chunked bridge; retry at 18% if not smaller, else held exact declared. Fixes video held exact x1 in Shrink mode.
- Launcher icon/logo (vector, zero dependency), header logo mark, About section (author, ORCID, affiliations, licence, modes, downloads, .kp26 open).
- Zero external dependencies: no CDN/libs, everything on-device in APK, offline.

## App v1.0.0 (2026-12-24)
- ROOT CAUSE FIX: native bridge was anonymous class; WebView hides its @JavascriptInterface methods on some Android versions -> silent stored-raw. Now public static Bridge class.
- Diagnostics/self-test panel in About (bridge, methods, AVC encoder, storage, download).
- Shrink fallback reason recorded in decision + toast, never silent.
- Remux interleaves audio/video by timestamp; transcoder stall guard.
