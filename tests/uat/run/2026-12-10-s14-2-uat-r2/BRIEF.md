# UAT brief: Story 14.2 re-run r2 (App::Link fingerprint cache)

Run folder: `/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-10-s14-2-uat-r2/`
(container path `/repo/tests/uat/run/2026-12-10-s14-2-uat-r2/`). Evidence goes to `evidence/`.
Product: branch `feat/gui-responsiveness-14-2` head a62105e6, installed in the `fcb-desktop` image (FreeCAD 26.3).

## Environment
- FreeCAD runs ONLY in the `fcb-desktop` container. It is already running (`docker exec -u cua fcb-desktop fcb-freecad status`). Do not start or stop it. Never run FreeCAD on the host.
- MCP bridge: `mcp__freecad-buddy-docker__*` tools. GUI: `mcp__cua-driver-docker__*` tools. Never use `cua-vm`, host `cua-computer-use` or host `freecad-buddy`.
- Load skills `manual-testing` and `cua-driver` first; read `.claude/skills/cua-driver/CONTAINER.md`.
- Screenshot: `mcp__cua-driver-docker__get_window_state` with `screenshot_out_file=/repo/tests/uat/run/2026-12-10-s14-2-uat-r2/evidence/<name>.png`. `Read` every PNG and describe what is on screen.
- `verify_state` result other than `satisfied` is FAIL (a missing element returns `unknown`).

## Never
- git commit, reset, checkout, stash, switch, restore, clean, rebase, push, or `ruff format`.
- Edit src/, tests/uat/runner/, tests/uat/scenarios/, tests/uat/testcases/, scripts/, benchmarks/, .knowledge-base/. A wrong test case is a finding, not an edit.
- Write anything outside the run folder and your scratch dir.
- End or restart FreeCAD.

## Cases (one at a time, each from its own Given; documents created fresh; close every document at the end of each case)
1. `tests/uat/testcases/TC-02-document-ingestion-and-handles.md` TC-02-14 (App::Part and App::Link tree).
2. `tests/uat/testcases/TC-05-mutation-protocol-and-rollback.md` TC-05-04 (`touched`) and TC-05-13 (fingerprint deterministic).
3. `tests/uat/testcases/TC-08-preview-confirm-and-undo.md` TC-08-06 (document_undo measured match) and TC-08-21.
4. `tests/uat/testcases/TC-20-set-parameters-placement-strings.md` TC-20-01.
5. S14-2-LINK (ad hoc, Story 14.2 smoke):
   - Given: `document_create` label `uat142_link`; `feature_part_primitive` box `Base` 20x10x5 mm; `script_exec` adds `App::Link` `BaseLink` to Base at x=30 mm (`l = doc.addObject("App::Link","BaseLink"); l.setLink(doc.getObject("Base")); l.Placement = App.Placement(App.Vector(30,0,0), App.Rotation())`). `view_fit_viewport`; capture `evidence/s142-before.png`.
   - When: `feature_set_parameters` on `BaseLink`, `Placement` base y = -25 mm. Keep `mutation.fingerprint_before.digest` (call it P).
   - Then: `changed` lists `BaseLink` (with volume, area, com) and no other object; `undo_steps` is 1. `view_fit_viewport`, capture `evidence/s142-moved.png` (link box moved to -Y).
   - When: `document_undo` with `expect_fingerprint: P`.
   - Then: `matches_pre_op: true`; `fingerprint_after` equals P exactly (64 hex); `view_fit_viewport` then capture `evidence/s142-after-undo.png`; the image matches `s142-before.png` by eye (link box back on the X offset, not moved on Y).
   - Then: `verify_state` on the FreeCAD main window expects the Model tree to hold an element named `BaseLink` → `satisfied`.
   - Cleanup: `document_close`.
6. S14-2-ARRAY (ad hoc, red-team RT-1 smoke):
   - Given: `document_create` label `uat142_array`; `feature_part_primitive` box `Base` 10x10x10 mm with placement base x=20 mm; `script_exec` (first line a comment) adds `ax = doc.addObject("App::Line","Axis")`, `a = doc.addObject("Part::LinkArrayPolar","Array"); a.LinkedObject = doc.getObject("Base"); a.Axis = ax; a.ShowElement = False`. `view_fit_viewport`; capture `evidence/s142-array-before.png`.
   - When: `script_exec` (first line a comment) turns the datum: `doc.getObject("Axis").Placement = App.Placement(App.Vector(0,0,0), App.Rotation(App.Vector(0,1,0),90))`.
   - Then: `fingerprint_after` differs from `fingerprint_before`; `changed` lists `Array`. `view_fit_viewport`, capture `evidence/s142-array-after.png`; the array copies are visibly in a different place than in the before image.
   - Then: `script_exec` with `recompute: false`, code `from freecad_buddy.usecases.fingerprint import fingerprint; result = fingerprint(doc)["digest"] == fingerprint(doc, fresh=True)["digest"]` → `value_repr` is `True`.
   - Cleanup: `document_close`.

## Grading
Grade every Then as written. Not met literally = FAIL with a cause class (product defect, test-case defect, harness limit, agent execution fault). Never retry a check to get a PASS.

## Output
Write `report.md` in the run folder:
- Rows: `TC-xx-yy | <Priority> | <PASS|FAIL (cause)|BLOCKED (reason)> | <evidence> | <note>`.
- For each PNG: one line saying what is on screen.
- FINDINGS: lines with request, raw output and the file:line.
- End state: FreeCAD still running (`fcb-freecad status` shows a pid), `document_list` empty.
