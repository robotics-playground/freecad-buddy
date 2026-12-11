# Story 14.1: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-1.md`. Source: `build-14-1.md` § Review (round 1).

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-patched | Q3/Q5 | medium/low | blind, edge, gap r1 | fixed (3636df51) | per-key restore, tests above `__main__` guard, profile put-back, snapshot `.bin` read-back; mutants noop (2) and norestore (5) killed |
| R1-1 | Q7 | medium (perf, leader raised) | r1 open item 1 | fixed-proven (5629ec40) | preview TempDoc `saveCopy` (`preview.py:472`) still ASCII level 7 |
| R1-2 | Q7 | medium (perf, leader raised) | r1 open item 2 | fixed-unproven (a77a28d2; GUI cost in UAT) | GUI snapshot renders a thumbnail (`Gui/Document.cpp:1958`) |
| R1-3 | Q3 | low | r1 open item 3 | accepted | Preferences dialog open during a mutation can persist `CompressionLevel=1` when the key was absent |
| R1-4 | Q7 | low | r1 open item 4 | fixed (restore 2.77 s -> 1.68 s, n=3) | restore read cost not timed |
| R1-5 | — | low | r1 open item 5 | accepted | `run_mutation` validator not re-scored (no driveable planted case) |
| R1-6 | Q10 | low | r1 open item 6 | fixed (eac80fb1 .gitignore) | 52 MB reference copy untracked and not ignored |
| RT-1 | Q3 | low | redteam-14-1 | open (fix with verifier batch) | stored CompressionLevel > INT_MAX: restore raises OverflowError, key stays 1, hides the saveCopy error |
| RT-2 | Q6 | low | redteam-14-1 | open (fix with verifier batch) | level-*.json record 3e2142b0 without +worktree; "6 and up slower" rests on level 6 only |
| RT-low | — | low | redteam-14-1 | open/accept | no mutation-path SaveThumbnail test; preview cleanup unconditional; document_save zip-level unchecked; bench stock profile unrecorded |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | bc460d1b → 3636df51 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents by builder-14-1 | 0 → 0 product correctness; 2 perf items raised by leader | patched set (mutants) | several low/medium | 0 |
| r2 | 22030256 | none (product change <60 lines: shim +35/-32, preview +2) | 0 → 0 | R1-1, R1-4, R1-6 | 0 | 0 |
| red team | 22030256 | redteam-14-1 (opus/high) | 0 → 0 | — | 2 low + 4 low not reproduced | 0 |

Numbers: baseline (3e2142b0, container 26.3, tool path, n=5) snapshot 11.72 s, sketch_create 29.42 s; after (3636df51) snapshot 1.95 s (6.0x), sketch_create 17.33 s (1.70x, -41%). CAP-1 -50% needs 14.2.
