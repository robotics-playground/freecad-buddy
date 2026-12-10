# Story 14.4: red team

Target: `19beb019...cc947cda` (branch `feat/gui-responsiveness-14-4`). The last commit `cc947cda` was attacked first.
Method: `bmad-code-review` adversarial and edge-case lenses, run by one red-team agent (claude-opus-5-5, high). Every claim below has a reproduction that was run.
Environment: `git archive cc947cda` export, host `uv` venv (Python 3.13.14, mcp 1.28.1), `PYTHONPATH=<export>/src`. No FreeCAD, no Docker, no cua tools.
Repro scripts: `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-freecad-buddy--bmad-output-implementation-artifacts/e9c5e4e1-06d7-4718-b51f-dc23ac19227f/scratchpad/rt-scripts/` (session scratchpad, not committed).
Known items were not reported again: `build-14-4.md` deferred table and mismatches 1–6, ledger rows, decisions 29/30 (headless-front queue `bridge.busy` goes to 14.5).

## Core questions: result

| Question | Result |
| --- | --- |
| (1) Can a call apply twice through the handshake-timeout `bridge.busy`? | **No.** `RpcClient` sends the request frame only after it reads the hello reply (`rpc_client.py:308-321`, `:413-428`). A real `RpcListener` in a second process with a starved GIL received only `rpc_hello` for the refused call. That call applied once, after it was sent again (repro P1). |
| (2) Lost call or hang past budget | Queue lock is released in `finally` (`rpc_proxy.py:42-47`). No lost call found. A cancelled queued call is still sent later (RT-4, pre-existing). |
| (3) Budget math | bool, str, NaN, inf, 0, negative, too-large int: all `INVALID_INPUT` (unit tests plus code read). Env values above about 9.2e9 s break every call (RT-2, RT-3). |
| (4) Envelope against AD-17 and schemas | `bridge_busy_envelope` and the read-timeout envelope validate against `result-envelope.schema.json`. `gen_schemas --check` OK, `check_status_vocab` OK. No new status member. Headless path loses the `bridge.busy` envelope (RT-1). |
| (5) D-5 logging | Proxy fix holds: `propagate=False` is set on the `freecad_buddy` logger, which the code names `root`. It drops nothing the operator had before, because the second copy went to the same stderr. The headless worker still writes each line twice (RT-5). |

## Reproduced

### RT-1: high (Q2, Q5): headless front turns a never-sent `bridge.busy` into a quarantine and a document-suspect mark

- File: `src/freecad_buddy/hosts/headless/entry.py:117-127`
  ```python
  # The worker's inline marshal never times out, so a TIMEOUT is this client's read timeout.
  if envelope.get("status") != "TIMEOUT":
      return envelope
  ...
      self._abandoned = _AbandonedCall(method, read_timeout_s)
  return _envelope("TIMEOUT", f"the headless worker did not answer {method} within its {read_timeout_s:g} s budget",
                   {"marshal_timeout": True, "maybe_still_running": True})
  ```
- Cause: `cc947cda` makes `RpcClient.call` return `TIMEOUT` `bridge.busy` `started:false` when the hello gets no answer (`rpc_client.py:414-415`). `WorkerClient.call` treats every `TIMEOUT` as its own read timeout. It replaces the refusal with `marshal_timeout: true, maybe_still_running: true` and quarantines the session. `mcp_server._is_marshal_timeout` then returns `True`, so `build_server` marks the document suspect for a mutating call that never reached the worker. After twice the budget, the refusal escalates to `WORKER_CRASHED` "restart the headless host, which discards unsaved open documents".
- Contract broken: data-contracts §3.1 "`bridge.busy`: the call was never sent ... The session is not quarantined, no document is marked suspect"; quality bar Q2 "A `bridge.busy` refusal leaves no suspect/quarantine mark". This is not the decision-30(a) item. That item is about queue contention. This item is the new hello-timeout producer reaching the headless front.
- Reachable: a first connect, or a reconnect after a dropped connection, while the worker holds the GIL for more than 5 s.
- Direction: safe. Nothing runs twice, but the agent and the operator get a false "may still be running" and a false quarantine.
- Repro: `rt_headless_hello.py` (silent TCP listener, real `RpcClient` + `WorkerClient`):
  ```
  call 1 after 5.00 s: TIMEOUT {"code": "TIMEOUT", "message": "the headless worker did not answer document_create within its 30 s budget", "data": {"marshal_timeout": true, "maybe_still_running": true}}
  call 2: TIMEOUT {"code": "TIMEOUT", "message": "not dispatched: the session is quarantined while a timed-out document_create call still runs in the headless worker; call again after it returns", "data": {"quarantined": true}}
  frames the worker received: ['rpc_hello']
  ```
  `rt_hung_busy.py`: `headless envelope seen by build_server: _is_marshal_timeout = True`.
