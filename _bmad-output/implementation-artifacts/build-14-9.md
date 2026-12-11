# Build 14.9: feature_freeze and feature_unfreeze, and the GUI state after a rollback

Branch `feat/gui-responsiveness-14-9` from d4c1351a; code commit afdbe32f, records in the commit after it. Contract: AD-38, AD-5, AD-17, AD-28, AD-1; decision 50. Spec: `spec-14-9-feature-freeze.md`. Quality bar: `quality-bar-14-9.md`. Evidence folder: `tests/uat/run/2026-12-11-s14-9-builder/`.

## Change

- `contracts/gui_session.py` (new): `GuiSessionPort`, four methods: `capture(document)`, `restore(state, document, modified)`, `select_only(document, names)`, `run_command(name)`.
- `contracts/freeze.py` (new), `scripts/gen_schemas.py`, `contracts/jsonschema/freeze-result.schema.json` (generated): `FreezeResult {doc, objects, frozen, unverified}`, `FreezeObject {name, state, status, toggled}` (all required; `status` nullable). Additive.
- `usecases/freeze.py` (new): `feature_freeze` / `feature_unfreeze`. One `with_document` (registry lock once). Unknown name: `INVALID_INPUT` before any GUI call. `Error`/`Invalid` in `State`: `state: error` with the status text, never toggled. The diff comes from `shim.is_frozen`. Only the diff is selected; `Std_ToggleFreeze` runs once; the selection comes back in `finally` (a failing restore is logged, never raised). An object the command did not toggle: `SPEC_FAILED`, `detail.code` `freeze.not_applied`. Unfreeze: `registry.mark_unverified` on the toggled objects (decision 50 Q1).
- `usecases/transaction.py`: `set_gui_session`; `_bracket` captures the GUI state before `openTransaction` and restores it after a proven rollback (both proofs), on the document the proof returns (the reopened one on the snapshot path). Never after a commit or an unproven rollback. A capture or restore failure is logged and never fails the mutation.
- `hosts/gui_addon/gui_session.py` (new): `GuiSession` (FreeCADGui + Qt). Selection from `getCompleteSelection(0)`; `Modified`; the visible `Gui::TreeWidget`'s expanded rows (walked only through expanded rows) and scroll. `Modified` is written back only when it was false at capture.
- `hosts/gui_addon/bootstrap.py`: one `GuiSession` to `transaction.set_gui_session` and to `build_inline_handlers(gui_session=...)`.
- `hosts/tool_catalog.py`: `gui_session_specs()`; the two tools (`mutating=True`, 120 s, no `confirm`) register only with a GUI session; not in `tool_specs()`, so never a batch step, a preview operation or in `READS_GEOMETRY`. `hosts/rpc_proxy.py` `build_proxy_registry(gui=)`; `hosts/gui_external/entry.py` passes `gui=True`; the headless front does not.
- `adapters/mcp_server.py`: the `feature_` line of the server instructions names freeze and unfreeze (GUI only).
- `benchmarks/_registry/validators.yaml`: `run_mutation` `validator_sha` refreshed (`transaction.py` is hashed), as 6d4f0876 did.
- `scripts/automation/time_freeze.py` (new): CAP-7 timing over MCP.
- Tests: `tests/external/test_freeze.py`, `test_gui_rollback_restore.py`, `test_gui_session.py`, `test_freeze_wiring.py`, `gui_fake.py`; `tests/infc/test_freeze.py` (8). UAT: `tests/uat/testcases/TC-19-freeze-and-unfreeze.md` (7 cases), rows in `test-plan.md` and `coverage-matrix.md`.

## Container probes before the code (FreeCAD 26.3 GUI)

