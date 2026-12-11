# Story 14.9: red-team report

Target: diff `31f8bfdd...f370a670`, product files under `src/` and tests. Method: `bmad-code-review` lenses (adversarial, edge case), run by one red-team agent. Model claude-opus-5-5, effort high.

Environment: export `git archive f370a670` in the scratchpad (removed after the run). Host pytest with `uv run --project <repo> --no-sync` and `PYTHONPATH=<export>/src`. No FreeCAD, no container, no Docker.

Baseline in the export:

- Story tests (`test_freeze`, `test_freeze_wiring`, `test_gui_rollback_restore`, `test_gui_session`, `test_query_status`, `test_tree_text`): 62 passed.
- Full `tests/external` (UAT runner tests left out: they need the untracked run tree): 2172 passed, 32 failed. All 32 failures are outside the Story: `test_fcb_cua_wrapper` 13, `test_fcb_py_wrapper` 2 (known host failures), `test_canary_workflow` 9, `test_ci_workflow` 3, `test_freecad_pins` 2, `test_scaffold` 2, `test_version_consistency` 1 (the export has no `.github/`, release files or `docs/`).
- `scripts/gen_schemas.py --check`, `check_status_vocab.py`, `check_imports.py`: OK.

Probe file: `tests/external/test_rt149_probe.py` in the export (not in the repo). 5 probes, 5 passed; outputs quoted below.

## Reproduced

| RT | Severity | Q row | Location |
| --- | --- | --- | --- |
| RT-1 | low | Q3, Q8 | `hosts/gui_addon/gui_session.py:32-35`, `:52` |
| RT-2 | low | Q1, Q4 | `usecases/freeze.py:91-92`, `:166-180`; `adapters/rpc_listener.py:500-504` |

### RT-1: the restore drops the pick point of a selected sub-element

`capture` keeps only names:

```python
(entry.DocumentName, entry.ObjectName, list(entry.SubElementNames) or [""])
```

`restore` calls `addSelection(document_name, object_name, sub_name)` with no `x, y, z`. FreeCAD's Python `addSelection` takes `"ss|sfffO!"` (`Gui/Selection/Selection.cpp:2313`), so the point becomes `0, 0, 0`. A command that reads `PickedPoints` (Measure, a sketch placed on a face) sees a different point after a freeze or after a D-4 restore.

Reproduction: probe `test_probe_pick_point_dropped`, fake `FreeCADGui` whose entry carries `PickedPoints = ((1.5, 2.5, 3.5),)`.

```text
captured: [('D', 'Box', ['Face1'])] re-added: [('D', 'Box', 'Face1')]
```

Fix: capture `PickedPoints` per sub-element and pass `x, y, z` back to `addSelection`.

### RT-2: a partly applied call reports `SPEC_FAILED`, and its text names only the refused objects

When the selection gate refuses some objects, the others are toggled, but the envelope is `SPEC_FAILED` and `text` / `detail` name only the refused ones. The listener writes the `after` audit line with `SPEC_FAILED` for a call that changed the document.

Reproduction: probe `test_probe_partial_not_applied_reports_spec_failed_for_a_changed_document`. `A` and `B` are frozen, the gate refuses `B`, and the call is `feature_unfreeze([A, B])`.

```text
status: SPEC_FAILED
detail: {'code': 'freeze.not_applied', 'message': 'Std_ToggleFreeze ran but left B not unfrozen: ...', 'objects': ['B']}
text: Std_ToggleFreeze ran but left B not unfrozen: ... Close the task dialog in FreeCAD and call again.
objects: [{'name': 'A', 'state': 'unfrozen', 'status': None, 'toggled': True}, {'name': 'B', 'state': 'frozen', 'status': None, 'toggled': False}]
unverified: ['A']
```

The data is correct (`A` is `toggled: true` and is in `unverified`). The text is not complete. A retry is idempotent, so no object is toggled twice. Fix: add the toggled names to `text`, for example "Unfroze A; left B not unfrozen: ...".

## Not reproduced

Each item needs FreeCAD or the GUI. Severity is low by rule.

