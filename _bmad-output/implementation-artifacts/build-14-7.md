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
