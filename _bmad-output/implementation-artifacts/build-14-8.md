# Build 14.8: document_batch, many typed steps as one mutation

Branch `feat/gui-responsiveness-14-8` from 6c3425a7. Contract: AD-36, AD-5, AD-17, AD-28. Spec: `spec-14-8-document-batch.md`. Quality bar: `quality-bar-14-8.md`.

## Change

- `usecases/step_mode.py` (new): `StepRun`, `apply_step`, `HeldRegistry`. A contextvar marks a step run. While it is active, `_feature_mutation` (`features.py`) and `_sketch_mutation` (`sketches.py`) run the tool's precheck and op on the batch document and return a step envelope; they open no bracket. The tool's own result post-processing (`geo_ids`, `report`) still runs, in order.
- `usecases/batch.py` (new): `document_batch(registry, op_table, step_schemas, ...)`. One close (`close_before_gate`) when the batch recomputes or any step reads geometry, one gate, one `run_mutation`. The op loops over the steps and recomputes before a step whose tool `reads_geometry` once an earlier step ran. Failure: the step's index goes to `failed_step`, the bracket aborts and proves the rollback. Rollback proof reads `object_state` plus every property (`state_probe`). Step prechecks, `deleted`, `removed_bindings` and `recompute_check` of each step are collected and handed to the bracket.
- `hosts/tool_catalog.py`: `_batch_spec` (mutating, `budget=_batch_budget_s`, the sum of step budgets; a step it cannot price counts 120 s and the use case refuses it), `step_op_table()`, `preview_op_table()` gains `document_batch`.
- `usecases/preview.py`: close decision for a batch (`batch.batch_closes_set`).
- `contracts/batch.py` + `gen_schemas.py` + `batch-result.schema.json`: `BatchResult`, `BatchStepResult` (new wire root, additive; `fcb.mutation/2` unchanged).
- `scripts/automation/time_batch.py`: CAP-6 timing.

Decisions from the leader: step states stay "unreadable" in the step results; a passed, recomputing batch adds `states` (one read per reported object after the final recompute); the two deviations below are accepted.

## CAP-6 timing (user decision 43: a batch of N steps costs within 1.2x of ONE single call, N=4 and N=8)

Reference COPY `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd` (123 objects), headless FreeCAD 26.3 in `fcb-desktop` (amd64 under Rosetta), `scripts/automation/time_batch.py`, single and batch runs alternating in one process, warm fingerprint cache. Steps: `sketch_create` + `sketch_add_geometry` (dimensioned circle), repeated per sketch. `tests/uat/run/2026-12-11-s14-8-timing/result.json` holds the first n=3 run; the n=5 and 8-step medians are the printed output of the same script (`FCB_TIMING_RUNS=5`, `FCB_TIMING_SKETCHES=4`).

| Steps | n each | Four or eight single calls (median) | One batch (median) | Ratio |
|-------|--------|--------------------------------------|--------------------|-------|
| 4 | 3 | 8.56 s | 2.26 s | 3.79x |
| 4 | 5 | 8.45 s | 2.13 s | 3.96x |
| 8 | 3 | 17.04 s | 2.12 s | 8.02x |

Against decision 43 (batch time / one single-call time; one single call = the single total / N):

| N | n each | One single call (median) | One batch (median) | Batch / one call | Pass (<= 1.2) |
|---|--------|--------------------------|--------------------|------------------|---------------|
| 4 | 5 | 8.45 / 4 = 2.11 s | 2.13 s | 1.01 | yes |
| 4 | 3 | 8.56 / 4 = 2.14 s | 2.26 s | 1.06 | yes |
| 8 | 3 | 17.04 / 8 = 2.13 s | 2.12 s | 1.00 | yes |

The original 5x wording was not reached for 4 steps. A batch costs about one bracket (about 2.1 s). After Stories 14.1 and 14.2 a single call costs about 2.1 s too (SPEC measured about 9.8 s per call: 39.2 s vs 3.2 s), so four steps cap near 4x. No code change was made to chase 5x. The user replaced the criterion by decision 43 (above).

A VarSet parameter chain (the decision 39 case) was probed on the copy and not timed: `sensor_parameters.left_fin_depth` and `axis_y` recompute in 37 s and 49 s, but a 0.5 mm step makes `seat_plug` a null shape, so `feature_parameters_define` refuses. The same arithmetic applies: 4 brackets against 1.

## Evidence

