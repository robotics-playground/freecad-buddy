# Story 14.5: verification

Verdict: **PASS at 4408d600** (product). Three test-coverage gaps (V-1 medium, V-2 and V-3 low) for a test-only round.

- Branch `feat/gui-responsiveness-14-5`. Base 59be8721. First verified head 74637454 (code e4eedd1e, 816c28c9, dbe98e70, 7911aa4c). Final head 4408d600 (R3-1, R3-2 from `triage-14-5-r3.md`).
- Quality bar: `quality-bar-14-5.md` (Q1–Q10). Evidence: `tests/uat/run/2026-12-10-s14-5-verify/`.
- Host gates ran in `git archive` exports in the scratchpad, never in the main tree. FreeCAD ran only in `fcb-desktop` (FreeCAD 26.3.0, `Revision: 20261203`).

## Commands and counts

| Gate | 74637454 | 4408d600 |
| --- | --- | --- |
| `uv run ruff check .` (export) | All checks passed! | All checks passed! |
| `check_imports`, `check_status_vocab`, `gen_schemas --check`, `check_provenance`, `check_skill_shape` | all OK, exit 0 | all OK, exit 0 |
| `uv run pytest tests/external -q` (export, `uv sync --frozen --extra dev`) | 15 failed, 2218 passed, 6 skipped | 15 failed, 2220 passed, 6 skipped |
| failed set | 13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper` (bash 3.2 `mapfile`, plan Appendix A) | same 15 |
| infc full, container, head export copied to `/tmp/fcb-verify-145/repo` | `Ran 1604 tests in 173.498s` `OK (skipped=1)` | not re-run: 4408d600 changes only `adapters/call_progress.py` and `adapters/mcp_server.py` (host side, not loaded by infc) |
| `run_mcp_e2e.py` (H1 in container) | 29/29 checks passed | 29/29 checks passed |
| `run_mcp_edge_cases.py` | 14/14 edge checks passed | 14/14 edge checks passed |

infc command: `docker exec -u cua fcb-desktop sh -c 'mkdir -p /tmp/fcb-verify-145/infc && cd /tmp/fcb-verify-145/infc && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=/tmp/fcb-verify-145/infc/home FREECAD_BUDDY_WORKDIR=/tmp/fcb-verify-145/infc/workdir /opt/freecad/AppRun freecadcmd -u /tmp/fcb-verify-145/infc/user.cfg -s /tmp/fcb-verify-145/infc/system.cfg /tmp/fcb-verify-145/repo/tests/run_tests.py'`.

Image: at 74637454 the builder's image was in place; `call_progress.py` md5 `abe5dbe1…` in `Mod/FreeCADBuddy`, the managed venv and `git show 74637454:` are equal. For 4408d600 I ran `uv run python scripts/build_addon.py --release` and `DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose -f tests/close-loop/docker/compose.yaml up -d --build`, then `fcb-freecad start`. `call_progress.py` md5 `06f33310…` and `mcp_server.py` md5 `5f22783a…` in `Mod/FreeCADBuddy` and the managed venv equal `git show 4408d600:`. The build reads the main tree, so the image also carries the decision-26 formatter edits, same as every 14.x image. Sweeps at 4408d600 ran after the rebuild.

## Falsification (mutants)

Runners: `mutants.py` (74637454) and `mutants2.py` (4408d600), in the evidence folder. One mutant at a time in the export, six test files (`test_call_progress`, `test_call_queue`, `test_run_read_margin`, `test_mcp_cache_proxy`, `test_headless_two_process`, `test_mcp_surface`), file restored after each. Unmutated: 196 passed (74637454), 198 passed (4408d600).

| # | Mutant | 74637454 | 4408d600 | Killing test (`test_call_progress` unless named) |
| --- | --- | --- | --- | --- |
| R1 | post-envelope cancel swallow removed (`except anyio.get_cancelled_exc_class(): if envelope is None: raise`) | n/a | **SURVIVED** | none (V-1) |
| R1b | swallow always re-raises | n/a | **SURVIVED** | none (V-1) |
| R2 | not-sent audit close dropped (`mcp_server.py` `except` branch) | n/a | KILLED | `test_Should_keep_the_audit_pair_of_a_sent_call_When_the_cancel_lands_at_any_loop_turn` |
| M1 | `progress_target` returns a target without a token | KILLED | KILLED | `test_Should_return_no_target_When_the_request_carries_no_progress_token[None]` |
| M1b | `dispatch_with_progress` ticks to a dummy target when given none | SURVIVED | SURVIVED | none; equivalent (no session to send to; the send raises and is logged) (V-3) |
| M2 | `PROGRESS_INTERVAL_S = 6.0` | KILLED | KILLED | `test_Should_tick_every_five_seconds_When_the_interval_is_not_overridden` |
| M2b | ticker uses a hard 6 s, not the constant | KILLED | KILLED | `test_Should_send_running_ticks_with_rising_elapsed_When_a_call_runs_with_a_token` |
| M3 | shielded sleep in `_tick` (ticker not stopped) | KILLED (suite hung > 600 s) | not run (hangs) | hang, not a red test; see M3b |
| M3b | ticker detached from the task group (keeps ticking after return) | not run | KILLED | `test_Should_stop_ticking_When_the_call_completes` |
| M4 | progress send failure re-raised | KILLED | KILLED | `test_Should_complete_the_call_When_a_progress_send_fails` |
| M5a | cancel flag never set | KILLED | KILLED | `test_Should_never_send_a_queued_call_to_FreeCAD_When_the_client_cancels_it` |
| M5b | queue ignores cancel while waiting and at the turn | KILLED | KILLED | `test_Should_not_send_When_the_cancel_lands_while_the_waiter_holds_the_turn` |
| M5c | queue ignores cancel at the turn only (post-acquire check removed) | **SURVIVED** | **SURVIVED** | none (V-2) |
| M6 | `surface_cancel` no-op | KILLED | KILLED | `test_Should_keep_the_session_alive_When_a_client_cancels_a_call[running-_serve_headless]` (real SDK `CancelledNotification`) |
| M6b | `surface_cancel` call removed, GUI proxy | KILLED | KILLED | same test `[running-_serve_gui]` |
| M6c | `surface_cancel` call removed, headless | KILLED | KILLED | same test `[running-_serve_headless]` |
| M7 | `after_send` not called (suspect mark after the queue frees) | KILLED | KILLED | `test_Should_refuse_the_queued_mutation_as_suspect_When_the_call_before_it_timed_out` |
| M7b | `before_send` skipped at the turn | KILLED | KILLED | `test_Should_answer_without_sending_When_the_before_send_check_refuses` |
| M8 | hung hint after 2 | KILLED | KILLED | `test_Should_name_a_hung_FreeCAD_When_three_handshake_refusals_come_in_a_row` |
| M8b | hung hint after 4 | KILLED | KILLED | same |
| M8c | hung counter never resets | KILLED | KILLED | same |
| M9a | GUI margin 0 (`read_margin_s=0.0` in `gui_external/entry.py`) | KILLED | KILLED | `test_run_read_margin::test_Should_pass_a_five_second_margin_When_the_gui_proxy_runs` |
| M9b | headless margin 5 | KILLED | KILLED | `test_run_read_margin::test_Should_pass_no_margin_When_the_headless_front_runs` |
| M10a | relay passes no progress callback | KILLED | KILLED | `test_mcp_cache_proxy::test_Should_relay_upstream_progress_with_the_client_token_When_the_client_sent_a_token` |
| M10b | relay sends under a wrong token | KILLED | KILLED | same |
| M10c | relay relays without a client token | KILLED | KILLED | `test_mcp_cache_proxy::test_Should_send_no_token_upstream_When_the_client_sent_none` |
| M10d | relay drops `related_request_id` | KILLED | KILLED | `test_mcp_cache_proxy::test_Should_return_the_result_When_relaying_a_progress_notification_fails` |

Every mutant the lead named dies, except the R3-1 swallow (R1). The committed sweep tests at 4408d600, run against the 74637454 code: `test_Should_keep_the_audit_pair_of_a_sent_call_When_the_cancel_lands_at_any_loop_turn` FAILED, the GUI sweep passed (`1 failed, 1 passed`).

Probe for R1 (`probe_r1.py`, scratch, the committed sweep parametrized with `document_object_delete` `{"doc": "A", "objects": ["Box"]}`), headless, cancel at loop turns 0–29:

| Code | `script_exec` | `document_object_delete` |
| --- | --- | --- |
| 4408d600 | 0 bad turns | 0 bad turns |
| 4408d600 + R1 | turns 8, 9, 10: audit `after` verdict `null` for a call that ran OK | turns 8, 9, 10: sent 1, audit lines 0 (the R3-1 bug) |

## Live E2E (Q1, Q4, Q5): raw MCP clients

Script `live_queue.py` (mcp 1.28.1 client). `FREECAD_BUDDY_QUEUE_LIMIT_S=8` for the run; for the GUI it was set on `fcb-freecad start` and `addon.log` showed `QUEUE_LIMIT_S='8' (env)`; restored after (FreeCAD restarted without it, `QUEUE_LIMIT_S='60.0' (preference)`). Headless: `docker exec -i ... fcb-py -m freecad_buddy.hosts.main serve --mode inline --transport stdio` with a private audit log. GUI: `http://127.0.0.1:18765/mcp`.

