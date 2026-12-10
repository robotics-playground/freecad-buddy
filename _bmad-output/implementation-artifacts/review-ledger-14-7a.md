# Story 14.7a: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-7a.md`. Source: `build-14-7.md` § Review ledger.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-patched | Q2/Q4/Q6 | medium | blind, edge, gap r1 | fixed-unproven (in e18bf71d; round 2) | set read after snapshot-restore rebind; `_prove_rollback` recomputed in a deferred restore path; commit-failed path recomputed; unhashable-commit edit never joined the set; raw exception from the close; stale `feature_state` read; `_prune_closed` leak; refusal lacked `frozen`; error type in `document_recompute`; schema text; test gaps |
| L-preview-close | Q4 | medium (leader) | edge r1 deferred | fixed-unproven (4961019c; mutant without the close fails 3 tests) | preview token digest taken before the close; confirm runs the close first, digest moves, valid preview->confirm refused when the set is non-empty |
| L-preview-copy | Q1 | medium (leader) | edge r1 deferred | fixed (4961019c) | `recompute: false` carried into a preview copy, so the dry run does not show the real result |
| L-set-expression | Q7 | low/medium | edge r1 deferred | fixed (True; evalExpression of arbitrary text) | `set_expression` may read an unverified member through an expression; reads-geometry flag to review |
| RT-1 | Q3/Q4 | high | redteam-14-7a | fixed-proven (verifier r3 mutants killed; live RT-1..RT-4 confirmed) | close passes and empties the set when its recompute rebuilt nothing (SkipRecompute, RecomputesFrozen, user abort) |
| RT-2 | Q2 | high | redteam-14-7a | fixed-proven (verifier r3 mutants killed; live RT-1..RT-4 confirmed) | deferred fillet/chamfer not Touched (op recomputes inside); dropped from the set after save/close/reopen |
| RT-3 | Q6 | high (leader raised: proof soundness) | redteam-14-7a | fixed-proven (verifier r3 mutants killed; live RT-1..RT-4 confirmed) | failed deferred property-only edit always rolled_back_verified (digest equality vacuous) |
| RT-4 | Q4 | medium | redteam-14-7a | fixed-proven (verifier r3 mutants killed; live RT-1..RT-4 confirmed) | preview (readOnlyHint true) commits a close on the live document (round-2 fix) |
| V-G1 | Q4 | medium (test gap) | verifier-14-7a | fixed-proven (verifier r3 mutants killed; live RT-1..RT-4 confirmed) | close-before-gate-fingerprint order unpinned (M1b survives) |
| V-G2/G3 | Q4/Q2 | low (test gap) | verifier-14-7a | fixed-proven (verifier r3 mutants killed; live RT-1..RT-4 confirmed) | M2 (close aborts on fail), M6 (undo no re-seed) survive |
| RT-5 | Q8 | low | redteam-14-7a | fixed-proven (verifier r3 mutants killed; live RT-1..RT-4 confirmed) | frozen-unaware copies preview.py:198, features.py:4432, screenshot.py:161 |
| R1-design | Q4 | — | edge r1 | accepted (AD-5 order) | close commits before the confirm gate refuses an unauthorized call |
| R1-rejected | — | — | r1 | rejected (contract) | `recompute_clean: true` on deferred block; script_exec recompute:false no close; read-only verifiers write an undo entry (decision 4); frozen members stay in the set; `document_undo` runs no close |
| R1-low | — | low | r1 | accepted | `touched` count text in `document_recompute`; 26-call-site flag forwarding (test pins it) |
| R1-14.7b | — | — | r1 | handed to 14.7b | stale reads by `export_*`, `verify_shape`, `query_*` |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | e18bf71d | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents by builder-14-7 | 0 → ~12 patched in one commit + 2-3 open | — | many medium + low | 0 |
| r2 | ff23133d | blind (opus/high), edge (opus/high), gap (sonnet/medium) — new subagents by builder-14-7 | 3 → 0 open (set_parameters + body_create flag True; preview diff no longer charges the unverified rebuild; AST forwarding test; table pinned; document_list seed test); 11-line lens patch | L-preview-close, L-preview-copy, L-set-expression | mediums patched | 0 |
| verify + red team | ff23133d | verifier-14-7a (8/10 named mutants red); redteam-14-7a FAIL | 0 → 3 high + 1 medium + test gaps | — | RT-1..RT-6, G1-G3 | 1 (RT-4 from the round-2 preview fix) |
| r3 (last) | 60192b92 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — new subagents by builder-14-7 | 4 → 0 open (verifier pending); lens patches: link-by-name snapshot, skip Material/PythonObject, digest only with a confirm, single-lock preview read, boolean frozen test, rejoin test | RT-1..RT-5, G1-G3 red/green; M1b, M2, M6 die | lens mediums patched | 0 |
| verify r3 | 60192b92 | verifier-14-7a | 0 → 0 | 11/11 mutants; live CAP-5, RT-1..RT-4; snapshot cost 0.03 s / 123 objects | H1 freeze (not 14.7a; decision 40) | 0 |

Doc mismatches for the epic close (builder report): failing close leaves no undo entry (26.3 lazy transaction booking); a recompute clears a frozen object's Touched on 26.3; 26 typed tools, not 24; a third dirty-state copy at `usecases/screenshot.py:161`.
