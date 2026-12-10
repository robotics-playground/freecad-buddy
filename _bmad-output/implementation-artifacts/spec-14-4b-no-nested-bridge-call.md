---
title: 'Story 14.4b: never run a bridge call nested on the GUI main thread'
type: 'bugfix'
created: '2026-12-11'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/investigate-h1.md'
  - '{project-root}/_bmad-output/implementation-artifacts/quality-bar-14-4b.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After a call times out, the listener posts the next call to the Qt main thread. FreeCAD pumps Qt events inside `FreeCAD.openDocument` (snapshot restore), so the new call runs nested inside the outer mutation and blocks forever on the registry `threading.Lock`. FreeCAD freezes (verified H1, decision 41).

**Approach:** The marshal refuses a new call while a timed-out call still runs (`TIMEOUT`, `bridge.busy`, `started: false`). The GUI pump queues a call event that arrives during a running call and runs it after the outer call returns.

## Boundaries & Constraints

**Always:** One call at a time (AD-27). No new status member (AD-17). The refused call writes its audit pair and sets no suspect mark. Marshal stays stdlib only.

**Never:** No `RLock`. No edit of design documents. No change of the proxy queue, budgets, progress or suspect rules.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Busy | An earlier call timed out and still runs | New call is not submitted; `TIMEOUT`, `bridge.busy`, `started: false` | No suspect mark |
| Recovered | The earlier call has finished | New call runs normally | N/A |
| Nested event | `_CallEvent` arrives during a running call | Queued; runs after the outer call, in order | Flag resets after an exception |

</frozen-after-approval>

## Code Map

- `src/freecad_buddy/adapters/marshal.py` -- `Marshal.call`; add `MarshalBusy`.
- `src/freecad_buddy/adapters/rpc_listener.py` -- `_handle_request` maps `MarshalBusy` to the `bridge.busy` envelope.
- `src/freecad_buddy/hosts/gui_addon/pump.py` -- `QtMainThreadExecutor.customEvent` queue.
- `src/freecad_buddy/hosts/rpc_proxy.py` -- `_count_handshake_refusals`; unchanged, covered by a test.

## Tasks & Acceptance

**Execution:**
- [ ] `adapters/marshal.py` -- keep the `done` event of a timed-out call; refuse while it is unset
- [ ] `adapters/rpc_listener.py` -- busy envelope, no suspect mark
- [ ] `hosts/gui_addon/pump.py` -- running flag and queue
- [ ] `tests/external/test_marshal_busy.py`, `tests/external/test_gui_pump_queue.py` -- unit tests
- [ ] `tests/infc/test_bridge_reentry.py` -- H1 repro in the container

**Acceptance Criteria:**
- Given a long mutation whose restore pumps events, when a second call arrives, then FreeCAD stays responsive and the next call after the long one is OK.

## Implementation Notes

- `Marshal` keeps the `done` event of a timed-out call. `call` raises `MarshalBusy` before `submit` while it is unset. No `RLock`.
- `busy_envelope()` in `rpc_dispatch.py` builds the refusal from `bridge_busy_envelope` and adds `earlier_call_running: true`. The listener maps `MarshalBusy` to it; `_invoke` maps the `script_exec` worker marshal's `MarshalBusy` to it. The proxy resets its handshake-refusal count on that flag: FreeCAD answered, so it is not hung.
- `QtMainThreadExecutor.customEvent` queues a nested call and drains the queue after the outer call. A raising call is logged and does not strand the queue. Chosen over refusing: the marshal waiter keeps its own budget, so a queued call still gets an answer, and a refusal would need a second result path.
- The audit pair of a refused call is written (status `TIMEOUT`), as the quality bar Q4 states.
- Design drift to correct (not edited here): `data-contracts-design.md:81` and `:477`, `integration-mcp-freecad.md:89` and `:441` say `bridge.busy` comes only from the proxy queue. The listener inside FreeCAD now sends it too. The marshal and pump sections do not describe the busy refusal or the pump queue.
- Not covered: a call posted while the user's own GUI action pumps events (File > Open) is not tracked by the pump flag.

## Spec Change Log

## Review Triage Log

- patch (verification gap): real pump class never exercised -> infc `RealQtPumpTest` (no `QCoreApplication`: one left alive crashes the offscreen render tests, exit 139).
- patch (verification gap, edge): `script_exec` worker marshal raised `MarshalBusy` as an unexpected error -> mapped in `rpc_dispatch._invoke`.
- patch (edge, blind): a raising call stranded the pump queue -> drain loop with logging; tests added.
- patch (blind): hung hint counted a listener busy, message contradicted itself -> `earlier_call_running` flag; proxy resets the count; test changed.
- patch (blind): `_q.empty()` assertion could not fail -> count of submits.
- patch (blind): duplicate envelope -> reuse `bridge_busy_envelope`.
- patch (blind): marshal docstrings, pump comment, `FREEZE_LIMIT_S` rationale.
- reject low (edge): two concurrent callers race on `_abandoned` -> the listener serves one session and one call at a time (AD-27); the `script_exec` marshal runs under the outer marshal.
- reject low (blind): audit pair of a refusal reads `TIMEOUT` -> required by quality bar Q4.
- reject low (blind): refusal could name the running method and elapsed time -> not asked.
- reject low (blind): test stub duplicates the `stub_qt` fixture -> cosmetic.
- defer (edge): nesting inside a user's own GUI pump is not tracked -> noted in Implementation Notes.

## Verification

**Commands:**
- external tests in an export; infc in the container; `run_mcp_e2e.py` 29/29; `run_mcp_edge_cases.py` 14/14.
