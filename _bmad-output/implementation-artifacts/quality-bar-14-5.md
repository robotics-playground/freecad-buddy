# Story 14.5: quality bar

Base: 59be8721. Plan: builder-14-5 plan message (2026-12-10); spec `_bmad-output/implementation-artifacts/spec-14-5-*.md`.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | The process that owns the queue (GUI proxy, headless front) sends `notifications/progress` every 5 s while a call is queued or running, with "queued"/"running" and elapsed seconds, ONLY when the client sent a `progressToken`; none without a token; the ticker stops at completion and at cancel | AD-27; integration §2.4 | external ticker tests (fake session); GUI-proxy E2E with a raw MCP client |
| Q2 | CAP-2: a REAL Claude Code client runs a 40 s `script_exec` through the relay and proxy and the call completes past the 30 s idle floor; the control without progress (pre-change relay) is aborted at about 30 s | SPEC CAP-2; stories.yaml 5 | UAT evidence (`claude -p` transcript + proxy log ticks) |
| Q3 | The UAT relay forwards `_meta.progressToken` upstream and relays upstream progress downstream with the downstream token; no token = nothing forwarded | decision 6 | relay test with a fake upstream |
| Q4 | Headless front dispatches asynchronously through the 14.4 queue: while one call runs, a second is refused at `QueueLimit` with `bridge.busy` `started: false`, and progress ticks | decision 30a/31 | external test on `build_server`; headless sweeps 29/29, 14/14 |
| Q5 | A call cancelled while queued never reaches FreeCAD (RT-4); no new status or code | decision 31; AD-17 | CallQueue test with a client spy |
| Q6 | A truly hung FreeCAD is visible: progress shows growing elapsed seconds; after 3 consecutive handshake-timeout refusals the `bridge.busy` message adds that FreeCAD may be hung and should be restarted (message text only, no new status/code) | decision 31 (RT-6) | external test |
| Q7 | Read-margin wiring pinned: GUI `run()` passes 5.0, headless `run()` passes 0.0 | decision 32 (V-1) | spy tests; mutants die |
| Q8 | No new status member; envelope and schema checks clean; a progress-send failure never fails the call | AD-17, AD-28 | check_status_vocab, gen_schemas --check; external test |
| Q9 | Host gates (external in an export) and full in-FreeCAD suite stay green; no retries/skips added to timing tests | ci.yml; epic-13 retro A1 | counts |
| Q10 | No FreeCAD on the host; no secret in any MCP config or log; formatter-only files untouched; design docs not edited by the builder | user rule; decision 26 | verifier |

Levels marked RUN: Unit (external ticker/queue/relay/spies), E2E (GUI proxy raw client; headless sweeps), UAT (real Claude Code client through the relay), Integration (container infc regression).
