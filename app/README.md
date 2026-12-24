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
Offline shell via service worker.

Honest scope v1: browser packing shrinks images (WebP) and stores
other media exact; full codec candidate search stays in the Python
engine. Verification, contracts and format are identical.
