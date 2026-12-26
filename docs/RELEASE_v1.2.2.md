# KP26 Shrink v1.2.2

## Fixed

- Video timestamps are rebased to a common zero on the Android, browser-fallback and Python/ffmpeg paths, preserving relative audio/video offset. A shrunk video no longer holds its first frame for about the original duration while audio plays.
- Encoder, remux and single-track copy timestamps are kept strictly increasing per track.
- The browser fallback rewinds and paints frame 0 before recording starts.

## Verified

- New regression tests in tests/test_video_timestamps.py cover all three paths, including a functional ffmpeg offset-video test when ffmpeg is available.
- Full test suite, checksum manifest, number checks and app-copy sync checks pass (see CI).
