---
title: 'In-FreeCAD suite, references and pins on FreeCAD 26.3'
type: 'chore'
created: '2026-12-09'
status: 'in-review'
baseline_commit: '3f57b741cb54573e037f228483c73f94a63ec613'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-decisions.md'
  - '{project-root}/_bmad-output/implementation-artifacts/quality-bar-14-3b.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-14-3-move-to-freecad-26-3.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 14.3 moved the UAT container to FreeCAD 26.3 and recorded 79 in-FreeCAD failures, a stale edge-case expectation, version-bound references and CI pins still on 1.1.x, and hard-coded `v26-3` folders.

**Approach:** Fix the product where 26.3 changed behaviour and fix test expectations only with a cited 26.3 behaviour. Re-capture every version-bound reference. Pin CI, canary and the addon to 26.3 with a pin test. Decision 11 of epic 14. The render path is decision "option C": offscreen builds its own Coin scene; a live GUI keeps `subgraphFromObject`.

## Boundaries & Constraints

**Always:** FreeCAD runs only in `fcb-desktop`. No assertion is loosened without a cited 26.3 behaviour. Forced-snapshot rollback tests keep reaching the snapshot path. A measured geometry value that changes is a finding with a cause.

**Never:** Edit the spine, the design documents or `docs/references/FreeCAD`. Change the marshal. Fix the pending-transaction risk (deferred entry).

</frozen-after-approval>

## Code Map

- `src/freecad_buddy/adapters/render_probe.py` — `_shape_subgraph`, `_add_faces`, `_add_edges`, provider choice in `render`.
- `src/freecad_buddy/usecases/{exports,verify,script_exec,shim}.py` — 3MF object tag, verify_sketch Touched, application transaction.
- `tests/infc/{rollback_plant,undo_mode_stand_in}.py` — plants and the UndoMode stand-in.
- `.github/workflows/{ci,canary}.yml`, `addon/package.xml`, `tests/external/test_freecad_pins.py`.
- `benchmarks/**` (leg id `26.3`, frames reference, validators), `tests/uat/testcases/**` labels.

## Tasks & Acceptance

- [x] Infc green on 26.3 in the container: 1538 run, 0 failures.
- [x] e2e 29/29, edge cases 14/14.
- [x] Pins, pin test, canary on the weekly AppImage.
- [x] References re-captured, old and new in `build-14-3b.md`.
- [x] Row 13 closed; V-1 paths updated.
- [ ] Full UAT suite: verifier and UAT Runner (Q10); GitHub CI after the leader's push (Q11).

## Verification

Container infc logs in `tests/uat/run/2026-12-09-s14-3b-infc/`; sweeps and scorers in `tests/uat/run/2026-12-09-s14-3b-recapture/`; mutant logs `mut_*.log`.
