# Story 14.4: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-4.md`. Source: `build-14-4.md` § Review.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-patched | Q3/Q4 | medium | blind, edge, gap r1 | fixed (20366d27, 19 product lines) | default budget above an operator cap below 120 (now `min(120, cap)`); integer too large for a float escaped as `OverflowError` (now `INVALID_INPUT`); mesh verifier budget computed inside the queue |
| R1-busy-headless | Q1 | medium (design) | r1 | handed to 14.5 (decision 30) | headless stdio front dispatches synchronously on the event loop, so its queue never contends and never refuses with `bridge.busy` |
| L-handshake | Q5/Q6 | medium (leader) | builder finding | fixed-unproven (cc947cda; verifier) | after a script-opened modal dialog, follow-up calls get `WORKER_CRASHED "handshake rejected"` though FreeCAD is alive; map a hello timeout to `TIMEOUT` `bridge.busy` `started: false` |
| L-settings-log | Q9 | low | r1 | fixed (cc947cda) | invalid setting values fall back silently |
| RT-1 | Q2 | high | redteam-14-4 | fixed-unproven (92ad8048; verifier mutant) | red on cc947cda (quarantine envelope), green now; headless WorkerClient quarantines a hello-timeout `bridge.busy` as a read timeout: suspect mark, later WORKER_CRASHED, though the call never reached the worker |
| RT-2/3 | Q9 | low | redteam-14-4 | fixed (92ad8048) | huge env QueueLimit/ScriptExecMaxTimeout -> OverflowError |
| RT-5 | Q7 | low | redteam-14-4 | fixed (92ad8048) | headless worker log lines still double |
| RT-4, RT-6 | — | low | redteam-14-4 | handed to 14.5 | cancelled-while-queued call still sent; hung FreeCAD answers bridge.busy forever |
| R1-low | — | low | r1 | accepted | anyio limiter wait not counted; worker/front budget race; `read_timeout_s` default None; preference spin ranges vs env reader; no spy on run() wiring |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | 05d956f9 → 20366d27 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents by builder-14-4 | 0 → 0 open in product (3 patched, 19 lines; headless busy handed to 14.5) | patched set | 3 medium + low | 0 |
| r2 | cc947cda | none (~45 product lines) | 0 → 0 | L-handshake (new test red on old rpc_client), UAT follow-up envelope TIMEOUT bridge.busy started:false | 0 | 0 |
| red team | cc947cda | redteam-14-4 (opus/high) | 0 → 1 high (RT-1) | — | 1 high + 4 low | 1 (RT-1 added by cc947cda) |
| r3 | 92ad8048 | none (22 product lines) | 1 → 0 (verifier pending) | RT-1, RT-2/3, RT-5 red/green | 0 | 0 |
| verify | 92ad8048 | verifier-14-4 | 0 → 0 | RT-1 mutant killed; 11/13 mutants | V-1 low (handed to 14.5), V-2 info | 0 |

D-3 verified cause: a Python caller of `FreeCADGui.runCommand` holds the GIL through the nested modal loop; listener threads starve. Proxy budget now returns `TIMEOUT` at 35.04 s (UAT). D-5: lazy root handler + `propagate=True`; count 2 -> 1 (TC-10-12).
