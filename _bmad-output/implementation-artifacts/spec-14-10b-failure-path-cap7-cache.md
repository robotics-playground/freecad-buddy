---
title: 'Story 14.10b: failure-path cost, CAP-7 typed-call timing, D2 fingerprint-cache drift'
type: 'feature'
created: '2026-12-11'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'b7637ab1dad54879a159e10423ace90c008e3be0'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-decisions.md'
  - '{project-root}/_bmad-output/specs/spec-gui-responsiveness/SPEC.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** (c) On the reference copy a failing `sensor_parameters` edit runs about 164-190 s, past its 120 s budget; part of that is bridge work whose result is thrown away. (CAP-7) The whole typed fin change was never timed frozen versus unfrozen, because it fails on that copy. (d) The plain fingerprint cache keeps a stale serialization when a link array starts to use an object, so cached and fresh digests differ.

**Approach:** (c) Stop the in-place rollback-proof fingerprint at the first entry whose mass-property invariants differ from `fp_before` (neither proof can pass then) and go to the snapshot restore at once; measure every phase before and after. (CAP-7) Time the typed call on a private copy with `seat_plug` and its dependents deleted, n=3 each way. (d) Make the serialized bytes independent of the OCC `Free` flag that a compound consumer flips.

## Boundaries & Constraints

**Always:** Decisions 1-52 hold. Rollback proof outcome, its record and every check stay as they are (AD-5). The proof fingerprints stay `fresh=True`. Success-path cost stays at the 14.10 basis (`measure_overhead.py`, about 7-9 ms median). FreeCAD runs only in `fcb-desktop`; timing on private copies of `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd`. Registry == hasher for every entry after re-scoring in the container.

**Never:** No change to the AD-5 order (abort, recompute, re-hash, restore on mismatch). No cut of the abort's recompute or of the snapshot-restore fingerprint. No committed FCStd copy of the reference; the CAP-7 build scripts under `tests/uat/run/2026-12-11-s14-10b-cap7/` hold no FCStd and are committed as evidence (red team RT-1, leader). No py-spy or sampler.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Abort proven in place | aborted doc equals `fp_before` | full fresh record, `rolled_back_verified`, record reported | N/A |
| Abort leaves a geometry change | first sorted entry with differing invariants | proof pass stops there, no cache write, snapshot restore, `rolled_back_via_snapshot`, same after-record as today | N/A |
| Only bytes differ | invariants equal, bytes differ | full pass, mass-property proof as today | N/A |
| Box then link array (d) | box fingerprinted, array added, array `Shape` read | cached digest == fresh digest | N/A |
| PartDesign feature then LinkArray (d) | Body feature fingerprinted, `Part::LinkArray*` uses it | cached digest == fresh digest | N/A |
| Fingerprint then save and reopen (d) | document fingerprinted, saved, reopened | saved geometry, mass properties and element map unchanged; reopened fingerprint equal on mass properties | N/A |

**Decisions (team-lead, decision 53):**
- (c) Early-exit proof fingerprint: `expected=fp_before`, stop at the first entry whose invariants differ, no cache write. Tests: infc spy shows the early stop; same result when nothing differs; snapshot path still proven; a mutant that exits on EQUAL entries must fail a test. Before/after n=2 each.
- Failure-path line: explain the cost (about 139 s) with the per-phase floor in `build-14-10b.md`; the AD-5 "restore first" option goes to the user at epic close.
- D2 fix: option B, a throwaway `Part.Compound` before serialization, with: an infc test that fingerprinting changes no saved geometry, mass properties or element map and that save/reopen still fingerprints equal; D2 tests red on base and green after for a box + `App::Link` array and for a PartDesign feature + LinkArray; full infc and both sweeps green; registry re-scored in the container (registry == hasher); overhead re-measured against 14.10. The serialize site carries a comment with the mechanism (OCC `Free` flag written by `exportBinary`) and the measurement (19 µs per object; shape copy +29 %, rejected).

</frozen-after-approval>

## Code Map

- `src/freecad_buddy/usecases/transaction.py:504-574` -- `_prove_rollback`: first `fingerprint(document, fresh=True)` (line 555) gets the early stop; the restore path and its record unchanged.
- `src/freecad_buddy/usecases/fingerprint.py:505-596` -- `fingerprint()`: add `expected` (stop and return `None` before the cache write); `_serialize` (118) for D2.
- `src/freecad_buddy/contracts/fingerprint.py:103` -- `massprops_changed`: reuse per entry; no change.
- `tests/infc/test_mutation_protocol.py` (`RollbackProofTest`, `rollback_plant.abort_proof_mismatch`), `tests/infc/test_fingerprint_link_cache.py` (`LinkArrayTest`) -- extend.
- `benchmarks/runner.py:116-157` -- `verify_shape`, `run_mutation`, `fingerprint` hash the edited files: re-score.
- `benchmarks/overhead/measure_overhead.py` -- success-path check against 14.10.
- `scripts/automation/time_freeze.py` -- reuse for CAP-7.

