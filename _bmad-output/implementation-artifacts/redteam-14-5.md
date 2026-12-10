# Story 14.5: red team

Target: `59be8721...74637454` (branch `feat/gui-responsiveness-14-5`). The round-2 batch `d8708f24..e4eedd1e` was attacked first.
Method: `bmad-code-review` adversarial and edge-case lenses, run by one red-team agent (claude-opus-5-5, high). Every claim under "Reproduced" has a reproduction that was run.
Environment: `git archive 74637454` export (and `git archive 59be8721` for baseline comparison), host `uv` venv (Python 3.13.14, mcp 1.28.1, anyio 4.14.2), `PYTHONPATH=<export>/src`. Real MCP SDK in-memory sessions and a real uvicorn streamable-HTTP GUI proxy. No FreeCAD, no Docker, no cua tools, no `claude` CLI.
Repro scripts: `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-freecad-buddy/cfe74541-2405-44db-8fea-a0bd62d79863/scratchpad/rt-tests/` (`sweep_any.py`, `probe_dead.py`, `test_rt.py`; session scratchpad, not committed). The exports were removed.
Known items were not reported again: `build-14-5.md` "Not fixed" and "Accepted" items, ledger rows L-relay-cancel, L-relay-block, L-hung-window, L-thread-cap.
Story tests in the export: `test_call_progress.py`, `test_mcp_cache_proxy.py`, `test_run_read_margin.py`: 61 passed.

## Core questions: result

| Question | Result |
| --- | --- |
| (1) Call applied twice or lost | **No double apply, no lost call found.** A queued call cancelled by the client was never sent (real SDK, both fronts). Shutdown with one call running and one queued: only the running call was sent. The duplicate post-dispatch suspect clear did not erase a newer mark in 30/30 runs. |
| (2) MCP session breaks | **Story adds none.** One cancel timing still ends the session on both fronts, but the baseline has the same failure in a wider window (SDK defect, see "Pre-existing"). No ContextVar leak and no ticker that outlives its request were found. |
| (3) Progress lies | **No.** Per call: the running call got only `running`, the queued call got only `queued`. No tick came after a cancel or after completion. `progress` rose strictly. |
| (4) Suspect/audit pairs on every path | **Broken.** A client cancel that lands when the FreeCAD call has just finished skips the front's bookkeeping. A headless mutation that ran then has no audit line (RT-1). A cancel before the thread starts leaves a `before` line with no `after` (RT-2). OK, error, busy refusal, cancel mid-queue and cancel mid-run write complete pairs. |
| (5) Relay token mapping | **Correct.** Two concurrent downstream calls through the relay into the real GUI proxy over HTTP: each token got only its own call's ticks (A `running`, B `queued`). A cancel through the relay kept the relay session alive. |

## Reproduced

### RT-1: high (Q4; AD-17 "append-only audit log of every mutation and exec"): headless cancel at call completion drops the audit record of a mutation that ran

- Files:
  - `src/freecad_buddy/adapters/call_progress.py:139-152`, the task-group exit after the thread returns:
    ```python
    async with anyio.create_task_group() as group:
        ...
        envelope = await anyio.to_thread.run_sync(lambda: registry.dispatch(tool_name, args))
        group.cancel_scope.cancel()
    ...
    return envelope
    ```
  - `src/freecad_buddy/adapters/mcp_server.py:312-332`, the bookkeeping that runs only after `await dispatch_tool_call(...)` returns (`audit.before`/`audit.after` for non-bracketed mutations, `audit.after` for `script_exec`).
- Mechanism: the thread finishes (the call ran in FreeCAD). The client's `notifications/cancelled` lands in the next loop turns. `TaskGroup.__aexit__` then awaits its children and raises the cancel (`anyio/_backends/_asyncio.py:788 await self._on_completed_fut`). `return envelope` never runs, so the front writes no audit line. In headless mode the worker writes no adapter pairs (`hosts/headless/worker.py:9-11`: "The front writes the adapter audit pairs"). So a lifecycle mutation (`document_object_delete`, `document_close`, `document_save`, `document_undo`, `document_create`, `view_fit_viewport`) is applied with **zero** audit lines. `script_exec` keeps only its `before` line, with no status and no exec digests.
- The docstring claim at `call_progress.py:131-134` ("the caller's bookkeeping after this function still runs when that call ends") is false in this window. The existing test `test_Should_write_the_audit_pair_When_a_running_headless_call_is_cancelled` (`tests/external/test_call_progress.py:453`) cancels only mid-run, inside the shielded thread wait, so it does not cover this window.
- Reproduction (real SDK in-memory session, fake client answers OK at once, the cancel is sent after N `asyncio.sleep(0)` turns):
  ```bash
  PYTHONPATH=<export>/src uv run --no-sync python sweep_any.py headless document_object_delete '{"doc":"A","objects":["Box"]}'
  ```
- Output at 74637454 (rows that are not "answered, alive, sent 1, audit 2"):
  ```text
  4 cancel alive sent 0 audit 0
  5 cancel alive sent 0 audit 2
  6 cancel alive sent 1 audit 2
  7 cancel alive sent 1 audit 2
  8 cancel alive sent 1 audit 0     <- applied in FreeCAD, no audit line
  9 cancel alive sent 1 audit 0     <- applied in FreeCAD, no audit line
  10 cancel alive sent 1 audit 0    <- applied in FreeCAD, no audit line
  11 cancel DEAD sent 1 audit 2     (pre-existing SDK race, see below)
  ```
  Same sweep with `script_exec`: turns 8-10 give `sent 1`, audit `['before']`, no `after`. Baseline 59be8721 with the same sweep: no row with `sent 1` and a missing audit line.
