---
title: 'Story 14.4b: never run a bridge call nested on the GUI main thread'
type: 'bugfix'
created: '2026-12-11'
status: 'in-progress'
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

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- external tests in an export; infc in the container; `run_mcp_e2e.py` 29/29; `run_mcp_edge_cases.py` 14/14.
