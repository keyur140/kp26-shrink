## [1.4.0] - 2026-12-27 (app v1.4.0, engine v0.5.6-intelligent)

**JPEG photos can be repacked losslessly in Exact mode, and the app
gained Studio History and Trash pages.**

- With the optional extra (`pip install 'kp26-shrink[jxl]'`, Python
  3.11 or newer) the Python tool tries a JPEG XL repack of a JPEG file
  as one more Exact candidate. It is kept only when the original JPEG
  comes back byte for byte, metadata included, checked by SHA-256;
  otherwise the plain compressors are used as before. On the test
  photos of 27 December 2026 this gave about 1.23 to 1.31 times
  smaller containers with the original restored exactly. This is
  exploratory, not a registered result.
- The app keeps a History of what was sealed and restored, and deleted
  items go to a Trash page first, where they can be brought back.
  Entries carry a keep-until date 30 days ahead.
- **Restore original** is now a clear button on every item whose
  container holds the original. Smart and Max still keep a smaller
  copy, not the original; use Exact when the file itself matters.
- Shrinking an already shrunk `.kp26` file asks first and warns that
  the second layer does not make it smaller.

## [1.3.2] - 2026-12-26 (app v1.3.2, engine v0.5.6-intelligent)

**The Advanced page works now.** In app 1.3.0 and 1.3.1 a tap on its
button did nothing: the script stopped while it built the page (A20).
Behind the button, 18 of the 25 settings changed nothing (A21).

- The page is rebuilt and shows only settings that change the file: size
  limit, date, largest width and height, shape (whole, cut or stretched),
  making small pictures larger; for photos the format, quality,
  see-through parts, noise and sharpness; for videos the format, bitrate
  and pictures a second; for sounds the format, bitrate, channels and
  samples a second. Settings can be saved as sets.
- Left out is what a page in a browser cannot do: a second encoding pass,
  AVIF and MP3 files, and carrying tags or a colour profile over to a new
  file. The two fields for an estimate are gone as well.
- The container lists the settings it was made with, and the date of the
  file if that is wished (`advanced_settings`, `original_modified_at`).
- In the Android app the phone's own encoder takes the settings for videos.

**Sounds get smaller now.** Since app 1.2.3 every sound in Smart and Max
ended in the red FAILED box and was kept as it is (A22). A copy starts a
few milliseconds later than the original, and the two were compared
without lining them up.

- The start is found first, to the very sample. Then the copy is compared,
  and it is kept from 15 dB (Smart) or 8 dB (Max and Advanced) up.
- A sound that is kept as it is no longer opens the red box. The message
  at the end says why.
- The app writes AAC, or Opus in an Ogg file. The Android app does the
  same. Its own second way for sounds was never reached and is removed.
- A sound of more than 15 minutes is kept as it is (A23).

**Picture and sound of a smaller video stay together, and no part is
missing.** All three programs had faults here, each one its own.

- *The Python tool (E22).* Engines 0.5.4 and 0.5.5 moved the picture and
  the sound to zero, each by itself. When a picture starts 1.5 seconds
  after its sound, the two then came 1.5 seconds apart. The check compared
  how long each of them is, and did not see it. Engine 0.5.6 leaves every
  moment where it was, as 0.5.3 did. The check now compares when picture
  and sound start and end, in Matroska files too. In an MP4 both start at
  once, with the first picture or with silence, because Android 10 and
  older do not read the note that one of them starts later. Newer versions
  of ffmpeg (seen with 8.0 and 9.0) write that note when nothing is said.
- *The Android app (A24).* On Android 11 and newer the sound of a video
  could be lost as a whole. The sound of many files starts with a short
  lead-in before time zero, and the app took that for the end. The app
  files of v1.1.0 and v1.2.1 hold this code. The new code keeps every
  packet of the sound, counts them, and refuses a copy without them. It
  comes to a phone with the next Android app file.
- *The app in the browser (A25).* The sound came about a tenth of a second
  early. When the page was left, the picture stood still and the sound
  went on. When the phone stopped the video, or the file broke off, the
  part up to there was kept as the copy. Now the two are in step, the
  screen stays on, the video waits until the page is back, and a copy that
  is not whole is refused. When the sound stalls for a moment, the browser
  lets the picture run ahead of it. Both go on from where the sound was then.
- *A sound that the app is not told of (A27).* A browser and a phone say
  nothing of a kind of sound they do not know, such as AC-3 or PCM, which
  many films and cameras have. Safari, also on the iPhone, and Firefox
  before version 149 hand over no sound of a video at all. The copy was
  silent then, and only its details said so. Now the app asks the file
  itself whether it has a sound, and refuses a copy without it. The video
  is kept exact, and the app says why.
- *A correction to the entry of v1.2.2 below.* It calls it a fault that a
  copy holds its first picture while the sound plays, and says that the
  offset between the two is kept. An MP4 file shows the first picture until
  the second one is due, and that is what keeps picture and sound together.
  The offset was not kept. The container now says when the first picture is
  held for more than a tenth of a second.

**The buttons stay where they are while the page opens (A26).** The six
numbers at the top came a moment after the rest and pushed everything
below them down. A quick tap could land beside its button. Their places
are kept from the start now.

