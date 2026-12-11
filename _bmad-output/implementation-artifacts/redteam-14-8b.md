# Story 14.8: second red team (after round 4)

Target: `29343be2...af7faebe` first (commits `1542e925`, `b5d73979`, `29be669e`, `f76f8728`), then
`6c3425a7...af7faebe`. Method: `bmad-code-review` adversarial pass, one reviewer. Quality bar
`quality-bar-14-8.md`. Known items in `build-14-8.md` ("Not patched", accepted deviation R4-2) and
`review-ledger-14-8.md` are not reported again.

## How the reproductions ran

- Export: `git archive af7faebe` into the scratchpad. Host pytest:
  Scripts: `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-freecad-buddy--bmad-output-implementation-artifacts/1470667e-5fd8-49ba-9068-0c15db1ef553/scratchpad/rtscripts/` (`harness.py`, `test_rt8b.py`). `PYTHONPATH=<export>/src:<rtscripts> uv run --project <repo> --no-sync python -m pytest -s test_rt8b.py`.
  `batch.__file__` resolves to the export, not the repo.
- Harness: the previous red team's `harness.py` (described in `redteam-14-8.md`). One change: the
  fake `snapshot_references(doc, owners=None)` now honours `owners`, as the shipped one does
  (`tnp_guard.py:529`). Shipped code runs as before: `batch.document_batch`, `step_mode.apply_step`,
  `tnp_guard.record_step_writes` / `rebase_renumbered` / `audit_references` / `_reference_findings` /
  `_grade_record` / `_keyed`, `transaction.run_mutation` / `_bracket` / `post_verify`,
  `unverified.close_unverified`.
- Sanity: the builder's `tests/external/test_document_batch_fake.py` passes in the export (22 passed).
- FreeCAD fact the fake models (same as RT-1): a recompute rewrites stored sub-element references
  (`GeoFeature::onChanged` -> `updateElementReference()`, `docs/references/FreeCAD/src/App/GeoFeature.cpp:249-279`).
  A sketch's `AttachmentSupport` and `ExternalGeometry` are such references.

## Fixes of the first red team

| Item | Result on af7faebe |
| --- | --- |
| RT-1 `[set_datum, pad]` | `SPEC_FAILED`, `Fillet.Base DROPPED`. Holds. |
| RT-1b deferred `[set_datum, pad]` | `SPEC_FAILED` from the batch's own end audit. Holds. |
| RT-2 `[sweep, pad, datum]` with a repeatable check | `RECOMPUTE_ERROR` `sweep.degenerate`, `failed_step` 0, `suspect_steps` [1, 2]. Holds. |
| RT-3 cut by two tools, then delete | `OK`. Holds. |

## Reproduced

### RT-4 — high — Q1 — a step that reads no geometry, after a recompute between steps, takes FreeCAD's rewrite as its own write

Where:
- `src/freecad_buddy/usecases/batch.py:322-343` — the baseline is read only in the recompute branch,
  which runs only before a step that reads geometry:
  ```python
  if stale and unverified.reads_geometry(tool):
      ...
      run.baseline = tnp_guard.snapshot_references(batch_document)
  ```
- `src/freecad_buddy/usecases/step_mode.py:146-149` — the first step after that recompute consumes
  the baseline and clears it:
  ```python
  run.written_references = tnp_guard.record_step_writes(
      run.written_references, reading, touched, run.baseline
  )
  run.baseline = None
  ```
- `src/freecad_buddy/usecases/tnp_guard.py:596` — with `baseline=None`, `known` is empty, so
  every record of a touched object is "changed", that is, written by the step:
  ```python
  known = _keyed(baseline) if baseline is not None else {}
  ```

So the next step after the one that follows a recompute has no baseline. If that step reads no
geometry (`sketch_*` except `sketch_create`/`sketch_add_external_geometry`,
`feature_parameters_define`, `feature_part_primitive`, `document_object_delete`) and touches an
object whose references FreeCAD rewrote at the earlier recompute, the rewritten value goes into
`written_references`. The audit then finds live == written (`_grade_record`, "intended"), skips the
entry-count check and grades entries against the rewritten value. This is RT-1 again, through a
common edit: change a sketch after its support changed.

Reproduction (`test_rt8b.py`, `test_rta_*`): document `Sk0`, `Pad0`, `Sk2`;
`Sk2.ExternalGeometry -> Pad0 [Edge1, Edge2, Edge3]`. Step `sketch_set_datum Sk0` changes `Pad0`; the
next recompute rewrites `Sk2.ExternalGeometry` to `[Edge1, Edge2]`.

```
RTA single set_datum: SPEC_FAILED FLAGGED                                   # single call
RTA [datum, pad]: SPEC_FAILED document_batch failed at step 1 (feature_pad) ...   # round-4 fix
RTA [datum, pad, add_geometry Sk2] recompute=True: OK CLEAN [] Sk2.ExternalGeometry now ['Edge1', 'Edge2'] undo ['buddy: document_batch: 3 steps 2']
RTA [datum, pad, add_geometry Sk2] recompute=False: OK UNSUPPORTED [] Sk2.ExternalGeometry now ['Edge1', 'Edge2'] ...
RTA deferred batch: OK close: None ['Edge1', 'Edge2']                       # the later 14.7a close also passes
```