- Trace (`probe_dead.py`, turns 9): `dispatch_tool_call RAISED CancelledError` from `call_progress.py:140` -> `anyio/_backends/_asyncio.py:819 raise exc_val` / `:788 await self._on_completed_fut`; `sent 1`.
- Window: the cancel must arrive in the 1-3 loop turns between the end of the thread and the exit of the task group. For example, the user presses Esc just as a call finishes. The window is narrow but deterministic.
- Fix direction (not applied): keep the cancel from escaping once `envelope` is set. For example, run the group cancel and the group exit under `anyio.CancelScope(shield=True)`, or catch the cancel after the thread returns and return `envelope`, so that `surface_cancel()` raises it after the bookkeeping. Regression test: the sweep above, turns 0-29, must show `audit 2` on every row with `sent 1`.

### RT-2: low (Q4/Q5): a cancel before the worker thread starts leaves a `before` line with no `after`

- File: `src/freecad_buddy/adapters/call_progress.py:144` (`await anyio.to_thread.run_sync(...)`). Its first checkpoint (`anyio/_backends/_asyncio.py:2590 await cls.checkpoint()`) and its wait for a thread token can both raise the cancel before the thread starts. `mcp_server.py:306-308` has already written `before` for `script_exec` and `preview_dry_run`.
- Not applied in FreeCAD (`sent 0`), so no state is lost. The audit log gets an orphan `before`, and pairing breaks.
- Reproduction 1: `sweep_any.py headless` (`script_exec`), turns 4 -> `cancel alive sent 0 audit 1` (`['before']`). Trace: `CancelledError` at `run_sync_in_worker_thread -> await cls.checkpoint()`.
- Reproduction 2 (thread token): `test_rt.py::test_cancel_while_waiting_for_thread_token_audit_pair` sets `current_default_thread_limiter().total_tokens = 1`. A runs and B waits for a thread, then B is cancelled. Output: `SENT ['A'] B lines [[...no verify_verdict...]]`, `doc B audit lines: 1`. Production needs more than 40 calls in flight for this (L-thread-cap), so it is low.
- The same fix as RT-1, applied to the whole `dispatch_with_progress` body, closes this.

## Checked and held (no defect)

- Per-call ticks (headless, real SDK, `test_rt.py::test_ticks_per_call_and_stop`): A got only `running, N s elapsed` and B only `queued, ...`. B got no tick later than 60 ms after its cancel. A got no tick after its answer. `progress` rose strictly. B was never sent (`client.calls == ['A']`). `list_tools` worked afterwards.
- Relay token mapping (`test_relay_token_mapping_concurrent`: real relay `CacheProxy` -> real GUI proxy `build_app` on uvicorn over streamable HTTP, two concurrent downstream calls with their own tokens): A `['running, 0 s elapsed', ...]`, B `['queued, 0 s elapsed', ...]`. A third call without a token answered OK.
- Relay cancel (`test_relay_cancel_keeps_session`): downstream got `McpError('Request cancelled')`. The next call through the relay answered OK.
- Shutdown (`test_shutdown_while_running_and_queued`, the client exits while A runs and B is queued): sent `['A']`. A pair `OK`. B pair `TIMEOUT` (`bridge.busy`, not sent).
- Cancel mid-queue and mid-run for both fronts, busy refusal, before-send suspect refusal: pairs complete, the session alive (story tests plus my sweeps, turns 5-7 and 12-29).

## Pre-existing (reproduced, not caused by the story, not counted)

- SDK `RequestResponder.cancel` (`mcp/shared/session.py:138-151`) does not check `_completed`. A cancel that lands while `respond()` writes the answer cancels that write. The `CancelledError` then escapes `_handle_request` at `mcp/server/lowlevel/server.py:806`, and the session ends (`BrokenResourceError` on the next request).
  - At 74637454: one turn of the sweep (turns 11) on both fronts.
  - At baseline 59be8721: headless turns 4 `DEAD`, GUI proxy turns 5-9 `DEAD`. The story made this window narrower on the GUI proxy.
  - A product-side fix would need an SDK change or a wrapper around `respond`. This is outside the story.
- A cancel that arrives before the handler enters its responder logs the SDK warning `RequestResponder must be used as a context manager` (turns 0-2, both trees). The session survives.

## Not reproduced

- Duplicate post-dispatch suspect clear (`mcp_server.py:323-324`): it could in theory erase a newer mark that a queued mutation set through `after_send` between the read's lock release and the read's resume. 30/30 runs refused the next mutation, even with a client that times out at once (`test_post_dispatch_clear_erases_newer_mark`). Test to add only if the window must be closed by design: block the event loop between the read's thread exit and its resume, then assert that the third mutation is refused.
- CAP-2 with real Claude Code and container FreeCAD: not run (verifier owns `fcb-desktop`). No container-only claim is made.

## Verdict

**FAIL.** RT-1 (high): with the new async headless dispatch, a client cancel that lands just as a call finishes skips the front's audit bookkeeping. A mutation is then applied with no record, which breaks AD-17 and the claim of the round-1 fix. RT-2 (low) has the same root cause and the same fix.
