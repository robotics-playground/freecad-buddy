---
title: 'Story 14.8: document_batch, many typed steps as one mutation'
type: 'feature'
created: '2026-12-11'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 6c3425a7d68424d0afb6bc7ea93c6835a28843db
context:
  - _bmad-output/implementation-artifacts/quality-bar-14-8.md
  - _bmad-output/implementation-artifacts/build-14-7.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** An agent that chains typed edits pays the full mutation bracket (gate, snapshot, recompute, post-verify, fingerprint) once per edit, and a failure half way leaves the document half edited.

**Approach:** One tool `document_batch` takes ordered steps `{tool, params}`, each a typed mutating tool. The whole batch is one AD-5 mutation: one gate, one snapshot, one transaction, one post-verify, one fingerprint pair, one undo step. Any failing step rolls back the whole batch and names `failed_step` (AD-36).

## Boundaries & Constraints

**Always:** Steps skip their own recompute. The batch recomputes before a step whose tool reads geometry (`unverified.READS_GEOMETRY`) when an earlier step changed the document, and once at the end. Batch `recompute: false` skips only the final recompute and post-verify; its objects join the unverified set. The unverified set closes before the batch (AD-5) when the batch recomputes or any step reads geometry. Run budget = sum of the step budgets; a batch preview's budget is 60 s plus that sum. Additive contracts only (AD-17, AD-28). `preview_dry_run` accepts a batch.

**Never:** `script_exec`, `preview_dry_run`, `document_*` lifecycle tools, `feature_freeze`, `feature_unfreeze` and `document_batch` are not steps. A step carries no `doc`, `confirm` or `recompute`. No new status. No design-doc edit. No second step vocabulary: step tools are exactly the tools declared in `READS_GEOMETRY`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Pass | 4 steps, all valid | `OK`; one undo entry; `steps: [{tool, result}]`, `failed_step: null`, `states`, one `mutation` block; `undo_steps: 1` for the batch, `0` in each step result; step values that depend on a recompute (`bound[].value`) read after the final recompute, `not_measured` with `recompute: false` | N/A |
| Failing step | step 2 raises | whole batch rolled back, digest equal; `failed_step: 2`; text names step and tool; `steps: []` | step's own refusal keeps `INVALID_INPUT` and its code; other failures `SPEC_FAILED` |
| Recompute fails | a recompute between steps, or the final recompute or post-verify, fails | rolled back; `failed_step` is the last step applied before that recompute; `detail.data.suspect_steps: [first, last]` and the text name the steps since the previous recompute that may have caused it | status of the failure (`RECOMPUTE_ERROR` between steps) |
| Too many steps | more than 50 steps | `ValidationError` (`INVALID_INPUT`); the schema carries `maxItems: 50` | nothing applied |
| Name repeats or exists | two steps create `A`, or `A` is an object | `INVALID_INPUT` `batch.name_collision`, `data {started: false, step}` | nothing applied |
| Invalid step | unknown or non-step tool; `doc`/`confirm`/`recompute` in params; unknown or missing top-level key | `INVALID_INPUT` `batch.invalid_step`, `data {started: false, step}` | nothing applied |
| `recompute: false` | 2 box steps | `deferred: true`, `unverified` lists both, no final recompute | N/A |
| Unverified set not empty | batch recomputes | one `close unverified` entry before the batch; failing close refuses with `unverified.close_failed` | `started: false` |
| Preview | `preview_dry_run` with `operation.tool: document_batch` | diff and `preview_id`; the apply with that token runs; a different batch is refused | gate as for any tool |

</frozen-after-approval>

## Code Map

- `src/freecad_buddy/usecases/batch.py` (new) -- `document_batch`, `validate_steps`, `find_name_collision`, `CREATED_NAMES`, `batch_closes_set`.
- `src/freecad_buddy/usecases/step_mode.py` (new) -- `StepRun`, `apply_step`, `HeldRegistry`: a typed tool run as a step.
- `src/freecad_buddy/usecases/features.py` `_feature_mutation`, `sketches.py` `_sketch_mutation` -- when a step run is active, run precheck and op on the batch document and return a step envelope instead of opening a bracket.
- `src/freecad_buddy/usecases/preview.py` -- the close decision for a batch.
- `src/freecad_buddy/hosts/tool_catalog.py` -- `_batch_spec`, `_batch_budget_s`, `step_op_table`, `preview_op_table` entry.
- `src/freecad_buddy/contracts/batch.py` (new), `scripts/gen_schemas.py`, `contracts/jsonschema/batch-result.schema.json` (generated).
- `scripts/automation/time_batch.py` (new) -- CAP-6 timing.

