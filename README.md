<p align="center"><img src="assets/banner.svg" alt="KP26 Shrink: Verifiable Adaptive Storage and Reconstruction Engine. Exact, perceptual, regenerative: sealed, gated, checkable" width="100%"></p>

<p align="center">
<a href="https://keyur140.github.io/kp26-shrink/"><img src="https://img.shields.io/badge/live%20app-open-6a4ce2" alt="Open the live app"></a>
<a href="https://pypi.org/project/kp26-shrink/"><img src="https://img.shields.io/pypi/v/kp26-shrink?label=PyPI%20kp26-shrink" alt="PyPI kp26-shrink"></a>
<a href="https://huggingface.co/spaces/kp26-research-lab/kp26-shrink"><img src="https://img.shields.io/badge/Hugging%20Face-Space-ffcc4d" alt="Hugging Face Space"></a>
<a href="https://doi.org/10.17605/OSF.IO/SBDA3"><img src="https://img.shields.io/badge/OSF-plan%20registered%20SBDA3-00b894" alt="Plan registered on OSF: SBDA3"></a>
<a href="https://doi.org/10.5281/zenodo.25616747"><img src="https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25616747-1682d4" alt="DOI of all archived versions: 10.5281/zenodo.25616747"></a>
<a href="https://github.com/keyur140/kp26-shrink/actions/workflows/tests.yml"><img src="https://github.com/keyur140/kp26-shrink/actions/workflows/tests.yml/badge.svg?branch=main" alt="tests"></a>
<a href="https://scorecard.dev/viewer/?uri=github.com/keyur140/kp26-shrink"><img src="https://api.scorecard.dev/projects/github.com/keyur140/kp26-shrink/badge" alt="OpenSSF Scorecard"></a>
<a href="https://github.com/keyur140/kp26-shrink/wiki/KP26-checklist"><img src="https://img.shields.io/badge/KP26%20checklist-10%20of%2020-257de0" alt="KP26 Method checklist: 10 of 20"></a>
<a href="NOTICE.md"><img src="https://img.shields.io/badge/code-AGPL--3.0%20%2B%20commercial-666666" alt="Code: AGPL-3.0 or a commercial licence"></a>
<a href="LICENSE-DOCS.md"><img src="https://img.shields.io/badge/documents-CC%20BY--NC--ND%204.0-f47230" alt="Documents: CC BY-NC-ND 4.0"></a>
<a href="https://orcid.org/0009-0008-5261-043X"><img src="https://img.shields.io/badge/ORCID-0009--0008--5261--043X-a6ce39" alt="ORCID 0009-0008-5261-043X"></a>
</p>

# KP26 Shrink

**Pack a file into a sealed container that says what it promises to give back, and lets anyone check that promise. A research prototype.**

**KEYUR SHAILESHKUMAR PATEL**, KP26 Research Lab (independent) · ORCID [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X)<br>
**Affiliations:** 1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; 2) KP26 Research Lab, London, UK<br>
*Conducted independently; not an official Brunel University London project.*

## In plain words

It is easy to say that a file was made smaller "without loss", and hard to check it. KP26 Shrink turns this around. **You say first what must survive:**

- **Exact.** You get the same file back, byte for byte.
- **Perceptual.** You get a smaller version that stays close to the original. How close is measured and written down.
- **Regenerative.** The file can be made again from a small recipe, and the result is checked.

The tool then tries several ways of storing the file. It keeps the smallest one that keeps the promise, and seals it in a `.kp26` container together with the evidence: what was tried, what was measured, and what failed. Change one byte of the stored data, and the seal no longer fits.

The shrinking itself is done by well-known tools such as zstd, Brotli, WebP, Opus and HEVC. KP26 Shrink adds the promise, the measurement and the seal. **It is not a new compression method, and it does not claim to beat other tools.**

