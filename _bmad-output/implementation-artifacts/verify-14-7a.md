# Story 14.7a: verification

Verifier: verifier-14-7a (opus, medium). Dates: 2026-12-10 (round 1), 2026-12-11 (round 3).
Head verified: **`60192b92`** (round 3: `257d98d3` fixes + `60192b92` lens patches, per `triage-14-7a-r3.md`). Sections 1-8 below are the round-1 run at `ff23133d`; section 0 supersedes their verdict.
Quality bar: `quality-bar-14-7a.md` (Q1-Q11). Builder report: `build-14-7.md`. Red team: `redteam-14-7a.md`.

## 0. Round 3 at `60192b92` (current)

### 0.1 Environment
- Builder rebuilt the image at the head. The installed addon equals the head: md5 of every `.py` under `Mod/FreeCADBuddy/freecad_buddy` equals `git archive 60192b92` `src/freecad_buddy` (empty diff). Working-tree `src/` equals the head. Healthz `freecad_pid: 217`.
- Exports: `<scratch>/exp2` (gates), `<scratch>/mut2` (mutants). Infc mutants under `/tmp/fcb-verify-147a` in the container.

### 0.2 Gates
| Gate | Result |
| --- | --- |
| ruff, `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` | all OK / exit 0 |
| `pytest tests/external -q` (export) | `15 failed, 2245 passed, 6 skipped`; the 15 = `test_fcb_cua_wrapper` x13 + `test_fcb_py_wrapper` x2 (Appendix A, bash 3.2) |
| infc full, container | `Ran 1641 tests in 175.589s` / `OK (skipped=1)` (expected 1641) |
| `run_mcp_e2e.py` / `run_mcp_edge_cases.py` | `29/29 checks passed` / `14/14 edge checks passed` |

### 0.3 Mutants (infc `test_unverified_close` + `test_script_exec_bracket`, 108 tests; baseline 0 red)
| Id | Mutant | Red test | Verdict |
| --- | --- | --- | --- |
| N1b | close moved after `confirm.gate_mutation` in `_feature_mutation` | `GateOrderTest...rollback_baseline_after_the_close...` | killed (was G1) |
| N2 | close aborts instead of commits on fail | `PadFixtureTest...commit_the_close_transaction_when_the_checks_fail` | killed (was G2) |
| N6 | `document_undo` without `reseed_unverified` | `PadFixtureTest...empty_the_set_when_the_undo_recompute_rebuilds_every_member_clean` | killed (was G3) |
| R1 | close accepts a still-Touched member (`if False:` for the pending check) | `StillTouchedTest` | killed |
| R2 | no `shim.touch_objects` on a deferred commit | `DeferredFilletReopenTest` | killed |
| R3 | deferred rollback proof without the property snapshot (`_with_properties` removed) | `DeferredPropertyRollbackTest...abort_restored_nothing` | killed |
| R4 | preview closes the live set again | `PreviewTest...leave_the_live_document_and_set_unchanged...` | killed |
| R7a | `preview._error_sweep` frozen-unaware | `FrozenTouchedTest...preview_or_render_sweeps` | killed |
| R7b | boolean input check frozen-unaware | `FrozenTouchedTest...boolean_checks_its_inputs` | killed |
| R7c | `screenshot._document_is_dirty` frozen-unaware | `FrozenTouchedTest...preview_or_render_sweeps` | killed |
| O1 | no re-join of restored Touched objects after a deferred rollback | `DeferredPropertyRollbackTest...rejoin_a_restored_touched_object...` | killed |

11 of 11 killed.

