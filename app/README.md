# KP26 Shrink OS (app)

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X · CC BY-NC-ND 4.0 (see ../LICENSE-DOCS.md)

End-to-end app for KP26 Shrink: add photos, videos, audio and files;
they are packed into sealed `.kp26` containers (same format as the
Python engine, Merkle integrity included), stored in your on-device
library (IndexedDB), and browsable with search, filters, previews and
a preservation-contract detail view. Open any `.kp26` made by the
Python toolkit — the seal is verified before preview. Nothing is
uploaded anywhere.

Run: serve this folder over http(s) or open via a local server, e.g.
`python3 -m http.server -d app 8080`, then install as a PWA.
It works offline once it has been opened one time.

## Files

| File | What it is |
|---|---|
| `index.html` | the page: structure only, no script and no style inside it |
| `app.js` | the app's code |
| `unpack.js` | unpackers for zstd, xz, bzip2 and brotli, written here; also runs as a worker |
| `brotli-words.js` | the fixed word list of the brotli format: data from the brotli library, MIT licence |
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

Honest scope v1.3.2: image shrink is WebP with a measured PSNR gate
(Smart >=30 dB, Max >=24 dB vs original at output dimensions,
transparency counted; failing candidates rejected, held exact
declared). A moving picture is always held exact. Video shrink (native
MediaCodec on Android, browser recode otherwise) is perceptual and
declared, but video PSNR is not measured in-app (quality_db null). The
browser plays a video, unheard, and records it in real time: it keeps the
screen on, waits while the page is hidden, and refuses a copy that is not
whole. The Android app copies the sound packet by packet. Both refuse a
copy without a sound when the file itself says that it has one. A
shrunk copy lists what it does not carry (`reductions`), and a shrink
that ended exact is recorded (`fallback_to_exact`). Smart and Max keep
no original.
A sound is encoded again (AAC or Opus, below its own bitrate), decoded,
lined up with the original and compared as one channel (Smart >=15 dB,
Max >=8 dB SNR), and otherwise held exact. Advanced takes the person's
own settings, with the gates of Max; `tests/app_in_browser.mjs` changes
every one of them. Other files are gzip exact; Download restores stored bytes + name,
SHA-256 checked, and never past the size the manifest declares.
Open/verify-all checks the layout of the container and recomputes all
entry hashes and the Merkle root. The
app gives back the original from `stored-raw`, `gzip`, `zstd-19`, `xz-9`,
`lzma-9`, `bz2-9` and `brotli-11` payloads, also from a bundle; recipes
stay with `kp26shrink.py unpack`. A shrunk item finds its original when
an exact copy is in the library too. "Add a smaller copy" keeps the
Exact item; "Shrink again" replaces a copy after a question, and its
quality figure is measured against that copy, and the container says so.
A signature is checked with a public key the person picks. Full
codec candidate search stays in the Python engine.
