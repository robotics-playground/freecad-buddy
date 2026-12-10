# Story 14.4: verification

Verdict: **PASS at 92ad8048**, with one test-coverage defect (V-1, low) and one handed-over item (headless `bridge.busy` at the queue limit, decision 30).

- Branch `feat/gui-responsiveness-14-4`. Base 19beb019. First head cc947cda. Final head 92ad8048 (red-team fixes R3-1, R3-2, R3-3).
- Evidence: `tests/uat/run/2026-12-10-s14-4-verify/` (verifier), `tests/uat/run/2026-12-10-s14-4-uat-r1/` (UAT runner).
- Quality bar: `quality-bar-14-4.md` (Q1–Q11).

## Commands and counts

Host gates ran in `git archive` exports (scratch), never in the main tree. FreeCAD ran only in `fcb-desktop`.

| Gate | cc947cda | 92ad8048 |
| --- | --- | --- |
| `uv run ruff check .` | All checks passed | All checks passed |
| `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` | all OK, exit 0 | all OK, exit 0 |
| `uv run pytest tests/external -q` (export) | 2185 passed, 6 skipped, 15 failed | 2190 passed, 6 skipped, 15 failed |
| failed set | 13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper` (bash 3.2 `mapfile`, plan Appendix A) | same 15 |
| infc full, container, export copy at `/tmp/fcb-verify-144/repo` | Ran 1604, OK (skipped=1) | Ran 1604, OK (skipped=1) |
| `run_mcp_e2e.py` (H1 in container) | 29/29 | 29/29 |
| `run_mcp_edge_cases.py` | 14/14 | 14/14 |

Image: cc947cda image built by the builder; installed `Mod/FreeCADBuddy` and managed-venv hashes of 6 changed files equal `git show cc947cda:...`. For 92ad8048 I ran `uv run python scripts/build_addon.py --release` and `docker compose -f tests/close-loop/docker/compose.yaml up -d --build` (amd64); `hosts/headless/entry.py`, `hosts/headless/worker.py`, `usecases/operator_settings.py` in the image equal `git show 92ad8048:...`. Note: the build reads the main tree, so the image also carries the formatter-only edits of decision 26 (`contracts/fingerprint.py`, `gui_addon/bootstrap.py`, `usecases/sketches.py`). Same as every earlier 14.x image.

## Falsification (mutants)

Runner `tests/uat/run/2026-12-10-s14-4-verify/mutants.py` (external, copy of the export, one mutant at a time, restored after). Infc mutants: `infc_mutants.sh` in `/tmp/fcb-verify-144/mut` (container). Logs: `mutants-cc947cda.log`, `mutants-92ad8048.log`.

| # | Mutant | Result | Killing test |
| --- | --- | --- | --- |
| M1 | queue limit ignored (`acquire()` without timeout) | KILLED | `test_call_queue::test_Should_refuse_with_bridge_busy_When_a_call_waits_the_queue_limit` |
| M2 | refusal sends the call anyway | KILLED | same |
| M3 | refusal sets a suspect mark (`_is_marshal_timeout` true for any TIMEOUT) | KILLED | `test_Should_not_mark_the_document_suspect_When_a_mutating_call_is_refused_as_busy` |
| M4 | proxy read timeout claims `started: false` | KILLED | `test_rpc_client::test_Should_return_a_timeout_that_warns_against_a_blind_resend_When_the_read_times_out` |
| M5 | GUI read margin 0 (`gui_external/entry.py` `_READ_MARGIN_S = 0.0`) | **SURVIVED** | none (V-1) |
| M6 | headless read margin 5 (`headless/entry.py` `read_margin_s=5.0`) | **SURVIVED** | none (V-1) |
| M7 | `timeout_s` over cap clamped | KILLED | external `[601]` case; infc `test_Should_refuse_and_not_run_When_timeout_s_is_over_the_cap_or_not_positive` |
| M8 | default 30 instead of 120 | KILLED | external `[5.0-params2-125.0]`; infc `test_Should_give_the_marshal_a_120_second_budget_When_timeout_s_is_absent` |
| M9 | hello timeout mapped back to `WORKER_CRASHED` | KILLED | `test_rpc_client::test_Should_return_bridge_busy_without_sending_the_call_When_the_hello_gets_no_answer` |
| M10 | proxy logger `propagate=True` (D-5) | KILLED | `test_proxy_logging::test_Should_write_a_record_once_When_a_library_installs_a_root_handler` |
| M11 | headless `WorkerClient` `bridge.busy` pass-through removed (R3-1) | KILLED | `test_headless_two_process::test_Should_return_bridge_busy_unchanged_and_not_quarantine_When_the_worker_hello_times_out` |
| M12 | settings upper bound removed (R3-2) | KILLED | `test_operator_settings::test_Should_use_the_default_When_a_seconds_setting_is_too_large_for_a_lock_or_a_socket[1e12]` |
| M13 | worker `propagate=True` (R3-3) | KILLED | `test_proxy_logging::test_Should_write_a_worker_record_once_When_a_library_installs_a_root_handler` |

M1–M10 ran at both heads with the same result. M5 is caught only at UAT level: U3 measured 35.11 s for a 30 s read (margin 0 would give about 30 s). M6 has no test at any level.

## Q2 independent check (GUI proxy)

Script `tests/uat/run/2026-12-10-s14-4-verify/q2_busy_once.py`, default `QueueLimit` 60 s, no setting changed. Logs `q2_busy_once.log` (cc947cda image) and `q2_busy_once-92ad8048.log`. Both PASS. 92ad8048 run:

```
[t=  3.14s B box] feature_part_primitive took=60.06s status=TIMEOUT detail={"code": "bridge.busy", ... "data": {"started": false}}
[t=  1.14s A long] script_exec took=70.35s status=OK
objects after refusal: ['q2marker']
[t= 71.63s B resend] feature_part_primitive took=0.37s status=OK
objects after resend: ['q2box', 'q2marker']
[t= 72.14s marker] query_object status=OK   (Marker == 'long-script-done')
feature_part_primitive events: approval 05:07:07.698590, mutation(before) 05:07:07.698831, mutation(after, OK) 05:07:08.027048
```

The refused call wrote no audit line; the three `feature_part_primitive` lines all belong to the re-send. The box exists once. The long script's end-of-script marker was written. Two earlier attempts failed on my own script (wrong `query_object` parameter `name`; audit count did not allow the `approval` line), kept as `q2_busy_once-r1-*.log`, `-r2-*.log`. Product behaviour was the same in all three runs.

## AC map

| Q | Verdict | Evidence |
| --- | --- | --- |
| Q1 queue + `bridge.busy` | PASS (GUI proxy). Headless part handed to 14.5 (decision 30a) | M1, M2; Q2 run: refusal at 60.06 s, `started: false`; default limit 60 in `addon.log` settings line |
| Q2 no suspect mark, re-send once | PASS | M3, M11; Q2 run (object list, audit lines) |
| Q3 one budget, read timeout budget + 5 / budget | PASS with V-1 | `RpcMethod.run_budget_s` / `ToolSpec.run_budget_s`; `git grep 130` in `src/` timeouts: none; U3 35.11 s; M5/M6 survive at unit level |
| Q4 `timeout_s` 120 default, cap 600, refuse not clamp | PASS | M7, M8 (external + infc); infc `timeout_s` 300 completes; U4: 45 s script OK 45.11 s, 601 and 0 `INVALID_INPUT` in 0.08 / 0.06 s, 600 OK |
| Q5 read timeout does not claim `started: false` | PASS | M4; U3 text: "TIMEOUT: listener read timed out. The call may still be running in FreeCAD. Do not re-send a mutation until a query_* read shows the document state." (`query_tree_summary` is text-only, so `detail.data` is not visible on it; builder report point 6) |
| Q6 D-3 | PASS | U3: script-opened dialog, read TIMEOUT 35.11 s; follow-ups `TIMEOUT` `bridge.busy` `started: false` in 5.10 / 5.07 s; after Cancel `document_list` and `query_capabilities` OK. U2: menu-opened dialog, reads OK in 0.19 s / 0.06 s |
| Q7 D-5 | PASS | M10, M13; U5: `grep -c "the MCP proxy exits and frees port 8765"` = 1 |
| Q8 no new status, schemas | PASS | `check_status_vocab OK`, `gen_schemas --check OK` at both heads |
| Q9 settings precedence and log line | PASS | `test_operator_settings`, infc `test_operator_preference_seconds`; `addon.log`: `FREECAD_BUDDY_QUEUE_LIMIT_S='60.0' (preference), FREECAD_BUDDY_SCRIPT_EXEC_MAX_TIMEOUT='600.0' (preference)`; U1 page shows both rows |
| Q10 gates green, no retries/skips added | PASS | counts above; skipped count 6 external / 1 infc, as before |
| Q11 tree rules | PASS | no design doc, `CLAUDE.md` or formatter-dirty file in `git diff 19beb019 92ad8048`; no FreeCAD on the host; no `freecad-buddy-workdir/` in the repo root |

## UAT (runner: fresh subagent, sonnet, low; at cc947cda)

Report `tests/uat/run/2026-12-10-s14-4-uat-r1/REPORT.md`. I read the screenshots myself.

| Item | Grade | What I saw |
| --- | --- | --- |
| U1 Preferences page | PASS | `u1-prefs-buddy.png`: FreeCAD Buddy page, rows "Queue limit 60 s" and "script_exec maximum timeout 600 s", note "Restart FreeCAD to apply" |
| U2 TC-12-09 menu-opened | PASS | `u2-menu-dialog.png` dialog painted; reads OK in 0.19 s / 0.06 s; Cancel by token |
| U3 TC-12-09 script-opened (D-3) | PASS | `u3-script-dialog.png`: Preferences dialog painted on General, OK/Cancel visible. `u3-after.png`: main window, `tc1209m` tab, no dialog |
| U4 45 s script, `timeout_s` 601 / 0 / 600 | PASS | `u4.log` envelopes |
| U5 TC-10-12 (D-5) | PASS | `WORKER_CRASHED` in 6.6 s; port freed within 2 s; exit line count 1; restart pid 10472, 56 tools. `u5-after.png`: box-10-20-30 drawn whole, framed, isometric, no modal |

Not run: TC-10-12 pre-kill before-screenshot (not in the brief). Runner notes: one foreground pixel click was needed to expand the Preferences tree item; Report View shows "Cannot find icon: preferences-freecad_buddy" (cosmetic, pre-existing page icon). GUI UAT was not repeated at 92ad8048: that commit changes only the headless front, the headless worker log setup and the settings upper bound; the Q2 GUI run at 92ad8048 passed.

## Defects

| Id | Severity | Finding |
| --- | --- | --- |
| V-1 | low (test coverage) | The read margin wiring in the two `run()` functions has no test: `gui_external/entry.py` `_READ_MARGIN_S = 0.0` and `headless/entry.py` `read_margin_s=5.0` both pass every test (M5, M6). The builder listed this as accepted ("no spy on run() wiring"). M5 is caught by UAT timing only; M6 by nothing. Fix: a test that asserts the margin each host passes to `build_proxy_registry` (patch `build_proxy_registry` in each `run()`, or export the constant and assert 5.0 / 0.0). |
| V-2 | info | `INVALID_INPUT` for a refused `timeout_s` carries a full Python traceback in `detail.data.traceback` (U4). Existing dispatch behaviour for `ValidationError`, not new in this story. |
| — | handed over | Headless front never refuses at the queue limit (decision 30a, Story 14.5). Also RT-4, RT-6 (triage r3) to 14.5. |

Doc mismatches the builder reported (AD-27 quarantine wording, AD-4 default under a low cap, CLAUDE.md §16 settings list, skill `timeout_s` advice) stand; I edited no doc.

## End state

Container `fcb-desktop` running the 92ad8048 image. FreeCAD pid 168, healthz `freecad_pid: 168`. `document_list` empty. `list_windows` for pid 168: one window, "FreeCAD 26.3.0" (no dialog). No menu opened after the restart.
