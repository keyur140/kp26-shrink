# FAQ: common questions

*Short answers in easy language. New words are explained in the [Glossary](Glossary).*

## The basics

**What is KP26 Shrink?**
A tool that makes a file smaller, seals it in a `.kp26` container, and writes into the container what it promises to give back. There is a [Python tool](https://github.com/keyur140/kp26-shrink) for the command line and an [app](https://keyur140.github.io/kp26-shrink/) for the browser.

**Is it a new way to compress?**
No. The shrinking is done by well-known tools such as zstd, Brotli, WebP, Opus and HEVC. KP26 Shrink chooses among them, measures the result, and seals the evidence with the file.

**Then what is it for?**
For knowing what you kept. A normal shrunken photo does not tell you how much was lost. A `.kp26` container says it: the same file, or a smaller version with its measured quality, or a recipe. And anyone can check that the container was not changed afterwards.

**What is a `.kp26` file?**
An ordinary ZIP archive with a few entries: the contract (`manifest.json`), the stored data, and a seal. [More](Container-Format).

**Can I look inside without this tool?**
Yes. Any ZIP tool lists and extracts the entries. Getting your original file back is easy when it was stored as it is, or with gzip. For other strategies you need the matching tool, for example zstd.

**I saved a container again with a ZIP tool. Why is it refused now?**
A container has one fixed layout. A ZIP tool may write the same contents in another layout: compressed, with a comment, or with extra fields. Then the file is no container any more, and the tools refuse it since engine 0.5.3 and app 1.1.2. Look inside as much as you like, but keep the `.kp26` file itself as it is. [Why](Container-Format#one-layout).

**Does it cost anything?**
No. The code is free under the AGPL-3.0 licence. Another licence can be bought for uses that the AGPL does not allow ([notice](https://github.com/keyur140/kp26-shrink/blob/main/NOTICE.md)).

## The promises

**Do I get exactly my file back?**
Only **Exact** mode promises it. Then the returned file has the same SHA-256 as the original, and if it does not, nothing is written. The other modes of the Python tool sometimes keep the file itself too, when nothing smaller passes the check. The container then says so.

**What do Smart and Max do?**
They make a smaller version that looks or sounds close to the original. It is **not** the same file, and the container says so. The original is not kept beside it, unless you add the file in Exact mode too. In the Python tool these modes are called `small` and `tiny`. [The limits](Preservation-Contracts#level-2-perceptual).

**What does "30 dB" mean?**
It is a measure of how close the smaller version is to the original. More is better. The tool accepts a result in `small` mode only at 30 dB or more on average, and 24 dB or more in the worst part. A number is not the same as "looks good to you": look at the result before you delete an original.

**Why did my file not get smaller?**
Some data cannot be shrunk: random bytes, noise, and in Exact mode files that are already compressed, such as JPEG photos, most videos and ZIP files. Then the file is stored as it is, so the stored data is never bigger than the file. The container adds its manifest and seal on top, a few kilobytes. For a very small file the container is therefore bigger than the file.

**Can I shrink a file again and again until it is tiny?**
No. This was tried. Repeated shrinking stops at a floor: after that, another pass only adds wrapping. And a hash cannot stand in for the file: in a test with a 2-byte hash, 200,000 small files gave 137,450 collisions. A hash is an address, not a container.

**Does Smart mode keep stereo sound and transparent pictures?**
Yes, since engine 0.5.3 and app 1.1.2. In the app, Smart keeps two channels of a sound, and Max mixes them down to one. A smaller picture keeps its transparency. The Python tool in `small` and `tiny` mode keeps every sound channel and the transparency of a picture, and measures them. What a smaller version still does not carry, such as tags, is listed in its container. Until engine 0.5.2 the Python tool mixed sound down to one channel and dropped transparency.

**What is the Advanced button for?**
For settings of your own: a size limit, pixels, a format, a bitrate and more. The container lists them. [More](Shrink-OS-App#advanced-settings-of-your-own).

## The app

**Where do my files go?**
Nowhere. The app works on your device and uploads nothing.

**Can I lose my library?**
Yes. It is kept in the browser's storage, and a browser may clear that when space is short, or when you clear the site's data. Download the containers you care about.

**May I leave the app while a video gets smaller?**
On the website the video waits when you leave the page or the screen goes dark, and it goes on when you are back. Closing the page stops it, and nothing is stored. [More](Shrink-OS-App#what-each-mode-does-in-the-app).

**Does the app update by itself?**
No. It tells you when there is a newer version and what is new. You press Update. Every new file is checked against a list of SHA-256 values before the app switches. [More](Shrink-OS-App#updates-you-decide).

**Is the Android app up to date?**
Nearly. The newest app file is in release [v1.2.1](https://github.com/keyur140/kp26-shrink/releases/tag/v1.2.1), with all safety fixes. Install that file. What came after it, the Advanced page and smaller sounds, is on the website only, because releases v1.3.0 and v1.3.1 have no app file. One fault is still in the app file: on Android 11 and newer it can lose the sound of a video that it makes smaller ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), A24). Keep the originals of such videos. The Android app of release v1.1.0 does not have the safety fixes of 25 Dec 2026, and the Android app does not update by itself.

**Why is there no quality number for video in the app?**
Because the app does not measure it, and it does not pretend to. The container says `quality_measured: false`. The Python tool does measure video quality.

**Can I open any `.kp26` file and get the original back?**
Yes, if the original is in it. Open the file in the app and press **Download original**: this works for files from the app and from the Python tool, whichever compressor packed them, and also for several files in one container. If the container holds only a smaller copy, the original is not in it, and no program can bring it back. The app tells you which of the two you have. [More](Shrink-OS-App#get-the-original-back).

**Does this hold for photos, video and sound too?**
Yes. What counts is how the file was packed, not what kind it is. Packed in Exact mode, a photo, a video or a sound comes back as the same file with the same quality, down to the last byte.

## Trust

**How do I know a container was not changed?**
Check its seal: "Verify all seals" in the app, or `python3 kp26verify.py file.kp26`. One changed byte is enough for a refusal. [Try it](Check-it-yourself).

**Does the seal prove who made it?**
No. Anyone can seal anything. Only a signature, checked with the maker's public key, says who made it. [More](Security-Model).

**Is it safe to open a `.kp26` file from a stranger?**
In the live app, in the Android app of v1.2.1, and with the Python files of release v1.2.1 or newer: the tools treat everything inside as untrusted, and three faults of this kind were fixed on 25 Dec 2026. With the Android app and the Python files of release v1.1.0: no, those do not have the fixes.

**Has anyone outside the lab checked this?**
No. Not the results, and not the security. That is the most important open point.

## Results

**Are there results?**
Only exploratory ones, from small tests. The registered test has not been run. [Evidence](Benchmarks-and-Evidence).

**Is it better than zstd or a ZIP tool?**
That has not been shown. On three made-up test files with zstd really run, zstd was smaller on two of them (engine 0.5.2). Since engine 0.5.3 the tool tries zstd itself on every file and keeps the smallest result that passes its check, so it cannot come out larger than zstd. That is how it is built. It is not a test result.

**What happened to "adaptive wins 3 of 3"?**
It did not hold up. For two of the three files the baseline had never been compressed at all. [The full story](Benchmarks-and-Evidence#adaptive-beats-fixed-a-claim-that-did-not-hold).

**What is the registered plan?**
A public, dated plan for the next test, written before that test is run, so that nobody can adjust the questions afterwards. It is on OSF, DOI [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3).

## The project

**Who made it?**
KEYUR SHAILESHKUMAR PATEL, as an independent project under the name KP26 Research Lab. Code and pages were developed with AI assistance under the author's direction. The AI tools are not authors.

**What is the KP26 Method?**
The author's own way of working, so that research can be checked and not only trusted. [The method](https://github.com/keyur140/kp26-method). [How this project scores](KP26-checklist).

**Why are there two version numbers?**
The Python engine counts 0.5.x. The app and the releases count 1.x. Release v1.1.0 holds engine 0.5.0. Release v1.2.1 holds app 1.2.1 and engine 0.5.3. Release v1.3.1 holds app 1.3.1 and engine 0.5.5.

**How do I cite it?**
Use the "Cite this repository" button on GitHub, or [CITATION.cff](https://github.com/keyur140/kp26-shrink/blob/main/CITATION.cff). The archived release has the DOI [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748).

**I found a mistake. Where do I report it?**
With the [issue forms](https://github.com/keyur140/kp26-shrink/issues/new/choose). For a security problem, please follow [SECURITY.md](https://github.com/keyur140/kp26-shrink/blob/main/SECURITY.md) and do not open a public issue.
