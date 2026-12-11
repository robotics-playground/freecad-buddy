# Story 14.10b: findings ledger

Criteria: decision 53 conditions. Source: `build-14-10b.md`.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-patched | — | medium/low | blind, edge, gap r1 | fixed-proven (verifier mutants: stop-on-equal, cache write, no compound, live-geometry wrapper, full pass) | 6 of 15 triage rows patched |
| R1-deferred | — | low | r1 | deferred | design-doc drift; fingerprint cache can still drift after FreeCAD tessellates a shape |
| RT-1 | — | low | redteam-14-10b | fixed (20a81a37 spec line) | spec says the CAP-7 scripts stay uncommitted; they are committed (no FCStd) |
| RT-2 | — | low | redteam-14-10b | fixed (20a81a37 record; eef0da6a comment + re-score, verifier re-check PASS) | real wrapper cost +11-12 % vs the stated about 5 % |
| Failure-path-budget | — | accepted | decision 53 | explained | failing call 224 -> 194 s, still > 120 s; floor about 135 s; AD-5 "restore first" offered to the user at epic close |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | 2e0064a0 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — subagents by builder-14-10b | 0 → 0 (6 patched, 2 deferred) | — | 15 | 0 |
| red team | 2e0064a0 | redteam-14-10b (opus/high) PASS | 0 → 0 | 20,000 random documents: early-exit proof equals base in all 40,000 proofs; no cache write on early stop | RT-1, RT-2 low | 0 |
| verify | 2e0064a0 | verifier-14-10b PASS | 0 → 0 | gates; 5 mutants killed; failure path live 142 s rolled_back_via_snapshot with fp#1 0.14 s; CAP-7 73.4 s -> 3.1 s (4.2 %); overhead no rise; D2 live equal before/after link and reopen | 0 | 0 |
| verify 2 | 3cf7e524 | verifier-14-10b PASS | 0 → 0 | comment-only src diff (AST equal); registry 12/12; score_verify_shape byte-equal | 0 | 0 |
