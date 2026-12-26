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
- **The app.** It uses gzip, which every browser has built in, or stores the file as it is. On "Download original" the SHA-256 is checked again, and a file that does not match is refused.

This holds for every kind of file from engine 0.5.2 (25 Dec 2026). Before that, the Python tool re-encoded pictures, sound and video in exact mode with a lossless codec and still called the result exact. The pixels or samples were the same, but the file was not: a stereo sound came back with one channel, and a picture lost its transparency. That was found on 25 Dec 2026 and fixed the same day ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), E1). The app was not affected.

## Level 2: Perceptual

### Three things can come back

`small` and `tiny` mode promise a smaller version that stays close to the original. They may keep more than they promise. The container always says which of three things it holds:

| What comes back | The container says | When |
|---|---|---|
| A smaller version of the original | `exact_reconstruction: false`, `canonical_exact: false`, and the measured quality | A lossy way passed the check and was the smallest |
| The same pixels or samples, in a new file | `exact_reconstruction: false`, `canonical_exact: true` | A lossless picture or sound format was the smallest |
| The original file, byte for byte | `exact_reconstruction: true` | A plain compressor, or the file as it is, was the smallest |

- `exact_reconstruction: true` always means the file itself. Until engine 0.5.2 it was also written for the second row ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), E3).
- When a picture, a sound or a video ends without loss because no lossy way passed the check, the container says `fallback_to_exact: true`. This is never silent.
- What a stored copy does not carry is listed in the container under `reductions`, in plain sentences: tags, a turn that was applied to the pixels, a frame rate that was set, sound that was encoded again.
- `unpack` checks the promise before it writes anything, and says in words which of the three came back.

The fields in full: [the specification](https://github.com/keyur140/kp26-shrink/blob/main/docs/CONTAINER_SPEC.md#what-comes-back).

### The limits of the Python tool

| | `small` | `tiny` |
|---|---|---|
| Average quality, at least | 30 dB | 24 dB |
| Worst part, at least | 24 dB | 18 dB |
| Sound and picture of a video may drift apart by at most | 150 ms | 150 ms |
| Picture size of a video | must stay the same | must stay the same |
| Sound channels | every channel must be kept | every channel must be kept |

Quality is measured against the original, in decibels (dB): PSNR for pictures and video, SNR for sound. More is better. "Worst part" stops an average from hiding damage in one place. For a picture it is the worst of 16 tiles (a 4 by 4 grid). For sound and for video it is the worst second. For sound with several channels it is the worst second of the worst channel. The drift of a video compares when picture and sound start and end, in the original and in the copy.

A picture is measured the way it is shown: turned as its orientation tag says, and with its transparency. The colours are compared the way they are seen, the transparency is compared as well, and the lower of the two numbers counts.

What the tool tries:

| Kind of file | `small` | `tiny` |
|---|---|---|
| Picture | WebP lossless, PNG, WebP quality 80, JPEG quality 85 | WebP lossless, PNG, WebP quality 55, JPEG quality 60 |
| Sound | FLAC, Opus 48 kbit/s, MP3 64 kbit/s | FLAC, Opus 16 kbit/s, MP3 64 kbit/s |
| Video | HEVC (CRF 28), AV1 (CRF 35), H.264 (CRF 23) | HEVC (CRF 34), AV1 (CRF 48), H.264 (CRF 32) |
| Every file, of any kind | zstd, xz, LZMA, bzip2, gzip, Brotli, and "store as it is" | the same |

When the original sound has few bits, Opus and MP3 get fewer still: at most 45 % of its bitrate in `small` and 32 % in `tiny` (since engine 0.5.5).

A picture, a sound and a video get both: the ways of their kind and the plain compressors. So a shrink mode can never end larger than exact mode would. Until engine 0.5.2 the plain compressors were not tried on them ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), E4).

A way that cannot hold what a file has is not tried, and the container says why:

- JPEG, for a picture with transparency.
- Every picture format, for a moving picture, for more than 8 bits a channel, and for a colour mode such as CMYK.
- FLAC, for sound that is not 16-bit. Opus and MP3 are still tried. They are measured against the 16-bit form, and the container says so.
- Every re-encode, for a file with several sound tracks, with subtitles, with several video tracks, or with HDR video.