## Tasks & Acceptance

**Execution:**
- [x] `src/freecad_buddy/usecases/fingerprint.py` -- `fingerprint(..., expected=None)`: per computed entry (plain and link), compare with the entry of the same name in `expected` through `contracts.massprops_changed` on one-entry records; a difference (or a name `expected` lacks) returns `None` at once with no `_ENTRY_CACHE` write -- the in-place proof cannot pass then.
- [x] `src/freecad_buddy/usecases/transaction.py` -- `_prove_rollback` calls `fingerprint(document, fresh=True, expected=fp_before)`; `None` goes straight to `_restore_from_snapshot`; the restore path and its record are unchanged. Docstrings say so.
- [x] `src/freecad_buddy/usecases/fingerprint.py` -- `_serialize`: build a throwaway `Part.Compound([shape])` first, so the top TShape `Free` flag is always 0 when the bytes are written. Comment at that site: mechanism (OCC `Free` flag written by `exportBinary`, flipped by any compound that takes the shape, such as a link read) and measurement (19 µs per object; a shape copy cost +29 % on a fresh fingerprint of the reference copy, rejected). Update the module docstring.
- [x] `tests/infc/test_mutation_protocol.py` (or a new infc file) -- early stop: a spy on `fingerprint_module._massprops` shows the proof pass stops at the first differing entry and writes no cache; with nothing differing the record equals a plain fresh pass; the snapshot path is still `rolled_back_via_snapshot` with its record; a mutant that returns `None` on EQUAL entries must fail at least one test (run it, record it, revert it).
- [x] `tests/infc/test_fingerprint_link_cache.py` -- `PlainEntryDriftTest` (box + `App::Link` array, already written) plus a PartDesign feature (Body + Pad) used by a `Part::LinkArrayPolar`: cached == fresh. Run red on the base code first, then green.
- [x] infc (same file or new) -- fingerprinting leaves a document's saved geometry, mass properties and element map unchanged, and a document fingerprinted before a save fingerprints equal on mass properties after reopen.

**Builder-owned (not the implementer):** before/after failure-path timeline n=2 each (`tests/uat/run/2026-12-11-s14-10b-c/`), CAP-7 timing (`tests/uat/run/2026-12-11-s14-10b-cap7/`), registry re-score, overhead re-measure, image rebuild, full infc, sweeps, g0 commands.

**Acceptance Criteria:**
- Given the reference copy and a `right_fin_round_radius` +0.2 edit, when it fails, then the timeline shows the first proof fingerprint stopped early, the outcome is `rolled_back_via_snapshot`, and the before/after wall times are recorded.
- Given the CAP-7 copy, when the fin change runs n=3 unfrozen and n=3 frozen in one session, then the frozen median is <= 40 % of the unfrozen median and the frozen fuse is not in `changed`.
- Given the overhead fixture, when `measure_overhead.py` runs n=20 in the container, then the median four-phase sum stays within the 14.10 range.

## Implementation Notes

- FreeCAD runs only in `fcb-desktop`. One infc module or test: `docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-10b-gates/infc.sh infc.<module>[.<Class>[.<test>]]` (imports `/repo/src`, the working tree; bound with `gtimeout 1800`). The GUI FreeCAD in the container may be running a timing job; a headless infc run beside it is allowed.
- Host tools: `uv run --no-sync ruff check <files>`; `uv run --no-sync python scripts/check_imports.py`.
- Base red for the D2 tests: run them before the `_serialize` change and keep the output.
- Cost correction after implementation (decision 53 follow-up, leader accepted): the throwaway compound costs 19 µs on a box but about 0.35 s on a 90,000-face solid (FreeCAD `mapSubElement` counts the sub-shapes), 1.3 s over a fresh pass of the reference copy, about 5 % of computing those entries. The code comment carries these numbers.
- Results, before/after numbers and gates: `build-14-10b.md`.

## Spec Change Log

## Review Triage Log

