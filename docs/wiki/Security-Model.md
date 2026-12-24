# Security Model

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X

Integrity (SHA-256 + Merkle) proves contents match the manifest.
Authenticity (Ed25519 signature) proves who committed to it. A hash
check alone never establishes authenticity. Hostile archives are
refused at both the verifier and the unpack boundary: path traversal,
symlinks, duplicate entries, entry/size/ratio limits, malformed or
non-canonical manifests, recipe resource caps. Recipes are data for
named deterministic generators, never arbitrary code.

The app performs the same full verification as the Python verifier:
entry hashes, Merkle root, manifest hash/canonical form and payload
seal are all recomputed on open and in verify-all. Android signing
credentials are supplied only via environment variables
(`KP26_KEYSTORE_PASSWORD` etc.), never committed; keystores and APKs
are git-ignored.
