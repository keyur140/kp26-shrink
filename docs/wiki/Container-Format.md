# Container Format (.kp26 v2)

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X

ZIP (stored) containing canonical `manifest.json`, payload(s),
`integrity.json` (manifest hash, per-entry hashes, Merkle root) and
optional `signature.json` (Ed25519 over manifest bytes). Full formal
specification: [../CONTAINER_SPEC.md](../CONTAINER_SPEC.md).
Independent verifier: `kp26verify.py` (no shared code with packer).