Same result on both fronts and both heads (`live-headless.txt`, `live-gui.txt`, `live2-*.txt`). GUI at 4408d600:

```
   1.2s A start script_exec sleep 24 s (token)
   2.7s B start document_list (token) while A runs
   2.7s C start document_list (no token) while A runs
   6.3s tick A: progress=5.0 message='running, 5 s elapsed'
   7.7s tick B: progress=5.0 message='queued, 5 s elapsed'
  10.7s B done: {"status": "TIMEOUT", "code": "bridge.busy", "started": false, "message": "the bridge is busy: this call waited 8 s behind an earlier call and was not sent. ..."}
  10.7s C done: {"status": "TIMEOUT", "code": "bridge.busy", "started": false, ...}
  11.3s tick A: ... 'running, 10 s elapsed'   16.3s 'running, 15 s elapsed'   21.3s 'running, 20 s elapsed'
  25.3s A done: {"status": "OK", ...}
  26.8s B start script_exec canary (request id 7) while A runs
  28.8s B cancel (notifications/cancelled requestId=7)
  28.9s B raised: McpError: Request cancelled
  37.5s A done: {"status": "OK", ...}
  40.6s canary exists check: ... "value_repr": "False"
  40.6s session alive: tools/list returned 56 tools
```

- C (no token) got no tick on either front.
- Cancelled queued call B never ran: canary file absent (`os.path.exists` → `False`), no canary record in the GUI audit log (only the sent calls have pairs). Headless audit has a `before`/`after` pair for B with `verify_verdict: "TIMEOUT"` (the local `bridge.busy` "cancelled while it waited ... It was not sent" refusal).
- Session alive after the cancel on both fronts.
- `document_close` at the end; no open document left.

