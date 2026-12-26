# Decisions

**KEYUR SHAILESHKUMAR PATEL**, KP26 Research Lab (independent) · ORCID https://orcid.org/0009-0008-5261-043X<br>
**Affiliations:** 1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; 2) KP26 Research Lab, London, UK<br>
*Conducted independently; not an official Brunel University London project.*

The code and the pages of this project are written with AI assistance. The judgment calls are the author's. This page lists the ones that are on record, where each is recorded, and the ones that are still open. Codes such as E2 point to [`ISSUES.md`](ISSUES.md).

## 24 December 2026: on record in the repository

These choices are visible in the files of that day. How each one was put to the author is not on record.

| # | Question | The author's choice | Where it is recorded |
|---|---|---|---|
| 1 | The licences | Code: AGPL-3.0-only, or a paid commercial licence. Documents: CC BY-NC-ND 4.0, or a paid commercial licence | [`NOTICE.md`](NOTICE.md), [`LICENSE-DOCS.md`](LICENSE-DOCS.md), [`COMMERCIAL.md`](COMMERCIAL.md) |
| 2 | Register the plan before the real test, or after? | Before. The plan was registered on OSF as a public preregistration, with the author's explicit go-ahead. What was measured until then is called exploratory | [`docs/OSF_REGISTRATION_PACK.md`](docs/OSF_REGISTRATION_PACK.md) |
| 3 | Open or closed? | The repository was made public, release v1.1.0 was published, and the author connected the repository to Zenodo | [`CHANGELOG.md`](CHANGELOG.md) |
| 4 | Which Android versions the app installs on | Android 8 and newer (`minSdk 26`), kept as it was | [`CHANGELOG.md`](CHANGELOG.md) |
| 5 | What to say about a video whose quality the app cannot measure | Say so in the container (`quality_measured: false`). Do not show a number | [`CHANGELOG.md`](CHANGELOG.md), A1 |

## 25 December 2026: the check of the whole repository

| # | Question | The author's choice |
|---|---|---|
| 6 | Change things at once, or report first? | Report first. The author's words: "Tell me first and we do it as per our standards". The check was read-only, and the report came before any change |
| 7 | How to bring the fixes in | The author said go without naming one of the options. So the recommended one was taken, and said so: two pull requests, the safety fixes first |
| 8 | Merge the safety fixes (pull request 1: app 1.1.1, engine 0.5.1)? | Yes. Merged on the author's word on 25 Dec 2026 |

### Choices inside pull request 2

These were made by the AI assistant while it wrote the second pull request, and were put to the author with it. The author's merge of that pull request was the yes to them.

