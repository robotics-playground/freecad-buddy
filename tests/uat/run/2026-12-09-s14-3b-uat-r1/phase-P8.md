# Phase P8 - agent P8 (TC-08)
Start 2026-12-10T01:30:00+07:00, end 2026-12-10T01:55:00+07:00. FreeCAD pids: 60056 (confirm gate on), 62178 (final, normal start). Driver scripts: `p8/lib.py`, `p8/t*.py`, `p8/h1.py` (MCP over :8765 and cua-driver CLI in the container). Watchdog exit 0.

| Scenario | Priority | Verdict | Evidence | Note |
|---|---|---|---|---|
| TC-08-01 | Critical | PASS | tc-08-01-before/after.png | All Thens met. Before and after read: same flat tan 20x20 sketch, no pad. Status-bar view size reads 7.35 vs 30.42 mm (label lag), picture identical. |
| TC-08-02 | Critical | PASS | tc-08-02-before/after.png | Volume 12000 before and after, doc list same, TempDoc `[]` also after failing preview. Both images show same 30 mm pad. |
| TC-08-03 | Critical | PASS | tc-08-03-before/after.png | runner Thens not graded. Before: flat sketch. After: 20x20x30 box. |
| TC-08-04 | High | PASS | tc-08-04-before/after.png | Agent check: before and after identical, sharp edges, no error colour. Note: `diff.touched` is `["Body"]` on a failed preview (Then only asserts `diff.new` = `[]`). |
| TC-08-05 | Medium | PASS | tc-08-05-before/after.png | GUI `off` = `{available:false, reason:"off"}`, `auto` = available true, schema rejects `sometimes`. H1: `available:true, reason:null` (allowed form). Both images same pad. |
| TC-08-06 | Critical | PASS | tc-08-06-before/after.png | String and object forms `matches_pre_op:true`; no expectation gives null + stated text; `expect_fingerprint:42` refused by schema. After image = flat sketch like before (redo arrow now enabled). |
| TC-08-07 | Critical | PASS | tc-08-07-before/after.png | Agent check: refused replay left one `Probe`; after tree Body, Probe, Probe2; no dialog; no extra geometry. |
| TC-08-08 | Critical | PASS | tc-08-08-before/refused/after.png | Refused image = before (flat sketch); after = 30 mm solid. |
| TC-08-09 | Critical | PASS | tc-08-09-before/refused/after.png | Refused = before (flat sketch); after = solid 30 mm tall (box, not double). |
| TC-08-10 | Critical | PASS | tc-08-10-before/after.png | Doc B (TC0810B) flat sketch in both, title/tab unchanged, A not activated. |
| TC-08-11 | Critical | PASS | tc-08-11-before/after.png | Agent check: after = wider 40x20 rectangle, no solid. Planted fault gave `cannot read the state of ... planted: state unreadable`. |
| TC-08-12 | High | PASS | tc-08-12-before/after.png | expires_at - call = 900.5 s; spent-not-expired gave already-authorized; after 906 s gave `has expired`. Images same apart from Probe/Probe3 in tree. |
| TC-08-13 | Critical | PASS | tc-08-13-before/refused/after.png | Refused = before; after = single 30 mm solid. (After status-bar size label stale, picture right.) |
| TC-08-14 | Critical | PASS | tc-08-14-before/after.png | Agent check: before and after identical flat sketch, no dialog. Note: my truncation at half body length (not a multiple of 4) gave `is not decodable`, not `invalid signature`; the Then names no length. Runner truncates to a multiple of 4. |
| TC-08-15 | Critical | PASS | tc-08-15-before/refused/after.png | Refused = before; after = extruded solid. |
| TC-08-16 | Critical | PASS | tc-08-16-before/refused/after.png | Refused = before; after = extruded solid. |
| TC-08-17 | Critical | FAIL (test-case defect) | tc-08-17-before/after/after2.png | Then "exactly 19 tools carry confirm" not met: live `tools/list` has 26 (extra: feature_loft, feature_sweep, feature_part_primitive, feature_part_boolean, feature_parameters_define, feature_set_expression, document_object_delete). All 26 refused with the same message (6 first tried with wrong args, re-run with valid args). Null confirm schema-refused. Save and STL succeed without confirm. Carve-out on Fillet OK, audit `mode:"display_state"`, marks restored. Previewed sample (set_parameters, body_create, sketch_create) OK. Before/after identical (box with filleted corner, sketch tip visible at lower left). Gate was on (no ENABLED log line). |
| TC-08-18 | Critical | PASS | tc-08-18-before/after.png, p8/tc-08-18-approve-unset.jsonl, p8/h1-18*.stderr | unset and `=1` OK; forged token `carries an invalid signature`; `=0` and `=true` refused with gate message; ENABLED line in stderr of unset and `=1` only; one approval line, `source:"FREECAD_BUDDY_AUTO_APPROVE"`, args_digest present, no preview_id. GUI golden box identical before/after. |
| TC-08-19 | High | FAIL (test-case defect) | tc-08-19-before/after.png | Then "previewable list is exactly 8 sketch_* and 11 feature_*, no document_*" not met: live list has 26 (8 sketch_*, 17 feature_*, plus `document_object_delete`). Other Thens met (message form for document_save, script_exec, no_such_tool; schema refusals; TempDoc `[]`). Images identical. |
| TC-08-20 | High | PASS | tc-08-20-before/after.png | Both `args.doc` calls refused with same message; successful preview applied to B refused `different document`. A (T0820A) flat sketch in both. First attempt had B active so fit on A returned INVALID_INPUT; re-ran with A created last. |
| TC-08-21 | Critical | NOT RUN (open-transaction Then) | tc-08-21-before/after.png | All other Thens met: empty-stack refusal, no fabricated fields, undo `OK` with `undo_count:0`, second undo refused, UndoMode 0 refusal, RECOMPUTE_ERROR naming Box, both script_exec `undo_steps:0`. Open-transaction Then: no way to leave a GUI transaction open (script_exec `doc.openTransaction` was undone normally, no refusal). Framing Then: empty doc, `view_fit_viewport` gave `SPEC_FAILED view_fit.nothing_to_frame`. Images: both empty viewport, tree shows only UndoProbe; Body gone. |

FINDINGS:
- test-case defect, TC-08-17: confirm-bearing tool count is 26, not 19 (stale vs tool catalog).
- test-case defect, TC-08-19: previewable set is 26 and holds `document_object_delete`; text says 19 and "no document_*".
- test-case defect, TC-08-21: open-transaction Then has no reproducer; empty-doc framing Then cannot return OK.
- test-case defect (ambiguity), TC-08-14: "truncated mid-body" outcome depends on cut length (`not decodable` vs `invalid signature`).
- harness limit, all GUI scenarios: floating Start Part / New Body panel at top right covers part of the 3D view (right of the part, subject fully visible, no verdict affected).
- observation, TC-08-04: failed preview reports `diff.touched: ["Body"]`.
- observation: status-bar view-size label lags one frame after a fit; pictures were right.
- observation: D-2 sketch remnant visible at lower-left corner of the padded model in TC-08-17 (also present in before and after, so no verdict effect).

LAUNCHES:
- 2026-12-10T01:31 pid 60056, `FREECAD_BUDDY_AUTO_APPROVE=0` (all scenarios except TC-08-18 H1 legs; TC-08-05 headless leg and TC-08-18 ran on H1 stdio hosts started per run with env unset / `=1` / `=0` / `=true`).
- 2026-12-10T01:54 pid 62178, no env (final), 0 documents open.
