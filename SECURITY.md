# Security policy

**Author:** KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID https://orcid.org/0009-0008-5261-043X
**Affiliations:** 1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; 2) KP26 Research Lab, London, UK
*Conducted independently; not an official Brunel University London project.*

## Report a problem privately

Write to **kp26.research.lab@gmail.com**. Please do not open a public issue for it. You will get a reply within 14 days.

If the button "Report a vulnerability" is shown on this repository's [Security page](https://github.com/keyur140/kp26-shrink/security), you can use it too. On 25 December 2026 it was not switched on yet ([`ISSUES.md`](ISSUES.md), S5).

Good examples of what to report:

- a `.kp26` file that makes a tool write outside its folder, run code, or use far more memory or disk than it declares;
- a changed container that a tool still accepts as sealed;
- a way to make the app send anything to another place, or run script from a container;
- a password or a key that you found in this repository or in its history.

Confirmed problems are listed in [`ISSUES.md`](ISSUES.md) with the version that fixed them. The reporter is named there, if the reporter wishes.

## What KP26 Shrink is, and is not

KP26 Shrink packs files into sealed containers and checks the seal. It is a research prototype by one author.

- A seal shows that a container has not changed since it was sealed. It does **not** show who made it. Only a signature can do that, and only when you have the signer's public key from a place you trust.
- A seal does **not** show that a file is harmless. A sealed virus is still a virus.
- Nobody outside the lab has reviewed the security of this code ([`ISSUES.md`](ISSUES.md), S9).

## Trusted and untrusted

| Trusted | Untrusted: treated as hostile data |
|---|---|
| The code of this repository as you received it. You can compare it with [`SHA256SUMS.txt`](SHA256SUMS.txt) | Every `.kp26` file from someone else: its manifest, its names, its sizes, its payloads and its recipe |
| Python, your browser and your operating system | Text inside a manifest, wherever it is shown |
| A public key that you got from the signer in a way you trust | A signature without such a key |
| The files of the app after they were checked against the release list | The release list of the website itself. It is not signed (S1) |

## What the code must do

Each line has tests in [`tests/`](tests). They run on every change, on five versions of Python.

| # | Rule | Tests |
|---|---|---|
| 1 | A container that was changed after it was sealed is refused: by the engine, by the second checker and by the app. Nothing is repaired, and nothing is opened "a little" | `test_kp26shrink.py`, `test_app.py` |
| 2 | A name inside a container is one plain file name. It can never choose a folder or a drive | `test_security.py`: names, recipes, bundles |
| 3 | Unpacking never writes more than the manifest declares, and never more than 4 GiB (engine) or 2 GiB (app). A container has at most 10,000 entries | `test_security.py`: payload bombs. `test_app.py`: limits |
| 4 | A recipe is data for one of five built-in generators, with size limits. It is never code that gets run | `test_kp26shrink.py`, `test_security.py` |
| 5 | A payload goes only to the decoder that its type names. A payload cannot pose as a playlist that pulls in other files | `test_security.py`: payload decoders |
| 6 | When a container promises an exact copy and the rebuilt file has another SHA-256, nothing is written | `test_security.py`: exact promise. `test_kp26shrink.py`: exact means the same file |
| 7 | Text from a manifest is never printed raw to a terminal, and the app shows it as text only. The app carries a content security policy with no inline script | `test_security.py`: reports. `test_app.py`: page and rules |
| 8 | The app sends no file, no name and no statistics anywhere. It only loads its own files from its own address | `test_app.py`: the page's content security policy |
| 9 | The app updates only when the user asks, and only after every new file matches the release list | `test_app.py`: updates |
| 10 | `pack` refuses a file that `unpack` would refuse | `test_security.py` |
| 11 | A container has one layout ([`docs/CONTAINER_SPEC.md`](docs/CONTAINER_SPEC.md), "Layout"). The engine, the second checker and the app refuse every other file, and no single changed byte makes them disagree. So one file cannot show two contents | `test_layout.py` |
| 12 | A promise is checked before anything is written: "the same file", and "the same pixels or samples". A manifest whose promises contradict each other is refused | `test_what_is_kept.py`: what the container says |
| 13 | `sign` puts no signature on a container whose seal does not hold | `test_what_is_kept.py`: hardening |
| 14 | The app's unpackers for zstd, xz, bzip2 and Brotli treat their input as hostile: every length is checked, the output never grows past the declared size, and the result is handed out as an original only when its SHA-256 is right | `test_unpack.py`. `test_app.py`: open any container |

A test also taps through the app in a real browser on every change ([`tests/app_in_browser.mjs`](tests/app_in_browser.mjs); its limits are in [`ISSUES.md`](ISSUES.md), A8).

## Which version gets fixes

The newest release (v1.3.1: app 1.3.1 and engine 0.5.5), `main` (app 1.3.2 and engine 0.5.6) and the website (app 1.3.2). **Release v1.1.0 and its Android app file do not have the fixes of 25 December 2026** ([`ISSUES.md`](ISSUES.md), A4 and P2). Use the Android app file of v1.2.1.

## Open points that are known

They are listed in [`ISSUES.md`](ISSUES.md) under "Security": the unsigned update list (S1), framing by another website (S2), an old signing password in the history (S4), GitHub settings that only the author can switch on (S5), and no outside review (S9). The two ways of reading the ZIP wrapper (S3) are closed since engine 0.5.3 and app 1.1.2: a container has one layout.

## Secrets

The tools and the app need no password and no API key. The Android signing key and its password are not in the repository: `android/build-apk.sh` reads them from the environment. The actions in [`.github/workflows/`](.github/workflows) are pinned to exact commits.