**A smaller photo says one thing more that it leaves out:** whatever else is
inside the file, such as the short film of a motion photo.

**The name of a sound candidate tells its bitrate.** Since engine 0.5.5
Opus and MP3 get at most 45 % (`tiny`: 32 %) of the bitrate of the
original. The MP3 one was called `mp3-64k` all the same. Now it is called
what it is, such as `mp3-57k`.

**The Python package brings what it needs (P9).** `pip install kp26-shrink`
left out numpy, Pillow and brotli, so `small` and `tiny` stopped with an
error for photos and sounds. The package has a page of its own on PyPI now.

**How it is tried from now on**
- `tests/app_in_browser.mjs` opens the app in Chrome, taps, types, picks
  files and looks at the files that come out. It changes every setting of
  the Advanced page, and it runs on every change. The tests of 1.2.3 and
  1.3.0 only looked for words in the source, and all the words were there.
- Films with a white flash and a beep at the same moment show whether
  picture and sound stay together: in the Python tests, in the browser and
  on the virtual phones. In some of them the picture starts late, or the
  first part was cut away.
- The test on virtual phones compares the sound of every video packet by
  packet, and the pictures moment by moment. Before, it only asked whether
  there is a sound track. It also makes three videos with settings of its
  own, and a sound.
- No file of the repository may hold hidden control characters.
- The package for PyPI is installed in an empty place and packs a photo
  and a sound before it is published.
- The workflow `release` stops when the signing key is missing. It only
  warned before, so v1.3.0 and v1.3.1 have no Android app file (P8).

## [1.3.1] - 2026-12-26

Documentation only: the package description now records the Advanced interface (v1.3.0) and that kp26-shrink is published on PyPI. No code changes.

## [1.3.0] - 2026-12-26

*This entry was missing and was written later on the same day.* The Advanced
button and its page, which did not work (see the top of this list), and the
Python package `kp26-shrink` on PyPI. The notes are in `docs/RELEASE_v1.3.0.md`.

## v1.2.3, released with v1.3.0 (2026-12-26: app v1.2.3, engine v0.5.5-intelligent)

- Audio now recodes in Smart and Max on Android (native AAC-LC .m4a), browser (WebCodecs AAC .aac, MediaRecorder Opus/MP4 fallback) and Python/ffmpeg (source-capped Opus/MP3/AAC). Exact remains gzip exact. Smart: stereo, up to 44.1 kHz, AAC capped at 96 kbit/s; Max: mono, up to 32 kHz, AAC capped at 40 kbit/s; both also capped below source bitrate and kept only if smaller and decoded SNR/duration/RMS checks pass, otherwise the exact payload is held and declared. Tags/cover art are not preserved in Smart/Max. All three modes now apply to audio, image and video.

## v1.2.2, released with v1.3.0 (2026-12-26)

### The repair

**A made-smaller video no longer holds its first picture while the sound plays.** Video and sound timestamps are now rebased to a common zero on every path - the Android transcoder, the browser fallback and the Python/ffmpeg toolkit - preserving their relative offset and keeping each track strictly increasing. Previously an absolute or edit-list offset could leave the picture frozen for about the original duration while audio played from the start.

Regression tests cover all three paths, including an ffmpeg test that creates a video whose picture starts two seconds late and verifies both tracks start together after rebasing.

## Release v1.2.1 (2026-12-25: app v1.2.1, engine v0.5.3-intelligent)

The first release since v1.1.0. It holds everything in the sections of
2026-12-25 below. The notes are in `docs/RELEASE_v1.2.1.md`.

**The Android app (new in app 1.2.1)**
- A new app file with everything the website app has, and with the safety
  fixes that the file of v1.1.0 does not have (A4).
- Saving and sharing work on Android 8 and 9 too: there the app asks where
  the file goes (A5). From Android 10 a file is saved to Downloads/KP26,
  and it is not visible there before it is complete.
- Files go to the phone and come from other apps in pieces: up to 512 MB
  from another app (before: 64 MB), and several can be shared at once (A17).
- A file from another app goes to the window that is open. Before, each
  one opened a second window on the same library.
- **A video larger than 1,280 pixels could lose most of its picture.** On
  some phones the smaller copy showed only the top left part. It was seen
  on virtual phones, and the app of v1.1.0 has the same code (A18). The
  whole picture is now drawn at the new size.
- Any file can be picked. A phone without an app to pick files with gets a
  message; before, the app could stop.
- An address that points into the app's own storage is refused, and
  temporary files of an earlier run are removed at the start.
- On the website, app 1.2.1 does the same as 1.2.0.

**How it is built and tried**
- The workflow `android` builds the app and tries it on virtual phones
  (`android/test_on_phone.mjs`), signed with a key for that run only.
- The workflow `release` signs the app with the author's key and stops when
  the certificate is not the one in `android/SIGNER.txt`.

**Also**
- The version, the date and the way to cite were brought up to date.
- The wiki copy is repaired: it had skipped pages whose size did not
  change (P7).

## Open any .kp26 in the app (2026-12-25, app v1.2.0; engine stays v0.5.3-intelligent)