## CAP-2 (Q2): real Claude Code client

`claude` 2.1.318. Driver `run_claude.py`: `CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT=30000 claude -p '<prompt>' --mcp-config <scratchpad>/cap2/mcp-<x>.json --strict-mcp-config --allowedTools mcp__<server> --output-format stream-json --verbose --model sonnet`. Prompt: `document_create` (label CapTwoVerify), `script_exec` with `import time\ntime.sleep(40)` and `timeout_s` 120, `document_close`, no retry. Configs (copies in the evidence folder, scratchpad path redacted) hold no key, token or secret. The relays were started by my `claude -p` (stdio children) from pristine copies of the relay at each commit, run by the export venv: `uv run --no-sync --project <export> python <copy>/mcp_cache_proxy.py --server freecad-buddy-docker --cache-dir <scratchpad>/cap2/cache-<x>`. They ended with each `claude -p`.

| Head | Route | `CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT` | `script_exec` USE → RES (UTC) | Result |
| --- | --- | --- | --- | --- |
| 74637454 | fixed relay (74637454) | 30000 | 06:20:56.402 → 06:21:36.541 (40.1 s) | `status: OK` |
| 74637454 | old relay (59be8721), control | 30000 | 06:21:49.250 → 06:22:19.288 (30.0 s) | aborted: `sent no response or progress for 30s` |
| 74637454 | direct `http://127.0.0.1:18765/mcp` | 30000 | 06:22:46.645 → 06:23:26.797 (40.2 s) | `status: OK` |
| 4408d600 | fixed relay | 30000 | 06:32:23.484 → 06:33:03.669 (40.2 s) | `status: OK` |
| 4408d600 | old relay, control | 30000 | 06:33:12.347 → 06:33:42.409 (30.1 s) | aborted, same text |
| 4408d600 | direct proxy URL | 30000 | 06:34:00.967 → 06:34:41.060 (40.1 s) | `status: OK` |

