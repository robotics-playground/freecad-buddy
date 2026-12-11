# Story 14.8: third red team (after the round 5 redesign)

Target: `18e8128e`. Redesign diff `af7faebe...18e8128e` first, then the Story diff `6c3425a7...18e8128e`.
Contract: AD-36, AD-5, AD-17; `verification-design.md` §1.5; `mcp-tools-design.md` §3.10; decision 45.

## How the reproductions ran

- Own export: `git archive 18e8128e` into the scratchpad (`rt-14-8c`), removed after the run.
- Host pytest: `uv run --project <repo> --no-sync python -m pytest`, `PYTHONPATH=<export>/src:<script dir>`.
- Host fake: `harness.py` of the earlier red teams (fake `App.Document`; batch, step mode, bracket,
  `post_verify`, `check_members`, `close_unverified` and the audit decision logic run as shipped).
- Scripts: `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-freecad-buddy--bmad-output-implementation-artifacts/537b3d33-b698-46a0-b2d0-d75fd0ec2249/scratchpad/rt3/`
  (`test_rt8c.py`, `test_rt8c_names.py`, `harness.py`).
- Export's own host tests: `test_document_batch_fake.py`, `test_mutation_contract.py` and the other
  batch files: 138 passed.
- No FreeCAD, no Docker, no `fcb-desktop`.

## Earlier findings

| Finding | Result on `18e8128e` |
| --- | --- |
| RT-1 `[set_datum, pad]` | `SPEC_FAILED`, `Fillet.Base DROPPED`. Holds. |
| RT-1b deferred `[set_datum, pad]` | `SPEC_FAILED` at the inline close. Holds. |
| RT-2 `[sweep, pad, datum]`, check marked `result_check` | `RECOMPUTE_ERROR` `sweep.degenerate`, `failed_step` 0, `suspect_steps` [0, 2]. Holds. With an unmarked check the batch commits: accepted gap, and a chain of single calls also commits. |
| RT-3 cut by two tools, then delete | Export test `test_Should_commit_When_a_cut_by_two_tools_is_deleted_by_a_later_step` green. The first red team's fake fails at step 0 only because its `Part::Cut` has no `Shape` (harness limit, not a defect). Holds. |
| RT-4 `[datum, pad, add_geometry Sk2]` | `SPEC_FAILED FLAGGED ['DROPPED']` with `recompute` true and false. Holds. |
| RT-5 `[delete F, fillet F]` | `OK`, no finding. Holds. |
| Step-mode leak after a raising step | `step_mode.active()` is `None`, `rolled_back` true. Holds. |

## Reproduced

### RT-6 — high — Q4 — a deferred batch checks the old unverified objects before its own edits, so it commits a step that the same deferred calls refuse

Where:
- `src/freecad_buddy/usecases/batch.py:266` — a deferred batch with any geometry-reading step closes
  the whole unverified set before the gate, so before step 0:
  ```python
  if batch_closes_set(steps, recompute):
  ```
- `src/freecad_buddy/usecases/batch.py:306` and `:492` — the inline close before a later
  geometry-reading step grades only the objects the batch's own steps touched:
  ```python
  if members and unverified.reads_geometry(tool):
  present = unverified.unfrozen_members(document, members)
  ```
- A chain of deferred calls closes the set only at the geometry-reading call
  (`unverified.close_before_gate`, `needs_close`), so it grades the old members after the earlier
  deferred edits (`unverified.py:78`).

Mechanism: an object `P` is in the unverified set before the batch. `P` is built from sketch `S`.
Step 0 (`sketch_set_datum` on `S`, reads no geometry) degrades `P`: `P.isValid()` stays true but
`verify_shape(P)` fails. Step 1 (`feature_pad`, reads geometry) triggers the inline close of `[S]`
only. `P` was graded before step 0 and was cleared from the set, so no check sees the damage.

Reproduction (`test_rt8c.py`; fake `verify_shape` fails on `P` once the datum moved):
```
RT6 chain: OK RECOMPUTE_ERROR unverified.close_failed X exists: False set: ['P', 'S']
RT6 batch: OK X exists: True datum moved: True set: ['S', 'X']
```
The chain refuses the pad and keeps `P` in the set. The batch commits the pad and drops `P` from
the set for good, so no later close grades it. This is not the accepted gap of decision 45: the same
calls as a chain refuse it.

Scope: `recompute: false` only, a non-empty unverified set before the batch, an old member that no
step touches but a non-geometry step degrades, and a later geometry-reading step. A recomputing batch
is equal to a chain (the first single call also closes the set before its edit).