The website serves app 1.2.0 from this change on. The author asked for this and chose "Build all of
it" (`DECISIONS.md`, 19). The Python tools and the container format are
not changed.

**What is new**
- **The app gives back the original from every container that holds it**,
  whichever compressor packed it: gzip, zstd, xz, LZMA, bzip2 or Brotli.
  Before, it could undo gzip only (A3). An original is handed out only
  when its SHA-256 is the one in the container.
- **Bundles.** A container with several files is one item in the library.
  Each file has a download button, and there is one for all.
- **A smaller copy finds its original.** When both are in the library, the
  copy shows "Download original". They are matched by SHA-256.
- **"Is this the original?"** Pick any file, and the app says whether it
  is, byte for byte, the original of something in the library, or a copy.
- **Signatures** are checked in the app with the signer's public key.
- **Plain words before something is lost (A14).** Under the mode buttons
  the app says that Smart and Max keep a copy and not the original, and
  every copy says it again. A smaller copy of an Exact item is added
  beside it and no longer replaces it. The app asks before a copy is
  replaced and before the last exact copy is removed.
- A file whose shrunk copy is in the library can now be added in Exact
  mode too. Before, it was refused as a duplicate.
- A single `.kp26` that is opened shows its content at once.
- A picture or sound that an engine up to 0.5.2 had encoded again under
  the word "exact" comes back as that new file, and the app says so.
  Before, its download was refused.

**How it is built**
- `app/unpack.js`: four unpackers written from the published formats, with
  no outside code. They run in a worker for larger files, and in the page
  where there is no worker.
- `app/brotli-words.js`: the word list that every Brotli program needs. It
  is data from the Brotli library under the MIT licence (`NOTICE.md`).
- The update from app 1.1.2 brings the two new files with it, each checked
  against its SHA-256.

**Limits**
- Recipes and files of more than 2 GiB stay with the Python tool (A15). A
  double click on a computer does not open the app (A16).

**Tests**
- 207 tests (before: 193). New: `tests/test_unpack.py` (8 tests: each
  unpacker against the real program on files of many kinds, every word and
  every word change of Brotli, damaged data, data that expands without
  end) and 6 tests of the app with containers made by the engine.
- Tried by hand in Chromium on 2026-12-25, on a phone-sized screen: the
  step from 1.1.2 to 1.2.0 with an existing library, the compressors
  without a network connection, pairing, bundles, signatures and the
  questions. No other browser and no phone was tried (A8).

## Five open points fixed (2026-12-25, engine v0.5.3-intelligent, app v1.1.2)

On `main`. Not a GitHub release and not a tag: v1.1.0 stays the archived
release until the author makes a new one. The website serves app 1.1.2
from this change on. The author said yes to five of the open points on
2026-12-25 (`DECISIONS.md`, 18): fixes and hardening, and nothing else.
The plan registered on OSF is not touched. No code is frozen there yet,
so these are changes before the code freeze (`DEVIATIONS.md`, N4 to N9).
Fixing the five turned up more faults of the same kinds. Each of them
was reproduced on engine 0.5.2 or app 1.1.1, or read in their code, and
each has a test now.

**What is different for you**
- A container has one fixed layout. A file that another ZIP program has
  written again (compressed, with a comment or with extra fields) is
  refused, and so is a container with an entry of 2 GiB or more from
  engine 0.5.2 or older. Everything else the tools and the app have
  written still verifies.
- `exact_reconstruction: true` now always means: the same file, byte
  for byte. "The same pixels or samples in a new file" has a field of
  its own.
- In `small` and `tiny` mode some files come out differently: a sound
  keeps all its channels, a picture its transparency, its turn and its
  colour profile, and a plain compressor wins where it is smaller.
- `--profile balanced`, `--profile quality` and `--profile fast` choose
  by new rules. The default profile keeps its rule.
- Unpack with engine 0.5.3 or newer. An older engine still opens a new
  container, and still mixes sound down and drops transparency on the
  way back.

**One layout for a container (S3, O4)**
- The entries stand one after the other from the first byte, each
  stored as it is. Then comes the list with exactly those entries in
  the same order, then the 22-byte end record, and the file ends.
  No compression, no comment, no extra field, no data descriptor, no
  ZIP64, nothing before, between or after the parts. A container is
  smaller than 4 GiB and has at most 10,000 entries with plain ASCII
  names (`docs/CONTAINER_SPEC.md`, "Layout").
- The engine and the app walk a file from its first byte, the second
  checker (`kp26verify.py`) from its end record. All three refuse the
  hand-built file that showed two different contents, each with a
  correct seal. The engine no longer uses Python's `zipfile` to read or
  write a container.
- What a file holds beyond its parts is never loaded: a file of almost
  4 GiB with a long tail is refused with little memory.

**What small and tiny mode keep (E2, E15, E16, E17, O1)**
- Sound keeps every channel. The quality is measured on every channel,
  and the worst second of the worst channel must pass.
- A picture keeps its transparency, and transparency counts in the
  quality number. A photo that carries an orientation tag is stored the
  way it is shown: before, it came back lying on its side. The colour
  profile goes into the stored copy.