| # | Question | Choice |
|---|---|---|
| 9 | Exact mode gave back a rewritten file for pictures, sound and video (E1). What should "exact" mean? | The file itself, byte for byte, for every kind of file. This is also what the registered plan says (H2: the SHA-256 of the restored file equals the original's). Engine 0.5.2 |
| 10 | The saved benchmark results of 24 Dec 2026, after the engine changed | Left as they are. The run on a second machine is saved as its own file ([`benchmark/RERUN_2026-12-25.json`](benchmark/RERUN_2026-12-25.json)) |
| 11 | The line "adaptive beats fixed on 3 of 3" (B2) | Corrected on the front page and in the wiki. The dated records of 24 Dec 2026 keep their text and get a dated note |
| 12 | The two PDF files of 24 Dec 2026, which are also on OSF | Kept byte for byte. Corrected PDFs are new files with the date in the name (P5) |
| 13 | Where the wiki is written | In [`docs/wiki/`](docs/wiki) in this repository. A workflow copies it to the GitHub wiki, so the wiki always equals a reviewed version |
| 14 | How to count the KP26 Method checklist | Strictly. A point that is met in part counts as "not yet". Result: 10 of 20 (P1) |
| 15 | Three faults in `small` and `tiny` mode that change published numbers (E2, E3, E4) | Not changed. Written down as open, and put to the author (below) |
| 16 | What the tool does when an outside program (zstd, xz, ffmpeg) is not installed (E14) | It stops and names the program. It does not go on without it: the registered plan asks for fixed sets of candidates, so the same file must be tried in the same ways on every machine |

## 25 December 2026: the fixes that followed

| # | Question | The author's choice |
|---|---|---|
| 17 | Merge the pages and the standard (pull request 2: engine 0.5.2)? | Yes. Merged on the author's word on 25 Dec 2026 |
| 18 | Five of the points that were open change what the tools do (O1 to O4 and O9, below). Fix them? | Yes. The author's words: "If you fixing mistakes and making it bulletproof then yes". Taken as a yes to fixes and hardening, and to nothing else. The plan registered on OSF is not touched. No code is frozen on OSF: the plan asks for a code freeze before the run, and that freeze has not been made, so these are changes before the freeze ([`DEVIATIONS.md`](DEVIATIONS.md)). Pull request 3: engine 0.5.3, app 1.1.2 |
| 19 | A new wish of the author: open any `.kp26` file in the app and get the original back (A3) | The options were put to the author, who chose "Build all of it": unpackers for zstd, xz, bzip2 and Brotli inside the app with no outside library, containers of several files, pairing a shrunk item with its Exact original, a check "is this the original?", plain buttons, and the signature check. It is its own pull request after the fixes, and it is not part of app 1.1.2 |
| 20 | Version numbers, and a release | The author's word: the app with the fixes is 1.1.2, and there is no release and no tag until the author says so |
| 33 | Merge the fixes (pull request 3: engine 0.5.3, app 1.1.2)? | Yes. Merged on the author's word on 25 Dec 2026 |

### Choices inside pull request 3

These were made by the AI assistant while it wrote the third pull request, and were put to the author with it. The author's merge of that pull request is the yes to them.

| # | Question | Choice |
|---|---|---|
| 21 | O1: sound channels, transparency and tags in `small` and `tiny` mode (E2) | Option a), as recommended. Every sound channel is kept and measured. A picture keeps its transparency, its turn and its colour profile. What a stored copy still does not carry is written into the container (`reductions`). Where an encoding cannot hold what a file has (an animation, more than 8 bits a channel, several sound tracks, subtitles, HDR), it is not tried, and the reason is recorded (E15, E16) |
| 22 | O2: what `exact_reconstruction: true` means (E3) | Option a), as recommended: only the file itself. A second field, `canonical_exact`, says "the same pixels or samples, in a new file". The format name stays `kp26shrink/2`: the new fields are additions, and a tool that does not know them never reads more into a container than the container says. The price: an older engine still unpacks a new container its own way ([specification](docs/CONTAINER_SPEC.md#compatibility)) |
| 23 | O3: plain compressors on pictures, sound and video (E4) | Option a), as recommended. Three rows of benchmark v1 now come out without loss and smaller. The saved results of 24 Dec 2026 stay as they are, and the run with engine 0.5.3 is a file of its own |
| 24 | O4: one file that shows two contents (S3) | Option a), as recommended: one layout, checked by the engine, the second checker and the app. It is stricter than a ZIP file has to be: a container with a compressed entry, a comment or an extra field is refused. It came in the same pull request as the other four points, not in one of its own, because the author asked for the five together |
| 25 | O9: the profile `balanced` (E13) | Option a), as recommended. One addition: a candidate that loses nothing is taken instead when it is no larger |
| 26 | The profiles `quality` and `fast`, which had faults of the same kind (E13, E20) | `quality` keeps the most: the file itself. `fast` takes the quickest candidate that makes the file smaller. Its choice depends on how quick a machine is, so it can differ from machine to machine. The default, `smallest`, does not depend on that |
| 27 | A shrink mode that ends without loss | It is never silent, because the registered plan counts a silent fallback as a defect. The container says `fallback_to_exact: true` when no lossy candidate passed. The decision text says which of two things happened: nothing lossy passed, or something lossy passed and a candidate that loses nothing was smaller |
| 28 | A file that is not what its name says, or that cannot be read as a picture, a sound or a video | It is kept as it is, with the reason in the container. Before, such a file stopped the tool (E19) |
| 29 | Brotli is not installed (E14) | The candidate is recorded as "not tried", with the reason. The outside programs stay an error (16). Brotli is a Python package, and until now the tool ran without it and said nothing. For the registered run it has to be installed. That check belongs to the runner of benchmark v2, which is not built |
| 30 | The saved benchmark results, once more (10) | Left as they are. The tool for a second run saves each run under a name with the date and the engine, and refuses to replace a saved run |
| 31 | Faults that were found on the way and are outside the five points (E15 to E20, A9 to A12) | Fixed in the same pull request, each with a test, and each listed in [`ISSUES.md`](ISSUES.md). They are faults that lose or mislabel something, not new features |
| 32 | What was found and not changed | Written down, as a limit or as open: the sound of a video is not measured (E21, O10), the "worst second" of a short end piece (B8, O7), what a browser records of a video (A13), and "Shrink again" without a question (A14) |