Transcripts: `trial-*.txt` (74637454), `trial2-*.txt` (4408d600). After the old-relay abort the next `document_close` waited about 9 s: the aborted call still held the queue, as designed.

Old-relay abort text (both runs): `MCP server "fcbvold" tool "script_exec" sent no response or progress for 30s; aborting. If this server is configured in your MCP settings, set a per-server "timeout" (ms) to allow longer silent runs for just this server; otherwise set CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT (ms) globally (0 disables).`

Not re-checked: the default run without `CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT` (builder: no abort with or without progress on 2.1.318).

## AC map

| Q | Result at 4408d600 | Evidence |
| --- | --- | --- |
| Q1 progress every 5 s, token only, stops at completion and cancel | PASS | Live, both fronts: `running, 5/10/15/20 s elapsed`, `queued, 5 s elapsed`; no tick for the no-token call. M1, M2, M2b, M3b, M4 killed. M1b equivalent (V-3). |
| Q2 CAP-2 real Claude Code | PASS | CAP-2 table: fixed relay and direct URL OK at about 40 s; old relay aborted at 30.0–30.1 s. Re-run at 4408d600 because `call_progress.py` is on the GUI path. |
| Q3 relay forwards token and progress | PASS | M10a–M10d killed; CAP-2 fixed relay OK. Accepted: relay sends no upstream cancel (L-relay-cancel). |
| Q4 headless async, `bridge.busy` `started: false`, ticks | PASS | Live headless and GUI: second call refused at 8 s with `code: bridge.busy`, `started: false`. Sweeps 29/29, 14/14. R3-1 behaviour correct (probe), but not pinned by a committed test (V-1). |
| Q5 cancelled queued call never reaches FreeCAD | PASS | Live, both fronts: canary file absent, no canary pair in the GUI audit, session alive. M5a, M5b killed. M5c survived (V-2). |
| Q6 elapsed seconds; hung hint after 3 refusals | PASS | Live elapsed grows 5→20 s. M8, M8b, M8c killed. Hung hint checked by unit test only (no live hung FreeCAD). |
| Q7 margin GUI 5.0 / headless 0.0 | PASS | M9a, M9b killed (14.4 V-1 closed). |
| Q8 no new status; schema clean; send failure never fails the call | PASS | `check_status_vocab`, `gen_schemas --check` OK; M4 killed; M6/M6b/M6c killed by real-SDK cancel tests (no double answer, session alive). |
| Q9 gates green, no retries/skips added | PASS | External 15 known failures only; infc 1604 OK (74637454); no `skip`/`xfail`/`retry`/`flaky` in the test diff 59be8721..4408d600. |
| Q10 no host FreeCAD, no secret, formatter files untouched, design docs not edited | PASS | Q10 checks below. |

## Defects