| Check | Result |
|-------|--------|
| ruff (my files) | clean; `sketches.py`, `features.py`, `preview.py`, `tool_catalog.py` hold only my hunks (pre-existing formatter noise in `sketches.py` left alone) |
| check_imports, check_status_vocab, check_provenance, check_skill_shape, `gen_schemas --check` | OK |
| New infc `tests/infc/test_document_batch.py` (container, 26.3) | 40 pass. Mutants killed: no recompute before a geometry step (3 tests), contextvar not reset (6), no skip of an overwritten check (2). One mutant survives: relabel `INVALID_INPUT` without a proven rollback (an unproven rollback needs a planted restore failure) |
| Full infc, container | 1714 tests, OK (1 skipped); logs `tests/uat/run/2026-12-11-s14-8-infc/full-2.log` |
| External in an export of the tree | 2339 passed, 15 failed, 6 skipped. The 15: `test_fcb_cua_wrapper` 13, `test_fcb_py_wrapper` 2 (host-environment, plan Appendix A). New: `tests/external/test_document_batch.py` (about 40 cases) |
| `run_mcp_e2e.py` / `run_mcp_edge_cases.py` | 29/29 and 14/14, on the final build |

## UAT (container GUI, FreeCAD 26.3, final build)

Raw MCP client (`tests/uat/run/2026-12-11-s14-8-uat/mcpcall.py`; the host tool cache does not know `document_batch`), then `cua-driver-docker`.
- `document_create`, then one `document_batch` of 4 steps (`feature_body_create`, `sketch_create`, `sketch_add_geometry` with a 16 x 8 rectangle, `feature_pad` 10 mm): `OK`, `failed_step: null`, `post_verify.passed: true`, `states` for Body, Profile, Pad, volume 1280 mm3.
- `UndoNames` after it: `['buddy: document_batch: 4 steps']`. One `document_undo` removed all four (`query_tree_summary`: 0 objects, digest back to `fingerprint_before`).
- Screenshots inspected: `01-batch.png` (first build: Body in the tree, viewport empty before the fit), `03-fit.png` and `04-final.png` (final build, after `view_fit_viewport`: the 16 x 8 x 10 block, Body in the model tree). `verify_state` for the Body tree item: `satisfied` (matches 2).
- Container left running, FreeCAD started, no document open.

## Review ledger (Blind opus high, Edge opus high, Gap sonnet medium)

Triage table in the spec. Patched: earlier recompute checks graded against the final document; refusal status and code outside the precheck; relabel only on a proven rollback; token spent after the step prechecks; `states` keys; malformed preview steps; delete then recreate a name; 12 infc and 6 external tests for the gaps.
Round-1 items not patched then, closed in round 2 below: stale step values; blame of the next geometry step; no `maxItems`; fixed preview budget. Still open: `states` gets no reader for the "report" tools (primitives, booleans) — their step result carries the tool's own fields only; mapped-name steps need names known before the batch (a step cannot select an edge a step before it creates).

## Mismatches with docs (not edited)

1. Step params are checked at the top level only (known keys, required keys, no `doc`/`confirm`/`recompute`). mcp-tools-design §3.10 says "fail that tool's input schema". FreeCAD's Python has no JSON-schema validator (AD-12); a nested type error is refused by the step's own tool inside the batch and rolls the batch back with `failed_step`, not `started: false`. Accepted by the leader.
2. A step's precheck runs inside the transaction (a later step's precheck reads objects an earlier step created), so a precheck refusal of step N is a rolled-back batch with `failed_step: N` and the step's own `INVALID_INPUT` code, not a refusal before start. Accepted.
3. `steps` is `[]` on a failed batch; §3.10 says "one entry per step".
4. `failed_step` is never null on a failed batch (leader decision, round 2): a failed recompute or final post-verify names the last step applied before it, with `detail.data.suspect_steps`. §3.10 says a failure in the final post-verify has `failed_step` null.
5. `BatchResult.states`, `BatchResult.undo_steps` and `detail.data.suspect_steps` are new (additive). `steps` has `maxItems` 50 (new). The preview budget of a batch is 60 s plus the batch budget, not the fixed 180 s.
6. mcp-tools-design §3.10 marks the tool "planned" and the counts table says "`document_batch` planned": now built (design docs are for the leader).
7. Step vocabulary lives in `unverified.READS_GEOMETRY` (26 tools), as for 14.7a, not in `tool_catalog.py`.

## Smell check

Long Parameter List: `step_mode.apply_step` (8) and `document_batch` (8) — accepted, both mirror the bracket's own wide interface. Feature Envy: none. Duplicated Code: the step branch is written twice (`_feature_mutation`, `_sketch_mutation`), differing in the state reader and the report; accepted (a shared helper would take both tools' state functions as arguments). Dead Code: none left (`_touched_by` removed). Speculative Generality: `HeldRegistry` has one method because it is the one the tools call. Primitive Obsession: `failed_step` is a list used as an out-parameter of two closures — accepted, small scope.

## Round 2 (before the second lens round)