- Fix direction: in `WorkerClient.call`, return an envelope with `detail.code == "bridge.busy"` unchanged, before the quarantine branch. Add a test with a silent worker endpoint.

### RT-2: low (Q1, Q3, Q9): a queue limit of 1e10 s passes the reader, then every call fails

- File: `src/freecad_buddy/usecases/operator_settings.py:76` accepts any positive finite value. `src/freecad_buddy/hosts/rpc_proxy.py:42` `self._lock.acquire(timeout=self._limit_s)` raises `OverflowError` above `threading.TIMEOUT_MAX` (9223372036 s here). This happens even when the lock is free.
- Reachable through the env variable, or through the `QueueLimit` parameter set in the parameter editor. The Preferences page spin box stops at 3600.
- Repro: `rt_overflow.py`, `FREECAD_BUDDY_QUEUE_LIMIT_S=1e10`:
  ```
  queue_limit_s reader returns 10000000000.0
  document_list, queue limit 1e10: RECOMPUTE_ERROR code=RECOMPUTE_ERROR message='timestamp out of range for platform time_t'
  ```
- Fix direction: the reader caps the value, or treats a value above `threading.TIMEOUT_MAX` as unusable.

### RT-3: low (Q3): `RpcClient.call` ("never raises") raises at `settimeout` for a large budget

- File: `src/freecad_buddy/adapters/rpc_client.py:419` `self._sock.settimeout(...)` is inside the `try`, but `OverflowError` is not caught. `FREECAD_BUDDY_SCRIPT_EXEC_MAX_TIMEOUT=1e10` plus `timeout_s: 1e10` passes `resolve_run_budget_s` (`script_exec.py:88`).
- Repro: `rt_overflow.py`:
  ```
  script_exec timeout_s=1e10: RECOMPUTE_ERROR code=RECOMPUTE_ERROR message='timestamp out of range for platform time_t'
  RpcClient.call raised OverflowError timestamp out of range for platform time_t
  calls the listener received: []
  ```
  The call is never sent, so nothing is applied, but the status is wrong. The preference spin box stops at 86400.

### RT-4: low, pre-existing (Q2): a tools/call cancelled while it waits in the GUI proxy queue is still sent

- File: `src/freecad_buddy/hosts/gui_external/entry.py:70` `await anyio.to_thread.run_sync(lambda: registry.dispatch(tool_name, args))`. The thread cannot be cancelled. mcp 1.28.1 `RequestResponder.cancel` sends "Request cancelled" to the client at once (`mcp/shared/session.py:138-151`). The queued call then takes its turn and runs in FreeCAD.
- Risk: the client reads "cancelled" but the mutation applies. An agent that sends it again applies it twice. Before 14.4 the lock wait had no limit, so this is not a regression. It fits 14.5, which changes dispatch for progress.
- Repro: `rt_cancel_queued.py` (real `build_proxy_server` handler, fake client, a 1 s cancel scope while a 3 s call holds the queue):
  ```
  client cancelled 'second' at 3.00 s: False
  calls that reached FreeCAD (t, method, name): [(0.0, 'document_create', 'first'), (3.0, 'document_create', 'second')]
  ```
  The scope deadline (1 s) could not interrupt the wait. The call was sent at 3.0 s.

