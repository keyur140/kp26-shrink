# KP26 Method checklist: 10 of 20

*The [KP26 Method](https://github.com/keyur140/kp26-method) is the author's own way of working: research that anyone can check, not just trust. Its [checklist](https://github.com/keyur140/kp26-method/blob/main/CHECKLIST.md) has 20 points. A "yes" only counts with a pointer that anyone can open. A point that is met in part counts as "not yet". Checked on 25 December 2026.*

**Score: 10 yes, 10 not yet.** It was 7 at the check of 25 December 2026, before the checksum list and the three open logs were added. Most of the open points belong to the registered test, which is not built yet.

| Point | Where to see it, or what is missing |
|---|---|
| 🧊 **Freeze** | |
| ✅ 1. The plan was written before the real data | [The plan](https://github.com/keyur140/kp26-shrink/blob/main/docs/OSF_REGISTRATION_PACK.md), 24 Dec 2026. The test it describes (benchmark v2) has not been run |
| ❌ 2. A lock file holds the fingerprints of plan, settings and code, and is also recorded outside the repository | Not yet. There is a checksum list (point 10), but no lock that a run is tied to, and nothing recorded outside |
| ❌ 3. A `status` command says `MATCHES_FREEZE` or lists what changed | Not yet |
| ❌ 4. The real run refuses to start when the freeze is broken | Not yet. The runner for benchmark v2 does not exist |
| ✅ 5. The plan is registered in public with a date | OSF, [registration SBDA3](https://doi.org/10.17605/OSF.IO/SBDA3), 24 Dec 2026 |
| 🎲 **Seeds** | |
| ❌ 6. One master seed, in the settings and in the registration | Not yet. The number 26 is typed into [`benchmark.py`](https://github.com/keyur140/kp26-shrink/blob/main/benchmark.py) in four places |
| ❌ 7. Every other seed comes from it by a written rule | Not yet |
| ❌ 8. Practice data has its own seed, and a check proves there is no overlap | Not yet. "Held-out" in benchmark v1 is every third file, with no check |
| ❌ 9. Runs save the seeds they used | Not yet. [`history.jsonl`](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/history.jsonl) keeps the time, the version and the system, not the seeds |
| 🔏 **Fingerprints** | |
| ✅ 10. Every file is in one checksum list | [SHA256SUMS.txt](https://github.com/keyur140/kp26-shrink/blob/main/SHA256SUMS.txt) |
| ✅ 11. An automatic check fails when a checksum is wrong | The job "fingerprints and numbers" in [tests](https://github.com/keyur140/kp26-shrink/actions/workflows/tests.yml), on every change |
| ❌ 12. Every run writes a manifest (settings, seeds, versions, machine) | In part, so not counted. The [second-machine run](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/RERUN_2026-12-25.json) records versions and machine. The saved benchmark run records no seeds and no codec versions |
| ✅ 13. Every release is archived with its own DOI | Zenodo, [record 25616748](https://doi.org/10.5281/zenodo.25616748) for v1.1.0. [All versions](https://doi.org/10.5281/zenodo.25616747) |
| 🧮 **Code writes the numbers** | |
| ❌ 14. Every number in a report comes from code | In part, so not counted. Code writes the [benchmark table](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/RESULTS.md). The numbers on the front page and in this wiki are typed by hand |
| ❌ 15. Every number is traced back to a saved result | In part, so not counted. The [number checker](https://github.com/keyur140/kp26-shrink/blob/main/tools/check_numbers.py) compares every ratio, quality value, byte count and test count on the front page, the wiki and the banner with the saved results, on every change. But the numbers of the phone test and of the real video exist only as written records, with no result file to trace to |
| 🧪 **Proof first** | |
| ✅ 16. A test with a known answer passes before real results count | Exact copies must come back byte for byte: [the tests](https://github.com/keyur140/kp26-shrink/blob/main/tests/test_kp26shrink.py). Since engine 0.5.2 every exact candidate is also unpacked and compared while packing |
| ✅ 17. A test without any effect finds nothing | Random bytes and noise stay at ×1.0 and are stored as they are: [benchmark table](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/RESULTS.md), and a test on every change |
| ✅ 18. Automatic tests run on every change | [tests](https://github.com/keyur140/kp26-shrink/actions/workflows/tests.yml): 235 tests, on five versions of Python, and one that taps through the app in a real browser |
| 📢 **Report everything** | |
| ✅ 19. Decisions, deviations and issues are public | [Decisions](https://github.com/keyur140/kp26-shrink/blob/main/DECISIONS.md), [deviations](https://github.com/keyur140/kp26-shrink/blob/main/DEVIATIONS.md), [issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md) |
| ✅ 20. Failed results are reported as clearly as good ones | Every failed candidate is in [RESULTS.json](https://github.com/keyur140/kp26-shrink/blob/main/benchmark/RESULTS.json). The claim that did not hold has its own section on the [evidence page](Benchmarks-and-Evidence#adaptive-beats-fixed-a-claim-that-did-not-hold) |

## What would raise the score

Points 2 to 4, 6 to 9 and 12 all come with the runner for benchmark v2: a lock file with its root recorded on OSF, a `status` command, a run that refuses to start on a broken freeze, one master seed with a written rule, and a manifest for every run. Points 14 and 15 need the front page and the wiki tables to be written by code from the result files.

The filled-in list is kept by hand. A check that scores a project automatically is planned in the method and not built yet.
