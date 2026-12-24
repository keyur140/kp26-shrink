# .kp26 Container Specification v2

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X · CC BY-NC-ND 4.0 (see ../LICENSE-DOCS.md)

Status: draft, v0.4.0-trust (2026-12-24). Independent verifier:
`kp26verify.py` (shares no code with the packer).

## Layout
A `.kp26` file is a ZIP archive (stored, no compression) containing:

| Entry | Required | Purpose |
|---|---|---|
| `manifest.json` | yes | Canonical JSON preservation contract + evidence |
| `payload.<ext>` or `payloads/<i>.<ext>` | yes | Stored asset(s) |
| `integrity.json` | v2 | Manifest hash, per-entry hashes, Merkle root |
| `signature.json` | optional | Ed25519 signature over manifest bytes |

## Canonical manifest
UTF-8 JSON, keys sorted, separators `,` and `:` with no spaces,
`ensure_ascii=false`. Same content → same bytes → same SHA-256.
Required fields: `format` (`kp26shrink/2` or `kp26shrink-bundle/2`),
`mode`, `contract`, `original_bytes`, `original_sha256`,
`payload_bytes`, `payload_sha256`, `strategy`,
`exact_reconstruction`, `quality_db`, `segment_min_db`,
`all_candidates` (failures included), `decision`, `tool_version`.

## Integrity
`integrity.json`: `{format, manifest_sha256, entry_hashes, merkle_root}`.
Leaf = `SHA256(name + NUL + sha256hex(entry))`; pairs hashed
concatenated; odd leaf duplicated. `signature.json` is excluded from
entry hashes (it is added after signing the manifest).

## Authenticity
`signature.json`: `{algorithm: "Ed25519", signed: "manifest.json",
signature_hex, key_id}`. Integrity proves contents match the manifest;
the signature proves who committed to it. A hash check alone never
establishes authenticity.

## Preservation contract levels
- **Level 1 EXACT** — bit-identical; original SHA-256 must match.
- **Level 2 PERCEPTUAL** — declared transformation; average +
  worst-segment quality floors; A/V drift and resolution checks.
- **Level 3 REGENERATIVE** — deterministic recipe; regenerated output
  hash-gated. Reproducibility classes R1 (same environment, identical
  bytes) … R0 (failed). See `docs/PRESERVATION_CONTRACTS.md`.
- **Level 4 SEMANTIC** — experimental research only; never claimed
  by this tool.

## Hostile-archive rules (verifier must refuse)
Path traversal (`..`, absolute paths), symlink entries, duplicate
entry names, >10,000 entries, extracted size over limit (default
4 GiB), decompression ratio >10,000×, malformed/non-canonical
manifest, unknown format, missing payload, any hash/Merkle mismatch,
invalid signature when a public key is supplied. Recipe parameters
are capped (counts, dimensions, duration, text length); recipes are
data for named deterministic generators, never arbitrary code.

## Compatibility
v1 containers (manifest + payload, no integrity.json) verify by
payload hash only and are reported as such.
