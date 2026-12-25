# KP26 Shrink OS: the app

*KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X)*

**[Open the app](https://keyur140.github.io/kp26-shrink/)**. It runs in the browser of a phone, a tablet or a computer, and it can be installed to the home screen. After the first visit it also works without a connection.

**Nothing is uploaded.** Your files are packed on your device and stay there. The app sends no file, no name and no statistics anywhere.

## What you can do

| Button | What happens |
|---|---|
| **＋ Add to library** | Photos, videos, sound and any other file are packed into sealed `.kp26` containers and kept in your library |
| **Exact · identical**, **Smart shrink**, **Max shrink** | Choose the promise before you add: the same file, a smaller version, or the smallest version ([what each one promises](Preservation-Contracts)) |
| **Open .kp26** | Open a container, also one made by the Python tool. Its layout and its seal are checked before anything is shown |
| **Verify all seals** | Check every container in the library again: every entry hash and the Merkle root |
| **Download file** | Get the original back. For an exact container the SHA-256 is checked first, and a file that does not match is refused |
| **Download selected .kp26** | Save containers as files, to keep or to move |
| **Shrink again** | Try Max on a container you already have. The smaller copy replaces the item in the library |
| **Run self-test / diagnostics** | Shows what this browser can and cannot do |

The same file is not added twice: the app notices the same SHA-256 and says so.

## What each mode does in the app

| | Exact | Smart | Max |
|---|---|---|---|
| **Photo** | kept as the same file | WebP, longer side at most 1920 pixels, measured quality at least 30 dB | WebP, longer side at most 1280 pixels, measured quality at least 24 dB |
| **Moving picture** | kept as the same file | kept as the same file | kept as the same file |
| **Video** | kept as the same file | recorded again, smaller. **Quality is not measured** | recorded again, smaller still. **Quality is not measured** |
| **Sound, other files** | kept as the same file | kept as the same file | kept as the same file |

- "Kept as the same file" means: packed with gzip when that helps, and checked by SHA-256 when it comes back.
- **Smart and Max keep no original.** What they store is a smaller version. Keep the original yourself, or use Exact, when the file itself matters.
- For a photo, quality is measured as PSNR against the original at the new size. Transparency counts in the number, and the stored copy keeps it. If no try reaches the limit, the photo is kept as the same file, and the app says so.
- A moving picture (an animated GIF, PNG, WebP or AVIF) is kept as the same file in every mode. A smaller copy would hold only its first frame. Until app 1.1.1 that is what Smart and Max stored ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), A9).
- For a video the container says honestly `quality_db: null` and `quality_measured: false`. If the video cannot be made smaller, it is kept as the same file and the app shows the reason. A video that the browser records again keeps at most two sound channels, and the recorded file states no length. That was seen in Chromium.
- A copy made by Smart or Max lists what it does not carry: tags such as camera data, date and place, the picture's own colour profile (the browser converts the colours to sRGB), a smaller size, and for a video what became of its sound. The detail view shows this as "Not carried". It also says what comes back: the original file, the same content in a new file, or a smaller version.
- When you add several files at once, one message at the end says what was added, what was kept exact and why, and what was not added and why.
- "Shrink again" works from the copy in the library. When that copy is not the original, the new quality is measured against the copy, and the container says so. **It replaces the item in the library and does not ask first.** When the item is an Exact copy, download the file or its `.kp26` before you shrink it again ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), A14).

## What the app cannot do

- **Give back every container from the Python tool.** The app gives back files that were stored as they are or with gzip. For containers packed another way (zstd, xz, Brotli, lossless picture and sound formats, recipes), it shows and checks them and points to `kp26shrink.py unpack` for the file.
- **Open a container of several files.** Use the Python tool.
- **Check signatures.**
- **Keep your library safe for ever.** The library is in the browser's storage. A browser may clear it when space is short. Keep exports of what matters.

The first three points are next on the [roadmap](Roadmap).

## Updates: you decide

The app never updates by itself. At most once a day, and when you press **Check for updates** in About, it asks the website for a small list: the version, what is new, and the SHA-256 of every file. If there is a newer version, the app tells you what is new. On **Update** it downloads the new files next to the old ones, checks each one against the list, and only then switches. If a file does not match or the connection drops, the version you have stays.

Two honest limits. The list is not signed, so the check catches a damaged upload and not someone who controls the website. And there was one exception to "never by itself": a device that still had the page of v1.1.0, which could not update at all, is moved to the current version once, on its next visit. The library stays.

## The Android app

Release [v1.1.0](https://github.com/keyur140/kp26-shrink/releases/tag/v1.1.0) has an Android app file (APK). It carries its own copy of the page and does not update from the website. **It does not have the safety fixes of 25 Dec 2026 yet.** Until a new release is made, open only `.kp26` files you made yourself in it, or use the app in the browser. The changes to the Android wrapper on `main` are not yet built into an app file and not yet tried on a phone. So far they were only compiled against stand-ins for the Android classes.

On the author's own phone, with v1.1.0 on 24 Dec 2026, 6 items went from 139.18 MB to 5.93 MB in Smart mode. That is one device and one person's files. It is described on the [evidence page](Benchmarks-and-Evidence#one-phone-one-library).

## For developers

The app is plain HTML, CSS and JavaScript with no outside library. Its source is in [`app/`](https://github.com/keyur140/kp26-shrink/tree/main/app). One tool writes the list of file hashes and makes the copies for the website and for Android, and the tests fail when a copy is out of date ([app/README.md](https://github.com/keyur140/kp26-shrink/blob/main/app/README.md)).
