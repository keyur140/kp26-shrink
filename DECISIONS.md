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

## Open: waiting for the author

Each of these changes what the tools do or what the published numbers are. So none of them is done without the author's word. The recommendation is the AI assistant's.

| # | Question | Options | Recommended |
|---|---|---|---|
| O1 | In `small` and `tiny` mode, sound loses its second channel and pictures lose transparency and tags (E2) | a) Keep channels and transparency, and measure the quality on all of them. b) Keep today's behaviour and write the reduction into the container | a), and write into the container whatever is still dropped. Stereo files then come out larger than in the saved results |
| O2 | `exact_reconstruction: true` is written for a rewritten file in `small` and `tiny` mode (E3) | a) Use `true` only when the file's own bytes come back, and add a second field for "same pixels or samples". b) Keep the field and explain it in the specification only | a). It changes the container format a little, so it belongs with the next format step |
| O3 | Plain compressors are not tried on pictures, sound and video in `small` and `tiny` mode (E4) | a) Try them too. b) Leave it | a). They give back the same file, so they pass every contract. Packing takes a little longer |
| O4 | One file can show two different containers to the app and to the Python tools (S3) | a) A stricter rule for the layout of a container, checked by the engine, the second checker and the app. b) Leave it as a known limit | a), as its own pull request with a new app version |
| O5 | The app's update list is not signed (S1) | a) Sign it with a key that only the author holds. b) Leave it, and compare with the repository by hand | a) later. It needs a key and a safe place for it |
| O6 | A new release, so that the Android app and the archived copy get the fixes (A4, P2) | The author makes it. Open with it: the number of the release, and whether the app should need Android 10 (A5) | After pull request 2 |
| O7 | "Worst part" has three definitions (B8) | Fix one before benchmark v2 | One rule: the worst second, worked out from the error of that second |
| O8 | The logo says "K26" (P4) | "K26" or "KP26" | The author's taste |
| O9 | The profile `balanced` picks the same as `quality`: the smallest lossless way (E13) | a) Compare the lossy ways with each other only, and keep the smallest within 3 dB of the best of them. b) Remove the profile. c) Leave it, and say what it does | a). It is what the name promises. It changes what `--profile balanced` returns, so it needs a new engine number and a note in the changelog |

Known problems and their status are in [`ISSUES.md`](ISSUES.md). Changes to the registered plan are in [`DEVIATIONS.md`](DEVIATIONS.md).