The leader asked to close three items first (commits after 113ef4db):
1. **Blame.** After a recompute between steps, an object that is invalid and was sound at the start of the batch fails the batch (`RECOMPUTE_ERROR`, code `mutation.recompute_error`) with `failed_step` = the last applied step and `detail.data.suspect_steps = [first, last]`, the steps since the previous recompute. The final recompute or post-verify names the last step the same way. A step that reads geometry recomputes first, so its own range is usually that step alone; steps that read no geometry share one range. Tests: `RecomputeBlameTest` (5), mutant (no mid check) dies.
2. **Stale step values.** After the commit the batch calls each step's `report` again; `bound[].value` is then the recomputed value. With `recompute: false` the rows read `not_measured`. A step's `undo_steps` reads 0; the batch result carries `undo_steps` 1. Tests: `StepValueTest` (3), mutant dies.
3. **`maxItems` and preview budget.** `batch.MAX_STEPS = 50`: the budget adds 120 s per step, so 50 steps hold the FreeCAD main thread up to 100 minutes; a longer chain is two batches. Schema `maxItems` and a `ValidationError` over the limit. `preview_dry_run` budget = 60 s + the batch's summed budget (typed tools keep 180 s). Tests: 3 external.

Evidence: full infc 1722 OK (1 skipped; `full-3.log`); external export 2345 passed, 15 failed (cua_wrapper 13, py_wrapper 2, host env), 6 skipped; `run_mcp_e2e` 29/29, `run_mcp_edge_cases` 14/14 and UAT re-run (4-step batch, one undo entry, screenshot `05-round2.png` inspected, `verify_state` satisfied) on a rebuilt image; schemas drift-clean; ruff clean.

## Round 2 lenses (fresh Blind opus high, Edge opus high, Gap sonnet medium) on 6c3425a7..bd7a837f

Patched (commit after bd7a837f): batch `undo_steps` matched a label prefix, so a no-op batch after a real one reported 1 (label now unique per call, exact match); a refused batch previewed as `OK` (the refusal is now returned); an earlier step's recompute check was skipped by the first object it touched only, and kept for a recreated object (owners are all reported objects; deletion counts only when a later step deletes); a failure with no step run (setup failure, unproven rollback) was blamed on the last step and said "rolled back" (needs every step applied and `rolled_back`; the text says the rollback is not proven otherwise); a final validity or constraint failure got a range limited to the steps since the last recompute (now every step: the recompute was clean); a relabelled refusal lost `detail.data` (now `{step}`); an unproven rollback after a refusal left the token usable; step values were re-read for an object a later step rewrote or deleted (skipped); `preview_dry_run` args could override the bound step tables (wrapper takes only the batch's own arguments); the timing script now reports batch over one call. Tests added (infc 57 total, external): undo of a no-op batch and of a deferred batch, token spent and token kept, preview of a refused batch, delete then recreate, blame with `recompute: false`, widened range, exact `SPEC_FAILED` and `INVALID_INPUT`, approval line count, absent `suspect_steps`, exact preview budgets. Mutants killed: undo prefix, deleted-anywhere, always-spend. Survives: unproven-rollback relabel, relabel without `proven` (needs a planted restore failure).
Not patched: a `feature_set_expression` recompute check is document-wide, so an earlier expression step is blamed for a later step's new binding problem; the early-return "unchanged" results of `set_parameters`, `parameters_define` and `set_expression` register no report, so their values are not re-read and not marked `not_measured`; a final validity failure caused by an object already broken before the batch is blamed on "one of steps 0..N-1"; no JSON-schema validation of a real batch envelope; the per-tool lock test covers three tools, not all 26 step tools; Q2 in `quality-bar-14-8.md` still says `failed_step: null` for a final post-verify failure (the leader's round-2 decision names the last step).

Evidence (final build): full infc 1731 OK (1 skipped, `full-4.log`); external export 2345 passed, 15 failed (cua_wrapper 13, py_wrapper 2), 6 skipped; `run_mcp_e2e` 29/29, `run_mcp_edge_cases` 14/14; schemas drift-clean; UAT re-run on the rebuilt image: 4-step batch OK, `undo_steps` 1, one undo entry, `06-round2b.png` inspected, `verify_state` satisfied; container up, FreeCAD started, no document open.

## Round 3 (before the third lens round)

Leader items:
1. **Unproven-rollback relabel** is now tested: `UnprovenRollbackTest` plants `abort_restores_nothing` (`tests/infc/rollback_plant.py`) and makes every digest and mass-property comparison fail, so neither the abort nor the snapshot restore is proven. A step refusal then returns `SPEC_FAILED`, `rolled_back` and `rollback_proven` false, and text "the rollback is not proven"; it is never relabelled `INVALID_INPUT`. The mutant (relabel without `proven`) dies.
2. **Unchanged-path values** (small, done): a `feature_set_expression` step that finds nothing to change now registers a report, so its `unchanged[].value` rows are read again after the final recompute and read `not_measured` with `recompute: false` (test, mutant dies). `set_parameters` and `parameters_define` unchanged results carry names only, no recompute-dependent value, so they need nothing.
3. **Document-wide `set_expression` check** (not changed, on purpose): the check flags every binding whose reading is new since the step began, anywhere in the document. Limiting it to the step's own bindings (tried; mutant survived my first test) removes the only detector of a pre-existing binding that a later step breaks: `[set_expression A, define k]` where `k` drives an older binding of `B` to infinity would pass with no step owning the problem. The cost of keeping it is a blame that can land on an earlier `set_expression` step for a later step's new binding problem; the message then names the earlier step with no range. A correct fix is one document-wide check run once for the batch and blamed on the last step that touched bindings, which is larger than a small patch.

