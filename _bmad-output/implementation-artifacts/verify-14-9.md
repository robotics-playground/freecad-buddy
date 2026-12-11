# Verify 14.9: feature_freeze / feature_unfreeze and the D-4 GUI restore

Head verified: f370a670 (code afdbe32f + ea7c5da8). Base 31f8bfdd. Later commit 788ee25e holds
records only (`git diff f370a670 788ee25e -- src tests scripts benchmarks skills addon` is empty).
Verifier: verifier-14-9 (opus, medium). Evidence: `tests/uat/run/2026-12-11-s14-9-verify/`;
UAT: `tests/uat/run/2026-12-11-s14-9-uat-r1/`.

## Image

No rebuild. The installed addon `~/.local/share/FreeCAD/v26-3/Mod/FreeCADBuddy/freecad_buddy`
equals `git archive f370a670` `src/freecad_buddy`: 96 `.py`/`.json` files, same SHA-1 each.

## Gates (export of f370a670, `PYTHONPATH=<export>/src`)

| Gate | Command | Result |
|------|---------|--------|
| ruff | `uv run --no-sync ruff check src tests scripts benchmarks` | rc 0, "All checks passed!" |
| script checks | `check_imports`, `check_status_vocab`, `check_skill_shape`, `check_provenance`, `gen_schemas --check` | rc 0 each |
| external | `pytest tests/external -q` (gtimeout 1800) | 2433 passed, 15 failed, 6 skipped. The 15: `test_fcb_cua_wrapper` 13, `test_fcb_py_wrapper` 2 (host environment, known). The builder's 16th (`test_uat_runner_container`) is absent: this export is the commit, without the user's uncommitted `check_harness.py` |
| infc full | `full.sh /repo …/infc-full.log` in `fcb-desktop` | `Ran 1792 tests in 178.256s`, `OK (skipped=1)`, rc 0 |
| sweeps | `run_mcp_e2e.py`, `run_mcp_edge_cases.py` (host uv, H1 in the container) | 29/29, 14/14 |
| headless `tools/list` | `h1_tools.py` (H1 front as the sweep spawns it) | `57 tools; freeze: []` |
| validator hashes | registry vs `benchmarks.runner._validator_src_hasher` | `run_mutation` (the only entry this story changed, `5e3ec875…`) equals the hasher. 4 entries differ: `verify_export_stl`, `verify_export_3mf`, `verify_export_step`, `verify_render_tone`. The same 4 differ at base 31f8bfdd, so not from this story (hasher has no source list for 3 of them) |

Host pytest left `freecad-buddy-workdir/` only inside the export; the repo root has none.

## Falsification

Mutants applied to copies of the export (`mutants.py`, each replacement asserted unique). External:
the six freeze-related files (62 tests, baseline 62 passed). Infc: `infc.test_freeze` (12 tests,
baseline OK) from a private container copy `/tmp/fcb-verify-149/<mutant>`.

| Mutant | External (red tests) | Infc |
|--------|----------------------|------|
| M1 toggle an object whose state already matches (`differ` without the `is_frozen` filter) | 3: `…run_no_command_When_the_object_is_already_frozen`, `…toggle_only_the_unfrozen_object_When_the_request_is_mixed`, `…leave_the_set_unchanged_When_the_unfreeze_changes_nothing` | 2 fail (`…frozen_again`, `…join_the_set_when_it_is_unfrozen`) |
| M2 selection restore not in `finally` | 1: `test_Should_restore_the_selection_When_the_command_raises` | not run (no infc case raises) |
| M3 toggle an object in error | 2: `…report_the_error_and_toggle_the_others…`, `…leave_the_selection_and_the_undo_stack_When_the_only_object_is_in_error` | 1 fail (`…error…`) |
| M4a freeze becomes a batch step (`step_op_table`) | 1: `…out_of_the_step_and_preview_vocabularies…` | not run |
| M4b freeze becomes a preview op (`preview_op_table`) | 1: the same test | not run |
| M5 D-4 restore after an UNPROVEN rollback | 1: `test_Should_not_restore_When_the_rollback_is_not_proven` | 12 OK: survives (no infc case for an unproven rollback) |
| M6 `Modified` cleared although modified before (`if modified:`) | 1: `test_Should_never_set_modified_When_the_document_was_already_modified` | not run (GuiSession is Gui-only) |
| M7 `queries._status_string` back to raw `"Freezed"` | 1: `test_Should_report_no_error_When_the_object_is_frozen_and_healthy` | 2 fail (`FrozenReadersTest` query_object and tree) |
| M8 unfreeze does not join the unverified set | 1: `…unfreeze_and_join_the_unverified_set…` | 1 fail |