- What an encoding cannot hold is not encoded again: an animated
  picture (before: only its first frame was stored), a picture with
  more than 8 bits a channel or in CMYK, a file with several sound
  tracks or with subtitles, HDR video. The candidate is recorded as
  "not tried" with the reason, and the file itself is kept by a plain
  compressor.
- What a file holds decides whether it is a sound or a video. An Ogg
  file with a film in it was taken for a sound, and only its sound was
  stored. A file with sound only in an MP4 wrapper was taken for a
  video and kept as it is without a word.
- A video that carries a rotation no longer stops the tool with a
  traceback.
- Whatever a stored copy does not carry is listed in the container
  under `reductions`, in plain sentences: tags, a turn that was applied,
  a frame rate that was set, sound that was encoded again.

**What "exact" means (E3, O2)**
- `exact_reconstruction` is `true` only when the payload is the file
  itself. A picture, sound or video payload says `canonical_form` (the
  form in which pixels or samples are compared) and `canonical_exact`
  (`true` for a lossless encoding).
- `fallback_to_exact` is written in `small` and `tiny` mode. It is
  `true` when a picture, a sound or a video was kept without loss
  because no lossy candidate passed. The registered plan counts a
  silent fallback as a defect. It is not silent any more.
- `unpack` checks a promise before it writes anything, and says which
  of three things came back: the original file, the same pixels or
  samples in a new file, or a smaller version. It refuses a manifest
  whose fields contradict each other, a picture of another size and a
  sound with another number of channels than the manifest says.
- Containers from engine 0.5.2 or older are read the way they were
  written. The format name stays `kp26shrink/2`.

**Plain compressors compete everywhere (E4, E18, O3)**
- zstd, xz, LZMA, bzip2, gzip, Brotli and "store as it is" are
  candidates for every file in every mode. In `small` and `tiny` mode a
  result can no longer be larger than exact mode would give.
- Every FLAC candidate carried 8,192 empty bytes that ffmpeg reserves
  for tags. They are gone.
- Of two candidates of the same size, the one that keeps more of the
  original wins.

**Profiles and limits (E13, E20, O9)**
- `balanced` compares the lossy candidates with each other and takes
  the smallest within 3 dB of the best of them. A candidate that loses
  nothing is taken instead when it is no larger. Before, it chose the
  same as `quality`.
- `quality` keeps the most: the file itself.
- `fast` takes the quickest candidate that makes the file smaller.
  Before, it took the shortest time alone, and keeping a file as it is
  takes no time.
- Every candidate records the time it took. `--max-seconds`,
  `--min-quality` and `--hardware` now hold for every file of a folder,
  and `--max-seconds 0` is a limit of zero seconds, not "no limit".

**The command line (E14, E19)**
- `sign` verifies a container first and refuses one whose seal is
  broken. Before, it signed it.
- One line instead of a traceback: `inspect` on a broken container,
  `try --mode regenerative`, a command that needs numpy or Pillow when
  the package is not installed.
- A file that is named like a picture, a sound or a video and cannot be
  read as one is kept as it is, with the reason in the container.
  Before, it stopped the tool.
- When the Python package Brotli is not installed, the container lists
  Brotli as a candidate that was not tried. Before, it was left out
  without a word.

**App 1.1.2**
- The app checks the same layout as the Python tools and refuses the
  file with two contents.
- Smart and Max keep a moving picture exact. Before, they stored its
  first frame as a smaller version of the file (A9).
- The quality check of a picture counts transparency (A10).
- A copy made by Smart or Max lists what it does not carry: tags, the
  picture's own colour profile, a smaller size, and for a video what
  became of the sound. When Smart or Max kept a file exact, the
  container says that a shrink was asked for (A11).
- The detail view has three new rows: "What comes back", "Not carried"
  and "Shrink". A card that holds the same pixels or samples in a new
  file says "same content, new file".
- One message at the end of a run of files says what was added, what
  was kept exact and why, and what was not added and why. Before, a
  refusal was covered by the message for the next file (A12).
- Containers from engine 0.5.3 open with the right rows.
- Tried in Chromium on 2026-12-25: pictures, an animation, videos with
  one, two and six sound channels, hostile files, and the step from the
  live app 1.1.1 to 1.1.2 with a library that 1.1.1 had made. These
  checks were run by hand with a script. They are not part of the
  automatic tests, and no other browser was tried (A8).

**Benchmark**
- Benchmark v1 was run again with engine 0.5.3 on the machine of the
  0.5.2 run and saved as its own file
  (`benchmark/RERUN_2026-12-25_engine-0.5.3.json`): 11 of 14 rows chose
  the same strategy as the saved results of 24 December, 8 of 14 gave
  the same size. The three rows with another choice are both tones and
  the gradient: a plain compressor now keeps them without loss, at
  1,110, 4,372 and 231 bytes.
- On the 8 media files a plain compressor is smaller than the tool's
  choice on 0 of 8 (engine 0.5.2: 3 of 8). On the three held-out files
  the tool's choice is smaller than zstd-19 on 3 of 3, with 16,004
  bytes against 18,254. Neither is a finding: zstd-19 and the other
  plain compressors are among the candidates now, so the tool cannot
  come out larger than one of them.
