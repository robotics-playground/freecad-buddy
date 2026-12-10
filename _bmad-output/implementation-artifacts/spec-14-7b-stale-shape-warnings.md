---
title: 'Story 14.7b: stale-shape warnings (stale.unverified, stale.frozen)'
type: 'feature'
created: '2026-12-11'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 2c0e40400369c8c0f979bd0b31653e682adeac46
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
| Verify an export | `verify_export_step/_stl/_3mf` | repeats the warnings taken when the file was written | N/A |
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

- `query_object` warns because it reports the stored `Shape` property of a stale object; `query_placement`, `query_parameters` and the other tools in the Never list read no shape.
- No contract type changed (`ValidationReport.warnings` and `Check` exist); no schema regeneration.
- An export records its warnings in its `ExportRegistry` entry (`stale`). `verify_export_*` repeat them: the file keeps the shape it was written from, whatever the document did after.
- A frozen member stays in the unverified set (AD-5), so after a passing close such an object still gets both warnings. `verify_sketch` and `verify_recompute` close the set first, so for them `stale.unverified` appears only for a frozen member.
- A cyclic dependency graph, or a link into another document, adds no dependency to the scope; the measured objects themselves are still checked.
- A frozen object that is also in error reads as in error (`shim.is_frozen`, AD-38) and gets no `stale.frozen`.

## Spec Change Log

## Review Triage Log

| Layer | Finding | Verdict | Route / evidence |
|-------|---------|---------|------------------|
| Blind | verify_export reads the live set, wrong time | medium | patched: warnings recorded at write (`entry["stale"]`), repeated at verify; 3 tests |
| Blind, Edge | cyclic `OutListRecursive` raises | medium | patched: `_dependencies` swallows the error; infc and host test |
| Blind, Edge | cross-document link collides by Name | low | patched: dependencies of another document skipped; host test |
| Blind | façade `unverified` signature latent TypeError | low | patched: same signature as the real registry |
| Blind | `with_stale_text` assumes stale shape | low | patched: filters stale ids, needs `detail.objects` |
| Blind | verify_sketch/verify_recompute never `stale.unverified` | false | by design: the close runs first; noted in Implementation Notes |
| Blind, Edge | frozen object in error gets no `stale.frozen` | false | AD-38 single detector `shim.is_frozen` |
| Blind | anchor-frame object outside the scope | low | deferred: `deferred-work` candidate for the leader |
| Blind | design docs say "planned" and omit query tools | medium | not patched: spec forbids design-doc edits; reported to the leader |
| Blind | no skill or tool-description guidance on new ids | low | deferred, as 14.7a mismatch 6 |
| Blind | overhead not measured | low | rejected: one graph walk per call; 14.10 owns the budget |
| Blind | test names, AAA, ordering, private import, spec history | low | patched |
| Edge | message says "not rebuilt yet" while a GUI recompute may have rebuilt | low | patched: message says no close verified it |
| Gap | bracket silence tested only with a fake | medium | patched: infc test with `_ResolvedRegistry`; mutant dies |
| Gap | mesh verify seam untested end to end | medium | patched: proxy and catalog host tests |
