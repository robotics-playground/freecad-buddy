# Story 14.6: quality bar

Base: 6b3055b7. Plan: builder-14-6 plan message (2026-12-10).

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | Every tool's MCP annotation `readOnlyHint == not ToolSpec.mutating`, derived in one place (`adapters/mcp_server.py` `_tool_for`) | AD-37; mcp-tools-design §6 | external tests on both servers' `tools/list` |
| Q2 | Both servers (GUI proxy, headless stdio front) publish the same hints; `export_*`, `view_fit_viewport`, `preview_dry_run` follow their `mutating` flag; `verify_sketch` and `verify_recompute` are `readOnlyHint: true` | AD-37; decision 4 | external tests naming these tools |
| Q3 | A new ToolSpec gets the right hint with no extra code | AD-37 ("one place") | external test with a fake method |
| Q4 | Live `tools/list` from the container proxy and from the headless front: counts of read-only and mutating tools recorded and equal to the catalog | CAP-3 | E2E raw MCP client |
| Q5 | No schema or status change; gates green (external in an export, 5 scripts checks, both sweeps) | AD-17, AD-28 | counts |
| Q6 | GUI unaffected (observe-only screenshot on the rebuilt image) | CLAUDE.md §9 | evidence |

Levels marked RUN: Unit (external), E2E (live tools/list, sweeps), UAT (observe-only screenshot).