## Round 3 lenses (fresh Blind opus high, Edge opus high, Gap sonnet medium) on 6c3425a7..cb3d5b4b

No finding the lenses ranked high stayed open. Edge HIGH: a later step that touched an object switched off an earlier step's recompute check (`[sweep S, set_parameters S Label]` committed a degenerate sweep). Fixed by redesign, not a mask: each step's check now runs at the first recompute after its step (before the next geometry-reading step, or the final one), where it reads the state its own step produced. A step that rewrites the same value reads geometry and recomputes first, so it cannot fail the earlier check; only an owner a later step deleted is skipped. A failed check names `[its step .. last applied step]` in `suspect_steps`. With `recompute: false` the in-between checks do not run (deferred contract).
Patched too: a skipped re-read kept a pre-recompute value as measured (a re-read now happens unless a later step deleted the object); a recompute between steps that raised had no range and was `SPEC_FAILED` (now `RECOMPUTE_ERROR` with range); a final failure with an unproven rollback named no step (the `rolled_back` guard is gone); `states` kept the last reader per Name (first reader stays, a delete drops it); comment on `since`.
Tests: `EarlierCheckSurvivesTest` (2), `test_should_refuse_an_apply_that_changes_the_recompute_mode_of_the_previewed_batch`, external AST test that every step tool goes through the step seam, does not call `run_mutation`, and reads the document under the lock only in the three tools the infc lock test covers. Mutant (no in-between checks) dies.
Not patched, with reasons:
- Commit-failure envelopes (`_commit_failed_envelope`, `_unhashable_commit_envelope`) are blamed on the steps like any failed post-verify, and the step results of a batch whose commit landed are dropped: needs the bracket to say why it failed; rare, outside this story's code.
- Name-collision table: `document_object_delete` frees only the listed `objects`, not Body or dependents it also deletes (conservative refusal, `started: false`); a new VarSet named by `feature_parameters_define` is not counted as created, so `[define V, primitive V]` fails inside the batch at step 1 (rolled back, clear code); Labels are not checked up front. Each is a refusal or a clean rollback, never a silent rename.
- The approval line is written before a step refusal (single calls write it after their precheck); a refused batch that is re-sent writes one more approval line. Safe, noisy.
- Gap finder: per-tool run of all 26 step tools in a batch (the AST test pins the seam and lock use; a table of 26 valid parameter sets is not small), recompute counter test, `rebind` after an unproven restore, preview with a non-empty unverified set, a sweep case over MCP for `document_batch` (the UAT used the MCP wire), audit of a failed batch, a raising recompute test, `tool not in op_table` branch.

Evidence (final build): full infc 1739 OK (1 skipped, `full-6.log`); external export 2346 passed, 15 failed (cua_wrapper 13, py_wrapper 2, host env), 6 skipped; `run_mcp_e2e` 29/29, `run_mcp_edge_cases` 14/14; schemas drift-clean; ruff clean; UAT on the rebuilt image: 4-step batch OK, `undo_steps` 1, screenshot `08-round3b.png` inspected, `verify_state` satisfied; container up, FreeCAD started, no document open.


## Round 4 (red team RT-1..RT-3, triage `triage-14-8-r4.md`)

Commits after 29343be2: `1542e925` (the three fixes), `b5d73979` (lens patches), `29be669e`, and the last small docs/hash commit.

- **R4-1** (`step_mode.apply_step`, `tnp_guard.record_step_writes`, `transaction.run_mutation(written_references=)`, `batch._refuse_flagged_references`): each step reads the references of the objects it touched right after its op; the batch passes that ledger as `refs_written` in place of the whole-document read after the op. After each recompute between steps the batch reads the whole document as `run.baseline`; the next step records only what differs from it, so a rewrite FreeCAD made at that recompute is never "written". A cleared binding leaves the ledger; a record a recompute only renumbered (same mapped names) is taken in its new spelling (`rebase_renumbered`). A deferred batch that recomputed between steps audits the references itself at the end of its op (`TnpAuditFlagged`, `SPEC_FAILED`; objects already invalid before the batch are ignored). A single call is unchanged.
- **R4-2** (`batch.check`, `step_mode.repeatable`): a check marked repeatable (`_solid_result_check` for loft/sweep, `_part_boolean_result_check`) runs again at every later recompute; a repeat skips the BOP / `isValid` shape check (3 s on a 292-face loft). Value-pinning checks (`feature_set_parameters` "value still holds", `feature_set_expression` "new problems since the step began") run once, at the first recompute after their step. **Deviation from the triage:** the triage said "every step's check also runs at the final recompute". A blanket re-run fails the existing, correct case "a later step rewrites the value an earlier `set_parameters` set" (`test_should_pass_when_a_later_step_rewrites_the_value_an_earlier_step_set`), so only the result-validity checks repeat. `failed_step` is the step whose check failed; `suspect_steps` is `[its step .. last]` on the first run and `[since last recompute .. last]` on a repeat. The false comment is replaced.
- **R4-3** (`batch.check`): a non-`RecomputeFailure` raised by a check is skipped when a later step deleted one of the check's owners (`run.deleted_at`). In real code `feature_part_boolean` registers owners `[state_name]` only, so the red team's sequence is reachable only through a tool with `report` and no `keep_state`; the infc pin `DeletedCutTest` is green on 29343be2 too. The host fake case is red there.