## Tasks & Acceptance

**Execution:**
- [x] `step_mode.py`, `batch.py`, seams in `features.py` and `sketches.py`
- [x] catalog spec, budget, preview table, contract type and schema
- [x] `tests/infc/test_document_batch.py`, `tests/external/test_document_batch.py`
- [x] CAP-6 timing, UAT, review

**Acceptance Criteria:**
- Given a 4-step batch, when it passes, then the undo list grows by one entry.
- Given a failing step, then the document digest equals the digest before the call and `failed_step` names the step.
- Given a repeated or existing name, or an invalid step, then the call is refused with `started: false` and nothing changes.
- Given steps that read geometry, then the batch recomputes before them.
- Given a batch of four steps, then its run budget is the sum of their budgets.

## Implementation Notes

- Step params are checked at the top level only (known keys, required keys, no batch-level fields): FreeCAD's Python has no JSON-schema validator (AD-12). A wrong nested value is refused by the step's own tool inside the batch and rolls the batch back with `failed_step`.
- A step's precheck runs inside the batch transaction, because a later step's precheck reads objects an earlier step created.
- The rollback proof reads `object_state` and every property back, since the batch cannot know before it starts which steps change state the shape fingerprint does not see.
- A step's own refusal (raised before its op, by a precheck or a tool body) keeps `INVALID_INPUT` and its code when the rollback is proven; a failure inside an op is `SPEC_FAILED`, as in a single call. A refused step leaves the preview token usable.
- A recompute between steps that leaves an object invalid which was sound at the start of the batch fails the batch there, naming the last applied step, not the step about to read the shape.
- A step's recompute check runs after the final recompute. It is skipped when a later step touched or deleted the step's own object, since it would grade the earlier write against the later one.
- Step results carry `feature_state` / `sketch_state` as unreadable (the object may predate the final recompute). A passed, recomputing batch adds `states`: one read per reported object after the final recompute.
- A tool that reads the document through `with_document` before its bracket runs against `HeldRegistry`, which resolves only the batch document and takes no lock (the batch holds the registry lock).

## Spec Change Log

## Review Triage Log

| Layer | Finding | Verdict | Route / evidence |
|-------|---------|---------|------------------|
| Blind, Edge | an earlier step's recompute check graded against the final document (two writes to one property, delete after edit) | high | patched: `_overwritten_later`; 2 infc tests, mutant dies |
| Blind, Edge | unproven rollback relabelled `INVALID_INPUT` | high | patched: relabel only when rollback proven; no test (an unproven rollback needs a planted restore failure), mutant survives |
| Blind, Edge | refusal raised outside the precheck lost code and status | med | patched: `run.in_op` flag; infc test `parameters.reserved_name` |
| Edge | preview token spent before step prechecks | med | patched: spent after the run unless a step refused first |
| Blind, Edge | `states` junk keys, repeated reads | low | patched: reader dict by name, none for report tools, skipped when the object is gone |
| Blind, Edge | preview of malformed steps raised a raw exception | low | patched: `batch_closes_set` tolerates any shape; external test |
| Blind, Edge | delete then recreate a name refused | low | patched: names freed by an earlier delete step |
| Blind, Edge | step `report()` runs before the recompute (stale value rows, `undo_steps` 0) | med | not patched: documented limitation, reported to leader |
| Edge | earlier step breaking an object blames the next geometry step | low | not patched: reported |
| Edge | no `maxItems`; preview budget fixed 180 s | low | not patched: reported |
| Gap | leak, refusal code, check attribution, delete step, deferred rollback, dress-up rollback, audit lines, names table values, extra key, budget, malformed preview | gaps | patched: 12 infc and 6 external tests added |

Round 2 (leader's three items, before the second lens round):

| Item | Change | Evidence |
|------|--------|----------|
| Blame on a failed recompute | `_refuse_broken_recompute` after a mid-batch recompute; the final failure names the last step; `suspect_steps`, text | 4 infc tests, mutant dies |
| Stale step values | reports read again after the final recompute; `not_measured` with `recompute: false`; step `undo_steps` 0, batch `undo_steps` 1 | 3 infc tests, mutant dies |
| `maxItems` and preview budget | `MAX_STEPS = 50` (100 min of main-thread budget at 120 s a step); preview budget = 60 s + batch sum | 3 external tests |

Round 2 lenses: see `build-14-8.md`. Patched: unique undo label, refused batch preview, check ownership by all reported objects, blame only when every step ran and the rollback is proven, token spend, step-table override in a preview. Not patched: document-wide `set_expression` check, unchanged-path values.
