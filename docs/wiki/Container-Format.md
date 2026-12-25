# The `.kp26` container

*KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab (independent) · ORCID [0009-0008-5261-043X](https://orcid.org/0009-0008-5261-043X)*

A `.kp26` file is an ordinary ZIP archive. Its entries are stored without ZIP compression, so the bytes inside are exactly the bytes that were sealed. You can look into one with any ZIP tool. Nothing in it is secret or hidden.

## What is inside

| Entry | Always there? | What it is |
|---|---|---|
| `manifest.json` | yes | The contract and the evidence: name, sizes, SHA-256 values, mode, strategy, measured quality, every candidate that was tried, and a sentence that explains the choice |
| `payload.<type>` | yes, for one file | The stored data. For several files in one container: `payloads/0.<type>`, `payloads/1.<type>`, and so on |
| `integrity.json` | yes, since version 2 | The SHA-256 of the manifest, the SHA-256 of every entry, and one Merkle root over all of them |
| `signature.json` | only if signed | An Ed25519 signature over the bytes of the manifest |

The format name in the manifest is `kp26shrink/2` for one file and `kp26shrink-bundle/2` for several. Containers of version 1 (a manifest and a payload, no `integrity.json`) still open. For such a container the app says that only the payload seal could be checked.

## Why the manifest can be sealed

The manifest is written as **canonical JSON**: keys in sorted order, no extra spaces, UTF-8. So the same content always gives the same bytes, and the same bytes give the same SHA-256. A tool that checks a container also checks that the manifest is in this form.

## The seal

`integrity.json` holds three things:

1. `manifest_sha256`: the SHA-256 of `manifest.json`.
2. `entry_hashes`: the SHA-256 of every entry, by name.
3. `merkle_root`: one value over all entries. Each entry gives a leaf, the SHA-256 of its name, a zero byte and its hash. Leaves are hashed in pairs up to one root. An odd leaf is paired with itself.

Change one byte of the manifest or of a payload, and at least one of the three no longer matches. Then the tools refuse the container. They do not try to repair it, and they do not open it "a little". The seal covers the entries and their names. It does not cover the ZIP wrapper around them, such as the dates a ZIP tool writes.

**A seal proves sameness, not origin.** It shows that the contents are the ones their maker wrote. It does not show who the maker was, and it does not show that what the manifest says is true. That is why the tools check the promises again when they rebuild a file ([security model](Security-Model)).

## Three programs check it

| Program | Notes |
|---|---|
| `kp26shrink.py verify` | The engine itself |
| `kp26verify.py` | A second checker that shares no code with the engine. It was written again from the specification, so one mistake cannot make both agree |
| The app | The same checks in the browser, when a container is opened and in "Verify all seals" |

All three refuse:

- an entry name that tries to leave the folder (`..` or a path), and two entries with one name
- more than 10,000 entries, or contents more than 10,000 times the size of the container
- a manifest that is damaged or not canonical
- a missing payload, or any hash or Merkle root that does not match
- a name inside the manifest that is not one plain file name

The two Python tools also refuse links and more than 4 GiB of contents. `kp26verify.py` and the app also refuse a format they do not know. `kp26verify.py` also refuses a signature that does not fit the public key it was given. The app opens containers of one file. For a container of several files it points to the Python tool.

## Signing

```bash
python3 kp26shrink.py keygen my.key my.pub          # make a key pair (keep my.key secret)
python3 kp26shrink.py sign archive.kp26 --key my.key --pub my.pub
python3 kp26verify.py archive.kp26 --pubkey my.pub  # refuses if the signature does not fit
```

Signing uses Ed25519 through OpenSSL. Limits: keys cannot be replaced or withdrawn inside the format, and there is no trusted time stamp. The app does not check signatures.

## Look for yourself

```bash
unzip -l archive.kp26                      # the entries
python3 kp26shrink.py info archive.kp26    # the manifest, readable
python3 kp26verify.py archive.kp26 --json  # every check, as a report
```

The full rules: [docs/CONTAINER_SPEC.md](https://github.com/keyur140/kp26-shrink/blob/main/docs/CONTAINER_SPEC.md).
