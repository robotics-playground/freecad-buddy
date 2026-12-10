# Story 14.4: quality bar

Base: 19beb019. Plan: builder-14-4 plan message (2026-12-10); spec `_bmad-output/implementation-artifacts/spec-14-4-queue-limit-busy-budgets.md`.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | One queue per RpcClient-owner process (GUI proxy, headless front), never inside FreeCAD; a call still queued at `QueueLimit` (default 60 s; `FREECAD_BUDDY_QUEUE_LIMIT_S` / `QueueLimit`, env wins) is refused with `TIMEOUT`, `detail.code` `bridge.busy`, `detail.data.started: false`, and never reaches FreeCAD | AD-27; integration-mcp-freecad §2.4 | external tests; GUI UAT busy refusal |
| Q2 | A `bridge.busy` refusal leaves no suspect/quarantine mark, and a re-sent refused call applies exactly once | AD-27; stories.yaml 4 | external + infc/E2E test counting applications |
| Q3 | One run-budget function per call; read timeout = budget + 5 s (GUI) and = budget (headless); the listener marshal and the in-FreeCAD exec bound use the same budget; the fixed 130 s read timeout is gone | AD-27; integration §2.5, §3.1 | external tests; grep |
| Q4 | `script_exec` takes `timeout_s` (default 120 s), capped by `ScriptExecMaxTimeout` (default 600 s; env wins); over the cap or <= 0 is `INVALID_INPUT`, never clamped; `timeout_s` 300 completes | AD-4; mcp-tools-design §1.3, §5 rule 8 | external + infc tests; GUI UAT 45 s script |
| Q5 | A proxy-side read timeout (call may still run inside FreeCAD) is a `TIMEOUT` whose envelope does NOT claim `started: false` and tells the agent not to re-send blindly | AD-27 (refusal vs timeout semantics); AD-17 | test on the envelope; doc mismatch reported if any |
| Q6 | D-3: with a modal dialog opened from a script (GIL held in the nested loop), an MCP read returns `TIMEOUT` within budget + margin (about 35 s for a 30 s read), not 130 s; a dialog opened by a human click is served normally | decision 20; UAT TC-12-09 | container GUI test + UAT evidence |
| Q7 | D-5: the proxy exit line appears exactly once in `mcp-proxy.log` | decision 23; UAT TC-10-12 | subprocess test + container UAT |
| Q8 | No new status member; schemas regenerated only if a contract changed, drift check clean | AD-17, AD-28 | `gen_schemas --check`; check_status_vocab |
| Q9 | Operator settings `QueueLimit`, `ScriptExecMaxTimeout` follow the existing precedence (env > preference > default) and appear in the `operator settings:` line | CLAUDE.md §16 settings rules | tests |
| Q10 | Host gates (external in an export) and the full in-FreeCAD suite stay green; no retries or skips added to timing tests | ci.yml; epic-13 retro A1 | counts |
| Q11 | No FreeCAD on the host; formatter-only files untouched; design docs not edited by the builder (mismatches reported) | user rule; decision 26 | verifier |

Levels marked RUN: Unit (external), Integration (container infc), E2E (H1 long script, sweeps), UAT (GUI proxy: busy refusal, long script, TC-12-09, TC-10-12, scripted-dialog timeout).
