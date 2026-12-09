# Phase P3 — P3 phase agent (TC-03, runner scenarios only: agent_check + visual Thens)
Start 2026-12-10T00:18+07:00, end 2026-12-10T00:30+07:00. FreeCAD pid 38130 (window 37748825), no restart.

Method: each scenario rebuilt from its Given with typed MCP tools; Sketcher edit mode opened with script_exec setEdit; captures by cua-driver get_window_state, every PNG read. Other Thens: "runner". Evidence: evidence/tc-03-NN-*.png.
Harness notes: (a) after setEdit the camera animates for several seconds; each edit-mode capture was taken after a read-only script_exec (viewTop, fitAll, pan) so the Tasks panel on the right does not hide geometry (TC-03-05, 06 first captures had the arc / blocked circle behind the panel; re-captured after pan). (b) TC-03-10, 11, 12 reused one fixture document (identical Given, verified by verify_sketch 11 constraints, dof 0) instead of closing it between scenarios.

| Scenario | Priority | Verdict | Evidence | Note |
|---|---|---|---|---|
| TC-03-02 | Critical | PASS | tc-03-02-after.png | Edit view: axis cross only, TOP, no solid, no dialog. Model tree shows PlateBody collapsed (PlateProfile indent not visible in panel); MCP tree summary shows it under PlateBody. |
| TC-03-03 | High | PASS | tc-03-03-after.png | Camera [0.425,0.176,0.34,0.82] read back. Shaded wide thin plate, axis cross on top face; right end under Tasks panel. |
| TC-03-05 | Critical | PASS | tc-03-05-after.png | Line, small circle, quarter arc, isolated dot, all green; 13 constraints, dof 0. Needed view pan (panel occlusion, harness limit, not a defect). |
| TC-03-06 | Critical | PASS | tc-03-06-after.png | 5 lines, 3 circles (2 touching + blocked), 2 points, all green, labels 60, 2.5, 5, 45 seen; ~17 dimension labels + ~7 glyphs; some label overlap (e.g. 5mm/60mm). 29 constraints, ids 1..29. |
| TC-03-07 | Critical | PASS | tc-03-07-before/after/after-edit.png | Narrow tab before, wider slab after (25x40), edit view closed green rectangle, TabWidth = 25 mm. "Start Part" panel clips nothing important. |
| TC-03-08 | High | PASS | tc-03-08-before/mid/after.png | Five lines both; mid state diagonal blue dashed; after identical to before (solid green). |
| TC-03-10 | High | PASS | tc-03-10-before/after.png | Rolled back (SPEC_FAILED dof=1); after image identical to before, 4 corners, green, labels present. |
| TC-03-11 | High | PASS | tc-03-11-before/after.png | Before: grey reference labels overlap the driving ones; after: gone, 60 and 40 remain, rectangle closed green. |
| TC-03-12 | Critical | PASS | tc-03-12-before/after.png | RECOMPUTE_ERROR rolled back; after identical, green, no redundant notice, no dialog. Status-bar message counter rose 0 to 1 (Report view line), not a notice in the edit view. |
| TC-03-13 | Critical | PASS | tc-03-13-before/after.png | New magenta dotted external curve along the 60 mm plate edge (Edge3), solid unchanged. tnp counts.PASS=2, query_dependencies has BossProfile -> PlatePad. |
| TC-03-14 | High | PASS | tc-03-14-after.png | Closed green rectangle, bottom on H axis, left on V axis, pin markers at corners, no orange/red. -9 rejected INVALID_INPUT. |
| TC-03-16 | Critical | PASS | tc-03-16-before/after.png | RECOMPUTE_ERROR "conflicting constraints: 10, 12"; after identical to before, one width label 60, green. |
| TC-03-18 | Critical | PASS | tc-03-18-before/after.png | 4 rejects OK (deg on DistanceX: INVALID_INPUT; others schema). No new circle; HoleSpacing 40 unchanged; RibAngle 30, rib swung closer. Fixture deviation: HoleSpacing built as DistanceX between two points (Horizontal takes only first), not Distance. |
| TC-03-20 | Critical | PASS | tc-03-20-before/after.png | set_parameters Length 30: audit CLEAN, counts.PASS 3, volume 72000, BossProfile z 30.0; datum CLEAN. After: thick plate (30), circle R4, magenta external curve along real edge, no dialog. |
| TC-03-21 | High | PASS | tc-03-21-before/after.png | All four calls refused at schema (no status). Images identical. Note: PlateProfile is not drawn outside edit mode, so dot/glyph absence is shown by verify_sketch (4 geo, 11 constraints) not pixels (test-case limit, no edit-mode before capture asked). |

Counts: PASS 15, FAIL 0, NOT RUN 0, BLOCKED 0.

FINDINGS:
- harness limit, TC-03-05/06/07..: edit-mode Tasks panel and a multi-second camera animation after setEdit hide or distort right-side geometry; capture needs a pan/wait.
- test-case defect (minor), TC-03-21: visual Then cannot see sketch content outside edit mode; add edit-mode before/after.
- test-case defect (minor), TC-03-18 Given: "Distance named HoleSpacing" not buildable between two points with Horizontal pin; fixture used DistanceX.
- Watchdog (uat_watchdog.py, since 00:18) run at end; output not captured in this note beyond exit.

LAUNCHES: none by this phase; FreeCAD started earlier, pid 38130, ended running with 0 documents, no dialog open.
