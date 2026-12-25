# KP26Shrink benchmark v1 (deterministic synthetic corpus)

| File | Split | Mode | Original | Payload | Ratio | Strategy | Quality dB | Segment min | Verify |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| aud-chirp.wav | dev | small | 352,878 | 33,628 | x10.49 | opus-48k | 36.89 | 36.56 | True |
| aud-noise.wav | dev | small | 384,078 | 384,078 | x1.0 | stored-raw | None | None | True |
| aud-sine.wav | held-out | small | 352,878 | 29,102 | x12.13 | opus-48k | 43.01 | 41.72 | True |
| bin-random.bin | dev | small | 200,000 | 200,000 | x1.0 | stored-raw | None | None | True |
| code-sample.py | dev | small | 18,231 | 2,054 | x8.88 | brotli-11 | None | None | True |
| data-records.json | held-out | small | 73,576 | 11,401 | x6.45 | brotli-11 | None | None | True |
| doc-text.txt | dev | small | 86,000 | 55 | x1563.64 | brotli-11 | None | None | True |
| img-flat.png | dev | small | 1,998 | 110 | x18.16 | webp-lossless | None | None | True |
| img-gradient.png | held-out | small | 2,043 | 1,542 | x1.32 | webp-lossless | None | None | True |
| img-noisy.jpg | dev | small | 159,846 | 92,354 | x1.73 | webp-q80 | 33.19 | 32.51 | True |
| recipe-gradient.recipe.json | dev | regenerative | 8,869 | 57 | x155.6 | recipe:gradient-image | None | None | True |
| recipe-records.recipe.json | held-out | regenerative | 826,640 | 52 | x15896.92 | recipe:json-records | None | None | True |
| vid-mandel.mp4 | dev | small | 432,328 | 186,353 | x2.32 | hevc-crf28+aac | 33.51 | 32.76 | True |
| vid-testsrc.mp4 | dev | small | 226,778 | 157,443 | x1.44 | hevc-crf28+aac | 37.87 | 37.96 | True |

Hashes, candidates, failures and decisions: RESULTS.json. Synthetic corpus. Numbers for real media: docs/REAL_VIDEO_TEST.md and docs/RESULTS_2026-12-24.md.