### 0.4 Live through `freecad-buddy-docker` (docs `VerifyR3`, reopened as `rt2-fillet`)
| Case | Result |
| --- | --- |
| CAP-5 | 3 deferred primitives -> `unverified` `["BoxA","CylB","SphC"]`; recomputing BoxD OK; undo list `['buddy: part box BoxD', 'close unverified', 'buddy: part sphere SphC', 'buddy: part cylinder CylB', 'buddy: part box BoxA']`. PASS |
| RT-1 (SkipRecompute) | `doc.RecomputesFrozen = True`, recomputing BoxD -> `RECOMPUTE_ERROR` `unverified.close_failed`, `started: false`, message `recompute left 3 object(s) Touched: BoxA, CylB, SphC; the document may skip recomputes (RecomputesFrozen)...`, objects status `Touched`; BoxD absent; set kept. After `RecomputesFrozen = False` the same call passes (CAP-5 row). PASS |
| RT-2 (deferred fillet, save/close/reopen) | Body adopting BoxA, deferred `feature_fillet` FilletR -> `unverified ["Body","FilletR"]`; `document_save` to `tests/uat/run/2026-12-11-s14-7a-verify-r3/rt2-fillet.FCStd`, `document_close`, `document_open`; next deferred probe edit reports `unverified ["Body","FilletR","Probe"]`; `verify_recompute` then closes it OK. PASS |
| RT-3 (failed deferred property-only edit) | deferred `feature_set_expression` cycle (`BoxD.Length` <-> `CylB.Height`): `expression.cycle`, `rolled_back_verified`, `unverified ["BoxD"]` (O1 re-join). The abort-restores-nothing case cannot be produced live (undo is always on); it is covered by `DeferredPropertyRollbackTest` and killed mutant R3. A Label-only deferred `feature_set_parameters` commits deferred and joins the set. PASS |
| RT-4 (preview read-only) | set `["BoxD"]`; undo list identical before and after `preview_dry_run`, set unchanged; apply with `confirm.preview_id` OK, `unverified: []`, one `close unverified` entry made by the apply. PASS |
| GUI | `tests/uat/run/2026-12-11-s14-7a-verify-r3/01-rt2-reopened.png` (tree BoxA, CylB, SphC, BoxRenamed, Body, Probe); `verify_state` tree item `BoxRenamed` `satisfied` (FilletR is inside the collapsed Body: `unknown`, not used) |

Observations (low, not blocking):
- R3-O1: the first failed cycle after the reopen reported `rolled_back_verified` with `fingerprint_before` `df91b675…` != `fingerprint_after` `b63ef394…` (accepted through the mass-property path plus the new property comparison). The repeat gave equal digests. Shapes did not change; likely a stale gate fingerprint after the reopen. Not a 14.7a regression.
- R3-O2: `preview_dry_run` now lists a deferred member as `pre_existing_errors: [{"object":"BoxD","error":"Touched"}]` (validity status stays OK). Before round 3 the live close had cleared it. Wording only.
- R3-O3: a deferred `feature_set_parameters` on an expression-bound property (bench, `left_fin.Length`) commits OK; the expression silently restores the value at the close. Known accepted risk (`recompute_check` does not run for deferred edits, build report round 2).
- R3-O4: the reference copy has a latent failure: any full recompute leaves `seat_plug` `Null shape` (probe: touch all + recompute -> `[('seat_plug', 'Null shape')]`). Once `seat_plug` is in the set (after a `document_undo` re-seed), every recomputing mutation is refused with `unverified.close_failed` until the object is fixed. Correct AD-5 behaviour, but heavy for a document that opens with a latent error.

### 0.5 Cost of the property snapshot
Reference copy `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd`, copied to `/tmp/fcb-verify-147a/bench/bench.FCStd` in the container, opened in the GUI FreeCAD through the proxy, never saved. 123 objects. Wall-clock per MCP call from a host client (`mcp` streamable HTTP). Rosetta container: compare ratios, not absolute numbers.