Every mutant turns at least one test red. Each mutant run also fails
`test_tree_text.py::…skill_catalog_is_parsed`: an artefact of the mutant copies, which carry no
`skills/` folder (baseline export with `skills/` passes it).

## Q map

| Q | Verdict | Evidence |
|---|---------|----------|
| Q1 toggle exactly the differing objects; error never toggled; unknown name `INVALID_INPUT` | PASS | M1, M3 red; live freeze; UAT TC-19-04 |
| Q2 idempotent, no command, no undo entry | PASS | live: second freeze `toggled: false`; `UndoNames` unchanged; M1 red |
| Q3 selection restored, also on raise; other document never toggled | PASS | live: `vf_b.B.Face1` kept, `B` `Valid`; M2 red |
| Q4 outside the bracket; not a step/preview; undo does not revert; no stray undo entry | FAIL (NR-1 only) | M4a/M4b red; live: `document_undo` undid `buddy: set parameters on Box 1`, F still `Freezed`; `UndoNames` of `vf_a` and of the active `vf_b` unchanged by the freeze. But with a task dialog open on the active document the freeze commits that dialog's `Edit Pad` entry (NR-1 probe) |
| Q5 GUI host only | PASS | headless list 57, no freeze; GUI proxy lists both (tools present on `freecad-buddy-docker`) |
| Q6 `frozen` list; `stale.frozen`; survives save/reopen | PASS | live rows 4-6 |
| Q7 unfreeze joins `unverified`; next recomputing call rebuilds and verifies | PASS | live row 8; M8 red |
| Q8 D-4 restore only after a proven rollback; `Modified` rule | PASS (external + UAT) | M5, M6 red externally; M5 survives infc (low gap, below); UAT TC-19-07 / TC-16-04 |
| Q9 CAP-7 at the recompute level (decision 51) | PASS | CAP-7 section |
| Q10 additive contracts; schemas drift-clean; no new status; import rule | PASS | `contracts/` diff is 4 added files + 6 export lines; `gen_schemas --check`, `check_status_vocab`, `check_imports` OK |
| Q11 gates | PASS | Gates section; UAT section |

## Live (container GUI FreeCAD 26.3, `freecad-buddy-docker`, fresh documents)

Documents: `vf_a` (`Box` 10 mm cube, `Cyl` r3 h20, `F` = fuse), `vf_b` (`B`), `vf_probe` (reads only,
`script_exec` `recompute: false`, `undo_steps 0`). Before the freeze: selection `[('vf_b','B',['Face1'])]`,
active document `vf_b`.

| # | Check | Result |
|---|-------|--------|
| 1 | `feature_freeze vf_a [F]` | `OK`, `{F, state frozen, status null, toggled true}`, `frozen ["F"]`. Probe: `F` `Freezed`, `Box`/`Cyl` `Valid`, `vf_b.B` `Valid`; selection `[('vf_b','B',['Face1'])]`; active still `vf_b`. PASS |
| 2 | Stray undo entry (`Std_ToggleFreeze` with `vf_b` active) | `vf_a.UndoNames` and `vf_b.UndoNames` identical before and after (3 and 1 `buddy:` entries, no `Toggle freeze`). PASS |
| 3 | Freeze twice | `OK`, `toggled false`, text "Froze 0 object(s); 1 already frozen." PASS |
| 4 | Upstream change `Box Length 20` | `OK`; `changed` lists only `Box`; `frozen ["F"]`; `verify_shape F expect_volume 1282.74` passes (unfrozen F would be 2282.74). PASS |
| 5 | `query_object F` / tree | `error: null`, `frozen: true`, warning `stale.frozen`; tree line `v [FUSE] F ~frozen`. PASS |
| 6 | `verify_shape` / `export_step` warn | both carry `stale.frozen` "F is frozen and FreeCAD never rebuilds it". (A first `export_step` to a missing folder `/tmp/fcb-verify-149/live/` returned `RECOMPUTE_ERROR` OCCError "Error writing to file"; my path error, not this story.) PASS |
| 7 | `document_undo` | undid `buddy: set parameters on Box 1`; `F` `Freezed`, volume 1282.74, `Box.Length` 10. PASS |
| 8 | Save, close, reopen (`/tmp/fcb-verify-149/vf_a.FCStd`) | reopened `query_object F`: `frozen: true`, `error: null`. PASS |
| 9 | `feature_unfreeze [F]`, then `Box Length 20` | unfreeze `OK`, `toggled true`, `unverified ["F"]`, `frozen []`, text names `document_recompute`. Next call: `OK`, `changed` `Box` and `F` (`F` volume 2282.74), `post_verify.passed true`, `unverified []`. PASS |

