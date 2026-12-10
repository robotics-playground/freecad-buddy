# Build 14.7a: recompute:false edits, the unverified set and the automatic close

Branch `feat/gui-responsiveness-14-7` from f57cd343. Contract: AD-5, AD-17, AD-28. Spec: `spec-14-7a-recompute-false-unverified-close.md`. Story 14.7b (stale warnings) is separate.

## Change

- `usecases/shim.py`: `is_frozen` (`getStatusString() == "Freezed"`), `frozen_objects`.
- `usecases/documents.py`: `DocumentRegistry` owns the set per handle (`unverified`, `mark_unverified`, `clear_unverified`, `set_unverified`, `reseed_unverified`); seed on `document_open` and on adopt in `document_list`; re-seed in `document_undo`; close in `document_recompute`; `unverified` and `frozen` in both results. One `recompute_error_state(obj)` (frozen is not an error) replaces the private copy in `usecases/verify.py` (that copy is deleted; both former copies now share one predicate).
- `usecases/unverified.py` (new): `READS_GEOMETRY` table, `needs_close`, `close_unverified`, `record_result`.
- `usecases/transaction.py`: `run_mutation(recompute=...)`. Deferred bracket: no recompute, no `post_verify`, `_deferred_block()` (`deferred: true`); failed deferred edit aborts without recompute; digest-equality proof; snapshot-restore path skips its recompute too; commit-failed path skips recompute.
- `usecases/features.py`, `usecases/sketches.py`: `recompute` on every typed tool; close before `gate_mutation` in `_feature_mutation` / `_sketch_mutation`; deferred edits report `feature_state` / `sketch_state` as unreadable (the object may predate the edit).
- `usecases/script_exec.py`: close before a recomputing script; `unverified` and `frozen` in the result; a `recompute: false` script joins its Touched objects to the set.
- `usecases/verify.py`: close before `verify_sketch` and `verify_recompute`. `usecases/preview.py`: the TempDoc copy gets the live set, not a fresh Touched seed.
- `hosts/tool_catalog.py`: `recompute` in the schema of every typed mutating tool. `contracts/mutation.py` + regenerated `mutation.schema.json`: additive `deferred`, `unverified`, `frozen` (still `fcb.mutation/2`; `retained/` untouched).

## Reads-geometry table (26 tools, not 24)

True: `sketch_create` (`face` attaches to a face), `sketch_add_external_geometry` (projects an edge), `feature_datum` (attach to face/edge), `feature_pad` / `feature_pocket` (`up_to_face`), `feature_revolve` (axis can be an edge), `feature_loft` (section shapes), `feature_sweep` (spine edge), `feature_hole` (sketch on a face), `feature_fillet` / `feature_chamfer` (base edges; the op also recomputes inside, retro A4), `feature_pattern` (direction/axis edge), `feature_mirror` (plane can be a face), `feature_part_boolean` (input shapes).
False: `sketch_add_geometry`, `sketch_add_constraint`, `sketch_remove_geometry`, `sketch_remove_constraint`, `sketch_set_datum`, `sketch_toggle_construction`, `feature_body_create`, `feature_parameters_define`, `feature_part_primitive` (write by name), `feature_set_parameters`, `feature_set_expression`, `document_object_delete` (code read: no shape read in precheck or op; value read-back is the skipped `recompute_check`).
Tradeoff for the leader: per-tool, not per-form, so a sketch then pad chain closes before each geometry tool.

## Evidence

| Check | Result |
|-------|--------|
| ruff (src, my tests) | clean; formatter noise in untouched hunks reverted |
| check_imports, check_status_vocab, check_provenance, check_skill_shape, `gen_schemas --check` | OK |
| New infc `tests/infc/test_unverified_close.py` (container, FreeCAD 26.3) | 22 pass (deferred block, CAP-5 one close, failing close refusal at every site, failed deferred edit digest-equal rollback, A4 deferred fillet rollback, undo re-seed, open seed, frozen fixture, preview, sketch deferred) |
| Full infc, container | 1626 tests, OK (1 skipped) |
| External in export of the working tree | 2243 passed, 16 failed, 6 skipped. 16 = host-environment (`test_fcb_cua_wrapper` 13, `test_fcb_py_wrapper` 2, `test_uat_runner_container` 1; Appendix A). rpc_client and parameters_contract pass in the export |
| `run_mcp_e2e.py` / `run_mcp_edge_cases.py` | 29/29, 14/14 |
| Validators (`benchmarks/_registry/validators.yaml`) | `assertions`, `audit_references`, `fingerprint`, `run_mutation`, `verify_sketch`: `score_g2_infc.py` in the container (a copy of the tree under `tests/uat/run/.../repo`, file copied back). `verify_shape`: `score_verify_shape.py` in the container (11/11). `spec_assertions`: `score_g3_replay.py --leg 26.3` via `fcb-py` (10/10, 14 controls). Hash refreshed only by the scorers. `run_mutation` and `fingerprint` have no driveable planted case: scorers recorded the hash with `not_scored`, as before |