| Measure | Deferred (`recompute: false`) | Normal | Notes |
| --- | --- | --- | --- |
| `shim.properties_snapshot(doc)` alone (`script_exec` read) | 0.026, 0.027, 0.029, 0.033, 0.034, 0.035, 0.051 s (n=7) | - | 123 objects, 2353 property values. The new cost per deferred edit is about 0.03 s (two reads on a failure) |
| `feature_part_primitive` 2 mm box, warm doc, undo after each (n=3 each) | 3.04, 2.62, 2.97 s; median 2.97 s | 2.81, 2.51, 2.87 s; median 2.81 s | creating a box rebuilds only the box, so both run about the same; the time is mostly the two fingerprints |
| `feature_set_parameters` on VarSet `sensor_parameters.leg_bottom_left_minus_x`, warm doc (bench 5, sample 0) | 2.79 s | not measurable: the undo's full recompute put `seat_plug` (R3-O4) in the set, so every later edit was refused | |
| same edit, fresh open of the copy | 28.47 s (n=1) | `TIMEOUT` at 121.17 s (n=1), then FreeCAD hangs (see H1) | n>=3 not reached: each normal sample hangs FreeCAD |

Conclusion: the property snapshot that round 3 adds costs about 0.03 s on a 123-object document, which is noise next to the 2.5-3 s fingerprints. A deferred VarSet edit completes (2.8 s warm, 28 s cold). The same edit with a recompute runs past the 120 s budget on this container. Samples are below n=3 for the VarSet rows because of H1.

### 0.6 Verdict at `60192b92`
**PASS for the 14.7a contract. One new high finding (H1) goes to the leader and is not attributed to 14.7a.**

- R3-1 to R3-7 and verifier gaps G1-G3 are fixed. Each has a test that a mutant turns red: 11 of 11 killed. RT-1, RT-2, RT-3 (positive case) and RT-4 hold live.
- Gates green at `60192b92`: ruff, 5 scripts, external 2245 passed / 15 Appendix A failures, infc 1641 OK, e2e 29/29, edge 14/14.
- Q1-Q11 from section 5 still hold. Q2 (undo re-seed) and Q4 (commit on fail) are now pinned by tests. Q3 now also requires that a member left Touched fails the close.

**H1 (high, cause unknown, not attributed):** the GUI FreeCAD freezes after a long VarSet edit on the reference copy. Evidence: `tests/uat/run/2026-12-11-s14-7a-verify-r3/` (`02-busy-check.png`, `03-hang-repro.png`, `addon-hang-1.log`, `addon-hang-2.log`, `freecad-hang-*.log`).
- Run A (bench 6): deferred VarSet edit right after `document_open`. The audit log has the `before` record (17:25:52Z) but no `after`. The proxy returned `TIMEOUT` at 120 s.
- Run B (repro): normal VarSet edit right after `document_open` -> `TIMEOUT` at 121 s.
- After both runs: FreeCAD at 0 CPU ticks over 10 s, `/proc` state `S`; every bridge call returns `marshal_timeout: true`; AT-SPI returns nothing (`degraded: x11_property_fallback_partial`). No dialog is on screen. Only `fcb-freecad stop` (kill) recovers it. I restarted FreeCAD twice; I did not restart the container.
- Run C: the same deferred edit, fresh open, after a restart, completed in 28.47 s with no hang.
- Attribution: in run B the set is empty, so the 14.7a code does nothing on that path (`close_before_gate` returns at once; `_with_properties` and `touch_objects` run only for deferred edits). So H1 is most likely in the code before 14.7a or in FreeCAD 26.3 under Rosetta. The memory note on the 26.3 main thread waiting in `take_gil` fits, but is not proven. Run A shows the deferred path can freeze too.
- Not done: a Python stack dump of the frozen process. `uvx py-spy dump` in the container was denied by the permission classifier; I did not retry. An A/B on a `f57cd343` image was not run.
- Next step (leader or user): allow a stack dump (`py-spy`, or `faulthandler` in the addon), or run the same repro on a base image. `tests/uat/run/2026-12-11-s14-7a-verify-r3/repro_hang.py recompute` (needs the copy at `/tmp/fcb-verify-147a/bench/bench.FCStd`: `docker exec -u cua fcb-desktop cp /repo/tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd <that path>`) reproduces it in about 2.5 min.

Other findings (low): R3-O1 to R3-O4 in 0.4. Decision 39 is still open for the user.