| # | Layer | Finding | Verdict | Evidence | Route |
| --- | --- | --- | --- | --- | --- |
| 1 | blind | registry not re-scored for `fingerprint`, `run_mutation`, `verify_shape` | false | builder-owned task in this spec (re-score in `fcb-desktop` after review); not a code defect | reject |
| 2 | blind | `verification-design.md` §1.2 pseudocode and §2.3 cache text no longer match | low | §1.2 still shows `fp_rolled = fingerprint(doc, fresh=True)` with no early stop; §2.3 has no Free-flag note | defer (doc fix at epic close, as 14.10's §3.2/§3.3 drift) |
| 3 | blind | `fingerprint` return type is now `FingerprintRecord \| None` for every caller | low | `None` only with `expected`; no type checker runs in this repo; overloads add surface | reject |
| 4 | blind | early stop checks after `_serialize` of the differing entry | low | saves one serialization of the first differing object only; needs `expected` threaded into `_entry` | reject |
| 5 | blind + edge | `_prove_rollback` `:raises ValueError` and the `expected` docstring overstate | low | early stop skips `fingerprints_equal`; tag is probed once per process so a mismatch cannot reach it; `inertia is None` cannot occur in records from current code | patch (docstrings) |
| 6 | blind | no test that fingerprinting leaves objects untouched | low | the claim is reasonable to pin cheaply; `Part.Compound` acts on a wrapper, not the object | patch (test) |
| 7 | blind | round-trip test cannot fail by this fix; `_element_maps` may compare `{}` | low | true: `massprops_equal` holds with or without the compound line; no non-empty assertion | patch (assert `Pad` map non-empty; docstring states geometry + element maps only) |
| 8 | blind | external stub does not prove `Compound` is called before the write | low | the stub only satisfies the import | patch (record and assert the call) |
| 9 | blind | serializer tag unchanged while digests shift once | low | only a digest held across the upgrade differs; direction is safe (reported changed); no persisted comparison | reject (recorded in build notes) |
| 10 | blind | `expected` with `fresh=False` untested | low | one caller, `fresh=True`; no harm reachable | reject |
| 11 | blind | new `EarlyStopProofTest` names not `Should ... When ...` | low | 5 new methods lower case | patch (rename) |
| 12 | edge | tessellation clears sub-shape `Checked` flags; cached and fresh still differ | medium | `d2_cause.log` check mode: 18 flag lines change after `tessellate`; pre-existing, not the D2 link case | defer |
| 13 | edge | serializer-tag `ValueError` skipped on early stop | false | tag probed once per process (`shim.serializer_tag`), `fp_before` always from this process | reject (docstring covered by 5) |
| 14 | edge | `abort_proof_mismatch` plant combined with a real early stop spends its plant on the restore proof | low | no current test combines them | reject |
| 15 | verification-gap | no gaps; object in `expected` but absent from `doc` has no pinning test | low | documented, the full record still fails `massprops_equal` | reject |

## Design Notes

Measured failure path, container GUI, FreeCAD 26.3, `run1-timeline.jsonl` (164.25 s to the audit line): gate fingerprint 0.01 s (cache), snapshot 2.45 s, op recompute 43.28 s, post-verify 0.08 s, `abortTransaction` 5.25 s, recompute after abort 49.53 s, proof fingerprint 1 (fresh) 28.74 s with 5 objects changed (`clip_undercut`, `merge_slot`, `merge_slot_pattern`, `outer_channel`, `outer_channel_pattern`), restore 7.90 s (0 objects touched after reopen, so its recompute is 0.01 s), proof fingerprint 2 (fresh) 26.62 s, then match. `seat_plug` stays `Touched, Invalid` after the abort's recompute: recomputing this file on 26.3 changes upstream geometry, so the abort's recompute cannot restore the stored shapes. Floor after the cut: 2.45 + 43.28 + 5.25 + 49.53 + 7.90 + 26.62 ≈ 135 s.

D2 cause, `tests/uat/run/2026-12-11-s14-10b-probe/d2_cause.log`: reading the array's `Shape` builds a compound around the box's TShape and flips its first BRep flag (`Free`) from 1 to 0 (`1100000` -> `0100000`); `exportBinary` writes the flag; `isEqual` stays true. Hash `9f7120af` -> `07c26b95` (the verify-14-2 numbers).

## Verification

**Commands:**
- `ruff check .`; the 5 script checks -- rc 0
- external tests in a `git archive` export (`uv run --project <repo> --no-sync`, `PYTHONPATH=<export>/src`) -- only the 15 known host failures
- full infc in `fcb-desktop`; `run_mcp_e2e.py` / `run_mcp_edge_cases.py` on the rebuilt image -- all pass
- ci.yml g0 commands; registry == hasher
