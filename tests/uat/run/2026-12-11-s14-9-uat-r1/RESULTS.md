# UAT 2026-12-11-s14-9-uat-r1 results (code f370a670, FreeCAD 26.3 in fcb-desktop)

| Case | Verdict | Key evidence | PNG |
|------|---------|--------------|-----|
| TC-19-01 | PASS | freeze toggled true, then false; selection kept; no undo entry; read-only refusal; rollback keeps Box frozen | tc-19-01.png |
| TC-19-02 | PASS | verify_shape and export_step carry `stale.frozen`; reopened Box `Freezed`, toggled false | none |
| TC-19-03 | PASS | unfreeze: `unverified ["Box"]`, `frozen []`; recompute `unverified []`, State `['Up-to-date']` | none |
| TC-19-04 | PASS | Bad `error` toggled false; Good toggled true; `Nope` INVALID_INPUT; sel and undo unchanged | none |
| TC-19-05 | PASS | `SPEC_FAILED`, `freeze.not_applied`, Box not frozen | none |
| TC-19-06 | NOT RUN (verifier CAP-7) | | |
| TC-19-07 | PASS | rolled_back_verified; selection `duct_cover`; Modified False; before/after PNG equal | tc-19-07-before.png, tc-19-07-after.png |
| TC-16-04 | PASS (timing approximate) | rolled_back_verified, no snapshot_path (audit line too); Length still 6 mm; images equal | tc-16-04-before.png, tc-16-04-after.png |

## TC-19-01
- Given: docs tc19_frz (Box 10 mm, Cyl r5 h10 at x=30) and tc19_other (B) created, all `OK`. Selection `[('tc19_other','B',['Face1'])]`. Undo list `['buddy: part cylinder Cyl','buddy: part box Box']`.
- Freeze 1: `status OK`, `objects [{name:Box,state:frozen,status:null,toggled:true}]`, `frozen ["Box"]`; `getStatusString()` = `Freezed`. PASS.
- Freeze 2: `OK`, `toggled:false`. PASS.
- Selection after: `[('tc19_other','B',['Face1'])]`; Cyl `Valid`; B `Valid`. PASS.
- Undo list after: unchanged, no `Toggle freeze` entry. PASS.
- `feature_set_parameters Box.Length=20`: `INVALID_INPUT`, message `Box.Length is read-only`, no mutation block (structured_content empty); Box `['Freezed', 10.0]`. PASS.
- `Cyl.Radius=0`: `RECOMPUTE_ERROR`, `mutation.rolled_back true`, `rollback_proven rolled_back_verified`; Box still `Freezed`. PASS.
- `document_undo`: `OK`, `undone: "buddy: part cylinder Cyl"` (it removed Cyl, the last real step, as the case implies); `restored_objects ["Box"]`, `frozen ["Box"]`; Box still `Freezed`. PASS.
- Visual: first capture showed tc19_other active, tree collapsed, and a PartDesign "Face Tools" selection overlay in the 3D view (from the face selection; not a dialog). After I expanded tc19_frz in the tree (click on the tree row, which changed the selection after all freeze checks), tc-19-01.png shows `Box` with a snowflake frozen overlay icon. No dialog or menu open. PASS.

## TC-19-02
- `verify_shape` (expect_volume 1000): `OK`, measured 1000; `warnings [{id:stale.frozen, detail.objects:["Box"]}]`. PASS.
- `export_step`: `OK`, 6889 bytes, `warnings [{id:stale.frozen, objects:["Box"]}]`. PASS.
- Save, close, reopen `OK`. Reopened Box `Freezed`; `feature_freeze` returned `toggled:false`. PASS.

## TC-19-03
- `feature_unfreeze`: `OK`, `objects [{name:Box,state:unfrozen,status:null,toggled:true}]`, `unverified ["Box"]`, `frozen []`; text: "...document_recompute does it now". PASS.
- `document_recompute`: `OK`, `touched 0`, `unverified []`; `list(Box.State)` = `['Up-to-date']`, no `Touched`. PASS.

## TC-19-04
- Bad broken: script returned RECOMPUTE_ERROR by design; Bad State `['Touched','Invalid']`. Selection `[]`, undo `['script_exec # create Good and Bad cubes, break Bad']`.
- `feature_freeze [Bad,Good]`: `OK`; Bad `{state:error,status:"Length of box too small",toggled:false}`; Good `{state:frozen,toggled:true}`. PASS.
- `feature_freeze [Nope]`: `INVALID_INPUT`, message `unknown object: Nope`. PASS.
- After both: selection `[]`, undo list identical to recorded. PASS.

## TC-19-05
- Gate `SELECT Part::Cylinder` set. `feature_freeze [Box]`: `SPEC_FAILED`, `detail.code freeze.not_applied`, `detail.objects ["Box"]`, `objects [{name:Box,state:unfrozen,toggled:false}]`. Box status `Valid`. PASS. Gate removed, doc closed.

## TC-19-07
- Given: drawer-copy open; selection `[('drawer_copy','duct_cover',[''])]`, Modified False. Before PNG: title ` drawer-copy - FreeCAD 26.3.0` (no `*`), tree with duct_cover highlighted.
- Edit `duct_pilot.Length=0`: `RECOMPUTE_ERROR` ("Cannot create a pocket with a total length of zero."), `rolled_back true`, `rollback_proven rolled_back_verified`, no `snapshot_path`. PASS.
- Selection after: `duct_cover` only. Modified `False`. Length 6.0. PASS.
- Visual: before and after PNGs are pixel-equal as read: same tree rows and expansion, same title without `*`, same viewport, same overlay panels. Only difference: the status-bar number next to the view icon went `2` to `3` (unlabeled indicator, likely a counter; no other change). PASS.

## TC-16-04
- Given: `query_object` Length `6.0 mm`; `view_fit_viewport` `OK`; before PNG captured.
- Edit Length=0 (the refusal fallback was not needed): `RECOMPUTE_ERROR`, `rolled_back true`, `rollback_proven rolled_back_verified`, no `snapshot_path`, `mutation.changed []`. PASS.
- Audit `rollback` line (container audit.jsonl): `{"rollback_proven":"rolled_back_verified","rolled_back":true,"snapshot_path":null}`. PASS.
- Time: wall-clock from a `date` call before to a `date` call after the tool call = 25.5 s. This includes two tool round trips, so it is an upper bound, under the 32 s limit. Not an in-call measure.
- `query_object` after: `Length "6.0 mm"`. PASS.
- Fit after: `OK`. Before and after PNGs equal; model framed; no error marker; no dialog. PASS.

## Notes and defects
- No FAIL found.
- Observation: the fingerprint of drawer-copy changed from `91b23db8...` to `09163a1d...` after the first rolled-back edit (a later probe call showed `09163a1d...` as its before-value) and to `12209ec3...` as `fingerprint_after` of the second failed edit. No geometry or Length change was seen. I did not investigate the cause.
- The PartDesign selection overlay ("Face Tools" / "Helper Tools") appears in the viewport whenever a face or body is selected; it is FreeCAD UI, not a dialog.
- End state: `document_list` returned no documents. No menu or dialog open (end-state.png).