End state: FreeCAD pid 13974 running, no documents open, `/tmp/fcb-verify-147a` removed, nothing of the verifier's running.

## 1. Environment

- `src/` in the working tree equals `ff23133d` (`git diff --stat HEAD -- src tests/infc tests/external` is empty).
- Image rebuilt at head: `uv run python scripts/build_addon.py --release`, then `DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose -f tests/close-loop/docker/compose.yaml up -d --build`, then `docker exec -u cua fcb-desktop fcb-freecad start`. Healthz: `{"service":"freecad-buddy-mcp-proxy","freecad_pid":173,...}`. FreeCAD 26.3 in the container; installed addon holds `usecases/unverified.py`.
- Host gates ran in an export: `git archive ff23133d | tar -x -C <scratch>/exp`, `PYTHONPATH=<scratch>/exp/src`, `uv run --project <repo> --no-sync ...`. Repo `.venv` not repointed.
- Mutants ran in a second export (`<scratch>/mut`), copied per mutant; infc mutants ran in the container under `/tmp/fcb-verify-147a` with a module-filter runner (`vrun.py`: `unittest.TestLoader().loadTestsFromNames`).

## 2. Gates

| Gate | Command | Result |
| --- | --- | --- |
| ruff | `ruff check .` (export) | `All checks passed!` |
| imports | `python scripts/check_imports.py` | `check_imports OK` |
| status vocab | `python scripts/check_status_vocab.py` | `check_status_vocab OK` |
| schemas | `python scripts/gen_schemas.py --check` | `gen_schemas --check OK` |
| provenance | `python scripts/check_provenance.py` | `check_provenance OK` |
| skill shape | `python scripts/check_skill_shape.py` | exit 0 |
| external | `pytest tests/external -q` (export) | `15 failed, 2245 passed, 6 skipped`. The 15 = `test_fcb_cua_wrapper` x13 + `test_fcb_py_wrapper` x2 (bash 3.2 `mapfile`, plan Appendix A). Appendix A items `test_rpc_client`, `test_parameters_contract`, `test_uat_runner_container` pass here. No new failure. |
| infc full | container form of plan §3 (`/tmp/fcb-infc-v`) | `Ran 1631 tests in 174.775s` / `OK (skipped=1)` |
| e2e sweep | `uv run --no-sync python scripts/automation/run_mcp_e2e.py` | `29/29 checks passed`, exit 0 |
| edge sweep | `uv run --no-sync python scripts/automation/run_mcp_edge_cases.py` | `14/14 edge checks passed`, exit 0 |

## 3. Falsification (mutants)

Baseline (unmutated copy): external `test_unverified_contract.py` + `test_mcp_surface.py` 119 passed; infc `test_unverified_close` + `test_script_exec_bracket` 98 run, 0 red.

| Id | Mutant (one edit) | Red tests | Verdict |
| --- | --- | --- | --- |
| M1a | close removed from `_feature_mutation` (`features.py:424-427`) | 3 infc (CAP-5 one close; failing close refusal; close before a deferred geometry reader) | killed |
| M1b | close moved AFTER `confirm.gate_mutation` (gate fingerprint taken before the close) | none | **survived** (test gap G1) |
| M2 | close aborts instead of commits when the checks fail (`unverified.py` `finally`) | none | **survived** (test gap G2) |
| M3 | `"started": False` removed from the refusal | 5 infc | killed |
| M4 | failed deferred edit recomputes after the abort (`transaction.py:787` `if True`) | 1 infc (digest-equal rollback without recompute) | killed |
| M5 | `block["deferred"] = True` removed | 1 external + 3 infc | killed |
| M6 | `document_undo` does not call `reseed_unverified` | none | **survived** (test gap G3) |
| M7a | frozen guard removed from the shared `recompute_error_state` | 1 infc (`FrozenTouchedTest` sweep) | killed |
| M7b | `verify_recompute` sweep uses a raw `Invalid/Error/Touched` test (former `verify.py` copy) | none | survived, equivalent on 26.3 (see note) |
| M7c | `document_recompute` sweep uses a raw test (`documents.py` copy) | none | survived, equivalent on 26.3 (see note) |
| M8 | `feature_mirror` removed from `READS_GEOMETRY` | 2 external | killed |
| M9 | `feature_fillet` flipped to False | 2 external (table pinned); infc none | killed |
| M10 | preview without the close (`preview.py:468` `refusal = None`) | 3 infc (preview->confirm applies; changed-doc refusal; failing-close preview refusal) | killed |

