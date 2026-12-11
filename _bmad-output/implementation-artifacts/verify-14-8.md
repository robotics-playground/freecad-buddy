# Verify 14.8: document_batch (redesign, decisions 45 and 46)

Six heads: the full verify at 18e8128e (all sections after "Re-verify at e6930cd0"), focused
re-verifies at e6930cd0 (RT-6 and RT-7 fix), 9d6d7747 (Observations 1, 2, 4, 5 closed), c218d55f
(Defect 2 fix), 7ca3e996 (D3 text) and the speed-round head 683893a2. The newest head comes first.

## Re-verify at 683893a2 (speed round, final)

Diff 7ca3e996..683893a2: code commit 6d4f0876. `usecases/transaction.py` +16: new
`_written_references(document, touched, refs_before)` reads the written references only for the
touched owners and takes every other owner's records from `refs_before`; `recompute_and_verify` uses
it (single calls and batch steps). `validators.yaml` `run_mutation` hash refreshed; host tests
(+1 unreported-write test) and a contract pin; 683893a2 adds docs only.

Image: the builder built it from 6d4f0876 without an override. Installed addon (`Mod` and managed venv)
equals `git archive 683893a2` `src/freecad_buddy` (78 files), so no rebuild. Evidence:
`tests/uat/run/2026-12-11-s14-8-verify-r3/683893a2/`.

| Gate | Result |
|------|--------|
| ruff, 5 scripts checks, `gen_schemas --check` (new export) | all pass |
| validator hashes | `run_mutation` `5151b7fd…` and `audit_references` equal the runner hasher |
| external (export) | 2383 passed, 15 failed (host environment: cua_wrapper 13, py_wrapper 2), 6 skipped |
| infc full | `Ran 1776 tests` `OK (skipped=1)` |
| `run_mcp_e2e` / `run_mcp_edge_cases` | 29/29, 14/14 |

| Mutant (`mutate6.py`) | Host (batch files, 143) | Infc |
|---|---|---|
| W1 every owner from the baseline (`return list(refs_before)`) | 4 fail: the builder's 4 (`…accept_the_reference_a_step_wrote…`, `…later_step_rewrites_a_reference…[True]`, `…start_each_step_from_the_references…`, `…read_the_references_twice_per_step…`) | full infc: 8 fail 1 error (`test_feature_expressions` ×6, `test_g2_planted_ops` ×2, `test_tnp_guard…writes_the_shorter_list_itself_commits`) |
| W2 touched set dropped (`owners = set()`) | the same 4 fail | batch module 102 OK |
| W3 the old whole-document read (reverse check) | 3 fail incl. the new `test_Should_refuse_the_batch_When_a_step_writes_a_reference_of_an_object_it_did_not_report` and `test_run_mutation_captures_the_written_references_before_recompute` | full infc 1776 OK: no FreeCAD test pins the unreported-write refusal (low gap; the live row below shows it) |

Live (container GUI FreeCAD on this image, fresh documents):

| Check | Result |
|-------|--------|
| RT-1 single `sketch_set_datum Width 24` with a `Round.Base` drop after the recompute (doc `vr7_plants`) | `SPEC_FAILED` `Round.Base DROPPED`, `rolled_back_verified`. PASS |
| RT-1 batch `[sketch_set_datum, feature_pad P2]` | `SPEC_FAILED`, `failed_step` 0, `rolled_back_verified`; probe edges kept, Width 20, no P2. PASS |
| RT-4 batch `[sketch_set_datum, feature_pad P2, sketch_add_geometry Sk2 point]` with an `Sk2.ExternalGeometry` drop | `SPEC_FAILED`, `failed_step` 0, `Sk2.ExternalGeometry DROPPED`; probe 3 external edges, no added point. PASS |
| RT-6 deferred `[sketch_set_datum, feature_pad P2]`, Pad unverified before, `verify_shape` plant (doc `vr7_rt6`) | `SPEC_FAILED`, `failed_step` 0, `suspect_steps` [0, 0], `rolled_back_verified`, Pad stays unverified; Width 20, no P2. PASS |
| Planted write to an unreported object: a plant drops one `Round.Base` edge after the op and before the written-reference read; the call touches only `[Pad, Body]` | single `feature_set_parameters Pad Length 11`: `SPEC_FAILED` `Round.Base DROPPED`, `rolled_back_verified`; batch `[set_parameters Pad Length 11, feature_pad P2]`: `SPEC_FAILED`, `failed_step` 0. The same single call with the plant removed: `OK`, audit CLEAN (PASS 9). PASS |
| Normal build, 13 single calls (doc `vr7_build`): body, sketch + rect, pad, sketch attached to `Block` Face6, 2 × `sketch_add_external_geometry`, profile + spine sketches, `feature_sweep`, linear `feature_pattern` of S, `feature_mirror` of S across a Block face, 2 Part primitives + `feature_part_boolean cut`, `feature_set_parameters Block Length 12` (downstream sketches attached), `feature_fillet` on the sweep (recomputes in its op) | all `OK`, every audit CLEAN, no false refusal. PASS |

CAP-6 live (`time_live.py`, reference copy, one MCP session, 8 rounds of 2 single calls, one batch of 4,
one batch of 8, interleaved; a 5-s watch logs any other freecadcmd):

| Run | One call (median, n=16) | N=4 (median, n=8) / limit | N=8 (median, n=8) / limit | Slope per extra step | Fixed gap |
|---|---|---|---|---|---|
| 2, clean (`cap6/result.json`, watch empty) | 2.63 s | 2.78 s / 3.08 s: **pass (−0.31 s)** | 3.00 s / 3.68 s: **pass (−0.68 s)** | **0.056 s** | **−0.03 s** |
| 1 (`cap6/result-1.json`; one 5-s sample saw a builder `run_infc.py` under `/tmp/fcb-r5`) | 2.52 s | 2.65 s / 2.97 s: pass | 3.03 s / 3.57 s: pass | 0.094 s | −0.15 s |

Q7 (one call + 0.15 s × (N − 1)) now holds live for N=4 and N=8 in both runs. The slope fell from
0.246 s (9d6d7747) to 0.06–0.09 s; the fixed part stays at or below one single call.

Tests-only head 8925e443 (RT-8: fillet/chamfer reference drops after the inner recompute). Its
`src/` equals 683893a2 (and 6d4f0876), so no rebuild. From a `git archive 8925e443` export
(evidence `tests/uat/run/2026-12-11-s14-8-verify-r3/8925e443/`):