- `tools/rerun_benchmark.py --write` names a run by its date and its
  engine, and refuses to replace a saved run. The saved results of
  24 December and the run of engine 0.5.2 are unchanged.

**Found and written down, not changed**
- The sound of a video is encoded again and its quality is not measured
  (E21). Whether to measure it is the author's decision (O10).
- "Worst second" for sound: a silent second is left out, and a short
  end piece counts as a whole second (B8, O7).
- A video that the app records again in the browser: sound with more
  than two channels is mixed down to two, and the recorded file states
  no length. The container says so since app 1.1.2 (A13).
- "Shrink again (Max)" replaces an Exact item in the library and does
  not ask first (A14). A question before that step is planned for the
  next version of the app.

**Tests**
- 193 tests (before: 132). New: `tests/test_layout.py` (8 tests: every
  writer is accepted by all three checkers, the file with two contents
  and more than fifty other departures from the layout are refused by
  all three, and no single changed byte makes them disagree) and
  `tests/test_what_is_kept.py` (42 tests: pictures, sound, video, what
  the container says, plain compressors, profiles, hardening). 9 new
  tests of the app and 2 of the tools.
- None of the 42 tests of `tests/test_what_is_kept.py` passes on engine
  0.5.2.

**Pages**
- `docs/CONTAINER_SPEC.md`: the layout, and a new section "What comes
  back". `ISSUES.md`: E2, E3, E4, E13 and S3 are fixed, with ten more
  fixed rows (E15 to E20, A9 to A12), two new limits (E21, A13) and one
  new open row (A14). `DECISIONS.md`: the author's yes, the choices
  inside this change (21 to 32), and a new open point (O10).
  `DEVIATIONS.md`: N4 to N9. README and wiki brought in line.

## Pages and the standard (2026-12-25, engine v0.5.2-intelligent; app stays v1.1.1)

On `main`. Not a GitHub release: v1.1.0 stays the archived release until
the author makes a new one. The app's own files are unchanged, so the
website keeps serving app 1.1.1. This is the second half of the check of
the whole repository on 2026-12-25. Every mode was run on real files
before its page was written, and that turned up more than wording.

**Engine 0.5.2: exact means the same file**
- `--mode exact` was not exact for pictures, sound and video. The tool
  wrote them again with a lossless codec and called the result exact.
  The pixels or samples were the same, but a stereo sound came back with
  one channel, and a picture lost its transparency. Exact mode now uses
  only the byte compressors and "stored as it is", for every kind of
  file, and unpacks each candidate while packing to compare it with the
  original. This is what the registered hypothesis H2 asks for (SHA-256
  equal to the original). Containers made in exact mode by 0.5.1 or
  older still unpack. They may hold such a rewritten file.
- Packing an empty file no longer stops with a division by zero.
- The command line says in one line what is missing, instead of a
  traceback: a file that is not there, a file that is no container, or
  an outside program (zstd, xz, ffmpeg, ffprobe, openssl) that is not
  installed or fails. A missing program is an error and is never
  skipped: the set of candidates stays fixed. `python3 kp26atom.py`
  runs without a file name and then shows the collision demo only.
- New tests: exact mode gives back the same bytes for a stereo sound, a
  picture with transparency, a video, an empty file and a folder; random
  bytes are stored as they are and come back identical in every mode;
  the one-line messages above.

**A claim corrected**
- "Adaptive beats a fixed zstd baseline on 3 of 3 held-out files
  (42,045 B against 368,572 B)" does not hold. For the sound and the
  picture, zstd was never run: the baseline was the unchanged file, and
  the tool's result there was not the same file. With zstd-19 really run
  on the same three files, the tool's choice is smaller on 1 of 3, and
  zstd is smaller in total (18,254 B against 42,349 B). The README and
  the wiki say so now. The dated pages of 24 December carry a dated
  note. The registered text itself is not changed.
- The benchmark was run again on a second machine and saved beside the
  first run (`tools/rerun_benchmark.py`,
  `benchmark/RERUN_2026-12-25.json`): 14 of 14 rows chose the same
  strategy, 8 of 14 gave the same size. The saved results of 24 December
  are not overwritten.

**Found and written down, not changed.** Each of these changes what the
tools do or what the published numbers are, so they wait for the author
(`DECISIONS.md`, O1 to O9).
- `small` and `tiny` mode mix sound down to one channel and drop
  transparency, and the container does not say so (E2). They write
  `exact_reconstruction: true` for a rewritten file (E3). They try no
  plain compressor on pictures, sound and video, although on 3 of the 8
  media test files one is smaller and gives the same file back (E4).
- The profile `balanced` picks the same as `quality` (E13).
- The app reads a container from its start, the Python tools from its
  end. A file made of two containers shows each of them a different,
  correctly sealed content (S3).

**Pages**
- README rewritten in plain words in the lab's front-page layout: what
  it is, where it stands, the full benchmark table, the corrected claim,
  the limits, and links to the live app and the wiki. Banner: the chips
  "23 tests passing" and "Real video x4.17 gated" are replaced by facts
  that do not go out of date, and "proven" in the tag line is now
  "checkable".