`probe/p1.json`, `p2.json`, `p3.json`:
- `Std_ToggleFreeze` on a selection made by `addSelection` runs synchronously, adds no undo entry (target or active document), sets GUI `Modified`, and leaves another document's selection and objects alone.
- A frozen fuse stays `Up-to-date` (not `Touched`) with its volume when an input changes; `doc.undo()` and `abortTransaction` leave it frozen; unfreeze leaves it `Touched`; an empty selection makes the command a no-op; a selection gate makes `addSelection` select nothing.
- D-4 cause (drawer copy, `Length 0` on `duct_pilot`): the tree row `/drawer/drawer` expands and the scroll moves 0 -> 25 inside the call (FreeCAD shows the object while it is in error, `Gui/Tree.cpp:3684-3714`); `Modified` false -> true; the selection did not move in two runs (with and without a selected object). A restore right after the call held: no timer needed, so the tree restore is in (decision 50 Q2, about 40 lines).

## Gates

| Gate | Result |
|------|--------|
| ruff check (changed files) | clean; `ruff format --check`: only `hosts/gui_addon/bootstrap.py:331` differs, pre-existing at d4c1351a (not touched) |
| check_imports, check_status_vocab, check_skill_shape, check_provenance, `gen_schemas --check` | OK |
| External, export of the working tree, `PYTHONPATH=<export>/src` | 2429 passed, 16 failed, 6 skipped. The 16: `test_fcb_cua_wrapper` 13, `test_fcb_py_wrapper` 2 (host environment), `test_uat_runner_container::...late_session_script...` 1 (asserts the readlink form that the user's uncommitted `tests/close-loop/check_harness.py` replaces; the export carries that working-tree file) |
| Full infc, container (`full.sh`) | `Ran 1788 tests` `OK (skipped=1)` (`infc-full-final.log`) |
| `run_mcp_e2e.py` / `run_mcp_edge_cases.py`, rebuilt image | 29/29, 14/14; headless `tools/list` 57 tools, no freeze tool |
| Validator hash | refreshed (`run_mutation`) |

## CAP-7 timing (decision 50 Q3; reference COPY `ref-copy.FCStd`, private container copy, FreeCAD 26.3 GUI, amd64 under Rosetta)

The typed fin change cannot pass on this copy in this container, frozen or not: any `sensor_parameters` change leaves `seat_plug` a null shape (the decision-41 note, a 14.10 item), so `feature_set_parameters` fails and rolls back from the snapshot. Tried `axis_minus_x` +0.2 (the research parameter; it also feeds `seat_plug`) and `right_fin_round_radius` +0.2 (fins only): both `RECOMPUTE_ERROR seat_plug: Null shape`, `rolled_back_via_snapshot`, about 190 s, past the 120 s budget (`TIMEOUT`, then `bridge.busy` and `document-suspect` refusals, as designed). `seat_plug` does not depend on `core_fins` or the fuse (probe: not in their `InListRecursive`).

So CAP-7 is measured where the freeze acts, FreeCAD's own recompute: `time_raw.py` + `probe/p5_recompute.py` set `sensor_parameters.right_fin_round_radius` (0.7 / 0.5 mm, alternating) and time `doc.recompute()` inside FreeCAD through `script_exec`, 6 samples each way, one session, the fuse frozen with `feature_freeze` between the two series. Evidence `timing-raw.json`.

| Fuse | Recompute s (6 samples) | Median | Fuse volume | `core_fins` volume |
|------|-------------------------|--------|-------------|--------------------|
| unfrozen | 49.95, 62.48, 60.39, 53.28, 55.78, 58.16 | 56.97 s | 6774.41 <-> 6772.89 (rebuilt every time) | 1389.35 <-> 1391.07 |
| frozen | 0.28, 0.39, 0.35, 0.38, 0.36, 0.19 | 0.355 s | 6774.41 every time (not rebuilt), `Freezed` | 1389.35 <-> 1391.07 (still rebuilt) |

Ratio 0.355 / 56.97 = 0.6 % (line: <= 40 %). PASS at the recompute level: the frozen fuse is not rebuilt, the fins are. Not measured: the whole typed call (bridge cost added on top), blocked by `seat_plug`. `feature_unfreeze` afterwards: `OK`, the fuse in `unverified`. Leader decision: CAP-7 is accepted at the FreeCAD recompute level (56.97 s -> 0.355 s, fuse not rebuilt). The typed-call measurement moves to Story 14.10, together with the `seat_plug` long-edit item (decision 41 note).

## UAT (container GUI, FreeCAD 26.3, final image)

Driver `uat_tc19.py` (raw MCP; the host tool cache does not know the new tools) and `cua-driver-docker`. Evidence `uat-a.json` .. `uat-e2.json`, `smoke-1.txt`, screenshots inspected.

| Case | Result | Evidence |
|------|--------|----------|
| TC-19-01 freeze twice, selection, undo | PASS. First `toggled: true`, second `toggled: false`; `Box` `Freezed`, `Cyl` and the other document's `B` not; selection `tc19_other.B.Face1` before and after; `UndoNames` unchanged by the freeze; typed edit of the frozen `Box` -> `INVALID_INPUT "Box.Length is read-only"`; failing `Cyl Radius 0` -> `RECOMPUTE_ERROR`, `rolled_back_verified`, `Box` still `Freezed`, Length 10; `document_undo` (undid Cyl) -> `Box` still `Freezed` | `tc-19-01.png`, `tc-19-01c.png` (snowflake icon on `Box`, `B` selected, no dialog); `verify_state` tree item `Box`: satisfied |
| TC-19-02 stale warnings, save and reopen | PASS. `verify_shape` and `export_step` carry `stale.frozen`; saved, closed, reopened: `Freezed`; `feature_freeze` again `toggled: false` | `uat-b.json` |
| TC-19-03 unfreeze joins the set | PASS. `unverified: ["Box"]`, `frozen: []`; `document_recompute` -> `unverified: []`; `State` `Up-to-date`. Smoke: a fuse frozen while its input changed rebuilt from 1494.8 to 3494.8 mm3 at that recompute | `uat-b.json`, `smoke-1.txt` |
| TC-19-04 error object, unknown name | PASS. `Bad` `state: error`, `status "Length of box too small"`, `toggled: false`, `Good` toggled; `[Good, Nope]` -> `INVALID_INPUT unknown object: Nope`; selection and `UndoNames` equal before and after both calls | `uat-c.json` |
| TC-19-05 selection gate | PASS. `SPEC_FAILED`, `freeze.not_applied`, `objects: ["Box"]`; `Box` stays `Valid` | `uat-d.json` |
| TC-19-06 CAP-7 | PASS at the recompute level (0.6 %); the typed call is blocked by `seat_plug` (timing section) | `timing-raw.json`, `timing.json` (the failed typed runs) |
| TC-19-07 = TC-16-04 re-run (D-4) | PASS, twice. `Length 0` on `duct_pilot`: `RECOMPUTE_ERROR`, `rolled_back_verified`, `changed: []`. Selection `drawer_uat.duct_cover` before and after; GUI `Modified` false before and after; Model tree expanded rows `['/drawer-uat']` and scroll 0 before and after (`probe/p3.json` `uat_before` / `uat_after`). Before and after PNGs: same five collapsed roots, `duct_cover` highlighted, no `*` in the title or the tab. Run 1 `verify_state` with `selected: true` on the tree item returned `unknown` (`multi_match`: three `duct_cover` items), so run 2 checked the unique Selection View item `drawer_uat#duct_cover`: satisfied | `tc-19-07-before.png`, `tc-19-07-after.png`, `tc-19-07-after-run2.png`, `uat-e2-run1.json`, `uat-e2.json` |

D-4 (deferred-work, verify-14-3b): closed by this story for the `rolled_back_verified` path (UAT) and the snapshot path (external outcome test; not reproduced in UAT). Before the fix, the probe on the same copy showed `Modified` true, `/drawer/drawer` expanded and scroll 25 after the same edit. The "selection moves to `rear_vents`" part of D-4 did not reproduce in four runs.

## Review (Blind opus high, Edge opus high, Gap sonnet medium)

Triage table in the spec. Patched: host wiring tests (each deletion now fails one test), tree filter `Gui::TreeWidget`, tree walk through expanded rows only, lazily filled rows, `doItemsLayout` before the scroll, snapshot-path restore onto the reopened document (outcome test), freeze restore failure logged not raised, `FreezeObject.status` required-and-nullable, fake undo list that can fail, partial and unfreeze `not_applied` tests, TC-19-01/06 corrected, timing script under `scripts/automation/`, server instructions line. Rejected with evidence: typed edit on a frozen object (refused read-only, live), dependents after unfreeze (the close sweeps the whole document for `isValid()`), proxy handlers over `None` (proxy forwards by name), freezing an unverified member (AD-5 says it stays), label-keyed rows (limit recorded), stale `last_run` (precedent). Deferred (deferred-work.md): real `GuiSession` only checked by manual UAT; a frozen object in error reads as error (AD-38 single detector).

## Mismatches with docs (not edited; for the epic-close doc fix)

1. AD-38, mcp-tools-design §3.11 and integration-mcp-freecad §5: "`feature_unfreeze` triggers one rebuild". FreeCAD's unfreeze only touches the object (`App/DocumentObject.cpp:246-260`); the tool adds it to the unverified set and the next recomputing call (or `document_recompute`) rebuilds and verifies it (decision 50 Q1).
2. §3.11 output schema: the result also carries `unverified` (decision 50), and `status` is required-and-nullable.
3. AD-38 / §3.11: "`Std_ToggleFreeze` opens its own `Toggle freeze` transaction". Probe p1: the call adds no undo entry (no property value changes), so `document_undo` never consumes a freeze step.
4. verification-design §1.6 / AD-5: "its properties are read-only". Probe p2: a Python property write on a frozen object is accepted; the typed tools refuse it because their own precheck reads the read-only status (`INVALID_INPUT "<obj>.<prop> is read-only"`). `script_exec` can still write it (no rebuild follows).
5. Decision 50 Q3 / quality bar Q9 say the frozen fuse "stays touched"; FreeCAD leaves it `Up-to-date` (probe p2). The measured signal is "not in `mutation.changed`, volume unchanged". TC-19-06 uses that.
6. (Fixed in round 2, below.) `query_object` reported `error: "Freezed"` for a frozen object.

## Round 2: a frozen object never reads as an error (leader item)

Every reader of `getStatusString()` or of the error tokens in `State` was checked (`grep getStatusString|"Invalid"|"Error"` over `src/`):

| Reader | Before | Change |
|--------|--------|--------|
| `queries._status_string` (`query_object` `error`, `query_tree_summary` `!status` and the errored-objects line) | `"Freezed"` reported as an error; the tree line read `v [FUSE] Fuse (+2) !Freezed` | fixed: a frozen object (`shim.is_frozen`) has no error; `query_object` gains `frozen` (additive); the tree line gains `~frozen` (`tree_text.node_line`; tool description and `skills/freecad-fundamentals/references/tree-codes.md` updated). A frozen object in error reports its text first, so it stays an error |
| `documents.recompute_error_state` (`document_recompute`, `verify_recompute`, `touched_objects`, open seed) | frozen already not an error (14.7a) | none; infc test added |
| `transaction._invalid_objects` (`post_verify` step 1), `tnp_guard` layer 0 | read `isValid()`, which a freeze does not clear | none; infc test added |
| `preview._error_sweep`, `screenshot`, `unverified` close | skip frozen already | none |
| `features._part_boolean_result_check` | reads the new boolean's own state, which cannot be frozen when the check runs | none |
| `freeze._in_error` | `Error`/`Invalid` only | none |

Tests (red before, green after): infc `FrozenReadersTest` `query_object` and tree cases (failed with `'Freezed' is not None` and `'~frozen' not found in 'v [FUSE] Fuse (+2) !Freezed'`); external `test_query_status.py` (2) and `test_tree_text.py` frozen marker. Checks that were already green and now pinned: a fin-style input change of a frozen fuse commits `OK` with `post_verify.passed`, the fuse not in `changed`, still frozen, volume unchanged; `document_recompute` and `verify_recompute` pass on that document.

Evidence: full infc `Ran 1792 tests` `OK (skipped=1)`; external export 2432 passed, the same 16 failed (cua_wrapper 13, py_wrapper 2, uat_runner_container 1), 6 skipped; ruff, `check_skill_shape`, `check_provenance` clean; on the rebuilt image `run_mcp_e2e` 29/29 and `run_mcp_edge_cases` 14/14; live GUI (`round2-live.txt`): a frozen box reads `query_object` `error: null`, `frozen: true`, and the tree line `v [BOX] Box ~frozen`.

## Smell check

Long Parameter List: `transaction._bracket` gains no parameter (module setter, like `confirm.set_approval_sink`). Feature Envy: none. Duplicated Code: two error-state sets (`freeze._ERROR_STATES` vs `documents._RECOMPUTE_ERROR_STATES`) differ on purpose (`Touched` is not an error for freeze). Primitive Obsession: tree rows keyed by label path (recorded limit). Dead Code: none. Speculative Generality: the port has the four methods the two tools and D-4 use.

## Round 3: red-team lows (redteam-14-9.md)

- RT-1: `GuiSession` kept only the sub-element names, so a restored face pick lost its point. `capture` now keeps each sub-element's point from `PickedPoints` (aligned with `SubElementNames`, `Gui/Selection/SelectionObject.cpp:46-55`), and `restore` passes it to `addSelection(doc, obj, sub, x, y, z)`. With no aligned point list the sub-element comes back without a point. Test `test_Should_put_back_the_pick_point_When_a_face_was_picked_at_a_point` (the fake now models `PickedPoints`).
- RT-2: a partly applied toggle's `freeze.not_applied` text named only the refused objects. It now reads `Std_ToggleFreeze froze A but left B not frozen: ...`, and `detail.toggled` lists the objects that did change (additive). Test `test_Should_name_the_frozen_and_the_refused_objects_When_only_one_of_two_applies`, red before.

Gates (host only; the verifier owns `fcb-desktop`, so no infc and no image rebuild this round): ruff clean; check_imports, check_status_vocab, check_skill_shape, check_provenance, `gen_schemas --check` OK; external export 2434 passed, the same 16 failed (cua_wrapper 13, py_wrapper 2, uat_runner_container 1), 6 skipped. No infc test reads either changed path (`tests/infc/test_freeze.py` uses its own port).

## Round 4: NR-1, refuse a freeze while a task dialog is open (verify-14-9.md)

Cause: `Std_ToggleFreeze` opens its own transaction, and FreeCAD commits the active transaction when a new one opens (`App/Document.cpp:411-412`), so a human's pending task-dialog edit (Pad, unsaved Length) was committed as "Edit Pad" and its Cancel no longer reverted it, even when the freeze named another document.

Fix: `GuiSessionPort.task_dialog_open()` (`FreeCADGui.Control.activeDialog()`, any document, `Gui/TaskView/TaskDialogPython.cpp:166-178`). `feature_freeze` / `feature_unfreeze` check it first and refuse before any read or GUI call: `INVALID_INPUT`, `detail.code` `freeze.task_dialog_open`, `detail.data.started: false`, text "Ask the human to finish or cancel the dialog, then call again." No existing gate for an open human edit exists in the bridge (grep `activeDialog|task dialog|in_edit`), so the code is new under the existing status (AD-17). Tool descriptions say so.

Tests: external `test_Should_refuse_and_touch_nothing_When_a_task_dialog_is_open` (freeze and unfreeze; red before): refused, no port call, selection and undo list untouched, states unchanged; `GuiSession.task_dialog_open` against the fake `FreeCADGui.Control`. The console host has no task dialog, so the live check is the verifier's.

Same-document question (report only, decision 18 territory, not changed): a typed mutation on the document whose task dialog is open goes through `run_mutation`, whose `document.openTransaction("buddy: ...")` commits the human's pending transaction first (same `Document.cpp:411-412`). The human's edit then sits as its own undo entry before the bridge's; a failed bridge mutation aborts only its own transaction, and the human's Cancel no longer reverts the committed edit. The rollback snapshot also holds the human's pending values. By source reading, not run live (the verifier owns the container). A gate would sit in `run_mutation` behind the same port method; decision 18 accepted this risk, so it is the leader's call.

Gates (host only): ruff clean; the 5 checks OK; external export 2437 passed, the same 16 failed, 6 skipped. `tests/infc/test_freeze.py`'s stand-in port gained `task_dialog_open` (returns False); infc not re-run this round (container owned by the verifier).
