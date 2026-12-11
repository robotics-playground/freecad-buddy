# Story 14.8: red team

Target: `6c3425a7...29343be2` (branch `feat/gui-responsiveness-14-8`), redesign `08759fbb` first.
Method: `bmad-code-review` adversarial pass, one reviewer. Quality bar `quality-bar-14-8.md`.
Known items in `build-14-8.md` ("Not patched, with reasons") and `review-ledger-14-8.md` are not
reported again.

## How the reproductions ran

- Export: `git archive 29343be2` into the scratchpad. Host pytest:
  `PYTHONPATH=<export>/src:<scripts> uv run --project <repo> --no-sync python -m pytest -s test_rt.py`.
  `batch.__file__` was checked: it resolves to the export, not the repo.
- Harness (`<scratchpad>/rtscripts/harness.py`): a fake `App.Document` (objects, `recompute()`
  callbacks, `openTransaction`/`commitTransaction`/`abortTransaction` that restore a deep copy).
  These run as shipped: `batch.document_batch`, `step_mode`, `features._feature_mutation` (the
  step seam), `transaction.run_mutation`/`_bracket`/`post_verify`, `unverified.close_unverified`,
  and the TNP decision logic in `tnp_guard.audit_references` / `_reference_findings` /
  `_grade_record`. Stubbed: `fingerprint`, `saveCopy` settings, `snapshot_references` (reads the
  fake's reference table), and the per-entry geometric helpers (`_grade_resolution`,
  `_live_element`, `_axis_shifts`, `_grade_ancestry` returns PASS). The confirm gate and
  `record_result` are no-ops.
- FreeCAD fact the fake models: a recompute rewrites stored references. `GeoFeature::onChanged`
  of the shape calls `updateElementReference()`, which calls
  `PropertyLinkBase::updateElementReferences(this, reset)` (`docs/references/FreeCAD/src/App/GeoFeature.cpp:249-279`).
  That is why the bracket reads `refs_written` before its recompute.

## Reproduced

### RT-1 — high — Q1 — a batch commits a reference drop that the same edit as a single call fails

Where:
- `src/freecad_buddy/usecases/batch.py:303-305` — the batch recomputes inside its op, before a
  geometry-reading step:
  ```python
  if stale and unverified.reads_geometry(tool):
      try:
          batch_document.recompute()
  ```
- `src/freecad_buddy/usecases/transaction.py:777-782` — the bracket reads the "op-written"
  references once, after the whole op, so after those recomputes:
  ```python
  touched = list(op(document) or [])
  # Read the references the op leaves behind before recompute runs, ...
  refs_written = tnp_guard.snapshot_references(document)
  ```
- `src/freecad_buddy/usecases/tnp_guard.py:1050-1052` — a live reference equal to `written` is
  "intended": the entry-count check is skipped and entries are graded against `written`:
  ```python
  intended = written is not None and _entry_values(live) == _entry_values(written)
  if intended:
      return findings + _grade_entries(doc, record, written, live)
  ```

So any reference that FreeCAD rewrote at an in-between recompute (a dropped or re-pointed entry
of a fillet, chamfer, pattern, attachment) is read as "what the op wrote" and passes. The design
says the opposite: `verification-design.md` §1.5 `batch_op` calls
`read_written_references(doc, names)  # §3.2: before any recompute` per step.

Reproduction (`test_rt.py`, `test_rt1_*`): document `Pad0`, `Fillet`, `Sk`;
`Fillet.Base -> Pad0 [Edge1, Edge2, Edge3]`. Step `sketch_set_datum Sk` moves a datum; the next
recompute rewrites `Fillet.Base` to `[Edge1, Edge2]`.

```
SINGLE  SPEC_FAILED FLAGGED {'DROPPED': 1}        # run_mutation(set_datum) alone
BATCH-1 SPEC_FAILED FLAGGED {'DROPPED': 1}        # batch [set_datum]
BATCH-2 OK CLEAN {'PASS': 2} Fillet.Base now ['Edge1', 'Edge2'] recomputes 2
                                                  # batch [set_datum, feature_pad Pad2]
```

Adding one unrelated geometry-reading step after the edit turns a `FLAGGED` drop into a committed
`OK` with a `CLEAN` audit.

RT-1b (same root cause, `recompute: false`), `test_rt1b_*`: the batch does no audit, and the
later close of the unverified set takes its baseline after the in-between recompute already
dropped the entry.

```
RT1b single+close: RECOMPUTE_ERROR the close of the unverified set ran and failed: TNP audit flagged 1 reference(s): Fillet.B...
RT1b batch: OK close: None ['Edge1', 'Edge2']
```

Fix direction: read the references each step wrote right after its op and before the next
in-between recompute, and pass the union to the bracket as `refs_written` (as §1.5 shows). The
in-between recompute itself also needs an audit against `refs_before`, or a drop it causes stays
"intended". Infc test to add: Body with `Pad0` from a sketch and a `Fillet` on 3 edges; batch
`[sketch_set_datum on Pad0's sketch that removes a filleted edge, feature_pad on another sketch]`
must not be `OK` with a `CLEAN` audit; the single `sketch_set_datum` call is the control.

