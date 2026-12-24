# Changelog

## 0.3.0-universal — 2026-12-24
- Segment-level quality gates (video/image/audio), A/V drift and
  resolution checks, VFR measurement fix.
- Container v2: canonical manifest, integrity.json, Merkle root,
  verify command, corruption refusal, v1 backward compatibility.
- Universal content sniffing, content analysis, Pareto profiles
  (smallest/quality/fast/balanced), decision explanations.
- Universal file strategies (zstd/xz/lzma/bz2/gzip/brotli/raw),
  never-grow stored-raw candidate.
- Regenerative mode: deterministic recipe generators, hash-gated.
- 23 tests; benchmark corpus v1 (14 assets, dev/held-out).

## 0.2.0-phase1 — 2026-12-24
- Measurement & verification foundation.

## 0.1.0 — 2026-12-24
- First kp26shrink toolkit: pack/try/unpack/info, sealed .kp26
  containers, exact/small/tiny gates, bundles, atomic shrink test.
