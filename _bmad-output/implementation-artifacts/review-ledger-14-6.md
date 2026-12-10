# Story 14.6: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-6.md`. Source: `build-14-6.md`.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-none | — | — | blind, edge, gap r1 | — | no code defect; gap lens: 5 low gaps, wire level covered by live E2E |
| R1-e1 | Q2 | info | edge r1 | for the user | `verify_recompute` also rebuilds a human's Touched objects; decision 4's reason ("only the agent's own edits") is inexact |
| R1-e2 | — | info | edge r1 | noted | `preview_dry_run` opens a visible document (`documents.py:511`) |
| R1-e3 | — | info | edge r1 | doc follow-up | AD-37 text vs `query_screenshot` temp PNG |
| R1-e4 | — | low | edge r1 | accepted (leader) | `destructiveHint`/`openWorldHint` stay at MCP defaults; AD-37 sets only `readOnlyHint` |
| R1-doc | — | doc | builder | epic close | flip `mcp-tools-design.md:995` "planned" |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | 01e44b41 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents by builder-14-6 | 0 → 0 | — | info/low only | 0 |

Live `tools/list` (container proxy and headless front): 56 tools, 19 read-only, 37 mutating, same sets.
| verify + red team | 6b175607 | verifier-14-6 (6/6 mutants red; live 56/19/37 both fronts, 0 diff); redteam-14-6 PASS | 0 → 0 | — | RT-1/RT-2 by design (query_screenshot restores visibility in finally; reads write session bookkeeping); RT-3 low: benchmarks/runner.py:1196-1207 builds document_open/close with default mutating=False (not listed over MCP) -> Story 14.10 note | 0 |
