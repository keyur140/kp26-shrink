# Preservation contracts: what a container promises

*KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X)*

Every `.kp26` container carries a **preservation contract**: a short statement of what it promises to give back, with the evidence. The part of the tool that chooses may suggest. The checks decide. A candidate that fails its check is written down as failed, and it is not used.

## The four levels

| Level | The promise | The check |
|---|---|---|
| **1 EXACT** | The same file comes back, byte for byte | The SHA-256 of the returned file must equal the SHA-256 of the original. If not, nothing is written |
| **2 PERCEPTUAL** | A smaller version that looks or sounds close to the original. It is **not** the same file, and the container says so | The measured quality must reach a fixed limit, on average and in the worst part |
| **3 REGENERATIVE** | A small recipe that makes the file again | The file made from the recipe must have the SHA-256 that was recorded |
| **4 SEMANTIC** | "The meaning is kept" | Experimental. **The tool does not claim this level** |

## Which mode gives which level

| Python tool (`--mode`) | Button in the app | Level |
|---|---|---|
| `exact` | Exact · identical | 1 |
| `small` (used when no mode is given) | Smart shrink | 2 |
| `tiny` | Max shrink | 2 |
| `regenerative` | not in the app | 3 |

## Level 1: Exact

The payload is the file's own bytes, stored as they are or packed with a lossless compressor.

- **Python tool.** It tries zstd, xz, LZMA, bzip2, gzip and Brotli, and "store as it is". Each result is unpacked again and compared with the original before it may win. The smallest one wins. "Store as it is" is always in the list, so the payload is never bigger than the file.
- **The app.** It uses gzip, which every browser has built in, or stores the file as it is. On "Download file" the SHA-256 is checked again, and a file that does not match is refused.

This holds for every kind of file from engine 0.5.2 (25 Dec 2026). Before that, the Python tool re-encoded pictures, sound and video in exact mode with a lossless codec and still called the result exact. The pixels or samples were the same, but the file was not: a stereo sound came back with one channel, and a picture lost its transparency. That was found on 25 Dec 2026 and fixed the same day ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), E1). The app was not affected.

## Level 2: Perceptual

### The limits of the Python tool

| | `small` | `tiny` |
|---|---|---|
| Average quality, at least | 30 dB | 24 dB |
| Worst part, at least | 24 dB | 18 dB |
| Sound and picture of a video may drift apart by at most | 150 ms | 150 ms |
| Picture size of a video | must stay the same | must stay the same |

Quality is measured against the original, in decibels (dB): PSNR for pictures and video, SNR for sound. More is better. "Worst part" stops an average from hiding damage in one place. For a picture it is the worst of 16 tiles (a 4 by 4 grid). For sound and for video it is the worst second.

What the tool tries:

| Kind of file | `small` | `tiny` |
|---|---|---|
| Picture | WebP lossless, PNG, WebP quality 80, JPEG quality 85 | WebP lossless, PNG, WebP quality 55, JPEG quality 60 |
| Sound | FLAC, Opus 48 kbit/s, MP3 64 kbit/s | FLAC, Opus 16 kbit/s, MP3 64 kbit/s |
| Video | HEVC (CRF 28), AV1 (CRF 35), H.264 (CRF 23) | HEVC (CRF 34), AV1 (CRF 48), H.264 (CRF 32) |
| Any other file | the same lossless compressors as in exact mode | the same |

"Store as it is" is always in the list too. Each video encoder gets at most 240 seconds for one file. One that takes longer is written down as failed. The smallest candidate that passes wins. That is the profile `smallest`, and it is the default. Three other profiles can be asked for with `--profile`:

| Profile | The rule in the code | What it picked when it was tried (25 Dec 2026) |
|---|---|---|
| `quality` | The best quality. A lossless way comes before any lossy one | The smallest lossless way. For a JPEG photo that was the file as it is |
| `balanced` | The smallest within 3 dB of the best quality. A lossless way counts as 60 dB | Also the smallest lossless way. "Store as it is" is always in the list, so a lossy way can only win from 57 dB up |
| `fast` | The shortest encoding time | The same as `smallest` for pictures and sound, because a time is only measured for video |

So `balanced` does not balance yet: with it, and with `quality`, a file comes back the same or as the same pixels or samples, and is often not smaller at all ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), E13).

Every candidate goes into the manifest with its size, its quality, its worst part and its time, also the ones that failed.

### The limits of the app

- **Picture.** It is scaled so that the longer side is at most 1920 pixels (Smart) or 1280 pixels (Max), and saved as WebP. Its PSNR is measured against the original at the new size. It must reach 30 dB (Smart) or 24 dB (Max). If no try reaches it, the picture is kept exact, and the container says so.
- **Video.** It is recorded again, smaller, by the browser, or by the phone's own encoder in the Android app. The result is declared as perceptual. **Its quality is not measured in the app**: the container says `quality_db: null` and `quality_measured: false`. The app never claims a measured quality for video.
- **Sound and other files** are always kept exact in the app.

### Known limits at level 2 in the Python tool

These are listed as open in the [known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md) (E2, E3). They do not apply to exact mode, and not to the app.

- Sound is mixed down to **one channel** before it is encoded and measured. A stereo file comes back mono.
- Pictures are read as 8-bit RGB. **Transparency is dropped**, and so are tags such as EXIF.
- The container does not list these reductions yet.
- When a lossless picture or sound format wins in `small` or `tiny` mode, the container says `exact_reconstruction: true`. There this means only: the decoded pixels or samples are the same. The file itself is written anew.
- Byte compressors are not tried on pictures, sound and video in these modes. For very regular files they can be smaller than a codec, and lossless ([measured example](Benchmarks-and-Evidence#is-the-tools-choice-the-smallest)).

## Level 3: Regenerative

Some files are made by a rule: the same line repeated, a table of numbers from a seed, a colour gradient, a tone. For such a file the container stores the rule (the **recipe**) and the SHA-256 of the file. Unpacking makes the file again and compares the SHA-256. If it differs, nothing is written.

- Five recipes exist: `text-repeat`, `json-records`, `csv-series`, `gradient-image`, `sine-audio`.
- A recipe is data for one of these five. It is never code that gets run.
- Recipes have size limits, so a tiny recipe cannot ask for an endless file: at most 1,000,000 repeats, 5,000,000 rows, 16,384 pixels a side, 3,600 seconds.
- The container records the Python version and the system it was made on. A picture or a tone made with another version of a library can come out with other bytes. Then unpacking refuses. It never hands back a different file as if it were the right one.

This level only helps for files that really are made by such a rule. A photo or a recording is not.

## Reproducibility classes

The repository names five classes for "can it be made again?". Today the tool writes only the first one into a container.

| Class | Meaning |
|---|---|
| R1 | The same bytes on the same system. This is what a recipe container records |
| R2 | The same bytes on another system |
| R3 | The same within a stated numerical tolerance |
| R4 | The same in meaning only |
| R0 | It failed |

## What the tool refuses to claim

- That it can shrink everything. Random data stays the same size, and the results show it.
- That a perceptual result is lossless.
- That a hash proves who made a file. Only a signature can do that ([security model](Security-Model)).
- That it is better than other tools. The test files so far are few and made up ([evidence](Benchmarks-and-Evidence)).
- An "AI" label for parts where no measured benefit has been shown.

The contract rules in full: [docs/PRESERVATION_CONTRACTS.md](https://github.com/keyur140/kp26-shrink/blob/main/docs/PRESERVATION_CONTRACTS.md).