Adding one sketch step on the owner turns a `FLAGGED` drop into a committed `OK` with a `CLEAN`
audit. With `recompute: false` the batch's end audit passes it and the later close of the
unverified set passes it too. The same holds for an object a step created (the created-object
baseline is read at its own step, but the later sketch step's write still makes it "intended").
The builder's test `test_Should_flag_the_dropped_reference_When_a_later_step_touches_the_owner`
uses `feature_set_parameters`, which reads geometry and so always gets a fresh baseline; it does not
cover this case.

Fix direction: keep `run.baseline` until the next recompute between steps, and after each step put
that step's own writes into it, so every step until the next recompute is diffed against the
document as it stood after the last recompute plus the earlier steps' writes. Infc test to add:
Body with `Pad0` from `Sk0`, `Sk2` with external geometry on 3 edges of `Pad0`; batch
`[sketch_set_datum Sk0 that removes one of those edges, feature_pad on another sketch,
sketch_add_constraint on Sk2]` must not be `OK` with a `CLEAN` audit, with `recompute` true and
false; the single `sketch_set_datum` call is the control.

### RT-5 — medium — Q3/Q1 — delete then create again under the same Name fails a valid batch

Where:
- `src/freecad_buddy/usecases/transaction.py:803` — the created objects' records are added to the
  pre-batch records:
  ```python
  refs_before = refs_before + created_references()
  ```
- `src/freecad_buddy/usecases/step_mode.py:144-145` — an object deleted by an earlier step is "new"
  at its re-creation, and `created_references` is never pruned on delete.
- `src/freecad_buddy/usecases/tnp_guard.py:771` — `_keyed` gives a repeated `(owner, prop, target)`
  a second occurrence; the live document holds one, so the second has no pair and
  `_grade_record` returns `BROKEN` (`tnp_guard.py:1063`). The owner exists again, so the
  `deleted` excuse does not apply.

Reproduction (`test_rtb_*`): `F.Base -> Pad0 [Edge1, Edge2]`.
```
RTB single calls: OK OK                     # delete F, then fillet F, as two calls
RTB [delete F, fillet F]: SPEC_FAILED 1 [('F', 'BROKEN', 'F is no longer present in the document')]
RTB [fillet F, delete F, fillet F]: SPEC_FAILED [('F', 'BROKEN', 'F is no longer present in the document')]
```
The batch is refused, rolled back, with a false message. `find_name_collision` allows the name
again (`batch.py:188-193`), so the spec says this batch is valid. The infc test
`test_should_delete_and_recreate_a_name_within_one_batch` uses a `Part::Box`, which holds no
sub-element reference, so it does not see this. Fix direction: when a step creates a Name, drop
the earlier `created_references` of that owner, and in the audit grade a re-created owner against
its created records only (the pre-batch object was deleted on purpose). Infc test to add: Body with
`Pad` and `Fillet` on 2 edges; batch `[document_object_delete Fillet, feature_fillet Fillet on 2
other edges]` must be `OK`.

## Checked, no defect found

- Repeat blame: a repeat failure gives `failed_step` = the checked step and `suspect_steps` =
  `[since .. last]` (RT-2 output above); a first-run failure gives `[its step .. last]`.
- Deleted-then-recreated checks: `_deleted_later` uses the latest `deleted_at`; a check of the first
  incarnation is skipped, the second runs (`batch.py:409-415`).
- Step mode: `TnpAuditFlagged` is raised after the last `step_mode.running` block exits; no leak.
  No new registry call in the round-4 diff; no new lock path.
- `feature_set_expression` with nothing to change returns before `apply_step`; the baseline then
  stays for the next step, which is correct (no recompute between).

## Not reproduced (FreeCAD only; low until an infc test shows them)

- RT-4 and RT-5 in real FreeCAD: the infc tests named above.
- Cost: each recompute between steps now reads the whole document's references
  (`batch.py:339`, witness, history and sibling stems per entry). The CAP-6 evidence (1.03 / 1.06)
  ran a 4-step primitive batch with few references. Infc/timing to add: N=8 batch of geometry
  steps on a document with many sub-element references (filleted body, attached sketches),
  batch / one single call <= 1.2.
- Probe document inside the batch transaction and `states` reader order: carried from
  `redteam-14-8.md`, not re-checked.

## Verdict

**FAIL.** RT-4 is high: `[sketch_set_datum, feature_pad, sketch_add_geometry on the rewritten
sketch]` commits a reference drop with a `CLEAN` audit that the single `sketch_set_datum` call fails
(`SPEC_FAILED`, `FLAGGED`); with `recompute: false`, neither the batch nor the later close sees it.
