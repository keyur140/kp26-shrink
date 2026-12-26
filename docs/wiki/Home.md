![KP26 Shrink: verifiable adaptive storage and reconstruction engine](https://raw.githubusercontent.com/keyur140/kp26-shrink/main/assets/banner.svg)

# KP26 Shrink

**Author:** KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X)<br>
**Affiliations:** 1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; 2) KP26 Research Lab, London, UK<br>
*Conducted independently; not an official Brunel University London project. KP26 Research Lab is the author's personal research name, not a registered company.*

**In one line.** KP26 Shrink makes a file smaller, seals it in a `.kp26` container, and writes into that container what it promises to give back: the same file, a smaller version of measured quality, or a recipe that makes the file again. Anyone can check the seal and the promise.

**What is new, and what is not.** The shrinking itself is done by well-known tools: zstd, xz, Brotli, WebP, Opus, HEVC, AV1. Sealed archives, chunk stores and repeatable builds exist too. KP26 Shrink does not invent any of them. It puts them under one written promise per file, measures whether the promise is kept, and refuses when it is not.

| What | Where |
|---|---|
| **Try it** | [The app, live](https://keyur140.github.io/kp26-shrink/). It runs in your browser, on your device. Nothing is uploaded |
| **Code** | [GitHub](https://github.com/keyur140/kp26-shrink). Release [v1.3.1](https://github.com/keyur140/kp26-shrink/releases/tag/v1.3.1), and on PyPI as [`kp26-shrink`](https://pypi.org/project/kp26-shrink/). Zenodo keeps the archived versions, DOI [10.5281/zenodo.25616747](https://doi.org/10.5281/zenodo.25616747) |
| **Versions** | The live app: 1.3.2. Release v1.3.1: app 1.3.1 and engine 0.5.5, without an Android app file. The newest Android app file is the one of [v1.2.1](https://github.com/keyur140/kp26-shrink/releases/tag/v1.2.1). The one of v1.1.0 does not have the safety fixes of 25 Dec 2026. See the [changelog](https://github.com/keyur140/kp26-shrink/blob/main/CHANGELOG.md) |
| **The registered plan** | OSF, DOI [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3), public since 24 Dec 2026. It is the plan for a test that has **not been run yet** ([record](https://github.com/keyur140/kp26-shrink/blob/main/OSF_REGISTRATION.md)) |
| **Licence** | Code: AGPL-3.0-only, or a commercial licence. Documents: CC BY-NC-ND 4.0, or a commercial licence ([notice](https://github.com/keyur140/kp26-shrink/blob/main/NOTICE.md)) |

## Where it stands

| When | What |
|---|---|
| ✅ 24 Dec 2026 | Release v1.1.0. The plan for the big test (benchmark v2) is registered on OSF |
| ✅ 25 Dec 2026 | A full check of the repository. Two safety faults and one wrong promise were found and fixed. Every page was checked against the code |
| ✅ 25 Dec 2026 | Release v1.2.1: the fixes, and an app that gives the original back from every `.kp26` that holds it, up to 2 GiB, in the browser and on Android |
| ✅ 26 Dec 2026 | App 1.3.2 on the website: settings of your own on the Advanced page, and sounds get smaller too. In the releases v1.3.0 and v1.3.1 both did not work ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), A20 to A22) |
| ⏳ Next | Build the benchmark v2 test files and its runner, freeze them, then run the registered test once |

**There are no confirmatory results yet.** Every number on these pages comes from small, exploratory tests. They show that the tool works on the files it was tried on. They do not show that it is better than other tools.

## Pages

| For | Pages |
|---|---|
| **Start here** | [FAQ](FAQ) · [Glossary](Glossary) |
| **How it works** | [Preservation contracts](Preservation-Contracts) · [Container format](Container-Format) · [The app](Shrink-OS-App) · [Security model](Security-Model) |
| **Evidence** | [Benchmarks and evidence](Benchmarks-and-Evidence) · [Roadmap](Roadmap) |
| **Check or repeat it** | [Check it yourself](Check-it-yourself) · [KP26 checklist: 10 of 20](KP26-checklist) · [How to reproduce](https://github.com/keyur140/kp26-shrink/blob/main/REPRODUCE.md) |
| **Open logs** | [Known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md) · [Decisions](https://github.com/keyur140/kp26-shrink/blob/main/DECISIONS.md) · [Deviations](https://github.com/keyur140/kp26-shrink/blob/main/DEVIATIONS.md) |
| **Use it** | [How to cite](https://github.com/keyur140/kp26-shrink/blob/main/CITATION.cff) · [Ask or report a mistake](https://github.com/keyur140/kp26-shrink/issues/new/choose) · [Report a security problem](https://github.com/keyur140/kp26-shrink/blob/main/SECURITY.md) |

## How it is made

KP26 Shrink follows the author's own [KP26 Method](https://github.com/keyur140/kp26-method): write the plan first, fingerprint every file, let code write the numbers, and report what failed as clearly as what worked. The [checklist page](KP26-checklist) shows which of its 20 points this project meets today, and which it does not.

Code and pages were developed with AI assistance (Claude / Muse) under the author's direction. Research ideas, design decisions and responsibility are the author's. AI tools are not authors.
