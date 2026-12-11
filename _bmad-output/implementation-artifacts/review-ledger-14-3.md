# Story 14.3: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-3.md`. Triage source: `spec-14-3-move-to-freecad-26-3.md` § Review Triage Log.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-12 | Q5 | medium | blind, edge, gap r1 | fixed-proven | 6341a912: numeric version sort in `rpc_client._appdata_dir` and `uat_watchdog.default_workdir`; 3 tests red on old code (`v1-1, v26-3, v26-10`), green after |
| R1-1 | Q10 | medium | blind, edge r1 | fixed-unproven | README moved to 26.3; re-checked by verifier |
| R1-2 | Q5 | medium | blind, edge r1 | fixed-unproven | `v1-1` leftovers fixed or listed for 14.3b |
| R1-3 | Q2/Q4 | medium | blind, edge, gap r1 | fixed-unproven | `swap-qt-gui.sh` exact symbol names + negative regex check |
| R1-5 | Q8 | medium | blind, gap, edge r1 | fixed-unproven | `tests/external/test_headless_worker_main.py` claimed red on old guard |
| R1-10 | Q1/Q7 | medium | blind r1 | fixed-unproven | baseline evidence: image id, tails, test names |
| R1-13 | Q5 | low | edge, gap r1 | deferred | hard-coded `v26-3` in `fcb_py.sh` / `CONTAINER_ADDON`; deferred-work entry |
| R1-6,8,9,11,17 | — | low | r1 | fixed | report/comment wording |
| R1-14,15,16 | — | low | r1 | rejected | see triage log |
| R1-4,7,18 | — | — | r1 | false | see triage log |
| R2-a | Q5 | medium | edge/blind r2 | fixed-proven | 24d2e552: watchdog glob `*` ranked `backup-2026` above versions; glob `v*`; test red on old glob |
| R2-b | Q5 | medium | edge/blind r2 | fixed-proven | 882125f2: discover() returned None on 6341a912 with live record only in older folder; test green after. Superseded by R3-a ranking | `rpc_client` returns only newest versioned folder; stale newer folder hides live listener in older one |
| R3-a | Q5 | medium | blind/edge r3 | fixed-unproven (unreviewed batch, red team) | 882125f2 folder-first walk could pin the other FreeCAD / let a stale reused-pid record win; 5f08692f ranks records across folders by file time per integration-mcp-freecad.md:126; test red on 882125f2, green now |
| RT-1 | Q5 | medium | redteam-14-3 | fixed-unproven (verifier mutants pending) | 80cc5e5e: 3 tests red on 5f08692f, green after; malformed record in an older folder with newer mtime: AttributeError/OverflowError escapes discover(); regression vs 557364f1/882125f2; reproduced in redteam-14-3.md |
| RT-2 | Q5 | low | redteam-14-3 | fixed | 80cc5e5e: one test per guard, each mutant dies; stat/glob guards in `_live_records` untested; removing either keeps 22/22 green |
| R4-42 | Q5 | medium | edge/blind r4 | fixed-unproven (verifier mutants pending) | bef21858 bool pid / RecursionError; red then green |
| R4-43 | Q5 | medium | edge/blind r4 | fixed-unproven (verifier mutants pending) | d796c49f Windows pid > DWORD -> not alive; test_process.py red then green |
| R4-45,46 | — | low | edge/blind r4 | rejected (leader agrees) | 45 needs a hostile local writer; 46 pre-existing `_connect` behaviour |
| R3-low | — | low | r3 | patched 9 / rejected 2 / false 1 | spec triage rows 28-39 |
| R2-low | — | low | r2 | patched 2 / rejected 4 / false 1 | spec triage rows 19-27 |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | 9a048181 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents spawned by builder-14-3; ids in builder transcript | 0 → 2 product medium open (R1-12, R1-5 unproven) | 0 | 18 | 0 |
| r2 | 6341a912 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — new subagents by builder-14-3 | 2 → 1 (R2-b) | 2 (R1-12, R2-a) | 2 medium + 7 low | 0 |
| r3 | 882125f2 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — new subagents by builder-14-3 | 1 → 0 open; 1 regressed-then-fixed (R3-a, regression of R2-b fix) | 1 (R2-b) | 1 medium + 11 low | 1 (R3-a, fixed in 5f08692f, unreviewed ~25 lines -> red team) |
| red team | 5f08692f | redteam-14-3 (opus/high) | 0 → 1 (RT-1) | — | 1 medium + 1 low | 1 (RT-1 regression of R3-a) |
| r4 | d796c49f | builder-14-3-r4 (fresh); lenses blind (opus/high), edge (opus/high), gap (sonnet/medium) | 1 → 0 (2 new mediums found and patched with red/green, ~20 lines unreviewed -> verifier mutants, leader decision 15) | RT-1, RT-2 | 2 medium + 4 low | 0 |
