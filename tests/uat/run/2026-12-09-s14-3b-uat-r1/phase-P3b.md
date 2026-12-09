# Phase P3b — P3b phase agent (TC-03: 01, 04, 09, 15, 17, 19, full Thens)
Start 2026-12-10T00:30+07:00, end 2026-12-10T00:35+07:00. FreeCAD pid 38130 (window 37748825), no restart. Watchdog exit 0.

| Scenario | Priority | Verdict | Evidence | Note |
|---|---|---|---|---|
| TC-03-01 | Critical | PASS | tc-03-01-after-PlateProfileXY/RibProfileXZ/EndProfileYZ.png | All Thens met. Edit views read: TOP, FRONT, RIGHT cube labels, axis cross only, no edge, no dialog; tree has 3 sketches, no BadPlane; `ZX` refused at enum. Fit Then: `view_fit_viewport` returned SPEC_FAILED `view_fit.nothing_to_frame` (empty sketches draw nothing), so no fit possible; GUI Fit All not pressed (nothing to frame, edit views are plane-aligned). |
| TC-03-04 | Critical | PASS | tc-03-04-after.png | OK, dof 0, 4 geo / 11 constraints, check `sketch.fully_constrained`, names PlateWidth/PlateDepth driving. Edit view: closed green rectangle 60 x 40, corner on origin, labels "PlateWidth = 60 mm", "PlateDepth = 40 mm", no dialog. Needed camera zoom-out/pan by read-only script: Tasks panel hid right half at first capture (harness limit, not defect). |
| TC-03-09 | Critical | PASS | tc-03-09-before.png, tc-03-09-after.png | SPEC_FAILED, rolled_back=true, `rolled_back_verified`, explanation "verify_sketch failed on LooseProfile (dof=4)", geometry=[], changed empty, 0 snapshot dirs, verify OK dof 0. Both edit-mode PNGs: axis cross only, indistinguishable. Fit not possible (no shape). |
| TC-03-15 | High | FAIL (product defect) | tc-03-15-before.png, tc-03-15-after.png | Zero radius: INVALID_INPUT "Radius value must be positive", no snapshot: met. Negative distance: `sketch_set_datum HoleSpacing -5` returned status=OK, rolled_back=false, post_verify passed; expected INVALID_INPUT or SPEC_FAILED+rolled_back. HoleSpacing now -5 mm; both circles collapsed to centre (-1.675, 0), r 2.5, still dof 0. Visual Then FAIL: before = two separate discs far apart; after (edit mode) = two coincident circles, shifted off origin, label "HoleSpacing = -5 mm". 1e9: OK, dof 0, malformed [] (met). BossRadius stays 2.5 (met). No snapshots (met). Fit OK. No dialog. |
| TC-03-17 | Critical | PASS | tc-03-17-before.png, tc-03-17-after.png | Three calls INVALID_INPUT: "unknown object: NoSuchSketch", "geo_id 99 is outside the sketch (0..3)", "object is not a sketch: PlatePad"; no snapshot_path, 0 snapshot dirs, tree same, fit OK. PNGs identical (grey plate solid, no dialog). Note: Given needs a non-sketch `PlatePad`, so a Body+Pad was built; the sketch rectangle is hidden under the pad, its 4 edges are shown by the solid outline only. |
| TC-03-19 | Critical | PASS | tc-03-19-before.png, tc-03-19-after-plain.png, tc-03-19-after.png | Stale geo_id 1: INVALID_INPUT "outside the sketch (0..0, or -1/-2 axes)", no snapshot_path; mixed batch refused INVALID_INPUT (idx 1, geo 88), PlateProfile constraints unchanged (11), malformed [], OK dof 0, 0 snapshots, fit OK. Pixels: ScrapProfile one line fewer (before 2, after 1); PlateProfile edit view green closed rectangle, no extra glyph, no dialog. Given built with 2 horizontal lines for Scrap (any removable geometry). |

FINDINGS:
- product defect, TC-03-15: `sketch_set_datum` accepts a negative Distance (-5 mm): OK, no rollback; geometry collapses (both circle centres to -1.675, 0). Zero Radius is guarded (`_positive_datum`, usecases/sketches.py:158); Distance is not. Evidence tc-03-15-after.png.
- harness limit, TC-03-01/09: `view_fit_viewport` cannot fit documents with only empty sketches (nothing_to_frame).
- harness limit, TC-03-04/19: Tasks panel in edit mode hides the right half of the viewport; camera adjusted by read-only script_exec.

LAUNCHES: none by this phase (reused FreeCAD pid 38130 started earlier, healthz shows pid, 0 documents open at end).

Counts: PASS 5, FAIL 1, NOT RUN 0, BLOCKED 0.