Notes:
- Decision 7 "both copies": the builder removed the `verify.py` copy; both sweeps now call one predicate `documents.recompute_error_state` (`documents.py:210-220`). M7a (the predicate) is killed. M7b/M7c reach the sweep only after a whole-document recompute, which on 26.3 clears `Touched` on a frozen object (builder mismatch 2). `test_should_report_the_frozen_object_and_no_error_when_the_document_recomputes` stays green under both mutants, which confirms the guard is unreachable at those sites on 26.3. Equivalent mutants, not a defect.
- G1 (M1b): with the close after the gate, `fingerprint_before` and the rollback baseline are the pre-close digest. Live, the close does change the digest (VD `fingerprint_before` `3788e9bf…` != VC `fingerprint_after` `22f694da…`), so under M1b a failing recomputing edit after a close would compare its rollback against a stale digest. No test asserts `fingerprint_before` equals the post-close digest, or a failing recomputing edit after a passing close. Verifier probe (scratch only, `test_probe_gate_order.py`: deferred sphere, then a recomputing box whose op raises): baseline green (`rolled_back_verified`, `fingerprint_before` = post-close digest); M1b red (`AssertionError: None != 'rolled_back_verified'`). So M1b is a real behaviour change; the product is right and the suite misses it.
- G2 (M2): a failed close whose recompute writes no property records no undo step (builder mismatch 1), so commit and abort look the same. No test uses a close whose recompute writes a property.
- G3 (M6): the undo test's only surviving member `BoxA` stays broken, and `registry.unverified` prunes the deleted `BoxB`, so the set is `["BoxA"]` with or without the re-seed. No test has a member that the undo's recompute rebuilds clean (live case VE below: set went `["VE"]` -> `[]`).

## 4. Live CAP-5 check (`freecad-buddy-docker`, verifier, doc `VerifyCap5`)

| Check | Result |
| --- | --- |
| 3 x `feature_part_primitive recompute:false` (VA box, VB cylinder, VC sphere) | each `post_verify.deferred: true`, `is_valid: "not_measured"`, `passed: true`; `unverified` `["VA"]` -> `["VA","VB"]` -> `["VA","VB","VC"]` |
| recomputing box VD | OK, `unverified: []`; undo list `['buddy: part box VD', 'close unverified', 'buddy: part sphere VC', 'buddy: part cylinder VB', 'buddy: part box VA']`: exactly one close, before VD |
| broken member: VE deferred, `feature_set_parameters` VE `Length 0` deferred, then recomputing VF | `RECOMPUTE_ERROR`, `unverified.close_failed`, `detail.data.started: false`, `objects ["VE"]`, message `VE: Length of box too small`; VF absent; `HasPendingTransaction` False; failed close left no undo entry |
| `verify_recompute` with the broken set | same refusal |
| `document_undo` | undid `buddy: set parameters on VE 1`; `unverified: []` (re-seed) |
| failing deferred `feature_set_expression` (cycle VB.Height <-> VC.Radius) | `RECOMPUTE_ERROR` `expression.cycle`, `rolled_back: true`, `rollback_proven: rolled_back_verified`, before = after = `f095924b…` |
| VH deferred, `preview_dry_run` box VI, apply with `confirm.preview_id` | preview OK (volume +27), apply OK, `unverified: []`; close entry sits under VH's step (made by the preview) |
| `feature_set_parameters` (reads-geometry True) with set `["VE"]` | closed first: `close unverified` entry between `part box VE` and `set parameters on VE 1` |