- Wiki: 7 pages rewritten in plain words and checked against the code.
  New pages: FAQ, Glossary, KP26 checklist (10 of 20), Check it
  yourself, a sidebar and a footer. The wiki is written in `docs/wiki/`
  and copied to the GitHub wiki by a workflow.
- New: `ISSUES.md` (every known issue, open and fixed), `DECISIONS.md`,
  `DEVIATIONS.md`, `SECURITY.md`, `CONTRIBUTING.md`,
  `CODE_OF_CONDUCT.md`, `REPRODUCE.md`, `OSF_REGISTRATION.md`, three
  issue forms and a pull request form.
- Dated notes on the six pages of 24 December that carry out-of-date
  statements. Their own text is left as it was.
- Two corrected PDFs under new names:
  `docs/KP26_Shrink_Report_2026-12-25.pdf` and
  `docs/OSF_Registration_KP26_Shrink_2026-12-25.pdf`. The two PDFs that
  are on OSF and on release v1.1.0 are byte for byte unchanged, and a
  test holds them to their SHA-256.
- `docs/CONTAINER_SPEC.md` says what an exact copy is, and what
  `exact_reconstruction: true` means in small and tiny mode. The layout
  of a container is unchanged.
- The last line of `benchmark/RESULTS.md` named a folder that is not in
  the repository. That line, and the line of `benchmark.py` that writes
  it, now name the two pages that hold the numbers for real media. No
  number changed.
- `.zenodo.json` no longer calls the next version identical to v1.1.0.
  `codemeta.json` says Python 3.10 or newer. The licence table in
  `NOTICE.md` names `tools/`, `android/`, the workflows and the built
  copies of the app as code, as their file headers already did.

**Checks that run on every change**
- `tools/sums.py` with `SHA256SUMS.txt`: the SHA-256 of every file.
- `tools/check_numbers.py`: every ratio, quality value, size and count
  on the README, the wiki and the diagrams must come from a saved
  result, a setting in the code, a count, or a written record that is
  named. It found seven out-of-date numbers on the old front page and
  the banner.
- Workflows: the tests on five versions of Python and these checks,
  CodeQL, OpenSSF Scorecard, and the copy of the wiki. Every action is
  pinned to a full commit.
- 132 tests (94 before).

## Safety and updates (2026-12-25, app v1.1.1, engine v0.5.1-intelligent)

On `main` and on the website. Not yet a GitHub release: v1.1.0 stays the
archived release (APK versionCode 13, Zenodo, citation files) until the
author makes a new one. Found by a read-only check of the whole
repository on 2026-12-25; each fault below was reproduced before it was
fixed, and each fix has a test that fails without it.

**Two faults that needed a `.kp26` file made by someone hostile**
- App: text from a container's manifest (kind, strategy, name, contract,
  decision) was placed in the page as HTML, so a correctly sealed
  container could run script in the app. The app now builds the page
  from elements and text only, checks every field of a manifest before
  it is shown or stored, treats its own library the same way, and
  carries a content security policy with no inline script and no inline
  style. For that, script and styles moved out of `index.html` into
  `app.js` and `app.css`.
- Engine: `unpack` took the output name from inside the container, so a
  regenerative container (and a bundle) could write a file outside the
  working folder. Names inside a container must now be ONE plain file
  name; `unpack`, `verify` and the independent verifier refuse anything
  else, and `pack` refuses up front a file whose name it could not
  unpack again. The rule is in `docs/CONTAINER_SPEC.md` and is the same
  in the engine, the verifier and the app (tested against each other).

