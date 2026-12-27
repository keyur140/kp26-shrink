# KP26 Shrink

Give it a photo, a sound, a video or any other file. It tries several ways of storing it, checks each one, and keeps the smallest that holds its promise. The result is one sealed `.kp26` file with the evidence inside.

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · [ORCID](https://orcid.org/0009-0008-5261-043X). Conducted independently; not an official Brunel University London project.

**[Open the app in your browser](https://keyur140.github.io/kp26-shrink/)** · [Code](https://github.com/keyur140/kp26-shrink) · [Wiki](https://github.com/keyur140/kp26-shrink/wiki) · [Known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md) · [Changelog](https://github.com/keyur140/kp26-shrink/blob/main/CHANGELOG.md)

## Install

```
pip install kp26-shrink
```

It needs Python 3.10 or newer. It also uses the programs `zstd` and `xz`, and `ffmpeg` for sound and video. On Ubuntu or Debian: `sudo apt install ffmpeg zstd xz-utils`.

## Use

```
kp26shrink try    photo.jpg                 # every way of storing it, as a table. Nothing is kept
kp26shrink pack   photo.jpg --mode exact    # the same file back, byte for byte
# Optional, for JPEG files in Exact mode: pip install "kp26-shrink[jxl]"
# adds a JPEG XL lossless repack candidate. It is kept only when the
# original JPEG comes back byte for byte (metadata included); without
# the extra, JPEG files use the plain compressors as before. The app
# does not restore jxl-jpeg payloads yet; this tool does.
kp26shrink pack   photo.jpg                 # a smaller version with measured quality
kp26shrink info   photo.kp26                # the promise and all the evidence
kp26shrink unpack photo.kp26 -o back.jpg    # check the seal, then give the file back
python -m kp26verify photo.kp26             # a second checker, which shares no code with the first
```

## Good to know

- **A smaller version is not the original, and the original is not kept beside it.** Use `--mode exact` when the file itself matters.
- **Versions 1.3.0 and 1.3.1 of this package** could move the picture and the sound of a video apart when one of them starts later. Play a video that they made smaller before you delete its original. 1.3.2 repairs that ([E22](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md)).
- The sound of a video is encoded again, and its quality is not measured.
- Everything measured so far is exploratory. The registered test (OSF [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3)) has not been run. Nobody outside the lab has repeated a test or reviewed the security.

## Cite and licence

DOI for all versions: [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747). Code: AGPL-3.0-only, or a [commercial licence](https://github.com/keyur140/kp26-shrink/blob/main/COMMERCIAL.md). Documents: CC BY-NC-ND 4.0, or a commercial licence.
