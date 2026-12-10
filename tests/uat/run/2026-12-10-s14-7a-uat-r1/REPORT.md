# UAT 2026-12-10 Story 14.7a, run r1

Head `ff23133d`. Container `fcb-desktop`, FreeCAD 26.3, addon built at head. Runner: fresh UAT Runner subagent (sonnet, low), tools `freecad-buddy-docker` and `cua-driver-docker`. Report written by the verifier from the runner's hand-back (the runner's Write tool was refused). Screenshots inspected by the verifier.

Start: `document_list` empty. End: `document_list` empty, FreeCAD running.

| Case | Verdict |
| --- | --- |
| U1 CAP-5 | PASS (optional Undo dropdown NOT RUN) |
| U2 failing close refusal | PASS |
| U3 failing deferred edit rollback | PASS (observation O1) |
| U4 preview -> confirm, set not empty | PASS |
| U5 TC-05 regression | PASS for 01, 04, 05, 15, 17; 09 partial; rest NOT RUN |

## U1 CAP-5 (`S147a-U1`)
- BoxA, CylB, SphC `recompute: false`: OK, `post_verify.deferred: true`; `unverified` `["BoxA"]` -> `["BoxA","CylB"]` -> `["BoxA","CylB","SphC"]`. PASS.
- BoxD recomputing: OK, `unverified: []`. PASS.
- Undo list: `['buddy: part box BoxD', 'close unverified', 'buddy: part sphere SphC', 'buddy: part cylinder CylB', 'buddy: part box BoxA']`. One close, before BoxD. PASS.
- `verify_state` tree item `BoxD`: `satisfied`. PASS.
- `01-U1-tree.png` (verifier): tree BoxA, CylB, SphC, BoxD, no error marks; two boxes, cylinder, sphere in view.
- Undo dropdown: NOT RUN. Background click on the Undo arrow selected all objects (`02-U1-undo-dropdown.png`), foreground click hovered Redo (`03-...`), hover only (`04-...`). The undo list read after these is unchanged.

## U2 failing close (`S147a-U2`)
- BoxE `recompute: false`: OK, deferred. `feature_set_parameters` BoxE `Length 0`, `recompute: false`: OK, deferred, `undo_steps 1`. Undo list then `['buddy: set parameters on BoxE 2','close unverified','buddy: part box BoxE']` (the flagged tool closed first).
- BoxF recomputing: `RECOMPUTE_ERROR`, `unverified.close_failed`, `detail.data.started: false`, `detail.objects ["BoxE"]`, message `BoxE: Length of box too small`. PASS.
- `verify_recompute`: same refusal. PASS.
- Probe: `doc.getObject("BoxF") is None` True; `HasPendingTransaction` False. PASS.
- `05-U2-refusal.png` (verifier): tree has only BoxE, with the red error overlay on its icon; BoxF absent.
- `verify_state` tree item `BoxE`: `satisfied`. PASS.
- `document_undo`: undid `buddy: set parameters on BoxE 2`, `unverified: []`; recomputing BoxF then OK. PASS.

## U3 failing deferred edit (`S147a-U3`)
- Digest after SphC: `8f5c51e6c2d548edf7b4d8b9b10670be06fe1bc8d7025fb813a7c7c863245564`.
- Cycle (`CylB.Height = SphC.Radius * 2`, `SphC.Radius = CylB.Height / 2`), `recompute: false`: `RECOMPUTE_ERROR` `expression.cycle`, `rolled_back: true`, `rolled_back_verified`, before = after = the noted digest, `unverified: []`. PASS.
- `ExpressionEngine` of CylB and SphC: `([], [])`. PASS.
- `06-U3-rollback.png` (verifier): CylB and SphC, no error mark; CylB's icon carries the small "touched" overlay.
- O1: the next read-only `script_exec` (`recompute: false`) reported `unverified: ["CylB"]`. The rolled-back deferred edit left CylB `Touched` (abort without recompute) outside the set; a `recompute: false` script joins Touched objects. The next `verify_recompute` closed it, adding one `close unverified` entry.

## U4 preview -> confirm (`S147a-U4`)
- BoxH `recompute: false`: `unverified ["BoxH"]`.
- `preview_dry_run` box BoxI 3x3x3: OK, `preview_id`, volume delta 27, tnp CLEAN. PASS.
- Apply with `confirm.preview_id`: OK, `unverified: []`. PASS.
- Undo list: `['buddy: part box BoxI','close unverified','buddy: part box BoxH']`.
- `07-U4-preview-confirm.png` (verifier): BoxH and BoxI in the tree, big and small box in view.

## U5 TC-05 regression (`S147a-U5`, one document, chained)
- TC-05-01 PASS: OK, digests differ (`9a2ff54f…` -> `54507821…`), `fcb.mutation/2`, Pad volume 12000. `08-TC0501-after-pad.png`.
- TC-05-04 PASS: fillet 2 mm OK, `touched` equals preview `diff.touched` as a set. `10-TC0504-fillet2.png`.
- TC-05-05 PASS: 500 mm fillet with confirm: `RECOMPUTE_ERROR` `mutation.recompute_error`, `rolled_back_verified`, `changed []`; `fingerprint_after` differs from before, accepted by the TC through equal mass properties (Pad 12000, no BadFillet). `09-TC0505-after-badfillet.png` same as 08. Snapshot-folder check NOT RUN (bridge-internal folder).
- TC-05-09 PARTIAL: good fillet after the failed one OK, no pending transaction, no leaked bracket in the undo list. Under-constrained-sketch path, missing-base path, `document_undo` step NOT RUN.
- TC-05-15 PASS: r 3 mm, `tnp_audit CLEAN`, PASS 3, `element_map_version 15.70200.5`. `11-TC0515-after-r3.png`.
- TC-05-17 PASS: `sketch_remove_geometry` geo 0: `RECOMPUTE_ERROR`, `tnp_audit FLAGGED`, BROKEN layer 0 on `Pad.Profile`, rolled back, mass 11942.06. `12-TC0517-after-removegeo.png` (verifier): Body intact with the rounded edge, no error mark.
- NOT RUN: TC-05-02, 03, 06, 07, 08, 10, 11, 12, 18 (need script patches, fault injection or the bridge snapshot folder); TC-05-13 (golden file + Show All); TC-05-14, 16 (not attempted).
