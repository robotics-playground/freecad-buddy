---
title: 'Story 14.9: feature_freeze and feature_unfreeze, and the GUI state after a rollback'
type: 'feature'
created: '2026-12-11'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: d4c1351a
context:
  - _bmad-output/implementation-artifacts/quality-bar-14-9.md
  - _bmad-output/planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/mcp-tools-design.md#3.11
  - _bmad-output/planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/integration-mcp-freecad.md#5
  - .knowledge-base/technical/standards/global/commenting.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A heavy object (the reference copy's `sherpa_core_with_deck` fuse, 17–20 s a rebuild) is rebuilt by every change to one of its inputs, so a fin parameter change costs about 27 s. The agent has no tool to take it out of recompute. Also (D-4): a failed typed edit that rolls back by proof leaves the GUI changed: the selection moves, the Model tree expands and scrolls, and the title shows `*`.

**Approach:** Two GUI-host tools `feature_freeze` / `feature_unfreeze` (AD-38) drive `Std_ToggleFreeze` once on exactly the objects whose state differs from the request, then restore the human's selection. One GUI-session port (contract in `contracts/`, FreeCADGui code in `hosts/gui_addon/`) serves the tools and the AD-5 bracket; the bracket uses it to restore the selection and the modified flag after a proven rollback.

## Boundaries & Constraints

**Always:** Detect state only with `shim.is_frozen` (`getStatusString() == "Freezed"`). An object in error (`Error`/`Invalid` in `State`) is reported `state: "error"` with its status text and is never toggled. Selection restore runs in a `finally`. The freeze call is outside the AD-5 bracket: no gate fingerprint, no snapshot, no post-verify, no `run_mutation`; `mutating=True`, no `confirm`; the listener writes its one audit pair. Additive contracts only (AD-17, AD-28). FreeCADGui and Qt only in `hosts/gui_addon/` (AD-1). Take the registry lock once (decision 41).

**Never:** a batch step or a `preview_dry_run` operation; registered on the headless host or in the headless front's `tools/list`; a new status; a design-doc edit (mismatches go to the record); a second frozen detector; FreeCAD on the host.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Freeze | `objects: [A]`, A unfrozen | `OK`; `objects: [{name: A, state: frozen, status: null, toggled: true}]`; `frozen` lists A; selection as before | N/A |
| Twice | A already frozen | `OK`; `toggled: false`; no command run | N/A |
| Mixed | `[A, B]`, A frozen, B not | only B selected and toggled | N/A |
| Error object | A in error | `state: error`, `status` = error text, `toggled: false`; others proceed | N/A |
| Unknown name | `[Nope]` | nothing toggled | `INVALID_INPUT` naming it |
| Command did not apply | selection gate (human in an edit dialog) | objects keep their state | `SPEC_FAILED`, `detail.code` `freeze.not_applied`, objects listed |
| Unfreeze | A frozen | `state: unfrozen`, `toggled: true`; A Touched and in `unverified` | N/A |
| Rollback | failed typed edit, rollback proven | selection as before; `Modified` cleared only when it was false before | no restore on commit or unproven rollback |

## Decisions (leader, decision 50)

- Q1: unfrozen objects join the unverified set; the next recomputing call's close rebuilds and verifies them once. The tool description says so, and that `document_recompute` forces it. The AD-38 / §3.11 "triggers one rebuild" wording is a doc mismatch recorded in `build-14-9.md`.
- Q2: restore selection and `Modified`; restore tree expansion and scroll only after a container probe confirms the cause, and only if it fits in about 80 lines with no deferred timer. Else ship selection plus `Modified` and report.
- Q3: CAP-7 passes when the frozen fuse is not rebuilt (stays `Touched`, shape entry unchanged) AND the frozen median `axis_minus_x` change is <= 40% of the unfrozen median, n=3 each, same session, private copy of the reference COPY.
- `Modified` is restored only when the document was unmodified before the call AND the rollback is proven.
- A test proves that an unknown name and an error object leave the selection and the undo stack unchanged.
- `GuiSessionPort` has no method beyond what the two tools and D-4 use.
- TC-16-04 runs on a private COPY of the drawer; no original under `3d-printer-ender2v2` is opened or saved.

</frozen-after-approval>

## Code Map

- `usecases/shim.py:495-512` -- `is_frozen`, `frozen_objects`: reuse; no second detector.
- `usecases/stale.py` -- `stale.frozen` warnings already in `verify_*`/`export_*` (14.7b): reuse, no change.
- `usecases/unverified.py:70-100`, `documents.py:498` `mark_unverified` -- close skips frozen; Q1 A joins unfrozen objects here.
- `usecases/transaction.py:_bracket` (lines 789-955) -- capture GUI state before `openTransaction`; restore after `_prove_rollback` succeeds (both proofs).
- `usecases/view_fit.py`, `contracts/render.py:131 ViewportPort`, `hosts/gui_addon/viewport.py` -- the pattern: Protocol in contracts, Gui-free use case, GUI implementation injected by `bootstrap.py:156`.
- `usecases/confirm.py:433 set_approval_sink`, `view_fit.py:49 set_audit_sink` -- the module-level setter pattern for host-installed collaborators.
- `hosts/tool_catalog.py:2350 build_inline_handlers` -- add the freeze specs only when a GUI session port is given. `hosts/rpc_proxy.py:177 build_proxy_registry` -- the proxy builds `tools/list` from local specs: add a `gui` flag; `gui_external/entry.py:162` passes it, `headless/entry.py:192` does not.
- `adapters/rpc_listener.py:476-504` -- writes the audit pair for a mutating tool with no mutation block: no change.
- `usecases/unverified.READS_GEOMETRY`, `tool_catalog.preview_op_table` -- step and preview vocabularies: freeze stays out (tests only).
- FreeCAD: `Gui/CommandFeat.cpp:203-229` (toggles `getCompleteSelection()`, all documents; inactive on an empty selection), `Gui/Selection/Selection.cpp:2304,2461,2651` (`addSelection`, `clearSelection`, `getCompleteSelection(0)`), `Gui/Command.cpp:717-753` (transaction on the active GUI document).

## Tasks & Acceptance

**Execution:**
- [x] `contracts/gui_session.py` (new), `contracts/__init__.py` -- `GuiSessionPort` Protocol, exactly four methods: `capture(document) -> object` (opaque: complete selection of all documents, the document's GUI `Modified`, Model tree expanded rows and scroll), `restore(state, document, modified: bool) -> None` (selection and tree always, mapped onto `document`, the one the call ends with; `Modified` written back only when `modified` is true and it was false at capture), `select_only(document, names) -> None` (clear every document's selection, then select exactly `names`), `run_command(name) -> None`.
- [x] `contracts/freeze.py` (new), `scripts/gen_schemas.py`, `contracts/jsonschema/freeze-result.schema.json` -- `FreezeResult` per mcp-tools-design §3.11 plus `unverified` (Q1).
- [x] `usecases/freeze.py` (new) -- `feature_freeze`/`feature_unfreeze(registry, port, doc, objects)`: one `with_document`, diff by `is_frozen`, error objects, select exactly the diff, run once, re-read, restore selection in `finally`, `freeze.not_applied`, Q1 join.
- [x] `usecases/transaction.py` -- `set_gui_session(port)`; capture before the transaction; restore after a proven rollback.
- [x] `hosts/gui_addon/gui_session.py` (new), `bootstrap.py` -- FreeCADGui implementation; one instance to the catalog and to `transaction.set_gui_session`.
- [x] `hosts/tool_catalog.py`, `hosts/rpc_proxy.py`, `hosts/gui_external/entry.py` -- GUI-only specs (`mutating=True`, budget 120 s, no `confirm`).
- [x] `tests/external/test_freeze.py`, `tests/external/test_gui_rollback_restore.py`, catalog tests -- matrix rows with fakes; registration GUI only; not a step, not previewable; restore only on proven rollback.
- [x] `tests/infc/test_freeze.py` -- `Freeze="1"` fixture + recording port: frozen read, no command on a double freeze, unfreeze calls the port with only that name and joins the set (Q1), error object, headless bracket with no port unchanged.
- [x] `tests/uat/testcases/TC-19-freeze-and-unfreeze.md` (new) -- the UAT cases below.
- [x] Container probe (undo list after a freeze, tree-expansion cause): see Design Notes.
- [x] Container CAP-7 timing, UAT, TC-16-04 re-run, sweeps (results in `build-14-9.md`): done by the build orchestrator after the code lands, not by the implementation agent (one agent at a time owns `fcb-desktop`; the implementation agent may run infc in it).

**Acceptance Criteria:**
- Given the fuse frozen on the reference copy, when `axis_minus_x` changes, then the fuse is not rebuilt and the call meets the Q3 line (UAT/timing, container GUI).
- Given a freeze, then `document_undo` and an aborted mutation leave the object frozen, and the freeze adds no undo entry the agent's next `document_undo` would consume (container probe; else recorded).
- Given a frozen object, when the document is saved, closed and reopened, then it reads frozen (infc fixture exists; UAT real).
- Given a frozen object in scope, `verify_shape` and `export_step` carry `stale.frozen` (UAT live; infc exists).
- Given the headless host, `tools/list` has no freeze tool (external; sweep).
- Given TC-16-04, after the proven rollback the selection and title are as before (UAT); the tree per Q2.

## Implementation Notes

- `GuiSessionPort.restore` takes the document the call ends with. After a `rolled_back_via_snapshot` proof that is the reopened document, under the snapshot file's `Name`; the captured document's selection entries and its `Modified` flag are written to it.
- The bracket captures the GUI state before every `openTransaction` on the GUI host, including commits. The capture reads only the `Gui::TreeWidget` Model tree and descends only into expanded rows. A capture or restore that raises is logged and never fails the mutation; a freeze logs a failed selection restore and still reports the toggle.
- `tests/infc/test_freeze.py` toggles the freeze bit with a patched reload (`Document.load`), since FreeCAD has no Python call for it. The real `Std_ToggleFreeze` path runs only in UAT TC-19.
- Extra: `tests/external/test_gui_session.py` covers `GuiSession` against fake `FreeCADGui`/`PySide` modules.
- Doc mismatch for `build-14-9.md`: AD-38 and mcp-tools-design §3.11 say `feature_unfreeze` "triggers one rebuild"; the code joins the unverified set instead (decision 50, Q1).

## Spec Change Log

## Review Triage Log

Round 1 (Blind opus high, Edge opus high, Gap sonnet medium) on the diff from d4c1351a. Live GUI smoke (`tests/uat/run/2026-12-11-s14-9-builder/smoke-1.txt`) used as evidence.

| Layer | Finding | Verdict | Route / evidence |
|-------|---------|---------|------------------|
| Gap | bootstrap/entry wiring (`set_gui_session`, `gui_session=`, `gui=True`) has no test; deleting any line keeps tests green | medium | patch: wiring tests |
| Gap | real `GuiSession` only tested against fakes | medium | defer: real-GUI check is UAT TC-19 in `fcb-desktop`; no CI GUI leg exists |
| Blind | TC-19-06 says the frozen fuse stays `Touched`; probe p2 shows `Up-to-date`, volume unchanged | medium | patch TC-19-06 pass rule. Same wording sits in the frozen decision block (Q3): reported to the leader, not edited |
| Blind | TC-19-01 abort step edits the frozen box: unreachable | medium | patch TC: live smoke shows a typed edit on a frozen object is refused before the bracket (`INVALID_INPUT F.Refine is read-only`) |
| Blind | typed edit on a frozen object has no defined behaviour | false | live smoke: `feature_set_parameters F Refine` -> `INVALID_INPUT "F.Refine is read-only"`, nothing written |
| Blind, Edge | a frozen object in error reads as error: never unfrozen, missing from `frozen` | low | defer: AD-38 and §3.11 mandate this reading (one detector; error first); reaching it needs an object in error at freeze time; a second detector is banned |
| Blind, Edge, Gap | capture walks every tree row before every GUI mutation | medium | patch: walk expanded rows only; timing on the reference copy in CAP-7 |
| Blind | `_model_trees` takes any visible `QTreeWidget` | low | patch: `Gui::TreeWidget` only (probe class name) |
| Blind, Edge, Gap | rows keyed by label text; sibling rows with one label share a key | low | reject: needs item identity data FreeCAD does not expose to Python; only expansion of same-label siblings can differ; recorded as a limit |
| Blind, Edge | snapshot-path rollback reopens under a new Name; selection and `Modified` skipped; test checks only the call | medium | patch: pass the reopened document to `restore`, map the Name; outcome test |
| Blind | fake `UndoNames == []` asserts cannot fail | low | patch: fake command adds an entry |
| Blind | no partial `not_applied` test, no unfreeze `not_applied` test | low | patch: two tests |
| Blind | dependents of an unfrozen object are not in the set | false | the close's `post_verify` step 1 sweeps every object of the document for `isValid()` (`transaction.py:342`), so a broken dependent fails the close |
| Blind | `validators.yaml` `last_run` belongs to the old SHA | low | reject: same practice as 6d4f0876 (hash refreshed, score kept); the gate's own runner re-scores |
| Blind | `FreezeObject.status` always sent but optional | low | patch: required-and-nullable |
| Blind | TC-19-06 uses a script in an untracked run folder | low | patch: moved to `scripts/automation/time_freeze.py` |
| Blind | no agent guidance: server instructions omit freeze | low | patch: one line in the `feature_` family text; skills not changed (not in scope) |
| Blind | proxy builds freeze handlers that close over `None` | false | the proxy registry forwards by `spec.name` (`rpc_proxy.make`), never calls `make_handler` |
| Edge | `port.restore` raising in `finally` masks the toggle result | low | patch: log, never raise |
| Edge | freezing an unverified member keeps it in `unverified` | false | AD-5 / verification-design §1.6: "an object already in the set when it is frozen stays"; the close skips it |
| Edge | expanded row unpopulated after a reopen (childCount 0) | low | patch with the walk change: expand a saved row even with no children |
| Edge | scroll set before the relayout may clamp | low | patch: `doItemsLayout()` before `setValue` |

## Design Notes

Container probe on FreeCAD 26.3 GUI (`tests/uat/run/2026-12-11-s14-9-builder/probe/p1.json`, `p2.json`, `p3.json`):

- `Gui.Selection.clearSelection(); addSelection(doc, "F"); Gui.runCommand("Std_ToggleFreeze")` runs synchronously: `getStatusString()` reads `"Freezed"` right after. It adds NO undo entry to the target document or to the active one. GUI `Modified` becomes true (correct: the file stores the bit; the freeze tool does not reset it).
- A second document's selection (`frzother.B.Face1`) and objects are untouched; restoring from `getCompleteSelection(0)` (`DocumentName`, `ObjectName`, each of `SubElementNames`, `""` when none) gives the same list back.
- A frozen fuse keeps state `Up-to-date` (not `Touched`) and its volume when an input changes and recomputes. `doc.undo()` of an earlier edit and `abortTransaction` leave it frozen. Python property writes on a frozen object are accepted (read-only status does not block them).
- Unfreeze leaves the object `Touched` (`getStatusString()` `"Touched"`); one `recompute()` rebuilds it.
- With an empty selection the command does nothing. Under `addSelectionGate("SELECT Part::Cylinder")`, `addSelection` of a box selects nothing: the real `freeze.not_applied` case.
- D-4 on the drawer copy (`Length 0` on `duct_pilot`, `rolled_back_verified`): the selection did not move (with an object selected and with none); GUI `Modified` false -> true; the Model tree (`Gui::TreeWidget`, the visible one) gains expanded row `/drawer/drawer` and the scroll goes 0 -> 25. Both happen inside the call (the error exists only during it, `Gui/Tree.cpp:3684-3714`). Restoring the expanded rows (path of `text(0)` from the top item) and `verticalScrollBar().setValue` right after the call held at the next call: no deferred timer needed, so Q2 restores the tree too.

Run infc in the container (it reads the main tree at `/repo`, so no rebuild is needed): one module `docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-9-builder/infc.sh infc.test_freeze`; full suite `docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-9-builder/full.sh /repo/tests/uat/run/2026-12-11-s14-9-builder/infc-full.log` (about 30-40 min; run it in the background). Host gates: `uv run ruff check <changed files>`, `uv run python scripts/check_imports.py`, `scripts/check_status_vocab.py`, `scripts/check_skill_shape.py`, `scripts/check_provenance.py`, `scripts/gen_schemas.py --check`; external tests in a `git archive` export of the working tree (`uv run --project <repo> --no-sync pytest tests/external` with `PYTHONPATH=<export>/src`); 15-16 known host failures (`test_fcb_cua_wrapper`, `test_fcb_py_wrapper`). Delete `freecad-buddy-workdir/` if host pytest makes it. Never run FreeCAD on the host.

## Verification

**Commands:**
- `uv run ruff check src tests scripts` and the five `scripts/` checks -- clean.
- external tests in a `git archive` export with `PYTHONPATH=<export>/src` -- only the 15-16 known host failures.
- full infc in `fcb-desktop` (`tests/uat/run/2026-12-11-s14-8-infc/infc.sh` form) -- OK.
- `run_mcp_e2e.py`, `run_mcp_edge_cases.py` on the rebuilt image -- all pass.

**Manual checks:** UAT screenshots under `tests/uat/run/2026-12-11-s14-9-builder/`, inspected; `verify_state` `satisfied`.
