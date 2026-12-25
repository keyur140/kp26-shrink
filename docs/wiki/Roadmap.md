# Roadmap

*KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X)*

This page lists what exists, what comes next, and what is only an idea. Nothing here is a promise of a date.

## Built

| Step | What it added |
|---|---|
| Engine 0.1 to 0.3 | Pack, try, unpack and info. Sealed containers. The quality limits, also for the worst part. Recognising a file by its content. Profiles (smallest, quality, fast, balanced). Recipes. The rule that a payload never grows |
| Engine 0.4 "trust" | The second, independent checker. Signing. Refusing hostile containers. The written container specification and the contract levels |
| Engine 0.5 "intelligent" | Hard limits on time and quality, limits by kind of machine, the list of best trade-offs in every manifest, and a history of benchmark runs |
| Store 0.6 and 0.7 | `kp26store.py`: cutting files into chunks by content, storing each chunk once, snapshots, getting one file back, repair of one lost chunk per group, a health check |
| App 1.1.0 | KP26 Shrink OS in the browser and as an Android app. Release v1.1.0 on 24 Dec 2026 |
| 25 Dec 2026 | Safety fixes (app 1.1.1, engine 0.5.1), the update system where the person decides, Exact mode made truly exact (engine 0.5.2), every page checked against the code |
| 25 Dec 2026 | Five open points fixed (engine 0.5.3, app 1.1.2): one layout for a container, every sound channel and transparency kept, one meaning of "exact", plain compressors tried on every file, and profiles that do what their names say |

## Next in the app

The author asked for this on 25 Dec 2026 ([decisions](https://github.com/keyur140/kp26-shrink/blob/main/DECISIONS.md), 19). It is in work, and it is not in app 1.1.2.

- Open any `.kp26` file in the app and get its file back: unpackers for zstd, xz, bzip2 and Brotli inside the app, with no outside library.
- Open a container of several files.
- Pair a smaller copy with its Exact original, and a check "is this the original?".
- Check signatures in the app.
- Say in plain words that Smart and Max keep no original, and ask before "Shrink again" replaces an Exact item ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md), A14).

## Next: what the registered test needs

The plan for benchmark v2 is registered, and it asks for these before the test may run. None is built yet.

1. **The test files.** Six families: real media, scientific data, structured data, software, recipe-made files, and difficult cases. Every file with its name, size, SHA-256, source and licence in one list.
2. **A sealed held-out part**, never used for tuning.
3. **A code freeze**: one commit, with the fingerprints of the engine, the checker, the store and the app, recorded before the run.
4. **One master seed**, with every other random number derived from it and saved.
5. **A record of the machine**: system, processor, memory, and the versions of Python, ffmpeg and the codecs.

The KP26 Method adds one more: the run must refuse to start when the freeze is broken ([checklist](KP26-checklist), point 4).

Open points in the engine that should be settled before that run, because they change its numbers ([known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md)):

- One definition of "worst part" for every kind of file (B8).
- Measure the sound of a video, or leave it as it is: declared in the container and not measured (E21).

Settled on 25 Dec 2026 with engine 0.5.3: plain compressors are tried on pictures, sound and video too (E4), and `small` and `tiny` mode keep every sound channel and transparency and say what "exact" means (E2, E3).

## After that

- **Someone outside the lab repeats a test.** This matters more than any new feature.
- **A new release**, so that the Android app and the archived copy get the fixes of 25 Dec 2026.
- A signed update list for the app (S1), and an outside review of the security (S9).

## Ideas, not plans

These are named in the repository's own roadmap pages. None is started, and none is promised.

- Recipes for the lesson packs of the lab's Vidya project.
- Predicting the best strategy from earlier runs. The checks would still decide.
- For a version 1.0: a stable specification, a second independent program that reads and writes the format, a benchmark programme run by others, and rules for how the format may change.

## What is not planned

- A claim to shrink everything. Random data cannot be shrunk.
- Running code that arrives inside a container.
- Any need for an account, a server or a cloud.

The longer text: [docs/PROJECT_VISION_AND_ROADMAP.md](https://github.com/keyur140/kp26-shrink/blob/main/docs/PROJECT_VISION_AND_ROADMAP.md) and [docs/PRESERVATION_CONTRACTS.md](https://github.com/keyur140/kp26-shrink/blob/main/docs/PRESERVATION_CONTRACTS.md).
