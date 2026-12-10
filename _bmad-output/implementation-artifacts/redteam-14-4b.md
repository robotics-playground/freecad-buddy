# Story 14.4b: red team

Target: `6faad525...dbb0cc97` (branch `feat/gui-responsiveness-14-4b`), review-patch commits `72bb57ad`, `f8e7f985`, `2d5851f7` first.
Method: `bmad-code-review` lenses (adversarial, edge case, verification gap), run by one agent.
Environment: export `git archive dbb0cc97` in the scratchpad; host pytest, `uv run --project <repo> --no-sync`, `PYTHONPATH=<export>/src`. No FreeCAD, no Docker, no cua.
Repro file: `rt-tests/test_rt_14_4b.py` (scratchpad, removed after the run). It imports the helpers of `tests/external/test_rpc_listener.py` (`_start_listener`, `Conn`, `_fake_registry`, `TimeoutThenRunExecutor`). Result: `5 passed in 7.05s`.
Sanity: `test_marshal_busy.py test_gui_pump_queue.py test_rpc_listener.py test_call_queue.py` on the export: `80 passed in 10.03s`.
Known items from the spec triage are not reported again.

## Reproduced

### RT-1 (medium, Q2): a call that never ends makes the GUI bridge answer busy forever, with no hung hint and no restart advice

Files:
- `src/freecad_buddy/hosts/rpc_proxy.py:93-96`, the proxy resets the hung count on every listener busy:
  ```python
  if detail.get("data", {}).get("earlier_call_running"):
      # The listener answered, so FreeCAD is not hung: an earlier call still runs there.
      self._handshake_refusals = 0
      return envelope
  ```
- `src/freecad_buddy/adapters/marshal.py:84-88`, `_abandoned` clears only when the abandoned `done` is set. No age limit, no escalation:
  ```python
  if self._abandoned is not None:
      if not self._abandoned.is_set():
          raise MarshalBusy("an earlier call is still running in FreeCAD")
  ```
- `src/freecad_buddy/adapters/rpc_dispatch.py:125-128`, the message promises an end: `"Send it again after the earlier call ends."`

Problem: if the abandoned call never returns (a GUI `script_exec` with `while True: pass`, any other hang of the main thread inside a bridge call), the listener thread is alive and answers every call at once with `bridge.busy` + `earlier_call_running`. The proxy then never builds the hint "FreeCAD may be hung ... restart it if this continues". The agent gets the same "send it again after the earlier call ends" for ever and can retry in a tight loop. The only recovery is a FreeCAD restart, and nothing tells the agent so.

The headless front has the escalation that the GUI path lacks: `hosts/headless/entry.py:70-78` (`_AbandonedCall.refusal`) turns the refusal into `WORKER_CRASHED` "... else restart the headless host" once the abandoned call has run past twice its budget.

The new test `tests/external/test_call_queue.py:280-297` (`test_Should_not_name_a_hung_freecad_When_the_listener_refuses_calls_as_busy`) locks this in: it asserts `"hung" not in` the message after 4 busy replies.

Not a regression in freeze terms: before 14.4b a stuck main thread gave `TIMEOUT` `marshal_timeout` per call after a full budget, also with no hint. The defect is that 14.4b adds the "earlier call" signal and the reset, but no age limit, so Q2 "does the hung hint still reach the agent" is **no**.

Reproduction (`test_RT1_hung_hint_never_reaches_agent_when_abandoned_call_never_ends`): real `RpcListener` over a socket, `Marshal` over an executor whose first submit never runs, budget 0.5 s. One mutation times out; then 20 `document_list` calls through a real `CallQueue.run` over 2.5 s (5x the budget).

Output:
```
elapsed=2.51s submitted=1
last message: An earlier call is still running in FreeCAD. This call was not started. Send it again after the earlier call ends.
last data: {'started': False, 'earlier_call_running': True}
```
All 20 replies: `TIMEOUT`, `bridge.busy`, no "hung", no "restart".

Contrast (`test_RT1_contrast_headless_front_escalates_after_twice_budget`):
```
early: TIMEOUT late: WORKER_CRASHED | not dispatched: a timed-out script_exec call has run past twice its 0.2 s budget in the headless worker; the session recovers on its own if the call returns, else restart the headless host, which discards unsaved open documents
```

Fix direction: keep the abandoned call's start time in `Marshal`. Once it has run past N times its budget, the listener's busy envelope adds the restart advice (or the proxy stops the reset for it), as the headless `_AbandonedCall` does. Change the test at `test_call_queue.py:280` to match.

### RT-2 (low, Q3): the pump strands deferred calls when the running callable ends with a `BaseException`

File: `src/freecad_buddy/hosts/gui_addon/pump.py:57-60`:
```python
try:
    run()
except Exception:  # noqa: BLE001 - one failed call must not strand the queued ones
    logger.exception("a bridge call raised on the main thread")
```
A `KeyboardInterrupt` or `SystemExit` leaves the loop through `finally`. `_running` resets, but the items in `_deferred` stay and run only when a later `_CallEvent` arrives. A stranded marshal call never sets its `done`, so a timed-out waiter for it would keep the marshal busy.

