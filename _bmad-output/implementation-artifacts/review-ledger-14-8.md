# Story 14.8: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-8.md`. Source: `build-14-8.md`.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-high | Q2/Q4 | high | blind/edge r1 | fixed-unproven (inside 95b6a68c; round 2) | an earlier step's recompute check graded against a later step's write; an unproven rollback relabelled `INVALID_INPUT` (the second has no test: needs a planted restore failure) |
| R1-patched | — | medium/low | r1 | fixed-unproven (inside 95b6a68c) | 5 more findings patched |
| L-blame | Q2 | medium (leader) | builder report | fixed-unproven (592efaf9; mutants die) | a step that breaks an object is blamed on the next geometry-reading step |
| L-stale-values | Q1 | medium (leader) | builder report | fixed-unproven (592efaf9; mutants die) | step result values (`set_expression` bound value, `undo_steps`) read before the recompute |
| L-limits | Q5/Q6 | low/medium (leader) | builder report | fixed-unproven (592efaf9; mutants die) | no `maxItems` on `steps`; `preview_dry_run` keeps a fixed 180 s budget for any batch size |
| RT-1 | Q1 | high | redteam-14-8 | fixed-unproven (1542e925..29be669e; new verifier) | refs_written read after in-between batch recomputes; a mid-batch reference drop counts as intended ([set_datum, feature_pad] OK where set_datum alone is SPEC_FAILED); deferred batch close misses it too |
| RT-2 | Q1/Q4 | medium | redteam-14-8 | fixed-unproven (deviation accepted: only result-validity checks repeat) | regression of 08759fbb: [sweep, unrelated pad, datum] commits a degenerate sweep; false comment batch.py:280 |
| RT-3 | — | medium | redteam-14-8 | fixed (fake-only red; real owners differ) | multi-tool cut then delete of the cut -> AttributeError on None (rollback clean) |
| L-created-refs | Q1 | high | r4 lens (builder left open) | fixed-unproven (f76f8728, 27 lines; new verifier + red team) | references of objects created inside the batch are never audited; a later step can break them unaudited |
| RT-4 | Q1 | high | redteam-14-8b | fixed-unproven (f1388da0 redesign; verifier pending) | step baseline cleared after one step; a later non-geometry step diffs with no baseline and takes FreeCAD's rewrite as its own write; [set_datum, pad, sketch_add_geometry] commits a dropped external edge (also deferred + close) |
| RT-5 | — | medium | redteam-14-8b | fixed-unproven (redesign) | [delete F, fillet F] fails BROKEN; created_references stacks on the old record of the same key |
| RT-6 | Q4 | high | redteam-14-8c | fixed-proven (verifier: mutants red, live RT-6 refused at step 0, Pad stays unverified) | deferred batch: old unverified members cleared by the start close are never re-graded; chain refuses, batch passes and drops P |
| RT-7 | Q3 | low | redteam-14-8c | fixed-proven (mutant red; live OK, one undo step) | deleting a Body does not free its members' Names: false name_collision (safe side) |
| V3-obs | Q1/Q4 | low | verifier-14-8c | fixed-proven (9d6d7747: F2b dies by verdict, F9 dies in infc, live touched + readable states; D3 doc text 7ca3e996) | Obs 1 step state blocks unreadable; Obs 2 failed batch touched []; Obs 4 F2b handed-on baseline timing not pinned; Obs 5 F9 deferred recompute count infc-only gap |
| V3-D2 | Q2 | medium | verifier-14-8c (red-team check 2d) | fixed-proven (c218d55f: live 2d rolled_back_via_snapshot; skip mutant kills both tests; real difference Params.L=13 still unproven) (root cause: Body._ElementMapVersion '15.70200.5' -> '' after snapshot reopen; pre-existing, single deferred call reaches it too; skip in shim.properties_snapshot) | [delete X, recreate X, failing step], X expression-bound to a VarSet, doc with PartDesign bodies: snapshot rollback unproven, SPEC_FAILED, undo history lost; content looks restored (safe side: honest failure) |
| RT-8 | Q1 | low | redteam-14-8d | fixed-unproven (8925e443 tests: red on 7ca3e996, green after; verifier pending) | dress-up op recomputes inside (features.py:1760); new code refuses drops on unreported owners there (a fix) but no test pins it |
| R1-doc | — | doc | builder | epic close | top-level-only step check; precheck inside the transaction; `steps` is `[]` on a failed batch; new `states` field |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | 95b6a68c | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents by builder-14-8 | 0 → 2 high + 5 patched in one commit; 3 open (leader) | — | 2 high + mediums | 0 |
| r2 | b2e5a160 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — new subagents by builder-14-8 | 3 → 0 open; lens patch 41e81477 98/-38 product lines -> round 3 required | L-blame, L-stale-values, L-limits (tests + mutants); undo label prefix bug, refused batch previewed OK, recompute-check ownership, delete-then-recreate, token spend, preview arg override | product mediums patched | 0 |
| r3 (last) | 29343be2 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — new subagents by builder-14-8 | → 1 high (a later touch switched off an earlier step check) closed by redesign 08759fbb (36/-30 lines, unreviewed -> red team first); unproven-rollback relabel tested via abort_restores_nothing; unchanged-path values re-read | R1-high relabel path, set_expression unchanged values | 1 high + mediums patched | 0 |
| red team | 29343be2 | redteam-14-8 (opus/high) FAIL | 0 → 1 high + 2 medium | — | RT-1..RT-3 | 1 (RT-2 regression of the round-3 redesign) |
| r4 (extra, user) | 5e5d4f40 | builder-14-8-r4 (fresh); lenses blind/edge (opus), gap (sonnet) | 3 → 1 open (L-created-refs) | RT-1 (WrittenReferenceTest red/green), RT-2 (RepeatedCheckTest), RT-3 | 1 high open | 0 |
| red team 2 | af7faebe | redteam-14-8b (opus/high) FAIL | 0 → 1 high + 1 medium | RT-1..RT-3 fixes hold | RT-4, RT-5 | 1 |
| r5 (redesign) | 8afa7720 | builder-14-8-r5; lenses blind/edge (opus), gap (sonnet) | 2 → 0 open (no high); RT-1..RT-5 green; end re-check of result-validity checks (24f2cea6) | RT-4, RT-5 red/green | mediums patched | 0 |
| r5b (savings) | 18e8128e | builder-14-8-r5 | 0 → 0 | handed-on reference baseline (equality test + mutant), bracket snapshot skipped; reads 4N+1 -> 2N+1; CAP-6 N=4 1.16-1.22, N=8 1.40 -> accepted by the user (decision 46) | 0 | 0 |
| red team 3 | 18e8128e | redteam-14-8c (opus/high) FAIL | 0 → 1 high (deferred path) | RT-1..RT-5 hold; recompute:true path as strict as single calls | RT-6, RT-7 | 0 |
| r6 (small) | e6930cd0 | builder-14-8-r5, no lenses (41 product lines, < 60) | 1 → 0 (verifier pending) | RT-6, RT-7: host + infc tests red on 18e8128e, green after | 0 | 0 |
| verify 3 | 18e8128e | verifier-14-8c PASS correctness; Q7 live mixed | 0 → 0 high | all listed mutants red; live RT-1/2/4/5; UAT 5/5 | 4 low (V3-obs) | 0 |
| r7 (small) | 9d6d7747 | builder-14-8-r5, no lenses (11 product lines) | 4 low → 0 (verifier pending) | F2b verdict test (created-then-dropped reference), F9 infc Touched tests, step states filled (final state), failed batch touched | 0 | 0 |
| r8 (small) | c218d55f | builder-14-8-r5, no lenses (~2 product lines) | 1 medium → 0 (verifier pending) | V3-D2: SnapshotProofWithBodiesTest red on 9d6d7747, green after; real-difference (Label) still unproven | 0 | 0 |
| verify 4 | 9d6d7747, c218d55f | verifier-14-8c PASS correctness | 0 → 0 | RT-6/RT-7/V3-obs/V3-D2 proven; CAP-6 live clean: slope 0.246 s/step > 0.15 -> speed round (decision 49) | D3 low (doc, fixed 7ca3e996) | 0 |
| r9 (speed 1) | 6d4f0876 | builder-14-8-r5 (decision 49) | 0 → 0 | refs_written read only for touched owners (single calls too); planted write to an unreported object now refused (stricter); headless CAP-6 N=4 1.12, N=8 1.23 | 0 | 0 |
| red team 4 (speed change) | 6d4f0876 | redteam-14-8d (opus/high) PASS | 0 → 0 | 4000 fuzz cases: new commits 0 that old refused; no false refusal; script_exec not on this path | RT-8 low (test gap) | 0 |
| verify 5 | 683893a2 | verifier-14-8c PASS; Q7 met live | 0 → 0 | mutants (13 + 4 tests die); live RT-1/RT-4/RT-6 refused; planted unreported write refused; 13-call normal build no false refusal; CAP-6 live one call 2.63 s, N=4 2.78 s (limit 3.08), N=8 3.00 s (limit 3.68), slope 0.056 s/step | 0 | 0 |

CAP-6 final (decision 46 limit, live at 683893a2): slope 0.056 s/step, fixed gap -0.03 s: pass. Earlier (decision 43): 4 steps single 8.45 s vs batch 2.13 s (n=5); 8 steps 17.04 s vs 2.12 s (n=3); single call ~2.1 s -> batch ≈ one call: pass.
