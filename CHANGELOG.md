## Safety and updates (2026-12-25, app v1.1.1, engine v0.5.1-intelligent)

On `main` and on the website. Not yet a GitHub release: v1.1.0 stays the
archived release (APK versionCode 13, Zenodo, citation files) until the
author makes a new one. Found by a read-only check of the whole
repository on 2026-12-25; each fault below was reproduced before it was
fixed, and each fix has a test that fails without it.

**Two faults that needed a `.kp26` file made by someone hostile**
- App: text from a container's manifest (kind, strategy, name, contract,
  decision) was placed in the page as HTML, so a correctly sealed
  container could run script in the app. The app now builds the page
  from elements and text only, checks every field of a manifest before
  it is shown or stored, treats its own library the same way, and
  carries a content security policy with no inline script and no inline
  style. For that, script and styles moved out of `index.html` into
  `app.js` and `app.css`.
- Engine: `unpack` took the output name from inside the container, so a
  regenerative container (and a bundle) could write a file outside the
  working folder. Names inside a container must now be ONE plain file
  name; `unpack`, `verify` and the independent verifier refuse anything
  else, and `pack` refuses up front a file whose name it could not
  unpack again. The rule is in `docs/CONTAINER_SPEC.md` and is the same
  in the engine, the verifier and the app (tested against each other).

**More that the check and the tests turned up**
- App: it refused every container made by the Python engine ("manifest
  is not canonical JSON"), because it re-wrote numbers such as `30.0`
  in JavaScript's style before comparing. It now checks canonical form
  with numbers as written.
- App: no message was ever visible. One style rule hid every toast, so
  refusals, "duplicate skipped" and "vault health" were never seen.
- App: a `.gz` file that was stored as it is could not be downloaded
  back (it was unzipped on the way out and then failed its hash).
- App and engine: a small payload can no longer expand without limit.
  Decompression stops at the size the manifest declares (and at 4 GiB
  in the engine, 2 GiB in the app).
- Engine: containers made by the app now unpack byte for byte (they
  failed before). A promise of an exact copy is enforced: if the rebuilt
  data has another hash, nothing is written. Output is built in a
  temporary folder and moved into place only after the checks. A payload
  goes only to the decoder its type names (WebP, PNG or JPEG for
  pictures; FLAC, Ogg, MP3 or WAV for sound), so a payload that is
  really a playlist cannot make ffmpeg open other files.
- Engine and verifier: a broken `integrity.json` gives a clean REFUSED
  instead of a traceback; text from a manifest is quoted in one-line
  reports, so it cannot pose as part of the report or carry terminal
  control codes.
- App: "FULLY VERIFIED" is no longer shown for an old container that has
  a payload seal only; "Shrink again" seals the container it shows and
  says what its quality was measured against; sound stored gzipped can
  be played in the preview; the notice for a video that could not be
  shrunk gives the real reason; filter chips and cards work from the
  keyboard; the same file can be picked twice in a row.

**Updates: the person decides**
- The old service worker kept the first page it saw for ever, so nobody
  who had opened the app would have received a fix. New design, the
  lab's own: `version.json` lists the SHA-256 of every file; the app
  asks for it at most once a day or on "Check for updates"; on "Update"
  every file is downloaded, checked and only then switched to. A
  changed file or a damaged list is refused and the old version stays.
- One exception, once: a device still holding the v1.1.0 page is moved
  to this version on its next visit, because that page cannot update
  and has the fault above. The library stays.
- `tools/build_app.py` writes the list and copies `app/` to `docs/` and
  to the Android assets; the tests fail when a copy is out of date.
- PNG icons (192, 512, maskable, Apple touch) next to the SVG, for
  phones that do not take an SVG icon.

**Android wrapper (source only; the released APK is unchanged)**
- Only the app's own page is ever shown in the WebView; links open in
  the phone's browser. File names and error text handed to the page are
  written as proper JavaScript strings. Temporary file ids are letters
  and digits only. `allowBackup` is off, so the library is not copied
  to a cloud backup. Saving and sharing say plainly that they need
  Android 10 or newer instead of failing silently on Android 8 and 9.
  `build-apk.sh` packs all of the app's files and takes the version
  name from the app. These Java changes were compiled with `javac`
  against hand-written stand-ins for the Android classes, not against
  the Android SDK, and were not run on a phone: build and try the APK
  before giving it out.

**Tests:** 94 (was 44): 33 for hostile but correctly sealed containers
in the Python tools, 17 that run the app's own code and its service
worker under Node. They now run on every Python the project supports
(3.10, 3.11, 3.12, 3.13, 3.14) instead of 3.12 only. That is not for
show: while this change was being made, the new name rule passed on
3.12 and let `1:name.txt` through on 3.11, because it asked `pathlib`
what a drive is and `pathlib` changed its answer in 3.12. The rule is
now written out in full and asks nobody. In addition the app was driven
in a real browser (Chromium, by Playwright, not part of the automatic
tests; 146 checks): the proof files from the check, 43 hostile
containers, every kind of file out and back, the update path, the move
from the v1.1.0 page, a library left by the v1.1.0 page, seven screen
sizes, and the Android copy opened from a file.

**Not fixed here, stated so nobody assumes otherwise**
- The release list is not signed. It catches a damaged or half-finished
  upload, not someone who controls the website.
- GitHub Pages cannot send the header that stops other sites from
  framing the page.
- The app reads a container by its local file headers, the Python tools
  by its central directory; a container built to look different to the
  two is not detected as such (each tool still verifies what it reads).
- The old Android signing password is in the public history of
  `android/build-apk.sh`. Only the author can change the keystore
  password; an APK should not be signed with the old one.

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
