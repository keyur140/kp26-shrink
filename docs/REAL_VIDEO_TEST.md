# Real video shrink test — Keyur's crowd video (2026-12-24)

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X · CC BY-NC-ND 4.0 (see ../LICENSE-DOCS.md)

> **Note added 2026-12-25.** This page is a record of 24 December 2026. It is left as it was written. The video is private and no result file is in the repository, so nobody else can repeat this test ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), B5 and B6). "FLAC in exact mode" is no longer so: since engine 0.5.2, exact mode keeps the file's own bytes and encodes nothing again ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), E1).

Original: 22,014,970 bytes, 10.16 s, 2320x1080 HEVC, 299 frames
(avg ~29.4 fps; container r_frame_rate field says 120), AAC 256 kbps.
SHA-256: f46a0f0f019abfe8940035c9a839ef6462e9bacc60dda729aba4afa1501856d5

## kp26shrink small mode, first run (before fix)
- AV1 (libaom) CRF35 + H.264 CRF23, 30 dB PSNR gate, ~11 min encode.
- Result: NO strategy passed the gate; nothing stored.
- Root cause found: the toolkit did not normalise frame rate. The file's
  r_frame_rate says 120 while it really averages ~29.4 fps, so the PSNR
  comparison misaligned frames and scored good encodes below the floor.
  The gate did its job (refused rather than silently degrade), but the
  measurement was wrong — a measurement bug, not a codec failure.

## Manual candidates (fps normalised to 30, audio kept as AAC 96 kbps)
PSNR/SSIM measured against the original, both sides fps-normalised.

| Candidate | Bytes | Shrink | PSNR dB | SSIM |
|---|---:|---:|---:|---:|
| H.264 CRF23 veryfast | 13,569,608 | x1.62 | 42.30 | 0.9770 |
| AV1 (SVT) CRF35 preset 8 | 7,591,825 | x2.90 | 42.27 | 0.9737 |
| HEVC CRF28 faster | 5,298,431 | x4.15 | 40.26 | 0.9645 |

All three pass the 30 dB small-mode floor by a wide margin. HEVC wins
on size; AV1 matches H.264 quality at 56% of its size.

## Toolkit fixes made from this test (2026-12-24)
- fps probed from avg_frame_rate and normalised in encode + PSNR.
- HEVC candidate added; AV1 switched libaom -> SVT-AV1 (minutes -> ~2 min).
- Audio kept (AAC/Opus; FLAC in exact mode).
- Speed gate: candidate over 240 s recorded as failed, not a hang.

## Sealed pack, fixed toolkit (small mode)
- 22,014,970 -> 5,277,962 bytes payload (x4.17) via hevc-crf28+aac,
  quality 40.32 dB, gate passed. AV1 7,345,560 B / 42.28 dB and
  H.264 13,403,411 B / 42.36 dB also passed; smallest passing won.
- Container: crowd-video-small.kp26; unpack verified, seal OK,
  HEVC video + AAC audio driven back.

## Honest read
A real crowded-station video is high-entropy content: hundreds of faces,
lights, reflections, camera shake. Unlike the synthetic video
(x1,749 at 51.2 dB), real camera video shrinks x1.6-x4.2 at high
quality. Exact/bit-identical shrink of real video is not on offer from
codecs; that only comes from recipe-regeneration of structured content.
The KP26 wrapper's value here was real though: seal first, gate honestly,
record the failure, find the measurement bug, fix it, re-run.
