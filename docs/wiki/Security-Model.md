# Security model: what is protected, and what is not

*KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X)*

## Three different questions

| Question | What answers it | What it does not answer |
|---|---|---|
| **Is this container unchanged?** | The seal: SHA-256 of every entry and a Merkle root ([container format](Container-Format)) | Who made it |
| **Who made it?** | An Ed25519 signature, checked with the maker's public key | Whether the maker told the truth |
| **Is what it says true?** | The tools check the promises again when they rebuild a file | Anything the tool cannot measure again |

A hash check alone never tells you who made a file. Anyone can seal anything.

## A container is data from a stranger

A `.kp26` file can come from anyone. So every tool treats what is inside as untrusted, also when the seal is perfect:

- **Layout.** A container has one fixed layout. A file that departs from it is refused before anything in it is believed ([container format](Container-Format#one-layout)).
- **Names.** A name inside a container must be one plain file name. It can never choose a folder. With no output name from you, the Python tool writes `<name>_back.<type>` into the current folder.
- **Sizes.** Unpacking stops as soon as the output is bigger than the manifest declared, and at 4 GiB in the Python tool or 2 GiB in the app whatever the manifest says. A few kilobytes cannot fill a disk.
- **Promises.** If the manifest promises an exact copy and the rebuilt file has another SHA-256, nothing is written. The same holds for the promise "the same pixels or samples". A manifest whose promises contradict each other is refused.
- **Decoders.** A payload goes only to the decoder its type names. A payload cannot pick another one by its content.
- **Recipes.** A recipe is data for one of five built-in generators, with size limits. It is never code that gets run.
- **Text.** The app never puts text from a container, a file name or its own library into the page as HTML. It is added as plain text. The page allows no inline script and no inline style, and it may talk to its own address only.

## Found and fixed on 25 Dec 2026

A read-only check of the whole repository found these faults. The first three need a `.kp26` file made by someone hostile. Each was reproduced before it was fixed, and each fix has a test that fails without it.

| Where | The fault | Fixed in |
|---|---|---|
| App | Text from a manifest could become part of the page | App 1.1.1 |
| Python tool | A name inside a container could choose where the unpacked file was written | Engine 0.5.1 |
| App and Python tools | One file could show two different contents, each with a correct seal: one to the app, another to the Python tools | App 1.1.2, engine 0.5.3 |
| Python tool | `sign` put a signature on a container whose seal was already broken | Engine 0.5.3 |

The live app has the fixes. **The Android app of release v1.1.0 and the Python files of v1.1.0 do not.** Until there is a new release, use those only with `.kp26` files you made yourself, or take the Python files from `main`. Details are in the [changelog](https://github.com/keyur140/kp26-shrink/blob/main/CHANGELOG.md).

## Not protected today

These are stated so nobody assumes otherwise. Each one is in the [known issues](https://github.com/keyur140/kp26-shrink/blob/main/ISSUES.md).

- **The app's update list is not signed.** It catches a damaged or half-finished upload. It does not stop someone who controls the website itself.
- **Framing.** GitHub Pages cannot send the header that stops another site from showing the app inside a frame.
- **Signatures** have no key replacement, no withdrawal and no time stamp, and the app does not check them.
- **The old Android signing password** was in the source until 24 Dec 2026 and is still in the public history. The author has to change it before the next Android release.
- **No outside review.** Nobody outside the lab has reviewed the security of this code.

## The app and your data

The app works on your device. It sends no file, no name and no statistics anywhere. The only thing it fetches is its own files, from the website it came from, and the list that says whether a newer version exists. Your library is in the browser's storage on your device. A browser may clear that storage when space is short, so keep exports of what matters ([the app](Shrink-OS-App)).

## Report a problem

Please do not open a public issue for a security problem. The steps are in [SECURITY.md](https://github.com/keyur140/kp26-shrink/blob/main/SECURITY.md).
