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

## Still to be done before the run, as the plan says

- The corpus for benchmark v2 (six families), with a manifest of every file and its SHA-256.
- A held-out set that is sealed before any confirmatory run.
- The code freeze: a commit and its SHA-256 list, recorded in the registration.
- The record of the environment, and one master seed.
- The open engine points that change numbers ([`DECISIONS.md`](DECISIONS.md), O1 to O3, O7 and O9) should be settled before the freeze. After it they would be deviations.
