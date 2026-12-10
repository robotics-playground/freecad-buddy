# Build 14.4: queue limit, `bridge.busy` refusals and per-call run budgets

Branch `feat/gui-responsiveness-14-4` from 19beb019. Spec `spec-14-4-queue-limit-busy-budgets.md`. Quality bar `quality-bar-14-4.md`.

## Result

| Q | Status | Evidence |
| --- | --- | --- |
| Q1 queue + `bridge.busy` | PASS | `tests/external/test_call_queue.py`; UAT `busy.log`: second call refused after 5.07 s with `{"code":"bridge.busy","data":{"started":false}}` (container started with `FREECAD_BUDDY_QUEUE_LIMIT_S=5`) |
| Q2 no suspect mark, re-send applies once | PASS | `test_call_queue.py` (fake client saw no frame; re-send gives `["A","B"]`; mutating `script_exec` refused as busy through `build_server`, re-send dispatched, not "document-suspect"); UAT `busy.log` re-send OK |
| Q3 one budget function, read timeout | PASS | `RpcMethod.run_budget_s` / `ToolSpec.run_budget_s`; read timeout 35 s / 30 s (typed), 305 / 300 s (`timeout_s` 300) GUI / headless in `test_call_queue.py`; `_DEFAULT_READ_TIMEOUT_S` removed |
| Q4 `script_exec` `timeout_s` | PASS | external + infc (`test_script_exec_budget.py`: marshal gets 300 s, default 120 s, 601/0/-1 `INVALID_INPUT`, none run); UAT `long_script.log`: 45 s script `OK` in 45.07 s; 601 and 0 `INVALID_INPUT` in 0.03 s |
| Q5 read timeout is not `started:false` | PASS | `test_rpc_client.py`; UAT envelope: `data {"marshal_timeout": false, "maybe_still_running": true}`, message "Do not re-send a mutation until a query_* read shows the document state" |
| Q6 D-3 | PASS | see below; UAT `modal_open.log`: read returned `TIMEOUT` at 35.04 s |
| Q7 D-5 | PASS | `test_proxy_logging.py`; UAT: baseline old image `grep -c` = 2, new image = 1 (`baseline-proxy-exit-lines.txt`, `tc-10-12-proxy-log.txt`) |
| Q8 no new status, schemas | PASS | `gen_schemas.py --check`, `check_status_vocab.py` OK |
| Q9 settings | PASS | `test_operator_settings.py`; infc `test_operator_preference_seconds.py` (stored `SetFloat` read back); `addon.log` line carries `FREECAD_BUDDY_QUEUE_LIMIT_S='5' (env)` and `..._MAX_TIMEOUT='600.0' (preference)` (`settings-line.txt`); Preferences page shows "Queue limit 60 s", "script_exec maximum timeout 600 s" (`prefs-page3.png`, read) |
| Q10 gates | PASS | external in `git archive` export: 2183 passed, 6 skipped, 15 failed (13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper`: macOS bash 3.2, plan Appendix A); infc in container: Ran 1604 tests, OK (skipped=1) (`tests/uat/run/2026-12-10-s14-4-uat/infc-full-final.log`); 1599 baseline + 5 new |
| Q11 tree rules | PASS | no formatter-dirty file edited or staged; no design doc edited; `bootstrap.py` untouched |

## D-3 root cause (verified)

Controlled A/B on FreeCAD 26.3 in `fcb-desktop`, one variable: how the Preferences dialog is opened. Probe `tests/uat/run/2026-12-10-s14-4-d3/raw_hello.py` sends `rpc_hello` to the listener (pure Python accept thread).

| Dialog opened by | Raw hello | MCP `document_list` |
| --- | --- | --- |
| Python: `script_exec` -> `QTimer.singleShot` -> `FreeCADGui.runCommand('Std_DlgPreferences')` | no answer in 20 s | not served (130 s before this story) |
| Real click Edit > Preferences (cua-driver, element token) | answered at 0.0 s | 0.27 s / 0.13 s (UAT re-run on new image, `tc-12-09-read.log`) |

Cause: the Python frame that called `runCommand` holds the GIL through the whole nested modal `exec()`. Every other Python thread (listener accept and serving threads, so the marshal wait and its 30 s budget) is starved until the dialog closes. The dialog paints (`a-scripted-dialog.png`, `modal-dialog-open.png`), so the main thread runs Qt events. The pump is not at fault and cannot fix it. A human who opens the dialog by menu is served normally (TC-12-09 as a human does it).

Fix = AD-27 as written: the proxy (outside FreeCAD) enforces the budget. A read now returns `TIMEOUT` at budget + 5 s (35.04 s for a 30 s read). After the dialog closes the next call is served (0.14 s, `modal_after.log`).

Follow-up calls while the scripted dialog is still open (leader item 3), exact envelope, 5.08 s each:

```
status=WORKER_CRASHED detail={"code":"WORKER_CRASHED","message":"handshake rejected","data":{"rpc":"unreachable"}}
```

It misleads in GUI mode: FreeCAD is alive and nothing crashed; "unreachable" and "rejected" are both wrong (the hello timed out, `rpc_client._handshake` maps a socket timeout to "handshake rejected"). Applied (leader decision after the first report): a hello that gets no answer to the existing `TIMEOUT` status with `detail.code` `bridge.busy` and `started: false` (the call was never sent, so AD-27's refusal semantics fit exactly) and a message "FreeCAD did not answer the handshake within 5 s; its main thread or GIL is held (for example by a modal dialog opened from a script); send the call again later". No new status member. `rpc_client._handshake` maps `socket.timeout` to this envelope; a refused or closed connection and a dead pid stay `WORKER_CRASHED`. Tests: `test_rpc_client.py` (silent listener -> `bridge.busy`, no request frame sent; existing refused/dead tests unchanged). UAT re-run: `modal_open2.log`.

## D-5 root cause (verified)

`mcp-proxy.log` of the old image holds the exit line twice: `... WARNING freecad_buddy.hosts.gui_external: FreeCAD pid 12332 has exited ...` and `WARNING:freecad_buddy.hosts.gui_external:FreeCAD pid 12332 has exited ...` (basicConfig format). Not a file plus stderr handler: a library calls the module-level `logging.error()` and installs a root handler lazily; `configure_stderr_logging` left `propagate=True`, so each record reached stderr twice. Fix: `root.propagate = False` (`adapters/mcp_server.py`). Baseline 2, after 1.

## Commits

- 05d956f9 feat(bridge): queue limit with bridge.busy refusal and per-call run budgets
- 4d5f0fad test(bridge): follow the per-call budget and the call queue in the mcp surface tests
- 20366d27 fix(bridge): cap the default script budget, refuse an overflowing timeout_s, isolate tests from the cap
- (docs/evidence commit, see git log)

## Review (3 lenses, fresh subagents)

Blind Hunter (claude-opus-5-5, high), Edge Case Hunter (opus, high), Verification Gap Finder (claude-sonnet-5-5, medium).

Patched: default budget exceeded an operator cap below 120 (now `min(120, cap)`); an integer too large for a float escaped as `OverflowError` (now `INVALID_INPUT`); mesh verifier computed its budget inside the queue (now before); tests depended on an exported cap; test names and AAA layout; read-timeout message for read-only calls; logging test asserted one record only; added tests for stored preferences (infc), invalid budget while queue is held, a refused mutating call through `build_server`.

Deferred or accepted (no code change):

| Finding | Verdict | Note |
| --- | --- | --- |
| HANDED TO 14.5: headless front never gets `bridge.busy`: `mcp_server._call_tool` dispatches synchronously on the event loop, so the queue lock is never contended and calls wait before the queue | real, design | AD-27 says the headless front refuses at the limit. Needs async dispatch (`to_thread`) in the stdio server; 14.5 needs the same for progress. Leader accepted it as a 14.5 item |
| Wait in anyio's thread limiter (40 tokens) is not counted against the queue limit | low | rare |
| Headless worker's bounded marshal and the front's read both expire at the budget (race) | low | same as before this story for typed tools |
| `RpcClient.read_timeout_s` default is now `None` (block); every proxy path passes a value | low | a required keyword would break existing callers/tests |
| Preference spin ranges (1..3600, 1..86400, no decimals) differ from the env reader (any positive finite) | low | page may show a clamped value when env sets 0.5 or 7200 |
| Bad setting values (`abc`, 0) fall back silently | patched | one WARNING per distinct value (`operator_settings.py`, test) |
| Wiring of margin/limit in the two `run()` functions has no spy test | low | UAT covers the GUI value (35.04 s) |
| `_bridge_busy` repeats the envelope literal | low | |
| Tiny `timeout_s` (1e-6) is valid | accepted | spec says > 0 |

Non-FIFO lock: accepted (leader item 4). `CallQueue` docstring says so.

## Doc planned -> built flips and mismatches (for the leader; I edited no design doc)

Flips:

- `mcp-tools-design.md` §1.3 "Queue limit (AD-27) — planned" (line 81) -> built.
- `mcp-tools-design.md` tool table row `script_exec` "(**planned**)" (line 226) and §5 rule 8 "Run budget (AD-4) — planned" (line 988) -> built.
- `data-contracts-design.md` line 477 "Queue limit (AD-27) — planned" -> built; §3.1 `bridge.busy` rows (lines 81, 87) already normative, match the code.
- `integration-mcp-freecad.md` §2.4/§2.5/§3.1 already normative; match the code (margin 5 s, queue 60 s, cap 600 s, default 120 s). Progress paragraph stays planned (14.5).

Mismatches (code wins, report):

1. AD-27 / §2.4: "the process that observed the timeout marks the session quarantined — the listener in GUI mode". A proxy-side read timeout (listener starved by the GIL) leaves no mark: the listener never ran. The next call fails at the handshake (see above) until the dialog closes, which acts as a de facto quarantine.
2. AD-27 says the headless front queues and refuses at the limit; the stdio server dispatches synchronously, so the limit is unreachable there (table above).
3. AD-4: "default 120 s, capped by an operator maximum": with a cap below 120 the default now equals the cap (builder decision, spec silent).
4. CLAUDE.md §16 operator settings list lacks `QueueLimit` and `ScriptExecMaxTimeout` (the `operator settings:` log line shows them).
5. Skill `freecad-scripting-idioms` has no `timeout_s` advice for long scripts (not edited).
6. For non-structured tools (`query_tree_summary`), a non-OK envelope reaches the agent as text `STATUS: message` only; `detail.code` and `data.started` are not visible there. Structured tools carry them. Existing behaviour; relevant to how an agent reads `bridge.busy` on the tree tool.

## Smell check on my diff

Duplicated Code: `run_budget_s` is written on `RpcMethod` and `ToolSpec` (two frozen dataclasses in different rings; accepted). Speculative Generality: none. Long Parameter List: `build_proxy_registry(client, caps, *, read_margin_s, queue_limit_s)` 4 params, accepted. Dead Code: `call_budgets()` deleted with its test. Feature Envy: none.

## Not verified

- Claude Code session through the relay (14.5's line).
- Headless H1 long `script_exec` over stdio (`run_mcp_e2e.py`) not run; headless budget covered by external tests only.
- CI on GitHub (no push).

## Round 3 (red team RT-1, RT-2/3, RT-5)

- R3-1 `WorkerClient.call` returns a `bridge.busy` envelope unchanged, before the quarantine branch (`hosts/headless/entry.py`). Test: silent-then-answering hello server; front returns `bridge.busy` `started:false`, `_abandoned` stays `None`, next call `OK`.
- R3-2 `QueueLimit` and `ScriptExecMaxTimeout` accept 0 < value <= min(`threading.TIMEOUT_MAX`, 1e9) s; larger = warning + default (`usecases/operator_settings.py`). Tests with `1e12`, `9.3e9`, `1000000001`.
- R3-3 headless worker `_configure_stderr_logging` sets `propagate = False`. Subprocess test counts the line once.
- Red on cc947cda for each test, green after. RT-4 and RT-6 handed to 14.5.
