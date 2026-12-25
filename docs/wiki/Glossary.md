# Glossary

*Words used on these pages, in easy language. Questions and answers are in the [FAQ](FAQ).*

| Word | What it means here |
|---|---|
| **AGPL-3.0** | The free software licence of the code. You may use, study, change and share it. If you offer a changed version as a service over a network, you must share your source too |
| **Baseline** | The simple method that a new method is compared with. A comparison is only fair when the baseline was really run on the same files |
| **Bundle** | One container that holds several files |
| **Byte for byte** | Every single byte is the same. The file is identical, not just similar |
| **Candidate** | One way of storing a file that the tool tries. All candidates are written into the manifest, also the ones that failed |
| **Canonical JSON** | JSON written by fixed rules (sorted keys, no extra spaces), so the same content always gives the same bytes and the same hash |
| **Codec** | A program that encodes pictures, sound or video, such as WebP, Opus or HEVC |
| **Confirmatory** | A test whose questions and rules were fixed and registered before it was run. Its result counts as evidence. The opposite is *exploratory* |
| **Container** | A `.kp26` file: an ordinary ZIP archive with the contract, the stored data and the seal |
| **Contract** (preservation contract) | What a container promises to give back, and the evidence for it. There are four [levels](Preservation-Contracts) |
| **CRF** | A quality setting of video encoders. A higher number means a smaller file and lower quality |
| **dB** (decibel) | The unit in which closeness to the original is measured here. More is better |
| **DOI** | A permanent link to a published item, such as a registered plan or an archived release |
| **Ed25519** | The kind of digital signature the Python tool uses. The app can check it |
| **Exact** | The promise that the same file comes back, byte for byte |
| **Exploratory** | A test done to learn and to find mistakes. Its numbers are honest, but they are not proof. Everything measured so far is exploratory |
| **Fallback** | A shrink mode that ends without loss, because no lossy candidate passed its gate. The container says so (`fallback_to_exact`). It is never silent |
| **Fingerprint** | Another word for a SHA-256 hash |
| **Gate** | A check with a fixed limit. A candidate that does not pass its gate is not used |
| **Hash** | A short value worked out from data. Change the data and the hash changes. It shows that two things are the same. It cannot be turned back into the data |
| **Held-out** | Test files that are kept aside and never used while a method is being tuned |
| **Layout** | The order of the bytes of a container: the entries, then the list of them, then the end record, and nothing else. A file with another layout is [refused](Container-Format#one-layout) |
| **Like-for-like** | A comparison where both sides do the same job, for example both give back the same file. A lossy result against a lossless one is not like-for-like |
| **Lossless** | Nothing is lost. Careful: a lossless picture or sound *format* gives back the same pixels or samples, but in a new file. Only a container that says `exact_reconstruction: true` gives back the same file |
| **Lossy** | Something is lost to make the file smaller. How much is what the quality number measures |
| **Manifest** | `manifest.json` inside a container: the contract and all the evidence |
| **Merkle root** | One hash over the hashes of all entries. If any entry changes, the root changes |
| **Mode** | What you ask for: `exact`, `small`, `tiny` or `regenerative` in the Python tool; Exact, Smart or Max in the app |
| **Not carried** (`reductions`) | The list, inside a container, of what a smaller version leaves out: tags, for one. The quality number is measured on what is kept, and this list says the rest |
| **Not tried** | A candidate that cannot hold what a file has, such as JPEG for a picture with transparency. It is written into the manifest with the reason, and it can never win |
| **OSF** | The Open Science Framework, a public service where study plans are registered with a date |
| **Payload** | The stored data inside a container |
| **Perceptual** | Smaller, and close to the original for the eye or the ear, but not the same file |
| **Profile** | Which passing candidate wins: the smallest (the default), the one that keeps the most, the quickest that still makes the file smaller, or a balance |
| **PSNR** | Peak signal-to-noise ratio: how close a picture or video is to the original, in dB |
| **PWA** | A web page that can be installed like an app and works without a connection |
| **Recipe** | A small description from which a file can be made again, for example "this line, 2,000 times" |
| **Regenerative** | The promise that a recipe makes the same file again, checked by its SHA-256 |
| **Registered plan** (preregistration) | A plan made public with a date before the test is run, so the questions cannot be changed afterwards |
| **Same pixels or samples** (`canonical_exact`) | What a lossless picture or sound format gives back: every pixel or sample of the original, in a new file. It is not the same file |
| **Seal** | `integrity.json` inside a container: the hashes of all entries and their Merkle root |
| **Service worker** | The part of the app that keeps a checked copy on your device, so it works without a connection |
| **SHA-256** | The hash function used everywhere in this project. It gives 64 hex characters |
| **Signature** | Proof of who sealed a container, made with a secret key and checked with the matching public key |
| **SNR** | Signal-to-noise ratio: how close a sound is to the original, in dB |
| **Strategy** | The candidate that won, for example `brotli-11` or `webp-q80` |
| **Stored as it is** | The file is put into the container unchanged (`stored-raw`). This is always one of the candidates, so a payload never grows |
| **Worst part** | The quality in the worst place: the worst of 16 tiles of a picture, or the worst second of a sound or a video. For sound with several channels it is the worst second of the worst channel. It stops an average from hiding damage |
| **Zenodo** | A public archive that gives each release its own DOI |
| **zstd, xz, Brotli, gzip, bzip2, LZMA** | Lossless compressors for any kind of file. They give back the same bytes |
