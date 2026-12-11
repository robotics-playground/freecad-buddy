---
title: 'Write the rollback snapshot as binary BRep with low compression'
type: 'feature'
created: '2026-12-10'
status: 'draft'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/verification-design.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `run_mutation` writes its pre-mutation `saveCopy` snapshot with the operator's Document settings (zip level 7, ASCII BRep). On the reference document this costs seconds per mutation, and no real rollback has used the snapshot.

**Approach:** `shim.snapshot_save_settings()` sets `SaveBinaryBrep=true` and a low `CompressionLevel` in `User parameter:BaseApp/Preferences/Document` only around the snapshot `saveCopy`, and restores the operator's values (removes absent keys) in `finally`. Level chosen by measurement.

## Boundaries & Constraints

**Always:** Spine AD-5; verification-design §1.2.1. FreeCAD parameter calls live in `usecases/shim.py`. Restore runs on exception. The tuned level has a comment with mechanism and measurement.

**Never:** Touch `document_save` settings. Run FreeCAD on the host. Change fingerprint, restore or proof logic.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Keys absent | no `SaveBinaryBrep`, no `CompressionLevel` | keys set inside, removed after | N/A |
| Keys set | operator `CompressionLevel=7`, `SaveBinaryBrep=false` | low level + true inside, same values after | N/A |
| saveCopy raises | exception in body | values restored, exception propagates | N/A |
| Forced rollback | `abort_proof_mismatch` | snapshot restore + proof pass, settings unchanged | N/A |

</frozen-after-approval>

## Code Map

- `src/freecad_buddy/usecases/shim.py` -- add `snapshot_save_settings()` (parameter access lives here)
- `src/freecad_buddy/usecases/transaction.py:717-718` -- wrap `document.saveCopy(snapshot_path)` in `_bracket`
- `tests/external/` -- helper spec with fake parameter store
- `tests/infc/test_mutation_protocol.py`, `tests/infc/rollback_plant.py` -- forced rollback + settings unchanged after mutation and `document_save`
- `scripts/automation/time_snapshot_phase.py` -- new container bench (snapshot phase + `sketch_create`, n>=3)
- `tests/uat/run/2026-12-09-s14-1-baseline/baseline.json` -- CAP-1 baseline (shared with 14.2)

## Tasks & Acceptance

**Execution:**
- [ ] bench script + baseline (before any src change) -- denominator for decision 2
- [ ] `shim.snapshot_save_settings` + use in `_bracket` -- AD-5
- [ ] external spec (fake store) + infc tests -- proof
- [ ] measure level, after numbers; UAT smoke in container

**Acceptance Criteria:**
- Given absent keys, when a mutation runs, then keys are absent after.
- Given operator values, when a mutation or `document_save` runs, then values are unchanged.
- Given a forced snapshot rollback, then restore and proof pass.
- Given the reference copy, then snapshot phase is faster than baseline (ratio reported).

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `uv run ruff check .` -- clean
- `uv run pytest tests/external -q` -- only known host failures
- infc in container (plan §3) -- 1558+ OK
