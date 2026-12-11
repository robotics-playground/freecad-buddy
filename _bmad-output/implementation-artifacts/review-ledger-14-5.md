# Story 14.5: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-5.md`. Source: `build-14-5.md`.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-patched | Q1/Q4/Q5 | medium | blind, edge, gap r1 | fixed-unproven (dbe98e70, ~73/-33 lines -> round 2) | headless cancel bookkeeping, suspect race re-check at the queue turn, unwrapped dispatch errors, ContextVar reset, test isolation, hung text |
| L-suspect-window | Q4 | medium (new with async dispatch) | builder report | fixed-unproven (816c28c9; verifier mutant) | timeout mark + suspect clear inside the queue lock; test: timed-out mutation then queued mutation refused as suspect; headless: a mutation can take its turn between an earlier call's timeout reply and its `suspect.mark` |
| R2-crit | Q8 | high (critical) | r2 lens | fixed-unproven (e4eedd1e; verifier mutant) | round-1 fix made a client cancel answer twice and END the session; `surface_cancel` after bookkeeping; real-SDK CancelledNotification tests both fronts; live: queued cancelled call never ran, session alive |
| RT-1 | Q4 | high | redteam-14-5 | fixed-unproven (4408d600; verifier mutant) | committed sweep test red on 74637454 (turns 8-10), green now; headless cancel 1-3 loop turns after the FreeCAD call finished skips audit/suspect bookkeeping: applied mutation with 0 audit lines |
| RT-2 | Q4 | low | redteam-14-5 | fixed (4408d600) | cancel before the worker thread starts leaves an orphan `before` |
| SDK-cancel | — | info (upstream, pre-existing) | redteam-14-5 | recorded | `RequestResponder.cancel` ignores `_completed`; cancel during respond() ends the session (narrowed by this story) |
| L-relay-cancel | Q5 | low (test tooling) | builder report | accepted | relay does not send `notifications/cancelled` upstream (SDK gap); direct clients covered |
| L-relay-block | Q3 | low (test tooling) | builder report | accepted | relay progress callback blocks the upstream receive loop on a blocked downstream write; no ticks while it connects/retries |
| L-hung-window | Q6 | low | builder report | accepted | hung-hint counter has no time window |
| L-thread-cap | Q4 | low | builder report | accepted | queue-limit clock starts at a worker thread; >40 concurrent calls could wait about 2x the limit |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | 7911aa4c → dbe98e70 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents by builder-14-5 | 0 → several medium patched (round 2 required) | — | mediums + low | 0 |
| r2 | 74637454 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — new subagents by builder-14-5 | → 1 critical found and patched (57-line batch) | suspect window, R2-crit (tests) | 1 critical + tests | 1 (critical regression of r1 fix) |
| red team | 74637454 | redteam-14-5 (opus/high) | 0 → 1 high (RT-1) | — | 1 high + 1 low | 1 (async dispatch) |
| r3 | 4408d600 | none (+23/-10 product lines) | 1 → 0 (verifier pending) | RT-1 sweep red/green; RT-2 test | 0 | 0 |
| verify | 4408d600 | verifier-14-5 | 0 → 0 product; V-1 test gap (R1/R1b survive) | 22/26 mutants; CAP-2 real Claude Code at both heads; live busy + cancel both fronts | V-1 medium (test), V-2 low, V-3 equivalent | 0 |
| r4 | a719aa14 | builder-14-5-r4 (test-only) | 0 → 0 | V-1 (R1, R1b red), V-2 (M5c red) | 0 | 0 |

CAP-2 evidence (real Claude Code 2.1.318, `CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT=30000`, 40 s script_exec): old relay aborted at 30 s "sent no response or progress for 30s"; fixed relay OK after 40 s; direct proxy URL OK after 40 s. Raw client ticks: running 5 s/10 s, queued 5 s/10 s, none without a token.