The file itself is then kept by a plain compressor. Whether a file is a sound or a video is decided by what it holds, not by its name.

Each video encoder gets at most 240 seconds for one file. One that takes longer is written down as failed. The smallest candidate that passes wins, and of two candidates of the same size the one that keeps more. That is the profile `smallest`, and it is the default. Three other profiles can be asked for with `--profile`:

| Profile | The rule in the code | What it picked when it was tried (25 Dec 2026, engine 0.5.3) |
|---|---|---|
| `quality` | Keep the most: the file itself comes before the same pixels or samples, and those come before any lossy way. Among equals, the smallest | For a photo stored as PNG: the file as it is, because no plain compressor made it smaller |
| `balanced` | Of the lossy ways, the smallest within 3 dB of the best of them. A way that loses nothing is taken instead when it is no larger | For the same photo: WebP quality 80, the same as `smallest` |
| `fast` | The quickest way that makes the file smaller. For a picture, a sound or a video the ways of their kind come first, and the plain compressors only when none of those is smaller | For the same photo: JPEG quality 85. For a large text file: gzip |

The choice of `fast` depends on how quick a machine is, so it can differ from one machine to the next. The choice of `smallest` does not. Until engine 0.5.2 `balanced` picked the same as `quality`, and `fast` kept most files as they are ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), E13 and E20).

The limits `--max-seconds` and `--min-quality` are hard: a candidate that does not meet them is never chosen. A candidate that loses nothing meets every quality that is asked for, and keeping the file as it is takes no time. So with a limit that nothing else meets, the file is kept as it is.

Every candidate goes into the manifest with its size, its quality, its worst part and its time. That includes the ones that failed, and the ones that were not tried, with the reason.

### The limits of the app

- **Picture.** It is scaled so that the longer side is at most 1920 pixels (Smart) or 1280 pixels (Max), and saved as WebP. Its quality is measured against the original at the new size, with its transparency. It must reach 30 dB (Smart) or 24 dB (Max). If no try reaches it, the picture is kept exact, and the container says so. A moving picture is always kept exact.
- **Video.** It is recorded again, smaller, by the browser, or by the phone's own encoder in the Android app. The result is declared as perceptual. **Its quality is not measured in the app**: the container says `quality_db: null` and `quality_measured: false`. The app never claims a measured quality for video. In the browser the copy is kept only when the video played through to its end.
- **Sound.** It is encoded again as AAC or Opus, decoded, lined up with the original and compared as one channel. The SNR must reach 15 dB (Smart) or 8 dB (Max). If no try reaches it, the sound is kept exact, and the container says so.
- **Advanced** takes settings of your own. The limits are those of Max.
- **Other files** are always kept exact in the app.
- Since app 1.1.2 a copy made by Smart or Max lists what it does not carry, like the Python tool does: tags, the picture's own colour profile, a smaller size, and for a video what became of its sound.

### Known limits at level 2

These are listed in the [known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md). They do not apply to exact mode.

- **A smaller version is not the original, and the original is not kept beside it.** Keep the original yourself, or use exact mode, when the file itself matters.
- **The sound of a video is not measured** in the Python tool. It is encoded again with a lossy codec, and only its channels and its timing are checked (E21).
- **Tags are not carried** by a picture, a sound or a video that is encoded again: camera data, date, place, cover pictures. The container says so.
- **"Worst second" for sound has two rough edges.** A second in which the original is silent is left out, and a short piece at the end of a file counts as a whole second. A quiet end piece can fail a sound that passes everywhere else. Then the file is kept without loss (B8).
- **A video that the browser records again** keeps at most two sound channels, and the recorded file states no length. Seen in Chromium. The container says so (A13). Copies from app 1.3.1 and older can be cut short, have a picture that stands still (A25) or have no sound (A27).
- **A video that the Android app made smaller** can be without its sound: the app files of v1.1.0 and v1.2.1 on Android 11 and newer (A24).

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
