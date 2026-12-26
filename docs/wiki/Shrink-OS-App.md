# KP26 Shrink OS: the app

*KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X)*

**[Open the app](https://keyur140.github.io/kp26-shrink/)**. It runs in the browser of a phone, a tablet or a computer, and it can be installed to the home screen. After the first visit it also works without a connection.

**Nothing is uploaded.** Your files are packed on your device and stay there. The app sends no file, no name and no statistics anywhere.

## What you can do

| Button | What happens |
|---|---|
| **＋ Add to library** | Photos, videos, sound and any other file are packed into sealed `.kp26` containers and kept in your library |
| **Exact · identical**, **Smart shrink**, **Max shrink** | Choose the promise before you add: the same file, a smaller version, or the smallest version ([what each one promises](Preservation-Contracts)) |
| **Advanced** | A smaller version with [settings of your own](#advanced-settings-of-your-own) |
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
| **Sound** | kept as the same file | encoded again at up to 96 kbit/s, one or two channels, measured quality at least 15 dB | encoded again at up to 40 kbit/s, one channel, measured quality at least 8 dB |
| **Other files** | kept as the same file | kept as the same file | kept as the same file |

- "Kept as the same file" means: packed with gzip when that helps, and checked by SHA-256 when it comes back.
- **Smart and Max keep no original.** What they store is a smaller version. Keep the original yourself, or use Exact, when the file itself matters.
- For a photo, quality is measured as PSNR against the original at the new size. Transparency counts in the number, and the stored copy keeps it. If no try reaches the limit, the photo is kept as the same file, and the app says so.
- For a sound, the copy is decoded again and compared with the original, both as one channel. A copy starts a few milliseconds later than the original, so its start is found first. The number is the SNR: how much stronger the sound is than the difference. A sound codec changes what the ear hardly hears, so this number is far lower than the one of a photo. The app writes AAC where the browser can, or else Opus. If no try reaches the limit, or the sound is longer than 15 minutes, it is kept as the same file, and the app says why.
- A moving picture (an animated GIF, PNG, WebP or AVIF) is kept as the same file in every mode. A smaller copy would hold only its first frame. Until app 1.1.1 that is what Smart and Max stored ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), A9).
- For a video the container says honestly `quality_db: null` and `quality_measured: false`. If the video cannot be made smaller, it is kept as the same file and the app shows the reason. A video that the browser records again keeps at most two sound channels, and the recorded file states no length. That was seen in Chromium. A video whose sound the browser cannot read, or does not hand over, is kept as the same file, so that no silent copy is made. Safari, also on the iPhone, and Firefox before version 149 hand over no sound: they make only videos without a sound smaller.
- **In the browser a video takes as long as it lasts.** The browser plays it, unheard, and records it. The screen stays on meanwhile, where the browser allows that. When you leave the page, the video waits and goes on when you come back. When something stops it, the file is kept as the same file, and the app says why. Music from another app may stop meanwhile. The Android app uses the phone's own encoder instead.
- A copy made by Smart or Max lists what it does not carry: tags such as camera data, date and place, anything else inside the file, such as the film of a motion photo, the picture's own colour profile (the browser converts the colours to sRGB), a smaller size, and for a video what became of its sound. The detail view shows this as "Not carried". It also says what comes back: the original file, the same content in a new file, or a smaller version.
- When you add several files at once, one message at the end says what was added, what was kept exact and why, and what was not added and why.
- **"Add a smaller copy (Max)"** on an Exact item puts a smaller copy beside it. The original stays.
- **"Shrink again (Max)"** on a copy makes a still smaller one, which takes its place. The app asks first. The new quality is measured against the copy, not against the original, and the container says so.
- Before the last exact copy of a file is removed from the library, the app asks.

## Advanced: settings of your own

A tap on **Advanced** opens a page under the buttons. The files you then add are made smaller the way you set it.

| For | You can set |
|---|---|
| **Every file** | a size limit for each copy, and whether the date of the file is written into the container |
| **Photos and videos** | the largest width and height, the shape (the whole picture, cut to fill, or stretched), and whether small pictures are made larger |
| **Photos** | WebP, JPEG or PNG, the quality, see-through parts kept or white, less noise, sharper edges |
| **Videos** | WebM or MP4, the bitrate, the most pictures a second |
| **Sounds** | AAC or Opus, the bitrate, one channel, fewer samples a second |

- A number can be typed, stepped, slid or picked from a list. Settings can be saved under a name.
- The limits for quality are those of Max: 24 dB for a photo, 8 dB for a sound. A photo is compared with the picture you asked for, at its new size and shape. The quality of a video is not measured.
- With a size limit the app lowers the quality or the bitrate until the copy fits. If nothing fits, the file is kept as the same file, and the app says so.
- The container lists the settings (`advanced_settings`), so anyone can see how the copy was made.
- A format that your browser cannot write is shown and cannot be picked.
- Not offered, because a page in a browser cannot do it: AVIF and MP3, a second encoding pass, and carrying camera data, place or a colour profile over to the copy.
- Text, documents and other files have no lossy way in the app. They are kept as the same file here too.

