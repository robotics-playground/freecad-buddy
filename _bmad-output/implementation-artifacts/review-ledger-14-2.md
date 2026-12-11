# Story 14.2: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-2.md`. Source: `build-14-2.md` § Review.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-1 | Q1/Q2 | high | blind, edge r1 | fixed-unproven (8e659b1d; round 2) | link to a sub-object keyed on the top object only; now keyed anew (key None for dotted sub-name); test with stand-in |
| R1-2 | Q1 | medium | blind r1 | fixed-unproven (8e659b1d) | keyless link lost `isEqual` reuse; link-extension objects with stored Shape regressed |
| R1-4 | Q3 | medium | blind r1 | fixed-unproven | `_link_dependencies` could raise out of `fingerprint()` |
| R1-5 | Q4 | medium | gap r1 | fixed-unproven | `document_undo` after-fingerprint bypass pinned by spy |
| R1-6 | Q3 | medium | gap, blind r1 | fixed-unproven | unreadable property, no-entry target, sub-object path tests |
| RT-1 | Q1/Q4 | high | redteam-14-2 | fixed-unproven (e3f47350; verifier mutants pending) | NR-1 container test red on 1f21c248, green on e3f47350; reuse restricted to App::Link/App::LinkElement; Output filter removed; Part::LinkArray* Output-status props skipped in the link key; stale hit after datum/path edit with ShowElement=False; cached gate fp can make `_prove_rollback` accept the wrong state; added by this story |
| R1-low | — | low | r1 | patched 3 / accepted 5 | see build report rows 3, 7-14 |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | d1671238 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents by builder-14-2 | 0 → 1 high + 4 medium patched (79-line batch → round 2 required) | — | 1 high + 4 medium + low | 0 |
| r2 | 1f21c248 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — new subagents by builder-14-2 | 5 → 0 open (keyless link read the isEqual cache: now computed anew; sub-object test false pass fixed with a real Body test); 15-line product patch | R1-1 (real Body test + mutant), R1-2, R1-4..6; mutants: drop sub-object guard (2 red), drop target hash (2), ignore link_cache (3) | 2 medium (patched) + low | 0 |

| red team | 1f21c248 | redteam-14-2 (opus/high) | 0 → 1 high (RT-1) | — | 1 high | 1 (added by d1671238) |
| r3 | a62105e6 | none (15-line product patch) | 1 → 0 (verifier pending) | RT-1 (NR-1 red/green) | 0 | 0 |
| verify | a62105e6 | verifier-14-2b (fresh after pause) | 0 → 0 product; D1 test gap (f8 survives) | RT-1 (mutants f1, f1+f2, f12 kill NR-1); 10/12 mutants red | D1 low, D2 pre-existing (deferred), D3 case defect | 0 |
| r4 | pending | builder-14-2-r4 (test-only, triage-14-2-r4.md) | — | | | |
Numbers (fcb-desktop 26.3, reference copy, n=5, one session): cached fingerprint 7.45 s -> 0.004 s (digest identical); sketch_create 25.41 s @3e2142b0 -> 2.08 s @69ae1440 = -91.8% (CAP-1 pass).
Doc follow-up (detail): verification-design §2.3 / spine AD-6 do not name the sub-object link case (computed anew) — leader detail edit at epic close.
