# Contributing to KP26 Shrink

**Author:** KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID https://orcid.org/0009-0008-5261-043X
**Affiliations:** 1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; 2) KP26 Research Lab, London, UK
*Conducted independently; not an official Brunel University London project.*

Thank you for helping. This is a research prototype by one author, with a plan that is registered on OSF (DOI [10.17605/OSF.IO/SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3)). The most useful help right now is a check from outside.

## Welcome now

- **Reproduction reports.** Did you run the tests, the checks or the benchmark? Tell us what you got, also when it did not match ([form](https://github.com/keyur140/kp26-shrink/issues/new?template=reproduction.yml)). Nobody outside the lab has done this yet.
- **Mistakes.** A bug, a container that should have been refused, a wrong number or a wrong sentence on a page ([form](https://github.com/keyur140/kp26-shrink/issues/new?template=mistake.yml)).
- **Questions** ([form](https://github.com/keyur140/kp26-shrink/issues/new?template=question.yml)). The [FAQ](https://github.com/keyur140/kp26-shrink/wiki/FAQ) may already have the answer.
- **Security problems:** not in public, please. See [`SECURITY.md`](SECURITY.md).

## Rules of this repository

1. **A number on a page must come from somewhere.** The front page, the wiki and the banner may only show numbers that are in a saved result file, in the settings of the code, or in a written record that is named. `tools/check_numbers.py` checks this.
2. **Dated records are not rewritten.** Files with a date in their name or title (`docs/RESULTS_2026-12-24.md`, the PDFs, the saved benchmark results in `benchmark/`) keep their text. A correction is a note with its own date, or a new file.
3. **The app is edited in `app/` only.** `tools/build_app.py` makes the copies for the website (`docs/`) and for Android, and writes the list of file hashes. Never edit the copies.
4. **The wiki is edited in `docs/wiki/` only.** A workflow copies it to the GitHub wiki after a merge.
5. **A fix comes with a test that fails without it.**
6. **Known problems are written down.** A problem that is not fixed gets a row in [`ISSUES.md`](ISSUES.md). Rows are never deleted.
7. **The registered plan is not changed quietly.** Anything that touches a hypothesis, a quality limit, a baseline or the analysis goes into [`DEVIATIONS.md`](DEVIATIONS.md).

## How

1. Fork the repository, make a branch and change what you need.
2. Run the checks. You need Python 3.10 or newer, `ffmpeg`, `zstd`, `xz`, and Node.js for the tests of the app.

   ```bash
   pip install -r requirements.txt
   python3 tools/build_app.py                 # only if you changed something in app/
   python3 -m unittest discover -s tests      # every test must pass
   python3 tools/check_numbers.py             # every number on the pages must be traced
   python3 tools/sums.py                      # writes the new SHA256SUMS.txt, as the last step
   ```

3. Open a pull request and fill in the form. GitHub repeats these checks by itself, on five versions of Python.

## Licence of what you send

The code has two licences: AGPL-3.0-only, or a paid commercial licence. So code can only be taken in if you agree in writing that the author may release it under both (see [`COMMERCIAL.md`](COMMERCIAL.md)). The pull request form has a box for this. The documents are CC BY-NC-ND 4.0 ([`LICENSE-DOCS.md`](LICENSE-DOCS.md)); the same goes for text you send. Please also follow the [code of conduct](CODE_OF_CONDUCT.md).