All live documents were closed without a save to the repo. No FCStd was written under the repo.

## CAP-7 (decision 51: recompute level)

Private copy `/tmp/fcb-verify-149/ref.FCStd` of `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd`
(never the original). `cap7_timing.py` (the builder's `time_raw.py`, n samples each way instead of
2n, and values chosen so every sample is a real change: 0.7, 0.5, 0.7 unfrozen; 0.5, 0.7, 0.5
frozen; start value 0.5). Times `doc.recompute()` inside FreeCAD via `script_exec`; one session; fuse
frozen with `feature_freeze` between the series. Evidence `cap7-timing.json`, `cap7-timing.log`.

| Fuse | Recompute s | Median | Fuse volume | `core_fins` volume |
|------|-------------|--------|-------------|--------------------|
| unfrozen | 46.90, 57.64, 58.40 | 57.64 s | 6774.413 <-> 6772.893 (rebuilt each time) | 1389.352 <-> 1391.071 |
| frozen | 0.32, 0.34, 0.37 | 0.34 s | 6772.893 every time, `Freezed`, state `Up-to-date` | 1391.071 <-> 1389.352 (still rebuilt) |

Ratio 0.34 / 57.64 = 0.59 % (line <= 40 %). PASS. The fuse is not rebuilt; FreeCAD leaves it
`Up-to-date`, not `Touched` (the doc mismatch the builder recorded). `seat_plug` reads `Null shape`
in every sample (decision 51); the first sample returned `RECOMPUTE_ERROR` `recompute.failed_objects`
`seat_plug` from `script_exec`, the timing inside it is still valid. The typed-call measurement stays
with 14.10. `feature_unfreeze` afterwards: `OK`, `unverified` `[merger_head, print_layout, seat_plug,
sherpa_core_with_deck]` (the first three were already in the set from the `recompute: false` scripts).

## NR-1 live probe (red team: a freeze while a human task dialog is open)

Fresh documents, FreeCAD restarted (pid 11733): `nr1_b` (`Bx`, then `Bx2`), `nr1_probe` (reads),
`nr1_a` (Body, rectangle sketch, `Pad` 10 mm), `nr1_a` active. The Pad task dialog opened by a
double-click on `Pad` in the Model tree (`cua-driver-docker`, foreground in the container); Length
typed, then Tab (the dialog writes `Pad.Length` on editing-finished; verified by `query_object`).
No `script_exec` ran while a dialog was open (it opens its own transaction); only `query_object`.
Undo lists read after each Cancel. Evidence `tests/uat/run/2026-12-11-s14-9-verify/nr1-*.png`.

| Run | While the dialog is open (Length typed) | Dialog after the call | After Cancel: `Pad.Length`, `nr1_a.UndoNames` head |
|-----|------------------------------------------|-----------------------|----------------------------------------------------|
| A: `feature_freeze nr1_b [Bx]` | 25 mm; freeze `OK`, `toggled: true`, `Bx` `Freezed` | still open (`verify_state` "Pad Parameters": satisfied; `nr1-04-after-freeze.png` shows Length `25.00 mm`) | **25 mm; new entry `Edit Pad` committed** (`nr1-05-after-cancel.png`: dialog gone, Pad kept). Cancel could not revert the human's edit |
| Control: no MCP mutation (one `query_object`) | 30 mm | open | 10 mm; no new entry. Cancel reverts as normal |
| B: `feature_set_parameters nr1_b Bx2 Length 20` (typed, other document) | 35 mm; `OK`, `undo_steps 1` on `nr1_b` | still open (`verify_state` satisfied; `nr1-07-after-typed.png`) | 10 mm; no new `nr1_a` entry. Cancel reverts |

Result: NR-1 REPRODUCED for the freeze. `Std_ToggleFreeze` opens its command transaction on the
active GUI document (`Gui/Command.cpp:726-731`), which commits the task dialog's pending `Edit Pad`
transaction (`App/Document.cpp:475`). The human's Cancel then reverts nothing, and the committed
entry stays on the undo stack. The typed bracket on another document does not do this (run B).
Not tested: a typed mutation on the active document itself while its dialog is open.

