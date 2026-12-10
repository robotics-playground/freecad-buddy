---
title: 'Story 14.7b: stale-shape warnings (stale.unverified, stale.frozen)'
type: 'feature'
created: '2026-12-11'
status: 'in-progress'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 2c0e40405ed9faf5ba7e8b9e1c8a1a0d4fa00a4a
context:
  - _bmad-output/implementation-artifacts/build-14-7.md
  - _bmad-output/implementation-artifacts/quality-bar-14-7b.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After a `recompute: false` edit, an object sits in the document's unverified set, and a frozen object is never rebuilt. A tool that measures or writes such an object, or anything that depends on it, reports a stale shape with no sign of it.

**Approach:** Tools that measure or write geometry add one warning per stale object in their scope. Scope = the objects measured or written plus their `OutListRecursive`. Id is `stale.unverified` or `stale.frozen`. The warning names the object and never changes status, verdict or `passed` (AD-5, AD-28, decision 38).

## Boundaries & Constraints

**Always:** Warnings are additive and use the existing `Check` shape (`{id, passed: false, detail: {message, objects: [Name]}}`), sorted by object `Name`. An object both unverified and frozen gets both. No warning when nothing in scope is stale, and none after the close.

**Never:** No new status. No change of a verdict, of `passed`, or of the unverified set. No design-doc edit. No warning on the bracket's own post-verify checks. No warning on tools that read no geometry (`query_tree_summary`, `query_dependencies`, `query_placement`, `query_sketch_info`, `query_parameters`, `query_capabilities`) or that render (`query_screenshot`).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Deferred edit then export | `BoxA` in the set, `export_step/_stl/_3mf` of it | `structured_content.warnings = [stale.unverified BoxA]`, text names it | N/A |
| Dependency | `Cut` measured, `BoxB` (in its `OutListRecursive`) unverified | `stale.unverified` names `BoxB` | N/A |
| Frozen dependency | `Freeze="1"` object under the measured one | `stale.frozen` names it | N/A |
| Both | object unverified and frozen | two warnings | N/A |
| Unrelated | unverified object outside the scope | no `warnings` key | N/A |
| After close | set empty | no `warnings` key | N/A |
| Verify an export | `verify_export_step/_stl/_3mf` | warns on the objects the export recorded, live state | N/A |
| Whole document | `verify_recompute` | scope = all objects | N/A |

</frozen-after-approval>

## Code Map

- `src/freecad_buddy/usecases/stale.py` (new) -- `stale_warnings`, `attach_stale_warnings`, `objects_named`.
- `src/freecad_buddy/contracts/envelope.py` -- `with_stale_text`.
- `src/freecad_buddy/usecases/verify.py` -- `verify_shape`, `verify_sketch`, `verify_recompute` attach.
- `src/freecad_buddy/usecases/exports.py` -- `export_*`, `verify_export_step`, `_self_read`; entry records `object_names`.
- `src/freecad_buddy/adapters/export_verdict.py` -- copies self-read `warnings` into the mesh verdict.
- `src/freecad_buddy/usecases/queries.py` -- `query_object`, `query_mass_properties`, `query_section`, `query_interference`.
- `src/freecad_buddy/usecases/transaction.py` -- `_ResolvedRegistry.reports_stale = False` (bracket checks stay silent).

## Tasks & Acceptance

**Execution:**
- [x] `usecases/stale.py` -- builder and attach helper
- [x] `verify.py`, `exports.py`, `queries.py`, `export_verdict.py`, `envelope.py`, `transaction.py` -- call sites
- [x] `tests/infc/test_stale_warnings.py`, `tests/external/test_stale_warnings.py` -- matrix rows

**Acceptance Criteria:**
- Given a deferred edit, when `export_step` and `verify_shape` run, then both show `stale.unverified` (container UAT).
- Given any warning, then `status`, `verdict` and every check's `passed` equal those of the same call without it.

## Implementation Notes

- `query_object` reads property values and the stored `Shape` property, not a measured shape; it warns because a stale object's `Shape` value is stale. Plan listed it as measuring through `shape_metrics`; that call belongs to `query_mass_properties`.
- No contract type changed (`ValidationReport.warnings` and `Check` exist); no schema regeneration.
- `verify_export_*` re-read a file; the warning uses the live set at verify time over the object names recorded at export (`entry["object_names"]`).

## Spec Change Log

## Review Triage Log