## UAT (container, FreeCAD 26.3, raw MCP client on `http://127.0.0.1:18765/mcp`)

The host MCP tool wrapper does not know `recompute` (stale tool cache), so `tests/uat/run/2026-12-10-s14-7-uat/mcpcall.py` calls the proxy directly.
- Three `recompute:false` primitives (`deferred: true`, `unverified` grows), then a recomputing box: undo list `['buddy: part box BoxD', 'close unverified', 'buddy: part sphere SphC', 'buddy: part cylinder CylB', 'buddy: part box BoxA']`: exactly one close entry before the recomputing edit. Repeated on the final build.
- Broken `BoxE`, recomputing edit: `RECOMPUTE_ERROR`, `unverified.close_failed`, `detail.data.started: false`, `BoxF` never created; `verify_recompute` same refusal.
- Failing deferred `feature_set_expression` (cycle): `rolled_back_verified`, before and after digest equal (`31a969f7...`).
- Screenshot `tests/uat/run/2026-12-10-s14-7-uat/01-failed-close.png` inspected: tree BoxA..BoxE, BoxE red error mark, BoxF absent. `verify_state` for the BoxE tree item: `satisfied`.
- Container left running, FreeCAD started, no document open.

## Mismatches with docs (not edited)

1. A failing close leaves NO undo entry: FreeCAD books a transaction lazily, so a recompute that records no property change creates no step (`Document.cpp:290-293,455-482`). AD-5 and data-contracts §3 say the entry stays. The refusal states that the close ran and failed. A passing close does leave its entry.
2. A frozen object left `Touched` is cleared to `Up-to-date` by a whole-document recompute on 26.3 (probe: Touched before, Up-to-date after, `Freezed` kept, not rebuilt). So the frozen guard in the error sweep is not reached after a recompute. It still matters before one (`touched_objects`, seed, the close), and is tested on the real fixture. Decision 7 premise is narrower than written.
3. 26 typed mutating tools, not 24; the table lives in `usecases/unverified.py` (usecases cannot import `hosts/`), not `tool_catalog.py`.
4. Third copy of the dirty-state set: `usecases/screenshot.py:161` `_DIRTY_STATES`. Not frozen-aware. Not changed here.
5. `document_recompute` on a failing close reports the failing members through its existing `recompute.failed_objects` error (mcp-tools-design §1.4 says "reports the result"), not `unverified.close_failed`.
6. `skills/` do not mention `recompute: false` or the refusal.

## Review ledger (Blind opus high, Edge opus high, Gap sonnet medium)

Patched: set read after a snapshot-restore rebind (pass the returned document); `_prove_rollback` recomputed in the restore path of a deferred edit; commit-failed path recomputed; unhashable-commit deferred edit never joined the set; raw exception from the close; `feature_state` of a deferred edit read a stale shape; `_prune_closed` leaked set entries; refusal lacked `frozen`; `error` type in `document_recompute`; refusal text on undo; schema text omitted that flagged tools close first; import order; test gaps (every tool takes and forwards `recompute`, sketch deferred branch, preview with a deferred set, release and set edits, constant instead of copied literal).
Rejected: `recompute_clean: true` on a deferred block (AD-5 requires it); `document_recompute` code (contract text); `script_exec recompute:false` no close (AD-5 closes only a recomputing script); read-only verifiers write an undo entry (decision 4); frozen members stay in the set (AD-5); private helper alias (hash-pin precedent in `script_exec.py`); `document_undo` runs no close (AD-5).
Deferred to the leader / 14.7b: stale reads by `export_*`, `verify_shape`, `query_*` (14.7b); close commits before the confirm gate refuses an unauthorized call; preview token digest vs a close that rebuilds; `recompute:false` carried into a preview copy; `set_expression` reading an unverified member via an expression; `touched` count in `document_recompute`.

## Smell check

Long Parameter List: `_feature_mutation` gains `recompute` (already 12 parameters; pre-existing). Duplicated Code: 26 call sites forward one flag (accepted; test pins it). No dead code left.

## Round 2 (commit 4961019c and the follow-up)

Leader items: (1) `preview_dry_run` closes the live set first when the apply would, so the token fingerprint equals the apply's post-close fingerprint (test: deferred pad, preview, confirm applies; a change between preview and confirm refuses; a failing close refuses the preview; mutant with the close removed fails 3 tests). (2) A `recompute: false` op is previewed with its recompute on; the token digest still covers the deferred arguments (`confirm.preview_exemption.args`); test: deferred pad previews 500 mm3 and the deferred confirm applies. (3) `feature_set_expression` is True: its precheck evaluates arbitrary text (`features.py:3605,3678`, `evalExpression`), which can read a Shape value.