**[Try the app in your browser.](https://keyur140.github.io/kp26-shrink/)** Nothing is uploaded: your files stay on your device.

## Where it stands

| When | What |
|---|---|
| ✅ 24 Dec 2026 | The plan for the real test (benchmark v2) was registered on OSF: [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3) |
| ✅ 24 Dec 2026 | Release [v1.1.0](https://github.com/keyur140/kp26-shrink/releases/tag/v1.1.0): the Python tools, the app, and an Android app file. Archived on Zenodo: [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748) |
| ✅ 25 Dec 2026 | A check of the whole repository. Safety fixes, corrections, five of the open points fixed, and an app that opens every kind of `.kp26` with a file in it, as release [v1.2.1](https://github.com/keyur140/kp26-shrink/releases/tag/v1.2.1): app 1.2.1 with a new Android app file, engine 0.5.3 ([release notes](docs/RELEASE_v1.2.1.md), [what changed](CHANGELOG.md)) |
| ✅ 26 Dec 2026 | Sounds that get smaller in the app too, smaller videos whose picture and sound stay together, the **Advanced** page for settings of your own, and the Python package [`kp26-shrink`](https://pypi.org/project/kp26-shrink/) ([what changed](CHANGELOG.md)). Release v1.3.2 holds all of it, with a new Android app. In v1.3.0 and v1.3.1 the Advanced page is broken and the Android app file is missing ([known issues](ISSUES.md), A20 to A25, E22 and P8) |
| ✅ 27 Dec 2026 | Release [v1.4.0](https://github.com/keyur140/kp26-shrink/releases/tag/v1.4.0): JPEG photos can be repacked losslessly in Exact mode with the optional JPEG XL extra, kept only when the original JPEG comes back byte for byte, and the app gained Studio History and Trash pages and a clear **Restore original** button ([what changed](CHANGELOG.md)) |
| ⏳ Next | Build benchmark v2 as it was registered, and run it once |
| ⏳ Wanted | Someone outside the lab repeats a test ([how](https://github.com/keyur140/kp26-shrink/wiki/Check-it-yourself)) |

**Everything measured so far is exploratory.** The test files are few, and code made them up. The registered test has not been run. Nobody outside the lab has repeated anything yet.

## How it works

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 16, "rankSpacing": 28, "padding": 8}}}%%
flowchart TB
    A["Your file"] --> B["See what kind of file it is,<br/>from its content"]
    B --> C["Try several ways<br/>to store it"]
    C --> D{"Does this way<br/>keep the promise?"}
    D -->|yes| E["The smallest one is sealed<br/>in a .kp26 container,<br/>with the evidence"]
    D -->|no| F["Written down as failed.<br/>Never used"]
    E --> G["Anyone can check the seal<br/>and get the file back"]
    classDef a fill:#257de0,color:#fff,stroke:#257de0
    classDef b fill:#0e5f56,color:#fff,stroke:#0e5f56
    classDef c fill:#c2410c,color:#fff,stroke:#c2410c
    class A,B,C a
    class E,G b
    class D,F c
```

<p align="center"><img src="assets/architecture.svg" alt="The same steps as a drawing: any file, look at the content, candidates, gate, sealed container" width="760"></p>

## What a container promises

| Promise | In the Python tool | In the app | What you get back | How it is checked |
|---|---|---|---|---|
| **Exact** | `--mode exact` | Exact | The same file, byte for byte | The SHA-256 of what comes back must equal the original's. If it does not, nothing is written |
| **Perceptual** | `small` (the default), `tiny` | Smart, Max, Advanced | A smaller version, close to the original | The quality is measured against the original. In the Python tool: on average at least 30 dB (`small`) or 24 dB (`tiny`), and no part worse than 24 dB or 18 dB. A way of storing that stays below is refused |
| **Regenerative** | `--mode regenerative` | not in the app | The file, made again from a recipe | The file is made again when you unpack. Its SHA-256 must equal the one that was sealed when it was packed |

- The file stored as it is always counts as one of the ways. So the stored data never gets bigger than the file.
- `small` and `tiny` mode also try the plain compressors. When one of them is smaller than every lossy way, or when no lossy way passes the check, the file is kept without loss, and the container says so. What a smaller version does not carry (tags, for one) is listed in its container.
- **The app works differently in three points.** It also makes a large photo smaller in pixels, and measures the quality at the new size: at least 30 dB in Smart, 24 dB in Max. It does **not** measure the quality of a video that it made smaller, and the container says so. And it measures a sound as a whole, as one channel: at least 15 dB in Smart, 8 dB in Max. Moving pictures and all other files are always kept exact in the app.
- **Advanced** takes settings of your own, such as a size limit, pixels, a format or a bitrate. The limits for quality are those of Max, and the container lists the settings.
- A fourth level, "the same meaning", is named in the specification as research only. It is not offered and not claimed.

More: [Preservation contracts](https://github.com/keyur140/kp26-shrink/wiki/Preservation-Contracts) · [Container format](https://github.com/keyur140/kp26-shrink/wiki/Container-Format) · [The app](https://github.com/keyur140/kp26-shrink/wiki/Shrink-OS-App) · [Security model](https://github.com/keyur140/kp26-shrink/wiki/Security-Model)

## What was measured

All of it is exploratory. The full account, with what each test can and cannot show, is on the wiki page [Benchmarks and evidence](https://github.com/keyur140/kp26-shrink/wiki/Benchmarks-and-Evidence).

### Benchmark v1: 14 files made by code (24 Dec 2026)

<p align="center"><img src="assets/benchmark-chart.svg" alt="Bar chart of the shrink ratios of benchmark v1 on a log scale, from recipe records down to random bytes at 1.0" width="760"></p>

| File | What it is | Bytes | Stored | Ratio | Stored as | What comes back | Quality: average, worst part |
|---|---|---:|---:|---:|---|---|---|
| `aud-chirp.wav` | a 200 Hz tone | 352,878 | 33,628 | ×10.49 | Opus | a lossy copy | 36.89 dB, 36.56 dB |
| `aud-noise.wav` | noise | 384,078 | 384,078 | ×1.0 | stored as it is | the same file |  |
| `aud-sine.wav` | a 440 Hz tone | 352,878 | 29,102 | ×12.13 | Opus | a lossy copy | 43.01 dB, 41.72 dB |
| `bin-random.bin` | random bytes | 200,000 | 200,000 | ×1.0 | stored as it is | the same file |  |
| `code-sample.py` | a source file | 18,231 | 2,054 | ×8.88 | Brotli | the same file |  |
| `data-records.json` | 3,000 records | 73,576 | 11,401 | ×6.45 | Brotli | the same file |  |
| `doc-text.txt` | one line, 2,000 times | 86,000 | 55 | ×1563.64 | Brotli | the same file |  |
| `img-flat.png` | flat shapes | 1,998 | 110 | ×18.16 | WebP lossless | the same pixels, new file |  |
| `img-gradient.png` | a colour gradient | 2,043 | 1,542 | ×1.32 | WebP lossless | the same pixels, new file |  |
| `img-noisy.jpg` | a gradient with noise | 159,846 | 92,354 | ×1.73 | WebP | a lossy copy | 33.19 dB, 32.51 dB |
| `recipe-gradient.recipe.json` | recipe for a picture | 8,869 | 57 | ×155.6 | recipe | the same file, made again |  |
| `recipe-records.recipe.json` | recipe for 20,000 records | 826,640 | 52 | ×15896.92 | recipe | the same file, made again |  |
| `vid-mandel.mp4` | a moving pattern, 4 seconds | 432,328 | 186,353 | ×2.32 | HEVC | a lossy copy | 33.51 dB, 32.76 dB |
| `vid-testsrc.mp4` | a test pattern, 4 seconds | 226,778 | 157,443 | ×1.44 | HEVC | a lossy copy | 37.87 dB, 37.96 dB |

How to read it:

- **The big ratios come from files that are almost pure repetition**: one line written 2,000 times, or a file that a rule can make again. No photo and no recording behaves like that.
- **Noise and random bytes stay at ×1.0.** Nothing can shrink them. The tool stores them as they are and says so.
- **"The same pixels, new file" is not the same file.** In `small` mode the tool may pick a lossless picture format. Only `exact` promises the file itself.
- **Three rows come out differently with the engine of today (0.5.3).** The table is the saved run of 24 Dec 2026. Until engine 0.5.2 the tool tried no plain compressor on pictures, sound and video. Now it does, and for both tones and for the gradient a plain compressor is smaller and gives the same file back: 1,110, 4,372 and 231 bytes ([numbers](https://github.com/keyur140/kp26-shrink/wiki/Benchmarks-and-Evidence#is-the-tools-choice-the-smallest)).

Saved results: [`benchmark/RESULTS.md`](benchmark/RESULTS.md) and [`benchmark/RESULTS.json`](benchmark/RESULTS.json), with every candidate that failed.

### The same benchmark on a second machine (25 Dec 2026)

With engine 0.5.2: 14 of 14 rows chose the same way of storing, and 8 of 14 rows gave exactly the same size. The others depend on the version of a codec ([`benchmark/RERUN_2026-12-25.json`](benchmark/RERUN_2026-12-25.json)).

With engine 0.5.3 on the same machine: 11 of 14 rows chose the same way of storing, and again 8 of 14 gave the same size. The three rows with another choice are both tones and the gradient ([`benchmark/RERUN_2026-12-25_engine-0.5.3.json`](benchmark/RERUN_2026-12-25_engine-0.5.3.json)).

Both runs were done inside the lab, so they are not an independent check.

### A claim that did not hold

Until 25 Dec 2026 this page said that choosing per file ("adaptive") beat a fixed zstd baseline on 3 of 3 held-out files. That comparison was not like-for-like: for the sound and the picture, zstd had never been run, and the tool's result there was not the same file. With zstd really run on the same three files (engine 0.5.2):

| Held-out file | The tool's choice | zstd-19 | Smaller |
|---|---|---|---|
| `aud-sine.wav` | 29,412 bytes (Opus, a lossy copy) | 5,566 bytes (the same file) | zstd |
| `data-records.json` | 11,401 bytes (Brotli, the same file) | 12,439 bytes (the same file) | the tool |
| `img-gradient.png` | 1,536 bytes (WebP lossless, the same pixels in a new file) | 249 bytes (the same file) | zstd |
| **Total** | 42,349 bytes | 18,254 bytes | zstd |

So this experiment does not show that adaptive selection beats a fixed compressor.

With engine 0.5.3 the tool's choice is smaller than zstd-19 on all three files: 16,004 bytes against 18,254 in total. **That is no finding either.** zstd-19 is now one of the candidates for every file, so the tool cannot come out larger than it. Whether choosing per file beats the best single compressor on real files is what the registered test is for.

### One real video and one phone (written records)

These numbers come from the author's own files, which are private. There is no result file behind them, and nobody else can repeat them.

| Test, 24 Dec 2026 | Result | Measured quality |
|---|---|---|
| A real video of a crowd, 22,014,970 bytes, `small` mode | ×4.17 with HEVC | 40.32 dB |
| The same video, `tiny` mode | ×9.29 with HEVC | 37.37 dB |
| The author's phone, Android app v1.1.0, Smart mode: 6 items | 139.18 MB became 5.93 MB (×23.47) | not measured in this test |

Records: [`docs/REAL_VIDEO_TEST.md`](docs/REAL_VIDEO_TEST.md) and [`docs/RESULTS_2026-12-24.md`](docs/RESULTS_2026-12-24.md).

### What cannot work

Shrinking a file again and again does not go on for ever: it stops at a floor. And a hash cannot stand in for a file. In a small demonstration with a 2-byte hash, 200,000 files gave 137,450 collisions. A hash is an address, not a container. Run it: `python3 kp26atom.py`.

## Check it yourself

In your browser: open [the app](https://keyur140.github.io/kp26-shrink/), add a file in Exact mode, press **Verify all seals**, then download the file again. The app compares its SHA-256 with the original's before it hands the file over.

On your computer (Python 3.10 or newer, with `ffmpeg`, `zstd` and `xz`; the full list is in [`REPRODUCE.md`](REPRODUCE.md)):

```bash
git clone https://github.com/keyur140/kp26-shrink && cd kp26-shrink
python3 tools/sums.py --check                  # every file has the SHA-256 that is listed
pip install -r requirements.txt
python3 -m unittest discover -s tests          # 240 tests
python3 tools/check_numbers.py                 # every number on this page comes from a saved result
python3 kp26shrink.py pack photo.jpg --mode exact -o photo.kp26
python3 kp26verify.py photo.kp26               # a second program, which shares no code with the first
python3 kp26shrink.py unpack photo.kp26 -o back.jpg && sha256sum photo.jpg back.jpg
```

What each step shows: [Check it yourself](https://github.com/keyur140/kp26-shrink/wiki/Check-it-yourself). To run the benchmark again: [`REPRODUCE.md`](REPRODUCE.md).

## Use it

`pip install kp26-shrink` gives you the same tool as the command `kp26shrink`. Or run the file itself:

```bash
python3 kp26shrink.py try    photo.jpg                 # every way of storing it, as a table. Nothing is kept
python3 kp26shrink.py pack   photo.jpg                 # small mode: a smaller version with measured quality
python3 kp26shrink.py pack   song.wav --mode exact     # the same file back, byte for byte
python3 kp26shrink.py pack   clip.mp4 --mode tiny      # smaller still, with lower limits
python3 kp26shrink.py pack   records.recipe.json --mode regenerative
python3 kp26shrink.py pack   folder/                   # several files in one container
python3 kp26shrink.py info   archive.kp26              # the promise and all the evidence
python3 kp26shrink.py verify archive.kp26              # check the seal
python3 kp26shrink.py unpack archive.kp26              # check the seal, then give the file back
python3 kp26verify.py archive.kp26 --pubkey key.pem    # the second checker, also for a signature
```

| Part | What it is |
|---|---|
| [`kp26shrink.py`](kp26shrink.py) | The engine: pack, try, unpack, info, verify, sign |
| [`kp26verify.py`](kp26verify.py) | A second checker, written from the [specification](docs/CONTAINER_SPEC.md). It shares no code with the engine |
| [`app/`](app) | KP26 Shrink OS: the app for the browser, plain HTML, CSS and JavaScript with no outside code library (it carries the word list of the Brotli format, [see the notice](NOTICE.md)). [Open it](https://keyur140.github.io/kp26-shrink/) |
| [`android/`](android) | A thin Android wrapper around the same app. The newest app file is in release [v1.4.0](https://github.com/keyur140/kp26-shrink/releases/tag/v1.4.0). It is built and tried on virtual phones by the workflow `android` |
| [`kp26store.py`](kp26store.py) | An experiment: a store that cuts files into chunks, keeps each chunk once, and can rebuild one lost chunk per group |
| [`benchmark.py`](benchmark.py), [`tools/`](tools) | The benchmark, and the checkers of this repository |

The Python engine and the app are numbered separately: release v1.4.0 holds engine 0.5.6 and app 1.4.0, and the website has that app too. A release carries the number of the app.

## Find your way

| You want | Go to |
|---|---|
| The project explained step by step | [Wiki](https://github.com/keyur140/kp26-shrink/wiki) · [FAQ](https://github.com/keyur140/kp26-shrink/wiki/FAQ) · [Glossary](https://github.com/keyur140/kp26-shrink/wiki/Glossary) |
| The evidence, with its limits | [Benchmarks and evidence](https://github.com/keyur140/kp26-shrink/wiki/Benchmarks-and-Evidence) |
| The registered plan | [OSF SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3) · [the record](OSF_REGISTRATION.md) · [the text](docs/OSF_REGISTRATION_PACK.md) |
| What is known to be wrong or missing | [Known issues](ISSUES.md) |
| Who decided what, and what changed | [Decisions](DECISIONS.md) · [Deviations](DEVIATIONS.md) · [Changelog](CHANGELOG.md) |
| To repeat it | [Check it yourself](https://github.com/keyur140/kp26-shrink/wiki/Check-it-yourself) · [`REPRODUCE.md`](REPRODUCE.md) |
| How far the project follows the KP26 Method | [Checklist: 10 of 20](https://github.com/keyur140/kp26-shrink/wiki/KP26-checklist) |
| The format in full detail | [`docs/CONTAINER_SPEC.md`](docs/CONTAINER_SPEC.md) · [`docs/PRESERVATION_CONTRACTS.md`](docs/PRESERVATION_CONTRACTS.md) |
| To ask, correct or help | [Open an issue](https://github.com/keyur140/kp26-shrink/issues/new/choose) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) |

## Honest limits

- **No confirmatory result exists.** The registered test is not built. Every number here is exploratory.
- **Nobody outside the lab has repeated a test or reviewed the security.**
- **Real photos and videos shrink far less than the made-up files.** In the tests so far they only got smaller with loss.
- **A smaller version is not the original, and the original is not kept beside it.** That holds for `small` and `tiny` mode and for Smart and Max in the app. What a smaller version does not carry is listed in its container. Use `exact` when the file itself matters.
- **The sound of a video is not measured.** In `small` and `tiny` mode it is encoded again with a lossy codec. Only its channels and its timing are checked.
- **The Android app of v1.1.0 does not have the safety fixes.** Use the one of v1.4.0. The Android app does not update by itself.
- **The Android app of v1.1.0 and v1.2.1 can lose the sound of a video that it makes smaller**, on Android 11 and newer. v1.3.2 repairs that. Play the videos that an older one made before you delete their originals ([known issues](ISSUES.md), A24).
- **The app's update list is not signed.** It catches a damaged upload, not someone who controls the website.

All known issues, open and fixed, are in [`ISSUES.md`](ISSUES.md).

## Earlier work this builds on

Every part existed before: stores that keep each chunk once (restic, Borg), addressing by content (IPFS), checked archives (BagIt, OCFL), and builds that can be made again (Nix). What KP26 Shrink does is put them together around one promise for each file, with measured limits and the evidence sealed inside. It is integration, not invention. The way of working comes from the author's [KP26 Method](https://github.com/keyur140/kp26-method). References: [`docs/REFERENCES.md`](docs/REFERENCES.md).

## How to cite

The code (release v1.4.0):

> PATEL, KEYUR SHAILESHKUMAR (2026). *KP26 Shrink: Verifiable Adaptive Storage and Reconstruction Engine* (Version 1.4.0) [Computer software]. KP26 Research Lab. Zenodo. https://doi.org/10.5281/zenodo.25616747

The registered plan:

> PATEL, K. S. (2026). *KP26 Shrink* [Preregistration, registered 24 December 2026]. OSF. https://doi.org/10.17605/OSF.IO/SBDA3

Or use "Cite this repository" on this page ([`CITATION.cff`](CITATION.cff)). This DOI stands for all versions and leads to the newest archived one. Each archived version also has its own: v1.1.0 is [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748).

## Use of AI assistance

Code and documents were developed with AI assistance (Claude / Muse) under the author's direction. Research ideas, design decisions and responsibility are the author's. AI tools are not authors. The decisions on record are in [`DECISIONS.md`](DECISIONS.md).

## Licence

Code: AGPL-3.0-only ([`LICENSE`](LICENSE)), or a paid commercial licence ([`COMMERCIAL.md`](COMMERCIAL.md)). Documents: CC BY-NC-ND 4.0 ([`LICENSE-DOCS.md`](LICENSE-DOCS.md)), or a commercial licence. Which part has which licence: [`NOTICE.md`](NOTICE.md).

*KP26 Research Lab is the author's personal research name. It is not a registered company.* Contact: kp26.research.lab@gmail.com · GitHub [@keyur140](https://github.com/keyur140)