Document closed afterwards.

Observation (not a 14.7a defect, 14.7b scope): a deferred edit's `changed` block reports the shape as it is before any recompute, for example VC sphere `volume: 0, area: 0`, while `feature_state.readable` is false. A reader can mistake it for a real measure.

## 5. AC map

| Q | Verdict | Evidence |
| --- | --- | --- |
| Q1 recompute:false on every typed mutating tool; deferred block; additive | PASS | 26 tools (not 24; builder mismatch 3) carry `recompute` in the live schema (`feature_part_primitive`, `feature_set_parameters`, `feature_set_expression`, `feature_fillet`, `feature_body_create` read via ToolSearch); deferred block live: `deferred: true`, `not_measured`, `tnp_audit UNSUPPORTED`, `recompute_clean: true`, `passed: true`; still `fcb.mutation/2`; contract diff is 3 optional fields, no `$defs`; M5 killed |
| Q2 per-handle set; open seed; undo re-seed; `unverified`/`frozen` in results | PASS, test gap G3 | live: undo re-seeded `["VE"]` -> `[]`; open/list seed tests in infc; M6 survives (G3) |
| Q3 CAP-5 one close before the recomputing edit's gate fingerprint | PASS, test gap G1 | live undo list: one `close unverified`, under BoxD/VD; VD `fingerprint_before` is post-close; M1a killed; M1b survives (G1, probe shows real change) |
| Q4 close at every site; commits on pass and fail | PASS, test gap G2 | live: recomputing primitive, `verify_recompute`, `feature_set_parameters` deferred (reads geometry), preview; infc tests per site (verify_sketch, script_exec, document_recompute); M10 killed; M2 survives (G2) |
| Q5 refusal `RECOMPUTE_ERROR` / `unverified.close_failed` / `started: false`; op never runs | PASS | live VE/VF; M3 killed (5 tests) |
| Q6 failed deferred edit: no recompute, digest-equal rollback, incl. A4 fillet | PASS | live cycle: `rolled_back_verified`, before = after `f095924b…`; M4 killed by the digest test (A4 fillet test is in the same file and green) |
| Q7 one reads-geometry table; undeclared tool fails a test | PASS | `usecases/unverified.py` `READS_GEOMETRY` 26 entries; M8 and M9 killed by the pinned-table test; per-tool reasons in `build-14-7.md` and the table comments; decision 39 (one flag per tool) open for the user |
| Q8 one frozen detector; close skips frozen; frozen Touched not an error | PASS | `shim.is_frozen` (`getStatusString() == "Freezed"`); one shared predicate replaces both copies; M7a killed; M7b/M7c equivalent on 26.3 |
| Q9 no new status; schemas drift-clean; DW-9 not worse | PASS | `check_status_vocab OK`, `gen_schemas --check OK`; schema diff additive, no new inline `$defs` |
| Q10 host gates, full infc, sweeps | PASS | §2 |
| Q11 UAT | PASS | §6: U1-U4 PASS, screenshots inspected, both `verify_state` calls `satisfied`; Undo dropdown NOT RUN (script read of `UndoNames` used) |

## 6. UAT

Run `tests/uat/run/2026-12-10-s14-7a-uat-r1/` (`REPORT.md`, 12 PNG). Fresh UAT Runner subagent (sonnet, low). Its Write tool was refused, so the verifier wrote `REPORT.md` from its hand-back.

