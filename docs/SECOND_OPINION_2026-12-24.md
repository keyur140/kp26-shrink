# KP26Shrink bigger-direction proposal — KP26 second opinion (2026-12-24)

Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab · ORCID 0009-0008-5261-043X · CC BY-NC-ND 4.0 (see ../LICENSE-DOCS.md)

Proposal assessed: turn KP26Shrink into a "Verifiable Adaptive Storage &
Reconstruction Engine" — Pareto decision engine, content intelligence,
exact/perceptual/regenerative modes, formal .kp26 container spec with
Merkle + Ed25519, chunking/dedup, progressive/resilient storage,
segment-level quality gates, learning-based recommender, independent
benchmark, "Information Preservation Engineering" framing.

## Verdict
Direction: right. Scope as written: too big, and about half of it is
generic systems advice that any competent engineer would give about any
storage tool. The proposal's real value is three ideas, and they are
exactly the ones already emerging from tonight's experiments:

1. **Three preservation modes, honestly separated** — exact, perceptual,
   regenerative. This is the core. Tonight measured all three regimes:
   byte-exact (text, x1.86), perceptual (real video x4.17 small /
   x9.29 tiny, gated), regenerative (synthetic recipe, 171 bytes,
   x66,818). No mainstream compressor makes the user choose and then
   *proves* which promise was kept. That is the product.
2. **Measurement as a first-class citizen** — segment-level gates, VFR
   cases, A/V sync, colour. Tonight's fps bug is the evidence: the gate
   refused good encodes because the measurement was wrong. A system
   whose selling point is "verified" lives or dies on measurement
   correctness. Phase 1 first is correct.
3. **Regenerative mode as the research core** — recipe + seed + output
   hash + verification. This connects directly to Vidya Open (lessons
   as recipe), Orchestra (score as recipe), kp26kit (seeds, seals).
   It is the only part that could be genuinely novel research rather
   than good engineering.

## Keep / defer / cut

KEEP NOW (Phase 1, weeks not months):
- Segment-level quality gates (min local PSNR/SSIM, not just average).
- VFR + timestamp-aligned measurement tests; A/V sync drift check.
- Automated round-trip + corruption tests (flip bytes, truncate,
  wrong manifest — verifier must refuse, every time).
- Decision explanation in manifest (why this candidate won) — cheap,
  already 80% there since all candidates are recorded.
- Benchmark corpus v1: ~20 files across the classes named, hashes
  published, failures included. Held-out set from day one.

DEFER (real, but not before the core is proven):
- Pareto multi-objective selection. Worth it only once candidate
  generation is fast; tonight one video took ~7 minutes for 3
  candidates. Optimising selection before optimising encode time is
  decorating a bottleneck. Add encode-time to the manifest now,
  Pareto later.
- Content analyser. Start as simple rules (motion estimate, entropy,
  speech/music) that *order* candidates; never let it skip the gate.
- Container spec v1 with canonical manifest + Merkle root. Do the
  canonicalisation early (cheap, prevents pain), signatures when
  there is a second user.
- Chunking/dedup/incremental. This is restic/borg territory — mature,
  hard, and not where KP26 is distinctive. Only if a real use case
  (Vidya lesson library?) demands it.

CUT / DO NOT CHASE:
- Learning engine before a benchmark corpus exists. "AI proposes,
  benchmark measures, verifier decides" is the right architecture —
  and it needs hundreds of measured runs before the proposer knows
  anything. It is Phase 5 for a reason.
- Progressive layers and error correction in v1. Both multiply format
  complexity; neither tests the core claim.
- Energy measurement. Not measurable honestly on this hardware;
  recording fake precision would violate the project's own standard.

## What the proposal misses
- **Speed is the current product killer.** 7 minutes to pack a
  10-second video. Candidate pruning, preset choices, and early
  termination matter more than any feature above.
- **The phone problem.** Keyur already hit it: a .kp26 file does not
  open on his phone. A viewer/unpack app (or PWA) is not a nice-to-have;
  without it the container is a lab artefact. Vidya's PWA experience
  transfers directly.
- **Prior art honesty.** Dedup = restic/borg; chunking = IPFS/FastCDC;
  verified archives = BagIt, OCFL; recipe regeneration = Nix/Guix
  reproducible builds, procedural generation. The contribution is the
  *combination under one preservation contract with gates*, not any
  single mechanism. Say so in every write-up; reviewers will.
- **A named first user.** "Arbitrary supported digital asset" is not a
  user. Candidates: Vidya Open lesson packs (regenerative, real),
  KP26 research artefacts (exact+sealed, real), phone photo/video
  backup (perceptual, crowded market). Pick one to design against;
  the other two become benchmark classes.

## Revised roadmap (merged with PROJECT_VISION_AND_ROADMAP.md)
0. Correct and boring: tests, VFR/segment gates, corruption suite,
   canonical manifest, encode-time in manifest. (Phase 1 of proposal)
1. Benchmark corpus v1 + held-out set + published failures.
2. Regenerative mode as research core, designed against Vidya lessons:
   recipe+residual, deterministic regeneration, hash gate.
3. Viewer/unpack PWA so .kp26 opens on a phone.
4. Container spec v1 (canonical manifest, Merkle, versioning);
   Ed25519 when a second user exists.
5. Pareto selection + rule-based content ordering, once pack time
   is under control.
6. Independent reproduction: someone else runs the benchmark.
   Only then: learning recommender, chunking, progressive layers.

## One-line framing
Not "a better compressor". A preservation contract: tell it what must
survive — exactly, perceptually, or by regeneration — and it stores
the minimum it can prove satisfies that contract, with the proof
inside the file. "Information Preservation Engineering" is a good
name for that, as long as every claim stays tied to a measured gate.
