---
title: 'Story 14.5: progress notifications while a call is queued or running'
type: 'feature'
created: '2026-12-10'
status: 'in-progress'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/quality-bar-14-5.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A call longer than Claude Code's 30 s idle floor is aborted, because the queue owner sends nothing while a call waits or runs. The headless front dispatches on the event loop, so its queue never contends. A call cancelled while queued is still sent (RT-4). A hung FreeCAD answers `bridge.busy` forever (RT-6). The UAT relay drops `_meta`.

**Approach:** The process that owns the queue sends `notifications/progress` every 5 s ("queued" or "running", elapsed seconds) when the request carries a `progressToken`. Both fronts dispatch through one async helper. The queue wait is cancellable. The relay forwards the token and relays progress.

## Boundaries & Constraints

**Always:** AD-27 and AD-17: no new status member or code. No notification without a token. A failed progress send never fails the call. A call cancelled while running keeps running in FreeCAD and holds the queue until it ends.

**Never:** Edit design docs, the formatter-noise files, `docs/references/FreeCAD`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Running, token | call runs 12 s | ticks at 5 s and 10 s, "running" | send error logged, call completes |
| Queued, token | waits behind a call | ticks "queued" with elapsed seconds | refused at QueueLimit as today |
| No token | any call | no notification | N/A |
| Cancel while queued | client cancels | never sent to FreeCAD | N/A |
| Cancel while running | client cancels | keeps running; next call waits | N/A |
| 3 handshake refusals in a row | FreeCAD hung | message adds "may be hung, restart it" | counter resets on any answered call |

</frozen-after-approval>

## Code Map

- `src/freecad_buddy/adapters/call_progress.py` (new): `CallProgress`, `current_progress`, `dispatch_tool_call`, `PROGRESS_INTERVAL_S`.
- `src/freecad_buddy/hosts/rpc_proxy.py` `CallQueue.run`: cancellable wait, `running` mark, hung counter.
- `src/freecad_buddy/hosts/gui_external/entry.py` `_call_tool`; `src/freecad_buddy/adapters/mcp_server.py` `build_server._call_tool`.
- `scripts/automation/mcp_cache_proxy.py` `_handle_call_tool`, `call_tool`, `_send`.

## Tasks & Acceptance

- [ ] Tests first (external): ticker, queue cancel, headless busy, GUI E2E, relay, margin spies, hung counter.
- [ ] Implement the four code areas.
- [ ] UAT CAP-2 with real Claude Code; gates.

## Verification

Quality bar `quality-bar-14-5.md` Q1-Q10.
