# KP26 Shrink OS (app)

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X · CC BY-NC-ND 4.0 (see ../LICENSE-DOCS.md)

End-to-end app for KP26 Shrink: add photos, videos, audio and files;
they are packed into sealed `.kp26` containers (same format as the
Python engine, Merkle integrity included), stored in your on-device
library (IndexedDB), and browsable with search, filters, previews and
a preservation-contract detail view. Open a single-file `.kp26` made by
the Python toolkit — the seal is verified before preview. Nothing is
uploaded anywhere.

Run: serve this folder over http(s) or open via a local server, e.g.
`python3 -m http.server -d app 8080`, then install as a PWA.
It works offline once it has been opened one time.

## Files

| File | What it is |
|---|---|
| `index.html` | the page: structure only, no script and no style inside it |
| `app.js` | all of the app's code |
| `app.css` | all of its styles |
| `sw.js` | the service worker: keeps a checked copy for offline use |
| `version.json` | the release list: version, what is new, SHA-256 of every file |
| `manifest.webmanifest`, `icon*.png`, `icon.svg`, `apple-touch-icon.png` | install name and icons |

**Edit the app only here, in `app/`.** Then run, from the repository root:

```
python3 tools/build_app.py
```

It writes `version.json` and copies the app to `docs/` (the website) and
to `android/app/src/main/assets/` (packed into the APK). The tests fail
if a copy or the list is out of date (`python3 tools/build_app.py --check`).
A new version of the app needs a new `APP_VERSION` in `app.js` and new
"notes" in `version.json`, written by hand in plain words: they are what
a person reads before pressing Update.

## Updates: the person decides

Nothing updates by itself. The app asks the website it came from for
`version.json` at most once a day, and when "Check for updates" (in
About) is pressed. That is a plain download: nothing about the person or
the library is sent. If there is a newer version, the app says so and
shows what is new. On "Update" it downloads the new files next to the old
ones, checks every file against its SHA-256 from the list, and only then
switches. If a file does not match or the connection drops, the version
already on the device stays. The first visit is saved the same way, file
by file, each checked.

Two honest limits. The list is not signed: the check catches a damaged or
half-finished upload, not someone who controls the website itself. And
there is one exception to "nothing updates by itself": a device that
still has the page of v1.1.0, which had no way to update at all, is moved
to the current version once, on its next visit.

The copy inside the Android APK does not update from the website; a
newer app there means a newer APK.

## Safety

A `.kp26` file is data from whoever made it. The app never puts anything
from a container, a file name or its own library into the page as HTML:
every piece of text is added as text. Every field of a manifest that the
app shows is checked first (text must be text, sizes whole numbers,
hashes 64 hex digits, names plain file names). The page carries a
content security policy that allows no inline script and no inline
style, and lets the page talk to its own address only. A container must
have the one layout of `docs/CONTAINER_SPEC.md`: the app walks a file
from its first byte and refuses anything else, as the two Python tools
do. See that page for the rules a container must keep.

## Scope

Honest scope v1.1.2: image shrink is WebP with a measured PSNR gate
(Smart >=30 dB, Max >=24 dB vs original at output dimensions,
transparency counted; failing candidates rejected, held exact
declared). A moving picture is always held exact. Video shrink (native
MediaCodec on Android, browser recode otherwise) is perceptual and
declared, but video PSNR is not measured in-app (quality_db null). A
shrunk copy lists what it does not carry (`reductions`), and a shrink
that ended exact is recorded (`fallback_to_exact`). Smart and Max keep
no original.
Files/audio gzip exact; Download restores original bytes + name,
SHA-256 checked, and never past the size the manifest declares.
Open/verify-all checks the layout of the container and recomputes all
entry hashes and the Merkle root. The
app restores `stored-raw` and `gzip` payloads itself; for containers
packed another way by the Python engine (zstd, xz, brotli, lossless
picture and sound formats, recipes) it shows and verifies them, and
points to `kp26shrink.py unpack` for the file. A bundle of several files
is unpacked with the Python engine. "Shrink again" works from the
stored copy: when that copy is not the original, the new quality figure
is measured against the copy, and the container says so. It replaces
the item in the library and does not ask first (`ISSUES.md`, A14). Full
codec candidate search stays in the Python engine.
