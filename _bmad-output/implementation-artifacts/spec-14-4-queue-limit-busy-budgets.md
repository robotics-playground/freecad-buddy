---
title: 'Story 14.4: queue limit, bridge.busy refusals and per-call run budgets'
type: 'feature'
created: '2026-12-10'
status: 'draft'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The proxy serializes calls with a bare `threading.Lock` (`hosts/rpc_proxy.py:98`) and reads every reply with a fixed 130 s timeout (`adapters/rpc_client.py:37`). A call can wait forever behind a long call. A `script_exec` over 130 s is cut. `script_exec` has a fixed 30 s budget (`tool_catalog.py:1579`; AD-4 says 120 s with `timeout_s`). When a Python caller holds the GIL across a modal dialog, no budget is enforced for 130 s (D-3). The proxy log carries each log line twice (D-5).

**Approach:** One queue per process in `hosts/rpc_proxy.py`; a call that waits `QueueLimit` is refused locally (`TIMEOUT`, `bridge.busy`, `started: false`). One budget function per call drives listener marshal, in-FreeCAD exec bound and client read timeout (budget + 5 s GUI, = budget headless). `script_exec` gets `timeout_s` (default 120, cap `ScriptExecMaxTimeout` 600, over cap or <= 0 = `INVALID_INPUT`, never clamped). Stop log propagation to the root logger in the proxy.

## Boundaries & Constraints

**Always:** AD-27, AD-4, AD-17 (no new status), AD-1 rings. Queue never inside FreeCAD. Settings: preference page + env, env wins, like existing settings. A refusal never reaches FreeCAD, marks no document suspect, and may be re-sent.

**Never:** Retries or skips in timing tests. Edit the 23 formatter-only files. Pump redesign. New status member. Clamp an over-cap `timeout_s`. A worker watchdog for GIL-holding calls (epic-13 A2 stays open).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Queue full | call waits `QueueLimit` behind a running call | `TIMEOUT`, `detail.code` `bridge.busy`, `detail.data.started` false; client not called | re-send applies once |
| Long script | `script_exec timeout_s` 300 | marshal waits 300 s; read timeout 305 s (GUI) / 300 s (headless) | n/a |
| Over cap / <= 0 | `timeout_s` 601 or 0 | `INVALID_INPUT`, script not run, no audit pair lost | n/a |
| Modal dialog by Python | GIL held by caller | read returns `TIMEOUT` at budget + 5 s | next call may fail handshake until the dialog closes |
| FreeCAD exit | watchdog fires | exit line once in `mcp-proxy.log` | n/a |

</frozen-after-approval>

## Code Map

- `hosts/rpc_proxy.py:79-130` -- `call_budgets()` and `lock` replaced by `CallQueue` and per-call budget; `build_proxy_registry(client, caps, *, read_margin_s, queue_limit_s)`.
- `hosts/headless/entry.py:60-165,185` -- `WorkerClient.call(method, params, *, read_timeout_s)`; drop `budgets`.
- `hosts/gui_external/entry.py:131-156` -- pass margin 5 s and queue limit.
- `adapters/rpc_dispatch.py:35` -- `RpcMethod.budget` + `run_budget_s(params)`. `hosts/tool_catalog.py:69,1532-1580,2198-2240` -- `ToolSpec.budget`, `script_exec` schema, default 120, per-call exec bound.
- `adapters/rpc_listener.py:487` -- marshal budget from `method.run_budget_s(params)`; invalid value yields `INVALID_INPUT` and still writes the audit pair.
- `usecases/script_exec.py` -- `resolve_run_budget_s`; `usecases/operator_settings.py` -- two variables, two preference fields, readers; `usecases/shim.py:48,633` -- keys, read.
- `hosts/gui_addon/preferences.py` -- two spin boxes, env override, save. `bootstrap.py` needs no edit (loops `OPERATOR_VARIABLES`).
- `adapters/mcp_server.py:86` -- `propagate = False` (D-5). `adapters/rpc_client.py:37` -- fixed 130 s default removed.

## Tasks & Acceptance

**Execution:**
- [ ] tests first (external): queue, budget, margins, refusal, re-send, settings, log once
- [ ] code per Code Map
- [ ] infc: `timeout_s` 300 reaches the listener marshal; over cap refusal with real registry
- [ ] docs: mark "planned" in `mcp-tools-design.md` §1.3/§5 rule 8, `integration-mcp-freecad.md`, `data-contracts-design.md` built (code wins; list mismatches)
- [ ] UAT in container: busy refusal, 45 s `script_exec`, TC-10-12, TC-12-09, scripted-dialog read returns `TIMEOUT`

**Acceptance Criteria:**
- Given a call waits `QueueLimit`, when it expires, then `bridge.busy` and `started: false`, and the fake client saw no frame.
- Given `timeout_s` 300, then marshal budget 300 and read timeout 305 s GUI / 300 s headless.
- Given a Python-opened modal dialog, when an MCP read runs, then `TIMEOUT` within budget + 5 s.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `uv run ruff check <my files>`; five `scripts/` checks; external in a `git archive` export; infc in the container (about 1599 OK).
