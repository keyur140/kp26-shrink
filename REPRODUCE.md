<!--
KP26 Shrink — KP26 Research Lab
Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent)
ORCID: https://orcid.org/0009-0008-5261-043X
Affiliations: 1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK;
              2) KP26 Research Lab, London, UK
Note: Conducted independently; not an official Brunel University London project.
License: CC BY-NC-ND 4.0 (this document); code AGPL-3.0-only or commercial licence (see COMMERCIAL.md).
-->
# How to reproduce KP26 Shrink

Everything needed to check the code and to repeat the benchmark is in this repository. You do not need to contact the author. A shorter version for a first look is the wiki page [Check it yourself](https://github.com/keyur140/kp26-shrink/wiki/Check-it-yourself).

**Nobody outside the lab has done this yet.** If you do, please tell us what you got: [reproduction form](https://github.com/keyur140/kp26-shrink/issues/new?template=reproduction.yml). A result that does not match is as welcome as one that does.

| What | Can you repeat it? |
|---|---|
| The tests | Yes: step 3 |
| The repository is unchanged, and the pages show the saved numbers | Yes: step 4 |
| Benchmark v1 (14 made-up files) | Yes: step 5. The choices should match. Some sizes depend on your versions of the codecs |
| The comparison with plain compressors | Yes: step 5 |
| The collision demo | Yes: step 6 |
| The live app equals the repository | Yes: step 7 |
| The checks of the app in a real browser | `node tests/app_in_browser.mjs`, with Node 22, Chrome or Chromium and ffmpeg. The checks of 25 Dec 2026 were run by hand with another script, which is not in this repository ([`ISSUES.md`](ISSUES.md), A8) |
| The phone test and the real video | **No.** The files are private. The numbers are written records ([`ISSUES.md`](ISSUES.md), B5) |
| The registered test (benchmark v2) | Not yet. It is not built ([`OSF_REGISTRATION.md`](OSF_REGISTRATION.md)) |

| Archive | Link |
|---|---|
| The registered plan | https://doi.org/10.17605/OSF.IO/SBDA3 |
| The code of release v1.1.0, archived on Zenodo | https://doi.org/10.5281/zenodo.25616748 |
| All versions on Zenodo | https://doi.org/10.5281/zenodo.25616747 |
| The code (this repository) | https://github.com/keyur140/kp26-shrink |

## 1. Get the exact files

```bash
git clone https://github.com/keyur140/kp26-shrink && cd kp26-shrink
python3 tools/sums.py --check        # every file against SHA256SUMS.txt
sha256sum -c --quiet SHA256SUMS.txt  # the same check without Python
```

Release `v1.4.0` is the newest (app 1.4.0, engine 0.5.6). Release `v1.3.2` holds app 1.3.2 and engine 0.5.6. Release `v1.2.1` holds the fixes of 25 December 2026 (app 1.2.1, engine 0.5.3). To look at exactly that version: `git checkout v1.2.1`. Release `v1.1.0` is older: engine 0.5.0, app 1.1.0, and no `SHA256SUMS.txt` yet.

The archived copy of v1.1.0 on Zenodo is one file, `keyur140/kp26-shrink-v1.1.0.zip`: 195,821 bytes, MD5 `8c62e041bdcc34e8e70a769a590f0fca` (as Zenodo showed it on 25 December 2026).

## 2. Set up

You need Python 3.10 or newer, and these tools on your system:

| Tool | Needed for |
|---|---|
| `ffmpeg` and `ffprobe` | sound and video |
| `zstd`, `xz` | two of the byte compressors |
| `openssl` | signing |
| Node.js | the tests of the app. Without it they are skipped |

```bash
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                          # numpy, Pillow, brotli
```

The Python packages are not pinned to exact versions. The run on a second machine (step 5) used numpy 2.5.5, Pillow 13.0.0 and brotli 1.2.1 on Python 3.13.

## 3. Run the tests

```bash
python3 -m unittest discover -s tests      # 207 tests
```

They take about 20 seconds on the machine used here. GitHub runs them on every change, on Python 3.10, 3.11, 3.12, 3.13 and 3.14 ([tests](https://github.com/keyur140/kp26-shrink/actions/workflows/tests.yml)). The tools are tested on Linux only.

| Test file | What it covers |
|---|---|
| [`tests/test_kp26shrink.py`](tests/test_kp26shrink.py) | The engine: gates, round trips, damaged containers, exact means the same file, random bytes stay as they are, recipes, signing, the store |
| [`tests/test_security.py`](tests/test_security.py) | Hostile containers with a correct seal: names, sizes, decoders, reports |
| [`tests/test_app.py`](tests/test_app.py) | The app's own code and its service worker under Node.js: manifest rules, containers crossing between app and engine, the update list |
| [`tests/test_tools.py`](tests/test_tools.py) | The two checkers of step 4, each broken on purpose. And the PDFs: the two that are on OSF are unchanged, and the corrected copies are what the script makes |

## 4. Check the repository against itself

```bash
python3 tools/sums.py --check              # every file has the SHA-256 that is listed
python3 tools/check_numbers.py --list      # every number on the pages, with the place it comes from
python3 tools/build_app.py --check         # the app on the website and for Android is the app in app/
```

`check_numbers.py` reads the front page, the wiki and the diagrams. Every ratio, quality value, size and count of tests there must be in a saved result, in the settings of the code, or in a written record that is named. It is a screen: it cannot know whether a value belongs to the sentence it stands in.

The two corrected PDFs in `docs/` can be made again with `python3 tools/generate_pdfs.py some-folder`. The same text gives the same bytes, and a test compares them. The two PDFs of 24 December 2026 are files of record and are never written again ([`OSF_REGISTRATION.md`](OSF_REGISTRATION.md)).

## 5. Run benchmark v1 again

```bash
python3 tools/rerun_benchmark.py           # runs in a temporary folder and changes nothing here
python3 tools/rerun_benchmark.py --write   # also saves benchmark/RERUN_<today>_engine-<version>.json
```

The tool makes the 14 test files again, packs each one, and sets every row beside the saved result of 24 December 2026 ([`benchmark/RESULTS.json`](benchmark/RESULTS.json)). Then it runs zstd, xz, LZMA, bzip2, gzip and Brotli on every test file, so the engine's choice can be compared with plain compressors.

Do not run `python3 benchmark.py` in the repository itself unless you mean to replace the saved results: it writes `benchmark/RESULTS.json`, `benchmark/RESULTS.md` and a new line in `benchmark/history.jsonl`. The same goes for `experiment_adaptive.py` and `benchmark/ADAPTIVE_EXPERIMENT.json`.

**What to expect.** On a second machine of the lab, 25 December 2026, with the engine of today ([`benchmark/RERUN_2026-12-25_engine-0.5.3.json`](benchmark/RERUN_2026-12-25_engine-0.5.3.json)) and with the engine before it ([`benchmark/RERUN_2026-12-25.json`](benchmark/RERUN_2026-12-25.json)):

| Compared with the saved run of 24 December 2026 | Engine 0.5.3 | Engine 0.5.2 |
|---|---|---|
| Rows with the same choice of strategy | 11 of 14 | 14 of 14 |
| Rows with the same stored size | 8 of 14 | 8 of 14 |
| Test files that are byte for byte the same | 8 of 14 | 8 of 14 |

With engine 0.5.3 three rows have another choice than the saved run: both tones and the gradient are now kept without loss by a plain compressor ([`ISSUES.md`](ISSUES.md), E4). Three more rows differ in size only: both video rows (another version of ffmpeg writes other bytes) and `code-sample.py`, which is `benchmark.py` three times over and so changes with it. With engine 0.5.2 both Opus rows and one picture row (another version of the WebP library) differed in size as well. If your choices differ from these, that is worth a report.

| | Saved run, 24 Dec 2026 | Second machine, 25 Dec 2026 |
|---|---|---|
| Engine | 0.4.0-trust | 0.5.2-intelligent, then 0.5.3-intelligent |
| System | Linux 7.0.0-58-generic, x86_64 | Linux 6.18.44, x86_64 |
| Python | not recorded | 3.13.18 |
| ffmpeg | not recorded | 6.1.1 |
| zstd, xz, brotli | not recorded | 1.5.6, 5.4.5, 1.2.1 |
| Pillow, numpy | not recorded | 13.0.0, 2.5.5 |

**The claim that did not hold.** `experiment_adaptive.py` reported "adaptive wins on 3 of 3 held-out files". Its baseline was not like-for-like ([`ISSUES.md`](ISSUES.md), B2). The rerun tool prints the same three files with zstd really run. With engine 0.5.2 the tool was smaller on 1 of 3. With engine 0.5.3 it is smaller on 3 of 3, and that follows from how it is built now: zstd-19 is one of its own candidates on every file, so it cannot come out larger ([what this does and does not show](https://github.com/keyur140/kp26-shrink/wiki/Benchmarks-and-Evidence#adaptive-beats-fixed-a-claim-that-did-not-hold)).

## 6. The collision demo

```bash
python3 -c "import kp26atom, json; print(json.dumps(kp26atom.hash_only_test()))"
```

It makes 200,000 small files, keeps only the first 2 bytes of each SHA-256, and counts how many files share a value with an earlier one. Expected: `"collisions": 137450`. A hash is an address, not a container.

## 7. The live app equals the repository

```bash
base=https://keyur140.github.io/kp26-shrink
curl -s $base/version.json | diff - docs/version.json && echo "the list is the same"
for f in index.html app.js app.css sw.js manifest.webmanifest; do
  curl -s $base/$f | sha256sum | cut -d' ' -f1; sha256sum docs/$f | cut -d' ' -f1
done                                       # each pair of lines must be equal
```

`docs/version.json` lists the SHA-256 of the nine files of the app's page. The app checks the same list before it takes an update. The service worker `sw.js`, which does that checking, is not in the list, so it is compared with the repository here. The list is not signed ([`ISSUES.md`](ISSUES.md), S1).

## 8. Tell us what you got

[Reproduction form](https://github.com/keyur140/kp26-shrink/issues/new?template=reproduction.yml). Please name your system, your Python and the first line of `ffmpeg -version`.
