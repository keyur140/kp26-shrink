# Benchmarks and evidence

*KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X)*

**Everything on this page is exploratory.** The registered test (benchmark v2) has not been run. The numbers below show what the tool did on the files it was tried on. They do not show that it is better than other tools, and two of the early claims did not survive a closer look. Both are told here in full.

## What kind of evidence there is

| Test | When | What it can show | What it cannot show |
|---|---|---|---|
| [Benchmark v1](#benchmark-v1-14-made-up-files): 14 made-up files | 24 Dec 2026 | The tool runs, seals and verifies on every kind of file. Random data is not shrunk | Anything about real photos, music or video |
| [The same run on a second machine](#the-same-run-on-a-second-machine) | 25 Dec 2026 | Which rows come out the same elsewhere | That an outside person could repeat it. It was done inside the lab |
| [The same run with engine 0.5.3](#the-same-run-with-engine-053) | 25 Dec 2026 | What the fixes of that day change in the table | Anything new about real media. It is the same made-up files on the same second machine |
| [One real video](#one-real-video) | 24 Dec 2026 | The tool handles a real phone video and its limits hold | Anything general. The video is private, so nobody can repeat it |
| [One phone, one library](#one-phone-one-library) | 24 Dec 2026 | The app works on a real phone | Quality. The app does not measure video quality |
| [The registered test](#the-registered-test-not-run-yet) | not run | Nothing yet | |

## Benchmark v1: 14 made-up files

Code makes 14 small test files from fixed numbers: tones, noise, simple pictures, two short videos, text, a table, a source file, random bytes and two recipes. Then it packs each one in `small` mode (the recipes in `regenerative` mode), verifies the container, and writes the table. The saved run is from 24 Dec 2026 with engine 0.4.0-trust. Result files: [RESULTS.md](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/RESULTS.md) and [RESULTS.json](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/RESULTS.json), which also holds every candidate that failed.

| File | What it is | Original bytes | Stored bytes | Ratio | Chosen | What comes back | Quality | Worst part |
|---|---|---:|---:|---:|---|---|---:|---:|
| `aud-chirp.wav` | a 200 Hz tone | 352,878 | 33,628 | ×10.49 | Opus 48 kbit/s | a lossy copy | 36.89 dB | 36.56 dB |
| `aud-noise.wav` | noise | 384,078 | 384,078 | ×1.0 | stored as it is | the same file | | |
| `aud-sine.wav` | a 440 Hz tone | 352,878 | 29,102 | ×12.13 | Opus 48 kbit/s | a lossy copy | 43.01 dB | 41.72 dB |
| `bin-random.bin` | random bytes | 200,000 | 200,000 | ×1.0 | stored as it is | the same file | | |
| `code-sample.py` | a source file | 18,231 | 2,054 | ×8.88 | Brotli | the same file | | |
| `data-records.json` | 3,000 records | 73,576 | 11,401 | ×6.45 | Brotli | the same file | | |
| `doc-text.txt` | one line, 2,000 times | 86,000 | 55 | ×1563.64 | Brotli | the same file | | |
| `img-flat.png` | flat shapes | 1,998 | 110 | ×18.16 | WebP lossless | the same pixels in a new file | | |
| `img-gradient.png` | a colour gradient | 2,043 | 1,542 | ×1.32 | WebP lossless | the same pixels in a new file | | |
| `img-noisy.jpg` | a gradient with noise | 159,846 | 92,354 | ×1.73 | WebP quality 80 | a lossy copy | 33.19 dB | 32.51 dB |
| `recipe-gradient.recipe.json` | recipe for a picture | 8,869 | 57 | ×155.6 | recipe | the same file, made again | | |
| `recipe-records.recipe.json` | recipe for 20,000 records | 826,640 | 52 | ×15896.92 | recipe | the same file, made again | | |
| `vid-mandel.mp4` | a moving pattern, 4 seconds | 432,328 | 186,353 | ×2.32 | HEVC | a lossy copy | 33.51 dB | 32.76 dB |
| `vid-testsrc.mp4` | a test pattern, 4 seconds | 226,778 | 157,443 | ×1.44 | HEVC | a lossy copy | 37.87 dB | 37.96 dB |

How to read it:

- **The big ratios come from files that are almost pure repetition.** `doc-text.txt` is one line written 2,000 times. A recipe file stands for a file that a rule can make again. No photo or recording behaves like that.
- **Noise and random bytes stay at ×1.0.** Nothing can shrink them. The tool stores them as they are and says so. It never makes a file bigger.
- **"The same pixels in a new file"** is not the same file. In `small` mode the tool may pick a lossless picture format. The picture then looks identical, but the bytes of the file differ ([what Exact means](Preservation-Contracts#level-1-exact)).
- For `vid-testsrc.mp4` the worst second (37.96 dB) is above the average (37.87 dB). That is not a typing mistake. The average is worked out from the mean error over all frames, the worst second from the mean of the frames' dB values, and the two ways of averaging differ. One definition for both is on the list for benchmark v2.
- `code-sample.py` is the benchmark's own source code, three times. So this row changes whenever the benchmark is edited, and its numbers from different days cannot be compared.
- **Three rows come out differently with the engine of today.** The table is the saved run of 24 Dec 2026. With engine 0.5.3 both tones and the gradient are kept without loss, at a smaller size ([below](#the-same-run-with-engine-053)).

## Is the tool's choice the smallest?

Until engine 0.5.2 it was not always, and this was only noticed on 25 Dec 2026. In `small` and `tiny` mode the tool tried picture, sound and video codecs on such files, but no plain compressor. For three of the eight media test files, a plain lossless compressor gave a smaller result than the tool's choice, and it gave back the same file.

Since engine 0.5.3 the plain compressors are tried on every file. The same three files, on the same machine:

| File | The tool's choice with engine 0.5.2 | The tool's choice with engine 0.5.3 |
|---|---|---|
| `aud-chirp.wav` | 33,536 bytes (Opus, a lossy copy) | 1,110 bytes (Brotli, the same file) |
| `aud-sine.wav` | 29,412 bytes (Opus, a lossy copy) | 4,372 bytes (xz, the same file) |
| `img-gradient.png` | 1,536 bytes (WebP lossless, the same pixels in a new file) | 231 bytes (Brotli, the same file) |

On the other five (the noise, the noisy photo, the flat shapes and both videos) the choice is the same with both engines, and no plain compressor is smaller. So with engine 0.5.3 a plain compressor is smaller than the tool's choice on 0 of the 8 files. The two runs are saved: [RERUN_2026-12-25.json](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/RERUN_2026-12-25.json) and [RERUN_2026-12-25_engine-0.5.3.json](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/RERUN_2026-12-25_engine-0.5.3.json).

**This is how the tool is built now. It is not a finding.** The plain compressors are among the candidates, so the smallest candidate that passes can never be larger than one of them. And pure tones and smooth gradients are far more regular than real recordings, so these rows say little about real media. What the fault was is in the [known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), E4.

## "Adaptive beats fixed": a claim that did not hold

**What was claimed on 24 Dec 2026.** On three held-out test files, choosing a strategy per file ("adaptive") beat a fixed zstd baseline on 3 of 3 files, with 42,045 bytes against 368,572 bytes in total. The saved result is [ADAPTIVE_EXPERIMENT.json](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/ADAPTIVE_EXPERIMENT.json).

**What the saved result really compares.** For the sound and the picture, the baseline was the unchanged file. zstd was never run on them, because the tool does not try it on media. So two of the three "wins" are a codec against no compression at all.

**The same three files, with zstd really run** (second machine, 25 Dec 2026, engine 0.5.2):

| Held-out file | The tool's choice | zstd-19 | Smaller |
|---|---|---|---|
| `aud-sine.wav` | 29,412 bytes (Opus, a lossy copy) | 5,566 bytes (the same file) | zstd |
| `data-records.json` | 11,401 bytes (Brotli, the same file) | 12,439 bytes (the same file) | the tool |
| `img-gradient.png` | 1,536 bytes (WebP lossless, the same pixels in a new file) | 249 bytes (the same file) | zstd |
| **Total** | 42,349 bytes | 18,254 bytes | zstd |

The tool's choice is smaller on 1 of 3 files, and zstd is smaller in total. Only `data-records.json` is a like-for-like comparison, because there both sides give back the same file.

**The same three files with engine 0.5.3:**

| Held-out file | The tool's choice | zstd-19 | Smaller |
|---|---|---|---|
| `aud-sine.wav` | 4,372 bytes (xz, the same file) | 5,566 bytes (the same file) | the tool |
| `data-records.json` | 11,401 bytes (Brotli, the same file) | 12,439 bytes (the same file) | the tool |
| `img-gradient.png` | 231 bytes (Brotli, the same file) | 249 bytes (the same file) | the tool |
| **Total** | 16,004 bytes | 18,254 bytes | the tool |

Now all three rows are like-for-like, and the tool's choice is smaller on 3 of 3. **This does not rescue the old claim.** zstd-19 is one of the tool's own candidates on every file now, so the tool cannot come out larger than zstd-19. The table shows only that on these three files another plain compressor is a little smaller than zstd-19.

The same holds for any such comparison, and for the registered test too: a choice per file, taken from a set that contains the fixed compressor, can never be larger in total than that compressor. What a test can show is how much smaller it is on real files, and whether every chosen candidate keeps its promise.

**So this experiment does not show that adaptive selection beats a fixed compressor.** This page no longer says it does. The dated pages that carry the old sentence have a note added on 25 Dec 2026. The registered plan mentions the old result as background. Its hypotheses do not depend on it ([registration record](https://github.com/keyur140/kp26-shrink/blob/main/OSF_REGISTRATION.md)).

## The same run on a second machine

On 25 Dec 2026 benchmark v1 was run again on another machine, with other versions of the codecs:

- **14 of 14** rows chose the same strategy.
- **8 of 14** rows gave exactly the same stored size.
- The six that differ: both Opus rows and both video rows (another version of ffmpeg writes other bytes), `img-gradient.png` (another version of the WebP library: 1,536 bytes instead of 1,542), and `code-sample.py` (the benchmark's own source, which had changed).

This was done inside the lab, by the AI assistant that works under the author's direction. It is not an independent check. The result is saved in [RERUN_2026-12-25.json](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/RERUN_2026-12-25.json), with the versions of every tool. To do it yourself: [Check it yourself](Check-it-yourself).

## The same run with engine 0.5.3

On 25 Dec 2026 five open points of the engine were fixed ([changelog](https://github.com/keyur140/kp26-shrink/blob/main/CHANGELOG.md)). Benchmark v1 was then run once more on the second machine:

- **11 of 14** rows chose the same strategy as the saved run of 24 Dec 2026.
- **8 of 14** rows gave exactly the same stored size.
- The three rows with another strategy are both tones and the gradient. A plain compressor now keeps each of them without loss, at a smaller size than the codec before ([the table above](#is-the-tools-choice-the-smallest)).
- The other three rows that differ in size are both videos (the version of ffmpeg, as in the run with engine 0.5.2, and to the byte the same sizes as in that run) and `code-sample.py` (the benchmark's own source, which had changed again).

Like the run before, this was done inside the lab by the AI assistant that works under the author's direction. The result is saved in [RERUN_2026-12-25_engine-0.5.3.json](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/RERUN_2026-12-25_engine-0.5.3.json), with the versions of every tool. The saved results of 24 Dec 2026 and the run with engine 0.5.2 are not changed.

## One real video

The author's own phone video of a crowded station: 22,014,970 bytes, 10.16 seconds, 2320 by 1080 pixels.

| Mode | Result | Codec | Measured quality |
|---|---:|---|---:|
| `small` | ×4.17 | HEVC, CRF 28 | 40.32 dB |
| `tiny` | ×9.29 | HEVC, CRF 34 | 37.37 dB |

The first try failed, and that is the useful part: no candidate passed, and nothing was stored. The cause was a measuring mistake. The file claimed 120 frames a second while it really had about 29, so the comparison lined up the wrong frames. The tool refused instead of quietly storing something worse. The mistake was found and fixed, and the test was run again ([the full record](https://github.com/keyur140/kp26-shrink/blob/main/docs/REAL_VIDEO_TEST.md)).

The video is private and is not in the repository. Nobody else can repeat this test, and the numbers are a written record, not a saved result file.

## One phone, one library

The author's own phone, the Android app v1.1.0, Smart mode, 24 Dec 2026:

| | |
|---|---:|
| Items | 6 |
| Before | 139.18 MB |
| After | 5.93 MB |
| Whole library | ×23.47 |
| A video of 58.51 MB | 1.69 MB (×34.69) |
| A video of 21.00 MB | 2.39 MB (×8.79) |
| A picture | ×25.88 |

These ratios say how much smaller the files became. **They do not say how good the result looks**: the app does not measure video quality. Smart mode is perceptual. The files that came out are not the same files that went in. It is one device and one person's files, and the numbers are a written record, not a saved result file ([record](https://github.com/keyur140/kp26-shrink/blob/main/docs/RESULTS_2026-12-24.md)).

## The registered test: not run yet

The plan for benchmark v2 was registered on OSF on 24 Dec 2026, DOI [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3). It names five hypotheses and one further question: on adaptive selection, on exact copies, on the quality limits, on recipes, on repair, and on data that cannot be shrunk.

Before it can be run, the plan itself asks for things that do not exist yet: a larger set of test files with real media, a held-out part sealed by its SHA-256 values, the code frozen at one commit, one master seed, and a record of the machine. None of this is built. What is open is listed on the [registration record](https://github.com/keyur140/kp26-shrink/blob/main/OSF_REGISTRATION.md) and the [roadmap](Roadmap).

## What nobody has done yet

Nobody outside the lab has repeated any of these tests. Until someone does, every number here rests on the lab's own word and on the files in the repository.