### Choices inside pull request 4 (app 1.2.0)

These are the AI assistant's choices for the wish in row 19. The author can change each of them.

| # | Question | Choice |
|---|---|---|
| 34 | "No outside library": what about the word list of Brotli? | All unpacking code is written here. The format needs 122,784 fixed bytes of words that every Brotli program shares. They cannot be made up, so they are taken from the Brotli library, as data, under its MIT licence ([`NOTICE.md`](NOTICE.md)) |
| 35 | What stands for "this is the original"? | Only the SHA-256 in the container. The checksums inside the packed formats are not used |
| 36 | "Shrink again" on an Exact item | It adds a smaller copy beside the original. That is safer than the question that was planned: nothing is lost by a wrong tap |
| 37 | The same file twice in the library | One original, and one smaller copy for each mode, may stand side by side. Before, a file whose shrunk copy was there could not be added in Exact mode |
| 38 | Opening by double click on a computer | Not built, because it could not be proved in a real browser (A16) |

### Release v1.2.1

| # | Question | Decision |
|---|---|---|
| 39 | Merge the app that opens every container (pull request 4: app 1.2.0)? | Yes. Merged on the author's word on 25 Dec 2026 |
| 40 | A second release? | The author's word: "let me know if all perfect we do release". Number v1.2.1, the number of the app. |
| 41 | With an Android app file? | Yes. The author's word: "All to the max even Android .apk". It is built on GitHub and signed there with the author's key, which is kept as a secret of the repository and which the AI assistant cannot read. The number became 1.2.1, because the app changed for it (A5, A17) |

## 26 December 2026: the repair of the Advanced page, of sounds and of videos

These choices were made by the AI assistant while it wrote the repair (app 1.3.2, engine 0.5.6). They were put to the author with pull request 13, and the author can change each of them.

| # | Question | Choice |
|---|---|---|
| 42 | Which settings does the Advanced page show? | Only those that change the file, each tried in a real browser. What a page in a browser cannot do is left out: a second encoding pass, AVIF and MP3 files, and tags or a colour profile in a new file |
| 43 | How good must an Advanced copy be? | As good as one of Max: 24 dB for a photo and 8 dB for a sound. A photo is compared with the picture that was asked for, at its new size and shape |
| 44 | A copy of a video that is not whole, or that has lost its sound (A24, A25, A27) | It is refused, and the file is kept exact with the reason. The price: a browser that hands over no sound makes only videos without a sound smaller |
| 45 | A video whose picture starts later than its sound (E22) | The copy shows the first picture from the start, so that both stay together, and the container says so. The gap could be written as an "edit list", but Android 10 and older do not read one. For the same reason the Python tool puts silence before a sound that starts later, in an MP4 |

### The repair goes live, and release v1.3.2

| # | Question | Decision |
|---|---|---|
| 46 | Merge the repair (pull request 13) when every check is green? | Yes. The author's word: "Go". Merged on 26 Dec 2026 |
| 47 | A release, and the upload to PyPI? | The author's word: "All perfect so so realese if required haa" and "All pypi and all max perfection okay if required". It is required, because the releases and the Android app still held the faults A20 to A25 and E22 |

## Open: waiting for the author

Each of these changes what the tools do or what the published numbers are. So none of them is done without the author's word. The recommendation is the AI assistant's.

| # | Question | Options | Recommended |
|---|---|---|---|
| O5 | The app's update list is not signed (S1) | a) Sign it with a key that only the author holds. b) Leave it, and compare with the repository by hand | a) later. It needs a key and a safe place for it |
| O7 | "Worst part" has three definitions (B8) | Fix one before benchmark v2 | One rule: the worst second, worked out from the error of that second. For sound it should also say what counts as a second at the end of a file, and what happens to a silent one |
| O8 | The logo says "K26" (P4) | "K26" or "KP26" | The author's taste |
| O10 | The sound of a video is encoded again and its quality is not measured (E21) | a) Measure it like a sound file, and let it count in the check. b) Leave it, declared in the container as it is now | a), before the code freeze, because it changes which candidates pass |

### Settled: O1 to O4 and O9

The author said yes to these five on 25 Dec 2026 (18). What was done is in rows 21 to 25.

Known problems and their status are in [`ISSUES.md`](ISSUES.md). Changes to the registered plan are in [`DEVIATIONS.md`](DEVIATIONS.md).
