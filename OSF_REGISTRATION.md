<!--
KP26 Shrink — KP26 Research Lab
Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent)
ORCID: https://orcid.org/0009-0008-5261-043X
Affiliations: 1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK;
              2) KP26 Research Lab, London, UK
Note: Conducted independently; not an official Brunel University London project.
-->
# OSF registration

The plan for the confirmatory test of KP26 Shrink (benchmark v2) was registered on OSF on 24 December 2026, before that test was built or run. **The test has not been run.** Everything measured so far is exploratory.

| | |
|---|---|
| Registration | https://osf.io/sbda3/ |
| DOI | [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3) |
| Kind | OSF Preregistration (Study Plan), public from the start |
| Submitted and approved | 24 December 2026 |
| Author | KEYUR SHAILESHKUMAR PATEL (ORCID 0009-0008-5261-043X) |
| The text of the plan in this repository | [`docs/OSF_REGISTRATION_PACK.md`](docs/OSF_REGISTRATION_PACK.md) |
| Files put on OSF with it | `OSF_Registration_KP26_Shrink.pdf` and `KP26_Shrink_Report_2026-12-24.pdf` |

**Where these values come from.** This page was written on 25 December 2026 from the records in this repository. The AI assistant that wrote it could not open OSF: its requests were refused. So nothing here was compared with OSF itself. **OSF is the authority.** If this page and OSF differ, OSF is right, and this page has to be corrected.

## The two files, as they are in this repository

| File | SHA-256 |
|---|---|
| [`docs/OSF_Registration_KP26_Shrink.pdf`](docs/OSF_Registration_KP26_Shrink.pdf) | `eb384efcd6980deeb134631ffdf02eeb39bf9d4c72cf35971fad27615003f9e7` |
| [`docs/KP26_Shrink_Report_2026-12-24.pdf`](docs/KP26_Shrink_Report_2026-12-24.pdf) | `49e7c5e35c428a3c8d3578455eea5ef4c11f81bc3697dee3eb9ab7aa96981802` |

To check them against OSF: download each file from OSF and run `sha256sum` on it. These two files are never changed here, and a test holds them to these values. Parts of them are out of date. Corrected copies of 25 December 2026 sit next to them under new names: [`docs/KP26_Shrink_Report_2026-12-25.pdf`](docs/KP26_Shrink_Report_2026-12-25.pdf) and [`docs/OSF_Registration_KP26_Shrink_2026-12-25.pdf`](docs/OSF_Registration_KP26_Shrink_2026-12-25.pdf). In the copy of the registration pack the plan itself is word for word the same: only the status is brought up to date, and notes of 25 December 2026 are added and marked. The corrected copies are not on OSF unless the author uploads them ([`ISSUES.md`](ISSUES.md), P5).

## What the plan tests

| | The claim | In short |
|---|---|---|
| **H1** | On held-out files, adaptive selection stores fewer bytes in total than the best fixed baseline, with every chosen candidate passing its gate | Is choosing per file better than one fixed method? |
| **H2** | 100% of the held-out files in Exact mode come back with the SHA-256 of the original | Exact means the same file |
| **H3** | At least 95% of the perceptual candidates meet the average limit and the limit for the worst part. Failures are refused | Do the quality limits hold? |
| **H4** | 100% of the held-out recipe files are made again with the same SHA-256 | Do recipes work? |
| **H5** | One lost chunk in a parity group is rebuilt in 100% of the trials | Does repair work? |
| **RQ6** | Data that cannot be shrunk never grows beyond the declared overhead, and is reported as stored as it is | Honest floors |

The baselines get the same files, the same quality limits and the same time. The run is reported also when the hypotheses fail.

## What the plan asks for before the run, and where it stands

| The plan asks for | Status on 25 December 2026 |
|---|---|
| A corpus of six families of files (real media, scientific data, structured data, software, recipe files, difficult cases), with a manifest of every file and its SHA-256 | Not built |
| A held-out set, sealed by its SHA-256 values before any confirmatory run | Not built |
| A code freeze: one commit and its list of SHA-256 values, recorded in the registration | Not done. A list for the whole repository exists now ([`SHA256SUMS.txt`](SHA256SUMS.txt)), but no freeze has been declared |
| A record of the environment: system, processor, memory, the versions of Python, ffmpeg and the codecs | Not done for the saved run. Done for the run on a second machine ([`benchmark/RERUN_2026-12-25.json`](benchmark/RERUN_2026-12-25.json)) |
| One master seed, with every other random choice derived from it and recorded | Not done ([`ISSUES.md`](ISSUES.md), B7) |
| Quality limits, time budgets and baselines frozen | The limits are in the code. Nothing is frozen yet |

Changes to the plan, and changes to the code since the registration, are in [`DEVIATIONS.md`](DEVIATIONS.md). There is no deviation so far.

## How to cite the registration

PATEL, K. S. (2026). *KP26 Shrink* [Preregistration, registered 24 December 2026]. OSF. https://doi.org/10.17605/OSF.IO/SBDA3

The registration pack proposes the full title "KP26 Shrink: Verifiable Adaptive Preservation — Does Multi-Strategy Selection Under Explicit Preservation Contracts Beat Fixed Baselines?". Please take the exact title from the OSF page.

To cite the code, see [`CITATION.cff`](CITATION.cff).