Every one of these settings is changed in a real browser on each change of the code, and the file that comes out is measured ([the test](https://github.com/keyur140/kp26-shrink/blob/main/tests/app_in_browser.mjs)). In app 1.3.0 and 1.3.1 the button did nothing ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), A20).

## Get the original back

Open any `.kp26` file with **Open .kp26**, or drop it on the page. The app checks the seal and says what is in it:

| What the container holds | What you can download |
|---|---|
| The original, stored as it is or packed with gzip, zstd, xz, LZMA, bzip2 or Brotli | **The original, byte for byte.** The app compares its SHA-256 before it gives you the file |
| The same content in a new file (a lossless picture or sound format) | That new file. The original file itself is not inside |
| A smaller copy | The copy. **The original is not inside, and nothing can bring it back from there** |
| Several files | Each file by itself, or all of them |
| A recipe | Nothing in the app. `kp26shrink.py unpack` makes the file |

- **A copy finds its original.** When the library holds a smaller copy and, as another item, the exact original of the same file, the copy shows a **Download original** button. The two are matched by SHA-256, not by name.
- **"Is this the original?"** Pick any file. The app says whether it is, byte for byte, the original of something in your library, or only a copy. The file is read on your device and not added.
- **Signature.** If a container is signed, choose the signer's public key, and the app says whether it was signed with that key. Whose key it is, you have to know yourself.

The unpackers for zstd, xz, bzip2 and Brotli are written in this repository. The [tests](https://github.com/keyur140/kp26-shrink/blob/main/tests/test_unpack.py) compare them with the real programs, also on damaged files. A large file is unpacked in the background, so the screen stays alive.

## What the app cannot do

- **Bring back an original that was never stored.** Smart, Max and Advanced keep a smaller copy only.
- **Make a file from a recipe**, or unpack a file of more than 2 GiB. Use the Python tool.
- **Open by a double click on a computer.** Use the button, or drop the file on the page ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), A16).
- **Keep your library safe for ever.** The library is in the browser's storage. A browser may clear it when space is short. Keep exports of what matters.

## Updates: you decide

The app never updates by itself. At most once a day, and when you press **Check for updates** in About, it asks the website for a small list: the version, what is new, and the SHA-256 of every file. If there is a newer version, the app tells you what is new. On **Update** it downloads the new files next to the old ones, checks each one against the list, and only then switches. If a file does not match or the connection drops, the version you have stays.

Two honest limits. The list is not signed, so the check catches a damaged upload and not someone who controls the website. And there was one exception to "never by itself": a device that still had the page of v1.1.0, which could not update at all, is moved to the current version once, on its next visit. The library stays.

## The Android app

Release [v1.2.1](https://github.com/keyur140/kp26-shrink/releases/tag/v1.2.1) has the newest Android app file (APK), for Android 8 and newer. It holds app 1.2.1, so it has no Advanced page yet, and it keeps every sound as the same file. Releases v1.3.0 and v1.3.1 have no app file. It carries its own copy of the page: it does not ask for the internet permission, and it does not update by itself. A new version comes as a new file in a release.

- **Open and share.** Open a `.kp26` from your file manager, or share one or several files to the app from another app.
- **Save.** From Android 10 files go to Downloads/KP26. On Android 8 and 9 the app asks where.
- **Video.** The phone's own encoder makes videos smaller. In the app of v1.1.0 a large video could show only its top left part afterwards, depending on the phone ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), A18). Look at such videos before you delete an original. **The apps of v1.1.0 and v1.2.1 can also lose the sound of a video, on Android 11 and newer** (A24). Play a smaller video with the sound on before you delete its original. The repair comes with the next app file.
- **Coming from v1.1.0?** That app does not have the safety fixes of 25 Dec 2026. Install the new file over it. The library stays.

It is tried on virtual phones with Android 9, 11, 14 and 16 ([the test](https://github.com/keyur140/kp26-shrink/blob/main/android/test_on_phone.mjs)). Version 1.2.1 has not been tried on a real phone yet.

On the author's own phone, with v1.1.0 on 24 Dec 2026, 6 items went from 139.18 MB to 5.93 MB in Smart mode. That is one device and one person's files. It is described on the [evidence page](Benchmarks-and-Evidence#one-phone-one-library).

## For developers

The app is plain HTML, CSS and JavaScript with no outside code library. The word list that the Brotli format needs is data from the Brotli library ([notice](https://github.com/keyur140/kp26-shrink/blob/main/NOTICE.md)). Its source is in [`app/`](https://github.com/keyur140/kp26-shrink/tree/main/app). One tool writes the list of file hashes and makes the copies for the website and for Android, and the tests fail when a copy is out of date ([app/README.md](https://github.com/keyur140/kp26-shrink/blob/main/app/README.md)).
