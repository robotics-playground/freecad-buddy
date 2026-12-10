# UAT brief: Story 14.7b stale-shape warnings, run r1

Run folder (host): `tests/uat/run/2026-12-11-s14-7b-uat-r1/`. Container path: `/repo/tests/uat/run/2026-12-11-s14-7b-uat-r1/`.
Build under test: commit 3fe4bc92, addon installed in the `fcb-desktop` image, FreeCAD 26.3 GUI already started (pid in `curl -s http://127.0.0.1:18765/healthz`).

## Never
- git commit, reset, checkout, stash, switch, restore, clean, rebase, push.
- Edit `src/`, `tests/uat/testcases/`, `tests/uat/runner/`, `scripts/`, `benchmarks/`, `.knowledge-base/`. A wrong test case is a finding, not an edit.
- Open `benchmarks/*/heldout`.
- Delete files outside the run folder.
- Stop, start or restart FreeCAD or the container. Run FreeCAD on the host. Use `cua-vm`, host `cua-computer-use`, or host `freecad-buddy` MCP servers.

## Always
- Bridge calls: MCP server `freecad-buddy-docker` only. GUI: MCP server `cua-driver-docker` only.
- Every path in a tool argument is a container path. Write files only under `/repo/tests/uat/run/2026-12-11-s14-7b-uat-r1/evidence/` (exports may also go to `/tmp/uat147b/`).
- Screenshots: `get_window_state` with `screenshot_out_file=/repo/tests/uat/run/2026-12-11-s14-7b-uat-r1/evidence/<name>.png`, then `Read` the host copy at `tests/uat/run/2026-12-11-s14-7b-uat-r1/evidence/<name>.png` and describe what you see.
- After each GUI postcondition, call `verify_state` (with `include_screenshot: true` when useful). Any status other than `satisfied` is FAIL for that step (an absent element reads `unknown`, never `unsatisfied`).
- Find the FreeCAD window with `list_windows` for the healthz pid. Click by `element_token`; `invoke_menu` is refused on FreeCAD's menu bar. Fit the view with `view_fit_viewport` (bridge) or the Fit All toolbar button by token.
- Grade every expected result as written. Not met literally = FAIL (cause class: product / test case / harness).
- One document at a time. Close every document you open before you finish. End state: FreeCAD running, no document open (`document_list` empty).

## Part A: live stale-warning case (Story 14.7b)
Build in a new document `UAT147b`:
1. `feature_body_create` name `Body`; `feature_part_primitive` box `LoneBox` 5x5x5 mm at x = 50 mm.
2. `sketch_create` `Profile` on XY in `Body`; `sketch_add_geometry` a 20 x 10 mm rectangle, fully constrained (4 lines, 4 Coincident, 2 Horizontal, 2 Vertical, DistanceX/DistanceY of line 0 start = 0, DistanceX line 0 = 20, DistanceY line 1 = 10).
3. `feature_pad` `Pad` Length 8 mm; `feature_fillet` `Fillet` base `Pad`, edges `[{"kind":"mapped_name","object":"Pad","mapped_name":"Edge1"}]`, radius 2 mm.
4. `view_fit_viewport`; capture `a1-before-edit.png`. Expect: the tree shows Body with Profile, Pad, Fillet, and LoneBox; a padded block plus a small box are visible.
5. `feature_set_parameters` feature `Pad`, `{"Length": {"value": 12, "unit": "mm"}}`, `recompute: false`. Expect status OK, `post_verify.deferred: true`, `unverified` lists `Pad`.
6. Capture `a2-after-deferred-edit.png`. Expect: the tree shows Pad (and Body/Fillet) with FreeCAD's "touched"/needs-recompute mark; the 3D block still 8 mm high. Use `verify_state` on the `Pad` tree item (exists) = satisfied.
7. `export_step` objects `["Fillet"]`, path `/tmp/uat147b/fillet.step`. Expect status OK, `structured_content.warnings` = one entry `id: stale.unverified`, `detail.objects: ["Pad"]`; text names `Pad (unverified)`.
8. `verify_shape` object `Fillet`, checks `[{"fn":"is_valid_solid","expect":true}]`. Expect verdict OK and the same single `stale.unverified` warning for `Pad`.
9. `query_mass_properties` object `Fillet`. Expect status OK and the same warning.
10. `verify_export_step` with the export_id from step 7. Expect verdict OK and the same warning.
11. `query_mass_properties` object `LoneBox` and `verify_shape` object `LoneBox` (is_valid_solid). Expect status/verdict OK and NO `warnings` key.
12. `document_recompute`. Expect status OK, `unverified: []`.
13. Capture `a3-after-recompute.png` after `view_fit_viewport`. Expect: touched marks gone; block now visibly taller (12 mm). `verify_state` on the `Fillet` tree item (exists) = satisfied.
14. `verify_shape` `Fillet` with `[{"fn":"expect_bbox","expect":[20,10,12],"tol":{"abs":0.01}}]`, `query_mass_properties` `Fillet`, and `export_step` `Fillet` to `/tmp/uat147b/fillet-after.step`. Expect all OK with NO `warnings` key.
15. `document_close`.
Write every MCP response (verbatim JSON) for steps 5-14 to `evidence/a-responses.md`.

## Part B: TC-07 regression (export/verify)
From `tests/uat/testcases/TC-07-verification-and-export-pairing.md`, run in order: TC-07-04, TC-07-05, TC-07-06, TC-07-07, TC-07-08, TC-07-09, TC-07-17, TC-07-21. Follow each scenario as written, with its closing capture. Where the TC says `:8765`, the container proxy is that port inside the container; from the host the bridge is the `freecad-buddy-docker` MCP server. Extra check for every case: no result carries a `stale.*` warning (no deferred edit happens in TC-07). Name evidence `b-tc-07-xx-<what>.<ext>`.

## Output
Write `tests/uat/run/2026-12-11-s14-7b-uat-r1/REPORT.md` with:
- A table: `Step/TC | Result (PASS / FAIL (cause) / NOT RUN (reason)) | evidence file | note`.
- For every capture: one or two sentences of what you saw.
- `FINDINGS:` lines (or `FINDINGS: none`).
- End state: `document_list` output.
Reply with at most 10 lines: totals, failing rows, report path.
