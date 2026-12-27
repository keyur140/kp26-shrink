# KP26 Shrink v1.4.0

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID https://orcid.org/0009-0008-5261-043X
Conducted independently; not an official Brunel University London project.

Engine 0.5.6 · app 1.4.0 · 240 automatic tests on five versions of Python

**[Open the app](https://keyur140.github.io/kp26-shrink/)** · `pip install kp26-shrink` · [Wiki](https://github.com/keyur140/kp26-shrink/wiki) · [Changelog](https://github.com/keyur140/kp26-shrink/blob/main/CHANGELOG.md) · [Known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md)

## What is new since v1.3.2

- **JPEG photos repack losslessly in Exact mode** (Python tool, optional extra `pip install 'kp26-shrink[jxl]'`, Python 3.11 or newer). A JPEG XL repack is tried as one more Exact candidate and kept only when the original JPEG comes back byte for byte, metadata included, checked by SHA-256. Without the extra, or when a JPEG cannot be repacked, the plain compressors are used as before. On the test photos of 27 December 2026 this gave about 1.23 to 1.31 times smaller containers with the original restored exactly. Exploratory, not a registered result.
- **Studio History and Trash in the app.** Everything sealed and restored is listed in History; deleted items go to Trash first and can be brought back. Entries carry a keep-until date 30 days ahead.
- **Restore original is a clear button** on every item whose container holds the original. Smart and Max still keep a smaller copy, not the original; use Exact when the file itself matters.
- **Shrinking a `.kp26` file again asks first** and warns that the second layer does not make it smaller. Restoring twice still gives the original back exactly.
- **A new Android app** with all of this.

## Good to know

- **The Android app** (`KP26-Shrink-OS-v1.4.0.apk`, Android 8 and newer) can be installed over the older one, and the library stays. It does not update by itself.
- A container that holds a JPEG XL repack needs the optional extra to restore in the Python tool; the app says so instead of failing silently. Containers without it open everywhere as before.
- Phone videos and other already compressed files barely shrink in Exact mode (about 1.002 times on the test video of 27 December 2026). That is the entropy limit, not a fault: bigger shrink means Smart or Max, which keep a smaller copy.
- The app was tried in Chrome and on virtual Android phones, not in Safari or Firefox and not on a real phone.

## What is measured, and what is not

Everything measured so far is exploratory. The registered test (OSF [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3)) has not been run.

## Check it

```
git clone https://github.com/keyur140/kp26-shrink && cd kp26-shrink
git checkout v1.4.0
python3 tools/sums.py --check
```

Archived on Zenodo, DOI for all versions: [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747).

Licence: code AGPL-3.0-only or commercial, documents CC BY-NC-ND 4.0 or commercial. The word list of the Brotli format is data under the MIT licence.
