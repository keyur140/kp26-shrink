# KP26 Shrink v1.3.2

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID https://orcid.org/0009-0008-5261-043X
Conducted independently; not an official Brunel University London project.

Engine 0.5.6 · app 1.3.2 · 235 automatic tests on five versions of Python, and 78 checks in a real browser

**[Open the app](https://keyur140.github.io/kp26-shrink/)** · `pip install kp26-shrink` · [Wiki](https://github.com/keyur140/kp26-shrink/wiki) · [Changelog](https://github.com/keyur140/kp26-shrink/blob/main/CHANGELOG.md) · [Known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md)

## Look at your smaller videos first

Smaller videos from earlier versions can have faults. **Play them to the end, with the sound on, before you delete an original.** If you still have the original, make them smaller again with this version.

- **Android app of v1.1.0 and v1.2.1**, on Android 11 and newer: the sound of a video could be lost (A24).
- **App in the browser**, every version up to 1.3.1: the sound came a little early, the picture stood still while the page was left, and a copy could be cut short or silent (A25, A27).
- **Python tool of v1.3.0 and v1.3.1**: picture and sound came apart when one of them starts later (E22).

## What is new since v1.3.1

- **The Advanced page works.** Its button did nothing in v1.3.0 and v1.3.1, and most settings had no effect. Now every setting changes the file: size limit, size and shape, format, quality, bitrate, pictures a second, channels and date.
- **Sounds get smaller too**, in Smart, Max and Advanced. Before, every sound was kept as it was, behind a red box.
- **Picture and sound of a smaller video stay together**, and a copy that is not whole or has lost its sound is refused.
- **A new Android app**, the first since v1.2.1, with all of this.
- **The Python package brings what it needs.** `pip install kp26-shrink` left out numpy, Pillow and brotli, so photos and sounds stopped with an error (P9).

## Good to know

- **The Android app** (`KP26-Shrink-OS-v1.3.2.apk`, Android 8 and newer) can be installed over the older one, and the library stays. It does not update by itself.
- Smart, Max and Advanced keep a smaller copy, not the original. Use Exact when the file itself matters.
- A browser that hands over no sound of a video (Safari, and Firefox before version 149, by their documentation) keeps such a video exact.
- The app was tried in Chrome and on virtual Android phones (Android 9, 11, 14 and 16), not in Safari or Firefox and not on a real phone.

## What is measured, and what is not

Everything measured so far is exploratory. The registered test (OSF [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3)) has not been run.

## Check it

```
git clone https://github.com/keyur140/kp26-shrink && cd kp26-shrink
git checkout v1.3.2
python3 tools/sums.py --check
```

Archived on Zenodo, DOI for all versions: [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747).

Licence: code AGPL-3.0-only or commercial, documents CC BY-NC-ND 4.0 or commercial. The word list of the Brotli format is data under the MIT licence.
