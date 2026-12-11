# UAT r3 report: Story 14.8 `document_batch` at 18e8128e

Runner: fresh subagent (sonnet, low), brief `BRIEF.md`. The harness refused the runner's file write;
the verifier saved the runner's returned results here unchanged in substance.
Result: 5 of 5 PASS. Plant removed (`hasattr(App, "_uat_plant")` False). `document_list`: 0 documents.

## TC-A (P0): PASS
- Batch `OK`, `failed_step` null, `undo_steps` 1; all 4 steps carry `post_verify.passed` true;
  `states.Pad.shape_summary.volume` 1280, bbox [16, 8, 10]; `fingerprint_before` 4f53cda18c2b…2b945.
- `verify_state` tree item label contains `Pad`: satisfied.
- `UndoNames` `['buddy: document_batch: 4 steps 31']`: one entry.
- `document_undo` with `expect_fingerprint`: `matches_pre_op` true, `undo_count` 0.
- A1-batch.png: one grey 16 x 8 x 10 block; tree `uatA3` > Body.
- A2-tree.png: Body expanded (Origin, Pad), same block.
- A3-undone.png: empty view, tree only `uatA3`.

## TC-B (P0) RT-1: PASS
- Fixture `(['Edge7','Edge12'], 5948.5)`; Disk script 0.
- Control single call: `SPEC_FAILED`, `Round.Base DROPPED`, `rolled_back_verified`. F0 8e93ef22…fabab.
- Batch: `SPEC_FAILED`, `failed_step` 0, no `suspect_steps`, `tnp_audit` FLAGGED with DROPPED on `Round`/`Base`,
  `rolled_back_verified`, `fingerprint_after` == F0.
- Probe `(['Edge7','Edge12'], 20.0 mm, None, 2)`.
- `verify_state` label contains `Round`: satisfied.
- B1-refused.png: block with two rounded long top edges, no P2 cylinder; Disk sketch outline at lower right.
- B2-tree.png: Body expanded (Origin, Pad, Round), Body2.

## TC-C (P0) RT-2: PASS
- Fixture `([0,0,0], 4000.0)`; Disk script 0.
- Batch: `RECOMPUTE_ERROR`, `sweep.invalid_result`, `S added no volume (0 mm^3)`, `failed_step` 0,
  `suspect_steps` [0, 2], `rolled_back_verified`.
- Probe `(None, None, 21.0 mm, 4000.0, 2)`.
- `verify_state` label contains `Block`: satisfied.
- Control batch: `OK`, `undo_steps` 1, S volume 4202.19, P2 volume 141.37.
- C1-refused.png: plain 20 x 20 x 10 block, profile sketch outline on its side, Disk outline; no rod, no cylinder.
- C2-control.png: block with a rod along its side (S in the tree) and a small cylinder (Body2).

## TC-D (P0) RT-4: PASS
- Fixture `[('Pad0', ('Edge4','Edge7','Edge10'))]`; Disk script 0.
- Control single call: `SPEC_FAILED`, `Sk2.ExternalGeometry DROPPED`, `rolled_back_verified`.
- Batch (recompute true): `SPEC_FAILED`, `failed_step` 0, `Sk2.ExternalGeometry DROPPED`, `rolled_back_verified`.
- Batch (recompute false): `SPEC_FAILED`, `failed_step` 0, `suspect_steps` [0, 0], DROPPED, `rolled_back_verified`.
- Probe `([('Pad0', ('Edge4','Edge7','Edge10'))], 0, 20.0 mm, None, 3)`.
- `verify_state` label contains `Sk2`: satisfied (expanded tree seen in that capture, not saved).
- D1-refused.png: plain 20 x 30 block, no P2 cylinder, Disk outline (captured before the expand).

## TC-E (P1) RT-5 and value rewrite: PASS
- Fixture `(['Edge7','Edge12'], 5948.5)`.
- Delete-then-recreate batch: `OK`, `undo_steps` 1, Round volume 5965.66, audit CLEAN.
- Length 5 then 7 batch: `OK`, `undo_steps` 1, Pad bbox [20, 30, 7].
- `verify_state` label contains `Round`: satisfied.
- E1-final.png: 20 x 30 x 7 block with the two short top edges rounded; tree Origin, Pad, Round.

## Runner notes
- Background click on the tree expander never opened it; one foreground click per TC, as the brief allows.
- TC-C: `fingerprint_after` (a9f67142…) ≠ `fingerprint_before` (a24b8a27…) with `rolled_back_verified`;
  probe state matches (proof on geometric invariants; the sweep consumed the profile).
- TC-D: after the refused deferred batch, `unverified` lists `Body, Pad0, Sk0, Sk2`; refresh icon and a mark on `Sk2`.
