# Verify 14.1: binary BRep rollback snapshot

Verifier: verifier-14-1 (claude-opus-5-5). Date 2026-12-10 +07.
Branch `feat/gui-responsiveness-14-1`, head `22030256`, base `3e2142b0`. Product code: `bc460d1b`, `3636df51`, `a77a28d2`, `5629ec40`.
Image `fcb-desktop:local` `sha256:a27ce220…`. Installed `Mod/FreeCADBuddy/freecad_buddy` = `git archive 22030256 src/freecad_buddy`, except 3 formatter-only files (decision 26), AST-equal: `contracts/fingerprint.py`, `hosts/gui_addon/bootstrap.py`, `usecases/sketches.py`.
Evidence: `tests/uat/run/2026-12-10-s14-1-verify/` (verifier), `tests/uat/run/2026-12-10-s14-1-uat-r1/` (UAT). Neither is committed.

## Verdict

**PASS.** Q1–Q10 met. No product defect. CAP-1 (-50% `sketch_create`) is not met by 14.1 alone (-31% same session); that is expected, 14.2 owns the rest.

## Gates

| Gate | Where / SHA | Result |
|---|---|---|
| `uv run ruff check .` | main tree | `All checks passed!` |
| `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape` | main tree | exit 0 each |
| `gen_schemas.py --check` | main tree | `gen_schemas --check OK` |
| `pytest tests/external -q` | main tree | 18 failed, 2139 passed, 4 skipped. 17 = Appendix A class (13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper`, `test_parameters_contract`, `test_uat_runner_container`). 1 extra: `test_gate_g2_exit::test_leg_b_is_current_for_the_committed_g2_scores` → `run_mutation (stale: source hash mismatch)`. Cause: the hash covers `contracts/fingerprint.py` (`benchmarks/runner.py:137-141`), which has formatter-only edits in the working tree (decision 26). At the commit (export `git archive 22030256`) `test_gate_g2_exit.py` = 71 passed. Not a commit defect. |
| Full infc, container | export of `22030256`, `/repo/tests/uat/run/2026-12-10-s14-1-verify/export/tests/run_tests.py` with private `-u/-s`, `FREECAD_USER_HOME`, `FREECAD_BUDDY_WORKDIR` | `Ran 1566 tests in 165.742s`, `OK (skipped=1)`. Log `infc-full.log`. |
| `run_mcp_e2e.py` (host uv → container H1) | image a27ce220 | `29/29 checks passed` (`sweep-e2e.log`) |
| `run_mcp_edge_cases.py` | image a27ce220 | `14/14 edge checks passed` (`sweep-edge.log`) |

## Falsification (mutants in an export, never in the main tree)

Each mutant = `src/` of `git archive 22030256` with one edit (`mutants.diff`). Run: infc `test_mutation_protocol` + `test_preview` in the container (135 tests, `mutrun.py`), and `tests/external/test_snapshot_save_settings.py` on the host with `PYTHONPATH=<mutant>/src` (import path checked per run).

| Mutant | Edit | infc dead | external dead | Killed |
|---|---|---|---|---|
| none (export) | — | 0/135 | 0/7 | control green |
| m1 helper no-op | `snapshot_save_settings` yields before setting anything | 3 (spy binary/level test, raising `saveCopy` test, `PreviewCopySettingsTest`) | 3 | yes |
| m2 one key not restored | `CompressionLevel` undo not registered | 5 (commit restore, keys removed, raising, forced rollback, preview) | 5 | yes |
| m3 `SaveThumbnail` not restored | thumbnail undo not registered | 1 (`PreviewCopySettingsTest`) | 5 | yes |
| m4 preview not wrapped | `preview.py` `live.saveCopy(path)` bare | 1 (`PreviewCopySettingsTest`) | 0 (n/a) | yes |
| m5 no-op restore | `_restore_from_snapshot` returns the old document | 6 (4 `RollbackProofTest` + 2 Q5 binary-snapshot rollback tests) | 0 (n/a) | yes |

Logs: `infc-mut-*.log`, `ext-mut.log`.

## AC map

| Q | Verdict | Evidence |
|---|---|---|
| Q1 baseline before src change | PASS | `baseline.json` commit `3e2142b0`, image `5e60aeba`, file mtime 05:09 < `bc460d1b` 05:41. My same-session re-run on `3e2142b0` src gives the same scale (table below). |
| Q2 snapshot runs binary + low level | PASS | infc spy test; m1 dies. Independent: the real `_bracket` snapshot kept by a `_delete_snapshot` hook (`q4_capture.py`) holds `pre_box.Shape.bin`, no `.brp`, deflate matches zlib level 1 (`q4/inspect.log`). |
| Q3 operator values restored | PASS | External 7 pass; m2, m3 die. Headless: operator `CompressionLevel=9` still listed after mutation + save; absent keys stay absent. GUI: Document group `([], [])` after 9 timed `saveCopy` calls, a timed-out probe, the forced rollback, and every UAT mutation and preview. |
| Q4 `document_save` keeps operator settings | PASS | Host `zipfile` read, no FreeCAD (`q4_inspect.py`). Operator level 9: saved members `.brp`, deflate = level 9. Operator default: `.brp`, level 7. Snapshot of the same run: `.bin`, level 1. GUI `document_save` (`gui/gui_saved.FCStd`): 6 `.brp` members, level 7, `thumbnails/Thumbnail.png` present. |
| Q5 forced rollback via binary snapshot | PASS | infc 2 tests; m5 kills them. GUI probe: Body+Pad 20×30×10, one-shot proof-mismatch plant, `feature_fillet` r=400 → `RECOMPUTE_ERROR`, `rolled_back: true`, `rollback_proven: "rolled_back_via_snapshot"`. After: Pad volume 6000.0, valid, Tip Pad, no `BadFillet`, snapshot dir gone, plant reverted. `gui/rollback-before.png` and `gui/rollback-after.png` read: same grey 20×30×10 box, no fillet, no error marker. `verify_state` (window exists, tree item `Body`) `satisfied`. |
| Q6 tuned constant documented | PASS | `shim.py` `SNAPSHOT_COMPRESSION_LEVEL = 1` comment: mechanism (binary payload compact, deflate costs CPU) + per-level samples n=3 + stock 11.7 s. |
| Q7 timing | PASS (reported) | Table below. |
| Q8 host gates + full infc green | PASS | 1566 OK (1558 + 8 new). External: Appendix A class + 1 working-tree artifact. |
| Q9 UAT | PASS | 11/11 below; GUI probes above. |
| Q10 FreeCAD never on host; original never opened; copy never committed | PASS | Every FreeCAD run via `docker exec … fcb-desktop`. Only the copy path was opened. `copy.FCStd` ignored by `tests/uat/run/2026-12-09-s14-1-baseline/.gitignore:1`, not in any commit; GUI copy closed without save, mtime still 04:58:56. |

## Timing (Q7)

Headless `freecadcmd` in `fcb-desktop` (26.3, amd64 under Rosetta), `copy.FCStd` (123 objects), `scripts/automation/time_snapshot_phase.py` of `22030256`, `FCB_TIMING_PHASES=sketch_create`, n=5 warm + 1 cold excluded. Base and head ran back to back in one session (`timing/base.json`, `timing/head.json`).

| Phase | Builder baseline (3e2142b0) | Verifier base (3e2142b0, same session) | Verifier head (22030256) | Ratio same session | Ratio vs builder baseline |
|---|---|---|---|---|---|
| snapshot `saveCopy` mean / median | 11.72 / 11.57 s | 10.82 / 10.74 s (10.68–11.04) | 2.09 / 1.98 s (1.95–2.46) | 5.2× | 5.6× |
| `sketch_create` mean / median | 29.42 / 28.86 s | 25.77 / 25.74 s (25.56–26.12) | 17.83 / 17.72 s (17.35–18.44) | 1.45× (-31%) | 1.65× (-39%) |
| cold first call (tool / snapshot) | 48.1 / 11.7 s | 41.6 / 10.8 s | 34.1 / 2.2 s | — | — |

GUI (live bridge, same copy, `script_exec` timer, n=3 each, `gui/savecopy.jsonl`):

| GUI `saveCopy` variant | Samples (s) | Mean | Bytes |
|---|---|---|---|
| 14.1 snapshot settings (binary, level 1, thumbnail off) | 2.56, 2.34, 2.27 | 2.39 s | 43,759,510 |
| same, thumbnail on | 2.42, 2.29, 2.42 | 2.38 s | 43,774,149 |
| operator settings (ASCII, level 7, thumbnail on) | 12.23, 12.25, 11.96 | 12.15 s | 52,764,015 |

GUI `sketch_create` on the copy (one typed mutation, wall time incl. MCP round trip, n=1): 20.3 s, `OK`, `post_verify.passed` true. The thumbnail costs ~0 s on this software-GL container; a GPU host was not measured. The research reference 4.7 s → 1.9 s (native 26.3) is reference only.

## UAT (run `2026-12-10-s14-1-uat-r1`, fresh runner, sonnet/low)

FreeCAD pid 13628 with `FREECAD_BUDDY_AUTO_APPROVE=0`, then pid 14400 default posture. Watchdog exit 0. Brief: `RULES.md`, `RUN-CONTEXT.md`; report `phase-P1.md`.

| Scenario | Verdict | Note |
|---|---|---|
| TC-05-01 | PASS | OK bracket, volume 12000 |
| TC-05-02 | PASS | spy: one `FCB_TMP_snap_*` dir, `['tc0502.FCStd']`, gone after commit |
| TC-05-05 | PASS | `rolled_back_verified`, digest equal, before/after images equal |
| TC-05-06 | PASS (conditional, not exercised) | both reproducers `rolled_back_verified` (same as the 3b run) |
| TC-05-07 | PASS | snapshot-restore path reached; unproven, snapshot kept, no restoration claim |
| TC-05-10 | PASS | commit failure aborts, snapshot deleted |
| TC-05-11 | PASS | snapshot kept, unproven text |
| TC-05-12 | PASS | setup failure mutates nothing |
| TC-08-01 | PASS | diff 0 → 12000 mm³, render on |
| TC-08-02 | PASS | live doc unchanged, no TempDoc left, also after a failing preview |
| TC-08-03 | PASS | `preview_id` authorizes the apply, digests match |

11/11. Watch items: Document group `([], [])` after every mutation and preview; no `BinTools` line in `addon.log`, `/tmp/freecad.log`. I read `tc-05-05-after.png` (tall prism, no fillet), `tc-05-07-after.png` (swapped sphere, as the test allows), `tc-08-02-after.png` (30 mm pad, not lengthened): they agree with the runner.

## Findings

| Id | Severity | Finding |
|---|---|---|
| V1 | low, process | `test_gate_g2_exit` leg-b fails in the main tree only, because of the formatter-only `contracts/fingerprint.py` (decision 26). Clears when those files are reverted. |
| V2 | low, pre-existing | Message text prints a literal `None`: `transaction.py:541` `f"Mutation rolled back ({block['rollback_proven']}): "` (TC-05-10) and `:545` `…could not be proven: {block['snapshot_path']}.` (TC-05-12). Since `a66eb3db` (2026-07-31); not 14.1. |
| V3 | low, pre-existing test hygiene | The host `pytest tests/external` run left an untracked `freecad-buddy-workdir/tmp/FCB_TMP_session_80288_*/FCB_TMP_shot_*.png` in the repo root (created 06:07:11, during my gate run). Not removed: it is outside my folders. Safe to delete. |
| V4 | info | `BinTools_ShapeSet::Read: File was not written with this version of the topology`: 119 lines in the headless full infc log (as builder). 0 in the GUI Report View after a real binary snapshot restore of a Pad (only the expected `BadFillet: BRep_API: command not done`). |
| V5 | low, test gap | No infc test of the mutation path pins `SaveThumbnail` restore; m3 dies only by `PreviewCopySettingsTest` and the 5 external fake-store tests. Covered enough. |
| V6 | info | CAP-1 -50% not met by 14.1 alone: -31% same session, -39% vs the builder baseline. The rest is fingerprint + recompute (14.2). |

## End state

FreeCAD pid 14400 (default posture), healthz OK, 0 open documents, no dialog. Container temp dirs `/tmp/fcbv-*` removed. Export and mutant trees removed; logs, `mutants.diff`, scripts and JSON kept in the verify folder (its `.gitignore` excludes `*.FCStd`). Nothing staged or committed.