## UAT (fresh UAT runner, sonnet/low; `tests/uat/run/2026-12-11-s14-9-uat-r1/RESULTS.md`)

Private drawer copy `evidence/drawer-copy.FCStd` (SHA-1 `ef6e83ac…` = original; the original was
never opened in FreeCAD; never saved). FreeCAD restarted before the run.

| Case | Grade | Evidence (verifier read every PNG) |
|------|-------|------------------------------------|
| TC-19-01 | PASS | `toggled` true then false; selection `tc19_other.B.Face1` kept; no undo entry; typed edit of frozen `Box` -> `INVALID_INPUT "Box.Length is read-only"`; `Cyl Radius 0` -> `rolled_back_verified`, `Box` `Freezed`; `document_undo` leaves it. `tc-19-01.png`: snowflake overlay on `Box`, no dialog (the runner clicked the tree before this capture, after the checks) |
| TC-19-02 | PASS | `stale.frozen` on `verify_shape` and `export_step`; reopen reads `Freezed`; re-freeze `toggled: false` |
| TC-19-03 | PASS | unfreeze `unverified ["Box"]`, `frozen []`; `document_recompute` -> `unverified []`, State `Up-to-date` |
| TC-19-04 | PASS | `Bad` `state error`, `toggled false`; `Good` frozen; `Nope` -> `INVALID_INPUT "unknown object: Nope"`; selection and undo list unchanged |
| TC-19-05 | PASS | `SPEC_FAILED`, `freeze.not_applied`, `objects ["Box"]`, `Box` `Valid` |
| TC-19-06 | covered by the verifier's CAP-7 run (PASS, above) | `cap7-timing.json` |
| TC-19-07 (D-4) | PASS | `rolled_back_verified`, no `snapshot_path`; selection `duct_cover` only; `Modified` false. `tc-19-07-before.png` / `-after.png`: same tree rows and expansion, `duct_cover` highlighted, tab `drawer-copy : 1` without `*`; only the status-bar notification counter 2 -> 3 differs |
| TC-16-04 | PASS | `rolled_back_verified`, audit `snapshot_path null`, `changed []`, Length 6 mm, 25.5 s wall (upper bound, < 32 s); before/after PNGs identical (same framing, tree, no dialog) |

`verify_state`: the runner graded the visual checks from PNGs and called no `verify_state`. The
verifier's own `verify_state` calls (NR-1 probe, dialog present) returned `satisfied` each time.
Runner note "drawer fingerprint changed after the rolled-back edit": expected, `transaction.py:505-508`
(abort + recompute writes new B-rep bytes; the proof falls back to mass properties).

## Defects

1. **NR-1 (high impact, reproduced live).** `feature_freeze` / `feature_unfreeze` called while the
   human has a task dialog open on the active document (Pad edit, no selection gate) commits the
   dialog's pending transaction. The human's Cancel no longer reverts the edit, and an `Edit Pad`
   entry is committed to that document's undo stack. Violates Q4 ("no stray undo entry beyond
   FreeCAD's own") and the AD-38 promise that the freeze leaves the human's state alone. Red-team
   fix: refuse the call while `Gui.Control.activeDialog()` is true (a `SPEC_FAILED` code like
   `freeze.not_applied`), checked before `select_only`. The selection-gate case (TC-19-05) is
   already refused; this case is not.
2. Low (test gap): no infc case covers "no D-4 restore after an UNPROVEN rollback" (M5 survives
   infc); the external fake test catches it.

Pre-existing, not this story: 4 validator registry hashes differ from the runner hasher at base and
head (Gates table).

## Verdict

FAIL on one defect: NR-1. Everything else passes: gates, falsification (9/9 mutants red),
Q1-Q11, live rows 1-9, CAP-7 (0.59 %), UAT 7/7. Fix NR-1 (refuse while a task dialog is open,
with a test), then a focused re-verify of the freeze path and the NR-1 probe.

## Re-verify at ef60c1e4 (RT-1, RT-2, NR-1 fixes)

Code since f370a670: 6f00c2e9 (RT-1: `gui_session.py` restores `PickedPoints`; RT-2: the
`freeze.not_applied` text names the toggled objects, new `detail.toggled`) and e19151da (NR-1:
port method `task_dialog_open()` = `bool(Gui.Control.activeDialog())`; freeze and unfreeze refuse
first, `INVALID_INPUT` `freeze.task_dialog_open`, `data.started: false`). ef60c1e4 adds records only.
An interim extension at a0119272 (RT-1/RT-2 live) was superseded by this run; its infc was stopped.