| Id | Severity | Finding | Test that would kill the survivor |
| --- | --- | --- | --- |
| V-1 | medium (test coverage, false pass) | Mutants R1/R1b (remove or always re-raise the post-envelope swallow in `call_progress.py`) survive: the committed headless sweep uses only `script_exec` and counts audit lines, and the new not-sent branch in `mcp_server.py` writes an `after` with verdict `null`, so the count stays 2. With R1, `document_object_delete` cancelled at loop turns 8–10 gets 0 audit lines (R3-1 again). Product code at 4408d600 is correct (probe: 0 bad turns). | Parametrize `test_Should_keep_the_audit_pair_of_a_sent_call_When_the_cancel_lands_at_any_loop_turn` with `document_object_delete` `{"doc": "A", "objects": ["Box"]}`, and assert that when `sent == 1` the `after` record has `verify_verdict` equal to the answer status (`OK`), never `null`. |
| V-2 | low (test coverage) | M5c survives: `test_Should_not_send_When_the_cancel_lands_while_the_waiter_holds_the_turn` sets the cancel flag before `queue.run`, so `_wait_for_turn` returns False and the post-acquire check in `CallQueue.run` (`if progress.cancelled.is_set(): return _bridge_busy_cancelled()`) never runs. The test name claims that path. | Monkeypatch `CallQueue._wait_for_turn` to acquire the lock, set `progress.cancelled`, and return True; assert `sent == []` and the "cancelled" `bridge.busy` message. |
| V-3 | low (test coverage) | M1b survives: `test_Should_send_nothing_When_the_request_has_no_progress_token` passes `target=None` and asserts only `status == OK`; it observes no session. The mutant is equivalent today (no session to send to), so this is a weak test, not a hole. Token-less behaviour at the server is pinned by M1's killers and the live no-token call. | Over `create_connected_server_and_client_session(build_proxy_server(...))`, call a gated tool without `progress_callback` and with a client `message_handler`; assert no `notifications/progress` arrives. |
| V-4 | info | M3 (shielded ticker sleep) makes the suite hang, not fail; `test_Should_stop_ticking_When_the_call_completes` uses `anyio.fail_after(3)`, which a shielded scope blocks. M3b (detached ticker) dies cleanly. | none needed |

Known and accepted (ledger): L-relay-cancel, L-relay-block, L-hung-window, L-thread-cap. Upstream: `RequestResponder.cancel` does not check `_completed` (triage R3 note); GUI sweep allows at most 1 dead turn of 30.

Smell check of the 4408d600 diff: no new smell. `before_first` audit close in `mcp_server.py` and the swallow in `call_progress.py` each have one caller; comment `# No answer came back, so the call was never sent` matches the code path (envelope `None` only when the cancel lands before the worker thread returns).

## Q10 checks

- No host FreeCAD process (`pgrep -fl -i freecad` on the host: none). All FreeCAD runs in `fcb-desktop`.
- Secret scan of `tests/uat/run/2026-12-10-s14-5-capture/` and `-verify/` (`sk-ant|api[_-]?key|bearer|authorization|password|secret`): no hit.
- `git diff --name-only 59be8721 4408d600`: no `planning-artifacts` path, none of the decision-26 formatter files; `git status` shows the same formatter-only set as at the start.

## Verdict

**PASS at 4408d600 for the product.** All ten quality-bar lines hold, live and in tests, on both fronts. CAP-2 holds with a real Claude Code client at both heads; the pre-change relay aborts at 30 s.

**Test gaps for one test-only round:** V-1 (medium, false pass of the R3-1 sweep), V-2 (low), V-3 (low). No product defect open.

State left: container `fcb-desktop` up on the 4408d600 image, FreeCAD pid 1153 started with default settings (`QUEUE_LIMIT_S='60.0' (preference)`), 0 open documents. No relay, `claude` or pytest process of mine running. Container scratch `/tmp/fcb-verify-145` removed. Main tree: only this report and `tests/uat/run/2026-12-10-s14-5-verify/` added; nothing committed.
