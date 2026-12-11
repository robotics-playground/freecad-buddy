# Story 14.3b round 4: leader triage (UAT defect)

Base: 36079e14. Reports: `verify-14-3b.md` (defect D-1), probe `tests/uat/run/2026-12-09-s14-3b-verify/probe_negdist.py` + `.log`.
Each fix needs a test that fails first, or a mutant that the new test kills.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R4-1 | verifier UAT TC-03-15, defect D-1 (high, 26.3 regression) | `sketch_set_datum` with a point-to-point `Distance` of -5 mm returns OK, `rolled_back: false`, `post_verify` passed, DoF 0, and both circle centres collapse onto one point. On 1.1.4 the same call was `SPEC_FAILED` + rolled back. Plain 26.3: `setDatum(..., -5 mm)` accepted, `solve()` = 0, centre distance 9.4e-16. `_positive_datum` (`src/freecad_buddy/usecases/sketches.py:147-163`) lets a negative `Distance` through on purpose. UAT Then: "negative distance is refused or rolled back". | Read the 26.3 Sketcher source (`docs/references/FreeCAD/src/Mod/Sketcher/App/SketchObjectConstraints.cpp`, `Sketch.cpp` / planegcs constraint build) and establish, per `Distance` form, whether a negative value is meaningful in 26.3 (for example point-to-line side vs point-to-point / edge length). Then the smallest fix that makes an unmet negative datum impossible to commit: refuse a negative value (`INVALID_INPUT`, before the transaction) for every `Distance` form 26.3 treats as unsigned, keep signed forms (`DistanceX`, `DistanceY`, and any form the source shows as signed) legal; if a signed form can still be silently unmet, add a post-solve check in `sketch_set_datum` that the edited constraint's measured geometry matches the datum within tolerance, else roll back. Tests (infc, real 26.3 sketch): point-to-point -5 refused; edge-length -5 refused; DistanceX -5 accepted and met; a legal positive change still OK. Regression risk: neighbouring datum tests (`Angle` negative legal, `Radius` non-positive refused). Update the docstring with the 26.3 source cite. |

## Not fixed, with the reason
- none

## After the fixes
Host gates; targeted infc modules (`test_sketch_tools`, datum tests) in the container under a private path while the verifier's UAT continues (no rebuild, no GUI); then the leader asks the verifier to rebuild the image and rerun TC-03-15 with a fresh UAT Runner. Product change below ~60 lines: no new lens round unless the post-solve check is added (then three lenses on the fix diff).