Red on 29343be2 → green (host fake, `tests/external/test_document_batch_fake.py`, 5 red / 6 green on the first cut; final file 21 tests green): R4-1 batch and deferred batch, R4-2 `[sweep,pad,datum]` and `[sweep,pad,pad,datum]`, R4-3 cut-delete. Infc (container): `WrittenReferenceTest` batch and deferred drop, `RepeatedCheckTest` fail on 29343be2 (`status OK`, committed), green after.

Lens round (29343be2..1542e925; Blind opus high, Edge opus high, Gap sonnet medium) patched: a later step touching a rewritten owner hid the drop (baseline), a cleared binding failed a valid batch (record dropped from the ledger), a renumbered index read as REPOINTED (`rebase_renumbered`), repeat cost (BOP skipped), the "any owner gone" guard (now `deleted_at`), repeat blame range, and the gap finder's survivors (repeatable marking of both real checks, `record_step_writes`, `broken_before`, full `suspect_steps`). Also refreshed `benchmarks/_registry/validators.yaml` (`run_mutation`, `audit_references` source hashes; same as commit 625641b2) and the source pin in `test_mutation_contract.py`.

Not patched, with reasons:
- References of an object a step creates are never audited (the baseline is the pre-batch snapshot). `[fillet Fil on Pad0, set_parameters Pad0, pad]` where a recompute drops a `Fil` edge commits. Pre-existing, same in 29343be2; a fix needs a second baseline for created objects (design change).
- A deferred batch refused by the end audit reports `tnp_audit.status = UNSUPPORTED` with no findings (they are in `text`), `failed_step` the last step. The bracket's generic failure path builds that block.
- A repeated check can fail a batch where two single calls both pass (a later step changes the base on purpose). Intended: the batch result must be valid at its end.
- Repeated checks cost O(n²) cheap reads in a long chain of sweeps/lofts.
- Design `verification-design.md` §1.4/§1.5 does not describe the deferred end audit or the repeat of result checks.

Evidence (head after the last commit): infc full 1751 OK (1 skipped; `tests/uat/run/2026-12-11-s14-8-r4-builder/full-2.log`); external export 2366 passed, 15 failed (cua_wrapper 13, py_wrapper 2, host env), 6 skipped; 5 scripts checks rc 0 (`gen_schemas --check OK`); ruff clean; `run_mcp_e2e` 29/29, `run_mcp_edge_cases` 14/14; CAP-6 timing after the baseline reads: batch/one single call 1.03 (N=4), 1.06 (N=8) (`timing-2.json`, `timing-4.json`); UAT on the rebuilt image: 4-step batch (2 primitives, cut, set_parameters) `OK`, CLEAN audit, `undo_steps` 1, one `document_undo` restored the start fingerprint, `01-batch.png` inspected (box 25 mm with the cylinder notch, tree shows `Cut`); document closed, FreeCAD running, no document open.

### Round 4 addendum (leader item: created objects)