Fix direction: put the members the start close cleared into the batch's `members` (with `since` = 0),
so the first inline close grades them again after the earlier steps. Or keep them in the registry set
when the batch commits. Host test: the two cases above (chain refuses, batch must not be `OK`).
Infc test: an unverified `Part::Extrusion` of sketch `S`, then deferred batch
`[sketch_set_datum on S that makes the profile self-intersect, feature_pad]`; the batch must fail or
keep the extrusion in the unverified set.

### RT-7 — low — Q3 — a deleted Body does not free the Names of its members for a later step

Where: `src/freecad_buddy/usecases/batch.py:200` frees only the Names in the delete step's
`objects`. `document_object_delete` also deletes Body members and dependents
(`features.py`, `_delete_plan`).

Reproduction (`test_rt8c_names.py`):
```
RT7 INVALID_INPUT {'code': 'batch.name_collision', 'message': "step 1 (feature_part_primitive) creates 'Pad', but the document already holds an object with that Name: ...", 'data': {'started': False, 'step': 1}}
```
Steps `[delete Body, feature_part_primitive Pad]`, where `Pad` is a member of `Body`. Two single calls
pass. The batch is refused before it starts. Nothing is applied, and Q3 allows the refusal ("already
an object Name"), so this is low. Fix direction: free the names of the delete plan, or say in the tool
description that only the listed objects free their Names.

## Checked, no defect found

- Handed-on baseline (recompute true): `post_verify` runs the audit on every return and, on a pass,
  as its last read (`transaction.py`, `tnp_audit = audit()`). `audit_references` fills `live_out` from
  a fresh `snapshot_references` and never edits those records afterwards. Between that read and the
  next op only reads run: the step's `report`, `_wire_block`, the next tool's precheck. A no-op step
  (`feature_set_expression` with nothing to change) calls no `apply_step` and leaves the baseline,
  which is right because nothing changed. The end re-check runs after the last verify and before
  commit and only reads.
- Step-to-single-call parity (recompute true): `apply_step` passes the same `touched`, `deleted`
  (filled by the precheck before it is frozen), `removed_bindings` and `recompute_check` that
  `run_mutation` gets in a single call. No step tool branches on `recompute` outside
  `_feature_mutation`/`_sketch_mutation`. Every step tool schema has `additionalProperties: false`;
  the only extra keyword, `audit_sink`, is unused in step mode.
- `failed_step`: a step exception, a `StepVerifyFailed`, a `RecomputeFailure` from a step check and an
  end re-check failure each append the exact index once. An inline close appends the last applied
  step and pops it on a pass.
- Rollback after a late failure: recompute true uses `(object_state, properties_snapshot)`; deferred
  gets the properties added by the bracket. `_object_state` reads `OutList`, so an object restored
  without its expression dependency fails the proof and goes to the snapshot restore (not a false proof).
- Deleted-then-recreated: `_deleted_later` uses the latest `deleted_at`; checks and reports of the
  first object are skipped, the second runs.
- Step-mode leak: `running()` resets the context variable in `finally`. The GUI executor
  (`gui_addon/pump.py`, `_running` queue) defers a bridge call posted while another runs, so no
  second call can run inside a step on the main thread.
- Lock (Q8): step tools reach the registry only through `HeldRegistry.with_document`; no step tool
  calls any other registry method. `close_before_gate` and `record_result` run under the lock as in a
  single call.
- Audit pairs: one approval line, one before/after pair from `run_mutation`; refusals before the gate
  carry no mutation block, so the adapter writes their lines, as for a single call.

## Not reproduced (FreeCAD only; low until an infc test shows them)

- Probe document inside the batch transaction: `shim.probe_object` (`features.py:1750`, fillet and
  chamfer precheck) opens and closes a scratch document. In a batch the precheck runs inside the open
  transaction (`step_mode.py:120`); a single call runs it before. If closing the scratch document ends
  the application transaction, the batch gets two undo steps or a partial abort. Infc test to add:
  `[pad, fillet, pad]` gives `undo_steps` 1 and one `document_undo` restores the start fingerprint;
  `[pad, fillet, failing pad]` gives `rollback_proven` `rolled_back_verified` (not `rolled_back_via_snapshot`).
- Abort of a deleted-then-recreated object: `transaction.py:884-891` builds `restored` from Names
  missing before the abort, so the original object under a re-used Name is not relinked. The proof
  then goes to the snapshot restore (slower, still correct). Infc test to add: `[delete Pad bound by
  expression to a VarSet, create Pad again, failing step]`; expect `rolled_back_verified` (not `rolled_back_via_snapshot`).
- RT-6 in real FreeCAD: the infc test named under RT-6.

## Verdict

**FAIL.** RT-6 is high: a `recompute: false` batch commits a step that the same deferred calls refuse,
and it removes a degraded object from the unverified set. The recomputing path is as strict as a chain
of single calls or stricter in every case checked. RT-1 to RT-5 hold.
