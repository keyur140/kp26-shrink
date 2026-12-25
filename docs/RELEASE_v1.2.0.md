# KP26 Shrink v1.2.0

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID https://orcid.org/0009-0008-5261-043X
Conducted independently; not an official Brunel University London project.

Engine 0.5.3 · app 1.2.0 · 207 automatic tests, on five versions of Python

**[Open the app](https://keyur140.github.io/kp26-shrink/)** · [Wiki](https://github.com/keyur140/kp26-shrink/wiki) · [Changelog](https://github.com/keyur140/kp26-shrink/blob/main/CHANGELOG.md) · [Known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md)

## What is new since v1.1.0

- **Open any `.kp26` that holds an original, and get it back in the app**, byte for byte, whichever compressor packed it: gzip, zstd, xz, LZMA, bzip2 or Brotli. Containers with several files open too.
- **"Is this the original?"** Pick a file and the app tells you. A smaller copy finds its original in your library by itself.
- **Signatures** can be checked in the app, with the signer's public key.
- **Exact means exact for every kind of file.** In v1.1.0 the Python tool wrote pictures, sound and video again.
- **Smaller versions keep more.** The Python tool keeps every sound channel, transparency, the turn of a photo and its colour profile. What a copy does not carry is listed in its container.
- **Safety fixes.** In v1.1.0 a hostile container could run script in the app, and one file could show two different contents. Both are closed.
- **The app updates only when you say so**, and checks every new file first.

## Good to know

- **There is no Android app file in this release.** The one in v1.1.0 does not have the safety fixes. Use the app in the browser. It can be installed from there, and it works offline.
- Smart and Max keep a smaller copy, not the original. Use Exact when the file itself matters.
- A container that another ZIP program has written again is refused.
- Making a file from a recipe, and files of more than 2 GiB, need the Python tool.
- The app was tried by hand in Chromium only, not in Safari or Firefox and not on a phone.

## What is measured, and what is not

Everything measured so far is exploratory. The test files are few, and code made them up. The registered test (OSF [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3)) has not been run. The report attached to v1.1.0 says "adaptive wins 3/3". That did not hold, and it is [corrected](https://github.com/keyur140/kp26-shrink/wiki/Benchmarks-and-Evidence).

## Check it

```
git clone https://github.com/keyur140/kp26-shrink && cd kp26-shrink
git checkout v1.2.0
python3 tools/sums.py --check
```

Archived on Zenodo, DOI for all versions: [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747).

Licence: code AGPL-3.0-only or commercial, documents CC BY-NC-ND 4.0 or commercial. The word list of the Brotli format is data under the MIT licence.
