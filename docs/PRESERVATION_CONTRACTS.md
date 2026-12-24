# Preservation Contracts & Roadmap v0.4 → v1.0

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X · CC BY-NC-ND 4.0 (see ../LICENSE-DOCS.md)

Central idea: **every digital object gets a preservation contract**
describing how it is stored, transformed, reconstructed, verified and
trusted over time. The intelligence engine may recommend; the
verification engine decides.

## Contract levels
| Level | Promise | Evidence |
|---|---|---|
| 1 EXACT | bit-identical reconstruction | original SHA-256 match |
| 2 PERCEPTUAL | controlled transformation | avg + worst-segment quality, drift, resolution |
| 3 REGENERATIVE | deterministic recipe reconstruction | output hash match, environment record |
| 4 SEMANTIC | declared properties preserved | domain invariants — experimental, not claimed |

Reproducibility classes: R1 same-environment identical bytes ·
R2 cross-environment identical · R3 numerical tolerance ·
R4 semantic · R0 failed.

## Roadmap
- **v0.4 Trustworthy preservation** (this release): independent
  verifier, Ed25519 signatures, hostile-archive suite, resource
  limits, formal container spec, preservation contracts.
- **v0.5 Intelligent optimisation**: multi-objective optimiser with
  hard constraints, adaptive candidate generation, hardware profiles,
  benchmark database, decision explanations (started: Pareto frontier,
  profiles, benchmark history).
- **v0.6 Advanced storage**: content-defined chunking, deduplication,
  incremental updates, partial reconstruction, streaming/resume.
- **v0.7 Resilient preservation**: replication, erasure coding,
  repair, archive health monitoring, lifecycle/migration checks,
  preservation digital twin.
- **v0.8 Learning engine**: benchmark-history strategy prediction —
  auditable, verifier remains authority.
- **v1.0 Independent platform**: stable spec, independent
  implementations, external benchmark programme, security audit,
  format governance.

## Refusals (by design)
No AI label without measured benefit; no codec zoo without benchmark
reason; no universal-compression claim (incompressible data exists);
no lossless claim for perceptual transforms; no GUI before the format
stabilises; no cloud dependence; no executing archive-provided code;
no treating a hash as authenticity; no universal-superiority claim
from a small corpus.

## Research question
How much can we reduce the cost of storing digital information while
preserving exactly which properties matter, proving what changed, and
retaining the ability to reconstruct or validate it in the future?