Reproduction (`test_RT2_pump_strands_deferred_call_on_base_exception`), stub `PySide.QtCore`, outer callable defers one nested event, then raises `KeyboardInterrupt`:
```
deferred left: 1 ran: [] running: False
```

Low: not reachable through the shipped code. `Marshal._run` (`marshal.py:94-99`) catches `BaseException`, so a callable from the marshal never raises into the pump; and with one `Marshal` per pump, nothing is posted while a call runs (see "Checked" below), so `_deferred` stays empty. Fix if wanted: `except BaseException` in the loop, or drain in `finally`.

## Not reproduced

- **Nesting inside a user's own GUI pump** (File > Open, a GUI recompute, a modal dialog): a call posted while the user's action pumps runs nested there. Known and deferred in the spec; not re-reported.
- **Headless concurrent body (pre-existing, outside 14.4b):** in the headless worker, `script_exec` runs on `Marshal(ThreadExecutor())` (`tool_catalog.py:2225`). After its budget the body keeps running off the main thread. 14.4b refuses only a second `script_exec`; any other tool runs on the main thread at the same time as the abandoned body, once a read clears the MCP suspect mark. That is concurrency, not nesting, and it is the documented `ThreadExecutor` posture (`marshal.py:33-44`). Not reproduced here. Infc test to add: a headless worker `script_exec` that sleeps past its budget while holding no lock, then `document_recompute` on the same document; assert the reply waits or is refused until the body ends.
- **Lost `_CallEvent` (never delivered) on the real Qt loop:** would leave `_abandoned` unset forever while the main thread is idle. No source path found: the executor is held by `bootstrap._listener`; the bridge has no `removePostedEvents`. Container only. Infc test to add: `QtMainThreadExecutor.submit` with a live `QCoreApplication` in a subprocess, a waiter timeout before `processEvents`, then assert the next `Marshal.call` is accepted after one `processEvents`.

## Checked, no defect

- **Q1, other main-thread entry points.** `grep` for `processEvents`, `sendPostedEvents`, `updateGui`, `QEventLoop`, `QDialog`, `exec(`, `QTimer` in `src/`: only `InitGui.py:65,76` (`QTimer.singleShot` at startup, before the listener). `render_probe`, `viewport.py`, `confirm` do not pump or post. The only producer of `_CallEvent` is `Marshal.call` through `QtMainThreadExecutor.submit` (`bootstrap.py:145-146`, one marshal; GUI registry built with `marshal=None`, `bootstrap.py:155`, so no inner marshal posts). The listener serves one session and one call at a time, so a second post can happen only after the first waiter returned: on `done` (call finished, nothing left to nest in) or on timeout (refused by `MarshalBusy`). A GUI `script_exec` that calls `processEvents` receives no bridge event for the same reason. Headless uses `InlineExecutor` (no event loop). H1 path is closed for the shipped wiring.
- **Q3, queued call applies after `TIMEOUT`** (`test_RT4_...`): with a delayed first call, the mutation applies after its waiter returned `TIMEOUT` `{'marshal_timeout': True, 'maybe_still_running': True}`. The immediate re-send gets `INVALID_INPUT` `document-suspect`; a read after the body ends returns `OK` and clears the mark. A double apply needs the agent to ignore that read. This is the existing AD-27 suspect protocol, not a 14.4b defect. Queue growth: `_deferred` is fed only by nested posts, which the marshal prevents; no growth path found.
- **Q4, audit and suspect** (`test_RT3_...`): a `script_exec` refused as busy writes `before ('exec','script_exec','fcb-doc:B')` and `after (..., 'TIMEOUT')`, digests `(None, None)`; data `{'started': False, 'earlier_call_running': True}`; the next mutation on the same document returns `OK` (no suspect mark). `mcp_server._is_marshal_timeout` is false for the busy envelope (no `marshal_timeout` key), so the proxy marks nothing either. `started: false` is true: `MarshalBusy` is raised before `submit` (`marshal.py:84-88`), and in `_invoke` before the inner body.
- **Infc test `tests/infc/test_bridge_reentry.py`:** would fail on `6faad525` (the posted `document_list` runs inside `pumping_restore` and blocks on the registry lock; `loop.is_alive()` stays true). Not a false pass. It uses a stand-in loop, not `QtMainThreadExecutor`; `RealQtPumpTest` covers the real class only by direct `customEvent` calls.

## Verdict

**PASS.** No high finding: no remaining nested-call or deadlock path in the shipped wiring, no busy state stuck while FreeCAD is idle, no double apply outside the existing suspect protocol. RT-1 (medium) is a product gap for the agent: a never-ending call gives endless busy replies with no hung or restart hint, unlike the headless front.