Round-2 lenses (Blind opus high, Edge opus high, Gap sonnet medium) on f57cd343..4961019c:
Patched: `feature_set_parameters` True (AttachmentOffset / MapReversed re-read the support shape, `AttachExtension.cpp:459-462`); `feature_body_create` True (`base_feature` reads the Shape); preview description says it first settles unverified edits; preview of a deferred op that reads no geometry measures `before` from the rebuilt copy and gives the copy an empty set (test: delta is the box only, 1000 mm3); the forwarding test is now an AST check that each tool hands its own `recompute` to a bracket entry point (mutant with `recompute=True` in `feature_loft` fails it); the full reads-geometry set is pinned in the test; `document_list` seed test; Arrange/Act/Assert phases split.
Rejected / accepted: `document_undo` runs no close and drops rebuilt members without a check (AD-5 text); `document_recompute` keeps `recompute.failed_objects` (mcp-tools-design §1.4 "reports the result"); close before the confirm gate (AD-5 order, leader accepted); failed close adds one undo entry only if the recompute changed a property (see mismatch 1); `recompute_check` hooks do not run for deferred edits (AD-5: no check until the close; accepted risk); a not-yet-constrained deferred sketch makes the close fail (AD-5 full post-verify); frozen-and-in-error object (`is_frozen` reads the error text first); `script_exec recompute:false` reads stale shapes (AD-5 closes only a recomputing script); `verify_shape` run id unchanged (the scorer names runs by date and counter).
Tradeoff for the leader: `feature_set_parameters`, `feature_set_expression` and `feature_body_create` are now True, so a chain of deferred VarSet edits closes the set before each one; the CAP-5 saving then needs a per-form flag (leader decision).

## Round 3 (commits 257d98d3 and the follow-up)

Triage `triage-14-7a-r3.md`. Every row red on ff23133d, green after (infc `tests/infc/test_unverified_close.py`):

| Row | Fix | Red on ff23133d | Test |
|-----|-----|-----------------|------|
| R3-1 | the close fails when a non-frozen member is still `Touched` after its recompute (`unverified._still_touched`); member stays in the set | red | `StillTouchedTest` (`RecomputesFrozen`) |
| R3-2 | `shim.touch_objects` marks the objects a deferred op reports, so a save carries the flag and the reopen seeds them; after reopen the next recomputing edit closes it | red | `DeferredFilletReopenTest` |
| R3-3 | deferred bracket reads every property back (`transaction._with_properties`, `shim.properties_snapshot`; linked objects by `Name`; shapes, materials, python objects skipped) | red | `DeferredPropertyRollbackTest` (`rolled_back_via_snapshot`, Label restored) |
| R3-4 | the preview closes nothing on the live document; its copy closes; token binds the live pre-close digest; the apply reads that digest before its close and the gate compares the token with it (`confirm.gate_mutation(token_digest=...)`, `unverified.close_before_gate`) | red | `PreviewTest` (live undo list, set and Touched flag unchanged; confirm applies; change refuses) |
| R3-5 | none needed | green (mutant M1b dies) | `GateOrderTest` |
| R3-6 | none needed | green (mutants M2, M6 die) | `PadFixtureTest` |
| R3-7 | `shim.is_frozen` in `preview._error_sweep`, `screenshot._document_is_dirty`, the boolean input check | red | `FrozenTouchedTest` (sweep and boolean; boolean mutant dies) |

O1 behaviour (stated): after a failed deferred edit, every unfrozen object left `Touched` rejoins the set (`record_result`), including one that was Touched before the edit. Test: `test_should_rejoin_a_restored_touched_object_to_the_set_when_a_deferred_edit_rolls_back`. Refusal `detail.objects` lists at most 20 names; `data.objects` lists all.

Round-3 lenses (Blind opus high, Edge opus high, Gap sonnet medium) on ff23133d..257d98d3. Patched: link properties read by name; materials and python objects skipped; token digest read only when a confirm is present, and an unreadable pre-close state with a confirm is a refusal; preview reads its set under one lock; preview description; a second `_still_touched` outside the try removed; boolean frozen test; rollback test tightened; rejoin test; reopen-then-close test; `addCleanup`; formatter noise in `sketches.py` reverted again (never run the formatter on that file).
Not fixed: a deferred no-geometry edit between preview and confirm is not refused (the token binds the shape digest only, as before this story); preview of a document with `RecomputesFrozen` returns a token the apply refuses; a refused apply (bad token) still commits the close first (AD-5 order, leader accepted); `properties_snapshot` cost on a large document is unmeasured; `touch()` failures are swallowed; approval audit line names the post-close digest, not the token digest.