**More that the check and the tests turned up**
- App: it refused every container made by the Python engine ("manifest
  is not canonical JSON"), because it re-wrote numbers such as `30.0`
  in JavaScript's style before comparing. It now checks canonical form
  with numbers as written.
- App: no message was ever visible. One style rule hid every toast, so
  refusals, "duplicate skipped" and "vault health" were never seen.
- App: a `.gz` file that was stored as it is could not be downloaded
  back (it was unzipped on the way out and then failed its hash).
- App and engine: a small payload can no longer expand without limit.
  Decompression stops at the size the manifest declares (and at 4 GiB
  in the engine, 2 GiB in the app).
- Engine: containers made by the app now unpack byte for byte (they
  failed before). A promise of an exact copy is enforced: if the rebuilt
  data has another hash, nothing is written. Output is built in a
  temporary folder and moved into place only after the checks. A payload
  goes only to the decoder its type names (WebP, PNG or JPEG for
  pictures; FLAC, Ogg, MP3 or WAV for sound), so a payload that is
  really a playlist cannot make ffmpeg open other files.
- Engine and verifier: a broken `integrity.json` gives a clean REFUSED
  instead of a traceback; text from a manifest is quoted in one-line
  reports, so it cannot pose as part of the report or carry terminal
  control codes.
- App: "FULLY VERIFIED" is no longer shown for an old container that has
  a payload seal only; "Shrink again" seals the container it shows and
  says what its quality was measured against; sound stored gzipped can
  be played in the preview; the notice for a video that could not be
  shrunk gives the real reason; filter chips and cards work from the
  keyboard; the same file can be picked twice in a row.

**Updates: the person decides**
- The old service worker kept the first page it saw for ever, so nobody
  who had opened the app would have received a fix. New design, the
  lab's own: `version.json` lists the SHA-256 of every file; the app
  asks for it at most once a day or on "Check for updates"; on "Update"
  every file is downloaded, checked and only then switched to. A
  changed file or a damaged list is refused and the old version stays.
- One exception, once: a device still holding the v1.1.0 page is moved
  to this version on its next visit, because that page cannot update
  and has the fault above. The library stays.
- `tools/build_app.py` writes the list and copies `app/` to `docs/` and
  to the Android assets; the tests fail when a copy is out of date.
- PNG icons (192, 512, maskable, Apple touch) next to the SVG, for
  phones that do not take an SVG icon.

**Android wrapper (source only; the released APK is unchanged)**
- Only the app's own page is ever shown in the WebView; links open in
  the phone's browser. File names and error text handed to the page are
  written as proper JavaScript strings. Temporary file ids are letters
  and digits only. `allowBackup` is off, so the library is not copied
  to a cloud backup. Saving and sharing say plainly that they need
  Android 10 or newer instead of failing silently on Android 8 and 9.
  `build-apk.sh` packs all of the app's files and takes the version
  name from the app. These Java changes were compiled with `javac`
  against hand-written stand-ins for the Android classes, not against
  the Android SDK, and were not run on a phone: build and try the APK
  before giving it out.

**Tests:** 94 (was 44): 33 for hostile but correctly sealed containers
in the Python tools, 17 that run the app's own code and its service
worker under Node. They now run on every Python the project supports
(3.10, 3.11, 3.12, 3.13, 3.14) instead of 3.12 only. That is not for
show: while this change was being made, the new name rule passed on
3.12 and let `1:name.txt` through on 3.11, because it asked `pathlib`
what a drive is and `pathlib` changed its answer in 3.12. The rule is
now written out in full and asks nobody. In addition the app was driven
in a real browser (Chromium, by Playwright, not part of the automatic
tests; 146 checks): the proof files from the check, 43 hostile
containers, every kind of file out and back, the update path, the move
from the v1.1.0 page, a library left by the v1.1.0 page, seven screen
sizes, and the Android copy opened from a file.

**Not fixed here, stated so nobody assumes otherwise**
- The release list is not signed. It catches a damaged or half-finished
  upload, not someone who controls the website.
- GitHub Pages cannot send the header that stops other sites from
  framing the page.
- The app reads a container by its local file headers, the Python tools
  by its central directory; a container built to look different to the
  two is not detected as such (each tool still verifies what it reads).
- The old Android signing password is in the public history of
  `android/build-apk.sh`. Only the author can change the keystore
  password; an APK should not be signed with the old one.

## OSF registration approved + public launch (2026-12-24)
- OSF Preregistration (Study Plan) submitted and approved 2026-12-24,
  public: https://osf.io/sbda3/overview — DOI: [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3).
- Both PDFs uploaded to OSF Storage and verified listed:
  `OSF_Registration_KP26_Shrink.pdf`,
  `KP26_Shrink_Report_2026-12-24.pdf`.
- Repository made public; author connected it to Zenodo. GitHub
  Release v1.1.0 (APK versionCode 13 + PDFs) published and archived
  on Zenodo: [10.5281/zenodo.25616748](https://doi.org/10.5281/zenodo.25616748) (record https://zenodo.org/records/25616748;
  concept DOI [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747)).
- References added (KP26 Method/kp26kit foundation, ORCID, standards,
  codecs, prior art) in `docs/REFERENCES.md`, README, CITATION.cff
  and report PDF. 44/44 tests.

## P0 perfection pass (2026-12-24, app v1.1.0, versionCode 13)
- Removed the hardcoded Android signing password from
  `android/build-apk.sh`: credentials now come only from environment
  variables (`KP26_KEYSTORE_PASSWORD`, optional `KP26_KEY_PASSWORD`,
  `KP26_KEY_ALIAS`, `KP26_KEYSTORE`) with a clear error if unset.
  The old password exists in earlier private git history, so the
  signing keystore/password must be rotated before public launch.
- `.gitignore` hardened: keystores, APKs and `.idsig` files ignored.
- README Downloads wording corrected: no public Release/APK exists yet.
- Added colourful author PDFs: `docs/KP26_Shrink_Report_2026-12-24.pdf`
  and `docs/OSF_Registration_KP26_Shrink.pdf` (at that stage an OSF
draft; submitted later the same day, see entry above).
- P0 fixes: app full Merkle verification (entry hashes + Merkle root
  + manifest + payload seal, structured failures; verify-all counts
  full verification); image PSNR gate (Smart >=30 dB, Max >=24 dB,
  trials recorded, failing candidates rejected/held exact); video
  quality honest null/unmeasured declared contract; kp26store parity
  over unique physical chunks (duplicate/missing/corrupt/parity-loss
  repair tests); exact gzip restore (original bytes + name, SHA-256
  checked before download/share); shrink-again provenance recorded.
- Licence/author/version audit across repo; 44/44 tests (incl. Node
  tests of app verify/restore).

## App v1.1.0 compatibility pass (2026-12-24, same version)
- Responsive any-device/screen: small phone/tablet/desktop/landscape
  breakpoints, safe-area insets, no horizontal overflow (diagnostics
  wrap), 44px touch targets, auto-fit grid, scrollable detail sheet,
  progress bar no longer overlaps content, reduced-motion + contrast.
- Android: resizeable/large-screen/foldable config, supports-screens,
  safer WebView settings, openable file picker. minSdk 26 kept.
- PWA: orientation any, maskable icon, theme/background, categories.
- Device-test numbers recorded in README + RESULTS (×23.47 library).
- versionName stays 1.1.0; versionCode 12 so it installs over v1.1.0 (P0 pass: versionCode 13).

## App v1.1.0 (2026-12-24)
- Exact/Smart/Max shrink levels, image multi-quality trials, video bitrate tiers.
- Library intelligence: total saved, biggest win, sort, multi-select bulk download/remove, duplicate SHA-256 detection.
- Shrink-again, native share, copy SHA, verify-all vault health, diagnostics, onboarding hint, cancel.
- Fixed unwired mode buttons + missing progress element. Zero dependency.

# Changelog

## Review fixes + wiki + hosted app — 2026-12-24
- Hard constraints are hard (selection refuses, never relaxes).
- Hostile limits enforced at unpack boundary, not only in verifier.
- Store accounting physical (compressed bytes incl. parity) +
  logical dedup ratio named honestly.
- Snapshot manifest hash validated on every load.
- Parity chunk lengths stored; repair is O(1) lookup.
- Docs synchronised (README/NOTICE/vision); wiki pages in docs/wiki/;
  hosted Shrink OS copy in docs/ for GitHub Pages. 38 tests.

## KP26 Shrink OS app v1 — 2026-12-24
- Installable PWA (`app/`): on-device library (IndexedDB), add/drop
  photos/videos/audio/files, sealed .kp26 packing in browser (image
  WebP shrink, other media exact), browse/search/filter/preview,
  contract detail view, open Python-made .kp26 with seal check.
- Cross-compatibility tested both ways: JS-packed container verified
  by kp26verify.py; Python-packed container opened in JS, seal OK.
- CLI smoke test added (35 tests); fixed --hardware/--max-seconds wiring.

## 0.5.0-intelligent + kp26store 0.6.0 — 2026-12-24
- Pareto frontier recorded; hard constraints --max-seconds/--min-quality;
  hardware profiles; content features; benchmark history database.
- kp26store: content-defined chunking, content-addressed dedup store,
  incremental snapshots, partial reconstruction, XOR parity repair,
  health checks, preservation digital twin, lifecycle inspect.
- Adaptive-vs-fixed experiment on held-out assets (adaptive 3/3).
- 34 tests. Results: docs/RESULTS_2026-12-24.md.

## 0.4.0-trust — 2026-12-24
- Independent verifier `kp26verify.py` (no shared code with packer).
- Ed25519 signing (`keygen`/`sign`, OpenSSL), authenticity vs integrity.
- Hostile-archive defence: traversal, symlinks, duplicates, entry/size/
  ratio limits, recipe resource caps.
- Formal container spec + preservation contracts (Levels 1-4, R0-R4).
- Pareto frontier, content features, benchmark history database.
- 30 tests.

## 0.3.0-universal — 2026-12-24
- Segment-level quality gates (video/image/audio), A/V drift and
  resolution checks, VFR measurement fix.
- Container v2: canonical manifest, integrity.json, Merkle root,
  verify command, corruption refusal, v1 backward compatibility.
- Universal content sniffing, content analysis, Pareto profiles
  (smallest/quality/fast/balanced), decision explanations.
- Universal file strategies (zstd/xz/lzma/bz2/gzip/brotli/raw),
  never-grow stored-raw candidate.
- Regenerative mode: deterministic recipe generators, hash-gated.
- 23 tests; benchmark corpus v1 (14 assets, dev/held-out).

## 0.2.0-phase1 — 2026-12-24
- Measurement & verification foundation.

## 0.1.0 — 2026-12-24
- First kp26shrink toolkit: pack/try/unpack/info, sealed .kp26
  containers, exact/small/tiny gates, bundles, atomic shrink test.

## App v0.7.0 (2026-12-24)
- Download wiring fix, .kp26 open-in-app, persistent storage.

### App v0.9.0 (2026-12-24)
- Native Android video transcoding (MediaCodec AVC, 720p max, ~35% bitrate capped 1.5 Mbps, audio passthrough, rotation preserved) via chunked bridge; retry at 18% if not smaller, else held exact declared. Fixes video held exact x1 in Shrink mode.
- Launcher icon/logo (vector, zero dependency), header logo mark, About section (author, ORCID, affiliations, licence, modes, downloads, .kp26 open).
- Zero external dependencies: no CDN/libs, everything on-device in APK, offline.

## App v1.0.0 (2026-12-24)
- ROOT CAUSE FIX: native bridge was anonymous class; WebView hides its @JavascriptInterface methods on some Android versions -> silent stored-raw. Now public static Bridge class.
- Diagnostics/self-test panel in About (bridge, methods, AVC encoder, storage, download).
- Shrink fallback reason recorded in decision + toast, never silent.
- Remux interleaves audio/video by timestamp; transcoder stall guard.