| Test | Result |
|------|--------|
| host `test_Should_refuse_the_mutation_When_an_inner_recompute_drops_an_unreported_reference` | PASSED; host batch files 144 passed |
| infc `DressUpRecomputeTest.test_should_refuse_a_fillet_when_its_inner_recompute_drops_an_external_edge_of_a_sketch` (private container path `/tmp/fcb-verify-148c/export7`) | ok; `infc.test_document_batch` 106 OK |

RT-8 mutant at 8925e443: the old whole-document `refs_written` read put back (`recompute_and_verify`) makes both tests die: host `…inner_recompute_drops_an_unreported_reference` 1 failed (`W3-host.log`); infc `DressUpRecomputeTest` 1 of 4 fail, the fillet test (`W3-infc.log`, bounded `timeout 300`, private path removed).
This closes the earlier low gap: an infc test now pins the unreported-write refusal.

Verdict at 683893a2 (and 8925e443): **PASS.** All gates, sweeps, mutants, live safety checks and the normal build
pass; Q7 met live. Defect 1 closed. Low test note: no infc test pins the unreported-write refusal
(only the host fake), but the live plant shows it.

## Re-verify at 7ca3e996 (current head, no CAP-6 by request)

Diff c218d55f..7ca3e996: doc text only. `hosts/tool_catalog.py` adds "A step's
feature_state/sketch_state is the object's FINAL state after the batch, not its state after that
step." to the `document_batch` description; `contracts/batch.py` says the same on
`BatchStepResult.result`.

Build: the working tree held uncommitted builder edits (`usecases/transaction.py`,
`tests/external/test_document_batch_fake.py`), so I did not build from the tree. I built the release
addon in a clean `git archive 7ca3e996` export and passed its `dist/addon` to compose with an override
(`7ca3e996/compose.override.yaml`, `additional_contexts.addon`); the repo `dist/` and tree were not
touched. Export zip sha256 `da130fc6…5f8e97`. Installed addon (`Mod` and managed venv) equals the
export `src/freecad_buddy` (78 files). Evidence: `tests/uat/run/2026-12-11-s14-8-verify-r3/7ca3e996/`.

| Check | Result |
|-------|--------|
| infc full (export in the container) | `Ran 1776 tests` `OK (skipped=1)` |
| `run_mcp_e2e` / `run_mcp_edge_cases` on the rebuilt image | 29/29, 14/14 |
| D3 text, live | MCP `tools/list` on the container proxy returns the sentence above in the `document_batch` description (`batch_description.txt`). PASS |
| Mutant S1 (`_ElementMapVersion` skip removed, `mutate5.py`) | `SnapshotProofWithBodiesTest`: 2 of 3 fail (`…recreated_bound_object_when_a_body_exists`, `…deferred_single_call_when_a_body_exists`); unmutated: 6 OK in the class run. PASS |
| Live red-team check 2d (doc `vr6_2d`) | `INVALID_INPUT` at step 2, `rolled_back` true, **`rolled_back_via_snapshot`**, `touched` `["Blk"]`; probe Blk `Length = Params.L` (12 mm), Round on Edge7, Edge12, no P2, nothing invalid. PASS |
| Live real difference: plant sets a string `Params.Note` after the snapshot restore | `SPEC_FAILED`, "rollback could not be proven … or the pre-mutation property state", `rolled_back` false. `fingerprint_after` equals `fingerprint_before` (`9663291c…`), so only the property comparison caught it. PASS. Plant removed. |

Verdict at 7ca3e996: **D3 closed; Defect 2 fix holds.** Still open: Defect 1 (Q7 live), now in a
speed round; CAP-6 to be re-measured later.

## Re-verify at c218d55f

Diff 9d6d7747..c218d55f: `usecases/shim.py` (`properties_snapshot` skips `_ElementMapVersion`, which a
reopened Body reads empty), new infc class `SnapshotProofWithBodiesTest` (3 tests), `build-14-8.md`.

Image rebuilt from the tree at c218d55f (`src tests` clean): `build_addon.py --release`, compose
`up -d --build`, `fcb-freecad start`. `dist/FreeCADBuddy-0.2.0.zip` sha256 `dcf4531d…acd88842c`.
Installed addon (`Mod` and managed venv) equals `git archive c218d55f` `src/freecad_buddy` (78 files).
Evidence: `tests/uat/run/2026-12-11-s14-8-verify-r3/c218d55f/`.

| Gate | Result |
|------|--------|
| ruff, 5 scripts checks, `gen_schemas --check` | all pass |
| validator hashes | the 8 graded rows equal the runner hasher; the 4 old export/render rows differ as at base |
| external (export) | 2382 passed, 15 failed (host environment: cua_wrapper 13, py_wrapper 2), 6 skipped |
| infc full | `Ran 1776 tests` `OK (skipped=1)` |
| batch tests | infc `test_document_batch` 102 OK |
| `run_mcp_e2e` / `run_mcp_edge_cases` on the rebuilt image | 29/29, 14/14 |

| Mutant (`mutate4.py`) | Result |
|---|---|
| S1 skip removed (`_ElementMapVersion` compared again) | 2 fail: `test_should_prove_the_rollback_of_a_recreated_bound_object_when_a_body_exists`, `test_should_prove_the_rollback_of_a_deferred_single_call_when_a_body_exists` |
| S2 over-broad skip (every property skipped) | batch module: 1 fail (`…deferred_single_call_when_a_body_exists`); full infc: also `test_unverified_close.DeferredPropertyRollbackTest.test_should_not_report_a_verified_rollback_when_the_abort_restored_nothing`. (The import errors in that run come from my mutant copy that holds only `src/` and `tests/`.) |

Test note (low): the new `test_should_still_fail_the_proof_when_a_user_property_differs_after_the_restore`
survives S2. It edits `Label`, which the object-state layer of the proof also sees. So it does not pin
that the property comparison still runs. `DeferredPropertyRollbackTest` pins that instead.

Live (rebuilt image, fresh doc `vr5_2d`: `Params.L` 12, box `Blk` with `Length = Params.L`, Body Pad +
Round, Body2 Disk):