Image rebuilt from the working tree at ef60c1e4 (`build_addon.py --release`, compose `--build`).
Installed `freecad_buddy` = `git archive ef60c1e4` (96 files, same SHA-1). Evidence:
`tests/uat/run/2026-12-11-s14-9-verify/ef60c1e4/`.

| Gate | Result |
|------|--------|
| ruff, 5 script checks, `gen_schemas --check` (export) | rc 0 each |
| external (export) | 2438 passed, 15 failed (`test_fcb_cua_wrapper` 13, `test_fcb_py_wrapper` 2: host environment), 6 skipped |
| infc full | `Ran 1792 tests in 167.979s`, `OK (skipped=1)`, rc 0 |
| sweeps | `run_mcp_e2e` 29/29, `run_mcp_edge_cases` 14/14 |
| headless `tools/list` | `57 tools; freeze: []` |

Mutant (export copy): the two lines `if port.task_dialog_open(): return _task_dialog_refusal()`
removed. `test_freeze.py` + `test_gui_session.py`: baseline 43 passed; mutant 2 failed:
`test_Should_refuse_and_touch_nothing_When_a_task_dialog_is_open[feature_freeze]` and
`[feature_unfreeze]`. The guard is pinned.

Live (container GUI, FreeCAD pid 308, fresh `nr2_a` (Ax box, Body, Pad 10 mm; active), `nr2_b` (Bx),
`nr2_probe`). Pad dialog opened by a double-click in the Model tree; Length typed and Tab, read
back by `query_object`; no `script_exec` while a dialog was open.

| Check | Result |
|-------|--------|
| NR-1: dialog open, Pad 25 mm; `feature_freeze nr2_b [Bx]` and `feature_unfreeze nr2_a [Ax]` | both `INVALID_INPUT`, `detail.code` `freeze.task_dialog_open`, `data.started false`, empty `structured_content`. Dialog still open (`verify_state` "Pad Parameters": satisfied; `nr1-01-refused-dialog-open.png` shows Length `25.00 mm`). PASS |
| Cancel after the refusals | `Pad.Length` 10; `nr2_a.UndoNames` unchanged (no `Edit Pad`); `nr2_b.UndoNames` unchanged; `Bx` `Valid`; no dialog. PASS |
| Freeze after the dialog closed | `feature_freeze nr2_b [Bx]`: `OK`, `toggled true`. PASS |
| Record only (decision 18): typed edit on the SAME document while its dialog is open (Pad 35 mm, `feature_set_parameters nr2_a Ax Length 8`) | `OK`, `undo_steps 1`; `changed` lists `Ax` and `Body` (volume 7000 = the human's 35 mm Pad: the bracket's before-state already held the pending edit). Dialog stayed open. After Cancel: `Pad.Length` 35, `UndoNames` gained `Edit Pad` below `buddy: set parameters on Ax 1`. The bracket's `openTransaction` commits the human's pending edit, as the builder read from the source. Not a 14.9 defect (decision 18); worth a note for whoever owns the bracket |
| RT-1: face picked by a click in the 3D view (`pp_b.PB.Face6`), `feature_freeze [PO]` | `getSelectionEx` before `[('pp_b','PB',['Face6'],[(10.4191, 11.1756, 20.0)])]`, after: identical; `PO` `Freezed`. PASS (same result at a0119272 on `pp_a`, `pp-01-after-freeze.png`: top face highlighted, status bar "Preselected: pp_a.PB.Face6 (10.42 mm, 11.18 mm, 20.00 mm)") |
| RT-2: partial freeze under `addSelectionGate("SELECT Part::Cylinder")`, `feature_freeze [PC, PB]` | `SPEC_FAILED`, `freeze.not_applied`, message "Std_ToggleFreeze froze PC but left PB not frozen: …", `detail.objects ["PB"]`, `detail.toggled ["PC"]`; `PC` `Freezed`, `PB` `Valid`. PASS |

All documents closed; no dialog open.

### Verdict at ef60c1e4

PASS. NR-1 is closed: the freeze and the unfreeze are refused while a task dialog is open, the human's Cancel still reverts, and no `Edit Pad` step appears. RT-1 and RT-2 pass live. Gates, infc, sweeps and the mutant are green. The earlier sections stay as verified at f370a670 (the "FAIL on NR-1" verdict there is superseded by this one). Open for the record only: a typed edit on the document whose task dialog is open commits that dialog's edit (decision 18, outside 14.9).