| Case | Verdict | Key evidence |
| --- | --- | --- |
| U1 CAP-5 | PASS | undo list `['buddy: part box BoxD', 'close unverified', 'buddy: part sphere SphC', 'buddy: part cylinder CylB', 'buddy: part box BoxA']`; `verify_state` BoxD `satisfied`; Undo dropdown NOT RUN (popup did not open) |
| U2 failing close | PASS | `RECOMPUTE_ERROR` `unverified.close_failed` `started: false`, BoxF absent, no pending transaction; `verify_recompute` same; `verify_state` BoxE `satisfied`; undo -> `unverified: []`, BoxF then OK |
| U3 failing deferred edit | PASS | `expression.cycle`, `rolled_back_verified`, before = after `8f5c51e6…`; expressions empty; observation O1 |
| U4 preview -> confirm | PASS | preview +27 mm3, apply OK, `unverified: []` |
| U5 TC-05 regression | PASS where run | 01, 04, 05, 15, 17 PASS; 09 partial; 02, 03, 06-08, 10-14, 16, 18 NOT RUN (fault injection, patched scripts, bridge snapshot folder, golden file) |

Screenshots read by the verifier: `01-U1-tree.png` (BoxA, CylB, SphC, BoxD; no error marks; four solids), `05-U2-refusal.png` (BoxE with red error overlay, BoxF absent), `06-U3-rollback.png` (CylB, SphC, no error; CylB icon has the touched overlay, see O1), `07-U4-preview-confirm.png` (BoxH, BoxI), `12-TC0517-after-removegeo.png` (Body intact, rounded edge, no error mark).

## 7. Defects

No product defect blocks the story. Findings:

| Id | Severity | Kind | Finding | Proof |
| --- | --- | --- | --- | --- |
| G1 | medium | test gap | The order "close before the gate fingerprint" (Q3) is not pinned: M1b (close moved after `confirm.gate_mutation`, `features.py:424-428`) passes all tests | §3 M1b; scratch probe red under M1b, green at head. Suggested test: deferred sphere, then a recomputing edit whose op raises; assert `fingerprint_before` = post-close digest and `rolled_back_verified` |
| G2 | low | test gap | "close commits on fail" (Q4) is not pinned: M2 (abort on fail) passes all tests | §3 M2. Needs a close whose recompute writes a property, so the failed close books an undo step |
| G3 | low | test gap | `document_undo` re-seed (Q2) is not pinned: M6 passes all tests | §3 M6. Needs a member that the undo's recompute rebuilds clean (live VE: `["VE"]` -> `[]`) |
| O1 | low | behaviour | A failed deferred edit aborts without a recompute, so an object the abort restored stays `Touched` but is not put in the set (`record_result` marks only committed deferred edits). The next recomputing bracket then rebuilds it inside its own bracket, which AD-5 wants the close to do. A `recompute: false` `script_exec` joins it to the set | UAT U3: probe `unverified: ["CylB"]` after the rollback reported `[]`; `06-U3-rollback.png` touched overlay on CylB |
| O2 | low | report text, 14.7b | A deferred edit's `changed` block shows the un-recomputed shape (live VC sphere `volume: 0, area: 0`) | §4 |
| O3 | info | doc mismatch, already in builder report | A failed close leaves no undo entry (lazy transaction booking on 26.3) | live VE refusal: undo list has no close entry after `set parameters on VE 1` |

M7b/M7c are equivalent mutants on 26.3, not gaps (§3 note). The builder's six doc mismatches (`build-14-7.md`) were not re-opened; O3 confirms mismatch 1 live.

## 8. Verdict

**PASS with findings.** Q1-Q11 met. All gates green at `ff23133d`: ruff, 5 script checks, external `2245 passed / 15 failed` (all known host-environment), infc `1631 OK (skipped=1)`, e2e 29/29, edge 14/14. Of the 10 falsifications the lead named, 8 turn tests red; 2 do not (close not committed on fail = M2, undo not re-seeding = M6). Of 13 mutants run: 8 killed, 3 survive as test gaps (M1b, M2, M6), 2 equivalent on 26.3 (M7b, M7c). Three test gaps (G1 medium, G2 and G3 low) and one low behaviour note (O1) go to the leader; none blocks the merge. Decision 39 (one reads-geometry flag per tool) is still open for the user.

Cleanup: verifier documents closed; container left running with FreeCAD started and no open documents; `/tmp/fcb-verify-147a` removed; nothing of the verifier's running.
