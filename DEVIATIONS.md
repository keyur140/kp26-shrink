# Deviations from the registered plan

**KEYUR SHAILESHKUMAR PATEL**, KP26 Research Lab (independent) · ORCID https://orcid.org/0009-0008-5261-043X<br>
**Affiliations:** 1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; 2) KP26 Research Lab, London, UK<br>
*Conducted independently; not an official Brunel University London project.*

The plan for the confirmatory test (benchmark v2) was registered on OSF on 24 December 2026: DOI [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3). The plan says: every deviation is logged with its date, its reason, and whether it happened before or after the affected results were seen. A deviation that is not logged turns the result into an exploratory one.

## Deviations

**None so far.** The registered test has not been built and not been run. No confirmatory data exist. So nothing could deviate yet.

When there is one, it gets a row here, and the author adds it to the registration on OSF.

| # | Date | Change | Reason | Effect | Before the affected results were seen? |
|---|---|---|---|---|---|
| | | *no rows yet* | | | |

## Changes after registration and before the code freeze

The plan asks for a code freeze before the run: one commit and one list of SHA-256 values, recorded in the registration. That freeze has not been made. Until then the code may change, and such changes are not deviations. They are listed here all the same, so that the whole history is in one place.

| # | Date | Change | Why | Touches which registered point |
|---|---|---|---|---|
| N1 | 2026-12-25 | Safety fixes: app 1.1.1, engine 0.5.1 ([`CHANGELOG.md`](CHANGELOG.md)) | A check of the whole repository found faults that a hostile container could use | None. No hypothesis, floor or baseline changed |
| N2 | 2026-12-25 | Exact mode stores the file's own bytes for every kind of file (engine 0.5.2, [`ISSUES.md`](ISSUES.md) E1) | Before, a picture, a sound or a video came back as a rewritten file with another SHA-256 | It brings the engine in line with H2, which asks for the SHA-256 of the restored file to equal the original's. The older engine would have failed H2 on media files |
| N3 | 2026-12-25 | Correction of a background sentence. The registration pack says: "adaptive won 3/3 held-out synthetic assets (42,045 B vs 368,572 B vs zstd+raw baseline)". That comparison was not like-for-like ([`ISSUES.md`](ISSUES.md) B2) | For two of the three files the baseline was the unchanged file, and the tool's result was not the same file | None. The sentence is background, not a hypothesis. The registered text is kept as it is, with a dated note in [`docs/OSF_REGISTRATION_PACK.md`](docs/OSF_REGISTRATION_PACK.md). H1 already asks for baselines under equivalent contracts |
| N4 | 2026-12-25 | In `small` and `tiny` mode the plain compressors and "store as it is" are candidates for pictures, sound and video too (engine 0.5.3, [`ISSUES.md`](ISSUES.md) E4) | A lossy copy was stored where a plain compressor gives a smaller file that loses nothing | H1, and the line "fixed candidate sets". On the perceptual arm the adaptive side can now also choose a plain compressor, which always gives back the file itself. The baselines of the plan are unchanged. The sets have to be fixed at the code freeze, which has not been made |
| N5 | 2026-12-25 | `exact_reconstruction` is true only when the file itself comes back. New fields say the rest: `canonical_exact`, `canonical_form`, `reductions`, `fallback_to_exact` (engine 0.5.3, app 1.1.2, E3) | A rewritten picture or sound was called exact, and a shrink mode that ended without loss did not say so | H2 reads this field, and it now means what H2 asks for. The line "Any silent fallback to exact in shrink mode counts as a defect": a fallback is now written into the container, so it can be counted. The line "Resolution/frame-rate reductions declared in manifest": they are declared in `reductions` |
| N6 | 2026-12-25 | The checks of `small` and `tiny` mode look at more: every sound channel (the worst second of the worst channel), the transparency of a picture, and the picture as it is shown. Whether a file is a sound or a video is decided by what it holds. A candidate that cannot hold what a file has is recorded as "not tried", with the reason (engine 0.5.3, E2, E15, E16) | Content was lost that no number showed: a channel, transparency, the turn of a photo, the picture of a film, all frames of an animation but the first | H3. The floors are unchanged (30 and 24 dB, 24 and 18 dB). What is measured against them is wider, so a candidate can fail now that passed before. A candidate that was not tried has no quality number. For H3 it should be reported as a count of its own, not as a failure: the plan does not say this, and the runner is not built |
| N7 | 2026-12-25 | Sizes of single candidates: a FLAC candidate is 8,192 bytes of padding smaller (E18). Of two candidates of the same size, the one that keeps more of the original now wins. Every candidate records the time it took (E20) | The padding made a lossless candidate larger than the file itself. The tie was decided by the order of a list. A time was measured for some candidates only | The metric "physical bytes stored", for files where FLAC wins. The time budget per asset now holds for every candidate. No hypothesis changed |
| N8 | 2026-12-25 | A container has one layout, checked by the engine, the second checker and the app (engine 0.5.3, app 1.1.2, S3) | One file could show one content in the app and another in the Python tools | None. It adds to the hostile-archive tests that the plan asks of the app's verification. A container with an entry of 2 GiB or more from an older engine is refused now |
| N9 | 2026-12-25 | The profiles `balanced`, `quality` and `fast` choose by new rules (engine 0.5.3, E13, E20) | `balanced` and `quality` chose the same, and `fast` kept files as they are | None. The plan does not name the profiles. The default, `smallest`, keeps its rule: the smallest candidate that passes |
| N10 | 2026-12-26 | The app makes sounds smaller too, and takes settings of the person's own. Two new optional fields: `advanced_settings` and `original_modified_at` (app 1.3.2, [`ISSUES.md`](ISSUES.md) A20 to A22) | Both were in app 1.3.0 and did not work | None. The plan tests the Python engine, and its rules did not change |
| N11 | 2026-12-26 | Opus and MP3 get at most 45 % (`small`) or 32 % (`tiny`) of the bitrate of the original sound (engine 0.5.5). Written down here later on the same day, with engine 0.5.6, which also puts the bitrate into the name of the candidate | For a sound of few bits, a copy at 48 or 64 kbit/s is not smaller | "Fixed candidate sets": the ways stay the same, and the bitrate of two of them follows from the file by this fixed rule. No hypothesis, floor or baseline changed |
| N12 | 2026-12-26 | The drift between picture and sound of a video is measured by when each of them starts and ends, for Matroska files too (engine 0.5.6, [`ISSUES.md`](ISSUES.md) E22) | Engines 0.5.4 and 0.5.5 could move the two apart, and the check, which compared lengths, did not see it | The metric "A/V drift": it now sees such a shift. Its limit stays 150 ms. No hypothesis, floor or baseline changed |

## Still to be done before the run, as the plan says

- The corpus for benchmark v2 (six families), with a manifest of every file and its SHA-256.
- A held-out set that is sealed before any confirmatory run.
- The code freeze: a commit and its SHA-256 list, recorded in the registration.
- The record of the environment, and one master seed.
- The open points that change numbers ([`DECISIONS.md`](DECISIONS.md), O7 and O10) should be settled before the freeze. After it they would be deviations. O1 to O3 and O9 were settled on 25 Dec 2026 (N4 to N9).