### RT-2 — medium — Q1 — an unrelated geometry step switches off a later check of an earlier step

Where: `src/freecad_buddy/usecases/batch.py:276-296` (`checked`; each check runs once) and
`:318-319`:
```python
if recompute:
    check(batch_document, index - 1)
```
The docstring at `:280-283` says "a later step that rewrites the same value cannot fail it: such a
step reads geometry and recomputes first". That is false for steps that read no geometry and still
change what an earlier feature is built from: `sketch_set_datum`, `sketch_add_geometry`,
`sketch_remove_geometry`, `sketch_add_constraint`, `feature_parameters_define`
(`unverified.py` `READS_GEOMETRY` = False for all).

Reproduction (`test_rt2_*`): sweep `S` with a check that fails when `S` is degenerate; a datum
change makes the rebuilt `S` degenerate.

```
RT2 [sweep, datum]       RECOMPUTE_ERROR {'code': 'sweep.degenerate', ..., 'data': {'suspect_steps': [0, 1]}}
RT2 [sweep, pad, datum]  OK S degenerate: True failed_step None undo 1
```

The same edits are refused or committed depending on an unrelated `feature_pad` in between. In
FreeCAD `post_verify` does not catch this case: `features.py:1039-1041` says FreeCAD reports a
degenerate sweep or loft as up to date, which is why `_solid_result_check` exists. Rated medium,
not high: a chain of single calls commits it too (the `sketch_set_datum` call never runs the sweep
check). The round-2 design (all checks at the final recompute) caught it, so `08759fbb` is a
regression for this order. Fix direction: run every not-deleted check again at the final
recompute too (keep the in-between run for blame), or treat a step whose op changed an input of a
checked owner as "touching" it. Infc test to add: `[feature_sweep S, feature_pad P2 (other
sketch), sketch_set_datum on S's profile so the sweep is degenerate]` must not be `OK`.

### RT-3 — medium — Q1/Q2 — a cut by several tools, then a delete of the cut, fails on a missing object

Where: `batch.py:380-386` `_deleted_later` needs every owner deleted; a report tool's owners are
everything it touched (`step_mode.py:113`), and a cut by several tools touches
`[B, B_tools]` (`features.py:4576`). Deleting `B` leaves `B_tools` (an input, not a dependent), so
the check runs, and `_part_boolean_result_check` (`features.py:4492-4493`) does
`result = document.getObject(name)` then `result.State` on `None`.

Reproduction (`test_rt3_*`, the real `features._part_boolean_result_check`):
```
RT3 SPEC_FAILED 0 {'code': 'mutation.spec_failed', 'message': "AttributeError: 'NoneType' object has no attribute 'State'", 'data': {'suspect_steps': [0, 1]}}
```
A valid batch is refused, blamed on step 0, with a Python error as the message. The rollback is
clean. Fix direction: skip a check whose own object (`state_name`, or the step's first touched
name) a later step deleted.

## Checked, no defect found

- Q3 leak: a step that raises `KeyError` mid-batch: `SPEC_FAILED`, `failed_step` 1,
  `rolled_back` true, `step_mode.active()` is `None` after (`test_q3_*`). `running()` resets in
  `finally` (`step_mode.py:69-76`). `document_batch` is not in `READS_GEOMETRY`, so a nested batch
  is refused before start. No step tool calls another typed tool (grep). The GUI pump refuses
  re-entry (`pump.py:50`, `_running`), so no queued call runs inside a step.
- Q4 deadlock: in `features.py` and `sketches.py` the only registry calls are `with_document`
  (served by `HeldRegistry`) and `rebind` (non-step branch only). All 26 step schemas set
  `additionalProperties: false`, and every schema key is a parameter of its function.
- Q5: every creating op checks `obj.Name != name` after `addObject` and raises, so a missed
  collision is a clean rollback, never a silent rename (`features.py:285-287`, `2357-2359`,
  `3328-3330`, `sketches.py:738-740`). The known gaps (Labels, implicit VarSet, delete closure)
  stay as listed in `build-14-8.md`.

## Not reproduced (FreeCAD only; low until an infc test shows them)

- Probe document inside the batch transaction: a dress-up precheck calls `shim.probe_object`,
  which opens and closes a hidden temp document (`shim.py:195-213`). A single call runs the
  precheck before `openTransaction`; a batch runs it inside the open transaction. Infc test:
  batch `[feature_pad, feature_fillet]`, then assert `UndoNames` of the batch document is one
  entry and no other document holds a transaction.
- `states` reader order: `apply_step` keeps the first reader (`step_mode.py:118-120`). If a feature
  tool step edits a sketch before a sketch tool step does, `states[<sketch>]` is a
  `feature_state`. Infc test: `[feature_set_parameters on a sketch, sketch_add_geometry on it]`,
  assert `states[<sketch>]["schema"] == "fcb.sketch-state/1"`.
- RT-1 and RT-2 in real FreeCAD: the infc tests named above.

## Verdict

**FAIL.** RT-1 is high: a batch reports `OK` with a `CLEAN` TNP audit for a reference drop that
the same edit as a single call fails (`SPEC_FAILED`, `DROPPED`), and with `recompute: false` no
later close sees it either.
