# Story 14.3b round 5: leader triage (UAT defect D-2)

Base: f9f0ec30. Report: `verify-14-3b.md` defect D-2; evidence `tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/tc-04-05-after.png` (through opening filled) and `tc-04-05-top2.png` (correct with the profile sketches hidden).

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R5-1 | verifier UAT TC-04-05, defect D-2 (medium; made visible by 26.3) | `feature_pad`, `feature_pocket`, `feature_revolve` leave the profile sketch `Visibility=True`. FreeCAD's own Pad/Pocket commands hide it; our loft/sweep already do via `_hide` (`src/freecad_buddy/usecases/features.py:1017-1025`). On 26.3 a visible closed sketch draws as a filled face, so a through hole looks closed to the human. Same tint on TC-04-04/06/15. This also closes deferred-work N-09 (`deferred-work.md:1906`). | Call `_hide(document, [profile])` in pad, pocket and revolve (and `feature_hole` if it consumes a sketch the same way — check), inside the same mutation, matching loft/sweep. Tests (infc): after each op the profile sketch's `Visibility` is False and the feature is visible; rollback of a failed op restores the sketch's visibility (the mutation bracket covers it). Check the fingerprint/`changed` result: hiding a sketch must not break post_verify or `changed_objects` expectations; update test expectations only with a cited reason. Close N-09 in deferred-work. |

## After the fixes
Host gates; targeted infc modules in the container under a private path (no rebuild, no GUI). Small product change: no lens round. Verifier rebuilds at the new head after its UAT phases and reruns TC-04-05 (and TC-03-15) with a fresh UAT Runner.
