# KP26 Shrink v1.2.3


- Audio now recodes in Smart and Max on Android (native AAC-LC .m4a), browser (WebCodecs AAC .aac, MediaRecorder Opus/MP4 fallback) and Python/ffmpeg (source-capped Opus/MP3/AAC). Exact remains gzip exact. Smart: stereo, up to 44.1 kHz, AAC capped at 96 kbit/s; Max: mono, up to 32 kHz, AAC capped at 40 kbit/s; both also capped below source bitrate and kept only if smaller and decoded SNR/duration/RMS checks pass, otherwise the exact payload is held and declared. Tags/cover art are not preserved in Smart/Max. All three modes now apply to audio, image and video.