| Check | Result |
|-------|--------|
| Red-team check 2d `[document_object_delete Blk, feature_part_primitive box Blk, feature_pad length 0]` | `INVALID_INPUT` at step 2 (the step's own code), `rolled_back` true, **`rolled_back_via_snapshot`**, `touched` `["Blk"]`. Probe: Blk 12 × 5 × 5 with `Length = Params.L`, Round on Edge7, Edge12, no P2, nothing invalid. Was `SPEC_FAILED` unproven at e6930cd0 and 9d6d7747. PASS |
| Real difference: same batch with a plant that sets `Params.L = 13` on the restored document (a VarSet value, no shape of its own) | `SPEC_FAILED`, "rollback could not be proven: … does not match the pre-mutation fingerprint … or the pre-mutation property state", `rolled_back` false; Blk 300 → 325 mm³ shown. The proof still catches a real difference. PASS. Plant removed. |

Verdict at c218d55f: **Defect 2 fixed.** RT-1..RT-7 and Observations 1, 2, 4, 5 closed; all gates,
sweeps, mutants and live checks pass. Still open: Defect 1 (Q7 live: per-step slope 0.246 s vs 0.15 s
allowance, measured at 9d6d7747; c218d55f changes only the rollback proof, so not re-timed) and D3
(step-state wording, low).

## Re-verify at 9d6d7747

Diff e6930cd0..9d6d7747: `usecases/batch.py` +13 (`_fill_step_states` fills each step's
`feature_state`/`sketch_state` from `states` when the batch recomputes; a failed batch whose bracket
saw no `touched` reports `run.touched`), new host and infc tests, `build-14-8.md`.

Image rebuilt from the tree at 9d6d7747 (`src tests` clean): `build_addon.py --release`, compose
`up -d --build`, `fcb-freecad start`. `dist/FreeCADBuddy-0.2.0.zip` sha256 `c8f348ab…b9d54715`.
Installed addon (`Mod` and managed venv) equals `git archive 9d6d7747` `src/freecad_buddy` (78 files).
Evidence: `tests/uat/run/2026-12-11-s14-8-verify-r3/9d6d7747/`.

| Gate | Result |
|------|--------|
| ruff, 5 scripts checks, `gen_schemas --check` (new export) | all pass |
| validator hashes `audit_references`, `run_mutation` | equal the runner hasher |
| external (export) | 2382 passed, 15 failed (`test_fcb_cua_wrapper` 13, `test_fcb_py_wrapper` 2: host environment), 6 skipped |
| infc full (export in the container) | `Ran 1770 tests` `OK (skipped=1)` |
| batch tests | infc 96 OK; host batch files 142 passed |
| `run_mcp_e2e` / `run_mcp_edge_cases` on the rebuilt image | 29/29, 14/14 |

| Mutant (`mutate3.py`) | Infc | Host | Killed by |
|---|---|---|---|
| R6 RT-6 seeding removed | 1 fail | 1 fail | `test_should_refuse_a_deferred_batch_when_a_step_degrades_an_old_unverified_member` |
| R7 RT-7 delete-plan Name freeing removed | 1 fail | 1 fail | `test_should_free_the_names_of_the_members_when_a_step_deletes_their_body` |
| F2b stale pre-recompute reading handed on | 96 OK | 2 fail | host `test_Should_flag_a_reference_a_recompute_made_and_a_later_recompute_dropped`, by verdict (`assert 'OK' == 'SPEC_FAILED'`), and the read-count test |
| F9 deferred batch recomputes after every step | 1 fail | 4 fail | infc `test_should_not_rebuild_the_document_when_a_deferred_batch_has_no_geometry_step` |

Live (`freecad-buddy-docker`, rebuilt image, fresh documents):

| Check | Result |
|-------|--------|
| RT-6 chain (doc `vr4_rt6chain`, same setup and `verify_shape` plant as the e6930cd0 row) | `feature_pad` refused, `RECOMPUTE_ERROR` `unverified.close_failed`, set `[Body, Pad, Profile]`. PASS |
| RT-6 batch (doc `vr4_rt6batch`) deferred `[sketch_set_datum Width 24, feature_pad P2]` | `SPEC_FAILED`, `failed_step` 0, `suspect_steps` [0, 0], `rolled_back_verified`, Pad stays unverified; probe Width 20, no P2. PASS |
| Obs 2: `mutation.touched` of a failed batch | RT-6 batch: `["Profile"]`; recomputing batch `[box Q, set_parameters Pad Length 12, cylinder radius 0]`: `INVALID_INPUT` at step 2, `rolled_back_verified`, `touched` `["Q", "Pad"]` (was `[]`). PASS |
| Obs 1: step state blocks (doc `vr4_rt7`, 4-step build batch) | every step's `feature_state`/`sketch_state` is `readable: true` and equals `states`. PASS |
| RT-7 `[document_object_delete Body, feature_part_primitive box Pad]` | `OK`, `undo_steps` 1, Pad a 1000 mm³ box, step state readable. PASS |

Step state wording (low doc item, D3 below): a step's state block is the object's FINAL state after
the batch, not its state after that step. Live: the `sketch_create` step reports
`geometry_count` 4 and the `feature_body_create` step reports volume 1280, though those steps left
0 geometries and an empty Body. The tool description says only that `states holds the final state of
each object the steps built`; `contracts/batch.py` says the same of `states`. Nothing says the step
blocks are final states too.

CAP-6 live on the 9d6d7747 image (`time_live.py`, one MCP session, 7 rounds of 2 single calls, one
batch of 4, one batch of 8, interleaved; `cap6/result.json`). A watch logged no other freecadcmd in
the container during the run (`cap6/contention.log` empty). A first run overlapped a builder
freecadcmd (`/tmp/fcb-r5f`) and is kept only as `cap6/result-contended.json`.

| Quantity | Value |
|---|---|
| one single call (median, n=14) | 2.84 s (2.50–4.25) |
| batch N=4 (median, n=7) | 3.42 s (3.25–5.00); limit 3.29 s: **miss by 0.13 s** |
| batch N=8 (median, n=7) | 4.40 s (3.98–4.65); limit 3.89 s: **miss by 0.51 s** |
| per-extra-step slope (N=8 − N=4) / 4 | **0.246 s** (allowance 0.15 s) |
| fixed gap (batch extrapolated to N=1 − one single call) | **−0.16 s** (the batch's fixed part is cheaper than one call) |

The contended run gave the same shape: slope 0.203 s, fixed gap −0.25 s. So live the miss comes from
the per-step slope, not from the fixed part. Headless at 18e8128e the slope was 0.19 s (thin pass at
N=8). The slope is fit from two points only (N=4, N=8).

Verdict at 9d6d7747: **RT-6, RT-7 and Observations 1, 2, 4, 5 closed**; all gates, sweeps, mutants and
live checks pass. Still open: Defect 1 (Q7 live, now traced to the slope), Defect 2 (unproven
rollback after delete + recreate of an expression-bound object; this head does not touch that path),
D3 (step-state wording, low).

## Re-verify at e6930cd0

Diff 18e8128e..e6930cd0: `src/freecad_buddy/usecases/batch.py` (+44/−10: the start-closed names
seed the first deferred close; a delete step frees the Names of its delete plan), host and infc tests,
`build-14-8.md`. Only the deferred path and the name-collision table change.

Image rebuilt from the tree at e6930cd0 (`git rev-parse HEAD` = e6930cd0, `src tests` clean at that
moment): `uv run --no-sync python scripts/build_addon.py --release`, then
`DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose -f tests/close-loop/docker/compose.yaml up -d --build`,
`fcb-freecad start`. `dist/FreeCADBuddy-0.2.0.zip` sha256 `d6b0589f…99cf714`. Installed addon
(`Mod` and managed venv) equals `git archive e6930cd0` `src/freecad_buddy` (78 files, sha256 each).
Evidence: `tests/uat/run/2026-12-11-s14-8-verify-r3/e6930cd0/`.

| Gate | Result |
|------|--------|
| ruff, 5 scripts checks, `gen_schemas --check` (new export) | all pass (`static.log`) |
| validator hashes `audit_references`, `run_mutation` | equal the runner hasher (unchanged rows) |
| external (export) | 2381 passed, 15 failed (`test_fcb_cua_wrapper` 13, `test_fcb_py_wrapper` 2: host environment), 6 skipped |
| infc full (export in the container) | `Ran 1766 tests` `OK (skipped=1)` |
| batch tests | infc `test_document_batch` 92 OK; host batch files 141 passed |
| `run_mcp_e2e` / `run_mcp_edge_cases` on the rebuilt image | 29/29, 14/14 |

| Mutant (`mutate2.py`) | Infc | Host | Killed by |
|---|---|---|---|
| R6 seeding of start-closed names removed (`members = []`) | 1 fail | 1 fail | `test_should_refuse_a_deferred_batch_when_a_step_degrades_an_old_unverified_member`; fake `test_Should_refuse_the_batch_When_a_deferred_step_degrades_an_old_unverified_member` |
| R7 delete-plan Name freeing removed (`return listed`) | 1 fail | 1 fail | `test_should_free_the_names_of_the_members_when_a_step_deletes_their_body`; fake `test_Should_free_the_names_of_the_members_When_a_step_deletes_their_body` |

Live (`freecad-buddy-docker`, GUI FreeCAD on the rebuilt image, fresh documents):

| Check | Result |
|-------|--------|
| RT-6 chain control (doc `vr3_rt6chain`): `Pad` made unverified by `feature_set_parameters Length 11 recompute:false`; plant (as the infc test): `verify_shape` fails on `Pad` once `Profile` Width ≠ 20. `sketch_set_datum Width 24 recompute:false` → OK deferred; `feature_pad P2 recompute:false` | `RECOMPUTE_ERROR` `unverified.close_failed` "verify_shape failed on Pad", `started: false`, set `[Body, Pad, Profile]`. PASS |
| RT-6 batch twin (doc `vr3_rt6batch`, same setup) deferred `[sketch_set_datum Width 24, feature_pad P2]` | `SPEC_FAILED` "verify_shape failed on Pad", `failed_step` 0, `suspect_steps` [0, 0], `rolled_back_verified`; `unverified` `[Body, Pad, Profile]` (Pad stays); probe Width 20 mm, no P2. Refused like the chain. PASS |
| RT-7 (doc `vr3_rt7`, Body/Profile/Pad) `[document_object_delete Body, feature_part_primitive box Pad 10³]` | `OK`, `undo_steps` 1, Pad is a 1000 mm³ box; one `document_undo` restores the start (`matches_pre_op` true). PASS |
| Red-team check 1: fillet step in a batch (doc `vr3_fillet`) `[feature_pad Pad, feature_fillet Round (Edge7, Edge12), feature_pad P2]` | `OK`, `undo_steps` 1; `UndoNames` holds one batch entry; no extra document left open; one `document_undo` restores the start fingerprint (`matches_pre_op` true). Failing twin `[pad, fillet, pad length 0]`: `INVALID_INPUT` at step 2, `rolled_back_verified`, digest equal, nothing applied. PASS |
| Red-team check 2a: delete and recreate a Name, later step fails: `[delete Round, feature_fillet Round (Edge4, Edge10), pad length 0]` | `rolled_back_verified` (abort, no snapshot restore); probe Round on Edge7, Edge12. PASS |
| Red-team check 2b: same with a plain `Part::Box` (doc without bodies) | `rolled_back_verified`. PASS |
| Red-team check 2c: same with a box whose `Length` is bound to `Params.L` (doc without bodies) | `rolled_back_via_snapshot`: the abort cannot prove it, the snapshot restore can. Correct, slower, undo history lost. PASS (as the red team predicted) |
| Red-team check 2d: 2c in a document that also holds PartDesign bodies (Body Pad + Round, Body2 Disk) | **`SPEC_FAILED`, "rollback could not be proven: the snapshot-restored document does not match the pre-mutation fingerprint … or the pre-mutation property state"**, `rolled_back` false. Seen 3 times (`vr3_fillet`, `vr3_recreate`, fresh `vr3_recreate2`). Probe: content looks restored (Blk 12 × 5 × 5 with its expression, Round on Edge7, Edge12, no P2, nothing invalid), undo history empty. See Defect 2. |

Re-verify verdict: **RT-6 and RT-7 fixed at e6930cd0**; gates, sweeps, mutants and live checks pass.
Red-team check 1 passes. Red-team check 2 finds Defect 2 (2d).

Verifier: opus 5.5, medium. Date 2026-12-11. Fresh verifier after the redesign.
Head 18e8128e (code commits 82862b30, 24f2cea6, f1388da0, 18e8128e), base 6c3425a7. Working tree
`src scripts tests/infc tests/external benchmarks` equal to head (`git diff 18e8128e` empty at start).
All gates ran on an export `git archive 18e8128e` (scratchpad) and, for FreeCAD, on its copy in the
container at `/tmp/fcb-verify-148c/export`.
Installed addon in the container (`Mod/FreeCADBuddy/freecad_buddy` and the managed venv) equals the
export `src/freecad_buddy` (78 `.py` files, sha256 per file). `dist/FreeCADBuddy-0.2.0.zip` sha256
`f0dbe2aa…a88022`. FreeCAD 26.3.0.
Evidence root: `tests/uat/run/2026-12-11-s14-8-verify-r3/` (logs, `mutate.py`, `mutants/`, `cap6/`,
red-team reruns, timing scripts). UAT: `tests/uat/run/2026-12-11-s14-8-uat-r3/`.

## Verdict

**PASS on correctness at 18e8128e; Q7 (CAP-6) open for the leader.** All gates green (infc 1761 OK,
external 2378 passed with the 15 known host failures, sweeps 29/29 and 14/14). Every falsification
the lead listed turns a test red (F1–F12, F5c, M04–M09). RT-1, RT-2, RT-4 and RT-5 behave as
decided, in the red-team scripts and live: RT-1 and RT-4 refused at step 0 exactly like the single
call (both modes), RT-2 refused by the end re-check (`failed_step` 0, `suspect_steps` [0, 2]), RT-5
and the rewritten value pass. A normal 4-step batch is one undo step. UAT 5/5 PASS, screenshots
inspected. Validator hashes equal the runner's hasher.
CAP-6 (decision 46) passes headless (N=4, N=8) but misses live over MCP in 3 of 4 comparisons
(N=4 by 0.37 s and 0.20 s, N=8 by 0.37 s in run 1, passes by 0.07 s in run 2). See Defect 1.

Scope: commit 18e8128e and the image built from it. Commit `e6930cd0` ("fix(batch): grade the old
unverified members at a deferred batch's first close") landed on the branch during my run (files
dated 11:08–11:09, commit 11:15, after my export). It is not verified here. The installed addon in
the container still equals 18e8128e at the end of my run.

## Gates

| Gate | Command | Result |
|------|---------|--------|
| ruff | `uv run --project <repo> --no-sync ruff check src scripts tests` (export) | `All checks passed!` |
| scripts | `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` (export, `PYTHONPATH=<export>/src`) | all rc 0; `gen_schemas --check OK` (`static.log`) |
| external | `pytest tests/external -q` in the export | 2378 passed, 15 failed, 6 skipped. The 15: `test_fcb_cua_wrapper` 13, `test_fcb_py_wrapper` 2 (host environment, plan Appendix A) (`external.log`) |
| infc full | container, `full.sh /tmp/fcb-verify-148c/export` (`freecadcmd … tests/run_tests.py`) | `Ran 1761 tests` `OK (skipped=1)` (`infc-full.log`) |
| e2e sweep | `run_mcp_e2e.py` from the export, H1 in the container over the installed addon | `29/29 checks passed` (`sweep-e2e.log`) |
| edge sweep | `run_mcp_edge_cases.py` from the export | `14/14 edge checks passed` (`sweep-edge.log`) |

No `freecad-buddy-workdir/` in the repo root (sweeps and pytest ran in the export).

## Validator hashes (`benchmarks/_registry/validators.yaml`)

Round 5 changed two rows. I computed them with the runner's own hasher
`benchmarks/runner.py` `_validator_src_hasher(name)` on the export (`hashcheck.log`):

| Row | yaml | runner hasher |
|-----|------|---------------|
| `audit_references` | `b5c27391c249…` | `b5c27391c249…` |
| `run_mutation` | `1924b5d3fc8b…` | `1924b5d3fc8b…` |

Equal. `verify_shape`, `grader`, `assertions`, `fingerprint`, `verify_sketch`, `spec_assertions` also
equal. Four rows (`verify_export_stl`, `verify_export_3mf`, `verify_export_step`,
`verify_render_tone`) differ, the same four as at base and in the previous verify: older than this
story, not graded here.

## Falsification

`mutate.py` makes exact-string edits on a copy of the export (each must match once).
Infc: `infc.test_document_batch` (87 tests) in `/tmp/fcb-verify-148c/m/<mutant>`, bound by
`timeout 300`. Host: `tests/external/test_document_batch.py`, `test_document_batch_fake.py`,
`test_mutation_contract.py` (138 tests). Unmutated export: infc 87 OK, host 138 passed.

| # | Mutant (file `usecases/batch.py` unless named) | Infc | Host | Killed by (example) |
|---|---|---|---|---|
| F1 | step 0: post-verify without its recompute and recompute check | 3 fail | 6 fail | infc `test_should_name_the_step_exactly_when_a_later_step_only_touches_the_object`; host `…sketch_step_follows_the_step_that_dropped_an_edge[True]` |
| F2 | TNP baseline never refreshed (`refs_before = refs_after` removed) | 1 fail | 2 fail | infc `test_should_refuse_the_batch_when_a_recompute_drops_a_reference_of_a_created_object`; host `test_Should_start_each_step_from_the_references_the_previous_step_ended_in` (equality test) and `…owner_was_created_by_an_earlier_step[True]` (created-owner test) |
| F2b | stale reading handed on: the step's pre-recompute reading becomes the next baseline | 87 OK | 1 fail | host only `test_Should_read_the_references_twice_per_step_and_once_to_start_…` (read count; see Observation 4) |
| F3 | no recompute/post-verify for a step whose tool reads no geometry | 7 fail 1 err | 7 fail | infc `test_should_name_the_step_exactly_when_its_own_post_verify_fails`; host RT-4 `…sketch_step_follows_the_step_that_dropped_an_edge[True]` |
| F4 | end re-check of result checks removed | 1 fail | 4 fail | infc `test_should_name_the_step_and_the_range_when_the_result_check_fails_at_the_end`; host RT-2 `test_Should_refuse_the_batch_When_a_later_step_degrades_an_earlier_sweep[*]` |
| F5 | deleted owner's old records kept in the next baseline (alone) | 87 OK | 138 pass | survives: alone it does not recreate RT-5 (the re-created owner is graded against what its step wrote) |
| F5c | RT-5 regression: F5 plus the re-created owner's records stacked on top (one key twice, as the old `created_references`) | 1 fail | 2 fail | infc `test_should_commit_when_a_step_deletes_a_fillet_and_a_later_step_creates_it_again`; host `test_Should_commit_When_a_step_creates_again_the_name_an_earlier_step_deleted[True]` |
| F6 | `failed_step` = the step before the failing one | 19 fail | 1 fail | infc `test_should_name_the_step_exactly_when_its_own_post_verify_fails` |
| F7 | a failing step stops the batch but keeps earlier steps (`raise` → `break`) | 14 fail 11 err | 5 fail | infc `test_should_roll_back_the_whole_batch_and_name_the_step_when_a_middle_step_fails` |
| F8 | two undo steps (commit and reopen between steps) | 6 fail 4 err | 6 fail | infc `test_should_apply_four_steps_as_one_undo_step_when_the_batch_passes` |
| F9 | deferred batch recomputes after every step | 87 OK | 4 fail | host only `test_Should_flag_the_dropped_reference_When_a_deferred_batch_recomputes_between_steps` (see Observation 5) |
| F10 | re-entrant lock (`held = registry`) | module hangs, killed by `timeout 300` (rc 124); bounded `RegistryLockTest`: 3 of 4 fail "the batch deadlocked on the registry lock" (360 s) | 138 pass | `test_should_not_deadlock_when_define_finds_nothing_to_change` |
| F11 | deferred close before a geometry step removed | 8 fail | 5 fail | infc `test_should_name_the_range_since_the_previous_close_when_a_deferred_close_fails` |
| F12 | `suspect_steps` never reported | 3 err | 5 fail | host `…degrades_an_earlier_sweep[*]` |
| M04 | no name-collision refusal | 5 fail | 1 fail | `test_should_refuse_before_start_when_a_name_is_already_an_object` |
| M05 | step carrying `doc` accepted | 1 fail | 1 fail | `test_should_refuse_before_start_when_a_step_carries_a_batch_level_field` |
| M08 | budget not summed (`hosts/tool_catalog.py`) | n/a | 3 fail | `test_Should_sum_the_step_budgets_When_the_batch_has_four_steps` |
| M09 | preview of a batch removed (`hosts/tool_catalog.py`) | 6 err | 1 fail | `test_should_preview_a_batch_and_apply_it_with_the_token_when_the_gate_is_on` |

Every falsification the lead listed turns at least one test red: per-step recompute skipped (F1),
baseline not refreshed (F2: equality test and created-owner test die), per-step post-verify skipped
for a non-geometry step (F3: RT-4 case dies), end re-check removed (F4: RT-2 case dies), RT-5
regression (F5c), `failed_step` not exact (F6), earlier steps kept (F7), two undo steps (F8),
deferred per-step recompute (F9, host only), re-entrant deadlock (F10, bounded).

### Red-team scripts at head

Copies of `rtscripts/test_rt.py` (first red team) and `test_rt8b.py` (second) ran on the export.
One harness fix in my copies: `@step_mode.repeatable` → `@step_mode.result_check` (renamed in
round 5). The scripts assert the old wrong outcome, so a failed assert there means the hole is closed.

| Case | Red team | 18e8128e (`redteam-rt*-at-head.log`) |
|------|----------|-----------|
| RT-1 batch `[set_datum, pad]` | OK CLEAN | `SPEC_FAILED`, `failed_step` 0 |
| RT-1b deferred batch + later close | OK, close None | `SPEC_FAILED`; the later close also refuses |
| RT-2 `[sweep, pad, datum]`, check marked as shipped | OK, S degenerate | `RECOMPUTE_ERROR` `sweep.degenerate`, `failed_step` 0, `suspect_steps` [0, 2] |
| RT-3 cut by two tools, then delete | `SPEC_FAILED` AttributeError | the fake cut of identical shapes now fails at its own step (`part_boolean.empty_result`, as a single call); the infc `DeletedCutTest` with offset boxes is green |
| RT-4 `[datum, pad, add_geometry Sk2]` | OK CLEAN (both modes) | `SPEC_FAILED` `FLAGGED` `DROPPED`, recompute true and false |
| RT-4 deferred batch + later close | OK, close None | `SPEC_FAILED` |
| RT-5 `[delete F, fillet F]`, `[fillet F, delete F, fillet F]` | `SPEC_FAILED` BROKEN | `OK` |

## Live checks (`freecad-buddy-docker`, GUI FreeCAD 26.3, fresh documents)

FreeCAD gives no natural reference drop here. For RT-1 and RT-4 I installed a one-shot plant with
`script_exec`, the same mechanism as the infc plant `plant_drop_on`: it wraps
`transaction.post_verify` and, on its first call inside the named tool's call stack, drops one
sub-element of the owner's reference (`Round.Base` to one edge, or `Sk2.delExternal(last)`), after the
recompute and before the audit. It was removed at the end (`post_verify` restored, `App._vr3_*` deleted).

| Check | Result |
|-------|--------|
| RT-1 control, single `sketch_set_datum Profile Width 20→24` (doc `vr3_rt1`: Pad 20×30×10, fillet `Round` on Edge7, Edge12, Body2 with `Disk`) | `SPEC_FAILED` `Round.Base DROPPED`, `rolled_back_verified`, digest equal. PASS |
| RT-1 batch `[sketch_set_datum Width 24, feature_pad P2 (Body2)]` | `SPEC_FAILED`, `failed_step` 0, no `suspect_steps`, `FLAGGED` `Round.Base DROPPED`, `rolled_back_verified`, `fingerprint_after == fingerprint_before` (`8e93ef22…`). Probe: `Round.Base ['Edge7','Edge12']`, Width 20 mm, no P2. Same refusal as the single call. PASS |
| RT-1 deferred twin (`recompute: false`) | `SPEC_FAILED`, `failed_step` 0, `suspect_steps` [0, 0], `FLAGGED` DROPPED, `rolled_back_verified`, digest equal. PASS |
| RT-4 control, single `sketch_set_datum Sk0 Width 24` (doc `vr3_rt4`: Pad0 20×30×10, `Sk2.ExternalGeometry` Pad0 Edge4, Edge7, Edge10) | `SPEC_FAILED` `Sk2.ExternalGeometry DROPPED`, `rolled_back_verified`. PASS |
| RT-4 batch `[sketch_set_datum Sk0, feature_pad P2, sketch_add_geometry Sk2 (point + Coincident)]` | `SPEC_FAILED`, `failed_step` 0, `Sk2.ExternalGeometry DROPPED`, `rolled_back_verified`, digest equal. Probe: 3 external edges, 0 geometry, Width 20, no P2. PASS |
| RT-4 deferred twin | `SPEC_FAILED`, `failed_step` 0, `suspect_steps` [0, 0], DROPPED, `rolled_back_verified`. PASS |
| RT-4 same batch, no plant | `OK`, 3 per-step `post_verify` blocks all `passed`, `undo_steps` 1, final audit CLEAN (PASS 8). The steps are valid; only the drop refuses them. PASS |
| RT-2 (doc `vr3_rt2`: Block 20×20×10, `Prof` circle r 2 at OffX 21 z 5 on XZ, `Spine` line along Y) `[feature_sweep S, feature_pad P2, sketch_set_datum Prof OffX 10]` | `RECOMPUTE_ERROR` `sweep.invalid_result` "S added no volume (0 mm^3)", `failed_step` 0, `suspect_steps` [0, 2], `rolled_back_verified`. Probe: no S, no P2, OffX 21 mm, volume 4000, Tip Block. Control `[sweep, pad]`: `OK`, S volume 4202.19, `undo_steps` 1. PASS (end re-check; a chain of single calls would commit this, as decision 45 accepts for non-result objects and the add-on covers for sweeps) |
| RT-5 (doc `vr3_rt5`: Pad + `Round` on Edge7, Edge12) `[document_object_delete Round, feature_fillet Round on Edge4, Edge10]` | `OK`, `undo_steps` 1, audit CLEAN, Round volume 5965.66. PASS |
| Value rewritten by a later step `[feature_set_parameters Pad Length 5, … Length 7]` | `OK`, `undo_steps` 1, Pad bbox [20, 30, 7], volume 4200. PASS |
| Normal 4-step batch (doc `vr3_normal`: `feature_body_create`, `sketch_create`, `sketch_add_geometry` 16×8 rect + 11 constraints, `feature_pad` 10) | `OK`, 4 per-step `post_verify` blocks, `undo_steps` 1, Pad volume 1280. One `document_undo {expect_fingerprint 4f53cda1…}`: undone `buddy: document_batch: 4 steps 10`, `matches_pre_op` true, `undo_count` 0. PASS |

## CAP-6 (decision 46: batch ≤ one single call + 0.15 s × (N − 1))

Reference COPY `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd` (sha256 `1db4d535…`, 123
objects) copied to `/tmp/fcb-verify-148c/cap6-copy.FCStd`; the original was never opened. Steps are
sketch pairs (`sketch_create` + `sketch_add_geometry` circle), as in the builder's and the previous
verifier's timing. Each run alone on the container.

Live, GUI FreeCAD over MCP HTTP (`time_live.py`, one MCP session, one untimed warm-up pair, 5 rounds
of 2 single calls, one batch of 4, one batch of 8):

| Run | N | One single call (median, n=10) | Batch (median, n=5) | Limit | Pass |
|-----|---|---|---|---|---|
| 1 (`cap6/result.json`) | 4 | 2.96 s | 3.77 s | 3.41 s | **no** (+0.37 s) |
| 1 | 8 | 2.96 s | 4.38 s | 4.01 s | **no** (+0.37 s) |
| 2 (`cap6/result-2.json`) | 4 | 3.66 s | 4.31 s | 4.11 s | **no** (+0.20 s) |
| 2 | 8 | 3.66 s | 4.64 s | 4.71 s | yes (−0.07 s) |

Headless, freecadcmd in the container (`scripts/automation/time_batch.py` of the export,
`timing_headless.sh`; single = four single calls / 4; 5 runs each):

| N | One single call (median) | Batch (median) | Limit | Pass |
|---|---|---|---|---|
| 4 (`cap6/headless-n4.json`) | 2.67 s | 2.92 s | 3.12 s | yes (−0.20 s) |
| 8 (`cap6/headless-n8.json`) | 2.69 s | 3.67 s | 3.74 s | yes (−0.06 s) |

Reading at this head: the two-point slope (N=8 − N=4) / 4 is 0.15 s live in run 1, 0.08 s in run 2,
and 0.19 s headless (thin margin at N=8). Live samples are noisy (single 2.69–4.57 s). The cleaner
interleaved run at 9d6d7747 (n=14/7/7, contention logged) puts the miss on the slope, not on the
fixed part; see that section.
Decision 46 was measured headless; the previous verifier measured live. Q7 holds headless and fails
live (3 of 4 live comparisons).

## UAT (fresh runner, sonnet low) — `tests/uat/run/2026-12-11-s14-8-uat-r3/`

Brief `BRIEF.md` (exact payloads, fixture scripts, an observer plant for TC-B and TC-D). The
harness refused the runner's file write; I saved its returned results as `REPORT.md`.

| TC | Grade | Key evidence | Verifier inspection |
|----|-------|--------------|---------------------|
| A 4-step batch, one undo step | PASS | `OK`, 4 per-step `post_verify` passed, `undo_steps` 1, volume 1280, one undo entry, `document_undo` `matches_pre_op` true, `undo_count` 0; `verify_state` Pad `satisfied` | `A2-tree.png`: 16×8×10 block, Body > Origin, Pad; `A3-undone.png`: empty view, tree only `uatA3` |
| B RT-1 | PASS | control and batch `SPEC_FAILED` `Round.Base DROPPED`; batch `failed_step` 0, no range, FLAGGED, digest equal F0; probe edges kept, Width 20, no P2; `verify_state` Round `satisfied` | `B1`/`B2`: block with two rounded long top edges, tree Origin, Pad, Round; only the Disk sketch outline, no P2 cylinder |
| C RT-2 | PASS | `RECOMPUTE_ERROR` `sweep.invalid_result`, `failed_step` 0, `suspect_steps` [0, 2]; probe no S, no P2, OffX 21, volume 4000; control OK, S 4202.19 | `C1-refused.png`: plain block, profile outline on its side, no rod; `C2-control.png`: rod along the block side, small P2 cylinder, tree shows S |
| D RT-4 | PASS | control, batch and deferred twin `SPEC_FAILED` `Sk2.ExternalGeometry DROPPED`, `failed_step` 0 (deferred `[0, 0]`); probe 3 external edges, no added point, Width 20, no P2; `verify_state` Sk2 `satisfied` | `D1-refused.png`: plain 20×30 block, no P2 cylinder (captured before the expand) |
| E RT-5 + rewritten value | PASS | delete-then-recreate `OK`, volume 5965.66, CLEAN; Length 5 then 7 `OK`, bbox [20, 30, 7], each one undo step; `verify_state` Round `satisfied` | `E1-final.png`: 20×30×7 block, two short top edges rounded, tree Origin, Pad, Round |

Runner notes: background clicks on the tree expander did not open it; one foreground click per TC,
as allowed. The runner also saw the two items in Observations 3 and 6.

## AC map

| Q | Result | Evidence |
|---|--------|----------|
| Q1 one mutation, one gate, one snapshot, one undo step | PASS | F8 killed; live 4-step batch one undo entry, `document_undo` restores the start fingerprint |
| Q2 whole rollback, exact `failed_step`, no range when recomputing, `suspect_steps` only for a deferred close or the end re-check | PASS | F6, F7, F12 killed; live RT-1/RT-4 `failed_step` 0 with no range; deferred twins `[0, 0]`; RT-2 `[0, 2]` |
| Q3 refusals before start | PASS | M04, M05 killed |
| Q4 per-step recompute + full post-verify against a fresh baseline; deferred = chain of deferred calls | PASS | F1, F2, F3, F4, F5c, F11 killed; F9 killed on host only; live RT-1, RT-2, RT-4, RT-5, value rewrite |
| Q5 budget sum | PASS | M08 killed |
| Q6 preview | PASS | M09 killed |
| Q7 CAP-6 ≤ one call + 0.15 s × (N − 1) | **FAIL live / PASS headless** | CAP-6 tables |
| Q8 no re-entrant deadlock | PASS | F10 killed by the bounded `RegistryLockTest` (3 fail); module hang bounded by `timeout` |
| Q9 additive contracts, schemas | PASS | `gen_schemas --check OK`, `check_status_vocab` rc 0 |
| Q10 gates and UAT | PASS | gates table; UAT 5/5, `verify_state` satisfied, screenshots inspected |

## Defects

1. **FIXED at 683893a2 (live slope 0.056 s per step, N=4 and N=8 pass).** **Q7 (CAP-6) not met live.** Live GUI over MCP on the reference copy: N=4 batch 3.77 s vs limit
   3.41 s (run 1) and 4.31 s vs 4.11 s (run 2); N=8 4.38 s vs 4.01 s (run 1), 4.64 s vs 4.71 s (run 2,
   pass). Headless meets it (N=4 2.92 vs 3.12 s; N=8 3.67 vs 3.74 s). Not a correctness defect. The
   leader decides which measurement Q7 means; if live, it needs either the saving decision 46 did not
   take or a larger allowance.

2. **FIXED at c218d55f (cause: `Body._ElementMapVersion` reads empty after the snapshot reopen, and
   the property proof compared it).** Unproven rollback after delete + recreate of an expression-bound object (medium, found at
   e6930cd0, code path unchanged since 18e8128e). In a document with PartDesign bodies, the batch
   `[document_object_delete Blk, feature_part_primitive box Blk, <failing step>]` where `Blk.Length` is
   bound to `Params.L` ends `SPEC_FAILED`, `rolled_back: false`, "rollback could not be proven: the
   snapshot-restored document does not match the pre-mutation fingerprint … or the pre-mutation
   property state". The document content looks restored, but the result says it is not proven and
   the undo history is gone. Chain: the abort cannot relink the original object under the reused Name
   (red team, `transaction.py:884-891`), so the bracket restores the snapshot; on a document with
   bodies the snapshot-restore proof then fails (the same document without bodies proves via
   snapshot). Not isolated further: whether the snapshot-restore proof fails on such documents for any
   single call too (pre-existing) or only here. A single call cannot delete and recreate a Name in
   one transaction, so this outcome is reachable only through a batch. Reproduction steps are in
   the e6930cd0 live table (rows 2c, 2d).

3. **FIXED at 7ca3e996 (tool description and contract now say it).** **Step state wording (low, doc, found at 9d6d7747).** Each step's `feature_state`/`sketch_state`
   is the object's final state after the batch, not its state after that step. Neither the tool
   description nor `contracts/batch.py` says so (they say it only of `states`).

No other correctness defect found.

## Observations (not defects)

1. Step results carry the tool's own state block unread: `steps[i].result.sketch_state` and
   `feature_state` show `readable: false` (live, every step), while the top-level `states` hold the
   readable final state. The tool description points to `states`; an agent reading `steps[i]` sees
   an empty state.
2. A failed batch reports `mutation.touched: []` (live RT-1, RT-2, RT-4), where a failed single call
   reports what it touched (`["Profile"]`).
3. A deferred batch refused after a proven rollback leaves the objects its close rebuilt in the
   unverified set (`["Body","Pad","Profile","Round"]` live). Known from the previous verify; the next
   recomputing call closes them.
4. Test gap (low): no infc or fake test tells the baseline read after a step's recompute from the one
   read before it (F2b survives everything except the read-count test, which dies only because the
   mutant reads once more). The design hands on the audit's own post-recompute reading
   (`audit_references(live_out=)`), which the code does; nothing pins its timing against a recompute
   that rewrites a reference legitimately.
5. Test gap (low): no infc test counts recomputes of a deferred batch; F9 dies only in the host fake.
6. RT-2 rollback reports `rolled_back_verified` with `fingerprint_after` ≠ `fingerprint_before`
   (`a24b8a27…` → `a9f67142…`): the sweep consumed the profile sketch; the proof matched on per-object
   geometric invariants. The probe shows the full pre-batch state. Same as the previous verify.
7. CAP-6 live single-call median moved from 2.96 s to 3.66 s between two runs ten minutes apart, with
   no other load in the container: compare only within one run.

## End state

After the 683893a2 re-verify: container image as the builder built it from 6d4f0876 (equal to
683893a2 `src`), FreeCAD pid 1195, 0 documents open, `/healthz` serves pid 1195; all my plants
removed (`post_verify`, `recompute_and_verify`, `verify.verify_shape` restored); `/tmp/fcb-verify-148c`
removed; no process of mine running. No commit.

After the 7ca3e996 re-verify: container rebuilt from the 7ca3e996 export addon and running, FreeCAD
pid 210, 0 documents open, `/healthz` serves pid 210; my restore plant removed; `/tmp/fcb-verify-148c`
removed. The one freecadcmd in the container is the builder's (`/tmp/fcb-r5f`). No commit. The
container is free for the builder's live profiling.

After the c218d55f re-verify: container rebuilt from c218d55f and running, FreeCAD pid 204, 0
documents open, `/healthz` serves pid 204; my restore plant removed; `/tmp/fcb-verify-148c` removed.
The one freecadcmd in the container is the builder's (`/tmp/fcb-r5f`). No commit.

After the 9d6d7747 re-verify: container rebuilt from 9d6d7747 and running, FreeCAD up, 0 documents
open; my `verify_shape` plant removed (`App._vr4_vs_*` deleted); `/tmp/fcb-verify-148c` removed; no
process of mine running. No commit.

After the e6930cd0 re-verify: container rebuilt from e6930cd0 and running, FreeCAD pid 333, 0
documents open, `/healthz` serves pid 333; my plants removed (`verify.verify_shape` restored,
`App._vr3_vs_*` deleted); `/tmp/fcb-verify-148c` removed. The one freecadcmd in the container is the
builder's (`/tmp/fcb-r5f`). The working tree now holds new uncommitted edits in `src` and `tests`
(4 files, not mine, not verified).

At the end of the 18e8128e run: container up, FreeCAD running (pid 359), 0 documents open, `/healthz` serves pid 359. My plant
removed (`transaction.post_verify` restored, `App._vr3_*` deleted); the runner removed `App._uat_plant`.
`/tmp/fcb-verify-148c` removed from the container; no freecadcmd of mine running. No
`freecad-buddy-workdir/` in the repo root. No commit. Files I wrote: this report,
`tests/uat/run/2026-12-11-s14-8-verify-r3/`, `tests/uat/run/2026-12-11-s14-8-uat-r3/`.