### RT-5: low (Q7, outside the `mcp-proxy.log` scope): the headless worker still writes each log line twice

- File: `src/freecad_buddy/hosts/headless/worker.py:70-78` `_configure_stderr_logging` copies the proxy setup but not `propagate = False`.
- Repro: import `_configure_stderr_logging`, call `logging.error(...)`, then log one warning:
  ```
  ERROR:root:a library calls the module-level logger
  2026-12-10 11:52:27,843 WARNING freecad_buddy.hosts.headless.worker: worker line
  WARNING:freecad_buddy.hosts.headless.worker:worker line
  ```

### RT-6: low (Q6, decision 30b): a hung FreeCAD gets `bridge.busy` "send it again later" forever

- With a pid that is alive but never answers (deadlock, `SIGSTOP`), every call returns `TIMEOUT` `bridge.busy` `started:false` and nothing escalates. AD-27 names `WORKER_CRASHED` as the escalation when the operation never returns. Before `cc947cda` this case was `WORKER_CRASHED` "handshake rejected". Record it with the user's confirmation of decision 30(b).
- Repro: `rt_hung_busy.py`, silent listener, 5 calls: `0..4 TIMEOUT bridge.busy {'started': False}`.

## Probes that found no defect

| Probe | Output |
| --- | --- |
| P1: real `RpcListener` in a second process. The GIL is held 12 s (`sys.setswitchinterval(1000)` plus a spin thread, started by a `hold` call). A is sent on the open session; B and C open new connections. | `A sent, read 2 s 2.00 s TIMEOUT data={"marshal_timeout": false, "maybe_still_running": true}`; `B (new connection) 5.00 s TIMEOUT code=bridge.busy data={"started": false}`; `applied after the hold ends: ['A', 'C']`. B is absent until it is sent again; then `['A','C','B',...]`. No double apply. A's late apply with no suspect mark is build mismatch 1 (known). |
| Envelope schema | `bridge_busy_envelope` and `_timeout_envelope` pass `jsonschema.validate` against `result-envelope.schema.json`. |
| Mesh verify | Proxy reads `verify_export_stl/3mf` at 120 + 5 s. The in-FreeCAD `export_self_read_*` budget is 120 s. They match. |
| Tests | Story tests: 244 passed, 4 skipped. Full external run in the export: 2185 passed, 6 skipped, 15 failed (13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper`: macOS bash 3.2, known). |

## Not reproduced

| Claim | Severity | Test to add |
| --- | --- | --- |
| A proxy started by hand (`serve --mode rpc --transport http`) does not inherit the preference overlay. It uses the default cap of 600 s and queue limit of 60 s while FreeCAD uses the preference values, so `timeout_s` 900 under a preference cap of 1200 is refused by the proxy. | low | Container: set `ScriptExecMaxTimeout` 1200, start the proxy by hand, call `script_exec` with `timeout_s` 900, and expect `OK`. |
| An env value that is set but not usable (`FREECAD_BUDDY_QUEUE_LIMIT_S=abc`) wins over a valid `QueueLimit` preference. The effective value is then the default (60), not the preference. A WARNING names it. | low | Unit: env `abc` plus preference 10, expect 10 or a documented 60. |
| Stale hello connections that collect in the listener backlog during a long scripted dialog could delay the first real hello after the dialog closes. | low | Container: 12 refused calls during a scripted dialog, close it, and time the next call. |

## Verdict

**FAIL.** RT-1 (high, by the rule "breaks a quality-bar row") breaks the Q2 row on the headless path: a `bridge.busy` from the new handshake mapping becomes a quarantine and a document-suspect mark. No double apply and no lost call was found. The GUI handshake mapping is correct.
