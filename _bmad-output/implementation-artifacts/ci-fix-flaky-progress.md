# CI fix: flaky GUI cancel sweep in `test_call_progress.py`

## Symptom

GitHub Actions run 48777962192, job `arch-checks` (CPython 3.14.4, `mcp==1.28.1`, `anyio==4.14.2`):

```
assert len(dead_turns) <= 1
E   assert 2 <= 1   (dead_turns == [16, 18])
```

The same commit passed in job `headless` and in run 48776984384.

## Cause (class b: SDK window, test assumption too strong)

The session dies only when the client cancel lands while the SDK writes the answer:

- The handler returned. `RequestResponder.respond()` set `_completed = True` and waits at the
  checkpoint in `_send_response` (`mcp/shared/session.py:134`).
- `RequestResponder.cancel()` does not check `_completed`. It cancels the scope, so the write
  raises `CancelledError`.
- `RequestResponder.__exit__` drops the return value of `_cancel_scope.__exit__`, so the error
  escapes `_handle_request` (`mcp/server/lowlevel/server.py:806`). The server task group ends.
  The next request gets `BrokenResourceError`.

Evidence (instrumented SDK, turn 11):

```
cancel(): entered=True completed=True scope_cancel_called=False
SERVER _handle_message raised: CancelledError
list_tools raised: BrokenResourceError
```

The loop turn of this window is not fixed. The worker thread of `anyio.to_thread.run_sync` wakes
the loop at wall-clock time, so a busy runner moves the window to other turns in each of the 30
separate sessions. Two sessions can then hit it (CI: 16 and 18, not adjacent). The old assertion
"at most one dead turn per sweep" counted a timing accident, not a product rule.

Not class a: in every stress death the server saw the cancel after the handler had returned
(341 of 341 deaths with jitter, 210 of 210 without). No death had the cancel land while the call
was queued or running in product code.

## Fix

Test only. `_cancel_after_loop_turns` wraps the server's `CallToolRequest` handler and
`RequestResponder.cancel`. It records where the server saw the cancel: `before_answer` or
`after_answer`. The GUI test is now
`test_Should_keep_the_gui_session_When_the_cancel_lands_before_the_handler_answers`. It asserts:

- no call is sent twice;
- no session dies unless the cancel landed after the handler answered (the SDK window);
- at least one turn cancels a sent call before its answer, so the check is not empty.

Mutant check: removing `await surface_cancel()` from the GUI proxy fails the new test
(`[5, 6, 7, 8, 9, 10]` die before the answer), as it failed the old one.

## Failure rate (Python 3.14.6, `mcp==1.28.1`, 200 sweeps each)

| Condition | Old assertion | New assertion |
|-----------|---------------|---------------|
| No jitter | 0/200 | 0/200 |
| 16 parallel sweeps (CPU load) | 1/240 | not run |
| 0.1 ms random delay in the fake FreeCAD call | 56/200 | 0/200 |
| 0.3 ms random delay | 28/200 | 0/200 |
| Real pytest test, 8 parallel workers | not run | 0/200 |

The delay copies a slow runner: the thread finishes at a different loop turn.

## Open

The SDK window stays. It closes only upstream (`cancel()` must check `_completed`, or
`__exit__` must return the scope's result).