Commit `f76f8728`. `StepRun.created_references` keeps the references of each object a step created, as the step left them (a step's `existing` set before the op tells which objects are new). The bracket adds them to `refs_before` before `post_verify` (`run_mutation(created_references=)`), and a deferred batch's end audit adds them too, so a recompute that drops an edge of a batch-created object is `SPEC_FAILED` `DROPPED` with the batch rolled back (infc `test_should_refuse_the_batch_when_a_recompute_drops_a_reference_of_a_created_object`, deferred twin; host fake pair; red on 29343be2, green after). A deferred batch refused by its own end audit now carries the real `FLAGGED` `tnp_audit` (`TnpAuditFlagged.tnp_audit`, read by the bracket's generic failure path); `failed_step` stays the last step, `suspect_steps` the range. The "not patched" item on created objects and on `UNSUPPORTED` above is closed. Accepted deviation (R4-2: only result-validity checks repeat; value-pin checks run once) stands, per the leader. Evidence at `f76f8728`: infc full 1753 OK; external 2368 passed, 15 known host failures; 5 scripts OK; e2e 29/29, edge 14/14; batch/single timing 1.05 (N=8); ruff clean.

## Round 5 (redesign, decision 45)

Base af7faebe. Commits `82862b30` (redesign), `24f2cea6` (end re-check of result checks, leader add-on), `f1388da0` (lens patches), plus the docs commit.

**Design.** With batch `recompute: true` every step runs like one single call inside the one transaction: whole-document `snapshot_references` right before the step, the step's op, whole-document read before any recompute, `document.recompute()`, the step's own `recompute_check` (once), `post_verify` (`transaction.recompute_and_verify`, shared with the bracket). The first failing step is `failed_step`; a failed block travels in `transaction.StepVerifyFailed(block)`, so status, code and audit are those of a single call. The bracket takes `verified_report` and skips its own recompute, check and post-verify; the batch block is the last step's block, and each step's own block is in its `steps[i].post_verify` (additive, absent when the step found nothing to change or the batch is deferred). `recompute: false` is a chain of deferred calls: no check per step; before a geometry-reading step the batch closes the steps since its last close through `unverified.check_members` (the check `close_unverified` uses: skips frozen and deleted members, refuses when the recompute rebuilt nothing); at the end nothing runs and the touched objects join the unverified set.

**Removed.** `run.baseline`, `written_references`, `created_references`, `recompute_checks` scheduling (`checked`, `check()`), `step_mode.repeatable` and the `repeat` kwarg of both result checks, `tnp_guard.record_step_writes`, `rebase_renumbered`, `TnpAuditFlagged`, `_refuse_flagged_references`, `_refuse_broken_recompute`, `broken_before`, `run.deleted`/`removed_bindings` accumulation, the bracket kwargs `written_references`, `created_references`, the dead `exc.tnp_audit` fallback. Added `step_mode.result_check` (marks the two result-validity checks; the batch runs them once more after the last step, leader add-on, about 25 lines).

**`suspect_steps`.** Kept only where a range carries meaning: the deferred close (`[steps since last close .. last applied]`) and the end re-check of a result check (`[owning step .. last]`). A recomputing batch names the exact step with no range.

**Accepted gap (decision 45).** A later step that degrades an earlier object without invalidating it passes unless the object is a sweep/loft/solid-result/boolean (re-checked at the end). Same as single calls. Under the default `recompute: true` a sketch must be fully constrained in the step that adds its geometry (a single `sketch_add_geometry` call has the same rule); the tool description says so. `preview_dry_run` previews a deferred batch with recompute on (pre-existing preview rule), so the preview of a deferred batch checks every step.

**Needed wording change in `quality-bar-14-8.md`.** Q2: "A failing step rolls back the whole batch and names `failed_step` = that step; no range when the batch recomputes; `detail.data.suspect_steps` only for a failed deferred close or a failed end re-check." Q4: "With `recompute: true` the batch recomputes after every step and runs that step's full post-verify (recompute check, validity, TNP audit against the references read right before the step) and re-runs the result checks after the last step. With `recompute: false` it closes the steps since the last close before a geometry-reading step and skips the rest."

**Red-team cases.** RT-1 (`[set_datum, pad]`) and RT-3 (cut by two tools, delete) were green on af7faebe and stay green (committed, fake and infc). RT-2 (`[sweep, pad, datum]`): green via the end re-check (fake `test_Should_refuse_the_batch_When_a_later_step_degrades_an_earlier_sweep`). RT-4 and RT-5: red on af7faebe, green now (fake `...a_sketch_step_follows_the_step_that_dropped_an_edge[True/False]`, `...creates_again_the_name_an_earlier_step_deleted[True/False]`; infc `test_should_refuse_the_batch_when_a_later_step_touches_the_owner_of_a_dropped_reference`, deferred twin, `test_should_commit_when_a_step_deletes_a_fillet_and_a_later_step_creates_it_again`). Old-code run of the same fake file: 9 failures.

**Tests removed or rewritten.**
- fake: `record_step_writes` x3, `rebase_renumbered`, `repeatable`-mark test: deleted (functions removed). `REPEATS` sweep test, "later step makes the sweep degenerate" with range `[first, last]` for a first-run: rewritten to exact-step and end-re-check cases. "deferred drop of an already invalid object commits": now fails like a single call (rewritten, both modes).
- infc: `RecomputeBlameTest` (range tests) rewritten to exact-step plus deferred-close range; `RepeatedCheckTest` deleted (repeat machinery gone); `EarlierCheckSurvivesTest` renamed `StepCheckTest` (one case, exact step); `WrittenReferenceTest` plants moved from `batch._refuse_broken_recompute` to `transaction.post_verify`; `FailingBatchTest` final-post-verify test now names step 2 exactly; `RecomputeTest` "no recompute between non-geometry steps" now counts post-verifies in both modes; `DeletedCutTest` boxes are offset (the cut of identical boxes empties and now fails at its own step). New: `ResultCheckAgainTest`, `NoOpStepTest`, deferred close cases.
- `test_mutation_contract.py`: capture-before-recompute pin reads `recompute_and_verify`. `validators.yaml` hashes (`run_mutation`, `audit_references`) refreshed with `benchmarks.runner._validator_src_hasher`.

**Lens round** (Blind opus high, Edge opus high, Gap sonnet medium on af7faebe..82862b30). Patched: deferred close mirrors the unverified-set close (frozen, deleted, rebuilt-nothing; Blind 1, Edge 2), close blames the last step that applied something (Edge 8), duplicate members (Blind 8), stale docs and the dead `tnp_audit` fallback (Blind 4-6, 10; Edge 10), tool description says one post-verify per step and the sketch rule (Blind 2), batch block = last step's block stated (Blind 3, Edge 4), gap tests (RT-4 range values, a passed close followed by a failure, deleted members, no-op step, step block against batch block, legal rewrite of an earlier reference, deferred close skips result checks). Not patched: Edge 3 preview of a deferred batch runs with recompute on (existing preview rule, documented); Edge 6 a batch of only no-op steps over a document that already holds an invalid object fails at its last step (same cause as any recompute); Edge 7 older commit-failure blame; Edge 9 objects a mid-batch close verified still join the unverified set (costs one extra rebuild at the next close); Blind 7 / Edge 5 cost (below); Gap 9 commit-failure index (needs a planted commit failure).

**CAP-6 (decision 43; reference COPY, headless 26.3 in the container, one session, single and batch alternating; `timing-n4.json`, `timing-n4b.json`, `timing-n8.json` in `tests/uat/run/2026-12-11-s14-8-r5-builder/`).**

| N | n | one single call (median) | batch (median) | batch / one call | pass (<= 1.2) |
|---|---|---|---|---|---|
| 4 | 3 | 2.09 s | 2.74 s | 1.31 | no |
| 4 | 5 | 2.13 s | 2.76 s | 1.30 | no |
| 8 | 3 | 2.08 s | 3.49 s | 1.68 | no |

Per extra step the batch costs about 0.19 s (one recompute, two whole-document reference reads, the audit, `verify_sketch`/`verify_shape` of the touched objects). Round 4 measured 1.03 and 1.06. The checks were not tuned. Possible savings the leader may weigh (not done): skip the bracket's own whole-document snapshot when `verified_report` is set (one per batch), reuse one snapshot as the next step's `refs_before` and the previous step's after-recompute reading. Whole-document reference reads on this 123-object copy: part of the 0.19 s; not separately profiled.

**Gates.** ruff clean; 5 scripts checks rc 0 (`gen_schemas --check OK`); external in an export: 2375 passed, 16 failed (cua_wrapper 13, py_wrapper 2, `test_uat_runner_container` 1: host environment, plan Appendix A), 6 skipped; full infc 1761 OK (1 skipped, `full-2.log`); `run_mcp_e2e` 29/29, `run_mcp_edge_cases` 14/14; UAT on the rebuilt image: 4-step batch OK, per-step `post_verify` blocks, `undo_steps` 1, one `document_undo` restored the start fingerprint (`matches_pre_op: true`), `01-batch.png` inspected (16 x 8 x 10 block, Body in the tree), `verify_state` satisfied, document closed.

### Round 5 addendum (leader item: remove redundant reads)

Commit after `8afa7720`. Each verified step leaves the references its audit read (`tnp_guard.audit_references(live_out=)`, threaded through `post_verify` and `recompute_and_verify`) as the next step's `refs_before`; the batch starts from one read; the bracket skips its own whole-document read when `verified_report` is set. Reads: 1 + 2N per batch (was 1 + 3N + 1). No check changed. Tests: `test_Should_start_each_step_from_the_references_the_previous_step_ended_in` (the reading handed to step i+1 equals a fresh reading taken at its op start; mutant "keep the first reading for every step" dies: this test and the created-owner drop test) and a read-count test. The audit reads last in `post_verify` and nothing touches the document between it and the next step, which the equality test asserts.

Profile (`profile_batch.py`, reference copy, median of 3): N=4 total 2.87 s, N=8 3.26 s. Reference reads 0.56 s (9 reads) and 1.08 s (17 reads), about 0.06 s each; post-verify excluding its audit read about 0.05 s per step; recompute and the step checks about 0; the rest (gate, snapshot, fingerprint, commit, ops) about 2.2 s and does not grow with N. So the per-step cost is almost all whole-document reference reads.
CAP-6 after the change (batch / one call): N=4 n=5: 1.22 and 1.16 (two runs); N=8 n=3: 1.40. The single-call baseline drifted from 2.09 s to 2.38 s between sessions, so compare within a run.
Not done (changes what is read, so the leader decides): read `refs_written` only for the touched owners and take the rest from `refs_before`.

### Round 5 fix round (redteam-14-8c)

RT-6 (high): a deferred batch with a geometry-reading step closes the old unverified set before step 0 and cleared it, so an old member that a later non-geometry step degraded was never graded again; the chain of deferred calls clears it at the geometry-reading call, after the earlier edits. The batch now remembers the names that close cleared and grades them at its first inline close (`cleared` seeds `members`; the close runs only after a step applied). Host fake test and infc test (planted `verify_shape` on `Pad`, which FreeCAD keeps valid) red on `18e8128e`, green now. A failed batch rolls the document back to the state the start close verified, so the set stays cleared (not an error). RT-7 (low): a delete step frees the Names of its whole delete plan (`features._delete_plan`, so a Body's members too) in `find_name_collision`; falls back to the listed Names when the plan cannot be made. Host and infc test red before. Evidence: infc full 1766 OK; external 2380 passed, the 16 known host failures; ruff and 5 scripts OK. The container image was not rebuilt (the verifier owns it).

### Round 5 last round (verify-14-8 observations 1, 2, 4, 5)

- F2b: host fake `test_Should_flag_a_reference_a_recompute_made_and_a_later_recompute_dropped`: the first recompute makes `Sk2.ExternalGeometry` appear, the second drops an edge. A baseline read before step 0's recompute (mutant: hand on the pre-recompute reading) lacks the reference and commits `OK`; the test fails on it. The equality test already pinned the reading; this one pins the verdict.
- F9: infc `test_should_not_rebuild_the_document_when_a_deferred_batch_has_no_geometry_step` (an object never recomputed keeps `Touched` through the batch; mutant: close before every step, dies) and its twin that a geometry step does rebuild it.
- Obs 1: after the final recompute, each step result's `feature_state`/`sketch_state` is replaced by the object's entry in `states` (`batch._fill_step_states`); a deferred batch keeps the unreadable placeholder. Test red before.
- Obs 2: a failed batch reports what the applied steps touched in `mutation.touched` (was `[]`). Test red before. The audit line of the failed bracket still carries the empty list.
- Evidence: infc full 1770 OK; external 2381 passed + the 16 known host failures; ruff and 5 scripts OK.

### Round 5 fix: unproven snapshot rollback in a document with a Body

Cause: `shim.properties_snapshot` read `_ElementMapVersion`; a reopened Body reads it empty (`'15.70200.5'` before, `''` after, also after a recompute), so the property half of the snapshot-restore proof failed (`Body`, `Body2` the only differing keys). Pre-existing: a deferred single call with an unproven abort fails the same way in a document with bodies. The property is now skipped (FreeCAD writes it, never an edit) and the docstring no longer says a mismatch costs only time. Tests (infc `SnapshotProofWithBodiesTest`, red on `9d6d7747`): the batch `[delete Blk, recreate Blk, failing step]` and a deferred single call with the abort planted prove via snapshot with a Body present; a user property edited after the restore still fails the proof (`SPEC_FAILED`, not proven).

### Speed round part 1: read written references for the touched objects only

`transaction._written_references`: the reading of what an op left covers the objects the op reported; every other owner is taken from the baseline read before the op (nothing but the op runs between). Used by `recompute_and_verify`, so single calls get it too; full infc (1776) is green. A write the op makes to an object it did not report is graded against the old value and refused (host test `...did_not_report`, red before). Mutant "take every owner from the baseline" kills 4 host tests (a step's own legal write is then refused); RT-1 and RT-4 stay refused under it, since a recompute-time drop differs from the baseline either way. Headless CAP-6 (n=5): N=4 1.12, N=8 1.23 (was 1.22/1.40). Profile N=8: reference reads 1.08 s to 0.61 s (17 reads); recompute plus checks about 0.02 s; post-verify including its audit read 0.58 s; the fixed part (gate, snapshot, ops, commit) is the rest and did not move.

### Speed round part 2: live profile (GUI, 26.3 container, in-memory timers, nothing shipped)

Method: `script_exec` wrapped the loaded modules with `perf_counter` timers (no file or image change); `live_profile.py` alternated one `sketch_create`, a 4-step and an 8-step batch through the MCP proxy on the reference copy, medians of 3-5. Wall: N=1 2.66-2.77 s, N=4 2.99-3.13 s, N=8 3.08-3.47 s, so about 0.09 s per extra step (the 0.246 s of the earlier run was not reproduced; the single-call baseline also moved 2.2 to 2.8 s between sessions).
Where the time goes (N=8, medians): bracket 2.95 s, of which `saveCopy` of the snapshot 2.25 s (N=1: 2.36 of 2.52 s), so the fixed part is the snapshot; per step 0.07-0.08 s: reference reads 0.035 s each (`refs_read` 0.55 s for 17 reads), audit grading and the validity sweep about 0.03 s, `verify_sketch`/`verify_shape` about 0.002 s, recompute plus the viewprovider update plus the step checks about 0.01 s. No GUI-only per-step cost was found: the recompute is not the gap. Outside the bracket (`invoke` minus bracket) 0.1 s; transport 0.03 s.
Removable without changing a check: nothing found. Candidates that change what is read or the proof design (leader's call): skip or defer the `saveCopy` snapshot (the AD-5 rollback fallback, 75-85% of a call); read fewer references per step (the audit grades every reference of the document, 326 entries here, each step).