| NR | Q row | Claim | Evidence | Test to add |
| --- | --- | --- | --- | --- |
| NR-1 | Q1, Q3 | `Std_ToggleFreeze` books its transaction on the active GUI document, not on the target. `Command::openCommand` calls `openActiveDocumentCommand` (`Gui/Command.cpp:726-731`). `App::Document::setActiveTransaction` first commits a booked transaction (`App/Document.cpp:475`). Result: if the human has a task dialog open on the active document with no selection gate (for example the Pad edit dialog), a `feature_freeze` on any document can commit the dialog's pending transaction, and the human's Cancel can no longer revert it. The bracket's own `openTransaction` belongs to the same class (code from before 14.9). The bridge has no edit-mode guard (no `getInEdit` / `activeDialog` in `src/`). The impact is high if it occurs. | source read | UAT in `fcb-desktop`: doc A active, open the Pad edit dialog, change Length, then call `feature_freeze` on an object of doc B, then Cancel. Expect Pad Length to go back and the undo list of A to be unchanged. If it fails, refuse a freeze while `Gui.Control.activeDialog()` is true. |
| NR-2 | Q3, Q8 | Under a selection gate, `restore` silently drops each human entry that the gate refuses: `clearSelection()` then `addSelection` with the error swallowed (`gui_session.py:46-55`). The builder's probe showed that `addSelection` under `addSelectionGate("SELECT Part::Cylinder")` selects nothing. This happens only when the human's selection does not pass the active gate. | source read and builder probe | infc/UAT: select a Box face, install a cylinder gate, call `feature_freeze` on a cylinder, then compare the selection before and after. |
| NR-3 | Q4 | If `run_command` toggles and then raises, the unfrozen object is `Touched` but never joins the unverified set. The exception escapes before `mark_unverified` (`freeze.py:75`, `:82`). The host shows the result (probe `test_probe_command_toggles_then_raises_escapes_the_set`: `A frozen: False State: ['Touched'] set: []`). The trigger is not proven: `Command::invoke` catches exceptions inside FreeCAD. | host consequence only | infc: a port whose `run_command` toggles and raises. Expect the toggled names to be marked unverified in a `finally`. |
| NR-4 | Q3 | A frozen dress-up (a fillet on `Box` edges) is not recomputed, so its element references may not be remapped when `Box` changes. The TNP audit could then flag it `BROKEN`/`REPOINTED` and roll back an edit only because of the freeze. The infc test `test_should_commit_and_leave_the_fuse_unbuilt...` covers a boolean (object links), not element references. | source read | infc: frozen `Part::Fillet` on `Box`, `feature_set_parameters Box Length`. Expect `OK`, or the same `tnp_audit` verdict as with no freeze. |
| NR-5 | Q8 | If a long recompute inside the bracket processes Qt events, a human selection change made during the call is overwritten by the D-4 restore. | source read | UAT on the reference copy: during a 20 s fuse rebuild that rolls back, click another object. Record the final selection. |

## Checked and clean

- D-4 runs only after `_prove_rollback` succeeds (`transaction.py:986`). It does not run on commit, on a failed commit, on an unhashable commit or on `RollbackNotProven`. `test_Should_not_restore_When_the_rollback_is_not_proven` fails if the restore moves.
- `Modified` is written only when `modified` is true and the captured flag is `False` (`gui_session.py:60`). A document the human had modified keeps its `*`. Only `document` gets the write. The snapshot path maps the old `Name` onto the reopened document, which keeps `Label` and `FileName` (`transaction.py:485-490`).
- A capture or restore that raises is logged and never masks the result (`transaction.py:70-95`, `freeze.py:130-134`).
- Headless: `_GUI_SESSION` stays `None`. Probe 4: front registry `[]`, inline registry with no session `[]`, read-only profile `[]`. `step_op_table`, `preview_op_table`, `READS_GEOMETRY` and `tool_specs()` hold no freeze tool.
- Wrong object: unknown names are refused before any GUI call. Duplicates collapse (`dict.fromkeys`). An object already in the requested state, or in error, is not selected. `clearSelection()` with no argument clears every document (`Selection.cpp:1955`), so no object of another document is toggled.
- Lock: `with_document` takes the non-reentrant lock once. `mark_unverified` and `unverified` take no lock (`documents.py:452-509`). No document or selection observer in `src/` re-enters the registry.
- One detector: every reader uses `shim.is_frozen` (`queries`, `documents`, `unverified`, `stale`, `preview`, `screenshot`, `features:4434`). `State` carries no freeze token (`DocumentObjectPyImp` `getState`), and `isValid()` is true for a frozen object, so the post-verify and the TNP validity sweep do not count it.
- Unfreeze and the set: toggled names join with the registry's own frozen filter. The close skips frozen members. `reseed_unverified` keeps an unfrozen `Touched` object. Batch and preview do not replace the live set.
- Contracts: `freeze-result.schema.json` is drift-clean, there is no new status, and the import rule holds. Audit: the tool has no `mutation` block, so the listener writes one `before`/`after` pair (`rpc_listener.py:484-504`).

## Verdict

PASS. Reproduced: 2 low. Not reproduced: 5 low. NR-1 has high impact if it occurs. Run its UAT check before Epic 14 closes.
